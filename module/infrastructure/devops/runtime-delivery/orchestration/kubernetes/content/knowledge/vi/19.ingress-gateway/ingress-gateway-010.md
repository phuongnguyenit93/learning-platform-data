# Đọc condition để xác minh Gateway hoặc route được chấp nhận và hoạt động

## 1. Bài toán: YAML hợp lệ nhưng đường truy cập chưa hoạt động

Một đội triển khai API theo mô hình Kubernetes Gateway API. Sau khi chạy `kubectl apply`, cả `Gateway` và `HTTPRoute` đều được tạo thành công. Tuy nhiên, thử `curl` tới hostname ứng dụng chỉ nhận HTTP 404, 503 hoặc timeout. Một thành viên nhìn thấy `Accepted=True` và kết luận mạng đã hoạt động; một thành viên khác thấy `Programmed=True` nên cho rằng backend chắc chắn sẵn sàng.

Cả hai kết luận đều **chưa đủ cơ sở**. Trong Gateway API, **trạng thái khai báo**, **trạng thái controller đã chấp nhận**, **trạng thái cấu hình data plane**, và **khả năng trả lời request thực tế** là các bước khác nhau.

Đường đi mong muốn có thể được mô tả:

```text
GatewayClass được controller chấp nhận
  -> Gateway dùng GatewayClass, có listener khả dụng
    -> HTTPRoute gắn đúng Gateway/listener và được chấp nhận
      -> backendRefs hợp lệ, Service có endpoints
        -> controller lập trình cấu hình data plane
          -> DNS/LB/network/TLS/Host/path đi được
            -> HTTP response từ đúng ứng dụng
```

Đây là một bài trong chương **Ingress và Gateway**, thuộc module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Bài gắn cơ chế quản lý trạng thái mong muốn với Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và vận hành an toàn của workload trên cluster.

Sau bài học, bạn có thể:

1. Tìm đúng mảng `conditions` của `GatewayClass`, `Gateway`, **từng listener** và **từng parent của HTTPRoute**.
2. Diễn giải `type`, `status`, `reason`, `message`, `observedGeneration` và `lastTransitionTime`.
3. Phân biệt `Accepted`, `Programmed`, `ResolvedRefs` và `Conflicted`; hiểu ý nghĩa khi condition `False`, `Unknown` hoặc chưa xuất hiện.
4. Kiểm tra `metadata.generation` so với `observedGeneration` để phát hiện status còn cũ sau khi sửa spec.
5. Phân tích `parentRefs`, `controllerName`, `allowedRoutes`, listener hostname/protocol và `ReferenceGrant`.
6. Giải thích vì sao `Accepted=True` không bảo đảm **tất cả rules/backends hợp lệ** hoặc HTTP end-to-end đã sẵn sàng.
7. Dùng `kubectl get -o yaml/jsonpath`, `kubectl describe` và `jq` (nếu đã cài) để điều tra có hệ thống.
8. Thực hành kiểm tra trạng thái trên Gateway có sẵn và, khi được phép, tạo một HTTPRoute/Service backend nhỏ để kiểm chứng.
9. Thiết kế bước xác nhận rollout và cảnh báo dựa trên **status mới nhất kết hợp HTTP synthetic test**, không chỉ kiểm tra lệnh `apply` trả thành công.

> **An toàn:** Các địa chỉ `*.example`, tên controller và kết quả status trong bài là dữ liệu minh họa. Lab **không cài Gateway API CRDs/controller**, không tạo GatewayClass cấp cluster, không sửa các listener trên Gateway dùng chung và không tự cấp public load balancer. Chỉ tạo tài nguyên trong namespace riêng khi đội nền tảng xác nhận một Gateway thử nghiệm được phép nhận route đó.

## 2. Vị trí của conditions trong mô hình Gateway API

### 2.1. Bốn tầng trách nhiệm

Một kiến trúc phổ biến:

```mermaid
flowchart TB
    GC["GatewayClass (cluster-scoped)"] -->|"spec.gatewayClassName"| GW["Gateway: listener HTTP/HTTPS"]
    GW -->|"spec.parentRefs"| ROUTE["HTTPRoute: hostname/path/rules"]
    ROUTE -->|"backendRefs"| SVC["Service: port + EndpointSlice"]
    SVC --> POD["Pod ứng dụng Ready"]
    CTRL["Gateway API controller"] -. "reconcile GatewayClass/Gateway/Route" .-> GC
    CTRL -. "program" .-> DP["LB / proxy / data plane"]
    CLIENT["Client HTTP(S)"] --> DP
    DP --> SVC
```

**GatewayClass** định danh lớp implementation qua `spec.controllerName`. **Gateway** yêu cầu listener và endpoint mạng. **HTTPRoute** mô tả luật gắn với Gateway/listener, lựa chọn backend Service. **Controller** quan sát các tài nguyên thuộc phạm vi phụ trách để lập trình data plane.

Gateway API giúp thể hiện kết quả reconcile thông qua `status`. Điều này giúp người triển khai phân biệt vấn đề **cấu hình được nhận hay chưa** với vấn đề **traffic thực có đi không**.

### 2.2. Không phải object nào cũng có `status.conditions` ở cùng đường dẫn

| Đối tượng | Đường dẫn cần đọc | Nội dung |
| --- | --- | --- |
| `GatewayClass` | `status.conditions[]` | Lớp controller có được chấp nhận không |
| `Gateway` | `status.conditions[]` | Gateway được nhận và cấu hình vào data plane tới đâu |
| `Gateway` | `status.listeners[].conditions[]` | Trạng thái **riêng từng listener**: cổng, protocol, hostname, refs |
| `Gateway` | `status.listeners[].attachedRoutes` | Số route attach theo ngữ nghĩa API, **không phải** số endpoint HTTP khỏe |
| `Gateway` | `status.addresses[]` | Địa chỉ đã được controller ghi nhận/bind, nếu có |
| `HTTPRoute` | `status.parents[].conditions[]` | Trạng thái route **theo từng parent/controller** |
| `HTTPRoute` | `status.parents[].parentRef` và `controllerName` | Parent và controller mà nhóm conditions này mô tả |

**Lỗi phổ biến:** chạy `kubectl get httproute NAME -o jsonpath='{.status.conditions}'`, thấy rỗng rồi kết luận controller chưa cập nhật. HTTPRoute không đặt trạng thái per-parent ở đường dẫn đó; bạn cần `status.parents[]`.

### 2.3. Một Route có thể có nhiều parents

`HTTPRoute.spec.parentRefs` có thể tham chiếu nhiều Gateway, thậm chí nhiều listener bằng `sectionName`. Route có thể được chấp nhận ở Gateway A nhưng bị từ chối ở Gateway B.

Do đó:

- Không lấy một condition đầu tiên bất kỳ rồi áp lên **mọi** Gateway.
- Đọc `parentRef.name`, `parentRef.namespace`, `parentRef.sectionName` (nếu có) và `controllerName` cùng conditions.
- Nếu có nhiều phần tử `status.parents[]`, **đánh giá từng phần tử riêng** với đúng parent mà client sẽ đi qua.
- Nếu route không có phần tử status tương ứng, có thể controller chưa xử lý hoặc parent không nằm trong phạm vi controller; **không** tự diễn giải thành `Accepted=False`.

## 3. Cấu trúc một Kubernetes condition

Ví dụ một condition **giả lập** của Gateway:

```yaml
status:
  conditions:
    - type: Accepted
      status: "True"
      reason: Accepted
      message: "Gateway configuration accepted"
      observedGeneration: 3
      lastTransitionTime: "2026-11-29T01:00:00Z"
```

| Field | Cách đọc | Sai lầm cần tránh |
| --- | --- | --- |
| `type` | Điều kiện được đánh giá, ví dụ `Accepted` | Không coi mọi type là có cùng ngữ nghĩa |
| `status` | Chuỗi `"True"`, `"False"` hoặc `"Unknown"` | Không nhầm `Unknown` với `False`; cũng không suy rỗng là True |
| `reason` | Mã nguyên nhân ngắn, ví dụ `Accepted`, `Pending`, `BackendNotFound` | Không phụ thuộc một mã reason không có trong implementation cụ thể |
| `message` | Mô tả dành cho người vận hành | Có thể thay đổi theo controller/version; không dùng như API contract cố định |
| `observedGeneration` | Generation của **đối tượng đang đọc** mà controller đã quan sát lúc ghi condition | Nếu thấp hơn `metadata.generation`, condition có thể phản ánh spec cũ |
| `lastTransitionTime` | Thời điểm trạng thái condition chuyển đổi | Không phải lần cuối controller reconcile, và không phải đo latency HTTP |

### 3.1. `True`, `False`, `Unknown` và không có condition

| Kết quả | Diễn giải hợp lý |
| --- | --- |
| `Accepted=True` | Controller nhận phần cấu hình đủ hợp lệ để có thể tạo tác động; không nhất thiết mọi backend đều hợp lệ |
| `Accepted=False` | Phần cấu hình không được chấp nhận ở scope đó; xem `reason/message` |
| `Accepted=Unknown` | Controller chưa thể xác định hoặc status đang chờ xử lý; xem thêm scope/controller |
| Condition không xuất hiện | Không tự suy True/False; có thể chưa được controller cập nhật, ngoài scope hoặc khác mức API |
| `ResolvedRefs=False` | Có ít nhất một tham chiếu không hợp lệ/không được phép, dù route có thể vẫn `Accepted=True` |
| `Conflicted=True` trên listener | Phát hiện xung đột listener; khác chiều dấu với các condition “thành công” |

Một condition mang dấu **tích cực** như `Accepted` thường mong đợi `True`. Condition mang ý nghĩa **sự cố** như `Conflicted` lại mong đợi `False` hoặc không có điều kiện sự cố, tùy implementation/spec. Đừng đặt alert “mọi condition phải True”.

### 3.2. `observedGeneration` là chìa khóa tránh đọc trạng thái cũ

`metadata.generation` thường tăng khi `spec` của object thay đổi. Controller cập nhật `observedGeneration` trong conditions để báo nó đã xử lý generation nào.

Ví dụ:

```yaml
metadata:
  generation: 5
status:
  conditions:
    - type: Accepted
      status: "True"
      observedGeneration: 4
```

**Không được kết luận** `Accepted=True` này mô tả bản spec ở generation 5. Đây là **status cũ** theo quan hệ generation; phải đợi controller reconcile hoặc điều tra vì sao chưa cập nhật.

Kiểm tra:

```text
metadata.generation == condition.observedGeneration
    -> condition đã được ghi cho generation hiện tại

metadata.generation > condition.observedGeneration
    -> condition chưa phản ánh bản spec hiện tại

condition bị thiếu observedGeneration / không có status
    -> không đủ bằng chứng xác nhận controller đã xử lý bản spec hiện tại
```

**Nuance:** Gateway, GatewayClass và HTTPRoute là **ba object khác nhau**, mỗi object có `metadata.generation` riêng. Khi xem `HTTPRoute.status.parents[].conditions[]`, so với `HTTPRoute.metadata.generation`, **không** so với generation của Gateway. Khi xem `Gateway.status.listeners[].conditions[]`, so với `Gateway.metadata.generation`.

### 3.3. `lastTransitionTime` không thay thế `observedGeneration`

Nếu controller reconcile nhiều lần mà condition vẫn ở `True`, `lastTransitionTime` có thể **không đổi**. Đây là điều bình thường: nó ghi **thời điểm chuyển trạng thái**, không ghi “kiểm tra gần nhất”.

Không kết luận điều kiện cũ chỉ từ `lastTransitionTime` có tuổi lớn, và không kết luận điều kiện mới chỉ vì timestamp mới. Hãy xem:

1. `metadata.generation` của object.
2. `observedGeneration` của **condition cần dùng**.
3. `status`, `reason`, `message`.
4. Sự thay đổi gần nhất của controller/config nếu đáng ngờ.
5. Traffic thực tế và telemetry.

### 3.4. Status là quan sát bất đồng bộ

`kubectl apply` có thể được API server chấp nhận trước khi controller đọc spec và cập nhật status. Trong cửa sổ đó, `status.conditions` có thể chưa có hoặc ghi generation cũ.

Đừng viết pipeline giả định `apply` thành công là Gateway đã hoạt động ngay. Sử dụng bước kiểm tra với timeout có giới hạn theo SLO, rồi chạy end-to-end smoke test. Không polling vô hạn hoặc thử dồn request lên controller khi môi trường đang lỗi.

## 4. Đọc `GatewayClass.status.conditions`

### 4.1. GatewayClass phải được implementation nhận

Ví dụ **khái niệm**:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: lab-gateway-class
spec:
  controllerName: example.com/gateway-controller
status:
  conditions:
    - type: Accepted
      status: "True"
      reason: Accepted
      observedGeneration: 1
      lastTransitionTime: "2026-11-29T01:00:00Z"
      message: "Managed by the configured Gateway controller"
```

Đây là **ảnh chụp spec + status để học**, không phải manifest để áp dụng: người dùng thường không ghi `status` bằng `kubectl apply`; controller là bên quản lý status subresource. `example.com/gateway-controller` là identifier giả.

`GatewayClass Accepted=True` với generation mới cho biết controller đã nhận lớp Gateway đó trong phạm vi có thể. **Nó chưa cho biết Gateway cụ thể nào đang có listener, địa chỉ hoặc HTTPRoute.**

### 4.2. Trường `supportedFeatures` (nếu implementation công bố)

Một số phiên bản/implementation có `GatewayClass.status.supportedFeatures[]` để công bố tính năng như `HTTPRoute` hoặc những extension cụ thể.

Khi cần route/filter ngoài phần core, kiểm tra:

- Implementation/controller và version.
- `supportedFeatures` nếu có.
- Conformance report/tài liệu chính thức của controller.
- Trạng thái `Accepted`/`ResolvedRefs` thực tế khi cấu hình được thử trong lab.

Không coi việc `GatewayClass` được chấp nhận là cam kết mọi loại Route hoặc filter nâng cao đều được hỗ trợ.

### 4.3. GatewayClass không có condition hoặc `Accepted=False`

Các khả năng:

- GatewayClass đang chờ controller.
- `spec.controllerName` không có implementation đang quản lý.
- Controller không khỏe hoặc không đủ quyền cập nhật status.
- Tham số `spec.parametersRef` không hợp lệ/không được hỗ trợ.
- GatewayClass ngoài phạm vi/số instance controller được phép nhận.

Với quyền chỉ đọc:

```bash
kubectl --context=kind-lab-k8s get gatewayclasses
kubectl --context=kind-lab-k8s get gatewayclass lab-gateway-class -o yaml
```

Thay tên class bằng **tên thật được trả về**; lệnh trên sẽ `NotFound` nếu cluster không có class giả minh họa. Không tự tạo GatewayClass để “chữa” status; đó là tài nguyên cấp cluster cần đội nền tảng quản trị.

## 5. Đọc `Gateway.status.conditions` và `status.addresses`

### 5.1. `Accepted` khác `Programmed`

Gateway thường có các condition trọng tâm:

| Condition | Khi `True` diễn giải được gì? | Điều nó chưa chứng minh |
| --- | --- | --- |
| `Accepted` | Cấu hình Gateway được implementation chấp nhận ở mức phù hợp | Listener/TLS/backend riêng lẻ và traffic thực đã hoàn toàn ổn |
| `Programmed` | Controller đã truyền/lập trình cấu hình được chấp nhận vào datapath tới mức implementation báo cáo | Public DNS, client reachability, HTTP 200, Pod backend Ready |
| `Ready` nếu có | Một số implementation/version cung cấp tín hiệu bổ sung | Không thay thế tài liệu controller hoặc synthetic traffic test |
| Các condition bổ sung | Chi tiết về địa chỉ, listener hoặc lỗi theo API/implementation | Không có một tập condition mở rộng giống nhau trên mọi cluster |

Theo mô hình Gateway API, **`Programmed=True` không nhất thiết có nghĩa data plane đã sẵn sàng trả request ngay lập tức**; nó là mốc controller đã lập trình cấu hình và lưu lượng được kỳ vọng sẵn sàng sau đó. Vì vậy đây là **bằng chứng control-plane**, không phải phép thử ứng dụng.

### 5.2. Ví dụ Gateway với HTTP listener

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge-lab
  namespace: gateway-lab
spec:
  gatewayClassName: lab-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: status.apps.example
      allowedRoutes:
        namespaces:
          from: Same
        kinds:
          - kind: HTTPRoute
```

**Không áp dụng manifest minh họa lên cluster chưa được phê duyệt.** Tạo Gateway có thể kích hoạt controller cấp load balancer hoặc tài nguyên cloud thật, làm phát sinh chi phí hoặc public exposure.

`allowedRoutes.namespaces.from: Same` chỉ cho route **cùng namespace với Gateway** attach theo listener này; nếu HTTPRoute ở namespace khác, việc có `parentRefs.namespace` trỏ tới Gateway **không đủ** để được chấp nhận.

### 5.3. Ví dụ status minh họa của Gateway

```yaml
metadata:
  name: edge-lab
  namespace: gateway-lab
  generation: 2
status:
  addresses:
    - type: IPAddress
      value: 192.0.2.20
  conditions:
    - type: Accepted
      status: "True"
      reason: Accepted
      observedGeneration: 2
      lastTransitionTime: "2026-11-29T01:00:00Z"
      message: "Gateway accepted"
    - type: Programmed
      status: "True"
      reason: Programmed
      observedGeneration: 2
      lastTransitionTime: "2026-11-29T01:00:03Z"
      message: "Gateway configuration programmed"
  listeners:
    - name: http
      attachedRoutes: 1
      supportedKinds:
        - group: gateway.networking.k8s.io
          kind: HTTPRoute
      conditions:
        - type: Accepted
          status: "True"
          reason: Accepted
          observedGeneration: 2
          lastTransitionTime: "2026-11-29T01:00:00Z"
          message: "Listener accepted"
        - type: Programmed
          status: "True"
          reason: Programmed
          observedGeneration: 2
          lastTransitionTime: "2026-11-29T01:00:03Z"
          message: "Listener programmed"
        - type: ResolvedRefs
          status: "True"
          reason: ResolvedRefs
          observedGeneration: 2
          lastTransitionTime: "2026-11-29T01:00:03Z"
          message: "Listener references resolved"
```

Đây là **trích đoạn status tổng hợp**, không phải output một controller có thật. Địa chỉ `192.0.2.20` thuộc dải dành cho tài liệu; nó không phải IP public của Gateway lab.

Các kết luận hợp lệ:

- Gateway và listener đã được controller đánh dấu Accepted/Programmed cho generation 2.
- Listener có một Route được tính vào `attachedRoutes` theo cách API/implementation đang báo cáo.
- Status có một địa chỉ đã bind/công bố.
- **Chưa thể kết luận** từ status rằng DNS đã trỏ đúng, port 80 reachable, HTTPRoute backend sẵn sàng hoặc GET tới hostname trả đúng ứng dụng.

### 5.4. `status.addresses` không phải phép thử network

Khi có địa chỉ IP/hostname trong `Gateway.status.addresses`:

- Đó là địa chỉ được implementation báo cáo là gắn với Gateway.
- Địa chỉ có thể là **private** và chỉ reachable từ một mạng phù hợp.
- Network ACL, security groups, LB listener, DNS và TLS có thể vẫn sai.
- Có controller không cung cấp địa chỉ theo cách bạn dự đoán, hoặc cung cấp chậm.
- Cấu hình nhiều listener/port vẫn phải xem riêng, không chỉ lấy một địa chỉ.

Trạng thái có address + `Programmed=True` là **bước để chọn nơi smoke test**, không phải thay thế smoke test.

## 6. Đọc condition của **từng listener**: chỗ dễ bị bỏ sót

### 6.1. `Gateway.status.listeners[]`

Một Gateway có thể có listener `http:80` và `https:443`. Gateway overall `Accepted=True` chưa đủ để khẳng định **cả hai** listener đều hợp lệ.

Mỗi entry `status.listeners[]` gắn với `name` của listener, có thể chứa:

- `conditions[]`: `Accepted`, `Programmed`, `ResolvedRefs`, `Conflicted` hoặc điều kiện khác tùy API/implementation.
- `attachedRoutes`: số route được xem là attach ở listener.
- `supportedKinds[]`: những loại Route listener hỗ trợ theo implementation.
- Tên listener để đối chiếu `spec.listeners[].name`.

Ví dụ:

```yaml
status:
  listeners:
    - name: http
      attachedRoutes: 1
      conditions:
        - type: Accepted
          status: "True"
          reason: Accepted
          observedGeneration: 4
          lastTransitionTime: "2026-11-29T02:00:00Z"
    - name: https
      attachedRoutes: 0
      conditions:
        - type: Accepted
          status: "False"
          reason: Invalid
          observedGeneration: 4
          lastTransitionTime: "2026-11-29T02:00:01Z"
          message: "Listener configuration is not valid"
```

Nếu đang điều tra HTTPS, bạn phải đọc listener `https`. Gateway-level status hoặc listener `http` thành công **không phủ nhận** lỗi listener `https`.

### 6.2. `Conflicted` khi các listener không phân biệt được

Hai listener có tổ hợp port/protocol/hostname xung đột theo quy tắc Gateway API có thể bị implementation đánh dấu **`Conflicted=True`**. Việc xung đột được xử lý theo spec/version và chế độ listener đang dùng, không phải lúc nào cũng có một listener “thắng” khi khai báo trùng trong cùng Gateway.

Checklist:

1. Đọc toàn bộ `spec.listeners[]` (name, protocol, port, hostname, TLS).
2. Đọc `status.listeners[].conditions[]` theo từng name.
3. Tìm `Conflicted=True`, `Accepted=False`, `ResolvedRefs=False` hoặc `Programmed=False/Unknown`.
4. Nếu có cơ chế listener bổ sung/extension, kiểm tra các tài nguyên liên quan theo API đang cài.
5. Chỉnh thiết kế listener có kiểm soát; không đổi listener shared production chỉ để thử.

**`Conflicted=True` là tín hiệu lỗi**, không phải dấu hiệu thành công.

### 6.3. `ResolvedRefs=False` ở listener

Với HTTPS listener, ví dụ sai `certificateRefs` (Secret không có, sai namespace hoặc không được phép theo policy/API) có thể làm một số reference không được giải quyết. Khi gặp:

- Đọc `spec.listeners[].tls.certificateRefs[]`.
- Kiểm tra Secret TLS có tồn tại, type/keys và namespace theo quy tắc reference.
- Với reference cross-namespace, xác minh có cơ chế cấp phép phù hợp theo spec/controller nếu được hỗ trợ.
- Không in `Secret.data` hoặc private key ra terminal/ticket.
- Kiểm tra `reason/message` và condition generation mới nhất.

Một listener vẫn có thể được đánh dấu Accepted ở mức nào đó trong khi một reference lỗi, vì API có thể hỗ trợ **cấu hình hợp lệ một phần**. Đừng dùng một condition thay thế mọi điều kiện khác.

### 6.4. `attachedRoutes` không bằng số Pod Ready

`attachedRoutes: 2` nghĩa là controller báo số Route attach theo tiêu chí Gateway API/implementation. Nó **không** trực tiếp đo:

- Số Service backend.
- Số `EndpointSlice`.
- Số Pod Ready.
- Số request HTTP thành công.
- Số hostname được DNS công bố.

Một Route attach có thể vẫn trỏ tới backend sai hoặc endpoint rỗng. Hãy luôn đọc **HTTPRoute parent conditions** và kiểm tra Service/Pod độc lập.

## 7. HTTPRoute: status nằm trong `parents[]`, không ở root

### 7.1. Một HTTPRoute hợp lệ trỏ tới Gateway

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-route
  namespace: orders
spec:
  parentRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: shared-gateway
      namespace: ingress-platform
      sectionName: http
  hostnames:
    - orders.apps.example
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - group: ""
          kind: Service
          name: orders-service
          port: 8080
```

Giải thích:

- `parentRefs` nói Route **muốn gắn** vào Gateway `ingress-platform/shared-gateway`, listener tên `http`.
- `hostnames[]` cần có phần giao với hostname listener theo quy tắc Gateway API.
- `backendRefs` chọn Service `orders/orders-service` ở cổng Service 8080. Trường `group: ""` là core API group, và `kind: Service` có thể được lược bỏ theo default.
- Backend Service cùng namespace Route không cần `ReferenceGrant`, nhưng attachment vào Gateway ở namespace khác vẫn cần `allowedRoutes` của listener chấp thuận namespace Route.
- Manifest hợp lệ theo schema **không chứng minh** `shared-gateway` tồn tại, listener hợp lệ hoặc controller đã nhận.

### 7.2. Ví dụ `HTTPRoute.status.parents[]`

```yaml
metadata:
  name: orders-route
  namespace: orders
  generation: 3
status:
  parents:
    - parentRef:
        group: gateway.networking.k8s.io
        kind: Gateway
        name: shared-gateway
        namespace: ingress-platform
        sectionName: http
      controllerName: example.com/gateway-controller
      conditions:
        - type: Accepted
          status: "True"
          reason: Accepted
          observedGeneration: 3
          lastTransitionTime: "2026-11-29T03:00:00Z"
          message: "Route accepted by the parent"
        - type: ResolvedRefs
          status: "True"
          reason: ResolvedRefs
          observedGeneration: 3
          lastTransitionTime: "2026-11-29T03:00:00Z"
          message: "Backend references resolved"
```

Đây là **trích đoạn status minh họa**. Các implementation có thể báo thêm `Programmed` cho Route hoặc condition khác. Khi chỉ có `Accepted` và `ResolvedRefs`, không tự giả định `Programmed=True` ở Route; hãy đọc status thực tế và controller docs.

Với bản trạng thái trên:

- Route được controller được nêu trong `controllerName` đánh dấu chấp nhận.
- Các reference được controller ghi nhận hợp lệ.
- `observedGeneration: 3` khớp Route `metadata.generation: 3`.
- **Chưa biết** backend Pod có Ready, HTTP data plane có nhận route, DNS/TLS và request end-to-end có thành công không.

### 7.3. `parentRef` phải khớp **parent đang điều tra**

Không chỉ so sánh tên Gateway:

- `group` và `kind` thường là `gateway.networking.k8s.io` / `Gateway`.
- `name`: tên Gateway.
- `namespace`: nếu bỏ trong spec thì mặc định cùng namespace Route; trong status có thể được biểu diễn tường minh hoặc theo mặc định API.
- `sectionName`: nếu chỉ định, gắn tới listener cụ thể theo name.
- `port`: nếu dùng, có thể chọn các listener theo port; cần đọc semantics cùng `sectionName`.
- `controllerName`: identifier controller báo status cho entry này.

Một Route có nhiều parentRefs có thể có một entry `Accepted=True` và một entry `Accepted=False`. Đừng lấy trường `status.parents[0].conditions[0]` rồi coi là “route đã chấp nhận ở mọi nơi”.

### 7.4. `Accepted=True` không đồng nghĩa **mọi backend valid**

Ví dụ Route có một backend tồn tại và một backend Service sai tên. Một controller tuân theo ngữ nghĩa Gateway API có thể báo:

```yaml
conditions:
  - type: Accepted
    status: "True"
    reason: Accepted
    observedGeneration: 2
    lastTransitionTime: "2026-11-29T04:00:00Z"
  - type: ResolvedRefs
    status: "False"
    reason: BackendNotFound
    observedGeneration: 2
    lastTransitionTime: "2026-11-29T04:00:00Z"
    message: "One backend Service cannot be found"
```

Tại sao? **Một phần rule có thể vẫn có thể được lập trình**, trong khi reference khác không hợp lệ. Đối với HTTPRoute, một backend bị invalid có thể khiến phần request được chọn vào backend đó nhận lỗi HTTP, dù các backend hợp lệ vẫn phục vụ.

Vì vậy điều kiện cần kiểm tra là **`Accepted=True` *và* `ResolvedRefs=True` cho đúng parent/generation**, thêm `Programmed` nếu implementation báo, rồi kiểm tra request thực tế. Ngay cả bộ condition đẹp này cũng không đảm bảo SLO data plane.

### 7.5. Không có `status.parents[]` có nghĩa gì?

Các nguyên nhân phổ biến:

1. Controller chưa reconcile Route hoặc đang lỗi.
2. `parentRefs` trỏ đến Gateway không tồn tại, sai namespace/name.
3. GatewayClass không do controller đang quan sát quản lý; Route **nằm ngoài scope**.
4. Controller không đủ quyền watch Route/parent hoặc không hỗ trợ Route kind.
5. Route mới tạo, status chưa kịp cập nhật.
6. Controller/CRD/version có bất đồng tương thích.

**Quan trọng:** Gateway API quy định controller không ghi status cho tài nguyên ngoài phạm vi nó quản lý. Nếu parentRef không chỉ tới một Gateway thuộc scope, có thể **không có entry status để báo lỗi**. Khi vậy, phải đối chiếu `spec.parentRefs` với các Gateway thật và kiểm tra controller/class; đừng đợi một condition `Accepted=False` chắc chắn sẽ xuất hiện.

## 8. Những cấu hình khiến Route bị từ chối hoặc reference không hợp lệ

### 8.1. `allowedRoutes`: Gateway quyết định ai được gắn

Listener có thể giới hạn loại Route và namespace:

```yaml
listeners:
  - name: http
    protocol: HTTP
    port: 80
    allowedRoutes:
      namespaces:
        from: Same
      kinds:
        - kind: HTTPRoute
```

Với `from: Same`, chỉ HTTPRoute **cùng namespace Gateway** mới được attach listener này. Nếu HTTPRoute khác namespace trỏ vào Gateway, nó có thể bị từ chối với `Accepted=False` và reason như `NotAllowedByListeners` (nếu controller có thể quan sát và ghi status).

Đối với mô hình namespace khác nhau, một listener có thể dùng `from: Selector` cùng `selector.matchLabels` trên Namespace, hoặc `from: All` nếu được phép bởi chính sách. Không nới `allowedRoutes` trên Gateway public dùng chung chỉ để vượt lỗi lab.

### 8.2. `ReferenceGrant` khác `allowedRoutes`

Hai chiều cấp phép không giống nhau:

| Tham chiếu | Ai cho phép? | Ví dụ |
| --- | --- | --- |
| **HTTPRoute khác namespace gắn vào Gateway** | `Gateway.spec.listeners[].allowedRoutes` | `orders/route` gắn `ingress-platform/shared-gateway` |
| **HTTPRoute tham chiếu Service backend khác namespace** | `ReferenceGrant` trong **namespace đích chứa Service**, khi API yêu cầu | `orders/route` gửi tới `catalog/catalog-service` |
| **Listener dùng Secret TLS namespace khác** | Quy tắc reference tương ứng của Gateway API/controller, có thể cần `ReferenceGrant` | Gateway dùng cert ở namespace khác nếu được hỗ trợ |

`ReferenceGrant` **không** phải cách cấp quyền cho HTTPRoute gắn Gateway ở namespace khác; trường hợp đó dùng `allowedRoutes`. Ngược lại, `allowedRoutes` **không** thay thế `ReferenceGrant` khi Route muốn trỏ Service khác namespace.

### 8.3. Ví dụ `ReferenceGrant` (chỉ để học)

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-orders-to-catalog
  namespace: catalog
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: orders
  to:
    - group: ""
      kind: Service
      name: catalog-service
```

Ví dụ này cho phép HTTPRoute trong namespace `orders` tham chiếu Service `catalog-service` thuộc namespace `catalog` theo phạm vi Grant. Đây là resource bảo mật được quản trị **ở namespace đích**; không tự áp dụng trên production.

Với backendRef trỏ đến Service `catalog/catalog-service` mà không có Grant phù hợp, route có thể có `Accepted=True` nhưng `ResolvedRefs=False` với reason như `RefNotPermitted`. Phải xem cả namespace, name, kind và port; `ReferenceGrant` không chứng minh Service có Pod Ready.

**Tính tương thích:** Một số Gateway API CRDs/implementation khác phiên bản có thể hỗ trợ phiên bản `ReferenceGrant` khác; trước khi apply hãy kiểm tra `kubectl api-resources` và schema cụ thể. Bài lab chính **không** cần ReferenceGrant.

### 8.4. Listener hostname và Route hostname không giao nhau

Nếu listener đặt `hostname: shop.apps.example` mà Route khai báo `hostnames: [api.apps.example]`, controller không có hostname chung để attach route cho traffic của listener đó. Khi có scope phù hợp, status Route có thể nêu `Accepted=False` với reason liên quan hostname/listener như `NoMatchingListenerHostname`.

Tương tự, `sectionName: https` không khớp bất kỳ listener tên `https` nào có thể khiến `Accepted=False` hoặc không có entry như kỳ vọng tùy scope/implementation. Luôn đối chiếu **tên, protocol, port, hostname và allowedRoutes** của listener thật.

### 8.5. `ResolvedRefs=False` với backend

Các lý do thường gặp:

- `BackendNotFound`: Service đích không tồn tại trong namespace được tham chiếu.
- `RefNotPermitted`: cross-namespace reference thiếu `ReferenceGrant` phù hợp.
- `InvalidKind`: kind tham chiếu không hợp lệ/không được hỗ trợ trong vị trí đó.
- `UnsupportedProtocol`: backend protocol không được implementation hỗ trợ theo cấu hình.
- Các reason khác do API/controller quy định.

Không suy ra exact reason chỉ từ câu chữ bài học: đọc `message` của condition thực, tên controller, API version và log/Events nếu cần. Khi một backend sai, **không tự xóa Route** nếu các backend khác đang phục vụ production; sửa trong source of truth theo kế hoạch an toàn.

## 9. Diễn giải tập conditions như một quy trình quyết định

### 9.1. Không dùng một “boolean healthy” cho mọi Gateway API object

Một cách đọc có hệ thống:

```mermaid
flowchart TD
    A["Bắt đầu: object và parent cụ thể"] --> G{"observedGeneration có khớp metadata.generation?"}
    G -->|Không hoặc thiếu| WAIT["Chưa có status mới nhất; kiểm tra controller/scope"]
    G -->|Có| ACC{"Accepted=True?"}
    ACC -->|False/Unknown/absent| REASON["Đọc reason/message, class/parent/listener"]
    ACC -->|Có| REF{"ResolvedRefs của scope cần xét?"}
    REF -->|False| FIX["Sửa backend/Secret/Grant, chưa coi route hoàn toàn hợp lệ"]
    REF -->|True hoặc không áp dụng| PROG{"Programmed điều kiện scope có báo không?"}
    PROG -->|False/Unknown| DP["Kiểm tra controller và dataplane programming"]
    PROG -->|True hoặc không được báo| TEST["Kiểm tra address, listener, endpoints, HTTP(S) thực"]
    TEST --> GOOD{"Response đúng backend, SLO đạt?"}
    GOOD -->|Có| DONE["Xác minh hoạt động tại thời điểm đo"]
    GOOD -->|Không| NET["Kiểm tra DNS/TLS/LB/Service/NetworkPolicy/app"]
```

Sơ đồ chỉ là khung tư duy; **không phải mọi condition áp dụng tại mọi cấp**. Chẳng hạn `GatewayClass` tập trung `Accepted`; HTTPRoute tập trung per-parent `Accepted` và `ResolvedRefs`; `Gateway` thường có `Accepted` và `Programmed`.

### 9.2. Ma trận kết luận

| Dấu hiệu | Điều có thể kết luận | Việc phải làm tiếp |
| --- | --- | --- |
| `Accepted=True`, generation khớp | Cấu hình được controller nhận ở scope đó | Xem references, listener và data plane |
| `Accepted=True`, `ResolvedRefs=False` | Có phần cấu hình hợp lệ, nhưng ít nhất một reference sai | Đọc reason/message, Service/Grant/Secret |
| `Accepted=False`, `NotAllowedByListeners` | Route không được listener cho phép attach | Xác minh namespace/kind/allowedRoutes |
| `Accepted=False`, listener hostname không giao | Route không hợp với listener đã chọn | Sửa hostnames/sectionName theo owner |
| `Programmed=False/Unknown` ở Gateway | Chưa có xác nhận lập trình dataplane thành công | Xem controller, LB, listener, Events |
| `Programmed=True` ở Gateway | Controller báo đã lập trình config | Kiểm tra network và HTTP từ vị trí client |
| Status generation cũ | Chưa có status cho spec hiện tại | Đợi có hạn, kiểm tra controller/scope/RBAC |
| Không có `status.parents[]` cho Route | Chưa có bằng chứng parent controller xử lý | Kiểm tra parentRef, class, controller health |
| `attachedRoutes=1` | Listener báo một Route được attach | Kiểm tra Route refs, Service endpoints và request |
| `addresses[]` có IP | Gateway báo địa chỉ đã bind | Kiểm tra LB reachability, firewall, DNS và listener |
| Mọi status “đẹp”, HTTP 503 | Vấn đề có thể ở upstream/data plane | EndpointSlice, readiness, proxy logs và network |
| HTTP 200 nhưng status cũ | Luồng test đang phục vụ, nhưng trạng thái mới chưa được xác minh | Đọc spec/observedGeneration, kiểm tra traffic đúng revision |

**Không đánh đồng “config đã được nhận” với “route đủ an toàn để public”.** Security policy, TLS và authentication vẫn cần đánh giá độc lập.

## 10. Các lệnh `kubectl` đọc status theo đúng cấp

### 10.1. Xác định API/controller trước

Các lệnh chỉ đọc, cần quyền phù hợp:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s api-resources --api-group=gateway.networking.k8s.io
kubectl --context=kind-lab-k8s get gatewayclasses
kubectl --context=kind-lab-k8s get gateways -A
kubectl --context=kind-lab-k8s get httproutes -A
```

Nếu CRDs chưa được cài, `kubectl get gatewayclasses` có thể báo Kubernetes không nhận resource type. **Đừng tự cài Gateway API CRDs hoặc controller trên cluster dùng chung**; đó là bước của đội nền tảng và cần ma trận tương thích.

### 10.2. Đọc GatewayClass

Thay `APPROVED_CLASS` bằng tên thật:

```bash
kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS -o yaml

kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}'
```

Dòng đầu in generation của object; mỗi dòng sau in `type status reason observedGeneration`. Đây là bước kiểm tra thô **không tự đối chiếu bằng máy**, nhưng đủ để người vận hành so sánh.

### 10.3. Đọc Gateway và listener

Thay `GATEWAY_NAMESPACE`/`GATEWAY_NAME`:

```bash
kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml

kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}'

kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME \
  -o jsonpath='{range .status.listeners[*]}LISTENER={.name} ATTACHED={.attachedRoutes}{"\n"}{range .conditions[*]}  {.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}{end}'
```

Nếu listener statuses chưa xuất hiện, không coi chúng là đã thành công. Kiểm tra GatewayClass, Gateway-level status và quyền/health controller.

### 10.4. Đọc từng parent của HTTPRoute

Thay `ROUTE_NAMESPACE`/`ROUTE_NAME`:

```bash
kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME -o yaml

kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.parents[*]}PARENT={.parentRef.name} NS={.parentRef.namespace} SECTION={.parentRef.sectionName} CONTROLLER={.controllerName}{"\n"}{range .conditions[*]}  {.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}{end}'
```

Các field optional như `parentRef.namespace` hoặc `sectionName` có thể in rỗng; cần hiểu default theo API và so với `spec.parentRefs`, không coi rỗng là lỗi tự động.

### 10.5. Dùng `jq` để phân tích có cấu trúc (tùy chọn)

Nếu đã có `jq` trên máy quản trị, ví dụ đọc conditions route kèm parent:

```bash
kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME -o json |
jq -r '
  "route_generation=" + (.metadata.generation|tostring),
  (.status.parents[]? |
    "parent=" + (.parentRef.namespace // "<same-namespace>") + "/" + .parentRef.name +
    " controller=" + .controllerName,
    (.conditions[]? |
      "  " + .type + "=" + .status +
      " reason=" + .reason +
      " observed=" + (.observedGeneration|tostring) +
      " message=" + (.message // "")
    )
  )
'
```

Đây là thao tác **chỉ đọc**, không yêu cầu quyền sửa cluster. `jq` là công cụ ngoài Kubernetes; nếu chưa cài, dùng `kubectl get -o yaml` hoặc JSONPath ở trên.

**Giới hạn:** Output từ script chỉ in conditions. Nó không tự kiểm tra controller đang khỏe, không kiểm tra parent entry bạn cần có mặt, và không chứng minh request HTTP thành công. Không dùng output này làm tiêu chí duy nhất để mở traffic production.

### 10.6. `kubectl describe` và `gwctl`

`kubectl describe gateway ...` hoặc `kubectl describe httproute ...` có thể hiển thị condition, reason và Events theo cách dễ đọc, nhưng CustomResource đôi khi không được trình bày đầy đủ. `kubectl get -o yaml/json` vẫn là đường xác minh rõ ràng.

Dự án Gateway API có `gwctl` để khám phá quan hệ và trạng thái giữa các resource. Nếu tổ chức đã cấp công cụ này, dùng theo hướng dẫn/capability tương ứng; bài không giả định `gwctl` luôn có sẵn hoặc được phép kết nối cluster.

## 11. Từ status sang bằng chứng **HTTP end-to-end**

### 11.1. Mức xác nhận theo lớp

```mermaid
flowchart LR
    API["API object được tạo"] --> ACC["Conditions Accepted / ResolvedRefs"]
    ACC --> PROG["Controller Programmed"]
    PROG --> LISTEN["Địa chỉ + listener nhận kết nối"]
    LISTEN --> RT["Host/path khớp HTTPRoute"]
    RT --> EP["Service có endpoints Ready"]
    EP --> APP["HTTP(S) response đúng nội dung"]
```

Một bước trước có thể thành công mà bước sau thất bại. **Kết luận “hoạt động” chỉ nên dựa trên phép kiểm thử tại đường client thực tế** và trạng thái controller/ứng dụng tương ứng, không dựa một condition.

### 11.2. Kiểm tra backend trước khi quy lỗi Gateway

Một Service backend có thể tồn tại mà không có endpoint Ready:

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get service APP_SERVICE -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get endpointslices -l kubernetes.io/service-name=APP_SERVICE
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pods -o wide
```

Thay toàn bộ placeholder. Nếu Service selector/port sai hoặc Pod bị `ImagePullBackOff`/`CrashLoopBackOff`, `HTTPRoute ResolvedRefs=True` vẫn có thể được ghi khi Service reference **tồn tại hợp lệ**. Nó không phải health check của ứng dụng.

### 11.3. Kiểm tra Host header trên listener HTTP được cấp phép

Khi đã có **địa chỉ ingress có thể truy cập từ máy thử nghiệm** và một Route HTTP chỉ dùng cho lab:

```bash
curl --connect-timeout 5 -m 15 -v \
  -H 'Host: status-demo.apps.example' \
  http://APPROVED_GATEWAY_IP/
```

Thay `APPROVED_GATEWAY_IP` bằng IP thật đã xác minh, hostname bằng host được Gateway/listener/Route cho phép. Nếu không có HTTP listener trên port 80, **không** dùng phép thử này trên một HTTPS listener. Một số Gateway chỉ có địa chỉ private hoặc khác port; cần dùng đúng entrypoint.

Kiểm tra:

- TCP kết nối tới đúng địa chỉ/port.
- HTTP Host trùng với `HTTPRoute.spec.hostnames` và Gateway listener.
- Response code/body/headers đúng **backend dự kiến**, không chỉ là một `200` chung chung của proxy.
- Gateway access/error logs và application logs nếu có quyền.
- Độ trễ, mức độ sẵn sàng và lỗi lặp lại trong cửa sổ quan sát.

### 11.4. Với HTTPS phải kiểm chứng certificate/SNI

Nếu listener là HTTPS, đã có hostname và certificate hợp lệ:

```bash
curl --connect-timeout 5 -m 15 -v \
  --resolve status-demo.apps.example:443:APPROVED_GATEWAY_IP \
  https://status-demo.apps.example/
```

`--resolve` giữ hostname trong URL và TLS SNI nhưng kết nối tới IP chỉ định. Không dùng `curl -k` để che lỗi chứng chỉ khi xác nhận production readiness. Nếu certificate/hostname không hợp lệ hoặc Secret TLS chưa sẵn sàng, sửa certificate và listener theo quy trình thay vì bỏ xác minh TLS.

### 11.5. Những điều smoke test vẫn chưa bảo đảm

Một lần HTTP 200 từ client **không đảm bảo**:

- Mọi zone/node/replica đều phục vụ như nhau.
- Tất cả host/path/filter của Route được kiểm thử.
- Load balancer health/rollout hoàn toàn ổn định.
- Certificate không sắp hết hạn.
- Upstream không có lỗi 5xx rải rác khi tải tăng.

Với production, cần synthetic checks theo từng failure domain và các chỉ số lưu lượng thực tế (error rate, latency, traffic) cùng nguồn status mới nhất.

## 12. Lab A — Kiểm tra GatewayClass, Gateway và Route có sẵn (chỉ đọc)

Lab A có thể thực hiện nếu cluster lab đã cài Gateway API CRDs và người dùng có quyền đọc. **Không yêu cầu tạo bất kỳ resource** nào.

### 12.1. Điều kiện ban đầu

- Dùng cluster **dev/lab** được phê duyệt, không phải production.
- Ví dụ sử dụng context `kind-lab-k8s`; thay bằng tên context thực tế.
- Nếu `get gatewayclasses` hoặc `get gateways -A` bị RBAC từ chối, hỏi đội nền tảng danh sách được phép; **không tự cấp cluster-admin**.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s \
  api-resources --api-group=gateway.networking.k8s.io
kubectl --context=kind-lab-k8s get gatewayclasses
kubectl --context=kind-lab-k8s get gateways -A
kubectl --context=kind-lab-k8s get httproutes -A
```

Nếu không có Gateway API CRDs/controller, **dừng ở bài phân tích status mẫu**, không tự cài hệ thống mạng mới vào cluster đang dùng chung.

### 12.2. Xác định một GatewayClass có controller thực

Chọn một class đã tồn tại và có quyền đọc:

```bash
kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS -o yaml
```

Ghi:

```text
class name:
spec.controllerName:
metadata.generation:
status.conditions[type=Accepted]:
condition.observedGeneration:
controller version / scope (do đội nền tảng xác nhận):
```

Nếu `Accepted=False/Unknown` hoặc observedGeneration cũ, **không** mặc định class đã hoạt động. Kiểm tra controller health/parameters và nguồn status.

### 12.3. Đọc Gateway cụ thể

Chọn Gateway do đội nền tảng cho phép đọc:

```bash
kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml
```

Bảng tự ghi:

| Dữ kiện | Giá trị đọc từ cluster |
| --- | --- |
| `spec.gatewayClassName` | ... |
| `metadata.generation` | ... |
| `status.conditions[Accepted]` | ... |
| `status.conditions[Programmed]` | ... |
| `status.addresses[]` | ... |
| Tên từng listener, port, protocol | ... |
| `status.listeners[].conditions[]` | ... |
| `allowedRoutes` của listener | ... |
| `attachedRoutes` từng listener | ... |

Đánh giá listener dự định dùng, **không** chỉ Gateway tổng. Nếu listener bị `Conflicted=True` hoặc `ResolvedRefs=False`, liên hệ chủ sở hữu Gateway; không sửa controller/listener shared để thử.

### 12.4. Đọc Route đã được cấp phép

Nếu có một HTTPRoute thuộc namespace lab và được phép xem:

```bash
kubectl --context=kind-lab-k8s -n ROUTE_NAMESPACE \
  get httproute ROUTE_NAME -o yaml
```

Đối chiếu:

1. `spec.parentRefs` có chỉ đúng Gateway/listener không?
2. `status.parents[]` có entry tương ứng không?
3. `controllerName` có trùng controller owner của GatewayClass không?
4. `Accepted=True` và `ResolvedRefs=True` cho parent/generation đang xét không?
5. Nếu `Programmed` có mặt, giá trị là gì?
6. Backend Service có tồn tại và có endpoints Ready không?
7. Có đường client test HTTP(S) được đội nền tảng cho phép không?

**Điểm hoàn thành lab A:** Nêu kết luận theo từng tầng, ví dụ “route accepted/references resolved nhưng chưa chứng minh khả năng truy cập ngoài cluster”, thay vì một chữ `healthy` không có bằng chứng.

## 13. Lab B (tùy chọn) — Tạo HTTPRoute nhỏ trên Gateway lab đã được phê duyệt

Lab B chỉ làm khi **tất cả điều kiện** dưới đây được xác nhận:

- Gateway API CRDs và controller **đã được cài và hoạt động**.
- Đội nền tảng có **Gateway lab hiện hữu** cho phép HTTPRoute từ namespace riêng, với listener/hostname/port đã biết.
- Bạn có quyền tạo Namespace, ConfigMap, Deployment, Service, HTTPRoute trong namespace lab.
- Route/hostname không làm lộ backend không được phép hoặc xung đột route đang phục vụ.
- Cluster có thể pull `nginx:stable-alpine` và có đủ tài nguyên tối thiểu.
- Gateway/entrypoint cho phép kiểm thử ở vị trí người học, hoặc lab chỉ dừng ở status.

**Không tạo Gateway mới chỉ để làm bài này:** tạo Gateway có thể cấp public LB thật hoặc chi phí cloud. Nếu không có Gateway lab phù hợp, bỏ qua lab B và dùng các ví dụ status ở mục 5–9.

### 13.1. Xác minh `allowedRoutes` và hostname trước khi ghi

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml
kubectl --context=kind-lab-k8s \
  get gatewayclass APPROVED_CLASS -o yaml
```

Xác nhận:

- Gateway listener `name`, `protocol`, `port` và `hostname`.
- Listener `allowedRoutes.namespaces` có cho phép namespace sẽ tạo hay không.
- Listener `allowedRoutes.kinds` chấp nhận `HTTPRoute`.
- Hostname lab được phê duyệt và có phần giao với listener.
- Không có route khác tranh chấp hostname/path.
- Địa chỉ/đường truy cập HTTP(S) có được cấp phép cho lab không.

Ví dụ bên dưới giả định một listener HTTP tên `http`, cho phép namespace mới; **nếu cluster khác thì phải thay manifest cho khớp**, không tự chỉnh listener dùng chung.

### 13.2. Namespace và backend tự chứa

Tạo namespace riêng:

```bash
kubectl --context=kind-lab-k8s create namespace gateway-status-lab
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  auth can-i create httproutes.gateway.networking.k8s.io
```

Nếu namespace đã tồn tại, dừng và xác minh owner/resources trước khi dùng; không ghi đè namespace của người khác.

Lưu `gateway-status-backend.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: status-html
  namespace: gateway-status-lab
data:
  index.html: |
    <html><body>GATEWAY STATUS LAB OK</body></html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: status-web
  namespace: gateway-status-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: status-web
  template:
    metadata:
      labels:
        app: status-web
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
            periodSeconds: 5
            timeoutSeconds: 2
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
            name: status-html
---
apiVersion: v1
kind: Service
metadata:
  name: status-web
  namespace: gateway-status-lab
spec:
  type: ClusterIP
  selector:
    app: status-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Áp dụng khi đúng context/namespace đã được xác nhận:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f gateway-status-backend.yaml
kubectl --context=kind-lab-k8s apply \
  -f gateway-status-backend.yaml
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  rollout status deployment/status-web --timeout=180s
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get pods,services,configmaps -o wide
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get endpointslices -l kubernetes.io/service-name=status-web
```

Nếu Service không có endpoint Ready, phải sửa backend **trước khi** thử Gateway. Việc Deployment Ready cho biết app cơ bản hoạt động ở Pod; chưa chứng minh controller có đường tới đó.

### 13.3. HTTPRoute gắn vào Gateway lab **đã tồn tại**

Lưu `gateway-status-route.yaml`, thay **tất cả placeholder** theo Gateway đã được phê duyệt:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: status-demo
  namespace: gateway-status-lab
spec:
  parentRefs:
    - name: REPLACE_WITH_GATEWAY_NAME
      namespace: REPLACE_WITH_GATEWAY_NAMESPACE
      sectionName: REPLACE_WITH_APPROVED_LISTENER
  hostnames:
    - status-demo.apps.example
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: status-web
          port: 80
```

**Không áp dụng bản có placeholder.** Thay Gateway name/namespace, listener name và hostname lab đúng với `allowedRoutes` và listener. Nếu listener chỉ phục vụ một hostname hoặc yêu cầu TLS, chọn hostname/protocol tương thích. Không sửa Gateway shared để ép nó nhận route không được cấp phép.

Dùng server dry-run trước khi ghi:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f gateway-status-route.yaml
kubectl --context=kind-lab-k8s apply \
  -f gateway-status-route.yaml
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get httproute status-demo -o yaml
```

Server dry-run kiểm tra schema/admission **chứ không chứng minh controller Accepted**. Sau `apply`, controller cần thời gian reconcile bất đồng bộ.

### 13.4. Đọc status và đối chiếu generation

```bash
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get httproute status-demo \
  -o jsonpath='{.metadata.generation}{"\n"}{range .status.parents[*]}PARENT={.parentRef.name} NS={.parentRef.namespace}{"\n"}{range .conditions[*]}  {.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.observedGeneration}{"\n"}{end}{end}'

kubectl --context=kind-lab-k8s -n GATEWAY_NAMESPACE \
  get gateway GATEWAY_NAME -o yaml
```

Thay `GATEWAY_NAMESPACE` và `GATEWAY_NAME` bằng parent thực. Với route đã được nhận, kỳ vọng:

- Có entry `status.parents[]` trỏ tới đúng Gateway/controller.
- `Accepted=True` cho parent đó.
- `ResolvedRefs=True` nếu backend Service cùng namespace tồn tại và các ref hợp lệ.
- `observedGeneration` của conditions bằng `metadata.generation` của Route.
- Gateway và listener phù hợp có conditions mới nhất; `attachedRoutes` có thể tăng theo các Route attach được.
- `Programmed` có thể xuất hiện tùy cấp/implementation, và phải diễn giải đúng ngữ nghĩa.

Nếu bị `Accepted=False`, đọc `reason/message` trước khi sửa; rất có thể namespace bị `allowedRoutes` chặn hoặc hostname/sectionName không khớp. Không nới listener shared hoặc tạo `ReferenceGrant` không cần thiết chỉ để làm lab.

### 13.5. Kiểm chứng traffic nếu endpoint được phép

Chỉ khi có endpoint của Gateway lab và listener là HTTP:

```bash
curl --connect-timeout 5 -m 15 -v \
  -H 'Host: status-demo.apps.example' \
  http://APPROVED_GATEWAY_IP/
```

Kỳ vọng body có `GATEWAY STATUS LAB OK`. Nếu route dùng HTTPS, kiểm tra SNI/certificate bằng cách thích hợp ở mục 11; không chuyển sang HTTP chỉ vì tiện thử.

Phân biệt kết quả:

| Quan sát | Kết luận |
| --- | --- |
| `Accepted=True`, `ResolvedRefs=True`; `curl` thành công | Route được nhận và **đường test cụ thể** hoạt động |
| `Accepted=True`, `ResolvedRefs=True`; `curl` timeout | Xem Gateway address, LB/firewall, listener, DNS, dataplane |
| `Accepted=True`, `ResolvedRefs=False` | Sửa ref/backend theo reason/message trước khi kết luận |
| `Accepted=False` | Sửa attachment/listener/host/rule theo reason; không tự sửa Gateway shared |
| Không có `status.parents[]` | Kiểm tra parentRef/class/controller scope và thời gian reconcile |
| `curl` trả 404 nhưng status hợp lệ | Host/path chưa khớp, controller chưa cập nhật hoặc app/proxy trả 404 |
| `curl` trả 503 | Backend endpoints/proxy dataplane/health cần điều tra; không suy toàn bộ từ code |

### 13.6. Không cố tạo lỗi trên Gateway production

Để học condition âm tính, có thể **đọc ví dụ status ở mục 7–9** thay vì áp dụng Route cố tình thiếu backend lên một Gateway đang phục vụ thật. Nếu có Gateway **riêng** cho fault-injection và đã được phê duyệt, bài thực hành nâng cao có thể mô phỏng `BackendNotFound`/`NotAllowedByListeners`. Không thuộc yêu cầu lab cơ bản này.

## 14. Bảng xử lý sự cố condition theo lớp

### 14.1. Runbook điều tra theo thứ tự

1. **Đúng context/namespace và object?** Ghi tên, UID, `metadata.generation`, thời điểm thay đổi.
2. **Gateway API/controller đã tồn tại?** Kiểm tra CRDs, GatewayClass `Accepted` và owner `spec.controllerName`.
3. **Gateway có được nhận và lập trình?** Xem `status.conditions[]`, địa chỉ và `observedGeneration`.
4. **Listener dự định dùng có hợp lệ?** Xem tên/protocol/port/hostname/allowedRoutes cùng `status.listeners[]`.
5. **HTTPRoute được parent controller nhận không?** Đối chiếu `spec.parentRefs` với `status.parents[]`, `Accepted`, `ResolvedRefs` và generation.
6. **Tham chiếu hợp lệ?** Kiểm tra Service, backend port, ReferenceGrant khi có cross-namespace backend, TLS Secret nếu listener dùng.
7. **Ứng dụng sẵn sàng?** Service selector, EndpointSlice, Pod readiness/logs, NetworkPolicy.
8. **Data plane/entrypoint hoạt động?** LB address, route, firewall, DNS, TLS, HTTP Host/path, proxy logs.
9. **Sửa ở source of truth:** manifest/GitOps/controller policy theo quyền; không patch live tùy tiện.
10. **Xác minh sau sửa:** conditions cho generation mới + response đúng backend từ đường client thật, theo dõi lỗi và rollback nếu cần.

### 14.2. Bảng triệu chứng điển hình

| Triệu chứng | Cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy GatewayClass | CRDs/chưa cài API, thiếu RBAC, sai tên | Đội nền tảng xác minh API/controller và quyền |
| GatewayClass `Accepted=False` | Controller/parametersRef/identifier | Đọc reason/message, controller owner |
| Gateway `Accepted=Unknown` kéo dài | Controller chưa reconcile, RBAC hoặc scope | Health/controller events, generation |
| Gateway `Programmed=False` | Lập trình LB/proxy/listener chưa hoàn tất | Dataplane/controller logs, provider quotas |
| Gateway `Programmed=True` nhưng không có traffic | Address/reachability/DNS/firewall/TLS/app | Synthetic HTTP ở đúng listener/path |
| Gateway listener `Conflicted=True` | Port/protocol/hostname/listener rules xung đột | Kiểm tra toàn bộ listeners và policy |
| Listener `ResolvedRefs=False` | TLS Secret/kind/reference không hợp lệ | Sửa refs, không in secret data |
| Listener `attachedRoutes=0` | Route chưa attach, parentRefs/allowedRoutes/hostname | Đọc Route parent conditions và listener spec |
| Route không có `status.parents[]` | Sai parentRef, controller ngoài scope hoặc chưa reconcile | Kiểm tra Gateway existence, class/controller |
| Route `Accepted=False` `NotAllowedByListeners` | Gateway không cho namespace/kind attach | Xác minh allowedRoutes, không tự nới public gateway |
| Route `Accepted=False` `NoMatchingListenerHostname` | Hostname/sectionName không phù hợp | So route host với listener hostname |
| Route `Accepted=True`, `ResolvedRefs=False` | Backend thiếu hoặc thiếu ReferenceGrant | Đọc `BackendNotFound`/`RefNotPermitted` |
| Route `Accepted=True`, HTTP 404 | Route chưa được lập trình, Host/path mismatch, proxy/app 404 | So hostname, listener, status mới và logs |
| Route status tốt, HTTP 503 | Service có thể không có backend Ready | Kiểm tra EndpointSlice, readiness, proxy logs |
| HTTP 200, condition generation cũ | Controller chưa xác nhận spec mới | Kiểm tra revision/đường test, đợi reconcile |
| Một parent hoạt động, parent khác lỗi | Mỗi `status.parents[]` độc lập | Phân tích đúng parent/controller |
| TLS handshake failure | Certificate/SNI/listener/TLS mode | Xác minh hostname, cert SAN và Secret |
| Route sau rollout vẫn trỏ backend cũ | Status generation/Controller cache, Service refs, GitOps race | So spec hiện tại, status, endpoints và dataplane |

### 14.3. Ý nghĩa của `kubectl get` tổng quan

Các bảng `kubectl get gateways` hay `kubectl get httproutes` có thể tóm tắt `ADDRESS`, hostnames hoặc conditions theo cột do CRD định nghĩa. Cột tóm tắt thường **không thể hiện đầy đủ mọi condition ở mọi parent/listener**.

Vì vậy trong incident:

- Dùng bảng để **chọn object**.
- Dùng `get -o yaml/json` để **đọc status đầy đủ**.
- Dùng `describe`/Events và controller logs khi status không đủ.
- Dùng HTTP(S) synthetic test để **xác nhận dataplane**.

Không xem một cột “Accepted” của công cụ dưới dạng tóm tắt là bằng chứng duy nhất cho toàn bộ hệ thống.

## 15. Automation, giám sát và tiêu chí rollout

### 15.1. Điều kiện “configuration reconciled” nên viết rõ

Với một Gateway cụ thể, bước xác minh cấu hình có thể yêu cầu:

- `GatewayClass Accepted=True` và observedGeneration hiện tại.
- `Gateway Accepted=True` và `Programmed=True` cho generation hiện tại (theo condition của implementation).
- Listener HTTP/HTTPS đang dùng `Accepted=True`, `Programmed=True` nếu được báo và không có `Conflicted=True`.
- HTTPRoute có entry `status.parents[]` **đúng parent/controller** với `Accepted=True`, `ResolvedRefs=True` cho route generation hiện tại.
- Không có condition lỗi liên quan route/backend/listener mà SLO yêu cầu phải xử lý.

**Đây là điều kiện về cấu hình**, không phải hết quy trình. Sau đó phải có bước request test.

### 15.2. Điều kiện “traffic ready” nên bao gồm bằng chứng độc lập

Đối với production:

1. Đường mạng client phù hợp đến Gateway listener.
2. TLS chain/hostname và redirect/auth nếu cần.
3. HTTP status/body/headers của **backend mong đợi** trên host/path cụ thể.
4. EndpointSlice có backend Ready và metrics ứng dụng phù hợp.
5. Error rate/latency dưới ngưỡng SLO trong thời gian quan sát.
6. Nếu đa zone/node, có health checks đại diện từ những vị trí quan trọng.
7. Có rollback và người chịu trách nhiệm khi một phần control plane/data plane lệch nhau.

**Không gọi một route là “Healthy” chỉ vì `Programmed=True`** nếu HTTP(S) probe từ client quan trọng đang thất bại.

### 15.3. Giám sát status không dùng số lượng condition True

Một hệ thống cảnh báo nên:

- Truy xuất từng condition **theo type** và scope (GatewayClass/Gateway/listener/Route parent).
- Cảnh báo generation chậm cập nhật bất thường sau thay đổi.
- Phân biệt `False`, `Unknown`, missing status và negative-polarity errors.
- Gắn owner/controller, namespace, Gateway, listener và Route vào alert.
- Kết hợp controller error metrics, proxy 5xx, DNS/TLS failures và endpoint health.
- Giảm false positives bằng thời gian chờ reconcile hợp lý, không đánh báo động tức thời mỗi lần `apply`.
- Tránh chứa Secret value, token/cookie hoặc dữ liệu nhạy cảm trong logs/traces.

### 15.4. Kiểm soát quyền và phạm vi

Với môi trường nhiều nhóm:

- Đội nền tảng quản GatewayClass, listener/Gateway shared và controller.
- Đội ứng dụng quản HTTPRoute/Service/Deployment trong namespace được phép.
- `allowedRoutes` giới hạn namespace có thể attach vào listener.
- `ReferenceGrant` do namespace **đích** quản lý khi chấp nhận backend refs cross-namespace.
- RBAC/admission và policy bảo mật kiểm soát ai có thể làm lộ Service ra gateway public.
- Không tự tạo Gateways/Listeners công khai hoặc đổi hostname của ứng dụng khác để kiểm thử condition.

Đọc status thường không cần quyền ghi; không tự dùng cluster-admin khi chỉ cần `get/list/describe` Gateway/Route và Service.

## 16. Cleanup lab và các lưu ý an toàn

Nếu đã thực hiện lab B, trước khi dọn xác nhận chỉ có resource thử nghiệm của bài:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n gateway-status-lab \
  get httproutes,deployments,services,configmaps,pods
kubectl --context=kind-lab-k8s get namespace gateway-status-lab
```

**Chỉ khi** namespace `gateway-status-lab` được tạo riêng cho bài, không có dữ liệu/workload của người khác và có quyền xóa:

```bash
kubectl --context=kind-lab-k8s delete namespace gateway-status-lab
```

Việc xóa namespace yêu cầu xóa **mọi resource namespaced** trong đó. Nếu namespace dùng chung, không xóa cả namespace; chỉ xóa đúng HTTPRoute/Service/Deployment/ConfigMap lab đã xác minh ownership.

**Không xóa** GatewayClass, Gateway shared, controller, TLS Secret, `ReferenceGrant` của nhóm khác hoặc cloud load balancer để “dọn lab”. Những tài nguyên đó không được bài này tạo ra.

## 17. Bài tập và tình huống kiểm tra

### Bài 1 — `observedGeneration` và trạng thái cũ

`Gateway.metadata.generation=7`. `status.conditions[Accepted]` có `status=True`, `observedGeneration=6`, còn `Programmed=True`, `observedGeneration=7`. Có được nói Gateway hiện tại đã được chấp nhận và lập trình hoàn toàn không? Cần xác minh thêm điều gì?

### Bài 2 — Route có hai parent

HTTPRoute gắn Gateway A và B. Entry A có `Accepted=True`/`ResolvedRefs=True`; entry B có `Accepted=False` với reason `NotAllowedByListeners`. Bạn nên báo trạng thái theo cấu trúc nào? HTTP tới endpoint A thành công có chứng minh endpoint B hoạt động không?

### Bài 3 — `Accepted=True` nhưng backend sai

Một Route có hai backendRefs cùng weight, Service thứ hai không tồn tại. Condition ở parent là `Accepted=True`, `ResolvedRefs=False`, `reason=BackendNotFound`. Vì sao không mâu thuẫn? Hãy mô tả rủi ro với traffic và cách sửa an toàn.

### Bài 4 — Không có `status.parents[]`

Bạn tạo HTTPRoute tham chiếu `ingress-platform/unknown-gateway` nhưng Route status rỗng. Có thể chờ chắc chắn một `Accepted=False` xuất hiện không? Phải kiểm tra `parentRefs`, GatewayClass/controller scope và namespace nào?

### Bài 5 — Listener conflict

Gateway có hai listener trùng port/protocol/hostname theo cách API coi là không phân biệt được. Một listener báo `Conflicted=True`. Tại sao không thể coi `status.addresses[]` có IP là bằng chứng cả hai listener đều hoạt động?

### Bài 6 — `allowedRoutes` và `ReferenceGrant`

HTTPRoute thuộc namespace `orders` gắn Gateway namespace `edge` và trỏ backend Service ở namespace `catalog`. Hãy chỉ ra **hai quyền tham chiếu khác nhau** cần xét: `allowedRoutes` ở đâu, `ReferenceGrant` do namespace nào cấp? Vì sao chỉ tạo một trong hai là chưa đủ?

### Bài 7 — Gateway Programmed nhưng HTTP timeout

Gateway báo `Accepted=True`, `Programmed=True`, `addresses[0]=IP`; HTTPRoute báo `Accepted=True`, `ResolvedRefs=True`. `curl` tới IP từ laptop timeout. Liệt kê cách kiểm tra private/public address, firewall, LB listener, Route Host, Service endpoints và DNS.

### Bài 8 — HTTP 503 sau rollout backend

Gateway và Route conditions vẫn tốt nhưng Deployment backend vừa rolling update, tạm thời không có Pod Ready. Vì sao `ResolvedRefs=True` không thay thế readiness? Bạn cần đọc những trường Service/EndpointSlice/Pod nào?

### Bài 9 — Tính đúng đắn của script CI

Một CI pipeline đọc `.status.parents[0].conditions[0].status=="True"` rồi thông báo route healthy. Hãy nêu ít nhất năm lỗi thiết kế và đề xuất tiêu chí tốt hơn bằng scope, condition type, generation và HTTP probe.

### Bài 10 — Đọc dữ liệu status minh họa

Cho trạng thái:

```yaml
metadata:
  generation: 4
status:
  parents:
    - parentRef:
        name: edge-gw
      controllerName: example.com/gateway-controller
      conditions:
        - type: Accepted
          status: "True"
          observedGeneration: 4
          reason: Accepted
          lastTransitionTime: "2026-11-29T03:00:00Z"
        - type: ResolvedRefs
          status: "False"
          observedGeneration: 4
          reason: RefNotPermitted
          lastTransitionTime: "2026-11-29T03:00:00Z"
```

Hãy viết kết luận **hai câu** phân biệt điều được chấp nhận và lỗi permission reference. Đưa ra ba lệnh/nguồn chỉ đọc để tìm Gateway listener, backend namespace và ReferenceGrant. Không dùng tên `example.com/gateway-controller` giả để dò cluster thật.

### Bài 11 — Một bản ghi status lâu không đổi

`lastTransitionTime` của `Accepted=True` là 30 ngày trước, `metadata.generation=2` và `observedGeneration=2`, controller vẫn khỏe. Có phải status chắc chắn stale không? Tại sao timestamp này không mang ý nghĩa “controller kiểm tra lần cuối”?

### Bài 12 — Viết runbook xác nhận production rollout

Lập runbook có hai giai đoạn: (1) **control plane/configuration** — GatewayClass, Gateway, listener, HTTPRoute parent conditions/generation; (2) **data plane/application** — DNS/TLS, HTTP(S) request, đúng backend, error rate/latency và rollback. Nêu bằng chứng nào cần lưu cho ca trực và điều kiện dừng rollout khi test thất bại.

## 18. Ghi nhớ trọng tâm và tài liệu tham khảo

- **Không có một field “Gateway healthy” duy nhất.** Phải kiểm tra từng cấp GatewayClass, Gateway, listener và HTTPRoute per-parent.
- **`Accepted=True` là chấp nhận cấu hình đủ để xử lý**, không đảm bảo mọi backend valid, data plane đang phục vụ hoặc client kết nối được.
- **`Programmed=True` là mốc controller đã lập trình dataplane**, không phải chứng minh HTTP 200 hoặc TLS/public DNS đúng.
- **`ResolvedRefs=True` nói các references hợp lệ**, không nói backend Pod Ready. `ResolvedRefs=False` cần đọc `reason/message`; Route có thể vẫn `Accepted=True`.
- **`Conflicted=True` ở listener là tín hiệu sự cố**, khác chiều với Accepted/Programmed.
- **`observedGeneration` phải so với `metadata.generation` của đúng object**, kể cả status listener/parent; status cũ không xác minh spec mới.
- **`HTTPRoute.status.parents[]` có thể chứa nhiều entry**, mỗi entry tương ứng parent/controller. Không đoán từ phần tử đầu tiên.
- **Không có route parent status** có thể là do parentRef sai hoặc ngoài controller scope, không phải `Accepted=False` mặc định.
- **`allowedRoutes` cho phép attachment Route → Gateway**, còn **`ReferenceGrant`** dùng cho cross-namespace references như Route → Service backend.
- **Vận hành an toàn:** đọc status trước, xác minh controller và backend, rồi kiểm tra end-to-end HTTP(S). Không tạo Gateway/LB public hoặc sửa Gateway shared chỉ để tập lab.

### Tài liệu chính thức và tham khảo

- [Gateway API — Troubleshooting and Status](https://gateway-api.sigs.k8s.io/docs/concepts/troubleshooting/)
- [Gateway API — GatewayClass](https://gateway-api.sigs.k8s.io/reference/api-types/gatewayclass/)
- [Gateway API — Gateway](https://gateway-api.sigs.k8s.io/reference/api-types/gateway/)
- [Gateway API — HTTPRoute](https://gateway-api.sigs.k8s.io/reference/api-types/httproute/)
- [Gateway API — Implementer's Guide: Status Conditions](https://gateway-api.sigs.k8s.io/guides/implementers-guide/)
- [Gateway API — API Specification](https://gateway-api.sigs.k8s.io/reference/api-spec/)
- [Gateway API — ReferenceGrant](https://gateway-api.sigs.k8s.io/reference/spec/#gateway.networking.k8s.io/v1beta1.ReferenceGrant)
- [Gateway API — Cross-Namespace Routing](https://gateway-api.sigs.k8s.io/guides/multiple-ns/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
