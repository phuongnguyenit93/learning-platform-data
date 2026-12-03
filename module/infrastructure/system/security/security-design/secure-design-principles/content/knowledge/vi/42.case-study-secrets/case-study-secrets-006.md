# Audit việc đọc secret: Case study thiết kế truy vết truy cập bí mật an toàn

## 1. Tình huống mở đầu: Secret được bảo vệ nhưng không biết ai đã đọc

Một nền tảng SaaS giả định tên **Northstar Billing** xử lý hóa đơn cho nhiều doanh nghiệp (tenant). Ứng dụng dùng API credential của nhà cung cấp thanh toán, khóa xác minh webhook, mật khẩu database, khóa mã hóa và token tích hợp đối tác. Những giá trị này được lưu trong một dịch vụ quản lý secret thay vì ghi thẳng vào mã nguồn.

Sau khi phát hiện credential thanh toán bị sử dụng ở một môi trường lạ, đội bảo mật mở nhật ký của secret manager. Họ chỉ thấy một service account đã gọi API đọc secret nhiều lần. Service account đó lại được dùng chung bởi Billing API, payment worker và CI/CD. Không ai xác định được workload nào đã nhận giá trị, phiên bản secret nào được phục vụ, liệu có quyền hợp lệ lúc đọc, hay sự kiện nào thực ra chỉ là request bị từ chối.

Đề xuất bật debug và ghi nguyên response secret manager để điều tra là sai: **audit phải tăng khả năng quy trách nhiệm nhưng không sao chép bí mật vào một nơi rủi ro mới**.

Bài này thuộc chương **Case study secrets** trong module **Secure Design Principles**. Trọng tâm là triển khai nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **fail secure**, xác định **ranh giới tin cậy** và giảm **bề mặt tấn công** khi thiết kế audit cho việc đọc secret.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt yêu cầu đọc, quyết định cấp quyền, giá trị đã được phục vụ, việc dùng secret và cache hit.
2. Xây audit event có actor, secret reference, version, context, decision, outcome và provenance nhưng không chứa secret.
3. Xác định và kiểm soát đường đọc qua manager, agent/sidecar, file mount, memory cache, pipeline, backup và công cụ quản trị.
4. Thiết kế IAM/authorization, độ bền audit, kiểm soát sửa/xóa và phát hiện truy cập bất thường.
5. Kiểm thử khi policy engine, KMS, secret manager hoặc audit pipeline lỗi mà không fail open.
6. Viết runbook điều tra, thu hồi, rotation và checklist xác nhận kiến trúc trước triển khai.

## 2. Bối cảnh hệ thống và secret inventory

| Thành phần | Chức năng | Secret cần bảo vệ |
| --- | --- | --- |
| Billing API | Điều phối thao tác hóa đơn | DB credential riêng, không mặc định cần payment token |
| Payment worker | Gọi payment provider | Credential thanh toán ở scope của worker |
| Webhook verifier | Kiểm tra tính xác thực webhook | Verification secret hoặc key reference |
| Export worker | Xuất dữ liệu được cấp phép | Không tự có quyền xem payment secret |
| Secret manager | Lưu, version, cấp secret | Kiểm tra danh tính, chính sách và audit |
| IAM/IdP | Cấp workload identity | Identity, trust relationship, session lifetime |
| KMS/HSM | Thực hiện phép mật mã, bảo vệ key | Key policy, cryptographic operation logs |
| CI/CD | Build và triển khai | Deploy identity ngắn hạn, tránh runtime secret trong build |
| Audit pipeline | Thu thập, lưu và phát hiện sự kiện | Metadata nhạy cảm, không lưu plaintext secret |
| SRE/Security | Điều tra, ứng phó, vận hành | Quyền truy xuất có giới hạn và audit |

Danh mục tài sản ví dụ:

| Secret reference | Owner | Mục đích | Principal được cân nhắc cấp quyền |
| --- | --- | --- | --- |
| payment/provider-credential | Payments | Giao dịch thanh toán | Payment worker |
| payment/webhook-verifier | Payments | Xác minh sự kiện provider | Webhook verifier |
| billing/db-credential | Data Platform | Kết nối DB theo role tối thiểu | Billing API |
| tenant-integration/{tenantRef} | Integrations | Kết nối đối tác theo tenant | Integration worker đúng tenant |
| ci/deploy-token | Platform | Cập nhật môi trường triển khai | Deploy controller theo scope |
| billing/key-reference | Security | Tham chiếu tới KMS/HSM | Workload cần thực hiện phép mật mã cụ thể |

Đây đều là **tên giả định**. Trong production, một secret reference cũng có thể lộ tên khách hàng, provider hoặc kiến trúc nội bộ, nên nó vẫn thuộc dữ liệu cần phân loại.

### Các bất biến phải giữ

- Workload không đọc secret ngoài mục đích và tenant được phê duyệt.
- Thiếu danh tính, policy, version hoặc kết quả đáng tin không biến thành PERMIT.
- Không ghi secret value, token, khóa riêng hoặc plaintext vào audit, log, trace và thông báo lỗi.
- Thao tác đọc và quản lý secret phải có dấu vết theo hợp đồng và mức rủi ro.
- Một workload bị compromise không được dễ xóa mọi bằng chứng liên quan.
- Rotation, revoke, cache và recovery không phục hồi vô điều kiện credential đã bị thu hồi.
- Việc được phép đọc một secret **không** tự cấp quyền đọc các secret khác hoặc quyền quản trị manager.

## 3. Đọc secret, sử dụng secret và KMS decrypt là các sự kiện khác nhau

| Hành động | Nơi có thể quan sát | Không chứng minh được điều gì |
| --- | --- | --- |
| Request read | Secret manager/ingress | Chưa chắc đã được cấp quyền |
| Authorization decision | Policy enforcement/decision point | Chưa chứng minh client đã nhận plaintext |
| Manager served value | Manager data plane | Chưa chứng minh ứng dụng dùng secret |
| Agent cache hit | Agent, sidecar, ứng dụng | Central manager có thể không nhìn thấy |
| KMS decrypt/sign | KMS/HSM | Không nhất thiết xuất private key cho caller |
| Credential dùng ở provider | Client egress/provider log | Không có bằng chứng tự động gắn với một lần secret-read |
| Rotate/revoke | Manager control plane | Chưa chắc bản sao cũ trong memory/file đã biến mất |
| Backup restore | Recovery platform | Không chứng minh secret đã được dùng sau restore |

Ví dụ: payment worker tải một API key khi khởi động và dùng nó 20.000 lần trong ngày. Manager có thể chỉ ghi **một lượt đọc**. Ngược lại, một service đọc sai secret 300 lần và bị từ chối có thể tạo 300 audit events, nhưng không có bằng chứng bí mật đã được tiết lộ qua những yêu cầu đó.

Với KMS/HSM, một phép ký có thể diễn ra bên trong module mà không tiết lộ private key; phải audit **key operation**, không gọi đó là sự kiện tải khóa gốc.

**Kết luận:** định nghĩa đơn vị đo và outcome tại đúng ranh giới quan sát, không nhầm số lượt đọc với số lần sử dụng hay số lần rò rỉ.

## 4. Ba vùng trách nhiệm: control plane, data plane và audit plane

~~~mermaid
flowchart LR
    subgraph Control["Control plane"]
      Operator["Operator / IaC"] --> Policy["Policy, secret version, rotation"]
    end
    subgraph Data["Data plane"]
      API["Billing API"] --> Manager["Secret manager"]
      Worker["Payment worker"] --> Manager
      Verifier["Webhook verifier"] --> Manager
      Manager --> KMS["KMS / HSM"]
    end
    subgraph Audit["Audit plane"]
      Manager --> Collector["Authenticated collector / queue"]
      KMS --> Collector
      Policy --> Collector
      Collector --> Store[("Protected audit store")]
      Store --> SOC["Detection / incident response"]
    end
    Policy --> Manager
~~~

### Những ranh giới cần đánh giá

1. **Workload → manager:** peer identity, TLS, request scope và quyền secret read.
2. **Manager → policy:** action, secret version, tenant, environment, grant và thời hạn.
3. **Manager → workload:** phân phối plaintext đúng client, giới hạn log, cache và memory.
4. **Manager → audit:** event được tạo tại mốc nào so với quyết định và việc trả response?
5. **Audit → storage/SIEM:** ai có quyền đọc/sửa/xóa và mất sự kiện ở bước nào?
6. **Operator → control plane:** ai có thể thay IAM, rotate, disable, xóa secret hoặc tắt audit?

Một private VPC hoặc encrypted channel không tự chứng minh người gọi có **quyền** đọc một secret cụ thể. Manager và các điểm cache/agent cần thực thi scope theo danh tính đáng tin.

## 5. Threat model: rủi ro khi việc đọc không được kiểm soát và truy vết

| Kịch bản | Đường tấn công hoặc lỗi | Thiệt hại | Biện pháp cần đánh giá |
| --- | --- | --- | --- |
| Workload identity bị đánh cắp | Token hợp lệ dùng từ nơi khác | Truy xuất secret trong scope token | TTL, audience, workload binding, anomaly detection |
| Service account dùng chung | API, CI và worker cùng principal | Không truy được workload thật | Danh tính tách biệt, audit provenance |
| Cross-tenant secret read | Worker tin tenantId trong message | Credential của tenant khác bị lấy | Scope/tenant từ nguồn thẩm quyền |
| Log chứa giá trị | Debug serialize response | Secret bị đưa tới logging platform | Allowlist schema trước logging |
| Access metadata leak | Log full secret path/tags | Lộ khách hàng, provider, môi trường | Pseudonymization, RBAC |
| Tampering | App credential xóa audit | Che dấu lạm dụng | Write-only role, storage bảo vệ, độc lập quyền |
| Audit suppression | Agent/cache không phát read event | Blind spot | Inventory mọi đường đọc/cache |
| Fail-open | Policy hoặc manager timeout → trả secret | Vượt quyền | Deny/unavailable, fault testing |
| CI artifact leakage | Token được nhúng vào build log/image | Lộ lâu dài, khó thu hồi | Runtime injection, short-lived identity |
| Backup resurrection | Restore secret version cũ đã revoke | Credential tái hoạt động | Restore gating, revoke replay |
| Log flood | Denied requests làm đầy queue | Mất audit quan trọng | Rate/buffer/priority, alert |
| Fake delivery | Ghi served trước khi gửi response | Sự cố bị điều tra sai | Event outcome semantics |

Giả định attacker có thể là người dùng hợp lệ, một workload bị compromise hoặc operator có quyền rộng; dependency và collector cũng có thể lỗi. **Không tin việc nằm trong cluster là bằng chứng được phép truy cập.**

## 6. Actor–action–resource–context cho secret read

~~~text
Actor: workload identity payment-worker/prod/region-1
Action: secret.version.read
Resource: payment/provider-credential, version v7
Context:
  environment=production
  tenant_scope=platform-payments
  deployment_revision=worker-rev-52
  requested_purpose=payment-capture
  workload_attestation=verified-if-required
Decision: PERMIT / DENY / INDETERMINATE
Delivery outcome: SERVED / NOT_SERVED / UNKNOWN
~~~

Purpose do caller gửi là lời khai, **không** đủ cấp quyền. Nó phải được đối chiếu với role, service identity, job metadata và hoạt động thực tế được phép.

### Phân biệt danh tính

| Principal | Ý nghĩa | Cách ghi |
| --- | --- | --- |
| Human operator | Người thực hiện tác vụ break-glass | Principal ref, approval ref, thời hạn |
| Workload | Process/instance dùng secret | Verified service account/workload ID |
| Deployment | Job hoặc controller triển khai | Build/revision và job identity |
| Delegated actor | Người dùng đã khởi phát nghiệp vụ | Verified delegation context nếu cần |
| Secret owner | Nhóm chịu trách nhiệm | Reference đội/người sở hữu |
| Tenant scope | Miền dữ liệu của secret | Được xác minh từ resource và policy |

Một event có thể cần cả **caller workload** và **người khởi phát**, nhưng không được coi header actorId từ client là danh tính đáng tin.

## 7. Mẫu policy mặc định từ chối cho secret

| Principal | Payment credential | Webhook verifier | DB credential | Integration secret |
| --- | --- | --- | --- | --- |
| Billing API | Không theo mặc định | Không | Đúng DB role cần thiết | Không |
| Payment worker | Đúng secret/version đã cấp | Không | Không | Không |
| Webhook verifier | Không | Đúng secret/version đã cấp | Không | Không |
| Export worker | Không | Không | Theo DB scope riêng | Không theo mặc định |
| CI build runner | Không đọc runtime secrets | Không | Không | Không |
| Deploy controller | Thao tác deploy theo quyền riêng | Không tải plaintext | Không | Không |
| Break-glass operator | Chỉ scope được approval | Chỉ scope được approval | Chỉ scope được approval | Chỉ scope được approval |

### Pseudocode decision

~~~text
evaluate(read):
  if principal not authenticated: DENY
  if resource/secret/version metadata invalid: INDETERMINATE
  if secret disabled, revoked or expired: DENY
  if environment, region or tenant mismatches: DENY
  if policy unavailable/invalid and no approved trusted evaluation: INDETERMINATE
  if principal revoked or explicit block exists: DENY
  if permission does not include secret.version.read: DENY
  if requested version or approval conditions not met: DENY
  otherwise: PERMIT bound to action/resource/context/expiry
~~~

Không có policy grant phù hợp nghĩa là **DENY**, không phải allow. Khi không đánh giá được chính sách, trả unavailable hoặc deny theo hợp đồng nhưng **không cấp plaintext**. Không sửa outage IAM bằng quyền wildcard tới mọi secret.

## 8. Secret version, alias và rotation trong audit

Secret có thể có alias như current/previous và nhiều version tồn tại song song trong giai đoạn thay đổi. Event chỉ ghi "secret ABC đã được đọc" không thể xác định credential nào có khả năng bị lộ.

Audit cần phân biệt:

- Resource reference và requested version/alias.
- Immutable version/generation thực sự được resolve nếu biết.
- Trạng thái enabled/disabled/rotating/revoked khi truy cập.
- Policy version, principal, tenant, environment và response outcome.
- Request ID, timestamp và deployment/rotation correlation.

~~~json
{
  "event_type": "secret.read",
  "requested_ref": "payment/provider-credential",
  "requested_version_alias": "current",
  "resolved_version_ref": "version-7",
  "outcome": "served"
}
~~~

Nếu lỗi xảy ra trước bước resolve, không được đoán rằng alias current đã trả version-7. Dùng version ID không chứa vật liệu bí mật; **không ghi hash thô của plaintext secret** như một phương pháp đánh dấu phiên bản, vì có thể tạo oracle đoán giá trị hoặc lộ tương quan.

## 9. Structured audit schema không chứa plaintext

~~~json
{
  "schema_version": 1,
  "event_id": "evt-9f40",
  "event_type": "secret.read",
  "occurred_at": "2026-12-03T06:00:00.000Z",
  "observed_at": "2026-12-03T06:00:00.071Z",
  "request_id": "req-381a",
  "trace_ref": "trace-295e",
  "principal": {
    "kind": "workload",
    "ref": "payment-worker-prod",
    "environment": "production"
  },
  "resource": {
    "secret_ref": "secret-payment-01",
    "version_ref": "version-7",
    "owner_ref": "team-payments",
    "tenant_scope_ref": "platform"
  },
  "action": "secret.version.read",
  "policy": {
    "decision": "permit",
    "version_ref": "policy-18"
  },
  "outcome": "served",
  "source": "secret-manager-data-plane",
  "source_region": "region-1",
  "authentication_method": "workload-identity",
  "result_code": "ok"
}
~~~

Tất cả định danh và thời gian ở đây là **minh họa**. Schema cần version, field allowlist và bảo vệ metadata. Tuyệt đối không đưa secret value, private key, raw token, Authorization header hoặc decrypted response vào event.

| Field | Câu hỏi hỗ trợ trả lời | Cạm bẫy |
| --- | --- | --- |
| event_id | Có duplicate/mất event? | ID trùng làm sai thống kê |
| principal | Ai đọc? | Nhận identity giả từ request |
| secret/version refs | Tài sản/version nào? | Tên có thể chứa PII |
| decision/policy version | Vì sao cho phép/từ chối? | Ghi permit khi policy unavailable |
| outcome | Manager phục vụ gì? | Ghi served trước khi trả payload |
| occurred/observed | Khi nào và trễ bao lâu? | Clock skew, event đến muộn |
| source | Event có provenance không? | Workload tự khai "source=trusted" |
| request/trace | Liên kết service nào? | Trace vô tình chứa token |

## 10. Event phải mô tả chính xác điểm quan sát

~~~mermaid
sequenceDiagram
    participant W as Payment workload
    participant SM as Secret manager / PEP
    participant PDP as Policy decision
    participant Key as KMS
    participant A as Audit pipeline
    W->>SM: Authenticated read request
    SM->>A: read.requested nếu chính sách yêu cầu
    SM->>PDP: principal, action, secret/version/context
    PDP-->>SM: PERMIT / DENY / INDETERMINATE
    alt PERMIT
      SM->>Key: Authorized decrypt operation
      Key-->>SM: Protected result
      SM->>W: Secret payload over protected channel
      SM->>A: read.served / delivery outcome
    else DENY
      SM-->>W: Safe denial
      SM->>A: read.denied
    else Indeterminate
      SM-->>W: Unavailable
      SM->>A: read.indeterminate
    end
~~~

### Phân loại outcome

| Outcome | Điều gì được chứng minh? | Điều gì chưa được chứng minh? |
| --- | --- | --- |
| requested | Request đến manager | Authorization hay plaintext delivery |
| authorized | Policy permit có hiệu lực | Client nhận plaintext |
| denied | Request bị từ chối | Không chứng minh không có đường bypass khác |
| unavailable | Không thể cung cấp qua đường được ghi | Không kết luận mọi bản cache cũng không truy cập |
| served | Manager đã phục vụ theo mốc transport được định nghĩa | Client đã dùng secret vào một thao tác |
| unknown | Outcome chưa được xác định đáng tin | Không được suy thành success/failure |
| cache_served | Agent đã phục vụ bản cache | Manager trung tâm có thể không có event mới |

Manager có thể ghi response lên transport nhưng không chắc client đã nhận, xử lý hoặc sử dụng. Cần **định nghĩa chính xác "served"** theo khả năng xác minh của triển khai; không ghi thành công trước một bước chưa xảy ra. Tránh boolean thành công/thất bại chung cho mọi mốc.

## 11. Thiết kế việc ghi cả lượt đọc bị từ chối và không thành công

Nếu chỉ lưu các lượt đọc thành công, những hành vi dò tìm secret và thử quyền trái phép sẽ biến mất khỏi dữ liệu điều tra.

Các trường hợp quan trọng:

1. Principal thiếu credential, credential sai audience/issuer hoặc đã hết hạn.
2. Principal xác thực thành công nhưng không có quyền đọc secret.
3. Workload thuộc tenant A cố đọc secret tích hợp của tenant B.
4. Người gọi yêu cầu phiên bản đã bị disable, revoke hoặc không tồn tại.
5. Manager/KMS không thể phục vụ do lỗi hạ tầng, timeout hoặc rate limit.
6. Chính sách không xác minh được do dữ liệu quyền thiếu hoặc bị sai.
7. Một secret đã bị xóa vẫn liên tục xuất hiện trong các request cũ.

### Không tạo oracle cho attacker

Response dành cho caller không nhất thiết phải tiết lộ “secret có tồn tại nhưng không có quyền” hay “đang tồn tại phiên bản v7”. Có thể thống nhất mã lỗi theo threat model trong khi **audit nội bộ có scope hạn chế** ghi phân loại chi tiết hơn.

Không ghi credential/token giả mạo vào event chỉ để chứng minh lỗi xác thực. Thay bằng mã lỗi, loại credential, source đã kiểm chứng và request reference.

### Bảo vệ pipeline trước denial flood

Một attacker có thể tạo hàng trăm nghìn lượt đọc bị từ chối để làm đầy queue, đẩy mất những lượt đọc có đặc quyền. Hệ thống cần rate limit, payload budget, bounded buffering, cảnh báo backlog và phân loại mức quan trọng; nếu chọn aggregation cho telemetry volume lớn, phải mô tả rõ **thông tin nào có thể mất**. Các event audit bắt buộc theo chính sách không được sampling tùy tiện để tăng tỷ lệ “healthy”.

## 12. Không đưa plaintext vào log, kể cả bản mã hóa hoặc fingerprint thiếu kiểm soát

Một số nguồn rò rỉ thường bị quên:

- Full request/response body trong debug HTTP client.
- Exception với biến chứa secret hoặc URL có query token.
- Crash dump, core dump, memory profile và heap snapshot.
- Structured trace attributes được tạo bằng spread object.
- Error reporter của bên thứ ba thu thập environment variables.
- Secret bị encode base64/hex rồi ghi ra console: **encoding không phải mã hóa bảo mật**.
- Hash secret thuần dùng làm dấu phân biệt phiên bản, có thể trở thành oracle cho secret yếu.
- Log headers/cookies trong proxy, request replay tool hoặc test failure screenshots.
- CI job in môi trường bằng lệnh debug hoặc ghi nguyên cấu hình.

### Tránh tạo dữ liệu nguy hiểm ngay tại nguồn

Thay vì:

~~~typescript
// PHẢN VÍ DỤ — raw result có thể chứa plaintext.
logger.info("secret response", secretManagerResponse);
~~~

hãy chỉ tạo metadata có trường được phép:

~~~typescript
type ReadAudit = {
  eventId: string;
  action: "secret.version.read";
  principalRef: string;
  secretRef: string;
  versionRef?: string;
  policyResult: "permit" | "deny" | "unavailable";
  outcome: "served" | "not_served" | "unknown";
  requestRef: string;
  occurredAt: string;
};

function emitSafeReadAudit(event: ReadAudit): void {
  // auditSink phải xác thực schema và chỉ nhận allowlisted fields.
  auditSink.write(event);
}
~~~

Đây là pseudocode giới hạn **hình dạng event**, chưa xử lý durability, authorization của audit sink hay cách phân biệt delivery outcome. Trong production, hệ thống cần kiểm thử runtime schema và đảm bảo log framework ở adapter khác không ghi raw values.

### Cẩn trọng với secret reference

Một số hệ thống đặt email, tên khách hàng hoặc số hợp đồng trong secret path/tag. Việc log path nguyên vẹn có thể vi phạm data minimization. Có thể sử dụng **opaque secret ID** và lưu ánh xạ ở kho có quyền truy cập riêng, nhưng cần giữ khả năng điều tra theo policy và tính đúng của rotation/version.

## 13. Những đường đọc không đi qua API manager trong mỗi lần sử dụng

Case study chỉ có một GetSecret API sẽ bỏ qua rất nhiều surface thực tế.

| Kiểu phân phối | Điểm tạo audit khả thi | Điểm mù |
| --- | --- | --- |
| Gọi trực tiếp manager | Manager data-plane read event | Các lần dùng credential sau khi đã trả |
| Sidecar/agent có cache | Manager lúc refresh, agent khi cache-served nếu có | App đọc file/socket local nhiều lần |
| Secret mounted file | Controller/CSI/agent khi mount hoặc refresh | Đọc file local không hiện ở manager |
| Environment injection | Scheduler/secret injector lúc cấp giá trị | Process con, dump và các lần truy cập env |
| App memory cache | Manager lúc fetch, app instrumentation lúc cache hit | Không thể chắc mọi lần code đọc memory được audit |
| Init container | Init identity tại thời điểm startup | Main container dùng lại trong nhiều giờ |
| CI/CD secret injection | CI control plane và job scheduler | Script copy vào artifact/log hoặc image layers |
| Recovery/backup | Backup read/restore audit và key usage | Restore xong plaintext nằm ở nơi khác |
| KMS sign/decrypt | Operation audit của KMS | Không nhất thiết biết business action cuối |

**Hệ quả:** phải công bố rõ **audit coverage** ở ranh giới nào. Nếu yêu cầu “mọi lần truy cập vào plaintext đều có audit”, kiến trúc phải thay đổi cách cấp bí mật; đối với môi trường cho phép process giữ plaintext trong memory, yêu cầu đó thường không thể chứng minh tuyệt đối bằng log của secret manager.

### Phân biệt refresh với read local

Một worker có thể refresh secret mỗi 10 phút nhưng đọc biến memory hàng nghìn lần. Nếu threat model yêu cầu biết từng lần gọi provider, cần **business/egress operation audit** liên kết principal và secret version reference, không ghi lại giá trị. Ngay cả như vậy, một process bị compromise có thể bypass instrumentation của chính nó; cần thêm nguồn độc lập khi mức rủi ro yêu cầu.

## 14. Sidecar và file mount: ai thật sự là principal?

Giả sử payment worker đọc secret qua một sidecar. Manager nhìn thấy identity của sidecar; nếu cùng một sidecar phục vụ nhiều ứng dụng, audit có thể thiếu danh tính consumer.

~~~mermaid
flowchart LR
    subgraph Pod["Workload boundary"]
      AppA["Payment worker A"] --> Local["Sidecar / local socket"]
      AppB["Process B"] --> Local
      Local --> Cache[("Local cached secret")]
    end
    Local --> Manager["Secret manager"]
    Manager --> Audit["Central audit events"]
    Local --> AgentAudit["Agent access events if supported"]
~~~

### Câu hỏi review

- Sidecar xác thực consumer bằng cách nào? Socket filesystem permissions, process identity, mTLS hay workload boundaries?
- Có cho app B đọc secret của app A qua shared volume/socket không?
- Manager audit principal nào: sidecar hay ứng dụng cuối?
- Agent có báo lúc secret refresh và lúc client được phục vụ từ cache không?
- Khi app bị revoke, có hủy được quyền đọc file/socket và xóa bản cache phù hợp không?
- Volume có được giới hạn theo container, pod, tenant và service account?
- Node/host administrators hoặc debug containers có đường đọc không?
- Logs và crash dumps của sidecar có thể chứa plaintext không?

Không coi “mỗi pod có một sidecar” là bằng chứng không thể đọc chéo. Cần kiểm tra cấu hình thực và negative tests với principal/process trái quyền.

### Lựa chọn kiến trúc

- Tách secret theo workload thay vì chia chung qua mount đa ứng dụng.
- Hạn chế quyền file/socket và khối lượng được agent cấp.
- Chọn secret TTL, refresh policy và điều kiện revoke dựa trên rủi ro.
- Ghi rõ **secret-manager read coverage** khác **agent-served coverage**.
- Kiểm tra việc restart/container teardown không để lại secret ở log hoặc persistent volume không được quản lý.

## 15. Environment variables và CI/CD: secret được đọc khi nào?

Một deployment controller có thể nạp secret vào biến môi trường khi process khởi động; từ đó process đọc trực tiếp mà không gọi lại manager. Việc “bật audit tại secret manager” chỉ thấy lần phân phối ban đầu, không thấy các truy cập trong process.

### Rủi ro

1. Secret có thể xuất hiện trong process inspection, diagnostic dumps hoặc shell debug.
2. Các process con có thể thừa hưởng biến môi trường không cần thiết.
3. Rotating secret tại manager không tự cập nhật process đang dùng giá trị cũ.
4. CI runner dùng chung có thể để lại workspace/artifact/cache chứa secret.
5. Một token dành cho deploy có thể bị dùng nhầm như runtime application credential.
6. Build image chứa secret trong layer, lịch sử hoặc output sẽ khó khắc phục bằng việc chỉ xóa file gốc.

### Quy tắc cho pipeline

| Tác vụ | Cách tiếp cận | Bằng chứng audit |
| --- | --- | --- |
| Build không cần secret | Không cấp secret | Audit policy không cho build role đọc runtime secret |
| Deploy | Workload/deploy identity và quyền tối thiểu có TTL | Principal, job/run ID, action và scope |
| Runtime initialization | Secret injection tại thời điểm được phép | Secret/version reference và workload identity |
| Rotation | Cập nhật hoặc restart có kiểm soát khi cần | Version đã nhận, credential cũ đã bị thu hồi |
| Emergency credential repair | JIT approval, có audit riêng | Human actor + request/incident reference |

Không thiết kế một “all-purpose CI token” đọc được toàn bộ secrets để tiện tái sử dụng trong mọi workflow. Nhân viên hoặc pipeline có quyền deploy không mặc nhiên phải đọc plaintext của ứng dụng.

## 16. Đo coverage của audit theo đơn vị đúng

Không nên báo cáo “100% secret reads đều được audit” nếu mẫu số chỉ gồm những lần API manager trả kết quả và bỏ qua cache, sidecar hoặc backup.

### Các chỉ số tách biệt

| Chỉ số | Mẫu số phù hợp | Bằng chứng |
| --- | --- | --- |
| Manager-read instrumentation | Lượt read được manager thực thi theo policy | Audit event đối chiếu với manager request/decision |
| Access-path coverage | Các đường vào có thể phục vụ secret trong inventory | Contract test và runtime/agent mapping |
| Privileged-read evidence | Loại read đặc quyền cần audit | Event có principal, approval, outcome |
| Denied-read coverage | Các denial scenarios được mô hình hóa | Negative tests, nhận event qua pipeline |
| Agent cache-read coverage | Các agent/cached paths có yêu cầu ghi | Agent instrumentation và test cache hit |
| KMS-operation audit | Các key operations được bảo vệ | KMS logs và action scope |
| Detection scenario coverage | Các threat scenarios cần phát hiện | Synthetic event → alert → responder |
| Secret rotation coverage | Các secrets có lifecycle requirements | Version inventory và revoke tests |

### Công thức minh họa

Với tập R các control requirements đã kiểm kê:

\[
\operatorname{VerifiedCoverage} =
\frac{\text{Số yêu cầu có evidence còn hiệu lực và đạt}}
{\text{Tổng yêu cầu in-scope đã xác nhận}}\times100\%.
\]

Ví dụ: 24 đường truy cập cần có kiểm soát audit, 18 đường có test đạt và bằng chứng mới nhất. Coverage của **tập 24 đường đã kiểm kê** là 18/24 = 75%. Không suy từ đó rằng 75% hoạt động bí mật hoặc 75% cuộc tấn công đã được quan sát.

Nếu discovery còn incomplete, phải nêu giới hạn mẫu số và số surface unknown. Một cache không phát event không được tự loại khỏi mẫu số cho đẹp KPI.

## 17. Audit plane độc lập và tính toàn vẹn của bằng chứng

Kẻ chiếm quyền một workload có thể cố xóa local logs hoặc tạo event giả. Vì vậy chỉ ghi vào file log cạnh ứng dụng không đủ cho các read quan trọng.

### Kiến trúc đề xuất

~~~mermaid
flowchart TD
    Client["Read request"] --> Manager["Secret manager"]
    Manager --> Source["Audit source with trusted identity"]
    Source --> Queue["Authenticated durable buffer"]
    Queue --> Validate["Schema/provenance validation"]
    Validate --> Store[("Append-restricted / protected retention")]
    Store --> Detect["Rule engine / SIEM"]
    Detect --> IR["Security responder"]
    Control["IAM/secret policy changes"] --> Queue
    KMS["KMS key operations"] --> Queue
    Store --> Integrity["Integrity and gap checks"]
~~~

### Thuộc tính cần review

1. **Authenticity:** nguồn nào tạo event, danh tính/transport có được xác minh?
2. **Completeness:** event có thể mất ở đâu khi process crash, queue đầy hoặc mạng đứt?
3. **Integrity:** ai có thể sửa, xóa, tạo giả hoặc đổi thứ tự lịch sử?
4. **Availability:** có đường điều tra khi vùng chính lỗi không?
5. **Confidentiality:** ai có thể thấy danh sách secret, tenants và thao tác người dùng?
6. **Temporal context:** timestamp nguồn, collector, lag và sequence có đáng tin?
7. **Retention:** giữ đến khi nào và chính sách xóa/hold ra sao?

### Không phóng đại chữ ký hoặc hash chain

Append-only, object lock, chữ ký và hash chain có thể giúp phát hiện **sửa sau khi ghi**, nhưng không chứng minh workload bị compromise đã phát đầy đủ sự kiện hoặc không tạo sự kiện giả ngay từ nguồn. Nên đối chiếu thêm IAM, manager, network egress và provider events có nguồn độc lập khi cần.

## 18. Độ bền audit và sự cố pipeline

Phải định nghĩa hành vi khi collector hoặc storage audit lỗi. Một secret read có thể hoàn tất trước khi event tới SIEM; nếu audit là điều kiện bắt buộc của một tác vụ rủi ro cao, hệ thống cần cơ chế **đáp ứng hợp đồng ghi nhận** thay vì chỉ fire-and-forget.

### Các mức yêu cầu

| Mức | Ví dụ | Hành vi khi audit sink lỗi |
| --- | --- | --- |
| Telemetry bổ trợ | Debug latency của manager | Bounded buffer, cảnh báo loss; không cần block mọi thao tác |
| Security access log thông thường | Denied attempts số lượng lớn | Durable/event budget tùy policy, alert khi mất |
| Mandatory secret-read audit | Đọc credential nhạy cảm ở production | Đảm bảo record bền theo contract trước hoặc cùng quá trình cấp |
| Break-glass/bulk export | Human đọc secret đặc quyền | Approval và chứng cứ được lưu theo policy, không cấp quyền không audit |
| KMS/HSM key operation audit | Phép ký/giải mã có rủi ro cao | Đánh giá audit guarantee của hệ thống và policy fail-secure |

Không nhất thiết dừng toàn bộ API public khi không ghi được log debug. Tuy nhiên một thao tác đặc quyền đã có policy bắt buộc audit thì không được **âm thầm tiếp tục và báo mọi kiểm soát đều hoạt động**.

### Hai giai đoạn có thể cần

1. **Pre-access durable intent:** đã ghi một request/approval reference trước khi giải mã/phục vụ.
2. **Outcome event:** ghi served/denied/unknown sau sự kiện theo mốc kỹ thuật.

Nếu xảy ra crash giữa hai giai đoạn, runbook phải có cách **đối soát intent chưa có outcome**, không tự kết luận chưa xảy ra read. Giao dịch nguyên tử xuyên secret manager, transport, KMS và audit store có thể không tồn tại; phải nói rõ guarantee thực tế, giới hạn và cơ chế bù.

### Metrics của chính audit

- Số event bị drop, queue backlog, oldest event age và ingest latency.
- Số intent chưa đối soát, event duplicate và invalid schema.
- Số workload không gửi log, thay đổi config collector/retention.
- Thời gian từ security canary tạo event tới khi alert tới đúng người.
- Nỗ lực sửa/xóa log hoặc thay policy audit.

## 19. Timestamp, thứ tự và correlation giữa nhiều hệ thống

Một lần đọc có thể tạo sự kiện ở secret manager, KMS, sidecar và provider. Chúng có clock khác nhau hoặc đến SIEM theo thứ tự không giống thời điểm xảy ra.

### Metadata giúp dựng timeline

| Loại | Mục đích |
| --- | --- |
| occurred_at UTC | Thời gian sự kiện được ghi tại nguồn |
| observed_at UTC | Thời gian collector nhận |
| event ID | Dedupe và đối chiếu |
| request/correlation ref | Nối API, manager, KMS, worker và egress |
| version/generation | Biết secret nào được resolve |
| policy decision/version | Tái dựng điều kiện quyền |
| deployment revision | Xác định mã đã chạy |
| source/sequence/offset | Gợi ý thứ tự có thẩm quyền khi có |

Không dựa chỉ vào timestamp để chứng minh một thao tác xảy ra trước thao tác khác khi có clock skew. Nếu cần phân biệt access trước và sau revocation, có thể phải đối chiếu **logically ordered manager operations, policy versions và thời điểm commit đáng tin**, đồng thời công khai mức không chắc chắn.

### Correlation không phải credential

Trace ID, event ID và request ID phải là định danh hỗ trợ điều tra, không có quyền truy cập bí mật. Không nhúng bearer token vào correlation ID hoặc dùng signed download URL làm trace reference.

## 20. Phát hiện bất thường: đếm có mục đích và tránh kết luận sai

### Detection use cases

| Kịch bản | Dấu hiệu | Phản ứng dự kiến |
| --- | --- | --- |
| Workload đọc secret mới ngoài scope | Secret reference/owner chưa từng được phép | Xác minh deploy/change approval, hạn chế quyền nếu cần |
| Spike số lượt đọc | Số lượt served/denied tăng đột ngột | Kiểm tra retry storm, compromise hoặc secret-refresh loop |
| Human read ở production | Principal con người truy xuất plaintext hiếm gặp | Đối chiếu break-glass approval và incident ID |
| Read sau revoke | Principal hoặc version đã revoked vẫn được phục vụ | Kiểm tra cache/agent, thu hồi và xử lý nghiêm trọng |
| Read từ region lạ | Source/workload xuất hiện ngoài topology | Xác minh identity theft, traffic routing |
| Đọc nhiều secret gần nhau | Một identity dò danh sách nhiều tài sản | Investigate enumeration/exfiltration |
| Policy/audit disabled | Control plane change bất thường | Dừng hoạt động rủi ro, điều tra |
| Secret usage tăng nhưng manager reads không tăng | Provider cho thấy sử dụng credential mạnh | Kiểm tra cache và khả năng secret bị lộ trước đó |
| Collector canary không đến | Bằng chứng có thể bị mất | Điều tra pipeline trước khi tin dashboard xanh |

### Baseline phải hiểu ứng dụng

Một payment worker refresh 500 instance sau triển khai có thể tạo spike hợp lệ; một singleton webhook verifier đọc secret vào lúc không có deploy có thể đáng chú ý hơn. Mức độ nghiêm trọng phụ thuộc **asset criticality, identity, thay đổi cấu hình, hiệu lực version và tác động**, không chỉ số lần gọi.

**Không có sự kiện đọc mới không chứng minh secret không bị sử dụng hoặc không bị lộ.** Một bản plaintext trong memory hoặc bản sao bị lấy từ trước vẫn có thể được dùng.

## 21. Access logging và quyền đọc log cũng cần audit

Audit plane chứa bản đồ tài sản bí mật. Người có quyền truy vấn toàn bộ log có thể thấy nhà cung cấp, tenant, service, rotation windows, tần suất sử dụng và đường đi nội bộ.

| Vai trò | Quyền hợp lý | Quyền không tự động có |
| --- | --- | --- |
| Workload | Emit event theo scope | Xóa/sửa history |
| Audit collector | Ingest/validate/forward | Đọc mọi historical secret metadata |
| SRE | Operational metrics và log được giới hạn | Dump toàn bộ audit liên quan tenant khác |
| Security analyst | Tìm kiếm events cần điều tra | Sửa/xóa dữ liệu audit gốc |
| Audit custodian | Retention/hold theo quy trình | Tự bỏ qua approval |
| Incident responder | JIT read theo case cụ thể | Quyền admin vĩnh viễn |
| Platform admin | Vận hành hạ tầng | Mặc định xem mọi event nhạy cảm |

Những query/export audit khối lượng lớn, đổi retention, disable collector hoặc quyền truy xuất cần có audit từ kênh tương đối độc lập. Các trường secret/tenant reference nên được lọc theo vai trò và mục đích.

## 22. Case study theo thời gian: rotation credential thanh toán

Giả sử Payments team quyết định chuyển credential từ version v7 sang v8. Quá trình thay đổi bao gồm tạo secret mới, cấu hình quyền, cập nhật worker, thử kết nối provider, chuyển alias và revoke v7.

### Timeline minh họa

~~~text
09:00  Owner phê duyệt rotation, tạo change reference.
09:05  Secret manager tạo v8 ở trạng thái chưa phục vụ.
09:08  Policy cho payment-worker được đọc v8 trong cửa sổ chuyển đổi.
09:10  Canary worker được rollout, đọc v8 lần đầu.
09:11  Provider request test bằng credential v8 thành công.
09:15  Thêm worker mới; audit cho thấy số read v8 tăng phù hợp rollout.
09:25  Alias current chuyển sang v8 theo policy.
09:30  v7 bị thu hồi ở provider/manager khi điều kiện an toàn đạt.
09:31  Alert nếu agent vẫn cấp v7 hoặc provider vẫn nhận credential cũ.
10:00  Owner đối chiếu event read, denied và revoke, đóng change.
~~~

Những mốc thời gian đều là giả định; không phải mỗi provider đều hỗ trợ overlap hoặc revoke ngay. Cần lập kế hoạch theo khả năng thực tế và nguy cơ gián đoạn.

### Câu hỏi audit phải trả lời

- Ai tạo/duyệt v8, version nào, bằng identity gì?
- Workload instance nào nhận v8, lúc nào, tại môi trường/region nào?
- Có workload không thuộc nhóm Payment cũng thử đọc v8 không?
- Có lượt đọc hoặc sử dụng v7 **sau khi** thời hạn thu hồi có hiệu lực không?
- Các agent đang giữ cache version cũ có được cập nhật đúng không?
- Đường DR, worker đang chờ và pipeline có còn secret cũ không?
- Credential mới có bị ghi vào log trong quá trình rollout không?

**Đừng suy từ không có read v7 rằng provider không còn nhận v7.** Cần đối chiếu provider usage logs, giới hạn của hệ thống đó và trạng thái revoke có thẩm quyền.

## 23. Break-glass: con người đọc secret trong tình huống khẩn cấp

Một nhân viên on-call có thể cần truy cập một credential hiếm khi được phép cho human, chẳng hạn trong sự cố nhà cung cấp thanh toán. Nhưng việc “khẩn cấp” không phải lý do mở sẵn một quyền đọc toàn bộ secret production.

### Quy trình tối thiểu

1. Có incident/change reference và lý do ràng buộc với một nhiệm vụ.
2. Xác thực tăng cường theo độ nhạy, xác định người yêu cầu và approver khác khi chính sách yêu cầu.
3. Cấp **Just-in-Time** permission cho secret/action/version đúng, có TTL ngắn.
4. Audit yêu cầu, phê duyệt, quyền được cấp, read attempt, outcome và khi quyền được thu hồi.
5. Tránh hiển thị plaintext nếu có thể giải quyết bằng **managed operation** không lộ giá trị, ví dụ yêu cầu provider rotate trực tiếp.
6. Hạn chế khả năng copy/paste, lưu clipboard, terminal scrollback và recording không kiểm soát theo môi trường cho phép.
7. Sau thao tác, thu hồi quyền, kiểm tra việc sử dụng secret và quyết định rotation nếu đã có nguy cơ lộ.
8. Hậu kiểm bằng một principal có thẩm quyền, không để operator tự xác nhận mọi điều kiện.

### Bảng decision

| Nhu cầu | Phương án ưu tiên | Vì sao |
| --- | --- | --- |
| Kiểm tra credential còn hoạt động | API/provider verification qua adapter | Không cần lộ plaintext cho người |
| Đổi credential | Rotation workflow được phê duyệt | Tránh human trực tiếp xem giá trị |
| Khôi phục ứng dụng | Restore KMS/secret references theo DR | Không copy secret ra máy cá nhân |
| Bắt buộc thao tác thủ công | JIT, approval, audit và rotate sau dùng khi cần | Giới hạn quyền và phạm vi chứng cứ |

**Audit break-glass không được ghi lại chính plaintext.** Quy trình có thể ghi session reference hoặc command metadata đã được redaction, nhưng chỉ khi bảo đảm không thu secret vào video/transcript/log.

## 24. Tenant-specific secrets và nguy cơ đọc chéo tenant

Northstar Billing tích hợp với hệ thống kế toán riêng cho từng tenant. Các job nhận tenantRef để lấy credential đối tác. Nếu job tin tenantRef từ message chưa xác minh, một service bị compromise có thể truy xuất credential của tenant khác.

### Truy vấn sai và hướng đúng

~~~text
PHẢN VÍ DỤ:
  message.tenantId -> construct secret path
  worker service identity has read access to tenant-integration/*
  -> direct read -> provider call

HƯỚNG ĐÚNG:
  authenticated producer -> job ID
  -> authoritative job record and authorized tenant scope
  -> resource ownership + purpose validation
  -> scoped workload credential or broker with bounded delegation
  -> manager evaluates principal/action/secret/version/tenant
  -> audit actual source principal and business correlation
~~~

### Phòng vệ chiều sâu

- Không dùng một service account quyền rộng cho mọi tenant nếu có thể tách scope theo workload hoặc tenant class.
- Resource path là định danh, không phải bằng chứng actor được phép.
- Validate producer identity và event provenance; job có thể đến muộn hoặc bị phát lại.
- Dùng idempotency và version/TTL cho job, không dùng credential đã revoked khi thực thi.
- Storage/secret manager policy và application policy cùng giới hạn phạm vi.
- Audit ghi cả tenant scope theo nguồn đáng tin, không lấy từ payload không xác minh.

### Negative test

Worker có quyền cho tenant A nhận một job giả yêu cầu integration secret của B. Mong đợi: manager hoặc PEP trả deny, không cung cấp secret, sự kiện denied có principal/action/resource reference và không lộ secret name nhạy cảm cho client.

## 25. KMS và crypto operations: audit theo năng lực, không theo giả định

KMS thường khác secret manager. Service có thể sử dụng key reference để yêu cầu **Encrypt, Decrypt, Sign, Verify, GenerateDataKey** mà không tải khóa gốc. Vì vậy audit cần dùng action rõ ràng.

| KMS operation | Ý nghĩa | Câu hỏi audit |
| --- | --- | --- |
| Decrypt | Giải mã một ciphertext theo policy/key context | Ai gọi, key nào, purpose/resource nào, outcome? |
| Sign | Tạo chữ ký bằng key không xuất ra | Principal có quyền ký loại thông điệp đó không? |
| Generate data key | Tạo/vỏ bọc DEK cho envelope encryption | Kết quả có plaintext DEK ra client không, lifespan? |
| Disable/Rotate/Delete key | Thay đổi khả năng sử dụng hoặc vòng đời | Approval, scope, tác động tới dữ liệu cũ |
| Read key metadata | Đọc cấu hình/reference | Không đồng nghĩa lộ key material |

Không nên ghi plaintext, ciphertext nhạy cảm, raw signing input hoặc toàn bộ encryption context nếu chúng có PII. Dùng opaque resource refs và loại action theo hợp đồng.

### Độ lệch giữa event

Một manager có thể gọi KMS decrypt nhiều lần để phục vụ một read vì retry, cache miss hoặc key wrapping; ngược lại một KMS operation có thể phục vụ tác vụ khác không phải secret read. **Không đồng nhất số KMS Decrypt với số secret reads** nếu chưa có correlation và semantics kiểm chứng.

### Khi KMS không khả dụng

Nếu không giải mã được, không chuyển sang file lưu plaintext key dự phòng hoặc bỏ qua kiểm tra quyền. Chỉ dùng KMS/HSM DR có trust model và audit được duyệt; nếu không có, trả unavailable theo chính sách.

## 26. Retry, timeout và idempotency của đường secret read

Đọc secret thường có thể thử lại khi gặp lỗi mạng, nhưng có ba rủi ro:

1. Caller timeout **sau khi manager đã phục vụ** nên retry làm nhiều served events cho cùng một business intent.
2. Retry storm làm manager/KMS quá tải và audit queue bị flood.
3. Fallback khi manager lỗi có thể phục vụ secret **đã bị thu hồi** từ cache.

### Thiết kế

- Giới hạn request deadline, per-attempt timeout, retry budget và backoff/jitter.
- Không retry DENY, invalid credentials hoặc policy decision không đáng tin để “thử vượt quyền”.
- Sử dụng request/correlation IDs để điều tra nhiều attempts thuộc một intent.
- Ghi từng read attempt theo hợp đồng; metric tổng hợp phân biệt original requests và attempts.
- Cache được dùng chỉ theo chính sách freshness, revocation, tenant và version đã duyệt.
- Không đưa ra kết luận “chưa đọc được secret” chỉ vì client nhận timeout.
- Mỗi client và agent phải có quota; tránh quá nhiều calls tới control plane nhạy cảm.

### Ví dụ

~~~text
business_intent=payment-process-081
attempt-1: manager served version-v7; response lost
attempt-2: manager served version-v7; response received

Manager evidence: hai lần served theo mốc đã định nghĩa
Client evidence: một lần nhận thành công
Business evidence: cần đối chiếu riêng việc dùng credential
~~~

Không xóa sự kiện attempt-1 vì “duplicate”; nó vẫn là dấu vết truy cập đáng quan tâm. Có thể group theo intent nhưng không thay đổi dữ liệu nguồn.

## 27. Audit pipeline outage: làm gì khi không thể ghi chứng cứ?

Đây là quyết định khó vì phải cân bằng **availability** và **nghĩa vụ bảo mật** theo use case, không áp một quy tắc cho mọi loại log.

### Ma trận quyết định

| Tác vụ | Audit guarantee yêu cầu | Khi sink unavailable |
| --- | --- | --- |
| Metrics/debug thông thường | Best effort có giới hạn | Bounded buffer, alert và giảm telemetry theo policy |
| Secret read production bình thường | Theo risk classification và hợp đồng đã duyệt | Durable buffer/outbox hoặc từ chối nếu nghĩa vụ bắt buộc không thể đáp ứng |
| Human break-glass secret reveal | Approval và evidence mạnh | Không cho reveal nếu không giữ được chứng cứ bắt buộc |
| KMS sign cho dữ liệu cực nhạy | Operation audit theo policy | Dừng hoặc đường DR được duyệt, không bypass IAM |
| Denied flood | Tín hiệu an ninh có khối lượng lớn | Rate/aggregation có kiểm soát, nhận biết phần bị mất |

### Chỉ số và runbook cho outage

~~~text
SLO gợi ý cần định nghĩa:
  max_audit_delivery_lag
  max_durable_buffer_age
  max_unreconciled_intent_count
  minimum_storage_remaining
  maximum_lost_mandatory_events = 0 theo contract nếu khả thi

Khi vượt ngưỡng:
  alert owner
  protect evidence and buffer
  limit secret reads thuộc nhóm cần audit bắt buộc
  investigate source/collector/network/storage
  reconcile intent/outcome sau phục hồi
~~~

Không tuyên bố zero-loss khi architecture chỉ có stdout và collector không bền. Trường hợp cần guarantee mạnh phải thiết kế rõ **điểm commit của audit**, quyền truy cập dữ liệu, giới hạn bộ đệm và hành vi lúc không thể đáp ứng.

## 28. Làm sao xác định phạm vi khi một secret bị nghi đã lộ?

Audit đọc là một trong những đầu vào để điều tra, không phải nguồn duy nhất. Giả sử credential provider bị lộ:

- Nhật ký manager cho biết các principal/versions có thể đã được phục vụ.
- IAM cho biết quyền được cấp và sự thay đổi theo thời gian.
- Agent/cache cho biết bản sao đã được phát hoặc giữ ở đâu.
- Deployment registry cho biết workload và artifact nào đang chạy.
- Provider cho biết nơi và thời điểm credential được dùng, nếu có telemetry.
- Egress logs có thể cho biết nguồn kết nối bất thường.
- CI/CD và crash-reporting cần kiểm tra khả năng giá trị bị đưa vào artifact/log.
- Backup và DR phải được đánh giá vì bản sao cũ có thể tồn tại.

### Phân nhóm mức chắc chắn

| Khẳng định | Bằng chứng thường cần | Hạn chế |
| --- | --- | --- |
| Principal được cấp quyền | IAM/policy history | Chưa chắc đã đọc |
| Principal yêu cầu read | Manager requested event | Chưa chắc có PERMIT |
| Manager phục vụ v7 | Served event có provenance | Chưa chứng minh client đã sử dụng |
| Workload dùng credential với provider | Provider/egress evidence | Có thể thiếu mối liên hệ chính xác với read |
| Attacker đã lấy plaintext | Evidence exfil/forensic | Có thể không chứng minh được tuyệt đối |
| Secret cũ đã vô hiệu hóa hoàn toàn | Provider revoke + manager/agent verification | Bản sao vẫn có thể tồn tại nhưng không còn sử dụng được theo phạm vi kiểm tra |

Đội điều tra không nên tuyên bố “không có rò rỉ” chỉ vì không thấy read event, đặc biệt nếu tồn tại đường đọc qua memory, file mount hoặc credential đã bị lộ từ trước.

## 29. Incident response: xử lý truy cập secret bất thường

~~~mermaid
flowchart TD
    A["Anomalous secret read / provider usage"] --> B["Validate signal and preserve evidence"]
    B --> C["Identify principal, secret version, tenant and source"]
    C --> D{"Evidence suggests compromise?"}
    D -->|"Có / chưa thể loại trừ"| E["Contain affected identities and usage"]
    D -->|"Chưa"| F["Investigate approved change and baseline"]
    E --> G["Rotate/revoke secret with provider coordination"]
    G --> H["Check caches, sidecars, CI/CD, backups, DR"]
    H --> I["Validate new credentials and authorized access"]
    I --> J["Verify audit/detection and no old-version usage"]
    J --> K["Post-incident review and policy improvements"]
    F --> K
~~~

### Quy trình xử lý chi tiết

1. **Triage:** xác nhận event provenance, version, workload, thời gian, kết quả và độ mới.
2. **Preserve:** bảo toàn audit manager, IAM, KMS, provider và các nguồn độc lập; hạn chế quyền sửa/xóa.
3. **Scope:** xác định mọi nơi credential có thể được cấp, giữ hoặc dùng, bao gồm tenant và môi trường.
4. **Contain:** giới hạn/revoke principal có dấu hiệu bị chiếm, chặn đường egress lạ khi phù hợp; tránh khóa nhầm toàn bộ hệ thống nếu có phương án thu hẹp.
5. **Rotate:** tạo version mới có approval, cập nhật consumer đúng scope, xác nhận provider accept và revoke phiên bản cũ theo khả năng.
6. **Invalidate:** xử lý agent cache, file mount, process environment, workers đang chờ và deployment cũ.
7. **Recover:** phục hồi dịch vụ với credentials, policies, trust anchor và audit đúng, không mở quyền rộng để “fix nhanh”.
8. **Verify:** chạy positive/negative tests, đối chiếu secret read và provider usage, kiểm tra không dùng version đã revoke.
9. **Review:** đánh giá nguyên nhân, blast radius, nghĩa vụ thông báo theo quy định áp dụng, sửa IAM/pipeline/alert.

Không dùng một mẫu rollback làm phục hồi credential đã bị lộ. Một bản deploy cũ có thể tiếp tục dùng secret đã thu hồi; phải có kế hoạch rollback code **tách biệt** khỏi rollback secret/policy.

## 30. Recovery, backup và nguy cơ secret bị hồi sinh

Trong khi khôi phục từ backup cũ, hệ thống có thể đưa lại:

- Phiên bản secret đã bị revoked.
- Principal cũ được cấp quyền rộng.
- Cấu hình tắt audit/agent lỗi thời.
- File mount/plaintext backup và artifact không còn phù hợp retention.
- CI/CD credential cũ hoặc token dài hạn đã bị thay thế.

### Recovery gate

1. Restore vào môi trường cách ly, chưa mở traffic nhạy cảm.
2. Xác minh provenance và integrity của snapshot, IAM policy, key references.
3. Reapply **revocations, disabled secret versions, permission changes và deletion decisions** đáng tin sau checkpoint.
4. Cập nhật secret versions, cấu hình agents, deployment identity và TTL/cache policy.
5. Chạy negative tests cho principal revoked, tenant mismatch và forbidden secret.
6. Kiểm tra audit mới được thu thập và không chứa giá trị secret.
7. Đối soát provider usage, quyền KMS và thông tin rotation.
8. Chỉ mở dịch vụ khi đáp ứng security/business gates đã phê duyệt.

Một backup được giải mã thành công không chứng minh hệ thống **khôi phục an toàn**. Ngược lại, không có key recovery có thể làm backup vô dụng dù dữ liệu không bị hỏng. Thiết kế cần bao gồm DR của KMS/HSM mà không làm hạ mức bảo vệ khóa.

## 31. Kiểm thử quyền đọc secret: positive và negative cases

Một test chỉ xác minh Payment worker có thể đọc credential v7 chưa chứng minh quyền của Export worker bị hạn chế. **Negative tests** phải chứng minh những identity trái quyền thật sự không đọc được secret.

| Test | Principal và điều kiện | Kỳ vọng và evidence |
| --- | --- | --- |
| Đọc hợp lệ | Payment worker production, đúng credential/version | PERMIT và served event được ghi |
| Cross-tenant | Worker của tenant A yêu cầu secret tenant B | DENY, không có value |
| Cross-environment | Staging principal yêu cầu production secret | DENY, không cấp phiên truy cập |
| Cross-service | Export worker đọc payment credential | DENY với principal/action/resource ref |
| CI build | Build runner đòi runtime secret | DENY, không xuất ra build log |
| Version revoked | Payment worker yêu cầu v6 đã disable | DENY, không fallback v6 |
| Unknown version | Request alias/version sai hoặc thiếu | DENY/invalid, không suy mặc định |
| Expired credential | Workload token đã hết hạn | Không xác thực, không phục vụ |
| Policy unavailable | Manager không thể đánh giá grant | Không cấp secret; sự kiện unavailable nếu có thể |
| Alias rotation | v7 → v8 có policy hợp lệ | Event ghi đúng resolved version |
| Human without approval | Người vận hành không có JIT grant | DENY; không cấp quyền chỉ vì là admin infra |
| Audit access misuse | App identity cố đọc/xóa history | Bị từ chối theo audit IAM |

### Bằng chứng của test

Cần chạy bằng principal/role gần với production, chính sách thật, đúng trust boundary và với **secret giả thử nghiệm**. Mỗi test ghi test run ID, build/policy version, expected result, outcome thực tế và khả năng tìm audit event. Không dùng credential thật hoặc một giá trị nhạy cảm để chứng minh lỗi.

### Đừng chỉ assert HTTP status

Một negative test đạt khi:

1. Không có plaintext được trả ở body/header/error/stream.
2. Không có bản sao được tạo ở sidecar, file mount hoặc cache không được phép.
3. Policy/manager quyết định đúng và audit event có provenance.
4. Log/trace không chứa secret và không lộ metadata ngoài phạm vi.
5. Tác vụ nền không tiếp tục sử dụng giá trị cũ trái policy sau khi bị revoke (trong giới hạn yêu cầu).

## 32. Integration test cho schema audit và việc không rò secret

Đoạn TypeScript minh họa cách kiểm tra hình dạng event với dữ liệu giả. Đây là **pseudocode test**, không phải test suite hoàn chỉnh của một nhà cung cấp secret manager.

~~~typescript
describe("Secret read audit contract", () => {
  it("records identity, version and outcome without plaintext", async () => {
    const testSecretValue = "TEST_SECRET_DO_NOT_USE_IN_PRODUCTION";
    const app = testSecretManagerFixture({
      secretRef: "secret-test-01",
      versionRef: "v-test-2",
      value: testSecretValue
    });

    const result = await app.read({
      principal: verifiedWorkload("payment-worker"),
      action: "secret.version.read",
      secretRef: "secret-test-01",
      requestedVersion: "v-test-2"
    });

    expect(result.kind).toBe("served");

    const event = await auditTestSink.findByRequest(result.requestRef);
    expect(event.principal.ref).toBe("payment-worker");
    expect(event.resource.version_ref).toBe("v-test-2");
    expect(event.outcome).toBe("served");
    expect(JSON.stringify(event)).not.toContain(testSecretValue);
  });

  it("does not serve plaintext on unavailable policy", async () => {
    const app = testSecretManagerWithUnavailablePolicy();
    const result = await app.read(testReadRequest());

    expect(result.kind).not.toBe("served");
    expect(app.secretMaterialDeliverySpy).not.toHaveBeenCalled();
    expect(await auditTestSink.hasNoPlaintextLeak()).toBe(true);
  });
});
~~~

Các fixture chỉ là **tên hàm giả định**. Trong integration test thực, phải chạy qua đường transport và collector thật của môi trường thử nghiệm; cần kiểm tra các nguồn log khác (proxy, trace, exception reporter, CI), không chỉ một auditTestSink.

### Test biến đổi schema

- Thêm field chứa secretValue vào object domain phải **không** làm event tự có trường mới.
- Đổi event_type hoặc outcome thành giá trị không thuộc schema phải bị từ chối/cách ly.
- Khi policy DENY, event không được ghi outcome served.
- Khi transport mất response sau khi manager xử lý, outcome phải tuân semantics đã định nghĩa.
- Secret version không tồn tại thì event không được tự điền version mới nhất.
- Một caller gửi actorId giả phải không thể thay principal được audit.

## 33. Fault injection cho cả secret manager, KMS và audit pipeline

| Lỗi có chủ đích | Kiểm tra cần chứng minh |
| --- | --- |
| Manager API timeout trước authorization | Không cấp secret; đúng mã lỗi tạm thời |
| Manager timeout sau khi phục vụ response | Evidence không nói chắc client dùng giá trị; có correlation |
| Policy engine trả DENY | Không được retry bằng principal quyền cao |
| Policy engine trả malformed response | Không coi response là PERMIT |
| KMS key bị disable | Không giải mã qua đường plaintext dự phòng |
| Workload identity hết hạn | Không phục vụ bằng token cũ |
| Agent cache chứa version revoked | Không tiếp tục cấp theo policy revocation |
| Audit collector offline | Hành vi theo mandatory audit contract; backlog/alert |
| Collector queue đầy | Không mất sự kiện bắt buộc âm thầm |
| Event gửi trùng hoặc đến sai thứ tự | Deduplication/sequence không làm mất chứng cứ |
| Manager đọc nhầm tenant | Cross-tenant negative test phát hiện |
| Restore snapshot cũ | Revocation/disabled versions được áp dụng lại |
| Concurrent rotation + read | Resolved version, policy và outcome nhất quán |

### Nguyên tắc an toàn khi chạy test

Sử dụng dữ liệu giả, môi trường test hoặc canary được phê duyệt, blast radius nhỏ, monitoring và stop conditions rõ. Không cố đánh cắp hoặc dùng credential production ngoài mục đích đã được ủy quyền. Fault injection cần kiểm tra **cả quyền và audit**, không chỉ tỷ lệ lỗi API.

## 34. Quality gates và metrics cho việc audit secret read

### Các metric có ý nghĩa

| Metric | Vì sao hữu ích | Hạn chế |
| --- | --- | --- |
| Manager read count by action/outcome | Nhận diện tăng truy cập hoặc denial | Không bằng số lần dùng secret |
| Unique principal–secret pairs | Phát hiện principal mới chạm secret lạ | Cần baseline theo deploy/rotation |
| Denied reads by reason class | Phát hiện probing/sai policy | Không làm lộ tenant/secret ở dashboard công khai |
| Read after revoke | Phát hiện policy/caching không nhất quán | Cần thời điểm revoke đáng tin |
| Human privileged read count | Kiểm soát break-glass | Cần approval correlation |
| Audit ingest latency and loss | Theo dõi pipeline evidence | Collector healthy không chứng minh nguồn emit đủ |
| Secret access-path coverage | Biết manager/agent/cache/mount nào có bằng chứng | Inventory phải đầy đủ |
| Stale versions in runtime | Kiểm soát rotation hoàn tất | Không chỉ dựa vào manager reads |
| Egress provider usage anomalies | Xác định credential bị dùng trái lệ | Provider không luôn có data đầy đủ |
| Secret-read policy unavailable | Đánh giá phụ thuộc policy | Không gộp DENY hợp lệ với lỗi hạ tầng |

### Quality gates gợi ý

1. Workload mới không có quyền đọc secret nếu chưa có mapping principal/resource/action được phê duyệt.
2. CI/build identity không có runtime-secret wildcard.
3. Cross-tenant và cross-service negative tests phải PASS.
4. Event schema không có secret value, bearer token hoặc dữ liệu nhạy cảm dư thừa.
5. Đường read có yêu cầu mandatory audit phải có durability guarantee được kiểm chứng.
6. Tất cả đường manager, sidecar, cache, mount, backup trong phạm vi phải có audit policy và gap ledger.
7. Key rotation hoặc revoke có test đường cũ không tiếp tục phục vụ.
8. Phát hiện truy cập đặc quyền có alert channel và runbook được kiểm thử.

Một dashboard hiển thị 100% secret managers gửi log không có nghĩa 100% **mọi đường đọc plaintext** đã được quan sát. Phải công bố mẫu số, phạm vi, các exceptions và điểm unknown.

## 35. Anti-patterns thường gặp khi thiết kế audit việc đọc secret

| Anti-pattern | Rủi ro | Hướng sửa |
| --- | --- | --- |
| Log nguyên payload secret để điều tra | Nhân bản credential sang log | Metadata allowlist, không log value |
| Hash secret rồi log để so sánh | Oracle/correlation hoặc lộ secret yếu | Version ID đã xác thực |
| Shared service account cho mọi workload | Không truy vết được principal đúng | Tách workload identity |
| Tên secret chứa PII trong dashboard | Lộ metadata khách hàng | Opaque ref, RBAC/masking |
| Chỉ log access success | Mất tín hiệu probing và denied attempts | Audit denied và indeterminate |
| Coi manager-read bằng secret-use | Kết luận sai về phạm vi sử dụng | Egress/provider/adapter evidence |
| Chỉ xem central logs, bỏ cache/mount | Mất các lượt cấp từ local | Inventory và agent-specific audit |
| Debug bật tự động khi có lỗi | Secret vào trace/dump | Diagnostic schema an toàn từ trước |
| Policy outage → return secret từ cache vĩnh viễn | Đọc secret đã revoke | Bounded freshness, fail secure |
| Audit event từ client-supplied actorId | Giả bằng chứng | Verified principal từ identity boundary |
| Ghi served trước khi gửi | Outcome giả | Định nghĩa và ghi đúng mốc |
| App account sửa/xóa audit | Kẻ chiếm quyền tự xóa chứng cứ | Tách quyền, protected retention |
| CI runner có secret wildcard | Bề mặt lộ bí mật lớn | Identity/scope/TTL theo job |
| Rotate không cập nhật workload cache | Secret cũ tiếp tục được dùng | Revocation và agent rollout verification |
| Restore backup cũ rồi mở traffic ngay | Secret/permission cũ sống lại | Recovery gating và replay revocations |
| Mọi denied read đều kích hoạt incident critical | Alert fatigue, resource exhaustion | Risk-aware detection và rate control |
| Dashboard không có evidence freshness | Trạng thái xanh sau khi policy đổi | Retest triggers và owner |
| Chỉ ghi event tại application code | App bị compromise có thể im lặng | Manager/IAM/KMS evidence độc lập |
| Break-glass không cần approval/audit | Cửa hậu đặc quyền | JIT, MFA, approval, expiry, hậu kiểm |

## 36. Bài tập case study: Credential thanh toán bị đọc bất thường

### Dữ kiện

Northstar Billing phát hiện provider credential v5 được sử dụng tại một IP không thuộc tập vùng vận hành. Hệ thống có:

- 4 Billing API replicas và 12 Payment workers.
- Một service account **shared-billing-prod** dùng chung cho API và worker.
- Một sidecar cung cấp secret qua local volume; manager ghi event lúc refresh mỗi 20 phút.
- Payment API credential v5 và v6 cùng tồn tại, alias current trỏ v6.
- Secret manager có audit các API GET, nhưng agent cache-read không được log.
- CI/CD có quyền đọc mọi secrets trong namespace billing.
- Logs của API chứa raw exception objects; chưa kiểm tra có lộ token hay không.
- Backup hôm trước chứa policy cho phép v5 và service account đã được mở rộng.
- Provider ghi nhận v5 được dùng sau khi alias đã chuyển sang v6.

### Câu hỏi

1. Có thể khẳng định attacker đã đọc v5 từ manager trong hôm nay không? Vì sao?
2. Liệt kê ít nhất tám đường giá trị v5 có thể đi qua.
3. Đề xuất ma trận quyền tối thiểu cho Billing API, Payment worker, CI/CD và human operator.
4. Phác thảo event schema cho manager read và agent cache-served.
5. Những log/provider evidence nào cần đối soát để xác định phạm vi sự cố?
6. Cần phản ứng thế nào với v5, v6, workload identity và backup policy?
7. Nếu collector audit bị lỗi trong lúc rotation, hệ thống có được tiếp tục human break-glass reveal không?
8. Viết sáu phép thử negative/fault và cách đánh giá coverage trước khi mở lại dịch vụ.

### Gợi ý lời giải

**Câu 1:** không thể khẳng định. v5 có thể được đọc từ trước, giữ trong memory, local volume, CI artifact hoặc bản sao rò rỉ. Provider usage sau rotation không tự cho biết secret đã được lấy từ đường nào.

**Câu 2:** các đường đáng kiểm tra gồm manager GET, sidecar refresh, agent cache, local mounted file, process memory, environment/child process, CI secret injection, build artifact/log, backup restore, provider outbound client và crash dumps. Không phải tất cả đều có cùng cách audit.

**Câu 3:** tách Payment worker principal có quyền đọc đúng payment secret/version theo lifecycle; Billing API chỉ quyền DB riêng; CI build không đọc runtime secrets; deploy identity chỉ có quyền deploy đúng scope; human operator cần JIT/approval/expiry.

**Câu 4:** event chứa source manager/agent, verified principal, secret/version refs, actor business nếu được chứng minh, environment/tenant, decision/outcome, timestamps, request correlation và policy version. Không chứa plaintext, token hoặc hash secret.

**Câu 5:** đối chiếu manager events, KMS operations, agent refresh/cache, IAM policy history, deployment inventory, provider access, network egress, CI logs/artifacts và crash reporting. Kiểm tra tính đầy đủ và mất event trước khi kết luận từ sự vắng mặt của bản ghi.

**Câu 6:** cô lập identity nghi vấn, thu hẹp quyền, rotate/revoke v5 ở manager **và provider**, xem lại v6 có bị lộ không, cập nhật cache/worker, kiểm tra backup và khả năng v5 sống lại sau restore. Không quay về credential v5 để phục hồi tốc độ.

**Câu 7:** nếu break-glass reveal có nghĩa vụ audit bắt buộc mà không thể ghi chứng cứ theo contract, không nên thực hiện đường reveal đó. Có thể sử dụng phương án khôi phục khác đã được phê duyệt, có ghi nhận và giới hạn quyền đúng.

**Câu 8:** test Billing API đọc payment credential bị deny; CI build không thể đọc runtime secret; agent không cấp cache v5 revoked; tenant A không đọc secret B; policy unavailable không trả plaintext; collector outage không làm mất mandatory audit âm thầm; thêm positive test worker đúng scope đọc v6 và đối chiếu manager/agent events.

### Bảng kết luận rủi ro

| Phát hiện giả định | Severity có thể cân nhắc | Tiêu chí đóng |
| --- | --- | --- |
| Shared principal giữa API/worker | High | Tách identity và có event attribution đúng |
| CI đọc wildcard runtime secret | High/Critical theo blast radius | Giảm effective permissions, negative test pass |
| Cache v5 vẫn được phục vụ sau revoke | High | Agent refresh/revoke test và provider từ chối v5 |
| Audit log có thể chứa secret payload | High/Critical nếu xác nhận lộ | Ngăn log mới, bảo vệ/xử lý bản cũ và rotate |
| Backup khôi phục policy quá rộng | High | Restore gate reapply revocation và IAM changes |

Mức nghiêm trọng cuối cùng phải dựa trên dữ liệu thực tế, quyền, độ nhạy và mức độ lan truyền, không phải một quy tắc áp dụng máy móc.

## 37. Mẫu review kiến trúc cho audit secret read

~~~yaml
review_id: "SEC-SECRETS-AUDIT-006"
system: "Northstar Billing (illustrative)"
objective: "Attributable and privacy-safe secret-read evidence"
in_scope:
  - "Secret manager data-plane read"
  - "Workload secret delivery via sidecar"
  - "Human break-glass reads"
  - "KMS operations tied to secret access"
  - "CI/deploy identity and recovery paths"
invariants:
  - "No secret value in audit/log/trace"
  - "No read without valid authorization"
  - "No cross-tenant secret delivery"
  - "No untraceable mandatory privileged read"
  - "No revoked version served after policy-effective point"
evidence_required:
  - "Effective IAM and manager policy by principal"
  - "Negative and fault-injection test records"
  - "Audit ingest/durability verification"
  - "Agent/cache coverage inventory"
  - "Rotation/revocation and DR exercise"
release_gates:
  - "Critical findings resolved"
  - "Mandatory audit contract demonstrated"
  - "No plaintext log leakage in test"
owner: "Platform Security and Payments"
~~~

Schema là mẫu để ghi **quyết định review**, không phải cấu hình tự động thực thi. Khi sử dụng thật, thêm risk owner, hệ thống/phiên bản/môi trường, exceptions, approval, due date, evidence links và trigger review lại.

## 38. Checklist kiểm chứng trước triển khai

### A. Phạm vi, identity và quyền

- [ ] Inventory secret, version, owner, purpose, environment và tenant scope.
- [ ] Liệt kê manager, agent/sidecar, cache, mount, env, CI, backup và KMS paths.
- [ ] Workload identity được xác thực độc lập, không dùng chung khi cần truy vết.
- [ ] Không nhận tenant/actor/role từ client payload làm nguồn cấp quyền.
- [ ] IAM/secret policy thực thi least privilege theo principal/action/resource/version.
- [ ] Unknown, invalid, revoked, expired và policy unavailable không thành PERMIT.
- [ ] Không có CI/runtime secret wildcard ngoài phạm vi được duyệt.
- [ ] Human privileged read có JIT, MFA/assurance, approval, TTL và hậu kiểm.

### B. Audit schema và data protection

- [ ] Event ghi principal, action, secret/version refs, policy outcome và delivery semantics.
- [ ] Requested, denied, unavailable, served và unknown được phân biệt.
- [ ] Manager-read, agent cache-served, KMS operation và provider use không bị gộp.
- [ ] Không log secret value, bearer token, private key, ciphertext nhạy cảm hoặc raw response.
- [ ] Secret refs và actor refs được phân loại, redaction/retention đúng mục đích.
- [ ] Logs, trace, crash dump, CI output và error reporter được kiểm tra rò rỉ.
- [ ] Có event ID, timestamps, correlation, source và schema version.
- [ ] Có định nghĩa mốc served; không diễn giải manager read thành proof of use.

### C. Integrity, availability và phát hiện

- [ ] Workload không tự sửa/xóa lịch sử audit gốc; audit IAM tách quyền.
- [ ] Collector có nguồn xác thực, queue/buffer và metrics loss/lag.
- [ ] Đã chứng minh hợp đồng mandatory audit khi storage/collector lỗi.
- [ ] Có alert cho privileged reads, cross-tenant attempts, read after revoke và unusual principal.
- [ ] Detection canary chứng minh event đến rule/on-call trong giới hạn.
- [ ] Có cách đối soát manager events, KMS, agent và provider evidence.
- [ ] Cơ chế hash/signature/immutability không bị quảng bá vượt giới hạn của nó.
- [ ] Các query/export audit có quyền giới hạn và được truy vết.

### D. Rotation, recovery và vòng đời

- [ ] Rotation lưu resolved version và trạng thái chính xác.
- [ ] Agent/cache không tiếp tục cấp version revoked theo chính sách.
- [ ] Thử revoke identity, secret và provider credential với nguồn thẩm quyền.
- [ ] DR/restore không đưa quyền hoặc secret bị thu hồi trở lại.
- [ ] KMS key recovery có phương án không lộ plaintext key trái phép.
- [ ] Retention của log/audit/backup có mục đích, owner và legal hold hợp lệ khi áp dụng.
- [ ] CI/CD, startup env và child processes không lưu bản sao bí mật quá hạn.
- [ ] Có incident runbook, test fault injection và release gates cho security invariants.

## 39. Kết luận

**Audit việc đọc secret** không phải bật thêm một dòng log mỗi lần gọi API. Nó là thiết kế **quyết định và bằng chứng** xuyên qua IAM, secret manager, KMS, agent/cache, workload, CI/CD và hệ thống phát hiện. Một audit tốt cho biết principal nào đã **yêu cầu**, **được/không được phép** và **có khả năng nhận** version nào, trong khi trung thực về những điều không thể quan sát sau khi plaintext đã rời vùng quản lý.

Chìa khóa của case study Northstar Billing là **không nhân bản secret vào log**, không dùng principal chung làm mất trách nhiệm, không biến policy outage thành quyền truy cập, không quên các đường cache/mount và không để restore hồi sinh credential đã thu hồi. Các nguồn bằng chứng độc lập như manager, KMS, IAM, agent và provider giúp giảm điểm mù nhưng không cho phép suy diễn quá mức từ sự vắng mặt của một event.

Hãy kết thúc mọi design review bằng ba câu hỏi: **Ai có thể đọc đúng secret/version nào và bằng quyền gì? Bằng chứng nào xác nhận request, decision và outcome mà không lộ giá trị? Khi identity, dependency hoặc audit pipeline bị compromise, hệ thống giữ được những bất biến nào và phục hồi an toàn ra sao?** Trả lời được bằng policy, runtime tests, provenance và runbook cụ thể mới là một thiết kế audit secret read thực sự có thể tin cậy.
