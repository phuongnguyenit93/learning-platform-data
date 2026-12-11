# Không phân giải được host hoặc kết nối nhầm endpoint

## 1. Sự cố mở đầu: cùng một URL, máy phát triển chạy được nhưng production gọi nhầm nơi

Dịch vụ `OrderIntegration` có outbound HTTP client gọi API đối tác theo URL cấu hình:

```text
https://api.billing.partner.example.invalid/v1/invoices
```

Sau một lần triển khai, người dùng báo hóa đơn không được đồng bộ. Trong log xuất hiện hai biểu hiện:

```text
java.net.UnknownHostException: api.billing.partner.example.invalid
```

và ở một số Pod khác:

```text
HTTP 404 for GET https://api.billing.partner.example.invalid/v1/invoices
X-Upstream-Cluster: sandbox
```

Nếu cả hai đều được gắn nhãn “lỗi DNS” rồi tăng retry, đội vận hành có thể làm sự cố kéo dài. **UnknownHostException** cho biết một nhánh gọi không có địa chỉ từ resolver; **HTTP 404 với dấu hiệu sandbox** nghĩa HTTP request đã đến **một endpoint** — nhưng có thể **sai môi trường, sai origin, sai route hoặc sai service**. Cách xử lý hoàn toàn khác.

Một cuộc điều tra có thể phát hiện:

- Cấu hình `PARTNER_BASE_URL` ở một deployment viết nhầm hostname.
- ConfigMap của Pod khác chứa URL sandbox thay vì production.
- DNS trả địa chỉ không mong muốn do split-horizon DNS hoặc record còn cũ.
- JVM vẫn dùng DNS cached address dù DNS record mới đã được triển khai.
- Proxy hoặc service mesh route traffic tới backend không đúng.
- RestClient `baseUrl(...)` bị request absolute URI ghi đè.
- URL đúng hostname nhưng HTTP `Host`, TLS SNI hoặc redirect dẫn sang một virtual host khác.

**Bài học:** “Không phân giải được host” và “kết nối nhầm endpoint” phải được tách ngay ở bước **nhận diện lỗi**, rồi đối chiếu **URL thực, nguồn cấu hình, resolver trong runtime, địa chỉ kết nối, TLS identity, proxy/route và response của server**. Không sửa bằng cách thêm random `/etc/hosts` entries hoặc tắt TLS hostname verification.

Tài liệu thuộc chương **Vận hành và sự cố**, module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — thiết kế HTTP client tin cậy cho tích hợp dịch vụ từ URI, headers, methods, responses tới authentication, timeout, retry, kết nối và quan sát; thực hành Java JDK HttpClient, Spring RestClient/WebClient và kiểm thử mạng bất thường. Nội dung trực tiếp là **“Không phân giải được host hoặc kết nối nhầm endpoint”**, với góc nhìn chẩn đoán và vận hành an toàn.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt DNS resolution failure với connect timeout, TLS failure, HTTP error và kết nối thành công nhưng sai đích.
2. Truy vết URL từ cấu hình tới `URI`, hostname, DNS search suffix, A/AAAA/CNAME, address selection, proxy và actual remote endpoint.
3. Hiểu cache DNS của Java `InetAddress` và DNS resolver riêng của Reactor Netty, tránh đổi TTL nhầm phạm vi.
4. Chẩn đoán `UnknownHostException` trong JDK HttpClient/Spring RestClient và resolver errors trong WebClient.
5. Kiểm tra split-horizon DNS, Kubernetes Service DNS, CoreDNS, IPv4/IPv6 và Pod-specific `resolv.conf`.
6. Giữ host/TLS SNI/SAN/`Host` nhất quán khi kiểm endpoint, không bypass certificate validation.
7. Tách lỗi URL/route/redirect/proxy khỏi DNS và bảo vệ credentials, tenant boundaries, chống SSRF.
8. Thiết kế retry đúng loại lỗi, observability cardinality thấp, runbook khẩn cấp và deterministic tests cho sai hostname/sai endpoint.
9. Kiểm chứng khắc phục bằng **bằng chứng**: canonical URL, DNS answer, actual socket/peer, server identity, route contract và positive/negative tests.

**Môi trường minh họa:** Java 17, Spring Framework 6.2, Spring Boot 3.x, Reactor Netty 1.2.x, Kubernetes (CoreDNS) và JUnit 5. Các API phụ thuộc library version/backend. Tên miền `example.invalid`, IP `192.0.2.0/24` và `203.0.113.0/24` trong ví dụ là địa chỉ tài liệu, **không** được hiểu là endpoint có thể kết nối thực tế.

## 2. Bản đồ đường đi: URL không đồng nghĩa một socket tới đúng service

```mermaid
flowchart TD
  A["Application operation"] --> B["Endpoint config / baseUrl / URI template"]
  B --> C["URI parsing + HTTP scheme/port"]
  C --> D{"Proxy / service mesh?"}
  D -->|Direct| E["DNS resolver: host → A/AAAA / CNAME"]
  D -->|HTTP proxy| P["Resolve/connect proxy, CONNECT or forwarding"]
  E --> F["Address selection IPv4/IPv6"]
  F --> G["TCP connect or pooled connection"]
  P --> G
  G --> H["TLS handshake, SNI, cert SAN"]
  H --> I["HTTP Host/:authority, path, redirects"]
  I --> J["Load balancer / ingress / API gateway"]
  J --> K["Actual upstream app / tenant / environment"]
  K --> L["HTTP status + business response"]
```

Các điểm có thể sai:

| Tầng | Ví dụ nguyên nhân | Triệu chứng |
|---|---|---|
| Config | Base URL sandbox trong production | HTTP 200/404 nhưng sai dữ liệu |
| URI | Host nhận sai vì string concatenation | `IllegalArgumentException` hoặc DNS cho host lạ |
| Local name service | `hosts` file ưu tiên mapping nội bộ | DNS tools và Java có thể khác |
| DNS resolver | NXDOMAIN/SERVFAIL/timeout | `UnknownHostException` hoặc resolver-specific exception |
| DNS cache | Stale positive/negative cached answer | Chỉ Pod/JVM cũ bị |
| IPv4/IPv6 | AAAA trả IP không reachable | `ConnectException`/timeout dù DNS thành công |
| Proxy | Proxy DNS thay vì client DNS | Local `nslookup` không khớp actual route |
| TCP | Firewall/routing hoặc port đóng | `Connection refused`/timeout |
| TLS | SNI/hostname/SAN/trust mismatch | `SSLHandshakeException` |
| HTTP redirect | `Location` sang host khác | Sai endpoint hoặc leak auth nếu policy yếu |
| Gateway | Host routing/default vhost nhầm | HTTP 404/421/502 hoặc wrong service response |
| Pool/session | Connection cũ vẫn tới IP trước migration | Một số calls “đi nơi cũ” |
| Business contract | Cùng host, path/version/tenant sai | HTTP 200 nhưng sai result hoặc 404 |

**Nguyên tắc phân tầng:** DNS trả lời “hostname nào có những IP nào theo resolver này tại thời điểm này”, **không** trả lời “API nghiệp vụ đúng hay chưa”. TLS chứng minh một server có chứng thư hợp lệ cho hostname, **không** chứng minh account, environment hoặc API route đúng.

## 3. Phân loại lỗi trước khi chạm DNS

| Lỗi/response quan sát | Giai đoạn | Có HTTP response không? | Bước đầu |
|---|---|---|---|
| `UnknownHostException` | Name resolution | Không | Đọc exact hostname, resolver/search domain |
| Netty `UnknownHostException` hoặc DNS resolve timeout | Resolver async | Không | Xem Reactor Netty DNS config và Pod resolver |
| `UnresolvedAddressException` | Address chưa resolve ở socket layer | Không | Kiểm URI/InetSocketAddress/resolver |
| DNS NXDOMAIN | DNS server báo tên không tồn tại | Không | Kiểm FQDN/suffix/record |
| DNS SERVFAIL | Resolver không hoàn thành truy vấn | Không | Kiểm authoritative/forwarder/CoreDNS |
| DNS query timeout | Không nhận answer trong deadline | Không | Kiểm UDP/TCP 53, DNS service latency/network |
| `ConnectException: Connection refused` | IP/port có thể resolve; connect bị từ chối | Không | Kiểm port/service listener |
| `SocketTimeoutException` connect | Kết nối không lập đúng hạn | Không | Kiểm route/firewall/IPv6 |
| `SSLHandshakeException` | TLS peer/trust/SNI | Không phải HTTP response | Kiểm SAN, issuer, scheme, server cert |
| HTTP `421 Misdirected Request` | HTTP/TLS virtual host/routing | Có | Kiểm `Host`/`:authority`, SNI, pool reuse |
| HTTP `301/302/307/308` | Server yêu cầu redirect | Có | Kiểm Location target và redirect policy |
| HTTP `404/401/403` | HTTP application/gateway | Có | Kiểm correct endpoint/env/path/auth |
| HTTP `502/503/504` | Gateway/upstream failure | Có | Kiểm ingress/upstream routing/capacity |
| HTTP `200`, trả nhầm dữ liệu | Wrong environment/tenant/service | Có | Kiểm contract, endpoint identity và auth scope |

**Đừng đổi `UnknownHostException` thành “HTTP 503” trong metric** nếu không có response. Dùng `status=none`/`error_type=dns_resolution` ở HTTP attempt, final operation outcome theo hợp đồng.

### 3.1. DNS failure khác lỗi HTTP status

DNS thất bại xảy ra **trước** khi có request gửi đến origin. Vì thế Spring `RestClient.retrieve().onStatus(...)` hoặc `WebClient.retrieve().onStatus(...)` **không được gọi**. Phải xử lý I/O/client request exception và bảo toàn cause chain, không assert một HTTP status giả.

### 3.2. “Kết nối nhầm endpoint” có thể vẫn TLS PASS

Nếu cả `api.prod.example.invalid` và `api.sandbox.example.invalid` đều có certificate hợp lệ, gọi sai sandbox vẫn qua TLS thành công. Network tests phải kiểm **target environment, allowed hostname, API response markers, business contract và data isolation**, không chỉ truststore.

## 4. Khái niệm DNS cần phân biệt trong incident

| Thuật ngữ | Ý nghĩa | Caveat |
|---|---|---|
| **A** | Hostname → IPv4 | Một tên có thể có nhiều A |
| **AAAA** | Hostname → IPv6 | IPv6 có thể không reachable |
| **CNAME** | Alias → tên canonical | Cần theo chuỗi cuối để biết IP |
| **SRV** | Service discovery tên/port/prio | HTTP client URL thường không tự truy SRV |
| **TTL** | Thời gian DNS answer có thể được cache | OS/JVM/Netty caches có policy riêng |
| **NXDOMAIN** | Tên DNS không tồn tại trong truy vấn đó | Search suffix có thể khiến tên khác vẫn resolve |
| **NOERROR/NODATA** | Tên tồn tại nhưng thiếu record type hỏi | Ví dụ không có AAAA |
| **SERVFAIL** | DNS server thất bại xử lý | Không đồng nghĩa tên không tồn tại |
| **REFUSED** | DNS server từ chối truy vấn | Kiểm ACL/policy/view |
| **Timeout** | Không nhận answer đúng hạn | Network/forwarder/server load |
| **Recursive resolver** | Resolver xử lý truy vấn hộ client | Cache hoặc split DNS view |
| **Authoritative DNS** | Nơi công bố zone records gốc | Có thể đã cập nhật nhưng caches chưa |
| **Split-horizon DNS** | Nội bộ và bên ngoài trả answers khác | Không tự coi public DNS là “sự thật” của Pod |
| **Search domain** | Hậu tố áp cho tên chưa tuyệt đối | Có thể resolve nhầm Service namespace |
| **FQDN** | Fully qualified domain name | Dấu chấm cuối có thể tránh suffix theo resolver |
| **Negative caching** | Cache lookup thất bại | Có thể tiếp tục thấy lỗi sau DNS record fix |
| **DNS rebinding** | Tên thay answer giữa kiểm và connect | Security/SSRF risk nếu tin mỗi hostname |

### 4.1. Một `nslookup` thành công chưa chứng minh Java HTTP đã dùng cùng resolver

Ví dụ một container chạy:
- `nslookup` hỏi DNS nameserver được chỉ định.
- `getent hosts` thông qua libc/NSS (có thể tra `/etc/hosts`).
- JDK `InetAddress` dùng name service logic/cache của JVM và OS.
- Reactor Netty mặc định có **Netty asynchronous DNS resolver riêng**.
- Proxy có thể tự resolve destination ở bên kia tunnel.

Do đó cần xác định **runtime process, client library, resolver và network namespace thật**, không lấy kết quả laptop hoặc debug Pod khác làm kết luận.

## 5. URI trước DNS: kiểm scheme, host, port và path thực

Với `java.net.URI`, một URL có các thành phần:
- `scheme`: `http` hoặc `https`.
- `host`: hostname dùng để resolve khi direct connect.
- `port`: `-1` nếu chưa chỉ định; HTTPS thường default 443, HTTP 80.
- `rawPath`: raw encoded path.
- `rawQuery`: query string có thể chứa token/PII.
- `fragment`: không được gửi trong HTTP request target.
- `userinfo`: không nên cho phép với outbound integration endpoints.

Sai ký tự, đặt dấu `/` hoặc `@`, thêm port ở nhầm vị trí, truyền path chứa `https://...` có thể làm host khác với bạn nghĩ.

### 5.1. Java validation trước khi tạo HTTP client

```java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class PartnerEndpoints {
    private static final Set<String> ALLOWED_HOSTS =
        Set.of("api.billing.partner.example.invalid");

    public static URI validatedBaseUrl(String value) {
        URI uri = URI.create(value);

        String scheme = uri.getScheme();
        String host = uri.getHost();

        if (!"https".equalsIgnoreCase(scheme)
                || host == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null
                || uri.getRawQuery() != null) {
            throw new IllegalArgumentException(
                "Invalid partner base URL");
        }

        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new IllegalArgumentException(
                "Unexpected HTTPS port");
        }

        String canonicalHost =
            host.toLowerCase(Locale.ROOT);

        if (!ALLOWED_HOSTS.contains(canonicalHost)) {
            throw new IllegalArgumentException(
                "Unapproved partner destination");
        }

        return uri;
    }
}
```

Đây là **ví dụ whitelist cố định cho một đối tác**; production có thể cần Internationalized Domain Names/canonicalization, trailing-dot policy, IPv6 literals, approved port/path rules, proxy/redirect/DNS/IP checks. Không đưa raw `value` chứa credentials vào exception/log. Kiểm chính xác URI sau khi build request, không chỉ string cấu hình ban đầu.

### 5.2. Một URL đúng host nhưng sai port là lỗi kết nối, không DNS

```text
https://api.billing.partner.example.invalid:8444/v1/invoices
```

DNS vẫn có thể trả IP hợp lệ, nhưng port 8444 không listen và trả `Connection refused`. Đừng mở `/etc/hosts` hoặc thay DNS khi nguyên nhân thực là port/backend routing.

## 6. Bảng điển hình: hostname trong URL và host thực được dùng có thể khác

| Cấu hình/request | Host/endpoint cần điều tra |
|---|---|
| `baseUrl=https://api.prod.example.invalid` + relative path | Production hostname (nếu builder đúng) |
| `baseUrl=prod` + **absolute request URI sandbox** | Sandbox: baseUrl có thể bị bỏ qua |
| `HTTP_PROXY=http://proxy.internal:8080` | Client TCP tới proxy, target có thể do proxy resolve |
| `GET https://alias.example.invalid` (CNAME) | Alias → canonical → A/AAAA; TLS vẫn verify alias URL |
| `GET https://api.example.invalid` → 302 tới `login.example.invalid` | Redirect tạo **endpoint thứ hai** |
| `/etc/hosts` map alias → old IP | Resolver có thể lấy hosts file trước DNS |
| Kubernetes `http://inventory` | Service trong current namespace nếu search path phù hợp |
| Kubernetes `http://inventory.prod.svc.cluster.local` | Service `inventory` namespace `prod` (theo cluster domain) |
| DNS A có nhiều IP | Client có thể chọn một IP khác sau cache/round robin |
| IPv6 AAAA hiện diện | Client có thể chọn IPv6 trước tùy OS/provider/client |
| HTTP/2 pooled connection | Nhiều requests dùng socket/TLS session cũ |

**Không đặt `Host` HTTP header thủ công để “sửa DNS”** khi URL/connector vẫn trỏ nơi khác. Điều đó tạo sự lệch giữa DNS target, TLS SNI/certificate và HTTP virtual hosting.

## 7. Nguồn cấu hình: tìm endpoint cuối cùng trước khi xét hạ tầng

Một ứng dụng Spring Boot có thể nhận endpoint từ application YAML/properties, active profiles, environment variables, system properties, CLI args, config server, secrets hoặc runtime discovery. Thứ tự precedence tùy Boot version và nguồn cấu hình; **không suy đoán** từ một file `application.yml` bất kỳ.

### 7.1. Dùng typed configuration properties

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "partner.billing")
public record BillingEndpointProperties(
        URI baseUrl,
        String environment) {

    public BillingEndpointProperties {
        if (baseUrl == null) {
            throw new IllegalArgumentException(
                "partner.billing.base-url is required");
        }

        PartnerEndpoints.validatedBaseUrl(
            baseUrl.toString());

        if (!"production".equals(environment)) {
            throw new IllegalArgumentException(
                "Unexpected partner environment");
        }
    }
}
```

Đây là **mẫu minh họa policy cố định production**; môi trường test/staging cần validator/allowed host riêng, không cho caller chọn environment tùy ý. `@ConfigurationProperties` cần được đăng ký qua `@EnableConfigurationProperties` hoặc scan phù hợp. Dùng constructor validation/bean startup để **fail fast** trước khi phát request.

### 7.2. Checklist nguồn cấu hình khi có incident

- Application đang chạy version/build nào, active profile nào?
- `partner.billing.base-url` cuối cùng là host/port/scheme gì (chỉ log dạng đã sanitize)?
- Environment variables có ký tự newline/trailing spaces không?
- ConfigMap/Secret sau rollout có được Pod mới nhận không? Các Pod cũ có reload không?
- Có nhiều RestClient/WebClient beans cho cùng partner không?
- Một request method nào truyền absolute URI bỏ qua base URL không?
- URL có bị ghép thêm protocol, double slash, dấu `:`, placeholder literal `{HOST}` hoặc sai port không?
- Có default proxy/redirect/client-specific URI factory không?
- Outbound credential có bị gắn cho URI không được phê duyệt không?

**Ghi lại sanitized canonical target theo partner alias**, tránh log raw URL query, bearer token hoặc user identifiers.

## 8. Java InetAddress DNS cache: positive TTL và negative TTL

Java `InetAddress` giữ cache cho hostname resolution thành công và không thành công. Theo API Java 17, hai **security properties** liên quan:

- `networkaddress.cache.ttl`: positive lookup cache TTL (giây); mặc định có thể phụ thuộc implementation/security manager/runtime.
- `networkaddress.cache.negative.ttl`: negative lookup TTL; Java 17 mặc định thường là **10 giây**, trừ cấu hình runtime.
- Giá trị `0` có nghĩa không cache; `-1` là cache vô hạn theo property semantics.

**Lưu ý then chốt:** chúng là **Java security properties**, không phải system properties bình thường. `-Dnetworkaddress.cache.ttl=30` **không phải cách được hỗ trợ để đặt security property này**. Dùng `java.security`/additional security properties file hoặc `Security.setProperty` **rất sớm trước khi DNS lookup đầu tiên**. Tham khảo [Java SE 17 InetAddress](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html) và [AWS JVM DNS TTL guidance](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/jvm-ttl-dns.html).

### 8.1. Đọc security properties (không sửa toàn JVM trong test thông thường)

```java
import java.security.Security;

String positiveTtl =
    Security.getProperty("networkaddress.cache.ttl");
String negativeTtl =
    Security.getProperty("networkaddress.cache.negative.ttl");

System.out.println(
    "positiveTTL=" + positiveTtl);
System.out.println(
    "negativeTTL=" + negativeTtl);
```

Nếu property `null`, không suy ra TTL=0; JDK dùng default semantics. Không in raw target URLs/credentials trong debug output.

### 8.2. Tại sao thay DNS record rồi Java vẫn gọi IP cũ?

```text
t0       DNS A for partner = old IP
t1       JVM resolves and caches old IP
t2       authoritative DNS changed to new IP
t3       nslookup sees new IP
t4       HTTP client may reuse old DNS cache or pooled connection
t5       new connection after cache/connection refresh reaches new IP
```

Nếu JVM positive cache TTL còn hiệu lực hoặc socket cũ còn sống, kết quả `nslookup` ở t3 không chứng minh **process** đã chuyển sang new endpoint. Ghi rõ: DNS cache và HTTP connection pooling là **hai cơ chế độc lập**.

### 8.3. Vì sao negative cache kéo dài sự cố?

`t0` có NXDOMAIN do record chưa deploy, JVM cache thất bại. `t1` record xuất hiện nhưng Java vẫn dùng negative cached answer cho tới TTL. Bắt đầu bằng kiểm thời gian, resolver và TTL; đừng restart toàn cluster đồng thời vì vừa có thể gây thundering herd vừa che root cause.

## 9. Java diagnostic: InetAddress.getAllByName dùng đúng runtime

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

String approvedHost =
    "api.billing.partner.example.invalid";

try {
    InetAddress[] addresses =
        InetAddress.getAllByName(approvedHost);

    System.out.println(
        "addresses=" +
        Arrays.stream(addresses)
            .map(InetAddress::getHostAddress)
            .toList());

} catch (UnknownHostException e) {
    System.err.println("dns_resolution_failed");
}
```

Chạy trong **cùng JVM/container/network namespace** nếu cần so với actual RestClient transport. Không expose raw resolved private IPs cho public logs nếu đó là topology-sensitive information; dùng privileged diagnostics.

**Quan trọng:** Kết quả `InetAddress.getAllByName` không nhất thiết bằng Netty async resolver trong WebClient, cũng không nhất thiết bằng proxy resolution. Đây là **diagnostic cho JVM resolver**, không phải proof của mọi transport.

### 9.1. UnknownHostException là một nhóm triệu chứng, không phải bằng chứng duy nhất về NXDOMAIN

JDK có thể map nhiều nguyên nhân resolution failure thành `UnknownHostException`, tùy resolver/OS/provider. Không suy “NXDOMAIN” chỉ từ Java exception. Muốn phân biệt NXDOMAIN/SERVFAIL/timeout/NODATA, cần DNS query log/traces hoặc công cụ resolver thích hợp tại same environment.

## 10. Quy trình triage 5 phút đầu: cố định bằng chứng, tránh thử mù

### 10.1. Năm câu hỏi mở đầu

1. Host được yêu cầu chính xác là gì sau URI building? Scheme/port/path nào?
2. Failure là DNS, TCP, TLS, HTTP hay **business response sai**?
3. Chỉ xảy ra ở một Pod/namespace/node/AZ hay mọi replicas?
4. Đây là incident sau rollout/config/DNS/ingress/certificate/proxy change không?
5. Có secret/token/PII nào trong headers/query cần hạn chế khi thu thập log không?

### 10.2. Thu thập thông tin an toàn trước thay đổi

- UTC timestamp, request correlation ID, partner alias, app version, Pod/node/namespace (trong hệ thống nội bộ được phép).
- Canonical hostname/scheme/port, không raw URL query nếu chứa secrets.
- Exception class và cause chain **đã sanitize**, DNS phase duration nếu có.
- Resolver configuration và kết quả A/AAAA từ **Pod bị lỗi**.
- Whether a proxy or service mesh exists and outbound destination.
- TLS certificate SAN/issuer/fingerprint metadata nếu handshake đã tới peer.
- HTTP response status + server/gateway identification headers được phép.
- Last DNS/config/deployment changes và rollout progression.

**Không** tạo test requests tới production payments/POST chỉ để xác minh DNS; ưu tiên read-only health endpoint/GET đã được phép, không tự đẩy mã bí mật vào curl verbose logs.

## 11. Linux: hỏi DNS, hỏi hệ thống tên và thử HTTPS riêng biệt

Để tái hiện sự cố, chạy công cụ **ở đúng container/network namespace** đang lỗi. Những host/IP trong lệnh là ví dụ không có dịch vụ thật; thay bằng endpoint đã được bộ phận mạng phê duyệt khi thực hành.

### 11.1. So sánh DNS với system name service

```bash
cat /etc/resolv.conf
getent ahosts api.billing.partner.example.invalid

dig api.billing.partner.example.invalid A
dig api.billing.partner.example.invalid AAAA
dig api.billing.partner.example.invalid CNAME

# Chỉ dùng DNS server được cấp quyền; 192.0.2.53 là placeholder.
dig @192.0.2.53 api.billing.partner.example.invalid A
```

`getent` đi qua libc/NSS và có thể đọc `/etc/hosts`, còn `dig` thực hiện DNS query theo logic riêng. **Kết quả có thể khác Java `InetAddress` và Netty async DNS resolver**. Tránh dùng public DNS (ví dụ 8.8.8.8) làm nguồn sự thật cho private/split-horizon DNS của công ty.

### 11.2. Phân biệt DNS/HTTP bằng curl

```bash
curl --fail-with-body --silent --show-error \
  --connect-timeout 3 --max-time 8 \
  "https://api.billing.partner.example.invalid/health"

curl --head --max-time 8 \
  "https://api.billing.partner.example.invalid/health"
```

`--head` phát HEAD; một số APIs không hỗ trợ HEAD và trả 405 dù endpoint đúng. `--fail-with-body` có thể in nội dung phản hồi chứa dữ liệu nhạy cảm; chỉ dùng endpoint health/read-only đã được phép và không upload raw payload vào incident ticket. Không dùng `-k`/`--insecure` để bỏ TLS validation.

### 11.3. Pin một IP để cô lập DNS bằng curl --resolve

Nếu có **IP được nhóm mạng xác minh** và muốn xem hostname resolve sai hay target hỏng:

```bash
curl --resolve "api.billing.partner.example.invalid:443:203.0.113.10" \
  --connect-timeout 3 --max-time 8 \
  "https://api.billing.partner.example.invalid/health"
```

`203.0.113.10` là IP TEST-NET dùng trong tài liệu. `curl --resolve` gán hostname:port→IP trong DNS cache cục bộ curl nhưng vẫn dùng hostname gốc trong HTTPS URL; thông thường giữ HTTP Host, TLS SNI và hostname certificate verification. Thay thẳng URL thành `https://203.0.113.10` có thể gây certificate mismatch/virtual host sai và **không** phải thử nghiệm tương đương. Chỉ dùng khi điểm đích đã approved, không bypass egress security controls.

## 12. Windows PowerShell: kiểm DNS và kết nối riêng

Windows desktop có thể có DNS/VPN khác WSL/Docker/Kubernetes. Lệnh minh họa:

```powershell
Resolve-DnsName api.billing.partner.example.invalid -Type A
Resolve-DnsName api.billing.partner.example.invalid -Type AAAA
Get-DnsClientServerAddress

# Chỉ xác minh TCP connect, không kiểm TLS/HTTP identity:
Test-NetConnection api.billing.partner.example.invalid -Port 443

# Dùng curl.exe để không nhầm alias Invoke-WebRequest:
curl.exe --connect-timeout 3 --max-time 8 "https://api.billing.partner.example.invalid/health"
```

`Test-NetConnection` thành công không chứng minh đúng SAN, tenant, path hay API version. `Resolve-DnsName` cũng không phản ánh nguyên trạng Java/Netty DNS cache. Đừng đăng toàn bộ environment variables vì chúng có thể chứa token, proxy password và thông tin nội bộ.

### 12.1. Khi chỉ CI Windows lỗi

Đối chiếu:
- Active DNS interface/VPN và search suffix.
- Proxy configuration trong user session và JVM process.
- `hosts` file, `Get-DnsClientServerAddress`, IPv4/IPv6 route.
- Containerized runtime vs host OS.
- Cấu hình domain/port được app chọn sau property precedence.
- Kết quả trong **chính Java process** và actual client backend.

## 13. Kubernetes: tên Service ngắn phụ thuộc namespace

Ở Kubernetes, tên `inventory` trong Pod namespace `orders` thường được thử là `inventory.orders.svc.cluster.local`, còn Service `inventory` namespace `prod` cần gọi rõ `inventory.prod.svc.cluster.local` (giả định cluster domain `cluster.local`). Một Pod ở namespace khác có thể resolve **cùng short name sang Service khác**.

### 13.1. Ví dụ resolv.conf

```text
nameserver 10.96.0.10
search orders.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

`ndots:5` làm các resolver thường thử search suffix trước với hostname có số dots ít hơn 5. Một external hostname có 4 dots có thể gây nhiều DNS queries thử suffix; mức độ phụ thuộc resolver/client. Dấu chấm cuối DNS FQDN có thể thay search logic, nhưng **không sửa HTTPS URL production một cách tùy tiện** vì TLS/Host/SNI có thể bị ảnh hưởng.

### 13.2. Kiểm từ Pod lỗi, không từ laptop

```bash
kubectl exec -n orders POD_NAME -- cat /etc/resolv.conf
kubectl exec -n orders POD_NAME -- nslookup inventory.prod.svc.cluster.local
kubectl exec -n orders POD_NAME -- nslookup api.billing.partner.example.invalid

kubectl get svc -n prod inventory -o wide
kubectl get endpointslice -n prod -l kubernetes.io/service-name=inventory
```

Không phải mọi production image đều có `nslookup`; dùng ephemeral debug container đã phê duyệt với cùng DNS/network assumptions. `EndpointSlice`/Service selector/port mapping cần kiểm: DNS trả đúng **ClusterIP** nhưng Service chọn sai Pods vẫn là **wrong endpoint**.

### 13.3. DNS policy khác theo Pod

`ClusterFirst` thường truy cluster DNS, `Default` có thể kế thừa node resolver, và hostNetwork Pods có thể cần `ClusterFirstWithHostNet`. Đừng sao chép workaround Linux sang Windows nodes; cách xử lý service DNS/search khác nhau. Tài liệu: [Kubernetes DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

## 14. Kubernetes CoreDNS: runbook không sửa cluster theo phỏng đoán

Khi nhiều Pods không resolve được Service names hoặc external FQDN, điều tra CoreDNS:

```bash
kubectl get svc -n kube-system kube-dns -o wide
kubectl get pods -n kube-system -l k8s-app=kube-dns -o wide
kubectl logs -n kube-system -l k8s-app=kube-dns --tail=100
kubectl get configmap -n kube-system coredns -o yaml
```

Các lệnh có thể yêu cầu RBAC và lộ topology config; dùng quyền tối thiểu. Kiểm:
- CoreDNS Pods ready/restarts, endpoints của `kube-dns`.
- `kubernetes` plugin, `forward` rules, stub domains, cache, loop detection.
- Upstream DNS availability và forwarding loops.
- UDP/TCP port 53 network policies, overloaded resolvers.
- Pod `dnsPolicy`, `dnsConfig`, `resolv.conf`/`ndots`.
- Whether only one AZ/node/namespace sees SERVFAIL.
- Timing khi config/zone/forwarder vừa thay đổi.

Nếu CoreDNS hiện healthy nhưng chỉ Java WebClient fail, kiểm Netty resolver cache/search settings và actual HTTP proxy trước khi restart DNS cluster. Tài liệu: [Kubernetes Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/).

### 14.1. Đừng restart CoreDNS làm bước “thử” đầu tiên

Restart cả DNS service có thể làm tăng độ trễ toàn cluster, mất cache, gây thundering herd hoặc che root cause. Mọi remediation thay Corefile/restart phải theo change/incident ownership, có rollback và xác minh blast radius.

## 15. Split-horizon DNS: cùng hostname nhưng IP khác theo mạng

Ví dụ **địa chỉ tài liệu**, không phải hệ thống có thật:

```text
Public recursive DNS:
  api.billing.partner.example.invalid → 203.0.113.10

Private VPC DNS:
  api.billing.partner.example.invalid → 192.0.2.25

VPN DNS:
  api.billing.partner.example.invalid → 192.0.2.30
```

Split DNS có thể là thiết kế đúng: public service và private endpoint phục vụ những mạng khác nhau. Một IP khác không tự là lỗi. Cần so **expected DNS view** theo region/VPC/namespace/cluster/network policy:

1. Pod thuộc network/namespace nào?
2. Nameserver nào trả answer?
3. Query đã qua forwarder, node-local DNS cache hay proxy DNS capture chưa?
4. Thời điểm và TTL của answer?
5. IP trả về thuộc service/VIP/pool đích đã đăng ký không?
6. HTTPS certificate và authenticated service identity có khớp không?
7. Business response có nhận đúng environment/tenant không?

### 15.1. HTTP 200 từ sai môi trường nguy hiểm hơn một DNS fail

Một request tới sandbox có certificate hợp lệ và trả 200 vẫn có thể ghi **sai dữ liệu**. Đặt approved environment→endpoint map, token audience/client registration đúng, kiểm business object scope và service identity sau routing. Không dựa riêng vào success status hoặc TLS PASS.

## 16. IPv4/IPv6: có DNS answer vẫn có thể kết nối thất bại

Một tên có thể trả cả A và AAAA:

```text
api.billing.partner.example.invalid A    192.0.2.40
api.billing.partner.example.invalid AAAA 2001:db8::40
```

Các IP là tài liệu. Nếu IPv6 routing/firewall hỏng nhưng client ưu tiên AAAA, sẽ có `ConnectException`/timeout dù resolver đã trả địa chỉ hợp lệ. Nếu port 443 không listen, `Connection refused` cũng không phải DNS lookup failure.

### 16.1. Phân tích address family

```bash
dig api.billing.partner.example.invalid A
dig api.billing.partner.example.invalid AAAA

# Chỉ với URL health/read-only có phép:
curl -4 --connect-timeout 3 --max-time 8 https://api.billing.partner.example.invalid/health
curl -6 --connect-timeout 3 --max-time 8 https://api.billing.partner.example.invalid/health
```

`curl -4/-6` là công cụ chẩn đoán, không chứng minh JDK/Netty cùng chọn IP/route/proxy. Cần actual transport logs/peer address khi có quyền.

### 16.2. Khi nào không nên bật preferIPv4Stack

JDK có `java.net.preferIPv4Stack`/`java.net.preferIPv6Addresses`, nhưng chúng là JVM-wide knobs và có thể ảnh hưởng tất cả clients, làm IPv6-only endpoint không hoạt động. Không dùng `-Djava.net.preferIPv4Stack=true` làm “fix DNS” mặc định; chỉ thay khi xác nhận lỗi ở IPv6 layer và có thử nghiệm trên JDK/runtime thật.

### 16.3. DNS record mới không làm pool ngắt socket cũ

Nếu HTTP/2 connection đã mở qua IPv4, DNS mới trả IPv6 không có nghĩa request tiếp theo sẽ dùng IPv6. Khi cần kiểm record migration/failover, tạo connection mới trong test, đo remote peer và không dựa một HTTP 200 trên pooled socket cũ.

## 17. JDK HttpClient: proxy, redirects và actual resolver path

Java 17 `java.net.http.HttpClient` hỗ trợ `ProxySelector`, `connectTimeout`, `followRedirects`, `sslContext`, `send`/`sendAsync`, nhưng không có builder-level general DNS resolver hook như Reactor Netty.

### 17.1. Một client có redirect tắt

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create(
            "https://api.billing.partner.example.invalid/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> result = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

Không gọi `proxy(...)` **không bảo đảm direct connect**: HttpClient có thể dùng default `ProxySelector` của JVM. Kiểm proxy của **actual process**, không chỉ local terminal's `HTTP_PROXY`/`HTTPS_PROXY` variables (Java không nhất thiết dùng env variables giống curl).

### 17.2. Ví dụ proxy explicit

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;

HttpClient viaProxy = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        new InetSocketAddress(
            "proxy.corp.example.invalid", 8080)))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Khi HTTPS qua CONNECT, có thể **proxy** resolve destination, còn JVM chỉ resolve proxy hostname. Vì vậy `InetAddress.getAllByName(destination)` thành công/thất bại chưa đủ chứng minh request qua proxy chạy hay không.

### 17.3. Redirect là một origin mới

Nếu bật `followRedirects(ALWAYS)`, server có thể phát `Location: https://other.example.invalid/...`. Một logical call có thể trở thành hai network requests tới hai origins. Không gửi bearer token/cookie của partner A qua redirect không allowlist; để troubleshoot nên tắt auto redirect và inspect `Location` được sanitize.

## 18. Spring RestClient: baseUrl bị absolute URI bỏ qua

[Spring Framework 6.2 RestClient.Builder](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/client/RestClient.Builder.html) ghi rõ: nếu request URI là **absolute URL**, builder `baseUrl` **bị bỏ qua**.

### 18.1. Ví dụ sai endpoint không do DNS

```java
RestClient partner = RestClient.builder()
    .baseUrl("https://api.prod.partner.example.invalid")
    .build();

// Absolute URI làm client gọi sandbox:
String body = partner.get()
    .uri("https://api.sandbox.partner.example.invalid/v1/prices")
    .retrieve()
    .body(String.class);
```

Cấu hình bean đúng production nhưng lời gọi thực đi sandbox. Sửa tại gateway bằng việc **chỉ dùng relative paths** và cố định approved endpoint per partner, không cho caller cung cấp absolute URI tùy ý.

### 18.2. Đúng hơn: URI template

```java
String body = partner.get()
    .uri("/v1/prices/{id}", productId)
    .retrieve()
    .body(String.class);
```

`productId` được validate/encode qua URI template, không ghép raw string từ untrusted input. Kiểm `uriBuilderFactory` custom: nó có thể ghi đè `baseUrl` theo builder contract.

### 18.3. ResourceAccessException không chỉ là DNS

Spring RestClient có thể wrap `UnknownHostException`, `ConnectException`, `SSLHandshakeException` trong `ResourceAccessException` tùy `ClientHttpRequestFactory`. Phân loại theo cause chain; `retrieve().onStatus(...)` chỉ chạy khi có HTTP response. Nếu REST client factory bị thay khi cấu hình SSL/proxy, DNS/connect/pool behavior cũng có thể đổi.

## 19. Spring WebClient: reactive subscription, URI và resolver riêng

`WebClient` thường trả cold publisher: chưa subscribe thì chưa có outbound request. Netty DNS errors có thể xuất hiện như `WebClientRequestException` với cause `UnknownHostException` hoặc Netty resolver-specific exception, không phải `WebClientResponseException` có HTTP status.

### 19.1. Cố định base URL và dùng relative path

```java
WebClient catalog = WebClient.builder()
    .baseUrl("https://api.prod.partner.example.invalid")
    .build();

Mono<String> response = catalog.get()
    .uri("/v1/prices/{id}", productId)
    .retrieve()
    .bodyToMono(String.class);
```

WebClient cũng có URI builder semantics cho absolute URLs: đừng gắn global default bearer token nếu call sites có thể thay origin. Kiểm redirect policies và credential scope cho từng approved partner.

### 19.2. Guard filter là một lớp, không phải SSRF solution toàn diện

```java
ExchangeFilterFunction guard = (request, next) -> {
    URI target = request.url();

    if (!destinationPolicy.isApproved(target)) {
        return Mono.error(new SecurityException(
            "Blocked outbound destination"));
    }

    return next.exchange(request);
};
```

`destinationPolicy` là service do app triển khai, kiểm scheme/host/port. Chỉ kiểm hostname trong filter **không ngăn toàn bộ DNS rebinding hoặc redirect/proxy routing**: cần egress/IP controls tại connect và per-hop validation. Không đưa target raw query/token vào metric labels.

### 19.3. Java InetAddress diagnostic không chứng minh Netty DNS

Mặc định Reactor Netty dùng **asynchronous Netty DNS resolver**, không nhất thiết cùng caching/name-service với `InetAddress`. Một `getAllByName` thành công nhưng WebClient `UnknownHost` vẫn có thể do resolver search/negative cache/config khác. Tách rõ actual connector được sử dụng khi điều tra.

## 20. Reactor Netty: DNS query timeout và cache là chính sách riêng

Theo [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html), HttpClient DNS resolver hỗ trợ query timeout, cache TTL, search domains, ndots và address types.

### 20.1. Ví dụ per-client resolver settings

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
    .resolver(spec -> spec
        .queryTimeout(Duration.ofSeconds(2))
        .cacheMaxTimeToLive(Duration.ofSeconds(30))
        .cacheNegativeTimeToLive(Duration.ofSeconds(2)))
    .responseTimeout(Duration.ofSeconds(5));

WebClient web = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(netty))
    .baseUrl("https://api.prod.partner.example.invalid")
    .build();
```

Giá trị 2s/30s/2s/5s chỉ minh họa. `queryTimeout` là giới hạn **mỗi DNS query**, không phải overall operation deadline. `responseTimeout` không tự bao hết pool acquire, retries, DNS search iterations, backoff và business validation. Các Netty cache options không tự thay `networkaddress.cache.ttl` của JVM.

### 20.2. Kiểm ndots/searchDomains/maxQueriesPerResolve

Resolver có `ndots`, `searchDomains`, `resolvedAddressTypes`, `maxQueriesPerResolve`, `roundRobinSelection`, `cacheMinTimeToLive` và `cacheNegativeTimeToLive`. Search domains từ OS có thể sinh nhiều lookups cho một external name trong Pod. Tăng `maxQueriesPerResolve` hoặc tắt cache có thể tạo DNS query storm khi upstream chậm. Instrument DNS query latency/count trước khi thay.

### 20.3. Dùng JVM resolver để so sánh trong test có kiểm soát

```java
import io.netty.resolver.DefaultAddressResolverGroup;

HttpClient comparison = HttpClient.create()
    .resolver(DefaultAddressResolverGroup.INSTANCE);
```

Đây là alternate resolver path, có thể blocking/caching semantics khác và **không** là fix production mặc định. Nếu custom resolver này làm lỗi biến mất, cần xem khác biệt DNS policy/cache/search, không kết luận Netty “bị hỏng”.

### 20.4. Proxy đổi phía chịu trách nhiệm resolve destination

Khi Reactor Netty được cấu hình proxy mà không custom resolver, nó có thể dùng `NoopAddressResolverGroup` để giao DNS target host cho proxy. Nếu thêm explicit resolver, client có thể bị yêu cầu resolve target **tại phía client**, khiến proxy setup vốn đang chạy thành `UnknownHostException`. Cần test actual version/network path, không suy chỉ từ local `nslookup`. Xem mục [Proxy Support](https://projectreactor.io/docs/netty/release/reference/http-client.html#proxy-support).

## 21. Proxy: TCP peer và upstream origin không nhất thiết là một

Với HTTP proxy, một request HTTPS có thể đi theo đường:

```text
Application
  → TCP connect to proxy.corp.example.invalid:8080
  → HTTP CONNECT api.billing.partner.example.invalid:443
  → Proxy resolves target and opens upstream connection
  → TLS handshake through tunnel to target
  → HTTPS GET /health
```

Khi đó:
- DNS resolution **tại client** có thể chỉ xảy ra với `proxy.corp.example.invalid`.
- DNS resolution **tại proxy** mới quyết định IP đích.
- `curl --noproxy`, `nslookup target` và JDK `InetAddress` trên client có thể không trùng actual request path.
- Network egress policy tới **proxy** khác policy proxy→origin.
- Proxy có thể trả `407 Proxy Authentication Required`/`502 Bad Gateway`; không tự suy DNS thất bại bên client.

### 21.1. Diagnostic decision tree cho proxy

```mermaid
flowchart TD
  A["HTTP client fails"] --> B{"Proxy configured?"}
  B -->|No| C["Resolve destination + connect directly"]
  B -->|Yes| D{"Can resolve/connect proxy?"}
  D -->|No| E["Proxy DNS/TCP incident"]
  D -->|Yes| F{"CONNECT accepted?"}
  F -->|407| G["Proxy authentication"]
  F -->|No / 502| H["Proxy policy / target DNS / upstream routing"]
  F -->|Yes| I{"TLS handshake to expected hostname?"}
  I -->|No| J["SNI / certificate / interception / wrong endpoint"]
  I -->|Yes| K["HTTP route/business response"]
```

Proxy `CONNECT` không tự có nghĩa TLS peer là proxy. Với **TLS inspection** được tổ chức phê duyệt, proxy có thể terminate và tái tạo TLS, trình certificate do corporate CA ký cho hostname. Khi đó phải kiểm chính sách corporate trust, proxy identity và data handling — không “fix” bằng trust-all.

### 21.2. HTTP_PROXY/HTTPS_PROXY không thống nhất giữa libraries

`curl`, Java HTTP stack, Netty và Apache/OkHttp có cách đọc môi trường, default proxy selector, system properties và client-specific proxy settings **khác nhau**. `HTTPS_PROXY` tồn tại ở Pod không bảo đảm WebClient/HttpClient đã sử dụng nó; ngược lại, JDK `ProxySelector.getDefault()` có thể chọn proxy dù engineer không nhìn thấy env variable. Chỉ kết luận sau khi xem **actual client configuration**.

### 21.3. Proxy NO_PROXY và địa chỉ private

`NO_PROXY`/`http.nonProxyHosts`/`nonProxyHosts` có cú pháp và semantics khác nhau giữa các clients. Local `127.0.0.1` cần direct route trong test nhưng app có thể vẫn gửi qua proxy. Một proxy được yêu cầu cho outbound partner không nên bị bypass bởi untrusted destination input. Policy egress/proxy phải định nghĩa per trust boundary và có integration tests.

## 22. TLS SNI, certificate SAN và HTTP Host là ba lớp nhận dạng

Khi HTTPS client gọi:

```text
https://api.billing.partner.example.invalid/v1/invoices
```

Thường:
- **DNS target name**: `api.billing.partner.example.invalid`.
- **TLS SNI**: tên host dùng để server chọn certificate/vhost (trong trường hợp có SNI).
- **TLS hostname verification**: certificate phải được tin và có **SAN** phù hợp hostname URL.
- **HTTP/1.1 Host** hoặc **HTTP/2 :authority**: cơ sở cho HTTP virtual host/API gateway routing.
- **Path**: `/v1/invoices` sau routing.
- **Upstream cluster/service**: backend ingress/gateway chọn.

### 22.1. Ví dụ sai vhost dù IP đúng

```text
DNS api.billing.partner.example.invalid → 192.0.2.45

Listener 192.0.2.45:443:
    SNI/Host api.billing.partner.example.invalid → billing prod
    SNI/Host sandbox.partner.example.invalid → sandbox
    other/missing Host                        → default backend 404
```

DNS trả IP đúng listener nhưng app tự set `Host: sandbox.partner.example.invalid` có thể khiến gateway chọn sandbox; TLS SNI có thể vẫn là prod, tạo mâu thuẫn. Không tự sửa Host/SNI để “đi đúng API”; hãy sửa origin/hostname/path và cấu hình gateway/ingress theo contract.

### 22.2. TLS hostname mismatch không phải lỗi DNS

Client nhận `SSLHandshakeException` hoặc `SSLPeerUnverifiedException` khi cert SAN sai/trust fail; DNS đã có thể thành công và TCP connect đã xảy ra. Không tắt hostname verification hoặc dùng `InsecureTrustManagerFactory` để làm test/production qua được. Kiểm:
- URL host đúng, không phải IP literal khác SAN.
- Certificate chain/truststore thuộc partner/environment.
- SNI có giúp server chọn đúng vhost.
- TLS interception proxy được phê duyệt và truststore đúng.
- Server time/expiry/certificate rotation.
- Retry policy không mù quáng lặp một handshake config error.

### 22.3. HTTP 421 Misdirected Request

HTTP `421` có thể báo request được gửi tới server không thể hoặc không muốn trả cho target authority, ví dụ HTTP/2 connection coalescing/misrouting và virtual host mismatch. Nó **có HTTP response**, khác DNS failure. Kiểm `:authority`, connection reuse, proxy, SNI và gateway route; không tự gắn giả `Host` để bypass virtual-host checks.

## 23. Redirect sang endpoint khác: kết nối nhầm nơi sau bước đầu hợp lệ

Một request ban đầu tới đúng host vẫn có thể rẽ sang origin khác:

```mermaid
sequenceDiagram
  participant C as HTTP client
  participant A as Approved API origin
  participant B as Other origin
  C->>A: GET /v1/prices
  A-->>C: 302 Location https://other.example.invalid/login
  Note over C: Client redirect policy?
  alt Auto-follow allowed
      C->>B: GET /login
      B-->>C: 200 page/JSON
  else Redirect disabled
      C-->>C: Expose 302 + sanitized Location
  end
```

Nếu logging chỉ ghi **final HTTP 200**, người vận hành có thể cho rằng API A hoạt động bình thường, trong khi request thật đã gọi B. Dấu hiệu:
- Response `Content-Type=text/html` thay vì JSON.
- Server headers/trace identifiers khác.
- OAuth token audience mismatch.
- Wrong response shape nhưng HTTP status 200.
- Mất/mang nhầm cookies qua redirect.
- Different DNS answers between first and redirected hosts.

### 23.1. Redirect security policy

- Với partner API server-to-server, ưu tiên `Redirect.NEVER` hoặc per-hop allowlist rõ.
- Nếu contract bắt buộc redirect, kiểm scheme HTTPS, approved host/port, DNS/IP/egress và credential scope **mỗi hop**.
- Không tự forward `Authorization` hoặc `Cookie` cross-origin.
- Method semantics của 301/302/303/307/308 có thể khác theo client/version; đặc biệt POST uploads không tự động replay an toàn.
- Giới hạn số redirects và overall deadline; không vào loop A↔B.
- Log target alias/redirect count, **không raw Location query** vì có thể chứa secret.
- Test adversarial Location như `http://127.0.0.1/...` hoặc `https://metadata...` và xác minh bị từ chối bởi egress policy.

### 23.2. Đừng cho absolute redirects vượt trust boundary

Một hostname đang được allowlist ban đầu **không làm mọi Location từ server ấy trở thành allowlisted**. Cần xác thực target mới trên application và transport/egress level. Việc redirect tới URL có userinfo, fragment, non-HTTPS scheme hoặc private metadata address phải được xử lý theo outbound security policy.

## 24. Wrong endpoint trong cùng một host: path, version và routing

Ngay cả khi DNS, TCP và TLS đều đúng, HTTP vẫn có thể đi nhầm:

| Tình huống | Biểu hiện | Điều cần kiểm |
|---|---|---|
| `baseUrl=/v1` và request path `/v1/items` | `/v1/v1/items` | URI joining semantics |
| Version `/v2` thay `/v1` | 404/422 hoặc schema khác | Endpoint contract |
| Gateway stripPrefix sai | 404 tại downstream | Ingress rewrite/path routing |
| Service selector chọn app cũ | HTTP 200 schema cũ | Kubernetes labels/EndpointSlices |
| Split traffic canary không như policy | Một tỷ lệ requests sai | Weights/canary deployment |
| Blue/green switch không đồng bộ | Pods cũ và mới cùng serving | DNS TTL + gateway + pool |
| Tenant routing header sai | 200 nhưng dữ liệu tenant khác | Auth scope, tenant validation |
| HTTP method sai | 405 hoặc side effect khác | Method + request body |
| Trailing slash/URL encoding | 404/redirect | URI builder rules |
| Proxy path rewrite | Request origin path khác | Reverse proxy rules |

### 24.1. Không chỉ so host string

Một approved host có thể phục vụ **nhiều API contracts**, bao gồm sandbox và production qua path hoặc credentials. Định danh outbound request cần bao:
- Approved environment.
- Host/port/scheme.
- Exact API path template/version/method.
- OAuth2 client registration/audience/scope.
- Expected service identity và response schema.
- Business object/tenant validation.

Khi incident response thấy HTTP 200 từ expected host, vẫn cần đối chiếu **contract markers**. Không dùng raw response data chứa PII để “in ra xem”.

### 24.2. HTTP 404 không phải bằng chứng DNS sai

Nếu request có HTTP status 404, DNS resolution/TCP/TLS ở ít nhất một network path đã đủ để đến HTTP server (hoặc proxy/gateway trả 404). Điều cần điều tra là **server nào trả 404**, Host/authority/path và routing, không phải sửa JVM DNS cache trước tiên.

## 25. DNS cache và connection reuse là hai layers độc lập

Giả sử DNS của service chuyển từ IP A sang B:

```text
t0: Resolver trả A, JVM/Netty cache A
t1: Pool mở TCP/TLS connection tới A
t2: Authoritative DNS thay A → B
t3: New dig/nslookup hỏi DNS nhận B
t4: Client vẫn có thể:
    - chọn A từ resolver cache
    - dùng existing pooled connection tới A (không DNS)
t5: Sau TTL/pool drain/new connection, client có thể tới B
```

**Không** chỉ kiểm DNS TTL. Cần:
- Effective positive/negative TTL ở đúng resolver.
- DNS record TTL, resolver-side cache, node-local/CoreDNS cache.
- Số pooled active/idle connections, lifetime, pending acquisition.
- HTTP/2 streams trên một connection.
- TLS session reuse/connection reestablishment.
- Gateway/LB IPs có thể ổn định dù backend Pod thay đổi.
- Graceful connection draining/termination timing khi rollout.

### 25.1. Cẩn thận với “đặt TTL=0 là fix”

Tắt cache có thể làm tăng số DNS queries/latency đáng kể, tạo bottleneck hoặc retry storm. Một số providers vẫn có cache ở DNS server, OS hay proxy; TTL=0 tại JVM không làm mọi tầng “live”. Thiết kế TTL theo DNS failover strategy, workload QPS, latency và provider/SLO, sau đó test.

### 25.2. TTL quá dài có thể giữ endpoint cũ

Nếu DNS record dành cho failover có TTL 30s nhưng JVM positive cache lâu hơn, client có thể tiếp tục dial IP cũ sau record update. Nếu pool còn connection tới IP cũ, ngay cả hết resolver TTL vẫn chưa đảm bảo chuyển. Runbook cần đo **peer routing** và kế hoạch drain connections.

### 25.3. Negative caching cũng ảnh hưởng rollout mới

Khi Service/record chưa tồn tại trong lúc app khởi động, Java/Netty có thể negative-cache query. Sau khi record xuất hiện, vài Pod có thể tiếp tục lỗi trong TTL. Không ồ ạt restart chỉ vì một Pod còn `UnknownHost`, hãy đo TTL, cache and retry budget.

## 26. DNS rebinding và SSRF: kết nối nhầm endpoint là một vấn đề bảo mật

Một attacker có thể tạo URL ban đầu resolve tới IP public “an toàn”, rồi đổi DNS answer sang IP internal/metadata khi HTTP client thực sự connect. Nếu gateway chỉ kiểm **hostname string** hoặc resolve trước một lần nhưng transport tự resolve lại, có race `check-time vs connect-time`. Ngoài ra, URL user-provided absolute có thể bypass RestClient/WebClient `baseUrl`.

### 26.1. Destination policy phải có nhiều tầng

1. Không cho phép caller tùy ý chỉ định outbound URL khi partner endpoint cố định.
2. Chỉ chấp nhận `https`, approved hosts/ports và valid URI syntax.
3. Chặn userinfo, ambiguous encodings, unexpected redirects và nonstandard schemes.
4. Xác định approved IP/CIDR ranges **theo trust boundary**, kiểm tại connect/egress nếu được.
5. Không gửi token/cookies tới origin chưa được xác thực.
6. Cố định proxy/egress routes, bảo vệ metadata/internal services bằng network ACL.
7. Dùng TLS hostname verification và truststore đúng, không trust-all.
8. Kiểm `Location` per redirect và address changes per new connection.
9. Ghi audit bounded partner alias/error class, không raw dangerous URL.
10. Test SSRF và DNS rebinding tại controlled test infrastructure.

### 26.2. Không block tất cả private IP một cách mù quáng

Một số integrations hợp lệ dùng **private endpoints trong VPC/Kubernetes**. Chính sách phải phân biệt **approved internal CIDRs** và IP ranges bị cấm, không viết generic “mọi RFC1918 đều xấu” hoặc “mọi RFC1918 đều được phép”. Kết hợp host allowlist, IP/port policy, network egress và service auth. [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

### 26.3. DNS rebinding không được “sửa” bằng sửa header Host

Host override thay HTTP routing, không khóa actual IP, không chứng minh TLS service identity. Nên sửa approved origin và enforce connection-time destination policy, không chuyển từ DNS validation sang “tin header Host do client tự đặt”.

## 27. Timeout: DNS, connect, handshake và HTTP response khác scope

Một HTTP operation có thể có những giai đoạn:

```text
logical operation start
  → rate limiter / bulkhead queue
  → resolver DNS queries
  → pool acquire
  → TCP connect
  → TLS handshake
  → request headers/body sent
  → response headers
  → response body
  → DTO validation
  → logical operation end
```

Thứ tự pool acquire và DNS có thể khác tùy backend/reuse; khi pooled connection đã có, một số phases không xảy ra. Đừng dùng `responseTimeout` rồi cho rằng nó bao hết DNS và connect.

### 27.1. Time budget cấp hai

| Budget | Dùng cho | Ví dụ |
|---|---|---|
| DNS query timeout | Một query/truy vấn resolver | 2s per query |
| Connect timeout | TCP connection setup | 2s |
| TLS handshake timeout | TLS negotiation | 3s |
| Response timeout | Chờ/read response theo backend semantics | 5s |
| Pool acquire timeout | Chờ connection capacity | 500ms |
| **Operation deadline** | Toàn nghiệp vụ + retries/backoff | 8s |
| Retry backoff/quota | Khoảng chờ trước attempt tiếp theo | 100ms → 200ms → jitter |

Các số chỉ là ví dụ. Nếu client có DNS search suffixes, nhiều queries và retries, 2s mỗi query có thể tiêu nhiều hơn 2s. Kiểm **total deadline** và remaining budget trước attempt tiếp theo.

### 27.2. Không retry toàn bộ DNS failures vô hạn

- `NXDOMAIN` cho hostname cố định bị typo là cấu hình sai, retry nhiều lần không chữa.
- `SERVFAIL`/DNS timeout có thể transient, nhưng nếu cluster DNS outage, retry storm làm CoreDNS càng quá tải.
- IPv6 connect timeout cần network remediation/fallback policy, không retry mù trên same path.
- `SSLHandshakeException` SAN/trust sai thường fail-fast, không retry như HTTP 503.
- `HTTP 404` đến sai environment không nên retry cùng URL.
- Bất kỳ POST side effect nào cũng cần idempotency/reconciliation nếu có khả năng đã gửi request.

### 27.3. DNS failure trước khi gửi body khác unknown-outcome POST

Nếu chắc chắn resolution fail **trước khi network send**, remote side effect chưa xảy ra trên attempt ấy. Nếu `read timeout` sau POST body được gửi, remote có thể đã commit — **unknown outcome**. Classifier nên dựa phase evidence, không quy mọi `ResourceAccessException` vào cùng “safe retry”.

## 28. Cấu hình retry, rate limit và circuit breaker đúng loại lỗi

Một runbook cho GET read-only có thể:

| Lỗi | Retry? | Lý do |
|---|---|---|
| Typo hostname/NXDOMAIN xác nhận | Không cho đến khi sửa config | Không transient |
| DNS timeout/temporary SERVFAIL | Có thể, rất giới hạn | Không làm quá tải DNS |
| Connect refused trên IP đúng | Tùy deployment/health contract | Có thể service restart |
| Connect timeout trên IPv6 route hỏng | Tùy fallback/route | Không lặp vô ích cùng IP |
| TLS SAN/trust mismatch | Không | Security/config error |
| HTTP 401/403 | Không mặc định | Auth/scope policy |
| HTTP 404 từ wrong endpoint | Không | URL/route issue |
| HTTP 429 với Retry-After | Có điều kiện | Quota/deadline/idempotency |
| HTTP 503/502/504 | Có điều kiện | Retry budget, backoff, load |
| Body decode/schema mismatch sau 200 | Không mặc định | Contract change |
| POST timeout sau gửi body | Không mặc định | Unknown remote outcome |

### 28.1. Retry không được làm metric sai

Một operation có thể có 3 attempts (2 DNS failures + HTTP 200), nhưng final business outcome chỉ **một success**. Metric phải tách:
- `integration.operation.total` final outcomes.
- `http.client.requests`/HTTP attempt metrics network phase errors.
- `dns.lookup.duration`/`dns.lookup.failures` nếu có.
- `integration.retry.executed` attempts bổ sung.
- `origin.requests` (nếu proxy/server có metrics riêng).

**Lỗi trước network không tạo HTTP response**, nên metric status phải `none`/error_type không phải 500 giả.

### 28.2. Circuit breaker nên tránh gọi là partner outage khi DNS local hỏng

Nếu lỗi là Pod local DNS config (chỉ một replica), breaker theo toàn service/partner có thể mở và làm các replicas khỏe cũng bị chặn nếu dùng shared breaker state. Phân loại scope và alert local resolver vs upstream 5xx; đo lỗi theo Pod/node/region trong logs/traces, giữ metric labels cardinality bounded.

## 29. Observability: đo đúng địa chỉ và đúng scope, không lộ secrets

Mục tiêu có ba lớp:
1. **Logical operation**: order/createInvoice succeeded/failed/timed_out.
2. **HTTP attempt**: DNS/connect/TLS/HTTP status/body failure.
3. **Network/route**: resolver answer, proxy/gateway route, peer connection/ingress.

| Signal | Trường low-cardinality nên có | Trường không nên gắn vào metric label |
|---|---|---|
| Business operation | partner enum, operation enum, outcome enum | customer ID, invoice ID |
| HTTP attempt | method, URI template, status class, error_type enum | Raw URL/query, bearer token |
| DNS failures | resolver type, known partner name, failure category | Arbitrary attacker hostname |
| Pool/connect | named pool, transport, phase | IP từng client/node làm metric cardinality cao |
| Proxy | proxy alias, approved route group | Proxy auth secret |
| Redirect | count, approved/rejected outcome | Raw Location query |
| TLS | handshake error category, transport | Certificate private key, token |
| Routing | service alias, env enum | Full identity data/PII |

### 29.1. OpenTelemetry: DNS exception không có HTTP status

[OpenTelemetry HTTP span conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) minh họa HTTP client span có `server.address` là target hostname và `error.type=java.net.UnknownHostException` khi DNS fail, **không có `http.response.status_code`**. Cẩn trọng với `url.full` vì có thể mang signed query. Một HTTP span ở facade có thể không nhìn mọi transport redirects/proxy retries; instrument đúng tầng.

### 29.2. Không log cả java.net.UnknownHostException message tùy tiện

Một exception message thường chứa hostname; trong service nhận URL từ người dùng, hostname có thể là PII/exfiltration text hoặc arbitrary unique values. Logs nội bộ có thể cần sanitized target để điều tra, nhưng không làm Prometheus label `host=<raw input>`. Dùng partner alias cố định và `error_type=dns_unknown_host`, kèm correlation ID trong access-controlled traces/logs khi cần.

### 29.3. Micrometer Spring client observation có giới hạn

Spring RestClient/WebClient có `http.client.requests` Observation khi cấu hình `ObservationRegistry`, nhưng metric này biểu diễn client exchange theo instrumentation, **không nhất thiết là một DNS lookup, TCP connection hoặc một request origin**. Muốn biết DNS query latency cần transport resolver hooks/monitoring (Reactor Netty DNS resolver metrics hoặc DNS server metrics), không giả định tổng duration HTTP là DNS latency.

## 30. Runbook quyết định xử lý sự cố từng bước

```mermaid
flowchart TD
  A["Alert: HTTP client failure / wrong data"] --> B["Capture sanitized URI & error class"]
  B --> C{"Has HTTP response?"}
  C -->|No| D{"DNS or name resolver cause?"}
  C -->|Yes| E{"Expected origin + route + business contract?"}
  D -->|Yes| F["Same runtime resolver / Pod / search / TTL"]
  D -->|No| G["TCP / proxy / TLS / timeout phase"]
  F --> H{"Expected address/view?"}
  H -->|No| I["Config / DNS / CoreDNS / cache remediation"]
  H -->|Yes| G
  E -->|No| J["Config / redirect / gateway / vhost / tenant routing"]
  E -->|Yes| K["Partner HTTP error / business contract"]
  G --> L["Phase-specific remediation"]
  I --> M["Validate positive + negative tests"]
  J --> M
  K --> M
  L --> M
  M --> N["Observe success/error/latency and close incident"]
```

### 30.1. Quy trình thao tác của on-call

1. **Khoanh phạm vi:** ảnh hưởng caller nào, operations nào, replicas/namespaces/nodes/AZ nào; ưu tiên an toàn với side effects.
2. **Đọc app config thực:** endpoint alias, scheme/host/port/path/active profile và actual HTTP client backend.
3. **Phân loại error:** UnknownHost/DNS timeout vs TCP/TLS vs HTTP status vs wrong business response.
4. **Kiểm cùng runtime:** Pod `resolv.conf`, DNS A/AAAA/CNAME/TTL/rcode, resolver cache và DNS view.
5. **Kiểm DNS→route:** IP có approved, IPv4/IPv6 reachable, proxy/mesh được dùng hay không.
6. **Kiểm TLS/HTTP identity:** SNI, SAN/issuer, Host/:authority, gateway service/version và redirect chain.
7. **Kiểm cache/connection:** old JVM/Netty cache, negative caching, HTTP pool reuse, rollout.
8. **Giảm rủi ro:** bounded retries, rate limit, circuit/bulkhead; không gửi duplicate POST, không leak token.
9. **Đưa fix có owner:** config rollback/DNS record/forwarder/gateway route/secret update theo change process.
10. **Xác minh:** actual URI, fresh resolve/connection, GET health + expected service identity, negative tests, metrics ổn định.
11. **Theo dõi sau fix:** 5xx/UnknownHost/latency/attempt amplification theo partner và affected AZ; đối chiếu business outcomes.
12. **Lưu postmortem:** timeline, root cause, detection gap, blast radius, rollback và prevention tests.

### 30.2. Đừng bỏ qua an toàn khi khẩn cấp

Không:
- Tắt TLS cert validation/hostname verification.
- Import unverified CA hoặc đổi `/etc/hosts` toàn cluster.
- Đưa production bearer token vào `curl -v`/public ticket.
- Cho tất cả destination IP/port qua firewall chỉ để test.
- Bật retry POST chưa có idempotency.
- Restart CoreDNS toàn cluster khi chưa biết phạm vi.
- Đánh dấu solved chỉ vì một `nslookup` pass.

## 31. Ca sự cố A: Kubernetes Service tên ngắn resolve nhầm namespace

**Triệu chứng:** `POST /v1/reservations` tới `http://inventory` chạy tốt trong namespace `orders`, nhưng sau khi job scheduler chuyển sang namespace `staging` lại trả 200 với reservation ID thuộc sandbox.

**Timeline minh họa:**

```text
08:55 UTC: scheduler pod moved from namespace orders to staging
09:00 UTC: order integration succeeds at HTTP layer
09:03 UTC: business validation sees unexpected environment marker
09:05 UTC: on-call checks http://inventory target
09:08 UTC: inventory.staging.svc.cluster.local exists!
09:12 UTC: correct target should be inventory.prod.svc.cluster.local
09:20 UTC: config corrected and affected operations reconciled
```

**Root cause:** Tên ngắn `inventory` được DNS search suffix expand khác khi namespace thay đổi. DNS không “hỏng”: nó đã resolve đúng tên theo **namespace hiện tại**, nhưng sai **business endpoint contract**.

**Cách phát hiện:**
- Đọc Pod `/etc/resolv.conf` và namespace thực.
- Truy `inventory` và `inventory.prod.svc.cluster.local` từ same Pod.
- Kiểm `kubectl get svc/endpointslice` ở cả staging/prod.
- Đối chiếu approved service/environment identity và token audience.
- Kiểm business outcome đã ghi trong DB; không chỉ HTTP status.
- Kiểm affected requests từ rollout time, không xóa dấu vết.

**Khắc phục:** dùng FQDN/explicit Service namespace và environment-scoped configuration đã validate, kiểm data isolation, reconcile reservations tạo sai. **Không** sửa bằng cách thêm `/etc/hosts` vào từng Pod.

**Phòng ngừa:** regression test “same short name in two namespaces” phải fail policy, smoke test approved service ID, config review khi đổi namespace, service mesh routing/namespace labels có owner.

## 32. Ca sự cố B: authoritative DNS đã đổi nhưng JVM/HTTP pool vẫn đi IP cũ

**Triệu chứng:** `dig` trong Pod trả new IP, nhưng một subset Java replicas vẫn gửi HTTPS tới old IP hoặc thấy connection failures. Restart canary replica làm lỗi biến mất.

**Không nên kết luận vội:** “DNS trên node hỏng”. Có ít nhất hai caches/lifecycles:
1. JVM `InetAddress` hoặc Netty DNS positive cache còn giữ old answer.
2. Pool giữ socket/TLS session mở từ trước khi record đổi.

### 32.1. Cách điều tra

- Xác minh authoritative/recursive DNS records mới và TTL.
- So same Pod `dig`, same JVM `InetAddress`, actual Reactor Netty resolver nếu dùng WebClient.
- Ghi JVM process uptime, security DNS TTL và connector lifetime.
- Kiểm old/new peer IPs ở transport metrics/privileged logs (không đưa IP topology lên public dashboards).
- Phân biệt kết nối mới với pool reuse; HTTP/2 có thể multiplex nhiều requests.
- Dùng canary config/connection pool draining có giới hạn, không restart fleet đồng loạt.
- Kiểm service readiness/drain grace period trong DNS cutover.

### 32.2. Khắc phục an toàn

- Chỉnh DNS TTL/caching theo SLO nhưng tránh tắt cache vô hạn.
- Trong change/failover, phối hợp DNS cutover với connection drain/keepalive max lifetime.
- Với client-specific Netty resolver, thay chính policy của Netty; đừng chỉ đổi JVM security property.
- Kiểm cả positive và negative TTL.
- Không hạ availability bằng cách kill tất cả connections khi chưa có capacity ở new target.
- Sau remediation, xác minh **fresh connections** tới approved destination và không có side effects sai.

## 33. Ca sự cố C: qua proxy chạy được, bật custom resolver lại UnknownHost

**Triệu chứng:** WebClient trước đó gọi private partner host qua corporate proxy thành công, nhưng sau khi thêm `.resolver(spec -> spec.queryTimeout(...))` thì mọi requests báo `UnknownHostException` tại Pod.

**Có thể xảy ra:** Khi Netty proxy config mặc định để proxy thực hiện DNS target, Pod không cần resolve internal partner host. Custom resolver khiến client cố resolve hostname tại Pod (nơi không có private zone), rồi thất bại.

### 33.1. Các dấu hiệu cần kiểm

- Trước thay đổi client đang dùng proxy nào?
- Name server của proxy resolve internal partner host không?
- Pod `nslookup target` báo gì, và có đáng kể khi proxy DNS là source-of-truth?
- Reactor Netty version và `resolver(...)`/`proxy(...)` effective config?
- Outbound trace dừng trước CONNECT hay proxy có nhận CONNECT?
- Java default ProxySelector vs Netty proxy configuration có cùng policy không?

### 33.2. Khắc phục

Khôi phục resolver/proxy behavior đã được kiểm chứng, hoặc thiết lập client-side DNS phù hợp nếu đó là yêu cầu mới của architecture. **Không** đưa private partner CA/trust-all vào client để chữa DNS, vì vấn đề ở pre-connect. Test bằng proxy stub + local DNS control, không lấy một `nslookup` thất bại làm bằng chứng API origin down.

## 34. Ca sự cố D: Host/SNI hoặc redirect đưa request tới sai virtual host

Một ingress có nhiều virtual hosts trên cùng IP. App configure URL đúng, nhưng filter cũ set `Host: api.sandbox.example.invalid` trong lúc TLS SNI vẫn là `api.prod.example.invalid`.

**Biểu hiện:**
- 200 nhưng response mang sandbox API marker.
- 404 default ingress backend.
- `421 Misdirected Request` trên HTTP/2 connection.
- TLS certificate mismatch khi SNI/hostname sai.
- 302 redirect sang login gateway không mong đợi.

**Phân tích:** DNS trả IP của ingress không đồng nghĩa route theo Host/authority đúng. Cần đối chiếu request URL, TLS SNI/SAN, Host/:authority, redirect chain và ingress backend rules. Hủy việc override Host trong filter nếu không có business contract và security review.

**Rollback:** disable một redirect/host rewrite rule mới (có phê duyệt) hoặc khôi phục approved URL. Không thay DNS record để chữa wrong HTTP virtual-host mapping khi network target đã đúng. Kiểm OAuth credential isolation và audit những requests đã tới wrong environment.

## 35. Java: phân loại exception cause-chain không đoán theo message

Một RestClient `ResourceAccessException` hoặc WebClient `WebClientRequestException` có thể bọc nhiều loại nguyên nhân. Một classifier cần **đi theo cause chain** và giữ categories có cardinality thấp:

```java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import javax.net.ssl.SSLException;

public final class TransportErrors {
    private TransportErrors() {}

    static boolean hasCause(
            Throwable error,
            Class<? extends Throwable> type) {

        Throwable current = error;
        int depth = 0;

        // Giới hạn depth để tránh cause chain bất thường.
        while (current != null && depth++ < 32) {
            if (type.isInstance(current)) {
                return true;
            }
            Throwable next = current.getCause();
            if (next == current) {
                break;
            }
            current = next;
        }
        return false;
    }

    static String lowCardinalityCategory(Throwable e) {
        if (hasCause(e, UnknownHostException.class)) {
            return "dns_resolution";
        }
        if (hasCause(e, SSLException.class)) {
            return "tls";
        }
        if (hasCause(e, ConnectException.class)) {
            return "tcp_connect";
        }
        if (hasCause(e, SocketTimeoutException.class)) {
            return "socket_timeout";
        }
        return "other_transport";
    }
}
```

**Giới hạn:** Reactor Netty DNS resolver có thể ném exception classes đặc thù, và `SocketTimeoutException` có thể xảy ra ở connect hoặc read phase. Hãy mở rộng classifier bằng typed exceptions/transport phase signals theo exact library version. Không đưa `e.getMessage()` hoặc raw untrusted hostname thành metric label. Đừng report `http.status=503` khi exception DNS không có response.

### 35.1. Retry predicate nên hẹp hơn metric classifier

`dns_resolution` là category tốt để quan sát, nhưng **không đủ để tự động retry**: một NXDOMAIN do typo khác timeout transient. Retry policy phải có thêm partner contract, retry budget, phase evidence, operation idempotency và status/response classification.

### 35.2. Trong reactive cần xử lý cancellation

`WebClient` operation có thể bị cancel khi caller timeout/disconnect. `doFinally(CANCEL)` nên ghi one final operation outcome riêng, không gắn HTTP status 500 giả. Một retry đã được schedule có thể chưa được thực thi. Không dùng `onErrorResume` biến mọi DNS/TLS/403 thành 200 fallback giả.

## 36. Bảng runbook: bằng chứng nào xác nhận hoặc bác bỏ giả thuyết?

| Giả thuyết | Bằng chứng hỗ trợ | Bằng chứng bác bỏ hoặc cần thêm |
|---|---|---|
| Host bị gõ sai | Sanitized URI host khác approved config | Code URI builder/rewrite vẫn có thể đổi |
| DNS NXDOMAIN | DNS rcode tại resolver thực là NXDOMAIN | Java UnknownHostException một mình chưa đủ |
| DNS SERVFAIL | Resolver response rcode SERVFAIL/forwarder error | Không phải authoritative nonexistence |
| DNS query timeout | Query latency/errors từ same resolver | Có thể proxy làm DNS ở nơi khác |
| Sai search suffix | Pod resolv.conf + query expanded khác namespace | Exact FQDN resolves expected service |
| JVM cache IP cũ | Java process resolves old, dig resolves new | Connection pool cũng có thể giữ old peer |
| Netty DNS cache | WebClient fails, JVM getAllByName succeeds | Kiểm actual connector/proxy |
| IPv6 path lỗi | AAAA có, IPv6 connect timeout, IPv4 pass | Curl và HTTP client chọn family khác |
| Proxy target DNS lỗi | Proxy CONNECT/upstream logs báo resolve failure | Client local DNS check không đủ |
| TLS SNI/SAN sai | Certificate/vhost selection mismatch | TLS PASS nhưng wrong business env vẫn có thể |
| Redirect sai host | Recorded 302 Location khác approved | Có thể ingress rewrite không redirect |
| Ingress selector sai | Service endpoints route wrong Pods | DNS correct ClusterIP không chứng minh backend |
| BaseURL bị override | Spring absolute URI request | Bean baseUrl đúng không bác bỏ override |
| Service rollout/canary drift | HTTP versions/responses trộn trong Pod sets | Cần ingress weights/service selectors |
| SSRF/DNS rebinding | Answer/peer đổi ngoài approved CIDR | Chỉ kiểm string hostname không đủ |

### 36.1. Thu thập bằng chứng theo thời gian

Lưu timestamp, correlated operation ID và sự kiện DNS/connect/TLS/request trước khi chỉnh config. Khi thực thi thay đổi, ghi **before/after**: error rates, IP family, DNS answer view, successful TLS identity, HTTP service marker, business outcome. Một `nslookup` thành công sau fix chưa cho biết clients đã dừng gọi old endpoint.

## 37. Test 1: hai local HTTP servers chứng minh RestClient gọi sai absolute URI

Để test **baseUrl/URI routing** mà không phụ thuộc DNS public, dùng hai `MockWebServer`/WireMock test servers local, mỗi server trả marker khác nhau. Đây là test **HTTP routing**, chưa phải TLS certificate test.

```java
@Test
void absoluteRequestUriOverridesRestClientBaseUrl()
        throws Exception {

    try (MockWebServer prod = new MockWebServer();
         MockWebServer sandbox = new MockWebServer()) {

        prod.enqueue(new MockResponse().setBody("PROD"));
        sandbox.enqueue(
            new MockResponse().setBody("SANDBOX"));

        prod.start();
        sandbox.start();

        RestClient client = RestClient.builder()
            .baseUrl(prod.url("/").toString())
            .build();

        // Relative request: đúng baseUrl = prod.
        String expected = client.get()
            .uri("/health")
            .retrieve()
            .body(String.class);

        // Negative case: absolute request URI bị đi sandbox.
        String wrong = client.get()
            .uri(sandbox.url("/health").toString())
            .retrieve()
            .body(String.class);

        assertEquals("PROD", expected);
        assertEquals("SANDBOX", wrong);
        assertEquals(1, prod.getRequestCount());
        assertEquals(1, sandbox.getRequestCount());
    }
}
```

Đây là **negative behavior demonstration**, không phải khuyến nghị cho phép absolute URL trong production. Mã mẫu cho JUnit 5 + MockWebServer (API/imports phụ thuộc version); bằng chứng nằm ở server request counts chứ không chỉ hai response strings.

### 37.1. Test policy từ chối absolute sandbox request

Nếu ứng dụng thiết kế `DestinationPolicy`/gateway guard, hãy assert request absolute sandbox bị từ chối **trước khi network**, sandbox `getRequestCount()==0`, và không gắn bearer token của production vào request thử. Test trên actual RestClient/WebClient/HTTP interface proxy path, không chỉ gọi policy checker method bằng mock.

### 37.2. Test cùng host nhưng sai path/API version

Một MockWebServer nhận `/v1/health` và `/v2/health`, trả marker khác nhau. Assert gateway tạo đúng path sau builder URI joining; nếu `baseUrl` kết thúc `/v1` và method nối `/v1/health` thành double prefix, test phải fail. Không suy path đúng chỉ từ `baseUrl` string.

## 38. Test 2: kiểm DNS mapping bằng OkHttp Dns test fixture

Một bài test muốn giả lập `UnknownHostException` **có thể lặp lại** không nên phụ thuộc DNS public thật hoặc sửa global `/etc/hosts`. OkHttp cho phép injection `okhttp3.Dns` **theo client instance**, thích hợp cho controlled unit/integration test.

### 38.1. Local HTTP test với synthetic hostname

```java
@Test
void scriptedDnsMapsOnlyApprovedHost() throws Exception {

    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("PARTNER_OK"));

        // Mở listener IPv4 local với random port.
        server.start(
            InetAddress.getByName("127.0.0.1"), 0);

        Dns scriptedDns = hostname -> {
            if ("partner.test".equals(hostname)) {
                return List.of(
                    InetAddress.getByName("127.0.0.1"));
            }

            throw new UnknownHostException(hostname);
        };

        OkHttpClient http = new OkHttpClient.Builder()
            .dns(scriptedDns)
            .proxy(Proxy.NO_PROXY) // Chỉ test: không dùng proxy.
            .build();

        String url = "http://partner.test:"
            + server.getPort() + "/health";

        Request valid = new Request.Builder()
            .url(url)
            .get()
            .build();

        try (Response response =
                http.newCall(valid).execute()) {
            assertEquals(200, response.code());
            assertEquals("PARTNER_OK",
                response.body().string());
        }

        Request invalid = new Request.Builder()
            .url("http://unmapped.test:"
                + server.getPort() + "/health")
            .get()
            .build();

        IOException error = assertThrows(
            IOException.class,
            () -> {
                try (Response ignored =
                        http.newCall(invalid).execute()) {
                    // Do not consume: expected to fail before HTTP.
                }
            });

        assertTrue(error instanceof UnknownHostException
            || TransportErrors.hasCause(
                error, UnknownHostException.class));

        assertEquals(1, server.getRequestCount());
    }
}
```

Mã minh họa dùng JUnit 5, OkHttp 4.x `okhttp3.Dns` và MockWebServer 4.x, cần imports. `.test` là miền dành cho test, `127.0.0.1` chỉ listen local. `Proxy.NO_PROXY` áp **cho test client** để bảo đảm lookup diễn ra ở client; production proxy policy không được thay do test. Test xác minh:
- Host `partner.test` được map tới local stub.
- Host khác bị DNS resolver từ chối trước network.
- Local HTTP server chỉ nhận **một** request.
- Không có global DNS/hosts state sửa đổi.

### 38.2. Test HTTP giả không kiểm TLS

Đoạn trên dùng HTTP để kiểm routing/resolver. Để mở rộng HTTPS:
1. MockWebServer lắng nghe TLS với certificate **SAN=DNS:partner.test**.
2. Test client trust riêng certificate/test CA.
3. Dùng cùng `Dns` map `partner.test` tới loopback.
4. Client gọi `https://partner.test:port`; bắt buộc verify certificate/SNI.
5. Negative test dùng cert wrong SAN hoặc CA không được tin → **TLS failure**.
6. Không dùng `hostnameVerifier((h,s)->true)` hay `InsecureTrustManagerFactory`.

Tách hai test concerns giúp không “sửa” DNS bằng việc tắt TLS. Nếu dùng OkHttp 5, kiểm module `mockwebserver3`/`okhttp-tls` API tương ứng.

### 38.3. JDK HttpClient không có Dns hook tương đương

JDK HttpClient Java 17 không có builder-level `Dns` injection giống OkHttp. Muốn test DNS failures deterministic ở JDK transport, tạo local DNS test infrastructure/network namespace được kiểm soát, hoặc test riêng `InetAddress`/gateway config; **đừng đổi DNS JVM-global trong các JUnit tests chạy song song**. Một test chỉ mock `HttpClient.send` không chứng minh resolver behavior.

## 39. Ma trận kiểm thử sự cố mạng và wrong endpoint

| ID | Tình huống | Expected classification | Evidence |
|---|---|---|---|
| DNS-01 | Valid approved host, A record hợp lệ | HTTP success | Server stub sees request |
| DNS-02 | Host không tồn tại theo test resolver | dns_resolution | No HTTP server request |
| DNS-03 | DNS SERVFAIL trong controlled resolver | dns_temp_failure | Error before connect |
| DNS-04 | DNS query timeout | dns_timeout | Query deadline, bounded operation |
| DNS-05 | A-only host | IPv4 direct works | Correct socket peer |
| DNS-06 | AAAA-only host | IPv6 works/fails per test network | Explicit family assertion |
| DNS-07 | A+AAAA, IPv6 broken | connect failure/fallback | No false NXDOMAIN classification |
| DNS-08 | Negative cache sau record fix | stale negative | Test TTL behavior |
| DNS-09 | Positive cache old IP | stale positive | Old peer on fresh connection |
| DNS-10 | DNS after JVM restart vs in-process | cache-lifecycle | Different resolver snapshots |
| DNS-11 | Netty resolver vs JDK InetAddress | backend-specific | Different cache/query traces |
| DNS-12 | Search suffix expands service in wrong namespace | wrong_endpoint | Service marker/record path |
| DNS-13 | Missing Kubernetes Service | dns_resolution | Correct FQDN query fails |
| DNS-14 | Service DNS valid, selector wrong | wrong_backend | EndpointSlices/recorded response |
| DNS-15 | CoreDNS forwarder SERVFAIL | dns_temp_failure | CoreDNS logs/metrics |
| DNS-16 | Proxy owns target DNS | proxy_route | CONNECT and proxy evidence |
| DNS-17 | Custom resolver forces client DNS | dns_resolution | Network behavior changes |
| DNS-18 | Local host file overrides DNS | wrong_target | NSS/hosts vs dig |
| URL-01 | RestClient relative URI | correct_origin | Prod stub receives 1 |
| URL-02 | RestClient absolute sandbox URI | wrong_origin | Sandbox stub receives 1 |
| URL-03 | WebClient absolute URL bypass policy | rejected before network | No request at sandbox |
| URL-04 | Scheme http instead of https | blocked_policy | No insecure downgrade |
| URL-05 | Port typo | tcp_connect | DNS still valid |
| URL-06 | API path/prefix double | wrong_route | Actual path differs |
| URL-07 | Untrusted redirect | blocked_policy | No auth leaked |
| URL-08 | Redirect loop | redirect_limit | Finite attempts/deadline |
| URL-09 | IP literal instead of DNS hostname | TLS SAN mismatch | Certificate validation |
| TLS-01 | Correct DNS, wrong SAN | tls_hostname | No HTTP handler response |
| TLS-02 | Correct DNS, unknown CA | tls_trust | No HTTP handler response |
| TLS-03 | SNI/Host virtual host mismatch | wrong_vhost | 421/404/marker mismatch |
| HTTP-01 | HTTP 404 wrong API version | wrong_route | HTTP response exists |
| HTTP-02 | HTTP 200 sandbox data | wrong_environment | Data contract validation |
| HTTP-03 | HTTP 401/403 partner | auth/authorization | TLS completed |
| POOL-01 | DNS record changed; connection reused | old_connection | Same socket before pool drain |
| POOL-02 | DNS TTL expired; new TCP connection | fresh_target | Correct peer address |
| SEC-01 | DNS rebinding public→private | blocked_egress | No metadata/private disallowed connect |
| SEC-02 | Unexpected Host override | blocked_policy/wrong_vhost | Cannot bypass allowed origin |
| LOAD-01 | 100 concurrent DNS timeouts | bounded_dependency_failure | No DNS retry storm |
| LOAD-02 | Caller cancels during backoff | cancelled | No extra network request |
| LOAD-03 | POST read timeout after send | unknown_outcome | No blind duplicate creation |

### 39.1. Không chỉ assert exception text

Các Java providers/HTTP backend có cause wrappers khác nhau. Test:
- Phân loại đúng **phase** và typed cause.
- Đối chiếu request count ở HTTP server/proxy/test DNS server.
- Bảo đảm không có HTTP response với DNS/TLS pre-request errors.
- Kiểm correct URI host/port/route và caller identity.
- Assert bounded timeout, không hung tests.
- Không leak sockets, connections hoặc buffers sau cancellation.

### 39.2. CI có thể sử dụng Kind/Minikube cho namespace DNS

Một integration test dành riêng cho Kubernetes DNS có thể tạo hai Services cùng short name ở namespaces khác nhau và kiểm client buộc dùng approved FQDN. Đây là cluster-level test, không cần chạy trong mỗi unit test PR; có thể trong nightly/CI với timeouts và ownership rõ. Không kiểm split DNS chỉ bằng mock `InetAddress.getAllByName` trên developer laptop.

### 39.3. Khi kiểm TLS, phải có HTTPS server thật

MockWebServer/Java HttpsServer với test CA/SAN phù hợp có thể chứng minh TLS identity, Host/:authority và redirects. Test Java method call bị mock hoàn toàn không chạy DNS/TCP/TLS, dù URL string là `https://...`. Phải dùng **actual transport backend** đang triển khai nếu mục tiêu là security/network confidence.

## 40. Những hiểu lầm phổ biến khi xử lý host/DNS/endpoint

1. **“UnknownHostException luôn nghĩa DNS server trả NXDOMAIN.”** Nó có thể phản ánh nhiều dạng resolver failures tùy provider; phải xem rcode/trace.
2. **“Nếu ping được hostname, HTTP client chắc chắn chạy.”** ICMP khác TCP/443, TLS và HTTP.
3. **“nslookup trên laptop thành công chứng minh Pod sẽ resolve.”** Laptop có resolver/VPN/network view khác.
4. **“dig và Java InetAddress luôn cho cùng kết quả.”** Hosts/NSS, JVM caching và resolver khác nhau.
5. **“Netty WebClient luôn dùng JVM DNS TTL.”** Mặc định Reactor Netty có async resolver riêng.
6. **“networkaddress.cache.ttl đặt bằng -D là đủ.”** Đó là Java security property.
7. **“DNS negative cache không đáng kể.”** Nó có thể tiếp tục giữ thất bại sau record fix.
8. **“TTL hết thì request tiếp theo chắc chắn connect IP mới.”** Pool có thể giữ existing connection.
9. **“Một HTTP request luôn có một DNS query.”** Caches/pooled connections có thể tránh lookup.
10. **“HTTP/2 mỗi stream mở một TCP connection mới.”** Multiplexing trên cùng connection.
11. **“DNS có A record là TCP port 443 đang mở.”** DNS không kiểm service listener.
12. **“DNS có AAAA nghĩa IPv6 route khỏe.”** Address family có thể unreachable.
13. **“Connect timeout tương đương UnknownHost.”** Khác phase.
14. **“TLS handshake error nghĩa DNS đang lỗi.”** Host có thể resolve rồi fail SAN/trust.
15. **“HTTP 404 là DNS failure.”** Có HTTP response, điều tra route/backend.
16. **“HTTP 200 chứng minh đã gọi đúng production.”** Sandbox/tenant sai cũng có thể 200.
17. **“Tên ngắn Kubernetes inventory luôn trỏ một Service.”** Namespace/search suffix quyết định.
18. **“Service ClusterIP resolve đúng nghĩa đúng Pods.”** Selector/EndpointSlices vẫn có thể sai.
19. **“Pod dnsPolicy Default tương đương ClusterFirst.”** Không.
20. **“ndots chỉ ảnh hưởng hiệu năng, không thể đổi tên được resolve.”** Search domains có thể dẫn tới name khác.
21. **“Thêm dấu chấm cuối hostname trong HTTPS URL luôn vô hại.”** SNI/Host/SAN semantics cần kiểm.
22. **“Public DNS luôn là chân lý cho private zones.”** Split-horizon views là thiết kế thường gặp.
23. **“CoreDNS Pod đang Running nghĩa mọi DNS queries thành công.”** Forwarders/cache/network can fail.
24. **“Restart CoreDNS là thao tác đầu tiên nên làm.”** Có thể tăng blast radius.
25. **“Thay /etc/hosts chỉ trong một Pod sẽ sửa production DNS.”** Che root cause và khó quản lý.
26. **“BaseUrl của RestClient bắt buộc mọi request dùng host đó.”** Absolute URI có thể bypass.
27. **“WebClient baseUrl ngăn caller tự chỉ định absolute URL.”** Không phải security boundary.
28. **“Có endpointGuard filter là đủ chống SSRF.”** DNS rebinding/redirect/egress còn quan trọng.
29. **“HTTP Host header quyết định IP cần connect.”** Socket destination do URI/proxy/resolver quyết định.
30. **“Tự override Host giải quyết SNI mismatch.”** Thường tạo mâu thuẫn mới.
31. **“SNI và SAN là cùng một thứ.”** SNI giúp chọn certificate; SAN dùng xác minh service identity.
32. **“TLS cert đúng host chứng minh gọi đúng API environment.”** Service routing/tenant/path có thể sai.
33. **“HTTP 421 là lỗi DNS.”** Đây là HTTP response về target authority/connection routing.
34. **“Không follow redirect thì không cần quan tâm Location.”** Vẫn cần hiểu vì sao server đòi redirect.
35. **“Follow redirect tự động luôn an toàn cho Authorization.”** Cần per-hop origin/credential checks.
36. **“Redirect sau POST luôn replay body an toàn.”** Idempotency/body semantics khác nhau.
37. **“Proxy luôn dùng cùng DNS với app Pod.”** Proxy có thể resolve target riêng.
38. **“Thêm Netty resolver vào proxied client chỉ thay timeout.”** Nó có thể đổi phía chịu trách nhiệm DNS.
39. **“HTTPS_PROXY có nghĩa mọi Java HTTP backend sẽ tự nhận.”** Implementation/config khác.
40. **“NO_PROXY có chung cú pháp cho curl, JDK và Netty.”** Không mặc định.
41. **“JDK HttpClient không gọi proxy nếu builder không set proxy.”** Có thể dùng default ProxySelector.
42. **“Chỉ kiểm url.getHost là đủ chống DNS rebinding.”** Need connect-time IP/egress policy.
43. **“Bất kỳ private IP nào cũng phải chặn.”** Approved internal services có thể hợp lệ.
44. **“Bất kỳ private IP nào đều an toàn nếu DNS nội bộ trả về.”** Metadata/internal SSRF vẫn nguy hiểm.
45. **“Retry UnknownHost càng nhiều càng tốt.”** Có thể gây DNS retry storm khi misconfiguration.
46. **“DNS error chắc chắn remote POST chưa xử lý.”** Chỉ nếu biết attempt chưa gửi; read timeout khác.
47. **“ResourceAccessException nào cũng là DNS.”** Nó bọc connect/TLS/read errors.
48. **“Spring onStatus có thể bắt UnknownHost.”** Không có HTTP response.
49. **“Có thể lấy raw exception.message làm Prometheus error tag.”** Có thể tạo PII/cardinality cao.
50. **“Số HTTP 5xx + DNS failures có thể gộp làm một HTTP status counter.”** DNS không có HTTP status.
51. **“Metrics http.client.requests chính là số DNS queries.”** Không.
52. **“Một người dùng báo sandbox response là DNS record sai.”** Có thể app config/path/Host/redirect.
53. **“Connection refused chứng minh hostname không tồn tại.”** DNS có thể thành công.
54. **“Chỉ cần curl -k thấy 200 là fixed.”** Nó đã bỏ TLS verification và có thể tới sai server.
55. **“Curl bằng IP literal kiểm hoàn toàn tương đương URL hostname.”** Host/SNI/SAN khác.
56. **“Thay TLS truststore sửa được DNS NXDOMAIN.”** Khác layer.
57. **“DNS caching disabled là không có caching ở bất cứ đâu.”** Còn OS/proxy/CoreDNS/pool.
58. **“Một lần nslookup pass đủ đóng incident.”** Cần actual HTTP/identity/business contract verification.
59. **“Mock RestClient/WebClient method trả 200 chứng minh DNS/HTTPS đúng.”** Không có real network.
60. **“Đổi host khi incident không cần kiểm audience của OAuth token.”** Có thể lộ credential hoặc tạo sai side effect.

## 41. Checklist vận hành và phòng ngừa production incidents

### 41.1. Endpoint/configuration policy

- [ ] Có canonical approved endpoint per partner/environment.
- [ ] Endpoint có HTTPS scheme, hostname, port và API path/version rõ.
- [ ] URL được validate tại app startup, fail-fast với config sai.
- [ ] Gateway chỉ dùng relative URI template khi partner host cố định.
- [ ] Không cho untrusted caller cung cấp arbitrary absolute URL.
- [ ] `RestClient.Builder.uriBuilderFactory` overrides được review.
- [ ] WebClient filters/RestClient interceptors không rewrite Host/URI ngoài contract.
- [ ] Approved environment/service ID được kiểm trong integration tests.
- [ ] OAuth2 audience/client registration/token không dùng cross-origin.
- [ ] ConfigMap/Secret/active profile/proxy properties có provenance và change owner.
- [ ] Rollout config changes có rollback, không dựa reboot tất cả Pods.

### 41.2. DNS resolution và Kubernetes

- [ ] Biết actual resolver của từng client: JVM/Netty/OkHttp/proxy.
- [ ] JVM DNS security TTL đã được chọn có chủ đích, không dùng -D nhầm.
- [ ] Netty DNS queryTimeout/negative TTL/search domains đúng SLO.
- [ ] DNS TTL/bounds/phases không gây query storm.
- [ ] A/AAAA records có IPv4/IPv6 connectivity tương ứng.
- [ ] Split-horizon DNS views được documented per environment/network.
- [ ] Kubernetes DNS policy/namespace/cluster domain được kiểm.
- [ ] Không phụ thuộc short Service name qua namespace khác.
- [ ] CoreDNS cache/forwarder/loop behavior có monitoring.
- [ ] Pod resolver config được thu thập trong runbook.
- [ ] Negative cache sau record creation được dự liệu.
- [ ] DNS change có audit/TTL/failover playbook.
- [ ] Cloud private zones/conditional forwarders có owner.
- [ ] Không thêm test CA/hosts/DNS override global vào production để “fix nhanh”.

### 41.3. Network/proxy/TLS và route

- [ ] HTTP client proxy selection được kiểm ở actual runtime.
- [ ] Proxy thực hiện destination DNS ở đâu được xác nhận.
- [ ] NO_PROXY/nonProxyHosts semantics được test per backend.
- [ ] Egress allowlist scheme/host/port/CIDR theo trust boundary.
- [ ] DNS rebinding và per-hop redirect được chống bằng controls ở connect/egress.
- [ ] Không gửi credentials sang unapproved redirect origins.
- [ ] TLS hostname verification và certificate chain validation luôn bật.
- [ ] SNI, SAN, Host/:authority được kiểm ở server/gateway integration tests.
- [ ] Gateway/ingress host/path/rewrite/selector/weights được test.
- [ ] Kubernetes Service/EndpointSlices không trỏ wrong Pods.
- [ ] HTTP/2 connection coalescing/reuse được hiểu khi xuất hiện 421.
- [ ] Pool connection max lifetime/drain plan phù hợp DNS failover.
- [ ] Không cho HTTP→HTTPS downgrade hoặc ngược lại tùy tiện.
- [ ] API path/method/version/schema và tenant scope là phần của contract.

### 41.4. Resilience và telemetry

- [ ] DNS/Connect/TLS/HTTP errors có typed classifier theo phase.
- [ ] Không ghi HTTP 500/503 giả khi DNS không có response.
- [ ] Overall operation deadline bao pool wait/DNS/connect/backoff.
- [ ] Max retries/RateLimiter/Bulkhead không khuếch đại DNS outage.
- [ ] POST có idempotency/reconciliation khi network outcome unknown.
- [ ] HTTP attempt counts khác business operation outcome counts.
- [ ] Logs/traces chỉ giữ sanitized hostname/partner alias đã được phép.
- [ ] Metric tags low-cardinality; không raw URLs, private IPs, auth tokens.
- [ ] DNS latency/errors, pool acquire, TCP/TLS phases và HTTP outcomes có giám sát.
- [ ] Alerts có scope region/namespace/client backend và business impact.
- [ ] Tracing sampling không được dùng làm SLO accuracy source duy nhất.
- [ ] PII/credentials không có trong curl debug/incident attachments.
- [ ] Có runbook với decision tree, blast radius, safe rollback và business reconciliation.

### 41.5. Automated tests và release safeguards

- [ ] Unit test URL validation với scheme/host/port/userinfo/fragment/path.
- [ ] Test absolute URI bypass được chặn tại gateway policy.
- [ ] Hai local HTTP stubs chứng minh request tới approved origin.
- [ ] Test DNS failure bằng test resolver, không yêu cầu public DNS.
- [ ] Test unknown host trước HTTP handler, không giả 5xx.
- [ ] Test A/AAAA và IPv6 route issues khi platform hỗ trợ.
- [ ] Test Kubernetes short name vs FQDN namespace.
- [ ] Test CoreDNS/SERVFAIL/timeout bằng controlled infrastructure.
- [ ] Test split DNS/proxy target resolution paths.
- [ ] Test redirect cross-origin bị chặn hoặc kiểm per-hop.
- [ ] Test valid TLS identity và invalid SAN/certificate separately.
- [ ] Test connection pooling/DNS cutover với fresh connections.
- [ ] Test no hidden transport retry/redirect outside budget.
- [ ] Test 404/421/wrong response marker với HTTP response thật.
- [ ] Test rate limiter/timeout/cancel trong DNS outage.
- [ ] Test cannot reach metadata/internal unauthorized destinations.
- [ ] Test không leak token/cookie khi URI sai.
- [ ] Test application vừa rollout có expected Service/environment.
- [ ] Regression tests bao Spring builder/request factory/connector changes.
- [ ] Sự cố đã khắc phục được ghi postmortem và prevention checks.

## 42. Câu hỏi tự kiểm tra và bài tập tình huống

1. Phân biệt `UnknownHostException` với `ConnectException`, `SSLHandshakeException` và HTTP 404.
2. Vì sao một HTTP 200 có thể được coi là **wrong endpoint incident**?
3. Khi `getAllByName` trả IP nhưng WebClient vẫn UnknownHost, bạn cần kiểm gì?
4. `InetAddress` Java 17 có những cache TTL security properties nào?
5. Vì sao `-Dnetworkaddress.cache.ttl=30` không phải cách chuẩn để đặt TTL?
6. Positive vs negative DNS caching khác nhau thế nào?
7. Kết quả `dig` khác `getent ahosts` vì lý do gì?
8. Vì sao DNS query thành công không bảo đảm TCP connect đến cổng 443?
9. NXDOMAIN, NODATA, SERVFAIL và timeout có ý nghĩa khác nhau thế nào?
10. Tại sao `UnknownHostException` không đủ xác định DNS rcode?
11. CNAME ảnh hưởng chuỗi resolve A/AAAA như thế nào?
12. Một hostname có nhiều A records, tại sao các Pods có thể gọi IP khác nhau?
13. Vì sao AAAA tồn tại không nghĩa IPv6 reachable?
14. Dùng `curl -4/-6` để kiểm giả thuyết nào? Có chứng minh JDK giống curl không?
15. `curl --resolve` khác gọi thẳng IP literal trong HTTPS thế nào?
16. Vì sao không dùng `curl -k` như một cách sửa chứng thư khi điều tra DNS?
17. TLS SNI, SAN và HTTP Host/:authority khác nhau ra sao?
18. Tại sao cert hợp lệ vẫn không bảo đảm business endpoint đúng?
19. Khi nào HTTP 421 xuất hiện và nó khác DNS failure như thế nào?
20. Redirect có thể khiến token bị gửi tới sai host thế nào?
21. Vì sao `RestClient.Builder.baseUrl` không ngăn absolute URI bypass?
22. Khi dùng `uriBuilderFactory` custom, cần kiểm gì về baseUrl?
23. Cách thiết kế RestClient gateway để không nhận arbitrary absolute URL?
24. WebClient `Mono` chưa subscribe có tạo DNS request chưa?
25. Vì sao `WebClient.retrieve().onStatus(...)` không bắt được TLS/DNS failure?
26. Spring `ResourceAccessException` có nên map mặc định thành DNS error không?
27. JDK `HttpClient` không set proxy() có chắc direct connect không?
28. Khi request đi qua HTTP CONNECT proxy, ai có thể thực hiện DNS target?
29. Vì sao thêm custom Netty resolver có thể phá setup đang hoạt động qua proxy?
30. `HTTP_PROXY` trong Pod có bảo đảm Java/Netty dùng nó không?
31. Kubernetes Service short name phụ thuộc namespace thế nào?
32. Khi gọi `inventory` từ namespace `staging`, tên gì có thể được resolve?
33. `ndots:5`/search domains có thể gây thêm DNS queries như thế nào?
34. Vì sao không tùy tiện thêm dấu chấm cuối vào HTTPS application URL?
35. `dnsPolicy: Default` khác `ClusterFirst` ra sao?
36. Khi Service DNS trả đúng ClusterIP nhưng wrong backend, bạn kiểm gì?
37. CoreDNS forwarder loop và DNS cache tác động incident như thế nào?
38. Vì sao restart CoreDNS không nên là bước đầu?
39. Split-horizon DNS khiến cùng hostname có IP khác theo VPC như thế nào?
40. Public resolver có phải luôn là source-of-truth cho private partner DNS không?
41. Một record A vừa đổi mà Java vẫn gọi old IP, có thể do những cơ chế nào?
42. Vì sao DNS TTL=0 không bảo đảm request luôn đi IP mới?
43. HTTP/2 pooling tác động số DNS queries và TCP connections ra sao?
44. Làm sao test DNS cutover cần new socket thay vì reuse existing connection?
45. DNS rebinding là gì và vì sao chỉ kiểm hostname string chưa đủ?
46. Tại sao chặn mọi private IP có thể làm hỏng legitimate internal services?
47. Làm sao bảo vệ OAuth2 token khi một URL bị redirect sang origin khác?
48. Khi nào nên retry DNS timeout và khi nào không?
49. Vì sao retry NXDOMAIN typo làm tăng tải DNS mà không có ích?
50. Phân biệt timeout **trước network send** với read timeout sau khi POST body đã gửi.
51. Tại sao CircuitBreaker mở vì lỗi local Pod DNS có thể tạo false dependency outage?
52. Metric `http.client.requests` có đúng bằng số wire sends/origin requests không?
53. Khi DNS fail, HTTP status nên được ghi là gì?
54. Tại sao không gắn raw hostname/URL/exception message vào Prometheus label?
55. Chọn ba metrics báo sớm nguy cơ DNS retry storm.
56. Hãy mô tả một test dùng hai MockWebServers chứng minh absolute URI đi sai origin.
57. OkHttp `Dns` giúp test deterministic lookup mà không sửa hosts file ra sao?
58. Một test HTTPS mock không tạo TLS handshake có đủ chứng minh hostname verification không?
59. Vì sao một negative hostname test cần trusted certificate chain để cô lập SAN failure?
60. Sau khi sửa incident, cần những bằng chứng nào mới đóng vấn đề, ngoài một `nslookup` PASS?

### 42.1. Bài thực hành A — phân loại một bản ghi log

Được cung cấp năm events:

```text
A: java.net.UnknownHostException: billing.partner.example.invalid
B: java.net.ConnectException: Connection refused: 192.0.2.40:443
C: javax.net.ssl.SSLHandshakeException: No subject alternative DNS name matching ...
D: HTTP 404 + X-Service-Id: billing-sandbox
E: HTTP 421 Misdirected Request
```

**Yêu cầu:**
- Phân loại phase của A–E.
- Chỉ ra event nào có HTTP response.
- Liệt kê ít nhất hai evidence sources cho mỗi event.
- Phân biệt DNS resolution, TCP listener, TLS identity, HTTP route và wrong environment.
- Đề xuất một thay đổi **không làm yếu TLS/egress security** cho từng root cause.
- Tạo low-cardinality `error_type` tags; không gắn raw private hostname làm label.

### 42.2. Bài thực hành B — hai Pods cùng URL nhưng kết quả khác

```text
Pod orders-1 (namespace orders):
  GET http://inventory/health → 200 {environment:"production"}

Pod staging-1 (namespace staging):
  GET http://inventory/health → 200 {environment:"staging"}
```

**Gợi ý điều tra:**
1. Đọc namespace và `/etc/resolv.conf` mỗi Pod.
2. Resolve short name `inventory` và FQDN dự kiến.
3. Đối chiếu Service selectors/EndpointSlices.
4. Thiết lập approved FQDN/URI; không ghép namespace từ user input.
5. Test response marker/tenant scope và network egress.
6. Rà soát các requests đã gửi sai môi trường.

**Tiêu chí:** nói rõ “DNS hoạt động nhưng resolve theo search path không đúng mục tiêu business”; không báo nguyên nhân NXDOMAIN.

### 42.3. Bài thực hành C — DNS cutover nhưng connections còn cũ

```text
t0 DNS partner = IP A
t1 client opens HTTP/2 connection to A
t2 DNS partner changes to IP B, TTL 30s
t3 dig in Pod returns B
t4 some requests still served by A
```

Hãy vẽ timeline gồm authoritative DNS TTL, JVM/Netty cache, pool reuse và new connection. Viết test kế hoạch:
- Capture actual resolved addresses/peer trên transport được phê duyệt.
- Chạy có và không pool reuse.
- Tạo new client/connection ở từng trust policy.
- Assert service identity/environment/version và HTTP status.
- Không đồng loạt restart toàn cluster làm phương pháp xác nhận duy nhất.
- Giới hạn rollout/rollback và quan sát error/latency.

### 42.4. Bài thực hành D — proxy DNS và custom Reactor Netty resolver

Giả định target `partner.private.example.invalid` chỉ proxy mạng công ty resolve được. WebClient dùng HTTP proxy thành công. Sau khi thêm `.resolver(spec -> spec.queryTimeout(...))`, request bắt đầu báo UnknownHost.

Hãy:
- Xác định bên chịu trách nhiệm target resolution trước và sau thay đổi.
- Viết test proxy CONNECT có control target DNS.
- Phân biệt lỗi proxy hostname vs target hostname.
- Đề xuất revert/config change có rollback.
- Kiểm TLS certificate SAN/hostname ở đường HTTPS cuối.
- Không dùng trust-all hoặc raw IP URL nhằm né proxy validation.

### 42.5. Bài thực hành E — SSRF và URL allowlist

Một HTTP gateway được cấu hình `https://api.prod.example.invalid` nhưng vẫn nhận `uri(URI)` từ caller. Attacker truyền absolute URL nội bộ:

```text
http://127.0.0.1:8080/admin
http://169.254.169.254/...
https://other.example.invalid/collect?token=...
```

Các URL là **mẫu tấn công**, không gọi đến endpoint thật khi test. Thiết kế guards và egress controls sao cho:
- URL không thuộc partner contract bị reject **trước network**.
- Không gửi Authorization/Cookie sang endpoint khác.
- Redirect cũng bị kiểm từng hop.
- DNS rebinding/địa chỉ private/link-local bị kiểm tại connect/egress boundary.
- Chỉ approved internal CIDRs được cho phép khi business thật sự cần.
- Metrics không có raw attack URLs trong labels.

### 42.6. Bài thực hành F — viết runbook 15 phút đầu

Trong 15 phút đầu của sự cố production, hãy lập bảng gồm **time, owner, observation, hypothesis, action, expected evidence, rollback**. Tối thiểu:
- 0–3 phút: xác định business impact và protected writes.
- 3–5 phút: chuẩn hóa URL/config/error phase.
- 5–8 phút: kiểm resolver/proxy, IP families, Pod/CoreDNS.
- 8–10 phút: kiểm TLS/Host/redirect/gateway route.
- 10–13 phút: thực hiện canary mitigation, rollback nếu sai.
- 13–15 phút: xác minh requests ở đúng endpoint, SLO/attempts/side effects, thông báo stakeholder.

Mốc phút chỉ là **khung bài tập**, không cam kết mọi incident có thể xử lý trong 15 phút. Trong tình huống rủi ro cao, ưu tiên cô lập side effects và phối hợp incident commander hơn là thao tác vội.

## 43. Tài liệu tham khảo chính thức và đọc mở rộng

### 43.1. Java, HTTP client và cache

- **Oracle Java SE 17 — InetAddress:** `getAllByName`, name service, positive/negative DNS cache và security properties. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html
- **Oracle Java SE 17 — Networking Properties:** DNS cache configuration và proxy options. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/doc-files/net-properties.html
- **Oracle Java SE 17 — HttpClient:** default proxy selector, redirect, SSL và send semantics. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Oracle Java SE 17 — HttpClient.Builder:** `connectTimeout`, `followRedirects`, `proxy` và `sslContext`. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Oracle Java SE 17 — ProxySelector:** default proxy routing và `select(URI)`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/ProxySelector.html
- **AWS SDK for Java 2.x — DNS TTL guidance:** `networkaddress.cache.ttl` là Java security property, không phải -D system property. https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/jvm-ttl-dns.html

### 43.2. Spring, Reactor Netty và OkHttp

- **Spring Framework 6.2 — RestClient.Builder:** `baseUrl`, absolute URI override và `uriBuilderFactory`. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/client/RestClient.Builder.html
- **Spring Framework — REST Clients:** blocking HTTP client, request factories, handling exceptions. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** URI configuration, filters, reactive HTTP error handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — WebClient Builder:** `baseUrl`/`uriBuilderFactory` và `clientConnector`. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Reactor Netty — HTTP Client Reference:** Host Name Resolution (`resolver`, TTL, `ndots`, `searchDomains`, query timeout), proxy and connection pool behavior. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **OkHttp — Dns interface:** injectable hostname lookup in test and application client. https://square.github.io/okhttp/4.x/okhttp/okhttp3/-dns/
- **OkHttp — MockWebServer:** deterministic network test server and `RecordedRequest`. https://square.github.io/okhttp/
- **OpenTelemetry — HTTP Spans Semantic Conventions:** `server.address`, `error.type` và no HTTP status for DNS failure. https://opentelemetry.io/docs/specs/semconv/http/http-spans/

### 43.3. Kubernetes, DNS standards và diagnostics

- **Kubernetes — Debugging DNS Resolution:** Pod `resolv.conf`, CoreDNS service, logs và common issues. https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/
- **Kubernetes — DNS for Services and Pods:** Service names, namespaces, `ClusterFirst`/`Default` policies. https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/
- **Kubernetes — CoreDNS Configuration:** CoreDNS add-on deployment/customization. https://kubernetes.io/docs/tasks/administer-cluster/dns-custom-nameservers/
- **RFC 1034 — Domain Names: Concepts and Facilities:** DNS labels, authoritative/recursive ideas. https://www.rfc-editor.org/rfc/rfc1034
- **RFC 1035 — Domain Names: Implementation and Specification:** DNS record types, messages. https://www.rfc-editor.org/rfc/rfc1035
- **RFC 2308 — Negative Caching of DNS Queries:** cache NXDOMAIN/NODATA responses. https://www.rfc-editor.org/rfc/rfc2308
- **RFC 6761 — Special-Use Domain Names:** reserved names for testing/documentation. https://www.rfc-editor.org/rfc/rfc6761
- **RFC 9110 — HTTP Semantics:** Host/authority, status codes, 421 and redirects. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9525 — Service Identity in TLS:** certificate hostname verification. https://www.rfc-editor.org/rfc/rfc9525
- **curl manpage — --resolve:** host:port→IP mapping while requesting a hostname URL. https://curl.se/docs/manpage.html#--resolve

### 43.4. Outbound security và telemetry

- **OWASP — SSRF Prevention Cheat Sheet:** whitelist host, DNS rebinding, redirect/IP/egress security. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — Logging Cheat Sheet:** log injection, sensitive data masking/redaction. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- **W3C Trace Context:** `traceparent`/`tracestate` across outbound requests. https://www.w3.org/TR/trace-context/
- **Micrometer — Observation Introduction:** distinguish HTTP exchange observations and business operation metrics. https://docs.micrometer.io/micrometer/reference/observation/introduction.html

## 44. Kết luận: DNS, destination và business endpoint phải được xác nhận riêng

Khi HTTP client không truy cập được partner hoặc trả kết quả từ sai nơi, luôn hỏi theo thứ tự:

1. **URI mà application thực sự xây ra là gì?** Kiểm scheme, canonical hostname, port, relative/absolute URI, config precedence và redirect target.
2. **Resolver thực sự là ai?** JVM `InetAddress`, Reactor Netty, libc/OS, Kubernetes CoreDNS, node-local DNS cache hay proxy. Kiểm DNS view, A/AAAA, search suffix, TTL và negative caching.
3. **Địa chỉ và socket thực sự đi đâu?** Kiểm selected IP family, proxy CONNECT, route/firewall/port và reuse của connection pool.
4. **TLS và HTTP có xác thực đúng service không?** Kiểm SNI, certificate SAN/trust, Host/:authority, gateway/ingress selectors, path/version, token audience và business response marker.
5. **Hành động khắc phục có an toàn không?** Không disable TLS verification, không blind retry side-effecting POST, không trust arbitrary DNS/redirect targets, không lộ credentials.
6. **Bằng chứng đóng sự cố đã đủ chưa?** Fresh connection tới approved target, HTTP route/response đúng contract, metrics lỗi/latency ổn định, affected operations được reconcile, regression tests ngăn tái diễn.

**Ghi nhớ:** `UnknownHostException` **không phải HTTP 503**, `HTTP 404` **không phải lỗi DNS**, và `HTTP 200` **không chứng minh đúng endpoint**. Cùng một hostname có thể resolve khác theo namespace/VPC/proxy; cùng một DNS answer có thể dẫn đến virtual host hay tenant khác. Chẩn đoán phải đi qua **URI → resolver → address/route → TLS identity → HTTP authority/route → business contract**, luôn dựa trên bằng chứng từ **đúng runtime HTTP client**. Đó là cách khắc phục đúng nguyên nhân mà không làm yếu bảo mật hoặc khuếch đại sự cố bằng retry.







