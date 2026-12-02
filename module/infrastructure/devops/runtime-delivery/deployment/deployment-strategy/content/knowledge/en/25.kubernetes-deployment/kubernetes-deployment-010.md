# Nhận diện khi cần ingress, service mesh hoặc bộ điều khiển rollout bổ sung

> **Chương:** Triển khai Kubernetes  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** lựa chọn lớp định tuyến và điều phối phù hợp cho Recreate, Rolling Update, Blue-Green và Canary; xác định khi nào Kubernetes Service/Deployment native đã đủ, khi nào cần Ingress hoặc Gateway API, khi nào cần service mesh và khi nào cần progressive delivery controller.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vai trò của Kubernetes Service, Ingress/Gateway API, service mesh và rollout controller.
2. Xác định yêu cầu north-south traffic, east-west traffic và progressive delivery.
3. Nhận biết giới hạn của Deployment native khi cần traffic weight, analysis gate hoặc tự động promotion.
4. Chọn Ingress/Gateway, service mesh hoặc rollout controller theo nhu cầu thật.
5. Hiểu các tích hợp cần có giữa rollout controller và thành phần định tuyến.
6. Tránh triển khai nhiều controller cùng sở hữu một resource hoặc ghi đè cấu hình của nhau.
7. Thiết kế Recreate, Rolling Update, Blue-Green và Canary với health check, metric và rollback.
8. Đánh giá chi phí vận hành, bảo mật, độ trễ và khả năng debug trước khi bổ sung hạ tầng.

## 2. Bắt đầu từ yêu cầu traffic, không bắt đầu từ tên công cụ

Kubernetes có nhiều thành phần liên quan đến traffic và rollout. Chúng không thay thế hoàn toàn cho nhau vì giải quyết các lớp khác nhau.

Một đường truy cập HTTP từ người dùng bên ngoài thường đi qua:

~~~text
Client
  |
  v
DNS / WAF / Cloud Load Balancer
  |
  v
Ingress Controller hoặc Gateway
  |
  v
Kubernetes Service
  |
  v
Pod
~~~

Một request giữa hai service trong cluster có thể đi qua:

~~~text
Service A Pod
  |
  v
Mesh proxy / node dataplane (nếu có)
  |
  v
Service B
  |
  v
Service B Pod
~~~

Một progressive rollout controller lại hoạt động ở lớp điều phối:

~~~text
Git / Release pipeline
        |
        v
Deployment hoặc Rollout resource
        |
        v
Progressive delivery controller
        |
        +----> Ingress / Gateway / Service Mesh
        |
        +----> Metrics / Analysis provider
        |
        v
Pause / Promote / Abort / Rollback
~~~

Ba câu hỏi giúp chọn đúng thành phần:

- Người dùng cần một điểm vào HTTP/HTTPS, TLS, host/path routing hay không?
- Các service nội bộ có cần identity, mTLS, traffic policy và telemetry đồng nhất hay không?
- Việc phát hành có cần chia traffic theo tỷ lệ, quan sát metric, tự động dừng hoặc promotion theo từng bước hay không?

Nếu chỉ cần chạy một ứng dụng với vài replica và Rolling Update cơ bản, Kubernetes Deployment cùng Service có thể đã đáp ứng. Không cần đưa thêm một mesh hoặc rollout controller chỉ vì hệ thống đang dùng Kubernetes.

## 3. Phân biệt bốn thành phần nền tảng

| Thành phần | Trách nhiệm chính | Phạm vi thường gặp | Không tự làm thay |
|---|---|---|---|
| Kubernetes Service | Cung cấp địa chỉ ổn định và phân phối traffic tới Pod endpoint | Cluster nội bộ, L4 | Host/path routing, TLS policy, progressive analysis |
| Ingress / Gateway API | Định tuyến traffic đi vào cluster theo host, path, TLS và policy | North-south traffic | Không tự quản lý toàn bộ vòng đời rollout |
| Service mesh | Quản lý giao tiếp service-to-service, identity, mTLS, telemetry và traffic policy | East-west traffic; có thể tích hợp ingress gateway | Không mặc định thay thế rollout controller |
| Progressive rollout controller | Điều phối các bước deploy, phân tích metric, pause, promote và abort | Vòng đời release | Cần một traffic router/metric provider tương thích để chia traffic và đánh giá |

### 3.1. Kubernetes Service

Service cung cấp endpoint ổn định cho một nhóm Pod được chọn bằng label selector. Nó hữu ích cho giao tiếp nội bộ và phân phối traffic tới các endpoint đủ điều kiện.

Các loại thường gặp:

- `ClusterIP`: truy cập trong cluster.
- `NodePort`: mở một port trên node.
- `LoadBalancer`: yêu cầu tích hợp load balancer từ cloud/platform.
- `ExternalName`: ánh xạ tên Service tới DNS bên ngoài.

Service thông thường không cung cấp traffic weight giữa hai phiên bản ứng dụng theo tỷ lệ phần trăm. Nếu có hai Service trỏ tới hai Deployment khác nhau, việc chọn backend cần được thực hiện bởi một lớp routing hoặc cơ chế điều phối riêng.

### 3.2. Ingress và Ingress Controller

Ingress là API mô tả quy tắc HTTP/HTTPS inbound như hostname, path và backend Service. Một Ingress Controller quan sát resource và thực sự cấu hình proxy/load balancer tương ứng.

Cần phân biệt:

- **Ingress resource:** khai báo route.
- **Ingress Controller:** thực thi route trên NGINX, cloud load balancer hoặc implementation khác.

Tạo Ingress resource mà cluster không có controller phù hợp sẽ không tự tạo ra đường truy cập hoạt động.

Ingress phù hợp khi cần:

- Một điểm vào HTTP/HTTPS cho nhiều service.
- Host-based hoặc path-based routing.
- TLS termination.
- Một số policy L7 như redirect, header hoặc authentication integration tùy controller.
- Kết nối từ external load balancer vào Kubernetes Service.

API Ingress đã ổn định nhưng tập trung vào mô hình routing cơ bản. Với nhu cầu routing nâng cao và mở rộng theo role, Gateway API là lựa chọn nên đánh giá cho thiết kế mới. Tính năng thực tế vẫn phụ thuộc Gateway controller được cài đặt và mức hỗ trợ của implementation.

### 3.3. Gateway API

Gateway API mô hình hóa việc tiếp nhận và định tuyến traffic bằng các resource như:

- `GatewayClass`: loại implementation cung cấp Gateway.
- `Gateway`: listener, port, protocol, hostname và cấu hình điểm vào.
- `HTTPRoute`: quy tắc match và route HTTP.
- `GRPCRoute`, `TCPRoute` hoặc loại route khác: tùy API version và implementation hỗ trợ.

Gateway API tách vai trò platform/network owner và application owner rõ hơn trong nhiều mô hình tổ chức. Ví dụ platform team quản lý Gateway/listener, còn application team quản lý HTTPRoute gắn với service của họ.

Gateway API có thể biểu diễn weighted backend bằng `weight` trong `backendRefs`. Tuy vậy, cần kiểm tra controller thực tế có hỗ trợ route type, filter, cross-namespace reference và tính năng cần dùng hay không. Có API resource không đồng nghĩa mọi implementation đều hỗ trợ mọi tính năng.

### 3.4. Service mesh

Service mesh cung cấp lớp quản lý giao tiếp giữa service, thường gồm data plane proxy hoặc node-level dataplane và control plane.

Các khả năng phổ biến:

- Service identity và mTLS.
- Policy giao tiếp service-to-service.
- Retry, timeout, circuit breaking tùy implementation.
- Telemetry request, latency và error.
- Traffic split/weight giữa các subset hoặc destination.
- Fault injection và traffic mirroring cho kiểm thử có kiểm soát.
- Egress policy và một số chức năng ingress gateway.

Mesh hữu ích khi nhiều service cần chính sách giao tiếp và bảo mật đồng nhất. Mesh không tự động cần thiết cho mọi cluster. Nếu chỉ có một vài service đơn giản, chi phí proxy, certificate lifecycle, control plane, policy và debug có thể lớn hơn lợi ích.

### 3.5. Progressive rollout controller

Kubernetes Deployment native hỗ trợ các chiến lược `Recreate` và `RollingUpdate`. Nó quản lý ReplicaSet, số replica, readiness và tiến trình thay Pod. Nó không tự phân tích business metric để quyết định Canary promotion và không cung cấp traffic weight L7 giữa hai phiên bản.

Progressive delivery controller bổ sung vòng đời rollout có bước, ví dụ:

- Tạo hoặc cập nhật Candidate.
- Chờ readiness và health check.
- Chuyển một phần traffic.
- Chạy Analysis/metric query.
- Pause để người vận hành phê duyệt.
- Tăng weight theo từng bước.
- Abort hoặc promote khi gate đạt.

Ví dụ hệ sinh thái gồm Argo Rollouts và Flagger. Các controller này cần tích hợp với traffic router như Ingress Controller, Gateway API implementation hoặc service mesh, và có thể cần metrics provider như Prometheus. Chúng không tự tạo ra năng lực weighted routing nếu router bên dưới không hỗ trợ.

## 4. Khi nào cần Ingress hoặc Gateway?

Cần Ingress/Gateway khi ứng dụng cần một điểm vào HTTP/HTTPS được quản lý trong cluster, với hostname, path, TLS hoặc policy tập trung.

### 4.1. Nhu cầu north-south traffic

Ví dụ:

- `api.example.com` route tới API Service.
- `shop.example.com` route tới frontend Service.
- `/payments` route tới payment Service.
- TLS termination và certificate management.
- Chuyển hướng HTTP sang HTTPS.
- Rate limit hoặc authentication integration theo policy của controller.
- Tách public route và internal route.

Nếu ứng dụng chỉ giao tiếp nội bộ trong cluster và không cần HTTP entrypoint, Ingress có thể không cần thiết. Nếu chỉ expose TCP service, cần xem xét Service LoadBalancer, Gateway API TCPRoute hoặc giải pháp L4 phù hợp thay vì cố dùng HTTP Ingress.

### 4.2. Ingress có làm được Canary không?

Một số Ingress Controller cung cấp tính năng Canary thông qua annotation hoặc cấu hình riêng. Khi đó có thể route một phần request tới Service Candidate.

Tuy nhiên:

- Weighted Canary không phải hành vi portable được đảm bảo bởi mọi Ingress Controller.
- Annotation của một controller có thể không hoạt động trên controller khác.
- Cần kiểm tra cách chia weight, cookie/header affinity và cách xử lý session.
- Phải xác minh traffic thật đã tới Candidate trước khi đọc metric.
- Cần xác định ai cập nhật weight và ai sở hữu Ingress resource.

Nếu rollout controller sẽ tự thay annotation/route, cần tích hợp chính thức hoặc quy ước ownership rõ. Không để GitOps liên tục ghi đè weight do rollout controller cập nhật.

### 4.3. Khi nào Gateway API đáng cân nhắc?

Gateway API phù hợp để đánh giá khi:

- Muốn mô hình route có cấu trúc rõ và tách quyền giữa platform/application team.
- Cần nhiều loại route/protocol hơn mô hình Ingress cơ bản.
- Cần weighted backend và muốn dùng API chuẩn hóa.
- Muốn quản lý listener, hostname, route attachment và policy theo mô hình Gateway.
- Đang thiết kế kiến trúc routing mới và implementation hỗ trợ đã đủ trưởng thành.

Không chuyển đổi chỉ vì tên API mới hơn. Kiểm tra controller support, conformance, observability, policy integration, migration effort và năng lực vận hành trước.

## 5. Khi nào cần Service Mesh?

Service mesh giải quyết chủ yếu giao tiếp giữa các workload. Một dấu hiệu cần mesh xuất hiện khi nhiều service cần chính sách đồng nhất và đội vận hành khó triển khai chúng riêng lẻ trong từng ứng dụng.

### 5.1. Tín hiệu cho thấy mesh có giá trị

- Nhiều service cần mTLS và service identity.
- Cần policy allow/deny giữa namespace hoặc workload.
- Cần telemetry latency/error theo service call.
- Cần retry/timeout/circuit breaking nhất quán.
- Cần traffic split cho service-to-service Canary.
- Cần traffic mirroring giữa các phiên bản nội bộ.
- Nhiều team đang tự triển khai logic network giống nhau và khó kiểm soát.
- Có yêu cầu bảo mật east-west mà NetworkPolicy L3/L4 chưa đáp ứng.

### 5.2. Mesh không tự động cần cho traffic inbound

Một service mesh có thể cung cấp ingress gateway, nhưng mesh và ingress gateway vẫn cần được cấu hình. Nếu tổ chức đã có Ingress/Gateway Controller để nhận traffic ngoài cluster, có thể tiếp tục dùng nó và chỉ đưa traffic nội bộ qua mesh.

Kiến trúc có thể là:

~~~text
External client
     |
     v
Cloud LB / WAF
     |
     v
Ingress or Gateway
     |
     v
Frontend Service
     |
     v
Mesh dataplane
     |
     v
Backend Service
~~~

Cần tránh nhiều lớp proxy cùng thực hiện TLS termination, retry hoặc timeout mà không có chủ sở hữu rõ. Hai lớp retry có thể khuếch đại request; timeout ở gateway và mesh không khớp có thể cắt request trước khi backend hoàn thành.

### 5.3. Chi phí và rủi ro vận hành của mesh

Trước khi cài mesh, đánh giá:

- CPU/memory và latency do proxy/dataplane.
- Cách sidecar injection hoặc ambient dataplane được quản lý.
- Control plane availability và upgrade.
- Certificate issuance, rotation và trust root.
- Policy mặc định khi control plane lỗi.
- Khả năng debug request qua nhiều proxy.
- Compatibility với protocol, WebSocket, gRPC và streaming.
- Tác động tới observability, tracing và cardinality.
- Đường migration, rollback hoặc tắt mesh.

Mesh làm tăng khả năng kiểm soát east-west traffic nhưng cũng thêm một lớp hạ tầng cần vận hành liên tục.

## 6. Khi nào cần rollout controller bổ sung?

Kubernetes Deployment native đủ cho nhiều workload. Hãy bổ sung progressive rollout controller khi yêu cầu phát hành vượt quá việc thay Pod theo số lượng và health check cơ bản.

### 6.1. Deployment native đã đủ khi

- Chỉ cần Recreate hoặc Rolling Update.
- Readiness/liveness/startup probe phản ánh chính xác sức khỏe Pod.
- Không cần chia traffic theo tỷ lệ giữa hai version.
- Có thể rollback bằng revision/manifest và quy trình rõ.
- Không cần tự động phân tích SLO/business metric theo release.
- Một pipeline đơn giản có thể kiểm tra rollout status và smoke test.

### 6.2. Dấu hiệu cần progressive delivery

- Muốn Canary 1%, 5%, 10%, 25%, 50%, 100%.
- Muốn pause giữa các bước để quan sát hoặc phê duyệt.
- Muốn tự động abort khi error rate/latency/burn rate vượt ngưỡng.
- Muốn Blue-Green với bước pre-promotion và post-promotion analysis.
- Muốn phân biệt Stable/Candidate trong metric.
- Muốn tích hợp analysis template, metric provider và rollback policy.
- Nhiều service cần cùng một chuẩn progressive rollout.
- Manual weight changes đang dễ sai hoặc khó audit.

### 6.3. Rollout controller không thay router

Controller điều phối trạng thái release. Traffic router thực hiện việc chuyển request tới backend. Metrics provider cung cấp tín hiệu phân tích.

~~~text
Progressive rollout controller
       |                    |
       v                    v
Traffic router          Metrics provider
(Ingress/Gateway/Mesh)  (Prometheus etc.)
       |                    |
       v                    v
Stable + Candidate      Analysis result
       |                    |
       +---------+----------+
                 |
                 v
         Pause / Promote / Abort
~~~

Nếu thiếu router hỗ trợ weighted traffic, controller không thể tạo Canary theo phần trăm request chỉ bằng cách tăng replica. Nếu thiếu metric phân biệt version, controller có thể đánh giá nhầm cả Stable lẫn Candidate thành một nhóm.

## 7. Ma trận lựa chọn nhanh

| Nhu cầu | Kubernetes native | Ingress/Gateway | Service mesh | Rollout controller |
|---|---|---|---|---|
| Service nội bộ đơn giản | Đủ | Không bắt buộc | Không bắt buộc | Không bắt buộc |
| Expose HTTP/HTTPS bên ngoài | Service + Pod | Cần | Có thể cung cấp gateway nhưng không bắt buộc | Không |
| Host/path/TLS routing | Một phần qua Service type phù hợp | Phù hợp | Có thể tích hợp ingress gateway | Không trực tiếp |
| mTLS giữa nhiều service | Không có sẵn ở lớp Service | Không phải mục tiêu chính | Phù hợp | Không |
| Retry/timeout policy east-west | Phần lớn do app/client | Một số policy inbound tùy controller | Phù hợp | Không |
| Blue-Green với switch backend | Có thể làm thủ công bằng Service selector | Có thể route tới Blue/Green | Có thể route giữa destination | Hữu ích để điều phối |
| Canary theo traffic weight | Không có sẵn ở Deployment | Có nếu controller hỗ trợ | Có nếu mesh hỗ trợ | Điều phối step/analysis |
| Tự động promotion theo SLO | Pipeline tự viết | Cung cấp route, không tự đánh giá SLO | Cung cấp telemetry/traffic policy | Phù hợp |
| Internal service traffic mirroring | Không có sẵn ở Service | Không phải mục tiêu chính | Có thể hỗ trợ | Có thể điều phối tùy tích hợp |

## 8. Liên hệ với bốn chiến lược triển khai

### 8.1. Recreate

Recreate dừng Pod cũ trước khi tạo Pod mới. Deployment native đã hỗ trợ chiến lược này.

Thường không cần rollout controller riêng nếu:

- Có thể chấp nhận downtime.
- Thời gian startup đã đo.
- Readiness và smoke test đủ để xác nhận service trở lại.
- Có runbook khôi phục rõ.

Ingress/Gateway vẫn cần nếu ứng dụng phải nhận traffic từ bên ngoài. Service mesh chỉ cần nếu giao tiếp nội bộ có yêu cầu riêng. Recreate không tự cần mesh hay Canary controller.

### 8.2. Rolling Update

Rolling Update thay Pod theo từng đợt và đợi replica mới Available. Deployment native hỗ trợ:

- `maxSurge`.
- `maxUnavailable`.
- `minReadySeconds`.
- `progressDeadlineSeconds`.
- `readinessProbe` và các probe khác.

Với ứng dụng thông thường, đây thường là lựa chọn đủ dùng. Cần bổ sung rollout controller khi muốn phân tích metric theo release và tự động quyết định tiếp tục/dừng. Ingress/Gateway không bắt buộc để Rolling Update nội bộ hoạt động, nhưng thường cần cho inbound traffic.

### 8.3. Blue-Green

Blue-Green chạy hai phiên bản độc lập và chuyển traffic từ Blue sang Green.

Có thể dùng:

- Hai Deployment và hai Service.
- Ingress/Gateway route đổi backend.
- Service mesh route đổi destination.
- Rollout controller để điều phối pre-promotion analysis, cutover và rollback.

Nếu chỉ dùng Service selector để switch, cần hiểu selector update có thể ảnh hưởng mọi traffic cùng lúc. Nếu cần test Green riêng, tạo route/host nội bộ có kiểm soát và xác nhận test thực sự chạm Green.

### 8.4. Canary

Canary chuyển một phần traffic sang Candidate và tăng dần theo kết quả quan sát.

Thường cần ba năng lực:

1. Backend Stable và Candidate được phân biệt.
2. Traffic router có thể chia weight/header/cookie theo yêu cầu.
3. Metrics/analysis có thể đánh giá Candidate riêng.

Ingress Controller có thể đáp ứng nếu có tính năng Canary tương ứng. Gateway API có thể cung cấp weighted backend nếu implementation hỗ trợ. Service mesh có thể chia traffic nội bộ hoặc ingress theo route policy. Rollout controller giúp điều phối step, analysis, pause và abort.

Không có một kiến trúc duy nhất đúng cho mọi cluster. Chọn router theo vị trí traffic cần kiểm soát, rồi chọn controller nếu cần tự động hóa vòng đời progressive release.

## 9. Ví dụ: Ingress cho HTTP inbound

Ví dụ Ingress cơ bản route hostname tới Service:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout-api
  namespace: production
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - checkout.example.com
      secretName: checkout-tls
  rules:
    - host: checkout.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: checkout-api
                port:
                  number: 8080
~~~

Manifest cần Ingress Controller tương ứng với class đã khai báo. Secret TLS phải tồn tại và chứa certificate phù hợp. Ingress này chỉ minh họa route cơ bản; không có weighted Canary.

Một số controller hỗ trợ Canary qua annotation riêng. Cần đọc tài liệu implementation đang chạy và kiểm thử hành vi trước khi để rollout controller tự thay weight.

## 10. Ví dụ: Gateway API weighted route

Ví dụ HTTPRoute chia traffic giữa hai Service:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-api
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 8080
          weight: 90
        - name: checkout-canary
          port: 8080
          weight: 10
~~~

Trong ví dụ, tỷ lệ weight thể hiện ý định chia traffic 90/10. Cần xác minh Gateway controller hỗ trợ API version và weighted backend refs; hành vi thực tế còn phụ thuộc request distribution, session affinity và implementation. Với sticky session, một nhóm user có thể tiếp tục tới cùng backend nên tỷ lệ quan sát theo request không nhất thiết đúng 90/10 ở mọi cửa sổ.

Nếu rollout controller quản lý weight, không để một GitOps process khác liên tục ghi đè HTTPRoute về 100/0. Có thể quản lý các field tĩnh trong Git và giao quyền cập nhật weight cho rollout controller theo mô hình ownership được tài liệu hóa.

## 11. Ví dụ: service mesh traffic split

Trong mesh, routing có thể chia request nội bộ giữa hai destination hoặc subset. Ví dụ khái niệm theo Istio:

~~~yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout-api
  namespace: production
spec:
  hosts:
    - checkout-api
  http:
    - route:
        - destination:
            host: checkout-api
            subset: stable
          weight: 90
        - destination:
            host: checkout-api
            subset: canary
          weight: 10
~~~

Để ví dụ hoạt động, mesh cần cấu hình destination/subset tương ứng, thường qua DestinationRule và workload labels. Đây là cấu hình theo Istio, không phải API chuẩn của Kubernetes hay mọi service mesh.

Traffic split chỉ áp dụng với request đi qua dataplane mesh và route tương ứng. Request bypass proxy, direct Pod IP hoặc egress ngoài mesh có thể không tuân theo policy này. Cần xác minh injection/dataplane enrollment và route thực tế.

## 12. Ví dụ: rollout controller điều phối Canary

Một progressive delivery controller có thể mô tả các bước tăng traffic và thời gian phân tích. Pseudocode sau mô tả ý tưởng:

~~~yaml
steps:
  - setWeight: 5
  - pause:
      duration: 5m
  - analysis:
      template: checkout-canary-health
  - setWeight: 20
  - pause:
      duration: 10m
  - analysis:
      template: checkout-canary-health
  - setWeight: 50
  - analysis:
      template: checkout-canary-health
  - setWeight: 100
~~~

Đây là mô tả khái niệm, không phải manifest dùng nguyên trạng cho một controller cụ thể. Argo Rollouts, Flagger và các controller khác có schema, traffic routing integration và analysis resource riêng.

Một policy tốt nên có:

- Minimum sample cho từng metric.
- Observation window đủ dài.
- Error rate/latency hard threshold.
- Business correctness gate.
- Timeout và giới hạn pause.
- Hành động khi metric provider mất dữ liệu.
- Abort/rollback destination rõ.
- Người có quyền resume thủ công khi policy yêu cầu.

## 13. Những giới hạn thường gặp khi kết hợp controller

### 13.1. Hai controller cùng sở hữu một field

Ví dụ GitOps liên tục ghi weight về 100/0 trong khi rollout controller thay đổi 90/10. Kết quả là traffic dao động hoặc Canary không nhận đúng weight.

Cách xử lý:

- Chỉ định owner cho từng resource/field.
- Dùng cơ chế ignore/diff policy có phạm vi hẹp nếu phù hợp.
- Tách manifest tĩnh và field động.
- Kiểm tra managed fields hoặc controller status.
- Không force ownership để che conflict.

### 13.2. Readiness không đồng nghĩa traffic split đã hoạt động

Pod Candidate Ready chỉ chứng minh probe đã đạt. Nó không chứng minh Ingress/Gateway/Mesh đã route request tới Candidate.

Cần xác minh bằng:

- Response version/build ID ở route test được bảo vệ.
- Metric label track/version.
- Trace thể hiện destination thực tế.
- Router status/config.
- Request count riêng của Candidate.

### 13.3. Metric không phân biệt Stable và Candidate

Nếu Prometheus query chỉ đo tổng service, Stable chiếm 95% traffic có thể che regression ở Canary. Gắn version/track vào metric và kiểm tra denominator/traffic mix.

### 13.4. Retry có thể khuếch đại lỗi

Gateway, mesh và application đều có thể retry. Nếu mỗi lớp retry độc lập, một request lỗi có thể tạo nhiều lần gọi backend và làm tải tăng mạnh. Xác định một chiến lược retry có owner, giới hạn attempt và deadline tổng.

### 13.5. Session affinity làm lệch tỷ lệ Canary

Cookie/header affinity có thể giữ user ở một backend trong thời gian dài. Weight 10% không nhất thiết có nghĩa 10% user hoặc 10% transaction trong mọi cohort. Phân tích theo user/tenant/transaction và cân nhắc cách router phân phối.

### 13.6. Cross-region routing không tự được giải quyết

Ingress/Gateway ở một cluster không tự điều phối toàn bộ traffic multi-region. Cần global load balancer/DNS/failover layer và quy tắc health/routing ở cấp vùng. Rollout controller thường quản lý phạm vi cluster/application; phải xác định rõ phạm vi promotion liên vùng.

## 14. Cây quyết định chọn thành phần

~~~text
Ứng dụng cần traffic từ bên ngoài cluster?
  |
  +-- Không --> Service/Deployment native có thể đủ
  |
  +-- Có --> Cần HTTP/HTTPS host/path/TLS?
               |
               +-- Có --> Ingress hoặc Gateway API
               |
               +-- Không --> Service LoadBalancer / Gateway L4 phù hợp

Nhiều service cần mTLS, identity, policy và telemetry east-west?
  |
  +-- Không --> Chưa cần service mesh chỉ vì deploy
  |
  +-- Có --> Đánh giá service mesh và chi phí vận hành

Cần chia traffic theo weight hoặc header giữa Stable/Candidate?
  |
  +-- Không --> Deployment RollingUpdate có thể đủ
  |
  +-- Có --> Chọn router hỗ trợ split:
               Ingress controller / Gateway API / Service mesh

Cần tự động phân tích metric, pause, promote, abort?
  |
  +-- Không --> Pipeline và quy trình thủ công có thể đủ
  |
  +-- Có --> Progressive rollout controller + router + metrics
~~~

## 15. Các kịch bản kiến trúc tham khảo

### Kịch bản A — Một API nội bộ, ba replica

Yêu cầu: service chỉ được gọi trong cluster, deploy theo Rolling Update, có readiness probe và rollback khi rollout fail.

Kiến trúc phù hợp:

- Deployment native.
- ClusterIP Service.
- Startup/readiness/liveness probe.
- CI pipeline kiểm tra rollout status và smoke test nội bộ.

Chưa có lý do rõ để thêm Ingress, mesh hoặc rollout controller.

### Kịch bản B — Public API có nhiều hostname

Yêu cầu: public HTTPS, nhiều domain, path routing tới các Service, certificate và policy inbound tập trung.

Kiến trúc phù hợp:

- Deployment + Service.
- Ingress Controller hoặc Gateway API.
- TLS/certificate management.
- Monitoring ở gateway và application.

Service mesh chỉ được bổ sung nếu có nhu cầu east-west độc lập.

### Kịch bản C — Nhiều microservice cần mTLS

Yêu cầu: hàng chục service giao tiếp nội bộ, cần workload identity, mTLS, policy và telemetry thống nhất.

Kiến trúc có thể cân nhắc:

- Service mesh cho east-west.
- Ingress/Gateway cho north-south nếu cần.
- Deployment native cho rollout đơn giản.
- Progressive rollout controller nếu cần Canary/Blue-Green tự động.

Mesh không bắt buộc phải sở hữu mọi route inbound; có thể tích hợp với Gateway/Ingress hiện có.

### Kịch bản D — Checkout cần Canary theo SLO

Yêu cầu: release pricing mới bắt đầu ở 5%, tăng dần theo error rate, p95 latency và amount mismatch; tự động abort khi vi phạm.

Kiến trúc cần:

- Stable và Candidate riêng.
- Ingress/Gateway hoặc mesh có weighted routing.
- Metric phân biệt track/version.
- Progressive rollout controller có analysis và abort.
- Business correctness metric độc lập với HTTP health.
- Runbook rollback và đối soát side effect.

Chỉ có Ingress không đủ để tự động phân tích SLO; chỉ có rollout controller cũng không đủ nếu không có traffic router và metric provider.

## 16. Đánh giá chi phí trước khi thêm một lớp hạ tầng

| Tiêu chí | Ingress/Gateway | Service mesh | Rollout controller |
|---|---|---|---|
| Mục tiêu | Entry routing | Service-to-service policy | Release orchestration |
| Thành phần vận hành | Controller, load balancer, certificate | Control plane, dataplane, certificates | Controller, CRD, analysis provider, router integration |
| Tác động tài nguyên | Proxy/LB và controller | Proxy/node dataplane, control plane | Thường nhẹ hơn mesh nhưng tăng control-plane/CRD |
| Rủi ro cấu hình | Route/TLS/policy sai | mTLS/policy/timeout/retry sai | Promotion/abort/ownership sai |
| Debug | DNS, TLS, route, backend | Nhiều hop và proxy | Phân tích trạng thái rollout và metric |
| Giá trị nổi bật | Quản lý inbound | Bảo mật/quan sát east-west | Progressive delivery có kiểm soát |

Trước khi triển khai, trả lời:

- Ai trực và nâng cấp controller?
- Ai sở hữu Gateway/VirtualService/HTTPRoute?
- Ai phê duyệt policy và quyền cross-namespace?
- Certificate được cấp/rotate ở đâu?
- Metrics provider có sẵn và đáng tin cậy không?
- Nếu controller down, traffic hiện tại có tiếp tục hoạt động không?
- Nếu route config sai, có đường khôi phục độc lập không?
- Có thể kiểm thử và rollback controller upgrade không?

Không thêm thành phần nếu chưa có owner và runbook vận hành.

## 17. Runbook: lựa chọn và kiểm tra traffic router cho Canary

**Bối cảnh:** checkout-api cần chuyển 10% request sang v2. Cluster đang có Ingress Controller; chưa có service mesh hoặc progressive rollout controller.

### Bước 1 — Xác định phạm vi

- Traffic cần split là inbound từ client hay east-west từ service khác?
- Chỉ checkout-api hay nhiều service?
- Có yêu cầu mTLS hoặc policy nội bộ không?
- Có cần tự động pause/promote/abort không?
- Metric nào phân biệt v1 và v2?

### Bước 2 — Kiểm tra router hiện có

- Xác định Ingress Controller implementation/version.
- Kiểm tra có hỗ trợ weighted Canary và cách cấu hình.
- Kiểm tra cookie/header affinity.
- Xác minh route tới Service Candidate.
- Kiểm tra cách GitOps quản lý annotation/weight.

Nếu Ingress hiện tại đáp ứng split và pipeline có thể kiểm soát promotion, chưa cần mesh chỉ để làm Canary.

### Bước 3 — Tạo Candidate riêng

- Tạo Deployment v2 và Service Candidate.
- Gắn label/version rõ ràng.
- Đảm bảo readiness probe đúng.
- Kiểm tra capacity và database compatibility.
- Tạo route test nội bộ để xác minh Candidate.

### Bước 4 — Chuyển traffic và quan sát

- Chuyển weight 5% trước, không mở thẳng 10% nếu chưa có baseline.
- Xác minh request thực sự đến Candidate.
- So sánh error ratio, p95/p99 và business correctness với Stable.
- Chờ đủ sample.
- Pause nếu metric INCONCLUSIVE hoặc telemetry thiếu.

### Bước 5 — Quyết định

- PASS: tăng weight theo policy.
- FAIL: abort và chuyển traffic về Stable.
- INCONCLUSIVE: giữ weight, sửa telemetry hoặc thu thêm mẫu.
- Ghi release ID, weight, metric window và người phê duyệt.

### Bước 6 — Đánh giá có cần controller không

Nếu quy trình cần nhiều bước, analysis lặp lại, approval, auto-abort và audit, đánh giá progressive rollout controller. Chỉ thêm mesh nếu cần kiểm soát east-west hoặc các tính năng mesh khác.

## 18. Bài thực hành: chọn kiến trúc cho bốn dịch vụ

**Bối cảnh:** một cluster có bốn workload:

- frontend public cần HTTPS và host routing.
- checkout-api được gọi từ frontend và order-service.
- payment-worker chỉ xử lý queue nội bộ.
- pricing-api cần Canary vì thay đổi công thức giá có rủi ro cao.

### Nhiệm vụ

1. Xác định workload nào cần inbound Gateway/Ingress.
2. Xác định giao tiếp nào là north-south và east-west.
3. Quyết định liệu toàn bộ cluster có cần service mesh hay chỉ một số workload.
4. Thiết kế Stable/Candidate Service cho pricing-api.
5. Chọn Ingress annotation, Gateway API weighted route hoặc mesh route phù hợp với traffic path.
6. Xác định có cần rollout controller hay pipeline thủ công đủ.
7. Đặt metric gate cho error ratio, p95 và amount/price correctness.
8. Xác định controller nào sở hữu HTTPRoute/VirtualService/Ingress weight.
9. Mô phỏng GitOps ghi đè weight do rollout controller thay đổi.
10. Mô phỏng router hỗ trợ weight nhưng metric provider không phân biệt Candidate.
11. Đánh giá CPU/memory/latency và vận hành nếu bổ sung mesh.
12. Viết runbook pause, promote, abort và rollback.

### Ma trận quyết định mẫu

| Workload | Entry requirement | East-west requirement | Rollout requirement | Thành phần có thể chọn |
|---|---|---|---|---|
| frontend | Public HTTPS, host/path | Gọi checkout-api | Rolling Update | Ingress/Gateway + Deployment |
| checkout-api | Có thể chỉ internal hoặc public qua Gateway | Gọi payment/order | Rolling Update/Blue-Green tùy rủi ro | Service + Deployment; mesh nếu có yêu cầu policy |
| payment-worker | Không cần public ingress | Queue/database | Rolling Update, drain job | Deployment/Service nội bộ; mesh nếu cần identity/policy |
| pricing-api | Route nội bộ hoặc qua Gateway | Nhiều caller | Canary theo metric | Weighted router + rollout controller + metrics |

### Câu hỏi tự kiểm tra

1. **Tạo Ingress resource có đủ để expose ứng dụng không?**  
   *Không. Cluster cần Ingress Controller tương ứng để thực thi resource.*

2. **Ingress có mặc định hỗ trợ weighted Canary không?**  
   *Không. Khả năng này phụ thuộc Ingress Controller hoặc tính năng của Gateway implementation.*

3. **Service mesh có thay thế rollout controller không?**  
   *Không. Mesh có thể cung cấp traffic policy và telemetry; rollout controller điều phối các bước phát hành và quyết định promotion/abort.*

4. **Kubernetes Deployment native có tự phân tích SLO để tăng Canary weight không?**  
   *Không. Deployment hỗ trợ Recreate/RollingUpdate; progressive analysis cần pipeline/controller và metric integration.*

5. **Khi nào chưa cần service mesh?**  
   *Khi số service ít, giao tiếp đơn giản và chưa có yêu cầu east-west về identity, mTLS, policy hoặc telemetry mà nền tảng hiện tại không đáp ứng.*

6. **Nếu rollout controller và GitOps cùng sửa weight thì sao?**  
   *Có thể xảy ra drift và ghi đè qua lại; phải xác định ownership của resource/field và cấu hình sync policy phù hợp.*

## 19. Checklist trước khi bổ sung Ingress, Mesh hoặc Rollout Controller

**Traffic path**

- [ ] Đã phân loại north-south và east-west traffic.
- [ ] Xác định protocol HTTP, HTTPS, gRPC, TCP hoặc streaming.
- [ ] Xác định điểm TLS termination và certificate owner.
- [ ] Biết request có đi qua proxy/dataplane nào.
- [ ] Có cách xác minh backend/version nhận request.

**Ingress/Gateway**

- [ ] Có controller/implementation và version được hỗ trợ.
- [ ] Host/path/listener/route ownership rõ.
- [ ] TLS, DNS, WAF và network policy được kiểm tra.
- [ ] Weighted routing/filters được xác minh nếu cần Canary.
- [ ] Có quy trình review diff và rollback route.

**Service mesh**

- [ ] Có nhu cầu east-west cụ thể như mTLS, identity, policy hoặc telemetry.
- [ ] Đánh giá tài nguyên, latency và compatibility.
- [ ] Có owner cho control plane, dataplane và certificate lifecycle.
- [ ] Retry/timeout không bị nhân đôi giữa các lớp.
- [ ] Có cách debug traffic và thoát/rollback mesh.

**Progressive rollout**

- [ ] Stable/Candidate được phân biệt.
- [ ] Router hỗ trợ cách split mong muốn.
- [ ] Metric có label version/track và denominator đúng.
- [ ] Analysis có minimum sample và observation window.
- [ ] Có PASS/FAIL/INCONCLUSIVE và hành động tương ứng.
- [ ] Có pause, promote, abort và rollback.
- [ ] Ownership giữa GitOps và rollout controller không xung đột.

**Vận hành**

- [ ] Có người trực, runbook và quy trình nâng cấp.
- [ ] Có kiểm tra failure mode khi controller/metrics/router lỗi.
- [ ] Không thêm lớp hạ tầng nếu chưa có yêu cầu và owner.
- [ ] Có staging/rehearsal để kiểm tra cutover.
- [ ] Đo chi phí tài nguyên và độ trễ sau khi triển khai.

**Kết luận:** Ingress/Gateway quản lý đường traffic đi vào cluster; service mesh quản lý giao tiếp và policy giữa các service; progressive rollout controller điều phối các bước phát hành và quyết định promotion/abort dựa trên health và metric. Kubernetes Service/Deployment native vẫn là nền tảng đủ dùng cho nhiều workload có Rolling Update đơn giản. Chỉ bổ sung lớp mới khi có yêu cầu rõ về routing, east-west security/observability hoặc progressive delivery; đồng thời xác định router, metric provider và controller nào sở hữu từng resource/field để tránh xung đột reconcile.
