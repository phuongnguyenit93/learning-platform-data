# Liên kết tín hiệu quan sát với dịch vụ, chủ sở hữu và môi trường

Một Internal Developer Platform (IDP) tạo dịch vụ `billing-api` từ template chuẩn, triển khai lên `staging` và tự bật logs, metrics, distributed traces. Đội phát triển mở dashboard thấy độ trễ tăng, nhưng phát hiện một vấn đề: cả `billing-api` ở `dev` và `production` cùng xuất hiện trong một biểu đồ; alert không biết gửi cho đội nào; các logs chỉ có tên pod tạm thời, còn service catalog lưu owner bằng một định danh khác. Dữ liệu quan sát **có tồn tại**, nhưng chưa được gắn đúng với **dịch vụ, chủ sở hữu và môi trường**.

Với `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua **golden paths**. Service catalog mô tả dịch vụ, owner và tài nguyên; template cung cấp cấu hình mặc định; self-service API và policy kiểm soát các hành động; lớp observability phải giúp người dùng **tìm đúng tín hiệu thuộc đúng dịch vụ trong đúng bối cảnh**. Vì vậy, bài học thuộc chương **Quan sát ứng dụng** này tập trung vào một hợp đồng liên kết: **telemetry phát ra từ runtime → danh tính dịch vụ được quản lý → môi trường triển khai → owner có trách nhiệm → dashboard, alert, triage và chi phí**.

Các schema, lệnh, nhãn nội bộ và địa chỉ trong bài chỉ là **minh họa thiết kế**. Chúng cần được điều chỉnh theo stack OpenTelemetry, Kubernetes, backend và catalog đang dùng, không được hiểu là một cấu hình có thể triển khai nguyên xi.

## 1. Vấn đề cốt lõi: telemetry thiếu ngữ cảnh thì khó hành động

Logs cho biết sự kiện nào xảy ra; metrics cho biết quy mô và xu hướng; traces cho biết đường đi và độ trễ của một yêu cầu. Nhưng khi tín hiệu không có danh tính thống nhất, người vận hành không thể trả lời đáng tin:

- **Dịch vụ nào bị ảnh hưởng?** Là `billing-api` hay một background worker có tên gần giống?
- **Môi trường nào?** Production có lỗi hay chỉ preview environment của một pull request?
- **Ai sở hữu việc xử lý?** Platform Team, Payments Team hay đội vừa nhận chuyển giao service?
- **Tác động người dùng đến đâu?** Latency, lỗi và saturation đang xảy ra ở workload nào, trong namespace/cluster nào?
- **Làm sao mở dữ liệu liên quan?** Từ service catalog có nhảy đúng vào dashboard, logs và trace của service không?
- **Có thể tin metadata không?** Owner trong log được lấy từ catalog hay do ứng dụng tự gửi, có thể giả mạo?
- **Sau khi đổi chủ sở hữu thì sao?** Dữ liệu lịch sử nên được giải thích như thế nào?

| Thiếu liên kết | Có liên kết theo hợp đồng |
|---|---|
| Biểu đồ gộp `dev` và `production` | Truy vấn lọc đúng môi trường và service |
| Log chỉ ghi pod name, mất khi pod bị thay | Log có identity bền vững của service và ngữ cảnh workload |
| Tracing backend dùng `unknown_service` | Trace có `service.name`/namespace đúng từ golden path |
| Alert gửi kênh chung, không rõ người trực | Alert được đối chiếu owner/on-call hiện hành |
| Service rename làm dashboard biến mất | Catalog ID ổn định, có quy trình chuyển đổi tên/alias |
| Một người xem được log của tenant khác | Backend phân quyền theo tenant/object, không dựa vào nhãn tự khai |
| Không phân bổ được ingest cost | Telemetry có nguồn gắn service/team đáng tin hoặc join qua catalog |

**Nguyên tắc:** service catalog quản lý **ai sở hữu và vận hành**; telemetry mô tả **điều gì đã xảy ra**; hợp đồng liên kết cho phép kết hợp hai nguồn mà không coi log/metric attributes tự động là bằng chứng quyền.

## 2. Chọn một danh tính dịch vụ chuẩn (*canonical service identity*)

Tên hiển thị hữu ích nhưng dễ đổi: `billing-api` có thể được đổi thành `invoice-api`, hoặc một tên giống nhau được dùng ở hai namespace. Vì vậy nên phân biệt **identity bất biến** với **tên kỹ thuật dễ đọc**.

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| `catalogEntityId` | `svc_02ac9` | ID ổn định của dịch vụ trong catalog; không dựa hoàn toàn vào tên |
| `service.name` | `billing-api` | Tên hiển thị/kỹ thuật dùng trong OTel resource và truy vấn |
| `service.namespace` | `payments` | Nhóm không gian tên logic để giảm trùng tên |
| `deployment.environment.name` | `staging` | Môi trường phát sinh telemetry |
| `service.version` | `2.4.1` | Liên hệ release và thay đổi chất lượng |
| `clusterId` / `cluster.name` | `cluster-east-2` | Phân biệt các cluster/region khi cần |
| `tenantId` / `organizationId` | `org-retail-01` | Biên quản trị và phân quyền multi-tenant |
| `ownerTeamId` | `team-payments` | Đội chịu trách nhiệm; nguồn quản lý nằm ở catalog/directory |
| `workloadId` | `deployment/billing-api` | Phân biệt deployment, worker hoặc CronJob của service |

Các trường `catalogEntityId`, `ownerTeamId` và `tenantId` là **thuộc tính nghiệp vụ nội bộ minh họa**. Nếu đưa vào OpenTelemetry, hãy định nghĩa tên custom tránh xung đột (ví dụ `internal.catalog.entity.id`) và công bố schema. Không gọi chúng là semantic conventions chuẩn của OpenTelemetry.

### 2.1. Vì sao không lấy `service.name` làm khóa duy nhất?

Có thể có `payments/billing-api` ở `staging` và `production`. Cũng có thể cùng một tên `worker` xuất hiện trong nhiều team. Một khóa quan sát cần được hiểu trong **scope**, chẳng hạn:

~~~text
tenantId + catalogEntityId + environmentId + deploymentId
                    |
                    +-> Resource/OTel attributes
                    +-> backend query scope
                    +-> service catalog links
                    +-> owner/on-call resolution
~~~

**Catalog ID ổn định** nối các lần rename và nhiều deployment; **environment** và **deployment/cluster** phân biệt nơi phát sinh tín hiệu. Tùy nền tảng, có thể dùng `service.namespace + service.name + environment` làm khóa tìm kiếm, nhưng catalog ID/tenant scope vẫn cần để loại bỏ nhập nhằng và bảo vệ truy cập.

Không nên gộp toàn bộ thuộc tính vào một chuỗi tên như `production-payments-billing-api-v2-pod123` rồi gọi đó là `service.name`. Tên thay đổi theo pod hoặc version gây phân mảnh dashboard và che giấu lịch sử.

### 2.2. Service, component và deployment khác nhau

Một catalog entity `billing-api` có thể gồm HTTP API và background worker. Hai mô hình hợp lý:

1. **Một service logical với component attribute**: dùng khi API và worker có cùng lifecycle/SLO/owner, nhưng cần bảng lọc component.
2. **Hai service telemetry riêng cùng liên kết tới một system/catalog parent**: dùng khi API và worker vận hành, scaling và on-call khác nhau.

Không có lựa chọn chung cho mọi tổ chức; **phải định nghĩa quan hệ rõ ràng**. Nếu hai workload đều dùng `service.name=billing-api` nhưng có logic metrics khác, dashboard có thể gộp sai. Nếu tách thành `billing-api` và `billing-worker`, catalog cần biết cả hai thuộc cùng sản phẩm/service system nào.

## 3. Service catalog là nguồn quản trị, không phải bản sao của log

Catalog nên lưu thông tin đủ để trả lời: “Dịch vụ này thuộc nhóm nào, đang chạy ở đâu và khi nào có vấn đề phải liên hệ ai?”.

Một bản ghi minh họa:

~~~yaml
# Ví dụ dữ liệu catalog nội bộ, không phải schema của một sản phẩm cụ thể.
entity:
  id: svc_02ac9
  kind: service
  name: billing-api
  namespace: payments
  system: revenue
  lifecycle: production
  ownerTeamId: team-payments
  onCallPolicyRef: oncall://teams/payments-primary
  sourceRepoRef: repo://payments/billing-api
  runtimeProfiles:
    - type: http-api
      environment: staging
      clusterId: cluster-east-2
      workloadRef: k8s://payments-staging/deployment/billing-api
    - type: http-api
      environment: production
      clusterId: cluster-east-1
      workloadRef: k8s://payments-prod/deployment/billing-api
  observability:
    telemetryProfile: http-service-v2
    dashboardRef: dashboard://svc_02ac9
    logSearchRef: logs://svc_02ac9
    traceSearchRef: traces://svc_02ac9
~~~

Những `Ref` chỉ là tham chiếu logic minh họa. Một đường dẫn dashboard được tạo từ catalog **không phải bằng chứng rằng người mở có quyền đọc dữ liệu**. Backend observability vẫn phải kiểm tra quyền truy cập theo team, tenant, môi trường và độ nhạy.

### 3.1. Các quan hệ catalog nên rõ ràng

| Quan hệ | Ví dụ | Giá trị |
|---|---|---|
| `ownedBy` | `svc_02ac9 → team-payments` | Định tuyến alert và quyền quản trị |
| `runsIn` | `svc_02ac9 → staging/production` | Tạo view theo environment |
| `deployedAs` | Service → Deployment/StatefulSet/CronJob | Nối workload runtime với service |
| `dependsOn` | `billing-api → PostgreSQL/queue` | Điều tra dependency và blast radius |
| `providesApi` / `consumesApi` | Service → API khác | Truy vết phụ thuộc |
| `hasTelemetryProfile` | `svc_02ac9 → http-service-v2` | Kiểm tra việc áp dụng default |
| `hasRunbook` | Service → tài liệu xử lý sự cố | Người trực biết hành động nào cần làm |

Nếu catalog hỗ trợ nhiều owner (nghiệp vụ, vận hành, bảo mật), cần nói rõ **vai trò của từng owner**. Người chịu trách nhiệm phê duyệt chi phí không mặc nhiên là người trực xử lý latency production.

## 4. Metadata nào phải có trong logs, metrics và traces?

OpenTelemetry gắn các **resource attributes** với thực thể phát telemetry. Một tập hữu ích cho hầu hết service gồm:

| Thuộc tính OTel hoặc custom | Nguồn đề xuất | Đặc điểm |
|---|---|---|
| `service.name` | Template/deployment đã đối chiếu catalog | Tên dịch vụ nhất quán |
| `service.namespace` | Catalog/tenant namespace | Logic grouping |
| `service.version` | Build/release metadata đã xác minh | Hỗ trợ so sánh triển khai |
| `deployment.environment.name` | Deployment target được nền tảng cấp | Phân tách staging/production |
| `k8s.namespace.name` | Kubernetes metadata đáng tin | Runtime context |
| `k8s.deployment.name` / `k8s.pod.name` | Collector/agent gắn từ cluster | Drill-down cấp workload |
| `internal.catalog.entity.id` | Catalog ID do nền tảng cấp | Join metadata bền vững |
| `internal.platform.tenant.id` | Boundary được xác thực | Phân quyền/routing, không tin client khai |
| `internal.platform.component` | Registry của workload | Phân biệt API/worker |
| `internal.platform.owner.team.id` | Catalog resolution (khi cần) | Hiển thị/định tuyến; có thể đổi theo thời gian |

**Danh sách không phải yêu cầu phải copy mọi attribute vào mọi metric label.** Metadata ở resource, log body, span attribute và labels có cách dùng/chi phí khác nhau. Backend có thể dịch tên thuộc tính OTel sang label khác; cần kiểm tra ánh xạ của exporter/storage đang dùng.

### 4.1. Trường đáng tin và trường do ứng dụng cung cấp

- **Đáng tin hơn cho quyết định quản trị:** tenant ID do gateway/identity cấp, catalog ID do deployment pipeline chứng thực, namespace/cluster do orchestrator biết, owner từ catalog có kiểm soát.
- **Dữ liệu tham khảo:** tên service hoặc owner do ứng dụng tự gửi trong OTLP, annotation/label mà đội phát triển có thể sửa, HTTP baggage nhận từ Internet.

Không dùng `owner.team=payments` được gửi trong telemetry làm lý do **cấp quyền đọc** logs cho một người. Nếu dựa vào nhãn tự khai để quyết định bảo mật, một ứng dụng cấu hình sai hoặc bị chiếm có thể đẩy dữ liệu sang tenant khác.

### 4.2. Quan hệ môi trường cần nhất quán

Nhiều tổ chức có `dev`, `staging`, `production`, preview và sandbox. Hãy có **danh mục environment ID được quản lý**, thay vì để mỗi team gửi `prod`, `production`, `prd` theo sở thích.

Ví dụ mapping:

~~~yaml
environments:
  - id: dev
    displayName: Development
    tier: non-production
  - id: staging
    displayName: Staging
    tier: non-production
  - id: production
    displayName: Production
    tier: production
  - id: preview
    displayName: Preview
    tier: ephemeral
~~~

Nếu preview cần phân biệt từng pull request, giữ `environment=preview` như **một lớp môi trường**, còn `previewInstanceId` hoặc `deploymentId` là thuộc tính riêng. Không biến mỗi preview ID thành một giá trị môi trường mới nếu làm vỡ truy vấn/chi phí/cardinality.

## 5. Luồng liên kết: từ service catalog qua runtime đến hệ thống quan sát

~~~mermaid
flowchart TD
    A["Service catalog: ID, owner, environment policy"] --> B["Golden-path template + deployment pipeline"]
    B --> C["Inject verified resource attributes"]
    C --> D["Application emits logs / metrics / traces"]
    D --> E["Node agent / OpenTelemetry Collector"]
    E --> F["Normalize and enrich workload metadata"]
    F --> G["Logs / metrics / traces backends"]
    A --> H["Owner/on-call resolver and access policy"]
    G --> I["Catalog observability links / dashboards"]
    H --> I
    G --> J["Alerts with stable service identity"]
    H --> K["Route alert to current owner/on-call"]
    J --> K
    L["Reconciliation job"] --> A
    L --> G
    L --> F
~~~

Giải pháp vận hành cần ít nhất ba tuyến:

1. **Control plane:** catalog, IAM, service registry, deployment records, ownership/on-call và telemetry profile.
2. **Data plane:** application logs/metrics/traces, agent, Collector, exporter, backend.
3. **Query/operation plane:** dashboard, search, SLO, alert routing, runbook và kiểm tra chất lượng metadata.

**Không đưa API catalog vào đường xử lý nóng của từng request ứng dụng** chỉ để truy owner. Mapping nên được cung cấp qua deployment metadata, cache có TTL hoặc enrich tại ingest/query với cơ chế chịu lỗi. Nếu catalog tạm không khả dụng, service vẫn cần phát telemetry với identity đã được cấp; quá trình gắn owner/alert có thể retry hoặc phát cảnh báo missing metadata.

### 5.1. Một kiến trúc hợp lý cho self-service

Khi người dùng tạo service từ template:

1. API tạo `catalogEntityId`, xác định `ownerTeamId` và namespace.
2. Template nhận service identity được cấp; repository có instrumentation/bootstrap mặc định.
3. Pipeline build gắn `service.version`; pipeline deploy gắn môi trường và runtime mapping.
4. Workload nhận cấu hình OTel hợp lệ; agent/Collector lấy Kubernetes metadata và chuyển telemetry.
5. Backend có cách lọc theo `catalogEntityId` hoặc bộ khóa được chuẩn hóa.
6. Portal lấy owner/links từ catalog, tạo dashboard đúng service/environment.
7. Alert mang **stable service identity** để resolver định tuyến tới on-call hiện hành.
8. Reconciler tìm sai khác giữa catalog, deployment và telemetry thật.

Phần khó nhất là **bảo đảm metadata ở từng bước có cùng nguồn thẩm quyền**, không phải việc thêm một cột owner vào dashboard.

## 6. Sinh cấu hình qua golden path và deployment

Template có thể gắn các biến môi trường cho OTel SDK/agent. Ví dụ service đã được catalog và pipeline xác minh:

~~~yaml
# Trích đoạn Kubernetes Deployment minh họa; không phải manifest hoàn chỉnh.
containers:
  - name: billing-api
    image: registry.example.internal/billing-api:2.4.1
    env:
      - name: OTEL_SERVICE_NAME
        value: "billing-api"
      - name: OTEL_RESOURCE_ATTRIBUTES
        value: "service.namespace=payments,service.version=2.4.1,deployment.environment.name=staging,internal.catalog.entity.id=svc_02ac9,internal.platform.component=http-api"
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: "http/protobuf"
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: "http://127.0.0.1:4318"
      - name: OTEL_TRACES_EXPORTER
        value: "otlp"
      - name: OTEL_METRICS_EXPORTER
        value: "otlp"
~~~

`127.0.0.1:4318` chỉ đúng khi có **Collector sidecar trong cùng pod** hoặc endpoint local tương đương. Nếu runtime dùng Collector service trong cluster, phải cấu hình endpoint và authentication/routing thích hợp. Tên biến OTel và cách SDK đọc chúng phụ thuộc ngôn ngữ/phiên bản đã pin; template phải có integration test.

**Không đặt secret hay access token vào `OTEL_RESOURCE_ATTRIBUTES`.** Không đưa `ownerTeamId` vào biến môi trường tự do rồi coi đó là bằng chứng phân quyền; nếu sử dụng để hiển thị, cần xác minh bằng nguồn catalog hiện hành.

### 6.1. Admission/deployment guardrails

Pipeline nên kiểm tra:

- Catalog ID có tồn tại, thuộc đúng tenant/service và người deploy có quyền.
- Môi trường deploy được chọn từ danh mục hợp lệ, không nhận `production` chỉ vì một biến client.
- Tên service và namespace tuân quy ước, không xung đột với service đã đăng ký.
- Phiên bản image/release gắn được với commit hoặc artifact.
- Telemetry profile phù hợp workload type (HTTP, worker, batch, cron).
- Pod labels/annotations phục vụ enrichment được **policy kiểm soát**, không cho workload giả mạo identity của team khác.
- Tất cả env/namespace có đường tới telemetry Collector an toàn, không lộ token backend.

Một preflight chỉ giúp báo lỗi sớm; admission/deployment controller và backend vẫn phải thực thi guardrail.

## 7. Enrich metadata bằng Kubernetes và OpenTelemetry Collector

Ứng dụng không nhất thiết biết `k8s.pod.name`, node ID hay workload owner. Collector/agent có thể gắn metadata này từ nguồn orchestration đáng tin.

Ví dụ cấu hình rút gọn với `k8sattributes` processor và OTLP receiver:

~~~yaml
# Ví dụ ý tưởng cho OpenTelemetry Collector distribution có k8sattributes.
# Cần RBAC Kubernetes, version compatibility, network policy và exporter auth.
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
  k8sattributes:
    auth_type: serviceAccount
    passthrough: false
    extract:
      metadata:
        - k8s.namespace.name
        - k8s.pod.name
        - k8s.deployment.name
        - k8s.node.name
  batch:
    timeout: 5s

exporters:
  otlp/central:
    endpoint: "telemetry-gateway.platform.svc.cluster.local:4317"
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/central]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/central]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, batch]
      exporters: [otlp/central]
~~~

Đây **không phải cấu hình production hoàn chỉnh**: Collector lắng nghe trên `0.0.0.0` phải được bảo vệ bằng network policy và xác thực phù hợp; RBAC `k8sattributes` cần quyền đọc pod/namespace/metadata được giới hạn; exporter cần CA và xác thực với gateway. Nếu Collector nhận dữ liệu qua proxy/gateway, việc ghép pod theo IP nguồn có thể không chính xác: cần thiết kế **pod association** đáng tin theo mô hình triển khai và kiểm thử.

`k8sattributes` thêm metadata Kubernetes; nó **không tự biết owner nghiệp vụ trong service catalog**. Owner nên được resolve tại tầng quản lý hoặc join query/alert routing. Nếu cần copy metadata catalog vào telemetry, nên dùng ánh xạ được cấp từ nguồn đáng tin, không đọc tùy ý nhãn pod rồi coi là chủ sở hữu có thẩm quyền.

### 7.1. Logs từ stdout không tự xuất hiện trong OTLP logs

Một service ghi JSON vào `stdout/stderr` cần **node log agent hoặc receiver đọc container logs**. Pipeline `logs` ở ví dụ chỉ tiếp nhận OTLP logs; nó **không tự đọc stdout**. Nếu ứng dụng vừa gửi OTLP logs trực tiếp vừa được node agent thu lại cùng bản ghi, phải tránh duplicate ingestion.

### 7.2. Quy tắc ưu tiên khi metadata mâu thuẫn

Ví dụ ứng dụng phát `service.name=payment-api` nhưng deployment mapping chỉ ra catalog `svc_02ac9=billing-api`.

Một chiến lược an toàn là:

1. Giữ **raw reported value** trong khu vực diagnostic được kiểm soát nếu cần điều tra.
2. Gắn **verified service identity** từ nguồn admission/deployment cho indexing/authorization.
3. Ghi sự kiện `TELEMETRY_IDENTITY_MISMATCH` và cảnh báo người sở hữu template/deployment.
4. Không trộn data vào `payment-api` chỉ vì ứng dụng gửi nhãn đó.
5. Tránh tự động xóa toàn bộ telemetry nếu có thể **quarantine/routing theo identity đáng tin**, đồng thời không để dữ liệu rò giữa tenant.

Cơ chế cụ thể tùy mô hình backend, nhưng **thứ tự tin cậy** phải được công bố và kiểm thử. Không có một processor OTel nào tự giải quyết toàn bộ bài toán identity và quyền.

## 8. Liên kết logs: từ một sự kiện đến owner và môi trường

Một log có cấu trúc sau khi enrich có thể trông như:

~~~json
{
  "timestamp": "2026-12-01T09:25:30.100Z",
  "severity": "ERROR",
  "message": "database_query_timed_out",
  "error": {
    "code": "DB_TIMEOUT",
    "type": "TimeoutError"
  },
  "resource": {
    "service.name": "billing-api",
    "service.namespace": "payments",
    "deployment.environment.name": "staging",
    "service.version": "2.4.1",
    "internal.catalog.entity.id": "svc_02ac9",
    "k8s.namespace.name": "payments-staging",
    "k8s.pod.name": "billing-api-7d9f-abc"
  },
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31",
  "span_id": "e44f1dc403a1b2d3"
}
~~~

Schema này minh họa **dữ liệu đã được backend/Collector chuẩn hóa**; OpenTelemetry native log record không nhất thiết có object JSON `resource` theo đúng hình này.

### 8.1. Những truy vấn cần hỗ trợ

Một người dùng mở service catalog, chọn `billing-api` và `staging`. Log search nên lọc ít nhất:

~~~text
tenant = org-retail-01          # nếu backend dùng tenant scope riêng
catalog.entity.id = svc_02ac9
deployment.environment.name = staging
timestamp in [start, end]
severity >= WARN
~~~

Các field/query syntax là **khái niệm**, không thuộc một log backend cụ thể. Bước quan trọng là scope theo tenant/object được **server xác minh**, chứ không chỉ là URL có chuỗi query dễ thay.

### 8.2. Trace correlation mà không lộ dữ liệu nhạy cảm

- Log thêm `trace_id`/`span_id` khi có active context để nhảy sang trace tương ứng.
- Không thêm `userId` hoặc `fullRequestBody` chỉ để log “dễ tìm”; có thể tạo error code và correlation ID an toàn.
- Không dùng `trace_id` làm metric label.
- Client ngoài Internet có thể tự gửi `traceparent`; header trace **không cấp quyền** xem log/trace.
- Debug log và trace chi tiết phải chịu retention, redaction và phân quyền riêng.

Khi log thiếu trace ID (ví dụ startup task), log vẫn phải có service/environment; không mặc định log đó “vô chủ”.

## 9. Liên kết metrics: query đúng service, không bùng nổ cardinality

Metrics thường được truy vấn tổng hợp. Để dashboard đáng tin, cần chuẩn hóa service identity và environment ở resource/labels với quy tắc cardinality rõ ràng.

| Nhãn hoặc thuộc tính | Có nên dùng làm dimension mặc định? | Lý do |
|---|---|---|
| `service.name`, `service.namespace` | Có | Nhóm theo service |
| `deployment.environment.name` | Có | Phân biệt staging/production |
| `http.request.method`, route template, status class | Có, với allowlist | So sánh traffic/lỗi/latency |
| `internal.catalog.entity.id` | Có thể, nếu backend/chi phí cho phép | Nối đến catalog identity ổn định |
| `ownerTeamId` | Cân nhắc join ở query/alert | Owner thay đổi; label lặp hoặc gây churn |
| `service.version` | Có chọn lọc | Phân tích rollout, tăng series theo release |
| `pod.name` / pod UID | Chỉ dashboard cấp workload cần thiết | Số pod churn và cardinality |
| `requestId` / `traceId` / `userId` | **Không** làm nhãn metrics mặc định | Cardinality cao, nguy cơ lộ dữ liệu |
| Full URL, raw SQL, raw error message | **Không** | Không giới hạn giá trị và thường nhạy cảm |

### 9.1. Truy vấn ví dụ cho dashboard service

Sau khi exporter ánh xạ OpenTelemetry HTTP duration histogram sang một schema Prometheus-compatible, có thể có series minh họa `http_server_request_duration_seconds_bucket` và labels `service_name`, `deployment_environment_name`. Tên thực tế **phụ thuộc semantic convention, exporter và backend**, không phải tên bảo đảm tồn tại ở mọi cluster.

Ví dụ p95 trong 5 phút:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, deployment_environment_name) (
    rate(http_server_request_duration_seconds_bucket{
      service_name="billing-api",
      deployment_environment_name="staging"
    }[5m])
  )
)
~~~

Ví dụ rate request:

~~~promql
sum(
  rate(http_server_request_duration_seconds_count{
    service_name="billing-api",
    deployment_environment_name="staging"
  }[5m])
)
~~~

Các biểu thức giả định metrics classic histogram với `_bucket` và `_count` theo schema đã chọn. Nếu backend dùng native histogram hoặc tên/nhãn khác, query phải đổi tương ứng. Đặc biệt, một tên service không duy nhất giữa các tenant/namespace: trong hệ thống thật, **query phải thêm scope được backend xác thực**, chẳng hạn catalog entity ID/tenant hoặc một selector đáng tin khác.

### 9.2. Query owner ở thời điểm hiện tại hay tại thời điểm phát sinh?

Hai câu hỏi khác nhau:

- “**Ai đang chịu trách nhiệm xử lý alert ngay bây giờ?**” → dùng owner/on-call **hiện hành** từ catalog.
- “**Đội nào sở hữu service lúc sự cố xảy ra tháng trước?**” → cần lịch sử owner theo thời gian, không chỉ owner hiện tại.

Nếu đưa `ownerTeamId` vào metrics rồi owner đổi, metric series bị chia theo team cũ/mới. Điều đó có thể đúng cho một số báo cáo lịch sử nhưng gây khó cho dashboard service liên tục. Một giải pháp thường sạch hơn là metrics giữ **catalogEntityId** ổn định và query/alert/cost analytics **join với owner history** theo mục đích.

## 10. Liên kết distributed traces và dependency graph

Distributed tracing có thêm bài toán: một yêu cầu đi qua **nhiều dịch vụ và môi trường**. Mỗi span cần thể hiện đúng thực thể tạo span; không sao chép `service.name` của service đầu vào cho mọi downstream span.

~~~mermaid
flowchart LR
    A["billing-api / staging"] --> B["auth-service / staging"]
    A --> C["PostgreSQL / staging"]
    A --> D["billing-worker / staging"]
    D --> E["notification-api / staging"]
~~~

Mỗi service/worker có `service.name`, namespace và deployment environment của **chính nó**; trace ID liên kết các thao tác. Catalog dependency graph có thể được bổ sung bằng topology quan sát từ traces, nhưng một dependency chỉ xuất hiện trong traffic **không tự động chứng minh quan hệ sở hữu hay contract chính thức**.

### 10.1. Async traces và identity ổn định

Khi request HTTP tạo job và worker chạy sau nhiều phút:

~~~text
trace A (request handling)
  requestId = req_02ac9
  billing-api server span
  queue producer span
          |
          v message + trusted context
trace B (worker execution)
  span link / propagated context
  billing-worker consumer span
  database/client spans
~~~

Không cần duy trì một root span mở hàng giờ. Có thể liên kết trace mới bằng **span links** hoặc propagation theo library/queue, kèm `requestId`/`jobId` trong logs và audit để tìm lại khi trace cũ hết retention.

**Trace context không phải authorization context.** Downstream không được dùng baggage hoặc traceparent do client gửi để tự chọn tenant, owner hoặc quyền truy cập.

### 10.2. Từ trace sang catalog

Khi người dùng mở một trace:

1. Từng span thuộc service/resource nào?
2. Service nào nằm trong tenant và environment của người xem?
3. Ai là owner hiện tại cho dịch vụ bị chậm?
4. Có deployment hoặc config change nào gần thời điểm xảy ra vấn đề?
5. Từ span có mở trang catalog/runbook đúng quyền hay không?

Với trace liên quan tới nhiều tenant, một người dùng **không đương nhiên có quyền đọc tất cả spans**. Backend phải xử lý cross-tenant visibility theo policy, có thể redaction/partial trace hoặc chặn view; không coi cùng trace ID là giấy phép chia sẻ dữ liệu.

## 11. Chuyển owner, đổi tên service và thay đổi môi trường

Metadata có vòng đời. Nếu coi owner và tên là thuộc tính vĩnh viễn, dashboard và cảnh báo sẽ nhanh chóng bị sai khi tổ chức phát triển.

### 11.1. Đổi owner: giữ lịch sử, định tuyến theo hiện tại

Ví dụ:

~~~text
2026-11-01 đến 2026-11-30:
    svc_02ac9 ownedBy team-payments

Từ 2026-12-01:
    svc_02ac9 ownedBy team-revenue-platform
~~~

Nên giữ `catalogEntityId=svc_02ac9` xuyên chuyển giao. Resolver khi gửi alert ngày 01/12 dùng **owner/on-call hiện hành**; báo cáo sự cố ngày 20/11 có thể tra lịch sử `ownedBy` để biết team chịu trách nhiệm khi ấy.

Không viết lại tất cả logs/traces cũ thành team mới; việc đó làm sai audit lịch sử. Nếu backend lưu owner snapshot như telemetry attribute, phải phân biệt `ownerAtEventTime` với `currentOwner` ở view, và không dùng snapshot cũ để cấp quyền truy cập hiện tại.

### 11.2. Đổi tên service

Nếu `billing-api` đổi thành `invoice-api`:

- Catalog ID giữ nguyên, ghi tên mới và alias nếu chính sách cho phép.
- Release mới phát `service.name=invoice-api`; dữ liệu cũ còn `billing-api`.
- Dashboard theo **catalog ID** có thể tiếp tục tìm cả hai tên qua mapping/alias.
- Alert/SLO và lookup runbook cần migration kiểm soát, không đột ngột rơi vào trạng thái `No Data`.
- Không dùng một tên alias cho hai service không liên quan cùng lúc.

Một hệ thống backend không hỗ trợ catalog ID trực tiếp có thể dùng mapping phiên bản hóa và query selector nhiều tên; cần test để tránh gộp telemetry của service khác.

### 11.3. Chuyển workload giữa cluster/namespace

Khi app move từ `cluster-east-1` sang `cluster-east-2`, nếu service và environment vẫn như cũ, dashboard service-level vẫn cần liên tục; workload-level drill-down nên thể hiện cluster cũ/mới. Tránh coi namespace Kubernetes là **định danh nghiệp vụ duy nhất**, vì một service có thể triển khai nhiều cluster hoặc tên namespace được tái sử dụng.

### 11.4. Service chưa có owner hoặc owner bị xóa

Không tự gán toàn bộ `owner=platform` để cho dashboard “đầy đủ”. Đặt trạng thái **UNOWNED/OWNER_UNRESOLVED** hoặc danh sách lỗi metadata có người xử lý rõ, chặn một số hành động triển khai production theo policy, và cảnh báo catalog governance. Đường escalation dự phòng có thể do Platform Team vận hành, nhưng không được che giấu rằng owner gốc chưa hợp lệ.

## 12. Phân quyền: nhãn owner không phải giấy phép xem telemetry

Liên kết owner với service rất hữu ích cho alert và catalog, nhưng **authorization cần tách khỏi telemetry self-reported attributes**.

### 12.1. Quy tắc kiểm soát truy cập

- Xác thực người truy cập log/metric/trace backend hoặc API thông qua IdP.
- Kiểm tra tenant và quyền đọc đối với service/catalog entity, environment và loại dữ liệu.
- Phân biệt **được quản trị service** với **được xem logs chứa dữ liệu nhạy cảm**; production traces có thể hạn chế hơn dashboard metrics.
- Liên kết service ID và tenant ở ingest bằng nguồn đáng tin, không tin `team`/`tenantId` trong SDK payload.
- Portal chỉ tạo link có scope phù hợp; backend vẫn phân quyền khi mở hoặc truy vấn.
- Alert routing dùng catalog owner/on-call; không cho emitter tự chọn nhóm nhận secret-bearing alert.
- Audit việc truy cập/export dữ liệu quan sát nhạy cảm, giới hạn retention và áp dụng redaction thích hợp.

### 12.2. Ví dụ ma trận quyền

| Chủ thể | Dashboard metrics | Logs ứng dụng | Traces chi tiết | Thay đổi alert routing |
|---|---|---|---|---|
| Developer thuộc service team | Thường được theo policy | Theo môi trường và độ nhạy | Theo role/môi trường | Không mặc định |
| On-call của service | Được xem để xử lý | Được xem phần cần thiết | Được xem phần cần thiết | Theo quyền vận hành |
| Nhóm khác cùng tổ chức | Có thể xem dashboard chia sẻ | Không mặc định | Không mặc định | Không |
| Platform operator | Xem theo nhiệm vụ, có audit | Không tự động được xem mọi dữ liệu nhạy cảm | Theo phân quyền riêng | Theo vai trò quản lý |
| Actor ngoài tenant | Không | Không | Không | Không |

**Một user từng có quyền hôm qua không mặc nhiên còn quyền hôm nay** sau khi service đổi owner. Đồng thời, policy có thể cho phép người tham gia điều tra sự cố cũ tiếp tục xem một phần dữ liệu theo ủy quyền có thời hạn. Quy tắc này phải được xác định ở tầng access control, không suy từ metric label.

## 13. Dashboard, alert và runbook nên giải quyết đúng trách nhiệm

Một dashboard tạo theo tên pod chỉ hữu ích ngắn hạn. Một dashboard mở từ trang service nên có **bộ lọc mặc định theo catalog entity, environment và workload profile**.

### 13.1. Dashboard tối thiểu cho HTTP service

| Panel | Filter/aggregation gợi ý | Hành động |
|---|---|---|
| Request rate | Service/environment, có thể theo route | Xem lượng traffic |
| Error rate | HTTP 5xx/status class và route template | Tìm endpoint lỗi |
| p50/p95/p99 latency | Histogram đúng unit, chọn khoảng thời gian | Tìm request chậm |
| Saturation | CPU, memory, connection pool theo workload | Điều tra năng lực |
| Dependency duration/errors | Client spans/metrics theo dependency đã chuẩn hóa | Tìm upstream/downstream gây lỗi |
| Deployment annotations | Release/version và thời điểm deploy | Liên hệ regression |
| Logs/traces links | Đúng service/environment/time range | Drill-down từ triệu chứng |
| SLO/error budget | SLI được service team phê duyệt | Đánh giá ảnh hưởng người dùng |

Đối với worker/batch, cần queue age, job failure, retry, backlog, processing duration và freshness. **Không ép SLO HTTP latency lên background job** nếu người dùng thực sự quan tâm thời gian hoàn thành tác vụ.

### 13.2. Định tuyến alert theo catalog

Một alert nên mang các nhãn **ổn định, được xác minh** như:

~~~yaml
# Đối tượng alert nội bộ minh họa, không phải quy tắc Alertmanager hoàn chỉnh.
alert:
  name: HighServerErrorRate
  serviceId: svc_02ac9
  environment: production
  severity: page
  symptom: http_5xx_error_budget_burn
  ownerResolution: current-catalog-oncall
  runbookRef: docs://services/billing-api/operations
  dashboardRef: dashboard://svc_02ac9/production
~~~

Resolver dùng `serviceId + environment` tìm on-call thích hợp. Nếu service đổi owner, bản thân metric query không cần viết lại chỉ vì on-call mới. Với trường hợp owner resolution lỗi, có **fallback/escalation** rõ, không âm thầm bỏ alert hoặc gửi đại tới mọi team.

### 13.3. Không gắn “owner” vào mọi series chỉ vì alert routing

Đưa `ownerTeamId` vào mọi time series có thể làm tăng ingest/cardinality và làm chuỗi bị ngắt khi đổi team. Thay vào đó, **alert rule có thể gắn service ID**, rồi routing layer join catalog owner. Nếu backend bắt buộc dùng owner label, cần giới hạn các giá trị, định nghĩa nguồn đáng tin và có kế hoạch khi chuyển giao.

## 14. Chi phí telemetry cũng cần gắn đúng chủ thể

Khi nhiều đội dùng chung backend quan sát, **chi phí ingestion và retention** có thể là nguồn tranh chấp. Catalog identity giúp đo tiêu thụ theo service/team mà không phải nhìn một tổng chi phí của Platform Team.

| Dữ liệu | Đơn vị đo minh họa | Gắn trách nhiệm ra sao? |
|---|---|---|
| Logs ingest | Bytes/ngày, events/giây | Theo tenant + service ID/environment |
| Metrics | Active series, samples/giây, storage | Theo service/profile, có cardinality budget |
| Traces | Spans/giây, sampled bytes, retention | Theo service/cluster và sampling policy |
| Query tải cao | Query count/CPU hoặc backend units | Theo actor/tenant, dựa trên audit đáng tin |
| Collector resources | CPU/memory/egress | Theo pool, cluster hoặc cách phân bổ chung |

Không dùng `ownerTeam` do ứng dụng tự khai để quyết định billback. Tính toán nên dựa vào routing/identity đã được xác minh và lịch sử owner có hiệu lực.

### 14.1. Budget và kiểm soát tăng trưởng

- Catalog hoặc telemetry profile công bố ngân sách dữ liệu mặc định cho từng workload.
- Phát hiện service tăng cardinality vì thêm `customerId`, `requestId`, raw URL vào label.
- Cân nhắc sampling traces, log levels và metric aggregation theo môi trường/SLO.
- Quy định cơ chế cảnh báo trước khi throttle/drop; đừng để chi phí telemetry làm sập ứng dụng.
- Khi giới hạn telemetry, vẫn cần cảnh báo **mất khả năng quan sát** và không coi sampling/drop là thay thế cho audit bắt buộc.

**Tối ưu chi phí không đồng nghĩa xóa metadata service/env**: mất identity khiến dữ liệu rẻ hơn nhưng gần như không còn sử dụng được.

## 15. Phát hiện drift giữa catalog, deployment và telemetry

Một hợp đồng dù thiết kế tốt vẫn có thể hỏng khi service đổi tên, job chạy ở cluster mới hoặc template version cũ còn được dùng. IDP nên có **reconciliation** định kỳ và kiểm tra sau deploy.

### 15.1. Các phép so khớp cốt lõi

| Nguồn | Điều cần so với catalog | Khi lệch nên làm gì? |
|---|---|---|
| Deployment metadata | Catalog ID, tenant, service.name, environment, version | Chặn deploy hoặc cảnh báo theo policy |
| OTLP resource attributes | Service ID/name/namespace/env | Normalize/quarantine, không tin spoofed identity |
| Kubernetes metadata | Pod/namespace/deployment thực tế | Phát hiện workload chưa đăng ký |
| Logs index | Có tín hiệu và metadata đúng sau deploy | Điều tra collector/agent hoặc emitter |
| Metrics series | Có traffic/latency hoặc telemetry health dự kiến | Phân biệt thiếu traffic với thiếu ingest |
| Traces | `service.name` đúng, context nối được | Kiểm tra bootstrap/progagation |
| Alert rules | Service IDs hợp lệ, môi trường và owner/on-call resolution | Sửa routing trước khi phát sinh incident |
| Catalog links | Deep link mở đúng dữ liệu và phân quyền | Sửa mapping/query/permission |

### 15.2. Một vòng reconciliation thực tế

~~~text
for each active catalog service:
    expected = catalogIdentityAndDeploymentMap(service)
    actualDeployments = discoverTrustedRuntimeWorkloads(expected)
    actualTelemetry = queryAuthorizedTelemetryIndex(expected)

    if missingTrustedDeploymentIdentity:
        raiseFinding("UNREGISTERED_OR_UNMAPPED_WORKLOAD")

    if actualTelemetry.serviceId conflicts with expected.serviceId:
        quarantineOrCorrectThroughTrustedMapping()
        raiseFinding("TELEMETRY_IDENTITY_MISMATCH")

    if deployedRecently and syntheticProbeEmitted:
        verifyLogMetricTraceWithinDefinedWindow()

    currentOwner = resolveOwnerWithHistory(service)
    if currentOwner is missing or oncallRouteInvalid:
        raiseFinding("OWNER_OR_ONCALL_UNRESOLVED")

    publishFindingsToServiceCatalogAndPlatformDashboard()
~~~

Đây là **pseudocode**, không phải script triển khai. Nó không giải quyết hết sampling/retention: không tìm thấy một trace sau một request chưa chắc là lỗi nếu trace được sample; cần phép kiểm tra phù hợp profile test.

### 15.3. Xử lý thiếu telemetry mà không phá service

- **Không có logs:** kiểm tra stdout agent/OTLP logs pipeline, quyền và mapping service.
- **Không có metrics:** xác định service có traffic hay không; synthetic request và SDK export health.
- **Không có traces:** kiểm tra sampling, exporter, context propagation, attributes.
- **Metadata sai:** so sánh catalog và deployment; không chỉ sửa dashboard query để che vấn đề.
- **Không tìm owner:** đánh dấu cần remediation, đặt owner điều tra và cơ chế alert fallback.
- **Log/traces thuộc tenant khác:** coi là sự cố dữ liệu/cấu hình bảo mật, không đơn thuần là sai nhãn mỹ thuật.

## 16. Hợp đồng liên kết metadata dưới dạng cấu hình minh họa

Một telemetry profile của nền tảng có thể công bố danh sách trường bắt buộc và nguồn dữ liệu cho từng trường. Ví dụ:

~~~yaml
# Schema khái niệm phục vụ học tập, không phải config chạy trực tiếp.
telemetryIdentityProfile:
  id: service-identity-v2
  scope:
    catalogEntityKind: service
    allowedEnvironments: [dev, staging, production, preview]

  canonical:
    catalogEntityId:
      source: serviceCatalog
      immutable: true
      required: true
    tenantId:
      source: trustedAdmissionContext
      required: true
    serviceName:
      otelAttribute: service.name
      source: catalogName
      required: true
    serviceNamespace:
      otelAttribute: service.namespace
      source: catalogNamespace
      required: true
    environment:
      otelAttribute: deployment.environment.name
      source: deploymentTarget
      required: true
    serviceVersion:
      otelAttribute: service.version
      source: verifiedBuildArtifact
    ownerTeamId:
      source: serviceCatalog
      storage: queryTimeOwnerResolution
    clusterId:
      source: orchestrator

  validation:
    rejectCrossTenantSpoofing: true
    resourceIdentityConflict: quarantine-and-alert
    requireCatalogLink: true
    postDeployTelemetrySmokeTest: true
    metadataDriftDetection: true

  metrics:
    requiredDimensions:
      - verifiedServiceIdentity
      - environment
    allowedDimensions:
      - method
      - routeTemplate
      - statusClass
      - releaseVersion
    forbiddenDimensions:
      - userId
      - requestId
      - traceId
      - rawUrl

  ownership:
    alertRouting: currentOnCallFromCatalog
    historicalReporting: ownerHistoryAtEventTime
    unresolvedFallback: platformTriageQueue

  access:
    enforceTenantIsolationAtBackend: true
    useTrustedServiceMapping: true
    allowCrossTeamSharingOnlyByPolicy: true
~~~

Cấu hình phân biệt **nguồn tên resource**, **nguồn quyền và owner**, **label được phép ở metrics** và **cách xử lý khi metadata sai**. Nó không thay thế RBAC của backend; `rejectCrossTenantSpoofing` chỉ có giá trị nếu triển khai được tại gateway/Collector/ingest theo dữ liệu đáng tin.

### 16.1. Hợp đồng cho golden-path template

Template tạo service mới cần bảo đảm:

1. Có catalog entity ID được cấp, không phải người dùng tự đặt ID bất kỳ.
2. Service name/namespace/environment lấy từ context deployment có kiểm chứng.
3. Logs, metrics, traces có resource identity nhất quán.
4. Runtime metadata bổ sung qua Collector/agent an toàn.
5. Dashboard và link search được tạo với scope mặc định đúng.
6. Owner/on-call resolution hoạt động, có fallback nếu thiếu.
7. Đổi tên, chuyển owner và đổi cluster không làm mất lịch sử hoặc lẫn tenant.
8. Có contract tests và telemetry smoke test sau deploy.

## 17. Kiểm thử liên kết tín hiệu end-to-end

Một service có OpenTelemetry SDK chưa chắc đã được liên kết đúng. **Kiểm thử phải truy vấn dữ liệu sau khi ingest**, từ góc nhìn actor có quyền và không có quyền.

| Tình huống | Kết quả mong đợi | Điều cần kiểm chứng |
|---|---|---|
| Tạo service mới từ template | Có catalog ID, owner và môi trường hợp lệ | Catalog record và manifest |
| Deploy service staging | Resource attributes đúng `service.name`, env, version | Query backend logs/metrics/traces |
| Deploy cùng service lên production | Hai môi trường không lẫn | Query filter đúng |
| Tạo log lỗi và synthetic HTTP request | Log/metric/trace gắn cùng service identity | Drill-down theo trace ID |
| Worker cùng service nhưng workload khác | Phân biệt đúng component/job | Dashboard phù hợp profile |
| Hai tenant dùng cùng `service.name` | Không trộn dữ liệu | Scope backend và phân quyền |
| Ứng dụng gửi giả `tenantId` khác | Bị chặn/quarantine hoặc normalize theo identity đáng tin | Ingest trust boundary |
| Pod đổi tên sau rollout | Service-level dashboard vẫn liên tục | Resource service ID không đổi |
| Service đổi owner | Alert mới tới owner hiện hành | Owner resolver và audit lịch sử |
| Service đổi tên | Dashboard/log search còn truy được dữ liệu cũ | Catalog alias/mapping có version |
| Move cluster | View service vẫn hiện cả cluster theo scope hợp lệ | Mapped cluster attributes |
| Kubernetes enrichment thiếu RBAC | Có lỗi/cảnh báo cho pipeline | Không âm thầm gắn sai pod |
| Collector qua proxy làm pod association sai | Phát hiện identity mismatch | Association method được kiểm thử |
| Thêm `requestId` vào metric label | Contract test từ chối | Cardinality budget giữ nguyên |
| Trace không được sampling giữ lại | Không kết luận mất service | Kiểm tra SDK/exporter và profile sampling |
| Log chứa credential giả | Không xuất hiện trong telemetry được lưu | Secret leak test qua pipeline |
| User ngoài team mở dashboard link | Bị từ chối đúng scope | Backend authorization |
| Owner bị xóa khỏi catalog | Có finding và alert fallback | Không âm thầm gán owner bất kỳ |
| Alert gắn nhầm service ID | Chặn/lỗi cấu hình và audit | Routing theo service ID đã xác minh |
| Mất kết nối catalog tạm thời | Data plane vẫn phát telemetry | Cache/retry/báo thiếu owner phù hợp |
| Event metadata update đến muộn | Không làm owner/alias lùi phiên bản | Version và reconciliation |
| Preview environment hết TTL | Telemetry retention và resource TTL độc lập | Không xóa nhầm tài nguyên/log |

### 17.1. Test fixture nên giữ tính an toàn

- Sử dụng catalog service và workload thử nghiệm, không cần credentials thật.
- Phát synthetic request/log với **error code giả**, không có PII.
- Kiểm tra đúng tenant/service/env ID ở backend sau ingest.
- Khi kiểm tra tracing, điều chỉnh sampling profile trong test hoặc kiểm tra đường export đáng tin; không yêu cầu mọi request production đều có trace.
- Khi test quyền, dùng tối thiểu hai actor/team hoặc tenant khác nhau.
- Với test rename/ownership, tạo sự kiện thay đổi có thời điểm cụ thể và kiểm tra cả truy vấn hiện tại lẫn lịch sử.

## 18. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ gắn `pod.name`, không có service identity | Pod thay làm mất lịch sử service | Catalog ID + resource attributes |
| Gộp mọi `billing-api` ở mọi môi trường | SLO và dashboard sai | Filter environment/tenant |
| Tự đặt `ownerTeam` trong ứng dụng và dùng để cấp quyền | Có thể spoofing/cross-tenant data leak | Owner/tenant từ nguồn đáng tin |
| Dùng `service.name` làm unique key toàn tổ chức | Trùng tên giữa namespace/team | ID bất biến + scope |
| Đổi owner là viết lại log lịch sử | Sai audit và điều tra sự cố | Owner history và query-time join |
| Đổi tên service khiến dashboard mất dữ liệu | Đứt chuỗi telemetry | Alias/migration theo catalog ID |
| Mọi metric đều có pod UID, trace ID, user ID | Cardinality và chi phí lớn | Label allowlist theo tín hiệu |
| Nhận OTel attributes nhưng không gắn vào log stdout | Log search không biết service | Node agent/Collector enrich |
| Collector qua proxy gắn sai pod | Metadata nhầm service | Association method đáng tin |
| Tạo link dashboard rồi coi link là quyền | Rò dữ liệu giữa team | Backend authz, không dùng URL secret |
| Alert gửi theo team label do client tự khai | Sai người nhận, dễ bị thao túng | Join catalog owner/on-call |
| Service chưa có owner tự gán Platform Team | Che nợ quản trị | Finding + fallback minh bạch |
| Sampling trace thấp rồi kết luận không có request | Điều tra sai | Kết hợp metrics/logs, hiểu sampling |
| Cho mọi team query full logs của tenant | Lộ PII/secret | Field-/object-level authorization |
| Chỉ kiểm tra file config mà không kiểm tra ingest | Có metadata trên giấy nhưng thiếu dữ liệu | Post-deploy E2E validation |
| Không đo chi phí theo service | Ingest tăng, không biết ai gây | Identity mapping + budgets |
| Dùng telemetry tự khai để cập nhật catalog owner | Metadata governance bị thao túng | Catalog là nguồn thẩm quyền |
| Không cảnh báo metadata drift | Dashboard âm thầm sai theo thời gian | Reconciler và quality metrics |

## 19. Đo trải nghiệm nhà phát triển và chất lượng metadata

Để IDP thực sự là sản phẩm nội bộ, cần đo xem khả năng liên kết giúp người dùng **tìm tín hiệu và xử lý sự cố** nhanh hơn hay không.

| Chỉ số | Câu hỏi |
|---|---|
| % active services có catalog identity hợp lệ trong telemetry | Có service nào thiếu danh tính? |
| % service/environment có logs, metrics và traces theo profile | Mặc định có hoạt động sau deploy? |
| % telemetry records có service/env mapping tin cậy | Có bao nhiêu dữ liệu “unknown service”? |
| Số mismatch giữa deployment và telemetry | Template/collector có drift? |
| % alert phân giải được owner/on-call | Có bao nhiêu cảnh báo bị bỏ rơi? |
| Thời gian từ alert đến xác định owner | Có giảm thời gian điều phối incident? |
| % catalog dashboard links mở đúng view và có quyền | Người dùng tự tìm dữ liệu được không? |
| Số vụ data leakage/cross-tenant mapping | Trust boundary có an toàn? |
| Ingest cost/cardinality theo service/profile | Chi phí có nằm trong budget? |
| Thời gian tìm log/trace từ service catalog | Developer experience có cải thiện? |
| % service rename/owner transfer không làm hỏng dashboard | Metadata lifecycle có ổn định? |

Không dùng chỉ số “100% có owner label” thay cho kiểm tra thực chất. Label có thể hiện diện nhưng **sai nguồn, sai team hoặc hết hiệu lực**. Chất lượng phải bao gồm **độ chính xác, nguồn gốc, độ mới và quyền truy cập**.

### Bài tập thực hành: liên kết preview environment với catalog

Một golden path tạo **preview environment cho pull request** gồm HTTP API, background worker và database dùng dữ liệu giả. Mỗi preview có TTL 48 giờ. Service gốc `billing-api` thuộc `team-payments`, chạy cả `staging` và `preview`.

Hãy giải quyết năm tình huống:

**A. Hai pull request tạo hai preview:** cùng `service.name=billing-api` và `environment=preview`. Thiết kế thêm `previewInstanceId`/deployment identifier cho drill-down, nhưng **không biến mỗi preview ID thành metric label bắt buộc trên mọi series**. Giữ catalog service ID chung nếu đó là một logical service, hoặc tạo instance catalog entity riêng nếu sản phẩm yêu cầu ownership/lifecycle riêng.

**B. Dịch vụ đổi owner trong khi preview còn sống:** routing alert dùng owner hiện hành, còn báo cáo lịch sử cần thời điểm chuyển giao. Không sửa log cũ thành team mới.

**C. Ứng dụng gửi `ownerTeam=other-team` trong OTel resource:** không cập nhật catalog hoặc quyền đọc theo field này; đối chiếu context triển khai và phát finding identity mismatch.

**D. Một user ngoài team có URL tới trace:** observability backend phải từ chối hoặc lọc theo chính sách tenant/service. Trace ID không phải access token.

**E. Collector không gắn Kubernetes metadata cho worker:** logs của worker vẫn phải có service/environment logic từ template; nền tảng tìm nguyên nhân enrichment (RBAC, association), không tự gán nhầm owner.

Hãy viết một bảng **catalog field → runtime metadata → OTel attribute → backend query key → quyền xem → owner resolution**, tạo một telemetry identity profile và tối thiểu mười kiểm thử chứng minh từ service catalog có thể mở đúng dashboard/log/trace của **đúng dịch vụ, đúng môi trường và đúng chủ thể được phép**.

**Liên kết logs, metrics và traces với dịch vụ, chủ sở hữu và môi trường là phần kết nối giữa data plane quan sát và control plane của IDP.** Khi có danh tính service ổn định, metadata nguồn tin cậy, chính sách phân quyền tách biệt, owner history và đối soát tự động, lập trình viên tìm được đúng dữ liệu để tự chẩn đoán; Platform Team cũng có thể định tuyến cảnh báo, kiểm soát chi phí và vận hành golden paths một cách nhất quán.
