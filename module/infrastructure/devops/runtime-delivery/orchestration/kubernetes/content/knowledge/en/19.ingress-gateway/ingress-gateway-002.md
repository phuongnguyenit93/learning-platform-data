# Ingress resource, IngressClass và yêu cầu có ingress controller

## 1. Vấn đề: tạo Ingress thành công nhưng website vẫn không truy cập được

Một ứng dụng trên Kubernetes có Deployment và Service `ClusterIP` hoạt động bình thường. Nhóm phát triển muốn truy cập qua `https://shop.example.com` nên tạo thêm object `Ingress`, thấy thông báo `created` và cho rằng website đã được đưa ra Internet. Nhưng trình duyệt vẫn timeout; `kubectl get ingress` không có `ADDRESS`, hoặc trả về địa chỉ nhưng HTTP 404/503.

Vì sao? **Ingress là khai báo tuyến HTTP/HTTPS mong muốn, không phải một reverse proxy đang chạy.** Kubernetes API server lưu tài nguyên Ingress; cần có một **ingress controller** tương thích quan sát và hiện thực các tuyến đó trên hạ tầng mạng thực tế.

Trong chương **Ingress và Gateway** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài học này kết nối cơ chế Pod, Deployment, Service, DNS, TLS, networking, RBAC và vận hành an toàn theo nguyên tắc **trạng thái mong muốn**.

Sau bài học, bạn có thể:

1. Mô tả vai trò riêng của **Ingress resource**, **IngressClass** và **ingress controller**.
2. Đọc/viết Ingress API `networking.k8s.io/v1` với host, path, `pathType`, Service backend, default backend và TLS.
3. Giải thích ý nghĩa `ingressClassName`, `IngressClass.spec.controller`, default class và chú thích class cũ.
4. Chỉ ra các thành phần phải có để client ngoài cluster đi được tới Pod: DNS → IP/load balancer → ingress controller → Service backend → Pod.
5. Phân biệt ứng xử chuẩn của Ingress với annotation/tính năng **phụ thuộc controller**, như rewrite, authentication, redirect và rate limiting.
6. Chẩn đoán Ingress được API chấp nhận nhưng không có controller, không có địa chỉ công bố, backend lỗi hoặc TLS sai.
7. Thực hành một lab có hai hostname và hai backend tách biệt, chỉ sử dụng **ingress controller đã tồn tại** trên cluster lab.
8. Đánh giá khi nào Ingress đáp ứng đủ nhu cầu và khi nào nên tìm hiểu Gateway API, thay vì cố nhồi các tính năng phi chuẩn vào annotation.

> **Phạm vi an toàn:** Các hostname `*.example` trong bài chỉ dùng để học; không có DNS/certificate public thật. Lab không tự cài ingress controller, không tạo/sửa IngressClass cấp cluster, không thay firewall, load balancer, node hay DNS production. Khi cluster không có controller phù hợp, dừng ở thao tác đọc và phân tích manifest.

## 2. Ba thành phần dễ bị nhầm: Ingress, IngressClass, controller

### 2.1. Ingress resource: luật định tuyến ở cấp API

`Ingress` là tài nguyên **namespaced** của Kubernetes, thường khai báo:

- Client yêu cầu hostname nào?
- URL path nào được chuyển đến Service nào?
- Tên/cổng Service backend ra sao?
- Có TLS termination và Secret chứng chỉ tương ứng không?
- Nếu không khớp rule nào, có default backend không?

Một Ingress **không tự**:

- Chạy NGINX/Envoy/HAProxy hoặc một proxy khác.
- Tạo Pod cho ứng dụng, mở cổng 80/443 trên Internet hay cấp địa chỉ public.
- Tạo DNS record, certificate, Secret TLS hoặc chính sách WAF.
- Sửa Service backend đang `ClusterIP` thành `LoadBalancer`.
- Bảo đảm một controller nào đó sẽ nhận và xử lý rule.

### 2.2. IngressClass: định danh lớp controller

`IngressClass` là resource **cấp cluster**. Nó chỉ ra **loại controller** nào được kỳ vọng xử lý Ingress tham chiếu class đó, thông qua `spec.controller` và có thể có `spec.parameters` phụ thuộc controller.

Ví dụ **minh họa, không apply**:

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: public-web
spec:
  controller: example.com/ingress-controller
```

`example.com/ingress-controller` chỉ là tên định danh giả. Muốn Ingress thực sự hoạt động, trong cluster phải có controller được cấu hình nhận class này. **Tạo IngressClass không tự cài ingress controller.**

### 2.3. Ingress controller: hiện thực trạng thái mong muốn

Ingress controller là phần mềm hoặc dịch vụ tích hợp cloud liên tục quan sát API và cấu hình đường đi HTTP/HTTPS tương ứng. Một số triển khai chạy trong cluster bằng Deployment/DaemonSet và có Service để nhận traffic; một số khác điều phối load balancer/proxy do nhà cung cấp quản lý.

Controller có thể:

1. Quan sát các Ingress mà nó được cấu hình quản lý.
2. Đọc IngressClass, Service, EndpointSlice, Secret TLS và các tài nguyên cần thiết khác.
3. Xây cấu hình route, virtual host, upstream/backends và chứng chỉ.
4. Điều chỉnh reverse proxy hoặc load balancer thuộc phạm vi sở hữu.
5. Công bố status/Events/metrics để báo kết quả reconcile, theo khả năng sản phẩm.
6. Reconcile lại khi Ingress, Service, endpoint hoặc TLS Secret thay đổi.

Controller có thể chạy và vẫn **không** xử lý một Ingress nếu `ingressClassName` không khớp, namespace bị giới hạn, RBAC thiếu hoặc rule không được controller hỗ trợ.

### 2.4. Bảng tổng hợp

| Thành phần | Phạm vi Kubernetes | Vai trò | Có tự phục vụ HTTP? |
| --- | --- | --- | --- |
| `Ingress` | Namespace | Định nghĩa host/path/TLS/backend mong muốn | **Không** |
| `IngressClass` | Cluster | Khai báo class và định danh controller xử lý | **Không** |
| **Ingress controller** | Thành phần vận hành, thường trong cluster hoặc cloud | Reconcile và cung cấp ingress datapath/load balancer | **Có, nếu được triển khai/cấu hình đúng** |
| `Service` backend | Namespace | Tên/port ổn định để tìm Pod endpoint | Không tự là HTTP gateway bên ngoài |
| `Deployment/Pod` backend | Namespace | Chạy ứng dụng xử lý request | Có, tại port ứng dụng nếu Ready |
| DNS public/private | Ngoài hoặc tích hợp cluster | Trỏ hostname tới địa chỉ có thể truy cập | Không xử lý app request |
| TLS Secret | Namespace | Giữ cert/private key cho termination khi controller hỗ trợ | Không tự cấp chứng chỉ |

**Câu chốt:** Ingress = *khai báo*, IngressClass = *chỉ định lớp xử lý*, ingress controller = *thành phần thực thi*.

## 3. Đường đi request: client đến backend

### 3.1. Kiến trúc điển hình

```mermaid
flowchart LR
    B["Client: GET https://shop.example.com/"] --> DNS["DNS: shop.example.com -> ingress endpoint"]
    DNS --> LB["External LB / public IP / private VIP"]
    LB --> CTRL["Ingress controller / reverse proxy"]
    CTRL --> SVC["Service shop-web:80"]
    SVC --> ES["EndpointSlice: các Pod Ready"]
    ES --> POD["Backend Pod:8080"]
    API["Ingress + IngressClass + TLS Secret"] -. "controller reconcile" .-> CTRL
```

Không phải mọi request thực sự **đi qua một Pod ingress controller**: với một số cloud controller, resource Ingress khiến provider tạo/cấu hình LB trực tiếp, còn controller làm việc chủ yếu ở control plane. Sơ đồ là **một đường logic phổ biến**, không phải topology vật lý bắt buộc.

### 3.2. Control plane và data plane

- **Control plane:** Kubernetes API lưu Ingress/Service/EndpointSlice/Secret; ingress controller reconcile và cập nhật cấu hình.
- **Data plane:** Client gửi gói TCP/TLS/HTTP tới địa chỉ ingress đã công bố; reverse proxy/LB chọn backend và chuyển request.
- **Backend application:** Pod xử lý HTTP; readiness của Pod và khả năng liên lạc từ ingress datapath tới Service/Pod quyết định kết quả.

Một lệnh `kubectl apply` thành công chủ yếu xác nhận **API chấp nhận cấu hình**. Nó không chứng minh DNS đúng, proxy nhận rule, đường network hoạt động, TLS hợp lệ hoặc backend trả HTTP 200.

### 3.3. Service của ingress controller khác Service của ứng dụng

Hai Service có thể cùng xuất hiện:

| Service | Mục đích | Ví dụ |
| --- | --- | --- |
| **Controller entrypoint Service** | Đưa traffic từ bên ngoài đến proxy/controller nếu mô hình triển khai cần | `LoadBalancer`, `NodePort` hoặc cấu hình khác của nền tảng |
| **Application backend Service** | Trỏ từ route của Ingress tới các Pod xử lý nội dung | Thường là `ClusterIP` |

Không cần đặt mọi Service backend thành `LoadBalancer` khi đã có một controller phù hợp làm điểm vào chung. Điều này giảm số lượng endpoint public và tập trung chính sách HTTP/TLS, nhưng cũng tạo một thành phần quan trọng cần quản lý HA, scaling và bảo mật.

### 3.4. Lỗi ở từng chặng

- DNS sai → client không đến được ingress endpoint.
- LB/entrypoint chưa có hoặc bị firewall chặn → timeout/connection refused.
- Controller không theo dõi class → Ingress không được đưa thành route.
- Rule host/path không khớp → thường trả default backend/404 theo controller.
- Service backend sai tên/cổng hoặc không có endpoint Ready → lỗi upstream, thường 502/503/504 tùy controller.
- NetworkPolicy/route chặn ingress-controller → backend → proxy timeout.
- Chứng chỉ không khớp hostname hoặc thiếu TLS Secret → trình duyệt báo TLS error, hoặc controller dùng chứng chỉ mặc định tùy cấu hình.

Đừng dùng mã HTTP đơn lẻ làm bằng chứng tuyệt đối: phải kết hợp access/error logs, Ingress config, backend readiness và Events.

## 4. Ingress API `networking.k8s.io/v1`

### 4.1. Manifest tối thiểu với một hostname

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web
  namespace: shop
spec:
  ingressClassName: public-web
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-service
                port:
                  number: 80
```

Đây là **manifest khái niệm**, không nên apply trước khi kiểm tra: namespace `shop`, Service `shop-service` và IngressClass `public-web` có tồn tại không; controller nào xử lý; DNS/endpoint nào sẽ dùng.

Các điểm bắt buộc hiểu:

- `apiVersion: networking.k8s.io/v1`: API Ingress ổn định đang dùng.
- `metadata.namespace`: Ingress chỉ tham chiếu backend Service thông thường **trong cùng namespace**.
- `spec.ingressClassName`: tên của một IngressClass hiện có, không phải hostname hay tên Service.
- `rules[].host`: HTTP Host/SNI liên quan routing; không tạo DNS record.
- `paths[].path`: URL path client gửi.
- `pathType`: cách đối sánh đường dẫn; với v1 cần khai báo tường minh.
- `backend.service.name`: tên Service backend.
- `backend.service.port.number` hoặc `.name`: cổng được khai báo trong **Service**, không phải số bất kỳ của container.

### 4.2. Đối sánh hostname

Một Ingress rule có thể khai báo host cụ thể hoặc không có host. Ví dụ:

| `rules[].host` | Ý nghĩa khái quát |
| --- | --- |
| `shop.example.com` | Request có host tương ứng |
| `*.example.com` | Wildcard cho **một nhãn con** như `shop.example.com`, không tự khớp `api.shop.example.com` |
| Không khai báo `host` | Rule có thể nhận HTTP traffic trên các hostname tới ingress entrypoint, tùy rule/path và controller |

Đừng khai báo rule không có host trên ingress dùng chung mà không cân nhắc: nó có thể bắt traffic ngoài dự kiến. **DNS vẫn phải trỏ đến địa chỉ ingress**, bất kể bạn đã khai báo host trên object hay chưa.

### 4.3. `pathType`: `Exact`, `Prefix`, `ImplementationSpecific`

| `pathType` | Ví dụ `path` | Request khớp | Lưu ý |
| --- | --- | --- | --- |
| `Exact` | `/orders` | `/orders` | Khớp chính xác, có phân biệt chữ hoa/chữ thường theo chuẩn path matching |
| `Prefix` | `/orders` | `/orders`, `/orders/1` | Khớp theo **thành phần đường dẫn**, không khớp `/orders-old` |
| `ImplementationSpecific` | `/orders` | Phụ thuộc controller | Có thể được diễn giải như Exact/Prefix hay kiểu khác |
| `Prefix` | `/` | Hầu hết đường dẫn bắt đầu bằng `/` | Có thể dùng làm đường mặc định theo host |

**Quy tắc quan trọng của Prefix:** `/foo/bar` khớp `/foo/bar` và `/foo/bar/baz`, nhưng không khớp `/foo/barbaz`. Tên `Prefix` không có nghĩa chỉ làm so sánh byte-prefix thô.

Nếu nhiều path cùng khớp, theo ngữ nghĩa chuẩn của Ingress, **đường dẫn khớp dài nhất có ưu tiên; nếu độ dài bằng nhau, `Exact` ưu tiên hơn `Prefix`**. Chi tiết xử lý thêm có thể phụ thuộc controller và annotation đã cấu hình.

### 4.4. Route theo path mà không tự rewrite

```yaml
spec:
  ingressClassName: public-web
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: api-service
                port:
                  number: 8080
          - path: /
            pathType: Prefix
            backend:
              service:
                name: frontend-service
                port:
                  name: http
```

Đây là **đoạn trích `spec`**, không phải object YAML đầy đủ. Thông thường, backend `api-service` vẫn thấy path request như `/api/orders`, không tự đổi thành `/orders`. Nếu ứng dụng chỉ xử lý `/orders`, cần:

1. Sửa ứng dụng để nhận prefix `/api`; **hoặc**
2. Dùng tính năng rewrite của controller **cụ thể** sau khi đọc đúng tài liệu phiên bản và kiểm thử.

Không đưa annotation rewrite của một ingress controller vào mọi manifest rồi giả định nó thuộc Kubernetes Ingress API chuẩn.

### 4.5. Default backend

Một Ingress có thể khai báo `spec.defaultBackend` để nhận request không khớp rule nào, tùy hành vi controller:

```yaml
spec:
  ingressClassName: public-web
  defaultBackend:
    service:
      name: fallback-web
      port:
        number: 80
```

Nếu không khai báo default backend, nhiều controller có default behavior riêng (ví dụ trả 404). Đừng mặc định nó phải trả về một trang cụ thể.

Backend mặc định cũng phải là backend hợp lệ và cùng namespace khi dùng `service.name`. Đừng dùng default backend như cách bỏ qua ràng buộc namespace hoặc expose vô tình một Service nội bộ.

### 4.6. Backend kiểu resource

Bên cạnh `backend.service`, API còn có dạng `backend.resource` để tham chiếu đến một resource cùng namespace theo `apiGroup`/`kind`/`name`. Việc hỗ trợ xử lý loại backend này **phụ thuộc ingress controller**.

Trong các bài lab phổ thông, dùng `backend.service` để có đường đi có thể kiểm chứng bằng Service/EndpointSlice; không coi backend resource là cách phổ quát trỏ thẳng tới Deployment/Pod hay namespace khác.

## 5. IngressClass: điều phối nhiều controller và lựa chọn mặc định

### 5.1. Cơ chế liên kết Ingress với class

```mermaid
flowchart TB
    I1["Ingress A: ingressClassName = public-web"] --> CLASS1["IngressClass public-web"]
    CLASS1 --> CTRL1["Controller có identifier phù hợp"]
    I2["Ingress B: ingressClassName = internal-web"] --> CLASS2["IngressClass internal-web"]
    CLASS2 --> CTRL2["Controller khác hoặc instance cấu hình riêng"]
    I3["Ingress C: không ghi ingressClassName"] --> DEF{"Default IngressClass / hành vi controller"}
```

Tên `public-web` và `internal-web` là tên do nền tảng quy ước. `IngressClass.spec.controller` phải tương thích identifier mà controller có trách nhiệm xử lý.

Ví dụ hai class **khái niệm**, không tự tạo trong cluster đang dùng chung:

```yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: public-web
spec:
  controller: example.com/public-ingress
---
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: internal-web
spec:
  controller: example.com/internal-ingress
```

Cả hai identifier đều **giả**. Việc dùng hai tên khác nhau không tự làm cho hai class có mạng public/private khác nhau. Cần cấu hình controller, listener/LB, network và quyền truy cập tương ứng.

### 5.2. Default IngressClass và admission

Kubernetes hỗ trợ đánh dấu một IngressClass là mặc định bằng annotation:

```yaml
metadata:
  annotations:
    ingressclass.kubernetes.io/is-default-class: "true"
```

Khi một Ingress mới không khai báo `ingressClassName`, API admission có thể điền class mặc định theo cơ chế cluster. Nếu có **nhiều IngressClass đều được đánh dấu default**, việc tạo Ingress **không chỉ định class** có thể bị từ chối vì không xác định mặc định duy nhất.

Đối với hệ nhiều controller/public-private, tốt nhất **khai báo tường minh `spec.ingressClassName`**. Điều này giúp review ranh giới exposure và tránh thay đổi không mong muốn khi cấu hình default của cluster thay đổi.

Một số controller có khả năng xử lý Ingress **không class** qua flag/cấu hình tương thích. Vì thế việc Ingress không có `ingressClassName` không cho phép kết luận chắc chắn nó sẽ bị bỏ qua hoặc chắc chắn được xử lý. Phải xác minh cả admission và chế độ hoạt động của controller.

### 5.3. Annotation class cũ khác `ingressClassName`

Trước Ingress v1, nhiều hệ thống sử dụng:

```yaml
metadata:
  annotations:
    kubernetes.io/ingress.class: some-controller
```

Đây là phương thức **cũ/legacy**; các triển khai có thể vẫn hỗ trợ vì tương thích. Không dùng đồng thời annotation cũ và `spec.ingressClassName` với giá trị khác nhau: controller có thể chọn cách xử lý khác nhau hoặc admission/policy từ chối. Khi viết manifest mới, ưu tiên field chuẩn `spec.ingressClassName` và đọc hướng dẫn migration của controller.

### 5.4. `spec.parameters` không chuẩn hóa toàn bộ cấu hình controller

IngressClass có thể tham chiếu tham số bổ sung bằng `spec.parameters` tới resource do controller định nghĩa, có thể là namespaced hoặc cluster-scoped tùy API. **Schema, quyền truy cập và tác dụng** thuộc về từng controller.

Ví dụ một controller có thể hỗ trợ parameter cho shared/dedicated ingress, nhưng không nên đoán field hoặc tạo CRD giả trên cluster. Tài liệu của chính controller và phiên bản triển khai là nguồn để biết có dùng `parameters` hay không.

### 5.5. Tên class không phải bằng chứng controller đang chạy

Một cluster có thể có IngressClass `public-web` nhưng:

- Controller chưa được cài hoặc đã bị gỡ.
- Controller bị crash, không có leader hoặc không còn quyền watch resource.
- Controller chạy nhưng cấu hình identifier/class không khớp.
- Controller bị giới hạn namespace, bỏ qua Ingress đang xét.
- Cấu hình LB/entrypoint bị thiếu dù controller reconcile thành công.

Vì vậy `kubectl get ingressclass` chỉ là **bước kiểm tra cấu hình**, không phải bài test lưu lượng HTTP thành công.

## 6. Vì sao bắt buộc cần ingress controller?

### 6.1. API object được lưu không có nghĩa có người thực thi

```text
kubectl apply -f ingress.yaml
  -> API server xác nhận schema và RBAC/admission
  -> Ingress object tồn tại trong etcd
  -> Không có controller phù hợp:
       Không có proxy/LB nào buộc phải nhận rule đó
       Status ADDRESS có thể rỗng
       DNS/hostname không tự được cấu hình
       Client không có tuyến HTTP thực tế
```

Ví dụ một Ingress class `unused-web` không có controller đang theo dõi có thể vẫn được API chấp nhận (trừ khi admission policy riêng của cluster yêu cầu khác). Điều này không tạo routing.

Đừng giải quyết bằng cách **đổi `Service.type` sang `NodePort` mà vẫn kỳ vọng host/path routing xuất hiện**. NodePort cung cấp cổng truy cập tới Service; nó không tự hiểu `rules[].host` hoặc `pathType` của Ingress.

### 6.2. Các kiến trúc controller thường gặp

| Kiểu triển khai | Cách nhận traffic | Điều cần vận hành |
| --- | --- | --- |
| Reverse proxy/controller chạy trong cluster | Service `LoadBalancer`, `NodePort` hoặc entrypoint khác, dẫn đến Pod controller | Availability, replicas, resource limits, LB integration, TLS, upgrade |
| Proxy chạy trên node qua DaemonSet/hostNetwork (tùy controller) | Port mạng node và hạ tầng chuyển traffic | Tránh xung đột cổng, node placement, firewall, rollout |
| Cloud load balancer controller | Controller reconcile Ingress thành LB/listeners/rules của nhà cung cấp | IAM, quotas, chi phí, subnet/security group, health checks |
| Nhiều controller public và internal | Mỗi class trỏ tới một datapath/endpoint riêng khi cấu hình đúng | Tách quyền, class, DNS và certificate, ngăn public hóa nhầm |

**Không có một "Ingress controller tích hợp bắt buộc" được Kubernetes mặc định tự cài** cho mọi cluster. Managed Kubernetes, bản phân phối và công cụ local có thể cài controller sẵn hoặc không. Tên/controller phiên bản cụ thể phải lấy từ cluster thực tế.

### 6.3. Controller cần khả năng truy cập API

Tùy giải pháp, controller thường cần quyền đọc/watch Ingress, IngressClass, Service, EndpointSlice và Secret TLS; cũng có thể cần cập nhật status của Ingress hoặc quản lý resource cloud.

RBAC quá thiếu có thể khiến controller không reconcile; RBAC quá rộng có thể làm tăng hậu quả khi controller bị xâm nhập. Cần áp dụng ServiceAccount và quyền tối thiểu theo tài liệu chính thức của controller; không tự cấp `cluster-admin` để chữa lỗi 404.

### 6.4. Controller phải có đường đi đến backend

Ngay cả khi controller đã nhận rule, data plane vẫn cần liên lạc tới backend Pod/Service:

- Service tồn tại và target port đúng.
- EndpointSlice có backend **Ready** theo điều kiện điều phối.
- NetworkPolicy cho phép từ ingress-controller namespace/Pod đến port backend nếu backend bị isolation.
- CNI/Pod routing/Service datapath hoạt động.
- Ứng dụng lắng nghe địa chỉ và port thực tế.

Ingress controller không thể cứu một backend chỉ bind `127.0.0.1` bên trong Pod khi request từ mạng Pod đến địa chỉ Pod IP không vào được.

## 7. Host, path, TLS và DNS: bốn thứ liên hệ nhưng khác nhau

### 7.1. Host trong Ingress khác DNS record

Rule:

```yaml
rules:
  - host: shop.example.com
```

không tạo record `A`/`AAAA`/`CNAME` ngoài DNS. Việc tạo DNS có thể do người vận hành, hạ tầng DNS hoặc một controller riêng (nếu tổ chức triển khai). Đây không phải tính năng mặc định của Ingress resource.

**Trình tự đúng:** xác định ingress entrypoint có thể truy cập → cấu hình DNS trỏ tới endpoint thích hợp → xác minh Host header/tuyến HTTP → thêm TLS và certificate đúng hostname.

### 7.2. TLS termination trong Ingress

Ví dụ cấu hình ở Ingress cùng namespace `shop`:

```yaml
spec:
  ingressClassName: public-web
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-service
                port:
                  number: 80
```

Đây là **trích đoạn spec**, không phải manifest đầy đủ. `shop-tls` thường là Secret kiểu `kubernetes.io/tls` với `tls.crt` và `tls.key` tương ứng, ở **cùng namespace với Ingress**. Certificate phải hợp lệ, chưa hết hạn và có SAN phù hợp hostname.

Ingress API mô tả TLS ở phía client tới ingress termination; với cơ chế thông thường, TLS kết thúc tại ingress controller/LB, sau đó proxy có thể chuyển HTTP tới backend như trên. **TLS từ proxy tới backend, mutual TLS, TLS passthrough và chính sách redirect** phụ thuộc khả năng/cấu hình controller hoặc kiến trúc khác.

Không nhầm việc khai báo `tls.secretName` với **tự cấp certificate**. Nếu có cert-manager/controller certificate được cài, đó là một thành phần khác và cần cấu hình/chính sách riêng.

### 7.3. SNI, Host header và điều kiện trùng hostname

- Khi client kết nối HTTPS, **SNI** giúp endpoint chọn chứng chỉ/virtual host phù hợp.
- HTTP `Host` header (HTTP/2 dùng authority) giúp phân tuyến HTTP.
- TLS certificate phải hợp lệ cho **hostname mà client dùng**, không phải chỉ cho IP LB.
- Kiểm thử HTTP với `curl -H 'Host: ...'` có thể kiểm tra routing theo Host header mà chưa cần DNS public.
- Kiểm thử HTTPS chuẩn cần tên thật có certificate hợp lệ; `curl --resolve host:443:IP https://host/` cho phép điều hướng kết nối mà vẫn giữ SNI và kiểm tra certificate cho host đó.

**Tránh dùng `curl -k` như "giải pháp" production.** Nó bỏ xác minh chứng chỉ, dễ che lỗi cấu hình CA/SAN/expiry hoặc trung gian giả mạo. Chỉ nên xuất hiện trong một chẩn đoán đặc biệt được phê duyệt, không phải bước lab mặc định.

### 7.4. HTTPS redirect không phải hành vi thống nhất của mọi controller

Ingress `tls:` không bảo đảm mọi controller tự redirect HTTP port 80 sang HTTPS port 443 theo cách giống nhau. Có controller bật mặc định hoặc hỗ trợ annotation/policy; có controller yêu cầu khai báo listener/redirect riêng.

Với ứng dụng production, kiểm tra đồng thời:

1. Certificate và SNI.
2. Port 443/TLS listener thực sự được công bố.
3. Hành vi HTTP → HTTPS redirect, status code và tương tác với LB phía trước.
4. Header `X-Forwarded-Proto`, `Forwarded` và trust boundary.
5. Redirect loop do ứng dụng và proxy đều tự ép HTTPS nhưng không thống nhất cách nhận biết giao thức gốc.

## 8. Backend Service, EndpointSlice và readiness

### 8.1. Ingress backend tham chiếu Service port

Giả sử Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: shop-service
  namespace: shop
spec:
  selector:
    app: shop
  ports:
    - name: web
      port: 80
      targetPort: 8080
```

Ingress có thể dùng:

```yaml
backend:
  service:
    name: shop-service
    port:
      name: web
```

Controller dựa trên Service và endpoints để đến các Pod thực. Giá trị `port.name: web` phải khớp **Service port name**, không phải nhất thiết trùng tên container port; nếu dùng `port.number: 80` thì đó là **Service port**, còn `targetPort: 8080` mới trỏ vào cổng ứng dụng.

### 8.2. Service có thể tồn tại nhưng chưa có backend sẵn sàng

```mermaid
flowchart LR
    I["Ingress route"] --> S["Service shop-service:80"]
    S --> E{"EndpointSlice có endpoint Ready?"}
    E -->|Có| P["Pod ứng dụng:8080"]
    E -->|Không| F["Không có upstream phù hợp / lỗi theo controller"]
```

Một số nguyên nhân:

- Service selector không khớp `Pod.metadata.labels`.
- Deployment không có replica Ready vì image pull, crash, startup/readiness probe lỗi.
- Service `targetPort` sai hoặc cổng có tên không được khai báo đúng.
- NetworkPolicy chặn controller tới endpoint.
- Pod đang terminating và endpoints được đánh dấu không sẵn sàng.
- Controller chưa đồng bộ thay đổi EndpointSlice hoặc không có quyền đọc.

Để chẩn đoán, xem **Service, EndpointSlice, Pod readiness và logs controller** theo thứ tự; không chỉ sửa Ingress host/path.

### 8.3. NetworkPolicy: route đúng nhưng lưu lượng vẫn bị chặn

Namespace application và namespace ingress-controller có thể có chính sách riêng. Nếu backend bị ingress isolation, cần policy cho phép kết nối từ danh tính Pod/namespace của controller theo cổng đích.

Quy tắc cụ thể phụ thuộc CNI và selector đang áp dụng. **Không mở toàn bộ inbound namespace chỉ vì Ingress trả 504**; đọc flow/policy logs, xác minh controller thực chạy ở đâu và chỉ cho phép nguồn/cổng cần thiết.

### 8.4. Pod và Service cùng namespace với Ingress không bắt buộc trùng với controller

Ingress `shop/shop-web` và Service `shop/shop-service` ở **cùng namespace `shop`**. Ingress controller có thể chạy ở namespace riêng như `ingress-system` tùy bản phân phối. Điều đó hợp lệ: controller quan sát resources và đưa traffic đến backend qua mạng cluster theo quyền/policy.

Không hiểu nhầm thành yêu cầu "đưa ingress controller vào namespace ứng dụng" hoặc "dùng Service từ namespace khác qua prefix". Với backend Service chuẩn của Ingress, namespace được suy ra từ **Ingress namespace**.

## 9. Nhiều ingress controller: public, internal và rủi ro xung đột

### 9.1. Khi nào cần nhiều lớp?

Một tổ chức có thể dùng:

- `public-web` nhận traffic Internet từ external LB.
- `internal-web` chỉ nhận traffic qua private LB/VPC.
- Controller riêng cho một nhóm workload hoặc vùng tuân thủ đặc biệt.

Điều kiện để tách biệt thực sự là **controller và entrypoint được cấu hình tách**, network policy/ACL, hostname, DNS, RBAC và quyền tạo Ingress thích hợp. Chỉ đổi tên `IngressClass` không tự tạo sự cách ly.

### 9.2. Tránh hai controller tranh một Ingress

Một số controller có mode nhận cả Ingress không class hoặc dùng annotation legacy. Nếu chúng cùng nhận một resource:

- Hai controller có thể tạo cấu hình/LB trùng lặp.
- Field `status.loadBalancer` có thể bị các bên ghi cạnh tranh.
- Traffic được đưa vào datapath không đúng nhóm public/private.
- Việc gỡ lỗi trở nên khó vì access logs khác nhau.

Khi cần multi-controller, dùng class tường minh, cấu hình watch/class filter rõ ràng, giới hạn namespace nếu được hỗ trợ và kiểm tra một Ingress chỉ được **controller mong muốn** quản lý.

### 9.3. Default class và quyền tạo Ingress

Ở môi trường nhiều tenant, ai có quyền tạo Ingress công khai có thể có khả năng làm lộ Service nội bộ tới Internet. Vì vậy:

- Quản trị quyền `create/update/patch ingress` theo namespace/team.
- Quản trị IngressClass cấp cluster với đội nền tảng.
- Xác minh namespace nào được dùng public/internal class theo admission policy nếu tổ chức yêu cầu.
- Giới hạn tùy chọn annotation nguy hiểm của controller, ví dụ những tính năng có thể chèn cấu hình proxy trực tiếp.
- Theo dõi route/TLS ownership và phát hiện hostname trùng lặp theo chính sách.
- Tách credential/certificate và không để application team đọc Secret của tenant khác.

RBAC Kubernetes **không tự tạo một chính sách bắt buộc "namespace A chỉ được dùng IngressClass X"**. Muốn hạn chế theo class/hostname, thường cần admission/policy hoặc cơ chế controller bổ sung được thiết kế riêng.

## 10. Ingress so với LoadBalancer Service và Gateway API

### 10.1. Khi nào Ingress phù hợp?

Ingress API phù hợp với định tuyến **HTTP/HTTPS** dựa trên host/path, nơi ingress controller hiện có đủ chức năng cho hệ thống:

- Nhiều host/path dùng một entrypoint HTTP/TLS chung.
- TLS termination tại gateway/reverse proxy.
- Điều hướng tới nhiều Service backend.
- Quan sát HTTP metrics/logs và health upstream qua controller.

Nếu bạn chỉ cần công bố một Service TCP/UDP theo port, `Service.type: LoadBalancer` hoặc giải pháp LB/network phù hợp có thể đơn giản hơn; **Ingress API chuẩn không định nghĩa routing TCP/UDP tùy ý**.

### 10.2. Ingress API có phạm vi và giới hạn

Ingress là API ổn định trong Kubernetes nhưng **bộ tính năng Ingress API đã được đóng băng**; việc bổ sung các khả năng routing hiện đại được định hướng qua các API phù hợp hơn như **Gateway API**. Điều này **không có nghĩa** Ingress đã bị xóa hoặc không dùng được.

Những tính năng không được chuẩn hóa toàn diện trong Ingress cơ bản:

- Header-based matching/weighted traffic splitting phức tạp.
- Redirect/rewrite nâng cao.
- Cross-namespace delegation và phân quyền route cho nhiều nhóm.
- TCP/UDP routing.
- TLS policy phức tạp, authentication, rate limiting, WAF.
- Chính sách traffic nâng cao và phân quyền người sở hữu gateway/route.

Nhiều controller cung cấp annotation hoặc CRD riêng để bù vào phần thiếu; đổi lại **portability giảm** và hành vi phụ thuộc nhà cung cấp/phiên bản.

### 10.3. Gateway API khác gì ở mức khái niệm?

Gateway API tách các vai trò/lớp như `GatewayClass`, `Gateway` và `HTTPRoute`:

| Ingress | Gateway API (khái niệm) |
| --- | --- |
| `IngressClass` | `GatewayClass` định danh class implementation |
| `Ingress` chứa rule host/path và TLS ở một object | `Gateway` mô tả listener/điểm vào, `HTTPRoute` mô tả route gắn listener |
| Cross-namespace backend và chia quyền có giới hạn trong Ingress chuẩn | Có các cơ chế delegation/reference có kiểm soát trong Gateway API khi implementation hỗ trợ |
| Tính năng nâng cao thường qua annotation/CRD | Có mô hình mở rộng chức năng HTTP routing rõ hơn trong API phù hợp |
| Cần ingress controller | Cần Gateway API controller tương thích; **không tự hoạt động** nếu chỉ tạo CRD/route |

Không nên đổi ngay mọi Ingress sang Gateway API chỉ vì nó mới hơn. Cần kiểm tra controller, feature support, trạng thái phiên bản API, SLO, migration path và quyền tổ chức.

## 11. Lab A: nhận diện IngressClass và ingress controller đang có (chỉ đọc)

Bài lab **không giả định cluster có controller**. Mục đích là đưa ra quyết định có thể tiếp tục lab định tuyến hay không trước khi tạo route.

### 11.1. Điều kiện thực hành

- Có `kubectl` và một cluster **dev/lab được phép sử dụng**, không phải production.
- Có quyền đọc IngressClass; đọc namespace controller/kube-system là tùy RBAC.
- Các ví dụ dùng context `kind-lab-k8s`: **thay bằng context thật của cluster lab** nếu khác.
- Không tự cài ingress controller, sửa IngressClass hoặc cấp cluster-admin trong bài học này.

Kiểm tra context và kết nối:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s auth can-i list ingressclasses
```

Nếu không có quyền `list ingressclasses`, hỏi đội nền tảng class và ingress controller được phê duyệt; không nâng quyền chỉ để làm lab.

### 11.2. Tìm class hiện hữu

```bash
kubectl --context=kind-lab-k8s get ingressclasses -o wide
kubectl --context=kind-lab-k8s get ingressclasses -o yaml
```

Đọc:

- `metadata.name`: giá trị dự kiến đặt trong `ingressClassName`.
- `spec.controller`: identifier của controller.
- `metadata.annotations["ingressclass.kubernetes.io/is-default-class"]`: class mặc định nếu có.
- `spec.parameters`: resource tham số nếu class được cấu hình như vậy.

**Không tự kết luận controller đang khỏe chỉ vì class tồn tại.** Cần có tài liệu/quan sát từ đội nền tảng về controller, datapath và endpoint.

### 11.3. Kiểm tra controller theo quyền có sẵn

Nếu RBAC cho phép đọc namespace hệ thống:

```bash
kubectl --context=kind-lab-k8s -n kube-system get deployments,daemonsets,pods
kubectl --context=kind-lab-k8s -n kube-system get services
```

**Đây chỉ là một điểm tham khảo.** Controller có thể nằm ở namespace khác (hoặc ngoài cluster nếu là managed cloud); việc không nhìn thấy tại `kube-system` không chứng minh nó không tồn tại.

Bạn cần ghi lại những dữ kiện **được xác minh**:

```text
LAB_CONTEXT       = context dev/lab đã xác nhận
INGRESS_CLASS     = tên IngressClass thật được phê duyệt
CLASS_CONTROLLER  = spec.controller của class
CONTROLLER_STATUS = controller tương ứng có chạy/reconcile không
ENTRYPOINT        = địa chỉ IP/DNS hoặc Service của controller được phép dùng
BACKEND_ACCESS    = controller có thể đến Service/Pod trong namespace lab không
```

Nếu thiếu class hoặc controller phù hợp, **dừng lab live** ở đây; có thể đọc các manifest phần sau nhưng không tự tạo IngressClass/privileged controller hay sửa LB production.

## 12. Lab B: hai backend và một Ingress định tuyến theo hostname

Lab này **chỉ thực hiện** khi lab A xác nhận ingress controller hoạt động và được phép dùng một IngressClass. Dùng hai Deployment nginx trả nội dung HTML khác nhau để dễ kiểm tra, với hai Service `ClusterIP`. Không cần certificate hay public DNS vì kiểm thử HTTP bằng `Host` header trên entrypoint thử nghiệm.

### 12.1. Chuẩn bị namespace

Bạn cần quyền tạo Namespace, ConfigMap, Deployment, Service và Ingress trong cluster lab, cùng image `nginx:stable-alpine` có thể pull.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s create namespace ingress-demo
kubectl --context=kind-lab-k8s -n ingress-demo auth can-i create deployments
kubectl --context=kind-lab-k8s -n ingress-demo auth can-i create services
kubectl --context=kind-lab-k8s -n ingress-demo auth can-i create ingresses
```

Nếu `ingress-demo` đã tồn tại, dừng lại và kiểm tra owner/tài nguyên; không ghi đè namespace dùng chung.

### 12.2. Tạo hai backend tách biệt

Lưu file `ingress-backends.yaml` với **sáu object**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: blue-html
  namespace: ingress-demo
data:
  index.html: |
    <html><body>BLUE BACKEND</body></html>
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: green-html
  namespace: ingress-demo
data:
  index.html: |
    <html><body>GREEN BACKEND</body></html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-blue
  namespace: ingress-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-blue
  template:
    metadata:
      labels:
        app: web-blue
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: html
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html
          configMap:
            name: blue-html
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-green
  namespace: ingress-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-green
  template:
    metadata:
      labels:
        app: web-green
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: html
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html
          configMap:
            name: green-html
---
apiVersion: v1
kind: Service
metadata:
  name: web-blue
  namespace: ingress-demo
spec:
  type: ClusterIP
  selector:
    app: web-blue
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-green
  namespace: ingress-demo
spec:
  type: ClusterIP
  selector:
    app: web-green
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Tại sao ví dụ này kiểm thử được?**

- Mỗi Deployment có selector riêng và một Pod nginx trả trang riêng.
- Mỗi ConfigMap cung cấp một file `index.html`; mount ở thư mục tài liệu của nginx làm nội dung trả về có thể phân biệt.
- Cả hai Service là `ClusterIP`, không tự mở Internet.
- Ingress sẽ dùng **Service port 80**, port này chuyển tới named container port `http`.
- Readiness kiểm tra `GET /` từ kubelet, giúp Service chỉ chọn Pod backend sẵn sàng theo điều kiện của Kubernetes.

Áp dụng manifest trước khi tạo Ingress:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f ingress-backends.yaml
kubectl --context=kind-lab-k8s apply -f ingress-backends.yaml
kubectl --context=kind-lab-k8s -n ingress-demo \
  rollout status deployment/web-blue --timeout=180s
kubectl --context=kind-lab-k8s -n ingress-demo \
  rollout status deployment/web-green --timeout=180s
kubectl --context=kind-lab-k8s -n ingress-demo \
  get deployments,pods,services -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-blue
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-green
```

Nếu nginx chưa Ready hoặc EndpointSlice chưa có backend phù hợp, xử lý Pod/Service trước; không vội tạo Ingress rồi kết luận controller lỗi.

### 12.3. Tạo Ingress có hai hostname

Lưu `ingress-hosts.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: host-routing-demo
  namespace: ingress-demo
spec:
  ingressClassName: REPLACE_WITH_APPROVED_CLASS
  rules:
    - host: blue.apps.example
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-blue
                port:
                  number: 80
    - host: green.apps.example
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-green
                port:
                  number: 80
```

**Trước khi áp dụng**, thay `REPLACE_WITH_APPROVED_CLASS` bằng **`IngressClass.metadata.name` đã được xác nhận ở lab A**. Không dùng tên `spec.controller` làm giá trị của `ingressClassName`; đây là hai trường khác nhau.

Hostname `blue.apps.example` và `green.apps.example` chỉ dùng để kiểm thử Host header; không cần tạo DNS public hoặc TLS Secret cho bài lab HTTP này. Không đặt tên hostname thuộc production nếu không có quyền dùng.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f ingress-hosts.yaml
kubectl --context=kind-lab-k8s apply -f ingress-hosts.yaml
kubectl --context=kind-lab-k8s -n ingress-demo \
  get ingress host-routing-demo -o yaml
kubectl --context=kind-lab-k8s -n ingress-demo \
  describe ingress host-routing-demo
```

`--dry-run=server` chỉ kiểm tra API/admission; nó **không chứng minh** IngressClass có controller healthy hoặc đường HTTP đã hoạt động. Đọc Events/status và quan sát từ controller theo quyền cho phép.

### 12.4. Kiểm tra đường ingress bằng Host header

Chỉ khi đã xác nhận **ingress entrypoint thật sự có thể truy cập từ môi trường thử nghiệm**, dùng địa chỉ từ đội nền tảng hoặc `status.loadBalancer.ingress` nếu controller có công bố.

Ví dụ nếu có **IP truy cập được**, thay `INGRESS_IP` bằng địa chỉ thật đã xác minh:

```bash
curl --connect-timeout 5 -m 15 \
  -H 'Host: blue.apps.example' http://INGRESS_IP/
curl --connect-timeout 5 -m 15 \
  -H 'Host: green.apps.example' http://INGRESS_IP/
```

Kỳ vọng phản hồi lần lượt chứa `BLUE BACKEND` và `GREEN BACKEND`. Lệnh kiểm thử bằng HTTP chỉ phù hợp với một entrypoint **lab** cho phép HTTP port 80; nếu controller chỉ nhận HTTPS, cần dùng một hostname/certificate thật hoặc cách thử theo chính sách TLS của nền tảng.

Nếu ingress entrypoint là **DNS hostname** của LB, thay `INGRESS_IP` bằng DNS endpoint được phép truy cập; tham số Host header vẫn quyết định rule HTTP. Nếu controller không công bố ADDRESS hoặc không có endpoint reachable, **không tự cấp public IP** hoặc sửa controller Service để cố chạy lab.

Trên cluster chỉ có endpoint nội bộ, một lựa chọn thay thế là kiểm thử từ client đã có đường vào mạng riêng hoặc sử dụng port-forward tới **Service entrypoint của controller đã xác minh**, nếu RBAC và kiến trúc controller cho phép. Không đoán tên Service/namespace controller.

### 12.5. Phân biệt lỗi backend và lỗi ingress

Nếu `curl` không trả đúng trang:

1. Đọc `kubectl get ingress` và `describe ingress` để kiểm tra class, host và path.
2. Xác nhận controller thực sự theo dõi class và có endpoint phục vụ HTTP.
3. Đọc `kubectl get svc` và EndpointSlice của hai backend.
4. Kiểm tra Pod backend `Ready` và nginx logs.
5. Thử Service từ một Pod client trong cluster **nếu được phép** để tách lỗi backend khỏi ingress.
6. Kiểm tra NetworkPolicy giữa controller và namespace `ingress-demo`.
7. Đọc access/error logs của controller qua đội nền tảng mà **không** tăng quyền tùy tiện.

Nếu HTTP 404 khi Host header là `wrong.apps.example`, điều đó có thể là đúng hành vi không khớp rule. Nếu Host header đúng mà vẫn 404, kiểm tra controller/class, cấu hình route và path; không kết luận chỉ vì Status `ADDRESS` có giá trị.

## 13. Lab C (tùy chọn): TLS và cách kiểm chứng đúng hostname

Không dùng TLS Secret giả để tuyên bố cấu hình TLS đã hoạt động. Phần này chỉ thực hiện khi có **hostname lab thật**, DNS/endpoint phù hợp và certificate được cấp qua quy trình an toàn.

### 13.1. Yêu cầu về TLS Secret

Tạo/đồng bộ Secret kiểu `kubernetes.io/tls` trong **namespace `ingress-demo`**, do công cụ certificate management hoặc người được cấp quyền thực hiện. Secret phải có:

- `tls.crt`: certificate chain phù hợp hostname, chưa hết hạn.
- `tls.key`: private key tương ứng, **không được đưa lên Git, chat hay log**.
- Quyền đọc Secret giới hạn cho người và controller cần thiết.

Không cần xuất `Secret.data` hay dán private key vào terminal để kiểm tra. Nếu cert-manager được cài, có thể dùng resource và workflow cấp chứng chỉ của tổ chức; **Ingress API không tự cấp cert**.

### 13.2. Thêm TLS block vào Ingress

Ví dụ dùng hostname **đã được sở hữu/cấp cert hợp lệ** `blue.lab.example.org`; đây chỉ là placeholder, hãy thay bằng tên thật được cấp phép:

```yaml
spec:
  ingressClassName: REPLACE_WITH_APPROVED_CLASS
  tls:
    - hosts:
        - blue.lab.example.org
      secretName: blue-lab-tls
  rules:
    - host: blue.lab.example.org
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-blue
                port:
                  number: 80
```

Đây là đoạn trích để sửa cấu hình **một host**, không phải Ingress hoàn chỉnh; khi triển khai cần đảm bảo host ở `tls.hosts` khớp với route và certificate SAN.

### 13.3. Kiểm tra HTTPS mà không bỏ qua certificate validation

Với IP ingress thực và hostname có cert hợp lệ:

```bash
curl -v --connect-timeout 5 \
  --resolve blue.lab.example.org:443:INGRESS_IP \
  https://blue.lab.example.org/
```

Thay toàn bộ placeholder. `--resolve` ép kết nối tới IP thử nghiệm mà **giữ hostname ở URL và TLS SNI**, nên có thể kiểm tra chain/certificate cho hostname. **Không dùng `-k` để che lỗi**.

Điều cần ghi nhận: chứng chỉ đúng hostname và thời hạn, HTTP response từ backend, `X-Forwarded-Proto`/redirect nếu áp dụng, controller access logs và mục tiêu SLO.

## 14. Xử lý sự cố: Ingress không có địa chỉ hoặc trả lỗi HTTP

### 14.1. Runbook tám bước

1. **Context/namespace:** Có đang đọc đúng cluster và namespace chứa Ingress không?
2. **Ingress object:** Rule host/path, backend Service port, `ingressClassName` và TLS Secret name đúng không?
3. **IngressClass:** Object có tồn tại, `spec.controller` khớp controller đã triển khai và class có bị tranh chấp default không?
4. **Controller:** Controller có chạy/được cấp quyền watch Ingress/Service/EndpointSlice/Secret, và có nhận resource này không?
5. **Entrypoint:** Có LB/NodePort/private endpoint thật, listener 80/443 và đường từ client tới đó không?
6. **Backend:** Service selector, EndpointSlice Ready, targetPort, app health và network policy từ controller đến Pod đúng không?
7. **DNS/TLS:** DNS trỏ endpoint, HTTP Host header/SNI, certificate chain/SAN/expiry, HTTPS redirect có đúng không?
8. **Sau sửa:** Sửa nguồn manifest/controller policy chính thức, kiểm tra rollout, status, logs, response code và lưu lại nguyên nhân.

### 14.2. Lệnh quan sát không cần xem secret data

Thay context, namespace/tên ứng dụng phù hợp với môi trường đã được phép:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get ingressclasses -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  get ingress host-routing-demo -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  describe ingress host-routing-demo
kubectl --context=kind-lab-k8s -n ingress-demo \
  get service web-blue web-green
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-blue
kubectl --context=kind-lab-k8s -n ingress-demo \
  get endpointslices -l kubernetes.io/service-name=web-green
kubectl --context=kind-lab-k8s -n ingress-demo \
  get pods -o wide
kubectl --context=kind-lab-k8s -n ingress-demo \
  get events --sort-by=.metadata.creationTimestamp
```

Khi không có quyền đọc IngressClass hoặc controller namespace, phối hợp đội nền tảng để lấy trạng thái/class được xác minh. Không yêu cầu cluster-admin nếu quyền đọc tối thiểu có thể đáp ứng.

### 14.3. Bảng triệu chứng và giả thuyết

| Triệu chứng | Nguyên nhân đáng kiểm tra | Bằng chứng |
| --- | --- | --- |
| `kubectl apply` thành công, Ingress không có ADDRESS | Controller không có, class không khớp, chưa reconcile, controller không ghi status, LB chưa cấp | `get ingressclass`, controller status/events, LB resources |
| `IngressClass` có nhưng route không hoạt động | Class không tự triển khai controller; controller crash hoặc cấu hình sai | Controller health/config và quyền RBAC |
| DNS trả NXDOMAIN | Không có DNS record hoặc sai zone | Truy vấn DNS, owner/domain |
| DNS trỏ đúng nhưng TCP timeout | LB/port/firewall/route hoặc listener chưa sẵn sàng | Network path client → ingress entrypoint |
| HTTP 404 | Host/path không khớp, default backend, controller không nhận route hoặc app trả 404 | Host header, route config và access logs |
| HTTP 502 | Upstream không phản hồi đúng/gateway lỗi tùy implementation | Controller error logs, backend health, protocol mismatch |
| HTTP 503 | Không có healthy upstream/Service endpoints hoặc controller unavailable tùy implementation | EndpointSlice, readiness, controller status |
| HTTP 504 | Timeout tới upstream hoặc request xử lý quá lâu tùy implementation | Request timing, network policy, app logs |
| Rule `/api` trả 404 tại backend | App không xử lý prefix, Ingress không rewrite tự động | App routes và cấu hình rewrite controller |
| Service `ClusterIP` dùng được trong Pod nhưng ingress lỗi | Entrypoint/controller/class/network policy tới backend | Controller route, Pod source và ingress metrics |
| HTTPS certificate mismatch | TLS Secret hoặc SAN/hostname/SNI sai | Certificate chain được client kiểm tra, TLS config |
| HTTPS redirect loop | LB/proxy/app bất đồng HTTP/HTTPS, header forwarding | `Location` chain, trusted proxy config |
| Một tenant route ra public ngoài dự kiến | Class/default class không đúng hoặc policy không giới hạn exposure | Ingress spec, LB endpoint, admission policy |
| Ingress bị controller ghi đè | Có nhiều controllers cùng nhận class/classless hoặc GitOps ghi ngược | Controller flags, logs, field ownership và reconcilers |
| Pod Ready nhưng proxy timeout | NetworkPolicy, CNI routing, targetPort hoặc upstream TLS khác | Controller-to-Pod connectivity, Service/EndpointSlice |

**Không gán mã 502/503/504 thành một nguyên nhân tuyệt đối**: mỗi reverse proxy/LB có behavior và error page khác nhau. Cần kiểm tra loại controller, version, config và logs.

### 14.4. Các trạng thái cần hiểu đúng

- `kubectl get ingress` có `ADDRESS`: địa chỉ được công bố ở `status.loadBalancer` nếu controller ghi; **không chứng minh** địa chỉ reachable từ mọi mạng.
- `Ingress ADDRESS` rỗng: có thể controller chưa ghi status hoặc hệ thống dùng endpoint khác; **không tự chứng minh** controller vắng mặt.
- `Service.status.loadBalancer.ingress` rỗng: nếu Service kiểu `LoadBalancer` và cloud đang cấp IP, có thể chưa hoàn tất; với `ClusterIP` thì đừng đợi trường này.
- Pod backend `Ready=True`: chứng minh readiness theo probe, **chưa chứng minh** ingress controller có đường tới backend.
- TLS Secret tồn tại: chưa chứng minh certificate phù hợp SAN, còn hạn hoặc controller đang dùng Secret đó.

## 15. Bảo mật và vận hành an toàn

### 15.1. Ranh giới public/private

Một Ingress class có thể tạo endpoint public tùy controller/LB cấu hình, dẫn đến exposure lớn hơn Service `ClusterIP`. Trước khi mở một host/path, cần hỏi:

1. Hostname/domain được phép sử dụng và ownership?
2. App có thực sự cần truy cập từ Internet không, hay chỉ private VPC?
3. Chứng chỉ TLS do ai cấp/rotate, và ai được đọc Secret?
4. Có xác thực/ủy quyền ở app, rate limiting/WAF ở lớp phù hợp không?
5. Backend có được bảo vệ bằng NetworkPolicy và quy tắc egress/ingress?
6. Access logs có làm lộ token/query string, cookie hoặc thông tin cá nhân không?
7. Controller có giới hạn annotation/snippet độc hại và config injection không?
8. Có cơ chế phát hiện hostname trùng/route hijack giữa tenant không?

TLS termination bảo vệ đường client tới ingress endpoint, không thay thế **authentication, authorization hoặc encryption ở chặng khác**.

### 15.2. Source of truth và GitOps

Giữ Ingress, Service, Deployment, TLS reference và chính sách liên quan trong source of truth được tổ chức phê duyệt. Khi sửa:

- Review thay đổi hostname, path, class, public/private exposure và backend port.
- Dùng dry-run/admission ở môi trường hợp lệ; tránh tạo resource chỉ để xem lỗi.
- Xác nhận IngressClass và controller đang dùng trước rollout.
- Quan sát backend readiness trước khi điều chỉnh traffic.
- Theo dõi access/error logs, request latency và HTTP 4xx/5xx sau apply.
- Có phương án rollback cả route lẫn certificate nếu thay đổi không tương thích.
- Không đổi trực tiếp class của một ingress production mà bỏ qua sự khác biệt giữa các datapath.

### 15.3. Phân quyền cần tách vai trò

| Vai trò | Quyền thường cần | Quyền không nên mặc định cấp |
| --- | --- | --- |
| Application developer | Xem Ingress/Service/Pod trong namespace; sửa route qua pipeline được duyệt | Tạo IngressClass/cluster-admin |
| Platform/ingress operator | Quản controller, class, LB và DNS integration theo chính sách | Đọc dữ liệu nghiệp vụ/secret tenant không cần thiết |
| Security/DNS/cert owner | Quản domain, certificate lifecycle và admission/rules | Tự sửa mọi Deployment ứng dụng |
| Incident responder | Đọc Events, status, logs/metrics cần thiết | Xuất private key hay tắt TLS verification |

Khi một controller cần đọc TLS Secret, cấp quyền theo phạm vi cần thiết và audit. Không nhúng private key vào manifest trong repository công khai hoặc đưa `kubectl get secret -o yaml` vào ticket.

### 15.4. High availability của ingress controller

Ingress là điểm vào chung nên nếu datapath/entrypoint không sẵn sàng, nhiều ứng dụng có thể bị ảnh hưởng. Tùy mô hình:

- Controller Pod/reverse proxy có nhiều replica và phân bố failure domains theo SLO.
- Entry LB có health checks và đủ capacity.
- Route config reconcile có kiểm tra và rollback.
- Metrics: error rate, requests/sec, latency p95/p99, active connections, upstream errors, TLS handshake failures.
- Access logs có retention, privacy masking và sampling phù hợp.
- Nâng controller theo version compatibility và cảnh báo cấu hình/annotation deprecated.

**Không chỉ nhìn Pod controller Ready** để kết luận toàn đường client → ingress → backend đang khỏe. Dùng synthetic HTTP(S) checks thực tế từ vị trí truy cập của người dùng.

## 16. Dọn dẹp lab có kiểm soát

Chỉ dọn sau khi xác minh `ingress-demo` được tạo riêng cho bài, không có workload/dữ liệu của người khác:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n ingress-demo \
  get ingresses,deployments,services,configmaps,pods
kubectl --context=kind-lab-k8s get namespace ingress-demo
```

Nếu namespace hoàn toàn thuộc lab và được phép xóa:

```bash
kubectl --context=kind-lab-k8s delete namespace ingress-demo
```

**Cảnh báo:** Xóa namespace yêu cầu xóa tất cả tài nguyên namespaced bên trong, **không chỉ** hai Deployment/Service và Ingress của bài. Nếu namespace dùng chung, chỉ xóa đúng các resource lab sau khi xác minh ownership. Không xóa ingress controller, IngressClass, Service LoadBalancer cấp controller hay TLS Secret của workload khác.

Nếu bạn đã tạo DNS/certificate **riêng qua một quy trình bên ngoài** cho lab TLS tùy chọn, dọn chúng theo quyền/chính sách của chính hệ thống đó; xóa Kubernetes Ingress không tự xóa mọi DNS record hoặc certificate bên ngoài cluster.

## 17. Bài tập và tình huống vận hành

### Bài 1 — Ingress object tồn tại nhưng không có controller

Bạn chạy `kubectl apply -f ingress.yaml` thành công, IngressClass cũng tồn tại nhưng không có controller phù hợp đang hoạt động. Dự đoán tình trạng HTTP routing, `ADDRESS` và các lệnh/nguồn cần kiểm tra. Vì sao không được coi `apply configured` là triển khai thành công?

### Bài 2 — Chọn đúng IngressClass

Cluster có `public-web` và `internal-web`, nhưng Ingress không có `ingressClassName`. Một class được đánh dấu default. Rủi ro khi app nội bộ dự định dùng private endpoint là gì? Viết rule review/admission cần có và cho biết vì sao default class không tự phân tách mạng.

### Bài 3 — Prefix path không phải byte-prefix

Với `path: /api`, `pathType: Prefix`, xác định request nào khớp: `/api`, `/api/orders`, `/api-old`, `/API`. Nếu đồng thời có `path: /api`, `pathType: Exact`, rule nào được ưu tiên với request `/api`?

### Bài 4 — Backend Service port

Service `orders` khai báo `port: 80` và `targetPort: 8080`. Ingress nên dùng port 80 hay 8080 trong `backend.service.port`? Nếu app chỉ bind `localhost:8080` trong Pod, vì sao route có thể vẫn thất bại?

### Bài 5 — Hai controller cùng xử lý một Ingress

Một controller public và một controller private đều cấu hình nhận Ingress không class. Cả hai ghi `status.loadBalancer` và route cùng hostname khác endpoint. Hãy đề xuất cách phân tách IngressClass, quyền, default behavior và kiểm tra tránh tranh chấp.

### Bài 6 — Host header khác DNS

Bạn chưa tạo DNS record cho `blue.apps.example` nhưng có IP ingress lab. Làm thế nào thử HTTP host routing bằng `curl -H 'Host: ...'`? Kết quả này chứng minh điều gì, và chưa chứng minh điều gì về DNS public và certificate TLS?

### Bài 7 — TLS Secret và SNI

Một Ingress có `tls.hosts: [shop.example.com]` nhưng certificate chỉ hợp lệ cho `api.example.com`. Trình duyệt có thể báo lỗi gì? Giải thích vai trò SAN, SNI, Secret namespace và vì sao không dùng `curl -k` để "khắc phục".

### Bài 8 — 503 khi Deployment vẫn có replicas

Ingress trả 503 trong khi Deployment báo `replicas: 3`. Bạn sẽ xem `readyReplicas`, Service selector, EndpointSlice, `targetPort`, NetworkPolicy và controller error logs theo thứ tự nào? Tại sao desired replicas chưa đủ?

### Bài 9 — Default backend và hostless rule

So sánh Ingress có hostless rule `path: /` với Ingress có `spec.defaultBackend` riêng. Những rủi ro nào có thể xảy ra khi ứng dụng nội bộ dùng shared public ingress và rule nhận mọi host?

### Bài 10 — Khi nào chuyển sang Gateway API?

Một tổ chức cần phân quyền đội nền tảng sở hữu listener, đội ứng dụng sở hữu route, có HTTP header matching và một số backend cross-namespace theo quy tắc chặt chẽ. Vì sao Gateway API đáng để khảo sát? Cần kiểm chứng controller implementation, GatewayClass, HTTPRoute, reference policy và migration behavior nào trước khi chuyển?

### Bài 11 — ADR lựa chọn ingress datapath

Soạn một Architecture Decision Record ngắn:

```text
Context: yêu cầu public/private, HTTPS, hostname, số ứng dụng
Options: Ingress hiện có / Ingress controller khác / Gateway API
Decision: chọn phương án và lý do
Dependencies: controller, class, LB, DNS, TLS, CNI, NetworkPolicy
Security: ownership, RBAC, admission, certificates, rate limit
Validation: end-to-end HTTP/HTTPS, 4xx/5xx, load test, failover
Operations: owner, observability, upgrade, rollback và chi phí
```

Không coi tên IngressClass hay sự tồn tại của Ingress resource là bằng chứng duy nhất cho khả dụng.

## 18. Ghi nhớ trọng tâm

- **Ingress là API khai báo tuyến HTTP/HTTPS**, không phải proxy tự chạy hay load balancer được tự tạo bởi Kubernetes core.
- **IngressClass là cluster-scoped**; `Ingress.spec.ingressClassName` tham chiếu tên IngressClass, còn `IngressClass.spec.controller` định danh implementation/controller.
- **Bắt buộc có ingress controller tương thích** đang chạy và nhận class thì rule mới có cơ hội được hiện thực. Một số cloud controller hiện thực rule trực tiếp trên LB thay vì Pod proxy.
- **DNS, TLS Secret, entrypoint, Service và EndpointSlice là các dependency riêng**. `kubectl apply` thành công hoặc `ADDRESS` có giá trị chưa chứng minh đường HTTP end-to-end hoạt động.
- **`pathType: Exact`/`Prefix` có ngữ nghĩa chuẩn**; rewrite, redirect, auth, rate limit và nhiều tính năng khác phụ thuộc controller/annotation.
- **Backend Service chuẩn phải cùng namespace với Ingress**; controller có thể chạy namespace khác và cần đường network/RBAC tương ứng.
- **Default class và classless Ingress dễ gây nhầm khi có nhiều controller**. Ưu tiên class tường minh, ranh giới public/private được thực thi bằng policy thực tế.
- **Ingress API đã đóng băng tính năng**, nhưng vẫn dùng được. Gateway API là hướng đánh giá cho những bài toán routing/phân quyền phức tạp, không tự hoạt động khi thiếu controller.
- **Vận hành an toàn:** kiểm tra context, controller, class, DNS, TLS, endpoints, policy và logs; không tự cài controller hoặc thay tài nguyên cluster-wide trong lab cơ bản.

### Tài liệu tham khảo

- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [Kubernetes — Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/)
- [Kubernetes — Ingress API reference](https://kubernetes.io/docs/reference/kubernetes-api/service-resources/ingress-v1/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/)
- [Gateway API — Concepts](https://gateway-api.sigs.k8s.io/concepts/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
