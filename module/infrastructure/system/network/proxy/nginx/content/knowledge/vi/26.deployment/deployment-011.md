# Ranh giới giữa Nginx tự quản lý với Nginx trong Ingress Controller

Nginx có thể chạy như một web server/reverse proxy do đội vận hành tự cấu hình trên VM, máy vật lý hoặc container độc lập. Trong Kubernetes, Nginx cũng có thể là data plane của một **Ingress Controller**: controller theo dõi tài nguyên Kubernetes, chuyển cấu hình khai báo thành cấu hình proxy và điều phối traffic vào Service trong cluster.

Hai cách triển khai dùng chung nền tảng Nginx nhưng có ranh giới quản lý khác nhau. Với Nginx tự quản lý, đội vận hành sở hữu trực tiếp file cấu hình, virtual host, upstream, certificate, reload và tiến trình. Với Nginx trong Ingress Controller, đội nền tảng quản lý controller và policy dùng chung; đội ứng dụng khai báo route bằng Ingress hoặc API mở rộng mà controller hỗ trợ. Controller chịu trách nhiệm chuyển các khai báo đó thành cấu hình data plane.

Bài học thuộc chương **Triển khai** của module **NETWORK_PROXY_NGINX**. Nội dung tập trung vào ranh giới giữa cấu hình Nginx trực tiếp và cấu hình Nginx được sinh/điều khiển bởi Kubernetes Ingress Controller. Bạn sẽ hiểu thành phần nào sở hữu routing, TLS, upstream, bảo mật và vận hành; biết khi nào dùng từng mô hình; và xây dựng kế hoạch triển khai hoặc chuyển đổi mà không tạo hai nguồn cấu hình cạnh tranh.

Sau bài học, bạn có thể:

- Phân biệt Nginx standalone, Kubernetes Ingress API và Ingress Controller.
- Mô tả data plane và control plane của hai mô hình.
- Xác định ai sở hữu virtual host, location, upstream, certificate và policy.
- Ánh xạ host/path trong Ingress tới Service và endpoint của Kubernetes.
- Phân biệt TLS termination tại load balancer, Ingress Controller và backend.
- Hiểu các giới hạn của annotations, ConfigMap, CRD và snippet directives.
- Thiết kế bảo mật, quan sát, mở rộng và nâng cấp controller.
- Chọn mô hình phù hợp và lập checklist triển khai hoặc migration.

## 1. Ba khái niệm không được nhầm lẫn

### 1.1. Nginx tự quản lý (standalone)

Nginx standalone là tiến trình Nginx chạy trực tiếp trên host hoặc trong container do đội vận hành quản lý. Người vận hành kiểm soát:
- `nginx.conf` và các file được `include`.
- `http`, `server`, `location`, `upstream` và các directive.
- Certificate/key, TLS policy và lịch gia hạn.
- DNS hoặc service discovery của backend.
- Cách kiểm tra cấu hình, reload, restart và rollback.
- Log, metric, giới hạn tài nguyên và cập nhật phiên bản.

Nginx có thể chạy trên VM, bare metal, Docker hoặc một pod riêng. Việc chạy trong container không tự biến Nginx thành Ingress Controller; điểm quyết định là ai điều khiển cấu hình và cấu hình được cập nhật bằng cơ chế nào.

### 1.2. Ingress API là hợp đồng khai báo của Kubernetes

`Ingress` là một Kubernetes API object mô tả cách HTTP/HTTPS từ bên ngoài được định tuyến tới Service trong cluster. Nó khai báo host, path, backend và thông tin TLS tham chiếu tới Secret.

Ingress object **không tự thực hiện proxy traffic**. Nó chỉ là dữ liệu khai báo. Cần có một Ingress Controller đang theo dõi tài nguyên đó để thực hiện routing.

Ingress API tập trung vào HTTP/HTTPS. Các khả năng TCP/UDP, policy nâng cao hoặc tính năng riêng của Nginx có thể cần cấu hình bổ sung, CRD hoặc API khác tùy controller.

### 1.3. Ingress Controller là control plane kết hợp data plane

Ingress Controller là thành phần chạy trong Kubernetes và theo dõi các tài nguyên liên quan, thường gồm:
- Ingress và IngressClass.
- Service và EndpointSlice.
- Secret chứa TLS certificate.
- ConfigMap và các tài nguyên cấu hình controller.
- CRD hoặc Gateway API resource nếu implementation hỗ trợ.

Controller kiểm tra tài nguyên, áp dụng policy và cập nhật cấu hình cho proxy. Trong mô hình Nginx Ingress, Nginx là data plane nhận request và chuyển tiếp tới backend; controller là control plane theo dõi Kubernetes và điều phối cấu hình.

Một số implementation tạo file cấu hình Nginx rồi reload khi cần; implementation khác có thể cập nhật một phần trạng thái qua cơ chế động. Chi tiết này phụ thuộc sản phẩm và phiên bản.

### 1.4. Phân biệt tên các sản phẩm Ingress Nginx

Tên gọi gần nhau không có nghĩa là cùng một controller:
- Community **Ingress NGINX Controller** là dự án Kubernetes cộng đồng.
- **NGINX Ingress Controller** do NGINX/F5 phát triển là một sản phẩm/implementation riêng.

Hai implementation có thể khác annotation, ConfigMap, CRD, cách cài đặt, tính năng, phiên bản và quy trình hỗ trợ. Không sao chép manifest hoặc annotation từ implementation này sang implementation kia khi chưa kiểm tra tài liệu đúng sản phẩm và phiên bản đang chạy.

Khi tài liệu nội bộ nói “Nginx Ingress”, cần ghi rõ implementation, image, version và IngressClass để người vận hành biết chính xác controller nào đang nhận tài nguyên.

## 2. Kiến trúc và luồng request

### 2.1. Nginx standalone

~~~text
                 Control / configuration
                 -----------------------
                 Git / config management
                           |
                           v
                    nginx.conf + includes
                           |
                      nginx -t / reload
                           |
Client                       v
  |                    +-----------+
  +------------------->|   Nginx   |
                       | HTTP data |
                       |   plane   |
                       +-----------+
                              |
                    +---------+---------+
                    |                   |
                    v                   v
               app:8080             api:9000
~~~

Trong mô hình này, Nginx nhận traffic trực tiếp từ load balancer hoặc client. Cấu hình server/location ánh xạ URL sang file tĩnh hoặc upstream. Đội sở hữu Nginx chịu trách nhiệm cập nhật cấu hình và giữ backend discovery đúng.

### 2.2. Nginx Ingress Controller trong Kubernetes

~~~text
                  Kubernetes control plane
        Ingress / IngressClass / Service / Secret
                           |
                           v
                 +--------------------+
                 | Nginx Ingress      |
                 | Controller         |
                 | watch + reconcile  |
                 +--------------------+
                           |
                    render/apply config
                           |
                           v
Internet --> Cloud LB --> Controller Service
                           |
                           v
                    +--------------+
                    | Nginx data   |
                    | plane pods   |
                    +--------------+
                           |
                     Service / EndpointSlice
                           |
                    +------+------+
                    |             |
                    v             v
                 app pod       api pod
~~~

Luồng điều khiển và luồng dữ liệu là hai đường khác nhau:
- **Control plane:** controller watch API objects, xác thực tham chiếu, phát hiện thay đổi và cập nhật cấu hình.
- **Data plane:** Nginx nhận request thực tế, chọn route và proxy tới endpoint backend.

Khi một Ingress thay đổi, controller reconcile trạng thái mong muốn. Người dùng không chỉnh file cấu hình được sinh bên trong pod để tạo route lâu dài; thay đổi đó có thể bị controller ghi đè ở lần reconcile tiếp theo.

### 2.3. Vai trò của từng thành phần Kubernetes

| Thành phần | Trách nhiệm |
|---|---|
| Ingress | Khai báo host, path, backend và TLS reference |
| IngressClass | Chỉ định loại/controller chịu trách nhiệm xử lý Ingress |
| Ingress Controller | Theo dõi API, kiểm tra và chuyển khai báo thành cấu hình proxy |
| Controller Service | Cung cấp điểm truy cập tới các controller pod |
| Service backend | Cung cấp tên/port ổn định cho workload |
| EndpointSlice | Liệt kê các endpoint pod sẵn sàng của Service |
| Secret TLS | Lưu certificate và private key được Ingress tham chiếu |
| ConfigMap/CRD | Cung cấp cấu hình cấp controller hoặc tính năng riêng, tùy implementation |

Service là abstraction ổn định cho backend. Không hard-code Pod IP vào cấu hình Ingress; Pod IP có thể thay đổi khi workload được reschedule hoặc rollout.

### 2.4. Ingress không đồng nghĩa với load balancer

Một cloud LoadBalancer Service thường cấp điểm truy cập bên ngoài tới các controller pod. Ingress Controller sau đó định tuyến HTTP theo host/path tới backend Service. Hai lớp có thể cùng tồn tại:

1. External load balancer phân phối traffic tới controller replicas.
2. Nginx Ingress Controller chọn virtual host/path.
3. Kubernetes Service/EndpointSlice cung cấp backend endpoints.

Tùy cloud, traffic có thể đi qua NodePort, direct-to-pod hoặc network load balancer. Cần xác định rõ topology trước khi cấu hình source IP, health check và firewall.

## 3. Ranh giới sở hữu cấu hình

### 3.1. Nguồn cấu hình trong mô hình standalone

Đội vận hành Nginx thường quản lý:
- `server_name` cho từng virtual host.
- `location` và thứ tự matching.
- `upstream` và thuật toán cân bằng tải.
- `proxy_pass`, forwarded headers và timeout.
- TLS certificate/key và protocol/cipher policy.
- Cache, WebSocket, gRPC, access control và rate/concurrency limit.
- Access/error log, metric endpoint và system service.
- File cấu hình qua Git, package hoặc configuration management.

Thay đổi thường đi theo chu trình: sửa file → kiểm tra `nginx -t` → review → reload → kiểm tra endpoint → rollback nếu lỗi.

### 3.2. Nguồn cấu hình trong mô hình Ingress Controller

Cần phân biệt hai phạm vi sở hữu:

| Phạm vi | Chủ sở hữu điển hình | Cách cấu hình |
|---|---|---|
| Controller deployment, image/version, RBAC, replicas, resource requests/limits | Platform/cluster team | Helm/manifests/GitOps |
| IngressClass và controller-wide settings | Platform/cluster team | IngressClass, ConfigMap hoặc CRD |
| Host/path route cho ứng dụng | Application team theo policy | Ingress hoặc Gateway API |
| Backend endpoints | Kubernetes/service owner | Deployment, Service, EndpointSlice |
| TLS Secret và quy trình cấp certificate | Security/platform hoặc app team theo policy | Secret, cert-manager hoặc PKI |
| Policy dùng chung: allowlist, auth, rate limit, logging | Platform/security | Controller config, policy CRD hoặc gateway policy |
| Tính năng riêng của Nginx | Platform/app team theo phân quyền | Annotation, CRD hoặc custom template được hỗ trợ |

Ranh giới cụ thể phải được ghi thành quy ước trong cluster. Nếu mọi team đều có thể sửa ConfigMap controller hoặc thêm directive tùy ý, ranh giới quản trị sẽ mất hiệu lực.

### 3.3. Không chỉnh trực tiếp cấu hình được sinh

Trong Ingress Controller, file `nginx.conf` bên trong controller pod thường là output do controller quản lý. Chỉnh trực tiếp file này:
- Không bền vững qua restart hoặc reconcile.
- Khó review và audit.
- Không đồng bộ với Kubernetes API.
- Có thể bị ghi đè khi một Ingress/Service thay đổi.
- Làm trạng thái thực tế khác trạng thái khai báo trong Git.

Hãy sửa Ingress, annotation, ConfigMap, CRD hoặc template theo cơ chế được implementation hỗ trợ. Nếu cần custom directive, kiểm tra tài liệu/version và chính sách bảo mật trước khi bật snippet.

### 3.4. Tránh hai nguồn cấu hình cạnh tranh

Không để một Nginx standalone và một Ingress Controller cùng sở hữu một hostname/path mà không có thiết kế phân lớp rõ ràng. Nếu cả hai đều nhận traffic cho cùng domain, phải xác định:
- DNS trỏ tới điểm nào.
- TLS kết thúc ở đâu.
- Thành phần nào là owner của route.
- Thành phần nào đặt security/rate policy.
- Backend được gọi qua private network hay public endpoint.
- Log/trace được liên kết thế nào.

Mô hình nhiều proxy vẫn hợp lệ nếu mỗi lớp có vai trò rõ ràng, ví dụ edge Nginx làm WAF/TLS termination rồi chuyển tới Ingress Controller nội bộ. Khi đó phải tính tới hop headers, timeout, health checks và nguồn IP tin cậy ở từng hop.

## 4. Routing: từ server/location tới Ingress host/path

### 4.1. Ánh xạ khái niệm

| Nginx standalone | Kubernetes Ingress |
|---|---|
| `server_name` | `spec.rules[].host` |
| `location` | `spec.rules[].http.paths[]` |
| `proxy_pass` tới upstream | Backend tham chiếu Service và port |
| File cấu hình được include | Ingress/ConfigMap/annotation/CRD tùy phạm vi |
| Upstream server list | Service và EndpointSlice |
| Default server/location | Default backend hoặc xử lý mặc định của controller |

Ingress mô tả ý định routing ở mức host/path. Controller tự sinh cấu hình Nginx tương ứng; người viết Ingress không trực tiếp điều khiển mọi chi tiết location matching.

### 4.2. Ví dụ Ingress chuẩn networking.k8s.io/v1

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: catalog
  namespace: shop
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-example-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: catalog-api
                port:
                  number: 8080
          - path: /
            pathType: Prefix
            backend:
              service:
                name: catalog-web
                port:
                  number: 80
~~~

Trong ví dụ:
- IngressClass `nginx` phải tồn tại và được controller tương ứng xử lý.
- Host là `shop.example.test`.
- `/api` chuyển tới Service `catalog-api` ở port Service 8080.
- Các path còn lại theo prefix `/` chuyển tới Service `catalog-web` ở port 80.
- TLS dùng Secret `shop-example-tls` trong cùng namespace `shop`.

Port trong Ingress là **Service port**, không nhất thiết là containerPort/targetPort của Pod. Service chịu trách nhiệm ánh xạ tới backend port.

### 4.3. Quy tắc pathType

Ingress API chuẩn định nghĩa ba kiểu path:
- `Exact`: khớp chính xác path, phân biệt chữ hoa/thường.
- `Prefix`: khớp theo từng path element, phân biệt chữ hoa/thường. Ví dụ `/api` khớp `/api` và `/api/v1`, nhưng không khớp `/apix`.
- `ImplementationSpecific`: cách khớp do controller quyết định.

Không coi `Prefix` là regex prefix tùy ý. Nếu cần regex, rewrite hoặc điều kiện nâng cao, kiểm tra khả năng và cú pháp của đúng controller. Annotation dùng cho regex/rewrite ở một implementation không tự động có tác dụng ở implementation khác.

Khi nhiều path cùng khớp một request, Ingress ưu tiên path khớp dài nhất. Nếu độ dài bằng nhau, path `Exact` được ưu tiên hơn `Prefix`. Hãy kiểm thử các route chồng lấn để bảo đảm kết quả đúng với ý định ứng dụng.

### 4.4. Host, path và default backend

Host rule cho phép nhiều ứng dụng chia sẻ một địa chỉ IP/LoadBalancer:
- `shop.example.test` có thể phục vụ website và API.
- `admin.example.test` có thể chuyển tới ứng dụng quản trị.
- Path `/images` có thể chuyển tới media service.

Nếu request không khớp host/path, controller có thể chuyển tới default backend hoặc trả response mặc định. Hành vi và cấu hình default backend tùy implementation. Cần kiểm thử request có Host lạ, path không tồn tại và HTTP/HTTPS không đúng dự kiến.

### 4.5. Ingress API không thay thế toàn bộ location directive

Một Ingress chuẩn không biểu diễn trực tiếp mọi directive Nginx như:
- `try_files`, `alias`, `root` hoặc internal named location.
- `map`, `geo`, `if`, `limit_except`.
- Cache zone, cache key và cache bypass.
- Arbitrary rewrite/return/header logic.
- Các cấu hình TCP/UDP hoặc stream.

Một số controller cung cấp annotation, ConfigMap, CRD hoặc snippet để hỗ trợ phần mở rộng. Hãy phân biệt phần thuộc Kubernetes API chuẩn với phần riêng của controller. Khi yêu cầu routing vượt khả năng Ingress, có thể dùng Gateway API nếu controller hỗ trợ, CRD phù hợp hoặc Nginx standalone cho workload đó.

### 4.6. IngressClass và controller ownership

Xem IngressClass để xác nhận controller nhận tài nguyên:

~~~bash
kubectl get ingressclass
kubectl get ingressclass nginx -o yaml
kubectl get ingress -A
~~~

Trường `spec.controller` của IngressClass định danh controller implementation. `ingressClassName` trong Ingress tham chiếu tên class, không phải tên binary Nginx hay Service. Nếu cluster có nhiều controller, đặt class rõ ràng và tránh để nhiều controller cùng nhận một Ingress ngoài ý muốn.

### 4.7. Gateway API trong bức tranh dài hạn

Ingress API ổn định nhưng được xem là API đã đóng băng tính năng; Gateway API bổ sung mô hình role-oriented và các loại route phong phú hơn. Gateway API không tự hoạt động nếu chưa cài Gateway controller hỗ trợ nó.

Khi thiết kế mới cần nhiều loại route, phân quyền listener/route, traffic splitting hoặc policy rõ ràng, đánh giá Gateway API và mức hỗ trợ của implementation. Không chuyển đổi chỉ vì tên API mới; kiểm tra feature parity, vận hành, bảo mật và khả năng rollback.

## 5. TLS termination và certificate ownership

### 5.1. TLS trong Nginx standalone

Trong standalone, server block trực tiếp tham chiếu certificate và private key:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://shop_backend;
    }
}
~~~

Đội vận hành Nginx chịu trách nhiệm:
- Cấp phát và gia hạn certificate.
- Bảo vệ private key và quyền truy cập file.
- Reload Nginx sau khi certificate được thay.
- Theo dõi ngày hết hạn, chain và hostname/SAN.
- Chọn protocol/cipher theo policy bảo mật.
- Xác định TLS có tiếp tục từ Nginx tới backend hay không.

Không commit private key vào repository hoặc image. Dùng secret manager/PKI và cơ chế phân phối an toàn.

### 5.2. TLS trong Ingress Controller

Trong Ingress, host và Secret được tham chiếu ở spec:

~~~yaml
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - shop.example.test
      secretName: shop-example-tls
  rules:
    - host: shop.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web
                port:
                  number: 80
~~~

Secret TLS thường có type `kubernetes.io/tls` với hai key `tls.crt` và `tls.key`. Secret phải nằm trong cùng namespace với Ingress tham chiếu. Controller cần quyền đọc Secret và phải hỗ trợ kiểu TLS này.

Certificate rotation thường cập nhật Secret; controller watch thay đổi và áp dụng theo implementation. Với cert-manager, Certificate resource có thể quản lý vòng đời certificate rồi cập nhật Secret. Kiểm tra log/event để chắc chắn controller đã nạp certificate mới.

### 5.3. Xác định TLS kết thúc ở đâu

Ba mô hình thường gặp:

| Mô hình | Luồng TLS | Điều cần quản lý |
|---|---|---|
| TLS kết thúc tại external LB | Client HTTPS → LB; LB → Nginx/Ingress có thể HTTP hoặc HTTPS | LB sở hữu public certificate; bảo vệ đoạn LB tới proxy |
| TLS kết thúc tại Nginx/Ingress | Client HTTPS → Nginx; Nginx → backend HTTP/HTTPS | Nginx/controller sở hữu public certificate; cân nhắc TLS nội bộ |
| TLS passthrough | Client TLS đi qua proxy tới backend; proxy định tuyến ở lớp TCP/SNI | Không giải mã HTTP tại proxy; khả năng phụ thuộc controller và mode |

Nếu external LB kết thúc TLS rồi chuyển HTTP tới Ingress, controller không nhìn thấy TLS session gốc của client. Forwarded proto/host phải được thiết lập từ proxy tin cậy và backend phải hiểu đúng scheme gốc.

### 5.4. TLS passthrough có giới hạn

TLS passthrough thường dựa trên SNI ở lớp TCP để chuyển kết nối tới backend. Vì proxy không giải mã HTTP:
- Không thể route theo URL path.
- Không thể đọc HTTP header hoặc áp dụng policy layer 7 thông thường.
- Không thể dùng HTTP cache hoặc rewrite ở lớp proxy.
- Không thể ghi đầy đủ HTTP access log từ nội dung đã mã hóa.

Chỉ bật passthrough khi backend thực sự phải sở hữu TLS session hoặc cần end-to-end TLS. Cú pháp và hỗ trợ passthrough là tính năng riêng của controller, không phải trường TLS chuẩn của Ingress API.

### 5.5. TLS từ Nginx tới backend

TLS client-edge và TLS edge-backend là hai kết nối độc lập. Nếu Nginx proxy tới backend bằng HTTPS, cần cấu hình xác minh certificate của upstream theo yêu cầu bảo mật, tên server/SNI và trust CA. Không tắt xác minh upstream TLS chỉ để bỏ qua lỗi certificate trong production.

Trong Ingress Controller, cách bật HTTPS upstream hoặc chọn backend protocol thường là annotation, policy hay CRD riêng. Đọc tài liệu đúng controller/version và xác nhận backend Service port thực sự phục vụ TLS.

### 5.6. Ranh giới Secret và quyền truy cập

Trong Kubernetes:
- Secret thuộc namespace, và Ingress thường tham chiếu Secret trong namespace của chính nó.
- RBAC quyết định ai có thể đọc, tạo hoặc thay Secret.
- Controller cần quyền đọc các Secret mà nó quản lý.
- Quyền sửa Ingress có thể gián tiếp thay đổi traffic của hostname; quyền này cũng cần được kiểm soát.
- Không đưa private key vào annotation hoặc ConfigMap dạng plaintext.

Thiết kế namespace, RBAC và quy trình cấp certificate cùng nhau. Một namespace isolation yếu có thể làm lộ certificate hoặc cho phép team thay route ngoài phạm vi được giao.

## 6. Backend discovery và cân bằng tải

### 6.1. Upstream trong Nginx standalone

Trong standalone, đội vận hành khai báo upstream server trực tiếp hoặc dùng cơ chế service discovery phù hợp:

~~~nginx
upstream catalog_backend {
    least_conn;
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    location /api/ {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_pass http://catalog_backend;
    }
}
~~~

Nginx standalone cần biết địa chỉ backend bằng cấu hình, DNS hoặc hệ thống discovery. Nếu địa chỉ backend thay đổi, phải bảo đảm Nginx nhận được cập nhật đúng cách: render config, resolver phù hợp hoặc reload có kiểm soát. Không giả định mọi hostname trong upstream tự được phân giải lại liên tục.

Các tham số `max_fails` và `fail_timeout` trong ví dụ là passive failure handling; chúng không tương đương health check chủ động gửi probe định kỳ. Tính năng health check chủ động và cách hoạt động phụ thuộc phiên bản/edition/module.

### 6.2. Backend trong Ingress Controller

Trong Kubernetes, Ingress thường tham chiếu Service thay vì danh sách Pod IP. Controller theo dõi Service/EndpointSlice và cập nhật backend endpoint theo trạng thái cluster.

Luồng khái niệm:

~~~text
Ingress path
    |
    v
Service shop/catalog-api:8080
    |
    v
EndpointSlice
    |
    +------ Pod 10.244.1.8:8080 (Ready)
    |
    +------ Pod 10.244.2.4:8080 (Ready)
    |
    +------ Pod 10.244.3.9:8080 (Ready)
~~~

Khi Pod được rollout hoặc thay thế, EndpointSlice thay đổi. Controller cập nhật backend list theo cơ chế reconcile; ứng dụng không cần tự sửa Nginx config theo từng Pod IP.

### 6.3. Service port, targetPort và readiness

Service port là port mà Ingress backend tham chiếu. `targetPort` ánh xạ tới port container/Pod. Ví dụ Service port 8080 có thể trỏ tới container port 3000.

Endpoint chỉ nên nhận traffic khi Pod đủ điều kiện Ready theo cơ chế Kubernetes và cấu hình controller. Readiness probe sai có thể khiến Pod lỗi vẫn nhận traffic hoặc Pod khỏe bị loại khỏi endpoints.

Kiểm tra theo thứ tự:

~~~bash
kubectl -n shop get service catalog-api -o yaml
kubectl -n shop get endpointslice -l kubernetes.io/service-name=catalog-api
kubectl -n shop get pods -o wide
kubectl -n shop describe pod <pod-name>
~~~

Không khắc phục lỗi upstream bằng cách ghi tĩnh Pod IP vào Nginx Ingress. Sửa Service selector, port mapping, readiness probe hoặc network policy tại đúng lớp.

### 6.4. Thuật toán cân bằng tải và session affinity

Nginx standalone có thể cấu hình thuật toán upstream như round robin mặc định, `least_conn`, `ip_hash` hoặc consistent hash theo key. Ingress Controller có thể hỗ trợ một tập thuật toán và session affinity riêng qua annotation/CRD; tên và semantics không nhất thiết giống directive Nginx.

Không giả định Ingress Controller dùng cùng thuật toán với một upstream block standalone. Đọc cấu hình sinh ra hoặc tài liệu implementation để xác nhận.

Sticky session có thể giúp ứng dụng stateful nhưng giảm khả năng phân phối đều và gây vấn đề khi Pod bị thay thế. Ưu tiên session store dùng chung hoặc ứng dụng stateless khi có thể; nếu cần affinity, xác định cookie/key, TTL, fallback và hành vi khi endpoint mất.

### 6.5. Health check và endpoint không sẵn sàng

Kubernetes readiness, controller endpoint discovery và health check của external load balancer giải quyết các lớp khác nhau:
- Readiness xác định Pod có nên nhận traffic từ Service hay không.
- Controller cập nhật danh sách backend theo Service/EndpointSlice.
- External LB health check xác định controller node/pod có sẵn sàng nhận traffic edge hay không.
- Liveness probe xác định container có cần restart hay không; không dùng liveness thay cho readiness.

Đừng đặt liveness probe quá nhạy tới mức restart controller trong lúc Nginx đang chịu tải bình thường. Đảm bảo health endpoint không bị route qua chính đường đi cần kiểm tra theo cách tạo vòng lặp.

## 7. Tính năng HTTP và phần mở rộng riêng của controller

### 7.1. Nginx standalone có quyền kiểm soát directive trực tiếp

Với standalone, đội vận hành có thể tổ chức cấu hình cho:
- Rewrite, redirect, `try_files`, static root và alias.
- Forwarded headers, request ID và timeout.
- WebSocket upgrade, gRPC proxy và HTTP/2.
- Cache zone, cache key, bypass và stale response.
- `limit_req`, `limit_conn`, allow/deny và authentication.
- Access/error log, custom format và map/geo.
- TLS, mTLS và xác minh TLS tới upstream.

Mỗi directive có context hợp lệ và semantics riêng. Cấu hình trực tiếp cho khả năng biểu đạt cao nhưng đòi hỏi review, test và quản lý thay đổi chặt chẽ.

### 7.2. Ingress annotations và ConfigMap

Ingress Controller thường cung cấp:
- Annotation trên Ingress để điều khiển route hoặc behavior của route.
- ConfigMap để đặt default/controller-wide settings.
- CRD để mô hình hóa policy hoặc tính năng mở rộng.
- Custom template/snippet nếu implementation cho phép.

Annotation là API riêng của controller, không phải trường chuẩn Kubernetes Ingress. Cùng một tên annotation có thể không được controller khác hiểu hoặc có semantics khác theo version. Kiểm tra tài liệu và release notes trước khi triển khai.

ConfigMap thường ảnh hưởng nhiều route hoặc toàn controller. Một thay đổi global như timeout, header, logging hoặc TLS policy có thể tạo blast radius lớn; nên review, test trên staging và rollout có kiểm soát.

### 7.3. Rewrite và path transformation

Ingress chuẩn chọn backend theo host/path nhưng không định nghĩa một ngôn ngữ rewrite tổng quát tương đương Nginx. Nếu backend cần path khác, controller có thể cung cấp rewrite annotation hoặc CRD.

Ví dụ yêu cầu:
- Client gọi `/api/v1/items`.
- Backend mong đợi `/v1/items` hoặc `/items`.

Phải xác định rõ path được gửi tới upstream sau rewrite, xử lý slash, query string và redirect. Kiểm thử cả path khớp, path gần giống, URL encode và trailing slash. Không giả định `Prefix` tự động bỏ prefix khỏi URI.

### 7.4. WebSocket và gRPC

WebSocket cần HTTP Upgrade và kết nối dài; gRPC thường dùng HTTP/2 và yêu cầu proxy protocol phù hợp. Standalone có thể cấu hình trực tiếp bằng directive tương ứng; Ingress Controller cần hỗ trợ implementation/version và có thể dùng annotation hoặc backend protocol setting.

Kiểm tra:
- HTTP/1.1 Upgrade/Connection cho WebSocket.
- HTTP/2 và TLS/ALPN theo topology gRPC.
- Timeout phù hợp với kết nối dài.
- Readiness/termination khi rollout.
- Buffering và streaming behavior.
- Metrics/logs để theo dõi session dài và lỗi upstream.

Không dùng một cấu hình timeout ngắn giống nhau cho API request vài trăm mili giây và WebSocket/gRPC stream kéo dài.

### 7.5. Cache, rate limit, access control và authentication

Các tính năng như cache, rate limit, allowlist, external auth và header policy có thể được hỗ trợ theo nhiều cách. Tuy nhiên:
- Ingress API chuẩn không định nghĩa đầy đủ các policy này.
- Annotation/CRD có thể khác giữa controller.
- Một số policy áp dụng toàn controller, số khác theo Ingress/route.
- Policy cấp Nginx không thay thế authorization ở backend.
- Cache phải được thiết kế theo cookie, Authorization, cache key và response headers.
- Rate limit cần key đáng tin cậy và hiểu source IP sau proxy.

Viết policy ở đúng tầng sở hữu. Authentication tại edge có thể chặn request sớm, nhưng backend vẫn phải kiểm tra quyền trên resource và tenant.

### 7.6. Snippet và arbitrary Nginx directives

Snippet cho phép chèn directive Nginx vào cấu hình được sinh. Đây là quyền mạnh vì có thể thay đổi routing, header, access control hoặc làm cấu hình lỗi. Trong môi trường multi-tenant, cho phép mọi namespace user chèn snippet có thể mở rộng quyền của họ vượt khỏi phạm vi route.

Chỉ bật khi đã đánh giá threat model, RBAC, review và version. Ưu tiên annotation/CRD có schema rõ ràng. Không coi snippet là cơ chế mở rộng vô hại; nó có thể làm ảnh hưởng nhiều virtual host cùng controller.

## 8. Network path, source IP và forwarded headers

### 8.1. Xác định từng hop

Một đường đi phổ biến:

~~~text
Client
  |
  v
CDN / External Load Balancer
  |
  v
Kubernetes LoadBalancer Service
  |
  v
NodePort / node network / direct-to-pod (tùy môi trường)
  |
  v
Nginx Ingress Controller pod
  |
  v
ClusterIP Service / EndpointSlice
  |
  v
Application Pod
~~~

Mỗi hop có thể kết thúc hoặc chuyển tiếp TLS, thay đổi source address và thêm forwarded headers. Cần vẽ topology thực tế thay vì mặc định traffic luôn đi trực tiếp từ Internet tới controller pod.

### 8.2. Client IP và externalTrafficPolicy

Kubernetes Service với `externalTrafficPolicy: Cluster` có thể chuyển traffic qua node khác và source IP quan sát tại pod có thể bị SNAT tùy datapath. `externalTrafficPolicy: Local` có thể giữ source IP khi traffic đi qua node có endpoint local, nhưng có thể dẫn tới phân phối không đều hoặc node không có endpoint không nhận traffic.

Hành vi thực tế phụ thuộc cloud load balancer, kube-proxy/CNI và topology. Kiểm tra source IP tại từng hop và tài liệu nền tảng trước khi đổi policy.

### 8.3. X-Forwarded-For và trusted proxy

Nginx standalone có thể dùng Real IP module với `set_real_ip_from` để chỉ tin header từ proxy CIDR đã xác minh. Ingress Controller thường có thiết lập riêng cho trusted proxy, forwarded headers hoặc PROXY protocol.

Không tin `X-Forwarded-For`, `X-Forwarded-Proto` hoặc PROXY protocol từ mọi nguồn. Nếu client có thể kết nối trực tiếp tới controller và tự gửi header, họ có thể giả mạo IP/scheme, né rate limit hoặc ảnh hưởng audit.

Đồng bộ:
- CIDR của CDN/LB được tin cậy.
- Firewall/NetworkPolicy giới hạn đường truy cập trực tiếp.
- Cách LB ghi hoặc append forwarded headers.
- Real IP/trusted proxy setting ở Nginx/Ingress.
- Header mà backend dùng để dựng absolute URL, redirect và secure cookie.

### 8.4. NetworkPolicy và backend exposure

Ingress Controller cần kết nối tới backend Service và có thể cần kết nối Kubernetes API, DNS, metrics và certificate provider. NetworkPolicy nên cho phép đúng luồng cần thiết.

Backend Service thường không cần public LoadBalancer riêng nếu chỉ được truy cập qua Ingress. Tránh mở đồng thời public endpoint của backend mà không có lý do, vì traffic có thể đi vòng qua policy tại edge.

## 9. Bảo mật và ranh giới đa tenant

### 9.1. Quyền tạo route cũng là quyền điều khiển traffic

Một user có quyền tạo Ingress có thể yêu cầu controller nhận một hostname và chuyển traffic tới Service. Vì vậy, quyền tạo/sửa Ingress không chỉ là quyền sửa metadata ứng dụng. Cluster cần policy xác định:
- Namespace nào được phép dùng IngressClass nào.
- Hostname nào team được sở hữu.
- Có cho phép wildcard host không.
- Backend Service nào được tham chiếu.
- Annotation nào được phép.
- Ai được tạo hoặc thay TLS Secret.
- Ai được sửa ConfigMap và controller deployment.

Có thể dùng RBAC kết hợp admission policy để giới hạn host, class và annotation. RBAC kiểm soát ai được thao tác resource; admission policy kiểm tra nội dung resource trước khi lưu vào API server.

### 9.2. Tách controller theo trust boundary khi cần

Một controller dùng chung cho nhiều namespace giảm chi phí vận hành nhưng tạo blast radius chung:
- Một thay đổi controller-wide có thể ảnh hưởng nhiều ứng dụng.
- Một cấu hình lỗi có thể làm nhiều route không hoạt động.
- Annotation/snippet không an toàn có thể ảnh hưởng virtual host khác nếu policy cho phép.
- Tải của một tenant có thể tiêu thụ connection/CPU của controller dùng chung.

Với môi trường có trust boundary khác nhau, cân nhắc nhiều IngressClass/controller deployment, mỗi controller có Service, RBAC, resource limit và policy riêng. Tách controller tăng chi phí nhưng giúp phân lập quyền và sự cố.

### 9.3. Bảo vệ controller endpoint

Controller pod có thể expose metrics, health endpoint, admission webhook hoặc status endpoint. Chỉ mở những endpoint cần thiết:
- Metrics chỉ cho monitoring network truy cập.
- Health endpoint chỉ phục vụ load balancer/probe.
- Admission webhook chỉ cho API server gọi theo cấu hình.
- Dashboard hoặc debug endpoint không public Internet.
- Controller Service chỉ expose listener cần thiết.

Kiểm tra cả Service type, port, firewall, NetworkPolicy và ingress path. Không để endpoint nội bộ có thể bị truy cập chỉ vì nó nằm trong namespace hệ thống.

### 9.4. Headers, authentication và authorization

Forwarded headers ảnh hưởng scheme, client IP và host mà backend nhìn thấy. Chỉ tin header từ proxy đã xác minh. Nếu edge thực hiện authentication, backend vẫn cần authorization theo user, tenant và resource.

Không dùng việc request đã đi qua Ingress làm bằng chứng rằng người dùng được phép truy cập dữ liệu. Ingress policy thường quyết định có cho request đi tiếp; backend quyết định user được phép làm gì với từng đối tượng.

### 9.5. Giới hạn request và bảo vệ tài nguyên

Nginx standalone có thể đặt body size, timeout, `limit_req`, `limit_conn` và access policy trực tiếp. Với Ingress Controller, dùng tính năng được hỗ trợ và kiểm tra scope của annotation/policy. Nếu rate limit nằm riêng trên từng controller replica, quota có thể không phải giới hạn toàn cluster.

Các giới hạn cần phù hợp với workload:
- Upload endpoint có body size và timeout khác API JSON.
- WebSocket/gRPC stream cần timeout dài hơn request ngắn.
- Login có rate limit và chống brute force.
- Static assets có thể dùng cache và policy khác API.
- Health endpoint cần đủ tin cậy để load balancer kiểm tra.

## 10. Availability, scaling và vòng đời cấu hình

### 10.1. Scale Nginx standalone

Trong standalone, năng lực phụ thuộc:
- `worker_processes`, `worker_connections` và file descriptor limit.
- CPU, memory, network bandwidth và disk.
- Số client connection và upstream connection đồng thời.
- Buffering, cache, response size và request duration.
- Khả năng của backend và các dependency.

Có thể chạy nhiều Nginx sau external load balancer. Khi đó, file cấu hình và certificate phải được phân phối nhất quán; log và metric phải gắn instance để so sánh.

### 10.2. Scale Ingress Controller

Controller thường chạy nhiều replica phía sau Service/load balancer. Khi triển khai production, xem xét:
- Ít nhất hai replica nếu yêu cầu availability cho phép.
- Topology spread hoặc anti-affinity để tránh đặt toàn bộ replica trên một node.
- Readiness/liveness probe phù hợp.
- PodDisruptionBudget cho hoạt động bảo trì tự nguyện.
- Resource requests/limits và capacity theo tải.
- Rolling update với số pod unavailable/surge phù hợp.
- Graceful shutdown để connection đang hoạt động có thời gian hoàn tất.
- Health check của external load balancer.

Hai replica không tự đảm bảo HA nếu cả hai cùng nằm trên một node hoặc cùng phụ thuộc một load balancer/zone duy nhất. Đánh giá failure domain của toàn đường đi.

### 10.3. Hạn mức tài nguyên và autoscaling

CPU/memory là tín hiệu quan trọng nhưng không mô tả đầy đủ tải proxy. Theo dõi thêm:
- Active connection và request rate.
- Latency p95/p99 và 5xx.
- File descriptor và worker connection utilization.
- CPU throttling, memory pressure và restart/OOM.
- Upstream retry, timeout và backend saturation.

HPA dựa trên CPU có thể phản ứng chậm hoặc không phản ánh connection-heavy workload. Chọn metric scaling theo workload và kiểm tra thời gian khởi tạo pod, warm-up, tải dồn lên các replica còn lại.

### 10.4. Cấu hình động và reload

Nginx standalone thường dùng `nginx -t` trước reload. Khi reload thành công, master process nạp cấu hình mới và worker cũ có thể tiếp tục xử lý connection đang tồn tại trong lúc worker mới nhận traffic.

Ingress Controller có thể render config rồi reload hoặc cập nhật trạng thái theo cơ chế riêng. Cần theo dõi:
- Controller đã nhận object mới chưa.
- Cấu hình sinh ra có hợp lệ không.
- Reload/apply có thành công không.
- Pod có restart hoặc mất readiness không.
- Route thực tế có phản ánh cấu hình mong muốn không.

Không chỉ nhìn YAML đã apply thành công để kết luận proxy đã phục vụ route mới. API server lưu object không đảm bảo controller đã xử lý thành công.

### 10.5. Thay đổi global có blast radius lớn

Thay đổi ConfigMap hoặc controller arguments có thể ảnh hưởng nhiều Ingress cùng lúc. Quy trình an toàn:
1. Review diff và xác định phạm vi ảnh hưởng.
2. Kiểm tra tương thích phiên bản và schema.
3. Thử ở staging hoặc controller canary.
4. Theo dõi config reload, 5xx, latency và resource.
5. Rollout theo từng nhóm nếu kiến trúc cho phép.
6. Có bản cấu hình trước đó và quy trình rollback đã thử.

## 11. Logging, metrics và chẩn đoán

### 11.1. Nginx standalone

Nguồn quan sát thường gồm:
- Access log với host, route, status, request_time và upstream timing.
- Error log để phân loại connect/read/write/SSL/resource error.
- `stub_status` cho active, reading, writing, waiting và cumulative counters.
- Host metrics cho CPU, memory, file descriptor, disk, network.
- Backend metrics/log/trace để tách lỗi ứng dụng khỏi proxy.

Giữ log format nhất quán giữa các instance và tránh ghi token, cookie, session ID hoặc query string nhạy cảm.

### 11.2. Nginx Ingress Controller

Bên cạnh log Nginx data plane, cần theo dõi:
- Controller logs khi parse/validate Ingress, Service, Secret và annotation.
- Kubernetes Events và trạng thái Ingress/IngressClass.
- Service/EndpointSlice có endpoint Ready hay không.
- Controller pod readiness, restart, CPU/memory và rollout.
- Metrics của controller/exporter và external load balancer.
- Certificate expiry/rotation và lỗi admission webhook.
- Config reload/apply errors hoặc rejected configuration nếu implementation xuất metric/log.

Tên metric, log fields và endpoint phụ thuộc controller. Không giả định community Ingress NGINX và NGINX Ingress Controller có cùng metric schema.

### 11.3. Các lệnh điều tra cơ bản

~~~bash
kubectl get ingressclass
kubectl -n shop get ingress catalog -o yaml
kubectl -n shop describe ingress catalog
kubectl -n shop get service catalog-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=catalog-api
kubectl -n ingress-system get pods -o wide
kubectl -n ingress-system logs deployment/nginx-ingress-controller --since=15m
kubectl -n ingress-system get events --sort-by=.lastTimestamp
~~~

Thay namespace, deployment name và selector theo controller đang cài. Một số controller chạy DaemonSet hoặc có nhiều deployment; dùng đúng workload thực tế.

### 11.4. Ma trận chẩn đoán theo triệu chứng

| Triệu chứng | Lớp cần kiểm tra | Bước đầu |
|---|---|---|
| Ingress không có address | Controller class, Service type, external LB | Kiểm tra IngressClass, controller logs và Service |
| Host trả default backend/404 | DNS, Host rule, pathType, IngressClass | Kiểm tra host/path và controller nhận đúng class |
| 503 hoặc no endpoints | Service selector, EndpointSlice, readiness | Xác nhận Service port và Pod Ready |
| 502 | Backend protocol, reset, connect, response không hợp lệ | Xem controller error log và upstream status |
| 504 | Backend queue, read timeout, dependency | Đối chiếu upstream timing và application trace |
| TLS certificate sai | DNS/SNI, Secret, cert chain, default certificate | Kiểm tra Secret namespace, hostname và certificate |
| Client IP sai | LB topology, trusted proxy, SNAT, forwarded headers | Ghi peer/source IP ở từng hop và xác minh trust list |
| Route biến mất sau deploy | Controller reconcile, invalid annotation/config | Xem Events, controller log và trạng thái config apply |
| Chỉ một replica lỗi | Pod/node/network hoặc config drift | So sánh logs, readiness và traffic theo replica |
| Metrics không có | Exporter/endpoint/RBAC/network | Kiểm tra scrape target và metric schema |

### 11.5. Dashboard nên có gì?

Một dashboard hữu ích thường có:
- Request rate, 4xx/5xx ratio và status breakdown.
- p50/p95/p99 request duration.
- Upstream connect/header/response timing.
- Request retry và timeout theo upstream.
- Active connections, accepts/handled và worker capacity.
- CPU, memory, file descriptor, disk/inode và network.
- Controller replicas, readiness, restart và config apply/reload.
- Service endpoints Ready và certificate expiry.

Tách dashboard tổng quan theo service khỏi dashboard chi tiết theo upstream/instance. Tránh label cardinality cao như request ID, full URL có ID hoặc client IP.

## 12. Chọn mô hình triển khai

### 12.1. Khi nào dùng Nginx standalone?

Standalone thường phù hợp khi:
- Hệ thống chạy trên VM/bare metal hoặc không dùng Kubernetes.
- Cần cấu hình Nginx trực tiếp, nhiều directive hoặc logic routing đặc thù.
- Có một edge proxy dùng chung cho nhiều nền tảng, cả Kubernetes và non-Kubernetes.
- Đội vận hành đã có quy trình quản lý file config, certificate, reload và monitoring.
- Cần reverse proxy nội bộ hoặc edge layer trước một Ingress Controller.

Ưu điểm là kiểm soát chi tiết và không phụ thuộc Kubernetes API. Đổi lại, đội vận hành phải tự giải quyết service discovery, phân phối config/certificate, HA, rollout và drift giữa nhiều instance.

### 12.2. Khi nào dùng Nginx Ingress Controller?

Ingress Controller thường phù hợp khi:
- Workload đã chạy trong Kubernetes.
- Route cần thay đổi cùng vòng đời ứng dụng.
- Team muốn khai báo host/path bằng Kubernetes resource.
- Backend thay đổi Pod IP thường xuyên và cần Service/EndpointSlice discovery.
- Platform team muốn cung cấp gateway dùng chung có RBAC, policy và quan sát tập trung.

Ưu điểm là tích hợp với Kubernetes và tự cập nhật backend endpoints. Đổi lại, team phải vận hành controller, RBAC, IngressClass, CRD/annotation, upgrades và blast radius của cấu hình dùng chung.

### 12.3. Bảng quyết định

| Tiêu chí | Nginx standalone | Nginx Ingress Controller |
|---|---|---|
| Nơi chạy | VM, bare metal, container hoặc pod riêng | Workload trong Kubernetes |
| Nguồn cấu hình route | File Nginx/config management | Ingress/API resource và extension |
| Backend discovery | DNS, file config hoặc service discovery | Service/EndpointSlice |
| Reload/config reconcile | Đội vận hành chủ động | Controller tự reconcile |
| TLS Secret | File/secret manager/PKI | Kubernetes Secret và controller integration |
| Routing nâng cao | Directive Nginx trực tiếp | Annotation/CRD/Gateway API tùy hỗ trợ |
| Multi-tenant | Tách instance hoặc quản lý file/permission | Namespace, RBAC, admission policy, nhiều controller |
| Quan sát | Nginx log/status và host metrics | Controller logs/events/metrics cùng host/container |
| Blast radius | Theo instance và config được phân phối | Có thể ảnh hưởng nhiều Ingress cùng controller |
| Phù hợp nhất | Edge proxy, legacy, non-Kubernetes, cấu hình chuyên biệt | North-south HTTP/HTTPS vào workload Kubernetes |

### 12.4. Mô hình kết hợp

Không bắt buộc chọn duy nhất một mô hình cho toàn tổ chức. Ví dụ:
- Nginx standalone tại edge xử lý public TLS, WAF hoặc routing cấp tổ chức.
- Ingress Controller trong cluster định tuyến tới từng Service.
- Một Nginx nội bộ làm reverse proxy cho legacy backend mà không đưa chúng vào Kubernetes.
- Nhiều Ingress Controller tách theo trust boundary hoặc loại workload.

Nếu dùng nhiều lớp, xác định owner cho từng host/path, TLS hop, forwarded headers, timeout, health check và log correlation. Mỗi lớp cần có mục đích rõ ràng; tránh proxy chồng tầng mà không biết lớp nào chịu trách nhiệm khi request lỗi.

## 13. Quy trình chuyển từ Nginx standalone sang Ingress Controller

### 13.1. Kiểm kê cấu hình hiện tại

Trước khi chuyển, xuất cấu hình đang chạy bằng `nginx -T` và lập inventory:
- Virtual host, server_name, listener và certificate.
- Location, path matching, rewrite và redirect.
- Upstream, thuật toán load balancing, keepalive và DNS.
- Forwarded headers, client IP và trusted proxy.
- Authentication, authorization, allow/deny và rate limit.
- Timeout, body size, buffering, cache.
- WebSocket, gRPC, TCP/UDP nếu có.
- Access/error log, metrics, health check và alert.
- Các directive riêng không có trường tương đương trong Ingress API.

Không chỉ đọc file chính; include có thể chứa phần quan trọng của cấu hình.

### 13.2. Phân loại phần có thể chuyển và phần cần thiết kế lại

Với mỗi directive/behavior, đánh dấu:
1. Có trường tương đương trong Ingress API chuẩn.
2. Có annotation/ConfigMap/CRD được controller hỗ trợ.
3. Cần Gateway API hoặc một API mở rộng khác.
4. Nên giữ ở Nginx standalone.
5. Có thể loại bỏ vì không còn cần thiết.

Không cố chuyển từng directive một cách máy móc. Mục tiêu là giữ đúng behavior và security contract của ứng dụng.

### 13.3. Chuẩn bị controller và policy

Trước khi tạo route:
- Xác định implementation, image và version controller.
- Tạo IngressClass rõ ràng.
- Thiết lập controller Service và external load balancer.
- Cấu hình replicas, resources, probes, disruption budget và network policy.
- Phân quyền RBAC/admission cho host, namespace, annotations và Secret.
- Cấu hình trusted proxy/source IP theo topology.
- Thiết lập log, metrics, alert và runbook.
- Chuẩn bị quy trình certificate và TLS rotation.

Không cho controller nhận mọi Ingress trong cluster nếu platform chưa xác định ownership và policy.

### 13.4. Chuyển route và kiểm thử trước cutover

Tạo Service/EndpointSlice và Ingress cho từng ứng dụng. Kiểm tra:
- Host/path/pathType có tương đương behavior cũ.
- Service port, selector, readiness và endpoint.
- Rewrite, forwarded headers và scheme.
- TLS certificate, SNI và backend protocol.
- Authentication, access control, rate limit và body size.
- Timeout, buffering, WebSocket/gRPC.
- Cache, log và metric.
- Request lạ, path không khớp và backend không sẵn sàng.

Có thể dùng hostname thử nghiệm hoặc gửi request với Host/SNI phù hợp tới IP controller trước khi đổi DNS. Dùng dữ liệu test an toàn và xác nhận cả response lẫn log/backend trace.

### 13.5. Cutover và rollback

Một kế hoạch cutover nên:
1. Hạ DNS TTL trước thời điểm chuyển nếu DNS là cơ chế chuyển traffic.
2. Xác nhận controller đã Ready và load balancer health check xanh.
3. Kiểm tra route/TLS từ nhiều network location.
4. Chuyển một nhóm hostname hoặc một tỷ lệ traffic nhỏ trước nếu hạ tầng hỗ trợ.
5. Theo dõi 4xx/5xx, latency, upstream retry, certificate và backend saturation.
6. Mở rộng traffic khi các chỉ số đạt mục tiêu.
7. Giữ cấu hình standalone cũ và đường rollback đã thử.

Rollback phải khôi phục cả routing, DNS/LB, certificate và forwarded headers. Không xóa Nginx cũ ngay khi DNS vừa đổi; chờ hết thời gian cache/TTL và xác nhận không còn traffic đáng kể.

### 13.6. Tránh chạy hai owner cho cùng route

Trong giai đoạn chuyển tiếp, hai proxy có thể cùng tồn tại nhưng không nên cùng sửa một nguồn cấu hình hoặc cùng nhận traffic không kiểm soát. Ghi rõ:
- Hostname nào đã chuyển.
- DNS/LB đang trỏ tới đâu.
- Proxy nào là owner.
- Ai có quyền thay route.
- Khi nào được decommission cấu hình cũ.

## 14. Lab: so sánh hai cách khai báo cùng một route

### 14.1. Mục tiêu

Triển khai cùng một behavior đơn giản theo hai mô hình:
- Nginx standalone: virtual host `/api/` proxy tới backend.
- Kubernetes: Ingress host/path chuyển tới Service backend.

Quan sát ai sở hữu cấu hình, cách backend discovery thay đổi và cách kiểm tra sau khi cập nhật.

### 14.2. Cấu hình standalone

~~~nginx
upstream demo_api {
    server 127.0.0.1:8080;
}

server {
    listen 80;
    server_name demo.example.test;

    location ^~ /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://demo_api;
    }
}
~~~

Đội vận hành sở hữu file config, địa chỉ upstream và reload. Kiểm tra bằng `nginx -t`, reload theo cách quản lý service của môi trường và gọi hostname thử nghiệm.

### 14.3. Cấu hình Kubernetes

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: demo-api
  namespace: demo
spec:
  selector:
    app: demo-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-api
  namespace: demo
spec:
  ingressClassName: nginx
  rules:
    - host: demo.example.test
      http:
        paths:
          - path: /api/
            pathType: Prefix
            backend:
              service:
                name: demo-api
                port:
                  number: 8080
~~~

Manifest chỉ là ví dụ; cần có Deployment/Pod mang label `app: demo-api`, Service port phù hợp và IngressClass được controller cài đặt cung cấp.

### 14.4. Thử thay backend

Ở standalone, thay upstream address hoặc cập nhật service discovery rồi kiểm tra/reload Nginx theo quy trình.

Ở Kubernetes, rollout Deployment và quan sát EndpointSlice thay đổi. Ingress vẫn tham chiếu cùng Service; controller theo dõi endpoint mới theo cơ chế của nó. Không sửa Pod IP trong Ingress.

### 14.5. Quan sát và ghi nhận

So sánh:
- Nguồn cấu hình và người có quyền thay đổi.
- Thời gian từ thay đổi tới lúc route có hiệu lực.
- Cách xác định backend đang nhận traffic.
- Hành vi khi backend không Ready.
- Log và metric ở edge/proxy/backend.
- Cách rollback khi route hoặc certificate sai.

Không cần public service lab ra Internet. Có thể dùng cluster test, hostname nội bộ và certificate lab.

## 15. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ Ingress object tự proxy traffic | Route không hoạt động khi thiếu controller | Kiểm tra controller và IngressClass |
| Dùng nhầm annotation giữa hai Nginx Ingress implementation | Cấu hình bị bỏ qua hoặc có behavior khác | Xác minh image/version và tài liệu đúng sản phẩm |
| Chỉnh trực tiếp nginx.conf trong controller pod | Thay đổi bị ghi đè hoặc mất khi restart | Sửa Ingress/ConfigMap/CRD theo source of truth |
| Tham chiếu nhầm Service port | Upstream connect lỗi | Đối chiếu port, targetPort và EndpointSlice |
| Pod không Ready nhưng vẫn mong nhận traffic | Traffic bị loại hoặc readiness sai | Sửa probe, selector và readiness behavior |
| Dùng Prefix như regex hoặc rewrite | Route/path sai | Kiểm tra pathType và controller-specific rewrite |
| Secret TLS ở namespace khác | Controller không nạp được certificate | Đặt Secret đúng namespace và kiểm tra quyền |
| LB kết thúc TLS nhưng forwarded proto không tin cậy | Redirect loop hoặc cookie không secure | Thiết kế TLS hop và trusted proxy |
| Tin X-Forwarded-For từ mọi nguồn | Giả mạo client IP và né policy | Chỉ trust proxy CIDR, chặn truy cập trực tiếp |
| Bật snippet cho mọi tenant | Mở rộng quyền và tăng blast radius | Tắt hoặc giới hạn bằng policy/RBAC |
| Chỉ có một controller replica | Mất ingress khi pod/node lỗi | Thiết kế HA và failure domain |
| Đổi ConfigMap toàn controller không staging | Nhiều ứng dụng cùng bị ảnh hưởng | Canary, review và rollback |
| Chỉ xem kubectl apply thành công | Controller có thể từ chối cấu hình | Kiểm tra Events, logs và route thực tế |
| Dùng HPA CPU duy nhất | Scale không theo connection/latency | Đánh giá metric theo workload |
| Decommission Nginx cũ ngay sau DNS change | Client cache DNS vẫn gọi endpoint cũ | Chờ TTL, theo dõi traffic và giữ rollback |

## 16. Checklist trước khi đưa vào production

1. Đã ghi rõ Nginx standalone hay Ingress Controller là owner của từng hostname/path?
2. Đã xác định implementation, image, version và IngressClass?
3. Control plane và data plane có được phân biệt trong runbook?
4. Host/path/pathType và rewrite đã được kiểm thử?
5. Service port, targetPort, selector và EndpointSlice đúng?
6. Readiness/liveness probe phù hợp với workload?
7. TLS kết thúc ở đâu và certificate do ai quản lý?
8. Secret, private key và RBAC được bảo vệ?
9. Trusted proxy, source IP và forwarded headers được xác minh?
10. Annotation, ConfigMap, CRD và snippet có policy review?
11. Backend chỉ expose theo network path cần thiết?
12. Rate limit, body size, timeout, buffering và cache phù hợp?
13. WebSocket/gRPC đã được kiểm thử theo đúng controller/version?
14. Controller có đủ replicas, resources, probes và disruption policy?
15. Log/metrics/alerts có đủ status, latency, upstream và tài nguyên?
16. Có dashboard và runbook cho 502/503/504, no endpoints, TLS và config rejection?
17. Thay đổi global đã được thử staging/canary và có rollback?
18. Nếu chuyển từ standalone, DNS/LB cutover và rollback đã được diễn tập?

## 17. Bài tập thực hành và tự kiểm tra

1. Phân biệt Nginx standalone, Ingress API và Ingress Controller.
2. Vì sao tạo Ingress object nhưng không có controller thì traffic không được proxy?
3. Mô tả control plane và data plane trong Nginx Ingress Controller.
4. Phân biệt community Ingress NGINX Controller với NGINX Ingress Controller của NGINX/F5.
5. Vai trò của IngressClass và trường spec.controller là gì?
6. Ánh xạ server_name, location, proxy_pass và upstream sang khái niệm Ingress/Kubernetes tương ứng.
7. Phân biệt pathType Exact, Prefix và ImplementationSpecific.
8. Vì sao Prefix `/api` không khớp `/apix`?
9. Ingress backend tham chiếu Service port hay container targetPort?
10. EndpointSlice và readiness ảnh hưởng routing thế nào?
11. Vì sao không hard-code Pod IP vào cấu hình Ingress?
12. So sánh TLS termination tại external load balancer và tại Ingress Controller.
13. Secret TLS cần nằm ở namespace nào so với Ingress?
14. TLS passthrough hạn chế những khả năng HTTP nào?
15. Khi nào cần TLS từ Nginx/Ingress tới backend?
16. Vì sao annotation không phải Kubernetes Ingress API chuẩn?
17. ConfigMap controller-wide có blast radius như thế nào?
18. Vì sao snippet directives có rủi ro trong cluster multi-tenant?
19. Giải thích source IP có thể thay đổi qua externalTrafficPolicy Cluster/Local.
20. Vì sao chỉ tin X-Forwarded-For từ trusted proxy?
21. So sánh Service/EndpointSlice discovery với upstream server list trong standalone.
22. Sticky session có lợi ích và nhược điểm gì khi Pod rollout?
23. Thiết kế HA cho Ingress Controller cần quan tâm những failure domain nào?
24. Vì sao kubectl apply thành công không chứng minh route đã hoạt động?
25. Lập kế hoạch chuyển một virtual host standalone sang Ingress Controller gồm kiểm kê, test, cutover và rollback.

Khi hoàn tất lab, lưu lại **implementation/version**, **IngressClass**, **host/path**, **Service/EndpointSlice**, **TLS termination point**, **trusted proxy**, **status/latency**, **controller event/log** và kết quả rollback test. Mục tiêu là xác định rõ nguồn cấu hình có thẩm quyền, bảo vệ được ranh giới quản trị và chứng minh traffic thực tế đi đúng đường đã thiết kế.

## 18. Tài liệu tham khảo

- [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/)
- [Kubernetes IngressClass](https://kubernetes.io/docs/concepts/services-networking/ingress/#ingress-class)
- [Kubernetes Gateway API](https://gateway-api.sigs.k8s.io/)
- [NGINX documentation](https://nginx.org/en/docs/)
- [NGINX Ingress Controller documentation](https://docs.nginx.com/nginx-ingress-controller/)
- [Community Ingress NGINX documentation](https://kubernetes.github.io/ingress-nginx/)
