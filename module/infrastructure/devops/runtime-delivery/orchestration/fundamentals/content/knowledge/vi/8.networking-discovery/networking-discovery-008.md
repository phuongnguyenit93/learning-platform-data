# Đánh giá độ trễ, giới hạn kết nối và lỗi phân giải tên

Một workload trong Kubernetes có thể chạy ổn định nhưng vẫn phục vụ chậm hoặc không gọi được dịch vụ phụ thuộc. Nguyên nhân có thể nằm ở phân giải DNS, đường đi qua Service, mạng giữa các Pod, quá trình thiết lập kết nối, giới hạn connection pool hoặc chính ứng dụng đích. Các triệu chứng như timeout, connection refused, NXDOMAIN và latency tăng cao mô tả những lớp lỗi khác nhau; cần xác định đúng lớp trước khi thay đổi cấu hình.

Service discovery cung cấp tên ổn định để workload tìm dịch vụ dù Pod có thể được tạo lại và địa chỉ Pod thay đổi. DNS giúp ánh xạ tên sang địa chỉ, EndpointSlice mô tả các endpoint của Service, còn dataplane của cluster chuyển lưu lượng đến Pod đích. Những cơ chế này không tự bảo đảm kết nối luôn thành công, độ trễ thấp hay ứng dụng đích còn đủ khả năng nhận thêm kết nối.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách đánh giá latency theo từng chặng, xác định giới hạn kết nối ở client, node và server, đồng thời chẩn đoán lỗi DNS và service discovery để vận hành workload đáng tin cậy.

## 1. Đường đi của một lời gọi giữa hai workload

Giả sử Pod của ứng dụng orders gọi API catalog bằng tên Service trong cùng cluster. Một lời gọi mới có thể trải qua các bước:

1. Ứng dụng yêu cầu resolver phân giải tên dịch vụ.
2. Resolver trong Pod kiểm tra cache và có thể gửi truy vấn đến DNS của cluster.
3. DNS trả về địa chỉ ClusterIP của Service thông thường, hoặc các địa chỉ endpoint đối với headless Service.
4. Client thiết lập kết nối TCP đến địa chỉ và cổng đích; nếu dùng HTTPS, hai bên còn thực hiện TLS handshake.
5. Dataplane của cluster chuyển kết nối qua Service đến một endpoint phù hợp.
6. Pod đích nhận kết nối, xếp yêu cầu vào hàng đợi và xử lý logic ứng dụng.
7. Phản hồi đi ngược về client.

~~~mermaid
flowchart TD
    A["Orders Pod: gọi catalog Service"] --> B["DNS resolver trong Pod"]
    B --> C["CoreDNS / cluster DNS"]
    C --> D["ClusterIP hoặc endpoint của headless Service"]
    D --> E["Service dataplane và EndpointSlice"]
    E --> F["Catalog Pod: TCP listener"]
    F --> G["Queue, xử lý ứng dụng và dependency"]
    G --> H["Response về client"]
~~~

Không phải mọi request đều thực hiện DNS lookup và TCP/TLS handshake mới. Resolver có thể cache kết quả DNS; ứng dụng có thể tái sử dụng kết nối trong connection pool. Với HTTP/1.1 keep-alive hoặc HTTP/2, nhiều request có thể đi qua một kết nối đã thiết lập. Vì vậy, khi đo latency cần phân biệt:

- **Cold request:** chưa có DNS cache hoặc kết nối có thể tái sử dụng.
- **Warm request:** DNS đã được cache và/hoặc kết nối đã tồn tại.
- **Request processing time:** thời gian server xử lý sau khi đã nhận request.
- **End-to-end latency:** tổng thời gian client chờ từ lúc gửi đến khi nhận đủ phản hồi.

Độ trễ của một request có thể tăng ở bất kỳ chặng nào. DNS chỉ là một phần của đường đi; tăng replica hoặc đổi DNS server không giải quyết được hàng đợi ứng dụng, database chậm hay connection pool đã cạn.

## 2. Service discovery và DNS trong Kubernetes

### 2.1. Service tạo tên truy cập ổn định

Pod có vòng đời ngắn. Khi Pod được thay thế, Pod mới có thể có IP khác. Nếu client ghi cứng IP của một Pod, cấu hình đó dễ lỗi khi workload rollout, scale hoặc tự phục hồi.

Service cung cấp một điểm truy cập ổn định cho nhóm Pod được chọn bằng selector. Với Service thông thường có ClusterIP, client trong cluster có thể gọi bằng DNS name. Tên đầy đủ thường có dạng:

~~~text
<service-name>.<namespace>.svc.<cluster-domain>
~~~

Ví dụ Service tên **catalog** trong namespace **commerce** có tên đầy đủ:

~~~text
catalog.commerce.svc.cluster.local
~~~

Tên miền cluster mặc định thường là cluster.local, nhưng cluster có thể cấu hình domain khác. Trong cùng namespace, client thường chỉ cần gọi **catalog**. Từ namespace khác, dùng tên **catalog.commerce** hoặc tên đầy đủ để tránh nhầm namespace.

DNS name giúp tìm Service. Service và dataplane của cluster xử lý việc chuyển kết nối đến các endpoint. Một DNS lookup thành công không chứng minh Pod đích đang Ready hoặc ứng dụng đang lắng nghe đúng cổng.

### 2.2. Các kiểu Service và kết quả phân giải

| Kiểu Service | DNS thường trả về | Ý nghĩa |
|---|---|---|
| ClusterIP | Địa chỉ ClusterIP của Service. | Client kết nối tới virtual IP; dataplane chuyển kết nối đến endpoint. |
| Headless Service (clusterIP: None) | Một hoặc nhiều địa chỉ IP của endpoint phù hợp. | Client nhận địa chỉ endpoint trực tiếp và có thể tự chọn/điều phối kết nối. |
| ExternalName | Bản ghi CNAME trỏ đến tên bên ngoài. | DNS alias; Kubernetes không tạo proxy Service cho đích đó. |
| NodePort / LoadBalancer | Thường vẫn có DNS record trỏ tới ClusterIP bên trong cluster. | Kiểu truy cập bên ngoài không làm thay đổi cách client trong cluster thường tìm Service. |

Với headless Service, client có thể nhận nhiều địa chỉ Pod và cần có chiến lược chọn endpoint, retry và xử lý địa chỉ không còn hợp lệ. DNS không phải bộ cân bằng tải ở tầng HTTP; resolver hoặc thư viện client có thể chọn địa chỉ theo cách khác nhau.

Một Service có thể có tên DNS ngay cả khi chưa có endpoint sẵn sàng. Khi đó tên vẫn phân giải ra ClusterIP, nhưng kết nối có thể thất bại hoặc không có backend phục vụ. Cần kiểm tra EndpointSlice song song với DNS.

### 2.3. EndpointSlice phản ánh backend của Service

Kubernetes dùng EndpointSlice để lưu các endpoint thuộc một Service. EndpointSlice cho biết địa chỉ, port, topology và condition của endpoint. Controller cập nhật EndpointSlice khi Pod được thêm, xóa hoặc thay đổi trạng thái phù hợp.

Kiểm tra Service và EndpointSlice:

~~~bash
kubectl get service catalog -n commerce -o wide
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=catalog -o wide
kubectl describe service catalog -n commerce
~~~

Nếu Service có selector, kiểm tra label của Pod có khớp selector hay không. Nếu Service không có selector, endpoint có thể được quản lý riêng và cần kiểm tra cách tạo EndpointSlice.

Đối với endpoint readiness, thông thường endpoint không sẵn sàng sẽ không được dùng để phục vụ traffic thông thường. Tuy nhiên, cấu hình **publishNotReadyAddresses** có thể thay đổi hành vi công bố endpoint, thường dùng trong một số mô hình discovery cho StatefulSet. Vì vậy, hãy kiểm tra condition của EndpointSlice và cấu hình Service thay vì chỉ đếm số Pod Running.

### 2.4. CoreDNS và cấu hình resolver của Pod

Trong nhiều cluster, CoreDNS cung cấp DNS service discovery cho Kubernetes. Pod thường được cấu hình sử dụng DNS service của cluster thông qua file **/etc/resolv.conf**. Có thể xem:

~~~bash
cat /etc/resolv.conf
~~~

Các mục thường gặp:

- **nameserver:** địa chỉ DNS resolver mà Pod gửi truy vấn đến.
- **search:** các hậu tố DNS được thử khi tên chưa phải tên đầy đủ.
- **options ndots:** số dấu chấm để resolver quyết định có thử search suffix trước hay không.

Một Pod có thể có search path như:

~~~text
commerce.svc.cluster.local
svc.cluster.local
cluster.local
~~~

Và có thể có **ndots:5** theo cấu hình phổ biến. Với tên bên ngoài có ít hơn năm dấu chấm, resolver có thể thử nhiều biến thể search suffix trước khi thử tên tuyệt đối. Điều này có thể tạo thêm DNS query và làm tăng thời gian phân giải, đặc biệt khi ứng dụng liên tục lookup tên bên ngoài mà không cache.

Có thể dùng dấu chấm cuối để biểu diễn một tên DNS tuyệt đối trong một số công cụ resolver, ví dụ **api.partner.example.**. Hành vi cụ thể còn phụ thuộc thư viện DNS mà ứng dụng sử dụng.

### 2.5. Cache và thời gian sống của DNS record

DNS record có TTL, cho biết thời gian một câu trả lời có thể được cache theo cơ chế resolver. CoreDNS có thể cache câu trả lời; ứng dụng hoặc thư viện runtime cũng có thể có cache riêng. Một số client giữ địa chỉ lâu hơn TTL hoặc không phân giải lại cho đến khi tạo kết nối mới.

Điều này có ý nghĩa khi Pod đích bị thay thế:

- Với ClusterIP Service, địa chỉ Service ổn định; backend thay đổi phía sau Service qua EndpointSlice và dataplane.
- Với headless Service, DNS có thể trả trực tiếp địa chỉ Pod; cache cũ có thể khiến client tiếp tục thử địa chỉ không còn dùng được.
- Với ExternalName hoặc tên ngoài cluster, DNS TTL và cache của hệ thống bên ngoài cũng ảnh hưởng.

Không nên giả định mọi client đều tuân thủ TTL giống nhau. Khi điều tra stale DNS, cần xem TTL từ DNS, cache ở resolver, cache của runtime và cách ứng dụng tái sử dụng kết nối.

## 3. Đánh giá độ trễ theo từng chặng

End-to-end latency là tổng của nhiều thành phần. Một mô hình đơn giản:

\[
T_{total} =
T_{DNS} + T_{connect} + T_{TLS} + T_{network} +
T_{queue} + T_{processing} + T_{response}
\]

Trong thực tế, các giai đoạn có thể chồng lấp hoặc không xuất hiện ở mọi request. Ví dụ, kết nối keep-alive đã có thì không cần TCP/TLS handshake mới; DNS cache hit thì không cần query tới CoreDNS.

| Thành phần | Điều gì làm tăng độ trễ? | Dấu hiệu cần quan sát |
|---|---|---|
| DNS lookup | CoreDNS quá tải, packet loss, search suffix nhiều, upstream DNS chậm. | DNS query latency, timeout, SERVFAIL, NXDOMAIN. |
| TCP connect | SYN retransmission, endpoint không lắng nghe, conntrack hoặc firewall drop. | connect time, connection timeout, refused, retransmits. |
| TLS handshake | TLS negotiation, certificate validation, CPU hoặc RTT cao. | TLS handshake duration, lỗi chứng thư, CPU. |
| Service/network path | CNI, overlay, routing, policy, MTU hoặc dataplane quá tải. | Packet loss, retransmission, network latency. |
| Queue ở server | Worker/thread pool, accept queue hoặc connection pool cạn. | Queue depth, active connections, pending requests. |
| Application processing | CPU throttling, lock contention, GC, code hoặc dependency chậm. | P95/P99 latency, CPU, memory, trace span. |
| Database/dependency | Connection pool, query chậm, giới hạn server hoặc network. | DB pool wait, query duration, active sessions, errors. |

### 3.1. Đo percentile, không chỉ nhìn trung bình

Latency trung bình có thể che khuất các request chậm. Nên theo dõi ít nhất:

- **P50:** trải nghiệm của request điển hình.
- **P95:** 95% request hoàn tất trong hoặc dưới giá trị này.
- **P99:** phản ánh phần đuôi chậm, hữu ích để phát hiện timeout và hàng đợi.
- **Error rate:** tỷ lệ request thất bại.
- **Throughput:** số request hoặc giao dịch trong một đơn vị thời gian.

Nếu P50 ổn định nhưng P99 tăng mạnh, có thể chỉ một phần request gặp contention, queue hoặc retry. Nếu cả P50 và P99 cùng tăng, có thể có bottleneck rộng hơn như server quá tải, network path chậm hoặc dependency bị nghẽn.

### 3.2. Phân bổ latency budget

Một request có deadline 800 ms có thể phân bổ ngân sách cho các chặng như ví dụ sau:

| Thành phần | Ngân sách ví dụ |
|---|---:|
| DNS khi cache miss | 40 ms |
| Kết nối TCP/TLS | 120 ms |
| Network và service routing | 40 ms |
| Queue và xử lý API | 250 ms |
| Gọi database/dependency | 250 ms |
| Serialize và response | 50 ms |
| Dự phòng | 50 ms |
| **Tổng** | **800 ms** |

Đây chỉ là ví dụ để lập kế hoạch, không phải giá trị mặc định của Kubernetes. Khi thiết kế timeout, cần tính tổng deadline xuyên suốt các lời gọi lồng nhau. Nếu service A có deadline 800 ms và gọi B, B không nên tự chạy tối đa 800 ms thêm một lần nữa; B cần nhận deadline còn lại hoặc timeout ngắn hơn.

### 3.3. Đo DNS và HTTP riêng biệt

Từ một container có công cụ phù hợp, có thể đo thời gian phân giải:

~~~bash
time nslookup catalog.commerce.svc.cluster.local
~~~

Đo các mốc của một request HTTP bằng curl:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} starttransfer=%{time_starttransfer} total=%{time_total}\n' \
  http://catalog.commerce.svc.cluster.local/health
~~~

Các trường của curl có ý nghĩa khác nhau:

- time_namelookup: thời gian phân giải tên theo resolver mà curl sử dụng.
- time_connect: thời gian hoàn tất kết nối TCP.
- time_appconnect: thời gian hoàn tất TLS handshake; với HTTP không TLS, trường này không có ý nghĩa.
- time_starttransfer: thời gian đến byte đầu tiên, bao gồm nhiều chặng trước đó.
- time_total: tổng thời gian curl hoàn tất nhận phản hồi.

Nếu gọi lặp lại trên cùng tiến trình curl, một số cache hoặc kết nối có thể được tái sử dụng tùy cách chạy và giao thức. Để so sánh cold/warm, cần kiểm soát rõ việc tạo process, resolver cache và connection reuse.

## 4. Giới hạn kết nối ở client, node và server

Một kết nối TCP tiêu thụ tài nguyên ở nhiều nơi. Hệ thống có thể thất bại dù DNS hoạt động và Pod vẫn Ready nếu một giới hạn kết nối bị chạm.

### 4.1. Connection pool của ứng dụng

Client thường dùng connection pool để tránh tạo TCP/TLS connection mới cho mọi request. Pool có thể đặt giới hạn:

- Tổng số kết nối tối đa.
- Số kết nối tối đa đến mỗi host.
- Số kết nối nhàn rỗi được giữ.
- Thời gian chờ lấy connection từ pool.
- Thời gian sống tối đa hoặc idle timeout của connection.

Nếu pool đầy, request mới phải đợi một connection được trả lại. Triệu chứng thường là pool wait tăng dù CPU của client và server chưa cao. Nếu pool quá nhỏ, throughput bị giới hạn; nếu quá lớn, ứng dụng có thể làm quá tải server hoặc database.

Hãy phân biệt **pool acquisition timeout** với **connect timeout** và **request timeout**. Một request có thể hết hạn khi còn đang đợi connection trong pool, trước khi có bất kỳ gói TCP nào được gửi.

### 4.2. Số kết nối tăng theo số replica

Giới hạn ở server cần tính tổng từ mọi client replica. Nếu mỗi Pod có pool tối đa 40 kết nối đến database và HPA có thể scale lên 15 replica, số kết nối lý thuyết có thể đạt:

\[
40 \times 15 = 600 \text{ connections}
\]

Con số thực tế còn phụ thuộc số pool, số database endpoint, sidecar và connection đang idle. Khi scale ngang, số kết nối cũng có thể tăng theo. HPA giúp tăng số Pod nhưng không tự tăng max_connections của database hoặc năng lực server đích.

Cần đặt pool max theo ngân sách toàn hệ thống, không chỉ theo một Pod. Có thể dùng connection pooler hoặc proxy chuyên dụng để quản lý số phiên backend khi kiến trúc phù hợp.

### 4.3. File descriptor và socket

Mỗi socket đang mở thường tiêu thụ file descriptor trong tiến trình. Nếu ứng dụng có nhiều kết nối hoặc file mở, có thể chạm giới hạn file descriptor của process hoặc container runtime environment. Khi đó thao tác mở socket mới có thể thất bại dù server đích vẫn khỏe.

Cần theo dõi:

- Số file descriptor đang dùng và giới hạn process.
- Số socket ở các trạng thái ESTABLISHED, TIME_WAIT, SYN-SENT và CLOSE-WAIT.
- Kết nối bị rò rỉ do ứng dụng không đóng response hoặc socket.
- Số thread hoặc worker có thể xử lý kết nối đồng thời.

CLOSE-WAIT kéo dài thường gợi ý ứng dụng chưa đóng socket sau khi peer đóng kết nối. TIME_WAIT nhiều có thể xuất hiện khi tạo và đóng kết nối ngắn liên tục; đây không tự động là lỗi, nhưng có thể làm tăng áp lực port và chi phí handshake.

### 4.4. Ephemeral port và NAT

Khi client mở kết nối TCP đi ra, kernel thường chọn một source port tạm thời (ephemeral port). Một tổ hợp địa chỉ/port nguồn và đích xác định flow. Nếu client tạo quá nhiều kết nối ngắn đến cùng đích, port có thể bị giữ trong TIME_WAIT hoặc bị giới hạn bởi NAT/conntrack, làm kết nối mới thất bại hoặc chậm.

Các yếu tố liên quan:

- Dải ephemeral port của node hoặc network namespace.
- Số kết nối đồng thời từ cùng source IP đến cùng destination tuple.
- NAT/SNAT và số địa chỉ IP nguồn.
- Thời gian TIME_WAIT và tốc độ tạo kết nối mới.
- Connection tracking table trên node hoặc dataplane.

Connection reuse và keep-alive thường giảm số lần tạo kết nối mới. Tuy nhiên, connection dài hạn có thể giữ traffic trên một endpoint lâu hơn và không tự cân bằng lại từng request.

### 4.5. Conntrack và dataplane

Linux conntrack theo dõi trạng thái các flow để hỗ trợ NAT và firewall. Khi bảng conntrack trên node đầy, các flow mới có thể bị drop hoặc không được theo dõi đúng. Triệu chứng có thể là lỗi kết nối gián đoạn, timeout không ổn định hoặc packet drop khi tải tăng.

Kubernetes Service dataplane có thể được triển khai bằng kube-proxy (iptables hoặc IPVS tùy cấu hình) hoặc giải pháp thay thế dựa trên eBPF. Cách quan sát và giới hạn cụ thể phụ thuộc implementation. Không nên giả định mọi cluster đều dùng cùng một cơ chế.

Cần xem metrics và log của CNI/dataplane, conntrack usage, packet drops và network policy. Việc tăng giới hạn conntrack mà không xử lý connection churn hoặc rò rỉ có thể chỉ trì hoãn sự cố và tăng áp lực bộ nhớ node.

### 4.6. Listen backlog và năng lực accept của server

Server lắng nghe trên một port và có hàng đợi cho kết nối mới. Nếu ứng dụng không accept đủ nhanh hoặc backlog đầy, client có thể gặp connect timeout hoặc bị reset tùy kernel và đường đi mạng.

Các nguyên nhân thường gặp:

- Server thiếu worker/thread để nhận kết nối.
- Event loop bị block bởi code đồng bộ hoặc xử lý CPU nặng.
- Connection pool nội bộ của server cạn.
- File descriptor hoặc giới hạn process đạt trần.
- Pod nhận quá nhiều kết nối mới do client không tái sử dụng connection.

Server có thể trả **connection refused** nếu không có process lắng nghe tại địa chỉ/port hoặc có thành phần chủ động từ chối. **Timeout** thường cho thấy không nhận được phản hồi trong thời hạn; nguyên nhân có thể là packet drop, route, policy, backlog hoặc server quá tải. Hai lỗi không nên được chẩn đoán giống nhau.

## 5. Connection reuse, keep-alive và cân bằng tải

### 5.1. Service thường phân phối ở cấp kết nối

Với ClusterIP Service, dataplane thường chọn backend khi flow/kết nối được thiết lập. Nhiều request HTTP đi qua cùng một kết nối keep-alive có thể tiếp tục đến cùng Pod. Vì vậy, số request trên mỗi Pod có thể không đều dù số kết nối ban đầu được phân phối tương đối.

HTTP/2 cho phép multiplex nhiều stream trên cùng một TCP connection. Điều này giảm số connection cần mở, nhưng cũng có thể làm một Pod nhận nhiều request qua một kết nối lâu dài. Cân bằng tải theo từng request cần cơ chế ở tầng L7 như ingress controller hoặc service mesh, tùy kiến trúc.

### 5.2. Khi nào keep-alive hữu ích?

- Giảm TCP handshake lặp lại.
- Giảm TLS handshake và chi phí mã hóa ban đầu.
- Giảm connection churn, TIME_WAIT và áp lực ephemeral port.
- Tăng hiệu quả sử dụng connection pool.

Nhưng keep-alive cần timeout hợp lý. Nếu client giữ kết nối lâu hơn server hoặc proxy cho phép, request kế tiếp có thể gặp lỗi trên một connection đã bị đóng ở phía kia. Pool cần loại bỏ connection stale và tạo lại khi nhận lỗi phù hợp.

### 5.3. Khi nào cần đóng hoặc tái tạo connection?

- Endpoint thay đổi hoặc Pod đích bị drain.
- Server đặt idle timeout ngắn hơn client.
- Certificate hoặc TLS policy cần được cập nhật.
- Connection bị reset hoặc không còn hoạt động.
- Một connection lâu dài làm phân phối tải lệch trong khi backend thay đổi.

Ứng dụng nên xử lý lỗi connection bằng cách tái tạo có giới hạn, không retry vô hạn. Nếu request có side effect, cần bảo đảm idempotency hoặc dùng request ID để tránh thực hiện thao tác hai lần khi client không biết server đã xử lý đến đâu.

## 6. Lỗi DNS và cách phân biệt

DNS failure có nhiều dạng. Phân biệt đúng giúp tránh thay đổi Service hoặc NetworkPolicy khi lỗi nằm ở resolver, hoặc ngược lại.

| Triệu chứng | Ý nghĩa | Hướng điều tra |
|---|---|---|
| NXDOMAIN | Resolver trả lời tên không tồn tại. | Kiểm tra spelling, namespace, Service name, cluster domain và record mong đợi. |
| SERVFAIL | DNS server không thể hoàn tất truy vấn. | Kiểm tra CoreDNS logs, upstream DNS, plugin, recursion và tài nguyên DNS Pod. |
| Timeout | Client không nhận được phản hồi DNS trong thời hạn. | Kiểm tra route đến DNS Service, UDP/TCP 53, NetworkPolicy, CNI, node và CoreDNS capacity. |
| NOERROR nhưng không có record | Tên tồn tại theo DNS nhưng không có record phù hợp với loại truy vấn hoặc endpoint công bố. | Kiểm tra Service type, headless configuration và endpoint. |
| Trả IP cũ | Resolver hoặc client cache kết quả cũ, hoặc endpoint/DNS record chưa cập nhật. | Kiểm tra TTL, cache, EndpointSlice và cách client re-resolve. |
| Phân giải được nhưng connect timeout | DNS đã trả địa chỉ; lỗi nằm ở đường kết nối hoặc backend. | Kiểm tra Service, EndpointSlice, policy, dataplane, listener và server. |

### 6.1. NXDOMAIN: tên không tồn tại

Một số nguyên nhân thường gặp:

- Sai tên Service hoặc namespace.
- Client dùng short name từ namespace khác mà không thêm namespace.
- Dùng sai cluster domain.
- Service chưa được tạo hoặc đã bị xóa.
- Tên ExternalName hoặc tên bên ngoài không tồn tại.

Thử tên đầy đủ để loại trừ search path:

~~~bash
nslookup catalog.commerce.svc.cluster.local
~~~

### 6.2. SERVFAIL: DNS server gặp lỗi

SERVFAIL thường yêu cầu xem phía DNS server. CoreDNS có thể không truy vấn được upstream, cấu hình plugin lỗi hoặc thiếu tài nguyên. Kiểm tra Pod và log CoreDNS:

~~~bash
kubectl get pods -n kube-system -l k8s-app=kube-dns
kubectl logs -n kube-system -l k8s-app=kube-dns --tail=100
kubectl get service -n kube-system kube-dns
~~~

Tên label hoặc cách cài đặt DNS có thể khác tùy cluster. Xác nhận đúng deployment DNS trong môi trường đang vận hành.

### 6.3. Timeout: truy vấn không nhận được phản hồi

DNS thường sử dụng UDP port 53 và có thể dùng TCP port 53 trong một số trường hợp. NetworkPolicy, firewall, CNI hoặc node routing có thể chặn một trong các đường này. Nếu CoreDNS quá tải hoặc Pod DNS không Ready, truy vấn cũng có thể timeout.

Không nên mặc định rằng mọi DNS query đều dùng UDP hoặc chỉ cần mở UDP 53. Kiểm tra cả TCP khi cần, cùng metrics và logs của resolver.

### 6.4. DNS thành công nhưng không kết nối được

Khi DNS trả ClusterIP, hãy kiểm tra Service port/targetPort và EndpointSlice. Nếu endpoint rỗng hoặc không Ready, Service có thể không có backend phục vụ. Nếu endpoint có địa chỉ, kiểm tra listener trong Pod đích, NetworkPolicy, dataplane và đường đi từ client.

DNS chỉ trả lời câu hỏi “tên này ánh xạ tới đâu?”. Nó không xác nhận “địa chỉ đó có nhận kết nối không?” hoặc “ứng dụng trả lời đúng không?”.

## 7. NetworkPolicy và ranh giới kết nối

NetworkPolicy có thể kiểm soát ingress và egress của Pod khi CNI hỗ trợ thực thi chính sách. Một policy egress quá chặt có thể chặn Pod gửi DNS query đến DNS Service, khiến ứng dụng báo lỗi phân giải tên. Policy ingress có thể chặn kết nối đến Pod đích dù Service và EndpointSlice vẫn có dữ liệu hợp lệ.

Khi debug, cần kiểm tra cả hai phía:

- Pod nguồn có egress rule cho DNS và port của dịch vụ đích không?
- Pod đích có ingress rule cho traffic từ namespace/Pod nguồn không?
- DNS Pod có được phép nhận UDP/TCP 53 từ workload không?
- Có policy namespace hoặc policy cấp cluster từ nền tảng bảo mật khác không?

Ví dụ policy egress cho phép DNS đến Pod mang label DNS trong namespace kube-system và HTTPS tới một nhóm Pod đích sẽ cần selector và port đúng với cluster. Không sao chép selector mẫu mà chưa xác nhận labels thực tế.

NetworkPolicy là lớp L3/L4. Nó không thay thế xác thực ở tầng ứng dụng, TLS hoặc authorization. Một kết nối được policy cho phép vẫn có thể bị server từ chối do sai credentials, certificate hoặc logic nghiệp vụ.

## 8. Quy trình chẩn đoán theo thứ tự

Khi người dùng báo “dịch vụ chậm” hoặc “không resolve được tên”, hãy phân loại triệu chứng và đi qua các lớp sau.

### Bước 1: Xác định đúng nguồn và đích

Ghi lại:

- Namespace và Pod nguồn.
- Service name, namespace và port đích.
- Thời điểm xảy ra, tần suất và tỷ lệ lỗi.
- Lỗi là NXDOMAIN, SERVFAIL, timeout, refused hay HTTP error.
- Chỉ một Pod bị ảnh hưởng hay mọi replica/client đều gặp lỗi.

Nếu chỉ một Pod gặp lỗi, so sánh node, resolv.conf, policy, resource usage và log của Pod đó với Pod khỏe.

### Bước 2: Kiểm tra DNS

Từ Pod nguồn, xem resolver:

~~~bash
cat /etc/resolv.conf
nslookup catalog.commerce.svc.cluster.local
~~~

Nếu có công cụ dig:

~~~bash
dig catalog.commerce.svc.cluster.local
dig +tcp catalog.commerce.svc.cluster.local
~~~

So sánh truy vấn short name, namespace-qualified name và FQDN. Ghi nhận response code, latency, TTL và địa chỉ được trả về.

### Bước 3: Kiểm tra Service và EndpointSlice

~~~bash
kubectl get svc catalog -n commerce -o yaml
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n commerce -l app=catalog -o wide
~~~

Đối chiếu selector, port, targetPort, endpoint addresses và condition ready/serving/terminating. Kiểm tra readiness probe và trạng thái Pod.

### Bước 4: Kiểm tra kết nối TCP

Nếu container có netcat:

~~~bash
nc -vz -w 3 catalog.commerce.svc.cluster.local 8080
~~~

Kết quả này chỉ kiểm tra khả năng mở kết nối TCP tới địa chỉ và port. Nó không kiểm tra TLS, HTTP routing, authentication hoặc nghiệp vụ.

Nếu kết nối tới ClusterIP thất bại nhưng kết nối trực tiếp Pod IP thành công, điều tra Service dataplane, selector, port/targetPort và EndpointSlice. Nếu cả hai đều thất bại, kiểm tra listener, policy, route, CNI và trạng thái Pod đích.

### Bước 5: Đo từng mốc latency

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  http://catalog.commerce.svc.cluster.local:8080/health
~~~

So sánh cold/warm request, ClusterIP/Pod IP trong môi trường chẩn đoán phù hợp và nhiều lần đo. Không kết luận từ một mẫu duy nhất; xem P50/P95/P99 cùng error rate.

### Bước 6: Kiểm tra giới hạn kết nối và năng lực server

Quan sát:

- Connection pool active/idle/pending và pool wait time.
- Số connection đến từng endpoint.
- File descriptor và socket state.
- Ephemeral port, conntrack và packet drops.
- Server accept queue, worker/thread pool và active request.
- CPU throttling, memory pressure và dependency latency.

Nếu HPA tăng replica, kiểm tra tổng connection từ tất cả Pod. Một pool có vẻ nhỏ ở từng Pod vẫn có thể vượt max connection của database khi số replica tăng.

### Bước 7: Đối chiếu NetworkPolicy và dataplane

~~~bash
kubectl get networkpolicy -A
kubectl get pods -n kube-system -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Xem log và metrics của CoreDNS, CNI, kube-proxy hoặc dataplane thay thế theo cách cluster triển khai. Chỉ thay đổi policy hoặc cấu hình node sau khi xác định được luồng bị chặn và phạm vi ảnh hưởng.

## 9. Ví dụ: API chậm sau khi tăng replica

Một API orders gọi catalog qua ClusterIP. Ban đầu có 3 replica orders, mỗi Pod có connection pool tối đa 20. Khi tải tăng, HPA mở rộng lên 12 replica.

Tổng số kết nối lý thuyết từ orders đến catalog có thể tăng từ:

\[
3 \times 20 = 60
\]

lên:

\[
12 \times 20 = 240
\]

Nếu catalog hoặc database phía sau chỉ chịu được 150 kết nối, việc scale orders có thể làm server đích quá tải dù scheduler đặt Pod thành công và DNS vẫn phân giải bình thường.

Triệu chứng có thể là:

- DNS lookup bình thường.
- TCP connect thành công ở một số request nhưng server queue tăng.
- P95/P99 latency tăng.
- Pool wait hoặc server active connection tăng.
- Một số request timeout hoặc nhận 503/5xx.

Cách xử lý nên xem xét đồng thời:

1. Đặt pool max theo ngân sách kết nối toàn hệ thống, tính cả maxReplicas.
2. Tái sử dụng connection thay vì tạo mới cho mỗi request.
3. Giới hạn concurrency hoặc dùng queue/backpressure để không đẩy tải vượt năng lực server.
4. Scale catalog/database phù hợp nếu có thể và có đủ tài nguyên.
5. Đặt timeout và retry có giới hạn; tránh retry đồng loạt gây retry storm.
6. Theo dõi phân bố connection giữa endpoint và cân nhắc cơ chế L7 nếu cần cân bằng theo request.

Tăng timeout đơn thuần có thể làm nhiều request chờ lâu hơn và giữ connection lâu hơn, khiến pool cạn nghiêm trọng hơn. Timeout cần dựa trên latency budget và mục tiêu dịch vụ.

## 10. Thiết kế timeout và retry để tránh khuếch đại sự cố

Một hệ thống phân tán cần timeout ở nhiều lớp:

- DNS timeout: thời gian chờ resolver.
- Connection pool timeout: thời gian chờ lấy connection.
- Connect timeout: thời gian thiết lập TCP.
- TLS handshake timeout: thời gian thương lượng TLS.
- Read/response timeout: thời gian chờ dữ liệu phản hồi.
- End-to-end deadline: tổng thời gian client cho phép một request hoàn tất.

Các timeout phải phối hợp. Nếu connect timeout dài hơn deadline còn lại, request sẽ thất bại ở deadline trước khi connect timeout có ý nghĩa. Khi gọi nhiều dịch vụ nối tiếp, mỗi dependency cần nhận phần ngân sách còn lại.

Retry có thể giúp vượt qua lỗi tạm thời nhưng cũng có thể khuếch đại tải:

- Giới hạn số lần retry.
- Dùng exponential backoff và jitter để tránh client retry cùng lúc.
- Chỉ retry lỗi có khả năng tạm thời.
- Không retry vô điều kiện các thao tác có side effect.
- Dùng idempotency key hoặc request ID cho thao tác cần chống trùng.
- Giới hạn tổng thời gian retry trong deadline của request.

Nếu một service đang quá tải, nhiều client timeout rồi retry ngay có thể tạo thêm traffic, khiến service càng chậm. Circuit breaker, bulkhead và concurrency limit có thể giúp cô lập dependency lỗi, nhưng cần cấu hình theo hành vi tải và khả năng phục hồi của ứng dụng.

## 11. Những hiểu lầm thường gặp

- **“DNS phân giải thành công nghĩa là Service hoạt động.”** DNS chỉ trả địa chỉ; cần kiểm tra EndpointSlice, dataplane, policy và listener.
- **“ClusterIP là IP của một Pod.”** ClusterIP là địa chỉ ảo ổn định của Service; backend Pod có thể thay đổi.
- **“Service cân bằng từng HTTP request.”** Dataplane L4 thường phân phối theo kết nối/flow. Nhiều request trên keep-alive có thể cùng tới một backend.
- **“Pod IP không đổi nên có thể ghi cứng.”** Pod replacement có thể tạo IP mới; dùng Service name cho discovery ổn định.
- **“DNS cache luôn hết hạn đúng TTL.”** Runtime hoặc ứng dụng có thể cache theo chính sách riêng và giữ kết nối đã mở.
- **“Timeout và connection refused là một lỗi.”** Refused thường cho biết kết nối bị từ chối chủ động; timeout thường không nhận phản hồi kịp thời. Cần kiểm tra listener, route, policy và packet loss.
- **“Tăng replica luôn tăng throughput.”** Pool connection và dependency có thể quá tải khi số client tăng.
- **“Tăng timeout là giải pháp cho request chậm.”** Timeout dài hơn có thể giữ connection và request lâu hơn, làm cạn pool.
- **“NetworkPolicy cho phép kết nối thì request sẽ thành công.”** Policy chỉ kiểm soát luồng mạng ở phạm vi hỗ trợ; TLS, authentication và logic ứng dụng vẫn có thể từ chối.
- **“CoreDNS là nơi duy nhất có thể cache DNS.”** Resolver của Pod, thư viện ứng dụng, NodeLocal DNSCache và upstream resolver cũng có thể cache.

## 12. Câu hỏi tự kiểm tra

1. DNS record của ClusterIP Service khác headless Service như thế nào?
2. Vì sao tên Service vẫn có thể phân giải thành công trong khi EndpointSlice không có endpoint Ready?
3. Những thành phần nào đóng góp vào end-to-end latency của một request?
4. Vì sao P99 latency có thể tăng mạnh trong khi P50 vẫn ổn định?
5. Khi HPA tăng từ 3 lên 12 replica, tổng connection pool tối đa thay đổi ra sao?
6. Connection reuse giúp giảm áp lực ephemeral port như thế nào, và có thể ảnh hưởng phân phối tải ra sao?
7. Phân biệt NXDOMAIN, SERVFAIL, timeout và connection refused bằng dấu hiệu nào?
8. Vì sao DNS query có thể timeout khi NetworkPolicy egress chặn UDP/TCP 53?
9. Khi Service DNS phân giải đúng nhưng connect timeout, cần kiểm tra những lớp nào?
10. Retry không giới hạn có thể làm sự cố quá tải nghiêm trọng hơn như thế nào?

Đánh giá networking trong cluster cần nối ba góc nhìn: tên dịch vụ có phân giải đúng không, kết nối có được thiết lập và duy trì trong giới hạn tài nguyên không, và ứng dụng có xử lý request trong latency budget hay không. Service, EndpointSlice, DNS và dataplane cung cấp cơ chế tìm và chuyển lưu lượng; client và server vẫn phải quản lý connection pool, timeout, retry, concurrency và khả năng phục vụ. Khi đo từng chặng và đối chiếu đúng tín hiệu, đội ngũ có thể phân biệt lỗi phân giải tên với lỗi kết nối hoặc quá tải, từ đó xử lý đúng nguyên nhân.

