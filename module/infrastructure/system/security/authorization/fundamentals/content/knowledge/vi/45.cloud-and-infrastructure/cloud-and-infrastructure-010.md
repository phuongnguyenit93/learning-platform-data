# Cloud audit authorization: Kiểm toán quyết định và quyền truy cập trên hạ tầng cloud

Trong một ứng dụng chạy trên cloud, việc gọi API thành công không chỉ phụ thuộc vào user có đăng nhập hay không. Một yêu cầu có thể đi qua identity provider, API gateway, ứng dụng, service account, IAM của nhà cung cấp cloud, storage policy và cơ chế phân quyền theo tenant. Sau một sự cố rò rỉ hoặc thay đổi quyền, nhóm bảo mật cần trả lời được **ai đã yêu cầu hành động gì, trên tài nguyên nào, dưới danh tính/quyền nào, vì sao được cho phép hoặc từ chối, và hành động đó có thực sự diễn ra không**.

**Cloud audit authorization** là quá trình thiết kế, thu thập, bảo vệ và khai thác bằng chứng kiểm toán liên quan đến **quyết định phân quyền và việc sử dụng quyền** trong cloud. Nó bao gồm hai chiều không thể tách rời:

1. **Audit việc cấp và sử dụng quyền:** log các thao tác IAM, thay đổi policy/role, truy cập tài nguyên, quyết định từ PDP/PEP, sử dụng danh tính máy và hành vi vượt tenant/account.
2. **Authorization đối với chính hệ thống audit:** xác định ai được đọc log, gửi log, cấu hình nguồn thu thập, thay đổi thời hạn lưu, vô hiệu hóa logging hoặc xóa bằng chứng.

Bài thuộc chương **Cloud và infrastructure** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung nối kiến thức phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, khác biệt giữa **xác thực** và **cấp quyền**, RBAC, ABAC, ACL theo đối tượng/tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

> **Nguyên tắc:** Một event `login_success` chỉ chứng minh hoạt động xác thực tại một điểm, **không chứng minh người dùng được quyền đọc/sửa một tài nguyên cụ thể**. Một log `decision=Permit` cũng chưa chứng minh thao tác đã thực thi; phải liên kết quyết định với sự kiện thực thi và trạng thái cuối.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **authentication audit**, **authorization decision audit**, **control-plane audit**, **data-plane audit** và **audit của thao tác quản lý log**.
2. Xác định danh tính thật, danh tính ủy nhiệm, tenant/account, service role, action, resource, ngữ cảnh và policy revision trong một chuỗi gọi cloud.
3. Thiết kế schema log phục vụ điều tra BOLA/IDOR, vượt tenant, lạm dụng IAM, privilege escalation và thao tác qua service account/worker.
4. Giới hạn quyền đọc/ghi/sửa/xóa audit log theo **least privilege**, bảo vệ bằng chứng bằng phân vùng, integrity, retention và kiểm soát độc lập.
5. Hiểu giới hạn bao phủ của log native cloud; bổ sung sự kiện tại PEP/PDP và ứng dụng khi cloud provider không ghi được quyết định phân quyền nghiệp vụ.
6. Viết kịch bản kiểm thử, quy tắc giám sát và quy trình điều tra dựa trên log có độ tin cậy xác định.

## 1. Audit authorization là gì, khác audit đăng nhập ra sao?

Một yêu cầu cần được đánh giá theo:

```text
Authorization request:
  subject  = người dùng / workload / service principal
  action   = document:read, storage:object_get, iam:role_grant...
  resource = document, bucket/object, VM, role, secret...
  context  = tenant, account, project, region, MFA, source, time...

Decision = Permit | Deny | NotApplicable | Indeterminate
Enforcement = Blocked | Executed | Failed | PartiallyExecuted
```

| Lớp sự kiện | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đã chứng minh danh tính? | User đăng nhập và vượt MFA |
| **Authorization decision** | Quy tắc nào cho phép/từ chối hành động trên tài nguyên? | `document:delete` bị từ chối do role chỉ có quyền đọc |
| **Authorization administration** | Ai thay đổi quyền và chính sách? | Admin cấp role, sửa resource policy, đổi điều kiện ABAC |
| **Cloud control plane** | Ai thao tác quản trị cloud resource? | Tạo service account, đổi IAM binding, cấu hình logging |
| **Cloud data plane** | Ai truy cập dữ liệu/tài nguyên đang chạy? | Đọc object, truy xuất secret, gọi workload API |
| **Enforcement outcome** | Có side effect thật hay chưa? | File được xuất, role assignment đã commit, bản ghi đã xóa |
| **Audit infrastructure** | Ai kiểm soát bằng chứng và pipeline? | Đổi retention, tắt log collector, truy vấn kho audit |

Một ứng dụng SaaS có `GET /tenants/t_red/reports/r_7`: cloud gateway có thể ghi HTTP `200`, nhưng chỉ service biết người dùng `u_17` có quyền `report:read` trên chính `r_7` hay không. Ngược lại, service có thể ghi `Permit`, nhưng object storage từ chối tải vì role IAM không có quyền. Muốn điều tra đầy đủ cần **ghép nhiều lớp tín hiệu**, không suy luận từ một event duy nhất.

### 1.1. Audit không thay thế enforcement

Ghi log “user không có quyền” nhưng vẫn trả nội dung tài liệu là lỗ hổng phân quyền. Log dùng để **phát hiện và giải trình**, không tạo quyền hay loại bỏ nghĩa vụ bảo vệ dữ liệu. PEP tại server phải chặn request **trước khi** thực hiện hành động trái quyền. Trong trường hợp cần audit bắt buộc trước commit, đó là **obligation** phải được hệ thống thực thi theo một hợp đồng rõ.

### 1.2. Không phải mọi Deny đều có sẵn trong cloud audit

Tùy nhà cung cấp, dịch vụ và cấu hình, audit native có thể chỉ ghi một số API quản trị, một số data event hoặc chỉ các request đã tới đúng tầng. Request bị chặn ở CDN/gateway, lỗi xác thực trước khi được nhận diện, truy cập qua đường nội bộ hoặc quyết định nghiệp vụ trong ứng dụng có thể **không xuất hiện trong loại log đang thu thập**.

Vì thế, “không thấy log Deny” **không** có nghĩa là request không xảy ra. Cần lập **ma trận bao phủ** cho từng nguồn và xác minh bằng kiểm thử thực tế, thay vì mặc định mọi cloud service đều ghi mọi thao tác.

## 2. Bản đồ kiến trúc và ranh giới tin cậy

Một luồng SaaS trên cloud có thể đi qua nhiều lớp:

```mermaid
flowchart TD
    U[User / API client] --> IDP[Identity Provider]
    U --> GW[Ingress / API Gateway]
    GW --> APP[Application PEP]
    APP --> PDP[PDP: RBAC / ABAC / tenant policy]
    PDP --> PIP[(Role, ACL, resource attributes)]
    APP --> WORK[Workload identity / service account]
    WORK --> IAM[Cloud IAM / resource policy]
    IAM --> DATA[(Object store / DB / Secrets)]
    IDP --> LOG[(Audit collection)]
    GW --> LOG
    APP --> LOG
    PDP --> LOG
    IAM --> LOG
    DATA --> LOG
    LOG --> SINK[(Protected audit storage / SIEM)]
```

**Điểm cần kiểm soát và gắn log:**

1. **Client → gateway:** client ID, trace ID, route, kết quả xác thực; không tin `tenantId` hoặc `isAdmin` tự khai trong body.
2. **Gateway → ứng dụng:** danh tính đã xác thực được truyền qua kênh tin cậy; gateway `200` không thay thế kiểm tra resource ở ứng dụng.
3. **Ứng dụng → PDP/PIP:** chủ thể, action, resource, tenant/scope, revision policy và dữ kiện ABAC; ghi reason code nhưng tránh log dữ liệu bí mật.
4. **Ứng dụng → workload identity:** liên kết **người khởi tạo nghiệp vụ** với service principal thực sự gọi cloud API; không nhầm hai danh tính.
5. **Workload → cloud IAM/resource:** xác minh quyền ở cloud provider và resource policy, kể cả account/project/subscription khác.
6. **Nguồn log → audit sink:** xác thực nguồn, phân quyền append, độ trễ, khả năng mất event, tính toàn vẹn và khả năng truy vấn.

### 2.1. Control plane và data plane

| Cloud control plane | Cloud data plane |
| --- | --- |
| Cấp/thu hồi IAM role hoặc policy binding | Đọc object trong storage |
| Tạo/đổi service account, workload identity | Đọc giá trị secret qua API |
| Bật/tắt hoặc đổi cấu hình audit trail | Truy vấn bảng dữ liệu/đọc file |
| Tạo VM, cluster, network security policy | Gọi API nghiệp vụ trên VM/container |
| Đổi bucket policy hoặc quyền KMS key | Download object bằng URL đã ký |

Thông thường thay đổi **control plane** có thể mở quyền trên diện rộng dù chưa có truy cập dữ liệu ngay tại thời điểm đó. **Data-plane events** giúp xác định quyền đã được sử dụng hay chưa; khả năng ghi nhận thường phụ thuộc loại dịch vụ, cấu hình, mức chi phí và phạm vi log. Hai loại event cần được kết nối bằng identity, resource, thời gian và correlation ID phù hợp.

### 2.2. Định danh ban đầu và danh tính ủy nhiệm

Giả sử `u_42` tạo export job. Service `report-api` đưa job vào queue; worker dùng IAM role `report-exporter-prod` để đọc object và tạo file. Cloud audit có thể chỉ thấy **service role** truy xuất storage.

```text
End user:             user:u_42
Tenant/Scope:         tenant:t_red, project:p_9
Business action:      report:export
API request ID:       req_7f0
Job ID:               job_82
Workload identity:    role:report-exporter-prod
Cloud action:         storage:object_get
Resource:             object://reports/t_red/r_17
Cloud event ID:       cloud_evt_916
```

Nếu chỉ ghi service principal, điều tra không biết ai kích hoạt job. Nếu chỉ ghi user, điều tra không biết workload nào thực sự thao tác với cloud resource. Do đó cần **correlation chain**: user → API request → job → workload identity → cloud event.

Không truyền quyền bằng cách tin `userId` hoặc `tenantId` do bên gọi tùy ý gán trong queue message. Job cần metadata có nguồn gốc tin cậy, được xác thực hoặc tham chiếu đến bản ghi server-side và được kiểm tra quyền khi thực thi theo hợp đồng của hệ thống.

## 3. Những quyết định cloud authorization cần audit

### 3.1. IAM policy/role changes

Những thay đổi nhạy cảm gồm:

- Thêm permission wildcard, mở rộng danh sách resource hoặc xóa `Deny`.
- Cấp role quản trị cho user, group, service principal hoặc principal từ bên ngoài.
- Sửa trust policy để principal khác có thể **assume/impersonate** workload role.
- Đổi ràng buộc MFA, thời gian, IP/network, tag hoặc điều kiện ABAC.
- Tạo access key, token máy, credential dài hạn hoặc thay đổi cơ chế trust federation.
- Bổ sung quyền `audit:disable`, `log:delete` hoặc quyền chỉnh retention.
- Gỡ permission boundary, policy guardrail hoặc thay đổi inheritance.

Tùy cloud provider, các tên thao tác và khả năng chặn khác nhau. **Phải ánh xạ** từ hành động native sang taxonomy nội bộ, không giả định các provider đều có cùng action name hoặc cấu trúc resource.

### 3.2. Workload identity và phiên ủy nhiệm

Khi một workload nhận role/credential tạm, nên theo dõi:

| Tín hiệu | Mục đích |
| --- | --- |
| Identity nguồn và identity đích | Truy ra actor hoặc workload được ủy nhiệm |
| Audience, trust relationship, federation provider | Xác định nguồn ủy nhiệm có hợp lệ |
| Credential/session identifier đã giảm thiểu | Liên kết các sự kiện dùng credential mà không log secret |
| Thời hạn, mục đích và scope | Phát hiện token/role bị dùng ngoài cửa sổ dự định |
| Cloud account/project, tenant, cluster/namespace | Phát hiện leo thang giữa phạm vi |
| Session tags/attributes được chứng thực | Điều tra quyết định ABAC, tránh tin thuộc tính tự khai |

Chữ ký token xác minh nguồn token nhưng **không tự cấp quyền trên mọi resource**. API vẫn phải quyết định user/workload có quyền **action** tương ứng trên **resource** đích, ở đúng tenant và ngữ cảnh.

### 3.3. Thay đổi resource-based policy, secret và key

Quyền hiệu lực có thể phụ thuộc không chỉ IAM principal policy mà còn bucket policy, key policy, ACL đối tượng, network boundary hoặc role assignment theo phạm vi. Một thay đổi resource policy từ private sang public có thể tạo hậu quả lớn dù không có người dùng nào được gán role mới.

Với secret và encryption key, nên audit **metadata truy cập và thay đổi quyền**, không log nội dung secret/key plaintext. Cần phân biệt hành động `secret:read_metadata` với `secret:read_value` và kiểm tra người đọc audit không vô tình được truy cập dữ liệu nhạy cảm thông qua log.

### 3.4. Thao tác từ chối và lỗi đánh giá

Cần phân biệt:

```text
DENY:          policy hợp lệ xác định request không được phép
NOT_APPLICABLE: không có rule cấp quyền trong tập áp dụng
INDETERMINATE: dữ kiện/engine lỗi nên không thể xác nhận quyền
UNAUTHENTICATED: chưa xác minh danh tính người gọi
EXECUTION_FAILED: đã cho phép nhưng tác vụ downstream lỗi
```

Một `403` từ gateway, `AccessDenied` từ cloud IAM và `Deny` ở PDP nghiệp vụ có thể là ba kết quả khác nhau. Trường hợp `Indeterminate` phải **không thực thi thao tác**, nhưng báo sự cố đánh giá thay vì ghi sai rằng policy đã từ chối theo business rule. Không chuyển `timeout` hoặc `response invalid` thành `Permit` để giữ availability.

## 4. Thiết kế schema cho authorization audit event

Một event có thể gắn các trường:

| Nhóm | Trường gợi ý | Vì sao cần |
| --- | --- | --- |
| Liên kết | `event_id`, `request_id`, `trace_id`, `job_id` | Ghép hành trình xuyên service và cloud |
| Chủ thể | `actor_type`, `actor_id`, `workload_principal` | Phân biệt user và identity thực hiện |
| Phạm vi | `tenant_id`, `cloud_account`, `region`, `namespace` | Xác định ranh giới quyền |
| Đối tượng | `action`, `resource_type`, `resource_ref` | Quyền trên hành động và tài nguyên cụ thể |
| Chính sách | `policy_id`, `policy_revision`, `decision`, `reason_code` | Tái hiện vì sao cho phép/từ chối |
| Ngữ cảnh | `auth_assurance`, `attribute_revisions`, `delegation_id` | Giải thích quyết định ABAC/ủy nhiệm |
| Thực thi | `enforcement_status`, `outcome`, `obligations` | Tránh nhầm Permit với đã hoàn thành |
| Nguồn | `source_service`, `log_source`, `collector_received_at` | Kiểm tra provenance, độ trễ và độ bao phủ |

Ví dụ sự kiện từ ứng dụng:

```json
{
  "schema_version": "1.0",
  "event_id": "authz_evt_217",
  "event_type": "authorization.decision",
  "occurred_at": "2026-11-28T08:30:00Z",
  "request_id": "req_7f0",
  "trace_id": "tr_880",
  "job_id": "job_82",
  "actor": {
    "type": "user",
    "id": "u_42",
    "workload_principal": "report-exporter-prod"
  },
  "scope": {
    "tenant_id": "t_red",
    "cloud_account_ref": "acct_prod_a",
    "region": "region_1"
  },
  "action": "report:export",
  "resource": {
    "type": "report",
    "id": "r_17",
    "project_id": "p_9"
  },
  "policy_revision": "v31",
  "effect": "Permit",
  "reason_code": "PROJECT_REPORT_ANALYST",
  "obligations": ["mask_personal_email", "audit_export"],
  "enforcement_status": "queued",
  "source_service": "report-api"
}
```

**Lưu ý:** `enforcement_status=queued` chỉ xác nhận job đã được đưa vào hàng đợi, **không chứng minh dữ liệu đã được export**. Cần thêm sự kiện `export.started`, `export.completed`, `export.failed`, `download.authorized` và `download.completed` theo hợp đồng nghiệp vụ.

### 4.1. Dữ liệu nào không nên xuất hiện trong log?

Không ghi:

- Raw access token, refresh token, session cookie, password, API key, chữ ký nhạy cảm.
- Giá trị secret, khóa riêng KMS, nội dung file/báo cáo, SQL result hay dữ liệu cá nhân không cần thiết.
- Toàn bộ request body nếu chứa thông tin khách hàng hoặc dữ liệu hợp đồng.
- Thông tin chính sách/guardrail nội bộ ở phản hồi dành cho người dùng không có quyền xem.

Khi cần điều tra một resource cụ thể, lưu **định danh tham chiếu** hoặc tokenized ID có khả năng liên kết. Kết hợp retention, phân quyền xem, mã hóa và chính sách tối thiểu hóa dữ liệu cho audit store. Nếu sử dụng hash ID, cân nhắc khả năng suy đoán giá trị đầu vào và cách quản lý khóa/salt theo mô hình đe dọa.

### 4.2. Đồng bộ thời gian và định danh

Timestamp trong log có thể chênh lệch giữa máy, region và collector. Nên lưu **thời điểm phát sinh** và **thời điểm thu thập**, theo UTC, cùng source/event ID và request trace để đối soát. Khi xảy ra sự cố, không nên kết luận chắc chắn thứ tự thay đổi quyền và sử dụng quyền chỉ dựa vào timestamp nếu đồng hồ không đồng bộ hoặc event bị gửi trễ.

## 5. Phân quyền trên audit log: Ai được xem, gửi và quản lý?

Audit log thường chứa tên resource, actor, tenant, IP/network và hoạt động nhạy cảm. Kho log là tài sản có giá trị lớn, **không phải vùng dữ liệu công khai cho tất cả admin**.

### 5.1. Tách vai trò độc lập

| Vai trò mẫu | Quyền có thể cần | Không nên mặc định có |
| --- | --- | --- |
| `log_emitter` | Gửi event vào sink/stream đã chỉ định | Đọc toàn bộ audit, sửa/xóa event |
| `tenant_auditor` | Truy vấn event của tenant được cấp | Đọc tenant khác, thay retention |
| `security_analyst` | Tra cứu sự kiện theo phạm vi điều tra đã được phê duyệt | Sửa log gốc, tắt collector |
| `audit_pipeline_operator` | Theo dõi collector, queue, lỗi ingest, điều chỉnh cấu hình được phép | Xóa bằng chứng hoặc tự cấp quyền xem nội dung |
| `audit_retention_admin` | Quản lý retention theo quy trình và approval | Vô hiệu giữ log bắt buộc tùy ý |
| `platform_recovery_operator` | Khôi phục ingestion/sink khi có incident | Quyền xóa log hay đọc mọi dữ liệu tenant |

Tên role chỉ là ví dụ. Trong thực tế, quyền cần map đến tài nguyên và hành động cụ thể: `audit:append`, `audit:query`, `audit:export`, `audit:manage_config`, `audit:change_retention`, `audit:delete`. Những action có blast radius lớn cần phê duyệt độc lập hoặc bị cấm hẳn theo chính sách.

### 5.2. Ranh giới tenant/account và điều tra liên vùng

`tenant_auditor(t_red)` không được dùng cùng quyền để đọc `t_blue`, ngay cả khi hai tenant chia sẻ cloud account hoặc cùng một SIEM. Việc lọc tenant **chỉ tại giao diện dashboard** không đủ; quyền truy vấn, export, API và storage phải áp dụng ranh giới ở server và tại data layer.

Với điều tra liên tenant hợp lệ, nên dùng một policy riêng, grant có scope/phê duyệt, yêu cầu MFA hoặc step-up, lưu audit thao tác điều tra và giới hạn dữ liệu được xem. Việc có role platform admin không mặc định cho phép tùy ý tải toàn bộ log khách hàng.

### 5.3. Bảo vệ khỏi sửa, xóa hoặc vô hiệu hóa log

Cần đánh giá:

1. **Write-once/immutable retention** hoặc cơ chế bảo vệ không cho sửa/xóa trong thời gian đã định.
2. Phân tách account/project lưu audit với nơi chạy workload để kẻ chiếm workload admin khó xóa bằng chứng.
3. Hạn chế quyền sửa cấu hình logging, routing, retention, key policy và quyền xóa storage.
4. Mã hóa khi truyền/lưu trữ, quản lý key riêng và kế hoạch truy cập khi KMS lỗi.
5. Bảo vệ integrity/provenance thông qua cơ chế sẵn có, kiểm tra hash/signature/manifest nếu phù hợp.
6. Audit **chính thao tác đọc/đổi/xóa audit** và gửi cảnh báo khi log source ngừng phát sự kiện bất thường.

`Append-only` trong một ứng dụng không có nghĩa storage bất biến: administrator của storage có thể vẫn xóa object hoặc đổi retention. Cần xác minh quyền native và mô hình trust thực tế, tránh tuyên bố “không thể xóa” chỉ vì code không có endpoint DELETE.

## 6. Thu thập và liên kết các nguồn audit

Không nên gom mọi event vào một nhãn `cloud-audit` rồi giả định có cùng độ tin cậy. Một bảng kiểm kê giúp xác định khoảng trống:

| Nguồn | Loại quyết định/truy cập có thể quan sát | Giới hạn cần xác minh |
| --- | --- | --- |
| Cloud control-plane audit | Thay đổi IAM, cấu hình, tạo resource | Có ghi đầy đủ identity và nội dung diff không? |
| Cloud data-plane audit | Object/secret/resource access | Có bật và chọn đúng resource/action không? |
| API gateway/WAF | Request, status, rate limit, authentication | Không biết toàn bộ quyền cấp đối tượng ở ứng dụng |
| Application PEP | Kết quả `Permit/Deny` cho business action | Có mọi route, job, batch, GraphQL resolver không? |
| PDP / policy engine | Rule/policy revision, reason code | Có liên kết với request và effect thực thi không? |
| IAM/STS/federation | Assume role/token issuance, trust relationship | Có thể chỉ thấy principal ủy nhiệm, thiếu user gốc |
| Kubernetes API audit | Thao tác Kubernetes API và kết quả | Không tự ghi mọi thao tác của ứng dụng trong pod |
| Data access / DB audit | Truy vấn hoặc mutation dữ liệu | DB service principal có thể che khuất actor nghiệp vụ |
| Audit sink/SIEM | Ingestion, correlation, query, export, delete | Phải kiểm soát truy cập và độ trễ ingest |

### 6.1. Một ví dụ điều tra qua nhiều lớp

Sự kiện: một service account đọc object chứa báo cáo tenant `t_blue`, nhưng user tạo job thuộc `t_red`.

1. Từ **cloud data-plane log**, tìm object key và workload principal đã đọc.
2. Từ **workload/platform log**, liên kết cloud event với `job_id`, `request_id` hoặc operation ID.
3. Từ **API/PEP log**, tìm actor ban đầu, `report:export`, tenant và danh sách tài nguyên đã được authorize.
4. Từ **PDP/policy log**, xem policy revision, role/ACL, tenant, effect và obligations.
5. Từ **admin audit**, kiểm tra có thay đổi role, IAM trust policy hoặc resource policy gần thời điểm xảy ra hay không.
6. Đối chiếu trạng thái file xuất và download authorization: dữ liệu chỉ được đọc nội bộ hay đã phát hành cho client?

Nếu thiếu bước 2, không thể tự quy kết mọi truy cập của service account cho một user cụ thể. Nếu thiếu dữ kiện step 6, không thể tuyên bố chắc chắn đã xảy ra rò rỉ tới người dùng, dù storage read là điều đáng điều tra.

### 6.2. Kiểm tra coverage bằng “canary” an toàn

Trong môi trường được phép thử nghiệm, tạo một số request đã biết:

- Một `Permit` hợp lệ và một `Deny` tại ứng dụng.
- Một thay đổi IAM/role được phê duyệt.
- Một cloud resource read được phép.
- Một request cloud bị từ chối (nếu nguồn log hỗ trợ).
- Một lần đổi cấu hình audit trong môi trường thử nghiệm.

Đối chiếu chúng với log thực tế để biết **nguồn nào có/không có event**, độ trễ ingest, thiếu field và khả năng join. Không thử phát tán secret, xóa log production hoặc làm gián đoạn audit chính để “kiểm tra”.

## 7. Implement tại server: Decision audit và outcome audit

Mục tiêu là ghi lại quyết định **không bị biến thành Permit qua fallback**, rồi phản ánh đúng kết quả thực thi. Đoạn TypeScript sau là **mã giả có kiểu**, không phải thư viện cloud cụ thể.

```ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type AuthzDecision = {
  effect: Effect;
  policyRevision: string;
  decisionId: string;
  reasonCode: string;
  obligations: string[];
};

type TrustedRequestContext = {
  requestId: string;
  principalId: string;
  tenantId: string;
  authAssurance: string;
};

async function grantProjectRole(
  ctx: TrustedRequestContext,
  targetUserId: string,
  projectId: string,
  requestedRole: string
): Promise<void> {
  // Tenant và actor từ session/identity được xác minh ở server.
  const project = await projects.requireInTenant(projectId, ctx.tenantId);
  const input = {
    subject: ctx.principalId,
    action: "role_assignment:grant",
    resource: {
      tenantId: project.tenantId,
      projectId: project.id,
      targetUserId,
      requestedRole
    },
    context: { authAssurance: ctx.authAssurance }
  };

  let decision: AuthzDecision;
  try {
    decision = await pdp.evaluateTrusted(input);
  } catch (error) {
    // Audit evaluation failure qua kênh bền vững/best effort
    // theo chính sách; không biến exception thành Permit.
    await securityTelemetry.recordEvaluationFailure({
      requestId: ctx.requestId,
      tenantId: ctx.tenantId,
      action: input.action,
      errorCode: classifyError(error)
    });
    throw new AuthorizationUnavailable();
  }

  if (decision.effect !== "Permit") {
    await securityTelemetry.recordDecision({
      requestId: ctx.requestId,
      tenantId: ctx.tenantId,
      effect: decision.effect,
      decisionId: decision.decisionId,
      reasonCode: decision.reasonCode
    });
    throw decision.effect === "Deny"
      ? new Forbidden()
      : new AuthorizationUnavailable();
  }

  // Cấm loại role/scope vượt quyền; validate obligations bắt buộc.
  await rolePolicy.validateGrantScope(input, decision);
  await obligations.requireSatisfiedBeforeCommit(decision, ctx);

  // Audit role grant trong cùng transaction với thay đổi role.
  await database.transaction(async (tx) => {
    const current = await tx.projects.loadForUpdate(project.id);
    await authorizationVersionGuard.requireStillValid(
      ctx, current, decision, tx
    );
    await tx.roleAssignments.grant({
      projectId: current.id,
      targetUserId,
      role: requestedRole
    });
    await tx.auditEvents.append({
      eventType: "role_assignment.granted",
      requestId: ctx.requestId,
      actorId: ctx.principalId,
      tenantId: ctx.tenantId,
      projectId: current.id,
      targetUserId,
      role: requestedRole,
      decisionId: decision.decisionId,
      policyRevision: decision.policyRevision
    });
    await tx.outbox.enqueue({
      type: "SECURITY_AUDIT_EVENT_READY",
      requestId: ctx.requestId
    });
  });
}
```

**Điểm cần hiểu khi triển khai thực tế:**

- `TrustedRequestContext` không phải dữ liệu JSON do client tùy ý tạo. Service phải xác thực identity, tenant membership và action/resource thực tế; quyền cấp role còn phụ thuộc role đích, actor, target và scope.
- `PDP Permit` chưa đủ để ghi role: cần điều kiện grant scope, separation of duties, phê duyệt và các obligations còn hiệu lực.
- `authorizationVersionGuard` phải dựa trên cơ chế DB/version/consistency thật, không đơn thuần so `policyRevision` trong request với một giá trị client gửi.
- Sự kiện `role_assignment.granted` được lưu **cùng transaction** với thay đổi role; outbox chỉ báo event sẵn sàng chuyển sang SIEM. Không được ghi “SIEM đã nhận” khi mới commit outbox.
- `securityTelemetry` ghi lỗi từ chối/đánh giá cần có bảo vệ riêng. Nếu policy coi việc ghi audit trước thao tác là bắt buộc, lỗi audit phải chặn thao tác; với log chẩn đoán không bắt buộc, nên thiết kế queue, retry và cảnh báo, không biến lỗi telemetry thành việc cấp quyền.
- Ví dụ chưa bao gồm retry/idempotency, transaction deadlock, xử lý thay đổi group/role và lỗi khi công bố thông báo. Cần test các tình huống này.

### 7.1. Cloud-native API không chia sẻ transaction với ứng dụng

Nếu API của ứng dụng cấp role IAM ở cloud provider, không thể giả định một DB transaction nội bộ sẽ rollback được việc cấp quyền ở phía provider. Thiết kế an toàn cần:

1. Xác minh actor, hành động, tài nguyên, role đích và policy trước lời gọi.
2. Lưu durable **request intent/audit attempt** trước khi gọi API nhạy cảm nếu chính sách yêu cầu.
3. Gọi cloud API qua identity tối thiểu, dùng idempotency key nếu dịch vụ hỗ trợ.
4. Đọc kết quả từ provider; ghi outcome được xác minh, request ID/event ID và trạng thái có thể chưa chắc chắn nếu timeout.
5. Khi outcome không rõ, **đối soát trạng thái cloud**; không giả định đã thất bại để lặp vô hạn thao tác cấp quyền.
6. Sử dụng workflow/saga và cơ chế bù đắp nếu cần; không tuyên bố tính nguyên tử giữa hệ thống khi không có.

### 7.2. Audit theo lô và xử lý bất đồng bộ

Một batch export có thể chứa 9 resource được `Permit` và 1 resource bị `Deny`. **Không** được ghi event `export.completed` thành công rồi xuất cả 10. Theo hợp đồng:

- **All-or-nothing:** chặn toàn bộ job và log lý do.
- **Partial export:** chỉ xử lý các item có `Permit` hợp lệ, thực thi masking/obligations từng item, log số item được/không được xử lý mà không để lộ ID tài nguyên cấm cho client trái quyền.

Worker phải liên kết job với subject, tenant, scope và policy theo quy tắc nhất quán; service credential không tự mang lại quyền xuất dữ liệu ngoài ủy quyền của actor gốc.

## 8. Phát hiện bất thường và giám sát

Các detection hữu ích nên kết hợp **thay đổi quyền** với **hành động sử dụng quyền**:

| Tín hiệu | Điều đáng điều tra | Kiểm tra bổ sung |
| --- | --- | --- |
| User/service mới nhận quyền quản trị | Privilege escalation | Approval, scope, actor/target, thời gian |
| Trust policy được mở cho principal bên ngoài | Đường assume-role trái phép | Principal được thêm, issuer/account và session tạo sau đó |
| Truy cập object liên tenant | BOLA/tenant escape | Actor gốc, request/job, policy, object |
| Service account đọc nhiều secret bất thường | Credential harvesting hoặc tác vụ mới | Workload rollout, lịch tác vụ, danh sách resource |
| Quy tắc `Deny` bị xóa hoặc đổi priority | Policy manipulation | Diff policy, quyền người sửa, reviewer |
| Logging bị tắt/collector im lặng | Mất vùng quan sát có chủ đích hoặc sự cố | Config change, ingest health, failure domain |
| IAM/ACL thay đổi rồi có data-plane read ngay | Quyền mới được dùng để truy cập | Chain role change → session → resource access |
| `Permit` trên API nhưng downstream `AccessDenied` | Policy drift/identity mismatch | PEP decision vs cloud IAM, scope, credential |
| PEP `Deny` nhưng có mutation thành công | Bypass enforcement | Correlation ID, side effect, source service |
| Nhiều `Indeterminate` và request `2xx` | Fail-open trong thời gian lỗi PDP | Kiểm tra control flow và audit |

Không suy ra tấn công chỉ từ một `403`, một lần dùng admin role hay một thay đổi hợp lệ theo change request. Tín hiệu cần kết hợp **bối cảnh, baseline, sự kiện liền kề và bằng chứng truy cập thực tế**.

### 8.1. Monitoring chính hệ thống log

Các chỉ số gợi ý:

```text
audit_ingest_events_total{source,tenant}
audit_ingest_failure_total{source,reason}
audit_ingest_lag_seconds{source}
audit_source_last_event_age_seconds{source}
audit_integrity_check_failed_total{sink}
audit_query_denied_total{tenant}
authorization_decisions_total{effect,service}
authorization_evaluation_failed_total{reason}
authorization_enforcement_mismatch_total{service}
iam_privileged_binding_changes_total{scope}
```

Cảnh báo `last_event_age` cần xét nguồn vốn ít hoạt động; không coi một nguồn yên lặng là sự cố nếu không có heartbeat hoặc hoạt động dự kiến. Có thể thiết kế canary/heartbeat để kiểm tra đường thu thập độc lập.

## 9. Kiểm thử bảo mật cho cloud audit authorization

Kiểm thử cả **quyền ứng dụng/cloud**, **độ bao phủ log**, **độ toàn vẹn và quyền truy cập log**, thay vì chỉ test một truy vấn SIEM.

### 9.1. Ma trận kiểm thử

| Case | Chuẩn bị / Hành động | Kỳ vọng |
| --- | --- | --- |
| Có quyền hợp lệ | User có `report:read` trên report cùng tenant | PEP Permit; hành động đúng; có event theo coverage |
| Trái quyền theo đối tượng | User A đổi report ID sang user B | Không trả nội dung; có Deny ở lớp phù hợp |
| Trái quyền theo tenant | Admin tenant A yêu cầu resource tenant B | Bị chặn; không rò dữ liệu hoặc log của B |
| Lỗi PDP/ABAC | Thiếu classification/timeout | Không thực thi; event lỗi đánh giá, không fake Permit |
| Grant role trái quyền | Project admin tự cấp tenant owner | Không có role mới; có audit nỗ lực grant |
| Grant role hợp lệ | Actor được phép grant role trong project | Role + audit commit nhất quán, đủ provenance |
| Workload identity | Export worker đọc object bằng service role | Correlate user → job → role → cloud resource |
| Resource policy bị mở rộng | Thay bucket/secret/key policy | Phát hiện diff/approval; data access sau thay đổi có thể đối chiếu |
| Data-plane coverage | Object read có chủ đích trong test | Log xuất hiện ở nguồn đã bật theo cấu hình xác minh |
| Log reader chéo tenant | `tenant_auditor(t_red)` tìm log `t_blue` | Không truy vấn/xuất được log B |
| Log writer thử đọc/xóa | Collector identity gửi event và gọi delete/query | Chỉ append đúng sink; query/delete bị chặn |
| Đổi retention/tắt nguồn | User thường thử disable logging | Bị chặn; control-plane change được audit |
| Cloud audit ingest chậm | Tạm làm chậm collector trong test | Có backlog/lag alert, event không bị mất theo cam kết |
| Trùng/retry event | Event ID lặp hoặc outbox retry | Không ghi nhận hai side effect; xử lý trùng có chủ đích |
| Timestamp lệch | Event đến muộn/đồng hồ sai | Correlation dùng event ID, request ID và thời gian thu thập |
| Cache role/policy cũ | Revoke role khi có `ALLOW` cache | Không vượt giới hạn nhất quán đã cam kết |
| Log dữ liệu nhạy cảm | API gửi token/secret trong request | Log không chứa giá trị bí mật |
| Audit storage tampering | Tác nhân thiếu quyền thử xóa/sửa event | Bị chặn; có tín hiệu kiểm tra integrity/attempt |

### 9.2. Ví dụ integration test (giả lập)

```ts
test("role grant hợp lệ có event audit đã commit", async () => {
  const { actor, target, project } =
    await fixtures.authorizedProjectGrant();

  const res = await api.grantProjectRole(actor, {
    projectId: project.id,
    targetUserId: target.id,
    role: "project_viewer"
  });

  expect(res.status).toBe(200);
  expect(await db.roleAssignments.exists({
    projectId: project.id,
    userId: target.id,
    role: "project_viewer"
  })).toBe(true);
  expect(await db.auditEvents.exists({
    requestId: res.requestId,
    eventType: "role_assignment.granted"
  })).toBe(true);
});

test("tenant auditor không truy cập audit tenant khác", async () => {
  const { auditorA, eventB } = await fixtures.twoTenantAudit();
  const response = await auditApi.getEvent(auditorA, eventB.id);

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain(eventB.secretMarker);
});

test("PDP lỗi không dẫn tới mutation và audit không giả thành công", async () => {
  const { actor, target, project, app } = await fixtures.grantScenario({
    pdpFailure: "timeout"
  });
  const before = await db.roleAssignments.forTarget(target.id);

  const response = await app.tryGrantProjectRole(actor, {
    projectId: project.id,
    targetUserId: target.id,
    role: "project_editor"
  });

  expect(response.status).toBe(503);
  expect(await db.roleAssignments.forTarget(target.id)).toEqual(before);
  expect(await db.auditEvents.hasSuccessfulGrant(response.requestId))
    .toBe(false);
});
```

Các helper chỉ mang tính minh họa, không phải API của một framework cụ thể. Với kiểm thử thực, dùng fixture trên tenant/account riêng, kiểm tra **cả data-plane và control-plane**, đúng quyền log native đang được bật, và xác minh bằng chứng từ nguồn độc lập khi có thể.

### 9.3. Những bất biến cần giữ

1. **Không có quyền thì không side effect:** `Deny` hoặc `Indeterminate` không biến thành lệnh đọc/ghi thành công qua fallback.
2. **Audit không là cơ chế cấp quyền:** logging lỗi không tự khiến request được `Permit`.
3. **Không chéo tenant:** user/worker/auditor không vượt phạm vi tenant/account được ủy quyền.
4. **Quyền cấp role phải được quản lý như tài sản nhạy cảm:** không self-grant đặc quyền ngoài policy.
5. **Bằng chứng đúng sự thật:** `Permit`, `queued`, `executed`, `failed`, `rolled_back` có nghĩa khác nhau và được ghi đúng.
6. **Bảo vệ log:** người chỉ có quyền đọc hoặc gửi log không được thay/xóa/giảm retention.
7. **Giới hạn quyền quan sát:** log không chứa bí mật không cần thiết, quyền truy vấn tuân thủ RBAC/ABAC.
8. **Không bỏ sót đường thay thế:** batch, background worker, cloud console, API, IaC/deployment đều có đường kiểm tra và audit tương ứng.
9. **Tính nhất quán:** sau revoke/đổi policy, cloud IAM, PDP và cache không tiếp tục cho phép ngoài cửa sổ đã công bố.

## 10. Bài tập tình huống: Cloud IAM và audit đa tenant

Một SaaS chạy trên cloud có hai tenant `t_red` và `t_blue`. User `u_15` là project admin ở `t_red/p_1`, được phép cấp `project_viewer` trong dự án này nhưng **không** được cấp `tenant_owner`. Ứng dụng dùng worker role `exporter-prod` để đọc object, và tập trung log từ API, PDP, cloud control/data plane vào một audit account riêng.

Các sự kiện:

1. `u_15` gửi `POST /role-assignments` để tự cấp `tenant_owner`.
2. Một export job do `u_15` tạo khiến `exporter-prod` đọc object thuộc `t_blue`.
3. Một operator có quyền chỉnh collector cố giảm retention audit từ mức bắt buộc xuống vài giờ.
4. Dashboard ghi `Permit` cho `report:export`, nhưng file không bao giờ được phát hành vì storage trả `AccessDenied`.
5. Có IAM role mới được cấp; cloud audit nhìn thấy principal máy nhưng không thấy người dùng khởi tạo workflow.

**Yêu cầu:** với mỗi tình huống, xác định (a) chủ thể – hành động – tài nguyên – ngữ cảnh, (b) chỗ kiểm tra quyền, (c) nguồn audit cần đối chiếu, (d) bất biến bảo mật và (e) test hồi quy.

**Đáp án tham khảo:**

| Tình huống | Phân tích và biện pháp |
| --- | --- |
| 1 | Kiểm tra `role_assignment:grant` trên role đích, scope và target; không được self-grant `tenant_owner`. Audit cả Deny và thay đổi role nếu có; test DB không xuất hiện assignment. |
| 2 | Cloud event của `exporter-prod` cần nối với job/actor; worker phải kiểm tra quyền tenant từng object, không mượn IAM role rộng để vượt quyền user. Test không phát hành dữ liệu `t_blue`. |
| 3 | Quyền cấu hình collector khác quyền sửa retention bắt buộc. Chặn thay đổi, audit nỗ lực và alert từ control plane/audit sink; kiểm thử identity operator không có `audit:change_retention`. |
| 4 | `Permit` là quyết định, không phải kết quả xuất thành công. Dùng event `export.failed`, cloud AccessDenied và trạng thái job để điều tra. Không ghi `export.completed` giả. |
| 5 | Cần lưu correlation từ actor gốc tới request/job/workload và cloud event; nếu thiếu, ghi nhận **khoảng trống quan sát** thay vì suy đoán ai thực hiện. |

Tình huống có thể phức tạp hơn nếu worker được ủy quyền cho xử lý liên tenant hợp pháp; khi đó phải có grant riêng, đủ scope, tenant và lý do, không được dựa vào việc IAM role tự có quyền đọc toàn bộ storage.

## 11. Checklist triển khai cloud audit authorization

Trước khi đưa vào production, xác nhận:

- **Inventory:** các cloud account/project/subscription/cluster, data store, tenant và workload identity đã được kiểm kê?
- **Coverage:** đã liệt kê control-plane, data-plane, application PEP/PDP, gateway, federation, queue và các đường tạo job?
- **Decision:** log có phân biệt `Permit/Deny/Indeterminate` với trạng thái thực thi?
- **Identity:** có liên kết actor gốc, principal ủy nhiệm, session/job và cloud event mà không log token?
- **Scope:** action, resource, tenant/account/region và role/ACL/ABAC context có chính xác từ nguồn tin cậy?
- **Policy management:** có log tạo/sửa/cấp/thu hồi role, resource policy, policy revision, combining algorithm và IAM trust?
- **Audit authorization:** quyền đọc, append, query, export, config, retention và delete được tách rõ?
- **Immutability:** retention, integrity, quyền xóa/đổi cấu hình và khóa mã hóa có bảo vệ khỏi actor bị chiếm quyền?
- **Reliability:** có giám sát event loss, ingest lag, collector health, queue backlog và phương án phục hồi theo yêu cầu?
- **Privacy:** log không chứa token, secret hoặc dữ liệu cá nhân không cần thiết; có retention và giới hạn quyền truy vấn?
- **Testing:** negative test, role/tenant isolation, cloud read event coverage, policy change, fail-closed, rollback và replay đã được chạy trong môi trường phù hợp?
- **Investigation:** nhóm vận hành có thể lần theo actor → request → PDP → workload → cloud resource → kết quả thực tế và ghi rõ phần còn thiếu?

## 12. Ghi nhớ

**Cloud audit authorization** không chỉ là bật tính năng logging của nhà cung cấp cloud. Nó đòi hỏi **ghi lại quyết định phân quyền tại đúng lớp**, liên kết danh tính người dùng với workload/role ủy nhiệm, phân biệt **control plane** với **data plane**, và kiểm chứng tác động thật của một hành động. Audit log cũng là tài sản phải được phân quyền theo RBAC/ABAC, tenant và mục đích điều tra, bảo vệ khỏi sửa/xóa hoặc mất event. Khi kết hợp cloud-native logs với PEP/PDP và audit nghiệp vụ, hệ thống có thể điều tra hành vi vượt quyền, quản trị IAM an toàn và kiểm thử khả năng phát hiện sự cố mà **không nhầm việc đã xác thực hay ghi log với quyền được cấp**.
