# SSRF khi ứng dụng nhận URL từ dữ liệu bên ngoài

## 1. SSRF xuất hiện trong HTTP client tích hợp dịch vụ như thế nào?

Trong chương **Bảo mật đầu ra** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chúng ta thiết kế HTTP client tin cậy: xây URI, header, method, request body, phân loại response/lỗi, timeout, retry, kết nối và quan sát. Một mối nguy đặc biệt xuất hiện khi **URL đích không hoàn toàn do ứng dụng kiểm soát** mà đến từ người dùng, webhook, đối tác, hàng đợi, bản ghi database, file CSV hoặc phản hồi của một dịch vụ khác.

**Server-Side Request Forgery (SSRF)** là tình huống kẻ tấn công khiến server gửi một yêu cầu mạng tới đích ngoài ý định của nhà phát triển. Quyền gửi request là quyền của **server**, nên một URL bất thường có thể khiến ứng dụng truy cập những tài nguyên mà trình duyệt hoặc máy của người dùng không được phép chạm đến.

Ví dụ ứng dụng cung cấp endpoint:

~~~http
POST /v1/documents/import HTTP/1.1
Content-Type: application/json

{"sourceUrl":"https://files.partner.example/catalog.csv"}
~~~

Sau khi nhận input, service làm:

~~~java
String rawUrl = command.sourceUrl();
HttpRequest request = HttpRequest.newBuilder(URI.create(rawUrl))
        .GET()
        .build();
HttpResponse<String> response =
        httpClient.send(request, HttpResponse.BodyHandlers.ofString());
~~~

Nếu URL được dùng nguyên xi, attacker có thể chọn địa chỉ nội bộ, loopback hoặc metadata service của môi trường chạy server. Nếu HTTP client tự follow redirects, ngay cả URL khởi đầu trông hợp lệ cũng có thể chuyển đến đích bị cấm.

**SSRF không nhất thiết cần khai thác một lỗi của thư viện HTTP.** Chỉ cần ứng dụng trao quyền chọn destination cho input không đáng tin cậy mà không ràng buộc quyền truy cập mạng tương ứng.

### 1.1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Nhận ra SSRF ở các chức năng fetch URL, preview link, import từ URL, proxy hình ảnh, callback/webhook và tích hợp tài liệu.
2. Phân biệt **URL từ dữ liệu bên ngoài**, **destination được phép** và **địa chỉ IP mà socket thực sự kết nối**.
3. Hiểu tại sao kiểm tra chuỗi URL, denylist vài địa chỉ hoặc chỉ xác minh DNS một lần là không đủ.
4. Thiết kế allowlist, kiểm soát redirect, DNS rebinding, IPv4/IPv6 và network egress theo nhiều lớp.
5. Triển khai HTTP clients JDK, Spring RestClient/WebClient với target cố định hoặc có chính sách nghiêm ngặt.
6. Bảo vệ API key, Bearer token, cookie và request context khỏi bị gửi sang origin khác.
7. Test SSRF có kiểm soát và quan sát lỗi bảo mật mà không chủ động kết nối tới metadata/internal production.

## 2. Mô hình tin cậy: input chỉ là dữ liệu, không phải quyền truy cập mạng

Một URL có nhiều ý nghĩa hơn một chuỗi văn bản: scheme, user info, hostname, port, path, query và fragment có thể ảnh hưởng destination hoặc hành vi của thư viện.

~~~mermaid
flowchart LR
    A["Nguồn không tin cậy: user, queue, CSV, webhook"] --> B["Application HTTP fetcher"]
    B --> C["DNS/proxy/transport"]
    C --> D["Public API được phép"]
    C --> E["Private API"]
    C --> F["Localhost / admin port"]
    C --> G["Cloud metadata"]
    C --> H["Service mesh / control plane"]
    E:::risk
    F:::risk
    G:::risk
    H:::risk
    classDef risk fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
~~~

Trong sơ đồ, application fetcher đang nắm quyền truy cập mạng của service. Khi URL được quyết định bởi external input, attacker có thể thử lợi dụng quyền đó.

**Ranh giới tin cậy cần giữ:** người dùng được phép chọn một tài nguyên hợp lệ **trong tập đích đã được ủy quyền**, không được tùy ý quyết định địa chỉ mạng mà workload sẽ kết nối.

### 2.1. Data flow cần kiểm tra

| Nguồn URL | Ví dụ chức năng | Vì sao không đáng tin cậy |
| --- | --- | --- |
| HTTP request body | `sourceUrl` khi import | Người dùng trực tiếp chọn đích |
| Query parameter | `?imageUrl=...` | Giá trị từ browser/API caller |
| Header | `X-Callback-URL` | Dễ bị điều khiển hoặc giả mạo |
| Database row | External integration record | Dữ liệu lưu trước đó vẫn có thể do attacker ghi |
| Queue message | `download_link` | Producer có thể bị lỗi hoặc bị chiếm quyền |
| Webhook payload | `receiptUrl` | Đối tác có thể bị giả mạo hoặc gửi dữ liệu lỗi |
| Redirect Location | HTTP 301/302/307/308 | Server phía ngoài có thể chọn target tiếp theo |
| HTML/XML/JSON reference | URL hình ảnh, stylesheet, schema | Parser/library có thể tự fetch ngoài dự kiến |

Dữ liệu “đã nằm trong database” không tự biến thành trusted input. Validator phải chạy ở đúng thời điểm request được thực thi, và kết nối thực vẫn phải tuân thủ network policy.

### 2.2. Hậu quả thực tế

SSRF có thể gây:

- Đọc thông tin ở các endpoint chỉ mở cho máy nội bộ.
- Truy cập cloud instance metadata hoặc workload identity credentials nếu hạ tầng cho phép.
- Gửi request tới admin/control-plane endpoint hoặc service nội bộ.
- Quét mạng/port thông qua status, latency hoặc error differences.
- Gửi dữ liệu nội bộ ra một endpoint bên ngoài nếu ứng dụng làm URL proxy với headers/body nhạy cảm.
- Chiếm tài nguyên bằng download vô hạn, response rất lớn, slowloris hoặc redirect loops.
- Kết hợp với các lỗi khác để thay đổi trạng thái nội bộ.

Không phải mọi SSRF đều dẫn đến lộ credential; mức độ thiệt hại phụ thuộc quyền mạng, HTTP method, header, response handling và kiểm soát ở đích.

## 3. Hai mô hình nhu cầu: chọn từ danh sách hay thực sự fetch URL bất kỳ?

Đây là quyết định thiết kế quan trọng nhất.

### 3.1. Mô hình A: ứng dụng biết trước các upstream — nên chọn

Nếu chức năng chỉ cần gọi Catalog, Billing hoặc Shipping đã tích hợp, **không nhận full URL** từ bên ngoài. Nhận định danh nghiệp vụ rồi tự xây request từ cấu hình tin cậy:

~~~json
{
  "provider": "CATALOG",
  "itemCode": "SKU_17"
}
~~~

Ứng dụng ánh xạ `CATALOG` tới base URI do deployment quản lý, sau đó tạo path template đã biết. Người dùng không có quyền đổi scheme, host, port, proxy hay redirect policy.

### 3.2. Mô hình B: sản phẩm bắt buộc fetch URL do người dùng cung cấp

Ví dụ một dịch vụ render preview cho mọi website public. Không thể chỉ dùng một danh sách hostname ngắn. Khi đó, không đủ kiểm tra `https` và “IP không private”. Cần **dedicated outbound fetcher** với:

- Chỉ hỗ trợ các protocol thật sự cần thiết.
- URL parser và canonicalization nhất quán.
- Kiểm soát DNS answer và **IP mà kết nối thực sự tới**.
- Egress proxy hoặc firewall chỉ cho đường đi được phép.
- Redirect policy, redirect count và kiểm tra lại **từng hop**.
- Credential isolation, không forward Authorization/Cookie của request caller.
- Response size/time/concurrency limits.
- Giám sát abuse, quotas, network telemetry và isolation khi có sự cố.

Nếu không có cách ràng buộc DNS-to-connect và egress đủ mạnh, **không cung cấp tính năng fetch URL tùy ý**.

### 3.3. Ma trận lựa chọn

| Nhu cầu | API đầu vào đề xuất | Mức kiểm soát |
| --- | --- | --- |
| Gọi Catalog chính thức | `sku` / `providerId` | Fixed client, origin cố định |
| Gửi đơn hàng đến Billing | `invoiceId` | Server chọn endpoint theo config |
| Download từ vài vendor | `vendorId` + `resourceId` | Exact host allowlist + egress |
| Link preview cho Internet | Full URL | Dedicated hardened URL fetcher |
| Kiểm thử kết nối tới arbitrary host | Host/IP | Chỉ trong công cụ quản trị cô lập, ACL và audit |
| Callback tới URL khách hàng | Full URL | Outbound webhook gateway riêng, xác minh ownership/policy |

**Cho phép chọn provider bằng enum không đồng nghĩa an toàn tuyệt đối** nếu record cấu hình provider có thể bị attacker thay đổi. Ownership, review và egress policy vẫn cần.

## 4. Chuỗi tấn công SSRF điển hình

Ví dụ tình huống minh họa:

~~~mermaid
sequenceDiagram
    participant User as Caller bên ngoài
    participant App as Import Service
    participant DNS as DNS resolver
    participant Target as Internal endpoint
    User->>App: Import từ URL do user chọn
    App->>App: Parse URL, không kiểm soát destination
    App->>DNS: Resolve hostname
    DNS-->>App: Địa chỉ nội bộ
    App->>Target: GET với quyền mạng của server
    Target-->>App: Internal response
    App-->>User: Proxy nội dung hoặc lỗi/latency
~~~

Ngay cả khi response không được trả trực tiếp về cho caller, SSRF có thể là *blind SSRF*: attacker suy đoán trạng thái bằng response time, error behavior hoặc out-of-band callback do một điểm đích tạo ra.

### 4.1. Những kiểu đầu vào dễ bị lạm dụng

- URL literal tới `localhost`/loopback.
- URL trỏ tới một host public nhưng DNS trả private address.
- URL ban đầu được phép rồi redirect vào địa chỉ bị cấm.
- Hostname hoặc IP được biểu diễn theo nhiều cách khác nhau.
- Protocol handler ngoài HTTP (tùy thư viện).
- URL chứa user info hoặc ký tự phân cách gây nhầm lẫn giữa parser và validator.
- URL của object/file upload chứa một URL thứ hai, khiến code gọi thêm resource ngoài dự kiến.

Tất cả ví dụ URL trong bài chỉ dùng cho học tập và test trong môi trường cô lập; không dùng bài học như danh sách đích để gửi thử trên môi trường bên ngoài.

## 5. URL parsing và canonicalization: không kiểm tra bằng substring

### 5.1. Các thành phần phải xem xét

~~~text
https://user:pass@catalog.partner.example:443/v1/items?id=17#section
|____| |_______| |____________________| |__| |_______| |____| |_____|
scheme   userinfo          host            port    path     query  fragment
~~~

Một validator nên dùng URI parser có semantics xác định, không dựa trên `startsWith("https://trusted.example")` hoặc `contains("trusted.example")`.

Ví dụ check sai:

~~~java
if (input.startsWith("https://catalog.partner.example")) {
    return httpClient.send(HttpRequest.newBuilder(
            URI.create(input)).GET().build(),
            HttpResponse.BodyHandlers.ofString());
}
~~~

Chuỗi có thể bắt đầu giống prefix được phép nhưng **hostname thực tế khác**. Validator phải so riêng parsed hostname và policy.

### 5.2. Những case parser phải nhận diện

| Input minh họa | Bẫy | Kiểm soát |
| --- | --- | --- |
| `https://catalog.partner.example.evil.test/x` | Trusted string là prefix của host | Exact host match |
| `https://catalog.partner.example@evil.test/x` | Host thật nằm sau `@` | Reject user info |
| `https://evil.test/?next=catalog.partner.example` | Host trusted chỉ ở query | Không search substring |
| `https://CATALOG.PARTNER.EXAMPLE/x` | Hostname không phân biệt case | Lowercase ASCII theo locale-neutral |
| `https://catalog.partner.example./x` | Trailing DNS dot | Quy tắc canonical rõ, exact allowlist |
| `https://catalog.partner.example:8443/x` | Port khác | Chỉ cho phép port được xác định |
| `http://catalog.partner.example/x` | Scheme downgrade | Require HTTPS theo policy |
| `https://user:password@catalog.partner.example/x` | Credential embedded | Reject user info |
| `file:///etc/hosts` | Không phải HTTP(S) | Scheme allowlist |
| `//evil.test/x` | Scheme-relative authority | Không tự resolve untrusted URI |
| `https://[::1]/x` | IPv6 literal loopback | Block theo network policy |
| `https://127.0.0.1/x` | IPv4 literal loopback | Không chấp nhận như public URL |
| `https://evil.test/#@trusted.example` | Fragment không ảnh hưởng hostname | Parse authority, không regex |

**Không tự chấp nhận trailing dot hoặc Unicode hostname** chỉ vì nó “trông tương đương”: nếu cần IDN, xác định chính sách IDNA/punycode của thư viện và canonicalize nhất quán trước khi so với allowlist.

### 5.3. Ký tự điều khiển, whitespace, slash và backslash

Từ chối URL có CR, LF, NUL hoặc ký tự điều khiển; tránh parser differentials do whitespace, tab, backslash và percent encoding. Không nên “sửa lỗi” bằng cách trim tùy tiện một input nguy hiểm rồi tiếp tục, trừ khi normalization nằm trong contract đã kiểm thử.

Đối với path và query, dữ liệu chưa tin cậy phải được encode theo **vai trò** của nó: path segment khác query value. Không giải mã path rồi ghép raw slash vào route, và không dùng `URLEncoder` vốn dành cho `application/x-www-form-urlencoded` như bộ encode path segment mặc định.

### 5.4. Không chỉ kiểm tra URL string trước khi gửi

Ngay cả khi `URI.getHost()` xác nhận hostname trong allowlist, DNS có thể resolve hostname đó về IP private, hoặc proxy có thể gửi request đến một destination khác. **URL parsing là lớp đầu; IP/egress policy là lớp khác.**

## 6. Allowlist theo host, scheme, port và route

### 6.1. Cách nên dùng khi upstream cố định

Một policy tốt thường định nghĩa:

- Chỉ `https`.
- Exact host `catalog.partner.example`.
- Port 443 (mặc định hoặc được quy ước rõ).
- Method GET cho read endpoint.
- Path template cố định, ví dụ `/v1/items/{sku}`.
- Không cho URI tuyệt đối từ caller.
- Redirect tắt hoặc chỉ theo explicit allowlist.
- Auth header chỉ gắn cho upstream đó.

**Không so theo suffix thô** như `host.endsWith("partner.example")`: tên `notpartner.example` cũng thỏa điều kiện. Nếu thực sự cần subdomains, so `host.equals(domain) || host.endsWith("." + domain)` sau canonicalization và chỉ khi toàn bộ subdomain namespace được tin cậy. Trong tích hợp cố định, exact hostname an toàn và đơn giản hơn.

### 6.2. Port phải được xem là một phần destination

Cùng host nhưng port khác có thể dẫn tới service quản trị hoặc một ứng dụng hoàn toàn khác. Ví dụ `https://catalog.partner.example:9443` không tự thuộc cùng trust boundary với port 443.

Không quy đổi port tùy ý từ input. Chuẩn hóa port mặc định có quy tắc rõ và so policy với *effective destination*.

### 6.3. URI route cũng cần giới hạn

Host hợp lệ chưa chứng minh mọi path trên host đều phù hợp. Nếu API gateway chứa endpoint nội bộ trên cùng domain, việc nhận full path từ user vẫn có thể gây truy cập trái quyền. Chỉ tạo route từ template đã biết và các biến path/queries đã validate.

## 7. Code an toàn theo thiết kế: nhận resource ID thay vì URL

Ví dụ service có nhiệm vụ lấy trạng thái sản phẩm từ Catalog đã biết. Nó nhận `sku`, không nhận `sourceUrl`.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogGateway {
    private static final String BASE =
            "https://catalog.partner.example";

    private final HttpClient transport;

    public CatalogGateway(HttpClient transport) {
        this.transport = transport;
    }

    public String findItem(String sku)
            throws java.io.IOException, InterruptedException {

        // Một contract ID chặt để không có path separators
        // hoặc query/fragment do caller chèn vào.
        if (sku == null || !sku.matches("[A-Za-z0-9_-]{1,48}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        URI target = URI.create(BASE + "/v1/items/" + sku);
        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = transport.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Catalog HTTP status " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Tạo transport dùng chung với redirect disabled:

~~~java
HttpClient catalogTransport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

**Giới hạn của ví dụ:** Nó loại bỏ URL tùy ý ở request input, nhưng không thay thế TLS certificate validation, DNS/egress protection và xử lý response body lớn. `BodyHandlers.ofString()` thu body vào memory; trong production dùng giới hạn kích thước hoặc streaming body handler và đóng stream đúng cách.

### 7.1. Không lưu chuỗi URL động trong DTO nghiệp vụ

Nếu business chỉ cần `providerId` và `sku`, API contract nên phản ánh đúng điều đó. Việc truyền URL tùy ý vào mọi tầng của ứng dụng là mở rộng quyền không cần thiết và làm cho review bảo mật khó hơn.

## 8. Khi phải nhận URL: validation ở nhiều lớp

Khi nghiệp vụ thực sự yêu cầu arbitrary public URL, pipeline nên gồm:

~~~mermaid
flowchart TD
    A["URL input không tin cậy"] --> B["Strict URI parse, scheme/port/authority policy"]
    B --> C["Domain allowlist hoặc public-fetch policy"]
    C --> D["DNS resolution trong trusted resolver"]
    D --> E["Validate ALL candidate A/AAAA addresses"]
    E --> F["Connect only to approved address, bound to validation"]
    F --> G["Outbound egress firewall/proxy enforcement"]
    G --> H["HTTPS verify original host, SNI/certificate"]
    H --> I{"Redirect?"}
    I -- "Có" --> J["Giới hạn hops và validate lại target"]
    J --> D
    I -- "Không" --> K["Bounded body read, timeout, cleanup"]
    B -. "Không hợp lệ" .-> X["Reject / fail closed"]
    C -. "Không hợp lệ" .-> X
    E -. "Private/internal/untrusted" .-> X
    F -. "Không pin được IP" .-> X
~~~

Một điều kiện thiếu ở tầng quan trọng có thể phá toàn bộ chính sách:

- Check URL nhưng không check IP → DNS rebinding.
- Check IP trước rồi transport tự resolve lại → time-of-check/time-of-use.
- Check initial URL nhưng tự follow redirect → bypass.
- Check proxy URL nhưng proxy tự resolve không có egress policy → bypass.
- Check IPv4 nhưng bỏ IPv6/NAT64/mapped addresses → bypass.
- Check destination nhưng cho gửi credential/request body của caller → lộ dữ liệu.

**Fail closed:** nếu không kiểm tra được điểm kết nối thật thì không tiếp tục request.

## 9. DNS rebinding và TOCTOU: vấn đề ở khoảng cách giữa kiểm tra và kết nối

DNS rebinding có thể xảy ra khi hostname attacker kiểm soát ban đầu resolve tới public IP để vượt validator, nhưng về sau resolve tới loopback/private IP ngay trước lúc transport kết nối.

~~~mermaid
sequenceDiagram
    participant App as Application validator
    participant DNS as DNS
    participant Client as HTTP transport
    participant Target as Internal address
    App->>DNS: Lookup domain.test (validation)
    DNS-->>App: Public IP
    App->>App: Approve
    App->>Client: send(https://domain.test/x)
    Client->>DNS: Lookup domain.test AGAIN
    DNS-->>Client: Private IP
    Client->>Target: TCP connect to private IP
    Target-->>Client: Internal response
~~~

### 9.1. Vì sao đoạn code này chưa an toàn?

~~~java
// Anti-pattern: chỉ check DNS trước rồi gửi URL nguyên gốc.
InetAddress[] addresses = InetAddress.getAllByName(uri.getHost());
for (InetAddress address : addresses) {
    checkDestinationIp(address);
}
return httpClient.send(
        HttpRequest.newBuilder(uri).GET().build(),
        HttpResponse.BodyHandlers.ofString());
~~~

Client có thể resolve host lần nữa, dùng cache khác, chọn proxy hoặc địa chỉ khác so với danh sách đã kiểm. **Đây là TOCTOU (time-of-check/time-of-use)**, không phải một cơ chế pin địa chỉ.

### 9.2. Kiểm tra đúng phải gắn với dial

Một dedicated fetcher an toàn cần transport có thể:

1. Resolve hostname theo trusted resolver; kiểm tra toàn bộ A/AAAA candidates theo policy.
2. **Chỉ kết nối đến IP đã được duyệt** ở cấp connection creation.
3. Giữ hostname gốc cho HTTP Host/authority, TLS SNI và certificate hostname verification.
4. Không tự resolve lại ngoài validation path.
5. Áp cùng policy cho proxy, pooled connections, new connections và redirects.
6. Chặn tại network egress ngay cả khi application logic mắc lỗi.

Chỉ thay URL HTTPS bằng literal IP rồi ghi `Host: allowed.example` **không tự an toàn**: TLS verification/SNI có thể sai hoặc bị vô hiệu, và một số connector không hỗ trợ ràng buộc đúng. Hãy dùng khả năng custom DNS resolver/socket connector được transport tài liệu hóa hoặc outbound security proxy chuyên dụng.

### 9.3. DNS answers có nhiều địa chỉ

Một hostname có thể có nhiều bản ghi A/AAAA, CNAME chain, hoặc trả địa chỉ khác theo thời gian. Không chỉ kiểm tra phần tử đầu tiên rồi để client tự chọn phần tử tiếp. Với chính sách bảo vệ nghiêm, reject nếu candidate được connector chọn là không được phép; thường an toàn hơn khi **bất kỳ** answer không hợp lệ thì reject toàn bộ resolution. Cũng cần xử lý DNS answer thiếu, lỗi resolver, TTL, cache và thay đổi địa chỉ.

## 10. IP classification: không chỉ là RFC1918 IPv4

Một denylist gồm ba dải private IPv4 là chưa đủ.

| Nhóm đích | Dải/địa chỉ tiêu biểu | Rủi ro |
| --- | --- | --- |
| IPv4 loopback | `127.0.0.0/8` | Service trên cùng host |
| IPv4 unspecified | `0.0.0.0/8` | Wildcard hoặc parser/stack interpretation |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | VPC/VNet, internal services |
| IPv4 link-local | `169.254.0.0/16` | Metadata/agent/local links |
| Carrier-grade NAT | `100.64.0.0/10` | Mạng shared không public-global |
| IPv6 loopback | `::1/128` | Localhost |
| IPv6 unspecified | `::/128` | Không là public destination |
| IPv6 unique local | `fc00::/7` | IPv6 private/internal |
| IPv6 link-local | `fe80::/10` | Local network/interface |
| Multicast | `224.0.0.0/4`, `ff00::/8` | Không phải Internet unicast thông thường |
| IPv4-mapped IPv6 | `::ffff:0:0/96` | Có thể biểu diễn IPv4 bị cấm |
| NAT64 translator ranges | `64:ff9b::/96` và các prefix theo mạng | Có thể chuyển tới IPv4 blocked |
| Cloud metadata | Thường `169.254.169.254`, tùy cloud | Identity credentials và instance config |

**Không coi bảng này là denylist đầy đủ.** Còn nhiều special-purpose/reserved/delegated ranges, IPv6 transition technologies, địa chỉ chỉ định cục bộ và dải do chính tổ chức sử dụng. Dùng thư viện phân loại IP có hiểu biết về địa chỉ **globally routable** và cập nhật IANA special-purpose registries; kết hợp chính sách mạng của môi trường triển khai.

### 10.1. API Java để nhận diện IP là hỗ trợ, không phải lời giải hoàn chỉnh

~~~java
InetAddress address = InetAddress.getByName(literalIp);

boolean obviouslyNotPublic =
        address.isAnyLocalAddress()
        || address.isLoopbackAddress()
        || address.isLinkLocalAddress()
        || address.isSiteLocalAddress()
        || address.isMulticastAddress();
~~~

Đây là phép phân loại **minh họa chưa đầy đủ**, không phải bộ lọc production. Các method trên không tự bao phủ mọi reserved/CGNAT/NAT64/IPv4-mapped special range. `InetAddress.getByName` có thể thực hiện DNS nếu input không phải literal — với validator, cần parser IP literal và normalization rõ ràng thay vì vô tình đưa attacker hostname vào resolve.

### 10.2. Biểu diễn IP có thể đánh lừa parser

Nhiều stack/URL parser có thể chấp nhận những cách viết IP khác thông thường, ví dụ IPv4 dạng số nguyên, octal, hex hoặc rút gọn; mức hỗ trợ tùy thư viện/hệ điều hành. Với IPv6, còn có IPv4-mapped IPv6, scope/zone ID và NAT64.

Không dùng regex chỉ bắt `127.0.0.1` hoặc `10.` rồi tin mọi chuỗi khác là public. Luôn canonicalize địa chỉ mà transport **thực dùng** và phân loại địa chỉ nhị phân, bao gồm trường hợp ánh xạ IPv4/IPv6.

## 11. Cloud metadata và service identity

Một SSRF quan trọng là truy cập endpoint metadata của cloud/container hoặc workload identity. Tùy hạ tầng, metadata có thể chứa cấu hình, identity token hoặc temporary credentials.

Ví dụ thường được nhắc tới:

- AWS EC2 IMDS ở địa chỉ link-local; AWS có IMDSv2 để bổ sung yêu cầu session token.
- Google Cloud metadata thường có hostname `metadata.google.internal` và địa chỉ link-local.
- Azure Instance Metadata Service thường dùng link-local.
- Các môi trường container có thể có endpoint credentials/identity khác, không chỉ một IP.

Không coi việc đã bật IMDSv2 hay metadata có header bảo vệ là đủ để bỏ qua chống SSRF. Đó là **defense in depth**. Các việc nên làm:

1. Chặn egress từ public-fetcher tới metadata/link-local/internal ranges nếu workload không cần.
2. Áp least-privilege role/service account; giảm thiệt hại nếu credentials bị lộ.
3. Cấu hình metadata service theo khuyến nghị cloud, ví dụ yêu cầu IMDSv2 khi phù hợp.
4. Tách role của URL fetcher khỏi role gọi billing/database/admin.
5. Log và alert các kết nối bị egress deny tới metadata/network sensitive.
6. Không cho external URL quyết định header/token cần gửi đến metadata.

Nếu một workload thực sự cần metadata, tách đường truy cập metadata **nội bộ có kiểm soát** khỏi fetcher xử lý URL bên ngoài.

## 12. Redirect: một URL hợp lệ có thể dẫn sang đích cấm

Kiểm tra destination ban đầu không bảo đảm destination sau redirect vẫn hợp lệ.

~~~mermaid
sequenceDiagram
    participant Client as App HTTP client
    participant Public as Public allowed host
    participant Internal as Internal forbidden host
    Client->>Public: GET https://allowed.example/resource
    Public-->>Client: 302 Location: http://internal.local/admin
    Client->>Internal: GET if auto-follow enabled
    Internal-->>Client: Sensitive response
~~~

### 12.1. Policy mặc định tốt cho untrusted URLs

**Tắt automatic redirect**. JDK HttpClient:

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

JDK HttpClient mặc định cũng dùng `Redirect.NEVER` khi không cấu hình, nhưng nên khai báo rõ để thể hiện security intent. `Redirect.NORMAL` ngăn HTTPS → HTTP downgrade nhưng **không ngăn redirect HTTPS → HTTPS sang hostname khác**, nên không phải SSRF defense.

### 12.2. Nếu bắt buộc cho redirect

Mỗi redirect hop phải:

1. Xử lý Location theo URI semantics, resolve relative reference đúng base.
2. Parse lại scheme/host/port/user info, kiểm tra allowlist.
3. Resolve, validate và bind IP-to-connect như request đầu.
4. Áp network egress policy, TLS validation và proxy restrictions.
5. Không forward Authorization, Cookie, API key hoặc custom auth headers sang origin khác theo mặc định.
6. Xem method/body rewriting theo 301/302/303/307/308; không replay POST bừa.
7. Giới hạn số hops, tổng thời gian, tổng bytes và vòng lặp.
8. Không dùng lại connection/credential state trái ranh giới tenant/upstream.

Nếu không kiểm soát được policy ở từng hop trong transport, đừng bật auto-follow.

## 13. Network egress là ranh giới bắt buộc

Application validation có thể mắc lỗi và library behavior có thể thay đổi theo version. Cần chính sách tại mạng:

- Firewall, security groups, network policies hoặc VPC egress controls cho workload.
- Outbound proxy/gateway bắt buộc, có allowlist DNS/IP/port/protocol.
- Chặn localhost/link-local/private destinations từ URL fetcher không cần nội bộ.
- Chặn truy cập metadata/control-plane/admin ports, gồm cả IPv6 và NAT64 khi áp dụng.
- Không cho application bypass proxy bằng direct socket.
- Kiểm soát DNS resolver/network và logging các lần reject.
- Tách subnet/identity/role cho public-fetching worker.

Nếu URL fetcher cần gọi một vendor public nhưng vendor cũng có private addresses, mạng phải có rule rõ: không mặc định nới toàn bộ RFC1918 chỉ để “cho request chạy”. Với private API hợp lệ, dùng một client integration riêng với fixed service identity và allowlist nội bộ.

### 13.1. DNS policy phải phù hợp với proxy thực tế

Nếu HTTP client kết nối tới proxy và proxy mới resolve target, việc ứng dụng DNS-resolve/validate trước không đủ. Chính **proxy** cần ràng buộc DNS-to-connect và IP policy. Với CONNECT tunnel, proxy policy phải kiểm tra host/port và IP mà proxy dial; HTTPS cert/SNI tiếp tục được xác minh đúng origin.

### 13.2. Pooled connections và connection reuse

Connection pool giữ những kết nối đã thiết lập. Đối với dedicated public-fetcher:

- Không cho một tenant sử dụng connection/header context của tenant khác.
- Connection mới phải được cấp phát qua validated dialer/proxy.
- Connection đã mở chỉ được reuse nếu destination identity và security policy vẫn phù hợp.
- TTL, idle eviction, proxy changes và DNS changes cần được tính đến.
- HTTP/2 connection coalescing có thể cho nhiều origins dùng cùng connection theo điều kiện transport; policy bảo mật cần hiểu và kiểm thử behavior này.

Connection reuse giúp hiệu năng nhưng **không thay thế destination authorization**.

## 14. Authentication headers và dữ liệu request làm SSRF nguy hiểm hơn

Nếu HTTP client thêm `Authorization: Bearer ...`, API key, Cookie, mTLS identity hoặc signing headers, việc cho attacker đổi URL có thể gửi credential tới endpoint khác.

| Dữ liệu | Rủi ro | Biện pháp |
| --- | --- | --- |
| Bearer token | Token bị gửi sang host khác | Token audience + origin-bound client |
| API key header | Lộ secret cho attacker-controlled server | Per-upstream interceptor và allowlist |
| Cookie | Session leakage | Cookie jar đúng scope/tenant hoặc tắt |
| Request body | PII hoặc dữ liệu giao dịch bị gửi sai đích | Fixed target và data minimization |
| Custom trace headers | Bị lộ tenant/request metadata | Redaction và không tự forward |
| Client mTLS certificate | Identity sử dụng ngoài phạm vi | Transport TLS policy riêng |
| Proxy-Authorization | Proxy secret có thể bị xử lý sai | Proxy config độc lập, không forward tùy ý |

**Không bao giờ copy toàn bộ inbound headers sang outbound request.** Chỉ truyền các header đã được allowlist và có hợp đồng rõ. Một outbound URL fetcher cho dữ liệu bên ngoài không nên dùng cùng client interceptor chứa API key của Billing.

### 14.1. Content-Type và HTTP method

Nếu chỉ cần tải tài liệu, giới hạn phương thức `GET` và `HEAD` theo contract; đừng cho caller chọn POST/PUT/DELETE tùy ý tới địa chỉ arbitrary. Việc gọi một internal admin endpoint bằng POST có thể gây thay đổi trạng thái nghiêm trọng.

Trả response ra caller cũng phải được giới hạn (kích thước, content type, file scanning nếu cần) để giảm hậu quả của response nội bộ hoặc file tải về gây khai thác tiếp.

## 15. Java: allowlist URL rất hẹp cho một vendor

Một số API trả về full URL của file host tại vendor. Nếu buộc phải nhận URL, hãy giới hạn chính xác scheme, host, port, route và query. Ví dụ dưới đây là **lớp validation cú pháp và origin**, chưa phải cơ chế ngăn DNS rebinding hoàn chỉnh.

~~~java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class VendorFileUrlPolicy {
    private static final Set<String> HOSTS =
            Set.of("files.partner.example");

    public URI validate(String input) {
        if (input == null || input.length() > 2048
                || !input.equals(input.strip())) {
            throw new IllegalArgumentException("Invalid URL");
        }

        // Chỉ cho URL ASCII đã encode hợp lệ; không chứa
        // whitespace, control chars hoặc backslash.
        for (int i = 0; i < input.length(); i++) {
            char c = input.charAt(i);
            if (c <= 0x20 || c >= 0x7f || c == '\\') {
                throw new IllegalArgumentException(
                        "Unsafe URL character");
            }
        }

        URI uri = URI.create(input);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getPort() != -1
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || uri.getRawQuery() != null) {
            throw new IllegalArgumentException(
                    "URL components not allowed");
        }

        String host = uri.getHost()
                .toLowerCase(Locale.ROOT);
        if (!HOSTS.contains(host)) {
            throw new IllegalArgumentException(
                    "Host not allowed");
        }

        String path = uri.getRawPath();
        if (path == null || !path.matches(
                "/public/files/[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "File route not allowed");
        }
        return uri;
    }
}
~~~

### 15.1. Phạm vi bảo vệ

Validator chặn HTTP downgrade, khác host, userinfo, fragment, query, port tùy ý, path traversal và encoded separators ngoài grammar ID. Nó không chấp nhận quốc tế hóa hostname không ở dạng ASCII đã cấu hình. Cần mở rộng contract có kiểm thử nếu vendor yêu cầu IDN, port tường minh, signed query hoặc nhiều paths.

### 15.2. Quan trọng: vẫn cần mạng chặn SSRF

**Không nối thẳng kết quả validator với một HTTP client DNS-resolve tự do rồi tuyên bố an toàn.** Nếu host cho phép bị DNS rebind sang private IP, socket có thể vẫn kết nối nội bộ. Phải có outbound proxy/validated dialer kiểm soát địa chỉ thực và egress policy; hoặc thay URL input bằng file ID để không cần cơ chế này. Cấu hình mạng nên fail closed nếu không thể xác nhận địa chỉ kết nối.

## 16. JDK HttpClient: redirects, timeout và đóng response

Với upstream có URL cố định, tạo một `HttpClient` dùng chung:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .version(HttpClient.Version.HTTP_2)
        .build();
~~~

Khi không chỉ định, JDK HttpClient hiện cũng dùng `Redirect.NEVER`, nhưng explicit policy giúp review bảo mật. `Redirect.NORMAL` chỉ hạn chế HTTPS → HTTP; nó **không chặn** HTTPS redirect tới host khác. URL trong từng request phải được tạo từ trusted endpoint/route hoặc approved dialer, không phải raw user input.

### 16.1. Response size limit

`BodyHandlers.ofString()` và `ofByteArray()` có thể giữ toàn bộ dữ liệu trong memory. Khi fetch external content, dùng streaming response và đóng ở mọi nhánh.

~~~java
import java.io.InputStream;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final int MAX_BYTES = 256 * 1024;

HttpRequest request = HttpRequest.newBuilder(approvedUri)
        .timeout(Duration.ofSeconds(8))
        .GET()
        .build();

HttpResponse<InputStream> response = transport.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Upstream HTTP " + response.statusCode());
    }

    byte[] result = body.readNBytes(MAX_BYTES + 1);
    if (result.length > MAX_BYTES) {
        throw new IllegalStateException(
                "Response exceeds byte limit");
    }
    consumeValidatedDocument(result);
}
~~~

`approvedUri` phải đến từ route/egress policy tin cậy; `consumeValidatedDocument` là abstraction nghiệp vụ minh họa. Đóng stream sớm có thể khiến connection không reuse được nhưng vẫn phải giải phóng tài nguyên.

**Byte cap không thay read-idle/overall deadline:** `readNBytes()` có thể bị trì hoãn bởi peer chậm. Cần read timeout ở transport thích hợp, deadline và cancellation có owner. Nếu có decompression, áp limit cả **sau giải nén**; không tin `Content-Length` làm bảo đảm.

### 16.2. JDK HTTP client chưa tự giải quyết DNS-to-connect

`followRedirects(NEVER)`, timeout và TLS verification không thay thế kiểm tra actual destination IP. Nếu platform không hỗ trợ validated dialer/SNI/Host preservation như yêu cầu, sử dụng outbound proxy có enforcement. Một lần `InetAddress.getAllByName()` trước khi `send()` không đủ.

## 17. Spring RestClient: bean theo upstream, không nhận absolute URL

Một RestClient singleton giữ base URL và connection policy, nhưng `baseUrl` **không phải security boundary**: một URI tuyệt đối có thể bỏ qua base URL. Đừng cung cấp API nhận `String targetUrl` từ caller cho client có auth nội bộ.

### 17.1. Cấu hình request factory có redirect policy

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class CatalogConfiguration {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        HttpClient jdk = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        return builder
                .baseUrl("https://catalog.partner.example")
                .requestFactory(new JdkClientHttpRequestFactory(jdk))
                .build();
    }
}
~~~

Trong ứng dụng thật, lifetime/shutdown của transport và response cần chủ sở hữu rõ; Java 21 cung cấp các phương thức đóng HttpClient. `RestClient.Builder` do Boot cung cấp có thể được auto-configure; ví dụ chỉ minh họa việc chọn request factory.

### 17.2. Gateway chỉ nhận dữ liệu nghiệp vụ

~~~java
public final class CatalogRestGateway {
    private final RestClient client;

    public CatalogRestGateway(RestClient client) {
        this.client = client;
    }

    public ItemDto get(String sku) {
        if (sku == null
                || !sku.matches("[A-Za-z0-9_-]{1,48}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .body(ItemDto.class);
    }
}
~~~

`ItemDto` là DTO ứng dụng. Không tự tạo overload `get(URI arbitraryUrl)`. Giới hạn response/decode size và xử lý status/timeout theo contract.

### 17.3. Client theo trust boundary

Catalog, Billing và Shipping có thể dùng client và pool riêng vì khác API keys, mTLS, proxy, base URL, retry policy và redirects. Không dùng một interceptor gắn token Billing vào một client cho phép public URL.

## 18. WebClient và Reactor Netty: filter không thay DNS/egress

Ví dụ connector không tự follow redirect:

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient reactorTransport = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(8));

WebClient catalog = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(reactorTransport))
        .build();
~~~

Request chỉ nhận SKU hợp lệ:

~~~java
public Mono<ItemDto> find(String sku) {
    if (sku == null
            || !sku.matches("[A-Za-z0-9_-]{1,48}")) {
        return Mono.error(
                new IllegalArgumentException("Invalid SKU"));
    }
    return catalog.get()
            .uri("/v1/items/{sku}", sku)
            .retrieve()
            .bodyToMono(ItemDto.class);
}
~~~

Một `ExchangeFilterFunction` có thể kiểm tra `ClientRequest.url()` nhưng chỉ nhìn thấy **logical URI**. Filter không chứng minh socket kết nối tới IP nào; redirect/recovery có thể diễn ra bên dưới filter. Nếu có public URL fetcher, phải gắn DNS/IP policy ở connection creation hoặc outbound proxy, không chỉ filter.

Với reactive streaming:

- Caller cancellation phải truyền tới connector/stream; không ẩn `subscribe()` trong service.
- Không gom `Flux<DataBuffer>` vô hạn vào memory.
- Cấu hình max-in-memory cho decode và upper bound tổng bytes.
- Giới hạn concurrency, rate, pool acquire/response deadline.
- Thực hiện release/cleanup DataBuffer đúng ownership của framework.

## 19. Một logical request có thể tạo nhiều network exchanges

| Trigger | Sự thay đổi | Chính sách |
| --- | --- | --- |
| HTTP 302 | Host/path/scheme | Validate lại hop hoặc tắt redirect |
| 307/308 | Có thể giữ method/body | Không replay body/auth tới đích mới tùy tiện |
| Auth challenge | Thêm credential | Đúng origin và audience |
| DNS retry | IP có thể đổi | Validate ở mỗi new connection |
| Pool reuse | Socket cũ được tái sử dụng | Identity/policy vẫn hợp lệ |
| Proxy resolver | Proxy mới quyết định IP | Enforce tại proxy |
| HTTP/2 coalescing | Một socket phục vụ nhiều origin theo điều kiện | Test policy và TLS |
| Timeout retry | Tạo thêm attempt | Không khuếch đại quét mạng |

Phải phân biệt `logical_operation_count`, `attempt_count` và `network_exchange_count` trong quan sát. Nếu transport tự retry request đã kiểm ở app mà không chạy lại IP validation khi tạo connection mới, vẫn có SSRF risk.

Retry được phép theo loại lỗi, idempotency, body replayability, deadline và quota; timeout sau POST không chứng minh server chưa commit.

## 20. Giới hạn thời gian và dung lượng để tránh blind SSRF/DoS

Ngay cả khi nội dung response không trả lại caller, attacker có thể dựa vào status/latency để suy đoán network, hoặc khiến server giữ connections và bộ nhớ quá lâu.

| Budget | Mục đích |
| --- | --- |
| URL length | Chống input/parser abuse |
| DNS timeout | Không chờ resolver vô hạn |
| Connect timeout | Giới hạn mở socket |
| Pool acquire timeout | Không giữ hàng đợi vô hạn |
| Read-idle timeout | Không để slow peer giữ kết nối |
| Overall deadline | Bao gồm redirects, retries và body |
| Max redirect hops | Chặn loop/chains |
| Max response bytes | Tránh unbounded memory/disk |
| Decompressed size limit | Ngăn decompression bombs |
| Concurrent fetch limit | Cô lập nguồn gây tải |
| Rate/quota per caller | Ngăn server bị dùng để scan |
| Content-Type allowlist | Giới hạn loại dữ liệu nghiệp vụ |

Không phản hồi thông tin như “port 8443 trên 10.0.0.6 connection refused” hoặc raw internal IP/stack trace tới caller. Log backend có thể ghi failure kind, policy và correlation ID đã kiểm soát mà không lộ raw URL chứa secret.

Các giá trị timeout, byte cap phải dựa trên SLO, kích thước dữ liệu, upstream quota và tải; không có một con số áp dụng chung cho mọi dịch vụ.

## 21. Kiểm thử SSRF an toàn: URL policy, DNS và redirects

Kiểm thử SSRF nên thực hiện trong môi trường cô lập với fake resolver, local test servers và fake egress policy. Không gửi request thật đến cloud metadata, endpoint admin hoặc mạng nội bộ production để “chứng minh” lỗ hổng.

### 21.1. Test URL parsing

| Input minh họa | Kỳ vọng với `VendorFileUrlPolicy` |
| --- | --- |
| `https://files.partner.example/public/files/a_17` | Allow ở lớp URL syntax |
| `http://files.partner.example/public/files/a_17` | Reject scheme |
| `https://files.partner.example.evil.test/public/files/a_17` | Reject lookalike host |
| `https://files.partner.example@evil.test/public/files/a_17` | Reject userinfo/host |
| `https://user@files.partner.example/public/files/a_17` | Reject userinfo |
| `https://files.partner.example:8443/public/files/a_17` | Reject port |
| `https://files.partner.example/public/files/a_17?x=1` | Reject query |
| `https://files.partner.example/private/admin` | Reject path |
| `https://files.partner.example/public/files/../admin` | Reject traversal |
| `https://files.partner.example/public/files/%2e%2e` | Reject percent-encoded path |
| `https://127.0.0.1/public/files/a_17` | Reject host |
| `https://[::1]/public/files/a_17` | Reject host |
| `file:///etc/hosts` | Reject scheme/host |
| `//files.partner.example/public/files/a_17` | Reject scheme-relative input |
| URL có tab, CR/LF, NUL hoặc backslash | Reject |
| URL quá kích thước tối đa | Reject |

Những URL được allow ở lớp syntax **chưa** được coi là destination an toàn cho đến khi actual IP/egress cũng được kiểm tra.

### 21.2. Ví dụ JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VendorFileUrlPolicyTest {
    private final VendorFileUrlPolicy policy =
            new VendorFileUrlPolicy();

    @Test
    void acceptsOnlyApprovedFileRoute() {
        var uri = policy.validate(
                "https://files.partner.example/public/files/a_17");
        assertEquals("files.partner.example", uri.getHost());
    }

    @Test
    void rejectsLookalikeHost() {
        assertThrows(IllegalArgumentException.class, () ->
                policy.validate(
                        "https://files.partner.example.evil.test"
                        + "/public/files/a_17"));
    }

    @Test
    void rejectsUserInfoAndAlternatePort() {
        assertThrows(IllegalArgumentException.class, () ->
                policy.validate(
                        "https://user@files.partner.example"
                        + "/public/files/a_17"));

        assertThrows(IllegalArgumentException.class, () ->
                policy.validate(
                        "https://files.partner.example:8443"
                        + "/public/files/a_17"));
    }
}
~~~

Các test chỉ kiểm tra parser và allowlist code, không chứng minh DNS-to-connect hay proxy enforcement. Một test pass không đồng nghĩa feature fetch URL bất kỳ đã chống SSRF.

### 21.3. Fake DNS rebinding scenario

Thiết kế fake DNS trả:

~~~text
Lookup ở bước validation: public TEST-NET address
Lookup tại bước connect: private address
~~~

Các assertions cần có:

1. Nếu connector cố dùng private IP, validated dialer hoặc egress gateway phải reject.
2. Nếu không pin được validated IP tại socket creation, fail closed.
3. Khi A và AAAA chứa cả public lẫn special address, không chọn special address.
4. Với CNAME chain, policy phải kiểm tra final resolved candidates.
5. DNS lookup được thực hiện ở proxy phải tuân thủ chính sách của proxy.
6. Mỗi hop redirect phát sinh lại đầy đủ policy.
7. Reused connection phải giữ destination identity phù hợp.

Không cố sửa lỗi bằng cách DNS-resolve một lần trong controller rồi cho `HttpClient.send(uri)` tự resolve lại.

### 21.4. Hai HTTP test servers cho redirects

Server A được xem là allowed; Server B mô phỏng destination forbidden. A trả response 302 với Location tới B. Kiểm tra:

- Khi auto-follow disabled, B nhận **0** request.
- Khi manual-follow được thiết kế, policy reject B trước khi mở socket.
- Authorization, Cookie, API key, request body của A không bị forward sang B.
- Redirect loop bị dừng theo hop/deadline budget.
- Scheme-relative Location dạng `//other.example/path` không bỏ qua kiểm tra host.

Để kiểm tra transport thật, dùng MockWebServer/WireMock hoặc HTTP test server chạy qua đúng connector production; mock API service method không đủ chứng minh follow-up behavior.

## 22. Ma trận kiểm thử destination thực và egress

| Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- |
| IPv4 | 127.0.0.1, RFC1918 | Reject |
| IPv4 special | 0/8, link-local, CGNAT, reserved | Không coi là globally public |
| IPv6 | ::1, fc00::/7, fe80::/10 | Reject |
| IPv4-mapped IPv6 | ::ffff:127.0.0.1 | Unmap/classify trước check |
| NAT64 | IPv6 translator tới IPv4 private | Không lách IPv4 deny |
| Hostname | Unicode IDN hoặc punycode | Canonicalization/test policy rõ |
| DNS | Public A và private AAAA | Không dial private IP |
| DNS | CNAME trỏ special IP | Reject |
| DNS | Answer thay giữa check/dial | TOCTOU bị chặn |
| Proxy | Proxy tự resolve đích internal | Proxy enforcement |
| Redirect | 302 sang IP nội bộ | Reject |
| Redirect | HTTPS → HTTPS host khác | Reject nếu ngoài allowlist |
| Pool | Existing connection sai origin | Không reuse ngoài trust policy |
| HTTP/2 | Connection coalescing | Không bypass policy và credentials |
| Headers | Copy inbound Authorization | Cấm hoặc chọn allowlist |
| Timeout | Slow DNS/connect/body | Bound overall deadline |
| Response | Body lớn hoặc compression bomb | Bound bytes và release |
| Abuse | Rate/concurrency vượt quota | Throttle |
| Observability | Reject policy | Có reason không lộ secret |

### 22.1. Đối chiếu nhiều parser

So kết quả parse của `java.net.URI`, Spring URI builder, client connector và proxy. Đặc biệt kiểm tra `@`, backslash, Unicode, trailing DNS dot, IPv6 brackets/zone identifier, percent encoding và path normalization. **Security decision phải phù hợp với destination mà transport thật dùng**, không được dựa trên cách một regex hiểu URL.

## 23. Observability và incident response

Một structured event khi outbound destination bị chặn:

~~~json
{
  "event": "outbound_destination_blocked",
  "component": "document-import-fetcher",
  "operation": "importDocument",
  "policy": "public-url-v1",
  "reason": "PRIVATE_OR_SPECIAL_IP",
  "protocol": "HTTPS",
  "attempt": 1,
  "redirectHop": 0,
  "correlationId": "req-7c2"
}
~~~

Không log raw URL nếu URL chứa query token, username/password hoặc payload gây log injection. Nếu cần lưu hostname/IP để điều tra, áp quyền truy cập, masking và retention theo chính sách bảo mật. Tránh dùng hostname/IP/operation ID của input làm metric label có cardinality lớn.

### 23.1. Các metric đề xuất

- `outbound_destination_rejections_total` theo reason/policy.
- `outbound_dns_resolution_failures_total`.
- `outbound_redirect_rejections_total`.
- `outbound_request_timeouts_total`.
- `outbound_response_size_rejections_total`.
- `outbound_active_fetches` và `outbound_pending_acquires`.
- `egress_firewall_denies_total` từ network/proxy.
- `outbound_unknown_target_attempts_total` nếu có public fetcher.

Phân biệt **application policy reject** (chưa gọi mạng) với **HTTP error status** từ upstream và **transport error** (DNS/TCP/TLS/timeout). Không tạo status 403/500 giả để khiến logging khó hiểu.

### 23.2. Runbook khi nghi SSRF

1. Giới hạn/tạm vô hiệu tính năng fetch URL tùy ý theo incident scope.
2. Xem network egress logs và policy denies; không tự gọi metadata thật để thử lại.
3. Phân tích source input, principal, request path, redirects và DNS resolution.
4. Kiểm tra có header token, cookie hoặc dữ liệu nội bộ bị forward không.
5. Nếu credential có thể lộ, rotate/revoke theo incident runbook.
6. Sửa ranh giới tin cậy, validated dialer, redirect và egress policies.
7. Thêm regression tests với mock DNS/test servers.
8. Giám sát rollout, cập nhật threat model và least-privilege.

Không chỉ thêm một IP vào denylist rồi coi sự cố đã được khắc phục. Cần tìm lý do **external input được phép quyết định destination**.

## 24. Tình huống thực hành: import, preview và webhook

Một ứng dụng có ba yêu cầu:

- **Catalog:** tải báo cáo theo `reportId`; server biết trước upstream.
- **URL preview:** lấy title/thumbnail của website public do người dùng nhập.
- **Webhooks:** gọi callback URL được tenant đăng ký khi job hoàn thành.

### 24.1. Thiết kế riêng cho từng use case

**Catalog:** user truyền `reportId`, server dựng fixed HTTPS URL từ config. Token Catalog chỉ gắn cho host Catalog; redirect disabled. Validate reportId theo path grammar.

**URL preview:** dùng public-fetching worker riêng trong network isolation, qua proxy/egress enforcing public-only policy; không mang bearer token của service nội bộ. URL parser, DNS-to-dial binding, redirect revalidation, response bytes/time/concurrency quota, safe HTML handling và logging được bảo vệ. Nếu chưa có những lớp này, không mở tính năng fetch URL tùy ý.

**Webhooks:** có quy trình đăng ký/xác minh ownership nếu cần, lưu normalized URL và policy version, revalidate khi gửi, giới hạn redirects và retry với event idempotency key. Một webhook gateway riêng tránh để service nghiệp vụ chính có quyền outbound tới mạng không kiểm soát.

### 24.2. Bài tập

1. Vẽ trust boundary của ba flows và xác định nguồn nào có URL không tin cậy.
2. Thay `import(String url)` bằng `import(String reportId)` ở Catalog.
3. Viết `VendorFileUrlPolicy` với route grammar và các negative tests.
4. Thiết kế fake resolver và dialer để chứng minh ngăn rebinding.
5. Cấu hình JDK HttpClient `Redirect.NEVER` và Reactor Netty `followRedirect(false)`.
6. Nếu cần manual redirects, validate lại toàn bộ target/IP ở mỗi hop.
7. Tách auth/client/pool của Catalog, public preview và webhook worker.
8. Đặt overall deadline, byte caps, rate/concurrency quotas và cancellation.
9. Kiểm tra network proxy không resolve/dial internal/metadata addresses.
10. Test IPv4/IPv6/special ranges, lookalikes, DNS rebind, redirects và proxy.
11. Mô phỏng response chậm, stream lớn, retry storms, service shutdown.
12. Xây structured event không tiết lộ raw URL, token hoặc private data.

**Tiêu chí đạt:** untrusted input không thể tạo outbound connection ngoài policy; không thể vượt qua bằng DNS, redirect hay proxy; credential được cách ly; HTTP resource budgets rõ và được kiểm thử.

## 25. Sai lầm thường gặp và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `url.startsWith("https://trusted")` | Lookalike hostname/userinfo | Parsed exact origin |
| `url.contains("partner.example")` | Host có thể nằm ở query/path | Check `URI.getHost()` |
| Chặn duy nhất `127.0.0.1` | Nhiều loopback/IPv6/representation | Binary IP classification |
| Chặn chỉ RFC1918 | Bỏ special ranges và metadata | Full IP policy + egress |
| DNS precheck rồi `client.send(uri)` | TOCTOU | Validated dialer/proxy |
| Chỉ kiểm một A record | AAAA/private candidate bị bỏ qua | Kiểm mọi candidate, dial approved IP |
| `Redirect.NORMAL` cho untrusted URLs | HTTPS host lạ vẫn được follow | Redirect NEVER/per-hop policy |
| Coi Spring baseUrl là allowlist | Absolute URI bypass | Chỉ nhận ID, policy ở connector |
| Copy toàn bộ inbound headers | Credential leakage | Outbound header allowlist |
| Proxy không check destination | Proxy vẫn dial special IP | Egress enforcement ở proxy |
| Coi TLS đủ chống SSRF | Internal host có TLS hợp lệ | Destination policy và TLS |
| Dùng `isSiteLocalAddress()` làm tất cả | Không bao phủ special IPv4/IPv6 | IANA-aware IP policy |
| Tạo HTTP client mỗi request | Pool churn, state khó quản lý | Reuse theo trust boundary |
| `BodyHandlers.ofString()` với body tùy ý | Unbounded memory | Bounded streaming |
| Retry/network call không deadline | Scan amplification, DoS | Budget, backoff, cancellation |
| Log raw URL | Query secrets và injection | Redacted structured fields |
| Thử SSRF trên metadata production | Nguy cơ credential/incident | Fake services và lab cô lập |

## 26. Checklist production cho outbound URL fetcher

1. Có thật sự cần full URL hay chỉ cần provider/resource ID?
2. URL từ external HTTP, DB, queue và webhook được xem là untrusted không?
3. Scheme, host, port, userinfo, fragment, query/path được kiểm soát chặt không?
4. Với upstream cố định, có exact origin allowlist thay vì substring không?
5. Với arbitrary public URLs, có dedicated worker và network egress restrictions không?
6. Đã xử lý A/AAAA/CNAME, private IPv4, IPv6, link-local, special, mapped và NAT64 chưa?
7. Địa chỉ kết nối có gắn với IP đã validation thay vì resolver khác chọn sau không?
8. Proxy/dialer có enforce đúng host/IP/port/protocol không?
9. Redirect mặc định tắt, hoặc mọi hop có revalidation và hop limit không?
10. Outbound method, headers, auth token/cookie và body có được giới hạn không?
11. Auth/cookie/connection pool có được cách ly theo origin/tenant không?
12. Connect/pool/read/overall timeout, cancellation và retries có budget không?
13. Response có size, decompression, content-type và storage limits không?
14. Có global/per-tenant concurrency quota để ngăn scan/DoS không?
15. Có test malformed URLs, IDN, IPv4/IPv6/special ranges và parser differences không?
16. Có fake DNS rebinding test, proxy DNS test và two-server redirect test không?
17. Network policy có chặn cloud metadata và control plane mà fetcher không cần không?
18. Metrics/log có failure reason không chứa raw input/secret/PII không?
19. Có alert/runbook cho SSRF attempts và credential compromise không?
20. Có regression tests khi nâng JDK, Spring, Netty, proxy và DNS config không?

## 27. Tài liệu tham khảo và tiêu chuẩn

- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): URL/domain allowlist, DNS rebinding, IP enforcement, redirects và cloud metadata.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): TLS, authentication và input validation.
- [OWASP — SSRF attack overview](https://owasp.org/www-community/attacks/Server_Side_Request_Forgery): trust boundary và SSRF consequences.
- [IANA — IPv4 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml): special IPv4 address blocks.
- [IANA — IPv6 Special-Purpose Address Registry](https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml): special IPv6 address blocks.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect policy, proxy selection, timeout và lifecycle.
- [Java 21 — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): URI parsing, authority và raw path/query.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, request factory và URI building.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive client, filters và body lifecycle.
- [Reactor Netty — HTTP client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection providers, redirects, timeouts và metrics.

Các code snippets minh họa phải được kiểm thử với transport/proxy thực của ứng dụng. Tài liệu chính thức của dependency và chính sách network egress tại deployment luôn là một phần của threat model.

## 28. Ghi nhớ

1. **SSRF xảy ra khi external input điều khiển nơi server gửi request**, sử dụng quyền mạng của chính server.
2. **Khi có thể, đừng nhận URL:** nhận resource ID rồi build route đến upstream cố định.
3. **Parse URI và kiểm soát exact origin, path, port, user info**; không dùng substring hay prefix string.
4. **Allowlist hostname một mình không ngăn DNS rebinding.** Validation phải gắn IP đã duyệt với actual connection, hoặc enforce tại trusted proxy.
5. **IP policy phải bao phủ IPv4/IPv6 và special-purpose ranges**, gồm link-local, metadata, mapped và NAT64 khi áp dụng.
6. **Redirects phải bị tắt hoặc revalidate từng hop**, không tin initial URL là đủ.
7. **Proxy, DNS, connection pool và HTTP/2** cần tuân thủ cùng destination policy; application-only filter chưa đủ.
8. **Không forward inbound credentials/headers tùy ý**, và tách public fetcher khỏi các client mang secret nội bộ.
9. **Giới hạn method, bytes, timeout, concurrency, retry và streaming** để tránh blind SSRF và resource exhaustion.
10. **Kiểm thử bằng fake resolver/server trong lab cô lập**, không thử cloud metadata production.
11. **Defense in depth:** application policy, validated dialer/egress firewall, TLS, IAM least privilege và monitoring.

Một HTTP client đáng tin cậy không chỉ tạo đúng URI, header và body. Nó còn bảo đảm **địa chỉ mà socket thật kết nối thuộc phạm vi được ủy quyền**, kể cả khi input, DNS, redirects, proxy và retry thay đổi. Kết hợp API chỉ nhận định danh nghiệp vụ, allowlist chặt, DNS-to-dial binding, egress network policy và kiểm thử có kiểm soát là nền tảng chống SSRF cho các ứng dụng tích hợp dịch vụ.



