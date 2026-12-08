# Khoanh vùng Kubernetes Service sai targetPort, EndpointSlice hoặc NetworkPolicy

## 1. Mục tiêu, phạm vi và nguyên tắc an toàn

Trong chương **Thực hành tổng hợp** của mô-đun **NETWORK_TROUBLESHOOTING**, chúng ta chẩn đoán một lỗi thường gặp: **client Pod không truy cập được Service Kubernetes**, hoặc có lúc được, lúc timeout/503. Người điều tra có thể nhìn thấy Service `ClusterIP`, Pods `Running` và DNS phân giải thành công nhưng vẫn không biết điểm lỗi nằm ở đâu.

Bài này tập trung ba nhóm nguyên nhân có bề ngoài giống nhau:

1. **Service `targetPort` sai**: gói đến đúng Pod nhưng được gửi tới cổng không có ứng dụng lắng nghe, hoặc tên cổng không khớp metadata của container.
2. **EndpointSlice không có endpoint/port khả dụng**: Service selector không chọn đúng Pod, Pod không Ready, endpoint đang terminating, hoặc EndpointSlice thủ công sai/khác với Service.
3. **NetworkPolicy chặn traffic**: source Pod bị hạn chế egress, destination Pod bị hạn chế ingress, policy chọn sai labels/namespaces/ports, hoặc luồng DNS bị chặn trước khi client có được IP.

Thực tế còn có **DNS, kube-proxy/eBPF dataplane, CNI cross-node routing, listener chỉ bind loopback, mTLS/service mesh, Ingress/Gateway, TLS/HTTP và application bugs**. Quy trình sẽ tách lớp để không quy mọi timeout cho NetworkPolicy hay sửa `targetPort` theo phỏng đoán.

Sau bài học, học viên có thể:

- Vẽ đường **Pod client → Service DNS/ClusterIP:port → EndpointSlice selected endpoint → PodIP:targetPort → application listener**.
- Đọc `Service.spec.ports[].port`, `targetPort`, `name`, `protocol`, `selector` và phân biệt port số với **named target port**.
- Đọc `EndpointSlice` đúng nhãn `kubernetes.io/service-name`, xem `addresses`, `ports`, `conditions.ready/serving/terminating`, `targetRef`, address family.
- Xác định tại sao Pod `Running` chưa chắc được chọn hoặc phục vụ: labels, readiness, startup/termination, app listener, `127.0.0.1` vs `0.0.0.0`.
- Đánh giá **ingress + egress NetworkPolicy** theo CNI thực sự hỗ trợ, namespace/pod selectors, additive allow rules, port/protocol và DNS dependency.
- Thiết kế phép thử từ **đúng source Pod** tới **Service name:port**, **ClusterIP:port** và **PodIP:targetPort**, cùng giới hạn của mỗi phép thử.
- Dùng lệnh `kubectl` đọc trạng thái, logs có giới hạn, phép TCP/HTTP nhỏ và evidence packet capture khi được cấp quyền.
- Đưa ra kết luận **Observed / Configured / Hypothesis**, giữ lại bằng chứng và thay đổi có owner/approval/canary/rollback.

> **Nguyên tắc:** `Service port`, `targetPort`, `EndpointSlice port` và **cổng ứng dụng thật sự listen** là bốn điều cần đối chiếu, không được xem chúng luôn bằng nhau.

### 1.1. Quy định lab an toàn

Các YAML và địa chỉ bên dưới là **mẫu học tập**, không phải yêu cầu áp dụng vào cluster production. Lệnh `kubectl get`, `describe`, `logs` chủ yếu chỉ đọc. `kubectl exec` mở một process trong container, `curl` tạo traffic, `kubectl debug` tạo/thay resource và packet capture có thể cần đặc quyền: chỉ dùng khi đã được cấp phép, có thời hạn và giới hạn lưu lượng. **Không tự xóa NetworkPolicy, restart Pods, sửa Service, đổi selector hoặc chạy privileged debug Pod để thử.**

## 2. Sơ đồ chuẩn của bài và các tuple phải nhớ

Giả sử namespace `shop` chứa một frontend client và ứng dụng backend tên `orders`.

~~~text
Namespace shop

[frontend Pod]
 IP 10.244.1.12
       |
       | HTTP GET http://orders.shop.svc.cluster.local:80/health
       | DNS lookup -> 10.96.42.10 (ClusterIP)
       v
[Service orders]
 ClusterIP 10.96.42.10
 spec.ports[].port: 80/TCP
 spec.ports[].targetPort: 8080
 selector: app=orders
       |
       | dataplane selects a ready endpoint
       v
[EndpointSlice for orders]
 endpoint A: 10.244.2.31, TCP port 8080, ready
 endpoint B: 10.244.3.32, TCP port 8080, ready
       |
       v
[Pod orders-a or orders-b]
 app LISTEN 0.0.0.0:8080/TCP
 HTTP /health -> 200 (assuming app healthy)
~~~

Đây là mô hình **Service có selector, ClusterIP, giao thức TCP**. Địa chỉ `10.96.42.10` là ví dụ; cổng 80 ở Service và 8080 ở Pod được chọn có chủ đích để người học phân biệt. Tên cluster DNS domain thường là `cluster.local` nhưng có thể được tùy chỉnh: **không mặc định** mọi cluster sử dụng suffix này.

### 2.1. Bảng đối chiếu các điểm quan sát

| Điểm | Destination được thấy | Trường nào điều khiển | Điều còn chưa chứng minh |
| --- | --- | --- | --- |
| Client gọi hostname | `orders.shop.svc.cluster.local:80` | DNS search/resolver, URL | Có TCP handshake |
| DNS answer | `10.96.42.10` | Service ClusterIP/DNS | Có endpoint khỏe |
| Service virtual address | `10.96.42.10:80/TCP` | `spec.ports[].port` | Port Pod đúng |
| Selected endpoint | `10.244.2.31:8080/TCP` | EndpointSlice + Service targeting | App đang LISTEN |
| Backend listener | `0.0.0.0:8080` | App runtime binding | Source Pod được policy cho phép |
| HTTP response | `200` hoặc lỗi tương ứng | App/proxy behavior | Mọi client/Pod đều hoạt động |

Một Service có thể có **nhiều ports** và giao thức TCP, UDP hoặc SCTP nếu cluster hỗ trợ. Phải luôn ghép **đúng Service port name/protocol**, không chỉ nhìn số port đầu tiên trong `kubectl get svc`.

### 2.2. Một hostname không phải một kết nối xuyên suốt

Kube-proxy iptables/IPVS hoặc eBPF Service dataplane có thể **rewrite destination** từ ClusterIP:servicePort sang PodIP:targetPort. Nếu client và backend qua service mesh sidecars/waypoints hoặc L7 ingress, có thể xuất hiện **TCP connection mới** ở proxy, nên source IP/port ở backend không nhất thiết bằng source socket gốc của frontend.

### 2.3. Quy trình data-plane phụ thuộc triển khai

Không bắt buộc mọi cluster có cùng `iptables` chains. Kubernetes Service có thể được thực hiện bởi kube-proxy (iptables, IPVS hoặc mode khác tùy phiên bản) hay eBPF CNI. NAT và policy enforcement có thể xảy ra ở các hook khác nhau, nên thiếu một iptables rule trên node **không đủ chứng minh** Service routing hỏng.

## 3. Điều gì phải đúng để Service truy cập được?

Một yêu cầu TCP/HTTP từ client Pod tới Service thành công cần **đồng thời** nhiều điều kiện:

1. Client lấy được **đúng hostname/IP và port** (DNS hoặc IP tường minh).
2. Service tồn tại trong **đúng namespace**, có `ClusterIP`, đúng `ports[].port`/`protocol`.
3. Service chọn được **endpoint đúng và phù hợp** theo selector/EndpointSlice, readiness/termination/traffic policy.
4. Endpoint có **PodIP và target port** mà dataplane có thể route tới.
5. Ứng dụng backend **listen trên địa chỉ Pod có thể đến và đúng port/protocol**.
6. Dataplane/L3/CNI có đường đi và về giữa source/backend, bao gồm cross-node nếu có.
7. Source egress và destination ingress policies cho phép luồng **theo semantics của plugin**, cùng các chính sách khác như cloud firewall/service mesh.
8. TCP handshake, TLS (nếu có), HTTP/gRPC request và response hoàn tất trong deadline.

Nếu một kiểm tra thành công, nó chỉ xác minh **phạm vi của kiểm tra đó**. Ví dụ DNS success không xác minh endpoint, TCP success không chứng minh TLS cert/HTTP path, và `Pod Ready=True` không tự chứng minh mọi client được NetworkPolicy cho phép.

### 3.1. Các lớp lỗi quan sát được

| Triệu chứng | Lớp cần khoanh | Không nên kết luận ngay |
| --- | --- | --- |
| `NXDOMAIN` cho Service FQDN | DNS/tên/namespace | TargetPort sai |
| DNS trả ClusterIP, connect timeout | Service data-plane, NetworkPolicy, CNI, listener/return path | DNS hỏng |
| DNS trả ClusterIP, TCP refused/RST | Listener/endpoint/REJECT/proxy reset | NetworkPolicy chắc chắn deny |
| Service trả 503/no healthy upstream | Endpoint availability, proxy route, readiness, app | Kubernetes chắc không có Pod |
| PodIP:8080 OK, Service:80 fail | Service mapping, selected endpoints, Service path vs direct path | NetworkPolicy đã được loại trừ hoàn toàn |
| Client A gọi được, client B không | Egress, selectors, namespace, node/topology, mesh identities | Backend app luôn sai |
| TCP connect OK, HTTP 404 | Host/route/path/app layer | NetworkPolicy chặn TCP |
| HTTP 200 từ one endpoint, intermittently 503 | Endpoint-specific/readiness/rollout/retry/topology | Cả Service sai targetPort |

## 4. Đọc Service: port, targetPort, selector và protocol

Một Service chuẩn trong lab:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
~~~

### 4.1. Phân biệt bốn khái niệm

- `port: 80` — cổng **client gọi trên Service virtual IP/DNS**.
- `targetPort: 8080` — cổng đích **ở endpoint Pod** mà Service chuyển tới khi chọn backend.
- `containerPort: 8080` trong Pod template — **metadata khai báo** cổng của container; không tự mở socket và, với targetPort số, không nhất thiết phải khai báo để ứng dụng nghe cổng đó.
- **Actual listening socket** — phải xác minh bằng app startup logs, `ss -lnt` trong đúng Pod network namespace hoặc TCP test.

Một ứng dụng chạy ở `8080` nhưng Service đặt `targetPort: 9090` có thể khiến gói đến đúng PodIP ở **port 9090** và fail. Lỗi hiển thị có thể timeout, RST/refused hoặc HTTP proxy 503/502, tùy dataplane/policy/listener.

### 4.2. targetPort là tên, không phải số

Cấu hình đúng dùng named port:

~~~yaml
# Service fragment minh họa:
ports:
  - name: http
    port: 80
    protocol: TCP
    targetPort: http-api
~~~

Trong Pod template:

~~~yaml
containers:
  - name: orders
    image: example.invalid/orders:lab-only
    ports:
      - name: http-api
        containerPort: 8080
        protocol: TCP
~~~

`targetPort: http-api` được giải qua **named container port** trên Pod endpoint, không phải tên Service port `http`. Nếu Pod khai `name: web` mà Service dùng `http-api`, chúng **không khớp**. Backend listener vẫn có thể chạy trên 8080 nhưng named-port resolution không có giá trị hợp lệ.

Một Service có thể nhắm các Pods với **port số khác nhau** nếu mỗi Pod định nghĩa cùng tên `http-api` ánh xạ tới port số riêng; EndpointSlice cần thể hiện port đã được giải ứng với nhóm endpoints. Đừng gán một port cố định cho mọi Pod khi dùng named targetPort mà chưa đọc EndpointSlices.

### 4.3. Service port, NodePort và Ingress port không đồng nghĩa

Với Service type NodePort/LoadBalancer, `nodePort` (nếu có) là cổng trên node dành cho đường ngoài; vẫn khác `port` của Service và `targetPort` của Pod. Ingress/Gateway controller thường route tới **Service port**, sau đó Service mới chọn Pod targetPort. Nếu bên ngoài gọi `https://api.example.test:443`, không có nghĩa Pod phải listen 443.

### 4.4. Service selector chỉ được áp cho Services có selector

Nếu `spec.selector` tồn tại, control-plane controller quản lý EndpointSlices tương ứng theo Pods được chọn. Với Service **không có selector**, endpoints có thể được tạo thủ công qua EndpointSlice phù hợp và các điều kiện endpoint/service có thể khác; `kubectl get pods -l ...` không đủ. Tránh sửa selector khi thiết kế chủ ý dùng externally managed endpoints.

### 4.5. Lệnh đọc Service

~~~bash
kubectl config current-context
kubectl -n shop get svc orders -o yaml
kubectl -n shop describe svc orders

# Danh sách Services và cổng trong namespace:
kubectl -n shop get svc -o wide
~~~

`kubectl describe svc` có thể hiển thị endpoints theo công cụ/version; dùng **EndpointSlice** để kiểm tra chi tiết conditions, ports và address family. Luôn xác minh context/namespace tránh đọc hoặc thay nhầm cluster.

## 5. Đọc EndpointSlice: Service có backend nào thực sự?

EndpointSlice là nguồn API dùng để biểu diễn **tập endpoints, port, điều kiện và metadata** cho Service. Một Service có thể có **nhiều EndpointSlices**; không được chọn đúng một Slice rồi kết luận toàn Service không có endpoint.

### 5.1. Ví dụ EndpointSlice được controller quản lý

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-abc12
  namespace: shop
  labels:
    kubernetes.io/service-name: orders
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.244.2.31
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: orders-a
  - addresses:
      - 10.244.3.32
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: orders-b
~~~

Dữ liệu **minh họa**, các trường `serving`/`terminating` có thể không có/không được điền theo version/controller. Không thay đổi EndpointSlice do controller quản lý bằng tay; controller có thể ghi đè và gây điều kiện race.

### 5.2. Lệnh đọc toàn bộ các Slice thuộc Service

~~~bash
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o wide

kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o yaml
~~~

Nếu không có resource phù hợp, kiểm tra Service selector, Pod labels/readiness, quyền RBAC, namespace và Service type. Đừng tự kết luận “Kubernetes hỏng” khi thực ra Service là ExternalName hoặc không dùng EndpointSlice như một ClusterIP selector Service.

### 5.3. ready / serving / terminating không thay thế nhau

- `ready: true` thường cho biết endpoint **được coi sẵn sàng cho traffic mới** theo điều kiện của controller/Service.
- `serving` có thể cho biết endpoint vẫn phục vụ trong khi đang terminating.
- `terminating: true` gắn với quá trình kết thúc Pod/endpoint.

EndpointSlice conditions có một số trường hợp default/compatibility như `publishNotReadyAddresses` và legacy/terminating semantics. **Không kết luận một endpoint luôn/không bao giờ nhận traffic chỉ từ một boolean**; cần xem Service policy, controller, dataplane, graceful termination và đúng version.

### 5.4. Endpoint IP:port khác Service VIP:port

Dữ liệu đúng trong lab:

~~~text
Service DNS  orders.shop.svc.cluster.local
ClusterIP    10.96.42.10
Service      TCP/80
Endpoint A   10.244.2.31:8080
Endpoint B   10.244.3.32:8080
~~~

Nếu actual EndpointSlice ghi TCP/9090 trong khi app chỉ listen 8080, phải xác minh **Service targetPort** và named-port resolution. Nếu endpoints rỗng nhưng Pods có labels, xem readiness selector. Nếu endpoints trỏ IP Pod không còn tồn tại, xem controller lag/manual Slices và rollout timeline; không đoán.

### 5.5. EndpointSlice có thể chưa phản ánh tức thì một thay đổi

Đặc biệt khi rollout, readiness transitions, terminating Pods hoặc control-plane lag, một snapshot sau incident có thể khác dữ liệu lúc lỗi. Ghi **resourceVersion, conditions, generation, Pod UID, timestamps/events, request time** để tránh gán lỗi lịch sử dựa trên trạng thái hiện tại.

## 6. Pod labels, readiness và listener thực sự

### 6.1. Service selector là phép khớp label chính xác

Ví dụ:

~~~yaml
# Service:
selector:
  app: orders
  component: api
~~~

Chỉ Pods có **cả** `app=orders` **và** `component=api` được chọn theo selector. Một Pod `app=orders, component=worker` dù Running sẽ không được chọn. Kubernetes Service selector không chọn Pods dựa theo Deployment name hoặc image tag.

### 6.2. Lệnh đọc Pod/labels/conditions

~~~bash
kubectl -n shop get pods -o wide --show-labels
kubectl -n shop get pods \
  -l app=orders,component=api -o wide

# Thay orders-a bằng tên Pod đang tồn tại đã kiểm tra:
kubectl -n shop describe pod orders-a
kubectl -n shop get pod orders-a -o yaml
kubectl -n shop logs orders-a --since=10m --tail=150
~~~

`kubectl get pods` là snapshot. Pod `Running` cho biết phase, **không đồng nghĩa** Ready=True, app đã listen port, network policy cho phép, hoặc request thành công. Nếu `kubectl logs` thiếu HTTP request, request có thể fail trước khi đến app, app logging sampled/disabled hoặc do proxy chặn.

### 6.3. Listener bind loopback là lỗi khác targetPort

Một ứng dụng có thể in:

~~~text
Started HTTP server on 127.0.0.1:8080
~~~

Từ chính Pod, `curl http://127.0.0.1:8080/health` có thể thành công, nhưng Service chuyển tới **PodIP:8080**, không phải loopback. Tùy app/netns, packet từ Pod khác tới PodIP:8080 có thể bị từ chối/timeout; cần app bind `0.0.0.0:8080` hoặc PodIP thích hợp theo thiết kế.

**Không thay `targetPort` nếu app nghe đúng số port nhưng chỉ bind loopback**; phải xác minh listener bind address.

### 6.4. Readiness và endpoint availability

Readiness probe kiểm tra khả năng nhận traffic theo **phép thử được cấu hình**, không chứng minh tất cả HTTP routes/dependencies đều khỏe. Probe có thể đánh fail vì sai `path`, wrong port, quá chặt timeout hoặc app thật sự không sẵn sàng. Nếu Pod NotReady, EndpointSlice thường sẽ đánh endpoint không sẵn sàng cho ordinary traffic; ngoại lệ/behavior khác theo Service/config.

Dùng `kubectl describe pod` để xem probe failures/events và **thời điểm**. Không tắt readiness probe để “ép Service có endpoint” trên production khi chưa xác định nguyên nhân.

### 6.5. ContainerPort khai báo không mở socket

Khai báo `containerPort: 8080` không tự làm tiến trình listen TCP/8080. Cần xem application config/logs hoặc, khi được phép:

~~~bash
# Lệnh này tạo process trong container; dùng có kiểm soát.
# Nhiều production images không có ss/sh.
kubectl -n shop exec orders-a -- ss -lnt
~~~

Nếu không có `ss` và trả “executable not found”, đó **không phải bằng chứng app không listen**. Thay bằng app metrics, Pod logs, CNI/pod netns monitoring được phê duyệt hoặc một debug session riêng có owner.

## 7. NetworkPolicy: có chọn đúng Pod, đúng chiều và đúng cổng không?

Kubernetes `NetworkPolicy` chuẩn định nghĩa policy **theo Pod**. Một policy trong namespace chọn destination Pods bằng `podSelector`, với `policyTypes` Ingress/Egress. Policy enforcement phụ thuộc **CNI/network plugin thực sự hỗ trợ NetworkPolicy**; object API tồn tại không tự chứng minh dataplane đã enforce.

### 7.1. Không có policy chọn Pod khác với có policy default-deny

- Nếu một Pod **không bị policy nào chọn** cho chiều ingress, lưu lượng ingress thường được phép theo Kubernetes NetworkPolicy model (nhưng vẫn có firewall/mesh/ACL khác).
- Khi có một policy **chọn Pod** cho Ingress, Pod có thể trở thành **ingress-isolated**; traffic được cho phép bởi **union of allow rules** trong các policy chọn Pod cho chiều đó.
- Tương tự cho Egress: phải phân biệt **source Pod egress isolation** và **destination Pod ingress isolation**.
- NetworkPolicy chuẩn mang semantics **allow-list additive**, không có deny rule ưu tiên theo thứ tự trong API NetworkPolicy cơ bản; một số CNIs có CRDs GlobalNetworkPolicy/deny đặc thù ngoài chuẩn.

### 7.2. Policy default-deny ingress minh họa

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-deny-all-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress: []
~~~

Policy này **isolates ingress** vào Pods có `app=orders`; nếu không có policy nào khác cho phép traffic tới chúng, requests vào ứng dụng có thể fail. Nhưng khi có policy khác chọn cùng Pods và cho phép frontend, union of allows có thể mở đường dù default-deny policy còn tồn tại. Vì vậy **không xem chỉ một NetworkPolicy rồi kết luận blocked**.

### 7.3. Policy allow frontend cùng namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Trong ví dụ, `podSelector` ở `ingress[].from` chọn source Pods **cùng namespace shop**; nếu frontend nằm ở namespace `web`, rule này không cho phép nó. NetworkPolicy port 8080 biểu thị **traffic tới backend Pod port** theo kịch bản đơn giản; với Service translation và các CNI, thời điểm NAT so với policy enforcement **không được Kubernetes chuẩn quy định chi tiết**, nên phải kiểm tra behavior/flow logs của plugin khi điều tra cổng.

### 7.4. Hai network directions có thể cùng bắt buộc

Giả sử frontend Pod có **egress default-deny** và backend orders có **ingress default-deny**. Để TCP từ frontend đến orders thành công, cần:

- Egress allowance của frontend tới backend theo điều kiện/port/protocol của policy và dataplane.
- Ingress allowance của orders từ frontend tương ứng.
- DNS query từ frontend tới DNS resolver nếu kết nối theo hostname, với policy egress/DNS path phù hợp.
- L3/CNI route và service mapping đúng.

Một ingress allow ở backend **không tự mở egress của frontend**.

### 7.5. Policy matching labels là “thực tế tại thời điểm đo”

Nếu backend Pod có `app=orders` nhưng policy `podSelector` nhắm `app=order`, policy đó **không chọn** backend; nó có thể khiến Pod **không bị isolate** như người viết policy mong đợi, gây lỗ hổng security hơn là outage. Không kết luận “policy chặn Pod” khi selector thực ra không match. Cần đọc **tất cả policies liên quan** và labels đang áp trên source/destination.

## 8. NetworkPolicy selectors liên namespace: AND khác OR

Một trong những lỗi YAML khó nhận ra là đặt `namespaceSelector` và `podSelector` **trong cùng một phần tử** hay **hai phần tử khác nhau** của danh sách `from`.

### 8.1. Cùng một item: Pod thuộc namespace thỏa cả hai điều kiện

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: commerce
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

Một peer match khi **namespace có label `team=commerce` VÀ Pod trong namespace đó có `app=frontend`**. Cần xác minh namespace label thực, không suy từ tên namespace.

### 8.2. Hai items: hai tập peers được union

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: commerce
      - podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

Ở đây là **OR** giữa: mọi Pods trong namespaces có label `team=commerce` **hoặc** Pods `app=frontend` trong namespace của NetworkPolicy. Policy này có thể **cho phép rộng hơn nhiều** dự kiến. Hai tài liệu YAML khác nhau chỉ vài dấu thụt lề nhưng có security semantics khác; phải kiểm tra indentation thực và tránh “sửa nhanh” bằng thêm selector mà không hiểu phạm vi.

### 8.3. Cross-namespace frontend trong namespace web

Ví dụ frontend ở namespace `web`, backend ở `shop`, backend policy nằm ở `shop`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-web-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: web
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Kubernetes hiện đại thường tự gán label `kubernetes.io/metadata.name` trên namespaces; **vẫn phải đọc labels thực trong cluster/version đang điều tra**. Trong môi trường khác có thể sử dụng label chính sách do tổ chức quản lý như `team=web`.

### 8.4. Một rule rỗng có thể cho phép toàn bộ trong hướng đó

Trong NetworkPolicy, một ingress entry `- {}` có thể cho phép mọi nguồn và mọi port cho hướng ingress (theo schema). Điều này khác `ingress: []` trong policy isolation, vốn **không thêm allowed ingress**. Tương tự với `egress`. Không sửa YAML production bằng cách biến [] thành [{}] nếu chưa đánh giá ảnh hưởng security.

### 8.5. Empty selector ở các vị trí khác nhau

- `spec.podSelector: {}` chọn **mọi Pods trong namespace của policy**.
- `from: - podSelector: {}` chọn mọi Pods **trong cùng namespace**.
- `from: - namespaceSelector: {}` có thể chọn mọi namespaces (và Pods trong đó) cho rule.
- `from: - namespaceSelector: {}` kết hợp `podSelector: {app: frontend}` trong một item là chọn Pods có label phù hợp **ở mọi namespaces**.

Đừng làm rộng trust boundary chỉ để test connectivity.

### 8.6. Peer IPBlock và Service VIP gây nhầm

`ipBlock` được thiết kế cho CIDR peers và có thể dùng `except`. Với traffic tới ClusterIP qua DNAT, policy engine thấy địa chỉ trước hoặc sau translation tùy CNI/dataplane; chuẩn NetworkPolicy không xác định mọi trường hợp NAT ordering. Do đó một rule egress cho `10.96.0.0/12` (Service CIDR giả định) **không bảo đảm** cho phép đến backend PodIP ở mọi plugin, và ngược lại. Ưu tiên **podSelector/namespaceSelector** cho traffic Pod nội cluster khi có thể, rồi xác minh thực tế với CNI policy logs.

## 9. Egress NetworkPolicy và DNS: lỗi trước Service thường bị nhầm

Một client ở namespace `web` có policy egress default-deny:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-deny-egress
  namespace: web
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress: []
~~~

Khi đó frontend có thể không truy vấn DNS để resolve `orders.shop.svc.cluster.local` và cũng có thể không mở TCP tới orders. Nếu người điều tra chạy `curl http://orders.shop.svc...` và thấy `Could not resolve host`, chưa thể nói Kubernetes CoreDNS outage hoặc Service không tồn tại; **source policy có thể đang chặn DNS**.

### 9.1. DNS thường là một Service khác

CoreDNS có thể được truy cập thông qua kube-dns Service IP trong namespace `kube-system` hoặc qua NodeLocal DNSCache/local resolver tùy cluster. DNS dùng **UDP/53 và có thể TCP/53**; DNS over TLS/HTTPS hoặc custom resolvers thay đổi đường đi. Không hardcode DNS IP/selector chỉ từ tên `kube-dns`.

### 9.2. Một mẫu rule cho DNS trong lab

~~~yaml
# Egress rule fragment minh họa; phù hợp khi source Pod egress isolated
# và CoreDNS Pods thực sự mang label k8s-app=kube-dns.
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
        podSelector:
          matchLabels:
            k8s-app: kube-dns
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
~~~

**Không sao chép rule này nguyên xi vào production.** Namespace/pod labels khác theo DNS deployment, NodeLocal DNSCache có thể dùng daemon trên node với policy semantics riêng, và data-plane NAT ordering ảnh hưởng matching. Trước tiên đọc `/etc/resolv.conf` trong **đúng source Pod**, DNS Service/EndpointSlices và CNI policy events.

### 9.3. Tách hai phép thử DNS và data-plane

Giả sử có đủ quyền và trong source container có công cụ:

~~~bash
# Từ source Pod thực trong lab, mỗi lệnh chỉ chạy một lần.
kubectl -n web exec frontend-abc -- \
  cat /etc/resolv.conf

kubectl -n web exec frontend-abc -- \
  getent hosts orders.shop.svc.cluster.local

# Nếu đã biết ClusterIP chính xác của Service và curl có trong image:
kubectl -n web exec frontend-abc -- \
  curl --connect-timeout 2 --max-time 5 -sv \
  http://10.96.42.10:80/health
~~~

`getent`/curl có thể không tồn tại trong image, và `kubectl exec` tạo process; đó không phải bằng chứng “không DNS” nếu executable thiếu. Khi dùng ClusterIP trực tiếp, ta **bỏ qua lookup hostname**, nhưng vẫn đi qua Service data-plane/NetworkPolicy và có thể lệch HTTP Host/TLS SNI so với request thực. Cần ghi rõ điều gì được và chưa được kiểm.

### 9.4. Trạng thái phép thử cần ghi riêng

| DNS FQDN | ClusterIP direct | PodIP direct | Gợi ý ban đầu |
| --- | --- | --- | --- |
| Fail | Success | Success | Resolver/search/egress DNS, không chắc Service sai |
| Success | Fail | Success | Service mapping/endpoint selection hoặc policy khác đường direct |
| Success | Fail | Fail | Destination ingress, source egress, Pod listener/CNI cần phân biệt |
| Success | Success | Success | Path cơ bản hợp lệ cho đúng source/time; app route/TLS vẫn có thể lỗi |
| Fail | Fail | Fail | Có thể nhiều nguyên nhân; kiểm source namespace/policy và tools |

**Ma trận không phải bảng suy root cause một-đến-một.** Với Service load balancing chọn ngẫu nhiên nhiều endpoints, direct PodIP test đến một Pod khỏe không chứng minh toàn bộ endpoint set khỏe. NetworkPolicy có thể match theo Pod identity ngay cả khi gọi ClusterIP, hoặc áp khác khi gọi PodIP tùy plugin. HTTP Host/SNI khác nhau cũng có thể thay kết quả.

## 10. Đọc và phân tích NetworkPolicy có hệ thống

### 10.1. Lệnh đọc các policies của hai namespace liên quan

~~~bash
kubectl -n web get networkpolicies -o yaml
kubectl -n shop get networkpolicies -o yaml

# Đọc labels thực:
kubectl get namespaces --show-labels
kubectl -n web get pods -o wide --show-labels
kubectl -n shop get pods -o wide --show-labels

# Nếu đã định danh policy cụ thể:
kubectl -n shop describe networkpolicy orders-allow-web-frontend
~~~

`kubectl get networkpolicies -o yaml` có thể rất dài và tiết lộ trust boundary; khi báo cáo, chỉ giữ policies chọn đúng Pods, đã được phép chia sẻ và che thông tin nội bộ. **Không chỉ grep “deny” trong tên policy** rồi kết luận; phải đọc selectors, policyTypes và mọi allowed rules hợp lại.

### 10.2. Cách lập bảng isolate và allow

| Pod | Namespace | Pod labels | Chiều | Có policy chọn Pod? | Một allow rule có match không? |
| --- | --- | --- | --- | --- | --- |
| frontend-abc | web | app=frontend | Egress | Có/không | DNS và TCP tới orders? |
| orders-a | shop | app=orders | Ingress | Có/không | Từ web/frontend tới 8080/TCP? |

Nếu source egress bị isolate và không có allow phù hợp, flow có thể bị chặn dù destination ingress cho phép. Nếu destination ingress bị isolate và không cho source, tương tự. Nếu cả hai đều bị isolate, **cả hai hướng policy decisions** phải cho flow. Một số plugins có flow logs cung cấp **verdict/drop reason** để xác định vị trí chính xác; dùng chúng khi có.

### 10.3. Policy có thể được chọn bằng labels khác dự kiến

Ví dụ backend `app=orders,version=v2`, còn policy `podSelector.matchLabels` là `app=orders,version=v1`. Policy không chọn v2; các policy khác có thể isolate v2 hoặc để v2 không bị isolate. Kết luận “policy chặn tất cả orders Pods” sẽ sai nếu không đối chiếu versions/labels.

### 10.4. Egress policy và return traffic

Kubernetes NetworkPolicy được thiết kế cho connections với response traffic thường được cho phép nếu original traffic đã được phép, tùy CNI implementation; không cần thêm rule độc lập cho các source ephemeral reply ports chỉ vì response đi chiều ngược của **cùng kết nối được phép**. Tuy nhiên service mesh, external NAT, sidecars, asymmetric paths và CNI-specific behavior có thể làm trace phức tạp; xác minh bằng flow logs thay vì dựa hoàn toàn trên mô hình.

### 10.5. Policy enforcement không phải Kubernetes API server

NetworkPolicy object có thể tồn tại và `kubectl describe` trả selector đẹp, nhưng CNI có thể **không implement** NetworkPolicy chuẩn, chỉ implement một tập con hoặc có thêm tiers/deny rules riêng. Khi nghi policy, cần xác định CNI (ví dụ Calico/Cilium/Antrea và mode thực), policy controller/agents khỏe không, flow verdict và exact Pod identities. Không suy “policy đang deny” từ sự tồn tại của object mà không có enforcement evidence.

### 10.6. Trong service mesh có thêm authorization policy

Istio AuthorizationPolicy, Linkerd server policy hoặc Gateway API authorization là **lớp khác** NetworkPolicy L3/L4. Một TCP connection được CNI allow nhưng mTLS authentication hoặc L7 authz deny có thể trả `403` hoặc reset tùy proxy. Không sửa Kubernetes NetworkPolicy khi error logs cho thấy mTLS identity mismatch hoặc Envoy RBAC denied.

## 11. Tạo ma trận phép thử theo đúng nguồn và đích

Đây là công cụ quan trọng nhất của bài: **mỗi phép thử chỉ thay một biến**. Dùng đúng client Pod đang lỗi, đúng namespace/labels, cùng protocol và HTTP hostname khi có thể.

### 11.1. Ma trận 4 chặng

| Mã | Source | Destination | Mục tiêu |
| --- | --- | --- | --- |
| T1 | frontend-abc (web) | Service FQDN:80 | DNS + Service mapping + Pod path + HTTP |
| T2 | frontend-abc (web) | ClusterIP:80 | Bỏ DNS, giữ Service dataplane |
| T3 | frontend-abc (web) | PodIP:8080 | Bỏ Service VIP mapping, kiểm direct Pod path |
| T4 | orders-a (shop) | 127.0.0.1:8080 và PodIP:8080 | Kiểm listener bind/health trong Pod, **không** kiểm client policy |

Với T3, thử **từng PodIP trong EndpointSlice** (có permission) và ghi endpoint conditions/version, tránh chọn duy nhất một endpoint khỏe. T4 thành công không loại trừ ingress NetworkPolicy; local loopback thường không đi qua cùng data-plane path với remote Pod.

### 11.2. Bản ghi cho mỗi phép thử

~~~text
Timestamp UTC:
Cluster/context:
Source Pod UID/namespace/node/labels:
Source app or debug tool; exact command:
Hostname/IP, destination port/protocol:
DNS answer + resolver (if applicable):
Service ClusterIP/port and EndpointSlice selected set:
Target Pod UID/IP/node/ready condition:
TCP handshake: success/refused/timeout:
HTTP/TLS response/status/error message:
CNI/NetworkPolicy events in same time window:
Comparison T1/T2/T3/T4:
Evidence quality / missing metrics:
~~~

### 11.3. Hạn chế phép thử active

`curl` một lần có timeout/limit và endpoint health nhẹ là phù hợp trong lab. Không chạy infinite loops, `hey`/`wrk` load test hay privileged debug on production. Nếu ứng dụng dùng mTLS, gửi request plaintext tới PodIP có thể fail **đúng thiết kế**; cần so cùng protocol/identity và không tắt TLS verification.

### 11.4. Nếu Pod image không có công cụ

Kubernetes có `kubectl debug` để tạo ephemeral container hoặc debug node theo khả năng/phiên bản, nhưng đây **không phải tác vụ read-only thuần**: nó tạo/sửa Kubernetes resources và có yêu cầu RBAC/security. Chỉ dùng trong lab hoặc incident runbook được phê duyệt, image tin cậy và giới hạn CPU/network. Nếu không có quyền, dùng application metrics/logs, flow telemetry hoặc đội vận hành CNI; đừng kết luận failed test vì shell/curl absent.

## 12. Listener, PodIP và lỗi sai targetPort ở mức packet

Một lỗi targetPort số dễ mô phỏng:

~~~yaml
# Service trong lab, sai có chủ ý:
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      protocol: TCP
      targetPort: 9090   # Sai trong lab: app LISTEN 8080
~~~

Các dữ kiện khác:

~~~text
Service orders:     10.96.42.10:80
EndpointSlice:      10.244.2.31:9090 / TCP
Pod orders-a:       listening 0.0.0.0:8080 / TCP
Direct PodIP:8080:  HTTP 200
Via Service:80:     TCP refused or timeout (depending dataplane/policy)
~~~

### 12.1. Tại sao thay DNS không giúp?

DNS chỉ đưa client tới Service ClusterIP. Gói sau đó đi theo `port 80 → targetPort 9090`; thiếu listener ở 9090 làm request thất bại dù Service DNS A record hoàn toàn đúng.

### 12.2. Tại sao direct PodIP test có giá trị?

`10.244.2.31:8080` trực tiếp có thể kiểm app thực có hoạt động ở cổng 8080. Nếu nó thành công từ cùng source còn Service:80 thất bại, điều đó **ủng hộ** vấn đề mapping/selection/Service-specific path. Nhưng một số policies khác nhau cho direct IP/Service IP hoặc request Host khác; cần EndpointSlice port và flow capture mới kết luận.

### 12.3. SYN và RST có thể chỉ tới backend không listen

Nếu source gửi SYN tới Service, dataplane DNAT tới PodIP:9090 và backend stack trả RST vì không có listener, source có thể thấy `Connection refused`. Nếu NetworkPolicy/CNI drop SYN trước Pod, source thường timeout/retransmit; nhưng nhiều middleboxes/proxies có thể chủ động reject bằng RST/ICMP, nên **không quy mọi RST cho app**. Xác minh capture ở đúng điểm/source/backend và enforcement logs.

### 12.4. UDP targetPort cần kiểm bằng UDP, không dùng TCP probe

Nếu Service `protocol: UDP` nhưng client test `curl http://...` dùng TCP, phép thử không tương đương. NetworkPolicy cũng match protocol và port. DNS UDP/53 là trường hợp riêng; đừng nhầm UDP data-plane failure với HTTP TCP service failure.

### 12.5. Named port mismatch có thể gây EndpointSlice thiếu port

Với `targetPort: http-api` nhưng Pod chỉ khai `name: http`, control plane có thể không resolve được port cho endpoint tương ứng. Cách hiển thị EndpointSlice/selected ready endpoints thay đổi theo controller/vers, nên cần đọc **ports field**, Service targetPort, Pod container port names, controller events, không mặc định port số 8080 chỉ vì app log ghi listen.

## 13. EndpointSlice rỗng, sai endpoint và readiness

### 13.1. Ba kiểu “không có backend” phải tách

- **Không có Pod match selector:** Service `selector app=orders` nhưng Pods thực có `app=order` (khác dấu `s`) hoặc khác namespace.
- **Có Pod match nhưng không Ready:** readiness probe fail, Pod terminating/not Ready; EndpointSlice có thể biểu thị các endpoints không sẵn sàng tùy controller/flags.
- **EndpointSlice thủ công/ngoại lệ:** Service không có selector, Slice sai label/name/port/addressType hoặc target not reachable.

Chỉ từ `kubectl get pods -n shop` thấy nhiều Pod Running, không phân biệt được ba trường hợp này.

### 13.2. Cách đối chiếu controller + Pod identity

~~~bash
kubectl -n shop get svc orders -o yaml
kubectl -n shop get pods -l app=orders \
  -o wide --show-labels

kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o yaml

# Readiness details/termination events ở đúng Pod:
kubectl -n shop describe pod orders-a
~~~

So `Service.selector`, `Pod.metadata.labels`, `Pod.status.conditions`, `EndpointSlice.endpoints[].conditions`, `ports`, `targetRef.uid` nếu có. Khi endpoint addresses thay do rollout, ưu tiên **Pod UID**, không chỉ tên Pod/IP có thể được tái sử dụng.

### 13.3. Endpoints theo IPv4/IPv6

Một Service dual-stack có `ipFamilies` IPv4/IPv6; EndpointSlices có `addressType` khác nhau. Nếu client ưu tiên IPv6 và chỉ IPv4 endpoints khỏe, có thể thấy lỗi chỉ ở một family. Không kết luận toàn Service hỏng từ một `curl -4` thành công; đo family thật của client và EndpointSlice addressType/CNI routing.

### 13.4. Topology, local policy và selected subset

Các chính sách như `internalTrafficPolicy`, topology-aware hints, traffic distribution hoặc implementation-specific selection có thể khiến **một node/zone** thấy tập endpoints khác node khác. Một endpoint `ready:true` không bảo đảm mọi client chọn nó, và nếu client không có endpoint local khả dụng trong một mode nhất định, behavior có thể khác global set. Kiểm Service spec/version và kube-proxy/CNI settings trước khi áp giả định “mọi Pod đều load-balance tới mọi endpoint”.

### 13.5. Rollout làm lỗi gián đoạn

Khi Deployment rollout, Pod mới có thể chạy nhưng chưa Ready, Pod cũ terminating, endpoint state đổi liên tục. Log HTTP 503 của ingress lúc 10:00 nhưng `kubectl get endpointslices` lúc 10:20 khỏe không bác bỏ endpoint gap lúc 10:00. Thu timeline rollout, Pod conditions/events, EndpointSlice changes nếu telemetry có, ingress no-upstream logs và retry attempts.

## 14. Lỗi NetworkPolicy ở mức CNI và các bẫy của Service VIP

### 14.1. Enforcement point và thứ tự NAT thay đổi theo CNI

Theo mô hình logic, Service chọn Pod backend; nhưng ở dataplane, DNAT có thể xảy ra trước hoặc sau một số enforcement hooks tùy iptables/IPVS/eBPF/hostNetwork/sidecar. Kubernetes NetworkPolicy chuẩn **không đảm bảo chi tiết “NetworkPolicy thấy ClusterIP hay PodIP” ở mọi implementation**. Khi phân tích rule `ipBlock` hoặc destination port, phải kiểm CNI documentation/flow logs/traces của cluster đang chạy thay vì suy từ một plugin khác.

### 14.2. Policy port 80 so với backend port 8080

Trong ví dụ Pod orders listen 8080 còn Service port=80. Một rule ingress chuẩn cho destination Pod thường mô tả **port 8080/TCP**. Nhưng source egress policy qua ClusterIP có thể được enforce ở điểm trước/sau translation theo dataplane, nhất là IPBlock rule; không tuyên bố mọi CNI sẽ match `port 80` hay `8080` giống nhau. Dùng Pod selectors, flow verdicts và một phép thử đối chứng với PodIP có kiểm soát.

### 14.3. CNI thiếu hoặc policy controller lỗi

Nếu NetworkPolicy object đã có nhưng cluster CNI không hỗ trợ hoặc agent không enforce được, policy có thể **không chặn gì**. Ngược lại một CNI-specific global deny rule có thể chặn mà `kubectl get netpol` không hiển thị toàn bộ. Người điều tra phải biết **plugin và chính sách mở rộng**; cần CNI agent metrics/logs với owner/RBAC, không tự gỡ CNI để thử.

### 14.4. Vì sao “delete NetworkPolicy rồi mọi thứ chạy” vẫn chưa đủ?

Xóa policy là thay đổi security nghiêm trọng và đồng thời thay nhiều conditions. Nếu traffic phục hồi, có thể do rule liên quan, nhưng cũng có rollout/endpoint changes/timeouts khác trong cùng cửa sổ. Cần trước–sau evidence, explicit flow verdict và scope, cùng rollback. Trong bài, **không xóa policy production**; chỉ dùng lab độc lập hoặc mô phỏng offline.

### 14.5. External services, FQDN policy và không có selector

Kubernetes NetworkPolicy chuẩn dựa Pod/namespace selectors hoặc ipBlock, **không có native FQDN-based egress allow rule**. Một số CNIs có CRDs egress FQDN policies, khác schema chuẩn. Nếu backend gọi DB bên ngoài/ExternalName, policy có thể ảnh hưởng cả DNS và external IP traffic; không sửa Service targetPort khi nguyên nhân là external egress restriction.


## 15. Đọc lỗi TCP, TLS, HTTP và proxy theo từng tầng

Khi Service không truy cập được, lỗi mà client đưa ra rất quan trọng nhưng **không đủ một mình** để xác định targetPort/EndpointSlice/NetworkPolicy.

### 15.1. Bảng dấu hiệu và khả năng cạnh tranh

| Dấu hiệu gốc | Tầng gợi ý | Bằng chứng tiếp theo cần lấy |
| --- | --- | --- |
| `Could not resolve host`, NXDOMAIN | DNS name, namespace, egress DNS | FQDN, `resolv.conf`, DNS RCODE, source egress policy |
| `Connection refused` | TCP RST/REJECT, endpoint không listen | EndpointSlice port, Pod listener, RST origin, CNI verdict |
| `Connection timed out` | SYN không được đáp đúng hạn, route/policy/return path | SYN/SYN-ACK captures, policy verdict, PodIP direct |
| `No route to host` | L3 routing/ICMP unreachable/CNI/host netns | Source route, CNI/node network, gateway events |
| HTTP `502` tại ingress | Upstream connect/reset/TLS error | Selected upstream IP:port, response details, backend logs |
| HTTP `503` tại ingress | No healthy endpoint, circuit breaker, local reject | Ingress upstream/cluster health, EndpointSlices |
| HTTP `504` | Gateway/upstream deadline | Connect/read timeout, backend service time, request ID |
| HTTP `404` | HTTP Host/path/routing mismatch | Host/:authority, ingress rules, app route |
| TLS handshake alert/mismatch | SNI/certificate/trust/mTLS | TLS logs, service mesh sidecar policies |
| gRPC `UNAVAILABLE` | Transport/channel/proxy/service failures | Nested cause, endpoint, retry/connection logs |
| gRPC `DEADLINE_EXCEEDED` | RPC deadline elapsed, có thể queue | Per-stage traces, proxy/backends deadlines |

**Phân biệt log phát ra ở đâu.** HTTP 503 ở ingress có thể do Envoy/nginx tự tạo khi không có healthy upstream; backend app chưa chắc nhận được request. Ngược lại backend trả 503 vì DB lỗi dù Service targeting/NetworkPolicy đều đúng.

### 15.2. RST là một packet, không phải root cause

Client bắt được TCP RST không chứng minh ứng dụng orders sinh nó: kernel backend có thể reset vì không có listener, L4 LB/proxy có thể trả RST, firewall CNI có thể reject chủ động. Cần xác định **địa chỉ nguồn, TTL/hop, capture tại backend và CNI/drop logs**, tránh suy từ một exception Java.

### 15.3. Timeout ở HTTP client khác TCP connect timeout

Nếu TCP handshake và TLS thành công, request HTTP có thể bị giữ trong app worker pool, connection pool, upstream retry, service mesh hoặc backend dependency. Khi đó không nên sửa EndpointSlice/targetPort nếu logs cho thấy app đã nhận đúng request nhưng mất nhiều giây xử lý. Ghi riêng time to connect, TLS handshake, first byte, total duration.

### 15.4. Host header và SNI khi thử PodIP

Một test `curl http://10.244.2.31:8080/health` có thể trả 404 nếu app phân luồng theo Host/virtual host hoặc 403 nếu authorization phụ thuộc Host. Một test `https://10.244.2.31:8443` có thể fail TLS hostname verification dù service name HTTPS đúng. **Không dùng `-k` tắt TLS verification để làm “bằng chứng mạng tốt”**; trong lab có thể dùng `--resolve` hoặc Host thích hợp khi đã được cấp quyền, ghi rõ client TLS/mTLS identity.

### 15.5. Sidecar/service mesh có thể làm test direct PodIP không tương đương

Trong service mesh, traffic từ frontend có thể bị outbound proxy intercept, và traffic đến orders đi qua inbound sidecar. Tùy mTLS/authorization, gọi `PodIP:8080` từ ngoài mesh có thể bị deny dù Service DNS path qua proxy đúng, hoặc ngược lại. Hãy đọc sidecar proxies/identity, route/cluster và ingress/egress policy riêng; không coi mọi direct PodIP test là “bypass tất cả policies”.

## 16. Thu evidence trên đúng Pod, Node và thời gian

Một incident Kubernetes thường có ba lớp logs độc lập:

1. **Control plane/API objects:** Service, EndpointSlice, Pod labels/conditions, NetworkPolicy, rollout events.
2. **Dataplane:** kube-proxy/eBPF maps/CNI flows, drops, routes, socket/listener, node interface.
3. **Application/proxy:** request IDs, selected upstream, connect/read/TLS status, HTTP/gRPC errors.

Không nguồn nào thay thế toàn bộ các nguồn còn lại.

### 16.1. Ghi mốc điều tra và UID resource

~~~bash
# Context và API objects đúng namespace:
kubectl config current-context
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o yaml

kubectl -n shop get pods -l app=orders \
  -o wide --show-labels

# Pod UID, readiness state, node:
kubectl -n shop get pod orders-a \
  -o jsonpath='{.metadata.uid}{" "}{.spec.nodeName}{" "}{.status.phase}{"\n"}'
~~~

`kubectl get -o yaml` có thể chứa metadata và annotations nhạy cảm. Giữ **timestamp UTC khi thực hiện**, resourceVersion, UIDs, actual container image/config, và chỉ trích xuất phần được phép khi báo cáo.

### 16.2. Logs ứng dụng backend có giới hạn

~~~bash
# logs của đúng Pod/container đã kiểm tra; tránh tự dump toàn logs.
kubectl -n shop logs orders-a \
  --since=10m --tail=200

# Nếu container tên orders và Pod có nhiều containers:
kubectl -n shop logs orders-a -c orders \
  --since=10m --tail=200
~~~

Không thấy request ID trong backend logs có thể do TCP không vào, application không log, sampling, Pod khác được chọn hoặc proxy trước backend trả lỗi. Kết hợp EndpointSlice selection/proxy logs. Nếu Pod restart, có thể cần logs container trước qua `--previous` **khi có**, nhưng thời gian và Pod identity phải đúng.

### 16.3. Tập trung vào nodes khi lỗi chỉ cross-node

Giả sử frontend và orders-a cùng node hoạt động, orders-b ở node khác timeout. EndpointSlice ports/readiness đều đúng, NetworkPolicy labels giống nhau. Nghi **cross-node CNI encapsulation/underlay routing, node firewall, MTU, topology selection** trước khi sửa Service global targetPort. Thu Pod/node placements và CNI dataplane drops từ đúng nodes với owner. Không bắt đầu bằng `kubectl drain` node hoặc restart CNI agents.

### 16.4. Packet capture có giới hạn — khi được cấp quyền

Ví dụ minh họa trên **network namespace/interface phù hợp**, dành cho cluster lab hoặc điều tra được phê duyệt:

~~~bash
# Lệnh Linux ở điểm capture đã được cấp quyền.
# Tối đa 10 giây hoặc 100 packets, snaplen 128 để giới hạn payload.
sudo timeout -s INT 10 tcpdump -ni eth0 -nn -c 100 -s 128 \
  'tcp and host 10.244.2.31 and port 8080'
~~~

Nếu source capture chỉ thấy packet tới **ClusterIP:80** nhưng backend capture thấy **PodIP:8080**, đó có thể là DNAT bình thường. Nếu Service targetPort sai 9090, backend filter port 8080 có thể bỏ toàn bộ traffic đến 9090; cần xác định **tuple trước/sau Service translation** trước khi chọn BPF filter.

### 16.5. Capture hai điểm và mức độ tin cậy

| Source Pod capture | Backend Pod capture | Kết luận ban đầu | Chứng cứ bổ sung |
| --- | --- | --- | --- |
| SYN tới ClusterIP:80 | Không thấy SYN tới PodIP | Service dataplane/policy/CNI hoặc capture mismatch | Selected endpoint, CNI verdict, translated tuple |
| SYN tới ClusterIP:80 | SYN tới PodIP:9090 | Mapping targetPort 9090 xảy ra | So app listen 8080 và Service/EndpointSlice |
| SYN tới ClusterIP:80 | SYN tới PodIP:8080, có RST | App listener/host policy/proxy reset | socket `ss`, RST origin |
| SYN tới ClusterIP:80 | SYN tới PodIP:8080, SYN-ACK trả | Backend TCP accept khả thi ở điểm đo | Source nhận SYN-ACK? TLS/HTTP path? |
| TCP handshake đầy đủ | Backend có HTTP request | L3/L4 forwarding đã hoạt động cho flow đó | App response/timeout/TLS/HTTP |
| Source DNS timeout, không có SYN | Không có TCP packet | Failure có thể trước TCP | DNS egress, resolver/cache and source logs |

Không thấy packet ở một điểm **không tự chứng minh mất packet trên wire**: capture filter, namespace, offload, mirror drops hoặc một endpoint khác được chọn có thể giải thích. Lưu capture start/end UTC, interface, BPF filter, packet drops, selected PodIP và đồng bộ node clocks.

### 16.6. Quyền và tác động của debug

`kubectl exec` phụ thuộc exec RBAC và image tools; `kubectl debug` có thể thêm ephemeral container/sửa Pod; `kubectl port-forward` mở tunnel mới có thể **đi vòng đường Service dataplane hoặc NetworkPolicy thông thường**, nên **port-forward success không chứng minh Pod-to-Service traffic path tốt**. Không dùng privileged debug, hostNetwork, NET_ADMIN, thay `iptables` hay tạo test Pods không được cho phép.

## 17. Decision tree chẩn đoán: đúng chặng, đúng phép thử

~~~text
Client fails to call orders.shop.svc:80
    |
    v
[1] FQDN resolves to intended Service ClusterIP?
    |-- NO  -> DNS name/namespace/search, source DNS egress, CoreDNS
    |
    v
[2] Service exists, TCP/80, correct selector/targetPort?
    |-- NO  -> Service spec; compare declared vs intended
    |
    v
[3] EndpointSlices for this Service contain viable endpoints/ports?
    |-- EMPTY/NOT READY -> labels, readiness, rollout, manual Slice
    |-- PORT mismatch  -> targetPort numeric/named-port mapping
    |
    v
[4] Pod backend actually listening at selected PodIP:targetPort?
    |-- NO  -> app bind/config/startup; no automatic listener from containerPort
    |
    v
[5] From failing source Pod:
    DNS test / ClusterIP:port / each PodIP:targetPort
    |
    +-- DNS fail, ClusterIP works
    |         -> resolver path / source egress DNS
    |
    +-- PodIP works, Service path fails
    |         -> endpoint selection / dataplane / policy NAT behavior
    |
    +-- All remote TCP tests fail, local listener works
    |         -> source egress / dest ingress / CNI cross-node / route
    |
    +-- TCP works but HTTP/TLS fails
              -> Host/SNI/mTLS/proxy/app dependency
    |
    v
[6] Cross-check CNI verdict, service mesh, packet/path, UTC
    |
    v
Observed / Configured / Hypothesis -> approved change / verify / rollback
~~~

**Không chọn nhánh bằng một lỗi đơn nhất**. Ví dụ DNS FQDN thành công nhưng direct ClusterIP fail có thể do NetworkPolicy chặn hoặc Service endpoint/targetPort; phải đọc Service+EndpointSlice và direct Pod tests. Một PodIP thành công không chứng minh mọi endpoints tốt nếu Service có nhiều backend.

## 18. Runbook hiện trường 12 bước, từ symptom đến giả thuyết kiểm chứng được

### Bước 1 — Chốt client thật, lỗi thật và thời gian

Ghi source Pod name/UID/namespace/node/labels, destination FQDN:port/protocol, request/trace ID, lỗi nguyên văn, deadline, UTC window. Phân biệt HTTP 503 của ingress với TCP timeout của app, không chỉ báo “Service down”.

### Bước 2 — Khóa cluster/context và Service identity

Đọc `kubectl config current-context`, namespace, `kubectl -n shop get svc orders -o yaml`. Kiểm `Service.type`, ClusterIP/headless/ExternalName, ports[].name/port/protocol/targetPort và selector. Không nhầm Service `orders` ở namespace khác.

### Bước 3 — Xác minh DNS từ source

Đọc `resolv.conf` và lookup chính hostname của app, DNS RCODE và chính sách egress DNS. Nếu ClusterIP được resolve đúng, đi tiếp, không tiếp tục đổ lỗi DNS chỉ vì TCP timeout.

### Bước 4 — Lấy toàn bộ EndpointSlices đúng label

Đọc tất cả EndpointSlices `kubernetes.io/service-name=orders`, addressType, addresses, ports, conditions, targetRef, nodeName. Nếu rỗng, đi vào selector/readiness/manual Slice path.

### Bước 5 — Đối chiếu Pod labels/conditions và EndpointSlice targetRef

Đọc `kubectl get pods --show-labels`, `describe pod`, Pod UID, readiness events/rollout timestamps. Một Pod Running hoặc image ready không tự thuộc Service.

### Bước 6 — Đối chiếu targetPort và app listener

Đọc Service targetPort numeric/named; so EndpointSlice resolved port, Pod declared port name/number, app logs và actual listener `0.0.0.0:8080` hoặc PodIP:8080. Nếu app chỉ bind `127.0.0.1`, đổi Service targetPort không đủ.

### Bước 7 — Đo từ đúng source Pod tới Service path

Nếu được phép, thử một request có timeout tới FQDN:servicePort, rồi ClusterIP:servicePort. Lưu actual DNS answer, HTTP Host/SNI và response. Không dùng một debug Pod khác namespace/labels thay failing client mà không ghi khác biệt.

### Bước 8 — Đo direct từng endpoint một cách có kiểm soát

Nếu policy/mesh cho phép và được cấp quyền, thử PodIP:targetPort từng endpoint, ghi ready/selected family/node. Nếu chỉ một Pod fail, có thể là app listener/rollout/node, không sửa Service global targetPort bừa bãi.

### Bước 9 — Phân tích NetworkPolicy hai chiều

Đọc tất cả policies chọn source Pod cho Egress và destination Pods cho Ingress; kiểm namespace/pod selectors, ports/protocol, union of rules. Đừng bỏ qua DNS UDP/TCP 53 và security policy của service mesh.

### Bước 10 — Kiểm CNI Service dataplane/flow evidence

Nếu Service+EndpointSlice+listener hợp lệ mà traffic vẫn fail, xem CNI implementation, kube-proxy/eBPF mode, network policy verdicts, Pod/node placement, cross-node routes và capture hai điểm. Không dùng một bảng iptables rỗng để kết luận eBPF dataplane hỏng.

### Bước 11 — Phân biệt TCP routing với TLS/HTTP/gRPC

Nếu TCP handshake có bằng chứng, xem Host/SNI, mTLS authz, ingress route, HTTP status, backend request logs và dependency latency. Không sửa NetworkPolicy khi logs chứng minh backend đã nhận đúng request và trả 500 do application.

### Bước 12 — Viết O/C/H và canary trước sửa

Ghi **Observed**, **Configured**, **Hypothesis**, giới hạn telemetry và phép đo có thể bác bỏ giả thuyết. Nếu cần đổi `targetPort`, selector, readiness probe hoặc policy, hãy có owner/approval, security review, baseline, canary/rollback và after-change verification. Không tự tạo cluster-wide allow-all policy để thử.


## 19. Mười tám tình huống chẩn đoán có lời giải

Những ca dưới đây mô phỏng **sự cố trong cluster được phép kiểm tra**. Cần luôn ghi Kubernetes version/CNI mode, source Pod/node/labels, protocol, IP/port và UTC. Các lỗi `timeout`, `refused`, `503` không có mapping nguyên nhân 1:1 trên mọi proxy/dataplane.

### Tình huống A — Service targetPort=9090, app chỉ nghe 8080

**Dữ kiện:** Service `orders:80/TCP → 9090`; EndpointSlice ghi endpoint `10.244.2.31:9090`. Pod orders-a log `Listening on 0.0.0.0:8080`, direct test `PodIP:8080` trả HTTP 200, Service:80 refused.

**Lời giải:** Cơ chế mapping đang chuyển tới **9090**, app không nghe cổng đó. Đây là chứng cứ mạnh cho **numeric targetPort mismatch**, không phải DNS outage. Phép kiểm tiếp theo: xác minh Service template/owner và app listener của mọi endpoints; chỉ chỉnh targetPort qua change plan, sau đó xác minh EndpointSlice resolved port và request từ client.

### Tình huống B — Named targetPort gõ sai tên

**Dữ kiện:** Service có `targetPort: http-api`, nhưng Pod container ports khai `name: http`, `containerPort: 8080`. App vẫn listen TCP/8080.

**Lời giải:** Kubernetes không resolve tên `http-api` từ Pod declaration vì tên không match. Đọc `EndpointSlice.ports` và Service/Pod specs cùng Pod versions; không sửa app listener chỉ vì một tên metadata sai. Kiểm tra tất cả Pods, vì nhiều versions có thể khai named ports khác nhau.

### Tình huống C — Service port 80 khác app port 8080 là đúng

**Dữ kiện:** Service `port:80,targetPort:8080`, EndpointSlice TCP/8080, app listen 0.0.0.0:8080, request tới Service:80 trả 200.

**Lời giải:** Không có lỗi vì service port và target port khác số. Đây là **thiết kế chuyển port bình thường**. Không sửa thành `port:8080` theo nhận xét “hai cổng phải bằng nhau”; thay đổi ấy có thể phá API clients hiện hữu.

### Tình huống D — Service selector không match labels

**Dữ kiện:** Service `selector: app=orders`; Pods có `app=order`. Pods đều Running/Ready. EndpointSlice list theo Service không có addresses khả dụng.

**Lời giải:** Selector khớp chính xác; `order` khác `orders`. Phép kiểm: `kubectl get svc -o yaml`, `kubectl get pods --show-labels`, EndpointSlices. Xem intended labels/Deployment ownership trước khi thay selector hoặc Pod template; không tự sửa cả hai cùng lúc.

### Tình huống E — Pod Running nhưng không Ready

**Dữ kiện:** Ba Pods `Running`; một Pod readiness fail vì endpoint `/ready` trả 503. EndpointSlice điều kiện của Pod đó không ready, Service chỉ phân phối tới hai Pods khác.

**Lời giải:** Pod phase không đồng nghĩa endpoint được chọn cho traffic mới. Kiểm `kubectl describe pod`, readiness failure, EndpointSlice conditions/time, app dependency. **Không bỏ probe** để làm tăng số endpoints khi app thật chưa sẵn sàng.

### Tình huống F — EndpointSlice đang terminating

**Dữ kiện:** Pod orders-v1 bị terminate trong rolling update, EndpointSlice có `terminating: true`, `serving: true`, `ready` có thể false tùy semantics. Một số requests vẫn đang hoàn tất, requests mới chuyển qua v2.

**Lời giải:** Endpoint termination/draining behavior không thể suy từ `ready` một mình. Cần Deployment rollout timeline, Service traffic policy, controller mode, proxy retry logs và actual endpoint selection. Không cho rằng `serving:true` nghĩa mọi client bắt buộc tiếp tục chọn endpoint ấy.

### Tình huống G — EndpointSlice thủ công sai namespace/label

**Dữ kiện:** Service không có selector và chủ động dùng custom EndpointSlices; Slice được tạo ở namespace khác hoặc thiếu `kubernetes.io/service-name: orders`.

**Lời giải:** EndpointSlice cần được liên kết đúng Service theo namespace/label và các ràng buộc resource. Phép kiểm: Service type/selector, enumerate slices trong namespace Service, labels/owner metadata, addresses/ports. Không “sửa” bằng thêm selector nếu thiết kế dùng external backend/manual endpoint management.

### Tình huống H — Một endpoint PodIP cũ sau rollout

**Dữ kiện:** Trong 90 giây deploy, ingress logs vẫn có attempt tới `10.244.2.31:8080`, nhưng Pod UID liên quan đã terminating; sau đó request retry tới endpoint mới thành công.

**Lời giải:** Cần timeline selected backend vs Pod UID/EndpointSlice changes và proxy stale upstream caches, không gán all errors cho NetworkPolicy. Một snapshot hiện tại khỏe không bác bỏ 90 giây endpoint churn. Không tự sửa EndpointSlice do controller quản lý.

### Tình huống I — NetworkPolicy ingress default-deny chặn backend

**Dữ kiện:** Backend orders được policy chọn cho Ingress và `ingress: []`; không có policy khác cho phép `frontend`. Service DNS/EndpointSlices/Pod listener đều tốt, TCP từ frontend timeout, local app health OK.

**Lời giải:** Phù hợp với ingress isolation không có allow, nhưng cần xác minh CNI enforcement và drop verdict. Giải pháp thiết kế: một allow rule hẹp cho source Pod/namespace và actual backend port 8080/TCP. Không xóa default-deny toàn namespace.

### Tình huống J — Policy ingress allow cùng namespace, client ở namespace web

**Dữ kiện:** Backend policy trong `shop` cho `from.podSelector app=frontend`, nhưng frontend thực ở namespace `web`; `shop` frontend test thành công.

**Lời giải:** Peer podSelector đơn lẻ trong ingress rule chọn Pods **cùng namespace shop**, không chọn web. Cần explicit namespaceSelector kết hợp podSelector trong **cùng phần tử**. Đọc namespace labels và network policy additive set; không thêm `namespaceSelector: {}` nếu việc đó mở rộng quá mức.

### Tình huống K — Sai indentation tạo OR quá rộng

**Dữ kiện:** Security muốn chỉ cho frontend Pods trong namespaces team=commerce, nhưng YAML `from` có hai items: một namespaceSelector team=commerce, một podSelector app=frontend.

**Lời giải:** Đây là OR giữa mọi Pods ở namespaces commerce và frontend Pods cùng namespace policy, **không phải AND**. Nó có thể mở hơn mong muốn, đôi khi không gây outage mà gây security exposure. Sửa qua security review và test labels trong lab; không đổi YAML production theo intuition.

### Tình huống L — Egress default-deny làm DNS fail trước request

**Dữ kiện:** Client Pod `web/frontend` không resolve Service hostname, nhưng backend listener và EndpointSlice hợp lệ. Source egress NetworkPolicy chỉ cho TCP/8080 tới backend, không có DNS UDP/TCP 53 rule phù hợp.

**Lời giải:** Điều tra egress DNS trước. Đọc `resolv.conf`, resolver Pod/NodeLocal path, CNI drop logs. Phân biệt hostname lookup fail với request tới ClusterIP fail; không thay CoreDNS Service hoặc orders targetPort khi egress DNS chưa được phép.

### Tình huống M — Source egress bị deny dù backend ingress allow

**Dữ kiện:** Backend orders policy cho web/frontend vào 8080/TCP, nhưng frontend Pod có egress isolation chỉ cho DNS. Direct PodIP/Service TCP fail.

**Lời giải:** Cần **cả source egress và destination ingress** cho flow. Một allow rule ở backend không ghi đè source egress deny. Đối chiếu all policies chọn frontend và CNI flow verdict; bổ sung rule hẹp qua owner, không bật egress allow-all.

### Tình huống N — NetworkPolicy port 80/8080 và NAT ordering

**Dữ kiện:** Một policy egress chỉ cho TCP destination port 80 tới Service CIDR; Service `80→Pod:8080`. Trong một CNI cluster, traffic bị drop; ở cluster khác behavior khác.

**Lời giải:** NetworkPolicy và Service NAT hook ordering/peer matching có chi tiết phụ thuộc dataplane. Không tuyên bố rule port 80 luôn đủ hoặc luôn sai cho mọi plugin. Xem CNI docs/flow logs, so Pod selectors/actual translated tuple; thiết kế policy theo Pod identity/port có bằng chứng trước rollout.

### Tình huống O — Cross-node PodIP timeout, same-node OK

**Dữ kiện:** App listener, Service mapping và NetworkPolicy đều có vẻ đúng. Frontend Pod cùng node với orders-a truy cập được, còn frontend trên node khác timeout đến orders-a.

**Lời giải:** Nghi cross-node CNI underlay/overlay, encapsulation/MTU/node firewall, policy enforcement differences hoặc node-level issue. Group theo node; so CNI counters/routes và bounded two-point capture. Không sửa global targetPort khi endpoint direct success phụ thuộc node placement.

### Tình huống P — IPv6 fail, IPv4 success

**Dữ kiện:** Service dual-stack, IPv4 ClusterIP/EndpointSlices được, IPv6 AAAA/IPv6 endpoint path timeout; cùng app port 8080.

**Lời giải:** Tách IPv4/IPv6 families, addressType, IP families, Pod/node IPv6 routing và NetworkPolicy support. Một IPv4 curl success không chứng minh IPv6 path; thay Service targetPort không giải quyết IPv6-only route/policy problem.

### Tình huống Q — Service mesh mTLS deny, NetworkPolicy cho phép

**Dữ kiện:** TCP connect có thể hoàn tất tới sidecar, nhưng Envoy log mTLS peer identity/RBAC deny. Service, endpoints và CNI NetworkPolicy đều cho đúng Pods.

**Lời giải:** Lỗi **mesh authentication/authorization**, không phải Kubernetes NetworkPolicy native. Đọc proxy/mesh policy logs, service account/workload identity, SNI và mTLS mode. Không tạo policy allow-all hoặc vô hiệu hóa mTLS để thử production.

### Tình huống R — App lỗi HTTP, nhưng mọi network tầng dưới đã hoạt động

**Dữ kiện:** T1 FQDN, T2 ClusterIP và T3 PodIP đều connect TCP thành công; backend ghi request ID, trả HTTP 500 vì database timeout.

**Lời giải:** Service targeting và L3/L4 path được chứng minh với requests/Pod cụ thể; lỗi hiện tại thuộc **app/downstream dependency**. Không sửa targetPort, EndpointSlice hoặc NetworkPolicy. Đọc DB pool/service logs và request timeline; kiểm các endpoints khác nếu sự cố có tính gián đoạn.


## 20. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — Phân biệt servicePort và targetPort

**Đề:** Service có `ClusterIP=10.96.42.10`, `port: 80`, `targetPort: 8080`. Client trong cluster nên gọi cổng 80 hay 8080 của Service?

**Đáp án:** Client gọi **ClusterIP:80** hoặc tên DNS tương ứng cổng 80. Service dataplane chọn backend endpoint TCP/8080. Số 80 và 8080 khác nhau là hợp lệ.

### Bài 2 — Có bắt buộc khai containerPort khi targetPort là số?

**Đề:** Pod application listen `0.0.0.0:8080` nhưng container spec không khai `containerPort`; Service `targetPort: 8080`. Có chắc không route được không?

**Đáp án:** Không. Với **numeric targetPort**, containerPort declaration thường không bắt buộc để Service gửi packet tới port số đó. Cần actual Pod listener, endpoint và policy. `containerPort` là metadata, không tự mở socket.

### Bài 3 — Named port chọn theo tên nào?

**Đề:** Service có `ports[].name: web`, `targetPort: api-http`. Pod khai `ports[].name: api-http`, `containerPort: 8080`. Named targetPort có match không?

**Đáp án:** Có. `targetPort: api-http` được giải theo **tên container port `api-http`**, không yêu cầu bằng Service port name `web`.

### Bài 4 — Named targetPort sai

**Đề:** Service `targetPort: http-api`, Pod chỉ khai `name: http`, port 8080, nhưng app vẫn listen 8080. Sửa DNS có giải quyết không?

**Đáp án:** Không. Cần đối chiếu tên named targetPort và declared container port, xem EndpointSlice resolved port. DNS chỉ xác định Service virtual IP, không sửa named-port lookup.

### Bài 5 — Service selector là AND hay OR?

**Đề:** Service selector có `app=orders` và `component=api`. Pod `app=orders,component=worker` có được chọn không?

**Đáp án:** Không. Các label requirements trong Service selector phải cùng match. Deployment name hoặc image tag không thay thế metadata.labels.

### Bài 6 — Pod Running có chắc là EndpointSlice ready?

**Đề:** Pod phase Running, readiness probe fail, Service có selector match. Có thể nói Pod được chọn cho traffic mới?

**Đáp án:** Không chắc. Cần xem Pod Ready condition và EndpointSlice conditions, Service flags/traffic policy. Running không chứng minh app đã sẵn sàng hay endpoint được dùng.

### Bài 7 — Vì sao phải lấy toàn bộ EndpointSlices?

**Đề:** Service có ba EndpointSlices; học viên chỉ đọc một Slice rỗng. Có thể kết luận Service không có endpoint không?

**Đáp án:** Không. Phải query tất cả EndpointSlices với `kubernetes.io/service-name=orders` trong đúng Service namespace và tính tới addressType/ports/conditions.

### Bài 8 — Ready và serving khác nhau

**Đề:** Endpoint `ready:false`, `serving:true`, `terminating:true`. Có chắc không request nào còn dùng endpoint này?

**Đáp án:** Không. Có thể endpoint đang draining/terminating; cách chọn traffic phụ thuộc Service/data-plane semantics và rollout, cần logs và selected endpoint evidence. Không chỉ đọc một boolean rồi kết luận.

### Bài 9 — Headless Service

**Đề:** `clusterIP: None` và Service DNS trả Pod IPs. Có nên yêu cầu Service phải có ClusterIP VIP để kiểm targetPort?

**Đáp án:** Không. Headless Service không có virtual ClusterIP như ordinary ClusterIP Service; DNS và client behavior khác. Phải phân tích endpoints/direct Pod path tương ứng, không dùng mọi phép thử ClusterIP của lab này.

### Bài 10 — Ingress default-deny

**Đề:** Một NetworkPolicy chọn Pods app=orders với `policyTypes: [Ingress]`, `ingress: []`. Không có policy allow khác. Ý nghĩa?

**Đáp án:** Nó isolate inbound traffic vào selected Pods mà không thêm allow rules theo NetworkPolicy chuẩn. CNI phải hỗ trợ/enforce; các lớp khác vẫn có thể tác động. Không tự xóa policy để test production.

### Bài 11 — Additive allow rules

**Đề:** Policy A default-deny ingress cho orders; Policy B chọn cùng Pods, cho phép frontend TCP/8080. Policy A có “ưu tiên deny” đè Policy B không?

**Đáp án:** Không trong NetworkPolicy chuẩn. Allowed traffic là **union các allow rules** của policies chọn Pod cho hướng ingress. Nếu B thật match, flow có thể được phép, còn source egress cũng phải được xét.

### Bài 12 — Ingress allow không sửa source egress deny

**Đề:** Backend cho frontend ingress TCP/8080, nhưng frontend egress policy chỉ cho DNS. Request TCP tới orders có được đảm bảo không?

**Đáp án:** Không. Source Pod bị egress isolation vẫn cần allow tới backend. Phải đọc hai chiều và CNI verdict, không chỉ backend policy.

### Bài 13 — Peer podSelector namespace mặc định

**Đề:** NetworkPolicy trong `shop` có `ingress.from.podSelector app=frontend` mà không có namespaceSelector. Nó chọn frontend ở namespace `web` không?

**Đáp án:** Không. Peer podSelector riêng chọn Pods **trong namespace của policy**. Cross-namespace cần namespaceSelector phù hợp, có thể kết hợp podSelector trong cùng item.

### Bài 14 — AND vs OR trong from list

**Đề:** `from: [{namespaceSelector: team=commerce, podSelector: app=frontend}]` khác `from: [{namespaceSelector: team=commerce}, {podSelector: app=frontend}]` ở đâu?

**Đáp án:** Cùng một item = **AND** namespace có label và Pod có label. Hai items = **OR** giữa tất cả Pods trong namespace matches và frontend Pods trong namespace của policy. Trường hợp OR có thể cho phép rộng ngoài ý định.

### Bài 15 — DNS UDP và TCP

**Đề:** Egress default-deny, client cần resolve `orders.shop.svc.cluster.local`. Chỉ cho phép TCP/8080 tới orders đã đủ chưa?

**Đáp án:** Chưa. DNS resolver traffic phải được phép theo actual path, thường UDP/53 và có thể TCP/53. CoreDNS/NodeLocal labels/IP và NAT policy behavior phụ thuộc cluster; không hardcode một selector DNS không đúng môi trường.

### Bài 16 — NetworkPolicy tồn tại nhưng plugin không enforce

**Đề:** `kubectl get netpol` hiển thị default-deny, Pod vẫn nhận traffic. Có chắc Kubernetes API sai không?

**Đáp án:** Không. Kubernetes API chứa object nhưng enforcement thuộc **CNI/plugin**; có thể plugin không hỗ trợ, có CRD policy khác hoặc labels không match. Xem actual CNI, policy controller/flow verdict trước khi kết luận.

### Bài 17 — Direct PodIP success, ClusterIP fail

**Đề:** Từ frontend Pod, `10.244.2.31:8080` trả 200 nhưng `10.96.42.10:80` timeout. Đã chứng minh NetworkPolicy không liên quan chưa?

**Đáp án:** Chưa. Direct PodIP bỏ Service VIP selection, nhưng CNI policy/NAT hooks có thể match khác; Service có thể chọn endpoint khác. Xem tất cả EndpointSlices, targetPort, CNI translation/verdict và cùng source/protocol/Host.

### Bài 18 — Loopback listener

**Đề:** Bên trong orders Pod, `curl 127.0.0.1:8080` thành công; từ frontend tới PodIP:8080 bị refused. App log ghi `Listening on 127.0.0.1:8080`. Chẩn đoán ưu tiên?

**Đáp án:** Ứng dụng listen **loopback** không listen PodIP/0.0.0.0. T4 local success không chứng minh remote reachability. Cần xác minh app bind config; không đổi Service targetPort bừa bãi.

### Bài 19 — Lỗi sau rollout 30 giây

**Đề:** Pod mới Running nhưng NotReady trong 30 giây, EndpointSlice chỉ có ít endpoints Ready, ingress 503 trong lúc rollout. Sau 10 phút mọi thứ khỏe. Có thể loại trừ endpoint gap vì hiện tại khỏe?

**Đáp án:** Không. Cần timeline Pod conditions, rollout events, EndpointSlice changes, selected upstream/no-healthy logs và request timestamps lúc sự cố. Snapshot hiện tại không chứng minh lịch sử.

### Bài 20 — Phép kiểm tối thiểu trước khi chỉnh NetworkPolicy

**Đề:** Service DNS OK nhưng client timeout; một đồng nghiệp muốn xóa toàn bộ NetworkPolicy namespace để “thử”. Bước ít tác động hơn?

**Đáp án:** Lưu exact source labels/namespace, Service/EndpointSlice ports/ready, actual Pod listener, đọc tất cả ingress+egress policies, lấy CNI verdicts/logs và làm phép T1–T4 có giới hạn trong môi trường được phép. Chỉ thêm **allow rule hẹp** sau khi chứng minh cần thiết, có security review/approval/canary/rollback. Không xóa default-deny production.


## 21. Bảy bài lab tổng hợp: từ YAML và triệu chứng tới kết luận

Tất cả lab dùng **đầu ra giả lập**, phù hợp để học trên giấy hoặc trong một cluster sandbox được tổ chức cấp quyền. **Không thực hiện `kubectl apply/delete/patch/edit` trên cluster production** từ các ví dụ này. Các lệnh `kubectl get/describe/logs` bên dưới chỉ có mục đích đọc và phải chạy trong đúng context/RBAC, với dữ liệu đã được cho phép.

### Lab A — Service sai numeric targetPort

**Sơ đồ chuẩn:** frontend ở namespace `web` gọi `orders.shop.svc.cluster.local:80`. App orders listen `0.0.0.0:8080/TCP`; Service intended mapping là `80→8080`.

**Bản ghi được cung cấp:**

~~~yaml
# Service orders hiện tại (lỗi được chủ ý đưa vào lab)
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 9090
~~~

~~~text
$ kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders -o wide
... 10.244.2.31  9090/TCP  ...

$ backend app log
Listening on 0.0.0.0:8080; health ready

$ frontend test to PodIP:8080
HTTP 200

$ frontend test to Service:80
connect failed / refused
~~~

**Câu hỏi:** (1) Client gọi port gì trên Service? (2) Dataplane sẽ chuyển tới Pod port nào? (3) Có phải DNS lỗi không? (4) Một lệnh nào xác minh app listener? (5) Bước trước sửa nào cần có?

**Phân tích và đáp án:** Client gọi `Service:80`, Service đang chuyển tới `PodIP:9090`; app thực nghe **8080**. DNS success và direct PodIP:8080 success hỗ trợ lỗi numeric `targetPort`. Xác minh trên **tất cả endpoints** bằng Pod logs/`ss` khi được phép. Owner phải xác nhận intended 8080 và thay qua change plan/canary; sau thay, kiểm EndpointSlice port và T1/T2/T3. Không chỉnh `Service.port` thành 8080 chỉ vì Pod app port là 8080.

### Lab B — Service selector khác Pod labels

**Thiết kế:** Service chọn `app=orders,component=api`.

~~~yaml
# Service spec selector:
selector:
  app: orders
  component: api
~~~

~~~text
$ kubectl -n shop get pods -o wide --show-labels
orders-7f5bb ... Running 1/1 ... app=orders,component=worker
orders-91dab ... Running 1/1 ... app=orders,component=worker

$ kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders -o yaml
items: []
~~~

**Câu hỏi:** (1) Vì sao Pods Running không thành endpoints? (2) Nếu thay service selector thành `component=worker` có chắc an toàn không? (3) Ngoài selector, vấn đề nào có thể làm endpoints trống?

**Đáp án:** Pods không có `component=api` theo selector. Cần xác minh Deployment/Service intended ownership; `component=worker` có thể là workload **không chạy HTTP API**, nên sửa selector sai dễ route vào workers và gây outage mới. Kiểm Pod declarations, labels/ownerReferences, Service selector, readiness và Namespace. Nếu Pods đáng ra là api, sửa Pod template/rollout hoặc Service selector qua owner; không biến mọi worker thành API endpoint theo phỏng đoán.

**Mục tiêu học:** “Có Pod” không bằng “Service có đúng EndpointSlices”. Dữ liệu selector và endpoint readiness phải được chứng minh độc lập.

### Lab C — Named port mismatch

**Thiết kế:** Một Deployment orders v1/v2 có app HTTP ở port 8080. Cấu hình Service target bằng tên để backend Pods có thể dùng port cụ thể theo version.

~~~yaml
# Service fragment
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: http-api
~~~

~~~yaml
# Container fragment thực tế đang triển khai
containers:
  - name: orders
    image: example.invalid/orders:v2-lab
    ports:
      - name: web
        protocol: TCP
        containerPort: 8080
~~~

~~~text
Pod logs: started API on 0.0.0.0:8080
Service: port 80, targetPort "http-api"
Pod declared port name: "web"
EndpointSlice: port resolution is not the expected TCP/8080
~~~

**Câu hỏi:** (1) Có thể đặt `targetPort: 8080` thay cho name không? (2) Vì sao `Service port name http` không giải quyết lỗi? (3) Tại sao cần xem cả v1 và v2 Pods?

**Đáp án:** Service `targetPort` có thể dùng số **8080** hoặc tên **http-api**, nhưng thay đổi cần review. Khi dùng tên, nó phải khớp **declared container port name** của từng selected Pod; Service port name `http` là định danh Service port, không phải name resolution target. Nếu v1 khai `http-api` còn v2 khai `web`, một rollout có thể làm các endpoints resolvable không đồng đều. Đối chiếu EndpointSlice port groups, Pod spec per version và selected endpoint/proxy logs, không sửa duy nhất bản v1.

### Lab D — Backend default-deny ingress và sai namespace selector

**Sơ đồ:** orders Pod ở `shop`; frontend Pod ở `web`; CNI có NetworkPolicy enforcement. Backend listen 8080 và EndpointSlices đều Ready.

~~~yaml
# Policy đang có, lỗi vì from.podSelector chỉ chọn shop/frontend.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-only-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~text
frontend in web namespace:
  TCP to orders Service:80 -> timeout

debug Pod in shop with app=frontend:
  TCP to orders Service:80 -> success

orders app:
  local listener 0.0.0.0:8080
EndpointSlice:
  10.244.2.31 TCP/8080 Ready
~~~

**Câu hỏi:** (1) Client ở web có match `from.podSelector` không? (2) Có nên xóa policy để xác nhận? (3) Cần xác nhận gì trước khi thiết kế allow?

**Đáp án:** Không; podSelector đơn lẻ trong ingress peer rule chọn **cùng namespace shop**. Kết quả khác nhau theo source namespace hỗ trợ giả thuyết source identity/policy mismatch, nhưng vẫn cần CNI drop logs và đảm bảo debug Pod không khác route/mesh/labels. Không xóa policy production; owner/security team nên duyệt namespaceSelector+podSelector đúng scope trong **cùng peer item**, ví dụ chỉ Pods app=frontend thuộc namespace web có label được xác minh.

**Ví dụ về rule dự kiến (chỉ mô tả lab, không apply production):**

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: web
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

Nếu frontend cũng bị egress-isolated, phải có source egress allowance riêng; một ingress policy đúng **chưa đủ**.

### Lab E — Egress default-deny làm DNS không resolve

**Dữ kiện:** frontend Pod nằm namespace web, `kubectl exec` thử hostname thất bại; NetworkPolicy egress default-deny chọn `app=frontend` và có một allow TCP đến orders Pod, không có DNS rule. Cùng client gọi trực tiếp PodIP:8080 thành công trong bài mô phỏng.

~~~text
$ cat /etc/resolv.conf
nameserver 10.96.0.10
search web.svc.cluster.local svc.cluster.local cluster.local
options ndots:5

$ getent hosts orders.shop.svc.cluster.local
(no address / temporary resolution failure)

$ curl --connect-timeout 2 --max-time 5 http://10.244.2.31:8080/health
HTTP 200

$ kubectl -n shop get svc orders -o yaml
ClusterIP: 10.96.42.10; port 80; targetPort 8080
~~~

**Câu hỏi:** (1) Có nên sửa Service selector/targetPort? (2) NetworkPolicy allow DNS nên chọn gì? (3) Tại sao PodIP direct success không chứng minh FQDN Service path luôn tốt?

**Đáp án:** DNS lookup failure xảy ra **trước** Service TCP connection. Cần xác minh resolver path và CNI drop verdict từ frontend, đặc biệt UDP/TCP 53 tới CoreDNS hoặc NodeLocal DNSCache đang dùng. Allow DNS phải match **actual resolver namespace/Pod labels/IP/hook** theo CNI, không dựa một template đoán. PodIP direct bypass DNS và Service selection nhưng có thể đi qua policy khác; Service mapping vẫn cần một T2 ClusterIP test riêng. Không thay Service nếu bằng chứng chỉ DNS egress bị chặn.

### Lab F — Cross-node failure dù Service/EndpointSlice hợp lệ

**Dữ kiện:** Backend orders-a `10.244.2.31:8080` trên node-2 và orders-b `10.244.3.32:8080` trên node-3. EndpointSlices đều Ready, targetPort 8080. Frontend trên node-2 gọi orders-a được nhưng không gọi orders-b; frontend trên node-3 có pattern ngược. Pod logs không có request của các failed attempts.

**Mẫu bảng điều tra:**

| Nguồn | Đích orders-a/node-2 | Đích orders-b/node-3 | Ý nghĩa |
| --- | --- | --- | --- |
| frontend/node-2 | Success | Timeout | Same-node tốt, cross-node xấu |
| frontend/node-3 | Timeout | Success | Mẫu đối xứng, nghi đường liên node |
| Backend local listener | 0.0.0.0:8080 | 0.0.0.0:8080 | Listener cơ bản tồn tại |
| EndpointSlice | Ready/TCP 8080 | Ready/TCP 8080 | Service metadata bình thường |

**Đáp án:** Nghi cross-node CNI/underlay/overlay, node firewall, MTU/tunnel hoặc policy enforcement theo node. Không sửa targetPort vì cả hai endpoints dùng đúng TCP/8080 và lỗi phụ thuộc node. Phép tiếp theo: lấy CNI/node drops, route/encapsulation config, security group giữa nodes và hai-point capture có giới hạn, **sau khi được owner cấp quyền**. Trường hợp dùng overlay mesh/hostNetwork cần điều chỉnh giả thuyết theo topology thực.

### Lab G — Intermittent 503 trong rolling update

**Dữ kiện:** Deployment scale từ v1 sang v2. Pod v1 terminating, v2 Running nhưng readiness chưa đạt. EndpointSlice ready set giảm còn một Pod; ingress chọn no healthy upstream trong vài giây. Sau rollout, all Ready và mọi probes đều thành công.

**Phân tích:** Đây có thể là endpoint availability gap hoặc proxy health-cache delay trong rollout. Đọc lịch sử rollout/`kubectl describe` events, Pod conditions/timestamps, EndpointSlice states nếu có telemetry, ingress selected upstream/no-healthy logs, `maxUnavailable`, `maxSurge`, readiness/terminationGracePeriod và `preStop` theo workload. Không sửa `targetPort` hoặc tắt readiness nếu target ports đều đúng. Dùng canary rollout policy và observability đã được phê duyệt.

### 21.1. Mẫu kết luận lab đạt yêu cầu

> Tại 10:32–10:34 UTC, Service `shop/orders` có ClusterIP:80 và targetPort:9090. EndpointSlice cho thấy selected TCP endpoint `10.244.2.31:9090`, trong khi app orders-a thực sự listen `0.0.0.0:8080` và trực tiếp PodIP:8080 trả HTTP 200. Request từ đúng source Pod qua Service:80 thất bại. Điều này phù hợp mạnh với **Service targetPort lệch backend listener**, nhưng chưa chứng minh mọi endpoints có cùng mismatch nếu chưa kiểm tất cả Pod versions. Hành động đề xuất: owner đối chiếu source-of-truth cấu hình, sửa một canary dưới change approval; sau đó kiểm EndpointSlice resolved port và HTTP response từ nguồn thực, không thay DNS/NetworkPolicy khi chưa có bằng chứng.


## 22. Mẫu biên bản sự cố và cách xác định mức độ tin cậy

Khi cần chuyển giao cho đội Platform, CNI hoặc Security, một báo cáo tốt phải đủ để người khác biết **luồng nào đã đo được, nguồn nào bị chặn, API objects khi đó là gì và còn thiếu bằng chứng nào**. Không đưa một câu chung “Kubernetes Service down” thay cho dữ kiện.

### 22.1. Biên bản có cấu trúc

~~~text
Incident ID / owner / người thu thập:
UTC start/end, clock skew nếu biết:
Cluster/context/region, Kubernetes version (nếu đã biết):
Service namespace/name/type/FQDN:
Source Pod name/UID/namespace/node, actual labels:
Source client library/proxy/sidecar, DNS/HTTP/TLS behavior:
Destination Service ClusterIP/family, service port/protocol/name:
Service spec.selector, targetPort numeric/named:
Expected Service target mapping theo thiết kế đã phê duyệt:
EndpointSlices count, names, resourceVersions, addressType:
All endpoint addresses, ports, ready/serving/terminating:
Endpoint Pod UID/name/node/labels/Ready condition:
Actual app listening IP:port/protocol and evidence source:
Readiness probe path/port/status and event timeline:
Service externalTrafficPolicy/internalTrafficPolicy/topology if relevant:
CNI type/version/mode, kube-proxy/eBPF Service dataplane:
NetworkPolicy objects that select source Pod for Egress:
NetworkPolicy objects that select destination Pods for Ingress:
NamespaceSelector + podSelector labels, peer matching, port/protocol:
Additional CNI global policies and mesh authorization if any:
DNS resolver from source /etc/resolv.conf, DNS question/RCODE:
T1: FQDN:servicePort result, time, exact client/Host/SNI:
T2: ClusterIP:servicePort result, time:
T3: every selected PodIP:targetPort result, time:
T4: local loopback/PodIP listener tests in backend:
Connection errors: DNS, TCP SYN/RST, TLS alert, HTTP/gRPC status:
Proxy request ID, selected upstream IP:port, response details:
CNI flow verdict/drop reason if available:
Packet capture point, filter, translated tuple, drop count:
Pod rollout/EndpointSlice readiness/termination events:
Observed O1/O2/O3 + source + UTC:
Configured C1/C2 + manifest/app config + snapshot time:
Hypothesis H1/H2, evidence for/against and falsifying tests:
Which data is missing (RBAC, CNI logs, capture, historical events)?:
Proposed lowest-impact next verification:
If change: owner, security approval, canary, rollback, monitoring:
After-change verification at correct source and all affected endpoints:
Evidence confidentiality / retention / redaction:
~~~

### 22.2. Mẫu kết luận: targetPort sai (bằng chứng mạnh)

> Trong cửa sổ 10:30–10:32 UTC, Service `shop/orders` có `port:80,targetPort:9090`, EndpointSlice đúng Service có endpoint `10.244.2.31:9090/TCP` ở trạng thái ready. Backend orders-a được xác nhận chỉ nghe `0.0.0.0:8080/TCP`. Từ cùng source frontend Pod, gọi trực tiếp PodIP:8080 trả 200 nhưng Service:80 không kết nối được. Các quan sát này **ủng hộ mạnh** lỗi numeric targetPort mismatch cho endpoint đã kiểm tra; chưa khẳng định tình trạng mọi endpoints khác nếu chưa đo đủ. Bước tiếp theo: owner đối chiếu Service spec với app deployment source-of-truth, canary chỉnh đúng port và xác minh EndpointSlice/response có rollback.

### 22.3. Mẫu kết luận: NetworkPolicy cần thêm bằng chứng

> Client `web/frontend-abc` truy cập `shop/orders:80` bị TCP timeout; Service DNS, EndpointSlice TCP/8080 Ready và app listener đã xác minh. Backend NetworkPolicy hiện chỉ cho phép source `app=frontend` trong namespace `shop`, trong khi source thuộc `web`. Điều này **phù hợp** với ingress policy không match source, nhưng cần xác minh còn policy nào cho phép flow và CNI enforcement/drop verdict ở thời điểm lỗi. Chưa có cơ sở xóa default-deny. Phép kiểm tiếp theo: lập ma trận tất cả policies ingress/egress và đối chiếu flow log; nếu chứng minh deny, thiết kế allow cross-namespace scope hẹp qua security review/canary.

### 22.4. Mẫu báo cáo khi chưa định vị được lỗi

> DNS và Service metadata có vẻ phù hợp nhưng hiện chưa có logs CNI hoặc capture phía backend. Một direct PodIP probe thất bại từ debug Pod khác namespace; do source labels và traffic path khác ứng dụng thực, phép thử chưa định vị được chính xác vị trí drop. Chưa có bằng chứng đủ để nói do Service targetPort, EndpointSlice hay NetworkPolicy. Hướng tiếp theo là phép thử T1–T3 từ chính failing Pod hoặc CNI flow telemetry có quyền, và đối chiếu listener/status đúng endpoint/UTC.

### 22.5. Phân biệt ba loại thông tin

| Loại | Ví dụ | Cách ghi |
| --- | --- | --- |
| **Observed** | `EndpointSlice.ports[0].port=9090` lúc 10:31 UTC; direct PodIP:8080 HTTP 200 | Nguồn/lệnh/Pod UID/time |
| **Configured** | Manifest trong Git ghi `targetPort:8080` | Phiên bản/branch/timestamp; chưa chứng minh applied |
| **Hypothesis** | Dataplane đang gửi đến cổng không có listener | Phép kiểm có thể bác bỏ: capture PodIP:9090, selected endpoint logs |

Nếu Git manifest ghi 8080 nhưng live Service báo 9090, đó là **configuration drift**, không được nói “targetPort đang là 8080” chỉ vì source control mong vậy.

## 23. An toàn vận hành và rủi ro của các cách sửa vội

### 23.1. Những thay đổi không phải phép kiểm read-only

| Hành động vội vàng | Rủi ro |
| --- | --- |
| Xóa NetworkPolicy default-deny | Mở traffic cross-namespace/tenant trái security policy |
| Tạo allow-all egress/ingress | Làm lộ service nội bộ và che nguyên nhân |
| Sửa `Service.targetPort` cho mọi clients | Chuyển traffic sang port không listen hoặc workload khác |
| Nới Service.selector thành `{}` hoặc label rộng | Route vào Pods không phải API, tạo security/availability issue |
| Đánh `publishNotReadyAddresses: true` không có lý do | Cho traffic tới endpoints chưa thực sự ready trong các trường hợp áp dụng |
| Tắt readiness/liveness probes | Gửi requests vào Pods chưa khỏe, che lỗi app |
| `kubectl delete endpointslice` để controller tạo lại | Mất endpoint state, gián đoạn traffic và bằng chứng |
| Restart kube-proxy/CNI agents trên toàn cluster | Ảnh hưởng rộng, thay state, khó forensic |
| Privileged debug Pod/hostNetwork/NET_ADMIN không phê duyệt | Tăng attack surface, tác động node/dataplane |
| `kubectl port-forward` rồi tuyên bố mạng đã tốt | Port-forward có đường tunnel khác service dataplane |
| Bật packet capture vô hạn/full payload | CPU/disk/PII/secret exposure |
| Vô hiệu hóa mTLS/TLS verify | Làm suy yếu xác thực và che lỗi chứng chỉ/identity |

Đặc biệt, NetworkPolicy là **hàng rào bảo mật**, không được xóa để chẩn đoán connectivity một cách tùy tiện. Thay một rule có thể ảnh hưởng rất nhiều workloads cùng selector; cần đọc các namespace/pod labels trong scope trước.

### 23.2. Tiêu chí thử nghiệm được phép

Phép thử nên có **đích health endpoint không nhạy cảm**, một source được phép, số lần nhỏ, timeout ngắn, bảo đảm không phát sinh side effects. Nếu cần test app POST hoặc gRPC mutation, phải dùng request idempotent theo hợp đồng nghiệp vụ hoặc môi trường sandbox; không dùng ví dụ HTTP GET để suy an toàn của mọi phương thức.

### 23.3. Lưu ý logs và dữ liệu nhạy cảm

`kubectl get pod -o yaml` có thể chứa environment variables, annotations, image registry references; `kubectl logs` có thể chứa tokens, customer IDs, URLs. Packet capture có thể lấy HTTP headers/cookies, tenant IPs hoặc certificate metadata. Chỉ thu trường cần thiết, che secrets, theo chính sách RBAC/retention/encryption và tránh đăng toàn bộ YAML/pcap vào ticket công khai.

### 23.4. Thay đổi có owner, baseline, canary và rollback

Nếu xác định targetPort sai, người có quyền nên sửa **source-of-truth** rồi rollout canary, so EndpointSlice resolved port/app listener và T1/T2/T3. Nếu policy deny sai, cần security review allow rule **scope đúng namespace/labels/ports**, test canary và xác minh không mở rộng access ngoài dự kiến. Nếu readiness fail, sửa probe/app dependency nguyên nhân thật, không ép endpoints Ready. Chỉ tuyên bố khắc phục khi đã đo **đúng original failing source, tất cả endpoint cohorts liên quan, return path, HTTP/gRPC success và không có regression**.

## 24. Checklist cuối, sơ đồ tóm tắt và nguồn tham khảo

### 24.1. Checklist chẩn đoán từ source Pod tới backend

- [ ] Tôi đã ghi original error, UTC, source Pod UID/name/namespace/labels/node.
- [ ] Tôi xác định Service FQDN, namespace, actual ClusterIP/family và service port.
- [ ] Tôi không mặc định cluster domain luôn là `cluster.local`.
- [ ] Tôi xác định Service type (ClusterIP/headless/ExternalName/NodePort/LoadBalancer).
- [ ] Tôi phân biệt `port`, `targetPort`, `nodePort`, `containerPort` và actual listener.
- [ ] Tôi kiểm đúng protocol TCP/UDP/SCTP và Service port name nếu có nhiều ports.
- [ ] Tôi biết numeric targetPort khác named targetPort và named port phải match khai báo trong Pod.
- [ ] Tôi không coi containerPort declaration là lệnh mở socket.
- [ ] Tôi đọc Service selector và tất cả Pod labels/conditions liên quan.
- [ ] Tôi biết Pods Running có thể NotReady hoặc không match Service.
- [ ] Tôi đọc **tất cả** EndpointSlices theo `kubernetes.io/service-name` trong namespace Service.
- [ ] Tôi ghi EndpointSlice addressType, addresses, ports và conditions ready/serving/terminating.
- [ ] Tôi ghi endpoint targetRef/Pod UID để tránh nhầm PodIP bị tái sử dụng.
- [ ] Tôi kiểm readiness probe và rollout timeline trước khi gọi endpoint gap.
- [ ] Tôi phân biệt Service có selector và Service dùng EndpointSlice thủ công.
- [ ] Tôi không tự sửa EndpointSlice do controller quản lý.
- [ ] Tôi kiểm actual backend listener bind `0.0.0.0/PodIP` hay `127.0.0.1`.
- [ ] Tôi không dùng `curl 127.0.0.1` trong Pod để chứng minh remote Pod connectivity.
- [ ] Tôi đọc NetworkPolicies **chọn source Pod Egress** và **destination Pod Ingress**.
- [ ] Tôi kiểm policyTypes, selectors, ports/protocols, namespace labels và union of allow rules.
- [ ] Tôi nhớ `podSelector` đơn lẻ trong ingress peer chỉ cùng namespace.
- [ ] Tôi phân biệt namespaceSelector+podSelector cùng item (**AND**) với hai items (**OR**).
- [ ] Tôi không làm rộng selector thành `{}` hoặc xóa default-deny để thử.
- [ ] Tôi kiểm egress DNS UDP/TCP 53 và actual resolver (CoreDNS/NodeLocal/custom).
- [ ] Tôi phân biệt DNS lookup failure với TCP connectivity failure.
- [ ] Tôi không suy từ NetworkPolicy object rằng CNI đang enforce đúng.
- [ ] Tôi xác minh CNI mode, Service NAT/policy hook behavior khi dùng IPBlock/Service VIP.
- [ ] Tôi có phép thử T1 FQDN, T2 ClusterIP, T3 PodIP và T4 local listener theo phạm vi được phép.
- [ ] Tôi không xem một healthy endpoint là bảo đảm mọi EndpointSlices đều khỏe.
- [ ] Tôi ghi HTTP Host, TLS SNI và mTLS identity khi direct PodIP khác Service test.
- [ ] Tôi xét Ingress/Gateway/service mesh proxies và authorization ngoài NetworkPolicy.
- [ ] Tôi xét cross-node CNI, MTU, policy enforcement hoặc traffic topology nếu lỗi theo node.
- [ ] Tôi xét IPv4/IPv6 addressType riêng nếu Service dual-stack.
- [ ] Tôi không gọi HTTP 503 là NetworkPolicy deny khi proxy có thể tạo local response.
- [ ] Tôi phân biệt connection refused, timeout, TLS alert, HTTP 404/502/503/504.
- [ ] Tôi kiểm client/backend request ID, selected upstream và timestamp đúng request.
- [ ] Nếu capture, tôi lưu interface/netns, pre/post translation tuple, filter/drops/time.
- [ ] Tôi không coi thiếu packet trong một capture là packet loss khi chưa xét capture health.
- [ ] Tôi không dùng port-forward thành công làm bằng chứng service dataplane đã tốt.
- [ ] Tôi không yêu cầu privileged debug Pod nếu RBAC/security không cho phép.
- [ ] Tôi không thay Service/NetworkPolicy/readiness hoặc restart cluster để “loại trừ nhanh”.
- [ ] Tôi tách Observed/Configured/Hypothesis và ghi điều chưa biết.
- [ ] Nếu thay cấu hình, đã có owner, security approval, canary, rollback và tiêu chí xác minh.

### 24.2. Cây nhớ năm câu hỏi

~~~text
1. Đúng hostname và Service:port chưa?
   -> DNS, namespace, ClusterIP, protocol

2. Đúng endpoint và port chưa?
   -> Service selector, EndpointSlices, targetPort, readiness

3. App trên PodIP:port thật sự nghe chưa?
   -> bind address, Pod UID, app logs, local/direct tests

4. Source có được đi tới backend không?
   -> NetworkPolicy egress+ingress, DNS, CNI, cross-node path

5. TCP được rồi thì lỗi ở tầng nào?
   -> TLS/mTLS, Host/HTTP/gRPC, Ingress/mesh, app/dependency
~~~

### 24.3. Kết luận của buổi thực hành

Một kết luận chất lượng phải trả lời **đúng Service port mà client gọi, đúng EndpointSlice/PodIP:targetPort đã được chọn, app có listener và policies nào thật sự match flow**, cùng thời gian và nguồn đo. Một YAML trông hợp lý hoặc một Pod Ready không thay thế được chứng cứ từ client request, socket, CNI verdict hay selected upstream logs. **Kiểm chứng trước, sửa đúng nguồn cấu hình sau**, giữ nguyên trust boundaries và có rollback.

### 24.4. Tài liệu chính thức để kiểm tra phiên bản cluster

Các liên kết Kubernetes upstream sau hữu ích khi xác minh API/schema và những khác biệt theo Kubernetes/CNI version:

1. [Services trong Kubernetes](https://kubernetes.io/docs/concepts/services-networking/service/) — selectors, Service ports, targetPort, headless, traffic policy.
2. [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoints, ports, addressType và readiness/termination conditions.
3. [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — isolation, peer selectors, additive rules và CNI dependency.
4. [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS names, search paths và resolver behavior.
5. [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — phương pháp kiểm tra Service, DNS và endpoints.

Với Cilium/Calico/Antrea hoặc cloud-managed Kubernetes, hãy xem **tài liệu đúng plugin/product/version đang dùng** cho policy NAT ordering, flow verdicts, mesh interactions và topology behavior. Tài liệu upstream không chứng minh cụ thể mọi dataplane plugin triển khai ra sao.


## Kết luận

**Kết luận bài học:** Muốn khoanh vùng Kubernetes Service không truy cập được, hãy phân biệt **Service DNS/ClusterIP:port**, **targetPort**, **EndpointSlice address/port/conditions**, **actual Pod listener** và **NetworkPolicy ingress/egress**. Một probe duy nhất hoặc một snapshot `Pod Running` không đủ xác định nguyên nhân. Đọc resource/labels/policy đúng namespace, kiểm tra luồng từ đúng client và so với direct endpoint theo scope có kiểm soát; dùng logs/capture và timeline khi cần. Chỉ chỉnh Service, readiness hoặc NetworkPolicy sau khi chứng minh được tầng lỗi và có owner, approval, canary, rollback.

