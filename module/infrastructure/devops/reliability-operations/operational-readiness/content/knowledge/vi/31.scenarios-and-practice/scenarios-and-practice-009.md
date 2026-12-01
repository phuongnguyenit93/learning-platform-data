# Diễn tập quay lui phiên bản có thay đổi dữ liệu

Một release có thể được triển khai thành công về mặt kỹ thuật nhưng gây lỗi khi xử lý dữ liệu thực tế. Ví dụ, phiên bản mới đổi cấu trúc bảng, chuyển kiểu trạng thái đơn hàng, backfill hàng triệu bản ghi hoặc thay đổi cách ghi message vào queue. Khi phát hiện lỗi, việc đưa binary về phiên bản cũ chưa chắc khôi phục được khả năng vận hành: code cũ có thể không đọc được schema mới, dữ liệu đã chuyển đổi có thể không còn biểu diễn được theo mô hình cũ, và các transaction phát sinh sau thời điểm migration có thể bị mất nếu phục hồi database từ snapshot.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, diễn tập quay lui phiên bản có thay đổi dữ liệu phải kiểm tra cả ứng dụng, schema, dữ liệu, traffic, queue, dependency và trách nhiệm ra quyết định. Nhóm cần chứng minh trước rằng có thể dừng rollout, xác định trạng thái dữ liệu, chọn đúng phương án rollback hoặc roll-forward, bảo toàn transaction hợp lệ và phục hồi dịch vụ trong mục tiêu đã duyệt. Một bài diễn tập tốt xác định rõ điểm không thể quay lại, điều kiện dừng, phương án thay thế và bằng chứng cần lưu.

## Vì sao rollback ứng dụng có thể làm hỏng dữ liệu?

Rollback code thường là đưa artifact hoặc configuration về phiên bản trước. Rollback dữ liệu phức tạp hơn vì migration có thể đã thay đổi cấu trúc, giá trị, quan hệ hoặc ý nghĩa của dữ liệu.

Ví dụ, phiên bản 1 lưu trạng thái đơn hàng bằng mã số. Phiên bản 2 chuyển sang chuỗi trạng thái mới, bổ sung trạng thái không có trong mô hình cũ và bắt đầu ghi các giá trị đó. Nếu chỉ triển khai lại phiên bản 1:

- Code cũ có thể lỗi khi gặp giá trị mới.
- Query hoặc index cũ có thể không còn phù hợp.
- Constraint mới có thể từ chối thao tác của code cũ.
- Dữ liệu đã backfill có thể không thể chuyển ngược chính xác.
- Transaction đang chạy có thể ghi đồng thời vào hai cấu trúc.
- Consumer cũ có thể đọc message theo schema không còn tương thích.
- Một thao tác đã gửi đến hệ thống bên ngoài không thể được hoàn tác bằng cách đổi database.

Do đó, không được giả định “đưa image cũ lên là rollback xong”. Phải xác định phiên bản ứng dụng cũ tương thích với schema và dữ liệu ở trạng thái nào.

### Phân biệt các loại rollback và recovery

| Phương án | Mục đích | Khi phù hợp | Giới hạn chính |
|---|---|---|---|
| Application rollback | Đưa code/config về phiên bản trước | Schema và dữ liệu vẫn tương thích với code cũ | Không tự hoàn tác data migration |
| Feature disable | Tắt hành vi mới qua feature flag hoặc routing | Lỗi nằm ở feature có thể cô lập | Code và schema có thể vẫn đã thay đổi |
| Reverse migration | Chuyển schema/data về mô hình trước | Có mapping ngược đầy đủ và đã kiểm thử | Có thể mất thông tin nếu biến đổi không đảo ngược |
| Roll-forward | Sửa lỗi bằng release/migration mới | Dữ liệu đã có giá trị mới hoặc migration khó đảo ngược | Cần kiểm soát thời gian và tương thích |
| Point-in-time recovery (PITR) | Khôi phục database đến một thời điểm | Cần quay lại trạng thái trước lỗi và chấp nhận tác động dữ liệu | Giao dịch sau mốc có thể bị mất nếu không replay/reconcile |
| Restore sang môi trường mới | Tạo bản phục hồi riêng để kiểm tra/đối chiếu | Cần bảo toàn database hiện tại để điều tra hoặc trích xuất dữ liệu | Cần kế hoạch cutover và reconciliation |
| Compensation | Tạo giao dịch bù cho side effect đã xảy ra | Giao dịch ngoài hệ thống không thể xóa/rollback trực tiếp | Không phải mọi side effect đều có phép bù tương đương |

Các phương án có thể kết hợp. Ví dụ tắt feature flag, rollback application, sau đó roll-forward một migration sửa dữ liệu. Quyết định phải dựa trên trạng thái thực tế và yêu cầu bảo toàn dữ liệu.

## Lập bản đồ tương thích giữa phiên bản ứng dụng và dữ liệu

Trước khi diễn tập, lập bảng cho biết từng phiên bản code có thể hoạt động với từng phiên bản schema/data contract nào.

| Ứng dụng | Schema cũ | Schema mở rộng | Schema mới đã contract |
|---|---|---|---|
| v1 | Được hỗ trợ | Chỉ khi migration giữ backward compatibility | Không được giả định tương thích |
| v2 | Chỉ khi hỗ trợ đọc schema cũ | Được hỗ trợ trong giai đoạn chuyển tiếp | Được hỗ trợ nếu contract đã hoàn tất |
| v3 | Tùy thiết kế | Được hỗ trợ theo contract | Được hỗ trợ |

Không ghi “compatible” nếu chưa xác định cụ thể read path, write path, constraint, default, enum/value range và message schema. Kiểm tra cả background worker, scheduled job, analytics consumer, admin tool và service khác truy cập chung database.

### Expand-contract migration

Một cách giảm rủi ro phổ biến là tách migration thành các giai đoạn tương thích:

1. **Expand:** thêm cấu trúc mới theo cách code cũ vẫn hoạt động, ví dụ thêm cột nullable hoặc bảng mới.
2. **Deploy compatible code:** code mới có thể đọc/ghi cấu trúc cũ và mới trong thời gian chuyển tiếp.
3. **Backfill:** chuyển dữ liệu theo batch có checkpoint, rate limit và khả năng resume.
4. **Verify:** so sánh số lượng, giá trị, checksum hoặc invariant nghiệp vụ giữa hai cấu trúc.
5. **Switch reads/writes:** chuyển traffic sang cấu trúc mới sau khi coverage đạt tiêu chí.
6. **Observe:** theo dõi lỗi, drift và consumer còn dùng cấu trúc cũ.
7. **Contract:** chỉ loại bỏ cột/API cũ sau khi đã hết rollback window và xác nhận không còn consumer cần nó.

Giai đoạn expand giúp giữ khả năng chạy code cũ trong một khoảng thời gian. Giai đoạn contract thường là điểm làm giảm hoặc mất khả năng rollback trực tiếp. Không gộp expand và contract vào một migration không thể dừng giữa chừng nếu service cần rollback an toàn.

### Backward-compatible và forward-compatible

- **Backward-compatible change:** phiên bản mới có thể làm việc với dữ liệu/schema cũ.
- **Forward-compatible change:** phiên bản cũ có thể tiếp tục làm việc với dữ liệu/schema mới trong phạm vi đã định.

Rollback ứng dụng thường cần forward compatibility của schema mới với code cũ. Nếu code cũ không hiểu giá trị hoặc field mới, phải giữ compatibility bằng adapter, view, dual-write hoặc feature flag; nếu không, rollback app có thể không an toàn.

## Phân loại thay đổi dữ liệu theo khả năng đảo ngược

Không phải migration nào cũng có cùng mức rủi ro. Phân loại trước khi thiết kế phương án quay lui.

| Loại thay đổi | Ví dụ | Khả năng đảo ngược | Điều cần kiểm chứng |
|---|---|---|---|
| Additive | Thêm nullable column, table hoặc index | Thường cao | Code cũ bỏ qua field mới và migration không khóa bảng quá lâu |
| Derived/backfill | Tạo giá trị mới từ dữ liệu cũ | Tùy mapping | Có thể tái tạo từ nguồn gốc và kiểm tra completeness |
| Rename | Đổi tên column hoặc topic | Thấp nếu đổi trực tiếp | Dùng compatibility layer hoặc expand-contract |
| Type conversion | Integer sang enum/string, timezone conversion | Có thể mất thông tin | Mapping đầy đủ, giá trị không hợp lệ và precision |
| Destructive | Drop column/table, xóa field cũ | Thấp | Backup, retention và rollback window đã kết thúc |
| Semantic change | Thay cách tính số dư, trạng thái hoặc ownership | Có thể rất thấp | Business invariant, audit trail và reconciliation |
| External side effect | Gửi payment, email, webhook hoặc shipment | Không thể đảo trực tiếp | Idempotency, compensation và đối soát |

Với migration không đảo ngược, ưu tiên giữ dữ liệu gốc hoặc tạo bản ghi lịch sử để có thể tính lại. Nếu dữ liệu gốc bị xóa và không có bản sao phù hợp, không thể khôi phục bằng cách chỉ triển khai code cũ.

### Định nghĩa điểm không thể quay lại

Record release cần chỉ rõ:

- Migration nào có thể chạy ngược.
- Migration nào chỉ có thể roll-forward.
- Khi nào code cũ không còn tương thích.
- Khi nào cấu trúc cũ bị drop.
- Khi nào dữ liệu mới không thể biểu diễn trong mô hình cũ.
- Khi nào side effect bên ngoài đã xảy ra.
- Ai có quyền chấp thuận vượt qua rollback boundary.

Rollback boundary có thể là một sự kiện thay vì một thời điểm: ví dụ khi consumer cũ đã bị loại bỏ và cột cũ được drop. Sau boundary, quy trình ứng phó phải chuyển sang roll-forward hoặc recovery có reconciliation.

## Chuẩn bị dữ liệu và môi trường cho buổi diễn tập

Diễn tập cần đủ giống production để kiểm tra migration và rollback, nhưng phải kiểm soát dữ liệu và blast radius. Không dùng dữ liệu khách hàng thật trong môi trường thử nếu chưa có cơ sở, quyền và biện pháp bảo vệ phù hợp.

### Chuẩn bị dataset

Dataset nên đại diện cho:

- Số lượng bản ghi và kích thước gần với production.
- Phân bố giá trị thường gặp và giá trị hiếm.
- Bản ghi null, legacy, malformed hoặc không nhất quán.
- Quan hệ foreign key và dữ liệu liên quan.
- Bản ghi mới phát sinh trong lúc migration.
- Giao dịch đồng thời và retry.
- Các trường có ý nghĩa tài chính, trạng thái hoặc audit.
- Dữ liệu cần retention hoặc legal hold nếu liên quan.

Ẩn danh hoặc tổng hợp dữ liệu theo policy. Giữ phân bố và đặc tính cần thiết cho kiểm thử mà không sao chép thông tin nhạy cảm không cần thiết.

### Chuẩn bị môi trường

- Topology database, replica, queue và application gần với production.
- Phiên bản engine, extension, collation, timezone và configuration tương ứng.
- Capacity đủ để mô phỏng backfill và restore.
- Monitoring cho lock, replication lag, query latency, disk và connection.
- Pipeline/release artifact đúng digest.
- Feature flag và routing có thể điều khiển.
- Backup/restore hoặc PITR được kiểm chứng.
- Kênh incident/bridge, operator và approver được chỉ định.

Nếu môi trường không thể tái tạo một thuộc tính production, ghi giới hạn và cách bổ sung evidence. Không coi kết quả staging là bằng chứng tuyệt đối nếu dataset, topology hoặc traffic khác đáng kể.

### Chụp baseline và xác minh recovery point

Trước migration, lưu:

- Schema version và migration history.
- Row count, key range và các invariant quan trọng.
- Checksum/aggregate theo partition nếu phù hợp.
- SLI, query latency, replication lag và queue backlog.
- Backup ID, recovery point và thời gian hoàn tất.
- Restore test gần nhất và integrity result.
- Artifact digest và configuration revision.

Backup job thành công chưa chứng minh restore được. Trước khi dùng snapshot làm phương án rollback, xác minh có thể restore vào môi trường riêng, dữ liệu đọc được và ứng dụng có thể kiểm tra integrity.

## Kịch bản thực hành: đổi mô hình trạng thái đơn hàng

Giả sử orders-api phiên bản v1 lưu trạng thái bằng cột status_code dạng số. Phiên bản v2 chuyển sang order_state dạng chuỗi, thêm trạng thái AWAITING_PAYMENT và PAYMENT_REVIEW, đồng thời thay đổi một số quy tắc chuyển trạng thái. Migration backfill dữ liệu cũ sang cột mới.

Mục tiêu diễn tập là chứng minh có thể dừng v2 và phục hồi hoạt động nếu sau cutover phát hiện lỗi trong quy tắc trạng thái, đồng thời không làm mất đơn hàng hoặc giao dịch phát sinh trong thời gian thử.

### Trạng thái ban đầu

| Thành phần | v1 |
|---|---|
| Application | orders-api v1 |
| Schema | orders.status_code |
| State values | 0, 1, 2, 3 |
| Write path | Ghi status_code |
| Read path | Đọc status_code |
| Consumer | Worker và reporting đọc status_code |

### Thiết kế migration tương thích

| Giai đoạn | Schema | Application | Mục tiêu |
|---|---|---|---|
| T0 | Chỉ có status_code | v1 | Baseline |
| T1 - Expand | Thêm order_state nullable | v1 | Code cũ tiếp tục hoạt động |
| T2 | Có cả hai cột | v2 compatible | Ghi đồng bộ theo quy tắc đã định |
| T3 - Backfill | Điền order_state cho bản ghi cũ | v2 | Chuyển dữ liệu theo batch |
| T4 - Verify | Hai cột có mapping hợp lệ | v2 | Kiểm tra coverage và invariant |
| T5 - Read switch | v2 đọc order_state, tiếp tục giữ khả năng tương thích cần thiết | v2 | Quan sát hành vi mới |
| T6 - Contract | Loại bỏ status_code sau rollback window | v2/v3 | Chỉ thực hiện sau khi không còn consumer cũ |

Nếu v2 ghi giá trị AWAITING_PAYMENT hoặc PAYMENT_REVIEW mà v1 không thể biểu diễn, rollback app về v1 sẽ không an toàn nếu không có mapping hoặc compatibility layer. Trong diễn tập, phải tạo ít nhất một bản ghi mang giá trị mới để kiểm tra đúng tình huống này.

### Các giả thuyết cần kiểm chứng

1. Migration expand không làm gián đoạn v1.
2. Backfill có thể resume sau khi job bị dừng và không tạo dữ liệu sai.
3. Hai cột duy trì invariant trong giai đoạn dual-write.
4. Nếu v2 lỗi trước contract, có thể rollback app về v1 hoặc tắt feature theo runbook.
5. Nếu đã ghi giá trị mới không biểu diễn được ở v1, hệ thống có thể giữ dữ liệu và roll-forward/compensate an toàn.
6. Queue và background worker không xử lý trùng hoặc bỏ sót đơn hàng.
7. Operations nhận được alert và có thể thực hiện quyết định rollback theo authority.

## Thiết kế kế hoạch rollback trước khi diễn tập

Một rollback plan cần nêu rõ điều kiện, thứ tự thao tác, dữ liệu bị ảnh hưởng, người có quyền quyết định và cách xác minh sau khi quay lui.

### Điều kiện kích hoạt

Ví dụ:

- Tỷ lệ lỗi API vượt ngưỡng đã duyệt trong observation window.
- Business transaction thất bại hoặc trạng thái đơn hàng sai.
- Tỷ lệ bản ghi không mapping được vượt ngưỡng.
- Hai cấu trúc dữ liệu lệch invariant.
- Replication lag hoặc lock duration vượt giới hạn.
- Queue backlog tăng liên tục hoặc consumer lỗi.
- Duplicate/lost transaction xuất hiện.
- Security/data integrity issue.
- Canary không đáp ứng SLO sau thời gian quan sát.

Ngưỡng phải dựa trên SLO, baseline và business tolerance của service. Không sao chép số minh họa thành policy chung.

### Thứ tự quyết định

1. Dừng mở rộng rollout và đóng feature flag nếu an toàn.
2. Giữ hoặc chuyển traffic về phiên bản ổn định theo routing plan.
3. Tạm dừng worker/consumer có nguy cơ ghi dữ liệu theo schema mới nếu cần.
4. Xác định migration đã chạy đến checkpoint nào và dữ liệu nào đã thay đổi.
5. Chọn application rollback, reverse migration, roll-forward, restore/PITR hoặc compensation.
6. Phê duyệt quyết định theo incident/change authority.
7. Thực hiện thao tác theo thứ tự có kiểm soát.
8. Xác minh data integrity và business flow.
9. Mở lại traffic/worker theo từng bước.
10. Theo dõi sau rollback và ghi evidence.

Không dừng database writer hoặc queue consumer một cách tùy tiện. Trước khi pause, xác định message đang in-flight, transaction đang mở và cơ chế resume/replay.

### Chọn phương án theo trạng thái migration

| Trạng thái | Phương án thường được cân nhắc | Điều kiện |
|---|---|---|
| Chưa chạy migration | Rollback application | Schema cũ còn nguyên |
| Đã expand, chưa backfill | Rollback app hoặc giữ schema mở rộng | Code cũ tương thích schema mở rộng |
| Backfill một phần | Pause/resume hoặc reverse phần đã chuyển | Checkpoint và mapping đáng tin cậy |
| Backfill xong, chưa có write theo format mới | Rollback app nếu schema tương thích | Verify mapping và consumer compatibility |
| Đã có write giá trị mới | Compatibility mapping hoặc roll-forward | Không làm mất trạng thái mới |
| Đã contract/drop cấu trúc cũ | Roll-forward hoặc restore/rebuild có reconciliation | Không giả định reverse migration khả thi |
| Có external side effect | Compensation và reconciliation | Có idempotency và audit reference |

Bảng này là hướng dẫn ra quyết định, không thay thế phân tích từng migration. Cùng một trạng thái “backfill xong” có thể có rủi ro khác nhau tùy dữ liệu đã được ghi mới hay chưa.

## Diễn tập các phương án quay lui

Không chỉ diễn tập happy path. Tạo fault tại các checkpoint khác nhau để xác minh runbook phản ánh đúng trạng thái dữ liệu.

### Bài tập A: lỗi ngay sau expand

1. Tạo cột mới nhưng chưa backfill.
2. Triển khai v2 compatible.
3. Tạo lỗi ở smoke test.
4. Dừng rollout và rollback application.
5. Xác minh v1 đọc/ghi bình thường với schema mở rộng.
6. Xác minh migration chưa tạo side effect ngoài dự kiến.

Kết quả mong đợi: v1 hoạt động, cột mới có thể giữ lại an toàn và không cần reverse migration.

### Bài tập B: lỗi giữa backfill

1. Chạy backfill theo batch có checkpoint.
2. Dừng worker giữa hai batch hoặc mô phỏng process crash.
3. Xác minh checkpoint và số lượng bản ghi đã xử lý.
4. Chạy lại job theo cơ chế idempotent.
5. So sánh row count, null count, mapping và business invariant.
6. Kiểm tra query latency, lock và replication lag.

Kết quả mong đợi: job có thể resume mà không bỏ sót hoặc chuyển đổi trùng; nếu cần dừng hẳn, dữ liệu ở trạng thái có thể hiểu và quản lý.

### Bài tập C: lỗi sau khi v2 đã ghi trạng thái mới

1. Mở feature cho một cohort thử.
2. Tạo các đơn hàng có trạng thái AWAITING_PAYMENT và PAYMENT_REVIEW.
3. Inject lỗi khiến v2 xử lý sai một business transition.
4. Dừng rollout và đánh giá khả năng chạy v1.
5. Kiểm tra mapping từ state mới về state cũ có bảo toàn ý nghĩa không.
6. Nếu không thể mapping chính xác, không ép dữ liệu về mã cũ; dùng compatibility/roll-forward hoặc compensation.
7. Xác minh transaction và audit trail.

Kết quả mong đợi: nhóm nhận biết rollback app không đồng nghĩa rollback data và chọn được phương án không làm mất trạng thái nghiệp vụ.

### Bài tập D: restore/PITR

1. Tạo backup/recovery point trước thay đổi.
2. Thực hiện migration và tạo giao dịch thử sau recovery point.
3. Restore vào instance riêng đến mốc đã chọn.
4. So sánh dữ liệu trước/sau, xác định transaction sẽ mất nếu cutover trực tiếp.
5. Thực hiện reconciliation hoặc replay có kiểm soát trong môi trường diễn tập.
6. Đo thời gian phục hồi và xác minh integrity.

Kết quả mong đợi: nhóm hiểu rõ RPO thực tế, thời gian restore và chi phí reconciliation. Không thay database production bằng instance đã restore chỉ để hoàn thành bài tập.

## Data integrity và reconciliation sau rollback

Rollback chỉ thành công khi dữ liệu và nghiệp vụ ở trạng thái được chấp nhận. Kiểm tra service health mà bỏ qua data integrity có thể làm lỗi nghiêm trọng tồn tại âm thầm.

### Các invariant cần xác minh

- Số lượng đơn hàng và bản ghi liên quan.
- Không mất hoặc nhân đôi primary key/business key.
- Foreign key và quan hệ aggregate hợp lệ.
- Trạng thái đơn hàng nằm trong tập giá trị được phép.
- Tổng tiền, thuế, số dư và ledger cân bằng.
- Thứ tự event và version không bị lùi sai.
- Không có message bị mất hoặc xử lý nhiều lần ngoài semantics cho phép.
- Outbox/inbox và idempotency key còn nhất quán.
- Audit trail có thể giải thích các thay đổi.
- Read model/search index/cache có thể rebuild hoặc đồng bộ.

Chọn kiểm tra theo domain. Với dữ liệu tài chính, cần đối soát tổng và transaction ledger; với hệ thống nội dung, có thể cần kiểm tra quan hệ và revision; với event-driven system, cần kiểm tra offset, sequence và deduplication.

### Reconciliation

Reconciliation là đối chiếu nguồn dữ liệu và hệ quả nghiệp vụ để tìm sai lệch. Có thể gồm:

- So sánh count và aggregate theo partition/time window.
- So sánh key set giữa bảng cũ và bảng mới.
- Kiểm tra mapping trạng thái.
- Đối chiếu event store với read model.
- Đối chiếu transaction nội bộ với payment/shipping provider.
- Xác định record cần replay, repair hoặc manual review.

Không tự động ghi đè bản ghi lệch nếu chưa biết nguồn nào có thẩm quyền. Tạo exception/report, phân loại và xử lý theo owner.

### Xử lý message và side effect

Nếu consumer đã xử lý message trong thời gian migration:

- Xác định message đã ACK, đang in-flight hay nằm trong retry/DLQ.
- Dùng idempotency key hoặc deduplication để tránh xử lý trùng.
- Replay theo offset/partition hoặc event ID có kiểm soát.
- Kiểm tra side effect đã gửi ra bên ngoài.
- Dùng compensation nếu nghiệp vụ cho phép.
- Ghi correlation ID và audit trail.

Không replay toàn bộ queue khi chưa biết consumer có idempotent hay không. Một lần replay có thể gửi payment, email hoặc shipment trùng.

## Backup, PITR và giới hạn của restore

Restore là một phương án recovery quan trọng nhưng có thể gây mất dữ liệu mới hơn recovery point. Trước khi chọn PITR, phải hiểu:

- Recovery point và thời điểm bắt đầu lỗi.
- RPO được phê duyệt.
- Transaction hợp lệ phát sinh sau recovery point.
- Database có được service khác dùng chung không.
- Replication và downstream consumer sẽ được đồng bộ thế nào.
- Có thể restore sang instance riêng và trích xuất dữ liệu cần giữ không.
- Cutover có thể thực hiện trong RTO không.
- Encryption key, credential và access cần thiết có sẵn không.

### Restore sang môi trường riêng trước

Một quy trình an toàn hơn trong nhiều tình huống là:

1. Giữ nguyên database hiện tại để điều tra và bảo toàn dữ liệu.
2. Restore backup/PITR vào instance cô lập.
3. Chạy integrity check và application validation.
4. Xác định transaction phát sinh sau recovery point.
5. Reconcile hoặc replay dữ liệu hợp lệ theo kế hoạch.
6. Review impact và cutover plan.
7. Chỉ cutover khi authority phê duyệt và có stop condition.

Không restore đè lên database production khi chưa đánh giá write traffic, shared dependency và dữ liệu phát sinh sau recovery point.

## Điều kiện dừng và bảo vệ blast radius

Diễn tập phải có guardrails rõ ràng:

- Chỉ dùng environment, dataset và target đã phê duyệt.
- Không tác động customer production data nếu chưa có approval cụ thể.
- Giới hạn cohort, traffic, batch size và thời lượng.
- Không chạy đồng thời migration hoặc change khác trên cùng failure domain.
- Có operator, observer, incident contact và abort authority.
- Có backup/recovery point đã xác minh nếu bài tập yêu cầu.
- Có kill switch cho rollout, worker và fault injection.
- Theo dõi SLI, lock, replication lag, queue, disk và data invariant.
- Dừng khi có data loss/duplicate, mapping sai hoặc metric vượt guardrail.
- Dừng nếu mất telemetry hoặc không thể xác định migration state.

Nếu diễn tập tạo ra incident thật, abort bài tập, chuyển sang incident process và ưu tiên bảo vệ dữ liệu/người dùng. Không tiếp tục thử để thu đủ dữ liệu.

## Quy trình diễn tập end-to-end

~~~mermaid
flowchart TD
    A[Chọn migration và rollback boundary] --> B[Định nghĩa hypothesis và success criteria]
    B --> C[Chuẩn bị dataset, backup và baseline]
    C --> D[Review scope, owner, approval và guardrails]
    D --> E[Expand schema]
    E --> F[Deploy compatible application]
    F --> G[Backfill theo batch và checkpoint]
    G --> H[Verify mapping và invariant]
    H --> I[Switch read/write hoặc mở cohort]
    I --> J{Fault hoặc stop trigger?}
    J -- Không --> K[Observe và hoàn tất rehearsal]
    J -- Có --> L[Freeze rollout và xác định migration state]
    L --> M{Rollback boundary đã qua?}
    M -- Chưa --> N[App rollback / reverse migration nếu đã chứng minh]
    M -- Rồi --> O[Roll-forward / compatibility / restore và reconcile]
    N --> P[Validate data và business flow]
    O --> P
    P --> Q{Integrity và SLI đạt?}
    Q -- Không --> R[Giữ traffic hạn chế, incident và recovery]
    Q -- Có --> S[Resume có kiểm soát và lưu evidence]
    R --> T[Review và action items]
    S --> T
~~~

### Trước buổi diễn tập

1. Chọn một migration đại diện có rủi ro dữ liệu thực tế.
2. Viết hypothesis và định nghĩa rollback boundary.
3. Liệt kê tất cả application, worker, job và consumer dùng dữ liệu.
4. Lập compatibility matrix cho code/schema/message.
5. Xác định phương án app rollback, reverse migration, roll-forward và restore.
6. Tạo dataset đại diện và baseline/invariant.
7. Kiểm tra backup/PITR bằng restore test phù hợp.
8. Chốt owner, operator, observer, approver và abort authority.
9. Định nghĩa guardrail, stop condition và communication.
10. Xác nhận feature flag, routing và kill switch.

### Trong buổi diễn tập

1. Ghi migration version, artifact digest và start timestamp.
2. Chạy expand migration và xác minh code cũ vẫn hoạt động.
3. Deploy compatible version theo canary.
4. Backfill theo batch, lưu checkpoint và theo dõi impact.
5. Tạo giao dịch thử trong lúc migration để kiểm tra concurrency.
6. Inject failure tại checkpoint đã chọn.
7. Dừng rollout, ghi migration state và xác định dữ liệu đã thay đổi.
8. Chọn phương án theo rollback boundary và authority.
9. Thực hiện rollback/recovery theo runbook.
10. Kiểm tra data integrity, queue, side effect, SLI và business flow.

### Sau buổi diễn tập

1. Xác nhận trạng thái cuối và cleanup môi trường thử.
2. Đối chiếu baseline, dữ liệu sau migration và kết quả reconciliation.
3. Đo RTO/RPO thực tế nếu có restore.
4. Ghi điểm không thể quay lại và điều kiện cần trước production.
5. Cập nhật migration guide, rollback runbook và compatibility matrix.
6. Tạo action có owner, deadline và verification evidence.
7. Review kết quả với service owner, DBA/data owner, SRE và operations.

## Mẫu rollback rehearsal record

~~~yaml
rollback_rehearsal:
  id: RBR-ORDERS-2026-012
  service_id: svc-orders-prod
  release_id: orders-api-2.8.0
  change_id: CHG-2026-118
  environment: staging
  scenario: order_state_schema_migration
  hypothesis: >
    If v2 fails after new order states are written but before the
    legacy column is contracted, the team can stop rollout and
    restore service without losing or duplicating valid orders.
  versions:
    application_before: orders-api-1.9.4
    application_candidate: orders-api-2.8.0
    schema_before: 41
    schema_after_expand: 42
  migration:
    strategy: expand_contract
    checkpoint: backfill_complete
    rollback_boundary: legacy_column_drop
    reverse_migration_tested: false
  data_safety:
    baseline_record_count: 1200000
    expected_new_state_values:
      - AWAITING_PAYMENT
      - PAYMENT_REVIEW
    invariants:
      - no_duplicate_order_id
      - valid_state_mapping
      - ledger_totals_match
      - queue_events_reconciled
  fault:
    injected_at: after_new_state_write
    description: v2 business transition returns invalid state
  guardrails:
    max_error_rate: approved_service_threshold
    max_replication_lag_seconds: approved_platform_threshold
    abort_on:
      - data_integrity_failure
      - duplicate_or_lost_order
      - unknown_migration_state
      - observer_or_telemetry_unavailable
  decision:
    selected_strategy: compatibility_then_roll_forward
    authority: production-change-authority
    decision_record: DEC-ORDERS-ROLLBACK-012
  result:
    status: planned
    application_restored: null
    data_integrity: pending
    reconciliation: pending
  evidence:
    - EVD-ORDERS-MIGRATION-BASELINE
    - EVD-ORDERS-ROLLBACK-TIMELINE
    - EVD-ORDERS-DATA-RECONCILIATION
  owners:
    service_owner: orders-service-owner
    database_owner: orders-database-owner
    operator: sre-oncall
    observer: reliability-engineer
    abort_authority: incident-commander
~~~

Đây là cấu trúc minh họa, không phải schema của một migration tool. Các ngưỡng phải lấy từ SLO/platform policy đã phê duyệt. Chỉ cập nhật kết quả sau khi rehearsal thực sự diễn ra; không để trạng thái planned bị hiểu là đã pass.

## Tiêu chí đánh giá kết quả diễn tập

| Nhóm | Pass khi | Fail hoặc inconclusive khi |
|---|---|---|
| Application | Đưa phiên bản về trạng thái đã chọn và health check đạt | Code cũ không tương thích hoặc rollout không dừng được |
| Schema | Compatibility/reverse/forward path đúng kế hoạch | Constraint, query hoặc consumer bị lỗi |
| Data | Invariant và reconciliation đạt | Mất, trùng hoặc sai ý nghĩa dữ liệu |
| Queue/event | Message được giữ, replay hoặc xử lý theo semantics | Duplicate side effect hoặc mất event |
| Recovery | RTO/RPO trong mục tiêu và integrity đạt | Restore chậm, recovery point không phù hợp |
| Monitoring | Alert phát hiện, route và ACK đúng | Không có detection hoặc không xác định được trạng thái |
| Operations | Nhóm trực thực hiện đúng runbook và escalation | Phụ thuộc vào cá nhân không có trong support model |
| Governance | Decision, approval, timeline và owner đầy đủ | Không rõ ai có quyền quyết định hoặc ai chịu trách nhiệm |

**Pass** chỉ khi các tiêu chí bắt buộc đạt và evidence đủ. **Fail** khi thí nghiệm chứng minh phương án không đáp ứng. **Inconclusive** khi thiếu telemetry, dataset không đại diện hoặc fault không kích hoạt đúng kịch bản. Không chuyển inconclusive thành pass để hoàn tất checklist.

## Xử lý kết quả: rollback không khả thi thì làm gì?

Có những thay đổi dữ liệu không thể đảo ngược chính xác. Khi đó, runbook cần nêu trước phương án thay thế:

- Tắt feature hoặc giới hạn cohort để ngăn thêm dữ liệu theo format mới.
- Giữ schema mở rộng và deploy compatibility release.
- Roll-forward bằng migration sửa lỗi, có checkpoint và validation.
- Dùng mapping/adapter để code cũ tạm thời đọc được dữ liệu mới.
- Rebuild derived data từ nguồn event/audit gốc nếu có.
- Restore sang instance riêng, sau đó reconcile các transaction cần giữ.
- Dùng compensation cho side effect nghiệp vụ theo policy.
- Chuyển sang degraded mode nếu cần bảo vệ dữ liệu trước khi phục hồi chức năng.

Không ép chuyển dữ liệu mới về giá trị cũ nếu phép ánh xạ làm mất ý nghĩa. Ví dụ PAYMENT_REVIEW không nhất thiết tương đương PENDING; gộp hai trạng thái có thể làm sai quyết định thanh toán hoặc audit. Nếu không có mapping bảo toàn, giữ trạng thái mới và sửa code để xử lý đúng.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Migration plan phân loại additive, backfill, type conversion, semantic và destructive change.
- Compatibility matrix cho application, schema, message và consumer.
- Rollback boundary/point of no return được xác định và giải thích.
- Expand-contract plan giữ code cũ tương thích trong rollback window.
- Backfill có checkpoint, idempotency, throttling và khả năng resume.
- Dataset rehearsal đại diện về volume, edge case và concurrent writes.
- Baseline, invariant, backup/recovery point và restore evidence được lưu.
- Có phương án app rollback, reverse migration, roll-forward, restore/PITR và compensation phù hợp.
- Rollback rehearsal đã chạy ở checkpoint đại diện, bao gồm sau khi dữ liệu mới được ghi.
- Data reconciliation và business-level validation có kết quả.
- Queue, event, outbox/inbox và external side effect có kế hoạch bảo toàn.
- Stop conditions, guardrails, kill switch và authority rõ.
- RTO/RPO thực tế được đo và so với mục tiêu.
- Runbook chỉ rõ thứ tự thao tác, migration state, owner và điều kiện resume.
- Evidence có source, timestamp, version, scope và người xác nhận.
- Open risk/action có owner, due date, expiry và verification.
- Operations/on-call có thể thực hiện hoặc điều phối bài diễn tập theo support model.

Nếu không biết code cũ có tương thích với dữ liệu mới hay không, không có phương án bảo toàn transaction phát sinh sau recovery point hoặc không thể xác minh integrity sau rollback, readiness chưa đủ cơ sở để chấp nhận migration production. ORR cần ghi rõ blocker, phạm vi ảnh hưởng và điều kiện phải kiểm chứng trước khi go-live.

## Duy trì rollback readiness sau go-live

Service owner chịu trách nhiệm về business impact và quyết định readiness; application owner duy trì compatibility giữa release; database/data owner quản lý migration, invariant và recovery; SRE/operations duy trì runbook, monitoring và incident coordination; platform/backup owner bảo đảm recovery mechanism; release/change authority phê duyệt rollout và rollback; incident commander điều phối khi thí nghiệm hoặc sự cố vượt phạm vi.

Sau mỗi thay đổi schema, data model, event contract, background worker hoặc consumer, cập nhật compatibility matrix và rollback boundary. Chạy lại rehearsal khi migration strategy thay đổi, khi bỏ cột cũ, khi tăng quy mô dữ liệu hoặc khi backup/restore topology đổi. Giữ evidence của lần diễn tập gần nhất, theo dõi action chưa đóng và không giả định kết quả rehearsal cũ còn đại diện cho release mới.

Diễn tập quay lui phiên bản có thay đổi dữ liệu giúp nhóm hiểu trạng thái nào còn rollback được, dữ liệu nào cần bảo toàn và khi nào phải roll-forward hoặc phục hồi có reconciliation. Khi compatibility, rollback boundary, data invariant, recovery path và quyền quyết định được kiểm chứng trước production, tổ chức có thể xử lý release failure mà vẫn bảo vệ tính đúng đắn của dữ liệu và khả năng vận hành dịch vụ.
