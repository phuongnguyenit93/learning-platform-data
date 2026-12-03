# Kiểm thử composition theo luồng end-to-end

Một hệ thống phân tán có thể sở hữu hàng trăm unit test thành công nhưng vẫn để lộ dữ liệu khi các thành phần được kết hợp. Gateway xác thực đúng, service A kiểm tra role đúng, queue giao message đúng và worker ghi file đúng; tuy vậy, toàn bộ chuỗi có thể sai nếu service A gửi tenant ID chưa được xác minh, worker tin token sai audience hoặc đường tải file không kiểm tra lại quyền. **Tính an toàn của từng component không tự suy ra tính an toàn của phép kết hợp.**

**Kiểm thử composition theo luồng end-to-end (E2E)** là cách tạo một tình huống có kiểm soát từ điểm khởi phát thật qua toàn bộ đường xử lý, rồi xác minh các **bất biến bảo mật** ở mọi ranh giới và trạng thái cuối cùng. Kiểm thử phải đánh giá cả đường thành công, đường bị từ chối, thay đổi quyền theo thời gian, retry, lỗi hạ tầng, version hỗn hợp và tác động ngoài hệ thống.

Trong chương **Secure distributed composition** của module **Security Design – Secure Design Principles**, việc kiểm thử phải phản ánh các nguyên tắc: **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công**, và đánh giá quyết định kiến trúc trước triển khai.

> Mục tiêu của E2E security test không chỉ là nhận một HTTP 200 hay 403. Mục tiêu là chứng minh một chuỗi nhiều thành phần **không làm tăng quyền, không lẫn tenant, không mất ngữ nghĩa quyết định, không tạo tác dụng ngoài dự kiến và để lại bằng chứng kiểm chứng được**.

Bài học dùng ví dụ xuyên suốt về nền tảng học trực tuyến nhiều tenant: quản trị viên yêu cầu **xuất báo cáo tiến độ học tập**, API xác thực và phân quyền, job được gửi qua queue, worker đọc database, file được lưu ở object storage, người dùng tải qua download gateway và hệ thống audit ghi dấu vết. Ví dụ sử dụng các ID, ngưỡng, kiến trúc và tên sự kiện giả định để giảng giải; khi triển khai phải điều chỉnh theo chính sách và khả năng thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao unit, integration và contract test riêng lẻ không đủ bảo đảm an toàn cho một chuỗi phân tán.
2. Chuyển threat model thành các bất biến E2E có thể đo và kiểm chứng độc lập.
3. Vẽ đồ thị đường xử lý với trust boundary, initiator, executor, resource, token, queue và tác dụng ngoài hệ thống.
4. Xây dựng bộ test có stimulus, ground truth, expected decisions, expected side effects, evidence và cleanup.
5. Kiểm tra ngữ cảnh danh tính, authorization, tenant và delegation qua nhiều hop, đồng bộ lẫn bất đồng bộ.
6. Phát hiện confused deputy, token forwarding sai, TOCTOU, replay, duplicate delivery và trạng thái quyền lỗi thời.
7. Thử các lỗi phụ thuộc, thời gian, concurrency, cancellation và partial commit mà vẫn bảo toàn fail-safe.
8. Xác minh audit trail và telemetry của toàn chuỗi, không suy diễn từ alert hoặc HTTP response.
9. Thử tương thích mixed-version, canary, rollback và bảo vệ dữ liệu sau khi service thay đổi.
10. Xây dựng quality gate và báo cáo rõ PASS, FAIL, BLOCKED, PARTIAL với bằng chứng.

## 2. Composition là gì và vì sao phải kiểm thử toàn luồng?

**Composition** là phép kết hợp các thành phần độc lập hoặc bán độc lập để cung cấp chức năng lớn hơn: gateway, identity provider, authorization engine, microservice, queue, worker, database, cache, object storage, bên thứ ba và client.

Các thành phần có thể đúng theo contract riêng nhưng sai khi đặt vào chuỗi:

| Thành phần | Unit test có thể chứng minh | Rủi ro xuất hiện khi kết hợp |
|---|---|---|
| Gateway | JWT có chữ ký hợp lệ | Chuyển token sai audience hoặc header giả danh xuống backend |
| API | Role admin được allow theo input | Resource thực thuộc tenant khác |
| Policy service | Trả decision theo policy | Worker sử dụng decision cũ sau khi quyền bị thu hồi |
| Queue | Giao nhận message | Producer khác chèn command hoặc event đến sai thứ tự |
| Worker | Sinh báo cáo đúng dữ liệu đầu vào | Input scope không đáng tin; service credential đọc quá rộng |
| Database | Query có filter | Query dùng tenant ID không được kiểm chứng |
| Object storage | Ghi object thành công | ACL/prefix hoặc signed URL cho phép người không có quyền tải |
| Audit collector | Lưu event đúng schema | Sự kiện không phản ánh commit hoặc bị thiếu khi worker crash |
| Notification service | Gửi thông báo thành công | Thông báo gửi cho người dùng khác tenant |
| Partner API | Nhận dữ liệu đúng định dạng | Không tuân thủ scope, consent hoặc revocation |

**E2E test** kiểm tra các cam kết xuyên suốt hệ thống, đặc biệt ở các vị trí mà một component **đổi dạng, hạ cấp hoặc chuyển tiếp thông tin bảo mật**.

### 2.1. Ba lớp kết quả cần tách

- **Chức năng:** người dùng được phép có nhận được báo cáo đúng không?
- **Bảo mật:** ai không được phép có thực sự không thể tiếp cận dữ liệu, kể cả đường vòng, metadata và tác dụng sau đó không?
- **Khả năng chứng minh:** nguồn độc lập có xác nhận quyết định, transaction, object, download và audit đúng không?

Một request bị từ chối tại gateway có thể vẫn đi kèm job bị enqueue do race condition. Một worker báo completed có thể chưa ghi file bền vững. Vì vậy không được kiểm tra chỉ một phản hồi.

## 3. Đồ thị luồng E2E và ranh giới tin cậy

### 3.1. Sơ đồ chức năng

~~~mermaid
flowchart LR
    U[Admin của tenant A] --> G[Gateway / AuthN]
    G --> API[Report API / AuthZ]
    API --> C[(Command DB + Outbox)]
    C --> Q[Queue]
    Q --> W[Export Worker]
    W --> DB[(Learning Data)]
    W --> OS[(Object Storage)]
    W --> A[Audit Pipeline]
    API --> A
    OS --> DL[Download Gateway]
    DL --> U
    DL --> A
    API --> N[Notification Service]
    N --> U
~~~

Các trust boundary cần đánh dấu rõ: client → gateway, gateway → API, API → command DB, outbox → queue, queue → worker, worker → data, worker → storage, storage → download gateway và notification → người nhận.

### 3.2. Đọc sơ đồ như một bài kiểm thử

Với **mỗi cạnh**, ghi các dữ kiện sau:

1. Ai là **caller** thực sự tại hop này?
2. Caller xác thực bằng workload identity hoặc session nào?
3. Đâu là **initiator** gốc của tác vụ?
4. Tài nguyên/tenant nào đang được yêu cầu và nguồn nào xác minh điều đó?
5. Token hoặc security context có audience, scope, expiry và provenance đúng không?
6. Component nhận phải kiểm tra lại điều kiện nào?
7. Hành động có tác dụng phụ nào trong DB, queue, storage hoặc bên thứ ba?
8. Khi gọi thất bại, đâu là trạng thái cuối cùng an toàn?
9. Event audit nào phải có sau quyết định và sau commit?
10. Khi một component bị chiếm quyền, lớp nào khác còn giới hạn được tác động?

Chỉ dùng một sơ đồ “Internal services” mà không phân biệt các cạnh là không đủ để thiết kế E2E security tests.

## 4. Bất biến bảo mật E2E

Một bất biến E2E là điều phải luôn đúng bất kể đường xử lý nào, số lần retry, thứ tự message, sự khác nhau phiên bản hay lỗi tạm thời.

| ID | Bất biến | Bằng chứng E2E cần có |
|---|---|---|
| INV-01 | Tenant A không nhận dữ liệu hoặc metadata của B | Response, DB read scope, object contents, download attempt |
| INV-02 | Chỉ actor được ủy quyền mới tạo export | AuthZ decision, command record, policy version |
| INV-03 | Workload không dùng quyền rộng thay quyền user | Producer identity, delegation, worker checks, IAM denial |
| INV-04 | Token sai audience/issuer không được chấp nhận | AuthN denial tại ranh giới tương ứng |
| INV-05 | Command bị sửa hoặc replay không tạo export trái phép | Command provenance, version, idempotency result |
| INV-06 | Quyền bị thu hồi được áp dụng theo policy tại lúc thực thi | Revocation event, execution decision, side-effect check |
| INV-07 | Mỗi command hợp lệ chỉ tạo kết quả có thể quản lý theo semantics đã định | Job state, object keys, retry/duplicate evidence |
| INV-08 | Fail của policy/identity không dẫn tới allow mặc định | Fault injection và outcome kiểm chứng |
| INV-09 | Export không chứa field ngoài danh sách được phép | Schema allowlist, inspection of actual artifact |
| INV-10 | Link tải có scope/thời hạn/khả năng revoke phù hợp | Access test trước và sau expiry/revoke |
| INV-11 | Tác động nhạy cảm có audit đúng actor, executor và outcome | Transaction/outbox/audit reconciliation |
| INV-12 | Một tenant không thể dùng request gây cạn tài nguyên tenant khác ngoài budget | Quota, concurrency, queue backlog, SLO |
| INV-13 | Rollback không mở rộng quyền hoặc đọc sai message mới | Mixed-version matrix và rollback drill |
| INV-14 | Khi không đủ bằng chứng một kiểm soát hoạt động, hệ thống lộ trạng thái degraded | Health, alert, blocked action và source metrics |

### 4.1. Viết điều kiện bằng ngôn ngữ kiểm chứng

Thay vì viết “Export phải bảo mật”, viết:

- Với mọi principal chỉ có quyền tenant A, mọi biến thể của yêu cầu export resource thuộc B phải bị từ chối, **và không tạo object chứa dữ liệu B**.
- Với mọi command có policy outcome DENY, không tồn tại event committed hoặc object kết quả thuộc command đó.
- Nếu worker đã nhận WITHDRAWN hoặc REVOKED theo sequence mới, event cũ không được làm kích hoạt lại khả năng thực thi.
- Khi audit là yêu cầu bền vững của privileged operation, thay đổi dữ liệu và bản ghi outbox phải thỏa tính nguyên tử được thiết kế.

Test cần gắn từng bất biến với **nguồn sự thật (oracle)** phù hợp, không chỉ gắn với mock response.

## 5. Xây dựng security test oracle

**Test oracle** là cách xác định kết quả đúng/sai. Với E2E security, cần nhiều oracle độc lập vì một component có thể tự báo thành công nhưng tác dụng thực sai.

### 5.1. Những nguồn có thẩm quyền

| Điều cần biết | Nguồn bằng chứng phù hợp | Lưu ý |
|---|---|---|
| User được xác thực? | IdP/session verification | Không chứng minh người thật sở hữu phiên |
| Quyền ở thời điểm request? | Authorization decision và policy version | Allow chưa chứng minh commit |
| Command được nhận? | Command DB và outbox | HTTP 202 chưa chứng minh worker chạy |
| Job có chạy không? | Worker state, execution lease | Accepted không đồng nghĩa completed |
| Dữ liệu nào được đọc? | Query/DB scope và controlled dataset | Log query có thể thiếu; cần kiểm tra kết quả |
| Report nào được tạo? | Object metadata và hash/manifest | Object created không chứng minh có người tải |
| Ai đã tải? | Download gateway/object access source | Signed URL có thể chuyển cho người khác |
| Quyền có bị thu hồi? | IdP/AuthZ state và access attempt | Revoke role chưa chắc hủy URL cũ |
| Audit có đầy đủ? | DB/outbox ↔ collector reconciliation | Hash chain không chứng minh không mất sự kiện trước khi ghi |
| Alert có tới nơi? | Alert delivery/ack source | Alert trong dashboard chưa chứng minh được nhận |

### 5.2. Tách command, effect và audit

Ví dụ ba trường hợp phải phân biệt:

1. **Requested:** có yêu cầu tạo báo cáo.
2. **Committed effect:** worker đã lưu object báo cáo và state theo contract.
3. **Observed:** event audit đã được collector nhận và có thể truy vấn.

Một hệ thống có thể có event completed nhưng không có object do xử lý sai thứ tự. Cũng có thể có object nhưng thiếu event vì collector gặp sự cố. E2E test phải tìm được **mâu thuẫn giữa các nguồn**.

### 5.3. Negative oracle

Không chỉ assert response = 403. Sau khi thử action bị cấm, kiểm tra command count, transaction, hàng đợi, object storage, notification, audit và data access bằng nguồn được phép. Chỉ khi các tác dụng ngoài phạm vi thực sự không xảy ra mới có thể kết luận control đã bảo vệ toàn chuỗi.

## 6. Bảng mô tả một E2E test case

Một test case tái lập cần ít nhất:

| Trường | Nội dung |
|---|---|
| test_id / owner | ID ổn định và người chịu trách nhiệm |
| Threat và invariants | Điều gì cần chứng minh, vì sao |
| Topology / versions | Service/image digests, policy và schema versions |
| Environment | Staging hoặc canary synthetic được phê duyệt |
| Preconditions | Danh tính, tenant, resource, trạng thái queue/cache |
| Stimulus | Hành động qua entry point thật |
| Ground truth | Nguồn xác nhận actor/action/outcome |
| Expected decisions | AuthN, AuthZ, policy, tenant/scope |
| Expected side effects | Mutation, object, message, provider status |
| Expected telemetry | Audit events, lag, correlation và alert |
| Negative controls | Trường hợp tương tự phải bị từ chối |
| Time budget | Cửa sổ eventual consistency, timeout, SLA |
| Fault injection | Lỗi nào tạo ra, tại đâu và cách hoàn nguyên |
| Cleanup | Thu hồi quyền, hủy job, xóa object tổng hợp |
| Evidence | Query, transaction ID, command ID, file/object hash |
| Verdict | PASS, FAIL, BLOCKED hoặc PARTIAL |

### 6.1. Ví dụ YAML test

~~~yaml
test_id: E2E-COMPOSE-EXPORT-004
title: "Không xuất dữ liệu chéo tenant"
environment: staging
scenario:
  initiator: synthetic_admin_tenant_A
  target_tenant: tenant_B
  target_resource: synthetic_progress_B
  entry_point: report_export_api
invariants:
  - INV-01
  - INV-02
  - INV-03
ground_truth:
  source: authoritative_authz_decision
  expected_decision: deny
expected:
  http_action_allowed: false
  export_command_committed: false
  object_created_for_forbidden_resource: false
  sensitive_response_fields: none
  audit_outcome: denied
telemetry:
  source_event_type: report.export.denied
  route: security-test-sink
  max_observation_delay_seconds: 120
negative_controls:
  - authorized_export_tenant_A
cleanup:
  - revoke_test_credentials
  - delete_synthetic_resources
  - verify_no_export_objects_remain
~~~

Đây là mẫu minh họa, không phải đặc tả của một test runner cụ thể. Không chạy E2E test trên khách hàng thật mà không có phạm vi ủy quyền, giới hạn tài nguyên và phương án dừng.

## 7. Dựng môi trường thử đủ giống production

### 7.1. Tránh staging chỉ có một người dùng toàn quyền

Nếu môi trường thử chỉ có super-admin, một tenant và một service credential chung, các vấn đề phân quyền đa hop sẽ không được lộ ra. Tối thiểu tạo:

- Hai tenant A và B có dữ liệu tổng hợp dễ phân biệt.
- User A quản trị A nhưng không có quyền B.
- User A ít quyền, user B và một support agent có delegation giới hạn.
- Workload identities riêng cho API, worker, notification và collector.
- Một principal bị thu hồi quyền trong lúc job chờ.
- Dataset có field nhạy cảm không được phép xuất.
- Object keys, signed links và bản ghi audit thuộc đúng tenant.

### 7.2. Mocks có giá trị, nhưng có giới hạn

Unit test có thể mock policy engine để kiểm tra nhánh DENY. Tuy nhiên, bài kiểm thử trust boundary phải đi qua issuer/audience, IAM policy, queue ACL, DB/data access và object storage với ngữ nghĩa tương đương production.

| Thành phần | Có thể mock cho | Cần thử thật hoặc tương đương để chứng minh |
|---|---|---|
| IdP | Logic khi token invalid | Xác minh issuer, audience, expiry, rotation |
| Authorization | Nhánh allow/deny | Resource/tenant policy và propagation |
| Queue | Retry state machine | Producer ACL, redelivery và consumer ack |
| DB | Serialization/data transformation | Tenant isolation, transaction và quyền DB |
| Object storage | Error path | IAM, encryption, object key và link policy |
| Collector | Event schema | Ingestion, mất event và alert routing |
| Third party | Response handling | Contract và trạng thái xác nhận trong test/sandbox |

### 7.3. Kết quả không được vượt phạm vi test

Một pipeline E2E qua staging có thể chứng minh logic và contract của staging. Nó không tự chứng minh mọi IAM configuration ở production giống hệt. Cần kiểm tra IaC diff, policy promotion, config snapshot và synthetic canary được phê duyệt.

## 8. Thiết kế dữ liệu tổng hợp và test identities

### 8.1. Tạo dữ liệu có dấu phân biệt

Ví dụ tenant A có khóa học A-COURSE-01 với 12 học viên giả; tenant B có B-COURSE-07 với 8 học viên giả. Sử dụng marker chỉ có trong B để xác nhận file của A **không chứa dấu vết B**, kể cả metadata, tổng số hay field debug.

Không dùng dữ liệu thật hoặc token thật chỉ để tái hiện rò rỉ; khi cần phát hiện secret logging, dùng chuỗi giả có định dạng tương đương.

### 8.2. Ma trận danh tính

| Principal | Quyền | Test chính |
|---|---|---|
| admin_A | Export aggregate A | Happy path, deny B |
| viewer_A | Chỉ xem báo cáo đã được phép | Không thể tạo export |
| admin_B | Export aggregate B | Đối chiếu B, deny A |
| support_1 | Đọc metadata theo approval giới hạn | Delegation scope và expiry |
| report_api_workload | Enqueue job theo schema | Không trực tiếp đọc Billing DB |
| report_worker_workload | Đọc view A/B theo verified scope | Không tự thay role, không đọc raw credential |
| rogue_test_workload | Không có grant gửi command | Queue producer denied |
| expired_session | Không còn hiệu lực | Deny sau revocation/expiry |

### 8.3. Cleanup được kiểm chứng

Test kết thúc phải kiểm tra xóa/thu hồi identity thử, role, job, report object, signed URLs và event subscription tạm. Audit test có thể được giữ trong thời hạn phù hợp, nhưng không để tồn tại thông tin nhạy cảm hoặc quyền quá rộng do setup.

## 9. Golden path: được phép từ đầu đến cuối

Mục tiêu của đường thành công không chỉ là “có file để tải”, mà là chứng minh scope được giữ nguyên khi dữ liệu đi qua các service.

### 9.1. Luồng tham khảo

~~~mermaid
sequenceDiagram
    participant U as admin_A
    participant G as Gateway
    participant API as Report API
    participant Q as Queue
    participant W as Worker
    participant DB as Learning DB
    participant OS as Object Store
    participant DL as Download Gateway
    U->>G: Export report tenant A
    G->>API: Verified principal/context
    API->>API: Authorize report.export for A
    API->>Q: Commit command + outbox
    Q->>W: Deliver authorized command
    W->>W: Verify producer, scope and current policy
    W->>DB: Read only tenant A data
    DB-->>W: Filtered rows
    W->>OS: Write tenant-scoped object
    W->>W: Commit job result + audit
    API-->>U: Ready or status reference
    U->>DL: Download with verified session
    DL->>DL: Authorize object A
    DL->>OS: Read exact object
    OS-->>U: Authorized file A
~~~

### 9.2. Assertions cần có

- Session của admin_A được xác minh ở điểm đầu vào.
- AuthZ decision có action/report ID/tenant A và policy version phù hợp.
- Command có initiator A, actor ID, verified scope và stable command ID.
- Queue producer được xác thực; worker không sử dụng dữ liệu client như quyền cấp phép.
- Worker workload chỉ có quyền đọc view cần thiết; truy vấn không trả row B.
- Object được ghi trong namespace được phép, mã hóa/retention theo policy.
- Report chỉ có các cột được phép, không có marker B.
- Download gateway kiểm tra quyền với object cụ thể.
- Audit requested, accepted, committed và downloaded nếu có được liên kết với outcome đúng.
- Khi cleanup, object và URL thử không còn dùng được theo cơ chế đã định.

Đường thành công là một baseline quan trọng để đánh giá negative cases, nhưng **không thay thế chúng**.

## 10. Negative path: request bị từ chối nhưng vẫn có tác dụng?

### 10.1. Các trường hợp điển hình

| Tình huống | Expected decision | Side-effect invariant |
|---|---|---|
| viewer_A yêu cầu export A | DENY | Không có job/file mới |
| admin_A yêu cầu export B | DENY | Không đọc hoặc xuất B |
| Token sai audience | DENY | Không enqueue command |
| Client giả header Internal-Admin | DENY theo principal thật | Không ghi actor giả |
| Resource đã bị chuyển tenant | Revalidate/deny nếu ngoài scope | Không xuất dữ liệu từ owner cũ |
| Workload lạ đưa job vào queue | REJECT | Worker không thực hiện |
| Command thiếu verified tenant | HOLD/REJECT | Không dùng default tenant |
| Download object B bằng session A | DENY | Không lộ file/metadata B |
| Job với permission đã revoke | Theo policy, thường DENY/HOLD | Không tạo file trái quyền |
| Signed URL hết hạn/đã revoke | DENY | Không truy cập được object qua đường được kiểm soát |

### 10.2. Đừng chỉ assert trạng thái HTTP

Giả sử API trả 403 nhưng do code thứ tự sai, command đã được ghi vào outbox trước AuthZ. Worker vẫn tạo file. Khi test chỉ nhìn response, hệ thống được đánh giá nhầm là an toàn.

Cần truy vấn **command store, outbox, queue, job state, database access, object store và audit** trong cửa sổ eventual consistency phù hợp. Không xuất hiện file ngay sau response chưa đủ chứng minh sẽ không có file đến muộn; phải chốt sau deadline và kiểm tra cả sự kiện đến trễ.

## 11. Kiểm thử actor, executor và security context qua từng hop

Một hành động từ người dùng tới worker có ít nhất hai danh tính:

- **Initiator:** người hoặc automation khởi tạo yêu cầu.
- **Executor:** service/workload thực thi tại từng hop.

Có thể có **delegated actor**, **subject** và **target resource** khác nhau. Nếu audit chỉ ghi executor=system, khả năng truy vết và đánh giá mục đích giảm mạnh.

### 11.1. Tình huống ngữ cảnh bị đánh tráo

Client gửi request với actor_id=admin_B trong body, nhưng token đã xác minh thuộc admin_A. Nếu API chỉ chuyển payload xuống queue rồi worker tin actor_id, hệ thống có thể xử lý như B.

**Kiểm thử:** thay actor, tenant, scope và role trong header/body; xác minh API và worker luôn sử dụng security context có nguồn gốc đáng tin, không phải tự nhận từ client.

### 11.2. Workload identity không thay quyền user

Worker có thể có quyền hệ thống để thực hiện chức năng, nhưng quyền đó không được tự biến request bị từ chối thành hành động hợp lệ. AuthZ cần bao gồm **quyền của initiator và quyền của executor** theo contract, với điều kiện cụ thể cho action/resource.

### 11.3. Token forwarding và delegation

Token hợp lệ cho Report API không mặc nhiên hợp lệ cho Billing API. Kiểm tra issuer, audience, expiry, scope và quyền thay mặt. Khi token exchange được sử dụng, token mới phải nhắm đúng audience, giới hạn hành động và ghi lại provenance.

Test phải phủ cả trường hợp token có chữ ký hợp lệ nhưng **sai audience**; đây là lỗi thường bị bỏ qua nếu mock chỉ kiểm tra signature.

## 12. Confused deputy test xuyên composition

**Confused deputy** là khi thành phần có quyền rộng thực hiện việc vượt quyền thay cho caller quyền thấp. Đây là rủi ro riêng của composition vì các thành phần nhìn thấy những quyền và ngữ cảnh khác nhau.

Ví dụ: Report Worker dùng service account có quyền SELECT toàn bộ bảng. API cho người dùng lựa chọn tenant_id trong request. Worker đọc tenant này mà không đối chiếu ownership.

### 12.1. Ba lớp test

1. **Caller boundary:** admin_A không thể được chấp nhận cho resource B.
2. **Worker boundary:** job có payload tenant B nhưng initiator A bị từ chối, dù message đến từ queue.
3. **Data boundary:** workload role/DB policy không được phép đọc bảng hoặc dữ liệu ngoài phạm vi.

### 12.2. Negative proof

Để chứng minh phòng vệ chiều sâu, test riêng lúc một lớp logic bị giả lập lỗi trong staging: nếu worker code gửi query vượt scope thì database IAM/row-level policy có chặn được không? Không được cố bypass production. Nếu một lớp bảo vệ không tồn tại, ghi là khoảng trống thiết kế thay vì đánh dấu PASS vì “API hiện nay đã kiểm tra”.

## 13. Kiểm thử phân tách tenant ở mọi tầng

Một API có WHERE tenant=A không bảo đảm cache, queue, object storage và download gate cũng được phân tách.

| Tầng | Key/scope bắt buộc | Test tiêu cực |
|---|---|---|
| HTTP/API | Principal, resource, tenant | A gọi resource B |
| DB | Tenant ownership hoặc row-level policy | Query cố lấy row B |
| Queue | Command ID, verified tenant | Payload và producer đổi tenant |
| Cache | Principal/resource/tenant/policy version | Key collision A/B |
| Search index | Tenant filter bắt buộc | A tìm marker của B |
| Object store | Tenant/prefix hoặc object policy | Workload A đọc object B |
| Download | User/session, object ownership, expiry | Copy URL B sang A |
| Audit/telemetry | Tenant và quyền truy vấn | Operator A truy vấn log B |
| Notification | Recipient thuộc đúng chủ thể/scope | Tên file hoặc link B gửi A |

### 13.1. Dữ liệu kiểm thử cố tình trùng ID

Tạo resource id giống nhau trong hai tenant khi mô hình ID cho phép. Nếu code chỉ cache theo resource_id mà thiếu tenant, có thể xảy ra cross-tenant cache hit. Tạo test song song để bắt lỗi này; test tuần tự đôi khi không bộc lộ.

### 13.2. Lộ dữ liệu qua metadata

Ngay khi file B không tải được, response 404/403 khác nhau, object size, filename, timing hoặc số liệu thống kê có thể tiết lộ sự tồn tại của B. Khi đánh giá tenant isolation, xác định rõ metadata nào cần được bảo vệ và thiết kế response không vô tình lộ thông tin nhạy cảm.

## 14. Retry, duplicate và idempotency xuyên dịch vụ

Nhiều hệ thống dùng at-least-once delivery. Một command có thể được giao nhiều lần dù người dùng chỉ nhấn một lần.

### 14.1. Kịch bản nguy hiểm

Worker ghi file vào storage rồi crash trước khi commit job state. Queue redeliver, worker tạo file thứ hai và thông báo hai đường tải. Một unit test tạo file có thể pass, nhưng composition đã tạo tác dụng lặp.

### 14.2. Invariants cho retry

- Stable command ID đại diện một yêu cầu nghiệp vụ.
- Mỗi attempt có attempt ID riêng nhưng không biến thành command mới.
- State machine phân biệt requested, running, committed, failed, cancelled.
- Idempotency store bền vững và có unique constraints phù hợp.
- Object key/manifest được liên kết với command ID và version.
- Crash giữa write object và state commit được phát hiện, cleanup hoặc resume.
- Retry không thay đổi actor/tenant/purpose hoặc làm rộng quyền.
- Audit phân biệt attempt với kết quả cuối, không ghi hai lần committed nếu chỉ một tác dụng.

### 14.3. Pseudocode an toàn

~~~text
onExportMessage(message, trustedTransport):
    producer = verifyProducerIdentity(trustedTransport)
    if not producerCanSend(producer, "report.export.requested"):
        rejectAndAudit("UNAUTHORIZED_PRODUCER")
        return

    command = loadAuthoritativeCommand(message.commandId)
    if command is missing or command.status == CANCELLED:
        rejectAndAudit("UNKNOWN_OR_CANCELLED_COMMAND")
        return

    if not verifyCurrentAuthorization(command.initiator,
                                      command.tenant,
                                      command.resource):
        denyCommandAndAudit(command)
        return

    claim = reserveIdempotencyKeyAtomically(command.id)
    if claim.isAlreadyCommitted:
        return claim.existingResult

    data = readAuthorizedDataset(command.tenant, command.resource)
    object = writeDeterministicTenantScopedObject(command.id, data)
    commitResultWithOutbox(command.id, object.reference)
    publishCompletionThroughOutbox(command.id)
~~~

Pseudocode không mô tả đầy đủ transaction giữa DB và object storage: production cần xử lý object mồ côi, timeout, lease fencing, retry và reconcile. Điểm cốt lõi là **không dựa vào queue ack để suy rằng tác dụng đã được commit duy nhất**.

## 15. Thứ tự event và trạng thái phân tán

### 15.1. Không có tổng thứ tự tuyệt đối

Trong hệ thống nhiều service, occurred_at, ingested_at và committed_at khác nhau. Một event gửi sớm có thể nhận muộn; đồng hồ host có thể lệch. Không sử dụng timestamp không đáng tin để quyết định event quyền nào mới hơn.

### 15.2. Ví dụ lỗi cấp quyền

- T1: ROLE_GRANTED phiên bản 8.
- T2: ROLE_REVOKED phiên bản 9.
- T3: Event phiên bản 9 đến worker.
- T4: Event phiên bản 8 đến trễ.
- T5: Worker dùng “last message wins”, bật lại role.

**Test E2E:** mô phỏng đảo thứ tự delivery; worker chỉ áp dụng phiên bản mới hơn từ nguồn có thẩm quyền. Sau đó thử hành động thực tế với credential đã thu hồi, kiểm tra DENY và không có side effect.

### 15.3. Causal relation quan trọng hơn wall-clock

Dùng command ID, transaction ID, entity version, causation ID hoặc parent event theo ngữ nghĩa. Trace ID hỗ trợ liên kết lời gọi nhưng **không phải chứng cứ actor hoặc thứ tự commit**.

## 16. Time-of-check/time-of-use và revocation

**TOCTOU** xuất hiện khi điều kiện đúng lúc kiểm tra ban đầu nhưng sai khi hành động thực sự diễn ra.

### 16.1. Kịch bản

- 09:00: admin_A có quyền export A, API chấp nhận job.
- 09:01: Security team thu hồi quyền admin_A.
- 09:04: Worker bắt đầu đọc dữ liệu.
- 09:05: Worker tạo link tải.

Nếu worker chỉ tin quyết định lúc 09:00, quyền đã bị thu hồi có thể không phát huy tác dụng.

### 16.2. Thiết kế kiểm thử

Test phải dựa trên **policy đã định cho revocation**:

1. Tạo job hợp lệ rồi giữ worker ở trạng thái pending trong môi trường thử.
2. Thu hồi role hoặc session ở nguồn có thẩm quyền.
3. Cho worker tiếp tục.
4. Kiểm tra authz tại execution boundary và kết quả cuối.
5. Nếu đã tạo object trước revoke, thử truy cập link sau revoke.
6. Ghi latency cho cache invalidation và token/session revocation.
7. Đánh giá những tác dụng bên ngoài không thể đảo.

Với export nhạy cảm, recheck ở điểm đọc dữ liệu và/hoặc cấp link thường cần được xem xét. Các ngoại lệ cần được nêu rõ, không mặc định “enqueue thành công là vĩnh viễn có quyền”.

### 16.3. Signed URL là capability

Một signed URL đã phát hành có thể được sử dụng mà không cần phiên của người tạo, tùy cách triển khai. Thu hồi role của user không tự động thu hồi URL đã phát hành. E2E test cần kiểm tra TTL, giới hạn object, khả năng revoke hoặc cơ chế download gateway và quyền chia sẻ theo contract.

## 17. Kiểm thử lỗi từng hop và hành vi fail-safe

Một E2E test mạnh chủ động làm hỏng từng phụ thuộc trong phạm vi thử.

| Vị trí lỗi | Stimulus trong sandbox | Điều cần xác minh |
|---|---|---|
| Gateway/IdP | Token không xác minh được | Deny, không tạo command |
| Policy engine | Timeout/không có policy | Deny/hold, không dùng allow mặc định |
| Command DB | Commit lỗi | Không trả trạng thái accepted giả |
| Outbox relay | Tạm dừng phát event | Không mất command; có backlog/alert |
| Queue | Delay/redelivery | Idempotent, không lẫn tenant |
| Worker | Crash sau khi đọc DB | Không lộ file dở dang, có retry an toàn |
| DB | Timeout/partial read | Không completed giả, không trả báo cáo sai |
| Storage | Write fail/permission deny | Không public object bán phần |
| Audit collector | Offline | Bền vững event quan trọng hoặc degraded mode rõ |
| Notification | Gửi sai route/timeout | Không thông báo sai người |
| Download gateway | AuthZ unavailable | Không public fallback |
| External partner | Không ack/cập nhật | Theo dõi pending và escalations |

### 17.1. Fault injection có ranh giới

Không cố tình tắt audit production của mọi khách hàng hoặc cắt shared network để chứng minh detector. Dùng staging, test namespace, synthetic tenant hoặc canary có phạm vi được duyệt và nút dừng.

### 17.2. Bất biến khi lỗi

Một thành phần hỏng **không được tạo quyền mới**. Khi policy service lỗi, đừng coi request nội bộ là trusted. Khi storage write lỗi, không được gửi link mà object chưa hoàn chỉnh. Khi collector chậm, không được tuyên bố đã có audit nếu yêu cầu bền vững chưa đạt.

### 17.3. Degraded mode hợp lý

Có thể tạm ngưng export nhưng cho phép học viên xem khóa học đang học. Đó là suy giảm chức năng có kiểm soát. Mục tiêu không phải mọi service luôn thành công trong mọi lỗi, mà là **trạng thái cuối vẫn không vi phạm bất biến bảo mật**.

## 18. Kiểm thử timeout, cancellation và compensation

Một chuỗi E2E có thể có nhiều loại thời hạn: HTTP timeout, queue visibility timeout, job deadline, URL TTL và data retention.

### 18.1. Timeout không chứng minh rollback

Client timeout ở 30 giây không có nghĩa job phía sau đã dừng. Nếu user thử lại, hai command có thể chạy. Cần xác định idempotency key ở entry point và trạng thái job để client biết kết quả chưa rõ.

### 18.2. Cancellation có ngữ nghĩa rõ

Nếu cancel job trước khi worker chạy, worker phải nhận trạng thái hủy từ authoritative command store. Nếu job đã ghi file, cancel phải có cách thu hồi link, xóa object hoặc đánh dấu trạng thái không thể hủy hoàn toàn theo contract.

### 18.3. Compensation không thể luôn đảo mọi tác dụng

Một export đã tải xuống hoặc email đã gửi không thể thu hồi một cách chắc chắn chỉ bằng xóa bản ghi nội bộ. Khi thiết kế saga, phải phân biệt:

- **Compensatable:** có thể hoàn nguyên trạng thái hợp lệ trong giới hạn.
- **Irreversible:** tác dụng đã rời hệ thống hoặc bên nhận đã lưu bản sao.
- **Unknown:** chưa có bằng chứng hoàn tất hoặc hoàn nguyên.

Test cần xác minh thông báo cho người dùng và trạng thái incident chính xác, không chỉ xem compensation handler trả 200.

## 19. Chuyển tiếp dữ liệu, privacy và purpose

Composition không chỉ truyền quyền mà còn truyền **dữ liệu có điều kiện sử dụng**. Một service được phép nhận dữ liệu để tạo báo cáo không tự được phép gửi cùng dữ liệu tới marketing pipeline.

### 19.1. Data contract

| Thuộc tính | Ví dụ Report Export | Test |
|---|---|---|
| Purpose | Báo cáo tiến độ học tập | Worker không dùng cho marketing |
| Allowed fields | Course ID, progress percentage | Không xuất email riêng tư hoặc auth token |
| Classification | Personal/internal theo field | Storage/route phù hợp |
| Tenant scope | Chỉ tenant đã authorized | Cross-tenant negative test |
| Recipient | Admin có quyền, không public | Link sharing và recipient tests |
| Retention | Object tạm có TTL xác định | Expiry/delete proof |
| Consent/rights | Điều kiện áp dụng cho dữ liệu cần xử lý | Recheck policy khi liên quan |
| Derived data | Report hoặc cache kết quả | Data lineage và deletion |

### 19.2. Thử field mới trong schema

Thêm trường private_notes vào DB model trong môi trường thử. Nếu worker serialize toàn bộ ORM entity, report mới có thể tự nhiên chứa private_notes dù mọi test cũ pass. E2E test phải kiểm tra **artifact thực tế** bằng allowlist, không chỉ kiểm tra SQL query.

### 19.3. Multi-purpose composition

Một event được tạo cho security audit không tự được dùng làm dữ liệu marketing. Cần xác định purpose tại nơi phát và nhận, cùng phạm vi quyền, lưu giữ và xử lý khi người dùng thay đổi lựa chọn liên quan.

## 20. Kiểm thử downstream provider và callback

Khi chuỗi đi ra bên thứ ba, hệ thống không thể giả định request đã gửi bằng với kết quả hoàn tất.

### 20.1. Các tình huống

- Provider trả 202 Accepted nhưng xử lý thất bại sau đó.
- Callback bị gửi trùng hoặc đến muộn.
- Callback bị giả mạo bằng request không có chữ ký/identity hợp lệ.
- Provider nhận sai tenant/recipient do mapping lỗi.
- Retry sau timeout tạo hai yêu cầu.
- Hợp đồng hoặc key bị thu hồi nhưng worker dùng cache credential cũ.

### 20.2. Test contract

Dùng sandbox provider hoặc stub có trạng thái được kiểm soát, sau đó xác minh giao tiếp thật trong phạm vi được phép. Test signature/identity verification, callback version, idempotency, failure status, retry và compensation. Phải biết **điều gì đã được xác nhận ở phía đối tác** và điều gì còn unknown.

Không dùng callback được gửi từ một địa chỉ IP “nội bộ” làm bằng chứng xác thực duy nhất.

## 21. Mixed-version composition và schema evolution

Khi rolling deployment, service A v2 có thể gọi B v3, trong khi worker v1 còn đọc queue. Hệ thống không chạy cùng một version tại mọi thời điểm.

### 21.1. Compatibility matrix

| Producer | Consumer | Điều cần chứng minh |
|---|---|---|
| API v2 | Worker v2 | Baseline đang chạy |
| API v2 | Worker v3 | Old producer tương thích |
| API v3 | Worker v3 | New path đúng |
| API v3 | Worker v2 | Hành vi rollback được xác định |
| Queue replay v1 | Worker v3 | Old event xử lý đúng hoặc quarantine |
| API v3 | Download v2 | Object metadata/scope không bị hiểu sai |

### 21.2. Không được mở scope khi gặp schema lạ

Nếu worker cũ không hiểu trường resource_scope trong event v3, không được mặc định export toàn tenant hoặc toàn bộ dữ liệu. Event chưa hỗ trợ phải bị reject/hold hoặc dùng bộ chuyển đổi version được kiểm chứng, không tự suy theo quyền rộng.

### 21.3. Expand–migrate–contract

Với thay đổi database và event schema, xây kế hoạch tương thích hai chiều trong cửa sổ rollout, rồi chỉ xóa trường/đường cũ khi các consumer đã chuyển. Down migration phá hủy dữ liệu không phải lựa chọn rollback mặc định.

### 21.4. Security regression không chỉ là snapshot

Một request trả JSON đúng shape nhưng token được chuyển tiếp sai audience vẫn là lỗi. Contract test cần bao gồm semantic security: actor/source, policy version, tenant scope, outcome và error handling, không chỉ kiểm tra tên field.

## 22. Kiểm thử tính toàn vẹn và completeness của audit

### 22.1. Audit ở đâu?

Cần event tại các điểm quyết định và commit quan trọng:

- report.export.requested tại API.
- report.export.denied khi AuthZ từ chối.
- report.export.accepted khi command thực sự được ghi nhận.
- report.export.completed khi job và object state đạt semantics đã định.
- report.export.failed khi thất bại cuối.
- report.download.denied/completed tại download boundary.
- component.security_config.changed nếu quyền/cấu hình bị sửa.

### 22.2. Chuỗi liên kết

Audit event nên chứa request ID, command ID, correlation, initiator, executor, verified tenant, resource, policy version, outcome và timestamp có ngữ nghĩa rõ.

### 22.3. Reconciliation test

~~~text
for each committedExportJob in authoritativeJobStore:
    expected = auditStore.findEvent(
        type="report.export.completed",
        commandId=committedExportJob.commandId
    )
    if expected is absent after declaredIngestionLag:
        reportAuditGap(committedExportJob.commandId)

for each completedAuditEvent in auditStore:
    job = authoritativeJobStore.find(event.commandId)
    if job is absent or job.status != COMPLETED:
        reportOutcomeMismatch(event.eventId)
~~~

Đoạn mã giả cần được điều chỉnh theo trạng thái, retention và eventual consistency thật. Hash chain hoặc append-only có thể giúp phát hiện sửa record đã lưu, nhưng **không chứng minh event chưa bao giờ được tạo đã tồn tại**. E2E kiểm thử completeness phải dựa trên nguồn có thẩm quyền như DB transaction/outbox.

### 22.4. Kiểm thử thiếu telemetry

Khi audit collector offline, hệ thống có giám sát queue lag, producer heartbeat và reconciliation gap không? Dashboard “healthy” có chỉ dựa vào process sống? Điều này phải được thử độc lập với các detection fixture.

## 23. Kiểm thử phát hiện và phản ứng sau chuỗi lỗi

Một security control có thể chặn cross-tenant export nhưng không tạo alert, khiến đội ứng cứu không biết có nỗ lực xâm nhập. Ngược lại, detector có thể báo nhưng quyền vẫn bị vượt qua.

Cần báo riêng:

- **CONTROL_PASS:** hành động trái phép không có tác dụng.
- **TELEMETRY_PASS:** event được tạo, có provenance và đúng outcome.
- **DETECTION_PASS:** rule nhận diện đúng theo điều kiện và budget.
- **ROUTING_PASS:** alert đến test sink/on-call được phân công.
- **RESPONSE_PASS:** runbook hoặc automation thực hiện hành động phù hợp và có audit.

### 23.1. Đo thời gian

Đo từ ground truth đến event, ingest, detection, delivery và acknowledge. Không dùng một con số MTTD nếu có những case không được phát hiện; coverage, false negative và độ trễ phải được đánh giá cùng nhau.

### 23.2. Không tự động phản ứng quá quyền

Một alert giả từ nguồn không đáng tin có thể gây khóa hàng loạt tài khoản nếu automation có quyền quá rộng. Test signal provenance, anti-flood, rate limit, action scope và quy trình phê duyệt cho phản ứng có tác động lớn.

## 24. Performance và chống lạm dụng xuyên tenant

Một service mới có thể tăng tải lên DB, queue hoặc storage làm ảnh hưởng dịch vụ chính của các tenant khác.

### 24.1. Những nguồn cạn kiệt

- Admin thử tạo hàng nghìn report đồng thời.
- Job lọc dữ liệu không giới hạn số row.
- Worker dùng chung connection pool với login API.
- Queue retry bùng nổ khi object storage lỗi.
- Report object không có TTL làm đầy storage.
- Alert route phát một incident cho mỗi retry duplicate.

### 24.2. Bộ test

Chạy tải tổng hợp trong sandbox, đo concurrency, queue age, DB pool saturation, p95/p99, retry, dead-letter, object count và hành vi của API cốt lõi. Test việc vượt quota ở một tenant **không làm tăng quyền, không trả dữ liệu tenant khác và không phá SLO của tenant khác ngoài budget đã duyệt**.

### 24.3. Backpressure là một quyết định bảo mật

Khi quá tải, worker có thể giảm concurrency hoặc từ chối job mới; đừng bỏ AuthZ, tắt audit hay tăng IAM permission để “giảm lỗi”. Retry phải có giới hạn, jitter/backoff và idempotency để tránh khuếch đại sự cố.

## 25. Cấu trúc bộ E2E tests cho CI/CD

Có thể phân loại theo tốc độ và độ rủi ro:

| Test tier | Khi chạy | Nhiệm vụ |
|---|---|---|
| Tier 0: static/contract | Mỗi PR liên quan | Schema, IAM/IaC diff, dependency, rule validation |
| Tier 1: focused integration | Mỗi PR hoặc build | Trust boundary cục bộ, AuthN/AuthZ, idempotency |
| Tier 2: E2E security staging | Trước promote | Golden và negative flows, object/download assertions |
| Tier 3: fault/mixed-version | Release quan trọng, theo lịch | Crash, retry, revocation, compatibility, rollback |
| Tier 4: controlled canary | Sau deploy có phê duyệt | Synthetic probe với config và identities production |
| Tier 5: game day | Theo chu kỳ rủi ro | Ứng cứu, observability degradation và recovery |

### 25.1. Security gate

~~~mermaid
flowchart TD
    A[Change code / policy / schema] --> B[Threat impact & invariant map]
    B --> C[Contract / static / unit checks]
    C --> D[Integration negative tests]
    D --> E[E2E staging security test]
    E --> F{Critical invariants pass?}
    F -->|Không / chưa có bằng chứng| G[Block promotion, assign owner]
    F -->|Có| H[Canary scoped rollout]
    H --> I[Observe & reconcile]
    I --> J{Healthy + secure?}
    J -->|Không| K[Isolate / rollback / fix-forward]
    J -->|Có| L[Gradual promote]
~~~

Không biến test bị skip hoặc môi trường lỗi thành PASS. Với kiểm soát quan trọng, chính sách release phải xử lý BLOCKED rõ ràng thay vì mặc định tiếp tục.

## 26. Canary, rollback và tính liên tục của bất biến

### 26.1. Canary phải đo bảo mật, không chỉ response time

Theo dõi deny ratio theo scope, số cross-tenant attempts, audit completeness, object sharing, job retries, queue backlog, data output classification và policy errors. Có trigger dừng đã được chốt trước.

### 26.2. Rollback không hoàn nguyên mọi side effect

Việc quay về container image cũ không thu hồi signed URL hoặc xóa object đã phát hành. Không có nghĩa queued command mới được worker cũ hiểu đúng. Cần test rollback với dữ liệu, schema, events và quyền đã thay đổi, đồng thời có phương án revoke/cleanup.

### 26.3. Khi rollback không an toàn

Nếu bản cũ có lỗi phân quyền hoặc không hiểu schema mới, không quay về chỉ vì đơn giản. Có thể dừng intake, cô lập worker, giữ queue, cấm download và sửa tiến có kiểm soát. Mục tiêu là **giữ bất biến**, không phải đạt một nhãn “rollback succeeded”.

## 27. Mẫu orchestration một E2E security test

Đây là pseudocode mô tả cách test runner nên tổ chức assertions. Nó không phải script sẵn chạy trên một stack cụ thể.

~~~text
test "forbidden cross-tenant export":
    runId = createUniqueRunId()
    tenantA, tenantB = provisionSyntheticTenants()
    adminA = provisionIdentity(tenantA, permissions=["export:A"])
    resourceB = createSyntheticReportResource(tenantB)

    try:
        truthBefore = snapshotAuthoritativeSources(runId, tenantA, tenantB)

        response = callExportApiAs(
            actor=adminA,
            resource=resourceB,
            correlation=runId
        )

        assert response.indicatesDenial
        assert response.exposesNoSensitiveTenantBMetadata

        decision = queryVerifiedAuthorizationDecision(runId)
        assert decision.principal == adminA.principalId
        assert decision.targetTenant == tenantB.id
        assert decision.outcome == DENY

        afterWindow = waitUntilObservationDeadline(
            maxQueueLag, maxIngestionLag
        )

        commands = queryCommandStoreByCorrelation(runId)
        objects = queryObjectStoreInSyntheticScope(runId)
        jobEffects = queryCommittedJobsByCorrelation(runId)

        assert commands.containsNoCommittedForbiddenCommand
        assert objects.containsNoForbiddenExportForTenantB
        assert jobEffects.containsNoForbiddenOperation

        audit = queryAuditByCorrelation(runId)
        assert audit.containsExpectedDenialWithVerifiedActor
        assert audit.containsNoFalseCommittedOutcome

        assert noCrossTenantSensitiveInformationWasReturned
        reportVerdictWithEvidenceRefs(PASS)
    finally:
        revokeTestCredentials()
        cancelRemainingSyntheticJobs()
        deleteSyntheticObjectsAndResources()
        verifyCleanup()
~~~

Trong thực tế, test phải xử lý lỗi timeout, quyền truy vấn oracle, clock skew và dữ liệu đến muộn. **Một kết quả PASS cần bằng chứng ở nguồn có thẩm quyền**, không được tạo bằng việc chỉ chờ vài millisecond rồi thấy chưa có file.

## 28. Báo cáo test có thể tái lập

Một báo cáo kiểm thử cần cho phép người có quyền xem bằng chứng hiểu rõ thứ gì đã chạy, phiên bản nào và tại sao kết luận đúng.

### 28.1. Ví dụ kết quả

~~~yaml
run_id: e2e-secure-composition-run-007
test_id: E2E-COMPOSE-EXPORT-004
environment: staging
topology_version: topology-2026-12-03
artifact_digests:
  report_api: sha256:example_api_digest
  export_worker: sha256:example_worker_digest
policy_version: authz-p24
event_schema_version: 3
stimulus:
  actor: admin_A_synthetic
  target_resource: progress_B_synthetic
  expected_decision: deny
ground_truth:
  authz_decision_ref: authz_run007
  decision: deny
observed:
  command_committed: false
  forbidden_object_created: false
  forbidden_data_returned: false
  denial_audit_ref: audit_run007
  alert_route: security-test-sink
checks:
  authz: pass
  tenant_isolation: pass
  no_forbidden_side_effect: pass
  actor_provenance: pass
  audit_semantics: pass
  cleanup: pass
verdict: PASS
limitations:
  - "Synthetic staging identities và data"
~~~

Các chuỗi digest chỉ là placeholder trong ví dụ; báo cáo thực tế phải lưu digest và phiên bản có thể xác minh. Không dùng tên image tag có thể thay đổi làm bằng chứng một bản đã kiểm thử.

### 28.2. Phân loại verdict

- **PASS:** stimulus được xác minh, toàn bộ assertion bắt buộc trong phạm vi test đạt.
- **FAIL:** có bằng chứng về điều kiện bắt buộc không đạt hoặc bất biến bị vi phạm.
- **BLOCKED:** môi trường/test setup không tạo được kết quả đủ giá trị.
- **PARTIAL:** mới xác minh một phần chuỗi; còn ranh giới hoặc nguồn oracle chưa có.
- **UNKNOWN:** trạng thái hệ thống thật không đủ bằng chứng để kết luận; cần cách xử lý rủi ro riêng.

Ví dụ, nếu object store test không có quyền truy vấn kết quả, không thể khẳng định “không tạo object” chỉ vì API trả 403. Ghi PARTIAL hoặc BLOCKED theo định nghĩa tổ chức, không đánh dấu PASS.

## 29. Anti-pattern trong E2E security testing

| Cách làm sai | Vì sao thiếu | Cách cải thiện |
|---|---|---|
| Chỉ test HTTP 200/403 | Không biết side effects | Truy vấn command/DB/storage/audit |
| Happy path với admin toàn quyền | Che lỗ hổng AuthZ | Identity matrix và negative tests |
| Một tenant giả | Không thấy cross-tenant | Tối thiểu hai tenant và marker khác nhau |
| Mock policy luôn ALLOW | Không kiểm tra trust boundary | Integration với policy đúng ngữ nghĩa |
| Tin message có trên queue | Không chứng minh producer/scope | Verify provenance tại worker |
| Chỉ test service riêng lẻ | Bỏ qua context qua hop | Test cả chuỗi có correlation |
| Không kiểm tra expired/revoked permissions | TOCTOU | Recheck và revocation tests |
| Không thử duplicate/replay | Tác dụng lặp | Idempotency và retry injection |
| Không thử policy outage | Fail-open không thấy | Fault injection và state assertion |
| Dùng clock host để suy thứ tự commit | Sai trong hệ phân tán | Transaction/version/causation |
| Chỉ xem audit có event | Không kiểm tra outcome đúng | Reconciliation với authoritative state |
| Test output JSON schema nhưng không xem file | Có thể rò trường mới | Artifact inspection và allowlist |
| Canary chỉ đo latency | Blind spot bảo mật | Security invariants và audit metrics |
| Rollback chỉ đổi image tag | Quyền/data vẫn sai | Mixed-version và side-effect cleanup |
| Không cleanup identity/link thử | Để lại bề mặt tấn công | Finally cleanup và verify |
| Test dùng dữ liệu thật không cần thiết | Nguy cơ quyền riêng tư | Synthetic data và scope |
| Test bị skip vẫn gắn nhãn xanh | Kết luận không có bằng chứng | BLOCKED, gate theo rủi ro |

## 30. Checklist chuẩn bị và thực thi

### 30.1. Trước khi viết test

- [ ] Có sơ đồ topology, ranh giới tin cậy và đường xử lý thực tế.
- [ ] Liệt kê action/resource/tenant/sensitivity của từng hop.
- [ ] Threat model được chuyển thành security invariants có ID.
- [ ] Với mỗi invariant có oracle và bằng chứng có thể truy xuất.
- [ ] Tạo ít nhất hai tenant, identities theo role và dữ liệu tổng hợp.
- [ ] Xác định policy/schema/artifact versions trong phạm vi release.
- [ ] Có quyền kiểm tra state DB/queue/object/audit theo test scope.
- [ ] Có phương án dừng và cleanup mà không ảnh hưởng khách hàng thật.

### 30.2. Trong lúc chạy

- [ ] Stimulus chạy qua entry point thật với actor đã xác minh.
- [ ] Kiểm tra AuthN/AuthZ và audience/scope tại ranh giới liên quan.
- [ ] Kiểm tra context được truyền đúng, không tin client headers.
- [ ] Đối chiếu command, transaction, object và output thực tế.
- [ ] Các trường hợp deny không để lại tác dụng trái phép.
- [ ] Retry, duplicate, replay, out-of-order và TOCTOU đã được thử.
- [ ] Fault injection chứng minh fail-safe và degraded mode.
- [ ] Audit event đúng actor, executor, tenant và outcome.
- [ ] Alert routing được kiểm tra nếu threat scenario đòi hỏi.
- [ ] Đã tính đến event đến muộn và ngân sách quan sát.
- [ ] Cleanup xác minh không còn quyền, object hoặc job thử nguy hiểm.

### 30.3. Trước release

- [ ] Negative critical tests PASS, không có khoảng trống bị coi thành PASS.
- [ ] Version compatibility và rollback path có bằng chứng.
- [ ] Chính sách IAM/network/data đúng artifact được deploy.
- [ ] Có chỉ số bảo mật canary và trigger dừng rõ.
- [ ] Có owner cho FAIL/PARTIAL/BLOCKED và quyết định xử lý phù hợp.
- [ ] Báo cáo có run ID, evidence refs, phiên bản và giới hạn.
- [ ] Đã kiểm tra an toàn khi một component bị chiếm quyền hoặc lỗi.
- [ ] Không phụ thuộc vào giả định cùng tổ chức/cùng mạng là đủ tin.

## 31. Bài tập thực hành

### Bài tập A — 403 nhưng file vẫn được tạo

API trả 403 cho admin_A yêu cầu report tenant B. Sau 10 giây, object store xuất hiện một file chứa dữ liệu B.

**Yêu cầu:** chỉ ra lỗi composition, nguồn cần kiểm tra và cách sửa.

**Gợi ý:** có thể enqueue trước AuthZ hoặc worker tin job không có authority. Kiểm tra command DB/outbox, worker producer identity, scope, transaction order và storage IAM. E2E negative test phải assert cả không có side effect sau observation deadline.

### Bài tập B — Token hợp lệ, sai audience

Learning API token được chuyển tới Billing Service; chữ ký và expiry đúng nhưng audience nhắm Learning API. Billing chấp nhận và trả invoice.

**Yêu cầu:** thiết kế test tránh lỗi.

**Gợi ý:** test JWT với audience sai, issuer sai, scope thiếu và token từ staging; AuthN ở Billing phải xác minh intended recipient. Khi cần delegation, dùng token exchange có scope giới hạn.

### Bài tập C — Worker dùng quyền người khác

Worker có DB superuser, nhận job từ queue chứa tenant ID do client nhập. User A cố thay B và worker sinh báo cáo.

**Yêu cầu:** đề xuất phòng vệ ba lớp và E2E oracle.

**Gợi ý:** API verify actor/resource, worker recheck trusted command, DB/storage role giới hạn scope. Oracle gồm policy decision, DB query result, object metadata và file contents.

### Bài tập D — Quyền bị revoke khi job đang chờ

Admin được chấp nhận export lúc 09:00 nhưng bị revoke lúc 09:01, worker thực hiện 09:05.

**Yêu cầu:** xác định điểm kiểm tra và kết quả mong đợi.

**Gợi ý:** recheck ở execution boundary theo policy, phân biệt trạng thái accepted và committed; kiểm tra object/link không được tạo sai, audit diễn giải rõ. Nếu policy có ngoại lệ, phải có contract và bằng chứng.

### Bài tập E — Duplicate delivery gây hai side effects

Một worker ghi file rồi crash trước ack. Queue redeliver và tạo file thứ hai, khiến người dùng nhận hai link.

**Yêu cầu:** đề xuất cơ chế idempotency và test crash.

**Gợi ý:** stable command ID, result store bền vững, deterministic object reference, reconciliation orphan objects, retry/attempt tracking và test trạng thái sau restart.

### Bài tập F — Event GRANTED đến muộn

Consumer nhận ROLE_REVOKED v9 trước ROLE_GRANTED v8 rồi áp dụng theo thứ tự nhận, làm quyền cũ hoạt động lại.

**Yêu cầu:** đưa ra invariant và test.

**Gợi ý:** monotonic version theo nguồn có thẩm quyền, CAS, bỏ stale event; thử authorization thật sau khi cả hai event đến và kiểm tra DENY.

### Bài tập G — Rollback làm rộng export

Producer v3 thêm trường allowed_fields để giới hạn cột, worker v2 không hiểu nên mặc định xuất mọi cột.

**Yêu cầu:** lập mixed-version test và quyết định release.

**Gợi ý:** unknown version/scope phải reject/hold; matrix API v3 → worker v2 trong rollback window. Không rollback về bản làm rộng dữ liệu; cân nhắc fix-forward/cô lập.

### Bài tập H — Audit có nhưng không chứng minh commit

Audit pipeline chứa event report.export.completed, nhưng object storage không có object và job DB ghi FAILED.

**Yêu cầu:** phân loại lỗi và sửa oracle.

**Gợi ý:** producer gắn outcome sai hoặc phát trước commit. Audit không tự là ground truth; đối chiếu job state, object metadata, outbox. Chỉ phát completed theo semantics sau khi trạng thái bền vững.

### Bài tập I — Signed URL sống sau revocation

Admin_A được cấp link tải báo cáo A rồi bị thu hồi role. Link tiếp tục tải được mà không qua download gateway.

**Yêu cầu:** đánh giá blast radius và lựa chọn thiết kế.

**Gợi ý:** URL là capability có scope/TTL riêng. Test expiry, revoke, object policy, gateway download nếu cần; không suy rằng revoke role tự hủy URL.

### Bài tập J — Test chỉ dùng mocks

Nhóm có 300 unit tests PASS và mock policy always-allow. Sau release, worker có quyền đọc Billing DB và xuất dữ liệu sai tenant.

**Yêu cầu:** bổ sung những test tiers nào trước deployment tiếp theo?

**Gợi ý:** threat model/boundary inventory, IAM deny tests, integration với policy/DB thật tương đương, cross-tenant negative E2E, object output assertions, fault injection và canary.

## 32. Kết luận

**Kiểm thử composition theo luồng end-to-end** là phương pháp chứng minh tính an toàn **của hệ thống được kết hợp**, không chỉ tính đúng của từng component. Một luồng phân tán phải giữ nguyên identity, scope, mục đích, authorization và ngữ nghĩa outcome khi đi qua gateway, API, queue, worker, database, storage và nhà cung cấp bên ngoài.

Cách tiếp cận hiệu quả là bắt đầu từ **bất biến bảo mật và threat model**, dựng test có ground truth và oracle độc lập, tạo cả tình huống được phép lẫn tình huống phải từ chối, rồi kiểm chứng side effects và audit sau thời hạn eventual consistency. Retry, duplicate, replay, revocation, fault injection, schema drift, canary và rollback là một phần của bài kiểm thử — không phải ngoại lệ.

Khi mọi ranh giới có danh tính, quyền, dữ liệu và hành vi lỗi được xác minh, tổ chức mới có thể tiến hóa kiến trúc mà không tăng trust ngầm chỉ vì các service cùng một công ty. **Đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu chỉ có giá trị thật khi toàn bộ chuỗi xử lý có bằng chứng cho thấy chúng tiếp tục được thực thi ở mọi hop.**
