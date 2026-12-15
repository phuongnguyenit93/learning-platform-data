# Giới hạn giữa mô hình lưu trữ chung với chi tiết từng hệ quản trị

> **Chương:** Lưu trữ dữ liệu  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Khi thiết kế một hệ thống học trực tuyến, nhóm phát triển có thể mô tả dữ liệu ở mức chung: học viên có mã duy nhất, khóa học có nhiều lượt đăng ký, mỗi lượt đăng ký thuộc về một học viên và một khóa học. Mô hình này vẫn có ý nghĩa dù hệ thống chạy trên PostgreSQL, MySQL, SQL Server, Oracle Database hay SQLite.

Nhưng khi triển khai, nhóm phải chọn những chi tiết cụ thể: kiểu dữ liệu nào, chỉ mục nào, cách phân vùng bảng, dung lượng trang dữ liệu, cách ghi log giao dịch, cách sao lưu và cách khôi phục. Những lựa chọn này **không hoàn toàn giống nhau giữa các hệ quản trị**.

Đó là ranh giới cần hiểu: **mô hình lưu trữ chung mô tả dữ liệu và các bảo đảm mà ứng dụng cần; chi tiết từng DBMS mô tả cách một sản phẩm cụ thể tổ chức, lưu, bảo vệ và truy xuất dữ liệu để cung cấp những bảo đảm đó**. Mô hình chung giúp thiết kế và giao tiếp; nó không phải bản mô tả chính xác cách dữ liệu nằm trên đĩa.

Bài học thuộc mô-đun **DATABASE_FUNDAMENTALS**, liên hệ với mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc, SQL, giao dịch, chỉ mục, kết nối và vận hành kho dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt mô hình dữ liệu logic, mô hình lưu trữ khái niệm và cách tổ chức vật lý của một DBMS.
2. Giải thích vì sao cùng một mô hình bảng có thể được triển khai bằng cấu trúc trang, tệp, chỉ mục và log khác nhau.
3. Nhận biết những khái niệm có thể dùng chung như hàng, cột, khóa, ràng buộc, giao dịch và chỉ mục, đồng thời xác định phần nào phụ thuộc sản phẩm.
4. Mô tả ở mức khái niệm đường đi của thao tác đọc/ghi từ ứng dụng qua DBMS tới bộ nhớ và thiết bị lưu trữ.
5. So sánh một số khác biệt lưu trữ tiêu biểu của PostgreSQL, MySQL/InnoDB, SQL Server, Oracle Database và SQLite.
6. Phân biệt lưu trữ theo hàng và theo cột, chỉ mục, phân vùng, bộ đệm, log giao dịch, bản sao và bản sao lưu.
7. Chọn cách thiết kế dữ liệu có tính di động hợp lý mà vẫn tận dụng được khả năng riêng của DBMS khi cần.
8. Đánh giá rủi ro khi giả định một chi tiết vật lý hoặc tính năng của một DBMS đúng với mọi hệ quản trị.

## 1. Ranh giới giữa mô hình chung và triển khai cụ thể

### 1.1. Mô hình chung trả lời câu hỏi nghiệp vụ cần lưu gì

Mô hình dữ liệu logic mô tả những thực thể và quan hệ có ý nghĩa đối với ứng dụng. Ví dụ hệ thống học trực tuyến có:

- **Student:** học viên, được định danh bằng `student_id`.
- **Course:** khóa học, được định danh bằng `course_id`.
- **Enrollment:** lượt đăng ký, liên kết một học viên với một khóa học.
- **Ràng buộc:** email học viên không trùng; một học viên không đăng ký cùng khóa hai lần; khóa ngoại phải tham chiếu đến hàng tồn tại.

Mô hình này chưa quyết định dữ liệu sẽ nằm trong một tệp hay nhiều tệp, một trang có bao nhiêu byte, chỉ mục là B-tree hay cấu trúc khác, hoặc DBMS ghi log ra sao.

### 1.2. DBMS quyết định cách thực thi mô hình

Một khi chọn hệ quản trị, mô hình logic được chuyển thành cấu trúc mà sản phẩm hỗ trợ. Ví dụ:

- Kiểu dữ liệu logic “số nguyên định danh” có thể ánh xạ sang kiểu cụ thể khác nhau.
- Khóa chính có thể được tổ chức thành chỉ mục clustered hoặc một chỉ mục riêng tùy DBMS.
- Một chỉ mục có thể là B-tree, hash, bitmap, inverted index hoặc cấu trúc đặc thù.
- Dữ liệu có thể được tổ chức trong heap, clustered table, segment hoặc B-tree.
- Giao dịch có thể dựa trên MVCC, undo record, transaction log hoặc cơ chế kết hợp.
- Phục hồi sau sự cố có thể dùng WAL, redo log, undo log, rollback journal hoặc cơ chế khác.

Những lựa chọn đó tác động đến hiệu năng, dung lượng, bảo trì, sao lưu và cách ứng dụng phải xử lý lỗi.

### 1.3. Ba lớp nên tách biệt

```mermaid
flowchart TB
    A["Mô hình nghiệp vụ / logic\nStudent, Course, Enrollment"]
    B["Mô hình dữ liệu của DBMS\nBảng, cột, kiểu, khóa, ràng buộc"]
    C["Tổ chức lưu trữ vật lý\nTrang, tệp, chỉ mục, log, bộ đệm"]
    D["Hạ tầng\nHệ điều hành, filesystem, thiết bị lưu trữ"]
    A --> B --> C --> D
```

- **Lớp logic:** mô tả dữ liệu có nghĩa gì và quan hệ nào phải đúng.
- **Lớp triển khai DBMS:** mô tả đối tượng và tính năng mà sản phẩm cung cấp.
- **Lớp vật lý/hạ tầng:** mô tả cách byte được tổ chức, ghi, đọc và bảo vệ trên môi trường chạy.

Một ứng dụng có thể giữ mô hình logic ổn định khi đổi DBMS, nhưng phần triển khai và vận hành thường cần điều chỉnh.

## 2. Kiến trúc ba mức và tính độc lập dữ liệu

Một cách diễn giải kinh điển trong cơ sở dữ liệu là kiến trúc ba mức:

- **Mức ngoài (external):** những góc nhìn dữ liệu mà từng người dùng hoặc ứng dụng cần.
- **Mức khái niệm (conceptual):** mô hình logic tổng thể của dữ liệu và quan hệ.
- **Mức trong (internal):** cách DBMS tổ chức dữ liệu để lưu và truy cập.

```mermaid
flowchart TB
    U1["Ứng dụng học viên"]
    U2["Báo cáo"]
    U3["Dịch vụ đăng ký"]
    E1["View / API học viên"]
    E2["View báo cáo"]
    E3["Giao diện ghi đăng ký"]
    C["Mô hình logic chung\nStudent - Course - Enrollment"]
    I["Mô hình vật lý của DBMS\nTrang, chỉ mục, tệp, log"]
    U1 --> E1
    U2 --> E2
    U3 --> E3
    E1 --> C
    E2 --> C
    E3 --> C
    C --> I
```

**Độc lập dữ liệu logic** là khả năng thay đổi một phần mô hình logic mà ít ảnh hưởng đến góc nhìn ngoài, nếu có lớp ánh xạ thích hợp. **Độc lập dữ liệu vật lý** là khả năng thay đổi cách tổ chức vật lý mà không phải thay đổi mô hình logic hoặc ứng dụng ở mức tương ứng.

Ví dụ, thêm một chỉ mục trên `enrollments(course_id)` có thể làm thay đổi cách DBMS truy cập dữ liệu mà không thay đổi cấu trúc logic hoặc câu SQL của ứng dụng. Đây là một ví dụ gần gũi về độc lập vật lý.

Tuy nhiên, độc lập không tuyệt đối:

- Thay đổi kiểu dữ liệu hoặc ý nghĩa cột có thể buộc ứng dụng sửa.
- Đổi cách phân vùng có thể ảnh hưởng kế hoạch truy vấn và cách quản trị.
- Dùng cú pháp riêng của DBMS làm giảm tính di động.
- Thay đổi chính sách phân quyền hoặc collation có thể ảnh hưởng hành vi ứng dụng.
- Chuyển dữ liệu sang hệ thống khác có thể cần ánh xạ, chuyển đổi và kiểm thử.

## 3. Những khái niệm lưu trữ có thể dùng chung

Một số khái niệm có giá trị ở mức mô hình chung, dù cách cài đặt cụ thể khác nhau.

| Khái niệm | Ý nghĩa chung | Chi tiết có thể phụ thuộc DBMS |
|---|---|---|
| **Bảng / collection** | Nhóm dữ liệu có cấu trúc theo mô hình đã chọn | Cách tổ chức vật lý, loại lưu trữ, giới hạn kích thước |
| **Hàng / bản ghi** | Một thực thể hoặc một sự kiện dữ liệu | Cách mã hóa, header, vị trí và phiên bản vật lý |
| **Cột / thuộc tính** | Một giá trị có tên và kiểu | Kiểu cụ thể, độ dài, encoding, nén |
| **Khóa chính** | Định danh duy nhất hàng trong mô hình quan hệ | Có thể là clustered index, unique index hoặc cấu trúc khác |
| **Khóa ngoại** | Ràng buộc tham chiếu giữa các bảng | Cú pháp, hành vi cascade, hỗ trợ/giới hạn theo engine |
| **Chỉ mục** | Cấu trúc phụ giúp tìm dữ liệu hiệu quả | Loại chỉ mục, thuật toán, thứ tự lưu và cách bảo trì |
| **Giao dịch** | Nhóm thao tác cần được quản lý cùng nhau | Cơ chế khóa, MVCC, log, isolation và DDL transaction |
| **Phân vùng** | Chia dữ liệu thành các phần theo quy tắc | Cú pháp, loại partition, pruning và giới hạn |
| **Sao lưu** | Bản lưu để khôi phục dữ liệu | Công cụ, định dạng, phạm vi và chiến lược nhất quán |

Các khái niệm chung giúp mô tả yêu cầu. Nhưng khi triển khai phải kiểm tra **DBMS cụ thể có hỗ trợ đúng hành vi cần thiết hay không**.

### 3.1. Mô hình quan hệ không đồng nghĩa một cách lưu vật lý

Một bảng quan hệ có hàng và cột ở mức logic. Điều đó không buộc DBMS phải lưu toàn bộ hàng liên tiếp trong một vùng đĩa duy nhất, cũng không buộc mọi cột phải nằm cạnh nhau trong cùng một tệp.

DBMS có thể:

- Lưu hàng trong trang dữ liệu và dùng chỉ mục phụ.
- Tổ chức bảng theo chỉ mục clustered.
- Lưu dữ liệu trong các segment/tablespace.
- Dùng định dạng cột cho một số đối tượng hoặc workload.
- Phân tán dữ liệu qua nhiều tệp hoặc thiết bị.
- Nén dữ liệu và lưu phần lớn giá trị ngoài trang.

**Hàng và cột là cấu trúc logic**; cách sắp xếp byte là quyết định vật lý.

### 3.2. Mô hình phi quan hệ cũng có nhiều cách triển khai

Một document database có thể lưu tài liệu JSON/BSON; key-value store có thể lưu cặp khóa–giá trị; wide-column store có thể tổ chức theo partition key và clustering key; graph database có thể lưu node và edge bằng cấu trúc chuyên biệt.

Không nên suy ra tất cả hệ NoSQL đều lưu JSON, đều không có giao dịch, hoặc đều không có schema. Mỗi sản phẩm có mô hình dữ liệu, chỉ mục, giao dịch, phân vùng và giới hạn riêng.

## 4. Từ câu SQL tới dữ liệu vật lý

Khi ứng dụng gửi câu SQL, DBMS không nhất thiết đọc một tệp từ đầu đến cuối. Một đường đi khái quát:

1. **Nhận câu lệnh:** driver gửi SQL và tham số qua kết nối.
2. **Phân tích và kiểm tra:** DBMS kiểm tra cú pháp, đối tượng, kiểu và quyền.
3. **Lập kế hoạch:** bộ tối ưu chọn cách truy cập, JOIN, lọc và sắp xếp.
4. **Thực thi:** executor yêu cầu dữ liệu từ storage manager.
5. **Bộ đệm:** dữ liệu có thể đã ở memory cache; nếu chưa, DBMS đọc từ tầng lưu trữ.
6. **Xử lý giao dịch:** áp dụng khóa/MVCC và các quy tắc cô lập.
7. **Ghi thay đổi:** cập nhật trang/buffer và ghi thông tin phục hồi theo cơ chế DBMS.
8. **Commit:** xác nhận giao dịch theo bảo đảm durability đã cấu hình.
9. **Trả kết quả:** gửi hàng dữ liệu hoặc trạng thái thành công/lỗi về ứng dụng.

```mermaid
flowchart TD
    A["Ứng dụng / Driver"]
    B["Parser, quyền và bộ tối ưu"]
    C["Executor"]
    D["Buffer / Cache"]
    E["Storage manager"]
    F["Tệp dữ liệu / Trang / Chỉ mục"]
    G["Transaction log / Recovery"]
    H["Kết quả / Commit"]
    A --> B --> C --> D
    D <--> E
    E <--> F
    E <--> G
    G --> H
    D --> H
```

Đây là mô hình khái niệm. Thứ tự thực thi vật lý, việc ghi trang, log và commit được tối ưu khác nhau theo DBMS và cấu hình.

## 5. Trang, khối, tệp và vùng lưu trữ

### 5.1. Vì sao DBMS dùng page/block?

Thiết bị lưu trữ thường đọc/ghi theo đơn vị khối. DBMS tổ chức dữ liệu thành các **trang (page)** hoặc đơn vị tương đương để quản lý I/O, không gian trống, chỉ mục và cập nhật.

Một trang khái niệm có thể chứa:

- Header mô tả trang.
- Danh sách vị trí hoặc slot của bản ghi.
- Dữ liệu hàng hoặc mục chỉ mục.
- Phần trống để chèn/cập nhật.
- Thông tin phiên bản hoặc quản lý không gian tùy sản phẩm.

```mermaid
flowchart TB
    P["Một trang dữ liệu (minh họa)"]
    P --> H["Header trang"]
    P --> S["Directory / slot"]
    P --> R1["Bản ghi A"]
    P --> R2["Bản ghi B"]
    P --> F["Vùng trống"]
```

Sơ đồ không phải định dạng nhị phân chung. Vị trí header, slot, record, checksum, visibility map hay free-space map khác nhau theo DBMS.

### 5.2. Page size không phải hằng số chung

Không được giả định mọi DBMS dùng cùng kích thước trang. PostgreSQL thường dùng page 8 KiB trong bản build phổ biến; SQL Server có page 8 KiB; InnoDB có kích thước page mặc định thường là 16 KiB nhưng có thể cấu hình ở mức instance khi khởi tạo; Oracle block size được chọn khi tạo database và có thể có nhiều block size; SQLite page size có các giá trị cấu hình và mặc định phụ thuộc phiên bản/cơ sở dữ liệu.

Những con số này là **đặc điểm sản phẩm/cấu hình**, không phải thuộc tính của mô hình quan hệ. Khi thiết kế ứng dụng, thường nên quan tâm đến kích thước hàng, truy vấn, chỉ mục và hiệu năng đo được hơn là giả định kích thước trang.

### 5.3. File, tablespace, segment và database file

Các thuật ngữ có vẻ tương tự nhưng không đồng nghĩa hoàn toàn:

- **File:** tệp hệ điều hành hoặc đối tượng tệp do DBMS quản lý.
- **Tablespace:** lớp tổ chức vùng lưu trữ logic ở một số DBMS; có thể ánh xạ tới một hoặc nhiều tệp.
- **Segment:** vùng lưu trữ của một đối tượng hoặc phần đối tượng trong một số DBMS.
- **Database file:** tệp dữ liệu do DBMS quản lý, có thể chứa nhiều trang/đối tượng.

PostgreSQL, MySQL, SQL Server và Oracle có cách ánh xạ khác nhau giữa database, tablespace/filegroup/datafile, relation và file. SQLite thường lưu một database trong một tệp chính cùng các tệp phụ khi dùng journal/WAL. **Không dùng các thuật ngữ này như từ đồng nghĩa xuyên DBMS.**

## 6. Lưu trữ theo hàng và theo cột

### 6.1. Row-oriented storage

Trong mô hình lưu theo hàng, các giá trị của một bản ghi thường được tổ chức gần nhau. Điều này phù hợp với workload giao dịch thường đọc/ghi một hàng hoặc một nhóm cột của một số hàng.

Ví dụ một đơn đăng ký có:

```text
enrollment_id | student_id | course_id | status | enrolled_at
1001          | 101        | 501       | ACTIVE | 2026-12-01
```

Khi lấy toàn bộ thông tin một lượt đăng ký, bố trí theo hàng thường có lợi vì các giá trị liên quan đến bản ghi được truy cập cùng nhau.

### 6.2. Column-oriented storage

Trong lưu trữ theo cột, các giá trị của cùng một cột được nhóm gần nhau hơn. Khi phân tích hàng triệu bản ghi nhưng chỉ cần `course_id`, `status` và `fee_vnd`, hệ thống có thể tránh đọc nhiều cột không cần thiết và tận dụng nén theo kiểu dữ liệu.

Ví dụ một truy vấn phân tích:

```sql
SELECT course_id, COUNT(*), SUM(fee_vnd)
FROM enrollments
WHERE status = 'COMPLETED'
GROUP BY course_id;
```

Với workload phân tích, columnar layout có thể giảm I/O và tăng hiệu quả vectorized execution. Nhưng ghi một hàng riêng lẻ hoặc cập nhật liên tục có thể cần cơ chế khác và chi phí khác.

### 6.3. So sánh

| Đặc điểm | Lưu theo hàng | Lưu theo cột |
|---|---|---|
| Tổ chức | Giá trị của một hàng gần nhau | Giá trị cùng cột được nhóm |
| Phù hợp | OLTP, đọc/ghi bản ghi cụ thể | OLAP, quét/tổng hợp nhiều hàng |
| Truy vấn lấy toàn bộ hàng | Thường thuận lợi | Có thể phải đọc nhiều vùng cột |
| Truy vấn ít cột trên nhiều hàng | Có thể đọc thêm dữ liệu không cần | Có thể giảm I/O |
| Nén | Có thể nén theo hàng/trang | Thường có lợi khi giá trị cùng cột lặp hoặc cùng kiểu |
| Cập nhật từng hàng | Thường tự nhiên hơn | Tùy hệ thống, có thể cần xử lý phức tạp hơn |

Không nên kết luận “row store chỉ dành cho OLTP” hoặc “column store chỉ dành cho OLAP”. Nhiều DBMS có tính năng kết hợp, columnstore index hoặc định dạng lai.

### 6.4. OLTP và OLAP

- **OLTP:** nhiều giao dịch nhỏ, cần ghi/đọc bản ghi, tính nhất quán và độ trễ thấp.
- **OLAP:** truy vấn phân tích, quét nhiều hàng, tổng hợp và đọc một tập cột tương đối nhỏ.

Một hệ thống có thể dùng DBMS quan hệ dạng row store cho ứng dụng và kho dữ liệu columnar cho phân tích. Dữ liệu được chuyển qua ETL/ELT hoặc CDC, và hai hệ thống có chính sách độ mới, quyền và vận hành riêng.

## 7. Bộ đệm và I/O: dữ liệu không phải lúc nào cũng đọc trực tiếp từ đĩa

DBMS thường dùng **buffer pool/cache** để giữ trang dữ liệu và chỉ mục thường truy cập trong bộ nhớ. Khi truy vấn cần một trang:

- Nếu trang có trong cache, DBMS có thể đọc từ bộ nhớ.
- Nếu chưa có, DBMS yêu cầu tầng lưu trữ đọc trang.
- Khi cập nhật, trang trong bộ đệm có thể trở thành dirty page và được ghi xuống storage theo cơ chế riêng.
- Log phục hồi có thể phải được ghi bền vững theo quy tắc write-ahead trước khi trang dữ liệu tương ứng được ghi.

Một truy vấn nhanh trong lần thứ hai có thể do dữ liệu đã được cache, không nhất thiết do chỉ mục mới hoặc mô hình lưu trữ đã thay đổi.

### 7.1. Cache của DBMS và cache của hệ điều hành

Tùy sản phẩm, dữ liệu có thể được cache ở nhiều tầng:

- Buffer pool do DBMS quản lý.
- Page cache của hệ điều hành.
- Cache của thiết bị lưu trữ hoặc bộ điều khiển.
- Cache ở ứng dụng/CDN đối với dữ liệu đã được đưa ra ngoài DBMS.

Các tầng cache có chính sách và giới hạn khác nhau. Khi đo hiệu năng, phải phân biệt cold cache và warm cache, đồng thời tránh xóa cache trên hệ thống dùng chung chỉ để tạo benchmark.

### 7.2. Dirty page và checkpoint

Sau khi cập nhật, DBMS có thể chưa ghi ngay trang dữ liệu cuối cùng xuống tệp. Thay vào đó, nó ghi log phục hồi và ghi các dirty page theo lịch hoặc áp lực bộ đệm. **Checkpoint** giúp giới hạn công việc phục hồi sau sự cố và đồng bộ trạng thái lưu trữ theo cơ chế DBMS.

Không nên diễn giải checkpoint như “mọi giao dịch chưa commit được commit”. Commit và checkpoint là hai khái niệm khác nhau.

## 8. Log giao dịch, phục hồi và durability

### 8.1. Bảo đảm chung

Một DBMS giao dịch cần có cơ chế phục hồi để sau sự cố không làm lộ trạng thái ghi dở dang và bảo vệ những giao dịch đã commit theo cấu hình durability.

Ở mức khái niệm, hệ thống thường cần:

- Ghi lại thông tin đủ để phục hồi thay đổi.
- Xác định giao dịch đã commit hay chưa.
- Khôi phục trạng thái nhất quán sau crash.
- Có khả năng xử lý các trang dữ liệu chưa được ghi hết xuống storage.
- Phối hợp với backup/restore và log shipping hoặc replication nếu dùng.

### 8.2. WAL, redo và undo không phải cùng một tên gọi

**Write-ahead logging (WAL)** là nguyên tắc ghi log trước khi ghi trang dữ liệu tương ứng xuống nơi lưu trữ bền vững. Nhiều hệ quản trị dùng log để phục hồi, nhưng chi tiết log khác nhau.

| Khái niệm | Ý nghĩa khái quát |
|---|---|
| **WAL** | Ghi thông tin log bền vững trước khi ghi trang dữ liệu liên quan |
| **Redo** | Áp dụng lại thay đổi cần thiết khi phục hồi |
| **Undo** | Hoàn tác thay đổi chưa được xác nhận hoặc khôi phục phiên bản trước theo cơ chế DBMS |
| **Checkpoint** | Mốc hỗ trợ quản lý log và phục hồi |
| **Commit record** | Thông tin cho biết giao dịch đã được xác nhận trong log |

Một DBMS có thể kết hợp redo và undo theo cách riêng; không phải sản phẩm nào cũng dùng cùng thuật ngữ hoặc cùng định dạng log.

### 8.3. Ví dụ khác nhau giữa các DBMS

- PostgreSQL dùng **WAL** để hỗ trợ crash recovery và replication.
- MySQL/InnoDB dùng **redo log** và **undo log**, cùng cơ chế doublewrite buffer tùy cấu hình/phiên bản.
- SQL Server dùng **transaction log** để hỗ trợ rollback và recovery.
- Oracle Database dùng **redo log** và **undo data**.
- SQLite có thể dùng **rollback journal** hoặc **WAL mode** tùy cấu hình.

Không thể copy vị trí tệp log, công thức tính dung lượng hay quy trình phục hồi của một sản phẩm sang sản phẩm khác.

### 8.4. Durability phụ thuộc cấu hình

Commit trả thành công thường có nghĩa DBMS đã đáp ứng chính sách durability được cấu hình. Nhưng mức bảo vệ trước mất điện, lỗi thiết bị hoặc mất cả node có thể phụ thuộc:

- Cấu hình đồng bộ ghi log.
- Cache của thiết bị và khả năng flush đúng.
- Replication synchronous hay asynchronous.
- Cấu hình lưu trữ bền vững của nền tảng cloud.
- Quy trình backup và kiểm thử restore.

**Replication không thay thế backup.** Một thao tác xóa nhầm hoặc mã hóa dữ liệu độc hại có thể được sao chép sang replica; backup có phiên bản và thời hạn lưu giúp phục hồi về mốc trước đó.

## 9. Chỉ mục là cấu trúc lưu trữ phụ thuộc DBMS

Ở mức chung, **chỉ mục** là cấu trúc phụ giúp DBMS tìm hàng mà không phải quét toàn bộ dữ liệu. Nhưng loại chỉ mục, cách lưu khóa, con trỏ, phân trang và cập nhật khác nhau.

### 9.1. B-tree và các loại chỉ mục khác

B-tree/B+ tree phổ biến cho truy vấn bằng, khoảng giá trị và sắp xếp. Tuy nhiên, không phải mọi chỉ mục đều là B-tree:

- **Hash:** hỗ trợ một số kiểu tra cứu bằng.
- **Bitmap:** hữu ích với một số workload phân tích có số lượng giá trị phân biệt thấp.
- **GiST/GIN/BRIN:** các loại chỉ mục PostgreSQL phục vụ những kiểu dữ liệu/truy vấn khác nhau.
- **Columnstore index:** tổ chức dữ liệu theo cột trong SQL Server.
- **Full-text/spatial index:** hỗ trợ tìm kiếm văn bản hoặc dữ liệu không gian.

Khả năng có sẵn và tên gọi phụ thuộc DBMS.

### 9.2. Khóa chính không đồng nghĩa luôn là clustered index

Một số DBMS tổ chức dữ liệu bảng theo khóa chính hoặc chỉ mục clustered; một số khác lưu heap và có chỉ mục riêng. Ví dụ:

- InnoDB tổ chức clustered index theo khóa chính nếu có, và secondary index chứa khóa chính làm định danh hàng.
- SQL Server có thể có hoặc không có clustered index cho một bảng; clustered index xác định cách các hàng được tổ chức theo khóa.
- PostgreSQL heap table và index tách biệt; khai báo primary key tạo unique index nhưng không tự biến heap thành clustered table.

Đây là khác biệt có ảnh hưởng đến kích thước chỉ mục, thứ tự truy cập, cập nhật và hiệu năng. **Không suy từ từ khóa PRIMARY KEY rằng mọi DBMS đều lưu hàng theo cùng cách.**

### 9.3. Chỉ mục tăng tốc đọc nhưng có chi phí

Mỗi chỉ mục có thể tăng:

- Dung lượng lưu trữ.
- Công việc INSERT/UPDATE/DELETE.
- Chi phí bảo trì và vacuum/rebuild/reorganize tùy DBMS.
- Khả năng phân mảnh hoặc phình dữ liệu theo đặc tính sản phẩm.
- Thời gian backup và restore.

Chỉ tạo chỉ mục theo truy vấn đã đo và workload thực tế. Chỉ mục không phải bản sao lưu và không thay thế ràng buộc toàn vẹn.

## 10. Phân vùng và phân mảnh dữ liệu

**Partitioning** chia một bảng logic thành các phần theo quy tắc, ví dụ theo ngày, vùng hoặc hash khóa. Ở mức ứng dụng, người dùng có thể truy vấn một bảng logic; DBMS quyết định phần dữ liệu cần truy cập nếu partition pruning hoạt động.

Ví dụ phân vùng theo tháng:

```text
enrollments
├── enrollments_2026_11
├── enrollments_2026_12
└── enrollments_2027_01
```

Lợi ích có thể gồm:

- Giảm lượng dữ liệu cần quét khi truy vấn lọc theo khóa phân vùng.
- Dễ lưu trữ hoặc xóa dữ liệu theo kỳ.
- Quản lý chỉ mục và bảo trì theo phần.
- Phân phối dữ liệu qua vùng lưu trữ khác nhau trong một số hệ thống.

Nhưng partitioning không tự làm mọi truy vấn nhanh hơn. Nếu điều kiện truy vấn không lọc theo partition key, DBMS có thể phải truy cập nhiều partition. Partition quá nhỏ hoặc quá nhiều cũng làm tăng chi phí quản trị.

### 10.1. Partitioning khác sharding

- **Partitioning:** chia dữ liệu trong phạm vi một bảng/database hoặc một DBMS theo khả năng sản phẩm.
- **Sharding:** phân dữ liệu qua nhiều node/database độc lập hơn, thường cần lớp định tuyến hoặc logic phân phối.

Các sản phẩm dùng thuật ngữ và mức hỗ trợ khác nhau. Sharding thường làm tăng độ phức tạp về giao dịch phân tán, join, cân bằng tải và vận hành.

## 11. Khác biệt lưu trữ tiêu biểu giữa các hệ quản trị

Bảng sau là bản đồ khái quát, không phải tài liệu mô tả mọi cấu hình hoặc phiên bản.

| DBMS | Tổ chức dữ liệu tiêu biểu | Log/phục hồi tiêu biểu | Điểm cần nhớ |
|---|---|---|---|
| **PostgreSQL** | Heap relation, page, index riêng; tablespace và partitioning | WAL, MVCC và vacuum | Primary key tạo unique index; heap không tự được sắp theo khóa chính |
| **MySQL/InnoDB** | Clustered index, thường theo primary key; page và tablespace | Redo log, undo log, doublewrite tùy cấu hình | Secondary index chứa khóa chính; storage engine ảnh hưởng hành vi |
| **SQL Server** | Data file, page, extent; heap hoặc clustered index; rowstore/columnstore | Transaction log, checkpoint, recovery model | Filegroup và recovery model ảnh hưởng quản trị lưu trữ/phục hồi |
| **Oracle Database** | Data block, extent, segment, tablespace, datafile | Redo log, undo data, control file | Schema gắn với user; block size và tablespace có cấu hình riêng |
| **SQLite** | Database file, B-tree page, table/index B-tree | Rollback journal hoặc WAL mode | Nhúng trong ứng dụng, mô hình writer khác DBMS máy chủ |

### 11.1. PostgreSQL

PostgreSQL lưu bảng thông thường trong **heap relation**; mỗi relation được tổ chức thành các page. Chỉ mục là relation riêng. Khi khai báo primary key, PostgreSQL tạo ràng buộc và unique index hỗ trợ nó, nhưng không tự sắp lại heap vật lý theo khóa chính.

PostgreSQL dùng **MVCC** để quản lý phiên bản hàng và **WAL** để phục hồi. Những phiên bản hàng cũ có thể cần được vacuum xử lý để tái sử dụng không gian. Do đó, khái niệm “xóa một hàng” ở mức SQL không đồng nghĩa byte của hàng lập tức biến mất khỏi tệp.

### 11.2. MySQL với InnoDB

InnoDB thường tổ chức bảng theo **clustered index**, thường là primary key. Các secondary index lưu khóa phụ và thông tin khóa chính để tìm hàng. Vì vậy, lựa chọn primary key có thể ảnh hưởng đến kích thước và hiệu quả secondary index.

InnoDB dùng redo/undo log và cơ chế quản lý trang/tablespace. Không thể áp dụng nguyên giả định heap/index của PostgreSQL cho InnoDB.

### 11.3. SQL Server

SQL Server dùng data file với page và extent; bảng có thể là heap hoặc có clustered index. SQL Server cũng có rowstore và columnstore index phục vụ workload khác nhau. Transaction log là thành phần quan trọng cho recovery; recovery model ảnh hưởng chiến lược log backup và khôi phục.

### 11.4. Oracle Database

Oracle tổ chức dữ liệu qua data block, extent, segment, tablespace và datafile. Redo log và undo data phục vụ phục hồi và tính nhất quán đọc. Schema gắn với user, nhưng cách tổ chức vật lý của segment/tablespace là lớp khác với namespace logic.

### 11.5. SQLite

SQLite thường dùng một tệp database, tổ chức bảng và chỉ mục bằng B-tree page. Có thể chọn rollback journal hoặc WAL mode. SQLite phù hợp nhiều ứng dụng nhúng và cục bộ; mô hình khóa/ghi đồng thời khác với DBMS máy chủ như PostgreSQL hoặc SQL Server.

## 12. Kiểu dữ liệu, encoding và collation cũng nằm ở ranh giới này

Mô hình logic có thể nói “tên học viên là chuỗi Unicode”, nhưng từng DBMS có kiểu dữ liệu, giới hạn, encoding và quy tắc so sánh cụ thể.

### 12.1. Cùng một ý nghĩa, kiểu cụ thể khác nhau

| Ý nghĩa logic | Một số cách triển khai |
|---|---|
| Số nguyên định danh | `INTEGER`, `BIGINT`, `IDENTITY`, `SERIAL` hoặc kiểu sinh số riêng |
| Tiền tệ | `DECIMAL`/`NUMERIC` với precision và scale rõ ràng |
| Thời điểm tuyệt đối | `TIMESTAMP WITH TIME ZONE`, kiểu tương đương hoặc quy ước UTC |
| Chuỗi Unicode | `VARCHAR`, `NVARCHAR`, `TEXT` hoặc kiểu văn bản theo DBMS |
| Dữ liệu nhị phân | `BLOB`, `BYTEA`, `VARBINARY` hoặc kiểu tương đương |
| Dữ liệu JSON | Kiểu JSON/JSONB hoặc lưu văn bản có kiểm tra |

Không chỉ nhìn tên kiểu. Phải kiểm tra độ chính xác số, hành vi làm tròn, giới hạn độ dài, giá trị NULL, timezone, encoding và cách so sánh.

### 12.2. Collation ảnh hưởng so sánh và sắp xếp

Collation xác định cách so sánh/sắp xếp chuỗi, có thể ảnh hưởng chữ hoa–thường, dấu, thứ tự ngôn ngữ và tính duy nhất theo một số quy tắc. Hai DBMS hoặc hai collation có thể cho kết quả khác khi so sánh cùng chuỗi.

Ví dụ email được coi là không phân biệt chữ hoa–thường hay không là quyết định nghiệp vụ cần mô hình hóa. Không nên giả định mọi DBMS tự chuẩn hóa chuỗi giống nhau.

### 12.3. Thời gian và múi giờ

Một trường thời gian có thể biểu diễn:

- Ngày lịch không có giờ.
- Thời điểm tuyệt đối.
- Giờ địa phương theo một múi giờ.
- Thời điểm tạo bản ghi theo đồng hồ máy chủ.

Ứng dụng cần thống nhất cách lưu, chuyển đổi và hiển thị. Tên kiểu `TIMESTAMP` có thể có ngữ nghĩa khác giữa DBMS; phải đọc tài liệu của sản phẩm và kiểm thử chuyển đổi múi giờ.

## 13. Backup, restore, replication và archive

Bốn khái niệm này liên quan đến dữ liệu lưu trữ nhưng giải quyết những mục tiêu khác nhau.

| Khái niệm | Mục đích | Không thay thế |
|---|---|---|
| **Backup** | Có bản sao để phục hồi dữ liệu tại một mốc hoặc theo chiến lược | Replication |
| **Restore** | Khôi phục từ backup/log vào trạng thái mong muốn | Kiểm thử backup |
| **Replication** | Duy trì bản sao dữ liệu trên node/hệ thống khác để sẵn sàng hoặc phân phối đọc | Backup độc lập |
| **Archive** | Lưu dữ liệu dài hạn theo chính sách truy cập/tuân thủ | Cơ chế phục hồi vận hành tức thời |

### 13.1. Backup phải có khả năng restore

Một tệp backup tạo thành công chưa chứng minh hệ thống có thể khôi phục. Cần định kỳ thử restore, đo thời gian và xác minh dữ liệu.

Các câu hỏi quan trọng:

- Backup có nhất quán theo giao dịch không?
- Có cần log để phục hồi tới thời điểm cụ thể (point-in-time recovery) không?
- Backup lưu ở nơi có cùng rủi ro với database nguồn không?
- Ai có quyền xóa hoặc mã hóa backup?
- Thời gian khôi phục (RTO) và mức mất dữ liệu cho phép (RPO) là bao nhiêu?
- Có kiểm thử khôi phục sau khi nâng cấp hoặc đổi DBMS không?

### 13.2. Replication không phải bản sao lưu lịch sử

Nếu người dùng xóa nhầm bảng, thao tác có thể được replica nhận gần như ngay lập tức. Replica giúp một số tình huống sẵn sàng cao hoặc mở rộng đọc, nhưng không tự cung cấp lịch sử sạch để quay lại trước thao tác sai.

### 13.3. Cơ chế khác nhau giữa DBMS

PostgreSQL có physical/logical replication và WAL archiving; MySQL có binary log và replication; SQL Server có các cơ chế như Always On Availability Groups và log shipping; Oracle có Data Guard; SQLite có công cụ backup API và cách sao chép tệp phù hợp với journal/WAL. Các tính năng, giới hạn và yêu cầu phiên bản khác nhau.

## 14. Thiết kế di động: phần nào nên chung, phần nào nên đặc thù?

Mục tiêu thực tế không phải làm mọi thứ hoàn toàn giống nhau. Mục tiêu là **giữ hợp đồng dữ liệu nghiệp vụ ổn định và cô lập các quyết định triển khai phụ thuộc DBMS**.

### 14.1. Nên giữ ở lớp chung

- Thực thể, quan hệ và ý nghĩa thuộc tính.
- Khóa nghiệp vụ và quy tắc định danh.
- Các bất biến quan trọng: email duy nhất, số lượng không âm, FK hợp lệ.
- Quy tắc tiền tệ, timezone và đơn vị đo.
- Ranh giới giao dịch của nghiệp vụ.
- Hợp đồng truy vấn và kết quả ứng dụng cần.
- Chính sách lưu giữ và phục hồi dữ liệu.

### 14.2. Có thể đặt ở lớp đặc thù DBMS

- Kiểu sinh khóa tự động.
- Cú pháp index, partition và storage parameter.
- Tablespace/filegroup và đường dẫn dữ liệu.
- Cấu hình page, compression, fillfactor và autovacuum.
- Kiểu log, WAL/redo/undo và checkpoint.
- Cơ chế online index build hoặc DDL không khóa lâu.
- Công cụ backup, restore, replication và monitoring.
- Hint, optimizer setting và truy vấn catalog hệ thống.

### 14.3. Dùng capability matrix

Trước khi chuyển DBMS hoặc hỗ trợ nhiều DBMS, lập bảng khả năng:

| Yêu cầu | PostgreSQL | MySQL/InnoDB | SQL Server | SQLite |
|---|---|---|---|---|
| FK và CHECK cần thiết | Xác minh phiên bản/cấu hình | Xác minh engine/phiên bản | Xác minh tính năng | Xác minh phiên bản và pragma |
| Transaction nhiều bảng | Có với bảng transactional | InnoDB | Có | Có, với giới hạn writer |
| Row-level locking | Cơ chế khóa hàng + MVCC | InnoDB row/index locks | Lock granularity có thể thay đổi | Mô hình khóa khác, một writer |
| Partial index | Có | Không tương đương phổ quát | Filtered index | Có từ các phiên bản hỗ trợ |
| JSON indexing | JSON/JSONB và index phù hợp | Kiểu JSON và index theo tính năng | JSON + index theo cách thiết kế | JSON qua extension/tính năng phù hợp |
| Online index operation | Tùy loại index/lệnh | Tùy engine/lệnh | Tùy edition/lệnh | Không cùng mô hình online server DB |

Dấu “có” hoặc “không” chưa đủ; phải ghi rõ **phiên bản, edition, storage engine, cấu hình và ngữ nghĩa**. Capability matrix giúp phát hiện sớm nơi mô hình chung không thể ánh xạ một-một.

## 15. Tối ưu lưu trữ dựa trên workload, không dựa trên tên tính năng

Trước khi chọn chỉ mục, partition, compression hay row/column store, cần hiểu workload:

1. Tỷ lệ đọc/ghi.
2. Kích thước bảng và tốc độ tăng dữ liệu.
3. Truy vấn lấy một hàng hay quét hàng triệu hàng.
4. Tần suất cập nhật và xóa.
5. Độ trễ đọc/ghi mục tiêu.
6. Thời hạn lưu giữ và yêu cầu phục hồi.
7. Mức đồng thời và số phiên kết nối.
8. Chi phí lưu trữ, IOPS và throughput.
9. Khả năng vận hành, giám sát và kỹ năng đội ngũ.

### 15.1. Đo thay vì phỏng đoán

Một kế hoạch thực tế:

- Ghi nhận thời gian truy vấn p50/p95/p99.
- Dùng công cụ explain/actual execution plan của DBMS.
- Quan sát cache hit, I/O, lock wait và transaction age.
- Đo kích thước bảng, chỉ mục và log.
- Thử tải có dữ liệu đại diện.
- Đo cả thời gian backup, restore và migration.

Tên tính năng như “columnstore”, “clustered index” hay “partitioning” không tự chứng minh hiệu quả. Cần đo trên dữ liệu và truy vấn thật.

### 15.2. Không nhầm tối ưu vật lý với sửa mô hình logic

Nếu truy vấn báo cáo chậm do phải tổng hợp dữ liệu lặp lại, có thể cần materialized view hoặc kho dữ liệu. Nhưng nếu mô hình logic sai, ví dụ quan hệ nhiều-nhiều bị biểu diễn thành một cột chuỗi, thêm index không sửa được lỗi mô hình.

Tối ưu vật lý nên bắt đầu sau khi hiểu đúng **ý nghĩa dữ liệu, quan hệ và bất biến nghiệp vụ**.

## 16. Tình huống thực hành: cùng mô hình học viên trên hai DBMS

Giả sử cần lưu học viên và lượt đăng ký.

Mô hình logic:

```text
STUDENT(
    student_id,
    student_code,
    full_name
)

ENROLLMENT(
    enrollment_id,
    student_id,
    course_id,
    status,
    enrolled_at
)

Business rules:
- student_code is unique
- student_id references STUDENT
- status is from an allowed set
- one student can enroll in a course once
```

### 16.1. DDL minh họa theo PostgreSQL

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_code VARCHAR(24) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, course_id)
);
```

Đây là một cách ánh xạ mô hình logic sang PostgreSQL. Một DBMS khác có thể dùng kiểu sinh khóa, kiểu thời gian và cú pháp constraint khác. Điều cần giữ là **hợp đồng dữ liệu**: định danh, tham chiếu và tập trạng thái hợp lệ.

### 16.2. Lớp đặc thù triển khai

Ví dụ một dự án có thể quản lý migration:

```text
migrations/
  common/
    001_create_students_and_enrollments.sql
  postgresql/
    010_student_lookup_index.sql
    020_enrollment_partitioning.sql
  mysql/
    010_innodb_table_options.sql
  sqlserver/
    010_filtered_reporting_index.sql
```

Đây là cách tổ chức minh họa, không phải cấu trúc bắt buộc. Nếu dùng nhiều DBMS, có thể duy trì một tập migration chung cho phần SQL tương thích và các migration riêng cho tính năng đặc thù. Mỗi nhánh cần được kiểm thử trên DBMS/phiên bản mục tiêu.

### 16.3. Kiểm tra tính tương đương

Sau khi triển khai trên từng DBMS, không chỉ kiểm tra câu lệnh tạo bảng chạy thành công. Cần xác minh:

- Email/mã học viên trùng có bị từ chối đúng không?
- Khóa ngoại có thực sự được thực thi không?
- Giá trị trạng thái ngoài danh sách có bị từ chối không?
- Giao dịch nhiều bước có rollback đúng không?
- Hai yêu cầu đăng ký đồng thời có tạo dữ liệu trùng không?
- Thời điểm, tiền tệ và Unicode có được lưu/đọc nhất quán không?
- Backup có restore được và dữ liệu có thể đối soát không?

Đây là cách kiểm tra **ngữ nghĩa chung**, thay vì chỉ kiểm tra cú pháp.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| “Bảng quan hệ là một tệp chứa các hàng nối tiếp nhau.” | Bảng là đối tượng logic; DBMS có thể dùng page, index, segment, nhiều tệp hoặc định dạng khác. |
| “Mọi DBMS đều dùng page 8 KiB.” | Kích thước trang/khối phụ thuộc sản phẩm, phiên bản và cấu hình. |
| “Primary key luôn quyết định thứ tự lưu hàng.” | InnoDB thường dùng clustered primary key; PostgreSQL heap không tự được sắp theo khóa chính; SQL Server tùy bảng có clustered index hay heap. |
| “WAL, redo và undo là một thứ.” | Đây là khái niệm liên quan nhưng có vai trò và cách triển khai khác nhau. |
| “Commit thành công nghĩa dữ liệu đã có trên mọi replica.” | Điều này phụ thuộc replication mode và cấu hình durability. |
| “Replication thay thế backup.” | Replica có thể sao chép cả thao tác xóa/sai; backup phục vụ phục hồi lịch sử. |
| “Column store luôn nhanh hơn row store.” | Phụ thuộc workload, số cột đọc, kiểu ghi, nén và engine. |
| “Partitioning luôn làm truy vấn nhanh.” | Chỉ có lợi khi thiết kế và điều kiện truy vấn phù hợp; quá nhiều partition cũng tốn chi phí. |
| “Schema logic và schema vật lý là một.” | Mô hình logic mô tả quan hệ; schema vật lý mô tả cách DBMS tổ chức đối tượng và lưu trữ. |
| “NoSQL không có schema hoặc transaction.” | Các hệ NoSQL có mô hình và bảo đảm khác nhau; nhiều hệ có schema validation và transaction ở phạm vi nhất định. |
| “Cùng kiểu NUMERIC/DECIMAL là cùng ngữ nghĩa.” | Precision, scale, rounding, overflow và phép chuyển đổi có thể khác. |
| “Cùng tên TIMESTAMP là cùng cách xử lý timezone.” | Ngữ nghĩa timestamp khác nhau giữa DBMS; cần quy ước và kiểm thử. |
| “Đổi DBMS chỉ cần đổi chuỗi kết nối.” | Có thể cần chuyển DDL, kiểu dữ liệu, index, transaction, backup, monitoring và logic ứng dụng. |
| “Tối ưu vật lý có thể sửa mô hình dữ liệu sai.” | Chỉ mục/partition không thay thế mô hình logic, khóa và ràng buộc đúng. |

## 18. Quy trình thiết kế lưu trữ có ranh giới rõ

Khi bắt đầu một dự án hoặc chuyển hệ quản trị, hãy làm theo trình tự:

1. **Mô tả nghiệp vụ:** xác định thực thể, quan hệ, định danh và vòng đời dữ liệu.
2. **Xác định bất biến:** khóa chính, khóa ngoại, duy nhất, miền giá trị và quy tắc giao dịch.
3. **Chọn mô hình logic:** quan hệ, document, key-value, graph hoặc kết hợp theo nhu cầu.
4. **Xác định workload:** OLTP, OLAP, đọc nhiều, ghi nhiều, dữ liệu lớn hay dữ liệu cục bộ.
5. **Chọn DBMS:** xét tính năng, tính nhất quán, khả năng mở rộng, vận hành, chi phí và kỹ năng.
6. **Ánh xạ sang kiểu/đối tượng sản phẩm:** kiểu dữ liệu, chỉ mục, partition, log và storage parameter.
7. **Kiểm thử ngữ nghĩa:** ràng buộc, transaction, concurrency, Unicode, timezone và truy vấn.
8. **Đo hiệu năng:** execution plan, I/O, cache, lock wait, dung lượng và tốc độ tăng trưởng.
9. **Thiết kế bảo vệ dữ liệu:** backup, restore, replication, archive, RPO và RTO.
10. **Tài liệu hóa phần đặc thù:** ghi rõ cấu hình nào chỉ áp dụng cho DBMS/phiên bản nào.
11. **Lập kế hoạch di chuyển:** chuyển schema, dữ liệu, quyền, index, log, backup và kiểm thử đối soát.
12. **Theo dõi sau triển khai:** đo tải thực tế và điều chỉnh theo bằng chứng.

Mục tiêu là giữ phần logic đủ ổn định để hiểu và kiểm thử, trong khi phần triển khai được quản lý theo đúng DBMS đang chạy.

## 19. Bài tập tự kiểm tra

**Câu 1.** Phân biệt mô hình dữ liệu logic với cách tổ chức lưu trữ vật lý.

**Câu 2.** Vì sao một bảng quan hệ không nhất thiết được lưu thành một tệp chứa các hàng nối tiếp nhau?

**Câu 3.** Thêm chỉ mục cho `enrollments(course_id)` có nhất thiết phải thay đổi mô hình logic không? Vì sao?

**Câu 4.** Giải thích ba mức external, conceptual và internal trong kiến trúc dữ liệu.

**Câu 5.** Page và block có phải cùng kích thước trên mọi DBMS không?

**Câu 6.** Nêu một khác biệt giữa cách InnoDB và PostgreSQL tổ chức bảng theo khóa chính.

**Câu 7.** Phân biệt lưu trữ theo hàng và lưu trữ theo cột; workload nào thường phù hợp với mỗi loại?

**Câu 8.** Buffer cache giúp giảm I/O như thế nào? Vì sao truy vấn lần hai có thể nhanh hơn lần đầu?

**Câu 9.** WAL/redo/undo phục vụ mục đích gì? Vì sao không nên xem chúng là cùng một thuật ngữ?

**Câu 10.** Checkpoint có đồng nghĩa commit mọi giao dịch đang mở không?

**Câu 11.** Vì sao commit thành công không nhất thiết chứng minh mọi replica đã nhận dữ liệu?

**Câu 12.** Phân biệt backup và replication. Tại sao vẫn phải kiểm thử restore?

**Câu 13.** Partitioning và sharding khác nhau ở phạm vi tổ chức dữ liệu nào?

**Câu 14.** Vì sao kiểu `TIMESTAMP` hoặc `DECIMAL` cùng tên vẫn cần kiểm tra ngữ nghĩa khi chuyển DBMS?

**Câu 15.** Một ứng dụng chỉ dùng SQL chuẩn có thể chắc chắn di chuyển sang bất kỳ DBMS nào mà không sửa gì không? Nêu ít nhất ba khác biệt cần kiểm tra.

**Câu 16.** Khi tối ưu truy vấn, vì sao cần đo workload thay vì mặc định column store hoặc partitioning luôn tốt hơn?

### Đáp án gợi ý

1. Mô hình logic mô tả thực thể, thuộc tính, quan hệ và ràng buộc; lưu trữ vật lý mô tả page, file, index, log và cách byte được tổ chức.
2. DBMS có thể lưu bằng nhiều page, index, segment, tablespace hoặc file; bảng là đối tượng logic chứ không phải một chuỗi byte đơn giản.
3. Không nhất thiết. Chỉ mục là cấu trúc vật lý/phụ trợ; bảng và quan hệ logic vẫn có thể giữ nguyên.
4. External là góc nhìn từng ứng dụng; conceptual là mô hình logic tổng thể; internal là cách tổ chức lưu trữ của DBMS.
5. **Không.** Kích thước phụ thuộc DBMS, phiên bản, cấu hình và database.
6. InnoDB thường tổ chức bảng theo clustered index, thường là primary key; PostgreSQL thường dùng heap và index riêng, primary key tạo unique index nhưng không sắp heap.
7. Row store phù hợp nhiều thao tác bản ghi/OLTP; column store thường có lợi cho quét nhiều hàng nhưng ít cột/OLAP.
8. Trang đã có trong bộ nhớ có thể được đọc mà không cần I/O lưu trữ; lần đọc đầu có thể nạp cache, lần sau tận dụng dữ liệu đã cache.
9. Chúng hỗ trợ ghi nhận và phục hồi thay đổi; WAL là nguyên tắc ghi log trước, redo áp dụng lại, undo hoàn tác/khôi phục phiên bản theo cơ chế DBMS.
10. **Không.** Checkpoint là mốc quản lý ghi trang/log và phục hồi; commit là xác nhận giao dịch.
11. Vì replication có thể bất đồng bộ; replica có độ trễ và chính sách xác nhận riêng.
12. Backup tạo bản phục hồi; replication duy trì bản sao hoạt động. Restore cần được thử để chứng minh backup dùng được và đạt RTO/RPO.
13. Partitioning chia bảng logic thành các phần trong phạm vi hệ thống/DBMS; sharding phân dữ liệu qua nhiều node/database và cần định tuyến phân tán hơn.
14. Precision, scale, rounding, timezone, collation và overflow có thể khác; cần ánh xạ và kiểm thử.
15. **Không.** Cần kiểm tra kiểu dữ liệu, sinh khóa, cú pháp index/partition, transaction/DDL, quyền, collation, log và backup.
16. Vì hiệu quả phụ thuộc tỷ lệ đọc/ghi, số cột cần đọc, phân bố dữ liệu, truy vấn, nén và chi phí bảo trì; phải đo trên workload đại diện.

## Ghi nhớ

- **Mô hình logic** mô tả dữ liệu có ý nghĩa gì; **lưu trữ vật lý** mô tả DBMS tổ chức byte, trang, tệp, chỉ mục và log như thế nào.
- Các khái niệm như hàng, cột, khóa, ràng buộc, giao dịch và chỉ mục có thể dùng chung ở mức khái niệm; cách triển khai cụ thể khác nhau.
- Row store, column store, page, buffer, WAL/redo/undo, partition và clustered index là những khái niệm cần đọc theo DBMS và workload.
- **Primary key không đồng nghĩa cùng một cách sắp xếp vật lý** trên mọi hệ quản trị; cùng tên kiểu dữ liệu cũng không bảo đảm cùng ngữ nghĩa.
- **Backup, restore và replication** giải quyết các mục tiêu khác nhau; phải kiểm thử phục hồi chứ không chỉ kiểm tra job backup thành công.
- Muốn thiết kế có tính di động, giữ hợp đồng dữ liệu và bất biến ở lớp chung, cô lập tính năng đặc thù, kiểm thử trên đúng DBMS/phiên bản và đo trước khi tối ưu.
