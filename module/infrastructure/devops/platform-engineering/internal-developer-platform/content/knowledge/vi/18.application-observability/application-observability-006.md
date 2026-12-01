# Truy cập log và dữ liệu chẩn đoán theo quyền và phạm vi tài nguyên

Một lập trình viên tạo dịch vụ `billing-api` qua golden path của **Internal Developer Platform (IDP)**, triển khai lên `staging` và mở dashboard từ service catalog. Khi API trả lỗi, họ cần xem log có `trace_id`, mở trace tới PostgreSQL và tìm ra nguyên nhân. Việc đó nên diễn ra nhanh, ít bước và không cần nhờ Platform Team gửi ảnh chụp log.

Nhưng cùng một URL truy vấn có thể chứa sự kiện từ `production`, dữ liệu cá nhân của khách hàng, thông tin của nhóm khác hoặc dấu vết của một dịch vụ thuộc tenant khác. Một kỹ sư có quyền deploy `staging` **không đương nhiên có quyền đọc raw production logs**, càng không mặc nhiên được tải heap dump hoặc chạy `kubectl exec`. Ngược lại, chặn mọi truy cập logs vì lo ngại dữ liệu nhạy cảm sẽ khiến nền tảng không còn thực sự tự phục vụ.

Với module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, IDP là **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai bằng template/golden paths, có **service catalog**, **self-service API** và **chính sách bảo vệ**. Lớp **Quan sát ứng dụng** vì thế cần một năng lực rõ ràng: **người dùng được tiếp cận đúng phần dữ liệu chẩn đoán cần thiết cho công việc, ở đúng dịch vụ, môi trường, tài nguyên và khoảng thời gian, với quyền được xác minh tại backend**.

Bài học tập trung vào xác thực và phân quyền truy cập **logs, distributed traces, hồ sơ runtime và dữ liệu chẩn đoán khác**, chứ không chỉ cấp link tới một hệ thống monitoring. Các policy, API, tên thuộc tính và câu lệnh dưới đây là **ví dụ kiến trúc học tập**, cần điều chỉnh theo backend quan sát, hệ thống IAM, công cụ Kubernetes và quy định của tổ chức.

## 1. Mục tiêu của một mô hình truy cập đúng

Sau khi áp dụng chủ đề này, đội nền tảng cần có khả năng trả lời năm câu hỏi:

1. **Ai đang xem?** Principal của người hoặc workload đã được xác thực; họ thuộc tenant/team nào, mang nhiệm vụ gì và quyền có còn hiệu lực không?
2. **Dữ liệu nào?** Metrics tổng hợp, application logs, raw logs, traces, incident notes, profiler output, heap dump hay command output?
3. **Thuộc phạm vi nào?** Service/catalog entity, tenant, môi trường, workload, resource, region và khoảng thời gian cụ thể.
4. **Vì mục đích gì?** Vận hành bình thường, hỗ trợ sự cố, kiểm toán, điều tra bảo mật hay debug có quyền tạm.
5. **Có thể làm gì và có những ràng buộc nào?** Xem bản đã lọc, search, export, nhận share link, chạy chẩn đoán chủ động hoặc yêu cầu quyền bổ sung.

**Mục tiêu không phải “ai có quyền đọc log?” như một cờ boolean toàn tổ chức.** Câu hỏi chính xác phải là: *“principal A có được thực hiện operation B với loại dữ liệu C của resource D, trong environment E, ở thời điểm hiện tại, với các nghĩa vụ bảo vệ nào không?”*

### 1.1. Bốn kết quả chất lượng tối thiểu

| Kết quả | Tiêu chí thực tế |
|---|---|
| **Tự phục vụ** | Developer có quyền xem log/trace đúng service mà không cần operator copy thủ công |
| **Least privilege** | Quyền xem staging không biến thành quyền xem production hoặc dữ liệu nhóm khác |
| **Truy vết** | Mọi lần đọc/export nhạy cảm và việc nâng quyền đều có audit phù hợp |
| **Không gây lộ bí mật** | Token/password/PII không bị gửi qua log, link, cache hoặc response trái quyền |

Một dashboard mở được không tự chứng minh cả bốn. Cần kiểm thử từ portal, CLI và gọi API trực tiếp.

## 2. Phân loại dữ liệu quan sát trước khi cấp quyền

Không phải mọi tín hiệu cùng độ nhạy. **Loại dữ liệu, nội dung thực tế và mục đích** quyết định chính sách; không thể kết luận “metrics luôn công khai” hoặc “log luôn bí mật”.

| Dữ liệu | Ví dụ | Rủi ro và mô hình quyền gợi ý |
|---|---|---|
| **Service health summary** | Error rate, latency p95, SLO status | Có thể chia sẻ rộng hơn, nhưng vẫn kiểm tra tenant và thông tin nhạy cảm |
| **Metrics tổng hợp** | Request/s, queue depth, CPU | Ít chi tiết cá thể, nhưng labels có thể lộ tenant, workload hoặc thông tin nội bộ |
| **Structured application logs** | Error code, route pattern, trace ID | Cần scope theo service/env; body, context có thể chứa PII |
| **Raw access logs** | Remote address, headers, request path | Thường nhạy cảm hơn; không trả raw headers/cookies mặc định |
| **Distributed traces** | Span của API → DB → worker | Có thể xuyên service/tenant, chứa attributes nhạy cảm |
| **Database/query diagnostics** | Query plan, slow query, connection details | Có thể lộ schema, tên bảng, bind values, pattern truy cập |
| **Security/audit events** | Login failures, privilege changes | Thuộc miền bảo mật/kiểm toán, không là log chung của developer |
| **Runtime profile / thread dump** | CPU profile, thread names, stack traces | Có thể lộ đường dẫn, code, query hoặc context nhạy cảm |
| **Heap dump / core dump** | Bộ nhớ tiến trình | **Rất nhạy cảm**; có thể chứa tokens, customer data, key material |
| **Live diagnostics** | `kubectl logs`, `exec`, port-forward, ephemeral debug | Quyền tương tác runtime/side effect, không tương đương quyền xem log lịch sử |
| **Support bundle / export** | Tập hợp logs, configs và diagnostics | Phạm vi dữ liệu lớn, dễ lan truyền ra ngoài; cần kiểm soát riêng |

**Nguyên tắc:** mức bảo vệ phải dựa trên dữ liệu thực, không chỉ tên API. Heap dump cần kiểm soát tương đương một artifact có nguy cơ chứa bí mật, không đưa vào cùng vai trò `logs.read`.

### 2.1. Tách quyền xem và quyền thực thi

Một actor có thể được quyền:

- Xem health dashboard nhưng không xem raw logs.
- Search logs đã redacted nhưng không export hàng loạt.
- Xem một trace của chính service, trong khi spans của tenant khác bị che.
- Xem runtime profile đã được scrub nhưng không tạo heap dump mới.
- Đọc runbook nhưng không chạy rollback/restart.

Việc **đọc** dữ liệu chẩn đoán và việc **tác động** lên workload phải là hai loại authorization riêng. Không gọi `exec` một cách mặc định chỉ vì người dùng có quyền `logs.read`.

## 3. Phạm vi quyền là một vector, không chỉ một tên team

Một mô hình thực tế có thể biểu diễn access scope thành nhiều chiều:

| Chiều | Ví dụ | Cần kiểm tra |
|---|---|---|
| **Tenant/organization** | `org-retail-01` | Ranh giới cô lập dữ liệu bắt buộc |
| **Catalog entity** | `svc_billing_01` | Dịch vụ/tài nguyên mà actor được phép xem |
| **Environment** | `dev`, `staging`, `production` | Quyền production có thể chặt hơn staging |
| **Component/workload** | `http-api`, `invoice-worker` | Phân rã đúng ứng dụng và worker |
| **Runtime resource** | Pod, namespace, DB instance, job | Không tự gộp tất cả tài nguyên thuộc cùng namespace |
| **Signal/data class** | Metrics, logs, traces, heap dump | Cấp quyền tách theo độ nhạy |
| **Operation** | `search`, `read`, `export`, `profile.create` | Export/live debug phải được xem là năng lực khác |
| **Time window** | 30 phút quanh incident | Giới hạn quét dữ liệu và rủi ro lộ |
| **Purpose/incident** | `inc_1042` | Phục vụ quyền tạm và điều tra có truy vết |
| **Fields/content** | Error code, route, actor ID, headers | Projection/ẩn trường theo chính sách |

Ví dụ yêu cầu tối thiểu cho developer:

~~~text
principal = idp-user-204
tenant = org-retail-01
catalogEntityId = svc_billing_01
environment = staging
dataClass = structured-application-log
operation = search
timeRange = last-24h
projection = safe-troubleshooting-fields
~~~

Quyền này **không kéo theo** việc đọc production, toàn bộ namespace, raw security events, heap dump hay export file sang máy cá nhân.

### 3.1. Định danh resource cần ổn định

Tên `billing-api` có thể đổi, pod name thay mỗi deploy và tên `api` có thể trùng ở nhiều tenant. Nên có **catalog entity ID bền vững** và mapping tới deployment/resource thực tế.

Một service catalog entry có thể liên kết:

~~~yaml
# Pseudodata của service catalog, không phải schema cố định.
service:
  id: svc_billing_01
  name: billing-api
  namespace: payments
  tenantId: org-retail-01
  ownerTeamId: team-payments
  deployments:
    - environment: staging
      clusterId: cluster-east-2
      k8sNamespace: payments-staging
      workloadRef: deployment/billing-api
    - environment: production
      clusterId: cluster-east-1
      k8sNamespace: payments-prod
      workloadRef: deployment/billing-api
  observability:
    logsRef: logs://svc_billing_01
    tracesRef: traces://svc_billing_01
    dashboardRef: dashboard://svc_billing_01
~~~

Các `Ref` là định danh logic minh họa. **Biết ref không có nghĩa được xem**; hệ thống quan sát phải phân quyền trên dữ liệu cụ thể sau khi resolve ref.

## 4. Mô hình quyền: RBAC kết hợp ABAC và quan hệ sở hữu

**Role-Based Access Control (RBAC)** quản lý quyền thông qua vai trò. **Attribute-Based Access Control (ABAC)** xét thuộc tính actor, resource, môi trường, mục đích và điều kiện. Với IDP, thường cần cả hai cùng các quan hệ từ catalog.

| Role minh họa | Quyền cơ bản | Điều kiện không được bỏ qua |
|---|---|---|
| **Service developer** | Xem metrics và logs an toàn của service | Service thuộc phạm vi, đúng tenant/env, data class được phép |
| **Service on-call** | Triage production, xem dữ liệu cần thiết | On-call assignment hiện hành, mục đích incident, mức nhạy cảm |
| **Platform operator** | Debug pipeline/cluster và mapping service | Nhiệm vụ cụ thể; không mặc nhiên được đọc mọi customer log |
| **Security investigator** | Xem security events được cấp | Quyền điều tra riêng, audit truy vấn và thời hạn |
| **Auditor** | Truy vấn bằng chứng theo yêu cầu kiểm toán | Phạm vi hồ sơ, dữ liệu tối thiểu, export kiểm soát |
| **CI workload** | Đọc kết quả test/synthetic của pipeline | Workload identity và scope branch/service/environment |
| **External/support partner** | Có thể truy cập trường đã lọc theo case | Ủy quyền cụ thể, TTL, hạn chế export và access audit |

Một **on-call label** từ chat không phải bản thân quyền. Backend cần xác minh actor thuộc ca trực/nhóm có thẩm quyền tại thời điểm đọc, hoặc actor có một grant tạm hợp lệ được tổ chức cấp.

### 4.1. Ma trận quyết định có điều kiện

Giả sử actor đang thuộc `team-payments`:

| Hoạt động | Staging `billing-api` | Production `billing-api` | Production service khác |
|---|---|---|---|
| Xem health metrics | Cho phép theo policy | Có thể cho phép | Chỉ nếu dashboard được chia sẻ |
| Search structured logs đã lọc | Cho phép | Có thể cần role on-call/quyền production | Từ chối mặc định |
| Xem trace trong service | Cho phép | Theo quyền trace production | Từ chối hoặc partial view |
| Tải raw logs/export hàng loạt | Cần quyền riêng | Cần quyền nâng cao/approval nếu policy yêu cầu | Từ chối |
| Tạo heap dump hoặc debug session | Không mặc định | **Quy trình đặc biệt** | Từ chối |
| Đọc security audit events | Không mặc định | Không mặc định | Không mặc định |

Bảng chỉ là **lựa chọn chính sách có thể thiết kế**, không áp dụng một role chung cho mọi tổ chức. Khi team chuyển owner, quyền đọc mới cần được cập nhật theo chính sách hiện hành; lịch sử owner không tự động cấp quyền mãi mãi.

## 5. Trust boundary: telemetry do ứng dụng gửi không đáng tin để phân quyền

OpenTelemetry thường có resource attributes như `service.name`, `service.namespace`, `deployment.environment.name`. Golden path có thể gắn thêm `internal.catalog.entity.id`, `internal.platform.tenant.id`; hai tên `internal.*` là **thuộc tính nội bộ**, không mặc nhiên là semantic conventions chuẩn.

Một ứng dụng hoặc SDK bị cấu hình sai có thể gửi:

~~~json
{
  "resource": {
    "service.name": "billing-api",
    "deployment.environment.name": "production",
    "internal.platform.tenant.id": "other-tenant",
    "internal.catalog.entity.id": "svc_other_01"
  },
  "body": "request_failed"
}
~~~

Nếu gateway gắn tenant cho log **chỉ bằng trường self-reported**, một workload có thể làm log chảy sang index của tenant khác, làm sai dữ liệu hoặc gây lộ khi truy vấn.

### 5.1. Nguồn tin cậy theo thứ tự

1. **Workload/transport identity:** mTLS, service account, workload federation hoặc cơ chế xác thực được quản lý.
2. **Deployment/admission mapping:** workload identity → cluster/namespace/workload → tenant/catalog entity/environment.
3. **Kubernetes/container metadata được xác minh:** bổ sung pod/namespace/node để drill down.
4. **Application-provided resource attributes:** hữu ích cho display/tracing, nhưng cần đối chiếu.
5. **Client headers/baggage/log body:** dữ liệu không đáng tin, không được dùng làm authorization context.

Nếu có mâu thuẫn, gateway phải **quarantine, từ chối hoặc chuẩn hóa bằng nguồn đáng tin** theo policy và phát finding; không lặng lẽ tin một giá trị dễ tự khai.

### 5.2. Sơ đồ luồng dữ liệu và truy cập

~~~mermaid
flowchart TD
    A["Application / worker"] --> B["Collector / agent"]
    B --> C["Telemetry gateway: authenticate workload"]
    C --> D["Verify tenant/service/environment mapping"]
    D --> E["Sensitive-field controls + routing"]
    E --> F["Tenant-isolated logs / traces / metrics storage"]
    G["Portal / CLI / API"] --> H["Identity Provider: authenticated actor"]
    H --> I["Query API / Policy Enforcement Point"]
    J["Catalog + IAM + incident grants"] --> K["Policy Decision Point"]
    I <--> K
    I --> L["Server-enforced scoped query"]
    L --> F
    F --> M["Field-level projection + result controls"]
    M --> N["Authorized viewer"]
    I --> O["Access audit"]
    C --> P["Ingest integrity monitoring"]
~~~

**Cô lập ở ingest và query là hai lớp khác nhau.** Chỉ lọc query phía client không đủ, và chỉ tách storage theo tenant cũng không giải quyết quyền giữa các service, môi trường hoặc field trong cùng tenant.

## 6. Chọn ranh giới thực thi chính sách (*Policy Enforcement Point*)

Một ứng dụng có thể có portal, CLI, SDK và nhiều backend observability. Nếu mỗi client tự đặt filter rồi gửi tới log storage bằng một admin token chung, không thể bảo đảm quyền.

**Policy Enforcement Point (PEP)** là thành phần thực thi kiểm soát truy cập đối với mỗi yêu cầu. **Policy Decision Point (PDP)** đánh giá actor, hành động, resource và ngữ cảnh, trả decision/obligations.

### 6.1. PEP có thể nằm ở đâu?

| Kiến trúc | Điểm mạnh | Yêu cầu |
|---|---|---|
| **Gateway/query proxy chung** | Đảm bảo scope và projection nhất quán cho portal/CLI/API | Không lộ direct backend admin API |
| **Observability backend native RBAC/tenancy** | Tận dụng enforcement tại storage | Phải kiểm thử mức chi tiết thật sự backend hỗ trợ |
| **Kết hợp proxy + backend** | Defense in depth, linh hoạt cho catalog/ABAC | Tránh cache, tenant routing và filter bị sai khác |
| **Tách storage/index theo tenant hoặc sensitivity** | Giảm blast radius | Cần thêm quyền theo service/environment và export |

Một hệ thống có thể chọn backend native RBAC làm tuyến chính; không bắt buộc triển khai một proxy riêng nếu native enforcement đã đáp ứng. Nhưng **không được quảng bá khả năng field-level authz nếu backend chỉ hỗ trợ dashboard role**.

### 6.2. Bất biến bắt buộc

- Client không được chọn tenant một cách có thẩm quyền chỉ bằng query string.
- Không có endpoint “raw backend proxy” bỏ qua policy khi thêm `?debug=true`.
- Mọi search, pagination, autocomplete, facet, export và share link phải thực thi policy.
- Quyền truy cập được kiểm tra **trước khi query**, và field-level protection trước khi trả dữ liệu.
- Cache không được phục vụ representation của actor A cho actor B.
- Query result có thể bị giới hạn/che, nhưng **giới hạn đó phải được giải thích ở mức an toàn**.
- Mất PDP/IdP không được biến thành default allow cho dữ liệu chẩn đoán nhạy cảm.

## 7. Hợp đồng authorization: identity, action, resource, context

Một request kiểm tra quyền có thể gồm:

~~~json
{
  "principal": {
    "id": "idp-user-204",
    "kind": "human",
    "tenantId": "org-retail-01",
    "roles": ["service-developer"]
  },
  "action": "logs.search",
  "resource": {
    "catalogEntityId": "svc_billing_01",
    "environment": "production",
    "dataClass": "structured-application-log"
  },
  "context": {
    "purpose": "incident-triage",
    "incidentId": "inc_1042",
    "timeWindow": {
      "from": "2026-12-01T09:00:00Z",
      "to": "2026-12-01T10:00:00Z"
    },
    "authnAssuranceRef": "idp-session-verified"
  }
}
~~~

**Không để client tự cung cấp `principal.roles` hoặc `principal.tenantId` làm nguồn quyền.** Envelope minh họa đầu vào *đã được backend xác thực và hợp nhất* từ IdP/IAM/catalog/incident service. Những trường `purpose` hay `incidentId` do client nêu cần được server đối chiếu với grant/incident hợp lệ.

### 7.1. Quyết định kèm nghĩa vụ (*obligations*)

Thay vì chỉ `allow=true`:

~~~json
{
  "decision": "ALLOW_WITH_OBLIGATIONS",
  "policyVersion": "diag-access-v3",
  "scope": {
    "tenantId": "org-retail-01",
    "catalogEntityIds": ["svc_billing_01"],
    "environments": ["production"],
    "maxLookbackHours": 2,
    "maxRows": 1000
  },
  "projection": "safe-production-log-v2",
  "restrictions": {
    "allowRawBody": false,
    "allowExport": false,
    "requireAudit": true
  },
  "expiresAt": "2026-12-01T11:00:00Z"
}
~~~

Một policy thực có thể trả `ALLOW` với tập obligations tách biệt. **Tên decision ở ví dụ chỉ là mô hình khái niệm**. PEP phải thực sự áp dụng limit, scope, projection và thời hạn; nhận JSON rồi bỏ qua restrictions là lỗi bảo mật.

### 7.2. Không mở rộng quyền từ “đã đọc được”

Biết `traceId`, `requestId`, `jobId` hoặc URL trong alert không chứng minh quyền xem toàn bộ log của các service liên quan. Các ID là **khóa tìm kiếm**, không phải capability token. Phải xác thực đối tượng và phép truy vấn ở mỗi endpoint.

## 8. API truy vấn an toàn: filter phải được áp từ server

Một API dễ dùng có thể đưa ra thao tác tra cứu theo service và thời gian:

~~~http
GET /v1/observability/logs?serviceId=svc_billing_01&environment=staging&from=2026-12-01T08%3A00%3A00Z&to=2026-12-01T09%3A00%3A00Z&limit=100
Authorization: Bearer <access-token>
Accept: application/json
~~~

Backend xác minh actor, đối chiếu catalog ID/tenant, phân quyền môi trường và data class, sau đó tạo truy vấn backend **với selector không thể được client ghi đè**.

Một phản hồi được lọc:

~~~json
{
  "scope": {
    "serviceId": "svc_billing_01",
    "environment": "staging"
  },
  "projection": "safe-troubleshooting-v2",
  "entries": [
    {
      "timestamp": "2026-12-01T08:55:03Z",
      "severity": "ERROR",
      "message": "database_query_failed",
      "errorCode": "DB_TIMEOUT",
      "httpRoute": "/invoices/{invoiceId}/pay",
      "traceId": "4c7a1d94a71b4b3097157ca6d946aa31"
    }
  ],
  "nextCursor": null
}
~~~

Payload minh họa **không** chứa raw `Authorization` header, SQL bind values, customer identifiers hoặc secret. Một `safe projection` không có nghĩa mọi string message luôn an toàn; cần validation/redaction và chính sách nội dung.

### 8.1. Phân biệt những lỗi API

| Điều kiện | Hành vi gợi ý |
|---|---|
| Actor chưa xác thực | `401 Unauthorized` |
| Actor không có quyền trên service/log class | `403 Forbidden` hoặc `404 Not Found` theo policy che sự tồn tại |
| Truy vấn vượt lookback/row/query budget | `400`/`422` hoặc mã policy cụ thể, không tự nới quyền |
| Query quá tốn tài nguyên/rate limit | `429 Too Many Requests` với hướng retry phù hợp |
| PDP hoặc IAM tạm lỗi | `503`/trạng thái tạm thời, **không default allow** |
| Cursor hết hạn/không hợp lệ | Lỗi cursor, yêu cầu truy vấn lại |
| Query có dữ liệu nhưng projection che field | Chỉ trả field được phép; không báo “toàn bộ dữ liệu” |
| Không có dữ liệu trong scope | Mảng rỗng, khác với lỗi không đủ quyền |
| Backend ingest trễ hoặc sự cố | Trả thông tin về freshness/status, không khẳng định “service khỏe” |

`403` và `404` là lựa chọn riêng theo hệ thống; cần tránh endpoint phụ hoặc thông báo lỗi làm lộ sự tồn tại của service ngoài tenant.

### 8.2. Projection không được phụ thuộc frontend

Sai:

~~~text
Raw Log API returns:
  { "message": "...", "password": "...", "actorEmail": "..." }

Portal hides password with CSS.
CLI/SDK still receives all fields.
~~~

Đúng: backend xác thực, áp server-side field policy rồi mới serialize response. UI có thể ẩn thêm để giảm nhiễu, nhưng **ẩn ở giao diện không thay cho phân quyền**.

## 9. Query engine: chống scope escape, export và query injection

Một số backend cho phép ngôn ngữ query tự do, regex, aggregation hoặc join. Khi dùng query proxy cần kiểm soát cả **khả năng diễn đạt query**, không chỉ thêm một selector ở đầu chuỗi.

### 9.1. Pseudocode PEP

~~~text
function searchLogs(authenticatedSession, userQuery):
    actor = validateIdentity(authenticatedSession)

    requestedResource = parseAndResolveResource(userQuery.serviceId)
    requireTrustedCatalogMapping(requestedResource)
    validateTimeRangeAndLimit(userQuery)

    decision = policyDecisionPoint.evaluate(
        actor = actor,
        action = "logs.search",
        resource = requestedResource,
        environment = userQuery.environment,
        dataClass = "structured-application-log",
        incidentContext = validatedIncidentContext(userQuery.incidentId)
    )

    if decision != ALLOW_WITH_OBLIGATIONS:
        auditAccessAttempt(actor, requestedResource, "DENY", decision.reason)
        return forbiddenOrConcealedResponse()

    safeQuery = buildBackendQueryFromAllowlistedAST(
        requestedFilters = userQuery.filters,
        enforcedTenant = decision.scope.tenantId,
        enforcedServiceIds = decision.scope.catalogEntityIds,
        enforcedEnvironments = decision.scope.environments,
        maxLookback = decision.scope.maxLookbackHours,
        maxRows = decision.scope.maxRows
    )

    rawResults = queryAuthorizedBackend(safeQuery)
    allowedResults = applyServerSideProjection(
        rawResults,
        decision.projection,
        decision.restrictions
    )

    auditAccessAttempt(actor, requestedResource, "ALLOW", decision.policyVersion)
    return allowedResults
~~~

Đây là **pseudocode**, không phải mã triển khai. `buildBackendQueryFromAllowlistedAST` phải có parser và quy tắc compositional an toàn, tránh ghép một chuỗi query do user điều khiển vào một truy vấn có quyền cao rồi hy vọng regex filter cuối cùng luôn thắng.

### 9.2. Nếu backend không thể cưỡng chế scope với arbitrary queries

Không mở quyền “advanced raw query” cho tất cả user rồi trông chờ policy proxy lọc sau. Có thể chọn:

- Query builder với danh sách phép lọc, phép group và field được phép.
- Backend native tenant isolation/RBAC đáng tin; scope được ràng buộc từ identity.
- Chia index/data source theo tenant và sensitivity nếu cần.
- Cấp **read-only scoped token** có TTL và quyền phù hợp khi backend hỗ trợ.
- Chỉ cho operator có ủy quyền đặc biệt dùng truy vấn nâng cao, với audit và giới hạn.

Ngay cả phép `count()` hoặc `topk()` có thể lộ sự tồn tại, mức lưu lượng hoặc hành vi của resource không được phép; **aggregation không tự làm dữ liệu an toàn**.

### 9.3. SQL minh họa cho hệ thống log do IDP sở hữu

Nếu logs được lưu trong PostgreSQL, ranh giới tenant/service/env có thể được thực thi bằng **row-level security (RLS)** và các truy vấn có tham số:

~~~sql
CREATE TABLE diagnostic_log_entries (
    entry_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id         text NOT NULL,
    catalog_entity_id text NOT NULL,
    environment       text NOT NULL,
    event_time        timestamptz NOT NULL,
    severity          text NOT NULL,
    safe_message      text,
    safe_fields       jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX idx_diag_scope_time
ON diagnostic_log_entries (
    tenant_id, catalog_entity_id, environment, event_time DESC
);

ALTER TABLE diagnostic_log_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE diagnostic_log_entries FORCE ROW LEVEL SECURITY;

-- Chỉ minh họa thêm một lớp tenant isolation; không thay service/env authz.
CREATE POLICY diag_tenant_isolation
ON diagnostic_log_entries
USING (
    tenant_id = current_setting('app.verified_tenant_id', true)
);
~~~

**Cảnh báo:** PostgreSQL RLS không tự có được principal đáng tin. App phải đặt `app.verified_tenant_id` từ ngữ cảnh đã xác thực **trong transaction/connection được quản lý**, không cho user tùy ý chạy SQL trên cùng role rồi tự `SET` tenant. Role chủ bảng, superuser và role có `BYPASSRLS` cần được kiểm soát; `FORCE ROW LEVEL SECURITY` không áp dụng cho mọi role có đặc quyền vượt RLS. Service/env/field-level filtering vẫn cần thêm enforcement, permission và thử nghiệm; mẫu trên **không phải một chính sách RLS đủ dùng cho production**.

Một query ở tầng ứng dụng còn cần điều kiện scope đã quyết định:

~~~sql
SELECT entry_id, event_time, severity, safe_message, safe_fields
FROM diagnostic_log_entries
WHERE tenant_id = :verified_tenant_id
  AND catalog_entity_id = :authorized_service_id
  AND environment = :authorized_environment
  AND event_time >= :authorized_from
  AND event_time < :authorized_to
ORDER BY event_time DESC, entry_id DESC
LIMIT :authorized_limit;
~~~

`:authorized_*` phải đến từ policy-bound variables và parameterized query; không đưa raw user input vào string interpolation.

## 10. OpenTelemetry Collector: enrich metadata nhưng không tự là hệ thống phân quyền

OpenTelemetry Collector có thể nhận OTLP, gắn Kubernetes metadata, batch và export signals. Nó giúp chuẩn hóa dữ liệu nhưng **một processor gắn nhãn không tự bảo đảm RBAC/ABAC theo catalog**.

~~~yaml
# Khung minh họa cho Collector chạy trong môi trường có kiểm soát.
# Cần cấu hình xác thực nhận dữ liệu, service account RBAC và TLS thực tế.
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "0.0.0.0:4317"
      http:
        endpoint: "0.0.0.0:4318"

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  k8sattributes:
    auth_type: serviceAccount
    passthrough: false
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.deployment.name
  batch:
    timeout: 5s

exporters:
  otlp/telemetry_gateway:
    endpoint: "telemetry-gateway.platform.svc.cluster.local:4317"
    tls:
      insecure: false

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/telemetry_gateway]
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/telemetry_gateway]
~~~

**Đây không phải production configuration hoàn chỉnh.** `0.0.0.0` cần network policy/authentication; mTLS/workload identity và trusted tenant mapping phải có ở nơi phù hợp. `tls.insecure=false` **không đồng nghĩa** đủ xác thực hai chiều. Kết hợp `k8sattributes` với proxy/lớp gateway có thể làm **pod association theo IP** không chính xác; cần kiểm thử deployment architecture.

**Quan trọng:** pipeline `logs` tiếp nhận OTLP logs, **không tự đọc stdout của container**. Nếu application phát JSON ra stdout, node agent/receiver riêng cần thu thập và enrich. Không đồng thời ship cùng log qua stdout agent và OTLP trực tiếp mà không có kế hoạch dedup.

### 10.1. Cô lập dữ liệu ở gateway

Một gateway được quản lý nên:

1. Xác thực workload gửi dữ liệu, tìm tenant/service/environment từ nguồn tin cậy.
2. So sánh resource attrs được báo với mapping; mismatch phải bị chặn/quarantine/cảnh báo.
3. Áp input size/quota và rate limits theo service/tenant.
4. Giảm thiểu dữ liệu nhạy cảm bằng allowlist/sanitization ở nguồn và pipeline.
5. Định tuyến vào backend tenant và sensitivity class thích hợp.
6. Quan sát dropped/rejected records để phát hiện mất dữ liệu hoặc lỗi cấu hình.

Một log có thuộc tính `internal.platform.tenant.id=other-team` **không được route sang other-team** chỉ vì app đã tự viết như thế.

## 11. Field-level và content-level protection: không phải mọi log line đều an toàn

Ngay cả actor được phép xem logs của service cũng không nhất thiết được đọc **mọi trường**. Một raw access log có thể vô tình chứa `Authorization`, cookie, email hoặc request body.

### 11.1. Phương pháp bảo vệ nhiều lớp

| Lớp | Kiểm soát | Vì sao cần |
|---|---|---|
| **Trong ứng dụng** | Structured logging, allowlist fields, không log secrets/PII | Ngăn dữ liệu nguy hiểm từ nguồn |
| **Instrumentation** | Không ghi raw URL, SQL bind values, baggage nhạy cảm | Tránh lộ qua traces và attributes |
| **Collector/ingest** | Drop/mask fields theo policy, detect anomalies | Defense in depth, không sửa thay mọi lỗi ứng dụng |
| **Storage** | Tách sensitivity/tenant, encryption, retention | Giảm blast radius khi query/breach |
| **Query response** | Projection theo role/data class, row limit | Đưa đúng dữ liệu cần thiết tới người xem |
| **UI/export** | Không copy secret, không dùng shared cache | Tránh rò rỉ qua trình duyệt/ticket |
| **Audit/governance** | Theo dõi truy cập, phát hiện leak, quy trình containment | Có khả năng điều tra và khắc phục |

**Regex redaction không bảo đảm bắt được mọi secret.** Token có thể có định dạng lạ, credential nằm trong stack trace hoặc message tự do. Thiết kế đúng ưu tiên **không thu thập** dữ liệu không cần thiết, kèm kiểm tra schema và test leak.

### 11.2. Dữ liệu đã bị phát tán khó thu hồi hoàn toàn

Khi một token lọt vào log, việc sửa một log line trong ứng dụng **không làm token biến mất** khỏi backend, replicas, export, alert annotations hoặc ticket đã tạo. Quy trình response có thể gồm:

- Thu hồi/rotate credential và điều tra quyền đã bị lộ.
- Tìm các bản sao trong index/cache/export/backup theo khả năng hỗ trợ.
- Hạn chế truy cập dữ liệu liên quan trong thời gian xử lý.
- Xóa hoặc redact theo chính sách và khả năng kỹ thuật có kiểm chứng.
- Ghi nhận sự cố dữ liệu, tránh đưa giá trị secret vào ticket điều tra.

Retention và xóa phải theo nghĩa vụ nội bộ/pháp lý phù hợp; không tự hứa xóa hoàn toàn mọi bản sao nếu backend/backup không hỗ trợ.

### 11.3. Phạm vi xem bản redacted và raw

Ví dụ cùng một event:

~~~json
{
  "safeView": {
    "timestamp": "2026-12-01T09:12:10Z",
    "severity": "WARN",
    "message": "request_authentication_failed",
    "errorCode": "AUTH_REJECTED",
    "httpRoute": "/payments/{paymentId}",
    "traceId": "4c7a1d94a71b4b3097157ca6d946aa31"
  },
  "restrictedFields": {
    "clientAddress": "restricted",
    "requestHeaders": "not collected",
    "authContext": "restricted"
  }
}
~~~

Đây là **minh họa hai nhóm thông tin**, không phải đề nghị lưu toàn bộ `restrictedFields` trong cùng response. Trong triển khai, việc biết **một trường nhạy cảm có tồn tại hay không** cũng có thể cần được che; trường `not collected` chỉ dùng khi backend có bằng chứng không thu thập.

## 12. Traces đa dịch vụ: cùng trace ID không có nghĩa quyền xem mọi span

Distributed trace có thể đi từ service A đến B, C, D thuộc những nhóm hoặc tenant khác nhau:

~~~mermaid
flowchart LR
    A["billing-api / payments / production"] --> B["auth-service / identity / production"]
    A --> C["payments-db client span"]
    A --> D["notification-worker / messaging"]
    D --> E["external API or tenant boundary"]
~~~

Developer của `billing-api` có thể được quyền nhìn đường đi và **thời gian dependency** để debug, nhưng không nhất thiết được xem raw attributes, exception stack hoặc dữ liệu của `auth-service` và tenant khác.

### 12.1. Những chiến lược quyền xem trace

| Cách | Phù hợp khi | Điều phải kiểm tra |
|---|---|---|
| **Full trace khi actor có quyền mọi span** | Tổ chức có phạm vi chia sẻ rõ | Kiểm tra quyền tất cả service/tenant |
| **Partial trace / redacted spans** | Actor chỉ có quyền một phần | Không lộ span attributes, tên/tài nguyên nhạy cảm |
| **Dependency summary** | Cần latency/status nhưng không cần nội dung | Aggregation không làm lộ dữ liệu ngoài scope |
| **Deny whole trace** | Backend không thể cắt an toàn | Trả hướng escalation có quyền |
| **Sanitized cross-service context** | Có contract chia sẻ chẩn đoán giữa team | Định nghĩa metadata được phép, nguồn và lưu vết |

Một backend không hỗ trợ partial trace an toàn **không nên trả full trace rồi ẩn span bằng CSS**.

### 12.2. Baggage và trace context không là authorization

Header `traceparent` có thể được client ngoài hệ thống cung cấp; `baggage` có thể chứa thuộc tính tùy ý. Chúng hữu ích cho correlation/propagation, nhưng **không thể làm bằng chứng tenant, owner hay quyền đọc**.

- Kiểm tra định dạng/độ dài trace context.
- Không đặt token, email, customer ID nhạy cảm vào baggage.
- Ở trust boundary, kiểm soát propagation theo chính sách.
- Khi mở trace từ log, xác thực quyền service và từng phạm vi được backend hỗ trợ.
- Không dùng `traceId` làm metric label mặc định vì cardinality quá cao.

## 13. Chẩn đoán Kubernetes và runtime cần quyền riêng

`kubectl logs`, `kubectl describe`, `exec`, `port-forward`, ephemeral containers và heap profiling có mức rủi ro khác nhau. Kubernetes RBAC có resource/subresource verbs cụ thể; một số hành động gián tiếp có thể trở thành đặc quyền mạnh khi container chứa credentials.

### 13.1. Ma trận năng lực runtime

| Năng lực | Mức rủi ro tương đối | Guardrail gợi ý |
|---|---|---|
| Xem deployment/pod health metadata | Thấp đến trung bình | Scope namespace/resource, field filtering |
| Đọc log container đã lọc qua gateway | Trung bình | Service/env/time và RBAC query |
| Đọc raw pod logs trực tiếp | Cao hơn | Quyền resource/subresource riêng; hạn chế production |
| Đọc environment variables hoặc describe có secret refs | Cao hơn tùy dữ liệu | Ẩn fields, chặn raw credential exposure |
| Port-forward vào runtime/service | Cao | Có thể mở đường truy cập bypass network policy |
| `exec` vào container | Rất cao | Có thể đọc secret, tác động runtime, tạo side effects |
| Tạo ephemeral debug container | Rất cao | Image allowlist, admission, TTL, audit |
| Lấy heap/core dump | Rất cao | Ủy quyền riêng, encryption, strict retention/export |

Không đồng nhất `kubectl logs` và `kubectl exec`. **Phân quyền trên cổng quan sát không tự bảo vệ một Kubernetes API endpoint trực tiếp**; cần phối hợp RBAC cluster, admission policy, network access và quyền identity.

### 13.2. Self-service diagnostic session

Một IDP có thể cung cấp action `diagnostic.session.create`:

1. User chọn service, environment, resource và loại diagnostic trong portal.
2. Self-service API xác thực actor và kiểm tra chính sách tài nguyên.
3. Nếu production/sensitive, yêu cầu approval hoặc Just-in-Time (JIT) grant theo policy.
4. Session nhận TTL, command/tool allowlist, giới hạn CPU/memory/network khi cần.
5. Worker/agent thực thi bằng danh tính kỹ thuật phù hợp, không chuyển một admin token dài hạn cho user.
6. Output được phân loại/lọc, lưu tạm có mã hóa, log truy cập và thời hạn xóa.
7. Có session ID, audit actor, target, executor, kết quả và hành động cleanup.

Mô hình này **khác quyền đọc logs có sẵn**: nó tạo thêm hoạt động trong hệ thống và có thể gây tác động. Vì vậy, phải có guardrails trên **cả request workflow và runtime**.

## 14. Quyền tạm trong sự cố: Just-in-Time, escalation và break-glass

Trong incident, một developer có thể cần đọc production diagnostics dù bình thường chỉ có staging. Cấp permanent admin role vì một sự cố ngắn là không phù hợp nguyên tắc least privilege.

### 14.1. Just-in-Time access

Một grant tạm nên có:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `grantId` | `grant_4201` | ID theo dõi và thu hồi |
| `principalId` | `idp-user-204` | Người thực sự được cấp |
| `operation` | `logs.search` | Năng lực cụ thể |
| `resourceScope` | `svc_billing_01/production` | Không áp dụng cho mọi service |
| `dataClass` | `safe-production-logs` | Không mở raw heap dump |
| `purposeRef` | `incident/inc_1042` | Lý do và đối tượng xử lý |
| `approvedBy` / `policyDecision` | Approval record hoặc rule | Bằng chứng cấp quyền |
| `issuedAt`, `expiresAt` | Thời hạn UTC | Tự hết hiệu lực |
| `revokedAt` | Khi thu hồi sớm | Không tiếp tục dựa vào quyền cũ |
| `restrictions` | No export, last 2h, max rows | Giới hạn rủi ro |

Với quyền ngắn hạn, backend phải **kiểm tra grant hợp lệ tại thời điểm truy vấn**, không chỉ lúc portal tạo link. Token có TTL ngắn vẫn có thể tồn tại đến khi hết hạn; thiết kế yêu cầu thu hồi tức thời cần cơ chế introspection, revocation list hoặc backend state phù hợp.

### 14.2. Quy trình JIT minh họa

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant API as IDP Access API
    participant IAM as IAM/Policy/Approval
    participant Log as Authorized Log Query
    participant Audit as Access Audit

    Dev->>API: Xin quyền log production theo incident
    API->>IAM: Verify actor, tenant, service, role, purpose
    IAM-->>API: Require approval or constrained allow
    API-->>Dev: Pending/approved grantId + expiry
    Dev->>Log: Search logs with authenticated session
    Log->>IAM: Revalidate scope and active grant
    IAM-->>Log: Allow projection + time/row limits
    Log->>Audit: Record access and effective scope
    Log-->>Dev: Authorized log entries
~~~

Không phải mọi JIT request phải có con người duyệt; một policy có thể cho phép on-call đã xác minh tự nhận **quyền hẹp, có TTL và audit**, còn quyền đọc raw security events hoặc heap dump có thể cần phê duyệt độc lập.

### 14.3. Break-glass

**Break-glass** dành cho tình huống khẩn cấp mà quy trình thông thường không đáp ứng. Nó phải có căn cứ, người kích hoạt đã xác thực mạnh, scope/thời hạn ngắn, giám sát trực tiếp, audit chống sửa và review sau sử dụng.

Không biến break-glass thành nút “Bypass all policy” xuất hiện cho mọi developer. Nếu hệ thống IAM không khả dụng, quy trình dự phòng cần được thiết kế/diễn tập trước; không tự động bỏ guardrail chỉ vì `PDP unavailable`.

## 15. Export, download và support bundle cần đánh giá khác xem trên màn hình

Khả năng **search 100 dòng** không tương đương quyền **export 20 triệu dòng**. Một file tải về có thể rời khỏi chính sách retention, quyền và truy vết của backend.

### 15.1. Tách operation

| Operation | Rủi ro | Kiểm soát cần |
|---|---|---|
| `logs.search` | Đọc có giới hạn | Scope, projection, query budget |
| `logs.export` | Tạo bản sao có thể chia sẻ | Quyền riêng, max bytes, expiry, encryption, audit |
| `traces.read` | Đọc một trace | Per-service/span visibility |
| `traces.bulk-export` | Sao chép nhiều request flows | Quyền nâng cao và kiểm soát dữ liệu nhạy cảm |
| `diagnostic.bundle.create` | Tập hợp logs/config/profiles | Manifest nội dung, policy scan, approval/TTL |
| `diagnostic.dump.download` | Có thể chứa dữ liệu trong bộ nhớ | Quyền rất hạn chế, vùng lưu an toàn, retention |

### 15.2. Export có trách nhiệm

Một export job nên lưu: requester, lý do, data classes, service/tenant/env, time range, filters, projection, chính sách, người phê duyệt nếu có, checksum/artifact ID, TTL và audit download.

- Dùng artifact store có mã hóa và phân quyền, không gửi file trực tiếp vào chat rộng.
- Link tải nếu có phải **được bảo vệ**, thời hạn ngắn, và thiết kế để không lộ qua logs/referrer; URL có chữ ký vẫn là **capability nhạy cảm**.
- Không cho export job dùng quyền rộng hơn quyền đã được chấp thuận.
- Đặt max rows/bytes/time; pagination không được dùng để lách giới hạn export.
- Audit cả **lần tạo export** lẫn **lần truy cập tải**, trong phạm vi kỹ thuật cho phép.
- Có cơ chế thu hồi/expire và quy trình xử lý leak.

Một support bundle có thể vô tình gom Kubernetes Secrets, environment variables và config nhạy cảm. Cần **manifest allowlist**, không “zip toàn bộ namespace” làm mặc định.

## 16. Deep link từ service catalog phải giữ scope mà không cấp quyền

Catalog nên đưa người dùng đến đúng log search hoặc trace view sau deploy, nhưng **link là chỉ dẫn điều hướng**, không phải bằng chứng truy cập.

Ví dụ:

~~~text
https://idp.example.internal/services/svc_billing_01/observability
  ?environment=staging
  &view=logs
  &from=2026-12-01T08%3A30%3A00Z
  &to=2026-12-01T09%3A00%3A00Z
~~~

Server phải xác thực người xem, resolve catalog ID/tenant, kiểm tra quyền đọc loại dữ liệu và thời gian, sau đó mới chuyển tới backend/view được bảo vệ.

### 16.1. Portal, CLI và API cần cùng chính sách

| Kênh | Cách sử dụng | Không được làm |
|---|---|---|
| **Portal** | Nút “Xem logs”, timeline, trace deep link | Lấy raw logs rồi ẩn field chỉ bằng CSS |
| **CLI** | `idp logs search --service ... --environment ...` | Dùng platform admin token chung ngầm định |
| **API/SDK** | `GET /v1/observability/logs` với auth actor/workload | Tin role/tenant do client nhập |
| **Chat/on-call notification** | Link dashboard/log/runbook đã scoped | Đính raw log, token hoặc credential |
| **CI job** | Truy vấn test logs của run/service được cấp | Đọc toàn bộ production vì có service account |

Một người dùng có quyền xem staging từ CLI phải nhận cùng quyết định authorization nếu gọi API trực tiếp, khi **actor, action, scope và context tương đương**. Chênh lệch hợp pháp vẫn có thể xảy ra giữa workload identity và human user vì quyền khác nhau.

### 16.2. Nguy cơ cache/redirect

- `Cache-Control: no-store` thường phù hợp cho raw/sensitive diagnostics.
- Nếu dùng cache, phải key theo principal/tenant/resource/authorization/projection và revalidate chính sách; tránh shared cache lẫn user.
- Với ETag/`304 Not Modified`, authorization vẫn phải được kiểm tra trước response.
- Tránh open redirect, query token, URL chứa email/user ID hoặc data payload.
- Browser telemetry/session recording của portal không nên thu lại log content nhạy cảm.
- Clipboard/“Copy JSON” phải dùng dữ liệu đã lọc tại server.

## 17. Audit việc xem dữ liệu: ai đã tiếp cận, ở đâu và khi nào?

Khi có sự cố rò rỉ, tổ chức cần truy ngược ai đã đọc hoặc export dữ liệu. Nhưng bản thân **access audit không được trở thành một bản sao đầy đủ của dữ liệu nhạy cảm**.

Một event có thể có:

~~~json
{
  "eventId": "audit_diag_5201",
  "eventType": "DIAGNOSTIC_ACCESS",
  "occurredAt": "2026-12-01T09:42:00Z",
  "actor": {
    "principalId": "idp-user-204",
    "kind": "human",
    "identitySource": "corporate-idp"
  },
  "action": "logs.search",
  "resource": {
    "tenantId": "org-retail-01",
    "catalogEntityId": "svc_billing_01",
    "environment": "production",
    "dataClass": "structured-application-log"
  },
  "decision": "ALLOW_WITH_OBLIGATIONS",
  "policyVersion": "diag-access-v3",
  "purposeRef": "incident/inc_1042",
  "grantId": "grant_4201",
  "queryScope": {
    "lookbackMinutes": 60,
    "maxRows": 500,
    "projection": "safe-production-log-v2"
  },
  "resultCount": 74,
  "correlationId": "corr_diag_5201"
}
~~~

Các ID là giả định; `resultCount` có thể bị giới hạn/loại bỏ nếu ngay cả số lượng cũng nhạy cảm. Không ghi toàn bộ raw query chứa PII hoặc giá trị log được trả trong audit event.

### 17.1. Những gì cần theo dõi

- Access granted/denied cùng actor, scope, data class, operation và reason code.
- JIT grant requested/approved/revoked/expired.
- Export created/downloaded/expired và nơi lưu artifact.
- Live diagnostic session started/ended và các thao tác đáng ghi nhận.
- Policy evaluation errors, bất thường về volume, tìm kiếm quá rộng.
- Thay đổi role, catalog ownership, resource mapping và policy version.

**Không khẳng định chắc chắn đã thấy mọi hành vi đọc** nếu người dùng có đường truy cập trực tiếp tới storage hoặc credentials bị chia sẻ. Hệ thống phải loại bỏ các đường vòng hoặc nhận diện chúng là ngoại lệ có giám sát riêng.

### 17.2. Độ bền và retention

Audit truy cập nhạy cảm có thể cần retention dài hơn telemetry thường, lưu theo quy định nội bộ và cơ chế chống sửa phù hợp. Debug logs/traces có thể hết hạn sớm hơn; **không dùng sampling của traces làm sampling cho access audit**.

Không đưa audit chi tiết của investigator vào dashboard công khai cho tất cả nhân viên nếu điều đó tạo thêm dữ liệu cá nhân và lộ cuộc điều tra.

## 18. Tình huống incident: developer cần log production đúng phạm vi

Giả sử `billing-api` production có p95 latency tăng; on-call của team cần xác định nguyên nhân. Họ là owner hợp lệ nhưng chính sách không cho `logs.export` hoặc `heap.dump.create` mặc định.

### 18.1. Luồng xử lý minh họa

~~~text
09:00 Alert production latency SLO burn -> Payments on-call.
09:01 On-call mở service catalog; thấy đúng service/env/version.
09:02 Portal request GET logs theo serviceId + production + last 30m.
09:02 Backend xác thực actor, owner/on-call scope và data class.
09:02 Policy cho phép structured logs đã lọc, tối đa 500 dòng.
09:03 Developer lọc errorCode=DB_TIMEOUT, mở traceId tương ứng.
09:03 Trace viewer chỉ hiện spans/attributes trong phạm vi được phép.
09:04 Developer phát hiện DB pool wait tăng; chưa kết luận root cause.
09:05 Cần raw DB diagnostic: gửi JIT request có incidentId.
09:06 Approval/grant được cấp hẹp, TTL ngắn, audit truy cập.
09:08 Nhóm có thẩm quyền kiểm tra DB/worker, chọn remediation an toàn.
09:12 User-facing SLI/synthetic hồi phục, ghi evidence trong incident.
09:15 JIT grant hết hạn hoặc được thu hồi sau công việc.
~~~

Quyền ở `09:02` không mặc nhiên mở heap dump. Nếu trace chứa span của `auth-service` do đội khác quản lý, viewer phải bảo vệ dữ liệu phía đó theo policy; developer vẫn có thể xem **dependency timing/status được phép** để triage.

### 18.2. So sánh ba actor

| Actor | Yêu cầu | Kết quả hợp lý |
|---|---|---|
| Developer `billing-api` có quyền staging | Xem staging structured logs | Cho phép, projection an toàn |
| Cùng developer chưa trực production | Search production raw logs | Từ chối hoặc yêu cầu grant theo chính sách |
| On-call đã xác minh và có grant production | Search production logs trong 1 giờ | Cho phép có giới hạn, audit |
| Người thuộc tenant khác có trace ID | Xem trace production | Từ chối hoặc không tiết lộ resource |
| Platform operator không có mục đích điều tra service | Tải heap dump `billing-api` | Không mặc định cho phép |

Đó là **quyết định phụ thuộc ngữ cảnh**, không phải tiêu chí “on-call luôn xem được tất cả” hoặc “cùng công ty là cùng tenant”.

## 19. Cross-tenant, support và dữ liệu chia sẻ giữa dịch vụ

Trong tổ chức có shared services, một trace có thể đi qua `billing-api`, `auth-service`, gateway và một nền tảng thông báo dùng chung. Câu hỏi không chỉ là team nào **sở hữu log**, mà là team nào **được xem phần nào để debug dependency**.

### 19.1. Nguyên tắc chia sẻ an toàn

1. Shared service công bố **diagnostic contract**: latency, error class, request correlation ref nào có thể chia sẻ.
2. Raw logs/attributes nhạy cảm vẫn thuộc quyền kiểm soát của owner/tenant tương ứng.
3. Developer của caller được xem summary/span data đã lọc nếu policy cho phép.
4. Muốn xem sâu hơn thì yêu cầu quyền có scope/TTL/purpose rõ.
5. Không chuyển thông tin cross-tenant qua dashboard screenshot hoặc pasted raw logs.
6. Audit cả hành động chia sẻ và quyền điều tra tạm thời.

Một khả năng thay thế là Platform Team công bố **dependency health dashboard dùng chung**, không đòi tất cả team có quyền full log access của nhau.

### 19.2. Data residency và vị trí lưu

Nếu tổ chức có yêu cầu lưu dữ liệu theo khu vực pháp lý, tenant hoặc môi trường, routing log backend phải bảo đảm vùng lưu phù hợp. Kết quả truy vấn hoặc export qua region có thể bị hạn chế, ngay cả khi actor có role kỹ thuật.

Không được tự giả định rằng dữ liệu monitoring luôn có thể chuyển sang công cụ SaaS bất kỳ. Phải kiểm tra yêu cầu nội bộ, hợp đồng nhà cung cấp và chính sách dữ liệu trước khi tích hợp.

## 20. Threat model: các đường vượt quyền thường gặp

| Tình huống | Cơ chế rủi ro | Phòng ngừa và kiểm thử |
|---|---|---|
| **IDOR/BOLA**: thay `serviceId` trong URL | Đọc logs ngoài service scope | Backend object authorization ở mọi endpoint |
| **Tenant spoofing tại ingest** | Workload tự gửi tenant ID của người khác | Xác thực workload và trusted identity mapping |
| **Label-based scope bypass** | Query chứa OR/regex phá selector | AST/query builder và native backend isolation |
| **Raw query endpoint bỏ qua PEP** | Client gọi backend bằng token chung | Chặn direct endpoint, phân quyền backend |
| **Facet/count leak** | Actor xem thống kê của dữ liệu ngoài quyền | Enforce scope trước aggregation/autocomplete |
| **Cross-service trace leak** | Trace ID liên kết spans nhiều tenant | Partial/redacted trace hoặc deny whole trace |
| **Field leak trong free-text message** | Log chứa token/PII trong string | Data minimization, structured logs, leak detection |
| **Cache confusion** | Query giống nhau nhưng actor/role khác | Private cache hoặc no-store, reauthorization |
| **Cursor reuse** | Chuyển page token giữa người dùng | Bind cursor to scope/actor/policy/version, TTL |
| **JIT grant stale** | Quyền hết hạn nhưng cache vẫn cho phép | TTL ngắn, revocation/revalidation |
| **Export escalation** | Search limit nhỏ nhưng export không giới hạn | Quyền export riêng, size/TTL/approval |
| **Support bundle chứa secret** | Zip toàn bộ pod/env/config | Artifact allowlist, content scan, RBAC |
| **Notification chứa raw log** | Chat/email có audience rộng | Summary và links yêu cầu xác thực |
| **Runtime diagnostics quá quyền** | `exec`/port-forward đọc secrets | Kubernetes RBAC, admission, session audit |
| **Error message làm lộ sự tồn tại** | 403/404 khác biệt hoặc autocomplete | Consistent concealment theo policy |
| **PDP unavailable** | Service tạm cho phép mọi query | Fail closed; cached decisions chỉ theo policy an toàn |
| **Owner đổi nhưng quyền cũ còn** | Employee cũ vẫn đọc production | Refresh catalog/IAM, owner history riêng |
| **RUM/baggage chứa dữ liệu cá nhân** | Nhập user ID vào tracing context | Consent/data minimization, field allowlist |

**Không có một control duy nhất ngăn tất cả.** Ingest isolation, identity verification, query authorization, field filtering, audit và lifecycle quản trị phải phối hợp.

## 21. Đo chất lượng truy cập: bảo mật nhưng không cản trở debug hợp lệ

IDP cần đo cả **đúng quyền** và **trải nghiệm developer**. Nếu 90% người trực không thể mở log lúc incident, guardrail có thể đang khiến vấn đề nặng hơn; nếu mọi developer đều mở được production heap dump, hệ thống có lỗ hổng khác.

| Chỉ số | Câu hỏi |
|---|---|
| % log/trace queries có quyết định PEP/PDP và audit hợp lệ | Mọi đường đọc đều được bảo vệ? |
| % data ingested có verified tenant/service/env mapping | Telemetry có bị gắn nhãn sai? |
| Số lần query bị từ chối do cross-tenant/IDOR | Có hành vi vượt quyền hoặc UX sai scope? |
| Số mismatch giữa application attrs và trusted deployment | Có thể spoof/misconfig không? |
| Tỷ lệ token/secret giả xuất hiện trong ingest hoặc response | Redaction/data minimization hoạt động? |
| Thời gian từ alert tới lần đọc log hợp lệ đầu tiên | Người trực có tự chẩn đoán nhanh? |
| % JIT grants được thu hồi/hết hạn đúng thời điểm | Quyền tạm có bền vững về bảo mật? |
| Tỷ lệ runbook cần quyền không được cấp sẵn | Có đường escalation hợp lý? |
| Tỷ lệ query timeout, 429 và backend overload | Truy cập có ổn định/giới hạn chi phí? |
| % exports có owner, TTL, audit và artifact policy | Có kiểm soát bản sao dữ liệu? |
| Tỷ lệ trace partial/redacted được hiểu đúng | Người dùng có biết giới hạn khi điều tra? |
| Thời gian hoàn thành task tìm error code/trace | Trải nghiệm self-service có cải thiện? |

**Không dùng số denied queries đơn lẻ để đánh giá một cá nhân.** Chúng có thể là lỗi giao diện, quyền thay đổi hoặc hành vi nguy hiểm; cần điều tra theo ngữ cảnh và tôn trọng quyền riêng tư.

## 22. Kiểm thử bảo mật và chức năng từ đầu tới cuối

Chỉ kiểm tra portal ẩn nút log là chưa đủ. Hãy gọi **API trực tiếp, CLI, backend được bảo vệ, export và incident JIT flow**, trên nhiều actor/tenant/môi trường.

### 22.1. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi | Điểm xác minh |
|---|---|---|
| Developer thuộc owner team đọc staging logs | Được phép, dữ liệu đúng service/env | Server-side authorization và projection |
| Developer ngoài team mở cùng URL | Bị từ chối hoặc che existence | Không lộ log metadata |
| Hai tenant có cùng tên `billing-api` | Không lẫn bản ghi | Verified tenant + catalog ID |
| Người dùng sửa `environment=production` trong query | Không tự tăng quyền | Decision dựa requested object mới |
| User sửa `serviceId` sang service khác | Không lộ dữ liệu | BOLA/IDOR test |
| Thêm OR/regex vào raw query | Không thoát scope | Query parser/backend isolation |
| Query `count` hoặc autocomplete ngoài quyền | Không lộ resource existence | Scope trước aggregation |
| Pagination cursor dùng bởi actor khác | Bị từ chối | Cursor binding/TTL |
| Thêm `?debug=true` để lấy raw body | Vẫn bị policy chặn | Không có đường vòng |
| Service app tự khai tenant khác | Ingest bị chặn/quarantine/normalize an toàn | Trusted identity mapping |
| Collector thiếu K8s association | Cảnh báo metadata drift, không gắn sai owner | Pipeline monitoring |
| Viewer mở trace qua hai team | Chỉ thấy spans/summary được phép | Per-resource trace policy |
| Viewer mở trace của tenant khác | Bị chặn | Trace ID không làm capability |
| Log chứa token giả lập | Không xuất hiện ở response không được phép; có phát hiện leak | Kiểm thử dữ liệu trước/sau ingest |
| Trường message chứa PII giả | Áp content policy và xử lý đúng | Không dựa hoàn toàn vào regex |
| Export với quyền chỉ search | Từ chối | Separate permission |
| Export có quyền nhưng vượt byte/time limit | Bị giới hạn/cảnh báo | Max scope và audit |
| Link tải export hết hạn | Không còn truy cập | Artifact TTL/revocation |
| Portal/CLI/API cùng actor/scope | Quyết định tương đương | Policy parity |
| Role bị thu hồi khi portal còn mở | GET tiếp theo bị từ chối | Server reauthorization |
| Owner đổi sau grant | Quyền cập nhật theo policy và grant còn hiệu lực | Owner history vs current authz |
| JIT grant hết TTL | Không tiếp tục đọc production | Revocation/expiry |
| Incident JIT grant bị revoke sớm | Query mới bị chặn | Server grant validation |
| PDP tạm unavailable | Không chuyển sang default allow | Fail-closed test |
| Shared cache giữa hai actor | Không trả dữ liệu actor A cho B | Cache key/no-store |
| `304 Not Modified` sau khi mất quyền | Không bypass authz | Check before conditional response |
| CLI verbose/debug | Không in bearer token/raw secret | Output sanitation |
| Alert notification tới chat rộng | Chỉ summary/link an toàn | No raw logs/PII |
| `kubectl logs` trực tiếp bằng user yếu quyền | Không vượt gateway | K8s RBAC và API access |
| `exec`/heap dump khi chỉ có `logs.read` | Bị từ chối | Distinct privileged operations |
| Security audit log được đọc bằng service developer role | Bị từ chối | Separate data class |
| Synthetic smoke test có trace sampling | Không kết luận sai vì một trace thiếu | Test profile/collector verification |
| Data retention hết hạn | Không còn bản ghi theo policy, có lifecycle state | Storage/backup/export behavior |

### 22.2. Bài test với secret giả

Tạo một chuỗi nhận diện **giả**, ví dụ `FAKE_TOKEN_FOR_TEST_ONLY_9B2E`, đưa vào request test và xác minh rằng:

1. Structured logger không ghi trường nhạy cảm tại nguồn.
2. Tracing instrumentation không sao chép raw header/payload vào span.
3. Ingest pipeline không phát tán giá trị vào backend không đúng lớp.
4. Query theo role thấp không trả giá trị, kể cả trong `message`.
5. Alert annotations, CLI debug, browser analytics và export được kiểm tra.
6. Việc phát hiện leak tạo finding/incident bảo mật theo quy trình.

**Không dùng token thật làm test fixture.** Nếu cần kiểm tra một raw-log quarantine path, đảm bảo dữ liệu thử được tạo trong môi trường cô lập và có xóa theo policy.

## 23. Những lỗi thiết kế thường gặp

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| Chỉ ẩn link logs trong portal | API/curl vẫn lấy được | PEP ở backend và storage |
| Role `developer` xem mọi tenant logs | Lộ dữ liệu chéo | Tenant + catalog + env scope |
| Dùng `service.name` làm khóa quyền duy nhất | Trùng tên hoặc rename | Catalog ID ổn định, trusted mapping |
| Tin `tenantId` từ OTLP resource | Tenant spoofing | Authenticated workload mapping |
| Cho đọc raw logs vì đã có quyền dashboard | Quá quyền dữ liệu nhạy cảm | Data-class-level authorization |
| Cho export theo quyền `logs.search` | Sao chép hàng loạt | Permission riêng, artifact controls |
| Dùng regex làm biện pháp duy nhất bảo vệ secrets | Không bắt mọi secret | Data minimization và defense in depth |
| Trả full trace rồi ẩn spans frontend | Người xem vẫn nhận dữ liệu | Server-side partial/redacted trace |
| Dùng trace ID/correlation ID làm token | BOLA/leak | Authorization theo object/scope |
| Cache kết quả không tính quyền viewer | Tenant leak | No-store hoặc auth-aware cache |
| Token JIT còn hiệu lực sau incident không giới hạn | Privilege persistence | TTL, revoke, recheck |
| Không lưu access audit vì “chỉ đọc log” | Không truy được người xem/export | Audit riêng cho đọc nhạy cảm |
| Audit chứa nguyên query có PII | Audit tự thành nơi lộ dữ liệu | Metadata/query fingerprint tối thiểu |
| `kubectl exec` được coi tương đương `kubectl logs` | Đọc memory/secret, side effects | Phân quyền runtime riêng |
| Log query có filter `team=payments` từ client | Client thay filter để vượt scope | Server-bound enforced predicates |
| Query facet/count trước khi phân quyền | Information disclosure | Scope trước mọi aggregation |
| `PDP` lỗi thì allow để debug | Fail open | Fail closed, đường cấp quyền khẩn được kiểm soát |
| Service đổi owner nhưng quyền cũ không được rà | User cũ đọc prod | Revalidation và grant lifecycle |
| Link log trong incident chứa token | Capability leak qua chat/referrer | Authenticated URL không mang secret |
| Support bundle zip toàn namespace | Bí mật và config bị sao chép | Bundle manifest allowlist và review |

## 24. Checklist thiết kế access policy cho golden path

Trước khi công bố hành động “Tạo HTTP service”, “Tạo worker”, “Cấp database” hoặc “Tạo preview environment”, đội Platform Engineering nên xác nhận:

1. **Data classes:** phân biệt metrics, safe logs, raw logs, traces, security events, profiles, heap/core dumps và live diagnostics chưa?
2. **Resource scope:** tenant, catalog ID, môi trường, component, cluster và runtime mapping có nguồn đáng tin không?
3. **Principal:** human/workload identity từ IdP/IAM có được xác thực, có chống client khai role/tenant không?
4. **Authorization:** RBAC kết hợp ABAC/ownership, operation và thời hạn có được kiểm tra ở backend không?
5. **Trusted ingest:** Collector/gateway có mapping workload → tenant/service/env và xử lý metadata mâu thuẫn không?
6. **Backend enforcement:** query/search/facet/export/autocomplete/trace viewer có cùng ranh giới quyền không?
7. **Field protection:** logs/spans có allowlist, secret minimization, projection và leak tests không?
8. **Deep links:** URL từ catalog/alert có giữ scope mà không mang credential, có xác thực lại khi mở không?
9. **Production:** có quy trình JIT, approval khi cần, TTL, revoke và break-glass được audit không?
10. **Live diagnostics:** `exec`, port-forward, heap dump có operation/role/session riêng, không kế thừa quyền đọc log không?
11. **Query budget:** có limit rows/time/bytes, rate limit, data freshness và cache policy không?
12. **Export:** có quyền riêng, artifact store được bảo vệ, retention và download audit không?
13. **Cross-service traces:** có partial view/redaction hoặc deny khi không thể tách span an toàn không?
14. **Audit:** hành vi đọc/denied/export/temporary grants có lịch sử và không lưu raw secrets không?
15. **Lifecycle:** owner transfer, rename, tenant move và policy updates có revalidation/reconciliation không?
16. **Developer experience:** developer có thể tìm log đúng service/staging nhanh và hiểu cách xin quyền production khi thật sự cần không?
17. **Tests:** có kiểm thử multi-tenant, IDOR, query escape, leakage, stale grant, cross-tenant trace, cache và downtime PDP không?

### Bài tập thực hành: debug một sự cố trong môi trường đa nhóm

IDP có ba service:

- `billing-api` thuộc `team-payments`, chạy ở `staging` và `production`.
- `auth-service` thuộc `team-identity`, chia sẻ cho nhiều đội.
- `invoice-worker` thuộc `team-payments`, chạy job bất đồng bộ và gọi một dịch vụ của tenant khác.

Một developer của `team-payments` có quyền staging thường xuyên. Khi `billing-api` production xuất hiện lỗi, on-call tạo incident `inc_1042` và cần đọc logs/traces. Lập bảng **actor × operation × data class × service × environment × purpose × decision × obligations** cho các tình huống sau:

**A.** Developer xem structured staging logs của `billing-api` bằng portal và CLI. Quyền đọc phải tương đương nếu actor/context giống nhau; không trả raw credentials.

**B.** Developer không thuộc ca trực thử sửa URL thành production rồi truy vấn. Backend phải từ chối hoặc yêu cầu quyền tạm, không chỉ ẩn nút trên portal.

**C.** On-call có incident JIT grant 1 giờ xem production safe logs của `billing-api`. Họ mở một trace có spans từ `auth-service`; viewer chỉ trả dữ liệu được phép, không coi trace ID là quyền xem toàn bộ.

**D.** Một workload giả mạo `internal.platform.tenant.id` và `service.name` của nhóm khác khi gửi OTLP. Telemetry gateway cần đối chiếu mapping từ workload identity, chặn/quarantine hoặc chuẩn hóa có kiểm chứng.

**E.** Platform operator muốn tạo heap dump trong production. Việc này phải có **diagnostic operation riêng**, preconditions, phạm vi, TTL, artifact security, approval khi policy yêu cầu và audit; không dựa vào `logs.read`.

**F.** User biết link export log cũ nhưng grant đã bị revoke. Endpoint tải phải từ chối hoặc artifact phải hết hiệu lực; không dựa vào việc “link khó đoán”.

**G.** Collector ngừng gửi logs trong lúc incident. Portal cần hiển thị `telemetry unavailable/stale`, không diễn giải kết quả search rỗng là ứng dụng không còn lỗi.

Đầu ra bài tập cần có **kiến trúc ingest và query enforcement**, một **policy JSON/YAML** cho staging và production, quy trình **JIT grant**, một ví dụ **safe log API response**, và ít nhất mười kiểm thử **IDOR, multi-tenant, redaction, trace partial view, export, revocation, role change, backend outage và access audit**.

**Truy cập log và dữ liệu chẩn đoán đúng phạm vi là yếu tố để IDP thực sự tự phục vụ mà vẫn an toàn.** Khi nền tảng kết hợp danh tính tài nguyên đáng tin, RBAC/ABAC theo hành động và dữ liệu, field-level protection, quyền tạm có truy vết và backend enforcement cho mọi đường truy vấn, developer có thể chẩn đoán nhanh trong phần việc của mình mà không làm lộ dữ liệu của nhóm khác hoặc mở ra đặc quyền runtime không cần thiết.
