# Xác định điểm kiểm soát lưu lượng tại DNS, load balancer, gateway hoặc service mesh

Một request đi từ người dùng tới ứng dụng có thể đi qua nhiều lớp mạng và proxy: DNS phân giải tên miền, load balancer chọn máy chủ hoặc backend, gateway áp dụng chính sách HTTP/API, rồi service mesh điều phối giao tiếp giữa các service bên trong hệ thống. Mỗi lớp có khả năng quan sát và điều khiển khác nhau. Chọn đúng điểm kiểm soát giúp triển khai Blue-Green hoặc Canary có phạm vi rõ ràng, đồng thời tránh đặt cùng một quy tắc ở nhiều nơi khiến hành vi khó dự đoán.

Điểm kiểm soát phù hợp phụ thuộc vào câu hỏi cần trả lời: muốn chuyển người dùng giữa các region, chọn một kết nối TCP, định tuyến một HTTP request theo header, hay điều phối lời gọi từ service này sang service khác? DNS phù hợp với quyết định ở mức tên miền và phân giải; load balancer xử lý phân phối kết nối/request ở biên; gateway hiểu ngữ nghĩa HTTP/API; service mesh điều khiển lưu lượng service-to-service. Các lớp có thể phối hợp, nhưng không thay thế hoàn toàn cho nhau.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả vai trò và giới hạn của DNS, load balancer, gateway và service mesh.
2. Phân biệt điều khiển traffic ở lớp DNS, L4, L7 và lớp giao tiếp nội bộ giữa service.
3. Chọn điểm routing theo phạm vi ảnh hưởng, độ chi tiết của rule, nguồn identity và yêu cầu rollback.
4. Theo dõi đường đi request trong Kubernetes từ DNS/Service đến Ingress/Gateway và mesh proxy.
5. Xác minh traffic thực tế sau khi thay đổi selector, weight hoặc route.
6. Phát hiện các lỗi thường gặp như DNS cache, connection reuse, health check sai, header giả mạo và nhiều lớp routing xung đột.

## 1. Nhìn request theo từng lớp

Một request từ trình duyệt đến ứng dụng có thể đi qua chuỗi sau:

```mermaid
flowchart TD
    C[Client / Browser] --> D[DNS resolver]
    D --> E[Public IP / Edge endpoint]
    E --> L[Load balancer]
    L --> G[Ingress / API Gateway]
    G --> S[Kubernetes Service]
    S --> P[Pod / Application]
    P --> M[Service mesh sidecar hoặc node proxy]
    M --> N[Downstream Service]
```

Sơ đồ là một luồng khái quát. Trong một hệ thống cụ thể, một số thành phần có thể gộp vào nhau: cloud load balancer có thể kết thúc TLS và thực hiện L7 routing; Gateway có thể được cài cùng service mesh; Kubernetes Service có thể được triển khai bằng kube-proxy, IPVS hoặc eBPF dataplane. Không phải request nào cũng đi qua tất cả các thành phần.

Hai hướng traffic thường được phân biệt:

- **North-South traffic:** lưu lượng đi từ bên ngoài vào hệ thống hoặc từ hệ thống ra ngoài. DNS, edge load balancer, Ingress và API gateway thường tham gia.
- **East-West traffic:** lưu lượng giữa các service hoặc workload bên trong hệ thống. Kubernetes Service và service mesh thường tham gia.

Điểm kiểm soát nên được chọn theo nơi có đủ ngữ cảnh để ra quyết định. Nếu muốn chọn region cho người dùng toàn cầu, DNS hoặc global traffic manager có thể phù hợp. Nếu muốn route theo HTTP header sau xác thực, gateway L7 là điểm tự nhiên hơn. Nếu muốn điều phối lời gọi từ `orders-api` tới `pricing-service`, service mesh có thể phù hợp.

## 2. DNS: điều khiển ở mức tên miền và endpoint

### 2.1. DNS làm gì?

DNS phân giải tên như `api.example.com` thành địa chỉ IP hoặc một tên khác. Khi người dùng truy cập hostname, resolver hỏi DNS và nhận câu trả lời theo record đã cấu hình. Hệ thống có thể dùng DNS để:

- Trỏ hostname tới một load balancer hoặc edge endpoint.
- Phân phối câu trả lời giữa nhiều IP hoặc region.
- Chọn endpoint theo vị trí địa lý, độ trễ hoặc health check nếu DNS provider hỗ trợ.
- Thực hiện failover ở mức endpoint khi một region hoặc load balancer không khỏe.
- Tách hostname cho môi trường production, preview hoặc disaster recovery.

Ví dụ kiến trúc:

```text
api.example.com
       |
       v
  DNS / Traffic Manager
       |
       +----> LB region-a (active)
       |
       +----> LB region-b (standby hoặc active)
```

### 2.2. DNS không điều khiển từng HTTP request

DNS thường được hỏi khi client cần phân giải hostname hoặc khi cache hết hạn. Sau khi nhận IP, client có thể giữ kết quả và mở nhiều kết nối tới endpoint đó. Vì vậy:

- Thay DNS record không lập tức chuyển mọi client sang IP mới.
- TTL là thời gian cache được khuyến nghị, nhưng resolver, hệ điều hành, browser và ứng dụng có thể cache khác nhau.
- Một số client có thể tiếp tục dùng IP cũ sau khi TTL hết hoặc giữ kết nối TCP/TLS đang mở.
- Weighted DNS thường phân phối câu trả lời DNS, không bảo đảm tỷ lệ HTTP request chính xác.
- DNS health check không nhất thiết hiểu được trạng thái nghiệp vụ của từng request.

Do đó, DNS phù hợp để điều phối region, endpoint hoặc chuyển hướng ở mức coarse-grained. Nó không phải điểm tối ưu để đưa đúng 5% request HTTP vào Canary, chọn tenant theo JWT claim hoặc route một path cụ thể.

### 2.3. Khi nào chọn DNS?

Chọn DNS hoặc global traffic manager khi cần:

- Chuyển người dùng giữa region hoặc cụm endpoint độc lập.
- Chọn endpoint theo địa lý, latency hoặc health check của provider.
- Dùng hostname riêng cho Blue/Green hoặc môi trường preview.
- Failover giữa các load balancer khi một khu vực gặp sự cố.

Không nên chỉ dựa vào DNS khi yêu cầu là rollback tức thời hoặc tỷ lệ traffic chính xác. Hãy tính TTL, cache thực tế, thời gian giữ kết nối và khả năng endpoint cũ vẫn nhận request. Với cutover Blue-Green, có thể dùng DNS để chuyển hostname giữa hai edge endpoint, nhưng cần giữ môi trường cũ đủ lâu và xác minh traffic thực tế đã rời endpoint cũ.

## 3. Load balancer: phân phối kết nối và request tới backend

### 3.1. Load balancer L4

Load balancer Layer 4 thường hoạt động ở mức TCP/UDP. Nó chọn backend dựa trên địa chỉ IP, port, giao thức, thuật toán cân bằng tải và trạng thái health check. L4 phù hợp khi:

- Phân phối kết nối TCP/UDP tới nhiều instance.
- Cần throughput cao và xử lý giao thức không phải HTTP.
- Muốn health check backend và loại endpoint không khỏe.
- Ứng dụng tự xử lý TLS hoặc giao thức phía trên.

L4 thường không hiểu HTTP path, cookie, header hay JWT claim. Một kết nối TCP đã được gắn với backend không tự chuyển sang backend khác chỉ vì một request bên trong có header đặc biệt.

### 3.2. Load balancer L7

Load balancer Layer 7 hiểu giao thức ứng dụng như HTTP/HTTPS. Tùy sản phẩm, nó có thể:

- Định tuyến theo hostname, path, method hoặc header.
- Kết thúc TLS và chuyển tiếp HTTP tới backend.
- Chọn target group theo rule.
- Áp dụng weighted forwarding giữa nhiều backend.
- Thực hiện health check HTTP và connection draining.
- Hỗ trợ cookie affinity, retry hoặc timeout.

Ví dụ, `api.example.com/v1/orders/*` có thể đi tới backend Stable, còn hostname hoặc path preview được route tới backend mới. Với Canary, load balancer L7 có thể chia weight 95/5 nếu tính năng đó được hỗ trợ.

### 3.3. Health check và connection draining

Health check quyết định backend có được nhận kết nối/request mới hay không. Cần phân biệt:

- **Liveness/process health:** tiến trình còn chạy hay không.
- **Readiness/backend health:** instance có thể nhận request hay không.
- **Application health:** các luồng nghiệp vụ quan trọng có thực sự hoạt động hay không.

Một health endpoint trả `200 OK` chưa chắc chứng minh thanh toán, tạo đơn hoặc truy vấn dữ liệu hoạt động. Chọn health check phù hợp với mục tiêu của load balancer và bổ sung smoke test/metrics ở tầng ứng dụng.

Khi loại backend khỏi pool, connection draining hoặc deregistration delay cho phép request đang xử lý hoàn tất trong giới hạn. Kết nối WebSocket, gRPC stream và request dài cần chính sách riêng; nếu đóng quá sớm có thể làm client lỗi, nếu giữ quá lâu có thể kéo dài thời gian cutover.

### 3.4. Khi nào chọn load balancer?

Chọn L4/L7 load balancer khi cần điều khiển traffic ở biên cụm hoặc giữa các backend/target group. L4 phù hợp với kết nối và giao thức; L7 phù hợp khi cần routing theo HTTP, weight, health check hoặc draining. Nếu cần quyết định dựa trên identity hoặc chính sách API phức tạp, API gateway có thể là nơi phù hợp hơn.

## 4. Gateway và API gateway: kiểm soát ở tầng HTTP/API

### 4.1. Gateway có vai trò gì?

Gateway là điểm vào có thể gom routing và các chính sách truy cập. API gateway thường cung cấp một số chức năng:

- Định tuyến theo hostname, path, method, header hoặc query.
- Xác thực token, kiểm tra claim và áp dụng authorization policy.
- Rate limiting, quota và kiểm soát lưu lượng theo client/tenant.
- TLS termination, WAF hoặc tích hợp chính sách bảo mật.
- Chuyển đổi request/response, thêm hoặc xóa header.
- Ghi log, trace và metrics theo route hoặc consumer.
- Weighted routing, canary hoặc traffic mirroring nếu sản phẩm hỗ trợ.

Gateway có ngữ cảnh HTTP/API nên có thể chọn backend dựa trên request đã xác thực. Ví dụ, tenant thuộc pilot list được route tới Canary, request thanh toán vẫn ở Stable, hoặc một phiên bản client cụ thể được chuyển tới API backend tương thích.

### 4.2. Gateway API trong Kubernetes

Kubernetes Gateway API tách cấu hình hạ tầng nhận traffic và cấu hình route:

- `GatewayClass` đại diện loại controller triển khai Gateway.
- `Gateway` mô tả listener, hostname, port và TLS.
- `HTTPRoute` mô tả rule match và backend cho HTTP.
- Controller hiện thực các tài nguyên này bằng proxy/load balancer cụ thể.

Ví dụ HTTPRoute chia traffic 90/10 giữa hai Service:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - catalog.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: catalog-stable
          port: 80
          weight: 90
        - name: catalog-canary
          port: 80
          weight: 10
```

Weight là tỷ lệ tương đối giữa các backend. Cần có Gateway API controller đang cài và hỗ trợ tính năng tương ứng; chỉ apply HTTPRoute không có nghĩa traffic tự động được route nếu `parentRefs`, listener, hostname hoặc controller chưa đúng. Kiểm tra trạng thái Accepted/ResolvedRefs và metrics của dataplane.

### 4.3. Ví dụ route theo header

HTTPRoute cũng có thể match header và gửi một nhóm request tới backend riêng, nếu controller hỗ trợ các tính năng cần thiết:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-preview
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - catalog.example.com
  rules:
    - matches:
        - headers:
            - name: x-release-cohort
              value: canary
      backendRefs:
        - name: catalog-canary
          port: 80
          weight: 100
    - backendRefs:
        - name: catalog-stable
          port: 80
          weight: 100
```

Header dùng cho cohort phải do gateway tin cậy tạo sau khi xác thực user/tenant. Gateway nên xóa header cùng tên do client Internet gửi vào, sau đó chèn giá trị nội bộ. Không dùng header tùy ý như một cơ chế xác thực hoặc cấp quyền.

### 4.4. Khi nào chọn gateway?

Gateway phù hợp khi cần:

- Routing HTTP/API theo path, host, method, header hoặc identity đã xác thực.
- Áp dụng chính sách chung cho nhiều API và consumer.
- Chia Canary theo tenant/user hoặc theo nhóm request.
- Kết hợp routing với rate limit, auth, quota và observability.

Không nên đặt mọi logic nghiệp vụ vào gateway. Nếu rule cần biết trạng thái giao dịch hoặc quyết định domain phức tạp, để ứng dụng hoặc policy service có trách nhiệm phù hợp hơn. Gateway nên thực thi chính sách rõ ràng, dễ kiểm tra và có fallback an toàn.

## 5. Service mesh: điều phối traffic giữa các service

### 5.1. Service mesh giải quyết vấn đề nào?

Service mesh quản lý giao tiếp service-to-service bên trong hệ thống. Tùy kiến trúc, dataplane có thể là sidecar proxy cạnh từng Pod, proxy ở node hoặc một mô hình khác. Control plane phân phối cấu hình tới dataplane.

Các khả năng thường gặp:

- Định tuyến giữa phiên bản hoặc subset của một service.
- Weighted traffic split cho Canary nội bộ.
- mTLS và xác thực workload identity.
- Retry, timeout, circuit breaking và outlier detection.
- Locality-aware routing và failover.
- Telemetry cho request giữa service.
- Traffic mirroring hoặc fault injection nếu được hỗ trợ.

Ví dụ, `checkout-service` có thể gửi 95% lời gọi tới `pricing-service` Stable và 5% tới Canary. Client bên ngoài vẫn đi qua gateway; service mesh điều khiển đoạn east-west bên trong cluster.

### 5.2. Ví dụ Istio DestinationRule và VirtualService

Giả sử Service `pricing` chọn các Pod có label `app: pricing`. DestinationRule chia chúng thành hai subset:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: pricing
  namespace: production
spec:
  host: pricing.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
    - name: canary
      labels:
        version: canary
```

VirtualService chia traffic nội bộ:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: pricing
  namespace: production
spec:
  hosts:
    - pricing.production.svc.cluster.local
  http:
    - route:
        - destination:
            host: pricing.production.svc.cluster.local
            subset: stable
          weight: 95
        - destination:
            host: pricing.production.svc.cluster.local
            subset: canary
          weight: 5
```

Đây là ví dụ Istio; cần xác minh phiên bản API, namespace, labels, sidecar/ambient dataplane và traffic thực sự đi qua mesh. Nếu một workload bỏ qua proxy hoặc gọi trực tiếp Pod IP, policy mesh có thể không áp dụng như kỳ vọng.

### 5.3. Mesh không thay thế edge gateway

Service mesh tập trung vào traffic giữa workload; nó không tự thay thế DNS public, WAF, API authentication hoặc global load balancing. Một request bên ngoài có thể đi qua DNS → load balancer → gateway rồi mới đi qua mesh tới service nội bộ.

Nếu gateway và mesh cùng áp dụng retry, timeout hoặc traffic split, cần hiểu thứ tự và tổng số lần thử. Retry ở nhiều lớp có thể nhân số request, tạo retry storm và làm quá tải dependency. Hãy xác định lớp nào chịu trách nhiệm retry, lớp nào chỉ chuyển tiếp và cách telemetry phân biệt request gốc với retry.

### 5.4. Khi nào chọn service mesh?

Chọn mesh khi cần:

- Điều khiển routing giữa các service trong cluster hoặc giữa các workload có mesh identity.
- Canary nội bộ theo service/subset, không chỉ traffic từ người dùng bên ngoài.
- mTLS, telemetry và policy east-west nhất quán.
- Timeout/retry/circuit breaking theo service và có khả năng quan sát.

Mesh làm tăng độ phức tạp vận hành, tài nguyên proxy và số cấu hình cần quản lý. Không cần triển khai mesh chỉ để đổi một selector Kubernetes đơn giản nếu ứng dụng không cần các khả năng khác.

## 6. Kubernetes Service, Ingress và Gateway khác nhau ra sao?

### 6.1. Service

Kubernetes Service cung cấp endpoint ổn định cho một nhóm Pod được chọn bằng label selector. Service loại `ClusterIP` thường dùng cho giao tiếp nội bộ; `NodePort` và `LoadBalancer` có thể mở đường truy cập từ bên ngoài tùy cấu hình cluster/provider.

Service thông thường không hiểu HTTP header/path và không cung cấp tỷ lệ Canary 95/5 ở mức request. Nó chọn endpoint phù hợp và dataplane phân phối kết nối/traffic theo cơ chế triển khai. Đổi selector có thể chuyển toàn bộ backend của Service từ Blue sang Green, nhưng không tạo routing rule phức tạp theo user/tenant.

### 6.2. Ingress

Ingress là API Kubernetes mô tả quy tắc HTTP(S) routing từ bên ngoài vào Service. Ingress cần một Ingress controller thực thi; tài nguyên Ingress đơn thuần không tạo proxy. Các controller khác nhau có annotation và khả năng khác nhau, ví dụ weighted routing, canary, header match hoặc rewrite có thể là tính năng riêng của controller.

Khi chọn Ingress, cần xác minh controller, annotation, phiên bản, cách cập nhật config, TLS, health check và hành vi khi controller mất khả năng đồng bộ.

### 6.3. Gateway API

Gateway API cung cấp mô hình mở rộng hơn với GatewayClass, Gateway và các loại Route. HTTPRoute hỗ trợ match và backend references theo chuẩn API, nhưng tính năng cụ thể còn phụ thuộc implementation và conformance level của controller. Không giả định mọi Gateway controller hỗ trợ mọi extension hoặc policy.

### 6.4. Chọn Service, Ingress hay Gateway

| Thành phần | Phạm vi | Routing điển hình | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Service | Endpoint cho Pod | Label selector, port | Không có HTTP header/path weighting tiêu chuẩn |
| Ingress | North-South HTTP(S) | Host/path, extension theo controller | Annotation và tính năng phụ thuộc controller |
| Gateway API | North-South và các loại route mở rộng | HTTPRoute match, backendRefs, weight | Cần Gateway controller và kiểm tra trạng thái route |
| Service mesh | East-West service-to-service | Service/subset, weight, policy | Cần dataplane được quản lý và quan sát cấu hình mesh |

## 7. Chọn điểm kiểm soát phù hợp

### 7.1. Ma trận quyết định

| Yêu cầu | Điểm kiểm soát ưu tiên | Vì sao |
| --- | --- | --- |
| Chuyển người dùng giữa region hoặc edge endpoint | DNS/global traffic manager | Có thể chọn endpoint theo địa lý, health hoặc latency |
| Phân phối kết nối TCP/UDP tới backend | L4 load balancer | Làm việc ở mức transport, không cần hiểu HTTP |
| Chia HTTP traffic giữa hai target group | L7 load balancer hoặc gateway | Hiểu HTTP và có thể hỗ trợ weighted backend |
| Route theo host/path/method/header | Gateway hoặc L7 load balancer | Có ngữ cảnh request để match rule |
| Route theo user/tenant đã xác thực | API gateway hoặc policy layer tin cậy | Có thể kiểm tra identity/claim và tạo cohort |
| Chia traffic giữa hai phiên bản của một service nội bộ | Service mesh | Điều khiển east-west theo service/subset |
| Chuyển toàn bộ backend của một Service Kubernetes | Kubernetes Service selector | Thao tác đơn giản, phạm vi endpoint rõ |

### 7.2. Chọn lớp gần nhất có đủ ngữ cảnh

Một nguyên tắc thực dụng là đặt quyết định ở lớp gần nơi có đủ dữ liệu và trách nhiệm:

- Nếu chỉ cần chọn region, không cần đưa logic đó xuống từng service.
- Nếu cần match HTTP path/header, không cố dùng DNS.
- Nếu cần identity đã xác thực, không tin header do client gửi hoặc chỉ dựa trên IP.
- Nếu cần routing nội bộ theo service version, không nhất thiết đưa mọi rule ra edge gateway.
- Nếu một policy phải nhất quán ở nhiều service, xác định một nơi quản lý và cách truyền context rõ ràng.

### 7.3. Tránh nhiều lớp cùng quyết định một việc

Một request có thể chịu nhiều rule: DNS chọn region A, load balancer chọn Gateway, Gateway chọn cluster, mesh chọn subset. Điều này hợp lý nếu mỗi lớp có một trách nhiệm khác nhau. Rủi ro xuất hiện khi cùng một quyết định Canary được cấu hình ở cả gateway và mesh mà không xác định thứ tự.

Ví dụ, Gateway gửi 10% request tới cluster B, sau đó mesh trong cluster B lại gửi 20% tới Canary. Tỷ lệ Canary trên toàn bộ traffic khi đó xấp xỉ 2%, không phải 10%. Nếu mesh cũng có rule 10% độc lập, tỷ lệ toàn cục có thể khác kỳ vọng. Cần lập sơ đồ đường đi và tính tỷ lệ hợp thành qua từng lớp.

## 8. Xác minh traffic thực tế sau khi thay đổi

### 8.1. Kiểm tra từng chặng

Đừng chỉ kiểm tra cấu hình đã apply. Xác minh:

1. DNS trả về endpoint mong muốn và TTL/record đúng.
2. Load balancer có target khỏe và đúng target group.
3. Gateway route được chấp nhận, listener/hostname/TLS đúng.
4. Kubernetes Service chọn đúng EndpointSlice.
5. Mesh proxy nhận cấu hình route/subset và không có lỗi xDS/config sync.
6. Application logs/traces cho thấy request tới đúng version.

Lệnh tham khảo trong Kubernetes:

```bash
kubectl -n production get svc
kubectl -n production get endpointslice
kubectl -n production get gateway,httproute
kubectl -n production describe httproute catalog-route
kubectl -n production get pods -o wide
```

Các lệnh `get gateway,httproute` chỉ hoạt động khi CRD Gateway API tương ứng đã được cài. Nếu API resource không tồn tại, kiểm tra controller/CRD trước khi kết luận routing sai.

Kiểm tra DNS:

```bash
dig api.example.com
dig +trace api.example.com
```

Kiểm tra HTTP response và route:

```bash
curl -sS -D - https://api.example.com/health
curl -sS -H 'x-release-cohort: canary' https://api.example.com/version
```

Lệnh `curl` với header chỉ dùng trong môi trường kiểm thử có gateway kiểm soát header; không dùng để chứng minh header từ client được tin cậy trong production. Endpoint `/version` là ví dụ cần ứng dụng cung cấp.

### 8.2. Gắn version vào telemetry

Ứng dụng nên xuất version/build ID trong log hoặc trace để biết request đã tới backend nào. Metrics có thể phân nhóm theo `service`, `version`, `region`, `route` hoặc `cohort`. Tránh đưa user ID, token hoặc dữ liệu nhạy cảm vào label metrics.

Khi đánh giá Canary, so sánh Stable và Canary theo cùng loại request, region và thời gian. Nếu chỉ nhìn số lỗi tổng, lỗi ở Canary nhỏ có thể bị che bởi lưu lượng Stable lớn.

### 8.3. Kiểm tra kết nối tồn tại và cache

DNS, load balancer và proxy có thể giữ trạng thái khác nhau:

- Resolver cache DNS theo TTL hoặc chính sách riêng.
- Browser/client giữ connection pool và TLS session.
- Load balancer có thể bật sticky session.
- Gateway/mesh giữ connection tới backend và cập nhật config theo chu kỳ.
- WebSocket/gRPC stream tồn tại qua thời điểm cutover.

Sau khi thay routing, kiểm tra cả request mới lẫn kết nối đang mở. Cần có drain timeout và quy trình client reconnect; không giả định mọi traffic chuyển ngay chỉ vì cấu hình control plane đã đổi.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng DNS weighted để kỳ vọng chính xác 5% HTTP request | Phân bố lệch do resolver cache và connection reuse | Dùng L7 router nếu cần tỷ lệ request |
| Dùng L4 để route theo header | Không có ngữ cảnh HTTP để match | Chuyển quyết định lên L7 gateway/load balancer |
| Nghĩ Kubernetes Service tự chia 95/5 | Service selector chỉ chọn endpoint, không cung cấp weighted request routing chuẩn | Dùng Gateway API, Ingress controller hỗ trợ hoặc mesh |
| Apply HTTPRoute nhưng controller không hỗ trợ feature | Route không được thực thi như mong muốn | Kiểm tra GatewayClass/controller, Accepted và ResolvedRefs |
| Client tự gửi header cohort | Có thể tự vào Canary hoặc bypass holdback | Xóa header ở trust boundary và tạo lại sau auth |
| Gateway và mesh cùng retry | Retry storm và tăng tải downstream | Chỉ định lớp retry có trách nhiệm, đặt budget và timeout tổng |
| Nhiều lớp cùng chia traffic mà không tính tỷ lệ hợp thành | Canary nhận tỷ lệ khác kế hoạch | Vẽ request path và tính weight qua từng lớp |
| Chỉ nhìn cấu hình, không kiểm tra request thực tế | Control plane có thể chưa đồng bộ hoặc endpoint sai | Kiểm tra từng chặng, telemetry theo version và synthetic request |

## 10. Runbook chọn và thay đổi điểm routing

| Bước | Việc cần làm | Bằng chứng cần có |
| --- | --- | --- |
| 1. Xác định phạm vi | Region, connection, HTTP request hay service-to-service | Sơ đồ request path và blast radius |
| 2. Chọn control point | DNS, L4/L7 LB, Gateway, Service hoặc mesh | Lý do chọn và giới hạn của thành phần |
| 3. Thiết kế policy | Weight, match, identity, fallback, timeout và health check | Route/config đã review |
| 4. Kiểm tra staging | Mô phỏng route, backend lỗi, cache, connection draining | Test result và metrics |
| 5. Phê duyệt | Gắn thay đổi với artifact, môi trường, phạm vi và thời gian | Change ID và approval |
| 6. Thực hiện | Apply config hoặc thay selector/record | Audit log, timestamp và người thực hiện |
| 7. Xác minh | Kiểm tra từng chặng và traffic theo version | Endpoint, route status, logs, traces, metrics |
| 8. Rollback nếu cần | Đưa route về backend an toàn và kiểm tra dữ liệu | Kết quả phục hồi và incident/change record |

Trước khi thay đổi, xác định rõ người có quyền chỉnh từng lớp. Ví dụ, đội network quản lý DNS và load balancer; đội platform quản lý Gateway/mesh; đội ứng dụng chịu trách nhiệm readiness và version telemetry. Quyền thay đổi phải được phân định để tránh hai nhóm cùng ghi đè cấu hình.

## 11. Bài tập thực hành

### Bài tập 1 — Chọn lớp cho từng yêu cầu

Xác định điểm kiểm soát phù hợp nhất:

1. Chuyển người dùng châu Á sang region Singapore, người dùng châu Âu sang region Frankfurt.
2. Chia 10% HTTP request `/catalog/*` sang phiên bản mới.
3. Chọn backend TCP cho một dịch vụ không dùng HTTP.
4. Chỉ đưa tenant pilot đã xác thực vào Canary.
5. Chia traffic từ `checkout-service` tới `pricing-service` Stable/Canary.

**Đáp án gợi ý:** 1–DNS/global traffic manager; 2–L7 load balancer hoặc Gateway; 3–L4 load balancer; 4–API gateway/policy layer tin cậy; 5–service mesh hoặc routing nội bộ tương đương.

### Bài tập 2 — Tính tỷ lệ nhiều lớp

DNS gửi 50% traffic tới region A. Gateway trong region A gửi 10% request tới cluster Canary. Nếu tỷ lệ này áp dụng cho toàn bộ traffic region A, tỷ lệ traffic tổng thể vào Canary là bao nhiêu?

**Gợi ý:** 50% × 10% = 5% tổng traffic. Đây là lý do cần tính trọng số hợp thành qua từng lớp.

### Bài tập 3 — Phát hiện vấn đề DNS cache

DNS record đổi từ load balancer cũ sang mới với TTL 60 giây, nhưng sau 5 phút một số client vẫn gửi request tới endpoint cũ. Hãy liệt kê nguyên nhân và cách kiểm tra.

**Gợi ý:** resolver/client cache vượt TTL, connection pool giữ kết nối, ứng dụng cache DNS, record CNAME chain có TTL khác hoặc client dùng IP tĩnh. Kiểm tra resolver, trace network, connection và log ở cả hai load balancer.

### Bài tập 4 — Routing theo header an toàn

Gateway route `x-cohort: canary` tới phiên bản mới. Client có thể tự gửi header này. Thiết kế cách sửa để chỉ user pilot được đưa vào Canary.

**Gợi ý:** gateway xóa header đầu vào, xác thực token/session, đọc identity/claim đã xác minh, kiểm tra allowlist hoặc cohort mapping rồi tạo header nội bộ mới. Backend chỉ tin request từ proxy được xác thực.

### Bài tập 5 — Chẩn đoán route chưa hoạt động

HTTPRoute đã apply thành công nhưng request vẫn tới Stable. Hãy nêu các bước kiểm tra theo thứ tự.

**Gợi ý:** kiểm tra `parentRefs`, Gateway listener/hostname, trạng thái Accepted/ResolvedRefs, backend Service/port/EndpointSlice, controller support và log dataplane. Sau đó gửi request có đặc điểm match và kiểm tra version trong trace/log.

## Ghi nhớ

- DNS điều khiển phân giải hostname và phù hợp với region/endpoint; cache và TTL khiến chuyển đổi không tức thời ở từng request.
- Load balancer L4 phân phối kết nối TCP/UDP; L7 hiểu HTTP và có thể route theo host/path/header/weight.
- Gateway/API gateway thực thi routing và policy HTTP/API, thường có identity, auth, rate limit và observability.
- Service mesh tập trung vào traffic east-west giữa workload, có thể route theo service/subset và cung cấp mTLS, retry, timeout cùng telemetry.
- Kubernetes Service selector chọn endpoint; muốn weighted HTTP routing hoặc match thuộc tính request cần controller/gateway/mesh phù hợp.
- Chọn lớp gần nhất có đủ ngữ cảnh, phân định trách nhiệm và tránh nhiều lớp cùng quyết định một chính sách mà không tính tỷ lệ hợp thành.
- Sau cutover phải xác minh DNS, backend, route, EndpointSlice, mesh và telemetry; cấu hình đã apply chưa đủ chứng minh traffic thực tế đã đổi.
