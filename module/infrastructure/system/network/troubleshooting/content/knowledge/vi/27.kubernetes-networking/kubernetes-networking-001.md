# Vẽ đường từ Pod nguồn qua Service đến Pod đích

## Mục tiêu học tập

Trong chương **Kubernetes** của mô-đun **NETWORK_TROUBLESHOOTING**, một tình huống thường gặp là Pod `web` gọi `http://api:8080` thì timeout, nhưng Pod `api` vẫn ở trạng thái `Running`. Nếu chỉ nhìn Service có `ClusterIP` rồi kết luận “mạng vẫn hoạt động”, hoặc chỉ nhìn PodIP rồi quy lỗi cho CNI, người điều tra đã bỏ qua câu hỏi: **gói tin xuất phát ở đâu, được chuyển tới endpoint nào, đi qua node nào và thật sự đến socket nào?**

Bài học hướng dẫn **vẽ đường từ Pod nguồn qua Service đến Pod đích** bằng chuỗi **DNS → Service ClusterIP:port → endpoint selection → PodIP:targetPort → application → reply**, kèm cách xác minh bằng `kubectl`, logs, counters, TCP probes và packet capture có giới hạn. Mục tiêu là khoanh vùng lỗi theo bằng chứng, không thay đổi Kubernetes, DNS, CNI hay NetworkPolicy theo phỏng đoán.

Sau bài học, bạn có thể:

1. Vẽ và chú thích **Pod nguồn, namespace, source PodIP, Service name/ClusterIP/port, EndpointSlice, selected PodIP:targetPort, source/destination node và reply path**.
2. Phân biệt **control plane** (Service, selector, EndpointSlice, API Server, controller, agent) và **data plane** (gói tin, forwarding, translation và routing).
3. Đọc chính xác `port`, `targetPort` (tên/số), `selector`, labels, readiness và EndpointSlice conditions.
4. Giải thích mô hình phổ biến **Service VIP được ánh xạ tới backend PodIP:targetPort**, nhưng biết kube-proxy/CNI eBPF có thể triển khai khác nhau.
5. Phân biệt đường **cùng node**, **khác node**, overlay/native routing và hairpin.
6. Diễn giải chiều trả lời và các trường hợp conntrack/DNAT/SNAT/sidecar mà không coi một NAT mode là phổ quát.
7. Dùng `kubectl get/describe/logs/exec` đúng namespace để kiểm tra từng chặng, ưu tiên các thao tác ít tác động.
8. Phân biệt **DNS NXDOMAIN, không có ready endpoint, port mismatch, NetworkPolicy, TCP refused/timeout, TLS hoặc HTTP/gRPC**.
9. Lập biên bản có UTC, flow tuple, vị trí capture, điều đã chứng minh và giả thuyết còn cần kiểm chứng.

> **Nguyên tắc:** `Service ClusterIP` là **địa chỉ đích dịch vụ logic**, không phải luôn là IP gắn vào interface hay một process đang lắng nghe trên node. `Pod Running` không đồng nghĩa Pod **Ready** hoặc backend app đang nghe đúng port.

## 1. Sơ đồ tổng thể: đường điều khiển và đường gói tin

Giả sử trong namespace `shop` có Pod nguồn `web-7a`, Service `api`, hai Pods đích `api-a` và `api-b`.

~~~text
             CONTROL PLANE: metadata, không chở HTTP packets
  Kubernetes API / Service controller / EndpointSlice controller
                          |
               Service api, selector app=api
                          |
          EndpointSlices chứa api-a và api-b
                          |
               kube-proxy hoặc CNI agent
                          |
                     lập dataplane

              DATA PLANE: đường của kết nối TCP
 +-------------------+          +---------------------+
 | Pod web-7a        |          | Service api         |
 | IP 10.244.1.12    |          | ClusterIP           |
 | namespace shop    |          | 10.96.20.50:8080    |
 +-------------------+          +---------------------+
          |                                |
          | DNS tra api.shop.svc...        |
          | TCP đến VIP:8080               |
          +------------------------------->|
                                           | endpoint selection
                                           v
                               +-------------------------+
                               | Pod api-a               |
                               | 10.244.2.21:9090        |
                               | app nhận TCP trên :9090 |
                               +-------------------------+
~~~

Đường đi **logic** có các bước:

1. Pod `web-7a` cần kết nối `api.shop.svc.cluster.local:8080`.
2. Cluster DNS thường trả **ClusterIP** của Service, ví dụ `10.96.20.50`.
3. TCP socket ở Pod nguồn khởi tạo kết nối tới **ClusterIP:Service port**.
4. Dataplane đã được lập trình từ thông tin Service/EndpointSlice chọn backend, ví dụ `10.244.2.21:9090`.
5. Packet được định tuyến qua CNI đến Pod đích, cùng node hoặc qua đường giữa nodes.
6. Process trong Pod đích phải thực sự listen tại địa chỉ/port phù hợp.
7. Response quay về client theo route và trạng thái NAT/flow tương ứng, sao cho kết nối vẫn hợp lệ.

Các IP `10.244.1.12`, `10.244.2.21`, `10.96.20.50` chỉ là **ví dụ minh họa**, không phải CIDR cố định của Kubernetes.

### 1.1. Control plane không phải một hop nhận packet

**Service object** mô tả IP/ports/selector. **EndpointSlice** mô tả addresses/conditions/ports của các endpoints. **Controller** cập nhật EndpointSlices từ Pod readiness/labels khi Service dùng selector. **Dataplane agent** lập trình forwarding. Các request HTTP **không đi qua API Server hoặc EndpointSlice object** trong mô hình ClusterIP thông thường.

### 1.2. Quy ước nên ghi trên mỗi sơ đồ

| Thành phần | Bằng chứng cần ghi |
| --- | --- |
| Pod nguồn | Namespace, Pod name, PodIP, node |
| DNS | Tên hỏi, bản ghi trả về, family A/AAAA |
| Service | `type`, ClusterIP, `port`, protocol |
| Backend list | Tất cả EndpointSlices, endpoint address, port, conditions |
| Endpoint được chọn | PodIP:targetPort và cơ sở xác định nó |
| Dataplane | kube-proxy mode hoặc CNI/eBPF implementation |
| Node path | Same-node, cross-node, overlay/native routing |
| Reply | Source/dest, NAT/conntrack nếu có, source IP phía backend thấy |
| Ứng dụng | Listener, TLS/HTTP/gRPC logs/request ID |

**Phân biệt một mũi tên logic với packet đã được quan sát thật.** Nếu chưa có packet trace/flow log, ghi “giả định theo cấu hình”, không ghi “đã đi qua Node B” như một sự kiện.

## 2. Các đối tượng: Pod, Service và EndpointSlice

### 2.1. Pod và network namespace

Các containers thông thường trong **cùng Pod** chia sẻ network namespace và PodIP; chúng có thể gọi nhau qua `localhost:port` nếu có listener. **Hai Pods khác nhau** thường có network namespaces khác nhau nên `127.0.0.1` trong Pod nguồn không trỏ tới Pod đích.

Kubernetes **namespace** như `shop` là phạm vi tổ chức tên/tài nguyên, khác **Linux network namespace** của Pod. Hai Pods khác Kubernetes namespaces có thể trao đổi gói theo network/policy, không tự bị firewall cách ly chỉ vì khác namespace.

### 2.2. Service

Một Service `ClusterIP` điển hình gồm:

- `metadata.name` và `metadata.namespace`.
- `spec.type: ClusterIP`.
- `spec.clusterIP` / `spec.clusterIPs` cho VIP theo family.
- `spec.ports[].port`: **Service port** mà client dùng.
- `spec.ports[].targetPort`: **backend port** dạng số hoặc tên.
- `spec.ports[].protocol`: TCP/UDP/SCTP tùy cấu hình.
- `spec.selector`: labels chọn Pods khi Service dùng selector.

Service **không tự khởi chạy HTTP server**, không tự chứng minh có endpoints và không bảo đảm process phía backend khỏe.

### 2.3. EndpointSlice

EndpointSlice là cấu trúc metadata mang **các địa chỉ endpoint backend, ports/protocol, addressType, readiness/serving/terminating conditions và nodeName/topology hints khi có**. Nó thường có label `kubernetes.io/service-name=api` để liên kết với Service.

Service có thể có **nhiều EndpointSlices**; phải đọc tất cả, không chỉ một slice lấy được bằng tên gần giống Service. Với Service không có selector, EndpointSlices có thể được quản lý thủ công hoặc bởi controller khác; không mặc định endpoint luôn được suy từ Pod labels.

### 2.4. kube-proxy và CNI implementation

Một số cluster dùng **kube-proxy** với iptables/IPVS/nftables hoặc cơ chế tùy phiên bản. Cluster khác có thể dùng CNI/eBPF thay thế xử lý Service. Vì vậy:

- Service VIP không nhất thiết có socket userspace đang `LISTEN` trên node.
- Không bắt buộc có một bộ iptables chains cố định trên mọi node.
- Endpoint selection có thể diễn ra tại các hooks khác nhau trong kernel hoặc socket layer.
- NAT/conntrack có thể dùng cơ chế triển khai khác nhau; **không gán cứng vị trí DNAT** trước khi xác minh dataplane.

Mô hình chung cần nhớ là **địa chỉ dịch vụ logic → một endpoint đích phù hợp**.

## 3. Ví dụ đọc YAML: Service port khác targetPort

YAML **chỉ để học đọc cấu hình**, không yêu cầu triển khai:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: web
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: app
          image: example.invalid/api:demo
          ports:
            - name: web
              containerPort: 9090
              protocol: TCP
~~~

Diễn giải:

1. Pod nguồn gọi `api:8080` vì **Service port là 8080**.
2. `targetPort: web` tham chiếu tên cổng ở Pod đích; ví dụ cổng `web` là **9090**.
3. Backend được chọn nhận packet đến **PodIP:9090**.
4. Khai báo `containerPort: 9090` **không tự mở socket**. Application phải thật sự listen tại địa chỉ phù hợp như PodIP/wildcard `0.0.0.0:9090`.
5. `selector app=api` khớp Pod labels, nhưng Pod **Running** chưa chắc Ready/eligible.
6. Image `example.invalid/api:demo` chỉ là placeholder không triển khai.

### 3.1. Named targetPort phải đối chiếu EndpointSlice ports

Khi targetPort là tên, cần đọc Pod spec/EndpointSlice ports thực. Các Pods khác nhau có thể giải cùng tên cổng thành port numbers khác nhau theo rollout/cấu hình. Không kết luận toàn bộ backend dùng port 9090 chỉ từ một Pod.

### 3.2. Port mismatch gây TCP refused/timeout

Nếu EndpointSlice trỏ PodIP:8080 trong khi app chỉ lắng nghe 9090, Service DNS vẫn có thể resolve hoàn hảo và VIP vẫn tồn tại; nhưng connection backend có thể bị refused/timeout theo dataplane/policy. Đây không tự chứng minh CNI routing sai.

### 3.3. Service không có selector vẫn có thể hoạt động

Có trường hợp Service không có `selector` mà đi với endpoints được quản lý riêng. Vì vậy **vắng selector** chưa đủ xác định Service không có backend; phải xem EndpointSlices và kiểu Service trước.

## 4. DNS và namespace: tên đến Service hay đến Pod?

Trong cluster với domain giả định `cluster.local`:

~~~text
api                        # thường tra theo namespace của Pod nguồn
api.shop                   # có thể được mở rộng theo search path
api.shop.svc.cluster.local # tên Service đầy đủ theo domain ví dụ
~~~

Cluster domain **không bắt buộc là `cluster.local`**. `/etc/resolv.conf` trong Pod và DNS policy quyết định nameserver, search domains và `ndots` thực tế.

### 4.1. Phân biệt hai luồng gói DNS và API

~~~text
Pod web:
  [1] DNS query: api.shop.svc.cluster.local
       -> cluster DNS resolver/CoreDNS
       <- A record: 10.96.20.50

  [2] TCP connect: 10.96.20.50:8080
       -> Service VIP mapping
       -> selected PodIP:9090
~~~

DNS response **không đi qua Pod API**; DNS resolver chỉ giúp Pod nguồn biết địa chỉ đích logic. Nếu DNS không trả IP đúng, chưa cần điều tra TCP backend. Nếu DNS trả đúng ClusterIP nhưng TCP fail, không nên kết luận CoreDNS hỏng.

### 4.2. Pod khác namespace dùng tên ngắn có thể sai

Pod trong `billing` gọi `api` thường tìm Service tên `api` trong **billing** theo search path, không tự trỏ đến Service `api` ở `shop`. Dùng tên tường minh `api.shop.svc.cluster.local` khi muốn loại trừ nhầm namespace.

### 4.3. ClusterIP và headless có cách trả DNS khác nhau

Service ClusterIP thông thường trả **VIP A/AAAA**. Headless Service (`clusterIP: None`) có thể trả **endpoint addresses** (PodIP/backend IP) trực tiếp thay vì VIP. Không vẽ node VIP cho một headless Service.

### 4.4. Dual-stack và DNS cache

Với Service dual-stack, A/AAAA có thể cho các IP khác family. Client IPv4 và IPv6 có route/source, NetworkPolicy, CNI và backends family-specific khác nhau. DNS cache/Happy Eyeballs/connection reuse cũng làm request thật chọn đích khác `nslookup` một lần. Ghi **actual remote IP** khi có thể.

## 5. Service VIP và endpoint selection

Metadata giả định:

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| Pod nguồn | `web-7a`, `10.244.1.12` | Khởi tạo connection |
| Service | `api` trong `shop` | Tên logic |
| ClusterIP | `10.96.20.50` | VIP |
| Service port | `TCP/8080` | Port client dùng |
| EndpointSlice | Một hoặc nhiều `api-...` | Metadata backend |
| Backend A | `10.244.2.21:9090` | Pod `api-a` |
| Backend B | `10.244.1.33:9090` | Pod `api-b` |
| Chọn backend | Có thể khác theo connection/policy | Cần evidence để xác định |
| Reply | Backend→source | Route + translation/state phù hợp |

### 5.1. Endpoint được chọn không đồng nghĩa mỗi HTTP request luân phiên

Trong Service L4 thông thường, endpoint selection thường có tính chất **connection/flow**. HTTP/1.1 keep-alive, HTTP/2 multiplexing và connection pool có thể chuyển nhiều requests trên **cùng TCP connection tới một Pod**. Không kết luận “load balancing lỗi” chỉ vì nhiều HTTP requests trong một connection đều đến `api-a`.

### 5.2. Session affinity và topology

Service có thể dùng `sessionAffinity: ClientIP`, topology hints hoặc cơ chế locality/traffic distribution tùy cluster. Không khẳng định load distribution 50/50 cho hai Pods từ một số ít mẫu. Cần đọc policies và quan sát nhiều flows nếu việc phân phối thực sự là vấn đề.

### 5.3. ClusterIP không phải đối tượng để ping như PodIP

`ping ServiceIP` không bảo đảm thành công vì Service routing thường áp dụng cho các protocols/ports được khai, không hứa xử lý ICMP Echo tới VIP. **Ping VIP thất bại không chứng minh TCP Service hỏng**; hãy kiểm tra DNS, endpoints và TCP connect tới **ServiceIP:port** được phép.

## 6. Pod cùng node và khác node: hai đường data path

### 6.1. Backend trên cùng node với Pod nguồn

~~~text
Node A:
  Pod web 10.244.1.12
      |
      v
  Service VIP:8080
      |
  Dataplane endpoint selection
      |
      v
  Pod api-b 10.244.1.33:9090
~~~

Gói có thể được chuyển nội bộ node **không đi qua NIC vật lý**. Không thấy flow trong capture tại underlay NIC nhưng app vẫn giao tiếp được có thể hoàn toàn hợp lý.

### 6.2. Backend nằm trên node khác

~~~text
Node A                                               Node B
+------------------------------+            +-----------------------------+
| Pod web 10.244.1.12          |            | Pod api-a 10.244.2.21      |
|      |                       |            |              ^              |
|  Service selection           |            |              |              |
|      |                       |            |        CNI forwarding        |
|      v                       |            |              ^              |
| CNI route/overlay egress     |===========>| CNI ingress                  |
+------------------------------+            +-----------------------------+
            \__________________ inter-node network ________________/
~~~

CNI có thể triển khai **VXLAN, Geneve, IP-in-IP, native routed PodCIDRs, cloud-native VPC routing hoặc eBPF**. Không tự giả định tất cả cluster dùng docker0, VXLAN/UDP4789 hoặc iptables DNAT. Xác nhận network plugin và node path trước khi chỉ định interface/tunnel để capture.

### 6.3. Nếu same-node OK, cross-node timeout

Những giả thuyết nên kiểm tra: **PodCIDR route giữa nodes, CNI agent, underlay connectivity, firewall node-to-node, overlay encapsulation, MTU/PMTU, policy enforcement** và địa chỉ source/reply. Service DNS có thể vẫn đúng. Tách test tới **PodIP backend cùng node** và **PodIP backend khác node** khi được phép.

### 6.4. Capture trước và sau translation có thể khác tuple

- Trong Pod nguồn: destination **ServiceIP:8080**.
- Sau Service mapping: destination **PodIP:9090**.
- Trên underlay tunnel: outer IPs thường là **node IPs**, còn inner IPs là **Pod IPs**.
- Trong Pod đích: request tới PodIP:9090, source có thể giữ PodIP nguồn hoặc đã SNAT theo path.

Để ghép cùng flow, cần **NAT/tunnel mapping, connection timestamps và packet markers** chứ không chỉ chuỗi 5-tuple nguyên vẹn.

## 7. Chiều trả lời, DNAT, conntrack và hairpin

Mô hình logic kiểu **DNAT** phổ biến:

~~~text
Ứng dụng mở socket ở Pod web:
  10.244.1.12:53000  --->  10.96.20.50:8080

Sau Service endpoint mapping:
  10.244.1.12:53000  --->  10.244.2.21:9090

Backend phản hồi:
  10.244.2.21:9090  --->  10.244.1.12:53000

Reverse translation/state khi cần:
  Client quan sát connection tới 10.96.20.50:8080
~~~

**Đây là mô hình minh họa**, không phải mô tả mọi hook của tất cả CNI. Một implementation có thể xử lý translation ở socket layer/eBPF, forwarding khác iptables hoặc thêm proxy/sidecar. Điều quan trọng là **connection phía client phải nhất quán** dù backend thực có IP/port khác VIP.

### 7.1. Gói SYN đến backend chưa chứng minh chiều về hoạt động

Nếu ở Pod đích thấy SYN nhưng Pod nguồn timeout:

- Pod đích có gửi SYN-ACK không?
- SYN-ACK có quay tới đúng địa chỉ nguồn trên route PodCIDR không?
- Conntrack/reverse-NAT hoặc cơ chế tương đương có xử lý đúng flow không?
- Host/network firewall, CNI policy hoặc overlay có chặn chiều reply?
- Backend có nhận SYN tại port đang listen không, hay trả RST?

Đừng chỉ nhìn ingress pcap rồi nói “server đã nhận nên mạng OK”. TCP cần **cả chiều gửi và trả lời**.

### 7.2. Source IP phía Pod đích có thể không giống source PodIP

Với internal ClusterIP Pod→Service, source thường là **PodIP nguồn** trong nhiều triển khai, nhưng có những trường hợp **SNAT/masquerade, hairpin, proxy hoặc service mesh** làm địa chỉ nguồn được backend thấy khác. NetworkPolicy, allow-list và app audit có thể phụ thuộc source IP thực; phải đối chiếu socket/log ở **backend** với dataplane implementation.

### 7.3. Hairpin: Pod có thể gọi Service trỏ về chính nó

~~~text
Pod api-a (10.244.2.21) gọi api:8080
      |
      v
Service VIP
      |
Dataplane chọn chính api-a:9090
      |
      v
Pod api-a nhận traffic qua hairpin path
~~~

Đây không giống việc Pod tự gọi `127.0.0.1:9090` hay `10.244.2.21:9090` trực tiếp. Cấu hình bridge, NAT/hairpin handling hoặc CNI implementation có thể ảnh hưởng. Khi chỉ **self-call qua Service** lỗi, hãy so ba đường này thay vì kết luận toàn cluster DNS hỏng.

### 7.4. Conntrack không phải log HTTP requests

Conntrack/connection tables thường quản lý network flows/state/translations; chúng không biết ứng dụng đã hoàn tất HTTP/gRPC request, SNI được chọn hoặc HTTP status. Một flow `ESTABLISHED` không chứng minh request thành công.

## 8. Endpoint readiness và selector: vì sao VIP có mà request vẫn lỗi?

### 8.1. Running khác Ready

- **Running**: Pod đang trong pha chạy, không nhất thiết container process khỏe.
- **Ready**: kết quả điều kiện sẵn sàng, readiness probes/gates liên quan; dùng để đưa Pod vào danh sách eligible endpoints trong mô hình thông thường.
- **EndpointSlice ready**: điều kiện endpoint, có nuance về terminating và publishNotReadyAddresses.
- **Serving/terminating**: metadata giúp biểu diễn backend đang phục vụ/đang kết thúc; cần đọc version và implementation.

**Không coi Ready=True là HTTP/gRPC application hoàn toàn khỏe.** Probe có thể chỉ kiểm tra local health, trong khi một DB query hoặc API method khác vẫn lỗi.

### 8.2. Service selector không khớp Pod labels

~~~yaml
# Service chọn:
selector:
  app: api

# Pod thực tế có:
labels:
  app: backend
~~~

Khi selectors không khớp và không có endpoints quản lý thủ công, Service có thể **không có backend** dù DNS vẫn trả ClusterIP. Đó là lỗi **Service-to-Pod selection/configuration**, không phải lỗi CoreDNS.

### 8.3. Pod đúng label nhưng chưa Ready

Trong rolling update, Pod mới có đúng labels nhưng readiness fail do app chưa khởi động, thiếu dependency hoặc probe sai. EndpointSlice có thể chưa đánh dấu ready/available. Cần xem **Pod conditions, readiness probe, events và container logs**, không đổi `publishNotReadyAddresses` chỉ để ép traffic đi tới Pod chưa sẵn sàng.

### 8.4. EndpointSlice không phải danh sách tĩnh

Khi scale, restart, reschedule, rollout và readiness thay đổi, endpoints/PodIPs cũng thay đổi. Snapshot Service/EndpointSlice lúc T+5 phút **không bảo đảm đúng trạng thái tại T0** khi người dùng báo lỗi. Ghi UTC và quan sát có thứ tự.

### 8.5. Named targetPort và ports của endpoints

Nếu Service `targetPort: web`, EndpointSlice có thể ghi port số đã resolve. Cần so **đúng protocol, port name và addressType**. Với Pod hai containers/nginx sidecar, `containerPort` declaration là metadata; socket thật có thể do một process khác sở hữu.

## 9. NetworkPolicy: ingress, egress và điểm policy được thực thi

~~~text
Pod web
  |
  | Egress policy chọn source Pod
  v
Service VIP / endpoint mapping
  |
  | Ingress policy chọn destination Pod
  v
Pod api-a:9090
~~~

Kubernetes NetworkPolicy có semantics **additive** khi các policies chọn Pods/directions; mặc định khi không có policy chọn Pod theo hướng tương ứng thường là không bị cô lập bởi NetworkPolicy chuẩn, nhưng cluster có thể có **global policies/CNI-specific rules** ngoài Kubernetes NetworkPolicy.

Để kết nối được phép trong cách nhìn chuẩn, **egress của source** và **ingress của destination** đều phải được cho phép nếu phía đó đang bị cô lập bởi chính sách. NetworkPolicy chỉ có hiệu lực nếu **CNI triển khai enforcement**.

### 9.1. Cần hỏi những gì?

1. Namespace/Pod nào là **source** và có egress policy nào chọn nó?
2. Namespace/Pod nào là **destination**, có ingress policy nào chọn nó?
3. Các `podSelector`, `namespaceSelector` và labels có khớp không?
4. Protocol/port đang xét là **Service port 8080** hay **backend targetPort 9090**? Theo dõi policy ở chặng endpoint, nhưng **vị trí áp policy trước/sau NAT tùy CNI**.
5. Pod nguồn có egress tới **DNS Service** được phép không?
6. Có CNI/global policies, service mesh authorization hoặc cloud firewall ảnh hưởng thêm không?

### 9.2. Không khẳng định mọi NetworkPolicy được áp sau DNAT

Ở một số dataplanes, áp policy trước/sau Service translation có thể khác nhau. Không thể từ một NetworkPolicy YAML bất kỳ khẳng định TCP packet sẽ được so với VIP:8080 hay PodIP:9090 mà không biết CNI. Đọc CNI policy docs/telemetry hoặc logs trong cluster khi được phép.

### 9.3. DNS timeout khác backend TCP timeout

Nếu lookup `api.shop.svc` thất bại, kiểm tra resolver/cluster DNS/egress DNS. Nếu lookup trả VIP đúng nhưng TCP timeout, cần xem EndpointSlices, policy, dataplane và listener. Không tự tăng `ndots` hoặc restart CoreDNS khi DNS đã trả IP đúng.

## 10. Service type khác nhau đòi hỏi sơ đồ khác nhau

| Service hoặc đường truy cập | Sơ đồ logic | Điểm lưu ý |
| --- | --- | --- |
| `ClusterIP` thường | Pod→VIP:port→selected endpoint | Có virtual Service IP |
| `Headless` (`clusterIP: None`) | DNS→endpoint addresses→PodIP | Không có VIP cần DNAT kiểu ClusterIP |
| `ExternalName` | DNS CNAME→external name | Không có local Service-to-Pod load balancing theo selector |
| `NodePort` | Client→NodeIP:NodePort→backend | Thêm node ingress/NAT/firewall/source IP considerations |
| `LoadBalancer` | External LB→nodes/gateway→backend | LB health, target registration, cloud routing |
| `Service không selector` | VIP→manually/controller-managed endpoints | Backend có thể không phải Pod thuộc selector |
| PodIP trực tiếp | Source→PodIP:port | Bỏ qua Service VIP; PodIP có thể thay |
| Ingress/Gateway | Client→HTTP/TLS router→Service/backend | Layer 7 routing, SNI, Host, path, gateway config |

### 10.1. Headless: DNS có thể trả nhiều PodIPs

Với headless Service, client có thể nhận danh sách endpoints và chọn kết nối trực tiếp. **Không vẽ ClusterIP** trong đường data path nếu `spec.clusterIP=None`. Client-side address selection, DNS caching và readiness semantics có thể ảnh hưởng.

### 10.2. NodePort/LoadBalancer không giống một phép Pod→ClusterIP

Với inbound traffic từ bên ngoài, `externalTrafficPolicy`, external LB health, node locality và SNAT có thể thay **đường và source IP backend nhìn thấy**. Không suy các vấn đề NodePort từ mỗi phép thử nội bộ Pod gọi Service VIP; cần sơ đồ bổ sung các hops từ outside.

### 10.3. ExternalName thường không có Pod endpoints của Service ấy

`ExternalName` là DNS abstraction tới tên ngoài; nó không tự làm Service VIP forwarding tới Pod. Nếu HTTP Host/TLS certificate không phù hợp external target, route/DNS có thể bình thường nhưng HTTP/TLS lỗi.

## 11. Service mesh hoặc sidecar thêm connection/hop

~~~text
App web
  |
  v
Outbound sidecar / eBPF/ambient dataplane (nếu có)
  |
  v
Service selection / backend path
  |
  v
Inbound sidecar / policy enforcement (nếu có)
  |
  v
App api:9090
~~~

Các biến thể:

- Outbound proxy chặn kết nối tới Service và tạo connection riêng tới upstream.
- Mesh có mTLS identity/policy, TLS handshake và timeout khác socket của app.
- Một HTTP 503/504 có thể do proxy không có healthy upstream/authorization chứ không phải Service ClusterIP bị hỏng.
- Backend có thể thấy source proxy hoặc PodIP theo implementation.
- Traffic mesh có thể bỏ qua hoặc tái định nghĩa một phần đường CNI thông thường.

**Không tự tắt sidecar injection, mTLS hay policy để “kiểm tra”**. Khi có mesh, bổ sung vị trí proxy và logs/metrics của nó vào sơ đồ.

## 12. Lệnh kubectl chỉ đọc để ghép sơ đồ thật

**Yêu cầu trước khi quan sát:** xác nhận Kubernetes context, namespace, quyền RBAC, địa chỉ nguồn/đích cần xem và bảo vệ thông tin nhạy cảm. Các lệnh dưới đây đọc tài nguyên trong namespace ví dụ `shop`, không dùng `apply`, `delete`, `rollout restart` hoặc `edit`.

### 12.1. Xác nhận cluster context và namespace

~~~bash
# Không tạo/sửa tài nguyên.
kubectl config current-context
kubectl config view --minify -o jsonpath='{..namespace}'

# Chỉ xem Pods/Services trong namespace được phép.
kubectl -n shop get pods -o wide
kubectl -n shop get svc -o wide
~~~

**Chú ý:** `kubectl config view` là truy vấn local kubeconfig; chỉ lấy fields tối thiểu, **không chia sẻ toàn bộ kubeconfig, certs hoặc tokens**. Nếu namespace mặc định rỗng thì thường là `default`; dùng `-n shop` tường minh để tránh thao tác nhầm.

### 12.2. Đọc Service, selector, ClusterIP và port mapping

~~~bash
kubectl -n shop get svc api -o yaml
kubectl -n shop describe svc api

# Các cột thông dụng; không sửa object.
kubectl -n shop get svc api -o wide
~~~

Khi đọc YAML, tập trung vào `spec.type`, `spec.clusterIP`, `spec.ipFamilies`, `spec.ports`, `spec.selector`, `sessionAffinity` và các trường topology/traffic policy nếu có.

**Không hiểu nhầm cột PORT(S) là app đang listen**. Cột thể hiện cấu hình Service, không kiểm tra socket process.

### 12.3. Đọc toàn bộ EndpointSlices liên kết Service

~~~bash
# Label selector do Kubernetes dùng liên kết EndpointSlice với Service.
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide

# Chi tiết các slices có cùng label; output có thể dài.
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
~~~

Xác minh `addressType`, `ports` (name, protocol, port), `endpoints[].addresses`, `conditions` và `nodeName`. **Một Service có thể trải trên nhiều EndpointSlices**. Tránh dùng lệnh `kubectl get endpoints` làm nguồn duy nhất vì EndpointSlice là mô hình backend hiện đại và object Endpoints truyền thống có giới hạn biểu diễn.

### 12.4. So selector với Pod labels và readiness

~~~bash
# Ví dụ selector thực của Service là app=api.
kubectl -n shop get pods -l app=api -o wide --show-labels

# Đọc đúng Pod đích nếu đã biết, gồm conditions/ports/events.
kubectl -n shop describe pod api-a
kubectl -n shop get pod api-a -o yaml
~~~

`kubectl describe` hữu ích để thấy probe failures và events, nhưng một số events đã hết retention. Tên Pod có thể thay khi rollout; **thay `api-a` bằng tên thực**. Không xuất toàn bộ Pod spec/environment chứa thông tin nhạy cảm vào kênh không được phép.

### 12.5. Đọc NetworkPolicy và logs có giới hạn

~~~bash
# Chỉ xem policies trong namespace nguồn/đích được phép.
kubectl -n shop get networkpolicy
kubectl -n shop describe networkpolicy

# Logs Pod đích trong 10 phút gần nhất, tối đa 100 dòng.
kubectl -n shop logs api-a --since=10m --tail=100
~~~

Nếu Pod nhiều containers, chỉ định `-c CONTAINER_NAME` tương ứng. `kubectl logs` có thể chứa secrets hoặc request payload; thu tối thiểu, bảo mật và không dùng `-f` không giới hạn khi không cần.

### 12.6. Lấy thông tin Pod/Node để vẽ hai node

~~~bash
kubectl -n shop get pod web-7a api-a api-b -o wide

# Chỉ khi được phép xem node metadata liên quan.
kubectl get node NODE_A NODE_B -o wide
~~~

Pod `NODE` cho biết vị trí schedule. Nó **không tự nói rõ** CNI dùng overlay hay native routing; cần dataplane/network plugin telemetry tương ứng nếu sự cố nằm ở cross-node transport.

## 13. Quan sát trong Pod và phép thử từ nguồn đúng

Nếu đã có Pod đang chạy, được cấp quyền, và image có shell/công cụ, `kubectl exec` có thể dùng để chạy lệnh **chỉ đọc** ở đúng netns Pod. Lưu ý: `kubectl exec` tạo một process ngắn trong container và cần RBAC, nên **không sử dụng khi tổ chức không cho phép**.

### 13.1. Kiểm tra DNS settings và route trong Pod nguồn

~~~bash
# Đọc DNS config và địa chỉ/route.
kubectl -n shop exec web-7a -- cat /etc/resolv.conf
kubectl -n shop exec web-7a -- ip -br addr
kubectl -n shop exec web-7a -- ip route

# DNS lookup nếu image có getent.
kubectl -n shop exec web-7a -- \
  getent hosts api.shop.svc.cluster.local
~~~

Nếu `getent` thiếu, lệnh trả `executable file not found` chỉ cho biết **image thiếu công cụ**, không tự là lỗi DNS. **Không cài tools, attach privileged debug Pod hay đổi Pod spec** chỉ để có một lệnh cho nhanh khi chưa được phép.

### 13.2. Kiểm tra đúng Service port

~~~bash
# Một health GET có giới hạn, endpoint đã được phép.
kubectl -n shop exec web-7a -- \
  curl -4 --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'HTTP=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  http://api.shop.svc.cluster.local:8080/health
~~~

`curl` tạo traffic thật; chọn health endpoint an toàn, không dùng GET đối với endpoint có side effects. **Remote IP** từ cURL thường là **VIP mà socket kết nối**, không bảo đảm hiển thị backend PodIP đã chọn; cần backend logs/flow telemetry để biết endpoint.

### 13.3. Test thẳng tới endpoint PodIP:targetPort khi có quyền

~~~bash
# Bỏ qua Service VIP và DNS để thử TCP/HTTP tới Pod đích cụ thể.
kubectl -n shop exec web-7a -- \
  curl -4 --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'HTTP=%{http_code} total=%{time_total}\n' \
  http://10.244.2.21:9090/health
~~~

**So hai phép thử này chỉ có ý nghĩa khi endpoint thực có IP/port như ví dụ và policy cho phép**. Một số mesh/authorization/proxy/TLS routing dựa vào Host header/SNI khiến **kết nối trực tiếp PodIP khác chức năng so với qua Service hostname**. Vì vậy PodIP-direct fail **không luôn** chứng minh CNI, và PodIP-direct success **không luôn** chứng minh Service dataplane lỗi; ghép app/mesh logs và endpoint identity.

### 13.4. Kiểm tra listener trong Pod đích

~~~bash
# Chỉ khi có ss trong image và quyền phù hợp.
kubectl -n shop exec api-a -- ss -lnt

# Nếu có container app khác, kubectl exec có thể cần -c <name>.
# Đọc application logs trước khi yêu cầu debug thay đổi.
~~~

Nếu backend chỉ listen `127.0.0.1:9090`, request từ Pod nguồn tới PodIP:9090 sẽ không tới listener đó dù Service endpoints khớp. Bên trong cùng Pod, containers chia sẻ loopback, nhưng Pod nguồn là **Pod khác**, không cùng netns.

### 13.5. Đừng biến troubleshooting thành load test

Một lượt cURL có giới hạn có thể đủ để phân biệt DNS/TCP/HTTP. Không tự mở port scan, vòng `while true` tạo hàng nghìn connections hoặc `iperf3` saturate cross-node link nếu thiếu quyền/phạm vi thử nghiệm. Các phép thử chính xác từng chặng thường có giá trị hơn traffic lớn.

## 14. Xác minh đường gói tại đúng điểm quan sát

Trạng thái Service/EndpointSlice mô tả **cấu hình**, không trực tiếp chứng minh gói tin từng qua tất cả hops. Khi cần định vị TCP SYN/SYN-ACK/RST, vẽ các điểm có thể kiểm tra:

~~~text
Pod web socket
   |
   v
Pod web network namespace
   |
   v
Node nguồn: Service dataplane / routing / policy
   |
   +---- endpoint cùng node ---> Pod api-b
   |
   +---- endpoint khác node ---> Node underlay/tunnel
                                     |
                                     v
                                Node đích CNI
                                     |
                                     v
                                Pod api-a
                                     |
                                     v
                                App listener
                                     |
                                     v
                                  Reply
~~~

### 14.1. Packet tuple thay đổi theo điểm capture

| Điểm đo | Địa chỉ có thể thấy | Không nên kết luận |
| --- | --- | --- |
| Pod web egress | PodIP nguồn → ClusterIP:8080 | Mọi CNI luôn cho thấy VIP tại cùng hook |
| Sau Service translation | PodIP nguồn → PodIP đích:9090 | Source chắc chắn không bị SNAT |
| Underlay có tunnel | Outer NodeIP → NodeIP, inner PodIPs | Chỉ lọc PodIP ở NIC vật lý là đủ |
| Pod api-a ingress | PodIP:9090 và source thực | Source luôn là PodIP gốc |
| Pod web nhận reply | Tuple phù hợp socket mở tới VIP | Reply không cần state/translation |

Tùy implementation, eBPF có thể chuyển dịch tại socket/cgroup/tc/XDP và hình dạng gói ở capture không giống iptables mô hình cổ điển. Nếu dùng proxy/mesh, có thể có nhiều TCP connections độc lập.

### 14.2. Chỉ capture ngắn với quyền cụ thể

Trên Linux node có quyền quan sát, **sau khi xác định interface và dataplane thật**:

~~~bash
# Ví dụ; eth0 có thể không phải interface đúng trong cluster thực.
# Giới hạn 10 giây hoặc 150 packets.
sudo timeout -s INT 10 tcpdump -ni eth0 \
  -c 150 -s 128 \
  'host 10.244.1.12 or host 10.244.2.21'
~~~

Lệnh chỉ có ý nghĩa nếu capture point thực có những địa chỉ đó. Nếu CNI dùng VXLAN/Geneve/IP-in-IP, NIC dưới có thể chỉ thấy **outer NodeIPs**; cần các filter và interface phù hợp được phép. Không capture toàn node vô hạn, không thu TLS traffic secrets.

### 14.3. Capture loss không phải network loss

`tcpdump` có thể báo `packets dropped by kernel`, nhưng NIC/driver/SPAN còn có thể bỏ bản sao trước capture buffer. **Không thấy SYN-ACK trong pcap thiếu gói không chứng minh firewall/underlay làm mất SYN-ACK**. Ghi duration, BPF filter, snaplen, collector drops và UTC.

### 14.4. Đừng tìm iptables rules trong cluster chỉ dùng eBPF

Vắng các `KUBE-SVC-` chains trong iptables **không tự chứng minh** Service routing chưa được lập trình. Cluster có thể dùng kube-proxy mode khác hoặc CNI replacement bằng eBPF. Phải xác nhận plugin/dataplane trước, dùng đúng health/flow telemetry đã được cấp quyền.

### 14.5. TCP packet capture chưa chứng minh TLS/HTTP thành công

Nếu TCP three-way handshake thành công nhưng TLS certificate verify fail, HTTP 503 hoặc gRPC deadline, cần theo dõi SNI/ALPN, sidecar, upstream và app logs. Không sửa CNI route chỉ vì tầng ứng dụng trả lỗi sau khi TCP connect.

## 15. Quy trình chẩn đoán từng chặng với tác động tối thiểu

### Bước 1 — Khoá đúng câu hỏi

Ghi lỗi nguyên văn (DNS NXDOMAIN, TCP refused/timeout, TLS alert, HTTP 502/504, gRPC deadline), URI/IP:port, **source Pod/namespace/node**, UTC và số lượng người dùng ảnh hưởng. Định nghĩa packet/event đang cần tìm, ví dụ “SYN từ web có đến api-a:9090 không?” thay vì “Kubernetes có packet loss không?”.

### Bước 2 — Kiểm tra context, namespace và DNS

Đọc current Kubernetes context, namespace của Pod nguồn, resolver/search domains và DNS answer. Nếu Pod ở `billing` nhưng Service ở `shop`, dùng FQDN. Nếu DNS đã trả VIP đúng, chuyển sang Service/endpoints; không restart CoreDNS để thử.

### Bước 3 — Đọc Service type, port, targetPort và selector

Xác nhận ClusterIP/headless/ExternalName, protocol TCP/UDP, Service port và targetPort số/tên. Nếu Service port 8080, targetPort 9090, client kết nối tới **VIP:8080** còn backend cần **PodIP:9090**. Không lấy khai báo `containerPort` làm bằng chứng socket đang listen.

### Bước 4 — Gom tất cả EndpointSlices

Lọc theo `kubernetes.io/service-name` trong namespace Service, ghi addressType, endpoint addresses, resolved ports, ready/serving/terminating và nodeName. Nếu không có ready endpoints, xem selector/Pod labels, readiness probes, rollout. Nếu endpoint có nhưng port sai, xem named targetPort và Pod spec.

### Bước 5 — Kiểm tra listener và logs của backend

Lấy app startup logs, `ss -lnt` trong Pod đích nếu có công cụ/quyền, xem nó bind `0.0.0.0:9090`/PodIP hay chỉ `127.0.0.1:9090`. Pod nguồn khác không tự tới listener chỉ bind loopback trong Pod đích.

### Bước 6 — So đường qua VIP và đường trực tiếp endpoint

Thử health endpoint **Service hostname:port** và **PodIP:targetPort** có giới hạn. Nếu direct PodIP OK mà VIP fail, điều tra Service mapping/dataplane/policy, nhưng nhớ direct PodIP có thể khác Host header, SNI, mesh/authorization behavior; không dùng một phép thử duy nhất làm kết luận cuối.

### Bước 7 — Đối chiếu chính sách và đường node

Kiểm tra egress source/ingress destination policies cùng CNI enforcement. Tách same-node/cross-node: nếu chỉ remote-node endpoint hỏng, xem Pod routing, tunnel/underlay, MTU/PMTU, firewall và chiều trả lời. Khi cần proof trên dây, chọn các capture points đúng và ghi quality.

### Bước 8 — Tách tầng ứng dụng, báo cáo theo bằng chứng

Nếu TCP đã thành công nhưng HTTP/TLS/gRPC lỗi, xem sidecar/proxy/upstream application logs, request ID và deadline. Không tự thay route, DNS, CNI, NetworkPolicy, restart deployment hoặc chạy privileged debug Pod. Khi đề xuất thay đổi, cần owner, baseline, approval, canary và rollback.

## 16. Vẽ bản đồ có chú thích bằng chứng

Để sơ đồ hữu ích trong incident review, đặt từng giá trị cạnh mũi tên và ghi **nguồn + thời gian**:

| Thành phần cần vẽ | Giá trị ví dụ | Bằng chứng |
| --- | --- | --- |
| Source Pod/namespace | `shop/web-7a` | Pod status/log |
| Source PodIP/node | `10.244.1.12`, Node A | `kubectl get pod -o wide` |
| DNS name và result | `api.shop.svc...` → `10.96.20.50` | Lookup ở Pod nguồn |
| Service type/port | ClusterIP, TCP/8080 | Service spec |
| Selector | `app=api` | Service spec |
| EndpointSlice | api-a/api-b, ready conditions | Tất cả slices |
| Chọn backend thực | Chưa biết hoặc `api-a` | Flow trace/request ID |
| Destination PodIP:port | `10.244.2.21:9090` | EndpointSlice/Pod |
| Backend node | Node B | Pod status |
| Listener | `0.0.0.0:9090` | ss/app startup logs |
| Dataplane implementation | kube-proxy/CNI/eBPF | Cluster config/agent |
| NetworkPolicy | Rules và policy enforcement | API/CNI telemetry |
| Reply | TCP tuple và source IP thực | Capture/connection logs |

### 16.1. Ba nhãn tránh suy đoán

- **O — Observed:** DNS reply, connection log, listener hay packet thật đã quan sát kèm UTC.
- **C — Configured:** Service VIP, port/targetPort, selector, EndpointSlice và policy đang được khai báo.
- **H — Hypothesis:** đường dự kiến, endpoint được chọn, hop drop hoặc nguyên nhân đang nghi mà chưa chứng minh.

Ví dụ:

~~~text
[O] web DNS lookup trả 10.96.20.50 lúc 02:10:10Z
[C] Service api TCP/8080 -> targetPort 9090
[C] EndpointSlice api-a: 10.244.2.21 ready=True
[H] Connection được chọn vào api-a
[O] Backend api-a log request ID=xyz lúc 02:10:11Z
[H] Firewall underlay làm mất reply  (chưa chứng minh)
~~~

Log api-a cùng request ID củng cố rằng request đã tới **ứng dụng api-a**, nhưng không tự chứng minh hop nào chịu trách nhiệm khi reply thất bại.

### 16.2. Vẽ nhánh khi Service có nhiều backend

~~~text
             Service api 10.96.20.50:8080
                           |
              +------------+------------+
              |                         |
              v                         v
       api-b Node A               api-a Node B
       10.244.1.33:9090           10.244.2.21:9090
              |                         |
       [listener/log]            [listener/log]
              |                         |
       [route/policy]            [route/policy]
~~~

Không tô đậm “endpoint thực đã nhận” chỉ vì nó có `ready=True`. Để xác nhận endpoint selection, cần backend request ID/flow logs hoặc cách quan sát tương đương.

## 17. Mười bốn tình huống chẩn đoán có lời giải

### Tình huống A — Pod gọi tên ngắn sai namespace

**Dữ kiện:** Service tên `api` ở namespace `shop`. Pod nguồn trong namespace `billing` gọi `api:8080` và nhận NXDOMAIN, còn `api.shop.svc.cluster.local` có DNS record.

**Diễn giải:** tên ngắn được mở rộng theo DNS search path của Pod nguồn, có thể trỏ sang namespace `billing`. Ưu tiên xác minh FQDN, resolver và actual lookup. Chưa cần sửa NetworkPolicy backend hoặc restart CoreDNS.

### Tình huống B — ClusterIP tồn tại nhưng EndpointSlices rỗng

**Dữ kiện:** DNS trả `10.96.20.50`; Service selector `app=api` nhưng Pod backend mang label `app=backend`. Không có endpoint phù hợp.

**Diễn giải:** Service VIP/record DNS có thể tồn tại dù không có Pod được chọn. Đây là **selector/labels mismatch** hoặc thiết kế endpoints khác, không tự là lỗi IP routing. Xác định owner cấu hình trước khi sửa.

### Tình huống C — Pod Running nhưng không Ready

**Dữ kiện:** Pod `api-a` Running, nhưng readiness probe fail; EndpointSlice đánh dấu `ready=False`. Pod `api-b` Ready.

**Diễn giải:** normal routing thường tránh endpoint chưa Ready. Kiểm tra probe config, process startup, dependency, rollout/events; không dùng `publishNotReadyAddresses` để ép traffic khi chưa hiểu hệ quả.

### Tình huống D — Service port và backend targetPort không khớp listener

**Dữ kiện:** Service TCP `port=8080` → `targetPort=9090`; EndpointSlice đúng :9090, nhưng `ss -lnt` trong backend chỉ có listener :8080.

**Diễn giải:** packet được hướng tới port không có process nghe; TCP refused/timeout là có thể xảy ra. Cần so config giữa Deployment/Service/ứng dụng, không xóa ClusterIP hoặc đổi CoreDNS.

### Tình huống E — Ứng dụng chỉ listen localhost trong Pod đích

**Dữ kiện:** Trong `api-a`, cURL `127.0.0.1:9090` trả 200; từ `web` tới PodIP:9090 bị refused. Backend listener chỉ bind `127.0.0.1`.

**Diễn giải:** hai Pods không cùng network namespace. Traffic tới PodIP không khớp listener chỉ bind loopback. Đề xuất listener bind phù hợp sau khi xem chính sách exposure, không tự bind wildcard trên production.

### Tình huống F — Chỉ endpoint khác node bị timeout

**Dữ kiện:** Web ở Node A; kết nối trực tiếp api-b trên Node A được, api-a ở Node B timeout. Cả hai có endpoint ready=True và listener đúng.

**Diễn giải:** ưu tiên kiểm tra cross-node PodCIDR routing, CNI tunnel/underlay, node firewall, MTU/PMTU và reply path. Không kết luận DNS hoặc Service selector lỗi chỉ vì Service thỉnh thoảng chọn backend Node B.

### Tình huống G — Egress NetworkPolicy chặn cluster DNS

**Dữ kiện:** Pod web không resolve được `api.shop.svc`. Egress policy chỉ cho phép TCP/8080 tới backend và không cho DNS path tới resolver.

**Diễn giải:** DNS là một flow khác, phải được policy cho phép nếu source Pod đang egress-isolated. Xem CNI có enforce policy không và cluster DNS endpoint/port thực. Không mở toàn egress chỉ để khắc phục một permission cụ thể.

### Tình huống H — Policy nhầm Service port và targetPort

**Dữ kiện:** Service port 8080 → Pod port 9090, NetworkPolicy ingress được thiết kế chỉ cho TCP/8080; DNS/EndpointSlices đúng.

**Diễn giải:** cần xác minh ingress policy tới **destination Pod:9090** và điểm enforcement theo CNI. Không khẳng định mọi dataplane lọc trước/sau DNAT ở cùng vị trí; đọc flow logs và policy specifics.

### Tình huống I — PodIP-direct OK nhưng Service VIP timeout

**Dữ kiện:** Pod nguồn HTTP GET tới `10.244.2.21:9090` được 200, nhưng gọi `10.96.20.50:8080` timeout.

**Diễn giải:** nghi Service VIP mapping, protocol/port, selected endpoint khác, policy áp lên Service traffic hoặc CNI dataplane. Nhưng direct PodIP có thể bỏ qua Host/SNI/mesh, nên cần so đúng request/endpoint trước khi quy kube-proxy lỗi.

### Tình huống J — Không có chain KUBE-SVC trong iptables

**Dữ kiện:** Service hoạt động, nhưng host node không có iptables chain `KUBE-SVC-` như tài liệu cũ.

**Diễn giải:** CNI eBPF kube-proxy replacement hoặc kube-proxy mode khác có thể vận hành Service. Vắng một chain **không chứng minh thiếu routing rules**. Xác nhận dataplane thực.

### Tình huống K — Sidecar trả HTTP 503

**Dữ kiện:** DNS VIP tốt, EndpointSlices có ready endpoints, TCP tới sidecar thành công; Envoy log `no healthy upstream`.

**Diễn giải:** có thể lỗi discovery, authorization, mesh cluster health hoặc mTLS/upstream. Service routing chỉ là một phần; cần sidecar logs, endpoint selection, app readiness và request ID.

### Tình huống L — Headless Service bị vẽ nhầm VIP

**Dữ kiện:** Service `db` có `clusterIP: None`; DNS trả hai PodIPs. Người điều tra vẽ một ClusterIP không hề tồn tại giữa client và Pods.

**Diễn giải:** sửa thành **DNS → endpoint addresses → client chọn PodIP trực tiếp**. Với headless, không dùng mẫu DNAT ClusterIP như Service thường.

### Tình huống M — IPv4 thành công, IPv6 thất bại

**Dữ kiện:** Dual-stack Service có A/AAAA; client dùng IPv4 kết nối được, IPv6 timeout. Một node chưa có route/policy IPv6 Pod path phù hợp.

**Diễn giải:** vẽ **hai family paths riêng**: IPv4 VIP/endpoints/source và IPv6 VIP/endpoints/source. Không kết luận Service hỏng toàn bộ; cần DNS, IPv6 Pod routing, NetworkPolicy và reply.

### Tình huống N — Self-call qua Service hairpin lỗi

**Dữ kiện:** Pod `api-a` tự gọi `127.0.0.1:9090` và PodIP:9090 thành công, nhưng gọi `api:8080` thất bại trong lúc chỉ endpoint khả dụng là chính `api-a`.

**Diễn giải:** có thể liên quan hairpin Service mapping/bridge/NAT, policy self-flow hoặc mesh. Không chỉnh app listener khi direct PodIP đã hoạt động; xác minh CNI/dataplane hairpin handling và flow evidence.

## 18. Mẫu biên bản điều tra đường Pod → Service → Pod

~~~text
Incident ID, người ghi, thời gian UTC:
Triệu chứng, HTTP/TLS/gRPC/TCP/UDP error nguyên văn:
Nguồn: cluster/context, namespace, Pod name/UID:
Source PodIP, source node, source network policy:
FQDN/URL gốc, DNS answers thực từ Pod nguồn:
Kubernetes cluster domain và resolver/search path:
Service namespace/name, Service type:
ClusterIP/clusterIPs, ipFamilies, Service port/protocol:
targetPort số/tên và Pod container ports (metadata):
Service selector và Pod labels:
Tất cả EndpointSlices liên kết Service:
Endpoint addressType, address, port, protocol:
Endpoint conditions ready/serving/terminating:
Backend PodIP, namespace, node, readiness:
Backend application listener IP:port:
Dataplane implementation kube-proxy/CNI/eBPF:
Topology same-node/cross-node, overlay/native routing:
NetworkPolicy egress + ingress/CNI enforcement:
Có sidecar/mesh/proxy không; logs:
NAT/conntrack/source address thực phía backend:
DNS/Service VIP/PodIP-direct test kết quả:
Request ID, response status, timing:
Packet capture point, BPF filter, duration, capture drops:
Quan sát O, cấu hình C, giả thuyết H:
Những endpoint đã thực sự nhận request:
Kiểm tra thêm ít tác động, quyền được cấp:
Thay đổi kiến nghị, owner, approval, canary, rollback:
Kết luận giới hạn theo bằng chứng và điều chưa biết:
~~~

### 18.1. Ví dụ kết luận có căn cứ

> Lúc 02:10 UTC, Pod `shop/web-7a` tại Node A resolve `api.shop.svc.cluster.local` thành `10.96.20.50`. Service có TCP port 8080 → targetPort 9090; EndpointSlices cho thấy `api-b` trên Node A và `api-a` trên Node B đều ready=True. Phép GET có giới hạn tới api-b PodIP:9090 thành công, còn tới api-a PodIP:9090 timeout. Những quan sát này **ủng hộ giả thuyết chặng cross-node hoặc policy đến endpoint Node B có vấn đề**, nhưng chưa xác định hop/router/CNI cụ thể. Bước tiếp theo là đối chiếu CNI flow logs, ingress SYN và reply SYN-ACK tại hai nodes trong cùng cửa sổ, không tự restart kube-proxy hoặc đổi Service selector.

Kết luận phải phân biệt **metadata chứng minh backend được khai báo** với **packet đã thực sự đến** và **HTTP request đã được xử lý**.

## 19. Bài tập tự đánh giá có đáp án

### Bài 1 — Định nghĩa đường đi

Pod web gọi `api.shop.svc.cluster.local:8080`, Service targetPort 9090. Hãy nêu các chặng.

**Đáp án:** DNS → Service VIP:8080 → dataplane endpoint selection → backend PodIP:9090 → application listener → reply được routing/translated phù hợp.

### Bài 2 — EndpointSlice có chuyển HTTP packets không?

HTTP packets có đi qua API Server hoặc EndpointSlice object?

**Đáp án:** không. Đây là metadata/control plane. Dataplane xử lý packets theo rules/implementation được cập nhật.

### Bài 3 — ClusterIP là process listener?

Service có `10.96.20.50`. Có chắc node đang listen socket trên VIP?

**Đáp án:** không. Service VIP là địa chỉ logic được dataplane chuyển tới backend, không bắt buộc có process userspace listen tại IP đó.

### Bài 4 — Port vs targetPort

Service `port=8080` và `targetPort=9090`. Client và backend cần dùng port nào?

**Đáp án:** client connect Service:8080, backend app phải listen trên PodIP:9090 hoặc địa chỉ bind phù hợp.

### Bài 5 — containerPort có tạo listener không?

Pod khai `containerPort: 9090`. Có chứng minh process đã listen 9090?

**Đáp án:** không. Cần socket/app logs hoặc TCP probe.

### Bài 6 — Running khác Ready?

Pod đang Running nhưng Ready=False. Có thể bị loại khỏi normal Service endpoint selection không?

**Đáp án:** có, thông thường endpoint chưa sẵn sàng không được chọn; kiểm tra EndpointSlice conditions, publishNotReadyAddresses và terminating nuances.

### Bài 7 — DNS tên ngắn khác namespace

Pod `billing` gọi `api`, Service ở `shop`. Cần thử tên nào?

**Đáp án:** `api.shop.svc.cluster.local` hoặc FQDN đúng cluster domain, đồng thời kiểm tra resolver search path thực.

### Bài 8 — DNS trả PodIP hay VIP?

Service ClusterIP thường có DNS trả hai PodIPs vì có hai endpoints không?

**Đáp án:** không. DNS thường trả VIP A/AAAA; dataplane chọn backend. Headless Service có thể trả endpoint addresses.

### Bài 9 — Ping VIP không trả lời

`ping ClusterIP` thất bại có chứng minh TCP/8080 hỏng không?

**Đáp án:** không. Service VIP không bắt buộc hỗ trợ ICMP Echo; dùng TCP/application probe có quyền và endpoints evidence.

### Bài 10 — Pod cùng node không có packet trên NIC vật lý

HTTP thành công nhưng tcpdump ở underlay NIC không thấy flow. Có chứng minh capture lỗi không?

**Đáp án:** không. Traffic same-node có thể hoàn toàn nội bộ host/CNI.

### Bài 11 — Same-node OK, cross-node fail

Ba nhóm nghi vấn quan trọng?

**Đáp án:** PodCIDR/CNI routing, overlay/underlay transport/MTU, node firewall/NetworkPolicy và chiều reply.

### Bài 12 — Policy ingress port

Service 8080 → targetPort 9090 nhưng ingress policy chỉ cho TCP/8080. Có thể đủ không?

**Đáp án:** chưa chắc. Cần cho phép backend port theo điểm policy enforcement và cách CNI xử lý Service translation.

### Bài 13 — kube-proxy chain biến mất

Không thấy `KUBE-SVC-` trong iptables. Chắc Service chưa được lập trình?

**Đáp án:** không. CNI eBPF hoặc kube-proxy mode khác có thể xử lý.

### Bài 14 — HTTP/2 nhiều request cùng Pod

100 requests trên một TCP connection đều tới api-a. Service load balancing chắc chắn lỗi?

**Đáp án:** không. Service L4 thường chọn backend theo flow; HTTP/2 streams reuse connection.

### Bài 15 — Source IP backend khác Pod nguồn

Backend log source là NodeIP thay vì source PodIP. Điều này chứng minh giả mạo gói?

**Đáp án:** không. SNAT/masquerade, hairpin, proxy hoặc mesh có thể giải thích. Xem dataplane và NAT/flow logs.

### Bài 16 — TCP OK nhưng HTTP 503 từ mesh

Có nên sửa Service ClusterIP trước không?

**Đáp án:** chưa. Cần mesh discovery/health/mTLS/authorization/upstream logs; TCP connect thành công chưa chứng minh application success.

### Bài 17 — Headless Service

Service `clusterIP: None` có DNS trả PodIPs. Có vẽ VIP→DNAT không?

**Đáp án:** không. Vẽ DNS→endpoint addresses→client chọn PodIP.

### Bài 18 — Hairpin

Pod tự gọi PodIP:9090 được nhưng tự gọi Service:8080 không được, Service chỉ chọn chính nó. Nghi vấn nào?

**Đáp án:** hairpin forwarding/NAT/bridge/CNI policy hoặc mesh handling, không tự kết luận app listener lỗi.

## 20. Checklist trước khi kết luận Kubernetes networking hỏng

- [ ] Ghi lỗi nguyên văn, UTC, source Pod/namespace/node và destination URL/IP:port.
- [ ] Xác nhận đúng cluster/context, namespace và quyền đọc.
- [ ] Phân biệt Kubernetes namespace với Pod Linux network namespace.
- [ ] Ghi hostname/FQDN và DNS result trong Pod nguồn, kể cả address family.
- [ ] Không coi DNS trả VIP là bằng chứng backend đã nhận packet.
- [ ] Xác định Service type: ClusterIP, headless, ExternalName, NodePort hoặc LoadBalancer.
- [ ] Ghi ClusterIP, ipFamilies, Service port/protocol, targetPort.
- [ ] So Service selector với Pod labels.
- [ ] Xem **tất cả EndpointSlices**, không chỉ một object.
- [ ] Ghi endpoint addresses, ready/serving/terminating, nodeName, ports.
- [ ] Không coi Pod Running là Ready hoặc process listen thành công.
- [ ] Xác minh app listener bind đúng PodIP/wildcard, không chỉ loopback.
- [ ] Phân biệt VIP:ServicePort và PodIP:targetPort.
- [ ] Không dùng ping ClusterIP để kết luận TCP Service hỏng.
- [ ] Xem sessionAffinity/connection reuse/topology nếu phân phối backend bất thường.
- [ ] Đánh dấu backend nào **đã thực sự nhận** request bằng logs/traces.
- [ ] Ghi same-node vs cross-node, PodCIDR routing, CNI dataplane và tunnel nếu có.
- [ ] Không mặc định mọi cluster dùng iptables hoặc VXLAN.
- [ ] Xem reply routing, conntrack/NAT, source IP và hairpin khi có dấu hiệu liên quan.
- [ ] Đọc ingress/egress NetworkPolicy và xác nhận CNI enforcement.
- [ ] Xem service mesh/sidecar nếu được triển khai.
- [ ] Nếu capture, ghi điểm đo, filter, thời gian, snaplen và capture drops.
- [ ] Phân biệt DNS NXDOMAIN, TCP timeout/refused, TLS và HTTP/gRPC errors.
- [ ] Không tự khởi tạo load test, privileged debug Pod, restart CNI/kube-proxy hoặc chỉnh policy.
- [ ] Có owner, approval, baseline, canary và rollback trước bất kỳ thay đổi nào.
- [ ] Sơ đồ dùng nhãn **O (observed), C (configured), H (hypothesis)** và không nói chắc điều chưa đo.

**Kết luận bài học:** để **vẽ đường từ Pod nguồn qua Service đến Pod đích**, bắt đầu từ DNS answer trong Pod nguồn, xác định Service VIP và port, tìm **tất cả EndpointSlices** và backend PodIP:targetPort hợp lệ, rồi ghi node path và chiều trả lời. Kubernetes Service/EndpointSlice là metadata; dataplane kube-proxy/CNI/eBPF cùng routing, policy và proxy (nếu có) chuyển gói. Cuối cùng, backend process phải listen đúng cổng và ứng dụng phải trả response. Đối chiếu từng chặng bằng lệnh `kubectl`, socket, logs và capture giới hạn giúp khoanh vùng DNS, readiness, port mapping, CNI, NetworkPolicy, TLS và HTTP **mà không thay đổi cấu hình theo phỏng đoán**.




