# Vai trò GatewayClass, Gateway và HTTPRoute

## 1. Từ Service nội bộ đến điểm vào HTTP của ứng dụng

Một Deployment `catalog-api` có ba Pod phía sau Service `catalog` kiểu `ClusterIP`. Những Pod khác trong cluster có thể gọi `http://catalog:80` nhờ DNS và Service dataplane. Nhưng ứng dụng còn cần tiếp nhận request từ trình duyệt hoặc hệ thống nằm **ngoài cụm**, ví dụ:

- `https://shop.example.com/catalog` chuyển đến Service `catalog`;
- `https://shop.example.com/checkout` chuyển đến Service `checkout`;
- Cả hai dùng HTTPS, có chính sách hostname, đường dẫn và quyền triển khai tách biệt.

Chỉ tạo Service `ClusterIP` chưa đủ để cung cấp entry point HTTP từ ngoài cluster. Một lựa chọn có cấu trúc là **Kubernetes Gateway API**. API này mô tả cách hạ tầng nhận lưu lượng và cách ứng dụng định tuyến request qua ba loại resource có trách nhiệm rõ ràng:

1. **`GatewayClass`:** lựa chọn **controller/implementation** hiện thực hóa Gateway và chính sách hạ tầng tương ứng.
2. **`Gateway`:** khai báo một **điểm nhận traffic** với listener (giao thức, port, hostname, TLS) và quy tắc cho phép Route đính kèm.
3. **`HTTPRoute`:** khai báo các **quy tắc HTTP** theo hostname, path, header... và chuyển request tới Service backend.

```text
       Nhóm hạ tầng                   Nhóm ứng dụng
  ┌─────────────────────┐      ┌──────────────────────────────┐
  │ GatewayClass        │      │ HTTPRoute catalog           │
  │ chọn controller     │      │ host + path + backendRefs    │
  └──────────┬──────────┘      └──────────────┬───────────────┘
             │                                │ parentRefs
             v                                v
  ┌──────────────────────────────────────────────────────────┐
  │ Gateway                                                  │
  │ listener HTTP/HTTPS + allowedRoutes + TLS                │
  └─────────────────────────┬────────────────────────────────┘
                            │ L7 routing theo HTTPRoute
                            v
                Service catalog (ClusterIP)
                            │
                            v
                  EndpointSlice → Pod
```

Bài thuộc chương **Ingress và Gateway**, mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu chung là nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

### Mục tiêu sau bài học

Bạn sẽ có thể:

1. Đọc đúng phạm vi cluster/namespace và vai trò của `GatewayClass`, `Gateway`, `HTTPRoute`.
2. Giải thích mối liên hệ `controllerName → gatewayClassName → listeners → parentRefs → backendRefs`.
3. Thiết kế routing theo hostname và path, hiểu vì sao HTTPRoute backend tham chiếu **Service port** chứ không phải container port.
4. Phân biệt quyền **attach Route** qua `allowedRoutes` với quyền **tham chiếu tài nguyên chéo namespace** qua `ReferenceGrant`.
5. Nhận biết điều kiện `Accepted`, `Programmed`, `ResolvedRefs` và cách xử lý khi Gateway/Route chưa phục vụ.
6. Phân biệt Gateway API với Ingress truyền thống, Service/NodePort/LoadBalancer và những gì controller triển khai thực tế.
7. Thực hành một Gateway + HTTPRoute tại namespace lab **chỉ khi cluster đã có Gateway API và controller phù hợp**, quan sát status và kiểm tra HTTP từ phía client.

## 2. Gateway API là gì? API object không tự tạo dataplane

Gateway API là một tập **Kubernetes API resources** được định nghĩa thông qua CustomResourceDefinition (CRD). Chúng tạo mô hình khai báo chung cho routing mạng; **controller** phải theo dõi các resource, kiểm tra cấu hình và điều khiển **dataplane thực tế** như proxy, load balancer hoặc thiết bị mạng do implementation quản lý.

Ví dụ một HTTPRoute hợp lệ không tự nhiên sinh ra listener có thể truy cập được nếu:

- Gateway API CRDs chưa được cài vào cluster;
- Không có Gateway controller nào quản lý GatewayClass được chọn;
- GatewayClass chưa được controller chấp nhận;
- Gateway chưa được provision thành công;
- HTTPRoute không được listener cho phép attach;
- Tên Service backend, port, endpoint hoặc security policy sai.

```mermaid
flowchart LR
    GWC["GatewayClass (cluster-scoped)"] -->|controllerName| CTRL["Gateway controller"]
    G["Gateway (namespaced)"] -->|gatewayClassName| GWC
    R["HTTPRoute (namespaced)"] -->|parentRefs| G
    CTRL -->|Reconcile| DP["Dataplane: proxy / LB / CNI"]
    R -->|backendRefs| S["Service (ClusterIP)"]
    S --> EP["EndpointSlice / Pod"]
    C["HTTP client"] --> DP
    DP --> S
```

### 2.1. Ba lớp trách nhiệm và phạm vi

| Resource | Phạm vi | Ai thường quản lý? | Câu hỏi nó trả lời |
| --- | --- | --- | --- |
| **GatewayClass** | **Toàn cluster** | Quản trị hạ tầng / platform team | “Controller và kiểu hạ tầng nào hiện thực hóa Gateway?” |
| **Gateway** | **Một namespace** | Platform hoặc nhóm sở hữu entry point | “Traffic vào ở hostname/port/protocol nào, TLS thế nào và Route nào được attach?” |
| **HTTPRoute** | **Một namespace** | Nhóm ứng dụng / API owner | “Request HTTP nào khớp rule và đi tới Service backend nào?” |
| **Service** | Một namespace | Nhóm ứng dụng | “Backend Pod nào phục vụ qua cổng logic nào?” |
| **ReferenceGrant** | Namespace **đích được tham chiếu** | Chủ sở hữu namespace đích | “Route từ namespace khác được phép tham chiếu resource cụ thể nào?” |

Đây là **mô hình phân chia trách nhiệm**, không phải bảo đảm rằng mọi cluster đều giao đúng role cho các nhóm như trên. RBAC và admission policy thực tế mới quyết định ai được đọc/sửa những object đó.

### 2.2. Khác biệt với Ingress

Resource `Ingress` truyền thống cung cấp HTTP/HTTPS routing nhưng nhiều khả năng nâng cao từng được biểu diễn bằng **annotation riêng của từng controller**. Gateway API diễn đạt rõ hơn sự tách biệt giữa **hạ tầng**, **listener**, **chính sách Route**, **backend references** và **trạng thái chấp nhận**.

| Khía cạnh | Ingress truyền thống | Gateway API |
| --- | --- | --- |
| Lựa chọn implementation | `IngressClass` / controller | `GatewayClass` với `controllerName` |
| Định nghĩa điểm vào | Chủ yếu trong Ingress và controller config | `Gateway` với nhiều listener |
| Quy tắc HTTP | `Ingress.spec.rules` | `HTTPRoute` với `parentRefs`, `matches`, `filters`, `backendRefs` |
| Phân quyền giữa hạ tầng và app | Ít tách lớp trong cùng resource | Có thể tách Gateway khỏi HTTPRoute bằng namespace và `allowedRoutes` |
| Theo dõi nhận cấu hình | Controller/event/status tùy implementation | Nhiều `status.conditions` theo từng resource/parent |
| Tính năng mở rộng | Thường dùng annotation riêng | Có mô hình Route/filter/policy chuẩn, nhưng mức hỗ trợ vẫn tùy controller |

**Không đồng nghĩa mọi Ingress sẽ tự chuyển sang Gateway API**. Một cluster có thể dùng cả hai cơ chế. Khi migration, cần review host/path/TLS, annotation cũ, behavior của controller, quyền truy cập, khả năng rollback và cách chuyển DNS/traffic.

## 3. GatewayClass: chọn implementation, không phải một điểm nhận traffic

`GatewayClass` là tài nguyên **cluster-scoped** mô tả một loại Gateway mà một controller có thể hiện thực hóa. Trường quan trọng nhất là `spec.controllerName`, định danh controller chịu trách nhiệm cho những Gateway dùng class đó.

Ví dụ **chỉ để đọc cấu trúc, không áp dụng lên cluster**:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: illustrative-gateway-class
spec:
  controllerName: gateway.example.invalid/illustrative-controller
```

`gateway.example.invalid/illustrative-controller` là **tên giả để minh họa**, không có controller thật. Tạo GatewayClass với chuỗi tùy ý **không khiến Kubernetes tự cài controller**. Trong cluster được vận hành thực tế, controllerName phải là định danh mà controller đã cài thực sự nhận.

### 3.1. GatewayClass dùng khi nào?

Một tổ chức có thể có nhiều GatewayClass:

- Class sử dụng load balancer của cloud có thể có địa chỉ ngoài cluster.
- Class sử dụng proxy trong cluster hoặc giải pháp eBPF có cách cấp địa chỉ khác.
- Class phục vụ môi trường nội bộ có policy khác với class phục vụ public API.
- Các controller khác nhau có tập **Gateway API features** và behavior riêng.

Tên các class, `controllerName`, cách cấu hình, địa chỉ được cấp và chi phí phụ thuộc implementation. **Không có GatewayClass mặc định mang tên `nginx` hoặc `istio` trên mọi cluster**.

### 3.2. Kiểm tra GatewayClass có được chấp nhận không

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT describe gatewayclass LAB_GATEWAYCLASS
kubectl --context LAB_CONTEXT get gatewayclass LAB_GATEWAYCLASS -o yaml
```

Thay `LAB_CONTEXT` và `LAB_GATEWAYCLASS` bằng context/class thật đã kiểm tra. Quan sát:

- `spec.controllerName` có khớp controller đã cài không?
- `status.conditions` có `type: Accepted` và `status: "True"` không?
- Có `reason` hoặc `message` chỉ ra class bị từ chối, thiếu cấu hình hay controller chưa xử lý không?
- Nếu có `parametersRef`, đó là cấu hình riêng của controller hay đã có resource tương ứng?

Trường `GatewayClass.status.conditions` là tín hiệu quan trọng, nhưng **Accepted=True không chứng minh một Gateway cụ thể đã mở port hoặc có địa chỉ reachable**. Phải kiểm tra Gateway và thử lưu lượng thực.

### 3.3. `parametersRef` và tính phụ thuộc implementation

Một số GatewayClass có `parametersRef` trỏ tới tài nguyên cấu hình hạ tầng, ví dụ policy riêng của controller. Đây là **extension point** theo triển khai, không phải bộ tham số giống nhau cho mọi controller. Không sao chép `parametersRef` giữa các hệ thống hoặc giả định cùng giá trị sẽ cấp cùng loại load balancer.

**Vận hành an toàn:** thay GatewayClass có thể ảnh hưởng nhiều Gateway trên cluster; chỉ nhóm có thẩm quyền nên quản lý. Bài lab phía dưới **chỉ tham chiếu một GatewayClass đã có**, không tạo/sửa/xóa GatewayClass.

## 4. Gateway: điểm vào và các listener được quản lý

`Gateway` là resource có namespace, tham chiếu một GatewayClass và khai báo **listener** để tiếp nhận traffic. Một listener xác định protocol, port và có thể hostname, TLS và chính sách Route attachment.

Ví dụ:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: shop-gateway
  namespace: edge
spec:
  gatewayClassName: EXISTING_GATEWAY_CLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: shop.example.test
      allowedRoutes:
        namespaces:
          from: Same
```

Đây là **manifest minh họa**, chỉ hợp lệ để triển khai sau khi thay `EXISTING_GATEWAY_CLASS` bằng class thực sự có controller quản lý. `shop.example.test` là hostname thử nghiệm, **không được DNS công khai tự động trỏ tới Gateway**.

### 4.1. Các trường có ý nghĩa

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `metadata.namespace/name` | Danh tính Gateway | HTTPRoute có thể tham chiếu theo tên và namespace |
| `spec.gatewayClassName` | Chọn GatewayClass | Không phải `controllerName` trực tiếp |
| `spec.listeners[].name` | Tên listener, ví dụ `http`/`https` | HTTPRoute có thể dùng `parentRefs[].sectionName` để chọn đúng listener |
| `protocol` | `HTTP`, `HTTPS` hoặc các protocol được API/controller hỗ trợ | HTTPRoute phù hợp HTTP/HTTPS listener |
| `port` | Port mà Gateway listener nhận traffic | Khác Service port của backend |
| `hostname` | Hostname mà listener áp dụng | Có quan hệ giao nhau với `HTTPRoute.hostnames` |
| `tls` | Cách thiết lập TLS khi protocol yêu cầu/hỗ trợ | CertificateRefs phải được cấp và bảo vệ đúng |
| `allowedRoutes` | Loại Route và namespace nào được phép attach | Không tự cấp quyền backend cross-namespace |
| `status.addresses` | Địa chỉ được controller công bố nếu có | Không phải bảo đảm truy cập được từ mọi mạng |
| `status.listeners/conditions` | Trạng thái listener và tổng Gateway | Dùng khi debug attachment/provisioning |

Trong hệ thống có nhiều tên miền, một Gateway có thể có nhiều listener. Tuy nhiên, số lượng, giao thức, chia sẻ địa chỉ/port và khả năng hỗ trợ TLS phụ thuộc implementation. Đừng mặc định controller chấp nhận mọi cách kết hợp listener.

### 4.2. HTTP và HTTPS listener

Một Gateway có thể khai báo HTTPS listener với TLS termination:

```yaml
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    hostname: shop.example.test
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: shop-tls
    allowedRoutes:
      namespaces:
        from: Same
```

Đây là **đoạn `Gateway.spec`** để giải thích, không phải manifest đầy đủ. Secret `shop-tls` phải chứa chứng chỉ/khóa hợp lệ cho hostname và được đặt đúng phạm vi namespace (trong ví dụ là namespace Gateway `edge`). Tham chiếu Secret chéo namespace phải tuân thủ quy tắc ReferenceGrant khi được implementation hỗ trợ. Không tạo Secret TLS giả rồi dùng cho production và không ghi private key vào repo.

**TLS termination ở Gateway khác với TLS từ Gateway tới backend**: nếu Gateway nhận HTTPS rồi gọi Service backend bằng HTTP, mã hóa chỉ áp dụng từ client tới Gateway. Nếu yêu cầu bảo vệ đoạn nội bộ, phải thiết kế backend TLS/mTLS và các policy/capability tương ứng của implementation, không chỉ thêm `protocol: HTTPS`.

### 4.3. Gateway không mặc định là Internet-facing

Controller có thể tạo LoadBalancer, Service/Proxy nội bộ hoặc liên kết với gateway hạ tầng đã có. `Gateway.status.addresses` có thể chứa IP, hostname hoặc chưa có địa chỉ nếu chưa provision. Một Gateway có listener port 80 **không có nghĩa DNS bên ngoài đã được cấu hình**, cũng không bảo đảm port đó mở từ máy của bạn.

**Đặc biệt trên cloud:** tạo Gateway ở class có thể khiến controller provision tài nguyên có chi phí hoặc public exposure. Phải kiểm tra chính sách GatewayClass/controller và scope lab trước khi áp dụng manifest.

## 5. HTTPRoute: gắn vào Gateway, khớp request và chọn backend

`HTTPRoute` là tài nguyên có namespace khai báo **routing HTTP**. Nó không tự tạo listener, cũng không thay thế Service.

Một ví dụ Route:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-route
  namespace: edge
spec:
  parentRefs:
    - name: shop-gateway
      sectionName: http
  hostnames:
    - shop.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /catalog
      backendRefs:
        - name: catalog
          port: 80
```

Điều kiện để routing hoạt động trong ví dụ: listener `http` của Gateway `shop-gateway` đã được controller lập trình; Route được phép attach; hostname giao nhau; backend Service `catalog` tồn tại trong namespace `edge`, có **Service port 80** và endpoint Ready.

### 5.1. `parentRefs`: Route xin attach vào đâu?

`spec.parentRefs` chỉ nơi mà HTTPRoute muốn được áp dụng. Với Gateway cùng namespace, `name` có thể đủ; `sectionName` có thể chỉ rõ listener:

```yaml
parentRefs:
  - name: shop-gateway
    sectionName: http
```

Khi HTTPRoute nằm **khác namespace** với Gateway, thêm `namespace` của Gateway:

```yaml
parentRefs:
  - name: shared-gateway
    namespace: edge
    sectionName: https
```

**Thêm parentRef không bảo đảm Gateway chấp nhận Route.** Listener còn có `allowedRoutes` và các quy tắc gắn namespace, kind, hostname; controller phải đánh giá tất cả điều kiện.

Một HTTPRoute có thể tham chiếu nhiều parent/listener nếu phù hợp, nhưng mỗi parent có thể cho kết quả `status.parents[]` khác nhau. Khi debug, xem đúng parent có `controllerName`/conditions, không chỉ nhìn HTTPRoute tồn tại.

### 5.2. `hostnames`: khớp với Host/authority và listener hostname

Ví dụ listener `shop.example.test` và HTTPRoute có `hostnames: [shop.example.test]`. Client phải gửi request với **Host header** (HTTP/1.1) hoặc authority tương ứng khớp cấu hình. Gọi trực tiếp IP Gateway mà không đặt Host phù hợp có thể nhận 404 hoặc response mặc định từ proxy, dù các resource đều đúng.

Với HTTPS, còn có TLS SNI, chứng chỉ và hostname khớp; **Host header đúng nhưng TLS SNI sai** vẫn có thể lỗi hoặc chọn listener/chứng chỉ khác. Không dùng `curl -k` để che lỗi certificate trong hệ thống thật.

### 5.3. `rules.matches`: hostname không phải điều kiện duy nhất

HTTPRoute hỗ trợ các dạng match HTTP theo khả năng API/controller, gồm:

- **Path:** `Exact` hoặc `PathPrefix`; `RegularExpression` có mức hỗ trợ riêng theo implementation.
- **Header:** ví dụ match header theo tên/giá trị.
- **Query parameter:** match tham số query khi API/controller hỗ trợ.
- **Method:** giới hạn HTTP method trong các phiên bản/tính năng tương ứng.

Ví dụ điều phối theo path:

```yaml
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /api/catalog
    backendRefs:
      - name: catalog-api
        port: 80
  - matches:
      - path:
          type: PathPrefix
          value: /api/checkout
    backendRefs:
      - name: checkout-api
        port: 80
```

Đây là đoạn `HTTPRoute.spec`, không phải một resource đầy đủ. Với `PathPrefix`, semantics dựa trên path elements, không đơn giản là phép so tiền tố ký tự vô điều kiện; cần kiểm tra path thực và quy tắc ưu tiên của Gateway API. Nếu nhiều Route/rule cùng match, không dựa vào thứ tự file YAML để đoán backend: áp dụng các quy tắc precedence/tie-break của API và controller.

### 5.4. `backendRefs` trỏ tới **Service port**, không phải container port

Ví dụ luồng:

```text
HTTP client
  |
  | http://shop.example.test/catalog      (Gateway listener port 80)
  v
HTTPRoute catalog-route
  |
  | backendRefs: name=catalog, port=80
  v
Service catalog: port=80, targetPort=http
  |
  | named containerPort http=8080
  v
Pod catalog: PodIP:8080
```

Trong `HTTPRoute.backendRefs[].port`, `80` là **Service port**. Đây là lỗi cấu hình rất hay gặp: app listen port 8080 nên người vận hành viết `backendRefs.port: 8080`, nhưng Service chỉ có `port: 80`. Khi đó HTTPRoute có thể `ResolvedRefs=False` do backend ref không hợp lệ, hoặc request không được chuyển tiếp như mong đợi. Hãy đối chiếu cả **ba cổng**: listener, Service port, Pod targetPort.

### 5.5. Backend weights và filters

HTTPRoute có thể phân phối traffic giữa nhiều backend:

```yaml
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /api
    backendRefs:
      - name: api-v1
        port: 80
        weight: 90
      - name: api-v2
        port: 80
        weight: 10
```

Đây là cấu hình **trọng số tương đối** để chọn backend, thường phục vụ canary. Nó không bảo đảm cứ 100 HTTP request thì chính xác 90 request vào v1, 10 request vào v2 trong mọi điều kiện, đặc biệt với số mẫu ít hoặc hành vi kết nối/proxy.

Các `filters` có thể thực hiện redirect, rewrite hoặc thao tác header, ví dụ:

```yaml
filters:
  - type: RequestRedirect
    requestRedirect:
      scheme: https
      statusCode: 301
```

Đây là đoạn minh họa filter, **không phải lab áp dụng**. Nếu redirect HTTP→HTTPS, phải có HTTPS listener, DNS và TLS certificate đúng trước khi bật. Một số filter/extension nằm ngoài bộ tính năng lõi; **kiểm tra mức hỗ trợ của controller** và điều kiện status thay vì nghĩ bất kỳ manifest được API server chấp nhận đều có hiệu lực trên dataplane.

## 6. Ai được gắn Route? `allowedRoutes` và giới hạn namespace

Phân quyền Gateway API có một điểm tinh tế: **HTTPRoute tạo trong namespace nào cũng không tự động được attach vào mọi Gateway**. Listener của Gateway quyết định tập Route được phép thông qua `allowedRoutes`.

### 6.1. Chỉ Route cùng namespace

```yaml
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      kinds:
        - kind: HTTPRoute
      namespaces:
        from: Same
```

Với cấu hình này, chỉ các Route thuộc **cùng namespace với Gateway** có thể attach theo điều kiện loại Route. Đây là lựa chọn tốt cho lab hoặc khi một nhóm quản lý cả Gateway lẫn HTTPRoute.

### 6.2. Cho Route từ nhiều namespace

Nếu platform team dùng một shared Gateway trong namespace `edge` để nhiều team namespace tự khai báo route, có thể cân nhắc:

```yaml
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    hostname: "*.example.test"
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: wildcard-example-test-tls
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            gateway-access: approved
```

Đây là **trích đoạn minh họa**, chưa có Secret/certificate thật và không nên deploy trực tiếp. Cấu hình chọn các namespace có label `gateway-access=approved`, nên quyền **sửa namespace labels** cũng trở thành một quyền quan trọng. Với `from: All`, phạm vi mở rộng hơn nữa: các HTTPRoute ở mọi namespace có thể được xét attach nếu các điều kiện khác phù hợp. Chỉ dùng khi có chính sách quản trị rõ.

**Điều kiện độc lập:** HTTPRoute cross-namespace phải có `parentRefs[].namespace` đúng Gateway namespace, và Gateway listener phải cho phép Route namespace đó. Chỉ thêm parentRef không vượt qua allowedRoutes.

### 6.3. Các lớp kiểm soát cần kết hợp

| Lớp kiểm soát | Nó giới hạn điều gì? | Nó **không** tự giới hạn điều gì? |
| --- | --- | --- |
| `allowedRoutes` | Namespace/kind Route được attach vào listener | Quyền truy cập nội dung backend Service hoặc Secret cross-namespace |
| RBAC API | Ai được tạo/sửa Gateway, Route, Namespace, Service | Traffic HTTP có được xác thực không |
| `ReferenceGrant` | Tham chiếu đối tượng giữa namespace theo phạm vi cho phép | Quyền attach Route vào listener hoặc auth của client |
| NetworkPolicy | Luồng ingress/egress giữa Pod nếu CNI thực thi | Quyền tạo HTTPRoute/Gateway |
| TLS + ứng dụng auth | Mã hóa và xác thực theo thiết kế | Scheduler, selector hoặc độ sẵn sàng Service |

Tách trách nhiệm bằng namespace rất hữu ích, nhưng **không tạo ra bảo mật tự động**. Một người có quyền sửa Route trên shared Gateway có thể thay path/hostname/backend trong phạm vi họ được cho phép; platform team cần giám sát xung đột, namespace selection, route ownership và chính sách admission.

## 7. `ReferenceGrant`: quyền tham chiếu resource ở namespace khác

Mặc định, `backendRefs` trong HTTPRoute thường tham chiếu một **Service cùng namespace**. Nếu Route ở namespace `frontend` muốn gửi traffic tới Service `catalog` thuộc namespace `backend`, việc chỉ ghi `namespace: backend` vào backendRef **chưa đủ**.

Ví dụ Route ở `frontend`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-from-frontend
  namespace: frontend
spec:
  parentRefs:
    - name: shared-gateway
      namespace: edge
  hostnames:
    - shop.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /catalog
      backendRefs:
        - name: catalog
          namespace: backend
          port: 80
```

Để cho phép HTTPRoute `frontend/catalog-from-frontend` tham chiếu Service `backend/catalog`, **chủ sở hữu namespace đích `backend`** có thể tạo ReferenceGrant tương ứng. Đoạn minh họa (kiểm tra API version được cluster cài trước khi áp dụng):

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-frontend-catalog
  namespace: backend
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: frontend
  to:
    - group: ""
      kind: Service
      name: catalog
```

**Chú ý version:** `ReferenceGrant` có thể được phục vụ bằng API version khác nhau theo release Gateway API/CRDs mà cluster sử dụng. Ví dụ này minh họa cấu trúc `from/to`, **không phải yêu cầu cài thủ công một CRD hoặc giả định `v1beta1` chắc chắn có sẵn**. Kiểm tra:

```bash
kubectl --context LAB_CONTEXT api-resources --api-group=gateway.networking.k8s.io
kubectl --context LAB_CONTEXT explain referencegrant --api-version=gateway.networking.k8s.io/v1beta1
```

Nếu version không tồn tại, dùng API version được cluster/controller công bố sau khi xác minh tài liệu của implementation; **không đổi CRDs toàn cluster chỉ để thực hành**.

### 7.1. Phân biệt ReferenceGrant và allowedRoutes

Hai luồng ủy quyền là **hai quyết định khác nhau**:

1. **HTTPRoute → Gateway listener:** quyết định bởi `allowedRoutes` của Gateway. Với Route ở namespace khác, không cần ReferenceGrant chỉ để đặt `parentRefs` tới Gateway; Gateway owner kiểm soát attachment.
2. **HTTPRoute → Service backend khác namespace:** quyết định bởi `ReferenceGrant` trong **namespace của Service đích**.

Nếu Route không được listener chấp nhận, thêm ReferenceGrant cho backend **không giải quyết được attachment**. Nếu Route đã attach nhưng `ResolvedRefs=False` do backend cross-namespace chưa được cho phép, mở `allowedRoutes` thêm lần nữa **cũng không giải quyết được**.

### 7.2. Cross-namespace TLS Secret

Tương tự, khi một Gateway muốn tham chiếu Secret chứng chỉ nằm ở namespace khác, controller phải áp dụng quy tắc reference và cho phép phù hợp, thường cần ReferenceGrant do chủ sở hữu namespace đích quản lý. Đừng chuyển quyền đọc mọi Secret giữa namespace hoặc cấp wildcard cho controller một cách tùy tiện chỉ để gắn HTTPS listener.

**Lab trong bài chọn Gateway, HTTPRoute, Service và Secret (nếu có) cùng namespace**, tránh quyền cross-namespace không cần thiết. Phần ReferenceGrant chỉ để hiểu khi thiết kế shared Gateway thực tế.

## 8. Trạng thái và điều kiện: object đã tồn tại chưa chắc đã phục vụ

Với Gateway API, trường `status.conditions` không phải chi tiết trang trí: nó cho biết controller đã **nhìn thấy, chấp nhận, giải quyết tham chiếu và triển khai cấu hình** đến đâu.

### 8.1. Các condition cần đọc

| Tài nguyên | Condition / trạng thái cần xem | Hướng diễn giải |
| --- | --- | --- |
| GatewayClass | `Accepted` | Controller có chấp nhận class không? |
| Gateway | `Accepted`, `Programmed`, `status.addresses` | Cấu hình Gateway đã được chấp nhận và dataplane được lập trình/địa chỉ có được cấp không? |
| Gateway listener | `Accepted`, `Programmed`, `ResolvedRefs`, `Conflicted` nếu có | Listener có hợp lệ, được triển khai, tham chiếu đúng và không xung đột không? |
| HTTPRoute | `status.parents[].conditions` như `Accepted`, `ResolvedRefs` | Route có được parent/listener cho attach và có backend/filters hợp lệ không? |
| Service + EndpointSlice | Selector, port, backend Ready | Đường vào Gateway đúng vẫn có thể fail nếu không còn Pod phục vụ |

**Đọc condition cùng `reason`, `message`, `observedGeneration` và thời điểm cập nhật.** Controller xử lý bất đồng bộ; một status của generation cũ không đủ chứng minh cấu hình mới vừa được áp dụng thành công.

### 8.2. Một số chuỗi nguyên nhân thường gặp

| Triệu chứng | Nơi nên nhìn đầu tiên | Khả năng nguyên nhân |
| --- | --- | --- |
| `kubectl get gatewayclass` trả `No resources found` | Controller/cluster setup | Chưa cài Gateway API/controller/class phù hợp |
| `error: the server doesn't have a resource type "gateway"` | Gateway API CRDs | API resource chưa được cài/không được phục vụ |
| GatewayClass `Accepted=False` | GatewayClass condition | Controller từ chối class, cấu hình/parametersRef thiếu |
| Gateway `Programmed=False` hoặc không có address | Gateway status, implementation | Chưa provision dataplane, thiếu quyền, hạ tầng hoặc không hỗ trợ |
| HTTPRoute `Accepted=False` | `status.parents[]` và Gateway listener | Sai parentRef, `allowedRoutes`, hostname, protocol hoặc sectionName |
| HTTPRoute `ResolvedRefs=False` | backendRefs/filter/secret reference | Không thấy Service/port, cross-namespace thiếu ReferenceGrant, ref sai |
| Gateway/HTTPRoute đều Accepted nhưng client lỗi | DNS/TLS/Gateway address/backend | Route status không chứng minh public DNS/network/Service Pod khỏe |
| Route được chấp nhận nhưng backend không Ready | Service, EndpointSlice, Pod | Sai selector, readiness, rollout, port hoặc policy |

Các condition cụ thể, tên reason và độ đầy đủ status có thể khác theo Gateway API version và implementation. Nếu resource không có condition kỳ vọng, **không tự suy rằng nó True**.

### 8.3. Các lệnh kiểm tra

```bash
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get gateways -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab describe gateway echo-gateway
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab describe httproute echo-route
kubectl --context LAB_CONTEXT -n gwapi-lab get httproute echo-route -o yaml
```

Chỉ dùng những lệnh này sau khi đã xác nhận context và tạo tài nguyên lab. `describe`/`get` đều chỉ đọc, nhưng mô tả Gateway có thể chứa hostname và thông tin topology nội bộ; tuân thủ quy trình chia sẻ log của tổ chức.

## 9. Lab: GatewayClass có sẵn → Gateway → HTTPRoute → Service

### 9.1. Điều kiện bắt buộc và giới hạn an toàn

**Lab không tự cài Gateway API CRDs, không tự cài Gateway controller và không tạo GatewayClass.** Bạn cần một **cluster thử nghiệm riêng** (chẳng hạn kind/minikube đã cài controller Gateway API phù hợp) và một **GatewayClass đã được Accepted**, có khả năng phục vụ HTTP listener.

Nếu cluster chưa có CRDs/class/controller, **dừng ở phần đọc kiến trúc và runbook**. Không sử dụng GatewayClass từ môi trường production để thử. Trên cloud, một controller có thể tạo LoadBalancer **có chi phí hoặc được public** ngay khi Gateway được tạo; chỉ áp dụng khi môi trường lab và loại hạ tầng provision đã được phê duyệt.

Thử nghiệm dùng HTTP và hostname `echo.lab.example.test` chỉ chứa dữ liệu giả/không nhạy cảm. **Không tạo hoặc sửa chứng chỉ thật, không mở traffic production và không chạm CNI/Node**.

Các lệnh dùng `LAB_CONTEXT`, `LAB_GATEWAYCLASS`, `GATEWAY_IP` là placeholder. Thay bằng giá trị thật **sau khi xác minh**.

### 9.2. Preflight: API có tồn tại, controller/class có sẵn?

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT api-resources --api-group=gateway.networking.k8s.io
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT describe gatewayclass LAB_GATEWAYCLASS
kubectl --context LAB_CONTEXT get namespace gwapi-lab
```

Yêu cầu tối thiểu:

1. `api-resources` liệt kê `gatewayclasses`, `gateways`, `httproutes` tại version phù hợp.
2. GatewayClass sẽ dùng có `Accepted=True`, được controller thực sự quản lý và hỗ trợ HTTPRoute/HTTP listener.
3. Biết controller provision gì (proxy/Service/LoadBalancer), có làm phát sinh phí/public address hay không.
4. Namespace `gwapi-lab` **chưa được sở hữu bởi người khác**. Nếu đã tồn tại với tài nguyên chung, chọn tên mới và thay đồng bộ trong mọi manifest/lệnh.
5. Có quyền tạo namespace, Deployment, Service, Pod, Gateway, HTTPRoute và quyền đọc status; không cần quyền sửa GatewayClass hay CRD.

`NotFound` của namespace là bình thường nếu lab chưa tạo. Nếu `get gatewayclasses` bị `Forbidden`, xin quyền **đọc hoặc xác nhận của quản trị viên**; không cấp `cluster-admin` chỉ để thực hành.

### 9.3. Manifest backend và Gateway/HTTPRoute

Lưu nội dung sau thành `gateway-api-lab.yaml`. **Trước khi apply, thay chính xác `REPLACE_WITH_LAB_GATEWAYCLASS` bằng GatewayClass hợp lệ trong cluster lab**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gwapi-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo-web
  namespace: gwapi-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: echo-web
  template:
    metadata:
      labels:
        app: echo-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        fsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'gateway-api-ok pod=%s\n' "$POD_NAME" > /www/index.html
              exec httpd -f -p 0.0.0.0:8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: web-content
              mountPath: /www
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
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: web-content
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: echo-web
  namespace: gwapi-lab
spec:
  type: ClusterIP
  selector:
    app: echo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: echo-client
  namespace: gwapi-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: echo-gateway
  namespace: gwapi-lab
spec:
  gatewayClassName: REPLACE_WITH_LAB_GATEWAYCLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: echo.lab.example.test
      allowedRoutes:
        kinds:
          - kind: HTTPRoute
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: echo-route
  namespace: gwapi-lab
spec:
  parentRefs:
    - name: echo-gateway
      sectionName: http
  hostnames:
    - echo.lab.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: echo-web
          port: 80
```

**Đối chiếu các thành phần:**

- `Gateway.spec.gatewayClassName` trỏ đến **class có sẵn**, không phải tên controller tùy ý.
- Listener Gateway nhận **HTTP port 80**, chấp nhận HTTPRoute **cùng namespace**, yêu cầu hostname `echo.lab.example.test`.
- `HTTPRoute.parentRefs` gắn vào **đúng listener `http`**, `hostnames` khớp hostname listener, `PathPrefix /` khớp mọi đường dẫn bắt đầu từ root theo semantics API.
- `backendRefs.port: 80` trỏ đến **Service port 80**; Service `targetPort: http` trỏ tới **named containerPort 8080**. Không đặt backendRefs port 8080 chỉ vì container listen 8080.
- Hai Pod backend dùng `emptyDir` cho file trả lời, chạy non-root với Pod Security `restricted`, không mount API token, không dùng privileged/hostNetwork/hostPath.
- Pod client phục vụ thử Service nội bộ; Gateway address có thể **không truy cập được từ Pod client** tùy topology controller. Đường Gateway sẽ được thử riêng nếu có address reachable.

### 9.4. Apply và kiểm tra backend trước

Sau khi đã thay GatewayClass placeholder:

```bash
kubectl --context LAB_CONTEXT apply -f gateway-api-lab.yaml
kubectl --context LAB_CONTEXT -n gwapi-lab \
  rollout status deployment/echo-web --timeout=180s
kubectl --context LAB_CONTEXT -n gwapi-lab \
  wait --for=condition=Ready pod/echo-client --timeout=120s
kubectl --context LAB_CONTEXT -n gwapi-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get endpointslices \
  -l kubernetes.io/service-name=echo-web
```

Trước khi kiểm tra routing HTTP tại Gateway, chứng minh Service backend hoạt động:

```bash
kubectl --context LAB_CONTEXT -n gwapi-lab exec pod/echo-client -c client \
  -- wget -q -T 3 -O - http://echo-web:80/
```

Kỳ vọng:

```text
gateway-api-ok pod=echo-web-...
```

Nếu bước này thất bại, **đừng kết luận Gateway lỗi**: kiểm tra Pod readiness, Service port/targetPort, EndpointSlice, server bind và image.

### 9.5. Đọc GatewayClass, Gateway, HTTPRoute và conditions

```bash
kubectl --context LAB_CONTEXT get gatewayclass LAB_GATEWAYCLASS -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab describe gateway echo-gateway
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab describe httproute echo-route
kubectl --context LAB_CONTEXT -n gwapi-lab get httproute echo-route -o yaml
```

Kỳ vọng theo controller đã cấu hình:

- GatewayClass đã **Accepted**.
- Gateway listener `http` được chấp nhận; Gateway có `Accepted=True`, và `Programmed=True` khi dataplane được controller lập trình thành công.
- HTTPRoute trong `status.parents[]` có `Accepted=True`, `ResolvedRefs=True` cho parent `echo-gateway`.
- `Gateway.status.addresses` có thể có IP/hostname, **hoặc trống** nếu controller không cấp trực tiếp địa chỉ ở đây.

**Trạng thái có thể hội tụ bất đồng bộ.** Nếu status không đạt, xem `reason/message` và `observedGeneration`. Không chạy thử HTTP từ ngoài khi Gateway chưa Programmed hoặc chưa biết địa chỉ có thể truy cập.

### 9.6. Kiểm tra HTTPRoute từ client thật

Vì `echo.lab.example.test` là tên thử nghiệm, DNS công cộng **không tự trỏ** đến Gateway. Nếu `Gateway.status.addresses` công bố **địa chỉ IPv4 reachable từ máy lab**, bạn có thể dùng:

```bash
curl --resolve echo.lab.example.test:80:GATEWAY_IP \
  -i http://echo.lab.example.test/
```

Thay `GATEWAY_IP` bằng địa chỉ được controller cung cấp. `curl --resolve` buộc tên host trong URL giải quyết tới IP đã cho **trong lệnh kiểm thử**, đồng thời giữ HTTP Host header đúng. Nếu `status.addresses` trả **hostname** thay vì IP và hostname ấy truy cập được, có thể dùng:

```bash
curl -i -H 'Host: echo.lab.example.test' \
  http://GATEWAY_HOSTNAME/
```

Thay `GATEWAY_HOSTNAME` bằng hostname của Gateway được xác minh; lệnh này chỉ minh họa HTTP, không áp dụng cho TLS validation của HTTPS. Nếu máy lab không có `curl`, bạn có thể dùng công cụ HTTP khác có thể set Host header, nhưng vẫn phải **truy cập đúng địa chỉ Gateway frontend**, không phải ClusterIP của backend.

Kỳ vọng nhận HTTP 200 và nội dung:

```text
gateway-api-ok pod=echo-web-...
```

Nếu Gateway chỉ có địa chỉ **nội bộ không reachable từ máy lab**, đừng mở firewall, đổi GatewayClass, tạo public LoadBalancer hoặc dùng privileged để làm phép thử thành công. Hãy kiểm tra từ **Pod client có đường tới địa chỉ Gateway** nếu được phép, ví dụ với Gateway IPv4 nội bộ:

```bash
kubectl --context LAB_CONTEXT -n gwapi-lab exec pod/echo-client -c client \
  -- wget -q -T 3 -O - \
  --header='Host: echo.lab.example.test' http://GATEWAY_IP/
```

Lưu ý BusyBox `wget` và quyền mạng phải hỗ trợ; nếu không có địa chỉ frontend reachable, **ghi nhận giới hạn lab, chỉ xác minh controller status và backend Service**. Cách truy cập qua port-forward tới proxy/Service của Gateway là **implementation-specific**, không thể suy một tên Service chung cho mọi Gateway controller.

### 9.7. Đối chứng Host header và path

Để thấy vai trò `HTTPRoute.hostnames`, gọi Gateway với **Host header khác**:

```bash
curl -i -H 'Host: wrong.lab.example.test' http://GATEWAY_IP/
```

Kỳ vọng không được xử lý bởi Route `echo-route` đã khai báo. Mã HTTP cụ thể (ví dụ 404 hay phản hồi default) phụ thuộc controller; nếu Gateway có route khác gắn cùng địa chỉ/listener, kết quả có thể từ route khác, nên thử trên môi trường lab cô lập.

Thử đường dẫn `/sample` vẫn có thể khớp vì Route dùng `PathPrefix: /`:

```bash
curl --resolve echo.lab.example.test:80:GATEWAY_IP \
  -i http://echo.lab.example.test/sample
```

**Cảnh báo kết quả:** BusyBox `httpd` trong backend thử nghiệm trả file dựa trên đường dẫn URL; vì chỉ có `/www/index.html`, gọi `/sample` có thể trả **404 từ backend** dù HTTPRoute đã match và chuyển tiếp đúng. Muốn chứng minh route path matching bằng HTTP 200, hãy dùng đường dẫn `/` trong lab; nếu cần path khác, phải cấu hình backend hỗ trợ path đó hoặc filter rewrite phù hợp được controller hỗ trợ.

### 9.8. Tình huống lỗi và khôi phục (chỉ đọc trên cluster lab)

Trong `gwapi-lab`, các tình huống sau có thể kiểm tra **không cần sửa hạ tầng cluster**:

| Nếu bạn quan sát... | Kiểm tra trong lab |
| --- | --- |
| HTTPRoute `Accepted=False` | `parentRefs.name/sectionName`, `allowedRoutes`, listener hostname, `status.parents[].message` |
| HTTPRoute `ResolvedRefs=False` | `backendRefs.name`, **Service port 80**, namespace hoặc ReferenceGrant nếu có |
| Gateway `Programmed=False` | GatewayClass Accepted, listener status, controller/provisioning; không sửa CRD |
| HTTP trả response không mong muốn theo host | Host header/hostname Route, listener, Route có xung đột không |
| HTTPRoute Accepted nhưng request 503 | Service backend endpoints/Pod readiness; topology/policy và proxy |
| Backend Service test thành công nhưng Gateway test timeout | Gateway address reachability, listener provisioning, network path, policy, DNS |

Không sửa `GatewayClass` hoặc tạo public endpoint để thử tình huống lỗi. Khi cần test thay backend/path/rules, chỉ thay manifest lab, có cách revert rõ và quan sát status cho tới khi `observedGeneration` bắt kịp.

### 9.9. Cleanup an toàn

Chỉ xóa namespace `gwapi-lab` nếu **do bạn tạo riêng và không chứa tài nguyên của người khác**. Việc xóa Gateway có thể khiến controller xóa LoadBalancer/proxy của lab (nếu nó đã provision); xác nhận cleanup ở nền tảng hạ tầng khi áp dụng.

```bash
kubectl --context LAB_CONTEXT get namespace gwapi-lab
kubectl --context LAB_CONTEXT -n gwapi-lab \
  get gateways,httproutes,deployments,services,pods
kubectl --context LAB_CONTEXT delete namespace gwapi-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/gwapi-lab --timeout=180s
```

Nếu namespace dùng chung, **không xóa namespace**. Chỉ xóa Gateway `echo-gateway`, HTTPRoute `echo-route`, Deployment `echo-web`, Service `echo-web` và Pod `echo-client` do lab tạo sau khi kiểm tra owner/managed resources. **Không xóa GatewayClass**, không xóa CRDs hoặc controller mà tổ chức dùng chung.

Nếu namespace bị kẹt `Terminating` vì controller/external resource đang cleanup, cần xem finalizers và cơ chế hạ tầng trước khi can thiệp. **Không force remove finalizer chỉ để “dọn xong”** vì có thể để lại load balancer tính phí.

## 10. Runbook: Gateway/HTTPRoute không phục vụ request

### 10.1. Kiểm tra theo đúng chuỗi phụ thuộc

**Bước 1 — API và controller.** Có `GatewayClass`, `Gateway`, `HTTPRoute` không? Gateway API version phù hợp và controller có theo dõi class không? Nếu thiếu CRD/controller, không chỉnh backend Service để giải quyết một lỗi hạ tầng Gateway API.

**Bước 2 — GatewayClass.** Đọc `controllerName`, `Accepted`, các tham chiếu parametersRef và condition message. Class không accepted có thể khiến mọi Gateway dùng nó không Programmed.

**Bước 3 — Gateway.** Đọc `gatewayClassName`, listener name/protocol/port/hostname, `allowedRoutes`, TLS refs, `status.addresses` và các listener conditions. Nếu Gateway chưa Programmed, client không có một listener hợp lệ để gọi.

**Bước 4 — HTTPRoute.** Đọc `parentRefs`, `sectionName`, namespace, hostnames, matches, filters, backendRefs và `status.parents[]`. Khi `Accepted=False`, xử lý attachment; khi `ResolvedRefs=False`, xử lý tài nguyên tham chiếu.

**Bước 5 — Backend Service.** Kiểm tra backendRefs.port trùng với **Service port**, Service selector, EndpointSlice Ready, Pod readiness, targetPort và listener của ứng dụng trên Pod IP.

**Bước 6 — Network/DNS/TLS.** Client gửi đúng DNS và Host header/SNI không? Gateway address có route từ client? TLS secret/certificate hợp lệ? NetworkPolicy/firewall/cloud LB có cho traffic đi qua? Gateway API status không thay thế phép thử từ client thực.

**Bước 7 — Thay đổi có kiểm soát.** Chỉnh nguồn trạng thái mong muốn (manifest/Helm/GitOps) và rollback có kế hoạch; không sửa CRD, class hoặc LB của nhiều nhóm chỉ vì một Route sai.

### 10.2. Các lệnh chẩn đoán chỉ đọc

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT api-resources --api-group=gateway.networking.k8s.io
kubectl --context LAB_CONTEXT get gatewayclasses -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get gateways,httproutes -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab describe gateway echo-gateway
kubectl --context LAB_CONTEXT -n gwapi-lab describe httproute echo-route
kubectl --context LAB_CONTEXT -n gwapi-lab get gateway echo-gateway -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get httproute echo-route -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get service echo-web -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get endpointslices \
  -l kubernetes.io/service-name=echo-web -o yaml
kubectl --context LAB_CONTEXT -n gwapi-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n gwapi-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Khi cần xem condition ngắn:

```bash
kubectl --context LAB_CONTEXT -n gwapi-lab \
  get gateway echo-gateway -o jsonpath='{.status.conditions}{"\n"}'
kubectl --context LAB_CONTEXT -n gwapi-lab \
  get httproute echo-route -o jsonpath='{.status.parents}{"\n"}'
```

Để biết ai có quyền đọc/sửa:

```bash
kubectl --context LAB_CONTEXT auth can-i get gateways -n gwapi-lab
kubectl --context LAB_CONTEXT auth can-i update httproutes -n gwapi-lab
kubectl --context LAB_CONTEXT auth can-i get gatewayclasses
```

Các lệnh `auth can-i` phản ánh **danh tính trong kubeconfig hiện tại**, không cho quyền mới. Với sản phẩm thực tế, việc ai có thể thay TLS certificate refs, hostname và backend cần được kiểm soát như thay đổi public routing của hệ thống.

### 10.3. Ma trận triệu chứng và hướng xử lý

| Triệu chứng | Giả thuyết chính | Bằng chứng quyết định |
| --- | --- | --- |
| Không có resource type `gateway` | CRD Gateway API chưa được cài hoặc API không được phục vụ | `api-resources`, quyền truy cập API, bản phân phối |
| Có GatewayClass nhưng Gateway chưa Programmed | Controller/class/infra/provisioning | `GatewayClass.status`, Gateway conditions và controller logs theo quyền |
| Listener `Conflicted` hoặc `Accepted=False` | Port/hostname/protocol/listener xung đột hoặc cấu hình không hỗ trợ | `Gateway.status.listeners[].conditions` |
| Route `Accepted=False` | ParentRef sai, `allowedRoutes` từ chối hoặc hostname/listener không khớp | `HTTPRoute.status.parents[].conditions` |
| Route `ResolvedRefs=False` | Backend/Service port sai, ReferenceGrant thiếu, Secret ref lỗi | `reason/message`, `backendRefs`, Service |
| Route accepted nhưng request 404 | Host header/path không khớp hoặc backend HTTP 404 | L7 request, Route matches, proxy/backend logs |
| Route accepted nhưng request 503 | Không có backend Ready hoặc proxy/backend unavailable | EndpointSlice, Pod Ready, listener/route |
| Gọi Service trực tiếp được, Gateway không được | Gateway address/path/Host/SNI/controller/network | `Gateway.status.addresses`, curl đúng Host, frontend reachability |
| Gateway phục vụ HTTP nhưng HTTPS lỗi | Listener 443/TLS, Secret cert, DNS/SNI, chính sách TLS | Listener `ResolvedRefs`, cert hostname và handshake |
| Cross-namespace parentRef không attach | Gateway `allowedRoutes`/Route namespace | Listener namespace policy và parentRefs |
| Cross-namespace backend không hợp lệ | ReferenceGrant namespace đích chưa cho phép | `ResolvedRefs=False`, Grant/Service thật |
| Thay Route không ảnh hưởng traffic | Controller chưa reconcile, status generation cũ, GitOps ghi đè | `observedGeneration`, controller status và source manifest |

### 10.4. Các thao tác dễ gây sự cố lớn

- Không tạo `GatewayClass` giả hoặc sửa `controllerName` trên cluster thật để “bật Gateway”.
- Không cài CRD/controller mới toàn cluster chỉ vì namespace lab chưa có Gateway API.
- Không dùng `allowedRoutes.namespaces.from: All` để chữa một Route bị từ chối nếu chỉ cần cho phép một namespace.
- Không thêm ReferenceGrant wildcard rộng vì một Service backend cross-namespace không được resolve.
- Không bỏ qua kiểm tra TLS certificate/hostname bằng cách tắt xác minh TLS ở client production.
- Không mở cloud LoadBalancer/public address hoặc thay DNS thật trước khi Gateway, Route, backend, RBAC và policy đã được review.
- Không xóa Gateway, GatewayClass hoặc LB đang dùng chung trong khi điều tra một lỗi HTTPRoute.
- Không coi `Accepted=True` là SLO: hãy theo dõi HTTP latency, error rate, endpoint readiness, số kết nối và chi phí hạ tầng.

## 11. Thiết kế tổ chức: chia quyền sở hữu và giữ trạng thái nhất quán

### 11.1. Mô hình platform team và application team

Một thiết kế điển hình:

1. **Platform team** sở hữu controller, GatewayClass và chính sách hạ tầng; kiểm soát DNS, certificates, địa chỉ mạng và chi phí.
2. **Gateway owner** sở hữu Gateway trong namespace `edge`, thiết lập listener HTTP/HTTPS, hostname, `allowedRoutes` và lifecycle của frontend.
3. **Application team** sở hữu HTTPRoute trong namespace ứng dụng, khai báo path/host/backendRefs theo hợp đồng đã thống nhất.
4. **Backend namespace owner** duyệt hoặc từ chối các tham chiếu cross-namespace bằng ReferenceGrant khi cần.
5. **Security/SRE** kiểm tra RBAC, admission, namespace label governance, NetworkPolicy, TLS, audit, metrics và quy trình rollback.

Đây là mô hình đề xuất, không phải một bộ vai trò được Kubernetes tự tạo. Phải triển khai bằng RBAC và quy trình vận hành phù hợp.

### 11.2. Gateway và HTTPRoute là trạng thái mong muốn, status là quan sát

Việc apply một resource mô tả **ý định**; controller cần hòa giải trạng thái đó thành dataplane thực. Khi dùng GitOps/Helm:

- Quản lý phiên bản Gateway listener và HTTPRoute rules như code.
- Kiểm tra syntax/API version, class support, namespace attachment và backend refs trước khi merge.
- Tách phần hạ tầng dùng chung khỏi routes của từng team để giảm blast radius.
- Sau apply, đọc `status.conditions` và `observedGeneration`; sau đó test từ **client thật**.
- Rollout backend cùng readiness và graceful shutdown để tránh Gateway còn sống nhưng Service hết endpoint.
- Khi rollback, không giả định traffic hoặc DNS cache thay đổi tức thì; theo dõi metrics, logs và route/proxy status.

### 11.3. HTTPS và phòng thủ chiều sâu

Gateway thường là nơi thuận tiện để terminate TLS, nhưng:

- **TLS listener** cần certificate được cấp hợp lệ, bảo vệ private key và quản lý rotation.
- **TLS đến backend** cần cấu hình riêng nếu yêu cầu end-to-end encryption.
- **HTTPRoute path matching** không phải authentication/authorization; backend vẫn phải kiểm tra quyền của user/service.
- **NetworkPolicy** không phải luôn bao phủ hostNetwork hoặc tất cả đường dataplane; phụ thuộc CNI.
- **RBAC** kiểm soát người sửa routing object, không tự xác thực HTTP client.
- **Quota/policy** giúp tránh một team độc chiếm listener/hostname hoặc gắn Route vào Gateway không được phép.

## 12. Câu hỏi tự kiểm tra và tổng kết

1. **`GatewayClass` có phạm vi namespace không?** Không. Đây là resource **cluster-scoped** chọn implementation thông qua `controllerName`.
2. **Có GatewayClass thì cổng 80 tự mở chưa?** Chưa. Cần controller thực, Gateway listener được chấp nhận/lập trình và đường mạng reachable.
3. **`Gateway.spec.gatewayClassName` khác `GatewayClass.spec.controllerName` thế nào?** Gateway dùng **tên class**; class trỏ tới **định danh controller**.
4. **`Gateway` và `HTTPRoute` có thể nằm khác namespace không?** Có nếu parentRef chỉ đúng namespace và Gateway `allowedRoutes` cho phép loại/namespace Route phù hợp.
5. **`HTTPRoute.parentRefs` làm gì?** Chỉ định Gateway/parent và có thể listener (`sectionName`) mà Route muốn attach.
6. **`HTTPRoute.backendRefs.port` là cổng Service hay cổng container?** Là **Service port**. Service `targetPort` mới dẫn đến port của Pod/backend.
7. **Gateway listener hostname và HTTPRoute hostnames không giao nhau sẽ ra sao?** Route có thể không được attach/match bởi listener đó; đọc `status.parents[]` và listener conditions.
8. **Một Route được Accepted nhưng backend ref trỏ Service không tồn tại có còn phục vụ được không?** Không đảm bảo. Xem `ResolvedRefs`, Service/port và EndpointSlice.
9. **`allowedRoutes` có thay thế ReferenceGrant không?** Không. `allowedRoutes` kiểm soát **Route attachment**, ReferenceGrant kiểm soát **tham chiếu đối tượng khác namespace**.
10. **Ai nên tạo ReferenceGrant cho Service ở namespace `backend`?** Chủ sở hữu **namespace đích `backend`**, không phải tự ý từ namespace nguồn.
11. **Gateway không có `status.addresses` có phải chắc chắn lỗi?** Không thể kết luận đơn giản; địa chỉ/provisioning phụ thuộc implementation. Đọc `Programmed`, controller docs và đường frontend thực.
12. **Gửi HTTP request đến Gateway IP nhưng thiếu Host header đúng có thể lỗi không?** Có. HTTPRoute/Listener có hostname matching; với HTTPS còn SNI/certificate.
13. **Gateway API có tự thay thế Service không?** Không. HTTPRoute thường trỏ đến Service, rồi Service chọn Pod qua EndpointSlice.
14. **Gateway API có tự bảo vệ Route khỏi user khác chỉnh sửa không?** Không. Cần RBAC, allowedRoutes, admission/policy, namespace governance.
15. **Có nên tự cài Gateway controller trên cluster đang vận hành chỉ vì `kubectl get gatewayclasses` không có class?** Không. Cần xác nhận kiến trúc và change approval vì controller/CRD là thay đổi hạ tầng phạm vi rộng.
16. **HTTPRoute weight 90/10 có bảo đảm 90/10 ở đúng 100 request không?** Không. Đây là trọng số tương đối; kết quả phụ thuộc số mẫu và implementation.
17. **HTTPRoute dùng port 80, Service port 80, Pod port 8080 là cấu hình sai?** Không. Listener Gateway, Service port và container targetPort là các lớp khác nhau.
18. **Điều gì cần kiểm chứng sau khi apply Gateway/Route?** Conditions, observedGeneration, backend readiness, DNS/Host/TLS và request từ client có đường mạng thật.

### Checklist trước khi công bố traffic qua Gateway

| Câu hỏi | Tiêu chí kiểm chứng |
| --- | --- |
| Gateway API và controller đã được chuẩn bị? | CRDs/version/class đúng, `GatewayClass.Accepted=True` |
| Gateway có class và listener đúng không? | `gatewayClassName`, protocol/port/hostname/TLS phù hợp |
| Controller đã triển khai được frontend chưa? | `Gateway.Programmed`, địa chỉ/đường truy cập theo implementation |
| HTTPRoute có attach được không? | `parentRefs`, `allowedRoutes`, `status.parents[].Accepted` |
| Backend refs hợp lệ không? | `ResolvedRefs`, Service name/namespace/**Service port** |
| Service có thực sự phục vụ không? | EndpointSlice Ready, Pod listener, readiness và resource capacity |
| HTTPS được bảo vệ đúng không? | Chứng chỉ/SNI/hostname, Secret/RBAC, kiểm soát TLS backend nếu cần |
| Client có đi đúng host/path không? | DNS và Host header/authority/SNI, match path và policy |
| Quyền giữa các nhóm được kiểm soát không? | Namespace labels, allowedRoutes, ReferenceGrant, RBAC/admission |
| Có kế hoạch rollback/cleanup không? | GitOps source, traffic SLO, controller infra và chi phí cloud |

### Ghi nhớ

- **`GatewayClass` chọn controller**, **`Gateway` định nghĩa điểm vào/listener**, **`HTTPRoute` định nghĩa HTTP matching và backend**.
- **Gateway API là khai báo**, không tự vận hành nếu thiếu CRD/controller/dataplane. `Accepted=True` không tự bảo đảm traffic thật.
- **`parentRefs` + `allowedRoutes`** quyết định một Route có thể attach; **`ReferenceGrant`** là lớp riêng khi tham chiếu resource chéo namespace.
- **`backendRefs.port` là Service port**, không phải container port; backend vẫn phụ thuộc Service/EndpointSlice/Pod Ready.
- **Hostname, Host header và SNI/TLS** quan trọng không kém path rule; Gateway address và public DNS không tự xuất hiện cùng nhau.
- **Tách sở hữu hạ tầng với định tuyến ứng dụng** giúp giảm blast radius, nhưng chỉ có hiệu lực khi RBAC, admission, namespace policy và review được triển khai.
- **Vận hành an toàn:** không tự sửa GatewayClass/controller hoặc mở LoadBalancer public khi chưa đánh giá quyền, chi phí, rủi ro và điều kiện rollout.

GatewayClass, Gateway và HTTPRoute tạo ra một hợp đồng rõ ràng giữa **hạ tầng nhận traffic**, **điểm vào mạng** và **quy tắc định tuyến của ứng dụng**. Khi chẩn đoán, hãy lần theo hợp đồng đó theo thứ tự: **class/controller → gateway/listener → route attachment → backend reference → Service/Pod → request thực tế**. Nhờ vậy, bạn sửa đúng lớp, giữ trạng thái mong muốn nhất quán và tránh gây ảnh hưởng rộng khi triển khai Kubernetes ở quy mô lớn.
