# Giới hạn đặc tả Ingress cùng phần mở rộng riêng của controller

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Ingress và Gateway**, chúng ta tìm hiểu một giới hạn thiết kế quan trọng: **Ingress là đối tượng API chuẩn để mô tả một tập quy tắc định tuyến HTTP/HTTPS tương đối nhỏ, không phải một bản đặc tả đầy đủ cho mọi chức năng của reverse proxy hoặc API gateway**. Các khả năng như URL rewrite, regex, rate limiting, xác thực bên ngoài, canary theo trọng số, kiểm soát header, timeout hay TLS nâng cao thường được thêm bằng **annotation hoặc CRD/chính sách riêng của controller**.

Sau bài học, bạn có thể:

1. Phân biệt **Ingress resource**, **Ingress controller**, **IngressClass**, **Service**, **EndpointSlice** và hạ tầng load balancer.
2. Liệt kê những khả năng cơ bản của `networking.k8s.io/v1 Ingress`: host, path, `pathType`, Service backend, default backend và TLS secret.
3. Chỉ ra điều gì **không được bảo đảm** bởi đặc tả Ingress và khi nào cần extension riêng.
4. Hiểu trade-off giữa annotation, CRD/controller-specific policy và Gateway API, đặc biệt về **portability** và quyền bảo mật.
5. Viết manifest Ingress trung lập controller cho hai backend, kiểm tra `IngressClass`, DNS/Host header và luồng request tới Service.
6. Chẩn đoán những lỗi như Ingress không được reconcile, 404/503, sai đường dẫn, rewrite không hoạt động, TLS không khớp hostname và cấu hình annotation bị bỏ qua.
7. Đưa ra quy trình review/migration giữa controller hoặc sang Gateway API mà không vô tình làm mất chức năng production.

> **Phạm vi:** Ingress API cung cấp quy tắc HTTP/HTTPS. Một cluster chỉ có Kubernetes API server **chưa đủ** để Ingress tự nhận lưu lượng: cần **Ingress controller phù hợp đang chạy** và đường mạng cho client tới controller. Bài lab không tự cài một controller hoặc load balancer và không thử thay đổi controller trên production. Những annotation có prefix của nhà cung cấp chỉ là ví dụ về **API riêng**, phải xác minh phiên bản/khả năng hỗ trợ trước khi dùng.

## 1. Đặt Ingress đúng chỗ trong đường đi của request

Một client muốn truy cập ứng dụng qua HTTP/S từ ngoài cluster cần vượt qua nhiều bước. Ingress mô tả **ý định routing**; controller chuyển ý định ấy thành cấu hình cụ thể cho proxy, gateway hoặc dataplane mà nó quản lý.

```mermaid
flowchart LR
    C["Client\nHTTPS / HTTP"]
    DNS["DNS ngoài cluster\napp.example.test → địa chỉ truy cập"]
    LB["Load balancer / NodePort\nhoặc điểm vào khác"]
    IC["Ingress controller + proxy\ntriển khai rule thực tế"]
    S["Service\nClusterIP:port"]
    ES["EndpointSlice\nready endpoints"]
    P1["Pod backend A"]
    P2["Pod backend B"]
    I["Ingress object\nhost/path/backend/tls"]
    Cl["IngressClass\nchỉ định controller"]
    C --> DNS --> LB --> IC --> S --> ES
    ES --> P1
    ES --> P2
    I -. "được controller đọc" .-> IC
    Cl -. "liên kết lớp xử lý" .-> I
```

Trong một số nền tảng, controller kiêm luôn dataplane; trong nền tảng khác, controller cấu hình proxy hoặc load balancer riêng. Cụ thể có thể là NGINX, Envoy, HAProxy, Traefik, một cloud load balancer hoặc giải pháp riêng. **Không mặc định tất cả controller đều tạo đúng một Service type LoadBalancer.**

### 1.1. Các đối tượng có vai trò riêng

| Thành phần | Trách nhiệm | Không tự đảm bảo |
| --- | --- | --- |
| **Ingress** | Quy tắc host/path, backend Service, TLS và class | Không tự tạo listener/proxy khi thiếu controller |
| **IngressClass** | Thông tin chọn implementation controller qua `spec.controller` | Không tự cài phần mềm controller |
| **Ingress controller** | Watch resource và cấu hình proxy/dataplane | Không bảo đảm mọi annotation của controller khác có hiệu lực |
| **Load balancer/điểm vào** | Đưa lưu lượng đến controller | Không tự tạo DNS record public |
| **Service** | Định danh/port và chọn backend qua selector, EndpointSlice | Không kiểm tra logic HTTP của app |
| **EndpointSlice** | Công bố địa chỉ, cổng, readiness của backend | Không thay TLS, WAF hoặc routing chính sách |
| **External DNS** | Ánh xạ hostname đến địa chỉ ingress nếu đã cấu hình | Không mặc định được Kubernetes tạo từ Ingress |

Ví dụ một Ingress có `status.loadBalancer.ingress` trống: có thể controller chưa xử lý, controller không công bố status, hạ tầng chưa cấp IP/hostname hoặc quyền cấu hình chưa đủ. **Trạng thái trống chưa chỉ ra nguyên nhân duy nhất.**

### 1.2. API Ingress không tương đương sản phẩm Ingress controller

Khi người vận hành nói “Ingress có rate limiting” hoặc “Ingress rewrite được URL”, cần hỏi lại:

- Khả năng ấy nằm trong **`spec` chuẩn của `Ingress`** hay là annotation?
- Controller nào triển khai và phiên bản nào?
- Có CRD bổ sung hoặc global configuration không?
- Phạm vi chính sách là Ingress, host, path, Service, namespace hay toàn bộ proxy?
- Khi đổi controller, cấu hình đó có còn ý nghĩa không?

Sự phân biệt này quyết định tính di chuyển được, kiểm thử và ranh giới trách nhiệm giữa đội ứng dụng và đội nền tảng.

## 2. Những gì đặc tả Ingress `networking.k8s.io/v1` hỗ trợ

Ví dụ tối giản:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: web
spec:
  ingressClassName: example-controller
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /catalog
            pathType: Prefix
            backend:
              service:
                name: catalog-service
                port:
                  number: 8080
```

**Đây là manifest mẫu, không áp trực tiếp nếu cluster chưa có `IngressClass` tên `example-controller` và Service `catalog-service`.** `example.test` là domain dành cho minh họa, không có DNS public để client ngoài Internet tự truy cập.

Các trường chính:

- `apiVersion: networking.k8s.io/v1`: API Ingress ổn định trong những phiên bản Kubernetes hiện đại.
- `metadata.namespace`: namespace của Ingress, đồng thời là namespace của Service backend được tham chiếu trong mẫu `Ingress` chuẩn.
- `spec.ingressClassName`: tên IngressClass mà controller tương ứng xử lý.
- `spec.rules[].host`: hostname HTTP mà request phải khớp nếu khai báo.
- `http.paths[].path` và `pathType`: đường dẫn HTTP và cách so khớp.
- `backend.service.name` và `backend.service.port.number/name`: Service/cổng backend.

Không có field chuẩn ở `spec` để khai báo cụ thể mọi policy như timeout, rate limit, CORS, WAF, mTLS client, JWT auth, URL regex/rewrite hoặc route weighting.

### 2.1. Host rules

Ví dụ:

```yaml
rules:
  - host: api.example.test
    http:
      paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: api-service
              port:
                number: 8080
```

Controller dùng **Host header** ở HTTP (và thông tin TLS/SNI nếu phù hợp) trong quá trình quyết định rule. Một client gọi bằng địa chỉ IP nhưng không đặt Host đúng có thể thấy trang mặc định/404 của controller dù Ingress đã tồn tại.

Những giới hạn quan trọng:

- `host` là **DNS host**, không phải URL đầy đủ. Không đặt `https://`, cổng `:443` hoặc `/path` vào giá trị này.
- Wildcard hostname được hỗ trợ trong một phạm vi chuẩn như `*.example.test`, không phải biểu thức regex tùy ý.
- `*.example.test` khớp một cấp như `shop.example.test`; không khớp tên nhiều cấp như `a.shop.example.test` theo semantics wildcard chuẩn.
- Bỏ `host` tạo rule cho traffic phù hợp mà không ràng buộc tên host; việc nó có được truy cập public hay không còn phụ thuộc controller/điểm vào.
- Host trùng nhau và path chồng lấn giữa nhiều Ingress có thể gây kết quả phụ thuộc cách controller hợp nhất, thứ tự và chính sách conflict của implementation. Đừng coi thứ tự khai báo giữa các Ingress khác object là chuẩn routing thống nhất.

### 2.2. Path types

Ingress v1 yêu cầu khai báo `pathType` cho từng HTTP path:

| `pathType` | Ý nghĩa chuẩn | Trường hợp sử dụng |
| --- | --- | --- |
| `Exact` | Khớp chính xác đường dẫn, có phân biệt chữ hoa/thường | `/healthz`, `/login` cố định |
| `Prefix` | Khớp theo **phân đoạn** của đường dẫn, phân cách bằng `/` | `/api`, `/shop` và các đường dẫn con |
| `ImplementationSpecific` | Cách so khớp do **IngressClass/controller** quyết định | Chỉ dùng khi đã hiểu behavior của controller |

`Prefix` không phải phép “string startsWith” tùy ý. Ví dụ:

```text
Path: /api, pathType: Prefix

/api          → khớp
/api/         → khớp
/api/orders   → khớp
/apiv2        → không khớp
/apis         → không khớp
```

Với nhiều rule cùng khớp, tiêu chuẩn ưu tiên **đường dẫn khớp dài hơn**; nếu cùng độ dài và một bên `Exact`, một bên `Prefix` thì `Exact` được ưu tiên. Các extension riêng về regex/rewrite có thể thay đổi hành vi cụ thể của controller, vì vậy không suy ra toàn bộ định tuyến của một controller có extension chỉ từ quy tắc chuẩn.

### 2.3. `ImplementationSpecific` là điểm mở rộng, không phải regex portable

Ví dụ:

```yaml
http:
  paths:
    - path: /api/.*
      pathType: ImplementationSpecific
      backend:
        service:
          name: api-service
          port:
            number: 8080
```

Với một controller, `/api/.*` có thể được hiểu là regex khi một annotation/config riêng được bật. Với controller khác, nó có thể được hiểu như literal/prefix hoặc bị từ chối. **Đừng coi manifest này là regex chuẩn của Kubernetes.**

Nếu yêu cầu có thể diễn đạt bằng `Exact` hoặc `Prefix`, ưu tiên các kiểu chuẩn. Chỉ dùng implementation-specific khi cần và đã pin rõ controller/version/behavior cùng bài test.

### 2.4. Backend Service và namespace

Một rule chuẩn trỏ tới Service bằng:

```yaml
backend:
  service:
    name: api-service
    port:
      name: http
```

hoặc `port.number: 8080`. Đây là **Service port**, không nhất thiết là cổng mà container thực tế lắng nghe; Service còn ánh xạ `targetPort` tới backend.

**Ingress backend Service chuẩn được tham chiếu trong namespace của chính Ingress.** Trong Ingress API không có `backend.service.namespace` để trỏ tùy ý tới Service namespace khác.

Nếu Ingress `web/front-door` cần backend `payments/pay-service`, những lựa chọn phải được thiết kế cẩn trọng:

- Đặt Ingress phù hợp tại namespace chứa Service, theo thiết kế quyền và routing của tổ chức.
- Dùng Gateway API với quyền tham chiếu chéo namespace có kiểm soát (`ReferenceGrant` cho một số loại cross-namespace backend references, cùng chính sách attach của Gateway).
- Dùng một giải pháp proxy/integration được phê duyệt khác.

**Không chế thêm field `namespace` dưới `backend.service`** rồi kỳ vọng mọi controller hiểu; schema Ingress chuẩn không cung cấp cách đó.

### 2.5. Default backend

Ingress có thể khai báo `spec.defaultBackend`; ngoài ra một rule HTTP có thể thiếu host để làm trường hợp catch-all theo semantics chuẩn.

Ví dụ:

```yaml
spec:
  defaultBackend:
    service:
      name: default-site
      port:
        number: 8080
```

Đây là backend cho những yêu cầu không khớp quy tắc khác theo ngữ nghĩa Ingress. Nhưng controller vẫn có thể cấu hình **global default backend**/trang lỗi riêng. Nếu Ingress không khai báo default backend và request không khớp host/path, mã phản hồi/trang mặc định **phụ thuộc controller** (thường là 404), không phải một phản hồi HTTP được toàn bộ controller cam kết giống nhau.

## 3. TLS trong Ingress: điều chuẩn hóa và điều không chuẩn hóa

Ingress API có `spec.tls` để tham chiếu Secret chứng chỉ:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: secure-shop
  namespace: web
spec:
  ingressClassName: example-controller
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop
                port:
                  number: 8080
```

Điểm cốt lõi:

1. Secret `shop-tls` phải được tạo/quản lý phù hợp trong **cùng namespace của Ingress** theo cách tham chiếu Ingress chuẩn.
2. Secret loại `kubernetes.io/tls` thường chứa `tls.crt` và `tls.key`.
3. Certificate phải hợp lệ cho hostname mà client truy cập, và vòng đời cấp/rotate phải được quản lý.
4. Controller phải được cấu hình đọc TLS secret, mở listener và xử lý SNI/route tương ứng.
5. DNS/public load balancer không tự xuất hiện chỉ vì có `spec.tls`.

### 3.1. TLS termination không đồng nghĩa mã hóa end-to-end

Trong mô hình phổ biến:

```text
Client -- HTTPS/TLS --> Ingress proxy -- HTTP --> Service/Pod
```

TLS có thể **kết thúc tại controller/proxy**, rồi upstream dùng HTTP. Nếu yêu cầu mã hóa đến backend, có thể cần **HTTPS upstream**, mTLS service mesh hoặc một policy/controller-specific config phù hợp. Ingress spec chuẩn không mô tả đầy đủ toàn bộ lựa chọn cipher suite, TLS version, client authentication, upstream certificate verification và TLS passthrough.

Không nói “Ingress có TLS thì lưu lượng bên trong cluster chắc chắn đã mã hóa”. Kiểm tra cấu hình dataplane thực, Pod/backend protocol và trust boundary.

### 3.2. HTTPS redirect có phải behavior chuẩn?

Một số controller tự redirect HTTP → HTTPS khi Ingress có `tls`; controller khác đòi annotation, config hoặc policy rõ ràng. **Ingress `spec.tls` không phải một field chuẩn `redirectToHTTPS=true`**.

Tương tự, HSTS, chính sách ciphers, OCSP, client certificate authentication và edge certificate management là các khả năng triển khai hoặc chính sách riêng. Chỉ có Secret/TLS host trong `spec` không đủ để xác nhận mọi hardening yêu cầu đã được bật.

### 3.3. Không lưu khóa TLS như văn bản bình thường

Private key TLS thuộc Secret vẫn cần bảo vệ:

- Base64 của `Secret.data` **không phải encryption**.
- RBAC với `get/list/watch secrets` có thể cho phép đọc vật liệu khóa.
- Tài liệu, chat và CI log không được chứa private key thật.
- Cần encryption at rest, kiểm soát khóa, backup và rotation phù hợp.
- Không tạo chứng chỉ giả cho hostname công khai rồi mặc định client sẽ tin cậy.

## 4. IngressClass: lựa chọn controller, không phải cài controller

IngressClass là tài nguyên cluster-scoped; ví dụ **chỉ đọc ý nghĩa**:

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: platform-public
spec:
  controller: ingress.example.com/public-controller
```

`spec.controller` là định danh do implementation sử dụng, **không phải địa chỉ HTTP** và không có một chuỗi giá trị duy nhất hợp lệ cho mọi vendor. `spec.parameters` (nếu dùng) có semantics do controller và API liên quan quyết định.

Trong Ingress:

```yaml
spec:
  ingressClassName: platform-public
```

Ingress controller phù hợp thường chỉ reconcile Ingress được gán class mà nó quản lý. Nếu sai class hoặc controller chưa chạy, object Ingress có thể tồn tại mà **không nhận cấu hình route thực tế**.

### 4.1. Không nên giả định class mặc định

Trên một số cluster, một IngressClass được đánh dấu mặc định bằng annotation của Kubernetes. Trên các cụm khác, **không có class mặc định**, hoặc chính sách bắt buộc khai báo `ingressClassName` tường minh.

Kiểm tra:

```bash
kubectl get ingressclasses
kubectl describe ingressclass CLASS_NAME
kubectl get ingressclasses -o yaml
```

Tránh đoán tên `nginx`, `traefik` hoặc `alb` nếu chưa thấy object thực tế. **Một tên class có vẻ đúng không chứng minh controller đã sẵn sàng**; còn phải kiểm tra controller pods, service/listener và các điều kiện triển khai.

### 4.2. Annotation class lịch sử

Một số manifest cũ dùng:

```yaml
metadata:
  annotations:
    kubernetes.io/ingress.class: example-controller
```

Đây là cách chọn class **lịch sử**; đối với Ingress `networking.k8s.io/v1`, nên dùng `spec.ingressClassName` khi controller hỗ trợ. Không nên đồng thời đặt annotation cũ và field mới với **hai giá trị khác nhau** rồi mong Kubernetes tự giải quyết nhất quán.

Controller cũ/phiên bản đặc thù có thể duy trì cơ chế annotation riêng; cần đọc contract của đúng controller trước migration.

### 4.3. Nhiều controller trong cùng cluster

Một cluster có thể chạy controller public và private:

```text
IngressClass public-web  -> controller đường Internet
IngressClass private-web -> controller mạng nội bộ
```

Nếu triển khai Ingress private nhưng chọn class public, hậu quả không chỉ là lỗi 404: **có thể mở nhầm đường vào ứng dụng nhạy cảm**. Class là một phần của ranh giới exposure; cần RBAC/admission và kiểm tra external address, không chỉ dựa vào tên.

## 5. Giới hạn đặc tả Ingress theo nhóm chức năng

Ingress API được thiết kế cho những trường hợp dùng phổ biến của HTTP routing, không mô tả đầy đủ mọi chính sách ở layer 7.

| Nhóm chức năng | Điều Ingress chuẩn diễn đạt | Điều thường cần extension/chức năng khác |
| --- | --- | --- |
| Chọn host | Host cụ thể/wildcard theo quy tắc | Regex hostname, routing điều kiện nhiều trường |
| Chọn path | `Exact`, `Prefix`, `ImplementationSpecific` | Regex portable, URL rewrite, strip path |
| Backend | Service và cổng cùng namespace; một backend cho một path | Weighted backend, fallback, cross-namespace backends |
| HTTP headers | Match chủ yếu bằng host/path | Match header/query/method, sửa response/request headers |
| TLS | TLS host và Secret | TLS policy sâu, cipher, client mTLS, upstream TLS, passthrough |
| Authentication | Không có policy xác thực ứng dụng chuẩn đầy đủ | OIDC, JWT, external auth, basic auth |
| Rate limiting | Không có field chuẩn | Per-IP/user/token, burst/quota, distributed counters |
| Resilience | Không có field timeout/retry/circuit breaker chung | Backend timeout, retry policy, health checks nâng cao |
| Traffic management | Route tới Service backend | Canary, weight, traffic mirroring, A/B testing |
| Security edge | Không có WAF policy chung | WAF, bot control, request body limit, CORS policy |
| L4 protocols | Tập trung HTTP/HTTPS | TCP/UDP generic routing, gRPC policy phong phú |
| Multi-tenancy | Object namespace + IngressClass | Delegation, attachment policy, isolation ở controller |

**Sự vắng mặt trong `Ingress.spec` không có nghĩa nền tảng không thực hiện được tính năng.** Nó có nghĩa muốn làm được thường cần **API khác, annotation, CRD, controller configuration hoặc sản phẩm chuyên biệt**.

### 5.1. Ingress không phải cơ chế mặc định cho TCP/UDP bất kỳ

Ingress mô tả quy tắc HTTP/HTTPS. Nếu cần xuất bản TCP database hoặc UDP protocol, đừng cố tạo một path HTTP và kỳ vọng nó “tunnel” mọi giao thức.

Tùy yêu cầu, cân nhắc `Service.type=LoadBalancer`, cơ chế TCP/UDP riêng của controller, Gateway API với loại Route có hỗ trợ tương ứng hoặc giải pháp L4 hạ tầng. **Gateway API có nhiều loại route nhưng mức hỗ trợ và trạng thái API của từng loại phải kiểm chứng theo phiên bản/controller**.

### 5.2. Ingress không chuẩn hóa weighted canary

Trong `Ingress` chuẩn:

```yaml
http:
  paths:
    - path: /
      pathType: Prefix
      backend:
        service:
          name: app-v1
          port:
            number: 8080
```

Một `path` có **một backend**. Không có field chuẩn kiểu:

```yaml
# KHÔNG PHẢI cú pháp networking.k8s.io/v1 Ingress.
backendRefs:
  - name: app-v1
    weight: 90
  - name: app-v2
    weight: 10
```

Ví dụ `backendRefs` mang tính gợi ý cho mô hình Route khác như Gateway API, **không được đặt nguyên dạng bên trong Ingress**. Những controller hỗ trợ canary cho Ingress thường dùng annotation hoặc CRD riêng, cần kiểm thử cách tính weight, session affinity, cookie và fallback.

### 5.3. Không có match theo method/header/query như một contract Ingress chung

Bạn muốn:

```text
Nếu header X-Experiment: true -> app-canary
Nếu query ?region=us       -> app-us
Nếu method POST            -> app-writer
```

Ingress host/path API không chuẩn hóa các biểu thức này. Một controller có thể hỗ trợ qua annotation hoặc plugin; controller khác có cách cấu hình hoàn toàn khác. Gateway API HTTPRoute hỗ trợ một số loại match/filter phong phú hơn, nhưng **phải kiểm tra hỗ trợ cụ thể**.

### 5.4. Không có một timeout, retry hoặc max-body-size chung

Yêu cầu như “proxy read timeout 120 giây” hoặc “request body tối đa 10 MiB” có vẻ đơn giản nhưng thuộc proxy policy/runtime behavior:

- Timeout nào: connect, read, send, idle, upstream, downstream?
- Scope: host/path/Service/controller global?
- Khi backend đã gửi một phần response có retry được không?
- Retry có an toàn với POST không idempotent không?
- Streaming, WebSocket, gRPC có semantics khác HTTP request ngắn?

Nếu chỉ viết “Ingress timeout = 120s” trong tài liệu mà không nêu controller và loại timeout, người vận hành khó tái tạo đúng hành vi.

## 6. Annotation là phần mở rộng, không phải API portable

Kubernetes cho phép gắn annotation bất kỳ hợp lệ vào `metadata.annotations`. Ingress controller có thể đọc những key nó nhận biết và chuyển thành cấu hình proxy. Nhưng **API server không tự hiểu ý nghĩa nghiệp vụ của mọi annotation**.

Ví dụ minh họa cấu trúc annotation theo một controller cụ thể:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: sample-with-controller-options
  namespace: web
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    nginx.ingress.kubernetes.io/proxy-read-timeout: "60"
spec:
  ingressClassName: YOUR_VERIFIED_CLASS
  rules:
    - host: sample.example.test
      http:
        paths:
          - path: /app
            pathType: Prefix
            backend:
              service:
                name: app
                port:
                  number: 8080
```

**Không áp manifest này trong lab trừ khi nền tảng dùng đúng controller hỗ trợ chính xác các annotation trên.** Prefix `nginx.ingress.kubernetes.io/*` thường gắn với hệ Ingress-NGINX nhất định, **không** đại diện cho mọi controller dựa trên NGINX, và tên/giá trị/semantics cần đối chiếu tài liệu **đúng sản phẩm và phiên bản**. Đặc biệt, một annotation rewrite có thể thay đổi đường dẫn ứng dụng nhận được; ví dụ trên **không** phải cấu hình minh họa đảm bảo rewrite đúng mọi path con.

### 6.1. Điều xảy ra khi chuyển controller

Giả sử file chứa:

```yaml
metadata:
  annotations:
    controller-a.example.org/timeout: "30s"
```

Key trên là **ví dụ hư cấu**, không phải annotation thật để áp. Khi chuyển sang Controller B:

1. API server có thể vẫn lưu annotation trong metadata mà **không báo lỗi**.
2. Controller B có thể **bỏ qua** annotation vì không nhận ra.
3. Controller B có thể dùng field/config khác với giá trị hợp lệ khác.
4. Route host/path chuẩn vẫn có thể hoạt động, tạo cảm giác migration thành công.
5. Chính sách timeout/auth/rate limit cũ **không còn được thực thi** mà người dùng không nhận ra.

Đây là loại **silent semantic regression** nguy hiểm: manifest “apply thành công” nhưng hành vi runtime thay đổi.

### 6.2. Không nên copy annotation giữa sản phẩm chỉ vì tên giống

Ví dụ cùng nói “NGINX Ingress” có thể đề cập các dự án/nhà cung cấp khác nhau, với prefix, CRD, semantics và lifecycle bảo trì khác nhau. Những controller khác như Traefik, HAProxy, Kong, cloud load balancer cũng có extension riêng.

Để review một annotation:

- Xác định **tên controller, vendor/distribution, image version và IngressClass**.
- Tìm **schema/hướng dẫn chính thức** của đúng phiên bản đang chạy.
- Kiểm tra extension được bật trong admission/controller config không.
- Xác định annotation ảnh hưởng resource nào: Ingress, backend Service, mọi rule trên host hay toàn proxy.
- Kiểm thử kết quả HTTP/TLS, không dừng ở `kubectl apply`.
- Ghi lại mặc định nếu annotation **không có** hoặc bị bỏ qua.

### 6.3. Annotation không phải nơi đặt secret

Metadata annotation có thể được người dùng/monitoring/controller quan sát với quyền metadata thích hợp. **Không đưa password, API token, private key hoặc authorization header giá trị thật vào annotation** để “đơn giản hóa cấu hình”. Nếu controller cần credential, dùng tích hợp Secret/RBAC/secret manager đã được phê duyệt theo tài liệu sản phẩm.

### 6.4. Snippet và cấu hình proxy tùy ý là rủi ro đặc biệt

Một số controller hỗ trợ chèn snippet/raw proxy configuration qua annotation hoặc CRD. Khả năng này có thể cho phép tác giả Ingress thay đổi routing, security headers, đọc biến/config, mở hành vi nhạy cảm hoặc làm proxy từ chối tải cấu hình.

Vì vậy:

- Tránh bật snippet tùy ý cho namespace/team không tin cậy.
- Tách vai trò **người quản lý nền tảng proxy** và **người quản lý rule ứng dụng**.
- Dùng admission policy, allowlist annotation, RBAC/namespace isolation, kiểm tra cấu hình trước rollout.
- Không dùng raw snippet làm “giải pháp chung” khi một tính năng thiếu schema chuẩn.
- Nếu sản phẩm vô hiệu hóa snippet vì bảo mật, **không tự bật lại** chỉ để làm một ví dụ trên Internet chạy được.

Khả năng `kubectl get ingress` hiển thị đúng annotation **không chứng minh proxy đang thực thi an toàn annotation đó**.

## 7. Extension qua CRD khác annotation ở đâu?

Một số nền tảng không nhồi mọi chính sách vào annotation mà cung cấp **CustomResourceDefinition (CRD)** riêng: route, middleware, policy, plugin, backend configuration hoặc certificate policy.

| Tiêu chí | Annotation trên Ingress | CRD/policy riêng của controller |
| --- | --- | --- |
| Hình thức | Key/value string ở metadata | Đối tượng API có schema/fields riêng |
| API validation | Nhiều key chỉ được kiểm tra bởi controller/admission riêng | Có thể có validation schema và trạng thái tốt hơn |
| Khả năng thể hiện cấu trúc phức tạp | Dễ dài, khó đọc, giá trị string | Thường rõ ràng hơn cho nhiều trường/điều kiện |
| Scope | Gắn với Ingress; ảnh hưởng tùy implementation | Có thể tách route, policy, middleware với scope rõ |
| Portability | Thấp nếu key vendor-specific | Cũng có thể thấp nếu CRD vendor-specific |
| RBAC | Quyền sửa Ingress thường sửa được annotations trên đó | Có thể phân quyền policy resource riêng, nếu thiết kế tốt |
| Migration | Phải map annotation sang implementation mới | Phải map CRD/policy và semantics sang controller mới |

CRD có schema không tự biến nó thành **chuẩn Kubernetes dùng chung**. Một CRD như `VendorRoute`, `Middleware` hoặc `IngressPolicy` có thể rất hữu ích trên platform hiện tại nhưng **không chạy ở cluster không cài CRD/controller tương ứng**.

### 7.1. Tổ hợp Ingress + CRD: rõ hơn nhưng vẫn có coupling

Mô hình có thể là:

```text
Ingress chuẩn: host/path -> Service
        |
        +-- annotation tham chiếu một policy/CRD
                                  |
                                  +-- timeout, auth, rate limit, headers
```

Nó giúp tách cấu hình, có thể tái sử dụng và phân quyền policy. Nhưng khi nâng cấp controller, vẫn phải kiểm tra **CRD version, compatibility, webhook/admission, upgrade order, rollback path và behavior**.

### 7.2. Không đưa CRD vendor-specific vào pipeline không kiểm tra

Trước khi áp:

```bash
kubectl api-resources
kubectl get ingressclasses
```

Nếu cần xem một CRD cụ thể, hãy xác nhận nó thuộc nền tảng đang vận hành và có quyền tương ứng. Không tự cài CRD chỉ vì thấy một ví dụ sử dụng “middleware” hoặc “plugin” trên mạng: một CRD mới có thể mang controller, webhook, RBAC và security impact.

## 8. Gateway API giải quyết những khoảng trống nào?

Kubernetes **Ingress API đã ở trạng thái feature-frozen**: các khả năng mới chủ yếu được phát triển qua **Gateway API**, thay vì mở rộng mãi `Ingress.spec`. Điều này **không có nghĩa Ingress hiện tại lập tức ngừng hoạt động** hoặc mọi tổ chức phải chuyển đổi ngay.

Gateway API phân tách **điểm vào hạ tầng**, **khai báo route** và **chính sách attach/cấp quyền** bằng những đối tượng có vai trò rõ hơn. Các đối tượng thường gặp:

- **GatewayClass:** lớp implementation gateway, tương tự ý tưởng chọn controller nhưng dành cho Gateway API.
- **Gateway:** listeners/địa chỉ/giao thức và điểm vào do platform quản lý.
- **HTTPRoute:** route HTTP với hostnames, matches, backendRefs, filters theo khả năng hỗ trợ.
- **ReferenceGrant:** kiểm soát một số tham chiếu **chéo namespace**, đặc biệt với backendRef khác namespace.
- **Các policy/extensions:** phụ thuộc chuẩn, conformance profile và controller.

```mermaid
flowchart TB
    GC["GatewayClass\nimplementation"]
    GW["Gateway\nlisteners, hostnames,\nallowedRoutes"]
    R1["HTTPRoute team-a\nmatches, filters, backendRefs"]
    R2["HTTPRoute team-b\nmatches, filters, backendRefs"]
    B1["Service backend A"]
    B2["Service backend B"]
    GR["ReferenceGrant\nkhi cần backend cross-namespace"]
    GC --> GW
    GW --> R1
    GW --> R2
    R1 --> B1
    R2 --> GR --> B2
```

Sơ đồ chỉ diễn giải nguyên lý; Gateway API có quy tắc `parentRefs`, `allowedRoutes`, listener hostname/namespace và reference permissions cụ thể. **Không phải cứ tạo HTTPRoute khác namespace là tự được attach hoặc gọi backend khác namespace.**

### 8.1. Một số khả năng được mô tả rõ hơn

So với một Ingress host/path đơn giản, Gateway API HTTPRoute có cách biểu đạt cấu trúc hơn cho các loại match/filter và có thể hỗ trợ **weighted backendRefs**. Ví dụ khái niệm:

```yaml
# MINH HỌA: phần spec HTTPRoute, chưa đủ manifest chạy độc lập.
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: api-stable
          port: 8080
          weight: 90
        - name: api-canary
          port: 8080
          weight: 10
```

Khác Ingress, `HTTPRoute` có chỗ khai báo **nhiều backend với weight** theo API hỗ trợ. Nhưng điều đó **không** đồng nghĩa mọi gateway controller đều hỗ trợ mọi filter, route type và policy ở mọi phiên bản.

### 8.2. Gateway API cũng cần controller/CRD

Không mặc định cụm có GatewayClass, Gateway hoặc HTTPRoute chỉ vì có Ingress. Trước khi thiết kế:

```bash
kubectl api-resources
kubectl get gatewayclasses
```

Các lệnh có thể báo loại tài nguyên không tồn tại nếu cluster chưa cài Gateway API CRDs. Đây **không phải lỗi Ingress hiện tại**, mà là thông tin môi trường cần giải quyết với team platform.

### 8.3. Conformance và policies

Gateway API phân biệt những khả năng thuộc profile hỗ trợ phổ biến với những khả năng mở rộng hoặc tùy chọn. Do đó, ngay cả khi hai vendor cùng triển khai HTTPRoute:

- Hãy xác minh **Gateway API version và conformance/supported features**.
- Test regex, rewrite, header filters, timeouts, retries hoặc route kinds khi yêu cầu thực tế cần.
- Kiểm tra cấu hình TLS listener, allowedRoutes, reference permissions và cross-namespace policy.
- Đừng suy ra “Gateway API = hoàn toàn portable” cho mọi chức năng nâng cao.

### 8.4. Khi nào nên giữ Ingress, khi nào cân nhắc Gateway API?

| Trường hợp | Định hướng |
| --- | --- |
| HTTP/HTTPS đơn giản, host/path/TLS, controller ổn định | **Ingress chuẩn** vẫn phù hợp nếu nền tảng hỗ trợ |
| Nhiều annotations nhưng ít thay đổi, đã test tốt | Có thể giữ, song ghi rõ coupling và kế hoạch nâng cấp |
| Nhiều team dùng chung entrypoint, cần phân quyền route/listener | Cân nhắc **Gateway API** nếu controller hỗ trợ |
| Cần weighted backends/match nâng cao/cross-namespace có kiểm soát | Gateway API thường đáng xem xét trước khi mở rộng annotation |
| Cần L4 protocol hoặc policy chuyên biệt | Xem Route kind và conformance cụ thể, hoặc giải pháp L4 khác |
| Cluster chưa có Gateway API controller/CRD | **Không tự di chuyển**; cần kế hoạch nền tảng, migration và rollback |

Thực tế có thể **chạy song song Ingress và Gateway API** theo giai đoạn. Quyết định phụ thuộc tuổi đời ứng dụng, controller support, security, ownership và chi phí di chuyển.

## 9. Lab: một Ingress chuẩn định tuyến hai backend theo Prefix

Mục tiêu là tạo **hai backend HTTP độc lập** và một Ingress có hai `pathType: Prefix`, sau đó test bằng Host header mà **không phụ thuộc bất kỳ annotation vendor-specific nào**.

### 9.1. Điều kiện trước khi thực hành

Lab giả định:

- Có cluster Kubernetes lab và quyền tạo namespace, Deployment, Service, Ingress.
- **Ingress controller đang chạy**, có IngressClass mà team lab được phép sử dụng.
- Controller có một **đường truy cập được phép**: địa chỉ LB, endpoint private được công bố hoặc một controller Service có thể port-forward theo quy trình.
- Có ít nhất một node Linux và đủ capacity chạy hai Pod BusyBox; có thể pull image được tổ chức cho phép.
- Không cần DNS public, certificate thật, privileged Pod, hostPath hoặc cluster-admin cho ứng dụng.

Preflight:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get ingressclasses -o wide
kubectl auth can-i create ingress.networking.k8s.io -n default
```

Nếu `kubectl get ingressclasses` không liệt kê class phù hợp hoặc controller chưa sẵn sàng, **không cố áp manifest rồi kết luận Ingress không hoạt động**. Có thể đọc và hiểu YAML, nhưng phần kiểm thử HTTP cần môi trường đáp ứng điều kiện.

**Không tự cài controller trên production.** Cài controller có thể tạo LoadBalancer, mở cổng public, cài cluster-wide RBAC, webhook và tài nguyên với quyền đặc biệt.

### 9.2. Chuẩn bị namespace

Kiểm tra tránh tên đã thuộc nhóm khác:

```bash
kubectl get namespace ingress-lab
```

Chỉ khi tên này chưa có và được phép:

```bash
kubectl create namespace ingress-lab
```

Nếu namespace đã tồn tại trong cluster dùng chung, chọn một tên lab riêng khác và **thay nhất quán** trong mọi manifest/lệnh. Không dùng namespace production hoặc xóa namespace của người khác.

### 9.3. Deployment và Service backend A

Tạo file `ingress-backends.yaml` gồm bốn object:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-a
  namespace: ingress-lab
  labels:
    app: backend-a
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend-a
  template:
    metadata:
      labels:
        app: backend-a
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www/team-a
              printf 'response=backend-a\n' > /www/team-a/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /team-a/index.html
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: backend-a
  namespace: ingress-lab
spec:
  selector:
    app: backend-a
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
  type: ClusterIP
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-b
  namespace: ingress-lab
  labels:
    app: backend-b
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend-b
  template:
    metadata:
      labels:
        app: backend-b
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www/team-b
              printf 'response=backend-b\n' > /www/team-b/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /team-b/index.html
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: backend-b
  namespace: ingress-lab
spec:
  selector:
    app: backend-b
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
  type: ClusterIP
```

Hai backend BusyBox dựng thư mục `/team-a/index.html` và `/team-b/index.html` tương ứng. Chúng trả response khác nhau nhưng không cần rewrite: đường dẫn mà client yêu cầu đã tồn tại **đúng như được gửi tới backend**.

Việc chọn image/version chỉ để minh họa; khi lab thật cần dùng image đã được cấp phép, phù hợp kiến trúc node và có thể tải từ registry. Không giả định tag trong tài liệu là khuyến nghị bảo mật cho production.

### 9.4. Tạo Ingress thuần chuẩn

Tạo file `ingress-routes.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: lab-routes
  namespace: ingress-lab
  labels:
    lesson: ingress-portability
spec:
  ingressClassName: YOUR_VERIFIED_INGRESS_CLASS
  rules:
    - host: ingress-demo.example.test
      http:
        paths:
          - path: /team-a
            pathType: Prefix
            backend:
              service:
                name: backend-a
                port:
                  number: 8080
          - path: /team-b
            pathType: Prefix
            backend:
              service:
                name: backend-b
                port:
                  number: 8080
```

**Bắt buộc thay `YOUR_VERIFIED_INGRESS_CLASS`** bằng tên class mà `kubectl get ingressclasses` xác nhận là đúng và bạn được phép dùng. Không tự tạo IngressClass mới trong bài lab. Nếu tên class không tồn tại, một Ingress có thể được lưu trong API nhưng không được controller nào reconcile.

Host `ingress-demo.example.test` dùng cho học thuật. Nó không cần được DNS public phân giải nếu bạn test bằng `Host` header qua endpoint của controller.

### 9.5. Áp manifest và xem điều kiện backend

```bash
kubectl apply --dry-run=server -f ingress-backends.yaml
kubectl apply --dry-run=server -f ingress-routes.yaml

kubectl apply -f ingress-backends.yaml
kubectl rollout status deployment/backend-a \
  -n ingress-lab --timeout=180s
kubectl rollout status deployment/backend-b \
  -n ingress-lab --timeout=180s

kubectl apply -f ingress-routes.yaml
kubectl get deployments,pods,services,ingresses \
  -n ingress-lab -o wide
```

Nếu một Deployment không Ready, **dừng kiểm thử Ingress** và kiểm tra scheduler/image/CNI/resources/readiness trước. Ingress không tự sửa lỗi Pod.

Kiểm tra EndpointSlice:

```bash
kubectl get endpointslices -n ingress-lab \
  -l kubernetes.io/service-name=backend-a -o yaml
kubectl get endpointslices -n ingress-lab \
  -l kubernetes.io/service-name=backend-b -o yaml
```

Mỗi Service dự kiến có một backend usable khi Pod tương ứng Ready. Nếu endpoint rỗng, đọc selector Pod trước khi điều tra controller.

### 9.6. Kiểm tra Ingress được controller nhận

```bash
kubectl describe ingress lab-routes -n ingress-lab
kubectl get ingress lab-routes -n ingress-lab -o yaml
kubectl get ingressclasses
```

Quan sát:

- `spec.ingressClassName` có đúng class thực?
- Rules host/path/backend Service/port có đúng?
- Controller có Events cảnh báo như backend không tồn tại hoặc cấu hình không được chấp nhận không?
- Có `status.loadBalancer.ingress` được điền địa chỉ IP/hostname không? Nếu không, xem đặc tính controller và đường vào được platform cấp.

**Ingress resource tồn tại không chứng minh đã có network route.** Không có address trong status cũng không nhất thiết controller hoàn toàn không chạy; một số môi trường private/NodePort/port-forward không điền status như LoadBalancer.

### 9.7. Test Host header bằng điểm vào đã được cấp

Khi platform cung cấp endpoint Ingress HTTP có thể truy cập:

```bash
# Thay INGRESS_ADDRESS bằng IP hoặc hostname điểm vào thật của lab.
curl -i -H 'Host: ingress-demo.example.test' \
  http://INGRESS_ADDRESS/team-a/index.html

curl -i -H 'Host: ingress-demo.example.test' \
  http://INGRESS_ADDRESS/team-b/index.html
```

Kỳ vọng (khi controller xử lý Ingress đúng, không có policy bổ sung can thiệp):

```text
/team-a/index.html  -> response=backend-a
/team-b/index.html  -> response=backend-b
```

`INGRESS_ADDRESS` ở đây là **placeholder**, không phải DNS tự được tạo bằng Ingress. Nếu LB chỉ public HTTPS hoặc chạy trên cổng khác, cần dùng địa chỉ/protocol được platform công bố; không suy ra port 80 luôn được mở.

### 9.8. Test qua port-forward nếu platform cho phép

Trên cluster lab, nếu ingress controller có Service cho phép port-forward và bạn có quyền, có thể chuyển tiếp **HTTP listener của controller**:

```bash
# Chỉ làm khi đã xác định đúng controller namespace/service và được phép.
# Thay CONTROLLER_NAMESPACE và CONTROLLER_SERVICE bằng giá trị thật.
kubectl -n CONTROLLER_NAMESPACE port-forward \
  service/CONTROLLER_SERVICE 18080:80
```

Giữ terminal này mở, trong terminal khác:

```bash
curl -i -H 'Host: ingress-demo.example.test' \
  http://127.0.0.1:18080/team-a/index.html

curl -i -H 'Host: ingress-demo.example.test' \
  http://127.0.0.1:18080/team-b/index.html
```

Cách test này **không xác minh DNS/LB public hoặc đường network thực từ Internet**. Nó chỉ kiểm chứng routing qua controller Service được port-forward; nếu controller không có Service/cổng 80 như ví dụ, đừng đoán bừa.

### 9.9. Thử path và host không khớp

```bash
# Có thể trả 404/default backend nếu không có rule cho đường này.
curl -i -H 'Host: ingress-demo.example.test' \
  http://INGRESS_ADDRESS/unknown/path

# Có thể trả 404/default backend khi host không khớp.
curl -i -H 'Host: another.example.test' \
  http://INGRESS_ADDRESS/team-a/index.html
```

Mã phản hồi và nội dung thực tế phụ thuộc controller/default backend. Không giả định mọi controller luôn trả **chính xác cùng một 404 body**.

Thử thêm:

```text
/team-a/index.html   → phải khớp Prefix /team-a
/team-a/extra        → route tới backend-a, ứng dụng có thể trả 404 vì file không có
/team-abc            → KHÔNG khớp Prefix /team-a theo phân đoạn
```

Phân biệt **Ingress route khớp** với **backend trả 200**. Khi `/team-a/extra` đã tới backend-a nhưng BusyBox không có file, 404 từ backend vẫn là kết quả hợp lý, không phải chứng minh Prefix routing sai.

### 9.10. Không bật rewrite để “chữa” đường dẫn thiếu file

Đặc tả lab cố ý cho ứng dụng xử lý `/team-a/index.html` và `/team-b/index.html` trực tiếp, nên không cần rewrite. Nếu ứng dụng thực chỉ phục vụ `/index.html`, bạn có hai hướng:

1. Thiết kế ứng dụng/reverse proxy backend biết prefix (base path) và trả nội dung đúng.
2. Sử dụng rewrite feature **của controller đã xác minh**, với test regex/path capture/redirect cụ thể.

**Không giả định `Ingress.path=/team-a` tự động xóa `/team-a` khỏi URI trước khi gửi backend.** Routing theo Prefix và URL rewrite là hai việc khác nhau.

### 9.11. Dọn lab an toàn

```bash
kubectl delete -f ingress-routes.yaml
kubectl delete -f ingress-backends.yaml

# Chỉ xóa namespace khi chính bạn tạo riêng và không chứa dữ liệu khác.
kubectl delete namespace ingress-lab
```

Lệnh này **không** xóa Ingress controller/IngressClass toàn cluster. Không xóa namespace dùng chung. Nếu platform cấp external LB có chi phí, xác nhận tài nguyên riêng của lab đã được dọn theo chính sách hạ tầng; không xóa LB của những ứng dụng khác.

## 10. Lab suy luận: chuyện gì xảy ra với annotation riêng khi chuyển controller?

Đây là bài tập **phân tích manifest**, không tạo/cài thêm controller.

### 10.1. Hai bản cấu hình có cùng rule chuẩn

Bản A:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-entry
  namespace: web
  annotations:
    controller-a.example.org/read-timeout: "120"
    controller-a.example.org/rewrite-path: "/"
spec:
  ingressClassName: controller-a
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: api
                port:
                  number: 8080
```

Các key `controller-a.example.org/*` là **hư cấu** để minh họa coupling, không phải cấu hình thật. Giả sử Controller A hiểu chúng, còn Controller B không hiểu.

Nếu chỉ thay:

```yaml
spec:
  ingressClassName: controller-b
```

thì các tình huống có thể là:

- Rule host `api.example.test` và path `/v1` vẫn được Controller B reconcile theo Ingress spec.
- `read-timeout` của A không còn được thực thi, timeout trở về mặc định của B.
- `rewrite-path` của A bị bỏ qua, ứng dụng nhận path gốc `/v1/...` thay vì path đã được rewrite.
- Health checks đơn giản `GET /health` vẫn thành công nhưng `POST /v1/jobs` lâu hơn timeout thực tế.
- Mã lỗi/redirect/response headers thay đổi, gây lỗi gián đoạn không xuất hiện ngay trong `kubectl apply`.

### 10.2. Thiết kế test để phát hiện regressions

| Hành vi | Kiểm thử cần có |
| --- | --- |
| Host/path chuẩn | Gọi với Host chính xác và đường dẫn con; kiểm tra backend nhận được |
| Rewrite | Backend log path thực nhận, thử trailing slash và query string |
| Timeout | Request mất thời gian có kiểm soát qua proxy; xác minh mã lỗi và giới hạn |
| Authentication | Gọi thiếu token/sai token/đúng token; đảm bảo không bypass |
| Rate limiting | Tải thử trong sandbox, quan sát ngưỡng và response code |
| TLS | SNI/hostname/certificate chain, HTTPS redirect, protocol version |
| WebSocket/gRPC | Thử handshake và streaming thực thay vì chỉ GET ngắn |
| Canary/weight | Gửi đủ request và phân tích thống kê theo key phù hợp |
| Header trust | Xác minh `X-Forwarded-*`, IP client và proxy hop |
| Rollback | Trở về controller cũ mà không xóa Secret/routes/data của workload |

Trong production, những thay đổi liên quan authentication hoặc header trust phải đi qua security review; đừng “bỏ auth cho test dễ” rồi quên bật lại.

## 11. Troubleshooting: API hợp lệ nhưng route không chạy

### 11.1. Cây quyết định

```mermaid
flowchart TD
    A["Client không truy cập được ứng dụng qua Ingress"]
    B{"Ingress object\nvà class đúng?"}
    C["Kiểm tra API,\nIngressClass/controller"]
    D{"Controller có điểm vào\nvà client tới được?"}
    E["Kiểm tra LB, DNS,\nfirewall, NodePort, TLS"]
    F{"Host/path rule\ncó match?"}
    G["Kiểm tra Host/SNI,\npathType, rule conflicts"]
    H{"Service/backend\ncó Ready endpoint?"}
    I["Kiểm tra Service port,\nselector, EndpointSlice, Pod"]
    J["Kiểm tra annotation/CRD,\ncontroller logs, upstream\napp và policy"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Không"| G
    F -->|"Có"| H
    H -->|"Không"| I
    H -->|"Có"| J
```

### 11.2. Nhóm lỗi và cách đọc

| Hiện tượng | Khả năng cần xét | Kiểm tra đầu tiên |
| --- | --- | --- |
| Ingress tồn tại nhưng không có address | Sai class, thiếu controller, status không được công bố hoặc LB chưa cấp | `get ingressclasses`, `describe ingress`, controller health theo quyền |
| Client không phân giải hostname | DNS public/private chưa cấu hình, tên/zone sai | `nslookup/dig` theo mạng client; Ingress không tự tạo DNS |
| Host đúng nhưng controller trả 404 | Không khớp host/path, default backend, rule collision | `Ingress.rules`, `pathType`, Host header, controller logs |
| `/api` chạy nhưng `/api2` cũng chạy ngoài dự đoán | Dùng match implementation-specific/regex khác nghĩa hoặc cấu hình rewrite | Đổi sang `Prefix` chuẩn khi phù hợp, test path boundaries |
| Ingress trả 503/502 | Service thiếu endpoint, app không listen, port sai, backend protocol mismatch | Service, EndpointSlice, Pod Ready, backend port |
| HTTP được, HTTPS lỗi chứng chỉ | TLS Secret thiếu/sai namespace, cert không khớp host, SNI sai | `spec.tls`, Secret metadata (không in key), TLS handshake |
| TLS tới edge OK, upstream không mã hóa | TLS termination tại controller | Kiểm tra backend protocol và security policy |
| Không redirect HTTP sang HTTPS | Controller chưa cấu hình redirect | Xem extension/policy đúng phiên bản; đừng suy từ `spec.tls` |
| Rewrite annotation có trong YAML nhưng không có tác dụng | Sai controller prefix, tính năng disabled hoặc behavior khác | IngressClass, controller/version, docs, config status |
| Regex route xử lý khác dự đoán | `ImplementationSpecific` không portable, flags khác | PathType, rule annotation, test matrix |
| Request lâu bị timeout không như mong muốn | Timeout controller/backend/LB khác nhau | Đo từng hop, xem config thật, upstream logs |
| Auth/rate limit biến mất sau migration | Annotation/CRD vendor-specific bị bỏ qua | Lập inventory extension và test hành vi |
| Backend ở namespace khác không tìm thấy | Ingress Service backend chỉ cùng namespace | Thiết kế lại route/Service hoặc Gateway API permission |
| Chỉ một số node/zone không truy cập được | LB health, CNI, topology, local traffic policy, proxy health | EndpointSlice, controller pods, node/zone, network path |
| `kubectl apply` thành công nhưng request sai | API chỉ xác nhận object hợp lệ, không toàn bộ runtime | Gọi HTTP/TLS thực, xem controller logs/events |

### 11.3. Thứ tự lệnh chẩn đoán

```bash
# 1. Đúng context và object
kubectl config current-context
kubectl get ingress -n NAMESPACE -o wide
kubectl describe ingress INGRESS_NAME -n NAMESPACE
kubectl get ingressclasses -o wide

# 2. Backend Service
kubectl get svc -n NAMESPACE
kubectl describe service BACKEND_SERVICE -n NAMESPACE
kubectl get endpointslices -n NAMESPACE \
  -l kubernetes.io/service-name=BACKEND_SERVICE -o yaml

# 3. Pod và readiness
kubectl get pods -n NAMESPACE -o wide --show-labels
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu controller log cần xem, hãy dùng **tên namespace/Deployment/Pod thực tế** do platform quản lý và quyền được cấp. Không đoán tên `ingress-nginx-controller` hoặc `kube-system` cho mọi cluster; có controller chạy ở namespace riêng hoặc do cloud quản lý, không có Pod controller dạng bạn kỳ vọng.

### 11.4. 404 của controller khác 404 của ứng dụng

Một response `HTTP 404` có thể do:

1. **Controller/default backend:** Host/path không khớp bất kỳ rule.
2. **Backend application:** Ingress route đã khớp và chuyển request, nhưng ứng dụng không có route/file tương ứng.

Để phân biệt, kiểm tra access logs/headers theo khả năng quan sát, so thử gọi thẳng Service từ Pod nội bộ, xem application logs và kiểm tra URL được upstream nhận. Đừng sửa Ingress selector nếu backend trả 404 do thiếu file.

### 11.5. Có 503 không đồng nghĩa cần tăng replica

Nếu `kubectl get pods` cho thấy nhiều Pod nhưng Service selector sai hoặc readiness false, controller vẫn có thể không có usable endpoints. Tăng replica theo HPA không sửa được label mismatch, sai `targetPort` hay TLS backend protocol.

Đi đúng thứ tự **Ingress rule → Service port → EndpointSlice → Pod readiness → application logs**, rồi mới xét capacity.

## 12. Ranh giới bảo mật của Ingress và phần mở rộng

### 12.1. Quyền sửa Ingress có thể là quyền mở đường traffic

Ingress là cấu hình ở **điểm vào ứng dụng**, thường tiếp xúc với Internet hoặc mạng nhạy cảm. Một user có quyền sửa Ingress có thể:

- Đổi host/path, làm traffic đến backend khác.
- Chọn nhầm IngressClass public thay vì private nếu không có admission.
- Gắn annotation redirect, auth hoặc proxy behavior theo khả năng controller.
- Tác động đến các hostname dùng chung khi controller gộp nhiều Ingress.

RBAC chỉ giới hạn các thao tác API; cần thêm **admission policies**, phân quyền ownership theo namespace/class, chuẩn hostname và review để ngăn rò rỉ/route hijacking.

### 12.2. Cross-namespace không tự an toàn hơn vì đã qua Ingress

Ingress chuẩn không cho trỏ Service khác namespace, giúp một mức ràng buộc phạm vi nhưng **không** thay authorization ứng dụng. Một attacker có quyền tạo Pod/Service cùng namespace có thể ảnh hưởng backend tương ứng nếu label/selector quá rộng và admission yếu.

Với Gateway API, cho route/backend tham chiếu chéo namespace phải được thiết kế qua **`allowedRoutes`/`ReferenceGrant` tương ứng**, không coi đó là tính năng mở tất cả namespace mặc định.

### 12.3. Proxy headers và IP client

Khi request đi qua LB, controller và service proxy, địa chỉ nguồn mà app thấy có thể thay đổi. Header như `X-Forwarded-For`, `X-Forwarded-Proto` và `Forwarded` cần có **trust chain** rõ:

- Chỉ tin header được thêm/chuẩn hóa bởi những proxy nằm trong phạm vi tin cậy.
- Không dùng chuỗi `X-Forwarded-For` do client tự gửi làm cơ sở xác thực hoặc giới hạn tốc độ nếu controller chưa xử lý đúng.
- Xác minh app nhận `https` khi TLS terminate ở edge, tránh loop redirect hoặc tạo link HTTP không an toàn.
- Rate limiting theo IP có thể sai khi nhiều client đi qua cùng NAT/proxy.

Các thiết lập này thường không nằm trong `Ingress.spec` chuẩn, nên phải kiểm tra policy/controller và hành vi runtime.

### 12.4. Edge TLS không thay Application Authorization

TLS bảo vệ kết nối theo phạm vi. Ứng dụng vẫn cần xác thực tài khoản, phân quyền, chống replay và xử lý dữ liệu. Một annotation basic-auth hoặc OIDC ở controller có thể hỗ trợ bảo vệ trước edge, nhưng không nên là lớp duy nhất cho thao tác nhạy cảm nếu kiến trúc yêu cầu authorization ở backend.

Đừng ghi credential vào annotation, URL query hoặc log test. Chứng chỉ/private key phải do secret management phù hợp cấp và rotate.

### 12.5. Multi-tenant và shared controller

Một shared controller phục vụ nhiều namespace là **ranh giới hạ tầng quan trọng**:

- Nhiều Ingress có thể ảnh hưởng cùng listener/hostname.
- Extension toàn proxy hoặc snippets có thể tăng blast radius.
- Một tenant gây request body lớn, connection exhaustion hoặc regex tốn CPU có thể tác động tenant khác tùy isolation.
- Một số annotation/controller settings bị vô hiệu hóa theo security policy mặc định.

Khi cần cách ly mạnh, cân nhắc phân tách controller/IngressClass/node pool hoặc Gateway/listener ownership theo threat model, không chỉ tạo thêm namespace.

## 13. Review cấu hình theo khả năng di chuyển

Trước khi chấp nhận một Ingress trong code review, lập bảng:

| Cấu phần | Thuộc chuẩn? | Cách kiểm tra |
| --- | --- | --- |
| `rules.host` | Có | Host và wildcard match |
| `rules.http.paths[].pathType: Prefix` | Có | Kiểm thử segment boundary |
| `backend.service.name/port` | Có | Service tồn tại cùng namespace, port đúng |
| `spec.tls.secretName` | Có | Secret hợp lệ, hostname/SNI đúng |
| `spec.ingressClassName` | Có | IngressClass và controller đúng |
| Rewrite path | Thường **không** | Controller-specific annotation/CRD, test path |
| Regex path | Không portable | `ImplementationSpecific` + controller support |
| Rate limit / WAF | Không có field chung | Policy/annotation/CRD, đo thực tế |
| External authentication | Không có field chung | Kết hợp controller/auth service, security tests |
| Canary weight | Không có field chung trong Ingress | Extension hoặc HTTPRoute nếu hỗ trợ |
| Header manipulation | Thường không chuẩn hóa ở Ingress | Kiểm tra controller/Gateway filters |
| Upstream TLS/mTLS | Không mô tả đầy đủ | Test certificate, trust chain, controller config |

### 13.1. Bước migration được khuyến nghị

1. **Inventory Ingress và extension hiện có:** host, class, Service backends, TLS secrets, annotations, CRDs, default backend, DNS/LB.
2. **Định nghĩa hành vi mong muốn:** dùng HTTP test, TLS scan, security requirements, metrics và request tracing thay vì chỉ lưu YAML.
3. **Lập bản đồ tính năng:** chuẩn Ingress nào giữ nguyên được; annotation nào cần config mới; yêu cầu nào chuyển sang Gateway API.
4. **Xác minh controller mới:** hỗ trợ path semantics, timeout, auth, traffic split, TLS, snippets/CRD policy và tình huống conflict.
5. **Thử trong lab/staging:** cùng host/path (hoặc host thử nghiệm), test URL, headers, body, WebSocket/gRPC nếu sử dụng.
6. **Chạy song song có kiểm soát:** chuẩn bị DNS/LB, certificate và rollback; tránh hai controller cùng tranh ownership một IngressClass hoặc một hostname theo cách không được thiết kế.
7. **Chuyển traffic theo kế hoạch:** quan sát tỷ lệ lỗi, latency, logs, readiness và security controls.
8. **Đồng bộ desired state:** GitOps/Helm/Operator phải chứa config mới; dọn annotation/CRD cũ sau khi xác minh không còn tham chiếu.

Không “nâng cấp” bằng cách đổi `spec.ingressClassName` trực tiếp trên tất cả Ingress production trong một lần mà chưa có đường rollback, nhất là khi các annotation điều khiển xác thực/TLS.

### 13.2. Kiểm thử hợp đồng routing

Một bộ case cơ bản cho Service `api`:

```text
Host đúng, path /api             -> backend API
Host đúng, path /api/orders      -> backend API
Host đúng, path /apiv2           -> không khớp Prefix /api
Host sai, path /api              -> default/no match
Host đúng, path /API             -> kiểm tra case sensitivity
HTTPS đúng SNI/cert              -> handshake hợp lệ
HTTPS sai hostname               -> lỗi chứng chỉ dự kiến
Backend chưa Ready               -> cách controller trả lỗi đúng runbook
Request lâu, lớn, streaming      -> timeout/body policy như yêu cầu
```

Lặp lại bộ test sau mỗi lần đổi controller version, IngressClass, annotation hoặc Gateway policy. **Không lấy `kubectl apply --dry-run=server` làm bằng chứng thay cho các test dataplane.**

## 14. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| “Tạo Ingress là Kubernetes tự mở public IP.” | Cần controller và điểm vào LB/NodePort/network do platform cung cấp. |
| “Tất cả controller hiểu cùng annotation.” | Annotation extension phụ thuộc controller, sản phẩm, version và config. |
| “Ingress chuẩn có sẵn regex và URL rewrite.” | `ImplementationSpecific` không portable; rewrite thường là extension. |
| “`Prefix /api` khớp cả `/apiv2`.” | Prefix chuẩn phân biệt **path segments**. |
| “`spec.tls` luôn redirect mọi HTTP sang HTTPS.” | Redirect phụ thuộc controller/policy. |
| “HTTPS tại Ingress nghĩa là kết nối tới Pod cũng HTTPS.” | TLS thường terminate tại edge; upstream có thể là HTTP. |
| “Ingress port là containerPort.” | Ingress backend dùng **Service port**, rồi Service `targetPort` tới container. |
| “Ingress backend có thể điền `namespace` tùy ý.” | Ingress Service backend chuẩn cùng namespace; cross-namespace cần kiến trúc/API khác. |
| “Ingress có DNS tự động.” | DNS record public/private cần được cấu hình riêng, ví dụ ExternalDNS nếu platform có. |
| “Ingress được API chấp nhận nghĩa là proxy đã route đúng.” | Controller có thể bỏ qua annotations, không reconcile class hoặc gặp lỗi backend. |
| “Tăng replica sẽ sửa mọi 503.” | Selector, EndpointSlice, port, readiness và network policy có thể sai. |
| “Cùng `ingressClassName` thì controller có cùng hành vi.” | Class chọn implementation; behavior riêng vẫn cần xác minh. |
| “Gateway API chạy được trên mọi cluster có Ingress.” | Cần CRDs/controller hỗ trợ và conformance phù hợp. |
| “CRD là chuẩn dùng chung vì API có schema.” | CRD vendor-specific vẫn coupling theo controller. |
| “Cho người dùng sửa Ingress không ảnh hưởng bảo mật.” | Có thể thay routing, public/private class, auth/TLS policy và snippets. |

## 15. Checklist vận hành an toàn

- [ ] Đã xác minh kubeconfig context, namespace, owner của Ingress và các Service backend.
- [ ] Biết **controller nào và phiên bản nào** xử lý IngressClass thực tế.
- [ ] IngressClass được chọn đúng đường public/private và có controller sẵn sàng.
- [ ] Hiểu những field chuẩn `host`, `path`, `pathType`, `backend.service`, `defaultBackend`, `tls`.
- [ ] Không coi `ImplementationSpecific` là regex portable.
- [ ] Phân biệt path matching với URL rewrite và có test backend path thực nhận.
- [ ] Service backend có trong **cùng namespace**, port đúng, EndpointSlice có Ready endpoints.
- [ ] Đã kiểm tra DNS/public endpoint riêng; không suy ra DNS tự có từ Ingress.
- [ ] TLS Secret được bảo vệ, certificate khớp host/SNI, vòng đời rotation và HTTPS redirect được kiểm chứng.
- [ ] Đã biết có hay không mã hóa đoạn proxy → backend; ứng dụng vẫn thực hiện authentication/authorization.
- [ ] Mọi annotation/CRD đã được inventory, có tài liệu đúng controller/version và bài test hành vi.
- [ ] Không chứa password/token/private key trong annotation hoặc log CI.
- [ ] Những extension nhạy cảm như snippets, external auth, header trust/rate limit được security review.
- [ ] Không nâng quyền user ứng dụng thành quyền sửa toàn controller/IngressClass nếu không cần.
- [ ] Có kiểm tra host/path conflict khi nhiều team dùng chung controller và hostname.
- [ ] Với multi-tenant, đã xác định ranh giới admission/RBAC, controller isolation và blast radius.
- [ ] Có HTTP/TLS regression tests cho 200/404/503, header/query, timeout, redirect và rollout.
- [ ] Giám sát controller health, error rate, latency, TLS expiration, backend readiness và DNS/LB.
- [ ] Nếu định chuyển Gateway API, đã xác minh CRD/controller, allowedRoutes, permissions và support profile.
- [ ] Hotfix đã được đồng bộ GitOps/Helm/Operator; có kế hoạch rollback.

## 16. Câu hỏi tự kiểm tra

1. Vì sao `kubectl apply -f ingress.yaml` thành công chưa chứng minh ứng dụng đã truy cập được từ Internet?
2. Ingress resource, IngressClass và Ingress controller khác nhau về vai trò thế nào?
3. Ba `pathType` của `networking.k8s.io/v1 Ingress` là gì?
4. `Prefix /api` có khớp `/apiv2` không? Giải thích theo path segments.
5. `ImplementationSpecific` có bảo đảm cùng regex behavior trên mọi controller không?
6. Nếu nhiều path match, chuẩn ưu tiên độ dài path và Exact/Prefix thế nào?
7. Ingress backend chỉ định Service port hay containerPort?
8. Một Ingress thuộc namespace `web` có thể chuẩn hóa trực tiếp backend Service ở namespace `billing` bằng field `service.namespace` không?
9. `spec.tls` đảm bảo certificate hoặc HTTPS redirect ở mức nào? Nó có bảo đảm mã hóa đoạn proxy tới Pod không?
10. Vì sao controller-specific annotation có thể được API server chấp nhận nhưng không tạo tác dụng?
11. Một annotation rewrite khác gì một `pathType: Prefix`?
12. Vì sao không nên gắn token thật vào `metadata.annotations`?
13. Khác biệt giữa extension annotation và CRD riêng về schema, RBAC và portability?
14. Vì sao một Service có Pod Ready nhưng Ingress vẫn có thể trả 404?
15. Trường hợp nào Ingress API chuẩn không diễn đạt được weighted canary 90/10?
16. Gateway API có những đối tượng nào giúp tách phần gateway infrastructure khỏi HTTP route?
17. Nếu HTTPRoute cần backend cross-namespace, cần đánh giá những permission và policy gì?
18. Vì sao “Ingress feature-frozen” không đồng nghĩa phải xóa mọi Ingress đang chạy?
19. Khi chuyển Controller A sang Controller B, những bài kiểm tra nào giúp phát hiện mất auth hoặc timeout policy?
20. Vì sao chỉnh IngressClass từ private sang public có thể là thay đổi bảo mật nghiêm trọng?
21. Khi test Ingress bằng IP, vì sao nên gửi Host header đúng?
22. `/team-a/extra` được Ingress định tuyến tới backend-a nhưng backend trả 404, có chắc Ingress sai không?
23. DNS đã trả đúng địa chỉ Ingress nhưng HTTPS báo cert mismatch, nên kiểm tra gì?
24. Vì sao một user có quyền sửa Ingress annotation không nên mặc nhiên có quyền chèn raw proxy snippets?
25. Điều gì cần kiểm tra trước khi tuyên bố “đã chuyển hoàn toàn sang Gateway API mà không mất tính năng”?

**Gợi ý trả lời:** (1) cần controller, network entrypoint và backend; (2) cấu hình routing, lớp chọn implementation, phần mềm thực thi; (3) `Exact`, `Prefix`, `ImplementationSpecific`; (4) không, phân đoạn khác; (5) không; (6) ưu tiên match dài, cùng độ dài Exact thắng Prefix; (7) Service port; (8) không; (9) host/Secret là phần chuẩn, redirect/upstream TLS cần controller/policy; (10) annotation metadata không được API server hiểu semantics, controller có thể bỏ qua; (11) rewrite đổi URI backend nhận được còn Prefix chỉ chọn rule; (12) metadata/log/RBAC dễ lộ; (13) CRD có schema/RBAC riêng nhưng vẫn vendor-specific; (14) host/path/class không match hoặc controller chưa reconcile; (15) `Ingress` chuẩn chỉ một backend trên mỗi path; (16) GatewayClass, Gateway, HTTPRoute; (17) allowedRoutes, ReferenceGrant và quyền controller theo loại tham chiếu; (18) API Ingress vẫn dùng được ở nền tảng hỗ trợ; (19) test HTTP behavior, token, timeout, TLS và controller config; (20) thay đổi phạm vi exposure; (21) controller định tuyến theo host; (22) không, backend có thể không có file/route; (23) SNI/cert SAN/TLS Secret/controller listener; (24) snippet có thể thay đổi toàn proxy/security; (25) inventory extension, conformance, policy, regression tests, rollback.

## Tổng kết

**Ingress `networking.k8s.io/v1` chuẩn hóa một tập chức năng HTTP/HTTPS hữu ích nhưng có chủ đích giới hạn:** host, path với `Exact`/`Prefix`/`ImplementationSpecific`, backend Service cùng namespace, default backend, TLS Secret và lựa chọn IngressClass. **Ingress controller** mới là thành phần thực thi cấu hình đó trên proxy/dataplane; Kubernetes API server không bảo đảm controller đã xử lý route hoặc mở endpoint public.

Những nhu cầu như **rewrite, regex, timeout, rate limiting, external authentication, canary theo trọng số, WAF, mTLS upstream và header policies** thường cần annotation, CRD hoặc cấu hình riêng. Đây là nguồn coupling theo sản phẩm/phiên bản, có thể gây thay đổi hành vi âm thầm khi migration. **Gateway API** cung cấp mô hình route và delegation phong phú hơn nếu nền tảng hỗ trợ, nhưng cũng cần controller/CRD, quyền tham chiếu và conformance testing thực tế.

Vận hành an toàn đòi hỏi kiểm chứng theo chuỗi **IngressClass/controller → host/path/TLS rule → Service port → EndpointSlice/Pod Ready → HTTP/TLS behavior**, đồng thời quản lý annotations/CRDs như những **giao diện phụ thuộc nền tảng có ảnh hưởng bảo mật**. Chỉ khi có kiểm thử và source of truth nhất quán mới nên đổi controller, thêm extension hoặc chuyển sang Gateway API trên production.
