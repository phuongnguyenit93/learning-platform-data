# Định tuyến Ingress theo hostname, đường dẫn và kiểu khớp path

> **Chương:** Ingress và Gateway  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Định tuyến HTTP(S) vào Service theo `Host`, đường dẫn URL và `pathType` của `networking.k8s.io/v1 Ingress`; kiểm tra cách Ingress controller áp dụng quy tắc, DNS/TLS và xử lý sự cố an toàn.

Kubernetes giúp điều phối Pod, Deployment và Service theo **trạng thái mong muốn**. Tuy nhiên, Service kiểu `ClusterIP` thường chỉ cung cấp địa chỉ truy cập logic trong mạng cluster. Khi có nhiều ứng dụng HTTP như website, API và trang báo cáo cần dùng chung điểm vào, **Ingress** cho phép khai báo những quy tắc như "tên miền này và đường dẫn này thì chuyển đến Service kia".

Ba câu hỏi quyết định một request được chuyển tới đâu:

1. **Hostname nào?** Ví dụ `shop.example.test` hay `reports.example.test` từ HTTP `Host`/authority.
2. **Đường dẫn nào?** Ví dụ `/`, `/api`, `/api/orders`, `/healthz`.
3. **Khớp kiểu gì?** `Exact`, `Prefix` hoặc `ImplementationSpecific`.

Một request có thể trùng nhiều path. Trong Ingress API, **path khớp dài hơn được ưu tiên**, và khi độ dài bằng nhau, **`Exact` được ưu tiên trước `Prefix`**. Quy tắc hostname, TLS, cấu hình controller và các policy bổ sung vẫn cần được xét riêng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Ingress resource**, **Ingress controller**, **IngressClass**, **Service** và **Pod backend**, không nghĩ rằng áp một YAML Ingress tự sinh ra reverse proxy.
2. Viết `networking.k8s.io/v1 Ingress` có `rules[].host` và `rules[].http.paths[]` với backend Service name/port.
3. Giải thích cách host chính xác, host không khai báo và wildcard `*.example.test` khớp hostname, kèm các giới hạn của wildcard.
4. Phân biệt `Exact`, `Prefix` và `ImplementationSpecific` bằng request path cụ thể, hiểu `Prefix` khớp theo **thành phần đường dẫn phân cách bằng dấu `/`**, không phải mọi tiền tố chuỗi.
5. Áp dụng quy tắc **longest matching path**, rồi **Exact trên Prefix nếu cùng độ dài**, với các route trùng nhau.
6. Hiểu sự khác nhau giữa **định tuyến**, **rewrite/redirect**, TLS termination và định tuyến HTTPS theo hostname.
7. Kiểm tra `IngressClass`, external DNS, TLS Secret, Service port, EndpointSlice và readiness khi request trả 404/502/503 hoặc timeout.
8. Thực hiện lab an toàn với nhiều hostname/path trên một Ingress, dùng `curl -H 'Host: ...'` và `--resolve` mà không phải sửa DNS thật.
9. Nhận diện khác biệt hành vi giữa controller, đặc biệt với `ImplementationSpecific`, annotations, regex và các rule Ingress chồng lấn.
10. Chẩn đoán theo thứ tự DNS → listener/LB → TLS/Host → path → backend Service → Pod, tránh sửa sai lớp.

## 1. Ingress là quy tắc; controller mới xử lý lưu lượng

### 1.1. Bản đồ đường đi HTTP(S)

~~~mermaid
flowchart LR
    U["Trình duyệt / API client"] --> DNS["DNS: app.example.test"]
    DNS --> LB["Load balancer / IP / listener"]
    LB --> C["Ingress controller\nreverse proxy / dataplane"]
    IR["Ingress resource:\nhost + path + backend"] --> C
    C --> S["Service ClusterIP\nport → targetPort"]
    S --> EP["EndpointSlice\nPod endpoints Ready"]
    EP --> P["Pod/Container\nứng dụng HTTP"]
~~~

**Ingress resource** là đối tượng `networking.k8s.io/v1` mô tả cách nhận request HTTP(S), chọn backend Service, TLS và các quy tắc liên quan. Nó **không tự chứa tiến trình proxy**. Controller đang chạy trong/ngoài cluster phải theo dõi đối tượng và cấu hình dataplane để thực thi.

**Ingress controller** có thể dùng NGINX, HAProxy, Envoy, cloud load balancer hoặc công nghệ khác. Cách controller triển khai listener, SSL, rewrites, health check và annotations có thể khác nhau, dù các trường chuẩn của Ingress API có semantics chung.

**IngressClass** là đối tượng **cluster-scoped** xác định class/controller sẽ xử lý Ingress. Thuộc tính `spec.ingressClassName` của một Ingress thường tham chiếu tới tên IngressClass đang có.

### 1.2. Vì sao `kubectl apply -f ingress.yaml` có thể chưa tạo đường truy cập?

Tình huống:

~~~text
Deployment app Ready           YES
Service app ClusterIP          YES
Ingress được API chấp nhận     YES
Ingress controller phù hợp     NO
~~~

Kubernetes API có thể lưu rule, nhưng **không có controller nhận và áp rule để phục vụ traffic**. DNS cũng có thể chưa trỏ tới điểm vào, load balancer chưa được cấp địa chỉ, firewall chặn 80/443 hoặc TLS Secret chưa đúng.

Trước khi viết rule trong cluster thật, xác minh:

~~~bash
kubectl config current-context
kubectl get ingressclasses
kubectl get ingresses -A
kubectl get services -A
~~~

Các lệnh này chỉ đọc; kết quả `get services -A` có thể dài hoặc chứa metadata nội bộ, nên không gửi output thô ra nơi công khai.

### 1.3. So sánh các tài nguyên gần nhau

| Thành phần | Trả lời câu hỏi nào? | Không tự làm gì? |
| --- | --- | --- |
| **Pod** | Process nào lắng nghe HTTP ở port nào? | Không có IP ổn định khi bị thay |
| **Service `ClusterIP`** | Backend Pod nào nhận traffic nội bộ? | Không tự cung cấp domain public |
| **Service `NodePort`** | Traffic vào một cổng node được chuyển tới Service nào? | Không tự chọn backend theo hostname/path |
| **Service `LoadBalancer`** | Có điểm vào L4 do provider/controller cấp không? | Không tự có nhiều route HTTP theo path |
| **Ingress** | Host/path HTTP(S) nào đi vào Service nào? | Không tự chạy controller |
| **IngressClass** | Controller class nào sở hữu loại Ingress này? | Không phải proxy hoặc Service backend |
| **Gateway API** | Listener/Route/ràng buộc cross-namespace nâng cao ra sao? | Cũng cần Gateway controller phù hợp |

Ingress phục vụ **HTTP và HTTPS** trong phạm vi API chuẩn; không phải giải pháp chung cho mọi TCP/UDP protocol. Một số controller hỗ trợ TCP/UDP đặc thù qua cấu hình ngoài Ingress API; đó không phải thuộc tính chuẩn của `kind: Ingress`.

### 1.4. Cấu trúc Ingress cơ bản

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
  namespace: demo
spec:
  ingressClassName: demo-controller
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront-svc
                port:
                  number: 80
~~~

Đây là **trích đoạn minh họa**, chưa phải file lab dùng ngay:

- `demo-controller` chỉ là tên class giả; phải thay bằng IngressClass được phê duyệt đang có.
- `shop.example.test` là tên domain dành cho kiểm thử, không tự có bản ghi DNS công khai.
- `storefront-svc` cần tồn tại **cùng namespace** với Ingress và có Service port `80`.
- Pod backend phải có listener và readiness phù hợp.
- Controller phải được phép nhận Ingress đó, và điểm vào phải truy cập được từ nơi thử.

**Không cài controller mới hay tạo load balancer public trên cluster chia sẻ chỉ để kiểm tra ví dụ.** Phần thực hành phía sau có điều kiện và cách thay thế chỉ đọc.

## 2. Một HTTP request chứa những trường nào được dùng để định tuyến?

Ví dụ client gửi:

~~~http
GET /api/orders/42?view=summary HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~

Ở mức route Ingress:

| Thành phần request | Ví dụ | Vai trò |
| --- | --- | --- |
| **Scheme** | `http` hoặc `https` | Chọn listener/protocol; TLS/redirect có thể áp dụng |
| **Hostname** | `shop.example.test` | Khớp `rules[].host` |
| **Path** | `/api/orders/42` | Khớp `rules[].http.paths[].path` cùng `pathType` |
| **Query string** | `?view=summary` | **Không phải** một phần của quy tắc path chuẩn |
| **HTTP method** | `GET` | Ingress API chuẩn không chọn Service dựa riêng vào method |
| **Headers khác** | `Accept`, `Authorization` | Không thuộc host/path routing chuẩn; extension có thể xử lý thêm |
| **Port đích** | 80/443 ở điểm vào | Thuộc listener/cấu hình controller, không phải Service backend port |

Với HTTP/2, thông tin đích tương ứng có thể nằm ở pseudo-header `:authority` và `:path`; controller HTTP xử lý theo ngữ nghĩa request. Với HTTPS, TLS handshake diễn ra trước khi đọc HTTP request, nên **SNI/certificate selection** và **HTTP Host routing** là hai bước liên quan nhưng không đồng nhất.

### 2.1. DNS chỉ đưa client đến điểm vào, không chọn Service backend

Giả sử:

~~~text
shop.example.test     ─┐
reports.example.test  ─┴→ ingress-lb.example.net / 203.0.113.10
~~~

Hai tên có thể cùng trỏ đến một load balancer/listener. **Ingress controller** mới đọc hostname/path của request để chọn Service.

Do đó:

- `nslookup shop.example.test` thành công chỉ chứng minh resolver trả địa chỉ.
- Nếu gửi request tới địa chỉ IP nhưng **không đặt Host đúng**, controller có thể dùng default route hoặc trả 404.
- Nếu DNS trỏ sang ingress controller khác, rule đúng cũng không được áp dụng tại điểm vào đó.
- Nếu IP load balancer đổi nhưng DNS chưa cập nhật, client có thể kết nối nhầm endpoint.

### 2.2. Host trong HTTP và SNI trong HTTPS

Với request HTTPS:

1. Client kết nối tới listener theo transport mà client/controller hỗ trợ.
2. TLS handshake sử dụng SNI nếu client gửi, giúp phía nhận chọn certificate/config phù hợp.
3. Sau TLS, controller đọc HTTP authority/Host và path để chọn route.

Thông thường URL `https://shop.example.test/...` dẫn tới SNI và HTTP Host cùng tên. **Nếu chỉ gửi `-H 'Host: shop.example.test'` khi kết nối tới HTTPS IP bằng URL là IP**, client có thể gửi SNI theo **IP hoặc không gửi SNI hostname**; certificate validation có thể thất bại dù HTTP Host đúng. `curl --resolve` thường là cách phù hợp hơn để kiểm thử HTTPS theo hostname mà không đổi DNS.

### 2.3. Đừng trộn Ingress routing với application routing

Ví dụ Ingress gửi mọi request `/api` đến Service `orders-api`. Ứng dụng phía sau vẫn phải hiểu:

~~~text
GET /api
GET /api/orders
GET /api/orders/42
~~~

**Ingress không tự bỏ `/api` khỏi path khi proxy tới backend.** Nếu app chỉ hiểu `/orders`, bạn cần thiết kế route ứng dụng phù hợp hoặc dùng **rewrite** có chủ đích theo cơ chế controller, không nghĩ rằng `pathType: Prefix` là "xóa tiền tố".

## 3. Định tuyến theo hostname

### 3.1. Host chính xác

Trong:

~~~yaml
spec:
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-svc
                port:
                  number: 80
~~~

rule nhắm request có hostname phù hợp `shop.example.test`, theo cơ chế so khớp host DNS của HTTP/Ingress. Request gửi `Host: reports.example.test` **không khớp** rule host này.

Host không chứa `http://`, `https://`, port hoặc đường dẫn:

~~~yaml
# Sai ý nghĩa:
host: https://shop.example.test/api

# Đúng:
host: shop.example.test
~~~

Đường dẫn khai báo trong `paths[].path`, không viết lẫn vào hostname.

### 3.2. Nhiều host dùng chung một Ingress

~~~yaml
spec:
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-svc
                port:
                  number: 80
    - host: reports.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: reports-svc
                port:
                  number: 80
~~~

DNS của hai host có thể chỉ tới cùng ingress endpoint, trong khi mỗi host định tuyến tới Service khác. **Host-based routing là thuộc tính HTTP**, không phải Service `ClusterIP` biết phân tích hostname.

### 3.3. Host wildcard một nhãn

Ingress có thể dùng wildcard ở nhãn ngoài cùng bên trái:

~~~yaml
host: "*.team.example.test"
~~~

| HTTP hostname | Có khớp `*.team.example.test`? | Vì sao? |
| --- | --- | --- |
| `alice.team.example.test` | **Có** | Có đúng một nhãn bên trái `team.example.test` |
| `api.team.example.test` | **Có** | Một nhãn thay `*` |
| `team.example.test` | **Không** | Thiếu nhãn được wildcard đại diện |
| `a.b.team.example.test` | **Không** | Có **hai** nhãn thêm bên trái |
| `other.example.test` | **Không** | Không có suffix `team.example.test` |

**Không viết wildcard tùy ý ở giữa hoặc cuối host**, ví dụ `api.*.example.test`, để kỳ vọng Kubernetes diễn dịch như glob/regex. Ingress wildcard host có phạm vi chuẩn riêng. TLS wildcard certificate cũng có quy tắc hostname riêng; Ingress host khớp không chứng minh certificate đang phủ đúng hostname.

### 3.4. Rule không khai báo host

~~~yaml
rules:
  - http:
      paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: fallback-site-svc
              port:
                number: 80
~~~

Rule không có `host` là **host-independent rule** theo Ingress API: có thể khớp lưu lượng HTTP bất kể hostname nếu path và điều kiện khác thỏa. Nó hữu ích cho IP/lab, nhưng có thể **mở rộng phạm vi không mong muốn** nếu chia sẻ controller nhiều website.

Đừng nhầm hostless rule với `spec.defaultBackend`:

- **Hostless rule** vẫn có `http.paths` và điều kiện path.
- **`defaultBackend`** được dùng khi không rule nào khớp, tùy bố trí spec và controller.
- Nếu không khai báo defaultBackend, controller có thể trả response mặc định (thường gặp 404) hoặc dùng fallback riêng.

### 3.5. Không khai báo trùng host/path thiếu phối hợp

Trong tổ chức lớn, nhiều team có thể tạo nhiều Ingress cùng host/path trên cùng controller. API Kubernetes **không cung cấp một thứ tự ưu tiên phổ quát cho mọi tình huống xung đột giữa các Ingress resource**.

Controller có thể hợp nhất, từ chối, ưu tiên theo chính sách hoặc ghi Events/logs khác nhau. Vì vậy:

- Có owner rõ ràng theo host/domain và namespace.
- Tránh tạo hai Ingress độc lập cùng `host=shop.example.test`, `path=/api` rồi dựa vào "file nào apply trước".
- Dùng admission/policy và review để tránh conflict.
- Nếu cần chia sẻ host/route đa team, xem Gateway API `HTTPRoute` với parent/reference policies phù hợp.

## 4. Ba kiểu khớp đường dẫn của Ingress v1

### 4.1. `Exact` — đúng đường dẫn

~~~yaml
- path: /api
  pathType: Exact
  backend:
    service:
      name: api-exact-svc
      port:
        number: 80
~~~

`Exact` khớp đường dẫn URL **chính xác** theo quy tắc case-sensitive của Ingress path, không tính query string.

| Request URL path | Khớp `Exact /api`? | Giải thích |
| --- | --- | --- |
| `/api` | **Có** | Đúng cùng path |
| `/api?x=1` | **Có** | Query không thuộc path match |
| `/api/` | Không | Thừa dấu `/` cuối |
| `/api/orders` | Không | Có thêm thành phần |
| `/apix` | Không | Chuỗi khác |
| `/API` | Không | Khác hoa/thường |

**Khi dùng:** endpoint riêng `/healthz`, đường dẫn đặc biệt `/api`, trang `/login` hoặc route cần tách khỏi nhánh con.

### 4.2. `Prefix` — khớp theo thành phần đường dẫn

~~~yaml
- path: /api
  pathType: Prefix
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

`Prefix` **không phải** "mọi chuỗi bắt đầu bằng `/api`" theo phép `startsWith` đơn giản. Kubernetes định nghĩa prefix theo các thành phần URL path phân tách bằng dấu `/`; thành phần chỉ khớp khi **toàn bộ thành phần** tương ứng khớp.

| Request path | Khớp `Prefix /api`? | Vì sao? |
| --- | --- | --- |
| `/api` | **Có** | Path bằng prefix |
| `/api/` | **Có** | Bắt đầu nhánh `/api/` |
| `/api/orders` | **Có** | Thành phần `api` khớp |
| `/api/orders/42` | **Có** | Có thêm thành phần con |
| `/apix` | Không | `apix` khác thành phần `api` |
| `/apiary` | Không | `apiary` khác `api` |
| `/API` | Không | Case-sensitive |
| `/apis` | Không | Không khớp toàn thành phần |

**Ví dụ quan trọng:** `Prefix /foo/bar` khớp `/foo/bar/baz`, **không khớp** `/foo/barbaz`. Đây là khác biệt cốt lõi giữa `pathType: Prefix` và regex/character-prefix routing của một số reverse proxy.

### 4.3. Prefix có hoặc không có dấu `/` cuối

~~~yaml
- path: /api
  pathType: Prefix
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

và:

~~~yaml
- path: /api/
  pathType: Prefix
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

đều liên quan nhánh `/api`; quy tắc `Prefix` chuẩn làm việc theo thành phần đường dẫn, và dấu gạch chéo cuối có ngữ nghĩa khớp tương ứng. Cách controller normalize URL có thể ảnh hưởng các trường hợp đặc biệt. **Không dùng trailing slash như thủ thuật duy nhất để bảo vệ route**. Nếu phải tách riêng `/api` khỏi `/api/...`, khai báo `Exact /api` và `Prefix /api` với backend khác nhau là cách rõ ràng.

### 4.4. `ImplementationSpecific` — giao ngữ nghĩa cho controller

~~~yaml
- path: /api
  pathType: ImplementationSpecific
  backend:
    service:
      name: api-svc
      port:
        number: 80
~~~

Ở loại này, cách diễn dịch path do **IngressClass/controller** quy định. Controller có thể xem như `Prefix`, `Exact` hoặc áp quy tắc riêng.

**Không có cam kết portable** rằng `ImplementationSpecific /api`:

- Sẽ khớp hay không khớp `/apix`.
- Hỗ trợ regex giống controller khác.
- Tự strip `/api` khỏi path.
- Hoạt động giống hệt giữa các phiên bản controller.

**Khuyến nghị:** dùng `Exact` và `Prefix` khi đủ đáp ứng. Chỉ dùng `ImplementationSpecific` khi cần tính năng được tài liệu controller xác nhận và đã test với version/IngressClass cụ thể.

### 4.5. `path` bắt đầu bằng dấu `/` với Exact/Prefix

~~~yaml
# Đúng:
path: /api
pathType: Prefix

# Sai với Exact/Prefix:
path: api
pathType: Prefix
~~~

Đường dẫn **không chứa hostname, query string hoặc fragment**:

~~~yaml
# Không phải đường dẫn Ingress chuẩn:
path: https://shop.example.test/api?x=1
~~~

Nếu cần khớp query param, method hoặc header, Ingress API chuẩn không có đầy đủ rule đó; xem Gateway API `HTTPRoute` hoặc controller extension được quản trị.

### 4.6. URL encoding, dấu `//` và path normalization

Với request `/api/%2Fadmin`, `/api//orders`, `/api/../admin` hoặc Unicode URL-encoded, client, load balancer, proxy và backend có thể **decode/normalize ở những thời điểm khác nhau**.

**Không lấy bảng Exact/Prefix cơ bản để khẳng định mọi encoded path được chặn đúng ý định bảo mật.** Với route có yếu tố authorization:

1. Test hành vi cụ thể của controller, cả HTTP/1.1 và HTTP/2 nếu hỗ trợ.
2. Đảm bảo ứng dụng kiểm tra quyền sau canonicalization/normalization nhất quán.
3. Không dùng riêng path của Ingress thay cho authorization backend.
4. Kiểm thử trailing slash, case, encoded slash, double slash, dot segments theo test được phê duyệt.

## 5. Ưu tiên route: longest path trước, Exact thắng Prefix khi bằng nhau

### 5.1. Ví dụ khai báo chồng lấn

Giả sử **trong một Ingress resource và cùng host** `shop.example.test` có:

~~~yaml
paths:
  - path: /api/admin
    pathType: Exact
    backend:
      service:
        name: admin-svc
        port:
          number: 80
  - path: /api
    pathType: Exact
    backend:
      service:
        name: exact-svc
        port:
          number: 80
  - path: /api
    pathType: Prefix
    backend:
      service:
        name: api-svc
        port:
          number: 80
  - path: /
    pathType: Prefix
    backend:
      service:
        name: web-svc
        port:
          number: 80
~~~

Đừng dựa vào **thứ tự `paths[]` trong YAML** để kết luận "rule đầu tiên thắng". Quy tắc chuẩn:

1. Xác định các path **khớp** request trong phạm vi host phù hợp.
2. Chọn **path dài hơn** khi có nhiều path khớp.
3. Khi hai path khớp cùng độ dài, **`Exact` ưu tiên hơn `Prefix`**.

### 5.2. Ma trận quyết định

| Host = `shop.example.test`, request path | Backend chọn | Lý do |
| --- | --- | --- |
| `/` | `web-svc` | Chỉ `Prefix /` phù hợp |
| `/about` | `web-svc` | Root Prefix khớp |
| `/api` | **`exact-svc`** | `Exact /api` thắng `Prefix /api` cùng độ dài |
| `/api/` | `api-svc` | `Exact /api` không khớp `/api/` |
| `/api/orders` | `api-svc` | `Prefix /api` khớp |
| `/api/admin` | **`admin-svc`** | Exact dài hơn Prefix `/api` |
| `/api/admin/` | `api-svc` | Exact `/api/admin` không khớp trailing slash |
| `/api/admin/users` | `api-svc` | Không khớp Exact `/api/admin` |
| `/apix` | `web-svc` | `Prefix /api` không khớp thành phần `apix` |
| `/API` | `web-svc` | Path case-sensitive |

**Bảo mật:** nếu `/api/admin` phải bảo vệ cả mọi đường dẫn con, **chỉ `Exact /api/admin` không đủ**. Thêm `Prefix /api/admin` phù hợp và áp dụng authorization ở backend; nếu không, `/api/admin/users` có thể đi qua route `/api` chung.

### 5.3. Route chi tiết hơn cho nhánh admin

~~~yaml
paths:
  - path: /api/admin
    pathType: Prefix
    backend:
      service:
        name: admin-svc
        port:
          number: 80
  - path: /api
    pathType: Prefix
    backend:
      service:
        name: api-svc
        port:
          number: 80
  - path: /
    pathType: Prefix
    backend:
      service:
        name: web-svc
        port:
          number: 80
~~~

`/api/admin` và `/api/admin/users` đều khớp prefix dài hơn `/api`; `/api/administrator` **không khớp** prefix `/api/admin` theo thành phần. Backend `admin-svc` **vẫn phải kiểm tra danh tính và quyền**.

### 5.4. Route conflict giữa nhiều resource

Quy tắc longest path/Exact-over-Prefix **không nên suy rộng** thành hợp đồng "Ingress apply trước thắng" khi nhiều Ingress tranh cùng host/path. Cách merge, conflict và xử lý tùy controller.

Đối với môi trường đa team: có owner host, quy ước class/namespace, admission/CI validation và controller Events/logs. Gateway API có mô hình route attachment và quyền cross-namespace rõ ràng hơn cho một số nhu cầu.

## 6. Backend Ingress trỏ đến Service, không trỏ thẳng một Pod bất kỳ

### 6.1. Service backend theo số hoặc tên port

~~~yaml
backend:
  service:
    name: orders-api-svc
    port:
      number: 80
~~~

hoặc:

~~~yaml
backend:
  service:
    name: orders-api-svc
    port:
      name: http
~~~

Trong cả hai trường hợp, `port` của Ingress tham chiếu **`Service.spec.ports[].port` hoặc `Service.spec.ports[].name`**, **không trực tiếp trỏ tới `containerPort` của Pod**.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-svc
  namespace: demo
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Đường đi:

~~~text
Ingress backend service.port.number = 80
          ↓
Service orders-api-svc:80
          ↓
targetPort 8080 trên Pod endpoint
          ↓
Ứng dụng listen TCP :8080
~~~

Nếu Ingress backend port `8080` mà Service chỉ khai báo `port: 80`, controller có thể báo Service port không hợp lệ, **dù Pod đang listen 8080**.

### 6.2. Ingress và Service thông thường phải cùng namespace

Ở Ingress API chuẩn, backend `service.name` tham chiếu **Service trong cùng namespace với Ingress**. Không có trường `backend.service.namespace` tùy ý để trỏ qua namespace khác.

~~~text
Ingress namespace=frontend
backend service.name=orders-api-svc

→ Service phải ở namespace frontend
  theo Ingress API chuẩn.
~~~

Nếu cần routing cross-namespace quản trị theo quyền, Gateway API với `HTTPRoute` và `ReferenceGrant` có thể phù hợp khi implementation hỗ trợ. Đừng thêm trường tự nghĩ vào schema `IngressServiceBackend`.

### 6.3. Service selector, Pod readiness và EndpointSlice

~~~mermaid
flowchart LR
    ING["Ingress host/path match"] --> SVC["Service name + port"]
    SVC --> E["EndpointSlice\naddresses / conditions"]
    E --> PA["Pod A Ready"]
    E --> PB["Pod B Ready"]
    E -. "Pod NotReady thường không nhận traffic" .-> PC["Pod C NotReady"]
~~~

Ingress rule có thể đúng nhưng request vẫn thất bại khi:

- Service không tồn tại hoặc port không khớp.
- Service selector không khớp labels của Pod backend.
- Pod tồn tại nhưng readiness probe thất bại.
- EndpointSlice không có backend phù hợp.
- Backend listen `127.0.0.1` thay vì interface Pod.
- NetworkPolicy chặn traffic từ controller đến Pod/Service, hoặc dataplane/CNI lỗi.
- Controller không có quyền/watch các tài nguyên cần thiết.

**Ingress status có ADDRESS không chứng minh Service có backend khỏe.** Phải kiểm tra cả backend qua API và request thực tế.

### 6.4. Default backend và tình huống không route nào khớp

Ingress có thể khai báo:

~~~yaml
spec:
  defaultBackend:
    service:
      name: fallback-svc
      port:
        number: 80
~~~

`defaultBackend` được dùng khi không rule nào khớp. Nếu không khai báo, controller thường có default response như 404 hoặc backend mặc định cấp controller. **Không có nghĩa mọi request bất kỳ đều đi tới `fallback-svc` trước khi xét host/path**.

Một số controller có default backend **cấp controller** khác với `spec.defaultBackend` của từng Ingress. Nếu thấy 404, hãy phân biệt **404 từ controller default** và **404 từ ứng dụng backend**.

### 6.5. Service có EndpointSlice nhưng app vẫn trả 404

Giả sử:

~~~text
Ingress: shop.example.test /api Prefix → api-svc:80
Service api-svc:80 → Pod :8080
Ứng dụng ở Pod chỉ có GET /orders
Client gửi GET /api/orders
~~~

Service/EndpointSlice có thể hoàn toàn khỏe, TCP kết nối được, nhưng ứng dụng trả **404** vì nó không có route `/api/orders`. Đây là lỗi **URL của application** hoặc thiết kế rewrite, không phải lỗi CNI.

Đọc application logs, response header, request path mà app thật sự nhận. Nếu quyết định thêm rewrite theo controller, phải kiểm thử cùng auth, cookies, redirects và paths khác.

## 7. Định tuyến khác rewrite và redirect

### 7.1. Ingress không tự bỏ tiền tố

Giả sử:

~~~yaml
- path: /api
  pathType: Prefix
  backend:
    service:
      name: orders-api-svc
      port:
        number: 80
~~~

Client gọi:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
~~~

Việc route tới `orders-api-svc` **không mặc nhiên biến** path thành `/orders/42`. Ứng dụng nên xử lý `/api/orders/42`, hoặc dùng rewrite có chủ đích.

### 7.2. Rewrite phụ thuộc controller

Một số controller hỗ trợ annotations để rewrite URL, regex capture hoặc redirect. **Tên annotation, cú pháp regex, phạm vi áp dụng và rủi ro bảo mật không thuộc hợp đồng chung của Ingress API**.

Ý định minh họa, không phải manifest:

~~~text
Request: /api/orders/42
Ingress matches Prefix /api
Optional controller-specific rewrite:
    /api/orders/42 → /orders/42
Backend sees: /orders/42
~~~

Những lỗi thường gặp:

- Controller không hỗ trợ annotation lấy từ tutorial controller khác.
- Regex bị hiểu là literal path hoặc ngược lại.
- Bật regex/rewrite tác động **các path khác cùng host** theo cách riêng của controller.
- Backend trả redirect `Location: /login` và mất tiền tố `/api`.
- Cookie `Path`, CORS, OAuth callback, CSRF token hoặc OpenAPI server URL bị sai.
- URL decode/normalize khác nhau giữa ingress và backend có thể tạo bypass policy.

**Ưu tiên thiết kế app hiểu URL public** khi khả thi. Nếu phải rewrite, version hóa và integration test với controller/version thực.

### 7.3. HTTP → HTTPS redirect khác reverse proxy

Redirect 301/302/307/308 trả response để **client mở URL mới**. Reverse proxy tới backend chuyển request tới Service theo route:

~~~text
HTTP client → Ingress → 301 Location: https://...
                  (client mở kết nối HTTPS mới)

HTTPS client → Ingress → backend Service → Pod
                  (controller proxy nội bộ)
~~~

Ingress API có `spec.tls` nhưng **không quy định HTTP→HTTPS redirect thống nhất cho mọi controller**. Hành vi phụ thuộc default, annotation/flag và chính sách controller.

### 7.4. Match path không phải authorization

Nếu một URL `/admin` được route về `admin-svc`, đừng nghĩ người ngoài không thể truy cập vì nó "chỉ có một path". Controller chỉ chọn backend; **backend phải xác thực và phân quyền**. Các biến thể `/admin/`, `/admin/users`, encoded path hoặc route chồng lấn càng làm rõ rủi ro khi dùng routing như lớp bảo vệ duy nhất.

## 8. TLS, certificate, DNS và IngressClass

### 8.1. Ingress TLS khai báo hostname và Secret

~~~yaml
spec:
  ingressClassName: demo-controller
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-ingress-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-svc
                port:
                  number: 80
~~~

Với TLS termination ở Ingress:

1. Client mở HTTPS tới listener và gửi SNI/hostname phù hợp.
2. Controller chọn certificate/private key, thường từ Secret loại `kubernetes.io/tls`.
3. Controller giải mã HTTPS và route HTTP tới Service.
4. Kết nối **controller → backend** có thể là HTTP **không mã hóa**, trừ khi có cấu hình upstream HTTPS/mTLS hoặc giải pháp hạ tầng khác.

**TLS client → ingress không tự bảo vệ đoạn ingress → Pod.** Với dữ liệu nhạy cảm, xem xét TLS/mTLS nội bộ, NetworkPolicy và yêu cầu compliance.

### 8.2. TLS Secret phải ở đúng namespace

Secret `shop-ingress-tls` thông thường phải ở **namespace của Ingress**. Không commit private key hoặc paste output `kubectl get secret -o yaml` vào ticket.

Kiểm tra metadata mà không in dữ liệu:

~~~bash
kubectl -n demo get ingress storefront
kubectl -n demo get secret shop-ingress-tls \
  -o custom-columns=NAME:.metadata.name,TYPE:.type
~~~

Tên Secret/hostname vẫn có thể tiết lộ metadata nội bộ. Nếu certificate không hợp hostname hoặc hết hạn, HTTPS có thể lỗi **trước khi** HTTP path routing được đánh giá.

### 8.3. IngressClass và controller thực

~~~bash
kubectl get ingressclasses
kubectl describe ingressclass TEN_CLASS
kubectl -n demo get ingress storefront -o yaml
kubectl -n demo describe ingress storefront
~~~

Trong manifest:

~~~yaml
spec:
  ingressClassName: approved-public-or-internal-class
~~~

`approved-public-or-internal-class` là **placeholder**, không phải class chuẩn. Thay bằng tên class thực đã được tổ chức phê duyệt. Class có thể dùng **public** hoặc **internal** listener; không tự dùng class public cho workload chỉ được phép nội bộ.

Nếu bỏ `ingressClassName`, hành vi phụ thuộc **default IngressClass**, controller và cấu hình cluster. Một số controller watch tài nguyên không chỉ class, một số không. **Khai báo class tường minh** khi có nhiều controller giúp audit.

### 8.4. DNS và ADDRESS của Ingress

~~~bash
kubectl -n demo get ingress storefront -o wide
kubectl -n demo describe ingress storefront
~~~

`ADDRESS` có thể chứa IP hoặc hostname do controller báo, hoặc trống khi chưa hội tụ. **ADDRESS trống không luôn đồng nghĩa controller không nhận rule**, và có ADDRESS không bảo đảm DNS đã trỏ đúng hay firewall đã mở listener.

Khi triển khai production:

- DNS A/AAAA/CNAME phù hợp endpoint do controller/LB cung cấp.
- TLS certificate có SAN cho host cần phục vụ.
- Firewall/Security Group cho phép đúng nguồn/port 80/443.
- Nếu có nhiều controller, DNS trỏ tới **đúng class/điểm vào**.
- Phân biệt endpoint public/private, vùng mạng được phép và chiến lược khi LB IP đổi.
- Không tạo public DNS cho hostname lab chỉ để thử một rule.

### 8.5. SNI và Host có thể không khớp

Trong HTTPS thông thường:

~~~text
URL hostname = shop.example.test
TLS SNI      = shop.example.test
HTTP Host    = shop.example.test
~~~

Nếu thử:

~~~bash
# Không dùng làm kiểm tra certificate hostname chuẩn:
# curl -H 'Host: shop.example.test' https://203.0.113.10/api
~~~

thì set HTTP Host **không bảo đảm** TLS SNI dùng `shop.example.test`. Khi test bằng ingress IP mà vẫn muốn kiểm tra certificate/hostname thật, dùng `curl --resolve` theo Mục 10.

### 8.6. Gateway API trong bức tranh chung

**Gateway API** sử dụng các tài nguyên như `GatewayClass`, `Gateway` và `HTTPRoute`, có khả năng diễn đạt listener và route phong phú hơn. Một ví dụ:

~~~text
GatewayClass → controller triển khai dataplane
Gateway      → HTTP/HTTPS listener + hostname + policy
HTTPRoute    → matches hostname/path + filters + backendRefs
~~~

Gateway API có các kiểu path như Exact/PathPrefix theo semantics riêng và route attachment/`ReferenceGrant` cho cross-namespace. **Không sao chép YAML `Ingress.spec.rules` sang `HTTPRoute.spec.rules` rồi kỳ vọng hợp lệ**. Bài này tập trung vào **Ingress v1**; Gateway API là lựa chọn khi mô hình tách quyền/cross-namespace hoặc route phức tạp vượt Ingress.

## 9. Bảng đối chiếu mẫu cho host, path và controller

Giả sử controller đang nhận duy nhất một Ingress với hai host:

~~~text
Host: portal.ingress-lab.test
  Exact  /api     → web-svc
  Prefix /api     → api-svc
  Prefix /        → web-svc

Host: reports.ingress-lab.test
  Prefix /        → reports-svc
~~~

### 9.1. Ma trận kỳ vọng trước khi tạo lab

| Host header | Request path | Service kỳ vọng | Giải thích |
| --- | --- | --- | --- |
| `portal.ingress-lab.test` | `/` | `web-svc` | Root Prefix |
| `portal.ingress-lab.test` | `/about` | `web-svc` | Prefix `/` |
| `portal.ingress-lab.test` | `/api` | **`web-svc`** | Exact `/api` ưu tiên |
| `portal.ingress-lab.test` | `/api/` | `api-svc` | Chỉ Prefix `/api` |
| `portal.ingress-lab.test` | `/api/items/` | `api-svc` | Prefix `/api` |
| `portal.ingress-lab.test` | `/apiary` | `web-svc` | `/api` không khớp toàn thành phần |
| `portal.ingress-lab.test` | `/API` | `web-svc` | Case-sensitive |
| `reports.ingress-lab.test` | `/` | `reports-svc` | Host riêng |
| `reports.ingress-lab.test` | `/api` | `reports-svc` | Không kế thừa rule host portal |
| `unknown.ingress-lab.test` | `/api` | Không có rule lab khớp | Có thể nhận 404/default controller, không khẳng định status cố định |

**Vì sao `Exact /api` lại trả `web-svc` trong lab?** Đó là chủ đích đào tạo để người học thấy hai rule có **cùng path** nhưng khác `pathType` chọn **backend khác**. Trong sản phẩm thật bạn sẽ đặt tên route/Service phù hợp nghiệp vụ, có thể dùng Service riêng cho endpoint Exact.

### 9.2. Route nào thuộc ứng dụng, route nào thuộc controller?

Ngay cả khi Ingress chọn đúng Service, ứng dụng còn phải trả response với path đã nhận. Do vậy lab sẽ chuẩn bị:

- `web-svc` có file `/index.html`, `/api`, `/apiary` và `/API` để thấy routing.
- `api-svc` có file `/api/index.html` và `/api/items/index.html` để thấy nhánh Prefix.
- `reports-svc` có `/index.html` và `/api` để kiểm tra host khác.

Mỗi backend dùng BusyBox HTTP server static files; **không dùng rewrite**. Mỗi response chỉ chứa **tên backend/pod** giả định, không có dữ liệu nhạy cảm.

## 10. Lab: hai hostname, Exact và Prefix trên cùng một Ingress

### 10.1. Điều kiện tiên quyết và giới hạn an toàn

Lab giả định bạn có:

- **Cluster thực hành** và namespace riêng `ingress-routing-lab`, không dùng namespace production/chia sẻ.
- Một **Ingress controller đã được cài và được phép sử dụng**; bài này **không cài mới** controller.
- Một **IngressClass dành cho lab hoặc listener nội bộ** được người quản trị cho phép. Khi dùng controller public, tạo Ingress có thể vô tình xuất hiện trên Internet và phát sinh chi phí LB; **không chạy** nếu chưa được phê duyệt.
- Quyền tạo Deployment, Service, Ingress trong namespace lab và quyền quan sát IngressClass/Endpoints/Pod Events.
- Registry cho phép image `busybox:1.36`, và cluster cho phép Pod không đặc quyền.
- Không có tài nguyên trùng tên thuộc nhóm khác; không dùng host production.
- Không có nhu cầu TLS trong **lab HTTP ban đầu**. Test HTTPS chỉ thực hiện tùy chọn nếu certificate hợp lệ và Secret đã được cấp theo quy trình.

**Nếu cluster không có Ingress controller phù hợp, hoặc IngressClass tạo listener public mà bạn không được phép dùng, hãy dừng phần `kubectl apply`.** Bạn vẫn có thể làm ma trận khớp route, đọc manifest và quan sát một Ingress có sẵn bằng các lệnh chỉ đọc ở Mục 11.

Chúng ta dùng hai host trong miền `.test` dành cho thử nghiệm:

~~~text
portal.ingress-lab.test
reports.ingress-lab.test
~~~

Chúng **không tự có DNS public**. Lab dùng Host header/`--resolve` khi có controller endpoint truy cập được. **Không chỉnh bản ghi DNS thật, không chỉnh /etc/hosts toàn máy và không cấp certificate public cho domain lab này.**

### 10.2. Bước 0 — Kiểm tra class, context và namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get ingressclasses
kubectl get namespaces

# Xem thông tin class đã được platform team chỉ định:
kubectl describe ingressclass TEN_CLASS_DUOC_PHE_DUYET

# Thử quyền thao tác trong namespace lab (nếu namespace đã tồn tại).
kubectl auth can-i create deployments -n ingress-routing-lab
kubectl auth can-i create services -n ingress-routing-lab
kubectl auth can-i create ingresses -n ingress-routing-lab
~~~

Tên `TEN_CLASS_DUOC_PHE_DUYET` phải thay từ output thật. Trong file manifest bên dưới, `ingressClassName: demo-controller` **là tên mẫu hợp lệ về cú pháp nhưng không bảo đảm tồn tại**; hãy thay bằng **class lab đã được phê duyệt** trước khi apply.

Nếu namespace chưa có và bạn được quyền tạo:

~~~bash
kubectl create namespace ingress-routing-lab
~~~

Nếu namespace đã tồn tại nhưng không thuộc sở hữu của bạn, **không xóa hoặc sửa các đối tượng của người khác**. Hãy xin namespace riêng hoặc dùng biến thể chỉ đọc.

### 10.3. Manifest backend web

Lưu toàn bộ tài nguyên từ mục này đến mục 10.7 thành **một file YAML nhiều tài liệu**, chẳng hạn `ingress-routing-lab.yaml`, phân cách bằng `---`. Để file dễ đọc trong bài, chúng được trình bày theo nhóm; khi ghép file, bảo đảm **đúng một tài liệu cho mỗi resource**, không lặp tài nguyên.

Đầu tiên là Deployment `web`; nó tạo vài file chỉ chứa chữ nhận dạng backend và Pod:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: ingress-routing-lab
  labels:
    app: route-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: route-web
  template:
    metadata:
      labels:
        app: route-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'backend=web-root\npod=%s\n' "$POD_NAME" > /www/index.html
              printf 'backend=web-exact-api\npod=%s\n' "$POD_NAME" > /www/api
              printf 'backend=web-apiary\npod=%s\n' "$POD_NAME" > /www/apiary
              printf 'backend=web-uppercase\npod=%s\n' "$POD_NAME" > /www/API
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
~~~

File `/www/api` mô phỏng route **Exact /api**. `/www/apiary` và `/www/API` giúp thử **Prefix không khớp** theo phân đoạn hoặc chữ hoa/thường.

### 10.4. Manifest backend API

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: ingress-routing-lab
  labels:
    app: route-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: route-api
  template:
    metadata:
      labels:
        app: route-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www/api/items
              printf 'backend=api-prefix\npod=%s\n' "$POD_NAME" > /www/index.html
              printf 'backend=api-prefix\npod=%s\n' "$POD_NAME" > /www/api/index.html
              printf 'backend=api-items\npod=%s\n' "$POD_NAME" > /www/api/items/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
~~~

**Vì sao phải tạo thư mục `/www/api`?** Ingress chỉ chuyển request `/api/` hoặc `/api/items/` đến Service; nó không tự strip prefix. Backend BusyBox phải có file tương ứng **đúng path gốc** để trả nội dung phân biệt. Nếu chỉ tạo `/www/index.html`, ingress route đúng vẫn có thể nhận HTTP 404 từ server.

### 10.5. Manifest backend báo cáo

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reports
  namespace: ingress-routing-lab
  labels:
    app: route-reports
spec:
  replicas: 1
  selector:
    matchLabels:
      app: route-reports
  template:
    metadata:
      labels:
        app: route-reports
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'backend=reports-root\npod=%s\n' "$POD_NAME" > /www/index.html
              printf 'backend=reports-api\npod=%s\n' "$POD_NAME" > /www/api
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: webroot
              mountPath: /www
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: webroot
          emptyDir: {}
~~~

### 10.6. Ba Service ClusterIP

Mỗi Deployment có Service riêng để Ingress tham chiếu **Service port 80**, còn container thực nghe **8080**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-svc
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  type: ClusterIP
  selector:
    app: route-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: api-svc
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  type: ClusterIP
  selector:
    app: route-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: reports-svc
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  type: ClusterIP
  selector:
    app: route-reports
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Lưu ý:** field `targetPort: http` trỏ tới tên `containerPort` `http`. Nếu đổi tên port ở Pod mà không đổi Service, backend có thể không được resolve đúng.

### 10.7. Ingress dùng hai hostname và hai pathType

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: route-lab
  namespace: ingress-routing-lab
  labels:
    app: ingress-route-lab
spec:
  ingressClassName: demo-controller
  rules:
    - host: portal.ingress-lab.test
      http:
        paths:
          - path: /api
            pathType: Exact
            backend:
              service:
                name: web-svc
                port:
                  number: 80
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-svc
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-svc
                port:
                  number: 80
    - host: reports.ingress-lab.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: reports-svc
                port:
                  number: 80
~~~

**Trước khi apply:** thay `ingressClassName: demo-controller` bằng tên IngressClass **thực và được phê duyệt**. Nếu không có class an toàn, dừng lab; **đừng xóa `ingressClassName` để cho controller public mặc định bắt rule**.

Ingress này chỉ có HTTP rules, **không có TLS**. Nó không nên dùng cho dịch vụ mang thông tin nhạy cảm hoặc xác thực thật. Các host `.test` không phải public hostname; muốn thử phải gửi **Host header đúng** tới listener lab được cho phép.

### 10.8. Áp dụng và xác minh ba lớp trạng thái

Sau khi đã ghép file YAML và kiểm tra đúng class:

~~~bash
kubectl config current-context
kubectl -n ingress-routing-lab get deployments,services,ingresses

# Chỉ trên namespace lab đã được cấp phép:
kubectl apply -f ingress-routing-lab.yaml

# Ba backend sẵn sàng trước khi thử từ bên ngoài:
kubectl -n ingress-routing-lab rollout status deployment/web --timeout=180s
kubectl -n ingress-routing-lab rollout status deployment/api --timeout=180s
kubectl -n ingress-routing-lab rollout status deployment/reports --timeout=180s

# Xem đủ ba lớp: workload, Service endpoint, Ingress/controller status.
kubectl -n ingress-routing-lab get pods -o wide
kubectl -n ingress-routing-lab get services -o wide
kubectl -n ingress-routing-lab get endpointslices
kubectl -n ingress-routing-lab get ingress route-lab -o wide
kubectl -n ingress-routing-lab describe ingress route-lab
~~~

**Kỳ vọng nội bộ:** ba Deployment có Pod Ready, mỗi Service có endpoint phù hợp. **Không bắt buộc Ingress ADDRESS xuất hiện ngay**; controller có thể dùng LoadBalancer khác hoặc cập nhật status chậm. Nếu không có controller nhận class, Ingress có thể vẫn nằm trong API mà không có đường HTTP để kiểm thử.

Nếu namespace có RBAC hạn chế xem EndpointSlice, hãy nhờ owner kiểm tra; **không tự cấp cluster-admin** chỉ vì một câu lệnh trả Forbidden.

### 10.9. Thử từ máy có quyền truy cập ingress listener

Trước hết, xác định địa chỉ ingress endpoint do quản trị viên cấp: có thể là **IP private**, **IP public lab** hoặc **hostname của load balancer**. Không dùng `ClusterIP` của `web-svc` làm thay thế cho ingress controller endpoint, vì ClusterIP chỉ kiểm tra Service backend chứ không kiểm tra host/path Ingress.

Nếu có **IP của listener HTTP** và bạn được phép truy cập:

~~~bash
# Dùng IP THỰC của ingress listener lab, không dùng địa chỉ minh họa.
INGRESS_IP="192.0.2.25"

# Client kết nối bằng IP nhưng đặt Host tương ứng.
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/api"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/api/"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/api/items/"
curl -i -H 'Host: portal.ingress-lab.test' "http://$INGRESS_IP/apiary"
curl -i -H 'Host: reports.ingress-lab.test' "http://$INGRESS_IP/"
curl -i -H 'Host: reports.ingress-lab.test' "http://$INGRESS_IP/api"
~~~

`192.0.2.25` là **địa chỉ tài liệu**, **không phải IP chạy được của lab**. Thay bằng endpoint thực được cấp phép. Với PowerShell, ví dụ trên giả định cách xử lý biến của shell phù hợp; nếu `curl` là alias của công cụ khác, dùng executable `curl.exe` hoặc cú pháp tương đương để đảm bảo header được gửi như mong muốn.

Kết quả ứng dụng mẫu khi controller **không tự rewrite hay redirect**:

~~~text
portal.ingress-lab.test /          → backend=web-root
portal.ingress-lab.test /api       → backend=web-exact-api
portal.ingress-lab.test /api/      → backend=api-prefix
portal.ingress-lab.test /api/items/→ backend=api-items
portal.ingress-lab.test /apiary    → backend=web-apiary
portal.ingress-lab.test /API       → backend=web-uppercase
reports.ingress-lab.test /        → backend=reports-root
reports.ingress-lab.test /api      → backend=reports-api
~~~

Nếu `curl` hiện HTTP 301/302 vì controller có policy redirect, hãy xem `Location`, listener và rule TLS. **Không tự bật `-L` ngay khi đang muốn kiểm tra chính xác response của một path**, vì follow redirect có thể thay URL/Host và che mất bước đang điều tra.

### 10.10. Dùng `--resolve` để không chỉnh DNS máy

Với một ingress IP thực và HTTP:

~~~bash
# Chỉ dùng IP listener lab đã được phê duyệt.
INGRESS_IP="192.0.2.25"
curl --resolve "portal.ingress-lab.test:80:$INGRESS_IP" \
  -i http://portal.ingress-lab.test/api

curl --resolve "reports.ingress-lab.test:80:$INGRESS_IP" \
  -i http://reports.ingress-lab.test/
~~~

`--resolve` buộc `curl` kết nối tới IP chỉ định **cho hostname/port đó**, trong khi URL giữ hostname để gửi HTTP Host và, nếu dùng HTTPS, TLS SNI/hostname validation đúng như test. Nó phù hợp hơn sửa DNS public chỉ để kiểm thử.

**Cảnh báo proxy:** nếu máy client có `HTTP_PROXY`/`HTTPS_PROXY`, request có thể đi qua proxy thay vì kết nối trực tiếp như bạn tưởng. Xác minh network path, `NO_PROXY` và chính sách tổ chức. Không bỏ proxy bắt buộc hoặc chọc thủng firewall chỉ để làm lab.

Nếu ingress endpoint là **DNS hostname của LB** thay vì IP, `curl --connect-to` có thể giúp chỉ định điểm kết nối:

~~~bash
# Thay lb-lab.example.net bằng hostname thực của listener được phép.
curl --connect-to portal.ingress-lab.test:80:lb-lab.example.net:80 \
  -i http://portal.ingress-lab.test/api
~~~

`--connect-to` đổi nơi kết nối, còn hostname trong URL vẫn là `portal.ingress-lab.test`. Chỉ chạy khi hostname LB từ tài liệu vận hành được tổ chức cho phép.

### 10.11. Kiểm thử hostname không khớp

~~~bash
INGRESS_IP="192.0.2.25"
curl -i -H 'Host: unknown.ingress-lab.test' "http://$INGRESS_IP/api"
~~~

Vì lab không có hostless rule hoặc `defaultBackend` của chính Ingress, request này **không khớp rule lab**. Controller có thể trả 404, trả default backend của controller hoặc phục vụ host khác cùng listener. Đừng khẳng định status code cố định; điều cần xác minh là request **không được route sai vào `api-svc` do rule `portal.ingress-lab.test`**.

### 10.12. TLS test chỉ khi có certificate hợp lệ

Nếu platform team đã cấp **HTTPS listener** và certificate hợp lệ với hostname được phép, có thể thử:

~~~bash
# Dùng HTTPS với hostname mà certificate thật sự bảo vệ.
# Thay HOST, IP, PATH theo môi trường lab có TLS đã được phê duyệt.
curl --resolve "HOST:443:IP" -i "https://HOST/PATH"
~~~

Đây là **cú pháp mẫu**, không phải command có thể chạy nguyên văn. Không dùng `-k`/`--insecure` như cách mặc định để làm test pass. Nếu certificate không hợp `.test`, hãy dùng hostname lab nội bộ do platform team cấp chứng chỉ phù hợp, hoặc **bỏ qua HTTPS lab** và chỉ học mô hình TLS ở Mục 8.

### 10.13. Nếu chưa có quyền tạo Ingress thì học thế nào?

Biến thể **chỉ đọc**:

~~~bash
kubectl config current-context
kubectl get ingressclasses
kubectl get ingress -A

# Chỉ chọn một Ingress mà bạn được phép xem.
kubectl -n TEN_NAMESPACE get ingress TEN_INGRESS -o yaml
kubectl -n TEN_NAMESPACE describe ingress TEN_INGRESS
kubectl -n TEN_NAMESPACE get services
kubectl -n TEN_NAMESPACE get endpointslices
~~~

Ghi lại **host, path, pathType, Service port, class, status ADDRESS**. Tự tính ma trận request theo spec; không gửi request đến endpoint nội bộ/production nếu chưa được cho phép. **Đọc Ingress YAML không cần đọc TLS Secret.data**.

### 10.14. Dọn lab đúng phạm vi

~~~bash
kubectl config current-context
kubectl -n ingress-routing-lab get ingress,services,deployments

# Chỉ xóa những đối tượng đã tạo trong file lab.
kubectl delete -f ingress-routing-lab.yaml

# Xác minh không còn tài nguyên lab.
kubectl -n ingress-routing-lab get ingress,services,deployments,pods
~~~

Nếu namespace thuộc riêng bạn và đã xác minh không còn tài nguyên khác, có thể cân nhắc xóa namespace theo runbook; **không xóa namespace chia sẻ**. Nếu controller tạo cloud load balancer theo Ingress/Service của bạn, hãy xác minh tài nguyên cloud được giải phóng theo quy trình, tránh chi phí tồn dư. Không xóa/restart controller dùng chung hoặc IngressClass để dọn lab.

## 11. Runbook chẩn đoán Ingress theo từng lớp

Khi client báo "Ingress không chạy", **không sửa `pathType` ngay**. Trước hết phải xác định request bị lỗi ở DNS, listener, TLS, host/path match, Service endpoint hay ứng dụng.

### 11.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Client không truy cập được URL"] --> B{"DNS hostname tới đúng ingress endpoint?"}
    B -->|Không| C["DNS, CNAME/A/AAAA, LB address, TTL"]
    B -->|Có| D{"TCP/HTTPS listener truy cập được?"}
    D -->|Không| E["LB health, firewall, SG, route, ingress controller"]
    D -->|Có| F{"TLS handshake/certificate đúng?"}
    F -->|Không| G["SNI, SAN, TLS Secret, expiry, trust, clock"]
    F -->|Có hoặc HTTP| H{"Host và path match Ingress?"}
    H -->|Không| I["Host header, wildcard, Exact/Prefix, class/default"]
    H -->|Có| J{"Service name/port hợp lệ?"}
    J -->|Không| K["Ingress backend service namespace/port"]
    J -->|Có| L{"EndpointSlice có backend Ready?"}
    L -->|Không| M["Service selector, Pod labels, readiness, targetPort"]
    L -->|Có| N{"Backend trả status mong đợi?"}
    N -->|Không| O["App route, rewrite, policy, protocol, auth, logs"]
    N -->|Có| P["Route hoạt động; giám sát latency và SLO"]
~~~

### 11.2. Bước 1 — Xác nhận context, namespace, class

~~~bash
kubectl config current-context
kubectl get ingressclasses
kubectl -n ingress-routing-lab get ingress route-lab -o wide
kubectl -n ingress-routing-lab describe ingress route-lab
~~~

Kiểm tra:

- `spec.ingressClassName` trỏ tới IngressClass có thật và đúng **controller public/internal** đã cấp phép chưa?
- Controller có được phép quan sát namespace này không?
- Ingress có Events/conditions/thông báo lỗi từ controller không?
- `status.loadBalancer.ingress[]` báo địa chỉ nào, và DNS hiện đang trỏ về đâu?
- Người dùng có đang thử nhầm cluster, môi trường hoặc host không?

**Lệnh get Ingress thành công không chứng minh controller đã áp rule.** Nếu class không được phục vụ, phải xử lý quyền/controller theo platform team; không tự đổi sang class production có thể public để tìm đường vào.

### 11.3. Bước 2 — Xem rule host/path thực tế

~~~bash
kubectl -n ingress-routing-lab get ingress route-lab -o yaml
kubectl -n ingress-routing-lab describe ingress route-lab
~~~

Đối chiếu đúng:

~~~text
spec.rules[].host
spec.rules[].http.paths[].path
spec.rules[].http.paths[].pathType
spec.rules[].http.paths[].backend.service.name
spec.rules[].http.paths[].backend.service.port.number/name
spec.defaultBackend
spec.tls[].hosts
spec.tls[].secretName
~~~

Lấy **Host header** và **path thực mà client gửi**, không chỉ URL đã xuất hiện trong log frontend. Reverse proxy trước Ingress có thể thay Host hoặc prefix; một số HTTP client follow redirect khiến path cuối khác path ban đầu.

### 11.4. Bước 3 — Kiểm tra Service và EndpointSlice

~~~bash
kubectl -n ingress-routing-lab get services -o wide
kubectl -n ingress-routing-lab describe service api-svc
kubectl -n ingress-routing-lab get pods -l app=route-api -o wide
kubectl -n ingress-routing-lab get endpointslices \
  -l kubernetes.io/service-name=api-svc
~~~

Nếu Ingress backend `service.port.number: 80`:

- Service phải khai báo `port: 80`.
- `targetPort` phải trỏ đúng ứng dụng, ví dụ `8080` hoặc tên port `http`.
- Pod labels phải khớp `Service.spec.selector`.
- Pod cần Ready theo policy/EndpointSlice semantics để nhận traffic bình thường.
- NetworkPolicy, CNI và controller upstream connection vẫn phải cho phép.

### 11.5. Bước 4 — Chứng minh backend có tự phục vụ được không

Một cách kiểm tra an toàn trong cluster lab là **port-forward Service**, vì nó không phụ thuộc Ingress host/path:

~~~bash
# Chạy ở terminal riêng, trong namespace lab, chỉ Service của bạn.
kubectl -n ingress-routing-lab port-forward service/api-svc 18080:80
~~~

Từ terminal thứ hai:

~~~bash
curl -i http://127.0.0.1:18080/api/
curl -i http://127.0.0.1:18080/api/items/
~~~

Nếu port-forward hoạt động nhưng Ingress thất bại, backend/Service **có khả năng hoạt động ở đường thử port-forward**, nên tập trung vào Ingress listener, route, controller/NetworkPolicy. **Port-forward không chứng minh mạng controller → backend qua dataplane thật** vì cơ chế tunnel/port-forward có đường đi riêng; đây chỉ là một bước thu hẹp giả thuyết.

Nếu port-forward cũng lỗi, đọc Pod logs/Events, listener, Service selectors, port mapping và ứng dụng.

**Không dùng port-forward như điểm truy cập production lâu dài.** Đây là công cụ chẩn đoán có quyền, phụ thuộc phiên làm việc của người dùng.

### 11.6. Bước 5 — Phân biệt controller 404 và backend 404

HTTP 404 có ít nhất hai nguyên nhân lớn:

1. **Controller không tìm được host/path route** và trả fallback/default 404.
2. **Controller đã route tới backend**, nhưng ứng dụng không có URL đó và trả 404.

Cách phân biệt:

- Gửi request với Host đúng và Host sai; xem status/headers/body có khác không.
- Kiểm tra logs/metrics của ingress controller nếu được phép: upstream Service/endpoint, route name, status, request ID.
- Kiểm tra logs của Pod backend: request có đến và path ứng dụng nhận là gì?
- Thử trực tiếp Service qua `port-forward` với cùng path và so sánh.
- Kiểm tra rewrite/redirect annotations và version controller.

**Chỉ đổi `Prefix` thành `ImplementationSpecific` vì gặp 404 là sai phương pháp**: có thể là lỗi app route hoặc class/hostname.

### 11.7. Bước 6 — Phân biệt lỗi 502, 503 và 504

Không có mapping status cố định chung cho mọi controller, nhưng các nhóm dấu hiệu phổ biến:

| Status | Khả năng thường gặp | Cần chứng minh |
| --- | --- | --- |
| **502 Bad Gateway** | Controller không proxy được response hợp lệ từ upstream, lỗi connect/reset/protocol | Backend listener, targetPort, HTTP/HTTPS upstream, NetworkPolicy, logs |
| **503 Service Unavailable** | Không có endpoint healthy, backend unavailable hoặc controller chưa cấu hình route hợp lệ | Service selector, EndpointSlice, readiness, controller errors |
| **504 Gateway Timeout** | Upstream chậm hoặc timeout theo chính sách proxy | Request duration, backend load, network loss, app timeouts |
| **404 Not Found** | Route không match hoặc app route không tồn tại | Host/path match, default backend vs app logs |
| **301/302/307/308** | Controller hoặc app redirect | `Location`, redirect chain, HTTP→HTTPS, slash policy |
| **401/403** | Authn/authz từ app, WAF hoặc ingress auth plugin | Access policy, identity, redacted logs, request ID |
| **429** | Rate limiting/quota từ controller hoặc app | Rate rule, request pattern, backend quota |

**Không kết luận chỉ từ HTTP code**; xác định **thành phần nào sinh response** bằng access logs, correlation ID và headers không nhạy cảm.

### 11.8. Bước 7 — Chẩn đoán wildcard, TLS và HTTP Host

Với hostname có dấu sao:

~~~yaml
host: "*.team.example.test"
~~~

tránh nhầm:

- `a.team.example.test` có thể khớp.
- `team.example.test` không khớp.
- `a.b.team.example.test` không khớp.
- DNS wildcard record và TLS wildcard certificate là **các cấu hình khác nhau** với Ingress wildcard rule.

Nếu HTTP hoạt động nhưng HTTPS fail, xem SNI/SAN/certificate trước khi đụng `pathType`. Nếu `curl -H Host https://IP/...` fail certificate, thử lại đúng hostname bằng `--resolve` khi có certificate hợp lệ.

### 11.9. Bước 8 — Chẩn đoán path normalization và rewrite

Một ứng dụng chỉ lỗi:

~~~text
/api        → 200
/api/       → 404
/api/orders → 200
/API        → 404
~~~

Phân loại:

- `Exact /api` không khớp `/api/`.
- `Prefix /api` có thể route tới backend khác với Exact `/api`.
- `/API` khác `/api` theo quy tắc chuẩn.
- Sau route, backend vẫn có thể trả 404 cho path không hỗ trợ.
- Controller rewrite/redirect hoặc normalize URLs có thể ảnh hưởng kết quả.

Ghi ma trận host/path/status/body/backend, đừng chỉ chụp một request rồi suy ra nguyên nhân cho tất cả.

### 11.10. Bước 9 — NetworkPolicy và chặn lưu lượng nội bộ

Ingress controller có thể chạy ở namespace riêng với Pod/backend khác namespace. Nếu namespace backend có **NetworkPolicy ingress isolation**, một policy chỉ cho traffic từ cùng namespace có thể **chặn kết nối controller → backend**.

Cần xét:

- Pod selector/namespace selector của NetworkPolicy.
- Ingress policy tại backend Pod, egress policy tại controller nếu áp dụng.
- CNI có hỗ trợ enforcement không?
- Traffic đang đi qua Pod IP hay Service VIP, thứ tự NAT/enforcement tùy CNI.
- Global/CNI-specific policies, service mesh/WAF nếu có.

Không gỡ toàn bộ NetworkPolicy để "chữa 502". Hãy tạo rule tối thiểu theo danh tính/namespace/port thực sau khi có bằng chứng và được phê duyệt.

## 12. Những lỗi cấu hình rất thường gặp

| Triệu chứng | Khả năng sai | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Ingress có YAML, không nhận request | Thiếu controller/class không được watch | `kubectl get ingressclasses`, describe Ingress, controller status |
| `ADDRESS` trống | LB chưa provision, controller không cập nhật status | Events, controller, cloud LB status; không kết luận bằng ADDRESS một mình |
| DNS đúng nhưng TCP timeout | LB/listener/firewall/route | DNS A/CNAME, IP, SG/NACL, listener health |
| HTTP Host IP khác Host rule | Thiếu `Host` header hoặc sai DNS | `curl -H 'Host: ...'`, request logs |
| HTTPS hostname fail | SNI/SAN/TLS Secret/cert hết hạn | Certificate chain, host, secret metadata |
| `/api` vào backend khác `/api/` | `Exact /api` thắng `Prefix /api` | Ingress pathType và thứ tự ưu tiên |
| `/apix` không vào Prefix `/api` | Prefix theo thành phần, không phải startsWith | Ma trận path matching |
| `/api/orders` vào backend nhưng 404 | App không hiểu path gốc, cần rewrite rõ | Backend route/logs, controller config |
| `ImplementationSpecific` khác giữa dev/prod | Hai controller/version khác nhau | IngressClass và tài liệu implementation |
| Ingress backend port 8080 nhưng Service port 80 | Nhầm Service port với containerPort | Service `spec.ports`, Ingress backend port |
| Service selector sai | Không EndpointSlice backend | Pod labels, Service selector, EndpointSlice |
| Pod Running nhưng endpoint không Ready | Readiness probe fail | Pod conditions, logs/Events |
| Một controller trả 503, controller khác 404 | Khác dataplane/default backend/health status | Controller logs, healthcheck, route config |
| Hai Ingress trùng host/path | Conflict/merge implementation-specific | Events/controller logs, ownership policy |
| Host wildcard không khớp apex | `*.team` không khớp `team` | Host matrix, DNS/TLS riêng |
| URL encoded/double slash có hành vi khác | Decode/normalize/rewrite khác nhau | Integration/security tests với controller thực |
| Redirect tới HTTP hoặc sai Host | Proxy headers/`X-Forwarded-*`, app base URL | Redirect Location, TLS terminate, trusted proxy config |
| Client nhận 403 từ WAF/auth | Rule bảo mật hoặc app auth | Log có redaction, request ID, policy |
| Controller không tới backend | NetworkPolicy/CNI, protocol upstream, port | Controller-to-Pod flow, EndpointSlice, upstream logs |
| Xóa Ingress nhưng endpoint cloud còn | Controller/cloud cleanup chưa xong | LB inventory, resource owner, cloud billing |

### 12.1. Không hard-code path bằng quy tắc quá rộng

~~~yaml
- path: /
  pathType: Prefix
~~~

là catch-all trong phạm vi host đã khớp. Nếu app có nhiều Service, route này thường là fallback cuối cùng theo matching, không phải nơi mọi request bắt buộc phải đến. **Một rule `/` có thể vô tình expose path mới** của backend nếu backend không kiểm soát auth.

### 12.2. Không dùng regex dưới `Prefix` chỉ vì quen với NGINX

~~~yaml
# Không giả định chuỗi này là regex trong Ingress Prefix chuẩn:
- path: /api/(.*)
  pathType: Prefix
~~~

Với Ingress API `Prefix`, `(.*)` không có nghĩa regex wildcard portable. Nếu controller hỗ trợ regex qua `ImplementationSpecific`/annotation, cần tài liệu đúng controller, review security và test case tương ứng.

### 12.3. Không nhầm dấu / cuối với rewrite

`/api` và `/api/` là **request path khác nhau** trong Exact matching. Một server có thể redirect thư mục `/api` thành `/api/`, nhưng redirect đó do **backend/controller behavior**, không thể dùng làm định nghĩa pathType chung. Khi test, theo dõi `Location` thay vì tự động follow.

### 12.4. Không giả định Host wildcard certificate là quyền truy cập

TLS wildcard certificate chỉ chứng minh server có key/certificate phù hợp hostname theo TLS. Nó **không phân quyền người gọi** và không ngăn client đã kết nối dùng hostname hợp lệ để vào route. Với admin/API nhạy cảm, dùng authentication/authorization, NetworkPolicy/WAF và identity controls riêng.

## 13. Thiết kế production: hostname, route ownership, TLS và GitOps

### 13.1. Có kế hoạch đặt tên domain và owner

Ví dụ tổ chức có:

~~~text
www.example.com           → web-svc
api.example.com           → api-svc
admin.internal.example    → admin-svc (chỉ internal ingress)
~~~

và có thể thêm path dưới cùng host:

~~~text
www.example.com/          → web-svc
www.example.com/api       → api-svc
www.example.com/healthz   → health-svc (Exact)
~~~

Cần xác định:

- Ai có quyền khai báo/đổi host này?
- Host là public, private hay internal-only?
- Controller/IngressClass nào được dùng?
- TLS certificate và DNS do ai sở hữu?
- Backend namespace nào hợp lệ? Có cần dùng Gateway API cross-namespace?
- Ai kiểm tra route conflict và thay đổi authorization khi đổi Service?

**Ingress là một phần của bề mặt public attack surface** nếu listener public. Một route sai có thể expose API vốn chỉ dành cho internal dù Service backend vẫn là ClusterIP.

### 13.2. Đặt `pathType` tường minh

Trong `networking.k8s.io/v1`, pathType là một trường quan trọng cần định nghĩa rõ khi khai báo. Đừng dựa vào default của chart/controller hoặc schema cũ.

Khuyến nghị:

| Nhu cầu | Cách khai báo | Vì sao |
| --- | --- | --- |
| Chỉ đúng `/healthz` | `Exact /healthz` | Không nhận thêm subpath ngoài ý định |
| Tất cả `/api/...` | `Prefix /api` | Khớp phân đoạn, không ăn `/apix` |
| Root website cùng các path khác | `Prefix /` | Fallback catch-all theo host |
| Chỉ dùng một controller regex đặc biệt | `ImplementationSpecific` + config được kiểm thử | Cần portability waiver và test |
| Toàn bộ admin branch | `Prefix /admin` + backend auth | Không bỏ sót `/admin/users` |

Không nên đổi hết sang `ImplementationSpecific` để "khắc phục" sự khác biệt mà không hiểu.

### 13.3. Quy trình rollout có kiểm soát

1. Review thay đổi host/path/service, đặc biệt path chuyển từ internal sang public.
2. Validate schema Ingress, IngressClass tồn tại, Service port/namespace và backend readiness.
3. Kiểm tra route conflict với Ingress khác cùng controller.
4. Kiểm tra DNS/TLS certificate và listener trước khi chuyển traffic.
5. Dùng environment/canary được phép để test ma trận host/path.
6. Triển khai qua Helm/Kustomize/GitOps **theo nguồn sự thật** và review.
7. Quan sát controller config sync, 404/5xx theo host/path, TLS handshakes, upstream health.
8. Chuẩn bị rollback route, DNS và certificate nếu có thay đổi cùng lúc.

Sửa `kubectl edit ingress` trực tiếp trên resource do GitOps quản lý có thể bị reconcile về bản cũ. Đừng lặp sửa tay khi automation đang sở hữu trường.

### 13.4. An toàn khi gỡ route

Xóa path từ Ingress có thể:

- Khiến request rơi vào `Prefix /` của host và đi tới **backend khác**.
- Khiến request đi vào controller default backend.
- Làm ngừng một callback OAuth/payment còn phụ thuộc URL cũ.
- Không tự xóa Service, Deployment hoặc data của backend.
- Gặp độ trễ đồng bộ/controller/TTL DNS trong quá trình chuyển.

Trước khi gỡ, cần biết **route fallback** hiện tại, metric request còn sử dụng URL, consumer của API và kế hoạch thông báo deprecation.

### 13.5. Observability theo từng hop

| Lớp | Telemetry nên có | Giá trị |
| --- | --- | --- |
| DNS | Response/TTL/lookup errors | Tên host có tới đúng LB? |
| Listener/LB | TCP accepts, TLS errors, health | Client có vào controller? |
| Controller | Host/path matched, route ID, status, upstream | Rule nào đang thực thi? |
| Service | EndpointSlice/backend readiness | Có endpoint phục vụ không? |
| Pod app | Request ID, route, latency, error code | App có xử lý đúng path? |
| Security | WAF/auth rejections, policy/ratelimit | Có truy cập trái phép hoặc chặn nhầm? |

Không log toàn bộ `Authorization`, cookies, query chứa token hoặc request body nhạy cảm. Khi có HTTPS, TLS private key phải nằm trong Secret/secret manager, không xuất ra support bundle.

### 13.6. Độ sẵn sàng và quy mô

Ingress controller/gateway có thể thành bottleneck nếu:

- Traffic tăng theo HPA nhưng controller replicas/CPU/connection capacity không tăng tương ứng.
- Một LoadBalancer listener/zone bị lỗi.
- Backend readiness chưa ổn sau RollingUpdate, làm endpoint churn.
- Certificate renewal lỗi hoặc DNS trỏ sang LB cũ.
- Rate limiting/WAF cấu hình sai gây 429/403 trên nhiều host.

Vì vậy autoscaling Deployment backend **không tự đồng nghĩa** khả năng ingress mở rộng. Cần theo dõi controller, LB, Service và ứng dụng như các lớp riêng.

## 14. Case study: `/api` đúng nhưng `/api/orders` đi sai backend

### 14.1. Tình huống

Nhóm vận hành một host `shop.example.com`:

~~~text
/                  → web-svc
/api               → api-svc
/api/admin         → admin-svc
~~~

Một kỹ sư khai báo cả `/api` và `/api/admin` với `pathType: Exact` vì nghĩ "Exact thì chính xác và an toàn hơn".

Triệu chứng:

~~~text
GET /api          → 200 từ api-svc
GET /api/orders   → 200 hoặc 404 từ web-svc (vì fallback /)
GET /api/admin    → từ admin-svc
GET /api/admin/users → từ web-svc hoặc API khác
~~~

### 14.2. Nguyên nhân gốc

`Exact /api` **không khớp** `/api/orders`. `Exact /api/admin` **không khớp** `/api/admin/users`. Nếu Ingress còn `Prefix /`, mọi path còn lại có thể bị đưa về `web-svc`. Trong ví dụ này không phải scheduler/Pod IP sai; lỗi ở semantics của path matching.

### 14.3. Sửa có kiểm soát

Nếu mục tiêu là **mọi đường dẫn dưới API** vào `api-svc` và nhánh admin vào `admin-svc`:

~~~yaml
rules:
  - host: shop.example.com
    http:
      paths:
        - path: /api/admin
          pathType: Prefix
          backend:
            service:
              name: admin-svc
              port:
                number: 80
        - path: /api
          pathType: Prefix
          backend:
            service:
              name: api-svc
              port:
                number: 80
        - path: /
          pathType: Prefix
          backend:
            service:
              name: web-svc
              port:
                number: 80
~~~

**Kỳ vọng:**

- `/api/orders` → `api-svc`.
- `/api/admin/users` → `admin-svc` do prefix dài hơn.
- `/apiary` → `web-svc`, không ăn nhầm prefix `/api`.
- `/api/administrator` → `api-svc`, vì `administrator` không phải thành phần `admin`.

**Vẫn phải kiểm soát quyền admin ở backend**. Bất kể định tuyến có bảo vệ nhánh admin đến Service riêng, client có thể thao tác URL ngoài ý định; không dùng routing thay authentication.

### 14.4. Đừng bỏ qua rewrite và app route

Sau khi sửa Ingress, nếu `api-svc` chỉ hiểu `/orders` thay vì `/api/orders`, backend vẫn có thể trả 404. Điều tra có hai lớp độc lập:

1. **Ingress chọn đúng Service chưa?** Dùng access logs và ma trận host/path.
2. **Backend hiểu path được gửi chưa?** Dùng app logs và direct Service test.

Nếu cần rewrite, thực hiện bằng tính năng controller được hỗ trợ, test URL encoding/redirect/cookie/OAuth và xem xét lựa chọn thay đổi route ứng dụng cho nhất quán.

### 14.5. Điều kiện hoàn thành

Một thay đổi route an toàn không dừng ở `kubectl apply` thành công:

- IngressClass/controller nhận cấu hình.
- DNS/TLS đúng cho hostname.
- Ma trận path trả về backend dự kiến, gồm slash/case/nhánh con.
- Service có endpoint Ready và app route trả response đúng.
- Auth/WAF/NetworkPolicy được giữ.
- Tỷ lệ 4xx/5xx, latency và request volume không tăng bất thường sau rollout.

## 15. Những ngộ nhận cần sửa

**"Ingress YAML tự mở website public."** Sai. Cần controller, listener/LB/DNS, route và quyền/chính sách cụ thể.

**"Kubernetes có một Ingress controller mặc định ở mọi cluster."** Sai. Không có cam kết mọi cluster đã cài controller.

**"`IngressClass` giống namespace."** Sai. IngressClass là cluster-scoped, Ingress là namespaced.

**"Ingress backend port là Pod containerPort."** Sai. Nó tham chiếu Service port name/number.

**"Host nhập cả `https://` hoặc `/api`."** Sai. Host chỉ biểu diễn tên DNS; path nằm trường riêng.

**"`Prefix /api` khớp `/apiary`."** Sai theo Ingress Prefix chuẩn: không khớp thành phần đường dẫn.

**"`Exact /api` cũng khớp `/api/`."** Sai. Dấu slash cuối làm path khác.

**"`ImplementationSpecific` luôn hỗ trợ regex."** Sai. Do controller quyết định.

**"Rule đầu YAML luôn thắng rule phía sau."** Sai. Ưu tiên chuẩn xét longest matching path và Exact trước Prefix khi cùng độ dài.

**"Wildcard `*.example.com` cũng khớp `example.com`."** Sai. Wildcard đại diện đúng một nhãn bên trái.

**"DNS có record là Ingress hoạt động."** Sai. Listener/TLS/Host/path/backend còn có thể lỗi.

**"Cần tạo Service LoadBalancer cho từng path Ingress."** Sai. Một Ingress controller có thể chọn nhiều Service ClusterIP qua host/path.

**"Có `tls` là mọi controller đều redirect HTTP thành HTTPS."** Sai. Redirect phụ thuộc triển khai/config.

**"HTTPS từ client nghĩa là đoạn controller→Pod tự có TLS."** Sai. Cần cấu hình upstream riêng khi muốn encryption end-to-end.

**"Ingress `/api` tự rewrite thành `/`."** Sai. Định tuyến không mặc nhiên sửa URL.

**"Ingress route tới backend Ready tức là nghiệp vụ luôn khỏe."** Sai. App có thể trả 401/404/500 hoặc không có route đó.

**"Path routing đủ bảo vệ admin API."** Sai. Phải xác thực, phân quyền và kiểm tra path normalization.

**"Cứ đổi từ Exact sang ImplementationSpecific nếu có 404."** Sai. Có thể là lỗi DNS, controller, Service hoặc application route.

## 16. Bài tập tự kiểm tra và đáp án gợi ý

### Bài tập 1 — Xác định lớp của Ingress

Bạn tạo `kind: Ingress` thành công, nhưng cluster không có Ingress controller. Có thể nói website đã được expose không?

**Gợi ý đáp án:** Không. API lưu đối tượng nhưng cần controller/IngressClass, listener/LB, DNS và firewall hợp lệ để nhận request. Trước khi sửa path, kiểm tra `kubectl get ingressclasses` và trạng thái controller.

### Bài tập 2 — Host khác đường dẫn

Client gửi:

~~~http
GET /api/orders?limit=5 HTTP/1.1
Host: shop.example.test
~~~

Trong Ingress, `host` nên khai báo giá trị nào và `path` nên chứa gì?

**Gợi ý đáp án:** Host là `shop.example.test`, path là `/api` hoặc `/api/orders` tùy ý định route. Không đưa `?limit=5` vào path match; query string không thuộc quy tắc chuẩn.

### Bài tập 3 — Exact và dấu slash cuối

Rule `Exact /api`. Request `/api/` và `/api?x=1` có khớp không?

**Gợi ý đáp án:** `/api/` **không** khớp, còn `/api?x=1` **có** khớp vì path vẫn là `/api`.

### Bài tập 4 — Prefix theo segment

Rule `Prefix /api`. Trong các path `/api`, `/api/`, `/api/items`, `/apiary`, `/apis` và `/API`, path nào khớp?

**Gợi ý đáp án:** `/api`, `/api/`, `/api/items` khớp; `/apiary`, `/apis` và `/API` không khớp.

### Bài tập 5 — Longest path

Ingress cùng host:

~~~yaml
paths:
  - path: /
    pathType: Prefix
    backend:
      service: {name: web-svc, port: {number: 80}}
  - path: /api
    pathType: Prefix
    backend:
      service: {name: api-svc, port: {number: 80}}
  - path: /api/admin
    pathType: Prefix
    backend:
      service: {name: admin-svc, port: {number: 80}}
~~~

Request `/api/admin/users` chọn Service nào?

**Gợi ý đáp án:** `admin-svc` vì `Prefix /api/admin` là matching path dài nhất. `/api/administrator` không đi theo prefix `/api/admin` vì component khác, nên tới `api-svc`.

### Bài tập 6 — Exact thắng Prefix bằng độ dài

Cùng host có `Exact /api` → `exact-svc` và `Prefix /api` → `api-svc`. Request `/api` và `/api/orders` chọn Service nào?

**Gợi ý đáp án:** `/api` → `exact-svc`; `/api/orders` → `api-svc`.

### Bài tập 7 — Thứ tự YAML

Một kỹ sư đưa `Prefix /` lên đầu danh sách `paths[]` và cho rằng mọi request sẽ tới web vì "first match wins". Có đúng không?

**Gợi ý đáp án:** Không. Ingress API ưu tiên matching path dài hơn, rồi Exact trước Prefix nếu độ dài bằng nhau; không coi thứ tự YAML là luật ưu tiên tổng quát.

### Bài tập 8 — Wildcard hostname

Với `host: "*.team.example.test"`, ba hostname `a.team.example.test`, `team.example.test` và `a.b.team.example.test` khớp thế nào?

**Gợi ý đáp án:** Chỉ `a.team.example.test` khớp. Wildcard đại diện một nhãn bên trái, không khớp apex hoặc hai cấp nhãn.

### Bài tập 9 — Hostless rule

Ingress có HTTP rule `Prefix /` nhưng không có `host`. Có nên dùng nó trong cluster chia sẻ để "chỉ route app của tôi" không?

**Gợi ý đáp án:** Cẩn trọng: hostless rule không hạn chế theo Host. Nó có thể nhận request tới nhiều tên/địa chỉ tùy controller và các rule cùng listener. Dùng hostname cụ thể và ownership rõ khi cần tách website.

### Bài tập 10 — Container port và Service port

Pod listen `8080`, Service định nghĩa `port: 80, targetPort: 8080`. Ingress backend nên chọn `number: 80` hay `8080`?

**Gợi ý đáp án:** `number: 80`, vì Ingress backend tham chiếu Service port; Service sau đó chuyển tới targetPort 8080.

### Bài tập 11 — Cross-namespace

Ingress ở `namespace=frontend` muốn dùng Service `orders-api` ở `namespace=backend`. Có thể đặt `backend.service.namespace: backend` trong Ingress v1 không?

**Gợi ý đáp án:** Không theo Ingress API chuẩn. Backend Service thường phải cùng namespace với Ingress. Nên xem Gateway API với cấu hình `HTTPRoute`/`ReferenceGrant` và chính sách cho phép, hoặc thiết kế lại phạm vi.

### Bài tập 12 — Rewrite

Ingress `Prefix /api` chuyển tới `api-svc`. Ứng dụng chỉ hiểu `GET /orders`, còn client gọi `GET /api/orders` và nhận HTTP 404. Có chắc là lỗi Service selector không?

**Gợi ý đáp án:** Không. Ingress không tự strip `/api`; request có thể tới đúng backend nhưng app không có route `/api/orders`. Cần cập nhật app route hoặc rewrite đúng controller, không đoán bằng pathType.

### Bài tập 13 — Chẩn đoán 404

Bạn nhận 404 từ `https://shop.example.test/api/orders`. Hai nguồn 404 có thể là gì và phân biệt bằng cách nào?

**Gợi ý đáp án:** Controller default 404 do host/path không match, hoặc backend app trả 404. Xem controller upstream/access logs, application logs, Service test, headers/body không nhạy cảm và matrix host/path.

### Bài tập 14 — TLS SNI

`curl -H 'Host: shop.example.test' https://IP/api` báo certificate hostname mismatch. Có thể kết luận Ingress path sai không?

**Gợi ý đáp án:** Không. URL hostname là IP nên SNI/certificate selection/verification có thể không khớp với Host header. Dùng `--resolve shop.example.test:443:IP` với cert hợp lệ, không mặc định tắt TLS validation.

### Bài tập 15 — DNS và controller

DNS trỏ tới IP của **Ingress controller A**, nhưng Ingress có `ingressClassName` của **controller B**. Tại sao `kubectl apply` thành công vẫn không route như mong đợi?

**Gợi ý đáp án:** Client tới điểm vào của controller A, trong khi rule thuộc B. Kiểm tra class, listener, ADDRESS, DNS và cloud LB; sửa đúng nguồn sở hữu DNS/class theo change process.

### Bài tập 16 — ImplementationSpecific

Team staging dùng controller X, production dùng controller Y. Rule `ImplementationSpecific /api/(.*)` hoạt động khác nhau. Nên xử lý thế nào?

**Gợi ý đáp án:** Đây là controller-specific semantics. Nếu đủ, chuyển sang `Exact`/`Prefix` portable; nếu cần regex/rewrite, phải dùng controller feature đã được tài liệu xác nhận, pin version và integration tests riêng.

### Bài tập 17 — Không có endpoint

Ingress và Service đúng tên/port, nhưng `EndpointSlice` rỗng. Bạn ưu tiên xem điều gì?

**Gợi ý đáp án:** Service selector, Pod labels, Pod readiness/conditions, port mapping và controller endpoint sync. Không bắt đầu bằng sửa DNS nếu request đã tới controller.

### Bài tập 18 — Route admin thiếu bảo vệ

Team chỉ khai báo `Exact /admin` → `admin-svc`, còn `Prefix /` → `web-svc`. `/admin/users` sẽ ở đâu và có an toàn không?

**Gợi ý đáp án:** `/admin/users` không khớp Exact `/admin` nên có thể tới `web-svc` qua root Prefix. Nếu muốn nhánh admin vào admin backend, cần `Prefix /admin`; luôn bảo vệ bằng authorization tại backend.

### Bài tập 19 — Hai Ingress cùng host/path

Hai namespace tạo hai Ingress trùng `host=shop.example.test`, `path=/api` trên cùng controller. Có thể mặc định Ingress nào tạo trước sẽ thắng không?

**Gợi ý đáp án:** Không. Cross-resource conflict/merge thuộc controller policy, không có quy tắc portable "first applied". Cần owner host, admission validation và đọc controller Events/logs.

### Bài tập 20 — HTTP→HTTPS redirect

Manifest Ingress có `spec.tls`. Có thể chắc rằng gọi HTTP ở port 80 luôn nhận 301 sang HTTPS không?

**Gợi ý đáp án:** Không. Redirect không được quy định đồng nhất cho mọi controller trong Ingress API. Phải kiểm tra cấu hình controller/annotation/policy và response thực tế.

### Bài tập 21 — Rate limiting

Ingress trả HTTP 429 sau khi triển khai, còn backend Service vẫn Ready. Bạn nên xác minh điều gì?

**Gợi ý đáp án:** 429 do controller/WAF/rate limiter hay ứng dụng phát ra, ngưỡng theo host/path/IP, thay đổi gần đây và request volume. Không kết luận Service hỏng chỉ vì mã không phải 2xx.

### Bài tập 22 — Kiểm thử HTTP không có public DNS

Bạn có ingress listener IP được phê duyệt nhưng hostname `portal.ingress-lab.test` không có DNS. Có cần tạo public DNS record chỉ để lab không?

**Gợi ý đáp án:** Không. Có thể dùng `curl -H 'Host: portal.ingress-lab.test' http://IP/api` hoặc `curl --resolve portal.ingress-lab.test:80:IP http://portal.ingress-lab.test/api` nếu IP/listener được phép. Với HTTPS, ưu tiên `--resolve` và certificate hợp lệ.

### Bài tập 23 — Tại sao Service 200 nhưng Ingress 503?

Bạn `port-forward service/api-svc` và nhận 200, nhưng gọi ingress trả 503. Có thể kết luận Pod-to-Pod network chắc chắn khỏe không?

**Gợi ý đáp án:** Không. Port-forward có đường đi khác traffic controller→backend. Cần kiểm tra controller upstream endpoint, Service health, policy/CNI, route/TLS upstream, controller logs và listener.

### Bài tập 24 — Gateway API thay thế

Một platform team muốn một nhóm quản Gateway listener, nhóm khác quản các route HTTP ở namespace riêng với ràng buộc cross-namespace. Ingress v1 có phải luôn là mô hình rõ nhất không?

**Gợi ý đáp án:** Không nhất thiết. Gateway API với `Gateway`, `HTTPRoute`, `AllowedRoutes`/`ReferenceGrant` khi controller hỗ trợ có thể mô hình hóa phân quyền/attachment tốt hơn. Nhưng schema và precedence khác, cần học và kiểm thử riêng.

## 17. Checklist vận hành Ingress và tổng kết

### 17.1. Checklist trước khi viết route

- [ ] Đã xác nhận cluster/context và namespace chứa Ingress, Service, Deployment.
- [ ] Biết controller và `IngressClass` thực nào sẽ nhận route, public hay internal.
- [ ] Có phê duyệt hostname và ownership; không khai báo chồng host/path với nhóm khác.
- [ ] Host chỉ là tên DNS; path bắt đầu bằng `/`; query/method không bị nhầm thành path.
- [ ] Chọn `pathType: Exact` hoặc `Prefix` theo ngữ nghĩa thực, không mặc định regex.
- [ ] Đã lập bảng request path, gồm `/api`, `/api/`, `/api/x`, `/apix`, `/API` và route fallback.
- [ ] Với nhánh nhạy cảm, có backend authentication/authorization và kiểm tra encoded path.
- [ ] Backend Service cùng namespace và dùng đúng `Service.spec.ports`.
- [ ] Service selector/EndpointSlice/Pod readiness được kiểm tra trước khi expose.
- [ ] Không dùng class public nếu workload chỉ được phép trong mạng riêng.

### 17.2. Checklist DNS và TLS

- [ ] DNS tới đúng endpoint/Ingress controller class được chỉ định.
- [ ] Listener/LB, firewall/SG và route cho phép đúng nguồn và port 80/443.
- [ ] Có certificate hợp lệ cho hostname và Secret đúng namespace, có quy trình renewal.
- [ ] Phân biệt SNI với HTTP Host; kiểm thử HTTPS bằng hostname đúng.
- [ ] Biết controller có redirect HTTP→HTTPS không và redirect chain về đâu.
- [ ] Đã xem kết nối controller→Pod có cần TLS/mTLS nội bộ không.
- [ ] Không đưa TLS private key/Secret.data vào Git, log hoặc support bundle.

### 17.3. Checklist khi request lỗi

- [ ] Bắt đầu bằng URL thực, HTTP method, Host header, path, thời điểm, request ID.
- [ ] Tách DNS, listener, TLS, Host/path, Service endpoint và application response.
- [ ] Xem IngressClass/Ingress describe/Events trước khi sửa path.
- [ ] Phân biệt 404 controller default với 404 backend application.
- [ ] Phân biệt 502/503/504 với 401/403/429 theo nguồn response.
- [ ] Kiểm tra `port` của Ingress so với Service, rồi Service `targetPort` và Pod listener.
- [ ] Xem EndpointSlice và Pod readiness, không chỉ Service ClusterIP có tồn tại.
- [ ] So sánh direct Service test với Ingress, biết giới hạn của `port-forward`.
- [ ] Nếu path có rewrite/redirect, xem controller extension và app base path.
- [ ] Không tắt TLS validation, xóa NetworkPolicy hoặc restart controller production tùy tiện.

### 17.4. Checklist sau rollout

- [ ] Route được controller đồng bộ và có listener đúng mạng public/private.
- [ ] Ma trận hostname + Exact/Prefix + trailing slash + case đã pass.
- [ ] Không có route conflict giữa các Ingress khác nhau.
- [ ] 4xx/5xx, p95/p99, redirect rate và TLS errors nằm trong ngưỡng.
- [ ] Backend Deployment/Service Ready/Available và chịu được autoscaling/rollout.
- [ ] DNS, LB, certificate và Ingress resources đều có owner/rollback.
- [ ] Dọn lab đúng tên tài nguyên, xác minh cloud LB không còn tồn dư không mong muốn.

### 17.5. Bảng ghi nhớ cuối

| Khái niệm | Điều cần nhớ |
| --- | --- |
| **Ingress resource** | Khai báo route HTTP(S); không tự chạy proxy |
| **Ingress controller** | Thực thi rule trên listener/dataplane, có khác biệt theo implementation |
| **IngressClass** | Chọn controller class; không trộn public/internal |
| **Host** | Phân biệt hostname chính xác, wildcard một nhãn, hostless rule |
| **`Exact`** | Path chính xác; `/api` khác `/api/` |
| **`Prefix`** | Khớp theo thành phần `/`, không ăn `/apiary` |
| **`ImplementationSpecific`** | Phụ thuộc controller; không hứa portability |
| **Route precedence** | Path dài hơn thắng; cùng độ dài Exact trước Prefix |
| **Service backend port** | Là Service `port/name`, không tự là containerPort |
| **TLS** | SNI/cert trước HTTP routing; downstream TLS cần cấu hình riêng |
| **Rewrite** | Không tự xảy ra khi dùng Prefix; phụ thuộc controller |
| **Troubleshooting** | DNS → LB/listener → TLS → Host/path → Service/EndpointSlice → Pod/app |

**Kết luận:** định tuyến Ingress theo hostname và path là cách đưa nhiều dịch vụ HTTP(S) vào cùng điểm vào mà không hard-code Pod IP. Điều cốt lõi là hiểu **`Exact` chỉ khớp toàn đường dẫn**, **`Prefix` khớp theo thành phần path**, còn **`ImplementationSpecific` không thể suy đoán nếu chưa biết controller**. Với các path cùng khớp, chọn **path dài nhất**, sau đó **Exact trước Prefix** nếu độ dài bằng nhau. Định tuyến **không tự rewrite URL**, TLS termination **không tự mã hóa upstream** và một YAML Ingress **không tự tạo controller hoặc DNS**.

Khi triển khai Kubernetes theo trạng thái mong muốn, hãy kiểm chứng toàn bộ chuỗi **DNS/hostname → ingress listener/controller → TLS/Host/path → Service/EndpointSlice → Pod/ứng dụng**, kết hợp scheduling, networking, RBAC, Secret, readiness, autoscaling và quy trình rollout an toàn. Nhờ đó, cùng một cấu hình có thể được giải thích, thử nghiệm, quan sát và khắc phục sự cố theo bằng chứng, thay vì thay các route một cách cảm tính.




