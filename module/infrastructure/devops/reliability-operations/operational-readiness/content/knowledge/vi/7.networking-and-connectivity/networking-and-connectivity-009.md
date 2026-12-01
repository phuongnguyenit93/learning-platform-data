# Chuẩn bị cách chẩn đoán và khôi phục các sự cố kết nối phổ biến

Một dịch vụ có thể chạy bình thường trên máy chủ nhưng người dùng vẫn không truy cập được vì DNS phân giải sai, route không đúng, firewall chặn kết nối, TLS handshake thất bại, load balancer không có backend khỏe mạnh hoặc ứng dụng không lắng nghe trên địa chỉ và cổng dự kiến. Những lỗi này thường xuất hiện dưới cùng một triệu chứng như timeout, connection refused hoặc HTTP 5xx, nhưng nguyên nhân và cách khôi phục rất khác nhau.

Trong hoạt động **DevOps Reliability Operations – Operational Readiness**, đội ngũ cần chuẩn bị cách chẩn đoán và khôi phục các sự cố kết nối phổ biến trước khi đưa dịch vụ vào production. Mục tiêu là xác định nhanh phạm vi ảnh hưởng, tìm lớp mạng đang gặp vấn đề, áp dụng biện pháp khôi phục có kiểm soát và xác minh dịch vụ đã hoạt động trở lại. Runbook phải giúp người trực thực hiện được công việc ngay cả khi họ không phải người thiết kế hệ thống.

## Hiểu đường đi của một kết nối

Khi client gọi một API, yêu cầu thường đi qua nhiều lớp. Một lỗi ở bất kỳ lớp nào cũng có thể khiến người dùng không hoàn thành được thao tác.

~~~text
Client / User
    |
    v
DNS resolution
    |
    v
Client route, VPN, proxy
    |
    v
Firewall / Security group / Network ACL
    |
    v
Load balancer / Ingress / Gateway
    |
    v
Service listener and network policy
    |
    v
Application process
    |
    v
Downstream dependency
~~~

Đường đi thực tế có thể có thêm CDN, service mesh, NAT gateway, private endpoint, DNS resolver nội bộ hoặc nhiều lớp proxy. Trước khi chẩn đoán, cần biết client ở đâu, dịch vụ được truy cập bằng hostname và port nào, giao thức nào được sử dụng, đường đi qua những thành phần nào và dependency nào là bắt buộc.

Một nguyên tắc hữu ích là xác định **điểm cuối cùng kết nối còn thành công**. Nếu DNS trả về đúng địa chỉ nhưng TCP không thiết lập được, hãy tập trung vào route, firewall, listener và đường đi đến backend. Nếu TCP thành công nhưng TLS thất bại, kiểm tra certificate, hostname, thời gian hệ thống và cấu hình giao thức. Nếu TLS thành công nhưng HTTP trả 503, cần kiểm tra gateway, health check, backend và ứng dụng.

## Phân biệt các triệu chứng kết nối

Thông báo lỗi từ client là manh mối đầu tiên, không phải kết luận cuối cùng.

| Triệu chứng | Ý nghĩa thường gặp | Lớp cần kiểm tra trước |
|---|---|---|
| DNS name not found / NXDOMAIN | Resolver không tìm thấy tên hoặc record | DNS zone, record, search domain, resolver |
| DNS timeout | Client không nhận được câu trả lời từ resolver | DNS server, UDP/TCP 53, route, firewall |
| Connection timed out | Không nhận được phản hồi TCP trong thời gian chờ | Route, firewall, security group, network ACL, NAT, backend |
| Connection refused | Đích có thể truy cập nhưng không có listener phù hợp hoặc kết nối bị từ chối chủ động | Process, bind address, port, service target |
| No route to host / Network unreachable | Không có route hợp lệ hoặc có thiết bị mạng báo không thể chuyển tiếp | Routing table, gateway, subnet, VPN |
| TLS handshake failure | TCP đã có thể được thiết lập nhưng quá trình thương lượng TLS thất bại | Certificate, hostname, trust chain, protocol, cipher, SNI, mTLS |
| Certificate expired / hostname mismatch | Chứng thư hết hạn hoặc không khớp tên client truy cập | Certificate, SAN, chain, đồng hồ hệ thống |
| HTTP 502 / 503 / 504 | Proxy hoặc gateway không nhận được phản hồi backend phù hợp | Target health, upstream route, timeout, backend capacity |
| Intermittent packet loss | Kết nối lúc được lúc mất hoặc độ trễ biến động | Congestion, Wi-Fi/VPN, NIC, route, MTU, shared network |
| Slow connection setup | DNS, TCP, TLS hoặc proxy mất nhiều thời gian | Đo riêng từng giai đoạn thay vì chỉ nhìn tổng latency |

Phải ghi lại nguyên văn lỗi, thời điểm, hostname, địa chỉ IP đích, port, giao thức, client/source network và request ID nếu có. Thông tin này giúp so sánh giữa các client và tránh chẩn đoán dựa trên một lần thử duy nhất.

## Quy trình chẩn đoán theo thứ tự

### 1. Xác định phạm vi ảnh hưởng

Trước khi thay đổi cấu hình, hãy xác định:

- Một người dùng, một máy, một subnet, một vùng hay toàn bộ dịch vụ bị ảnh hưởng?
- Chỉ một hostname, endpoint, port hoặc giao thức gặp lỗi hay tất cả?
- Lỗi bắt đầu lúc nào? Có trùng với release, thay đổi DNS, firewall, route, certificate hoặc hạ tầng không?
- Lỗi liên tục hay gián đoạn? Có phụ thuộc vào vị trí, VPN, mạng văn phòng hoặc thiết bị không?
- Các dependency khác của dịch vụ có hoạt động không?

Thử từ ít nhất hai vị trí có ý nghĩa khi có thể, ví dụ một client trong cùng VPC và một client từ mạng bên ngoài. Nếu chỉ một nguồn bị ảnh hưởng, so sánh route, resolver, proxy và chính sách mạng của nguồn đó. Nếu tất cả nguồn đều lỗi, kiểm tra thành phần dùng chung như load balancer, ingress, DNS authoritative hoặc backend.

### 2. Kiểm tra DNS

DNS ánh xạ hostname sang địa chỉ IP và có thể cung cấp thêm record như CNAME, SRV hoặc TXT. Một record sai, cache cũ hoặc resolver không truy cập được có thể khiến client kết nối đến sai đích hoặc không thể bắt đầu kết nối.

Trên Linux:

~~~bash
# Xem resolver được cấu hình
cat /etc/resolv.conf

# Kiểm tra phân giải theo resolver hệ thống
getent hosts api.example.internal

# Tra cứu record A/AAAA và thông tin DNS
dig api.example.internal A
dig api.example.internal AAAA
dig api.example.internal CNAME

# Hỏi một resolver cụ thể để so sánh
dig @10.0.0.53 api.example.internal A
~~~

Trên Windows PowerShell:

~~~powershell
# Xem cấu hình DNS của adapter
Get-DnsClientServerAddress

# Tra cứu tên và record
Resolve-DnsName api.example.internal
Resolve-DnsName api.example.internal -Type A
Resolve-DnsName api.example.internal -Type AAAA

# Xem cache DNS cục bộ
Get-DnsClientCache
~~~

Khi kết quả không như mong đợi, kiểm tra:

- Record có đúng loại, địa chỉ, zone và môi trường không?
- TTL và thời điểm thay đổi có giải thích được cache cũ không?
- Client có đang dùng resolver đúng qua VPN hoặc mạng nội bộ không?
- Có record A nhưng thiếu AAAA, hoặc ngược lại khiến client ưu tiên đường IPv6 lỗi không?
- CNAME có trỏ đến tên còn tồn tại và có thể phân giải tiếp không?
- Split-horizon DNS có trả kết quả khác nhau theo mạng nguồn không?
- DNS forwarding, delegation và quyền truy vấn zone có hoạt động không?

Không nên xóa toàn bộ cache DNS trên diện rộng như phản xạ đầu tiên. Trước hết xác nhận record authoritative đã đúng và TTL của record cũ. Cache flush chỉ xử lý cache cục bộ; nó không sửa được record sai hoặc resolver không truy cập được. Thay đổi DNS production cần tuân thủ quy trình change và lưu lại giá trị trước/sau.

### 3. Kiểm tra địa chỉ IP và routing

Sau khi biết địa chỉ IP đích, xác minh client có route đến mạng đó qua gateway dự kiến hay không. Route sai, subnet thiếu route, VPN không quảng bá prefix hoặc route overlap có thể khiến gói tin đi nhầm đường.

Trên Linux:

~~~bash
# Xem địa chỉ và trạng thái interface
ip addr
ip link

# Xem bảng định tuyến
ip route
ip -6 route

# Xem route được chọn đến một đích
ip route get 10.20.30.40

# Xem đường đi ở mức hop nếu công cụ được cài đặt
traceroute 10.20.30.40
tracepath 10.20.30.40
~~~

Trên Windows:

~~~powershell
# Xem địa chỉ, gateway và cấu hình adapter
ipconfig /all

# Xem bảng route IPv4/IPv6
route print

# Theo dõi đường đi
tracert 10.20.30.40
~~~

Kiểm tra route ở cả hai phía khi có thể. Một route chiều đi đúng không chứng minh chiều về đúng; asymmetric routing có thể khiến firewall stateful hoặc thiết bị trung gian loại bỏ gói phản hồi. Traceroute cũng không phải bằng chứng tuyệt đối: router có thể không trả lời gói probe hoặc áp dụng rate limit, trong khi lưu lượng ứng dụng vẫn đi qua được.

Với kết nối qua VPN hoặc mạng cloud, xác minh:

- Tunnel có trạng thái up và route/prefix cần thiết đã được quảng bá không?
- Route table của subnet có route đến đích và route trả về không?
- Có CIDR overlap giữa hai mạng được kết nối không?
- NAT có thay đổi địa chỉ nguồn theo dự kiến không?
- Peering, transit gateway, virtual network gateway hoặc private endpoint có được cấu hình đúng không?
- Network policy hoặc route propagation có bị thay đổi sau một lần deploy không?

### 4. Kiểm tra TCP port và listener

Nếu DNS và route có vẻ đúng, kiểm tra TCP có thể thiết lập đến địa chỉ và port hay không. Không dùng ping thành công để kết luận một port ứng dụng đang mở; ICMP và TCP là các giao thức khác nhau và có thể bị lọc riêng.

Trên Linux:

~~~bash
# Kiểm tra TCP port từ client
nc -vz api.example.internal 443

# Xem socket đang lắng nghe và process sở hữu
sudo ss -lntup

# Xem kết nối TCP và trạng thái socket
ss -ant
~~~

Trên Windows PowerShell:

~~~powershell
# Kiểm tra TCP đến host và port
Test-NetConnection api.example.internal -Port 443 -InformationLevel Detailed

# Xem socket đang lắng nghe
Get-NetTCPConnection -State Listen
~~~

Nếu port bị từ chối, kiểm tra process có chạy không, có bind đúng địa chỉ không, port có đúng không và service có lắng nghe trên interface mà client truy cập không. Một ứng dụng chỉ bind vào `127.0.0.1` sẽ không nhận kết nối đến địa chỉ mạng của máy chủ. Nếu port timeout, kiểm tra firewall, security group, network ACL, route, NAT và thiết bị trung gian.

Không nên mở rộng firewall sang `0.0.0.0/0` để “thử cho nhanh”. Hãy xác định source, destination, port và giao thức cụ thể; kiểm tra cả rule chiều đi lẫn chiều về, thứ tự rule và chính sách mặc định. Mọi thay đổi cần giới hạn phạm vi và có phương án rollback.

### 5. Kiểm tra firewall, security group và network policy

Một kết nối TCP có thể bị chặn tại máy nguồn, máy đích, subnet, cloud security group, network ACL, Kubernetes NetworkPolicy hoặc firewall của nhà cung cấp. Cần lần theo đường đi và xác định nơi áp dụng chính sách.

Các điểm cần rà soát:

- Source CIDR và destination CIDR có đúng không?
- Port và protocol có khớp listener không?
- Rule có được gắn vào đúng instance, interface, subnet hoặc workload không?
- Network ACL có cho phép cả request và response theo cơ chế stateful/stateless của nền tảng không?
- Firewall host có rule mới hoặc rule ưu tiên cao hơn chặn kết nối không?
- Kubernetes NetworkPolicy có chọn đúng pod và cho phép ingress/egress cần thiết không?
- Security group của load balancer và backend có cho phép giao tiếp giữa hai lớp không?

Trên Linux, tùy hệ điều hành và công cụ quản trị, có thể xem trạng thái firewall bằng các lệnh chỉ đọc:

~~~bash
sudo nft list ruleset
sudo iptables -S
sudo firewall-cmd --list-all
~~~

Không phải máy nào cũng dùng cả ba công cụ. Hãy dùng công cụ quản lý chính thức của hệ điều hành và tránh thay đổi đồng thời nhiều hệ thống firewall vì có thể tạo ra các rule khó truy vết.

### 6. Kiểm tra TLS và certificate

Khi TCP port mở nhưng client báo lỗi TLS, kiểm tra hostname, certificate, chuỗi tin cậy và cấu hình thương lượng. Lỗi có thể do chứng thư hết hạn, SAN không chứa hostname, intermediate certificate thiếu, client không tin CA, SNI sai, protocol/cipher không tương thích hoặc mTLS thiếu client certificate.

~~~bash
# Xem certificate và quá trình handshake
openssl s_client -connect api.example.internal:443 -servername api.example.internal -showcerts

# Kiểm tra response và thời gian từng giai đoạn
curl -v --connect-timeout 5 https://api.example.internal/health
~~~

Các điểm cần xác minh:

- Certificate còn hiệu lực và có SAN khớp hostname mà client sử dụng không?
- Server gửi đủ intermediate certificate không?
- Client có trust root CA tương ứng không?
- Đồng hồ hệ thống có sai lệch khiến certificate bị coi là chưa hiệu lực hoặc đã hết hạn không?
- TLS version và cipher suite có được cả hai phía hỗ trợ không?
- SNI có gửi đúng hostname đến endpoint dùng virtual hosting không?
- Nếu dùng mutual TLS, certificate client, private key và trust bundle có đúng không?
- Certificate mới đã được nạp vào load balancer, ingress hoặc process chưa?

Không tắt xác minh certificate trong production như một cách khắc phục. Tùy chọn bỏ qua kiểm tra TLS chỉ có thể dùng trong thử nghiệm cô lập để khoanh vùng, và không được giữ lại trong cấu hình hoặc script vận hành. Khôi phục đúng bằng cách sửa certificate, trust chain, hostname hoặc cấu hình TLS.

### 7. Kiểm tra load balancer, ingress và gateway

Nếu client kết nối được đến load balancer nhưng nhận 502, 503 hoặc 504, cần kiểm tra cả frontend và upstream:

- Listener có đúng port, protocol và certificate không?
- Rule định tuyến có khớp hostname/path/header không?
- Target group hoặc backend pool có target khỏe mạnh không?
- Health check dùng đúng path, port, protocol và expected status code không?
- Security group hoặc firewall có cho phép load balancer gọi backend không?
- Timeout, keepalive và connection pool giữa gateway với upstream có phù hợp không?
- Backend có đủ capacity, thread/worker và connection không?
- Có thay đổi gần đây về ingress, service selector hoặc endpoint không?

Một health check chỉ kiểm tra `/` có thể trả 200 dù luồng nghiệp vụ quan trọng đang lỗi. Ngược lại, health check quá phụ thuộc vào tất cả downstream có thể đánh dấu toàn bộ instance unhealthy khi một dependency phụ bị gián đoạn. Health check nên phản ánh khả năng phục vụ chức năng cốt lõi và có phân biệt liveness với readiness.

### 8. Kiểm tra ứng dụng và dependency

Khi DNS, TCP, TLS và gateway đều hoạt động, hãy kiểm tra ứng dụng:

- Process có chạy và lắng nghe đúng interface/port không?
- Log có lỗi bind, timeout, connection reset hoặc pool exhausted không?
- Service discovery hoặc endpoint list có chứa backend đúng không?
- Ứng dụng có gọi dependency qua hostname, port và protocol đúng không?
- Timeout, retry và circuit breaker có tạo retry storm hoặc giữ kết nối quá lâu không?
- Connection pool, thread pool hoặc file descriptor có cạn không?
- Có khác biệt cấu hình giữa staging và production không?

Phân biệt lỗi kết nối giữa client và service với lỗi từ service đến dependency. Ví dụ, API có thể nhận request thành công nhưng trả 504 vì không kết nối được database. Khi đó cần kiểm tra cả hai đoạn kết nối và xác định đoạn nào tạo ra timeout.

## Đo riêng từng giai đoạn bằng curl và công cụ mạng

Một request HTTP tổng thể có thể mất thời gian ở DNS, TCP, TLS, server processing hoặc nhận dữ liệu. `curl` hỗ trợ hiển thị các mốc này để thu hẹp phạm vi:

~~~bash
curl -sS -o /dev/null \
  --connect-timeout 5 \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s starttransfer=%{time_starttransfer}s total=%{time_total}s code=%{http_code}\n' \
  https://api.example.internal/health
~~~

Diễn giải:

- `time_namelookup`: thời gian phân giải tên.
- `time_connect`: thời gian thiết lập kết nối TCP.
- `time_appconnect`: thời gian hoàn tất TLS handshake.
- `time_starttransfer`: thời gian đến byte phản hồi đầu tiên, bao gồm phần chờ server xử lý.
- `time_total`: tổng thời gian hoàn tất request.

Các mốc này giúp định hướng điều tra, nhưng không tự chỉ ra nguyên nhân. Ví dụ `time_starttransfer` cao có thể do ứng dụng chậm hoặc dependency chậm; cần kết hợp trace, log và metrics phía server.

Nếu cần quan sát gói tin, `tcpdump` có thể hỗ trợ xác định SYN có đi ra, SYN-ACK có quay về, có retransmission hoặc reset hay không:

~~~bash
# Chụp một lượng gói giới hạn cho host và port cụ thể
sudo tcpdump -ni any host 10.20.30.40 and port 443 -c 200
~~~

Packet capture có thể chứa địa chỉ, metadata hoặc payload nhạy cảm. Chỉ thực hiện khi được phép, giới hạn host/port, thời lượng, nơi lưu file và quyền truy cập; ưu tiên không giải mã hoặc lưu payload nếu không cần. Không chạy capture kéo dài trên node bận mà chưa đánh giá tác động.

## Các sự cố kết nối phổ biến và hướng khôi phục

| Sự cố | Nguyên nhân thường gặp | Hướng khôi phục có kiểm soát |
|---|---|---|
| DNS trả IP cũ | Record thay đổi nhưng cache chưa hết TTL, hoặc resolver đồng bộ chậm | Xác minh authoritative record, TTL và resolver; sửa nguồn record; chỉ flush cache ở phạm vi cần thiết sau khi xác nhận |
| DNS NXDOMAIN | Sai tên, thiếu record, sai zone hoặc delegation | Kiểm tra hostname, zone và record; khôi phục bản ghi đúng theo change process |
| TCP timeout | Firewall, route, security group, NAT hoặc backend không phản hồi | Xác định điểm chặn bằng flow log/route/packet; mở đúng luồng nguồn-đích-cổng hoặc khôi phục route |
| TCP connection refused | Process dừng, bind sai địa chỉ hoặc port không đúng | Khôi phục process/config, xác nhận listener và health check |
| TLS certificate error | Certificate hết hạn, sai SAN hoặc thiếu chain | Cấp/nạp certificate đúng, xác minh chain và hostname |
| HTTP 502/503 | Backend unhealthy, selector sai hoặc gateway không đến được upstream | Kiểm tra target health, service endpoints, ingress route và readiness; phục hồi backend hoặc rollback cấu hình |
| HTTP 504 | Backend/dependency chậm, timeout không phù hợp hoặc nghẽn connection pool | Đo thời gian từng hop, khôi phục dependency/capacity; điều chỉnh timeout chỉ khi có cơ sở |
| Packet loss/latency cao | Congestion, lỗi interface, route vòng, MTU hoặc mạng không ổn định | So sánh nhiều điểm đo, kiểm tra NIC/route/MTU và chuyển tuyến hoặc giảm tải theo runbook |
| Kết nối gián đoạn khi tải cao | NAT/conntrack/ephemeral port/connection pool cạn hoặc giới hạn LB | Kiểm tra số kết nối, port, conntrack và quota; giảm connection churn, giới hạn concurrency hoặc tăng capacity theo thiết kế |
| Chỉ một subnet không truy cập được | Route table, ACL, peering hoặc policy khác biệt | So sánh route/policy giữa subnet lỗi và subnet khỏe; sửa đúng ranh giới bị sai |

Không tăng timeout hoặc retry ngay khi thấy timeout. Retry không giới hạn có thể khuếch đại tải và làm sự cố lan rộng. Cần xác định liệu lỗi có tính tạm thời, request có an toàn để retry, có idempotency hay không và backoff có được áp dụng.

## Kiểm tra kết nối trong Kubernetes

Trong Kubernetes, kết nối có thể đi qua client, DNS cluster, Service, EndpointSlice, kube-proxy hoặc dataplane tương đương, NetworkPolicy, Ingress/Gateway và pod. Kiểm tra từng lớp giúp phân biệt service không có endpoint với pod không lắng nghe hoặc policy đang chặn.

~~~bash
# Kiểm tra service và endpoint slice
kubectl get svc -n <namespace>
kubectl get endpointslice -n <namespace>

# Xem pod và nhãn được service selector sử dụng
kubectl get pods -n <namespace> --show-labels -o wide
kubectl describe svc <service-name> -n <namespace>

# Kiểm tra ingress và network policy
kubectl get ingress -n <namespace>
kubectl get networkpolicy -n <namespace>

# Xem log DNS cluster nếu được phép
kubectl get pods -n kube-system -l k8s-app=kube-dns
~~~

Các câu hỏi thường gặp:

- Service selector có khớp label của pod không?
- EndpointSlice có địa chỉ backend và port đúng không?
- Pod có Ready không, readiness probe có thất bại không?
- CoreDNS có chạy và trả lời được truy vấn nội bộ không?
- NetworkPolicy có cho phép ingress/egress giữa namespace và pod không?
- Ingress/Gateway có trỏ đúng service name và service port không?
- Container có lắng nghe trên `0.0.0.0` hoặc địa chỉ phù hợp thay vì chỉ `127.0.0.1` không?
- Có khác biệt giữa port của container, `targetPort` và `port` của Service không?

Nếu cần kiểm tra từ trong cluster, dùng một pod chẩn đoán đã được phê duyệt hoặc container có sẵn công cụ:

~~~bash
kubectl exec -n <namespace> <pod-name> -- getent hosts <service-name>
kubectl exec -n <namespace> <pod-name> -- curl -v --connect-timeout 5 http://<service-name>:<port>/health
~~~

Không cài công cụ tùy tiện vào container production hoặc tạo pod đặc quyền chỉ để chẩn đoán. Nếu cần pod debug tạm thời, tuân thủ image đã duyệt, namespace, quyền, network policy, thời gian tồn tại và quy trình xóa sau khi hoàn tất.

## MTU, fragmentation và các lỗi khó tái hiện

Một kết nối có thể thiết lập được nhưng một số request lớn bị treo hoặc chậm nếu MTU không phù hợp trên đường đi. Tình huống này có thể xuất hiện qua VPN, overlay network, tunnel hoặc đường truyền có encapsulation.

Các dấu hiệu:

- Ping hoặc request nhỏ thành công nhưng payload lớn bị treo.
- TLS handshake hoặc truyền dữ liệu lớn thất bại không ổn định.
- Một số subnet hoặc đường VPN bị ảnh hưởng, trong khi đường khác hoạt động.
- Packet capture cho thấy retransmission hoặc ICMP fragmentation-needed không đến được nguồn.

Trên Linux có thể thử kiểm tra path MTU với công cụ phù hợp:

~~~bash
# Kiểm tra kích thước gói với DF trên một số hệ Linux
ping -M do -s 1472 10.20.30.40

# Công cụ trace path MTU nếu đã cài đặt
tracepath 10.20.30.40
~~~

Kích thước payload ping cần tính cả header IP/ICMP và phụ thuộc IPv4/IPv6. Không áp dụng một giá trị cố định cho mọi đường mạng. Khi phát hiện MTU mismatch, xác định MTU trên toàn đường đi, bao gồm tunnel và overlay. Thay đổi MTU ở production cần phối hợp các đầu kết nối và có kế hoạch rollback; thay một phía có thể làm tình hình xấu hơn.

## NAT, connection tracking và cạn cổng nguồn

Một dịch vụ có thể gặp lỗi kết nối khi tạo quá nhiều kết nối ngắn đến cùng một đích. Các giới hạn có thể nằm ở ephemeral ports, NAT gateway, connection tracking table, load balancer hoặc giới hạn kết nối của backend.

Các dấu hiệu thường gặp:

- Kết nối mới thất bại theo đợt trong khi kết nối đang mở vẫn hoạt động.
- Số lượng socket ở trạng thái TIME_WAIT hoặc số kết nối đồng thời tăng cao.
- NAT gateway báo thiếu port allocation hoặc connection tracking gần đầy.
- Lỗi tăng mạnh khi traffic tăng hoặc sau khi ứng dụng deploy/restart nhiều instance cùng lúc.

Nên kiểm tra:

- Số kết nối theo đích và theo trạng thái TCP.
- Connection pooling và keepalive của client.
- Tần suất tạo kết nối mới, retry và thời gian giữ socket.
- Ephemeral port range và giới hạn conntrack theo hệ điều hành.
- NAT port allocation, quota và metrics của cloud provider.
- Giới hạn connection của load balancer và backend.

Biện pháp thường dùng là tái sử dụng kết nối qua connection pool, cấu hình keepalive phù hợp, giới hạn concurrency, áp dụng backoff có jitter và tăng capacity NAT theo kiến trúc. Không tăng conntrack hoặc port range một cách mù quáng nếu chưa xác định giới hạn thực sự và tác động bộ nhớ.

## Runbook ứng phó sự cố kết nối

Runbook cần được viết theo hành động mà người trực có thể thực hiện và kiểm chứng. Một mẫu trình tự:

### Bước 1: Tiếp nhận và phân loại

1. Ghi thời điểm bắt đầu, dịch vụ, hostname, port, giao thức, client/source network và thông báo lỗi.
2. Xác định số lượng người dùng, vùng và luồng nghiệp vụ bị ảnh hưởng.
3. Kiểm tra thay đổi gần nhất về DNS, route, firewall, certificate, ingress, deployment hoặc nhà cung cấp.
4. Chọn mức độ sự cố theo impact và quy trình incident management.
5. Thông báo cho service owner và network/platform on-call theo escalation path.

### Bước 2: Thu thập bằng chứng không làm thay đổi hệ thống

1. Tra cứu DNS từ client lỗi và một nguồn khỏe mạnh để so sánh.
2. Kiểm tra route, gateway và đường đi đến IP đích.
3. Kiểm tra TCP port và listener.
4. Kiểm tra firewall/security group/network policy và flow logs.
5. Kiểm tra TLS certificate, hostname và handshake.
6. Kiểm tra load balancer, endpoint health và application logs.
7. Ghi timestamp, lệnh đã chạy, kết quả và nơi thu thập.

Ưu tiên các phép kiểm tra chỉ đọc trước. Nếu cần packet capture hoặc truy cập cấu hình nhạy cảm, xác nhận quyền, phạm vi và chính sách lưu trữ bằng chứng.

### Bước 3: Xác định lớp lỗi và chọn biện pháp

Đối chiếu triệu chứng với bằng chứng để khoanh vùng. Chỉ thay đổi lớp có bằng chứng đang sai. Ví dụ:

- Record DNS sai: sửa record tại nguồn quản lý và xác nhận TTL.
- Route bị mất: khôi phục route/prefix theo cấu hình đã phê duyệt.
- Firewall rule chặn: thêm hoặc khôi phục rule tối thiểu cho đúng nguồn, đích và port.
- Certificate sai: nạp certificate hợp lệ và xác minh chain/hostname.
- Backend unhealthy: khôi phục target, readiness hoặc cấu hình service.
- NAT/connection exhaustion: giảm connection churn, khôi phục pool hoặc tăng capacity theo quy trình.

### Bước 4: Thay đổi có kiểm soát

Trước khi thay đổi, lưu cấu hình hiện tại và ghi rõ người thực hiện, thời điểm, phạm vi, lý do cùng cách rollback. Nếu sự cố nghiêm trọng cần emergency change, tuân thủ quy trình khẩn cấp của tổ chức và ghi lại phê duyệt sau theo chính sách. Thực hiện một thay đổi có phạm vi nhỏ mỗi lần khi có thể để xác định tác động.

### Bước 5: Xác minh khôi phục

- DNS trả về kết quả đúng từ các resolver cần thiết.
- TCP handshake thành công từ các mạng nguồn đại diện.
- TLS xác minh đúng hostname, chain và thời hạn.
- Health check và backend target trở lại trạng thái khỏe mạnh.
- Request nghiệp vụ thành công, latency và error rate trở về mức chấp nhận.
- Không có packet loss, retry storm hoặc backlog tiếp tục tăng.
- Các client bị ảnh hưởng trước đó đã có thể truy cập lại, không chỉ máy của người xử lý.

### Bước 6: Đóng sự cố và ngăn tái diễn

Ghi lại nguyên nhân gốc, yếu tố góp phần, phạm vi ảnh hưởng, thời gian phát hiện/khôi phục, thay đổi đã thực hiện và bằng chứng xác minh. Tạo hành động theo dõi cho telemetry, cảnh báo, automation, cấu hình chuẩn, capacity hoặc tài liệu. Nếu phát hiện thiếu sót trong thiết kế, cập nhật ADR, risk register và hồ sơ ORR liên quan.

## Rollback và kiểm soát thay đổi mạng

Thay đổi DNS, route, firewall, certificate, NAT hoặc load balancer có thể ảnh hưởng nhiều dịch vụ. Runbook cần chỉ rõ:

- Cấu hình hiện tại và nguồn chuẩn (source of truth).
- Phạm vi thay đổi, người phê duyệt và người thực hiện.
- Điều kiện thành công và điều kiện dừng.
- Cách rollback về cấu hình đã biết là tốt.
- Tác động của cache, TTL, connection đang mở và propagation delay.
- Cách kiểm tra sau rollback từ nhiều điểm mạng.

Không phải thay đổi nào cũng có thể rollback tức thì. DNS cache có thể tiếp tục giữ record cũ đến hết TTL; connection đang mở có thể giữ route hoặc session cũ; certificate có thể đã được nạp ở một số node nhưng chưa đồng bộ toàn bộ. Vì vậy, cần dự kiến thời gian hội tụ và tránh đánh giá khôi phục chỉ từ một client.

## Ví dụ: API nội bộ không truy cập được sau thay đổi mạng

Giả sử sau một lần thay đổi subnet, người dùng trong mạng văn phòng không truy cập được `api.internal.example`, nhưng workload trong cùng VPC vẫn gọi API thành công.

Nhóm trực ghi nhận:

1. DNS từ client văn phòng trả về IP đúng; resolver trong VPN và resolver VPC có kết quả nhất quán.
2. `Test-NetConnection` từ văn phòng đến port 443 timeout, trong khi từ một VM trong VPC TCP thành công.
3. Route từ mạng văn phòng đến CIDR của subnet mới không có đường đi hợp lệ sau khi cập nhật VPN route.
4. Firewall và security group không thay đổi; flow logs cho thấy request không đến được subnet đích.
5. Nhóm network xác nhận prefix mới chưa được quảng bá qua VPN gateway.

Biện pháp khôi phục là bổ sung route/prefix theo change process, kiểm tra route chiều về và xác minh kết nối từ hai mạng nguồn. Sau khi cập nhật, nhóm kiểm tra TCP, TLS và request nghiệp vụ, đồng thời theo dõi error rate trong một khoảng thời gian. Hồ sơ sự cố ghi rõ route thiếu, thời điểm thay đổi, bằng chứng flow log và bài kiểm tra cần bổ sung vào checklist triển khai subnet.

Ví dụ này cho thấy kiểm tra DNS đơn lẻ không đủ. Việc so sánh từ nguồn khỏe mạnh và nguồn lỗi, cùng flow log và bảng định tuyến, giúp xác định chính xác lớp gây gián đoạn.

## Bằng chứng cần có trong Operational Readiness Review

Trước khi bàn giao, người rà soát nên xác minh:

- Sơ đồ luồng kết nối từ client đến service và các dependency quan trọng.
- DNS record, resolver, TTL, split-horizon behavior và owner quản lý zone.
- Route table, VPN/peering/transit path và đường đi hai chiều.
- Firewall, security group, network ACL và NetworkPolicy theo nguyên tắc tối thiểu.
- Port listener, load balancer, ingress/gateway, target health và readiness.
- Certificate inventory, ngày hết hạn, quy trình gia hạn/nạp lại và kiểm tra TLS.
- Dashboard về DNS errors, connection failures, latency, packet loss, target health và network saturation nếu có.
- Runbook cho các lỗi phổ biến, quyền truy cập công cụ chẩn đoán và escalation contact.
- Kết quả diễn tập hoặc kiểm thử từ các mạng nguồn đại diện.
- Quy trình change, rollback và lưu bằng chứng sau khi thay đổi.

Một dịch vụ chưa có đường kết nối được xác minh từ mạng người dùng, không có owner cho DNS/firewall hoặc không có cách xử lý certificate hết hạn có thể chưa sẵn sàng vận hành. Rủi ro kết nối nghiêm trọng cần được ghi nhận với người phụ trách, biện pháp giảm thiểu và quyết định Go/Conditional Go/No-Go.

## Những sai lầm thường gặp

- **Chỉ dùng ping:** ICMP thành công không chứng minh TCP port hoặc ứng dụng hoạt động.
- **Sửa DNS trước khi xác minh:** có thể tạo thêm cache và propagation issue trong khi lỗi nằm ở route hoặc firewall.
- **Mở firewall quá rộng:** tăng rủi ro bảo mật và làm khó truy vết nguyên nhân.
- **Tăng timeout/retry vô hạn:** che giấu lỗi và khuếch đại tải khi dependency suy giảm.
- **Bỏ qua chiều về:** route bất đối xứng hoặc rule stateful/stateless có thể làm response bị mất.
- **Tắt kiểm tra TLS:** làm suy yếu bảo mật thay vì khắc phục certificate hoặc trust chain.
- **Chỉ kiểm tra từ một điểm:** không phát hiện lỗi riêng của VPN, subnet, resolver hoặc vùng.
- **Đổ lỗi cho load balancer khi backend unhealthy:** bỏ qua listener, readiness, selector và network policy.
- **Thay nhiều cấu hình cùng lúc:** khó xác định thay đổi nào thực sự khôi phục dịch vụ.
- **Không kiểm tra sau rollback:** cấu hình đã quay lại nhưng cache, session hoặc route propagation vẫn chưa hội tụ.

## Duy trì khả năng chẩn đoán sau khi triển khai

Service owner cần xác định owner cho DNS, network path, firewall, certificate, load balancer và các dependency. Platform/network team duy trì sơ đồ kết nối, route, policy và công cụ chẩn đoán; nhóm phát triển duy trì listener, timeout, connection pool và telemetry ứng dụng; SRE/operations duy trì cảnh báo, runbook, escalation và diễn tập.

Rà soát lại hồ sơ khi thêm subnet, thay VPN, đổi DNS zone, thay certificate authority, đưa ingress/gateway mới vào sử dụng, thay nhà cung cấp hoặc mở rộng sang vùng khác. Sau mỗi sự cố, cập nhật triệu chứng, lệnh kiểm tra, bằng chứng và cách khôi phục để lần xử lý sau nhanh hơn.

Khả năng chẩn đoán và khôi phục kết nối là một phần của mức sẵn sàng vận hành. Khi đội ngũ hiểu đường đi của request, phân biệt được DNS, routing, TCP, TLS, gateway và application failure, đồng thời có runbook cùng bằng chứng kiểm chứng, dịch vụ có thể được hỗ trợ an toàn hơn khi đi vào production.
