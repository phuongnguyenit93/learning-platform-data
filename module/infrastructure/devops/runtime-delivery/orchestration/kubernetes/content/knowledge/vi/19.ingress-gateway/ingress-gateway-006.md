# Gateway API và yêu cầu CRD cùng bộ điều khiển hỗ trợ

> **Chương: Ingress và Gateway.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm là **Gateway API không tự hoạt động chỉ vì YAML có `kind: Gateway`**: cluster phải phục vụ **CRD/API version phù hợp**, có **Gateway controller triển khai các tài nguyên đó**, cùng **dataplane, mạng, quyền và cấu hình** tương ứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Gateway API là tập **API mở rộng thông qua CRD**, không đồng nhất với Ingress API tích hợp sẵn, Service `LoadBalancer` hay một reverse proxy.
2. Phân biệt trách nhiệm của **Gateway API CRD**, **Gateway controller**, **Gateway dataplane** và các thành phần Kubernetes thông thường như Service, EndpointSlice, CNI và DNS.
3. Nhận diện `GatewayClass`, `Gateway`, `HTTPRoute` và `ReferenceGrant`; biết phạm vi namespace, quyền sở hữu và luồng tham chiếu.
4. Kiểm tra bằng `kubectl`: API group/version thực được phục vụ, CRD tồn tại, `GatewayClass.spec.controllerName` phù hợp, trạng thái `Accepted/Programmed/ResolvedRefs` và địa chỉ listener.
5. Viết manifest mẫu cho HTTP routing tới Service, phân biệt `listener.port`, `HTTPRoute.backendRefs.port` và `Service.targetPort`.
6. Giải thích cách xử lý **cross-namespace attachment**, `allowedRoutes` và `ReferenceGrant` mà không vô tình mở quyền truy cập trái phép.
7. Chọn đúng hướng chẩn đoán khi Gateway/HTTPRoute được API chấp nhận nhưng không có địa chỉ, route chưa attach, backend chưa được giải quyết hoặc request trả 404/503/timeout.
8. Đánh giá rủi ro TLS, exposure, controller-specific features và version compatibility trước khi áp trên cluster production.

## 1. Gateway API là gì, và vì sao “kubectl apply thành công” chưa đủ?

Kubernetes có nhiều cách đưa lưu lượng vào workload:

- **Service `ClusterIP`**: địa chỉ logic trong cluster, định tuyến tới backend Pod.
- **Service `NodePort`/`LoadBalancer`**: cung cấp đường L4 ở mức Service; việc cấp load balancer ngoài phụ thuộc tích hợp/provider.
- **Ingress**: tài nguyên API để khai báo một số quy tắc HTTP/HTTPS; vẫn cần **Ingress controller** tương ứng.
- **Gateway API**: tập API mở rộng giàu cấu trúc hơn, tách trách nhiệm quản trị lớp hạ tầng và routing ứng dụng, hỗ trợ các loại route và listener theo khả năng triển khai.

**Gateway API là đặc tả và các tài nguyên Kubernetes**, không phải một proxy do API server tự chạy. Các tài nguyên cốt lõi thường thuộc API group `gateway.networking.k8s.io`. Chúng được cung cấp bởi **CustomResourceDefinition (CRD)** cài trên cluster. Một **Gateway controller** cụ thể phải theo dõi các đối tượng đó và lập trình hệ thống forwarding/proxy thực tế.

```mermaid
flowchart TB
    DEV["Nhóm ứng dụng tạo HTTPRoute"] --> API["Kubernetes API<br/>Gateway API CRDs"]
    PLATFORM["Nhóm nền tảng tạo GatewayClass/Gateway"] --> API
    API --> CTRL["Gateway controller<br/>đối soát desired state"]
    CTRL --> STATUS["Ghi status/conditions"]
    CTRL --> DP["Gateway dataplane<br/>proxy, listener, LB theo triển khai"]
    EXT["HTTP client"] -->|"DNS/routing/TLS"| DP
    DP -->|"backendRef"| SVC["Service: port"]
    SVC --> EP["EndpointSlice / Pod IP: targetPort"]
    EP --> APP["Application container"]
```

**Cần phân biệt hai đường:**

1. **Control plane:** API nhận YAML → controller đọc tài nguyên → controller đối soát và báo status → cấu hình dataplane.
2. **Data plane:** client gửi HTTP/TCP → load balancer/proxy thực → Service/backend → Pod ứng dụng.

**API server nhận thành công** một `Gateway` chỉ chứng minh schema, RBAC và admission tại thời điểm ghi cho phép object tồn tại. Nó **không chứng minh** controller đã nhận, listener đã được cấu hình, DNS đã trỏ đúng hay backend đã trả lời request.

### 1.1 Bốn lớp “đã sẵn sàng” khác nhau

| Lớp | Tín hiệu cần tìm | Điều tín hiệu đó chưa bảo đảm |
|---|---|---|
| **API/CRD** | `kubectl api-resources` thấy `gateways`, `httproutes`. | Đã cài một controller hoạt động. |
| **Controller chấp nhận khai báo** | `GatewayClass`/`Gateway`/`HTTPRoute` có conditions thích hợp, ví dụ `Accepted=True`. | Dataplane đã nhận traffic ngoài. |
| **Dataplane đã lập trình** | `Gateway.status.conditions` có `Programmed=True` và listener hợp lệ, nếu implementation báo đúng. | DNS/public routing/firewall và TLS ngoài đã hoạt động. |
| **Request end-to-end** | Client thực tế truy cập hostname/port đúng, backend trả status/response phù hợp. | Tất cả route và backend đều khỏe, hoặc có bảo đảm zero-downtime. |

Không đánh đồng `Gateway.status.addresses` với “đã có public IP” trong mọi cluster: controller có thể cung cấp private IP, hostname, địa chỉ trên một mạng nội bộ, hoặc để trống khi đang đợi cấp tài nguyên.

## 2. Điều kiện tiên quyết: CRD, version và controller

### 2.1 Gateway API không phải API tích hợp sẵn trong core cluster

Trong Kubernetes, `Ingress` thuộc API group `networking.k8s.io` được định nghĩa như tài nguyên tích hợp. Ngược lại, các loại `GatewayClass`, `Gateway`, `HTTPRoute`, `ReferenceGrant` thuộc Gateway API cần **CRD** tương ứng để API server hiểu chúng.

Một cluster Kubernetes mới **không được mặc nhiên coi là có Gateway API CRDs**. Tùy nền tảng:

- Nhà cung cấp managed Kubernetes hoặc đội platform có thể cài CRD sẵn.
- Chart/installer của Gateway controller có thể cài CRD theo quy trình riêng.
- CRD có thể được quản lý **tách biệt** với controller, theo version của Gateway API.
- Một cluster có CRD nhưng **không có controller**: object có thể được lưu mà không có ai thực thi.
- Một cluster có controller cài đặt nhưng **không có CRD/version tương thích**: manifest sẽ bị từ chối hoặc controller không đối soát đúng.

**Không khuyến nghị** ứng dụng tự cài/ghi đè CRD cluster-scoped trong production. Nâng cấp CRD phải phối hợp với controller đang chạy, API served/storage versions, conversion schema và các route hiện hữu của nhiều namespace.

### 2.2 Standard và Experimental channel không tương đương

Gateway API có các kênh phát hành như **Standard** và **Experimental**. Nhóm tài nguyên và trường được phục vụ có thể khác nhau giữa các bundle và giữa các bản Gateway API:

| Thành phần | Đặc điểm thông thường | Điều cần xác minh |
|---|---|---|
| **GatewayClass, Gateway, HTTPRoute** | Các tài nguyên quan trọng trong bộ Standard hiện đại, thường được phục vụ ở `gateway.networking.k8s.io/v1`. | CRD/version thực, controller có hỗ trợ tính năng mong muốn không. |
| **ReferenceGrant** | Cho phép một số tham chiếu từ namespace khác; nhiều bản triển khai phục vụ `v1beta1`. | Version đang được CRD phục vụ trước khi viết manifest. |
| **GRPCRoute, TCPRoute, TLSRoute, UDPRoute và tính năng nâng cao** | Mức ổn định/kênh phát hành và độ hỗ trợ phụ thuộc loại route, phiên bản Gateway API, controller. | Không mặc định mọi kind đều có trong Standard hoặc được controller xử lý. |
| **HTTPRoute filters, timeouts, retries, mirroring, policy extension** | Có core/extended/implementation-specific features tùy đặc tả và bản phát hành. | Capability thực tế và conformance của controller. |

**Lưu ý về phiên bản:** Tài liệu và ví dụ trong bài dùng `gateway.networking.k8s.io/v1` cho `GatewayClass`, `Gateway` và `HTTPRoute` trên một cluster phục vụ phiên bản đó. Một cluster cũ có thể chỉ phục vụ `v1beta1` hoặc chưa có CRD. **Không đổi bừa `apiVersion`**: cần đọc đúng schema cho bản đang dùng.

Phiên bản Kubernetes **không đủ** để suy ra phiên bản Gateway API: hai vòng đời phát hành độc lập. Tương tự, cùng một version CRD không bảo đảm hai Gateway controller triển khai mọi optional feature như nhau.

### 2.3 Kiểm tra CRD/API group (lệnh chỉ đọc)

```bash
kubectl config current-context
kubectl version
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get crd \
  gatewayclasses.gateway.networking.k8s.io \
  gateways.gateway.networking.k8s.io \
  httproutes.gateway.networking.k8s.io
kubectl get gatewayclasses
```

Nếu các CRD chưa cài, lệnh có thể báo `NotFound`/“the server doesn't have a resource type”. Điều đó là một **blocker triển khai**, không phải lỗi cú pháp HTTPRoute đơn thuần.

Kiểm tra schema được phục vụ nếu API hỗ trợ:

```bash
kubectl explain gateway.spec --api-version=gateway.networking.k8s.io/v1
kubectl explain gateway.spec.listeners --api-version=gateway.networking.k8s.io/v1
kubectl explain httproute.spec --api-version=gateway.networking.k8s.io/v1
kubectl explain gatewayclass.spec --api-version=gateway.networking.k8s.io/v1
```

Đối với CRD optional:

```bash
kubectl get crd referencegrants.gateway.networking.k8s.io
kubectl api-resources --api-group=gateway.networking.k8s.io -o wide
```

**Cẩn trọng:** `kubectl explain` thành công chỉ cho biết schema hiện diện, không nói controller có hỗ trợ trường đó hay không. Một controller cũng có thể chưa triển khai tính năng optional dù API server chấp nhận YAML.

### 2.4 Các bước xác nhận controller ngoài CRD

Cần quan sát:

1. `kubectl get gatewayclass -o yaml` và kiểm tra class có `spec.controllerName` đúng cho Gateway controller nào.
2. `GatewayClass.status.conditions`, đặc biệt `Accepted`, và reason/message nếu không được chấp nhận.
3. Deployment/DaemonSet hoặc control plane của controller **đang hoạt động** theo tài liệu nhà cung cấp. Tên namespace/pod controller không thống nhất giữa các sản phẩm.
4. Service/LoadBalancer/proxy dataplane được controller tạo hoặc quản lý theo kiến trúc.
5. Logs, metrics, events và Gateway/Route conditions phản ánh quá trình reconcile.
6. Quyền RBAC, certificate/Secret, Service backend, CNI, firewall và DNS có đầy đủ hay không.

**Ví dụ các họ triển khai:** Envoy Gateway, Istio, Cilium, NGINX Gateway Fabric, Traefik và một số cloud Gateway controller. Đây là **những ví dụ để nhận diện loại controller**, không phải bảo đảm bản cài của mỗi sản phẩm đều xử lý mọi Gateway API resource/filter hoặc version. Phải kiểm tra ma trận hỗ trợ của đúng controller/version đang chạy.

## 3. Bốn tài nguyên quan trọng và trách nhiệm quản trị

### 3.1 Bảng phạm vi

| Tài nguyên | Scope | Vai trò chính | Người quản trị điển hình |
|---|---|---|---|
| **GatewayClass** | Cluster-scoped | Chọn implementation/controller xử lý một họ Gateway, có thể kèm tham số implementation-specific. | Platform/cluster administrator. |
| **Gateway** | Namespaced | Khai báo điểm nhận traffic, listener hostname/port/protocol/TLS và policy cho phép Route gắn vào. | Infrastructure/network team hoặc nhóm sở hữu gateway. |
| **HTTPRoute** | Namespaced | Khai báo host/path/header matching, filter và backend forwarding tới Service. | Application/service team. |
| **ReferenceGrant** | Namespaced, nằm tại namespace **tài nguyên đích** | Cho phép một loại tham chiếu nhất định **từ namespace khác** tới tài nguyên trong namespace này. | Chủ sở hữu tài nguyên đích/platform. |

Các loại route khác như `GRPCRoute` hoặc `TLSRoute` phục vụ giao thức/hành vi khác, phụ thuộc CRD/controller. Bài tập trung vào HTTPRoute để làm rõ điều kiện tiên quyết chung.

### 3.2 GatewayClass: chọn ai sẽ đối soát

Ví dụ mang tính **khái niệm**, không áp dụng vào cluster nếu controller chưa được xác nhận:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: approved-gateway-class
spec:
  controllerName: example.net/approved-gateway-controller
```

`example.net/approved-gateway-controller` chỉ là **placeholder hợp lệ về ý tưởng**, không phải tên controller thực tế. Một controller thực sẽ công bố **controllerName chính xác** trong tài liệu hoặc tài nguyên GatewayClass đã có.

Khi Gateway tham chiếu:

```yaml
spec:
  gatewayClassName: approved-gateway-class
```

API server **không suy luận** rằng tên class đó phù hợp chỉ vì tồn tại. Cần controller thực sự chấp nhận class, phù hợp controllerName và hỗ trợ listener/route mong muốn.

**Không tạo GatewayClass chỉ để thử** nếu bạn không quản trị controller đó. GatewayClass là tài nguyên cluster-scoped; tạo một class với `controllerName` giả có thể được API chấp nhận nhưng không có controller nào xử lý, khiến các Gateway trỏ vào nó mãi không Programmed.

### 3.3 Gateway: khai báo listener, không phải Pod

`Gateway` mô tả chỗ nhận lưu lượng. Một Gateway có thể có listener HTTP/HTTPS và trong các controller phù hợp có thể hỗ trợ TCP/TLS khác. Các trường thường gặp:

- `spec.gatewayClassName`: chọn controller thông qua GatewayClass.
- `spec.listeners[].name`: tên listener, dùng trong `HTTPRoute.parentRefs[].sectionName`.
- `port` và `protocol`: cổng/giao thức tiếp nhận ở Gateway.
- `hostname`: giới hạn tên host mà listener có thể chấp nhận.
- `tls`: cấu hình TLS (chỉ khi giao thức/chế độ hỗ trợ).
- `allowedRoutes`: các loại Route và namespace được phép attach.

Một Gateway resource **không đồng nghĩa một Pod hay Service cụ thể**. Controller có thể triển khai nhiều proxy Pod, LB, cấu hình hạ tầng ngoài cluster hoặc phương thức khác.

### 3.4 HTTPRoute: khai báo host/path và Service backend

`HTTPRoute` thường liên kết với Gateway bằng `parentRefs` và các rule định tuyến:

- `parentRefs.name`: tên Gateway được tham chiếu.
- `parentRefs.namespace`: chỉ định khi Gateway ở namespace khác với HTTPRoute; nếu bỏ, dùng cùng namespace theo mặc định.
- `parentRefs.sectionName`: tên listener cụ thể để attach.
- `hostnames`: hostnames được Route yêu cầu, phải có giao với listener hostname.
- `rules[].matches[]`: HTTP match như PathPrefix hoặc Exact (tùy schema).
- `rules[].backendRefs[]`: backend Service name/namespace/port và weight nếu dùng.

**Quan trọng về port:** `HTTPRoute.backendRefs.port` là **Service port**, **không** phải port của container. Service tiếp tục map port tới `targetPort` của Pod.

### 3.5 ReferenceGrant: quyền tham chiếu khác namespace

Khi một HTTPRoute trong namespace `app-a` muốn tham chiếu tới **Service backend** trong namespace `shared-backend`, cần sự cho phép từ **namespace đích** bằng ReferenceGrant tương ứng.

Nhưng khi HTTPRoute ở namespace khác muốn **attach vào Gateway**, Gateway owner dùng **`allowedRoutes`** để quyết định. Với trường hợp attach này, **không dùng ReferenceGrant thay thế allowedRoutes**. Đây là hai luồng ủy quyền khác nhau:

- **Attach Route → Gateway khác namespace:** do `Gateway.spec.listeners[].allowedRoutes.namespaces` kiểm soát.
- **BackendRef Route → Service khác namespace:** do `ReferenceGrant` ở **namespace của Service đích** kiểm soát.

Không thêm `ReferenceGrant` chỉ vì “HTTPRoute và Gateway khác namespace” nếu Route chỉ attach Gateway; xem đúng loại tham chiếu.

## 4. Từ YAML tới một HTTP request: các bước phải cùng thành công

```mermaid
flowchart LR
    U["Client: GET /api<br/>Host: demo.gateway.example.test"] --> DNS["DNS / IP của Gateway"]
    DNS --> L["Gateway dataplane listener:80"]
    C["GatewayClass<br/>controllerName"] --> G["Gateway: listener http"]
    G --> R["HTTPRoute parentRef + host/path"]
    C -. "Gateway controller đối soát" .-> L
    R -. "Controller lập trình route" .-> L
    L -->|"Đã match"| S["Service web:8080"]
    S -->|"targetPort http"| P["Pod web:80 (Ready)"]
```

Những bước cần kiểm tra:

1. **API:** CRD hiểu `GatewayClass/Gateway/HTTPRoute` đúng version.
2. **Class:** GatewayClass được controller hỗ trợ chấp nhận.
3. **Gateway:** Listener hợp lệ, route kind/namespace được phép, dataplane được lập trình.
4. **Route:** parentRef trỏ đúng Gateway/listener, hostname giao nhau, route được chấp nhận.
5. **Refs:** backend Service tồn tại, port đúng, tham chiếu qua namespace đã được cho phép.
6. **Backend:** Service có EndpointSlice Ready, Pod chạy ứng dụng thực nghe `targetPort`.
7. **Network:** Client đi tới đúng Gateway address/hostname, firewall/LB/NAT/TLS không cản.
8. **HTTP:** Host, path, method, filter và ứng dụng trả kết quả mong muốn.

**Một lỗi phổ biến:** `kubectl get httproute` có object nhưng `HTTPRoute.status.parents` không có entry/condition đúng controller. Route **chưa chắc được controller theo dõi**. Đọc cả GatewayClass, Gateway và Route status, thay vì chỉ nhìn object tồn tại.

## 5. Manifest lab: Gateway và HTTPRoute tối giản

**Phạm vi:** cluster lab có Gateway API CRD `v1` và **Gateway controller/class đã được đội platform phê duyệt**. Ví dụ dưới đây không tự cài CRD hoặc controller và **không chứa GatewayClass giả để áp**.

**Cảnh báo hạ tầng:** Tạo Gateway có thể khiến controller cấp một load balancer thật, thậm chí public IP, tùy class. Trước khi apply, xác nhận class dành cho **lab/internal traffic**, chính sách exposure, chi phí, quota và quyền. Nếu không có class phù hợp, dừng ở đọc manifest và thảo luận trạng thái; không tự cấp public gateway production.

### 5.1 Chuẩn bị namespace và chọn class

Lệnh chỉ đọc:

```bash
kubectl config current-context
kubectl get gatewayclasses -o wide
kubectl get gatewayclasses -o yaml
kubectl get namespace gateway-lab
kubectl auth can-i create gateways.gateway.networking.k8s.io -n gateway-lab
kubectl auth can-i create httproutes.gateway.networking.k8s.io -n gateway-lab
```

Nếu namespace `gateway-lab` chưa có và bạn có quyền tạo trên **cluster lab**, mới chạy:

```bash
# Lệnh GHI, chỉ trên cluster lab được cấp quyền:
kubectl create namespace gateway-lab
```

Chọn một GatewayClass **đang Accepted**, đúng controller và đã được phép tạo Gateway trong lab. Ghi chính xác tên class và thay placeholder `REPLACE_WITH_APPROVED_GATEWAY_CLASS` trong manifest phía dưới. Nếu không có GatewayClass, **không** sáng tác tên class tùy ý.

### 5.2 Tạo backend Deployment và Service

Lưu vào `gateway-demo-backend.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: gateway-lab
  labels:
    app.kubernetes.io/name: gateway-demo-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: gateway-demo-web
  template:
    metadata:
      labels:
        app: gateway-demo-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: gateway-lab
spec:
  type: ClusterIP
  selector:
    app: gateway-demo-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Nginx trong ví dụ thường trả trang mặc định ở TCP/80. Đây là **lab minh họa**; production cần image digest đã duyệt, cách chạy non-root, Pod Security, TLS và các policy phù hợp. Nếu cluster chặn image/port vì security policy, dùng image được nền tảng cho phép thay vì tắt chính sách production.

### 5.3 Tạo Gateway HTTP listener

Lưu vào `gateway-demo.yaml`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: gateway-lab
spec:
  gatewayClassName: REPLACE_WITH_APPROVED_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: demo.gateway.example.test
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Same
```

Giải thích:

- `gatewayClassName` phải **trùng tên GatewayClass thật** trong cluster, không để nguyên placeholder khi apply.
- `listeners[].name: http` định danh listener để HTTPRoute dùng `sectionName: http`.
- `port: 80` là port **Gateway listener** phía client; không phải Service port.
- `hostname: demo.gateway.example.test` là **tên miền .test dành cho bài lab**; Kubernetes không tự đăng ký DNS công cộng cho nó.
- `allowedRoutes.namespaces.from: Same` chỉ cho phép HTTPRoute cùng namespace Gateway attach vào listener này; đây là mặc định hẹp, dễ kiểm soát.
- Controller quyết định cách tạo proxy/LB phù hợp với GatewayClass; Gateway resource không tự tạo public IP.

### 5.4 Tạo HTTPRoute trỏ tới Service port 8080

Lưu vào `gateway-demo-route.yaml`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: gateway-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - demo.gateway.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
```

HTTPRoute này yêu cầu listener `http` của Gateway nhận HTTP requests đến host `demo.gateway.example.test` và chuyển path bắt đầu bằng `/` tới **Service `web`, port 8080**. Service sau đó chuyển tới **PodIP:80** theo named targetPort `http`.

| Lớp | Ví dụ | Ý nghĩa |
|---|---|---|
| Client/Gateway listener | `demo.gateway.example.test:80` | Cổng nhận request của Gateway. |
| HTTPRoute parentRef | `demo-gateway`, `sectionName: http` | Gắn vào đúng listener. |
| HTTPRoute backendRef | `name: web`, `port: 8080` | Tham chiếu **Service port**. |
| Service targetPort | `http` | Trỏ đến named port của Pod, ở đây TCP/80. |
| Pod containerPort | 80 | Metadata cổng; ứng dụng Nginx thật phải lắng nghe TCP/80. |

**Lưu ý:** nếu Service chưa tồn tại hoặc backendRef port dùng `80` trong khi Service chỉ khai báo `8080`, route có thể bị đánh dấu `ResolvedRefs=False` hoặc chuyển traffic lỗi tùy controller. Không sửa `containerPort` để “đổi” HTTPRoute port.

## 6. Kiểm tra việc Gateway API thực sự hoạt động

### 6.1 Kiểm tra API/CRD và schema trước khi áp dụng

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl explain gateway.spec --api-version=gateway.networking.k8s.io/v1
kubectl explain httproute.spec --api-version=gateway.networking.k8s.io/v1
kubectl get gatewayclass REPLACE_WITH_APPROVED_GATEWAY_CLASS -o yaml
```

Tên placeholder ở dòng cuối **phải thay bằng class thật**. Nếu CRD không được phục vụ hoặc class chưa Accepted, dừng và trao đổi đội platform. Không chạy lệnh cài cluster-scoped CRD tự phát để chữa lỗi.

### 6.2 Server dry-run và apply có kiểm soát

```bash
kubectl apply --dry-run=server -f gateway-demo-backend.yaml
kubectl apply --dry-run=server -f gateway-demo.yaml
kubectl apply --dry-run=server -f gateway-demo-route.yaml

kubectl diff -f gateway-demo-backend.yaml
kubectl diff -f gateway-demo.yaml
kubectl diff -f gateway-demo-route.yaml

# Lệnh GHI, chỉ khi cluster/class/namespace lab đã được duyệt:
kubectl apply -f gateway-demo-backend.yaml
kubectl rollout status deployment/web -n gateway-lab --timeout=180s
kubectl apply -f gateway-demo.yaml
kubectl apply -f gateway-demo-route.yaml
```

**Server dry-run** chỉ xác nhận API/admission ở thời điểm kiểm tra; không kiểm tra DNS ngoài, dataplane provision, TLS hoặc ứng dụng end-to-end. `kubectl diff` có thể trả exit code 1 khi có khác biệt dự kiến.

Một Route có thể được tạo **trước** backend Service/Gateway rồi tạm thời `ResolvedRefs=False`; ở lab ta triển khai backend trước để quy trình rõ ràng, không phải do API bắt buộc tuyệt đối theo thứ tự đó.

### 6.3 Đọc trạng thái class, Gateway và HTTPRoute

```bash
kubectl get gatewayclasses
kubectl get gateways -n gateway-lab
kubectl get httproutes -n gateway-lab

kubectl describe gateway demo-gateway -n gateway-lab
kubectl describe httproute web-route -n gateway-lab

kubectl get gateway demo-gateway -n gateway-lab -o yaml
kubectl get httproute web-route -n gateway-lab -o yaml

kubectl get svc web -n gateway-lab
kubectl get endpointslices -n gateway-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get pods -n gateway-lab -l app=gateway-demo-web -o wide
```

Ở các tài nguyên Gateway API, đừng chỉ đọc `metadata.creationTimestamp`. Chú ý:

- `GatewayClass.status.conditions`: class có được controller chấp nhận không, reason/message gì?
- `Gateway.status.conditions`: `Accepted`, `Programmed` tùy schema/controller; địa chỉ đã được công bố chưa?
- `Gateway.status.listeners[]`: listener nào, condition `Accepted/ResolvedRefs/Programmed/Conflicted` hoặc tương ứng, số route attach?
- `HTTPRoute.status.parents[]`: **controllerName**, parentRef và conditions `Accepted/ResolvedRefs`.
- `conditions[].observedGeneration`: condition có phản ánh bản spec mới nhất không?
- `EndpointSlice.endpoints[].conditions.ready`: backend Pod đã Ready chưa?

**Quan trọng:** các điều kiện chỉ có giá trị khi thuộc **controller bạn định dùng** và cập nhật cho đúng generation. Một route có thể có nhiều `status.parents` khi attach nhiều Gateway; đừng trộn kết quả của các parent/controller khác nhau.

### 6.4 Test request HTTP đúng Host và đúng Gateway address

Sau khi Gateway được controller lập trình và **có địa chỉ thực** trong `status.addresses`, trước hết xác nhận địa chỉ đó có route từ **client lab được phép** tới listener port 80.

Với địa chỉ là **IPv4** và client có thể truy cập:

```bash
# Thay <gateway-ip> bằng IP thật lấy từ Gateway.status.addresses.
# Tham số --resolve buộc curl dùng IP này nhưng gửi Host đúng.
curl -v --connect-timeout 5 \
  --resolve demo.gateway.example.test:80:<gateway-ip> \
  http://demo.gateway.example.test/
```

Hoặc với endpoint đã có DNS được triển khai bởi đội platform:

```bash
curl -v --connect-timeout 5 http://demo.gateway.example.test/
```

**Chú ý:** `.test` là domain thử nghiệm, không có bản ghi DNS public tự động. Dòng `curl` thứ hai chỉ hoạt động nếu **môi trường lab đã cấu hình DNS phù hợp**, ví dụ resolver riêng hoặc bản ghi test đã được duyệt. Nếu Gateway báo hostname thay vì IP, hãy dùng DNS nội bộ hoặc công cụ được platform cung cấp; `--resolve` với placeholder IP không áp trực tiếp cho hostname chưa được phân giải.

Kết quả HTTP cần diễn giải:

- **200 và trang Nginx demo:** đường listener → route → backend hoạt động cho request đó.
- **404:** request có thể đã tới Gateway/proxy nhưng **không match host/path/listener**, hoặc do ứng dụng trả 404. Xem response headers và logs.
- **503:** route có thể match nhưng backend/EndpointSlice không khả dụng, hoặc là lỗi proxy/application. Đọc conditions và logs.
- **Timeout:** có thể do DNS, LB/firewall, gateway listener, route mạng hoặc backend; cần khoanh bằng từng tầng.
- **TLS/certificate error:** chỉ khi dùng HTTPS; không áp vào listener HTTP mẫu này.

Không đánh giá Gateway bằng `curl http://<gateway-ip>/` mà **không gửi Host đúng** trong trường hợp listener giới hạn hostname; request có thể bị từ chối/404 dù Gateway vận hành bình thường.

### 6.5 Khi không có Gateway address

Một số controller cấp địa chỉ sau khi tạo LB; một số yêu cầu cấu hình hạ tầng riêng hoặc chỉ expose trong mạng nội bộ. Nếu `status.addresses` trống:

1. Kiểm tra GatewayClass Accepted và Gateway conditions.
2. Xem controller logs/events bằng quyền được cấp và các tài nguyên LB/proxy do controller quản lý.
3. Đọc tài liệu của đúng implementation: Gateway có cần Service `LoadBalancer`, địa chỉ tĩnh hay cấu hình class parameters không?
4. Xem quota, IAM, cloud integration, firewall và IP pool.
5. **Không tự chỉ định một IP bất kỳ vào Gateway.status**; status do controller quản lý.

Nếu không được quyền xem controller, báo đội platform cùng các conditions/status và namespace, **không tự cài controller thứ hai có cùng controllerName**.

## 7. HTTPS, TLS và certificate: controller không tự phát chứng chỉ

Gateway API có thể khai báo HTTPS listener và TLS termination, nhưng:

- Cần **controller hỗ trợ HTTPS/TLS mode** được khai báo.
- Cần chứng chỉ/key hợp lệ trong **Kubernetes Secret** hoặc nguồn được implementation hỗ trợ.
- Secret phải ở phạm vi namespace cho phép, quyền đọc được kiểm soát; tham chiếu khác namespace cần cơ chế ủy quyền phù hợp.
- Gateway API **không tự làm ACME/cấp certificate** chỉ vì `protocol: HTTPS`; có thể cần cert-manager hoặc nền tảng cấp chứng chỉ riêng.

Ví dụ trích đoạn `Gateway.spec.listeners` (chỉ thay trong môi trường có sẵn Secret `gateway-lab-tls` và controller phù hợp):

```yaml
spec:
  listeners:
    - name: https
      hostname: demo.gateway.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: gateway-lab-tls
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Same
```

Đoạn này **không phải manifest Gateway đầy đủ**; khi dùng phải có `apiVersion`, `kind`, `metadata` và `spec.gatewayClassName`. HTTPRoute muốn attach vào listener mới phải trỏ đúng `sectionName: https` hoặc khai báo parent hợp lệ tương ứng.

### 7.1 Những bẫy TLS

| Vấn đề | Hậu quả | Kiểm tra |
|---|---|---|
| Secret TLS không tồn tại hoặc sai namespace | Listener có thể `ResolvedRefs=False` hoặc không Programmed. | Secret metadata, `certificateRefs`, Gateway status. |
| Chứng chỉ hết hạn/sai tên | TLS verification trên client thất bại. | SAN, expiry, SNI và certificate chain bằng công cụ an toàn. |
| Gateway chỉ có HTTP listener | Gọi `https://...:443` không hoạt động. | `Gateway.spec.listeners`, dataplane addresses/ports. |
| Listener hostname khác HTTPRoute hostnames | Route không attach/match như dự kiến. | Gateway listener hostname, HTTPRoute hostname, route status. |
| TLS Secret chứa private key bị ghi log/chia sẻ | Rò rỉ credential nhạy cảm. | RBAC, audit, không dùng `kubectl get secret -o yaml` trong ticket. |
| Nhiều listener/route chồng lấn hostname | Conflict hoặc chọn route theo quy tắc precedence. | Gateway listener conditions, route matches và controller docs. |

**Không** đưa ví dụ giá trị private key thật vào Git hoặc chat. Khi cần kiểm tra Secret tồn tại, dùng metadata, RBAC và phương thức kiểm thử TLS được phê duyệt; base64 không phải mã hóa bảo mật.

## 8. Multi-tenant: allowedRoutes và ReferenceGrant là hai lớp quyền khác nhau

Một thiết kế hay gặp:

- Nhóm platform sở hữu `Gateway` trong namespace `edge-gateway`.
- Nhóm sản phẩm sở hữu `HTTPRoute` và backend `Service` trong namespace `app-a`.
- Nhiều nhóm có thể dùng cùng một gateway, nhưng **không được tự chiếm hostname hoặc truy cập backend nhạy cảm**.

### 8.1 Cho phép HTTPRoute namespace khác attach Gateway

Gateway ở `edge-gateway` có thể khai báo listener:

```yaml
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      kinds:
        - kind: HTTPRoute
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: shared
```

Sau đó HTTPRoute tại `app-a` tham chiếu:

```yaml
spec:
  parentRefs:
    - name: shared-gateway
      namespace: edge-gateway
      sectionName: http
```

Điều kiện attach: namespace `app-a` có nhãn `gateway-access=shared` và Gateway listener cho phép HTTPRoute; controller phải hỗ trợ/gắn route đúng. **Không** cần ReferenceGrant **chỉ để HTTPRoute attach Gateway** trong trường hợp này.

**Rủi ro:** nếu người dùng tự thay nhãn namespace hay tự tạo Route trên hostname nhạy cảm, họ có thể gây xung đột/chiếm đường traffic. Nhãn namespace cấp quyền attach nên được platform quản trị, kết hợp review hostnames, RBAC/admission và policy của controller. Không chọn `allowedRoutes.namespaces.from: All` một cách mặc định trên gateway chung.

### 8.2 Cho phép HTTPRoute tham chiếu Service backend khác namespace

Giả sử HTTPRoute ở `app-a` muốn dùng backend Service `shared-api` tại `shared-backend`.

Trong **namespace đích `shared-backend`**, chủ sở hữu Service có thể tạo ReferenceGrant minh họa (API version cần xác nhận theo CRD):

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-app-a-httproutes
  namespace: shared-backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: app-a
  to:
    - group: ""
      kind: Service
      name: shared-api
```

HTTPRoute trong `app-a` tham chiếu:

```yaml
rules:
  - backendRefs:
      - name: shared-api
        namespace: shared-backend
        port: 8080
```

**Các điều kiện bắt buộc khác:** Service `shared-api` phải tồn tại, có **port 8080**, backend Ready, Route được phép attach vào Gateway và controller thực thi loại backend ref này. ReferenceGrant không tự tạo Service hay kết nối mạng, cũng không thay Gateway `allowedRoutes`.

**Giới hạn bảo mật:** Grant chỉ nên cho phép đúng loại nguồn/namespace và loại/tên đích cần thiết. Việc một `ReferenceGrant` cho phép tham chiếu tới Service không có nghĩa cấp quyền Kubernetes API `get secrets` hay quyền ứng dụng gọi backend đã được xử lý; RBAC, NetworkPolicy và authentication vẫn cần riêng.

### 8.3 Namespace của TLS certificate Secret

Certificate reference của Gateway tới Secret trong **cùng namespace Gateway** là trường hợp thông dụng, ít bất ngờ. Nếu thiết kế muốn cross-namespace Secret, cần xem API reference policy và **ReferenceGrant từ namespace Secret đích** (khi được hỗ trợ), cùng mô hình quyền của controller; không mặc định Gateway ở `edge-gateway` được đọc mọi Secret trong `app-a`.

## 9. So sánh Ingress với Gateway API để chọn đúng công cụ

| Khía cạnh | Ingress | Gateway API |
|---|---|---|
| API resource | `networking.k8s.io/v1, kind: Ingress` có sẵn theo Kubernetes version. | CRD thuộc `gateway.networking.k8s.io` phải được cài. |
| Thành phần thực thi | Ingress controller. | Gateway controller và dataplane tương ứng. |
| Mô hình tách vai trò | `IngressClass` + Ingress; thường nhiều hành vi qua annotation/controller-specific config. | `GatewayClass` (class), `Gateway` (listener/infra), `HTTPRoute` (routing), `ReferenceGrant` (ủy quyền tham chiếu). |
| Routing HTTP | Host/path phổ biến, TLS theo controller. | Khai báo listener/parentRefs/host/path/filter có mô hình tách biệt rõ hơn. |
| Giao thức/route nâng cao | Chủ yếu HTTP/HTTPS theo API tích hợp; mở rộng qua controller. | Nhiều Route kinds theo CRD/phiên bản/controller, không phải luôn có sẵn. |
| Phạm vi hỗ trợ | Controller Ingress nào cũng khác ở annotations/features. | Cần đọc **Gateway API conformance**, core/extended feature và controller docs. |
| Multi-tenancy | Có thể làm qua namespace/RBAC và quy ước của controller. | `allowedRoutes` và `ReferenceGrant` làm rõ một phần quyền liên kết. |
| Đường triển khai | Không cần cài Ingress CRD, **vẫn cần Ingress controller**. | **Cần cả CRD lẫn Gateway controller** (và dataplane hạ tầng). |

Không phải cluster nào dùng Ingress cũng cần di chuyển sang Gateway API ngay. Khi thay controller/Ingress bằng Gateway API, phải lập kế hoạch chuyển host/path/TLS, chính sách auth, rewrites, rate limits và annotations cũ; không chuyển thẳng YAML rồi giả định tính năng tương đương.

## 10. Chẩn đoán trạng thái theo CRD → controller → dataplane → backend

### 10.1 Condition nào cần đọc?

Gateway API dùng **status conditions** để controller diễn đạt quá trình đối soát. Một condition thường có:

- `type`: loại điều kiện (ví dụ `Accepted`, `Programmed`, `ResolvedRefs`).
- `status`: `True/False/Unknown`.
- `reason`: mã lý do theo API/controller.
- `message`: diễn giải ngắn để debug.
- `observedGeneration`: thế hệ spec mà condition phản ánh.
- `lastTransitionTime`: thời điểm trạng thái thay đổi.

Không suy luận rằng condition chưa xuất hiện = `True`. Nếu generation của object mới hơn observedGeneration trong status, controller có thể **chưa xử lý thay đổi mới**.

| Đối tượng | Condition/trường nên đọc | Lỗi gợi ý |
|---|---|---|
| `GatewayClass` | `status.conditions[type=Accepted]` | Không controller nào chấp nhận class, controllerName không khớp hoặc class parameters bị từ chối. |
| `Gateway` | `Accepted`, `Programmed`, `status.addresses` | Class/listener hợp lệ nhưng LB/proxy chưa lập trình hay chưa có địa chỉ. |
| `Gateway.status.listeners[]` | `Accepted`, `ResolvedRefs`, `Programmed`, `Conflicted` và `attachedRoutes` khi có | Listener lỗi TLS ref, port/hostname conflict hoặc không route nào attach. |
| `HTTPRoute.status.parents[]` | `parentRef`, `controllerName`, `Accepted`, `ResolvedRefs` | Parent/listener không cho phép, host không giao, backendRef sai hoặc chưa được cấp quyền cross-ns. |
| `Service/EndpointSlice` | Selector, Service port, endpoint Ready | Không có Pod backend hoặc target port sai. |
| `Pod` | `Ready`, events, app logs | Image/probe/listener/resources ứng dụng lỗi. |

Tùy controller/version, tập conditions có thể khác và có thời gian trễ. Dùng **cả reason/message và controller documentation**, không chỉ một cột tóm tắt của `kubectl get`.

### 10.2 Bảng lỗi điển hình

| Triệu chứng | Tầng nên kiểm tra đầu tiên | Hành động phù hợp |
|---|---|---|
| `no matches for kind "Gateway"` | CRD/API version. | Kiểm tra `api-resources`/CRD, hỏi platform về cài đặt tương thích; không tự chọn API version tùy tiện. |
| `HTTPRoute` được tạo, không có status parent | Controller chưa reconcile, class không đúng, route chưa được watch hoặc RBAC. | GatewayClass/controller logs theo quyền, parentRef, generation. |
| GatewayClass `Accepted=False/Unknown` | `spec.controllerName` hoặc controller chưa phù hợp. | Chọn class thực đã được platform cung cấp. |
| Gateway `Accepted=True` nhưng `Programmed=False` | LB/proxy/listener/hạ tầng chưa được cấu hình. | Gateway conditions, provider quotas, networking, controller logs/events. |
| Gateway có địa chỉ nhưng client timeout | DNS, firewall/LB, route tới listener, TLS hoặc dataplane. | Test IP/port/Host đúng từ mạng client được phép. |
| HTTPRoute `Accepted=False` | Gateway/listener không match, `allowedRoutes` từ chối, host/kind không hợp lệ. | ParentRefs, sectionName, hostname intersection, listener policy. |
| HTTPRoute `ResolvedRefs=False` | Backend Service/port không tồn tại hoặc ReferenceGrant thiếu. | So backendRefs với Service port, namespace và grants ở namespace đích. |
| HTTP 404 từ Gateway | Không có route host/path match hoặc app tự trả 404. | Host header, listener hostname, route rules, response headers/logs. |
| HTTP 503 từ Gateway | Backend không Ready, không có endpoint, targetPort sai hoặc lỗi proxy. | Service selector, EndpointSlice, app listener, route status. |
| Secret TLS không tồn tại | `certificateRefs` không resolve. | Gateway listener status, Secret metadata trong đúng namespace. |
| Chứng chỉ sai hostname/hết hạn | TLS verification thất bại. | SNI, SAN, hạn chứng chỉ, chain, cert manager theo quyền. |
| Route cross-namespace không attach | `allowedRoutes.namespaces` không cho phép. | Gateway listener policy, namespace labels, route parentRefs. |
| Route tới Service khác namespace bị từ chối | ReferenceGrant thiếu/sai namespace/type. | Grant trong namespace của Service, from/to group-kind-name đúng. |
| Gateway có CRD nhưng không có controller | Object không có reconciliation/dataplane. | Class Accepted/Programmed, controller implementation thực. |
| `kubectl port-forward svc/web` được nhưng Gateway lỗi | Port-forward bỏ qua Gateway proxy/route. | Test trực tiếp Gateway hostname/address và conditions. |
| Service web Ready nhưng Gateway 404 | HTTP host/path/listener/route vấn đề. | HTTPRoute accepted, host header, Gateway listener. |
| Route đã Programmed theo controller nhưng traffic vẫn lỗi | Status không chứng minh đường mạng bên ngoài hoặc app response. | DNS/firewall/LB, HTTP test và end-to-end monitoring. |
| Trùng hostname giữa nhiều Route | Conflict/precedence và quyền chủ sở hữu hostname. | Route match/attached status, controller docs, tenancy policy. |

### 10.3 Runbook quan sát an toàn

```bash
kubectl config current-context
kubectl api-resources --api-group=gateway.networking.k8s.io

kubectl get gatewayclass -o yaml
kubectl get gateway demo-gateway -n gateway-lab -o yaml
kubectl get httproute web-route -n gateway-lab -o yaml

kubectl get svc web -n gateway-lab -o yaml
kubectl get endpointslices -n gateway-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get pods -n gateway-lab -l app=gateway-demo-web -o wide
kubectl get events -n gateway-lab --sort-by=.metadata.creationTimestamp
```

**Không cần truy cập payload bí mật** để kiểm tra Gateway HTTP lab. Với HTTPS, tránh dùng `kubectl get secret -o yaml` rồi chia sẻ output; metadata và phép kiểm tra chứng chỉ an toàn đủ cho nhiều bước debug.

Nhiều Gateway controller cung cấp Prometheus metrics, access log hoặc admin endpoint. Tên lệnh và định dạng **không thống nhất**; chỉ theo dõi controller mà cluster thực sự cài. Không ép một debug tool của Envoy dùng cho mọi implementation.

### 10.4 Quy trình phân loại lỗi tám bước

1. **Cluster đúng chưa?** Current context, namespace, manifest/source GitOps có đúng không?
2. **API có CRD/version không?** GatewayClass/Gateway/HTTPRoute kinds có được phục vụ?
3. **Controller nào chịu trách nhiệm?** GatewayClass `controllerName` và `Accepted`?
4. **Gateway được lập trình chưa?** Listener, addresses, `Programmed`, TLS refs và controller events?
5. **Route có attach không?** `parentRefs`/`sectionName`, `allowedRoutes`, hostname giao nhau và `Accepted`?
6. **Refs đã resolve chưa?** Backend Service name/port, ReferenceGrant, `ResolvedRefs`?
7. **Backend và network khỏe không?** Service/EndpointSlice Ready, Pod listener, CNI/NetworkPolicy, LB/firewall?
8. **Client gửi request đúng không?** DNS, IP, Host header/SNI, protocol/port, path, HTTP status và application log?

Không khắc phục lỗi “CRD chưa có” bằng restart Nginx, cũng không khắc phục “HTTPRoute thiếu ReferenceGrant” bằng mở toàn bộ NetworkPolicy. Phân biệt đúng lớp giảm rủi ro cho workload khác.

## 11. Vận hành production: quyền, vòng đời và nâng cấp

### 11.1 Phân quyền nhiều tầng

Một mô hình thường gặp:

- **Platform team:** cài Gateway API CRD/controller, quản lý GatewayClass và những Gateway hạ tầng chia sẻ.
- **Gateway owner:** quản lý listener, domain, TLS certificateRefs, namespace nào được phép attach.
- **Application owner:** tạo HTTPRoute trỏ tới Service của họ, sửa path/match/filters trong quyền được duyệt.
- **Backend owner:** dùng ReferenceGrant để cho phép tham chiếu Service/Secret từ namespace khác khi có lý do chính đáng.
- **Security/SRE:** quản lý RBAC, namespace labels, certificate, metrics, audit, quota, exposure và rollback.

Một người có quyền tạo HTTPRoute trong namespace của họ **không nên mặc nhiên** được chọn mọi hostname trên một Gateway public. `allowedRoutes`, namespace policy, hostname ownership, admission và review phải phối hợp. Tương tự, quyền sửa Service/Pod có thể khiến traffic ứng dụng đổi dù Gateway/Route không thay.

### 11.2 CRD và controller phải được nâng cấp theo cặp

Trước khi nâng Gateway API version hoặc đổi implementation:

1. **Kiểm kê:** GatewayClass, Gateway, HTTPRoute, ReferenceGrant, các Route kinds khác và các tính năng extended/controller-specific đang dùng.
2. **Đối chiếu ma trận tương thích:** Gateway API release, CRD versions served/storage, Kubernetes version, Gateway controller và dataplane.
3. **Đọc migration notes:** field thay đổi, deprecated API version, conformance profile và default behavior.
4. **Thử trên staging:** đảm bảo mọi conditions, listener, TLS, cross-ns attachment và backend routing vẫn hoạt động.
5. **Quản lý thứ tự nâng cấp:** theo tài liệu controller cụ thể, tránh cài CRD mới vào cluster mà controller cũ không đọc được.
6. **Có rollback:** Helm/GitOps manifest, controller/chart, CRD conversion/storage plan, cert và route ownership.
7. **Quan sát:** tỷ lệ 4xx/5xx, TLS failures, route Programmed/Accepted, LB target health và DNS.
8. **Không xóa CRD để “làm sạch”**: xóa CRD có thể làm mất **toàn bộ custom resources** thuộc kind đó trên cluster, ảnh hưởng nhiều nhóm.

**Quan trọng:** xóa controller không đồng nghĩa chỉ tắt một Deployment; Gateway dataplane/LB có thể bị thay đổi hoặc trở nên unmanaged theo cách cài đặt. Ngược lại, cài lại controller không phải bảo đảm tự khôi phục ngay địa chỉ/route cũ nếu resources hoặc secrets đã bị xóa.

### 11.3 Conformance và khả năng hỗ trợ controller

Gateway API định nghĩa những capability **Core**, **Extended** hoặc tùy implementation theo phiên bản đặc tả. Một controller có thể đạt conformance cho một nhóm tính năng nhưng không phải mọi kind/feature.

Ví dụ cần xác nhận riêng: HTTP header modification, redirect, URL rewrite, request mirroring, backend TLS policy, weighted routing, GRPCRoute, TCPRoute, TLSRoute và extension filters. Không áp manifest có filter chỉ vì `Gateway API CRD` chấp nhận. Route có thể bị condition `Accepted=False` hoặc `ResolvedRefs=False` nếu không được hỗ trợ.

Đối với ứng dụng cần chức năng L7 nâng cao (JWT auth, WAF, rate limiting, canary header matching, observability), phải đọc controller docs/policy CRDs cụ thể. Gateway API không tự bảo đảm mọi giải pháp L7 có cùng API hoặc hành vi.

### 11.4 TLS, DNS và exposure là ba bài toán riêng

- **Gateway HTTPS listener:** khai báo nơi terminate TLS và certificateRefs.
- **Certificate provisioning:** cert-manager/cấp nội bộ/cloud process; phải có quyền, renewal, secret và giám sát expiry.
- **External DNS:** DNS record cần trỏ tới Gateway address/hostname đúng; Gateway API không tự đăng ký DNS trừ khi có automation tích hợp.
- **Network access:** firewall, LoadBalancer type (public/private), VPN và security group phải cho phép nguồn phù hợp.
- **Backend auth:** chỉ mở gateway không tự bảo đảm service phía sau được bảo vệ khỏi truy cập không mong muốn.

Không tắt TLS verification ở client để che lỗi hostname/certificate; xác nhận SAN/SNI/chain và cách phát hành chứng chỉ đúng.

## 12. Bài tập tình huống

### Tình huống A — Cluster chấp nhận Ingress nhưng không hiểu Gateway

Một nhóm có Ingress hoạt động nhưng `kubectl apply -f gateway-demo.yaml` báo `no matches for kind Gateway`.

**Câu hỏi:** Vì sao Ingress controller đang chạy không giải quyết lỗi này? Đội nào cần xử lý?

**Gợi ý:** Ingress resource tích hợp và Ingress controller không tự cài Gateway API CRDs hoặc triển khai Gateway controller. Kiểm tra API group/CRD, đề nghị platform cung cấp bộ CRD và controller tương thích.

### Tình huống B — Gateway object có nhưng không có address

GatewayClass được tạo với một `controllerName` do nhóm tự nghĩ, API nhận YAML, nhưng Gateway không có status `Programmed`.

**Câu hỏi:** Đã bảo đảm điều kiện tiên quyết nào và còn thiếu gì?

**Gợi ý:** API/CRD đã nhận object, nhưng chưa có controller chấp nhận class và cấu hình dataplane. Chọn GatewayClass chính thức được platform quản lý thay vì tự tạo class giả.

### Tình huống C — Route có parentRef nhưng không attach

Gateway `shared-gateway` ở namespace `edge-gateway`, HTTPRoute ở `app-a`. Gateway listener dùng `allowedRoutes.namespaces.from: Same`.

**Câu hỏi:** Vì sao Route có thể `Accepted=False` và cần sửa ở đâu?

**Gợi ý:** Listener chỉ nhận Route cùng namespace Gateway. Gateway owner phải cho namespace `app-a` attach có kiểm soát, ví dụ Selector được platform quản lý. Không dùng ReferenceGrant để thay listener allowedRoutes.

### Tình huống D — Route attach nhưng backend Ref không hợp lệ

HTTPRoute ở `app-a` backendRef tới Service `shared-api` trong `shared-backend`, nhưng `ResolvedRefs=False` dù Service tồn tại và đúng port.

**Câu hỏi:** Cần tài nguyên nào, tạo ở đâu và ai nên sở hữu?

**Gợi ý:** ReferenceGrant trong **namespace shared-backend** cho phép HTTPRoute từ `app-a` tham chiếu Service `shared-api`, do owner backend cấp theo nhu cầu.

### Tình huống E — HTTP 404 dù Gateway có địa chỉ

Client gọi thẳng `http://<gateway-ip>/`; listener và HTTPRoute yêu cầu hostname `demo.gateway.example.test`.

**Câu hỏi:** Có phải Gateway không hoạt động?

**Gợi ý:** Request có thể thiếu Host header đúng nên không match. Thử với `curl --resolve` hoặc Host header theo đường mạng lab, đọc HTTPRoute.status và response log trước khi sửa Gateway.

### Tình huống F — HTTPRoute port 80 nhưng Service chỉ có 8080

Một người nhập `backendRefs.port: 80` vì Nginx container nghe 80, trong khi Service khai báo `port: 8080, targetPort: http`.

**Câu hỏi:** Sai ở đâu?

**Gợi ý:** HTTPRoute backendRefs dùng **Service port**, không dùng containerPort. Cần 8080; Service tự map tới Pod TCP/80.

### Tình huống G — HTTPS listener chưa có chứng chỉ

Gateway `https:443` đã khai báo `certificateRefs.name: gateway-lab-tls` nhưng Secret chưa tồn tại.

**Câu hỏi:** Controller có tự xin certificate không? Cần quan sát gì?

**Gợi ý:** Không tự xin theo đặc tả. Kiểm tra Secret lifecycle, TLS configuration, Gateway listener `ResolvedRefs/Programmed` và công cụ phát hành chứng chỉ được tổ chức quản lý.

### Tình huống H — Gateway controller được nâng cấp, route cũ trả 503

Sau upgrade controller, CRD vẫn có, GatewayClass Accepted, Gateway Programmed nhưng client nhận 503.

**Câu hỏi:** Những tín hiệu nào cho thấy vấn đề ở backend hoặc tính năng controller?

**Gợi ý:** HTTPRoute parent conditions/ResolvedRefs, Service/EndpointSlice Ready, controller logs, route filters compatibility, backend port và request trace. Không suy rằng `Programmed=True` bảo đảm mọi response HTTP.

### Tình huống I — Nhiều nhóm cùng dùng Gateway

Một nhóm muốn mọi namespace có thể attach bất kỳ HTTPRoute vào Gateway public và tự chọn hostname.

**Câu hỏi:** Rủi ro gì và policy nào cần xây dựng?

**Gợi ý:** Hostname/route hijack, quyền truy cập backend và xung đột với hệ thống khác. Hạn chế namespace qua allowedRoutes, quản trị namespace labels, phân quyền Route và review quyền sở hữu domain.

## 13. Câu hỏi tự kiểm tra

1. Vì sao `Gateway` không phải object được Kubernetes core API mặc nhiên hiểu?
2. `Ingress` và Gateway API khác nhau ở yêu cầu CRD thế nào?
3. CRD, controller và dataplane giải quyết ba chức năng nào khác nhau?
4. Việc `kubectl apply` HTTPRoute thành công có bảo đảm request HTTP chạy chưa? Vì sao?
5. `GatewayClass.spec.controllerName` có vai trò gì?
6. Tại sao không tạo GatewayClass với controllerName tự đặt khi không có implementation?
7. `GatewayClass` là cluster-scoped hay namespaced?
8. `Gateway`, `HTTPRoute` và `ReferenceGrant` có phạm vi gì?
9. Vì sao `Gateway.status.addresses` có thể trống dù Gateway object đã tồn tại?
10. `Gateway.spec.listeners[].name` liên hệ với `HTTPRoute.parentRefs[].sectionName` ra sao?
11. `HTTPRoute.backendRefs.port` trỏ Service port hay containerPort?
12. Gateway listener hostname và HTTPRoute hostnames cần có quan hệ gì để route nhận request?
13. Khi Route attach Gateway khác namespace, quyền attach được kiểm soát ở đâu?
14. Khi Route backendRef Service khác namespace, ReferenceGrant phải đặt trong namespace nào?
15. `ReferenceGrant` có tự cho phép mọi Route attach Gateway không?
16. `Accepted=True` khác `Programmed=True` ở điểm nào?
17. Conditions `ResolvedRefs=False` gợi ý điều gì?
18. `observedGeneration` trong condition có ý nghĩa gì khi debug?
19. Gateway API có tự cấp certificate TLS hoặc đăng ký DNS public không?
20. Vì sao sử dụng IP Gateway mà không gửi Host đúng có thể ra 404?
21. Vì sao `kubectl port-forward svc/web` được vẫn không chứng minh Gateway route hoạt động?
22. Khi nào `Gateway API Standard CRD` chưa đủ cho nhu cầu GRPCRoute/TCPRoute/filter?
23. Tại sao cần ma trận tương thích của Gateway controller khi nâng cấp CRD?
24. Xóa CRD Gateway API có rủi ro gì đối với toàn cluster?
25. Trước khi dùng một GatewayClass trên lab, cần kiểm tra vấn đề exposure/chi phí/bảo mật nào?

**Gợi ý đáp án:** (1) Là custom resource từ CRD. (2) Ingress có API tích hợp, Gateway API CRD phải cài. (3) API schema/lưu object; controller đối soát; dataplane xử lý traffic. (4) Không; cần controller, programmed gateway, route/backend và network. (5) Chọn implementation/controller chịu trách nhiệm class. (6) Không có ai reconcile. (7) Cluster-scoped. (8) Namespaced. (9) Chưa provision LB/address hoặc implementation đặc thù. (10) Chọn đúng listener. (11) Service port. (12) Có giao nhau và đúng Host. (13) Gateway `allowedRoutes`. (14) Namespace Service đích. (15) Không. (16) Chấp nhận spec vs đã cấu hình dataplane. (17) Backend/certificate/ref không tồn tại, sai port hoặc thiếu grant. (18) Controller đã quan sát spec thế hệ nào. (19) Không theo mặc định. (20) Route/listener hostname không match. (21) Bỏ qua Gateway proxy. (22) Hỗ trợ CRD/channel/controller-specific khác nhau. (23) Tránh mất feature hoặc invalid config. (24) Mất custom resources tương ứng. (25) Class được phép, LB public/private, quota, identity, firewall, policy và controller ownership.

## Tài liệu tham khảo

- [Kubernetes: Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/) — bối cảnh Gateway API và vai trò controller.
- [Gateway API: Overview](https://gateway-api.sigs.k8s.io/) — tài liệu chính thức, API, guides và release.
- [Gateway API: API Overview](https://gateway-api.sigs.k8s.io/concepts/api-overview/) — GatewayClass, Gateway, Route và ReferenceGrant.
- [Gateway API: Getting Started](https://gateway-api.sigs.k8s.io/guides/) — hướng dẫn triển khai và tùy chọn controller.
- [Gateway API: Specification](https://gateway-api.sigs.k8s.io/reference/spec/) — schema và conditions theo phiên bản.
- [Gateway API: Conformance](https://gateway-api.sigs.k8s.io/concepts/conformance/) — profile/capability core, extended và mức hỗ trợ thực tế.
- [Kubernetes: Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — Ingress resource và yêu cầu ingress controller.
- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service backend, port và load balancing.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — tập backend và điều kiện sẵn sàng.
- [Kubernetes: Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — cơ chế API extension, CRD và vòng đời custom resources.

## Kết luận

**Gateway API là một mô hình API khai báo, không phải một proxy có sẵn trong Kubernetes.** Để routing hoạt động, cluster phải **cài đúng CRD/version**, có **Gateway controller chấp nhận GatewayClass**, và controller phải **lập trình dataplane** cho Gateway/listener/HTTPRoute. Sau đó đường dữ liệu còn phụ thuộc **Gateway address, DNS, LB/firewall, TLS, Service, EndpointSlice, readiness và ứng dụng**. Với nhiều namespace, `allowedRoutes` quyết định Route nào được attach Gateway, còn `ReferenceGrant` quyết định những tham chiếu cross-namespace phù hợp tới tài nguyên đích. Khi vận hành, hãy kiểm tra **CRD → GatewayClass controllerName/Accepted → Gateway listener/Programmed → HTTPRoute parent/ResolvedRefs → Service/Pod Ready → request thực**, thay vì coi kết quả `kubectl apply` là bằng chứng đã xuất bản dịch vụ.
