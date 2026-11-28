# Giao diện phát lại thông điệp (Replay interface)

Replay interface là giao diện API, công cụ vận hành hoặc chức năng quản trị cho phép chọn các thông điệp đã được lưu và yêu cầu hệ thống phát lại chúng để xử lý lần nữa. Chức năng này thường được dùng khi consumer gặp lỗi, một bản sửa cần áp dụng cho dữ liệu cũ, quy trình đồng bộ bị gián đoạn hoặc cần tái dựng trạng thái từ event history. Replay có thể là thao tác hợp lệ và cần thiết, nhưng nó cũng có thể kích hoạt lại side effect, phát lại dữ liệu đã lỗi thời, vượt qua quyền hiện tại hoặc làm tăng tải đột biến trên hệ thống tích hợp.

Cần phân biệt replay nghiệp vụ với replay attack. Replay nghiệp vụ là hành động có chủ đích, được cấp quyền và có phạm vi, nhằm xử lý lại message đã tồn tại. Replay attack là việc kẻ tấn công tái sử dụng request, token hoặc message hợp lệ đã thu thập trước đó để lặp lại một hành động trái phép hoặc không còn phù hợp. Một replay interface an toàn phải ngăn cả hai nhóm rủi ro: kiểm soát ai được yêu cầu phát lại và bảo đảm message được phát lại không tạo tác động sai, lặp hoặc vượt ranh giới dữ liệu.

Bề mặt tấn công của replay interface bao gồm endpoint/API, giao diện quản trị, quyền chọn nguồn và đích, bộ lọc message, khoảng thời gian, cursor hoặc offset, quyền truy cập archive và dead-letter queue (DLQ), cơ chế phê duyệt, worker thực thi, audit log và các consumer nhận message. Một lỗi ở giao diện có thể khiến hàng nghìn event được phát lại, làm gửi thông báo trùng, tạo lại đơn hàng, thực hiện lại giao dịch hoặc làm lộ dữ liệu giữa tenant.

Bài học này tập trung vào thiết kế và bảo vệ replay interface: xác thực người yêu cầu, phân quyền theo nguồn và phạm vi, xác minh tính toàn vẹn và nguồn gốc event, kiểm soát idempotency và thứ tự, giới hạn khối lượng, phê duyệt thao tác nhạy cảm, theo dõi và ứng phó sự cố.

## 1. Replay interface là gì?

Replay interface là điểm điều khiển cho phép một người dùng, service hoặc operator yêu cầu xử lý lại message đã được lưu. Tùy kiến trúc, nó có thể là:

- API quản trị để yêu cầu replay theo event ID, topic, queue hoặc khoảng thời gian.
- Giao diện vận hành để chọn message trong DLQ và đưa lại vào luồng xử lý.
- Công cụ re-drive để chuyển message từ archive hoặc quarantine sang destination.
- Chức năng reset offset hoặc cursor của consumer group.
- Quy trình rebuild projection từ event store.
- Job batch để tái phát các event thuộc một tenant hoặc business entity.
- Workflow có phê duyệt để phát lại message sau khi sửa lỗi consumer.

Replay interface thường điều khiển một worker hoặc orchestration service. Người dùng không nhất thiết kết nối trực tiếp tới broker; họ gửi yêu cầu, hệ thống xác minh quyền và tạo một replay run có trạng thái, phạm vi và bằng chứng.

### 1.1. Phân biệt replay, retry, redelivery và backfill

| Khái niệm | Ý nghĩa | Điểm kiểm soát chính |
|---|---|---|
| Retry | Producer hoặc client gửi lại sau lỗi tạm thời | Retry budget, event ID và backoff |
| Redelivery | Broker giao lại message chưa được acknowledge | Delivery count và consumer idempotency |
| Replay | Chủ động phát lại message đã lưu theo yêu cầu | Authorization, scope, approval và audit |
| Backfill | Xử lý dữ liệu lịch sử để bổ sung hoặc tái tạo kết quả | Data scope, version và throughput |
| Offset reset | Đưa vị trí đọc của consumer group về vị trí trước đó | Consumer group ownership và impact review |
| DLQ re-drive | Đưa message lỗi trở lại luồng xử lý | Poison message review và bounded retry |

Các khái niệm này có thể cùng xuất hiện trong một workflow nhưng không nên dùng thay thế cho nhau. Retry tự động có thể chạy trong code của producer; replay thường là hành động quản trị có phạm vi lớn hơn và cần kiểm soát riêng.

## 2. Vì sao replay interface mở rộng attack surface?

Replay có thể tái kích hoạt hành động vốn đã xảy ra. Khi message được phát lại, consumer có thể gửi email lần nữa, cập nhật trạng thái, tạo invoice, phát lệnh provisioning hoặc gọi API của đối tác.

Các rủi ro thường gặp:

- Người không có quyền có thể replay event của tenant hoặc hệ thống khác.
- Operator chọn nhầm destination hoặc khoảng thời gian quá rộng.
- Một event cũ được xử lý theo trạng thái hiện tại không tương thích.
- Consumer không idempotent tạo side effect trùng.
- Token hoặc chữ ký cũ được chấp nhận ngoài thời hạn dự kiến.
- Message bị sửa trong archive hoặc DLQ trước khi replay.
- Replay interface cho phép chọn URL, topic hoặc path tùy ý.
- Một yêu cầu replay lớn gây backlog, tăng chi phí hoặc làm sập consumer.
- DLQ chứa message độc hại được đưa trở lại production mà không được kiểm tra.
- Payload hoặc kết quả replay bị lộ qua UI, export hoặc log.
- Replay run không có audit nên không thể xác định ai đã phát lại message nào.
- Operator dùng chung tài khoản hoặc quyền quản trị quá rộng.

Một message từng hợp lệ không có nghĩa nó vẫn hợp lệ ở thời điểm replay. Policy, quyền của actor, trạng thái tài khoản, cấu hình giá và quy tắc nghiệp vụ có thể đã thay đổi.

## 3. Luồng replay và ranh giới tin cậy

Một luồng replay có kiểm soát thường gồm các bước:

~~~mermaid
flowchart TD
    O[Operator or authorized service] --> I[Replay API / admin UI]
    I --> A[Authenticate and authorize]
    A --> R[Create replay request]
    R --> P[Policy, scope and approval]
    P --> Q[Replay scheduler]
    Q --> S[Read immutable source]
    S --> V[Verify provenance, schema and integrity]
    V --> D[Replay worker]
    D --> B[Approved destination]
    B --> C[Consumer processing]
    Q --> L[Replay audit and status]
    V --> L
    D --> L
    L --> M[Monitoring and alerting]
~~~

Cần xác định rõ:

1. Ai được tạo replay request?
2. Ai được phê duyệt và ai được thực thi?
3. Nguồn dữ liệu được replay là archive, DLQ, event store hay broker retention?
4. Người yêu cầu được chọn event, tenant, topic và time range tới mức nào?
5. Ai xác minh event còn nguyên vẹn và có nguồn gốc đáng tin?
6. Destination có được cố định theo policy hay do caller truyền vào?
7. Consumer có idempotency và side-effect protection không?
8. Replay worker có giới hạn rate, concurrency và retry không?
9. Có thể dừng run và biết chính xác message nào đã phát lại không?
10. Audit có được lưu độc lập với hệ thống replay không?

Ranh giới quan trọng nằm giữa người yêu cầu, dịch vụ điều phối, kho lưu message, worker có quyền publish và consumer thực hiện side effect. Mỗi thành phần cần identity và quyền riêng.

## 4. Lập inventory replay interface

Tổ chức cần biết mọi điểm có thể yêu cầu hoặc thực thi replay, kể cả công cụ nội bộ, endpoint hỗ trợ và script vận hành.

Nguồn kiểm kê:

- API gateway và admin API catalog.
- Web console và internal operations portal.
- Broker management tool và DLQ console.
- Event store, archive và replay service.
- Consumer group management và offset reset tool.
- Batch job, workflow engine và scheduled task.
- CI/CD pipeline hoặc runbook có quyền re-drive.
- Service account và credential của replay worker.
- Audit log và control plane event.
- Support tool hoặc vendor integration có khả năng replay.

Trường inventory nên gồm:

| Trường | Nội dung |
|---|---|
| Interface ID | Mã định danh giao diện |
| Name / endpoint | Tên chức năng hoặc API path |
| Environment | Production, staging, test |
| Owner | Nhóm chịu trách nhiệm |
| Caller types | Operator, service hoặc support role |
| Authentication | SSO, workload identity, MFA hoặc mTLS |
| Authorization | Role, scope và policy |
| Source store | Broker, DLQ, archive hoặc event store |
| Allowed destination | Topic, queue hoặc consumer group |
| Replay modes | Event ID, range, cursor, DLQ, backfill |
| Max scope | Số event, thời gian và tenant |
| Approval | Điều kiện và người phê duyệt |
| Worker identity | Principal thực thi |
| Audit destination | Nơi lưu bằng chứng |
| Rate / concurrency | Giới hạn xử lý |
| Expiry / review | Ngày rà soát và thời hạn exception |

Inventory không nên chứa payload hoặc token. Ghi reference, policy và owner để có thể điều tra mà không tạo thêm bản sao dữ liệu.

## 5. Xác thực người yêu cầu replay

Replay interface cần xác định danh tính người hoặc workload khởi tạo yêu cầu. Không dùng một tài khoản quản trị dùng chung cho mọi operator.

Nguyên tắc:

- Dùng SSO hoặc identity provider được tổ chức phê duyệt.
- Yêu cầu MFA cho thao tác production có tác động cao.
- Dùng workload identity cho service-to-service request.
- Gắn request với principal cá nhân hoặc service cụ thể.
- Kiểm tra session, issuer, audience và expiry.
- Thu hồi session khi người dùng bị khóa hoặc rời nhóm.
- Không tin username hoặc role do client gửi trong request body.
- Ghi principal đã xác thực vào replay request và audit record.
- Bảo vệ phiên quản trị khỏi session fixation và CSRF.
- Với API, xác minh token và TLS; không dựa vào network location như danh tính.

Xác thực trả lời ai đang gọi interface. Nó không trả lời người đó có quyền replay message cụ thể hay không.

## 6. Phân quyền theo hành động và phạm vi

Replay thường là tập hợp nhiều hành động có mức tác động khác nhau. Không nên gộp tất cả thành một quyền quản trị.

Có thể tách:

- Quyền inspect: xem metadata và trạng thái.
- Quyền request: tạo yêu cầu replay.
- Quyền approve: phê duyệt yêu cầu.
- Quyền execute: khởi chạy run đã được phép.
- Quyền cancel: dừng run.
- Quyền export: xuất metadata hoặc bằng chứng.
- Quyền manage-policy: sửa giới hạn và policy.
- Quyền purge: xóa dữ liệu hoặc nguồn replay.

Quyền cần gắn với phạm vi:

- Environment và account.
- Tenant hoặc business domain.
- Source topic, queue, archive hoặc DLQ.
- Event type hoặc schema.
- Destination được phép.
- Time range và số lượng message.
- Loại side effect hoặc mức nhạy cảm.

Ví dụ, operator của hệ thống thông báo có thể replay event gửi email trong staging nhưng không được replay event thanh toán production. Quyền đọc metadata không mặc nhiên bao gồm quyền xem payload đầy đủ hoặc quyền thực thi replay.

## 7. Separation of duties và phê duyệt

Replay production có thể gây tác động lớn hoặc khó đảo ngược. Với thao tác vượt ngưỡng rủi ro, nên tách người yêu cầu, người phê duyệt và service thực thi.

Cơ chế có thể gồm:

- Người yêu cầu mô tả lý do, incident/ticket và phạm vi.
- Policy engine đánh giá source, destination, tenant, time range và volume.
- Approver xem preview, impact estimate và side-effect risk.
- Người phê duyệt khác với requester đối với thao tác nhạy cảm.
- Replay worker chỉ chạy khi request được phê duyệt và chưa hết hạn.
- Thay đổi scope sau phê duyệt phải tạo request mới.
- Emergency replay có thời hạn và hậu kiểm bắt buộc.
- Hủy approval khi policy hoặc source version thay đổi.

Không nên yêu cầu approval thủ công cho mọi replay nhỏ, nhưng cần threshold dựa trên tác động: số message, tenant, loại event, production side effect và khả năng rollback.

## 8. Thiết kế API replay an toàn

API nên nhận một yêu cầu có cấu trúc và phạm vi rõ ràng. Tránh endpoint cho phép caller truyền một lệnh shell, broker URL hoặc tên topic tùy ý.

Ví dụ request minh họa:

~~~json
{
  "source_id": "orders-archive-prod",
  "selection": {
    "mode": "event_ids",
    "ids": ["evt-1001", "evt-1002"]
  },
  "destination_id": "orders-recovery-approved",
  "reason": "INC-2026-042",
  "dry_run": true
}
~~~

API nên:

- Dùng identifier opaque đã đăng ký thay cho URL hoặc path tùy ý.
- Kiểm tra source và destination nằm trong allowlist.
- Xác thực quyền với từng tenant và event type.
- Giới hạn số ID, độ dài filter và time range.
- Từ chối field không được hỗ trợ thay vì âm thầm bỏ qua.
- Kiểm tra schema và type của mọi trường.
- Trả request ID, trạng thái và lý do từ chối rõ ràng.
- Không trả plaintext payload trong response mặc định.
- Không cho caller sửa requester identity hoặc approval status.
- Dùng idempotency key cho thao tác tạo request.

Dữ liệu đầu vào không được dùng trực tiếp để xây dựng truy vấn, filesystem path, broker destination hoặc URL. Dùng mapping phía server và parameterized query.

## 9. Chọn nguồn và destination

Replay source có thể là event archive, immutable event store, broker retention, DLQ hoặc snapshot. Destination có thể là topic gốc, recovery topic hoặc một consumer group chuyên dụng.

Rủi ro phát sinh khi source hoặc destination được chọn sai:

- Replay từ archive chứa event chưa được kiểm tra.
- Đưa message từ staging vào production.
- Đưa message của tenant A vào destination tenant B.
- Gửi message cũ tới consumer mới có semantics khác.
- Gửi lại event đã được xử lý thành công.
- Ghi đè dữ liệu bằng destination không đúng.
- Dùng destination do caller chỉ định để gửi tới luồng nhạy cảm.

Thiết kế nên:

- Đăng ký source và destination trong catalog.
- Liên kết mỗi source với owner, classification và retention.
- Định nghĩa destination hợp lệ theo event type và environment.
- Chặn cross-environment replay mặc định.
- Chặn cross-tenant replay trừ khi có policy cụ thể.
- Yêu cầu approval khi đổi destination.
- Kiểm tra compatibility giữa schema nguồn và consumer đích.
- Ghi lại source snapshot/version và destination thực tế.

Replay worker nên tự resolve destination từ policy đã phê duyệt. Không để request sửa destination sau khi đã được duyệt.

## 10. Chọn message: event ID, time range, cursor và filter

Replay interface có thể hỗ trợ nhiều cách chọn message. Mỗi cách có rủi ro và yêu cầu xác minh riêng.

| Selection mode | Rủi ro | Kiểm soát |
|---|---|---|
| Event ID | ID đoán được hoặc truy cập event ngoài tenant | Authorization trên từng event |
| Time range | Khoảng thời gian quá rộng | Max duration, count estimate và approval |
| Cursor / offset | Replay quá xa hoặc sai partition | Validate source, partition và retention |
| DLQ selection | Message lỗi hoặc độc hại | Quarantine review và schema validation |
| Entity ID | Có thể lộ dữ liệu entity khác | Ownership check và filter allowlist |
| Query/filter | Injection hoặc scan dữ liệu lớn | Query builder, allowlisted fields và quota |
| Full topic | Tác động cực lớn | Chỉ cho role đặc biệt, preview và approval mạnh |

Không chỉ kiểm tra quyền trên source store. Cần kiểm tra người yêu cầu có quyền với từng event hoặc tenant được chọn. Kết quả count estimate có thể thay đổi nếu dữ liệu tiếp tục đến; cần chốt snapshot hoặc cursor boundary để request có phạm vi xác định.

## 11. Bảo vệ khỏi replay attack

Replay attack xảy ra khi request hoặc message cũ được sử dụng lại để lặp hành động. Replay interface cần phân biệt message được phát lại theo quy trình có chủ đích với request bị phát lại bởi kẻ tấn công.

Các kiểm soát:

- Dùng nonce hoặc request ID duy nhất cho lệnh điều khiển có thể bị phát lại.
- Áp dụng timestamp và thời hạn cho replay authorization.
- Gắn idempotency key với requester, scope và request body đã chuẩn hóa.
- Lưu trạng thái request để từ chối lặp lại ngoài policy.
- Xác minh chữ ký hoặc MAC của message nếu event contract yêu cầu.
- Kiểm tra event ID, sequence và nguồn phát.
- Không chấp nhận token hết hạn hoặc token có audience sai.
- Dùng anti-CSRF cho giao diện web.
- Không để GET request gây side effect.
- Bảo vệ API khỏi request bị capture và gửi lại.

Nonce và idempotency key cần được lưu đủ lâu để bao phủ thời gian request có thể được tái sử dụng. Không dùng timestamp đơn lẻ làm bằng chứng chống replay nếu không có kiểm soát clock skew và state.

## 12. Tính toàn vẹn, nguồn gốc và tính mới của event

Message được lưu trong archive hoặc DLQ có thể bị sửa, thay thế hoặc gắn metadata sai trước khi replay. Một event cũ cũng có thể hợp lệ về chữ ký nhưng không còn phù hợp với trạng thái hiện tại.

Xác minh:

- Event ID và source identity.
- Event type và schema version.
- Hash hoặc signature theo event contract.
- Timestamp phát sinh và timestamp lưu.
- Sequence number hoặc aggregate version.
- Tenant và business entity.
- Provenance từ producer hoặc gateway đáng tin cậy.
- Trạng thái event đã bị revoke, supersede hoặc xử lý chưa.
- Event có nằm trong retention và legal hold hợp lệ không?

Nếu event được ký, cần xác minh canonical representation và key version. Không giả định một chữ ký hợp lệ chứng minh event vẫn được phép thực hiện hôm nay. Quyết định replay còn phải xét trạng thái nghiệp vụ và policy hiện hành.

## 13. Idempotency và side-effect protection

Replay có thể phát cùng một event nhiều lần. Nếu consumer gửi email, tạo invoice, thu tiền hoặc provision tài nguyên mỗi lần nhận, duplicate có thể gây hậu quả thực tế.

Thiết kế cần:

- Giữ event ID gốc qua replay.
- Thêm replay run ID riêng để truy vết lần phát lại.
- Dùng idempotency key ổn định cho side effect.
- Lưu trạng thái xử lý theo event ID và operation type.
- Phân biệt event đã xử lý, đang xử lý và được phép xử lý lại.
- Với side effect bên thứ ba, truyền idempotency key nếu API hỗ trợ.
- Xác định rõ khi nào cần reprocess logic và khi nào chỉ cần rebuild projection.
- Không tạo ID mới để né duplicate detection.
- Có quy trình reconciliation khi kết quả side effect không rõ.

Một số replay chỉ nhằm tái tạo read model hoặc cache, không nên kích hoạt lại email, thanh toán hoặc lệnh bên ngoài. Có thể dùng replay mode chỉ cập nhật projection hoặc một consumer recovery chuyên biệt.

## 14. Thời gian, thứ tự và trạng thái nghiệp vụ hiện tại

Event lịch sử có thể đến sai thứ tự so với event mới. Consumer có thể ghi đè trạng thái mới bằng dữ liệu cũ hoặc áp dụng một transition không còn hợp lệ.

Cần xác định:

- Ordering được bảo đảm theo aggregate, partition hay không có bảo đảm?
- Replay giữ thứ tự gốc hay sắp xếp lại?
- Consumer kiểm tra sequence/version trước khi áp dụng?
- Có thể replay một event giữa chuỗi event của entity không?
- Event sau đó đã được xử lý chưa?
- Business state hiện tại có cho phép transition cũ không?
- Timestamp nào được dùng: occurred time, published time hay replay time?
- Clock skew hoặc timestamp không tin cậy được xử lý thế nào?

Không ghi đè trạng thái mới bằng event cũ chỉ vì event được replay sau cùng. Consumer nên dùng version/sequence hoặc kiểm tra precondition. Với workflow phụ thuộc thứ tự, replay theo aggregate hoặc partition và kiểm tra gap trước khi chạy.

## 15. Replay metadata và giữ nguyên event gốc

Khi replay, giữ nguyên nội dung và identity của event gốc nếu contract yêu cầu; bổ sung metadata replay ở lớp envelope hoặc transport riêng.

Metadata có thể gồm:

- replay_run_id: định danh lần replay.
- replay_request_id: yêu cầu đã được phê duyệt.
- replay_requested_by: principal yêu cầu.
- replay_approved_by: principal phê duyệt.
- replay_started_at: thời điểm thực thi.
- original_event_id: event gốc.
- original_occurred_at: thời điểm nghiệp vụ gốc.
- replay_reason: mã incident/ticket hoặc lý do.
- replay_mode: projection rebuild, side-effect processing hoặc recovery.

Không ghi đè occurred_at thành thời điểm replay. Consumer cần phân biệt thời gian nghiệp vụ gốc với thời gian message được phát lại. Metadata replay phải được gắn bởi replay service đáng tin cậy, không nhận từ caller mà không xác minh.

## 16. DLQ, quarantine và message không đáng tin

DLQ thường chứa message không xử lý được sau một số lần thử. Lý do có thể là lỗi tạm thời, schema không tương thích, dữ liệu sai hoặc payload độc hại. Không nên replay mọi message trong DLQ theo cách hàng loạt.

Quy trình an toàn:

1. Xác định lý do message vào DLQ.
2. Kiểm tra source identity, event ID, schema và integrity.
3. Phân loại lỗi có thể sửa và lỗi cần từ chối.
4. Xác định message có chứa dữ liệu nhạy cảm hoặc payload bất thường không.
5. Kiểm tra phiên bản consumer và dependency.
6. Chỉ đưa message vào quarantine/recovery queue được phê duyệt.
7. Chạy test trên sample hoặc sandbox.
8. Giới hạn số message và tốc độ re-drive.
9. Theo dõi delivery count và vòng lặp quay lại DLQ.
10. Ghi kết quả và quyết định xử lý từng nhóm.

Poison message có thể tiếp tục làm consumer crash hoặc tạo vòng lặp retry. Cần giới hạn số lần replay và có cơ chế cách ly vĩnh viễn hoặc manual review.

## 17. Replay theo tenant và data boundary

Replay interface cần bảo đảm người yêu cầu chỉ thao tác trên dữ liệu thuộc phạm vi của họ. Một operator có quyền với tenant A không được chọn event hoặc archive của tenant B bằng cách thay ID.

Kiểm soát:

- Lấy tenant scope từ identity và policy server-side.
- Kiểm tra quyền trên từng event hoặc partition.
- Không tin tenant ID trong filter hoặc payload.
- Giới hạn source, destination và archive theo tenant.
- Tách approval cho cross-tenant hoặc cross-region replay.
- Bảo vệ export, preview và error detail khỏi lộ payload tenant khác.
- Ghi tenant reference trong audit mà không ghi dữ liệu thừa.
- Kiểm thử truy cập chéo bằng principal test.
- Có playbook khi replay nhầm tenant.

Với shared topic, chỉ kiểm tra tên topic là chưa đủ. Replay service cần lọc và xác minh tenant dựa trên metadata đáng tin cậy và authorization của caller.

## 18. Replay production và giới hạn tác động

Replay production cần được xem như một thay đổi vận hành có thể tạo side effect. Trước khi thực thi, hệ thống nên cung cấp preview về phạm vi và tác động dự kiến.

Preview nên hiển thị:

- Source và destination.
- Tenant, event type và schema version.
- Khoảng thời gian hoặc danh sách event ID.
- Số message dự kiến và payload size tổng.
- Consumer hoặc workflow có thể nhận message.
- Side effect có thể xảy ra.
- Tình trạng idempotency.
- Rate, concurrency và thời lượng dự kiến.
- Các event đã xử lý hoặc bị supersede nếu có thể xác định.
- Approval và rollback/compensation plan.

Dùng dry-run để kiểm tra scope, policy và số lượng mà không publish message. Dry-run không chứng minh consumer sẽ xử lý thành công; nó chỉ xác minh các điều kiện có thể đánh giá trước khi thực thi.

## 19. Rate limit, concurrency và backpressure

Replay có thể phát message nhanh hơn tốc độ consumer xử lý. Một đợt replay lớn có thể tạo backlog, tăng độ trễ, vượt quota hoặc làm gián đoạn dịch vụ đang hoạt động.

Cần giới hạn:

- Số event tối đa mỗi request.
- Tổng số event mỗi replay run.
- Message/second theo producer, tenant và destination.
- Số worker đồng thời.
- Batch size và byte size.
- In-flight message và acknowledgement timeout.
- Tổng thời gian run.
- Số retry cho message lỗi.
- Budget theo environment hoặc business domain.

Hỗ trợ pause, resume và cancel có kiểm soát. Backpressure cần dựa trên consumer lag, broker health và downstream capacity. Không tự động tăng tốc replay khi backlog tăng mà chưa xác định nguyên nhân.

## 20. Retry, resume và tính nhất quán của replay run

Replay run có thể bị gián đoạn do worker crash, broker timeout hoặc operator cancel. Resume không nên phát lại mù quáng mọi message từ đầu.

Replay service nên lưu:

- Replay run ID và request ID.
- Source snapshot hoặc selection boundary.
- Danh sách hoặc cursor đã xử lý.
- Event ID và kết quả publish.
- Retry count và lỗi cuối.
- Destination và policy version.
- Thời điểm bắt đầu, pause, resume và kết thúc.
- Principal tạo, phê duyệt và thao tác điều khiển.
- Trạng thái partial success.

Khi resume, dùng checkpoint và idempotency để tránh gửi trùng. Nếu không xác định được message đã publish trước timeout, cần đối soát broker hoặc event ID trước khi thử lại. Không coi timeout là bằng chứng message chưa được nhận.

## 21. Kiểm soát dữ liệu và quyền xem payload

Replay interface có thể cho operator xem message trước khi replay. Payload có thể chứa thông tin cá nhân, dữ liệu thanh toán, token hoặc nội dung bí mật.

Nguyên tắc:

- Mặc định chỉ hiển thị metadata và preview đã redacted.
- Tách quyền xem payload khỏi quyền replay.
- Không hiển thị secret hoặc credential trong UI.
- Mask field theo data classification.
- Giới hạn export và copy.
- Ghi audit khi xem payload đầy đủ.
- Hạn chế thời gian lưu preview trong browser/cache.
- Không đưa payload vào URL, analytics hoặc frontend error telemetry.
- Áp dụng retention và access policy cho replay report.
- Dùng synthetic sample trong môi trường test.

Không nên tải toàn bộ archive về máy operator để chọn message. Dùng server-side query có giới hạn và trả về metadata tối thiểu.

## 22. Audit và bằng chứng replay

Mỗi replay request và run cần có hồ sơ có thể truy vết. Audit phải đủ để tái dựng ai đã yêu cầu, ai duyệt, phạm vi nào được chọn và những message nào thực sự được phát.

Trường audit nên gồm:

| Trường | Mục đích |
|---|---|
| Request ID | Định danh yêu cầu |
| Replay run ID | Định danh lần thực thi |
| Requester | Principal tạo yêu cầu |
| Approver | Principal phê duyệt |
| Executor | Workload identity của worker |
| Reason / ticket | Lý do nghiệp vụ |
| Source / destination | Nơi đọc và nơi phát |
| Selection | Event IDs, cursor hoặc time range |
| Tenant scope | Phạm vi dữ liệu |
| Policy version | Policy được đánh giá |
| Approval timestamp | Thời điểm duyệt |
| Start/end time | Thời gian thực thi |
| Counts | Selected, published, skipped, failed |
| Event references | ID để đối soát, không phải payload |
| Status | Completed, partial, cancelled hoặc failed |

Audit log nên được gửi tới nơi lưu trữ độc lập, có quyền ghi/đọc/xóa tách biệt. Không cho replay operator xóa hoặc sửa bằng chứng về run của chính họ.

## 23. Monitoring và phát hiện bất thường

Theo dõi cả yêu cầu replay lẫn hành vi worker và downstream.

Tín hiệu cần theo dõi:

- Replay request mới từ principal hoặc vị trí bất thường.
- Request có time range hoặc volume vượt baseline.
- Destination hoặc tenant không thường dùng.
- Nhiều request bị deny hoặc approval thất bại.
- Replay run kéo dài hoặc vượt giới hạn.
- Tăng publish rate, broker lag hoặc consumer error.
- Event duplicate hoặc side effect lặp.
- Message quay lại DLQ sau replay.
- Worker truy cập source/destination ngoài allowlist.
- Thay đổi replay policy, rate limit hoặc approval threshold.
- Audit log ngừng gửi.
- Replay request không có ticket hoặc reason hợp lệ.

Cảnh báo cần liên kết với owner và playbook. Có thể tự động pause run khi vượt ngưỡng, nhưng phải giữ checkpoint và audit để operator xác định trạng thái.

## 24. Kiểm thử replay interface có phạm vi

Kiểm thử nên dùng source, destination và event giả lập trong môi trường được phê duyệt. Không replay event production có thể kích hoạt side effect thật chỉ để kiểm tra quyền.

### 24.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Authentication | Gọi API không có token hoặc token sai audience | Bị từ chối |
| Role separation | Requester tự approve khi policy yêu cầu separation | Bị từ chối |
| Source scope | Chọn archive ngoài quyền | Bị từ chối |
| Destination scope | Chọn topic không allowlist | Bị từ chối |
| Tenant isolation | Dùng event ID thuộc tenant khác | Không tiết lộ payload, bị từ chối |
| Time range | Chọn khoảng thời gian vượt max | Bị từ chối hoặc yêu cầu approval |
| Duplicate request | Gửi lại cùng idempotency key | Không tạo run trùng |
| Expired approval | Thực thi sau khi approval hết hạn | Bị từ chối |
| Event integrity | Replay fixture bị sửa hoặc sai chữ ký | Bị quarantine |
| Idempotency | Replay event đã xử lý trong sandbox | Không lặp side effect |
| Ordering | Replay event sai sequence | Consumer từ chối hoặc cách ly |
| DLQ | Re-drive poison message fixture | Giới hạn retry, không loop vô hạn |
| Rate limit | Replay vượt quota test | Pause hoặc reject có kiểm soát |
| Resume | Ngắt worker giữa run rồi resume | Checkpoint ngăn duplicate ngoài policy |
| Audit | Request, approve, execute, cancel | Đủ principal, scope và count |
| Payload privacy | Xem preview và export | Redaction theo role |
| Cancel | Hủy run đang chạy | Dừng theo checkpoint và ghi trạng thái |

### 24.2. Phương pháp

- Dùng test archive, DLQ và destination riêng.
- Dùng event fixture không chứa dữ liệu khách hàng.
- Dùng principal requester, approver và worker riêng.
- Kiểm tra policy bằng simulator hoặc dry-run nếu có.
- Dùng payload và event ID giả lập.
- Giới hạn volume và concurrency.
- Ghi request ID, run ID, policy version và kết quả.
- Xác minh audit và redaction.
- Dọn fixture và credential sau test.

### 24.3. Giới hạn an toàn

- Không replay toàn topic production nếu chưa có approval cụ thể.
- Không chọn destination có thể thực hiện thanh toán hoặc provisioning thật.
- Không thử bỏ qua approval trên hệ thống production.
- Không export payload nhạy cảm.
- Không xóa archive, DLQ hoặc audit log trong kiểm thử.
- Dừng khi phát hiện message tới consumer ngoài phạm vi.

## 25. Ứng phó khi replay bị lạm dụng

Khi phát hiện replay không được phép, sai scope hoặc gây side effect lặp:

1. Ghi nhận request ID, replay run ID và thời điểm.
2. Pause hoặc cancel run theo playbook nếu còn khả năng kiểm soát.
3. Xác định requester, approver, worker identity và session.
4. Xác định source, destination, tenant, event range và số lượng đã phát.
5. Thu hồi session/token hoặc quyền replay bị lạm dụng.
6. Giữ audit log, checkpoint và broker evidence.
7. Xác định consumer đã nhận event và side effect đã xảy ra.
8. Dùng idempotency/reconciliation để tránh hoặc sửa tác động trùng.
9. Kiểm tra event integrity, source archive và replay policy.
10. Xác định liệu payload hoặc dữ liệu tenant có bị lộ.
11. Khôi phục policy, credential và destination allowlist.
12. Kiểm tra các replay run liên quan trong cùng khoảng thời gian.
13. Bổ sung test và theo dõi sau khi khôi phục.

Không xóa run hoặc message để che dấu sự cố. Nếu replay đã kích hoạt giao dịch, thông báo hoặc thay đổi dữ liệu, cần phối hợp owner nghiệp vụ để thực hiện quy trình compensation và đối soát.

## 26. Sai lầm thường gặp

**Coi replay như retry thông thường.** Replay thường có phạm vi và side effect lớn hơn. Dùng authorization, preview và audit riêng.

**Chỉ kiểm tra quyền trên topic.** Người gọi có thể replay event của tenant khác. Kiểm tra quyền trên từng event hoặc phạm vi dữ liệu.

**Cho caller chọn destination tùy ý.** Message có thể đi vào luồng nhạy cảm. Dùng destination catalog và policy server-side.

**Replay event cũ theo trạng thái nghiệp vụ cũ.** Quyền hoặc trạng thái có thể đã đổi. Kiểm tra precondition hiện tại và event version.

**Tạo event ID mới khi replay.** Duplicate detection không còn nhận ra event gốc. Giữ event ID và thêm replay run ID.

**Dùng replay để kích hoạt lại mọi side effect.** Email, payment hoặc provisioning có thể lặp. Tách projection rebuild khỏi side-effect processing.

**Tin dry-run bảo đảm run thật an toàn.** Dữ liệu và tải có thể thay đổi sau preview. Chốt snapshot, giới hạn scope và kiểm tra lại trước execute.

**Replay toàn bộ DLQ.** Poison message có thể quay lại vòng lỗi. Phân loại và re-drive theo nhóm nhỏ.

**Không giới hạn tốc độ.** Replay có thể làm consumer quá tải. Dùng quota, concurrency và backpressure.

**Resume từ đầu sau worker crash.** Message đã publish có thể bị gửi lại. Dùng checkpoint và đối soát event ID.

**Hiển thị payload đầy đủ cho mọi operator.** Replay UI trở thành nơi rò rỉ dữ liệu. Tách quyền xem payload và redaction.

**Không lưu audit độc lập.** Người có quyền replay có thể xóa bằng chứng. Tách quyền và lưu log ở hệ thống độc lập.

## 27. Checklist rà soát replay interface

- [ ] Đã kiểm kê API, UI, tool, script và worker có khả năng replay.
- [ ] Requester được xác thực bằng identity riêng, có MFA cho thao tác nhạy cảm.
- [ ] Quyền inspect, request, approve, execute, cancel, export và purge được tách.
- [ ] Quyền replay giới hạn theo environment, tenant, source, destination và event type.
- [ ] Source và destination được resolve từ catalog allowlist.
- [ ] Event selection có giới hạn ID, time range, cursor và filter.
- [ ] Replay request có reason, request ID và idempotency key.
- [ ] Approval tách requester khỏi approver khi policy yêu cầu.
- [ ] Approval có expiry và scope không thể bị sửa sau khi duyệt.
- [ ] Event integrity, provenance, schema và sequence được xác minh.
- [ ] Event ID gốc được giữ và replay run ID được bổ sung.
- [ ] Consumer có idempotency và side-effect protection.
- [ ] Replay mode phân biệt projection rebuild với side-effect processing.
- [ ] DLQ message được phân loại trước khi re-drive.
- [ ] Rate, volume, concurrency và duration có giới hạn.
- [ ] Worker hỗ trợ pause, resume, cancel và checkpoint.
- [ ] Payload preview được redacted và tách quyền xem.
- [ ] Audit lưu requester, approver, executor, scope, count và kết quả.
- [ ] Monitoring phát hiện volume, destination và principal bất thường.
- [ ] Có kiểm thử tenant isolation, duplicate, ordering, approval và resume.
- [ ] Có playbook containment, reconciliation và compensation.

## 28. Đầu ra cần có

Một hoạt động rà soát replay interface nên tạo ra:

1. **Replay interface inventory:** API/UI/tool, owner, caller, authentication và environment.
2. **Replay permission matrix:** action, principal, source, destination, tenant và scope.
3. **Replay workflow diagram:** request, policy, approval, scheduler, source, worker và consumer.
4. **Source/destination catalog:** store, topic, queue, archive, DLQ và compatibility rule.
5. **Selection policy:** event ID, time range, cursor, filter, max count và snapshot boundary.
6. **Approval standard:** threshold, separation of duties, expiry và emergency procedure.
7. **Integrity and provenance policy:** signature/hash, schema, event ID, sequence và freshness.
8. **Idempotency standard:** original event ID, replay run ID, side-effect handling và reconciliation.
9. **Rate and recovery profile:** quota, concurrency, checkpoint, pause, resume và cancel.
10. **Data access policy:** payload redaction, export, retention và audit.
11. **Monitoring plan:** replay volume, duplicate, lag, DLQ recurrence và policy change.
12. **Test evidence:** principal, request/run ID, fixture, policy version và kết quả.
13. **Incident playbook:** contain, revoke, determine downstream impact và compensate.
14. **Exception register:** full-range replay, cross-tenant operation, legacy consumer và deadline khắc phục.

Các đầu ra cần liên kết replay request với principal, approval, source, destination, event selection, worker và consumer. Khi cần phát lại dữ liệu sau sự cố, operator có thể chứng minh phạm vi nào đã được phê duyệt, message nào đã phát, tác động nào đã xảy ra và cách đối soát.

Replay interface là quyền điều khiển có thể tái kích hoạt nhiều hành động trong hệ thống tích hợp. Khi danh tính và phạm vi được kiểm soát, event được xác minh, idempotency và thứ tự được bảo vệ, thao tác lớn cần phê duyệt, tốc độ có giới hạn và audit được lưu độc lập, tổ chức có thể phục hồi luồng message mà không mở ra đường lạm dụng replay hoặc tạo side effect ngoài dự kiến.

