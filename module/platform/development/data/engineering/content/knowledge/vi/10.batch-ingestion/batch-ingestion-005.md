# Chia nhỏ đọc dữ liệu và hạn chế ảnh hưởng tới hệ thống nguồn

Một truy vấn xuất toàn bộ bảng có thể giữ kết nối lâu, dùng nhiều I/O và khó chạy lại khi lỗi gần cuối. Chia thành nhiều phần giúp kiểm soát công việc và phục hồi theo phạm vi nhỏ hơn. Tuy nhiên, quá nhiều phần hoặc quá nhiều reader cùng lúc có thể tạo nhiều truy vấn, đọc lặp và làm ứng dụng nguồn chậm hơn.

Trong Data Engineering, chunking — chia nhỏ phạm vi đọc — cần cân đối tính nhất quán, tải nguồn, thời gian và tài nguyên đích. Nó áp dụng cho nạp ban đầu, lô thường kỳ và nạp bù vào kho dữ liệu hoặc lakehouse. Spark, connector, bộ điều phối và các công cụ DataOps cần giữ cùng kế hoạch phạm vi; những mô hình dbt downstream chỉ nên đọc đầu vào đã đủ điều kiện công bố hoặc giao diện có trạng thái rõ.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt chunk, trang, fetch buffer và partition tính toán.
- Chọn cách chia theo khóa, khoảng thời gian, partition nguồn hoặc tệp có căn cứ.
- Giữ không chồng lấn và không bỏ sót trong một phạm vi đã xác định.
- Đánh giá ảnh hưởng của snapshot dài, truy vấn lặp và đọc song song.
- Thiết kế ngân sách kết nối, tốc độ, tài nguyên và cơ chế giảm tải.
- Kiểm chứng đủ phạm vi sau lỗi mà không phải đọc lại toàn bộ lịch sử.

## 2. Những đơn vị khác nhau thường cùng được gọi là một phần

| Đơn vị | Ý nghĩa | Không tự bảo đảm |
|---|---|---|
| Chunk logic | Phạm vi đầu vào có thể định danh, kiểm tra và phục hồi riêng | Một chunk không nhất thiết là một query hoặc một tệp |
| Trang kết quả | Một phần phản hồi của query/API | Không tự ổn định nếu nguồn thay đổi giữa trang |
| Fetch buffer | Lượng driver/client lấy trong một lượt trao đổi | Không tự giới hạn tổng dữ liệu query hoặc tải server |
| Partition tính toán | Đơn vị phân phối công việc cho engine | Không tự bằng partition nguồn hoặc số kết nối thực |
| Tệp đầu ra | Đơn vị lưu trữ sau ghi | Không tự là bằng chứng phạm vi nguồn đã đủ |

Tăng `fetch size` có thể giảm lượt trao đổi, nhưng không biến một truy vấn toàn bảng thành nhiều phạm vi độc lập có checkpoint. Tăng số partition đọc có thể mở thêm kết nối và tạo thêm query, tùy connector.

Phải kiểm tra cách công cụ thực thi các cấu hình, không suy từ tên tham số rằng nguồn sẽ chịu ít tải hơn.

## 3. Xác định phạm vi nguồn trước khi chia

### 3.1. Chọn mục tiêu thu thập

- **Snapshot:** trạng thái tại một mốc hoặc một phiên đọc nhất quán được hỗ trợ.
- **Tập thay đổi:** những thay đổi trong phạm vi vị trí, phiên bản hoặc cơ chế tiến độ nguồn.
- **Phạm vi nghiệp vụ:** một tập ngày, đơn hoặc đối tượng theo hợp đồng.

Ba phạm vi có thể liên quan nhưng không đồng nghĩa. Đọc đơn có ID lớn hơn mốc cũ không tự lấy cập nhật cho các ID nhỏ. Lọc ngày tạo hôm nay không tự lấy sửa hồi tố cho tháng trước.

### 3.2. Tính nhất quán giữa các chunk

Nếu mỗi chunk đọc trạng thái nguồn tại thời điểm riêng, tổng lô có thể không tương ứng một snapshot duy nhất. Một dòng có thể bị sửa khóa chia hoặc chuyển khoảng giữa các lượt đọc.

Cần dùng snapshot/export phù hợp hoặc công bố rõ mức nhất quán thực tế, kèm đối soát và cơ chế thay đổi bổ sung nếu cần. Một transaction hoặc isolation level có tên quen thuộc không tự có cùng hành vi trên mọi nguồn.

Đọc song song nhiều kết nối cần xác minh chúng có cùng snapshot bằng cơ chế được hỗ trợ không. Không cho rằng cùng `capture_id` do client đặt thì server đã giữ cùng trạng thái.

### 3.3. Snapshot dài cũng có chi phí

Ở các hệ thống giữ phiên bản để hỗ trợ đọc nhất quán, một snapshot kéo dài có thể ảnh hưởng việc dọn phiên bản, dung lượng hoặc tài nguyên theo cơ chế của nguồn. Một export dài cũng có thể giữ tài nguyên riêng.

Chia query thành nhiều phần không tự loại chi phí của một snapshot còn mở xuyên suốt. Cần thỏa thuận thời gian tối đa, khung chạy và phương án nếu phải khởi động lại.

## 4. Những cách chia thường gặp

### 4.1. Khoảng khóa có thứ tự

Một khóa duy nhất, không null và ổn định có thể dùng để tạo các khoảng không chồng lấn:

```text
Chunk A: [1000, 2000)
Chunk B: [2000, 3000)
Chunk C: [3000, 4000)
```

Giữ đầu, loại cuối giúp khóa đúng 2000 thuộc B, không A. Các khoảng cần bao phủ đúng phạm vi dự kiến và không bỏ những giá trị ngoài phần đã chọn.

Khoảng ID bằng nhau không có nghĩa số dòng hoặc byte bằng nhau. ID có thể thưa, nhóm gần đây nhiều dữ liệu hơn hoặc bản ghi khác kích thước.

### 4.2. Keyset trong từng phạm vi

Một chunk lớn có thể tiếp tục được đọc theo các trang keyset. Ví dụ PostgreSQL minh họa, với `order_id` là khóa số duy nhất, không null và không đổi trong snapshot đang đọc:

```sql
SELECT
    order_id,
    customer_id,
    order_amount,
    ordered_at
FROM orders
WHERE order_id >= :lower_bound
  AND order_id <  :upper_bound
  AND (:last_seen_id IS NULL OR order_id > :last_seen_id)
ORDER BY order_id
LIMIT :page_size;
```

Các dấu `:` là ký hiệu tham số của client trong ví dụ. Ở trang đầu `last_seen_id` chưa có; các trang sau lấy khóa cuối của phần đã lưu bền. Những mốc phải thuộc cùng snapshot hoặc cơ chế nguồn tương đương đã xác định.

Đây là ví dụ đọc snapshot hữu hạn, không phải thuật toán tăng dần tổng quát. Nếu nguồn sửa một đơn cũ, query dựa trên ID không tự biết đó là thay đổi mới.

Bộ lọc có `OR` và cách bind tham số có thể ảnh hưởng kế hoạch; kiểm chứng trên nguồn thực, có thể dùng nhánh query trang đầu riêng nếu phù hợp. Tính đúng của phạm vi cần giữ trước khi tối ưu biểu thức.

### 4.3. Theo khoảng thời gian

Có thể chia theo ngày, giờ hoặc khoảng cập nhật khi nguồn có cột và chỉ mục/cơ chế truy cập phù hợp. Cần kiểu, múi giờ, độ chính xác và ranh giới rõ.

Một ngày lịch địa phương không luôn giống ngày UTC. Khi chuyển ranh giới, giữ khoảng nửa mở theo instant thích hợp. Không dùng “đến 23:59:59” khi có phần giây lẻ.

Ngày có nhiều dữ liệu có thể cần chia tiếp, còn ngày ít có thể gom trong phạm vi hợp lý. Nếu cột thời gian có thể đổi, phải xem nguy cơ dòng chuyển chunk trong quá trình đọc.

### 4.4. Theo partition nguồn

Nếu nguồn có partition và giao diện xuất/đọc phù hợp, có thể tận dụng phạm vi đó để giảm công việc. Phải biết khóa partition và metadata nguồn đáng tin, không chỉ dựa vào tên thư mục hoặc tên bảng.

Một partition vật lý vẫn có thể quá lớn hoặc lệch tải. Đọc cùng lúc nhiều partition có thể cạnh tranh I/O và tài nguyên dùng chung của nguồn.

### 4.5. Theo hash hoặc bucket

Chia các khóa vào bucket có thể giúp phân phối khi khoảng khóa lệch, nếu nguồn hỗ trợ và truy vấn có kế hoạch hợp lý. Nhưng tính hash trên mọi dòng cho mỗi bucket có thể khiến nhiều truy vấn cùng quét toàn bảng.

Phải xem kế hoạch, cột hoặc cơ chế nguồn. Không chọn hash chỉ vì đầu ra có số dòng tương đối đều mà bỏ qua tổng byte đọc từ nguồn.

### 4.6. Theo tệp hoặc API

Tệp có manifest có thể là một chunk, hoặc một nhóm tệp nếu được định danh và kiểm tra rõ. Không tự cắt byte của CSV hoặc luồng nén tại vị trí bất kỳ: có thể cắt giữa record, ký tự hoặc đơn vị giải nén.

Với API, page size và cursor theo hợp đồng. Phân trang song song chỉ an toàn khi nguồn cho phép các phạm vi độc lập hoặc cơ chế tương ứng, không tự dự đoán cursor kế tiếp.

## 5. OFFSET lớn có thể tạo công việc đọc dư

Một query dùng `OFFSET` thường phải tìm và bỏ những dòng phía trước theo kế hoạch thực thi, chứ không có bảo đảm nhảy tới vị trí mà không đọc. Khi offset tăng, công việc có thể tăng mạnh.

Không phải mọi engine và cấu trúc truy cập đều giống nhau. Cần xem kế hoạch và đo byte/dòng thực. Khi có khóa phù hợp, keyset là ứng viên đáng đánh giá vì biểu diễn tiến độ bằng giá trị khóa thay vì vị trí dễ dịch.

Nhưng chuyển sang keyset không tự sửa nhất quán nếu dữ liệu thay đổi hoặc khóa chia không ổn định. Tối ưu cách đi trang và bảo đảm phạm vi là hai việc cần phối hợp.

## 6. Chọn kích thước chunk

### 6.1. Quá nhỏ và quá lớn

| Lựa chọn | Lợi ích có thể có | Chi phí/rủi ro |
|---|---|---|
| Chunk nhỏ | Giới hạn công việc mỗi lần, phục hồi phạm vi nhỏ | Nhiều query/request, khởi tạo, metadata, checkpoint và tệp |
| Chunk lớn | Giảm overhead cố định theo phần | Query lâu, bộ nhớ/timeout, retry lớn và khó chia tải |

Kích thước theo số dòng chưa đủ khi độ rộng dòng khác nhau. Cần byte, thời gian query, bộ nhớ và biến động. Một số dòng có JSON lớn hoặc trường nhị phân có thể làm chunk vượt tài nguyên dù số dòng chưa đạt ngưỡng.

### 6.2. Buffer toàn phần khác đọc theo luồng

Nếu client giữ toàn chunk trong bộ nhớ, cần tính dữ liệu đã giải mã và cấu trúc đối tượng, không chỉ byte nén. Nếu driver đọc theo luồng và ghi dần, đỉnh bộ nhớ có thể khác đáng kể.

Phải đo cơ chế thật. Đặt `fetch size` nhỏ không bảo đảm driver không buffer toàn query trong một cấu hình khác. Một bước xử lý phía sau cũng có thể gom lại toàn bộ dữ liệu.

### 6.3. Chunk có thể thích nghi nhưng phạm vi phải ổn định

Có thể giảm page size hoặc điều chỉnh những phạm vi chưa bắt đầu theo số đo, nếu nguồn và hợp đồng cho phép. Những phần đã hoàn tất cần giữ định danh và bằng chứng.

Không thay ranh giới của chunk đang đọc rồi dùng checkpoint cũ như thể cùng phạm vi. Khi phải lập kế hoạch lại, ghi phiên bản kế hoạch và cách nối phần đã hoàn tất để tránh thiếu/trùng.

## 7. Ngân sách tải nguồn

### 7.1. Tách những giới hạn

| Ngân sách | Ví dụ cần quản lý |
|---|---|
| Kết nối | Tổng reader hoạt động, kết nối chờ và dự phòng cho ứng dụng |
| Request/query | Tốc độ khởi tạo và số truy vấn đồng thời |
| Băng thông | Tổng byte đọc từ nguồn và qua đường mạng dùng chung |
| CPU/I/O | Công việc lọc, sort, hash, scan và cạnh tranh cache |
| Khóa/phiên | Thời gian giữ transaction/snapshot và các giới hạn nguồn |
| Thời gian | Khung được đọc, deadline lô và thời hạn snapshot/log |
| Phục hồi | Khả năng bắt kịp sau lỗi mà vẫn để nguồn phục vụ ứng dụng |

Các giới hạn phải được phân bổ với chủ sở hữu nguồn và dựa trên số đo. Không có tỷ lệ CPU hoặc số kết nối chung phù hợp mọi hệ thống.

### 7.2. Giới hạn dùng chung giữa các job

Nếu nguồn cho 4 kết nối đọc dữ liệu, trong đó 1 đã dành cho một tác vụ khác, các job của pipeline không được mỗi job tự dùng 4. Cần quản lý tổng theo cùng phạm vi nguồn/tài khoản.

Đừng để autoscaling Spark hoặc retry orchestrator tăng kết nối ngoài ngân sách. Cấu hình worker và số partition đọc phải liên hệ được với số query/kết nối thực mà connector tạo.

### 7.3. Tăng song song không vượt giới hạn cố định

Nếu tổng băng thông hiệu dụng nguồn chỉ là 100 MB/giây, thêm reader không tự đưa tổng lên 400 MB/giây. Song song có thể giúp tận dụng năng lực chưa dùng, nhưng cũng tăng cạnh tranh.

Chọn concurrency sau khi đo đường giới hạn. Không dùng số core đích làm lý do duy nhất để mở cùng số kết nối tới cơ sở dữ liệu vận hành.

## 8. Quan sát tác động lên nguồn và giảm tải

### 8.1. Theo dõi cả ứng dụng nguồn

Metric pipeline nhanh không có nghĩa tác động thấp. Cần xem thời gian đáp ứng ứng dụng, hàng chờ, lock wait, I/O, cache, CPU hoặc những số đo phù hợp nguồn.

Có thể so với baseline và các ngưỡng được thỏa thuận. Phải xét tải nghiệp vụ biến động, không quy mọi thay đổi nguồn cho pipeline hoặc cho rằng không có lỗi query là không có ảnh hưởng.

### 8.2. Cơ chế giảm tải

Một chính sách có thể:

- Giảm số reader mới được khởi chạy.
- Giảm tốc độ hoặc thêm khoảng đợi có kiểm soát.
- Thu nhỏ phần tiếp theo nếu query/buffer quá lớn.
- Tạm dừng ở ranh giới an toàn và tiếp tục sau.
- Chuyển sang cửa sổ hoặc giao diện xuất phù hợp hơn.

Tạm dừng không luôn miễn phí nếu snapshot vẫn mở và giữ tài nguyên. Phải xem có thể tiếp tục cùng snapshot trong bao lâu hoặc phải đóng và tạo capture mới.

### 8.3. Tránh dao động cấu hình

Tăng/giảm theo một metric tức thời có thể làm hệ thống liên tục đổi tải. Cần cửa sổ quan sát, giới hạn thay đổi và cách xác nhận hiệu quả theo nhu cầu thực.

Không nhất thiết xây bộ điều khiển tự động phức tạp. Một cấu hình cố định được đo và một quy trình giảm tải rõ có thể đủ cho nguồn nhỏ, ít biến động.

### 8.4. Replica hoặc export riêng

Đọc replica hoặc dùng bản xuất có thể giảm cạnh tranh trên hệ chính, nhưng cần kiểm tra độ trễ, tải replica, chi phí và tính nhất quán. Replica còn có thể phục vụ failover, nên không được mặc định toàn tài nguyên của nó dành cho nạp dữ liệu.

Nguồn snapshot riêng giúp tách tải đọc trong một số kiến trúc nhưng có vòng đời và độ mới riêng. Đo cả thời gian tạo bản xuất và chuyển dữ liệu, không chỉ thời gian query bản xuất.

## 9. Tiến độ chunk và phục hồi

### 9.1. Một manifest kế hoạch

Có thể quản lý:

```text
capture_id
source_snapshot_id hoặc cơ chế phạm vi tương đương
plan_version
chunk_id
lower_bound / upper_bound hoặc danh sách đối tượng
schema_version
last_durable_position, nếu có đọc nhiều trang
payload_references
observed_count / observed_bytes
status
validation_results
```

Những trường nào nguồn không cung cấp phải được ghi đúng giới hạn. Không đặt một chuỗi tên snapshot rồi suy ra nguồn đã hỗ trợ snapshot thật.

### 9.2. Trạng thái từng chunk

```mermaid
flowchart LR
    A[Planned] --> B[Reading]
    B --> C[Durably captured]
    C --> D[Validated]
    D --> E[Đủ điều kiện hợp nhất/công bố]
    B --> F[Lỗi hoặc tạm dừng có tiến độ]
    F --> B
```

Lỗi sau lưu nhưng trước xác nhận tiến độ có thể tạo đọc lại. Dữ liệu lưu và ledger cần cơ chế phục hồi để nhận diện phần đã có, không bỏ sót và không nhân nghiệp vụ.

### 9.3. Không công bố lô đủ chỉ vì nhiều chunk đã xong

Cần biết danh sách chunk kỳ vọng và tất cả phần bắt buộc đã đạt. 95/96 chunk không tự là “99% dữ liệu” vì chunk có thể khác dung lượng hoặc chứa đối tượng quan trọng khác nhau.

Nếu sản phẩm cho phép dữ liệu một phần, phải có trạng thái và giới hạn rõ. Không làm người dùng tưởng đó là snapshot hoàn chỉnh.

### 9.4. Retry và checkpoint

Retry cùng phạm vi cần giữ định danh và semantics nguồn. Đọc từ snapshot mới là một capture hoặc kế hoạch khác, trừ khi nguồn có bảo đảm nối phù hợp.

Không tiến checkpoint chỉ sau khi đã đọc vào bộ nhớ. Nếu tiến sau lưu bền nhưng trước công bố, cần trạng thái riêng để phần đó không bị bỏ quên downstream. Một mã lần chạy mới không làm dữ liệu nghiệp vụ trở thành dữ liệu mới.

## 10. Ví dụ định lượng kích thước chunk

### 10.1. Dữ kiện học tập

Một bản xuất snapshot hữu hạn có đúng **24 GB**, tức **24.000 MB** theo hệ thập phân. Mô hình giả định:

- Mỗi chunk đều đủ kích thước được chọn; các số dưới đây chia hết.
- Đọc tuần tự, mỗi chunk chịu **2 giây overhead cố định** ngoài thời gian truyền.
- Băng thông hiệu dụng tổng cho dữ liệu là **100 MB/giây** không đổi.
- Overhead và truyền không chồng lấp trong phép tính tuần tự.
- Bỏ qua lỗi, lưu đích, kiểm tra và các khoản khác để phân tích mô hình.

So ba kích thước: 125 MB, 250 MB và 1.000 MB.

### 10.2. Số phần và thời gian tuần tự

```text
Thời gian truyền payload = 24.000 / 100 = 240 giây
```

| Chunk | Số chunk | Overhead tổng | Thời gian mô hình |
|---:|---:|---:|---:|
| 125 MB | 192 | 384 giây | 624 giây = 10 phút 24 giây |
| 250 MB | 96 | 192 giây | 432 giây = 7 phút 12 giây |
| 1.000 MB | 24 | 48 giây | 288 giây = 4 phút 48 giây |

Trong mô hình, chunk lớn giảm overhead. Nhưng đó chưa đủ để chọn 1.000 MB trong sản xuất: query có thể quá lâu, đỉnh bộ nhớ lớn hoặc phạm vi retry quá nặng.

### 10.3. Kịch bản bộ nhớ độc lập

Xét riêng một cấu hình có **2 worker** cùng buffer toàn chunk. Giả sử biểu diễn giải mã chiếm đúng **4 lần byte chunk** và bỏ qua mọi bộ nhớ khác chỉ để tính:

```text
Chunk 250 MB:
2 × 250 × 4 = 2.000 MB

Chunk 1.000 MB:
2 × 1.000 × 4 = 8.000 MB
```

Đây là phần dữ liệu được buffer theo giả định, không phải tổng bộ nhớ của engine. Nếu môi trường chỉ có 4.000 MB dành cho chính phần buffer này, cấu hình 250 MB nằm trong mức đó còn 1.000 MB vượt.

Không lấy thời gian tuần tự ở bảng trước làm thời gian của cấu hình hai worker mà không xây lại mô hình. Overhead có thể chồng lấp, băng thông tổng vẫn cố định và giới hạn nguồn vẫn phải được giữ.

### 10.4. Ý nghĩa cho quyết định

Chunk 250 MB có thể là ứng viên cân đối trong những dữ kiện này, nhưng chưa có đủ bằng chứng về timeout, nguồn, skew và writer. Các số là phép tính học tập, không phải khuyến nghị kích thước chunk chung.

Nếu driver thực sự đọc theo luồng, nhu cầu buffer có thể nhỏ hơn mô hình. Nếu một chunk có bản ghi lớn bất thường hoặc bước downstream gom toàn bộ, nhu cầu có thể cao hơn dự kiến. Cần đo trên đúng đường thực thi.

## 11. Kiểm tra đủ phạm vi và tác động

| Nhóm | Bằng chứng cần có |
|---|---|
| Phạm vi | Các chunk không chồng lấn ngoài chủ đích, bao phủ đúng tập cần đọc |
| Ranh giới | Khóa đúng đầu/cuối thuộc đúng một chunk theo quy tắc |
| Snapshot | Các phần thuộc cùng trạng thái hoặc mức nhất quán được công bố |
| Khóa và phiên bản | Không mất/thừa khóa, đúng phiên bản và tín hiệu xóa cần thiết |
| Giá trị | Kiểu tiền, timestamp và dữ liệu lồng giữ đúng sau chuyển |
| Tiến độ | Lỗi ở các ranh giới lưu/ledger không làm mất hoặc nhân dữ liệu |
| Tải nguồn | Kết nối, I/O, thời gian ứng dụng và các ngân sách đã thỏa thuận |
| Phục hồi | Thời gian tiếp tục/bắt kịp nằm trong mục tiêu và thời hạn nguồn |
| Công bố | Chỉ công bố đủ khi các chunk bắt buộc đạt hoặc có trạng thái tạm rõ |

So tổng đếm chưa đủ: mất một khóa và nhân một khóa khác có thể giữ nguyên số dòng. Đối chiếu tập khóa, số lần xuất hiện và giá trị quan trọng trong cùng phạm vi khi có cơ chế tham chiếu.

Một lô đầy đủ về kỹ thuật vẫn có thể chứa dữ liệu nguồn sai. Kiểm tra cấu trúc và nghiệp vụ tiếp theo vẫn cần được thiết kế theo sản phẩm.

## 12. Phối hợp công cụ và DataOps

Connector đọc cơ sở dữ liệu qua Spark có thể tạo nhiều query theo các phạm vi và cấu hình của nó. Cần xem query, số kết nối và kế hoạch nguồn thực, không chỉ số task trên engine đích.

Bộ điều phối quản lý kế hoạch chunk, giới hạn đồng thời dùng chung, retry và điều kiện công bố. Không cho mỗi task tự mở thêm luồng không được phản ánh trong ngân sách.

Các mô hình dbt có thể tiếp nhận đầu vào đã chuẩn hóa để xây lớp nghiệp vụ; chúng cần biết capture/snapshot và phạm vi lịch sử khi chạy lại. Tên bảng “raw_complete” không thay bằng chứng tất cả chunk đã hoàn tất.

DataOps phiên bản hóa cấu hình chunk, schema, giới hạn nguồn và runbook. Lineage cùng metadata snapshot/lần chạy giúp truy từ đầu ra về phần nguồn và biết những mô hình downstream cần làm mới khi một chunk được sửa hoặc đọc lại.

Không tối ưu chunk một lần rồi coi kết quả bất biến. Theo dõi khi dữ liệu, phân bố, tải nghiệp vụ hoặc connector đổi; đánh giá lại khi các mục tiêu thực tế không còn đạt.

## 13. Bài tập thực hành

### 13.1. Đề bài

Dùng mô hình 24 GB ở phần 10. Xét các câu hỏi và biến thể độc lập:

1. Tính số chunk và thời gian tuần tự cho 250 MB.
2. Nếu chuyển sang 1.000 MB, thời gian mô hình giảm bao nhiêu giây và phần nào tạo mức giảm?
3. Với hai worker buffer toàn chunk và hệ số 4, cấu hình nào trong 250/1.000 MB đáp ứng ngân sách buffer 4.000 MB?
4. Nếu thêm 4 reader nhưng băng thông tổng nguồn vẫn cố định 100 MB/giây, có thể khẳng định thời gian truyền 240 giây giảm bốn lần không?
5. Nguồn cho 4 kết nối đọc, một tác vụ khác đã được dành 1 kết nối. Pipeline có 5 task cùng muốn đọc. Cần giới hạn như thế nào theo phân bổ này?
6. Một chunk đã ghi payload nhưng chưa xác nhận ledger thì worker mất. Cần bảo đảm gì khi tiếp tục?
7. Nêu một trường hợp chunk đều theo khoảng ID nhưng công việc không đều.
8. Có được tự công bố snapshot đầy đủ khi 95/96 chunk đạt không?

### 13.2. Phần tự đối chiếu

**Câu 1:** `24.000/250 = 96` chunk. Truyền 240 giây, overhead `96 × 2 = 192` giây, tổng 432 giây theo giả định tuần tự.

**Câu 2:** 1.000 MB có 24 chunk, overhead 48 giây, tổng 288. Giảm `432 - 288 = 144 giây`, do overhead giảm; payload và băng thông trong mô hình không đổi.

**Câu 3:** 250 MB cần 2.000 MB cho buffer dữ liệu, nằm trong 4.000. 1.000 MB cần 8.000, vượt. Không coi 2.000 là tổng bộ nhớ tiến trình vì bài đã bỏ các khoản khác.

**Câu 4:** Không. Băng thông tổng cố định giữ cận truyền payload 240 giây trong mô hình. Song song có thể chồng một số overhead hoặc tận dụng nguồn tốt hơn nếu trước chưa đạt mức đó, nhưng không tự nhân giới hạn chung.

**Câu 5:** Pipeline còn tối đa 3 kết nối trong phân bổ này, không phải mỗi task được dùng 3 hay 4. Cần điều phối tổng 5 task chờ/chạy theo giới hạn, cùng những ngân sách CPU/I/O khác nếu có. Dữ kiện kết nối chưa chứng minh 3 reader là mức tối ưu.

**Câu 6:** Tra hoặc ghi lại cùng định danh chunk/phạm vi để nhận ra payload bền và không bỏ dữ liệu, không đăng ký/cộng lại nghiệp vụ. Nếu phải đọc lại, phải giữ semantics snapshot hoặc công bố đó là capture mới theo kế hoạch. Phục hồi tiến độ không dựa vào dữ liệu chỉ còn trong bộ nhớ đã mất.

**Câu 7:** Các ID có khoảng trống không đều; phần gần đây dày hơn; một nhóm có blob/JSON lớn; hoặc một khoảng có những dòng cần query tốn I/O hơn. Cần số dòng, byte và kế hoạch/thời gian để đánh giá, không chỉ độ dài khoảng số.

**Câu 8:** Không nếu hợp đồng yêu cầu toàn bộ 96 phần. Cần xử lý phần thiếu hoặc công bố trạng thái dữ liệu một phần khi sản phẩm cho phép. Không suy 95/96 là tỷ lệ bản ghi đầy đủ nếu chunk có dung lượng/đối tượng khác nhau.

## 14. Câu hỏi tự kiểm tra

- Vì sao giảm fetch buffer không tự làm query nguồn nhẹ hơn tương ứng?
- Chia nhiều kết nối đọc làm thay đổi yêu cầu snapshot như thế nào?
- Một snapshot kéo dài có thể giữ tài nguyên nào của nguồn dù từng query nhỏ?
- Khi nào chia hash tạo tải scan lớn hơn lợi ích cân bằng?
- Cần metric nào để biết pipeline nhanh hơn nhưng ứng dụng nguồn bị ảnh hưởng?
- Khi phải đổi ranh giới chunk giữa capture, bằng chứng nào giúp chứng minh không thiếu/trùng?

Chia nhỏ đọc có hiệu quả khi phạm vi, tiến độ và ngân sách nguồn được quản lý cùng nhau. Khi đo cả overhead lẫn tác động nguồn, giữ snapshot phù hợp và phục hồi theo phần bền, Data Engineer có thể thu dữ liệu trong mức phục vụ cần thiết mà không đẩy chi phí ẩn sang hệ thống vận hành.