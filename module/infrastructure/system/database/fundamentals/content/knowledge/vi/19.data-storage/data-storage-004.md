# Đọc tuần tự, đọc ngẫu nhiên và chi phí vào/ra

Một truy vấn báo cáo phải đọc hàng triệu bản ghi. Có hai cách truy cập dữ liệu rất khác nhau: đọc các trang dữ liệu **liền nhau theo thứ tự**, hoặc nhảy đến nhiều vị trí rời rạc để lấy từng trang cần thiết. Trên ổ đĩa cứng, cách thứ hai có thể tốn nhiều thời gian định vị; trên SSD/NVMe, độ trễ truy cập ngẫu nhiên thấp hơn đáng kể nhưng vẫn có chi phí và giới hạn thông lượng.

Hai khái niệm **đọc tuần tự (sequential I/O)** và **đọc ngẫu nhiên (random I/O)** giúp giải thích vì sao một truy vấn quét toàn bảng đôi khi nhanh hơn truy vấn dùng chỉ mục, vì sao cùng một câu SQL có thể chạy nhanh khi cache nóng nhưng chậm khi cache lạnh, và vì sao việc bố trí dữ liệu có ảnh hưởng đến hiệu năng.

Bài học thuộc chương **Lưu trữ dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối cách DBMS tổ chức bảng, trang dữ liệu, chỉ mục, bộ nhớ đệm, truy vấn SQL và vận hành lưu trữ. Các ví dụ dùng PostgreSQL; nguyên lý I/O cũng áp dụng cho hệ thống quan hệ khác, dù kích thước page, cơ chế cache và bộ tối ưu có thể khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích đọc tuần tự và đọc ngẫu nhiên dựa trên thứ tự truy cập các vùng dữ liệu.
2. Phân biệt **độ trễ (latency)**, **thông lượng (throughput)**, **IOPS** và kích thước thao tác I/O.
3. Mô tả khác biệt về đặc tính truy cập giữa HDD, SSD SATA và NVMe SSD.
4. Hiểu cách DBMS đọc/ghi page thông qua buffer cache và hệ điều hành.
5. Giải thích khi nào `Seq Scan`, `Index Scan`, `Bitmap Heap Scan` có thể phù hợp.
6. Đọc các chỉ số `Buffers` trong `EXPLAIN (ANALYZE, BUFFERS)` và tránh nhầm `shared read` với một lần đọc vật lý chắc chắn từ đĩa.
7. Hiểu tác động của selectivity, locality, row width, chỉ mục và cách tổ chức bảng tới chi phí I/O.
8. Đề xuất cách đo và tối ưu truy cập dữ liệu dựa trên workload thay vì chỉ dựa vào tên loại ổ đĩa.

## 2. I/O là gì trong một hệ thống cơ sở dữ liệu?

**I/O (Input/Output)** là hoạt động trao đổi dữ liệu giữa các tầng xử lý và lưu trữ. Với DBMS, thao tác I/O thường liên quan đến việc đọc hoặc ghi các khối dữ liệu từ thiết bị lưu trữ vào bộ nhớ, hoặc đẩy dữ liệu từ bộ nhớ xuống thiết bị.

Một truy vấn có thể cần:

- Đọc các trang chứa hàng dữ liệu của bảng.
- Đọc trang chỉ mục để tìm vị trí hàng.
- Đọc thêm trang heap/table chứa hàng thật sau khi tìm được địa chỉ từ chỉ mục.
- Ghi WAL (write-ahead log), data page, index page hoặc dữ liệu tạm khi sắp xếp/hash không vừa bộ nhớ.

### 2.1. Các tầng dữ liệu

```mermaid
flowchart TB
    A["SQL / ứng dụng"] --> B["DBMS executor"]
    B --> C["Buffer cache của DBMS"]
    C -->|Cache hit| D["Trang đã có trong RAM"]
    C -->|Cache miss| E["Hệ điều hành / page cache"]
    E -->|Có trong cache OS| F["RAM của hệ điều hành"]
    E -->|Không có| G["Thiết bị lưu trữ"]
    G --> H["HDD / SSD / NVMe"]
```

Sơ đồ là mô hình khái quát. Một lần DBMS cần page có thể được đáp ứng từ buffer cache của DBMS, cache của hệ điều hành hoặc thiết bị. Vì thế, nói “truy vấn đọc 1.000 page” không tự động có nghĩa thiết bị vật lý đã thực hiện 1.000 lần đọc.

### 2.2. Page, block và sector không phải cùng một khái niệm

- **Database page:** đơn vị dữ liệu logic mà DBMS quản lý trong tệp bảng/chỉ mục. PostgreSQL thường dùng page 8 KiB trong bản build mặc định.
- **OS page / filesystem block:** đơn vị hệ điều hành và hệ thống tệp dùng để quản lý cache, cấp phát hoặc I/O.
- **Device sector / I/O block:** đơn vị thiết bị lưu trữ đọc/ghi hoặc báo cáo cho hệ điều hành.

Các đơn vị này có thể khác kích thước và không nhất thiết ánh xạ một-một. DBMS có thể đọc một page, trong khi hệ điều hành hoặc thiết bị thực hiện I/O theo kích thước khác, gộp nhiều yêu cầu hoặc dùng read-ahead.

### 2.3. Ví dụ page trong PostgreSQL

Trong PostgreSQL, một bảng được lưu thành các page; một page có thể chứa nhiều tuple (hàng). Khi cần một hàng, DBMS thường phải đọc page chứa hàng đó chứ không chỉ lấy riêng vài byte của tuple.

Nếu nhiều hàng cần đọc nằm trên cùng một page, một lần nạp page có thể phục vụ nhiều hàng. Nếu mỗi hàng nằm trên page khác nhau, truy vấn có thể cần truy cập nhiều page hơn. Đây là một phần quan trọng của **locality (tính cục bộ truy cập)**.

## 3. Đọc tuần tự và đọc ngẫu nhiên

### 3.1. Đọc tuần tự (Sequential I/O)

Đọc tuần tự là truy cập các vùng dữ liệu theo thứ tự liên tiếp hoặc gần liên tiếp. Ví dụ:

- Đọc toàn bộ các page của một bảng từ đầu đến cuối.
- Đọc một vùng lớn của tệp log.
- Quét một phân vùng theo thứ tự vật lý.
- Đọc một dải dữ liệu đã được bố trí gần nhau.

Đặc điểm thường gặp:

- Có thể tận dụng read-ahead và các yêu cầu I/O lớn.
- Giảm số lần phải định vị lại vị trí đọc trên HDD.
- Dễ đạt thông lượng cao khi dữ liệu liên tục và thiết bị có khả năng truyền dữ liệu lớn.
- Phù hợp với scan lớn, backup, export hoặc phân tích dữ liệu theo vùng rộng.

### 3.2. Đọc ngẫu nhiên (Random I/O)

Đọc ngẫu nhiên là truy cập các vị trí dữ liệu rời rạc, không theo thứ tự vật lý liên tiếp. Ví dụ:

- Tra cứu một khóa bằng B-tree index rồi đọc page heap ở vị trí bất kỳ.
- Lấy nhiều hàng theo danh sách ID không gần nhau.
- JOIN thực hiện nhiều lần tra cứu vào một bảng lớn.
- Cập nhật nhiều hàng nằm rải rác trên các page khác nhau.

Đặc điểm thường gặp:

- Có thể cần nhiều thao tác định vị/đọc page riêng lẻ.
- Trên HDD, seek và rotational latency làm random read chậm hơn đáng kể so với đọc tuần tự cùng lượng dữ liệu.
- Trên SSD/NVMe không có đầu đọc cơ học, nhưng random I/O vẫn có độ trễ, chi phí controller, mapping flash, queue và giới hạn IOPS.
- Có thể phù hợp khi chỉ cần một tỷ lệ nhỏ hàng trong bảng và chỉ mục dẫn tới đúng các page cần thiết.

### 3.3. Minh họa trực quan

```mermaid
flowchart LR
    subgraph Sequential["Đọc tuần tự"]
        A1["Page 1"] --> A2["Page 2"] --> A3["Page 3"] --> A4["Page 4"]
    end
    subgraph Random["Đọc ngẫu nhiên"]
        B1["Page 1"]
        B2["Page 17"]
        B3["Page 4"]
        B4["Page 29"]
        B1 -.-> B2
        B2 -.-> B3
        B3 -.-> B4
    end
```

Đường nối trong hình chỉ minh họa thứ tự truy cập. Random I/O không có nghĩa dữ liệu “ngẫu nhiên” hay thứ tự hàng bị xáo trộn trong kết quả SQL; đó là đặc điểm **vị trí vật lý/logical page được truy cập**.

## 4. Bốn chỉ số cần phân biệt

Hiệu năng I/O không thể mô tả chỉ bằng một con số.

| Chỉ số | Ý nghĩa | Đơn vị thường gặp |
|---|---|---|
| **Latency** | Thời gian hoàn thành một yêu cầu I/O | µs, ms |
| **Throughput** | Lượng dữ liệu truyền được trong một đơn vị thời gian | MB/s, GB/s |
| **IOPS** | Số thao tác I/O hoàn tất mỗi giây | operations/second |
| **I/O size** | Kích thước dữ liệu trong mỗi thao tác | KiB, MiB |

### 4.1. Latency (độ trễ)

Latency đo thời gian từ khi yêu cầu đọc/ghi được gửi tới khi hoàn tất. Với workload nhiều thao tác nhỏ và phụ thuộc lẫn nhau, latency thấp rất quan trọng: truy vấn có thể phải chờ lần đọc trước mới biết địa chỉ cần đọc tiếp theo.

Không nên so sánh hai thiết bị chỉ bằng một con số latency quảng cáo. Độ trễ thực tế phụ thuộc kích thước I/O, queue depth, tỷ lệ đọc/ghi, tải đồng thời, cache và trạng thái thiết bị.

### 4.2. Throughput (thông lượng)

Throughput cho biết lượng dữ liệu truyền trong một giây. Đọc tuần tự khối lớn thường tận dụng throughput tốt vì thiết bị và hệ thống có thể gộp nhiều dữ liệu thành luồng truyền liên tục.

Ví dụ, nếu một workload đọc tuần tự 2 GiB dữ liệu và đạt thông lượng 500 MiB/s, thời gian truyền lý tưởng xấp xỉ:

```text
2.048 MiB / 500 MiB/s ≈ 4,1 giây
```

Đây chỉ là phép tính minh họa, chưa tính thời gian xử lý CPU, cache miss, giải mã, cạnh tranh I/O và các chi phí khác.

### 4.3. IOPS (số thao tác mỗi giây)

IOPS đặc biệt hữu ích khi workload gồm nhiều yêu cầu nhỏ. Một thiết bị có IOPS cao có thể xử lý nhiều yêu cầu random I/O hơn trong một giây, nhưng IOPS không cho biết mỗi yêu cầu lớn bao nhiêu byte.

Ví dụ giả định:

```text
5.000 IOPS × 4 KiB ≈ 19,5 MiB/s
```

Nếu mỗi yêu cầu chỉ 4 KiB, 5.000 thao tác/giây tương đương khoảng 19,5 MiB/s dữ liệu. Với kích thước I/O lớn hơn, throughput có thể khác đáng kể.

### 4.4. Queue depth và độ song song

**Queue depth** là số yêu cầu I/O đang chờ hoặc đang được xử lý đồng thời. Một số thiết bị, đặc biệt NVMe, có khả năng xử lý nhiều queue và nhiều yêu cầu song song.

Tăng queue depth có thể tăng throughput/IOPS tới một mức, nhưng cũng có thể làm latency tăng do yêu cầu phải chờ lâu hơn. Workload của DBMS có thể không tận dụng được toàn bộ khả năng song song nếu các lần đọc phụ thuộc tuần tự vào nhau.

**Không có một chỉ số đơn lẻ đại diện cho mọi workload.** Cần đo đúng kích thước I/O, tỷ lệ đọc/ghi, mức song song và latency ở phân vị phù hợp.

## 5. HDD, SSD SATA và NVMe SSD

### 5.1. HDD — ổ đĩa từ

HDD sử dụng đĩa quay và đầu đọc/ghi cơ học.

- Đọc tuần tự thường nhanh vì đầu đọc có thể di chuyển dọc vùng dữ liệu liên tiếp.
- Đọc ngẫu nhiên thường chậm do cần seek tới track và chờ sector quay tới vị trí đầu đọc.
- Số lần truy cập rời rạc tăng có thể làm tổng thời gian tăng mạnh.
- Độ trễ phụ thuộc tốc độ quay, vị trí dữ liệu và lịch điều phối I/O.

Do đó, trên HDD, tính cục bộ dữ liệu và giảm random read thường có giá trị rất lớn.

### 5.2. SSD SATA

SSD lưu dữ liệu trong flash NAND, không có đầu đọc cơ học:

- Random read nhanh hơn HDD đáng kể.
- Đọc tuần tự vẫn thường đạt throughput cao.
- Giao tiếp SATA có giới hạn băng thông so với các giao tiếp NVMe hiện đại.
- Bộ điều khiển flash phải ánh xạ địa chỉ logic sang vị trí NAND và quản lý wear leveling, garbage collection.

SSD giảm mạnh chi phí seek cơ học nhưng không khiến random I/O miễn phí.

### 5.3. NVMe SSD

NVMe là giao thức lưu trữ được thiết kế cho thiết bị flash kết nối qua PCIe:

- Hỗ trợ nhiều submission/completion queue và xử lý song song.
- Có thể cung cấp IOPS và throughput cao.
- Độ trễ thấp khi thiết bị và workload được cấu hình phù hợp.
- Vẫn chịu giới hạn bởi NAND, controller, nhiệt độ, dung lượng cache, queue, PCIe và tải ghi.

### 5.4. So sánh khái quát

| Đặc tính | HDD | SSD SATA | NVMe SSD |
|---|---|---|---|
| Cơ chế | Đĩa quay, đầu đọc cơ học | Flash NAND, giao tiếp SATA | Flash NAND, giao tiếp PCIe/NVMe |
| Random read | Chi phí định vị cao | Nhanh hơn HDD nhiều | Thường có khả năng IOPS/độ trễ tốt hơn |
| Sequential throughput | Tốt khi vùng dữ liệu liên tục | Cao nhưng bị giới hạn giao tiếp SATA | Có thể rất cao |
| Song song I/O | Hạn chế bởi cơ học và controller | Theo khả năng controller/giao tiếp | Nhiều queue, song song cao |
| Chi phí mỗi GB | Thường thấp | Cao hơn HDD | Thường cao hơn hoặc tùy phân khúc |

Các mô tả trên là xu hướng, không phải cam kết về tốc độ cụ thể. Một HDD nhanh với dữ liệu tuần tự có thể vượt một SSD yếu trong một workload nhất định; một NVMe đang quá tải hoặc bị giới hạn nhiệt cũng có thể cho kết quả thấp hơn kỳ vọng.

## 6. Locality và cache: vì sao lần đọc sau có thể nhanh hơn?

### 6.1. Temporal locality

**Temporal locality** là xu hướng một dữ liệu vừa được truy cập có khả năng được truy cập lại trong thời gian gần. Ví dụ: ứng dụng thường đọc lại thông tin sản phẩm phổ biến.

Nếu page vẫn còn trong buffer cache hoặc OS page cache, DBMS có thể lấy từ RAM thay vì yêu cầu thiết bị lưu trữ.

### 6.2. Spatial locality

**Spatial locality** là xu hướng dữ liệu gần vị trí vừa truy cập có khả năng được dùng tiếp. Đọc tuần tự tận dụng spatial locality: sau page hiện tại, page kế tiếp có thể cũng cần thiết.

Hệ điều hành và thiết bị có thể dùng **read-ahead/prefetch** để nạp trước vùng dữ liệu tiếp theo, giúp giảm thời gian chờ khi truy vấn tiếp tục đọc tuần tự.

### 6.3. Buffer cache của PostgreSQL

PostgreSQL dùng `shared_buffers` làm vùng đệm page trong bộ nhớ dùng chung của server. Khi page đã có trong buffer, truy vấn có thể đọc từ RAM. Khi chưa có, PostgreSQL cần lấy page từ storage manager; hệ điều hành có thể phục vụ từ page cache trước khi phải truy cập thiết bị.

Do đó:

- **Cache hit:** page đã có trong shared buffers.
- **Cache miss:** page chưa có trong shared buffers, PostgreSQL cần yêu cầu đọc.
- Một lần đọc vào shared buffers có thể vẫn được phục vụ từ cache của hệ điều hành, không nhất thiết là physical disk read.

### 6.4. Cache nóng và cache lạnh

Chạy cùng một truy vấn nhiều lần có thể cho thời gian rất khác:

- Lần đầu đọc nhiều page chưa có trong cache.
- Lần sau nhiều page có thể đã nằm trong shared buffers hoặc OS cache.
- Nếu working set lớn hơn RAM hoặc có workload khác đẩy page ra, cache hit giảm.

Không nên tuyên bố truy vấn “đã tối ưu” chỉ vì lần chạy thứ hai rất nhanh. Khi benchmark, cần xác định mục tiêu là hiệu năng cache nóng, cache lạnh hay trạng thái hỗn hợp gần với production. Không xóa cache hệ điều hành trên máy chủ thật để làm benchmark.

## 7. Sequential Scan và Index Scan trong PostgreSQL

Một câu SQL có thể được thực hiện bằng nhiều kế hoạch vật lý. Hai phương án phổ biến là quét tuần tự bảng và truy cập qua chỉ mục.

### 7.1. Sequential Scan (Seq Scan)

`Seq Scan` đọc các page của bảng theo trình tự quét. Nó phù hợp khi:

- Cần phần lớn hàng của bảng.
- Bảng nhỏ, chi phí quét toàn bảng thấp.
- Điều kiện lọc không chọn lọc (trả về tỷ lệ lớn hàng).
- Dữ liệu không có chỉ mục phù hợp.
- Đọc tuần tự rẻ hơn nhiều lần truy cập page rời rạc.

Ví dụ:

```sql
SELECT COUNT(*)
FROM storage_lab.events;
```

Truy vấn cần xem xét toàn bộ bảng để đếm hàng; quét tuần tự thường là phương án hợp lý, dù kế hoạch chính xác tùy thống kê và cấu hình.

### 7.2. Index Scan

`Index Scan` dùng chỉ mục để tìm khóa phù hợp, sau đó có thể đọc page heap chứa hàng tương ứng.

Ví dụ, nếu chỉ cần một số ít sự kiện của tenant 17 trong một khoảng thời gian:

```sql
SELECT tenant_id, occurred_at, event_type
FROM storage_lab.events
WHERE tenant_id = 17
  AND occurred_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-01-02 00:00:00+00';
```

Nếu có chỉ mục phù hợp và điều kiện trả về ít hàng, index scan có thể tránh đọc phần lớn bảng. Nhưng nếu các hàng khớp nằm rải rác trên nhiều heap page, việc tra cứu có thể tạo nhiều random I/O.

### 7.3. Bitmap Heap Scan

`Bitmap Index Scan` có thể thu thập vị trí tuple phù hợp từ chỉ mục; sau đó `Bitmap Heap Scan` gom các vị trí theo page để đọc heap hiệu quả hơn. Cách này hữu ích ở vùng selectivity trung gian: nhiều hàng khớp hơn index scan nhỏ lẻ nhưng chưa đủ nhiều để quét toàn bảng là tốt nhất.

### 7.4. Không có quy tắc “có index thì luôn nhanh”

| Tình huống | Kế hoạch có thể phù hợp | Lý do |
|---|---|---|
| Bảng nhỏ | Seq Scan | Quét hết bảng rẻ, không cần tra index |
| Trả 0,1% hàng qua khóa chọn lọc | Index Scan | Đọc ít page hơn toàn bảng |
| Trả một tỷ lệ trung bình, page rải rác | Bitmap Heap Scan | Gom vị trí theo page, giảm truy cập lẻ |
| Trả phần lớn bảng | Seq Scan | Đọc tuần tự có thể rẻ hơn tra index và heap nhiều lần |
| Chỉ lấy cột có trong index, page all-visible | Index Only Scan có thể xảy ra | Có thể tránh heap fetch |

Các tỷ lệ 0,1% hay “phần lớn” chỉ minh họa. Điểm hòa vốn phụ thuộc kích thước hàng, số page, mức phân tán, cache, storage, thống kê và chi phí CPU.

## 8. Vì sao Index Scan có thể tạo random I/O?

Một B-tree index lưu khóa và vị trí tuple. Khi tìm một khóa:

1. DBMS đọc các page của B-tree để tìm vùng khóa cần thiết.
2. Index entry cung cấp vị trí tuple trong heap.
3. DBMS đọc heap page tương ứng để lấy các cột chưa có trong index và kiểm tra visibility.

Nếu kết quả gồm nhiều tuple ở các heap page xa nhau, DBMS có thể phải đọc nhiều page rời rạc. Với HDD, chi phí seek cao; với SSD/NVMe, chi phí thấp hơn nhưng vẫn tiêu tốn IOPS, bandwidth và CPU.

### 8.1. Index Only Scan

Nếu truy vấn chỉ cần các cột có sẵn trong index, PostgreSQL có thể dùng `Index Only Scan`. Tuy nhiên, PostgreSQL vẫn phải xác minh tuple có nhìn thấy theo MVCC hay không. **Visibility map** đánh dấu các page đã được xác nhận là all-visible; khi page được đánh dấu phù hợp, PostgreSQL có thể tránh đọc heap cho những tuple đó.

Trong phần lab ở mục 10, chỉ mục `events_tenant_time_idx` được tạo với các khóa `(tenant_id, occurred_at)` và `INCLUDE (event_type)`. Vì truy vấn ví dụ chỉ lấy ba cột này, chỉ mục có thể bao phủ dữ liệu cần trả về. Sau khi dữ liệu ổn định, `VACUUM` có thể giúp cập nhật visibility map; Index Only Scan vẫn không được đảm bảo nếu page chưa all-visible hoặc kế hoạch không có lợi.

### 8.2. Clustering và locality của heap

Nếu các hàng cùng nhóm khóa được lưu gần nhau trên heap, index scan có thể cần ít page rời rạc hơn. PostgreSQL có lệnh `CLUSTER` để sắp xếp lại bảng theo một index tại thời điểm chạy.

```sql
CLUSTER storage_lab.events USING events_tenant_time_idx;
```

Chạy lệnh này sau khi đã tạo bảng và index trong phần lab ở mục 10. `CLUSTER` là thao tác bảo trì có thể tốn I/O, cần khóa mạnh và dung lượng tạm phù hợp; nó **không tự duy trì thứ tự** khi các hàng mới được INSERT/UPDATE sau đó. Không chạy trên production chỉ để thử nghiệm.

## 9. Selectivity, kích thước hàng và chi phí truy cập

### 9.1. Selectivity

**Selectivity** mô tả mức độ chọn lọc của điều kiện, thường có thể hiểu là tỷ lệ hàng thỏa điều kiện so với tổng số hàng.

Ví dụ bảng có 1.000.000 hàng:

- Điều kiện trả 100 hàng: selectivity 0,01%.
- Điều kiện trả 100.000 hàng: selectivity 10%.
- Điều kiện trả 900.000 hàng: selectivity 90%.

Khi chỉ cần ít hàng, index thường có lợi. Khi cần hầu hết bảng, sequential scan có thể nhanh hơn vì tránh hàng loạt lần truy cập heap rời rạc.

### 9.2. Row width (độ rộng hàng)

Một hàng rộng chứa nhiều cột/byte hơn, khiến mỗi page chứa được ít hàng hơn. Cùng số hàng cần đọc, bảng có hàng rộng có thể cần nhiều page hơn.

Nếu truy vấn chỉ cần 2 cột nhưng dùng `SELECT *`, DBMS và ứng dụng có thể phải đọc/truyền nhiều dữ liệu hơn cần thiết. Chọn đúng cột không luôn làm giảm số heap page theo cùng tỷ lệ, nhưng có thể giảm I/O, memory, network và hỗ trợ index-only scan nếu index bao phủ.

### 9.3. Ước lượng chi phí đọc

Một mô hình trực giác:

```text
Thời gian đọc tuần tự
≈ độ trễ khởi động + kích thước dữ liệu / throughput

Thời gian đọc ngẫu nhiên tuần tự hóa
≈ số yêu cầu × latency mỗi yêu cầu
```

Mô hình thứ hai chỉ là xấp xỉ khi yêu cầu phụ thuộc và xử lý gần tuần tự. Nếu có queue depth và song song, nhiều yêu cầu có thể chạy đồng thời; khi đó throughput và latency phụ thuộc cách thiết bị xử lý hàng đợi.

### 9.4. Ví dụ ước lượng

Giả sử cần lấy 10.000 hàng:

- Cách A đọc tuần tự 200 MiB dữ liệu ở 400 MiB/s: thời gian truyền lý tưởng khoảng 0,5 giây.
- Cách B đọc 10.000 page riêng lẻ, mỗi lần 0,2 ms và phụ thuộc tuần tự: thời gian I/O xấp xỉ 2 giây.

Đây là số giả định để minh họa, không phải benchmark phần cứng. Nếu các page đã ở cache, cách B có thể nhanh hơn nhiều; nếu I/O được song song hóa, tổng thời gian cũng thay đổi.

## 10. Tạo dữ liệu lab và quan sát kế hoạch PostgreSQL

Phần này tạo một bảng thử nghiệm với 500.000 sự kiện, mỗi tenant có dữ liệu theo thời gian. Chỉ chạy trong database học tập; dung lượng thực tế phụ thuộc phiên bản, encoding, page layout và storage.

### 10.1. Tạo bảng và nạp dữ liệu

```sql
CREATE SCHEMA storage_lab;

CREATE TABLE storage_lab.events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    payload TEXT NOT NULL
);

INSERT INTO storage_lab.events
    (tenant_id, occurred_at, event_type, payload)
SELECT
    ((g % 100) + 1)::INTEGER,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + g::DOUBLE PRECISION * INTERVAL '1 second',
    CASE
        WHEN g % 5 = 0 THEN 'purchase'
        WHEN g % 5 = 1 THEN 'login'
        ELSE 'view'
    END,
    repeat('x', 200)
FROM generate_series(1, 500000) AS gs(g);
```

Tạo index cho truy vấn theo tenant và khoảng thời gian:

```sql
CREATE INDEX events_tenant_time_idx
ON storage_lab.events (tenant_id, occurred_at)
INCLUDE (event_type);

ANALYZE storage_lab.events;
```

`ANALYZE` cập nhật thống kê để planner ước lượng số hàng. Nếu muốn thử Index Only Scan, có thể chạy `VACUUM (ANALYZE)` sau khi dữ liệu ổn định; việc đạt all-visible còn tùy các cập nhật và trạng thái visibility.

### 10.2. Truy vấn cần đọc phần lớn dữ liệu

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM storage_lab.events;
```

Planner thường cân nhắc Seq Scan hoặc Parallel Seq Scan vì phải xét toàn bảng. Không nên yêu cầu một loại scan cố định: kết quả phụ thuộc thống kê, cấu hình và trạng thái cache.

### 10.3. Truy vấn chọn lọc theo tenant và thời gian

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT tenant_id, occurred_at, event_type
FROM storage_lab.events
WHERE tenant_id = 17
  AND occurred_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-01-02 00:00:00+00';
```

Với index `(tenant_id, occurred_at)`, planner có thể chọn Index Scan, Bitmap Heap Scan hoặc Index Only Scan tùy số hàng ước lượng, visibility map, cache và chi phí. Điều kiện tenant đứng đầu index, sau đó là range thời gian, phù hợp với thứ tự cột của B-tree index.

### 10.4. Đọc EXPLAIN (ANALYZE, BUFFERS)

Các trường thường gặp:

| Trường | Ý nghĩa |
|---|---|
| `Seq Scan` | Quét tuần tự một relation |
| `Index Scan` | Tra index rồi thường đọc heap page cho hàng |
| `Bitmap Index Scan` | Tạo bitmap vị trí tuple từ index |
| `Bitmap Heap Scan` | Đọc heap theo các page được bitmap đánh dấu |
| `Index Only Scan` | Có thể lấy dữ liệu từ index và tránh heap khi visibility cho phép |
| `actual rows` | Số hàng thực tế tại node |
| `loops` | Số lần node được thực thi |
| `Buffers: shared hit` | Page được tìm thấy trong shared buffers |
| `Buffers: shared read` | Page được nạp vào shared buffers; có thể đến từ OS cache hoặc thiết bị |
| `temp read/written` | I/O cho dữ liệu tạm, ví dụ sort/hash vượt bộ nhớ |

**Không đồng nhất `shared read` với physical disk read.** PostgreSQL ghi nhận page phải được đọc vào shared buffers; hệ điều hành có thể đã có page trong cache. Muốn hiểu sâu hơn cần kết hợp thống kê hệ điều hành, thiết bị và các chỉ số I/O khác.

`EXPLAIN` chỉ lập kế hoạch ước lượng; `EXPLAIN ANALYZE` thực thi truy vấn và đo thực tế. Khi so sánh, hãy nhìn cả số hàng ước lượng với số hàng thực tế, `Buffers`, thời gian, số vòng lặp và các node trung gian.

## 11. Tác động của cache và cấu hình planner

### 11.1. random_page_cost và seq_page_cost

PostgreSQL dùng các tham số chi phí planner như:

- `seq_page_cost`: chi phí tương đối của một page đọc tuần tự.
- `random_page_cost`: chi phí tương đối của một page đọc ngẫu nhiên.
- `effective_cache_size`: ước lượng lượng cache có thể sẵn có cho một truy vấn; đây là thông tin cho planner, **không phải vùng RAM PostgreSQL cấp phát**.

Các giá trị này là **đơn vị chi phí tương đối**, không phải mili giây. Chúng ảnh hưởng lựa chọn kế hoạch nhưng không thay đổi tốc độ vật lý của thiết bị.

### 11.2. Vì sao không nên tùy tiện giảm random_page_cost?

SSD/NVMe có random read tốt hơn HDD, nên một số hệ thống có thể cần hiệu chỉnh chi phí planner để phản ánh môi trường thực. Nhưng nếu giảm quá thấp:

- Planner có thể chọn Index Scan cho truy vấn cần quá nhiều hàng.
- Nhiều heap fetch rời rạc có thể đắt hơn Seq Scan.
- Ước lượng cache sai có thể làm quyết định xấu.

Chỉ thay đổi sau khi đo workload đại diện, xem kế hoạch và so sánh trước/sau. Không dùng một bộ giá trị trên mạng như cấu hình tối ưu cho mọi server.

### 11.3. shared_buffers và OS page cache

`shared_buffers` điều khiển bộ nhớ đệm page trong PostgreSQL. Hệ điều hành cũng giữ page cache cho tệp dữ liệu. Tăng `shared_buffers` không tự động làm mọi truy vấn nhanh hơn; có thể giảm cache OS, tăng áp lực bộ nhớ hoặc không giúp nếu working set và workload không phù hợp.

Tối ưu cache cần xem:

- Kích thước working set thường truy cập.
- Tỷ lệ hit/read thực tế.
- Bộ nhớ dành cho các tiến trình khác.
- Mức cạnh tranh cache giữa nhiều bảng/index.
- Dung lượng RAM và giới hạn của môi trường/container.

## 12. Tổ chức dữ liệu để cải thiện locality

### 12.1. Sắp xếp vật lý và CLUSTER

Nếu ứng dụng thường đọc theo `tenant_id` và `occurred_at`, việc dữ liệu có locality theo hai cột này có thể giảm số page cần đọc khi truy vấn range. PostgreSQL `CLUSTER` có thể sắp xếp lại bảng theo index, nhưng không duy trì thứ tự sau các ghi mới.

Việc clustering phù hợp khi:

- Có một pattern truy vấn chủ đạo ổn định.
- Chi phí bảo trì/rewrite bảng chấp nhận được.
- Lợi ích được đo bằng buffer read, latency và throughput.

### 12.2. Partitioning và partition pruning

Với bảng rất lớn theo thời gian, có thể chia partition theo tháng/ngày hoặc tenant tùy workload. Khi điều kiện truy vấn xác định partition cần đọc, **partition pruning** giúp bỏ qua các partition không liên quan.

Partitioning không tự làm mỗi truy vấn nhanh hơn: nếu truy vấn cần toàn bộ lịch sử, DBMS vẫn phải đọc nhiều partition. Cần chọn partition key theo pattern truy vấn và chính sách lưu trữ.

### 12.3. BRIN cho dữ liệu có tương quan vật lý

PostgreSQL BRIN (Block Range Index) lưu tóm tắt giá trị theo các vùng page. Nó có thể rất gọn và hiệu quả cho bảng lớn mà giá trị như timestamp tăng gần theo thứ tự lưu trữ. BRIN thường xác định các block range có thể chứa giá trị, sau đó DBMS đọc và lọc các page đó; nó không trỏ chính xác từng tuple như B-tree.

Nếu dữ liệu được chèn theo thời gian và truy vấn chủ yếu theo khoảng thời gian, BRIN có thể là lựa chọn phù hợp:

```sql
CREATE INDEX events_occurred_at_brin
ON storage_lab.events USING BRIN (occurred_at);
```

Nếu dữ liệu được chèn với thời gian ngẫu nhiên hoặc cập nhật làm mất tương quan, hiệu quả BRIN có thể giảm. Cần đo false positives và số heap block được đọc.

### 12.4. Chỉ đọc những cột cần thiết

`SELECT *` có thể làm tăng lượng dữ liệu đọc, xử lý và truyền qua mạng, đặc biệt khi có cột payload lớn. Chỉ chọn các cột cần dùng giúp:

- Giảm bytes truyền về ứng dụng.
- Giảm áp lực bộ nhớ và xử lý.
- Tăng khả năng sử dụng covering/index-only access nếu index có đủ cột.
- Tránh đọc các dữ liệu lớn không cần thiết trong một số kế hoạch.

Tuy nhiên, projection không đảm bảo số page heap giảm theo tỷ lệ số cột; page chứa tuple vẫn có thể cần được đọc để lấy cột được chọn.

## 13. Ghi dữ liệu: WAL tuần tự và page cập nhật rải rác

Đọc tuần tự/ngẫu nhiên chỉ là một phần của I/O. Với workload ghi, DBMS thường phải phối hợp:

- Ghi WAL để bảo vệ thay đổi trước khi data page được ghi.
- Cập nhật heap page chứa hàng.
- Cập nhật index page tương ứng.
- Ghi page dirty xuống storage theo checkpoint/background writer.
- Ghi dữ liệu tạm khi sort/hash spill ra đĩa.

WAL thường được ghi theo luồng log tuần tự hơn so với vị trí heap/index cập nhật rải rác. Điều này giúp giảm chi phí ghi ngẫu nhiên tại thời điểm commit, nhưng **không xóa bỏ** việc data page và index page cuối cùng cần được ghi.

### 13.1. Cập nhật nhiều hàng rải rác

Một UPDATE trên nhiều khóa ngẫu nhiên có thể làm dirty nhiều page và nhiều index entry. Khi checkpoint hoặc background writer đẩy các page này xuống thiết bị, lượng random write có thể tăng.

### 13.2. Batch và thứ tự ghi

Gộp các thay đổi hợp lý vào transaction/batch có thể giảm overhead round trip và tận dụng group commit. Nhưng batch quá lớn có thể:

- Giữ khóa lâu.
- Tăng WAL và áp lực checkpoint.
- Tăng thời gian rollback.
- Làm tăng lượng dirty page và ảnh hưởng workload khác.

Do đó, kích thước batch cần được đo theo latency, throughput, WAL generation, lock wait và khả năng phục hồi.

## 14. Benchmark và giám sát I/O an toàn

### 14.1. Đo đúng workload

Một bài benchmark hữu ích phải mô tả:

- Tỷ lệ đọc/ghi.
- Kích thước I/O (ví dụ 4 KiB, 8 KiB, 64 KiB).
- Sequential hay random.
- Queue depth và mức đồng thời.
- Cache nóng/lạnh.
- Working set có vừa RAM không.
- Phân vị latency (p50, p95, p99), throughput và IOPS.

Không so sánh hai thiết bị bằng benchmark có kích thước block, queue depth và cache khác nhau.

### 14.2. Công cụ quan sát

| Công cụ/chỉ số | Dùng để hiểu |
|---|---|
| `EXPLAIN (ANALYZE, BUFFERS)` | Kế hoạch SQL, số hàng, shared buffer hit/read, temp I/O |
| `pg_stat_database` | Thống kê block read/hit ở cấp database |
| `pg_statio_user_tables` | Thống kê block hit/read theo bảng |
| `track_io_timing` | Thời gian I/O mà PostgreSQL ghi nhận, có overhead tùy môi trường |
| `pg_stat_io` (PostgreSQL 16+) | Thống kê I/O theo backend/object/context trong các bản hỗ trợ |
| `iostat` hoặc công cụ hệ điều hành tương đương | Utilization, throughput, IOPS, latency/queue của thiết bị |
| `pgbench` | Tạo workload transaction để đo thông lượng và latency DBMS |

Các thống kê có thể tích lũy từ lúc reset hoặc khởi động; cần xem thời gian lấy mẫu và delta trong khoảng đo thay vì chỉ đọc một giá trị tổng.

### 14.3. Quy trình đo đề xuất

1. Chọn truy vấn đại diện và ghi rõ kết quả đúng mong đợi.
2. Chạy `EXPLAIN` để xem kế hoạch ước lượng.
3. Chạy `EXPLAIN (ANALYZE, BUFFERS)` trong môi trường thử nghiệm để xem số hàng và buffer thực tế.
4. Lặp lại để phân biệt cache lạnh và cache nóng; ghi rõ cách tạo từng trạng thái.
5. Theo dõi thiết bị bằng công cụ OS, không chỉ nhìn số liệu DBMS.
6. Thay đổi một yếu tố mỗi lần: index, predicate, partition, cache hoặc cấu hình planner.
7. So sánh p95/p99 latency, throughput, IOPS, buffer read và tài nguyên CPU.
8. Kiểm tra tính đúng dữ liệu và chi phí ghi sau khi thêm index hoặc thay đổi layout.

**Không xóa cache hệ điều hành, dừng database hoặc chạy benchmark phá hủy trên production** nếu không có quy trình bảo trì được phê duyệt. Công cụ benchmark có thể tạo tải I/O lớn và làm ảnh hưởng dịch vụ thật.

## 15. Những hiểu lầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Random I/O chỉ có trên HDD.” | SSD/NVMe cũng có random I/O; chỉ là đặc tính và chi phí khác. |
| “SSD làm sequential và random read có chi phí giống nhau.” | SSD giảm seek cơ học nhưng vẫn có latency, IOPS, queue và giới hạn controller/flash. |
| “Có index thì luôn nhanh hơn Seq Scan.” | Khi cần phần lớn bảng, quét tuần tự có thể rẻ hơn nhiều lần đọc heap rời rạc. |
| “shared read trong EXPLAIN là chắc chắn đọc từ đĩa vật lý.” | Page có thể được phục vụ từ OS page cache. |
| “Index Scan chỉ đọc index.” | Thường phải đọc heap page để lấy hàng và kiểm tra visibility, trừ trường hợp index-only scan phù hợp. |
| “Index Only Scan luôn không đọc heap.” | Visibility map có thể buộc PostgreSQL heap fetch để xác minh tuple. |
| “IOPS cao đồng nghĩa throughput cao.” | Cần biết kích thước mỗi I/O; nhiều I/O nhỏ có thể cho throughput thấp hơn một luồng lớn. |
| “Tăng queue depth luôn giảm latency.” | Queue sâu có thể tăng thông lượng nhưng cũng làm yêu cầu chờ lâu hơn. |
| “Tăng shared_buffers luôn cải thiện tốc độ.” | Hiệu quả tùy working set, RAM, OS cache và workload. |
| “CLUSTER giữ bảng luôn theo thứ tự index.” | CLUSTER sắp xếp lại tại thời điểm chạy, không duy trì thứ tự sau các ghi mới. |
| “Partitioning làm mọi truy vấn nhanh hơn.” | Lợi ích lớn khi pruning loại bỏ được partition không cần; truy vấn toàn bộ vẫn phải đọc dữ liệu cần thiết. |
| “Tối ưu I/O chỉ là chọn ổ đĩa nhanh.” | Index, locality, selectivity, cache, query plan và pattern truy cập đều quan trọng. |

## 16. Bài tập vận dụng

### Bài 1. Phân biệt latency và throughput

Một truy vấn đọc 1 GiB dữ liệu tuần tự. Thiết bị đạt throughput 256 MiB/s. Ước tính thời gian truyền lý tưởng, chưa tính CPU và các chi phí khác. Vì sao đây không phải thời gian bảo đảm của truy vấn?

### Bài 2. Tính throughput từ IOPS

Một workload thực hiện 8.000 IOPS, mỗi thao tác 8 KiB. Tính throughput lý thuyết gần đúng theo MiB/s. Nêu hai yếu tố có thể khiến throughput thực tế khác.

### Bài 3. Chọn kế hoạch scan

Một bảng có 10 triệu hàng:

- Truy vấn A cần 100 hàng theo khóa duy nhất.
- Truy vấn B cần 8 triệu hàng.

Giải thích vì sao Index Scan có thể phù hợp với A, còn Seq Scan có thể phù hợp với B. Vì sao không thể kết luận chỉ dựa trên tỷ lệ hàng mà không xét cache và locality?

### Bài 4. Đọc EXPLAIN

Một kế hoạch có `Buffers: shared hit=900 read=100`. Giải thích ý nghĩa hai số. Vì sao không thể kết luận thiết bị vật lý đã đọc đúng 100 page?

### Bài 5. Chọn index

Bảng sự kiện rất lớn, dữ liệu được ghi gần theo thứ tự thời gian và truy vấn thường lọc theo khoảng thời gian. So sánh B-tree và BRIN trong trường hợp này. Nêu khi nào BRIN có thể kém hiệu quả.

### Bài 6. Đánh giá thay đổi cấu hình

Một DBA giảm `random_page_cost` mạnh để PostgreSQL dùng Index Scan nhiều hơn. Kể hai tình huống thay đổi này có thể làm truy vấn chậm đi và nêu quy trình đo trước/sau phù hợp.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** 1 GiB = 1.024 MiB; thời gian truyền lý tưởng là `1.024 / 256 = 4 giây`. Thời gian thực tế còn phụ thuộc latency khởi động, cache, CPU, xử lý tuple, contention, hệ điều hành và các I/O khác.

**Bài 2.** `8.000 × 8 KiB = 64.000 KiB/s = 62,5 MiB/s`. Kết quả thực tế phụ thuộc latency, queue depth, tỷ lệ đọc/ghi, thiết bị, overhead protocol, cache và khả năng song song.

**Bài 3.** A chỉ cần ít hàng; index giúp định vị trực tiếp. B cần phần lớn bảng; đi qua index rồi đọc nhiều heap page rời rạc có thể đắt hơn đọc tuần tự. Tuy nhiên, cache nóng, dữ liệu được cluster, kích thước hàng và thiết bị có thể thay đổi điểm hòa vốn.

**Bài 4.** `shared hit=900` nghĩa là 900 page được tìm thấy trong shared buffers; `shared read=100` nghĩa là 100 page được nạp vào shared buffers. OS page cache có thể phục vụ các lần đọc đó, nên không thể kết luận có 100 lần đọc vật lý từ thiết bị.

**Bài 5.** B-tree định vị khóa/range chi tiết và phù hợp nhiều kiểu truy vấn chọn lọc; có thể tốn dung lượng và chi phí duy trì. BRIN nhỏ, tóm tắt theo block range, phù hợp bảng lớn có tương quan vật lý với thời gian. Nếu thời gian phân bố ngẫu nhiên hoặc dữ liệu cập nhật làm mất tương quan, BRIN có thể đánh dấu nhiều block không liên quan và phải đọc/lọc nhiều page.

**Bài 6.** Truy vấn trả phần lớn bảng có thể bị planner chọn Index Scan với nhiều heap fetch; dữ liệu phân tán trên HDD hoặc cache lạnh có thể khiến random I/O đắt. Truy vấn có ước lượng selectivity sai hoặc index không bao phủ cũng có thể chọn kế hoạch kém. Quy trình: chọn workload đại diện, lưu kế hoạch và số liệu trước/sau, đo cache nóng/lạnh, p95/p99, buffers, IOPS/throughput và kiểm tra kết quả; chỉ thay đổi cấu hình sau khi có bằng chứng.

</details>

## 17. Tổng kết

- **Sequential I/O** truy cập dữ liệu theo vùng liên tiếp/gần liên tiếp, thường tận dụng read-ahead và throughput; **random I/O** truy cập page rời rạc, nhạy với latency và IOPS.
- HDD chịu chi phí seek cơ học lớn; SSD/NVMe giảm chi phí này nhưng random access vẫn tiêu tốn tài nguyên và không tương đương đọc tuần tự.
- DBMS làm việc theo page và nhiều tầng cache. `shared read` không nhất thiết là physical disk read vì OS page cache có thể phục vụ.
- `Seq Scan`, `Index Scan`, `Bitmap Heap Scan` và `Index Only Scan` là các kế hoạch khác nhau; lựa chọn phụ thuộc selectivity, row width, locality, cache, thống kê và chi phí.
- B-tree, BRIN, partitioning, clustering và việc chọn đúng cột có thể cải thiện locality hoặc giảm page cần đọc, nhưng mỗi lựa chọn có chi phí ghi và bảo trì.
- WAL thường được ghi theo luồng log; heap/index page vẫn cần được ghi về sau. Đọc/ghi tuần tự và ngẫu nhiên cùng tồn tại trong một workload.
- Đo hiệu năng phải xét đồng thời latency, throughput, IOPS, I/O size, queue depth, cache state và kế hoạch thực thi; không tối ưu bằng phỏng đoán.

Khi phân tích một truy vấn chậm, hãy hỏi: **“Nó cần bao nhiêu page, các page nằm gần nhau hay rải rác, page đã ở cache chưa, và kế hoạch đang dùng bao nhiêu lần truy cập?”**. Câu trả lời sẽ giúp quyết định có nên dùng index, thay đổi cách truy vấn, cải thiện locality hay điều chỉnh lưu trữ.
