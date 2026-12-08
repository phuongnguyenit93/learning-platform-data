# Đối chiếu lỗi kết nối Java với kết quả kiểm tra từ cùng môi trường tiến trình

## 1. Tình huống mở đầu: `curl` thành công nhưng ứng dụng Java vẫn thất bại

Một dịch vụ Java chạy trong container báo lỗi khi gọi `https://api.example.com/health`. Kỹ sư SSH vào node, chạy `curl` và nhận HTTP 200; một người khác chạy `nslookup` từ laptop và thấy tên miền phân giải bình thường. Nhóm vận hành kết luận “mạng tốt, Java lỗi” hoặc “Java lỗi nên phải đổi DNS” — cả hai kết luận đều **chưa có đủ bằng chứng**.

Trong thực tế, các phép thử đó có thể khác ứng dụng ở **network namespace, thời điểm, DNS resolver/cache, địa chỉ IP được chọn, tài khoản, proxy, TLS truststore, phiên bản JDK, bộ thư viện HTTP, socket đã tái sử dụng và timeout**. Thậm chí `curl` chạy bên trong cùng container cũng chỉ là **tiến trình khác**: nó không chia sẻ Java `InetAddress` cache, `SSLContext`, `ProxySelector` tùy chỉnh hay connection pool của ứng dụng.

Mục tiêu của bài là học cách đối chiếu **một lỗi kết nối Java cụ thể** với phép kiểm tra có độ tương đương cao nhất, đi từ host/pod đến *cùng runtime* và, khi cần, *ngay trong tiến trình JVM đang lỗi*. Không đổi DNS, firewall, routing hoặc JVM flags theo phỏng đoán; phải tạo được bằng chứng để xác định tầng gây lỗi.

**Phạm vi học thuật:** chương **Ứng dụng Java**, mô-đun **NETWORK_TROUBLESHOOTING**. Bài nối quy trình xác định triệu chứng/phạm vi ảnh hưởng với các bước kiểm tra DNS, IP, routing, TCP, TLS, HTTP và gRPC; ưu tiên đo đạc, log và đối chiếu gói tin.

### Kết quả cần đạt

Sau bài, học viên có thể:

1. Phân loại Java exception theo giai đoạn DNS → chọn IP/route → TCP connect → TLS → HTTP/gRPC → connection pool và deadline.
2. Xếp hạng mức tương đương của phép thử từ laptop, node, pod, container mới đến probe thực hiện trong JVM đang gặp lỗi.
3. Ghi được tuple, URL, thời điểm, network namespace, image/JDK, proxy, resolver, truststore và client configuration mà không làm lộ bí mật.
4. Dùng lệnh đọc-only trên Linux/Windows và Kubernetes; biết vì sao `nslookup`, `getent`, `curl` hay `Test-NetConnection` không tự đại diện cho Java.
5. Viết và chạy một Java network probe có giới hạn cho DNS, direct TCP và HTTPS; hiểu giới hạn của probe chạy trong JVM khác.
6. Phân biệt DNS cache của `InetAddress`, proxy Java, TLS JSSE, SNI, HTTP/2/ALPN, connection reuse và các timeout độc lập.
7. Ghép logs, OS socket state, capture và exception cause chain; đưa ra giả thuyết cạnh tranh với phép thử có khả năng bác bỏ.
8. Viết báo cáo sự cố thể hiện **điều kiện so sánh** và mức chắc chắn, thay vì kết luận “network OK” chỉ từ HTTP 200.

> **Nguyên tắc:** Chỉ so sánh hai phép thử như bằng chứng trực tiếp khi đã xác định rõ **cùng đích, cùng đường đi, cùng thời điểm, cùng cấu hình tầng liên quan**. Một kết quả dương tính tại tầng thấp không chứng minh tầng cao thành công; một kết quả âm tính từ một công cụ khác không tự chứng minh JVM gặp cùng lỗi.

Các IP `192.0.2.10`, `198.51.100.20`, `203.0.113.30`, IPv6 `2001:db8::20` và hostname `api.example.com` trong ví dụ thuộc phạm vi tài liệu. Các lệnh thử mạng chỉ dành cho endpoint đã được phép; đường dẫn cấu hình, log và stack trace có thể chứa IP nội bộ, token hoặc thông tin bảo mật.

## 2. Định nghĩa “cùng môi trường tiến trình” chính xác đến đâu?

### 2.1. Thang độ tương đương

| Nơi chạy phép thử | Điều gì có thể giống JVM lỗi? | Điều gì vẫn có thể khác? | Giá trị suy luận |
| --- | --- | --- | --- |
| Laptop quản trị | Có thể cùng hostname/port | DNS, mạng, proxy, truststore, routing, ACL, client IP | Chỉ chứng minh đường từ laptop |
| Node/VM chủ | Có thể cùng máy vật lý và uplink | Container network namespace, egress identity, NAT, service mesh, mount và Java process | Kiểm đường từ node, không phải pod |
| Pod khác cùng namespace K8s | Một số policy và resolver tương tự | Pod IP, node, NetworkPolicy selectors, sidecar, service account | Có giá trị đối chứng; không đồng nhất |
| Ephemeral debug container trong **cùng pod** | Thường chia sẻ network namespace/IP và một số routing policy | Image, filesystem, CA, environment, DNS tool, proxy/client stack | Kiểm đường ở mức pod/network; không tái hiện JVM |
| Tiến trình `curl`/`getent` trong **cùng app container** | Network namespace, container filesystem, một số env và DNS config | Process-specific proxy, Java cache, JSSE, HTTP library, pool và thời điểm | Kiểm cùng không gian OS, chưa phải cùng Java |
| JVM mới từ cùng JDK/image/config | JDK libraries và settings có thể được sao chép | JVM cache, flags runtime, secrets đã inject, live objects, sockets/pools | Tái hiện runtime gần hơn, nhưng là process mới |
| **Probe nội bộ trong JVM đang lỗi**, qua **chính client instance** | Network namespace, cached DNS, TLS/proxy/client config, connection pool, clock | Probe khác request nếu URI, header, deadline, auth, tải hoặc thời điểm khác | Mức tương đương cao nhất cho hành vi client |

“Cùng pod” không có nghĩa cùng image, không có nghĩa dùng cùng CA certificate, và cũng không đảm bảo sidecar/interception rule tác động giống nhau trong mọi cấu hình. “Cùng JVM” nhưng dùng `new HttpClient()` khác instance production cũng có thể khác connection pool, resolver, trust manager và interceptor.

### 2.2. Những biến phải cố định trước khi so sánh

| Trục so sánh | Câu hỏi bắt buộc |
| --- | --- |
| **Request** | Cùng scheme, host, port, path, HTTP method, query, request body, redirect policy và Host header chưa? |
| **Thời điểm** | Có cùng incident window, timezone, clock offset, deployment/restart window không? |
| **Địa chỉ** | DNS trả A/AAAA nào, IP đích thực, IPv4 hay IPv6, DNS cache còn hiệu lực không? |
| **Nguồn** | Host/pod/container nào, source IP/ephemeral port, interface, namespace, user/UID nào? |
| **Đường đi** | Proxy/PAC, service mesh sidecar, egress gateway, NAT, VPN hay direct path? |
| **Java runtime** | JDK vendor/version/update, `java.home`, JVM flags, security properties, `java.net.*` flags? |
| **TLS** | SNI, hostname verification, truststore, key material/mTLS, protocols/ciphers, ALPN? |
| **Thư viện** | JDK HttpClient, HttpURLConnection, Apache HttpClient, OkHttp, Reactor Netty hay gRPC? |
| **Trạng thái sống** | DNS cache, keep-alive socket, stale pooled connection, JVM GC/load, thread starvation? |
| **Timeout** | DNS, pool acquire, connect, TLS handshake, read, request, retry/backoff và deadline? |

Hai kết quả “200” và “timeout” chưa mâu thuẫn nếu hai phép thử khác bất kỳ trục nào liên quan. Nhiệm vụ chẩn đoán là **tìm trục khác biệt có tác động**, không ép tất cả phép thử giống nhau bằng cách sửa hàng loạt cấu hình.

## 3. Chốt triệu chứng Java và khoanh đúng giai đoạn

### 3.1. Thu nguyên văn cause chain

Ghi exception **class, message, root cause và call-site**, không chỉ dòng log đã cắt:

~~~text
2026-12-08T10:05:03.218+07:00 service=orders
requestId=redacted-42 target=https://api.example.com/health
java.util.concurrent.CompletionException: ...
Caused by: java.net.ConnectException: Connection refused
~~~

Log trên **chỉ minh họa**; không có thông tin source socket, IP thực hay proxy nên chưa kết luận được đích nào từ chối. Một `CompletionException`/`ExecutionException` thường bọc nguyên nhân bên trong; gRPC hoặc framework cũng có thể chuyển thành status riêng.

### 3.2. Bảng exception → câu hỏi cần đo

| Dấu vết Java thường gặp | Giai đoạn ưu tiên điều tra | Không tự kết luận | Phép kiểm tra kế tiếp |
| --- | --- | --- | --- |
| `UnknownHostException` | Phân giải hostname, cache, hosts/NameService | DNS server chắc chắn chết | JVM `InetAddress` và resolver trong cùng namespace, DNS logs |
| `ConnectException: Connection refused` | TCP connect: RST/reject từ một điểm trên đường | Ứng dụng server chắc chắn đã crash | IP/port thực, SYN/RST capture, listener, proxy |
| `ConnectException: Connection timed out` hoặc `HttpConnectTimeoutException` | TCP connect timeout; route, filter, return path, backlog | Firewall là nguyên nhân duy nhất | SYN/SYN-ACK ở hai đầu, route, timeout |
| `NoRouteToHostException` | Local route hoặc ICMP unreachable/policy tùy OS | Thiếu default route chắc chắn | Route/interface/network namespace và packet evidence |
| `SocketTimeoutException: Read timed out` | Sau connect khi chờ dữ liệu/response | DNS hoặc TCP connect lỗi | TCP established, server response, pool, read timeout |
| `HttpTimeoutException` | HTTP request timeout theo JDK HttpClient | Luôn là network packet loss | Các phase, request deadline, proxy/backend logs |
| `SSLHandshakeException` | TLS handshake, certificate, protocol, SNI/mTLS | Chắc chắn CA thiếu | Full cause, JSSE/Schannel-server logs, cert chain |
| `SSLPeerUnverifiedException` | Hostname/peer verification tùy client | DNS resolution hỏng | Host/SNI, certificate SAN, trust policy |
| `SocketException: Connection reset` | TCP peer/thiết bị trung gian gửi RST hoặc socket state | JVM chủ động reset | RST source/time, idle timeout, proxy/LB |
| `SocketException: Broken pipe` | Gửi trên socket đã bị đóng/reset | NIC bị lỗi | Connection reuse, close/RST timeline |
| `BindException: Cannot assign requested address` | Local bind/source IP/ephemeral port/interface | Server đã từ chối | LocalAddress, ephemeral port/state, routing |
| gRPC `UNAVAILABLE` | Transport/channel, proxy, DNS, TLS hoặc upstream | Luôn DNS sai | gRPC transport logs, underlying cause/status |
| gRPC `DEADLINE_EXCEEDED` | RPC deadline gồm queue/connection/server work | Packet đã bị drop | Deadline breakdown, retries, server/gateway trace |

Các exception có thể được framework đổi tên hoặc bọc lại; **một class không tương đương một root cause**. Đọc full cause chain, message, thread state và client implementation.

### 3.3. Đừng đồng nhất các loại timeout

~~~text
lookup DNS  ->  chọn IP  ->  chờ connection-pool slot  ->  TCP connect
                                          |                    |
                                  pool-acquire timeout   connect timeout
                                                               |
                          TLS handshake -> gửi request -> chờ response
                             |                |                 |
                        TLS timeout       write timeout      read timeout
                                                               |
                      retries / redirect / proxy / total request deadline
~~~

Không phải thư viện nào cũng expose tất cả pha; một `request timeout` có thể bao gồm nhiều pha và nhiều retries. Muốn biết thời gian nằm ở đâu, cần **per-phase metrics**, client logs, JFR/packet trace trong cùng khoảng thời gian và endpoint server logs.

### 3.4. Phạm vi ảnh hưởng

Đối chiếu cùng target giữa các replica/pod/JVM: chỉ một instance, một node, một AZ, một IPv6 route, sau deploy/restart, sau idle 10 phút hay chỉ dưới tải? Nếu chỉ lỗi ở JVM chạy lâu nhưng JVM mới thành công, ưu tiên cache, pool, credential rotation, JVM properties cập nhật tại runtime hoặc exhaustion; không vội đổi DNS chung.

## 4. Quy trình kiểm tra ở host, container, pod nhưng tránh khẳng định quá mức

### 4.1. Linux: xác nhận process, OS namespace và socket

~~~bash
# Chỉ chạy trên host/container được phép; thay PID bằng PID thực tế.
ps -o pid,ppid,uid,user,lstart,args -p 1234
readlink /proc/1234/ns/net
readlink /proc/self/ns/net

# Tập trung socket TCP tới đích theo IP/port thật đã biết
ss -tanp '( dport = :443 or sport = :443 )'
ip address show
ip route get 198.51.100.20
cat /etc/resolv.conf
~~~

`/proc/1234/ns/net` khác `/proc/self/ns/net` nghĩa là hai tiến trình không cùng Linux network namespace. Nếu giống, điều đó vẫn **không** chứng minh cùng DNS cache, proxy, TLS trust, route policy do application, hoặc cùng network request. `ip route get` là quyết định route hiện tại cho một tuple giả định, không tái tạo lịch sử route hoặc mọi policy routing/socket marks của process.

Thao tác đọc `/proc/<PID>/environ` và command line có thể lộ passwords, bearer tokens, cloud credentials. Không dump tất cả biến môi trường để gửi ticket; nếu cần xác minh, làm theo quyền, chọn một số *tên* biến và redaction rõ ràng.

### 4.2. Linux: DNS/NSS và kiểm tra TCP/HTTPS từ cùng container

~~~bash
# DNS theo NSS/libc; có thể khác JVM resolver hoặc cache.
getent ahosts api.example.com

# Cụ thể DNS server khi có dig; không bắt buộc có trong image.
dig api.example.com A
dig api.example.com AAAA

# Thử request GET đọc-only tới endpoint đã phê duyệt.
# Không gắn token; lưu ý curl -v có thể ghi headers nhạy cảm.
curl --connect-timeout 3 --max-time 10 \
  --verbose https://api.example.com/health
~~~

Không cài đặt `curl` hoặc thay image production chỉ để chạy lệnh. Nếu image tối giản không có shell/getent/curl, dùng phương thức debug đã được tổ chức phê duyệt và ghi sự khác biệt image/filesystem. `dig` truy vấn DNS protocol; `getent` đi qua cơ chế NSS/libc; `InetAddress` đi qua logic Java và cache riêng. Ba phép thử **không đồng nhất**.

### 4.3. Kubernetes: chọn đúng namespace/pod/container

~~~bash
# Thay <namespace>, <pod>, <container> bằng đối tượng incident thực.
kubectl get pod -n <namespace> <pod> -o wide
kubectl exec -n <namespace> <pod> -c <container> \
  -- java -version
kubectl exec -n <namespace> <pod> -c <container> \
  -- cat /etc/resolv.conf

# Chỉ nếu image thật sự có sẵn getent
kubectl exec -n <namespace> <pod> -c <container> \
  -- getent ahosts api.example.com
~~~

`kubectl exec` tạo **tiến trình mới trong container**; công cụ đọc hệ thống sẽ gần giống network namespace/rootfs của app hơn so với node, nhưng vẫn không đọc trực tiếp DNS cache hoặc live connection pool trong JVM. Pod có nhiều containers/sidecar thì `-c` phải đúng; egress gateway, service mesh interception và NetworkPolicy có thể quyết định đường đi. Ephemeral debug container thường chia sẻ pod network, nhưng không mặc định cùng Java truststore, user, environment hoặc ứng dụng.

### 4.4. Windows: cùng máy chưa phải cùng JVM

~~~powershell
# Xem process và TCP socket bằng lệnh đọc-only
Get-Process -Id 1234 | Select-Object Id, ProcessName, Path, StartTime
Get-NetTCPConnection -OwningProcess 1234 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State

Resolve-DnsName api.example.com
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
~~~

`Test-NetConnection` không dùng JSSE truststore, `ProxySelector` hoặc HTTP client instance của Java. `Get-NetTCPConnection` là snapshot socket ở OS; socket có thể tồn tại sau khi request đã lỗi hoặc đã bị đóng trước khi bạn đọc. Windows process command line có thể chứa bí mật; chỉ thu phần tối thiểu sau khi được phép.

### 4.5. Bài học từ phép thử ngoài JVM

| Kết quả phép thử | Kết luận hợp lệ | Kết luận **không** hợp lệ |
| --- | --- | --- |
| `getent` thành công | NSS/libc giải tên trong process thử nghiệm | JVM đang dùng đúng IP và cache đã cập nhật |
| `curl` trả 200 trong container | Một curl process hoàn thành HTTP request với proxy/TLS config của nó | Production Java client sẽ hoàn thành |
| `Test-NetConnection` TCP success | TCP connect từ process kiểm thử tới endpoint đã chọn thành công | Java TLS handshake hoặc HTTP request thành công |
| `curl` bị TLS error | Curl CA/TLS policy không chấp nhận peer | JVM truststore chắc chắn thiếu CA |
| `curl --noproxy '*'` thành công | Direct path từ môi trường thử nghiệm hoạt động | Java có proxy lỗi (chưa biết Java có dùng proxy hay không) |

### 4.6. Đối chiếu phải ghi đủ “tứ giác”

Lập một dòng cho mỗi phép thử: **(môi trường, cấu hình/đường đi, đích thực tế, thời gian)**. Ví dụ:

~~~text
Java production: pod=orders-7c9, container=app, JDK=17.0.x,
  target=https://api.example.com/health, resolved=198.51.100.20,
  proxy=internal-proxy:3128, error=TLS handshake, t=10:05:03+07

curl from node: host=node-4, libc resolver, direct=yes,
  target=https://api.example.com/health, resolved=203.0.113.30,
  status=200, t=10:07:54+07

Hai phép thử này không tương đương ở proxy, DNS/IP, time và runtime.
~~~

Các giá trị trên là **mô phỏng**, không phải sự kiện có thật. Khi so sánh, nên dùng cùng cửa sổ incident và các yếu tố thực tế; nếu một trục không quan sát được thì đánh dấu **UNKNOWN**, không tự điền.

## 5. Xác định đúng JVM thực tế thay vì tin lệnh `java -version` bất kỳ

### 5.1. Runtime của ứng dụng có thể khác runtime trong shell

Một host có JDK 8, 11, 17 và 21; dịch vụ được khởi động bằng đường dẫn tuyệt đối tới JRE riêng trong image. Lệnh `java -version` trong terminal có thể dùng một bản khác qua `PATH`. Vì vậy phải lấy **Java executable, `java.home`, vendor, build/update và JVM options của tiến trình đang lỗi** khi có quyền.

Đối với HotSpot/OpenJDK có `jcmd`:

~~~bash
# Liệt kê JVM process mà jcmd hiện thấy, quyền có thể giới hạn
jcmd -l

# Chỉ đọc runtime metadata của PID đã xác minh
jcmd 1234 VM.version
jcmd 1234 VM.command_line
jcmd 1234 VM.flags

# Cần có chấp thuận vì toàn bộ system properties có thể lộ bí mật
jcmd 1234 VM.system_properties
~~~

`jcmd` không được đảm bảo có trong JRE tối giản, không phải JVM nào cũng hỗ trợ attach và attach có thể bị chặn bởi security policy, container PID namespace, JVM flags hoặc user. Dùng đúng công cụ tương thích với JVM và quyền được cấp; không tự bật attach/restart JVM production chỉ vì không đọc được. **VM.command_line**, **VM.system_properties** có thể chứa passwords, tokens, keystore paths, API endpoints và user details: không đẩy output thô lên ticket, chat hay kho mã nguồn.

Trên Windows, `jcmd.exe` (nếu có) có thể chạy từ JDK tương thích và PID trong cùng security context. Không giả định một bản `jcmd` cài trên laptop quản trị truy cập được JVM trong container từ xa.

### 5.2. Những nhóm JVM properties đáng đối chiếu

| Nhóm | Ví dụ | Tác động có thể |
| --- | --- | --- |
| Runtime | `java.version`, `java.vendor`, `java.home` | CA mặc định, protocol support, DNS/client behavior |
| IP family | `java.net.preferIPv4Stack`, `java.net.preferIPv6Addresses` | Thứ tự/loại địa chỉ được thử, tùy JDK |
| Proxy | `https.proxyHost`, `https.proxyPort`, `http.nonProxyHosts`, `java.net.useSystemProxies` | Direct/proxy path; không thay thế cấu hình library |
| TLS trust | `javax.net.ssl.trustStore`, `javax.net.ssl.trustStoreType` | Truststore được JSSE default sử dụng nếu không bị override |
| TLS identity | `javax.net.ssl.keyStore`, `javax.net.ssl.keyStoreType` | Client certificate cho một số TLS contexts |
| Security | `java.security.properties`, security provider ordering | TLS, crypto, caching behavior |
| Application | Spring/Apache/OkHttp/Netty/gRPC config, dependency versions | Custom resolver, proxy, trust manager, timeouts, pools |

Các giá trị có thể được đặt từ startup, cấu hình runtime hoặc object client chứ không hiện đầy đủ trong `VM.flags`. `JAVA_TOOL_OPTIONS` và `JDK_JAVA_OPTIONS` có thể được xử lý lúc JVM khởi động; in ra environment hiện tại của **một shell khác** không xác nhận chúng đã áp dụng cho JVM đang chạy. Một `System.setProperty` sau startup cũng không nhất thiết làm object/client đã khởi tạo cập nhật cấu hình.

### 5.3. Không đụng runtime khi chưa có kế hoạch kiểm chứng

Thay `-Djava.net.preferIPv4Stack=true`, JVM DNS TTL, `java.security`, `javax.net.ssl.trustStore` hoặc environment có thể yêu cầu restart, ảnh hưởng mọi request, và tạo sự cố mới. Trong STEP chẩn đoán, ưu tiên **đọc cấu hình đang hoạt động** và đo flow lỗi, rồi nêu một thay đổi tối thiểu có owner/rollback nếu đã có bằng chứng.

## 6. DNS: kiểm tra cùng JVM cache, không chỉ cùng `/etc/resolv.conf`

### 6.1. Các đường phân giải tên có thể khác nhau

~~~text
Java application
   |
   +-- application client custom resolver / Netty resolver?
   |      |
   |      +-- cache/library policy riêng (nếu có)
   |
   +-- java.net.InetAddress
          |
          +-- JVM-level positive/negative caching
          |
          +-- OS name resolution / hosts / configured resolver

OS tools (process khác):
   getent -> NSS/libc logic
   dig    -> DNS protocol query trực tiếp
   curl   -> resolver của curl/libc/c-ares tùy build
~~~

Sơ đồ khái quát: JDK và library implementation có thể khác. `InetAddress.getAllByName()` có thể trả lời từ cache JVM; `getent` hoặc `dig` chạy sau khi DNS đã đổi có thể thấy địa chỉ mới mà JVM vẫn dùng địa chỉ cũ.

### 6.2. Positive TTL và negative TTL

Trong các JDK phổ biến, `networkaddress.cache.ttl` và `networkaddress.cache.negative.ttl` là **Java security properties** điều khiển cache kết quả DNS dương/âm cho cơ chế tương ứng; chúng không chỉ là JVM `-D` system properties thông thường. Cấu hình có thể nằm trong file `java.security`, được chỉnh qua security API hoặc chịu tác động của implementation/security policy. **Không khẳng định một TTL mặc định cho mọi JDK/build**.

Mô hình lỗi:

~~~text
09:00 DNS answer A=198.51.100.20; JVM cache kết quả.
09:30 Service đổi IP sang 203.0.113.30.
09:40 dig/getent/curl từ shell trả IP mới.
09:40 JVM gọi từ client đã tồn tại vẫn thử IP cũ.
09:40 Java báo ConnectException/timeout.
~~~

Đây là ví dụ giả lập. Để kiểm:

1. Từ **JVM lỗi** ghi danh sách `InetAddress.getAllByName(host)`, thời điểm và lần resolve.
2. Ghi IP thực socket đã kết nối/đang thử nếu library cho phép, không đồng nhất với kết quả lookup đơn lẻ.
3. So record A/AAAA và TTL của resolver bên ngoài cùng thời điểm.
4. Xác minh library có custom async resolver/connection pool không.
5. So JVM mới với JVM lâu sống; nếu khác, kiểm cache/pool trước khi đổi DNS cluster.

Không dùng `-Dnetworkaddress.cache.ttl=0` như phép sửa phổ quát: trên nhiều JDK đó không phải cách đúng để cấu hình security property; TTL 0 còn tăng DNS load và có thể làm vấn đề khác tệ hơn.

### 6.3. IPv4/IPv6: cùng hostname chưa chắc cùng kết nối

Một hostname có thể trả A và AAAA. Java và `curl` có thể khác thứ tự chọn địa chỉ và cơ chế fallback, nhất là khi Java flags, JDK version và HTTP client khác nhau.

~~~text
api.example.com
  A     198.51.100.20
  AAAA  2001:db8::20

JVM application: thử IPv6 -> timeout
curl: thử IPv4 -> HTTP 200
~~~

Các IP là ví dụ. Khi kiểm, ghi **IP remote thực**, IP family, source interface, route, thời điểm và exception. `java.net.preferIPv4Stack` hoặc `java.net.preferIPv6Addresses` có tác động tùy JDK; không tự bật/tắt trên production để suy ra root cause.

### 6.4. DNS search domain, `ndots` và địa chỉ ngắn

Tên `orders-api` trong Kubernetes có thể được mở rộng theo search domains, `ndots`, namespace và DNS policy; FQDN `orders-api.svc.cluster.local` hoặc hostname external có đường lookup khác. Trong app, `InetAddress` hoặc custom resolver có thể áp dụng riêng cache/lookup; không so `nslookup orders-api` từ một namespace khác với Java trong pod hiện tại.

### 6.5. Kết luận DNS đúng mức

| Bằng chứng | Diễn giải |
| --- | --- |
| JVM báo UnknownHostException, `dig` shell OK | DNS path/cache/resolver trong JVM **còn phải kiểm** |
| JVM resolve IP cũ, resolver hiện tại trả IP mới | Gợi ý JVM/library DNS cache hoặc thời điểm khác |
| JVM resolve A/AAAA giống shell, nhưng connect khác | Chuyển sang IP selection, proxy, routing, TCP |
| Query DNS rời pod nhưng không có reply | Cần DNS server/network policy/capture hai đầu |
| Client đã dùng pooled socket cũ, không gọi DNS mới | Vấn đề có thể ở connection reuse, không phải lookup hiện tại |

## 7. Proxy và egress: `curl` direct không tương đương Java proxied

### 7.1. Proxy có nhiều lớp

~~~text
Java service
   |
   +-- Java client instance / ProxySelector
   |        |
   |        +-- HTTP CONNECT proxy (cho HTTPS)
   |        +-- SOCKS proxy (khi cấu hình)
   |
   +-- transparent sidecar / service mesh / egress gateway
   |
   +-- direct network path
~~~

`curl` có thể đọc `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY` trong environment; Java libraries **không có nghĩa vụ mặc định** dùng giống cách `curl` xử lý các biến này. Java có system properties như `https.proxyHost`, `https.proxyPort`, `http.nonProxyHosts`, và `java.net.useSystemProxies`; application code có thể cài `ProxySelector` riêng hoặc client-specific proxy.

### 7.2. Kiểm cùng proxy, đúng target

Ghi có/không và tên proxy (đã che thông tin nhạy cảm), kiểu proxy, cổng và bypass list theo request URI:

- Java `ProxySelector.getDefault().select(URI)` chỉ cho biết default selector trong môi trường gọi; **không chứng minh** Apache/OkHttp/Netty/gRPC client đang dùng selector đó.
- Proxy authenticates bằng Basic/Negotiate/mTLS có thể lỗi riêng; credentials không được in trong log.
- Với HTTPS qua HTTP proxy, TCP connect ban đầu có thể tới **proxy**, rồi HTTP `CONNECT` và TLS tunnel mới tới origin. `ConnectException` có thể là lỗi kết nối proxy, không phải origin.
- Proxy có thể tự resolve hostname; DNS IP ở client có thể không phải IP remote của origin.
- `NO_PROXY` / `http.nonProxyHosts` có syntax và matching semantics khác nhau; không sao chép wildcard giữa công cụ.

### 7.3. Bảng giả thuyết proxy

| Quan sát | Giả thuyết khả dĩ | Phép đối chứng |
| --- | --- | --- |
| Java timeout, `curl` direct 200 | Java có thể dùng proxy lỗi | Xác minh client proxy config/ProxySelector và TCP peer |
| Java proxied 200, `curl --noproxy '*'` timeout | Direct egress bị chặn, proxy path được phép | Xác minh policy egress; không buộc Java direct |
| Một pod thành công, pod khác lỗi | Sidecar/egress gateway/NetworkPolicy khác | So pod labels, sidecar status, egress logs và source IP |
| TLS hostname mismatch chỉ khi proxied | Proxy intercept/cert substitution hoặc sai target | So cert chain/SNI/truststore trên cùng path |

Không chạy `curl -k` hoặc tắt proxy chỉ để được 200 rồi coi như “đã sửa”. Một phép thử bypass làm thay đổi đường đi nên dùng để *so sánh có kiểm soát*, không thay thế đường production.

## 8. TCP: direct socket probe và production client có thể dùng hai đích khác nhau

### 8.1. Kết nối TCP trực tiếp trả lời câu gì?

`Socket.connect(new InetSocketAddress(ip, port), timeout)` thử TCP connect **trực tiếp tới IP/port** trong process thực hiện. Nó giúp phân biệt lỗi route/connect khi probe không dùng proxy. Nó **không** thử:

- HTTP CONNECT proxy, PAC, auth hoặc bypass rules.
- TLS SNI/truststore/mTLS/hostname verification.
- HTTP redirect, headers, credentials, content negotiation.
- Connection pool, retries, concurrency, gRPC channel state.
- Chính hostname resolution nếu đầu vào đã là IP.

Ví dụ:

~~~text
Production request → proxy.internal:3128 → api.example.com:443
Socket test       → 198.51.100.20:443

Socket direct thành công không chứng minh proxy path thành công.
~~~

### 8.2. So TCP connect với capture

Trong cùng cửa sổ:

~~~text
SYN → SYN-ACK → ACK        : TCP handshake hoàn tất
SYN → SYN → SYN → timeout : có retransmission; chưa biết hop mất
SYN → RST                 : từ chối/reject; xác minh source và middlebox
ACK/data → RST            : reset sau khi đã kết nối; có thể là idle timeout
~~~

Chụp `tcpdump`/`pktmon` (Windows) chỉ khi có quyền, filter theo IP/port và giới hạn thời gian/payload; log/trace có thể lộ nội dung nhạy cảm. Khi muốn kết luận drop ở đâu, phải so capture client-side với server/proxy/gateway-side hoặc telemetry tương đương. Việc JVM ném `ConnectException` không tự chỉ rõ router/firewall nào gây lỗi.

### 8.3. Lỗi bind, ephemeral ports và resource exhaustion

Các triệu chứng như `Cannot assign requested address`, `Too many open files`, connection pool acquire timeout hoặc số socket TIME_WAIT/CLOSE_WAIT bất thường có thể xuất hiện trên host đã cạn tài nguyên. Kiểm:

~~~bash
# Snapshot read-only; thay PID theo incident
ss -s
ss -tanp '( dport = :443 or sport = :443 )'
cat /proc/1234/limits
~~~

Trên Windows có thể dùng `Get-NetTCPConnection -OwningProcess 1234` và OS/network counters. Đọc limits phải có quyền; không tự tăng `ulimit`, ephemeral port range hoặc JVM pool size khi chưa xác định thực sự bị exhaustion.

## 9. TLS/JSSE: truststore và SNI là cấu hình **của JVM/client**

### 9.1. Phân tách TCP và TLS

~~~text
DNS OK → TCP connect OK → TLS ClientHello (SNI/ALPN)
                              |
                              v
                       ServerHello / certificate
                              |
                        trust + hostname check
                              |
                       HTTP request/response
~~~

`curl` có thể dùng CA store của OS, OpenSSL/Schannel/Secure Transport và phiên bản TLS khác Java. Một `curl https://...` thành công có thể đi đến cùng server nhưng **không chứng minh** Java JSSE truststore tin cùng certificate chain.

### 9.2. Những yếu tố TLS phải đối chiếu

| Yếu tố | Java có thể lấy từ đâu? | Dấu vết |
| --- | --- | --- |
| Trust anchors | JDK `cacerts`/`jssecacerts` theo distribution hoặc custom trust manager/store | `PKIX path building failed`, `CertPathValidatorException` |
| Truststore override | `javax.net.ssl.trustStore`, type, custom `SSLContext` | JVM khác shell/OpenSSL |
| Client certificate | JSSE key material, application-specific keystore, PKCS#11/provider | Server yêu cầu mTLS; handshake failure |
| Hostname verification | HTTPS client defaults hoặc library-configured verifier | `SSLPeerUnverifiedException`, SAN mismatch |
| SNI | TLS client sử dụng hostname/JSSE config; đôi khi bị override | Nhận cert của virtual host khác |
| Protocol/cipher | JDK update, `jdk.tls.*` settings, security provider, server policy | `handshake_failure`, no shared cipher |
| ALPN | JDK/client/library version, HTTP/2/gRPC stack | Chọn HTTP/1.1 thay HTTP/2 hoặc gRPC failure |
| Clock | Clock của process/host | Certificate not yet valid / expired |

Không khẳng định `cacerts` luôn là truststore thực tế: application có thể dựng `SSLContext` riêng, thư viện Netty có thể chọn TLS provider khác, hoặc container image không có truststore giống shell. Certificate chain ở proxy cũng có thể khác origin.

### 9.3. Kiểm chứng TLS bằng công cụ bên ngoài, nhưng ghi giới hạn

~~~bash
# Đối chiếu chain/SNI mà máy thử nghiệm nhìn thấy.
# Kết nối tới IP ví dụ nhưng giữ SNI và hostname verification.
openssl s_client -connect 198.51.100.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com

# Không dùng -k để biến lỗi certificate thành "thành công".
curl --verbose --connect-timeout 3 --max-time 10 \
  https://api.example.com/health
~~~

OpenSSL/curl không dùng JSSE truststore của JVM, và output certificate chain có thể khác nếu IP, route, proxy hoặc SNI không khớp. Không copy private key, keystore password, bearer token hoặc entire debug logs vào ticket.

### 9.4. Phân tích `PKIX path building failed`

Nếu log:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  unable to find valid certification path to requested target
~~~

Điều này chỉ ra Java không xây dựng được trust path cho chain thấy được theo context của client; nguyên nhân có thể gồm thiếu intermediate/CA, chain bị intercept, truststore khác, cert không còn hợp lệ, algorithm constraints hoặc custom trust policy. Hướng kiểm:

1. Xác định **host và SNI** mà client gửi; không đối chiếu certificate của endpoint khác.
2. Ghi JDK vendor/update và truststore đã được client dùng, bao gồm custom `SSLContext`.
3. So chain mà đúng proxy/origin trả trong incident.
4. Kiểm thời gian, SAN và policy; đối chiếu JSSE exception sâu hơn.
5. Nếu cần thay trust anchors, thực hiện qua quản lý chứng chỉ có phê duyệt; **không** cài “trust all”/vô hiệu hostname verification.

### 9.5. Khi nào bật JSSE debug?

Một số JDK hỗ trợ startup flag:

~~~text
-Djavax.net.debug=ssl,handshake
~~~

Debug có thể rất lớn và tiết lộ certificate details, hostnames, handshake metadata; phiên bản khác nhau có option tags khác. Chỉ bật trong lab/staging hoặc incident được phê duyệt với phạm vi và retention rõ. `javax.net.debug` thường được kích hoạt từ startup/runtime configuration cụ thể; không giả định có thể bật nó cho JVM production đang chạy mà không có kế hoạch.

## 10. Chính HTTP/gRPC client instance quyết định cách mạng hoạt động

### 10.1. Đừng coi “Java HTTP” là một stack duy nhất

| Client/framework thường gặp | Đặc điểm liên quan chẩn đoán | Thông tin cần ghi |
| --- | --- | --- |
| `HttpURLConnection` / `HttpsURLConnection` | API JDK truyền thống; redirects, proxy, default JSSE theo cách cấu hình | Timeout, redirect, proxy, SSL socket factory |
| `java.net.http.HttpClient` (JDK 11+) | HTTP/1.1 và HTTP/2, `HttpRequest` timeout, proxy selector, connection reuse | `HttpClient.Version`, selector, SSLContext, redirect policy |
| Apache HttpClient 4.x/5.x | Pool manager, route planner, socket/response timeouts, TLS strategy; API khác theo major version | Exact version, pool acquire/connect/response timeout, proxy route |
| OkHttp | Connection pool, DNS interface, proxy selector, TLS trust, redirects/retries | Client builder, DNS, EventListener, connection reuse |
| Reactor Netty / Spring WebClient | Event loops, Netty resolver, connection pool, SSL provider và reactive timeout operators | Reactor Netty version, connection provider, pending acquire, metrics |
| Spring RestTemplate | **Wrapper**, transport phụ thuộc RequestFactory (JDK/Apache/khác) | RequestFactory thực tế, timeout, interceptors |
| gRPC Java | ManagedChannel, name resolver, LB subchannel, keepalive, HTTP/2 transport, deadlines | Channel target, name resolver, LB policy, TLS/ALPN, status cause |

`Spring WebClient`/`RestTemplate` không tự nói được TLS provider, DNS cache hoặc connection pool. Cần lần theo concrete client implementation và phiên bản thư viện. Nếu chỉ chạy JDK `HttpClient` probe trong khi production dùng Netty custom resolver thì phép thử mới chỉ là đối chứng, **không** là tái hiện tương đương.

### 10.2. Thay đổi HTTP method/URL có thể đổi đường backend

GET `/health` trả 200 không chứng minh POST `/v1/orders` thành công:

- Backend route, ingress rule, WAF policy, auth scopes và rate-limit có thể khác.
- GET có thể đi cache/CDN, POST đi origin.
- Proxy bypass có thể theo hostname/path.
- HTTP/2 và HTTP/1.1 được xử lý qua những pool/gateway khác nhau.
- Connection cũ có thể đã established trước khi DNS hoặc certificate thay đổi.

Probe production cần dùng endpoint an toàn đã phê duyệt, không phát sinh giao dịch hoặc replay POST, không in bearer token/cookie. Nếu thử khác request thực, **ghi rõ điểm khác**.

### 10.3. Connection pool và stale sockets

~~~text
T0: JVM mở connection qua LB node A, giữ keep-alive.
T1: LB node A bị thay / idle connection bị proxy đóng.
T2: JVM tái sử dụng pooled socket cũ -> reset hoặc read timeout.
T3: curl process mới tạo TCP/TLS connection mới -> 200.
~~~

`curl` thành công trong cùng container **không bác bỏ** lỗi keep-alive/pool. Đối chiếu:

1. Request lỗi đang **tái sử dụng** connection hay tạo mới?
2. Pool queue/acquire wait, active/idle connections, max connections?
3. DNS/pool có còn trỏ tới IP đã bị thay không?
4. Idle timeout của server, proxy, firewall, LB và keepalive client?
5. Có retry không, retry có an toàn với method/idempotency không?

Không tăng max pool size hoặc tự bật aggressive retries ngay lập tức; một retry có thể làm duplicate payment/order hoặc tăng tải khi backend đang yếu.

### 10.4. gRPC cần kiểm cả target resolver và deadline

Ví dụ `ManagedChannelBuilder.forTarget("dns:///api.example.com:443")` có thể đi qua gRPC name resolver và LB policy; kết quả chọn subchannel không nhất thiết trùng với `InetAddress.getAllByName` ở một thời điểm. `DEADLINE_EXCEEDED` có thể bao gồm queue, resolution, connection attempt và server work; `UNAVAILABLE` có thể phản ánh transport/TLS/proxy hoặc upstream unavailable. Cần gRPC status cause, channel/subchannel telemetry, client-side trace và server-side request log. Không suy rằng DNS sai chỉ từ gRPC `UNAVAILABLE`.

## 11. Viết Java probe có giới hạn: DNS + direct TCP + HTTPS

Đây là **probe độc lập**, hữu ích cho lớp kiểm chứng “JVM mới cùng JDK/image”. Nó cho phép đọc DNS qua Java `InetAddress`, thử **direct TCP** tới từng IP và thực hiện GET bằng JDK `HttpClient` (JDK 11+). Probe **không** tự tái hiện custom client instance, connection pool, auth, service mesh filter đặc biệt, JVM cache sống lâu hoặc request production.

### 11.1. Mã Java 11+ chạy độc lập

~~~java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class JavaNetProbe {
    private static void showCauseTypes(Throwable cause) {
        int depth = 0;
        while (cause != null && depth < 8) {
            // Chỉ in tên class; message có thể chứa URL/token.
            System.out.printf("cause[%d]=%s%n",
                    depth, cause.getClass().getName());
            cause = cause.getCause();
            depth++;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java JavaNetProbe.java " +
                    "https://api.example.com/health");
            System.exit(2);
        }

        URI uri = URI.create(args[0]);
        String scheme = uri.getScheme();
        String host = uri.getHost();
        if (scheme == null || host == null ||
                (!scheme.equalsIgnoreCase("https") &&
                 !scheme.equalsIgnoreCase("http")) ||
                uri.getUserInfo() != null) {
            throw new IllegalArgumentException(
                    "Require http(s) URI with host and no user-info");
        }
        int port = uri.getPort() > 0
                ? uri.getPort()
                : (scheme.equalsIgnoreCase("https") ? 443 : 80);

        System.out.println("java.version=" +
                System.getProperty("java.version"));
        System.out.println("java.vendor=" +
                System.getProperty("java.vendor"));
        System.out.println("java.home=" +
                System.getProperty("java.home"));
        System.out.println("host=" + host + " port=" + port);

        ProxySelector selector = ProxySelector.getDefault();
        System.out.println("default ProxySelector class=" +
                (selector == null ? "(none)"
                        : selector.getClass().getName()));
        // Không in username/password hoặc toàn bộ system properties.

        InetAddress[] addresses;
        try {
            addresses = InetAddress.getAllByName(host);
            for (InetAddress address : addresses) {
                System.out.println("JVM resolved address=" +
                        address.getHostAddress());
            }
        } catch (Exception exception) {
            System.out.println("JVM resolution failed");
            showCauseTypes(exception);
            return;
        }

        // Thử từng IP trực tiếp. Phép thử này KHÔNG đi qua HTTP proxy.
        for (InetAddress address : addresses) {
            long start = System.nanoTime();
            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(address, port), 2000);
                long ms = (System.nanoTime() - start) / 1_000_000;
                System.out.printf(
                        "direct TCP OK remote=%s:%d local=%s ms=%d%n",
                        address.getHostAddress(), port,
                        socket.getLocalSocketAddress(), ms);
            } catch (IOException exception) {
                long ms = (System.nanoTime() - start) / 1_000_000;
                System.out.printf("direct TCP FAILED remote=%s:%d ms=%d%n",
                        address.getHostAddress(), port, ms);
                showCauseTypes(exception);
            }
        }

        HttpClient.Builder builder = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .version(HttpClient.Version.HTTP_1_1);
        if (selector != null) {
            builder.proxy(selector);
        }

        HttpClient client = builder.build();
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            System.out.println("HTTP status=" + response.statusCode());
            System.out.println("HTTP version=" + response.version());
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.out.println("HTTP probe interrupted");
            showCauseTypes(interrupted);
        } catch (Exception exception) {
            System.out.println("HTTP probe FAILED");
            showCauseTypes(exception);
        }
    }
}
~~~

**Giải thích chính xác các bước:**

1. `InetAddress.getAllByName` lấy danh sách IP bằng Java API trong **JVM chạy probe**; cache của nó không phải cache JVM production.
2. `Socket.connect` tới từng IP để khảo sát direct TCP; nếu production dùng HTTP CONNECT proxy thì đây chỉ là đường đối chứng.
3. `ProxySelector.getDefault()` được đưa vào **JDK HttpClient của probe** nếu tồn tại, nhưng production client có thể khác.
4. `HttpClient.Version.HTTP_1_1` được cố định để dễ so lần đầu; nếu production dùng HTTP/2/gRPC, cần kiểm ALPN/HTTP2 riêng, không dùng kết quả này làm kết luận tổng quát.
5. `Redirect.NEVER` tránh tự đi đến host khác; `GET` chỉ chạy trên endpoint được cho phép và idempotent theo thiết kế.
6. Probe chỉ in exception classes, không in full URL/exception message, response headers/body hoặc credentials. Nếu cần full exception, ghi vào log hạn chế quyền và redaction trước khi chia sẻ.

### 11.2. Chạy trong lab hoặc môi trường được phép

~~~bash
# JDK 11+ có thể chạy source-file mode, cần đúng runtime/JDK.
java JavaNetProbe.java https://api.example.com/health

# Hoặc biên dịch rồi chạy bằng JDK tương thích:
javac JavaNetProbe.java
java JavaNetProbe https://api.example.com/health
~~~

Trên Windows PowerShell, cách gọi tương tự nếu `java`/`javac` từ JDK tương thích có trên PATH; nếu service dùng JDK riêng, chọn đúng executable/JDK distribution. Đừng tự đưa source/JAR vào production container không có cơ chế change management. Một JRE/distroless image có thể không chứa compiler, source launcher hoặc shell.

### 11.3. Output mô phỏng và cách diễn giải

~~~text
java.version=17.0.x
java.vendor=Example JDK Vendor
java.home=/opt/java
host=api.example.com port=443
default ProxySelector class=sun.net.spi.DefaultProxySelector
JVM resolved address=198.51.100.20
JVM resolved address=2001:db8:0:0:0:0:0:20
direct TCP OK remote=198.51.100.20:443 local=/10.20.0.12:53042 ms=18
direct TCP FAILED remote=2001:db8:0:0:0:0:0:20:443 ms=2001
cause[0]=java.net.SocketTimeoutException
HTTP status=200
HTTP version=HTTP_1_1
~~~

Output minh họa, không phải kết quả thực nghiệm. Direct IPv6 TCP timeout nhưng HTTP 200 có thể do client chọn IPv4, proxy, fallback hoặc path khác; chỉ từ output này **không xác định** HTTP request đi IP nào. Muốn kiểm IP/socket được dùng, lấy client metrics/capture đúng thời điểm hoặc telemetry theo thư viện.

### 11.4. Nếu ứng dụng dùng Java 8

JDK 8 không có `java.net.http.HttpClient`. Với Java 8, có thể dùng `HttpsURLConnection` để kiểm HTTPS sơ bộ, nhưng nó vẫn là **một connection mới** và không tái hiện Apache/OkHttp/gRPC production client:

~~~java
import javax.net.ssl.HttpsURLConnection;
import java.net.URL;

public class LegacyHttpsProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Provide approved HTTPS URL");
        }
        URL url = new URL(args[0]);
        if (!"https".equalsIgnoreCase(url.getProtocol())) {
            throw new IllegalArgumentException("HTTPS only");
        }
        HttpsURLConnection connection =
                (HttpsURLConnection) url.openConnection();
        connection.setConnectTimeout(3000);
        connection.setReadTimeout(8000);
        connection.setInstanceFollowRedirects(false);
        try {
            System.out.println("HTTP status=" + connection.getResponseCode());
        } finally {
            connection.disconnect();
        }
    }
}
~~~

Đoạn Java 8 này dùng GET mặc định, không thêm credentials; chỉ dùng endpoint được phép và kiểm thực tế default proxy, trust manager, hostname verification đã được override hay chưa. Không kỳ vọng Java 8 `HttpsURLConnection` hỗ trợ cùng HTTP/2/ALPN behavior với gRPC client.

## 12. Probe ngay trong JVM đang lỗi: kiểm chứng có độ trung thực cao nhất

### 12.1. Vì sao chạy JVM mới vẫn chưa đủ?

JVM mới có thể giải được hostname do cache sạch, tạo socket mới, đọc truststore mới, nhận config mới nhưng production JVM vẫn:

- Giữ cache A/AAAA âm hoặc dương từ trước.
- Giữ client object với `ProxySelector`/`SSLContext` được khởi tạo trước khi config đổi.
- Giữ pool connection tới backend/LB cũ.
- Chạy custom NameResolver, Netty resolver, DNS-over-HTTPS hoặc sidecar route khác.
- Có event loop bị block, thread pool saturated hoặc pool acquire wait.
- Có service account credentials/keystore loaded in-memory khác.

Vì vậy phép thử tốt nhất là **gắn quan sát vào đúng client instance và request production**. Không cần tạo endpoint debug công khai hay yêu cầu dump toàn bộ environment.

### 12.2. Telemetry tối thiểu trong ứng dụng

Ở điểm được phép quan sát, ghi **có chọn lọc và đã che dữ liệu**:

~~~text
timestamp (UTC + timezone), request/correlation ID
service / replica / pod / process ID / JVM uptime
target scheme + host + port + route template (không log token/query)
client library + version + HTTP protocol + configured timeout/deadline
proxy or direct route, DNS resolver type, chosen remote IP nếu có
connection new/reused, local endpoint nếu có
phase: resolve / pool-acquire / connect / TLS / write / read
elapsed_ms từng phase, retry attempt, connection age
exception class + sanitized cause chain, gRPC status nếu có
server/proxy trace ID hoặc upstream log reference nếu có
~~~

Không log Authorization, Cookie, proxy credentials, private keys, TLS session secrets, full query strings chứa token hoặc passwords trong JVM system properties. Một diagnostic endpoint chỉ dành cho người có quyền, có audit, giới hạn requests và phải được loại bỏ/khóa sau khi chẩn đoán.

### 12.3. Hai kiểu probe nội bộ phải phân biệt

| Kiểu probe | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Gọi `InetAddress.getAllByName`/mở `new Socket` bên trong JVM | Kiểm Java DNS cache và direct network path cùng JVM | Vẫn khác custom resolver/proxy, pool và TLS của client production |
| Gửi probe qua **chính configured production client instance** | Dùng proxy, SSLContext, resolver, pool, middleware, timeout policy thực | Probe GET/headers/target/load khác request thật; có thể tạo side effects nếu không giới hạn |

Nếu lỗi xảy ra sau vài giờ idle, một probe tạo **client mới** có thể thành công trong khi client cũ reset. Đó là **chứng cứ cần điều tra pool/lifecycle**, không phải lý do tái tạo client mỗi request.

### 12.4. Không biến chẩn đoán thành lỗi vận hành mới

Probe phải: có deadline và rate limit; chỉ GET/HEAD tới endpoint an toàn; không gửi real credentials nếu không được phê duyệt; không ghi full response body; không chạy stress/load tests; không tạo hàng loạt socket; không yêu cầu restart/redeploy nếu chưa qua change process. Khi kiểm service thật, tránh tự động replay POST/PUT có tác động tài chính/trạng thái.

## 13. Đối chiếu Java log với OS, JFR, packet trace và server logs

### 13.1. Cùng cửa sổ thời gian, cùng flow

Một request Java thường đi qua nhiều ranh giới:

~~~text
Java call site
  |
  +-- client queue / connection pool
  |
  +-- Java DNS resolver/cache (khi thực sự cần lookup)
  |
  +-- TCP (direct hoặc tới proxy)
  |
  +-- TLS/ALPN (tới origin hoặc trong proxy tunnel)
  |
  +-- HTTP/2 / HTTP/1.1 / gRPC
  |
  +-- sidecar / proxy / LB / server
  |
  +-- application handler / dependencies
~~~

Tại mỗi ranh giới, ghi các dấu vết đồng thời: Java exception và elapsed time; actual remote/local socket; DNS/resolver info; proxy route; OS socket state; capture; proxy/server access logs. Nếu đồng hồ các máy khác nhau, ghi offset hoặc chỉ so timeline với mức chính xác phù hợp, không suy thứ tự microsecond.

### 13.2. Java Flight Recorder (JFR) — telemetry có điều kiện

Một số JDK/HotSpot versions hỗ trợ Java Flight Recorder. Có thể kiểm session đang hoạt động bằng lệnh đọc khi có quyền:

~~~bash
jcmd 1234 JFR.check
~~~

JFR có thể giúp nhìn event durations liên quan socket read/write, threads, allocation/GC và một số hoạt động mạng tùy JDK, recording settings và event availability. Nó không phải packet capture và không nhất thiết cho biết từng DNS lookup hay toàn bộ TLS state. Bật một recording mới trên production là **thay đổi live JVM**: có overhead, yêu cầu output path/quota, privacy review và phê duyệt. Không chạy thử `JFR.start` bừa bãi trên host đang tải cao.

Nếu đã được phê duyệt, cần thiết kế: profile/settings, event thresholds, duration, retention, local storage, process identity và cách ghép với request ID. Không dùng kết luận “JFR không có event → không có socket activity” nếu event chưa enable hoặc threshold bỏ qua.

### 13.3. Thread dump giúp phát hiện chờ pool/event loop

Trên HotSpot/OpenJDK có quyền:

~~~bash
# Chỉ lấy theo quy trình được phép; dump có thể rất lớn và nhạy cảm.
jcmd 1234 Thread.print -l
~~~

Nếu nhiều threads chờ lấy connection pool hoặc event loop bị block, request có thể timeout **trước TCP connect**. Thread dump là snapshot; cần phân biệt thời điểm lấy với lúc lỗi. Không gửi raw dump vì stack frame hoặc thread name có thể chứa URL/tenant data.

### 13.4. Packet capture: kiểm TCP có thật sự phát không

Trong lab hoặc incident được phê duyệt, capture ngắn theo tuple đã biết:

~~~bash
# Ví dụ Linux; filter này chỉ cho flow DIRECT tới IP ví dụ.
# Tránh full payload; nếu app dùng proxy phải filter proxy endpoint.
tcpdump -i any -nn -s 128 -c 100 \
  'host 198.51.100.20 and tcp port 443'
~~~

Trên Windows có thể dùng `pktmon` ở components phù hợp và đối chiếu ETL/drop events; `Get-NetTCPConnection` cho snapshot socket nhưng không thay packet trace. Nếu Java dùng HTTP CONNECT proxy, TCP handshake tới `proxy.internal:3128` chứ không phải `api.example.com:443`; nếu qua service mesh, packet trong container có thể đến sidecar/local redirect rồi mới ra uplink.

**Diễn giải bằng chứng theo tầng:**

| Java/OS evidence | Packet evidence | Nhận định ưu tiên |
| --- | --- | --- |
| `UnknownHostException` | Không có TCP SYN tới origin | Có thể lỗi trước TCP: DNS/cache/resolver; chưa biết nguyên nhân DNS |
| `ConnectException: refused` | SYN→RST | Có host/middlebox reject; xác minh sender và listener |
| Connect timeout | SYN lặp, không SYN-ACK tại client | Mất response hoặc đường connect; cần peer capture |
| Read timeout | TCP established; server chưa gửi app bytes | Cần server logs, proxy timing và pool/worker |
| TLS handshake error | TCP/TLS handshake hiện diện | Điều tra JSSE/trust/SNI/protocol, không gọi là TCP drop |
| Pool acquire timeout | Không có SYN mới cho request | Ưu tiên client pool/resource, không suy packet loss |

Packet capture không tự cho thấy HTTP status qua HTTPS mã hóa. Nếu ứng dụng đã nhận HTTP 403/504 thì tầng transport có thể đang hoạt động; cần access logs và upstream timings.

### 13.5. Đối chiếu với server và proxy để xác nhận ranh giới

| Câu hỏi | Client/JVM | Proxy/LB/Server |
| --- | --- | --- |
| Request có được gửi? | Client trace, write completion, TCP data | Access log, connection/request ID |
| Đích là IP nào? | Socket remote address, DNS chosen IP | LB/backend connection logs |
| Proxy có tham gia? | Selector/route and actual peer | Proxy CONNECT/access log |
| TLS handshake tới đâu? | JSSE/client logs | TLS termination/access log |
| Timeout ở phase nào? | Pool/connect/TLS/read/total timer | Upstream connect/response time, queue, app spans |
| Có request xử lý lại? | Retry attempt/idempotency key | Multiple request IDs và server logs |

Nếu client log có request ID mà server không thấy, chưa đủ để kết luận packet drop: có thể request chưa rời client pool, đi proxy khác, bị WFP/NetworkPolicy chặn, TLS chưa hoàn tất hoặc server log không ghi fail-before-handler.

## 14. Thiết kế phép thử so sánh có tính bác bỏ

Thay vì “chạy thêm vài lệnh” một cách ngẫu nhiên, đặt một **giả thuyết cụ thể** và một phép đo có thể bác bỏ.

### 14.1. Mẫu A/B matrix

| Giả thuyết | Phép thử A | Phép thử B | Kết quả củng cố | Lưu ý |
| --- | --- | --- | --- | --- |
| JVM cache IP cũ | Resolve trong JVM đang lỗi | Resolve trong JVM mới/cùng pod | JVM cũ còn IP cũ, mới có IP mới | Phải kiểm actual socket/IP và pool |
| Java đi proxy khác curl | Ghi production client route/peer | Curl forced proxy/direct theo cùng route | Chỉ route của Java gặp lỗi | Curl vẫn khác TLS/auth/HTTP stack |
| JVM truststore khác OS | HTTPS bằng JSSE cùng JDK/config | Curl/OpenSSL cùng SNI/peer | Java PKIX fail, curl trust OK | Cần xác định custom SSLContext |
| IPv6 path lỗi | Java connect riêng từng A/AAAA | OS route/capture cả hai family | IPv6 timeout, IPv4 thành công | Không tự đổi global JVM flags |
| Stale pooled socket | Trace reused vs new connection cùng client | So lần đầu sau idle và lần retry | Chỉ reused socket reset | Phải kiểm LB idle timeout |
| Pool saturation | Client pending acquire metrics | OS SYN count và pool active/idle | Acquire timeout không tạo SYN | Không lập tức tăng pool size |
| Server app chậm | Java request/read timing | Proxy/backend trace cùng ID | Server xử lý chậm đúng window | Có thể không liên quan DNS/TCP |

### 14.2. Chọn phép thử sao cho “chỉ đổi một biến”

Ví dụ thử IPv4/IPv6:

1. Cố định **cùng pod/container, thời điểm gần, cùng hostname, cùng port**.
2. Dùng probe Java để liệt kê A và AAAA cùng Java runtime.
3. Thử direct TCP từng IP; ghi source address/interface và timeout.
4. Nếu production dùng proxy, **tách hẳn** phép thử proxy; không dùng kết quả direct để kết luận proxy.
5. Nếu khác biệt giữa IP families rõ, kiểm route/ACL/return path/capture và thư viện client.
6. Chỉ đề xuất thay policy/flags sau khi có owner, bằng chứng và rollback.

### 14.3. Cố định Host/SNI khi muốn ghim IP

Khi thay kết quả DNS bằng một IP thử nghiệm, không đổi URL HTTPS sang `https://198.51.100.20/` rồi so trực tiếp, vì **Host/SNI/hostname verification** có thể đổi. `curl --resolve` thường giữ URL hostname và chỉ thay resolution của curl:

~~~bash
# Chỉ trên endpoint/IP đã được cấp phép, không thêm credentials.
curl --resolve api.example.com:443:198.51.100.20 \
  --connect-timeout 3 --max-time 10 \
  https://api.example.com/health
~~~

Đây vẫn là **curl**, không phải JVM DNS cache hoặc production connection pool. Nếu production đi proxy, curl `--resolve` có thể không ghim đích origin như mong muốn vì proxy xử lý DNS; phải ghi route thực và xem help của công cụ. Không sử dụng `-k` hay bỏ hostname verification để ép phép thử thành công.

### 14.4. Khi retry thử nghiệm có thể gây hại

Không gửi hàng loạt requests để “đủ mẫu” khi backend có quota/billing hoặc side effects. Một retry POST/PUT/transaction có thể tạo dữ liệu trùng nếu server xử lý xong nhưng client đọc response timeout. Dùng GET health endpoint được phép, rate limit, request ID và phương thức đọc logs khi cần thay cho replay.

## 15. Quy trình phân luồng từ symptom đến nguyên nhân có bằng chứng

~~~text
Java exception / gRPC status + request ID
                       |
                       v
Ghi phase, đích, thời điểm, replica/JVM
                       |
                       v
Đọc network namespace, route, proxy, JDK/client config
                       |
                       v
JVM resolve hostname / chosen A-AAAA / actual peer
                       |
           +-----------+-------------+
           |                         |
           v                         v
     DNS/selection lỗi         DNS/selection phù hợp
           |                         |
           v                         v
  Cache/resolver/NSS          Pool acquire / TCP connect
                                     |
                            +--------+--------+
                            |                 |
                            v                 v
                        TCP fail           TCP OK
                            |                 |
                            v                 v
                     Route, RST,            TLS/ALPN
                     SYN, policy              |
                                          +---+---+
                                          |       |
                                          v       v
                                       TLS fail  TLS OK
                                          |       |
                                          v       v
                                  JSSE/CA/SNI   HTTP/gRPC
                                                  |
                                                  v
                                     Proxy/backend/timeout/status
                                                  |
                                                  v
                             Ghép Java logs + OS/capture + peer logs
                                                  |
                                                  v
                           Kết luận/giới hạn + next falsification test
~~~

**Thứ tự thao tác chi tiết:**

1. **Định danh lỗi:** full exception cause chain, request ID, URI chuẩn hóa không secrets, HTTP method, trạng thái và deadline.
2. **Khoanh phạm vi:** một JVM/pod hay nhiều? Trong cùng incident window? Có tương quan deploy, DNS change, cert rotation hoặc idle/load?
3. **Định danh JVM:** process/PID, JDK vendor/update, uptime, Java executable, client implementation và config; không dump bí mật.
4. **Kiểm môi trường:** namespace, IP/source route, VPN/service mesh, proxy, OS resolver và TLS trust context.
5. **Kiểm DNS trong JVM:** kết quả `InetAddress` hoặc custom resolver, cache TTL/policy, actual remote IP, IPv4/IPv6.
6. **Kiểm pool và socket:** request đã lấy slot chưa? kết nối reused hay new? có SYN? trạng thái socket/local bind?
7. **Kiểm TLS:** cert chain, truststore/SSLContext, SNI, hostname verification, mTLS, ALPN/protocol.
8. **Kiểm HTTP/gRPC:** status/headers redacted, redirects, proxy CONNECT, gRPC deadline/status, retries và server trace.
9. **Đối chiếu độc lập:** JVM client telemetry, OS sockets/capture, proxy/LB logs và server access/app metrics cùng timestamp.
10. **Kết luận:** vùng lỗi có bằng chứng, nguyên nhân chưa xác minh, điều kiện so sánh và phép thử kế tiếp ít xâm lấn nhất.

### 15.1. Khi chỉ có 15 phút triage

Ưu tiên thu năm thứ trước khi sự cố biến mất: **(1) cause chain + request ID, (2) JVM/pod/route identity, (3) actual target/peer/proxy, (4) timestamp/timeout phase, (5) server/proxy log match**. Một snapshot JVM flags và socket state theo quyền có thể hữu ích; đừng tốn toàn bộ thời gian chạy `nslookup` trên laptop không nằm trong path sự cố.

## 16. Mười tình huống chẩn đoán thực tế

### Tình huống A — `curl` đúng IP mới, JVM lâu sống còn trỏ IP cũ

**Triệu chứng:** Một Java service được chạy liên tục nhiều ngày báo `ConnectException: Connection timed out` sau khi backend đổi địa chỉ; service vừa restart lại hoạt động.

**Quan sát:** `dig` và `getent` trong container trả `203.0.113.30`. Telemetry của JVM còn lỗi ghi `198.51.100.20` là remote peer; lần lookup/probe Java mới có IP mới. Không có proxy. Server backend mới hoạt động với IP mới.

**Giả thuyết:** Cache dương `InetAddress`, custom library resolver hoặc pooled connection cũ giữ địa chỉ trước khi DNS đổi.

**Thử phân biệt:** Ghi IP thực ở socket, resolver type, cache policy/TTL và age của connection trong JVM cũ; so với JVM mới cùng image/JDK. Xác minh thời gian và DNS change.

**Kết luận hợp lệ:** “JVM cũ còn sử dụng IP cũ trong request lỗi; nguyên nhân nằm ở cache/resolver hoặc pool chưa xác định cụ thể”. Không kết luận Java DNS TTL là thủ phạm nếu chưa biết client có dùng `InetAddress` hay không.

### Tình huống B — `curl` trực tiếp 200, Java gửi qua proxy lỗi

**Triệu chứng:** `curl https://api.example.com/health` từ app container thành công, Java `HttpClient` timeout.

**Quan sát:** Java actual remote socket là proxy `192.0.2.10:3128`; curl đi trực tiếp tới origin `198.51.100.20:443` do environment khác hoặc `NO_PROXY` bypass. Proxy logs có CONNECT timeout, origin direct path bình thường.

**Giả thuyết:** Proxy route/policy hoặc proxy availability khác direct route.

**Thử phân biệt:** Dùng cấu hình Java client ghi `ProxySelector`/route, chọn phép thử curl cùng proxy (không credentials trong log), so proxy access log và kết nối tới proxy IP/port.

**Kết luận:** Chứng cứ hướng tới proxy path, **không phải “Java không kết nối được internet”**. Không tắt proxy của JVM nếu tổ chức yêu cầu egress qua proxy.

### Tình huống C — TCP thành công nhưng `PKIX path building failed`

**Triệu chứng:** `Test-NetConnection`/`curl` thành công; Java báo `SSLHandshakeException` có nested `CertPathBuilderException`.

**Quan sát:** TCP SYN/SYN-ACK/ACK thành công. Java chạy JDK distribution có custom truststore; `curl` dùng OS CA bundle. Proxy TLS inspection trả chain do CA nội bộ ký; JVM truststore không có trust anchor tương ứng.

**Giả thuyết:** Truststore hoặc chain JSSE khác công cụ bên ngoài.

**Thử phân biệt:** Xác nhận `java.home`, custom `SSLContext`, SNI, chain trên đúng route và truststore được client thật dùng; kiểm client/server TLS logs với redaction.

**Kết luận:** Có thể xác định trust path nếu certificate validation evidence đầy đủ. Không sử dụng trust-all manager, `curl -k` hoặc tắt hostname verification như cách sửa.

### Tình huống D — Cùng hostname, Java IPv6 timeout còn curl IPv4 thành công

**Triệu chứng:** Java connect chậm 3 giây rồi timeout, curl nhanh.

**Quan sát:** DNS trả A và AAAA; Java probe ở đúng JVM ghi remote IPv6 `2001:db8::20`; curl kết nối IPv4 `198.51.100.20`. Linux `ip route`/packet trace cho thấy thiếu return route IPv6 từ subnet ứng dụng.

**Giả thuyết:** IPv6 path không hoàn chỉnh hoặc client address selection/fallback khác.

**Thử phân biệt:** Thử direct TCP tới từng IP trong cùng namespace, ghi local address, SYN/response và Java client protocol; so route/capture/ACL cả hai family. Không chỉ dùng `ping -4` thành công để kết luận IPv6.

**Kết luận:** Đường IPv6 cần điều tra; thay global `preferIPv4Stack` chỉ là phương án thay đổi sau khi có phân tích tác động.

### Tình huống E — Stale keep-alive connection sau khi LB đóng idle

**Triệu chứng:** Request đầu sau 15 phút idle bị `Connection reset`; retry ngay lập tức thành công. Một curl process mới luôn 200.

**Quan sát:** Client telemetry chỉ ra lỗi khi tái sử dụng connection lâu idle, không có DNS lookup/connect mới ở thời điểm request. LB logs ghi idle connection close; pool metrics có idle connection age lớn.

**Giả thuyết:** Lifetime/idle timeout hoặc keepalive client–LB không tương thích.

**Thử phân biệt:** So request reused vs new qua **cùng production client** trong lab, xem TCP FIN/RST timeline ở cả hai đầu, pool keepalive config và LB idle timeout.

**Kết luận:** Có bằng chứng về stale pooled connection. Không tự động retry các thao tác ghi không idempotent; không tạo HTTP client mới cho mọi request để che lỗi.

### Tình huống F — JVM timeout trước khi có bất kỳ TCP SYN nào

**Triệu chứng:** Java báo total request timeout; packet capture không có SYN mới tới backend.

**Quan sát:** Reactor Netty/Apache client metrics cho thấy pending-acquire queue quá dài; pool active maxed, event loop hoặc worker saturation. TCP connections cũ vẫn ESTABLISHED.

**Giả thuyết:** Connection pool exhaustion hoặc application scheduling issue, không phải DNS/route.

**Thử phân biệt:** So pending-acquire wait với deadline và throughput; kiểm active/idle/pending, process CPU/threads, backend latency và leak patterns. JFR/thread dump theo quyền nếu cần.

**Kết luận:** Nếu request hết thời gian chờ **trước khi lấy connection**, không có SYN mới là kỳ vọng. Không kết luận firewall chặn từ việc packet capture không có traffic.

### Tình huống G — `kubectl exec` curl hoạt động nhưng gRPC client `UNAVAILABLE`

**Triệu chứng:** gRPC Java service trong pod báo `UNAVAILABLE`, còn `curl -I https://api.example.com` từ pod thành công.

**Quan sát:** Curl dùng HTTP/1.1 tới một path, Java gRPC dùng HTTP/2 + ALPN qua service mesh; ingress/proxy route nhận HTTP/1.1 nhưng không hỗ trợ hoặc cấu hình sai gRPC upstream. gRPC cause chain có transport/HTTP2 details.

**Giả thuyết:** Protocol/ALPN/gRPC routing mismatch, không phải reachability cơ bản.

**Thử phân biệt:** Dùng gRPC health call/method an toàn và đúng credentials/authority nếu được phép; so TLS ALPN, HTTP/2 settings, gateway route, gRPC status/trailers, channel target và deadline.

**Kết luận:** HTTP GET 200 chỉ xác nhận HTTP path riêng. Không chứng minh gRPC channel đến đúng upstream.

### Tình huống H — Một replica lỗi, replica khác thành công

**Triệu chứng:** Cùng app và URL nhưng pod A có `UnknownHostException`, pod B không.

**Quan sát:** Pod A nằm trên node khác, sử dụng resolver policy hoặc DNS cache khác; pod B vừa restart, pod A chạy lâu. Hoặc sidecar/pod labels dẫn tới NetworkPolicy khác.

**Giả thuyết cạnh tranh:** (1) JVM negative DNS cache; (2) node-local DNS/NetworkPolicy issue; (3) custom resolver; (4) proxy path khác.

**Thử phân biệt:** So `InetAddress` trong mỗi JVM, resolver logs, actual destination, pod/node identity và network policy selectors trong cùng incident window. Từ một pod khác cùng namespace chỉ là control bổ sung.

**Kết luận:** “Một replica lỗi” là thông tin phạm vi; chưa đủ để nói node mạng lỗi hoặc DNS cache lỗi khi chưa so các trục.

### Tình huống I — Windows Java process và PowerShell test khác kết quả

**Triệu chứng:** Dịch vụ Java chạy bằng Windows service account không đến được upstream; quản trị viên mở PowerShell tương tác chạy `Test-NetConnection` OK.

**Quan sát:** Hai process có security identity khác; Java sử dụng proxy theo service configuration hoặc custom truststore, trong khi test PowerShell chỉ kiểm TCP. Java logs có TLS/HTTP proxy error.

**Giả thuyết:** Khác proxy, truststore, process account/policy hoặc application client configuration.

**Thử phân biệt:** Ghi Windows service identity, Java process PID/JDK/props theo quyền, `Get-NetTCPConnection -OwningProcess`, client route, full exception và proxy/server logs. Không yêu cầu service chạy với admin chỉ để “thử”.

**Kết luận:** TCP test từ PowerShell khác security context không chứng minh Java service có cùng đường đi hoặc TLS trust.

### Tình huống J — gRPC `DEADLINE_EXCEEDED` nhưng network không drop

**Triệu chứng:** gRPC call deadline 2 giây, client báo `DEADLINE_EXCEEDED`; DNS và TCP probe bình thường.

**Quan sát:** Request đến server, server trace cho thấy queue 1,3 giây và database 1,0 giây, tổng vượt deadline. Packet capture có handshake và traffic hai chiều, không có dấu hiệu rõ về host-side packet loss.

**Giả thuyết:** Backend processing/queue/deadline budget chứ không phải connect fail.

**Thử phân biệt:** Ghép client call ID, retry attempts, server receive/processing spans, queue/DB metrics và total elapsed. Không dùng direct TCP success làm bằng chứng độc lập duy nhất.

**Kết luận:** Deadline lỗi ở request path; chỉ tăng deadline có thể che latency/overload, phải xác minh bottleneck.

### Tình huống K — DNS thay đổi nhưng client vẫn dùng connection cũ

**Triệu chứng:** JVM `InetAddress.getAllByName` trả IP mới, ứng dụng vẫn gửi request đến IP cũ.

**Quan sát:** Client pool còn live connection tới IP cũ và dùng keep-alive; DNS lookup chỉ xảy ra khi tạo connection mới.

**Giả thuyết:** Connection reuse không ép resolve lại hostname.

**Thử phân biệt:** Ghi connection creation time/remote peer và pool reuse trong production client, so lần new vs reused.

**Kết luận:** DNS cache có thể đã cập nhật; vấn đề là connection lifecycle. Không giảm TTL DNS chỉ từ sự khác biệt IP.

### Tình huống L — Java báo timeout, proxy trả 504 cho client

**Triệu chứng:** Java request timeout sau 10 giây; một lần khác ứng dụng nhận HTTP 504 sau 8 giây.

**Quan sát:** Java TCP/TLS tới proxy ổn định. Proxy access logs có upstream connect/response time tăng; backend thread pool đầy, database chậm.

**Giả thuyết:** Upstream application bottleneck; đôi khi Java total timeout đến trước proxy 504.

**Thử phân biệt:** Ghép request ID/timestamps, timeout budgets của client/proxy, backend spans và status; phân biệt Java timeout exception với HTTP response 504.

**Kết luận:** Hai biểu hiện khác nhau của một latency chain có thể xảy ra mà không có Java DNS/TCP failure.

## 17. Các bẫy chẩn đoán cần tránh

1. **`curl` từ laptop 200 → network của pod tốt.** Sai network namespace, route và egress identity.
2. **`curl` cùng container 200 → Java client ắt 200.** Sai cache, TLS, proxy, pool, JDK và client library.
3. **`nslookup` OK → Java không thể `UnknownHostException`.** JVM cache/NameService hoặc custom resolver có thể khác.
4. **`dig` trả IP mới → Java đã chuyển IP.** JVM hoặc connection pool có thể giữ IP cũ.
5. **`InetAddress` mới trả IP đúng → production client sẽ tạo socket mới.** Có thể reuse connection.
6. **Direct `Socket.connect` OK → HTTPS qua proxy OK.** Hai đường khác nhau.
7. **TCP established → TLS/HTTP/gRPC thành công.** Tầng transport không bao hàm tầng trên.
8. **`curl -k` 200 → certificate hết lỗi.** Bypass validation không giải quyết trust.
9. **`SSLHandshakeException` → luôn thiếu CA.** Có thể SNI, protocol, mTLS, cipher, algorithm constraints, certificate clock.
10. **Java JDK mặc định giống OS CA.** JDK distribution, truststore override hoặc custom trust manager có thể khác.
11. **Chỉ so hostname mà bỏ actual IP.** A/AAAA, proxy DNS và NAT có thể đổi đích.
12. **Chỉ xem root cause class, bỏ phase/timing.** Wrapper và timeout ngân sách có thể che điểm chờ.
13. **Connect timeout đồng nghĩa firewall block.** Cần SYN/SYN-ACK và capture hai đầu.
14. **`NoRouteToHostException` đồng nghĩa không có default route.** Có thể route policy/ICMP unreachable/filter, tùy OS.
15. **Không có SYN mới → mạng drop.** Request có thể chưa rời pool hoặc reuse socket.
16. **Dùng `java -version` của shell để suy JDK production.** Service có thể chạy binary/JRE khác.
17. **Dùng `VM.system_properties` như toàn bộ client config.** Nhiều settings nằm trong object/library hoặc security properties.
18. **Đặt `-Dnetworkaddress.cache.ttl=0` là luôn đúng.** TTL là Java security property và semantics tùy JDK.
19. **`HTTPS_PROXY` có giá trị → mọi Java client đều dùng.** Thư viện và ProxySelector có cách cấu hình riêng.
20. **Proxy route của test không match proxy route của production.** So direct vs CONNECT sai điều kiện.
21. **Thay URL HTTPS bằng IP để thử, bỏ SNI/hostname.** Đã thay điều kiện TLS.
22. **Bật verbose JSSE/JFR trên production không giới hạn.** Có thể gây overhead và lộ metadata.
23. **In toàn bộ system properties/environment/headers.** Dễ rò passwords, tokens, topology và certificates.
24. **Tăng timeout/retries khi chưa phân biệt pool/backend.** Có thể làm tải và duplicate side effects tăng.
25. **Nhận HTTP 403/504 rồi gọi là packet loss.** Đây là HTTP response, cần phân tích status/gateway.
26. **gRPC `DEADLINE_EXCEEDED` → luôn transport lỗi.** Có thể queue/handler/server dependency.
27. **Một successful GET /health chứng minh POST business API.** Route/auth/backend và idempotency khác.
28. **Vô hiệu hóa TLS hostname verification, firewall hoặc proxy để “test”.** Đổi đường bảo mật, không phải chứng cứ tương đương.
29. **Coi trace không có packet là chắc chắn network drop.** Filter/namespace/interface và pool có thể khiến không có packet.
30. **Kết luận root cause từ một phép thử sau incident.** DNS, LB, cert và cache đã có thể đổi theo thời gian.

## 18. Bài thực hành có hướng dẫn

Các bài sau thực hiện trên lab, container thử nghiệm hoặc môi trường được phân quyền. Không gửi traffic tới hệ thống của người khác, không cài công cụ vào production image, không chỉnh JVM flags/NetworkPolicy/firewall ngoài change process. Mỗi bài phải có **giả thuyết, phép đo, quan sát và kết luận có giới hạn**.

### Lab 1 — Phân loại exception theo tầng mạng

Giảng viên đưa sáu log đã khử bí mật:

~~~text
E1  UnknownHostException: api.example.com
E2  ConnectException: Connection refused
E3  SocketTimeoutException: Read timed out
E4  SSLHandshakeException: PKIX path building failed
E5  HttpTimeoutException: request timed out
E6  gRPC StatusRuntimeException: DEADLINE_EXCEEDED
~~~

Yêu cầu:

1. Ghi giai đoạn **ưu tiên** điều tra cho từng lỗi, không mặc định root cause.
2. Với mỗi lỗi, đề xuất hai giả thuyết cạnh tranh.
3. Chọn **phép thử cùng môi trường tiến trình** có giá trị nhất, một phép đối chứng và dấu vết server/proxy cần ghép.
4. Giải thích vì sao `curl` thành công chỉ có giá trị giới hạn với E3–E6.

**Gợi ý đáp án:** E1 ưu tiên JVM resolver/cache; E2 TCP route/listener/proxy; E3 read/server response hoặc stale socket; E4 JSSE/trust/SNI; E5 tổng deadline và các phase; E6 RPC deadline gồm queue/transport/server processing.

### Lab 2 — So ba mức môi trường

Học viên có một Java service container và quyền truy cập một GET endpoint trong lab:

1. Ghi version/identity của process thật (không dump secrets).
2. Chạy `getent`/`curl` từ node nếu được phép; ghi timestamp, target, actual remote IP/proxy.
3. Chạy cùng lệnh trong **app container** (nếu công cụ tồn tại), ghi DNS/proxy/CA khác biệt.
4. Chạy `JavaNetProbe` bằng đúng JDK/image phù hợp trong lab; ghi Java IP, TCP connect và HTTP status.
5. Lập bảng giống mục 2.1: cột nơi chạy, network namespace, resolver, proxy, truststore, runtime, kết quả.

**Tiêu chí đạt:** Không có dòng nào kết luận “giống production client” nếu chưa xác nhận cache/pool/SSLContext/client instance.

### Lab 3 — IPv4/IPv6 có một đường lỗi

Lab có hai địa chỉ giả lập A và AAAA; đường IPv4 hoạt động, IPv6 không có return path.

1. Kiểm DNS `A`/`AAAA` và Java `InetAddress`.
2. Thử direct TCP từng IP với timeout ngắn; ghi source interface.
3. So Java actual remote IP và `curl` remote IP.
4. Thiết kế phép đo ở peer để xác nhận SYN/SYN-ACK/route.
5. Viết kết luận: “đường IPv6 có dấu hiệu lỗi trong phạm vi lab; chưa chứng minh Java luôn chọn IPv6 trong production”.

### Lab 4 — Proxy vs direct và HTTPS trust

Giảng viên chuẩn bị proxy có thể bật/tắt và một TLS chain thử nghiệm:

1. Chạy direct `curl` theo đường được phép.
2. Chạy curl qua proxy **được chỉ định** (không lưu thông tin auth).
3. Xác nhận Java configured proxy selector và actual socket peer.
4. Với TLS error, so JDK truststore/SSLContext và OS CA; giữ nguyên hostname/SNI.
5. Phân loại lỗi TCP proxy, HTTP CONNECT và TLS JSSE thành ba bước riêng.

**Tiêu chí đạt:** Không dùng `-k` hoặc trust-all để biến test thành “pass”.

### Lab 5 — Cache DNS và connection pool

Trong lab có DNS record thay đổi có kiểm soát hoặc fake resolver:

1. Ghi lần resolve đầu và actual IP connection.
2. Cho service tồn tại đủ lâu, thay record lab theo kế hoạch.
3. So JVM cũ, JVM mới và HTTP client hiện hữu.
4. Ghi có request nào dùng pooled socket cũ không; đối chiếu time/TTL.
5. Giải thích khả năng `InetAddress` trả IP mới nhưng pool vẫn gửi trên TCP connection đến IP cũ.

**Tiêu chí đạt:** Không đồng nhất “DNS cache lỗi” với “socket reuse” khi chưa quan sát connection identity.

### Lab 6 — Pool saturation hoặc backend latency

Giảng viên cung cấp trace:

~~~text
requestId=a   pool_acquire=1900ms   tcp_connect=not_started
              total_deadline=2000ms  error=request timeout

requestId=b   pool_acquire=10ms     tcp_connect=25ms
              tls=45ms             backend=3200ms
              total_deadline=2000ms  error=request timeout
~~~

Yêu cầu: Giải thích vì sao `requestId=a` không xuất hiện TCP SYN mới, còn `requestId=b` có thể có established connection nhưng vượt deadline do backend; chọn metrics/thread/packet/server logs cần kiểm.

**Gợi ý đáp án:** `a` cần điều tra pool queue/capacity hoặc contention; `b` cần server latency và timeout budget. Không gộp hai lỗi thành “mạng timeout”.

### Lab 7 — gRPC khác HTTP GET

Thiết lập gateway lab cho HTTP GET 200 nhưng gRPC không phục vụ đúng HTTP/2 route.

1. Xác minh gRPC channel target, authority, TLS/ALPN và transport type.
2. So HTTP GET bằng curl với gRPC health call an toàn.
3. Đọc gRPC `UNAVAILABLE` cause, gateway logs và server gRPC logs.
4. Chỉ ra điểm mà HTTP/1.1 success hết giá trị chứng minh gRPC path.

### Lab 8 — Viết báo cáo và phép thử bác bỏ

Chọn một trong các tình huống A–L. Soạn incident report ở mục 20, phải có:

- **Hai giả thuyết cạnh tranh** với bằng chứng ủng hộ/phản bác.
- **Hai phép đo đối chứng**, một trong JVM hoặc chính production client instance nếu lab cho phép.
- Một điểm khác biệt giữa probe và request thực vẫn chưa khống chế.
- Một phép thử tiếp theo không đòi hỏi restart, thay truststore, DNS hay firewall.
- Kết luận về mức độ chắc chắn và ai có quyền thực hiện bước tiếp theo.

**Chấm đạt:** Bài làm chỉ ra rõ “cùng pod/container” không đồng nghĩa “cùng JVM”, “cùng JVM” không đồng nghĩa “cùng client instance” và có cách ghép request với peer log theo thời gian.

## 19. Hai mươi câu hỏi tự kiểm tra và đáp án

**Câu 1.** Vì sao `curl` trên node trả 200 không chứng minh Java trong Kubernetes pod truy cập thành công?

**Đáp án:** Node có thể khác pod ở network namespace, source IP, egress policy/sidecar, DNS resolver, proxy, CA bundle và thời điểm; curl còn khác JVM cache và client implementation.

**Câu 2.** `curl` được chạy bằng `kubectl exec` ngay trong app container đã tương đương production Java request chưa?

**Đáp án:** Chưa. Đây là process mới, khác JVM `InetAddress` cache, live `SSLContext`, custom resolver, interceptor, connection pool và các settings được nạp trong ứng dụng.

**Câu 3.** Mức probe nào gần nhất với lỗi Java thực?

**Đáp án:** Telemetry/probe dùng **chính production client instance trong JVM đang lỗi**, cùng target, request semantics, cấu hình, deadline và thời điểm; vẫn phải ghi khác biệt về method/headers/load.

**Câu 4.** `UnknownHostException` có nghĩa DNS server chắc chắn chết không?

**Đáp án:** Không. Có thể JVM negative cache, hosts/NameService/custom resolver, policy hoặc thời điểm khác.

**Câu 5.** Vì sao Java và `getent` có thể trả địa chỉ khác nhau?

**Đáp án:** Java `InetAddress` có cache/policy, library có custom resolver; `getent` đi qua NSS/libc. Thời gian và network namespace cũng có thể khác.

**Câu 6.** `networkaddress.cache.ttl` có phải một `-D` system property phổ quát không?

**Đáp án:** Không. Đây là Java security property trên các JDK phổ biến; phải kiểm `java.security`/security API và semantics của JDK thật.

**Câu 7.** `InetAddress` trả IP mới nhưng HTTP request còn gửi đến IP cũ có nghịch lý không?

**Đáp án:** Không. HTTP client có thể tái sử dụng pooled TCP connection đã tạo khi DNS còn trỏ IP cũ.

**Câu 8.** Direct `Socket.connect` tới origin thành công có chứng minh HTTP CONNECT proxy thành công không?

**Đáp án:** Không. Direct socket bỏ qua proxy authentication, CONNECT handshake, proxy policy và route khác.

**Câu 9.** Vì sao `HTTPS_PROXY` của shell không đủ để suy Java client dùng proxy đó?

**Đáp án:** Java `ProxySelector` và các client libraries có cấu hình riêng; không phải thư viện nào cũng đọc env theo semantics của curl.

**Câu 10.** `ConnectException: Connection refused` có nhất thiết nghĩa backend application down không?

**Đáp án:** Không. RST/reject có thể từ origin, proxy hoặc một thiết bị khác; cần xem actual destination, listener và capture/log.

**Câu 11.** `SocketTimeoutException: Read timed out` khác `HttpConnectTimeoutException` thế nào?

**Đáp án:** Read timeout thường xảy ra khi chờ dữ liệu sau kết nối; connect timeout ở giai đoạn thiết lập TCP. Cần xác định library wrapper và timeout semantics.

**Câu 12.** `SSLHandshakeException: PKIX path building failed` có thể xảy ra khi TCP connect thành công không?

**Đáp án:** Có. TCP chỉ là transport; Java truststore/SSLContext/certificate chain/policy có thể từ chối TLS handshake.

**Câu 13.** Tại sao thử `https://IP/` không phải đối chứng tương đương `https://hostname/`?

**Đáp án:** Host, TLS SNI và hostname verification/certificate SAN có thể thay đổi, dù IP connect giống nhau.

**Câu 14.** HTTP GET trả 200 có chứng minh gRPC qua HTTP/2 thành công không?

**Đáp án:** Không. gRPC phụ thuộc HTTP/2/ALPN, channel resolver/LB, authority, trailers/status, deadline và upstream route riêng.

**Câu 15.** Khi Java request timeout nhưng không có TCP SYN mới, nên kiểm gì?

**Đáp án:** Pool acquire/queue, reused connections, event loop/thread starvation, retries và capture scope trước khi suy network drop.

**Câu 16.** `Get-NetTCPConnection`/`ss` có chứng minh HTTP request đã vào app server không?

**Đáp án:** Không. Chúng cung cấp snapshot socket state; HTTP/TLS/application phải xem access/server/proxy logs theo request ID.

**Câu 17.** Một JVM vừa restart thành công còn JVM cũ lỗi có chứng minh DNS TTL lỗi không?

**Đáp án:** Không. Cần kiểm cache, live proxy/SSLContext, pooled socket, credentials loaded, runtime config và resource exhaustion.

**Câu 18.** Vì sao full `jcmd VM.system_properties` không nên đưa nguyên văn vào ticket?

**Đáp án:** Có thể chứa passwords, tokens, internal endpoints và keystore paths. Chỉ lấy/che fields được cấp quyền.

**Câu 19.** `DEADLINE_EXCEEDED` trong gRPC có tự chứng minh packet loss không?

**Đáp án:** Không. Deadline có thể bị tiêu ở queue, resolver, connect/TLS, server handler hoặc dependency; cần per-phase telemetry và traces.

**Câu 20.** Kết luận kỹ thuật tốt nhất khi Java lỗi, curl OK nhưng chưa xác định proxy/SSLContext/pool là gì?

**Đáp án:** “Hai phép thử cho kết quả khác nhau nhưng chưa tương đương về môi trường/client configuration; chưa đủ chứng cứ khoanh root cause. Cần ghi actual destination, proxy, Java client instance, DNS/cache, TLS context và timeout phase.”

## 20. Mẫu báo cáo incident: bắt buộc chỉ rõ điều kiện so sánh

~~~text
INCIDENT / OWNER / PHẠM VI:
  Tên hệ thống, service, replica/pod/host:
  Severity, số khách hàng/request ảnh hưởng:
  Request ID (redacted), timestamp và timezone:
  Triệu chứng / exception class / sanitized cause chain:

JAVA PROCESS (LIVE):
  PID, uptime, user/service account, JDK vendor/version/update:
  Java executable/java.home, JVM flags liên quan (redacted):
  Client library + version, actual client instance/type:
  DNS resolver/cache policy, IPv4/IPv6 preference:
  ProxySelector/client-specific proxy (redacted):
  SSLContext/truststore/key material TYPE (không ghi secret):
  Pool active/idle/pending, connection reused/new:
  Connect/read/total timeout và RPC deadline:

NETWORK PATH:
  Host/pod/container ID, namespace, source IP/interface:
  Requested scheme/host/port/path template/method:
  JVM resolved addresses; actual remote peer IP:port:
  Proxy/sidecar/LB/egress gateway và NAT mapping:
  OS route, TCP SYN/ACK/RST hoặc capture reference:
  Time window, clock offsets giữa client và server:

PHÉP THỬ ĐỐI CHỨNG:
  Test 1: nơi chạy + thời điểm + tool/JDK + đích + route:
  Test 1: DNS result, TCP/TLS/HTTP/gRPC result:
  Test 2: nơi chạy + thời điểm + tool/JDK + đích + route:
  Test 2: DNS result, TCP/TLS/HTTP/gRPC result:
  Các trục thật sự giống nhau:
  Các trục KHÔNG GIỐNG hoặc UNKNOWN:

EVIDENCE:
  JVM application logs/metrics/JFR/thread dump references:
  Client socket state và capture references:
  Proxy/LB/sidecar logs, request ID correlation:
  Server HTTP/gRPC/app trace và upstream timing:
  Lý do có/không có packet; capture limitations:

HYPOTHESES:
  H1: ...; evidence ủng hộ ...; evidence phản bác ...
  H2: ...; evidence ủng hộ ...; evidence phản bác ...
  Root cause: confirmed / likely / not established
  Phép thử tiếp theo có thể bác bỏ H1/H2:
  Owner, quyền, rủi ro, expected output, rollback:

DATA HYGIENE:
  Không lưu token/password/cookie/private key/raw env dump.
  Artifact ACL, retention, redaction và access record:
~~~

### 20.1. Ví dụ diễn đạt kết luận

**Đúng, dựa trên quan sát:**

> Trong cửa sổ 10:05–10:06, JVM process A có timeout khi production client dùng proxy P; `curl` chạy trong container B đi trực tiếp và nhận 200. Hai phép thử chưa tương đương về proxy route và Java client. Proxy P có CONNECT timeout cùng request window; cần xác minh proxy/upstream path trước khi thay DNS.

**Chưa đủ căn cứ:**

> Curl OK, vậy mạng OK, chỉ cần restart Java hoặc đổi DNS.

**Đúng, khi có đủ đối chứng:**

> Client telemetry ghi request bị kẹt 1.900 ms ở pool acquire trước khi tạo TCP connection; capture cùng cửa sổ không có SYN mới, pool pending queue chạm ngưỡng. Kết luận có bằng chứng là chờ pool; nguyên nhân làm pool cạn (leak hoặc backend chậm) vẫn cần kiểm bằng per-connection lifecycle và backend timing.

### 20.2. Checklist trước khi ký báo cáo

- [ ] Có exception class và toàn bộ cause chain **đã che bí mật**.
- [ ] Đã phân biệt DNS, route/TCP, TLS, HTTP/gRPC và pool/deadline.
- [ ] Đã xác minh JVM process/JDK thực, không chỉ `java -version` ở shell.
- [ ] Đã ghi cùng/khác network namespace, user, source IP và proxy.
- [ ] Đã ghi actual remote IP/port hoặc đánh dấu UNKNOWN, không dùng mỗi hostname.
- [ ] Đã phân biệt JVM `InetAddress`, custom resolver và OS/curl DNS.
- [ ] Đã biết test dùng client instance thật hay một JVM/client mới.
- [ ] Đã đối chiếu truststore/SSLContext/SNI/ALPN khi nghi TLS.
- [ ] Đã xem connection reuse/pool/deadline khi có timeout.
- [ ] Đã ghép client, proxy/LB và server logs theo request ID/thời điểm.
- [ ] Có ít nhất một giả thuyết cạnh tranh và phép thử có thể bác bỏ.
- [ ] Không có token, password, cookie, private key hoặc raw environment trong artifact.
- [ ] Mọi thay đổi runtime/network được yêu cầu qua owner và change process.

## 21. Tổng kết kiến thức

Với Java network incidents, câu hỏi hữu ích không phải “`curl` có chạy được không?” mà là **“Phép thử này giống request lỗi ở những điều kiện nào và khác ở những điều kiện nào?”**. Hãy đi từ exception và phase timing, xác định actual target/peer, JVM và client instance, sau đó mới ghép DNS, route, TCP, TLS, HTTP/gRPC và backend logs.

Sự khác biệt giữa phép thử ở node, cùng pod, cùng container, JVM mới và JVM thật **không phải chi tiết phụ**. Đó thường là chìa khóa lý giải vì sao công cụ kiểm tra trả 200 còn ứng dụng vẫn lỗi. **Chỉ kết luận trong phạm vi bằng chứng đã đo và luôn ghi rõ phần chưa biết trước khi đề xuất thay cấu hình.**
