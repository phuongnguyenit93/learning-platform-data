# Tách thay đổi mở rộng, chuyển đổi sử dụng và loại bỏ cấu trúc cũ

Thay đổi schema database thường được triển khai cùng một phiên bản ứng dụng. Cách làm này có thể hoạt động khi chỉ có một instance và không có consumer khác, nhưng production thường chạy nhiều phiên bản song song trong lúc rollout. Một số instance vẫn dùng code cũ, instance mới đã chạy code mới, worker nền có thể deploy ở thời điểm khác và báo cáo hoặc dịch vụ khác vẫn đọc cùng bảng dữ liệu.

Nếu một bản phát hành đổi tên hoặc xóa cột ngay khi code mới được triển khai, các instance cũ có thể lỗi. Nếu code mới yêu cầu cột vừa được thêm nhưng migration chưa hoàn tất trên một vùng, rollout có thể thất bại. Nếu dữ liệu được chuyển đổi quá nhanh, database có thể bị khóa lâu, tăng replication lag hoặc làm ảnh hưởng traffic đang phục vụ.

**Expand-Migrate-Contract** là cách chia một thay đổi dữ liệu thành các giai đoạn tương thích ngược. Nhóm mở rộng schema trước để phiên bản cũ vẫn hoạt động, chuyển đổi code và dữ liệu theo từng bước, sau đó chỉ loại bỏ cấu trúc cũ khi không còn consumer nào phụ thuộc. Cách làm này giảm yêu cầu phải deploy ứng dụng và schema trong cùng một thời điểm.

Trong Operational Readiness, nhóm cần chứng minh thứ tự migration, khả năng tương thích giữa các phiên bản, tiến độ backfill, cách xác minh dữ liệu, điều kiện rollback và thời điểm an toàn để contract cấu trúc cũ.

## 1. Ba giai đoạn Expand, Migrate và Contract

### Expand — mở rộng cấu trúc

Thêm cấu trúc mới mà vẫn giữ cấu trúc cũ để phiên bản đang chạy tiếp tục hoạt động. Ví dụ:

- Thêm cột mới cho một thuộc tính đang lưu ở cột cũ.
- Thêm bảng mới hoặc bảng mapping.
- Thêm index theo cách không chặn traffic quá lâu.
- Thêm field tùy chọn vào event hoặc API response.
- Thêm constraint ở chế độ có thể triển khai theo từng bước.

Trong giai đoạn này, không xóa hoặc đổi tên thành phần mà code cũ vẫn sử dụng. Cấu trúc mới thường được thêm theo cách cho phép dữ liệu cũ chưa được chuyển đổi ngay.

### Migrate — chuyển đổi code và dữ liệu

Triển khai code có thể hoạt động với schema mở rộng, chuyển dần việc ghi và đọc sang cấu trúc mới, rồi backfill dữ liệu cũ. Nhóm cần kiểm tra rằng dữ liệu mới và dữ liệu đã chuyển đổi không bị lệch.

Migrate có thể bao gồm nhiều lần phát hành:

- Phiên bản tương thích đọc cả cũ và mới.
- Phiên bản bắt đầu ghi cấu trúc mới.
- Tiến trình backfill dữ liệu lịch sử.
- Phiên bản chuyển đọc chính sang cấu trúc mới.
- Phiên bản ngừng ghi cấu trúc cũ sau khi mọi consumer đã chuyển.

### Contract — loại bỏ cấu trúc cũ

Khi đã xác minh không còn code, worker, báo cáo, job hoặc tích hợp nào sử dụng cấu trúc cũ, nhóm mới loại bỏ cột, bảng, index hoặc logic tương thích cũ. Đây là giai đoạn có tính phá hủy cao hơn vì rollback ứng dụng có thể không còn tương thích với schema mới.

Sơ đồ tổng quát:

~~~mermaid
flowchart TD
    A[Current schema and old application] --> B[Expand schema]
    B --> C[Deploy compatibility release]
    C --> D[Backfill and reconcile data]
    D --> E[Switch reads to new structure]
    E --> F[Stop old writes and retire old consumers]
    F --> G{All old dependencies removed?}
    G -->|No| F
    G -->|Yes| H[Contract old schema]
    H --> I[Verify service and data]
~~~

Ba giai đoạn là một quy trình có thể kéo dài qua nhiều lần deploy và nhiều change window. Không nhất thiết phải hoàn thành tất cả trong một release.

## 2. Vì sao cần tương thích giữa các phiên bản?

Production thường có thời gian mà nhiều phiên bản cùng tồn tại:

- Rolling deployment cập nhật từng instance.
- Blue/green deployment giữ cả môi trường cũ và mới trong thời gian chuyển traffic.
- Canary chỉ đưa một phần traffic vào phiên bản mới.
- Worker, scheduler và consumer message queue có lịch phát hành riêng.
- Một số client hoặc tích hợp bên ngoài nâng cấp chậm hơn dịch vụ.

Trong khoảng chuyển tiếp, schema cần phục vụ cả code cũ và code mới. Cần xem xét ít nhất bốn trường hợp:

| Ứng dụng | Schema | Kỳ vọng |
|---|---|---|
| Code cũ | Schema cũ | Hành vi hiện tại tiếp tục hoạt động |
| Code cũ | Schema đã expand | Không bị lỗi vì có thêm cột/bảng mới |
| Code mới | Schema đã expand | Code mới có thể hoạt động trong chế độ tương thích |
| Code mới | Schema cũ | Chỉ được phép nếu code mới có chủ đích hỗ trợ; nếu không, migration phải hoàn tất trước khi deploy code cần cấu trúc mới |

Không nên giả định mọi thay đổi additive đều an toàn. Thêm cột NOT NULL không có default có thể thất bại khi bảng đã có dữ liệu; thêm default có thể gây rewrite hoặc lock tùy database/version; thêm enum value có thể làm consumer cũ không hiểu giá trị mới.

Hãy xác định rõ compatibility matrix cho từng lần phát hành và kiểm tra cả ứng dụng, worker, batch job, reporting, ETL và consumer sự kiện.

## 3. Lập inventory trước khi thay đổi schema

Trước khi sửa database, cần biết cấu trúc đang được sử dụng ở đâu. Một cột có thể được truy cập bởi:

- API service và background worker.
- Scheduled job, stored procedure hoặc database trigger.
- BI report, data warehouse, ETL và export.
- Consumer message hoặc tích hợp đối tác.
- Script vận hành, migration cũ và công cụ hỗ trợ.
- Ứng dụng di động hoặc client có thể gửi payload cũ.

Với mỗi thành phần, ghi:

1. Owner và nhóm trực vận hành.
2. Phiên bản đang chạy và chu kỳ phát hành.
3. Cột, bảng, view, procedure hoặc event được sử dụng.
4. Hành vi đọc/ghi và tần suất truy cập.
5. Khả năng nâng cấp và thời gian cần để chuyển đổi.
6. Cách xác minh đã ngừng phụ thuộc vào cấu trúc cũ.

Nếu không xác định được consumer, chưa thể kết luận contract an toàn. Có thể dùng query audit, database activity, application telemetry hoặc static search để bổ sung bằng chứng, nhưng cần tính tới truy cập hiếm theo tháng/quý và job chỉ chạy trong kỳ đối soát.

## 4. Thiết kế giai đoạn Expand an toàn

Giai đoạn Expand cần tạo schema mới mà không phá vỡ phiên bản hiện tại.

### Thêm cột hoặc bảng mới

Giả sử bảng orders có cột legacy_status và nhóm muốn chuyển sang status_code. Một migration expand có thể thêm cột mới cho phép NULL:

~~~sql
ALTER TABLE orders
ADD COLUMN status_code VARCHAR(32);
~~~

Code cũ tiếp tục đọc và ghi legacy_status. Cột mới tồn tại nhưng chưa được xem là nguồn dữ liệu chính. Nhóm có thể thêm index hoặc bảng mapping trong một migration riêng để kiểm soát thời gian và tác động.

Không nên đổi tên legacy_status ngay khi thêm status_code. Đổi tên có thể làm code cũ lỗi tức thì.

### Chọn nullable và default có chủ đích

Cho phép NULL trong giai đoạn đầu giúp thêm cột mà không cần chuyển toàn bộ dữ liệu ngay. Sau khi backfill và xác minh, nhóm có thể bổ sung NOT NULL hoặc constraint.

Default cần được đánh giá theo database và phiên bản cụ thể. Một default có thể được áp dụng cho mọi row mới nhưng không nhất thiết chuyển dữ liệu lịch sử theo cách mong muốn. Một số DDL có thể khóa hoặc rewrite bảng lớn. Cần kiểm tra kế hoạch thực thi và tài liệu của hệ quản trị dữ liệu đang dùng.

### Tạo index theo cách phù hợp với production

Tạo index trên bảng lớn có thể tiêu tốn I/O, CPU và lock. Một số database hỗ trợ tạo index online hoặc concurrent, nhưng cú pháp, giới hạn và điều kiện khác nhau. Cần kiểm tra:

- Index có làm chặn ghi hoặc đọc trong thời gian dài không?
- Có giới hạn về transaction khi tạo online/concurrently không?
- Nếu thao tác thất bại, có index dở dang cần dọn không?
- Có đủ dung lượng tạm thời không?
- Replication lag và query latency thay đổi thế nào?

Không áp dụng một cú pháp online index chung cho mọi database.

### Constraint theo từng bước

Với bảng lớn, có thể thêm constraint trước ở trạng thái chưa validate nếu database hỗ trợ, sau đó xác minh dữ liệu và validate riêng. Cách này cho phép tách việc bắt đầu bảo vệ dữ liệu mới với việc quét toàn bộ dữ liệu cũ. Chi tiết phụ thuộc hệ quản trị dữ liệu.

## 5. Deploy code tương thích trước khi chuyển dữ liệu

Sau Expand, triển khai phiên bản code có thể chạy với schema mở rộng. Phiên bản này không được yêu cầu cột mới đã có dữ liệu cho toàn bộ row nếu backfill chưa hoàn tất.

Một số chiến lược:

### Dual-read

Code đọc trường mới nếu đã có giá trị hợp lệ; nếu chưa có, đọc trường cũ và chuyển đổi theo quy tắc đã thống nhất. Cần xác định cách xử lý khi cả hai trường có giá trị nhưng khác nhau.

Không nên âm thầm ưu tiên một trường mà không ghi nhận mismatch. Nếu có dữ liệu lệch, cần metric hoặc log có kiểm soát để điều tra.

### Dual-write

Code ghi cả trường cũ và mới trong cùng transaction database để giữ hai biểu diễn đồng bộ trong giai đoạn chuyển tiếp. Cách này giúp code cũ và mới cùng đọc được dữ liệu mới.

Dual-write có rủi ro:

- Một nhánh ghi thành công còn nhánh kia thất bại nếu không cùng transaction.
- Hai trường có thể áp dụng quy tắc chuẩn hóa khác nhau.
- Một consumer khác vẫn chỉ ghi trường cũ.
- Nhiều writer cùng tồn tại có thể ghi đè theo thứ tự không mong muốn.

Nếu cả hai trường nằm trong cùng database, nên ghi trong cùng transaction và có test cho mọi đường ghi. Nếu nằm ở hai hệ thống khác nhau, không được giả định một transaction cục bộ bảo vệ cả hai; cần outbox, event hoặc reconciliation.

### Read switch

Sau khi dữ liệu mới đã được backfill và kiểm tra, chuyển code đọc chính sang cấu trúc mới. Có thể dùng feature flag hoặc rollout theo nhóm để giới hạn phạm vi. Cần có cách quay lại đọc cấu trúc cũ trong khoảng thời gian mà dữ liệu cũ vẫn được duy trì.

## 6. Backfill dữ liệu lịch sử

Backfill là tiến trình chuyển dữ liệu hiện có sang cấu trúc mới. Với bảng lớn, không nên mặc định chạy một câu UPDATE toàn bảng trong một transaction dài.

Một backfill an toàn thường có:

- Chia batch theo khóa ổn định hoặc phạm vi thời gian.
- Giới hạn số row mỗi batch và tốc độ xử lý.
- Checkpoint để biết đã xử lý tới đâu.
- Có thể chạy lại mà không tạo kết quả sai (idempotent).
- Chỉ cập nhật row chưa được chuyển hoặc có version phù hợp.
- Có retry cho lỗi tạm thời và xử lý riêng row lỗi.
- Theo dõi thời gian, số row, lỗi và replication lag.
- Có khả năng pause/resume khi tải production tăng.

Ví dụ truy vấn minh họa:

~~~sql
UPDATE orders
SET status_code = CASE legacy_status
    WHEN 'NEW' THEN 'PENDING'
    WHEN 'PAID' THEN 'CONFIRMED'
    WHEN 'VOID' THEN 'CANCELLED'
    ELSE 'REVIEW_REQUIRED'
END
WHERE id > :last_processed_id
  AND id <= :batch_end_id
  AND status_code IS NULL;
~~~

Đây là ví dụ đơn giản. Trước khi dùng cần xác định mapping đầy đủ, kiểu dữ liệu, cách xử lý giá trị không biết và cách đồng bộ với các writer đang hoạt động. Không để giá trị không nhận diện bị chuyển thành trạng thái mặc định có thể gây hiểu nhầm nghiệp vụ.

### Xử lý dữ liệu thay đổi trong lúc backfill

Trong khi backfill chạy, ứng dụng vẫn có thể cập nhật row. Cần chọn chiến lược để không ghi đè dữ liệu mới bằng kết quả chuyển đổi cũ:

- Dual-write trước khi bắt đầu backfill để các row mới luôn có cả hai biểu diễn.
- Chỉ backfill row có version hoặc điều kiện trạng thái chưa đổi.
- Dùng optimistic concurrency hoặc khóa phù hợp cho batch.
- Chạy lại một lượt catch-up để xử lý các row thay đổi trong lúc quét.
- Đối chiếu dữ liệu sau khi writer đã ổn định.

Backfill phải phối hợp với code rollout. Nếu tiến trình backfill ghi giá trị cũ sau khi một request mới đã ghi giá trị đúng vào cột mới, dữ liệu có thể bị lùi trạng thái nếu không có điều kiện cập nhật.

Đặc biệt, phiên bản cũ chỉ ghi legacy_status sẽ không tự cập nhật status_code. Trước lượt backfill cuối và lần đối chiếu kết thúc, cần xác nhận mọi writer cũ đã được nâng cấp hoặc dừng. Một thứ tự an toàn thường là: expand schema; triển khai compatibility release tới toàn bộ writer; xác nhận instance, worker và job cũ đã drain; chạy backfill theo batch; chạy catch-up cho các row phát sinh trong giai đoạn chuyển tiếp; rồi mới chốt reconciliation. Nếu không thể loại bỏ writer cũ ngay, có thể cân nhắc trigger hoặc CDC bridge tạm thời để đồng bộ, nhưng phải kiểm thử semantics, giám sát tác động và có kế hoạch gỡ bỏ cơ chế đó trước Contract.

## 7. Kiểm tra và đối chiếu dữ liệu sau chuyển đổi

Không nên đánh dấu migration hoàn tất chỉ vì batch job báo success. Cần xác minh dữ liệu mới phản ánh đúng dữ liệu cũ theo quy tắc nghiệp vụ.

Các phép kiểm tra có thể gồm:

- Số row trong phạm vi cần chuyển đổi.
- Số row còn NULL ở cột mới.
- Số giá trị không ánh xạ được.
- Số row mismatch giữa biểu diễn cũ và mới.
- Tổng hợp theo trạng thái, tenant hoặc ngày.
- Checksum hoặc hash theo partition nếu phù hợp.
- Constraint, unique key và foreign key.
- Query nghiệp vụ đại diện và kết quả API.
- Replication lag và trạng thái replica.

Với phép chuyển đổi có mất thông tin hoặc thay đổi semantics, row count bằng nhau chưa đủ. Cần xác định quy tắc chuyển đổi, ngoại lệ và cách xử lý dữ liệu không thể ánh xạ.

Đối chiếu nên chạy theo batch hoặc partition để tránh query nặng trên production. Lưu kết quả, timestamp, phiên bản mapping và phạm vi đã kiểm tra để làm bằng chứng.

## 8. Chuyển đọc và ngừng ghi cấu trúc cũ

Khi backfill đạt tiêu chí, có thể chuyển read path sang cấu trúc mới. Thực hiện theo từng bước:

1. Chạy shadow read hoặc so sánh kết quả cũ/mới mà chưa dùng kết quả mới để trả cho người dùng.
2. Theo dõi mismatch, latency và lỗi query.
3. Chuyển một phần traffic sang đọc mới.
4. Tăng dần tỷ lệ khi số đo ổn định.
5. Chuyển toàn bộ read path sang cấu trúc mới.
6. Giữ dual-write trong khoảng rollback đã thống nhất.
7. Ngừng ghi cấu trúc cũ sau khi mọi writer và consumer cũ đã được loại bỏ.

Shadow read không nên nhân đôi side effect. Chỉ chạy các thao tác đọc an toàn, có giới hạn tải và không gửi kết quả phụ tới client.

Sau khi ngừng ghi trường cũ, cần xác minh không còn job hoặc phiên bản cũ ghi vào đó. Có thể theo dõi write audit, query telemetry hoặc trigger tạm thời nếu phù hợp, nhưng trigger cũng có chi phí và cần được quản lý như một thành phần migration.

## 9. Contract: loại bỏ cấu trúc cũ

Contract chỉ bắt đầu khi đã có bằng chứng:

- Tất cả application instance và worker dùng phiên bản tương thích.
- Không còn client hoặc consumer phụ thuộc trường cũ.
- Backfill hoàn tất và dữ liệu mới đã được xác minh.
- Read path chính dùng cấu trúc mới ổn định.
- Không còn writer cập nhật cấu trúc cũ.
- Báo cáo, ETL, stored procedure, trigger và công cụ vận hành đã chuyển đổi.
- Khoảng thời gian rollback dựa trên cấu trúc cũ đã kết thúc hoặc có quyết định chấp nhận rủi ro.
- Backup và restore plan phù hợp với schema mới đã được kiểm tra.

Sau đó, có thể xóa cột hoặc bảng cũ trong một migration riêng. Với bảng lớn, DDL drop cũng có thể cần lock hoặc tạo thay đổi metadata ảnh hưởng tới query đang chạy; cần đánh giá theo database.

Không gộp contract vào cùng một release với lần đầu deploy code mới nếu chưa có thời gian quan sát và bằng chứng loại bỏ dependency cũ.

### Vì sao contract khó rollback?

Trước khi xóa cột cũ, code cũ có thể vẫn chạy lại nếu cần rollback ứng dụng. Sau khi drop, code cũ không còn schema mà nó yêu cầu. Nếu dữ liệu cũ không được giữ hoặc tái tạo, rollback có thể cần restore backup hoặc chạy migration ngược có rủi ro.

Vì vậy, contract thường là một quyết định có tính phá hủy và cần phê duyệt riêng. Sau contract, chiến lược thường là roll forward bằng một migration mới hơn, hoặc phục hồi theo quy trình DR nếu dữ liệu bị mất.

## 10. Migration database và data migration là hai việc khác nhau

**Schema migration** thay đổi cấu trúc: thêm cột, bảng, index, constraint, view hoặc loại bỏ thành phần cũ.

**Data migration** chuyển đổi nội dung: backfill, chuẩn hóa, đổi encoding, chuyển trạng thái, tách/gộp bản ghi hoặc di chuyển dữ liệu sang hệ thống khác.

Hai loại này có thể được triển khai ở thời điểm khác nhau. Schema expand thường cần trước; data migration có thể chạy nền; contract chỉ sau khi dữ liệu và code đã chuyển đổi.

Không nên để ứng dụng tự chạy một data migration lớn trong lúc startup. Điều đó có thể khiến nhiều instance cùng chạy migration, làm startup kéo dài, giữ lock hoặc khiến rollout khó kiểm soát. Nên có migration job riêng với owner, lock coordination, checkpoint và telemetry.

## 11. Quản lý migration script

Migration script là một phần của lịch sử schema và cần được version control.

Mỗi migration nên có:

- ID hoặc version duy nhất.
- Mô tả mục tiêu và lý do thay đổi.
- Precondition và postcondition.
- Database/version được hỗ trợ.
- Ước lượng lock, I/O, dung lượng và thời gian.
- Khả năng chạy lại hoặc cách xác định đã áp dụng.
- Cách xử lý khi script dừng giữa chừng.
- Người review và change record.

Migration thường được ghi nhận là đã áp dụng trong schema history table. Không chỉnh sửa migration cũ đã chạy ở production để thay đổi kết quả lịch sử; hãy tạo migration mới để sửa hoặc bổ sung.

Idempotency của migration cần được định nghĩa cẩn thận. Một số công cụ đánh dấu migration chỉ chạy một lần; một số script vận hành có thể cần resume. Không chỉ thêm IF NOT EXISTS rồi cho rằng mọi trạng thái đều hợp lệ: object có thể tồn tại nhưng có định nghĩa sai.

## 12. Kiểm soát lock và tác động production

DDL và backfill có thể cạnh tranh tài nguyên với traffic thật. Trước khi triển khai, cần xem:

- Kích thước bảng và số row cần xử lý.
- Index, foreign key, trigger và constraint liên quan.
- Lock mode và thời gian giữ lock của câu lệnh.
- Transaction duration và nguy cơ deadlock.
- Disk space, temporary storage và transaction log growth.
- CPU, I/O, replication lag và connection pool.
- Query plan của batch và index cần thiết.
- Thời gian chờ lock và hành vi timeout.

Nên dùng batch nhỏ, commit thường xuyên và có throttling cho backfill. Đặt statement timeout hoặc lock timeout phù hợp để migration không chờ vô hạn. Nếu vượt ngưỡng tải hoặc replication lag, job cần giảm tốc hoặc tạm dừng.

Một migration có thể nhanh trên staging nhỏ nhưng kéo dài nhiều giờ trên production. Cần thử với dữ liệu có quy mô và phân bố gần production, hoặc dùng benchmark có căn cứ khi không thể sao chép dữ liệu thật.

## 13. Thay đổi constraint và dữ liệu không hợp lệ

Khi muốn biến một cột nullable thành NOT NULL hoặc thêm unique constraint, không nên giả định dữ liệu hiện tại đã đáp ứng.

Một trình tự an toàn thường là:

1. Thêm cột hoặc constraint theo cách tương thích nếu database hỗ trợ.
2. Triển khai code ghi giá trị hợp lệ cho mọi bản ghi mới.
3. Backfill bản ghi cũ.
4. Truy vấn và xử lý các row vi phạm.
5. Validate constraint hoặc chạy kiểm tra đầy đủ.
6. Chuyển code sang phụ thuộc vào constraint mới.
7. Bỏ logic tương thích nếu không còn cần.

Với unique constraint, cần xác định cách xử lý duplicate trước khi tạo index. Với foreign key, cần tìm orphan row và quy tắc sửa. Với enum hoặc check constraint, cần xác minh các giá trị legacy và dữ liệu nhập từ client cũ.

Không tự động xóa hoặc gộp dữ liệu trùng nếu chưa có quy tắc nghiệp vụ và bằng chứng về bản ghi chuẩn.

## 14. Thay đổi API và event schema cùng với database

Thay đổi database thường kéo theo thay đổi API hoặc message. Cần quản lý compatibility xuyên suốt:

- Thêm field mới theo cách optional hoặc có default mà consumer cũ hiểu được.
- Không đổi nghĩa của field hiện tại mà không có version hoặc kế hoạch chuyển đổi.
- Consumer nên bỏ qua field không biết nếu hợp đồng cho phép.
- Producer không phát enum value mới trước khi consumer liên quan có thể xử lý.
- Giữ khả năng đọc event cũ trong khoảng replay/retention.
- Version schema và ghi lại producer/consumer tương thích.
- Test contract với consumer quan trọng.

Nếu một event được lưu trong broker hoặc event store nhiều tháng, xóa field khỏi producer hôm nay không làm các event lịch sử biến mất. Consumer mới vẫn cần xử lý schema cũ hoặc có bước upcast/mapping.

## 15. Rollback, roll forward và điểm không thể quay lại

Rollback ứng dụng và rollback dữ liệu là hai thao tác khác nhau. Có thể rollback binary trong khi giữ schema mở rộng, nhưng không phải mọi migration đều có thể đảo ngược an toàn.

### Trước khi contract

Thường có nhiều lựa chọn hơn:

- Rollback ứng dụng về phiên bản cũ nếu schema vẫn tương thích.
- Tắt feature flag và quay lại read path cũ.
- Giữ dual-write để dữ liệu cũ còn được cập nhật.
- Dừng backfill và resume sau khi xử lý nguyên nhân.
- Chạy migration sửa lỗi hoặc roll forward.

### Sau khi contract

Nếu cấu trúc cũ đã bị xóa:

- Không deploy code cũ yêu cầu cột đã drop.
- Có thể cần tạo lại cấu trúc và backfill ngược nếu dữ liệu mới còn đủ.
- Có thể cần restore vào môi trường riêng rồi trích xuất dữ liệu.
- Thường an toàn hơn khi sửa bằng migration forward mới nếu schema mới vẫn giữ dữ liệu cần thiết.

Trước contract, phải xác định điểm rollback cuối cùng và người phê duyệt. Backup trước migration giúp có phương án phục hồi, nhưng restore toàn bộ database có thể làm mất các giao dịch mới phát sinh sau backup. Cần đánh giá RPO, RTO và kế hoạch đối soát trước khi chọn restore.

## 16. Ví dụ: chuyển đổi trạng thái đơn hàng

Giả sử bảng orders đang lưu trạng thái dạng chuỗi trong legacy_status với các giá trị NEW, PAID và VOID. Nhóm muốn dùng status_code với các giá trị PENDING, CONFIRMED và CANCELLED để chuẩn hóa hợp đồng giữa nhiều dịch vụ.

**Expand**

- Thêm cột status_code cho phép NULL.
- Thêm index nếu query mới cần và đã đánh giá tác động.
- Deploy code đọc được cả hai cột.
- Code mới ghi legacy_status và status_code trong cùng transaction.

**Migrate**

- Chạy backfill theo batch dựa trên order ID.
- Ánh xạ NEW → PENDING, PAID → CONFIRMED, VOID → CANCELLED.
- Giá trị không nhận diện được đưa vào danh sách review, không tự chuyển sang trạng thái thành công.
- So sánh số row, giá trị và tổng hợp theo ngày/tenant.
- Chạy shadow read để so sánh kết quả cũ và mới.
- Chuyển dần read path sang status_code.
- Xác nhận không còn worker hoặc consumer chỉ đọc legacy_status.
- Ngừng ghi legacy_status sau khoảng rollback đã thống nhất.

**Contract**

- Xác nhận không còn query, report hoặc script sử dụng legacy_status.
- Xác nhận backfill và reconciliation không còn mismatch chưa giải quyết.
- Đánh giá backup/restore với schema mới.
- Phê duyệt migration drop legacy_status.
- Theo dõi lỗi query, latency và trạng thái đơn sau khi contract.

Nếu một client cũ vẫn gửi giá trị trạng thái legacy, API layer cần tiếp tục mapping trong thời gian hỗ trợ hoặc từ chối theo hợp đồng đã thông báo. Không nên để client ghi trực tiếp giá trị không hợp lệ vào cột mới.

## 17. Ví dụ: chuyển đổi bảng lớn với backfill chạy nền

Một bảng events có hàng trăm triệu row cần thêm cột normalized_type. Việc cập nhật toàn bộ bảng trong một transaction có thể tạo transaction log lớn, giữ lock lâu và làm replica chậm.

Nhóm có thể:

1. Thêm normalized_type nullable.
2. Deploy writer mới để mọi event mới có giá trị normalized_type.
3. Chạy backfill theo dải ID, ví dụ mỗi batch vài nghìn row, điều chỉnh theo tải.
4. Lưu checkpoint sau mỗi batch đã commit.
5. Theo dõi CPU, I/O, lock wait, replication lag và query latency.
6. Pause khi traffic vượt ngưỡng hoặc replica lag tăng.
7. Chạy catch-up cho row thay đổi trong lúc backfill.
8. Đối chiếu giá trị theo partition và xử lý row không ánh xạ.
9. Chuyển reader sang normalized_type.
10. Chờ hết thời gian tương thích trước khi contract field cũ nếu có.

Kích thước batch không nên chọn theo một con số cố định cho mọi database. Cần thử nghiệm để tìm điểm cân bằng giữa throughput, transaction duration và tác động lên workload production.

## 18. Observability và tiêu chí dừng migration

Migration cần dashboard và alert riêng. Một job có thể vẫn chạy nhưng đang làm suy giảm dịch vụ.

Theo dõi:

- Migration version và trạng thái từng bước.
- Backfill rows processed, remaining, throughput và error count.
- Checkpoint gần nhất và thời gian batch cuối.
- Row mismatch, NULL còn lại và giá trị không ánh xạ.
- Lock wait, deadlock và transaction duration.
- CPU, memory, disk I/O và transaction log growth.
- Database connection pool và query latency.
- Replication lag và replica health.
- Outbox/event backlog nếu migration phát sinh event.
- SLI của API và luồng nghiệp vụ bị ảnh hưởng.

Mỗi migration nên có tiêu chí dừng trước khi chạy:

- Tỷ lệ lỗi hoặc latency vượt ngưỡng.
- Replication lag vượt giới hạn.
- Lock wait kéo dài hoặc deadlock tăng.
- Dung lượng đĩa hoặc transaction log tiến gần giới hạn.
- Mismatch tăng thay vì giảm.
- Có consumer không tương thích hoặc phát sinh lỗi nghiệp vụ.

Khi tiêu chí dừng bị kích hoạt, cần pause tiến trình theo cách an toàn, giữ checkpoint và điều tra. Không kill một migration tùy tiện nếu chưa hiểu transaction và trạng thái commit của nó.

## 19. Runbook cho data migration

Runbook nên giúp người trực biết migration đang ở giai đoạn nào và có thể thực hiện thao tác gì an toàn.

Nội dung nên gồm:

- Change record, owner và người phê duyệt.
- Schema version trước/sau và compatibility matrix.
- Precheck, backup/recovery point và điều kiện bắt đầu.
- Lệnh hoặc job triển khai, cách theo dõi và checkpoint.
- Ngưỡng pause/abort và cách dừng an toàn.
- Cách resume hoặc chạy lại batch idempotent.
- Truy vấn đối chiếu và tiêu chí dữ liệu hợp lệ.
- Cách chuyển read/write path hoặc feature flag.
- Consumer cần xác nhận đã nâng cấp.
- Điều kiện contract và người phê duyệt drop.
- Rollback/roll-forward plan và điểm không thể quay lại.
- Dashboard, alert và kênh escalation.

Không đặt secret hoặc dữ liệu production nhạy cảm trong runbook. Các lệnh thay đổi dữ liệu phải được review, có phạm vi rõ và tránh thao tác thủ công không thể audit.

## 20. Đưa Expand-Migrate-Contract vào Operational Readiness Review

ORR cần xác nhận thay đổi dữ liệu có kế hoạch theo từng giai đoạn, phiên bản cũ và mới có thể cùng tồn tại theo ma trận đã kiểm tra, và việc loại bỏ cấu trúc cũ chỉ diễn ra khi đủ bằng chứng.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Scope and ownership | Bảng, cột, consumer và owner nào bị ảnh hưởng? | Schema inventory, dependency map và change record |
| Compatibility | Phiên bản cũ/mới tương thích với schema nào? | Compatibility matrix, contract test và rollout plan |
| Expand | DDL có an toàn với kích thước bảng và database version không? | Migration plan, query/lock assessment và test result |
| Backfill | Job có batch, checkpoint, throttle và khả năng resume không? | Job config, run log và checkpoint evidence |
| Data correctness | Mapping và invariant được kiểm tra thế nào? | Reconciliation report, mismatch list và constraint |
| Read/write switch | Khi nào chuyển đọc, ngừng dual-write và loại bỏ reader cũ? | Feature flag plan, traffic metrics và consumer sign-off |
| Contract | Có bằng chứng không còn dependency vào cấu trúc cũ không? | Query audit, version inventory, job/report owner confirmation |
| Recovery | Backup, rollback và điểm không thể quay lại đã rõ chưa? | Recovery point, rollback/roll-forward plan và approval |
| Operations | Ai theo dõi migration và khi nào phải pause? | Dashboard, alert, runbook và on-call owner |
| API/events | Consumer cũ có xử lý schema mới và event lịch sử không? | Schema compatibility test và consumer matrix |

Trước buổi review, Technical Owner nên chuẩn bị migration sequence, compatibility matrix, kết quả test trên dữ liệu đại diện, kế hoạch backfill, tiêu chí dừng và điều kiện contract. Với thay đổi phá hủy, cần nêu rõ ai phê duyệt và bằng chứng nào chứng minh không còn consumer phụ thuộc.

Nếu chưa xác định hết consumer hoặc chưa có cách xác minh dữ liệu sau backfill, không nên xem contract là bước tự động theo lịch. ORR cần ghi rủi ro, owner và điều kiện cần đạt trước khi tiếp tục.

## 21. Những sai lầm thường gặp

- **Đổi tên hoặc xóa cột cùng lúc với deploy code mới:** instance cũ có thể lỗi trong rolling deployment.
- **Thêm NOT NULL ngay trên bảng có dữ liệu:** migration có thể thất bại hoặc gây lock.
- **Chạy UPDATE toàn bảng trong một transaction:** tạo lock, log growth và replication lag.
- **Backfill không có checkpoint:** job lỗi phải làm lại từ đầu hoặc không biết dữ liệu nào đã xử lý.
- **Dual-write ngoài transaction:** hai biểu diễn có thể lệch khi một lần ghi thất bại.
- **Backfill ghi đè dữ liệu mới:** row đã được cập nhật trong lúc job chạy có thể bị lùi trạng thái.
- **Chỉ kiểm tra row count:** số lượng bằng nhau không chứng minh mapping đúng.
- **Chuyển read trước khi dữ liệu mới sẵn sàng:** API có thể trả thiếu hoặc sai dữ liệu.
- **Contract quá sớm:** worker, report hoặc consumer cũ vẫn truy cập cấu trúc đã xóa.
- **Tin rằng rollback ứng dụng luôn đủ:** schema đã bị contract có thể không còn hỗ trợ binary cũ.
- **Không kiểm tra event lịch sử:** consumer mới có thể không đọc được message cũ trong retention.
- **Không có tiêu chí pause:** migration tiếp tục chạy dù SLI production đã suy giảm.

## 22. Checklist trước khi thay đổi dữ liệu production

1. Đã xác định schema, dữ liệu, API, event, report, worker và consumer bị ảnh hưởng.
2. Có owner cho migration, backfill, ứng dụng và từng dependency quan trọng.
3. Có compatibility matrix cho code cũ/mới với schema cũ/mới.
4. Giai đoạn Expand chỉ thêm cấu trúc tương thích, chưa xóa thành phần cũ.
5. DDL được đánh giá theo database version, kích thước bảng, lock và tài nguyên.
6. Code tương thích được deploy trước khi chuyển dữ liệu hoặc đọc cấu trúc mới.
7. Dual-write có transaction hoặc cơ chế phân tán phù hợp và có test mismatch.
8. Backfill có batch, checkpoint, throttle, idempotency và resume.
9. Writer mới và backfill không ghi đè dữ liệu của nhau.
10. Mapping có quy tắc cho giá trị không hợp lệ và ngoại lệ nghiệp vụ.
11. Có reconciliation về row count, NULL, mismatch, constraint và invariant.
12. Read switch có shadow/canary, metric và khả năng quay lại trong cửa sổ cho phép.
13. Đã xác nhận mọi writer, reader, worker, report và consumer cũ được chuyển đổi.
14. Contract có phê duyệt riêng, backup/recovery evidence và điểm rollback cuối cùng.
15. Có dashboard, tiêu chí pause, runbook và owner trực trong toàn bộ thay đổi.
16. API và event schema duy trì tương thích với consumer và dữ liệu lịch sử theo chính sách.
17. Kết quả migration và quyết định ORR được lưu để phục vụ kiểm toán và vận hành.

Expand-Migrate-Contract giúp tách việc thay đổi schema khỏi thời điểm chuyển toàn bộ ứng dụng. Expand tạo cấu trúc tương thích, Migrate chuyển code và dữ liệu có kiểm soát, còn Contract chỉ loại bỏ phần cũ sau khi đã chứng minh không còn phụ thuộc. Khi từng giai đoạn có owner, tiêu chí kiểm tra và phương án phục hồi, nhóm có thể thay đổi dữ liệu production mà vẫn giữ dịch vụ hoạt động trong suốt quá trình triển khai.
