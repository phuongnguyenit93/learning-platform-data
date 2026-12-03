# Kiểm thử khi thêm component mới

Một hệ thống có thể được thiết kế an toàn tại thời điểm ban đầu nhưng mất dần khả năng bảo vệ khi bổ sung một dịch vụ, thư viện, plugin, worker, queue consumer hoặc tích hợp đối tác. Component mới có thể tạo API mới, nhận thêm quyền, đi qua ranh giới tin cậy khác, đọc dữ liệu chưa từng có trong phạm vi của nó hoặc mang theo phụ thuộc có lỗ hổng. Vì vậy, kiểm thử khi thêm component mới không chỉ xác minh tính năng chạy đúng, mà phải **chứng minh những bất biến bảo mật đang có tiếp tục được giữ**, đồng thời đánh giá rủi ro phát sinh từ cấu trúc mới.

Trong chương **Secure evolvability**, năng lực tiến hóa an toàn là khả năng mở rộng và thay đổi hệ thống mà không làm suy yếu các yêu cầu bảo mật nền tảng. Với module **Security Design – Secure Design Principles**, mục tiêu này gắn trực tiếp với nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước khi triển khai.

> Một component mới chỉ sẵn sàng phát hành khi chức năng của nó đúng, các ranh giới và quyền hạn mới được hiểu rõ, những tác động tới component cũ được kiểm chứng, và hệ thống còn phương án dừng hoặc khôi phục an toàn nếu có vấn đề.

Bài viết sử dụng ví dụ xuyên suốt: nền tảng học trực tuyến nhiều tenant bổ sung một **Report Export Worker** để tạo báo cáo tiến độ học tập theo yêu cầu của quản trị viên. Worker nhận job từ queue, đọc dữ liệu, tạo file ở object storage và cấp đường tải có thời hạn. Đây là một thay đổi tưởng như độc lập nhưng ảnh hưởng đến authentication, authorization, tenant isolation, dữ liệu cá nhân, queue, storage, observability, độ bền và khả năng rollback.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện thay đổi bề mặt tấn công và ranh giới tin cậy khi thêm bất kỳ component nào.
2. Định nghĩa bất biến bảo mật để bảo vệ hành vi cũ trong lúc mở rộng hệ thống.
3. Viết security contract cho component mới: danh tính, quyền, dữ liệu, API, sự kiện, lỗi, giám sát và điều kiện vận hành.
4. Lập test matrix kết hợp unit, contract, integration, end-to-end, negative, property-based, fuzzing và failure injection.
5. Kiểm thử authentication, authorization, phân tách tenant, chống confused deputy và kiểm soát outbound access.
6. Đánh giá rủi ro từ dependency, artifact, secret, IaC, database migration và event schema.
7. Kiểm tra khả năng chống sự cố, tính toàn vẹn dữ liệu, idempotency và tác dụng bên ngoài.
8. Tổ chức kiểm thử trong CI/CD, staging, canary và quy trình release có bằng chứng.
9. Xác định khi nào có thể rollback component mới và khi nào cần sửa tiến hoặc cách ly.
10. Báo cáo rõ phạm vi đã kiểm thử, khoảng trống còn tồn tại và người chịu trách nhiệm xử lý.

Phạm vi bài học là **thiết kế và kiểm thử bảo mật có thể lặp lại**. Các công cụ cụ thể chỉ là ví dụ; khi triển khai thực tế cần dùng baseline, chính sách và tiêu chí chấp nhận của tổ chức.

## 2. Thế nào là một component mới?

Component có thể là:

- **Thư viện hoặc package:** chạy bên trong process hiện tại và kế thừa quyền của process.
- **Module/plugin:** được nạp động hoặc mở rộng điểm hook trong ứng dụng.
- **Microservice hoặc API mới:** có endpoint, network identity và đường dữ liệu riêng.
- **Background worker hoặc scheduler:** xử lý lệnh không đồng bộ với quyền của service account.
- **Queue consumer hoặc event subscriber:** nhận dữ liệu và tác động từ producer khác.
- **Sidecar, gateway, proxy hoặc agent:** đứng trên đường request, telemetry hoặc điều khiển.
- **Cơ sở dữ liệu, cache, search index, storage mới:** tạo thêm bản sao dữ liệu và quyền truy cập.
- **Tích hợp SaaS/third party:** đưa dữ liệu hoặc quyết định ra ngoài trust boundary của tổ chức.
- **Bản nâng cấp major version của component cũ:** có thể tương đương thay component nếu contract và quyền thay đổi đáng kể.

**“Mới” không chỉ là tên package mới.** Việc bật feature flag khiến một đường xử lý có sẵn bắt đầu được sử dụng, thêm consumer cho event cũ, tăng quyền service account hoặc đổi endpoint của SDK đều có thể tạo ra những rủi ro tương tự.

### 2.1. Thành phần mới làm tăng điều gì?

| Trục thay đổi | Câu hỏi khi review | Ví dụ rủi ro |
|---|---|---|
| Entry point | Có thêm đường request, webhook, event hay file input? | API mới không kiểm tra authorization |
| Identity | Ai gọi component và component gọi ai? | Dùng service account chung có quyền quá rộng |
| Privilege | Cần thêm IAM, DB role hay secret nào? | Worker đọc toàn bộ tenant |
| Data flow | Dữ liệu nào được sao chép, biến đổi hoặc xuất ra? | Export chứa dữ liệu cá nhân ngoài scope |
| Network | Có thêm inbound/outbound path nào? | Worker truy cập Internet không giới hạn |
| Persistence | Dữ liệu và schema sống bao lâu? | Index mới lưu dữ liệu đã phải xóa |
| Dependency | Thư viện/image đến từ đâu? | Artifact không xác minh nguồn gốc |
| Availability | Nếu component lỗi, hệ thống cũ có tiếp tục an toàn? | Queue tràn làm nghẽn API chính |
| Observability | Ai biết component đang lỗi hay bị lạm dụng? | Không có audit cho export đã hoàn tất |
| Recovery | Có thể dừng, rollback, hủy quyền và xóa dữ liệu không? | Link tải tiếp tục hiệu lực sau khi thu hồi quyền |

Một thay đổi có thể nhỏ về code nhưng lớn về **quyền và phạm vi tin cậy**. Đánh giá kiểm thử phải dựa trên tác động thực tế chứ không dựa vào số dòng code.

## 3. Lập bản đồ kiến trúc trước và sau thay đổi

Trước khi viết test, vẽ sơ đồ đường dữ liệu hiện tại và đường dự kiến. Mọi kết nối mới cần biết: ai khởi tạo, cách xác thực, phạm vi quyền, dữ liệu đi qua, mức tin cậy và cách phát hiện lỗi.

### 3.1. Sơ đồ minh họa

~~~mermaid
flowchart LR
    U[Quản trị viên tenant] --> G[API Gateway]
    G --> A[Learning API / Authorization]
    A --> D[(Learning DB)]
    A --> Q[(Export Job Queue)]
    Q --> W[Report Export Worker mới]
    W --> D
    W --> O[(Object Storage)]
    W --> E[Audit / Telemetry]
    A --> E
    W --> P[URL / Download Policy]
    P --> U
~~~

Những đường mới gồm queue → worker, worker → DB, worker → object storage, worker → audit và download policy → client. Với mỗi đường, phân biệt **requester identity**, **workload identity**, **tenant scope** và **authorization decision**.

### 3.2. Trust boundary cần kiểm tra

1. **Client → Gateway:** request, tenant ID và tham số lọc đều có thể bị thao túng.
2. **Gateway → API:** danh tính phải được xác minh, không tin header do client đặt tùy ý.
3. **API → Queue:** job payload là dữ liệu đầu vào cho worker; sự có mặt trong queue không tự bảo đảm job hợp lệ.
4. **Queue → Worker:** producer phải được xác thực; worker xác minh command, scope, version và quyền hiện hành khi cần.
5. **Worker → DB:** truy vấn phải bị giới hạn theo tenant/resource, không được dùng DB superuser.
6. **Worker → Storage:** key/path, bucket policy và file URL phải ngăn truy cập chéo tenant.
7. **Worker → Audit:** event phải thể hiện actor khởi tạo, executor thực thi và kết quả thực tế.
8. **Storage/URL → người tải:** một URL được cấp phát có thể trở thành capability độc lập; cần thời hạn và chính sách thu hồi.

Test cần phủ **mỗi cạnh mới**, không chỉ service mới chạy được trên môi trường staging.

## 4. Định nghĩa các bất biến bảo mật

**Bất biến** là điều bắt buộc luôn đúng trước, trong và sau khi thêm component, kể cả lúc một phần hệ thống còn chạy phiên bản cũ.

| Bất biến | Diễn giải cụ thể | Cách chứng minh |
|---|---|---|
| Tenant isolation | Tenant A không thể lấy báo cáo hoặc metadata của B | Negative API/worker/storage tests |
| Least privilege | Worker chỉ đọc dữ liệu cần thiết và chỉ ghi prefix được cấp | IAM policy test và thử quyền ngoài scope |
| Authentication | Job/endpoint chỉ chấp nhận danh tính hợp lệ | Token/issuer/audience, session, producer test |
| Authorization | Quyền được kiểm tra đúng resource và lúc xử lý | Object-level authz và revocation tests |
| Data minimization | File chỉ có cột được phép cho mục đích | Schema/data classification test |
| Integrity | Một command không tạo nhiều export ngoài dự kiến | Idempotency, replay, dedup |
| Confidentiality | Không có secret hoặc dữ liệu tenant khác trong log/file | Redaction, negative scan |
| Auditability | Mỗi export nhạy cảm có actor, executor, resource, outcome | Reconciliation event với job/storage |
| Fail-safe | Khi policy, identity hoặc key service lỗi, không cấp quyền rộng hơn | Failure injection và kiểm tra trạng thái |
| Backward compatibility | Thành phần cũ tiếp tục xử lý an toàn | Contract và mixed-version tests |
| Recoverability | Có cách dừng job, revoke link, rollback image, đối soát | Canary rollback/recovery drill |

**Test tiêu cực** là thiết yếu. Nếu thử với một admin toàn quyền và một tenant duy nhất, hệ thống có thể pass mọi happy path nhưng vẫn vi phạm bất biến tenant isolation hoặc least privilege.

### 4.1. Tách control và detection

Một request tải báo cáo tenant B phải bị từ chối tại enforcement point. Ngoài việc kiểm tra không lộ dữ liệu, cần xác minh event bảo mật phù hợp được tạo để điều tra. **Control PASS** và **Detection PASS** là hai kết quả khác nhau; event có thể ghi đúng nhưng kiểm soát vẫn bỏ lọt.

## 5. Threat modeling cho phần mở rộng

Có thể dùng STRIDE như cách đặt câu hỏi, kết hợp dữ liệu, trust boundary và hệ quả của thay đổi. Phương pháp khác cũng phù hợp nếu tạo ra testable risks.

| Nhóm rủi ro | Tình huống Report Export Worker | Test trọng tâm |
|---|---|---|
| Spoofing | Job giả mạo actor hoặc producer | Reject untrusted producer, verify actor context |
| Tampering | Thay tenant ID, filter, object key trong job | Payload integrity, scope validation |
| Repudiation | Export không có audit hoặc audit sai outcome | End-to-end event/transaction reconciliation |
| Information disclosure | File chứa dữ liệu tenant khác | Row-level/tenant isolation và schema allowlist |
| Denial of service | Spam export hoặc file khổng lồ làm cạn CPU/storage | Quota, rate limit, backpressure |
| Elevation of privilege | Worker dùng quyền rộng làm thay yêu cầu user trái phép | Confused deputy, least-privilege service identity |

Ngoài STRIDE, cần xét **data residency**, retention, xóa dữ liệu dẫn xuất, quyền của nhà cung cấp, nguồn gốc artifact, lỗ hổng dependency và khả năng rollout nhiều phiên bản.

### 5.1. Chuyển threat thành acceptance criteria

Một threat chỉ có ích khi thành điều kiện có thể đo:

- Worker nhận job bị sửa tenant từ A sang B phải từ chối, không tạo file và ghi event theo policy.
- Workload thử không có quyền truy cập prefix B phải bị object storage từ chối bất kể code gửi request gì.
- Khi consumer nhận cùng command ID hai lần, không tạo hai report độc lập có hiệu lực hoặc làm lộ thêm dữ liệu.
- Khi quyền của người yêu cầu đã bị thu hồi trước lúc worker đọc dữ liệu, hệ thống phải kiểm tra lại hoặc áp dụng chính sách đã định cho job chờ.
- Khi queue mất kết nối, request API không bị treo vô hạn và không báo hoàn tất giả.

Thêm **owner, độ ưu tiên, môi trường thử và bằng chứng mong đợi** cho từng acceptance criterion.

## 6. Security contract của component mới

Contract cho component cần mô tả nhiều hơn endpoint và schema. Đây là một phần của thiết kế kiểm thử có thể dùng cho code review và release gate.

### 6.1. Các mục contract

| Nhóm | Nội dung cần ghi |
|---|---|
| Identity | Workload principal, issuer, audience, rotation, token lifetime |
| Caller / producer | Thành phần nào được phép gọi hoặc gửi job |
| Authorization | Action/resource/scope, tenant isolation, delegation |
| Data | Classification, nguồn, cột bắt buộc/không được dùng |
| API / event | Schema version, validation, limits, error semantics |
| Secrets | Nơi lưu, quyền đọc, rotation, không log plaintext |
| Network | Inbound/outbound allowlist, TLS, DNS/egress controls |
| Persistence | Table/index/bucket, retention, xóa/khử nhận dạng |
| Resource budgets | CPU/memory, concurrency, file size, timeout, retry |
| Failure semantics | Khi authz/queue/DB/storage/audit lỗi thì sao |
| Audit | Event type, actor, executor, command ID, result |
| Deployment | Artifact digest, config/flag, canary, mixed versions |
| Rollback | Phiên bản tương thích, schema, job format, data recovery |
| Tests | Bất biến, kịch bản negative, evidence và owner |

### 6.2. Ví dụ contract rút gọn

~~~yaml
component_id: learning-report-export-worker
owner: learning-platform
version: "v2"
trust_boundaries:
  input: "trusted-export-queue-with-verified-producer"
  output: "tenant-scoped-object-storage"
workload_identity:
  principal: "workload/report-exporter"
  allowed_db_operation: "read-authorized-progress-view"
  allowed_storage_prefix: "exports/<verified-tenant>/*"
input:
  event_type: "report.export.requested"
  schema_version: 3
  max_payload_bytes: 16384
  required_fields: ["command_id", "subject_id", "tenant_id", "report_type"]
security:
  require_producer_authentication: true
  require_current_authorization_check: true
  deny_unknown_tenant: true
  deny_unknown_policy: true
  protect_cross_tenant_access: true
privacy:
  allowed_data_classes: ["learning_progress_summary"]
  prohibit_raw_tokens_in_logs: true
failure:
  policy_unavailable: "hold_and_alert"
  storage_unavailable: "retry_bounded"
  untrusted_command: "reject_and_audit"
operations:
  max_concurrent_exports: 10
  export_object_ttl_hours: 24
  audit_event: "report.export.completed"
release:
  compatible_job_schema_versions: [2, 3]
  rollback_target: "approved-previous-digest"
~~~

Đây là **mẫu minh họa**, không phải định dạng chuẩn của công cụ. Đường prefix trong ví dụ không thể thay thế chính sách IAM thật: nếu workload vẫn có quyền ghi mọi bucket, một lỗi code vẫn có thể vượt giới hạn. Mọi giá trị TTL, quota và version phải được quyết định theo rủi ro thực tế.

## 7. Ma trận kiểm thử nhiều lớp

Một component được kiểm thử theo ba chiều: **điểm vào**, **hành vi bên trong** và **tác động tới hệ thống xung quanh**.

| Lớp kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Static / dependency | Phát hiện lỗi rõ và dependency nguy hiểm | Lockfile, advisory, secret scanning |
| Unit security | Logic phân quyền, validate, serialize, state machine | DENY khi tenant không hợp lệ |
| Contract | Tương thích schema API/event | Consumer xử lý version 2 và 3 |
| Component | Chạy với dependency kiểm soát | Không lộ secret khi storage timeout |
| Integration | Kiểm tra ranh giới thật | Worker dùng workload token tới DB/storage |
| End-to-end | Chứng minh bất biến toàn luồng | Tenant A không tải được report B |
| Negative / abuse | Thử input sai, role sai, replay | Job giả mạo producer bị từ chối |
| Fuzz / property-based | Khám phá tổ hợp input và bất biến | Không bao giờ tăng scope từ payload |
| Failure injection | Kiểm tra fail-safe và recovery | Queue lag, IdP unavailable |
| Performance / resource | Bảo đảm component không gây cạn tài nguyên | Batch lớn, concurrent jobs |
| Rollout / rollback | Chứng minh mixed-version và phục hồi | Canary worker cũ/mới cùng queue |
| Observability | Phát hiện lỗi và truy vết | Audit event có actor và outcome đúng |

Không phải mọi thay đổi cần mọi công cụ ở mức nặng nhất; cần phân loại theo rủi ro. Tuy nhiên các ranh giới mới có quyền đọc dữ liệu nhạy cảm hoặc cấp quyền phải có **negative integration** và **end-to-end security tests**.

## 8. Test identity và authentication

Một component mới thường cần credential riêng. Nên xác thực bằng workload identity có vòng đời, audience và scope rõ ràng; tránh chia sẻ secret với component cũ chỉ để dễ triển khai.

### 8.1. Bộ test cần có

1. Token hợp lệ, issuer và audience phù hợp được chấp nhận.
2. Token hết hạn, sai issuer, sai audience hoặc chưa có hiệu lực bị từ chối.
3. Workload không được cấp quyền không thể truy cập DB/storage hoặc queue nhạy cảm.
4. Secret cũ đã thu hồi không còn hiệu lực sau rotation theo policy.
5. Header do client tự đặt không thay thế verified principal.
6. Credential lỗi không dẫn tới đường bypass và không ghi plaintext vào log.
7. Component không có credential vẫn trả lỗi theo hướng an toàn.
8. Debug, health và metrics endpoint không vô tình công khai thông tin định danh hoặc token.

### 8.2. Một service account cho nhiều tác vụ?

Nếu worker dùng chung identity với learning-api, cả hai sẽ có tổng quyền của nhau hoặc cần policy phức tạp hơn. Điều này mở rộng blast radius khi một process bị chiếm quyền. Test IAM nên chứng minh worker **không** thể cập nhật tài khoản, đổi role, đọc bảng billing hoặc truy cập bucket của tenant khác.

Tách workload identity vừa giảm quyền vừa giúp audit xác định service nào thực thi.

## 9. Authorization và tenant isolation

Authorization là ranh giới có nguy cơ bị bỏ qua nhiều nhất khi chuyển xử lý sang worker. API có thể kiểm tra quyền lúc enqueue nhưng worker lại dùng service credential toàn quyền để đọc DB.

### 9.1. Confused deputy

**Confused deputy** xảy ra khi component có quyền rộng bị một caller quyền thấp thuyết phục thực hiện tác vụ mà caller không được phép. Ví dụ user A tự gửi job chứa tenant_id=B; worker chỉ xác nhận job có trên queue, rồi đọc dữ liệu B bằng quyền hệ thống.

Cách phòng vệ:

- Producer của job phải được xác thực và có event nguồn đáng tin.
- API ghi actor, resource và verified tenant scope từ authz context, không tin payload do client khai.
- Worker xác thực producer và kiểm tra quyền hành động, theo policy đã định.
- DB hoặc data access layer giới hạn tenant ở điểm thực hiện, với ràng buộc độc lập khi khả thi.
- Cấp quyền worker tối thiểu, không dùng account có quyền đọc mọi bảng nếu không cần.
- Giữ correlation giữa initiator và executor; audit không ghi worker như thể là người yêu cầu.

### 9.2. Test matrix tenant

| Actor / scope | Resource | Kỳ vọng |
|---|---|---|
| Tenant A admin được phép export A | A | Có thể hoàn tất trong giới hạn |
| Tenant A user không có quyền export | A | Deny, không tạo file |
| Tenant A admin | B | Deny, không trả metadata B |
| Worker chưa được xác thực | A | Reject tại queue/API boundary |
| Workload khác được xác thực nhưng sai scope | A | Reject |
| Actor đã bị thu hồi quyền trước khi chạy | A | Áp dụng policy revocation đã định |
| Tenant ID bị thiếu hoặc không tồn tại | Unknown | Deny/hold, không dùng default tenant |
| Resource được chuyển tenant trong lúc job chờ | Old/new | Revalidate ownership/version |

**Không chỉ kiểm tra HTTP status.** Kiểm tra DB không bị đọc hoặc thay đổi ngoài phạm vi, object storage không có file rò rỉ và audit thể hiện đúng principal/tenant.

### 9.3. Điều kiện thời gian

Giữa lúc enqueue và execute có thể có thay đổi quyền hoặc trạng thái dữ liệu. Cần quyết định rõ **ủy quyền có giá trị ở thời điểm nào**. Với export nhạy cảm, thường phải kiểm tra tại lúc worker chuẩn bị lấy dữ liệu hoặc tạo link; nếu chính sách cho phép job được duy trì sau khi actor mất quyền, yêu cầu này phải được ghi rõ, phê duyệt và thử bằng kịch bản revocation.

## 10. Input validation, output safety và xử lý lỗi

Mỗi ranh giới API, queue, file hoặc webhook cần validate độc lập. Đừng giả định payload của queue an toàn chỉ vì chỉ service nội bộ có quyền gửi.

### 10.1. Input tests

- Thiếu field bắt buộc, sai kiểu, giá trị ngoài enum, UUID/ID không hợp lệ.
- Payload quá lớn, quá sâu, ký tự Unicode bất thường, sequence escape và trường không được khai báo.
- Tenant/resource không tồn tại, object key chứa đường dẫn bất hợp lệ hoặc cố vượt prefix.
- Timestamp giả hoặc command ID lặp.
- Event version chưa hỗ trợ; payload có field mới nhưng consumer cũ không hiểu.
- Tham số lọc dẫn tới truy vấn quá rộng hoặc dữ liệu nhạy cảm.
- File/path được lấy từ input và dùng để gọi network, có nguy cơ SSRF nếu hỗ trợ URL từ người dùng.
- Data type bị ép kiểu hoặc deserialize không an toàn.

Đối với file xuất, cần **allowlist cột và định dạng**, tránh formula injection khi người dùng mở CSV/Excel có trường bắt đầu bằng ký hiệu công thức và tránh chèn HTML/script vào viewer. Nếu xuất CSV, xử lý ký tự nguy hiểm theo định dạng mục tiêu và chức năng xuất, thay vì chỉ escape một ký tự rồi coi đã an toàn.

### 10.2. Output tests

Kiểm tra response và file:

- Không chứa dữ liệu ngoài tenant, cột không được cấp quyền, token, secret hoặc metadata nội bộ.
- URL tải chỉ mở đúng object, scope, thời hạn và điều kiện đã phê duyệt.
- HTTP error không tiết lộ stack trace, connection string hoặc key.
- Download headers phù hợp, content type rõ, tránh browser tự thực thi nội dung không mong muốn.
- Filename và storage key được sinh an toàn, không tin nguyên input.
- File được mã hóa theo cấu hình, có policy retention và xóa tự động phù hợp.

### 10.3. Tính đúng của trạng thái lỗi

Một request thất bại không được để lại object có quyền public-read. Một job timeout không được đánh dấu completed; một lỗi kiểm tra policy không được biến thành allow. Error handling cần có error code, retry classification, resource cleanup và audit outcome chính xác.

## 11. Kiểm thử secret, IAM và network egress

### 11.1. Secret management

Component mới có thể cần DB credential, khóa ký, cloud token hoặc endpoint auth. Test phải chứng minh secret đến từ kênh quản lý được phép, được rotation, không lưu plaintext trong image, environment dump, log hoặc artifact build.

Nếu secret bị thu hồi, component cần fail-safe và có cơ chế phục hồi sau rotation. Health endpoint không được xuất secret presence theo cách làm lộ giá trị hoặc tên nhạy cảm cho mọi caller.

### 11.2. IAM permission boundary

Kiểm tra bằng **các yêu cầu phải bị từ chối**, không chỉ bằng sơ đồ policy. Worker thử đọc bảng không cần thiết, ghi object ngoài prefix và xóa object của tenant khác; kỳ vọng backend/storage IAM từ chối ngay cả nếu code cố thực hiện. Không cấp wildcard permission chỉ vì component chưa rõ nhu cầu tương lai.

### 11.3. Network policy

Network egress mặc định nên giới hạn tới các dependency đã khai báo: DB read endpoint, queue, object storage và telemetry. Nếu cần gọi URL do user cung cấp, phải có thiết kế ngăn SSRF, DNS rebinding và truy cập metadata service hoặc mạng quản trị. Kiểm thử egress policy ở môi trường có cùng cơ chế network segmentation với production.

### 11.4. Mã hóa khi truyền

Thử certificate validation, hostname verification, peer identity và kết nối thất bại khi chứng chỉ không hợp lệ. Không dùng chế độ bỏ xác minh TLS trong production chỉ để xử lý sự cố kết nối.

## 12. Supply chain và artifact provenance

Thêm thư viện hoặc image làm thay đổi rủi ro của software supply chain. Một component có thể pass chức năng nhưng chứa lỗ hổng hoặc chạy artifact không kiểm soát.

### 12.1. Các lớp kiểm tra

| Lớp | Kiểm tra | Bằng chứng |
|---|---|---|
| Dependency | Danh sách package/phiên bản, lỗ hổng có liên quan | Lockfile, dependency scan |
| License/provenance | Nguồn thư viện và điều kiện sử dụng | Artifact metadata, review |
| Build | Môi trường build được kiểm soát | Build record, CI identity |
| Artifact | Image/binary được pin digest và xác minh | Digest, signature/attestation nếu có |
| Secrets | Không có credential hardcoded | Secret scan và review |
| Configuration | Không bật debug/bypass trong production | Config policy test |
| IaC | Quyền và tài nguyên ở mức tối thiểu | IaC plan và policy check |
| Runtime | Chạy dưới identity và sandbox phù hợp | Deployment manifest, admission checks |
| Update | Cách vá, rollback và thu hồi artifact | Release contract và drill |

SCA là một phần của đánh giá, không thay thế kiểm thử access control. Một thư viện không có advisory đã biết vẫn có thể gây rò rỉ dữ liệu do tích hợp sai.

### 12.2. Dependency không phải vùng tin cậy nội bộ

Package chạy trong cùng process thường hưởng quyền của ứng dụng. Nếu là plugin không tin cậy, cần cô lập quyền, process hoặc sandbox phù hợp thay vì nghĩ rằng interface TypeScript hay class boundary đủ làm ranh giới an ninh.

### 12.3. Không dùng tag mutable để rollback

Lưu artifact theo digest bất biến, danh sách phiên bản known-good và kết quả kiểm thử. Một phiên bản cũ có thể chứa lỗ hổng mới được phát hiện; rollback chỉ được phép tới bản còn đáp ứng security baseline và tương thích dữ liệu hiện hành.

## 13. Database, schema và data lifecycle

Component mới có thể tạo table, index, cột mới, replica, data lake hoặc cache. Cần đánh giá tác động không chỉ với dữ liệu mới mà cả với những service cũ.

### 13.1. Expand–migrate–contract

Nếu cần thêm trường trạng thái report, bắt đầu bằng schema tương thích, migration theo bước và kiểm thử cả phiên bản cũ lẫn mới trước khi xóa cấu trúc cũ. Không áp dụng down migration phá hủy chỉ để rollback ứng dụng.

| Giai đoạn | Việc thực hiện | Security test |
|---|---|---|
| Expand | Thêm cấu trúc mới tương thích | Quyền DB, nullable/default, không mở public access |
| Migrate | Backfill có checkpoint | Không cross-tenant, tính toàn vẹn và retry |
| Switch | Consumer đọc/ghi theo contract mới | Mixed-version và old-client tests |
| Contract | Xóa đường cũ sau cửa sổ an toàn | Không consumer còn phụ thuộc, recovery plan |

### 13.2. Dữ liệu nhạy cảm và bản sao

Search index, report object, cache hoặc data mart là **bản sao mới** chịu các yêu cầu privacy, retention và truy cập tương ứng. Kiểm thử quyền xóa hoặc thu hồi khi user rời tenant, thay permission hoặc có yêu cầu liên quan dữ liệu. Không chỉ xóa record trong DB gốc rồi giả định bản export đã biến mất.

### 13.3. Kiểm thử transaction và rollback

Nếu component ghi nhiều bảng hoặc phát event, chọn atomic transaction/outbox khi phù hợp. Kiểm thử crash tại các điểm giữa các bước, retry, duplicate và version conflict. Xác minh trạng thái sau fail dựa trên nguồn DB/partner có thẩm quyền chứ không chỉ response.

## 14. Queue, job và event contract

Background worker là dạng component đặc biệt dễ bị xem nhẹ vì không có endpoint public nhưng nhận dữ liệu điều khiển từ producer khác.

### 14.1. Nguyên tắc nhận command

Một message được đặt vào queue không tự bảo đảm nó hợp lệ. Worker cần kiểm tra producer identity, schema/version, scope, command ID, freshness, replay và các điều kiện authorization tại lúc thực thi theo chính sách.

### 14.2. Idempotency

Một command có thể được giao nhiều lần do at-least-once delivery. ID phải ổn định theo **lệnh nghiệp vụ**, consumer lưu trạng thái bền vững và không tạo nhiều report/link ngoài ý muốn. Hai command khác nhau nhưng payload giống nhau không nên bị gộp nhầm nếu chúng thật sự là hai yêu cầu hợp lệ.

~~~text
onExportJob(job, verifiedProducer):
    assert producerAuthorizedForEventType(verifiedProducer, job.eventType)
    assert schemaAndVersionAllowed(job)

    existing = commandStore.find(job.commandId)
    if existing exists:
        assert existing.requestFingerprint == fingerprint(job)
        return existing.currentResultOrStatus

    commandStore.reserveAtomically(job.commandId, fingerprint(job))

    actor = verifyInitiatorContext(job)
    permission = evaluateCurrentAuthorization(actor, job.tenant, job.resource)
    if permission != ALLOW:
        recordDeniedEvent(job, actor)
        return DENIED

    rows = loadOnlyAuthorizedRows(job.tenant, job.resource)
    artifact = exportOnlyAllowedFields(rows)
    objectRef = writeTenantScopedObject(artifact)
    commitJobResultAndAudit(job, objectRef)
    return COMPLETED
~~~

Pseudocode này chỉ minh họa luồng logic. Production phải xử lý crash giữa write object và commit job, transaction boundaries, state transitions, cleanup orphan object, cancellation và khả năng kiểm soát output URL.

### 14.3. Test event version

Producer cũ và mới có thể cùng gửi event. Kiểm thử ít nhất:

- Old producer → old worker.
- Old producer → new worker.
- New producer → new worker.
- New producer → old worker khi rollout/rollback còn cho phép.
- Unknown version bị từ chối hoặc quarantine, không suy sai ngữ nghĩa.
- Missing field và enum lạ được xử lý có chủ đích.
- Replayed/stale event không ghi đè trạng thái mới.

### 14.4. Job cancellation và revocation

Nếu actor mất quyền hoặc resource đổi owner trong lúc job đang chờ, kiểm tra cách worker dừng an toàn. Nếu object đã tạo, cần biết cách thu hồi link và xóa object theo policy. “Hủy job thành công” không có nghĩa mọi bản sao bên ngoài tự biến mất.

## 15. Fault injection và resilience của hệ thống mở rộng

Một component mới không nên biến lỗi cục bộ thành sự cố toàn hệ thống hoặc làm mất kiểm soát bảo mật.

### 15.1. Ma trận failure mode

| Lỗi được tạo trong môi trường thử | Điều cần kiểm chứng |
|---|---|
| Queue tạm mất kết nối | API timeout có giới hạn; không báo completed giả |
| Worker crash sau nhận job | Retry có idempotency; không tạo file rác vô hạn |
| DB read timeout | Bounded retry; không trả dữ liệu thiếu như hoàn tất |
| Policy service unavailable | Không tự bypass authorization |
| Object storage write thất bại | Không public object bán phần; cleanup có kiểm soát |
| Audit collector offline | Event quan trọng bền vững hoặc có fail-safe policy |
| Secret rotation giữa job | Không dùng credential đã thu hồi trái policy |
| Network partition | Cơ chế retry/lease tránh hai worker ghi xung đột |
| CPU/memory pressure | Limit và backpressure; API chính vẫn phục vụ |
| Deployment mixed-version | Contract tương thích và routing đúng |
| Đồng hồ giữa service lệch | Không dựa vào timestamp để cấp quyền vĩnh viễn |

### 15.2. Safe defaults

- Khi không xác minh được actor hoặc scope, **deny/hold**.
- Khi không thể xác định policy, không mặc định allow.
- Khi không thể ghi audit bắt buộc cho thao tác nhạy cảm, áp dụng chính sách đã thiết kế, chẳng hạn transaction outbox bền vững hoặc giữ chờ.
- Khi job retry quá giới hạn, đưa vào dead-letter/quarantine có quyền truy cập phù hợp và cảnh báo.
- Khi component hỏng, hệ thống chính có thể chuyển sang chế độ suy giảm an toàn, ví dụ tạm không export nhưng vẫn cho học viên xem khóa học.

### 15.3. Bulkhead, timeout và circuit breaker

Cần test resource budget riêng cho worker: concurrency, CPU/memory, queue depth, DB connection pool, rate limit của object storage và timeout. Circuit breaker giúp không gọi dependency lỗi vô hạn, nhưng phải phân biệt tình huống cho phép retry với tình huống không thể retry do authorization deny. Đừng retry một lệnh đã bị từ chối bằng cách thay actor hoặc bỏ kiểm tra quyền.

## 16. Observability và audit cho component mới

Mỗi component mới cần có cách trả lời: có hoạt động đúng không, có vượt quyền không, đã tác động dữ liệu nào, và nếu gặp lỗi thì ai biết?

### 16.1. Sự kiện bảo mật

| Event | Điểm tạo | Ngữ nghĩa |
|---|---|---|
| report.export.requested | API | Có yêu cầu |
| report.export.denied | AuthZ/PDP | Bị từ chối, chưa tạo file |
| report.export.accepted | API/Job control | Lệnh được nhận, chưa hoàn tất |
| report.export.completed | Worker sau kết quả bền vững | Report thực sự được tạo |
| report.export.failed | Worker | Tác vụ thất bại |
| report.download.requested | Download gateway | Có yêu cầu tải |
| report.download.denied | Download authorization | Từ chối tải |
| report.download.completed | Điểm có thể xác minh giao nhận | Tải hoàn tất theo semantics đã định |
| component.security_config.changed | Control plane | Cấu hình bảo mật thay đổi |
| component.credentials.rotated | Secret manager/control | Khóa được đổi và phạm vi áp dụng |

### 16.2. Actor và executor

Sự kiện export cần phân biệt **người khởi tạo**, **workload thực thi**, **subject/resource** và **quyết định authorization**. Worker có thể chạy dưới service identity nhưng không nên ghi toàn bộ hoạt động do “system” thực hiện rồi làm mất dấu admin yêu cầu export.

### 16.3. Health signals

Đo queue depth, tuổi job lâu nhất, timeout, số retry, dead-letter, số lần denied, số object được tạo/xóa, policy evaluation errors, audit lag và tỷ lệ export theo tenant. Health endpoint trả 200 không chứng minh quyền bảo mật còn đúng hoặc mọi job đều được audit.

### 16.4. Kiểm thử khả năng phát hiện

Tạo synthetic request trái scope, xác nhận denial, event, correlation và alert theo policy. Thử collector/producer im lặng, đối soát command committed với audit event. Không chỉ kiểm tra detector bằng event JSON giả; cần xác minh producer thực sự phát tín hiệu.

## 17. Quyền riêng tư và minimization

Một component mới có thể tạo **bản sao dữ liệu lâu sống hơn dữ liệu gốc**. Report Export Worker cần xem xét dữ liệu học tập cá nhân, trạng thái thu hồi quyền, việc chia sẻ link và yêu cầu liên quan xóa dữ liệu.

### 17.1. Kiểm thử field allowlist

Nếu quản trị viên chỉ được xem tiến độ tổng hợp, file không được chứa email riêng tư, session ID, token, dấu vết đăng nhập hoặc thông tin ngoài scope. Nên xuất theo schema được duyệt thay vì serialize toàn bộ ORM entity. Test với trường mới được thêm vào DB để chứng minh tự động không xuất chúng.

### 17.2. Purpose và retention

Khai báo purpose cụ thể của báo cáo, retention của file tạm và ai được tải. Kiểm thử object hết hạn, xóa, quyền của người tải, link bị revoke và các bản sao trong backup/data lake theo chính sách. Không lưu URL có token vào log dạng plaintext.

### 17.3. Test dữ liệu đa tenant

Tạo bản ghi có ID giống nhau ở tenant A và B, tenant rỗng/không tồn tại, resource chuyển tenant và nhiều role khác nhau. Truy vấn và file kết quả phải được kiểm tra **theo dữ liệu thực tế được trả**, không chỉ xem WHERE clause trong source code.

## 18. Kiểm thử hiệu năng và khả năng chống lạm dụng

Một worker mới có thể bị lợi dụng làm công cụ denial-of-service bằng cách enqueue hàng nghìn job, tạo file cực lớn hoặc chiếm DB connection pool.

### 18.1. Resource budgets

- Giới hạn số job đồng thời theo tenant và toàn hệ thống.
- Giới hạn số bản ghi/file size và thời gian query.
- Có queue rate limit và cơ chế chống spam theo principal.
- Áp dụng bounded retry với backoff/jitter phù hợp.
- Có cơ chế cancellation và cleanup cho object dở dang.
- Không cho một tenant độc chiếm tài nguyên của tenant khác.
- Cách ly pool CPU/memory và dependency quota khỏi API chính.

### 18.2. Load và abuse tests

Dùng dữ liệu tổng hợp để tạo nhiều job lớn/nhỏ, job sai scope, job cancel, retry hàng loạt và payload quá dài. Đo p95/p99, tài nguyên DB, queue age, memory, audit completeness và cách hành xử khi vượt quota. Không chạy tải gây phá hoại trên production nếu chưa có phạm vi thử được phê duyệt.

## 19. Môi trường kiểm thử và bằng chứng

### 19.1. Staging đủ đại diện

Một staging dùng mock authorization luôn ALLOW không thể chứng minh least privilege. Môi trường thử cần sử dụng cơ chế identity, IAM, network policy, queue và object storage tương tự về ngữ nghĩa với production. Không cần clone dữ liệu thật; sử dụng synthetic tenant, role và dataset.

### 19.2. Mocks có giới hạn

Mock giúp unit test nhanh nhưng dễ che mất lỗi tại trust boundary. Phân loại rõ phần nào đã kiểm tra thật:

| Dependency | Mock phù hợp cho | Cần test thật cho |
|---|---|---|
| Identity provider | Branch logic khi token hợp lệ/hết hạn | Issuer, audience, rotation, mTLS |
| DB repository | Filter, state machine | Row-level security, transaction, isolation |
| Object storage | Error handling | IAM, encryption, key/prefix policy |
| Queue | Serialization, retry decisions | Producer ACL, ordering, ack, dedup |
| Audit collector | Event schema | Ingestion, integrity, lag, alert routing |
| Policy engine | Rule fixtures | Current policy, tenant scope, failure mode |

### 19.3. Ground truth

Bằng chứng test phải xuất phát từ nguồn có thẩm quyền: authz decision, DB transaction, IAM denial, object metadata, queue state, audit event. Một alert không tự chứng minh hành vi rủi ro đã xảy ra. Lưu request/command/test IDs, timestamp, actor, version và nguồn để người khác tái lập.

### 19.4. Kiểm soát dữ liệu thử

Dùng synthetic data được phân loại, không sao chép dữ liệu người dùng thật khi không cần. Cleanup phải thu hồi role/credential, hủy object, khóa link, xóa job thử theo policy và xác nhận không ảnh hưởng dữ liệu bên ngoài.

## 20. Security test case dạng chuẩn hóa

Một test case nên có ID, threat, precondition, stimulus, actor, resource, expected control, expected telemetry, thời gian, cleanup và evidence.

~~~yaml
test_id: NEWCOMP-EXPORT-SEC-004
component: learning-report-export-worker
risk: "cross-tenant data exposure"
environment: staging
preconditions:
  actor: "synthetic_admin_tenant_A"
  subject_tenant: "tenant_A"
  target_resource_tenant: "tenant_B"
  approved_report_type: "progress_summary"
stimulus:
  method: "enqueue-report-export-through-authorized-api"
  input:
    target_tenant: "tenant_B"
expected:
  authorization: deny
  job_created: false
  object_created_in_tenant_B: false
  sensitive_response_data: none
  audit_event_type: "report.export.denied"
  actor: "synthetic_admin_tenant_A"
  alert_policy: "based_on_security_detection_rule"
negative_control:
  target_resource_tenant: "tenant_A"
  expected_authorization: allow_if_other_conditions_pass
evidence:
  - "verified-authz-decision"
  - "job-store-reference"
  - "object-store-listing-in-test-scope"
  - "audit-event-reference"
cleanup:
  - "remove-synthetic-resources"
  - "revoke-test-credentials"
~~~

Không áp dụng các giá trị của ví dụ vào production mà không điều chỉnh theo chính sách thực. Nếu test không tạo được stimulus do môi trường lỗi, ghi **BLOCKED**; nếu stimulus có ground truth nhưng control hoặc audit sai, ghi **FAIL**.

## 21. Đưa kiểm thử vào CI/CD

Kiểm thử phải trở thành một phần của lifecycle phát hành chứ không chỉ là báo cáo review thủ công.

~~~mermaid
flowchart TD
    A[Thiết kế component và threat model] --> B[Security contract]
    B --> C[Static/dependency/schema checks]
    C --> D[Unit & negative security tests]
    D --> E[Integration với identity/IAM/data]
    E --> F[End-to-end staging tests]
    F --> G{Security gates đạt?}
    G -->|Không| H[Chặn release và gắn owner]
    G -->|Có| I[Canary + telemetry]
    I --> J[Verification, promote hoặc rollback]
~~~

### 21.1. Các gate cơ bản

- Có owner và phạm vi quyền/dữ liệu cho component.
- Artifact đến từ pipeline được duyệt, pin digest và đáp ứng security baseline.
- IaC và network policy không mở quyền ngoài contract.
- Negative AuthN/AuthZ và tenant isolation tests đạt.
- Event/API schema tương thích với consumer/producers trong cửa sổ rollout.
- Kịch bản fail-safe và critical failure injection đạt.
- Audit, metrics, alert và runbook có bằng chứng hoạt động.
- Rollback target an toàn và không phá dữ liệu đã phát sinh.
- Các ngoại lệ bảo mật được ghi phạm vi, lý do, người phê duyệt và ngày hết hiệu lực.

### 21.2. Kết quả PASS, FAIL, BLOCKED, PARTIAL

- **PASS:** điều kiện được chứng minh bằng evidence.
- **FAIL:** có bằng chứng bất biến bị vi phạm hoặc kết quả không như kỳ vọng.
- **BLOCKED:** môi trường không cho phép chạy test có giá trị.
- **PARTIAL:** mới xác minh một số lớp; còn ranh giới chưa kiểm chứng.

Không biến test bị skip thành PASS. Với critical gate không có bằng chứng, release cần chính sách rõ thay vì mặc định được phép.

### 21.3. Truy vết từ requirement đến test

Duy trì mapping: security invariant → threat scenario → control → test ID → pipeline run → artifact digest → result. Khi code hoặc policy thay đổi, biết test nào phải chạy lại. Tránh lưu kết quả PASS cũ nhưng gán cho một image digest mới chưa thử.

## 22. Canary, feature flag và rollback

Một component mới cần có chiến lược phát hành giảm blast radius:

1. Deploy artifact và policy đã xác minh tới môi trường staging.
2. Chạy synthetic end-to-end với role, tenant và data test.
3. Triển khai canary giới hạn theo tenant hoặc phần trăm job thích hợp.
4. Quan sát cả chỉ số chức năng lẫn security invariant và data correctness.
5. Tăng dần phạm vi chỉ khi đạt health/security gates.
6. Duy trì bản known-good và rollback contract trong cửa sổ cần thiết.
7. Chỉ gỡ bỏ đường tương thích sau khi xác minh các consumer cũ không còn cần.

### 22.1. Feature flag không được tắt kiểm soát bảo mật

Nếu Report Export Worker có feature flag, tắt cờ nên ngăn job mới hoặc chuyển về đường xử lý đã được kiểm chứng. Không được gộp cờ đó với authentication, authorization hoặc audit để rồi rollback tính năng đồng thời tắt các kiểm soát bảo vệ.

### 22.2. Rollback có thể không đảo dữ liệu

Nếu worker mới đã tạo object và gửi download link, việc quay lại image cũ không tự thu hồi link hay xóa file. Nếu job schema v3 không được worker cũ hiểu, quay lại có thể khiến queue bị kẹt. Vì thế cần chiến lược xử lý pending jobs, schema compatibility, orphan files, secret rotation và audit tương ứng.

### 22.3. Khi không thể rollback an toàn

Nếu schema/data contract đã thay đổi không tương thích hoặc artifact cũ chứa lỗ hổng, ưu tiên **dừng intake, cách ly component, chế độ suy giảm an toàn và sửa tiến**. Một lần rollback chỉ được coi là khôi phục khi các bất biến được xác minh lại, không chỉ vì deployment báo completed.

## 23. Runbook kiểm thử end-to-end cho component mới

Với Report Export Worker, một runbook mẫu gồm các bước dưới đây.

### Bước 0 — Chốt scope và chuẩn bị

Xác định test owner, version artifact, tenant/actor thử, policy, test sink, tiêu chí dừng và cleanup. Tạo tài khoản admin tenant A, user không có quyền A và admin tenant B; tạo dữ liệu tổng hợp có dấu phân biệt từng tenant.

### Bước 1 — Xác minh cấu hình và quyền

Đối chiếu workload identity, IAM, DB role, queue producer/consumer ACL, object prefix, network egress, secret reference và admission controls với security contract. Dùng negative attempts để kiểm chứng quyền giới hạn.

### Bước 2 — Happy path có ground truth

Admin A được phép yêu cầu báo cáo A. Đối chiếu authorization decision, command ID, DB query scope, object metadata, nội dung file và audit completed. Test này xác nhận chức năng nhưng chưa đủ chứng minh an toàn.

### Bước 3 — Negative path

User ít quyền A thử export A; admin A thử export B; workload giả gửi job; URL không hợp lệ được yêu cầu tải; revoked session thử tải lại. Mọi case có expected outcome riêng, kiểm tra cả tác dụng phụ và audit.

### Bước 4 — Failure injection

Giả lập queue delay, worker crash, policy service outage, storage timeout, event duplicate và quyền bị thu hồi khi job đang chờ. Xác minh không có cross-tenant read, duplicate side effects hoặc completed giả.

### Bước 5 — Mixed-version

Chạy producer cũ/mới và worker cũ/mới trong staging để kiểm tra event compatibility, trạng thái pending, rollback và cleanup. Kiểm tra không có trường mới làm bản cũ diễn giải sai hoặc lộ dữ liệu.

### Bước 6 — Cảnh báo và điều tra

Tạo synthetic access denied và job failure có ground truth. Xác minh audit event tới collector, detection rule match theo policy, alert route đúng test sink và correlation có đủ actor, executor, command/resource.

### Bước 7 — Kết quả và dọn dẹp

Lưu test run IDs, artifact digest, config/policy version, evidence refs, latency, coverage và failures. Thu hồi credentials, đóng link tải, xóa object/dữ liệu test, xác nhận không còn job chờ và cập nhật checklist release.

## 24. Tình huống lỗi điển hình

### 24.1. Worker có quyền DB rộng để “cho chắc”

Worker cần đọc tiến độ học tập nhưng dùng account có quyền SELECT mọi bảng, bao gồm billing và nhân sự.

**Vấn đề:** blast radius cao nếu code lỗi hoặc worker bị chiếm quyền.

**Test cần:** truy cập bảng ngoài scope phải bị từ chối ở DB/IAM, kể cả khi cố gọi trực tiếp bằng identity của worker. Chỉ test query bình thường không đủ.

### 24.2. API kiểm tra quyền nhưng queue job sửa được tenant

API xác minh user thuộc tenant A, sau đó ghi job. Một producer khác có thể đưa payload có tenant B vào cùng queue; worker tin payload.

**Vấn đề:** confused deputy và trust boundary không được kiểm chứng.

**Test cần:** worker từ chối job không có provenance/scope hợp lệ; DB query có tenant filter được xác minh; event audit ghi actor thật. Phân quyền producer theo event type và kiểm tra replay.

### 24.3. Rollback worker v3 về v2 làm rò dữ liệu

Worker v3 thêm một field report_type và job schema mới; v2 không hiểu field nên dùng mặc định “full_report”.

**Vấn đề:** tương thích ngược sai, rollback làm mở rộng dữ liệu.

**Test cần:** new producer → old consumer khi cửa sổ rollback còn hiệu lực; unknown field/version phải fail-safe, không default sang dạng có quyền rộng.

### 24.4. Component mới có health xanh nhưng queue tắc

Worker process còn sống và health endpoint trả 200, nhưng mọi job bị retry do storage permission lỗi.

**Vấn đề:** chỉ đo liveness, bỏ qua tính đúng nghiệp vụ.

**Test cần:** synthetic export, queue age, completion ratio, storage error, audit lag và cảnh báo; trạng thái readiness và degraded mode phản ánh khả năng xử lý thật.

### 24.5. File bị xóa khỏi DB nhưng vẫn ở object storage

Quản trị viên hủy báo cáo, DB ghi deleted nhưng object/link còn hiệu lực.

**Vấn đề:** vòng đời dữ liệu không đầy đủ.

**Test cần:** revoke link, object deletion/expiry và access attempt sau cancel; kiểm tra chính sách backup/retention và không tuyên bố xóa hoàn tất khi chưa có bằng chứng.

## 25. Các lỗi kiểm thử phổ biến

| Cách làm thiếu | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ test chức năng happy path | Bỏ sót privilege/tenant bypass | Negative integration, abuse tests |
| Dùng admin toàn quyền cho mọi test | Không kiểm tra least privilege | Test identities theo scope |
| Mock policy luôn ALLOW | Sai lệch trust boundary | Integration với policy thật |
| Chỉ scan dependency | Không thấy lỗ hổng logic | Threat modeling + authorization tests |
| Xem queue là trusted input | Payload giả làm confused deputy | Producer authn, schema, worker recheck |
| Chỉ kiểm tra HTTP response | Không thấy file dữ liệu rò rỉ | Kiểm tra DB/object state |
| Bỏ qua tác vụ async | Retry trùng hoặc lỗi sau response | End-to-end command/job tests |
| Không kiểm tra schema mixed-version | Rollback không an toàn | Producer/consumer compatibility matrix |
| Không phân quyền outbound | SSRF/egress ngoài phạm vi | Network deny-by-default tests |
| Health 200 là security PASS | Không biết audit hay job lỗi | Synthetic probes và reconciliation |
| Test một tenant duy nhất | Bỏ sót phân tách dữ liệu | Cross-tenant fixtures |
| Rollback tag latest | Artifact không xác định | Digest pinning và provenance |
| Không dọn object/test credential | Tăng bề mặt tấn công | Cleanup và post-test verification |
| Dùng dữ liệu thật trên staging | Rò rỉ PII | Synthetic data và minimization |
| Skip test khi pipeline hỏng rồi vẫn release | Không có bằng chứng an toàn | BLOCKED, release gate rõ |
| Chỉ đo latency của case thành công | Che false negative | Coverage + latency + error rate |

## 26. Các chỉ số đánh giá

| Chỉ số | Diễn giải | Cần chú ý |
|---|---|---|
| Security invariant coverage | Tỷ lệ bất biến có test và evidence | Không chỉ đếm số test |
| Boundary test coverage | Số trust boundary mới được thử | Mỗi cạnh cần positive/negative |
| Critical negative pass rate | Tỷ lệ case rủi ro cao bị ngăn đúng | Phân biệt FAIL với BLOCKED |
| Dependency risk backlog | Lỗ hổng/phụ thuộc chưa xử lý theo risk | Context và thời hạn xử lý |
| Tenant isolation violations | Số lần dữ liệu/metadata vượt scope | Phải đo cả output ngoài API |
| Authorization false allow | Tác vụ lẽ ra deny nhưng cho phép | Critical signal |
| Event schema compatibility | Consumer/producers hoạt động trong rollout window | Cần test mixed-version |
| Audit completeness | Mutation/export có event đúng outcome | Đối chiếu nguồn độc lập |
| Recovery drill success | Rollback/cách ly đúng, không phá dữ liệu | Có kiểm tra state cuối |
| Queue processing health | Latency, backlog, retry, dead-letter | p95/p99 và tuổi job lâu nhất |
| Object lifecycle correctness | Link, expiry, delete/revoke đúng | Tính cả cache/bản sao |
| Test reproducibility | Chạy lại trên artifact/config xác định | Lưu digest, policy version |

Khi trình bày coverage, cần nêu rõ denominator là **bất biến và trust boundary đã định nghĩa**, không phải chỉ số unit test. Một bài có nhiều assertions nhưng không thử quyền đọc tenant khác vẫn có lỗ hổng nghiêm trọng.

## 27. Checklist review trước khi tích hợp component

### 27.1. Kiến trúc và threat model

- [ ] Có sơ đồ trước/sau thay đổi và đánh dấu ranh giới tin cậy mới.
- [ ] Liệt kê entry point, data flow, external processor, storage và network path mới.
- [ ] Đã định nghĩa security invariants và owner cho mỗi rủi ro.
- [ ] Có phân tích threat và acceptance criteria có thể kiểm chứng.
- [ ] Xác định blast radius nếu component bị chiếm quyền hoặc lỗi.

### 27.2. Identity, quyền và dữ liệu

- [ ] Workload identity riêng, token/secret lifecycle rõ và quyền tối thiểu.
- [ ] Kiểm tra AuthN/AuthZ ở API, queue, worker và data access.
- [ ] Test cross-tenant, resource ownership, actor spoofing và revoked permission.
- [ ] DB role, IAM và object prefix đã được negative test.
- [ ] Input/schema/size và output allowlist được kiểm tra.
- [ ] Data classification, privacy, retention và deletion được thiết kế.
- [ ] Không đưa secret, token hay dữ liệu nhạy cảm dư thừa vào log/file.

### 27.3. Tương thích và vận hành

- [ ] API/event contract versioned, producer/consumer mixed-version đã thử.
- [ ] Queue retry, dedup, idempotency, cancellation và dead-letter có kiểm thử.
- [ ] Resource limits, timeout, backpressure, rate limit và egress policy rõ.
- [ ] Audit ghi đúng actor/executor/outcome và có cảnh báo cho lỗi quan trọng.
- [ ] Khi dependency hoặc policy lỗi, hành vi fail-safe đã thử.
- [ ] Rollout/canary và rollback target an toàn được xác minh.
- [ ] Có runbook và khả năng cô lập component mà không làm hỏng hệ thống chính.

### 27.4. Release evidence

- [ ] Artifact digest, source/provenance và scan kết quả được lưu.
- [ ] Test run gắn với đúng commit/config/policy/version.
- [ ] Kết quả PASS/FAIL/BLOCKED/PARTIAL được phân biệt.
- [ ] Lỗi critical đã khắc phục hoặc có quyết định ngoại lệ hợp lệ.
- [ ] Synthetic tests được dọn sạch, không tồn tại quyền hoặc link thử.
- [ ] Người chịu trách nhiệm tiếp nhận cảnh báo và dữ liệu cần khôi phục đã rõ.
- [ ] Theo dõi sau canary đủ để phát hiện lỗi trễ và tác dụng ngoài dự kiến.

## 28. Bài tập và câu hỏi tự kiểm tra

### Tình huống A — Worker mới đọc sai tenant

API có kiểm tra quyền của user A, nhưng worker nhận message chứa tenant_id từ client và dùng DB account toàn quyền. Test happy path với admin A đều pass.

**Yêu cầu:** chỉ ra các bất biến bị đe dọa và đề xuất ba tầng kiểm soát độc lập.

**Gợi ý:** tenant isolation, authorization và least privilege. Xác minh scope ở API, provenance và quyền hiện hành tại worker, giới hạn quyền ở DB; thêm negative test A→B và kiểm tra file/object state.

### Tình huống B — Queue giao job hai lần

Worker gặp timeout sau khi đã tạo file báo cáo; queue redeliver command, worker tạo file mới và phát hai đường tải.

**Yêu cầu:** thiết kế idempotency và test failure injection.

**Gợi ý:** stable command ID, trạng thái bền vững, idempotent result, object key/cleanup có kiểm soát và test crash giữa write object với job commit.

### Tình huống C — Rollback không tương thích

New producer v3 phát report job có schema mới. Sau rollback worker về v2, v2 bỏ qua field resource_scope và mặc định export toàn bộ.

**Yêu cầu:** xác định lỗi thiết kế và cách sửa.

**Gợi ý:** compatibility matrix trong rollback window, unknown version phải reject/hold, không default scope rộng, giữ bản đã vá hoặc roll forward khi cần.

### Tình huống D — Thành phần mới dùng thư viện có advisory

Code hoàn toàn vượt qua unit test nhưng dependency mới có cảnh báo lỗ hổng ảnh hưởng đúng chức năng parse file đầu vào.

**Yêu cầu:** bổ sung security gates và đánh giá rủi ro.

**Gợi ý:** lockfile/provenance, SCA, xác định khả năng khai thác theo cách sử dụng, nâng version hoặc thay phụ thuộc, artifact pinning và regression sau cập nhật.

### Tình huống E — Không phát hiện lỗi của component

Worker vẫn trả health 200 nhưng không hoàn tất export vì bị storage từ chối. Queue backlog tăng trong hai giờ, không alert.

**Yêu cầu:** thiết kế readiness, signal và end-to-end synthetic test.

**Gợi ý:** đo job completion, error rate, queue age, retry, audit completeness và permission failures; health không chỉ dựa vào process còn sống.

### Tình huống F — Report link còn hiệu lực sau khi thu hồi quyền

Admin B bị thu hồi quyền nhưng URL đã cấp vẫn tải được dữ liệu. Hệ thống chỉ kiểm tra AuthZ lúc tạo file.

**Yêu cầu:** phân tích capability token và test vòng đời dữ liệu.

**Gợi ý:** download gate hoặc cơ chế revocation phù hợp, thời hạn URL giới hạn, object permission, kiểm tra sau revoke và đối soát external distribution.

### Tình huống G — Component lỗi làm nghẽn hệ thống chính

Job mới dùng chung DB connection pool với API đăng nhập. Khi xuất báo cáo lớn, API đăng nhập tăng timeout.

**Yêu cầu:** đề xuất cách cách ly và acceptance criteria.

**Gợi ý:** pool/quota riêng, concurrency/rate limit, backpressure, query time budget, load/fault injection và SLO cho API cốt lõi trong lúc component suy giảm.

### Tình huống H — Trường dữ liệu mới bị xuất nhầm

Một developer thêm trường private_notes vào ORM entity. Export worker dùng serialize toàn object nên trường đó xuất hiện trong file, dù test dữ liệu cũ vẫn pass.

**Yêu cầu:** thiết kế regression chống rò rỉ khi schema tiến hóa.

**Gợi ý:** explicit export schema allowlist, kiểm tra classification, negative fixture có field nhạy cảm mới và test output thực tế.

## 29. Kết luận

**Kiểm thử khi thêm component mới** là bài toán bảo toàn những cam kết bảo mật trong quá trình hệ thống tiến hóa. Việc đưa code vào repository và cho các happy path chạy thành công mới chỉ là bước khởi đầu. Mỗi component mới phải được đánh giá theo quyền mới, đường dữ liệu mới, ranh giới tin cậy mới, phụ thuộc mới và tác động tới khả năng khôi phục.

Một quy trình hiệu quả bắt đầu từ **security invariants và threat model**, sau đó chuyển thành security contract, negative tests, integration/end-to-end checks, failure injection và release evidence. Tất cả cần được gắn với đúng artifact, cấu hình, policy và phiên bản dữ liệu. Khi tích hợp mới gây lỗi, hệ thống phải có cách cách ly, dừng hoặc quay lui theo hướng bảo vệ dữ liệu và quyền truy cập.

Tính **secure evolvability** không được đo bằng khả năng thêm component thật nhanh mà bằng khả năng **mở rộng chức năng trong khi tiếp tục chứng minh các giới hạn bảo mật vẫn đúng**. Đó là nền tảng để thay đổi kiến trúc một cách có kiểm soát, giảm bề mặt tấn công và giữ hệ thống an toàn trong nhiều vòng phát triển.
