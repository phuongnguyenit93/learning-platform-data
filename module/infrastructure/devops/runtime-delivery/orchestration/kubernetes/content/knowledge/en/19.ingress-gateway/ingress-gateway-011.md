# Tổng quan phân phối theo trọng số cùng chính sách phụ thuộc hiện thực

Một API đang phục vụ qua Kubernetes cần triển khai phiên bản mới mà không chuyển ngay toàn bộ người dùng. Đội vận hành muốn bắt đầu với **90% lưu lượng tới phiên bản stable** và **10% tới phiên bản canary**, theo dõi lỗi và độ trễ, sau đó tăng dần trọng số nếu phiên bản mới đạt yêu cầu. Kubernetes có **Deployment** để duy trì Pod, **Service** để định tuyến tới các Pod phù hợp, nhưng số replicas của Deployment **không tự quy định tỷ lệ HTTP requests** đi đến hai phiên bản.

Trong lớp truy cập HTTP/HTTPS, **Gateway API** có thể mô tả **weighted backend references** trong **HTTPRoute**. Ngược lại, **Ingress API chuẩn không có trường phổ quát để khai báo hai backends 90/10 trên cùng một path**; các tính năng canary/weighting thường là annotation hoặc tài nguyên mở rộng của một Ingress controller cụ thể. Những chính sách như **retry, timeout, session affinity, circuit breaker, failover, health check, TLS policy hoặc rate limiting** cũng cần được đối chiếu với **cách hiện thực của controller/dataplane**, không thể suy từ một manifest trông hợp lệ.

Bài thuộc chương **Ingress và Gateway** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung kết nối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC, autoscaling và quan sát để triển khai, cập nhật, giám sát, khắc phục sự cố workload theo **trạng thái mong muốn** và phương pháp vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Ingress**, **Gateway**, **GatewayClass**, **HTTPRoute**, **Service** và **Deployment** trong đường đi HTTP request.
- Hiểu **weighted traffic splitting** là quyết định định tuyến request/connection ở dataplane, **không phải chia replicas** hoặc tạo thêm Pod.
- Đọc và viết **HTTPRoute.rules[].backendRefs[].weight** cùng tên Service, namespace, port và các điều kiện tham chiếu.
- Tính đúng tỷ trọng từ **trọng số tương đối**; hiểu giá trị mặc định và ý nghĩa weight=0 khi controller hỗ trợ theo API.
- Hiểu vì sao **90:10 là mục tiêu phân phối qua nhiều request**, không phải cam kết cứ 10 request có đúng một canary.
- Phân biệt **routing rule** (host, path, header, method) với **weighted backend selection** trong cùng một rule.
- Giải thích giới hạn của **Ingress chuẩn** và cách đọc cấu hình canary mang tính controller-specific.
- Phân loại chính sách **portable trong API**, **phụ thuộc phiên bản/tính năng**, **vendor-specific** và **nằm ở tầng ứng dụng/infrastructure**.
- Kiểm tra **GatewayClass/Gateway/HTTPRoute status**, **Accepted**, **ResolvedRefs**, **Programmed**, EndpointSlice, readiness và Route attachment.
- Thiết kế canary release với preflight, rollout từng nấc, quan sát, rollback, quản trị GitOps/RBAC, bảo mật và capacity.
- Thực hành hai Deployment/Service stable-canary cùng HTTPRoute chia trọng số trong cluster **đã cài Gateway API controller**; biết nêu blocker thay vì giả định Gateway API hoạt động trên mọi Kubernetes cluster.
- Chẩn đoán khi manifest apply thành công nhưng trọng số quan sát lệch, canary nhận 0 traffic, route không attached, backend không Ready hoặc policy không có hiệu lực.

## 2. Bức tranh từ client tới Pod

Một mô hình triển khai phổ biến:

~~~mermaid
flowchart LR
    C["HTTP client"] --> GW["Gateway listener / dataplane"]
    GW --> HR["HTTPRoute chọn rule"]
    HR --> W{"Chọn backend theo weight"}
    W -->|90| SS["Service stable"]
    W -->|10| CS["Service canary"]
    SS --> EPS["EndpointSlice stable"]
    CS --> EPC["EndpointSlice canary"]
    EPS --> PS["Pod stable"]
    EPC --> PC["Pod canary"]
~~~

Vai trò từng thành phần:

| Thành phần | Vai trò | Không tự bảo đảm |
| --- | --- | --- |
| **GatewayClass** | Xác định loại Gateway và controller quản lý | Mọi controller đều hỗ trợ mọi tính năng HTTPRoute |
| **Gateway** | Khai báo listeners, địa chỉ và khả năng nhận route | Có public IP nếu môi trường chưa có controller/network |
| **HTTPRoute** | Chọn host/path/match rồi hướng tới backends theo rules | Mỗi request chắc chắn tuân tỷ lệ chính xác trong mẫu nhỏ |
| **Service stable/canary** | Tập backend logic theo Pod selector | Phân chia 90:10 giữa hai Services |
| **EndpointSlice** | Tập các endpoint và readiness được Service dùng | Sức khỏe HTTP nghiệp vụ nếu readiness chưa phản ánh đúng |
| **Deployment** | Duy trì số Pod và rollout từng phiên bản | Trọng số HTTP bên ngoài |
| **Controller/dataplane** | Hiện thực Gateway/API behavior và chính sách hỗ trợ | Tất cả CRDs/policies của vendor khác hoạt động tương đương |

**Nguyên tắc:** HTTPRoute quyết định **nhánh backend**, Service tiếp tục chọn **endpoint Pod** trong nhánh đó. Phần trăm gửi tới canary không bằng phần trăm Pod canary trong toàn cluster.

### 2.1. Ingress API và Gateway API không phải một schema

**Ingress (networking.k8s.io/v1)** là API phổ biến để định tuyến HTTP/HTTPS theo hostname/path tới Service. Nó thường cần **Ingress controller** như ingress-nginx, Traefik, HAProxy hoặc controller khác. Ingress manifest chuẩn chủ yếu mô tả rule host/path, defaultBackend và TLS; **không có trường trọng số đa backend thống nhất cho cùng rule**.

**Gateway API (gateway.networking.k8s.io/v1)** phân tách trách nhiệm infrastructure/app giữa **GatewayClass**, **Gateway**, **HTTPRoute** và những Route types khác. HTTPRoute có **backendRefs** trong rule với **weight** được đặc tả. Dù vậy, cluster vẫn cần **CRDs và controller thực sự hỗ trợ** để tạo dataplane.

### 2.2. Kubernetes API server không phải HTTP proxy

**kubectl apply** thành công chứng minh manifest đã được API server chấp nhận theo schema/admission. Nó **không tự gửi request HTTP**, không tạo load balancer nếu không có controller, và không xác thực behavior 90:10 thực tế.

Để xác nhận release, phải kiểm tra đồng thời:

1. API object đã được lưu đúng desired state.
2. Controller đã **accept/attach/program** route phù hợp.
3. Services có Ready endpoints.
4. Đường mạng và DNS tới Gateway có thể truy cập.
5. Lưu lượng thật được quan sát và chất lượng canary đạt SLO.

## 3. Weighted backend references của HTTPRoute

Một rule cơ bản (chưa phải manifest độc lập):

~~~yaml
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /
    backendRefs:
      - name: checkout-stable
        port: 8080
        weight: 90
      - name: checkout-canary
        port: 8080
        weight: 10
~~~

Giả sử hai backends là hai **Service cùng namespace** với HTTPRoute, Service port đều là 8080.

- **checkout-stable** được đặt trọng số 90.
- **checkout-canary** được đặt trọng số 10.
- Tổng 100 nên mục tiêu tỷ lệ **90%/10%** cho phân phối backend selection.
- Nếu tất cả backends hợp lệ và dataplane hỗ trợ đúng semantics, tỷ lệ được kỳ vọng **gần** 90:10 qua đủ nhiều lựa chọn độc lập, không chính xác trong mỗi chục request.
- Trọng số thuộc **HTTPRoute rule backendRefs**, không nằm trong Service selector hoặc Deployment replicas.

### 3.1. Trọng số tương đối, không bắt buộc cộng thành 100

Công thức cho một backend i khi tổng các trọng số dương là W:

\[
P_i \approx \frac{w_i}{\sum_j w_j}
\]

Ví dụ:

| Stable weight | Canary weight | Tỷ lệ mục tiêu stable | Tỷ lệ mục tiêu canary |
| ---: | ---: | ---: | ---: |
| 90 | 10 | 90% | 10% |
| 9 | 1 | 90% | 10% |
| 3 | 1 | 75% | 25% |
| 95 | 5 | 95% | 5% |
| 1 | 1 | 50% | 50% |
| 100 | 0 | 100% | 0% |
| 0 | 100 | 0% | 100% |

**9:1** và **90:10** biểu diễn cùng tỷ lệ mong muốn nếu không có chính sách bổ sung làm sai lệch việc chọn backend.

Trong Gateway API HTTPRoute, **weight không khai báo thường mặc định là 1** theo schema. Vì vậy:

~~~yaml
backendRefs:
  - name: stable
    port: 8080
  - name: canary
    port: 8080
~~~

có ý nghĩa xấp xỉ **1:1**, không phải “backend đứng trước nhận 100%”. Không bỏ trống weight khi cần một chiến lược canary kiểm soát rõ ràng.

### 3.2. weight=0 và trường hợp tổng bằng 0

Một backend có **weight: 0** thường không được chọn cho phân phối traffic trong weighted rule. Cách quản lý rollout thuận tiện là giữ một backendRef canary với weight 0 ở trạng thái ban đầu, sau khi kiểm tra sức khỏe mới tăng lên 1, 5, 10 hoặc những nấc đã duyệt.

~~~yaml
backendRefs:
  - name: checkout-stable
    port: 8080
    weight: 100
  - name: checkout-canary
    port: 8080
    weight: 0
~~~

**Tránh cấu hình tất cả weights bằng 0.** Khi không có backend weight dương để nhận traffic, phải xem semantics API và controller/version; không được suy từ manifest rằng route sẽ “tự chọn backend đầu”. Trong quy trình production, luôn duy trì ít nhất một backendRef hợp lệ với trọng số dương và đã sẵn sàng.

### 3.3. Tỷ lệ mục tiêu không phải kết quả cho từng request

Nếu có 100 requests độc lập và mục tiêu canary là 10%, **không có bảo đảm** đúng 10 requests tới canary. Trong phân phối ngẫu nhiên lý tưởng, số request canary có thể dao động quanh 10; sample càng lớn thường càng cho tỷ lệ gần mục tiêu, nhưng chất lượng phép đo còn phụ thuộc dataplane và client behavior.

Một xấp xỉ thống kê cho mẫu N requests độc lập với xác suất p là:

\[
\operatorname{SE}(\hat p) \approx \sqrt{\frac{p(1-p)}{N}}
\]

Với **p = 0,1**, **N = 100**, độ lệch chuẩn tỷ lệ xấp xỉ **3 điểm phần trăm**; với **N = 10.000**, khoảng **0,3 điểm phần trăm**, trong mô hình lý tưởng. Đây là hướng dẫn hiểu sampling variability, **không phải SLA hay cam kết thuật toán của mọi Gateway controller**.

Nếu traffic có long-lived connections, HTTP/2 multiplexing, sticky sessions, retries, caching hoặc gateway sharding, các lựa chọn có thể không độc lập như mô hình. Phải đo request thực tế ở đúng tầng.

## 4. Trọng số không tương đương số Pod

Xét:

~~~text
Deployment stable: replicas = 9
Deployment canary: replicas = 1
HTTPRoute: stable 50, canary 50
~~~

Đây là **50%/50% mục tiêu traffic**, không phải 90%/10% vì có 9 stable Pods và 1 canary Pod.

Ngược lại:

~~~text
Deployment stable: replicas = 4
Deployment canary: replicas = 4
HTTPRoute: stable 99, canary 1
~~~

Mục tiêu là **99% stable, 1% canary**, bất kể số Pod bằng nhau.

Vì Service load balancing ở **bên trong mỗi nhánh**, số Pod và capacity ảnh hưởng **tải trên mỗi Pod**, không quyết định tỷ lệ chọn nhánh.

### 4.1. Bài toán capacity đơn giản

Giả sử có **1.000 request/s** đi vào Gateway.

| Route | Trọng số | Mục tiêu request/s | Replicas | Request/s trung bình mỗi Pod nếu chia đều |
| --- | ---: | ---: | ---: | ---: |
| stable | 90 | 900 | 6 | 150 |
| canary | 10 | 100 | 1 | 100 |

Nếu chuyển từ **10% canary** lên **50% canary** mà không scale canary:

~~~text
Canary nhận mục tiêu 500 request/s.
Canary chỉ có 1 replica -> ~500 request/s/Pod, gấp 5 tải trước.
~~~

Vì vậy tăng trọng số cần **kiểm tra CPU/memory requests/limits, HPA, Pod readiness, node allocatable, connection pool và backend dependencies**. Nếu canary chưa có đủ capacity, tăng weight có thể gây latency và lỗi ngay cả khi code mới tốt.

### 4.2. Weighted routing không thay thế health check

Một HTTPRoute có **weight: 10** không có nghĩa backend Service đó đang Ready. Nếu canary Service không có Ready endpoints, route hoặc dataplane có thể trả lỗi cho traffic thuộc nhánh này hoặc có hành vi khác được implementation xác định; đừng giả định mọi controller tự redistribute 10% sang stable.

Trước khi tăng weight, phải kiểm tra:

~~~bash
kubectl -n production get deployments,services -o wide
kubectl -n production get pods -l 'app.kubernetes.io/name=checkout-canary' -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=checkout-canary' -o yaml
~~~

**Service tồn tại không đồng nghĩa có backend Ready.** BackendRef hợp lệ về API có thể vẫn không có endpoint phục vụ.

## 5. Match rule trước, weighted backend selection sau

Ví dụ HTTPRoute có hostname và path match:

~~~yaml
spec:
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /v2
      backendRefs:
        - name: api-stable
          port: 8080
          weight: 90
        - name: api-canary
          port: 8080
          weight: 10
~~~

Ở đây tỷ trọng 90:10 áp dụng cho **traffic đã khớp rule này**, không phải toàn bộ traffic của tất cả hostname/path đang đi qua Gateway.

Ví dụ:

- Request **Host: api.example.test, Path: /v2/orders** khớp PathPrefix /v2 (theo semantics prefix path segment của API).
- Request đến hostname khác hoặc path không khớp có thể đi route khác hoặc bị trả lỗi 404.
- Nếu có một rule ưu tiên hơn dựa vào header/method/path, request có thể được xử lý bởi rule đó, không đi vào nhóm weights đang xem.

**Không tạo hai HTTPRoute độc lập có cùng hostname/path rồi kỳ vọng controller chia 90:10 giữa hai Route.** Weighted split cần được biểu đạt trong **backendRefs của rule được chọn** hoặc một chính sách vendor-specific có chủ đích. Rule/route conflict được Gateway API xử lý theo quy tắc precedence, không phải cơ chế cộng weights giữa các HTTPRoutes tùy ý.

### 5.1. Định tuyến theo header/cookie khác phân phối ngẫu nhiên

Một chiến lược canary có thể chọn thử nghiệm chỉ cho nhóm người dùng:

~~~yaml
matches:
  - headers:
      - name: X-Canary
        type: Exact
        value: enabled
backendRefs:
  - name: checkout-canary
    port: 8080
    weight: 1
~~~

Đây là **header-based match** trong HTTPRoute, không phải chia toàn bộ traffic 10%. Nếu rule này được chọn, các requests khớp header có thể được gửi canary theo backendRefs của riêng rule đó. Cần thêm rule mặc định cho traffic không có header nếu muốn ứng dụng phục vụ tất cả client.

**Không coi một header do client gửi là quyền truy cập đáng tin cậy**. Nếu canary chứa tính năng nhạy cảm hoặc thao tác dữ liệu có tác động lớn, phải có authentication/authorization và logic cho phép theo danh tính ở đúng tầng.

### 5.2. Thứ tự/ràng buộc các Route quan trọng

Khi nhiều Routes cùng gắn vào một listener, kết quả phụ thuộc điều kiện:

- Listener **hostname**, **port**, protocol, allowedRoutes và namespace policy.
- HTTPRoute **parentRefs**, hostnames, matches và rules.
- Quy tắc precedence khi nhiều matches/routes cạnh tranh.
- Route status **Accepted/ResolvedRefs** và các điều kiện tương ứng.
- Thực hiện chính sách của controller, có thể có extension riêng.

Vì vậy một người chỉ nhìn HTTPRoute chứa weights 90/10 vẫn có thể không thấy traffic tới nó nếu Gateway đang route bởi một HTTPRoute khác được chọn trước.

## 6. Phần nào là API chuẩn, phần nào phụ thuộc hiện thực?

Trong hệ sinh thái Kubernetes cần phân tầng:

| Tầng | Ví dụ | Giới hạn |
| --- | --- | --- |
| Kubernetes Service/Deployment API | Replicas, Service selector, ports | Không chuẩn hóa HTTP canary weights giữa hai Services |
| **Gateway API HTTPRoute** | Host/path matches, backendRefs với weight | Cần đúng phiên bản CRDs và Gateway controller hỗ trợ |
| **Ingress API** | Host/path tới Service | Không có trường weighted multi-backend tiêu chuẩn |
| Ingress controller annotations/CRDs | Canary weight, sticky cookie, rewrite, proxy timeouts | Tên, giá trị, phạm vi và behavior khác theo controller |
| Gateway implementation policy CRDs | Auth, rate limit, retries, outlier detection, backend TLS policy tùy nền tảng | Có thể vendor-specific, phải xem docs và conformance |
| Service mesh/proxy | Traffic splits, retries, TLS, resilience | Phụ thuộc mesh controller/dataplane và sidecars/ambient mode |
| Ứng dụng/feature flag | Bật tính năng theo user/cohort | Không mặc định tương đương định tuyến HTTP tới hai versions |
| Hạ tầng LB/CDN/WAF | Global traffic steering, edge health, rate limit | Có thể xảy ra trước khi request đến Gateway |

**Weighted backendRefs của HTTPRoute thuộc mô hình Gateway API**, nhưng **chính sách đi kèm và chi tiết thuật toán chọn request/backend** phải xác minh với implementation thực tế.

### 6.1. Tương thích schema chưa bảo đảm chức năng

Cluster có thể nhận **HTTPRoute** CRD nhưng:

- Không có **GatewayClass/controller** active.
- Controller chỉ hỗ trợ một tập API features.
- Gateway listener chưa **Programmed** hoặc chưa có địa chỉ reachable.
- HTTPRoute không **Accepted** vì không được attach theo allowedRoutes.
- **ResolvedRefs=False** vì Service thiếu/sai port hoặc ReferenceGrant bị thiếu.
- Dataplane có policy affinity/retry làm kết quả traffic khác ví dụ lý tưởng.

Một phép thử chỉ dùng **kubectl apply --dry-run=server** không thay việc kiểm tra status và gửi request thật.

## 7. Ingress canary: controller-specific, không phải API chung

Một **Ingress chuẩn** mô tả backend Service cho host/path:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-ingress
  namespace: staging
spec:
  ingressClassName: example-controller
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-stable
                port:
                  number: 8080
~~~

Manifest này **không có trường chuẩn** như backends[0].weight hoặc canaryPercent trong Ingress API. Một số controllers dùng annotations, cấu hình riêng hoặc custom resources để phân chia traffic.

### 7.1. Ví dụ mang tính controller-specific: ingress-nginx canary

Ở những phiên bản triển khai **ingress-nginx** có hỗ trợ canary annotations, mô hình thường có một Ingress stable và một Ingress canary cùng host/path với annotations cho canary.

~~~yaml
# Chỉ là ví dụ cho ingress-nginx, không portable sang mọi Ingress controller.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-canary-ingress
  namespace: staging
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "10"
spec:
  ingressClassName: nginx
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: api-canary
                port:
                  number: 8080
~~~

Ví dụ trên **không phải manifest độc lập đầy đủ để đưa lên mọi cluster**: phải có Ingress stable phù hợp, ingress-nginx controller thực sự phục vụ **IngressClass nginx**, domain/TLS/entrypoint và các chính sách canary đi kèm. Tên annotations và precedence có thể thay theo phiên bản triển khai.

Một số phiên bản ingress-nginx hỗ trợ điều kiện canary theo **header hoặc cookie** cùng weighted behavior. Khi những điều kiện này cùng tồn tại, **không được suy ngay rằng mọi request đều được chọn canary với xác suất 10%**. Header/cookie routing và sticky affinity có thể ghi đè hoặc tương tác với trọng số.

### 7.2. Cùng cú pháp Ingress nhưng khác controller

Không dùng annotations của ingress-nginx khi cluster đang chạy:

- Traefik với các route hoặc middleware riêng.
- HAProxy Ingress với cấu hình khác.
- AWS Load Balancer Controller với annotations/actions của AWS.
- GCE/GKE, Azure Application Gateway hoặc một controller có contract khác.

**IngressClass/Controller implementation là một phần của hợp đồng cấu hình**, không chỉ tên field trong YAML. Trước khi rollout canary, xác định controller version, CRDs, annotations được hỗ trợ và cách xử lý route conflict.

### 7.3. Khi nào ưu tiên HTTPRoute?

Nếu nền tảng hỗ trợ **Gateway API v1** với HTTPRoute và backendRefs có weights, một manifest HTTPRoute thường diễn đạt weighted split minh bạch và ít phụ thuộc annotation hơn. Nhưng không nên chuyển từ Ingress controller sang Gateway chỉ vì thích YAML mới, khi chưa đánh giá **GatewayClass, TLS, DNS, LB, policy support, observability, RBAC và migration**.

Mục tiêu là **contract rõ, vận hành có thể kiểm chứng**, không phải lựa chọn API chỉ theo xu hướng.

## 8. Các chính sách thường đi kèm weighted routing

Trong bài toán canary, việc phân phối theo trọng số chỉ trả lời: **request phù hợp sẽ hướng tới backend nào?** Nó không tự trả lời những câu hỏi như lỗi sẽ được retry bao nhiêu lần, timeout là bao lâu, có giữ session trên một phiên bản hay không, hoặc một client có được phép gọi API không.

### 8.1. Timeout

Ví dụ ứng dụng stable xử lý bình thường trong 200 ms còn canary đôi khi mất 15 giây. Tăng 10% traffic sang canary có thể làm client gặp timeout tùy giới hạn của:

- Client HTTP library và connection pool.
- Ingress/Gateway listener/dataplane.
- Upstream proxy hoặc CDN.
- Backend server và downstream dependencies.

**Không có một trường Ingress chuẩn duy nhất bảo đảm cấu hình timeout giống nhau trên mọi controller**. Gateway API có các khái niệm timeout ở những mức hỗ trợ nhất định, nhưng cần xác minh **API version, feature conformance, controller và semantics** trước khi dùng.

Khi thiết kế timeout, cần thống nhất:

~~~text
Client tổng thời gian chờ request
  >= Gateway request timeout hợp lý
  >= Backend timeout + retry budget được phép
~~~

Đây là **quan hệ thiết kế**, không phải quy tắc toán học bắt buộc cho mọi trường hợp; quan trọng là tránh chuỗi timeout mâu thuẫn, ví dụ Gateway retry ba lần nhưng client cắt kết nối ngay khi lần thử đầu còn chưa xong.

### 8.2. Retry và tỷ lệ quan sát

Giả sử Gateway chọn canary cho 10% **client requests**, nhưng mỗi request tới canary bị lỗi và proxy retry sang stable hoặc cùng backend. Khi đó số **backend attempts** và số **client-visible responses** có thể khác tỷ lệ 90:10.

Ví dụ:

~~~text
100 client requests
  90 chọn stable ở lần đầu
  10 chọn canary ở lần đầu
  5 request canary lỗi -> retry stable

Đếm lần chọn ban đầu: stable 90, canary 10
Đếm backend attempts: stable 95, canary 10
Đếm response thành công cuối cùng: có thể stable 95, canary 5
~~~

Số trên chỉ minh họa một chính sách retry giả định, **không phải hành vi mặc định của HTTPRoute**. Gateway controller/proxy có thể retry hoặc không; nếu có, điều kiện lỗi, chọn upstream và budget cũng phụ thuộc cấu hình hiện thực.

Đặc biệt với thanh toán/ghi dữ liệu, **retry có thể tạo side effect lặp lại**. Dùng idempotency key, bounded retry và kiểm tra upstream đã nhận request hay chưa; không bật retry toàn cục chỉ để “tăng success rate”.

### 8.3. Session affinity và sticky cookie

Một ứng dụng stateful có thể cố gắn cùng client với một backend:

- Cookie-based affinity tại Ingress/Gateway.
- Source-IP hash ở proxy.
- Service **sessionAffinity: ClientIP**.
- Session routing do ứng dụng hoặc service mesh quản lý.

Những chính sách này có thể làm số request quan sát theo phiên bản **lệch khỏi trọng số danh nghĩa**, nhất là khi chỉ có ít clients nhưng mỗi client tạo nhiều requests.

Ví dụ 10 khách hàng gửi 1.000 requests mỗi người, nếu sticky affinity gắn cả phiên của một khách hàng nhiều traffic với canary, tỷ lệ canary có thể lớn hơn 10% dù route weights được cấu hình đúng.

**Traffic splitting theo request khác với chia người dùng/cohort.** Nếu yêu cầu “10% người dùng duy nhất” thay vì “10% HTTP requests”, cần thiết kế identity-based cohort assignment và persistence phù hợp.

### 8.4. Circuit breaking, outlier detection và health

Một số dataplanes có cơ chế:

- Giới hạn số connections/requests đang xử lý.
- Phát hiện outlier backend.
- Tạm loại upstream lỗi.
- Retry sang backend khác.
- Health checks chủ động hoặc dựa trên readiness.

Những cơ chế này **không tự xuất hiện chỉ vì backendRefs có weight**. Cách hiện thực có thể khác giữa Envoy Gateway, Istio, ingress-nginx, Traefik hoặc cloud LB. Một backend weight 10 vẫn có thể trả lỗi nếu không có Ready endpoints và không có policy fallback được hỗ trợ.

Trong canary, **fallback sang stable** cũng cần được đo rõ: fallback có thể che lỗi canary ở client level, nhưng làm traffic ratio dựa trên backend attempts khác số route decisions.

### 8.5. Rate limiting và authentication

Giả sử stable chịu tải tốt còn canary không vượt được 100 req/s. Một HTTPRoute 10% có thể gửi vượt 100 req/s nếu traffic tổng lớn. **Weight không phải rate limit**, cũng không phải quota.

Rate limiting có thể ở:

- CDN/WAF/LB.
- Gateway controller policy.
- Ingress annotations/CRDs.
- Service mesh.
- Ứng dụng.

Tương tự, **JWT authentication, OIDC, mTLS, API key hoặc authorization theo user/tenant** phải ở tầng thích hợp. Không dựa vào HTTPRoute weight hoặc Service selector như cơ chế xác thực.

### 8.6. Backend TLS policy

TLS có hai đoạn cần phân biệt:

~~~mermaid
flowchart LR
    C["Client HTTPS"] --> G["Gateway TLS listener"]
    G --> H["HTTPRoute chọn backend"]
    H --> B["Backend Service / Pod"]
    B --> D["Dependency TLS tùy ứng dụng"]
~~~

- **Client → Gateway:** certificate/Secret và listener TLS được Gateway/controller quản lý.
- **Gateway → Backend:** có thể là HTTP cleartext trên mạng nội bộ, TLS hoặc mTLS tùy dataplane và chính sách backend.

Một số phiên bản Gateway API hoặc implementation có policy cho TLS tới backend, ví dụ **BackendTLSPolicy** theo mức độ hỗ trợ tương ứng. **Không giả định HTTPS listener mặc nhiên mã hóa cả Gateway → Pod**. Cần xem riêng cấu hình upstream TLS, hostname verification, CA trust và chứng chỉ của backend.

### 8.7. Request mirroring không phải weighted serving

**Traffic mirroring** tạo bản sao request sang một backend quan sát/so sánh trong khi client response chính đến từ nhánh primary. Nó **không đồng nghĩa** canary phục vụ 10% live responses.

Nếu mirror gửi request ghi dữ liệu, ứng dụng shadow có thể tạo side effects nguy hiểm. Thiết kế read-only/shadow environment hoặc vô hiệu thao tác ghi theo quy trình; không dùng mirror để canary tính năng thanh toán mà không xem idempotency và isolation.

### 8.8. Bảng phân biệt chính sách

| Chính sách | Tác dụng chính | Có được suy từ weight không? |
| --- | --- | --- |
| Weighted backendRefs | Phân phối nhánh backend | **Có** cho rule có backendRefs hợp lệ |
| Header/path match | Chọn nhóm request vào rule | Không, cần khai báo matches |
| Retry | Thử lại khi gặp lỗi theo điều kiện | Không |
| Timeout | Giới hạn thời gian request/connection | Không |
| Sticky session | Gắn các request liên tiếp với backend | Không |
| Circuit breaker | Giới hạn/loại backend không khỏe theo policy | Không |
| TLS to backend | Mã hóa/xác minh đoạn Gateway → backend | Không |
| Authentication/authorization | Cho phép client/identity | Không |
| Rate limiting | Giới hạn lưu lượng theo ngưỡng | Không |
| Traffic mirroring | Tạo bản sao shadow traffic | Không |
| Fault injection | Giả lập lỗi cho kiểm thử | Không |
| Topology-aware routing | Ưu tiên endpoint theo vùng/hạ tầng | Không |

**Tài liệu kiến trúc cần ghi riêng policy nào được dùng, do controller nào hiện thực, phiên bản nào, bằng API/CRD nào và cách đã kiểm thử.**

## 9. GatewayClass, Gateway, HTTPRoute và quyền attach

Một HTTPRoute có weights chỉ phát huy tác dụng nếu nó **gắn đúng Gateway listener**.

~~~mermaid
flowchart TD
    GC["GatewayClass do platform cung cấp"] --> GW["Gateway namespace staging"]
    GW --> L["Listener HTTP : 8080, hostname api.example.test"]
    R["HTTPRoute spec.parentRefs -> Gateway"] --> L
    R --> W["Rule: stable 90 / canary 10"]
    W --> S1["Service stable"]
    W --> S2["Service canary"]
~~~

### 9.1. GatewayClass là nguồn implementation

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: app-gateway
  namespace: staging
spec:
  gatewayClassName: your-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 8080
      hostname: api.example.test
      allowedRoutes:
        namespaces:
          from: Same
~~~

Đây là mẫu có **gatewayClassName placeholder hợp lệ về hình dạng**; phải thay bằng tên **GatewayClass thực sự tồn tại và do controller quản lý**. Đặt **your-gateway-class** nguyên văn không có nghĩa sẽ được provision.

**GatewayClass không phải một Docker image**; nó xác định một loại Gateway do controller cụ thể xử lý. Nếu controller không hoạt động hoặc không có class phù hợp, Gateway có thể không được Programmed, không có địa chỉ nhận request.

### 9.2. HTTPRoute phải tham chiếu Gateway

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api-route
  namespace: staging
spec:
  parentRefs:
    - name: app-gateway
      sectionName: http
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: api-stable
          port: 8080
          weight: 90
        - name: api-canary
          port: 8080
          weight: 10
~~~

Để route được attach:

- **parentRefs.name** trỏ đúng Gateway và namespace theo quy tắc.
- **sectionName** khớp listener nếu có khai báo.
- Listener **protocol/port/hostname** và Route **hostnames** tương thích.
- **allowedRoutes** cho phép HTTPRoute từ namespace tương ứng.
- Route backends được controller resolve thành những Service hợp lệ.
- Controller status phản ánh route **Accepted** và những điều kiện cần thiết khác.

**Gateway listener không phải backend Pod**. Gateway nhận traffic, HTTPRoute chọn nhánh, Service/EndpointSlice cung cấp backend.

### 9.3. allowedRoutes kiểm soát ai được attach

Ví dụ Gateway do platform team đặt trong namespace **gateway-system**, ứng dụng ở namespace **app-team**. Nếu listener chỉ cho:

~~~yaml
allowedRoutes:
  namespaces:
    from: Same
~~~

thì HTTPRoute thuộc app-team **không được attach** vào listener ở gateway-system. Muốn chia sẻ Gateway phải cấu hình allowedRoutes theo chính sách phù hợp như namespace selector hoặc All, kết hợp quyền và governance. Đây là **quyết định bảo mật**, không phải chỉ thao tác “sửa cho Accepted=True”.

Không mở **from: All** trên Gateway công khai chỉ để thử canary khi tổ chức chưa có chính sách route ownership/hostnames.

### 9.4. Cross-namespace backendRefs và ReferenceGrant

HTTPRoute tham chiếu Service cùng namespace thường không cần ReferenceGrant:

~~~yaml
backendRefs:
  - name: api-stable
    port: 8080
~~~

Nếu Service nằm ở namespace khác:

~~~yaml
backendRefs:
  - name: api-stable
    namespace: backend-team
    port: 8080
~~~

thì theo mô hình bảo mật Gateway API, tham chiếu cross-namespace tới Service cần **ReferenceGrant** phù hợp do namespace **backend-team** cấp, trừ những ngoại lệ API rõ ràng không áp dụng trong ví dụ này.

Một ví dụ tối thiểu trong **namespace chứa backend**:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-route-from-staging
  namespace: backend-team
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: staging
  to:
    - group: ""
      kind: Service
      name: api-stable
~~~

**ReferenceGrant API version phải khớp CRDs đang cài**. Nó cho phép một kiểu tham chiếu được xác định, không tự tạo kết nối mạng hoặc override RBAC. Nên giới hạn to.name và from.namespace theo nguyên tắc least privilege.

Đừng nhầm **allowedRoutes** (ai được attach vào Gateway listener) với **ReferenceGrant** (ai được phép tham chiếu backend khác namespace). Hai loại quyền này kiểm soát những ranh giới khác nhau.

## 10. Status và conformance phải được kiểm chứng

Một HTTPRoute có thể tồn tại trong API nhưng không nhận traffic.

Lệnh điều tra:

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl -n staging get gateways.gateway.networking.k8s.io
kubectl -n staging get httproutes.gateway.networking.k8s.io
kubectl -n staging get gateway app-gateway -o yaml
kubectl -n staging get httproute api-route -o yaml
kubectl -n staging describe httproute api-route
~~~

Các thông tin quan trọng (khi controller báo trạng thái phù hợp):

| Điều kiện/trường | Câu hỏi |
| --- | --- |
| **GatewayClass status** | Controller có chấp nhận class không? |
| **Gateway.status.conditions[Accepted]** | Gateway cấu hình đã được controller chấp nhận? |
| **Gateway.status.conditions[Programmed]** | Dataplane config đã được lập trình theo ý định? |
| **Gateway.status.addresses** | Có địa chỉ Gateway được báo cáo? Thuộc mạng nào? |
| **Gateway listener status** | Listener đã được chấp nhận/lập trình và có route được attach? |
| **HTTPRoute.status.parents[]** | Route liên kết với những Gateway/listener nào? |
| **HTTPRoute Accepted** | Rule/route đã được Gateway nhận? |
| **HTTPRoute ResolvedRefs** | Backend references và những tham chiếu khác hợp lệ? |
| **observedGeneration** | Controller đã xử lý thế hệ spec mới nhất chưa? |

**Status đúng không thay thế một request thử nghiệm từ client**. Controller có thể Programmed nhưng firewall/route tới Gateway chưa cho client truy cập hoặc các Services không có Ready endpoints.

### 10.1. CRDs và controller không tự có trong mọi cluster

Trên một Kubernetes cluster chỉ có **Service, Ingress CRD chuẩn và kube-proxy**, Gateway API CRDs/controller có thể **chưa được cài**. Không được giả định:

~~~bash
kubectl get gatewayclasses
~~~

sẽ thành công ở mọi nơi. Nếu API server báo không có resource type, phải theo quy trình platform team để cài Gateway API CRDs/controller, hoặc học phần YAML dưới dạng phân tích mà không apply lên cluster đó.

**Không tự cài một controller Gateway trên production chỉ để hoàn thành lab.** Cài controller có thể tạo LoadBalancer, cấp public IP, cập nhật networking hoặc gây xung đột lớp ingress hiện tại.

### 10.2. Conformance và feature support

Gateway API có các mức độ hỗ trợ/tính năng; một controller có thể tự báo hỗ trợ một tập các features. Khi cần:

- Weighted backendRefs.
- Header/path matches nâng cao.
- URL rewrite hoặc request redirect.
- Retry/timeouts.
- Backend TLS.
- Traffic mirroring.
- Cross-namespace references.
- Policy attachment.

hãy kiểm tra **implementation conformance report và docs tương ứng phiên bản**. Không sử dụng một annotation/CRD từ controller A để “bật” chức năng tương tự trên controller B.

### 10.3. BackendRef không hợp lệ, không có endpoints và fallback

Phân biệt ba trạng thái:

1. **Tham chiếu không resolve**: Service không tồn tại, sai namespace/port hoặc thiếu ReferenceGrant. Route có thể báo **ResolvedRefs=False**; HTTPRoute spec có những semantics xử lý request hướng tới invalid backend khác với việc tự rải lại toàn bộ trọng số.
2. **Service resolve được nhưng không có Ready endpoints**: backendRef hợp lệ về API nhưng dataplane thiếu backend phục vụ; có thể nhận 503 hoặc lỗi theo hiện thực.
3. **Backend Ready nhưng trả HTTP 500/latency cao**: lỗi nghiệp vụ/runtime; Gateway không tự sửa bằng cách giảm trọng số trừ khi có policy/controller thay đổi weights.

Không giả định tất cả failures đều khiến Gateway chọn stable thay cho canary. **Fallback, retry và error response** phải được đọc từ spec, conformance và policy của controller đang dùng, rồi kiểm thử.

Với các backendRef invalid, Gateway API HTTPRoute có ngữ nghĩa lỗi đối với phần traffic hướng đến tham chiếu không hợp lệ; chính xác condition/status/error behavior cần được xác minh trên controller/version. **Không dùng invalid backend như cơ chế “weight 0” để tắt canary.** Hãy đặt weight về 0, giữ reference hợp lệ, hoặc thay desired state có kiểm soát.

## 11. Cách đo tỷ lệ phân phối và chất lượng canary

Khi kiểm thử trọng số, tối thiểu nên có khả năng biết một request tới **stable** hay **canary**:

- Header hoặc response body chỉ dùng trong lab để nhận diện version.
- Metrics ở Gateway với backend/service labels.
- Access logs của Gateway và backend, có request ID/correlation ID.
- Metrics từ stable và canary Deployments.
- Error rate, latency, saturation và business events.

### 11.1. Đếm đúng mẫu số

Nếu muốn đo “10% requests được chọn canary”:

\[
\hat{p}_{canary}=\frac{\text{requests được Gateway định tuyến tới nhánh canary}}{\text{tổng requests thuộc rule được đo}}
\]

Không thay mẫu số bằng:

- Tổng request của **mọi host/path** trên Gateway.
- Số Pod stable + canary.
- Số TCP connections đến Gateway khi HTTP/2 reuse nhiều requests.
- Số lần backend thực hiện attempt sau retry.
- Tổng responses HTTP 200 (bỏ qua request lỗi có thể làm tỷ lệ lệch).

**Định nghĩa metric rõ**: route selection, upstream request attempts, responses tới client, unique users hay sessions — mỗi đại lượng trả lời câu hỏi khác.

### 11.2. Đếm nhỏ dễ gây hiểu nhầm

Với tỷ trọng canary 10%, chạy 10 requests rồi thấy 0 canary **chưa chứng minh routing bị lỗi**. Nếu lựa chọn độc lập hoàn hảo, xác suất không gặp canary sau 10 request là:

\[
(1-0{,}1)^{10}\approx34{,}9\%
\]

Đây là phép tính thống kê để lý giải mẫu nhỏ, không phải quy luật của mọi proxy. Nếu chạy hàng nghìn requests độc lập, kiểm tra logs và vẫn thấy 0 canary, cần xem route Accepted, backendRef, policy affinity và rule precedence.

### 11.3. HTTP/2, keep-alive và caching

Một Gateway có thể xử lý nhiều HTTP requests trên cùng TCP connection. Một số dataplanes chọn backend theo request; một số cấu hình như sticky cookie/connection pinning có thể làm kết quả bị bó theo connection/session.

Để kiểm thử:

- Xác định Gateway implementation phân phối ở tầng **request, connection hay session** khi các policy đang bật.
- Dùng một client tool cho phép tạo nhiều requests và ghi response identity/metrics.
- Tránh để HTTP cache/CDN trả response mà không vào Gateway.
- Không suy phân phối từ một kết nối keep-alive duy nhất.
- Đánh giá các routes trùng hostname/path và ingress layers phía trước.

### 11.4. Lấy dữ liệu ở đúng tầng

Một hệ thống nhiều lớp:

~~~text
Client -> CDN -> Edge LB -> Gateway -> Service -> Pod
~~~

Tỷ lệ logs ở **CDN** có thể khác ở **Gateway** do cache và retries. Tỷ lệ ở **Pod** có thể khác do gateway retries hoặc Service load balancing. Khi canary báo lỗi, so trace/request IDs từ các tầng để biết traffic nào đã thật sự đi tới phiên bản mới.

### 11.5. SLO và decision gates

Không chỉ hỏi trọng số có đúng không; phải xem **canary có an toàn để mở rộng traffic không**.

Một bộ tín hiệu thường được xem xét:

| Nhóm | Câu hỏi |
| --- | --- |
| HTTP error rate | Canary có tăng 5xx/4xx bất thường so với stable không? |
| Latency | p95/p99 của canary có vượt SLO không? |
| Capacity | CPU, memory, restarts, HPA, throttling/OOM có bất thường không? |
| Dependency | DB/cache/broker saturation, connection pool, quota có tăng? |
| Business | Tỷ lệ thành công nghiệp vụ, thanh toán, tạo đơn, idempotency |
| Availability | Ready endpoints, Gateway/Route status, DNS/LB reachable |
| Security | Auth failures, unexpected routes, TLS policy violations |
| Traffic | Count đã đủ để kết luận với độ tin cậy phù hợp? |

Một canary chỉ nhận 1% traffic có thể có **mẫu quá nhỏ** để đánh giá lỗi hiếm. Thiết kế thời gian quan sát và ngưỡng theo lượng traffic thực tế, không cam kết “theo dõi một phút là đủ” cho mọi hệ thống.

## 12. Lab: phân phối 90/10 qua HTTPRoute của Gateway API

Lab dựng hai ứng dụng HTTP nhỏ, **stable** và **canary**, mỗi phiên bản có Deployment và Service ClusterIP riêng. Một HTTPRoute dùng **backendRefs weight: 90/10** để phân phối requests phù hợp. Khi làm xong, bạn có thể tăng tỷ lệ canary, đo từ response identity và rollback về stable.

**Đây là lab có điều kiện về hạ tầng.** Nó không tự cài Gateway API CRDs/controller, không tự mở public Internet và không tự biết GatewayClass của cluster. Nếu cluster không có controller phù hợp, hãy đọc manifest để học semantics, báo thiếu điều kiện triển khai, **không tự cài phần mềm cluster-wide** chỉ vì muốn thử.

### 12.1. Điều kiện và phạm vi an toàn

- Cluster thử nghiệm hoặc namespace lab được cấp, **không dùng production**, nhất là khi GatewayClass có thể tạo external LoadBalancer.
- Có **Gateway API HTTPRoute/Gateway CRDs tương thích v1** và Gateway controller hỗ trợ weighted HTTPRoute backendRefs.
- Platform team cung cấp **GatewayClass thực** có thể dùng với listener HTTP trong môi trường private/lab, hoặc đã có Gateway dùng chung với quyền allowedRoutes phù hợp.
- Có quyền tạo Namespace (nếu cần), Deployments, Services, Gateway, HTTPRoute trong **namespace weight-lab** và đọc status tương ứng.
- Linux nodes có thể kéo **python:3.12-alpine**, namespace còn quota CPU/memory tối thiểu.
- Có một **đường mạng hợp lệ tới Gateway listener** hoặc được cấp quyền quan sát metrics Gateway; không tự mở security groups ra toàn Internet.
- Không cần Service type NodePort, hostNetwork, hostPath hoặc privileged container trong bài.
- Không sử dụng controller-specific policies trong lab cơ bản để kết quả weighted split dễ quan sát.

Kiểm tra cluster:

~~~bash
kubectl config current-context
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl get nodes -o wide
kubectl auth can-i create namespaces
~~~

Nếu không thấy **Gateway**, **HTTPRoute** hoặc **GatewayClass**, không tiếp tục apply các manifest Gateway API; đây là thiếu điều kiện nền tảng, không phải lỗi cú pháp route.

**Không tự ý thay GatewayClass** bằng một tên đoán mò. Một GatewayClass có thể provision public LB gây chi phí/phạm vi truy cập mới.

### 12.2. Bước 1 — Tạo namespace lab

~~~bash
kubectl create namespace weight-lab
kubectl auth can-i create deployments -n weight-lab
kubectl auth can-i create services -n weight-lab
kubectl auth can-i create gateways.gateway.networking.k8s.io -n weight-lab
kubectl auth can-i create httproutes.gateway.networking.k8s.io -n weight-lab
~~~

Nếu không có quyền tạo namespace, sử dụng namespace thử nghiệm được cấp, sửa đồng bộ **metadata.namespace** và mọi lệnh **-n**. Không dùng namespace đang có Gateway/HTTPRoute của ứng dụng khác nếu chưa được cấp quyền.

### 12.3. Bước 2 — Lưu backends.yaml: Deployment stable

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: weight-stable
  namespace: weight-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: weight-demo
      track: stable
  template:
    metadata:
      labels:
        app.kubernetes.io/name: weight-demo
        track: stable
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              import os
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path in ("/readyz", "/livez"):
                          status, body = 200, b"ok\n"
                      elif self.path == "/":
                          status = 200
                          body = (json.dumps({
                              "track": os.getenv("TRACK"),
                              "pod": os.getenv("POD_NAME")
                          }) + "\n").encode()
                      else:
                          status, body = 404, b"not found\n"
                      self.send_response(status)
                      self.send_header("Content-Type", "application/json")
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: TRACK
              value: stable
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 40Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: weight-stable
  namespace: weight-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: weight-demo
    track: stable
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
~~~

**Cấu trúc lab:** Service **weight-stable** chọn **chỉ** những Pod mang track=stable. Port của Service là 8080; container server cũng listen 8080. Readiness/liveness là HTTP endpoints đơn giản, không phụ thuộc hệ thống bên ngoài.

### 12.4. Bước 3 — Thêm Deployment và Service canary vào cùng backends.yaml

Nối sau nội dung bước trước:

~~~yaml
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: weight-canary
  namespace: weight-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: weight-demo
      track: canary
  template:
    metadata:
      labels:
        app.kubernetes.io/name: weight-demo
        track: canary
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: python:3.12-alpine
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              import os
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path in ("/readyz", "/livez"):
                          status, body = 200, b"ok\n"
                      elif self.path == "/":
                          status = 200
                          body = (json.dumps({
                              "track": os.getenv("TRACK"),
                              "pod": os.getenv("POD_NAME")
                          }) + "\n").encode()
                      else:
                          status, body = 404, b"not found\n"
                      self.send_response(status)
                      self.send_header("Content-Type", "application/json")
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
            - name: TRACK
              value: canary
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 40Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: weight-canary
  namespace: weight-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: weight-demo
    track: canary
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
~~~

**Không dùng cùng Service selector cho stable và canary**. Nếu hai Services đều chọn mọi Pod track=stable/canary, trọng số HTTPRoute giữa hai Services sẽ mất ý nghĩa vì mỗi Service lại có thể đưa traffic tới cả hai versions.

### 12.5. Bước 4 — Kiểm tra Deployment và EndpointSlice

~~~bash
kubectl apply --dry-run=server -f backends.yaml
kubectl apply -f backends.yaml

kubectl -n weight-lab rollout status \
  deployment/weight-stable --timeout=180s
kubectl -n weight-lab rollout status \
  deployment/weight-canary --timeout=180s

kubectl -n weight-lab get deployments,pods,services -o wide
kubectl -n weight-lab get endpointslices \
  -l 'kubernetes.io/service-name=weight-stable'
kubectl -n weight-lab get endpointslices \
  -l 'kubernetes.io/service-name=weight-canary'
~~~

Phải thấy hai Services có EndpointSlices tương ứng các Pod **Ready** của từng version. Khi chưa có backend Ready, **không tăng trọng số canary để thử xem lỗi gì**; xem Pod logs, readiness, resources và Events.

### 12.6. Bước 5 — Lưu gateway-and-route.yaml

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: weight-gateway
  namespace: weight-lab
spec:
  gatewayClassName: your-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 8080
      hostname: weight.example.test
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: weight-route
  namespace: weight-lab
spec:
  parentRefs:
    - name: weight-gateway
      sectionName: http
  hostnames:
    - weight.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: weight-stable
          port: 8080
          weight: 90
        - name: weight-canary
          port: 8080
          weight: 10
~~~

**Trước khi apply, bắt buộc thay gatewayClassName: your-gateway-class** bằng một GatewayClass được platform team xác nhận cho lab. Tên giả có thể hợp lệ về cú pháp nhưng controller không provision dataplane.

**weight.example.test** là hostname thử nghiệm, không phải DNS public được Kubernetes tạo. Cần dùng **Host header** phù hợp khi test và bảo đảm request thực sự đến đúng Gateway listener.

Listener **port: 8080** là cổng logical khai báo ở Gateway. Controller có thể cung cấp địa chỉ dịch vụ/ngõ vào khác tùy LB/proxy implementation; không tự suy rằng Internet luôn truy cập được port 8080 chỉ từ YAML.

### 12.7. Bước 6 — Apply Gateway/HTTPRoute và kiểm tra status

~~~bash
kubectl apply --dry-run=server -f gateway-and-route.yaml
kubectl apply -f gateway-and-route.yaml

kubectl -n weight-lab get gateways,httproutes
kubectl -n weight-lab get gateway weight-gateway -o yaml
kubectl -n weight-lab get httproute weight-route -o yaml
~~~

Trong status, tìm:

- Gateway **Accepted=True** và **Programmed=True** nếu controller báo những điều kiện này.
- Listener **http** được accepted/programmed và cho phép HTTPRoute attachment.
- HTTPRoute **status.parents[].conditions[Accepted]=True** cho Gateway đang xem.
- HTTPRoute **ResolvedRefs=True**.
- **observedGeneration** tương ứng generation mới sau apply.
- **Gateway.status.addresses** nếu có, cùng thông tin entrypoint thực do controller cấp.

**Đừng coi một HTTPRoute mới được lưu là traffic split đã chạy.** Nếu status thiếu hoặc False, xem Events/logs của Gateway controller theo quyền được cấp và tài liệu platform; không tự đổi GatewayClass khi chưa xác nhận.

Nếu controller không provision Gateway riêng trong namespace hoặc phải dùng Gateway chia sẻ, lab phải được điều chỉnh bởi platform team với **parentRefs** và **allowedRoutes** phù hợp. Không tự attach HTTPRoute vào một Gateway production.

## 13. Kiểm thử phân phối 90/10 bằng request thật

### 13.1. Xác định đường truy cập Gateway thực

Một số controller báo IP/hostname ở Gateway status:

~~~bash
kubectl -n weight-lab get gateway weight-gateway \
  -o jsonpath='{.status.addresses[*].value}{"\n"}'
~~~

Nhưng:

- Giá trị có thể là **private IP**, **hostname** hoặc không có.
- Entry port từ mạng client có thể được map khác với listener port 8080 tùy hạ tầng.
- Firewall/VPN/LB cần cho phép client đi tới endpoint.
- Không có status address **không tự chứng minh** HTTPRoute rule sai; có thể controller chưa provision hoặc sử dụng entrypoint khác.
- **kubectl port-forward** tới một Service do controller tạo có thể hỗ trợ debug nếu platform chỉ rõ Service đó, nhưng nó kiểm thử đường khác với truy cập thực và không phải hành vi portable của Gateway API.

Với cluster private, dùng **địa chỉ và cổng được platform team cung cấp**. Không mở public security group để thử Lab.

### 13.2. Gửi request với hostname phù hợp

Giả sử địa chỉ Gateway reachable và entryport đúng **8080** trong mạng lab:

~~~bash
GATEWAY_URL="http://REACHABLE_GATEWAY_ADDRESS:8080/"

curl -v --connect-timeout 5 --max-time 10 \
  -H 'Host: weight.example.test' "$GATEWAY_URL"
~~~

**REACHABLE_GATEWAY_ADDRESS** là placeholder phải thay bằng IP/hostname thật. Nếu platform expose listener theo cổng khác, thay URL đúng entryport đó. Không dùng **https://** khi Gateway listener demo mới chỉ khai báo protocol HTTP.

Nếu Host header sai, một request có thể không khớp HTTPRoute và nhận 404. Đừng kết luận canary thất bại khi thực chất request không vào rule.

### 13.3. Tạo nhiều request độc lập và đếm response identity

Khi curl đơn lẻ thành công, dùng:

~~~bash
GATEWAY_URL="http://REACHABLE_GATEWAY_ADDRESS:8080/"

for i in $(seq 1 200); do
  curl -fsS --connect-timeout 5 --max-time 10 \
    -H 'Host: weight.example.test' "$GATEWAY_URL" \
    | grep -o '"track": "[^"]*"' || echo 'REQUEST_FAILED'
done | sort | uniq -c
~~~

Đầu ra **có thể** tương tự:

~~~text
180 "track": "stable"
 20 "track": "canary"
~~~

Đây là **ví dụ số liệu minh họa**, không phải kết quả được bảo đảm. Chạy 200 requests có thể cho tỷ lệ khác 90:10, vì sampling và implementation. Nếu thấy REQUEST_FAILED, ghi rõ số lỗi; **không loại hết request lỗi rồi tự tuyên bố tỷ lệ chính xác**.

Để đo production, ưu tiên Gateway access logs/metrics với request IDs và backend labels thay vì chỉ dựa vào mẫu curl thủ công.

### 13.4. Cách diễn giải kết quả

| Quan sát | Có thể có nghĩa | Việc tiếp theo |
| --- | --- | --- |
| Khoảng 90/10 sau đủ nhiều requests | Rule/implementation có thể đang hoạt động đúng | Xác minh metrics/logs và SLO |
| 0 canary sau 10 requests | Mẫu quá nhỏ, vẫn có thể ngẫu nhiên | Tăng mẫu, đọc route status |
| 0 canary sau hàng nghìn requests | Route/match/affinity/backend config đáng nghi | Xem HTTPRoute status và Gateway logs |
| Canary nhận phần lớn traffic | Weight sai, routes overlap, policy override | Kiểm tra source desired state và matches |
| Chỉ nhận 404 | Host/path listener không khớp hoặc app trả 404 | Kiểm tra route match và response origin |
| Nhận 503 | Backend thiếu endpoints, refs/policy lỗi | Kiểm tra EndpointSlice và dataplane |
| Mọi request timeout | Gateway IP/port không reachable, LB/firewall | Kiểm tra entrypoint trước khi sửa weights |
| Stable tốt, canary 5xx | Version mới lỗi hoặc dependency issue | Giữ/tắt canary, xem logs/metrics |
| Trọng số nhìn sai với session sticky | Affinity/cookie/connection pinning | Đo độc lập requests/unique users |

**Lưu ý:** Khi báo cáo, giữ tên metric và nhãn track nhất quán để không đếm nhầm canary. Không đưa thông tin release nội bộ hoặc dữ liệu nhạy cảm vào response body của ứng dụng production nếu trái với chính sách bảo mật.

## 14. Thay trọng số và rollback an toàn

### 14.1. Đổi tỷ trọng sau khi có dữ liệu

Các nấc minh họa:

~~~text
Giai đoạn 0: stable 100, canary   0
Giai đoạn 1: stable  99, canary   1
Giai đoạn 2: stable  95, canary   5
Giai đoạn 3: stable  90, canary  10
Giai đoạn 4: stable  75, canary  25
Giai đoạn 5: stable  50, canary  50
Giai đoạn 6: stable   0, canary 100
~~~

Đây là **lộ trình minh họa**, không phải khuyến nghị bắt buộc. Nấc tăng và thời gian quan sát phụ thuộc traffic volume, error budget, capacity và rủi ro nghiệp vụ. Với dịch vụ có transactions nhạy cảm, cần dùng strategy, feature flags hoặc cohort gating phù hợp hơn chỉ chia ngẫu nhiên HTTP requests.

Thay đúng **weight** trong **gateway-and-route.yaml**, giữ nguyên parentRefs, hostname, backendRefs và Service ports:

~~~yaml
backendRefs:
  - name: weight-stable
    port: 8080
    weight: 95
  - name: weight-canary
    port: 8080
    weight: 5
~~~

Sau khi sửa:

~~~bash
kubectl diff -f gateway-and-route.yaml
kubectl apply --dry-run=server -f gateway-and-route.yaml
kubectl apply -f gateway-and-route.yaml
kubectl -n weight-lab get httproute weight-route -o yaml
~~~

**kubectl diff** có thể trả exit code 1 khi có khác biệt dự kiến. Kiểm tra status **observedGeneration** và response metrics sau mỗi thay đổi; **apply thành công** chỉ là bước đầu.

### 14.2. Rollback traffic về stable

Nếu canary có error rate/latency vượt ngưỡng, một rollback traffic có thể đặt:

~~~yaml
backendRefs:
  - name: weight-stable
    port: 8080
    weight: 100
  - name: weight-canary
    port: 8080
    weight: 0
~~~

Áp dụng qua nguồn desired state theo quy trình. Sau đó:

1. Xác minh HTTPRoute đã được controller xử lý thế hệ mới.
2. Đo **request selection** thực tế, không chỉ nhìn YAML.
3. Kiểm tra **connections đang mở** và những request in-flight; thay weight không bảo đảm cắt ngay kết nối cũ.
4. Giữ ổn định backend stable và quan sát SLO phục hồi.
5. Kiểm tra data migrations/feature flags vì **traffic rollback không tự hoàn nguyên dữ liệu**.
6. Điều tra nguyên nhân và quyết định rollback image/cấu hình riêng nếu cần.

**Rollback HTTPRoute không phải kubectl rollout undo của Deployment.** Hai công cụ thay đổi hai loại desired state khác nhau. Nếu muốn rollback cả image và traffic, phải phối hợp hai thay đổi và xác minh tương thích.

### 14.3. Không xóa Service canary quá sớm

Một số controller cần giải quyết backendRefs dù weight=0 để đánh giá route validity. Hơn nữa, rollback window có thể cần backend canary để điều tra. **Không xóa ngay Service/Deployment canary** khi vừa đặt weight về 0, nếu còn config và lifecycle dependencies.

Khi kết thúc lab có thể xóa toàn bộ tài nguyên **theo đúng thứ tự**; trong production cần cleanup policy, GitOps state và retention.

### 14.4. Dọn lab đúng phạm vi

~~~bash
kubectl -n weight-lab delete httproute weight-route --ignore-not-found
kubectl -n weight-lab delete gateway weight-gateway --ignore-not-found
kubectl -n weight-lab delete service weight-stable weight-canary --ignore-not-found
kubectl -n weight-lab delete deployment weight-stable weight-canary --ignore-not-found
~~~

Chỉ xóa **namespace weight-lab** nếu bạn tạo riêng và xác minh không chứa tài nguyên của người khác. Nếu platform team cung cấp **Gateway dùng chung**, **không xóa Gateway đó**. Chỉ dọn HTTPRoute/Services/Deployments thuộc lab.

Nếu controller đã tạo LoadBalancer/Service/addresses phụ trợ, xác minh lifecycle/cleanup theo nền tảng; không mặc định xóa YAML đã thu hồi ngay mọi cloud resource hoặc firewall rule được tạo ngoài Kubernetes.

## 15. Xung đột chính sách và phạm vi hiện thực

Trong cluster thực, một HTTP request có thể đi qua edge load balancer, Gateway listener, HTTPRoute, Service, sidecar/mesh rồi ứng dụng. Nhiều tầng cùng có thể cấu hình **timeout, retry, TLS, affinity hoặc rate limit**.

### 15.1. Không có một thứ tự override chung cho mọi controller

Giả sử:

~~~text
Edge LB: timeout 30 giây
Gateway policy: timeout 15 giây
HTTPRoute policy: timeout 10 giây
Backend app: timeout 20 giây
Java client: timeout 5 giây
~~~

Ai dừng kết nối trước phụ thuộc loại timeout, vị trí thực thi và trạng thái request. **Idle timeout, connect timeout, per-request timeout và retry timeout không cùng ngữ nghĩa**.

Nếu controller hỗ trợ attach policy tới Gateway, Route, Service hoặc Backend, cần xác minh:

- **Policy gắn vào object nào**, namespace nào?
- Hai policies cùng loại có conflict resolution/precedence ra sao?
- Có default policy của platform không xuất hiện trong HTTPRoute của app?
- Policy status/conditions có báo Accepted/Programmed hoặc trạng thái hỗ trợ khác?
- Khi policy lỗi, controller bỏ qua, trả lỗi hay từ chối route?
- Thứ tự filters, policy và retries có ảnh hưởng cách chọn backend không?

**Không tự áp một thứ tự ưu tiên chung cho mọi Ingress/Gateway implementations.**

### 15.2. Ingress annotations không portable

Một canary annotation trên Ingress controller có thể tương tác với:

- Cookie/source-IP affinity.
- Rewrite path/host.
- Header-based canary.
- Rate limiting và auth middleware.
- TLS redirect.
- Timeout/retry.

Khi đổi controller, cần kiểm kê từng annotation và viết lại bằng policy/CRD được controller mới hỗ trợ, rồi kiểm tra behavior trên request thật. **Cùng tên công dụng không bảo đảm cùng semantics**.

### 15.3. Hostname/Route ownership trên Gateway dùng chung

Nếu nhiều namespaces có quyền attach HTTPRoutes vào Gateway công khai, một nhóm có thể tạo route cạnh tranh với **api.example.com** của nhóm khác.

Bảo vệ bằng:

- Listener hostnames, **allowedRoutes** và namespace policy hẹp.
- RBAC cấp create/update cho Gateway, HTTPRoute và policy CRDs theo vai trò.
- Admission/lint phát hiện hostname trùng, backend sai port, cross-namespace references không có quyền.
- **ReferenceGrant** do backend owner cấp hẹp và có audit.
- Review GitOps và phê duyệt thay weight lớn hoặc chuyển 100% traffic.
- Quan sát route conflict và status trên Gateway listener.

Quyền sửa HTTPRoute weight=100 có thể chuyển **toàn bộ traffic của rule** mà không hề sửa image Deployment. Vì vậy route ownership là một phần của kiểm soát production.

## 16. GitOps, release orchestration và rollback

Một canary release có ít nhất hai tập desired state:

1. **Ứng dụng:** image digest, Deployment, ConfigMap/Secret, Service, Pod readiness.
2. **Định tuyến:** HTTPRoute backendRefs weights, matches, references và những policy liên quan.

### 16.1. Quy trình progressive delivery

~~~mermaid
flowchart TD
    A["Chuẩn bị image/config"] --> B["Deploy canary + Service"]
    B --> C["Readiness, smoke test, compatibility"]
    C --> D{"Preflight đạt?"}
    D -->|Không| X["Không tăng traffic"]
    D -->|Có| E["HTTPRoute 99 stable / 1 canary"]
    E --> F["Đo route selections, backend và SLO"]
    F --> G{"Error, latency, capacity đạt?"}
    G -->|Không| R["Rollback weight về stable"]
    G -->|Có| H["Tăng 5 / 10 / 25 / 50 từng nấc"]
    H --> I["Quan sát đủ mẫu sau mỗi nấc"]
    I --> J{"Tiếp tục đạt?"}
    J -->|Không| R
    J -->|Có| K["Chuyển hoàn toàn khi phê duyệt"]
    K --> L["Giữ rollback window và cleanup"]
~~~

**Backend mới phải sẵn sàng trước khi nhận traffic.** Nếu route được cập nhật trước khi canary có Ready endpoint, request tới nhánh canary có thể lỗi.

### 16.2. Gắn image, config và route revision

~~~text
Git commit / release ID
  -> Stable image digest
  -> Canary image digest
  -> ConfigMap/Secret version
  -> Deployment revision
  -> Services + EndpointSlices
  -> HTTPRoute backendRefs weights
  -> Gateway/policy revision
  -> Test result và metrics
~~~

Nếu rollback image, cần xác minh data migrations và cấu hình hiện tại còn tương thích image cũ. **Traffic rollback một mình không hoàn nguyên DB migration, side effects hoặc Secret rotation.**

### 16.3. GitOps drift khi patch tay

Trong sự cố, người trực có thể patch HTTPRoute về stable=100. Nếu GitOps đang đồng bộ bản 50/50 từ Git, reconciler có thể ghi đè rollback rất nhanh.

Quy trình cần:

- Cập nhật Git/Helm/Kustomize hoặc controller rollout là **single source of truth**.
- Có cơ chế khẩn cấp tạm ngưng reconcile được tổ chức cho phép, nếu thực sự cần.
- Audit thay đổi và xác minh status sau reconcile.
- Phối hợp field ownership/Server-Side Apply khi nhiều bộ quản lý cùng sửa route.

**Không để hai controllers điều chỉnh cùng HTTPRoute.backendRefs weights mà không định nghĩa quyền sở hữu.**

### 16.4. Có nên tự động hóa?

Progressive-delivery tooling có thể tăng trọng số theo metrics, nhưng tính năng tích hợp Gateway API, Ingress, Service mesh và hỗ trợ CRD khác nhau giữa các bộ công cụ/phiên bản.

Một bộ điều khiển tự động cần:

- Metrics provider chính xác và đủ sample size.
- SLO/abort threshold, time window rõ.
- Pause/rollback khi metrics không sẵn có.
- Capacity/readiness preflight.
- Quyền route hẹp và audit.
- Chống conflict với GitOps.
- Kế hoạch fallback khi chính rollout controller hỏng.

Tự động tăng weight khi metric chưa đủ tin cậy có thể khuếch đại lỗi nhanh hơn thao tác có giám sát.

## 17. Tình huống: tỷ lệ đúng nhưng canary vẫn lỗi

Giả sử metrics Gateway báo:

~~~text
Route selection: stable 90.2%, canary 9.8%
Canary error rate: 15%
Stable error rate: 0.2%
~~~

Tỷ lệ gần 90/10 **không chứng minh canary thành công**. Cần phân biệt:

- **Image mới lỗi:** HTTP 5xx, exceptions, không tương thích runtime.
- **Config sai:** thiếu Secret/ConfigMap, sai URL dependency.
- **Thiếu capacity:** canary chỉ có một Pod, throttle CPU hoặc OOM.
- **Dependency lỗi:** DB/cache/broker latency và quota.
- **Routing sai:** Service selector, backendRef port, route match.
- **Policy khác:** timeout, retry, sticky affinity và source IP.
- **Retry nghiệp vụ:** giao dịch lặp do thiếu idempotency key.

Khi vượt ngưỡng abort, rollback weight có kiểm soát, xác minh metrics phục hồi rồi điều tra, **không tăng canary để thử thêm khi error rate đang đe dọa SLO**.

## 18. Bảng sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Apply HTTPRoute thành công nhưng không có traffic | Controller/Gateway chưa Programmed hoặc route chưa Accepted | GatewayClass, Gateway/HTTPRoute status |
| Không thấy Gateway address | LB/controller chưa provision, policy private | Gateway status và platform documentation |
| Accepted=False | Listener allowedRoutes/hostname/parentRef không phù hợp | parentRefs, sectionName, allowedRoutes |
| ResolvedRefs=False | Service/port sai, thiếu ReferenceGrant | backendRefs, namespace và Service ports |
| Stable nhận 100%, canary 0% | Weight 0, rule khác được chọn, canary không match | HTTPRoute, host/path, logs |
| Canary nhận nhiều hơn weight | Mẫu nhỏ, sticky, retry, proxy khác | Request IDs, metrics tầng Gateway |
| HTTP 404 từ Gateway | Host/path không khớp hoặc listener chưa attach | Host header, Gateway listener, route rules |
| HTTP 503 nhánh canary | Không có Ready endpoint hoặc backend unavailable | EndpointSlice, Pod readiness, Gateway logs |
| Canary Pod quá tải | Weight tăng nhưng replica/capacity chưa đủ | HPA, CPU/memory, requests |
| Backend requests không đạt 90/10 | Retry/affinity/connection reuse hoặc mẫu số sai | Route decisions vs attempts/responses |
| Ingress canary annotation không hiệu lực | Sai IngressClass/controller/version | Controller logs và docs |
| Cross-namespace backend không route | Thiếu ReferenceGrant | ReferenceGrant thuộc namespace backend |
| HTTPS client tốt nhưng backend không TLS | TLS chỉ terminate tại Gateway | Upstream/backend TLS policy |
| Rollout kẹt khi scale canary | Node requests, affinity/taints/quota | Pod Events, Node Allocatable |
| Patch rollback bị đảo ngược | GitOps/controller reconcile spec cũ | Git revision và reconcile status |
| Kết nối cũ vẫn tới canary sau rollback | Keepalive/HTTP2, in-flight requests | Proxy connection lifecycle |
| Hai HTTPRoutes cùng host/path | Rule conflict/precedence chứ không phải split | Các routes cùng listener |
| Controller được đổi, policy khác đi | Extensions không portable | Version, conformance, migration tests |
| Request thành công nhưng cohort sai | Weighted requests khác unique users | Sticky policy, identity/feature flags |
| Server dry-run thành công nhưng route không phục vụ | Dry-run không provision dataplane | Programmed/Accepted, request thật |

### 18.1. Các lệnh kiểm tra nhanh

~~~bash
kubectl config current-context
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl -n production get gateways,httproutes
kubectl -n production get gateway checkout-gateway -o yaml
kubectl -n production get httproute checkout-route -o yaml

kubectl -n production get deployments,services -o wide
kubectl -n production get endpointslices \
  -l 'kubernetes.io/service-name=checkout-canary' -o yaml

kubectl -n production get pods \
  -l 'app.kubernetes.io/name=checkout-canary' -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Thay tên objects và namespace bằng giá trị thực. Nếu cluster chỉ có Ingress API, các lệnh Gateway API sẽ không hoạt động cho đến khi có CRDs/controller được cấp phép.

### 18.2. Chẩn đoán theo tầng

~~~mermaid
flowchart TD
    A["Gateway API CRDs/controller có?"] --> B{"Gateway Programmed?"}
    B -->|Không| X["Controller, listener, LB"]
    B -->|Có| C{"HTTPRoute Accepted + ResolvedRefs?"}
    C -->|Không| Y["parentRefs, hostname, backendRef, ReferenceGrant"]
    C -->|Có| D{"Stable/canary Services có Ready endpoints?"}
    D -->|Không| Z["Labels, Pod readiness, EndpointSlice"]
    D -->|Có| E{"Request Host/path đúng tới Gateway?"}
    E -->|Không| F["DNS, entrypoint, firewall, LB"]
    E -->|Có| G{"Measured split hợp lý?"}
    G -->|Không| H["Weight, precedence, affinity, retry, mẫu nhỏ"]
    G -->|Có| I["SLO, capacity, business outcome"]
~~~

**Không thay weight để che lỗi TLS, DNS, NodePort, Pod readiness hoặc Gateway controller.**

## 19. Những giới hạn của phân phối theo yêu cầu

### 19.1. Percent requests khác percent users

Một người dùng có thể tạo hàng trăm requests. Nếu chia backend theo request không sticky, người này có thể lúc dùng stable, lúc dùng canary. Các phiên bản khác nhau về cookie/session, response format hay DB schema có thể gây lỗi.

Muốn **phân nhóm unique users**, phải có identity-based cohort assignment, stable hashing/cookie hoặc feature flags và kiểm chứng quyền riêng tư. Weighted split 10% requests **không tự chọn 10% người dùng**.

### 19.2. Percent requests khác percent work

Một request checkout có thể dùng 500ms CPU còn healthz chỉ dùng 1ms. Hai versions cùng nhận 50% requests không có nghĩa chia đều 50% CPU, database connections hoặc chi phí. Cần phân loại API operations, payload sizes, concurrency và cache hit.

### 19.3. Trọng số tĩnh không tự phản ứng với lỗi

Nếu canary OOM liên tục, Service có thể không còn Ready endpoints trong khi HTTPRoute vẫn giữ **weight:10**. **Trọng số tĩnh không phải circuit breaker tự động**. Muốn tự giảm weight theo SLO phải dùng controller/policy có metrics, rollback và phạm vi hỗ trợ được kiểm chứng.

## 20. Checklist phát hành weighted traffic

### API, status và đường vào

- [ ] Gateway API CRDs/versions và controller tương thích đã có chưa?
- [ ] GatewayClass được platform team xác nhận, không phải tên đoán?
- [ ] Gateway Accepted/Programmed, listener có hostname/protocol/port đúng?
- [ ] HTTPRoute Accepted/ResolvedRefs và observedGeneration mới nhất?
- [ ] parentRefs, sectionName, allowedRoutes, hostnames/path matches chính xác?
- [ ] Không có HTTPRoute/Ingress khác cạnh tranh cùng host/path ngoài ý muốn?
- [ ] BackendRef Service name/namespace/port đúng, ReferenceGrant nếu cross-namespace?
- [ ] Gateway address reachable từ client được phép, DNS/Host/firewall đúng?
- [ ] Các features/policies đã kiểm tra conformance của controller hiện tại?

### Backend readiness, capacity và compatibility

- [ ] Stable và canary Services có selectors tách biệt, EndpointSlices Ready?
- [ ] Canary Deployment có replicas, requests/limits và readiness phù hợp?
- [ ] HPA/node autoscaler có capacity cho **weight tiếp theo**, không chỉ weight hiện tại?
- [ ] Image digest, ConfigMap/Secret và schema chạy tương thích khi old/new cùng tồn tại?
- [ ] API contract, database migration và idempotency của retry đã được kiểm tra?
- [ ] TLS, auth, mTLS, NetworkPolicy/CNI, egress policy và backend identity đã được xác minh?
- [ ] Có rollback path khi một dependency mới của canary không tương thích?

### Trọng số, quan sát và chính sách

- [ ] Weights là số tương đối đúng, ít nhất một backend hợp lệ có weight dương?
- [ ] Đã phân biệt split theo HTTP requests với Pods, TCP connections và unique users?
- [ ] Metric denominator lấy từ **requests khớp rule đang quan sát**?
- [ ] Có request IDs/headers/metrics tách stable và canary mà không lộ dữ liệu bí mật?
- [ ] Retry, timeouts, sticky sessions, cache và mirroring có làm tỷ lệ đo lệch?
- [ ] Chính sách phụ thuộc controller đã được kiểm tra theo version và conflict resolution?
- [ ] Có SLO/error budget, abort threshold và cửa sổ quan sát đủ mẫu?
- [ ] Canary có metrics latency p95/p99, error rate, saturation và business success?

### Release và rollback

- [ ] Đã deploy backend mới trước khi gửi traffic đến đó?
- [ ] Đã thực hiện bước canary 1%/5%/10% theo mức độ rủi ro phù hợp?
- [ ] Có phê duyệt khi tăng weight lớn hoặc chuyển 100%?
- [ ] Có cách rollback HTTPRoute weight về stable và xác minh controller đã áp dụng?
- [ ] Có phương án rollback image/config/data riêng khi cần?
- [ ] GitOps/rollout controller có một nguồn desired state rõ, không ghi đè patch khẩn cấp?
- [ ] Đã đánh giá long-lived connections, in-flight requests và graceful drain?
- [ ] Quyền sửa HTTPRoute, Gateway, ReferenceGrant, policy CRDs được giới hạn?
- [ ] Có runbook khi Gateway controller/LB mất khả năng quản lý route?
- [ ] Có cleanup plan cho canary resources và rollback window sau thành công?

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Deployment 9 stable Pods, 1 canary Pod = 90/10 traffic” | Replica ratio không quyết định HTTPRoute weighting |
| “Tổng weight bắt buộc là 100” | Weights là tỷ lệ tương đối; 9:1 bằng 90:10 |
| “Không khai báo weight là 100 cho backend đầu” | HTTPRoute weight mặc định thường là 1 |
| “Chạy 10 requests luôn có đúng 1 canary” | Sampling và thuật toán implementation không bảo đảm thế |
| “10% traffic nghĩa 10% users” | Weighted requests khác identity cohort |
| “Hai HTTPRoutes cùng hostname/path tự cân bằng 90/10” | Route conflict/precedence, không phải weighted backendRefs |
| “Ingress chuẩn hỗ trợ trường canary-weight portable” | Weighting của Ingress thường controller-specific |
| “Nginx canary annotation chạy trên Traefik/HAProxy” | Cần config và version đúng của controller |
| “HTTPRoute apply thành công nghĩa route phục vụ được” | Cần Gateway/Route status, endpoints và request thật |
| “Gateway API luôn có sẵn trong mọi cluster” | Cần CRDs và Gateway controller triển khai |
| “Service canary tồn tại nghĩa có Ready Pods” | Phải kiểm tra Pod readiness và EndpointSlice |
| “HTTPS client → Gateway là TLS end-to-end” | Gateway → backend TLS cần policy/upstream riêng |
| “Weight tự giảm khi canary lỗi” | Cần health/outlier/rollback controller được hỗ trợ |
| “Retry không làm lệch thống kê” | Backend attempts và route decisions có thể khác |
| “Sticky sessions sẽ bảo đảm 90/10 unique users” | Tùy hashing/cookie và lưu lượng từng phiên |
| “Weight=10 là giới hạn tối đa 10 req/s” | Weight là tỷ lệ phân phối, không phải rate limit |
| “Request mirroring là cho 10% khách hàng dùng canary thật” | Mirroring sao chép traffic, không đồng nghĩa phục vụ response |
| “AllowedRoutes và ReferenceGrant giống nhau” | Một cái giới hạn Route attachment; cái kia cấp quyền cross-ns ref |
| “Không thấy canary thì tăng weight lên 100 để test” | Phải xem Host/path, Accepted, ResolvedRefs và endpoints trước |
| “Rollback route có thể khôi phục mọi DB migration” | Route, image, config và data thay đổi độc lập |
| “Patch tay emergency rollback đủ khi GitOps đang chạy” | Reconciler có thể hoàn nguyên patch ngay |
| “Mọi controller hỗ trợ policy retry/TLS/affinity giống nhau” | Phải kiểm tra conformance, CRDs và docs implementation |
| “Backend của HTTPRoute là Deployment trực tiếp” | HTTPRoute backendRefs thường trỏ Service theo port |
| “Weighted routing chia đều Pod trong hai Services” | Service định tuyến endpoints riêng cho từng backend branch |
| “Mọi request có Host header đúng chắc chắn đến route này” | Listener, parentRefs và precedence của routes khác còn ảnh hưởng |
| “Gateway Programmed bảo đảm public Internet truy cập được” | Còn routing, LB, firewall, DNS và network policy |

## 22. Câu hỏi tự kiểm tra

1. Vì sao số **Deployment replicas** không đủ để quyết định tỷ lệ HTTP traffic?
2. Hãy mô tả vai trò **GatewayClass → Gateway → HTTPRoute → Service → Pod**.
3. Với backendRefs weights **9** và **1**, tỷ trọng canary mục tiêu là bao nhiêu?
4. Với weights **3** và **1**, tỷ lệ stable/canary là bao nhiêu?
5. Vì sao tổng weights không nhất thiết phải bằng 100?
6. Nếu không khai báo weight của hai backendRefs, cần lưu ý giá trị mặc định nào?
7. Weight 0 mang ý nghĩa gì? Vì sao không nên đặt cả hai weights bằng 0?
8. Tại sao không thể yêu cầu cứ 10 requests có đúng 1 canary?
9. 9 stable Pods và 1 canary Pod với route 50/50 có thể ảnh hưởng tải trên canary thế nào?
10. Vì sao weighted backend selection chỉ áp dụng cho requests **khớp rule**?
11. Hai HTTPRoutes cùng hostname/path có tự hình thành một tỷ lệ traffic split không?
12. Ingress API chuẩn và Gateway API HTTPRoute khác gì về trường weight?
13. Vì sao **nginx.ingress.kubernetes.io/canary-weight** không portable?
14. Những conditions nào trên Gateway/HTTPRoute giúp xác nhận route đã được attach và resolve?
15. **allowedRoutes** và **ReferenceGrant** kiểm soát hai ranh giới quyền khác nhau như thế nào?
16. Khi Service canary có backendRef hợp lệ nhưng **0 Ready endpoints**, nên điều tra gì?
17. Vì sao retry có thể làm tỷ lệ backend attempts khác 90/10 route selections?
18. Sticky cookie và HTTP/2 connection reuse ảnh hưởng phép đo tỷ lệ thế nào?
19. Muốn 10% **người dùng** thử version mới, tại sao weight=10 chưa chắc đủ?
20. TLS listener trên Gateway có tự mã hóa Gateway → backend không?
21. Khi canary tăng error rate, rollback weight cần xác minh những gì ngoài YAML?
22. Vì sao giảm canary weight không hoàn nguyên ConfigMap/DB migration?
23. Khi GitOps đang quản lý HTTPRoute, patch tay có rủi ro nào?
24. Trong lab, tại sao phải có hai Services chọn riêng **track: stable** và **track: canary**?
25. Vì sao phải gửi đúng **Host: weight.example.test** khi thử Gateway listener?
26. Nếu GatewayClass chưa tồn tại, phải làm gì trước khi apply Gateway?
27. HTTPRoute Accepted=True nhưng client không route tới Gateway, cần xem các tầng nào?
28. Vì sao 10% Gateway route selections có thể chỉ tạo 5% responses canary cuối cùng?
29. Khi tăng weight từ 10 lên 50 với một canary Pod, cần kiểm tra capacity metrics nào?
30. Vì sao traffic mirroring không đồng nghĩa canary phục vụ live responses?
31. Khi chuyển controller, những chính sách nào phải kiểm thử lại thay vì chỉ copy YAML?
32. Một hệ thống canary hoàn chỉnh nên lưu những phiên bản/config/metrics nào để có rollback đáng tin cậy?

**Ghi nhớ:** **Phân phối theo trọng số là quyết định định tuyến ở HTTP dataplane, không phải tỷ lệ Pod replicas.** Gateway API **HTTPRoute.backendRefs[].weight** mô tả trọng số tương đối của các Service backend trong **rule đã được chọn**. **Ingress chuẩn không có trường weighted multi-backend portable**; các tính năng canary và chính sách retry, timeout, affinity, rate limit, health, backend TLS phụ thuộc **controller/implementation và phiên bản**. Để phát hành an toàn, phải **xác minh Gateway/Route status, EndpointSlice readiness, định nghĩa đúng metric mẫu số, theo dõi SLO/capacity và có rollback cho route cùng image/config/data theo nguồn desired state**.
