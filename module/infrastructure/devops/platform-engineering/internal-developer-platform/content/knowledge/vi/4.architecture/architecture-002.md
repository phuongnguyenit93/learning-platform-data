# Phân biệt mặt phẳng điều khiển nền tảng với nơi ứng dụng thực thi

## 1. Vì sao phải phân biệt hai mặt phẳng?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn (*golden paths*). Để IDP hoạt động như một sản phẩm nội bộ đáng tin cậy, cần phân biệt hai phần có trách nhiệm và nhịp hoạt động khác nhau:

- **Mặt phẳng điều khiển nền tảng (*platform control plane*)**: nhận ý định từ lập trình viên, xác minh quyền và chính sách, lập kế hoạch thay đổi, điều phối việc cấp phát và theo dõi trạng thái mong muốn.
- **Nơi ứng dụng thực thi (*application runtime*, thường bao gồm *data plane* hoặc *workload plane*)**: chạy tiến trình của ứng dụng, tiếp nhận lưu lượng người dùng, đọc/ghi dữ liệu nghiệp vụ và sử dụng những tài nguyên đã được cấp.

Hãy tưởng tượng nhóm phát triển chọn template để tạo `orders-api`, cấp một PostgreSQL instance và triển khai lên `staging`. Lúc đó IDP cần nhận yêu cầu, tạo repository, chuẩn bị cấu hình, kiểm tra policy, yêu cầu Kubernetes/cloud cấp tài nguyên và xác nhận kết quả. Sau khi triển khai, một khách hàng gửi `GET /orders/123`; request ấy đi qua ingress/load balancer đến ứng dụng và cơ sở dữ liệu. **Không cần đi qua portal hay API tự phục vụ của IDP** cho mỗi lần khách hàng truy cập.

Phân biệt này quyết định cách đặt ranh giới bảo mật, thiết kế API, lựa chọn điểm giám sát, xử lý sự cố và đặt mục tiêu độ tin cậy. Nếu nhầm lẫn, đội nền tảng dễ đưa các thành phần quản trị vào đường xử lý lưu lượng khách hàng hoặc cho rằng portal hoạt động bình thường thì ứng dụng cũng phải khỏe mạnh.

> **Phạm vi thuật ngữ:** Trong bài này, “control plane” luôn được ghi rõ **platform control plane** khi nói về IDP. Kubernetes, cloud, service mesh và các hệ thống khác cũng có control plane riêng. “Nơi ứng dụng thực thi” là cách gọi rộng; “data plane” chính xác hơn khi nói về xử lý request, packet, thông điệp và dữ liệu của ứng dụng. Một job build hoặc job migration có thể là công việc thực thi do nền tảng điều phối nhưng không nhất thiết là data plane phục vụ người dùng cuối.

## 2. Hai mặt phẳng trả lời hai nhóm câu hỏi khác nhau

Platform control plane trả lời: **Ai được yêu cầu thay đổi gì, thay đổi ấy nên diễn ra thế nào, tiến độ ra sao và có tuân thủ chính sách không?**

Application runtime trả lời: **Ứng dụng có chạy, phục vụ yêu cầu đúng, kết nối được các phụ thuộc và đáp ứng chất lượng dịch vụ không?**

| Khía cạnh | Platform control plane | Application runtime / data plane |
| --- | --- | --- |
| Đối tượng phục vụ trực tiếp | Lập trình viên, nhóm sản phẩm, platform engineer, công cụ tự động | Khách hàng, hệ thống gọi API, consumer của message queue |
| Hoạt động chính | Tạo dịch vụ, yêu cầu môi trường, phê duyệt, triển khai, cập nhật cấu hình, thu hồi tài nguyên | Xử lý HTTP/gRPC request, background job, message, dữ liệu nghiệp vụ |
| Kiểu đầu vào | Ý định tự phục vụ, template, policy, desired state, thao tác vận hành | Request/response nghiệp vụ, event, stream, query |
| Thành phần tiêu biểu | Developer portal, service catalog, template registry, self-service API, workflow engine, policy engine, GitOps/controller | Load balancer, ingress, application pod/VM, runtime process, cache, database, queue consumer |
| Nhịp hoạt động | Theo event thay đổi và các chu kỳ reconcile; thường bất đồng bộ | Liên tục, theo lưu lượng; thường nhạy với độ trễ từng request |
| Trạng thái phải lưu | Operation, desired spec, version, owner, policy decision, resource binding, audit | Dữ liệu nghiệp vụ, session, message, runtime health, trạng thái tài nguyên |
| Thành công được hiểu là | Yêu cầu được áp dụng đúng chính sách; tài nguyên đạt điều kiện hoàn tất đã định | Giao dịch/request thành công, đúng kết quả và trong SLO nghiệp vụ |
| Cách đo | Provisioning lead time, action success rate, queue lag, số bước cần hỗ trợ | Availability, request latency, error rate, throughput, data correctness |
| Lỗi điển hình | Workflow kẹt, policy từ chối, quota thiếu, credentials cấp phát hết hạn | 5xx, độ trễ tăng, crash loop, mất kết nối database, message backlog |
| Quyền truy cập | Quyền quản lý metadata/cấu hình và quyền cấp phát có giới hạn | Quyền runtime tối thiểu để ứng dụng truy cập phụ thuộc |

Về kiến trúc, đây là **ranh giới trách nhiệm logic**, không bắt buộc là hai mạng, hai cluster hay hai nhóm server vật lý. Platform controller có thể được cài trong một cluster đang chạy workload; chức năng của nó vẫn thuộc mặt phẳng điều khiển. Ngược lại, một ứng dụng có thể chạy ở nhiều cloud hoặc cluster mà không cần mang theo portal của IDP.

## 3. Xác định thành phần nào thuộc mặt phẳng nào

### 3.1. Bên trong platform control plane

Một IDP điển hình có thể tổ chức các năng lực điều khiển như sau:

1. **Developer portal / CLI / IDE integration:** giúp khám phá service catalog, tìm template, yêu cầu hành động tự phục vụ và xem trạng thái. Chúng là các kênh truy cập vào control plane.
2. **Service catalog:** chứa metadata về service, owner, repository, tài liệu, liên kết môi trường, dependencies và trạng thái vòng đời. Catalog là bản đồ khám phá chứ không thay thế kiểm tra runtime thực tế.
3. **Template registry và golden paths:** quy định cách tạo dịch vụ/môi trường theo cấu hình chuẩn, phiên bản template, input schema và các bước cần thực thi.
4. **Self-service API:** xác thực danh tính, phân quyền, kiểm tra dữ liệu, áp policy, lưu operation và cung cấp giao diện ổn định cho mọi client.
5. **Workflow/orchestration engine:** theo dõi các bước dài, chờ phê duyệt, xử lý retry/timeout, ghi checkpoint và phối hợp nhiều hệ thống cung cấp tài nguyên.
6. **Resource adapters/controllers:** gọi API cloud, Git, CI/CD, Terraform/OpenTofu, Kubernetes hoặc hệ thống bí mật để áp dụng thay đổi; quan sát trạng thái thực.
7. **Audit, policy và operation state:** lưu đủ bằng chứng người yêu cầu, ai duyệt, policy nào áp dụng, điều gì thực sự được gửi và trạng thái cuối.

Một triển khai nhỏ có thể gom nhiều chức năng trong một backend có các module rõ ràng. Tách thành microservice chỉ nên làm khi khối lượng công việc, quyền sở hữu, mức cô lập lỗi hoặc nhu cầu triển khai độc lập yêu cầu.

### 3.2. Bên trong nơi ứng dụng thực thi

Môi trường chạy ứng dụng thường bao gồm:

- **Compute:** pod/container, VM, serverless function hoặc job thực thi logic ứng dụng.
- **Đường lưu lượng:** DNS, load balancer, ingress, gateway, service mesh proxy và mạng giữa các workload.
- **Phụ thuộc dữ liệu:** database, cache, object storage, message broker và các dịch vụ downstream.
- **Runtime identity và configuration:** danh tính workload, secret reference, cấu hình đã được phân phối phù hợp.
- **Cơ chế bảo đảm vận hành:** health check, autoscaling tại runtime, circuit breaker, retry nghiệp vụ, telemetry và backup/restore phù hợp.

Nơi thực thi không nhất thiết nằm trong cùng cluster với IDP. Chẳng hạn, control plane có thể quản lý cả ứng dụng Kubernetes ở hai vùng và một managed database; traffic nghiệp vụ vẫn đi trực tiếp đến các runtime tương ứng.

### 3.3. Những thành phần nằm gần ranh giới

| Thành phần | Phân loại theo *vai trò đang thực hiện* | Cách hiểu chính xác |
| --- | --- | --- |
| Kubernetes API server, scheduler, controller manager | **Kubernetes control plane** | Điều khiển trạng thái workload trong cluster; không đồng nghĩa toàn bộ platform control plane của IDP |
| Kubernetes kubelet / container runtime trên worker node | **Workload execution** và agent quản lý node | Chạy container, giám sát trạng thái local; có thể hoạt động ở mức nhất định khi API server gián đoạn |
| GitOps controller | **Controller/reconciler** | Đọc desired state từ Git, áp vào cluster; có thể được cài ngay trong cluster chứa ứng dụng |
| Service mesh control plane | **Control plane của mesh** | Phân phối route/certificate/policy; proxy chuyển lưu lượng thuộc data plane của mesh |
| CI/CD runner | **Execution worker cho tác vụ build/deploy** | Thực thi lệnh do workflow yêu cầu, nhưng không mặc nhiên là data plane phục vụ khách hàng |
| Terraform/OpenTofu runner | **Execution worker cho cấp phát** | Chạy kế hoạch hạ tầng, quản lý state và gọi API cloud; là một phần đường thực thi của control plane IDP |
| Cloud resource management API | **Control plane API của cloud** | Tạo/sửa/xóa instance, database, mạng; khác endpoint đọc/ghi dữ liệu của dịch vụ cloud |
| Database service | **Phần data plane của ứng dụng** khi xử lý query | Thao tác tạo instance/backup/scale qua management API lại là công việc điều khiển |
| Monitoring agent | **Thu thập/quan sát** | Chuyển telemetry về hệ thống giám sát; không biến tất cả monitoring thành nơi ứng dụng thực thi |

**Phân loại dựa vào chức năng, không dựa vào tên sản phẩm hay vị trí máy chủ.** Đây là điểm cốt lõi khi trao đổi kiến trúc IDP với nhóm SRE và nhóm phát triển.

## 4. Hai con đường kiến trúc: thay đổi hạ tầng và phục vụ lưu lượng

### 4.1. Sơ đồ tổng quan

```mermaid
flowchart TB
    subgraph CP["Platform control plane của IDP"]
        Dev["Lập trình viên"] --> Portal["Portal / CLI"]
        Portal --> API["Self-service API + authz + policy"]
        Catalog["Service catalog & templates"] <--> API
        API --> State["Operation store / desired state"]
        State --> WF["Workflow engine / queue"]
        WF --> Adapter["Resource adapters / GitOps config"]
    end

    subgraph PlatformTarget["Nền tảng đích"]
        Adapter --> CAPI["Cloud / Kubernetes management API"]
        Adapter --> Git["Git configuration / deployment pipeline"]
        Git --> Reconcile["GitOps / resource controller"]
        CAPI --> Resources["Resource thực tế"]
        Reconcile --> Resources
    end

    subgraph Runtime["Application runtime / data plane"]
        Client["Khách hàng / hệ thống khác"] --> LB["Load balancer / ingress"]
        LB --> App["orders-api replicas"]
        App --> DB["PostgreSQL / cache"]
        Resources -. "Cấp hoặc cấu hình" .-> App
        Resources -. "Cấp hoặc cấu hình" .-> DB
    end

    App -. "Health & metrics" .-> Obs["Observability"]
    DB -. "Health & metrics" .-> Obs
    Obs -. "Observed state" .-> State
```

Các mũi tên nét liền thể hiện đường yêu cầu và tác vụ điều khiển; đường lưu lượng khách hàng nằm trong khu vực runtime. Các mũi tên quan sát diễn tả phản hồi bất đồng bộ. Sơ đồ mang tính logic: có thể hiện thực bằng queue, API polling, event, controller hoặc kết hợp.

### 4.2. Luồng A: lập trình viên tạo dịch vụ

Ví dụ nhóm `fulfillment` muốn tạo `orders-api` ở `staging`:

1. **Developer portal:** lập trình viên chọn template `java-web-api`, chỉ định owner team, môi trường và database profile; giao diện kiểm tra input cơ bản.
2. **Self-service API:** xác thực người yêu cầu, kiểm tra team ownership, quota, policy và input schema; ghi một operation có ID và phiên bản template.
3. **Orchestrator:** lấy operation từ queue, tạo repository, chuẩn bị namespace, workload identity, cấu hình GitOps và database theo thứ tự phụ thuộc.
4. **Resource providers:** gọi các management API hoặc tạo pull request cấu hình. Mỗi bước lưu external resource ID để tránh tạo trùng nếu retry.
5. **Observer/reconciler:** kiểm tra deployment, database và endpoint đã đạt điều kiện sẵn sàng theo định nghĩa của golden path.
6. **Control plane:** cập nhật operation, resource bindings, catalog và trả liên kết đến dashboard, repository, môi trường cho lập trình viên.

Luồng này thường kéo dài từ vài giây đến nhiều phút tùy action, nên phù hợp với API **bất đồng bộ**, idempotency và giao diện theo dõi tiến trình.

Ví dụ hợp đồng API mang tính minh họa:

```http
POST /v1/services HTTP/1.1
Authorization: Bearer <developer-token>
Content-Type: application/json
Idempotency-Key: fulfillment-orders-api-staging-v1

{
  "name": "orders-api",
  "ownerTeam": "fulfillment",
  "templateId": "java-web-api",
  "templateVersion": "3.0.0",
  "environment": "staging",
  "databaseProfile": "postgres-small"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-5821
Content-Type: application/json

{
  "operationId": "op-5821",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-5821"
}
```

**`202 Accepted` có nghĩa yêu cầu đã được ghi nhận, chưa có nghĩa dịch vụ đã Ready.** API và worker phải làm rõ khi nào operation được coi là `SUCCEEDED`: sau khi manifest được tạo, sau khi pipeline hoàn tất, hay sau khi ứng dụng thực sự vượt qua readiness check. Định nghĩa này phải được công bố cho người sử dụng.

### 4.3. Luồng B: khách hàng gọi ứng dụng

Khi `orders-api` đã chạy, một khách hàng truy cập:

```mermaid
sequenceDiagram
    actor Customer as Khách hàng
    participant Edge as DNS / Load balancer
    participant App as orders-api
    participant Database as PostgreSQL

    Customer->>Edge: GET /orders/123
    Edge->>App: Chuyển request
    App->>Database: SELECT theo quyền của ứng dụng
    Database-->>App: Dữ liệu đơn hàng
    App-->>Edge: 200 OK + response
    Edge-->>Customer: Kết quả
```

Đường request này **không gọi service catalog, không chạy golden path và không cần hỏi workflow engine** để xử lý từng giao dịch. IDP chỉ gián tiếp hỗ trợ bằng cách đã tạo và cấu hình đúng workload. Việc triển khai mới hoặc đổi capacity có thể làm control plane hoạt động trở lại, nhưng đó là thay đổi quản trị, không phải xử lý từng request nghiệp vụ.

> **Lưu ý về dependency:** Một ứng dụng có thể sử dụng dịch vụ dùng chung do nhóm platform vận hành như API gateway, identity provider, secret manager hoặc service mesh. Những phụ thuộc runtime đó vẫn có thể ảnh hưởng đến request nếu bị lỗi. Ranh giới đúng cần dựa vào đường gọi thực tế, không suy luận rằng mọi dịch vụ mang nhãn “platform” đều nằm ngoài đường xử lý.

## 5. Desired state và observed state: chiếc cầu giữa hai mặt phẳng

IDP thường lưu **trạng thái mong muốn** (*desired state*): dịch vụ nào cần tồn tại, version nào được triển khai, tài nguyên và giới hạn ra sao. Các controller và adapter quan sát **trạng thái thực tế** (*observed state*) ở Kubernetes/cloud/GitOps rồi cố gắng đưa nó về gần desired state.

Ví dụ một ý định logic, **không phải một CRD có sẵn**:

```yaml
# Minh họa đặc tả nội bộ do API lưu và workflow xử lý
apiVersion: idp.example.internal/v1
kind: ServiceRequest
metadata:
  name: orders-api-staging
spec:
  service: orders-api
  ownerTeam: fulfillment
  environment: staging
  runtime:
    image: registry.example.internal/orders-api:1.4.2
    replicas: 2
  database:
    profile: postgres-small
  policyProfile: standard-staging
```

Controller có thể quan sát các kết quả tương ứng:

```yaml
# Minh họa projection trạng thái, không phải output chuẩn của Kubernetes
operationId: op-5821
phase: WAITING_FOR_READY
desiredRevision: rev-17
observedRevision: rev-17
conditions:
  - type: NamespaceReady
    status: "True"
  - type: DatabaseReady
    status: "True"
  - type: WorkloadReady
    status: "False"
    reason: ReadinessProbeFailed
resources:
  namespace: fulfillment-staging
  deployment: orders-api
  databaseRef: db-6b1
```

Ở thời điểm này, **API có thể đã áp dụng mọi thay đổi cấu hình nhưng ứng dụng vẫn chưa sẵn sàng**. Nếu UI chỉ đọc “job deploy đã chạy thành công”, nó dễ báo sai. Cần hiển thị rõ *configuration applied*, *resource provisioned* và *application ready* tùy mục tiêu của action.

### 5.1. Vòng lặp reconciliation

```mermaid
flowchart LR
    Desired["Desired state / version"] --> Compare{"Có khác observed state?"}
    Observe["Quan sát trạng thái thực"] --> Compare
    Compare -->|"Không"| Healthy["Ghi nhận điều kiện đạt"]
    Compare -->|"Có"| Plan["Kiểm tra policy và lập hành động hợp lệ"]
    Plan --> Apply["Gọi provider / apply manifest"]
    Apply --> Backoff["Đợi thay đổi hoặc sự kiện"]
    Backoff --> Observe
    Compare -->|"Lỗi không thể tự khắc phục"| Alert["Ghi lỗi / yêu cầu can thiệp"]
```

Vòng lặp này cần được thiết kế với các quy tắc:

- **Idempotency:** cùng desired state được xử lý lại không tạo bản sao tài nguyên. Dùng tên/ID ổn định và truy vấn thực tế khi không chắc lần gọi trước đã thành công.
- **Durability:** giữ operation/checkpoint trong kho bền vững; worker restart không khiến cả chuỗi bắt đầu lại một cách mù quáng.
- **Backoff và timeout:** không polling liên tục, không retry vô hạn trước lỗi policy hoặc lỗi dữ liệu không hợp lệ.
- **Quyền sở hữu trường cấu hình:** xác định GitOps, Terraform, Kubernetes controller và người vận hành được thay đổi thuộc tính nào để tránh các controller liên tục ghi đè nhau.
- **Eventual consistency:** trạng thái báo từ provider, catalog và UI có thể đến khác thời điểm. Trình bày thời điểm quan sát và trạng thái đang xử lý.
- **Drift detection:** nhận biết thay đổi thủ công hoặc thay đổi ngoài luồng; xác định khi nào tự sửa, tạo cảnh báo hoặc yêu cầu phê duyệt.

### 5.2. Control plane ra lệnh, runtime cung cấp bằng chứng

Không được coi **thành công của một lệnh điều khiển** là **thành công của workload**. Chẳng hạn, cloud API trả về ID của database mới có thể chỉ có nghĩa đã bắt đầu cấp phát. Kubernetes Deployment được tạo không chứng minh mọi pod khỏe, và một pod Ready không chứng minh chuỗi giao dịch nghiệp vụ đầy đủ đã hoạt động.

Nên đặt *completion criteria* theo cấp độ:

| Mức xác nhận | Ví dụ bằng chứng | Phù hợp với action nào? |
| --- | --- | --- |
| Request accepted | Operation được ghi vào store | API tiếp nhận tác vụ |
| Configuration accepted | PR merge hoặc manifest được API chấp nhận | Yêu cầu cập nhật cấu hình |
| Resource provisioned | Database/namespace/endpoint tồn tại với ID ổn định | Yêu cầu cấp tài nguyên |
| Runtime ready | Readiness checks và điều kiện phụ thuộc đạt | Golden path tuyên bố môi trường sẵn sàng |
| Business healthy | Synthetic transaction và SLO nghiệp vụ đạt | Xác nhận chất lượng sau triển khai, nếu được định nghĩa trong action |

Một IDP không nhất thiết phải đợi mọi cấp độ trong tất cả workflow. Điều cần thiết là **không gộp các cấp độ lại thành một nhãn thành công mơ hồ**.

## 6. Phân biệt platform control plane với Kubernetes control plane

Hai tên gọi này dễ bị đánh đồng khi ứng dụng chạy trên Kubernetes.

- **Platform control plane của IDP** quan tâm “team nào được tạo service gì, theo template và chính sách nào, ai duyệt, trạng thái yêu cầu và trải nghiệm developer ra sao?”.
- **Kubernetes control plane** gồm các thành phần như `kube-apiserver`, `etcd`, `kube-scheduler`, `kube-controller-manager`; nó quản lý trạng thái đối tượng và lên lịch workload trong một cluster.
- **Kubernetes worker nodes** chạy kubelet, container runtime, pod ứng dụng; chúng là nơi tiến trình ứng dụng tiêu thụ CPU/memory và nhận lưu lượng.
- **GitOps/IDP controller** có thể gửi desired state qua Kubernetes API hoặc đồng bộ từ Git. Nó không thay Kubernetes scheduler và không cần nằm trên đường HTTP request đến pod.

Ví dụ tạo deployment:

```text
Developer
   |
   v
IDP portal + API --- policy / template / operation
   |
   v
Workflow + GitOps change  (điều khiển theo sản phẩm nội bộ)
   |
   v
GitOps controller --> Kubernetes API server (điều khiển theo cluster)
   |                         |
   |                         v
   |                    Scheduler / controllers
   |                         |
   v                         v
Desired manifests        Worker nodes / pods
                              |
                              v
                    Traffic nghiệp vụ đến ứng dụng
```

Nếu IDP được triển khai **ngay trên Kubernetes**, các pod của portal và orchestrator cũng là workload chạy trên cluster theo góc nhìn Kubernetes. Nhưng về **vai trò trong kiến trúc IDP**, chúng vẫn là thành phần control plane của sản phẩm nền tảng. Vì vậy phải xác định rõ **đang vẽ ranh giới của hệ thống nào**.

## 7. Kiến trúc triển khai: tập trung, phân tán hay kết hợp?

### 7.1. Control plane tập trung

Một IDP có portal, API, catalog, workflow và policy tập trung, quản lý nhiều cluster/môi trường. Mô hình này có ưu điểm về giao diện nhất quán, quản lý template và audit tập trung, nhưng cần xử lý đa tenant, phân tách quyền và tác động khi một thành phần trung tâm gặp lỗi.

**Phù hợp khi:** cần một điểm tiếp cận thống nhất cho nhiều team và các lộ trình tạo dịch vụ tương đối giống nhau.

### 7.2. Controller/agent gần runtime

Control plane trung tâm phát desired state hoặc yêu cầu, trong khi agent/controller ở mỗi cluster hoặc account chịu trách nhiệm áp dụng thay đổi tại địa phương. Agent có thể **pull** cấu hình từ Git hoặc hàng đợi được phân quyền, giúp giảm nhu cầu mở kết nối quản trị trực tiếp từ trung tâm đến từng cluster.

**Phù hợp khi:** quản lý nhiều cluster, nhiều khu vực, môi trường mạng cô lập hoặc cần giới hạn blast radius theo account/cluster.

### 7.3. Mô hình kết hợp

Mô hình phổ biến về mặt nguyên tắc:

- **Tập trung:** service catalog, giao diện, hợp đồng API, template version, danh tính người yêu cầu, chính sách cấp sản phẩm và lịch sử operation.
- **Phân tán:** provider adapter, GitOps reconciler, cluster-level controller và workload runtime tại từng môi trường.
- **Đồng bộ qua ranh giới:** event, Git commit/PR, resource reference, status report và telemetry; tất cả có xác thực, phiên bản hóa và chống lặp.

Không có mô hình mặc định tốt nhất cho mọi tổ chức. Cần cân nhắc **mức độ độc lập khi mất kết nối**, yêu cầu pháp lý/vị trí dữ liệu, quyền quản trị mỗi cluster, độ trễ thay đổi và công sức vận hành agent.

### 7.4. Ranh giới mạng và quyền

Khi control plane điều khiển tài nguyên ở môi trường đích, hãy giới hạn đường quản trị:

1. Portal và CLI chỉ gọi API với danh tính người dùng, không nhận cloud admin token.
2. API áp dụng RBAC/ABAC và policy cho team, environment, resource profile và action.
3. Workflow sử dụng service identity riêng; mỗi provider adapter chỉ có quyền tối thiểu đối với scope mục tiêu.
4. Agent/controller nhận cấu hình từ kênh đáng tin cậy; kiểm tra nguồn, chữ ký hoặc cơ chế xác thực theo hệ thống.
5. Runtime identity của `orders-api` chỉ có quyền cần thiết để truy cập dữ liệu và dependency của ứng dụng.
6. Secret được cung cấp bằng secret manager/workload identity; không nhúng vào template output, catalog hoặc operation log.

**Tách quyền điều khiển tài nguyên khỏi quyền đọc/ghi dữ liệu nghiệp vụ.** Quyền tạo database instance không nên đồng thời cho phép đọc mọi bảng dữ liệu khách hàng. Tương tự, việc developer được tạo `staging` không có nghĩa họ được cấp quyền triển khai production.

## 8. Điều gì xảy ra khi một mặt phẳng bị lỗi?

Một trong những lợi ích của phân tách là có thể giữ **đường phục vụ lưu lượng** độc lập ở mức phù hợp khỏi **đường quản lý thay đổi**. Tuy nhiên, không được khẳng định rằng control plane hỏng thì ứng dụng luôn chạy bình thường: điều đó còn tùy dependency và trạng thái hạ tầng.

| Sự cố | Ảnh hưởng đến điều khiển | Ảnh hưởng runtime cần đánh giá | Phản ứng phù hợp |
| --- | --- | --- | --- |
| Developer portal không truy cập được | Developer khó tạo môi trường và theo dõi operation | Request nghiệp vụ đang chạy thường không đi qua portal | Giám sát, khôi phục portal; cung cấp đường truy cập vận hành đã được kiểm soát |
| API tự phục vụ lỗi | Không nhận thêm action, CLI/portal bị gián đoạn | Workload đang phục vụ có thể tiếp tục nếu không phụ thuộc API IDP | Khôi phục API; không đưa API IDP vào hot path ứng dụng |
| Workflow queue/worker dừng | Operation mới hoặc đang chạy bị chậm/kẹt | Ứng dụng đang chạy có thể vẫn xử lý traffic; rollout mới bị ảnh hưởng | Khôi phục từ checkpoint; xử lý message lặp an toàn |
| GitOps controller ngừng | Cấu hình mới chưa được reconcile; drift có thể không được sửa | Workload hiện hữu có thể chạy; thay đổi/khôi phục bị chậm | Kiểm tra đồng bộ và health; chạy lại reconciliation an toàn |
| Kubernetes API server gặp lỗi | Khó triển khai/scale hoặc điều chỉnh trạng thái cluster | Pod hiện hữu có thể tiếp tục phục vụ trong điều kiện nhất định; scheduling và controller có thể bị ảnh hưởng | Phục hồi cluster control plane và đánh giá runtime phụ thuộc |
| Worker node/ingress ứng dụng lỗi | IDP có thể vẫn nhận yêu cầu | Khách hàng có thể nhận lỗi/timeout; mất capacity | Ưu tiên phục hồi runtime, điều hướng traffic và xử lý HA |
| Database của ứng dụng lỗi | IDP catalog có thể vẫn hoạt động | Giao dịch nghiệp vụ có thể lỗi dù API cấp phát khỏe | Chạy runbook database, failover/restore theo thiết kế |
| Secret/identity provider runtime gián đoạn | Control plane có thể không rotate/cấp mới | Ứng dụng có thể tiếp tục hoặc lỗi khi cần token/secret mới | Kiểm tra cache/TTL và đường làm mới quyền truy cập |

Mục tiêu thiết kế là **giảm sự phụ thuộc đồng bộ không cần thiết**, tránh một lần lỗi portal hoặc workflow làm dừng mọi request khách hàng. Không nên chỉ dựa vào tách mạng hay tách cluster để mặc định đạt mục tiêu này. Phải kiểm tra dependency thực tế: ứng dụng có gọi tới dịch vụ policy tập trung trên mỗi request? có cần token từ hệ thống đang lỗi? endpoint DNS và proxy có khả dụng? autoscaler có hoạt động khi Kubernetes API gặp sự cố?

### 8.1. Blast radius và các cấp độ cô lập

Một lỗi trong template hoặc provider adapter có thể tác động đồng loạt nhiều team nếu control plane được chia sẻ. Các biện pháp có thể gồm:

- Phân vùng queue/worker và hạn mức concurrency theo tenant, môi trường hoặc nhà cung cấp.
- Dùng least privilege, giới hạn phạm vi resource và policy riêng cho production.
- Version template, rollout dần theo nhóm thử nghiệm và có đường rollback/khôi phục cấu hình.
- Thiết lập quota, rate limit và circuit breaker cho từng provider.
- Phân biệt lỗi cục bộ của một workflow với sự cố toàn bộ API điều khiển.
- Duy trì cách tra cứu tài nguyên, runbook và quyền khắc phục sự cố đã được kiểm soát ngay cả khi portal lỗi.

Thao tác rollback hạ tầng cần xét an toàn dữ liệu. Không tự xóa database đã chứa dữ liệu chỉ vì một bước deploy thất bại; nên ghi **partial success**, xác định tài nguyên nào đã cấp và yêu cầu quy trình dọn dẹp phù hợp.

## 9. Chính sách, audit và bảo mật theo hai đường

Sự khác biệt giữa **thay đổi cấu hình** và **giao dịch nghiệp vụ** đòi hỏi hai loại kiểm soát:

| Câu hỏi | Nơi ra quyết định chính | Ví dụ |
| --- | --- | --- |
| Ai có quyền tạo môi trường? | API/policy của IDP | Team A được cấp resource trên `staging`, production cần approval |
| Bản triển khai có đủ kiểm thử và kiểm duyệt? | CI/CD gate, policy kiểm tra tại workflow | Image phải đáp ứng tiêu chí release |
| Worker nào được tạo database? | Cloud IAM / workload identity / provider policy | Service account chỉ được quản lý profile được cấp |
| Ứng dụng nào được query bảng dữ liệu? | Database IAM/ACL và identity của workload | `orders-api` chỉ truy cập schema cần thiết |
| Ai được gọi endpoint nghiệp vụ? | API gateway, authN/authZ của ứng dụng | Người dùng chỉ xem đơn hàng thuộc quyền truy cập |
| Khi nào có thể xóa tài nguyên? | IDP policy, approval, retention rule | Cần xác nhận với database production có dữ liệu |

IDP không thể thay toàn bộ cơ chế bảo mật tại runtime. Một API tự phục vụ đã chấp nhận request không có nghĩa ứng dụng tự động có quyền truy cập mọi dữ liệu. Ngược lại, service chạy tốt không chứng minh quy trình tạo nó đã tuân thủ chính sách.

Audit của control plane nên lưu: actor, team, action, thời điểm, resource target, template version, policy decision, người phê duyệt, operation ID và kết quả provider. Audit runtime nên tập trung vào thao tác truy cập nghiệp vụ, quyền và dữ liệu phù hợp với quy định. **Không chuyển secret hoặc dữ liệu nhạy cảm qua event và log** chỉ để tiện nối hai nguồn audit.

## 10. Giám sát và SLO: hai loại “thành công” khác nhau

Nếu chỉ giám sát HTTP 200 của portal, đội platform có thể bỏ qua một hàng đợi đang kẹt. Nếu chỉ xem CPU và độ trễ của ứng dụng, đội đó có thể bỏ lỡ trải nghiệm tạo dịch vụ đang rất tệ.

### 10.1. Đo sức khỏe control plane

Các chỉ số nên cân nhắc:

- **Self-service completion rate:** tỷ lệ action hoàn tất theo đúng định nghĩa, chia theo template, môi trường, team và nguyên nhân lỗi.
- **Provisioning lead time:** thời gian từ request được chấp nhận đến resource đủ điều kiện sử dụng; báo percentile thay vì chỉ trung bình.
- **Queue age / workflow stuck duration:** tác vụ cũ nhất chưa chạy, bước nào chờ ngoài dự kiến, tỷ lệ retry hoặc dead-letter.
- **Policy rejection và approval wait:** loại yêu cầu bị chặn, lý do, thời gian chờ; phân biệt lỗi hệ thống với từ chối có chủ đích.
- **Catalog freshness / drift:** độ trễ đồng bộ metadata, tỷ lệ resource thiếu owner hoặc cấu hình lệch mong muốn.
- **Developer experience:** tỷ lệ dùng golden path, thời gian đến lần deploy đầu tiên, số ticket cần đội platform can thiệp, mức hài lòng theo hành trình.

### 10.2. Đo sức khỏe runtime

Các chỉ số thường gồm:

- **Availability và error rate:** tỷ lệ request/giao dịch thành công từ góc nhìn người dùng.
- **Latency:** p50/p95/p99 theo endpoint hoặc giao dịch quan trọng.
- **Traffic và saturation:** request rate, queue backlog, CPU/memory, connection pool.
- **Data correctness và dependency health:** lỗi kết nối database, độ trễ hàng đợi, kết quả giao dịch, tốc độ phục hồi sau lỗi.
- **Khả năng phục hồi:** thời gian phát hiện, khôi phục, failover, restore và kiểm chứng lại.

Ví dụ, **mục tiêu** control plane có thể là “ít nhất 95% yêu cầu tạo preview environment hoàn tất dưới 10 phút” trong điều kiện đã xác định. **Mục tiêu** ứng dụng có thể là “99,9% request đọc đơn hàng thành công trong cửa sổ đo được thỏa thuận”. Đây chỉ là các con số ví dụ để minh họa cách tách SLO; ngưỡng thật phải được chọn từ mức kỳ vọng người dùng, năng lực hệ thống và dữ liệu vận hành.

### 10.3. Nối hai loại quan sát mà không trộn trách nhiệm

Gắn `operationId`, `serviceId`, `environment`, `deploymentRevision`, `resourceId` vào log và telemetry **ở phạm vi phù hợp**. Từ trang operation, developer có thể đi tới pipeline, manifest, deployment, dashboard runtime và runbook. Từ một lỗi runtime, SRE có thể xác định phiên bản nào được deploy, bởi operation nào, nhưng request của khách hàng không cần truyền hoặc gọi IDP để truy vấn lịch sử ấy.

## 11. Các quyết định kiến trúc cần thống nhất

Trước khi xây một IDP hoặc bổ sung golden path mới, nhóm platform và nhóm sản phẩm cần trả lời:

1. **Ranh giới logic:** thành phần nào nhận ý định, thành phần nào quản lý trạng thái, thành phần nào chạy ứng dụng, thành phần nào chỉ quan sát?
2. **Đường dữ liệu:** một request nghiệp vụ đi qua những dependency nào? Có vô tình phải gọi API control plane IDP không?
3. **Nguồn sự thật:** Git, operation store, service catalog hay cloud/Kubernetes là nơi quyết định cho từng loại thuộc tính?
4. **Hợp đồng thành công:** request accepted, configuration applied, resource ready hay business healthy? UI thể hiện cấp độ nào?
5. **Cơ chế thực thi:** push từ trung tâm, agent pull, GitOps reconciliation hay pipeline? Retry, timeout và external resource ID được quản lý ở đâu?
6. **Cô lập lỗi:** portal/workflow/cluster lỗi có ảnh hưởng workload hiện hữu và tác vụ triển khai mới như thế nào? Có giới hạn blast radius không?
7. **Ranh giới quyền:** người yêu cầu, worker cấp tài nguyên và ứng dụng runtime dùng danh tính nào? Có vi phạm nguyên tắc quyền tối thiểu không?
8. **Vận hành:** ai xử lý workflow kẹt, ai xử lý ứng dụng 5xx, ai phụ trách drift và metadata lỗi thời?
9. **Đo lường:** theo dõi cả hiệu quả self-service của IDP lẫn chất lượng phục vụ của ứng dụng bằng chỉ số đúng mục đích.

### Những sai lầm cần tránh

- **Dùng tên máy/cluster để xác định mặt phẳng:** control plane và runtime là cách phân vai theo trách nhiệm; chúng có thể cùng tồn tại vật lý.
- **Dùng control plane như proxy bắt buộc cho mọi request khách hàng:** tăng latency và mở rộng phạm vi lỗi mà không cần thiết.
- **Đồng nhất các control plane:** Kubernetes API server khác service catalog/API điều khiển của IDP; mesh control plane khác proxy mesh data plane.
- **Coi gửi lệnh cấp phát là tài nguyên đã khỏe:** cần quan sát state thực tế và tiêu chí hoàn tất.
- **Gộp mọi quyền vào một service account của IDP:** khiến một lỗi adapter có thể tác động trên phạm vi rộng.
- **Chỉ đo uptime của portal hoặc chỉ đo uptime ứng dụng:** bỏ qua chất lượng và độ tin cậy của quá trình cấp phát.
- **Giả định ứng dụng luôn độc lập khi control plane lỗi:** phải rà soát các runtime dependency, token rotation, DNS, scaling và policy thực tế.

## 12. Bài tập tình huống

**Bối cảnh:** Công ty có ba nhóm phát triển cùng dùng IDP. Nền tảng cung cấp golden path tạo ứng dụng trên Kubernetes, kèm cache và database. Buổi sáng portal bị ngừng 30 phút; đồng thời một cluster đang chạy `checkout-api` gặp lỗi ingress. Đội vận hành nhận hai loại phản ánh: “không tạo được service mới” và “khách hàng không thanh toán được”.

**Yêu cầu thực hành:**

1. Vẽ đường đi cho **developer self-service request** và đường đi cho **customer payment request**. Xác định thành phần nào thuộc platform control plane, Kubernetes control plane và application runtime.
2. Phân loại các sự cố, nêu tín hiệu tối thiểu cần kiểm tra: API error rate, queue age, ingress 5xx, application health, database connectivity.
3. Đề xuất ưu tiên xử lý theo tác động: làm sao phục hồi thanh toán mà không cần đợi portal chạy lại, nếu các thành phần phụ thuộc thực tế cho phép?
4. Thiết kế cách khôi phục các operation còn dở khi portal/API hoạt động lại. Giải thích chống lặp nếu developer đã bấm “Tạo” nhiều lần.
5. Nêu chính sách quyền cho ba danh tính: developer, workflow worker và ứng dụng `checkout-api`.
6. Chọn một SLO cho trải nghiệm cấp phát và một SLO cho request thanh toán; giải thích vì sao không dùng chung một chỉ số.

**Gợi ý đáp án:** sự cố portal thuộc đường điều khiển self-service, còn lỗi ingress nằm trên đường phục vụ giao dịch. Hai lỗi cần được theo dõi và ưu tiên theo tác động riêng. Cần xác minh các phụ thuộc chung (ví dụ identity, network, secret manager) trước khi kết luận chúng hoàn toàn độc lập. Workflow nên có operation ID bền vững và resource bindings để tiếp tục an toàn. Người dùng không phải nắm cloud admin credentials, và workload không cần quyền cấp phát hạ tầng.

## 13. Tổng kết kiến thức

Trong kiến trúc **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, mặt phẳng điều khiển của IDP tiếp nhận và điều phối ý định của lập trình viên thông qua **service catalog, template, self-service API, workflow và policy**. Nơi ứng dụng thực thi chạy workload, phục vụ lưu lượng và thao tác dữ liệu nghiệp vụ trên tài nguyên đã được tạo. Hai phần liên hệ qua desired state, provider, controller và quan sát kết quả; chúng có mục tiêu vận hành, quyền và SLO khác nhau.

Ranh giới tốt giúp thay đổi quy trình nền tảng mà không buộc từng giao dịch khách hàng phải phụ thuộc vào portal, đồng thời giúp developer tự phục vụ theo golden path và đội platform kiểm soát hạ tầng có thể truy vết. Khi thiết kế thực tế, hãy luôn kiểm chứng **đường request, nguồn trạng thái, quyền thực thi và mức cô lập lỗi** thay vì chỉ dựa vào sơ đồ triển khai vật lý.

