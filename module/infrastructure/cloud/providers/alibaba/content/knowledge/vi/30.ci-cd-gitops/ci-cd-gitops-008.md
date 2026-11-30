# Rolling update, blue-green và canary deployment trên Alibaba Cloud

## 1. Mục tiêu học tập và bối cảnh

Một ứng dụng Java/Spring Boot đã được build, kiểm thử và đóng gói container vẫn có thể gây gián đoạn nếu phát hành phiên bản mới theo cách thay toàn bộ instance cùng lúc. Phiên bản mới có thể lỗi khi kết nối ApsaraDB RDS, sử dụng nhiều RAM hơn, thiếu cấu hình hoặc xử lý chậm với một nhóm request hiếm. **Chiến lược deployment** quyết định phiên bản mới được đưa vào phục vụ như thế nào, bao nhiêu người dùng bị ảnh hưởng khi phát sinh lỗi và nhóm vận hành có thể quay lại trạng thái trước nhanh đến đâu.

Trong chương **CI/CD và GitOps** thuộc module `CLOUD_PROVIDERS_ALIBABA`, bài này sử dụng Alibaba Cloud Container Service for Kubernetes (ACK) làm môi trường thực hành chính; kiến thức còn áp dụng ở mức nguyên tắc cho ECS/Auto Scaling, các dịch vụ container và nền tảng ứng dụng hỗ trợ rollout tương ứng. Bài cũng liên hệ với Container Registry (ACR), Application Load Balancer (ALB), Alibaba Cloud ARMS/CloudMonitor, Simple Log Service (SLS), RAM, VPC và chi phí vận hành.

Sau bài học, người học có thể:

1. Phân biệt **rolling update**, **blue-green deployment** và **canary deployment** theo cách chia tải, yêu cầu tài nguyên, thời gian rollback và rủi ro.
2. Cấu hình `RollingUpdate` của Kubernetes Deployment và giải thích `maxSurge`, `maxUnavailable`, readiness/liveness/startup probes.
3. Thiết kế blue-green bằng hai nhóm replica và thay đích truy cập ở Kubernetes Service/ALB với cơ chế kiểm soát.
4. Thực hiện canary theo từng bước có đo lường, phân biệt **tỷ lệ pod** và **tỷ lệ HTTP traffic**, biết khi nào cần traffic router hoặc công cụ progressive delivery.
5. Kết hợp GitOps với version image, policy, phê duyệt, giám sát SLO và rollback không tạo drift kéo dài.
6. Thiết kế bài thử chức năng, hiệu năng, dữ liệu và an toàn trước khi mở rộng rollout.

**Tình huống xuyên suốt:** dịch vụ `order-api` viết Spring Boot hiện chạy bản `v1` trên ACK, nhận request qua một Kubernetes Service và ALB/Ingress được cấu hình phù hợp. Nhóm muốn triển khai `v2` với SLO minh họa: tỷ lệ HTTP 5xx dưới 1%, p95 latency dưới 400 ms và không mất các request hợp lệ khi quá trình chuyển đổi diễn ra. Đây là tiêu chí bài tập, không phải SLO mặc định của Alibaba Cloud.

## 2. Deployment strategy khác gì CI, CD và GitOps?

**CI (Continuous Integration)** kiểm thử và tạo artifact sau khi mã nguồn thay đổi. **CD (Continuous Delivery/Deployment)** đưa artifact đã được chấp thuận tới môi trường vận hành theo một quy trình. **GitOps** coi cấu hình khai báo trong Git là trạng thái mong muốn; bộ điều khiển như Argo CD hoặc Flux quan sát Git rồi đồng bộ cluster.

**Deployment strategy** trả lời câu hỏi *traffic và tài nguyên được chuyển từ phiên bản cũ sang mới như thế nào?* Chiến lược này có thể được triển khai bằng manifest Kubernetes, controller progressive delivery, traffic management của ingress/mesh hay tính năng rollout của một dịch vụ quản lý.

```mermaid
flowchart LR
    A[Developer commit] --> B[CI: test + build image]
    B --> C[ACR: image tag/digest]
    C --> D[Review và cập nhật Git manifests]
    D --> E[GitOps controller]
    E --> F[ACK: Deployment / Rollout]
    F --> G[Service / ALB / Ingress]
    G --> H[Người dùng]
    F --> I[ARMS / SLS / CloudMonitor]
    I --> J[SLO và quyết định tiếp tục / rollback]
    J -. cấu hình phiên bản .-> D
```

Một pipeline `kubectl apply` trực tiếp có thể thực hiện rolling update mà chưa dùng GitOps. Ngược lại, GitOps không mặc nhiên có canary: nếu GitOps chỉ đồng bộ một `Deployment` thông thường thì Kubernetes vẫn dùng chiến lược của `Deployment` đó.

## 3. So sánh ba chiến lược

| Tiêu chí | Rolling update | Blue-green | Canary |
| --- | --- | --- | --- |
| Cách triển khai | Thay dần pod cũ bằng pod mới | Chuẩn bị đủ nhóm xanh (green) song song với nhóm đang chạy (blue), rồi đổi tuyến truy cập | Đưa một phần request sang phiên bản mới, tăng dần sau khi đánh giá |
| Traffic tới bản mới | Tăng theo số endpoint/pod sẵn sàng; không nhất thiết theo % request cố định | Thường chuyển từ gần 0% sang 100% tại điểm switch, có thể nâng cao tùy router | Có thể điều khiển 1%, 5%, 20%, 50%... nếu router hỗ trợ weight |
| Tài nguyên tăng thêm | Theo `maxSurge`, có thể cần pod dư | Thường cần gần như gấp đôi sức chứa ứng dụng trong giai đoạn chuyển tiếp | Tùy số replica/baseline và cách chia traffic |
| Thời gian thử bản mới | Trong khi rollout | Có thể smoke test green trước khi nhận traffic chính | Quan sát từng đợt với traffic thật |
| Rollback | Đưa Deployment quay về template cũ; cần tạo/đổi pod | Chuyển đích về blue khi blue còn sẵn sàng | Dừng tăng traffic, chuyển lại stable rồi hạ canary |
| Điểm cần chú ý | Probe, capacity, pod termination, thay phiên bản nối tiếp | Đồng bộ config, dữ liệu, phiên bản cũ còn chạy, đường chuyển traffic | Traffic weight, sample size, telemetry từng phiên bản, automation |
| Phù hợp | Hầu hết thay đổi thông thường, app stateless tương thích | Cần cutover/rollback nhanh, có capacity dư | Thay đổi rủi ro cao, cần hạn chế phạm vi ảnh hưởng |

Ba chiến lược **không phải một thang tuyệt đối về chất lượng**. Blue-green có thể nhanh hơn trong rollback nhưng tốn compute; canary quan sát được lỗi dưới traffic thật nhưng cần router và telemetry đủ chính xác; rolling đơn giản nhưng không cô lập ảnh hưởng tới tỷ lệ người dùng chính xác.

Một hệ thống cũng có thể kết hợp chúng: ví dụ chuẩn bị blue-green ở mức môi trường, rồi sử dụng weighted routing để canary một phần request trên green. Khi dùng cách kết hợp, cần ghi rõ cơ chế nào điều khiển replica, cơ chế nào điều khiển request và ai là nguồn sự thật của cấu hình.

## 4. Điều kiện chung để triển khai an toàn

Trước khi chọn chiến lược, phải bảo đảm `v1` và `v2` có thể cùng tồn tại trong khoảng rollout; đây là điều kiện thường bị bỏ qua.

| Điều kiện | Vì sao cần thiết? | Cách xác minh |
| --- | --- | --- |
| Image bất biến | Tránh tag `latest` trỏ sang mã khác giữa hai lần triển khai | Dùng tag phiên bản có nguồn gốc rõ hoặc image digest từ ACR |
| Readiness đúng | Pod mới chỉ nhận request khi thực sự sẵn sàng | Probe tới endpoint phản ánh khả năng phục vụ request |
| Startup/liveness đúng | Không restart pod đang khởi động lâu hoặc cho pod lỗi đứng mãi | Thử startup chậm, deadlock và trạng thái không phục vụ |
| Graceful shutdown | Không cắt request đang xử lý khi pod bị thay | `terminationGracePeriodSeconds`, `preStop` nếu cần, shutdown server |
| Còn năng lực dư | Pod mới cần CPU/RAM, IP và quota; node không được bão hòa | Kiểm tra requests/limits, autoscaling, zone, HPA |
| Tương thích schema và API | `v1` và `v2` cùng đọc/ghi RDS/queue/cache trong rollout | Expand-migrate-contract, integration tests |
| Telemetry theo revision | Có thể xác định lỗi thuộc phiên bản mới hay cũ | Metric/log/trace gắn `service.version` hoặc revision ổn định |
| Kiểm soát rollback | Đưa cấu hình và traffic về bản cũ mà không mất dữ liệu | Diễn tập trước trên staging |

### 4.1. Readiness, startup và graceful shutdown

Spring Boot Actuator có thể cung cấp endpoint probe như `/actuator/health/liveness` và `/actuator/health/readiness` khi được cấu hình phù hợp với phiên bản Spring Boot. Một cấu hình container minh họa:

```yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: order-api
      image: registry.example.invalid/team/order-api:v2
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        failureThreshold: 30
        periodSeconds: 5
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 3
      livenessProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
```

Đây là **đoạn PodSpec**, chưa phải manifest Deployment đầy đủ. Các endpoint Actuator và management port phải khớp cấu hình ứng dụng. Không nên đưa mọi kiểm tra database/cache vào liveness: lỗi ngắn ở dependency có thể khiến đồng loạt restart pod và làm sự cố trầm trọng hơn. Readiness nên phản ánh điều kiện pod có thể nhận traffic theo hợp đồng dịch vụ.

Kubernetes đánh dấu pod không sẵn sàng khi readiness không đạt; endpoint controller và các tầng ingress/load balancer có thể cần thời gian cập nhật. Do đó luôn có độ trễ chuyển tuyến và có thể còn kết nối mở tới pod đang dừng. Ứng dụng nên hỗ trợ graceful shutdown, dừng nhận request mới theo cách tương thích với ingress và chờ hoàn tất request đang chạy trong giới hạn grace period.

### 4.2. Khả năng mở rộng trong lúc rollout

Giả sử một Deployment có **4 replica**, mỗi pod cần 500m CPU và 768 MiB RAM. Khi `maxSurge: 1`, có thể tạm xuất hiện **5 pod**. Cluster cần chỗ cho replica thứ năm; nếu không có khả năng scheduling, rollout có thể đứng ở trạng thái Pending. Với HPA, số replica thực tế có thể thay đổi theo thời điểm, nên tính capacity theo mức đỉnh của HPA và nhu cầu rollout.

PodDisruptionBudget (PDB) hữu ích khi bảo vệ ứng dụng trước các **voluntary disruption** như node drain; PDB không phải công cụ thay thế `maxUnavailable` trong cơ chế Deployment rolling update. Cần phối hợp các giới hạn thay vì cho rằng PDB luôn chặn mất replica trong lúc Deployment tự rollout.

## 5. Rolling update trong Kubernetes Deployment

**Rolling update** là chiến lược mặc định của nhiều Kubernetes Deployment. Controller tạo ReplicaSet cho template mới, tăng dần pod mới và giảm dần pod cũ dựa trên `maxSurge` và `maxUnavailable`.

- **`maxSurge`:** số pod tối đa được phép vượt trên số replica mong muốn trong lúc cập nhật; có thể là số nguyên hoặc phần trăm, phần trăm được làm tròn lên.
- **`maxUnavailable`:** số pod tối đa được phép không sẵn sàng so với số replica mong muốn trong lúc cập nhật; có thể là số nguyên hoặc phần trăm, phần trăm được làm tròn xuống.
- Cả hai không thể đồng thời bằng 0; controller cần cách tạo chỗ hoặc giảm số pod để tiến hành.
- **`minReadySeconds`:** số giây pod mới cần ở trạng thái Ready liên tục trước khi được tính là available.
- **`progressDeadlineSeconds`:** khoảng chờ để báo rollout không tiến triển, không phải timer tự rollback về version cũ.

### 5.1. Ví dụ Deployment và Service

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/team/order-api:v2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Tên image `registry.example.invalid` là placeholder, phải thay bằng **ACR registry và repository thật** cùng image tag/digest đã build, được ACK cấp quyền pull. Namespace `commerce` phải tồn tại. Để chạy hoàn chỉnh còn cần cấu hình image pull, VPC/ALB, secrets và ingress theo môi trường.

Với `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`, mục tiêu là tiếp tục duy trì **ít nhất 4 pod available** trong khi tạo thêm tối đa 1 pod so với desired replicas. Đây là mục tiêu của deployment controller, không phải cam kết tuyệt đối rằng ứng dụng không bao giờ mất request: node failure, probe sai, quá tải hoặc lỗi của phiên bản cũ vẫn có thể gây outage.

### 5.2. Các bước rollout thực hành

```bash
# Áp dụng ở namespace lab đã được phép, nếu không sử dụng GitOps reconciliation.
kubectl -n commerce apply -f order-api.yaml
kubectl -n commerce rollout status deployment/order-api --timeout=10m
kubectl -n commerce get deployment,replicaset,pod -l app=order-api
kubectl -n commerce describe deployment order-api
kubectl -n commerce rollout history deployment/order-api
```

Khi thay image `v1` bằng `v2` trong `.spec.template`, Deployment tạo revision/ReplicaSet mới. Nếu pod mới không Ready, `maxUnavailable: 0` có thể giữ pod cũ hoạt động nhưng rollout không hoàn thành. Khi hết `progressDeadlineSeconds`, Deployment có thể có condition `ProgressDeadlineExceeded`; Kubernetes không mặc định tự quay về image cũ.

Trong quy trình không dùng GitOps, rollback thủ công có thể dùng:

```bash
kubectl -n commerce rollout undo deployment/order-api
kubectl -n commerce rollout status deployment/order-api --timeout=10m
```

**Nếu đang dùng GitOps:** sau `kubectl rollout undo`, controller có thể phát hiện drift và đồng bộ trở lại phiên bản `v2` vẫn nằm trong Git. Quy trình rollback có hiệu lực bền vững là **revert hoặc thay đổi commit manifest/image tag trong Git**, review và để GitOps controller áp dụng. Lệnh `rollout undo` chỉ nên dùng làm ứng cứu tạm thời theo runbook có bước sửa lại nguồn trạng thái mong muốn.

### 5.3. Rolling update thất bại trong các trường hợp nào?

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Pod mới `ImagePullBackOff` | ACR registry/credential/tag sai | Image digest, imagePullSecret, RAM, mạng |
| Pod mới `Pending` | Thiếu CPU/RAM, IP, zone hoặc quota | Node capacity, requests, autoscaler, taints |
| Pod `Running` nhưng `0/1 Ready` | Readiness không đạt hoặc app chưa khởi tạo | Health endpoint, logs, dependency |
| Deployment `ProgressDeadlineExceeded` | Rollout không đạt trạng thái tiến triển trong hạn | Events, unavailable replicas, readiness, resource quota |
| 5xx tăng khi pod cũ dừng | Graceful shutdown/keep-alive/draining sai | SIGTERM, preStop nếu dùng, LB health và logs |
| Database lỗi ngay sau deploy | Schema/config/credential không tương thích | Migration, secret, RDS connection pool, SQL errors |

## 6. Blue-green deployment

**Blue-green** duy trì hai môi trường hoặc hai nhóm workload cùng tồn tại:

- **Blue:** phiên bản đang nhận traffic production, ví dụ `v1`.
- **Green:** phiên bản mới `v2` được tạo độc lập, có thể kiểm thử trước khi mở cho người dùng.
- **Cutover:** đổi route hoặc selector để người dùng tới green.
- **Rollback:** chuyển traffic về blue nếu blue vẫn còn chạy và dữ liệu còn tương thích.

```mermaid
flowchart TB
    U[Client] --> L[ALB / Kubernetes Service]
    L -->|Trước cutover| B[Blue: order-api v1]
    L -. Chuyển khi đã duyệt .-> G[Green: order-api v2]
    T[Tester / nội bộ] -->|Preview path / service| G
    B --> DB[(Shared RDS)]
    G --> DB
```

Blue-green thường cần thêm capacity để green đạt trạng thái ready trước khi chuyển; ví dụ 4 pod blue và 4 pod green cùng tồn tại trong một khoảng thời gian. Đổi Service selector không chuyển request **tức thì ở mọi kết nối**: kube-proxy/endpoint propagation, ALB và keep-alive có thể gây giai đoạn giao nhau. Luồng websocket hoặc long-running request cần chính sách drain riêng.

### 6.1. Kubernetes Service chuyển từ blue sang green

Giả sử có hai Deployment riêng với các label:

```yaml
# Deployment blue có pod labels: app=order-api, slot=blue
# Deployment green có pod labels: app=order-api, slot=green
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  selector:
    app: order-api
    slot: blue
  ports:
    - port: 80
      targetPort: 8080
```

Sau khi green được kiểm tra và health/metrics đạt yêu cầu, cập nhật manifest của Service trong Git để `slot: green`. GitOps đồng bộ thay đổi; Service sau đó chọn các endpoint mang label `slot: green`.

**Lưu ý quan trọng:** ví dụ này chỉ minh họa **Service selector** và giả định hai Deployment đã tồn tại. Không chỉnh pod label thủ công để làm blue-green; label của Deployment selector thường là trường bất biến. Giữ cùng tên Service giúp client không cần đổi URL, nhưng cần xác minh ALB/Ingress và DNS trỏ đúng Service trước khi cutover.

Tạo một **preview Service** riêng trỏ green giúp test mà không làm người dùng thật chuyển sang green:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: order-api-preview
  namespace: commerce
spec:
  selector:
    app: order-api
    slot: green
  ports:
    - port: 80
      targetPort: 8080
```

Preview Service chỉ nên được truy cập từ mạng/identity thử nghiệm đã phê duyệt. Nếu mở preview qua Ingress/ALB, cần xác thực, giới hạn IP và tránh để preview endpoint lộ dữ liệu production.

### 6.2. Runbook blue-green

1. Build và scan image `v2`, đẩy vào ACR bằng tag/digest có thể kiểm tra.
2. Tạo green Deployment bằng cấu hình tương thích, tách `slot` và đảm bảo số replica/capacity cần thiết.
3. Chờ green Ready, chạy smoke/integration test qua preview Service; kiểm tra RDS, cache, OSS, SLS và secrets.
4. Chạy kiểm thử tải có kiểm soát; so sánh p95, 5xx, CPU/memory và độ trễ dependency với blue.
5. Thông qua change review, cập nhật selector/traffic route trong Git; theo dõi quá trình đồng bộ và metric sau cutover.
6. Giữ blue trong một **rollback window** đã xác định; không hạ blue ngay khi vừa switch nếu yêu cầu rollback nhanh.
7. Nếu green lỗi, revert cấu hình traffic về blue; xác nhận request quay về blue và hệ thống dữ liệu vẫn tương thích.
8. Sau khi ổn định đủ lâu, giảm/xóa blue bằng một thay đổi Git có review, cập nhật tài liệu chi phí.

**Giới hạn của rollback:** nếu green đã ghi dữ liệu theo schema mới hoặc phát sinh side effect không thể đảo ngược, chuyển traffic về blue không chắc khôi phục chức năng. Cần thiết kế backward-compatible database migrations và quy tắc xử lý event trong suốt giai đoạn hai phiên bản cùng sống.

## 7. Canary deployment và progressive delivery

**Canary deployment** triển khai bản mới tới **một phần nhỏ traffic** và tăng dần nếu metric đạt tiêu chí. Một lịch canary minh họa:

| Giai đoạn | Tỷ lệ request tới v2 mục tiêu | Thời gian quan sát | Điều kiện mở rộng |
| --- | ---: | --- | --- |
| Smoke | 0%, chỉ preview | Cho tới khi test PASS | Health, API contract, DB/queue |
| Canary 1 | 5% | 10–15 phút | 5xx/p95 không vượt guardrail |
| Canary 2 | 20% | 15 phút | Không tăng lỗi ở v2, dependency khỏe |
| Canary 3 | 50% | 20 phút | Cỡ mẫu đủ, tài nguyên đáp ứng |
| Promote | 100% | Theo cửa sổ giám sát | Toàn bộ SLO đạt, có khả năng rollback |

Tỷ lệ và thời gian chỉ là **chính sách ví dụ**, không phải con số cố định. Với API ít traffic, 5% trong 10 phút có thể chỉ là vài request, không đủ để kết luận. Tùy rủi ro, canary cần quan sát tối thiểu số request, số giao dịch và lỗi theo loại trước khi quyết định.

### 7.1. Phân biệt tỷ lệ pod và tỷ lệ request

Nếu có 9 pod `v1` và 1 pod `v2` cùng nằm sau một Kubernetes Service, **không thể khẳng định đúng 10% HTTP request** sẽ tới v2. Kết quả thực tế chịu tác động bởi connection reuse, session affinity, routing của ALB/Ingress, số kết nối, sự khác biệt năng lực pod và thời gian cập nhật endpoints.

Để định tuyến traffic theo tỷ lệ với kiểm soát tốt hơn, cần một thành phần hỗ trợ weighted routing như:

- ALB/Ingress hỗ trợ quy tắc traffic splitting theo phiên bản/controller;
- service mesh có khả năng chia traffic theo weight;
- progressive delivery controller như **Argo Rollouts** kết hợp với một traffic provider được tích hợp và hỗ trợ ở phiên bản môi trường;
- các tính năng traffic shifting có sẵn của dịch vụ triển khai ứng dụng nếu sản phẩm/region cung cấp.

Tên và mức hỗ trợ từng tích hợp thay đổi theo phiên bản ACK/Ingress/Argo Rollouts. **Không giả định cài Argo Rollouts là tự có weighted routing trên mọi ALB Ingress**; phải kiểm tra integration và quyền ghi cấu hình traffic.

### 7.2. Ví dụ Argo Rollouts canary theo bước

Argo Rollouts là một **custom controller** với CRD `Rollout`; phải cài CRDs/controller và cấu hình quyền trước khi dùng manifest dưới đây. Ví dụ chỉ mô tả progressive canary theo **tỷ lệ replica**, chưa kết nối một traffic router:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 10
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: order-api
          image: registry.example.invalid/team/order-api:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
  strategy:
    canary:
      steps:
        - setWeight: 10
        - pause: {duration: 10m}
        - setWeight: 25
        - pause: {duration: 15m}
        - setWeight: 50
        - pause: {}
```

Không dùng manifest `Rollout` này đồng thời với một `Deployment` khác **cùng quản lý những pod/label** mà không thiết kế lại selector và owner references. Ví dụ giả định có Service nhận pod phù hợp và controller Rollouts đang hoạt động. Trong **basic canary không cấu hình `trafficRouting`**, `setWeight` điều chỉnh tỷ lệ replica mong muốn, nên tỷ lệ HTTP thực tế chỉ gần đúng. Lệnh `pause: {}` biểu thị bước chờ phê duyệt thủ công; có thể dùng plugin CLI của Argo Rollouts hoặc giao diện điều khiển phù hợp để promote.

Để chia **traffic thật** theo 5%/20%/50%, cấu hình `strategy.canary.trafficRouting` theo **traffic provider được Argo Rollouts hỗ trợ và đã kiểm chứng** (ví dụ controller ingress/mesh tương thích). Tùy provider, còn cần stable/canary Services, ingress objects và annotation/configuration tương ứng. Luôn đọc documentation của đúng phiên bản controller trước khi đưa vào production.

### 7.3. Nhóm canary theo người dùng

Canary ngẫu nhiên trên mọi request có thể khiến cùng một người lúc tới `v1`, lúc tới `v2`. Nếu ứng dụng có session cục bộ, cache chưa đồng nhất hoặc trải nghiệm phụ thuộc nhiều request, có thể cần **sticky canary theo nhóm người dùng** (cookie, header nội bộ hoặc tenant cohort), nếu router hỗ trợ.

Cohort phải được chọn bởi phía trusted gateway hoặc backend, không cho client tự đặt header làm bypass security hoặc lộ feature đang thử. Không dựa vào phân nhóm ngẫu nhiên đơn giản nếu mục tiêu là kiểm chứng tính ổn định của một hành trình nhiều bước.

### 7.4. Automated analysis và giới hạn

Argo Rollouts có thể kết hợp `AnalysisTemplate`, metrics provider và ngưỡng thành công/thất bại để tự động đánh giá bước rollout khi đã cấu hình. Một kế hoạch kiểm tra nên gồm:

- Tỷ lệ 5xx của **canary**, so với baseline stable nếu có;
- p95/p99 latency theo `service.version` hoặc revision;
- lượng request tới canary và độ tin cậy của mẫu;
- CPU, memory, OOM/restart, queue và RDS connection pool;
- một số business KPI phù hợp như tỷ lệ checkout thành công hoặc lỗi tạo đơn hàng;
- kiểm tra alarm hệ thống trước khi tự promote.

Quy tắc chặn phải tránh chia cho 0 khi không có traffic và tránh kết luận từ 3 request. Nếu metrics backend chậm, dữ liệu có lag hoặc query rỗng, **không mặc định coi là thành công**; hãy quy định trạng thái inconclusive và cơ chế xác minh thủ công.

## 8. Đo hiệu quả rollout bằng SLO và observability

Không chỉ nhìn pod có `Ready` hoặc image `v2` đã xuất hiện. Cần đo mức độ phục vụ thực tế theo phiên bản ở **đúng cửa sổ thời gian**.

| Tầng | Metric/sự kiện | Nguồn trên Alibaba Cloud hoặc ứng dụng |
| --- | --- | --- |
| Delivery | Image digest, rollout revision, sync status, số replica Ready | ACK/Kubernetes, GitOps controller, ACR |
| Client/gateway | RPS, HTTP 4xx/5xx, timeout, latency, traffic phân phối | ALB/Ingress logs/metrics, ARMS/SLS khi cấu hình |
| Java service | Request duration histogram, p95/p99, exception rate, JVM heap/GC | Spring Boot Actuator/Micrometer, ARMS |
| Dependencies | RDS query latency, connection pool, cache hit/miss, queue lag | RDS metrics, ARMS traces, CloudMonitor |
| Logs/traces | `trace_id`, `service.version`, rollout ID, lỗi nghiệp vụ | SLS, ARMS/trace backend |
| Operations | Pod restart, Pending, OOM, node pressure, autoscaling | ACK events, CloudMonitor |

Nếu request counter là `total_requests` và `server_errors` là số request 5xx trong cùng cửa sổ:

```text
HTTP 5xx error rate = server_errors / total_requests × 100%
```

Ví dụ canary nhận 1.000 request, có 20 lỗi 5xx, error rate là **2%**, vượt SLO minh họa `< 1%`; nên dừng mở rộng và điều tra trước khi promote. Nếu canary chỉ nhận 20 request và không có lỗi, chưa đủ bằng chứng để kết luận bản mới an toàn. Cần so sánh theo workload và bảo đảm counters đo **request thật** chứ không đếm từng dòng log; request retry cũng có thể làm sai lệch cách nhìn nhận giao dịch nghiệp vụ.

**Phân biệt baseline và canary:** lỗi chung của RDS có thể làm cả hai version tăng error rate, trong khi lỗi chỉ ở `v2` có thể là regression của canary. Theo dõi cả tuyệt đối (SLO), tương đối (so stable) và trạng thái dependency. Khi dùng traces đã sampling, không suy trực tiếp error rate tổng thể từ tỷ lệ lỗi trong tập traces được ưu tiên giữ.

## 9. Database migration và tác vụ bất đồng bộ khi có nhiều phiên bản

Trong rolling, blue-green và canary, **v1 và v2 thường chạy cùng lúc**. Vì vậy migration database cần tương thích ngược theo mô hình **expand → migrate → contract**:

1. **Expand:** thêm bảng/cột/index mới ở cách tương thích, không xóa cột mà v1 còn đọc; migrate dưới quyền được kiểm soát.
2. **Deploy v2:** v2 hiểu cả dữ liệu cũ và mới, sử dụng schema mở rộng; v1 vẫn hoạt động khi traffic còn tới.
3. **Migrate data:** chạy backfill có kiểm soát, idempotent và đo độ trễ/lock/IOPS trên RDS.
4. **Promote và quan sát:** sau khi toàn bộ request ổn định trên v2, xác nhận không còn job/worker dùng schema cũ.
5. **Contract:** xóa cột/API cũ trong một đợt thay đổi riêng khi hết rollback window và có phương án phục hồi.

Không được mặc định rằng `rollout undo` có thể rollback dữ liệu. Một schema migration phá hủy cột hoặc chuyển format dữ liệu một chiều có thể khiến v1 không đọc được sau khi hạ ứng dụng về bản cũ.

**Message queue và background jobs:** khi v1/v2 cùng tiêu thụ message, schema event, idempotency key, retry và deduplication phải tương thích. Nếu một message version mới chỉ được v2 hiểu, consumer v1 có thể thất bại. Nên áp dụng schema evolution, phân tách consumer group hoặc lộ trình chuyển đổi được kiểm thử. Side effect như thanh toán, gửi email hay ghi đơn hàng phải có cơ chế tránh thực thi trùng khi retry/rollback.

## 10. GitOps và rollback theo nguồn sự thật

Trong GitOps, repository manifest là **desired state**. Pipeline CI nên đẩy image có tag/digest bất biến lên ACR; cập nhật image reference hoặc `Rollout`/routing manifest bằng PR; GitOps controller đồng bộ cluster sau khi review.

Một luồng phát hành minh họa:

```text
Commit code → CI test/build/scan → push image to ACR
→ PR cập nhật manifest Git (v1 → v2)
→ review approval
→ Argo CD/Flux sync tới ACK
→ rolling/blue-green/canary chạy theo manifest và controller
→ SLO gate / quyết định promote hoặc rollback
```

Để rollback:

- **Rolling:** revert image digest hoặc template về version đã xác nhận chạy ổn định, review và sync lại.
- **Blue-green:** revert selector/traffic target về blue; sau khi điều tra có thể revert green config và dọn môi trường.
- **Canary:** dừng promotion/đặt weight về stable hoặc abort theo controller, sau đó cập nhật Git để phản ánh phiên bản mong muốn.

Các thao tác khẩn như `kubectl patch` hoặc `rollout undo` có thể hữu ích trong incident response nhưng phải đồng bộ lại Git. Nếu không, GitOps controller có thể tự ghi đè sửa đổi thủ công, làm lỗi tái xuất hiện.

**Ownership rõ ràng:** một đối tượng Kubernetes không nên bị ba bộ điều khiển/pipeline khác nhau liên tục ghi các trường mâu thuẫn. Chẳng hạn nếu Argo Rollouts quản lý traffic weight, một GitOps sync liên tục thay annotation ingress về giá trị cũ thì progressive delivery không hoạt động như dự kiến; cần cấu hình ownership/ignore differences hoặc thiết kế traffic policy thuộc một nguồn sự thật có kiểm soát.

## 11. Bảo mật chuỗi cung ứng và quyền triển khai

- **Image provenance:** gắn commit SHA, build ID, SBOM nếu có, scan lỗ hổng, dùng image digest thay tag thay đổi được; truy cập ACR được giới hạn bởi RAM/credential phù hợp.
- **Quyền CI:** runner build không mặc định có quyền deploy production; môi trường apply dùng role hoặc credential tạm với quyền tối thiểu.
- **GitOps:** controller có quyền thao tác cluster phải được giới hạn namespace/tài nguyên, branch/environment được bảo vệ và có audit ai thay đổi desired state.
- **Secret:** không commit DB password, AccessKey, JWT key vào Helm values/manifest; dùng Secret manager/KMS và cơ chế cấp credential cho workload theo môi trường.
- **Network:** preview blue-green và canary route phải có auth/TLS/rate limit; backend RDS/OSS dùng private endpoint khi phù hợp.
- **Chính sách:** admission controls có thể cấm image không tin cậy, privileged pod và cấu hình resource thiếu; cần kiểm thử policy với rollout controller mới.

Trong ACK, đổi chiến lược rollout có thể dẫn tới quyền mới (ví dụ controller ghi Ingress/Service). Phải review RBAC và RAM nếu controller tương tác với dịch vụ cloud; không cấp quyền cluster-admin hoặc quản trị ALB toàn account chỉ để xử lý một ứng dụng.

## 12. Tài nguyên và chi phí khi dùng ba chiến lược

| Chi phí/rủi ro | Rolling | Blue-green | Canary |
| --- | --- | --- | --- |
| Compute tạm thời | Theo `maxSurge` và overhead rollout | Có thể duy trì hai nhóm replica gần đầy đủ | Tùy số replica và cách chia traffic |
| Network/LB | Có thể không đổi, nhưng traffic drain cần kiểm tra | Cần preview và switch route; có thể thêm rule/backend | Cần weighted router/mesh hoặc controller bổ sung |
| Storage/image | Nhiều image versions trên ACR | Hai environment cùng tồn tại | Các revision stable/canary cùng được giữ |
| Observability | Metric trạng thái rollout | Telemetry từng màu và cutover | SLO/metric từng phiên bản, sampling/cỡ mẫu |
| Thời gian vận hành | Tương đối thấp | Cần kiểm tra hai môi trường và thu hồi sau rollback window | Cao hơn do từng bước đo/duyệt |

Ví dụ có 4 pod v1 mỗi pod giữ 1 vCPU, 2 GiB RAM:

- Rolling với `maxSurge: 1` có thể cần tạm tài nguyên cho **5 pod**.
- Blue-green với 4 pod blue và 4 pod green có thể cần **8 pod** trong thời gian chuẩn bị/cutover.
- Canary có thể cần thêm replica hoặc nâng năng lực ổn định tùy controller; tỷ lệ traffic 5% **không có nghĩa** chi phí chỉ tăng 5%.

Đây là phép đếm pod, không phải giá chính thức. Chi phí thực tế phụ thuộc ECS/ACK node capacity, cluster auto scaling, reserved capacity, ALB, cross-zone traffic, SLS/ARMS logs và thời gian vận hành. Cần dọn bản blue hoặc canary thừa sau cửa sổ rollback khi được phê duyệt, đồng thời giữ image và hồ sơ release theo chính sách.

## 13. Bài thực hành: so sánh ba chiến lược trên ACK

**Mục tiêu:** dùng ứng dụng Spring Boot lab `order-api` có endpoint `/api/orders/ping`, bộ phát tải test được phép và telemetry theo revision. Tạo `v2` có sự khác biệt quan sát được (ví dụ response header `X-App-Version: v2`) để xác định tỷ lệ traffic thực; không tạo lỗi trên dịch vụ production.

### Phần A — Chuẩn bị

1. Chọn ACK namespace riêng, ACR repository và mạng test; xác nhận quota và RAM/RBAC.
2. Build, scan và push image `v1`, `v2` bằng tag/digest bất biến.
3. Cấu hình readiness/liveness/startup probes, graceful shutdown, resource requests/limits.
4. Dùng Service/Ingress tới endpoint test; bật SLS/ARMS/CloudMonitor hoặc telemetry tương đương.
5. Chuẩn bị script phát tải đủ để đo RPS, HTTP 5xx, p95 và phân bố theo header `X-App-Version`.

### Phần B — Rolling update

1. Deploy `v1` với 4 replicas, bảo đảm 4 pod Ready.
2. Đổi image sang `v2` với `maxSurge: 1` và `maxUnavailable: 0`.
3. Quan sát ReplicaSet/pod, `rollout status`, số replica Ready, lỗi, latency và trạng thái node.
4. Thử `v2` có readiness luôn thất bại trong môi trường test; xác nhận Deployment không tiến triển và pod cũ còn phục vụ theo điều kiện controller.
5. Khôi phục `v1` qua Git commit revert nếu có GitOps; ghi lại thời gian khôi phục.

### Phần C — Blue-green

1. Tạo `order-api-blue` chạy `v1` và `order-api-green` chạy `v2`; label `slot` khác nhau.
2. Service chính trỏ blue; Service preview trỏ green và giới hạn người được dùng.
3. Smoke test/đo tải green rồi commit thay selector Service từ blue sang green.
4. Ghi nhận số request vào mỗi version trong khoảng cutover; đo độ trễ cập nhật endpoints/Ingress.
5. Revert selector về blue; xác nhận rollback hoạt động và dữ liệu tương thích.

### Phần D — Canary

1. Cài Argo Rollouts trong lab (hoặc sử dụng progressive deployment được cluster hỗ trợ) với quyền thích hợp.
2. Thử `setWeight 10 → 25 → 50`; đo tỷ lệ request tới v2 thực tế và ghi rõ nếu chỉ có traffic split theo replica.
3. Nếu cluster có ALB/Ingress/mesh integration hỗ trợ weighted routing, cấu hình test riêng và so tỷ lệ request với weight đã yêu cầu.
4. Sinh lỗi có kiểm soát trong một subset test của v2, xác minh cảnh báo phát hiện và quy trình abort/rollback.
5. Dừng tài nguyên lab, kiểm tra các Service/Ingress/ALB rules không còn exposed ngoài ý muốn.

### Bảng ghi kết quả

| Chỉ số | Rolling | Blue-green | Canary |
| --- | --- | --- | --- |
| Replica v1/v2 ở đỉnh | Điền số đo | Điền số đo | Điền số đo |
| RPS tới v2 thực tế | Điền số đo | Điền số đo | Điền số đo |
| p95 latency v1/v2 | Điền số đo | Điền số đo | Điền số đo |
| HTTP 5xx v1/v2 | Điền số đo | Điền số đo | Điền số đo |
| Thời gian phát hành | Điền số đo | Điền số đo | Điền số đo |
| Thời gian rollback | Điền số đo | Điền số đo | Điền số đo |
| Compute dự phòng | Điền số đo | Điền số đo | Điền số đo |
| Vấn đề quan sát | Điền ghi chú | Điền ghi chú | Điền ghi chú |

**Tiêu chí nghiệm thu:** ứng dụng có probes hoạt động; manifest thể hiện đúng chiến lược; quan sát được đường đi `v1/v2` dưới tải; phát hiện regression qua metric; rollback được kiểm chứng; Git và trạng thái cluster khớp lại sau rollback; ghi nhận capacity và các khoản chi phí phát sinh.

## 14. Sai lầm phổ biến và cách tránh

1. **Nhầm số pod với tỷ lệ người dùng:** 1/10 pod canary không bảo đảm chính xác 10% request.
2. **Readiness kiểm tra sai:** pod Ready nhưng API nghiệp vụ chưa phục vụ được hoặc thiếu secret.
3. **Không dự trù surge/green capacity:** pod Pending vì thiếu node/IP, rollout đứng.
4. **Không graceful shutdown:** request lỗi khi controller dừng pod cũ.
5. **Coi ProgressDeadlineExceeded là tự rollback:** Deployment chỉ báo không tiến triển, cần automation/hành động rõ ràng.
6. **Dùng rollback ứng dụng để đảo ngược database:** schema/data có thể không tương thích hoặc không thể phục hồi.
7. **Canary không đủ số request:** không có lỗi từ vài chục request chưa chứng minh an toàn.
8. **Không gắn telemetry theo version:** không biết lỗi do stable hay canary.
9. **Dùng image tag `latest`:** không chắc pod nào chạy cùng artifact, khó audit và rollback.
10. **Sửa cluster trực tiếp khi GitOps đang sync:** controller có thể ghi đè và triển khai lại bản lỗi.
11. **Để preview green public không xác thực:** mở thêm bề mặt tấn công hoặc lộ dữ liệu thật.
12. **Giữ hai environment mãi:** chi phí blue-green tăng kéo dài mà không còn lợi ích rollback.
13. **Không tính long-running requests/queues:** app bị dừng khi vẫn đang xử lý message hoặc websocket.
14. **Một controller không rõ quyền sở hữu traffic routing:** ALB annotations, GitOps và Rollouts ghi đè nhau.

## 15. Câu hỏi tự kiểm tra

1. Vì sao rolling update thường cần ít tài nguyên tạm hơn blue-green nhưng không bảo đảm rollback tức thời?
2. Với `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`, có thể xuất hiện tối đa bao nhiêu pod trong tiến trình update?
3. Khi readiness fail, `ProgressDeadlineExceeded` có tự đưa Deployment về image v1 không?
4. Vì sao chuyển Service selector từ blue sang green không làm tất cả HTTP connection chuyển tức thì?
5. Điều gì khác nhau giữa `setWeight: 10` trong Argo Rollouts không có traffic router và weighted routing ở ingress/mesh?
6. Một canary nhận 30 request và không có lỗi. Bạn có đủ bằng chứng promote lên 100% không? Cần thêm thông tin gì?
7. Trường hợp nào cần canary theo cohort thay vì ngẫu nhiên từng request?
8. Vì sao cần expand-migrate-contract khi v1/v2 chạy cùng lúc và rollback có thể xảy ra?
9. Khi Argo CD tự đồng bộ Git, `kubectl rollout undo` có thể tạo hậu quả gì?
10. Những metric nào cho biết tăng HTTP 500 do v2, thay vì do lỗi chung từ RDS?
11. Vai trò của ACR image digest, RAM role và audit trong quy trình GitOps là gì?
12. Khi nào bạn chọn rolling, blue-green hoặc canary cho dịch vụ xử lý thanh toán có yêu cầu rollback nhanh?

## 16. Tài liệu tham khảo

- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, ReplicaSet, maxSurge, maxUnavailable và rollout conditions.
- [Kubernetes — Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): cách xác định pod sẵn sàng/khỏe mạnh.
- [Kubernetes — Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination): SIGTERM, graceful shutdown và termination grace period.
- [Argo Rollouts documentation](https://argo-rollouts.readthedocs.io/): canary steps, blue-green, traffic routing, analysis và rollback.
- [Argo CD documentation](https://argo-cd.readthedocs.io/): GitOps reconciliation và quản lý desired state.
- [Alibaba Cloud ACK documentation](https://www.alibabacloud.com/help/en/ack/): triển khai Kubernetes, node pools, traffic entry, bảo mật và quan sát.
- [Alibaba Cloud Container Registry](https://www.alibabacloud.com/help/en/acr/): lưu trữ, quản trị và bảo vệ image.
- [Alibaba Cloud ARMS documentation](https://www.alibabacloud.com/help/en/arms/): metrics, tracing và giám sát ứng dụng.
- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): tập trung log ứng dụng và điều tra theo phiên bản.

**Điểm cần ghi nhớ:** rolling update thay dần replica, blue-green chuẩn bị hai nhóm và chuyển tuyến, canary tăng dần traffic có đo lường. Trên Alibaba Cloud, hiệu quả của mỗi chiến lược phụ thuộc vào **readiness và graceful shutdown, capacity ACK, compatibility dữ liệu, routing thực tế, telemetry theo version và GitOps reconciliation**. Luôn dùng image có thể truy xuất, thay đổi có review và rollback đã thử nghiệm để phát hành ứng dụng với rủi ro và chi phí được kiểm soát.
