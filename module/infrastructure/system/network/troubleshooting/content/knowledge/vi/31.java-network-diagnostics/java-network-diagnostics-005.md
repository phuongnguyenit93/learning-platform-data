# Kiểm tra proxy, địa chỉ bind và lựa chọn IPv4 hoặc IPv6 phía JVM

Một dịch vụ Java chạy trên Kubernetes gọi `https://api.partner.example/health` và liên tục gặp `java.net.ConnectException`. Trong cùng container, `curl -I` tới URL lại thành công. Nhóm vận hành kết luận “mạng đã khỏe, Java chắc có bug”. Nhưng bản thân `curl` có thể đang dùng `HTTPS_PROXY`, còn thư viện Java không nhất thiết đọc biến môi trường đó. Kết quả là `curl` kết nối tới **forward proxy**, còn Java cố đi thẳng tới IP đích và bị chính sách egress chặn. Hai phép thử cùng hostname nhưng **khác đường đi mạng**.

Một đội khác thấy `ss -ltn` in `127.0.0.1:8080` bên trong Pod. Kubernetes Service trỏ đúng Pod IP và targetPort 8080, DNS phân giải đúng, nhưng bên ngoài Pod luôn nhận connection refused. Lý do: JVM chỉ **bind loopback** trong network namespace của Pod; Service không chuyển gói vào `127.0.0.1` của ứng dụng. Một tình huống thứ ba xảy ra với dual stack: tên dịch vụ trả A và AAAA; JVM/HTTP client sử dụng IPv6 tới địa chỉ không có đường hợp lệ trong khi test `curl -4` thành công. Cả ba lỗi có triệu chứng TCP tương tự nhưng nguyên nhân và ranh giới khác nhau.

Bài học thuộc chương **Ứng dụng Java**, module `NETWORK_TROUBLESHOOTING`. Mục tiêu xuyên suốt module là đi từ triệu chứng và phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS và HTTP, dùng lệnh đo, log và gói tin để xác định nguyên nhân thay vì đổi cấu hình theo phỏng đoán. Trọng tâm trực tiếp ở đây là **proxy, địa chỉ bind và quyết định IPv4/IPv6 của JVM**.

> **Giới hạn an toàn:** Mọi IP, hostname, Service, Pod và lệnh trong bài là ví dụ minh họa; dùng dải tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` cho địa chỉ public giả định. Chỉ điều tra ứng dụng, Pod và proxy được phép. Các lệnh `jcmd`, thread dump, system properties, environment và debug logs có thể lộ password, proxy credentials, token hoặc private endpoint. Không đưa raw output vào ticket công khai. Không đổi `NO_PROXY`, tắt proxy bắt buộc, bật `--insecure`, bỏ TLS validation, thay bind address hoặc ép JVM IPv4/IPv6 trên production khi chưa có owner, change plan và rollback. Ngay cả `curl`/`nc` cũng sinh request thật; giới hạn endpoint/tần suất theo quyền được cấp.

---

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt proxy ở **ứng dụng/JVM**, proxy theo **thư viện HTTP**, proxy hệ điều hành, proxy service mesh/egress và đường mạng trực tiếp.
2. Đối chiếu `http.proxyHost`, `https.proxyHost`, `http.nonProxyHosts`, `java.net.useSystemProxies` và SOCKS với biến `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`.
3. Hiểu vì sao `curl` thành công không chứng minh một Java HTTP client dùng cùng proxy, DNS, truststore hoặc IP family.
4. Đọc proxy decisions của `ProxySelector` và giải thích giới hạn của việc kiểm tra một `ProxySelector` khi client dùng cấu hình riêng.
5. Phân biệt **listen/bind address** của server với **remote address/route** của client và với Host/SNI trong HTTP/TLS.
6. Xác định khác biệt giữa `127.0.0.1`, `0.0.0.0`, `::1`, `::`, Pod IP, node IP và địa chỉ IP không tồn tại trong namespace mạng.
7. Điều tra cấu hình bind trong Java `ServerSocket`, Spring Boot/Tomcat/Netty và các server framework khác theo cấu hình **có hiệu lực**.
8. Giải thích các property JVM `java.net.preferIPv4Stack` và `java.net.preferIPv6Addresses`; phân biệt ưu tiên địa chỉ với khả năng định tuyến IPv6.
9. Quan sát A/AAAA, DNS cache của ứng dụng, connection pooling và quyết định actual remote IP của **một kết nối thực**.
10. Dùng read-only diagnostics của JVM, Linux/Kubernetes và Windows để đối chiếu listen socket, DNS, routing, proxy và lỗi TCP.
11. Phân loại `UnknownHostException`, `ConnectException`, `SocketTimeoutException`, `BindException`, `SSLHandshakeException` và lỗi HTTP proxy 407/CONNECT 403.
12. Dựng ma trận đối chứng theo **đúng Pod/process/JVM/client library**, IPv4-vs-IPv6 và proxy-vs-direct; kết luận theo bằng chứng có thể bác bỏ.
13. Tách lỗi JVM-level khỏi DNS, CNI/NetworkPolicy, firewall, TLS, HTTP và backend readiness.
14. Lập báo cáo sự cố và kế hoạch xác minh sau thay đổi mà không xóa chứng cứ hoặc hạ bảo mật.

## 2. Bốn quyết định trước khi một request Java tới đích

Một ứng dụng Java có thể phải quyết định:

```text
App: GET https://api.partner.example:443/health
    |
    v
[1] HTTP client / ProxySelector
    |
    +-- DIRECT? ---------> DNS/connect tới origin
    |
    +-- HTTP proxy? -----> DNS/connect tới PROXY
    |                        |
    |                        +-> CONNECT origin:443 (khi HTTPS tunnel)
    |                              |
    |                              +-> TLS/SNI tới origin
    |
    +-- SOCKS proxy? ----> SOCKS handshake / name resolution
    |
    v
[2] DNS result/lookup (A, AAAA, local cache, proxy-side DNS)
    |
    v
[3] Address-family choice (IPv4/IPv6, library strategy)
    |
    v
[4] Socket bind/source interface, TCP route and firewall
    |
    v
TLS / HTTP / application response
```

Đối với **server Java**, luồng ngược lại:

```text
Client remote IP -> Kubernetes Service/LB/Ingress/Node
                                     |
                                     v
                           Pod IP:targetPort
                                     |
                                     v
                      JVM server socket bind address:port
                                     |
                                     v
                         TLS listener / HTTP handler
```

Không dùng một phép `ping api.partner.example` để thay bốn quyết định. Ping có thể chọn IP family khác, không dùng HTTP forward proxy, không thực hiện TLS và không kiểm tra server bind.

## 3. Chốt flow đang lỗi trước khi soi JVM

Tối thiểu ghi:

| Thuộc tính | Câu hỏi |
|---|---|
| Process | PID, Java version/vendor, image/tag, Pod UID/namespace/node |
| Client HTTP stack | JDK `HttpURLConnection`, JDK `HttpClient`, Apache HttpClient, OkHttp, Netty, gRPC hay framework khác? |
| URL | Scheme, hostname, port, path, request time/ID |
| Proxy | Direct hay HTTP/SOCKS proxy? Địa chỉ proxy đầu tiên là gì? |
| DNS | Ai resolve hostname: JVM, native library hay proxy? A/AAAA? |
| Socket | Actual local IP:ephemeral port và **remote IP:port** |
| Failure | DNS, connect, proxy CONNECT, TLS handshake, HTTP status hay read timeout |
| Server | Listen IP:port, namespace/network mode, Service targetPort |
| Scope | Một Pod/node, một JVM version, một destination, IPv4 hoặc IPv6, một HTTP client? |
| Security | TLS Host/SNI, certificate trust, mTLS/AuthorizationPolicy, egress policy |

Ví dụ **hai đường mạng khác nhau dù cùng URL**:

```text
curl environment:
  HTTPS_PROXY=http://proxy.corp.example:3128
  TCP remote=192.0.2.10:3128
  CONNECT api.partner.example:443 -> 200
  TLS to api.partner.example -> OK

Java process:
  https.proxyHost unset
  HTTP client uses DIRECT
  TCP remote=203.0.113.25:443
  egress firewall -> timeout
```

Ở đây `curl` PASS không bác bỏ giả thuyết JVM direct path bị chặn.

## 4. Nơi proxy có thể được quyết định

| Lớp | Ví dụ | Có tự tác động mọi Java clients không? |
|---|---|---|
| JVM system properties | `-Dhttps.proxyHost=...`, `-Dhttp.nonProxyHosts=...` | Không; client/library phải tuân theo cấu hình đó |
| Default `ProxySelector` | Chọn DIRECT/HTTP/SOCKS từ Java config | Chỉ clients dùng selector phù hợp |
| Client instance | `HttpClient.Builder.proxy(...)`, Apache route planner | Không nhất thiết dùng JVM defaults |
| Environment | `HTTPS_PROXY`, `NO_PROXY` | Nhiều CLI đọc, **Java standard libraries không mặc định áp mọi env proxy** |
| OS system proxy/PAC | Settings của Windows/macOS/Linux desktop | `java.net.useSystemProxies`/library support/version phụ thuộc |
| SOCKS proxy | `socksProxyHost` hoặc per-socket Proxy | DNS semantics và protocol khác HTTP CONNECT |
| Kubernetes/sidecar/egress | Envoy, iptables redirect, gateway | Có thể intercept **sau** JVM; ứng dụng không biết |
| Transparent corporate proxy | Network interception | Không đồng nhất với explicit HTTP proxy |
| Load balancer/API gateway | Destination mà client truy cập | Không phải client-side forward proxy |

**Cách xác minh:** xác định Java client implementation và proxy decision tại thời điểm request, sau đó kiểm tra socket thực. Chỉ nhìn `env | grep -i proxy` hoặc một `-D` chưa đủ.

## 5. JVM proxy system properties cơ bản

Các properties phổ biến trong Java networking:

| Property | Mục đích thường gặp | Cẩn trọng |
|---|---|---|
| `http.proxyHost` | HTTP forward proxy host | Dùng cho client tôn trọng JVM proxy config |
| `http.proxyPort` | HTTP proxy port | Không phải port origin |
| `https.proxyHost` | Proxy cho HTTPS URL | Thường đi qua CONNECT tunnel |
| `https.proxyPort` | HTTPS proxy port | Proxy transport có thể HTTP dù origin HTTPS |
| `http.nonProxyHosts` | Patterns cho host truy cập direct | Không phải CIDR/regex tùy ý |
| `socksProxyHost` | SOCKS proxy host | Tham chiếu theo socket/client behavior |
| `socksProxyPort` | SOCKS proxy port | Default/behavior tùy JDK |
| `java.net.useSystemProxies` | Cân nhắc OS proxy settings | Khả năng tùy OS/JDK; thường cần cấu hình từ lúc startup |

Mẫu startup **để đọc hiểu, không tự áp vào production**:

```bash
java \
  -Dhttp.proxyHost=proxy.corp.example \
  -Dhttp.proxyPort=3128 \
  -Dhttps.proxyHost=proxy.corp.example \
  -Dhttps.proxyPort=3128 \
  '-Dhttp.nonProxyHosts=localhost|127.*|*.svc.cluster.local' \
  -jar service.jar
```

Không đưa credentials vào command line; `ps`, thread dump/log hoặc hệ thống quản trị có thể lộ. Với proxy auth cần dùng cơ chế xác thực theo thư viện/chính sách và secret manager. Những property trên có thể **bị bỏ qua** khi HTTP client được set DIRECT/ProxySelector custom hoặc dùng thư viện không đọc JVM defaults.

### 5.1. HTTP proxy cho HTTPS không có nghĩa tắt TLS

Khi client mở HTTPS qua HTTP proxy thông thường:

```text
JVM --TCP--> proxy.corp.example:3128
     CONNECT api.partner.example:443 HTTP/1.1
     <-- HTTP/1.1 200 Connection Established
     [tunnel bytes]
     TLS handshake with api.partner.example using SNI and trust
     HTTP request to origin over TLS tunnel
```

`CONNECT 200` chỉ chứng minh proxy đã chấp nhận/thiết lập tunnel theo semantics proxy; nó **không phải HTTP 200 của origin**. Lỗi certificate sau CONNECT vẫn thuộc TLS origin hoặc TLS interception/trust (nếu corporate proxy có inspection được cho phép). Không bỏ SSL validation để “thử proxy”.

## 6. Biến môi trường khác với Java system properties

Trong shell/container có thể thấy:

```bash
# Chỉ đọc tên biến, tránh in URL có user:password
env | cut -d= -f1 | grep -i proxy

# Java invocation có thể dùng -D properties riêng
# Không paste java command line chứa secrets vào ticket.
```

Ví dụ:

```text
HTTPS_PROXY=http://proxy.corp.example:3128
NO_PROXY=localhost,127.0.0.1,.svc.cluster.local
JVM properties:
  https.proxyHost = (unset)
  http.nonProxyHosts = (unset)
```

Không được kết luận Java sẽ tự đọc `HTTPS_PROXY` chỉ vì nó tồn tại. **Default Java URLConnection/ProxySelector không dùng cùng quy tắc môi trường với curl theo một chuẩn thống nhất**; các framework HTTP client riêng có thể hỗ trợ env, PAC, credentials hoặc overrides. Phải xác minh thư viện và actual socket.

### 6.1. Case-sensitive/case-insensitive có thể khác

Một số CLI/OS và runtime phân biệt `HTTP_PROXY`, `http_proxy`, `HTTPS_PROXY` và `https_proxy` khác nhau (đặc biệt vì lý do bảo mật). Cách xử lý `NO_PROXY` cũng không đồng nhất: dấu chấm đầu, wildcards, ports, CIDR, IPv6 literals có thể được thư viện hỗ trợ khác nhau.

**Bài học:** đừng sao chép giá trị `NO_PROXY=a,b,c` sang `http.nonProxyHosts` mà không chuyển đổi và test semantics; ngược lại cũng vậy.

## 7. `http.nonProxyHosts`: pattern bypass không phải allowlist CIDR

Ví dụ cấu hình Java:

```text
http.nonProxyHosts=localhost|127.*|*.svc.cluster.local|db.internal.example
```

Thông thường đây là các **host name patterns** ngăn proxy được dùng cho host khớp, tách bằng ký tự pipe `|`, với wildcard `*` được hỗ trợ theo Java networking rules. Không mặc định hỗ trợ CIDR `10.0.0.0/8`, regex hoặc cách match `NO_PROXY` của curl. Với HTTPS qua các Java networking stacks phổ biến, `http.nonProxyHosts` cũng thường được dùng; cần kiểm chứng exact JDK/client library.

Ví dụ lỗi:

- Internal FQDN `orders.shop.svc.cluster.local` match pattern `*.svc.cluster.local` → client đi **DIRECT**.
- Nếu Pod không có egress route/DNS đến Service thật, request fail; hoặc proxy bắt buộc cho destination khác.
- Host `orders.shop.svc.cluster.local.` có trailing dot có thể cho kết quả matching khác tùy library; ghi actual hostname được so.
- IP literal `10.20.4.25` không match pattern tên miền; không suy cùng behavior.
- `https.proxyHost` vẫn có nhưng host được exclude → request direct; một grep thấy proxyHost không đủ.

**An toàn:** Bypass proxy có thể là vi phạm chính sách egress hoặc audit. Chỉ thay exclusions theo owner/security review và verify destination riêng.

## 8. HTTP CONNECT, proxy auth và HTTP statuses

Các triệu chứng thường gặp:

| Quan sát | Ranh giới nghi vấn | Điều cần phân biệt |
|---|---|---|
| TCP timeout tới **proxy IP:port** | Client→proxy route/firewall | Chưa chứng minh origin fail |
| `407 Proxy Authentication Required` | Proxy auth | Credential/mechanism; không phải origin 401 |
| `403 CONNECT forbidden` | Proxy policy | Không phải app origin 403 |
| `CONNECT 200` rồi TLS fail | Origin TLS hoặc TLS inspection/trust | Không phải CONNECT lỗi |
| Proxy trả `502/503/504` | Upstream connect/policy/timing | Không tự chứng minh origin response |
| TCP direct origin fail | Direct route/network policy | Nếu proxy mandatory, có thể expected deny |
| Origin trả HTTP `403` | App/WAF/origin authz | Cần proxy/access logs để phân biệt nguồn |
| HTTPS chỉ fail qua proxy | CONNECT, auth, TLS interception, destination allowlist | So hai paths **chỉ nếu phép thử direct được duyệt** |

JVM có thể báo exception che status HTTP hoặc status qua nested cause; cần request ID, proxy logs và stacktrace đã làm sạch. Không kết luận từ một HTTP code thiếu thông tin ai đã tạo response.

## 9. ProxySelector: logic mặc định và per-client

Trong Java, `java.net.ProxySelector` là một cơ chế quyết định proxy cho một URI. Default selector có thể đọc JVM proxy properties hoặc system proxy settings khi được hỗ trợ. Nhưng per-client `ProxySelector` có thể khác:

```java
// Ví dụ minh họa trong môi trường test: không in token/headers.
URI uri = URI.create("https://api.partner.example/health");
ProxySelector selector = ProxySelector.getDefault();
if (selector != null) {
    System.out.println(selector.select(uri));
}
```

Kết quả kiểu `[DIRECT]` hoặc `[HTTP @ proxy.corp.example/<unresolved>:3128]` chỉ nói **default selector hiện tại** nghĩ gì, không chứng minh mọi HTTP clients đều dùng nó. Một thư viện có custom client builder/route planner/connection manager, hard-coded Proxy.NO_PROXY hoặc service-mesh transparent egress có thể có behavior khác.

### 9.1. Java API có thể chọn proxy theo request

```java
// Ví dụ JDK 11+ HttpClient trong test/lab có cho phép proxy.
HttpClient client = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        new InetSocketAddress("proxy.corp.example", 3128)))
    .connectTimeout(Duration.ofSeconds(5))
    .build();
```

Để biên dịch ví dụ cần imports từ `java.net`, `java.net.http` và `java.time`. Không chạy ở production theo cách tạo request tới origin không được phép. Chính `HttpClient` instance được build mới quyết định policy: cấu hình proxy cấp JVM hoặc OS có thể không phải nguồn cuối cùng.

### 9.2. System proxy/PAC không đồng nhất giữa OS

`-Djava.net.useSystemProxies=true` có thể yêu cầu Java tham khảo proxy settings của OS được hỗ trợ; tính năng, PAC/WPAD handling, cache và ưu tiên override phụ thuộc JDK/OS/client. Nó thường là lựa chọn từ lúc JVM khởi động và **không** biến mọi thư viện Java thành browser. Cần xác minh bằng `ProxySelector` trên đúng JVM/client và socket remote thực; không suy từ browser “cũng truy cập được URL”.

## 10. SOCKS proxy và phân giải tên khác HTTP proxy

SOCKS proxy có thể được cấu hình qua `socksProxyHost`/`socksProxyPort` hoặc `new Proxy(Proxy.Type.SOCKS, ...)` cho những Java networking paths hỗ trợ. Nó khác HTTP forward proxy:

- Không cần HTTP `CONNECT host:443` như cơ chế explicit HTTP proxy.
- SOCKS client/server có thể dùng IP đã được client resolve hoặc yêu cầu proxy resolve hostname tùy SOCKS version/API/địa chỉ đã resolved.
- Java `InetSocketAddress.createUnresolved(host, port)` có thể giữ hostname chưa resolve cho các protocol/client hỗ trợ; không dùng nó như cam kết mọi SOCKS stack sẽ resolve ở proxy.
- Một `UnknownHostException` tại JVM có thể xảy ra trước khi kết nối SOCKS nếu client tự resolve origin.
- Một kết nối SOCKS TCP thành công chưa chứng minh TLS/HTTP origin hoạt động.

Không coi `socksProxyHost`, `https.proxyHost` và `HTTPS_PROXY` là ba cách viết tương đương.

## 11. Framework HTTP clients có nguồn proxy riêng

| Client/Framework | Nguồn config cần tìm | Phép đối chiếu tốt |
|---|---|---|
| `HttpURLConnection` | JVM network properties, Proxy/ProxySelector per call | Connection remote proxy/origin; noProxy decision |
| JDK 11+ `java.net.http.HttpClient` | Builder proxy/selector, client config | `client.proxy()` và connection behavior |
| Apache HttpClient | Route planner, HttpHost proxy, system-properties mode/config | Effective route planner và socket remote |
| OkHttp | Proxy, ProxySelector, DNS, connection pool | Request event listener/route info nếu bật |
| Netty/Reactor Netty | ProxyProvider, event loops, resolver/transport | Channel connect target, address resolver, remoteAddress |
| gRPC Java | Channel transport, proxy detection/config, name resolver | Channel target/resolved addresses/CONNECT path |
| Spring Boot | Server address + underlying HTTP client builder/framework | Effective binder/client bean, not only env |
| Service mesh transparent proxy | Sidecar/CNI/netns redirect | Actual OS path, telemetry and proxy policy |

Tên API và default mode phụ thuộc **version**. Tránh viết “Spring tự đọc mọi `HTTPS_PROXY`” hoặc “OkHttp luôn theo `-Dhttps.proxyHost`”. Đầu tiên hãy xác định dependency/client bean đang xử lý request.

## 12. Java diagnostic snippet: in quyết định, không làm request mạng

Đoạn minh họa cho **lab/staging** hoặc diagnostic endpoint nội bộ có quyền; nó không tự tạo kết nối tới origin. Không thêm endpoint dump JVM properties vào production API công khai:

```java
import java.net.*;
import java.util.*;

public final class ProxyDnsInspector {
    public static void main(String[] args) throws Exception {
        String host = "api.partner.example";
        URI uri = URI.create("https://" + host + "/health");

        // Chỉ đọc các cờ không phải secret, không dump System.getProperties().
        String[] keys = {
            "java.net.useSystemProxies",
            "java.net.preferIPv4Stack",
            "java.net.preferIPv6Addresses",
            "http.proxyHost",
            "http.proxyPort",
            "https.proxyHost",
            "https.proxyPort",
            "http.nonProxyHosts"
        };
        for (String key : keys) {
            String value = System.getProperty(key);
            System.out.println(key + " = " + (value == null ? "(unset)" : value));
        }

        ProxySelector selector = ProxySelector.getDefault();
        System.out.println("Default ProxySelector: " +
            (selector == null ? "(null)" : selector.select(uri)));

        for (InetAddress a : InetAddress.getAllByName(host)) {
            System.out.println("DNS candidate: " +
                a.getClass().getSimpleName() + " " + a.getHostAddress());
        }
    }
}
```

**Giới hạn quan trọng:**

- Chạy class bằng một JVM **mới** có thể cho kết quả khác JVM ứng dụng đã chạy: flags, environment, network namespace, DNS cache, library và proxy selector riêng.
- Java default `ProxySelector` không nhất thiết là selector của `Apache HttpClient/OkHttp/Netty` đang được app dùng.
- `InetAddress.getAllByName` chỉ đưa ra **địa chỉ ứng viên** (và thứ tự theo resolver/flags), không chứng minh socket đã chọn IP nào.
- Proxy hostnames có thể là thông tin nội bộ; không chia sẻ output thiếu kiểm soát.
- Một số Java client có DNS resolver riêng hoặc proxy remote DNS; kết quả `InetAddress` không đại diện cho mọi request.
- Không in toàn bộ `System.getenv()`/`System.getProperties()`: dễ lộ proxy credentials, database passwords hoặc tokens.

## 13. “Bind address” của server là địa chỉ local, không phải destination

Khi Java tạo server socket, nó phải bind vào **địa chỉ IP local + port** trong network namespace của tiến trình. Địa chỉ đó quyết định những interface/địa chỉ mà kernel có thể nhận kết nối:

| Bind value | Diễn giải điển hình | Phạm vi kết nối |
|---|---|---|
| `127.0.0.1:8080` | IPv4 loopback | Chỉ những tiến trình chung network namespace |
| `0.0.0.0:8080` | IPv4 wildcard | Mọi IPv4 local addresses mà firewall cho phép |
| `192.168.10.15:8080` | Một IPv4 local cụ thể | Chỉ local interface/address đó |
| `[::1]:8080` | IPv6 loopback | IPv6 loopback trong cùng namespace |
| `[::]:8080` | IPv6 wildcard | IPv6 local addresses; có nhận IPv4-mapped không tùy socket/OS |
| `10.42.1.27:8080` | Pod IP cụ thể | Chỉ khi IP tồn tại trong namespace, và có route/policy phù hợp |

**Wildcard không có nghĩa “có thể truy cập từ Internet”**. Một tiến trình bind `0.0.0.0:8080` nhưng cloud security group, NetworkPolicy hoặc ingress chưa cho phép thì external clients vẫn thất bại. Ngược lại, bind loopback là một giới hạn ở **socket local** mà route bên ngoài không thể đơn giản sửa bằng DNS.

### 13.1. Source bind khác server bind

Client TCP socket có thể đặt **local source address** trước khi connect, ví dụ ép một ENI/source IP trên host multi-homed. Server bind là listener nhận inbound; client bind là source IP/port của outbound connection. `java.net.BindException: Cannot assign requested address` trên outbound có thể do client cố dùng source IP không có trên host, không liên quan server ứng dụng nghe cổng nào.

### 13.2. Bind không giống HTTP Host hay TLS SNI

Server có thể bind `0.0.0.0:8443` để nhận TCP, nhưng TLS chỉ chấp nhận một SNI/certificate hoặc HTTP virtual host. TCP connect PASS không chứng minh TLS/HTTP sẽ PASS. Ngược lại, một hostname DNS đẹp không làm listener `127.0.0.1` tự trở thành `0.0.0.0`.

## 14. Ví dụ Java ServerSocket: loopback và wildcard

Một ví dụ **chỉ dành lab/staging** để minh họa binding:

```java
import java.net.*;

public final class BindDemo {
    public static void main(String[] args) throws Exception {
        // Thử "127.0.0.1" rồi "0.0.0.0" trong lab; không chạy 2 bản
        // trên cùng port đồng thời hoặc trong production server.
        String bindIp = args.length == 0 ? "127.0.0.1" : args[0];

        try (ServerSocket server = new ServerSocket()) {
            server.bind(new InetSocketAddress(
                InetAddress.getByName(bindIp), 8080));
            System.out.println("Listening at " + server.getLocalSocketAddress());
            try (Socket client = server.accept()) {
                client.getOutputStream().write("OK\n".getBytes(
                    java.nio.charset.StandardCharsets.US_ASCII));
            }
        }
    }
}
```

Khi bind `127.0.0.1`, một client cùng namespace có thể kết nối tới loopback; một client trên Pod khác kết nối qua Pod IP thường không thể đến listener đó. Khi bind `0.0.0.0`, listener nhận IPv4 trên các địa chỉ local nhưng còn phụ thuộc routing/firewall.

**Không dùng ví dụ chạy listener 8080 trên production**, vì chiếm port, lộ cổng hoặc chặn service thật. Trong điều tra production, **đọc listener đang có** qua công cụ OS và cấu hình server.

### 14.1. Bind vào IP không được cấu hình

Ví dụ JVM muốn bind `10.10.99.99:8080` nhưng namespace chỉ có `10.42.1.27` và loopback. Trừ các cơ chế nonlocal bind đặc biệt có kiểm soát, kernel thường từ chối:

```text
java.net.BindException: Cannot assign requested address
```

Điều này khác:

```text
java.net.BindException: Address already in use
```

Lỗi thứ hai thường là trùng local address/port (hoặc các ràng buộc socket khác) với listener đã tồn tại; cần xem `ss -ltnp` và port ownership, không tự tắt tiến trình đang nghe.

## 15. Framework server config: Spring Boot, Tomcat, Netty

Trong Spring Boot embedded web server, các khóa cấu hình thông dụng:

```yaml
# Minh họa cấu hình lab; chỉ thay qua pipeline được chủ dịch vụ duyệt.
server:
  address: 0.0.0.0
  port: 8080
```

Một số môi trường đặt `SERVER_ADDRESS` hoặc JVM/system properties, command-line args/config profiles/ConfigMap. **Cấu hình hiệu lực** chịu precedence của framework/version, không kết luận từ một file YAML nếu run profile hoặc env override.

| Công nghệ | Vị trí cần xác minh | Cạm bẫy |
|---|---|---|
| Spring Boot embedded Tomcat | `server.address`, `server.port`, actual connector | Management listener có thể riêng |
| Spring Boot WebFlux/Reactor Netty | Web server bind config, Netty server channel | HTTP client Netty proxy config độc lập |
| Servlet container Tomcat riêng | Connector `address`/`port` trong server config | `localhost` có thể resolve khác IPv4/IPv6 |
| Jetty/Undertow | Connector/listener host/port | Một connector HTTP, một HTTPS có bind khác |
| gRPC Java server | Netty builder/SocketAddress, TLS server port | gRPC channel/client target không phải bind |
| Java RMI/JMX | Bind/listen socket và advertised hostname/port | Stub address có thể trỏ sai network |
| Micrometer/Actuator | Management endpoint/listener | Health PASS không chứng minh main app port |

Ví dụ nếu cấu hình management server trên port khác:

```yaml
management:
  server:
    port: 9090
    address: 127.0.0.1
```

Một `curl http://localhost:9090/actuator/health` PASS trong container chỉ chứng minh **management listener** có thể phản hồi, không chứng minh ứng dụng chính trên 8080 có thể truy cập qua Pod IP/Service. Các tổ hợp `management.server.address`/port hợp lệ còn tùy cấu hình Spring Boot/version.

### 15.1. “Address advertised” có thể khác bind

Với RMI/JMX và một số distributed protocols, service có thể **nghe một địa chỉ** nhưng quảng cáo hostname/IP khác cho client kết nối tiếp. `java.rmi.server.hostname` thường liên quan địa chỉ advertised cho remote references, không phải một lựa chọn bind tất cả listeners. Nếu request bước đầu PASS rồi callback/secondary connection timeout, kiểm tra advertised address/port, NAT, DNS và firewall thay vì thay server bind mù.

## 16. Socket nằm trong network namespace nào?

Trên Kubernetes:

```text
Node host namespace:
    node IP 192.0.2.50, kubelet, host network processes

Pod checkout namespace:
    lo = 127.0.0.1
    eth0 = 10.42.1.27
    Java process bind 127.0.0.1:8080
    Sidecar (nếu có) cùng Pod netns có thể gọi localhost:8080

Pod caller khác:
    eth0 = 10.42.2.31
    TCP to 10.42.1.27:8080 -> cannot reach loopback-only listener
```

Với container network mode thông thường, `127.0.0.1` trong Pod **không phải** loopback của node và cũng không phải loopback của Pod khác. Các containers **trong cùng Pod** thường chia sẻ network namespace; sidecar/health probe dùng localhost có thể khiến cảm giác server khỏe dù client bên ngoài không vào được.

### 16.1. Docker host port publishing cũng không sửa bind loopback bên trong

Ví dụ container bridge network:

```text
Host 0.0.0.0:18080 -> Docker published port -> container IP:8080
Java in container binds 127.0.0.1:8080
```

Nếu port forwarding tới container IP, listener chỉ ở container loopback không thể được phục vụ như kỳ vọng. Đừng suy từ `docker ps` hiển thị `0.0.0.0:18080->8080/tcp` rằng ứng dụng đang nghe `0.0.0.0:8080` **bên trong** container.

### 16.2. Không sửa bind vội khi có proxy cùng Pod

Có kiến trúc cố ý bind app `127.0.0.1`, rồi sidecar/ingress container trong **cùng network namespace** nhận traffic ngoài và forward localhost. Khi đó bind loopback là **thiết kế an toàn**, không phải lỗi. Cần vẽ gateway/sidecar path, kiểm tra proxy listener/route trước khi đề xuất đổi app sang wildcard.

## 17. Xác minh listener trong Linux namespace thực

Lệnh quan sát trên đúng host/container/Pod có quyền:

```bash
# TCP LISTEN, số cổng, PID/process nếu đủ quyền
ss -ltnp

# Giới hạn ví dụ port 8080, không thay đổi socket
ss -ltnp '( sport = :8080 )'

# Các địa chỉ/interface local
ip -br addr
ip -4 addr show
ip -6 addr show

# Kiểm tra route tới client/source giả định khi cần return path
ip route get 10.42.2.31
ip -6 route get 2001:db8:abcd::31
```

Nếu nhìn thấy:

```text
LISTEN ... 127.0.0.1:8080
```

=> Có listener ở IPv4 loopback trong **namespace vừa đo**. Nếu:

```text
LISTEN ... 0.0.0.0:8080
```

=> Listener IPv4 wildcard, nhưng chưa chứng minh firewall/Kubernetes Service/TLS healthy.

Nếu:

```text
LISTEN ... [::]:8080
```

=> Listener ở IPv6 wildcard. **Không tự suy nó nhận cả IPv4**: hành vi dual-stack phụ thuộc socket options, `IPV6_V6ONLY`, hệ điều hành và JVM runtime. Xác minh riêng hai họ địa chỉ từ đúng nguồn.

### 17.1. Cần đọc đúng process, không phải container phụ

Khi chạy `kubectl exec` với Pod nhiều containers, mặc định container được chọn có thể khác Java app. Lệnh `ss` trong sidecar container có thể nhìn cùng network namespace nhưng PID namespace/capabilities khác, nên process name/PID hiển thị không đầy đủ. Ghi rõ container, Pod UID, node và netns context.

### 17.2. Linux có thể hiển thị tcp6 cho socket dual-stack

`netstat -ltn` hoặc `ss -ltn` hiển thị `tcp6 :::8080` không nhất thiết nghĩa IPv4 không dùng được. Phải test socket **tới địa chỉ IPv4 và IPv6 cụ thể**, xác minh syscall/options khi cần, không chỉ dựa vào chữ `tcp6`.

## 18. Trên Windows: listeners, addresses và route

PowerShell đọc trạng thái network:

```powershell
# Địa chỉ local và TCP listening sockets
Get-NetIPAddress
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -eq 8080 } |
    Select-Object LocalAddress,LocalPort,OwningProcess

# Mapping PID và process, theo quyền
Get-Process -Id 12345

# DNS records và network path tới đích
Resolve-DnsName api.partner.example -Type A
Resolve-DnsName api.partner.example -Type AAAA
Test-NetConnection api.partner.example -Port 443
```

`Test-NetConnection` không tự dùng proxy settings như Java HTTP client, không chứng minh HTTPS/mTLS. Trên Windows, firewall profile/endpoint rules, IPv4/IPv6 routes và service account permissions vẫn có thể khác Java app. Không thay `netsh interface ipv6` hoặc Windows Firewall để thử trước khi so route/actual remote IP.

## 19. Kubernetes Service, bind và endpoint readiness

Một Kubernetes Service trỏ tới Pod qua EndpointSlice/Service port routing. Điều kiện cơ bản:

1. Service selector chọn đúng Pods (hoặc endpoints được quản lý đúng cách).
2. EndpointSlice có địa chỉ Pod/targetRef, readiness phù hợp.
3. `port`/`targetPort` đúng nơi app lắng nghe.
4. JVM bind vào Pod IP hoặc wildcard/phương thức sidecar proxy hợp lệ.
5. CNI/NetworkPolicy, service mesh và node dataplane cho phép flow.
6. Ứng dụng xử lý TLS/HTTP/gRPC theo endpoint/Host/SNI đúng.

Lệnh chỉ đọc:

```bash
kubectl get service checkout -n shop -o yaml
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o yaml

kubectl get pod checkout-7d9 -n shop -o wide
kubectl get pod checkout-7d9 -n shop -o yaml

# Nếu namespace/policy được phép đọc:
kubectl get networkpolicy -n shop
```

Nếu Pod Ready nhưng Service không nhận response, đừng mặc định bind sai: readiness probe có thể kiểm tra localhost/management port khác, EndpointSlice không trỏ endpoint đúng, NetworkPolicy chặn, TLS fail hoặc app chỉ bind v6.

### 19.1. Readiness probe có thể tạo false confidence

Một probe `httpGet` hướng tới Pod IP mặc định thường sẽ không PASS nếu app chỉ bind loopback; nhưng một `exec` probe trong container gọi `localhost`, hoặc sidecar chuyển traffic, có thể PASS. Phải **đọc loại probe**, không khẳng định mọi Kubernetes readiness probes đều dùng localhost hoặc Pod IP.

### 19.2. Địa chỉ server “đã đúng” nhưng targetPort sai

Nếu Java listen `0.0.0.0:8080`, Service `port: 80` → `targetPort: 9090`, request vẫn connection refused hoặc timeout. Phần kiểm chứng phải đối chiếu socket 8080 và EndpointSlice/targetPort thực trước khi chỉnh `server.address`.

## 20. IPv4, IPv6 và DNS A/AAAA là ba lớp khác nhau

| Thành phần | Ví dụ | Điều nó chứng minh |
|---|---|---|
| DNS A | `api.partner.example -> 203.0.113.25` | Hostname có IPv4 address candidate |
| DNS AAAA | `api.partner.example -> 2001:db8:abcd::25` | Hostname có IPv6 address candidate |
| JVM `InetAddress` | Danh sách địa chỉ ứng viên/thứ tự | JVM resolver nhìn thấy gì lúc lookup |
| Route `ip -4 route` | IPv4 next hop/interface | Có route v4 (còn firewall/return path) |
| Route `ip -6 route` | IPv6 next hop/interface | Có route v6 (còn firewall/return path) |
| Socket remote address | `[2001:db8:abcd::25]:443` | Một connection đã chọn IPv6 |
| TCP connect result | Connected, refused, timeout | Một endpoint cụ thể ở tầng TCP |
| TLS/HTTP result | SNI/cert, 200/403/503 | Layer khác sau TCP, không thay route |

**DNS có AAAA không đồng nghĩa network có IPv6 route.** Một Pod dual-stack A+AAAA có thể chỉ có IPv4 egress; một Java client ưu tiên AAAA nhưng không fallback phù hợp sẽ thất bại, trong khi `curl -4` thành công.

### 20.1. IPv6 literal và dấu ngoặc vuông

Trong URI/HTTP:

```text
https://[2001:db8:abcd::25]:443/health
```

Dấu `[]` phân biệt IPv6 literal với port. `https://2001:db8:abcd::25:443` thường không phải cách biểu diễn URI host-port hợp lệ. Với hostname thực, vẫn nên giữ tên trong URL để xác thực SNI/certificate; kết nối thẳng IP literal có thể làm mismatch certificate hoặc Host.

## 21. Hai property JVM ảnh hưởng lựa chọn address family

### 21.1. `java.net.preferIPv4Stack`

Ví dụ startup:

```bash
java -Djava.net.preferIPv4Stack=true -jar service.jar
```

Trong nhiều JDK/platform, lựa chọn này khiến JVM dùng IPv4-only socket stack cho Java networking APIs phù hợp, có thể không tạo/kết nối IPv6 socket theo đường Java API chuẩn. Nó **không thay đổi DNS zone, route của OS hay policy egress**. Cần xác minh JDK/version và network implementation của client; native transport có thể có behavior khác.

### 21.2. `java.net.preferIPv6Addresses`

```bash
java -Djava.net.preferIPv6Addresses=true -jar service.jar
```

Nó có thể thay đổi thứ tự ưu tiên IPv6 so với IPv4 trong `InetAddress` khi cả hai có sẵn, tùy JDK/platform. **Không đảm bảo** rằng request sẽ sử dụng IPv6 nếu DNS/route/socket client không hỗ trợ; một library có thể áp thuật toán thử nhiều addresses riêng.

Nhiều JDK có hành vi mặc định ưu tiên IPv4 khi hostname có cả A/AAAA; nhưng giá trị mặc định, OS DNS ordering và library behavior cần được xác minh trên JVM thực. **Không áp dụng suy luận “DNS AAAA đứng đầu = socket chắc IPv6”**.

### 21.3. Hai cờ không phải công tắc sửa mạng

| Quan sát | Điều không nên làm | Phép kiểm tra đúng |
|---|---|---|
| IPv6 route thiếu | Ép toàn fleet `preferIPv4Stack=true` ngay | A/AAAA, route v6, actual socket và policy |
| IPv4 broken | Ép `preferIPv6Addresses=true` ngay | IPv6 availability, DNS/server AAAA và port |
| Server only listens v4 | Tự đặt `preferIPv6Addresses=true` | Bind config/local addresses/socket state |
| Server only listens v6 | Tự tắt IPv6 | IPV6_V6ONLY/JVM socket option, v4/v6 probes |
| DNS cache stale | Restart JVM hàng loạt | Cache TTL, app resolver, connection pool |

Thay các cờ JVM có thể ảnh hưởng **mọi network connection trong tiến trình**, gồm database, DNS, management endpoints, client/server sockets và service discovery. Chỉ thay theo owner và rollback/compatibility tests.

## 22. DNS cache Java: record thay rồi process vẫn dùng IP cũ

`InetAddress` có thể cache kết quả resolution thành công và thất bại. TTL phụ thuộc security properties, runtime/version và môi trường:

- `networkaddress.cache.ttl`: TTL cache positive lookup trong Java security networking.
- `networkaddress.cache.negative.ttl`: TTL cho failed lookup (negative cache).
- Một số vendor có implementation-specific aliases như `sun.net.inetaddr.ttl`; không xem chúng là public portable API.
- Những khóa `networkaddress.cache.*` là **Java security properties**, không nhất thiết được set hiệu quả bằng `-Dnetworkaddress.cache.ttl=...` như ordinary system property.
- Một HTTP client có **connection pool** có thể tiếp tục dùng socket/IP cũ sau TTL; DNS cache hết hạn không tự thay kết nối đang sống.
- Một client có DNS resolver riêng (Netty, OkHttp custom DNS) có thể không dùng toàn bộ cache/TTL của `InetAddress`.

### 22.1. Tách record hiện tại khỏi socket đã chọn

Ví dụ:

```text
10:00 DNS returns A=203.0.113.25, AAAA=2001:db8:abcd::25
10:01 Java connection pool established to 203.0.113.25
10:05 DNS changes A to 203.0.113.26
10:06 dig returns 203.0.113.26
10:06 Java pool may still reuse 203.0.113.25
```

Khi đó `dig` trả IP mới không chứng minh “JVM đang giải tên sai”. Cần đọc actual remote socket IP và connection reuse/pool lifetime, DNS resolver/cache của thư viện. Không restart toàn bộ Pods để làm sạch cache khi chưa có bằng chứng và change plan.

## 23. Một HTTP client quyết định thử A/AAAA theo cách nào?

Một số thư viện thử địa chỉ theo thứ tự do resolver cung cấp; một số có retry/fallback hoặc chiến lược gần với *Happy Eyeballs* (thử hai họ địa chỉ để giảm delay) tùy version/transport. Không khẳng định **mọi Java client** thực hiện RFC 8305 hoặc rằng `InetAddress.getAllByName` quyết định final remote socket.

Quy trình đo:

1. Xác định đúng HTTP client/Netty transport và version.
2. Ghi DNS results A/AAAA/TTL và resolver runtime.
3. Đọc JVM IPv4/IPv6 preference flags và OS route/interface.
4. Ghi **remote address** trên connection attempt thành công/thất bại, không chỉ danh sách candidates.
5. Kiểm tra TCP SYN thực (v4 hoặc v6), fallback attempts và timings.
6. Xem proxy decision: nếu đi proxy, JVM có thể chỉ kết nối IPv4/IPv6 **của proxy**, không phải origin.
7. Đối chiếu TLS Host/SNI và HTTP outcome sau TCP.

Một HTTP client dùng SOCKS/forward proxy có thể giao hostname cho proxy resolve; khi đó DNS của origin và IP family của **proxy→origin** không thể được suy từ DNS lookup JVM client.

## 24. Kiểm thử riêng IPv4 và IPv6

Từ **cùng network namespace** của workload được phép:

```bash
# DNS candidates (OS resolver behavior có thể khác JVM)
getent ahostsv4 api.partner.example
getent ahostsv6 api.partner.example

# Route của mỗi họ tới một IP cụ thể
ip -4 route get 203.0.113.25
ip -6 route get 2001:db8:abcd::25

# Với endpoint được phép, dùng curl phân tách họ địa chỉ.
curl -4 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.partner.example/health'
curl -6 --verbose --connect-timeout 5 --max-time 15 \
  'https://api.partner.example/health'
```

**Rất quan trọng:** `curl -4/-6` chủ yếu ràng buộc family của **địa chỉ mà curl kết nối**. Nếu dùng explicit proxy, `-4`/`-6` có thể áp cho **proxy hostname**, không kiểm tra family của origin mà proxy tự resolve. Phải ghi có proxy hay không, TCP remote IP thực và proxy logs. Không tự vô hiệu proxy bắt buộc để đo direct path.

Các lệnh `getent`/`curl` cũng có resolver/caching khác JVM; kết quả là **đối chứng của OS/client**, không chứng minh selection trong Java.

### 24.1. TCP kiểm tra bằng IP family không thay TLS check

Một probe TCP tới `203.0.113.25:443` hoặc `[2001:db8:abcd::25]:443` chứng minh kết nối ở tầng TCP; nếu HTTPS đòi đúng hostname/SNI, phải giữ URL hostname hoặc dùng công cụ override resolution có kiểm soát. Không dùng `curl -k` làm kết quả TLS PASS.

## 25. Proxy và IPv4/IPv6 phải được xét cùng nhau

Bốn path dễ bị nhầm:

```text
A. JVM DIRECT via IPv4:     JVM -> 203.0.113.25:443
B. JVM DIRECT via IPv6:     JVM -> [2001:db8:abcd::25]:443
C. JVM HTTP proxy via v4:   JVM -> 192.0.2.10:3128 -> origin
D. JVM HTTP proxy via v6:   JVM -> [2001:db8:feed::10]:3128 -> origin
```

Trong C/D, **IP family của kết nối client→proxy** độc lập với **proxy→origin**. Một `curl -6` thành công qua proxy IPv6 không chứng minh origin IPv6 reachable từ workload; proxy có thể dùng IPv4 tới origin. Ngược lại, client JVM có thể gặp `Network is unreachable` khi cố nối IPv6 tới proxy dù origin chỉ có A record.

Bảng đo đủ thông tin:

| Phép thử | Remote socket tại client | Proxy→origin | Kết luận tối đa |
|---|---|---|---|
| Java trực tiếp v4 | `203.0.113.25:443` | Không có | JVM→origin v4 path |
| Java trực tiếp v6 | `[2001:db8:abcd::25]:443` | Không có | JVM→origin v6 path |
| Java qua proxy v4 | `192.0.2.10:3128` | Có, cần proxy logs | JVM→proxy v4 path |
| Java qua proxy v6 | `[2001:db8:feed::10]:3128` | Có, cần proxy logs | JVM→proxy v6 path |

Không đánh giá thành công/chặn firewall dựa trên origin IP khi **client thực ra chưa bao giờ mở socket tới origin**.

## 26. Phân loại lỗi Java theo tầng, không theo một chuỗi exception

| Java exception/response | Dấu hiệu ưu tiên | Cần xác minh |
|---|---|---|
| `UnknownHostException` | Host không resolve trong resolver path hiện tại | FQDN, DNS server/cache, proxy DNS location |
| `UnresolvedAddressException` | Socket API nhận địa chỉ chưa resolved không phù hợp | Client resolver/proxy type và remote target |
| `ConnectException: Connection refused` | TCP SYN nhận RST/reject hoặc endpoint không listen | Remote IP:port, backend listener, firewall reject |
| `ConnectException: Connection timed out` hoặc `SocketTimeoutException` lúc connect | SYN không hoàn tất trong timeout | Route v4/v6, firewall, proxy/target IP, SYN captures |
| `NoRouteToHostException` | Route/host unreachable hoặc ICMP reject trong path | IPv4/v6 route, CNI, gateway, local policy |
| `SocketException: Network is unreachable` | Không có route/khả năng family phù hợp | `ip -4/-6 route`, actual selected address |
| `BindException: Cannot assign requested address` | Source/server bind IP không tồn tại hoặc nonlocal bind bị cấm | Local addresses, source bind config, netns |
| `BindException: Address already in use` | Local port/address collision | Existing LISTEN sockets, PID |
| `SocketTimeoutException: Read timed out` | Connect có thể đã thành công, chờ dữ liệu quá hạn | Proxy/origin response, TCP bytes, app latency |
| `SSLHandshakeException` | TLS cert/SNI/ALPN/protocol/auth issue | Certificate chain, TLS logs, proxy interception |
| HTTP `407` | Forward proxy auth | Proxy credentials/mechanism, source of status |
| HTTP `403` | Có thể proxy CONNECT deny hoặc origin/WAF deny | HTTP stage, CONNECT vs app response |
| HTTP `502/503/504` | Proxy/gateway/backend | Response flags, origin health, request ID |

**Cẩn trọng:** cách exception được bọc trong `ExecutionException`, `CompletionException`, Reactor/Netty error hoặc gRPC status phụ thuộc library. Đừng chỉ regex chữ `timeout` rồi xác định nguyên nhân. Cần xem **root cause chain**, remote IP:port, thời điểm, phase (DNS/connect/TLS/read) và packet/log.

### 26.1. “Connection refused” không đồng nghĩa Java bind sai

Khi Java **làm client** và bị refused, remote listener có thể chưa mở, Service targetPort sai, firewall REJECT hoặc proxy đang từ chối TCP. Khi Java **làm server** và `BindException` xảy ra, đó mới là lỗi tạo local listener/socket. Phân vai source/target trước khi sửa cấu hình.

### 26.2. IPv6 lỗi nhanh, IPv4 thử chậm có thể nhìn như latency cao

Nếu AAAA được thử trước và IPv6 bị timeout trong vài giây, HTTP client mới fallback A, tổng connect latency có thể lớn dù request cuối HTTP 200. Một client khác có Happy-Eyeballs-style racing có thể tránh trễ. Đo **từng attempt và địa chỉ được chọn**, không suy từ HTTP status cuối.

## 27. Kiểm tra JVM đang chạy: version, PID và flags

Lệnh đọc-only trên **đúng host/container/Pod**:

```bash
# JVM version nếu binary trong container có mặt
java -version

# Java processes nếu JDK tools có và quyền được cấp
jcmd -l

# JVM startup arguments. CÓ THỂ CHỨA SECRETS trong command line.
jcmd 12345 VM.command_line

# System properties. CÓ THỂ CHỨA PASSWORDS/TOKENS.
# Không dump toàn bộ output lên ticket/log chung.
jcmd 12345 VM.system_properties
```

**Không** chạy lệnh dump properties/command line ở môi trường nhạy cảm nếu chưa có quyền và phương pháp lọc/redact tại nguồn. Thay vì đăng toàn bộ kết quả, lấy **chỉ tên và giá trị an toàn liên quan** theo runbook, ví dụ `java.net.preferIPv4Stack` và `java.net.preferIPv6Addresses`, xác nhận có thay đổi runtime không.

Những bất định:

- `jcmd` cần cùng user hoặc quyền phù hợp; container JRE/JDK slim có thể không chứa.
- PID hiển thị từ host khác PID trong container; phải chọn đúng namespace.
- Không thấy `-Dhttps.proxyHost` trong command line **không chứng minh** `System.setProperty(...)` chưa chạy hoặc library không có proxy riêng.
- `java -version` của shell có thể khác binary Java đã chạy ứng dụng; ưu tiên process-specific executable/version/image.
- `jcmd VM.system_properties` là snapshot lúc kiểm tra, không cho biết proxy decision ở request cách đây 20 phút.
- Dynamic property update có thể không cập nhật native/OS proxy selector hoặc address-family behavior vốn được chốt lúc startup.

### 27.1. JFR, thread dump và debug logging

Java Flight Recorder (JFR) có thể hỗ trợ quan sát socket read/write, TLS handshakes và thread activity tùy JDK/config. JDK HTTP client hay framework có metrics/log/event listeners riêng. Nhưng bật recording hoặc debug verbose có thể phát sinh overhead và lộ endpoint/headers/credentials.

Nếu chưa có sẵn observability, ưu tiên **app request ID, client route metrics, OS socket state và proxy logs**. Tránh kích hoạt `javax.net.debug=all` hoặc in HTTP headers/secrets trên toàn production mà không có security approval.

## 28. Socket có ở OS nhưng JVM báo URL khác: không đánh đồng

Ví dụ:

```text
JVM process PID 1:
  listener 0.0.0.0:8080
  outbound client via HTTP proxy 192.0.2.10:3128

App logs:
  HTTP request https://api.partner.example failed

ss -ntp (same Pod):
  ESTAB 10.42.1.27:51872 -> 192.0.2.10:3128
```

Socket đó là **client→proxy**, không phải kết nối trực tiếp origin `203.0.113.25:443`. Người điều tra phải ghép PID/connection time và proxy CONNECT/request ID. Một socket `ESTABLISHED` có thể là keepalive connection của request khác; không kết luận bằng ảnh chụp không gắn timestamp.

### 28.1. Ví dụ read-only socket evidence

```bash
# Snapshot TCP sockets trên đúng host/netns
ss -tnp

# Listener riêng port 8080
ss -ltnp '( sport = :8080 )'

# Nếu được phép, xem connect to proxy port 3128
ss -tnp '( dport = :3128 )'
```

Output `ss` đôi khi không có PID nếu thiếu quyền, và một kết nối rất ngắn có thể biến mất trước lúc lấy snapshot. Khi đó dùng app/client metrics hoặc bounded packet capture thay vì liên tục polling ở tần suất cao.

## 29. Bounded packet capture để phân biệt client→proxy, client→origin

Trên host/pod được cho phép và đúng interface:

```bash
# TCP tới explicit proxy (proxy IP là địa chỉ giả định)
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'host 192.0.2.10 and tcp port 3128'

# TCP tới origin IPv4 nếu theo thiết kế direct:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'host 203.0.113.25 and tcp port 443'

# TCP IPv6 tới origin nếu theo thiết kế direct:
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'ip6 and host 2001:db8:abcd::25 and tcp port 443'
```

Không bắt full HTTPS payload hoặc headers có tokens; xác định phù hợp data privacy, BPF đúng điểm đo và giới hạn capture. TCP SYN/ACK/RST cho biết ranh giới mạng; packet capture ở Pod có sidecar/eBPF proxy có thể chỉ thấy leg app→proxy hoặc node path khác.

### 29.1. Cách đọc SYN/RST/timeout

| Packet observation | Hướng nghi vấn | Cần thêm |
|---|---|---|
| Không thấy SYN tại client | DNS/proxy choice/app chưa connect/capture filter sai | Socket/event logs, đúng interface |
| SYN tới proxy, proxy trả RST | Proxy port/listener/firewall reject | Proxy logs và policy |
| SYN tới origin v6, không có SYN-ACK | IPv6 route/security/remote listener | v6 route, server capture/counters |
| SYN tới origin v4, nhận SYN-ACK | TCP v4 path hoạt động | TLS/HTTP hoặc app đọc dữ liệu |
| Client nhận RST tức thì | Remote host/proxy/firewall reject | Xác định nơi phát RST |
| TCP connect xong, TLS alert | TLS/inspection/SNI/cert | TLS logs, peer handshake |
| HTTP 407 sau TCP | Proxy auth | Proxy status/error log |

Không nhìn thấy SYN không đủ chứng minh Java không tạo socket nếu capture không đúng netns/interface/offload hoặc flow đi qua UNIX domain socket/sidecar redirection.

## 30. Một công cụ thay đổi đường đi có thể làm đối chứng sai

Các phép thử dưới đây **không tương đương**:

```text
A. curl URL (env HTTPS_PROXY present)
B. curl -4 URL (proxy may be contacted via IPv4)
C. curl -6 URL (proxy may be contacted via IPv6)
D. Java HttpURLConnection with https.proxyHost
E. Java JDK HttpClient with per-client ProxySelector
F. Java Netty HTTP client with custom resolver/proxy
G. Java application calling localhost management endpoint
H. Java application calling external Service via Kubernetes DNS
```

Nếu A PASS nhưng D FAIL, chưa đủ biết do HTTP library, TLS truststore hay proxy auth. Hãy ghi một **ma trận điều kiện**, giữ các biến khác cố định:

| Phép thử | Client/Process | Proxy chosen | Remote socket | DNS/IP family | TLS/HTTP |
|---|---|---|---|---|---|
| A | curl (same Pod) | Env proxy | Proxy IPv4 | Proxy A | CONNECT 200 + origin 200 |
| B | Java app | DIRECT | Origin IPv6 | AAAA | TCP timeout |
| C | Java app after config validation | Approved proxy | Proxy IPv4 | Proxy A | Pending |
| D | Java app second Pod | Approved proxy | Proxy IPv4 | Proxy A | PASS |

Chỉ ghi `PASS` khi thực đo. Không tự triển khai thay config C trên production để tạo một hàng thử nghiệm.

## 31. Phân biệt “bind thành công” với “service truy cập được”

Một server Java có thể:

- Bind `0.0.0.0:8080` nhưng cloud SG/NetworkPolicy chặn inbound.
- Bind `127.0.0.1:8080` và được **sidecar localhost proxy** forward traffic đúng thiết kế.
- Bind `[::]:8080` và hỗ trợ cả v4/v6 trên một Linux/JDK, nhưng chỉ v6 trên môi trường khác.
- Bind đúng Pod IP nhưng Service targetPort trỏ cổng khác.
- Bind đúng listener nhưng TLS mTLS từ client không được chấp nhận.
- Bind đúng và TLS PASS nhưng backend app HTTP 503.
- Chỉ start management listener 9090 còn main server 8080 chưa start.
- Trả health trên localhost nhưng Service EndpointSlice chưa Ready.

Vì vậy phải đo **listener address → Service EndpointSlice/targetPort → TCP path → TLS/HTTP**, không chốt “bind đúng” bằng một dòng server log `Started on port 8080`.

## 32. Lỗi bind chỉ một phần sau đổi địa chỉ IPv6

Ví dụ startup config:

```text
server.address=::1
server.port=8080
Service target IP=10.42.1.27 (IPv4 Pod)
Readiness probe from same Pod uses localhost
```

Server có thể nghe IPv6 loopback `::1`; client đi IPv4 Pod IP không reach được. `localhost` có thể resolve A/AAAA và chọn họ khác nhau ở JVM/OS, khiến một phép `curl localhost` thành công và một phép khác thất bại.

**Phép thử đúng:** đọc `ss -ltnp` và `ip -4/-6 addr` trong Pod, probe riêng `127.0.0.1:8080`, `[::1]:8080` và Pod IPv4/IPv6 theo những endpoint được phép. Không thay cờ JVM để ép IPv4 trước khi biết app bind cụ thể là gì.

## 33. Container dual-stack: địa chỉ có thể thuộc namespace nhưng route chưa có

Một Pod có IPv4+IPv6 addresses hoặc `ip -6 addr` hiển thị địa chỉ link-local chưa có nghĩa nó có IPv6 route đến Internet/partner:

- Pod có IPv6 chỉ link-local, không có global/default route.
- CNI hỗ trợ dual-stack Service nhưng egress IPv6 bị policy chặn.
- NAT64/DNS64 trong mạng có thể đổi đường đi qua translator, cần biết kiến trúc thực.
- Cloud egress gateway chỉ có IPv4, trong khi JVM thử AAAA external.
- Proxy có hostname AAAA nhưng proxy listener IPv6 chưa bật.
- Mesh sidecar chỉ capture được protocol/ports nhất định trong implementation.
- DNS trả AAAA có địa chỉ nội bộ không accessible từ namespace đó.

**Không bật IPv6 ở node hoặc đổi CNI** theo một ngoại lệ Java; cần network/platform owner và đánh giá security/route coverage.

## 34. Lỗi IPv4-mapped IPv6 address và bindv6only

Trên dual-stack, IPv4 có thể được biểu diễn ở một số socket paths bằng địa chỉ IPv4-mapped IPv6 như `::ffff:192.0.2.25`. Điều này không biến origin IPv4 thành “dịch vụ IPv6 thực”. Các hệ điều hành cung cấp tùy chọn socket `IPV6_V6ONLY`; Linux còn có cấu hình hệ thống như `net.ipv6.bindv6only` nhưng Java/socket library có thể đặt per-socket option và platform khác nhau.

**Quy tắc vận hành:** đừng thay sysctl của node để sửa một listener Java; đọc socket state, test v4/v6 từ đúng namespace, xem Java flags và framework bind config. Cần đối chiếu các TCP SYN thực trước khi kết luận wildcard `[::]` “bao gồm tất cả”.

## 35. Proxy bypass có thể là yêu cầu bảo mật, không phải tối ưu kết nối

Một tổ chức có thể bắt buộc outbound HTTP(S) qua proxy để kiểm soát đích và ghi log. Khi một Java client direct path timeout nhưng curl qua proxy PASS, hai đường đi có **policy khác nhau**. Gợi ý thay `NO_PROXY` hoặc `http.nonProxyHosts` để bypass proxy có thể phá security boundary.

Phép thử direct chỉ được thực hiện nếu có chấp thuận rõ, endpoint an toàn và không làm lộ token/PII. Thông thường, phép đo đủ để xác nhận vấn đề là:

1. Java runtime/client config dẫn tới DIRECT.
2. Connection attempt thực hướng origin IP:443.
3. Corporate egress policy yêu cầu proxy và có log/route chứng minh direct bị chặn.
4. Khi truy vấn tới **proxy endpoint** (theo test được duyệt) có TCP/TLS path phù hợp.

Sau đó owner chỉnh HTTP client proxy config/secret/auth đúng chuẩn; không mở default egress rộng để cho phép bypass.

## 36. Quy trình tổng hợp 16 bước

1. **Chốt request:** app/Pod/PID, URL, actual failure exception, timestamp, client library/version.
2. **Kiểm tra process đúng:** Java executable/JDK version, Pod network namespace, image/env/config sources.
3. **Xác định client-side vs server-side:** Outbound connect lỗi hay inbound bind/listener lỗi?
4. **Ghi proxy design:** Direct allowed hay mandatory proxy, PAC/OS setting, sidecar/egress gateway.
5. **Đọc effective proxy config:** JVM `-D`, client builder/route planner, env vars, noProxy semantics.
6. **Ghi proxy choice cho URI thật:** `ProxySelector`/client logs + remote socket IP:port.
7. **Nếu server:** đọc listener IP:port, actual Pod IP, targetPort, EndpointSlice và readiness.
8. **Đọc JVM IPv4/IPv6 preferences:** flags lúc startup, address resolver/client strategy.
9. **Chụp DNS candidates:** A/AAAA, search domains, TTL, cache; chú ý proxy remote DNS.
10. **Kiểm tra interfaces/routes theo family:** `ip -4/-6 addr/route`, netns và CNI policy.
11. **Theo dõi actual TCP attempt:** SYN tới proxy/origin, IPv4/IPv6, refused/timeout.
12. **Đối chiếu proxy CONNECT/auth:** proxy 407/403, CONNECT 200, proxy logs và origin response.
13. **Xác minh TLS/HTTP riêng:** SNI/cert/truststore, mTLS/HTTP status, backend request ID.
14. **Làm phép thử có đối chứng:** cùng Pod, cùng user, không đổi policy, record differences.
15. **Viết giả thuyết phản chứng:** câu nào chứng minh/bác bỏ sai proxy, bind, family và alternative causes?
16. **Bàn giao owner và hậu kiểm:** config change qua pipeline, rollback, thử IPv4/IPv6, proxy path, TLS/HTTP và workloads khác.

**Ưu tiên phép thử chỉ đọc, không tự restart ứng dụng** để “xóa cache” hoặc chuyển proxy/bind/IPv4 khi chưa biết chính xác root cause.

## 37. Ma trận giả thuyết → phản chứng

| Giả thuyết | Dự đoán | Bằng chứng có thể bác bỏ |
|---|---|---|
| JVM không dùng required proxy | Java remote socket tới origin, curl tới proxy | Java client chọn proxy đúng và CONNECT hoàn tất |
| `http.nonProxyHosts` exclude host sai | URI hostname match pattern DIRECT | Effective client route đi proxy |
| JVM proxy auth fail | Proxy 407/app exception | Proxy auth success và lỗi do origin |
| HTTPS CONNECT bị policy deny | Proxy 403 CONNECT | CONNECT 200 + TLS handshake tiếp |
| Server bind loopback | `ss` 127.0.0.1:port, Pod IP fail | Socket bind wildcard/Pod IP và inbound SYN tới app |
| Service targetPort sai | targetPort khác listener | Service/EndpointSlice targetPort match |
| IPv6 route thiếu | Java chọn AAAA, v6 route absent, SYN fail | Java kết nối IPv4 hoặc v6 TCP established |
| `preferIPv4Stack` làm v6-only target fail | Java runtime v4-only, origin chỉ AAAA | Client tạo v6 TCP socket thành công |
| DNS cache stale | Java còn remote old IP khi DNS mới | App new connection dùng IP mới |
| Proxy resolves origin DNS | Client remote proxy, proxy logs origin lookup | Java direct origin socket và local resolver |
| RMI/JMX advertised wrong IP | First TCP PASS, callback tới wrong IP | Stub/client thực trỏ reachable address |
| Bind đúng, NetworkPolicy chặn | Listener wildcard, source SYN blocked | Source packet reaches listener and TCP established |
| TLS truststore sai | TCP/CONNECT PASS, SSLHandshakeException | TLS established và app trả HTTP error |
| “curl PASS chứng minh Java OK” | Hai client cùng path/TLS resolver | Khác proxy/client/family nên không tương đương |

Với mỗi giả thuyết, ghi **source IP, remote socket IP, protocol family và thời gian**. Nếu thiếu quan sát này, kết luận phải ghi `chưa xác minh`, không đoán.

## 38. Ca thực hành A — curl qua proxy PASS, JVM đi DIRECT fail

**Triệu chứng:** Trong cùng Pod, `curl https://api.partner.example/health` nhận HTTP 200, nhưng Java `HttpURLConnection` connect timeout.

**Dữ liệu giả định:**

```text
Pod env: HTTPS_PROXY=http://proxy.corp.example:3128
curl remote: 192.0.2.10:3128, CONNECT 200, origin HTTP 200
Java properties: https.proxyHost unset
Java socket remote: 203.0.113.25:443, TCP SYN retries
Egress design: external HTTPS must use corporate proxy
```

**Phân tích:** Hai clients không đi cùng path. Java standard client không nhất thiết áp `HTTPS_PROXY` của curl, nên direct bị policy deny có thể là hành vi đúng.

**Phép thử:** Đọc effective Java client ProxySelector/route, socket 5-tuple, egress firewall logs và proxy policy; không tự mở direct egress. Owner cấu hình proxy cho Java library theo approved design, giữ TLS verification và auth.

## 39. Ca thực hành B — JVM có https.proxyHost nhưng client vẫn đi thẳng

**Triệu chứng:** Startup flags có `-Dhttps.proxyHost=proxy.corp.example`; network trace cho thấy Java nối trực tiếp origin.

**Khả năng:** Client dùng `Proxy.NO_PROXY`/custom route planner, `ProxySelector` riêng, Netty connector khác; hoặc hostname match `http.nonProxyHosts`. `https.proxyHost` có mặt **không bắt buộc mọi client** đi proxy.

**Phép thử:** Xác định HTTP library + instance config, per-request proxy choice, pattern matcher và actual socket. Không gỡ firewall hoặc restart để “áp lại -D” trước khi biết client đã đọc flag.

## 40. Ca thực hành C — nonProxyHosts bỏ qua proxy không chủ ý

**Bối cảnh:** `http.nonProxyHosts=localhost|*.internal.example`, một dịch vụ `api.internal.example` thực phải qua inspection proxy. JVM match direct; egress route tới private address không có.

**Phân tích:** Wildcard hostname trực tiếp làm Java không chọn proxy theo cơ chế client. Nhưng cũng có thể đích được phép direct theo kiến trúc khác; phải xác định owner requirement.

**Phép thử:** Ghi input URI, matching pattern, selected ProxySelector, actual remote socket và security allowlist. Không chuyển sang `NO_PROXY=` trống hoặc ép direct/proxy toàn fleet trong điều tra.

## 41. Ca thực hành D — CONNECT 407 do xác thực proxy

**Dữ liệu:** TCP tới proxy `192.0.2.10:3128` established; HTTPS request nhận `407 Proxy Authentication Required`, không thấy TLS handshake với origin.

**Phân tích:** Fail tại authentication của forward proxy, **trước origin**. Tài khoản/token/proxy auth scheme hoặc identity policy có thể sai; không quy lỗi cho TLS certificate của origin.

**Phép thử:** Proxy access logs theo client/request ID, auth mechanism và approved credentials rotation. Không paste `Proxy-Authorization` header vào log/ticket, không bypass proxy để test khi không được cấp phép.

## 42. Ca thực hành E — CONNECT 200 nhưng TLS fail

**Dữ liệu:** Proxy trả HTTP 200 cho CONNECT, sau đó Java ném `SSLHandshakeException: PKIX path building failed`. `curl` dùng OS CA trust và PASS.

**Phân tích:** TCP/CONNECT thành công; khác biệt có thể là **Java truststore**, certificate chain, TLS interception corporate CA hoặc hostname validation. `curl` và JVM có stores khác nhau.

**Phép thử:** Xác minh peer cert/issuer/SAN, JVM truststore/CA policy, library TLS configuration và SNI. Không dùng trust-all SSLContext hay disable hostname verification.

## 43. Ca thực hành F — Spring Boot bind loopback trong Pod

**Triệu chứng:** `kubectl exec` vào Pod, `curl localhost:8080` PASS; Service `checkout.shop:80` timeout/refused.

**Bằng chứng:**

```text
Spring effective server.address=127.0.0.1
ss -ltnp: 127.0.0.1:8080 LISTEN
Pod IP: 10.42.1.27
Service targetPort: 8080
No intermediate sidecar loopback forwarding intended
```

**Phân tích:** Listener chỉ nhận loopback trong Pod; Service dồn tới Pod IP không thể chạm listener đó. Tuy vậy cần kiểm tra EndpointSlice và packet path để loại service dataplane khác.

**Phép thử:** Read-only bind/Pod addr/Service spec và limited TCP probe. Owner đổi server bind tới approved Pod IP/wildcard qua release pipeline, có review security và rollback.

## 44. Ca thực hành G — Sidecar làm loopback bind trở thành thiết kế đúng

**Bối cảnh:** App chỉ bind `127.0.0.1:8080` nhưng Envoy sidecar cùng Pod nhận inbound trên một listener khác, forward localhost:8080. Service gọi qua proxy thành công.

**Phân tích:** Không phải mọi loopback bind đều sai. Cần so network namespace, sidecar traffic redirect, proxy listener, EndpointSlice và request flow. Đổi app sang `0.0.0.0` có thể tăng exposure không cần thiết.

**Phép thử:** Proxy access logs + app listener/flow; giữ nguyên architecture nếu policy muốn app không nhận trực tiếp từ network.

## 45. Ca thực hành H — Server chỉ lắng nghe IPv6 loopback

**Dữ liệu:** `ss -ltnp` có `[::1]:8080`. Trong Pod, `curl http://[::1]:8080` PASS; `curl http://127.0.0.1:8080` FAIL, gọi Pod IPv4 cũng fail.

**Phân tích:** Đây là bind IPv6 loopback, không phải wildcard. Có thể JVM/framework resolve `localhost` thành `::1` theo mode/config. Kiểm tra `server.address`/SocketAddress/flags trước khi thay. Không cho rằng chỉ vì có IPv6 thì IPv4 sẽ tự map.

## 46. Ca thực hành I — tcp6 wildcard nhưng IPv4 vẫn PASS

**Dữ liệu:** `ss -ltn` hiển thị `tcp6 :::8080`. Một kỹ thuật viên bảo app “chỉ hỗ trợ IPv6”, nhưng probe tới `127.0.0.1:8080` và Pod IPv4:8080 thành công.

**Phân tích:** Socket `[::]` có thể là dual-stack tùy OS/socket option/JDK. Chữ `tcp6` không đủ để kết luận v4 unavailable. Lấy **kết quả probes v4/v6** và socket config làm bằng chứng, không đổi `preferIPv4Stack` khi hệ thống khỏe.

## 47. Ca thực hành J — JVM chọn AAAA, IPv6 route bị thiếu

**Triệu chứng:** Java connect timeout/Network is unreachable tới `[2001:db8:abcd::25]:443`; cùng Pod `curl -4` tới API PASS.

**Bằng chứng:** DNS có A và AAAA; JVM/client log dùng remote IPv6; `ip -6 route get` không có route phù hợp hoặc NetworkPolicy chặn v6; v4 route hoạt động.

**Phân tích:** Family choice/route mismatch. Không coi Java “bug DNS” hay khuyến nghị xóa AAAA toàn miền. Network owner xác nhận v6 support/egress design; app owner kiểm tra client fallback và JVM flags theo change policy.

## 48. Ca thực hành K — curl -6 qua proxy không chứng minh origin IPv6

**Bối cảnh:** `curl -6 https://api.partner.example` PASS, team kết luận IPv6 origin reachable. Nhưng `HTTPS_PROXY` đang bật; curl TCP remote là proxy IPv6 `[2001:db8:feed::10]:3128`, proxy nối origin IPv4.

**Phân tích:** `-6` có thể chỉ ép IPv6 **tới proxy**, không đụng origin IPv6. Cần proxy logs/remote origin IP để chốt đường thứ hai, không suy từ client-side DNS AAAA.

## 49. Ca thực hành L — preferIPv4Stack=true với origin IPv6-only

**Dữ liệu:** Hostname chỉ có AAAA/endpoint v6, JVM khởi động với `java.net.preferIPv4Stack=true`; Java standard socket path không kết nối được. Một native CLI v6 trên cùng host PASS.

**Phân tích:** Cờ có thể giới hạn khả năng sử dụng IPv6 của JVM, trong khi OS vẫn có IPv6. Trước khi bỏ flag, xác minh app/network/library có thực hỗ trợ IPv6, những dependencies IPv4 và phạm vi thay đổi.

## 50. Ca thực hành M — DNS đổi IP, Java connection pool vẫn giữ đích cũ

**Dữ liệu:** `dig` trả A mới `203.0.113.26`; Java app vẫn có established socket tới `203.0.113.25`, lỗi khi backend cũ ngừng nhận requests.

**Phân tích:** Có thể là connection pool reuse, InetAddress cache TTL, custom resolver hoặc application giữ IP cũ. Test DNS mới bằng shell không chứng minh JVM vẫn nhận IP cũ ở mọi requests.

**Phép thử:** Lấy remote socket/IP, pool connection lifetime/idle metrics và app resolver config, đối chiếu DNS TTL. Không rollout restart hàng loạt trước khi owner biết rủi ro.

## 51. Ca thực hành N — management health PASS nhưng main listener lỗi

**Bối cảnh:** Actuator chạy `127.0.0.1:9090` trả 200; ứng dụng REST main port `8080` không xuất hiện trong `ss -ltnp` do initialization failure.

**Phân tích:** “health PASS” chỉ áp cho endpoint khác. Phải đọc effective main server config, startup/error logs, listen sockets và Kubernetes probe kind/port. Không thay network policy chỉ vì health dashboard xanh.

## 52. Ca thực hành O — Pod IP bind sai sau đổi mạng

**Dữ liệu:** Java server cố bind `10.42.1.27:8080` nhưng Pod mới có IP `10.42.2.31`; startup ném `BindException: Cannot assign requested address`.

**Phân tích:** App hardcode IP không tồn tại trong netns hiện tại. Đây là lỗi **local bind**, không phải DNS/peering. Giải pháp cần owner cho phép bind wildcard/hostname phù hợp architecture hoặc inject IP Pod có kiểm soát, không sửa iptables bừa.

## 53. Ca thực hành P — cổng 8080 đã bị tiến trình khác chiếm

**Dữ liệu:** JVM khởi động listener `0.0.0.0:8080` và ném `BindException: Address already in use`. `ss -ltnp` cho thấy PID/sidecar hoặc app process cũ đã listen cùng socket.

**Phân tích:** Port collision trong namespace, không phải lỗi IPv4 route. Cần xác minh ownership/container lifecycle, reuse semantics và deployed config. Không `kill -9` process production chỉ để “giải phóng cổng” khi chưa được owner duyệt.

## 54. Ca thực hành Q — Java client dùng proxy nhưng NoProxy matcher lệch

**Bối cảnh:** Vùng internal dùng `NO_PROXY=.svc.cluster.local,10.0.0.0/8` cho curl; Java client đọc `http.nonProxyHosts=*.svc.cluster.local` nhưng request tới IP literal `10.40.8.15` qua proxy.

**Phân tích:** Pattern host không phải CIDR và hostname vs IP literal khác nhau; một framework custom matcher có thể có quy tắc riêng. Kiểm tra URI host được truyền, rule thực, proxy selected và security intent. Không sao chép danh sách NO_PROXY vào JVM rồi cho rằng tương đương.

## 55. Ca thực hành R — Java socket bind đúng nhưng NetworkPolicy chặn inbound

**Dữ liệu:** JVM listen `0.0.0.0:8080`, EndpointSlice ready trỏ đúng Pod IP, nhưng caller Pod thuộc namespace khác SYN timeout; policy mặc định deny ingress chỉ cho một nhóm labels.

**Phân tích:** Bind đã phù hợp, nhưng Kubernetes NetworkPolicy/CNI là ranh giới lỗi. Cần xem labels thật của source/dest, policy selectors, namespace, port, direction, flow logs. Chỉ owner điều chỉnh allow rule có phạm vi, không mở all namespaces/ports.

## 56. Bài tập tự kiểm tra có đáp án

### Bài 1 — HTTPS_PROXY tồn tại: Java chắc chắn dùng proxy?

**Đáp án:** Không. Các Java networking APIs và HTTP libraries không có một quy tắc chung tự dùng `HTTPS_PROXY` như curl. Cần xác định client library, JVM properties, ProxySelector/client proxy config và actual remote socket.

### Bài 2 — `https.proxyHost` được set nhưng Java vẫn đi direct, kiểm tra gì?

**Đáp án:** Per-client proxy override, custom route planner, `http.nonProxyHosts`, ProxySelector đang dùng và request URI host. Một `-D` không buộc mọi thư viện tuân theo.

### Bài 3 — `http.nonProxyHosts` viết giống `NO_PROXY` được không?

**Đáp án:** Không mặc định. Java commonly dùng patterns ngăn bằng `|`; NO_PROXY thường dùng dấu phẩy và semantics CIDR/dấu chấm/ports khác theo công cụ. Phải test chính client và exact hostname.

### Bài 4 — `http.nonProxyHosts=10.0.0.0/8` có bảo đảm bypass proxy cho 10.20.4.25?

**Đáp án:** Không. `http.nonProxyHosts` là host patterns, không phải CIDR parser portable. Phải đọc effective selector, exact URI và network policy; không mở/bypass proxy tùy tiện.

### Bài 5 — CONNECT 200 nghĩa origin trả HTTP 200?

**Đáp án:** Không. CONNECT 200 là proxy đồng ý tunnel tới origin, TLS handshake và origin HTTP request/response xảy ra sau đó. Hai status phải phân biệt bằng proxy/HTTP logs.

### Bài 6 — HTTP 407 khác origin 401 như thế nào?

**Đáp án:** 407 thường là proxy authentication challenge. 401 thường là HTTP authorization/authentication từ origin (hoặc upstream gateway). Xác định stage/host tạo status và request ID, không đổi app token để chữa proxy credentials thiếu.

### Bài 7 — curl HTTPS PASS chứng minh JVM truststore đúng không?

**Đáp án:** Không. curl có thể dùng OS CA store, Java dùng JSSE truststore/client config riêng, và hai tools có thể qua proxy khác. Cần xác minh TLS peer cert/SNI/CA và client route.

### Bài 8 — Bind `127.0.0.1:8080` có nhận request qua Pod IP không?

**Đáp án:** Không theo socket delivery thông thường. Loopback chỉ nhận trong cùng netns. Có thể có sidecar proxy chủ đích nhận bên ngoài rồi forward localhost; cần vẽ path trước khi đổi bind.

### Bài 9 — Bind `0.0.0.0:8080` đồng nghĩa public Internet truy cập được?

**Đáp án:** Không. Wildcard là các IPv4 local addresses mà socket có thể nhận; còn cloud SG, firewall, NetworkPolicy, Service/Ingress, routes và authn/TLS.

### Bài 10 — Bind `[::]:8080` có chắc hỗ trợ IPv4?

**Đáp án:** Không. Tùy JVM, OS socket options/IPV6_V6ONLY. `ss tcp6` không đủ; test riêng IPv4 và IPv6 trên đúng namespace.

### Bài 11 — `BindException: Address already in use` khác `Cannot assign requested address`?

**Đáp án:** Already in use gợi ý collision socket local address/port; Cannot assign requested address gợi ý bind IP không có trên interface/netns hoặc ràng buộc source-address. Kiểm tra `ss -ltnp` và `ip addr`.

### Bài 12 — Spring Boot health localhost PASS nhưng Service FAIL: kết luận gì?

**Đáp án:** Chưa đủ. Health có thể chạy management port khác hoặc `exec` probe; cần kiểm tra listener main port, effective server.address/port, Pod IP, Service targetPort, EndpointSlice và CNI policy.

### Bài 13 — Deployment YAML khai báo server.address đúng có chứng minh Pod đang nghe đúng?

**Đáp án:** Không. Active profile/env/config overrides, Pod revision khác, bind lỗi hoặc app chưa start. Phải xem process config **hiệu lực** và OS LISTEN socket.

### Bài 14 — `java.net.preferIPv4Stack=true` có thay route IPv6 của Linux không?

**Đáp án:** Không. Nó ảnh hưởng Java socket stack theo JVM/runtime path, không đổi kernel IPv6 routing hoặc DNS. Tác động rộng tới app dependencies; không bật/tắt khi chưa kiểm chứng.

### Bài 15 — `java.net.preferIPv6Addresses=true` có đảm bảo Java dùng IPv6 không?

**Đáp án:** Không. Cờ ảnh hưởng ưu tiên address candidates, còn DNS AAAA, network route, firewall, library fallback/proxy và actual remote socket quyết định kết quả.

### Bài 16 — DNS trả A và AAAA: kiểm tra IPv6 lỗi ở đâu?

**Đáp án:** Đọc exact JVM client attempt/selected IP, `ip -6 addr/route get`, CNI/firewall, v6 SYN/SYN-ACK và server v6 listener. Nếu qua proxy, xác định IPv6 dùng ở client→proxy hay proxy→origin.

### Bài 17 — curl -6 PASS qua proxy chứng minh origin AAAA healthy không?

**Đáp án:** Không. curl có thể chỉ kết nối IPv6 tới proxy, còn proxy resolve và kết nối origin bằng IPv4. Cần proxy logs/target connection để xác nhận origin family.

### Bài 18 — `InetAddress.getAllByName` hiển thị AAAA đầu tiên, chứng minh HTTP socket v6 không?

**Đáp án:** Không. Có thể library chọn address khác, fallback, connection reuse hoặc proxy-side DNS. Cần actual remote IP và attempt trace.

### Bài 19 — DNS record mới, Java còn dùng IP cũ: các khả năng?

**Đáp án:** InetAddress positive cache, custom resolver cache, connection pool reuse, hardcoded address hoặc log/socket cũ. Kiểm tra TTL, client version/pool, remote socket và thời điểm trước khi restart.

### Bài 20 — Vì sao `-Dnetworkaddress.cache.ttl=0` có thể không làm đúng kỳ vọng?

**Đáp án:** `networkaddress.cache.ttl` là Java security property chứ không mặc định như system property `-D` thông thường; runtime/version và custom resolver còn khác. Không chỉnh TTL fleet chỉ vì một DNS mismatch.

### Bài 21 — Một Java socket connected tới 192.0.2.10:3128, lỗi origin:443 nói lên điều gì?

**Đáp án:** Socket client đang kết nối tới proxy. Phải xem CONNECT/proxy upstream connection và logs; không suy JVM đã direct-connect origin.

### Bài 22 — Proxy auth 407 và TLS certificate mismatch sửa chung được không?

**Đáp án:** Không. 407 là bước proxy auth; TLS mismatch sau CONNECT liên quan peer cert/SNI/trust (có thể TLS interception). Định vị stage trước khi đề xuất thay đổi.

### Bài 23 — `jcmd VM.system_properties` có nên gửi nguyên lên ticket?

**Đáp án:** Không. Có thể chứa passwords/tokens/proxy credentials/internal topology. Chỉ truy xuất theo RBAC và trích/redact trường cần thiết tại nguồn, tránh log command lines chứa secrets.

### Bài 24 — NetworkPolicy deny nhưng server bind wildcard: đó có phải lỗi Java?

**Đáp án:** Chưa. Nếu listener hoạt động và packet bị CNI/NetworkPolicy chặn, cần xác minh source/dest labels/policy/flow logs. Không đổi bind để vượt firewall.

### Bài 25 — Khi nào đủ chứng cứ nói nguyên nhân là proxy/bind/address-family của JVM?

**Đáp án:** Khi xác định đúng process/library/namespace, intent bảo mật, effective settings, actual remote/local socket và A/AAAA; có bằng chứng TCP/proxy/Service path tương ứng, giải thích được lỗi/timing và loại các khả năng route/firewall/TLS/HTTP khác hợp lý. Sau thay đổi được owner duyệt, phải đo lại end-to-end và regression cả IPv4/IPv6, direct/proxy, client/server flow.

## 57. Mẫu biên bản điều tra lỗi mạng phía Java

```text
Incident: Java checkout HTTPS failure while curl in same Pod succeeds
Window: 2026-12-08T10:40:00+07:00 -> 11:00:00+07:00
Environment:
  Cluster/context=staging-01, namespace=shop
  Pod UID/name=checkout-7d9, node=node-a, container=app
  Java vendor/version=observed process version
  PID and actual runtime network namespace recorded
Request:
  URL=https://api.partner.example/health
  HTTP client=JDK HttpURLConnection (example; verify actual dependency)
  Timestamp/request ID and root exception recorded
  DNS server, A/AAAA, TTL and cache/source info:
Required network design:
  Outbound HTTPS via proxy.corp.example:3128
  Direct Internet egress disallowed by policy
  Security owner has confirmed intended path
JVM/client evidence:
  Runtime https.proxyHost/port and nonProxyHosts:
  Client route planner/ProxySelector decision:
  java.net.useSystemProxies / preferIPv4Stack / preferIPv6Addresses:
  Proxy credentials intentionally excluded from report
Other client evidence:
  curl used HTTPS_PROXY, remote=192.0.2.10:3128
  CONNECT result and TLS/HTTP result:
Application socket:
  Local IP:ephemeral port:
  Actual remote IP:port:
  Address family: IPv4 or IPv6
  Connection stage: DNS/connect/CONNECT/TLS/HTTP
Server listener (if inbound incident):
  Effective server.address/port:
  ss LISTEN local address:
  Pod IP, Service port/targetPort, EndpointSlice ready:
Network:
  IPv4 route/ACL, IPv6 route/ACL, NetworkPolicy/CNI:
  Proxy logs, bounded SYN/SYN-ACK/response evidence:
Assessment:
  Observed:
  Strongest hypothesis:
  Falsifying observation and alternative causes:
  Unverified / evidence gaps:
Safety:
  No proxy bypass, TLS disable, forced JVM family change,
  app restart or firewall expansion during diagnosis
Owner/change:
  Application / network / security / platform owner
  Approved change, rollback and post-change test:
Post-change:
  Verify Java app (not only curl) from same workload context
  Verify proxy authentication and CONNECT or approved direct path
  Verify local bind, Service endpoint and IPv4/IPv6 when applicable
  Verify TLS certificate/SNI and full HTTP response/request ID
  Regression test for internal and external services
```

**Mẫu chỉ dùng giảng dạy.** Không điền `client uses DIRECT` từ việc thấy `https.proxyHost` chưa set nếu library custom proxy đang hoạt động; không ghi `IPv6 failed` chỉ vì DNS có AAAA. Nêu rõ chính xác phép đo đã quan sát, thời gian và ranh giới. Nếu thiếu quyền đọc live JVM properties hoặc proxy logs, báo **chưa xác minh**, không tự điền PASS.

### 57.1. Mẫu câu kết luận có phạm vi

> “Trong Pod checkout, HTTP client đã được xác nhận tạo TCP SYN trực tiếp đến origin IPv4 thay vì proxy bắt buộc. Cùng thời điểm, curl dùng HTTPS_PROXY và nhận CONNECT 200, origin HTTP 200. Egress firewall log cho thấy direct origin TCP/443 bị policy deny. Dữ liệu ủng hộ lỗi chọn proxy trong client Java, không phải lỗi DNS origin hay backend listener. Chưa thay đổi cấu hình production; app owner sẽ kiểm tra client route planner và áp cấu hình proxy được security phê duyệt rồi xác minh TLS/HTTP hậu thay đổi.”

Câu kết luận cho biết **ai đã đo cái gì**, giải thích khác biệt hai đường đi và không ngụ ý sửa an ninh mạng bằng bypass.

## 58. Checklist trước khi kết luận và bàn giao

- [ ] Xác minh đúng JVM process, vendor/version, HTTP library, container/Pod UID và network namespace.
- [ ] Ghi request URL, scheme/hostname/port, timestamp và root exception, không chỉ status dashboard.
- [ ] Phân biệt outbound Java HTTP client với inbound Java server bind.
- [ ] Biết design yêu cầu direct, HTTP proxy, SOCKS, PAC/OS proxy hay transparent egress mesh.
- [ ] Đọc `http.proxyHost`/`https.proxyHost`/ports, `http.nonProxyHosts` và `java.net.useSystemProxies` theo quyền.
- [ ] Không đánh đồng `HTTPS_PROXY/NO_PROXY` của curl với JVM system properties.
- [ ] Đã xác minh default ProxySelector và **client instance/proxy route planner** thực, không suy từ một cờ.
- [ ] Kiểm tra URI host match nonProxy pattern; không dùng CIDR/regex như cú pháp portable.
- [ ] Nếu có proxy, đã ghi client→proxy IP:port và tách proxy→origin leg.
- [ ] Phân biệt proxy 407/CONNECT 403/CONNECT 200, TLS fail và origin HTTP status.
- [ ] Không chia sẻ raw env, JVM property dumps, proxy credentials, TLS secrets hoặc HTTP auth headers.
- [ ] Với server, đã đọc listen `127.0.0.1/0.0.0.0/[::1]/[::]` và port ở đúng namespace.
- [ ] Không coi một `ss tcp6` dòng là bằng chứng chỉ IPv6; đã test IPv4/IPv6 riêng.
- [ ] Xem Spring/Tomcat/Netty effective bind config, override precedence, management port.
- [ ] Với container/Kubernetes, đã đối chiếu Pod IP, Service targetPort, EndpointSlice, readiness và sidecar path.
- [ ] Không tự đổi loopback bind nếu app được thiết kế để sidecar forward localhost.
- [ ] Xem `BindException` là local bind lỗi; phân biệt port occupied và local IP không tồn tại.
- [ ] Ghi A/AAAA, JVM address-family preference flags, custom DNS resolver và cache semantics.
- [ ] Đã xác minh remote socket thực chọn IPv4 hay IPv6; không suy từ thứ tự DNS candidates.
- [ ] Xem DNS TTL và connection pool reuse trước khi gọi lỗi cached stale IP.
- [ ] Với `curl -4/-6`, đã xác định family của **proxy** hay của origin thực.
- [ ] Kiểm tra routes/ACL/NetworkPolicy theo cả IPv4/IPv6 và đúng source interface.
- [ ] Có bounded SYN/SYN-ACK/RST hoặc app/proxy logs khi cần xác định ranh giới mất gói.
- [ ] Đã tách DNS/connect/proxy auth/TLS/HTTP theo stacktrace/trace/log.
- [ ] Không đánh giá một debug Pod/CLI bằng JVM production khi khác config, identity, resolver hoặc namespace.
- [ ] Không bypass proxy/egress controls, không tắt TLS verification, không ép JVM IPv4/IPv6 hoặc restart khi thiếu approval.
- [ ] Báo cáo phân biệt evidence, hypothesis, alternative causes và phép thử phản chứng.
- [ ] Chỉ owner được phép sửa client config/bind/Java flags, có change plan và rollback.
- [ ] Hậu kiểm từ **Java client thật**, đúng proxy/local bind/IPv4-vs-IPv6 và full TLS/HTTP.
- [ ] Regression test các destinations nội bộ/ngoài mạng, Service endpoints và security policy.

**Kết luận:** Đối với ứng dụng Java, “DNS đúng” và “curl truy cập được” chưa chứng minh **JVM dùng cùng proxy, bind cùng interface hoặc chọn cùng họ địa chỉ IP**. Một yêu cầu có thể bị thay đổi đường đi ở ProxySelector/framework HTTP client, proxy CONNECT, DNS cache, IPv4/IPv6 address selection, OS routing, server bind hoặc sidecar/CNI. Chẩn đoán phải chốt chính xác **JVM process + client library + URI + proxy decision + local/remote socket + network namespace + thời điểm**, sau đó đối chiếu TCP, TLS và HTTP. Khi biết gói đi qua ranh giới nào và phép thử nào bác bỏ từng giả thuyết, chúng ta mới có thể sửa đúng cấu hình được phê duyệt mà không phải đổi JVM flags, mở firewall hoặc bỏ proxy theo phỏng đoán. Đó là phương pháp của module `NETWORK_TROUBLESHOOTING`.





