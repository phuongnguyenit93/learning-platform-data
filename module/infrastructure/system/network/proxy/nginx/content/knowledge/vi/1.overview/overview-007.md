# Ranh giới giữa Nginx, API Gateway, Ingress Controller và Service Mesh

Trong chương **Tổng quan** của module `NETWORK_PROXY_NGINX`, người học thực hành dùng Nginx làm web server và reverse proxy, cấu hình virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và xử lý lỗi giữa proxy với backend. Khi hệ thống lớn lên, các khái niệm *API Gateway*, *Ingress Controller* và *Service Mesh* thường xuất hiện cạnh Nginx. Chúng có thể cùng xử lý một HTTP request, nhưng mô tả **những khía cạnh khác nhau** của kiến trúc.

Bài học này phân biệt bốn khái niệm bằng trách nhiệm, phạm vi lưu lượng, cách triển khai và điểm đặt chính sách. Mục tiêu là biết **khi nào một Nginx reverse proxy là đủ, khi nào cần thêm cơ chế quản lý API hoặc Kubernetes, và khi nào cần quản trị giao tiếp giữa các dịch vụ**.

## 1. Phân biệt theo bản chất trước khi so sánh tính năng

Bốn tên gọi không nằm trên cùng một trục phân loại:

- **Nginx** là *phần mềm* có thể hoạt động như web server, reverse proxy, load balancer, TLS terminator và HTTP cache. Một phiên Nginx thực sự nhận kết nối, xử lý yêu cầu và chuyển tiếp dữ liệu; nó có thể chạy trên máy ảo, máy vật lý hoặc trong container.
- **API Gateway** là *vai trò kiến trúc hoặc sản phẩm* cung cấp điểm vào có quản trị cho API. Nó kết hợp định tuyến với các chính sách như xác thực, ủy quyền, quota, giới hạn tốc độ theo người dùng/khóa API, quan sát và đôi khi chuyển đổi request/response.
- **Ingress Controller** là *thành phần điều khiển trong Kubernetes*. Nó quan sát các tài nguyên như `Ingress` và cấu hình một hệ thống proxy/load balancer để đưa lưu lượng vào các `Service` của cluster. Tài nguyên `Ingress` chỉ mô tả mong muốn; controller mới hiện thực hóa việc chuyển tiếp.
- **Service Mesh** là *kiến trúc quản lý giao tiếp giữa các workload*, thường gồm **data plane** (các proxy hay thành phần chuyển tiếp lưu lượng) và **control plane** (phân phối cấu hình, định danh/chính sách, phát hiện dịch vụ). Mesh thường dùng cho lưu lượng nội bộ giữa các dịch vụ và có thể dùng cả ở ranh giới đi vào/đi ra hệ thống.

Sự khác biệt quan trọng: **Nginx có thể là công cụ thực thi**, còn **API Gateway, Ingress Controller và Service Mesh mô tả trách nhiệm hoặc mô hình quản lý**. Ví dụ, một Ingress Controller có thể lập trình các Nginx proxy; một API Gateway có thể xây trên Nginx; một Service Mesh có thể dùng proxy Envoy hoặc kiến trúc không cần sidecar ở mỗi pod. Vì vậy, câu hỏi “Nginx hay API Gateway?” đôi khi cần được làm rõ thành “Nginx cấu hình proxy thông thường hay một lớp quản trị API có các chính sách cụ thể?”.

### Hai hướng lưu lượng thường gặp

- **North–south (bắc–nam)**: lưu lượng đi qua ranh giới hệ thống, như từ trình duyệt/ứng dụng di động đến dịch vụ trong trung tâm dữ liệu hoặc cluster.
- **East–west (đông–tây)**: lưu lượng giữa các dịch vụ/workload nội bộ, như `order-service` gọi `payment-service`.

Đây là cách mô tả **hướng lưu lượng**, không phải ranh giới cứng: Nginx có thể proxy kết nối nội bộ, API Gateway có thể phục vụ API nội bộ, còn mesh có thể có ingress/egress gateway.

```mermaid
flowchart LR
    C["Trình duyệt / ứng dụng / đối tác"] --> LB["Load balancer công khai"]
    LB --> E["Lớp vào: Nginx hoặc proxy do Ingress Controller quản lý"]
    E --> G["API Gateway (nếu cần chính sách API)"]
    G --> O["order-service"]
    O <-->|"Giao tiếp giữa dịch vụ qua mesh (nếu triển khai)"| P["payment-service"]
    M["Mesh control plane"] -. "Phân phối chính sách và cấu hình" .-> O
    M -. "Phân phối chính sách và cấu hình" .-> P
```

*Sơ đồ minh họa cách xếp lớp khả dĩ, không phải một chuỗi bắt buộc. Data plane của mesh có thể là sidecar, proxy dùng chung hoặc cơ chế khác; các hộp dịch vụ trên sơ đồ được giản lược.*

## 2. Nginx: nơi xử lý kết nối và chuyển tiếp request

Trong vai trò **reverse proxy**, Nginx đứng trước backend. Client gửi request đến Nginx; Nginx chọn backend, mở hoặc tái sử dụng kết nối, chuyển tiếp request, nhận response và trả về client. Nginx cũng có thể tự phục vụ tệp tĩnh, kết thúc TLS, điều chỉnh header, cache response và phát log.

Các đối tượng cấu hình quan trọng:

| Thành phần Nginx | Trách nhiệm |
| --- | --- |
| `server` / `server_name` | Chọn virtual host theo tên miền và cổng. |
| `location` | Chọn cách xử lý theo URI, tiền tố hoặc biểu thức phù hợp. |
| `proxy_pass` | Chuyển HTTP request tới backend hoặc upstream. |
| `upstream` | Gom các máy chủ backend và chọn chiến lược cân bằng tải. |
| `ssl_certificate` / `ssl_certificate_key` | Khai báo chứng chỉ/khóa cho điểm kết thúc TLS. |
| `limit_req_zone` / `limit_req` | Giới hạn tốc độ yêu cầu theo khóa xác định, ví dụ địa chỉ IP. |
| `access_log` / `error_log` | Quan sát request và lỗi trong quá trình xử lý. |

Ví dụ tối giản: một Nginx công khai định tuyến `/api/` đến hai backend HTTP, giới hạn request theo IP và hỗ trợ kết nối WebSocket ở `/ws/`.

```nginx
# Các khối sau đặt trong ngữ cảnh http { ... }.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream api_backends {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 32;
}

limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    location /api/ {
        limit_req zone=per_ip burst=20 nodelay;

        proxy_pass http://api_backends;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }

    location /ws/ {
        proxy_pass http://api_backends;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

Giả định: backend thực sự lắng nghe ở `10.0.0.11:8080` và `10.0.0.12:8080`, có route tương ứng, chứng chỉ đã được cấp và Nginx có quyền đọc khóa. Ví dụ chỉ mô tả tầng proxy; cần bổ sung chính sách xác thực/ủy quyền, vận hành chứng chỉ, health check phù hợp và cấu hình mạng cho môi trường thực tế. Dùng `nginx -t` để kiểm tra cú pháp trước khi áp dụng.

**Chú ý dấu gạch chéo trong `proxy_pass`:** trong `location /api/`, `proxy_pass http://api_backends;` giữ nguyên URI, ví dụ `/api/orders` vẫn đến backend dưới đường dẫn `/api/orders`. Nếu dùng `proxy_pass http://api_backends/;`, phần tiền tố `/api/` được thay bằng `/`, nên backend nhận `/orders`. Sai khác này thường gây 404 khi chuyển từ proxy thông thường sang Ingress/API Gateway.

**Giới hạn của ví dụ:** `limit_req` theo `$binary_remote_addr` chỉ ràng buộc tốc độ theo IP quan sát được; nó không tự tạo quota theo tài khoản, gói dịch vụ, khóa API hay ngân sách tiêu thụ của khách hàng. Khi có load balancer đứng trước, phải thiết kế danh sách proxy tin cậy và xử lý IP thật đúng cách; không được tin tùy tiện giá trị `X-Forwarded-For` do client gửi.

Với gRPC, Nginx có thể dùng `grpc_pass` cùng cấu hình HTTP/2/TLS thích hợp. Với HTTP caching, các chỉ thị `proxy_cache` tạo thêm khả năng xử lý response ở proxy. Các khả năng này cho thấy Nginx không chỉ là máy chủ tệp tĩnh, nhưng việc **có khả năng proxy** chưa đồng nghĩa với việc đã xây đủ **nền tảng quản trị API**.

## 3. API Gateway: tập trung hợp đồng và chính sách API

Một API Gateway thường là điểm vào được quản trị cho client hoặc đối tác. Nó giải quyết câu hỏi: **“Ai được gọi API nào, với giới hạn và hợp đồng nào, và chúng ta vận hành các API đó ra sao?”**

Những trách nhiệm thường thấy:

1. **Định tuyến API**: phân tuyến theo host, path, method, version hoặc header; có thể gom nhiều backend dưới một miền.
2. **Nhận diện và kiểm soát truy cập**: kiểm tra API key/JWT hoặc tích hợp OIDC/OAuth2; áp chính sách truy cập theo client, route hay sản phẩm. Việc xác minh token ở gateway không thay thế kiểm tra quyền trên từng đối tượng dữ liệu trong backend.
3. **Quota và rate limiting theo danh tính**: ví dụ mỗi khóa API được 1.000 request/phút hoặc có hạn mức tháng; cần hệ thống đếm và đồng bộ trạng thái phù hợp.
4. **Quản lý hợp đồng API**: version, thay đổi đường dẫn, định nghĩa OpenAPI, chính sách CORS, chuyển đổi header/payload khi cần.
5. **Quan sát và vận hành**: request ID, phân loại client, độ trễ theo route, tỷ lệ lỗi và thống kê sử dụng API.

Ví dụ một dịch vụ bán hàng có hai nhóm người dùng: trình duyệt nội bộ gọi `/internal/orders` và đối tác bên ngoài gọi `/partner/v1/orders`. Cả hai có thể đi tới cùng backend, nhưng đối tác cần khóa API, quota, thống kê theo tổ chức và phiên bản API ổn định. API Gateway cung cấp nơi nhất quán để thực thi các quy tắc ấy.

**API Gateway có thể dùng Nginx làm data plane.** Một Nginx có module, hệ thống xác thực ngoài, kho chính sách và công cụ vận hành thích hợp có thể đảm nhiệm nhiều nhiệm vụ gateway. Ngược lại, các sản phẩm API Gateway có thể dựa trên proxy khác. Tên “API Gateway” mô tả năng lực quản trị cần đạt được; bản thân tên sản phẩm proxy không đảm bảo đã có đầy đủ năng lực đó.

Cần phân biệt:

- **Xác thực (authentication)**: bên gọi là ai, token có hợp lệ hay không?
- **Ủy quyền (authorization)**: danh tính này có được truy cập tài nguyên/hành động cụ thể không?
- **Giới hạn tốc độ (rate limiting)**: một khoảng thời gian cho phép bao nhiêu request?
- **Quota**: tổng ngân sách sử dụng theo khách hàng/gói trong kỳ là bao nhiêu?

Một API Gateway có thể thực hiện một phần hoặc toàn bộ các nhiệm vụ trên tùy sản phẩm và cấu hình. Backend vẫn phải bảo vệ dữ liệu nhạy cảm, xác thực ngữ cảnh được truyền đến nó và áp quyền theo nghiệp vụ.

## 4. Ingress Controller: biến khai báo Kubernetes thành tuyến lưu lượng

Trong Kubernetes, **`Ingress` là một tài nguyên API**, còn **Ingress Controller là chương trình theo dõi trạng thái cluster và hiện thực hóa tài nguyên đó**. Hai khái niệm không đồng nhất:

- Người triển khai khai báo `host`, `path`, đích `Service` và TLS trong tài nguyên `Ingress`.
- Ingress Controller theo dõi tài nguyên phù hợp với `IngressClass`, theo dõi các thay đổi liên quan và cấu hình proxy/load balancer tương ứng.
- Data plane (có thể là Nginx) tiếp nhận request thật. Nếu không có controller tương thích đang chạy, một tệp `Ingress` được tạo trong cluster chưa tạo ra đường truy cập từ bên ngoài.

Ví dụ tài nguyên Kubernetes:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: public-api
  namespace: app
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - api.example.test
      secretName: api-tls
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-svc
                port:
                  number: 8080
```

Để cấu hình có hiệu lực, cluster cần một Ingress Controller nhận lớp `nginx`, `Service` `app/api-svc` có port `8080`, các endpoint khỏe mạnh, `Secret` TLS đúng namespace và DNS/LB trỏ về địa chỉ vào. Cách tạo/duy trì chứng chỉ thường cần thành phần hoặc quy trình riêng; Ingress Controller không mặc nhiên cấp chứng chỉ công khai.

Điểm khác với cấu hình Nginx thủ công là **mô hình vận hành**. Trong môi trường không dùng Kubernetes, người quản trị có thể sửa `nginx.conf` và reload. Trong Kubernetes, nhà vận hành thường cập nhật manifest; controller đối chiếu trạng thái mong muốn rồi cập nhật data plane. Các annotation, custom resource và tính năng mở rộng phụ thuộc loại controller: không nên giả định mọi Ingress Controller đều hiểu giống nhau.

**`Ingress` không phải `API Gateway`.** Tài nguyên Ingress chuẩn chủ yếu mô tả HTTP/HTTPS routing. Một controller có thể bổ sung xác thực, rate limiting, canary, WebSocket hoặc gRPC qua các cơ chế riêng, nhưng năng lực đó thuộc **implementation**. Ngược lại, API Gateway có thể được triển khai trong hoặc ngoài Kubernetes và phục vụ cả các client không liên quan đến Kubernetes.

### Còn Kubernetes Gateway API?

Tên dễ gây nhầm nhất là **Gateway API**:

- **Gateway API** là họ tài nguyên Kubernetes như `GatewayClass`, `Gateway`, `HTTPRoute` và các loại route khác; nó định nghĩa cách khai báo listener, routing và phân quyền gắn route với gateway.
- **API Gateway** là vai trò quản trị API cho client: token, quota, hợp đồng, analytics và các chính sách khác.

Một triển khai Gateway API có thể dùng proxy Nginx, Envoy hoặc công nghệ khác; nó cũng có thể cung cấp các chức năng API Gateway, tùy implementation. **Tên “Gateway” trong tài nguyên Kubernetes không có nghĩa tự động có quota, developer portal hay xác thực API.** Cũng cần phân biệt Gateway API với tài nguyên Ingress: đây là các mô hình khai báo khác nhau, không phải hai tên của cùng một đối tượng.

## 5. Service Mesh: quản lý đường truyền giữa các workload

Khi một hệ thống có nhiều microservice, mỗi dịch vụ thường cần gọi các dịch vụ khác. Nếu từng nhóm tự triển khai xác thực kết nối, retry, timeout, circuit breaking và telemetry theo cách riêng, hành vi mạng sẽ khó nhất quán. Service Mesh cung cấp một lớp hạ tầng để áp chính sách lên giao tiếp ấy.

Các thành phần điển hình:

- **Data plane**: proxy sidecar, proxy ở node hoặc cơ chế chuyển tiếp khác nằm trên đường đi của kết nối. Nó thực hiện routing, kiểm soát kết nối và ghi nhận telemetry theo năng lực triển khai.
- **Control plane**: phân phối thông tin dịch vụ, chứng chỉ/định danh workload, chính sách bảo mật và quy tắc định tuyến tới data plane.
- **Chính sách service-to-service**: có thể gồm mTLS, kiểm soát dịch vụ nào được gọi dịch vụ nào, timeout, retry, phân phối traffic, quan sát độ trễ và lỗi theo dịch vụ.

Ví dụ, `checkout-service` gọi `payment-service`. Mesh có thể bảo vệ kết nối bằng **mTLS giữa các workload**, áp chính sách rằng chỉ workload được phép mới được gọi `payment-service`, và thu thập telemetry mà không phải viết lại thư viện HTTP của từng ứng dụng. Chức năng cụ thể và mức độ bao phủ phụ thuộc công nghệ mesh, phiên bản và chính sách đã bật.

Phân biệt các lớp bảo mật:

| Câu hỏi | Lớp thường chịu trách nhiệm |
| --- | --- |
| Chứng chỉ HTTPS của `api.example.test` đối với trình duyệt? | TLS ở edge: Nginx, Ingress data plane hoặc API Gateway. |
| Token người dùng có quyền thanh toán đơn hàng này không? | API Gateway có thể kiểm tra token; backend quyết định quyền theo dữ liệu/nghiệp vụ. |
| `checkout-service` có được mở kết nối tới `payment-service` không? | Chính sách workload trong mesh/network policy và cấu hình dịch vụ. |
| Kết nối giữa hai workload có được xác thực và mã hóa không? | mTLS của mesh khi được bật và áp dụng đúng; cần kiểm tra phạm vi bảo vệ thực tế. |

**mTLS nội bộ không tự xác thực người dùng cuối.** Danh tính workload và danh tính người dùng là hai loại khác nhau. Tương tự, HTTPS từ client tới Nginx không đảm bảo kết nối Nginx tới backend cũng mã hóa; phải cấu hình từng chặng truyền tin.

Mesh không tự giải quyết schema database, quyền theo bản ghi, logic giao dịch hay hợp đồng public API. Nó cũng tạo thêm chi phí vận hành: control plane, chứng chỉ, tài nguyên proxy, độ phức tạp khi debug và nguy cơ áp chính sách sai làm gián đoạn giao tiếp.

## 6. Bảng so sánh trách nhiệm và vùng sử dụng

| Tiêu chí | Nginx (reverse proxy) | API Gateway | Ingress Controller | Service Mesh |
| --- | --- | --- | --- | --- |
| Bản chất | Phần mềm data plane | Vai trò/sản phẩm quản trị API | Bộ điều khiển khai báo trong Kubernetes | Kiến trúc data plane + control plane |
| Đối tượng chính | HTTP/TCP/UDP request, website/backend tùy cấu hình | Client và các hợp đồng API | Tài nguyên Ingress, Service, route trong cluster | Kết nối giữa workload/dịch vụ |
| Hướng lưu lượng thường gặp | Bắc–nam; cũng dùng đông–tây | Thường ở điểm vào API; có thể nội bộ | Bắc–nam vào Kubernetes | Chủ yếu đông–tây; có thể ingress/egress |
| Routing | `server`, `location`, `upstream` | Host/path/method/version, chính sách theo API | Khai báo route rồi cấu hình data plane | Theo service, workload, route và policy |
| TLS | Kết thúc hoặc chuyển tiếp TLS theo cấu hình | TLS ở gateway, tùy sản phẩm | TLS tại proxy/LB được controller quản lý | Thường mTLS giữa workload khi cấu hình |
| Xác thực/ủy quyền | Có thể tích hợp cơ chế riêng/ngoài | Tập trung chính sách client/API | Phụ thuộc controller và mở rộng | Định danh/ủy quyền workload; hỗ trợ thêm chính sách khác |
| Rate limit / quota | Có `limit_req`, `limit_conn` và mở rộng | Có thể hỗ trợ theo API key, consumer, sản phẩm | Phụ thuộc controller | Có thể có chính sách giữa dịch vụ, phụ thuộc triển khai |
| Nguồn cấu hình | File/config API/tự động hóa | Portal, API, khai báo hoặc control plane riêng | Kubernetes API và controller | Control plane mesh/chính sách workload |
| Điểm cần lưu ý | Tự quản cấu hình, cert, đồng bộ và phát hành | Chi phí chính sách, danh tính, vận hành | Phụ thuộc controller, Service, DNS, LB | Độ phức tạp, độ trễ bổ sung, mTLS và debugging |

Bảng nói về **vai trò điển hình**, không phải giới hạn chức năng tuyệt đối. Chẳng hạn, Nginx do Ingress Controller quản lý vẫn là Nginx; một API Gateway có thể thực hiện chức năng Ingress; một mesh có thể triển khai ingress gateway ở biên.

## 7. Ghép lớp sao cho trách nhiệm rõ ràng

### Trường hợp A: Một website và hai backend trên máy ảo

Sơ đồ:

```text
Client --HTTPS--> Nginx --HTTP(S)--> web-backend
                        \--HTTP(S)--> api-backend
```

Nếu yêu cầu chủ yếu là virtual host, phân tuyến `/` và `/api/`, TLS, cache tĩnh, WebSocket, log và cân bằng tải, **Nginx là đủ để bắt đầu**. Dùng `upstream`, `location`, log theo upstream, bảo vệ backend và quy trình cấp chứng chỉ. Không có lý do kiến trúc bắt buộc phải dựng Kubernetes Ingress Controller hoặc Service Mesh.

### Trường hợp B: Nhiều ứng dụng chạy trong Kubernetes

```text
Internet → External LB → Nginx data plane ← Ingress Controller ← Ingress manifests
                               ↓
                       Kubernetes Service → Pods
```

Vấn đề chính là **đồng bộ route theo vòng đời triển khai**. Controller giúp tự cập nhật cấu hình khi tài nguyên Kubernetes thay đổi. Nginx vẫn có thể là proxy thực thi bên dưới; nhóm ứng dụng không cần chỉnh `nginx.conf` thủ công cho mỗi lần đổi route. Khi cần mô hình routing phức tạp và phân quyền chia sẻ gateway, cân nhắc Gateway API dựa trên khả năng của controller được chọn.

### Trường hợp C: Public API cho nhiều đối tác

```text
Partner clients → API Gateway → order-api / billing-api
                       │
                 API key / JWT
                 quota / analytics
                 versioning
```

Vấn đề trọng tâm là **quản lý người gọi và hợp đồng API**, thay vì chỉ tìm backend khỏe. Một gateway có thể đứng trước dịch vụ Kubernetes, đứng sau edge LB, hoặc kết hợp với reverse proxy ở cùng một thành phần. Nếu đã có Ingress, cần quyết định nơi thực thi token, rate limit và log để tránh kiểm tra trùng lặp.

### Trường hợp D: Hàng chục microservice gọi nhau

```text
Client → Edge / API Gateway → service A
                                  │
                           mTLS + policy (mesh)
                                  │
                              service B → service C
```

Khi nhu cầu chính là định danh workload, mTLS nội bộ, traffic policy và telemetry giữa dịch vụ, **Service Mesh có thể phù hợp**. Nhưng chỉ nên đưa vào sau khi đã xác định rõ vấn đề mà các thư viện ứng dụng, networking nền tảng và công cụ quan sát hiện tại chưa đáp ứng.

### Có cần triển khai cả bốn không?

**Không.** Một kiến trúc hoàn chỉnh có thể chỉ cần Nginx; hoặc Ingress Controller + proxy; hoặc API Gateway + Service Mesh. Trong hệ thống lớn, các lớp có thể cùng tồn tại:

```text
Client
  ↓ TLS công khai
Load balancer
  ↓
Ingress data plane / reverse proxy     (đón host, path, TLS)
  ↓
API Gateway                            (token, quota, hợp đồng API)
  ↓
Workload A ─── mesh traffic ─── Workload B   (mTLS, policy, telemetry)
```

Mỗi lớp thêm hop, timeout, chi phí và nơi phát sinh lỗi. Có thể gộp các chức năng edge và API Gateway vào một sản phẩm đủ năng lực. Nếu tách lớp, nên xác định rõ **mỗi chính sách có một nơi sở hữu chính** để biết ai triển khai, theo dõi và sửa lỗi.

## 8. Phân định trách nhiệm vận hành

Trước khi triển khai, hãy lập ma trận “chính sách → nơi thực thi → người sở hữu” như sau:

| Chính sách/vấn đề | Vị trí đề xuất ban đầu | Cần kiểm tra |
| --- | --- | --- |
| DNS, IP public, TLS từ client | External LB hoặc proxy edge | Đường đi thực tế, SNI, chứng chỉ, nơi TLS kết thúc |
| Route host/path vào Kubernetes | Ingress Controller và data plane | `IngressClass`, `Service`, endpoint, `pathType` |
| API key/JWT và quota đối tác | API Gateway | Cách lấy danh tính đáng tin, trạng thái quota dùng chung |
| Quyền sở hữu đơn hàng | Backend nghiệp vụ | Quyền theo đối tượng và tài nguyên cụ thể |
| mTLS giữa microservice | Service Mesh hoặc cơ chế vận hành tương đương | Danh tính workload, phạm vi chính sách, chế độ fail |
| Timeout/retry/circuit breaking | Thiết kế phối hợp trên từng chặng | Ngân sách thời gian, idempotency, số lần retry cộng dồn |
| Cache response HTTP | Nginx hoặc gateway có chính sách cache | Cache key, `Cache-Control`, auth, dữ liệu cá nhân |
| Log/trace/request ID | End-to-end, từng lớp bổ sung context | Không ghi token/secret, thống nhất correlation ID |
| CORS | Lớp phục vụ API/browser được lựa chọn | CORS không phải kiểm soát quyền truy cập API |

**Ví dụ xung đột chính sách:** Nginx retry hai lần, API Gateway retry hai lần và mesh retry hai lần có thể làm một request lỗi tạo ra nhiều lần thử xuống backend. Retry ở thao tác không idempotent còn có thể lặp hành động. Cần định nghĩa ngân sách retry/timeout từ client xuống backend, tránh tự động thử lại ở mọi hop.

**Ví dụ xung đột định tuyến:** Ingress giữ nguyên `/api/` nhưng API Gateway lại xóa tiền tố, dẫn đến backend nhìn thấy URI khác mong muốn. Kiểm tra host, path và rewrite ở từng chặng trước khi sửa backend.

**Ví dụ xung đột định danh:** proxy edge nhận `X-Forwarded-For` từ client không đáng tin; API Gateway dùng header đó để tính quota. Kẻ gọi có thể giả nhiều IP nếu không cấu hình rõ proxy tin cậy và không chọn khóa quota dựa trên danh tính đã xác thực.

## 9. Chẩn đoán theo đường đi của một request

Khi client báo lỗi, hãy xác định **lớp nào tạo response** và **request đã tới backend chưa**. HTTP status một mình không chứng minh vị trí lỗi: nhiều tầng có thể trả cùng mã.

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| 404 khi qua proxy, gọi trực tiếp backend thành công | Host/path, thứ tự route, `proxy_pass` và rewrite, Ingress `pathType`, route gắn Gateway. |
| 502 Bad Gateway | Proxy không kết nối được upstream, backend đóng kết nối, sai protocol/cổng hoặc lỗi TLS tới upstream. |
| 503 Service Unavailable | Không có backend/endpoint khả dụng, quá tải, policy từ gateway/proxy; xem log thành phần tạo response. |
| 504 Gateway Timeout | Timeout kết nối/đọc upstream, backend chậm, timeout chain không thống nhất. |
| 401 hoặc 403 | Token/identity, policy của gateway/mesh/backend; xác định nơi quyết định từ chối. |
| 429 Too Many Requests | Limit theo IP, khóa API, client hoặc mesh; xem key giới hạn, cửa sổ và nơi phát hành 429. |
| WebSocket không nâng cấp được | Header `Upgrade`/`Connection`, HTTP version, route và idle timeout ở các proxy. |
| gRPC lỗi dù HTTP thường hoạt động | HTTP/2, TLS/ALPN, `grpc_pass` hoặc hỗ trợ giao thức và timeout của từng hop. |
| TLS handshake hoặc mTLS lỗi | Chứng chỉ, trust chain, SNI, danh tính workload, mode TLS ở từng chặng. |

Một chuỗi kiểm tra thực tế:

1. **Client → edge:** thử `curl -i https://api.example.test/api/health`; kiểm tra DNS, certificate, host và mã trả về. Khi cần phân tích TLS, xem kết quả bắt tay; tránh bỏ xác minh chứng chỉ như một giải pháp lâu dài.
2. **Nginx:** chạy `nginx -t`, xem access/error log, thời gian xử lý và địa chỉ upstream; đối chiếu `$request_uri` với URI backend nhận. Nếu dùng nhiều instance, xem đúng instance đã nhận request.
3. **Kubernetes:** dùng `kubectl -n app describe ingress public-api`, `kubectl -n app get service api-svc` và `kubectl -n app get endpointslice -l kubernetes.io/service-name=api-svc`. Kiểm tra controller có nhận tài nguyên và backend có endpoint sẵn sàng.
4. **API Gateway:** đối chiếu route, token/khoá API, kết quả policy, quota và log theo client/request ID; xác nhận gateway có thực sự gửi request đến upstream.
5. **Service Mesh:** kiểm tra cấu hình sidecar hoặc data plane tương ứng, mTLS, danh tính workload, policy truy cập, số lần retry và telemetry. Tên lệnh cụ thể phụ thuộc mesh.
6. **Backend:** tra log/trace bằng cùng correlation ID, xác nhận thời gian và mã trả về thực tế, kiểm tra quyền nghiệp vụ và sức khỏe dependency.

Tên namespace, deployment, `IngressClass` và các lệnh kiểm tra cụ thể cần điều chỉnh theo cluster. Với log có dữ liệu người dùng, phải loại bỏ token, cookie và thông tin nhạy cảm khi chia sẻ.

## 10. Bài tập chọn kiến trúc

Hãy thử giải ba tình huống rồi đối chiếu gợi ý.

**Tình huống 1.** Một nhóm vận hành website tĩnh và một API ở hai VM. Yêu cầu TLS công khai, chuyển tiếp `/api/`, cân bằng tải cho API và log truy cập. Chưa có Kubernetes, không có chính sách API theo khách hàng.

**Gợi ý:** dùng Nginx reverse proxy với virtual host, `location`, `upstream`, TLS và logging. Cần thêm API Gateway khi xuất hiện nhu cầu quản lý consumer/quota/version rõ ràng.

**Tình huống 2.** Hàng chục ứng dụng nằm trong Kubernetes; mỗi nhóm liên tục thêm đường dẫn và đổi Service, nhưng việc sửa proxy bằng tay gây lỗi.

**Gợi ý:** chọn một Ingress Controller tương thích với cách triển khai, hoặc controller hỗ trợ Gateway API nếu cần mô hình khai báo phù hợp hơn. Xác định rõ ai sở hữu route, TLS secret và controller. Data plane có thể tiếp tục là Nginx.

**Tình huống 3.** Ứng dụng có API đối tác, cần hạn mức theo từng đối tác. Đồng thời các service nội bộ cần mTLS và chính sách chặn kết nối không được phép.

**Gợi ý:** áp quản trị consumer/quota ở API Gateway; áp định danh, mTLS và policy giữa workload bằng Service Mesh hoặc cơ chế tương đương. Phần quyền theo đơn hàng vẫn do backend kiểm soát. Không suy ra rằng một trong hai lớp tự làm thay toàn bộ lớp còn lại.

## 11. Tự kiểm tra

1. Vì sao một tài nguyên `Ingress` hợp lệ vẫn có thể không nhận được request từ bên ngoài?
2. Hai điểm khác nhau giữa “Nginx dùng `limit_req` theo IP” và “API Gateway áp quota theo API key” là gì?
3. Nếu client đã kết nối HTTPS tới Nginx, có thể khẳng định mọi kết nối đến backend đã dùng TLS không? Vì sao?
4. Khi proxy edge trả 404 nhưng backend trực tiếp trả 200, nên kiểm tra host, path và rewrite ở những nơi nào?
5. Service Mesh có tự xác định người dùng cuối được xem đơn hàng nào không? Tại sao?
6. Khi API Gateway và mesh cùng bật retry, điều gì cần được điều phối để tránh nhân số request xuống backend?

**Đáp án định hướng:** (1) thiếu hoặc sai controller, ingress class, LB/DNS, Service hay endpoint; (2) khóa nhận diện IP so với danh tính consumer và rate so với ngân sách quota; (3) không, TLS theo từng chặng; (4) cấu hình edge, Ingress/Gateway và ứng dụng; (5) không, backend phải quyết định quyền nghiệp vụ theo người dùng; (6) ngân sách retry, timeout và tính idempotent.

---

### Điểm cần nhớ

Nginx thực thi chức năng web server và proxy; API Gateway quản trị cách client sử dụng API; Ingress Controller hiện thực hóa khai báo truy cập trong Kubernetes; Service Mesh quản trị đường truyền và chính sách giữa workload. Các chức năng có thể chồng lấn và chạy chung công nghệ. Chọn thành phần theo **vấn đề vận hành cụ thể**, xác định rõ nơi áp chính sách, và theo dõi request xuyên suốt các chặng.
