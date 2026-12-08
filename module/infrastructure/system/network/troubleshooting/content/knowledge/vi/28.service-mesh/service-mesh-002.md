# Đối chiếu đường đi được proxy xử lý với kết nối trực tiếp

Một ứng dụng Kubernetes gọi **https://payments.shop.svc.cluster.local** và nhận HTTP 503. Thử kết nối tới **Pod IP** của backend đôi khi lại thành công, khiến nhóm vận hành tuyên bố: “Service mesh đã làm hỏng mạng, vì gọi trực tiếp vẫn được.” Kết luận ấy có thể sai: **Pod IP không đồng nghĩa bỏ qua proxy**. Trong mô hình sidecar, outbound traffic của client và inbound traffic của backend đều có thể bị chuyển hướng qua Envoy; trong mô hình ambient, lớp L4 có thể được xử lý bởi **ztunnel** và đường L7 có thể đi qua **waypoint proxy**. Ngay cả khi đích là Pod IP, ít nhất một proxy vẫn có thể tham gia.

Bài thuộc chương **Service mesh** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là chẩn đoán từ triệu chứng tới DNS, IP, routing, TCP, TLS, HTTP/gRPC bằng cách xác định **đường đi thực tế của từng request**, đối chiếu bằng chứng trên application, proxy, Kubernetes Service, CNI và backend. Người học phân biệt lỗi do **proxy xử lý/routing/mTLS** với lỗi do **kết nối trực tiếp ở mạng nền**, thay vì đổi cấu hình hay tắt mesh theo phỏng đoán.

Ví dụ dùng namespace **shop**, workload **frontend**, Service **payments**, Pod IP **10.244.2.15**, Service ClusterIP **10.96.12.34**, cổng Service **80**, cổng ứng dụng **8080**, hostname **payments.shop.svc.cluster.local** và các danh tính/đường dẫn giả định. Đây là **dữ liệu lab minh họa**, không đại diện CIDR hay chính sách triển khai thật. Các lệnh đọc thông tin và phép thử phải nằm trong namespace, cụm và workload được cấp quyền; các thao tác thay đổi proxy policy, mTLS hoặc iptables phải qua quy trình phê duyệt.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả các đường **application → outbound proxy → destination proxy → backend** và **application → backend trực tiếp**, cùng các biến thể ambient.
2. Phân biệt **IP/port đích mà ứng dụng yêu cầu**, **upstream mà proxy thật sự chọn** và **đích backend sau Service translation/NAT**.
3. Hiểu **sidecar injection, transparent interception, egress/inbound listeners, Envoy xDS, mTLS SPIFFE identity**, cùng sự khác biệt giữa sidecar và ambient ztunnel/waypoint.
4. Thiết kế phép thử qua **Service DNS**, **ClusterIP**, **PodIP**, **localhost** và một **đường không qua proxy đã được xác minh** mà không vô tình phá chính sách bảo mật.
5. Sử dụng **kubectl, istioctl** (nếu là Istio và được cài), proxy logs, metrics, route/EndpointSlice và packet capture để tách vấn đề.
6. Nhận diện lỗi do **No Route/No Healthy Upstream, upstream connect failure, mTLS authorization, retries, timeouts, L7 routing** và **CNI/NetworkPolicy/route**.
7. Viết kết luận có mức độ chắc chắn, đề xuất thay đổi tối thiểu và nghiệm thu ở đúng đường người dùng sử dụng.

## 2. Vì sao cùng một URL có thể đi qua nhiều lớp?

Trong môi trường **không có service mesh**, một client Pod có thể dùng DNS Service, Service VIP, dataplane của node rồi tới backend Pod:

~~~mermaid
flowchart LR
    A["App client"] --> D["Service DNS"]
    D --> S["ClusterIP / Service dataplane"]
    S --> B["Backend Pod socket"]
~~~

Trong mô hình **sidecar service mesh**, các kết nối có thể bị chặn và chuyển qua proxy:

~~~mermaid
flowchart LR
    A["Client application"] --> I["Outbound interception"]
    I --> E["Client sidecar proxy"]
    E --> N["Service/endpoint routing và CNI"]
    N --> P["Destination sidecar proxy"]
    P --> B["Backend application"]
    C["Mesh config/control plane"] -.-> E
    C -.-> P
~~~

Hai sơ đồ chỉ mô tả **logic**, không phải cam kết mọi packet đi qua cùng chuỗi IP hop. Sidecar có thể nhận traffic bằng iptables/nftables/CNI interception rồi **tự tạo kết nối upstream mới**. Khi ấy TCP connection của app tới proxy **không phải cùng TCP connection** với proxy tới backend. NAT, conntrack, tunnel và identity cũng có thể làm source/destination quan sát tại mỗi điểm khác nhau.

**Không có một đường “trực tiếp” duy nhất:** trực tiếp tới **PodIP** khác trực tiếp tới **application socket mà không qua proxy**, và cả hai khác **ClusterIP** do kube-proxy/eBPF xử lý. Phải định nghĩa cụ thể điều kiện “direct” trước khi so kết quả.

## 3. Bốn loại đường cần phân biệt

| Loại đường | Ví dụ logic | Có thể qua mesh? | Điều được kiểm tra |
| --- | --- | --- | --- |
| **A. Service DNS** | frontend → payments.shop.svc:80 | Có, cả L4/L7 tùy mesh | DNS, service discovery, proxy routing, backend |
| **B. Service VIP** | frontend → 10.96.12.34:80 | Có | Loại trừ một phần DNS; proxy và Service dataplane vẫn có thể tham gia |
| **C. Pod IP** | frontend → 10.244.2.15:8080 | **Có thể** | Truy cập một endpoint; không tự chứng minh bypass proxy |
| **D. Bypass thật đã xác minh** | Nguồn được phép → backend IP:port trên path không bị intercept | Không theo đúng phạm vi xác minh | L3/L4/backend app không chịu chính sách proxy ấy |
| **E. Backend local** | Trong backend → 127.0.0.1:8080 | Tùy listener/interception | App local health; chưa chứng minh source↔backend path |

**Điểm quan trọng:** so A, B, C, D chỉ có giá trị khi ghi **source identity/namespace/node, actual IP/port, HTTP Host/SNI, mTLS mode, request path, proxy presence và thời điểm**. Cùng một PodIP nhưng thay **Host** có thể khiến HTTP virtual host route khác; cùng một TLS IP nhưng thay **SNI** có thể chọn certificate khác.

## 4. Sidecar injection không đồng nghĩa mọi flow đều bị bắt

Trong một service mesh dạng sidecar, Pod có thể chứa:

~~~text
Pod frontend:
  container app
  container istio-proxy / Envoy (ví dụ)
  shared network namespace
  interception rules do init/CNI cấu hình

Pod payments:
  container payments-app
  container proxy sidecar
  shared network namespace
~~~

**Các container trong cùng Pod chia sẻ network namespace**, nhưng có process riêng, có thể khác quyền và filesystem. Interception có thể dùng **iptables REDIRECT, TPROXY, proxy CNI hoặc cơ chế khác tùy version/mesh**.

Những điều phải xác minh thay vì giả định:

- Pod thật sự có **proxy sidecar đang chạy/ready** không?
- Outbound/inbound traffic **đến port nào** bị intercept? Có exclude ports hoặc IP ranges không?
- Có **trafficLoopback exemptions**, UID/GID exemptions hay host network không?
- Có sử dụng **TLS origination**, HTTP CONNECT egress gateway hoặc waypoint không?
- Một phần traffic được xử lý theo **raw TCP** chứ không có HTTP parser?
- Có container chạy **hostNetwork: true** hoặc custom network setup khiến mô hình khác?

Không suy **“sidecar có mặt = tất cả traffic đều qua proxy”**, cũng không suy **“không có sidecar = không có mesh”** vì ambient hoặc node-level proxies có thể tham gia.

## 5. Ambient mesh: ztunnel và waypoint khác sidecar

Trong mô hình **ambient** của một số triển khai Istio:

~~~text
Client workload (không cần Envoy sidecar riêng)
   |
   v
node-level ztunnel / L4 secure overlay
   |
   +-- nếu workload/service dùng L7 waypoint:
   |      waypoint proxy → backend L4 destination path
   |
   +-- không dùng L7 waypoint:
          ztunnel/L4 path → backend
~~~

**Ztunnel** tập trung vào dataplane tầng kết nối, identity và mTLS cho ambient; **waypoint** xử lý chính sách/route L7 khi cấu hình cho traffic tương ứng. Đường thực phụ thuộc **namespace/workload enrollment, waypoint binding, service address, destination, source, CNI và policy**.

**Gọi PodIP trực tiếp không chứng minh bạn đã bypass ztunnel**. Ngược lại, gọi PodIP có thể **không đi qua cùng waypoint L7** như khi gọi Service identity, tùy cách waypoint được gắn/policy. Vì vậy khi so PodIP với Service FQDN phải báo chính xác **đang loại bỏ DNS, Service load balancing, waypoint route hay tất cả**.

Không dùng lệnh tắt ambient capture hoặc gỡ waypoint chỉ để “kiểm tra nhanh” trên production. Thao tác đó thay đổi cả identity và chính sách bảo mật của luồng.

## 6. Data plane và control plane là hai nguồn lỗi khác nhau

| Thành phần | Vai trò | Dấu hiệu cần đọc |
| --- | --- | --- |
| **Client application** | Tạo request và deadline | URL, proxy env, actual socket destination, status |
| **Client proxy/ztunnel** | Outbound interception, policy, upstream selection | listeners, clusters, routes, logs, errors |
| **Mesh control plane** | Phân phối cấu hình/endpoint/identity theo implementation | config convergence, xDS state, push errors |
| **Destination proxy/waypoint** | Inbound policy, mTLS, route/HTTP processing | downstream/upstream stats, access logs |
| **Kubernetes Service/EndpointSlice** | Backend addresses, ports, readiness | selector, ready endpoints, targetPort |
| **CNI/host dataplane** | Pod-to-Pod, VIP, routing, NAT, NetworkPolicy | route, flow/drop logs, packet capture |
| **Application backend** | TCP listener và business operation | bind IP/port, app logs, health, dependency |

**Control plane healthy chưa bảo đảm data plane có cấu hình mới.** Một proxy có thể bị **xDS stale**, chưa nhận endpoints mới hoặc có route config sai; một proxy đã nhận endpoints đúng vẫn có thể gặp CNI route failure. Cần đối chiếu **control-plane intended config ↔ effective config trong đúng proxy ↔ packet/log thực tế**.

## 7. Từ hostname đến upstream: ba địa chỉ khác nhau

Ví dụ frontend gọi:

~~~text
URL: http://payments.shop.svc.cluster.local:80/charge
DNS: payments.shop.svc.cluster.local → 10.96.12.34
Kubernetes Service VIP: 10.96.12.34:80
Backend Pod endpoint: 10.244.2.15:8080
Proxy outbound upstream: có thể chọn 10.244.2.15:8080 trực tiếp
Proxy inbound → app: 127.0.0.1:8080 hoặc PodIP:8080 tùy interception
~~~

**Không mặc định Envoy luôn kết nối tới ClusterIP**. Với cấu hình service discovery từ mesh, proxy có thể **load balance trực tiếp tới Pod endpoints**, bỏ qua Service VIP cho upstream, dù application URL trỏ tên Service. Ngược lại một số flow passthrough/TCP có thể dùng original destination hoặc đường node NAT. Quan sát **effective route, cluster và upstream host** mới xác định thực tế.

Nếu PCAP tại frontend thấy app mở socket tới địa chỉ khác với upstream host của Envoy, đó có thể là **hai TCP sessions do proxy termination**, không phải packet spoofing.

## 8. mTLS tạo khác biệt lớn giữa đường mesh và đường không proxy

Mesh có thể cấp workload identity (ví dụ **SPIFFE URI**) và thiết lập **mutual TLS** giữa proxies/tunnels. Khi đó:

- Client application có thể gửi **HTTP plaintext tới local sidecar** theo thiết kế, proxy mới dùng mTLS cho hop tới destination proxy.
- **Destination proxy** có thể yêu cầu client certificate/identity từ mesh.
- Một client “trực tiếp” không có mTLS identity có thể bị **từ chối TLS/authorization** dù IP route/TCP đều tốt.
- Khi mesh ở chế độ **STRICT mTLS**, thử một client ngoài mesh đến ứng dụng theo cách không được hỗ trợ **không phải phép thử công bằng** để đánh giá CNI; đó có thể là **từ chối đúng policy**.
- Nếu backend tự triển khai TLS ngoài mesh, còn có khả năng **TLS hai lớp** hoặc TLS origination; phải ghi rõ từng chặng và điểm terminate.

**Không tắt STRICT mTLS, tạo exception allow-all hoặc bỏ xác minh chứng thư** để “chứng minh mạng trực tiếp tốt”. Phép thử direct chỉ nên làm khi kiến trúc có sẵn nguồn được ủy quyền/mTLS identity tương ứng hoặc trong môi trường thử nghiệm tách biệt.

## 9. So request cùng ý nghĩa, không chỉ so lệnh curl

Ma trận gợi ý:

| Tên phép thử | Nguồn | Đích | Cần giữ giống |
| --- | --- | --- | --- |
| **M1: path qua mesh của người dùng** | frontend Pod đang lỗi | Service FQDN:servicePort | Method, path, Host, identity, headers, timeout |
| **M2: Service VIP** | Cùng frontend Pod | ClusterIP:servicePort | Host/SNI, protocol, payload |
| **M3: Direct endpoint address** | Cùng frontend Pod | PodIP:targetPort | Host/SNI, policy; **không mặc định bypass** |
| **M4: backend local** | Backend Pod | localhost:appPort | Cùng health/business path nếu hợp lệ |
| **M5: proxy-free controlled path** | Workload được phép không bị intercept | Backend endpoint tương ứng | Security identity & network policy theo thiết kế |

**M3 không phải M5.** M3 chỉ loại bỏ một phần discovery hoặc Service VIP selection; source sidecar, destination sidecar, ztunnel hoặc host-level interception vẫn có thể hoạt động. Để gọi M5 là “không qua proxy”, cần **bằng chứng về cấu hình capture và các proxy hop thực tế**, không chỉ đổi URL sang PodIP.

Khi so HTTPS bằng IP, đừng vô tình đổi **SNI, Host header và certificate validation**. Một số HTTP client có tùy chọn giữ URL hostname nhưng override IP; cần xác nhận proxy mode/HTTP CONNECT và endpoint thực trong log.

## 10. Xác định topology thật trước khi thử

Lệnh chỉ đọc trong namespace được cấp quyền:

~~~bash
kubectl -n shop get pods -o wide
kubectl -n shop get pod frontend-0 -o yaml
kubectl -n shop get svc payments -o yaml
kubectl -n shop get endpointslice -l kubernetes.io/service-name=payments -o yaml
kubectl -n shop get networkpolicy
~~~

**frontend-0** là placeholder, có thể không tồn tại; dùng tên Pod thật. Cần ghi **proxy sidecar containers, init containers, annotations/labels mesh enrollment, Service selector/port/targetPort, PodIP/node và EndpointSlice ready conditions**.

Không đọc toàn cluster **-A** hoặc xuất YAML chứa Secret/credentials ngoài phạm vi. **RBAC Forbidden** khác **resource NotFound**, và sidecar name/annotations phụ thuộc mesh/controller/phiên bản.

## 11. Xem Pod có sidecar hay không, nhưng không dừng ở container count

Ví dụ trên một deployment Istio sidecar:

~~~bash
kubectl -n shop get pod frontend-0 \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{end}'

kubectl -n shop get pod frontend-0 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name} ready={.ready} restarts={.restartCount}{"\n"}{end}'

kubectl -n shop describe pod frontend-0
~~~

Đối chiếu **image/container names**, trạng thái sidecar **Running/Ready**, proxy logs, annotations injection và network capture rules. Một Pod không có container tên **istio-proxy** vẫn có thể thuộc ambient mesh; một Pod có Envoy sidecar chưa chắc proxy đang intercept **port cụ thể** bạn điều tra.

Nếu proxy container đang **CrashLoopBackOff**, có thể app Pod chưa Ready hoặc inbound/outbound traffic không phục vụ đúng. Nếu proxy Running nhưng xDS route/cluster thiếu, vấn đề vẫn có thể ở proxy config. Nếu Pod đã terminate/recreate, phải ghép đúng **Pod UID, timestamp và proxy instance**; không lấy log từ replica khác để làm bằng chứng.

## 12. Xác định Service, EndpointSlice và ứng dụng backend

~~~bash
kubectl -n shop get svc payments -o wide
kubectl -n shop describe svc payments
kubectl -n shop get endpointslice -l kubernetes.io/service-name=payments -o yaml
kubectl -n shop get pods -l app=payments -o wide
~~~

Giải thích từng trường:

| Trường | Vai trò chẩn đoán |
| --- | --- |
| Service **port** | Port mà client dùng với DNS/VIP |
| Service **targetPort** | Port endpoint ứng dụng nhận |
| Pod **labels/selector** | Xác định Pod được Service chọn |
| EndpointSlice **addresses/ports** | IP/port backend thực, không nhất thiết giống ClusterIP |
| EndpointSlice **ready/serving/terminating** | Backend có được xem là phù hợp, có đang drain không |
| Pod **Ready condition** | Readiness từ app/kubelet/gates, không tự là L3 reachability |
| Pod **nodeName** | Phân biệt lỗi same-node/cross-node |
| **internalTrafficPolicy** | Có thể buộc chỉ dùng local endpoints theo Service |

Một **HTTP 503 no healthy upstream** có thể do **Service không có ready endpoints** chứ không phải Envoy không thể route một packet. Ngược lại, EndpointSlice ready=true không chứng minh Envoy đã nhận được endpoint update hoặc backend socket còn sống.

**Không nhầm Service port 80 với backend port 8080**. Nếu test PodIP:80 thất bại nhưng PodIP:8080 thành công, đó có thể là nhầm port chứ không phải Service mesh failure.

## 13. Đọc Service DNS và route IP thực từ client Pod

Khi container có công cụ:

~~~bash
kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'cat /etc/resolv.conf; getent hosts payments.shop.svc.cluster.local'

kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'ip route; ip -br address'
~~~

Nếu image thiếu **sh/getent/ip**, đây là giới hạn dụng cụ, không phải lỗi mạng. Có thể dùng app logs/metrics hoặc debug workflow được phê duyệt.

Trong sidecar mesh, **DNS có thể trả ClusterIP**, nhưng proxy nhận intercepted outbound request và chọn **Pod endpoint** qua xDS. Vì vậy cần ghi **DNS answer từ app**, **proxy upstream selection** và **packet tuple sau interception**. Nếu có **DNS capture/proxy**, DNS query có thể bị mesh giải quyết/thay đổi theo cấu hình, cần đọc kỹ DNS policy.

Một client gọi hostname ngắn trong namespace khác có thể trỏ **Service khác** theo search domain. Phải xác định namespace, cluster domain và FQDN thực; đừng quy “mesh route sai” khi app đang gọi service name sai.

## 14. Đi qua proxy không đồng nghĩa “proxy được dùng như HTTP_PROXY”

Hai cơ chế khác nhau:

1. **Transparent interception**: app vẫn kết nối tới FQDN/IP dự kiến; packet được chuyển sang proxy qua iptables/CNI hoặc dataplane khác.
2. **Explicit proxy configuration**: ứng dụng biết proxy qua **HTTP_PROXY/HTTPS_PROXY** hoặc sidecar/app-level proxy API; thường có HTTP CONNECT cho HTTPS.

Trong service mesh sidecar transparent, output **env | grep HTTP_PROXY** có thể trống mà traffic vẫn qua Envoy. Ngược lại, ứng dụng có HTTP_PROXY có thể gửi request tới một **corporate proxy ngoài mesh**, tạo đường thực khác.

**Không dump toàn bộ environment**: credentials/tokens có thể bị lộ. Ghi có hay không các biến proxy liên quan và giá trị đã redacted; đối chiếu remote socket destination, access logs và trace. Với gRPC, client library có thể diễn giải proxy env khác curl.

## 15. Envoy xDS: cấu hình mong muốn khác cấu hình đang có

Trong hệ sinh thái Istio/Envoy, proxy nhận các tập cấu hình xDS, gồm:

| Loại | Ý nghĩa khái quát | Khi lỗi |
| --- | --- | --- |
| **LDS** | Listener config và filters | Traffic vào proxy nhưng không có listener phù hợp |
| **RDS** | HTTP routes/virtual hosts | No route, route match sai Host/path |
| **CDS** | Upstream clusters | Cluster không tồn tại hoặc sai TLS/origination |
| **EDS** | Endpoint membership/health | Zero endpoints, stale backend IP |
| **SDS** | Secrets/certificates cho TLS/mTLS | Identity/certificate chưa cấp/không hợp lệ |

Các cấu hình có thể đến qua incremental/delta xDS và implementation/phiên bản khác nhau; bảng trên là **mô hình chẩn đoán**, không khẳng định mọi mesh đều dùng Envoy hoặc cùng công cụ. Istio có thể có config được sinh từ **VirtualService, DestinationRule, ServiceEntry, AuthorizationPolicy, PeerAuthentication** cùng resources Kubernetes.

Một config push mới trên control plane nhưng chưa được proxy client chấp nhận sẽ tạo divergence. Cần kiểm tra **status sync, effective listeners/routes/clusters/endpoints và logs xDS errors**, không chỉ đọc manifest dự kiến.

## 16. istioctl proxy-status và config theo đúng proxy, nếu dùng Istio

Ví dụ lệnh **chỉ đọc**, yêu cầu công cụ istioctl tương thích cluster version, RBAC và quyền mesh:

~~~bash
istioctl proxy-status
istioctl proxy-config listeners frontend-0.shop
istioctl proxy-config routes frontend-0.shop
istioctl proxy-config clusters frontend-0.shop
istioctl proxy-config endpoints frontend-0.shop
~~~

Cú pháp Pod reference và các cờ có thể khác theo phiên bản Istio; một số phiên bản dùng **-n shop** cùng Pod name, ví dụ:

~~~bash
istioctl proxy-config endpoints frontend-0 -n shop
~~~

**Không thực thi đồng loạt rồi kết luận từ output dài**. Với đúng service đang lỗi, tìm route/cluster của **payments.shop.svc.cluster.local**, port và endpoint IP/port thực. So:

- **Proxy sync status** (chỉ nói proxy có đồng bộ cấu hình từ control plane theo cơ chế tool).
- **Route match** với URL Host/:authority/path/protocol thực.
- **Cluster** mà route chọn: port, subset, TLS policy, load-balancing.
- **Endpoints**: có backend đúng/healthy và version/subset phù hợp không?
- **Secrets/certs**: identity/expiry/issuer nếu được quyền và không lộ khóa riêng.

**SYNCED không chứng minh request thành công**; vẫn có thể sai policy/route hoặc packet loss. **STALE** cũng chưa chỉ rõ loại tài nguyên gây lỗi, cần drill down.

## 17. Quan sát proxy logs và metric mà không giả định format cố định

Với sidecar Envoy trong Pod Istio, có thể đọc:

~~~bash
kubectl -n shop logs frontend-0 -c istio-proxy --tail=150 --timestamps
kubectl -n shop logs payments-0 -c istio-proxy --tail=150 --timestamps
~~~

Container names/Pod names giả định, phải chọn thật; **access logs có thể không được bật** hoặc dùng custom format. Việc không thấy access-log line **không chứng minh proxy không nhận request**; cần biết logging level, sampling, telemetry pipelines.

Các trường hay có giá trị (khi được cấu hình):

| Trường | Câu hỏi |
| --- | --- |
| Downstream remote address | Client mà proxy nhìn thấy là ai? Có NAT/sidecar không? |
| Requested server name / Host/:authority | Route/SNI có đúng đích? |
| Response code | 503/404/200 thực phát từ đâu? |
| **response_code_details / response_flags** | No route, upstream connection failure, local reply? |
| Upstream cluster/host | Request đã được chọn đến endpoint nào? |
| Upstream transport failure reason | TLS/reset/connection refused ở hop upstream? |
| Duration/upstream service time | Chậm ở proxy queue/connect/response hay backend? |
| Trace/request ID | Ghép app↔client proxy↔server proxy↔backend |

**Envoy response flags** như **NR** (No Route), **UH** (No Healthy Upstream), **UF** (Upstream Connection Failure), **UT** (Upstream Request Timeout), **UC** (Upstream Connection Termination) thường hữu ích trong các cấu hình Envoy, nhưng phải đọc **response_code_details và phiên bản proxy**; không suy flag xuất hiện trong mọi log/mesh hoặc dùng duy nhất một flag để khẳng định root cause.

## 18. Cách hiểu HTTP 503 theo nơi phát lỗi

| Nơi phát 503 | Có thể diễn giải | Bằng chứng bắt buộc |
| --- | --- | --- |
| **Frontend application** | Logic ứng dụng tự báo unavailable | App logs và request ID |
| **Client Envoy sidecar/waypoint** | No route/healthy upstream, connect timeout, policy | Proxy response flags/details, effective xDS |
| **Ingress/Gateway** | Upstream Service/backend không có hoặc route sai | Gateway logs/routes/endpoint state |
| **Server sidecar** | Authorization/TLS/upstream app connect failure | Server proxy logs/transport reason |
| **Backend app** | Dependency/pool/overload lỗi | App logs, status payload |

Một client thấy HTTP 503 không thể kết luận **“Service mesh lỗi”** nếu chưa biết **response origin**. Với mTLS policy deny, proxy có thể trả 403 hoặc reset/connection error tùy giao thức/chính sách/version; không gắn cứng một status cho mọi trường hợp.

Nếu TCP chưa established, HTTP status 503 có thể đến từ proxy trung gian khác; hãy tìm response source bằng log/trace/header có kiểm chứng, không chỉ dựa vào một header do client có thể giả mạo.

## 19. So từng kết nối TCP khi proxy terminate và mở kết nối mới

~~~text
App client  -- TCP #1 -->  local/client proxy
Client proxy -- TCP #2/mTLS --> destination proxy / waypoint
Destination proxy -- TCP #3 --> backend app
~~~

Số phiên thực không cố định; HTTP/2/gRPC có thể **multiplex nhiều streams trên một upstream connection**; proxy có thể connection pooling, retry/failover hoặc direct passthrough.

Trong packet capture:

- **TCP sequence numbers** của TCP #1, #2, #3 không cần giống nhau.
- Source IP/port tại backend có thể là proxy/sidecar/ztunnel, không phải app client.
- TLS handshake có thể nằm giữa proxies dù app local gửi HTTP plaintext.
- **TCP retransmission** phải đánh giá trong cùng 5-tuple/session, không ghép seq giữa các connections.
- Một HTTP request có thể tạo **nhiều upstream attempts** nếu retry, trong khi app chỉ gửi một logical request.

Do đó, khi điều tra “mất gói” phải xác định **hop có TCP retrans** trước khi kết luận mạng nền nào hỏng.

## 20. Phân biệt lỗi proxy selection với kết nối upstream

Từ log/metrics cùng một request:

~~~text
T0: app gửi GET /charge tới payments.shop.svc:80
T1: outbound proxy nhận và chọn cluster payments|80
T2: chọn upstream 10.244.2.15:8080
T3: upstream connect timeout / TLS handshake failure
T4: proxy trả 503 cho app
~~~

**Nếu T1/T2 có nhưng T3 lỗi**, route đã match ở một mức độ nào đó; ưu tiên proxy→upstream TCP/mTLS/policy/CNI. **Nếu proxy báo No Route ở T1**, chưa có bằng chứng packet từng được thử gửi đến backend; ưu tiên HTTP Host, VirtualService/HTTPRoute, xDS route. **Nếu upstream connect thành công, backend trả 503**, ưu tiên backend/dependency, không chỉnh CNI ngay.

Đối chiếu với client call **PodIP** chỉ hữu ích khi biết client proxy có chọn **cùng cluster/policy** hay route khác. Một PodIP request có thể đi qua **PassthroughCluster/OriginalDestination** mà Service FQDN request đi qua named cluster; vì vậy kết quả khác có thể do **routing policy khác**, không phải sự tồn tại/không tồn tại của proxy.

## 21. Chọn cách thử “trực tiếp” an toàn và xác nhận nó thật sự không qua proxy

**Một phép thử trực tiếp có kiểm soát** cần thỏa ít nhất:

1. **Nguồn và đích được ủy quyền** theo security policy, không tự tạo workload để vượt NetworkPolicy.
2. **Đường capture/interception được biết**: mesh enrollment, sidecar/ambient, IP/port exclusions, policy và gateway/waypoint.
3. **Bằng chứng từ proxy telemetry/packet** rằng request thử **không đi qua proxy hop đang cần loại trừ** (theo phạm vi và độ tin cậy của telemetry).
4. **mTLS/identity** được đối xử đúng: nếu destination yêu cầu mesh identity, thử không có identity có thể bị chặn đúng thiết kế.
5. **Same endpoint/protocol/Host/SNI/payload** trong khả năng có thể; ghi những điều không so sánh được.

### Ba mức độ chứng minh

| Phép thử | Điều đã loại trừ | Điều chưa loại trừ |
| --- | --- | --- |
| Đổi Service FQDN sang **Pod IP** từ Pod mesh | DNS/VIP discovery một phần | **Client proxy và server proxy** vẫn có thể intercept |
| Gọi trực tiếp từ **Pod backend tới localhost** | Đường liên node, phần lớn Service discovery | App local có thể bị intercept đặc biệt, không đại diện remote path |
| Từ **non-mesh test source được phép**, tới app backend theo đường xác minh proxy-free | Proxy phía nguồn và những proxy được xác minh không có trên path | Security/mTLS khác, policy/source identity/namespace có thể khác |

Khi so hai kiểu traffic khác source identity hoặc security context, **không thể kết luận chính xác chỉ vì một path pass còn path khác fail**. Đây là phép thử **khoanh phạm vi**, không phải phép thử một biến nếu còn nhiều yếu tố thay đổi.

Trong production dùng STRICT mTLS, nên ưu tiên **so proxy logs/metrics và route/capture ở từng hop** trước; một direct test không được ủy quyền có thể tạo thêm false negative hoặc vi phạm chính sách. Nếu cần bypass thật, thiết kế một **lab cô lập** với exception giới hạn, người chịu trách nhiệm và rollback.

## 22. Cách kiểm chứng interception thay vì tin vào nhãn injection

Nguồn dữ liệu khả dụng tùy mesh:

- **Pod spec/status** cho sidecar, injection metadata, startup order.
- **Mesh data-plane proxy configuration** cho listeners và transparent/original-destination routing.
- **CNI/ambient enrollment** và policy cho nguồn/đích tương ứng.
- **Application socket**: connect target trước khi interception, nếu telemetry app ghi.
- **Proxy access log/metrics**: request ID, downstream/upstream, route/cluster và timestamp.
- **Packet capture**: TCP flows tại Pod/node/waypoint theo đúng điểm, nhận biết redirection/NAT và mTLS.
- **NetworkPolicy/host firewall** và Service dataplane để loại trừ chặn ở mạng nền.

Lệnh Linux **chỉ đọc** khi có quyền phù hợp, trên đúng network namespace:

~~~bash
ip -br address
ip route
ss -lntp
sudo iptables -t nat -S
sudo nft list ruleset
~~~

**Không mặc định iptables -t nat -S trên host mô tả rules trong Pod network namespace**; cần biết mesh CNI cài rules ở đâu, backend iptables/nftables, ambient/eBPF và quyền namespace. Đọc các bảng này có thể đưa nhiều thông tin security nhạy cảm, hạn chế output. Không dùng **iptables -F, nft flush** hoặc **nsenter/privileged containers** không được phê duyệt.

## 23. Packet capture ở những điểm nào để đối chiếu?

~~~text
A: Application client socket / namespace
    |
B: Client proxy outbound hoặc ambient ztunnel
    |
C: Node egress/underlay, network tunnel, firewall
    |
D: Waypoint / destination proxy inbound
    |
E: Backend application listener
~~~

Mỗi điểm có thể nhìn:

| Điểm | Điều có thể thấy | Chú ý |
| --- | --- | --- |
| **A** | App gọi Service IP/name và TCP source port | Transparent interception có thể làm packet được chuyển tại namespace |
| **B** | Proxy downstream stream và upstream connection | HTTP/2 multiplexing, mTLS origination |
| **C** | TCP/mTLS encrypted traffic, NAT/overlay headers | Không giải HTTP payload chỉ từ PCAP không có keys |
| **D** | Upstream proxy nhận kết nối, policy/identity decision | Có thể là ztunnel L4 hoặc waypoint L7 |
| **E** | Request/app response và peer theo kiến trúc | Peer có thể là proxy/loopback, không phải client thật |

Khi nghi packet loss, capture **hai phía của hop nghi vấn** trong cùng time window, so 5-tuple/seq/ACK cho **cùng TCP connection**. Nếu proxy terminate TCP, ghép qua **trace ID, timestamps và proxy flow logs**, **không ghép TCP sequence numbers giữa các hops**.

**Bắt gói có thể thu cookies, tokens, PII hoặc TLS handshake identifiers.** Chỉ capture flow được cấp quyền, giới hạn độ dài/time, lưu ở vị trí bảo mật và ghi rõ capture drops, interface/namespace, đồng hồ và offload. Không mở Envoy admin port ra Internet hoặc bật full payload logging khi chưa có quy trình.

## 24. Phân biệt mTLS handshake lỗi với TCP route lỗi

Một chuỗi sự kiện minh họa:

~~~text
Client proxy chọn upstream 10.244.2.15:150xx
TCP SYN/SYN-ACK/ACK: hoàn tất
TLS handshake: thất bại xác minh peer identity / trust
Proxy trả 503/connection reset cho app
~~~

Ở đây TCP path có bằng chứng hoạt động ít nhất tới peer proxy; **không kết luận CNI mất packet** chỉ vì application request fail. Cần xem:

- **PeerAuthentication / mTLS mode** phía đích theo phạm vi workload/port.
- **DestinationRule / client TLS origination** phía client có đúng mode/SNI không.
- **SPIFFE identity/service account/namespace/trust domain**, cert expiry/rotation và CA trust.
- **AuthorizationPolicy** và policy engine rule match (identity, source namespace, method/path).
- Thời điểm **cert rotation**, xDS/SDS secret convergence, proxy clock skew.
- Nếu app tự TLS, điểm **mTLS termination và backend TLS** có đang hiểu sai cổng/protocol không?

**TLS alert vs HTTP 403 vs TCP timeout** khác nhau. TLS fail sau handshake initiation nói đã đi qua một phần L3/L4; 403 cho thấy policy/L7 deny ở một proxy hoặc app; timeout có thể ở route/policy/peer hoặc timeout do proxy. Cần xác định **ai phát lỗi**.

## 25. AuthorizationPolicy khác NetworkPolicy

| Chính sách | Trọng tâm | Khi không match có thể |
| --- | --- | --- |
| **Kubernetes NetworkPolicy** | L3/L4 theo Pod/namespace/port trong CNI hỗ trợ | Drop/deny network traffic, TCP timeout |
| **Mesh AuthorizationPolicy** | Workload identity, namespace, HTTP method/path/JWT/ports theo mesh | HTTP 403, RBAC denied hoặc connection termination |
| **mTLS PeerAuthentication** | Yêu cầu hoặc chế độ mTLS peer | TLS handshake fail, reject/close |
| **Routing VirtualService/HTTPRoute** | Host/path/header, destinations, retries/timeouts | No route, wrong upstream, 404/503 |

Một request có thể bị **NetworkPolicy** chặn trước khi đến proxy, hoặc qua L3/L4 nhưng bị **mesh authorization** từ chối. **Không mở NetworkPolicy để chữa RBAC policy deny** khi proxy logs đã chỉ ra decision của AuthorizationPolicy.

Mesh policies có scope cụ thể và ưu tiên/semantics riêng theo implementation; không áp một quy tắc chung “policy nào đặt trước thắng” cho mọi resource. Xem actual effective policy cho đúng workload/service account và traffic type.

## 26. Route HTTP/1.1, HTTP/2, gRPC và TCP có cách match khác nhau

Mesh proxy có thể phân biệt:

- **HTTP/1.1 Host** hoặc **HTTP/2 :authority**;
- **URL path và method**, header và cookie;
- **TLS SNI** khi sniffing/passthrough;
- **service port protocol naming/AppProtocol** hoặc explicit protocol selection;
- **raw TCP** khi không decode HTTP;
- **gRPC service/method** trên HTTP/2 và **grpc-status** trong trailers.

Vì vậy:

~~~text
Service FQDN /charge: proxy chọn route subset v2, timeout 3 s
PodIP /charge với Host khác: proxy chọn passthrough/original destination
Service FQDN /health: proxy chọn route khác, trả 200
~~~

**Một HTTP 200 cho /health không chứng minh route /charge đúng**. **PodIP request thành công không chứng minh app route Service FQDN hỏng vì mTLS**; còn có Host, SNI, HTTP version, retries, destination subset và proxy config.

Với gRPC, **HTTP 200 có thể đi kèm grpc-status khác 0**; hãy đọc trailers và method path. Nếu proxy không nhận diện HTTP/2/gRPC đúng, có thể chuyển kiểu xử lý hoặc timeout không mong muốn; xác minh protocol config tại từng hop.

## 27. Retries, timeouts và circuit breakers có thể làm sự cố “trông giống mạng”

Giả sử một logical request:

~~~text
App request deadline = 5 s
Client proxy attempt #1 → backend Pod A: connect failed
Client proxy attempt #2 → backend Pod B: success HTTP 200
App nhìn thấy HTTP 200 sau 750 ms
Proxy metrics ghi một upstream connect failure
~~~

Nếu chỉ đọc app logs, lỗi tạm thời bị che. Nếu chỉ đọc proxy connect_fail, có thể báo outage sai vì retry thành công. Cần ghi **logical operation vs attempts**, retry count, upstream hosts, timeout budgets và end-to-end latency.

Các cơ chế:

| Cơ chế | Dấu hiệu | Rủi ro khi chỉnh bừa |
| --- | --- | --- |
| **Request timeout/per-try timeout** | Proxy trả timeout trước backend response | Tăng timeout có thể làm queue tăng, che chậm |
| **Retries** | Nhiều upstream attempts cho một request | Retry storm, duplicate side effects nếu non-idempotent |
| **Circuit breaker/connection pool limit** | Pending overflow, UO/outlier events tùy Envoy | Nới giới hạn có thể quá tải backend |
| **Outlier detection** | Backend bị tạm eject khỏi pool | Ejection quá nhạy khiến thiếu healthy endpoints |
| **Locality routing/subsets** | Chỉ một region/version bị lỗi | Thay policy có thể đổi đường dữ liệu hoặc compliance |

**Đừng bật retry rộng cho POST/charge không idempotent** để “hết 503” nếu backend có side effects; cần idempotency key và business semantics. Trong mesh, một lỗi có thể trở nên ngẫu nhiên theo backend selection thay vì luôn tái hiện.

## 28. L7 errors không nhất thiết là Service mesh hỏng

Một lỗi có thể xảy ra sau khi tất cả hop network đã thành công:

~~~text
Frontend -> Envoy outbound: OK
Envoy outbound -> Envoy inbound: mTLS OK
Envoy inbound -> payment app: TCP OK
payment app -> DB: timeout
payment app -> Envoy inbound: HTTP 503
Envoy outbound -> frontend: HTTP 503
~~~

**Response origin là payment app**, nguyên nhân cần tiếp tục khoanh ở dependency DB/application. Không sửa Envoy route hay CNI nếu proxy upstream connection và backend request log đã chứng minh app trả 503.

Để phân biệt, cần correlation ID xuyên các hops và **application dependency trace**. Nếu proxy logs hiển thị response code 503 nhưng upstream response flags trống/normal, phải đối chiếu **upstream HTTP response** thay vì mặc định đây là local proxy reply.

## 29. Service mesh có thể làm xấu hoặc che tail latency

Đo **end-to-end latency** cùng với các stage:

| Stage | Nguồn đo gợi ý |
| --- | --- |
| DNS & client scheduling | Application HTTP client metrics |
| App → local proxy | Client proxy downstream timings, app connect |
| Proxy queue/route/cluster selection | Envoy stats/trace |
| Proxy → upstream connect/mTLS | Upstream connect metrics, TLS errors |
| Destination proxy → application | Inbound proxy metrics, backend logs |
| Backend business logic/dependencies | Distributed trace, application timings |
| Response retries/body transfer | Proxy attempt logs, TCP RTT/retrans |

**p99(total) − p99(proxy) không phải p99(application)** vì percentile không cộng trừ tuyến tính. So **cùng request ID/trace** để xác định critical path. Khi mesh retry, một request ứng dụng có thể phát sinh nhiều TCP/TLS attempts nên số metric samples ở proxy **khác** denominator end-to-end của client.

Một Service có p99 ổn từ proxy metrics nhưng client vẫn timeout có thể do **requests không tới proxy** hoặc bị loại khỏi metric; cần client attempts, errors/deadlines và observability gaps.

## 30. Thu lệnh thử và response ở đúng nguồn, không thay đổi config

Nếu image có công cụ curl và người điều tra được phép:

~~~bash
kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v --connect-timeout 3 --max-time 10 http://payments.shop.svc.cluster.local:80/health'

kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v --connect-timeout 3 --max-time 10 http://10.96.12.34:80/health'

kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v --connect-timeout 3 --max-time 10 http://10.244.2.15:8080/health'
~~~

**Ba lệnh dùng HTTP để minh họa**, có thể có Host header khác nhau và do đó **chưa phải thí nghiệm một biến** với routing L7. Khi cần so route, cấu hình Host phù hợp hoặc công cụ cho phép giữ hostname; với HTTPS còn phải giữ **SNI và certificate validation**.

Ví dụ cưỡng bức HTTP Host giống nhau (trên endpoint được phép):

~~~bash
kubectl -n shop exec frontend-0 -c app -- \
  sh -c 'curl -v -H "Host: payments.shop.svc.cluster.local" --connect-timeout 3 --max-time 10 http://10.244.2.15:8080/health'
~~~

**Không xem lệnh cuối là bypass proxy.** Nó chỉ làm HTTP Host giống request qua Service khi protocol cho phép; không bảo đảm cùng cluster/subset, identity, TLS, dataplane hay backend policy.

## 31. Tình huống A — Pod IP thành công nhưng Service FQDN bị No Route

**Bối cảnh giả định:** frontend gọi **http://payments.shop.svc:80/charge** nhận HTTP 404 hoặc 503 từ client Envoy. Cùng frontend gọi **http://10.244.2.15:8080/charge** với Host khác lại thành công.

~~~text
Frontend app:
  Service FQDN: 503
  PodIP: 200
Client Envoy:
  Service request: response_code_details=route_not_found
  PodIP request: route=passthrough / original destination
~~~

**Cơ chế:** hai request khớp **hai routes/clusters khác nhau** trong proxy. PodIP có thể **vẫn qua Envoy** nhưng đi theo passthrough logic. Vì thế kết quả không chứng minh proxy bị bypass hay Service dataplane làm mất packet.

**Cần đối chứng:** giữ Host/:authority, method/path, xác định outbound listener/route match, VirtualService/HTTPRoute và effective RDS. Kiểm tra proxy version/config sync trước khi đề xuất sửa route. Nếu Service request chưa chọn được upstream, **không có bằng chứng Pod backend nhận packet đó**.

## 32. Tình huống B — No Healthy Upstream vì readiness

**Bối cảnh:** payments Pods Running nhưng 0/1 Ready. EndpointSlice có addresses nhưng **ready=false**; client proxy trả **503 UH / no healthy upstream**.

~~~text
Pod phase: Running
Pod Ready: False
Readiness probe: /ready → HTTP 503
EndpointSlice: endpoints ready=false
Envoy cluster: 0 healthy endpoints
~~~

**Cơ chế trực tiếp:** proxy không có endpoint đủ điều kiện theo Service/mesh discovery. **Chưa quy CNI**: application vẫn khởi tạo cache/DB và readiness gate có thể khiến Service không xuất bản ready backend.

**Bước tiếp:** app logs, kubelet probe Events, dependencies, EndpointSlice và xDS EDS state. Nếu EndpointSlice đã ready nhưng Envoy còn zero healthy, chuyển sang config convergence/discovery; không nhầm hai nguyên nhân.

## 33. Tình huống C — EndpointSlice cập nhật nhưng xDS proxy còn stale

**Bối cảnh:** Deployment vừa rollout, EndpointSlice đã trỏ PodIP mới và ready=true. Client proxy vẫn chọn **PodIP cũ**; các TCP attempts tới địa chỉ này timeout.

**Quan sát minh họa:**

~~~text
10:00:00 Pod cũ terminating
10:00:05 EndpointSlice chỉ còn Pod mới 10.244.2.15:8080
10:00:07 Client Envoy upstream_host: 10.244.1.11:8080 (địa chỉ cũ)
10:00:09 Proxy xDS status: stale/not synced hoặc EDS update error
~~~

**Cơ chế ứng viên mạnh:** dữ liệu discovery/control plane chưa đồng bộ tới proxy theo thời gian sự cố. **Không đủ chỉ xem EndpointSlice hiện tại** và nói kube-proxy chắc chắn sai.

**Đối chiếu:** Envoy effective EDS, xDS stats/logs, proxy connectivity tới control plane, EndpointSlice update timestamps, namespace/service configuration. Nếu cần resync/restart proxy, thực hiện theo runbook đã kiểm tra blast radius, không restart tất cả mesh proxies theo phỏng đoán.

## 34. Tình huống D — mTLS STRICT từ chối kết nối “direct” không có mesh identity

**Bối cảnh:** frontend có sidecar và gọi Service FQDN thành công qua mTLS. Một debug Pod ngoài mesh thử tới **payments PodIP:8080** bị reset/handshake failure.

**Phán đoán sai:** “PodIP không đi được nên CNI lỗi”. **Giả thuyết thực tế:** destination sidecar/ztunnel yêu cầu workload identity/mTLS; debug Pod không có identity tương ứng. Nếu nguồn debug chưa được phép theo AuthorizationPolicy, phép thử trực tiếp **phải thất bại theo thiết kế**.

**Cần xem:** mTLS effective mode, source service account/trust domain, TLS handshake/peer identity, authorization logs, NetworkPolicy và endpoint backend. Không tự đổi **PeerAuthentication STRICT → PERMISSIVE** chỉ để có HTTP 200. Một phép thử mạng nền phải được thiết kế an toàn trong lab hoặc có nguồn identity được ủy quyền.

## 35. Tình huống E — AuthorizationPolicy deny dù TCP và mTLS thành công

**Bối cảnh:** một request từ service account **reports-sa** tới **/charge** bị HTTP 403. Client sidecar vẫn thiết lập mTLS với destination proxy, proxy destination log ghi **RBAC denied**; request từ **frontend-sa** được cho phép.

**Cơ chế:** mesh L7/L4 authorization rule theo workload identity/path/source, không phải TCP packet loss. Nếu đọc NetworkPolicy mà không thấy rule DROP, đừng kết luận firewall chưa cho phép. Trái lại, mesh authz deny có thể xảy ra **sau khi L3/L4 thành công**.

**Xác minh:** effective AuthorizationPolicy ở workload/namespace, JWT/identity, HTTP method/path, response origin và proxy logs. **Không gỡ toàn bộ policy** để thử; đề xuất rule tối thiểu cho đúng source/service/method có phê duyệt.

## 36. Tình huống F — Destination app không listen đúng port mà proxy đã chọn

**Bối cảnh:** payments app thực listen **0.0.0.0:9090**, nhưng Service targetPort/mesh endpoint config chọn **8080**. Client Envoy có route, endpoint healthy metadata và kết nối upstream bị refused.

~~~text
Client proxy route: payments cluster -> 10.244.2.15:8080
Backend Pod socket: LISTEN 0.0.0.0:9090
Client proxy: upstream connect error / reset before response
Application local: http://127.0.0.1:9090/ready -> 200
~~~

**Cơ chế:** sai backend port/app listener, không cần packet loss hay lỗi DNS để giải thích. Kiểm tra Service targetPort, named containerPort, EndpointSlice port, app process socket, destination sidecar inbound redirect và logs.

**Không sửa** bằng cách mở NetworkPolicy toàn mạng hoặc tăng retry; đưa route/targetPort về đúng hợp đồng ứng dụng sau khi xác minh rollout và port ownership.

## 37. Tình huống G — VirtualService chọn subset v2 nhưng không có endpoint

**Bối cảnh:** Service payments có 10 ready endpoints, tất cả Pod labels **version=v1**. Một HTTP route theo header **x-canary: true** chỉ gửi tới **subset v2**; DestinationRule định nghĩa subset v2 bằng **version=v2**.

~~~text
GET /charge bình thường: HTTP 200 qua subset v1
GET /charge với x-canary: true: 503 no healthy upstream
Kubernetes Service: 10 ready endpoints
Envoy cluster cho subset v2: 0 endpoints
~~~

**Cơ chế:** toàn Service có endpoints nhưng **route-subset được chọn không có endpoint**. Việc thấy EndpointSlice có 10 ready Pod không phủ nhận lỗi proxy route. Cần xem **VirtualService/route match, DestinationRule subsets/labels và effective Envoy cluster endpoints**.

**Không chuyển mọi request về v1 tùy tiện** nếu canary gắn với hợp đồng/API riêng; xem rollout owner, traffic split và test cases rồi thay route có kiểm soát.

## 38. Tình huống H — Retry storm làm p99 tăng dù phần lớn request trả 200

**Bối cảnh:** 5% upstream attempts timeout; Envoy tự retry hai lần. App metrics ghi HTTP success rate cao nhưng **p99 request latency** tăng và DB backend có tải gấp đôi.

**Phân tích:** kết nối proxy có thể đang che mất lỗi attempt. Không kết luận “mạng sạch” chỉ vì client nhận 200; cũng không quy tất cả p99 tăng cho RTT mạng khi proxy queue/retry delay, circuit breaking và backend load cùng thay đổi.

**Bằng chứng:** logical request ID, proxy attempt count, per-try timeout, upstream connect failures, backend selected, queue depth và total latency distribution. Xác định request có **side effect** hay không trước khi thay đổi retry policy.

**Khắc phục có thể:** giải nguyên nhân upstream, giảm retry amplification, retry budget/backoff và idempotency theo thiết kế; không tăng timeout/retry vô hạn.

## 39. Tình huống I — Cross-node CNI lỗi và mesh chỉ làm lộ triệu chứng

**Bối cảnh:** frontend sidecar ở Node A gọi payments sidecar ở Node B timeout. Một client Pod đã được phép thử **direct PodIP** trên cùng node A tới backend Pod trên B cũng timeout; backend local health bình thường. Packet capture Node A có SYN, Node B không thấy SYN.

**Hướng điều tra:** underlay route/overlay encapsulation, CNI, network ACL, MTU, packet capture location và dropped packets. Mesh proxy báo upstream connect timeout **có thể là nạn nhân của lỗi mạng nền**, không phải root cause.

**Không kết luận hop cụ thể** nếu chỉ có Node A và Node B captures: NIC offload, filter, clock/namespace và overlay decapsulation có thể che packet. Đối chiếu network flow logs hoặc capture/counters trên chặng giữa theo quyền.

## 40. Tình huống J — Ambient ztunnel vẫn xử lý khi gọi PodIP

**Bối cảnh:** namespace shop đã tham gia ambient mesh. Client gọi **payments Service FQDN** qua waypoint L7, nhận HTTP 403 vì policy HTTP method; gọi **PodIP** được HTTP 200 trong một phép thử không có Host giống nhau.

**Sai lầm:** “PodIP đã bypass toàn bộ mesh”. **Có thể** flow PodIP chỉ **không đi cùng waypoint L7 route**, nhưng vẫn qua **ztunnel/L4 mTLS**; hoặc có khác biệt policy identity/Host/waypoint enrollment.

**Cần chứng minh:** nguồn/đích ambient enrollment, waypoint association, ztunnel flow logs, waypoint access logs, effective policies, HTTP Host/SNI và đường capture. Chỉ khi biết proxy hops thật mới mô tả là bypass **waypoint**, **ztunnel** hay chỉ **Service discovery**.

**Không tắt waypoint hoặc ztunnel** để “kiểm tra direct” trên production; điều đó thay đổi cả enforcement và trải nghiệm của các workloads khác.

## 41. Tình huống K — Một Pod không được sidecar inject khi destination yêu cầu mTLS

**Bối cảnh:** một replica frontend mới bị thiếu proxy do annotation/injection policy khác, trong khi namespace có mesh enrollment kiểu sidecar. Replica có app process Running nhưng các requests tới payments STRICT mTLS bị reset; replicas có proxy hoạt động.

**Chứng cứ:** Pod spec/status sidecar, admission mutation annotations, app/outbound errors, mTLS peer handshake và workload identity. **Một Pod thiếu sidecar không tự là lỗi**, vì ambient/mode ngoại lệ có thể giải thích; cần xác định intended mesh mode trước.

**Hướng khắc phục:** sửa injection/enrollment config tại nguồn cấu hình có phê duyệt, rollout an toàn; không hạ destination mTLS để cho một Pod sai cấu hình truy cập.

## 42. Tình huống L — Ingress gateway trả 503 nhưng in-cluster path khỏe

**Bối cảnh:** frontend Pod gọi **payments.shop.svc:80** thành công. Client Internet qua **api.example.test/charge** nhận 503 tại ingress gateway.

**Điều tra:** gateway listener, Gateway/HTTPRoute/VirtualService host/path, TLS SNI, certificate, service backend reference, upstream gateway cluster, ingress proxy telemetry và request ID. EndpointSlice ready có thể đúng, nhưng **gateway route** hoặc **auth policy** lại khác đường từ frontend.

**Không sửa** outbound sidecar hoặc CNI chỉ vì ingress 503. So endpoint upstream do gateway chọn, TLS termination và các headers chuyển tiếp; một chặng thành công không chứng minh chặng khác.

## 43. Tình huống M — Egress registry policy gây lỗi khi gọi dịch vụ ngoài cluster

**Bối cảnh:** frontend trong mesh gọi **https://partner.example.test**. DNS public trả địa chỉ đúng, host/node có route tới Internet, nhưng client proxy trả lỗi outbound vì destination **không có service registry entry phù hợp** hoặc bị egress policy chặn.

**Giả thuyết:** trong một số cấu hình Istio, outboundTrafficPolicy có thể giới hạn chỉ các destinations được đăng ký (thường gọi **REGISTRY_ONLY**); ServiceEntry/egress gateway/AuthorizationPolicy cũng có thể điều hướng hoặc ngăn lưu lượng. Không mặc định mọi cluster đều dùng chế độ này.

**Chứng cứ:** effective proxy cluster/route, mesh outbound policy, ServiceEntry host/port/protocol, DNS answer, egress gateway logs và proxy response details. Không bật **ALLOW_ANY** toàn mesh để “sửa mạng”; đó là thay đổi phạm vi kết nối và chính sách bảo mật lớn.

## 44. Tình huống N — TLS origination sai và TLS hai lớp

**Bối cảnh:** ứng dụng gửi **HTTPS** tới payments:443, nhưng mesh policy lại TLS-originate một kết nối đã được ứng dụng mã hóa theo cách không tương thích. Client nhận TLS alert/HTTP error trong khi TCP path tốt.

**Cơ chế ứng viên:** proxy sử dụng sai TLS origination mode, SNI/ALPN, upstream port/protocol hoặc destination yêu cầu TLS theo hợp đồng khác. Trong hệ thống khác, **HTTP app → sidecar mTLS → destination proxy → HTTPS backend** có thể đúng thiết kế; phải vẽ rõ chặng.

**Cần đo:** app request scheme, listener/protocol detection, DestinationRule tls mode, SNI, certificate chain/SAN, ALPN, destination sidecar/app SSL termination, TLS handshake errors. Không dùng **curl -k** hoặc tắt certificate validation làm cách khắc phục.

## 45. Tình huống O — gRPC HTTP/2 đi qua proxy nhưng status ứng dụng lỗi

**Bối cảnh:** gRPC client và destination proxy thiết lập HTTP/2 tốt; proxy response HTTP status 200 nhưng trailers chứa **grpc-status: 14**. Một tester chỉ nhìn HTTP 200 báo service khỏe.

**Kết luận đúng:** **grpc-status=14** là UNAVAILABLE và RPC thất bại theo ứng dụng, dù HTTP/2/TCP có thể vẫn kết nối. Cần ghép service/method **:path**, **:authority**, gRPC deadline, proxy upstream resets/retries, headers/trailers và backend application logs.

Nếu gRPC bị phân loại thành raw TCP hoặc upstream hạ HTTP/2 không phù hợp, RPC có thể lỗi tại proxy; nhưng phải đối chiếu protocol selection/ALPN và logs trước khi quy service mesh.

## 46. Tình huống P — NetworkPolicy chặn source Pod dù destination proxy khỏe

**Bối cảnh:** proxy/config ở payments đã synced, EndpointSlice có ready endpoints. Client namespace **reports** không kết nối được PodIP:8080 hoặc Service VIP, trong khi frontend namespace shop đều kết nối tốt. CNI flow logs cho thấy policy drop từ source reports trước destination.

**Cơ chế trực tiếp:** L3/L4 source policy. Envoy của destination có thể **không có access log** vì packet chưa đến; điều này không chứng minh proxy log pipeline hỏng. Cần xác minh NetworkPolicy ingress/egress của hai đầu, labels, CNI implementation, IP/port sau Service translation và node path.

**Đề xuất:** chỉ mở đúng source identity/namespace/port khi được owner chấp thuận; không xóa tất cả NetworkPolicies hoặc bật allow-all để so.

## 47. Ma trận bằng chứng: xác định proxy đã xử lý tới đâu

Không chỉ hỏi “mesh có lỗi không?”, hãy xác định **từng chặng** đã hoàn thành:

| App client | Client proxy | Proxy→destination | Backend | Kết luận tạm thời |
| --- | --- | --- | --- | --- |
| DNS không trả IP | Không có log | Chưa có attempt | Không có request | DNS/name/client config, chưa đủ quy mesh |
| Gửi request | No Route, không chọn cluster | Chưa phát upstream | Không có request | L7 route/xDS config |
| Gửi request | Chọn cluster, zero healthy endpoints | Không chọn Pod | Không có request | EndpointSlice/EDS/subset/outlier |
| Gửi request | Chọn endpoint, connect timeout | SYN/return path hoặc proxy peer lỗi | Không nhận | L3/L4/policy/mTLS cần tách |
| Gửi request | TCP upstream được, TLS fail | TLS alert/cert mismatch | Có thể không nhận app request | mTLS/SNI/SDS/trust/policy |
| Gửi request | Proxy HTTP 403 RBAC | Destination policy deny | Không nhận app request | Mesh authz đúng hoặc sai policy |
| Gửi request | Upstream HTTP 503 | TCP/TLS OK | Backend tự trả 503 | Application/dependency |
| Gửi request | Retry và failover | Một số attempts fail | Có request thành công | Intermittent upstream, retries che lỗi |
| Gửi request | Upstream trả HTTP 200 | HTTP/2 OK | gRPC trả nonzero status | RPC-level failure |
| Client timeout | Proxy không thấy request | Không có attempt | Không có request | Client→proxy interception/path, telemetry gap |

**Bảng chỉ là bản đồ suy luận.** “Proxy không thấy request” có thể do access logging tắt hoặc sampling, không nhất thiết packet chưa đến. “Backend không nhận” cũng cần xét log sampling và request ID trước khi khẳng định.

### Bảng chẩn đoán theo thời điểm trước/sau migration

~~~text
Source Pod: frontend-0, service account: frontend-sa
Destination: payments.shop.svc.cluster.local:80 /charge
Time window: T1 trước rollout, T2 sau rollout
T1 DNS result, proxy route/cluster, endpoint, mTLS mode:
T2 DNS result, proxy route/cluster, endpoint, mTLS mode:
T1 downstream/upstream HTTP status, response details:
T2 downstream/upstream HTTP status, response details:
T1 EndpointSlice/Ready states:
T2 EndpointSlice/Ready states:
T1 TCP upstream connect RTT/retrans:
T2 TCP upstream connect RTT/retrans:
T1 app business status/retries:
T2 app business status/retries:
Change diff: route, DestinationRule, cert, injection, CNI:
~~~

Đọc **một số thực** thay vì chỉ “hiện đang có”: tại thời điểm incident, endpoint/subset có thể đã thay đổi. Khi so trước/sau, giữ source, traffic mix, Host/SNI, app build và request type trong phạm vi có thể.

## 48. Quy trình quyết định theo từng nhánh

~~~mermaid
flowchart TD
    A["Request từ workload lỗi"] --> B["Ghi source, FQDN/IP, port, protocol, time, request ID"]
    B --> C["Pod/Service/EndpointSlice/mesh enrollment và source identity"]
    C --> D["Thử cùng client Service FQDN, VIP, PodIP"]
    D --> E{"Client proxy có nhận/route request?"}
    E -->|Không hoặc thiếu chứng cứ| F["Xem DNS, interception, app proxy env, logging"]
    E -->|No Route| G["Host/path/VirtualService/RDS"]
    E -->|Có route| H{"Có healthy endpoint được chọn?"}
    H -->|Không| I["EndpointSlice Ready, EDS, subset, outlier, xDS"]
    H -->|Có| J{"Upstream connect và TLS thành công?"}
    J -->|Không| K["CNI route, NetworkPolicy, mTLS/SDS/auth"]
    J -->|Có| L["Destination proxy / app / gRPC status và trace"]
    F --> M["Đối chiếu packet/log hai phía đúng TCP hops"]
    G --> M
    I --> M
    K --> M
    L --> M
    M --> N["Cơ chế trực tiếp, root cause nếu đủ chứng cứ"]
    N --> O["Mitigation được duyệt + rollback + kiểm tra user path"]
~~~

### Checklist 16 bước có thể lặp lại

1. **Ghi triệu chứng** cụ thể: connection refused, timeout, TLS alert, HTTP status, gRPC status/deadline; exact time.
2. **Xác định nguồn**: app Pod, namespace, node, service account, sidecar/ambient enrollment, HTTP proxy env.
3. **Xác định đích**: Service FQDN, actual DNS IP A/AAAA, Service port, targetPort và Pod endpoints.
4. **Đọc topology**: Pod Ready, EndpointSlice, source→dest Service/NetworkPolicy và mesh routing resources.
5. **Đọc proxy presence**: sidecar, ztunnel, waypoint, proxy readiness, interception scope và exceptions.
6. **Đọc policy mTLS/authz**: source identity/trust, TLS mode, AuthorizationPolicy, cert rotation.
7. **Test path qua Service FQDN** từ client bị ảnh hưởng, ghi Host/SNI và outcome.
8. **Test ClusterIP** cùng source/time/protocol, phân biệt DNS riêng.
9. **Test PodIP** có giữ Host/SNI, ghi rõ **có thể vẫn qua proxy**.
10. **Test backend local** trong Pod để xác minh app listener và dependency nếu được phép.
11. **Đọc proxy effective config**: listener, route, cluster, endpoint, sync state và SDS availability.
12. **Đọc access logs/metrics**: response flags/details, upstream host, attempts, connect errors, TLS identity.
13. **Đọc network evidence** nếu upstream connect lỗi: CNI route/Policy, NAT/conntrack, TCP seq/ACK và packet captures đúng hops.
14. **Phân biệt proxy-free test** chỉ nếu có path đã kiểm chứng và được phép; nếu không, báo không có đối chứng direct an toàn.
15. **Ghép thời gian/request IDs** giữa app/proxy/destination và deployment/config/endpoint updates.
16. **Kết luận và nghiệm thu**: giả thuyết đã bác bỏ, cơ chế trực tiếp, root cause nếu biết, change approval/rollback.

Không nhảy thẳng tới **iptables flush, mTLS PERMISSIVE hoặc sidecar removal** khi mới thấy 503. Ngược lại, không loại trừ CNI chỉ vì proxy phát lỗi—lỗi ở **proxy→upstream TCP** có thể do mạng nền.

## 49. Những ngộ nhận phổ biến

| Ngộ nhận | Điều cần nhớ |
| --- | --- |
| “Gọi PodIP là bypass toàn bộ mesh.” | Client/destination sidecar hoặc ztunnel vẫn có thể intercept |
| “Không có sidecar nghĩa không có mesh.” | Ambient ztunnel/waypoint có thể tham gia |
| “Có sidecar nghĩa mọi port đều đi qua Envoy.” | Có excluded ports, UID/IP rules, host network và các traffic modes |
| “Istioctl proxy-status SYNCED là request chắc thành công.” | Route/mTLS/CNI/backend còn có thể lỗi |
| “Service DNS IP là upstream host Envoy luôn dùng.” | Envoy có thể chọn trực tiếp Pod endpoint |
| “Pod Ready là Envoy có healthy endpoint.” | EndpointSlice/EDS/subset/ejection có thể khác |
| “EndpointSlice có 10 ready Pod nghĩa subset v2 có 10 Pod.” | Subset labels có thể chỉ 0 endpoint |
| “HTTP 503 là do app.” | Proxy/gateway cũng có thể phát local 503 |
| “HTTP 200 là gRPC success.” | Đọc grpc-status/trailers |
| “Proxy không có access log nghĩa request không vào proxy.” | Logging có thể tắt, sampling hoặc custom telemetry |
| “Một Envoy response flag xác định root cause.” | Cần code details, logs, route và packet evidence |
| “Direct client bị STRICT mTLS từ chối nghĩa CNI hỏng.” | Đây có thể là enforcement đúng security policy |
| “TCP established nghĩa mTLS và HTTP đều ổn.” | Kiểm tra TLS identity, authz, Host/SNI và HTTP status |
| “Không có traffic ở PodIP nghĩa kube-proxy drop.” | Proxy có thể chọn endpoint khác, route không match hoặc telemetry thiếu |
| “Một request có một TCP connection duy nhất.” | Proxy termination, pooling/retries tạo nhiều connections |
| “TCP seq qua sidecar và backend phải bằng nhau.” | Mỗi proxy upstream TCP connection có sequence numbers riêng |
| “Nhiều retransmissions trong proxy metric nghĩa client mất packet.” | Cần định vị TCP hop và 5-tuple thực |
| “Tăng retries chắc giảm timeout.” | Retry storm có thể tăng tail latency/tải và side effects |
| “Policy NetworkPolicy và AuthorizationPolicy giống nhau.” | CNI L3/L4 khác mesh workload identity/L7 |
| “Đổi từ FQDN sang IP giữ TLS y hệt.” | SNI/Host/certificate có thể thay |
| “Gỡ waypoint là phép thử không ảnh hưởng security.” | Có thể bypass L7 authz/routing policy |
| “Bật ALLOW_ANY egress chỉ để debug.” | Có thể mở đường outbound không được phép |
| “Thử từ debug Pod khác namespace là đối chứng hoàn hảo.” | Source identity, NetworkPolicy, node và proxy enrollment khác |
| “Đo p99 bằng cách trừ p99 proxy khỏi p99 app.” | Percentiles không cộng trừ tuyến tính |
| “PodIP pass nghĩa L3 toàn hệ thống không lỗi.” | Chỉ kiểm tra endpoint/hop được chọn, một node/cohort |

## 50. Mẫu biên bản điều tra sidecar/ambient và direct path

~~~text
Incident ID, ngày giờ UTC, vùng ảnh hưởng, owner:
Triệu chứng: TCP errno/TLS alert/HTTP code/gRPC status, request ID:
Client Pod/namespace/node, app service account, mesh enrollment:
Destination FQDN/IP/Service port/targetPort, HTTP Host/SNI:
Backend PodIPs/nodes/labels, EndpointSlice ready/serving/terminating:
Kubernetes Service selector, routing/traffic policy:
Mesh mode: sidecar/ambient, proxy versions, CNI capture scope:
Client proxy, destination proxy, ztunnel, waypoint identifiers:
Interception inclusions/exclusions/port and namespace:
Effective mTLS mode, client/peer SPIFFE identity and trust domain:
AuthorizationPolicy/PeerAuthentication relevant match and decision:
App DNS answer, actual connect destination, source IP/port:
Proxy listener / RDS route / cluster / EDS endpoints:
Control-plane xDS sync state and config change timestamps:
Proxy downstream/upstream response details/flags/upstream host:
Upstream connection retries, connect/mTLS errors and timeouts:
Pod app listener, health/dependency, local response status:
M1 source→Service FQDN, result:
M2 same source→ClusterIP, result:
M3 same source→PodIP, result (NOT automatically bypass):
M4 backend local health, result:
M5 authorized verified proxy-free path if it exists, result:
Packet captures at each known hop, timestamp, filter, loss counters:
Original and translated 5-tuples, TCP SYN/ACK/retrans:
CNI/NetworkPolicy/host firewall/conntrack evidence:
Proxy/waypoint/ztunnel/ingress/app log correlation IDs:
Proxy env and request Host/SNI differences (redacted):
Control sample from another Pod/node/version:
Direct mechanism confirmed, alternative hypotheses excluded:
Root cause if verified; unknowns and evidence limitations:
Mitigation owner, approval, rollback and risk assessment:
End-to-end verification on previously failing client cohort:
~~~

### Ví dụ kết luận khi chưa đủ bằng chứng

> “Frontend gọi payments qua Service FQDN nhận 503; gọi PodIP thành công, nhưng chưa có dữ liệu về route match, upstream host hay proxy interception trên request PodIP. Vì PodIP vẫn có thể qua sidecar/ztunnel, **không đủ cơ sở kết luận path trực tiếp bypass mesh hoặc proxy là nguyên nhân gốc**. Cần đối chiếu client proxy routes/clusters, Host/SNI và EndpointSlice tại cùng thời điểm.”

### Ví dụ kết luận với lỗi route được chứng minh

> “Trong cửa sổ lỗi, client sidecar trả 503 với response_code_details=route_not_found khi Host là payments.shop.svc, không chọn upstream endpoint. Cùng Pod, request tới PodIP dùng Host khác được passthrough và trả 200, nhưng proxy logs xác nhận request này vẫn qua Envoy. Cơ chế trực tiếp là route mismatch tại client Envoy; cần kiểm tra VirtualService/RDS config và lịch sử cập nhật để xác định root cause.”

### Ví dụ khi mTLS direct test thất bại đúng chính sách

> “Một debug Pod ngoài mesh gọi trực tiếp PodIP bị TLS reset trong khi client có workload identity hợp lệ gọi Service FQDN qua mTLS thành công. Destination proxy ghi policy yêu cầu mTLS identity; phép thử debug không có identity tương ứng. Hiện chưa có bằng chứng CNI bị lỗi. **Không nới mTLS** để biến debug probe thành thành công; muốn kiểm tra network nền cần đường thử có phê duyệt và policy tương thích.”

## 51. Can thiệp đúng lớp và nghiệm thu an toàn

| Cơ chế đã được xác minh | Biện pháp có thể phù hợp | Rủi ro nếu làm bừa |
| --- | --- | --- |
| Service selector/EndpointSlice không có backend Ready | Sửa readiness/dependency/selector theo intended design | Đưa Pod chưa sẵn sàng vào traffic |
| VirtualService/HTTPRoute không khớp Host/path | Sửa rule/route version có kiểm soát | Đổi route của nhiều services |
| Route chọn subset không có endpoints | Sửa traffic split/subset labels/rollout | Dồn tải bất ngờ sang một version |
| xDS EDS stale trên một proxy | Xử lý control-plane/config convergence theo runbook | Restart proxy diện rộng gây outage |
| DestinationRule TLS origination không phù hợp | Sửa TLS mode/SNI/port cho hợp đồng service | Phá mTLS hoặc làm yếu verification |
| PeerAuthentication mismatch | Sửa enrollment/identity/cert issuance theo policy | Nới STRICT có thể tạo lỗ hổng |
| AuthorizationPolicy deny sai nguồn | Sửa allow rule tối thiểu theo identity/path | Allow-all làm mất isolation |
| CNI/NetworkPolicy chặn hop được xác nhận | Sửa đúng CNI rule/route/tunnel/ACL | Lateral access hoặc mất traffic nodes khác |
| App backend không listen đúng port | Sửa application listener/Service targetPort | Gián đoạn proxy/backend clients khác |
| Egress registry thiếu destination được phép | Thêm ServiceEntry/egress route theo chính sách | Mở outbound quá rộng |
| Retry storm/circuit breaker | Sửa root upstream, retry budgets/pools | Tăng tải, duplicate side effects |
| Ambient waypoint route/policy sai | Sửa waypoint enrollment/L7 route | Ảnh hưởng nhiều namespaces/services |

**Không sử dụng làm bước chẩn đoán đầu tiên:** tắt sidecar injection, đổi STRICT mTLS → PERMISSIVE, gỡ AuthorizationPolicy/NetworkPolicy, cho phép egress toàn cluster, sửa iptables/nftables, xóa BPF maps, restart CNI/ztunnel/waypoint/control plane, scale proxy về 0 hoặc xóa Pod hàng loạt. Những thay đổi này có thể ảnh hưởng bảo mật và độ sẵn sàng, đồng thời làm mất bằng chứng gốc.

### Tiêu chí nghiệm thu

1. **Đúng đường người dùng thật** từ app source identity tới Service FQDN, không chỉ curl localhost hoặc PodIP.
2. Proxy sidecar/ztunnel/waypoint có **config/policy/identity đúng** và health status ổn định; không nới quyền ngoài yêu cầu.
3. Service/EndpointSlice/subsets chứa đúng ready endpoints, Service port và targetPort chính xác.
4. **Upstream TCP/mTLS** thành công trên hop đang lỗi, route đúng Host/SNI, HTTP/gRPC status đáp ứng hợp đồng.
5. **Retries, latency p95/p99 và error rate** giảm theo đúng request cohort, không chỉ chỉ số proxy cục bộ đẹp hơn.
6. Các workloads lân cận và đường không được phép **vẫn bị chặn** theo security policy.
7. Rollout/recreate không làm xDS stale, endpoint cũ sống lâu hoặc policy drift trở lại; có owner và rollback.

## 52. Bài tự luyện và gợi ý đáp án

### Bài 1 — PodIP có phải bypass service mesh?

Frontend có sidecar gọi payments PodIP:8080 trả HTTP 200, còn gọi Service FQDN nhận 503. Có thể kết luận PodIP request không qua proxy không?

**Gợi ý:** không. **Client và destination sidecar vẫn có thể intercept**. Cần xác nhận proxy logs, route/cluster thực và interception config; PodIP có thể theo passthrough route.

### Bài 2 — Bypass DNS khác bypass proxy

Frontend đổi payments.shop.svc thành ClusterIP literal 10.96.12.34, request vẫn qua Envoy. Phép thử này đã loại được điều gì?

**Gợi ý:** phần **Service FQDN DNS resolution** nếu URL/IP/protocol phù hợp; **chưa loại trừ mesh routing, proxy interception hay Service dataplane**. Với HTTPS đổi hostname còn có thể đổi SNI/Host.

### Bài 3 — localhost của backend

Trong payments Pod, curl 127.0.0.1:8080 trả 200. Có đủ kết luận frontend→payments Service path tốt?

**Gợi ý:** không. Test local chủ yếu chứng minh app socket/health trong Pod; không kiểm tra Service discovery, policy, mTLS và upstream L3/L4.

### Bài 4 — Ambient không có sidecar

Pod không có container istio-proxy nhưng namespace được enroll ambient và ztunnel active. Có thể gọi traffic không qua mesh không?

**Gợi ý:** không. L4 ztunnel có thể xử lý traffic; waypoint L7 có thể tham gia theo enrollment và policy.

### Bài 5 — Waypoint và PodIP

Service FQDN traffic qua waypoint L7, còn PodIP call không thấy waypoint access log nhưng có ztunnel flows. Có thể mô tả thế nào?

**Gợi ý:** PodIP có thể **bỏ qua waypoint L7 trong phép thử đó nhưng không bỏ qua ztunnel/L4 mesh**. Cần chứng minh logging/capture và Host/identity trước khi quy policy khác nhau.

### Bài 6 — STRICT mTLS

Một debug Pod không có mesh identity bị reset khi gọi PodIP, nhưng frontend có sidecar hoạt động. Có bằng chứng CNI lỗi chưa?

**Gợi ý:** chưa. Destination yêu cầu **mTLS identity** có thể từ chối đúng policy. Không giảm STRICT hoặc tạo allow-all chỉ để debug.

### Bài 7 — AuthorizationPolicy khác NetworkPolicy

Client proxy kết nối TCP/mTLS tới destination proxy thành công nhưng nhận 403 RBAC denied. Nên kiểm tra lớp nào trước?

**Gợi ý:** **mesh authorization/identity/method/path**; NetworkPolicy L3/L4 có thể đã cho qua. Xem response origin và effective authz rule.

### Bài 8 — Service có ready Pod nhưng subset rỗng

Service có 5 ready endpoints version=v1; route gửi canary tới subset version=v2. Envoy báo no healthy upstream. Vì sao?

**Gợi ý:** subset được chọn **không có endpoint v2**; số ready endpoints toàn Service không bảo đảm mỗi subset có backend. Kiểm tra route/DestinationRule/EDS.

### Bài 9 — RDS No Route

Envoy trả route_not_found trước khi chọn upstream host. Có căn cứ nói Pod backend đã bị mất SYN không?

**Gợi ý:** không. Không có route match thì request có thể **chưa phát upstream attempt**; kiểm tra Host/:authority, path và effective RDS.

### Bài 10 — EDS stale

EndpointSlice trỏ PodIP mới, proxy chọn IP cũ sau rollout. Chẩn đoán theo hướng nào?

**Gợi ý:** **xDS/EDS convergence, cluster membership và rollout timeline**; không nhìn snapshot Kubernetes hiện tại rồi kết luận Service dataplane đúng tại mọi thời điểm.

### Bài 11 — SYN-ACK có nhưng TLS fail

Proxy upstream TCP handshake hoàn tất, sau đó mTLS trust verification lỗi. Có nên kiểm tra route đầu tiên thay vì cert không?

**Gợi ý:** route đã đi được tối thiểu tới peer proxy; ưu tiên **SNI/cert/trust domain/SDS/PeerAuthentication** và policy, vẫn xem packet nếu có bằng chứng thêm.

### Bài 12 — Một request ba TCP connections

App → client proxy, proxy → destination proxy, destination proxy → app tạo ba TCP connections. Vì sao TCP SEQ ở app và backend không giống nhau?

**Gợi ý:** các proxies **terminate/reoriginate connections**. Ghép qua request ID/trace và timestamps, không so SEQ xuyên các TCP sessions.

### Bài 13 — Upstream connect fail nhưng route đã match

Client Envoy có route và chọn PodIP:8080, nhưng báo upstream connection failure. Bước tiếp theo là gì?

**Gợi ý:** kiểm tra **TCP SYN/SYN-ACK/RST, mTLS handshake, NetworkPolicy/CNI, backend listener và proxy peer** trên đúng upstream hop. Không sửa RDS theo phỏng đoán khi route đã match.

### Bài 14 — HTTP 503 có thể do app

Envoy chọn healthy backend, TCP/mTLS OK; app payments log request và tự trả 503 do DB timeout. Cơ chế trực tiếp?

**Gợi ý:** **backend app/dependency**. Proxy chỉ chuyển tiếp status; cần app trace/DB path. Không sửa mesh nếu chưa có bằng chứng proxy gây lỗi.

### Bài 15 — Response flags

Envoy logs có flag **UH**, nhưng bạn chưa đọc xDS endpoints, EndpointSlice hay outlier events. Có thể khẳng định Service không có Pods Ready?

**Gợi ý:** chưa. **No Healthy Upstream** có thể do EndpointSlice/EDS chưa có endpoints, subset rỗng, health/ejection hoặc config stale; đọc context và proxy version.

### Bài 16 — Retries che lỗi

App trả HTTP 200 nhưng proxy metrics ghi hai upstream connect failures và một retry thành công. Có thể kết luận không có lỗi mạng không?

**Gợi ý:** không. App thấy logical success, upstream attempts có lỗi; cần attempt-level logs, backend selection, request p99 và SLO. Đồng thời không nói user outage nếu retry hoàn tất đúng deadline.

### Bài 17 — p99 proxy và p99 app

Proxy p99=400 ms, backend p99=250 ms. Có thể khẳng định network p99=150 ms không?

**Gợi ý:** không. Percentiles **không trừ tuyến tính** và samples có thể khác do retries/sampling. Ghép cùng request/trace critical path.

### Bài 18 — NetworkPolicy trước proxy

Reports namespace gọi payments Service timeout. Destination proxy không có access log, CNI flow logs ghi ingress deny đúng source/port. Nên điều tra theo hướng nào?

**Gợi ý:** **NetworkPolicy/CNI L3/L4** trước; absence of proxy logs một mình chưa đủ nhưng flow deny khớp củng cố cơ chế. Sửa rule tối thiểu, không xóa policy.

### Bài 19 — Sidecar injection thiếu

Replica frontend mới không có sidecar và không có ambient enrollment; destination yêu cầu STRICT mTLS. Replica mới lỗi, các replica cũ thành công. Phân biệt gì trước?

**Gợi ý:** mesh injection/enrollment, workload identity, Pod template annotations/labels, admission behavior và policy. Không hạ destination mTLS.

### Bài 20 — Egress service registry

Frontend resolve partner.example.test thành công nhưng sidecar báo outbound destination không được đăng ký theo egress policy. Đổi DNS upstream có phù hợp?

**Gợi ý:** không. Xem **ServiceEntry/outboundTrafficPolicy/egress gateway**, proxy cluster/route và phê duyệt destination. Không bật allow-all egress.

### Bài 21 — TLS origination

App gọi HTTPS, proxy còn được cấu hình TLS origination không tương thích. TCP kết nối nhưng TLS alert. Nên đo ở đâu?

**Gợi ý:** TLS policy ở từng hop, SNI/ALPN, certificate, DestinationRule TLS mode, app scheme và điểm terminate TLS; không dùng -k làm giải pháp.

### Bài 22 — gRPC trailers

HTTP/2 response có HTTP 200 và **grpc-status=14**. RPC thành công hay thất bại?

**Gợi ý:** thất bại ở tầng RPC, **UNAVAILABLE**. Xem gRPC method/deadline, upstream resets, retry và app/proxy logs.

### Bài 23 — So direct ở sai source

Debug Pod khác namespace không có sidecar gọi backend thất bại, còn frontend qua mesh thành công. Có phải phép thử direct đã chứng minh mesh tốt và CNI xấu?

**Gợi ý:** không. Source identity, NetworkPolicy, mTLS mode, node, Host/SNI và proxy interception khác nhau. Cần đối chứng có kiểm soát, được ủy quyền và giải thích những biến không giữ nguyên.

### Bài 24 — Tương quan proxy và incident

Sau deployment, Service FQDN requests trả 503; application logs không thấy requests; Envoy logs ghi NR route_not_found; PodIP với Host khác trả 200 và Envoy logs vẫn có request. Viết kết luận ngắn có bằng chứng.

**Gợi ý:** “Client proxy không match route cho Service FQDN/Host, chưa tạo upstream attempt. PodIP request đi theo route khác và **vẫn qua Envoy**. Cơ chế trực tiếp là route configuration/matching; cần đối chiếu effective RDS, VirtualService/HTTPRoute và change history để xác minh root cause. Không có bằng chứng CNI mất packet hoặc direct path đã bypass proxy.”

## 53. Ghi nhớ

**Trong service mesh, thay Service FQDN bằng PodIP không đồng nghĩa kết nối đã bypass proxy.** Hãy xác định chính xác **client sidecar/ztunnel, waypoint, destination proxy, Service VIP và backend socket** nào tham gia đường thực, rồi so từng kết nối với dữ liệu **DNS, IP/route, xDS listeners/routes/clusters/endpoints, mTLS identity, AuthorizationPolicy, NetworkPolicy, TCP/TLS/HTTP/gRPC logs và captures**.

Khi ứng dụng nhận 503/timeout, trước hết xác định **proxy có nhận request, route đã match, có healthy upstream, upstream TCP/mTLS đã thiết lập và backend có trả response không**. Một request có thể sinh nhiều upstream attempts do retries; một proxy có thể tạo kết nối TCP mới với sequence numbers độc lập. **Pod Ready và EndpointSlice đúng chưa chứng minh Envoy đã đồng bộ**, còn proxy response flags không đủ xác nhận root cause nếu thiếu effective config và timeline.

Muốn đối chiếu với **đường không qua proxy**, cần một path **thật sự được xác minh không bị interception** và **được phép về mTLS/authorization/security**; nếu không có, sử dụng bằng chứng theo từng hop thay vì giả vờ rằng PodIP là direct. **Không tắt STRICT mTLS, gỡ mesh policy, cho phép egress rộng, restart CNI/Envoy hàng loạt hoặc flush rule để thử phỏng đoán.** Chỉ thay đúng cơ chế đã có bằng chứng, phê duyệt và rollback; nghiệm thu cuối cùng bằng **request thật của nguồn từng gặp lỗi**, đúng Host/SNI, identity, HTTP/gRPC status, latency và SLO.
