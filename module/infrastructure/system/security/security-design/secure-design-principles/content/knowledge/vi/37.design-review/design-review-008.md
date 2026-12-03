# Review logging và recovery: Đánh giá thiết kế ghi nhận sự kiện và khôi phục hệ thống an toàn

## 1. Vì sao logging và recovery phải được review cùng nhau?

Một hệ thống bán hàng bị tấn công bằng tài khoản quản trị đánh cắp. Kẻ tấn công thay đổi quyền truy cập, sửa số tiền trên một số đơn và xóa lịch sử thay đổi trong database. Đội vận hành phát hiện sự cố nhờ cảnh báo lưu lượng nhưng không xác định được ai đã sửa bản ghi nào, bởi log chỉ ghi thông báo lỗi. Khi khôi phục từ snapshot, đội vô tình đưa các quyền quản trị đã bị thu hồi và dữ liệu khách hàng đã có yêu cầu xóa trở lại production.

Sự cố có hai khoảng trống thiết kế liên quan:

1. **Logging/audit không cung cấp bằng chứng tin cậy** để đánh giá phạm vi tác động và chọn điểm khôi phục.
2. **Recovery không bảo toàn các bất biến bảo mật** sau khi đưa dịch vụ trở lại.

Nếu chỉ kiểm tra hệ thống “có log” và “có backup”, buổi review dễ bỏ qua cả hai vấn đề. Một thiết kế tốt phải chứng minh rằng người vận hành có thể **phát hiện, giải thích, cô lập, khôi phục và xác nhận hệ thống vẫn an toàn** khi hạ tầng, dữ liệu hoặc tài khoản bị lỗi/compromise.

Trong module **Secure Design Principles**, bài **Review logging và recovery** thuộc chương **Design review**. Nội dung tập trung vào cách áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, ranh giới tin cậy và giảm bề mặt tấn công** khi đánh giá kiến trúc trước triển khai.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt operational logging, security logging, audit trail, traces và bằng chứng điều tra.
2. Đánh giá nguồn, tính toàn vẹn, tính đầy đủ, độ trễ và khả năng sử dụng của tín hiệu.
3. Review nguy cơ lộ dữ liệu qua log, pipeline thu thập, storage và các công cụ quan sát.
4. Xác định mục tiêu phục hồi, phụ thuộc, thứ tự khôi phục và tính khả thi của backup/restore.
5. Kiểm tra các bất biến về quyền, tenant, dữ liệu đã xóa, khóa mật mã và trạng thái giao dịch sau restore.
6. Viết checklist, bằng chứng chấp nhận, điều kiện dừng và kế hoạch kiểm thử/thực hành sự cố.

## 2. Định nghĩa phạm vi review thay vì hỏi chung “đã có log chưa?”

**Design review** là quá trình đánh giá một phương án kỹ thuật với hệ thống câu hỏi, giả định, rủi ro và tiêu chí chấp nhận cụ thể. Đầu ra nên là **quyết định kiến trúc có bằng chứng**, không chỉ một bộ ô đánh dấu hoàn thành.

### Phạm vi tối thiểu

| Mảng | Đối tượng cần xem | Câu hỏi trọng tâm |
| --- | --- | --- |
| Log ứng dụng | API, worker, batch, admin CLI | Có đủ bối cảnh để phát hiện hành động lỗi hoặc trái quyền? |
| Security events | Đăng nhập, cấp quyền, truy cập dữ liệu, thay đổi chính sách | Có nhận diện được chủ thể, hành động, kết quả và nguồn không? |
| Audit | Thay đổi cấu hình, quyền, dữ liệu nghiệp vụ trọng yếu | Bằng chứng có chống sửa/xóa trái phép và đủ tin để điều tra? |
| Telemetry | Metrics, traces, alerts, health checks | Có phát hiện sự cố trước khi hậu quả lan rộng? |
| Pipeline | Collectors, queues, processors, SIEM/storage | Log có bị mất, sửa, lộ, hoặc quá trễ để phản ứng? |
| Backup | Snapshot, WAL/PITR, object version, key backup | Có thể khôi phục dữ liệu nhất quán tại thời điểm cần? |
| Recovery | Runbook, DR site, failover, restore gate | Có phục hồi dịch vụ và các kiểm soát bảo mật cùng lúc? |
| Vận hành | IAM, on-call, approval, diễn tập | Người nào được truy cập log, kích hoạt recovery và đổi quyền? |

Không phải tất cả dịch vụ phải ghi cùng loại log hoặc có cùng RTO/RPO. Bắt đầu bằng **tài sản và kịch bản rủi ro**, sau đó chọn tín hiệu và phương pháp phục hồi phù hợp.

### Đầu vào cần có trước buổi review

- Sơ đồ kiến trúc và luồng dữ liệu, kể cả network, tenant và hệ thống bên ngoài.
- Danh sách tài sản quan trọng, dữ liệu nhạy cảm, chủ sở hữu và chính sách retention.
- Danh sách các hành động nhạy cảm: cấp quyền, export, thanh toán, xóa dữ liệu, đổi secret, thay policy.
- Dependency graph và các nguồn sự thật: IdP, KMS, policy engine, database, event store, backup.
- Mục tiêu kinh doanh và hậu quả khi không phát hiện/không khôi phục kịp.
- Các SLO, RTO, RPO, mức gián đoạn chấp nhận được và nhu cầu kiểm toán/điều tra.
- Bằng chứng thử nghiệm đã có; nếu chưa có, cần ghi là **chưa được chứng minh**.

## 3. Phân biệt logging, monitoring, audit và forensic evidence

| Khái niệm | Mục đích chính | Ví dụ |
| --- | --- | --- |
| **Application log** | Tìm lỗi chức năng và luồng xử lý | Request không hợp lệ, timeout đến dependency |
| **Security log** | Nhận diện rủi ro và hành vi vượt quyền | Token sai chữ ký, denied authorization, dùng break-glass |
| **Audit trail** | Truy xuất hành động và trách nhiệm | Ai đổi role của người dùng, trên tenant nào, từ giá trị gì đến gì |
| **Metrics** | Quan sát mức độ và xu hướng | Tỷ lệ 5xx, authz deny, log pipeline delay |
| **Distributed trace** | Theo dõi đường đi của một tác vụ qua service | Trace ID liên kết API, queue, payment worker |
| **Forensic evidence** | Phục vụ tái dựng sự cố theo quy trình bảo toàn | Bản sao log có provenance, timestamp, integrity, chain of custody |
| **Backup** | Khôi phục khả năng phục vụ và dữ liệu theo checkpoint | DB snapshot, incremental backup, WAL |

Log hữu ích cho debug chưa chắc đủ làm audit. Một chuỗi text “updated successfully” không cho biết ai đổi quyền nào và đã commit hay chưa. Ngược lại, audit có độ tin cậy cao vẫn không thay thế metrics để nhận biết latency tăng hoặc một bảng gần đầy.

**Câu hỏi review quan trọng:** một hành động nguy hiểm có được ghi nhận ở **điểm thực thi thật**, hay chỉ được log tại UI/controller trước khi dữ liệu được commit? Nếu log “đã thay đổi quyền” ngay trước khi transaction bị rollback, bằng chứng sẽ sai.

## 4. Threat model cho logging và recovery

Đừng coi hệ thống log/backup là hạ tầng trung lập. Nó chứa dữ liệu nhạy cảm, secret, chi tiết cấu trúc và đôi khi quyền phục hồi hoặc thay đổi production.

### Tài sản cần bảo vệ

1. Tính **toàn vẹn và xuất xứ** của security event/audit.
2. Tính **bí mật** của dữ liệu trong log, trace và backup.
3. Tính **sẵn sàng** của pipeline ghi nhận, cảnh báo và hệ thống phục hồi.
4. Khả năng liên kết hành động với actor, service identity, tenant và resource đúng.
5. Khóa mã hóa, mật khẩu, token backup, quyền đọc/ghi/xóa log và snapshot.
6. Danh mục deletion/retention, policy version và trạng thái quyền tại thời điểm restore.

### Kịch bản đe dọa

| Kịch bản | Tác động | Kiểm soát cần review |
| --- | --- | --- |
| Service bị compromise tự xóa log | Mất dấu vết | Remote append-only pipeline, quyền tách biệt |
| Input chứa ký tự xuống dòng hoặc JSON giả | Log injection/forgery | Structured logging, encoding, schema validation |
| Debug log ghi Authorization header | Rò token và tăng phạm vi sự cố | Allowlist field, masking, kiểm tra dữ liệu nhạy cảm |
| Logging pipeline bị nghẽn | Mất sự kiện hoặc chậm phát hiện | Durable buffering, backpressure, SLO và alert |
| Người có quyền vận hành sửa backup | Khôi phục dữ liệu đã bị thay đổi | Immutability, separation of duties, integrity checks |
| Backup nằm cùng tài khoản/cloud credential | Attacker xóa cả primary và backup | Quyền, tài khoản hoặc miền phục hồi độc lập |
| Restore snapshot cũ | Quyền bị thu hồi/data đã xóa sống lại | Restore gating, deletion/authorization reconciliation |
| Log store làm điểm tập trung PII | Rò dữ liệu trên quy mô lớn | Data minimization, encryption, access scope, TTL |
| Phân tích log bị dẫn sai do clock skew | Timeline sai, điều tra sai nguyên nhân | Thời gian UTC, time sync, sequence/trace ID |
| Thay đổi IAM của người khôi phục không có audit | Recovery trở thành đường leo thang quyền | JIT, approval, audit riêng biệt, post-review |

**Nhận định:** nguồn gây lỗi có thể là attacker, operator, dependency hoặc chính thiết kế. Kế hoạch phục hồi sau mất vùng cloud chưa đủ cho kịch bản backup/IdP cũng bị chiếm quyền.

## 5. Vẽ data flow từ sự kiện đến bằng chứng và quyết định

Một security event chỉ giúp phản ứng khi được phát sinh đúng, vận chuyển an toàn, lưu giữ đủ tin và liên kết đến một hành động cụ thể.

~~~mermaid
flowchart LR
    U["Actor / Service"] --> API["Ứng dụng và điểm thực thi policy"]
    API --> DB[("Transaction data")]
    API --> O["Outbox / audit event"]
    O --> C["Collector / queue"]
    C --> S["Security log store"]
    S --> R["Detection rules / analyst"]
    R --> IR["Incident response"]
    IR --> D["DR & recovery decision"]
    D --> B["Backup / trusted checkpoint"]
    B --> V["Restore isolated + verification"]
    V --> P["Production return"]
~~~

Sơ đồ gợi ý đường đi chứ không quy định luôn phải dùng outbox cho mọi loại log. Những sự kiện liên quan quyết định tài chính, cấp quyền hoặc xóa dữ liệu có thể cần **bảo đảm ghi nhận mạnh hơn** so với log debug tự nguyện.

### Câu hỏi cho từng ranh giới

- Ai có quyền tạo event, thay đổi nội dung, chuyển tiếp hoặc xóa?
- Event có thể bị mất trước khi ra khỏi process hoặc khi collector lỗi?
- Có queue bền vững, checkpoint, retry, idempotency và dead-letter queue được bảo vệ?
- Collector có xác thực nguồn và giới hạn payload không?
- Log store có tách quyền ghi với quyền xóa/đọc không?
- Analyst có thể truy vết về nguồn, thời gian, request và kết quả thực thi không?
- Khi quyết định restore, làm thế nào bảo đảm checkpoint không chứa hành động trái phép hoặc trạng thái cũ?

## 6. Xác định các sự kiện “phải ghi” theo hành động nguy hiểm

Không nên dựa vào việc logger được gọi ngẫu nhiên ở code. Một review hiệu quả lập danh mục event theo **loại hành động và rủi ro**.

| Nhóm hành động | Sự kiện nên xem xét | Thông tin chứng minh |
| --- | --- | --- |
| Authentication | Login success/failure, MFA, recovery, session revoke | Principal, mechanism, result, request ID |
| Authorization | Permit/deny cho tác vụ nhạy cảm, privilege escalation | Actor, action, resource scope, decision/policy version |
| Privileged access | JIT elevation, break-glass, admin command | Người yêu cầu, phê duyệt, mục đích, hết hạn, kết quả |
| Data access | Export PII, tải khối lượng lớn, chia sẻ ngoài tổ chức | Data category, tenant, số lượng, scope, kết quả |
| Data mutation | Xóa hàng loạt, chuyển quyền sở hữu, sửa bảng nhạy cảm | ID, loại thay đổi, phiên bản trước/sau theo mức cần thiết |
| Configuration | Đổi IAM, network ACL, secret policy, feature flag bảo mật | Diff an toàn, actor, approval, thời điểm |
| Cryptography | KMS decrypt bất thường, key rotation, key disable | Key reference, service identity, action, result |
| Recovery | Tạo backup, restore, failover, rollback, data reconciliation | Checkpoint, người thực hiện, đích, kiểm tra và kết quả |
| Security controls | Tắt kiểm soát, collector mất kết nối, audit sink lỗi | Nguyên nhân, phạm vi, thời gian, escalation |

Không phải mọi lượt đọc công khai đều cần audit chi tiết. Ghi mọi request với mọi field gây chi phí, nhiễu và rủi ro privacy. **Chọn sự kiện theo khả năng phát hiện và điều tra**, kết hợp aggregation/sampling cho telemetry ít rủi ro; đối với sự kiện audit quan trọng, không sampling tùy tiện khiến mất chuỗi chứng cứ.

## 7. Thiết kế event schema có ngữ nghĩa thống nhất

Một event nên có **tên hành động, thời điểm, danh tính và kết quả đáng tin**, không chỉ một message tự do.

### Schema minh họa

~~~json
{
  "schema_version": 2,
  "event_id": "evt-0af932",
  "event_type": "iam.role_grant",
  "occurred_at": "2026-12-03T04:21:15.300Z",
  "observed_at": "2026-12-03T04:21:15.451Z",
  "request_id": "req-81b2",
  "trace_id": "trace-28a1",
  "actor": {
    "type": "user",
    "ref": "actor-a7",
    "tenant_ref": "tenant-42"
  },
  "action": "grant_role",
  "resource": {
    "type": "membership",
    "ref": "membership-b8",
    "tenant_ref": "tenant-42"
  },
  "decision": "permit",
  "outcome": "committed",
  "policy_version": "rbac-17",
  "approval_ref": "approval-d4"
}
~~~

Ví dụ trên không khẳng định định dạng tiêu chuẩn nào. Các trường định danh vẫn có thể liên kết đến cá nhân, do đó cần phân loại và retention. Không ghi password, token, khóa riêng, số thẻ, nội dung tài liệu, truy vấn chứa PII hoặc toàn bộ request body.

### Những trường cần cân nhắc

| Trường | Vì sao cần? | Cạm bẫy |
| --- | --- | --- |
| event_id | Dedupe và đối chiếu | Phải đủ duy nhất theo miền phát sinh |
| schema_version | Khả năng đọc sự kiện cũ | Parser không được coi field thiếu là quyền public |
| occurred_at / observed_at | Timeline sự kiện và độ trễ thu thập | Có clock drift; cần quan sát độ lệch |
| actor / service principal | Quy trách nhiệm | Đừng tin actor do client khai báo |
| action / resource / tenant | Đánh giá phạm vi tác động | Không log tên/PII nếu ID tham chiếu đã đủ |
| decision / outcome | Phân biệt cho phép, từ chối, đã commit | Không ghi thành công khi DB còn pending |
| policy_version | Tái dựng quyết định | Cần quản lý lịch sử policy đủ tin |
| request_id / trace_id | Liên kết các lớp | Không dùng request ID thay authorization |
| source/service/version | Provenance | Collector cần xác thực nguồn |

### Đặt tên theo hành vi đã hoàn tất

Ví dụ “payment.capture_requested”, “payment.capture_unknown”, “payment.capture_confirmed” khác nhau về ý nghĩa. Nếu log chỉ ghi “payment success” ngay sau HTTP request, người điều tra không biết gateway đã xác nhận hay chưa.

Với thao tác có transaction, xác định **điểm phát sinh event tương ứng với trạng thái đã commit**; nếu chỉ ghi ý định, cần đặt tên là requested/accepted và có event outcome riêng.

## 8. Tính đầy đủ của log: yêu cầu bằng chứng theo outcome

Review cần xác định **điều gì có thể chứng minh** từ chuỗi sự kiện.

Ví dụ thay đổi role:

~~~mermaid
sequenceDiagram
    actor U as Admin hợp lệ
    participant API as API
    participant PDP as Policy engine
    participant DB as DB + Outbox
    participant Q as Audit pipeline
    U->>API: Grant role
    API->>PDP: Check actor/action/resource
    PDP-->>API: Permit + policy version
    API->>DB: Transaction role grant + audit outbox
    DB-->>API: Commit
    API-->>U: Success + request ID
    DB->>Q: Publish committed audit event
    Q-->>Q: Validate schema + store with provenance
~~~

Một endpoint không thể tuyên bố “đã commit” dựa vào việc gọi được hàm ghi log. Trong trường hợp audit là nghĩa vụ bắt buộc, kiến trúc phải có **hợp đồng atomicity hoặc cơ chế khôi phục được chứng minh**, chẳng hạn transaction cùng outbox. Nếu audit chỉ là fire-and-forget, một process crash có thể làm mất dấu hành động ngay sau khi thay quyền.

### Phân biệt bốn tình huống

1. **Chưa bắt đầu:** request bị từ chối ở ingress, có thể có security event denied.
2. **Đã chấp nhận xử lý:** công việc asynchronous được lưu bền; chưa có kết quả nghiệp vụ.
3. **Đã commit:** thay đổi nghiệp vụ được ghi thành công theo transaction boundary.
4. **Kết quả bất định:** timeout giữa request và response, chưa biết downstream đã commit; cần đối soát.

Review phải yêu cầu dữ liệu mẫu hoặc test chứng minh hệ thống **không gộp bất định thành thành công**.

## 9. Bảo vệ log khỏi log injection, giả mạo và mất provenance

Log là dữ liệu đầu vào của người vận hành, detection engine và đôi khi pipeline tự động. Vì vậy nội dung log cũng là một **đường tấn công dữ liệu không tin cậy**.

### Log injection

Một kẻ tấn công có thể gửi username hoặc header chứa ký tự xuống dòng, ANSI escape hoặc chuỗi JSON giả. Nếu ứng dụng nối thẳng vào text log, người đọc hoặc parser có thể tưởng đó là event mới từ hệ thống.

Các biện pháp:

- Ghi **structured logs** với serializer có escaping đúng chuẩn, không tự nối chuỗi tùy ý.
- Validate độ dài, loại, encoding và schema field; giới hạn số phần tử và nesting.
- Phân biệt rõ field do client cung cấp với metadata nguồn đáng tin.
- Không diễn dịch nội dung log như code, câu lệnh shell, truy vấn SIEM hoặc template không được kiểm soát.
- Tránh đưa escape sequence vào terminal/dashboard gây hiểu nhầm.
- Dùng event type từ danh mục được kiểm soát, không nhận event_type trực tiếp từ user.
- Kiểm thử payload newline/control characters và các trường thiếu/định dạng sai.

### Provenance và integrity

Log từ workload bị compromise có thể bị tạo giả ngay trước khi đi vào collector. TLS và chữ ký nguồn giúp nhận diện nơi gửi, **không chứng minh rằng workload đang chạy mã đáng tin**. Cần kết hợp:

- Service identity được xác minh và credential hạn chế.
- Centralized collection tách quyền với workload.
- Kiểm soát thay đổi và attestation nếu hệ thống yêu cầu mức bảo đảm cao.
- Bản ghi từ nhiều nguồn độc lập như API gateway, database audit và IAM control plane.
- Bảo vệ hệ thống lưu trữ khỏi chỉnh sửa/xóa trái phép.

Một chuỗi hash hoặc chữ ký event có thể phát hiện sửa đổi **sau khi phát sinh**, nhưng không phát hiện mọi hành vi nếu nguồn đã tạo sự kiện sai hoặc cố tình không phát sinh.

## 10. Privacy by design cho log, trace và backup

Logging và recovery dễ tạo thêm bản sao dữ liệu vì mọi đội muốn “ghi đầy đủ để debug”. Review phải đặt câu hỏi **mục đích nào thực sự cần trường dữ liệu nào**.

### Danh sách trường cần tránh theo mặc định

- Password, passphrase, OTP, session cookie, access/refresh token, API key và private key.
- Authorization header, secret từ config, DSN chứa mật khẩu.
- Dữ liệu thanh toán nhạy cảm, mã xác thực hoặc thông tin danh tính không cần cho điều tra.
- Full body của request/response chứa hồ sơ y tế, tài chính, tài liệu khách hàng.
- Nội dung truy vấn SQL kèm literal PII, error stack chứa biến nhạy cảm.
- File upload, bản export hoặc plaintext được KMS giải mã.

**Masking/Redaction** phải diễn ra sớm nhất có thể và trước khi dữ liệu đến nhiều công cụ quan sát. Một dashboard chỉ ẩn token ở UI trong khi storage vẫn lưu nguyên token **không giải quyết rủi ro**.

### Tối thiểu hóa dữ liệu mà vẫn hữu ích

| Mục đích | Thông tin thường đủ dùng | Không nên ghi nếu không cần |
| --- | --- | --- |
| Đếm login thất bại | ID nội bộ, thời gian, mã lỗi, phương thức | Mật khẩu nhập sai |
| Phát hiện export bất thường | Actor ref, loại dữ liệu, số bản ghi, tenant | Nội dung file export |
| Điều tra quyền | Actor, resource ref, action, decision, policy version | Toàn bộ hồ sơ cá nhân |
| Debug latency | Trace ID, span duration, service, status | Body chứa PII hoặc bearer token |
| Kiểm tra restore | Snapshot ID, checksum, validation result | Plaintext bản sao toàn dữ liệu |

Trường định danh giả (pseudonym) vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết lại. Cần retention, kiểm soát truy cập và quản lý bản đồ ánh xạ tương xứng.

### Retention của log là một chính sách riêng

Xác định thời hạn theo mục đích: debug, bảo mật, audit, ứng phó sự cố, yêu cầu pháp lý, tranh chấp. Không được suy rằng “giữ 1 năm” là thời hạn hợp lệ cho mọi dữ liệu hoặc mọi quốc gia. Có thể cần cấu hình vòng đời khác nhau cho debug log, audit quan trọng và bằng chứng sự cố đang có hold hợp lệ.

**Backup không làm mất trách nhiệm retention.** Nếu dữ liệu đã được xóa khỏi primary, quy trình restore phải ngăn bản sao cũ trở lại đường phục vụ trái chính sách.

## 11. Quyền truy cập và phân tách trách nhiệm trong logging

Log tập trung thường chứa thông tin về mọi tenant, địa chỉ hạ tầng, danh tính và mô hình truy cập. Ai có quyền tìm kiếm trên toàn bộ log có thể biết nhiều hơn người dùng ứng dụng.

### Các vai trò minh họa

| Vai trò | Quyền cần thiết | Quyền không nên mặc định |
| --- | --- | --- |
| Application workload | Gửi event đúng schema và scope | Xóa/sửa lịch sử log |
| Log collector | Nhận, validate và forward | Đọc tất cả dữ liệu ngoài nhu cầu vận hành |
| SRE on-call | Xem operational telemetry đúng dịch vụ | Export mọi audit chứa PII |
| Security analyst | Truy vấn security events được phân quyền | Thay hoặc xóa audit gốc |
| Audit custodian | Quản lý bằng chứng, hold và retention | Thay đổi trái chính sách không có approval |
| Incident responder | Quyền tạm thời theo case | Credential admin vĩnh viễn |
| Log platform admin | Vận hành hạ tầng ghi nhận | Tự cấp quyền đọc mọi dữ liệu nhạy cảm không kiểm soát |

Các nguyên tắc:

1. Dùng danh tính riêng cho app write, analyst read, retention/purge và operator admin.
2. Hạn chế query/export theo tenant, service, loại sự kiện và mức nhạy cảm khi khả thi.
3. Áp MFA/step-up, JIT và approval cho thao tác truy xuất, xuất hoặc hủy lượng lớn log.
4. Ghi audit về chính **hoạt động đọc/xóa/thay policy log** vào kênh độc lập.
5. Hạn chế public endpoint, egress và credential có thể đọc từ tất cả index.
6. Kiểm tra vai trò của bên cung cấp dịch vụ log và nơi lưu trú dữ liệu.

**Tách quyền là phòng vệ chiều sâu**, không phải bằng chứng tuyệt đối rằng log bất biến. Cần kiểm tra khả năng vượt quyền qua owner, superadmin, break-glass và khóa quản trị toàn môi trường.

## 12. Tính bền vững và tính toàn vẹn của audit trail

Một hệ thống quan trọng không thể phụ thuộc hoàn toàn vào một file log cục bộ trong container tự động bị xóa khi pod restart.

### Những mẫu kiến trúc cần đánh giá

| Mẫu | Lợi ích | Giới hạn/rủi ro |
| --- | --- | --- |
| stdout → collector | Dễ triển khai, ít gắn hạ tầng vào app | Process crash, buffer và collector lỗi có thể mất event |
| Local durable buffer | Giảm mất dữ liệu khi mạng lỗi | Disk đầy, credential đọc file, log mất khi host bị phá |
| Transactional outbox | Gắn event với commit nghiệp vụ | Cần publisher/retry, retention outbox, consumer idempotency |
| Central append-only storage | Hạn chế sửa/xóa sau ghi | Quyền admin, retention và khả năng bypass cần review |
| Object lock/immutable storage | Chống xóa/sửa trong thời gian giữ được cấu hình | Khóa sai retention có thể gây rủi ro pháp lý/chi phí |
| Hash chain/signature | Phát hiện chỉnh sửa trong chuỗi event | Nguồn không phát event hoặc khóa ký bị lộ vẫn là rủi ro |
| Dual independent evidence | So sánh từ app, gateway, IAM và DB | Chi phí/độ phức tạp, vẫn có common-mode failure |

### Ba câu hỏi của reviewer

1. **Completeness:** có thể mất event nào khi process, collector, queue hoặc storage hỏng?
2. **Integrity:** ai có thể sửa, xóa, reorder hoặc tạo giả event? Cơ chế phát hiện là gì?
3. **Provenance:** có chứng minh event đến từ thành phần/danh tính đúng và liên kết với commit thật không?

Một điểm lỗi chung đặc biệt nguy hiểm là dùng **cùng IAM principal** cho application, log storage và backup. Kẻ chiếm được credential ấy có thể gây sự cố rồi xóa dấu vết và bản sao phục hồi.

## 13. Độ trễ, thứ tự sự kiện và tính nhất quán thời gian

Trong hệ thống phân tán, các sự kiện có thể đến muộn hoặc sai thứ tự. Đồng hồ giữa các máy có thể lệch. Không nên chỉ sắp xếp theo một timestamp rồi khẳng định timeline chính xác tuyệt đối.

### Tín hiệu nên có

- Timestamp khi event phát sinh theo UTC và timestamp collector nhận.
- Correlation ID/trace ID cho một request; event ID và version cho dedupe.
- Sequence/offset hoặc transaction ID ở nguồn có thứ tự tin cậy khi cần.
- Thông tin clock health và sai lệch đồng bộ thời gian trong phạm vi giám sát.
- Độ trễ pipeline và tỷ lệ event đến muộn theo loại sự kiện.
- Link giữa audit event và nguồn nghiệp vụ đã commit.

### Những phép kiểm tra cơ bản

| Trường hợp | Điều cần chứng minh |
| --- | --- |
| Hai service lệch đồng hồ | Điều tra vẫn suy ra thứ tự quan trọng bằng transaction/version/trace |
| Queue gửi trùng | Phân tích không tính hai lần một hành động |
| Event đến muộn | Alert không bỏ qua sự kiện nguy hiểm hoặc kết luận sai |
| Collector mất kết nối | Buffer/replay hoạt động trong giới hạn và có cảnh báo |
| Missing event ID | Bị phân loại bất thường, không âm thầm biến thành event hợp lệ |
| Event clock nằm trong tương lai | Có chính sách phát hiện drift và xử lý |

**Ví dụ:** audit xác nhận role được cấp lúc 10:00 UTC và bị thu hồi lúc 10:01 UTC; một event sử dụng role đến chậm không tự chứng minh đã có truy cập sau khi thu hồi. Cần liên kết với thời điểm thực thi, policy decision và thứ tự giao dịch đáng tin.

## 14. Khả năng phát hiện: log phải dẫn đến quyết định vận hành

Ghi log mà không có người theo dõi hoặc quy tắc phát hiện sẽ không đáp ứng mục tiêu phát hiện sớm. Trong design review, hỏi **sự kiện nào tạo cảnh báo, ai nhận, làm gì tiếp, dựa trên ngưỡng nào?**

### Ví dụ detection use cases

| Tín hiệu | Rủi ro gợi ý | Cách xử lý |
| --- | --- | --- |
| Nhiều lần login thất bại hoặc MFA fatigue | Credential attack | Giới hạn, điều tra, bảo vệ phiên |
| Cấp admin hiếm gặp/ngoài luồng | Privilege escalation | Xác minh approval, khóa phiên nếu cần |
| Export PII khối lượng lớn | Data exfiltration | Kiểm tra actor, scope, quota, phản ứng sự cố |
| Thay đổi audit pipeline hoặc ngắt gửi log | Che giấu dấu vết | Alert độc lập, điều tra nguyên nhân |
| Thao tác vào backup/KMS bất thường | Chuẩn bị phá hoại hoặc xóa chứng cứ | Xác minh IAM, điều chỉnh quyền, khóa khẩn cấp nếu cần |
| Restore hoặc failover ngoài change window | Rủi ro tampering/resurrection | Approval + kiểm tra checkpoint/policy |
| Error rate tăng sau migration | Lỗi thay đổi schema/policy | Dừng rollout và so sánh canary |
| Quyền truy cập cross-tenant bị từ chối nhiều | BOLA/IDOR probing | Điều tra theo tenant/actor, không nới quyền |

### Đừng tối ưu chỉ một chỉ số

Tỷ lệ log tăng cao có thể là lưu lượng hợp lệ; tỷ lệ alert thấp có thể là pipeline đã hỏng. Một cảnh báo nhiều false positive khiến on-call bỏ qua; một rule quá hẹp bỏ lọt hành vi mới. Review cần kiểm tra chất lượng rule, nguồn dữ liệu, độ trễ, mức ồn và trách nhiệm responder.

Với hành động có hậu quả lớn, nên có **security canary** hoặc test đối chứng để xác minh đường log và alert vẫn hoạt động, không chỉ thấy dashboard “xanh”.

## 15. Logging dưới áp lực: xử lý khi collector, queue hoặc storage lỗi

Một thiết kế logging đáng tin cần có **failure contract**. Nếu log service trả lỗi, điều gì xảy ra với request nghiệp vụ? Nếu queue đã đầy, hệ thống drop dữ liệu nào trước? Nếu audit sink offline, có được tiếp tục cấp admin?

Không có một quy tắc cho mọi loại log:

| Loại tín hiệu | Khi pipeline lỗi | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| Debug/info không trọng yếu | Có thể giảm sampling hoặc drop theo chính sách | Metrics về số event bị drop, cảnh báo |
| Access log thông thường | Buffer có hạn, bảo vệ storage | Quan sát loss rate và kế hoạch khôi phục |
| Security denied event | Cần tối thiểu đủ để phát hiện lạm dụng | Bền vững trong phạm vi hợp đồng, chống làm tràn bằng attacker |
| Privileged grant/revoke audit | Không nên mất sự kiện commit quan trọng | Durable outbox hoặc cơ chế giao dịch tương đương |
| Payment/ledger audit | Phải liên kết được với trạng thái nghiệp vụ chính xác | Atomicity, idempotency, reconciliation |
| Backup/restore control event | Cần chứng minh ai kích hoạt và kết quả | Kênh độc lập, kiểm tra integrity và approval |

### Fail closed có cần áp dụng cho mọi log?

Không. Dừng toàn bộ website vì không thể ghi log debug có thể gây tổn thất lớn và tạo một điểm DoS. Ngược lại, nếu hành động cấp quyền quản trị phải có audit theo chính sách, cho phép commit rồi mất mọi bằng chứng là không chấp nhận được.

**Nguyên tắc review:** phân loại **nghĩa vụ ghi nhận theo loại hành động**, đưa ra lựa chọn cụ thể khi audit không khả dụng và bảo đảm đường lỗi không âm thầm mở rộng quyền.

### Cần quan sát chính pipeline

- Buffer occupancy, disk usage, queue lag và thời gian đợi commit.
- Số bản ghi bị mất, bị từ chối vì sai schema hoặc vượt giới hạn.
- Tỷ lệ retry, DLQ, event duplicate và out-of-order.
- Thời gian từ event xảy ra đến khi alert có thể phát.
- Sự thay đổi cấu hình collector, quyền storage hoặc retention.
- Canary phát sinh sự kiện kiểm thử và đo nó có tới đích đúng hạn.

### Một thiết kế chống log storm

Kẻ tấn công có thể tạo hàng triệu login thất bại để làm đầy storage và đẩy mất những audit khác. Cần **rate limit và aggregation thích hợp cho sự kiện khối lượng lớn**, giới hạn payload, budget theo source, tách tài nguyên cho audit quan trọng, kết hợp alert khi bị flood. Không sampling tùy tiện những bản ghi cần giữ để bảo toàn nghiệp vụ; thay vào đó có thể lưu bằng chứng tổng hợp có đủ nội dung theo yêu cầu đã được review.

## 16. Review backup trước khi bàn đến recovery

**Backup là khả năng khôi phục đã được kiểm chứng**, không phải sự tồn tại của một file snapshot. Backup có thể hỏng, thiếu khóa, mất quan hệ, không đọc được vì version, hoặc nằm trong cùng miền bị chiếm quyền với production.

### Khảo sát từng tập dữ liệu

| Thuộc tính | Câu hỏi review |
| --- | --- |
| Data set | Những database, object, configuration, secret, key reference nào cần khôi phục? |
| Criticality | Dữ liệu ảnh hưởng chức năng nào? Có yêu cầu tính toàn vẹn giao dịch không? |
| Recovery granularity | Cần khôi phục toàn hệ thống, tenant, bảng, file hay theo timestamp? |
| Backup method | Full, incremental, differential, snapshot, PITR, event replay? |
| Consistency | Snapshot phản ánh trạng thái giao dịch và quan hệ dữ liệu nhất quán không? |
| Encryption | Dữ liệu ở trạng thái nghỉ và truyền đi được bảo vệ thế nào? Khóa ở đâu? |
| Access control | Ai tạo, đọc, tải về, phục hồi, sửa retention hoặc xóa backup? |
| Immutability/isolation | Attacker có thể dùng cùng credential xóa production và backup không? |
| Retention | Giữ bao lâu, căn cứ gì, có đối chiếu quyền xóa dữ liệu không? |
| Verification | Checksum, restore test, đối soát nghiệp vụ và thử truy cập sau khôi phục? |

### Bản đồ backup phụ thuộc

~~~mermaid
flowchart TB
    Primary["Production DB + object storage"] --> Snapshot["Snapshots / PITR logs"]
    Snapshot --> Isolated["Backup storage độc lập tương đối"]
    Isolated --> Restore["Restore vào môi trường cách ly"]
    Keys["KMS / key recovery"] --> Restore
    Policies["IAM, policy version, retention/deletion journal"] --> Restore
    Config["Infrastructure config / secrets reference"] --> Restore
    Restore --> Check["Integrity + authorization + privacy checks"]
    Check --> Gate{"Đủ điều kiện mở dịch vụ?"}
    Gate -->|"Không"| Stop["Dừng, điều tra và sửa"]
    Gate -->|"Có"| Active["Khôi phục lưu lượng có kiểm soát"]
~~~

Một bản backup database có thể vô dụng khi **khóa giải mã, cấu hình hoặc identity provider** cần để restore đã bị mất. Review cần kiểm tra trọn chuỗi phụ thuộc, không đánh giá chỉ kích thước và thời gian snapshot.

## 17. RTO, RPO và thứ tự ưu tiên khôi phục

Hai chỉ số thường gặp:

- **RTO (Recovery Time Objective):** thời gian mục tiêu để một dịch vụ/chức năng được phục hồi ở mức chấp nhận.
- **RPO (Recovery Point Objective):** lượng dữ liệu/tương đương khoảng thời gian thay đổi có thể chấp nhận bị mất, đo so với thời điểm sự cố.

Ví dụ giả định: dịch vụ thanh toán đặt RTO là 30 phút và RPO là 5 phút. Nếu sự cố xảy ra lúc 10:00 UTC, theo mục tiêu hệ thống phải phục hồi chức năng đã định nghĩa trong 30 phút, với mất mát dữ liệu không vượt giới hạn tương đương 5 phút. **Đây là mục tiêu**, không phải cam kết thực tế nếu chưa có phép thử tương ứng.

### RTO/RPO không đủ khi đứng riêng

Reviewer phải hỏi:

1. “Phục hồi” nghĩa là UI tải được, API đọc được, hay đã có quyền, ghi và thanh toán đúng?
2. RPO áp cho dữ liệu nào: database, event stream, payment provider, audit, identity changes, deletion journal?
3. Thời gian phát hiện và ra quyết định có tính trong RTO không?
4. Có phụ thuộc DNS, key recovery, IaC, IAM, secret rotation và duyệt thay đổi không?
5. Nếu restore đúng RTO nhưng trả dữ liệu sai tenant hoặc mất audit, điều đó có chấp nhận không?
6. Cần dữ liệu đến thời điểm nào để chứng minh giao dịch không nhân đôi hoặc không bị mất?

### Phân loại dịch vụ theo mức khôi phục

| Luồng nghiệp vụ | Ưu tiên | Kiểm tra sau phục hồi |
| --- | --- | --- |
| Xác thực và authorization | Rất cao nếu bảo vệ mọi luồng | Principal, policy, revocation và tenant isolation |
| Thanh toán và ledger | Rất cao về toàn vẹn | Reconcile giao dịch, idempotency, số dư |
| Dữ liệu người dùng | Cao về privacy | Quyền, trạng thái xóa và tính nhất quán |
| Ghi audit quan trọng | Cao về chứng cứ | Không mất chuỗi sự kiện bắt buộc |
| Search/recommendation | Có thể degrade nếu nghiệp vụ cho phép | Cache không lộ dữ liệu stale, hoạt động core vẫn đúng |
| Thông báo email | Có thể queue | Không gửi trùng hoặc gửi trái consent |

RTO/RPO cần được quyết định cùng chủ sở hữu sản phẩm, vận hành và an ninh; không thể chỉ chọn ngưỡng đẹp trên slide rồi xem như kiến trúc đáp ứng.

## 18. Chọn chiến lược recovery theo loại sự cố

Các loại sự cố có yêu cầu khôi phục rất khác nhau. **Failover** không phải lúc nào cũng là giải pháp cho dữ liệu bị sửa sai hoặc compromise.

| Sự cố | Phương án có thể dùng | Rủi ro cần xác minh |
| --- | --- | --- |
| Một instance crash | Restart/replacement | Session, in-flight work, idempotency |
| Mất một vùng | Failover sang vùng dự phòng | Replication lag, key/policy và data residency |
| Database bị lỗi vật lý | Restore snapshot + WAL/PITR | Consistency, RPO, khóa, transaction |
| Migration hỏng schema | Stop rollout, roll-forward hoặc restore có chọn lọc | Không mất giao dịch mới |
| Ransomware | Isolate, forensic preservation, immutable backup | Backup sạch, credential và trust anchor |
| Tài khoản admin bị chiếm | Revoke, rotate secret, rebuild trust, restore điểm sạch | Quyền bị thay, persistence và log tampering |
| Xóa nhầm dữ liệu | Restore có chọn lọc, replay đúng chính sách | Dữ liệu đã bị xóa hợp lệ không sống lại |
| Policy config sai | Rollback/roll-forward config được duyệt | Không tự mở quyền, có policy version |
| Key/KMS unavailable | DR/replica đã thử nghiệm, khôi phục khóa an toàn | Không xuất khóa gốc/plaintext ra nơi yếu hơn |

### Khôi phục từ nguồn chưa tin là một rủi ro riêng

Nếu primary bị compromise từ nhiều ngày trước nhưng snapshot gần nhất được tạo sau khi attacker đã sửa quyền, restore snapshot ấy có thể **khôi phục cả sự xâm nhập**. Phải có phương pháp xác định **last known good**, bằng chứng thay đổi và đánh giá điểm khôi phục. Có thể cần rebuild image/credential và clean-room restore, không chỉ bật replica.

Một hệ thống đã chạy lại không đồng nghĩa **đã loại bỏ persistence** của kẻ tấn công.

## 19. Recovery graph: khôi phục thành phần nào trước?

Thứ tự khôi phục phụ thuộc vào **đồ thị thành phần hỗ trợ lẫn nhau**. Ví dụ database cần KMS để giải mã; KMS cần policy và operator approval; API cần IdP/policy engine; dashboard cần log để xác minh dữ liệu.

### Dependency graph minh họa

~~~mermaid
flowchart TD
    A["Incident: mất primary region"] --> T["Incident commander / triage"]
    T --> K["Khôi phục trust: IAM, KMS, secrets, certificates"]
    T --> N["Network + DNS + infrastructure baseline"]
    K --> B["Verify backup + restore data"]
    N --> B
    B --> P["Reconcile policy, tenant, deletion journal"]
    P --> Q["Security + data integrity gates"]
    Q --> W["Open limited writes"]
    Q --> R["Open authorized reads"]
    W --> S["Reconcile transactions and queues"]
    R --> S
    S --> U["Canary + gradual traffic"]
~~~

Không thể mặc định có một thứ tự luôn đúng. Một ứng dụng cần đọc cấu hình từ database để bootstrap KMS có thể tạo **vòng phụ thuộc**. Review phải nhận diện vòng như vậy và thiết kế đường bootstrap độc lập, được kiểm soát và diễn tập.

### Câu hỏi về phụ thuộc

- Có thể phục hồi KMS khi identity provider chính offline không?
- Backup metadata, IaC và secret references có sẵn trong môi trường DR không?
- Bản sao DR có policy, certificate, role và data classification đúng không?
- Monitoring ở DR có đủ độc lập để biết recovery thành công?
- Khóa phục hồi có bị lưu cùng backup dữ liệu dưới credential duy nhất không?
- Tác vụ cần phê duyệt có thể được thực hiện khi nhóm sở hữu chính không liên lạc được không?
- Có phương thức break-glass có thời hạn và audit được thử nghiệm hay chỉ viết trong tài liệu?

## 20. Khôi phục an toàn: dữ liệu đúng quan trọng hơn việc API trả 200

**Recovery gate** là tập điều kiện bắt buộc trước khi đưa lưu lượng có đặc quyền hoặc dữ liệu nhạy cảm trở lại.

| Gate | Bằng chứng cần có | Điều không được coi là đủ |
| --- | --- | --- |
| Backup integrity | Checksum/chữ ký/provenance phù hợp và restore test | Chỉ thấy file backup tồn tại |
| Trust restoration | Credential/keys/certificates sạch và đúng scope | Chỉ đổi DNS sang vùng mới |
| Database consistency | FK, transaction reconciliation, row/aggregate checks | DB báo Ready |
| Tenant isolation | Test principal A không đọc dữ liệu B | Chỉ có một query test thành công |
| Authorization | Policy version, role, revocation và decision path hợp lệ | Có token login hợp lệ |
| Privacy | Deletion/retention decisions và các bản sao được áp dụng lại | Dữ liệu nhìn có vẻ đầy đủ |
| Payment integrity | Không có giao dịch duplicate/unknown bị đánh dấu paid | Gateway trả HTTP 200 |
| Audit continuity | Event mới được ghi, liên kết checkpoint đúng | Dashboard có một vài log |
| Dependency safety | KMS, queues, external provider và retry hợp lệ | Health check đơn giản xanh |

Nếu một gate quan trọng chưa đạt, có thể **mở chế độ đọc công khai/degraded** ở phạm vi phù hợp thay vì phục vụ dữ liệu nhạy cảm toàn hệ thống. Không được cho phép request trái quyền chỉ để hoàn thành mục tiêu RTO.

### Phân biệt kiểm tra dữ liệu và kiểm tra quyền

Restore có thể khôi phục đúng tất cả bảng và checksum nhưng dùng policy cũ cho phép một người đã bị thu hồi quyền. Ngược lại, policy đúng nhưng các row bị đổi tenant hoặc số tiền sai cũng không an toàn. Cần kiểm tra **dữ liệu, chính sách và identity context** cùng nhau.

## 21. Backup immutability, isolation và bài toán ransomware

Khi ransomware hoặc quyền admin bị compromise, attacker có thể tìm cách xóa snapshot, disable versioning, thay retention policy hoặc hủy key để không thể phục hồi.

### Những biện pháp cần review

- **Immutable/locked backup** theo khả năng nền tảng, với governance và retention có phê duyệt.
- Phân tách quyền application, backup writer, backup reader, backup delete và restore operator.
- Vùng hoặc tài khoản backup độc lập tương đối với primary; hạn chế common-mode failure.
- Credential và key phục hồi được bảo vệ riêng, có đa bước phê duyệt khi phù hợp.
- Monitoring mọi thao tác thay đổi backup policy, khóa, xóa snapshot và điểm khôi phục.
- Backup catalog/inventory được bảo vệ, tránh tình huống có dữ liệu nhưng mất metadata để restore.
- Kiểm tra định kỳ backup đã được tạo, checksum đúng và **có thể restore**.
- Review chi phí, tính khả dụng và nghĩa vụ xóa/giữ; immutability không cho phép bỏ qua retention vô thời hạn.

### Không coi bản backup mã hóa là bất khả phá hoại

Mã hóa bảo vệ tính bí mật khi backup bị lấy cắp, nhưng nếu attacker có quyền xóa khóa KMS hoặc sửa policy giải mã, backup có thể không dùng được. Tương tự, một backup có object lock nhưng quản trị viên có thể thay toàn bộ vùng DR/DNS vẫn cần các lớp bảo vệ khác.

**Phòng vệ chiều sâu** đòi hỏi không dựa vào một danh tính hoặc một control plane duy nhất để bảo vệ mọi phương án recovery.

## 22. Khóa mật mã và chứng chỉ là một phần của RTO/RPO

Nếu dữ liệu đã mã hóa không thể giải mã, backup đầy đủ vẫn không phục vụ được. Reviewer cần lập bảng:

| Thành phần | Cần khôi phục | Rủi ro |
| --- | --- | --- |
| KMS/HSM key | Vật liệu khóa hoặc quyền sử dụng key theo thiết kế | Khóa bị disable/deleted, không thể phục hồi |
| Envelope encryption | Key ID, wrapped DEK và metadata thuật toán | Thiếu DEK hoặc context khiến ciphertext vô dụng |
| Certificates/PKI | Trust anchor, chain, certificate và danh tính service | Tắt xác minh TLS để “khắc phục nhanh” |
| Secrets | DB credentials, provider keys và policy được phê duyệt | Bản sao secret lỗi thời, lộ quyền production |
| Identity recovery | Account admin, MFA, break-glass, JIT | Quá dễ để attacker giả mạo hoặc quá khó để DR vận hành |
| Key rotation history | Đọc dữ liệu mã hóa bằng phiên bản cũ | Xóa key cũ trước khi dữ liệu hết vòng đời |

### Khi KMS lỗi

Không dùng master key plaintext được đặt sẵn trong config như “bản dự phòng” nếu điều đó phá mô hình bảo vệ. Có thể dùng cơ chế KMS/HSM DR, key recovery hay crypto-erasure **đã được thiết kế và phê duyệt trước**, với audit và separation of duties. Nếu không có đường tin cậy đủ điều kiện, chức năng cần giải mã phải dừng an toàn.

**Kiểm tra quan trọng:** nếu recovery cần một private key hoặc root secret, ai được phép dùng, trong hoàn cảnh nào, và làm sao biết hành động đã xảy ra? Thực hiện recovery mà không có giám sát hoặc phê duyệt thích hợp dễ trở thành cửa hậu.

## 23. Restore và dữ liệu đã xóa: ngăn data resurrection

Một snapshot thường phản ánh dữ liệu tại thời điểm cũ. Sau thời điểm đó, người dùng có thể đóng tài khoản, rút quyền, yêu cầu xóa dữ liệu hoặc thay đổi chính sách retention.

**Data resurrection** là việc bản ghi đã được xóa/thu hồi xuất hiện lại khi restore, replay event hoặc rebuild index.

### Quy trình an toàn

1. Restore backup vào môi trường cách ly, chưa mở public read/write.
2. Nạp bản ghi về các quyết định xóa, thu hồi quyền và retention từ nguồn đáng tin cậy có vòng đời phù hợp.
3. Áp dụng lại các quyết định còn hiệu lực cho dữ liệu đã khôi phục.
4. Rebuild cache, search, warehouse hoặc view phụ thuộc theo trạng thái đã được reconcile.
5. Kiểm tra không có hồ sơ bị xóa tái xuất hiện và không có tenant crossing.
6. Chỉ mở traffic qua recovery gate và audit kết quả.

~~~mermaid
flowchart LR
    Snap["Snapshot cũ"] --> Isolate["Restore cách ly"]
    Journal["Deletion + revocation journal đáng tin"] --> Reapply["Reapply quyết định"]
    Isolate --> Reapply
    Reapply --> Verify{"Đạt privacy + authz gate?"}
    Verify -->|"Không"| Block["Dừng mở truy cập, xử lý sai lệch"]
    Verify -->|"Có"| Rebuild["Rebuild phụ thuộc đúng scope"]
    Rebuild --> Open["Mở dịch vụ có giám sát"]
~~~

### Journal không được trở thành kho PII vĩnh viễn

Deletion/revocation journal có thể chứa định danh chủ thể và phải được bảo vệ theo chính sách: mục đích, thời hạn, phạm vi, quyền truy cập và cách hết hạn. Không giữ marker vô thời hạn chỉ vì “phục hồi về sau có thể cần”.

Nếu backup không thể chỉnh từng bản ghi, cần kiểm soát truy cập và vòng đời backup rõ, kết hợp restore gating. Không tuyên bố “mọi byte dữ liệu đã bị xóa khỏi mọi snapshot ngay lập tức” khi nền tảng không hỗ trợ.

## 24. Restore sau compromise: xác lập điểm sạch và phục hồi niềm tin

Khôi phục một dịch vụ sau ransomware hoặc chiếm quyền khác với failover vì hỏng phần cứng. Nếu credential, artifact deploy, CI/CD hoặc IAM đã bị ảnh hưởng, replica đang chạy có thể mang cùng dấu hiệu compromise.

### Quy trình review theo lớp

- **Evidence preservation:** giữ chứng cứ phù hợp trước khi xóa hoặc ghi đè, theo runbook ứng phó sự cố.
- **Scope assessment:** xác định khoảng thời gian, tài khoản, tài nguyên và loại thay đổi có thể bị tác động.
- **Trust anchor review:** xác minh image/build, code signing, IAM, secrets, certificates, policy và key status.
- **Clean restore:** phục hồi từ nguồn đã được kiểm chứng, tái dựng phần hạ tầng đáng tin thay vì chuyển ngay toàn bộ trạng thái.
- **Credential rotation/revocation:** thu hồi những credential có khả năng bị lấy, kiểm tra persistence và backdoor.
- **Data reconciliation:** đối soát thao tác hợp lệ sau điểm restore và thay đổi độc hại cần loại bỏ.
- **Security validation:** chạy canary quyền, test integrity, log continuity và kiểm tra dependency.
- **Monitoring tăng cường:** quan sát dấu hiệu tái xâm nhập và phân tích nguyên nhân gốc.

**Điểm quyết định:** không chọn “latest backup” chỉ vì nó mới. Backup có thể đã chứa bản ghi giả hoặc quyền độc hại; điểm phục hồi cần được chọn theo bằng chứng và mức độ tin cậy, sau đó xử lý những thay đổi hợp lệ cần giữ.

## 25. Recovery của trạng thái giao dịch không thể chỉ dùng snapshot

Đối với thanh toán, kho hàng, đặt chỗ và workflow bất đồng bộ, snapshot một database có thể không phản ánh kết quả đã commit tại nhà cung cấp bên ngoài.

### Ví dụ timeout thanh toán

1. API gửi yêu cầu capture tiền tới payment provider.
2. Provider thực hiện thành công nhưng mạng đứt trước khi phản hồi.
3. Ứng dụng đánh dấu trạng thái UNKNOWN.
4. Database chính bị lỗi; đội vận hành restore snapshot trước thời điểm gửi capture.
5. Job retry nhìn thấy yêu cầu chưa thực hiện và có thể gửi capture lần hai.

Nếu chỉ restore rồi bật worker, khách có thể bị trừ tiền hai lần. Thiết kế cần **idempotency key, payment attempt ID, đối soát với nhà cung cấp và trạng thái nghiệp vụ rõ**.

### Mô hình trạng thái minh họa

~~~mermaid
stateDiagram-v2
    [*] --> Initiated
    Initiated --> Submitted: Gửi với idempotency key
    Submitted --> Confirmed: Bằng chứng thành công từ provider
    Submitted --> Rejected: Bằng chứng từ chối cuối cùng
    Submitted --> Unknown: Timeout / outcome chưa rõ
    Unknown --> Reconciling: Tra cứu theo provider transaction ID
    Reconciling --> Confirmed: Xác nhận thành công
    Reconciling --> Rejected: Xác nhận thất bại
    Reconciling --> Unknown: Chưa có quyết định đáng tin
~~~

**Không suy diễn UNKNOWN thành FAILED hoặc CONFIRMED** chỉ để vượt qua restore gate. Cần định nghĩa cách reconciliation, số lần retry, trạng thái chờ, nguồn kết quả và cách nhận biết giao dịch trùng.

### Event replay cũng có rủi ro

Một consumer phát lại sự kiện InvoicePaid cũ có thể ghi đè trạng thái mới hoặc làm sống lại hóa đơn đã xóa. Recovery phải áp dụng version/generation, idempotency, chống out-of-order và kiểm tra trạng thái tài nguyên hiện hành.

## 26. Audit của chính hoạt động recovery

Backup và restore là những thao tác có **đặc quyền cao**: có thể đọc nhiều dữ liệu, ghi đè production, khôi phục tài khoản đã thu hồi hoặc thay đổi chính sách.

### Các sự kiện nên có

| Hoạt động | Bằng chứng cần lưu |
| --- | --- |
| Tạo snapshot | Data set, thời điểm, chính sách, checksum/provenance |
| Đổi chính sách backup | Actor, approval, diff, lý do, thời hạn |
| Phục hồi khóa | Người duyệt, key reference, phạm vi, phương thức, kết quả |
| Restore vào môi trường cách ly | Incident/case ID, nguồn, đích, thời điểm, người thực hiện |
| Áp dụng deletion/authorization reconciliation | Policy/journal version, số lượng và lỗi |
| Chạy integrity/security gate | Tên test, kết quả, bằng chứng, người đánh giá |
| Mở production traffic | Decision ID, scope, thời điểm, approver |
| Thu hồi quyền tạm | Credential/role reference, thời điểm, người thực hiện |

Những event này cần được ghi ở **kênh không bị toàn quyền bởi chính actor đang restore** khi hệ thống yêu cầu chống sửa/xóa chứng cứ. Nếu log pipeline chính cũng bị ảnh hưởng, phải có đường audit phục hồi riêng đủ tin.

### Recovery approval không thể chỉ là checkbox

Một lệnh restore production có thể cần separation of duties, xác thực tăng cường, review snapshot và phê duyệt từ người được ủy quyền. Mức kiểm soát tùy tác động; với hoạt động DR khẩn cấp, runbook có thể cho phép break-glass có giới hạn và hậu kiểm, nhưng không được mặc định tắt audit hoặc cấp quyền admin vĩnh viễn.

## 27. Runbook recovery phải có điều kiện dừng và rollback

Một runbook chỉ liệt kê câu lệnh khôi phục sẽ không đủ nếu người vận hành phải tự suy đoán thời điểm nào an toàn để chuyển traffic.

### Cấu trúc runbook khuyến nghị

1. **Trigger và phạm vi:** loại sự cố, data set, tenant, vùng và điều kiện khởi động.
2. **Owner và quyền:** incident commander, operator, approver, các principal được cấp quyền tạm.
3. **Điều kiện tiên quyết:** chứng cứ, khóa, backup catalog, policy, network và môi trường cách ly.
4. **Thao tác theo thứ tự:** mỗi bước có lệnh/kênh thực thi và expected output.
5. **Security gate:** kiểm tra quyền, integrity, deletion, tenant và audit trước khi mở dịch vụ.
6. **Business gate:** số liệu giao dịch, trạng thái thanh toán và các luồng nghiệp vụ quan trọng.
7. **Stop condition:** lỗi nào bắt buộc dừng, escalate, rollback hoặc chuyển chiến lược.
8. **RTO/RPO observation:** thời gian thực tế, lượng dữ liệu cần đối soát, mức chênh so mục tiêu.
9. **Hậu kiểm:** tắt break-glass, rotate credential liên quan, đóng ticket bằng chứng.

### Ví dụ cấu trúc runbook

~~~text
Incident ID: INC-2026-DR-014 (minh họa)
Data scope: billing-primary, region A
Candidate restore point: 09:55 UTC
Isolation: DR private network, user traffic blocked

Preconditions:
  - Backup catalog and checksum = VERIFIED
  - KMS recovery path = VERIFIED
  - Recovery operator approval = VERIFIED

Execute:
  1. Restore transactionally consistent snapshot
  2. Replay allowed transaction logs to checkpoint
  3. Reconcile IAM/policy and deletion decisions
  4. Reconcile external payment attempts
  5. Run tenant-isolation and audit canaries

Gates:
  - Data consistency = PASS
  - Cross-tenant access = DENIED
  - Deletion/revocation replay = PASS
  - Security logging = PASS
  - Business reconciliation = PASS

If any critical gate fails:
  - DO NOT route sensitive production traffic
  - Escalate; preserve evidence; evaluate alternate checkpoint
~~~

Các trạng thái là **điều kiện mẫu**, không khẳng định hệ thống thật đã đạt. Mọi runbook cần được thử nghiệm trên môi trường tương thích với production và cập nhật khi kiến trúc thay đổi.

## 28. Khả năng phục hồi của monitoring và alerting

Trong sự cố lớn, logging và monitoring có thể cùng mất với ứng dụng chính. Nếu đội vận hành chỉ xem dashboard ở cùng vùng bị lỗi, họ không biết việc restore có đúng không.

### Câu hỏi review

- Có kênh status/alert độc lập tương đối với production không?
- Có thể truy cập log, metric và incident tracker khi IdP chính hoặc mạng công ty lỗi?
- Break-glass có được kiểm toán mà không phụ thuộc duy nhất vào log pipeline vừa mất?
- Có thể tạo synthetic requests để kiểm tra quyền, tenant và kết quả nghiệp vụ trên DR?
- Cảnh báo có lọc nguồn bị compromise, tránh dùng dữ liệu giả để công bố phục hồi thành công?
- Có thể chuyển sang observability tối thiểu đã được kiểm chứng mà vẫn bảo vệ secret và PII?

**Không nên tuyên bố “hệ thống an toàn” chỉ vì dashboard không có alert**. Cần kiểm tra đường thu thập đang hoạt động và có sự kiện đối chứng tới đích trong thời gian yêu cầu.

### Kiểm tra end-to-end mẫu

Tạo một principal thử nghiệm không có quyền đọc hóa đơn thuộc tenant khác, gửi request vào DR và xác nhận:

1. Request bị từ chối theo chính sách.
2. Dữ liệu hóa đơn không xuất hiện trong body, header, cache hay log.
3. Security event có actor/resource reference, reason phù hợp và request ID.
4. Event đến hệ thống quan sát độc lập trong độ trễ chấp nhận.
5. Không có đường export/search/download cung cấp cùng dữ liệu qua cách khác.

Đây là phép thử đồng thời **tính đúng của authorization và tính sẵn sàng của logging**.

## 29. Quy trình design review logging và recovery theo từng cổng

Một review tốt cần người chịu trách nhiệm, bằng chứng, mức rủi ro và quyết định. Quy trình minh họa:

~~~mermaid
flowchart TD
    A["Xác định hệ thống, tài sản, mục tiêu"] --> B["Review data flow và trust boundaries"]
    B --> C["Đánh giá logging/audit/telemetry"]
    C --> D["Đánh giá backup/DR/recovery"]
    D --> E["Threat model: lỗi, compromise, data resurrection"]
    E --> F["Xác định bất biến, RTO/RPO và các gate"]
    F --> G["Chạy test/diễn tập và thu bằng chứng"]
    G --> H{"Có rủi ro nghiêm trọng chưa xử lý?"}
    H -->|"Có"| I["Block/conditional approval + owner và deadline"]
    I --> G
    H -->|"Không"| J["Phê duyệt có phạm vi"]
    J --> K["Theo dõi sau triển khai + review định kỳ"]
~~~

### Chuẩn bị trước buổi review

Nhóm phát triển/owner phải cung cấp schema event mẫu, một đường xử lý nghiệp vụ nhạy cảm, sơ đồ backup, quyền IAM, định nghĩa RTO/RPO, kế hoạch restore, kết quả test và bảng các ngoại lệ retention.

### Trong buổi review

Reviewer nên truy vết **một sự kiện thật từ đầu đến cuối**, ví dụ cấp admin: từ request đến policy, commit, outbox, collector, storage, alert và thao tác điều tra. Sau đó truy vết **một lần phục hồi**: từ lựa chọn snapshot đến xác minh dữ liệu, quyền, khóa, audit và mở traffic.

### Sau buổi review

Mỗi phát hiện được ghi với **mô tả, tác động, bằng chứng, owner, phương án, hạn xử lý và điều kiện đóng**. Cần phân biệt:

- **Pass:** yêu cầu đã có bằng chứng đạt.
- **Conditional:** rủi ro chấp nhận tạm thời có căn cứ, người duyệt và điều kiện ràng buộc.
- **Block:** bất biến bảo mật cốt lõi chưa đạt hoặc chưa có bằng chứng quan trọng.
- **Not applicable:** có lý do rõ, không dùng N/A để bỏ qua một rủi ro chưa đánh giá.

Một “pass” chỉ có giá trị trong **phạm vi hệ thống, phiên bản và giả định đã review**; thay đổi topology, IAM, KMS, data residency hoặc retention có thể là trigger review lại.

## 30. Cách chấm mức nghiêm trọng của phát hiện

Đánh giá phải dựa trên **hậu quả và khả năng khai thác/thất bại**, không chỉ mức độ khó sửa. Một rủi ro tác động đến dữ liệu nhiều tenant hoặc khả năng phục hồi sau ransomware có thể nghiêm trọng dù lỗi trông như thiếu một permission.

| Mức | Ví dụ | Hành động đề xuất |
| --- | --- | --- |
| **Critical** | Tài khoản ứng dụng có thể xóa toàn bộ backup, không có bản phục hồi độc lập; policy lỗi cho phép export PII | Chặn phát hành hoặc dừng luồng rủi ro; xử lý và kiểm chứng |
| **High** | Audit cấp admin có thể mất hoàn toàn khi collector offline; restore bỏ qua revocation | Cần giải pháp hoặc kiểm soát bù được phê duyệt trước production |
| **Medium** | Độ trễ log quá lớn, thiếu chỉ số và escalation; DR test chưa bao phủ worker | Có owner, deadline, giám sát và hạn chế phạm vi phát hành |
| **Low** | Log message thiếu chuẩn tên nhưng event đầy đủ, integrity và điều tra vẫn đảm bảo | Cải tiến theo lịch, tránh nợ kéo dài |

Đây là **thang minh họa**, không phải quy tắc chuẩn cho mọi công ty. Một môi trường có yêu cầu compliance hoặc đe dọa cao có thể đặt ngưỡng khác. Cần xem **blast radius, dữ liệu nhạy cảm, khả năng bị tấn công chủ động, detectability và khả năng phục hồi**.

### Bằng chứng của một finding

~~~yaml
finding_id: DR-LOG-017
title: "Privileged grants may commit without durable audit"
scope: "Production role-management API"
category: "logging-integrity"
severity: "high"
evidence:
  - "Fault injection: audit collector timeout after DB commit"
  - "No retryable outbox or durable audit receipt observed"
impact: "Role changes may be untraceable during an outage"
recommendation: "Atomic outbox + verified audit consumer and alert"
owner: "Identity Platform"
status: "open"
closure_criteria:
  - "Commit and audit delivery contract documented"
  - "Fault injection passes for crash and collector outage"
  - "Security review approves evidence"
~~~

Đây là record ví dụ giả định. Không tự kết luận hệ thống thực đang có finding này. Tài liệu review cần dẫn tới test/incident cụ thể và có cách kiểm tra lại sau sửa.

## 31. Ví dụ review xuyên suốt: API cấp quyền và kế hoạch khôi phục

**Bối cảnh:** Một ứng dụng SaaS đa tenant có API quản lý nhân viên. API ghi quyền vào database giao dịch, đồng thời gửi audit bằng HTTP tới collector. Backup database mỗi ngày, lưu cùng cloud account với application. Khi gặp sự cố, runbook restore snapshot rồi đổi DNS sang vùng DR. Không có bước đối soát các quyền đã thu hồi hoặc data deletion requests.

### Các giả định cần xác minh

1. Principal ứng dụng có quyền sửa schema hoặc xóa snapshot không?
2. Collector nhận event sau commit hay trước commit? Có retry bền vững không?
3. Audit log có phân biệt role request, role committed và role denied không?
4. Backup chứa dữ liệu nào, có cả KMS key reference và policy metadata không?
5. RTO/RPO của dịch vụ quản lý quyền là bao nhiêu và đã được thử?
6. Nếu quyền admin bị thu hồi sau snapshot, restore có khôi phục lại quyền đó?
7. Có thể xác định điểm sạch nếu attacker sửa quyền trong nhiều ngày?

### Findings có thể hình thành

| Phát hiện giả định | Rủi ro | Cải tiến |
| --- | --- | --- |
| Audit gửi qua HTTP best-effort không có outbox | Mất bằng chứng thay đổi quyền | Ghi transaction + outbox; retry và đối soát |
| Audit storage cùng quyền admin ứng dụng | Attacker có thể xóa dấu vết | Tách quyền, append-only/immutability khi phù hợp |
| Backup cùng tài khoản và principal có quyền xóa | Lỗi/compromise cùng miền phá cả hai | Backup domain/credential tách, quyền xóa riêng |
| Restore chỉ chạy migration và đổi DNS | Quyền cũ và dữ liệu xóa có thể trở lại | Reapply revocation/deletion journal + gate |
| Không có canary về tenant/isolation | Có thể mở dịch vụ với quyền sai | Test tự động và xác minh policy trước traffic |
| RTO/RPO chưa được đo bằng diễn tập | Chỉ là mục tiêu trên giấy | Tabletop + restore drill + ghi thời gian |

### Kết quả mong muốn

Không cần xây một hệ thống log khổng lồ để pass. Điều quan trọng là **mỗi hành động cấp quyền có chứng cứ đủ tin**, bản backup có thể khôi phục với khóa và policy đúng, hoạt động restore không cho quyền cũ tái xuất hiện, và recovery có các cổng kiểm chứng trước khi mở truy cập nhạy cảm.

## 32. Kiểm thử bắt buộc cho logging

Test phải chứng minh tính đúng của dòng sự kiện trong tình huống thông thường **và thất bại**.

| Test | Cách tạo điều kiện | Kỳ vọng |
| --- | --- | --- |
| Authz deny | Actor không có quyền gọi API nhạy cảm | Không trả dữ liệu; event deny đúng scope |
| Cấp quyền thành công | Commit thay đổi thật | Audit ghi đúng outcome committed |
| Rollback transaction | Cố tình tạo conflict trước commit | Không có event giả báo đã commit |
| Collector downtime | Ngắt kết nối tạm thời | Cơ chế buffer/retry theo hợp đồng, alert |
| Process crash | Dừng process ngay sau commit | Audit bắt buộc vẫn khôi phục qua outbox/durable source |
| Log injection | Input có newline/JSON giả | Event parse được, không tạo event giả |
| Sensitive data | Truyền token/test PII giả trong input lỗi | Không xuất token hoặc PII vào log/trace |
| Duplicate event | Gửi lặp cùng event ID | Consumer xử lý idempotent/không tính hai lần |
| Tampering | Thử sửa/xóa log với app principal | Bị chặn hoặc phát hiện theo mô hình bảo vệ |
| Clock skew | Giả lệch đồng hồ trong giới hạn kiểm thử | Timeline vẫn có bằng chứng sequence/correlation |
| Audit access | Analyst vượt quyền truy vấn tenant khác | Từ chối, ghi lại nỗ lực nếu chính sách yêu cầu |
| Detection canary | Tạo security event kiểm thử được phép | Alert đến đúng kênh và trong độ trễ yêu cầu |

Không chỉ chạy kiểm thử “logger được gọi” với mock. Cần thử đường vận chuyển, storage và quyền ở môi trường gần triển khai thật. Nếu chỉ có unit test, ghi nhận thiếu bằng chứng ở các ranh giới còn lại.

## 33. Kiểm thử bắt buộc cho backup và recovery

| Test | Kịch bản | Bằng chứng cần có |
| --- | --- | --- |
| Restore clean snapshot | Khôi phục vào vùng cách ly | Dữ liệu đọc được và transaction integrity đạt |
| Backup corruption | Cố tình chọn backup không hợp lệ | Recovery gate từ chối, chọn checkpoint khác |
| Key unavailable | KMS hoặc phiên bản key thiếu | Hành vi fail secure, không lộ khóa |
| IAM compromise | App principal thử xóa backup | Bị chặn hoặc giới hạn blast radius |
| Cross-tenant isolation | A thử truy cập dữ liệu B sau restore | Deny trên API, export và search |
| Role revocation replay | Snapshot trước khi quyền admin bị thu hồi | Quyền không sống lại |
| Data deletion replay | Snapshot trước yêu cầu xóa hợp lệ | Dữ liệu không trở lại đường phục vụ |
| Payment unknown | Gateway đã commit, app timeout rồi restore | Không capture lần hai, đối soát có bằng chứng |
| Outbox/queue replay | Message duplicate, out-of-order | Không tạo hiệu ứng trùng hay ghi đè dữ liệu mới |
| Region failover | Chuyển vùng theo runbook | Đạt chức năng quy định, ghi thời gian RTO/RPO thực |
| Compromised snapshot | Điểm mới nhất chứa dữ liệu bị sửa | Chọn điểm sạch có luận cứ, không mở thẳng |
| Post-restore audit | Chạy tác vụ nhạy cảm trên DR | Audit và alert hoạt động qua kênh đáng tin |

### Điều kiện thử nghiệm

- Chọn dữ liệu giả có phân phối và quan hệ gần thực tế; tránh sao production PII vào staging không có biện pháp bảo vệ.
- Đo toàn bộ thời gian, kể cả phát hiện sự cố, cấp quyền, khôi phục trust và xét duyệt.
- Dùng test cases có trạng thái đã xóa, revoked role, client cũ và event chưa xử lý.
- Có **stop conditions** nếu kiểm thử gây nguy cơ ảnh hưởng production.
- Bằng chứng nên là báo cáo test có timestamp, phiên bản, môi trường, kết quả và người xác nhận.

## 34. Metrics, SLO và khả năng phát hiện tiến độ

Reviewer nên yêu cầu các chỉ số **liên kết trực tiếp với mục tiêu bảo mật và khôi phục**, không chỉ một dashboard tổng số log.

| Nhóm | Chỉ số gợi ý | Cách diễn giải |
| --- | --- | --- |
| Log coverage | Tỷ lệ sự kiện bắt buộc được ghi/đối soát | Cần định nghĩa tập sự kiện và test độc lập |
| Audit integrity | Số trường hợp sai checksum, thiếu provenance, thay đổi ngoài luồng | Zero observed không đồng nghĩa không có tấn công |
| Log delivery | P95/P99 time-to-ingest và missing/late events | Quan trọng với detection SLA |
| Privacy | Sự kiện lộ token/PII và số nguồn thiếu redaction | Một leak có thể đòi phản ứng ngay |
| Alert effectiveness | Detection delay, false-positive workload, acknowledgment | Đánh giá theo use case, không chỉ số alert |
| Backup success | Snapshot hợp lệ và restore success rate | Job backup xanh chưa bảo đảm restore được |
| Recovery | RTO thực tế theo bài thử, RPO thực tế theo dataset | So sánh với mục tiêu và nguyên nhân vượt |
| Security gates | Tỷ lệ restore qua authz/privacy/payment checks | Không bỏ qua gate để đạt mục tiêu thời gian |
| Reconciliation | Pending/unknown transactions, deletion replay backlog | Cần deadline và owner |
| DR readiness | Tuổi của lần diễn tập gần nhất, drift với kiến trúc | Bài thử cũ có thể không còn đại diện |

### Đo đúng “thời điểm đã phục hồi”

Khi database khởi động lại lúc 10:20 nhưng người dùng chưa thể đăng nhập, audit chưa hoạt động và giao dịch còn unknown, việc ghi RTO = 20 phút là **không phản ánh dịch vụ đã khôi phục an toàn**. RTO nên được đo đến mốc chức năng đã định nghĩa trong BIA/SLO, với security gates bắt buộc.

**Thời hạn lưu giữ metrics và audit** cũng cần chính sách riêng; không coi mọi dữ liệu quan sát là vô danh chỉ vì đã tổng hợp.

## 35. Bài tập: Review một nền tảng thanh toán đa tenant

### Đề bài

Một công ty vận hành nền tảng thanh toán cho nhiều tenant. Hệ thống có:

- Gateway, Billing API, Authorization service, PostgreSQL, Redis và payment provider.
- Logging từ API ghi stdout; agent ship log đến hệ thống tập trung.
- Audit cấp quyền được ghi trong Billing API ngay trước lệnh UPDATE database.
- Collector không có queue bền, mất log nếu không kết nối.
- App role có quyền đọc/xóa các bản backup trong cùng cloud account.
- Backup PostgreSQL mỗi 6 giờ; KMS key lưu ở chính region production.
- Recovery runbook: restore snapshot gần nhất và mở traffic khi health check API xanh.
- Một số user vừa bị thu hồi quyền export và có yêu cầu xóa dữ liệu sau snapshot gần nhất.
- Payment provider có thể đã xác nhận giao dịch dù API timeout.

**Yêu cầu:**

1. Chỉ ra ít nhất **mười** rủi ro logging và recovery; phân loại theo confidentiality/integrity/availability.
2. Vẽ trust boundary giữa API, collector, log storage, backup/KMS và provider.
3. Đề xuất schema audit tối thiểu để xác nhận thay đổi quyền.
4. Chọn phương án bảo đảm audit tương ứng với database commit.
5. Xác định RTO/RPO cần hỏi owner và hai phép thử đo thực tế.
6. Viết recovery gates bắt buộc trước khi mở traffic nhạy cảm.
7. Đề xuất cách kiểm tra quyền bị revoke, dữ liệu đã xóa và thanh toán unknown.
8. Ghi ba finding có severity, owner và tiêu chí đóng.

### Gợi ý lời giải

| Rủi ro | Nhóm | Biện pháp |
| --- | --- | --- |
| Audit ghi trước commit | Integrity | Audit outcome sau commit/outbox |
| Collector mất log khi offline | Integrity/availability | Buffer bền, retry, DLQ, alert |
| Không xác minh log source | Integrity | Workload identity, signed/verified channel |
| Log có thể chứa token | Confidentiality | Allowlist field và redaction sớm |
| App principal xóa backup | Availability/integrity | Tách quyền và backup isolation |
| KMS phụ thuộc region bị mất | Availability | DR key recovery được duyệt và test |
| Snapshot mỗi 6 giờ có thể không đạt RPO | Integrity/availability | BIA/RPO phù hợp, PITR khi cần và diễn tập |
| Restore chỉ nhìn health check | Confidentiality/integrity | Security gates trước khi mở traffic |
| Quyền export cũ sống lại | Confidentiality | Reapply revocation decisions |
| Dữ liệu đã xóa sống lại | Privacy/confidentiality | Deletion journal, restore gating |
| Payment timeout không rõ kết quả | Integrity | Idempotency và provider reconciliation |
| Backup có thể chứa trạng thái attacker sửa | Integrity | Chọn last known good từ chứng cứ |

**Audit schema:** event ID, actor reference từ danh tính đã xác thực, tenant, action, resource, policy/decision reference, old/new role theo biểu diễn không lộ dữ liệu không cần thiết, outcome committed, request ID, timestamp, source và approval. Cần test crash sau commit để chứng minh event không mất.

**Recovery gates:** backup/key verified; restore cách ly; transaction checks; revoke/deletion decisions applied; cross-tenant authorization denied; payment reconciliation; logging canary pass; người có quyền xác nhận mở lưu lượng.

**RTO/RPO:** xác định riêng cho API đọc, luồng ghi thanh toán, policy/audit và trạng thái giao dịch; đo bằng diễn tập mất region và thử restore có dữ liệu phát sinh giữa hai snapshot. Không tự cho rằng snapshot 6 giờ đáp ứng RPO 6 giờ hoặc ít hơn trong mọi tình huống.

### Ví dụ ba findings có thể ghi

1. **Critical — app role có quyền xóa backup.** Owner: Cloud Security/IAM. Closure: policy role đã giảm quyền, có test principal bị từ chối khi xóa, có ít nhất một đường restore được xác minh độc lập tương đối.
2. **High — audit role grant thiếu atomicity.** Owner: Billing Platform. Closure: transaction + durable outbox, test crash giữa commit và publish, đối soát audit theo transaction.
3. **High — restore không tái áp dụng quyền thu hồi và deletion.** Owner: DR/Data Platform. Closure: runbook có reconciliation, diễn tập snapshot cũ chứng minh dữ liệu không sống lại và actor đã bị revoke không thể export.

### Tiêu chí chấm bài

Một đáp án tốt không chỉ đề xuất thêm log và tăng tần suất backup. Nó phải nêu rõ **sự kiện cần chứng minh, ai có thể sửa/xóa chúng, giới hạn phục hồi, các quyền không được sống lại và kết quả thử nghiệm**. Nếu chỉ đạt health check nhưng bỏ qua tenant, payment hoặc privacy, thiết kế chưa được phê duyệt cho lưu lượng nhạy cảm.

## 36. Checklist review logging và recovery

### A. Logging, audit và phát hiện

- [ ] Có inventory các sự kiện nghiệp vụ/bảo mật quan trọng và mục đích của từng loại.
- [ ] Schema event có actor, action, resource, tenant, result, timestamp, source và correlation khi cần.
- [ ] Outcome phân biệt requested, accepted, committed, denied, failed và unknown.
- [ ] Event quan trọng gắn với commit thật, không phát trước rồi báo thành công giả.
- [ ] Collector/queue/storage có bảo vệ mất event và quan sát delivery lag.
- [ ] Có provenance và integrity controls chống giả/sửa/xóa sự kiện trái phép.
- [ ] Log injection, malicious payload, event schema lỗi và các bản ghi duplicate đã được thử.
- [ ] Log/trace không chứa token, secret, plaintext nhạy cảm hoặc full body không cần.
- [ ] Từng loại log có classification, retention, access scope và xử lý ngoại lệ hợp lệ.
- [ ] App không có quyền xóa log hoặc audit gốc, vai trò analyst/operator được giới hạn.
- [ ] Các thao tác vào log store và thay policy ghi vào audit đáng tin.
- [ ] Detection use cases có rule, owner, kênh alert và kiểm thử canary.
- [ ] Khi logging lỗi, hệ thống vẫn bảo vệ những hành động bắt buộc audit.

### B. Backup, recovery và bảo vệ dữ liệu

- [ ] BIA nêu rõ dịch vụ, dữ liệu cần khôi phục, thứ tự phụ thuộc và hậu quả.
- [ ] RTO/RPO được xác định theo chức năng và data set, có owner phê duyệt.
- [ ] Backup bao phủ dữ liệu, cấu hình, key references, metadata và dependency thiết yếu.
- [ ] Đã có thử restore từ backup thực và kiểm tra transaction/data consistency.
- [ ] Backup có mã hóa, retention, quyền hạn chế và isolation phù hợp.
- [ ] Credential ứng dụng không thể phá hủy tất cả backup/khóa phục hồi.
- [ ] Key/KMS/PKI/IdP có phương án phục hồi được diễn tập, không hạ bảo mật.
- [ ] Kịch bản hỏng vùng, migration lỗi, ransomware và compromise đã được phân biệt.
- [ ] Có tiêu chí chọn last known good, không mặc định backup mới nhất là sạch.
- [ ] Restore vào môi trường cách ly và dùng gate trước khi mở production.
- [ ] Có reapply quyền đã thu hồi, deletion/retention decisions và tenant checks.
- [ ] Payment/inventory/queue được đối soát với external source và xử lý idempotent.
- [ ] Search/cache/warehouse và replay không làm dữ liệu cũ tái xuất hiện.
- [ ] Runbook có điều kiện dừng, escalation, quyền JIT, audit và hậu kiểm.
- [ ] Trạng thái monitoring/audit trên DR được test bằng canary end-to-end.
- [ ] Có đo RTO/RPO thực tế, lưu evidence và xử lý sai lệch.

### C. Quyết định cuối cùng của review

- [ ] Mỗi rủi ro có severity, owner, phương án xử lý và closure criteria.
- [ ] Các security invariants được xác minh bằng test, không chỉ từ sơ đồ.
- [ ] Không còn finding critical chưa xử lý khi phát hành chức năng nhạy cảm.
- [ ] Nếu conditional approval, có người phê duyệt, phạm vi, deadline và giới hạn rõ.
- [ ] Các thay đổi lớn về IAM, KMS, storage, policy, backup hoặc tenant model sẽ kích hoạt review lại.

## 37. Kết luận

**Review logging và recovery** không chỉ hỏi hệ thống có ghi log và có tạo backup hay không. Buổi đánh giá phải xác định liệu sự kiện có **đúng, đủ, bảo vệ được và dùng được khi điều tra**; liệu backup có **khôi phục được bằng quyền và khóa còn tin cậy**; và liệu quá trình đưa dịch vụ trở lại có giữ nguyên **authorization, tenant isolation, privacy, tính toàn vẹn giao dịch và audit**.

Một hệ thống được thiết kế an toàn khi sự cố ở một lớp không làm toàn bộ chứng cứ mất đi, một đường khôi phục không tạo quyền vượt mức, và một snapshot cũ không tự đưa dữ liệu đã xóa trở lại. Các nguyên tắc **least privilege, secure by default, defense in depth và fail secure** phải được thể hiện bằng điều kiện vận hành và phép thử rõ ràng.

Ba câu hỏi kết thúc mọi design review là: **Nếu sự cố xảy ra, ta sẽ biết điều gì đã thật sự xảy ra bằng chứng cứ nào? Ta có thể khôi phục những dữ liệu và chức năng nào trong giới hạn đã cam kết? Và trước khi mở lại truy cập, làm sao chứng minh hệ thống vẫn thực thi đúng các ranh giới tin cậy?** Khi có lời giải cụ thể, có owner và có bằng chứng kiểm chứng, kiến trúc mới sẵn sàng cho vận hành an toàn.
