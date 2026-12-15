# Vùng đệm và mối quan hệ giữa bộ nhớ với thiết bị lưu trữ

Một ứng dụng bán hàng thường xuyên đọc thông tin sản phẩm, cập nhật tồn kho và ghi đơn hàng. Nếu mỗi truy vấn đều phải chờ đọc từng trang dữ liệu từ SSD hoặc ổ đĩa, độ trễ sẽ tăng và thiết bị lưu trữ phải xử lý nhiều yêu cầu lặp lại. DBMS dùng **vùng đệm trong bộ nhớ (buffer pool hoặc buffer cache)** để giữ những trang dữ liệu đang được truy cập, giảm số lần phải đọc lại từ thiết bị lưu trữ.

Nhưng dữ liệu trong RAM có thể biến mất khi mất điện hoặc tiến trình dừng đột ngột. DBMS giữ trang nào trong RAM, khi nào ghi trang xuống đĩa, làm sao bảo đảm giao dịch đã commit không bị mất và vì sao truy vấn có thể đọc dữ liệu từ bộ nhớ dù dữ liệu gốc nằm trên SSD?

Bài học thuộc chương **Lưu trữ dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung kết nối hệ quản trị cơ sở dữ liệu, cấu trúc trang, giao dịch, truy cập đồng thời, chỉ mục và vận hành kho dữ liệu. Sau bài này, người học có thể:

1. Mô tả đường đi của dữ liệu giữa CPU, RAM, cache hệ điều hành và thiết bị lưu trữ.
2. Giải thích buffer pool, buffer frame, page, cache hit/miss, dirty page và cơ chế thay thế trang.
3. Phân biệt việc ghi log giao dịch với việc ghi trang dữ liệu, hiểu vai trò của WAL và checkpoint.
4. Nhận diện tác động của HDD, SSD, bộ nhớ đệm và truy cập ngẫu nhiên/tuần tự.
5. Đọc thống kê bộ đệm, nhận biết giới hạn của cache hit ratio và hướng điều tra hiệu năng.

Các khái niệm dưới đây là mô hình chung. Tên thành phần, kích thước trang, thuật toán thay thế, đường I/O và cách quan sát khác nhau giữa PostgreSQL, MySQL/InnoDB, SQL Server, SQLite và các DBMS khác.

## 1. Vì sao DBMS cần vùng đệm?

Giả sử bảng `products` có hàng triệu bản ghi. Ứng dụng liên tục hỏi giá của một nhóm sản phẩm phổ biến. Nếu DBMS phải đọc cùng một trang từ thiết bị lưu trữ mỗi lần truy vấn, thời gian chờ I/O sẽ lặp lại dù dữ liệu không đổi.

**Vùng đệm (buffer)** là vùng bộ nhớ dùng để giữ dữ liệu đã đọc từ nơi lưu trữ hoặc dữ liệu đang được sửa trước khi ghi trở lại. Với DBMS dựa trên lưu trữ theo trang, vùng đệm thường quản lý các **trang dữ liệu (pages)** hoặc đơn vị I/O tương ứng.

```mermaid
flowchart LR
    A["Ứng dụng / SQL"] --> B["DBMS"]
    B --> C{"Trang đã có trong buffer?"}
    C -->|Có: cache hit| D["Đọc từ RAM"]
    C -->|Không: cache miss| E["Đọc trang từ storage"]
    E --> F["Nạp vào buffer pool"]
    F --> D
    D --> G["Trả kết quả / tiếp tục xử lý"]
```

Nếu trang cần thiết đã nằm trong vùng đệm và còn hợp lệ, DBMS có thể dùng nó mà không phải đọc lại từ thiết bị lưu trữ. Đây là **cache hit**. Nếu trang chưa có, DBMS phải nạp trang từ tầng lưu trữ phù hợp; đây là **cache miss** ở tầng đang xét.

### 1.1. Lợi ích chính

- **Giảm I/O vật lý:** tránh đọc lặp lại cùng dữ liệu từ SSD/HDD khi trang vẫn còn trong bộ nhớ.
- **Giảm độ trễ:** truy cập RAM thường nhanh hơn truy cập thiết bị lưu trữ.
- **Hấp thụ ghi:** DBMS có thể sửa trang trong bộ nhớ và ghi xuống thiết bị theo lịch trình được kiểm soát.
- **Tận dụng locality:** truy vấn thường đọc lặp lại hoặc đọc các trang gần nhau; giữ working set trong RAM có thể tăng hiệu quả.
- **Phối hợp giao dịch:** DBMS có thể quản lý trang đang được nhiều giao dịch truy cập và điều phối việc ghi an toàn.

Buffer pool không loại bỏ hoàn toàn I/O. Khi dữ liệu vượt quá dung lượng bộ đệm, trang bị thay thế, hoặc truy vấn đọc vùng dữ liệu mới, DBMS vẫn phải truy cập thiết bị lưu trữ.

### 1.2. Buffer không phải nơi lưu dữ liệu bền vững cuối cùng

RAM thông thường là bộ nhớ **dễ mất dữ liệu khi mất nguồn** (*volatile memory*). Trang mới sửa trong RAM có thể chưa được ghi xuống tệp dữ liệu. Vì vậy, DBMS cần cơ chế log, đồng bộ I/O và phục hồi sau sự cố để bảo đảm các cam kết giao dịch.

Không nên hiểu “truy vấn đọc được dữ liệu từ buffer” là “dữ liệu chỉ tồn tại trong RAM”. Thông thường trang được nạp từ tệp dữ liệu hoặc được tạo/sửa trong RAM, còn DBMS vẫn quản lý cách đưa trạng thái bền vững xuống thiết bị.

## 2. Bộ nhớ và thiết bị lưu trữ trong một hệ thống cơ sở dữ liệu

Máy tính có nhiều tầng lưu trữ với tốc độ, dung lượng, giá thành và đặc tính mất dữ liệu khác nhau.

| Tầng | Ví dụ | Đặc điểm tổng quát | Vai trò với DBMS |
| --- | --- | --- | --- |
| Thanh ghi CPU | Register | Rất nhỏ, rất nhanh, gắn với xử lý CPU. | Giữ toán hạng và trạng thái thực thi tức thời. |
| Cache CPU | L1/L2/L3 | Nhỏ hơn RAM, giảm độ trễ truy cập dữ liệu/lệnh của CPU. | Phần cứng tự quản lý cache line; không phải buffer pool do DBMS quản lý trực tiếp. |
| RAM | DRAM | Dung lượng lớn hơn cache CPU, nhanh, thường volatile. | Chứa buffer pool, vùng nhớ truy vấn, kết nối và cấu trúc nội bộ DBMS. |
| Cache hệ điều hành | Page cache / filesystem cache | RAM do hệ điều hành dùng để cache nội dung tệp. | Có thể giữ trang tệp DB đã đọc/ghi tùy đường I/O và cấu hình. |
| SSD | SATA SSD, NVMe SSD | Lưu trữ flash không mất dữ liệu khi tắt nguồn theo điều kiện thiết bị; độ trễ thấp hơn HDD trong nhiều workload. | Lưu tệp dữ liệu, log, chỉ mục và bản sao lưu. |
| HDD | Ổ đĩa từ | Dung lượng lớn, chi phí/GB thường thấp, có độ trễ cơ học. | Có thể lưu dữ liệu, log hoặc backup; truy cập ngẫu nhiên thường đắt hơn tuần tự. |
| Lưu trữ mạng/đối tượng | SAN, NAS, object storage | Được truy cập qua mạng hoặc dịch vụ; độ trễ và độ tin cậy tùy hệ thống. | Lưu dữ liệu, backup, archive hoặc tệp DB theo kiến trúc hỗ trợ. |

### 2.1. Vì sao RAM nhanh nhưng không thể thay hoàn toàn SSD/HDD?

RAM thường có độ trễ thấp, nhưng:

- Giá mỗi đơn vị dung lượng cao hơn các tầng lưu trữ dung lượng lớn.
- Dung lượng vật lý bị giới hạn.
- Bộ nhớ DRAM thông thường không giữ dữ liệu sau khi mất nguồn.
- Nhiều bộ dữ liệu có kích thước lớn hơn RAM của máy chủ.

Thiết bị lưu trữ bền vững cung cấp dung lượng lớn hơn và giữ dữ liệu khi tắt nguồn, nhưng có độ trễ truy cập cao hơn RAM. DBMS phối hợp hai loại này: **lưu dữ liệu lâu dài trên thiết bị, giữ phần cần dùng trong bộ nhớ để xử lý nhanh**.

### 2.2. Cache CPU, buffer pool và page cache không giống nhau

Các tầng đều có ý tưởng “giữ bản sao gần nơi sử dụng”, nhưng phạm vi quản lý khác:

- **CPU cache:** phần cứng quản lý các cache line để CPU truy cập nhanh dữ liệu/lệnh.
- **Buffer pool của DBMS:** DBMS quản lý trang dữ liệu, trạng thái dirty, pin, thay thế, khóa/latch và quy tắc ghi log.
- **OS page cache:** hệ điều hành quản lý cache của các trang tệp; có thể tham gia đường I/O của DBMS tùy chế độ truy cập tệp.

Một hệ thống có thể đồng thời có buffer pool của DBMS và page cache của hệ điều hành. Không nên cộng dung lượng hoặc giả định rằng mọi byte trong buffer pool đều là một vùng cache duy nhất của máy.

### 2.3. Đường I/O tùy kiến trúc

Với một số cấu hình, DBMS đọc/ghi tệp qua cơ chế I/O thông thường và có thể tận dụng page cache của hệ điều hành. Một số hệ hỗ trợ direct I/O hoặc cơ chế giảm cache kép. PostgreSQL thường dựa vào cache của hệ điều hành cho tệp dữ liệu trong nhiều cấu hình; InnoDB quản lý buffer pool riêng và có thể dùng các cơ chế I/O tùy nền tảng; SQL Server có buffer pool và đường I/O riêng.

**Không có một đường I/O duy nhất đúng cho mọi DBMS.** Khi phân tích hiệu năng, phải biết DBMS, hệ điều hành, filesystem, cấu hình I/O và loại thiết bị.

## 3. Page, buffer frame và buffer pool

Nhiều DBMS tổ chức dữ liệu trên đĩa thành các **trang (page)**. Một trang là đơn vị lưu trữ/đọc/ghi logic mà DBMS dùng để tổ chức dữ liệu; kích thước và định dạng cụ thể tùy hệ quản trị.

**Buffer frame** là một vị trí trong vùng nhớ có thể chứa một trang. **Buffer pool** là tập hợp các frame và cấu trúc quản lý liên quan.

```mermaid
flowchart TD
    A["Buffer pool trong RAM"] --> B["Frame 0"]
    A --> C["Frame 1"]
    A --> D["Frame 2"]
    A --> E["Frame ..."]
    B --> P1["Page A"]
    C --> P2["Page B"]
    D --> P3["Page C"]
    E --> P4["Page ..."]
```

Khi DBMS nạp trang từ thiết bị lưu trữ, trang được đặt vào một frame. Khi cần nạp thêm trang mà không còn frame trống, DBMS phải tìm frame có thể tái sử dụng, theo thuật toán quản lý bộ đệm.

### 3.1. Trang dữ liệu có thể chứa gì?

Một trang heap/table có thể chứa:

- Header mô tả trang, trạng thái và cấu trúc quản lý.
- Mảng con trỏ/slot xác định vị trí các bản ghi.
- Các tuple/record hoặc phần dữ liệu của bản ghi.
- Vùng trống để phục vụ chèn/cập nhật tùy định dạng.

Trang chỉ mục có thể chứa khóa, con trỏ hoặc thông tin điều hướng tùy loại index. Trang dữ liệu và trang chỉ mục có cấu trúc khác nhau, nhưng đều có thể được DBMS quản lý qua cơ chế buffer.

### 3.2. Kích thước trang không đồng nhất giữa DBMS

Ví dụ phổ biến:

- PostgreSQL dùng block mặc định thường là **8 KiB** trong các bản build thông dụng; kích thước block được xác định khi build.
- InnoDB thường dùng page mặc định **16 KiB**, nhưng có thể cấu hình kích thước trang ở một số môi trường.
- SQL Server có page dữ liệu **8 KiB** theo kiến trúc lưu trữ cơ bản.
- SQLite có kích thước page cấu hình theo database, với các giá trị hợp lệ theo phiên bản/cấu hình.

Các con số trên là ví dụ điển hình, **không phải giả định chung cho mọi database**. Khi đọc thống kê hoặc tính bộ nhớ, phải dùng kích thước trang thực tế của DBMS đang vận hành.

### 3.3. Một bảng không nhất thiết nằm trong một trang

Bảng lớn thường gồm nhiều trang; một hàng có thể nằm trong một trang hoặc được tổ chức qua cơ chế lưu trữ nhiều trang tùy DBMS và kiểu dữ liệu. Chỉ mục cũng có nhiều trang. Vì vậy một truy vấn lọc vài hàng có thể cần:

1. Đọc trang chỉ mục để tìm khóa.
2. Theo con trỏ đến trang dữ liệu.
3. Nạp các trang chưa có trong buffer.
4. Đọc các hàng cần thiết từ những trang đó.

Khi dữ liệu đã nằm trong buffer, các bước đọc trang có thể không cần I/O thiết bị cho từng lần truy vấn.

## 4. Cache hit, cache miss và locality

Khi DBMS cần một trang, nó tra cấu trúc quản lý buffer để xác định trang đã nằm trong bộ nhớ chưa.

- **Cache hit:** trang đã có trong vùng đệm thích hợp; DBMS có thể truy cập bản trong bộ nhớ nếu trạng thái và quyền truy cập cho phép.
- **Cache miss:** trang chưa có trong vùng đệm; DBMS cần nạp trang từ thiết bị lưu trữ hoặc lấy từ một nguồn khác theo kiến trúc.

### 4.1. Ví dụ đơn giản

Giả sử truy vấn A cần trang P1, P2, P3:

| Lần truy cập | Trang cần | Trạng thái trước truy cập | Hành động |
| ---: | --- | --- | --- |
| 1 | P1 | Chưa có | Miss, đọc và nạp P1. |
| 2 | P2 | Chưa có | Miss, đọc và nạp P2. |
| 3 | P1 | Đã có | Hit, dùng P1 trong RAM. |
| 4 | P3 | Chưa có | Miss, đọc và nạp P3. |
| 5 | P2 | Đã có | Hit, dùng P2 trong RAM. |

Trong chuỗi năm lần truy cập này có hai hit và ba miss. Tỷ lệ hit minh họa là:

\[
\text{Hit ratio} = \frac{2}{5} = 40\%
\]

Đây chỉ là ví dụ nhỏ để hiểu khái niệm, không phải cách đo hiệu năng tổng thể của một DBMS thực.

### 4.2. Locality of reference

Hiệu quả cache thường dựa vào hai dạng locality:

- **Temporal locality:** dữ liệu vừa được truy cập có khả năng được truy cập lại sớm. Ví dụ trang chứa thông tin sản phẩm bán chạy.
- **Spatial locality:** dữ liệu gần trang vừa đọc có khả năng được truy cập tiếp. Ví dụ quét một vùng trang liên tiếp trong bảng hoặc chỉ mục.

Một workload có tập trang được truy cập lặp lại và vừa với vùng đệm thường hưởng lợi nhiều. Nếu truy vấn liên tục quét vùng dữ liệu lớn hơn buffer pool, nhiều trang có thể bị thay thế trước khi được dùng lại.

### 4.3. Working set

**Working set** là tập dữ liệu/trang mà workload cần truy cập thường xuyên trong một khoảng thời gian. Nếu working set phù hợp với bộ nhớ khả dụng, tỷ lệ hit có thể cao và I/O vật lý giảm.

Tuy nhiên, không nên chỉ so sánh kích thước toàn bộ database với RAM:

- Cơ sở dữ liệu có thể rất lớn nhưng workload chỉ truy cập một phần nhỏ.
- Một workload có thể chạm nhiều trang khác nhau và làm working set vượt RAM.
- Chỉ mục, trang dữ liệu, vùng nhớ truy vấn và các tiến trình khác cũng tiêu thụ bộ nhớ.
- Dữ liệu có thể đã nằm trong OS page cache dù không nằm trong buffer pool do DBMS quản lý.

**Dung lượng database không bằng working set**, và buffer pool không phải toàn bộ RAM của máy chủ.

## 5. Đọc dữ liệu: từ truy vấn đến thiết bị lưu trữ

Để truy vấn minh họa có thể chạy trong một database thử nghiệm, tạo bảng sản phẩm đơn giản:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
);

INSERT INTO products (product_id, product_name, current_price)
VALUES (7, 'Bàn phím', 450000.00);
```

Một truy vấn như:

```sql
SELECT product_id, product_name, current_price
FROM products
WHERE product_id = 7;
```

có thể được thực hiện qua chỉ mục hoặc quét bảng tùy kế hoạch thực thi. Ở mức khái niệm, đường đọc gồm:

1. DBMS phân tích truy vấn và chọn kế hoạch thực thi.
2. Kế hoạch yêu cầu một hoặc nhiều trang dữ liệu/chỉ mục.
3. Bộ quản lý buffer tra trang trong pool.
4. Nếu hit, DBMS dùng trang trong RAM.
5. Nếu miss, DBMS yêu cầu đọc trang từ tầng lưu trữ theo cơ chế I/O.
6. Trang được nạp vào frame, trạng thái quản lý được cập nhật và thao tác truy vấn tiếp tục.

```mermaid
sequenceDiagram
    participant Q as Query Executor
    participant B as Buffer Manager
    participant M as Buffer Pool (RAM)
    participant S as Storage
    Q->>B: Yêu cầu page_id
    B->>M: Kiểm tra page_id
    alt Trang đã có
        M-->>B: Buffer hit
    else Trang chưa có
        B->>S: Đọc trang
        S-->>B: Nội dung trang
        B->>M: Nạp vào frame
    end
    B-->>Q: Trả quyền truy cập trang
```

Sơ đồ mô tả logic chung; một số DBMS có thêm tầng cache, read-ahead, prefetch, asynchronous I/O hoặc đường xử lý khác.

### 5.1. Logical read và physical read

Trong thống kê DBMS:

- **Logical read** thường chỉ thao tác đọc trang qua bộ nhớ/cache do DBMS quản lý hoặc số lần truy cập trang logic theo định nghĩa riêng của hệ thống.
- **Physical read** thường chỉ việc phải lấy trang từ thiết bị lưu trữ hoặc tầng I/O thấp hơn.

Định nghĩa và bộ đếm cụ thể khác nhau giữa DBMS. Một logical read không đồng nghĩa với một lần đọc SSD; nếu trang đã có trong buffer pool thì thao tác có thể chỉ là truy cập RAM.

### 5.2. Vì sao truy vấn đầu tiên có thể chậm hơn truy vấn sau?

Nếu truy vấn đầu tiên cần các trang chưa có trong bộ đệm, DBMS phải nạp chúng. Truy vấn sau có thể dùng lại các trang còn trong buffer, nên nhanh hơn.

Nhưng không phải lần chạy thứ hai luôn nhanh hơn:

- Trang có thể bị thay thế giữa hai lần chạy.
- Dữ liệu có thể thay đổi hoặc kế hoạch truy vấn khác.
- Các tầng cache và tình trạng thiết bị thay đổi.
- Truy vấn có thể bị giới hạn bởi CPU, khóa, mạng hoặc xử lý sắp xếp thay vì I/O.

Không nên dùng một lần chạy “warm cache” để đại diện mọi tình huống. Benchmark cần ghi rõ trạng thái cache và phương pháp đo.

## 6. Ghi dữ liệu: trang bẩn và write-back

Khi giao dịch cập nhật một hàng, DBMS thường sửa bản trang trong bộ nhớ trước hoặc trong quá trình quản lý ghi. Trang đã bị thay đổi so với bản lưu trữ được gọi là **dirty page (trang bẩn)**.

Tạo bảng tồn kho cho ví dụ:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

INSERT INTO inventory (product_id, stock_qty)
VALUES (7, 10);
```

Ví dụ:

```sql
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7
  AND stock_qty >= 1;
```

Nếu trang chứa hàng sản phẩm 7 đang ở buffer, DBMS có thể sửa trang trong RAM và đánh dấu nó dirty. Việc trang dirty chưa được ghi ngay xuống tệp dữ liệu **không tự động có nghĩa giao dịch chưa commit**; độ bền được bảo vệ bởi cơ chế log và phục hồi phù hợp.

### 6.1. Write-through và write-back

Hai khái niệm tổng quát:

- **Write-through:** cập nhật được chuyển tới tầng lưu trữ đồng thời theo chính sách ghi của cache.
- **Write-back:** thay đổi có thể được giữ trong cache/buffer và ghi xuống tầng lưu trữ sau đó theo lịch trình.

Nhiều DBMS dùng cơ chế buffer/write-back cho trang dữ liệu, kết hợp write-ahead logging hoặc cơ chế log tương ứng. Đây là mô tả khái niệm; chi tiết flush, đồng bộ và đảm bảo durability phụ thuộc DBMS và thiết bị.

### 6.2. Vì sao không ghi ngay từng trang sau mỗi UPDATE?

Ghi trang ngay mỗi lần thay đổi có thể gây:

- Nhiều thao tác I/O nhỏ và lặp lại.
- Ghi cùng một trang nhiều lần trong thời gian ngắn.
- Khó tối ưu việc gom/tuần tự hóa ghi.
- Tăng chi phí chờ thiết bị cho giao dịch.

Buffering cho phép gom nhiều thay đổi lên cùng trang trước khi flush, nhưng DBMS phải có cơ chế bảo đảm phục hồi và nhất quán nếu sự cố xảy ra trước khi trang được ghi.

### 6.3. Dirty page cần được flush khi nào?

DBMS có thể ghi trang bẩn khi:

- Bộ đệm cần frame để nạp trang khác.
- Tiến trình ghi nền chủ động làm sạch một số trang.
- Checkpoint yêu cầu đưa một phần trạng thái trang xuống thiết bị.
- DBMS chuẩn bị shutdown hoặc thực hiện tác vụ bảo trì có kiểm soát.
- Chính sách bộ đệm và áp lực bộ nhớ yêu cầu.

Không phải mọi dirty page đều được ghi ngay tại thời điểm giao dịch commit.

## 7. Write-Ahead Logging: log phải đi trước trang dữ liệu

Một vấn đề cốt lõi: nếu DBMS đã báo giao dịch commit thành công nhưng trang dữ liệu mới chỉ nằm trong RAM, mất điện có thể làm mất nội dung RAM. DBMS cần cách phục hồi để tái tạo thay đổi đã commit.

Với DBMS sử dụng **Write-Ahead Logging (WAL)**, nguyên tắc chung là:

> **Bản ghi log mô tả thay đổi phải được ghi bền vững trước khi trang dữ liệu tương ứng được phép ghi xuống thiết bị lưu trữ.**

WAL cho phép DBMS dùng log để phục hồi thay đổi sau sự cố, thay vì yêu cầu mọi trang dữ liệu phải được ghi ngay mỗi khi commit.

### 7.1. Luồng khái niệm

```mermaid
flowchart TD
    A["UPDATE: sửa trang trong buffer"] --> B["Tạo WAL record mô tả thay đổi"]
    B --> C["Flush WAL đến vị trí commit cần thiết"]
    C --> D["COMMIT được xác nhận"]
    D --> E["Dirty page có thể được ghi xuống data file sau"]
    F["Sự cố"] --> G["Đọc WAL và checkpoint"]
    G --> H["Phục hồi trạng thái database"]
```

Sơ đồ rút gọn để giải thích WAL. Trình tự thực tế còn phụ thuộc group commit, đồng bộ I/O, chế độ durability, replication và DBMS. Không nên hiểu rằng mỗi giao dịch luôn có đúng một lần flush riêng.

### 7.2. Commit không có nghĩa mọi data page đã flush

Trong DBMS có WAL, sau khi commit thành công, log cần thiết có thể đã bền vững trong khi một số trang dữ liệu vẫn còn dirty trong buffer. Nếu hệ thống gặp sự cố, DBMS dùng log để **redo** các thay đổi cần thiết và có thể **undo** những thay đổi chưa commit theo cơ chế phục hồi.

**Chi tiết phục hồi khác nhau giữa các DBMS:** PostgreSQL dùng WAL theo hướng redo và cơ chế visibility/MVCC để giao dịch chưa commit không được xem là đã commit; InnoDB phối hợp redo log và undo log cho phục hồi/rollback. Vì vậy, không nên mô tả mọi DBMS như thể chúng đều thực hiện cùng một thuật toán undo/redo.

Vì vậy:

- **Commit durability** gắn với việc log/metadata cần thiết đã được bảo đảm theo cấu hình.
- **Data page flush** là quá trình ghi trang dữ liệu xuống tệp.
- Hai việc có liên quan nhưng không nhất thiết xảy ra cùng thời điểm.

Nếu tắt hoặc cấu hình yếu cơ chế đồng bộ log, dùng thiết bị không bảo đảm flush hoặc bật chế độ giảm durability, cam kết bền vững có thể thay đổi. Hãy đọc tài liệu DBMS và thiết bị thay vì suy ra chỉ từ việc câu lệnh `COMMIT` trả thành công.

### 7.3. WAL không phải backup

WAL giúp phục hồi theo chuỗi log và điểm kiểm tra, nhưng không thay thế chiến lược backup:

- Backup bảo vệ khả năng khôi phục khi mất/xóa hỏng database hoặc thiết bị.
- WAL hỗ trợ phục hồi giao dịch và có thể hỗ trợ point-in-time recovery khi kết hợp base backup và log phù hợp.
- Cần kiểm tra lưu trữ log, retention, kiểm thử restore và bảo vệ bản backup ở vị trí độc lập.

Một hệ thống có WAL nhưng không có backup được kiểm thử vẫn có nguy cơ mất khả năng phục hồi sau sự cố lớn.

## 8. Checkpoint và quá trình ghi trang nền

**Checkpoint** là một mốc trong cơ chế phục hồi mà DBMS dùng để giới hạn phạm vi công việc cần thiết khi khởi động lại và phối hợp ghi các trang dữ liệu bẩn.

Ở mức khái niệm:

1. DBMS xác định một điểm checkpoint và thông tin log liên quan.
2. Các trang dirty thích hợp được ghi xuống tệp dữ liệu theo cơ chế DBMS.
3. Thông tin checkpoint được ghi lại để quá trình recovery biết trạng thái đã được đồng bộ đến đâu.
4. Khi phục hồi, DBMS có thể bắt đầu từ checkpoint thích hợp thay vì quét lại toàn bộ lịch sử log từ đầu.

### 8.1. Checkpoint không phải COMMIT

| Khái niệm | Mục đích |
| --- | --- |
| `COMMIT` | Xác nhận một giao dịch. |
| `CHECKPOINT` | Tạo mốc phục hồi và hỗ trợ đồng bộ trang/log theo chiến lược DBMS. |
| `FLUSH DIRTY PAGE` | Ghi một trang đã sửa từ buffer xuống tầng lưu trữ. |
| `BACKUP` | Tạo bản sao dữ liệu để khôi phục khi cần. |

Một checkpoint có thể xảy ra khi nhiều giao dịch đang hoạt động. Nó không có nghĩa tất cả giao dịch đó đã commit.

### 8.2. Checkpoint quá dày hoặc quá thưa

Checkpoint và việc ghi trang có chi phí I/O:

- Quá dày hoặc ghi dồn dập có thể tạo áp lực I/O, làm workload đang chạy chậm.
- Quá thưa có thể khiến lượng log cần xử lý khi recovery lớn hơn và yêu cầu nhiều không gian log.
- Một số DBMS dùng checkpoint liên tục hoặc fuzzy checkpoint để phân tán công việc ghi.

Không có một chu kỳ checkpoint tối ưu áp dụng cho mọi hệ thống. Cần dựa trên tốc độ phát sinh log, tốc độ ghi storage, thời gian recovery mong muốn và cấu hình DBMS.

## 9. Quản lý bộ đệm: pin, dirty, replacement và eviction

Buffer pool có dung lượng hữu hạn. Khi cần nạp trang mới mà không còn frame trống, DBMS phải tìm trang có thể loại khỏi buffer.

### 9.1. Các trạng thái thường gặp

| Trạng thái/khái niệm | Ý nghĩa |
| --- | --- |
| **Valid / resident** | Frame đang chứa một trang hợp lệ trong buffer. |
| **Pinned / referenced** | Trang đang được một thao tác sử dụng; không thể tùy tiện tái sử dụng frame đó. |
| **Dirty** | Nội dung trong buffer khác bản trang đã ghi xuống tầng lưu trữ. |
| **Clean** | Trang trong buffer không có thay đổi cần flush theo định nghĩa DBMS. |
| **Victim candidate** | Trang được xem xét thay thế để lấy frame. |
| **Eviction** | Loại trang khỏi buffer để tái sử dụng frame; nếu dirty thì cần xử lý ghi an toàn trước khi tái sử dụng. |

Các tên trạng thái và cách triển khai cụ thể khác nhau. Bảng trên mô tả khái niệm thường gặp, không phải schema catalog chung cho mọi DBMS.

### 9.2. Trang dirty không thể bị bỏ đi như trang clean

Nếu DBMS loại một trang clean, nó có thể nạp lại từ bản đã lưu khi cần. Nếu trang dirty bị loại mà chưa ghi an toàn, các thay đổi trên trang có thể bị mất khỏi đường phục hồi. Vì vậy DBMS phải:

1. Chọn trang có thể thay thế.
2. Nếu trang dirty, bảo đảm WAL cần thiết đã được flush trước theo nguyên tắc WAL.
3. Ghi trang xuống nơi lưu trữ phù hợp.
4. Chỉ sau đó mới tái sử dụng frame theo cơ chế an toàn.

Đây là lý do dirty page management liên hệ trực tiếp với WAL và checkpoint.

### 9.3. LRU và các thuật toán thay thế gần đúng

Một thuật toán khái niệm phổ biến là **Least Recently Used (LRU)**: ưu tiên thay thế trang lâu rồi chưa được dùng. Nhưng workload cơ sở dữ liệu có quét tuần tự lớn, truy vấn phân tích và truy cập song song; LRU thuần có thể bị một lượt quét lớn đẩy các trang hữu ích ra khỏi buffer.

DBMS có thể dùng các chiến lược gần đúng hoặc biến thể:

- LRU-like clock/usage counter.
- Các vùng hoặc danh sách riêng cho loại trang/workload.
- Read-ahead và prefetch.
- Cơ chế bảo vệ working set hoặc giảm tác động của full table scan.

Không nên khẳng định mọi DBMS đều dùng LRU thuần. Hãy xem tài liệu và thống kê đúng hệ đang sử dụng.

### 9.4. Pin và latch

Một thao tác đang đọc/sửa trang cần bảo đảm frame không bị tái sử dụng giữa chừng. DBMS thường có cơ chế tham chiếu/pin để giữ trang trong thời gian sử dụng, và cơ chế **latch** hoặc đồng bộ nội bộ để bảo vệ cấu trúc trang/buffer khỏi truy cập đồng thời không an toàn.

**Latch không giống transaction lock:**

- **Latch** thường bảo vệ cấu trúc bộ nhớ/nội bộ trong thời gian ngắn.
- **Lock** ở mức giao dịch điều phối quyền truy cập logic vào dữ liệu để bảo đảm isolation và quy tắc đồng thời.

Chi tiết từ vựng và cách cài đặt khác nhau giữa DBMS. Người học cần hiểu hai mục đích, tránh dùng chúng thay thế nhau khi đọc tài liệu.

## 10. Buffer pool, truy vấn và chỉ mục

Một truy vấn có thể cần đọc trang chỉ mục và trang dữ liệu. Chỉ mục có thể giảm số trang phải xem, nhưng cũng tiêu thụ bộ nhớ buffer và phát sinh I/O khi cập nhật.

### 10.1. Truy vấn dùng chỉ mục

Tạo bảng đơn hàng tối giản và chỉ mục theo `customer_id`:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 42, TIMESTAMP '2026-12-10 09:00:00', 'confirmed'),
    (1002, 43, TIMESTAMP '2026-12-10 10:00:00', 'draft');

CREATE INDEX idx_orders_customer
ON orders(customer_id);

SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 42;
```

DBMS có thể đọc các trang index để tìm vị trí dữ liệu, rồi đọc trang heap/data tương ứng. Nếu các trang đó nằm trong buffer, truy vấn có thể tránh I/O thiết bị cho những trang ấy.

### 10.2. Index scan không đồng nghĩa ít I/O trong mọi trường hợp

Nếu điều kiện chọn ra rất nhiều hàng và các hàng nằm rải rác trên nhiều trang, DBMS có thể phải đọc nhiều trang dữ liệu sau khi tra index. Quét tuần tự bảng đôi khi hiệu quả hơn.

Kế hoạch thực thi do optimizer chọn dựa vào thống kê, chi phí, cấu hình và ước lượng cardinality. Buffer cache có thể làm thay đổi chi phí I/O ước lượng hoặc thời gian thực tế, nhưng không biến mọi index scan thành lựa chọn tốt.

### 10.3. Chỉ mục cũng cạnh tranh bộ nhớ

Trang chỉ mục thường được cache như trang dữ liệu. Nếu tạo quá nhiều chỉ mục:

- Buffer pool phải chứa thêm trang index.
- INSERT/UPDATE/DELETE phải duy trì nhiều cấu trúc index.
- Tốn dung lượng lưu trữ và có thể tăng write amplification.
- Một workload đọc cụ thể có thể hưởng lợi, nhưng workload ghi hoặc bộ nhớ giới hạn có thể bị ảnh hưởng.

Chọn index dựa trên truy vấn và đo đạc; không tạo index chỉ vì một cột “có vẻ quan trọng”.

## 11. SSD, HDD và kiểu truy cập

Thiết bị lưu trữ ảnh hưởng cách DBMS thực hiện I/O, nhưng không loại bỏ nhu cầu buffer.

### 11.1. HDD: chi phí cơ học của truy cập ngẫu nhiên

HDD có đĩa quay và đầu đọc/ghi cơ học. Truy cập ngẫu nhiên có thể cần di chuyển đầu đọc đến vị trí khác; vì vậy nhiều thao tác nhỏ rải rác thường tốn thời gian hơn một luồng đọc tuần tự cùng lượng dữ liệu.

Buffering, read-ahead và sắp xếp I/O có thể giúp giảm chi phí, nhưng hiệu quả tùy workload và cấu hình RAID/storage.

### 11.2. SSD: độ trễ thấp hơn nhưng không phải RAM

SSD dùng flash, không có đầu đọc cơ học như HDD. Nó thường xử lý truy cập ngẫu nhiên tốt hơn HDD, nhưng:

- Vẫn có độ trễ cao hơn RAM.
- Hiệu năng phụ thuộc giao tiếp (SATA/NVMe), controller, firmware, queue depth và loại workload.
- Ghi flash có đặc tính erase block, garbage collection và write amplification.
- Độ bền, cache bên trong và khả năng bảo vệ dữ liệu khi mất nguồn tùy thiết bị.

Không suy ra mọi SSD có cùng hiệu năng hoặc mọi lần ghi đã được bảo vệ bền vững chỉ vì thiết bị dùng flash.

### 11.3. Truy cập tuần tự và ngẫu nhiên

| Kiểu truy cập | Ví dụ | Đặc điểm thường gặp |
| --- | --- | --- |
| Tuần tự (sequential) | Quét nhiều trang liên tiếp của bảng. | Có thể tận dụng read-ahead và băng thông liên tục. |
| Ngẫu nhiên (random) | Tra nhiều khóa đến các trang rải rác. | Có thể tạo nhiều lần I/O riêng; SSD thường xử lý tốt hơn HDD nhưng vẫn có chi phí. |

Một truy vấn lớn có thể trộn cả hai kiểu: đọc index có tính ngẫu nhiên, rồi đọc nhiều trang dữ liệu. DBMS chọn kế hoạch dựa trên ước lượng và đặc điểm thiết bị.

## 12. Các DBMS quản lý bộ đệm như thế nào?

Các hệ quản trị có cơ chế tương đồng về mục đích nhưng khác tên gọi, cấu trúc và cách quan sát.

| DBMS | Thành phần thường được nhắc đến | Đặc điểm |
| --- | --- | --- |
| PostgreSQL | Shared buffers, OS page cache, WAL buffers | PostgreSQL có shared buffer pool trong shared memory; nhiều cấu hình còn tận dụng page cache của hệ điều hành. |
| MySQL/InnoDB | InnoDB buffer pool, redo log buffer | Buffer pool cache trang dữ liệu và index của InnoDB; redo log hỗ trợ phục hồi. |
| SQL Server | Buffer pool, buffer cache | Quản lý trang trong bộ nhớ; phối hợp lazy writer, checkpoint và transaction log. |
| SQLite | Page cache / pager cache | Thư viện SQLite quản lý cache trang theo kết nối/database connection và cơ chế pager/journal/WAL. |

### 12.1. PostgreSQL: shared_buffers và OS cache

PostgreSQL dùng **shared buffers** làm vùng bộ nhớ chia sẻ giữa các backend để cache trang dữ liệu. Hệ điều hành cũng có thể cache nội dung tệp database trong page cache. Vì thế, một lần đọc có thể:

1. Hit trong shared buffers.
2. Miss ở shared buffers nhưng nội dung có trong OS page cache.
3. Miss ở cả hai tầng và cần thiết bị lưu trữ thực hiện I/O.

Điều này giải thích vì sao bộ đếm block read của PostgreSQL không nhất thiết bằng số lần đọc vật lý thật từ SSD/HDD: hệ điều hành có thể phục vụ yêu cầu từ page cache.

### 12.2. MySQL/InnoDB: buffer pool

InnoDB buffer pool cache trang bảng và chỉ mục, đồng thời quản lý trang dirty, danh sách thay thế và các cấu trúc nội bộ. Khi cần ghi, InnoDB phối hợp redo log, flush trang và checkpoint theo cơ chế của engine.

Trong MySQL, không nhầm **InnoDB buffer pool** với query cache cũ hoặc cache ở ứng dụng. Các phiên bản MySQL hiện đại không còn query cache theo cách của những phiên bản cũ; buffer pool là cache trang lưu trữ của InnoDB.

### 12.3. SQL Server: buffer pool

SQL Server dùng buffer pool để giữ các data/index page. Khi truy vấn cần trang, Database Engine tìm trong buffer pool hoặc đọc từ storage. Các tiến trình quản lý bộ nhớ và ghi nền phối hợp để giải phóng frame, flush trang và hỗ trợ checkpoint.

### 12.4. SQLite: page cache

SQLite là thư viện database nhúng, không có kiến trúc server process/buffer pool chia sẻ giữa nhiều phiên như PostgreSQL theo cùng cách. Pager quản lý page cache trong từng kết nối và phối hợp với journal hoặc WAL để bảo vệ tính nhất quán.

**Không dùng tên tham số của một DBMS để cấu hình DBMS khác.** Ví dụ `shared_buffers` là tham số PostgreSQL; `innodb_buffer_pool_size` thuộc MySQL/InnoDB; SQL Server và SQLite có cách quản lý khác.

## 13. Quan sát và đo lường buffer cache

Không thể đánh giá bộ đệm chỉ bằng cảm giác truy vấn “có vẻ nhanh”. Cần xác định số liệu nào đang đo, khoảng thời gian lấy mẫu và workload.

### 13.1. PostgreSQL: thống kê block hit/read

Ví dụ:

```sql
SELECT
    datname,
    blks_hit,
    blks_read,
    round(
        100.0 * blks_hit /
        NULLIF(blks_hit + blks_read, 0),
        2
    ) AS shared_buffer_hit_pct
FROM pg_stat_database
WHERE datname = current_database();
```

`blks_hit` và `blks_read` trong thống kê database phản ánh lượt truy cập block theo định nghĩa PostgreSQL. Tỷ lệ tính ở đây là **tỷ lệ hit trong shared buffer statistics**, không phải tỷ lệ mọi lần đọc đã được RAM phục vụ trên toàn máy.

Nếu shared buffer miss nhưng OS page cache hit, bộ đếm `blks_read` vẫn có thể tăng dù thiết bị vật lý không thực sự phải đọc. Ngoài ra thống kê tích lũy từ thời điểm reset hoặc khởi động; khi đánh giá, nên so sánh chênh lệch trong một cửa sổ đo thay vì chỉ nhìn tổng từ lâu.

### 13.2. PostgreSQL: xem kích thước shared buffers

```sql
SHOW shared_buffers;
```

Lệnh cho biết cấu hình shared buffer pool. Nó không cho biết tổng RAM có thể được dùng cho cache dữ liệu, vì OS cache, work memory, backend memory và các tiến trình khác cũng sử dụng RAM.

### 13.3. PostgreSQL: xem trang đang nằm trong buffer (mở rộng tùy chọn)

Extension `pg_buffercache` có thể cung cấp thông tin về các trang đang ở shared buffers:

```sql
-- Cần quyền thích hợp và extension đã được cài/cho phép.
CREATE EXTENSION IF NOT EXISTS pg_buffercache;

SELECT
    c.relname,
    count(*) AS cached_pages
FROM pg_buffercache AS b
JOIN pg_class AS c
  ON c.relfilenode = b.relfilenode
WHERE b.reldatabase = (
    SELECT oid
    FROM pg_database
    WHERE datname = current_database()
)
GROUP BY c.relname
ORDER BY cached_pages DESC;
```

Truy vấn trên chỉ là **ví dụ minh họa**, không bao quát mọi trường hợp tablespace, fork, partition hoặc quan hệ catalog; việc ghép theo `relfilenode` đơn giản có thể chưa đủ để phân biệt tất cả đối tượng. Extension cần quyền và có thể không được cài trong môi trường managed service.

### 13.4. MySQL/InnoDB: xem buffer pool

Trong MySQL có thể xem thống kê InnoDB:

```sql
SHOW ENGINE INNODB STATUS;
```

Hoặc truy vấn Performance Schema tùy phiên bản/cấu hình:

```sql
SELECT *
FROM performance_schema.global_status
WHERE VARIABLE_NAME LIKE 'Innodb_buffer_pool%';
```

Tên status variable và mức chi tiết có thể thay đổi theo phiên bản. Khi phân tích, cần xem thêm số trang dirty, read requests, physical reads, pages made young/not young và các thông tin liên quan trong đúng phiên bản MySQL.

### 13.5. Hit ratio cao chưa chắc workload khỏe

Một tỷ lệ hit rất cao có thể gây hiểu nhầm:

- Workload có thể đọc lặp một tập nhỏ trong RAM nhưng vẫn chậm do CPU, lock hoặc network.
- Một số truy vấn quét lớn có thể tạo I/O cao dù tỷ lệ hit tổng thể vẫn tốt.
- Bộ đếm tích lũy dài hạn có thể che giấu một đợt miss gần đây.
- Cache hit của DBMS không phản ánh đầy đủ hit ở OS cache.
- Tỷ lệ cao không nói trang nào đang được giữ, dirty page có tăng không hoặc latency I/O ra sao.

Nên kết hợp hit/read, I/O latency, throughput, CPU, wait events, execution plan, buffer usage và đặc điểm workload.

## 14. Điều chỉnh bộ đệm và các rủi ro

Tăng buffer pool có thể giúp giữ working set lớn hơn, nhưng **không phải càng lớn càng tốt**.

### 14.1. Những điều cần cân nhắc trước khi tăng

1. **RAM thực tế:** chừa bộ nhớ cho hệ điều hành, connection, sort/hash/work memory, background workers và các dịch vụ khác.
2. **Working set:** xác định trang nào được truy cập thường xuyên, workload có ổn định không.
3. **I/O hiện tại:** truy vấn chậm do đọc storage, CPU, khóa, network hay kế hoạch kém?
4. **OS page cache:** DBMS có tận dụng page cache không; có cơ chế direct I/O hoặc cache kép không?
5. **Write pressure:** dirty page và tốc độ flush có đang là nút thắt?
6. **Concurrency:** nhiều session có làm tăng vùng nhớ khác ngoài buffer pool?
7. **Khả năng quan sát:** theo dõi hit/read, page eviction, dirty pages, latency và lỗi OOM sau thay đổi.

### 14.2. Buffer pool quá nhỏ

Khi buffer pool quá nhỏ so với working set:

- Trang được nạp rồi sớm bị đẩy ra.
- Truy vấn sau lại phải nạp trang tương tự.
- Tăng I/O và độ trễ.
- Có thể xuất hiện cache churn hoặc thrashing.

Tuy nhiên, tăng buffer pool không chữa được mọi nguyên nhân: truy vấn thiếu index, quét toàn bảng không cần thiết hoặc kế hoạch thực thi kém vẫn có thể tạo lượng I/O lớn.

### 14.3. Buffer pool quá lớn

Nếu dành quá nhiều RAM cho DBMS:

- Hệ điều hành có thể thiếu bộ nhớ và phải swap.
- Backend/connection và vùng nhớ xử lý truy vấn không đủ.
- Dịch vụ khác trên cùng máy bị áp lực.
- OS page cache bị thu hẹp trong cấu hình cần nó.
- Khởi động hoặc phục hồi có thể tốn thêm thời gian trong một số tình huống.

**Swap không phải phần mở rộng RAM có hiệu năng tương đương.** Một hệ thống database bị swap mạnh thường có độ trễ khó dự đoán.

### 14.4. Cách thử thay đổi an toàn

- Ghi lại cấu hình và số liệu nền.
- Chọn một thay đổi có giả thuyết rõ ràng.
- Thử trên staging hoặc cửa sổ bảo trì phù hợp.
- Chạy workload đại diện, gồm cả warm/cold cache theo mục tiêu đo.
- So sánh latency phân vị, IOPS/throughput, CPU, memory, dirty page và lock waits.
- Theo dõi sau triển khai, có kế hoạch rollback cấu hình nếu kết quả xấu.

Không chỉnh buffer pool dựa vào một chỉ số đơn lẻ hoặc một truy vấn chạy thử.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Buffer pool là nơi lưu dữ liệu bền vững duy nhất.” | Buffer là vùng bộ nhớ tạm; DBMS vẫn cần tệp dữ liệu, log và cơ chế phục hồi. |
| “Cache hit nghĩa là DBMS không đọc dữ liệu.” | DBMS vẫn đọc trang logic, chỉ là không cần nạp trang từ tầng lưu trữ thấp hơn ở lần truy cập đó. |
| “Cache miss luôn đồng nghĩa đọc vật lý từ SSD.” | Có thể miss buffer pool nhưng hit OS page cache hoặc tầng cache khác. |
| “Một transaction COMMIT nghĩa là mọi data page đã ghi xuống data file.” | Với WAL, log cần thiết có thể được flush trước; data page có thể được ghi sau. |
| “Dirty page là dữ liệu sai.” | Dirty chỉ có nghĩa trang trong buffer đã thay đổi so với bản lưu trữ, chưa được flush theo cơ chế tương ứng. |
| “ROLLBACK chỉ đổi trạng thái trong RAM.” | DBMS dùng log/undo/redo phù hợp để bảo đảm trạng thái sau rollback và phục hồi. |
| “Checkpoint là commit tất cả giao dịch.” | Checkpoint là mốc phục hồi/đồng bộ trang, không phải COMMIT. |
| “Buffer pool càng lớn thì database càng nhanh.” | Phải cân đối working set, RAM hệ điều hành, workload, I/O và vùng nhớ khác. |
| “Index scan luôn ít I/O hơn table scan.” | Nếu phải đọc nhiều trang dữ liệu rải rác, table scan có thể rẻ hơn. |
| “Mọi DBMS đều dùng LRU thuần.” | Nhiều DBMS dùng biến thể/chiến lược riêng để xử lý workload khác nhau. |
| “Latch và lock là cùng một thứ.” | Latch bảo vệ cấu trúc nội bộ ngắn hạn; transaction lock điều phối truy cập logic theo isolation. |
| “SSD nhanh nên không cần cache.” | SSD vẫn chậm hơn RAM trong nhiều trường hợp; cache vẫn giảm độ trễ và I/O. |
| “Shared buffers là toàn bộ cache dữ liệu PostgreSQL.” | PostgreSQL còn có thể tận dụng OS page cache và nhiều vùng nhớ khác. |
| “Hit ratio 99% chắc chắn không có vấn đề I/O.” | Bộ đếm tổng hợp có thể che giấu truy vấn chậm hoặc miss ở một nhóm workload. |
| “Tạo index luôn giúp đọc nhanh mà không tốn gì.” | Index dùng dung lượng, buffer và tăng chi phí ghi/bảo trì. |
| “Mất trang dirty thì dữ liệu commit chắc chắn mất.” | WAL và phục hồi được thiết kế để tái tạo thay đổi đã commit nếu cấu hình durability đáp ứng cam kết. |

## 16. Bài tập vận dụng có lời giải

### Bài 1 — Phân biệt buffer và storage

Một bảng có kích thước 100 GB, buffer pool 8 GB. Có thể kết luận chỉ 8 GB dữ liệu được lưu trong database không?

**Đáp án:** Không. Buffer pool chỉ là vùng cache trong RAM; toàn bộ dữ liệu có thể nằm trên thiết bị lưu trữ và một phần trang được giữ trong bộ nhớ.

### Bài 2 — Cache hit

Một truy vấn cần trang P1. P1 đã có trong buffer pool và hợp lệ. Đây là hit hay miss? DBMS có cần đọc P1 từ SSD trong lần truy cập đó không?

**Đáp án:** Đây là **cache hit** ở buffer pool; không cần đọc P1 từ SSD cho lần truy cập ấy.

### Bài 3 — Buffer miss nhưng không physical I/O?

PostgreSQL báo block read tăng. Có thể kết luận chắc chắn SSD đã thực hiện một lần đọc vật lý không?

**Đáp án:** Không. PostgreSQL có thể đọc qua OS page cache; thống kê block read không đồng nghĩa mọi lần đều tới thiết bị vật lý.

### Bài 4 — Working set

Database có 500 GB nhưng workload hằng ngày chủ yếu truy cập 6 GB trang. RAM khả dụng cho DBMS và cache hệ điều hành đủ lớn. Có nhất thiết phải cache toàn bộ 500 GB không?

**Đáp án:** Không. Giữ working set thường dùng có thể mang lại lợi ích lớn; không nhất thiết toàn bộ database phải nằm trong RAM.

### Bài 5 — Dirty page

Sau một UPDATE, trang được sửa trong RAM nhưng chưa flush. Trạng thái đó gọi là gì?

**Đáp án:** Trang **dirty page**. DBMS cần bảo vệ thay đổi qua log và ghi trang xuống storage theo cơ chế phù hợp.

### Bài 6 — WAL

Vì sao DBMS cần ghi log trước khi ghi trang dữ liệu theo nguyên tắc WAL?

**Đáp án:** Để nếu sự cố xảy ra khi trang dữ liệu chưa được flush, DBMS có thể dùng log để phục hồi thay đổi cần thiết, đặc biệt là giao dịch đã commit.

### Bài 7 — COMMIT và data page flush

Một transaction đã COMMIT thành công nhưng một data page vẫn dirty trong buffer. Điều này có nhất thiết là lỗi không?

**Đáp án:** Không. Với WAL, log cần thiết có thể đã bền vững trước, còn data page được ghi sau. Phục hồi dùng log để bảo đảm trạng thái đã commit theo cam kết durability.

### Bài 8 — Checkpoint

Checkpoint có giống COMMIT không?

**Đáp án:** Không. COMMIT xác nhận một transaction; checkpoint hỗ trợ phục hồi và đồng bộ trang/log, có thể xảy ra trong khi các transaction khác vẫn hoạt động.

### Bài 9 — LRU

Một truy vấn quét tuần tự hàng triệu trang có thể ảnh hưởng buffer pool thế nào?

**Đáp án:** Nó có thể đưa nhiều trang vào cache và đẩy các trang thường dùng ra nếu chính sách thay thế không hạn chế tác động của scan. DBMS có thể dùng chiến lược scan-resistant/read-ahead riêng.

### Bài 10 — Index và buffer

Một index scan phải đọc trang index rồi đọc 10.000 trang heap rải rác. Có chắc nhanh hơn quét tuần tự bảng không?

**Đáp án:** Không. Số lần truy cập trang dữ liệu rải rác có thể lớn; optimizer cần so sánh chi phí với sequential scan dựa trên thống kê và thiết bị.

### Bài 11 — Latch và lock

Cơ chế bảo vệ cấu trúc một buffer frame trong lúc thao tác nội bộ thường được gọi là gì? Nó có tương đương transaction lock không?

**Đáp án:** Thường là **latch** hoặc cơ chế đồng bộ nội bộ tương đương; nó không đồng nghĩa transaction lock dùng để điều phối truy cập logic theo isolation.

### Bài 12 — Buffer pool quá lớn

Máy chủ có 32 GB RAM. Nếu cấu hình buffer pool chiếm gần hết 32 GB, còn ứng dụng và OS cần bộ nhớ thì rủi ro nào xuất hiện?

**Đáp án:** Áp lực bộ nhớ, swap, OOM hoặc giảm page cache/không gian cho backend và dịch vụ khác. Cần chừa RAM cho toàn bộ hệ thống.

### Bài 13 — Hit ratio

Một database có shared buffer hit ratio 99,9% nhưng người dùng vẫn báo một báo cáo chậm. Vì sao hit ratio chưa đủ để kết luận?

**Đáp án:** Báo cáo có thể đọc một tập trang mới, quét lớn, bị CPU/lock/network giới hạn hoặc miss ở một workload nhỏ nhưng quan trọng. Cần xem execution plan, I/O latency, wait events và thống kê theo khoảng thời gian.

### Bài 14 — MySQL/InnoDB

Thành phần nào của InnoDB giữ trang dữ liệu và index thường dùng trong RAM?

**Đáp án:** **InnoDB buffer pool**. Nó khác redo log buffer; redo log phục vụ ghi log và phục hồi.

### Bài 15 — Lựa chọn bộ đệm

Một hệ thống có database 2 TB, RAM 64 GB, workload truy cập tập dữ liệu nóng khoảng 20 GB nhưng truy vấn phân tích thỉnh thoảng quét bảng lớn. Nên chỉ dựa vào dung lượng database để đặt buffer pool không?

**Đáp án:** Không. Cần xem working set, RAM còn lại cho OS/connection/query memory, tác động của scan lớn, I/O latency và workload thực tế. Thử cấu hình trên staging, đo hit/read, dirty pages, CPU, swap và thời gian truy vấn trước khi điều chỉnh.

## 17. Checklist vận hành bộ đệm và lưu trữ

Khi điều tra hiệu năng hoặc lên cấu hình:

1. **Xác định DBMS và phiên bản:** PostgreSQL, InnoDB, SQL Server, SQLite hay hệ khác?
2. **Hiểu tầng cache:** buffer pool riêng, OS page cache, cache thiết bị có tham gia không?
3. **Xác định kích thước page:** dùng thông số thật của DBMS, không đoán theo ví dụ.
4. **Xem working set:** trang nào được truy cập thường xuyên, workload có thay đổi theo giờ/ngày không?
5. **Đo I/O:** logical reads, physical reads, latency, throughput và queue depth theo đúng định nghĩa DBMS.
6. **Kiểm tra dirty pages:** tốc độ ghi nền, WAL/redo log, checkpoint và áp lực flush.
7. **Kiểm tra truy vấn:** execution plan, index, số trang cần đọc và độ chọn lọc.
8. **Theo dõi memory pressure:** RAM hệ điều hành, swap, backend/connection, sort/hash và tiến trình khác.
9. **Đánh giá durability:** WAL/redo log, fsync/flush, thiết bị có bảo vệ mất nguồn, cấu hình commit và backup.
10. **Thử nghiệm có kiểm soát:** baseline, workload đại diện, warm/cold cache, phân vị latency và khả năng rollback cấu hình.

## Ghi nhớ

**Vùng đệm giúp DBMS giữ những trang dữ liệu thường dùng trong RAM để giảm truy cập lặp lại tới thiết bị lưu trữ.** Cache hit cho biết trang đã có trong buffer đang xét; cache miss khiến DBMS phải nạp trang từ tầng tiếp theo, nhưng chưa chắc đồng nghĩa một lần đọc vật lý từ SSD/HDD vì có thể còn cache của hệ điều hành.

**Trang đã sửa trong bộ đệm là dirty page.** DBMS có thể ghi trang xuống storage sau đó, nhưng vẫn phải bảo đảm độ bền bằng cơ chế log và phục hồi phù hợp. Với WAL, log cần thiết được ghi bền vững trước khi trang dữ liệu tương ứng được flush; checkpoint hỗ trợ phục hồi nhưng không phải COMMIT.

Không có cấu hình buffer pool tối ưu cho mọi workload. Hãy xem **working set, kích thước trang, I/O, dirty pages, chỉ mục, memory pressure, hệ điều hành và đặc tính thiết bị** cùng nhau. Hiểu mối quan hệ giữa RAM và storage giúp lựa chọn cấu hình hợp lý, điều tra truy vấn chậm và vận hành cơ sở dữ liệu đáng tin cậy.
