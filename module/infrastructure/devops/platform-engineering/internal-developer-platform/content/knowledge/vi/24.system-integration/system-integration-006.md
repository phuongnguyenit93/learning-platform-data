# Chống xử lý trùng và xác minh tính xác thực của sự kiện nhận vào

## Sự kiện đến nhiều lần không được tạo ra nhiều tác động

Internal Developer Platform (IDP) thường nhận sự kiện từ nhiều hệ thống bên ngoài và bên trong: Git provider gửi webhook khi pull request thay đổi, CI gửi build result, artifact registry thông báo image được publish, hệ thống identity gửi membership update, cloud provider gửi event tài nguyên và workflow engine phát trạng thái provisioning. Các sự kiện này kích hoạt hành động tự động như tạo workspace, chạy pipeline, cấp quyền, triển khai hoặc thu hồi tài nguyên.

Trong hệ thống phân tán, một sự kiện có thể được gửi nhiều lần. Sender có thể không nhận được phản hồi do timeout dù receiver đã xử lý xong; queue có thể redeliver message; người dùng có thể retry request; hai worker có thể nhận cùng một event gần như đồng thời. Vì vậy, receiver phải được thiết kế để xử lý lặp an toàn.

Bên cạnh việc chống xử lý trùng, receiver cần xác minh sự kiện thực sự đến từ nguồn được tin cậy và nội dung không bị thay đổi trên đường truyền. Một webhook giả mạo có thể kích hoạt pipeline, cấp quyền hoặc triển khai artifact ngoài ý muốn. Một webhook hợp lệ nhưng bị phát lại nhiều lần cũng có thể gây ra side effect lặp nếu hệ thống không có replay protection và idempotency.

Hai nhóm kiểm soát này giải quyết hai câu hỏi khác nhau:

- **Authenticity và integrity**: sự kiện có đến từ sender được tin cậy và nội dung có toàn vẹn không?
- **Idempotency và deduplication**: nếu cùng một sự kiện được nhận nhiều lần, hệ thống có tránh lặp lại tác động không?

Trong IDP, cần kết hợp xác minh chữ ký hoặc danh tính kết nối, chống replay, kiểm tra schema và quyền, lưu receipt bền vững, xử lý idempotent và ghi audit. Chỉ khi các bước này hoàn tất, sự kiện mới được phép kích hoạt workflow có tác động tới tài nguyên.

## Phân biệt event delivery, event identity và business operation

Một hệ thống nhận sự kiện cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Delivery attempt | Một lần sender hoặc broker chuyển sự kiện tới receiver | Webhook attempt lần 2 sau timeout |
| Event identity | Định danh logic của sự kiện trong hệ thống nguồn | event ID của pull request update |
| Business operation | Tác động nghiệp vụ mà Platform cần thực hiện | Tạo preview environment cho commit |

Một event có thể có nhiều delivery attempt. Một event có thể kích hoạt một business operation hoặc nhiều bước trong một workflow. Một business operation cũng có thể được yêu cầu từ nhiều event khác nhau.

Ví dụ, Git provider gửi event pull request opened, sau đó gửi pull request synchronize khi commit mới được push. Hai event có ID khác nhau nhưng có thể cùng cập nhật một preview environment. Ngược lại, cùng một event ID được retry nhiều lần chỉ nên được ghi nhận là một event logic.

### Event ID không thay thế idempotency key cho mọi thao tác

Event ID là định danh do sender cung cấp hoặc do receiver tạo sau khi xác thực. Idempotency key xác định phạm vi của một yêu cầu nghiệp vụ sao cho các lần retry tương đương không tạo nhiều tác động.

Ví dụ:

- Event ID: `evt-7f31`.
- Idempotency key: `tenant-commerce:preview:repo-42:pr-184`.
- Business operation ID: `op-preview-9921`.

Event ID giúp phát hiện cùng một event được giao lại. Idempotency key giúp ngăn tạo hai preview environment cho cùng một PR và commit trong cùng một scope, kể cả khi sender phát ra hai event khác ID nhưng cùng biểu diễn một yêu cầu nghiệp vụ.

Không nên dùng một khóa duy nhất cho mọi lớp. Hãy xác định rõ khóa nào phục vụ delivery deduplication, khóa nào phục vụ business idempotency và thời gian lưu của từng khóa.

### Exactly-once processing là mục tiêu ở cấp tác động

Nhiều message broker hỗ trợ at-least-once delivery: message có thể được giao lại cho tới khi consumer xác nhận. Một số hệ thống có cơ chế exactly-once trong phạm vi nhất định, nhưng điều đó không tự bảo đảm một side effect bên ngoài chỉ xảy ra một lần.

Ví dụ, consumer có thể commit offset thành công nhưng API cloud timeout sau khi đã tạo resource. Khi retry, consumer không biết resource đã được tạo hay chưa. Do đó, cần thiết kế business operation có idempotency, lưu trạng thái và đối chiếu với hệ thống đích.

Thay vì hứa hẹn exactly-once end-to-end, hãy xây dựng:

- Delivery có retry và acknowledgement rõ ràng.
- Event receipt bền vững.
- Deduplication có ràng buộc duy nhất.
- Business operation idempotent.
- Reconciliation để xác minh trạng thái thực tế.

## Xác minh nguồn gửi và tính toàn vẹn của sự kiện

### Xác minh chữ ký webhook

Webhook thường gửi một chữ ký hoặc message authentication code (MAC) được tạo từ secret dùng chung. Receiver tính lại chữ ký trên đúng payload và so sánh với giá trị sender gửi.

Với HMAC-SHA256, quy trình khái quát:

1. Nhận raw HTTP request body và header chữ ký.
2. Lấy secret tương ứng với webhook endpoint hoặc sender.
3. Tính HMAC-SHA256 trên đúng byte của raw body theo quy ước provider.
4. Parse chữ ký từ header theo định dạng provider.
5. So sánh chữ ký bằng hàm constant-time.
6. Chỉ tiếp tục parse và xử lý event nếu xác minh thành công.

Ví dụ pseudocode:

~~~text
rawBody = request.readRawBody()
providedSignature = request.header("X-Webhook-Signature")

expectedSignature = HMAC_SHA256(webhookSecret, rawBody)

if not constantTimeEqual(expectedSignature, parse(providedSignature)):
    rejectRequest(401)
else:
    continueToValidation(rawBody)
~~~

Đây là pseudocode minh họa. Header, chuỗi ký, encoding và thuật toán phụ thuộc nhà cung cấp. Một số provider ký raw body; một số ký timestamp kết hợp body; một số dùng asymmetric signature. Phải làm theo đặc tả chính thức của sender.

### Phải xác minh trên raw body

Nếu sender ký byte gốc của request body, receiver phải tính chữ ký trên chính các byte đó. Parse JSON rồi serialize lại có thể làm thay đổi khoảng trắng, thứ tự field, escape sequence hoặc cách biểu diễn số, khiến chữ ký không còn khớp.

Vì vậy:

- Đọc raw body trước khi JSON parser biến đổi nội dung.
- Giới hạn kích thước body.
- Tính chữ ký trên byte theo đặc tả.
- Chỉ parse JSON sau khi chữ ký hợp lệ.
- Không tự chuẩn hóa payload trước bước xác minh nếu provider không yêu cầu.

Nếu framework tự động parse body trước middleware xác minh, cần cấu hình raw-body capture hoặc đặt middleware ở đúng vị trí.

### So sánh chữ ký constant-time

Không nên so sánh chữ ký bằng phép so sánh chuỗi thông thường nếu thời gian thực thi phụ thuộc vị trí byte đầu tiên khác nhau. Dùng thư viện crypto có hàm constant-time comparison để giảm nguy cơ timing side channel.

Receiver cũng cần xác thực định dạng chữ ký, độ dài, encoding và key ID. Nếu header thiếu, sai định dạng hoặc có nhiều chữ ký không được hỗ trợ, request phải bị từ chối theo chính sách.

### Xoay vòng webhook secret

Secret webhook cần có vòng đời:

- Tạo secret với entropy đủ mạnh.
- Lưu trong secret manager.
- Chỉ cấp cho sender và receiver cần thiết.
- Không ghi secret vào log hoặc trả về trong API.
- Hỗ trợ rotation có khoảng chuyển tiếp nếu provider hỗ trợ nhiều secret.
- Thu hồi secret cũ sau khi xác nhận sender đã chuyển.
- Audit thao tác tạo, đọc, rotate và revoke.

Không nên dùng cùng một webhook secret cho nhiều integration không liên quan. Secret riêng theo sender hoặc endpoint giúp giới hạn blast radius khi một credential bị lộ.

### Xác minh danh tính qua TLS, mTLS hoặc OAuth

Không phải mọi integration đều dùng HMAC. Một số nguồn gửi event qua API được bảo vệ bằng OAuth 2.0 client credentials, mTLS hoặc chữ ký bất đối xứng.

Các phương thức có thể kết hợp:

- TLS để bảo vệ kênh truyền và xác minh certificate của server.
- mTLS để xác thực certificate của client.
- OAuth access token để xác định client và scope được phép gọi API.
- HMAC hoặc digital signature để xác minh tính toàn vẹn của payload.
- Network allowlist như một lớp giảm bề mặt truy cập, không thay thế xác thực mật mã.

Nếu dùng OAuth, cần xác minh issuer, audience, expiry, signature và scope. Nếu dùng mTLS, cần kiểm tra certificate chain, validity, revocation policy và mapping certificate identity tới integration record.

Không nên coi IP allowlist là bằng chứng duy nhất về nguồn gốc. IP có thể thay đổi, bị chia sẻ qua proxy hoặc không phản ánh chính xác workload gửi request.

## Chống replay attack

### Vì sao chữ ký hợp lệ vẫn có thể bị phát lại?

Một chữ ký hợp lệ chứng minh payload được tạo bởi bên có secret hoặc private key tương ứng và không bị sửa đổi. Tuy nhiên, kẻ tấn công có thể lấy một request hợp lệ rồi gửi lại nguyên vẹn. Nếu receiver không kiểm tra freshness hoặc event identity, request cũ vẫn có thể kích hoạt hành động.

Replay có thể gây:

- Tạo nhiều workspace hoặc resource.
- Gửi lặp một lệnh deploy hoặc rollback.
- Cấp lại entitlement đã hết hạn.
- Lặp thao tác rotate hoặc revoke.
- Ghi nhận trạng thái cũ đè lên trạng thái mới.
- Kích hoạt workflow tốn chi phí nhiều lần.

### Timestamp và cửa sổ thời gian

Nếu provider ký timestamp cùng payload, receiver có thể kiểm tra timestamp nằm trong một cửa sổ cho phép, ví dụ vài phút tùy đặc tả và độ lệch đồng hồ. Request quá cũ hoặc timestamp ở tương lai vượt ngưỡng cần bị từ chối.

Timestamp chỉ giúp giới hạn thời gian replay; nó không ngăn replay nhiều lần trong cùng cửa sổ. Cần kết hợp timestamp với nonce, event ID hoặc replay cache.

Receiver cần đồng bộ thời gian, thường dùng NTP hoặc cơ chế time synchronization của nền tảng. Nên ghi nhận clock skew và có ngưỡng phù hợp, tránh cửa sổ quá rộng làm giảm hiệu quả chống replay.

### Nonce hoặc event ID duy nhất

Nonce là giá trị duy nhất cho một lần gửi. Sender đưa nonce vào nội dung được ký; receiver lưu nonce đã dùng và từ chối lần xuất hiện tiếp theo trong thời hạn hợp lệ.

Nếu provider cung cấp event ID ổn định, receiver có thể dùng event ID làm replay key. Cần lưu key theo sender/integration để tránh hai sender khác nhau có cùng ID gây xung đột.

Ví dụ replay key:

~~~text
replayKey = integrationId + ":" + providerEventId
~~~

Kho replay key cần có TTL ít nhất bằng cửa sổ retry/replay mà hệ thống muốn bảo vệ. Với thao tác nhạy cảm hoặc event có thể được gửi lại sau thời gian dài, cần retention dài hơn hoặc dựa trên business operation state.

### Timestamp, nonce và idempotency bổ trợ nhau

Ba cơ chế giải quyết các vấn đề khác nhau:

| Cơ chế | Mục đích | Giới hạn |
|---|---|---|
| Timestamp | Giới hạn tuổi của request | Không ngăn nhiều lần gửi trong cửa sổ |
| Nonce/event ID | Phát hiện cùng một delivery/event bị gửi lại | Không ngăn event mới biểu diễn cùng một business action |
| Idempotency key | Ngăn lặp tác động nghiệp vụ | Cần định nghĩa scope và lưu trạng thái đủ lâu |

Một webhook có chữ ký hợp lệ, timestamp mới và event ID chưa từng thấy vẫn có thể biểu diễn một hành động nghiệp vụ đã được thực hiện bởi event khác. Vì vậy, receiver cần cả dedup event lẫn idempotency ở lớp business.

## Thiết kế idempotency key và deduplication

### Chọn khóa theo phạm vi nghiệp vụ

Idempotency key cần đại diện cho một thao tác logic. Cấu trúc có thể gồm:

- Integration hoặc sender ID.
- Tenant ID.
- Event type hoặc operation type.
- Business object ID.
- Version/sequence hoặc change revision nếu cần.

Ví dụ:

~~~text
tenant-commerce:preview:repository-42:pull-request-184
~~~

Nếu mục tiêu là tạo một preview environment cho mỗi pull request, khóa có thể không cần commit SHA; event synchronize sau đó sẽ cập nhật preview hiện có. Nếu mục tiêu là tạo một preview độc lập cho từng commit, khóa phải bao gồm commit SHA.

Định nghĩa sai key có thể tạo hai kiểu lỗi:

- **Key quá rộng**: hai thao tác hợp lệ bị coi là trùng và một thao tác bị bỏ qua.
- **Key quá hẹp**: retry hoặc event tương đương có key khác nhau, dẫn tới side effect lặp.

Hãy viết rõ invariant nghiệp vụ trước khi chọn key.

### Lưu dedup record bền vững

Không nên chỉ dùng bộ nhớ của một process hoặc cache local làm nguồn sự thật cho deduplication. Khi service restart hoặc request đến instance khác, bản ghi đã xử lý sẽ biến mất.

Một bảng inbox/dedup có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| integration_id | Nguồn gửi đã xác thực |
| event_id | ID event từ provider |
| idempotency_key | Khóa business operation |
| payload_hash | Hash payload đã xác minh, dùng phát hiện cùng ID nhưng nội dung khác |
| received_at | Thời điểm nhận |
| status | RECEIVED, PROCESSING, PROCESSED, FAILED hoặc QUARANTINED |
| attempt_count | Số lần thử xử lý |
| operation_id | Business operation được liên kết |
| completed_at | Thời điểm hoàn tất |

Nên có unique constraint phù hợp, chẳng hạn unique theo integration_id và event_id; business idempotency có thể có unique constraint riêng theo tenant và idempotency_key. Constraint ở database giúp xử lý race condition khi hai worker cùng insert.

### Xử lý cùng event ID nhưng payload khác nhau

Nếu cùng integration và event ID nhưng payload hash khác, không nên coi đó là duplicate bình thường. Đây có thể là lỗi sender, bug serialization hoặc dấu hiệu giả mạo.

Hành vi nên là:

1. Giữ nguyên receipt đầu tiên đã xác minh.
2. Ghi nhận lần nhận có nội dung khác.
3. Không chạy side effect từ payload mới.
4. Đưa vào security/operations review hoặc quarantine.
5. Ghi audit với integration, event ID và hai hash, không cần lưu secret.

Không ghi đè payload gốc bằng nội dung mới vì sẽ phá vỡ khả năng điều tra.

### Trạng thái dedup cần phân biệt

Một event đã được nhận không có nghĩa đã xử lý thành công. Cần phân biệt:

- RECEIVED: xác thực và lưu receipt thành công.
- PROCESSING: worker đang xử lý.
- PROCESSED: business operation hoàn tất hoặc đã được xác nhận.
- RETRYABLE_FAILED: lỗi tạm thời, có thể thử lại.
- PERMANENT_FAILED: lỗi không thể tự retry.
- QUARANTINED: event bị giữ lại để kiểm tra.

Nếu duplicate đến khi event gốc đang PROCESSING, receiver nên trả acknowledgement phù hợp và để worker hiện tại tiếp tục. Không nên khởi chạy một workflow song song chỉ vì request HTTP retry.

Nếu event đã PROCESSED, receiver có thể trả success/accepted theo contract của provider mà không lặp side effect. Nếu event gốc FAILED, hành vi phụ thuộc loại lỗi và retry policy.

## Xử lý đồng thời và transaction

### Race condition khi hai worker nhận cùng event

Hai request có thể tới hai instance cùng lúc. Cả hai cùng kiểm tra “chưa có record” rồi cùng bắt đầu xử lý. Một câu lệnh SELECT trước INSERT không đủ bảo vệ.

Các cách kiểm soát:

- Unique constraint ở database.
- Atomic insert-if-absent hoặc upsert có điều kiện.
- Transaction để tạo receipt và operation record.
- Row lock hoặc lease khi cần điều phối xử lý.
- Compare-and-swap/version check cho trạng thái chuyển tiếp.

Ví dụ logic:

~~~sql
INSERT INTO event_inbox (
    integration_id, event_id, payload_hash, status, received_at
)
VALUES (
    :integration_id, :event_id, :payload_hash, 'RECEIVED', CURRENT_TIMESTAMP
)
ON CONFLICT (integration_id, event_id) DO NOTHING;
~~~

Sau thao tác này, worker kiểm tra kết quả insert và receipt hiện có. Nếu insert không tạo dòng mới, event đã được nhận trước đó; cần đọc trạng thái và payload hash để quyết định duplicate, retry hay quarantine.

SQL trên chỉ minh họa cho database hỗ trợ cú pháp tương tự PostgreSQL. Cần dùng cơ chế tương đương theo datastore thực tế.

### Ghi receipt trước khi trả acknowledgement

Nếu receiver trả HTTP 2xx trước khi lưu event bền vững, process có thể crash ngay sau đó và sender sẽ không retry vì đã nhận acknowledgement. Event bị mất.

Một trình tự an toàn thường là:

1. Xác minh kết nối/chữ ký và giới hạn request.
2. Kiểm tra timestamp, nonce và schema cơ bản.
3. Tạo event receipt trong storage bền vững với unique constraint.
4. Commit receipt.
5. Trả acknowledgement theo contract.
6. Worker xử lý event từ inbox/queue.

Không nên giữ kết nối webhook mở trong thời gian chạy provisioning hoặc deployment dài. Receiver nên xác nhận đã nhận bền vững, sau đó xử lý bất đồng bộ.

### Transactional inbox

Inbox pattern lưu event đã nhận vào database trước khi worker xử lý. Worker đọc các record đủ điều kiện, claim một record bằng transaction/lease, thực hiện logic và cập nhật trạng thái.

Ưu điểm:

- Không mất event khi process restart sau khi đã acknowledgement.
- Có thể retry và quan sát trạng thái từng event.
- Có thể kiểm tra duplicate bằng unique key.
- Có thể quarantine event lỗi hoặc không hợp lệ.

Inbox không tự bảo đảm side effect bên ngoài chỉ chạy một lần. Nếu worker gọi cloud API tạo resource rồi crash trước khi cập nhật inbox thành PROCESSED, lần retry có thể gọi API lần nữa. Cần business operation idempotency hoặc đối chiếu resource bằng deterministic key.

### Transactional outbox cho event phát ra

Sau khi xử lý event nhận vào, Platform có thể cần phát event khác, ví dụ `workspace.provisioning.started` hoặc `deployment.requested`. Nếu cập nhật database thành công nhưng publish message thất bại, các hệ thống phía sau sẽ không biết trạng thái mới.

Outbox pattern ghi business state và outgoing event trong cùng database transaction. Một publisher đọc outbox và gửi event tới broker; sau khi gửi, record được đánh dấu published. Nếu publisher gửi thành công nhưng crash trước khi đánh dấu, event có thể được gửi lại, vì vậy consumer vẫn cần idempotency.

~~~text
BEGIN TRANSACTION
    update business_operation
       set status = 'PROVISIONING'
     where operation_id = :operation_id;

    insert into outbox(event_id, event_type, payload, status)
    values (:event_id, 'workspace.provisioning.started', :payload, 'PENDING');
COMMIT
~~~

Outbox giúp tránh khoảng trống giữa commit business state và publish event. Nó không loại bỏ duplicate delivery; consumer phải tiếp tục áp dụng deduplication.

## Xác thực payload và quyền thực hiện

### Chữ ký hợp lệ chưa đủ để cho phép mọi event

Một sender được xác thực chỉ chứng minh nguồn gửi thuộc integration đã đăng ký. Receiver vẫn cần kiểm tra:

- Integration được phép gửi event type nào?
- Event có thuộc tenant hoặc repository đã đăng ký không?
- Actor nguồn có quyền thực hiện hành động được mô tả không?
- Resource có tồn tại và đang ở trạng thái phù hợp không?
- Event có đúng schema và version được hỗ trợ không?
- Action có nằm trong policy và environment scope không?

Ví dụ, Git provider có thể gửi webhook hợp lệ từ một repository, nhưng repository đó không được phép kích hoạt production deployment. Sự kiện hợp lệ về mật mã không thay thế authorization.

### Schema validation và event type allowlist

Sau khi xác minh chữ ký, receiver cần parse payload và kiểm tra schema:

- Event type nằm trong allowlist.
- Required fields có mặt và đúng kiểu.
- Event version được hỗ trợ.
- Identifier có định dạng hợp lệ.
- Payload không vượt giới hạn kích thước và độ sâu.
- Enum và trạng thái nằm trong tập giá trị cho phép.
- URL hoặc resource reference không dẫn tới endpoint ngoài phạm vi.

Không nên tin field tự khai như tenantId, owner hoặc actor role nếu chúng không được ký hoặc không được đối chiếu với nguồn có thẩm quyền. Dữ liệu từ event nên được xem là input cần xác minh.

### Chống confused deputy

Một Platform worker có thể có quyền rộng để tạo tài nguyên cho nhiều tenant. Nếu worker tin tenantId hoặc resource path do event cung cấp, attacker có thể gửi event hợp lệ từ tenant A nhưng yêu cầu worker tác động tài nguyên tenant B.

Để giảm rủi ro:

- Ánh xạ integration identity tới repository/tenant scope đã đăng ký.
- Xác minh resource thuộc tenant mà integration được phép tác động.
- Tạo workload identity hoặc delegated credential theo tenant và action.
- Không cho worker dùng credential admin toàn cục khi có thể cấp scope hẹp.
- Ghi lại requester, integration principal và executor riêng.
- Kiểm tra authorization ngay trước side effect.

### Bảo vệ khỏi SSRF và payload nguy hiểm

Event có thể chứa URL để Platform fetch artifact, manifest hoặc callback. Không nên tải URL tùy ý từ payload. Cần allowlist scheme/host, chặn private/internal address nếu không được phép, giới hạn redirect, timeout, response size và content type.

Nếu event chứa command, template parameter hoặc manifest, cần validate theo schema và policy; không nối trực tiếp dữ liệu vào shell command hoặc truy vấn. Dùng API và thư viện có tham số hóa, giới hạn quyền worker và sandbox khi phải thực thi nội dung không tin cậy.

## Retry, backoff, ordering và poison event

### Retry có giới hạn

Lỗi mạng, rate limit hoặc dependency tạm thời có thể được retry. Dùng exponential backoff cùng jitter để tránh nhiều worker retry đồng thời và tạo tải đột biến.

Retry policy cần có:

- Loại lỗi được retry.
- Số lần hoặc thời gian tối đa.
- Backoff và jitter.
- Deadline tổng thể của operation.
- Cách xử lý HTTP 429/5xx và retry-after.
- Dead-letter queue hoặc quarantine sau khi hết retry.
- Cơ chế operator replay sau khi khắc phục nguyên nhân.

Không retry vô hạn lỗi vĩnh viễn như signature invalid, event schema không hỗ trợ hoặc sender không có quyền. Những event này cần bị từ chối hoặc quarantine theo chính sách.

### Không giả định event đến đúng thứ tự

Webhook và message broker có thể giao event không theo thứ tự phát sinh. Ví dụ, event pull request synchronize có thể tới trước event opened do retry hoặc network delay. Một event status cũ có thể tới sau event status mới.

Nếu thứ tự quan trọng:

- Dùng sequence number hoặc version từ nguồn.
- Lưu last processed version cho business object.
- Chỉ áp dụng event mới hơn trạng thái đã xử lý.
- Dùng optimistic concurrency hoặc conditional update.
- Xử lý gap bằng cách query trạng thái hiện tại từ source of truth nếu được phép.

Không nên dựa vào timestamp của receiver để xác định thứ tự logic; timestamp chỉ phản ánh thời điểm nhận. Timestamp của sender cũng có thể bị lệch hoặc không bảo đảm monotonic.

### Dead-letter và quarantine

Event không thể xử lý sau retry cần được giữ lại cùng nguyên nhân, số lần thử và metadata. Dead-letter queue dành cho lỗi xử lý có thể cần operator xem xét; quarantine có thể dành cho chữ ký, schema hoặc tính toàn vẹn đáng ngờ.

Khi replay event:

- Xác minh lại nguồn và quyền theo policy hiện hành.
- Giữ nguyên event ID và liên kết tới lần xử lý trước.
- Ghi actor yêu cầu replay và lý do.
- Không bỏ qua idempotency guard.
- Có thể tạo operation mới chỉ khi business owner xác nhận đây là thao tác mới.

Không nên xóa event lỗi chỉ để làm queue sạch. Cần giữ bằng chứng đủ cho điều tra và có retention phù hợp.

## Quản lý vòng đời idempotency và event receipt

### Chọn thời hạn lưu dedup record

Dedup record cần tồn tại ít nhất trong khoảng sender có thể retry hoặc event có thể bị phát lại. Thời hạn phụ thuộc provider, broker, loại operation và yêu cầu kiểm toán.

Với webhook retry trong vài giờ hoặc vài ngày, retention có thể dài hơn cửa sổ đó. Với operation như tạo tenant, cấp quyền production hoặc xóa resource, business operation record có thể cần giữ lâu hơn event inbox để ngăn một request logic cũ được thực hiện lại sau khi dedup TTL hết hạn.

Không nên xóa idempotency key quá sớm nếu sender có thể gửi lại event lịch sử. Với thao tác quan trọng, lưu operation tombstone hoặc trạng thái đã hoàn tất theo thời hạn vòng đời nghiệp vụ.

### Phân biệt retention event và retention payload

Không nhất thiết giữ toàn bộ payload lâu như dedup metadata. Có thể:

- Giữ event ID, integration ID, payload hash và kết quả lâu hơn.
- Lưu payload đầy đủ trong thời gian ngắn hơn theo privacy policy.
- Mask hoặc loại bỏ trường nhạy cảm.
- Lưu archive có kiểm soát nếu cần điều tra.
- Giữ operation record và audit event theo retention riêng.

Điều này giảm chi phí và dữ liệu nhạy cảm trong kho sự kiện nhưng vẫn bảo đảm có thể phát hiện replay.

### Idempotency key cần được phân vùng

Nếu nhiều tenant dùng cùng integration provider, key nên được scope theo tenant hoặc integration. Không nên để một tenant có thể cố tình tạo key trùng và ảnh hưởng event của tenant khác.

Một unique key có thể gồm integration ID, tenant ID và business idempotency key. Việc xác định tenant phải dựa trên mapping đã xác thực, không dựa hoàn toàn vào payload.

## Quan sát, audit và vận hành event ingestion

### Metrics cần theo dõi

Một receiver có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| events_received_total | Tổng event nhận theo integration và event type |
| signature_verification_failures_total | Số lần xác minh chữ ký thất bại |
| replay_rejections_total | Số request bị từ chối do replay |
| duplicate_events_total | Số event ID đã được nhận trước đó |
| idempotency_conflicts_total | Số business operation trùng key |
| event_processing_duration | Thời gian xử lý event |
| inbox_backlog | Số event đang chờ xử lý |
| retry_attempts_total | Số lần retry |
| dead_letter_events | Số event vào dead-letter/quarantine |
| outbox_publish_lag | Độ trễ publish event đầu ra |
| reconciliation_mismatches | Số operation lệch giữa desired và actual state |

Metric labels nên giới hạn ở integration, event type, environment và kết quả có cardinality kiểm soát. Không đưa raw event ID, request ID hoặc tenant ID không giới hạn vào metric label; dùng log, trace hoặc bảng audit để truy vấn chi tiết.

### Log và trace có correlation

Mỗi delivery attempt nên có request ID riêng; event logic có event ID; business operation có operation ID. Gắn các ID này vào log và trace để đi từ HTTP receiver tới inbox worker, API cloud và trạng thái tài nguyên.

Không log webhook secret, chữ ký đầy đủ nếu không cần, access token hoặc raw payload có dữ liệu nhạy cảm. Có thể ghi payload hash, sender ID, event type và kết quả xác minh.

### Audit các quyết định quan trọng

Audit nên ghi:

- Integration identity và authentication method.
- Event ID, event type và payload hash.
- Timestamp/nonce validation result.
- Signature verification result và key version reference.
- Deduplication decision.
- Authorization decision và policy version.
- Business operation ID.
- Actor/executor và resource scope.
- Retry, quarantine, replay hoặc manual override.
- Kết quả thực thi và reconciliation.

Nếu một event bị từ chối, vẫn cần ghi lý do như invalid signature, stale timestamp, unknown integration, unauthorized tenant hoặc schema mismatch. Các event này có thể hỗ trợ phát hiện integration misconfiguration và tấn công.

### Dashboard vận hành

Dashboard có thể chia theo:

- Tình trạng từng integration.
- Tỷ lệ signature verification thành công.
- Tỷ lệ duplicate/replay.
- Inbox backlog và tuổi event lâu nhất.
- Retry và dead-letter.
- Thời gian từ receive tới operation complete.
- Outbox publish lag.
- Số operation chưa reconcile.

Alert nên phản ánh điều kiện cần hành động. Ví dụ, signature failure tăng đột biến có thể là secret rotation sai hoặc nguồn gửi bị tấn công; inbox backlog tăng có thể là worker hoặc dependency bị lỗi; outbox lag tăng có thể làm các hệ thống tích hợp nhìn thấy trạng thái cũ.

## Ví dụ xuyên suốt: webhook tạo preview environment cho pull request

Một developer mở pull request trong repository `commerce/orders-api`. Git provider gửi webhook tới IDP để tạo preview environment.

**1. Nhận request:** API Gateway nhận HTTPS POST, xác định integration endpoint và giới hạn body size. Receiver lưu raw body để xác minh chữ ký.

**2. Xác minh sender:** Receiver lấy secret theo integration ID, kiểm tra signature theo thuật toán provider, xác minh timestamp nằm trong cửa sổ cho phép và kiểm tra event ID chưa xuất hiện trong replay store.

**3. Kiểm tra nội dung:** Sau khi chữ ký hợp lệ, receiver parse JSON, kiểm tra event type pull request opened/synchronize, schema version, repository ID và action được hỗ trợ. Integration record xác nhận repository thuộc tenant-commerce.

**4. Ghi receipt:** Receiver tạo inbox record với integration ID, event ID, payload hash và trạng thái RECEIVED. Unique constraint ngăn hai delivery attempt cùng event tạo hai record. Sau khi commit, receiver trả acknowledgement nhanh cho provider.

**5. Tạo operation:** Worker đọc inbox event. Business idempotency key là tenant-commerce + repository ID + pull request number. Nếu preview đã tồn tại, event synchronize cập nhật commit revision; nếu chưa có, operation tạo preview mới.

**6. Provision:** Workflow ghi operation state và outbox event trong transaction. Provisioner dùng workload identity giới hạn trong namespace tenant-commerce, kiểm tra quota và policy trước khi tạo resource.

**7. Xử lý retry:** Nếu cloud API timeout sau khi resource được tạo, worker retry bằng operation ID và deterministic resource name. Provisioner query trạng thái resource trước khi tạo mới, tránh tạo bản thứ hai.

**8. Hoàn tất:** Inbox event chuyển sang PROCESSED; operation record liên kết preview ID, commit SHA và deployment. Outbox publisher phát event preview.ready. Consumer phía Portal cũng dùng event ID/idempotency key để tránh thông báo trùng.

**9. Điều tra:** Dashboard cho thấy delivery attempt, signature result, duplicate count, operation duration và preview state. Nếu cùng event ID đến với payload hash khác, event mới bị quarantine và không kích hoạt provisioning.

~~~mermaid
sequenceDiagram
    participant Git as Git Provider
    participant API as Webhook Receiver
    participant Verify as Signature and Replay Check
    participant DB as Inbox and Operation Store
    participant Worker as Event Worker
    participant Policy as Tenant Policy Engine
    participant Cloud as Runtime Provisioner
    participant Outbox as Outbox Publisher
    participant Bus as Platform Event Bus
    participant Portal as Developer Portal
    Git->>API: Signed pull_request event
    API->>Verify: Raw body, signature, timestamp
    Verify-->>API: Authentic and fresh
    API->>DB: Insert receipt with unique event key
    DB-->>API: Receipt committed
    API-->>Git: 2xx acknowledgement
    Worker->>DB: Claim RECEIVED event
    Worker->>DB: Resolve business idempotency key
    Worker->>Policy: Check tenant, repo, quota and action
    Policy-->>Worker: Allow scoped provisioning
    Worker->>Cloud: Ensure preview resource for operation
    Cloud-->>Worker: Resource state
    Worker->>DB: Commit operation and outbox event
    Outbox->>Bus: Publish preview.ready
    Bus-->>Portal: Deliver preview.ready
~~~

Trong sơ đồ, provider không chờ quá trình provision hoàn tất. Receiver chỉ xác nhận event đã được lưu bền vững. Worker thực hiện side effect bất đồng bộ và dùng idempotency ở cả event lẫn business operation.

## Những sai lầm thường gặp

- **Tin mọi webhook gửi tới endpoint**: endpoint public có thể bị gọi giả mạo. Hãy xác minh chữ ký hoặc danh tính client trước khi xử lý.
- **Parse JSON rồi mới xác minh HMAC raw body**: nội dung có thể thay đổi do serialization. Hãy xác minh đúng byte theo đặc tả sender.
- **Chỉ dùng IP allowlist**: IP không chứng minh payload do sender tạo. Hãy dùng xác thực mật mã và authorization.
- **Chữ ký hợp lệ nhưng không chống replay**: request cũ vẫn có thể kích hoạt thao tác. Hãy kiểm tra timestamp, nonce/event ID và idempotency.
- **Dùng event ID làm business idempotency duy nhất**: hai event khác ID có thể yêu cầu cùng operation. Hãy định nghĩa business key riêng.
- **Chỉ kiểm tra duplicate trong memory**: restart hoặc nhiều replica làm mất bảo vệ. Hãy dùng store bền vững và unique constraint.
- **SELECT rồi INSERT không có constraint**: hai worker có thể cùng xử lý. Hãy dùng atomic insert hoặc transaction.
- **Acknowledgement trước khi lưu receipt**: event có thể mất nếu process crash. Hãy commit inbox trước khi trả success.
- **Gọi side effect rồi không lưu operation state**: retry có thể tạo resource lần hai. Hãy dùng deterministic operation/resource identity và reconciliation.
- **Coi queue exactly-once là exactly-once end-to-end**: API bên ngoài vẫn có thể bị gọi lặp. Hãy làm business operation idempotent.
- **Tin tenantId trong payload**: event từ tenant này có thể tác động tenant khác. Hãy ánh xạ integration identity và xác minh resource scope.
- **Retry mọi lỗi vô hạn**: event sai schema hoặc signature không thể tự hồi phục. Hãy phân loại lỗi, giới hạn retry và quarantine.
- **Giả định event đến đúng thứ tự**: trạng thái cũ có thể ghi đè trạng thái mới. Hãy dùng sequence/version và conditional update.
- **Replay thủ công bỏ qua dedup**: có thể lặp side effect. Hãy ghi actor, lý do và giữ idempotency guard khi replay.
- **Lưu toàn bộ raw payload vô thời hạn**: tăng chi phí và rủi ro dữ liệu nhạy cảm. Hãy tách retention payload, receipt và audit.

## Checklist bảo vệ event ingestion

- [ ] Mỗi integration có định danh và credential riêng.
- [ ] TLS được bật; mTLS/OAuth/signature được chọn theo trust model.
- [ ] Signature được xác minh trên raw body đúng đặc tả provider.
- [ ] Chữ ký được so sánh constant-time và secret có quy trình rotation.
- [ ] Timestamp, nonce hoặc event ID được dùng để chống replay.
- [ ] Event type, schema version, body size và required fields được kiểm tra.
- [ ] Integration identity được ánh xạ tới repository/tenant/resource scope hợp lệ.
- [ ] Event ID và business idempotency key được phân biệt.
- [ ] Dedup record được lưu bền vững với unique constraint.
- [ ] Payload hash được kiểm tra để phát hiện cùng event ID nhưng nội dung khác.
- [ ] Inbox được commit trước khi acknowledgement.
- [ ] Worker xử lý concurrency bằng atomic claim/transaction/lease.
- [ ] Side effect có operation ID hoặc resource identity idempotent.
- [ ] Outbox được dùng khi cần đồng bộ business transaction với event phát ra.
- [ ] Retry có backoff, jitter, deadline và phân loại lỗi.
- [ ] Ordering được kiểm soát bằng sequence/version nếu nghiệp vụ yêu cầu.
- [ ] Dead-letter/quarantine có quy trình review và replay an toàn.
- [ ] Retention của event, payload, dedup key và audit được định nghĩa riêng.
- [ ] Log, metric, trace và audit có correlation nhưng không lộ secret.
- [ ] Reconciliation xác minh desired state và actual state sau side effect.

Chống xử lý trùng và xác minh tính xác thực của sự kiện nhận vào là nền tảng để tự động hóa IDP an toàn. Khi receiver xác minh sender, chống replay, kiểm tra tenant scope, lưu receipt bền vững và thực hiện business operation idempotent, việc retry hoặc giao event nhiều lần không còn tạo ra tài nguyên hay quyền truy cập trùng lặp. Audit và reconciliation giúp Platform chứng minh điều gì đã xảy ra và khôi phục trạng thái khi một bước xử lý gặp lỗi.
