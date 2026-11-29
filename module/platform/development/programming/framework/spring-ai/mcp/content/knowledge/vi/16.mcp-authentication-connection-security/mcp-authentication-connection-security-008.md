# Áp dụng TLS, kiểm tra Origin và giới hạn địa chỉ lắng nghe

## 1. Vì sao MCP Server cần ba lớp bảo vệ kết nối?

Trong **SPRING_AI_MCP**, một ứng dụng Spring Boot có thể cung cấp MCP Server để AI truy cập **tools**, **resources** và **prompts**. Một tool có thể đọc dữ liệu khách hàng, truy vấn đơn hàng hoặc tạo yêu cầu thay đổi nghiệp vụ. Nếu endpoint MCP bị mở ra ngoài phạm vi dự kiến, người gọi không được phép có thể khám phá tool, thử đọc resource hoặc kích hoạt hành động.

Hãy xét ba tình huống:

1. MCP Server HTTP phục vụ trợ lý nội bộ qua mạng nhưng chỉ dùng HTTP thuần. Token và nội dung công cụ có thể bị nghe lén hoặc sửa đổi trên đường truyền.
2. MCP Server chạy trên máy phát triển tại `http://127.0.0.1:8081/mcp`. Một trang web độc hại được người dùng mở có thể tìm cách gửi request đến endpoint cục bộ thông qua trình duyệt, trong đó có các biến thể tấn công **DNS rebinding**.
3. Developer đặt `server.address: 0.0.0.0` để “dễ thử” và vô tình khiến dịch vụ lắng nghe trên cả giao diện mạng nội bộ hoặc giao diện có thể truy cập từ bên ngoài.

Ba rủi ro cần ba biện pháp phối hợp:

- **TLS/HTTPS:** bảo vệ tính bí mật và toàn vẹn của thông điệp khi truyền qua mạng, xác minh máy chủ bằng chứng chỉ đáng tin cậy.
- **Kiểm tra `Origin`:** từ chối những request đến từ nguồn web ngoài danh sách được phép khi chúng khai báo header `Origin`; là một phần quan trọng của phòng vệ MCP HTTP trước tấn công từ trình duyệt và DNS rebinding.
- **Giới hạn địa chỉ lắng nghe:** tránh để server chấp nhận kết nối trên những interface mà ứng dụng không có ý định phục vụ.

**Không biện pháp nào thay thế xác thực hoặc phân quyền.** Một request có HTTPS và `Origin` hợp lệ vẫn cần token/identity được xác minh và quyền thực hiện tool trên đối tượng nghiệp vụ.

Bài học thuộc chương **Xác thực và bảo vệ kết nối MCP**, tập trung vào cách áp dụng ba lớp này khi xây **Spring AI MCP Server/Client**, đặc biệt với **Streamable HTTP**. Bài cũng giải thích vì sao cơ chế bảo vệ của **STDIO** khác với server HTTP và cách kiểm thử tình huống cấu hình sai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn được ranh giới TLS, vị trí kết thúc TLS và yêu cầu xác minh chứng chỉ.
2. Phân biệt `Origin` với `Host`, CORS, CSRF, bearer token và danh tính người dùng.
3. Cấu hình `server.address` phù hợp cho loopback, reverse proxy cùng máy và triển khai container.
4. Thiết kế bộ kiểm tra `Origin` nghiêm ngặt cho endpoint MCP HTTP.
5. Cấu hình ví dụ Spring Security bảo vệ MCP endpoint bằng bearer JWT, không coi `Origin` là xác thực.
6. Kiểm thử cả truy cập hợp lệ, nguồn web lạ, endpoint lộ mạng, proxy cấu hình sai và lỗi chứng chỉ.

## 2. Xác định đúng bề mặt tấn công của từng transport

### 2.1. Streamable HTTP

Với **Streamable HTTP**, MCP Client gửi thông điệp JSON-RPC qua HTTP POST tới endpoint MCP. Tùy phiên bản và capability, server có thể trả JSON hoặc SSE; các phương thức GET/DELETE có thể tham gia luồng nhận thông điệp và quản lý phiên theo đặc tả.

Ví dụ đường dẫn `/mcp` là **đường dẫn triển khai minh họa**, không phải giá trị luôn cố định của mọi bản Spring AI MCP Server. Cần xác minh URL và transport của phiên bản starter/SDK đang sử dụng.

Ở lớp HTTP, những thứ cần bảo vệ gồm:

| Bề mặt | Rủi ro | Phòng vệ |
|---|---|---|
| HTTP traffic | Nghe lén token, nội dung resource/tool; sửa thông điệp | HTTPS/TLS, kiểm tra chứng chỉ |
| Endpoint trên interface mạng | Dịch vụ bị các máy ngoài dự kiến truy cập | Bind địa chỉ đúng, firewall, NetworkPolicy |
| Request từ trình duyệt | Trang độc hại gọi tới MCP server | Kiểm tra Origin, CORS đúng, auth và CSRF khi phù hợp |
| Token phiên/ủy quyền | Rò rỉ, bị dùng lại hoặc sai audience | Bearer/JWT validation, scope, thời hạn và quản lý secret |
| MCP `tools/call` | Gọi tool ngoài quyền, ghi dữ liệu trái phép | Tool allowlist, ACL backend, phê duyệt và idempotency |
| MCP `resources/read` | Đọc tài liệu vượt quyền | Phân quyền URI/tenant và lọc nội dung |
| GET SSE/session | Mở luồng lâu, chiếm tài nguyên, truy cập nhầm phiên | Auth, quota, timeout và quản lý session |

### 2.2. STDIO

Khi MCP Host khởi chạy MCP Server qua **STDIO**, hai bên trao đổi JSON-RPC qua stdin/stdout giữa các tiến trình. Luồng này **không phải HTTP endpoint**, nên không có TLS certificate, `Origin` hay `server.address` cần áp dụng cho chính kết nối STDIO.

Các biện pháp tương ứng là:

- Chỉ khởi chạy binary hoặc JAR từ nguồn tin cậy; kiểm tra đường dẫn, chữ ký hoặc checksum nếu quy trình yêu cầu.
- Giới hạn quyền tài khoản tiến trình, filesystem, môi trường và mạng.
- Không cấp secret dư thừa cho tiến trình con.
- Không cho LLM tự cung cấp giá trị `command` để chạy chương trình tùy ý.
- Giữ stdout dành riêng cho MCP JSON-RPC; chuyển log sang stderr hoặc nơi ghi phù hợp.
- Nếu tiến trình STDIO đồng thời mở HTTP server khác, **HTTP server đó vẫn cần bảo vệ riêng**.

### 2.3. HTTP+SSE đời trước

Những MCP Server cũ có thể dùng transport HTTP+SSE khác Streamable HTTP. Trước khi thêm security filter hoặc reverse proxy route, xác định **đúng những endpoint thực tế**: SSE endpoint, endpoint POST và các đường dẫn phụ.

Đừng chỉ bảo vệ `/mcp` nếu server thực chất sử dụng `/sse` và một endpoint message riêng. Cũng không nên dùng HTTP+SSE cũ như bằng chứng rằng GET SSE luôn bắt buộc đối với Streamable HTTP mới.

## 3. Mô hình phòng vệ theo chiều request

```mermaid
flowchart LR
    B[Browser hoặc MCP Client] --> N[Network / Firewall]
    N --> T[TLS endpoint hoặc trusted ingress]
    T --> O[Origin/Host validation]
    O --> A[Authentication]
    A --> Z[Scope / tenant / tool authorization]
    Z --> M[MCP Server: initialize, tools/call, resources/read]
    M --> S[Spring service]
    S --> D[(Backend data)]
```

Cấu trúc minh họa trên giúp tách trách nhiệm, không biểu thị thứ tự chính xác của mọi Spring servlet filter, proxy hoặc Spring Security filter chain. Một số bước có thể cùng được thực hiện tại ingress và ở ứng dụng.

**Điều kiện cần:** nếu một request bị từ chối vì TLS, Origin hoặc quyền, không được để nó đi tới Spring service thay đổi trạng thái. Nếu truy cập bị từ chối, không nên trả danh sách tool hay thông tin tài nguyên nhạy cảm.

Một MCP session ID chỉ giúp quản lý phiên theo giao thức/SDK, **không phải quyền truy cập**. Kẻ tấn công biết `Mcp-Session-Id` không được phép vượt qua xác thực và kiểm tra tool. Danh tính thật phải đến từ kênh đã xác minh.

## 4. Áp dụng TLS cho MCP HTTP

### 4.1. TLS bảo vệ những gì?

TLS trên HTTPS hỗ trợ:

- **Bí mật đường truyền:** người quan sát mạng không đọc được nội dung request/response và bearer token khi TLS hoạt động đúng.
- **Toàn vẹn:** hạn chế việc sửa đổi thông điệp trên đường truyền mà không bị phát hiện.
- **Xác minh endpoint:** MCP Client kiểm tra chuỗi chứng chỉ, tên máy chủ và thời hạn chứng chỉ theo trust store/policy.
- **Nền tảng xác thực mạnh hơn:** có thể kết hợp bearer token, OAuth hoặc mTLS khi kiến trúc phù hợp.

TLS **không** cho biết một tool được phép gọi, **không** phát hiện logic backend sai và **không** làm nội dung resource trở thành chỉ dẫn đáng tin. HTTPS cũng không ngăn một trang web độc hại thử gửi request từ chính trình duyệt của người dùng đến endpoint cục bộ; cần thêm kiểm tra Origin và quyền.

### 4.2. TLS trực tiếp trong Spring Boot

Ví dụ cấu hình Spring Boot phục vụ HTTPS trực tiếp trên loopback:

```yaml
server:
  address: 127.0.0.1
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/mcp-server.p12
    key-store-type: PKCS12
    key-store-password: ${MCP_KEYSTORE_PASSWORD}
    key-alias: mcp-server
```

Đây là **ví dụ cấu hình**, không phải một keystore có thật. Đường dẫn nằm trong container/Linux; trên Windows hoặc môi trường khác cần thay theo thực tế. Spring Boot chỉ khởi động nếu keystore tồn tại, mật khẩu đúng và chứng chỉ/khóa được cấu hình phù hợp.

MCP Client khi truy cập `https://localhost:8443/mcp` phải tin CA hoặc chứng chỉ được cấp hợp lệ cho tên `localhost` (SAN phù hợp). Nếu client dùng `127.0.0.1` thì chứng chỉ cũng phải đáp ứng kiểm tra tên/IP tương ứng.

Không đưa password keystore vào repository, không in secret trong log và **không tắt certificate/hostname verification** để “sửa” lỗi TLS. Trong môi trường phát triển, nên dùng chứng chỉ phát triển và trust store được kiểm soát; production cần chứng chỉ tin cậy, chính sách xoay vòng và giám sát thời hạn.

### 4.3. TLS kết thúc ở reverse proxy/ingress

Một kiến trúc khác:

```mermaid
flowchart LR
    C[MCP Client] -->|HTTPS 443| I[Trusted reverse proxy / ingress]
    I -->|HTTP trên loopback cùng máy<br/>hoặc TLS trong mạng nội bộ| S[Spring Boot MCP Server]
    S --> B[Spring business service]
```

Khi proxy và ứng dụng chạy trên **cùng máy**, backend có thể chỉ lắng nghe `127.0.0.1` ở cổng nội bộ và để proxy làm TLS termination. Khi proxy/ingress và ứng dụng chạy trên **các máy hoặc container khác nhau**, không thể mặc định `127.0.0.1` của ứng dụng sẽ truy cập được từ proxy. Khi đó cần bind phù hợp với mạng riêng, hạn chế cổng bằng firewall/NetworkPolicy, và cân nhắc TLS/mTLS giữa proxy và backend theo rủi ro đường mạng.

Lưu ý:

- Chỉ ingress/proxy được cấp quyền chuyển traffic vào MCP endpoint backend.
- Hostname/chứng chỉ công khai phải thuộc endpoint được phép.
- Các header `Forwarded` hoặc `X-Forwarded-*` phải được chấp nhận **chỉ từ proxy tin cậy**; không tin header do client bên ngoài tự khai.
- Nếu dùng SSE/streaming, kiểm tra buffering, idle timeout và giới hạn kết nối của proxy.
- Bảo vệ **tất cả phương thức MCP** thực sự sử dụng, không chỉ POST.
- Nếu có health endpoint riêng, không mở cùng mức quyền với MCP operations.

### 4.4. Spring Boot và forwarded headers

Khi kết thúc TLS ở ingress, Spring Boot có thể cần nhận biết URL public là HTTPS để tạo redirect/link hoặc thực thi các kiểm soát phụ thuộc scheme. Spring Boot cung cấp cơ chế xử lý forwarded headers tùy phiên bản, ví dụ:

```yaml
server:
  forward-headers-strategy: native
```

**Không bật mù quáng** khi ứng dụng có thể bị truy cập trực tiếp từ mạng không tin cậy. Trước khi bật, cần xác nhận proxy đã **xóa/ghi đè các header forwarded do client gửi**, mạng backend được cách ly và cấu hình container/servlet engine hiểu đúng proxy. Nếu không, kẻ tấn công có thể giả `X-Forwarded-Proto` hoặc `Host` để khiến ứng dụng hiểu sai điểm kết thúc TLS.

### 4.5. Xác thực OAuth/JWT không phải là TLS

Với các luồng MCP HTTP dùng authorization, một bearer access token phải được kiểm tra ít nhất về chữ ký/issuer, thời hạn, **audience/resource** và quyền/scope phù hợp theo thiết kế. Việc token được gửi qua HTTPS không đủ nếu token được cấp cho một API khác hoặc đã hết quyền. Một số yêu cầu chi tiết phụ thuộc phiên bản MCP Authorization Specification và OAuth profile của hệ thống.

Không chuyển nguyên bearer token dành cho `orders-mcp` sang `partner-mcp`. MCP Host kết nối nhiều server cần giữ phạm vi token theo từng resource server và danh tính người dùng/ủy quyền tương ứng.

## 5. `Origin`, `Host`, CORS và CSRF: bốn khái niệm khác nhau

### 5.1. `Origin` nói người gọi trong trình duyệt xuất phát từ đâu

Header HTTP `Origin` biểu diễn **nguồn web** theo tổ hợp scheme, hostname và port:

```http
Origin: https://assistant.example.test
```

`https://assistant.example.test` khác với:

- `http://assistant.example.test` — scheme khác.
- `https://assistant.example.test:8443` — port khác.
- `https://attacker.example.test` — hostname khác.
- `null` — giá trị đặc biệt, thường phát sinh từ nguồn opaque, không phải origin đáng tin.

Một allowlist nên chứa **origin chính xác** của frontend/host có quyền gọi MCP. Với origin trên trình duyệt, không dùng ký tự đại diện `*` cho MCP endpoint có quyền, và tránh so sánh bằng cách `startsWith("https://assistant.example.test")` vì `https://assistant.example.test.attacker.invalid` có cùng tiền tố.

### 5.2. `Host` xác định máy chủ đích

Header `Host` (hoặc `:authority` ở HTTP/2) thường biểu diễn địa chỉ máy chủ mà request đang nhắm tới:

```http
Host: 127.0.0.1:8081
Origin: https://attacker.example.test
```

Khi DNS rebinding, kẻ tấn công có thể dùng domain họ kiểm soát để trình duyệt truy cập dịch vụ cục bộ. Vì vậy cần xác thực nguồn web được phép, giới hạn địa chỉ lắng nghe, không tin host headers bất thường và vẫn yêu cầu auth. `Host` không chứng minh ai là người dùng.

Kiểm tra `Host`/authority cũng phải chú ý reverse proxy hợp lệ, tên public và những header chuyển tiếp đã được proxy chuẩn hóa. Không lấy raw `Host` để dựng URL nhạy cảm hoặc chọn tenant nếu chưa có policy chính xác.

### 5.3. CORS quản lý quyền đọc response của trình duyệt

**CORS** là cơ chế browser dùng để quyết định một script ở origin A có thể truy cập response từ origin B hay không. Server cấu hình `Access-Control-Allow-Origin` và các header liên quan để hỗ trợ những frontend được phép.

Nhưng **CORS không thay thế kiểm tra Origin phía server**:

- Một số request đơn giản vẫn có thể được trình duyệt gửi đi ngay cả khi browser không cho JavaScript đọc response.
- Công cụ ngoài trình duyệt như `curl` có thể tự đặt header `Origin`.
- CORS không xác thực user, không cấp scope và không kiểm tra quyền tool.
- Một cấu hình CORS “không trả header” không phải một chính sách từ chối request hoàn chỉnh ở tầng backend.

Với MCP HTTP, cần từ chối request từ Origin không được phép **trước khi đi vào xử lý nghiệp vụ**, đồng thời cấu hình CORS đúng nếu có frontend cross-origin hợp lệ.

### 5.4. CSRF và phiên dựa trên cookie

**CSRF** là nguy cơ trình duyệt mang sẵn cookie/credential và bị trang khác dẫn dụ gửi hành động. Nếu MCP endpoint dùng **cookie session**, phải có biện pháp CSRF phù hợp: token chống CSRF, SameSite cookies, Origin/Referer checking và chính sách session.

Nếu MCP endpoint là API **stateless chỉ chấp nhận bearer token trong Authorization header**, không chấp nhận cookie để xác thực và áp dụng Origin kiểm tra độc lập, có thể có chính sách CSRF khác. Không nên sao chép `csrf.disable()` từ một ví dụ mà chưa bảo đảm toàn bộ điều kiện về bearer-only và không có side effects qua cơ chế xác thực ambient.

### 5.5. DNS rebinding và vì sao localhost chưa đủ

Giới hạn `server.address` về `127.0.0.1` ngăn máy khác mở TCP connection trực tiếp qua giao diện mạng ngoài. Tuy nhiên, **trình duyệt chạy trên chính máy người dùng** có thể được kẻ tấn công hướng đến địa chỉ loopback thông qua một domain được kiểm soát. Vì thế chỉ bind localhost không đủ để chống mọi tấn công từ trang web độc hại.

Một chiến lược phòng vệ gồm:

1. Bind loopback nếu chỉ có client trên cùng máy.
2. Xác minh Origin nếu request có header; từ chối Origin không được phép.
3. Kiểm soát Host/authority và chính sách đối với forwarded headers.
4. Xác thực và phân quyền cho các MCP request, kể cả khi đến từ localhost.
5. Hạn chế API nguy hiểm; với tool ghi yêu cầu xác nhận và kiểm tra quyền backend.

## 6. Kiểm tra Origin đúng cách ở MCP HTTP endpoint

### 6.1. Chính sách allowlist

Chẳng hạn MCP Server chỉ cho phép frontend `https://assistant.example.test` truy cập qua trình duyệt. Có thể thiết kế:

| Origin nhận được | Xử lý |
|---|---|
| `https://assistant.example.test` | Cho qua kiểm tra Origin; vẫn phải xác thực và phân quyền |
| `https://assistant.example.test:8443` | Chặn nếu chưa nằm trong allowlist |
| `http://assistant.example.test` | Chặn do scheme khác |
| `https://attacker.example.test` | Chặn |
| `null` | Chặn |
| Hai header Origin hoặc giá trị định dạng lạ | Chặn |
| Không có header Origin | Có thể cho client ngoài trình duyệt đi tiếp, **nhưng phải xác thực độc lập**; nếu endpoint chỉ phục vụ browser, có thể chọn chính sách chặn |

Vì một HTTP client ngoài trình duyệt có thể **giả mạo Origin**, giá trị đúng trong allowlist chỉ có nghĩa vượt qua lớp kiểm tra nguồn web, **không chứng minh danh tính**. Ngoài `Origin`, đừng chấp nhận kết nối không có token hợp lệ chỉ vì chúng đến từ địa chỉ nội bộ.

### 6.2. Ví dụ Spring MVC `OncePerRequestFilter`

Đoạn sau minh họa cách kiểm tra **Origin hiện diện** cho tất cả các phương thức đi vào `/mcp`. Ví dụ giả định dùng Spring Boot MVC và có lớp auth khác bảo vệ endpoint. Điều chỉnh đường dẫn MCP theo starter/version thực tế.

```java
package dev.example.mcpsecurity;

import java.io.IOException;
import java.util.Enumeration;
import java.util.Set;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public final class McpOriginFilter extends OncePerRequestFilter {

    private static final Set<String> ALLOWED_ORIGINS =
            Set.of("https://assistant.example.test");

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String uri = request.getRequestURI();
        String contextPath = request.getContextPath();
        if (!contextPath.isEmpty() && uri.startsWith(contextPath)) {
            uri = uri.substring(contextPath.length());
        }
        return !uri.equals("/mcp") && !uri.startsWith("/mcp/");
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        Enumeration<String> origins = request.getHeaders("Origin");

        if (origins.hasMoreElements()) {
            String origin = origins.nextElement();

            // Chặn nhiều Origin headers, Origin:null và tên không thuộc
            // allowlist. So sánh chính xác thay vì startsWith/contains.
            if (origins.hasMoreElements()
                    || !ALLOWED_ORIGINS.contains(origin)) {
                response.sendError(
                        HttpServletResponse.SC_FORBIDDEN,
                        "Origin không được phép");
                return;
            }
        }

        // Thiếu Origin chỉ vượt qua lớp kiểm tra này;
        // Spring Security vẫn PHẢI xác thực request.
        chain.doFilter(request, response);
    }
}
```

**Giới hạn của ví dụ:**

- Đây là filter Spring MVC **do ứng dụng tự thêm**, không phải lời khẳng định Spring AI đã tự cấu hình Origin filter.
- Các giá trị `https://assistant.example.test` và `/mcp` là cấu hình ví dụ; trong production nên lấy allowlist từ cấu hình đã được review.
- Logic cho request **không có Origin** tiếp tục đi tới lớp xác thực; phù hợp khi phục vụ MCP clients ngoài trình duyệt bằng bearer/mTLS. Nếu kiến trúc browser-only, chọn chính sách chặt hơn.
- Nếu một proxy đã chuẩn hóa hoặc thay đổi URL nội bộ, cần xác định route thực sự trước khi dùng `shouldNotFilter`; không để các endpoint MCP khác lọt ngoài filter.
- Filter cần áp dụng cả POST, GET SSE, DELETE/session và OPTIONS nếu những phương thức đó được endpoint hỗ trợ. Không chỉ filter request đầu tiên rồi bỏ qua luồng kế tiếp.
- Kiểm tra Origin không thay thế giới hạn kích thước request, quota, kiểm tra Host và backend authorization.

### 6.3. Những cách kiểm tra không an toàn

Tránh:

```java
// PHẢN VÍ DỤ: chấp nhận domain giả có tiền tố trùng.
if (origin.startsWith("https://assistant.example.test")) {
    allow();
}

// PHẢN VÍ DỤ: origin không phải cơ chế xác thực.
if ("https://assistant.example.test".equals(origin)) {
    skipAuthentication();
}

// PHẢN VÍ DỤ: CORS wildcard không phải lớp bảo vệ MCP endpoint.
response.setHeader("Access-Control-Allow-Origin", "*");
```

`allow()` và `skipAuthentication()` ở đây chỉ là **pseudocode minh họa cách làm sai**, không phải method Java thực. Trong triển khai thật, cần so sánh origin chính xác và luôn giữ authentication/authorization.

## 7. Cấu hình Spring Security và CORS kết hợp với Origin validation

### 7.1. Ví dụ API dùng bearer JWT

Đây là một **mẫu lựa chọn** cho Spring Boot ứng dụng MCP HTTP **stateless**, trong đó tất cả lời gọi MCP đều phải có bearer JWT và không sử dụng cookie để xác thực. Dự án cần các dependency Spring Security, OAuth2 Resource Server và bộ cấu hình JWT issuer/JWKS phù hợp:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Bean minh họa:

```java
package dev.example.mcpsecurity;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/mcp", "/mcp/**")
            .cors(Customizer.withDefaults())
            // Chỉ phù hợp khi MCP endpoint KHÔNG xác thực qua cookie.
            // CSRF policy cho các web endpoint khác phải được giữ riêng.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain denyOtherEndpoints(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

Ví dụ trên không tự kiểm tra **audience** và **scope** tùy nghiệp vụ; phải cấu hình JWT validator/authorization policy riêng để xác nhận token thực sự dành cho MCP resource server này và được phép dùng tool. Việc `authenticated()` thành công chỉ cho biết request có principal hợp lệ theo resource server, **chưa chứng minh được quyền xem đơn hàng hoặc quyền hủy đơn**.

Cấu hình issuer chỉ mang tính mẫu:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/demo
```

Tên host chỉ để minh họa. Production cần đối chiếu provider, issuer chính xác, keys, token validation và đường đi mạng. Không sử dụng fake JWT hoặc cấu hình `permitAll()` trên MCP endpoint chỉ để tránh lỗi 401.

**Điểm quan trọng:** `csrf.disable()` trong chain trên chỉ được cân nhắc vì chain được giới hạn ở endpoint **stateless bearer-only**. Nếu ứng dụng dùng cookie/session hoặc có trình duyệt gửi credential tự động, cần thiết kế lại chống CSRF thay vì sao chép cách tắt này.

### 7.2. CORS cho frontend đã được phê duyệt

Nếu ứng dụng web tại `https://assistant.example.test` cần gọi MCP endpoint ở origin khác, có thể cấp CORS cho đúng frontend đó:

```java
package dev.example.mcpsecurity;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class McpCorsConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cfg = new CorsConfiguration();
        cfg.setAllowedOrigins(List.of(
                "https://assistant.example.test"));
        cfg.setAllowedMethods(List.of(
                "GET", "POST", "DELETE", "OPTIONS"));
        cfg.setAllowedHeaders(List.of(
                "Authorization", "Content-Type",
                "Mcp-Session-Id", "MCP-Protocol-Version",
                "Last-Event-ID"));
        cfg.setExposedHeaders(List.of("Mcp-Session-Id"));
        cfg.setAllowCredentials(false); // Ví dụ bearer-only, không cookie.

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/mcp", cfg);
        source.registerCorsConfiguration("/mcp/**", cfg);
        return source;
    }
}
```

CORS trả lời câu hỏi “browser có được truy cập response không”; `McpOriginFilter` trả lời câu hỏi “server có chấp nhận request mang Origin này không”. Dùng **cùng một allowlist đã được review** để tránh nơi cho phép và nơi từ chối trái nhau.

Nếu không phục vụ frontend browser cross-origin, không cần bật CORS rộng. Một số header hoặc method có thể thay đổi theo phiên bản MCP transport, đặc biệt với luồng SSE/session; rà soát đúng headers được dùng. Khi người dùng sử dụng cookie credentials, chính sách `allowCredentials`, SameSite, CSRF và auth cần được thiết kế lại, không copy cấu hình bearer-only.

### 7.3. Tránh lộ các đường dẫn khác

Khi tự định nghĩa `SecurityFilterChain` giới hạn ở `/mcp`, ứng dụng có thể còn REST endpoints, health endpoints, actuator hoặc legacy SSE routes. **Phải cấu hình security chain cho các đường dẫn còn lại**. Ví dụ `denyOtherEndpoints` là lựa chọn deny-by-default có chủ đích, không phải cấu hình hoàn chỉnh cho một sản phẩm có API công khai.

Nếu server MCP dùng đường dẫn khác, cập nhật đồng thời:

- Matcher của Spring Security.
- Matcher của Origin filter.
- CORS mapping nếu phục vụ browser.
- Reverse proxy route và network policy.
- Kiểm thử GET/POST/DELETE thực tế.

Không để một endpoint phụ bị bỏ sót chỉ vì bài thực hành giả định `/mcp`.

## 8. Giới hạn địa chỉ lắng nghe đúng môi trường

### 8.1. Loopback cho MCP Server cục bộ

Với Spring Boot chỉ phục vụ MCP Client trên **cùng máy**, cấu hình:

```yaml
server:
  address: 127.0.0.1
  port: 8081
```

Tác dụng: server chỉ lắng nghe địa chỉ IPv4 loopback này. Máy khác không thể trực tiếp mở TCP connection đến `192.168.x.x:8081` qua interface mạng của máy chủ. Nếu MCP Client dùng IPv6 `::1` hoặc `localhost` được hệ điều hành phân giải thành IPv6 trước, cần thống nhất địa chỉ thực tế mà server bind và client dùng.

Cấu hình này **không thay thế auth/Origin validation** vì trình duyệt trên cùng máy vẫn có thể gửi request tới loopback. Dùng `http://127.0.0.1` trong bài phát triển cục bộ chỉ khi threat model và chính sách cho phép; với dữ liệu nhạy cảm hoặc giao tiếp qua mạng, dùng HTTPS.

### 8.2. Vì sao `0.0.0.0` là một quyết định quan trọng?

Cấu hình:

```yaml
server:
  address: 0.0.0.0
  port: 8081
```

thường khiến server lắng nghe trên **mọi địa chỉ IPv4** của môi trường chạy. Nó **không tự công khai ra Internet**, vì firewall/router/NAT/ingress còn quyết định đường đi; nhưng nó **mở rộng bề mặt có thể truy cập** nếu mạng cho phép. Do đó đây phải là lựa chọn có chủ đích, đi cùng firewall, authentication, TLS và kiểm soát route.

Trong container/Kubernetes, backend có thể cần bind `0.0.0.0` để Service/ingress truy cập pod. Khi đó nên:

- Dùng private ClusterIP/service phù hợp, không tùy tiện mở NodePort/LoadBalancer public.
- Giới hạn ingress network bằng NetworkPolicy hoặc cơ chế tương đương.
- Chỉ cho các proxy/client hợp lệ gọi endpoint.
- TLS ở ingress và, khi cần, trên đường từ ingress tới workload.
- Không expose actuator, management port và debug endpoint ra cùng một đường public.
- Bảo đảm cấu hình MCP Client trỏ đúng DNS/port/transport.

### 8.3. Reverse proxy trên cùng máy

Nếu Nginx/HAProxy và Spring Boot chạy cùng host:

```text
Internet / trusted internal clients
         |
      HTTPS :443
         |
   Reverse proxy (TLS)
         |
  127.0.0.1:8081
         |
   Spring Boot MCP
```

Lúc này `server.address: 127.0.0.1` có thể là giới hạn hữu ích. Nhưng nếu Nginx chạy ở **container khác**, `127.0.0.1` của container proxy không phải loopback của container backend. Cần dùng interface/named network đúng và bảo vệ nó.

### 8.4. Kiểm tra port có thật sự lộ không

Có thể dùng lệnh quan sát trong môi trường thực hành:

```bash
# Linux: xem bind address trên máy chạy server.
ss -ltnp | grep 8081

# Thử từ chính máy server.
curl -v http://127.0.0.1:8081/mcp
```

Với PowerShell trên Windows:

```powershell
Get-NetTCPConnection -LocalPort 8081 -State Listen |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
```

Các lệnh dùng để **kiểm tra kết nối và bind**, không phải test MCP protocol hoàn chỉnh. `curl` có thể nhận 401, 405 hoặc lỗi giao thức khi GET không được hỗ trợ; điều đó vẫn có thể chứng minh socket truy cập được. Để xác minh server **không mở ra ngoài**, thử kết nối từ một máy khác trong mạng thử nghiệm đã được cho phép, kết hợp kiểm tra firewall/ingress. Không quét những hệ thống không thuộc quyền quản lý của mình.

## 9. Phân biệt lớp bảo vệ tại proxy và tại ứng dụng

### 9.1. Ma trận trách nhiệm

| Điều cần bảo vệ | Proxy/ingress | Spring Boot / MCP Server |
|---|---|---|
| TLS certificate cho public hostname | Thường quản lý | Nếu TLS termination ở proxy, không nhất thiết giữ public cert |
| TLS từ proxy tới backend | Có thể cấu hình | Backend phải hỗ trợ khi thiết kế yêu cầu |
| Origin allowlist | Có thể lọc sớm | Nên kiểm tra lại trong ứng dụng hoặc gateway đáng tin |
| Host/authority | Chặn host không phù hợp | Không tin raw forwarded headers |
| Token và scope | Có thể kiểm tra ở gateway | Cần nhận identity đáng tin và kiểm tra quyền nghiệp vụ |
| Path/method routing | Chỉ mở endpoint cần thiết | Bảo vệ đúng mọi method MCP sử dụng |
| Rate limit, body size, SSE connections | Chặn request quá mức | Giới hạn tiếp ở application/service |
| Tool permissions | Không thể suy ra đầy đủ từ URL chung | Kiểm tra tool/user/tenant và hậu quả nghiệp vụ |

### 9.2. Trường hợp proxy đã thêm CORS

Không nên có một cấu hình CORS quá rộng ở proxy (ví dụ `Access-Control-Allow-Origin: *` cho mọi origin) trong khi host tin rằng Spring Security đã áp giới hạn. Hai lớp cần thống nhất và không trả các header CORS mâu thuẫn.

Việc proxy chỉ cho request từ mạng nội bộ cũng không làm mọi MCP request đáng tin. Một thiết bị bị xâm nhập trong mạng nội bộ vẫn có thể gửi request; auth và authorization vẫn cần thiết.

### 9.3. TLS termination và thông tin nguồn request

Nếu ứng dụng nhận HTTP từ proxy, nó có thể thấy `request.isSecure() == false` dù người dùng đã kết nối HTTPS tới ingress. Chỉ dùng các thông tin forwarded đã được chuẩn hóa bởi proxy tin cậy để xác định scheme public. Đừng lấy `X-Forwarded-For` từ request trực tiếp làm bằng chứng IP người dùng thật; cũng đừng áp chính sách quyền chỉ dựa vào IP do client tự khai.

## 10. Test tích hợp Origin, TLS và bind address

### 10.1. Kiểm thử Origin ở lớp filter

Có thể kiểm thử Java filter **độc lập với MCP transport** bằng MockMvc; như vậy sẽ phát hiện lỗi allowlist trước khi thử toàn bộ luồng MCP:

```java
package dev.example.mcpsecurity;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

class McpOriginFilterTest {

    private MockMvc mvc;

    @RestController
    static class DummyEndpoint {
        @PostMapping("/mcp")
        ResponseEntity<String> mcp() {
            return ResponseEntity.ok("test only");
        }
    }

    @BeforeEach
    void setUp() {
        mvc = MockMvcBuilders
                .standaloneSetup(new DummyEndpoint())
                .addFilters(new McpOriginFilter())
                .build();
    }

    @Test
    void unknownOriginIsRejected() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin", "https://attacker.example.test"))
                .andExpect(status().isForbidden());
    }

    @Test
    void trustedOriginPassesThisFilter() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin", "https://assistant.example.test"))
                .andExpect(status().isOk());
    }

    @Test
    void nullOriginIsRejected() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin", "null"))
                .andExpect(status().isForbidden());
    }

    @Test
    void prefixAttackIsRejected() throws Exception {
        mvc.perform(post("/mcp")
                .header("Origin",
                        "https://assistant.example.test.attacker.invalid"))
                .andExpect(status().isForbidden());
    }
}
```

**Cảnh báo đúng phạm vi test:** các trường hợp `isOk()` trên là do **DummyEndpoint trong MockMvc không gắn Spring Security**. Nó chỉ chứng minh Origin filter cho request đi tiếp. Trong ứng dụng thật, request thiếu bearer token **phải tiếp tục bị từ chối** bởi security chain. Test Spring Security cần chạy riêng trong context có auth config và identity giả lập hợp lệ.

### 10.2. Kiểm thử HTTPS và chứng chỉ

Với môi trường HTTPS thử nghiệm đã được cấp chứng chỉ phù hợp:

```bash
# Kiểm tra handshake, chuỗi tin cậy và URL.
curl -v https://mcp.example.test/mcp
```

Đầu ra có thể là 401 hoặc phương thức không hỗ trợ nếu chưa gửi bearer token/request MCP hợp lệ. Điều cần kiểm tra trước là TLS handshake, certificate name, CA trust và route đến đúng endpoint.

Không sử dụng `curl -k` hoặc cấu hình client “trust all certificates” làm phương pháp vận hành. Nếu chứng chỉ tự ký ở môi trường test, đưa CA thử nghiệm vào trust store hoặc sử dụng tùy chọn `--cacert` với CA mà bạn kiểm soát.

### 10.3. Kịch bản kiểm thử end-to-end

| Test case | Cấu hình/tình huống | Kết quả mong đợi |
|---|---|---|
| TLS hợp lệ | Cert đúng hostname/CA, chưa auth | TLS pass; HTTP auth có thể trả 401 |
| TLS sai hostname | Client gọi bằng tên không có trong SAN | Handshake/hostname validation fail |
| CA không tin cậy | Cert tự ký chưa nhập trust store | Client từ chối kết nối |
| HTTP ngoài mạng không cho phép | MCP chỉ bind loopback | Không mở được TCP connection trực tiếp từ máy khác |
| Local browser gửi Origin lạ | `Origin: https://attacker.example.test` | Bị Origin filter từ chối |
| Origin hợp lệ, token sai | Frontend đã duyệt, JWT sai | Vẫn bị authentication từ chối |
| Thiếu Origin, không token | MCP client ngoài browser không gửi Origin | Vẫn bị authentication từ chối |
| Origin giả có tiền tố trùng | `https://assistant.example.test.attacker.invalid` | Bị chặn |
| Origin `null` | Trang nguồn opaque | Bị chặn |
| CORS preflight nguồn đúng | `OPTIONS` với Origin allowlisted | Preflight được xử lý theo config; chưa cấp quyền gọi tool |
| CORS preflight nguồn lạ | `OPTIONS` với Origin ngoài allowlist | Không được CORS chấp nhận/Origin filter từ chối |
| POST MCP với auth đúng | Request initialize/tools/list đúng giao thức | Server xử lý theo capability và quyền |
| SSE GET nếu hỗ trợ | Kết nối nhận luồng dài | Có auth, Origin check và timeout phù hợp |
| DELETE session nếu hỗ trợ | Kết thúc session | Auth/Origin check tương ứng, không xóa phiên khác |
| Proxy public HTTPS/backend loopback | Proxy và app cùng host | Public HTTPS dùng được; backend không lộ interface ngoài |
| Proxy và app khác container | Backend bind sai `127.0.0.1` | Không đi được; sửa private-network binding có kiểm soát |
| Header Forwarded bị giả | Client gửi `X-Forwarded-Proto: https` | Không được quyền giả scheme/identity |
| Tool ghi trái quyền | User có token nhưng thiếu permission | Backend từ chối, không ghi giao dịch |
| Lộ legacy SSE endpoint | Chỉ `/mcp` được bảo vệ | Test phát hiện route ngoài filter và yêu cầu sửa |

### 10.4. Đánh giá kết quả test đúng lớp

Một request có thể nhận HTTP 403 vì **Origin filter**, vì **Spring Security thiếu quyền** hoặc vì **backend authorization**. Cùng mã 403 không đủ để biết lớp nào đã xử lý. Log nội bộ nên có reason code/tracing phù hợp mà không lộ secret:

```text
event=mcp.request.denied
reason=origin_not_allowed
method=POST
path=/mcp
connection=knowledge-http
trace_id=trace-7fa
```

Tránh log đầy đủ bearer token, cookies, raw request body hoặc thông tin riêng tư. Với STDIO, log về stderr, không in JSON-RPC và log lẫn nhau lên stdout.

## 11. Bài thực hành: MCP Server an toàn trên máy phát triển và qua proxy

### 11.1. Yêu cầu

Chuẩn bị một ứng dụng Spring Boot MCP Server có tool chỉ đọc `get_catalog_item(sku)` và một MCP Client/host sử dụng tool đó. Chọn đúng bộ Java/Spring Boot/Spring AI phiên bản tương thích, starter MCP Server transport HTTP và Spring Security.

Để tránh rủi ro thực thi giao dịch, dùng **dữ liệu giả lập**, không dùng secret production hoặc tool ghi thật. Mục tiêu là **bảo vệ kết nối**, không phải triển khai hệ thống kinh doanh.

### 11.2. Phần A — bảo vệ máy cục bộ

1. Cấu hình MCP Server ở `127.0.0.1` và cổng phát triển riêng.
2. Xác định đường dẫn MCP thực (ví dụ `/mcp`) và các phương thức HTTP mà starter hỗ trợ.
3. Thêm `McpOriginFilter` với một origin frontend phát triển duy nhất, ví dụ `http://localhost:5173` **chỉ trong profile local**.
4. Đảm bảo client ngoài trình duyệt thiếu Origin vẫn phải trải qua authentication.
5. Dùng MockMvc kiểm thử Origin hợp lệ, không hợp lệ, `null` và tiền tố giả.
6. Dùng `ss` hoặc `Get-NetTCPConnection` kiểm tra bind address. Từ máy khác trong mạng thử nghiệm, xác nhận cổng không thể truy cập trực tiếp.
7. Bật logging an toàn, không ghi token hoặc nội dung tool nhạy cảm.

### 11.3. Phần B — chuyển sang HTTPS

1. Tạo chứng chỉ thử nghiệm hợp lệ cho tên hostname bạn dùng; cấp CA phù hợp.
2. Bật TLS trực tiếp trong Spring Boot **hoặc** triển khai reverse proxy HTTPS tin cậy.
3. Kiểm tra tên chứng chỉ, CA, timeout, hostname và đường dẫn MCP.
4. Thêm token authentication phù hợp; xác nhận request không token bị từ chối.
5. Nếu có frontend cross-origin, cấu hình CORS chính xác cho Origin đã duyệt, không dùng wildcard.
6. Thử request POST và SSE GET/DELETE nếu server thực sự hỗ trợ các phương thức đó.
7. Kiểm tra rằng proxy không chuyển `Forwarded` hoặc `X-Forwarded-*` giả từ client trực tiếp vào ứng dụng.

### 11.4. Phần C — kiểm thử ranh giới quyền

1. Tạo một user/token có quyền đọc danh mục, một user/token không có quyền.
2. Kiểm tra server không đưa dữ liệu catalog cho token sai hoặc sai audience.
3. Nếu thêm tool ghi giả lập, yêu cầu phê duyệt và kiểm tra ACL backend độc lập với Origin.
4. Mô phỏng cấu hình sai `server.address: 0.0.0.0` trong mạng thử nghiệm và ghi nhận bề mặt mở rộng; **không thử trên host production**.
5. Viết một bảng đánh giá chỉ rõ lớp nào chặn: TLS, Origin, JWT, backend permission hoặc network.
6. Đối chiếu hành vi của MCP Client/ChatClient khi server từ chối kết nối hoặc trả lỗi: ứng dụng phải báo chưa truy cập được dữ liệu, không tự bịa kết quả.

### 11.5. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
|---|---|
| Transport được xác định | Phân biệt STDIO, Streamable HTTP và legacy HTTP+SSE |
| TLS đúng | Client xác minh certificate, hostname và trust chain |
| Origin được kiểm tra | Origin lạ và `null` bị chặn; Origin đúng vẫn phải auth |
| CORS đúng phạm vi | Chỉ frontend được duyệt nhận response cross-origin |
| Không mở cổng ngoài ý muốn | Bind loopback hoặc private network kèm firewall/NetworkPolicy |
| Proxy đáng tin | Forwarded headers được kiểm soát, backend không lộ trực tiếp |
| Authentication tách authorization | JWT hợp lệ chưa đủ để gọi tool trên dữ liệu ngoài quyền |
| Không có bảo vệ giả | Session ID, serverInfo hay Origin không bị coi là user identity |
| Kiểm thử được lỗi | Phân biệt lỗi chứng chỉ, connection, Origin, auth và tool |
| Không rò rỉ thông tin | Logs không chứa token/secret và không có dữ liệu ngoài phạm vi |

## 12. Những nhầm lẫn cần tránh

- **“MCP chạy trên localhost là an toàn tuyệt đối.”** Sai: trình duyệt cục bộ, DNS rebinding và process cùng máy vẫn có thể là bề mặt tấn công.
- **“Đã dùng HTTPS thì không cần kiểm tra Origin.”** Sai: TLS không thay nhiệm vụ chống request từ nguồn web không được phép.
- **“`Origin` hợp lệ tức user đã đăng nhập.”** Sai: Origin không phải danh tính được xác thực.
- **“CORS tự động chặn mọi request độc hại.”** Sai: CORS chủ yếu kiểm soát khả năng browser đọc response, không thay kiểm tra server-side.
- **“Chỉ cần kiểm tra POST, GET SSE và DELETE không quan trọng.”** Sai: phải bảo vệ mọi phương thức MCP được hỗ trợ.
- **“`0.0.0.0` nghĩa là chắc chắn công khai Internet.”** Không hẳn: mạng/firewall quyết định đường đi, nhưng nó mở rộng interface lắng nghe.
- **“Bind `127.0.0.1` trong container vẫn cho ingress ở container khác truy cập.”** Sai trong cấu hình mạng thông thường; cần bind trên private interface thích hợp.
- **“Header `X-Forwarded-Proto: https` chứng minh request đã dùng TLS.”** Sai nếu header đến từ nguồn không tin cậy.
- **“Dùng `curl -k` là cách xử lý chứng chỉ production.”** Sai: tắt kiểm tra TLS làm mất xác minh endpoint.
- **“Có JWT hợp lệ là đủ quyền gọi mọi tool.”** Sai: cần kiểm tra audience, scope và authorization nghiệp vụ.
- **“Có MCP Session ID nghĩa là đã xác thực.”** Sai: session ID không thay thế user identity.
- **“STDIO cũng cần SSL và Origin filter.”** Không: bản thân STDIO không phải HTTP; phải giới hạn process/OS và bảo vệ những kết nối mạng khác mà process mở.
- **“Cứ thêm Spring Security là mọi MCP endpoint đều được bảo vệ.”** Không nhất thiết: phải kiểm tra đúng paths, methods, filter chains và các endpoint legacy.
- **“Lỗi 403 luôn là thiếu quyền nghiệp vụ.”** Không: có thể do Origin, authentication/authorization hoặc proxy; cần trace theo tầng.

## 13. Tổng kết

Để bảo vệ kết nối **Spring AI MCP HTTP**, cần phối hợp ba lớp được thiết kế theo kiến trúc triển khai:

1. **TLS/HTTPS** bảo vệ và xác minh đường truyền, kể cả khi có reverse proxy và nhiều chặng mạng.
2. **Origin validation** từ chối nguồn web ngoài danh sách, là lớp phòng vệ quan trọng trước các request không mong muốn từ trình duyệt và DNS rebinding; không đồng nghĩa với CORS hay authentication.
3. **Bind address/network boundary** bảo đảm MCP Server chỉ lắng nghe trên những interface cần thiết, hạn chế mạng truy cập bằng firewall, ingress hoặc NetworkPolicy.

Bên cạnh đó, luôn áp dụng **authentication và authorization theo người dùng, tool và tài nguyên**, kiểm tra proxy/forwarded headers, giới hạn thời gian/kích thước request và thử các kịch bản lỗi. Với STDIO, bảo vệ tập trung ở tiến trình và quyền hệ điều hành. Khi tất cả lớp được kiểm chứng, `ChatClient` và MCP Client có thể tích hợp công cụ, tài nguyên và prompt qua một kênh đáng tin hơn mà không vô tình mở cửa cho hệ thống hoặc dữ liệu nhạy cảm.
