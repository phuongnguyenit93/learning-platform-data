# Đánh giá rủi ro của thay đổi schema và chuyển đổi dữ liệu

Thay đổi schema hoặc chuyển đổi dữ liệu có thể ảnh hưởng đến mọi phiên bản ứng dụng đang chạy, mọi truy vấn và mọi dịch vụ đọc/ghi cùng một nguồn dữ liệu. Một câu lệnh DDL có thể giữ lock lâu, làm tăng replication lag hoặc khiến request timeout. Một job backfill có thể chiếm I/O, tạo dữ liệu trùng hoặc ghi đè cập nhật mới. Một lần đổi kiểu dữ liệu tưởng như đơn giản có thể làm ứng dụng cũ không đọc được dữ liệu mới.

Vì vậy, trước khi đưa thay đổi dữ liệu vào production, nhóm cần đánh giá cả **tính tương thích**, **tác động khi thực thi**, **tính đúng đắn của dữ liệu**, **khả năng phục hồi** và **khả năng quan sát**. Mục tiêu là biết thay đổi ảnh hưởng đến ai, có thể gây lỗi gì, làm thế nào triển khai từng bước và bằng chứng nào chứng minh dữ liệu vẫn đúng sau chuyển đổi.

## 1. Phân biệt thay đổi schema và chuyển đổi dữ liệu

**Schema change** thay đổi cấu trúc hoặc quy tắc của dữ liệu: thêm/xóa cột, đổi kiểu, thêm index, constraint, bảng, partition hoặc quan hệ. **Data migration** chuyển đổi các giá trị hoặc bản ghi hiện có sang định dạng, cấu trúc hoặc quy tắc mới.

Hai loại thay đổi thường đi cùng nhau nhưng có rủi ro khác nhau:

| Loại thay đổi | Ví dụ | Rủi ro chính |
|---|---|---|
| Additive schema change | Thêm cột nullable, bảng mới, index mới | Ứng dụng cũ có thể không xử lý schema mới; DDL có thể tạo lock hoặc tải I/O |
| Alter schema | Đổi kiểu, tăng/giảm độ dài, thay nullability | Rewrite dữ liệu, lock, truncate/rounding, lỗi tương thích |
| Destructive schema change | Xóa cột/bảng, bỏ index, thu hẹp miền giá trị | Code hoặc consumer cũ vẫn phụ thuộc; khó rollback sau khi mất dữ liệu |
| Data backfill | Điền giá trị mới cho bản ghi cũ | Tải lớn, race condition, ghi đè dữ liệu mới, job chạy lặp |
| Data transformation | Chuẩn hóa format, đổi đơn vị, tách/gộp trường | Sai logic nghiệp vụ, mất độ chính xác hoặc thông tin |
| Data movement | Chuyển bảng, partition, database hoặc storage | Sai lệch giữa nguồn/đích, downtime, replication lag và cutover lỗi |

Một thay đổi có thể thuộc nhiều loại. Ví dụ, chuyển `full_name` thành `given_name` và `family_name` gồm thêm cột, backfill, đổi code đọc/ghi, kiểm tra dữ liệu rồi mới xóa cột cũ. Không nên xem toàn bộ việc này là một migration duy nhất không thể tách.

## 2. Bắt đầu từ mục đích và phạm vi ảnh hưởng

Trước khi viết migration, hãy xác định lý do thay đổi và thành phần nào phụ thuộc vào cấu trúc hiện tại.

### Xác định phạm vi dữ liệu

- Database, schema, bảng, partition, cột, index và constraint bị tác động.
- Số lượng bản ghi, kích thước dữ liệu, tốc độ tăng trưởng và phân bố giá trị.
- Tỷ lệ dữ liệu NULL, trùng, sai định dạng hoặc nằm ngoài miền mới.
- Các quan hệ khóa chính/khóa ngoại và dữ liệu tham chiếu.
- Transaction đang chạy, trigger, stored procedure, view và scheduled job.
- Backup, replication, CDC, data warehouse, search index và hệ thống báo cáo.

Không chỉ tìm trong repository của một service. Dữ liệu có thể được đọc bởi batch job, dashboard, ETL, ad hoc query, consumer, đối tác hoặc ứng dụng cũ. Cần xác định owner của từng consumer và cách liên lạc khi thay đổi ảnh hưởng đến họ.

### Lập dependency map cho schema

Với mỗi bảng hoặc trường thay đổi, ghi nhận producer, reader, writer, consumer, luồng dữ liệu và phiên bản ứng dụng đang triển khai. Xác định có writer nào không đi qua service chính hay không. Một ứng dụng có thể đã bỏ dùng cột cũ, nhưng báo cáo đêm hoặc job đối soát vẫn đọc cột đó.

### Xác định mức độ quan trọng

Đánh giá tác động nếu thay đổi thất bại:

- Có làm mất hoặc sai dữ liệu giao dịch không?
- Có ảnh hưởng thanh toán, số dư, đơn hàng, quyền truy cập hoặc dữ liệu pháp lý không?
- Có làm ngừng ghi toàn bộ dịch vụ hay chỉ một chức năng phụ?
- Có thể khôi phục từ backup/PITR không và RPO có đáp ứng không?
- Có thể triển khai lại hoặc roll-forward mà không cần downtime không?
- Blast radius gồm một tenant, một bảng hay nhiều dịch vụ?

Mức kiểm soát và phê duyệt cần dựa trên criticality, khả năng đảo ngược và chính sách thay đổi của tổ chức.

## 3. Phân loại rủi ro theo tính chất thay đổi

### Thay đổi additive

Thêm cột nullable, bảng hoặc index thường dễ tương thích hơn thay đổi phá hủy, nhưng vẫn cần kiểm tra:

- Code cũ có dùng `SELECT *`, positional mapping hoặc ORM mapping nhạy với thứ tự cột không?
- Thêm cột có default làm database phải rewrite bảng theo phiên bản engine hay không?
- Index được tạo có giữ lock hoặc tăng I/O đáng kể không?
- Schema mới có vượt giới hạn kích thước row, index hoặc storage không?
- Consumer có từ chối field mới trong payload hoặc schema event không?

### Thay đổi kiểu dữ liệu hoặc nullability

Đổi kiểu có thể làm mất độ chính xác, thay đổi semantics so sánh hoặc yêu cầu rewrite. Thu hẹp `VARCHAR`, chuyển số thập phân sang số nguyên hoặc đổi timestamp/múi giờ cần khảo sát dữ liệu trước. Thêm `NOT NULL` cần xác định mọi bản ghi hiện tại và mọi writer trong thời gian triển khai đều cung cấp giá trị hợp lệ.

### Thay đổi destructive

Xóa cột, bảng, index hoặc giá trị enum cũ là thay đổi có rủi ro cao vì có thể làm code cũ lỗi ngay hoặc làm mất khả năng phục hồi. Chỉ thực hiện sau khi chứng minh không còn reader/writer, có backup phù hợp và đã qua thời gian quan sát theo kế hoạch.

### Thay đổi dữ liệu lớn

Backfill hoặc transform hàng triệu bản ghi có thể gây tải kéo dài, lock contention, replication lag, tăng dung lượng log và ảnh hưởng query production. Cần đánh giá tốc độ xử lý, batch size, concurrency, thời gian chạy, khả năng pause/resume và giới hạn I/O.

## 4. Kiểm tra tương thích giữa các phiên bản ứng dụng

Trong triển khai liên tục, không phải mọi instance đều được cập nhật cùng lúc. Trong một khoảng thời gian, phiên bản cũ và mới có thể cùng đọc/ghi database. Schema cần hỗ trợ giai đoạn chuyển tiếp đó.

### Backward compatibility

Phiên bản ứng dụng mới vẫn hoạt động với schema cũ hoặc dữ liệu cũ trong thời gian chuyển tiếp. Điều này giúp rollout code mới trước khi hoàn tất mọi migration dữ liệu.

### Forward compatibility

Phiên bản ứng dụng cũ vẫn hoạt động khi schema hoặc dữ liệu đã có phần mở rộng mới. Điều này hữu ích khi schema được mở rộng trước, trong khi một số instance cũ vẫn đang chạy.

Hai khái niệm phụ thuộc vào cách ứng dụng truy vấn và ánh xạ dữ liệu. Ví dụ, thêm cột thường tương thích với code cũ dùng danh sách cột tường minh, nhưng có thể gây lỗi với mapper giả định số lượng cột cố định hoặc consumer từ chối field lạ.

### Tương thích ở tầng API và event

Thay đổi database thường lan ra payload API và event. Cần xem xét:

- Thêm field có default hoặc nullable có ảnh hưởng consumer cũ không?
- Đổi tên hoặc xóa field có consumer nào còn dùng không?
- Thay đổi enum có làm client cũ không parse được giá trị mới không?
- Thay đổi đơn vị, format ngày giờ hoặc semantics có phá hợp đồng không?
- Schema registry hoặc contract test có phát hiện incompatibility không?

Không chỉ kiểm tra schema database. Cần kiểm tra mọi contract được tạo ra từ dữ liệu đó.

## 5. Dùng chiến lược expand-and-contract

Expand-and-contract tách một thay đổi lớn thành các bước nhỏ, cho phép code cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp. Đây là chiến lược thường phù hợp khi cần đổi cấu trúc dữ liệu mà không dừng dịch vụ.

Ví dụ đổi `customer_name` thành hai trường `first_name` và `last_name`:

### Giai đoạn 1: Expand

1. Thêm `first_name` và `last_name` dưới dạng nullable hoặc có trạng thái tương thích phù hợp.
2. Giữ `customer_name` cũ.
3. Triển khai code mới có thể đọc dữ liệu mới và fallback sang trường cũ khi cần.
4. Bảo đảm code cũ vẫn hoạt động với schema đã mở rộng.

### Giai đoạn 2: Dual-write hoặc chuyển writer

1. Cập nhật writer để ghi trường mới và duy trì trường cũ trong thời gian chuyển tiếp nếu cần.
2. Xác định thứ tự ghi và xử lý lỗi khi một trong hai đường ghi thất bại.
3. Theo dõi tỷ lệ bản ghi có đủ hai trường và phát hiện sai lệch giữa chúng.
4. Không giả định hai lần ghi độc lập là nguyên tử; ưu tiên một transaction chung hoặc cơ chế đồng bộ có thể phục hồi.

Dual-write có thể tạo ra trạng thái chỉ một bên được cập nhật nếu tiến trình lỗi giữa chừng. Cần có nguồn chuẩn, cơ chế retry idempotent, reconciliation và quy tắc xử lý xung đột. Nếu có thể, nên dùng một writer duy nhất hoặc một transaction để tránh hai nguồn dữ liệu cùng trở thành nguồn chuẩn.

### Giai đoạn 3: Backfill

1. Chuyển đổi dữ liệu cũ sang trường mới theo batch.
2. Dùng checkpoint để tiếp tục từ vị trí đã hoàn tất.
3. Chỉ cập nhật bản ghi chưa được writer mới xử lý hoặc dùng điều kiện version để tránh ghi đè dữ liệu mới.
4. Theo dõi tiến độ, lỗi, lag và tài nguyên.
5. Đối soát dữ liệu mới với dữ liệu nguồn.

### Giai đoạn 4: Switch reads

1. Chuyển reader sang trường mới theo từng nhóm hoặc canary.
2. So sánh kết quả đọc cũ/mới trong phạm vi an toàn nếu cần.
3. Theo dõi lỗi, null rate, mismatch và hành vi nghiệp vụ.
4. Giữ fallback trong thời gian quan sát đã định.

### Giai đoạn 5: Contract

1. Xác nhận không còn code, job, consumer hoặc báo cáo đọc/ghi trường cũ.
2. Ngừng dual-write và bỏ fallback sau khi đạt điều kiện.
3. Xóa trường cũ trong một thay đổi riêng có phê duyệt.
4. Theo dõi sau DDL và giữ phương án phục hồi dữ liệu nếu còn yêu cầu.

Không gộp expand và contract vào cùng một lần phát hành nếu điều đó khiến rollback ứng dụng không còn tương thích với schema. Việc thu hẹp schema thường nên thực hiện sau khi phiên bản mới đã ổn định và mọi consumer đã chuyển đổi.

## 6. Đánh giá rủi ro DDL, lock và thời gian thực thi

DDL có thể cần metadata lock, table lock hoặc rewrite dữ liệu. Hành vi chính xác phụ thuộc database engine, phiên bản, loại bảng, kích thước dữ liệu và câu lệnh.

Trước khi chạy DDL, xác định:

- Loại lock cần lấy và mức độ ảnh hưởng đến SELECT/INSERT/UPDATE/DELETE.
- Có cần scan hoặc rewrite toàn bảng không?
- Thời gian chạy dự kiến trên kích thước dữ liệu gần production.
- Dung lượng tạm, transaction log/WAL và I/O cần thiết.
- Tác động đến replica, CDC, backup và các job đang đọc dữ liệu.
- Cách hủy hoặc dừng câu lệnh và hậu quả khi hủy giữa chừng.
- Có thể chạy online/concurrently hoặc theo partition không?

### Online DDL không đồng nghĩa không có rủi ro

Một số hệ quản trị hỗ trợ thao tác online hoặc concurrent, ví dụ tạo index concurrently ở PostgreSQL hoặc các chế độ online DDL trong một số phiên bản MySQL. Tuy nhiên, mỗi tùy chọn có giới hạn riêng: có thể vẫn cần lock ngắn ở đầu/cuối, tạo tải I/O lớn, chờ transaction lâu hoặc thất bại khi có thay đổi đồng thời. Cần kiểm tra tài liệu đúng phiên bản engine và thử trên dữ liệu đại diện.

### Lock và transaction dài

Migration chạy trong transaction dài có thể giữ lock, làm vacuum/cleanup bị chậm hoặc khiến WAL/undo tăng. Nếu migration chờ lock, các request mới có thể xếp hàng phía sau và gây gián đoạn dù câu lệnh chưa thực thi nhiều công việc. Nên đặt lock timeout, statement timeout hoặc cơ chế giới hạn thời gian phù hợp; theo dõi blocking session và có người chịu trách nhiệm dừng khi vượt ngưỡng.

### Index và constraint

Tạo index trên bảng lớn có thể tiêu thụ CPU, I/O, storage và ảnh hưởng ghi. Thêm constraint có thể yêu cầu scan toàn bảng. Nếu engine hỗ trợ tạo constraint chưa validate hoặc validate riêng, có thể chia bước để giảm lock; cần hiểu trạng thái trung gian và bảo đảm ứng dụng không dựa vào constraint chưa được thực thi đầy đủ.

## 7. Lập kế hoạch backfill và chuyển đổi dữ liệu

Backfill cần được thiết kế như một workload production có giới hạn, không phải một script chạy một lần rồi hy vọng hoàn tất.

### Chia batch và checkpoint

- Chia theo khóa ổn định, range hoặc partition để mỗi batch có phạm vi rõ.
- Đặt batch size và concurrency có thể điều chỉnh.
- Lưu checkpoint sau mỗi batch đã commit.
- Thiết kế job idempotent để chạy lại không tạo dữ liệu trùng hoặc làm sai kết quả.
- Có thể pause, resume và giới hạn tốc độ khi production bận.
- Tránh offset pagination trên tập dữ liệu thay đổi lớn nếu có thể gây bỏ sót hoặc lặp; dùng keyset/range theo khóa ổn định khi phù hợp.

### Tránh ghi đè cập nhật mới

Giả sử backfill đọc bản ghi lúc 10:00, writer mới cập nhật bản ghi lúc 10:01, rồi backfill ghi kết quả cũ lúc 10:02. Dữ liệu mới có thể bị ghi đè. Cách phòng tránh gồm:

- Chỉ cập nhật khi cột đích còn NULL hoặc chưa có version mới.
- Dùng `updated_at`, row version hoặc compare-and-set để phát hiện bản ghi thay đổi kể từ lúc đọc.
- Chạy backfill theo snapshot/sequence có watermark và xử lý phần thay đổi phát sinh sau watermark.
- Phân định một writer chuẩn và tránh dual-write không có cơ chế đồng bộ.

Điều kiện cập nhật phải phản ánh semantics thực tế. Chỉ dựa vào timestamp có thể không đủ nếu clock lệch hoặc timestamp không được cập nhật nhất quán.

### Tính toán tốc độ và tác động

Ước lượng số bản ghi, kích thước, tốc độ xử lý và thời gian hoàn thành. Nếu còn 50 triệu bản ghi và tốc độ an toàn là 5.000 bản ghi/giây, thời gian lý thuyết khoảng 10.000 giây, chưa tính retry, throttling, index maintenance và thời gian nghỉ. Dùng số đo thử nghiệm để điều chỉnh, không chỉ dựa vào tốc độ tối đa trong môi trường nhỏ.

Theo dõi:

- Rows scanned, rows updated, rows skipped và rows failed.
- Batch duration, retry count, checkpoint và thời gian còn lại ước tính.
- CPU, memory, IOPS, lock wait, connection pool và transaction log/WAL.
- Replication lag, CDC lag, query latency và error rate của ứng dụng.
- Tỷ lệ NULL, mismatch, duplicate và giá trị ngoài miền sau chuyển đổi.

## 8. Kiểm chứng chất lượng dữ liệu trước và sau migration

Không chạy migration chỉ dựa trên giả định rằng dữ liệu cũ sạch. Trước khi chuyển đổi, hãy khảo sát phân bố và các ngoại lệ.

### Preflight checks

- Đếm tổng số bản ghi và số bản ghi trong từng trạng thái.
- Đếm NULL, chuỗi rỗng, giá trị trùng, giá trị ngoài miền và bản ghi mồ côi.
- Xác định giá trị lớn nhất/nhỏ nhất, độ dài chuỗi, precision và format.
- Kiểm tra khóa ngoại, unique key và invariant nghiệp vụ.
- Ước lượng dữ liệu cần chuyển đổi và các trường hợp không thể ánh xạ.
- Lấy mẫu và kiểm tra thủ công các trường hợp biên.

### Validation sau migration

- Đếm số bản ghi đã chuyển đổi, bỏ qua và thất bại; giải thích mọi chênh lệch.
- So sánh control total trước/sau như tổng tiền, số lượng, số dư hoặc số event.
- Kiểm tra unique, foreign key, nullability và miền giá trị mới.
- Đối chiếu mẫu bản ghi theo định danh và xác minh mapping.
- Kiểm tra tính toàn vẹn giữa bảng nguồn/đích và các hệ thống downstream.
- Chạy truy vấn nghiệp vụ và smoke test qua ứng dụng.
- Theo dõi lỗi constraint, query latency, replication lag và SLI sau cutover.

Tổng số bản ghi bằng nhau chưa chứng minh nội dung đúng. Hai bản ghi có thể bị hoán đổi, giá trị bị làm tròn hoặc trạng thái sai nhưng tổng số vẫn khớp. Cần kiểm tra theo định danh, invariant và các control total phù hợp.

### Xử lý bản ghi không thể chuyển đổi

Không tự ý bỏ qua hoặc gán default cho bản ghi không hợp lệ. Xác định nhóm lỗi, nguồn chuẩn, tác động và cách xử lý: sửa dữ liệu, đưa vào quarantine, yêu cầu owner nghiệp vụ quyết định hoặc dừng migration. Lưu danh sách bản ghi bị loại trừ có kiểm soát và bảo đảm không làm lộ dữ liệu nhạy cảm.

## 9. Rollback, roll-forward và giới hạn phục hồi

Rollback schema/data không đơn giản như quay lại một commit code. Sau khi dữ liệu mới được ghi, migration có thể không đảo ngược được nếu thông tin cũ đã bị xóa, làm tròn hoặc biến đổi mất mát.

### Khi rollback khả thi

- Schema cũ vẫn tồn tại và tương thích với ứng dụng cũ.
- Dữ liệu gốc được giữ lại hoặc có thể tái tạo chính xác.
- Các writer mới chưa tạo trạng thái mà code cũ không hiểu.
- Migration có script down được kiểm thử trên dữ liệu đại diện.
- Có backup/PITR phù hợp và thời gian phục hồi nằm trong mục tiêu.

### Khi roll-forward an toàn hơn

Nếu đã xóa cột, đổi semantics hoặc ghi dữ liệu mới không thể chuyển ngược chính xác, có thể cần sửa bằng migration tiếp theo. Ví dụ, sau khi chuyển tiền từ số thực sang decimal, nếu giá trị cũ đã bị làm tròn thì rollback có thể không phục hồi độ chính xác ban đầu. Hoặc sau khi phát sinh giao dịch mới theo schema mới, code cũ có thể không diễn giải đúng trạng thái.

### Không mặc định chạy down migration

Trước khi chạy rollback, xác định:

- Có mất dữ liệu mới hoặc cập nhật sau migration không?
- Script down có thể chạy trên trạng thái dữ liệu hiện tại không?
- Có side effect ở hệ thống ngoài database không?
- Replica, CDC, cache, search index và event consumer cần được đồng bộ lại thế nào?
- Có cần tạm dừng writer hoặc traffic trong quá trình khôi phục không?
- Có thể kiểm tra trạng thái sau rollback và đối soát không?

Với thay đổi dữ liệu quan trọng, phương án phục hồi có thể là restore vào môi trường tạm, trích xuất dữ liệu hợp lệ, rồi merge theo quy trình kiểm soát thay vì restore đè toàn bộ production.

## 10. Triển khai migration trong release an toàn

Một kế hoạch triển khai cần phối hợp schema, code, backfill và traffic. Trình tự cụ thể tùy thay đổi, nhưng có thể dùng mẫu sau:

```mermaid
flowchart TD
    A[Đánh giá scope và consumer] --> B[Preflight dữ liệu và tương thích]
    B --> C[Backup và xác nhận recovery]
    C --> D[Expand schema]
    D --> E[Deploy code tương thích]
    E --> F[Chuyển writer / dual-write có kiểm soát]
    F --> G[Backfill theo batch]
    G --> H[Validate và reconcile]
    H --> I[Switch reads theo canary]
    I --> J[Quan sát và xác nhận ổn định]
    J --> K[Contract trong release riêng]
    H --> L{Có sai lệch hoặc SLI xấu?}
    I --> L
    L -->|Có| M[Dừng rollout, đánh giá rollback/roll-forward]
    M --> N[Phục hồi và xác minh]
    L -->|Không| J
```

### Trước khi triển khai

- Xác nhận owner dữ liệu, consumer, phạm vi và thời gian thay đổi.
- Chạy preflight và lưu baseline.
- Thử migration trên dữ liệu có kích thước và phân bố gần production.
- Xác nhận backup/PITR và khả năng restore theo yêu cầu.
- Review lock, thời gian chạy, resource impact và điều kiện dừng.
- Chuẩn bị dashboard, alert, runbook và người trực.

### Trong khi triển khai

- Chạy DDL theo thứ tự đã định và quan sát lock/blocking.
- Triển khai code theo chiến lược tương thích.
- Backfill theo batch, checkpoint và throttling.
- Theo dõi replication/CDC lag, query latency, error rate và data mismatch.
- Dừng khi vượt ngưỡng đã xác định; không tiếp tục chỉ để hoàn tất tiến độ.

### Sau khi triển khai

- Chạy validation và reconciliation trên phạm vi đầy đủ.
- Xác nhận reader/writer và consumer đã chuyển sang schema mới.
- Theo dõi trong thời gian ổn định đã thống nhất.
- Chỉ contract sau khi hết phụ thuộc cũ và có phê duyệt.
- Lưu migration version, kết quả, phát hiện và bằng chứng đóng.

## 11. Kiểm soát tác động đến replication, backup và vận hành

Migration có thể làm tăng WAL/binlog/transaction log, khiến replica hoặc CDC consumer chậm. Một job backfill cập nhật quá nhiều hàng có thể làm queue replication tích lũy, tăng storage và khiến read replica phục vụ dữ liệu cũ.

Trước và trong migration, theo dõi:

- Replication lag theo thời gian và theo byte/transaction nếu có.
- CDC connector lag, offset và khả năng bắt kịp sau khi backfill kết thúc.
- Transaction log/WAL/binlog volume, retention và dung lượng đĩa.
- Backup duration và khả năng hoàn tất backup trong cửa sổ vận hành.
- Query latency và lock wait của ứng dụng.
- Vacuum, compaction, index build hoặc maintenance task bị trì hoãn.
- Dung lượng tạm và dung lượng tăng thêm sau khi thêm cột/index.

Nếu replica lag vượt ngưỡng, cần giảm batch size/concurrency hoặc tạm dừng backfill. Không chỉ nhìn database primary khỏe rồi kết luận an toàn; consumer có thể đọc từ replica và gặp dữ liệu stale.

## 12. Quan sát migration và đặt điều kiện dừng

Migration cần telemetry riêng để người vận hành biết tiến trình và tác động. Tối thiểu nên có:

- Migration ID, version, start/end time và trạng thái từng bước.
- Rows scanned/updated/skipped/failed và checkpoint hiện tại.
- Batch duration, throughput, retry và estimated completion time.
- Lock wait, blocking session, deadlock và statement duration.
- CPU, memory, I/O, storage, transaction log và connection pool.
- Replication/CDC lag, query latency, error rate và SLI nghiệp vụ.
- Data validation mismatch, constraint violation và số bản ghi quarantine.

Điều kiện dừng có thể gồm:

- Lock vượt thời gian cho phép hoặc ảnh hưởng request production.
- Replication/CDC lag tăng vượt ngưỡng hoặc không thể bắt kịp.
- Error rate, latency hoặc availability vượt ngưỡng SLO.
- Batch failure hoặc mismatch tăng bất thường.
- Dung lượng đĩa/log tiến gần giới hạn an toàn.
- Phát hiện mapping sai hoặc mất dữ liệu ngoài dự kiến.

Điều kiện dừng phải có hành động cụ thể: pause job, stop DDL, giảm tốc độ, chuyển sang read-only, rollback hoặc kích hoạt incident process. Cần xác định ai có quyền dừng và ai quyết định tiếp tục.

## 13. Ví dụ: đổi cấu trúc địa chỉ khách hàng

Một ứng dụng đang lưu toàn bộ địa chỉ trong trường `address_text`. Nhóm muốn chuyển sang `street`, `ward`, `city` và `postal_code` để hỗ trợ tìm kiếm và báo cáo.

Nhóm đánh giá thấy có 40 triệu bản ghi, nhiều địa chỉ cũ không có postal code và một số hệ thống báo cáo đọc trực tiếp `address_text`. Thay đổi được chia thành các bước:

1. Thêm các cột mới ở dạng nullable; giữ `address_text`.
2. Triển khai code đọc có fallback và writer ghi các trường mới cùng trường cũ trong một transaction theo quy tắc đã thống nhất.
3. Chạy backfill theo key range, giới hạn batch để giữ query latency và replication lag trong ngưỡng.
4. Đối chiếu bản ghi đã parse, lưu nhóm không thể tách chính xác vào quarantine để owner dữ liệu quyết định.
5. Chuyển một phần reader sang cấu trúc mới, so sánh kết quả và theo dõi lỗi.
6. Xác nhận báo cáo, ETL và consumer đã chuyển đổi; ngừng đọc trường cũ.
7. Chỉ xóa `address_text` trong một release riêng sau thời gian quan sát và phê duyệt.

Trong quá trình backfill, nhóm phát hiện một số bản ghi được cập nhật đồng thời. Job dùng điều kiện version để không ghi đè dữ liệu mới hơn. Sau khi hoàn tất, nhóm kiểm tra tỷ lệ parse thành công, số bản ghi quarantine, tính đầy đủ của trường mới, query plan và replication lag. Nếu dữ liệu không thể ánh xạ chính xác, họ giữ nguyên thông tin gốc và ghi nhận quyết định nghiệp vụ thay vì tự suy diễn.

Ví dụ cho thấy migration không chỉ là câu lệnh thêm cột; nó bao gồm tương thích code, chuyển đổi dữ liệu, consumer, xác minh và thời điểm loại bỏ cấu trúc cũ.

## 14. Bằng chứng cần có trong Operational Readiness Review

Trong ORR, nhóm cần trình bày kế hoạch và kết quả kiểm soát rủi ro của thay đổi schema/data.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Change scope | Migration ID, schema diff, bảng/cột, owner và consumer | Đã xác định đầy đủ nơi sử dụng schema cũ chưa? |
| Data inventory | Row count, size, null/duplicate/orphan và phân bố dữ liệu | Có hiểu chất lượng và quy mô dữ liệu hiện tại không? |
| Compatibility | Contract test, phiên bản code, reader/writer và rollout order | Code cũ/mới có cùng hoạt động trong giai đoạn chuyển tiếp không? |
| DDL assessment | Lock, rewrite, online mode, thời gian và tài nguyên | Có nguy cơ block request hoặc cạn storage không? |
| Backfill plan | Batch, checkpoint, idempotency, throttling và resume | Job có thể dừng/chạy lại mà không làm sai dữ liệu không? |
| Data validation | Invariant, control total, mismatch và reconciliation | Có chứng minh dữ liệu sau chuyển đổi đúng không? |
| Recovery plan | Backup/PITR, rollback/roll-forward và giới hạn | Có phục hồi được nếu migration thất bại giữa chừng không? |
| Operations | Dashboard, alert, stop condition, owner và runbook | Ai theo dõi và quyết định dừng/tiếp tục? |
| Completion evidence | Migration status, consumer cutover và contract approval | Có đủ bằng chứng trước khi xóa cấu trúc cũ không? |

Bằng chứng nên có schema diff, migration script/version, preflight report, test trên dữ liệu đại diện, query plan, lock test, backfill run log, checkpoint, validation/reconciliation report, backup/restore evidence, dashboard và approval record. Ghi rõ database engine/version, môi trường, kích thước dữ liệu, thời điểm và giới hạn của bài test.

### Câu hỏi review trước go-live

- Thay đổi có backward/forward compatibility trong toàn bộ rollout window không?
- Có reader, writer, job hoặc consumer nào còn phụ thuộc schema cũ không?
- DDL có rewrite, lock hoặc tăng transaction log đến mức ảnh hưởng production không?
- Backfill có idempotent, checkpoint, pause/resume và tránh ghi đè cập nhật mới không?
- Dữ liệu cũ đã được khảo sát và các trường hợp không thể chuyển đổi có owner chưa?
- Backup/PITR và phương án phục hồi có được xác minh cho phạm vi dữ liệu bị tác động không?
- Replication/CDC lag, query latency và capacity có được giám sát không?
- Điều kiện dừng, rollback/roll-forward và người có quyền quyết định đã rõ chưa?
- Có validation sau migration và bằng chứng trước khi contract không?

## 15. Những sai lầm thường gặp

- **Thêm cột luôn an toàn:** mapper, `SELECT *`, schema contract hoặc default có thể làm code cũ lỗi.
- **DDL online nghĩa là không lock:** nhiều thao tác vẫn cần lock ngắn, I/O lớn hoặc chờ transaction.
- **Chạy một migration lớn trong một transaction là an toàn:** transaction dài có thể giữ lock và tăng log, gây tác động diện rộng.
- **Backfill chỉ cần chạy một lần:** job có thể crash, bị pause hoặc cần chạy lại; phải có checkpoint và idempotency.
- **Dual-write tự bảo đảm đồng bộ:** một bên có thể ghi thành công trong khi bên kia thất bại.
- **Tổng row count bằng nhau nghĩa là dữ liệu đúng:** nội dung có thể sai, bị hoán đổi hoặc làm tròn.
- **Rollback code là đủ:** schema và dữ liệu đã thay đổi có thể không tương thích với code cũ.
- **Xóa cột ngay sau khi deploy code mới:** job, báo cáo hoặc consumer cũ có thể vẫn sử dụng.
- **Migration chạy xong là có thể contract:** cần xác minh toàn bộ reader/writer và thời gian quan sát.
- **Không cần backup vì migration có script down:** script down có thể mất dữ liệu hoặc không đảo ngược được transform.
- **Không cần theo dõi replica:** lag có thể làm downstream đọc dữ liệu cũ hoặc mất freshness SLO.
- **Bỏ qua bản ghi lỗi để job hoàn tất:** có thể che giấu mất mát dữ liệu; cần quarantine, owner và quyết định rõ.

## 16. Checklist đánh giá schema change và data migration

1. Mục đích, owner, phạm vi bảng/cột và consumer bị ảnh hưởng đã được xác định chưa?
2. Quy mô, chất lượng và các ngoại lệ của dữ liệu hiện tại đã được khảo sát chưa?
3. Thay đổi additive, alter hay destructive; có tương thích với mọi phiên bản code trong rollout không?
4. Có kế hoạch expand-and-contract và thời điểm contract riêng không?
5. DDL đã được đánh giá lock, rewrite, index build, transaction log và thời gian chạy chưa?
6. Backfill có batch, checkpoint, idempotency, pause/resume và bảo vệ cập nhật mới không?
7. Dual-write hoặc chuyển writer có nguồn chuẩn, xử lý lỗi một phần và reconciliation không?
8. Có preflight, validation sau migration, invariant và control total không?
9. Backup/PITR, rollback/roll-forward và giới hạn mất dữ liệu đã được xác nhận chưa?
10. Replication lag, CDC, query latency, storage và SLI có dashboard/alert không?
11. Có điều kiện dừng, owner, runbook và quyền quyết định khi vượt ngưỡng không?
12. Có bằng chứng contract cũ chỉ được xóa sau khi mọi consumer đã chuyển đổi không?
13. Findings và rủi ro còn lại có owner, thời hạn và người chấp nhận phù hợp không?

Đánh giá rủi ro của thay đổi schema và chuyển đổi dữ liệu giúp nhóm nhìn thấy ảnh hưởng xuyên suốt từ database đến ứng dụng, consumer và vận hành. Khi tính tương thích được bảo đảm theo từng giai đoạn, DDL và backfill có giới hạn, dữ liệu được đối soát và phương án phục hồi được thử, ORR có cơ sở để quyết định thay đổi có thể triển khai production an toàn hay chưa.
