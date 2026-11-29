# Liên kết route, listener, backend và quyền tham chiếu giữa namespace

Trong một cluster Kubernetes phục vụ nhiều nhóm sản phẩm, đội hạ tầng thường sở hữu địa chỉ IP public, load balancer, chứng chỉ TLS và chính sách truy cập ở rìa cluster. Các nhóm ứng dụng lại sở hữu Deployment, Service và đường dẫn HTTP của sản phẩm mình. Nếu mọi nhóm đều sửa một Ingress hay Gateway dùng chung, việc đổi một hostname có thể vô tình chiếm traffic của nhóm khác. Nếu mọi nhóm được tự tham chiếu Service hoặc Secret ở mọi namespace, ranh giới phân quyền hầu như mất ý nghĩa.

**Gateway API** giải quyết bài toán bằng cách tách các vai trò: **GatewayClass** chọn implementation, **Gateway** mô tả entry point và **listener**, **HTTPRoute** mô tả quy tắc khớp request và các **backendRef**, trong khi những quyền liên kết **xuyên namespace** phải được cho phép có chủ đích. Điểm dễ sai nhất là nhầm hai cơ chế:

- **`Gateway.spec.listeners[].allowedRoutes`:** Gateway/listener cho phép **Route ở namespace nào được gắn vào listener**.
- **`ReferenceGrant`:** namespace **đích** cho phép một resource ở namespace khác **tham chiếu đến resource thuộc namespace đích** (ví dụ HTTPRoute tham chiếu Service backend hoặc Gateway tham chiếu Secret TLS).

Cho phép Route gắn vào Gateway **không tự cho phép** Route tham chiếu Service ở namespace thứ ba. Ngược lại, có ReferenceGrant cho Service **không làm** HTTPRoute được gắn vào mọi listener.

Bài học thuộc chương **Ingress và Gateway**, trong module Kubernetes về điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Nội dung hướng tới triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn**, với phân quyền rõ giữa nền tảng và ứng dụng.

**Mục tiêu học tập:**

- Phân biệt GatewayClass, Gateway, listener, HTTPRoute, parentRefs, rules, backendRefs và ReferenceGrant.
- Vẽ được luồng **client → listener → HTTPRoute match/filter → Service backend → EndpointSlice → Pod**.
- Dự đoán khi nào một HTTPRoute được attachment vào Gateway, kể cả Gateway và Route ở **hai namespace khác nhau**.
- Cấu hình `allowedRoutes.namespaces.from: Same/All/Selector`, `allowedRoutes.kinds`, `parentRefs.namespace` và `sectionName`.
- Nắm `HTTPRoute.hostnames`, listener hostname, path/method/header matches, backend port và route status.
- Cấp quyền backend cross-namespace bằng `ReferenceGrant` tại đúng namespace; hiểu giới hạn, ownership và nguy cơ cấp quá rộng.
- Phân biệt cross-namespace HTTPRoute→Gateway, HTTPRoute→Service và Gateway→TLS Secret.
- Thực hành trên ba namespace độc lập, xác minh attachment được cho phép, tham chiếu backend bị từ chối rồi được cấp quyền, và route ở namespace không được phép.
- Chẩn đoán `Accepted=False`, `ResolvedRefs=False`, `Programmed=False`, `NoMatchingListenerHostname`, `RefNotPermitted` và lỗi 404/500/503 tùy implementation.

> **Điều kiện tiền đề:** Gateway API **không tự có dataplane chỉ vì YAML hợp lệ**. Cluster phải cài Gateway API CRDs tương ứng và một Gateway controller hỗ trợ GatewayClass/Route kinds/filters bạn sử dụng. API resource tồn tại nhưng không có controller vận hành thì không có listener hoặc data plane thực để nhận traffic.

## 1. Mô hình tài nguyên: từ GatewayClass đến Pod backend

~~~mermaid
flowchart TD
    GC["GatewayClass: chọn controller implementation"] --> GW["Gateway: edge entry point"]
    GW --> L["Listener: HTTP :8080, hostname, allowedRoutes"]
    L --> HR["HTTPRoute: parentRefs, host/path matches, filters"]
    HR --> BR["backendRefs: Service + Service port"]
    BR --> SVC["Service backend"]
    SVC --> EPS["EndpointSlice: Ready Pod IP + targetPort"]
    EPS --> P1["Pod A"]
    EPS --> P2["Pod B"]
    AR["allowedRoutes trên listener"] -.->|"Cho phép/không cho Route attachment"| HR
    GR["ReferenceGrant ở namespace backend"] -.->|"Cho phép cross-namespace backendRef"| BR
~~~

| Tài nguyên | Chủ sở hữu thường gặp | Chức năng | Namespace? |
| --- | --- | --- | --- |
| **GatewayClass** | Platform/cluster admin | Gắn với controller cụ thể qua `spec.controllerName` | Cluster-scoped |
| **Gateway** | Platform/network team | Yêu cầu hạ tầng listener, địa chỉ, TLS, chính sách route attachment | Namespaced |
| **Listener** | Nằm trong `Gateway.spec.listeners[]` | Port, protocol, hostname, TLS, phạm vi Route được nhận | Không phải object riêng |
| **HTTPRoute** | Application team | Host/path/header/method matches, filters, backendRefs | Namespaced |
| **Service** | Application/data team | Cổng logic và backend selection đến Pods | Namespaced |
| **EndpointSlice** | Controller hoặc hệ thống endpoint quản lý | Địa chỉ/port và readiness của endpoint | Namespaced |
| **ReferenceGrant** | Chủ namespace **đích** | Cho phép cross-namespace object reference theo nhóm kind/namespace/tên | Namespaced |

### 1.1. GatewayClass không phải Gateway

`GatewayClass.spec.controllerName` xác định implementation chịu trách nhiệm cho Gateways thuộc class đó. Ví dụ một class có thể được quản lý bởi cloud load balancer controller, Envoy-based Gateway, Istio Gateway controller hay implementation khác. Giá trị controllerName phụ thuộc **sản phẩm đã cài**; không tự bịa một controllerName rồi mong cluster triển khai.

`Gateway` yêu cầu ít nhất một listener. Controller tạo hoặc cấu hình dataplane thực, tùy `GatewayClass`, namespace policies, network address và nguồn lực hạ tầng. `Gateway.status.addresses` có thể rỗng khi chưa provision xong, có địa chỉ private, external IP hoặc hostname theo loại triển khai.

### 1.2. HTTPRoute là cách mô tả mong muốn ứng dụng

HTTPRoute thường chứa:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
spec:
  parentRefs:
    - name: edge
      namespace: infrastructure
      sectionName: web-http
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
~~~

Đây là ví dụ cấu trúc, chưa phải lab có thể apply nguyên vẹn vì thiếu Gateway/Service và namespaces thực tế. Ý nghĩa:

- `parentRefs` yêu cầu route gắn vào Gateway `infrastructure/edge`, listener tên `web-http`.
- `hostnames` ràng buộc HTTP Host/authority để route có thể khớp listener.
- `rules.matches.path` khớp đường dẫn phù hợp.
- `backendRefs.name: web` **không có namespace**, nên mặc định tham chiếu Service `web` **cùng namespace với HTTPRoute**.
- `backendRefs.port: 8080` là **Service.spec.ports[].port**, không phải Pod `containerPort` hoặc `Service.targetPort`.

### 1.3. ReferenceGrant không truyền packet

ReferenceGrant là **authorization object cho cross-namespace reference** tại tầng Gateway API. Nó không proxy traffic, không mở network/firewall, không cấp RBAC `get secret`, không làm Pod Ready và không sửa Service selector. Data plane vẫn cần Service/EndpointSlice/CNI/DNS, network policies và ứng dụng hoạt động.

## 2. Luồng xử lý request và hai ranh giới quyền

Hình dung ba namespace:

~~~text
Namespace gw-edge-lab        (platform)
  Gateway edge
    Listener http-app :8080, hostname *.example.test
    allowedRoutes: namespace có label gateway-access=approved
         |
         | (1) Route ATTACHMENT được phép bởi listener
         v
Namespace gw-app-lab         (application)
  HTTPRoute web-route
    parentRef gw-edge-lab/edge sectionName=http-app
    host web.example.test / path /
    backendRef Service web:8080 (cùng namespace)
         |
         v
  Service web:8080 -> PodIP:80

Namespace gw-data-lab        (service owner)
  Service data-svc:8080
  ReferenceGrant:
    từ HTTPRoute ở gw-app-lab
    tới đúng Service data-svc ở gw-data-lab
         ^
         | (2) Backend REFERENCE được phép bởi namespace đích
         |
  HTTPRoute data-route ở gw-app-lab
    backendRef gw-data-lab/data-svc:8080
~~~

Hai ranh giới độc lập:

**Ranh giới 1 — Route được “gắn” Gateway nào?**  
Gateway/listener sở hữu cấu hình `allowedRoutes`. Nếu app namespace không được listener chấp nhận, HTTPRoute không được sử dụng cho listener đó dù parentRef đúng tên và Route nằm trong API.

**Ranh giới 2 — Route được dẫn traffic tới backend namespace khác không?**  
Chủ namespace backend phải tạo `ReferenceGrant` cho reference từ đúng kind/namespace nguồn. Nếu không có grant, controller phải xem tham chiếu cross-namespace đó là không hợp lệ theo Gateway API, dù Service backend tồn tại và Pod Ready.

Trước khi nói route hoạt động, phải xác nhận cả **permission**, **hostname/match**, **backend resolution**, **dataplane programmed** và **network reachability**.

## 3. Gateway listener: port, protocol, hostname và allowedRoutes

Một Gateway có thể khai báo nhiều listeners, mỗi listener có tên riêng và các ràng buộc.

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: gw-edge-lab
spec:
  gatewayClassName: REPLACE_WITH_INSTALLED_GATEWAYCLASS
  listeners:
    - name: http-app
      protocol: HTTP
      port: 8080
      hostname: "*.example.test"
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Selector
          selector:
            matchLabels:
              gateway-access: approved
~~~

**Chú ý:** `REPLACE_WITH_INSTALLED_GATEWAYCLASS` là placeholder bắt buộc thay bằng tên GatewayClass **đang được controller hỗ trợ**; không apply nguyên văn lên cluster chưa kiểm tra. Listener port 8080 được chọn để lab dễ phân biệt với backend port; implementation có thể cần Service/LB riêng hoặc có giới hạn port của riêng nó.

### 3.1. Listener name và `sectionName`

`listeners[].name: http-app` dùng làm điểm đích của `HTTPRoute.spec.parentRefs[].sectionName`. Khi parentRef ghi `sectionName: http-app`, Route chỉ yêu cầu gắn vào listener có tên đó, thay vì vô tình gắn mọi listeners tương thích của Gateway.

Nếu Gateway có listeners `web-http`, `web-https` và `internal-only`, một Route không hạn chế `sectionName` có thể được xét với nhiều listeners tùy protocol, hostname và allowedRoutes. **Quy tắc ownership tốt:** app Route nên ghi `sectionName` khi platform phân chia listeners theo môi trường/team/policy.

ParentRef có thể hỗ trợ chỉ định `port` theo API; trong bài này dùng `sectionName` vì dễ chỉ rõ listener ổn định. Nếu đổi tên listener trong Gateway mà không đổi các Routes liên quan, attachment có thể bị mất.

### 3.2. `hostname` của listener khác `hostnames` của HTTPRoute

Listener:

~~~yaml
hostname: "*.example.test"
~~~

HTTPRoute:

~~~yaml
hostnames:
  - web.example.test
~~~

Hai phía phải có giao **hostname hợp lệ**. Route khớp `web.example.test` có thể đi với listener `*.example.test`; Route `web.other.test` không khớp listener đó dù namespace được cho phép. Wildcard và hostname matching có semantics cụ thể theo Gateway API, không nên giả định `*.example.test` cũng match apex `example.test` hoặc nhiều tầng subdomain ngoài quy tắc chuẩn.

Nếu Route không khai báo `hostnames`, nó có thể khớp theo phạm vi hostname listener. Điều này **không** cho phép nó vượt qua listener hostname hoặc chính sách ownership của Gateway.

### 3.3. Listener HTTP vs HTTPS vs TLS passthrough

| Listener | Đặc điểm | Route phù hợp thường gặp |
| --- | --- | --- |
| `protocol: HTTP` | HTTP cleartext; match Host/path/method/header ở L7 | HTTPRoute |
| `protocol: HTTPS`, TLS terminate | Gateway kết thúc TLS, đọc HTTP và chọn route; cần chứng chỉ đúng hostname | HTTPRoute qua HTTPS listener |
| `protocol: TLS`, passthrough | Gateway xử lý TLS theo SNI/connection nhưng không giải mã HTTP payload | TLSRoute nếu implementation hỗ trợ |
| `protocol: TCP` hoặc `UDP` | L4 routing, không match HTTP path | TCPRoute/UDPRoute theo hỗ trợ |

Không dùng HTTPRoute path rules để tuyên bố kiểm soát HTTP bên trong **TLS passthrough**. Khi gateway không giải mã HTTPS, nó không thể đọc URL path/headers để xử lý như một HTTP reverse proxy.

### 3.4. `allowedRoutes.kinds` giới hạn Route kind

Listener có thể giới hạn các kinds được phép:

~~~yaml
allowedRoutes:
  kinds:
    - kind: HTTPRoute
~~~

Không có nghĩa mọi implementation hỗ trợ mọi kind. Controller cần hỗ trợ kind phù hợp với protocol/listener. `Gateway.status.listeners[].supportedKinds` và route conditions giúp xác nhận khả năng thực tế.

## 4. allowedRoutes: Same, All, Selector và chủ thể cấp quyền

Trường quan trọng cho multi-tenancy:

~~~yaml
listeners:
  - name: http-app
    protocol: HTTP
    port: 8080
    allowedRoutes:
      namespaces:
        from: Same
~~~

| `allowedRoutes.namespaces.from` | Route được gắn từ đâu? | Tình huống | Nguy cơ |
| --- | --- | --- | --- |
| **Same** | Chỉ Route cùng namespace với Gateway | Gateway riêng từng ứng dụng | Không thích hợp nếu Gateway tập trung và Route thuộc namespace khác |
| **All** | Route từ mọi namespace nếu các điều kiện khác thỏa | Cluster nhỏ/được quản trị tập trung | Mở rộng khả năng claim hostname/path, dễ phát sinh xung đột |
| **Selector** | Route từ namespace có nhãn match selector | Platform cung cấp shared Gateway cho namespaces đã duyệt | Cần bảo vệ ai được gắn/sửa namespace labels |

Nếu không khai báo chính sách namespaces, mặc định thông thường cho Gateway listener là **Same** theo Gateway API. Vì vậy HTTPRoute ở namespace ứng dụng trỏ tới Gateway namespace hạ tầng **không tự được chấp nhận**, ngay cả khi tên Gateway/parentRef chính xác.

### 4.1. Selector dùng label của **Namespace**, không phải label của Route

Ví dụ:

~~~yaml
allowedRoutes:
  namespaces:
    from: Selector
    selector:
      matchLabels:
        gateway-access: approved
~~~

Muốn Route trong namespace `gw-app-lab` được xét, **Namespace object** phải có label:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gw-app-lab
  labels:
    gateway-access: approved
~~~

Gắn label vào `HTTPRoute.metadata.labels` **không tương đương**. Những người được quyền tạo Route trong một namespace không nhất thiết có quyền gắn label lên Namespace; quyền sửa namespace labels phải được kiểm soát bởi platform RBAC/admission vì label có thể mở quyền dùng shared Gateway.

### 4.2. Người sở hữu Gateway cho phép Route, không phải ngược lại

Một HTTPRoute có thể viết parentRef tới `gw-edge-lab/edge`, nhưng listener chỉ nhận Route nếu các điều kiện sau được thỏa:

1. ParentRef đúng Gateway, namespace và listener `sectionName` hoặc điều kiện matching.
2. `allowedRoutes.namespaces` nhận namespace của Route.
3. `allowedRoutes.kinds` nhận HTTPRoute.
4. Protocol/listener và Route hostnames tương thích.
5. Controller đã reconcile và listener có khả năng program traffic.

Không có mục nào trong đó mặc định yêu cầu `ReferenceGrant` chỉ để HTTPRoute ở namespace khác attach Gateway: **Gateway API thiết kế `allowedRoutes` làm cơ chế kiểm soát riêng cho Route→Gateway**.

### 4.3. `All` không có nghĩa Route có toàn quyền đọc Service/Secret

Nếu listener mở `allowedRoutes.namespaces.from: All`, một HTTPRoute từ bất kỳ namespace nào có thể thử attach, nhưng:

- Nó vẫn phải match hostname/protocol/kind của listener.
- Backend reference cross-namespace vẫn cần `ReferenceGrant` ở namespace backend.
- Người dùng vẫn cần RBAC để tạo/sửa HTTPRoute và Service trong namespace mình.
- Hostname/path conflict có thể bị giải quyết theo precedence/conditions; **không coi All là an toàn mặc định cho multi-tenant ingress**.

## 5. parentRefs: gắn Route đúng Gateway và listener

`parentRefs` thuộc Route, mô tả một hoặc nhiều parent mà Route muốn gắn. Ví dụ:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web
  namespace: gw-app-lab
spec:
  parentRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
~~~

### 5.1. Khi bỏ `namespace` của parentRef

Nếu không có `parentRefs[].namespace`, reference thường mặc định trỏ tới parent **cùng namespace với HTTPRoute**. Trong ví dụ trên, Gateway nằm ở `gw-edge-lab` nên cần ghi rõ namespace. Nếu quên, controller có thể báo parent không tồn tại trong `gw-app-lab` hoặc route không được attach.

### 5.2. Khi bỏ `sectionName`

Route có thể được xét attachment vào những listeners tương thích của Gateway theo allowedRoutes/hostname/protocol. Trong shared Gateway có nhiều listeners, điều này có thể tạo phơi lộ ngoài ý muốn hoặc status khó hiểu. Đối với chính sách rõ ràng, ghi listener name nếu platform phân chia listeners.

### 5.3. Route có nhiều parentRefs

Một HTTPRoute có thể yêu cầu attach nhiều Gateways/listeners (nếu controller và API hỗ trợ phù hợp). **Status được báo theo từng parent/controller**, vì một parent có thể `Accepted=True` còn parent khác `Accepted=False`. Không xem chỉ dòng condition đầu tiên rồi kết luận toàn Route đã hoạt động ở mọi entrypoint.

### 5.4. Cross-namespace parentRef không dùng ReferenceGrant

Nhắc lại quy tắc rất hay bị nhầm:

~~~text
HTTPRoute gw-app-lab/web
  parentRef → Gateway gw-edge-lab/edge

Ai chấp thuận?
  Gateway listener gw-edge-lab/edge: allowedRoutes

Có ReferenceGrant bắt buộc cho parentRef Gateway?
  Không. Dùng allowedRoutes.
~~~

Chỉ khi Route tham chiếu **backend hoặc đối tượng khác ở namespace khác** theo quy tắc cross-namespace references mới xét `ReferenceGrant` tương ứng.

## 6. Listener hostname, Route matches và thứ tự chọn rule

Sau attachment, controller cần xác định Route có match request hay không. Với HTTP:

1. Request tới đúng **listener port/protocol**.
2. Host/authority/SNI (khi TLS terminate) phù hợp listener và HTTPRoute hostnames.
3. Route rule matches theo path, headers, query params hoặc method nếu sử dụng.
4. Filters có thể rewrite/redirect/add headers theo hỗ trợ.
5. BackendRefs được chọn theo rule/weight và chính sách xử lý reference hợp lệ.

Ví dụ một HTTPRoute nhiều matches:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop
  namespace: gw-app-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - shop.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
          method: GET
      backendRefs:
        - name: api-read
          port: 8080
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: frontend
          port: 80
~~~

Manifest này là **mô tả cấu trúc**, chưa phải lab vì Service `api-read`/`frontend` chưa được tạo. Không dùng route chưa hoàn chỉnh để suy các request sẽ đến backend thật.

Gateway API có các quy tắc precedence khi nhiều Routes/rules cùng match: độ cụ thể của hostname/path/matches và các tiêu chí tie-break được chuẩn hóa theo version. **Không thiết kế multi-tenancy dựa trên việc hai nhóm cùng claim một hostname rồi trông chờ controller “ưu tiên đúng nhóm”**. Platform nên cấp hostname/tenant namespace rõ ràng, admission policy và review route conflicts.

### 6.1. Backend weight

~~~yaml
backendRefs:
  - name: stable
    port: 8080
    weight: 90
  - name: canary
    port: 8080
    weight: 10
~~~

Các weight được hiểu **tương đối**; 90:10 thể hiện mong muốn khoảng 90%/10% traffic được chọn qua backendRefs trong điều kiện bình thường. Tỷ lệ thực đo theo **requests/connections** còn tùy implementation, HTTP/2 keep-alive, retries, backend readiness, sampling và các cơ chế khác. **Đừng dùng weights để thay authorization**, vì cả hai backend vẫn là đích routing hợp lệ nếu được cho phép.

### 6.2. Filter không thay quyền tham chiếu

`RequestRedirect`, `URLRewrite` hoặc `RequestHeaderModifier` giúp xử lý HTTP L7 theo mức implementation hỗ trợ. Chúng không thể hợp thức hóa một backendRef cross-namespace bị `RefNotPermitted`, không cấp quyền đọc TLS Secret và không bảo đảm Kubernetes NetworkPolicy cho phép đường mạng tới backend.

## 7. backendRefs: đích là Service port, không phải Pod port

Ví dụ Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: gw-app-lab
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: 80
~~~

HTTPRoute cùng namespace:

~~~yaml
rules:
  - backendRefs:
      - name: web
        port: 8080
~~~

Đường đi:

~~~text
Client → Gateway Listener :8080
  → HTTPRoute host/path
  → backendRef Service gw-app-lab/web, Service port 8080
  → EndpointSlice Service web: endpoint PodIP:80
  → app listen 80 trong Pod
~~~

**Không điền `backendRefs.port: 80` nếu Service chỉ expose `port:8080`**, dù container listen 80. HTTPRoute backendRefs port chỉ định **cổng Service**. Đây là lỗi thường khiến Route `ResolvedRefs=False` với reason như `BackendNotFound`/`InvalidKind` hoặc lỗi resolution tùy controller/status.

### 7.1. BackendRef cùng namespace

Khi backendRef bỏ `namespace`:

~~~yaml
backendRefs:
  - kind: Service
    name: web
    port: 8080
~~~

Reference trỏ tới Service `web` **cùng namespace với HTTPRoute**, không phải namespace chứa Gateway. Nếu Route ở `gw-app-lab` và Gateway ở `gw-edge-lab`, nó **không** tự tìm Service `web` trong namespace Gateway.

### 7.2. BackendRef khác namespace

~~~yaml
backendRefs:
  - group: ""
    kind: Service
    name: data-svc
    namespace: gw-data-lab
    port: 8080
~~~

Đây là reference từ HTTPRoute ở `gw-app-lab` sang Service ở `gw-data-lab`. Nó cần **ReferenceGrant ở `gw-data-lab`**, trừ khi nguồn và đích thực tế ở cùng namespace. Việc một Pod có thể gọi `data-svc.gw-data-lab.svc` qua cluster DNS **không đồng nghĩa HTTPRoute được phép cross-namespace backendRef**.

### 7.3. Chặn tham chiếu là control-plane policy

Khi backendRef bị từ chối, Gateway controller không nên coi backend đó là hợp lệ. Status có thể có `ResolvedRefs=False` với reason `RefNotPermitted`; traffic tới rule có thể thất bại hoặc nhận mã HTTP tùy loại lỗi và implementation. **Đừng dựa duy nhất vào mã HTTP**; đọc Route status/conditions và controller events.

Khi grant đã được tạo, reference được phép ở tầng Gateway API, nhưng vẫn cần kiểm tra:

- Service có tồn tại và có đúng Service port.
- EndpointSlice có backend Ready.
- Gateway dataplane có đường mạng tới endpoint hay không.
- NetworkPolicy/mesh/mTLS/firewall có cho traffic đi qua.
- Ứng dụng có trả response hợp lệ.

## 8. ReferenceGrant: ai cho ai quyền tham chiếu?

ReferenceGrant phải được tạo tại **namespace chứa resource đích**. Ví dụ `gw-data-lab` sở hữu Service `data-svc` và quyết định có cho HTTPRoutes ở `gw-app-lab` tham chiếu nó hay không:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-app-route-to-data
  namespace: gw-data-lab
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: gw-app-lab
  to:
    - group: ""
      kind: Service
      name: data-svc
~~~

**Chú ý API version:** nhiều Gateway API installations phục vụ ReferenceGrant qua `gateway.networking.k8s.io/v1beta1`; kiểm tra `kubectl api-resources`/CRD served versions theo Gateway API bundle đã cài trước khi apply. Không giả định mọi cluster cũ hay mọi experimental CRD đều có ReferenceGrant tương thích.

### 8.1. Ý nghĩa `from`

~~~yaml
from:
  - group: gateway.networking.k8s.io
    kind: HTTPRoute
    namespace: gw-app-lab
~~~

Nó cho phép **HTTPRoute resources ở namespace gw-app-lab** tạo kiểu tham chiếu được mô tả ở `to`. `from` chỉ định group/kind/namespace, **không phải tên của một Route duy nhất**. Nếu muốn kiểm soát một Route cụ thể ở mức hẹp hơn, cần cân nhắc thiết kế namespace/ownership, RBAC hoặc admission policy bổ sung.

### 8.2. Ý nghĩa `to`

~~~yaml
to:
  - group: ""
    kind: Service
    name: data-svc
~~~

`group: ""` là core API group của Service. Thêm `name: data-svc` giới hạn quyền vào **Service cụ thể**. Nếu không điền `name` khi schema cho phép, grant có thể mở tới **mọi Service thuộc kind đó trong namespace đích**, rộng hơn nhiều.

**Nguyên tắc tối thiểu:** một grant chỉ nên cho source namespace/kind cần thiết và đúng target name. Chủ namespace đích phải sở hữu/review grant này, không để ứng dụng ở namespace nguồn tự đặt ReferenceGrant tại namespace đích nếu không có quyền được ủy quyền rõ ràng.

### 8.3. ReferenceGrant không cấp trực tiếp RBAC

ReferenceGrant không cấp cho user/ServiceAccount quyền `get/list/watch services` hoặc `get secrets`. Gateway controller vẫn cần quyền API theo cấu hình của nó để reconcile objects. Người tạo HTTPRoute vẫn cần RBAC tạo Route trong namespace nguồn; người tạo ReferenceGrant cần RBAC ở namespace đích.

Nếu security boundary của tổ chức không cho phép platform controller đọc Secrets/Services nhất định, thêm ReferenceGrant không tự giải quyết quyền Kubernetes RBAC hoặc admission denial. Điều này khác mô hình “cho phép reference về mặt API” với “runtime có thể truy cập resource”.

### 8.4. Xóa grant có tác động gì?

Xóa ReferenceGrant là thu hồi quyền cross-namespace ở Gateway API. Controller phải reconcile và đánh dấu backend reference không còn hợp lệ; quá trình cập nhật dataplane **có thể mất thời gian**. Long-lived connections có thể vẫn tồn tại tùy dataplane và ứng dụng. Không xem xóa grant là cơ chế cắt kết nối ngay lập tức, cũng không dùng thay cho việc thu hồi credential/firewall nếu có sự cố bảo mật.

## 9. So sánh ba kiểu cross-namespace reference

| Đường reference | Object nguồn | Object đích | Ai cho phép? | Có ReferenceGrant? |
| --- | --- | --- | --- | --- |
| Route attach Gateway ở namespace khác | HTTPRoute `gw-app-lab/web` | Gateway `gw-edge-lab/edge` listener | **`Gateway.listener.allowedRoutes`** | **Không** cho riêng việc attachment |
| Route gửi tới Service khác namespace | HTTPRoute `gw-app-lab/data-route` | Service `gw-data-lab/data-svc` | **ReferenceGrant ở gw-data-lab** | **Có** |
| Gateway HTTPS tham chiếu Secret TLS khác namespace | Gateway `gw-edge-lab/edge` | Secret TLS `gw-data-lab/edge-tls` | **ReferenceGrant ở gw-data-lab** theo hỗ trợ implementation | **Có** nếu cross-namespace reference được hỗ trợ |
| Route gửi tới Service cùng namespace | HTTPRoute `gw-app-lab/web` | Service `gw-app-lab/web` | Cùng namespace, RBAC/admission bình thường | **Không** |
| App Pod gọi Service khác namespace qua DNS | Pod `gw-app-lab/client` | `data-svc.gw-data-lab.svc` | CNI/NetworkPolicy/app auth và Kubernetes network | **Không liên quan ReferenceGrant** |

### 9.1. Gateway và TLS Secret khác namespace

Với HTTPS listener terminate TLS, Gateway có `tls.certificateRefs` trỏ đến Secret. Nếu Secret nằm trong namespace Gateway, thông thường không cần ReferenceGrant:

~~~yaml
listeners:
  - name: web-https
    hostname: web.example.test
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: web-tls
~~~

Nếu Secret ở **namespace khác**, có thể dùng namespace trong certificateRef khi Gateway API/controller hỗ trợ reference loại này:

~~~yaml
tls:
  mode: Terminate
  certificateRefs:
    - group: ""
      kind: Secret
      name: web-tls
      namespace: gw-data-lab
~~~

Namespace `gw-data-lab` phải cho phép **Gateway ở `gw-edge-lab`** tham chiếu Secret:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-edge-gateway-to-tls-secret
  namespace: gw-data-lab
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: Gateway
      namespace: gw-edge-lab
  to:
    - group: ""
      kind: Secret
      name: web-tls
~~~

**Đây chỉ là ví dụ giải thích security model, không phải lab tạo TLS secret thật.** Không đưa private key/chứng chỉ production vào Git plaintext hay command history. Controller có thể giới hạn hỗ trợ cross-namespace Secret refs; kiểm tra `ResolvedRefs`/listener conditions, supported features, chính sách platform và cơ chế certificate management.

### 9.2. Vì sao khác với Ingress truyền thống?

Resource `Ingress` thông thường mô tả HTTP rules/backend/TLS trong một namespace, và Service backend/Secret TLS mà Ingress tham chiếu theo API namespaced resource thuộc namespace Ingress. Muốn multi-team dùng một entrypoint tập trung có ranh giới quyền rõ, thường phải dùng convention/controller annotations, templating hoặc quy trình platform riêng.

Gateway API tách tài nguyên **Gateway do platform quản lý** và **Route do app quản lý**, đồng thời có `allowedRoutes` và `ReferenceGrant` để thể hiện cross-namespace intent. Tuy nhiên **Gateway API không tự thay thế RBAC, certificate issuance, NetworkPolicy, WAF hay tenant governance**.

## 10. Quyền tổ chức và security boundary multi-tenant

| Actor | Quyền thường nên có | Không nên có mặc định |
| --- | --- | --- |
| Platform/network team | Quản lý GatewayClass, Gateway/listeners, namespace labels được duyệt, controller lifecycle | Sửa credential app không cần thiết |
| App team | Quản lý HTTPRoute, Deployment, Service trong namespace ứng dụng của mình | Sửa Gateway dùng chung, sửa labels Namespace bất kỳ, tạo ReferenceGrant trong namespace team khác |
| Backend/data team | Quản lý Service/data workload và ReferenceGrant cho phép từng client namespace | Cấp toàn bộ Services cho mọi namespace nếu không có phê duyệt |
| Certificate/security team | Quản lý TLS Secret/secret manager và chính sách cross-namespace certificate refs | Đưa private key ra pipeline/log không kiểm soát |
| Gateway controller | RBAC/API access cần thiết, quyền cấu hình dataplane theo implementation | `cluster-admin` nếu quyền hẹp hơn đủ |

### 10.1. Label Namespace là tài sản bảo mật

Nếu listener allowedRoutes dùng:

~~~yaml
selector:
  matchLabels:
    gateway-access: approved
~~~

thì người có quyền sửa `metadata.labels` của Namespace có thể thay đổi namespace nào được phép attach. Hãy kiểm soát namespace label bằng RBAC/admission/change management của platform. Không đặt toàn bộ trust boundary vào một label mà bất kỳ tenant nào cũng tự thay được.

### 10.2. Hostname ownership và xung đột routes

Giả sử hai app teams đều được allowedRoutes và cùng khai báo `hostnames: ["billing.example.test"]` và `path: /`. Gateway API có quy tắc precedence để giải quyết nhiều Route matches; controller có thể ghi conditions hoặc áp dụng tie-break theo spec. Nhưng **security policy không nên dựa vào đội nào tạo Route trước hoặc route nào thắng**.

Nên có:

1. Quy trình cấp phát hostname/subdomain theo owner.
2. Validation/admission cho hostnames và path prefix quan trọng.
3. Listener tách theo environment/tenant nếu cần.
4. Review grants và labels namespace.
5. Quan sát conditions, audit Route changes và traffic destination thực.

### 10.3. ReferenceGrant không thay network segmentation

Một HTTPRoute được grant backendRef không bảo đảm Gateway Pod/sidecar có thể kết nối Service backend qua NetworkPolicy. Ngược lại, một Pod khác trong cluster có thể gọi backend qua DNS nếu mạng cho phép, dù không có ReferenceGrant. Hai cơ chế phục vụ **hai lớp quyền khác nhau**:

- Gateway API **reference authorization** cho routing config.
- Kubernetes RBAC/admission cho API object mutations.
- NetworkPolicy/cloud firewall/mesh authorization cho packet và application traffic.
- Application auth cho user/tenant thực.

## 11. Status/conditions: điều gì được nhận, điều gì thực sự đã triển khai?

Các objects Gateway API là desired state. Controller báo lại observed state qua `status`:

| Object | Status hữu ích | Cách diễn giải |
| --- | --- | --- |
| GatewayClass | `Accepted`, controllerName | Class được implementation chấp nhận chưa |
| Gateway | `Accepted`, `Programmed`, `addresses`, listenerStatuses | Gateway hợp lệ và dataplane được lập trình chưa |
| Gateway listener | Conditions như `Accepted`, `ResolvedRefs`, `Programmed`, `Conflicted` theo implementation/version; `attachedRoutes` | Listener có conflict, TLS refs hợp lệ, bao nhiêu routes attach |
| HTTPRoute | `status.parents[]` cùng `controllerName` và conditions `Accepted`/`ResolvedRefs` | ParentRef nào được nhận, backend/cross-ns references có hợp lệ không |
| ReferenceGrant | Thường không có health/controller status như Route | Object grant hiện diện và đúng `from/to`; controller reconcile Route lại |
| Service/EndpointSlice | Ports, Pod Ready endpoints | Backend thực có cổng và địa chỉ nhận traffic chưa |

### 11.1. Accepted không phải Programmed

`Accepted=True` nghĩa một controller/parent xem resource phù hợp quy tắc nhận vào, nhưng **không đồng nghĩa listener đã nhận traffic**. Gateway có thể chưa có LB address, controller còn provisioning hoặc dataplane chưa program xong. Đọc `Programmed` và conditions khác khi có, rồi kiểm tra connectivity.

`ResolvedRefs=True` nói những references liên quan được giải quyết/cho phép theo controller, nhưng **không bảo đảm Pod backend Ready** hoặc app trả HTTP 200.

### 11.2. observedGeneration chống đọc status cũ

Kubernetes controllers reconcile bất đồng bộ. Khi vừa thay `parentRefs`/`allowedRoutes`/`ReferenceGrant`, conditions có thể phản ánh thế hệ object trước đó. So sánh:

~~~text
metadata.generation
status.conditions[].observedGeneration
status.parents[].conditions[].observedGeneration
~~~

Nếu observedGeneration còn thấp hơn generation hiện tại, status **có thể đang cũ**. Không quyết định rollback ngay dựa trên trạng thái trước khi controller kịp reconcile. Khi chờ, cần timeout rõ ràng và giám sát events/controller health.

### 11.3. Các reason thường gặp

| Reason/condition thường thấy | Hướng nghi ngờ | Điều tra |
| --- | --- | --- |
| `Accepted=False` | Không attach được parent/listener, policy, hostname/kind | parentRefs, sectionName, allowedRoutes, listener hostname |
| `NotAllowedByListeners` | Listener không cho phép Route từ namespace/kind | Namespace label, allowedRoutes.kinds/from |
| `NoMatchingListenerHostname` | Hostname Route không giao với listener | Wildcard/exact hostname, HTTP Host |
| `ResolvedRefs=False` | Backend/Secret refs chưa hợp lệ hoặc chưa được phép | Resource tồn tại/port, namespace, ReferenceGrant |
| `RefNotPermitted` | Cross-ns reference thiếu grant | ReferenceGrant tại namespace đích |
| `BackendNotFound` | Không tìm thấy backend Service hoặc sai Service port | Service name, namespace, `spec.ports[].port` |
| `Programmed=False` | Gateway/controller chưa sẵn dataplane | Controller health, LB provisioning, address, listener |
| `Conflicted=True` | Listener hoặc route hostname/port conflict theo spec/controller | Gateway listener status, hostnames/port/protocol |

Reason và nơi hiển thị chính xác phụ thuộc version/controller; bảng là **gợi ý chẩn đoán, không phải cam kết mọi controller phải phát ra đúng từng string**.

## 12. Bài lab: route ở namespace app gắn Gateway ở namespace edge

Lab tạo ba namespaces biệt lập:

- `gw-edge-lab`: Platform Gateway và listener.
- `gw-app-lab`: HTTPRoutes, web Deployment/Service và Pod client.
- `gw-data-lab`: Backend Service khác namespace và ReferenceGrant.

Sử dụng image Nginx/BusyBox phổ biến, chỉ có nội dung demo, không tạo TLS credentials, không cần `privileged`. **Tuy nhiên GatewayClass có thể provision LoadBalancer công khai/có chi phí.** Chỉ thực hiện trên cluster thử nghiệm mà bạn biết GatewayClass được cài ở chế độ private/internal hoặc hạ tầng network exposure đã được giới hạn. Không apply các manifest Gateway lên cluster dùng chung/production nếu chưa được platform owner duyệt.

### 12.1. Preflight API và GatewayClass

~~~bash
kubectl config current-context
kubectl get nodes -o wide

# Gateway API CRDs/route kinds có được cài không?
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclasses.gateway.networking.k8s.io
~~~

Nếu `kubectl get gatewayclasses` báo resource not found, cluster chưa cài Gateway API CRDs cần thiết; nếu có CRDs nhưng **không có GatewayClass được controller chấp nhận**, hãy dừng lab hoặc dùng cluster đã chuẩn bị. Không cài operator/CRDs trên cluster dùng chung chỉ để học một bài.

Chọn GatewayClass có controller được quản trị và cho phép lab. Tra:

~~~bash
kubectl get gatewayclass <INSTALLED_CLASS_NAME> -o yaml
~~~

Kiểm tra `spec.controllerName`, conditions và mô tả của provider; các controller có thể giới hạn listener port, Route kinds, IP availability, TLS/cross-namespace refs. **Ghi lại tên class thật rồi thay placeholder trong manifest Gateway ở bước sau.**

### 12.2. Tạo namespaces và label attachment có kiểm soát

~~~bash
kubectl create namespace gw-edge-lab
kubectl create namespace gw-app-lab
kubectl create namespace gw-data-lab

kubectl label namespace gw-app-lab gateway-access=approved

kubectl get namespaces gw-edge-lab gw-app-lab gw-data-lab --show-labels
~~~

Chỉ `gw-app-lab` có label `gateway-access=approved`. `gw-data-lab` không có label này: nó sẽ sở hữu **backend**, nhưng các Routes trong chính namespace này **chưa được listener cho phép attach**.

Nếu namespace đã tồn tại, không chạy xóa/ghi đè bừa. Hãy bảo đảm bạn có quyền sở hữu lab và không có workload thật; dùng tên lab riêng theo quy trình tổ chức nếu cần.

### 12.3. Tạo Gateway với allowedRoutes Selector

Lưu `edge-gateway.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: gw-edge-lab
spec:
  # THAY bằng GatewayClass được xác nhận ở bước 12.1.
  gatewayClassName: REPLACE_WITH_INSTALLED_GATEWAYCLASS
  listeners:
    - name: http-app
      port: 8080
      protocol: HTTP
      hostname: "*.example.test"
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Selector
          selector:
            matchLabels:
              gateway-access: approved
~~~

Sau khi **thay placeholder và kiểm tra network exposure**, tạo:

~~~bash
kubectl apply -f edge-gateway.yaml
kubectl -n gw-edge-lab get gateway edge -o yaml
kubectl -n gw-edge-lab describe gateway edge
~~~

Đợi controller xử lý, đọc `status.conditions`, `status.listeners`, `status.addresses`. Nếu `Programmed=False` hoặc không có địa chỉ, kiểm tra class/controller và logs theo hạ tầng. Không sửa CNI, cloud firewall hoặc tạo public LB tùy tiện để buộc bài lab chạy.

### 12.4. Tạo ứng dụng web và Service trong gw-app-lab

Lưu `app-backend.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: gw-app-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: gw-app-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: request-client
  namespace: gw-app-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

~~~bash
kubectl apply -f app-backend.yaml
kubectl -n gw-app-lab rollout status deployment/web --timeout=180s
kubectl -n gw-app-lab wait --for=condition=Ready pod/request-client --timeout=180s
kubectl -n gw-app-lab get deploy,svc,pods -o wide
kubectl -n gw-app-lab get endpointslices \
  -l kubernetes.io/service-name=web -o wide
~~~

Trước khi debug Gateway, kiểm tra backend nội bộ:

~~~bash
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- http://web:8080/
~~~

Kỳ vọng HTML Nginx mặc định. Nếu Service nội bộ chưa hoạt động, hãy điều tra Pod Ready/EndpointSlice/targetPort thay vì đổ lỗi ngay cho Gateway parentRefs.

### 12.5. Tạo HTTPRoute tại namespace app

Lưu `web-route.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web
  namespace: gw-app-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
~~~

~~~bash
kubectl apply -f web-route.yaml
kubectl -n gw-app-lab get httproute web -o yaml
kubectl -n gw-edge-lab get gateway edge -o yaml
~~~

Kỳ vọng Route `gw-app-lab/web` được controller chấp nhận ở parent `gw-edge-lab/edge` và listener `http-app` vì namespace app có label `gateway-access=approved`, HTTPRoute kind được chấp nhận và `web.example.test` khớp `*.example.test`.

**Không có ReferenceGrant trong bước này:** Route→Gateway qua namespace khác đã được điều khiển bằng `allowedRoutes`; backend Service `web` lại cùng namespace với HTTPRoute.

### 12.6. Thử Gateway HTTP bằng Host header

Gateway API **không tự tạo DNS record** `web.example.test` trong hệ thống DNS của bạn. Để thử hostname giả trong cluster lab, có thể gọi địa chỉ Gateway **đã được controller cấp và có route từ client test** rồi gửi Host header tương ứng.

~~~bash
# Bash/Unix; có thể rỗng nếu Gateway chưa provision address.
GW_ADDRESS=$(kubectl -n gw-edge-lab get gateway edge \
  -o jsonpath='{.status.addresses[0].value}')

echo "Gateway address reported by controller: $GW_ADDRESS"
~~~

**Chỉ khi `GW_ADDRESS` không rỗng, địa chỉ đó reachable từ Pod client và listener port 8080 được hỗ trợ**, thử:

~~~bash
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- --header='Host: web.example.test' \
  "http://$GW_ADDRESS:8080/"
~~~

Kỳ vọng HTML Nginx. Nếu status có hostname khác IP, địa chỉ phải resolve được từ nơi thử. Nếu GatewayClass sử dụng internal LB hoặc controller không publish địa chỉ, cần theo **hướng dẫn kết nối test của controller** hoặc test qua điểm vào đã được platform duyệt; đừng suy ra một URL cố định hoặc tự mở NodePort/public firewall. Với Gateway listener TLS/HTTPS, phải kiểm tra cả SNI và chứng chỉ — Host header đơn độc không thay SNI.

So sánh với một Host không match:

~~~bash
# Chỉ chạy khi đã xác nhận GW_ADDRESS reachable như trên.
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- --header='Host: unknown.example.test' \
  "http://$GW_ADDRESS:8080/"
~~~

Không có route nào match Host này thì thường gặp response kiểu 404/no route theo implementation. Mã HTTP và body có thể khác; đọc controller status/access logs để xác nhận.

## 13. Lab: cross-namespace backendRef bị chặn cho đến khi có ReferenceGrant

Phần này dùng chính Gateway ở `gw-edge-lab` và app namespace đã được phép attachment. Ta tạo **Service backend ở `gw-data-lab`**, rồi cho Route ở `gw-app-lab` trỏ sang.

### 13.1. Tạo backend ở namespace thứ ba

Lưu `data-backend.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: data-app
  namespace: gw-data-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: data-app
  template:
    metadata:
      labels:
        app: data-app
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: data-svc
  namespace: gw-data-lab
spec:
  type: ClusterIP
  selector:
    app: data-app
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

~~~bash
kubectl apply -f data-backend.yaml
kubectl -n gw-data-lab rollout status deployment/data-app --timeout=180s
kubectl -n gw-data-lab get svc data-svc -o yaml
kubectl -n gw-data-lab get endpointslices \
  -l kubernetes.io/service-name=data-svc -o wide
~~~

### 13.2. Tạo Route cross-namespace **chưa có grant**

Lưu `data-route.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: data
  namespace: gw-app-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - data.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - group: ""
          kind: Service
          name: data-svc
          namespace: gw-data-lab
          port: 8080
~~~

~~~bash
kubectl apply -f data-route.yaml
kubectl -n gw-app-lab get httproute data -o yaml
~~~

**Kỳ vọng trước grant:** attachment có thể được chấp nhận vì Route ở namespace `gw-app-lab` đã được listener allowedRoutes cho phép và hostname `data.example.test` khớp. Nhưng reference sang `gw-data-lab/data-svc` chưa được chủ namespace data cho phép, nên condition `ResolvedRefs=False` thường xuất hiện với reason như `RefNotPermitted`. Controller có thể trả HTTP 500, 503 hoặc response khác khi request match route chỉ có backend không hợp lệ; **không dùng mã HTTP làm bằng chứng duy nhất**.

Điểm học chính: **AllowedRoutes thành công nhưng cross-namespace backendRef vẫn thất bại.**

### 13.3. Chủ namespace backend tạo ReferenceGrant

Lưu `allow-backend-reference.yaml`:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-app-route-to-data
  namespace: gw-data-lab
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: gw-app-lab
  to:
    - group: ""
      kind: Service
      name: data-svc
~~~

~~~bash
# Chỉ chạy khi CRD ReferenceGrant v1beta1 đã được cài/served.
kubectl apply -f allow-backend-reference.yaml
kubectl -n gw-data-lab get referencegrants
kubectl -n gw-app-lab get httproute data -o yaml
~~~

Đợi controller reconcile để `ResolvedRefs` có thể chuyển sang `True` và Gateway dataplane dùng backend hợp lệ. **Không patch Service selector hoặc route parentRef** để “chữa” một lỗi vốn chỉ do thiếu grant.

Nếu đã xác nhận Gateway address và listener reachable:

~~~bash
kubectl -n gw-app-lab exec request-client -- \
  wget -T 5 -qO- --header='Host: data.example.test' \
  "http://$GW_ADDRESS:8080/"
~~~

Kỳ vọng nhận HTML Nginx của `data-app`. Nếu permission đã đúng mà HTTP vẫn lỗi, kiểm tra EndpointSlice Ready, Service port, controller/data plane, network policies và đường mạng giữa Gateway proxy với data Pods.

### 13.4. Thu hồi quyền và quan sát

Trong cluster lab, xóa riêng ReferenceGrant:

~~~bash
kubectl -n gw-data-lab delete referencegrant allow-app-route-to-data
kubectl -n gw-app-lab get httproute data -o yaml
~~~

Sau reconcile, cross-namespace backendRef có thể lại bị đánh dấu không hợp lệ. Không dự đoán chính xác thời điểm mọi dataplane ngừng sử dụng backend; watch/controller propagation có độ trễ và connections cũ có thể tồn tại.

Để tiếp tục các bước khác hoặc thử lại, có thể apply lại grant `allow-backend-reference.yaml` trong namespace lab, rồi dọn trong bước cleanup cuối.

## 14. Lab: namespace không được allowedRoutes thì không attach được

Trong bài lab, `gw-data-lab` cố ý **không** có label `gateway-access=approved`. Tạo một Route ở chính namespace này với Service local (không cross-ns backend, nên không cần ReferenceGrant):

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: denied-route
  namespace: gw-data-lab
spec:
  parentRefs:
    - name: edge
      namespace: gw-edge-lab
      sectionName: http-app
  hostnames:
    - denied.example.test
  rules:
    - backendRefs:
        - name: data-svc
          port: 8080
~~~

Lưu thành `denied-route.yaml` rồi:

~~~bash
kubectl apply -f denied-route.yaml
kubectl -n gw-data-lab get httproute denied-route -o yaml
kubectl get namespace gw-data-lab --show-labels
kubectl -n gw-edge-lab get gateway edge -o yaml
~~~

**Kỳ vọng:** Route `gw-data-lab/denied-route` không được listener nhận vì namespace không match `allowedRoutes.namespaces.selector`; `Accepted=False` có thể đi kèm reason như `NotAllowedByListeners`. Service `data-svc` local có tồn tại cũng không chữa được lỗi **attachment**.

So sánh ba case:

| Case | Route namespace có allowedRoutes? | Backend cross-ns cần grant? | Kết quả lý thuyết |
| --- | --- | --- | --- |
| `gw-app-lab/web` → Service cùng namespace | **Có** | Không | Attachment và refs hợp lệ nếu resource khác đúng |
| `gw-app-lab/data` → Service `gw-data-lab` trước ReferenceGrant | **Có** | Có nhưng thiếu | Parent có thể Accepted, backendRef không được phép |
| `gw-data-lab/denied-route` → Service cùng namespace | **Không** | Không | Route không được listener nhận |

**Không gắn label `gateway-access=approved` lên gw-data-lab chỉ để vượt chặn** nếu đang kiểm tra trust boundary. Trong production, quyết định cho phép một namespace dùng Gateway là thay đổi quyền platform, cần review theo chính sách tổ chức.

### 14.1. Dọn lab

Chỉ khi chắc chắn **cả ba namespace được tạo riêng cho bài thực hành**, không chứa dữ liệu cần giữ hoặc workloads của nhóm khác:

~~~bash
kubectl delete namespace gw-app-lab
kubectl delete namespace gw-data-lab
kubectl delete namespace gw-edge-lab
~~~

Việc xóa `gw-edge-lab` có thể kích hoạt hủy Gateway dataplane/LB và những cloud resources do controller sở hữu. Kiểm tra provider console/billing theo runbook vì một số external resources có thể còn lưu. **Không xóa bất kỳ namespace dùng chung hoặc Gateway production.**

## 15. Troubleshooting: Route tồn tại nhưng không nhận traffic

### 15.1. Quy trình xác minh từ ngoài vào trong

~~~text
1. Gateway API CRDs / GatewayClass được controller hỗ trợ?
  ↓
2. Gateway listener Accepted/Programmed? address + port reachable?
  ↓
3. HTTPRoute parentRef đúng Gateway/sectionName?
  ↓
4. Listener allowedRoutes nhận namespace + Route kind?
  ↓
5. Listener hostname giao Route hostnames? request Host/SNI đúng?
  ↓
6. HTTPRoute Accepted/ResolvedRefs theo parent controller?
  ↓
7. BackendRefs đúng Service namespace/name/Service port?
  ↓
8. ReferenceGrant có ở namespace đích nếu cross-ns?
  ↓
9. Service/EndpointSlice có Pod Ready, đúng targetPort?
  ↓
10. NetworkPolicy/CNI/TLS/app auth và logs thực tế?
~~~

Lệnh đọc an toàn:

~~~bash
kubectl get gatewayclasses
kubectl -n <GATEWAY_NS> get gateway <GATEWAY_NAME> -o yaml
kubectl -n <ROUTE_NS> get httproute <ROUTE_NAME> -o yaml
kubectl -n <BACKEND_NS> get referencegrants
kubectl -n <BACKEND_NS> get services
kubectl -n <BACKEND_NS> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml
kubectl -n <ROUTE_NS> get events --sort-by=.lastTimestamp
~~~

Tùy RBAC, các lệnh trên có thể bị từ chối; dùng cơ chế quan sát chính thức và không tự nâng quyền cluster-admin.

### 15.2. Ma trận triệu chứng

| Triệu chứng | Căn nguyên khả dĩ | Kiểm tra nhanh |
| --- | --- | --- |
| `kubectl get gatewayclass` báo resource không tồn tại | Gateway API CRDs chưa cài | `kubectl api-resources --api-group=...`, platform documentation |
| GatewayClass có nhưng `Accepted=False` | Controller không hỗ trợ/sai class | `spec.controllerName`, GatewayClass status và controller deployment |
| Gateway không có address, `Programmed=False` | LB/dataplane provision lỗi, quota, policy | Gateway conditions, provider events/logs |
| HTTPRoute `Accepted=False, NotAllowedByListeners` | Namespace/kind không được allowedRoutes | Namespace labels, listener `allowedRoutes` |
| HTTPRoute `Accepted=False, NoMatchingListenerHostname` | Hostname không giao listener | Listener hostname, Route hostnames, client Host/SNI |
| Route attach nhầm listener | `sectionName` bỏ trống/sai tên | ParentRefs và listener names |
| Route có parentRef Gateway ở ns khác nhưng không attach | Quên `parentRefs.namespace` hoặc allowedRoutes không phù hợp | Namespace Route vs Gateway; Route status |
| `ResolvedRefs=False, RefNotPermitted` | Thiếu ReferenceGrant tại namespace **đích** | Kiểm tra `from`, `to`, Service namespace/name |
| `ResolvedRefs=False, BackendNotFound` | Service không tồn tại, sai Service port hoặc namespace | `get svc -o yaml`, backendRefs.port |
| Route Accepted/ResolvedRefs=True nhưng HTTP 503 | Không có endpoints Ready, app/proxy lỗi, dataplane chưa program | EndpointSlice, direct Service, Gateway access logs |
| Service nội bộ chạy nhưng Gateway HTTP 404 | Host/path không match, attachment chưa thực sự được dùng | Request Host, listener hostname, route matches |
| HTTPS handshake thất bại | TLS Secret/cert/SNI, listener refs, policy | Gateway listener TLS conditions, cert expiry/hostname |
| Gateway cross-namespace Secret reference lỗi | Thiếu TLS ReferenceGrant hoặc controller không hỗ trợ | Secret namespace, grant `Gateway→Secret`, supported features |
| Route mới không có tác dụng ngay | Reconcile/observedGeneration chưa hội tụ | metadata.generation vs conditions.observedGeneration |
| Two routes cạnh tranh cùng hostname/path | Multi-tenant hostname ownership/precedence | Inventory hostnames, route conditions, admission policy |
| Cấp grant rồi vẫn không truy cập data Service | Pod NotReady, network policy, wrong port hoặc controller state | Service port, EndpointSlice, CNI/NetworkPolicy, data plane |
| DNS công khai chưa resolve hostname | Gateway không tự đăng ký external DNS | DNS records, ExternalDNS nếu có, LB address |

### 15.3. Phân biệt bốn lớp lỗi phổ biến

**Lớp A — Attachment:** HTTPRoute không được listener nhận. Sửa `parentRefs`, `sectionName`, `allowedRoutes`, hostname/kind. **ReferenceGrant cho backend không chữa lỗi này.**

**Lớp B — Reference authorization:** Parent accepted nhưng backend cross-ns `RefNotPermitted`. Cần chủ namespace **đích** cấp đúng ReferenceGrant. **Label namespace ở allowedRoutes không chữa lỗi này.**

**Lớp C — Backend/service:** Permissions đúng nhưng Service port/EndpointSlice/Pod Ready sai. Kiểm tra backendRef **Service port**, Service selector và targetPort, readiness.

**Lớp D — Runtime/edge:** Gateway Programmed nhưng request không tới hoặc lỗi TLS, LB/firewall/DNS/CNI, request Host/SNI sai. Kiểm tra implementation dataplane và packet path, không đổ lỗi đơn thuần cho YAML API.

## 16. HTTPS listener, TLS certificateRefs và rủi ro tham chiếu Secret

Một HTTPS listener terminate TLS có thể tham chiếu Secret trong **namespace Gateway**:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: infrastructure
spec:
  gatewayClassName: REPLACE_WITH_INSTALLED_GATEWAYCLASS
  listeners:
    - name: https-web
      hostname: web.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - group: ""
            kind: Secret
            name: web-tls
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels:
              gateway-access: approved
~~~

**Không sử dụng manifest minh họa này trực tiếp:** phải chọn class thật, tạo/đồng bộ TLS Secret đúng và xác nhận exposure/network security. HTTPS route vẫn cần HTTPRoute phù hợp với listener `https-web`; certificateRefs không tự tạo HTTPRoute, và có cert hợp lệ cũng không tự đăng ký DNS.

### 16.1. Khác namespace phải theo quyền của Secret owner

Nếu platform giữ TLS Secret ở namespace `certs` còn Gateway ở `infrastructure`, cross-ns reference phải được Secret owner cho phép bằng ReferenceGrant phù hợp và controller hỗ trợ. Một số platform security policy có thể buộc Secret cùng namespace Gateway để giảm phạm vi truy cập.

`ReferenceGrant` **không mã hóa Secret**, không thay Secret manager, không đảm bảo cert chưa hết hạn và không tự cấp TLS hostname SAN phù hợp. TLS phải được quản lý theo vòng đời issuance, rotation, key protection, audit và downtime policy.

### 16.2. SNI, Host và backend TLS

- **TLS SNI:** client dùng tên hostname ở handshake để listener chọn chứng chỉ phù hợp; sửa HTTP `Host` header không thay SNI.
- **HTTP Host/authority:** sau khi TLS terminate, HTTPRoute dùng host/path/header/method để match.
- **Backend connection:** từ gateway tới Service có thể là HTTP plaintext hoặc HTTPS/mTLS theo cấu hình Gateway API implementation/backend TLS policy thích hợp; **HTTPS ở cạnh client không tự đảm bảo backend TLS**.

Đừng tuyên bố end-to-end encryption chỉ vì listener `protocol: HTTPS`. Cần kiểm tra cả đường giữa Gateway dataplane và Pods, network policies, certificate trust và bảo mật của backend.

## 17. Quản lý thay đổi: tránh một Route phá vỡ shared Gateway

Một shared Gateway được nhiều ứng dụng sử dụng phải có quy trình review:

### 17.1. Trước khi merge Route

1. **Owner:** Route namespace có được listener allowedRoutes cho phép không?
2. **Hostname:** domain/subdomain đã thuộc tenant được phê duyệt chưa?
3. **Listener:** parentRefs.namespace/name/sectionName có đúng environment và protocol không?
4. **Backend:** backendRefs.namespace/name/port có đúng Service thực và ready endpoints không?
5. **Grants:** nếu cross-ns, backend owner đã review `ReferenceGrant` với target name hẹp chưa?
6. **TLS:** cert/SNI/Host khớp; không đặt private key trong Git plaintext.
7. **Traffic policy:** redirect/rewrite/timeout/retry/weights có phù hợp SLO và idempotency không?
8. **Rollback:** có thể khôi phục Route/Grant/Listener theo GitOps và giám sát status không?

### 17.2. Khi thay Gateway listener

Đổi `listener.name`, `hostname`, `allowedRoutes` hoặc port có thể ảnh hưởng **nhiều HTTPRoutes thuộc những namespace khác nhau**. Platform owner nên:

- Inventory Route attachments qua status/listener `attachedRoutes`.
- Kiểm tra hostname overlaps và certificates.
- Thử trên staging/canary listener nếu controller hỗ trợ.
- Triển khai có kế hoạch, theo dõi Gateway/Route conditions cùng 4xx/5xx.
- Không xóa GatewayClass/controller hoặc listener đang dùng chỉ để “reset route”.

### 17.3. Khi thu hồi quyền cross-namespace

Chủ backend có thể xóa ReferenceGrant để chặn reference mới/reconciliation. Nhưng nếu một client/Route không còn được phép dùng data Service, có thể còn cần đổi app authorization, NetworkPolicy hoặc rotate credentials. **Grant revoke không thay thế data-plane security incident response.**

### 17.4. Khi gateway controller hoặc CRDs nâng cấp

Gateway API có **Standard/Experimental channels** và các feature gates/versions khác nhau; không phải controller nào cũng hỗ trợ mọi Route kind, filter, topology feature, TLS mode hay cross-ns references. Trước khi upgrade:

- Kiểm tra version compatibility giữa Kubernetes, Gateway API CRDs, controller, CNI/Service dataplane và cert manager.
- Kiểm tra `GatewayClass.status.supportedFeatures` hoặc tài liệu controller nếu có.
- Theo dõi cách controller xử lý unknown fields và observedGeneration.
- Tránh thay CRDs và controller cùng lúc trên production khi không có rollback phù hợp.
- Backup configuration/ownership và xem plan khi đổi backendRefs/grants.

## 18. Case study: lỗi route tưởng do backend nhưng thực ra là quyền cross-namespace

**Bối cảnh:** nhóm platform vận hành Gateway `platform/edge` với listener `https-app` cho mọi Namespace có label `gateway-access=approved`. Nhóm thanh toán sở hữu HTTPRoute `payments/checkout`, muốn route `checkout.example.com` đến Service `risk-engine/risk-api:8080`.

Những bằng chứng:

~~~text
Gateway platform/edge: Programmed=True
Listener https-app: hostname *.example.com
Namespace payments: gateway-access=approved
HTTPRoute payments/checkout:
  parentRef platform/edge sectionName=https-app
  hostnames checkout.example.com
  backendRef risk-engine/risk-api port=8080
Route status for platform/edge:
  Accepted=True
  ResolvedRefs=False
  reason=RefNotPermitted (ví dụ controller)
Service risk-engine/risk-api:
  Exists=True, EndpointSlice has Ready endpoints
~~~

### Phân tích

1. Gateway và listener đã hoạt động, hostname/route parent được chấp nhận: **attachment đúng**.
2. Service và Ready endpoints tồn tại: **backend không mất**.
3. `ResolvedRefs=False, RefNotPermitted` chỉ ra **cross-namespace authorization**.
4. ReferenceGrant phải được tạo trong namespace `risk-engine`, nguồn `HTTPRoute` ở `payments` và đích đúng Service `risk-api`.
5. Không sửa `allowedRoutes` thành `All`, vì namespace `payments` đã được phép attach và mở All chỉ tăng rủi ro.
6. Sau grant, đợi controller reconcile, xác nhận `ResolvedRefs=True` và test HTTPS với đúng SNI/Host, kiểm tra app auth và flow logs.

Ví dụ grant:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: payments-to-risk-api
  namespace: risk-engine
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: payments
  to:
    - group: ""
      kind: Service
      name: risk-api
~~~

**Kết luận case:** Cấu hình một shared Gateway an toàn có **hai chiều đồng thuận**: platform cho phép Route gắn vào listener bằng allowedRoutes và backend owner cho phép cross-namespace backendRef bằng ReferenceGrant. Controller/runtime/network vẫn phải hoạt động thì traffic mới được phục vụ.

## 19. Câu hỏi tự kiểm tra

**1. Gateway và HTTPRoute có bắt buộc cùng namespace không?**  
Không. HTTPRoute có thể attach Gateway ở namespace khác bằng `parentRefs.namespace`, nếu listener cho phép qua `allowedRoutes`.

**2. HTTPRoute ở namespace app đã được allowedRoutes chấp nhận; có được tham chiếu bất kỳ Service namespace khác không?**  
Không. Cross-namespace backendRef cần ReferenceGrant tại namespace **chứa Service đích**.

**3. Tạo ReferenceGrant trong namespace của HTTPRoute có mở được Service ở namespace khác không?**  
Không. ReferenceGrant phải ở namespace của **resource đích**, không phải namespace nguồn.

**4. `allowedRoutes.namespaces.from: Selector` chọn label trên HTTPRoute hay Namespace?**  
Chọn label trên **Namespace object** chứa HTTPRoute.

**5. Nếu listener không khai báo allowedRoutes.namespaces, một Route namespace khác có mặc định attach được không?**  
Không theo mặc định Same phổ biến của Gateway API.

**6. HTTPRoute có `parentRefs.name=edge` nhưng quên namespace, trong khi Gateway ở namespace khác. Điều gì xảy ra?**  
ParentRef có thể được hiểu trong **namespace của HTTPRoute** nên không tìm đúng Gateway; cần ghi `namespace`.

**7. HTTPRoute `backendRefs.name=web` không có namespace sẽ tìm Service ở đâu?**  
Trong namespace của **HTTPRoute**, không phải namespace Gateway.

**8. `backendRefs.port` của HTTPRoute là Service port hay containerPort?**  
Là **Service port**, ví dụ `Service.spec.ports[].port: 8080`, không phải targetPort 80.

**9. `ResolvedRefs=True` bảo đảm Pod trả HTTP 200 không?**  
Không. Nó chỉ nói references được controller giải quyết; Pods có thể NotReady, network policy chặn hoặc app lỗi.

**10. `Accepted=True` của Route có bảo đảm Gateway đã có external IP không?**  
Không. Xem Gateway `Programmed`, `status.addresses`, listener conditions và connectivity.

**11. `RefNotPermitted` và `NotAllowedByListeners` khác nhau thế nào?**  
RefNotPermitted thường chỉ **reference backend/Secret không được grant**; NotAllowedByListeners thường chỉ **Route không được listener cho attach**.

**12. Vì sao không nên dùng `allowedRoutes.namespaces.from: All` làm mặc định multi-tenant?**  
Nó mở quyền attachment rộng, tăng xung đột hostname/path và rủi ro chia sẻ Gateway ngoài ý muốn.

**13. ReferenceGrant có thể giới hạn đúng tên Service không?**  
Có, dùng `to[].name`. `from` chỉ giới hạn group/kind/namespace, không chọn một HTTPRoute name cụ thể.

**14. Cross-namespace Gateway certificateRefs → Secret có liên quan ReferenceGrant không?**  
Có trong mô hình cho phép cross-namespace refs nếu implementation hỗ trợ. Grant ở namespace Secret và nguồn là kind Gateway trong namespace Gateway.

**15. Có ReferenceGrant rồi thì NetworkPolicy có tự cho Gateway dataplane đi đến Pod backend không?**  
Không. ReferenceGrant không thay network policy, routing hoặc app auth.

**16. Hostname Route `web.other.test` có match listener `*.example.test` không?**  
Không, dù allowedRoutes selector đã chấp nhận namespace.

**17. Gateway API có tự tạo DNS record cho `web.example.test` không?**  
Không. DNS ngoài cluster cần controller/provider/config riêng; trong lab có thể test bằng Host header tới địa chỉ Gateway thật.

**18. Vì sao một parentRef có `Accepted=True` còn parent khác `Accepted=False`?**  
Mỗi parent/listener/controller có các điều kiện attachment, hostname, allowedRoutes và trạng thái độc lập; phải đọc `status.parents[]` tương ứng.

**19. Nếu mới sửa HTTPRoute mà status vẫn chưa đổi, cần xem gì?**  
So sánh `metadata.generation` với `conditions[].observedGeneration`, kiểm tra controller reconciliation và dùng timeout hợp lý.

**20. Muốn chuyển route traffic 90/10 giữa stable và canary thì field nào?**  
Sử dụng `backendRefs[].weight` theo khả năng implementation; đó là phân bổ tương đối, không thay health checks hay quyền backend.

## 20. Checklist vận hành và tài liệu tham khảo

| Kiểm tra | Resource/field/lệnh |
| --- | --- |
| Gateway API có sẵn không? | `kubectl api-resources --api-group=gateway.networking.k8s.io` |
| Controller nào quản lý GatewayClass? | `GatewayClass.spec.controllerName` |
| Gateway có sẵn dataplane? | `Gateway.status.conditions`, `addresses`, `listeners` |
| Listener nào nhận Route? | `Gateway.spec.listeners[].name` và `HTTPRoute.parentRefs[].sectionName` |
| Route namespace có được attach? | `listeners[].allowedRoutes.namespaces` |
| Route kind có được hỗ trợ? | `listeners[].allowedRoutes.kinds` và supportedKinds |
| Hostname có giao nhau? | `listener.hostname` / `HTTPRoute.hostnames` |
| HTTP rule match gì? | `HTTPRoute.rules[].matches` / filters |
| Backend Service nào? | `HTTPRoute.rules[].backendRefs` |
| Service port đúng? | `backendRefs.port` so với `Service.spec.ports[].port` |
| Backend cross-namespace được phép? | `ReferenceGrant` ở namespace **đích** |
| TLS Secret cross-namespace được phép? | ReferenceGrant `Gateway→Secret` nếu được hỗ trợ |
| Route đã được nhận chưa? | `HTTPRoute.status.parents[].conditions[Accepted]` |
| References có hợp lệ không? | `HTTPRoute.status.parents[].conditions[ResolvedRefs]` |
| Dataplane đã lập trình chưa? | `Gateway.status.conditions[Programmed]` |
| Status có cũ không? | `observedGeneration` so với `metadata.generation` |
| Endpoint backend có sẵn sàng không? | `EndpointSlice` ready/serving/terminating và Pod probes |
| Controller có thể liên lạc backend? | CNI/network policy/mesh permissions |
| HTTPS thực sự đúng không? | SNI/Host, certificateRefs, TLS termination/backend TLS |
| Tenant có quyền sửa Namespace label? | Cluster RBAC/admission/ownership review |
| Dọn lab có an toàn không? | Chỉ xóa namespaces riêng của lab, kiểm tra LB/billing |

Tài liệu tham khảo ưu tiên **spec và hướng dẫn chính thức**, cần đối chiếu phiên bản CRDs/controller của cluster:

- [Gateway API — Concepts](https://gateway-api.sigs.k8s.io/concepts/api-overview/) — GatewayClass, Gateway, Routes và backendRefs.
- [Gateway API — HTTP Routing](https://gateway-api.sigs.k8s.io/guides/http-routing/) — listener, parentRefs, matches, rules và hostnames.
- [Gateway API — Cross-Namespace Routing](https://gateway-api.sigs.k8s.io/guides/multiple-ns/) — cách tách namespace Gateway, Route và backend.
- [Gateway API — ReferenceGrant](https://gateway-api.sigs.k8s.io/api-types/referencegrant/) — kiểm soát cross-namespace references.
- [Gateway API — Gateway](https://gateway-api.sigs.k8s.io/api-types/gateway/) — listeners và allowedRoutes.
- [Gateway API — HTTPRoute](https://gateway-api.sigs.k8s.io/api-types/httproute/) — parentRefs, backendRefs và conditions.
- [Gateway API — Implementations](https://gateway-api.sigs.k8s.io/implementations/) — kiểm tra khả năng controller/GatewayClass.
- [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service ports và endpoints.
- [Kubernetes EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend readiness/port.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền tạo/sửa API objects.
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — giới hạn packet, khác ReferenceGrant.

**Kết luận:** để một HTTP request đi từ Gateway đến đúng Pod, Kubernetes cần **GatewayClass/controller**, một **listener** phù hợp protocol/hostname, **HTTPRoute** có `parentRefs` được listener nhận qua `allowedRoutes`, các **backendRefs** giải quyết tới đúng Service port, và các Pods Ready có đường mạng hoạt động. Khi route và backend nằm ở namespace khác nhau, **`ReferenceGrant` tại namespace đích** là sự đồng thuận riêng của chủ backend. Đừng nhầm quyền **attach Route→Gateway** với quyền **reference Route→Service/Secret**, và đừng coi status Accepted là bảo đảm ứng dụng đã phục vụ tốt. Phân tầng quyền, kiểm tra conditions/observedGeneration, thực hành qua môi trường cô lập và giám sát traffic thực tế là nền tảng vận hành Gateway API an toàn trong cluster nhiều nhóm.
