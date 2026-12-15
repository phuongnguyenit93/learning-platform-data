# Tính di động dữ liệu, phụ thuộc nhà cung cấp và phương án chuyển đổi

> **Chương:** Lựa chọn giải pháp  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một tổ chức có thể chọn hệ quản trị cơ sở dữ liệu vì dễ triển khai, giá phù hợp, hiệu năng tốt hoặc tích hợp sẵn với nền tảng đang dùng. Sau vài năm, nhu cầu thay đổi: chi phí tăng, giới hạn dịch vụ không còn phù hợp, hệ thống cần chạy ở môi trường khác hoặc doanh nghiệp muốn hợp nhất nhiều kho dữ liệu. Khi đó, câu hỏi không chỉ là “có xuất được dữ liệu hay không”, mà còn là “có thể chuyển cả ứng dụng và quy trình sang giải pháp khác với chi phí, rủi ro và thời gian chấp nhận được hay không”.

**Tính di động dữ liệu (data portability)** là khả năng lấy dữ liệu ra, chuyển đổi và sử dụng ở hệ thống khác với mức mất mát và công sức có thể chấp nhận. **Phụ thuộc nhà cung cấp (vendor lock-in)** xuất hiện khi dữ liệu, ứng dụng, vận hành hoặc hợp đồng phụ thuộc sâu vào một nhà cung cấp, khiến việc thay thế trở nên khó, chậm hoặc tốn kém. **Phương án chuyển đổi (migration strategy)** là kế hoạch kỹ thuật và nghiệp vụ để chuyển dữ liệu, ứng dụng, người dùng và hoạt động vận hành từ nguồn sang đích.

Có thể xuất dữ liệu thành CSV nhưng vẫn bị khóa bởi stored procedure riêng, kiểu dữ liệu đặc thù, dịch vụ xác thực, backup độc quyền, API quản trị hoặc chi phí egress. Vì vậy, khả năng di chuyển cần được đánh giá trên toàn bộ hệ thống, không chỉ ở định dạng file.

Bài học thuộc mô-đun **DATABASE_FUNDAMENTALS**, liên hệ với lựa chọn DBMS, mô hình dữ liệu, SQL, giao dịch, bảo mật, backup/restore, tích hợp ứng dụng và vận hành kho dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích data portability, vendor lock-in và tổng chi phí chuyển đổi.
2. Phân biệt khả năng xuất dữ liệu với khả năng chuyển cả ứng dụng và hoạt động vận hành.
3. Nhận diện phụ thuộc ở lớp dữ liệu, SQL, tính năng DBMS, API, hạ tầng, bảo mật và hợp đồng.
4. Đánh giá định dạng trao đổi như CSV, JSON, SQL dump, Parquet và các giao thức chuẩn.
5. Xây dựng tiêu chí lựa chọn giải pháp có tính di động phù hợp với nhu cầu.
6. Lập danh mục đối tượng và phụ thuộc cần kiểm kê trước khi chuyển DBMS.
7. Chọn chiến lược big bang, phased migration, replication/CDC hoặc dual run theo điều kiện.
8. Thiết kế chuyển đổi schema, dữ liệu, ứng dụng, quyền và quy trình vận hành.
9. Kiểm tra tính đầy đủ, chính xác, nhất quán và hiệu năng sau migration.
10. Lập cutover, rollback, truyền thông và kế hoạch giảm phụ thuộc nhà cung cấp.

## 1. Data portability và vendor lock-in

### 1.1. Tính di động dữ liệu là gì?

Tính di động dữ liệu không chỉ là tải một bản sao dữ liệu về máy. Một hệ thống có tính di động tốt cần hỗ trợ:

- Trích xuất dữ liệu bằng định dạng hoặc giao thức có thể đọc được.
- Giữ được kiểu dữ liệu, encoding, timezone và quan hệ giữa các bản ghi.
- Chuyển đổi schema và quy tắc nghiệp vụ sang hệ thống đích.
- Duy trì khóa, ràng buộc và tính toàn vẹn.
- Chuyển quyền truy cập và metadata cần thiết.
- Kiểm chứng dữ liệu sau khi nạp.
- Tiếp tục vận hành ứng dụng với thời gian gián đoạn chấp nhận được.

Ví dụ, xuất bảng học viên ra CSV có thể giữ các hàng và cột, nhưng thường không giữ được foreign key, index, trigger, stored procedure, transaction semantics, quyền, sequence, view hoặc lịch sử thay đổi. File xuất có dữ liệu không đồng nghĩa hệ thống đã sẵn sàng chuyển đổi.

### 1.2. Vendor lock-in là gì?

Vendor lock-in là tình trạng việc rời khỏi một nhà cung cấp hoặc sản phẩm trở nên khó khăn vì các phụ thuộc kỹ thuật, kinh tế, tổ chức hoặc hợp đồng.

Lock-in không phải lúc nào cũng xấu. Một dịch vụ quản lý có thể giúp đội ngũ nhỏ triển khai nhanh, giảm gánh nặng vận hành và cung cấp tính năng khó tự xây. Vấn đề là tổ chức có hiểu và chấp nhận chi phí phụ thuộc đó hay không, và có phương án rời đi nếu điều kiện thay đổi hay không.

### 1.3. Phân biệt lock-in và lựa chọn có chủ đích

| Tình huống | Diễn giải |
|---|---|
| Dùng tính năng độc quyền vì đem lại lợi ích đo được, có kế hoạch thay thế | Phụ thuộc được quản trị |
| Dùng nhiều API riêng nhưng không ghi lại hoặc không kiểm thử khả năng xuất | Rủi ro lock-in tăng |
| Có thể xuất dữ liệu nhưng không có schema mapping hoặc ứng dụng thay thế | Portability mới chỉ ở mức dữ liệu thô |
| Hợp đồng cho phép xuất nhưng phí egress, thời gian cung cấp hoặc định dạng gây cản trở | Lock-in về kinh tế/quy trình |
| Dùng chuẩn mở nhưng có logic nghiệp vụ nằm sâu trong DBMS | Vẫn có lock-in kỹ thuật |

Mục tiêu không phải loại bỏ mọi phụ thuộc. Mục tiêu là chọn phụ thuộc một cách có chủ đích, hiểu giá trị và chi phí rời bỏ.

## 2. Lock-in xuất hiện ở những lớp nào?

Để đánh giá đúng, cần xem toàn bộ stack.

| Lớp | Ví dụ phụ thuộc | Câu hỏi cần đặt ra |
|---|---|---|
| **Dữ liệu và schema** | Kiểu dữ liệu riêng, partitioning, index đặc thù | Có ánh xạ sang hệ thống khác không? |
| **SQL và logic** | Stored procedure, function, extension, hint | Logic có thể chuyển sang ứng dụng hoặc SQL chuẩn không? |
| **Tính năng DBMS** | Temporal, JSON, full-text, geospatial, CDC | Hệ đích có tính năng tương đương không? |
| **Driver và API** | SDK, connection protocol, transaction API | Có driver được hỗ trợ cho môi trường đích không? |
| **Hạ tầng** | Backup độc quyền, snapshot, network, IAM | Có thể di chuyển và khôi phục ngoài nền tảng hiện tại không? |
| **Bảo mật** | IAM riêng, KMS, audit, secret manager | Có thể tái tạo quyền và kiểm soát tương đương không? |
| **Quan sát/vận hành** | Metrics, alert, log, failover, maintenance | Đội ngũ có runbook cho nền tảng mới không? |
| **Tích hợp** | Queue, ETL, BI, search, CDC connector | Các consumer có đọc được nguồn mới không? |
| **Hợp đồng/kinh tế** | Phí egress, thời hạn, license, support | Chi phí và điều kiện rời đi là gì? |
| **Con người/quy trình** | Kỹ năng DBA, công cụ nội bộ, quy trình phê duyệt | Đội ngũ cần đào tạo hoặc thay đổi gì? |

Một hệ thống có thể dùng SQL khá chuẩn nhưng vẫn bị lock-in ở backup, IAM, monitoring hoặc tích hợp. Hãy kiểm kê theo lớp thay vì chỉ đánh giá câu lệnh SQL.

## 3. Định dạng và giao thức trao đổi dữ liệu

Không có một định dạng duy nhất phù hợp cho mọi loại dữ liệu và mọi mục đích.

### 3.1. CSV

CSV phù hợp với dữ liệu dạng bảng, dễ mở bằng nhiều công cụ và thuận tiện cho trao đổi đơn giản.

Ưu điểm:

- Dễ đọc, dễ sinh và được nhiều công cụ hỗ trợ.
- Phù hợp cho bảng phẳng, báo cáo và import/export.
- Có thể kiểm tra bằng text editor hoặc spreadsheet.

Giới hạn:

- Không mô tả kiểu dữ liệu một cách đầy đủ.
- Không biểu diễn quan hệ, constraint, index hoặc transaction.
- NULL, chuỗi rỗng, dấu phân cách, newline và encoding cần quy ước rõ.
- Kiểu ngày, số thập phân và timezone có thể bị diễn giải khác nhau.
- Dữ liệu nested cần nhiều file hoặc quy ước riêng.

CSV tốt cho trao đổi hàng/cột nhưng thường cần data dictionary và schema manifest đi kèm.

### 3.2. JSON

JSON phù hợp với dữ liệu có cấu trúc lồng nhau, API và document-oriented payload.

Ưu điểm:

- Biểu diễn object, array và nested structure.
- Hỗ trợ rộng trong ngôn ngữ lập trình và API.
- Dễ dùng cho trao đổi sự kiện và cấu hình.

Giới hạn:

- Không có hệ thống kiểu dữ liệu phong phú như DBMS.
- Date/time, decimal, binary và NULL cần quy ước.
- Schema có thể thay đổi không đồng nhất nếu thiếu versioning.
- Quan hệ giữa các document không tự được bảo đảm bằng foreign key.

JSON phù hợp cho document và API, nhưng không tự mang theo mọi quy tắc của database nguồn.

### 3.3. SQL dump

SQL dump có thể chứa DDL và INSERT hoặc lệnh nạp dữ liệu. Đây là cách thuận tiện khi chuyển giữa các phiên bản hoặc sản phẩm tương thích.

Ưu điểm:

- Có thể giữ bảng, index, constraint, sequence và một phần logic DB.
- Dễ tái tạo schema và dữ liệu trong hệ quản trị tương thích.
- Phù hợp backup logic và migration có kiểm soát.

Giới hạn:

- Cú pháp và extension phụ thuộc DBMS.
- Stored procedure, type, trigger, role và quyền có thể không tương thích.
- Dump lớn có thể restore chậm.
- Không nhất thiết là backup vật lý hoặc point-in-time recovery.

SQL dump của PostgreSQL không mặc định chạy nguyên vẹn trên SQL Server, MySQL hoặc Oracle.

### 3.4. Parquet và định dạng phân tích

Parquet là định dạng cột thường dùng trong data lake và analytics. Nó phù hợp với dữ liệu lớn cần đọc một số cột, nén tốt và hỗ trợ kiểu dữ liệu có cấu trúc.

Parquet không phải định dạng thay thế trực tiếp cho OLTP database. Nó không tự mang transaction, foreign key, unique constraint hoặc concurrency control như DBMS.

### 3.5. Giao thức và chuẩn mở

Ngoài file, tính di động còn phụ thuộc giao thức:

- SQL và giao diện kết nối phổ biến.
- JDBC/ODBC cho tích hợp ứng dụng và BI.
- Các định dạng trao đổi có schema và version.
- API có contract rõ ràng.
- CDC connector và message schema có quản lý phiên bản.

Chuẩn mở giúp giảm rào cản tích hợp nhưng không bảo đảm mọi sản phẩm thực hiện giống hệt nhau. Cần kiểm tra tính năng cụ thể, driver, phiên bản và hành vi thực tế.

### 3.6. So sánh nhanh

| Định dạng | Phù hợp | Không tự bảo toàn |
|---|---|---|
| CSV | Bảng phẳng, import/export đơn giản | Kiểu, quan hệ, constraint, logic |
| JSON | Document, API, event payload | Transaction, foreign key, schema enforcement mặc định |
| SQL dump | Sao lưu logic/chuyển giữa DBMS tương thích | Tương thích hoàn toàn giữa mọi vendor |
| Parquet | Analytics, data lake, batch processing | OLTP semantics và ràng buộc giao dịch |
| CDC stream | Đồng bộ thay đổi liên tục | Toàn bộ ngữ nghĩa nghiệp vụ nếu nguồn không cung cấp |

## 4. Xây dựng tiêu chí portability khi chọn DBMS

Tính di động nên được xem xét ngay lúc lựa chọn giải pháp, không đợi tới lúc muốn rời đi.

### 4.1. Câu hỏi đánh giá

- Có thể export toàn bộ dữ liệu bằng API hoặc công cụ được hỗ trợ không?
- Export có bao gồm schema, metadata và kiểu dữ liệu không?
- Có giới hạn kích thước, tốc độ, thời gian hoặc phí xuất dữ liệu không?
- Có thể chạy workload trên DBMS khác mà không viết lại phần lớn ứng dụng không?
- Logic nghiệp vụ nằm ở ứng dụng hay phụ thuộc nhiều vào extension/procedure?
- Có thể tái tạo quyền, audit, backup, monitoring và failover ở hệ thống đích không?
- Có thể thử migration định kỳ trên dữ liệu tổng hợp không?
- Nhà cung cấp có cam kết về định dạng xuất, thời hạn cung cấp và hỗ trợ chấm dứt dịch vụ không?

### 4.2. Ma trận chấm điểm ví dụ

Có thể chấm từng tiêu chí từ 1 đến 5 và gán trọng số theo nhu cầu:

| Tiêu chí | Trọng số ví dụ | Điểm 1 | Điểm 5 |
|---|---:|---|---|
| Export dữ liệu | 20% | Khó lấy, định dạng đóng | Export đầy đủ, tự động, tài liệu rõ |
| Tương thích schema/SQL | 15% | Nhiều cú pháp độc quyền | Dùng chuẩn phổ biến, ít chuyển đổi |
| Khả năng thay thế tính năng | 15% | Phụ thuộc tính năng không có phương án | Có lựa chọn tương đương |
| Công cụ migration | 15% | Thủ công, khó kiểm chứng | Có công cụ, mapping và kiểm tra |
| Backup/restore | 10% | Chỉ phục hồi trong dịch vụ hiện tại | Có bản sao dùng được ngoài nền tảng |
| Hạ tầng và IAM | 10% | Phụ thuộc sâu vào dịch vụ riêng | Có thể tái tạo quyền và vận hành |
| Hợp đồng và egress | 10% | Phí/điều kiện khó dự đoán | Điều kiện xuất và chấm dứt rõ |
| Kỹ năng đội ngũ | 5% | Thiếu kỹ năng thay thế | Có kỹ năng và tài liệu vận hành |

Điểm số chỉ là công cụ thảo luận, không phải kết luận tự động. Trọng số cần phản ánh quy mô dữ liệu, thời gian gián đoạn cho phép, mức quan trọng của hệ thống và ngân sách.

### 4.3. Ước lượng chi phí chuyển đổi

Tổng chi phí chuyển đổi có thể gồm:

```text
Migration Cost =
    Data Export + Data Transfer + Transformation
  + Schema Rewrite + Application Rewrite
  + Testing + Parallel Run + Downtime
  + Training + Contract Exit + Contingency
```

Ngoài tiền, cần tính thời gian của đội ngũ, rủi ro nghiệp vụ, chi phí chạy song song và chi phí cơ hội. Một dịch vụ rẻ khi bắt đầu có thể đắt khi cần rời đi; ngược lại, dịch vụ độc quyền có thể tiết kiệm tổng chi phí nếu lợi ích vận hành đủ lớn.

## 5. Kiểm kê trước khi chuyển đổi

Không bắt đầu migration bằng lệnh export. Bước đầu tiên là lập danh mục những gì đang tồn tại và phụ thuộc vào nó.

### 5.1. Kiểm kê dữ liệu và schema

Ghi nhận:

- Database, schema, bảng và partition.
- Primary key, foreign key, unique và check constraint.
- Index, view, materialized view.
- Sequence, identity và generated column.
- Trigger, function, stored procedure.
- Type, enum, extension và collation.
- Encoding, timezone, precision và quy tắc NULL.
- Dung lượng, số hàng, tốc độ tăng và phân bố dữ liệu.

### 5.2. Kiểm kê ứng dụng và tích hợp

- Service, job nền, batch và report.
- Connection pool, driver và phiên bản.
- Query SQL tĩnh, dynamic SQL và ORM.
- API, ETL, CDC, queue và consumer.
- BI dashboard, search index và cache.
- Secret, credential, certificate và IAM role.
- Backup, restore, replication và failover.
- Monitoring, alert, runbook và lịch bảo trì.

### 5.3. Kiểm kê yêu cầu nghiệp vụ

- Thời gian gián đoạn tối đa.
- Mức mất dữ liệu cho phép (RPO).
- Thời gian phục hồi mục tiêu (RTO).
- Yêu cầu nhất quán khi cutover.
- Quy định lưu trữ và xóa dữ liệu.
- Thời gian cao điểm và cửa sổ bảo trì.
- Quy trình phê duyệt, thông báo và hỗ trợ người dùng.

### 5.4. Lập dependency map

Một sơ đồ đơn giản:

```mermaid
flowchart LR
    UI["Web / Mobile"]
    API["Application services"]
    DB["Source DBMS"]
    JOB["Batch / workers"]
    BI["BI / reporting"]
    CDC["CDC / integration"]
    SEARCH["Search index"]
    OBJ["Object storage / backup"]
    UI --> API
    API --> DB
    JOB --> DB
    DB --> CDC
    CDC --> BI
    CDC --> SEARCH
    DB --> OBJ
```

Mỗi mũi tên là một luồng cần được chuyển, kiểm thử hoặc duy trì trong giai đoạn song song. Nếu chỉ chuyển database mà quên worker, report hoặc consumer CDC, hệ thống sau cutover có thể thiếu chức năng.

## 6. Phân tích khác biệt schema và kiểu dữ liệu

Hai DBMS có thể dùng cùng tên kiểu nhưng có hành vi khác nhau. Migration cần mapping rõ, không chỉ thay tên kiểu.

### 6.1. Ví dụ mapping kiểu

| Nguồn | Đích có thể dùng | Cần kiểm tra |
|---|---|---|
| PostgreSQL BIGSERIAL | Identity/sequence tương ứng | Giá trị tiếp theo, quyền sequence |
| PostgreSQL JSONB | JSON hoặc kiểu document phù hợp | Toán tử, index, validation |
| PostgreSQL TIMESTAMPTZ | Timestamp có timezone tương ứng | UTC, timezone hiển thị và chuyển đổi |
| PostgreSQL NUMERIC(p,s) | Decimal tương ứng | Precision, scale, rounding |
| PostgreSQL UUID | UUID hoặc binary/text representation | Ordering, index và format |
| PostgreSQL enum | Enum hoặc VARCHAR + CHECK | Giá trị mới, thứ tự, migration |
| Array | JSON, bảng con hoặc kiểu array tương đương | Truy vấn, constraint, null semantics |
| Range type | Hai cột biên hoặc mô hình khác | Inclusive/exclusive, overlap |

Đây là mapping minh họa, không phải quy tắc chuyển đổi tự động cho mọi sản phẩm.

### 6.2. NULL, empty string và boolean

Các hệ thống có thể khác về cách biểu diễn hoặc xử lý:

- NULL và chuỗi rỗng.
- Boolean và giá trị số.
- So sánh chuỗi, collation và phân biệt hoa/thường.
- Thứ tự NULL khi ORDER BY.
- Unique constraint với NULL.
- Implicit cast và toán tử.

Cần kiểm thử dữ liệu biên để tránh kết quả truy vấn thay đổi sau migration.

### 6.3. Ngày giờ và timezone

Một thời điểm có thể được lưu dưới dạng UTC, local time hoặc timestamp không kèm timezone. Khi chuyển, xác định rõ:

- Dữ liệu biểu diễn thời điểm tuyệt đối hay giờ địa phương.
- Timezone nguồn và đích.
- Cách xử lý daylight saving time nếu có.
- Precision mili/micro/nanosecond.
- Cách serialize trong API và file export.

Không tự thêm hoặc bỏ timezone mà không hiểu ý nghĩa nghiệp vụ.

### 6.4. Collation và chuỗi

Collation ảnh hưởng so sánh, sắp xếp, uniqueness và tìm kiếm. Hai DBMS có thể coi hai chuỗi là bằng nhau hoặc khác nhau theo quy tắc khác nhau.

Trước khi chuyển, kiểm tra dữ liệu có thể vi phạm unique constraint ở đích do collation mới. Ví dụ hai giá trị chỉ khác chữ hoa/thường có thể được coi là trùng trong hệ đích.

## 7. Chuyển logic SQL và tính năng đặc thù

### 7.1. Stored procedure và function

Liệt kê từng procedure/function, xác định:

- Được gọi từ ứng dụng hay job nào.
- Có logic nghiệp vụ quan trọng không.
- Dùng cú pháp, extension hoặc system catalog riêng nào.
- Có side effect hoặc transaction control không.
- Có thể chuyển sang SQL chuẩn, application service hay chức năng đích không.

Không chuyển procedure chỉ bằng tìm-thay cú pháp. Cần kiểm tra semantics, error handling, isolation và hiệu năng.

### 7.2. Trigger và constraint

Trigger có thể tạo audit, cập nhật cột tổng hợp, gửi notification hoặc đồng bộ bảng. Nếu hệ đích không hỗ trợ cùng hành vi, cần chuyển logic và kiểm thử thứ tự thực thi.

Constraint phải được tái tạo đúng ý nghĩa. Nếu chỉ chuyển dữ liệu mà bỏ foreign key/unique/check, hệ đích có thể chấp nhận trạng thái không hợp lệ.

### 7.3. Index và query plan

Index nguồn không có nghĩa có thể sao chép nguyên trạng sang đích. Loại index, operator class, partial index, expression index và optimizer khác nhau.

Sau migration:

1. Tạo index phù hợp với hệ đích.
2. Cập nhật statistics.
3. Chạy truy vấn đại diện.
4. So sánh execution plan và latency.
5. Đo tải đọc/ghi và dung lượng.
6. Điều chỉnh index dựa trên workload thực tế.

### 7.4. Giao dịch và isolation

Kiểm tra khác biệt về:

- Isolation level mặc định.
- Locking và deadlock behavior.
- Transactional DDL.
- Sequence và identity semantics.
- Upsert/conflict handling.
- Retry khi serialization failure.
- Giới hạn transaction và timeout.

Một ứng dụng có thể chạy đúng trên DBMS cũ nhưng sai trong tình huống concurrency ở hệ đích dù SQL đã chuyển đổi thành công.

## 8. Chiến lược migration phổ biến

Không có một chiến lược phù hợp cho mọi hệ thống. Chọn dựa trên dung lượng, tốc độ thay đổi dữ liệu, thời gian gián đoạn và khả năng đồng bộ.

### 8.1. Big bang migration

Dừng ghi ở nguồn, export dữ liệu, nạp vào đích, xác minh rồi chuyển ứng dụng sang đích.

Ưu điểm:

- Luồng triển khai đơn giản hơn.
- Không cần duy trì đồng bộ liên tục.
- Dễ xác định một thời điểm chuyển đổi.

Hạn chế:

- Downtime có thể dài.
- Không phù hợp với hệ thống có lưu lượng ghi liên tục hoặc database lớn.
- Nếu phát hiện lỗi muộn, rollback có thể khó và mất thời gian.

Phù hợp khi dữ liệu nhỏ, cửa sổ bảo trì đủ dài và có thể chấp nhận dừng dịch vụ.

### 8.2. Phased migration

Chuyển từng schema, domain, tenant hoặc nhóm chức năng.

Ưu điểm:

- Chia nhỏ rủi ro và dễ học từ đợt đầu.
- Có thể giới hạn phạm vi ảnh hưởng.
- Không cần chuyển tất cả cùng lúc.

Hạn chế:

- Có giai đoạn dữ liệu phân tán ở hai nơi.
- Cross-database transaction và join có thể phức tạp.
- Cần định nghĩa rõ nguồn dữ liệu chuẩn cho từng phần.

### 8.3. Replication hoặc CDC migration

Nạp snapshot ban đầu rồi tiếp tục chuyển thay đổi từ nguồn sang đích bằng replication/CDC cho tới khi lag gần bằng không. Sau đó tạm dừng ghi, đồng bộ phần cuối và cutover.

Ưu điểm:

- Rút ngắn thời gian ngừng ghi.
- Phù hợp database lớn hoặc workload liên tục.
- Có thể chạy kiểm chứng song song trước cutover.

Hạn chế:

- CDC có thể không chuyển mọi DDL, sequence, quyền hoặc logic.
- Cần xử lý thứ tự, duplicate, retry và schema evolution.
- Lag và lỗi connector cần được giám sát.
- Dual write không có transaction phân tán tự động.

### 8.4. Dual run

Ứng dụng hoặc pipeline chạy song song với nguồn và đích trong một khoảng thời gian để so sánh kết quả.

Dual run có thể phát hiện khác biệt trước khi chuyển toàn bộ người dùng. Nhưng nếu ghi vào cả hai DB, cần giải quyết lỗi một bên thành công, một bên thất bại, thứ tự sự kiện và idempotency. Không triển khai dual write tùy tiện bằng hai lệnh độc lập rồi giả định dữ liệu luôn giống nhau.

### 8.5. So sánh chiến lược

| Chiến lược | Downtime | Độ phức tạp | Phù hợp |
|---|---|---|---|
| Big bang | Thường cao hơn | Thấp đến vừa | Dữ liệu nhỏ, cửa sổ bảo trì dài |
| Phased | Theo từng phần | Cao ở giai đoạn song song | Domain tách biệt, có ranh giới rõ |
| Snapshot + CDC | Thấp hơn nếu thiết kế tốt | Cao | Dữ liệu lớn, thay đổi liên tục |
| Dual run | Tùy cutover | Cao | Cần so sánh hành vi trước khi chuyển |

## 9. Quy trình migration từ đầu đến cuối

Một kế hoạch chuyển đổi có thể chia thành các giai đoạn sau.

### 9.1. Giai đoạn 1: Discovery

- Xác định phạm vi database, schema và service.
- Kiểm kê object, data type, query và integration.
- Đo dung lượng và tốc độ tăng dữ liệu.
- Ghi yêu cầu RPO, RTO và downtime.
- Lập dependency map.
- Xác định chủ sở hữu và người phê duyệt từng thành phần.

### 9.2. Giai đoạn 2: Assessment và mapping

- Chọn hệ đích và phiên bản.
- Lập schema mapping.
- Phân loại tính năng tương thích, cần thay thế hoặc loại bỏ.
- Ước lượng dung lượng, throughput và chi phí.
- Xác định các rủi ro về dữ liệu, bảo mật và hợp đồng.
- Lập danh sách test case và tiêu chí chấp nhận.

### 9.3. Giai đoạn 3: Build target

- Tạo hạ tầng, database và network.
- Tạo role, user, secret và quyền.
- Tạo schema, index, constraint, view và logic thay thế.
- Thiết lập backup, monitoring, alert và runbook.
- Kiểm tra restore trên hệ đích.

### 9.4. Giai đoạn 4: Trial migration

Chạy thử với dữ liệu tổng hợp hoặc bản sao đã được phê duyệt riêng. Đo thời gian export, transfer, transform, load, index build và validation.

Lặp lại thử nghiệm cho tới khi thời gian và sai khác nằm trong ngưỡng chấp nhận. Không dùng dữ liệu production trên máy cá nhân chỉ để có kết quả thử nhanh.

### 9.5. Giai đoạn 5: Data migration

Tùy chiến lược:

- Export snapshot.
- Nạp dữ liệu theo thứ tự phụ thuộc khóa ngoại.
- Chuyển large object/file nếu có.
- Đồng bộ delta/CDC.
- Kiểm tra sequence/identity.
- Nạp index và constraint theo kế hoạch.
- Ghi nhận checkpoint, lỗi và số lượng hàng.

### 9.6. Giai đoạn 6: Application migration

- Cập nhật driver và connection pool.
- Chuyển SQL và ORM.
- Thay stored procedure/trigger.
- Cập nhật transaction handling.
- Chuyển secret, endpoint và TLS.
- Kiểm thử retry, timeout và error mapping.
- Kiểm tra worker, report, ETL, BI và consumer.

### 9.7. Giai đoạn 7: Validation

- So sánh số hàng theo bảng/partition.
- So sánh checksum hoặc hash theo batch.
- Kiểm tra null, duplicate, orphan và constraint.
- Kiểm tra business invariant.
- Chạy truy vấn đại diện.
- Kiểm thử quyền, audit và backup.
- Đo hiệu năng và concurrency.

### 9.8. Giai đoạn 8: Cutover

- Thông báo cửa sổ chuyển đổi.
- Dừng hoặc hạn chế ghi ở nguồn.
- Chuyển delta cuối cùng.
- Xác nhận lag bằng 0 hoặc trong ngưỡng đã thống nhất.
- Chạy kiểm tra cuối.
- Chuyển endpoint/traffic.
- Theo dõi lỗi và metric.
- Giữ nguồn ở trạng thái chỉ đọc theo thời hạn được phê duyệt.

### 9.9. Giai đoạn 9: Stabilization và decommission

- Theo dõi hệ đích trong thời gian ổn định.
- Đối soát dữ liệu và xử lý sai lệch.
- Hoàn thiện runbook, backup và alert.
- Đào tạo đội ngũ.
- Xác nhận các consumer đã chuyển.
- Xóa tài nguyên nguồn theo retention và quy trình phê duyệt sau khi hết thời hạn rollback.

## 10. Kiểm chứng dữ liệu sau chuyển đổi

Một migration thành công cần chứng minh dữ liệu và hành vi nghiệp vụ đúng, không chỉ kết thúc lệnh import.

### 10.1. So sánh số lượng hàng

Theo từng bảng hoặc partition, so sánh:

- Tổng số hàng.
- Số hàng theo trạng thái.
- Số NULL ở cột quan trọng.
- Số duplicate theo khóa nghiệp vụ.
- Số hàng theo khoảng thời gian.
- Số hàng bị bỏ qua hoặc lỗi.

Số lượng bằng nhau là điều kiện cần, chưa đủ: hai tập dữ liệu có thể có cùng số hàng nhưng nội dung khác.

### 10.2. Checksum/hash theo batch

Có thể tạo checksum trên các trường đã chuẩn hóa và so sánh theo batch. Cần chuẩn hóa encoding, timezone, decimal và thứ tự hàng trước khi hash.

Không dùng một hash toàn bảng quá lớn nếu không thể định vị sai khác. Chia theo khóa hoặc partition để tìm vùng bị lệch.

### 10.3. Kiểm tra quan hệ và constraint

Kiểm tra:

- Orphan foreign key.
- Primary key trùng hoặc mất.
- Unique constraint không còn thỏa.
- CHECK và NOT NULL.
- Quan hệ nhiều-nhiều.
- Sequence/identity không bị lùi sau giá trị lớn nhất.
- Trigger hoặc logic tạo dữ liệu tự động hoạt động đúng.

Nếu nạp dữ liệu trước khi tạo constraint, cần xác thực toàn bộ dữ liệu trước khi bật constraint hoặc chuyển traffic.

### 10.4. Kiểm tra business invariant

Ví dụ:

- Tổng số tiền của các dòng chi tiết khớp tổng đơn hàng theo quy tắc làm tròn.
- Số enrollment không vượt giới hạn lớp.
- Trạng thái thanh toán và đơn hàng nhất quán.
- Số dư không âm nếu nghiệp vụ cấm.
- Không có học viên đăng ký trùng một khóa trong cùng kỳ.

Các invariant nghiệp vụ thường phát hiện lỗi mà row count hoặc checksum không giải thích được.

### 10.5. So sánh truy vấn và hiệu năng

Chạy bộ truy vấn đại diện trên nguồn và đích, so sánh:

- Kết quả logic.
- Thời gian p50/p95/p99.
- CPU, I/O và memory.
- Lock wait, deadlock và throughput.
- Query plan và index usage.

Kết quả truy vấn có thể khác do collation, timezone, NULL semantics hoặc precision; cần đánh giá theo quy tắc nghiệp vụ, không chỉ so chuỗi hiển thị.

## 11. Cutover, rollback và khả năng quay lại

Rollback của migration database phức tạp hơn đổi một URL. Khi hệ đích đã nhận ghi mới, nguồn có thể không còn là bản sao mới nhất.

### 11.1. Chuẩn bị rollback trước cutover

Xác định:

- Điều kiện kích hoạt rollback.
- Người có quyền quyết định.
- Thời hạn rollback.
- Nguồn dữ liệu chuẩn ở từng giai đoạn.
- Cách giữ hoặc đồng bộ các ghi phát sinh sau cutover.
- Cách chuyển endpoint/traffic trở lại.
- Tác động của schema mới lên dữ liệu.
- RPO/RTO nếu phải phục hồi.

### 11.2. Khi nào có thể quay lại đơn giản?

Nếu sau cutover chưa có ghi nào ở đích và nguồn vẫn đầy đủ, có thể chuyển traffic trở lại nguồn sau khi xác nhận. Nhưng nếu đích đã nhận giao dịch mới, đổi connection string về nguồn sẽ làm mất hoặc phân nhánh dữ liệu.

Cần một trong các phương án:

- Chặn ghi ở đích và trích delta ngược về nguồn.
- Duy trì replication hai chiều đã được thiết kế và kiểm thử.
- Phát lại event/outbox theo idempotency.
- Khôi phục từ backup và chấp nhận RPO đã phê duyệt.
- Hoàn tất forward-fix trên đích nếu rollback dữ liệu quá rủi ro.

### 11.3. Rollback schema không đồng nghĩa rollback dữ liệu

Một migration có thể thêm cột, chuyển dữ liệu, rồi xóa cột cũ. Sau khi dữ liệu mới được ghi, migration down có thể không khôi phục đủ thông tin cũ.

Thiết kế expand-and-contract giúp giảm rủi ro:

1. Thêm cấu trúc mới mà code cũ vẫn dùng được.
2. Ghi/đọc tương thích trong giai đoạn chuyển.
3. Backfill và xác minh dữ liệu.
4. Chuyển ứng dụng sang cấu trúc mới.
5. Ngừng dùng cấu trúc cũ.
6. Chỉ xóa cấu trúc cũ sau khi hết thời hạn rollback.

### 11.4. Quyết định rollback dựa trên tiêu chí

Ví dụ tiêu chí cần xác định trước:

- Sai khác dữ liệu vượt ngưỡng.
- Tỷ lệ lỗi vượt SLO.
- Latency p95/p99 vượt ngưỡng trong khoảng thời gian quy định.
- Consumer quan trọng không nhận được sự kiện.
- Lỗi quyền hoặc bảo mật.
- Không thể phục hồi trong RTO.

Không chờ tới khi sự cố lan rộng mới xác định ai quyết định rollback.

## 12. Quản lý thay đổi liên tục trong giai đoạn song song

Khi nguồn vẫn nhận ghi trong lúc nạp dữ liệu, cần đồng bộ phần thay đổi sau snapshot.

### 12.1. Snapshot rồi đồng bộ delta

Một quy trình thường gặp:

1. Ghi nhận snapshot/consistent point.
2. Export dữ liệu tại điểm đó.
3. Nạp snapshot vào đích.
4. Bắt đầu đọc change stream sau điểm snapshot.
5. Áp dụng insert/update/delete theo thứ tự cần thiết.
6. Theo dõi lag và lỗi.
7. Khi cutover, dừng ghi nguồn và áp dụng phần delta cuối.

Cần bảo đảm snapshot và CDC không bỏ sót hoặc áp dụng trùng sự kiện ở ranh giới. Dùng log position, LSN, binlog position hoặc checkpoint theo công cụ/DBMS.

### 12.2. Idempotency và thứ tự sự kiện

Consumer có thể nhận lại một change event sau retry. Thao tác áp dụng nên idempotent hoặc có cơ chế deduplication theo event ID/position.

Cần xử lý update tới trước insert, delete lặp lại, transaction nhiều hàng và schema thay đổi. Không giả định message broker luôn giao đúng một lần.

### 12.3. Sequence và generated ID

Nếu đích tạo ID mới trong lúc nguồn còn tiếp tục tạo ID, có thể xảy ra xung đột. Chọn chiến lược:

- Giữ nguyên ID nguồn và đồng bộ sequence.
- Dùng namespace/range ID riêng.
- Dùng UUID nếu phù hợp.
- Ánh xạ ID nguồn sang ID đích bằng bảng mapping.

Sau nạp dữ liệu, kiểm tra giá trị tiếp theo của sequence/identity lớn hơn các ID đã dùng theo quy tắc của DBMS.

## 13. Giảm lock-in ngay trong thiết kế mới

Một số quyết định ban đầu có thể giảm chi phí chuyển đổi về sau.

### 13.1. Tạo abstraction ở ranh giới hợp lý

- Đặt truy cập dữ liệu sau repository/DAO hoặc service interface khi có lợi ích rõ.
- Dùng migration script có version và review.
- Quản lý schema contract cho API và event.
- Tách business rule quan trọng khỏi các function độc quyền nếu không cần chạy trong DB.
- Tránh để mọi module phụ thuộc trực tiếp vào catalog hoặc extension riêng.

Không nên tạo abstraction quá mức. Một lớp wrapper tự viết cho mọi câu SQL có thể tăng phức tạp mà không giảm lock-in thực tế. Hãy trừu tượng hóa những điểm có khả năng thay đổi và có ranh giới rõ.

### 13.2. Ưu tiên chuẩn và giao diện phổ biến khi phù hợp

- SQL phổ biến cho truy vấn quan hệ.
- JDBC/ODBC cho client phù hợp.
- CSV/JSON/Parquet cho mục tiêu trao đổi tương ứng.
- API và schema versioning cho tích hợp.
- Backup logic/physical có quy trình restore đã kiểm thử.
- IaC và configuration-as-code để tái tạo hạ tầng.

Chuẩn mở giảm chi phí tích hợp, nhưng vẫn cần test tương thích với sản phẩm và phiên bản thực tế.

### 13.3. Giữ bản xuất và khả năng khôi phục

Định kỳ thực hiện bài tập:

- Export dữ liệu/schema.
- Restore sang một môi trường khác.
- Kiểm tra ứng dụng có đọc được dữ liệu.
- Xác minh quyền, index, constraint và logic quan trọng.
- Đo thời gian và chi phí.
- Ghi nhận bước thủ công và phần không chuyển được.

Một kế hoạch portability chưa từng được thử chỉ là giả định.

### 13.4. Tài liệu hóa phần phụ thuộc có chủ đích

Duy trì danh mục:

- Tính năng độc quyền đang dùng.
- Lý do lựa chọn.
- Giá trị mang lại.
- Phương án thay thế.
- Chi phí và thời gian chuyển đổi ước tính.
- Người sở hữu và thời điểm đánh giá lại.

Điều này giúp tổ chức biết mình đang đánh đổi điều gì.

## 14. Chiến lược chuyển đổi theo quy mô và yêu cầu

| Bối cảnh | Hướng tiếp cận thường cân nhắc | Rủi ro cần kiểm soát |
|---|---|---|
| Database nhỏ, downtime chấp nhận được | Big bang + backup + validation | Thời gian import và lỗi mapping |
| Database lớn, ghi liên tục | Snapshot + CDC + cutover ngắn | Lag, thứ tự, duplicate, schema drift |
| Nhiều domain độc lập | Phased migration | Giai đoạn dữ liệu phân tán và tích hợp |
| Ứng dụng dùng nhiều procedure độc quyền | Chuyển logic theo module trước | Sai khác semantics và performance |
| Dữ liệu phân tích | Export sang Parquet/data lake và kiểm chứng | Kiểu dữ liệu, partition, lineage |
| Hệ thống yêu cầu RPO rất thấp | Replication/CDC và runbook failover | Consistency, failback và kiểm thử |
| Nhà cung cấp có phí egress cao | Ước lượng trước, thử export theo batch | Chi phí, thời gian và giới hạn API |

Bảng này gợi ý hướng phân tích, không thay thế thiết kế chi tiết theo workload và DBMS cụ thể.

## 15. Rủi ro dữ liệu, bảo mật và hợp đồng khi rời nhà cung cấp

### 15.1. Bảo vệ dữ liệu trong quá trình xuất

Export có thể tạo một bản sao đầy đủ của dữ liệu. Cần:

- Mã hóa khi truyền và khi lưu.
- Hạn chế người có quyền tạo và tải dump.
- Dùng vị trí lưu tạm có quyền truy cập giới hạn.
- Không gửi file dump qua email hoặc kênh chat thông thường.
- Theo dõi ai đã xuất, tải và xóa bản sao.
- Hủy bản sao tạm theo chính sách sau khi hoàn tất.
- Kiểm tra dữ liệu nhạy cảm và yêu cầu lưu trữ.

### 15.2. Encryption key và secrets

Nếu dữ liệu được mã hóa bằng khóa do nhà cung cấp quản lý, cần biết có thể xuất dữ liệu ở dạng plaintext hợp lệ hay phải chuyển khóa. Không mặc định có thể mang nguyên KMS key sang nền tảng khác.

Lập kế hoạch cho:

- Giải mã và mã hóa lại.
- Xoay vòng credential.
- Chuyển certificate/TLS.
- IAM mapping.
- Audit và secret management.
- Kiểm soát bản sao và key material.

Không đưa private key, password hoặc token vào dump hay tài liệu migration.

### 15.3. Hợp đồng và điều kiện chấm dứt

Đọc và làm rõ:

- Quyền sở hữu và quyền xuất dữ liệu.
- Định dạng, API và thời gian cung cấp export.
- Phí egress, phí snapshot hoặc phí hỗ trợ migration.
- Thời hạn truy cập sau khi chấm dứt.
- Chính sách xóa dữ liệu và backup còn lưu.
- Hỗ trợ chuyển giao và nghĩa vụ bảo mật.
- License cho công cụ hoặc extension.
- Điều kiện lưu trữ theo khu vực địa lý.

Đây là phần cần phối hợp với pháp chế, mua sắm và bảo mật; không suy luận điều khoản từ tài liệu kỹ thuật.

## 16. Ví dụ thực hành: chuyển một schema PostgreSQL sang hệ đích

Giả sử hệ thống học tập có ba bảng students, courses, enrollments và đang dùng PostgreSQL. Mục tiêu là chuyển sang một PostgreSQL instance mới hoặc một DBMS tương thích hơn.

### 16.1. Lập baseline ở nguồn

Trong môi trường được phép, ghi nhận:

```sql
SELECT 'students' AS table_name, COUNT(*) AS row_count
FROM students
UNION ALL
SELECT 'courses', COUNT(*) FROM courses
UNION ALL
SELECT 'enrollments', COUNT(*) FROM enrollments;
```

Ghi lại schema, constraint, index, sequence, trigger, view, role và phiên bản extension. Lưu kết quả baseline cùng thời điểm và snapshot identifier.

### 16.2. Tạo schema ở đích

Dùng migration script đã review để tạo bảng và constraint. Không sao chép mọi quyền của nguồn một cách máy móc; ánh xạ role theo nguyên tắc least privilege và xác minh service account.

### 16.3. Export và load dữ liệu

Với hai PostgreSQL tương thích, có thể dùng công cụ dump/restore phù hợp. Với DBMS khác, cần export theo định dạng trung gian hoặc công cụ migration có mapping kiểu.

Chọn thứ tự load để tôn trọng foreign key, hoặc nạp trước rồi validate/bật constraint theo kế hoạch đã kiểm soát. Ghi checkpoint và lỗi theo batch.

### 16.4. Kiểm chứng

So sánh:

- Row count từng bảng.
- Checksum theo khóa hoặc batch.
- Primary/foreign key và unique.
- NULL, decimal, timestamp, Unicode.
- Sequence tiếp theo.
- Truy vấn JOIN và báo cáo đại diện.
- Quyền truy cập và audit.
- Latency của các truy vấn quan trọng.

### 16.5. Chạy ứng dụng thử trên đích

Dùng một bản ứng dụng test kết nối tới đích với credential riêng. Chạy read/write test bằng dữ liệu tổng hợp, kiểm tra transaction, rollback, retry và concurrency. Nếu so sánh kết quả nguồn/đích, dùng cùng input và kiểm soát thời điểm dữ liệu.

### 16.6. Cutover mô phỏng

Trong diễn tập, giả lập dừng ghi, áp dụng delta cuối, chuyển endpoint và chạy smoke test. Ghi thời gian từng bước, điều kiện thành công, lỗi cần xử lý và thời điểm quyết định rollback.

Không thực hiện cutover thật nếu chưa có phê duyệt và runbook của tổ chức.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao không đủ hoặc nguy hiểm | Cách làm phù hợp |
|---|---|---|
| “Export CSV là đã có portability.” | CSV không giữ schema, logic, quyền và transaction | Đánh giá toàn bộ stack |
| “Dùng SQL chuẩn thì không lock-in.” | Extension, procedure, IAM, backup và hợp đồng vẫn có thể độc quyền | Kiểm kê theo lớp |
| “Chỉ cần đổi connection string.” | Schema, SQL, driver, quyền và semantics có thể khác | Migration và test end-to-end |
| “Row count bằng nhau nghĩa dữ liệu đúng.” | Nội dung và quan hệ có thể sai dù số hàng giống nhau | Checksum, constraint và business invariant |
| “CDC chuyển được mọi thứ.” | CDC thường không chuyển DDL, quyền và toàn bộ logic | Lập kế hoạch object riêng |
| “Dual write đơn giản là gọi hai DB.” | Có thể một bên commit, một bên lỗi | Idempotency, outbox hoặc replication được thiết kế |
| “Rollback chỉ cần đổi endpoint về nguồn.” | Đích có thể đã nhận dữ liệu mới | Đồng bộ ngược hoặc quyết định forward-fix |
| “Temporal/sequence/index tự chuyển tương đương.” | Semantics và tính năng phụ thuộc DBMS | Mapping và test theo feature |
| “Backup nguồn là đủ.” | Chưa chắc restore được trên hệ đích | Restore rehearsal và validation |
| “Staging có thể dùng dữ liệu thật cho tiện.” | Có thể mở rộng phạm vi dữ liệu nhạy cảm | Synthetic data hoặc quy trình phê duyệt riêng |
| “Xóa hệ thống nguồn ngay sau cutover.” | Có thể mất cửa sổ rollback và bằng chứng đối soát | Giữ read-only theo thời hạn được duyệt |
| “Tính portability một lần là đủ.” | Schema, tính năng và hợp đồng thay đổi | Thử export/restore định kỳ |

## 18. Checklist đánh giá portability và migration readiness

Trước khi chọn giải pháp hoặc bắt đầu chuyển đổi:

- [ ] Có danh mục dữ liệu, schema, object và dependency.
- [ ] Có định nghĩa mục tiêu portability và mức lock-in chấp nhận được.
- [ ] Có export format và quy trình lấy dữ liệu được tài liệu hóa.
- [ ] Đã kiểm tra phí, giới hạn, thời gian và điều khoản egress.
- [ ] Có schema mapping cho data type, collation, timezone, NULL và precision.
- [ ] Đã kiểm kê stored procedure, trigger, extension, index và feature riêng.
- [ ] Có kế hoạch chuyển ứng dụng, driver, connection pool, secret và IAM.
- [ ] Có kế hoạch cho ETL, CDC, BI, search, worker và consumer.
- [ ] Đã xác định downtime, RPO, RTO và nguồn dữ liệu chuẩn.
- [ ] Đã chọn chiến lược big bang, phased, CDC hoặc dual run.
- [ ] Có trial migration và dữ liệu kiểm thử phù hợp.
- [ ] Có row count, checksum, constraint và business invariant validation.
- [ ] Có performance test và concurrency test.
- [ ] Có cutover checklist, người quyết định và điều kiện rollback.
- [ ] Đã thử restore backup và kiểm tra khả năng phục hồi.
- [ ] Có kế hoạch bảo vệ file export, encryption key và secrets.
- [ ] Có thời hạn giữ nguồn cũ, decommission và xóa dữ liệu được phê duyệt.
- [ ] Có runbook, đào tạo và chủ sở hữu vận hành hệ đích.

## 19. Bài tập tự kiểm tra

**Câu 1.** Data portability là gì? Vì sao không thể chỉ định nghĩa nó là khả năng tải CSV?

**Câu 2.** Vendor lock-in có thể xuất hiện ở những lớp nào ngoài dữ liệu?

**Câu 3.** Nêu ba lợi ích có thể khiến tổ chức chấp nhận một phụ thuộc nhà cung cấp có chủ đích.

**Câu 4.** So sánh CSV, JSON, SQL dump và Parquet theo mục đích sử dụng.

**Câu 5.** Vì sao chuẩn mở không bảo đảm mọi DBMS có hành vi giống nhau?

**Câu 6.** Nêu ít nhất sáu nhóm đối tượng cần kiểm kê trước migration.

**Câu 7.** Vì sao phải kiểm tra timezone, collation, NULL và decimal khi chuyển DBMS?

**Câu 8.** So sánh big bang migration và phased migration.

**Câu 9.** Snapshot + CDC giúp giảm downtime như thế nào? Cần kiểm soát những gì?

**Câu 10.** Vì sao dual write tới hai database không tự động bảo đảm nhất quán?

**Câu 11.** Phân biệt RPO và RTO trong kế hoạch chuyển đổi.

**Câu 12.** Nêu bốn cách kiểm chứng dữ liệu sau migration ngoài row count.

**Câu 13.** Vì sao phải kiểm tra sequence/identity sau khi nạp dữ liệu?

**Câu 14.** Vì sao đổi connection string chưa đủ để chuyển ứng dụng sang DBMS mới?

**Câu 15.** Khi nào rollback bằng cách đổi endpoint về nguồn có thể gây mất dữ liệu?

**Câu 16.** Expand-and-contract giúp migration schema an toàn hơn như thế nào?

**Câu 17.** Nêu những phụ thuộc có thể bị bỏ sót nếu chỉ chuyển bảng và dữ liệu.

**Câu 18.** Vì sao cần bảo vệ file export và encryption key trong quá trình migration?

**Câu 19.** Tại sao không nên xóa nguồn ngay sau cutover?

**Câu 20.** Hãy đề xuất một kế hoạch migration ngắn cho hệ thống có database lớn và vẫn cần nhận giao dịch trong phần lớn thời gian chuyển đổi.

### Đáp án gợi ý

1. Là khả năng trích xuất, chuyển đổi và sử dụng dữ liệu ở hệ khác với mức mất mát/công sức chấp nhận được; CSV không giữ logic, constraint, quyền, transaction và nhiều metadata.
2. SQL/logic, tính năng DBMS, driver/API, hạ tầng, IAM, backup, monitoring, tích hợp, hợp đồng, kỹ năng và quy trình.
3. Triển khai nhanh, giảm gánh nặng vận hành, có tính năng/hiệu năng/độ sẵn sàng khó tự xây.
4. CSV cho bảng phẳng; JSON cho document/API; SQL dump cho schema+dữ liệu trong DBMS tương thích; Parquet cho analytics và dữ liệu cột quy mô lớn.
5. Chuẩn có phần tùy chọn, cách triển khai và extension khác nhau; phiên bản và cấu hình cũng ảnh hưởng semantics.
6. Database/schema/table, constraints/index/view, procedure/trigger/extension, ứng dụng/driver, worker/ETL/BI, backup/IAM/monitoring, hợp đồng và yêu cầu nghiệp vụ.
7. Vì chúng ảnh hưởng cách so sánh, sắp xếp, chuyển đổi, độ chính xác và kết quả truy vấn; dữ liệu có thể bị trùng hoặc đổi ý nghĩa.
8. Big bang chuyển trong một cửa sổ với downtime tập trung; phased chuyển từng phần nhưng phải quản lý dữ liệu và luồng tích hợp song song.
9. Nạp snapshot ban đầu rồi áp dụng change stream đến khi lag thấp; cần checkpoint, thứ tự, duplicate, schema evolution và cutover cuối.
10. Một transaction có thể thành công ở DB này nhưng thất bại ở DB kia; cần idempotency, outbox, replication hoặc cơ chế phối hợp được kiểm thử.
11. RPO là mức mất dữ liệu tối đa chấp nhận; RTO là thời gian mục tiêu để phục hồi dịch vụ.
12. Checksum/hash theo batch, kiểm tra foreign key/orphan, NULL/duplicate, business invariant, truy vấn đại diện, sequence và performance.
13. Để ID mới không trùng hoặc thấp hơn các ID đã nạp, tránh lỗi insert sau cutover.
14. Driver, SQL, schema, transaction, quyền, secret, connection pool và consumer có thể khác.
15. Khi đích đã nhận ghi mới mà nguồn chưa được đồng bộ ngược; đổi endpoint sẽ bỏ lại các giao dịch chỉ có ở đích.
16. Thêm cấu trúc mới tương thích, backfill, chuyển ứng dụng, ngừng dùng cấu trúc cũ rồi mới xóa sau thời hạn rollback.
17. Trigger, procedure, sequence, extension, role, IAM, backup, CDC, ETL, BI, search, worker, monitoring và hợp đồng.
18. File export có thể chứa toàn bộ dữ liệu; khóa và secrets có thể quyết định khả năng giải mã và quyền truy cập.
19. Cần thời gian đối soát, ổn định, rollback và tuân thủ retention; xóa sớm có thể làm mất đường quay lại.
20. Kiểm kê và mapping; tạo hệ đích; trial với dữ liệu tổng hợp; snapshot + CDC; validation; diễn tập cutover; dừng ghi nguồn ngắn hạn; áp dụng delta cuối; chuyển traffic; giám sát; giữ nguồn read-only trong cửa sổ rollback.

## Ghi nhớ

- **Data portability** là khả năng chuyển dữ liệu và tiếp tục sử dụng nó ở hệ thống khác; **vendor lock-in** có thể nằm ở schema, logic, API, hạ tầng, bảo mật, tích hợp, hợp đồng và kỹ năng.
- CSV/JSON/SQL dump/Parquet giải quyết các mục đích khác nhau; không định dạng nào tự bảo toàn toàn bộ semantics của DBMS.
- Kiểm kê schema, SQL, trigger, procedure, index, driver, IAM, backup, consumer và yêu cầu nghiệp vụ trước khi chọn phương án.
- Chọn big bang, phased, snapshot + CDC hoặc dual run dựa trên dung lượng, tốc độ ghi, downtime và năng lực vận hành.
- Migration phải kiểm chứng row count, checksum, constraint, business invariant, sequence, truy vấn, hiệu năng và quyền.
- Rollback cần kế hoạch cho dữ liệu phát sinh sau cutover; đổi endpoint đơn thuần có thể làm mất giao dịch.
- Giảm lock-in bằng chuẩn phù hợp, abstraction đúng chỗ, tài liệu hóa phụ thuộc và thử export/restore định kỳ.
