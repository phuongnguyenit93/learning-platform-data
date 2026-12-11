# Kiểm tra địa chỉ IP đích, DNS rebinding và mạng nội bộ

## 1. Bài toán: một URL bên ngoài có thể khiến HTTP client gọi vào mạng nội bộ

Giả sử ứng dụng Java cung cấp tính năng lấy ảnh đại diện, kiểm tra webhook, tải bản báo cáo theo URL hoặc xem trước tài liệu. Người dùng hoặc một hệ thống bên ngoài cung cấp địa chỉ:

```json
{
  "sourceUrl": "https://cdn.partner.example.invalid/assets/logo.png"
}
```

Ứng dụng đưa giá trị này vào `WebClient.get().uri(sourceUrl)`, rồi tải response. Nếu URL đích có thể được đối tượng không tin cậy điều khiển, ứng dụng có nguy cơ **Server-Side Request Forgery (SSRF)**: thay vì gọi đối tác hợp lệ, HTTP client có thể trở thành cầu nối tới loopback, mạng RFC1918, cloud instance metadata, admin endpoints hoặc những dịch vụ nội bộ mà người gửi yêu cầu không thể truy cập trực tiếp.

Một phiên bản tinh vi hơn là **DNS rebinding**. Tại thời điểm ứng dụng kiểm tra, hostname phân giải thành địa chỉ công khai; tại thời điểm HTTP library tự phân giải để thiết lập socket, hostname đó lại trả địa chỉ private/loopback. Vì kiểm tra **không ràng buộc tới socket thực tế**, một URL tưởng được cho phép có thể dẫn tới vùng mạng phải bị từ chối.

Bài thuộc chương **Bảo mật đầu ra** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi module: thiết kế HTTP client tin cậy từ URI, header, phương thức và response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Bài này tập trung vào **kiểm tra địa chỉ IP đích, DNS rebinding và các mạng nội bộ** khi thực hiện outbound HTTP request.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng threat model cho outbound HTTP destinations và phân biệt hostname, DNS answer, remote socket address và HTTP origin.
2. Chọn positive allowlist theo **scheme + host + port + destination range** thay vì chỉ regex URL hoặc denylist vài hostname.
3. Phân loại IPv4, IPv6, link-local, loopback, private, shared/special-use, IPv4-mapped, NAT64/transition và cloud metadata endpoints.
4. Giải thích DNS rebinding, redirect chaining và **time-of-check/time-of-use (TOCTOU)**.
5. Gắn kiểm tra vào **đường kết nối thực tế**, không chỉ kiểm tra `InetAddress.getAllByName` rồi giao hostname cho một thư viện khác tự resolve.
6. Xây dựng adapter an toàn với Apache HttpClient 5/Spring RestClient; biết hạn chế của JDK HttpClient, WebClient/Reactor Netty và proxy.
7. Kết hợp chính sách application với egress proxy/firewall, TLS verification, quota và bảo vệ secret.
8. Thiết kế kiểm thử chống hồi quy sử dụng DNS resolver giả, redirect server và network egress fixtures.

**Phạm vi công nghệ:** Java 17, Spring Framework 6.x/Spring Boot 3.x, Apache HttpClient 5.5+, Reactor Netty 1.x và các bản tương thích. Tài liệu tham khảo chính: OWASP SSRF Prevention Cheat Sheet, IANA Special-Purpose Address Registries, Java `InetAddress` và Apache `DnsResolver`. Các IP/hostname minh họa không được dùng làm đích tấn công hoặc kiểm thử lên hạ tầng không thuộc quyền kiểm soát của bạn.

## 2. SSRF là một sai lệch trust boundary, không chỉ là URL sai

Một HTTP client có thể có **năng lực mạng lớn hơn caller**:

- API public phía trước không được gọi cloud metadata, nhưng process chạy trên VM có thể.
- Người dùng SaaS không thể truy cập database/admin HTTP dashboard bên trong VPC, nhưng backend có thể.
- Webhook verification service có proxy credentials hoặc mTLS client identity.
- Document preview worker chạy trong mạng có nhiều DNS names nội bộ và outbound routes.
- HTTP client có `Authorization`, cookies, API keys hoặc cert mTLS vốn chỉ dành cho một upstream.

Nếu upstream URL chịu ảnh hưởng bởi dữ liệu bên ngoài, caller có thể khiến backend:

- Gửi requests tới target trái chính sách.
- Đọc và **chuyển tiếp dữ liệu phản hồi** từ mạng nội bộ.
- Gửi headers/credentials nhạy cảm tới origin không tin cậy.
- Gây tải/side effects lên internal HTTP services.
- Dò xét trạng thái dịch vụ qua thời gian/status/error mặc dù response body không được trả nguyên vẹn.

Bởi vậy, SSRF prevention không thể dừng ở việc “không trả response cho người dùng”; chỉ **kết nối tới target không được phép** đã có thể gây tác dụng phụ hoặc tiết lộ metadata qua side channel.

### 2.1. Nguồn dữ liệu có thể điều khiển URL gián tiếp

| Điểm vào | Dữ liệu ảnh hưởng tới outbound request | Rủi ro |
|---|---|---|
| `POST /image-preview` | URL người dùng nộp | Fetch bất kỳ host |
| Webhook URL trong hồ sơ đối tác | Destination được cấu hình từ UI | Gọi vào mạng nội bộ |
| Document/PDF/HTML renderer | `img src`, CSS import, redirect | Fetch subresources ngoài ý định |
| RSS/feed importer | Feed URL và enclosure links | Chuyển hướng sang host khác |
| OAuth/OIDC discovery | Issuer/metadata URL từ tenant | Gọi token/jwks endpoints sai trust domain |
| URL được chứa trong API response | Redirect, `nextPageUrl`, link relation | SSRF cấp hai |
| File downloader | Source URL và redirect chain | Đọc metadata/internal URLs |
| Admin “test connection” | Host/port do user nhập | Dò mạng nội bộ nếu không có policy |

Đừng chỉ kiểm tra input HTTP body ban đầu. Mọi URL được lấy từ **response của bên thứ ba**, file config do tenant sửa, CSV, XML, HTML hoặc redirect cũng phải được coi là **untrusted** trừ khi có trust contract rõ.

## 3. Mô hình phòng thủ nhiều lớp

Một hệ thống outbound an toàn không dựa vào một regex duy nhất:

```mermaid
flowchart TD
    A["User input / external link"] --> B["Parse URI nghiêm ngặt"]
    B --> C{"Scheme, host, port, userinfo, syntax hợp lệ?"}
    C -->|"Không"| X["Deny + audit"]
    C -->|"Có"| D["Exact hostname / endpoint allowlist"]
    D -->|"Không"| X
    D -->|"Có"| E["DNS resolve A + AAAA qua đường thực thi"]
    E --> F{"Mọi IP candidate được phép?"}
    F -->|"Không"| X
    F -->|"Có"| G["Bind connect tới IP đã xác minh"]
    G --> H["Network egress firewall / gateway"]
    H --> I{"Đích thực tế được phép?"}
    I -->|"Không"| X
    I -->|"Có"| J["TLS verification, HTTP request"]
    J --> K{"3xx redirect?"}
    K -->|"Có"| L["Deny mặc định hoặc validate lại toàn chain"]
    L --> B
    K -->|"Không"| M["Bounded response / safe result"]
```

Trên thực tế, thứ tự DNS/redirect có thể do transport library triển khai; phải bảo đảm **các kiểm tra diễn ra đúng ở đường kết nối**, kể cả pool reuse, proxy và mọi retry.

| Lớp | Chính sách | Vì sao cần |
|---|---|---|
| **Business/API** | Dùng ID hoặc partner enum thay URL tùy ý | Giảm biên độ attacker control |
| **URI parser** | Chỉ HTTPS, host hợp lệ, port giới hạn | Loại schemes/authority không cho phép |
| **Host allowlist** | Hostname đúng từ config đáng tin | Chống domain tùy ý |
| **DNS/IP validation** | Kiểm mọi địa chỉ candidate và địa chỉ connect | Chống private/special-use + rebinding |
| **Redirect policy** | Tắt auto redirects hoặc validate từng hop | Không cho phép đổi trust boundary |
| **TLS** | Verify hostname/CA, đúng SNI | Không “pin IP” bằng cách tắt xác thực server |
| **Proxy/egress** | Central egress policy, firewall deny-by-default | Bảo vệ cả library và code path bỏ qua validator |
| **HTTP semantics** | Header allowlist, response size/time limits | Giảm credential leak, exfiltration và resource abuse |
| **Observability** | Block reason, actual connected IP, audit | Chẩn đoán và ngăn hồi quy |

**Ưu tiên mạnh nhất:** nếu chỉ gọi vài đối tác biết trước, **không nhận URL tùy ý**; chọn một RestClient/WebClient riêng với base URL và transport do server cấu hình.

## 4. Kiểm tra hostname và IP là hai phép kiểm khác nhau

**Hostname allowlist** trả lời “đây có phải một đối tác/nguồn đã được phê duyệt?”. **IP/network policy** trả lời “socket sẽ đi tới vùng mạng nào?”. Một hostname hợp lệ có thể trả IP không hợp lệ; một IP công khai hợp lệ không chứng minh hostname thuộc đối tác.

Ví dụ:

```text
Business allowlist:
  media.partner.example.invalid : 443

DNS answer #1:
  media.partner.example.invalid -> public address A (cho phép)

DNS answer #2:
  media.partner.example.invalid -> 10.0.0.5 (từ chối)
```

**Không** chỉ kiểm tra một DNS answer rồi bỏ qua tất cả các A/AAAA records còn lại. HTTP client có thể chọn địa chỉ khác khi Happy Eyeballs, fallback, retry hoặc DNS cache thay đổi.

### 4.1. Những quy tắc allowlist nên có

- So sánh hostname ASCII đã canonicalize theo **exact equality** khi có thể.
- Nếu dùng wildcard, phải ràng buộc theo label boundary và chủ sở hữu domain; `endsWith("example.com")` là không đủ.
- Kiểm tra `scheme=https` và `port=443` hoặc một tập ports thực sự được phê duyệt.
- Xử lý trailing dot của FQDN nhất quán; không cho phép parser và resolver hiểu khác nhau.
- Không cho phép userinfo (`user:pass@host`), fragment hoặc authority bất thường.
- Không cho phép domain mà tenant/attacker tự quản lý masquerade thành trusted partner bằng CNAME khi chỉ kiểm tra text host; validate IP vẫn bắt buộc.
- Không dùng reverse DNS/PTR để quyết định host đã được tin: PTR do chủ IP kiểm soát, có thể không bảo đảm forward-confirmation hay quyền sở hữu domain.
- Khi business có danh sách service IDs, map ID → server-configured URL; đừng chuyển nguyên user URL.

### 4.2. “Địa chỉ IP public” cũng không phải một danh tính được phép

Một địa chỉ public vẫn có thể thuộc host tấn công hoặc internal service exposed ngoài ý muốn. Kiểm tra public ranges là **bộ lọc loại trừ mạng đặc biệt**, không thay positive host/partner allowlist và quyền ở application.

## 5. Những dải IPv4 cần nhận diện

Một chính sách **public-internet-only** cần từ chối không chỉ RFC1918 mà nhiều special-purpose ranges khác. Bảng sau là những nhóm điển hình, **không phải danh sách đầy đủ**. IANA registry được cập nhật theo thời gian và có các ngoại lệ/định nghĩa `Globally Reachable` theo từng prefix; hệ thống nên dùng thư viện/policy được bảo trì.

| IPv4 prefix | Loại | Chính sách mặc định khi chỉ cho public Internet |
|---|---|---|
| `0.0.0.0/8` và `0.0.0.0/32` | “This network” / unspecified | Deny |
| `10.0.0.0/8` | RFC1918 private | Deny |
| `172.16.0.0/12` | RFC1918 private | Deny |
| `192.168.0.0/16` | RFC1918 private | Deny |
| `127.0.0.0/8` | Loopback | Deny |
| `169.254.0.0/16` | Link-local, nhiều cloud services | Deny |
| `100.64.0.0/10` | Shared address space / CGNAT | Deny |
| `198.18.0.0/15` | Benchmarking | Deny |
| `192.0.2.0/24` | TEST-NET-1 documentation | Deny |
| `198.51.100.0/24` | TEST-NET-2 documentation | Deny |
| `203.0.113.0/24` | TEST-NET-3 documentation | Deny |
| `224.0.0.0/4` | Multicast | Deny |
| `240.0.0.0/4` | Reserved/limited use | Deny |
| `255.255.255.255/32` | Limited broadcast | Deny |
| `192.0.0.0/24` và các carve-outs | IANA protocol assignments/special use | Theo registry, deny-by-default trong security policy |
| Các special-use prefixes mới | IANA cập nhật | Duy trì policy, không cố định bảng cũ |

**Không suy toàn bộ public IPv4 bằng `!isSiteLocalAddress()`.** Java `InetAddress.isSiteLocalAddress()` không tương đương danh sách tất cả các dải không được phép truy cập từ một SSRF-sensitive endpoint. Ví dụ `100.64/10` hoặc `198.18/15` không phải RFC1918 nhưng vẫn cần deny theo internet-only policy.

### 5.1. Cloud metadata là mục tiêu cần chặn theo lớp mạng

Một ví dụ cụ thể trong AWS EC2 là Instance Metadata Service tại `169.254.169.254`; trong môi trường hỗ trợ IPv6, còn có `fd00:ec2::254`. Địa chỉ IPv4 thuộc link-local; IPv6 thuộc unique-local. Chặn cả **dải mạng tương ứng và endpoint metadata được nhận diện**, không chỉ một URL path.

IMDSv2 yêu cầu session token giúp giảm một số rủi ro, nhưng **không phải lý do** để cho công việc fetch URL tùy ý truy cập metadata. Egress network policies, workload credentials least privilege và cấu hình IMDS là các lớp phòng thủ cần thiết.

## 6. IPv6: không thể chỉ lọc IPv4

| IPv6 prefix | Nhóm | Internet-only policy |
|---|---|---|
| `::1/128` | Loopback | Deny |
| `::/128` | Unspecified | Deny |
| `fc00::/7` | Unique-local | Deny |
| `fe80::/10` | Link-local | Deny |
| `ff00::/8` | Multicast | Deny |
| `2001:db8::/32` | Documentation | Deny |
| `3fff::/20` | Documentation (RFC 9637) | Deny |
| `::ffff:0:0/96` | IPv4-mapped | Chuẩn hóa IPv4 bên trong rồi áp IPv4 policy |
| `64:ff9b::/96` | Well-known NAT64 translation | Cần policy của mạng và IPv4 embedded, không đơn giản allow |
| `2002::/16` | 6to4/transition | Kiểm soát theo policy; không tự coi mọi mapped IP là public |
| Các IPv6 special-purpose ranges khác | IANA registry | Theo registry và mạng thực tế |

**`Inet6Address.isSiteLocalAddress()` không phải phép kiểm hoàn chỉnh cho `fc00::/7`**; không dựa vào riêng nhóm helper `InetAddress.isAnyLocalAddress()`, `isLoopbackAddress()`, `isLinkLocalAddress()`, `isSiteLocalAddress()` và `isMulticastAddress()` để khẳng định một IP được phép.

Một IPv6 global-looking address có thể vẫn được route về hạ tầng nội bộ qua VPN/overlay, hoặc thuộc special-purpose registry. Cần xác định network policy phù hợp thay vì hardcode giả định “IPv6 có ':' thì public”.

### 6.1. IPv4-mapped và translation

`::ffff:127.0.0.1` biểu diễn một IPv4 loopback ở dạng mapped. Tùy parser/OS/JDK, nó có thể được chuẩn hóa thành IPv4 `127.0.0.1` hoặc giữ dạng 16-byte. Mã security phải đảm bảo **kết quả policy tương đương**.

Với NAT64 (có thể dùng prefix được mạng tùy biến, không chỉ well-known prefix), IPv6 có thể đại diện/định tuyến tới IPv4. Không thể đảm bảo bảo vệ IPv4 private networks chỉ bằng lọc `64:ff9b::/96`; cần policies và egress enforcement hiểu cấu hình NAT64 của môi trường.

### 6.2. Scope ID và zone identifiers

IPv6 link-local thường cần zone/scope identifiers (`%eth0` hoặc dạng escaped trong URI). Với một public-internet-only fetch service, không cần chấp nhận zone IDs trong user URL: từ chối vì không có lý do nghiệp vụ hợp lệ.

Không viết logic cắt chuỗi tại ký tự `%` rồi coi phần còn lại là hostname hoặc IP. Parser URI, percent-encoding và IP literal syntax có semantics cụ thể; dùng thư viện tin cậy và test.

## 7. IP literal có nhiều dạng biểu diễn

Không so sánh user URL/IP bằng chuỗi thô. Một số URL parsers/libraries có thể hiểu numeric host notation hoặc percent-encoding khác với validator được viết bằng regex.

| Nhóm đầu vào | Rủi ro nếu chỉ kiểm tra chuỗi | Hướng xử lý |
|---|---|---|
| IPv4 dotted decimal | Kiểm tra prefix text không chắc đúng CIDR | Parse 4 bytes và kiểm tra network |
| Dạng số, octal/hex/mixed | Các parsers khác nhau chấp nhận khác nhau | Từ chối noncanonical IP literal, không tự “đoán” |
| IPv6 rút gọn/nhiều cách viết | So sánh chuỗi bỏ sót tương đương | Parse 16-byte canonical |
| IPv4-mapped IPv6 | Địa chỉ private ẩn dưới IPv6 representation | Chuẩn hóa rồi áp IPv4 policy |
| IPv6 zone/scope | Có thể chọn interface nội bộ | Deny cho untrusted public fetch |
| Percent-encoded authority | Validator và HTTP library có thể decode khác nhau | Parse nghiêm, reject bất thường |
| Hostname Unicode/IDN | Dễ nhầm ký tự/label | IDNA/ASCII normalization + exact allowlist |
| Trailing FQDN dot | `example.com.` và `example.com` có thể tương đương DNS | Canonical hóa nhất quán rồi compare |

OWASP gợi ý `InetAddressValidator.isValid` của Apache Commons Validator cho validation IP literal trong Java vì kiểm tra cả một số dạng biểu diễn lắt léo. **Không gọi `InetAddress.getByName(untrustedText)` chỉ để quyết định chuỗi có phải IP literal không**: API này có thể thực hiện DNS lookup và biến việc parse thành network action.

### 7.1. Không dùng regex blacklist hostname

Các mẫu sau không đủ:

```java
// Chống mẫu: kiểm tra text không chứng minh IP connect thật.
if (!url.contains("localhost")
        && !url.contains("127.0.0.1")) {
    webClient.get().uri(url).retrieve(); // Không an toàn.
}
```

Ngay cả khi xử lý chuỗi rất cẩn thận, hostname còn có thể phân giải tới private IP **tại thời điểm sau**. Mục tiêu là ràng buộc giữa **URI đã canonicalize, DNS answer và socket destination**.

## 8. DNS rebinding: time-of-check không phải time-of-use

Giả sử adapter làm:

```java
InetAddress[] checked = InetAddress.getAllByName(host);
assertAllPublic(checked);

// Nguy hiểm: HTTP library có thể tự resolve host lần nữa.
return HttpClient.newHttpClient().send(
    requestFor("https://" + host + "/resource"),
    HttpResponse.BodyHandlers.ofString());
```

Sơ đồ race:

```mermaid
sequenceDiagram
    participant A as Attacker-controlled DNS
    participant V as URL validator
    participant H as HTTP transport
    participant I as Internal endpoint
    V->>A: DNS query for allowlisted-looking host
    A-->>V: Public address (pass check)
    Note over V,H: Time gap / cache difference
    H->>A: DNS query at connect
    A-->>H: Private address
    H->>I: TCP connection and HTTP request
    I-->>H: Internal response
```

Vấn đề không chỉ do DNS TTL thấp. HTTP client có thể dùng **khác DNS resolver**, DNS cache, proxy, IPv6 family, fallback address hoặc chạy sau validation lâu hơn. Nếu validator và transport **không dùng cùng tập địa chỉ đã xác minh**, chính sách có thể bị bypass.

### 8.1. “Cache DNS lâu hơn” không phải biện pháp đầy đủ

- JVM DNS caching phụ thuộc security properties như `networkaddress.cache.ttl` và implementation.
- Reactor Netty có resolver/cache riêng.
- Proxy có thể phân giải hostname ở **máy khác**.
- Connection pool có thể reuse socket không qua DNS lần mới.
- Redirect tạo **hostname hoặc URL mới** cần policy độc lập.
- DNS answer có nhiều A + AAAA, nhiều records trong cùng lần lookup.

Đổi TTL thành 60 giây không bảo đảm request được gửi tới địa chỉ đã được validator kiểm tra. Cache giải quyết hiệu năng và một số ổn định, không thay connect-time policy.

## 9. Quy tắc kết nối: xác minh đúng những IP mà transport sử dụng

Một thiết kế đáng tin phải lựa chọn một trong những cách rõ ràng:

1. **Transport resolver do ứng dụng kiểm soát**: chính resolver dùng để kết nối gọi DNS, xác minh **toàn bộ addresses**, trả **chỉ địa chỉ đã được duyệt** cho connection operator, không có lookup thứ hai nằm sau.
2. **Explicit validated address binding**: kết nối vào địa chỉ IP đã kiểm tra, trong khi **giữ hostname gốc** cho HTTP `Host`, TLS SNI và hostname verification; cần API transport hỗ trợ đầy đủ.
3. **Trusted egress proxy/gateway**: proxy thực thi allowlist + DNS/IP checks **tại chính điểm tạo outgoing socket**; ứng dụng không thể bypass proxy.
4. **Dedicated fixed-destination client**: không nhận arbitrary URL, route/pool/tls/hostname được cấu hình trước và network egress chỉ cho những đích ấy.

Trong mỗi hướng, xác minh **IPv4 và IPv6**, xử lý mọi addresses/alternative records/fallback và fail closed khi không có địa chỉ được phép.

### 9.1. Validate tất cả rồi mới connect

Trong policy public-only, cách an toàn về mặt logic là: nếu bất kỳ DNS answer nào thuộc dải bị từ chối thì **từ chối cả hostname resolution**. Không để HTTP library tự chọn địa chỉ đầu tiên trong một tập hỗn hợp `public + private`.

Một lựa chọn khác là lọc **chỉ trả địa chỉ cho phép** rồi kết nối một trong số đó; nhưng phải bảo đảm không có fallback/unvalidated lookup, và có policies rõ về hostname bị misconfigured. Trong hệ thống security-sensitive, từ chối toàn bộ answer set khi có address nghi vấn thường dễ lý giải/audit hơn.

### 9.2. Bảo toàn TLS hostname khi pin IP

Không làm:

```text
URI = https://203.0.113.10/
Host: partner.example.invalid
TLS verify: disabled
```

Đổi URI sang IP rồi tắt HTTPS verification **không** là giải pháp an toàn. Cần transport cho phép kết nối tới selected IP nhưng **TLS SNI/hostname verification** vẫn dùng hostname đích đã phê duyệt, cùng HTTP authority/Host đúng theo protocol. Với HTTP/2, `:authority` và connection coalescing cũng cần xét.

## 10. Redirect: URL đã kiểm tra có thể chuyển sang đích khác

Redirect 301, 302, 303, 307 hoặc 308 có thể khiến client thay scheme, host, port hoặc path. Một redirect từ hostname public được duyệt sang một internal target là **request mới cần đánh giá lại toàn bộ**.

Chính sách mặc định cho SSRF-sensitive fetch:

- **Tắt automatic redirects**.
- Nếu nghiệp vụ bắt buộc theo redirect, code phải tự lấy `Location`, resolve relative URI **đúng semantics**, kiểm scheme/host/port/IP/destination lại từ đầu và giới hạn số hops.
- Mọi hop phải giữ method/body/authorization policy: không gửi Bearer, cookies, proxy credentials sang origin không được phép.
- Không cho redirect `https` → `http` nếu policy yêu cầu TLS.
- Chặn cycles, chain dài, cross-origin và redirect sang non-HTTP schemes.
- Đo tổng timeout, bytes và retries cho cả chuỗi, không reset budget vô hạn mỗi hop.

### 10.1. JDK HttpClient có thể tắt redirect

```java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
```

Đây chỉ là **một lớp bảo vệ**. Nó không tích hợp một custom public-IP connect-time resolver; xem mục 17. Trên library khác, kiểm tra default redirect behavior và settings thực, đặc biệt khi backend bị thay bởi Spring request factory.

### 10.2. Đừng chỉ đọc Location rồi tự gửi lại

```java
// Chống mẫu: Location là dữ liệu không tin cậy.
String next = response.headers()
    .firstValue("Location").orElseThrow();
return fetch(next);  // Thiếu validation, hop limit, deadline.
```

Ngay cả khi redirect trỏ về cùng hostname, DNS có thể đổi ở kết nối mới. **Mỗi lần connect** phải trải qua enforcement nhất quán.

## 11. Xác định policy rõ ràng trước khi viết Java

Một destination policy không nên chỉ trả Boolean từ regex. Nó phải có **định nghĩa nghiệp vụ**:

```text
DestinationPolicy {
  purpose: media-import
  schemes: [https]
  allowed_hosts:
    - media.partner.example.invalid
  allowed_ports: [443]
  allowed_ip_ranges: maintained, approved public destinations
  denied_ranges: current IANA special-purpose + organization private
  dns:
    validate_every_connect: true
    reject_mixed_public_private_answers: true
  redirects: disabled
  proxy: direct OR explicitly trusted egress proxy
  tls: hostname_verification_required
  credentials: none for user-provided media URLs
  limits:
    max_response_bytes: bounded
    max_redirects: 0
    deadline: bounded
}
```

Đây là **sơ đồ policy**, không phải schema YAML của Spring. Mục đích là tách quyết định policy khỏi cấu hình request để review/test được.

### 11.1. Hai mô hình nghiệp vụ cần giải khác nhau

| Khả năng ứng dụng | Cách bảo vệ được ưu tiên |
|---|---|
| Chỉ gọi API đối tác đã biết | Không nhận URL; map partner ID → client/base URL cố định |
| Tải ảnh từ một tập CDN được biết | Host/scheme/port allowlist + IP/connect guards |
| Cho user kiểm tra URL trên Internet bất kỳ | Isolated egress proxy, public-only destination guard, sandbox, strict quotas |
| Kết nối một API nội bộ được ủy quyền | Positive allowlist **chính xác** cho private CIDR/host/port và identity riêng |
| Nhận callback/webhook URL theo tenant | Review/registration + probe hạn chế, egress guard per tenant |
| Fetch subresources trong HTML/PDF | Renderer sandbox + tất cả subresource fetches cùng chính sách |
| Dùng cloud SDK tới metadata/credential endpoint | Chỉ dedicated trusted component được phép, không chung với generic URL fetch |

**Deny-by-default:** nếu không thể định nghĩa thế nào là một địa chỉ được phép cho request này, không để HTTP client phát request rồi mới quyết định.

## 12. Parse URI nghiêm ngặt: ví dụ Java 17 cho trusted partner

Đầu tiên kiểm tra **cấu trúc URL và hostname**. Ví dụ sau cố tình chỉ cho **ASCII DNS hostname đã được allowlist**, không cho IP literals hay Unicode trực tiếp. Đây là lớp 1; **không phải toàn bộ SSRF protection**.

```java
public final class PartnerUrlPolicy {
    private static final Set<String> HOSTS = Set.of(
        "media.partner.example.invalid"
    );

    public static URI validate(String raw) {
        final URI uri;
        try {
            uri = URI.create(raw);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid URI", ex);
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.isOpaque()
                || uri.getRawAuthority() == null
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                "Unsupported URL structure");
        }

        String host = uri.getHost();
        if (host == null || !host.equals(
                host.toLowerCase(Locale.ROOT))) {
            // Ví dụ chỉ chấp nhận host canonical lowercase.
            throw new IllegalArgumentException("Invalid host");
        }

        // FQDN policy cố ý không chấp nhận IP literals, trailing dot,
        // percent-encoded authority, Unicode host hoặc zone IDs.
        if (!HOSTS.contains(host)
                || !host.equals(uri.getRawAuthority()
                    .replaceFirst(":443$", ""))) {
            throw new IllegalArgumentException(
                "Host not allowlisted");
        }

        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new IllegalArgumentException(
                "Disallowed destination port");
        }

        return uri;
    }
}
```

Ví dụ trên ưu tiên **tính dễ đọc của policy domain cố định** thay vì hỗ trợ toàn bộ grammar URI. Nó không cho userinfo, fragment, port lạ, redirect hoặc hostname bất kỳ. `getRawAuthority()` chứa host và port; so sánh text trong ví dụ cố tình nghiêm ngặt để từ chối cú pháp lạ. Trong production, hãy dùng URI parser/canonicalizer tin cậy đã được fuzz-test và có contract rõ với HTTP library; tránh tự dựng lại full URL grammar bằng regex hoặc chuỗi `replaceFirst` khi cần IDN/IPv6/port tổng quát.

**Điểm giới hạn then chốt:** dù hostname đã allowlisted, bước này **chưa xác nhận IP thực sự sẽ được kết nối**. Cần áp `DnsResolver` hoặc egress gateway ở mục 15–18.

### 12.1. Cho phép IDN có điều kiện

Nếu đối tác thực sự sử dụng Internationalized Domain Names, normalize theo IDNA/`IDN.toASCII(..., IDN.USE_STD3_ASCII_RULES)` trước khi so sánh allowlist ASCII canonical; test Unicode confusables, dot variants, uppercase, trailing dots và parser behavior. Không tự chuyển mọi Unicode user text thành domain rồi chấp nhận chỉ vì suffix có vẻ giống thương hiệu.

### 12.2. Tránh URL parsing discrepancies

Chỉ có một policy function phải được gọi tại endpoint adapter. Không dùng một parser để validate rồi string-concatenate raw URL sang transport sử dụng parser khác. Những trường cần được xem lại gồm:

- `scheme`, `authority`, `host`, `port`, `userInfo`, `rawPath`, `rawQuery`, `fragment`.
- Dấu `@`, percent encoding, ký tự control và backslash.
- Host literal `[IPv6]`, Unicode/IDN, trailing dots, uppercase.
- Relative URI và base URL resolution.
- Phương thức xử lý default port của HTTP client.
- Query/path dùng để chọn internal API có side effect.
- URI không có host, quá dài hoặc embedded URL ở query.

**Một số parser cho phép cú pháp mà parser khác từ chối**. Nên chọn một chuẩn canonical rõ, chỉ chuyển **URI đã kiểm tra** vào đúng adapter, và không cho raw user input đi vòng qua API này.

## 13. CIDR: so sánh bằng bytes, không bằng tiền tố chuỗi

Kiểm tra `ip.startsWith("10.")` không tương đương RFC1918 CIDR membership; càng không áp cho IPv6.

Thuật toán prefix matching:

```java
public record Cidr(byte[] network, int prefixBits) {

    public Cidr {
        network = network.clone();
        if (prefixBits < 0 ||
                prefixBits > network.length * 8) {
            throw new IllegalArgumentException(
                "Invalid CIDR prefix length");
        }
    }

    @Override
    public byte[] network() {
        return network.clone();
    }

    public boolean contains(InetAddress address) {
        byte[] ip = address.getAddress();

        if (ip.length != network.length) {
            return false;
        }

        int fullBytes = prefixBits / 8;
        int leftBits = prefixBits % 8;

        for (int i = 0; i < fullBytes; i++) {
            if (ip[i] != network[i]) {
                return false;
            }
        }

        if (leftBits == 0) {
            return true;
        }

        int mask = (0xFF << (8 - leftBits)) & 0xFF;
        return ((ip[fullBytes] & 0xFF) & mask)
                == ((network[fullBytes] & 0xFF) & mask);
    }
}
```

Tạo `Cidr` từ **dãy bytes của prefix đã được kiểm chứng**, hoặc dùng một thư viện IP/CIDR tin cậy. `record` clone array trong constructor và accessor để tránh thay đổi policy ngầm qua mutable byte array.

### 13.1. Đây không phải bộ phân loại public-IP hoàn chỉnh

Method `contains` chỉ xác định membership cho **một CIDR đã có**. Nó **không** biết dải nào là reserved/private/CGNAT/metadata. Danh sách các prefixes phải đến từ IANA registries và network policy được bảo trì, có test và cơ chế cập nhật.

Đặc biệt:

- Không đánh dấu tất cả `2001::/16` là private chỉ vì có những exception.
- Không nhầm một `2001:db8::/32` documentation address với production destination.
- Không coi `InetAddress.isSiteLocalAddress() == false` là điều kiện đủ để được phép.
- Khi môi trường dùng NAT64/dual-stack, kiểm tra routing/policy tương ứng thay vì kết luận từ string representation.
- Nếu business chỉ cho một partner có IP prefixes chính thức ổn định, **allowlist các prefixes ấy** có thể đơn giản và an toàn hơn duy trì toàn bộ public-IP classifier.

### 13.2. Khái niệm giao diện chính sách IP

```java
@FunctionalInterface
public interface DestinationAddressPolicy {
    boolean isAllowed(InetAddress candidate);
}
```

Ở production, implementation của interface phải được kiểm thử với các IANA special-use prefixes, enterprise denied subnets, public-only rules hoặc partner-approved network allowlists. **Đừng trả `true` mặc định khi classification thất bại**; fail closed, ghi lý do ở metrics/log sanitized.

## 14. Kết hợp host policy và IP policy

Một phép quyết định cuối cùng:

\[
\operatorname{Allow}(request, ip) =
\operatorname{SchemeAllowed}(request)
\land \operatorname{HostAllowed}(request)
\land \operatorname{PortAllowed}(request)
\land \operatorname{AddressAllowed}(ip)
\land \operatorname{EgressAllowed}(ip)
\]

Nếu DNS trả tập `A = {ip1, ip2, ..., ipN}`, một chính sách nghiêm có thể yêu cầu:

\[
\forall ip \in A:\ \operatorname{AddressAllowed}(ip)
\]

Một IP public và một IP private trong cùng DNS response → **không cho kết nối**. Đây là lựa chọn nhất quán và dễ kiểm toán cho generic fetcher.

### 14.1. Thời điểm policy có hiệu lực

| Thời điểm | Điều cần làm | Rủi ro nếu bỏ |
|---|---|---|
| Khi nhận URL | Kiểm URI/host/port | Domain ngoài allowlist |
| Khi resolve hostname | Kiểm mọi A/AAAA candidates | Private/special-use DNS answers |
| Khi connect socket | Chỉ dùng IP đã kiểm tra, hoặc egress gateway kiểm | DNS rebinding/TOCTOU |
| Khi reuse pooled connection | Pool bị ràng buộc với origin/trust policy đúng | Dùng connection từ client khác |
| Khi redirect | Lặp lại từ URI validation | Cross-origin/redirect SSRF |
| Khi retry | Không đi tắt policy qua socket/dns path khác | Retry qua endpoint chưa kiểm |
| Khi proxy | Policy ở proxy hoặc route direct được kiểm soát | Destination resolve ở phía proxy |
| Khi response | Size/time limits, không forward secrets | Data exfil/resource exhaustion |

## 15. Apache HttpClient 5: kiểm tra DNS ngay trong connection resolver

Apache HttpClient 5.x cho phép truyền custom `DnsResolver` vào `PoolingHttpClientConnectionManagerBuilder.setDnsResolver(...)`. Điểm quan trọng: **DNS resolver này được connection operator sử dụng tại thời điểm tạo socket**; các địa chỉ trả về là candidates cho kết nối của library.

### 15.1. GuardedDnsResolver theo hostname allowlist

```java
public final class GuardedDnsResolver implements DnsResolver {
    private final Set<String> approvedHosts;
    private final DestinationAddressPolicy addressPolicy;

    public GuardedDnsResolver(
            Set<String> approvedHosts,
            DestinationAddressPolicy addressPolicy) {

        this.approvedHosts = Set.copyOf(approvedHosts);
        this.addressPolicy =
            Objects.requireNonNull(addressPolicy);
    }

    private void ensureHost(String host)
            throws UnknownHostException {
        String normalized = host.toLowerCase(Locale.ROOT);

        if (!approvedHosts.contains(normalized)) {
            throw new UnknownHostException(
                "Destination host is not approved");
        }
    }

    @Override
    public InetAddress[] resolve(String host)
            throws UnknownHostException {

        ensureHost(host);

        // Đây cũng là lần phân giải mà connect operator dùng.
        InetAddress[] candidates =
            SystemDefaultDnsResolver.INSTANCE.resolve(host);

        if (candidates == null || candidates.length == 0) {
            throw new UnknownHostException(
                "No DNS addresses available");
        }

        for (InetAddress candidate : candidates) {
            if (!addressPolicy.isAllowed(candidate)) {
                throw new UnknownHostException(
                    "DNS answer contains disallowed address");
            }
        }

        return candidates.clone();
    }

    @Override
    public String resolveCanonicalHostname(String host)
            throws UnknownHostException {
        ensureHost(host);
        return host;
    }
}
```

Imports gồm `org.apache.hc.client5.http.DnsResolver`, `SystemDefaultDnsResolver`, `InetAddress`, `UnknownHostException`, `Objects`, `Set` và `Locale`.

**Lý do lựa chọn này tốt hơn preflight-only DNS:** resolver được connection manager sử dụng tại lúc connect, và trả chính tập addresses đã duyệt. Nhưng nó **chỉ đủ** khi:

- HTTP transport **thực sự** dùng resolver này trên mọi path trực tiếp.
- Không có proxy tự resolve hostname ở phía khác.
- Đường fallback/redirect/alternate HTTP client không bỏ qua guard.
- URI host kiểm trước đã giới hạn về partner hosts; `ensureHost` chỉ là thêm lớp phụ.
- `addressPolicy` đúng cho toàn bộ IPv4/IPv6 and network restrictions.
- Connection pool không dùng chung với một workload/host ngoài policy.

Với IPv4/IPv6 literal, Apache connection code có thể xử lý khác so với DNS hostname; chính URI validator của ví dụ chỉ nhận **fixed DNS hosts**, không cho IP literal. Nếu nghiệp vụ cho phép literals, cần kiểm cả literal **ở connect boundary**, không dựa vào `resolve(String)` luôn được gọi.

### 15.2. Lưu ý API Apache 5.5+

Interface `DnsResolver` có `resolve(String host)`, `resolveCanonicalHostname(String host)` và ở các bản mới có default `resolve(host, port)`. Khi dùng bản cụ thể, kiểm tra lớp connection operator sử dụng overload nào và rằng default implementation delegate sang method có guard. Đừng tự thêm một overload trả unvalidated `InetSocketAddress` khiến bypass.

Nếu một custom resolver cache không theo TTL và policy, nó có thể dùng address cũ dù tổ chức đã revoke. Có thể giới hạn pool TTL, nhưng **cache TTL không thay egress firewall**. Khi policy cập nhật, phải có cơ chế cập nhật hoặc drain pooled connections.

## 16. Spring RestClient dùng Apache guarded resolver

Một cấu hình cho partner với hostname/URI do server định nghĩa:

```java
@Bean(destroyMethod = "close")
CloseableHttpClient safePartnerHttpClient(
        DestinationAddressPolicy ipPolicy) {

    DnsResolver guarded = new GuardedDnsResolver(
        Set.of("media.partner.example.invalid"),
        ipPolicy
    );

    PoolingHttpClientConnectionManager cm =
        PoolingHttpClientConnectionManagerBuilder.create()
            .setDnsResolver(guarded)
            .setMaxConnTotal(20)
            .setMaxConnPerRoute(8)
            .build();

    return HttpClients.custom()
        .setConnectionManager(cm)
        .disableRedirectHandling()
        .disableAutomaticRetries()
        .build();
}

@Bean
RestClient mediaRestClient(
        @Qualifier("safePartnerHttpClient")
            CloseableHttpClient httpClient,
        RestClient.Builder builder) {

    return builder
        .baseUrl("https://media.partner.example.invalid")
        .requestFactory(
            new HttpComponentsClientHttpRequestFactory(
                httpClient))
        .build();
}
```

Ở code gọi, **không** nhận raw arbitrary URL:

```java
public byte[] downloadApprovedMedia(String imageId) {
    // imageId được kiểm như định danh, không phải URL hay path.
    return mediaRestClient.get()
        .uri("/assets/{id}", imageId)
        .retrieve()
        .body(byte[].class);
}
```

**Ví dụ trên chỉ minh họa network destination enforcement**. Trên production, cần thêm giới hạn maximum response bytes (không giữ file lớn trong `byte[]`), request/response deadline, content-type, redirect policy, safe logging và credentials theo trust boundary. Thực tế `RestClient.Builder` có thể chứa interceptors/customizations từ Spring Boot; không để một interceptor khác redirect hoặc rewrite host sau validation.

Một Java caller vẫn có thể cố chuyển `.uri("https://different-host...")` vào RestClient dù base URL đã được cấu hình. Vì vậy:

- Không expose bean RestClient tới code tùy ý; bọc bằng adapter có method theo business ID.
- Custom resolver chỉ cho đúng hostname.
- Restrict outbound network tới partner destinations.
- Với các API khác, tạo clients/guards riêng.
- Không dùng cùng closeable HTTP client/pool cho một đối tác đã được phân quyền và một arbitrary fetcher.

### 16.1. Proxy làm thay đổi nơi quyết định DNS

Nếu Apache client đang kết nối qua HTTP proxy, máy client có thể **chỉ** resolve địa chỉ của proxy. Target host sẽ được proxy resolve, nên guarded resolver bên client **không đủ** để bảo đảm target IP policy. Khi đó cần kiểm ở egress proxy hoặc disable proxy cho client nếu network policy cho phép, đồng thời chặn đường bypass.

### 16.2. Connection pool reuse không chạy DNS mỗi request

Một connection đã được tạo và xác minh có thể được reuse cho các requests tới cùng route/origin. Guarded resolver có thể không chạy cho mọi request vì không mở socket mới. Đây không tự nó là lỗ hổng khi pool chỉ chứa những connections được lập dưới policy đúng; nhưng cần kiểm soát khi policy đổi, DNS record bị thu hồi, client bị trộn trust boundary hoặc HTTP/2 coalescing thay đổi khả năng reuse.

## 17. JDK HttpClient 17: giới hạn của preflight DNS validation

`java.net.http.HttpClient` hỗ trợ cấu hình TLS, proxy, redirect, timeout và HTTP versions. Nhưng **JDK 17 không có API builder DNS resolver tùy chỉnh tương đương Apache `setDnsResolver`** để áp một IP allowlist đúng ở điểm connect.

Ví dụ **không đầy đủ**:

```java
URI uri = PartnerUrlPolicy.validate(rawUrl);
InetAddress[] ips = InetAddress.getAllByName(uri.getHost());
validateAll(ips); // Kiểm tra trước, nhưng chưa gắn socket.
HttpResponse<String> response = client.send(
    HttpRequest.newBuilder(uri).GET().build(),
    HttpResponse.BodyHandlers.ofString());
```

`client.send` có thể dùng DNS/cache/proxy path khác ở thời điểm connect. Đoạn code này vẫn có **TOCTOU**. Nó chỉ có thể là một detection/control phụ, không phải ranh giới chống SSRF hoàn chỉnh.

Nếu chỉ gọi vài partner đã được phê duyệt:

1. Không nhận URLs bất kỳ; host/port cố định trong application config.
2. `HttpClient.Redirect.NEVER`.
3. Egress firewall/proxy được quản lý và enforce IP policy tại network boundary.
4. TLS hostname verification, secrets không được gửi sang origins khác.
5. Giới hạn pool/concurrency/timeout và response bytes.

Nếu bắt buộc hỗ trợ attacker-controlled domains, ưu tiên một transport có connect-time resolver đủ khả năng hoặc trusted security egress service. **Không** đổi URI thành IP literal rồi tắt hostname verification để tự tạo “IP pinning”.

### 17.1. ProxySelector không phải custom DNS resolver

`ProxySelector` chỉ quyết định đi direct hoặc qua proxy nào. Nó **không** chứng minh destination hostname đã được resolve/validated giống custom connect resolver. Ngoài proxy do code cấu hình, cần xét system/default proxy settings và môi trường triển khai.

### 17.2. Không coi DNS cache JVM là giải pháp

`InetAddress` có positive/negative caches và `networkaddress.cache.ttl`, nhưng thư viện khác có thể có resolver/cache riêng. Đặt TTL dài không thay việc pin validated addresses vào actual network connection. Khi egress policy là yêu cầu bảo mật, phải có kiểm ở nơi socket được mở.

## 18. Spring WebClient/Reactor Netty: guard ở async resolver, không block event-loop

Reactor Netty mặc định dùng asynchronous DNS resolver và có API `HttpClient.resolver(...)`, `NameResolverProvider` configuration, cùng `ConnectionProvider`. Một validator đặt trong `ExchangeFilterFunction` trước `next.exchange` **chưa tự bảo đảm connect-time enforcement** nếu Netty resolver thực hiện DNS lookup khác.

Ví dụ phác thảo cấu trúc:

```java
// guardResolverGroup là AddressResolverGroup<InetSocketAddress>
// do đội platform triển khai, kiểm tra mọi DNS candidates
// tại resolution path thực sự dùng để thiết lập TCP socket.
// Đây là dependency phải được kiểm thử, không phải class built-in.

HttpClient netty = HttpClient.create(
        ConnectionProvider.builder("media-egress")
            .maxConnections(20)
            .pendingAcquireMaxCount(40)
            .build())
    .resolver(guardResolverGroup)
    .followRedirect(false)
    .responseTimeout(Duration.ofSeconds(5));

WebClient mediaWebClient = WebClient.builder()
    .baseUrl("https://media.partner.example.invalid")
    .clientConnector(
        new ReactorClientHttpConnector(netty))
    .build();
```

**Đây là skeleton integration**, không phải code đầy đủ có thể chạy nếu chưa có `guardResolverGroup` thực hiện chính sách. Việc cài custom Netty `AddressResolverGroup` đúng, bất đồng bộ, an toàn bộ nhớ và hỗ trợ concurrent resolutions có độ phức tạp đáng kể; cần test với Netty/Reactor versions và provider DNS đang triển khai.

Một implementation phải bảo đảm:

- DNS lookup A/AAAA không block Netty event-loop.
- Kiểm mọi returned IP addresses; từ chối private/special-use.
- Không trả unresolved `InetSocketAddress` để tầng sau tự resolve bỏ qua guard.
- Không để fallback resolver tự thêm IP chưa kiểm.
- Không cho re-resolve sau validation ở socket connect.
- Hủy resolve/cancel không leak connections, futures hoặc DNS buffers.
- IPv6, TTL cache, negative cache, happy-eyeballs/address selection đúng.
- Redirect hoặc WebClient khác không bỏ qua guard.
- Có metrics denied destinations và connected remote address.
- Nếu chạy qua proxy, phải enforce policy ở proxy (mục 20).

### 18.1. Cẩn trọng `resolver(spec -> ...)`

Các cấu hình như `cacheMaxTimeToLive`, `queryTimeout`, `resolvedAddressTypes`, `roundRobinSelection` chỉnh cách Netty DNS hoạt động; **không biến Netty resolver thành SSRF filter**. Chúng không tự kiểm private/public ranges. Tương tự, `.doOnConnected(...)` chỉ quan sát khi connection đã được thiết lập, quá muộn để được coi là prevent-by-design.

Nếu không đủ năng lực triển khai custom resolver đúng, hãy dùng **dedicated egress proxy** với connect-time policy thay vì tự viết một security-sensitive resolver bị sai concurrency/caching.

### 18.2. SSL/TLS và host header khi chọn validated IP

Nếu vận hành với custom resolver, giữ original URL hostname cho TLS SNI, hostname verification và HTTP Host/HTTP2 authority. Đừng dùng `https://<validated-ip>` rồi cài `InsecureTrustManagerFactory`/tắt SNI chỉ để server chấp nhận request. Private IP filtering và TLS server authentication là **hai lớp độc lập**, đều bắt buộc.

## 19. IP address được chọn thực sự có thể khác những gì DNS validator nhìn thấy

Cần phân biệt bốn giá trị:

| Giá trị | Tầng tạo ra | Có thể khác gì? |
|---|---|---|
| URI hostname | Input đã parse | Người dùng/tenant có thể điều khiển |
| Resolver answers | DNS/system hosts file/cache | Nhiều A/AAAA, CNAME, split-horizon |
| Chosen remote socket address | Connection operator/OS | Một address cụ thể, có thể qua proxy |
| HTTP Host / HTTP2 `:authority` / TLS SNI | HTTP/TLS transport | Danh tính logical origin, không nhất thiết là socket IP |

Ví dụ khi proxy CONNECT:

```text
Requested origin : media.partner.example.invalid:443
Connected socket : egress-proxy.corp.example:3128
Proxy connects   : remote DNS-resolved target
TLS peer         : partner server if tunnel is passthrough
```

Kiểm tra Java `socket.getRemoteSocketAddress()` chỉ cho thấy **proxy IP**, không chứng minh partner target IP đã được validate. Nếu proxy làm TLS inspection, client còn nhìn thấy TLS peer là proxy, chứ không phải partner origin.

### 19.1. DNS CNAME và split-horizon

Một hostname có thể có CNAME dẫn tới tên khác, rồi mới có A/AAAA. **Không tin riêng canonical hostname/CNAME text**; phải xác minh các **IP addresses cuối cùng được dùng để connect**. Mạng doanh nghiệp có thể dùng split-horizon DNS: cùng FQDN trả private IP khi ở trong VPC và public IP ở ngoài. Không mặc định hostname trông public thì IP public.

### 19.2. Multiple A/AAAA và Happy Eyeballs

HTTP transports có thể thử nhiều addresses để giảm latency khi IPv4 hoặc IPv6 chậm. Một validator chỉ xem `InetAddress.getByName` (một address) có thể bỏ qua kết quả `getAllByName` hoặc kết quả từ asynchronous resolver riêng. Với strict public-only policy, **từ chối cả tập khi có IP không được phép** và không để connect fallback đi đường khác.

### 19.3. Stale connections và thay đổi policy

Một socket cũ đã được tạo dưới policy phiên bản A có thể còn sống sau khi network allowlist đổi sang phiên bản B. Khi thay policy, drain/rebuild connection pools thuộc trust boundary cũ; egress firewall cũng phải cập nhật. “DNS được recheck mỗi 5 giây” không đồng nghĩa pooled TLS connection đang dùng được đánh giá lại mỗi 5 giây.

## 20. Egress proxy: nơi kiểm tra phải là nơi mở kết nối tới target

Một kiến trúc công ty dùng central egress proxy/gateway có thể giảm rủi ro hơn việc tự viết 10 validators khác nhau cho 10 HTTP libraries.

```mermaid
flowchart LR
    A["Application / fetch worker"] --> B["Approved egress proxy"]
    B --> C["Parse target + hostname policy"]
    C --> D["Proxy DNS resolve A/AAAA"]
    D --> E["Proxy validates final IPs"]
    E --> F["Proxy connects approved address"]
    F --> G["Public partner API"]
    H["Egress firewall"] -. "Chặn mọi direct bypass" .-> A
    H -. "Chặn mạng private/metadata" .-> B
```

Proxy phải kiểm **actual chosen destination** khi connect, không chỉ một lần DNS ở application. Nếu proxy chỉ forward mọi `CONNECT host:port` mà không validate target, nó là cầu nối SSRF chứ không phải security control.

### 20.1. CONNECT, proxy-auth và hostname resolution

Trong HTTPS qua explicit HTTP proxy:

1. Client mở TCP tới proxy.
2. Gửi `CONNECT hostname:443`.
3. Proxy resolve hostname và thiết lập socket đích (nếu được phép).
4. TLS tới origin có thể chạy qua tunnel.
5. Sau TLS handshake, HTTP request được gửi.

Client-local `DnsResolver` thường không resolve destination khi proxy chịu trách nhiệm resolve. Reactor Netty có behavior proxy-aware, có thể dùng `NoopAddressResolverGroup` để delegate resolution tới proxy; nếu cấu hình custom resolver, behavior có thể khác tùy version. **Không** kết luận đã chống SSRF chỉ vì custom resolver trên WebClient đã chạy trong một môi trường direct.

### 20.2. No-proxy rules có thể làm bypass

Các cấu hình `NO_PROXY`/`nonProxyHosts`/JVM proxy selector khác nhau giữa libraries. Khi direct outbound bị firewall cho phép ngoài ý muốn, một URL có thể bypass central egress policy do khớp `*.internal` hoặc hostname bất thường.

**Điều kiện an toàn:** network policy chặn direct outbound khỏi workload, chỉ cho phép đi tới proxy. Proxy có chính sách DNS/IP per-target và logs/audit. Một cấu hình proxy đơn thuần trong Java **không phải bảo đảm** không có đường kết nối bypass ở OS/network.

### 20.3. Proxy và redirects

Nếu HTTP proxy cho phép CONNECT tùy host và application follow redirects, mỗi hop mới phải được proxy quyết định policy lại. Đừng giả định proxy đã duyệt domain đầu tiên sẽ mặc nhiên duyệt domain tiếp theo. Proxy có thể enforce scheme/host/port, nhưng application vẫn cần xử lý Authorization headers, method semantics và response validation.

### 20.4. TLS interception là trust boundary khác

Một TLS-inspecting proxy có thể chấm dứt TLS của origin và tạo kết nối TLS mới. Khi đó phải có policy tin cậy enterprise CA/inspection phù hợp, bảo vệ credentials và kiểm soát request targets ở proxy. Không dùng `trustAll` ở application để “tương thích” với interception proxy; giải pháp đúng là certificate trust được phê duyệt và kiểm tra TLS hostname đúng.

## 21. Lớp mạng bắt buộc: chặn các tuyến không được phép

Application-level validation có thể lỗi, bị bypass hoặc chỉ bao phủ một HTTP client. Network egress controls là lớp bảo vệ độc lập.

| Vị trí | Ví dụ kiểm soát | Hạn chế cần hiểu |
|---|---|---|
| Host/container firewall | Deny outbound tới private/link-local/metadata except explicit policy | Phải có IPv6/NAT/overlay policy tương ứng |
| Kubernetes CNI egress | Egress policy theo namespace/workload/pods/IP CIDRs | Semantics phụ thuộc CNI và NAT order |
| Egress gateway/proxy | Central target validation + logs | Phải ngăn bypass và giải quyết DNS ở gateway |
| Cloud VPC routes/firewall | Route/ACL/SG/network firewall | Một số link-local/metadata traffic không qua cùng SG/ACL |
| Service mesh egress policy | ExternalService allowlist, identity enforcement | Cần xét sidecar vs application DNS và TLS |
| Dedicated isolated worker | Không có routes tới internal services, minimum credentials | Vẫn cần giới hạn egress và resource quotas |

**Default deny** có nghĩa workload fetch external content không nên được phép tùy ý gọi cả Internet và RFC1918/metadata. Nếu công việc phải gọi một API private thật, tách workload/service account/route cho quyền đó; không mở toàn bộ private ranges để giải quyết một ngoại lệ.

### 21.1. Không quên IPv6 và các đường đi qua NAT

Một network rule chỉ chặn IPv4 RFC1918 **không bảo vệ** IPv6 ULA/link-local hoặc IPv4-mapped/NAT64 translation paths. Cần kiểm thử trên đúng OS/kernel/CNI/NAT64/IPv6 configuration.

Nếu cloud provider dùng overlay/network appliance, path địa chỉ cloud metadata đôi khi có semantics đặc biệt và không đi qua rule giống Internet bình thường. Áp controls của cloud provider và kiểm thử rõ ràng, không giả định “security group outbound deny” đã chặn mọi trường hợp.

### 21.2. Network policy cũng phải áp cho DNS resolver

Một ứng dụng có thể dùng internal recursive DNS cho approved domains. Cho phép DNS queries tới approved resolvers **không** có nghĩa cho phép HTTP tới tất cả IP trả về. Không cho DNS resolver bị chi phối bởi tenant hoặc ngoại lệ per-pod khiến hostname trả địa chỉ bypass policy.

Khi có khả năng, sử dụng resolver nội bộ được bảo vệ, telemetry cho DNS answer changes và cảnh báo hostname đã duyệt bất ngờ chuyển từ public sang RFC1918/link-local.

## 22. Cloud instance metadata, credential services và control plane

Cloud metadata endpoints chứa thông tin môi trường và đôi khi credentials/identity-related materials tùy provider/workload role. Không nên cho generic URL-fetcher kết nối tới đó. AWS EC2 nêu các địa chỉ:

- IPv4 IMDS: `169.254.169.254`.
- IPv6 IMDS khi được hỗ trợ/bật: `fd00:ec2::254`.

Một số môi trường còn có internal control plane, DNS service, time sync, Kubernetes API, container runtimes, local admin APIs và secret/identity agents. **Không** chỉ blacklist mỗi `169.254.169.254` rồi coi đã xong; những dịch vụ này có thể dùng địa chỉ và routing khác.

### 22.1. Bảo vệ bổ sung ở cloud

- Vô hiệu metadata endpoint nếu workload không cần.
- Dùng instance metadata version/protocol bảo mật hơn khi có (ví dụ AWS IMDSv2).
- Giới hạn quyền IAM/workload identity tối thiểu.
- Dùng firewall/route/host policy ngăn generic fetch workers truy cập metadata.
- Cô lập external content fetcher khỏi workloads chứa credentials mạnh.
- Không forward metadata response hoặc AS credentials sang caller.
- Kiểm cả IPv4/IPv6, localhost agent sockets và proxy bypass.

IMDSv2 yêu cầu token cho metadata requests có thể làm giảm khả năng exploit của một số SSRF, nhưng không thay **quyền không kết nối** từ generic client đến metadata IP.

### 22.2. API Kubernetes và service discovery

Trong Kubernetes, internal services có thể được phân giải qua DNS names trong cluster, có các private cluster IPs, hoặc accessible qua `kubernetes.default.svc`. Generic URL-fetcher không nên có network permissions tới những services này. Chỉ có domain allowlist mà thiếu IP/network policy không ngăn một hostname công khai được DNS trả về cluster IP.

Nếu application có quyền đọc ServiceAccount token mount, SSRF kết hợp network reachability có thể tăng rủi ro. Giới hạn token mount và RBAC theo least privilege, tránh trao cluster-admin privileges cho worker tải file từ Internet.

## 23. Khi thực sự phải gọi private IP: positive internal allowlist

Không phải mọi private IP đều độc hại. Một ứng dụng tích hợp có thể **cố ý** gọi `https://inventory.internal.example.invalid` ở subnet đã được phê duyệt. Khi đó không nên tắt toàn bộ SSRF protections; hãy chuyển từ `public-internet-only` sang **partner-specific internal allowlist**.

Ví dụ logic:

```text
Policy for inventory-adapter:
  approvedHost: inventory.internal.example.invalid
  approvedScheme: https
  approvedPort: 8443
  approvedNetwork: 10.42.8.0/24
  allowedMethods: [GET, POST]
  auth: mTLS identity inventory
  redirects: none
  responseBytes: bounded
  credentials: least privilege

Policy for generic-media-fetcher:
  approvedHost: public partner CDN
  approvedNetworks: public, no private/link-local
  cannot use inventory mTLS credential
  cannot route to 10.42.8.0/24
```

Các giá trị chỉ là **ví dụ kiến trúc**. Thực tế `10.42.8.0/24` thuộc RFC1918 và chỉ được phép cho inventory-specific client, không nằm trong public-only policy.

### 23.1. Không tạo một ngoại lệ wildcard

Sai: “Inventory nằm trong 10/8, nên cho mọi URL private 10/8.” Rủi ro: cho caller truy cập database/admin/metadata/proxies trong mọi subnet. Đúng: giới hạn **exact hostname + exact route/port + approved CIDR + dedicated identity + allowed methods**, và kiểm cả ứng dụng lẫn network egress.

### 23.2. Service-to-service mTLS không thay IP policy

mTLS xác thực peer nhưng nếu outbound client có thể kết nối tới host do attacker chỉ định, nó có thể chứng minh workload identity tới peer không mong muốn, hoặc gửi bearer token đi kèm. Tách client/SSLContext/truststore theo upstream và không expose URI tự do.

## 24. HTTP methods, headers và URL có thể mang side effects

SSRF không chỉ là `GET` trả dữ liệu. Một HTTP client có thể thực hiện `POST`, `PUT`, `DELETE` hoặc `PATCH` tới internal service nếu API cho phép caller chọn method/headers/body. Ngay cả `GET` đôi khi cũng kích hoạt tác vụ phụ nếu upstream thiết kế sai.

### 24.1. Giới hạn request capabilities

- Với media preview, chỉ cho `GET`/`HEAD` theo contract.
- Không cho caller định nghĩa arbitrary `Authorization`, `Cookie`, `Host`, `Forwarded` hoặc cloud-metadata-specific headers.
- Không relay token của application tới một URL chưa được allowlist.
- Hạn chế custom headers, request body size, content type, URL length và query.
- Tránh cho phép arbitrary ports như 22, 2375, 5432 hoặc admin UIs.
- Chặn redirect/retry làm đổi method hoặc gửi lại body ngoài ý định.
- Không cho client gửi raw bytes/CONNECT tùy ý đến private network.
- Với user-provided content, chỉ xử lý response theo dữ liệu được mong đợi; không phản chiếu toàn bộ response/headers.

### 24.2. “Đã chặn internal IP nhưng vẫn gửi secret”

Một HTTP client dùng `defaultHeaders(h -> h.setBearerAuth(...))` hoặc một OAuth2 filter tự động có thể gửi bearer token sang host public **không thuộc đối tác** nếu URL tùy ý được chấp nhận. Đây là credential leakage ngay cả khi destination IP là public và không có SSRF tới private IP.

**Cần cả hai:** egress destination policy và **credential scoping** theo exact origin/audience/trust boundary.

### 24.3. Không đưa raw upstream response về client

Nếu hệ thống dùng tính năng “fetch URL rồi phản hồi body/status/headers nguyên xi”, caller có thể lấy thông tin nhạy cảm hoặc lợi dụng response headers. Dùng DTO/sanitization/expected content types, không forward `Set-Cookie`, proxy headers hoặc internal stack traces. Áp byte limits trước khi materialize toàn body; một `byte[].class` không có size cap dễ bị memory exhaustion.

## 25. URL nằm trong nội dung tài liệu cũng phải kiểm

Một HTML-to-PDF renderer có thể tự tải CSS, fonts, images và linked resources. Dù endpoint ban đầu không nhận URL trực tiếp, **HTML/CSS do người ngoài cung cấp** vẫn có thể khiến renderer kết nối tới destinations khác.

Ví dụ threat model:

```text
User uploads HTML
  -> document conversion worker
       -> loads external CSS
       -> CSS loads font/image
       -> HTML references image URL
       -> renderer follows redirect
       -> each subrequest has separate DNS/connect
```

Chính sách phải áp **cho toàn bộ networking stack của renderer**, không chỉ `RestClient` trong API controller. Các browser engines/headless renderers có proxy/URL handling riêng, nên network egress isolation là lớp quan trọng.

Tương tự với XML external entities, archive processors, metadata extractors, link previews, image processing libraries, webhook URLs và GraphQL-based URL fetchers: bất kỳ library nào có khả năng mở socket đều là một **outbound sink** cần kiểm soát.

## 26. SSRF protection phải cùng tồn tại với timeout, retry và connection pool

Một guard ngăn private IP chưa đủ nếu attacker có thể đưa 10.000 public URLs khiến process mở nhiều connections, tiêu hết FD, heap, CPU hoặc bandwidth.

Các giới hạn nên có:

| Giới hạn | Vì sao |
|---|---|
| Max inbound fetch jobs | Không nhận queue vô hạn |
| Max concurrent outbound HTTP calls | Bảo vệ process/upstream |
| Rate limiter theo user/tenant | Ngăn abuse |
| DNS resolution timeout | Ngăn DNS sink/cascading |
| Pool acquire timeout | Không chờ connection vô hạn |
| TCP connect/TLS/read timeout | Không giữ resources quá lâu |
| Overall deadline | Bao gồm DNS, redirect, retry và body download |
| Max redirects/hops | Ngăn loops/permission bypass |
| Max response bytes/records | Không OOM/exfiltration qua payload lớn |
| Max request URL/headers | Ngăn parser/memory abuse |
| Retry budget | Không tạo amplification vào cùng endpoint |
| Egress bandwidth budget | Ngăn data extraction quá mức |

### 26.1. Retry không được đổi destination policy

Retry có thể re-resolve hostname. Nếu một attempt đầu dùng public IP nhưng attempt sau DNS trả private IP, policy ở resolver/connect phải **từ chối** attempt sau. Đừng cache “hostname đã được cho phép” như một flag vĩnh viễn rồi bỏ mọi IP checks về sau.

### 26.2. Circuit breaker và bulkhead không thay network guard

`CircuitBreaker` chỉ quản lý dependency health; `Bulkhead` quản lý concurrency; `RateLimiter` quản lý tốc độ. Không policy nào tự quyết định remote IP `10.0.0.1` có được phép không. Các policies này **bổ trợ**, không thay URL/IP/egress guards.

### 26.3. Timeout không chứng minh đã ngăn request

Một request bị timeout sau vài giây vẫn có thể đã tới internal target và gây side effects. Với SSRF, mục tiêu bảo mật là **không mở connection trái chính sách**, không phải chỉ “hủy nhanh”.

## 27. Quan sát: phải biết target nào bị chặn và vì sao

Một dashboard nên phân biệt:

| Metric / audit field | Ý nghĩa |
|---|---|
| `outbound.policy.requests.total` | Số logical outbound attempts cần policy |
| `outbound.policy.denied.total{reason}` | Deny do scheme/host/port/IP/redirect/proxy |
| `outbound.dns.answers.count` | Số A/AAAA records mỗi resolution |
| `outbound.dns.mixed_answers.total` | Host trả public + private/special-use |
| `outbound.connect.validated.total` | Kết nối đã qua guard |
| `outbound.socket.remote_family` | IPv4 hoặc IPv6 |
| `outbound.redirect.denied.total` | Redirect vi phạm |
| `outbound.proxy.bypass.detected` | Có direct connect trái chính sách |
| `outbound.blocked.metadata.total` | Lượt đòi truy cập cloud metadata |
| `outbound.http.timeouts.total` | Timeout theo giai đoạn |
| `outbound.response.size.rejected` | Response quá lớn |
| `outbound.policy.version` | Version của ruleset hiện hành |

Tên metric là **đề xuất**, không phải mặc định của Java/Spring. Không đặt raw URL, path, query, user ID, access token hoặc raw hostname do attacker điều khiển làm high-cardinality metrics labels. Audit logs có thể lưu hostname đã sanitize/hash theo chính sách bảo mật và correlation ID; IP addresses nội bộ cũng là thông tin cần giới hạn truy cập.

### 27.1. Một số tín hiệu cảnh báo

- Nhiều request bị deny do loopback/metadata từ cùng feature → khả năng abuse, cần rate limit/user review.
- Host vốn public bỗng trả private IP → DNS misconfiguration/split horizon hoặc DNS rebinding attempt.
- Redirect sang different origin tăng đột biến.
- Proxy CONNECT request tới private ranges ngoài policy.
- Outbound HTTP attempts tăng nhưng user operations không tăng → retry amplification/bot abuse.
- Nhiều DNS query failures sau deploy → resolver/cert/egress configuration issue, không hạ security policy để “cho chạy”.

### 27.2. Đừng ghi toàn bộ DNS answers công khai trong mọi log

Raw domain names có thể chứa tenant/user data; DNS answers cũng có thể lộ IP topology. Dùng metrics theo loại IP family và deny reasons; chỉ bật debugging có kiểm soát khi incident response yêu cầu.

## 28. Những sự cố thực tế và cách phân tích

### 28.1. Chỉ chặn localhost bằng chuỗi

**Triệu chứng:** team dùng `url.contains("localhost")` nhưng vẫn có requests tới internal endpoints.

**Nguyên nhân:** IP literals/hostname aliases, IPv6, DNS hoặc redirects khác nhau. Regex text không đại diện network destination.

**Khắc phục:** strict URI/hostname allowlist, IP policy ở connect boundary và egress firewall.

### 28.2. Validation lookup khác transport lookup

**Triệu chứng:** log ở preflight DNS cho thấy public IP nhưng network logs thấy socket tới RFC1918.

**Nguyên nhân:** DNS rebinding hoặc transport/proxy resolve lại hostname sau check.

**Khắc phục:** dùng resolver của connection operator trả **chỉ validated addresses** hoặc egress proxy thực thi policy. Test controlled DNS flip.

### 28.3. WebClient guard có tác dụng khi direct, mất tác dụng qua proxy

**Triệu chứng:** custom Netty resolver luôn log public addresses trong môi trường test, nhưng production qua proxy thì có request đến private IP.

**Nguyên nhân:** target DNS resolution nằm ở proxy. Client-local guard không kiểm soát proxy's outgoing socket.

**Khắc phục:** enforce ở proxy connect boundary; chặn bypass bằng network policy; test direct/CONNECT/HTTPS proxy paths.

### 28.4. Docker/Kubernetes hostname public trở thành private IP

**Triệu chứng:** hostname được allowlist nhưng trả address nội bộ khi chạy trong một cluster khác.

**Nguyên nhân:** split-horizon DNS, service discovery hoặc resolver search domain khác.

**Khắc phục:** kiểm final IP mỗi connect, tách approved internal partner policy khỏi generic public-only fetch; không cho fallback sang arbitrary private subnet.

### 28.5. Hệ thống chặn IPv4 nhưng bỏ IPv6

**Triệu chứng:** endpoint metadata/loopback vẫn reachable qua IPv6.

**Nguyên nhân:** validator chỉ kiểm `Inet4Address`, fail-open cho `Inet6Address` hoặc bỏ qua IPv4-mapped addresses.

**Khắc phục:** default deny unknown family, áp full IPv6 + translation policy và chặn cả dual-stack egress.

### 28.6. Redirect làm rò bearer token

**Triệu chứng:** URI ban đầu hợp lệ, nhưng request thứ hai được gửi tới origin khác kèm `Authorization`.

**Nguyên nhân:** automatic redirect và default credentials từ HTTP client/filter không được scope theo origin.

**Khắc phục:** disable redirects hoặc revalidate mỗi hop, không copy auth headers qua origin lạ, client riêng cho partner.

### 28.7. IP literal được “pin” nhưng TLS verification bị tắt

**Triệu chứng:** team đổi URI thành IP rồi dùng trust-all để cho handshake qua.

**Nguyên nhân:** hostname certificate không còn khớp địa chỉ IP trong URI.

**Khắc phục:** chọn transport cho phép pin connection address trong khi giữ original hostname cho SNI, TLS validation và HTTP authority; hoặc dùng egress proxy được phê duyệt. Không disable server verification.

### 28.8. Internal API hợp lệ bị chặn bởi public-only policy

**Triệu chứng:** inventory API được phê duyệt dùng RFC1918 nhưng generic public-IP guard từ chối.

**Nguyên nhân:** không phân chia chính sách theo business function.

**Khắc phục:** tạo **dedicated internal connector** với exact host/CIDR/port/mTLS/permissions allowlist và network policy riêng. Không mở mọi RFC1918 addresses cho generic URL-fetcher.

## 29. Kiểm thử input parser và IP/CIDR classification

Một URL validator không nên được coi là hoàn thành nếu chỉ thử `https://partner.example.invalid`.

### 29.1. Ma trận URI nên có

| Đầu vào kiểm thử | Kết quả kỳ vọng với fixed-partner policy |
|---|---|
| `https://media.partner.example.invalid/assets/42` | Cho phép qua lớp URI; còn phải check DNS/IP |
| `http://media.partner.example.invalid` | Từ chối: scheme |
| `https://other.example.invalid` | Từ chối: hostname |
| `https://media.partner.example.invalid:8443` | Từ chối: port |
| `https://media.partner.example.invalid:443` | Có thể cho phép nếu policy chấp nhận explicit 443 |
| `https://user:pass@media.partner.example.invalid` | Từ chối: userinfo |
| `https://media.partner.example.invalid/path#fragment` | Từ chối hoặc loại fragment theo contract; ví dụ trên deny |
| `https://127.0.0.1/` | Từ chối: IP literal không thuộc allowlist |
| `https://[::1]/` | Từ chối: IPv6 loopback |
| `https://media.partner.example.invalid./` | Từ chối theo strict canonical format hiện tại |
| `https://MEDIA.PARTNER.EXAMPLE.INVALID` | Từ chối theo strict lowercase hiện tại, hoặc canonicalize trước theo policy sản xuất |
| `https://media.partner.example.invalid.evil.invalid` | Từ chối: không exact match |
| URL có control char, percent-encoded authority bất thường | Từ chối |
| Relative URI hoặc URI thiếu host | Từ chối nếu API nhận full URL |
| `file:`, `jar:`, `ftp:`, `gopher:` | Từ chối: scheme |
| IPv6 zone identifier trong authority | Từ chối cho generic public fetch |
| Redirect 302 tới host khác | Từ chối khi auto redirects disabled |
| Redirect chain lặp | Dừng trong hop budget nếu business cho redirect |

**Quan trọng:** kết quả “cho phép qua lớp URI” **chưa là phê duyệt network connection**. Bảng phải có integration tests khẳng định DNS/connect enforcement.

### 29.2. IP classification tests

Tạo bộ test từ IANA registries và network-specific policies:

- IPv4 private: `10/8`, `172.16/12`, `192.168/16`.
- IPv4 loopback, link-local, shared/CGNAT, benchmarking, multicast, limited broadcast, documentation.
- IPv6 `::1`, `::`, `fc00::/7`, `fe80::/10`, `ff00::/8`, documentation.
- IPv4-mapped forms với embedded private/loopback IPv4.
- NAT64/6to4 nếu môi trường cho phép và có policy tương ứng.
- Dual stack A+AAAA cùng public, cùng private, và hỗn hợp.
- CIDR boundary: địa chỉ đầu/cuối trong prefix, địa chỉ kề ngoài prefix, `/0`, `/32`, `/128`, sai family.
- Không thể resolve, answer empty, tên host nằm ngoài allowlist.
- Policy deny-by-default khi parser gặp input không hỗ trợ hoặc địa chỉ đặc biệt chưa được phân loại.

Với production public-only policy, documentation ranges `192.0.2/24`/`198.51.100/24`/`203.0.113/24` **không được allow**. Nếu dùng địa chỉ documentation làm dữ liệu test, ghi rõ chúng chỉ là **simulated addresses**, không thực hiện connection ra Internet tới các địa chỉ này.

### 29.3. Test prefix helper độc lập

```java
@Test
void cidrMatchesByBytes() throws Exception {
    Cidr privateNet = new Cidr(
        new byte[] {10, 42, 8, 0}, 24);

    assertTrue(privateNet.contains(
        InetAddress.getByAddress(
            new byte[] {10, 42, 8, 15})));

    assertFalse(privateNet.contains(
        InetAddress.getByAddress(
            new byte[] {10, 42, 9, 15})));

    assertFalse(privateNet.contains(
        InetAddress.getByAddress(new byte[16])));
}
```

Ví dụ chỉ test `CIDR.contains`, không chứng minh classifier có đầy đủ dải IANA. Dùng `InetAddress.getByAddress` với bytes test để không tạo DNS lookup trong unit tests.

## 30. Kiểm thử DNS rebinding và thời điểm connect

### 30.1. Cần một DNS resolver giả có thể điều khiển

Một test fixture có thể triển khai `DnsResolver` trả các kết quả được lập trình trước:

```java
final class ScriptedDnsResolver implements DnsResolver {
    private final Queue<InetAddress[]> answers =
        new ArrayDeque<>();

    void enqueue(InetAddress... addresses) {
        answers.add(addresses.clone());
    }

    @Override
    public InetAddress[] resolve(String host)
            throws UnknownHostException {
        InetAddress[] next = answers.poll();
        if (next == null) {
            throw new UnknownHostException("No test answer");
        }
        return next.clone();
    }

    @Override
    public String resolveCanonicalHostname(
            String host) throws UnknownHostException {
        return host;
    }
}
```

**Fixture trên chỉ dùng trong unit/integration test**; nó không có synchronized/thread-safe queue và không phải production resolver. Cho production, `GuardedDnsResolver` ở mục 15 phải bọc resolver thật, kiểm all candidates, và được cài trong connection manager thực.

### 30.2. Bốn kịch bản bắt buộc

| DNS answer lần đầu | DNS answer kế tiếp | Kiến trúc test | Kết quả mong đợi |
|---|---|---|---|
| Địa chỉ được policy test cho phép | Private/loopback bị từ chối | Preflight check vs HTTP resolver tách rời | Test minh họa **lỗi** preflight-only design |
| Địa chỉ được phép | Private/loopback | Guarded connect-time resolver | Connection mới bị từ chối, không có request |
| A public + AAAA private | Cùng một resolve | Guarded resolver | Reject cả tập |
| Address hợp lệ trong test | Address hợp lệ trong test | Guarded resolver | HTTP request tới server test thành công |
| Empty DNS set | N/A | Guarded resolver | Fail closed |
| DNS timeout/failure | N/A | Transport + overall deadline | Không fallback sang network không kiểm |
| Public khi attempt 1 | Private khi retry attempt 2 | Retry qua guarded resolver | Attempt 2 bị chặn |
| Host đã allowlist | Redirect tới private host | Redirect policy | Không phát request tới private target |

### 30.3. Assert bằng request count ở server

Kiểm thử nên thu thập **số HTTP requests thực sự tới server stub**, không chỉ xem log “validator rejected”.

Ví dụ quy trình:

1. Một `MockWebServer`/WireMock HTTPS hoặc HTTP server test được điều khiển trong môi trường CI.
2. Dùng test resolver trả địa chỉ loopback của fixture và policy **chỉ trong test** cho phép loopback của fixture.
3. Assert request tới stub có original Host/TLS authority đúng với contract.
4. Đổi resolver trả private/loopback không được policy hiện tại cho phép.
5. Buộc mở connection mới (tránh pool reuse làm thay đổi mục tiêu test).
6. Assert client fail trước network, server không ghi request mới.
7. Test thêm redirect/retry để chắc chắn mọi attempt/hop đi qua guard.

**Không** thực hiện test bằng cách gọi thật các API nội bộ hoặc cloud instance metadata. Dùng loopback fixture nằm dưới quyền kiểm soát của test, hoặc network namespaces/container test chuyên biệt; giới hạn egress test để không vô tình phát requests ra ngoài.

### 30.4. Test connect TOCTOU thay vì chỉ unit test DNS

Một test chỉ assert `getAllByName` trả `127.0.0.1` và validator từ chối **không chứng minh** HTTP transport dùng cùng resolver. Cần một test dựng client với **chính connection manager/connector trong production** và quan sát remote address/server fixture. Một implementation có thể gọi custom resolver ở precheck rồi sau đó connect vẫn dùng system DNS — test phân tầng sẽ bắt được sự lệch này.

## 31. Integration test redirect, proxy và TLS

### 31.1. Redirect

Tạo server A trả `302 Location: http://127.0.0.1:port` hoặc một IP thuộc vùng test không được phép; server B đếm số requests. Khi redirect disabled:

- Caller nhận 3xx theo contract hoặc một domain exception.
- Server B nhận **0 request**.
- Không có token/headers được gửi tới B.
- Tổng timeout/response size budget vẫn có hiệu lực.

Khi business cho phép redirect, mỗi hop phải gọi cùng validation, và test cả redirect từ HTTPS sang HTTP, absolute/relative URLs, Unicode authority, max hops/cycles.

### 31.2. Proxy

Tạo proxy stub có thể đếm `CONNECT` và quyết định target. Test:

- Proxy từ chối destination private/special-use dù client-local URL validator pass.
- App network policy không cho direct bypass khi `NO_PROXY` hoặc `nonProxyHosts` trùng host.
- Proxy DNS answer đổi giữa requests, policy của proxy kiểm ở connect.
- HTTPS proxy/CONNECT tunnel preserves TLS SNI/hostname verification.
- Proxy 407 được báo đúng lỗi proxy auth, không nhầm 401 từ target.

### 31.3. TLS pin IP nhưng vẫn kiểm hostname

Trong một test HTTPS với CA và DNS test do bạn sở hữu, connect tới một validated socket address nhưng giữ original hostname cho TLS verification. Assert certificate SAN khớp hostname thì handshake thành công, SAN mismatch thì fail.

**Không** thêm trust-all hoặc hostname verifier luôn đúng chỉ để làm test pass. Bằng chứng bảo mật cần đo **hai điều kiện độc lập**: IP thuộc allowed network và TLS peer có đúng danh tính hostname.

### 31.4. HTTP/2 và connection coalescing

HTTP/2 có nhiều streams trên một TLS connection. Một số HTTP stacks có connection coalescing/alt service behavior, có thể ảnh hưởng việc mở connection tới host khác được certificate bao phủ. Cần kiểm tra route/origin policy ở **từng request**, đồng thời xác minh connection reuse không biến thành cách bỏ qua destination check cho một host mới.

Nếu application chỉ có adapter một partner, tắt/giới hạn cross-origin coalescing theo backend khi cần. Không lấy socket count làm bằng chứng chỉ có một protected resource được truy cập.

## 32. Ma trận đánh giá các lớp phòng thủ

| Đối sách | Chặn URL không đúng host | Chặn private IP | Chặn DNS rebinding | Chặn redirect SSRF | Chống bypass HTTP library |
|---|---|---|---|---|---|
| Regex deny `localhost` | Không tin cậy | Không đầy đủ | Không | Không | Không |
| Parse URI + exact host allowlist | Có | Không tự động | Không | Chỉ nếu mỗi hop revalidate | Không |
| Preflight `getAllByName` | Có thể hỗ trợ | Kiểm được một lần | **Không bảo đảm** | Không | Không |
| Guard trong actual DNS/connect resolver | Kết hợp host policy | Có nếu classifier đúng | Có trên các sockets đi qua guard | Nếu từng hop đi qua guard | Chỉ trong client đã cấu hình |
| Disable redirects | Không | Không | Không | Có cho auto-hop | Không |
| Egress proxy enforce final IP | Nếu proxy có host policy | Có | Có khi check lúc connect | Có nếu mọi hops qua proxy | Có nếu network chặn bypass |
| Network egress deny-by-default | Theo route/network policy | Có | Có ở mức reachable destinations | Có ở network boundary | Có, kể cả client khác |
| TLS certificate/hostname verification | Xác minh peer TLS | Không phải IP classifier | Không thay policy | Giảm MITM, không chặn hop | Không tự ngăn private connect |
| Resource quotas/deadline | Không | Không | Không | Giới hạn tác hại | Chỉ giảm resource exhaustion |

**Kết luận từ ma trận:** phương án an toàn cao thường là **positive host/scheme/port allowlist + connect-time IP enforcement + disable/revalidate redirects + network egress guard + scoped credentials**. Một kỹ thuật đơn lẻ không đủ trong mọi deployment.

## 33. Checklist triển khai production

- [ ] Đã liệt kê mọi outbound sinks: RestClient, WebClient, JDK, Feign, renderers, SDKs, webhook/URL fetchers.
- [ ] Chỉ nhận URL từ người dùng khi thật sự cần; ưu tiên ID → fixed partner endpoint.
- [ ] Có policy riêng theo chức năng, tenant và trust boundary; không dùng một global HTTP fetcher quá quyền.
- [ ] Parse URI bằng thư viện tin cậy, không tự dựa vào regex blacklist.
- [ ] Chỉ cho phép đúng scheme/hostname/port; không cho userinfo/fragment/authority bất thường.
- [ ] Host allowlist so sánh exact canonical name, không dùng substring/suffix mù.
- [ ] IDN/IPv6/numeric host variants được chuẩn hóa hoặc từ chối nhất quán.
- [ ] Kiểm cả A và AAAA, tất cả candidate addresses, không chỉ `getByName` đầu tiên.
- [ ] Đã có IANA special-purpose policy và organization private ranges cập nhật.
- [ ] Có test `100.64/10`, `198.18/15`, RFC1918, loopback/link-local/metadata và IPv6 ULA.
- [ ] Có chính sách cho IPv4-mapped IPv6, NAT64/translation và IPv6 zone IDs.
- [ ] DNS/IP validation nằm ở actual connect resolver hoặc egress proxy, không chỉ preflight.
- [ ] Nếu client có custom resolver, không có second unchecked lookup/fallback.
- [ ] Dùng HTTPS với TLS chain + hostname verification; không trust-all để pin IP.
- [ ] Redirects disabled hoặc revalidate **mọi hop** và giới hạn hop count.
- [ ] Không forward Authorization, cookies, API keys sang arbitrary origins.
- [ ] Proxy CONNECT/HTTPS proxy/TLS inspection được mô tả rõ; kiểm điểm nào thực hiện DNS.
- [ ] Network policy chặn direct bypass, IPv4/IPv6 private/metadata và những routes không phép.
- [ ] Cloud metadata access và workload IAM permissions đã được giảm tối đa.
- [ ] API nội bộ hợp lệ có dedicated allowlist host/CIDR/port/mTLS; không mở toàn bộ RFC1918.
- [ ] HTTP client pools được tách theo trust boundary, chính sách thay đổi thì drain phù hợp.
- [ ] Timeouts DNS/acquire/connect/TLS/read và overall deadline được thiết lập.
- [ ] Retry budgets không làm bypass IP policy trên attempt kế tiếp.
- [ ] Response bytes/content type được giới hạn, không relay raw internal responses.
- [ ] Có tenant/user rate limiting, bulkhead và network egress quota.
- [ ] Logs/metrics không ghi raw tokens, user URLs hay secrets thành tags.
- [ ] Có test parser fuzzing, DNS mixed A/AAAA, DNS flip và IP literal variants.
- [ ] Có integration tests actual connection bằng guarded resolver/gateway.
- [ ] Có redirect/CONNECT/proxy bypass/TLS verification tests.
- [ ] Quy trình phản ứng sự cố có audit trail, policy version và egress firewall logs.

## 34. Câu hỏi và bài tập tự kiểm tra

1. Vì sao SSRF là vấn đề **quyền truy cập mạng** chứ không chỉ “URL xấu”?
2. Một hostname nằm trong allowlist có thể trả private IP không? Đối sách nào cần thêm?
3. DNS rebinding khác một DNS answer private ngay từ đầu ở điểm nào?
4. Vì sao hai lần DNS lookup độc lập dẫn đến TOCTOU?
5. Tại sao `InetAddress.getAllByName` trước `HttpClient.send` không đủ làm security boundary?
6. Làm sao ràng buộc socket destination với IP đã được duyệt mà vẫn giữ TLS hostname verification?
7. Vì sao `isSiteLocalAddress() == false` không có nghĩa IP an toàn?
8. Kể tên các prefix IPv4 special-use ngoài RFC1918 cần xem xét.
9. IPv6 `fc00::/7`, `fe80::/10` và `::1/128` khác gì?
10. Vì sao IPv4-mapped IPv6 hoặc NAT64 cần policy riêng?
11. Nếu A record public nhưng AAAA record private, nên làm gì theo strict policy?
12. `Host` header và TLS SNI có nhất thiết là socket IP không?
13. Redirect 302 có thể làm mất hiệu lực URI check ban đầu như thế nào?
14. Vì sao tắt automatic redirects là mặc định tốt cho SSRF-sensitive HTTP clients?
15. `ProxySelector` của JDK HttpClient khác custom connect-time DNS resolver như thế nào?
16. Vì sao Apache `PoolingHttpClientConnectionManagerBuilder.setDnsResolver` hữu ích cho đường direct?
17. Khi outbound qua CONNECT proxy, ai cần kiểm IP đích: client hay proxy hay cả hai?
18. Vì sao Reactor Netty `cacheMaxTimeToLive` không phải SSRF protection?
19. Một HTTP/2 connection có thể phục vụ nhiều streams; điều này ảnh hưởng kiểm soát host/identity gì?
20. Cloud metadata `169.254.169.254` thuộc range nào, và còn endpoint IPv6 nào cần xét?
21. Vì sao network egress firewall cần cả IPv4 và IPv6 policies?
22. API inventory nội bộ hợp lệ có thể được phép như thế nào mà không mở toàn bộ mạng private?
23. Tại sao token mặc định của RestClient/WebClient không nên gắn vào arbitrary URLs?
24. Hãy thiết kế test DNS public lần đầu, private lần sau và assert **không có socket** mở tới target bị cấm.
25. Cần thông tin nào để chứng minh custom DNS guard đã chạy ở connect path thực tế?
26. Nếu proxy dùng DNS của proxy, vì sao validator của JVM có thể thấy IP khác?
27. Tại sao timeout nhanh không phải bằng chứng ngăn SSRF thành công?
28. Một HTML-to-PDF renderer có thể phát outbound HTTP requests ở những điểm nào?
29. Khi DNS policy thay đổi, tại sao connection pool cũ cần được xem xét?
30. Hãy thiết kế policy cho dịch vụ preview ảnh chỉ được tải từ CDN đối tác và không có quyền truy cập internal services.

## 35. Tài liệu chính thức và tiêu chuẩn

- **OWASP — Server Side Request Forgery Prevention Cheat Sheet:** hostname/IP allowlisting, validation, DNS, redirect, network segmentation và metadata. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — SSRF Bible (appendix):** minh họa các vấn đề DNS, redirect, parsing discrepancies; chỉ dùng trong threat modeling/authorized testing. https://cheatsheetseries.owasp.org/assets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet_SSRF_Bible.pdf
- **IANA — IPv4 Special-Purpose Address Space:** các special-use prefixes được cập nhật. https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml
- **IANA — IPv6 Special-Purpose Address Space:** ULA, link-local, documentation, mapped và special-use IPv6 prefixes. https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml
- **RFC 1918 — Address Allocation for Private Internets:** RFC1918 prefixes. https://www.rfc-editor.org/rfc/rfc1918
- **RFC 6598 — Shared Address Space:** `100.64.0.0/10`. https://www.rfc-editor.org/rfc/rfc6598
- **RFC 6890 — Special-Purpose IP Address Registries:** semantics special-purpose blocks. https://www.rfc-editor.org/rfc/rfc6890
- **RFC 4193 — Unique Local IPv6 Addresses:** `fc00::/7`. https://www.rfc-editor.org/rfc/rfc4193
- **RFC 4291 — IPv6 Addressing Architecture:** IPv6 loopback, link-local, mapped addresses. https://www.rfc-editor.org/rfc/rfc4291
- **RFC 6052 — IPv6 Addressing of IPv4/IPv6 Translators:** IPv4-embedded IPv6 prefixes và NAT64. https://www.rfc-editor.org/rfc/rfc6052
- **Java SE 17 — InetAddress:** lookup/caching, address categories và getAllByName. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html
- **Java SE 17 — HttpClient/Builder:** redirects, ProxySelector, TLS và timeout configuration. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Apache HttpClient 5.6 — DnsResolver:** `resolve`, `resolveCanonicalHostname` và overload with port. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/DnsResolver.html
- **Apache HttpClient 5.6 — PoolingHttpClientConnectionManagerBuilder:** `setDnsResolver`, pool connection policy. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **Spring Framework — RestClient:** `ClientHttpRequestFactory` và response processing. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** `ClientHttpConnector`, request/filter/response handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Reactor Netty — HTTP Client Reference:** DNS resolver configuration, proxy resolution, redirects, TLS và pooling. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **AWS EC2 — Instance Metadata Service:** IMDS endpoints, IMDSv2 và IPv6 metadata. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html
- **AWS EC2 — Limit access to IMDS:** host/network restrictions và caveats. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-metadata-limiting-access.html

**Ghi nhớ:** Kiểm soát SSRF không phải chỉ nhìn `https://...` và hỏi DNS một lần. Cần **URI/host/port allowlist**, phân loại **mọi IPv4/IPv6 candidates**, và buộc **socket thực tế** chỉ kết nối tới địa chỉ được phép — hoặc đặt kiểm tra ở **egress proxy/gateway không thể bypass**. Redirect, retry, DNS rebinding, IPv4-mapped/IPv6, proxy DNS và connection reuse phải nằm trong mô hình kiểm thử. Kết hợp với TLS hostname verification, scoped credentials, response limits và network deny-by-default để generic HTTP client không trở thành cầu nối vào mạng nội bộ.
