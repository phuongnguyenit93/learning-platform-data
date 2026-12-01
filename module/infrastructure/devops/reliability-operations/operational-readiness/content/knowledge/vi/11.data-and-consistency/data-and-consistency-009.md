# Chuẩn bị đối soát và sửa dữ liệu có lưu vết

Khi một dịch vụ gặp sự cố, nâng cấp, failover hoặc xử lý message lặp, dữ liệu giữa các hệ thống có thể không còn khớp nhau. Một đơn hàng có thể đã được tạo ở hệ thống nguồn nhưng chưa xuất hiện trong read model; payment provider đã ghi nhận giao dịch trong khi hệ thống nội bộ vẫn để trạng thái `PENDING`; consumer xử lý message hai lần; hoặc một job chạy lại làm tăng số dư nhiều lần. Khôi phục kết nối và làm cho dashboard xanh không tự sửa được những sai lệch này.

Đối soát dữ liệu (reconciliation) là quá trình so sánh các bản ghi hoặc trạng thái giữa những nguồn liên quan để phát hiện, phân loại và giải quyết sai lệch. Sửa dữ liệu (data correction) là hành động đưa dữ liệu về trạng thái đúng theo quy tắc nghiệp vụ và nguồn có thẩm quyền. Cả hai cần được chuẩn bị có kiểm soát, có người chịu trách nhiệm và có dấu vết đủ để giải thích ai đã thay đổi điều gì, vì sao, dựa trên bằng chứng nào và kết quả ra sao.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, chuẩn bị đối soát và sửa dữ liệu có lưu vết là một phần của đánh giá mức sẵn sàng vận hành trước production. Module tập trung vào quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy dịch vụ cần chứng minh có thể phát hiện dữ liệu thiếu, trùng hoặc không nhất quán, sửa theo quy trình được phê duyệt và xác minh kết quả mà không tạo thêm sai lệch. Operational Readiness Review (ORR) cần xem được quy trình, quyền hạn, bằng chứng thử nghiệm và audit trail cho các thao tác dữ liệu quan trọng.

## 1. Mục tiêu và nguyên tắc

### 1.1. Mục tiêu của reconciliation

Đối soát cần trả lời được bốn câu hỏi:

1. **Dữ liệu nào đang khác nhau?** Xác định bản ghi thiếu, trùng, sai giá trị, sai trạng thái, sai thứ tự hoặc chưa được đồng bộ.
2. **Nguồn nào có thẩm quyền?** Xác định hệ thống hoặc ledger chuẩn cho từng thuộc tính nghiệp vụ.
3. **Sai lệch có ý nghĩa gì?** Phân biệt độ trễ đồng bộ bình thường với lỗi gây ảnh hưởng người dùng, tài chính, tồn kho hoặc nghĩa vụ pháp lý.
4. **Giải quyết và chứng minh thế nào?** Chọn hành động sửa, người phê duyệt, cách thực thi, xác minh và lưu dấu.

Reconciliation có thể chạy định kỳ để phát hiện drift, chạy sau incident để khôi phục dữ liệu, chạy sau migration để xác nhận chuyển đổi hoặc chạy theo yêu cầu hỗ trợ cho một nhóm bản ghi cụ thể. Mỗi loại cần phạm vi, thời hạn và mức kiểm soát phù hợp.

### 1.2. Nguyên tắc bắt buộc

- **Có nguồn chuẩn:** xác định source of truth theo domain và thuộc tính, không chọn nguồn chỉ vì nó dễ truy cập.
- **Có phạm vi:** giới hạn hệ thống, thời gian, tenant, loại bản ghi và trạng thái cần đối soát.
- **Có bằng chứng trước khi sửa:** giữ snapshot hoặc kết quả so sánh đủ để giải thích sai lệch.
- **Có kế hoạch trước khi thực thi:** nêu rõ bản ghi nào sẽ thay đổi, thay đổi ra sao và hậu quả có thể xảy ra.
- **Có phê duyệt theo rủi ro:** thao tác nhạy cảm cần người có thẩm quyền độc lập xác nhận.
- **Có tính lặp an toàn:** chạy lại cùng một repair job không tạo thêm side effect ngoài dự kiến.
- **Có thể dừng và tiếp tục:** xử lý theo batch/checkpoint, biết chính xác phần đã hoàn tất và phần chưa chạy.
- **Có xác minh sau sửa:** kiểm tra trạng thái đích và các hệ thống liên quan, không chỉ dựa vào exit code.
- **Có audit trail:** lưu actor, thời điểm, lý do, bằng chứng, approval, kết quả và correlation ID.
- **Bảo vệ dữ liệu:** chỉ truy cập trường cần thiết, che dữ liệu nhạy cảm và giới hạn quyền đọc/ghi.

Không sửa dữ liệu chỉ để làm hai bảng giống nhau. Hai hệ thống có thể có mô hình, thời điểm cập nhật hoặc mức nhất quán khác nhau; một chênh lệch có thể là hợp lệ theo thiết kế. Phải hiểu ngữ nghĩa trước khi kết luận đó là lỗi.

## 2. Xác định nguồn dữ liệu có thẩm quyền

### 2.1. Source of truth có thể khác nhau theo thuộc tính

Trong hệ thống phân tán, không nhất thiết có một database duy nhất là nguồn chuẩn cho mọi thông tin. Ví dụ:

| Thuộc tính | Nguồn có thẩm quyền có thể là | Hệ thống tiêu thụ |
|---|---|---|
| Trạng thái đơn hàng | Order service/database | Search index, dashboard, notification |
| Trạng thái thanh toán | Payment ledger hoặc provider đã được đối chiếu | Order service, accounting, customer portal |
| Số dư tài khoản | Ledger giao dịch | Read model, báo cáo |
| Tồn kho khả dụng | Inventory service | Product page, checkout |
| Thông tin khách hàng | Customer master hoặc identity domain | CRM, analytics, support tool |
| Trạng thái giao hàng | Carrier event đã xác minh hoặc logistics service | Order tracking, notification |

Nguồn chuẩn phải được xác định theo domain owner và quy tắc nghiệp vụ. Một bản sao dữ liệu có thể cập nhật nhanh hơn nhưng không có quyền quyết định giá trị đúng. Một nhà cung cấp bên ngoài có thể là nguồn bằng chứng cho giao dịch thanh toán, nhưng cách ghi nhận vào ledger nội bộ vẫn cần tuân theo quy trình kế toán và domain.

### 2.2. Lập ma trận source of truth

Với mỗi dữ liệu quan trọng, ghi:

- Tên domain, entity và thuộc tính.
- Hệ thống nguồn chuẩn và owner.
- Hệ thống replica/read model/consumer liên quan.
- Khóa đối chiếu ổn định.
- Quy tắc cập nhật và thứ tự sự kiện.
- Mức nhất quán và độ trễ cho phép.
- Quy tắc xử lý xung đột.
- Người có quyền phê duyệt sửa dữ liệu.
- Bằng chứng được dùng để xác minh.

Ví dụ, order service có thể là nguồn chuẩn của trạng thái đơn, nhưng payment provider/ledger là nguồn đối chiếu cho kết quả thanh toán. Nếu hai nguồn mâu thuẫn, không tự động ghi đè trạng thái thanh toán từ một giá trị cache. Cần tra cứu giao dịch theo provider reference, xác minh idempotency key và áp dụng quy tắc chuyển trạng thái được owner phê duyệt.

### 2.3. Không nhầm dữ liệu dẫn xuất với dữ liệu chuẩn

Cache, search index, materialized view, data warehouse và dashboard thường là dữ liệu dẫn xuất. Chúng có thể được xây dựng lại từ nguồn chuẩn. Khi phát hiện sai lệch, xác định liệu nên sửa bản sao, rebuild projection hay sửa nguồn. Sửa trực tiếp read model mà không sửa event/source có thể khiến sai lệch xuất hiện lại ở lần rebuild tiếp theo.

## 3. Xác định phạm vi và đơn vị đối soát

Một quy trình tốt xác định rõ dữ liệu nào sẽ được so sánh, trong khoảng thời gian nào và theo đơn vị nào.

### 3.1. Chọn phạm vi

Phạm vi có thể giới hạn theo:

- Environment, region, tenant hoặc partition.
- Domain/entity và loại giao dịch.
- Khoảng thời gian bắt đầu/kết thúc.
- Trạng thái hiện tại hoặc trạng thái chuyển tiếp.
- Khoảng outage, migration, deploy hoặc incident cụ thể.
- Tập ID được báo cáo bởi khách hàng hoặc hệ thống giám sát.

Ưu tiên cửa sổ thời gian có liên quan đến sự kiện gây sai lệch. Nếu outage bắt đầu lúc 10:15 và kết thúc lúc 11:05, cần tính đến message được tạo trước outage nhưng xử lý sau đó, event đến muộn và các giao dịch có kết quả không chắc chắn. Không chỉ lọc theo thời điểm ghi vào database đích.

### 3.2. Chọn khóa đối chiếu

Ưu tiên khóa nghiệp vụ ổn định như transaction ID, order ID, event ID, payment reference hoặc composite key đã được định nghĩa. Tránh đối chiếu chỉ bằng tên, timestamp gần đúng hoặc giá trị hiển thị có thể thay đổi.

Nếu hai hệ thống dùng ID khác nhau, cần bảng ánh xạ hoặc quy tắc nối có kiểm soát. Ghi rõ trường hợp một nguồn có nhiều bản ghi cho một entity, một entity có nhiều event hoặc một giao dịch được chia thành nhiều phần.

### 3.3. Xác định cửa sổ thời gian và watermark

Với hệ thống bất đồng bộ, dữ liệu có thể đến muộn. Cần xác định watermark hoặc thời gian chờ trước khi kết luận bản ghi bị thiếu. Ví dụ, nếu event thường đến trong 2 phút nhưng có thể chậm đến 15 phút khi peak, reconciliation chạy sau 3 phút có thể báo false positive.

Ghi rõ timestamp nào được dùng:

- Event time: thời điểm sự kiện xảy ra trong domain.
- Ingest time: thời điểm hệ thống nhận sự kiện.
- Commit time: thời điểm dữ liệu được ghi bền vững.
- Processing time: thời điểm worker xử lý.
- Observation time: thời điểm reconciliation đọc dữ liệu.

Đồng hồ giữa các hệ thống có thể lệch. Khi cần so sánh timestamp, hiểu timezone, clock skew, độ chính xác và semantics của từng trường. Không dùng timestamp hiển thị theo local timezone làm khóa duy nhất.

## 4. Xác định loại sai lệch

Không phải mọi mismatch đều có cùng nguyên nhân hoặc cách sửa. Chuẩn hóa loại sai lệch để phân loại và chọn quy trình phù hợp.

| Loại sai lệch | Mô tả | Ví dụ |
|---|---|---|
| Missing | Bản ghi có ở nguồn nhưng không có ở đích | Payment đã ghi nhận nhưng order projection chưa có |
| Extra/orphan | Bản ghi có ở đích nhưng không có nguồn tương ứng | Read model còn record của entity đã bị xóa hợp lệ |
| Duplicate | Một entity hoặc side effect xuất hiện nhiều lần | Một order phát sinh hai shipment record |
| Value mismatch | Cùng khóa nhưng giá trị thuộc tính khác nhau | Tổng tiền hoặc địa chỉ khác |
| State mismatch | Trạng thái domain không khớp | Provider đã capture nhưng nội bộ vẫn `AUTHORIZED` |
| Ordering/version conflict | Event cũ ghi đè event mới hoặc version lệch | Projection quay về trạng thái trước |
| Aggregate mismatch | Tổng hợp không khớp với chi tiết | Tổng ledger khác tổng giao dịch |
| Referential mismatch | Quan hệ giữa các entity không hợp lệ | Order item tham chiếu order không tồn tại |
| Freshness/lag | Dữ liệu đích chưa cập nhật trong thời gian cho phép | Replica hoặc cache bị trễ |
| Schema/format mismatch | Dữ liệu khác kiểu, đơn vị hoặc schema | Timestamp, currency hoặc enum được chuyển đổi sai |

### 4.1. Phân biệt drift với eventual consistency bình thường

Nếu hệ thống được thiết kế eventual consistency, một khoảng lệch ngắn có thể là bình thường. Cần so sánh age/lag với SLO freshness hoặc deadline nghiệp vụ. Chỉ phân loại thành lỗi khi vượt giới hạn, vi phạm invariant hoặc có bằng chứng dữ liệu sẽ không tự hội tụ.

### 4.2. Phân loại mức độ ảnh hưởng

Có thể dùng các mức tham khảo:

- **Critical:** ảnh hưởng số dư, thanh toán, quyền truy cập, dữ liệu không thể tái tạo hoặc nhiều khách hàng; cần dừng luồng liên quan và escalation ngay.
- **High:** ảnh hưởng giao dịch hoặc quy trình quan trọng, có nguy cơ duplicate/missing và cần xử lý trong cửa sổ ngắn.
- **Medium:** sai lệch có thể sửa bằng replay/rebuild và có workaround được chấp nhận.
- **Low:** sai lệch hiển thị hoặc dữ liệu dẫn xuất, chưa ảnh hưởng cam kết người dùng và có thể xử lý theo lịch.

Mức độ thật phải theo chính sách incident và domain của tổ chức. Không để số lượng bản ghi là tiêu chí duy nhất; một bản ghi số dư sai có thể nghiêm trọng hơn hàng nghìn bản ghi telemetry thiếu.

## 5. Thiết kế quy trình reconciliation

Một quy trình đối soát có thể được tổ chức thành các bước sau:

```mermaid
flowchart TD
    A[Define scope and source of truth] --> B[Capture consistent snapshots]
    B --> C[Normalize and compare records]
    C --> D[Classify mismatches]
    D --> E{Is correction required?}
    E -->|No: expected lag or valid difference| F[Record and monitor]
    E -->|Yes| G[Prepare correction plan]
    G --> H[Dry run and impact review]
    H --> I{Approved?}
    I -->|No| J[Revise or stop]
    I -->|Yes| K[Execute in bounded batches]
    K --> L[Verify and reconcile again]
    L --> M[Close with audit evidence]
```

### 5.1. Bước 1 — Xác định mục đích và owner

Ghi lý do chạy reconciliation: định kỳ, sau incident, sau migration, sau replay hoặc theo yêu cầu điều tra. Chỉ định người chịu trách nhiệm nghiệp vụ, người thực hiện kỹ thuật, reviewer dữ liệu và người phê duyệt sửa. Với thao tác rủi ro cao, người thực hiện không nên tự phê duyệt kết quả của chính mình.

### 5.2. Bước 2 — Chụp snapshot có thể so sánh

Đọc dữ liệu nguồn và đích trong một phạm vi thời gian nhất quán. Nếu hai hệ thống không hỗ trợ snapshot chung, ghi thời điểm đọc, watermark, replication lag và cách xử lý dữ liệu thay đổi trong khi đối soát.

Có thể dùng:

- Snapshot database hoặc consistent read transaction.
- Export theo watermark hoặc change data capture offset.
- API query có pagination và stable sort key.
- Event log hoặc ledger bất biến.
- Checkpoint để biết đã đọc đến partition/sequence nào.

Tránh chạy truy vấn reconciliation nặng trên primary database trong giờ cao điểm nếu nó có thể ảnh hưởng traffic. Có thể dùng replica phù hợp, snapshot hoặc export pipeline; nhưng phải tính đến replication lag để không kết luận nhầm bản ghi bị thiếu.

### 5.3. Bước 3 — Chuẩn hóa trước khi so sánh

Hai hệ thống có thể biểu diễn cùng dữ liệu theo cách khác nhau. Trước khi diff, định nghĩa phép chuẩn hóa cho:

- Currency và precision; không so sánh số tiền bằng floating point nếu domain yêu cầu decimal chính xác.
- Timestamp, timezone và độ chính xác.
- Enum, status mapping và giá trị legacy.
- Null, missing field, empty string và default.
- Unicode, casing, whitespace và định dạng địa chỉ nếu được phép chuẩn hóa.
- ID format, leading zero và composite key.
- Soft delete, tombstone và record hết hạn.

Không chuẩn hóa theo cách làm mất ý nghĩa nghiệp vụ. Ví dụ, làm tròn số tiền hoặc bỏ timezone có thể che giấu sai lệch thật.

### 5.4. Bước 4 — So sánh và phân loại

Tạo kết quả có thể truy vết: key, loại mismatch, source value reference, target value reference, timestamp/version và mức độ. Hạn chế lưu plaintext của dữ liệu nhạy cảm; có thể dùng hash, masked value hoặc tham chiếu đến record có kiểm soát truy cập.

Phân loại riêng:

- Expected lag: chưa vượt watermark hoặc freshness SLO.
- Confirmed mismatch: vi phạm invariant hoặc đã vượt thời hạn hội tụ.
- Unknown: thiếu bằng chứng hoặc nguồn chưa xác định.
- Excluded: nằm ngoài phạm vi theo rule được phê duyệt.

Không tự động sửa nhóm `Unknown`. Cần điều tra thêm hoặc chuyển manual review.

### 5.5. Bước 5 — Xác định hành động

Các lựa chọn có thể gồm:

- Chờ hệ thống tự hội tụ và tiếp tục theo dõi.
- Replay event hoặc retry job bằng ID ổn định.
- Rebuild cache/read model từ source of truth.
- Tạo bản ghi bị thiếu qua domain API hoặc command được kiểm soát.
- Cập nhật thuộc tính sai bằng correction command có version check.
- Tạo bút toán điều chỉnh thay vì sửa/xóa ledger cũ.
- Đưa bản ghi vào manual review nếu thiếu bằng chứng.
- Không sửa và ghi nhận ngoại lệ được chấp nhận.

Chọn cách sửa ở đúng lớp. Nếu read model sai nhưng event/source đúng, rebuild projection có thể an toàn hơn sửa trực tiếp row. Nếu ledger tài chính sai, thường cần bút toán điều chỉnh có liên kết đến giao dịch gốc thay vì thay đổi lịch sử đã ghi.

## 6. Thiết kế correction plan trước khi thực thi

Correction plan là bản mô tả cụ thể những thay đổi dự kiến. Người phê duyệt phải xem được tác động trước khi cho phép chạy.

### 6.1. Nội dung bắt buộc

Một correction plan nên có:

| Trường | Nội dung |
|---|---|
| Mã yêu cầu | Correction/reconciliation ID duy nhất |
| Incident/change reference | Sự cố, migration hoặc yêu cầu dẫn đến thao tác |
| Phạm vi | Environment, domain, tenant, khoảng thời gian và số bản ghi |
| Source of truth | Nguồn và owner xác nhận giá trị đúng |
| Mismatch set | Danh sách key, loại sai lệch và mức độ |
| Proposed action | Thao tác cụ thể trên từng nhóm bản ghi |
| Expected result | Trạng thái sau sửa và invariant phải đạt |
| Risk/impact | Ảnh hưởng người dùng, downstream, báo cáo và side effect |
| Preconditions | Điều kiện cần có trước khi chạy |
| Dry-run result | Số lượng dự kiến, diff và ngoại lệ |
| Execution strategy | Batch size, concurrency, checkpoint và rate limit |
| Idempotency | Cách chạy lại an toàn và tránh side effect lặp |
| Stop conditions | Ngưỡng lỗi, mismatch hoặc tác động khiến phải dừng |
| Rollback/compensation | Cách phục hồi nếu kết quả sai hoặc một phần |
| Approval | Người đề xuất, reviewer và người phê duyệt |
| Verification | Query/test/đối soát sau sửa và tiêu chí pass |

### 6.2. Phân biệt correction với thao tác sửa trực tiếp

Ưu tiên domain API, command hoặc workflow chính thức vì chúng thường áp dụng validation, authorization, audit và side effect cần thiết. Sửa trực tiếp database có thể bỏ qua invariant, event publication, cache invalidation hoặc ledger rule.

Nếu phải sửa trực tiếp vì không có cơ chế khác, cần có lý do, câu lệnh đã review, transaction strategy, điều kiện lọc khóa chính xác, expected row count, backup/snapshot, rollback plan và người phê duyệt. Không chạy câu lệnh update/delete rộng theo điều kiện chưa được kiểm tra.

### 6.3. Dry run

Dry run phải tạo báo cáo những gì sẽ thay đổi mà chưa ghi dữ liệu. Báo cáo nên bao gồm:

- Tổng số record được quét.
- Số mismatch theo loại và severity.
- Số record dự kiến sửa, bỏ qua hoặc chuyển manual review.
- Giá trị/field sẽ thay đổi ở dạng đã mask phù hợp.
- Số lượng side effect dự kiến như event, notification hoặc downstream update.
- Các precondition không đạt và record không thể xử lý.
- Thời gian và tài nguyên dự kiến.

Dry run cần dùng cùng logic chọn record và logic transform với execution mode. Nếu hai code path khác nhau, kết quả dry run không chứng minh được thao tác thật sẽ làm gì.

## 7. Phê duyệt và phân tách trách nhiệm

Quyền sửa dữ liệu phải theo mức độ tác động. Một job tự động sửa cache có thể cần approval nhẹ hơn một thao tác điều chỉnh số dư hoặc dữ liệu cá nhân.

| Vai trò | Trách nhiệm |
|---|---|
| Domain/Data Owner | Xác nhận source of truth, quy tắc nghiệp vụ và kết quả mong đợi |
| Requester | Nêu nguyên nhân, phạm vi và mục tiêu sửa |
| Data Engineer/Operator | Chuẩn bị snapshot, diff, dry run và thực thi theo plan |
| Reviewer | Kiểm tra query/logic, số lượng, tác động và rollback |
| Approver | Cho phép thao tác theo thẩm quyền và mức rủi ro |
| Security/Privacy | Xác nhận quyền truy cập và cách xử lý dữ liệu nhạy cảm khi cần |
| Service Owner | Chịu trách nhiệm về ảnh hưởng của dịch vụ và trạng thái vận hành |
| Auditor/Compliance | Kiểm tra dấu vết và bằng chứng theo yêu cầu tổ chức |

Áp dụng separation of duties cho correction có tác động cao: người chuẩn bị không đồng thời là người phê duyệt cuối cùng. Approval cần gắn với đúng correction plan/version; nếu phạm vi hoặc số lượng thay đổi đáng kể sau phê duyệt, phải review lại.

## 8. Thực thi sửa dữ liệu an toàn

### 8.1. Dùng transaction và kiểm tra version

Với thao tác trong một database transaction, dùng điều kiện cập nhật rõ ràng và kiểm tra số dòng bị ảnh hưởng. Có thể dùng optimistic concurrency bằng version hoặc updated timestamp để tránh ghi đè thay đổi mới phát sinh sau dry run.

Ví dụ minh họa:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND status = 'PENDING_REVIEW'
  AND version = :expected_version;

-- Operator verifies that exactly one row was updated.
-- Otherwise, abort and investigate the changed record.

COMMIT;
```

Ví dụ chỉ minh họa optimistic concurrency. Cần dùng parameterized query, xác minh `row count` trước commit và rollback nếu không đúng một bản ghi theo kế hoạch. Không thay status tùy tiện; transition phải hợp lệ theo domain. Trong ứng dụng thật, domain command thường phù hợp hơn SQL trực tiếp.

### 8.2. Chia batch và checkpoint

Với tập dữ liệu lớn, chia thành batch có kích thước và concurrency giới hạn. Lưu checkpoint để biết batch nào đã hoàn tất. Mỗi batch nên có:

- Khoảng khóa hoặc danh sách ID rõ ràng.
- Correction ID và batch ID.
- Số bản ghi dự kiến và thực tế.
- Start/end timestamp.
- Trạng thái `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED` hoặc `REVIEW_REQUIRED`.
- Retry count và error summary.
- Checkpoint tiếp theo.

Không dùng offset pagination trên tập dữ liệu thay đổi liên tục nếu nó có thể bỏ sót hoặc lặp record. Ưu tiên keyset pagination, immutable sequence hoặc snapshot ID.

### 8.3. Idempotency

Correction cần có khóa idempotency ổn định, chẳng hạn `correction_id + record_id + action_type`. Khi chạy lại sau timeout hoặc worker crash, hệ thống phải biết thao tác đã hoàn tất hay chưa.

Với side effect như publish event, gửi notification hoặc gọi provider, ghi nhận trạng thái từng bước và dùng outbox/inbox hoặc deduplication phù hợp. Một database update thành công nhưng event phát đi thất bại cần được xử lý theo cùng nguyên tắc transaction/message đã thiết kế.

Không giả định script chạy lại là an toàn chỉ vì câu SQL có điều kiện. Nếu lần đầu đã cập nhật dữ liệu nhưng operator không nhận được response, lần hai có thể không match record hoặc tạo side effect lặp. Cần lưu execution result bền vững.

### 8.4. Giới hạn tốc độ và tải

Correction job có thể tranh chấp CPU, I/O, lock và connection với traffic người dùng. Giới hạn batch size, concurrency, transaction duration và rate; ưu tiên replica/snapshot khi phù hợp. Theo dõi SLI của dịch vụ trong lúc chạy. Nếu latency, error hoặc pool wait vượt stop condition, tạm dừng job.

### 8.5. Không xóa lịch sử cần kiểm toán

Với ledger, payment, audit hoặc dữ liệu có yêu cầu lưu giữ, tránh update/delete làm mất lịch sử. Dùng adjustment, reversal hoặc compensating entry theo quy tắc domain. Bản ghi cũ vẫn được giữ để giải thích trạng thái trước và sau.

## 9. Audit trail: ghi lại ai đã sửa điều gì và vì sao

Audit trail cần đủ để một người không tham gia thao tác có thể tái dựng quyết định và kết quả.

### 9.1. Trường audit tối thiểu

- `audit_event_id`: định danh sự kiện audit duy nhất.
- `correction_id` và `batch_id`: liên kết với kế hoạch và batch thực thi.
- Actor: danh tính người hoặc service account thực hiện.
- Approver/reviewer: người xác nhận và thời điểm phê duyệt.
- Timestamp: thời điểm phát sinh, lưu UTC hoặc chuẩn thời gian đã thống nhất.
- Target: entity type, record key hoặc reference đã được bảo vệ.
- Action: create, update, reverse, replay, rebuild hoặc skip.
- Reason: lý do nghiệp vụ và incident/change reference.
- Before/after: giá trị cần thiết hoặc hash/diff đã mask theo chính sách.
- Source of truth/evidence reference: nguồn xác minh giá trị đúng.
- Code/config version: phiên bản script, command hoặc correction logic.
- Result: success, failed, skipped, conflict hoặc manual review.
- Correlation ID: liên kết log, trace, workflow và incident.
- Approval reference: liên kết phê duyệt áp dụng cho đúng scope.

### 9.2. Bảo vệ audit log

Audit log cần có quyền ghi và đọc riêng, kiểm soát sửa/xóa, retention phù hợp và khả năng truy vấn. Với mức rủi ro cao, dùng storage append-only hoặc cơ chế chống sửa đổi và sao lưu riêng. Người thực thi correction không nên có quyền xóa audit event liên quan.

Không ghi password, token, private key, full payment card data hoặc payload nhạy cảm không cần thiết. Có thể lưu hash, masked value, field name và secure reference để người được cấp quyền tra cứu chi tiết. Hash cần dùng thuật toán và canonicalization phù hợp; hash không thay thế kiểm soát truy cập vì dữ liệu có entropy thấp có thể bị dò.

### 9.3. Ghi nhận cả thao tác không thành công

Audit cần ghi cả lần chạy bị dừng, record bị bỏ qua, approval bị từ chối và batch thất bại. Những sự kiện này giúp giải thích vì sao số bản ghi thực tế khác dự kiến và ngăn việc chạy lại nhầm phần đã hoàn tất.

## 10. Rollback, compensation và phục hồi khi sửa sai

Không phải correction nào cũng có thể rollback bằng cách ghi lại giá trị cũ. Một thay đổi có thể đã phát event, gửi thông báo, tác động hệ thống ngoài hoặc được người dùng quan sát.

### 10.1. Rollback

Rollback phù hợp khi thay đổi nằm trong một transaction hoặc có thể khôi phục trạng thái trước mà không vi phạm các thay đổi hợp lệ phát sinh sau đó. Trước khi rollback, cần kiểm tra version để không ghi đè cập nhật mới.

### 10.2. Compensation

Compensation tạo một hành động nghiệp vụ mới để bù tác động đã xảy ra, ví dụ hoàn tiền, đảo bút toán hoặc phát sự kiện sửa trạng thái. Compensation không xóa lịch sử; nó ghi nhận cách hệ thống khắc phục tác động trước đó.

### 10.3. Forward fix

Với một số dữ liệu, sửa tiếp về trạng thái đúng hiện tại an toàn hơn rollback. Ví dụ, một projection đã được rebuild từ source chuẩn thì không cần phục hồi snapshot cũ. Tuy nhiên, phải giữ evidence trước/sau và ghi rõ lý do chọn forward fix.

### 10.4. Chọn chiến lược

| Tình huống | Chiến lược thường phù hợp |
|---|---|
| Transaction chưa commit và chưa có side effect | Rollback transaction |
| Read model/cache sai nhưng source chuẩn đúng | Rebuild hoặc replay projection |
| Ledger đã ghi một giao dịch sai | Adjustment/reversal theo domain |
| Message đã tạo side effect ở hệ thống khác | Compensation hoặc workflow sửa tiếp |
| Một số batch đã hoàn tất, số còn lại chưa chạy | Resume theo checkpoint và idempotency |
| Không xác định được trạng thái đã thực hiện | Đối soát trước, không retry mù |

## 11. Xử lý xung đột, event đến muộn và duplicate

### 11.1. Version và sequence

Nếu entity có version hoặc sequence number, dùng chúng để phát hiện update cũ. Một event có version thấp hơn trạng thái hiện tại thường không được phép ghi đè, trừ khi domain có quy tắc đặc biệt. Ghi rõ hành vi khi version bị thiếu, trùng hoặc nhảy số.

### 11.2. Event đến sai thứ tự

Nếu event `OrderShipped` đến trước `OrderPaid`, consumer không nên tự suy đoán trạng thái cuối. Có thể giữ event chờ, tra cứu source of truth, áp dụng transition hợp lệ hoặc đưa vào manual review. Reconciliation cần phân biệt event chậm với event bị mất.

### 11.3. Duplicate

Dùng event ID hoặc business transaction ID để deduplicate. Kiểm tra side effect đã xảy ra ở downstream trước khi replay. Với dữ liệu không có idempotency key, tạo quy tắc deduplication dựa trên khóa nghiệp vụ đã được domain owner xác nhận; không dùng timestamp gần nhau làm bằng chứng duy nhất.

### 11.4. Tombstone và xóa dữ liệu

Trong hệ thống event-driven, tombstone hoặc soft-delete có thể biểu thị bản ghi đã bị xóa có chủ ý. Không khôi phục bản ghi chỉ vì nó vắng mặt ở một replica. Cần phân biệt xóa nghiệp vụ, retention expiry, privacy erasure và mất dữ liệu ngoài ý muốn; mỗi loại có policy khác nhau.

## 12. Đối soát dữ liệu tài chính và dữ liệu quan trọng

Dữ liệu tài chính, số dư, thanh toán và tồn kho cần kiểm soát cao hơn vì sai lệch có thể gây tổn thất hoặc ảnh hưởng quyền lợi người dùng.

Các nguyên tắc bổ sung:

- Dùng decimal/fixed precision và currency code; không so sánh số tiền bằng float.
- Đối chiếu cả số lượng và tổng giá trị, không chỉ tổng hợp.
- Dùng ledger hoặc nguồn có thẩm quyền đã được domain owner xác định.
- Giữ reference đến giao dịch gốc và mọi adjustment/reversal.
- Tách quyền tạo, phê duyệt và thực thi correction.
- Yêu cầu xác nhận độc lập cho thao tác vượt ngưỡng rủi ro.
- Có reconciliation report và exception queue được theo dõi đến khi đóng.
- Không sửa trực tiếp lịch sử ledger để làm tổng số khớp.

Với tồn kho, cần tính đến reservation, release, shipment, return và adjustment. Một số lượng khác nhau có thể phản ánh reservation đang hoạt động chứ không phải dữ liệu sai. Với thanh toán, phân biệt authorize, capture, void, refund, chargeback và settlement; các trạng thái này không thể thay thế lẫn nhau.

## 13. Bảo mật và quyền riêng tư trong quy trình đối soát

Reconciliation thường đọc lượng dữ liệu lớn và có thể tập hợp thông tin từ nhiều domain. Quy trình cần tuân thủ nguyên tắc data minimization:

- Chỉ đọc các cột cần so sánh.
- Giới hạn phạm vi theo tenant, thời gian và entity.
- Dùng service identity có quyền đọc tối thiểu.
- Che hoặc token hóa dữ liệu cá nhân trong báo cáo.
- Không export dữ liệu production ra máy cá nhân hoặc nơi lưu không được phê duyệt.
- Mã hóa snapshot/export và đặt thời hạn xóa.
- Kiểm soát ai có thể tải, xem hoặc chia sẻ diff.
- Ghi audit cho truy cập dữ liệu và thao tác correction.
- Xử lý yêu cầu xóa/ẩn danh theo policy, không khôi phục dữ liệu đã bị xóa hợp lệ.

Không đưa toàn bộ record trước/sau vào ticket nếu chỉ cần ID và secure reference. Người review cần đủ bằng chứng nhưng không cần thấy dữ liệu nhạy cảm ngoài phạm vi.

## 14. Vận hành reconciliation định kỳ

Đối soát định kỳ giúp phát hiện sai lệch trước khi người dùng báo cáo. Tần suất phụ thuộc độ quan trọng, tốc độ thay đổi và chi phí xử lý.

Một lịch tham khảo:

| Loại dữ liệu | Cách đối soát | Tần suất có thể xem xét |
|---|---|---|
| Payment/ledger | Transaction-level và aggregate totals | Liên tục hoặc nhiều lần mỗi ngày |
| Order state | Source vs projection, trạng thái pending quá hạn | Theo chu kỳ ngắn hoặc theo event |
| Inventory | On-hand, reserved, shipped và adjustment | Theo chu kỳ nghiệp vụ và sau incident |
| Search/read model | Count, key coverage, version lag | Theo lịch hoặc sau rebuild |
| Analytics warehouse | Partition completeness và aggregate check | Sau mỗi batch/load |
| Reference/master data | Version/hash và record count | Theo lịch thay đổi |

Đây là ví dụ để thiết kế, không phải lịch bắt buộc. Tần suất cần phù hợp SLO freshness, yêu cầu domain, dung lượng hệ thống và chi phí query.

### 14.1. Theo dõi exception queue

Mỗi mismatch chưa tự sửa cần có trạng thái, owner, severity, tuổi tồn đọng và deadline. Dashboard có thể hiển thị:

- Mismatch mới theo loại và mức độ.
- Tổng record đang chờ xử lý.
- Tuổi exception lâu nhất.
- Tỷ lệ tự hội tụ sau lần kiểm tra tiếp theo.
- Correction đang chờ approval hoặc đang chạy.
- Batch thất bại, retry và manual review.
- Số correction đã xác minh và số bị rollback/compensate.

Không chỉ đo số mismatch mới. Một hệ thống có thể tạo ít mismatch nhưng để exception tồn tại quá lâu.

## 15. Ví dụ: đối soát trạng thái thanh toán sau outage

Giả sử dịch vụ đặt hàng gọi payment provider. Trong một khoảng outage, một số request timeout. Có giao dịch đã được provider ghi nhận nhưng ứng dụng không nhận được response; một số request chưa được provider tiếp nhận; một số message cập nhật payment state đang nằm trong queue.

### 15.1. Chuẩn bị đối soát

1. Xác định cửa sổ thời gian và các order/payment ID có request timeout.
2. Xác nhận provider là nguồn bằng chứng cho trạng thái giao dịch bên ngoài; payment ledger nội bộ là nguồn ghi nhận kế toán theo quy tắc domain.
3. Lấy snapshot từ provider API/report và ledger nội bộ theo transaction reference/idempotency key.
4. Chờ watermark để tránh phân loại settlement/event đến muộn thành missing.
5. So sánh trạng thái authorize/capture/refund, amount, currency và reference.
6. Phân loại giao dịch thành matched, provider-only, internal-only, amount mismatch hoặc unknown.

### 15.2. Chọn correction

| Nhóm | Cách xử lý tham khảo |
|---|---|
| Matched | Không sửa; lưu kết quả đối soát |
| Provider-only, giao dịch hợp lệ | Dùng domain command để ghi nhận kết quả theo quy tắc kế toán |
| Internal-only, provider không có giao dịch | Kiểm tra trạng thái cuối và hủy/đánh dấu thất bại theo domain |
| Amount/currency mismatch | Dừng tự động; chuyển Data/Finance Owner review |
| Unknown hoặc provider query lỗi | Giữ trạng thái chờ, retry query có kiểm soát |
| Duplicate capture | Escalate và thực hiện reversal/refund theo phê duyệt |

### 15.3. Thực thi và xác minh

Tạo correction plan có danh sách ID, expected state, source evidence, số lượng, logic command và stop conditions. Chạy dry run, review và approval. Thực thi theo batch nhỏ với idempotency key gắn correction ID. Sau mỗi batch, kiểm tra row count, ledger invariant, event publication và trạng thái workflow. Chạy reconciliation lần nữa để xác nhận mismatch đã được giải quyết.

Nếu provider ghi nhận giao dịch nhưng nội bộ chưa ghi, không tạo payment mới. Dùng reference hiện có để cập nhật domain state theo đúng quy tắc. Nếu nội bộ ghi giao dịch nhưng provider không có, không tự động tạo capture mới nếu không xác định được liệu request cũ có thể đang được xử lý chậm; tra cứu lại hoặc chờ thời hạn an toàn.

## 16. Mẫu correction plan và audit record

### 16.1. Mẫu YAML correction plan

```yaml
correction_plan:
  id: CORR-2026-001
  incident_ref: "[incident or change ID]"
  domain: payment
  environment: production
  scope:
    from: "[UTC timestamp]"
    to: "[UTC timestamp]"
    tenant: "[approved scope]"
    expected_records: 125
  source_of_truth:
    system: payment-provider-ledger
    owner: "[domain owner]"
    evidence_ref: "[secure report reference]"
  mismatch_types:
    - provider_only
  action:
    command: reconcile_payment_result
    idempotency_key: "correction_id + payment_reference"
    batch_size: 10
    max_concurrency: 2
  dry_run:
    completed_at: "[timestamp]"
    records_to_change: 18
    records_skipped: 107
    report_ref: "[dry-run report]"
  controls:
    require_approval: true
    stop_on_unexpected_count: true
    stop_on_invariant_failure: true
    stop_on_sli_degradation: true
  approval:
    requester: "[requester]"
    reviewer: "[reviewer]"
    approver: null
    approved_at: null
  execution:
    status: NOT_STARTED
    checkpoint: null
  verification:
    reconciliation_ref: null
    status: PENDING
```

Các giá trị trong mẫu chỉ minh họa cấu trúc. Phạm vi, số lượng, command, batch size và concurrency phải được xác định từ bằng chứng thật. Không đưa thông tin thanh toán hoặc dữ liệu cá nhân nhạy cảm trực tiếp vào plan.

### 16.2. Ví dụ audit event

```json
{
  "audit_event_id": "[unique-id]",
  "correction_id": "CORR-2026-001",
  "batch_id": "CORR-2026-001-B03",
  "actor": "[service-account-or-user]",
  "approver": "[approved-identity]",
  "occurred_at": "[UTC timestamp]",
  "entity_type": "payment",
  "entity_ref": "[masked-or-protected-reference]",
  "action": "reconcile_result",
  "reason": "[incident reference and business reason]",
  "before": "[masked value or secure reference]",
  "after": "[masked value or secure reference]",
  "source_evidence": "[evidence reference]",
  "code_version": "[correction tool version]",
  "result": "SUCCEEDED",
  "correlation_id": "[correlation-id]"
}
```

Ví dụ JSON chỉ là bản ghi minh họa. Audit thực tế cần được ghi vào hệ thống có kiểm soát truy cập và retention; không dùng file JSON chỉnh sửa thủ công làm bằng chứng duy nhất cho correction production.

## 17. Runbook khi phát hiện sai lệch dữ liệu

Runbook cần giúp người trực dừng tác động, bảo toàn bằng chứng và chuyển đúng người xử lý.

Trình tự tham khảo:

1. Xác định alert/incident, domain, phạm vi, tenant và khoảng thời gian.
2. Đánh giá ảnh hưởng người dùng, giao dịch, dữ liệu tài chính và nghĩa vụ lưu trữ.
3. Nếu sai lệch có thể tiếp tục tăng, giới hạn producer/consumer hoặc tạm dừng luồng liên quan theo quyền được phê duyệt.
4. Bảo toàn log, event ID, offset, transaction reference, snapshot và config/code version.
5. Xác nhận source of truth và domain owner.
6. Chạy reconciliation read-only trong phạm vi đã duyệt.
7. Phân loại mismatch, severity và trường hợp unknown.
8. Chuẩn bị correction plan và dry-run report.
9. Xin approval theo mức rủi ro và separation of duties.
10. Thực thi theo batch, checkpoint, idempotency và stop conditions.
11. Chạy reconciliation lại và kiểm tra invariant/downstream side effect.
12. Ghi audit, thông báo kết quả, chuyển exception còn mở cho owner và đóng incident theo tiêu chí.

### 17.1. Điều kiện dừng

Dừng correction nếu:

- Số record thực tế khác đáng kể với dry run.
- Source of truth hoặc mapping key chưa được xác nhận.
- Có record thay đổi kể từ snapshot và version check không còn khớp.
- Có duplicate hoặc side effect không dự kiến.
- Invariant nghiệp vụ hoặc tổng đối soát không đạt.
- SLI/SLO của dịch vụ suy giảm vượt ngưỡng cho phép.
- Audit logging, checkpoint hoặc approval service không hoạt động.
- Có dấu hiệu truy cập dữ liệu ngoài scope hoặc lộ dữ liệu nhạy cảm.

Khi dừng, giữ nguyên execution state và audit evidence, ghi batch đã hoàn tất, batch đang dở và batch chưa chạy. Không xóa checkpoint hoặc chạy lại toàn bộ để “thử lần nữa”.

## 18. Metrics và cảnh báo cho reconciliation/correction

Theo dõi cả chất lượng dữ liệu và tác động của chính job đối soát.

| Nhóm | Metric gợi ý | Ý nghĩa |
|---|---|---|
| Reconciliation | Records scanned, mismatch count/rate by type | Quy mô và loại sai lệch |
| Exception queue | Pending count, oldest age, severity, overdue | Sai lệch chưa được xử lý |
| Correction | Planned/approved/executed/succeeded/failed count | Tiến độ và kết quả sửa |
| Safety | Unexpected row count, invariant failure, stop count | Phát hiện thao tác ngoài dự kiến |
| Idempotency | Duplicate correction request, already-applied count | An toàn khi retry/chạy lại |
| Audit | Missing audit event, write failure, approval mismatch | Tính đầy đủ của dấu vết |
| Performance | Query latency, DB pool wait, batch duration, lock wait | Tác động lên workload production |
| Data quality | Missing/duplicate/mismatch/freshness/aggregate delta | Chất lượng dữ liệu theo domain |

Alert nên tập trung vào sai lệch có ý nghĩa và exception vượt deadline. Một mismatch rate nhỏ nhưng liên quan đến payment có thể nghiêm trọng; một mismatch lớn ở cache có thể tự phục hồi. Kết hợp severity, domain và age thay vì chỉ dùng tổng số record.

## 19. Đưa quy trình vào Operational Readiness Review

Reviewer ORR cần xác nhận dịch vụ có thể phát hiện và xử lý sai lệch mà không làm mất dấu lịch sử hoặc gây thêm side effect.

| Câu hỏi ORR | Bằng chứng cần xem |
|---|---|
| Source of truth được xác định theo domain/field? | Ownership matrix, domain contract và data flow |
| Khóa đối chiếu và time window rõ ràng? | Reconciliation specification, watermark và sample query |
| Các loại mismatch được phân loại? | Taxonomy, severity model và exception workflow |
| Có thể chạy đối soát read-only? | Job/config, snapshot strategy và dry-run output |
| Correction plan có thể review trước? | Proposed diff, impact estimate, preconditions và stop conditions |
| Có approval và separation of duties? | RBAC, approval record và audit policy |
| Correction an toàn khi retry? | Idempotency design, checkpoint và duplicate test |
| Có rollback/compensation phù hợp? | Recovery procedure, reversal/adjustment design và diễn tập |
| Audit trail đủ để tái dựng thao tác? | Sample audit events, retention/access control và integrity evidence |
| Dữ liệu nhạy cảm được bảo vệ? | Data classification, masking, encryption và access audit |
| Job không làm ảnh hưởng SLI? | Capacity test, DB metrics, rate limit và scheduling |
| Có runbook và owner cho exception? | On-call, escalation, dashboard và incident exercise |

Các thiếu sót có thể chặn phát hành gồm: không xác định được nguồn chuẩn cho dữ liệu quan trọng; không thể phân biệt thao tác đã commit với thao tác chưa rõ kết quả; correction không có approval/audit; không thể chạy dry run; hoặc không có cách khôi phục khi correction gây sai lệch mới. Ngoại lệ phải có người chấp nhận rủi ro đúng thẩm quyền, phạm vi, biện pháp giảm thiểu và thời hạn.

## 20. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn nguồn chuẩn theo nơi có dữ liệu mới nhất | Có thể ghi đè trạng thái có thẩm quyền bằng replica | Xác định source of truth theo domain và field |
| Đối soát trước watermark | Báo sai lệch giả do event đến muộn | Định nghĩa lateness window và freshness SLO |
| So sánh raw value không chuẩn hóa | Phát hiện mismatch giả do timezone/format/precision | Chuẩn hóa có quy tắc và giữ semantics |
| Chỉ so tổng số lượng | Hai tập có thể cùng count nhưng khác record | So sánh theo key và kiểm tra aggregate độc lập |
| Sửa trực tiếp read model | Sai lệch xuất hiện lại khi rebuild | Sửa source hoặc rebuild projection |
| Update/delete ledger lịch sử | Mất khả năng giải thích giao dịch | Dùng adjustment/reversal có liên kết |
| Không có dry run | Không biết phạm vi và side effect trước khi chạy | Tạo diff và expected row count |
| Người chạy tự phê duyệt | Thiếu kiểm soát độc lập | Separation of duties theo risk tier |
| Không có idempotency/checkpoint | Retry tạo side effect lặp hoặc chạy lại phần đã xong | Correction ID, batch ID và execution state bền vững |
| Audit log chứa dữ liệu nhạy cảm | Tăng nguy cơ lộ dữ liệu | Masking, secure reference và access control |
| Chỉ kiểm tra script exit code | Có thể bỏ sót invariant hoặc mismatch còn lại | Reconcile lần hai và xác minh nghiệp vụ |
| Job đối soát chạy quá nặng | Ảnh hưởng latency và pool của production | Snapshot/replica, batch limit và capacity test |

## 21. Tiêu chí hoàn thành quy trình

Quy trình reconciliation và correction có thể đưa ra ORR khi đáp ứng các điều kiện sau:

1. Source of truth và owner được xác định cho dữ liệu quan trọng.
2. Phạm vi, khóa đối chiếu, time window và watermark được ghi rõ.
3. Các loại mismatch và severity có định nghĩa nhất quán.
4. Có cách tạo snapshot/diff read-only và báo cáo dry run.
5. Correction plan nêu rõ expected result, impact, precondition và stop condition.
6. Approval và separation of duties phù hợp với mức rủi ro.
7. Thao tác sửa dùng domain rule, transaction/version check và idempotency khi cần.
8. Batch/checkpoint cho phép dừng, tiếp tục và xác định chính xác phần đã xử lý.
9. Rollback, compensation hoặc forward-fix được chọn theo semantics dữ liệu.
10. Audit trail ghi actor, approver, reason, before/after reference, evidence, version và result.
11. Dữ liệu nhạy cảm được giới hạn, che và lưu trữ theo policy.
12. Có reconciliation sau sửa để xác minh invariant và downstream state.
13. Dashboard, alert, exception owner và runbook đã được chuẩn bị.
14. Có bằng chứng diễn tập hoặc test trong môi trường phù hợp, bao gồm trường hợp dừng giữa batch và chạy lại.

Khi đối soát và sửa dữ liệu được chuẩn bị như một quy trình có kiểm soát, nhóm có thể phát hiện sai lệch, xác định đúng nguồn có thẩm quyền, sửa theo quy tắc nghiệp vụ và giải thích đầy đủ mọi thay đổi. Audit trail cùng bằng chứng xác minh giúp ORR đánh giá khả năng duy trì tính toàn vẹn dữ liệu trong production và xử lý an toàn sau sự cố.
