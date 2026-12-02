# Phân biệt Service, Ingress và Gateway trong công bố ứng dụng

Một Deployment có hai Pod web hoạt động tốt và một Service `web-api` loại `ClusterIP`. Từ Pod khác trong cluster, lệnh gọi `http://web-api` trả về dữ liệu; nhưng người dùng mở trình duyệt từ Internet lại không truy cập được. Đội vận hành đề xuất ba cách: đổi Service thành `LoadBalancer`, tạo `Ingress` hoặc chuyển sang **Gateway API**. Chúng giống nhau ở mục tiêu đưa lưu lượng tới ứng dụng, nhưng **không phải ba tài nguyên thay thế nhau hoàn toàn**.

**Service** là điểm truy cập mạng ổn định tới các backend, thường là Pod thay đổi liên tục. **Ingress** là API khai báo quy tắc tiếp nhận và định tuyến **HTTP/HTTPS** từ bên ngoài tới Service, nhưng phải có **Ingress controller** thực thi. **Gateway API** là tập API định tuyến thế hệ mới, tách rõ tài nguyên hạ tầng `GatewayClass`/`Gateway` và tài nguyên tuyến `HTTPRoute` cùng các cơ chế phân quyền gắn tuyến. Nó cũng **phải có controller/implementation và dataplane thực tế**, không chỉ có YAML.

Bài thuộc chương **Ingress và Gateway** của mô-đun Kubernetes, tiếp nối Pod, Deployment, Service, DNS, networking, lưu trữ, scheduling, RBAC và autoscaling. Trọng tâm là biết **công bố ứng dụng qua những lớp nào**, triển khai và cập nhật an toàn theo trạng thái mong muốn, đồng thời quan sát và khắc phục sự cố thay vì nhầm lỗi ứng dụng, backend, DNS hay hạ tầng tiếp nhận lưu lượng.

Sau bài học, bạn có thể:

- Phân biệt chính xác trách nhiệm của `Service`, `Ingress`, `IngressClass`, `GatewayClass`, `Gateway` và `HTTPRoute`.
- Mô tả đường request từ trình duyệt, DNS/TLS, external load balancer tới controller/dataplane, Service, EndpointSlice và Pod.
- Chọn `ClusterIP`, `NodePort`, `LoadBalancer`, Ingress hoặc Gateway API theo nhu cầu mạng và giao thức.
- Hiểu cơ chế host/path matching, TLS termination, route attachment, namespace boundary và ReferenceGrant.
- Viết các manifest minh họa chạy được khi **cluster đã có controller phù hợp**, không giả định cài API object là có hệ thống proxy.
- Thực hành kiểm chứng một backend Service rồi công bố qua Ingress hoặc Gateway tùy những thành phần **thực sự có** trong cluster thử nghiệm.
- Phân tích lỗi từ DNS, địa chỉ ngoài, controller, `Accepted`/`Programmed`, `ResolvedRefs`, EndpointSlice, readiness, port đến NetworkPolicy và ứng dụng.

## 1. Bắt đầu từ một câu hỏi: client ở đâu?

Khi nói “công bố ứng dụng”, phải xác định **ai là client và mạng nào có thể đi tới backend**:

| Client và nhu cầu | Điểm truy cập thường phù hợp | Có nhất thiết cần Ingress/Gateway? |
| --- | --- | --- |
| Pod A gọi Pod B trong cùng cluster | Service `ClusterIP` và DNS nội bộ | **Không** |
| Pod ở namespace khác gọi API nội bộ | Service FQDN + NetworkPolicy/authorization | **Không** |
| Người dùng trong mạng doanh nghiệp cần một TCP service | Service `LoadBalancer` nội bộ hoặc cơ chế mạng được quản trị | Không bắt buộc; tùy giao thức |
| Trình duyệt Internet cần `https://shop.example.com` | Ingress controller hoặc Gateway implementation kết hợp IP/LB/DNS/TLS | **Thường có** lớp HTTP gateway |
| Nhiều web app chia sẻ một IP, định tuyến theo hostname/path | Ingress hoặc Gateway API `HTTPRoute` | **Phù hợp** |
| TCP giao thức đặc thù không phải HTTP | Service LB/NodePort hoặc Gateway API route phù hợp khi implementation hỗ trợ | **Ingress HTTP thông thường không phù hợp** |
| Các thành viên database cần khám phá từng Pod | Headless Service/StatefulSet DNS | Không thay thế bằng HTTP Ingress |

**External access không đồng nghĩa Internet public.** Một Ingress controller hoặc Gateway có thể được gắn load balancer **nội bộ**, chỉ mở cho VPN/VPC. Ngược lại, một Service `LoadBalancer` có thể công bố một ứng dụng ra Internet ngay cả khi **không có Ingress hoặc Gateway API**.

### 1.1. Sơ đồ tổng quát

~~~mermaid
flowchart TD
    OUT["Client bên ngoài cluster"] --> DNS["DNS công khai/nội bộ<br/>tùy phạm vi công bố"]
    DNS --> LB["Địa chỉ/VIP/load balancer<br/>hoặc node entrypoint"]
    LB --> EDGE["Ingress controller dataplane<br/>hoặc Gateway dataplane"]
    EDGE --> SVC["Service: web-api:80"]
    IN["Client Pod trong cluster"] --> SVC
    SVC --> EP["EndpointSlice: backend Ready"]
    EP --> P1["Pod A: IP thay đổi"]
    EP --> P2["Pod B: IP thay đổi"]
~~~

Đây là **sơ đồ lớp khái niệm**. Ở triển khai thật, LB có thể chuyển tới controller qua NodePort/ClusterIP, Gateway dataplane có thể nằm trong Pod, node hoặc cloud, và proxy có thể sử dụng thông tin endpoint trực tiếp thay vì tất cả gói tin luôn tuần tự đi qua một VIP Service. Đừng áp một sơ đồ mạng cứng nhắc cho mọi controller.

### 1.2. Hai loại “ổn định” khác nhau

- **Backend Service:** tên Service và ClusterIP thường ổn định **trong vòng đời Service**, dù Pod/IP backend thay đổi.
- **Điểm vào từ ngoài:** tên DNS như `shop.example.com` và listener/địa chỉ được quản lý bởi Ingress/Gateway/LB. Nếu load balancer bị tái tạo hoặc thay IP, DNS và hạ tầng liên quan phải được cập nhật.

Service giải quyết **chọn backend**. Ingress/Gateway giải quyết thêm **ai và bằng cách nào được đưa lưu lượng từ phía ngoài vào những backend ấy**. Không có lớp nào tự bảo đảm ứng dụng không lỗi hoặc dữ liệu được sao chép.

## 2. Bảng so sánh Service, Ingress và Gateway API

| Khía cạnh | Service | Ingress | Gateway API |
| --- | --- | --- | --- |
| Bản chất | Kubernetes API object mô tả Service và cổng/backend | Kubernetes API object mô tả HTTP(S) routing | **Họ API** gồm GatewayClass, Gateway, HTTPRoute và các route type khác |
| Đơn vị quản lý trọng tâm | Điểm truy cập và cân bằng/backend | Quy tắc host/path HTTP tới Service | Tách hạ tầng listener và routing của ứng dụng |
| Protocol cơ bản | TCP/UDP/SCTP theo hỗ trợ của nền tảng | **HTTP/HTTPS**; TLS termination theo controller | HTTPRoute phổ biến; các route khác tùy channel/implementation và protocol |
| Backend điển hình | Pod endpoints từ selector/EndpointSlice | Service name + **Service port** | HTTPRoute backendRef tới **Service port** |
| Địa chỉ nội bộ | ClusterIP/headless hoặc các loại khác | Thường dùng Service phía sau | Thường dùng Service phía sau |
| Địa chỉ bên ngoài | Có thể qua NodePort/LoadBalancer | Do **Ingress controller và hạ tầng** cung cấp | Do **Gateway implementation và hạ tầng** cung cấp |
| Khai báo host/path | Không định tuyến HTTP theo Host/path | `rules.host`/`http.paths` | HTTPRoute `hostnames`/`matches` |
| TLS | Service thường chỉ chuyển traffic transport, app/LB xử lý TLS | `spec.tls` tham chiếu Secret và controller triển khai | Listener Gateway có TLS configuration/certificateRefs khi hỗ trợ |
| Cần controller ngoài các controller Kubernetes thông thường? | Dataplane Service: kube-proxy/CNI/cloud LB tương ứng | **Có Ingress controller** | **Có Gateway API CRDs và Gateway controller** |
| Tách nhóm hạ tầng và nhóm app | Chủ yếu qua RBAC, namespace, quy trình | Có `IngressClass` nhưng phân quyền routing hạn chế hơn | Thiết kế GatewayClass/Gateway/HTTPRoute/ReferenceGrant cho mô hình đa nhóm |
| Status quan sát | Service/EndpointSlice, địa chỉ LB | Ingress status và controller logs/events | Conditions theo Gateway/Route; listener/status/addresses tùy implementation |

**Không dùng quy tắc “Gateway thay Service”.** Trong kiến trúc Gateway API HTTP phổ biến, `HTTPRoute` vẫn gửi lưu lượng tới một **Service**. Ingress cũng vậy. Chúng bổ sung lớp nhận và phân phối traffic **phía trước**, không thay backend discovery của Service.

### 2.1. Ingress API có còn dùng được?

Ingress vẫn là API quen thuộc và được hỗ trợ trong nhiều cluster. Tuy nhiên mô hình Ingress lâu nay được xem là **tương đối ổn định/frozen về mở rộng tính năng**, trong khi Gateway API được phát triển để diễn đạt nhiều tình huống định tuyến và phân quyền rõ ràng hơn. Điều này **không có nghĩa mọi Ingress lập tức ngừng hoạt động** hoặc việc chuyển sang Gateway API luôn là lựa chọn đúng ngay hôm nay.

Khi quyết định chuyển đổi, hãy dựa vào controller, version Kubernetes/Gateway API, loại route thực sự hỗ trợ, khả năng vận hành và quy trình migration của tổ chức; không chỉ dựa vào tên API mới hơn.

## 3. Service: điểm truy cập và danh sách backend, không phải HTTP gateway

Một Service `ClusterIP` thông thường:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-api
spec:
  type: ClusterIP
  selector:
    app: web-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Ứng dụng có các Pod mang nhãn `app=web-api`, container định nghĩa cổng tên `http`, ví dụ `containerPort: 8080`. EndpointSlice controller theo dõi Pod và điều kiện sẵn sàng, sau đó dataplane Service dùng các endpoint phù hợp khi chuyển traffic.

~~~text
Client: http://web-api:80
                 |
              Service
          port: 80/TCP
       targetPort: http
                 |
       EndpointSlice hiện hành
          /              \
      Pod A:8080       Pod B:8080
~~~

### 3.1. Tên Service không tự chọn Deployment cùng tên

Service selector `app=web-api` chọn **Pod labels**, không tìm Deployment tên `web-api` theo quy tắc tự động. Nếu Deployment có Pod label `app=web-server`, Service không chọn được Pod và thường không có endpoint Ready dù bản thân Service vẫn có ClusterIP.

Các trường khác nhau:

| Trường | Vai trò |
| --- | --- |
| `Deployment.spec.selector` | Xác định nhóm Pod do workload controller quản lý |
| `Deployment.spec.template.metadata.labels` | Gắn nhãn thực tế lên Pod mới |
| `Service.spec.selector` | Chọn backend Pod cho Service |
| `Service.spec.ports[].port` | Cổng **client/Ingress/HTTPRoute** dùng để gọi Service |
| `Service.spec.ports[].targetPort` | Cổng đích trên Pod/backend |

**Ingress/Gateway backendRefs trỏ tới Service port, không phải Pod containerPort.** Với Service port 80 chuyển tới Pod port 8080, Ingress hoặc HTTPRoute dùng **80**, không dùng 8080 trừ khi Service thực sự có port 8080.

### 3.2. Service types và công bố ra ngoài

| Type hoặc hình thức | Ý nghĩa | Điều phải kiểm tra |
| --- | --- | --- |
| `ClusterIP` | VIP nội bộ cho Service; là lựa chọn mặc định | Reachability từ Pod/client trong cluster |
| `NodePort` | Mở một port được cấu hình trên node theo phạm vi mạng | Node routes, firewall, port range, traffic policy |
| `LoadBalancer` | Yêu cầu hạ tầng LB cấp địa chỉ/đường traffic nếu có controller | IP/hostname, LB quota, hạ tầng mạng, chi phí |
| `ExternalName` | Alias DNS tới tên bên ngoài | Không proxy HTTP; Host/SNI/certificate có thể cần xử lý |
| Headless `clusterIP: None` | DNS cho endpoint addresses, không có VIP ClusterIP thông thường | Client tự xử lý danh sách endpoint, hữu ích cho StatefulSet |

**Một Service `LoadBalancer` hoàn toàn có thể được công bố trực tiếp mà không có Ingress.** Đây thường là lựa chọn phù hợp cho một dịch vụ TCP/UDP hay một ứng dụng cần listener chuyên biệt. Tuy nhiên nếu có 20 website cần chung một IP và routing theo hostname/path, một lớp Ingress/Gateway HTTP thường thuận tiện hơn.

### 3.3. Service có thể có VIP nhưng không có Pod Ready

~~~text
Service web-api: 10.96.42.17:80
DNS web-api.demo.svc: phân giải được
EndpointSlice: không có endpoint Ready
Client HTTP: có thể timeout hoặc connection failure
~~~

**DNS thành công không chứng minh app thành công.** Đọc Pod readiness, EndpointSlice, Service selector và port mapping trước khi đi sâu vào Ingress/Gateway.

## 4. Ingress: tài nguyên khai báo HTTP route, không phải proxy tự chạy

`Ingress` thuộc API `networking.k8s.io/v1`. Nó mô tả những quy tắc HTTP(S) theo hostname/path và một số cấu hình TLS, sau đó một **Ingress controller** tương thích nhận và thực thi chúng.

Tài nguyên Ingress **không tự tạo một proxy chỉ nhờ lệnh `kubectl apply`**. Cluster cần một controller/implementation như Ingress NGINX, Traefik, HAProxy, một cloud-managed ingress controller hoặc giải pháp tương đương đã được tổ chức vận hành. Từng implementation có khả năng và chính sách riêng.

### 4.1. Manifest Ingress tối thiểu theo host/path

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-ingress
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
  rules:
    - host: web.demo.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-api
                port:
                  number: 80
~~~

Đây là manifest **có placeholder cần thay trước khi apply**. Tên `web.demo.test` dùng cho ví dụ/lab, không phải domain đã được cấp cho bạn.

Lưu ý:

- `spec.ingressClassName` trỏ tới IngressClass mà controller tương ứng xử lý; không phải tên node hoặc tên Deployment.
- `rules[].host` là hostname HTTP (Host header; với TLS còn liên quan SNI/chứng chỉ), **không tự tạo DNS record**.
- `pathType: Prefix` là loại match theo đường dẫn URL trong đặc tả Ingress.
- `backend.service.name` chọn Service trong **cùng namespace của Ingress** theo mô hình backend Service thông thường.
- `backend.service.port.number: 80` là **Service port 80**; Service tiếp tục chuyển tới targetPort Pod.

### 4.2. IngressClass và controller là hai khái niệm riêng

`IngressClass` là resource định danh lớp Ingress và thông tin controller:

~~~yaml
# Chỉ để giải thích cấu trúc; KHÔNG apply nếu chưa sở hữu controller
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: example-class
spec:
  controller: example.net/ingress-controller
~~~

Tạo `IngressClass` với `spec.controller` tùy ý **không cài controller tương ứng**. Controller phải tồn tại, được cấu hình xem class đó và có dataplane/điểm vào thực sự. Class cũng có thể được đặt mặc định bởi quản trị viên; khi tổ chức yêu cầu khai báo class tường minh, đừng dựa vào default ngầm.

Lệnh kiểm tra trước:

~~~bash
kubectl get ingressclasses
kubectl get ingressclass TEN_CLASS -o yaml
~~~

Nếu bị `Forbidden`, ghi rõ giới hạn RBAC. Nếu `No resources found`, **không tự suy rằng chỉ cần apply Ingress YAML là có traffic**. Kiểm tra tài liệu cluster hoặc nhờ đội nền tảng xác nhận controller ingress nào đang được hỗ trợ.

### 4.3. Host và PathType

| Trường | Ví dụ | Cần hiểu |
| --- | --- | --- |
| `rules.host` | `shop.example.com` | Định tuyến theo hostname client gửi |
| `path: /api`, `pathType: Prefix` | `/api/orders` | Match prefix theo semantics Ingress (theo phần tử đường dẫn, không chỉ chuỗi đơn thuần) |
| `path: /checkout`, `pathType: Exact` | `/checkout` | Match chính xác đường dẫn |
| `pathType: ImplementationSpecific` | `/special` | Hành vi phụ thuộc IngressClass/controller |
| `defaultBackend` | Service fallback | Xử lý request không khớp rule nếu được cấu hình |

Với `Prefix` và `Exact`, nếu nhiều path cùng khớp, Kubernetes Ingress định nghĩa ưu tiên **path dài hơn**, rồi ưu tiên `Exact` khi độ dài khớp. Những tính năng nâng cao hơn như rewrite URL, regex path, rate limit, IP allowlist hoặc sticky session thường được controller mở rộng bằng annotations/CRD riêng; **không có annotation Ingress chung hợp lệ cho mọi controller**.

**Khác biệt cốt lõi với Service:** Ingress biết hostname và HTTP path; ClusterIP Service cơ bản không tự đọc `Host` header hay URL path để quyết định backend.

### 4.4. Hai website chia một điểm vào

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shared-web-entry
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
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
    - host: docs.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: docs-web
                port:
                  number: 80
~~~

Manifest minh họa giả định hai Service `shop-web`/`docs-web` **cùng namespace** với Ingress, đã tồn tại và có endpoint phù hợp. DNS của hai hostname cần trỏ tới entrypoint thực tế của Ingress controller nếu client muốn dùng ngoài cluster.

### 4.5. TLS trong Ingress

Ingress có thể khai báo TLS termination bằng Secret:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-https
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
  tls:
    - hosts:
        - web.example.test
      secretName: web-example-tls
  rules:
    - host: web.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web-api
                port:
                  number: 80
~~~

`web-example-tls` là **tên Secret dự kiến**, không phải một chứng chỉ đã được tạo. Trong mô hình thường gặp, Secret type `kubernetes.io/tls` cần có `tls.crt`/`tls.key` hợp lệ và thuộc namespace của Ingress. Controller phải được cấu hình hỗ trợ TLS và listener 443; DNS/LB/firewall phải cho phép.

**TLS từ client tới Ingress không tự chứng minh đoạn Ingress → backend được mã hóa.** Nếu backend Service dùng HTTP port 80, kết nối nội bộ có thể không dùng TLS. Muốn end-to-end TLS/mTLS hoặc TLS tới backend, cần khả năng và cấu hình cụ thể của controller, chứng chỉ, trust store và policy bảo mật.

Đừng commit private key vào Git, dán chứng chỉ thật vào ví dụ lab hoặc bật `-k`/`--insecure` trong công cụ test như cách xác nhận production HTTPS đúng. Muốn kiểm tra TLS, cần xác minh chuỗi tin cậy, SAN/hostname, expiry và certificate management.

## 5. Ingress controller thực thi ở đâu và nhận traffic bằng gì?

Một Ingress controller thường có:

1. Thành phần **control plane** quan sát Ingress/IngressClass, Service và endpoint trạng thái.
2. Thành phần **data plane** nhận HTTP(S) và chuyển tới backend theo quy tắc.
3. Một hoặc nhiều **Service/LoadBalancer/NodePort/host network** để client bên ngoài chạm được data plane.
4. Status/events/logs/metrics cho biết Ingress được xử lý hay đang lỗi.

~~~mermaid
flowchart LR
    C["Trình duyệt"] --> D["DNS web.example.com"]
    D --> L["LB / entrypoint của ingress controller"]
    L --> CTRL["Ingress dataplane: host/path/TLS"]
    CTRL --> S["Service web-api:80"]
    S --> P["Pod backend Ready:8080"]
    I["Ingress resource"] -.->|"Controller quan sát"| CTRL
    IC["IngressClass"] -.->|"Chọn controller"| I
~~~

**Vì sao một Service `LoadBalancer` vẫn xuất hiện trong kiến trúc Ingress?** Nó có thể là Service **phía trước chính Ingress controller**, để công bố một bộ listener chung. Các backend ứng dụng phía sau thường vẫn là ClusterIP Service.

### 5.1. Ingress resource khác Service của controller

| Đối tượng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Ingress của ứng dụng | `web-ingress` | Quy tắc host/path tới `web-api` |
| IngressClass | `public-web` | Nhóm cấu hình/controller phải xử lý Ingress |
| Service của controller | `ingress-controller` loại LB/NodePort | Điểm mạng để client vào data plane |
| Service backend | `web-api` loại ClusterIP | Ổn định đường kết nối tới các Pod web |

**Đừng đổi Service backend `web-api` từ ClusterIP sang LoadBalancer chỉ để “kích hoạt” Ingress.** Nếu controller đã có entrypoint công khai, việc công bố thêm LB cho backend có thể tạo bề mặt tấn công ngoài ý muốn.

### 5.2. Vì sao Ingress có thể có địa chỉ trống?

~~~bash
kubectl -n TEN_NAMESPACE get ingress TEN_INGRESS -o wide
kubectl -n TEN_NAMESPACE describe ingress TEN_INGRESS
~~~

`ADDRESS` trống có thể do controller chưa cập nhật status, class không được xử lý, controller không chạy hoặc implementation chỉ có cách công bố khác. **Không suy rằng một trường status trống luôn chứng minh không có đường traffic**, nhưng cần kiểm tra controller và LB entrypoint thực tế.

Nếu Service hạ tầng LB hiển thị `EXTERNAL-IP: <pending>`, đây thường là vấn đề cấp phát/integration LB, **không nhất thiết là lỗi selector của backend Pod**.

## 6. Gateway API: tách hạ tầng tiếp nhận và khai báo route

Gateway API là họ tài nguyên được thiết kế theo vai trò. Trong ví dụ HTTP cơ bản:

- `GatewayClass`: mô tả một **lớp Gateway** do controllerName nào quản lý; tài nguyên phạm vi cluster.
- `Gateway`: khai báo **listener** như HTTP:80 hoặc HTTPS:443 và địa chỉ/hạ tầng cần thiết; tài nguyên namespaced.
- `HTTPRoute`: khai báo hostname, path, filters và backend routing cho HTTP; tài nguyên namespaced.
- `ReferenceGrant`: cấp phép một số **tham chiếu xuyên namespace** từ tài nguyên Gateway API tới đối tượng backend/target ở namespace khác, theo mô hình bảo vệ ReferenceGrant.
- `Service`: vẫn thường là backend được HTTPRoute tham chiếu.

Các CRD Gateway API và một **Gateway controller thực tế** phải được cluster cài đặt/quản lý. Một cluster có Kubernetes API cơ bản **không nhất thiết đã cài CRD Gateway API**.

~~~mermaid
flowchart TB
    GC["GatewayClass<br/>controllerName: implementation"]
    G["Gateway<br/>listeners HTTP/HTTPS"]
    R1["HTTPRoute của nhóm shop"]
    R2["HTTPRoute của nhóm billing"]
    S1["Service shop-web"]
    S2["Service billing-api"]
    CL["Client"] --> G
    GC -->|"Chọn implementation"| G
    R1 -->|"parentRefs / attach"| G
    R2 -->|"parentRefs / attach"| G
    R1 -->|"backendRefs"| S1
    R2 -->|"backendRefs"| S2
~~~

Sơ đồ dùng mũi tên route → Gateway để diễn đạt việc **route được gắn** với listener, chứ không có nghĩa request quay ngược từ ứng dụng tới Gateway. Trong data plane, client đi qua listener rồi được định tuyến theo HTTPRoute đã được chấp nhận tới backend.

### 6.1. GatewayClass không tự sinh Gateway

Một tài nguyên minh họa:

~~~yaml
# Ví dụ hình dạng; controllerName là GIẢ, không apply
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: example-managed
spec:
  controllerName: example.net/gateway-controller
~~~

Khai báo class **không cài controller**. Controller phù hợp phải theo dõi và reconcile GatewayClass/Gateway/Route. Quản trị viên chọn một class có sẵn trong cluster hoặc cài implementation theo quy trình hạ tầng, **không tạo GatewayClass giả trên cluster dùng chung để giải quyết lab**.

Kiểm tra:

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl get gatewayclass TEN_GATEWAY_CLASS -o yaml
~~~

Nếu API báo `the server doesn't have a resource type "gatewayclasses"` hoặc `no matches for kind`, CRDs có thể chưa được cài. Nếu báo `Forbidden`, có thể CRDs đã tồn tại nhưng bạn thiếu quyền; **không đánh đồng hai trạng thái**.

### 6.2. Gateway khai báo listener và quyền route được attach

Ví dụ một Gateway HTTP, chỉ nhận HTTPRoute từ cùng namespace:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: gateway.demo.test
      allowedRoutes:
        namespaces:
          from: Same
        kinds:
          - kind: HTTPRoute
~~~

`gatewayClassName` cần khớp GatewayClass **được controller hỗ trợ**. `listeners[]` mô tả nơi nhận traffic; `hostname` giúp giới hạn các hostname tương ứng. `allowedRoutes` xác định những Route có thể gắn vào listener, trong ví dụ giới hạn **cùng namespace** và loại `HTTPRoute`.

**Một Gateway YAML chưa tự chứng minh có public IP/HTTP listener hoạt động.** Controller còn cần reconcile, tạo/configure data plane, địa chỉ hoặc LoadBalancer theo implementation, cập nhật status và bảo đảm network reachability.

### 6.3. HTTPRoute khai báo host/path và backend

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-web-route
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - gateway.demo.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web-api
          port: 80
~~~

Ở đây:

- `parentRefs.name` là **Gateway** mà Route muốn gắn vào (mặc định cùng namespace nếu không ghi namespace).
- `sectionName: http` chọn listener tên `http` trên Gateway.
- `hostnames` yêu cầu hostname route có giao với hostname listener.
- `matches.path` xác định cách match HTTP path.
- `backendRefs.name: web-api` là Service backend trong cùng namespace với Route nếu không chỉ rõ namespace.
- `backendRefs.port: 80` là **port của Service**, không phải port 8080 trên Pod.

**Gateway và HTTPRoute tách biệt nhưng phải tương thích.** Chỉ tạo HTTPRoute không tạo Gateway; chỉ tạo Gateway không tạo HTTPRoute cho backend. Một Route có thể bị từ chối attach hoặc tham chiếu không hợp lệ dù manifest được API server nhận.

### 6.4. Ingress với HTTPRoute: khác nhau ở mô hình phân quyền

Ingress thường gộp host/path và một số TLS config trong **một đối tượng**. Gateway API tách:

| Nhóm chịu trách nhiệm | Tài nguyên Gateway API | Việc quản trị |
| --- | --- | --- |
| Platform/network operator | `GatewayClass` | Chọn implementation, chính sách và khả năng controller |
| Infrastructure/team quản trị ingress | `Gateway` | Listener, port, hostname, TLS certificate refs, route attachment |
| Application owner | `HTTPRoute` | Host/path, backend, filter, trọng số và rule ứng dụng được phép |
| Chủ sở hữu namespace đích | `ReferenceGrant` khi cần | Chấp thuận một số tham chiếu cross-namespace |

Đây là mô hình **phân chia trách nhiệm được API hỗ trợ**, không tự cấp đầy đủ bảo mật. RBAC, admission policy và khả năng thực thi của controller vẫn phải được cấu hình đúng.

## 7. allowedRoutes và ReferenceGrant: hai quyền khác nhau

Đây là chi tiết dễ nhầm khi dùng Gateway API nhiều namespace.

**`Gateway.spec.listeners[].allowedRoutes`** kiểm soát **Route nào được phép attach vào listener**. **`ReferenceGrant`** dùng để cấp phép **một số tham chiếu xuyên namespace** (ví dụ HTTPRoute ở namespace `web` tham chiếu Service trong namespace `backend`).

### 7.1. Route ở namespace khác gắn vào Gateway

Ví dụ Gateway namespace `edge` nhận HTTPRoute từ namespace được chọn bằng nhãn:

~~~yaml
# Đoạn listener spec, không phải manifest Gateway hoàn chỉnh
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            expose-through-gateway: "true"
~~~

Các namespace đã được gắn nhãn phù hợp có thể gửi HTTPRoute tới Gateway, **nếu các điều kiện khác cũng đạt**. Việc cho phép attach **không tự cho route quyền tham chiếu Service ở một namespace thứ ba**.

Không nên đặt `allowedRoutes.namespaces.from: All` trên Gateway public chỉ để “dễ chạy” mà chưa có quy trình review route, hostname, chính sách bảo mật và RBAC. Quyền gắn route có thể ảnh hưởng bề mặt công bố và cạnh tranh hostname.

### 7.2. HTTPRoute tham chiếu Service cross-namespace

Giả sử HTTPRoute ở namespace `frontend` muốn gửi traffic tới Service `orders-api` ở namespace `backend`:

~~~yaml
# Đoạn trong HTTPRoute.spec.rules[].backendRefs[]
backendRefs:
  - name: orders-api
    namespace: backend
    port: 80
~~~

Thông thường, **chủ sở hữu namespace backend** cần cấp `ReferenceGrant` phù hợp. Ví dụ cấu trúc:

~~~yaml
# Chỉ minh họa; API version ReferenceGrant cần kiểm tra CRD cluster
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-frontend-route
  namespace: backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: frontend
  to:
    - group: ""
      kind: Service
      name: orders-api
~~~

**Đừng apply mẫu này nếu cluster chưa hỗ trợ `v1beta1`**; các served versions của Gateway API CRD có thể khác theo bản triển khai. Hãy kiểm tra resource/served versions và tài liệu controller trước. Bài lab chính **không cần cross-namespace ReferenceGrant**.

Trong ví dụ, ReferenceGrant phải được tạo trong **namespace đích `backend`**. Nó cho phép HTTPRoute thuộc nhóm/namespace nguồn được chỉ định tham chiếu Service tương ứng; không phải một RoleBinding chung cho HTTP client và cũng **không thay thế `allowedRoutes`**.

### 7.3. Hai chặng quyền độc lập

~~~text
HTTPRoute namespace frontend
        |
        | parentRefs tới Gateway namespace edge
        v
Gateway listener allowedRoutes có cho attach không?
        |
        | Nếu được phép
        v
HTTPRoute backendRefs tới Service namespace backend
        |
        | Chủ namespace backend có ReferenceGrant phù hợp không?
        v
Route references có thể được chấp nhận và lập trình
~~~

Ngoài những quyền này, controller vẫn phải kiểm tra `kind`, port, hostname, chính sách, backend tồn tại và các ràng buộc thực thi; status conditions là nguồn quan sát quan trọng.

## 8. Status và điều kiện: API được nhận không có nghĩa đã có route chạy

### 8.1. Với Ingress

~~~bash
kubectl -n TEN_NAMESPACE get ingress
kubectl -n TEN_NAMESPACE describe ingress TEN_INGRESS
kubectl -n TEN_NAMESPACE get ingress TEN_INGRESS -o yaml
~~~

Đọc `spec.ingressClassName`, `rules`, `tls` và `status.loadBalancer.ingress` nếu controller cập nhật. Ingress API không có cùng mô hình điều kiện route/listener chuẩn hóa sâu như Gateway API; với nhiều controller, logs/events riêng của implementation là bằng chứng thiết yếu.

### 8.2. Với Gateway API

~~~bash
kubectl -n TEN_NAMESPACE get gateways.gateway.networking.k8s.io
kubectl -n TEN_NAMESPACE describe gateway TEN_GATEWAY
kubectl -n TEN_NAMESPACE get gateway TEN_GATEWAY -o yaml
kubectl -n TEN_NAMESPACE get httproutes.gateway.networking.k8s.io
kubectl -n TEN_NAMESPACE describe httproute TEN_ROUTE
kubectl -n TEN_NAMESPACE get httproute TEN_ROUTE -o yaml
~~~

Các trạng thái có thể bao gồm:

| Tài nguyên | Condition/field đáng chú ý | Cách diễn giải |
| --- | --- | --- |
| GatewayClass | `Accepted` khi implementation báo | Class được controller tiếp nhận hay không |
| Gateway | `Accepted`, `Programmed` | Gateway được chấp nhận và data plane đã được lập trình theo controller |
| Gateway | `status.addresses`, `status.listeners` | Địa chỉ và tình trạng listener nếu implementation cung cấp |
| HTTPRoute | `status.parents[].conditions`, `Accepted` | Route được chấp nhận gắn vào Gateway/listener tương ứng hay không |
| HTTPRoute | `ResolvedRefs` | Các tham chiếu backend/filter/target có phân giải hợp lệ hay không |

Một Route có thể được API server tạo thành công nhưng `Accepted=False` vì listener không cho attach, hoặc `ResolvedRefs=False` vì backend không tồn tại/không có ReferenceGrant. Một Gateway có thể `Accepted=True` mà `Programmed=False` do controller chưa thiết lập dataplane.

**Điều kiện chuẩn hóa cũng không thay thế kiểm tra dataplane thật:** DNS có thể chưa trỏ đúng, firewall chặn, LB chưa reachable hoặc backend ứng dụng không Ready.

### 8.3. Trạng thái không có sẵn hoặc trống

Một số status có thể xuất hiện muộn do reconciliation, hoặc có khác biệt theo version/controller/khả năng được hỗ trợ. Không nên cố định script production theo vị trí mảng `conditions[0]` hay chỉ nhìn cột `ADDRESS`. Hãy đọc điều kiện theo `type`, quan hệ `parentRef`/listener tương ứng và thời điểm cập nhật.

## 9. TLS, DNS và địa chỉ công bố: ba công việc riêng

Muốn người dùng truy cập `https://shop.example.com`, ít nhất cần phối hợp:

1. **DNS:** `shop.example.com` phải phân giải tới IP/hostname entrypoint mà client có thể đến.
2. **Networking:** listener 443, LB/route/firewall/security groups/NetworkPolicy phù hợp.
3. **TLS:** certificate có SAN/hostname hợp lệ, private key được bảo vệ, chuỗi tin cậy và rotation.
4. **Routing:** host/path map tới Service backend đúng.
5. **Backend health:** Service có EndpointSlice/Pod Ready và ứng dụng thật sự trả lời.

### 9.1. DNS không được tạo bởi Ingress/Gateway theo mặc định

~~~text
Ingress/Gateway khai báo host: shop.example.com
                |
                v
Controller cấu hình listener/route
                |
                X
       DNS công khai chưa chắc được tạo
~~~

Một số cluster dùng external-dns hoặc tích hợp cloud để tự quản lý DNS, nhưng đó là **thành phần bổ sung**, đòi quyền, cấu hình domain/zone và chính sách riêng. Đừng giả định việc apply Ingress/HTTPRoute đồng nghĩa DNS record đã sẵn sàng.

### 9.2. TLS ở Ingress và Gateway khác vị trí cấu hình

Ingress thường tham chiếu `spec.tls[].secretName`. Gateway API có thể đặt TLS termination ở **listener Gateway**:

~~~yaml
# Đoạn spec.listeners[] của Gateway; chỉ minh họa HTTPS,
# cần Secret và Gateway controller phù hợp
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    hostname: shop.example.com
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: shop-tls
    allowedRoutes:
      kinds:
        - kind: HTTPRoute
~~~

Ở đây `shop-tls` là ví dụ tên Secret TLS cần được cung cấp theo quy tắc namespace/reference của Gateway API và controller. **Không tạo Secret TLS giả chứa private key thật trong repository**. Nếu certificateRef nằm ở namespace khác, các quy tắc tham chiếu cross-namespace và ReferenceGrant phù hợp cần được xem xét.

TLS termination ở listener cho phép controller đọc HTTP và áp HTTPRoute. Nếu ứng dụng yêu cầu TLS tiếp tới backend, phải thiết kế **backend TLS** và chứng chỉ/trust phù hợp theo khả năng version/implementation; TLS client → Gateway không tự đồng nghĩa TLS Gateway → Pod.

### 9.3. Port 80 redirect sang HTTPS có phải mặc định?

Không. Có thể cần route/filter/annotation hoặc cấu hình controller cho HTTP→HTTPS redirect, tùy Ingress/Gateway API và implementation. Không mặc định rằng chỉ thêm `tls` sẽ tự chuyển toàn bộ request HTTP sang HTTPS một cách nhất quán.

Với Gateway API, redirect thường có thể được biểu diễn bằng filter HTTPRoute `RequestRedirect` khi controller hỗ trợ. Với Ingress, nhiều giải pháp dùng annotation/policy riêng; **không sao chép annotation của controller A sang controller B** mà không kiểm chứng.

## 10. Các quyết định định tuyến nâng cao

### 10.1. Host và path

Trong ứng dụng web, có thể muốn:

~~~text
shop.example.com/            → storefront Service
shop.example.com/api/        → orders-api Service
docs.example.com/            → docs-web Service
~~~

Ingress có `rules[].host` và `paths[]`. Gateway API `HTTPRoute` dùng `hostnames` và `matches`; nhiều route có thể attach chung một listener khi được cho phép. Cả hai cần Service backend có port/endpoints đúng và controller hỗ trợ route.

### 10.2. Chia traffic theo trọng số

Gateway API HTTPRoute có thể biểu diễn việc phân phối giữa hai backend:

~~~yaml
# Đoạn HTTPRoute.spec.rules[] minh họa;
# cả hai Service phải tồn tại và route được chấp nhận
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /
    backendRefs:
      - name: shop-stable
        port: 80
        weight: 90
      - name: shop-canary
        port: 80
        weight: 10
~~~

Weight biểu diễn **tỷ lệ tương đối** để controller phân phối theo semantics implementation. Nó **không bảo đảm đúng 90/10 request trong mọi cửa sổ thời gian**, đặc biệt với ít traffic, keep-alive, session affinity và khả năng retry. Các controller Ingress thường có cách cấu hình canary riêng, không có một annotation canary chung cho mọi Ingress.

### 10.3. Filters và policy

HTTPRoute có thể hỗ trợ filters như redirect, rewrite hoặc thêm/xóa header theo tập tính năng Gateway API/controller. Ingress API có phạm vi routing cơ bản nhỏ hơn và thường dựa vào annotations/CRD của controller để cấu hình những tính năng này.

**Không gắn trực tiếp giả định mọi controller đều hỗ trợ mọi filter**. Kiểm tra conformance/capabilities, status conditions, version và tài liệu implementation. Đặc biệt, filter rewrite path nếu sai có thể làm backend nhận URL khác với logic ứng dụng và gây lỗi 404 khó điều tra.

### 10.4. Ai được giữ độc quyền hostname?

Trong cluster đa nhóm, hai route cùng xin `shop.example.com` có thể cạnh tranh nếu cấu hình listener/namespace cho phép. Gateway API quy định những quy tắc precedence/attachment, nhưng triển khai thực tế còn phụ thuộc route kind, listener, hostname match, thời điểm tạo và status.

**Không dùng thứ tự apply manifest làm cơ chế sở hữu hostname.** Thiết lập quy trình cấp phát host/domain, namespace, RBAC, allowedRoutes và review các route đang attach. Đọc `status.parents`, `listeners` và controller events khi route không nhận traffic như dự tính.

## 11. Bảo mật công bố ứng dụng: route được tạo không đồng nghĩa được bảo vệ

Ingress/Gateway mở thêm một **bề mặt truy cập**. Tách các lớp bảo mật:

| Lớp | Công cụ/cơ chế | Điều cần bảo vệ |
| --- | --- | --- |
| API Kubernetes | RBAC, admission policies | Ai được tạo/sửa Ingress, Gateway, HTTPRoute, Secret |
| Route attachment | IngressClass, Gateway allowedRoutes, ReferenceGrant | App team được gắn vào listener/backend nào |
| Mạng | LB/firewall, security groups, NetworkPolicy | Nguồn client và Pod nào có thể gửi traffic |
| TLS | Certificate manager, Secret/KMS, trust store | Confidentiality và danh tính endpoint |
| HTTP application | Authentication, authorization, WAF/rate limiting nếu có | Người dùng nào được đọc/ghi dữ liệu |
| Vận hành | Audit, access logs, metrics, incident response | Ai thay đổi route và phát hiện traffic bất thường |

**RBAC `get services` không phải quyền gọi HTTP Service.** RBAC kiểm soát API server; truy cập mạng và quyền nghiệp vụ phải được thiết kế riêng. Một Service ClusterIP phía sau Ingress vẫn có thể bị các Pod nội bộ gọi trực tiếp nếu NetworkPolicy/application auth không hạn chế.

### 11.1. Cẩn thận với Host/SNI và wildcard

Một listener `hostname: "*.example.com"` có thể phục vụ phạm vi rộng hơn một hostname đơn. Không cho mọi namespace attach route tùy ý vào listener wildcard/public nếu không có phân quyền và chính sách sở hữu host.

TLS certificate cho wildcard cũng không đồng nghĩa Route được phép sử dụng mọi subdomain. Cần tách **quyền dùng certificate**, **quyền khai báo hostname** và **quyền attach backend**.

### 11.2. Secret TLS cần được bảo vệ

Private key thường được cung cấp qua Kubernetes Secret hoặc secret manager tích hợp. Không xem dữ liệu Secret base64 là đã mã hóa bảo mật, và không in key vào logs/ticket. Chỉ cấp quyền đọc/ghi Secret cho controller và principal cần thiết, kiểm tra encryption at rest, rotation và backup theo chính sách.

### 11.3. Reverse proxy headers cần được tin cậy có điều kiện

Khi app nằm sau proxy, client IP/scheme có thể truyền bằng `X-Forwarded-For`, `X-Forwarded-Proto` hoặc `Forwarded`. Nếu backend tin tưởng mọi header do client bên ngoài gửi, attacker có thể giả IP hoặc scheme.

Phải cấu hình **trusted proxy chain**, chuẩn hóa/ghi đè headers tại điểm tin cậy, và kiểm tra điều kiện source IP thực tế. Chính sách `externalTrafficPolicy`, NAT và hạ tầng LB còn quyết định khả năng bảo toàn client IP ở transport layer.

## 12. Rolling update, readiness và graceful shutdown vẫn quyết định tính sẵn sàng

Từ phía ngoài, người dùng có thể gọi một hostname ổn định qua Ingress/Gateway. Tuy nhiên phía sau:

1. Deployment tạo Pod mới và chờ readiness.
2. EndpointSlice công bố backend Ready hiện hành.
3. Ingress/Gateway dataplane cập nhật cấu hình backend theo controller.
4. Pod cũ được đưa vào quá trình terminating và ngừng nhận traffic mới theo chính sách.
5. Client phải xử lý kết nối bị ngắt/timeout và retry phù hợp.

~~~mermaid
flowchart LR
    C["Client https://shop.example.com"] --> EDGE["Ingress/Gateway listener"]
    EDGE --> S["Service shop-web"]
    S --> OLD["Pod v1 còn Ready"]
    S --> NEW["Pod v2 đã Ready"]
    D["Deployment rollout"] -.-> OLD
    D -.-> NEW
~~~

Service/Ingress/Gateway không tự:

- Chuyển trạng thái một TCP connection cũ từ Pod chết sang Pod mới không mất dữ liệu.
- Làm readiness probe chính xác nếu ứng dụng khai báo sai.
- Giữ session đăng nhập chỉ trong RAM Pod khi Pod bị thay thế.
- Đảm bảo idempotency cho POST thanh toán bị retry.
- Bảo đảm database đã replication hoặc leader election đúng.

### 12.1. Vì sao có thể xuất hiện 502, 503 hoặc 504?

Ý nghĩa cụ thể phụ thuộc proxy/controller, nhưng thường:

| Mã hoặc biểu hiện | Hướng khoanh vùng |
| --- | --- |
| **404** | Host/path không khớp route hoặc backend thực sự trả 404 |
| **502** | Proxy không thể nhận phản hồi hợp lệ từ upstream, kết nối bị reset, sai protocol/TLS |
| **503** | Không có backend khả dụng, upstream không sẵn sàng hoặc bị từ chối theo controller |
| **504** | Gateway/upstream timeout theo chính sách proxy |
| **TLS certificate mismatch** | DNS/SNI/hostname/certificate SAN hoặc listener TLS sai |
| **Connection refused/timeout** | LB/listener/firewall/NetworkPolicy/dataplane hoặc app listener |

**Không dùng mỗi status code để quy kết lỗi một thành phần.** Xác định response được tạo bởi proxy hay backend, đối chiếu request ID, access logs và backend logs để tìm lớp gây lỗi.

### 12.2. Timeout và retry theo ngữ nghĩa nghiệp vụ

Ingress/Gateway có thể có timeout/retry policies, nhưng **mặc định và khả năng cấu hình khác nhau**. Retry HTTP GET thường dễ an toàn hơn retry thao tác có side effects; với thanh toán hoặc ghi dữ liệu, client/proxy cần idempotency key và semantics phù hợp.

Không đặt timeout lớn chỉ để “chữa” một ứng dụng treo. Cần so thời gian ở client, LB, Gateway/Ingress, Service backend và dependency, đồng thời đo latency thực tế.

## 13. Bài lab cơ sở: xây backend Deployment + Service trước khi công bố ra ngoài

Mọi lựa chọn Ingress/Gateway đều phụ thuộc backend đúng. Vì thế bài lab bắt đầu bằng **hai Pod HTTP đơn giản và một ClusterIP Service**, sau đó tạo Pod client để kiểm tra DNS nội bộ, Service và EndpointSlice. Phần Ingress và Gateway là **hai nhánh tùy chọn** dựa trên controller/CRD đã có.

**Phạm vi an toàn:** cluster thử nghiệm, namespace riêng `edge-lab`, không thay đổi Node labels/taints, firewall, hệ thống DNS thật, ConfigMap/Secret hệ thống hoặc controller toàn cluster. Không tạo chứng chỉ thật hoặc dùng dữ liệu nhạy cảm. Nếu thiếu hạ tầng Ingress/Gateway, ghi **BLOCKED cho nhánh đó** thay vì tự cài controller trái quy trình.

### 13.1. Kiểm tra context và khả năng thực hiện

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace edge-lab
~~~

Nếu namespace chưa có, lệnh cuối có thể trả `NotFound`. Nếu namespace đã tồn tại nhưng không thuộc quyền sử dụng của bạn, **không xóa hoặc tái sử dụng**. Chỉ tạo namespace khi đã xác nhận cluster thử nghiệm và phạm vi được phép:

~~~bash
kubectl create namespace edge-lab
kubectl auth can-i create deployments -n edge-lab
kubectl auth can-i create services -n edge-lab
kubectl auth can-i create pods -n edge-lab
kubectl auth can-i create pods/exec -n edge-lab
kubectl auth can-i get endpointslices.discovery.k8s.io -n edge-lab
kubectl auth can-i create ingresses.networking.k8s.io -n edge-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace thử nghiệm do quản trị viên cấp và **thay tên namespace trong tất cả lệnh/manifest phù hợp**. Đừng tự tăng RBAC để qua kiểm tra.

### 13.2. Manifest backend HTTP có hai replica

Lưu tệp `demo-web.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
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
              set -eu
              mkdir -p /work/www
              printf 'hello-from=%s\n' "$HOSTNAME" > /work/www/index.html
              exec httpd -f -p 8080 -h /work/www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: work
              mountPath: /work
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: work
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Lệnh triển khai:

~~~bash
kubectl -n edge-lab apply -f demo-web.yaml
kubectl -n edge-lab rollout status deployment/demo-web --timeout=180s
kubectl -n edge-lab get deployment,pods,services -o wide
~~~

**Mục đích cấu hình:**

- Hai Pod chạy BusyBox `httpd` trên **8080**, trả HTML đơn giản chứa hostname Pod.
- Service `demo-web` chọn nhãn `app=demo-web`, mở **port 80**, chuyển tới named targetPort `http`.
- `readinessProbe` gọi HTTP trên cổng ứng dụng; backend chưa sẵn sàng không được coi là endpoint thông thường.
- `emptyDir` chứa nội dung thử nghiệm và `fsGroup: 10001` hỗ trợ quyền ghi cho UID non-root theo cơ chế volume ownership của kubelet.
- Container không cần Kubernetes API token; không chạy root, không thêm Linux capabilities không cần thiết.
- Trong rollout, `maxSurge: 1` có thể đòi chỗ cho Pod thứ ba; cluster phải có đủ tài nguyên.

Nếu cluster có Pod Security Admission, registry policy hoặc yêu cầu image mirror khác, manifest có thể bị chặn. Hãy ghi rõ nguyên nhân; không bypass chính sách production chỉ để lab đạt trạng thái Ready.

### 13.3. Đọc Service, Pod và EndpointSlice

~~~bash
kubectl -n edge-lab get service demo-web -o wide
kubectl -n edge-lab get service demo-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n edge-lab get pods -l app=demo-web -o wide
kubectl -n edge-lab get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web -o yaml
~~~

Lệnh `get endpointslices` cần RBAC đọc `endpointslices.discovery.k8s.io`. Nếu thiếu quyền, không coi đó là lỗi Service; xem `kubectl -n edge-lab describe service demo-web` hoặc nhờ đội nền tảng cung cấp thông tin cần thiết.

Ghi lại `spec.clusterIP`, danh sách Pod UID/IP và endpoint addresses. Pod IP/UID có thể đổi khi rolling update, nhưng Service name/ClusterIP thường không đổi nếu không xóa/tái tạo Service.

### 13.4. Tạo Pod client và thử ClusterIP qua mạng cluster

Lưu `demo-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-client
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl -n edge-lab apply -f demo-client.yaml
kubectl -n edge-lab wait --for=condition=Ready pod/demo-client --timeout=120s
kubectl -n edge-lab exec demo-client -- nslookup demo-web
kubectl -n edge-lab exec demo-client -- wget -qO- http://demo-web/
~~~

Kỳ vọng `nslookup` phân giải tên Service và `wget` nhận nội dung tương tự:

~~~text
hello-from=demo-web-<pod-suffix>
~~~

Đây chỉ là **placeholder**; chuỗi hostname thực tế tùy Pod. Kiểm tra một vài lần bằng **nhiều kết nối**:

~~~bash
kubectl -n edge-lab exec demo-client -- sh -c \
  'for n in 1 2 3 4 5; do wget -qO- http://demo-web/; done'
~~~

Không kỳ vọng mỗi lần trả một Pod khác hoặc tỷ lệ đều 50/50. Service thường chuyển traffic theo flow/kết nối, phụ thuộc dataplane và connection handling.

**PASS phần cơ sở:** Pod backend Ready, Service có ClusterIP, EndpointSlice phù hợp nếu có quyền xem, client trong cluster phân giải và nhận HTTP response. Nếu bước này thất bại, **không triển khai Ingress/Gateway để che lỗi backend**; sửa phần nền tảng trước.

### 13.5. Service vẫn ổn định khi Pod thay đổi

~~~bash
kubectl -n edge-lab get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n edge-lab rollout restart deployment/demo-web
kubectl -n edge-lab rollout status deployment/demo-web --timeout=180s
kubectl -n edge-lab get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
kubectl -n edge-lab get service demo-web \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
kubectl -n edge-lab exec demo-client -- wget -qO- http://demo-web/
~~~

**Kỳ vọng:** Pod UID mới xuất hiện sau restart; IP có thể đổi hoặc tình cờ được tái sử dụng; Service ClusterIP **không đổi**. Client tiếp tục gọi `http://demo-web/` mà không phải cập nhật Pod addresses. Đây là điều kiện nền tảng để Ingress/HTTPRoute có thể trỏ tới một Service ổn định.

## 14. Bài lab Ingress: chỉ chạy khi có Ingress controller

Phần này **không cài Ingress controller**. Nếu cluster không hỗ trợ một IngressClass được quản trị, ghi `BLOCKED: no supported Ingress controller` và bỏ qua, chuyển sang phần Gateway nếu có.

### 14.1. Kiểm tra IngressClass/điểm vào hiện có

~~~bash
kubectl get ingressclasses
kubectl auth can-i create ingresses.networking.k8s.io -n edge-lab
~~~

Chỉ chọn một class được đội nền tảng công bố cho **workload thử nghiệm**; ghi lại tên class và cách tiếp cận entrypoint của controller. Một class tồn tại **không phải bằng chứng tuyệt đối controller còn hoạt động**.

Nếu cluster có nhiều class, không thử từng class ngẫu nhiên để giành public hostname. Nếu không đủ quyền xem class, nhờ người quản trị xác nhận class và phạm vi được phép.

### 14.2. Manifest Ingress route tới Service lab

Lưu `demo-ingress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-ingress
spec:
  ingressClassName: REPLACE_WITH_INGRESS_CLASS
  rules:
    - host: ingress.demo.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
~~~

Thay `REPLACE_WITH_INGRESS_CLASS` bằng tên IngressClass đã được cho phép. `ingress.demo.test` là hostname **lab** dưới domain `.test` dự trữ; không tự có DNS công khai. Bài này chỉ thử HTTP trên môi trường lab; HTTPS cần Secret/chứng chỉ và listener riêng do hạ tầng phê duyệt.

~~~bash
kubectl -n edge-lab apply -f demo-ingress.yaml
kubectl -n edge-lab get ingress demo-ingress -o wide
kubectl -n edge-lab describe ingress demo-ingress
kubectl -n edge-lab get ingress demo-ingress -o yaml
~~~

**Kỳ vọng theo điều kiện:** controller quan sát Ingress có class đúng, lập trình route host/path tới Service `demo-web:80` và cung cấp entrypoint theo mô hình của cluster.

Nếu Ingress status `ADDRESS` trống, kiểm tra controller/class, LB/Service entrypoint và Events. Đừng tự thêm NodePort hoặc sửa public DNS để ép ra một địa chỉ.

### 14.3. Kiểm tra HTTP Host mà không cần tạo DNS thật

**Lựa chọn A — từ client có thể tới entrypoint của controller.** Khi đội hạ tầng đã cung cấp một địa chỉ IP hoặc hostname thực sự reachable ở mạng thử nghiệm:

~~~bash
# Chạy trên máy có curl; thay REACHABLE_INGRESS_ADDRESS bằng địa chỉ được cấp
curl -H 'Host: ingress.demo.test' http://REACHABLE_INGRESS_ADDRESS/
~~~

Kỳ vọng response `hello-from=...`. Nếu entrypoint là HTTPS-only hoặc controller có redirect policy, hãy dùng cách test HTTPS phù hợp và **chứng chỉ được tin cậy**, không kết luận thất bại chỉ vì HTTP:80 bị cấm.

**Lựa chọn B — port-forward tới Service thực của Ingress controller.** Chỉ dùng khi đội nền tảng cho biết đúng namespace/tên Service và bạn có quyền:

~~~bash
# Terminal 1: tên Controller Service là placeholder, KHÔNG phải backend demo-web
kubectl -n TEN_CONTROLLER_NS port-forward svc/TEN_CONTROLLER_SERVICE 18080:80
~~~

Trong terminal thứ hai:

~~~bash
curl -H 'Host: ingress.demo.test' http://127.0.0.1:18080/
~~~

Lưu ý:

- Port-forward vào **Service controller** cho phép kiểm tra một phần đường routing qua **controller dataplane**.
- Nó **không kiểm tra public DNS, firewall hay external load balancer**, vì traffic đang đi qua Kubernetes API port-forward.
- Controller Service có thể không có port 80; phải kiểm tra port thật trước, không copy lệnh mù quáng.
- `kubectl port-forward svc/demo-web` chỉ thử backend Service/Pod qua tunnel, **không chứng minh Ingress route hoạt động**.

### 14.4. Kết quả cần ghi

| Quan sát | Ý nghĩa |
| --- | --- |
| Ingress object được tạo | API chấp nhận YAML |
| IngressClass đúng và controller xử lý | Hệ thống có khả năng cấu hình routing |
| Request Host đúng tới entrypoint trả `hello-from` | Lưu lượng đi qua Ingress tới backend |
| Host/path không khớp trả fallback/404 tùy controller | Controller xử lý rule; mã phản hồi cụ thể tùy implementation |
| Service `demo-web` vẫn là ClusterIP | Ingress không yêu cầu backend thành LoadBalancer |
| Gateway API chưa được dùng ở nhánh này | Không cần tạo GatewayClass/Gateway/HTTPRoute để Ingress hoạt động |

**Không tuyên bố PASS external exposure** nếu bạn chỉ thử bằng port-forward. Hãy ghi **PASS controller routing, EXTERNAL PATH NOT TESTED** nếu chưa đi qua LB/DNS thật.

## 15. Bài lab Gateway API: chỉ chạy khi CRDs và controller phù hợp đã có

Nhánh này **độc lập với Ingress** và dùng hostname khác là `gateway.demo.test` để tránh xung đột route. Không cần xóa Ingress trước nếu cả hai đều được đội hạ tầng cho phép và có entrypoint riêng.

### 15.1. Kiểm tra Gateway API đã được cài chưa

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl auth can-i create gateways.gateway.networking.k8s.io -n edge-lab
kubectl auth can-i create httproutes.gateway.networking.k8s.io -n edge-lab
~~~

Các khả năng:

- API báo **không có resource type**: Gateway API CRDs có thể chưa cài; dừng nhánh này.
- API báo **Forbidden**: thiếu RBAC; không có căn cứ nói CRDs thiếu.
- Có GatewayClass nhưng không `Accepted` hoặc không có controller/entrypoint: cần đội hạ tầng xử lý.
- Có GatewayClass được phê duyệt cho namespace lab: có thể tiếp tục.

**Không cài CRDs, Gateway controller, mở LB public hoặc sửa GatewayClass toàn cluster** chỉ để bài lab hoàn thành.

### 15.2. Manifest Gateway + HTTPRoute cùng namespace

Lưu `demo-gateway.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: gateway.demo.test
      allowedRoutes:
        namespaces:
          from: Same
        kinds:
          - kind: HTTPRoute
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-web-route
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - gateway.demo.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
~~~

Thay `REPLACE_WITH_GATEWAY_CLASS` bằng class **đúng và được cấp quyền**. Hai object thuộc `edge-lab` khi dùng `kubectl -n edge-lab apply`, trỏ tới Service `demo-web` cũng ở `edge-lab`, vì thế **không cần ReferenceGrant** cho ví dụ này.

~~~bash
kubectl -n edge-lab apply -f demo-gateway.yaml
kubectl -n edge-lab get gateway demo-gateway -o yaml
kubectl -n edge-lab get httproute demo-web-route -o yaml
kubectl -n edge-lab describe gateway demo-gateway
kubectl -n edge-lab describe httproute demo-web-route
~~~

Nếu `apiVersion: gateway.networking.k8s.io/v1` không được serve cho Gateway/HTTPRoute trong cluster, cần đối chiếu served versions và phiên bản controller được hỗ trợ. Đừng tự đổi API version theo cảm tính trên cluster dùng chung.

### 15.3. Đọc status đúng theo hai object khác nhau

Tìm trong Gateway:

- `status.conditions`, đặc biệt `Accepted` và `Programmed` khi controller báo.
- `status.listeners[]`, listener `http` và điều kiện tương ứng.
- `status.addresses[]`, nếu implementation công bố địa chỉ tại đó.

Tìm trong HTTPRoute:

- `status.parents[]` trỏ đúng `demo-gateway` và listener.
- Condition `Accepted` cho biết Route có được attach không.
- Condition `ResolvedRefs` cho biết backend Service/port và các references có hợp lệ không.

**Nếu Route `Accepted=False`**, đừng thử DNS như thể route đã hoạt động; kiểm tra `parentRefs`, namespace, listener hostname, `allowedRoutes` và loại route. **Nếu `ResolvedRefs=False`**, kiểm tra backend `demo-web`, Service port 80 hoặc ReferenceGrant khi cross-namespace.

Nếu Gateway `Programmed=False`, đây có thể là lỗi controller/dataplane/LB, dù HTTPRoute YAML đúng.

### 15.4. Kiểm thử qua Gateway entrypoint đã được cấp

Khi Gateway implementation đã báo địa chỉ/entrypoint có thể tiếp cận và mạng thử nghiệm cho phép:

~~~bash
# Thay REACHABLE_GATEWAY_ADDRESS bằng IP/hostname được hạ tầng xác nhận
curl -H 'Host: gateway.demo.test' http://REACHABLE_GATEWAY_ADDRESS/
~~~

Nếu LB chỉ hỗ trợ HTTPS hoặc có policy redirect, dùng đường test phù hợp. Với HTTPS, hostname trong URL/SNI và chứng chỉ cần khớp; có thể dùng `curl --resolve` hoặc `--connect-to` cùng **DNS và chứng chỉ hợp lệ** để kiểm thử mà không phải tạo record DNS công khai.

Nếu controller cho phép port-forward tới Service dataplane, có thể thử tương tự phần Ingress nhưng phải xác định **đúng Service và listener Gateway**, không tự giả định Service tên `demo-gateway` hay port 80.

**PASS Gateway branch:** Gateway và HTTPRoute được controller chấp nhận/lập trình theo điều kiện phù hợp, HTTP request qua **Gateway dataplane** trả đúng response backend. **NOT TESTED EXTERNAL ACCESS** nếu chưa đi qua public DNS/LB/firewall.

### 15.5. So sánh sau khi chạy hai nhánh

| Kết quả quan sát | Ingress | Gateway API |
| --- | --- | --- |
| Tài nguyên routing của app | `Ingress` | `HTTPRoute` |
| Tài nguyên chọn implementation | `IngressClass` | `GatewayClass` |
| Listener/điểm vào cấu hình riêng | Chủ yếu do controller/hạ tầng ngoài resource Ingress tổ chức | `Gateway.spec.listeners` |
| Route attach và owner boundaries | Theo class/controller/RBAC | `parentRefs` + `allowedRoutes` + RBAC |
| Backend | `Service demo-web:80` | `Service demo-web:80` |
| Status | `Ingress.status` + controller logs/events | `Gateway.status` + `HTTPRoute.status.parents` |
| Cần backend Pod Ready | Có | Có |
| Cần DNS/TLS/network thật để public hoàn chỉnh | Có | Có |

Bài lab **không quyết định API nào “nhanh hơn” hay “an toàn hơn”** chỉ dựa trên một request. Hiệu năng và tính năng phụ thuộc data plane, cấu hình network và triển khai thực tế.

## 16. Lỗi công bố ứng dụng: tìm đúng lớp trước khi sửa YAML

Một lỗi ở `https://shop.example.com` có thể xảy ra **trước khi request tới cluster**, **tại Gateway/Ingress**, **tại Service/endpoints** hoặc **bên trong Pod**.

~~~mermaid
flowchart TD
    A["Không truy cập được URL công bố"] --> DNS{"DNS đúng địa chỉ entrypoint?"}
    DNS -->|Không| D["DNS record/cache/domain"]
    DNS -->|Có| L{"Reachable LB/listener/port?"}
    L -->|Không| N["Firewall, routing, LB, node, TLS port"]
    L -->|Có| R{"Host/path route được nhận?"}
    R -->|Không| H["IngressClass/controller hoặc<br/>Gateway Accepted/Programmed/ResolvedRefs"]
    R -->|Có| S{"Service và port đúng?"}
    S -->|Không| SP["service.name, service.port,<br/>backendRefs, namespace"]
    S -->|Có| E{"EndpointSlice có backend Ready?"}
    E -->|Không| EP["Pod labels, readiness, termination"]
    E -->|Có| P["Dataplane, NetworkPolicy,<br/>app listener, TLS/upstream, timeout"]
~~~

### 16.1. Bước 1 — backend Service có khỏe?

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get deployment,pods,services -o wide
kubectl -n TEN_NAMESPACE describe service TEN_BACKEND_SERVICE
kubectl -n TEN_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=TEN_BACKEND_SERVICE -o yaml
~~~

Nếu không có endpoint Ready, kiểm tra:

1. Service selector khớp Pod labels chưa?
2. Pod có `Ready=True` không, readiness probe có thực sự phản ánh khả năng phục vụ không?
3. `targetPort` được resolve đúng số cổng không?
4. Pod có đang terminating hoặc rollout kẹt không?
5. App có listen đúng cổng/giao thức/địa chỉ không?

Chỉ khi Service backend trong cluster hoạt động mới chuyển trọng tâm lên Ingress/Gateway, trừ khi bằng chứng chỉ rõ vấn đề upstream khác.

### 16.2. Bước 2 — DNS và địa chỉ ngoài

Đối chiếu:

- DNS A/AAAA/CNAME của hostname client.
- Địa chỉ thực của LB/Gateway/Ingress controller.
- Cổng 80/443, firewall và phạm vi public/internal.
- TTL DNS/cache và thời điểm đổi record.
- IP family IPv4/IPv6 của client và listener.

Một hostname trỏ tới IP của **Service ClusterIP** không tự làm dịch vụ khả dụng từ Internet: ClusterIP thường không được route ngoài cluster.

### 16.3. Bước 3 — TLS/SNI và certificate

Nếu kết nối TLS thất bại, đọc lỗi certificate validation và listener:

- Hostname/SNI có khớp `rules.host`/Gateway listener `hostname` và cert SAN không?
- Certificate đã hết hạn hoặc chain thiếu intermediate CA không?
- Có đang trộn HTTP port 80 với HTTPS port 443 không?
- Controller đã mount/đọc được Secret TLS đúng namespace/reference chưa?
- Gateway listener `tls.mode`/`certificateRefs` phù hợp không?
- Nếu TLS tiếp tới backend, proxy có dùng đúng trust store/backend hostname/protocol không?

**Không dùng `curl -k` làm tiêu chí PASS bảo mật.** Có thể dùng công cụ TLS để kiểm tra chain mà không phơi private key hoặc bỏ qua lỗi.

### 16.4. Bước 4 — IngressClass/controller hoặc Gateway controller

Với Ingress:

~~~bash
kubectl get ingressclasses
kubectl -n TEN_NAMESPACE get ingress TEN_INGRESS -o yaml
kubectl -n TEN_NAMESPACE describe ingress TEN_INGRESS
~~~

Với Gateway:

~~~bash
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl -n TEN_NAMESPACE get gateway TEN_GATEWAY -o yaml
kubectl -n TEN_NAMESPACE get httproute TEN_HTTPROUTE -o yaml
~~~

**Không xem API object tồn tại là bằng chứng data plane đã cập nhật.** Kiểm tra controller nào sở hữu class, controller health, Route/Gateway conditions, logs/events và entrypoint của implementation.

### 16.5. Bước 5 — controller đã route tới đúng Service port?

Ví dụ lỗi:

~~~text
Service:
  port: 80
  targetPort: 8080

HTTPRoute:
  backendRefs:
    - name: web-api
      port: 8080     <- SAI nếu Service không có port 8080
~~~

BackendRef phải tham chiếu **Service port 80**, không phải Pod containerPort 8080. Tương tự trong Ingress `backend.service.port.number`.

### 16.6. Bước 6 — NetworkPolicy và request flow

Một Pod client có thể gọi Service trực tiếp nhưng Ingress/Gateway controller không gọi được backend vì policy egress/ingress chỉ cho một số nguồn. Cần kiểm tra **nguồn mạng thực tế của proxy dataplane** và policy của backend Pod; đừng mở toàn namespace chỉ vì không rõ source labels.

Nếu lỗi chỉ xảy ra từ một vùng/client:

- Có thể là LB firewall, client IP policy, DNS cache hoặc traffic topology.
- Cũng có thể là node/backend cụ thể đang lỗi.
- Thu thập request ID, source context, status code, timestamps, proxy/backend logs và phân bố endpoint.

## 17. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Gợi ý vị trí lỗi | Kiểm tra đầu tiên |
| --- | --- | --- |
| Pod nội bộ gọi Service được, client Internet không gọi được | Lớp DNS/LB/Ingress/Gateway/network boundary | DNS/entrypoint/firewall/route |
| Ingress YAML tồn tại nhưng không có traffic | Thiếu/sai IngressClass/controller hoặc không có listener reachable | `get ingressclasses`, controller health, Events |
| Gateway/HTTPRoute tạo được nhưng Route `Accepted=False` | Listener attachment/hostname/allowedRoutes | `status.parents.conditions` và `Gateway.listeners` |
| HTTPRoute `ResolvedRefs=False` | Service/port/ReferenceGrant/filter reference lỗi | `backendRefs`, Service port và cross-namespace grant |
| Gateway `Programmed=False` | Controller chưa thiết lập data plane | Gateway conditions, controller logs, LB provisioning |
| LB `EXTERNAL-IP: <pending>` | Chưa có/không hoạt động cloud LB controller hoặc quota | Controller/events/cloud resources |
| DNS phân giải sai IP | DNS record hoặc cache | Đối chiếu authoritative DNS, ingress/gateway address |
| HTTPS sai hostname/cert | TLS listener, SNI, certificate | Cert SAN/chain, TLS Secret reference |
| 404 khi gọi host/path | Route không khớp hoặc backend thực sự trả 404 | Host header, route matches, access/backend logs |
| 502 sau rollout | Upstream protocol, Pod terminating, connection reset | Proxy upstream logs, readiness/drain |
| 503 khi backend scale về 0 | Không có endpoint khả dụng | EndpointSlice ready, Deployment replicas |
| 504 ở request chậm | Timeout hoặc upstream không phản hồi | Latency, app logs, proxy timeout config |
| ClusterIP có backend Ready nhưng proxy vẫn không kết nối | NetworkPolicy/CNI/dataplane/port | Source Pod network, policy, app listener |
| Ingress regex/rewrite không hoạt động | Annotation/feature phụ thuộc controller | Controller documentation, rendered config/status |
| HTTPRoute bị từ chối cross-namespace backend | Thiếu/sai ReferenceGrant | Namespace đích và grant hợp lệ |
| Route attach thành công nhưng TLS không có | Listener HTTPS/cert chưa cấu hình | Gateway listener/Ingress TLS và Secret |
| NodePort không truy cập được từ ngoài | Node reachability/firewall, trafficPolicy | Địa chỉ node, Service NodePort, policy |
| Client nhận cùng Pod nhiều lần | Keep-alive/sessionAffinity/flow routing | Nhiều kết nối mới, dataplane mode |
| Chỉ một backend Pod trả 5xx | Pod-specific issue hoặc version mismatch | EndpointSlice targetRefs, Pod logs/metrics |

### 17.1. Tránh sửa cùng lúc năm lớp

Khi gặp 503:

1. Xác định response do proxy hay backend tạo.
2. Đọc Service và EndpointSlice.
3. Kiểm tra readiness, labels, targetPort và backend listener.
4. Xem controller route/status.
5. Đọc logs/metrics ở nơi chỉ ra lỗi.

Nếu vừa sửa DNS, vừa thay Service port, vừa bỏ readiness, vừa mở NetworkPolicy, rất khó biết nguyên nhân thật và có thể tạo lỗ hổng bảo mật. Ưu tiên **một giả thuyết, một thay đổi được kiểm soát, một phép xác minh**.

## 18. Chọn công cụ cho các kiến trúc phổ biến

### 18.1. Microservices nội bộ trong một cluster

Ứng dụng `billing` gọi `orders-api` nội bộ qua Service DNS:

~~~text
billing Pod → orders-api.commerce.svc → Service → Pod orders Ready
~~~

Không cần Ingress hoặc Gateway chỉ để hai Pod trong cluster giao tiếp. Cần NetworkPolicy, authentication và retry phù hợp với nghiệp vụ.

### 18.2. Một API HTTP được truy cập công khai

Có thể dùng Ingress controller đã được quản trị:

~~~text
Client HTTPS → DNS → LB → Ingress controller
                      → Service API → Pod
~~~

Hoặc Gateway API nếu implementation và phân chia quyền đã sẵn sàng:

~~~text
Client HTTPS → DNS → Gateway listener + HTTPRoute
                      → Service API → Pod
~~~

Không bắt buộc cả Ingress **và** Gateway cùng xử lý một hostname. Khi di chuyển giữa hai mô hình, cần thiết kế migration DNS/LB/traffic rõ ràng để tránh route cạnh tranh.

### 18.3. Nhiều nhóm dùng chung hạ tầng ingress

Platform team sở hữu listener/certificate public; app teams chỉ được tạo route thuộc namespace và hostname đã phê duyệt. Gateway API thường diễn đạt tình huống này rõ ràng qua GatewayClass/Gateway, HTTPRoute `parentRefs`, `allowedRoutes` và ReferenceGrant.

Tuy nhiên nếu tổ chức đã có Ingress controller với bộ chính sách đáng tin cậy, việc chuyển sang Gateway API phải tính tới **feature parity**, controller support, cost, monitoring, admission và quy trình đào tạo.

### 18.4. TCP/UDP không phải HTTP

Ingress chuẩn chủ yếu mô tả HTTP(S). Một TCP database, DNS UDP hoặc giao thức game có thể cần Service loại LoadBalancer/NodePort; một số Gateway API route types khác như TCPRoute/TLSRoute/UDPRoute có khả năng và mức hỗ trợ phụ thuộc version/channel và implementation.

**Không tạo `HTTPRoute` cho một protocol không phải HTTP và kỳ vọng controller tự hiểu.** Kiểm tra supported route kinds trên Gateway listeners/controller và chọn dataplane tương thích.

### 18.5. StatefulSet peer discovery

StatefulSet thường cần headless Service để mỗi Pod có danh tính mạng tương đối ổn định, ví dụ:

~~~text
db-0.db-headless.data.svc.cluster.local
db-1.db-headless.data.svc.cluster.local
~~~

Ingress/Gateway HTTP không thay thế replication, quorum, leader election hoặc network peer protocol của database. Chỉ công bố endpoint quản trị/query ra ngoài khi đã có authentication, TLS, quyền mạng và yêu cầu vận hành phù hợp.

### 18.6. Môi trường Kubernetes managed

Một cloud provider có thể cấp:

- Service LoadBalancer controller.
- Ingress controller managed hoặc add-on.
- Gateway API controller/implementation và LB integration.
- DNS/certificate integrations riêng.

Chúng **không tự có chỉ vì cluster là managed Kubernetes**; cần kiểm tra tính năng đã được bật, phiên bản và quyền của tổ chức.

## 19. Những hiểu lầm phổ biến

**“Service, Ingress, Gateway đều là ba cách route y hệt nhau.”** Không. Service định danh backend; Ingress và Gateway API diễn đạt công bố/routing phía vào.

**“Cứ apply Ingress là có reverse proxy.”** Không. Cần Ingress controller hoạt động và entrypoint reachable.

**“IngressClass chính là Pod proxy.”** Không. Class định danh controller; proxy là data plane do implementation cung cấp.

**“GatewayClass là địa chỉ IP load balancer.”** Không. Class mô tả controller; Gateway listener và implementation lo hạ tầng tiếp nhận.

**“Gateway API không cần Service nữa.”** Không. HTTPRoute thường tham chiếu Service backend.

**“Gateway HTTPRoute có thể tự gắn vào mọi Gateway khác namespace.”** Không. Phải xét allowedRoutes, hostname, listener, RBAC và các điều kiện khác.

**“ReferenceGrant và allowedRoutes giống nhau.”** Không. allowedRoutes kiểm soát route attach; ReferenceGrant cấp phép tham chiếu chéo namespace tới đích phù hợp.

**“ReferenceGrant thay thế NetworkPolicy.”** Không. Nó cấp quyền tham chiếu cấu hình, không quyết định mọi luồng mạng runtime.

**“Service backend cần là LoadBalancer để Ingress gọi được.”** Không. ClusterIP thường là đủ và giảm exposure.

**“Trong Ingress backend.port dùng containerPort.”** Không; dùng **port của Service**.

**“Có host trong Ingress thì DNS sẽ tự tạo.”** Không mặc định. ExternalDNS hoặc hệ thống DNS phải được cấu hình riêng.

**“Thêm TLS Secret nghĩa là mọi hop đã mã hóa.”** Không. Cần kiểm tra client→edge và edge→backend riêng.

**“HTTPRoute Accepted=True bảo đảm trả HTTP 200.”** Không. Còn ResolvedRefs, Programmed, network, endpoints, app và policy.

**“GatewayProgrammed=True đồng nghĩa public Internet đã kết nối được.”** Không. Cần DNS, firewall, LB reachability và TLS đúng.

**“Ingress sẽ biến TCP bất kỳ thành HTTP.”** Không. Ingress chuẩn chủ yếu dùng HTTP(S); giao thức khác cần công cụ phù hợp.

**“LoadBalancer luôn là Internet public.”** Không. LB có thể internal theo hạ tầng.

**“Port-forward tới Service backend chứng minh Ingress/Gateway hoạt động.”** Không. Nó không đi qua layer routing phía ngoài.

**“Bỏ readiness để hết 503 là sửa đúng.”** Không. Có thể đưa traffic tới backend chưa sẵn sàng.

**“Gateway API mới hơn chắc chắn nhanh hơn Ingress.”** Không có kết luận chung; phụ thuộc implementation, dataplane và workload.

## 20. Bài tập tự đánh giá

1. Một Deployment đã có ClusterIP Service và các Pod Ready. Vì sao người dùng ngoài cluster vẫn không thể mở `http://web-api` theo tên ngắn trong Pod?
2. Phân biệt Service backend `web-api:80` với Service LoadBalancer dùng để công bố Ingress controller. Hai Service phục vụ mục đích gì?
3. Vì sao `kubectl apply -f ingress.yaml` thành công chưa đủ kết luận hostname đã public?
4. Ingress có `backend.service.port.number: 8080`, Service thực tế mở `port: 80` tới `targetPort: 8080`. Cần sửa giá trị nào trong Ingress?
5. IngressClass có tồn tại nhưng `Ingress.status.address` trống. Nêu ít nhất ba nhóm nguyên nhân cần kiểm tra.
6. `rules.host: shop.example.com` có tự tạo DNS record hay chứng chỉ TLS không?
7. Ingress `pathType: Prefix` khác `Exact` thế nào? Vì sao `ImplementationSpecific` cần kiểm tra controller?
8. GatewayClass, Gateway và HTTPRoute do những nhóm nào sở hữu trong mô hình phân tách trách nhiệm?
9. Một HTTPRoute `parentRefs` tới Gateway khác namespace. Cần kiểm tra những gì để route attach được?
10. HTTPRoute ở namespace `frontend` tham chiếu Service ở namespace `backend`. `allowedRoutes` của Gateway đã là `All`. Điều đó có loại bỏ nhu cầu ReferenceGrant cho backend không?
11. Gateway `Accepted=True` nhưng `Programmed=False`. Bạn nên ưu tiên điều tra backend Service hay Gateway controller/dataplane?
12. HTTPRoute `Accepted=True` nhưng `ResolvedRefs=False`. Những nguyên nhân có thể là gì?
13. HTTPRoute trỏ đúng Service `orders:80`, EndpointSlice không có Pod Ready. Vì sao client vẫn có thể nhận 503?
14. Vì sao client gọi 10 request HTTP trên một kết nối keep-alive không thể dùng để đánh giá phân phối 50/50 giữa hai Pod?
15. TLS kết thúc tại Ingress và backend dùng HTTP nội bộ. Có thể nói toàn bộ đường đi đã được TLS mã hóa không?
16. Một Service `LoadBalancer` có thể dùng mà không cần Ingress/Gateway không? Cho ví dụ.
17. Một hệ thống TCP không phải HTTP có nên dùng `HTTPRoute` không? Khi nào dùng Service LB hoặc route type khác?
18. Vì sao wildcard Gateway listener kết hợp `allowedRoutes: All` cần review bảo mật kỹ?
19. Bạn thử `kubectl port-forward svc/web-api` và nhận HTTP 200. Tại sao chưa chứng minh external DNS/LB/Ingress hoạt động?
20. Người dùng báo HTTPS lỗi certificate nhưng backend Pod Ready. Những thành phần nào cần kiểm tra?
21. Trong rolling update, vì sao Service và hostname vẫn ổn định nhưng vẫn có thể gặp 502/503 trong một số khoảng thời gian?
22. Nêu ít nhất sáu điểm cần kiểm tra khi `https://shop.example.com/api` trả 404/503 sau khi đổi route.
23. Nếu Gateway API CRD không có hoặc bạn thiếu RBAC, làm sao phân biệt và xử lý đúng mà không sửa cluster dùng chung?
24. Khi tổ chức chuyển từ Ingress sang Gateway API, vì sao nên tránh đồng thời công bố cùng một hostname qua hai entrypoint mà không có kế hoạch?

### Gợi ý đáp án

- **Câu 1:** ClusterIP và DNS tên ngắn thường chỉ có ý nghĩa trong mạng/search domain của cluster; client ngoài cần entrypoint/DNS phù hợp.
- **Câu 2:** Service backend chọn Pod; Service controller/LB cung cấp địa chỉ mạng cho reverse proxy nhận traffic.
- **Câu 3:** chỉ API object được nhận; cần controller, entrypoint, DNS, listener, TLS/network và backend khỏe.
- **Câu 4:** đổi Ingress backend port thành **80**, đúng Service port.
- **Câu 5:** class không có controller sống, controller không xử lý class, LB không cấp địa chỉ, status implementation chưa cập nhật hoặc thiếu quyền/hạ tầng.
- **Câu 6:** không; DNS và TLS Secret/certificate lifecycle là các công việc riêng.
- **Câu 7:** Prefix match theo cấu trúc tiền tố đường dẫn; Exact match chính xác; ImplementationSpecific phụ thuộc controller.
- **Câu 8:** GatewayClass thuộc mô hình platform/controller; Gateway do nhóm quản trị listener/hạ tầng; HTTPRoute do app team theo phạm vi được phép.
- **Câu 9:** parentRefs namespace/name, Gateway listener, allowedRoutes, route kind/hostname, RBAC/admission và status.
- **Câu 10:** không; allowedRoutes chỉ quyền attach, backend xuyên namespace thường cần ReferenceGrant từ chủ namespace đích.
- **Câu 11:** Gateway controller/khả năng lập trình dataplane và entrypoint trước; backend vẫn cần kiểm tra sau.
- **Câu 12:** Service/port sai, backend không tồn tại, tham chiếu cross-namespace thiếu ReferenceGrant hoặc reference/filter không hợp lệ.
- **Câu 13:** không có backend khả dụng, dù route/Service tên và port đúng.
- **Câu 14:** proxy có thể giữ flow/TCP connection trên một backend; không bảo đảm cân bằng theo từng HTTP request.
- **Câu 15:** không; client→edge có TLS, edge→backend cần xác minh riêng.
- **Câu 16:** có, ví dụ dịch vụ TCP chuyên dụng được đưa qua LB nội bộ hoặc public theo quy trình.
- **Câu 17:** không; dùng LB/NodePort hoặc route type/controller đúng với protocol khi được hỗ trợ.
- **Câu 18:** nhiều namespace có thể attach route ảnh hưởng domain công bố, dễ cạnh tranh hostname/quyền sở hữu.
- **Câu 19:** port-forward backend bỏ qua Ingress/Gateway/controller LB/DNS; chỉ xác minh kết nối tới backend qua API tunnel.
- **Câu 20:** DNS, SNI/hostname, TLS listener, certificate SAN/expiry/chain, Secret refs và policy HTTPS.
- **Câu 21:** readiness/endpoint update bất đồng bộ, Pod termination, connection reset, upstream timeout hoặc sai protocol.
- **Câu 22:** DNS, LB/listener, TLS, class/controller hoặc Gateway/Route conditions, host/path, Service port, EndpointSlice, NetworkPolicy và app logs.
- **Câu 23:** phân biệt `no resource type` với `Forbidden`; nhờ quản trị xác nhận CRD/controller và cấp quyền lab tối thiểu, không tự cài.
- **Câu 24:** có thể chia traffic không dự kiến, route cạnh tranh hoặc DNS cache không đồng bộ; cần staging, cutover, metrics, rollback rõ ràng.

## 21. Checklist thiết kế và phát hành ứng dụng

| Hạng mục | Cách kiểm tra | Tiêu chí |
| --- | --- | --- |
| Đúng cluster/namespace | `kubectl config current-context`, dùng `-n` | Không công bố nhầm môi trường |
| Backend Deployment Ready | `rollout status`, Pod Conditions, app metrics | Ứng dụng thật sự nhận request |
| Service selector/ports đúng | `get service`, Pod labels, EndpointSlice | Có backend Ready; route dùng Service port |
| Chọn loại công bố thích hợp | ClusterIP/LB/NodePort/Ingress/Gateway | Không mở public ngoài nhu cầu |
| Controller/CRD tồn tại | IngressClass hoặc GatewayClass/controller | Không chỉ apply YAML rỗng |
| Phân quyền route rõ | RBAC, allowedRoutes, ReferenceGrant | Không cho app team chiếm host/backend ngoài phạm vi |
| Host/path đúng | Ingress rules hoặc HTTPRoute hostnames/matches | Request được route đúng ứng dụng |
| DNS đúng entrypoint | A/AAAA/CNAME, domain owner, TTL | Client tới đúng điểm vào |
| TLS đáng tin cậy | SAN/chain/expiry/certificateRefs/Secret rotation | Không bypass validation, private key an toàn |
| NetworkPolicy/firewall phù hợp | Test client được phép/bị chặn | Traffic theo nguyên tắc quyền tối thiểu |
| Proxy/controller trạng thái tốt | Ingress events/status hoặc Gateway/Route conditions | Route đã được thực thi, không chỉ API Accepted |
| Readiness và termination | HTTP probes, SIGTERM, drain, grace period | Backend không nhận traffic quá sớm/quá muộn |
| Timeout/retry có kiểm soát | Client/edge/upstream settings, idempotency | Không tăng giao dịch trùng hoặc timeout mù |
| Observability | Edge access logs, request IDs, backend metrics | Khoanh vùng DNS/LB/proxy/Service/app |
| Không phụ thuộc Pod IP | Client gọi DNS/Service | Pod có thể thay mà client không đổi cấu hình |
| Có migration/rollback | Version route, DNS cutover, canary, alert | Có thể quay lại an toàn khi lỗi |

## 22. Dọn dẹp các tài nguyên lab

Trước khi xóa, kiểm tra namespace `edge-lab` chỉ chứa tài nguyên của bạn và không bị nhóm khác sử dụng:

~~~bash
kubectl -n edge-lab get deployment,pods,services
kubectl -n edge-lab get ingress
kubectl -n edge-lab get pvc
kubectl -n edge-lab get secrets,configmaps
~~~

Nếu Gateway API CRDs có trên cluster và bạn có quyền đọc:

~~~bash
kubectl -n edge-lab get gateway,httproute
~~~

Chỉ xóa những tài nguyên **lab cụ thể đã tạo**; lệnh có thể báo resource type không tồn tại nếu Gateway API chưa được cài — khi đó bỏ qua các dòng Gateway:

~~~bash
# Chỉ khi CRDs Gateway API tồn tại
kubectl -n edge-lab delete httproute demo-web-route --ignore-not-found
kubectl -n edge-lab delete gateway demo-gateway --ignore-not-found
kubectl -n edge-lab delete ingress demo-ingress --ignore-not-found
kubectl -n edge-lab delete pod demo-client --ignore-not-found
kubectl -n edge-lab delete deployment demo-web --ignore-not-found
kubectl -n edge-lab delete service demo-web --ignore-not-found
~~~

Nếu `edge-lab` do bạn tạo riêng, đã kiểm tra không có tài nguyên khác cần giữ, có thể xóa namespace:

~~~bash
kubectl delete namespace edge-lab
~~~

**Không xóa namespace dùng chung.** Xóa namespace có thể dọn nhiều đối tượng namespaced mà `kubectl get all` không hiển thị đầy đủ, kể cả PVC và Secret. Không xóa IngressClass, GatewayClass, CRDs hoặc controller/LB mà tổ chức đã triển khai: chúng là hạ tầng dùng chung, **không thuộc phạm vi lab này**.

## Ghi nhớ

**Service cung cấp tên/cổng và tập backend Pod ổn định ở mức logic; Ingress khai báo HTTP(S) host/path đi vào Service và phải có Ingress controller; Gateway API tách GatewayClass/Gateway (hạ tầng listener) khỏi HTTPRoute (quy tắc ứng dụng), có allowedRoutes/ReferenceGrant để quản lý quan hệ giữa nhóm/namespace.** Cả Ingress lẫn Gateway API không tự sinh DNS, TLS certificate, load balancer hay backend khỏe chỉ bằng việc tạo YAML. Chúng thường tiếp tục dùng Service và EndpointSlice để kết nối tới Pod Ready. Khi công bố ứng dụng, cần kiểm tra tuần tự DNS → LB/listener → controller và route status → Service port/EndpointSlice → Pod/app, đồng thời bảo vệ bằng RBAC, NetworkPolicy, TLS, authorization và vận hành readiness/graceful shutdown. **Chọn đúng ranh giới trách nhiệm giữa Service, Ingress và Gateway giúp thay đổi Pod an toàn, mở rộng hệ thống có kiểm soát và khắc phục sự cố dựa trên bằng chứng thực tế.**
