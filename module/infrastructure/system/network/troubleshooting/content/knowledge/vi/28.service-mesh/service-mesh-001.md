# Xác định lưu lượng đi qua sidecar, proxy node hoặc đường dữ liệu của mesh

## 1. Vì sao cùng một Service lại có nhiều đường đi mạng?

Một cụm Kubernetes có ba workloads: `frontend` gọi `checkout` qua HTTPS/gRPC, `checkout` gọi `payments` và một job trong namespace khác gọi thẳng Pod IP của `payments`. Giám sát cho thấy request từ `frontend` xuất hiện trong access log của Envoy, nhưng request từ job lại **không có log**, dù backend vẫn nhận được. Nhóm vận hành kết luận proxy “mất gói” và chuẩn bị restart sidecar. Kết luận đó còn quá sớm:

- Request đầu tiên có thể đi qua **sidecar** tại Pod nguồn, sidecar tại Pod đích, hoặc cả hai.
- Request thứ hai có thể đi qua **proxy chia sẻ trên node**, một **node tunnel proxy** và **waypoint** ở L7, hoặc một đường **direct** không qua proxy L7.
- Access logging có thể tắt, sampling, log ở proxy khác, hoặc proxy chỉ quan sát **một chiều**; không thấy dòng log **không chứng minh** không có interception.
- Hai requests có thể dùng **đích, cổng, giao thức, source identity, DNS result và policy khác nhau**.

Bài này thuộc chương **Service mesh** trong module **NETWORK_TROUBLESHOOTING**. Mục tiêu module là chẩn đoán từ triệu chứng đến DNS/IP/routing/TCP/TLS/HTTP, dùng lệnh, gói tin và log để định vị ranh giới gây lỗi **thay vì chỉnh mesh/CNI theo phỏng đoán**. Chủ đề trực tiếp: **xác định một flow cụ thể đang đi qua sidecar, proxy node, node tunnel, waypoint hay đi thẳng theo đường dữ liệu của mesh**.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **control plane** (cấu hình và chính sách) với **data plane** (nơi packet/stream thật được chuyển tiếp và xử lý).
2. Nhận diện mô hình **sidecar-per-Pod**, **node-level L7 proxy**, **node tunnel + waypoint** và **đường direct/eBPF không có L7 proxy**.
3. Xác định **flow nguồn→đích, port, protocol, L4/L7**, mesh enrollment, socket, route/redirect và proxy thực chịu trách nhiệm.
4. Đọc bằng chứng từ Pod spec/labels, proxy configs/logs/metrics, CNI hooks, network captures và request ID.
5. Phân biệt traffic **đi qua mTLS tunnel**, traffic **được proxy xử lý HTTP**, traffic **bypass** và traffic **đến thẳng application**.
6. Tách lỗi DNS/IP/route, TCP/UDP, mTLS identity/policy, Envoy cluster/route, HTTP/gRPC upstream và backend.
7. Thiết kế kiểm tra đối chứng hai chiều, có quyền, ít xâm lấn và bàn giao kết luận **có giới hạn bằng chứng**.

> **Giới hạn môi trường:** cú pháp và thành phần mesh phụ thuộc sản phẩm, phiên bản, cài đặt CNI, proxy mode và chính sách. Các tên `shop`, `frontend`, `checkout`, `payments`, `api.example.test` và IP `10.40.x.x` là ví dụ. Không tự bật Envoy admin listener ra ngoài, không tắt mTLS, xóa NetworkPolicy/AuthorizationPolicy, restart DaemonSet hay flush conntrack chỉ để chứng minh giả thuyết. Chỉ đọc/trace trên cluster được cho phép; logs/pcap có thể chứa danh tính workload, headers và dữ liệu nhạy cảm.

## 2. Bốn kiểu data path thường gặp

### 2.1. Sidecar proxy đi cùng Pod

Một Pod có app và sidecar proxy (ví dụ Envoy hoặc proxy khác) **cùng network namespace**. Traffic outbound/inbound có thể bị redirect từ socket/packet của app sang local proxy bằng iptables/nftables, eBPF hoặc cơ chế khác, rồi proxy mở **connection riêng**.

~~~mermaid
flowchart LR
    subgraph S["Source Pod netns"]
      SA["App A"] --> SP["Local sidecar proxy"]
    end
    SP --> N["Network/CNI"]
    subgraph D["Destination Pod netns"]
      DP["Local sidecar proxy"] --> DA["App B"]
    end
    N --> DP
~~~

Tuy cùng netns, **hai processes không đồng nhất**. App có thể kết nối socket tới proxy local hoặc original destination bị transparent redirect; proxy có inbound/outbound listener và upstream connections riêng. Một request logic có thể tương ứng **nhiều TCP handshakes**, nhiều port tuples và TLS contexts.

**Sidecar tồn tại không đảm bảo mọi flow đi qua nó**: capture exclusions, port exemptions, localhost, hostNetwork, workload identity/policy, UDP/TCP family hoặc namespace bypass có thể tạo ngoại lệ.

### 2.2. Proxy L7 chạy tập trung theo node

Một số mesh/CNI triển khai **proxy L7 ở node** (chẳng hạn một Envoy pod/process phục vụ nhiều workloads trên node), đưa flow từ Pod qua CNI/eBPF redirect đến proxy. Không cần có Envoy container trong từng app Pod.

~~~mermaid
flowchart LR
    subgraph A["Node A"]
      APP["App Pod"]
      HOOK["CNI/eBPF interception"]
      PX["Shared L7 proxy on node"]
      APP --> HOOK --> PX
    end
    PX --> T["Network"]
    T --> DEST["Destination Pod/app"]
~~~

Mỗi môi trường có thể triển khai proxy theo vị trí/hook khác nhau: socket connect, TC ingress/egress, netfilter redirect hoặc tunnel. **Thấy một DaemonSet proxy trên node chỉ chứng minh proxy được triển khai**, không chứng minh flow `A→B` bị redirect vào nó. Phải có flow policy/map, proxy connection/telemetry và packet/socket evidence gắn cùng request.

### 2.3. Mesh kiểu node tunnel + waypoint

Một kiến trúc khác chạy **node-level L4 tunnel proxy** cho workload traffic và có thể dùng **waypoint L7 proxy** để xử lý HTTP/gRPC policy/routing khi một workload/service được cấu hình dùng waypoint. Ví dụ quen thuộc là mô hình ambient: `ztunnel` xử lý secure overlay/tunnel ở node; waypoint phục vụ L7 cho traffic được định tuyến tới nó.

~~~mermaid
flowchart LR
    A["Source application Pod"] --> Z1["Node A tunnel proxy<br/>L4 identity/mTLS"]
    Z1 --> W{"Traffic cần waypoint L7?"}
    W -->|Có| WP["Waypoint proxy<br/>HTTP/gRPC policy"]
    WP --> Z2["Destination node tunnel proxy"]
    W -->|Không| Z2
    Z2 --> B["Destination application Pod"]
~~~

Đây là sơ đồ **logic**: đường truyền, HBONE/tunnel endpoint và việc chọn waypoint thay đổi theo implementation/version/direction. Một request có thể được tunnel bảo vệ mTLS **mà không đi qua waypoint HTTP**. Ngược lại traffic không được mesh enroll, được exclude hoặc không hỗ trợ interception có thể đi thẳng.

**Không xem “sidecarless” là “meshless”**: không có proxy trong Pod vẫn có thể có node tunnel và/hoặc waypoint.

### 2.4. Đường direct không có L7 proxy cho flow đang xét

Một flow có thể không bị proxy L7 chặn mà đi theo Pod veth/CNI/host route, có hoặc không có policy enforcement ở eBPF/netfilter. **Lưu lượng đi qua eBPF dataplane** không có nghĩa nó đã qua **HTTP L7 proxy**; eBPF có thể thực thi L3/L4 routing/policy hoặc load balancing.

~~~mermaid
flowchart LR
    A["App Pod"] --> C["CNI route/policy/NAT"]
    C --> B["Peer Pod/backend socket"]
~~~

Khi gọi “direct”, phải chỉ rõ điều được loại trừ: **bypass sidecar? bypass waypoint? bypass node L7 proxy? bypass cả tunnel L4?** Một flow không đi qua waypoint vẫn có thể đi qua node L4 proxy; một flow bypass outbound proxy tại source vẫn có thể qua inbound proxy tại destination.

### 2.5. Bảng so sánh phạm vi

| Kiểu path | Thành phần có thể nhìn thấy ở Pod app | Thành phần quan sát ở node/mesh | Những gì chưa được suy ra |
| --- | --- | --- | --- |
| Sidecar | Container `istio-proxy`/`linkerd-proxy` hoặc sidecar khác, local listeners | CNI/netfilter redirection + proxy configs | Mọi port đều qua sidecar |
| Node L7 proxy | Có thể **không có** sidecar | Shared Envoy/proxy process, CNI redirect policies | Mọi Pod đều đi qua shared proxy |
| Node tunnel + waypoint | Thường không có sidecar | Tunnel daemon per node, waypoint workload | Mỗi flow đều qua waypoint |
| Direct L3/L4 | App process/veth/socket | CNI route, eBPF/iptables policy/NAT | Không có policy hoặc không có TLS end-to-end |
| HostNetwork/VM/egress gateway đặc biệt | Pod có thể dùng host netns/route | Mesh gateway, node interception hoặc bypass | Hành vi giống Pod thường |

**Nguyên tắc:** xác định **flow cụ thể và chiều**, không gán một kiến trúc cho toàn cluster từ một dấu hiệu đơn lẻ.

## 3. Control plane, data plane và thứ tự đặt câu hỏi

Control plane có thể phân phối clusters/listeners/routes/certificates và chính sách mTLS/authorization tới proxies. Data plane mới thực hiện **accept/forward/reset/drop**. Vì vậy:

- Namespace có label mesh injection hoặc ambient enrollment là **ý định/cấu hình**.
- Pod có sidecar, node có tunnel DaemonSet hoặc waypoint tồn tại là **bằng chứng thành phần được tạo**.
- Proxy ở trạng thái connected/ready là **bằng chứng cấu hình/control-plane liveness**.
- Route/cluster/listener đúng trong proxy config là **bằng chứng proxy có cách xử lý flow nếu flow tới đó**.
- Access-log entry, proxy counter delta, packet/socket mapping, CNI redirect event và backend trace cùng request ID mới là bằng chứng mạnh hơn rằng **flow thực đi qua thành phần đó**.

### 3.1. Bốn câu hỏi trước mọi lệnh

1. **Flow nào?** Source workload Pod/UID/IP/namespace/service account, destination FQDN hoặc PodIP, port/protocol, IPv4/IPv6, request ID, time.
2. **Interception ở đâu?** App socket, sidecar, node CNI/eBPF, tunnel, waypoint, egress gateway, destination inbound path?
3. **Quan sát từ đâu?** Pod app, Pod sidecar, node proxy, node NIC, waypoint, backend? Logs/metrics có sampling không?
4. **Đã biết điều gì và chưa biết điều gì?** Có sidecar chưa có nghĩa flow qua; không thấy Envoy log chưa có nghĩa bypass.

### 3.2. Phân biệt chiều outbound và inbound

~~~text
A app -> A outbound proxy -> network -> B inbound proxy -> B app
          ^  có thể bypass              ^  vẫn có thể intercept
~~~

Một flow outbound có thể không dùng source sidecar nhưng destination có inbound policy; hoặc source dùng proxy còn destination không mesh enroll. Node tunnel có thể xử lý từng chặng, waypoint chỉ ở một chiều/gateway cụ thể. Phải báo rõ **source outbound, destination inbound, tunnel L4, proxy L7 và direct hop**.

### 3.3. Chốt giao thức transport

- TCP/HTTP1.1, HTTP/2/gRPC, TCP opaque hay UDP/QUIC?
- Sidecar/router có thực sự hỗ trợ L7 inspection cho cổng được gán không?
- mTLS thuộc proxy-to-proxy hay end-to-end application TLS? Có TLS passthrough?
- DNS trả Service VIP, PodIP, headless endpoints hay proxy address?
- App dùng egress proxy/HTTP CONNECT bên ngoài mesh không?

Một flow gRPC có TLS passthrough có thể **được L4 proxy chuyển tiếp nhưng không có HTTP route telemetry**. Một HTTP/3/QUIC UDP/443 có thể bị mesh xử lý khác HTTP/2/TCP/443. Không dùng một thử nghiệm TCP:443 để khẳng định UDP path.

## 4. Chốt môi trường và bằng chứng gốc trước khi xem proxy

### 4.1. Ghi ticket và mốc thời gian

~~~text
Incident ID, UTC/local timezone, first-bad/last-good:
Cluster context/namespace, mesh vendor/mode/version:
Source Pod name/UID/node/IP/service account:
Destination Service/FQDN/Pod name/UID/IP/node:
Source/destination ports, TCP/UDP, IPv4/IPv6:
TLS mode, ALPN, SNI/HTTP Host, method/path/request ID:
Observed symptom: NXDOMAIN, SYN timeout, TLS alert, 403, 503, reset:
Source/destination mesh enrollment labels/annotations:
Visible sidecar containers, node proxies, waypoints, gateways:
App container logs, proxy metrics/log availability:
Changes/rollout/policy updates, existing attempts:
Collector permission, evidence storage/privacy/retention:
~~~

Một Service có nhiều replicas và routing policies có thể chọn **nhiều đích**. Nếu chỉ một backend lỗi, nhìn proxy log của Pod khác sẽ thấy “không có request”. Ghi **Pod UID/replica, thực tế upstream host/IP, node** cùng trace.

### 4.2. Lệnh read-only chọn đúng Pod và Service

~~~bash
# Tên và labels là ví dụ; dùng đúng cluster context được phép
kubectl get pods -n shop -o wide
kubectl get service -n shop checkout -o wide
kubectl get pod -n shop checkout-abc123 --show-labels -o wide
kubectl describe pod -n shop checkout-abc123

# Containers, node, Pod IP và uid cho instance đang lỗi
kubectl get pod -n shop checkout-abc123 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.spec.containers[*].name}{"\n"}'

# Endpoints data for Service nếu đang phân tích đường Service
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o wide
~~~

Các lệnh chỉ đọc nhưng output có thể chứa địa chỉ và labels nội bộ. **Không chỉnh labels/injection annotation** để “thử mode khác” trước khi định vị flow; những thay đổi đó có thể làm pods restart hoặc đổi traffic policy.

### 4.3. Labels và annotation là gợi ý, không phải bằng chứng data path

Ví dụ một số môi trường có labels `istio-injection=enabled`, `istio.io/rev` hoặc `istio.io/dataplane-mode=ambient`. Chúng có thể chỉ trạng thái mong muốn: Pod cũ chưa được inject, workload có opt-out, revision khác hoặc node CNI chưa xử lý như dự kiến. Một Pod vừa chuyển namespace labeling có thể chưa đổi mạng cho đến recreate.

Dùng labels để **định hướng kiểm tra**, rồi xác nhận container/daemon enrollment, actual proxy config, CNI redirect và flow evidence.

### 4.4. Control-plane healthy nhưng request vẫn fail

Proxy có kết nối tới control plane và nhận config “ACK” không bảo đảm app:

- Đã tạo socket hoặc gửi request tới đích đó;
- Đã được CNI redirect đúng interface/port;
- Có đúng mTLS identity/certificate;
- Đã có healthy upstream endpoint và DNS;
- Đã nhận HTTP Host/path/headers mong đợi;
- Chưa bị AuthorizationPolicy/NetworkPolicy deny.

Cần phối hợp **Pod app logs → proxy/tunnel logs → backend logs**, không chỉ nhìn dashboard “mesh green”.

## 5. Xác định flow có sidecar trong Pod hay không

### 5.1. Kiểm containers thật, không chỉ tên namespace

~~~bash
kubectl get pod -n shop frontend-abc123 \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{end}'

kubectl get pod -n shop frontend-abc123 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" restartCount="}{.restartCount}{"\n"}{end}'
~~~

Sidecar có thể mang tên `istio-proxy`, `linkerd-proxy`, hoặc tên tùy triển khai. Một Pod có container tên `proxy` không chứng minh đó là service-mesh proxy; đọc image, args, owner/annotations và mô hình đã biết. Nếu Pod không có sidecar, có thể là **ambient/node proxy**, không mặc định là bypass.

### 5.2. Kiểm app và sidecar trong cùng Pod netns

~~~bash
# Chỉ thực hiện nếu app container có ss, curl và quyền kubectl exec
kubectl exec -n shop frontend-abc123 -c app -- ss -lntup

# Đọc proxy container logs nếu thật sự có container tương ứng
kubectl logs -n shop frontend-abc123 -c istio-proxy \
  --since=15m --tail=200 --timestamps
~~~

Trong Pod thường, app và sidecar **chia sẻ network namespace** nên socket table có thể hiển thị socket của cả hai; `ss -p` chỉ hiển thị owner nếu PID/proc visibility cho phép. Một local proxy có thể có listeners cấu hình riêng, song **port số cụ thể không phải contract chung cho mọi mesh/vendor/version**.

**Không thấy access log** có thể do access logging disabled, log sampling, rotation, request không đi qua proxy hoặc flow thuộc proxy khác. Phải có thêm negative/positive evidence.

### 5.3. Sidecar ready không đồng nghĩa được chọn trên mọi traffic

Pod spec có sidecar container và probe ready, nhưng routing có thể bypass:

- Loại trừ inbound/outbound ports hoặc IP ranges;
- Loopback/local socket traffic không đi qua interception như giả định;
- Proxy startup race, init/CNI redirect chưa có;
- Host networking hoặc traffic phát từ process/capability khác;
- UDP traffic không được xử lý bởi L7 HTTP sidecar đang xét;
- Service mesh egress policy không include endpoint;
- Workload cố ý sử dụng direct socket hoặc cơ chế networking khác.

Muốn biết **một flow** đi qua sidecar, cần kiểm listener/redirect config và dấu vết request ở sidecar với **thời gian, tuple, protocol và trace ID** tương ứng.

### 5.4. Đọc cấu hình proxy bằng công cụ quản trị, nếu có

Với môi trường Istio/Envoy sidecar và `istioctl` được tổ chức cung cấp, ví dụ **chỉ đọc**:

~~~bash
# Cú pháp/khả năng phụ thuộc phiên bản Istio và RBAC
istioctl proxy-status
istioctl proxy-config listeners frontend-abc123 -n shop
istioctl proxy-config clusters frontend-abc123 -n shop
istioctl proxy-config routes frontend-abc123 -n shop
~~~

Các lệnh trả control/data-plane config snapshots, **không tự chứng minh traffic đang chạy qua proxy**. Lệnh có thể chứa endpoint names, policy/metadata nhạy cảm; không xuất secrets hoặc toàn bộ config dump vào ticket công khai. Nếu không phải Istio hoặc phiên bản CLI khác, dùng công cụ **đúng vendor/version**, không tự suy toàn bộ mesh đều hỗ trợ `istioctl`.

### 5.5. TCP socket đôi khi gây hiểu nhầm

Một ứng dụng gọi `payments:443`. Vì transparent redirect, `ss` trong app có thể thể hiện socket với **original destination** theo API socket, trong khi packet thực đi qua redirect tới local proxy. Proxy mở một upstream connection mới. Một dòng `ss` thấy remote `payments:443` **không chứng minh bypass**; phải xem NAT/original-destination metadata, proxy downstream/upstream connections và netfilter/CNI hooks.

## 6. Phân biệt node-level proxy với sidecarless direct traffic

### 6.1. Node proxy có thể phục vụ nhiều workload

Node-level Envoy/proxy có thể là process/Pod đặc biệt trên mỗi node hoặc một số node, xử lý L7 authorization, visibility, HTTP routing. Nó có thể nhận traffic bằng CNI eBPF redirection ở **TC hook, socket hook hoặc netfilter**, tùy triển khai. Việc source Pod không có proxy container không loại trừ L7 proxy.

~~~text
Source Pod App TCP/HTTP
     |
     v
CNI/eBPF policy match (flow identity, port, protocol)
     |
     +-- proxy redirect -> Shared node Envoy -> upstream
     |
     +-- L3/L4 allow/drop/route without L7 proxy
~~~

Không gọi node proxy tồn tại là bằng chứng redirect. Cần **policy định tuyến traffic đến proxy**, flow-specific proxy telemetry và đối chứng upstream.

### 6.2. Dấu hiệu cần kiểm trước khi yêu cầu node tracing

1. CNI/mesh implementation nào đang hoạt động? Có L7 proxy thực không?
2. Workload/source identity/namespace labels có thuộc policy chọn L7 không?
3. Cổng/protocol có match rule đưa vào proxy không?
4. Node chứa source/destination Pod nào? Proxy process chạy trên node nào?
5. Node proxy có logs/counters/active connections cho **tuple và thời điểm** này không?
6. Traffic có đi qua alternate path: service LB, socket acceleration, hostNetwork, excluded ports?
7. Có policy mTLS hoặc HTTP L7 redirect chỉ cho một nhóm endpoints không?

Các câu trả lời cần xuất phát từ **CNI/policy config và telemetry được quyền đọc**, không giả định mọi policy áp trên toàn cluster.

### 6.3. Ví dụ với Cilium/Envoy là loại bằng chứng, không phải lệnh áp chung

Một số cài đặt Cilium có thể dùng eBPF policy/datapath và Envoy proxy cho L7. Các lệnh quan sát cụ thể thay đổi theo cài đặt/version/CLI và nơi proxy chạy (DaemonSet hay cấu hình khác). Khi được platform team cấp công cụ, ưu tiên **flow records** chứa source/destination identity, verdict, L7 proxy decision, và **Envoy access logs/stats** tương ứng.

Không lấy một record `FORWARDED` ở eBPF L3/L4 rồi tự kết luận HTTP đã đi qua Envoy. `FORWARDED` có thể chỉ khẳng định packet được phép đi qua hook chính sách. Ngược lại record `DROPPED` tại CNI trước proxy giải thích vì sao Envoy không có access log.

### 6.4. Một Pod có thể chịu hai lớp policy

Kubernetes NetworkPolicy/CNI L3/L4 và mesh AuthorizationPolicy mTLS/L7 có thể cùng áp dụng:

~~~text
Client -> CNI eBPF/network-policy  -> shared proxy L7  -> backend
              | denied                    | HTTP 403
              v                           v
       Không có proxy access log     Có proxy log/policy denial
~~~

Một lỗi kết nối timeout **trước proxy** thường khác proxy tạo HTTP 403 hoặc gRPC PERMISSION_DENIED. Không dùng mã `403` làm bằng chứng không có packet loss ở lớp khác; request có thể chạm proxy nhưng upstream retry thất bại.

## 7. Node tunnel, waypoint và mTLS ở mesh sidecarless

### 7.1. Tunnel L4 không nhất thiết có HTTP routing

Trong mô hình ambient kiểu node tunnel, node agent/tunnel proxy có thể đưa lưu lượng workload qua kênh secure overlay như **HBONE** (HTTP-based overlay transport) tới node đích, thực hiện identity/authentication ở L4. Không có waypoint không đồng nghĩa traffic **không được mesh bảo vệ**.

~~~text
App A (no sidecar)
    |
    +--> node A CNI capture/redirect
              |
              v
         node A tunnel proxy == secure overlay ==> node B tunnel proxy
                                                    |
                                                    v
                                               App B socket
~~~

Tunnel có thể mã hóa phần traffic inner nên physical-NIC capture chỉ thấy **outer endpoints/tunnel packets**, không thấy HTTP path/headers. Muốn xác minh “có tunnel”, đối chiếu node agent flow mapping và peer tunnel metrics, không chỉ thấy TCP port 443 trên underlay.

### 7.2. Waypoint xử lý L7 cho traffic được cấu hình

~~~text
App A -> source node tunnel -> waypoint Envoy -> destination node tunnel -> App B
                                  |
                                  +-- HTTP route, authorization, telemetry
~~~

**Waypoints không phải chặng bắt buộc của mọi flow**. Cách enroll waypoint (namespace, service account, service/workload label, policy) khác theo product/version; một service có waypoint không chứng minh mọi nguồn/loại traffic đi qua waypoint. Một flow được tunnel bảo vệ L4 nhưng **không có log HTTP tại waypoint** có thể là thiết kế hợp lệ.

### 7.3. Xác minh node agent và waypoint đều có đúng scope

Ví dụ lệnh đọc cơ bản để khám phá **trong namespace được phép**:

~~~bash
# Xem labels/enrollment intent của namespace
kubectl get namespace shop --show-labels

# Xem Pod spec/labels để xác minh Pod cụ thể
kubectl get pods -n shop --show-labels -o wide

# Xem các Gateway API objects nếu cluster có CRD/permission tương ứng
kubectl get gateway -n shop
~~~

Một Gateway object có thể là waypoint hoặc ingress theo **GatewayClass/labels/listeners/owner**, không phải cứ `kubectl get gateway` thấy là waypoint của workload. Không nên liệt kê/xuất toàn cluster resources ngoài phạm vi quyền. Với Istio ambient, kiểm data plane enrollment và actual traffic bằng **ztunnel/waypoint telemetry theo đúng version**, không chỉ labels.

### 7.4. Không lấy HTTP access log để phủ định L4 mTLS

L4 tunnel biết source identity, destination and connection metadata nhưng có thể không ghi full HTTP request path. Một client báo `connection reset`, node tunnel log thấy authorization reject, waypoint không thấy request: có thể traffic bị chặn **trước L7 waypoint**, hoặc chưa bao giờ được cấu hình qua waypoint. Cần chứng minh điểm chặn bằng L4 flow telemetry và policy, không suy từ thiếu log L7.

### 7.5. Chặng nào mã hóa và giải mã?

Mesh mTLS có thể diễn ra **proxy-to-proxy, node tunnel-to-node tunnel, hoặc application-to-application**. Một gói capture ở:

- App container: có thể thấy plaintext HTTP vào local sidecar, hoặc TLS của app;
- Sidecar outbound: có thể thấy mTLS upstream được thiết lập bởi proxy;
- Node physical NIC: có thể thấy encrypted tunnel/outer transport;
- Node tunnel after decapsulation: thấy inner IP/TCP flow nhưng vẫn có thể không có HTTP plaintext;
- Waypoint L7: có thể giải mã/quan sát HTTP theo policy mode;
- App server: thấy payload sau TLS termination phù hợp kiến trúc.

Không dùng `tcpdump` trên underlay để khẳng định nội dung HTTP **không tồn tại** chỉ vì không đọc được HTTP headers.

## 8. Chuỗi bằng chứng: khi nào có thể khẳng định flow đi qua thành phần nào?

### 8.1. Không có một dấu hiệu đơn lẻ nào đủ mạnh cho mọi mesh

Muốn nói “flow `frontend→checkout` đi qua proxy X”, cần nối ba nhóm bằng chứng:

1. **Nguồn thực phát flow:** app log/request ID, TCP/UDP tuple và thời điểm trong source Pod.
2. **Interception và proxy nhận flow:** CNI redirect/verdict, sidecar/node proxy inbound downstream metrics/access-log entry, hoặc tunnel/waypoint session telemetry theo cùng identity/tuple/time.
3. **Tác động sau proxy:** upstream TCP/TLS/HTTP connection, packet ra khỏi proxy, backend access log/trace cùng request ID hoặc upstream host.

Không đủ nếu chỉ có **proxy đã deploy** hoặc **control-plane config synchronized**.

### 8.2. Bảng “bằng chứng mạnh/yếu”

| Quan sát | Ý nghĩa thực tế | Không được tự kết luận |
| --- | --- | --- |
| Namespace label `istio-injection=enabled` | Có ý định cấu hình injection | Pod hiện có sidecar hoặc traffic đã đi qua |
| Pod containers chứa `istio-proxy` | Sidecar hiện diện | Tất cả outbound/inbound flows qua sidecar |
| `istioctl proxy-status` synced | Config được phân phối theo trạng thái báo cáo | HTTP request cụ thể có qua proxy |
| Node có ztunnel/Envoy DaemonSet | Node-level component tồn tại | Workload này được enroll/match policy |
| Envoy route `checkout` có trong config | Proxy có route xử lý phù hợp khi nhận request | Request có đến đúng listener/virtual host |
| Proxy request counter tăng 1 | Có traffic được xử lý trong cửa sổ | Chính request đang chẩn đoán nếu có traffic nền |
| Proxy access log cùng request ID | Một request logic vào proxy theo cấu hình logging | Đủ để nói hop trước/sau không lỗi |
| CNI flow record redirect to proxy | Hook đã quyết định đưa flow vào proxy | Proxy tiếp nhận thành công hoặc L7 allow |
| Mesh node tunnel peer bytes tăng | Có lưu lượng qua secure tunnel tại peer | Payload là HTTP hoặc qua waypoint |
| Server access log cùng trace ID | Backend nhận request | Path tới backend gồm proxy nào |
| Không thấy proxy log | Chưa có record ở nguồn log đó | Proxy chắc chắn bị bypass |

### 8.3. Ba độ tin cậy cho kết luận

- **Đã xác minh:** flow-specific ID/tuple và timestamp nối được app → interception → proxy → upstream/backend bằng logs/counters/capture phù hợp; không mâu thuẫn lớn.
- **Có khả năng:** deployment config + CNI policy + tổng counters ủng hộ, nhưng thiếu flow correlation; ghi rằng chưa có bằng chứng trực tiếp.
- **Chưa đủ bằng chứng:** log bị sampling/disabled, thiếu quyền quan sát proxy, traffic encrypted, capture ở sai hook hoặc flow đi nhiều paths.

Khi nói “flow **bypass waypoint**”, tốt nhất chỉ kết luận trong **đúng thời điểm/protocol/source/destination/policy scope** đã kiểm, kèm coverage. **Không chứng minh một phủ định tuyệt đối cho mọi flows** chỉ từ một lần thử.

### 8.4. Request ID không phải định danh TCP packet

HTTP/2/gRPC có thể multiplex nhiều requests/streams trên một TCP connection; proxy có thể retry upstream và tạo **nhiều attempts** cho một request ID. Ngược lại có thể có nhiều request IDs trên một downstream connection. Sử dụng cả **request ID/trace span + 5-tuple + timestamp + proxy attempt/upstream host**, không ghép một packet với một request chỉ bằng số thứ tự.

Một proxy full L7 tạo TCP connection mới tới backend, nên **TCP sequence number downstream không khớp upstream** là bình thường. Đừng gọi đó là packet tampering hoặc loss.

## 9. Phép thử có kiểm soát để xác định đúng flow

### 9.1. Ưu tiên nguồn ứng dụng đang lỗi

Một client Pod `frontend-abc123` có kết nối được phép tới checkout:

~~~bash
# Nếu container app có curl; URL và target là ví dụ
kubectl exec -n shop frontend-abc123 -c app -- \
  curl -sS --connect-timeout 2 --max-time 8 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://checkout.shop.svc/healthz
~~~

Dùng **đúng container/source identity** và đích thực tế của request lỗi. Một diagnostic Pod có labels/service account khác có thể bị NetworkPolicy hoặc mesh authorization xử lý khác. Health endpoint nên read-only và tránh load quá mức; `curl` có proxy/environment/CA riêng, không nhất thiết tái hiện application client. Ghi giới hạn.

### 9.2. Ghép HTTP request với proxy và backend

Nếu hệ thống hỗ trợ forwarded request ID và người vận hành được phép dùng header đó:

~~~bash
# Ví dụ request ID duy nhất cho phép thử, không chèn credential
kubectl exec -n shop frontend-abc123 -c app -- \
  curl -sS --max-time 8 \
  -H 'X-Request-ID: mesh-diag-20261208-a01' \
  https://checkout.shop.svc/healthz
~~~

Cần kiểm proxy có **giữ/generate/replace** header và log có ghi nó không. Việc thêm một header có thể ảnh hưởng route/policy, nên chỉ coi tương đương traffic thật khi biết hệ thống không dùng header đó để đổi behavior. Nếu dùng OpenTelemetry trace context, chỉ sử dụng format chuẩn và chính sách tracing của hệ thống, không tự tạo sai traceparent.

Trong báo cáo:

~~~text
request ID: mesh-diag-20261208-a01
source Pod UID/IP/service account:
client URL, actual destination, transport, HTTP version:
sidecar/node proxy or waypoint access log entry + upstream host:
CNI/tunnel flow record and verdict:
destination app/server log entry:
mismatch or missing hops, logging/sampling limitations:
~~~

### 9.3. So hai nguồn và hai loại đích

Để phân biệt source policy/mesh enrollment, cùng target có thể thử từ:

- Client A: đúng application Pod đang lỗi;
- Client B: Pod khác **có cùng service account/namespace labels và policy** nếu thực sự tương đương;
- Đích Service FQDN và đích PodIP **chỉ khi test bảo đảm Host/SNI/mTLS/policy tương ứng**.

Không tùy tiện gọi PodIP bằng HTTP plaintext khi traffic production dùng mTLS proxy bắt buộc: việc fail lúc đó có thể là **chính sách bảo vệ đang hoạt động**.

### 9.4. Giữ nguyên protocol và IP family

- `curl --http2` trên client có build hỗ trợ HTTP/2 có thể kiểm HTTP/2 nhưng negotiation thực cần được ghi; không tự bằng gRPC.
- `curl --http3-only` chỉ có trên build hỗ trợ HTTP/3 và kiểm QUIC/UDP; không phải cách kiểm TLS/TCP.
- `curl -4` và `curl -6` giúp đối chứng A/AAAA/IPv4/IPv6 nhưng có thể chọn endpoint hoặc route khác.
- `--resolve name:port:IP` giữ HTTP Host/SNI từ URL trong phép thử direct IP, nhưng **proxy mode có thể làm semantics khác**; ghi remote/proxy peer.

Không kết luận “waypoint bỏ qua gRPC” nếu thực ra command chạy HTTP/1.1 sai cổng hoặc qua route khác.

## 10. Nhìn socket và chuyển tiếp proxy mà không nhầm TCP endpoints

### 10.1. App socket có thể không cho biết proxy ở chặng nào

~~~bash
# Chỉ khi container có ss và có RBAC exec
kubectl exec -n shop frontend-abc123 -c app -- ss -ntoi
kubectl exec -n shop frontend-abc123 -c app -- ss -lntup
~~~

Nếu app hiện remote `checkout:443`, với transparent redirection nó **vẫn có thể đi qua local proxy**. Một socket có original destination metadata khác với proxy's upstream connection. Node-level eBPF/socket interception còn có thể xảy ra trước hook nơi công cụ bắt packet nhìn thấy.

### 10.2. Một logical request, nhiều TCP connections

~~~text
Source App socket:
  10.40.1.10:51422 -> checkout Service:443

Source sidecar downstream:
  accepts intercepted app traffic
Source sidecar upstream:
  10.40.1.10:49318 -> destination sidecar:port

Destination sidecar downstream:
  accepts mTLS from source proxy
Destination sidecar upstream:
  local connection -> app 127.0.0.1:8080

Backend app:
  sees proxy as peer or original source preserved depending implementation
~~~

Đây là **logical example**; proxy có thể preserve original destination, source, TCP metadata hoặc dùng socket transparently theo implementation. Không giả định mỗi mesh có đúng bốn TCP handshakes hoặc cùng IP/port ở mọi chặng. Với node tunnel, còn có outer transport shared across flows.

### 10.3. L7 logs thường phân biệt downstream và upstream

Khi đọc access log/metrics của Envoy hoặc proxy tương tự, ưu tiên:

- **Downstream local/remote address**, listener/connection;
- **Upstream cluster/host/address** và retry attempts;
- Response code/response code details, reset reason, response flags;
- Route/virtual host, Host/SNI, ALPN, HTTP/gRPC status;
- Source workload identity, mTLS principal khi có;
- Request ID/trace ID, bytes, duration và start timestamp.

Không dựa vào một **response flag** mang tính vendor/version-specific rồi quy ngay nguyên nhân. Ví dụ một flag “no healthy upstream” chỉ hỗ trợ việc proxy không chọn được upstream, chưa phân biệt EndpointSlice rỗng, control-plane stale hay backend unhealthy nếu chưa kiểm config/health.

### 10.4. TCP RTT và TLS mTLS là hai tầng khác nhau

`ss -i` có thể báo TCP RTT/retransmissions của **chặng TCP tại nơi nó chạy**. Một số chặng proxy app→sidecar đi localhost nên RTT rất thấp, trong khi proxy→destination tunnel có retransmissions hoặc mTLS handshake fail. Muốn đo end-to-end user latency, cần **app timing + per-hop proxy upstream timing**. TCP ESTABLISHED không chứng minh HTTP response hay mTLS authorization.

## 11. Packet capture nhiều ranh giới: đừng bắt một điểm rồi kết luận cả mesh

### 11.1. Xác định điểm P1..P5

~~~mermaid
flowchart LR
    A["P1 app Pod/socket"] --> B["P2 sidecar or CNI redirect"]
    B --> C["P3 node proxy/tunnel egress"]
    C --> D["P4 waypoint/inbound proxy"]
    D --> E["P5 backend app"]
~~~

Trên mesh khác nhau, có thể không có P2/P4 theo sơ đồ; không dựng cấu trúc giả để khớp kiến trúc yêu thích. **Xác định từ actual deployment và policy** rồi mới chọn capture locations.

### 11.2. Bắt gói bên Pod có giới hạn và quyền

~~~bash
# Chỉ khi app Pod có tcpdump và RBAC/capabilities cho phép
kubectl exec -n shop frontend-abc123 -c app -- \
  tcpdump -ni any -tttt -s 160 -c 120 \
  'tcp port 443 or tcp port 8080 or udp port 443'
~~~

- `-i any` trong Pod chỉ thu các interface **của netns Pod**, không tất cả Pods/nodes.
- Một packet có thể được ghi nhiều lần tại lo/veth, một TCP stream có thể được proxy mở lại với tuple mới.
- Snaplen thấp giảm payload nhưng cũng mất TLS fields/ICMP quotes cần kiểm.
- Nếu TLS/mTLS/tunnel mã hóa, không đọc được HTTP body từ underlay capture.
- BPF có thể bỏ qua outer tunnel/mTLS port hoặc dịch vụ thực đang ở proxy khác.
- Capture drop/permissions/clock cần ghi; **không thấy packet không đủ chứng minh packet chưa từng tồn tại**.

### 11.3. Node-side capture không nhất thiết thấy flow inner

Khi tunnel encapsulation ở cấp node:

~~~text
Source Pod inner:
  10.40.1.10:51422 -> 10.40.2.21:8080 TCP

Node A -> Node B underlay:
  nodeA:outer_port -> nodeB:tunnel_port
  encrypted/encapsulated payload carrying inner flow
~~~

Nếu chỉ lọc `tcp port 8080` ở physical NIC, có thể không thấy vì wire chỉ chứa outer traffic. Cần biết mesh/CNI tunneling protocol và hook; không mặc định một port cố định cho mọi vendor/version. Dùng **agent/tunnel telemetry mapping workload identity→peer** và capture hai phía tương ứng khi có quyền.

### 11.4. Full proxy không bảo toàn TCP seq/5-tuple

Một request HTTP vào waypoint có thể được waypoint giải mã/authorize rồi mở upstream TCP mới. Sequence number và source port sau waypoint thường khác trước waypoint; không ghép bằng `tcp.seq` across proxy. Dùng **request ID + proxy downstream/upstream mapping + thời điểm và backend logs**.

### 11.5. Cách khoanh vùng drop bằng cặp quan sát

| P1 | P2/P3 | P4/P5 | Diễn giải ưu tiên |
| --- | --- | --- | --- |
| App không phát request | Không có | Không có | App/DNS/proxy config trước network |
| App phát SYN | CNI log DENY/drop | Không có | CNI/NetworkPolicy hoặc node hook |
| Redirect vào proxy | Proxy downstream nhận, upstream TLS fail | Backend không nhận | mTLS identity/cert/cluster/upstream |
| Node tunnel nhận flow | Waypoint không có record | Backend có request | Có thể bypass waypoint theo policy; kiểm logging/sampling |
| Proxy upstream forward | Backend nhận, trả 503 | Client nhận 503 | Backend/app response, không phải network drop |
| Backend trả 200 | Proxy báo downstream reset | Client lỗi | Đường phản hồi/proxy/client timeout |
| Client không thấy 200 | Proxy/back-end logs đều có 200 | Client timeout | Return path, connection reset/retry/timeout hoặc wrong correlation |

Bảng là các **giả thuyết phân biệt**, không tự chứng minh. Các cặp phải cùng flow/time, cần kiểm capture coverage và proxy retry/connection pooling.

## 12. DNS, Service VIP, headless endpoints và mesh routing

### 12.1. DNS có thể trả một địa chỉ, proxy có thể chọn upstream khác

Kubernetes Service DNS thường giải thành ClusterIP, còn Service data plane chọn endpoint; sidecar/mesh proxy có thể có danh sách upstream từ service discovery/xDS, DNS capture, policy-based routing hoặc egress gateway. Vì vậy:

- `nslookup checkout.shop.svc` ra ClusterIP chưa chứng minh **app socket TCP** đi trực tiếp tới VIP;
- Proxy upstream host/IP có thể khác cluster VIP;
- Với headless Service, DNS có thể trả Pod endpoints;
- HTTP Host/SNI/route policy có thể đưa request đến subset v1/v2 dù DNS không thay.

Cần ghi **app-resolved IP, app socket destination, proxy cluster/route selected, actual backend Pod**. Không quy lỗi mesh chỉ từ “DNS trả đúng IP” hoặc “route host tới VIP có”.

### 12.2. Lệnh kiểm DNS và Service metadata chỉ đọc

~~~bash
kubectl get service -n shop checkout -o wide
kubectl get service -n shop checkout -o yaml
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o wide

# Nếu client container có công cụ và quyền exec
kubectl exec -n shop frontend-abc123 -c app -- \
  nslookup checkout.shop.svc
~~~

EndpointSlice có `addresses/ports/ready/serving/terminating` và thường liên quan Service discovery, nhưng proxy config có thể đang stale hoặc có subset policy. Đừng xem một snapshot EndpointSlice là đồng nhất với dynamic cluster state proxy ở cùng millisecond. Ghi resource timestamps và proxy control-plane sync.

### 12.3. Egress gateway cũng là một hop khác

Một policy có thể gửi external traffic qua **egress gateway** trước khi ra WAN. Khi đó app sidecar/node tunnel đã hoạt động nhưng gateway upstream/ACL/DNS lỗi có thể gây `502/503` hoặc timeout. Kiểm source→gateway, gateway→external host và return path riêng. Không tự “disable egress gateway” để chứng minh route trực tiếp nếu vi phạm policy.

### 12.4. Ngữ cảnh IPv4/IPv6 và port/protocol

Service/POD dual-stack có IPv4/IPv6 endpoints khác nhau. Một flow TCP/443 có thể được HTTP policy quan sát, trong khi UDP/443 QUIC bỏ qua L7 proxy hoặc dùng path khác. Keep actual DNS A/AAAA, network source family, node/CNI route và mesh match config; không lấy một `curl -4` thành công làm bằng chứng mọi flows IPv6/UDP đi cùng proxy.

## 13. mTLS: chứng minh identity và encryption ở đúng chặng

### 13.1. mTLS handshake giữa thành phần nào?

Một kiến trúc sidecar có thể bảo vệ **sidecar↔sidecar** bằng mTLS, trong khi app↔sidecar dùng HTTP plaintext localhost. Node tunnel có thể bảo vệ **ztunnel↔ztunnel**, còn waypoint có thể có kết nối/tunnel khác. Ứng dụng cũng có thể tự tạo TLS end-to-end bên trong tunnel.

Trong báo cáo, không viết chung chung “ứng dụng có mTLS” nếu thực tế **mesh proxies** mới là TLS endpoints. Ghi rõ:

~~~text
Source identity: service account / workload SPIFFE principal (if present)
TLS origin: application / source sidecar / node tunnel
TLS peer: destination sidecar / node tunnel / waypoint / backend app
Transport: TCP/TLS, HBONE tunnel, UDP/QUIC, or app end-to-end TLS
Encryption observed at which capture boundary:
Authorization policy evaluated by which component:
~~~

### 13.2. Tách TLS handshake, peer authentication và HTTP authorization

| Giai đoạn | Dấu hiệu lỗi | Nguồn kiểm |
| --- | --- | --- |
| DNS/route tới proxy peer | No route, SYN timeout | App/node/sidecar socket, CNI |
| TCP/Tunnel connect | Retransmission, RST, timeout | Proxy/tunnel counters, capture |
| TLS negotiation | Alert, handshake timeout, SNI/ALPN mismatch | mTLS/proxy logs, cert validity |
| Peer identity | Trust domain/SPIFFE principal invalid, cert mismatch | Mesh identity/authn telemetry |
| Authorization | Proxy denial; có thể HTTP 403/gRPC code hoặc transport close | Authorization policy verdict và logs |
| L7 route | Route missing, cluster unhealthy, retry exhausted | Envoy route/cluster/upstream logs |
| Backend application | HTTP 4xx/5xx, timeout, DB error | Backend request trace |

Một `HTTP 403` thường là **L7 response/policy**, không có nghĩa TCP packet chưa tới proxy. Một TCP reset có thể do L4 authorization reject hoặc mTLS failure, nhưng cũng có thể là app/ngưỡng timeout; cần xem log ở thành phần thực sự tạo reset.

### 13.3. Cấu hình mTLS không đồng nghĩa flow đã qua mTLS

Policy yêu cầu STRICT mTLS cho một workload không tự chứng minh client đã handshake thành công hay tất cả flows đã bảo vệ. Muốn xác nhận:

- Config effective của source/dest identities và ports;
- Peer certificate/identity xác nhận bởi proxy hoặc tunnel;
- Session counters/logs/telemetry cho flow;
- Packet ở đường phù hợp nhìn thấy encrypted outer hoặc TLS negotiation (với giới hạn capture).

**Không giải mã TLS bằng cách xuất private keys/certificates** hoặc tắt STRICT policy trên production để kiểm. Có thể dùng metrics/logs đã được cấu hình cho mục đích chẩn đoán và đúng quyền.

### 13.4. Proxy policy lỗi khác Kubernetes NetworkPolicy drop

Nếu CNI drop trước proxy, proxy thường không có request log; client có thể timeout. Nếu proxy HTTP authorization deny, có thể nhận `403` kèm proxy response metadata; nếu mTLS fail, có thể thấy reset/alert. Nhưng thứ tự hooks thay đổi theo implementation, vì vậy xác nhận **cặp CNI + proxy evidence**, không suy chỉ từ status code.

## 14. HTTP/2, gRPC và timeout qua nhiều proxy hops

### 14.1. L7 hiểu HTTP chưa chắc xử lý mọi giao thức

Mesh có thể xử lý HTTP/1.1, HTTP/2/gRPC, opaque TCP hoặc TLS passthrough ở các mức khác nhau theo protocol detection/port naming/ALPN/config. Nếu L7 route/policy không thấy request trong khi L4 proxy bytes tăng, nguyên nhân có thể là:

- Traffic bị coi là **opaque TCP** do protocol identification;
- HTTP bị mã hóa end-to-end mà proxy không giải mã;
- gRPC stream/HTTP2 frames trên connection đã tồn tại;
- Request bypass waypoint nhưng vẫn qua tunnel;
- Log sampling/disabled hoặc proxy chỉ log failed events;
- UDP/QUIC được xử lý ở đường khác.

Không coi mọi request trên cổng 443 là HTTP/1.1 dễ đọc.

### 14.2. Deadline và timeout phân tầng

Giả sử client deadline 2 giây nhưng proxy có upstream timeout 5 giây và retry policy 2 attempts. Client có thể hủy request sau 2 giây, proxy báo downstream reset còn backend xử lý request một phần. Cần ghép:

- Client RPC deadline, app logs/timeouts;
- Proxy downstream duration, response flags, retried upstream attempts;
- Upstream connect/TLS time, pending request pool/queue;
- Backend trace, DB work và cancellation behavior.

Một `grpc-status=DEADLINE_EXCEEDED` không tự là packet loss; HTTP/2 flow control, queueing, backend sleep, sidecar buffering cũng có thể khiến client deadline.

### 14.3. Retry có thể che partial failures

Một logical GET có thể nhận retry từ proxy và cuối cùng 200 dù một backend trước đó trả 503. Nếu thấy **hai backend requests cho một client request**, không gọi đó là network duplication ngay. Xem proxy retry count, route policy, idempotency, upstream attempts và backend Pod identity.

Với POST hay giao dịch không idempotent, thay retry policy có rủi ro nhân bản side effects; không tự bật retries như workaround mà chưa phân tích semantics và approval.

### 14.4. Tách latency theo chặng

~~~text
Client total: 800 ms
  App DNS/connect/TLS stage
  Source proxy downstream queue
  Source proxy upstream connect or mTLS
  Node tunnel/waypoint if used
  Destination proxy processing
  Backend application/DB
  Return path and response framing
~~~

Không cộng `curl time_connect + time_appconnect + time_starttransfer + time_total` vì các giá trị thường là **mốc thời gian cộng dồn từ đầu transfer**. Không lấy HTTP TTFB/2 để gọi one-way network delay. Ghi thời gian theo **cùng request ID** nếu muốn phân bổ, lưu ý clocks giữa proxies/hosts có thể lệch.

## 15. UDP, QUIC, DNS và những flow không giống TCP/HTTP

### 15.1. QUIC/HTTP3 qua UDP khác HTTP2/TCP

Một browser có thể dùng QUIC UDP/443, trong khi `curl --http2` và proxy Envoy L7 routing dùng HTTP/2 TCP/443. Nếu HTTP3 fail nhưng HTTP2 succeeds, chưa được kết luận “mesh proxy L7 lỗi” nếu mesh/CNI interception, UDP policy, NAT/MTU hoặc gateway handling khác. Dùng **client hỗ trợ QUIC**, xác minh phiên bản/protocol thực và capture UDP/443.

### 15.2. DNS có thể ở trước hoặc trong mesh

Một số mesh có DNS capture/proxy, một số để DNS tới CoreDNS trực tiếp; một số apps dùng DoH/DoT ngoài mesh. DNS UDP/53 flow có thể bị exclude hoặc xử lý bởi node agent mà không xuất hiện trong HTTP proxy logs. Nếu DNS lookup fail, kiểm **resolver config trong đúng Pod**, actual queried resolver, DNS packets/DoH, proxy settings và logs thay vì suy “mesh không đi qua waypoint”.

### 15.3. ICMP ping không đo HTTP mTLS path

`ping` ICMP có thể bypass L7 proxy, nhận policy riêng hoặc bị block; một ICMP Echo OK tới Pod IP không chứng minh HTTP/gRPC qua mesh thành công. Ngược lại ping fail không chứng minh Service HTTP fail. Sử dụng ICMP cho baseline IP/path, rồi test **đúng TCP/UDP, Host/SNI, identity và method**.

### 15.4. Traffic được exclude hay không mesh enroll

HostNetwork Pods, node processes, health probes, certain ports/IP ranges hoặc platform agents có thể có interception exemptions tùy config. Không mặc định tất cả ngoài Pod sidecar đều đi “direct” hoặc tất cả ports đều có mTLS. Quyết định dựa trên **effective capture configuration, policy, CNI/node telemetry và actual flow**.

### 15.5. Cẩn thận với Kubernetes probes

HTTP readiness/liveness probe có thể đến Pod IP từ kubelet/node và đi path **khác client mesh mTLS**. Một readiness 200 không chứng minh user gRPC request sẽ qua waypoint hay có identity hợp lệ. Một readiness 503 không đủ xác định proxy path nếu probe đi direct tới management port. Phải so source/kubelet, destination port/protocol và probe settings.

## 16. Ma trận chẩn đoán: từ triệu chứng tới điểm chặn đầu tiên

| Dấu hiệu quan sát | Bằng chứng tiếp theo | Giả thuyết ưu tiên | Không được tự kết luận |
| --- | --- | --- | --- |
| Pod có sidecar, không có access log | Access logging/sampling, redirect rules, proxy stats | Log chưa bật, bypass, flow khác proxy | Sidecar chết |
| Không có sidecar, vẫn thấy mTLS tunnel | Node agent/ztunnel telemetry, CNI capture | Sidecarless mesh L4 | Traffic direct hoặc plaintext |
| ztunnel bytes tăng, waypoint không có HTTP log | Workload/waypoint enrollment, policy, request ID | L4-only path hoặc logging gap | Không qua mesh |
| Shared Envoy trên node nhưng flow không có L7 log | CNI policy redirect/verdict, Envoy downstream | L3/L4 forwarding hoặc bypass node L7 | Có Envoy = mọi HTTP qua Envoy |
| CNI drop trước proxy | CNI flow event + source/target labels | NetworkPolicy/L3-L4 rule | Envoy mất gói |
| Source proxy nhận, upstream cluster unhealthy | Proxy endpoints/config vs EndpointSlice, backend readiness | No healthy upstream/discovery/config | DNS client lỗi |
| Proxy route match sai Host | Envoy route/virtual host, request :authority/SNI | L7 routing policy | IP route bị lỗi |
| TCP connected, mTLS handshake failed | Peer identity/cert/trust/clock, TLS logs | Authentication/negotiation | HTTP application timeout |
| mTLS completed, HTTP 403 | Authz policy, JWT/claims/route logs | L7 deny hoặc app 403 | Network ACL drop |
| Client deadline 2s, upstream response 3s | Proxy timings, retries, backend trace | Deadline/server queue/pool | Một chiều packet mất |
| App PodIP direct 200, mesh path 503 | Upstream cluster/sidecar/waypoint/gateway | Mesh L7 path/config | App hoàn toàn hỏng |
| Mesh path 200, direct PodIP 403/reset | Mesh mTLS identity, inbound policy | Direct client không được phép | App listener hỏng |
| DNS fails nhưng proxy logs rỗng | Resolver/PAC/DoH/cluster DNS path | Request chưa đến proxy | Waypoint drop |
| Only UDP/443 fails | UDP policy/NAT/PMTU, QUIC support | QUIC transport path khác TCP | HTTP/2 proxy chết |
| Cross-node traffic fails, same-node works | CNI tunnel, node proxy, MTU, return route | Underlay/overlay/node issue | Cả mesh control plane hỏng |
| HTTP status 502 ở gateway, sidecar ok | Gateway→backend connect, TLS, upstream logs | Egress/Ingress hop failure | Source app DNS sai |
| Một replica có logs, một replica không | Subset, rollout, Pod UID, endpoint selection | Config/image/version skew | Log sampling luôn là nguyên nhân |

Bảng là **định hướng đặt giả thuyết**, không tự xác định root cause. Một flow có thể qua nhiều proxy, và mỗi proxy có thể tạo error response hoặc reset khác nhau; cần biết **thành phần nào phát tín hiệu**.

### 16.1. Quy tắc “điểm quan sát cuối cùng tốt”

Khi client timeout, tìm thành phần cuối cùng chắc chắn **nhận đúng request/flow** và thành phần đầu tiên có bằng chứng **không nhận hoặc từ chối** nó. Ví dụ:

~~~text
Client app emitted request ID=mesh-42
Source sidecar downstream received mesh-42
Source sidecar upstream connect to gateway failed
Destination waypoint log absent
Backend app log absent
~~~

Ưu tiên vùng **source sidecar upstream→gateway**, chưa có lý do nói waypoint làm mất request. Tuy nhiên nếu proxy logs sampling, “absent” vẫn có giới hạn; bổ sung upstream connect error/counters và capture trước khi quy trách nhiệm.

### 16.2. Khi proxy hiển thị 200 nhưng client timeout

Có thể backend/proxy đã gửi 200 sau khi client deadline hết, downstream connection reset, return path mất gói hoặc log thuộc **retry attempt** khác. So request ID, original client connection, timestamps, downstream bytes sent/received, retry/connection pools và backend processing. Một upstream response `200` không đủ chứng minh client **đã nhận** 200.

### 16.3. Khi proxy hiển thị 503 nhưng backend cũng có 200

Có thể 503 từ **một attempt** còn 200 từ retry request khác; hoặc proxy tạo 503 do health/outlier detection trong khi backend của attempt khác khỏe. Ghép request/trace ID, retry index, upstream host và Pod UID; không gán hai records không liên quan cho cùng request chỉ dựa hostname.

## 17. Mười tình huống thực địa: cách chứng minh đường dữ liệu

### Ca A — Sidecar có trong Pod nhưng một port được exclude

**Triệu chứng:** ứng dụng `checkout` gọi HTTP tới `orders:8080` có Envoy access log, nhưng gọi database TCP/5432 không thấy log. Operator kết luận sidecar không bắt traffic database.

**Bằng chứng:** Pod có sidecar, proxy config/pod annotations thể hiện một exclusion cho outbound TCP/5432, node/veth capture cho thấy DB connection direct; access logging chỉ bật HTTP. Với TCP opaque, ngay cả khi qua proxy cũng có thể không có HTTP access log.

**Kết luận:** nếu exclusion + flow evidence khớp, DB port **bypass proxy outbound cụ thể** theo chủ đích. Điều đó **không tự chứng minh** DB traffic không bị CNI NetworkPolicy hoặc destination inbound proxy xử lý. Không mở capture toàn bộ DB payload hoặc xóa exclusion khi chưa có phê duyệt.

### Ca B — Namespace đã bật injection nhưng Pod cũ không có sidecar

**Triệu chứng:** namespace `shop` được gán label injection 10 phút trước; một Pod có Envoy, Pod còn lại không. Hai replicas có behavior khác nhau.

**Bằng chứng:** `kubectl get pod ... -o jsonpath` cho containers thực và Pod creation timestamps: replica cũ được tạo **trước** thay đổi injection; replica mới được inject. CNI/mesh control plane chỉ thấy proxy từ replica mới.

**Kết luận:** label biểu diễn **intended enrollment**, không retroactively thêm sidecar cho Pod đang chạy. Cần đánh giá rollout/recreate policy với owner, kiểm tất cả replicas và change impact. Không quy thiếu log ở replica cũ là Envoy mất gói.

### Ca C — Node-level eBPF forward nhưng không redirect vào Envoy L7

**Triệu chứng:** ứng dụng không có sidecar, node có shared Envoy, HTTP request vẫn thành công nhưng Envoy không log. Operator cho rằng tất cả HTTP phải đi qua Envoy.

**Bằng chứng:** CNI flow record cho thấy L3/L4 FORWARDED nhưng effective L7 redirect rule không match source identity/dest port; node Envoy downstream counters không tăng cho flow. Backend nhận request với đúng source tuple.

**Kết luận:** traffic có thể đi theo **CNI datapath trực tiếp ở L3/L4**, không qua node Envoy L7 cho flow đó. L3/L4 forwarding vẫn có thể thực thi chính sách mạng. Không lấy sự hiện diện Envoy làm proxy-path proof.

### Ca D — Ambient node tunnel có mTLS, waypoint không thấy HTTP

**Triệu chứng:** app Pod không có sidecar; secure tunnel counters tăng, backend nhận HTTP, nhưng waypoint logs trống. Người trực khẳng định client đã bypass mesh.

**Bằng chứng:** node tunnel ghi identity flow và secure peer traffic, effective enrollment/policy không chỉ định waypoint cho workload/service/traffic đó. Waypoint HTTP logs không xuất hiện nhưng flow L4 mTLS và backend request được ghép theo time/tuple.

**Kết luận:** có thể là **mesh L4 tunnel without L7 waypoint**, không phải bypass toàn bộ mesh. Nếu waypoint được yêu cầu bởi chính sách, phải xem lại enrollment/waypoint routing thay vì sửa CoreDNS.

### Ca E — Waypoint có tồn tại nhưng chỉ một namespace/service dùng

**Triệu chứng:** hai Services cùng cluster, `orders` đi qua waypoint còn `payments` không. Team nghĩ proxy thất thường.

**Bằng chứng:** Gateway/waypoint ownership/enrollment config gắn với service account/namespace/service của `orders`; `payments` chưa được cấu hình dùng waypoint. Node tunnel telemetry của hai flows đều có mTLS, nhưng only `orders` xuất hiện ở waypoint access logs.

**Kết luận:** **đường L4 và L7 khác nhau có chủ đích**, không mặc định waypoint mọi service. Xác minh policy contract rồi mới đề nghị enrollment; không sửa proxy port hay restart node tunnel khi không có lỗi.

### Ca F — CNI NetworkPolicy drop trước khi request vào proxy

**Triệu chứng:** client `frontend` timeout, backend log rỗng, sidecar/waypoint cũng không có access log. Người trực đổ lỗi mesh control plane.

**Bằng chứng:** CNI flow telemetry có DENY cho source Pod identity → destination port, có timestamp/tuple; capture source thấy SYN còn capture sau policy hook không thấy; proxy downstream counters không tăng. Effective NetworkPolicy chọn source/dest tương ứng.

**Kết luận:** packet bị chặn ở **CNI policy boundary trước proxy** theo implementation cụ thể. Kiểm policy intent và least-privilege allow có phê duyệt; không tự đổi mTLS STRICT, không restart gateway.

### Ca G — mTLS identity/trust không đúng dù TCP connect khỏe

**Triệu chứng:** source proxy TCP connected với destination proxy nhưng HTTP request không thành; proxy logs ghi TLS verification/peer identity mismatch.

**Bằng chứng:** source/destination proxy configs cho biết expected trust domain/workload identity, certificate validity/issuer, mesh policy; packet capture thấy TCP establishment, TLS handshake fail. Client/system clock và certificate lifetime được kiểm để loại time skew.

**Kết luận:** ưu tiên **mTLS identity/cert/policy**, không phải DNS hay TCP route. Không tắt mTLS để “thử” trên production; kiểm issuance/rotation/control-plane distribution và restore qua quy trình.

### Ca H — Proxy 503 vì upstream cluster hoặc subset không có endpoint khỏe

**Triệu chứng:** application Pod trực tiếp `PodIP:8080/health` trả 200, nhưng mesh Service FQDN route v2 trả 503.

**Bằng chứng:** Envoy route chọn subset `version=v2`; EndpointSlices còn v1 và v2 nhưng v2 readiness/labels mismatch hoặc proxy cluster has zero healthy endpoints. Proxy response details xác nhận upstream selection failure.

**Kết luận:** lỗi ở **L7 routing/service discovery/endpoint subset**, không phải app socket của mọi Pods. So source proxy config sync, DestinationRule/route-equivalent và actual endpoint readiness; thay đổi subset/canary khi được duyệt.

### Ca I — gRPC deadline do proxy retry và upstream queue, không do IP loss

**Triệu chứng:** gRPC stream thỉnh thoảng DeadlineExceeded sau 2 giây; `ping` và TCP RTT ổn. Node proxy/L7 logs có retries, upstream pending requests và backend trace có queue lớn.

**Bằng chứng:** per-request trace cho thấy client deadline 2s, proxy thử upstream A rồi retry B, backend B trả sau khi client hủy. CNI packet loss metrics không có spike tương ứng.

**Kết luận:** ưu tiên timeout/retry/pool/backpressure hoặc backend processing; không khẳng định zero network loss chỉ từ ping. Không tăng retries bừa bãi, nhất là RPC không idempotent.

### Ca J — Egress gateway hoặc QUIC dùng đường khác HTTP/2

**Triệu chứng:** HTTP/2 TCP/443 tới external API hoạt động qua egress gateway, nhưng browser QUIC/UDP443 hoặc một app dùng direct UDP timeout.

**Bằng chứng:** egress policy/routing chỉ match TCP/HTTP, gateway logs thấy HTTP2 requests, không thấy UDP QUIC; CNI UDP verdict/NAT timeout hoặc firewall từ chối; packet capture actual source/destination/UDP flow được kiểm. App browser có thể fallback HTTP2 nên người dùng thấy chậm lúc đầu.

**Kết luận:** hai transport **không nhất thiết chung proxy path**. Xác minh UDP support, policy, VPN/NAT/PMTU và fallback, không quy node proxy L7 TCP hỏng khi HTTP2 hoạt động.

### 17.1. Tình huống đặc biệt: kết quả trái ngược sau restart

Nếu sau restart proxy/Pod vấn đề biến mất, chưa đủ nói proxy “memory leak” hay “stale route” là nguyên nhân. Restart thay **connection pools, DNS/cache, certificates, control-plane config, iptables/CNI state, Pod identity/UID, route selection** cùng lúc. Ghi logs/stats/capture **trước restart** và compare post-restart cùng source/target/workload; nếu không có evidence, kết luận chỉ là **khôi phục tạm thời, root cause chưa xác minh**.

## 18. Mười bài tập thực hành kèm lời giải

### Bài 1 — Có sidecar nhưng có chắc HTTP request qua nó?

~~~text
Source Pod containers: app, istio-proxy
Source sidecar status: Ready
Request: GET /healthz to checkout.shop.svc:8080
Source app log: HTTP 200 at 14:02:11
Source proxy access log: no matching entry
Backend app log: HTTP 200
~~~

**Yêu cầu:** phân loại mức kết luận về đường proxy, nêu ít nhất năm phép kiểm.

**Đáp án gợi ý:** **chưa đủ bằng chứng** để nói request bypass sidecar. Kiểm (1) sidecar access log enabled/sampling; (2) actual Pod/UID/container và thời gian; (3) capture inclusion/exclusion ports/IP; (4) proxy downstream counters trước/sau với workload nền được kiểm; (5) proxy upstream connection/cluster và TCP tuple; (6) HTTP request/trace ID được forward; (7) localhost/hostNetwork or egress policy exemptions. Chỉ khi các dấu hiệu cho thấy redirect không match và flow direct qua đúng path mới gọi outbound bypass trong scope đó.

### Bài 2 — Không có sidecar nhưng có tunnel mTLS

~~~text
Pod A container list: app only
Node agent telemetry: A->B secure tunnel connection
Backend B: HTTP 200
Waypoint logs: none
Waypoint not configured for B according to effective policy
~~~

**Đáp án:** Đây phù hợp **sidecarless mesh L4 tunnel** mà không qua waypoint L7. “Không có sidecar” và “waypoint không log” **không đủ** kết luận bypass mesh. Nên xác minh flow identity/time/peer tunnel and policy rồi ghi chặng L4 mTLS đã được quan sát, HTTP waypoint không áp dụng.

### Bài 3 — CNI FORWARDED và Envoy node không ghi request

~~~text
CNI flow: verdict=FORWARDED, TCP/8080
Node Envoy: no access log
Effective L7 redirect: only TCP/80 for this workload
Backend: receives TCP/8080 request
~~~

**Đáp án:** với đúng flow và logging coverage, TCP/8080 có thể đi qua **eBPF L3/L4 dataplane** mà không redirect vào Envoy L7; không đồng nghĩa policy hoàn toàn không được thực thi. Đối chiếu source identity, flow counters, node proxy scope và timestamp.

### Bài 4 — HTTP 403 ở source proxy thuộc tầng nào?

~~~text
Client TCP connected
Source proxy: downstream HTTP request received
Proxy log: authorization denied, response 403
Backend log: no matching request
~~~

**Đáp án:** request đến proxy, proxy đã xử lý **L7 authorization** trước khi forward. Không gọi đó là SYN timeout hay mất network packet. Kiểm policy principal/mTLS identity/JWT/route/headers, proxy-generated vs app-generated 403. Không tắt AuthorizationPolicy toàn namespace để thử.

### Bài 5 — Proxy route v2 không có healthy endpoint

~~~text
Direct PodIP (v1): HTTP 200
Direct PodIP (v2): HTTP 200
Service EndpointSlice: v1 and v2 addresses present
Source proxy HTTP route: checkout subset version=v3
Proxy: no healthy upstream in chosen cluster
~~~

**Đáp án:** endpoint list có v1/v2 không chứng minh proxy chọn chúng. Route chọn subset **v3** không có endpoint tương ứng; kiểm proxy route/cluster, label selectors/subset definitions, control-plane sync và request Host/SNI. Sửa đúng routing contract có approval, không sửa DNS hoặc app listener v1/v2 đang khỏe.

### Bài 6 — Hai proxy logs không có cùng TCP sequence

~~~text
Source sidecar downstream: TCP seq=71001
Source sidecar upstream:   TCP seq=280301
Waypoint downstream:       TCP seq=93321
Backend application:       request ID=mesh-diag-7
~~~

**Hỏi:** TCP seq khác nhau có là tampering/loss?

**Đáp án:** **không**. Full proxy mở các TCP connections độc lập với sequence spaces riêng; mỗi segment không thể ghép 1:1 across proxy. Dùng request ID/trace span, proxy downstream-upstream address mapping, timestamps, retry/attempt index và backend log.

### Bài 7 — App deadline, proxy retry và backend xử lý

~~~text
Client request deadline: 2 s
Proxy upstream attempt 1: connect timeout after 0.8 s
Proxy upstream attempt 2: response arrives after another 1.7 s
Client: DEADLINE_EXCEEDED at 2.0 s
Backend: eventually reports HTTP 200
~~~

**Đáp án:** timeline xấp xỉ tổng ≥2,5 s, vượt client deadline. Backend 200 có thể tới **sau khi client hủy**; không đủ nói toàn bộ lỗi là L3/L4 loss. Cần proxy per-attempt times, backend queue, retry policy/cancellation, connection pool và client deadline semantics. Không tự tăng retries đặc biệt với requests có side effects.

### Bài 8 — Hai cách nhìn 5-tuple qua node tunnel

~~~text
Inside Pod:
  10.40.1.10:51000 -> 10.40.2.21:8080 TCP

Physical NIC:
  nodeA:outer -> nodeB:tunnel, encrypted payload
~~~

**Hỏi:** vì sao BPF `tcp port 8080` ở NIC có thể không thấy request? Có thể kết luận HTTP bypass mesh không?

**Đáp án:** physical NIC có thể chỉ chứa **outer transport** mã hóa/encapsulate, không lộ inner TCP/HTTP port. Muốn chứng minh tunnel, dùng node agent telemetry và flow identity mapping, capture đúng điểm trước/sau encapsulation với quyền. Không thể kết luận bypass từ một filter inner sai điểm.

### Bài 9 — Proxy counters tăng nhưng app request có chắc vào đó?

~~~text
Request under test: one GET at 15:00:00
Proxy requests_total before: 11,200
Proxy requests_total after: 11,245
Other production requests during interval: unknown
~~~

**Đáp án:** delta \(11245-11200=45\) chứng minh proxy xử lý traffic trong cửa sổ, **không chỉ ra GET đang thử**. Cần scoped metrics phù hợp, access log/trace ID hoặc kiểm soát traffic nền. Không suy 45 packets đều thuộc một GET; metric có thể đếm L7 requests thay vì TCP packets.

### Bài 10 — Đề xuất thử nghiệm để phân biệt ba datapath

Bối cảnh: `frontend` gọi `checkout`, có source sidecar nhưng destination nằm trong ambient namespace, waypoint trên cluster tồn tại; request timeout. Người thực hành **chỉ có quyền đọc Pod/config/logs**, không được node root.

**Hãy đề xuất ít nhất 12 bước. Đáp án định hướng:**

1. Chốt timestamp, client request ID, FQDN, actual IP:port, TLS/gRPC/HTTP version và source Pod UID.
2. Đọc source Pod spec, sidecar presence/restartCount, source service account.
3. Đọc destination Pod/UID/node, containers, readiness và service account.
4. Đọc namespace/Pod enrollment labels và annotations, nhưng ghi đây chỉ là intent.
5. Kiểm Service/EndpointSlice và actual backend selected, tránh nhầm replica.
6. Đọc app logs/health ở cả hai đầu, TCP/UDP listener nếu có quyền exec.
7. Đọc source proxy control-plane sync và effective listeners/routes/clusters (nếu phù hợp version).
8. Kiểm source proxy downstream + upstream log có request ID.
9. Đọc node tunnel flow metrics/logs được platform owner cung cấp, không tự nâng quyền.
10. Kiểm waypoint selection/enrollment effective cho destination Service và policy scope.
11. Nếu waypoint được chọn, đối chiếu waypoint L7 access log/request ID và upstream host.
12. Ghép backend HTTP/gRPC trace ID với proxy attempt/route.
13. Tách policy deny, mTLS handshake failure, L7 route miss, backend timeout.
14. Ghi những điểm không thấy **kèm logging/sampling/permission limitations**.
15. Đưa H1/H2 có thể bác bỏ và đề xuất một phép kiểm tiếp theo ít xâm lấn.
16. Chỉ đề xuất thay đổi có owner/approval/rollback sau khi đủ chứng cứ.

### 18.1. Cách chấm kết quả thực hành

Một bài trả lời tốt **không chỉ đoán đúng tên proxy**, mà phải chứng minh được:

- **Source/destination/time/protocol** rõ ràng;
- Đường mà mỗi mắt xích quan sát được và mức độ tin cậy;
- Phân biệt config intent với actual flow;
- Phân biệt HTTP L7 proxy với node tunnel L4 và CNI policy;
- Không đồng nhất “no log” với “bypass”;
- Bước kiểm chứng tiếp theo có thể bác bỏ giả thuyết;
- Tác động/giới hạn bảo mật được nêu rõ.


## 19. Playbook điều tra một flow từ client đến backend

~~~mermaid
flowchart TD
    A["User báo timeout / TLS / 403 / 503"] --> B["Ghi source Pod, destination, request ID, time, protocol"]
    B --> C["Kiểm app logs, DNS, Service endpoint, actual socket"]
    C --> D["Kiểm source/dest enrollment và data-plane mode"]
    D --> E{"Source có sidecar thực tế?"}
    E -->|Có| F["Sidecar listeners/config + flow logs/metrics"]
    E -->|Không| G["CNI eBPF / node tunnel / shared proxy enrollment"]
    F --> H{"Flow được proxy hoặc CNI thấy?"}
    G --> H
    H -->|Không có record và coverage kém| I["Kiểm quyền, logging, sampling, wrong Pod/path"]
    H -->|Có downstream hoặc tunnel| J["Kiểm mTLS identity, route/cluster/policy"]
    I --> K["Thu thêm evidence tại ranh giới chính xác"]
    J --> L{"Có waypoint L7 được áp cho flow?"}
    L -->|Có| M["WayPoint HTTP request + upstream host"]
    L -->|Không| N["Ghi L4 tunnel/direct path và lý do bypass L7"]
    M --> O["Destination inbound proxy và backend logs"]
    N --> O
    K --> O
    O --> P["Xác định chặng fail đầu tiên, H1/H2 và kiểm đối chứng"]
    P --> Q["Targeted change có approval, canary, rollback, retest"]
~~~

### Bước 1 — Khóa đúng request, không điều tra “cả mesh”

Ghi source workload Pod/UID/node/IP/namespace/service account; destination FQDN/Service/PodIP, port, protocol và HTTP Host/SNI; request ID/trace ID, UTC time và lỗi cụ thể. Với Service có nhiều replicas, xác định **actual upstream Pod** nếu proxy logs cung cấp, không chọn một Pod tùy ý.

Một câu “API timeout” không cho biết flow bị chặn ở DNS, TCP connect, mTLS, L7 route, proxy retry hay backend queue; ghi **phép đo và lỗi nguyên văn** trước.

### Bước 2 — Xác minh app và Service không phải vấn đề trước mesh

Thu app logs, process/socket listener, readiness, Pod/EndpointSlice status và DNS A/AAAA. Nếu app không listen đúng PodIP:port hoặc lỗi application TLS certificate độc lập, đừng bắt đầu bằng sửa proxy. Nếu app truy cập trực tiếp PodIP được còn qua mesh path fail, tập trung ở interception/policy.

**Direct bypass test không luôn được phép**: với STRICT mTLS hoặc mesh identity-based policy, direct PodIP plain TCP có thể bị từ chối đúng thiết kế. Cần dùng **approved source identity/client mode** để so công bằng.

### Bước 3 — Phân loại sidecar, node-level L7, node tunnel và waypoint

Đọc Pod containers và creation time, namespace labels, node/CNI mode, DaemonSet proxy/agent trong phạm vi có quyền, effective routing/authorization policy và relevant Gateway/waypoint resources. **Labels chỉ là ý định; effective enrollment/redirect mới là data-path evidence.**

Ghi câu trả lời theo mỗi chiều:

~~~text
Source outbound:
  sidecar?      yes/no/unknown
  node proxy?   yes/no/unknown
  node tunnel?  yes/no/unknown
Destination inbound:
  sidecar?      yes/no/unknown
  waypoint?     yes/no/unknown
  CNI policy?   yes/no/unknown
Other:
  egress gateway? TLS termination? external LB?
~~~

Có thể có **nhiều “yes”** cùng lúc. Không biến mô hình thành lựa chọn độc quyền khi flow qua egress gateway + node tunnel + waypoint.

### Bước 4 — Chứng minh interception ở nguồn

Đối chiếu:

1. App socket/connection attempt (tuple/remote IP/time).
2. Redirect rule hoặc CNI verdict áp cho **source identity + port/protocol**.
3. Sidecar/node proxy/tunnel **downstream receive record** hoặc per-flow metric.
4. Lỗi trước/đúng chặng interception (drop/denial, no route, refused, TLS failure).

Nếu có rule nhưng không thấy downstream, kiểm rule match thực, proxy listener health, alternate route/IPv6/UDP, logging coverage và stale Pod/node identity. Đừng restart proxy trước khi có nguyên nhân.

### Bước 5 — Kiểm policy/identity ở L4 trước L7

Khi traffic qua tunnel/mTLS, xem peer identity, certificate validation, trust domain, time drift và mesh authorization. Khi CNI đã drop, L7 log trống có thể hợp lý. Khi TLS handshake fail, không thể chờ HTTP request log đầy đủ ở waypoint. Chỉ khi request đến L7 proxy mới phân tích route, headers, JWT, HTTP code, upstream cluster.

### Bước 6 — Waypoint không phải chặng mặc định

Đọc effective waypoint enrollment cho đích phù hợp, protocol/port, source identity và route config. Nếu chỉ L4 tunnel được áp, **thiếu HTTP access log waypoint có thể là bình thường**. Nếu waypoint được chọn, đối chiếu request ID tại waypoint và upstream host; nếu không có, kiểm redirect/wiring/log sampling và policy.

### Bước 7 — Kiểm backend và đường phản hồi

Tại backend, xem listener, TLS/application protocol, HTTP response, request ID và time. Một proxy có thể nhận 503 từ backend rồi retry, hoặc backend trả 200 sau khi client hủy. Ghép downstream/outbound connections, retry index, backend Pod UID và response sent. Không lấy “backend 200” làm bằng chứng client nhận 200.

### Bước 8 — Phép đo đối chứng và thay đổi tối thiểu

Chọn H1/H2, định nghĩa dấu hiệu bác bỏ, giữ source/client/transport/Host/SNI tương đương. Sử dụng capture/log/metrics **ít nhất đủ** để phân biệt. Chỉ thay policy, proxy config, app bind, Service routing hoặc mTLS issuance khi có owner, approval và rollback. Sau đó đo cùng request type, sample count, error/timeout rate, latency và **nhiều replicas/nodes** nếu lỗi không đều.

## 20. Bộ lệnh read-only gợi ý theo từng loại bằng chứng

### 20.1. Cố định Kubernetes context và Pod identity

~~~bash
# Read-only; thông tin môi trường hiển thị có thể nhạy cảm
kubectl config current-context
kubectl get namespace shop --show-labels
kubectl get pod -n shop frontend-abc123 --show-labels -o wide
kubectl get pod -n shop checkout-abc123 --show-labels -o wide

kubectl get pod -n shop frontend-abc123 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.spec.serviceAccountName}{"\n"}{.spec.containers[*].name}{"\n"}'
~~~

`kubectl config current-context` cho biết CLI đang nói chuyện với cluster nào, tránh thu nhầm production/staging. Nó không kiểm hết thông tin credential/authorization. Không dump kubeconfig, tokens hoặc Secrets vào báo cáo.

### 20.2. App and sidecar logs đúng cửa sổ

~~~bash
kubectl logs -n shop frontend-abc123 -c app \
  --since=15m --tail=150 --timestamps

# Chỉ nếu Pod có container tên istio-proxy
kubectl logs -n shop frontend-abc123 -c istio-proxy \
  --since=15m --tail=150 --timestamps

kubectl logs -n shop checkout-abc123 -c app \
  --since=15m --tail=150 --timestamps
~~~

Một số proxies không bật access log stdout; log rỗng không chứng minh request bypass. Nếu ứng dụng dùng auto-generated IDs khác proxy, phải hiểu header/tracing propagation. Giữ raw timestamps và logs ở nơi an toàn, che dữ liệu nhạy cảm khi chia sẻ.

### 20.3. Service discovery và replica targets

~~~bash
kubectl get service -n shop checkout -o wide
kubectl describe service -n shop checkout
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl get pods -n shop -l app=checkout --show-labels -o wide
~~~

Xem **tất cả EndpointSlices**, readiness/terminating conditions, ports, node affinity/traffic policy và actual Pod UID. Mesh route có thể chọn subset không tương ứng tất cả endpoints, vì vậy so với **proxy config** trước khi nói Service discovery khỏe.

### 20.4. Istio/Envoy-specific config khi đúng sản phẩm

~~~bash
# Chỉ đọc, cần công cụ istioctl hợp version và quyền tương ứng
istioctl proxy-status
istioctl proxy-config listeners frontend-abc123 -n shop
istioctl proxy-config routes frontend-abc123 -n shop
istioctl proxy-config clusters frontend-abc123 -n shop

# Chỉ khi mesh cluster thực tế có các CRDs này
kubectl get virtualservice -n shop
kubectl get destinationrule -n shop
kubectl get authorizationpolicy -n shop
~~~

**Không chạy các lệnh Istio như lệnh chung cho Cilium/Linkerd hoặc mọi ambient mode.** Istio CLI có thể không truy vấn được mọi node-level components bằng `proxy-config` theo cùng cú pháp sidecar. Với waypoint/ztunnel, dùng **tooling chuyên biệt đúng phiên bản đã được platform team chấp nhận**, xác minh enrollment và flow telemetry.

Proxy config lớn có thể chứa nội bộ endpoints, policy names, certificate references; lưu theo quyền và tối thiểu hóa dữ liệu cần chia sẻ.

### 20.5. Quan sát policy mà không thay đổi policy

~~~bash
kubectl get networkpolicy -n shop
kubectl describe networkpolicy -n shop
kubectl get namespace shop --show-labels
kubectl get pods -n shop --show-labels
~~~

Kubernetes NetworkPolicy áp theo namespace/Pod labels và CNI enforcement; mesh AuthorizationPolicy áp theo workload/mTLS identity/route/policy model của vendor. Một allow rule ở cấp L3/L4 **không đảm bảo** L7 authorized, và ngược lại. Nếu CNI policy verdict không truy cập được, ghi blocker và nhờ đội platform cung cấp **flow-specific** records.

### 20.6. Socket và thời gian trong đúng source app

~~~bash
# Nếu app container có ss/curl; không cài tool nếu image tối giản
kubectl exec -n shop frontend-abc123 -c app -- ss -ntoi
kubectl exec -n shop frontend-abc123 -c app -- \
  curl -sS --connect-timeout 2 --max-time 8 \
  -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://checkout.shop.svc/healthz
~~~

Nếu container không có shell/tool, dùng approved ephemeral/debug container, application traces hoặc một diagnostic source có **equivalent identity/policy**, ghi những khác biệt còn tồn tại. `kubectl exec Forbidden` là **RBAC hạn chế**, không phải network unreachable.

### 20.7. Lệnh có thể thay trạng thái, không chạy trong bước read-only

Những thao tác cần **change approval riêng**, không phải công cụ tìm bằng chứng ban đầu:

~~~text
kubectl rollout restart deployment/...
kubectl delete pod ...
kubectl label namespace ... istio-injection=...
kubectl annotate pod ... sidecar...
kubectl patch authorizationpolicy ...
kubectl delete networkpolicy ...
kubectl debug ... --privileged
iptables -t nat -F
nft flush ruleset
conntrack -F
systemctl restart ...
~~~

Danh sách chỉ để **nhận diện lệnh nguy hiểm**, không phải hướng dẫn chạy. Restart, đổi labels, xóa policy, flush NAT/conntrack hoặc sửa mesh revision có thể ảnh hưởng toàn site, xóa dấu vết và tạo downtime. Không thực thi nếu chưa có owner, phạm vi, approval, canary và rollback.

## 21. Capture quality, đồng hồ và giới hạn của phép đo

### 21.1. Clock lệch khiến ghép sai thứ tự

Logs source App, node proxy, waypoint và backend có timestamp từ **nhiều máy**. Nếu clocks lệch 50 ms, không được suy packet đi “ngược thời gian” khi log waypoint xuất hiện trước source. Giữ UTC/timezone, time synchronization quality, known offset và request ID; với chẩn đoán latency 1 chiều đòi hai clocks có quan hệ phù hợp cùng timestamping semantics.

### 21.2. Snapshot ở thời điểm rollout có thể tự mâu thuẫn

~~~text
14:00 Pod A v1 running, Envoy cluster sends to A
14:01 Pod A terminating, Pod B v2 ready
14:02 EndpointSlice points to B
14:03 Client still uses HTTP/2 connection to A
~~~

Một config snapshot lúc 14:02 không tự là trạng thái khi request dùng **connection đã mở từ 14:00**. Proxy clusters/routes có thể update, nhưng long-lived streams, connection draining và retry vẫn tồn tại. Ghi control-plane config version, Pod UID, connection age và request timestamps.

### 21.3. Capture từ virtual interfaces có thể ghi trùng

Packet qua Pod lo/veth/bridge/tunnel được nhìn ở nhiều capture hooks. `tcpdump -i any` hoặc multi-interface capture có thể ghi **một packet logic nhiều lần**. Ngược lại sidecar full proxy mở **kết nối mới thật**, cũng tạo nhiều streams cho một request. Phải phân biệt:
- Duplicate observation của **cùng packet**;
- Retransmission thật của một TCP segment;
- New upstream TCP packet do proxy tạo;
- Retry HTTP request do L7 proxy tạo;
- Inner và outer packets của tunnel.

Các loại này có nguyên nhân/metric khác nhau. Không dùng tổng frame count làm số lượng user requests.

### 21.4. Encrypted network không làm mất khả năng chẩn đoán

TLS/mTLS/HBONE che HTTP body/headers trong underlay capture. Có thể chẩn đoán bằng **flow metadata có quyền, proxy request IDs, upstream cluster/host, TLS handshake error counters, backend traces**. Không xuất private keys hoặc hạ mTLS để giải mã payload; nếu cần deep packet inspection phải theo quy trình security và data privacy của tổ chức.

### 21.5. “Không thấy gì” phải có phạm vi quan sát

Báo một negative observation như sau:

~~~text
No waypoint HTTP access log entry matching request ID mesh-42
Window: 10:00:00-10:00:30 UTC
Waypoint instance(s) checked: specified proxy Pods and replicas
Logging: enabled? sampling configured? retention?
Request ID propagation: confirmed/unknown
Protocol: HTTP2/gRPC or TCP opaque?
Effective waypoint enrollment: verified/unknown
CNI/node tunnel flow for same request: verified/unknown
Conclusion: not yet evidence of total mesh bypass
~~~

Đây là báo cáo tốt hơn câu “waypoint không thấy gì nên request đi direct”. Negative proof cần biết **đã nhìn đúng nơi, đúng thời điểm và log thực sự phải được tạo**.

### 21.6. Bảo mật và hiệu năng khi thu log/capture

- Giới hạn thời gian, destination và filter, đặt cap kích thước/snaplen và kiểm capture drops.
- Không bật Envoy debug log/trace sampling cao trên production không có approval; có thể làm tăng CPU, disk, cardinality metrics.
- Không mở Envoy admin API ra external interface hay bỏ mTLS để lấy một phép đo thuận tiện.
- Không lưu tokens, bearer headers, mTLS cert private keys hoặc HTTP body chứa PII vào ticket.
- Bản gốc được lưu theo retention/quyền; bản chia sẻ được che, giữ request ID và timestamps đủ ghép.
- Nếu sự cố có dấu hiệu security breach, chuyển đội security/forensics và tránh restart/flush xóa volatile evidence.


## 22. Những kiểu lỗi cần báo đúng nơi sở hữu thành phần

### 22.1. Chia owner theo ranh giới, không theo cảm giác

| Ranh giới lỗi có chứng cứ | Nhóm/đầu mối nên phối hợp | Thứ cần cung cấp |
| --- | --- | --- |
| Application chưa tạo socket, app 5xx | Workload/application owner | Pod UID, app logs, listener, request ID |
| DNS/Service discovery sai | DNS/platform + workload owner | Source resolver config, DNS answer, Service/EndpointSlice, timestamps |
| CNI L3/L4 policy drop | Kubernetes networking/CNI owner | Flow identity, source/destination IP, port, verdict, policy reference |
| Sidecar capture/redirect mismatch | Mesh platform + app owner | Pod revision, proxy presence, redirect config, app socket, proxy downstream |
| Node L7 proxy không nhận flow | CNI/mesh node proxy owner | Node identity, L7 policy match, redirect verdict, proxy listener/metrics |
| Node tunnel mTLS failure | Mesh identity/tunnel owner | Workload principals, tunnel peers, cert validity, error counts |
| Waypoint route/authorization deny | Mesh policy/waypoint owner | Effective enrollment, Host/route, request ID, auth decision |
| Envoy cluster no healthy upstream | Mesh service discovery + backend owner | Route subset, cluster health, endpoint and readiness |
| Egress gateway fails upstream TLS | Egress/network security owner | Gateway downstream/upstream times, TLS peer, route/policy |
| HTTP request timeout despite proxy forward | Backend/application + mesh owner | Per-attempt trace, backend queue, pool, retry/deadline |
| TLS/mTLS trust domain mismatch | Identity/cert management owner | Certificate issuer/SAN/trust context, control-plane logs |
| Cross-node underlay loss/MTU issue | Node/CNI/underlay owner | Directional capture, tunnel mapping, ICMP PTB, interface counters |

Một incident có thể phải phối hợp nhiều nhóm. **Owner phù hợp là nhóm có quyền quan sát/thay đổi ranh giới đã xác minh**, không tự gửi mọi incident có chữ “503” cho đội Service mesh hoặc mọi timeout cho đội DNS.

### 22.2. Chỉ đề xuất change khi đã biết tiêu chí dừng và rollback

Ví dụ nếu route lỗi chọn subset `v3` chưa có endpoint, kế hoạch thay đổi không chỉ là “sửa VirtualService”. Phải chỉ rõ:
- Route/match nào với Host/SNI/source identity;
- EndpointSlice và Envoy cluster trước thay đổi;
- Kết quả dự kiến sau: proxy upstream cluster có healthy endpoints, requests thành công;
- Phạm vi canary và cách revert;
- Điều kiện abort nếu 5xx/latency tăng hoặc identity/policy bị nới quá rộng.

Nếu đang điều tra proxy mất log, chưa đủ căn cứ restart mọi sidecars và node tunnels, bởi hành động đó có thể làm **đứt kết nối HTTP/2/gRPC dài hạn** và mất volatile counters.

### 22.3. Chỉ tiêu đánh giá trước/sau

Một phép retest tốt dùng cùng source workload identity, destination, route/Host/SNI, protocol và tải. Báo ít nhất:

~~~text
Before:
  eligible requests N=1000, success 980, timeout 15, HTTP 503=5
  p50/p95/p99 latency, protocol and sample window
  source proxy attempts/retries, gateway and backend errors

After:
  same source/path/protocol and comparable workload
  N=1000, success ..., timeout ..., 503 ..., latency ...
  per-replica/node distribution and long-lived connection behavior

Change:
  exact object/revision, time, owner, approval, rollback
~~~

Những số trước chỉ là ví dụ, **không phải SLO**. P99 từ ít mẫu hoặc metrics tổng hợp nhiều routes có thể che lỗi hiếm của một source identity. Một lần `curl` HTTP 200 sau restart chưa đủ nói đã giải quyết tận gốc.

## 23. Hai mươi lăm ngộ nhận khiến chẩn đoán sai datapath

| Ngộ nhận | Cách hiểu và phép đo đúng |
| --- | --- |
| “Pod không có sidecar nghĩa bypass mesh.” | Có thể node tunnel/waypoint/shared proxy |
| “Pod có sidecar thì tất cả traffic qua sidecar.” | Có exclude, protocol, direction, hostNetwork, redirect scope |
| “Namespace đã label inject tức Pod cũ đã được inject.” | Xem containers Pod và creation time |
| “Node có Envoy nghĩa HTTP của mọi Pod qua Envoy.” | Kiểm flow-specific eBPF redirect và downstream telemetry |
| “eBPF FORWARDED nghĩa Envoy xử lý HTTP.” | L3/L4 forwarding không đồng nghĩa L7 interception |
| “WayPoint không log tức không có mesh mTLS.” | L4 node tunnel có thể hoạt động không cần waypoint |
| “Có waypoint resource nghĩa mọi requests dùng waypoint.” | Kiểm effective enrollment/service/port/protocol |
| “mTLS enabled nghĩa mọi flow được mã hóa.” | Xem effective policy, peer handshake và flow scope |
| “TCP ESTABLISHED nghĩa mTLS HTTP request được phép.” | TLS/identity/authz/route/application độc lập |
| “HTTP 403 nghĩa firewall chặn trước proxy.” | Có thể proxy/app L7 authorization |
| “HTTP 503 luôn do Service Kubernetes không có endpoint.” | Proxy subset/cluster/backend/app cũng có thể trả |
| “No healthy upstream nghĩa backend process chết.” | Có thể subset/config/discovery mismatch |
| “Một access log thiếu request nghĩa proxy drop.” | Log disabled/sampled, wrong proxy/Pod, bypass hoặc prior-stage failure |
| “Proxy request counter tăng nghĩa đúng request ấy được xử lý.” | Traffic nền và counter scope có thể trộn |
| “Server nhận request nghĩa mọi proxies đều tham gia.” | Backend có thể nhận direct hoặc alternate path |
| “TCP seq không khớp ở hai proxy nghĩa packet tampering.” | Full proxy mở connection với sequence space mới |
| “Cùng request ID nghĩa chỉ có một upstream attempt.” | Retries/hedging/fan-out có thể có nhiều attempts |
| “Proxy upstream 200 nghĩa client đã nhận 200.” | Downstream cancel/reset/timeout/return path |
| “Vắng TCP port inner trên physical NIC nghĩa packet mất.” | Tunnel encapsulation/encryption che inner headers |
| “`tcpdump -i any` nhìn mọi traffic node.” | Chỉ current network namespace/hook, có duplicate |
| “Ping tốt thì gRPC qua mesh chắc chắn tốt.” | ICMP có đường/policy khác TCP mTLS/HTTP2 |
| “HTTP2/TCP tốt nghĩa HTTP3/QUIC cũng tốt.” | UDP/443 có policy/NAT/MTU/mesh path khác |
| “Proxy-status synced chứng minh request đã qua proxy.” | Chỉ trạng thái config/control plane |
| “Port-forward thành công xác minh mesh policy.” | Port-forward có alternate path và source identity |
| “Restart mesh components là phép thử không rủi ro.” | Thay pools/config, cắt streams, mất evidence |

**Tóm ý:** phải tách **component presence**, **effective config**, **actual interception**, **per-flow proxy/tunnel forwarding** và **backend outcome**. Đó là năm mức bằng chứng khác nhau.

## 24. Mẫu phiếu điều tra để bàn giao

~~~text
INCIDENT ID / severity / owner / time window + timezone:
Cluster/context, Kubernetes version, mesh vendor/mode/revision:
Source Pod name/UID/namespace/node/IP/labels/service account:
Destination FQDN/Service/Pod UID/node/IP/port/protocol:
HTTP method, path, Host/SNI, ALPN/HTTP version, TLS mode:
Application request ID, trace ID, actual remote 5-tuple:
User symptom exact: DNS/TCP timeout, reset, TLS alert, 4xx/5xx:
Application logs and socket evidence at source/destination:
Kubernetes Service/EndpointSlice ports and readiness:
Source sidecar presence, image/revision, proxy readiness:
Destination sidecar presence, image/revision, proxy readiness:
Node proxy L7 mode, CNI redirect policies and flow verdict:
Node tunnel/ztunnel enrollment, peers, L4 mTLS status:
Waypoint configured/effective? target and route selection:
Egress/Ingress gateway path, if any:
Effective mesh authorization, identities, trusted principals:
Source proxy downstream listener/access log/request ID:
Source proxy upstream cluster/host/attempts/TLS/error:
CNI hook before/after redirect evidence:
Node proxy downstream/upstream evidence, if used:
Tunnel flow/peer counters and encrypted outer path:
Waypoint downstream/upstream HTTP record, if used:
Destination proxy inbound/app connection evidence:
Backend HTTP/gRPC status and request trace:
Packet capture points, timestamps, snaplen, filters, drops:
Original/translated/outer tuples, tunnel mapping and retries:
DNS resolution, route, TCP RTT/retransmission, TLS errors:
Clock synchronization quality across participating nodes:
Capture/log/metric coverage, disabled logging/sampling:
Last confirmed successful boundary and first suspected failure:
Hypothesis H1, supporting records and test that can falsify:
Hypothesis H2, supporting records and test that can falsify:
Verified conclusions vs uncertain or unavailable evidence:
Action proposal, approval, impacted identities and services:
Canary/rollback, before-after per-flow/per-node metrics:
Evidence paths, redaction, access controls and retention:
~~~

### 24.1. Ví dụ kết luận có thể kiểm chứng

> “Flow HTTP/2 từ `frontend-abc123` đến `checkout.shop.svc:8080` lúc 10:24 UTC xuất hiện trong source sidecar downstream log với request ID `mesh-42`. Proxy upstream connect tới cluster `checkout-v2` thất bại với no healthy endpoints; proxy trả 503, backend không ghi request cùng ID. EndpointSlice và selected subset cho thấy version v2 hiện không có endpoint Ready. Bằng chứng khoanh lỗi **tại proxy upstream discovery/route subset**, không phải DNS source hay TCP socket app. Cần kiểm cấu hình subset và rollout v2, canary thay đổi có phê duyệt, đo lại cùng source/route.”

Điểm đáng giá của báo cáo là **vị trí, hướng, request ID, tầng và phép đo**, không phải việc liệt kê nhiều công cụ đã chạy.

### 24.2. Ví dụ khi chưa đủ bằng chứng

> “Source app ghi nhận timeout; Node proxy Envoy được triển khai nhưng không có access log match trong 30 giây kiểm tra. Hiện chưa xác minh logging enabled/sampling và CNI L7 redirect policy cho source identity. Vì vậy **chưa thể phân loại flow là bypass proxy, bị drop trước proxy hay proxy không log**. Đề nghị đội platform cung cấp CNI redirect verdict và node proxy downstream metrics theo tuple/time. Chưa thực hiện thay đổi cấu hình.”

Báo cáo **giới hạn một cách rõ ràng** tốt hơn một root cause không có evidence.

## 25. Tổng kết: chứng minh flow, không đoán theo tên proxy

- **Sidecar, node-level proxy, node tunnel và waypoint là các kiến trúc data plane khác nhau.** Một cluster có thể có nhiều kiểu path tùy workload, chiều, port và protocol.
- **Không có sidecar không nghĩa không có mesh.** Node tunnel có thể bảo vệ L4 mTLS mà không có waypoint L7. Shared node Envoy có thể chỉ nhận flows match L7 redirect policy.
- **Có proxy không chứng minh mọi traffic qua proxy.** Pod labels/control-plane sync/proxy readiness là dấu hiệu cấu hình; phải có flow-specific interception và downstream/upstream evidence.
- **Báo chính xác từng chặng:** source outbound, node CNI, node L4 tunnel, waypoint L7, destination inbound, app, egress/ingress gateway. “Bypass mesh” là kết luận quá rộng nếu chỉ kiểm thiếu waypoint log.
- **Ghép request ID/trace với tuple/time và proxy attempts.** Full proxy tạo upstream TCP mới; retry HTTP có thể tạo nhiều attempts; đừng dựa chỉ vào TCP sequence hoặc một proxy counter.
- **Tách DNS/IP/routing, TCP/UDP, mTLS identity, L7 authorization, route/cluster và backend.** Timeout, 403 và 503 có thể do các ranh giới rất khác nhau.
- **Capture đúng điểm và biết giới hạn:** tunnel che inner packets; eBPF redirect có thể xảy ra trước capture hook; no log/no packet chỉ có giá trị khi coverage được xác nhận.
- **Giữ source identity, Host/SNI, port/protocol và timing tương đương** khi đối chứng. Plain PodIP test có thể bị mesh mTLS từ chối đúng chính sách.
- **Không restart sidecar/ztunnel/waypoint hoặc xóa policy khi chưa có evidence và change approval.** Bảo toàn logs, telemetry, request IDs, cấu hình thực và có rollback.
- **Kết luận phải có mức tin cậy:** đã xác minh, có khả năng, hoặc chưa đủ dữ liệu; nói rõ nơi cần đo tiếp nếu vắng bằng chứng.

**Nguyên tắc cuối:** trước câu “request này có đi qua service mesh không?”, hãy hỏi **“flow nào, từ Pod/identity nào, đến IP:port/protocol nào, interception xảy ra ở hook nào, proxy/tunnel/waypoint nào thực sự nhận và chuyển tiếp, và backend có nhận đúng request ID ấy không?”**. Trả lời được chuỗi đó mới quyết định sửa đúng thành phần; nếu chưa, tiếp tục đo và đối chứng thay vì đổi mesh theo phỏng đoán.
