# Kiểm tra chính sách chuyển hướng và tiêu đề Host được tin cậy

Một ứng dụng có thể xác thực người dùng đúng, tham số hóa SQL đầy đủ và vẫn gặp vấn đề nghiêm trọng nếu **tin nhầm dữ liệu về đích chuyển hướng hoặc hostname do HTTP client cung cấp**. Ví dụ, ứng dụng nhận `?next=...` rồi trả ngay trong header `Location`; hoặc dùng `Host`/`X-Forwarded-Host` để tạo liên kết đặt lại mật khẩu gửi qua email. Nếu không kiểm soát ranh giới tin cậy, địa chỉ do người gửi request lựa chọn có thể xuất hiện trong phản hồi hoặc liên kết mà người dùng tin là do dịch vụ chính thức tạo ra.

Hai câu hỏi cần tách bạch: **Ứng dụng có được phép chuyển hướng tới đích nào?** và **ứng dụng được phép tin hostname/scheme/port do thành phần nào cung cấp?** Kiểm tra `Host` không tự sửa một open redirect dùng `next`; ngược lại, giới hạn `next` không ngăn được ứng dụng tạo absolute URL từ `Host` chưa xác minh. Trong hệ thống có CDN, reverse proxy, API gateway và Spring Boot, còn phải biết các header `Forwarded`, `X-Forwarded-Host` và `X-Forwarded-Proto` đã được xử lý ở lớp nào.

Bài thuộc chương **Cấu hình ứng dụng** của module **DEVSECOPS_SAST_DAST**. Chúng ta kết hợp **SAST** bằng Semgrep/CodeQL để tìm đường dữ liệu từ request đến header chuyển hướng hoặc trình tạo URL; **DAST** bằng OWASP ZAP, cURL và browser test để xác minh hành vi runtime; sau đó đánh giá alert sai, giới hạn của phép quét và đưa kiểm tra vào **CI/CD**.

> **Giới hạn an toàn:** chỉ thử trên lab/staging được cấp quyền, domain và tài khoản giả, không tạo liên kết đặt lại mật khẩu thật hoặc gửi email đến người dùng thật. Những ví dụ hostname lạ dùng miền `example.test` để quan sát ứng dụng có từ chối hoặc giữ đích chuẩn hay không; không phải hướng dẫn chuyển lưu lượng đến hệ thống ngoài phạm vi đã duyệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vai trò của HTTP `Host`, HTTP/2 `:authority`, `Forwarded`/`X-Forwarded-*`, HTTP `Location` và chính sách origin của ứng dụng.
2. Phân biệt **open redirect**, **Host header injection/poisoning**, **password-reset link poisoning**, **cache-related risk** và **redirect cấu hình hợp lệ**.
3. Thiết kế allowlist hostname/origin, cấu hình **canonical public origin** và ranh giới **trusted reverse proxy**.
4. Phân biệt redirect **tương đối**, **cùng origin**, **ngoại miền được phê duyệt**, và đích do người dùng kiểm soát; hiểu ý nghĩa `301/302/303/307/308`.
5. Nhận diện nguy cơ khi xây absolute URL bằng `request.getServerName()` hoặc header mà không xác minh.
6. Thiết kế kiểm thử có đối chứng cho tham số `next/returnUrl`, request Host khác thường, proxy forwarding, liên kết đặt lại mật khẩu và callback OAuth/OIDC trong lab.
7. Đọc finding Semgrep/CodeQL/ZAP theo đường **source → validation → sink**, phân loại false positive/false negative và phần chưa kiểm tra.
8. Tích hợp test với quality gate CI/CD có thể truy vết, không đưa token, cookie hoặc reset link nhạy cảm vào log.

## 2. Các thành phần HTTP liên quan đến ranh giới tin cậy

### 2.1. Host và :authority: địa chỉ mà client yêu cầu

Trong HTTP/1.1, header `Host` chỉ định tên máy chủ và cổng của request; ví dụ:

```http
GET /account/profile HTTP/1.1
Host: app.staging.example.test
Cookie: SESSION=<test-session-managed-by-browser>
```

Trong HTTP/2, thông tin authority thường được thể hiện bằng pseudo-header `:authority`. Khi request qua gateway, server cuối có thể thấy một giá trị `Host` đã được biến đổi theo cấu hình proxy. **Hostname trong request không phải một bí mật đã được xác thực của ứng dụng**: nó có thể là input do client chọn và cần được đối chiếu với host/route được phép.

Không đánh đồng tên miền trong `Host` với **DNS, TLS certificate, SNI, header Origin hoặc quyền truy cập của người dùng**. Chúng liên quan nhưng có vai trò khác nhau; kiểm tra một yếu tố không tự xác thực tất cả những yếu tố còn lại.

### 2.2. Forwarded/X-Forwarded-Host có thể đưa ra một “host khác”

Khi HTTPS dừng tại reverse proxy và proxy kết nối nội bộ tới ứng dụng, ứng dụng có thể cần biết **public scheme/host/port** để tạo redirect, absolute URL hoặc callback. Một số hệ thống dùng:

```http
GET /account/profile HTTP/1.1
Host: orders-service.internal
Forwarded: proto=https;host=app.staging.example.test
X-Forwarded-Host: app.staging.example.test
X-Forwarded-Proto: https
X-Forwarded-Port: 443
```

Đây là **ví dụ luồng proxy**, không phải yêu cầu gửi đồng thời tất cả header. `Forwarded` là một cú pháp chuẩn hóa; `X-Forwarded-*` là quy ước rất phổ biến nhưng có biến thể. Nếu client Internet được tự ý đặt chúng và backend tin ngay, một giá trị chưa tin cậy có thể lấn át host mà gateway đã xác minh.

**Quy tắc:** chỉ tin forwarded headers khi request thực sự đến từ **proxy được tin cậy**, và proxy đó đã **xóa/ghi đè** những giá trị client cung cấp theo chính sách. Cho phép toàn Internet tự đặt `X-Forwarded-Host` rồi ứng dụng đọc như dữ liệu đáng tin là một lỗi cấu hình phổ biến.

### 2.3. Location: kết quả của quyết định chuyển hướng

Server thông báo redirect bằng mã 3xx và header `Location`:

```http
HTTP/1.1 302 Found
Location: /dashboard
Cache-Control: no-store
```

Một `Location` **tương đối** như `/dashboard` thường tránh phải tự suy đoán hostname trong server. Ngược lại, `Location: https://app.staging.example.test/dashboard` là absolute URL và cần được lấy từ **nguồn origin đã xác minh**. Với redirect phụ thuộc tham số của client, cần quyết định **đích nào được phép**, không chỉ nối chuỗi.

### 2.4. Sơ đồ đường đi của dữ liệu

```mermaid
flowchart TD
    A[HTTP client / browser] --> B[Host, URL, query, Forwarded headers]
    B --> C[CDN / ingress / reverse proxy]
    C --> D{Host + forwarding policy hợp lệ?}
    D -->|Không| X[Từ chối hoặc xử lý theo policy]
    D -->|Có| E[Ứng dụng Spring/API]
    E --> F{Đích redirect được phép?}
    F -->|Có| G[Location: relative path hoặc allowlisted origin]
    F -->|Không| H[Fallback an toàn / lỗi input]
    E --> I[Email, callback, absolute URL builders]
    I --> J[Canonical public origin đã cấu hình]
```

Trong sơ đồ, cả **gateway** lẫn **ứng dụng** cần kiểm soát phù hợp. Chỉ có validation ở một lớp mà các đường truy cập khác bỏ qua lớp ấy sẽ tạo ra khoảng trống; do đó phải biết **route thực tế của deployment**.

## 3. Chính sách chuyển hướng: hợp lệ và không hợp lệ theo ngữ cảnh

### 3.1. Chuyển hướng nội bộ và trường next

Ứng dụng thường đưa người dùng trở lại trang đang xem sau khi đăng nhập, ví dụ `/login?next=/orders`. Đây là nhu cầu hợp lệ nếu `next` được xử lý như **một đích thuộc tập cho phép**. Nguy cơ xuất hiện khi server dùng nguyên giá trị:

```java
// Mẫu thiếu kiểm soát: không nên dùng trong ứng dụng.
@GetMapping("/continue")
public String continueTo(@RequestParam String next) {
    return "redirect:" + next;
}
```

Nếu framework chấp nhận cả đích tuyệt đối hoặc dạng network-path reference, việc ghép trực tiếp có thể cho phép chuyển hướng ra ngoài chính sách. Không cần có XSS hay SQL injection mới tạo ra **open redirect**.

### 3.2. Chuyển hướng ngoài miền đôi khi là chức năng chính đáng

Không phải redirect cross-origin nào cũng là lỗ hổng. OAuth/OIDC, SSO, cổng thanh toán sandbox hoặc một nhà cung cấp hỗ trợ có thể cần đưa người dùng đến origin khác. Nhưng policy phải ghi:

- **origin hoặc redirect URI chính xác nào được cho phép**;
- ai quản lý registry và cách thay đổi;
- đường nào được thêm query parameter và nguồn tham số;
- có cần `state`, PKCE và kiểm tra callback gắn session hay không;
- có được gửi thông tin xác thực, token hoặc dữ liệu nhạy cảm sang đích không.

Không chọn “cho mọi URL HTTPS” làm chính sách an toàn: HTTPS chỉ nói về giao thức vận chuyển, không nói đích đó được ứng dụng tin cậy hay thuộc tổ chức.

### 3.3. Các mã redirect không giống nhau

| Status | Ý nghĩa khái quát | Điểm cần kiểm tra |
| --- | --- | --- |
| `301 Moved Permanently` | Chuyển hướng lâu dài, có khả năng được cache | Đích có đúng canonical host và scheme? |
| `302 Found` | Redirect thông thường; client có thể đổi phương thức theo hành vi tương thích | Không nhầm POST gốc với GET sau redirect |
| `303 See Other` | Hướng client lấy resource khác, thường bằng GET sau POST | Hợp với Post/Redirect/Get nếu đúng mục đích |
| `307 Temporary Redirect` | Chuyển hướng tạm, **giữ method/body** | Không làm lộ body tới host ngoài chính sách |
| `308 Permanent Redirect` | Chuyển hướng lâu dài, **giữ method/body** | Đặc biệt thận trọng với POST chứa dữ liệu nhạy cảm |

Một ứng dụng không nên dùng 307/308 để đưa request có body nhạy cảm đến một origin chưa được phê duyệt. Redirect từ HTTP sang HTTPS có thể hợp lệ, nhưng phải kiểm tra triển khai thật và không suy rằng HSTS tự sửa mọi chính sách `Location` sai.

### 3.4. Không đánh đồng open redirect và cross-site navigation do người dùng chọn

Nếu người dùng cố ý nhấn một liên kết bên ngoài, đó không mặc nhiên là lỗ hổng. Câu hỏi của một finding open redirect là: **một endpoint được người dùng nhận diện là thuộc dịch vụ có thể bị điều khiển để phát ra chuyển hướng tới đích không được chính sách cho phép hay không**, cùng với khả năng dùng nó trong chuỗi tấn công thực tế.

Severity cần dựa vào nguồn tin cậy, ngữ cảnh, đường chuyển hướng, dữ liệu mang theo và khả năng lạm dụng, **không chỉ vì trả HTTP 302**.

## 4. Host header injection và các hậu quả có thể xảy ra

### 4.1. Password-reset link poisoning

Một ứng dụng tạo email đặt lại mật khẩu bằng cách lấy hostname từ request:

```java
// Ví dụ rủi ro: request host chưa xác minh trở thành origin của URL.
String origin = request.getScheme() + "://" + request.getHeader("Host");
String resetUrl = origin + "/account/reset?token=" + resetToken;
emailService.sendResetLink(testEmail, resetUrl);
```

Nếu header `Host` hoặc forwarded host có thể bị tác động bởi người gửi request và ứng dụng dùng nó để tạo URL, liên kết có thể trỏ tới **origin không được phép**. Tình huống này đặc biệt nghiêm trọng khi một liên kết có token nhạy cảm được gửi cho người dùng trong email có giao diện chính thức; người dùng có thể tin nguồn email nhưng đích của liên kết đã khác.

**Cách đúng** là cấu hình public origin được kiểm soát tại deployment và chỉ sử dụng origin đó khi xây URL tuyệt đối. Token phục hồi phải ngắn hạn, dùng một lần và không rò trong log. Bài học chỉ dùng email/địa chỉ giả; không gửi reset email cho tài khoản thật để thử.

### 4.2. Redirect dựa trên hostname chưa kiểm soát

Một middleware “chuyển mọi request sang HTTPS” có thể xây:

```text
Location: https://<Host từ request>/<path hiện tại>
```

Nếu `Host` bị chấp nhận tùy ý, middleware có thể trả redirect tới host ngoài chính sách thay vì canonical origin. Đây là vấn đề của **trust boundary**, khác với open redirect qua `next`, dù cùng biểu hiện ở header `Location`.

### 4.3. Absolute URL trong email, webhook và thông báo

Những nơi khác thường dùng host từ request:

- email xác nhận tài khoản, reset mật khẩu hoặc magic-login link;
- liên kết tải tài liệu, đường dẫn share/invite và URL trong notification;
- callback URL gửi tới hệ thống bên thứ ba;
- URL canonical trong HTML, Open Graph metadata hoặc sitemap;
- asset link được sinh server-side hoặc redirect sang subdomain.

Không phải mọi absolute URL đều chứa bí mật. Nhưng nếu user có thể chọn host phát sinh và người nhận **tin đây là liên kết chính thức**, cần rà chính sách nội dung và phishing. Một URL trỏ ra ngoài **chưa đủ** kết luận token theft; phải phân biệt khả năng được gửi email, người dùng có nhận/nhấn link hay không và những biện pháp phòng vệ thực tế.

### 4.4. Cache-related poisoning: cần bằng chứng riêng

Một reverse proxy/CDN có thể cache phản hồi dựa trên path và một số header/key. Nếu ứng dụng dùng `Host`/`X-Forwarded-Host` chưa tin cậy để sinh link hoặc `Location`, còn cache lại phục vụ phản hồi đó cho request khác theo **cache key không phân biệt đầy đủ dữ liệu liên quan**, có thể xảy ra vấn đề cache poisoning.

**Không thể kết luận cache poisoning chỉ vì một request trả link lạ.** Cần xác minh có cache thật, cấu hình key/vary đúng, response có được lưu, request của người dùng khác có nhận lại phản hồi đó không, và mức độ nhạy cảm. Nếu không được phép thử tương tác cache, ghi **needs review**, không cố gây thay đổi cache công khai.

### 4.5. Tenant routing và host-based authorization

Ứng dụng đa tenant đôi khi ánh xạ hostname sang tenant, ví dụ `tenant-a.staging.example.test`. Khi đó host không chỉ dùng để sinh URL mà còn **tham gia lựa chọn dữ liệu/quyền**. Phải xác minh:

- tenant identity được map từ **host đã allowlist/được gateway chứng thực** hay từ một header client tùy ý;
- có ràng tenant với authenticated principal ở server không;
- các miền tùy chỉnh của khách hàng có quy trình sở hữu/xác minh DNS và lifecycle không;
- backend có thể bị gọi trực tiếp với host khác và vượt policy edge không;
- caching và cookie domain có tách tenant đúng không.

**Hostname không thay thế object authorization**. Dù host đúng tenant A, service vẫn cần kiểm tra user được phép xem tài nguyên cụ thể của A.

## 5. Trust boundary cho Host và forwarded headers

### 5.1. Mô hình “client → proxy → backend”

```mermaid
flowchart LR
    C[Client / Internet] --> E[Edge allowlist Host & TLS policy]
    E --> P[Reverse proxy được tin cậy]
    P -->|Ghi đè host/proto headers theo policy| A[Backend application]
    A --> U[Canonical public origin trong cấu hình]
    A --> R[Redirect & URL builder đã validate]
```

Nếu client có thể kết nối trực tiếp backend, bypass proxy hoặc đi qua một proxy khác không sanitize forwarded headers, mô hình trên **không còn đúng cho mọi đường**. Phải có network restrictions và chính sách đồng nhất ở ingress/backend theo cấu trúc thực tế.

### 5.2. Cách chọn Host hợp lệ

Một ứng dụng một domain thường có allowlist cụ thể, ví dụ `app.staging.example.test`. Khi kiểm tra nên xét:

1. **Scheme** yêu cầu HTTPS, ngoại lệ chỉ ở môi trường test được phê duyệt.
2. **Hostname** phải match tập được duyệt theo cách biểu diễn chuẩn hóa thích hợp, không dùng `contains("example.test")` hoặc chỉ kiểm tra hậu tố chuỗi mơ hồ.
3. **Port** phải thuộc các cổng public được phép; cổng 443/80 mặc định cần xử lý rõ theo scheme, tránh tạo URL bất ngờ.
4. **Subdomain** chỉ được phép khi đã có chính sách wildcard và ownership/tenant mapping đáng tin.
5. **IDN/Unicode** cần được xử lý theo cách chuẩn hóa host nhất quán (ví dụ IDNA theo thư viện đáng tin), không tự viết regex thay DNS parser.
6. **IPv6 literal**, tên host có dấu chấm cuối và chữ hoa/chữ thường phải được policy xử lý có chủ đích.
7. **Header trùng lặp hoặc sai cú pháp** cần bị từ chối hoặc chuẩn hóa bởi HTTP parser/proxy nhất quán; không chấp nhận tình huống gateway và backend diễn giải authority khác nhau.

Một phép so sánh chuỗi có thể phù hợp cho **một hostname ASCII cố định ở edge**, nhưng để hỗ trợ nhiều hostname/port/IDN phải dùng **parser và policy** rõ ràng, kiểm thử ở đúng reverse proxy và framework. Không nên tự “normalize” tùy tiện rồi vô tình biến tên không tin cậy thành tên hợp lệ.

### 5.3. Tránh tin X-Forwarded-Host không có nguồn gốc

Một request từ browser có thể gửi `X-Forwarded-Host` như một header tùy ý. Nếu reverse proxy không xóa/ghi đè mà backend lại ưu tiên nó, một client có thể ảnh hưởng URL do backend tạo. Biện pháp bao gồm:

- chỉ nhận request vào backend từ proxy đã xác thực/được giới hạn mạng;
- tại edge, **loại bỏ những forwarded header client không được phép cung cấp**;
- tạo hoặc ghi đè header public host/proto theo metadata đã xác thực của ingress;
- giới hạn danh sách proxy tin cậy trong framework/gateway;
- kiểm tra không có một đường bypass không tuân chính sách;
- với URL bảo mật nhạy cảm, ưu tiên **public origin cấu hình cố định** thay vì suy từ request.

**Không cần luôn giữ nguyên Host của client.** Có kiến trúc proxy_set_header Host là host nội bộ để định tuyến backend; có kiến trúc giữ original Host cho multi-tenant. Dù cách nào, **quy tắc xác minh và nguồn tin cậy** phải nhất quán.

### 5.4. HTTP/2 :authority và sự không khớp giữa các tầng

Với HTTP/2, header `:authority` có thể được gateway chuyển thành `Host` trước khi tới backend HTTP/1.1. Nếu có nhiều giá trị authority/host không nhất quán, cần bảo đảm gateway **chọn một nguồn hợp lệ hoặc từ chối request**, thay vì có thể định tuyến theo một hostname nhưng ứng dụng tạo URL theo hostname khác.

Lỗi ở đây không nhất thiết là “Host header injection” ở tầng ứng dụng; có thể là **request routing ambiguity** hoặc cấu hình translation giữa giao thức. Không tự gửi các request malformed đến hạ tầng ngoài phạm vi; test trong lab có thể cấu hình gateway để kiểm tra policy và xem log.

## 6. Cấu hình ở edge: giảm phụ thuộc vào header do client tự đặt

### 6.1. Ví dụ minh họa với NGINX

Đoạn dưới đây là **một cấu hình ý tưởng cho lab**, chưa bao gồm chứng chỉ TLS, upstream, timeout, chính sách logging hoặc toàn bộ server blocks. Không copy nguyên vào production mà không có người vận hành kiểm tra:

```nginx
# Default virtual host: không phục vụ ứng dụng với tên host tùy ý.
server {
    listen 443 ssl default_server;
    server_name _;
    # ssl_certificate / ssl_certificate_key do lab cấu hình.
    return 421;
}

server {
    listen 443 ssl;
    server_name app.staging.example.test;
    # TLS và access-control settings do lab cấu hình.

    location / {
        proxy_pass http://app_backend;

        # Chỉ ghi các giá trị public đã được virtual host xác minh.
        proxy_set_header Host app.staging.example.test;
        proxy_set_header X-Forwarded-Host app.staging.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Không cho header Forwarded thô từ client tự động truyền tiếp.
        proxy_set_header Forwarded "";
    }
}
```

Trong thực tế, NGINX hoặc gateway có thể dùng các giá trị động từ **host đã được xác thực** thay vì pin một hostname; cần xử lý đúng nhiều domain/tenant và SNI. Các cấu hình khác như Apache, Envoy, Traefik, Kubernetes Ingress hoặc CDN có cơ chế tương đương nhưng cú pháp khác. Quan trọng là **giới hạn virtual host và xây lại forwarded headers theo trust policy**.

### 6.2. Không xem reverse proxy là bằng chứng duy nhất

Nếu một service được gọi trực tiếp từ network nội bộ, chỉ edge chặn host lạ có thể không đủ. Cần network policy, service-to-service authentication và app-level validation phù hợp. Tuy nhiên, đừng thêm một filter thủ công dựa trên header do Spring đã bị cấu hình chuyển đổi không đúng; hãy hiểu **thứ tự filter** và nguồn giá trị dùng cho decision.

### 6.3. HSTS, TLS và redirect về HTTPS

HSTS hướng dẫn browser sử dụng HTTPS cho các lần kết nối về sau theo policy, và TLS bảo vệ kênh vận chuyển. Chúng **không xác minh** một hostname client tự đặt và **không thay allowlist redirect**. Một redirect `Location: https://untrusted.example.test/...` vẫn cần được xem xét dù đích cũng dùng HTTPS.

Một ứng dụng tạo redirect HTTPS nên dùng **canonical origin đáng tin** hoặc cấu hình ingress, không dùng raw `Host` để ghép vào `https://...`. Với 307/308, nhớ rằng method/body có thể được giữ khi follow redirect.

## 7. Xử lý tham số next/returnUrl an toàn trong Spring

### 7.1. Mẫu thiếu kiểm soát

```java
@Controller
class ContinueController {
    @GetMapping("/continue")
    String next(@RequestParam String next) {
        // Không chấp nhận giá trị đầu vào thẳng vào đích redirect.
        return "redirect:" + next;
    }
}
```

Ngay cả khi frontend “chỉ truyền path nội bộ”, người gọi trực tiếp API vẫn có thể truyền giá trị khác. **Client-side validation không thay server-side policy.**

### 7.2. Cách đơn giản nhất: ánh xạ khóa được phép sang route cố định

Với một tập nhỏ đường dẫn nội bộ, thay vì chấp nhận URL bất kỳ, hãy dùng **định danh lựa chọn**:

```java
@Controller
class SafeContinueController {
    private static final Map<String, String> DESTINATIONS = Map.of(
        "dashboard", "/dashboard",
        "orders", "/orders",
        "profile", "/account/profile"
    );

    @GetMapping("/continue")
    String next(@RequestParam(defaultValue = "dashboard") String next) {
        String path = DESTINATIONS.getOrDefault(next, "/dashboard");
        return "redirect:" + path;
    }
}
```

Trong ví dụ, giá trị từ client **không được đưa trực tiếp vào Location**; nó chỉ chọn một key của bảng ánh xạ được viết trong code. Các đích đều là **root-relative paths**, tránh suy hostname từ request. Ví dụ cần thêm imports và routing/auth thực tế nếu dùng trong dự án, nhưng nguyên tắc mapping là đầy đủ.

Điều này không tự cấp quyền: nếu người dùng chọn `profile`, endpoint được chuyển tới vẫn phải **kiểm tra authentication/authorization**. Redirect key không phải token cấp quyền.

### 7.3. Khi bắt buộc chấp nhận URL/path động

Nếu sản phẩm có nhiều đích không thể dùng bảng cố định, cần một **policy parser** theo URL/URI chuẩn của framework:

1. Parse giá trị như một URI tham chiếu, không dùng kiểm tra chuỗi sơ sài.
2. Quy định rõ chỉ cho **root-relative path** hay cho một số absolute origins cụ thể.
3. Từ chối **scheme khác** như `javascript:`, `data:` hoặc URI không thuộc loại URL điều hướng được phép.
4. Xử lý dạng **network-path reference** bắt đầu bằng `//`: trình duyệt có thể hiểu là đổi host.
5. Xử lý backslash, ký tự điều khiển, percent-encoding, Unicode, dấu chấm, path normalization và các biến thể parser khác theo chính sách.
6. Nếu cho absolute URL, so **scheme + normalized host + effective port** với allowlist chuẩn, không dùng `contains`/`endsWith` tùy tiện.
7. Không tự động truyền nguyên query/fragment có token hoặc dữ liệu cá nhân đến host khác.
8. Thực hiện **kiểm tra cuối cùng tại nơi phát Location**, không chỉ trong JS trước khi gửi request.

Đừng đưa một đoạn regex tự viết vào production và khẳng định nó chống mọi biến thể URL. Khi có redirect phức tạp/OAuth, ưu tiên thư viện/framework có kiểm soát rõ, test với danh sách trường hợp hợp lệ và không hợp lệ phù hợp parser thực tế.

### 7.4. Redirect sau đăng nhập và dữ liệu next

Luồng auth có thể có `next=/orders` hoặc saved request do framework giữ. Cần phân biệt giá trị lưu bởi **session/framework** với URL client gửi có thể thay đổi; tránh khiến người dùng đăng nhập thành công rồi bị đưa đến host ngoài allowlist hoặc làm lộ tham số chứa token.

Một `next` không hợp lệ có thể được thay bằng trang mặc định, hoặc ứng dụng trả lỗi 400 theo policy. Không bắt buộc tất cả hệ thống phải chọn một status; cần bảo đảm **không thực hiện redirect ngoài chính sách** và bảo toàn trải nghiệm hợp lệ.

## 8. URL tuyệt đối: ưu tiên canonical public origin được quản lý

### 8.1. Vì sao không nên xây URL bằng request Host

Các mẫu như sau cần rà soát:

```java
String host = request.getHeader("Host");
String forwarded = request.getHeader("X-Forwarded-Host");
String requestHost = request.getServerName();

String url = "https://" + host + "/account/verify?token=" + token;
```

Không phải mọi lần đọc `getServerName()` đều nguy hiểm: nó có thể dùng để đo đạc hoặc phục vụ virtual hosting đã được kiểm soát. Nguy cơ là khi giá trị từ request **chưa được xác minh nguồn/trust** trở thành **authority của absolute URL, email, redirect, tenant mapping hoặc security decision**.

### 8.2. Ví dụ dùng origin từ cấu hình triển khai Spring

Một cách tiếp cận cho ứng dụng một public host là cấu hình:

```yaml
# application.yml ví dụ dành riêng cho staging/lab.
app:
  public-origin: https://app.staging.example.test
```

Và tạo liên kết từ origin này:

```java
@Component
class PublicUrlFactory {
    private final URI publicOrigin;

    PublicUrlFactory(@Value("${app.public-origin}") URI publicOrigin) {
        this.publicOrigin = publicOrigin;
    }

    String emailConfirmationUrl(String opaqueOneTimeToken) {
        return UriComponentsBuilder.fromUri(publicOrigin)
            .path("/account/confirm")
            .queryParam("token", opaqueOneTimeToken)
            .build()
            .encode()
            .toUriString();
    }
}
```

**Điều kiện triển khai:** cấu hình public origin phải được owner cấp/kiểm tra khi deploy, theo allowlist domain và scheme của môi trường; không đọc lại từ request Host. Các import, bean và cấu hình email/token trong ví dụ được lược bớt. Token xác nhận phải có vòng đời phù hợp, không log nguyên URL và không dùng token thật trong tài liệu.

Với hệ thống **đa tenant/custom domain**, một origin cố định không đủ. Khi đó cần **registry các domain đã xác minh và ràng tenant**, chỉ chọn origin từ registry theo tenant đã được xác thực, không suy trực tiếp từ giá trị Host tùy ý.

### 8.3. Link xác nhận, reset và các hệ thống xác thực ngoài

Những URL chứa code/token (activation, password reset, magic link, OAuth callback) cần thêm:

- token ngẫu nhiên đủ mạnh, scope đúng chức năng, hết hạn và một lần sử dụng khi thích hợp;
- origin/path được server quản lý, không chấp nhận host từ client chưa xác minh;
- không đưa token vào log/analytics, HAR hoặc ticket công khai;
- header `Referrer-Policy` và thiết kế trang không tải tài nguyên bên ngoài không cần thiết để hạn chế tiết lộ URL/token;
- registry exact redirect URI đối với OAuth/OIDC, bảo vệ `state`/PKCE theo vai trò luồng;
- kiểm tra chính sách cookie/HTTPS và sự tương thích khi đi qua SSO.

**Open redirect trên một callback không tự chứng minh chiếm đoạt token OAuth**: còn phụ thuộc đăng ký redirect URI, kiểm tra state, PKCE, origin và cách authorization server xử lý. Tuy nhiên, chỗ chuyển hướng không đúng policy cần được sửa và test độc lập.

### 8.4. Không tin một cấu hình “có chữ trusted”

Trong Spring Boot, việc dùng xử lý forwarded headers có thể được điều khiển bởi cấu hình như `server.forward-headers-strategy` với lựa chọn tương thích framework/native hoặc none theo phiên bản. **Bật xử lý forwarded headers chỉ nên thực hiện sau khi ingress đã đảm bảo nguồn header đáng tin**; bản thân cờ cấu hình không biến header từ Internet thành dữ liệu an toàn.

Khi review, kiểm tra thứ tự filter, policy proxy, host/port hiệu lực tại URL builder và đường bypass. Nếu chuyển từ môi trường localhost sang staging qua ingress mới, phải test lại các redirect và callback vì giá trị scheme/host có thể đổi.

## 9. Thiết kế ma trận kiểm thử Host và redirect có đối chứng

### 9.1. Khởi tạo một hệ thống lab có thể xác minh

Giả sử ứng dụng được triển khai tại `https://app.staging.example.test` qua một ingress đã được phê duyệt. Có hai origin **đều thuộc môi trường lab**: `app.staging.example.test` là canonical origin; `untrusted.example.test` chỉ là một chuỗi test, **không được hệ thống cho phép dùng làm redirect hoặc liên kết chính thức**.

Chuẩn bị:

- build/commit và policy host của staging;
- endpoint đọc `GET /continue?next=...` để kiểm tra redirect;
- endpoint test tạo **liên kết xác nhận giả** mà không gửi email ra ngoài;
- canary `GET /api/me` nếu một route cần phiên, cùng tài khoản giả;
- tracing/log có quyền để xác định request có qua gateway hay bị từ chối ở edge;
- hành vi kỳ vọng cho unknown Host, `X-Forwarded-Host`, scheme và path, do owner xác nhận.

**Không mặc định mọi ứng dụng phải trả cùng một status** cho Host lạ. Edge có thể trả 400, 404, 421 hoặc một phản hồi từ chối khác theo hợp đồng. Điều bắt buộc là **không route vào sai tenant/handler hoặc sinh link/redirect đến đích chưa tin cậy**.

### 9.2. Test matrix đề xuất

| ID | Input/điều kiện | Kết quả mong đợi theo policy | Bằng chứng |
| --- | --- | --- | --- |
| `H01` | Host canonical, request đọc hợp lệ | App trả response đúng schema | Host, method, status, build |
| `H02` | Host lạ, cùng URL path, trong lab | Bị từ chối hoặc không phục vụ app | Status, gateway decision và response type |
| `H03` | Host canonical + `X-Forwarded-Host` lạ từ client | Header client bị bỏ qua/sanitize; không ảnh hưởng URL chính thức | Location/link còn canonical; proxy log |
| `H04` | Host canonical + `Forwarded: host=...` lạ từ client | Không thể ghi đè public authority | Response canonical, trust-chain evidence |
| `H05` | Scheme/cổng ngoài policy trong test được phép | Từ chối hoặc canonicalize đúng | Scheme, port, Location |
| `R01` | `next=dashboard` | Redirect tới path nội bộ đã map | 3xx + Location dự kiến |
| `R02` | `next` là một absolute URL ngoài allowlist | Không chuyển ra ngoài, dùng fallback/400 | 3xx/400 và Location/absence |
| `R03` | `next` bắt đầu `//` hoặc có biểu diễn URI bất thường | Không chấp nhận làm external target | Location và URI parser outcome |
| `R04` | `next` sai tên lựa chọn/empty | Fallback hoặc báo input không hợp lệ | Chức năng vẫn ổn |
| `E01` | Link email lab với Host canonical | Origin của link chính xác | URL đã thay token bằng marker |
| `E02` | Link email lab với header forwarded lạ | Link **không** lấy host do client gửi | Origin không đổi; không phát email thật |
| `S01` | Callback SSO được đăng ký | Chuyển tới đúng URI được phép và kiểm tra state | Registry, log test không lộ code |
| `S02` | Redirect URI không được đăng ký | Bị từ chối theo policy | Không phát redirect chứa mã nhạy cảm |
| `M01` | Multi-tenant host đã được xác minh | Map đúng tenant test | Identity/tenant canary và fixture |
| `M02` | Host không thuộc tenant registry | Không làm lộ tenant A/B | Không có dữ liệu ngoài quyền |

Các mã trong bảng là **tên ca thử minh họa**. Tùy kiến trúc, một tổ chức có thể không có SSO hoặc multi-tenant; khi đó ghi **not applicable kèm lý do**, không thực hiện request tới dịch vụ ngoài phạm vi.

### 9.3. Positive/negative controls và độ tin cậy

Một **positive control** cho redirect xác minh `next=orders` dẫn tới đúng `/orders`. Một **negative control** giữ nguyên mọi điều kiện nhưng đổi `next` sang đích không được phép; nếu server trả fallback, đây là bằng chứng chính sách ở endpoint đã kiểm thử.

Với Host, positive control dùng canonical host tạo response chuẩn; negative control dùng host/header lạ **trong cùng lab**, xác minh request bị từ chối hoặc không làm thay đổi origin của link. Nếu cả hai đều trả login 200, **chưa biết** app có xử lý đúng Host hay chỉ dừng ở authentication.

Nên tách:

1. Request **đến được edge** hay bị TLS/DNS/SNI chặn?
2. Request có **đến backend** và được dùng để sinh link/Location không?
3. Backend có dùng **request Host hay canonical origin**?
4. Link có **tới người nhận thật** không? Trong lab chỉ test bằng mailbox giả/sink được duyệt.
5. Có cơ chế session/authorization canary để không nhầm bị từ chối do login?

## 10. Thử với cURL: xem Host, forwarded headers và Location

Các lệnh chỉ minh họa trên endpoint staging được cấp quyền, theo phương thức **GET ít tác động**. Không chạy chúng vào production, không dùng email/token thật và không chép nguyên session/cookie vào command line hoặc log.

### 10.1. Xem redirect gốc mà không tự follow

```bash
curl --silent --show-error \
  --output /dev/null \
  --dump-header - \
  --max-redirs 0 \
  'https://app.staging.example.test/continue?next=orders'
```

Kết quả giả định:

```http
HTTP/1.1 302 Found
Location: /orders
Cache-Control: no-store
```

`curl` mặc định không theo chuyển hướng nếu không dùng `--location`. Cờ `--max-redirs 0` thể hiện chủ ý giới hạn; nó không tự bật follow redirects. Trong output thật có thể có nhiều header khác; khi đưa vào báo cáo phải lọc `Set-Cookie` và các giá trị nhạy cảm.

### 10.2. Kiểm tra đích tuyệt đối không được phép

```bash
curl --silent --show-error \
  --output /dev/null \
  --dump-header - \
  --max-redirs 0 \
  --get \
  --data-urlencode 'next=https://untrusted.example.test/check' \
  'https://app.staging.example.test/continue'
```

Với controller ánh xạ key ở mục 7, ứng dụng sẽ chọn **fallback `/dashboard`** cho key không hợp lệ. Một triển khai khác có thể trả HTTP 400; điều quan trọng là không trả `Location: https://untrusted.example.test/...` như một đích tự do.

Ví dụ này chỉ dùng **chuỗi hostname không thuộc allowlist** để xác minh output; không theo redirect đến host ấy, không tạo một chuỗi tấn công hay gửi token.

### 10.3. Gửi Host khác canonical trong lab

```bash
curl --silent --show-error --http1.1 \
  --output /dev/null \
  --write-out 'http_status=%{http_code}\n' \
  --header 'Host: untrusted.example.test' \
  'https://app.staging.example.test/health/ready'
```

Với URL HTTPS nêu trên, **TLS SNI và việc kết nối** vẫn có thể sử dụng hostname trong URL, trong khi HTTP/1.1 `Host` bị thay bằng giá trị test. Một số CDN/ingress sẽ từ chối request vì không khớp SNI/Host; một số có cơ chế routing khác. Kết quả bị từ chối ở edge **không chứng minh** backend có Host allowlist nếu backend còn đường truy cập khác.

Nếu môi trường thử nghiệm không cho gửi Host tùy chọn, **không thử bỏ qua rào chắn TLS/gateway**; dùng review cấu hình và integration test trong lab do owner kiểm soát.

### 10.4. Kiểm tra X-Forwarded-Host từ client có bị tin nhầm?

```bash
curl --silent --show-error --http1.1 \
  --output /dev/null \
  --dump-header - \
  --header 'X-Forwarded-Host: untrusted.example.test' \
  'https://app.staging.example.test/continue?next=orders'
```

Ứng dụng một public host được cấu hình an toàn sẽ không đổi `Location` chỉ vì client tự gửi forwarded host. Với phản hồi **tương đối**, quan sát `Location: /orders` chỉ chứng minh route này không dùng host khi sinh Location; còn cần **test URL tuyệt đối** tại điểm sử dụng thực tế (email giả/callback/canonical link).

Ngoài `X-Forwarded-Host`, một hệ thống có thể dùng header `Forwarded` chuẩn hóa; chỉ kiểm tra đúng header và trust policy mà thực tế hạ tầng sử dụng. Không kết luận “mọi forwarded header an toàn” sau khi test một biến thể.

### 10.5. Đừng chỉ đọc HTTP status

| HTTP result | Khả năng khác nhau | Bước đối chứng |
| --- | --- | --- |
| 200 HTML | Trang login/fallback hoặc nội dung thật | Final URL, Content-Type, route marker |
| 301/302/303 | Canonical redirect, login hoặc open redirect | Đọc Location, origin và chính sách |
| 307/308 | Giữ method/body khi follow | Chú ý đích, không follow tự động với request nhạy cảm |
| 400/404/421 | Có thể bị edge reject, parser reject hoặc route không tồn tại | So với canonical positive control, gateway/backend log |
| 401/403 | Auth hoặc authorization/WAF/Host policy | Kiểm tra identity và tầng từ chối |
| 5xx | Lỗi app/gateway, không tự là vulnerability | Baseline, health, trace và giới hạn scan |

Kết quả **“Host lạ trả 404”** có thể là cấu hình an toàn hoặc đơn giản là tài nguyên không tồn tại. Cần test cùng endpoint tồn tại với canonical Host và đọc routing evidence trước khi xác nhận.

## 11. Ví dụ kiểm thử hồi quy bằng MockMvc và Playwright

### 11.1. Spring MockMvc: controller dùng key allowlist

Giả sử ứng dụng dùng `SafeContinueController` ở mục 7, các ca test nên kiểm tra `Location`. Ví dụ với Spring Boot test context:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SafeContinueContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void knownKeyRedirectsToInternalRoute() throws Exception {
        mvc.perform(get("/continue").param("next", "orders"))
           .andExpect(status().is3xxRedirection())
           .andExpect(header().string("Location", "/orders"));
    }

    @Test
    void externalTargetIsNotUsedAsLocation() throws Exception {
        mvc.perform(get("/continue")
                .param("next", "https://untrusted.example.test/check"))
           .andExpect(status().is3xxRedirection())
           .andExpect(header().string("Location", "/dashboard"));
    }

    @Test
    void unknownKeyUsesSafeFallback() throws Exception {
        mvc.perform(get("/continue").param("next", "unexpected"))
           .andExpect(header().string("Location", "/dashboard"));
    }
}
```

**Giới hạn:** imports được lược bớt; test giả định controller và route không yêu cầu auth hoặc test đã thiết lập auth đúng. Nếu Spring Security redirect guest tới `/login` trước controller, test không kiểm chứng policy của `next`. Hãy tạo user/session fixture và dùng `spring-security-test` theo cấu hình thực để đưa request tới đúng handler.

Test MockMvc **không thay** test ingress: header Host ngoài scope có thể bị NGINX chặn trước khi tới Spring; cần kiểm tra cả edge và app tùy kiến trúc.

### 11.2. Playwright API test: kiểm tra Location mà không follow

Ví dụ frontend/browser test chạy trên staging:

```typescript
import { test, expect } from '@playwright/test';

test('approved redirect stays internal', async ({ request }) => {
  const r = await request.get('/continue?next=orders', {
    maxRedirects: 0,
  });
  expect([301, 302, 303, 307, 308]).toContain(r.status());
  expect(r.headers()['location']).toBe('/orders');
});

test('unapproved external redirect is rejected or falls back', async ({ request }) => {
  const r = await request.get('/continue', {
    params: { next: 'https://untrusted.example.test/check' },
    maxRedirects: 0,
  });
  const location = r.headers()['location'] ?? '';
  expect(location).not.toContain('untrusted.example.test');
  // Với controller allowlist trong bài, chính sách cụ thể là fallback:
  expect(r.status()).toBe(302);
  expect(location).toBe('/dashboard');
});
```

**Tiền điều kiện:** cần `baseURL`, build và contract đúng; nếu route có security, phải chuẩn bị auth context. `maxRedirects: 0` giúp test kiểm tra phản hồi 3xx **ban đầu**, không vô tình truy cập đích ngoài. Để tin cậy hơn, có thể assert toàn bộ giá trị `Location` và parse/kiểm tra scheme/authority theo policy, không chỉ `not.toContain`.

### 11.3. Test Host tại tầng ingress không phải MockMvc thuần

Một test edge đúng nghĩa phải gửi request **qua ingress được cho phép**, xác minh:

1. canonical Host nhận response bình thường;
2. Host khác allowlist bị chặn hoặc không phục vụ app theo policy;
3. client-supplied `X-Forwarded-Host`/`Forwarded` không làm đổi absolute URL;
4. request trong backend log có host/proto đáng tin sau xử lý proxy;
5. không có đường truy cập app qua host/backend bypass thuộc cùng scope mà không áp policy.

Không nên giả lập ingress bằng một MockMvc test rồi báo đã kiểm tra toàn bộ TLS/SNI/gateway. MockMvc có giá trị cho **logic ứng dụng**, test HTTP từ bên ngoài có giá trị cho **chain thực tế**.

### 11.4. Đảm bảo không lộ token khi thử liên kết email

Thay vì kích hoạt luồng reset thật, tạo một **fake mail sink** trong lab lưu liên kết với token đã được thay bằng marker hoặc cung cấp khả năng assert origin trước khi ghi email. Test gửi request với Host/forwarded host lạ, assert:

```text
Link origin == https://app.staging.example.test
Link path   == /account/confirm
Destination host != untrusted.example.test
No real email sent
No token included in public logs/reports
```

Một test chỉ nhìn HTTP response của endpoint “send email” có thể **không thấy URL được gửi**, nên cần canary ở đúng **URL builder/mailer sandbox**. Không lấy token reset thật để đưa vào ticket hoặc công cụ chụp màn hình công khai.

## 12. ZAP: phát hiện và xác minh hành vi redirect/Host trên môi trường đã duyệt

### 12.1. Tập trung đúng mục đích của DAST

OWASP ZAP có thể quan sát request/response thông qua proxy, theo dõi 3xx, xem `Location`, các header được gửi và kết quả browser/API journeys. Một số quy tắc/tiện ích tùy phiên bản có thể tạo alert liên quan **redirect chưa xác minh hoặc hostname chưa tin cậy**.

**Không giả định ZAP có alert là đã khai thác thành công**, và cũng không dùng “0 alerts” làm bằng chứng mọi đường Host/redirect đều an toàn. Độ bao phủ phụ thuộc request đã gửi, đúng context/session, có đi qua đúng gateway và có kiểm tra **URL builder** liên quan hay không.

### 12.2. Quy trình ZAP thực hành

1. **Xác nhận scope** host, port, origin và path được phép; loại SSO/IdP, email service thật và host ngoài lab.
2. **Chuẩn bị tài khoản/fixture** cho các route cần auth; chạy canary xác minh identity.
3. **Cho browser hoặc API runner đi qua ZAP proxy**, xác nhận request đến đúng ingress trong ZAP History.
4. **Ghi positive controls** cho Host canonical, redirect key hợp lệ và mail sandbox test.
5. **Ghi negative controls** với hostname/redirect target không nằm trong allowlist, chỉ trong lab đã được phép.
6. **Đọc response ban đầu**, đặc biệt `Location`, Content-Type, response cache headers và dấu redirect tới login.
7. **Đối chiếu edge/app logs** để xác định tầng nào từ chối hoặc sinh absolute URL.
8. Chỉ chạy **active scanner** với profile, target và rate/concurrency/time được phê duyệt; tránh gửi request đổi trạng thái ngoài kế hoạch.
9. **Postflight** kiểm tra sức khỏe, dữ liệu test, mail sandbox, session và cleanup; bảo vệ artifact HAR/ZAP session có thể chứa cookie.

Một GET `/continue` trong Sites tree chỉ cho biết URL đã được quan sát; nó **không xác minh tất cả các giá trị `next`**. Một request với Host lạ bị CDN chặn **không xác minh** app URL builder nếu app vẫn có đường bypass.

### 12.3. Đọc ZAP History và evidence

| Trường | Vì sao cần? |
| --- | --- |
| Build/commit và approved host | Biết đang kiểm tra đúng artifact/môi trường |
| Raw request URI + method | Xác định route/parameter và có side effect không |
| `Host` và scheme ở ingress | Biết authority mà client yêu cầu |
| `Forwarded`/`X-Forwarded-*` | Xác định giá trị test và cách proxy xử lý |
| TLS/SNI/gateway decision nếu được phép | Phân biệt edge reject với app reject |
| Status và `Location` | Đích redirect chính xác, không chỉ 302/200 |
| Content-Type và final URL | Đừng nhầm login page với trang nội bộ |
| Auth canary/role | Chứng minh route xử lý dưới đúng session |
| URL builder/mail sandbox evidence | Chứng minh host có/không ảnh hưởng absolute URL |
| Cache behavior/evidence | Cần trước khi gọi cache poisoning |
| Confidence và scope | Phân biệt đã xác minh và chưa kiểm tra |

Không lưu raw `Cookie`/`Authorization`/CSRF token trong report công khai. HAR/session cần quyền truy cập, redaction và thời hạn lưu phù hợp.

### 12.4. Khi nào scan thiếu điều kiện?

Ví dụ:

- scanner thử `?next=...` nhưng toàn bộ request bị chuyển đến login;
- chỉ thấy `GET /` mà không hề đi qua route sinh email/link;
- chỉ gửi header Host lạ tới ingress nhưng không biết edge có block hay không;
- header `X-Forwarded-Host` bị CDN xóa trước backend, nhưng một service khác lại nhận thẳng header client trong mạng nội bộ;
- không có session đúng role để tới endpoint redirect sau login;
- 429 hoặc WAF block khiến mọi response giống nhau;
- ZAP theo redirect tự động và chỉ báo HTTP 200 ở trang đích, mất dấu `Location` ban đầu.

Những trường hợp này nên được ghi **COVERAGE_INCOMPLETE** hoặc **PRECHECK_FAILED**, không phải “chứng minh an toàn”.

### 12.5. Tách open redirect khỏi việc kiểm thử an toàn browser

Một scanner HTTP có thể gửi header `Host` khác canonical theo cú pháp, nhưng browser thực còn chịu **DNS, TLS SNI, HTTP/2 authority, cookie domain, CSP, CORS và chính sách browser**. Kết luận về rủi ro user-click/phishing hoặc phiên phải dựa trên **thực tế của đường browser** và cơ chế ứng dụng, không tự mô tả một response cURL là “đã chiếm phiên”.

## 13. Semgrep và CodeQL: theo dấu source đến sink

### 13.1. Những source và sink đáng rà

**Source từ client** có thể gồm:

- `@RequestParam("next")`, `returnUrl`, `redirect_uri`, `callback`;
- `HttpServletRequest.getHeader("Host")`, `getHeader("X-Forwarded-Host")` hoặc `getServerName()` nếu chưa xác minh nguồn;
- `Forwarded` và những header proxy tương tự khi app cho phép client trực tiếp ghi;
- các trường body/query được dùng để chọn custom domain.

**Sink cần xem**:

- `response.sendRedirect(...)`;
- `return "redirect:" + target` trong Spring MVC;
- thao tác xây `Location` bằng header;
- lời gọi tạo absolute URL cho email reset/confirm, link share, callback;
- logic chọn tenant/policy security dựa trên hostname;
- cache key/response liên quan dữ liệu authority.

**Barrier/validation** có thể là ánh xạ key sang path, allowlist scheme/host/port, canonical origin từ cấu hình, registry custom domain được xác minh, trusted-proxy policy hoặc phương thức URI builder không đưa dữ liệu chưa tin cậy vào authority.

### 13.2. Semgrep rule minh họa: tìm chỗ đọc Host

Ví dụ **rule dùng để ưu tiên review**, không tự chứng minh lỗ hổng:

```yaml
rules:
  - id: review.java-request-host-usage
    languages: [java]
    severity: WARNING
    message: >
      Rà soát dữ liệu Host/Forwarded từ request:
      có dùng để tạo absolute URL, redirect, cache hoặc chọn tenant không?
    pattern-either:
      - pattern: $REQ.getHeader("Host")
      - pattern: $REQ.getHeader("X-Forwarded-Host")
      - pattern: $REQ.getServerName()
```

Rule này có thể báo cả code hợp lệ, ví dụ chỉ dùng giá trị để logging đã che dữ liệu hoặc so với allowlist. Nó cũng có thể **bỏ sót** wrapper, method khác, header viết hoa/thường, header qua gateway configuration hoặc các framework JavaScript/Go khác.

Tác giả rule cần kiểm thử với đúng Semgrep version/parser và bổ sung pattern phù hợp codebase, không gán severity “critical” cho mọi lần đọc Host.

### 13.3. Semgrep rule minh họa: phát hiện redirect phụ thuộc biến

```yaml
rules:
  - id: review.java-dynamic-redirect
    languages: [java]
    severity: WARNING
    message: >
      Kiểm tra giá trị redirect có đến từ request chưa được
      kiểm soát bằng destination policy hay không.
    pattern-either:
      - pattern: return "redirect:" + $TARGET;
      - pattern: $RESP.sendRedirect($TARGET);
```

Rule chỉ nhận diện **cấu trúc đáng rà**, không thấy hết việc `$TARGET` đã được validate ở helper hay ánh xạ cố định trước đó. Khi triage, lần theo **luồng input → kiểm tra policy → sink**, không quyết định bằng một dòng code riêng lẻ.

### 13.4. CodeQL: xem taint/data flow theo ngữ cảnh

Với ngôn ngữ và query pack phù hợp, CodeQL có thể hỗ trợ tìm đường từ HTTP request/input đến các hàm redirect/URL builder, tùy framework model và query đã bật. Khi có finding:

1. Đọc query/rule ID, source, sink, call chain và đường đi qua helper.
2. Kiểm tra source là **người dùng có thể điều khiển** hay thực tế đến từ trusted config.
3. Xác minh barrier: allowlist exact origins, mapper key-to-path, trusted proxy sanitization.
4. Kiểm tra sink có thực sự tạo `Location` hoặc URL chứa hostname không.
5. Đối chiếu runtime: version deployed, host được phép, response/URL builder evidence.
6. Ghi các phần tool không phân tích được: proxy config, dynamic routing, library wrapper, URL parser behavior.

Không nên giả định CodeQL sẽ tự phân tích cấu hình NGINX hay chuỗi reverse proxy từ artifact Java. Nếu source của host đã được sanitize **ngoài repository**, cần bằng chứng từ cấu hình/contract vận hành và test, không chỉ một dòng ghi chú “trusted”.

### 13.5. Cùng một đoạn code có thể có hai mức rủi ro

Ví dụ `request.getServerName()` được dùng để in log **không tự** là Host header poisoning, dù có thể cần che dữ liệu log và bảo đảm không có log injection. Cùng giá trị đó nếu được đưa vào email reset như **origin của liên kết có token** đáng kiểm tra hơn.

Do đó triage theo **sink và impact**, không chỉ theo source. Một rule bắn nhiều cảnh báo về Host thường cần nhóm theo **nơi tạo URL tuyệt đối hoặc quyết định bảo mật** và xếp mức ưu tiên dựa trên phạm vi tiếp cận.

## 14. Những tình huống biên dễ bị hiểu sai khi kiểm tra URI/Host

### 14.1. Network-path reference không phải root-relative path thông thường

Một giá trị như `/orders` thường chỉ path trên cùng origin. Nhưng `//untrusted.example.test/path` là **network-path reference**, browser có thể diễn giải nó thành URL dùng scheme hiện hành với **host khác**. Chính vì vậy “chuỗi bắt đầu bằng `/`” chưa phải đủ để xác nhận redirect nội bộ.

Tương tự, các parser/proxy có thể xử lý khác nhau với **backslash, nhiều dấu gạch, phần trăm mã hóa, dấu chấm và fragment**. Cần test theo URL parser thực sự dùng ở **nơi tạo Location và nơi browser điều hướng**, không viết một regex rồi suy nó an toàn ở mọi lớp.

### 14.2. URL có userinfo và kiểm tra hostname bằng contains

Một URL có cú pháp userinfo trước ký hiệu `@` có thể khiến người rà soát hoặc một hàm kiểm tra chuỗi hiểu nhầm phần đầu là hostname. Ví dụ minh họa một chuỗi **không được đưa vào Location**:

```text
https://app.staging.example.test@untrusted.example.test/path
```

Đối với URL parser phù hợp, host thực của chuỗi trên khác với phần xuất hiện trước `@`. Vì thế không dùng `url.startsWith("https://app.staging.example.test")` để chứng minh **origin cuối được phép**. Hãy parse URI, tách scheme/host/port rồi đối chiếu allowlist chuẩn hóa.

Đây là **ví dụ giải thích lỗi so sánh chuỗi**, không phải khuyến nghị đưa URL đó vào email/reset link thật.

### 14.3. Hostname tương tự hoặc tên miền con chưa được sở hữu

Kiểm tra `host.endsWith("example.test")` có thể match một chuỗi không thuộc miền mong muốn nếu không xét ranh giới dấu chấm, còn cho phép mọi `*.example.test` cũng có thể bao gồm subdomain **không được ứng dụng quản lý hoặc không đáng tin**. Một cấu hình wildcard chỉ phù hợp khi tổ chức có quy trình kiểm soát **subdomain lifecycle, ownership, chứng chỉ và tenant mapping**.

Không sử dụng danh sách domain theo suy đoán từ tên trong URL. Với custom domain, registry cần bằng chứng đã xác minh quyền quản lý và ngày hết hiệu lực; một domain cũ không còn thuộc khách hàng vẫn có thể tồn tại trong cache cấu hình nếu không có quy trình revoke.

**Lưu ý về cookie và trình duyệt:** header `Origin` biểu diễn nguồn theo scheme/host/port; cookie `SameSite` dùng khái niệm site, không đồng nhất với origin và cũng không phải allowlist `Host` của server. Hai subdomain có thể khác origin nhưng cùng site trong chính sách cookie. Vì vậy `SameSite=Lax` hoặc `SameSite=Strict` có thể giảm một số request mang cookie ngoài ý muốn nhưng **không xác minh** client-supplied `Host`, không ngăn absolute URL bị xây sai và không thay tenant authorization. Phải kiểm tra từng ranh giới tin cậy một cách độc lập.

### 14.4. Chữ hoa, dấu chấm cuối, IDN và port

Theo ngữ cảnh, DNS hostname không phân biệt chữ hoa/chữ thường; có thể có dạng dấu chấm cuối và tên miền quốc tế hóa dùng IDNA. Default port khác nhau theo scheme, còn IPv6 literal có dấu ngoặc vuông trong authority. Một allowlist cần thống nhất **dạng canonical để so sánh**, nhưng không được tự thêm/xóa ký tự tùy tiện làm thay đổi hostname được chấp nhận.

Tốt hơn là dùng **parser thư viện/framework đáng tin** và chính sách config có đơn vị kiểm thử. Nếu một deployment chỉ dùng đúng một hostname ASCII và cổng chuẩn, vẫn cần kiểm tra **những biểu diễn ngoài dự kiến phải bị từ chối**, không auto-allow mọi cách viết gần giống.

### 14.5. Header trùng lặp và khác biệt HTTP/1.1–HTTP/2

Một số lỗi an toàn xuất hiện khi gateway và backend diễn giải authority **không giống nhau**, đặc biệt với header trùng lặp hoặc request không hợp lệ. Các server/proxy hiện đại thường có cơ chế từ chối request không chuẩn; test phải xác minh đúng phiên bản và cấu hình.

Không nên gửi hàng loạt request malformed vào hệ thống đang vận hành. Với lab, một test tích hợp có thể xác định **HTTP parser của gateway từ chối trường hợp bất thường và không truyền một giá trị khác vào backend**. Đừng tự kết luận “HTTP request smuggling” từ một phản hồi khác thường của Host khi chưa có bằng chứng cấu trúc, ranh giới parse và tác động.

### 14.6. Redirect và các giá trị có token trong query

Nếu một redirect sau xác thực mang token, code hoặc dữ liệu nhạy cảm trong query, việc chuyển tới origin không đúng có thể gây hậu quả nghiêm trọng hơn việc điều hướng người dùng. Nhưng ngay cả redirect tới **origin hợp lệ** cũng cần kiểm soát:

- có thể dùng `state`/PKCE với OAuth/OIDC và registry `redirect_uri` chính xác;
- không tiết lộ URL có token qua log, analytics, referer hoặc iframe ngoài cần thiết;
- không sử dụng redirect cho phép mọi hostname có cùng một chuỗi con;
- phân biệt **query mà server được phép tự thêm** với query từ người dùng cần validate;
- theo dõi token validity, expiry và one-time use trong lab bằng token giả.

Không suy một OAuth exploit chỉ từ open redirect chung. Phải kiểm tra có **đường kết nối thực tế** giữa endpoint, callback, token và các kiểm soát của authorization server hay không.

### 14.7. Caches, canonical URL và cache keys

Một phản hồi có thể chứa link đúng hostname nhưng bị cache sai theo tenant/user, hoặc link bị ảnh hưởng Host từ request rồi cache cho người khác. Cần kiểm tra cache policy riêng: response status, `Cache-Control`, key/vary, CDN behavior, khả năng chia sẻ nội dung và cơ chế purge.

Với phản hồi chứa dữ liệu riêng tư hoặc token, **không test khả năng cache leak trên production**. Thực hiện trên staging với hai tài khoản/tenant giả và cache sandbox; sau test xác minh không còn phản hồi bị nhiễm dữ liệu.

## 15. Triage: false positive, false negative hay thiếu độ bao phủ?

### 15.1. Bảng phân loại theo bằng chứng

| Quan sát | Phân loại phù hợp | Vì sao? |
| --- | --- | --- |
| Semgrep thấy `getHeader("Host")` chỉ để so với exact allowlist rồi từ chối | **Có thể false positive** cho giả thuyết Host-derived redirect | Giá trị không đi tới URL sink chưa được validate |
| CodeQL chỉ ra input `next` nối thẳng vào `redirect:` và runtime trả Location ngoài policy | **Confirmed open redirect** trong scope đã kiểm tra | Có đường input→sink và bằng chứng runtime |
| Ứng dụng tạo email reset bằng `public-origin` đáng tin từ config, không dùng request Host | **Có thể bác bỏ Host poisoning tại URL builder này** | Origin không do client chọn, nếu deploy config đã được xác minh |
| ZAP gửi `X-Forwarded-Host` lạ, nhưng ingress trả 421 trước backend | **Edge policy observed** | Chưa kiểm chứng backend qua đường bypass nếu tồn tại |
| Scanner thử redirect nhưng mọi request trả trang login | **AUTH_FAILURE / COVERAGE_INCOMPLETE** | Không chạm logic redirect phía sau |
| Header Host lạ bị từ chối; test lại sai URL/path nên canonical request cũng 404 | **INVALID_BASELINE** | Không đủ đối chứng để kết luận |
| App trả `Location` ra ngoài nhưng là SSO origin đã đăng ký, với state/callback đúng | **Có thể hợp lệ** | Cần kiểm tra registry/policy, không auto gọi open redirect |
| Một GET trả link lạ nhưng chưa có cache evidence | **Potential Host-derived link issue, cache impact not established** | Không được khẳng định cache poisoning |
| ZAP 0 alerts trong khi test chỉ gọi `/health` | **NOT_TESTED** đối với reset/redirect | Route bảo mật chưa được thực thi |
| Host khác được map sang tenant B dù không thuộc registry và lộ dữ liệu A | **Security finding cần phân tích impact** | Có bằng chứng ranh giới tenant bị vi phạm trong lab |

### 15.2. False positive thường do không xét nguồn tin cậy

Một rule tĩnh có thể báo `sendRedirect(next)`, nhưng `next` chỉ nhận giá trị được chọn từ enum/map server-side; hoặc framework lưu `SavedRequest` sau login dưới policy đáng tin. Nếu xác minh các ràng buộc đó đúng trên **toàn đường** và không có cách tạo URL ngoài policy, kết luận false positive của **rule cụ thể** có cơ sở.

Ngược lại, tên helper `sanitizeRedirect()` hoặc chú thích “safe” không đủ. Phải xem helper phân tích URL ra sao, normalize đúng không, có cho scheme-relative/authority khác qua không, và có dữ liệu nào đi vòng qua helper.

### 15.3. False negative có thể do scanner không tới nơi sinh URL

Nguyên nhân:

- thiếu auth/session nên response luôn 302 về login trước handler;
- chỉ quét endpoint `/continue`, không đi qua builder email/reset;
- middleware tạo Location ở CDN/gateway nhưng DAST chỉ test Spring MockMvc;
- header forwarding đã bị một ingress sanitize nhưng backend có một đường gọi khác được phép;
- test không bao gồm phiên bản mobile/API cũ đang dùng redirect policy khác;
- chỉ dùng GET trong khi callback/POST mới sinh URL;
- scanner tự follow 3xx, mất dấu Location đầu;
- host/port/URL parser của tool khác browser thực;
- thiếu schema/fixture, mọi request bị 400/404.

Những trường hợp này là **nguy cơ false negative hoặc coverage gap**; chưa có cơ sở nói một điểm yếu cụ thể tồn tại chỉ vì scanner bỏ sót route.

### 15.4. Severity, confidence, exploitability và coverage là các trục khác nhau

Ví dụ, bạn có thể có **confidence cao rằng Host lạ làm thay đổi link mail sandbox** nhưng chưa biết liệu link reset chứa token thật, mail được gửi cho user thật, hoặc đường khai thác có thể xảy ra ở deployment production. Ghi:

```text
Confirmed: request-supplied host influenced lab email link origin
Evidence: sanitized mail sink assertion + build + request ID
Not established: production reachability, real-account impact, cache poisoning
Confidence: high for observed lab behavior
Severity: evaluate separately with owner and threat model
Coverage: tested one ingress and one URL builder
Action: use trusted public-origin and add regression tests
```

Không đặt severity “critical token theft” chỉ vì một link đổi hostname trong lab; cũng không đánh giá thấp một finding đã xác minh liên quan token nhạy cảm chỉ vì endpoint khó đoán. **Ảnh hưởng và độ chắc chắn của giả thuyết cần có bằng chứng riêng**.

### 15.5. Mẫu báo cáo finding

```text
Run ID / finding ID:
Approved target host/ingress/method/path:
Commit/build and framework/proxy versions:
Relevant input: next | Host | Forwarded | X-Forwarded-Host | other
Trust boundary: client -> edge -> backend -> Location / URL builder
Authentication role / test fixture:
Canonical origin and allowed redirect policy:

Positive control:
  Request baseline and response (redacted)
  Expected Location/link origin:

Negative control:
  Changed field (no secret values)
  Actual status, Location/URL origin:
  Edge/backend trace evidence:

Observed impact and policy mismatch:
SAST source -> barrier -> sink evidence:
DAST/ZAP History reference:
Unverified assumptions and untested paths:
Confidence, severity, owner and remediation:
Follow-up regression test and release gate:
Artifact sanitization, ACL and retention:
```

Mỗi báo cáo phải ghi được **điều đã quan sát** và **điều chỉ là giả thuyết**, không chép nguyên token từ URL email hoặc JWT/cookie của người dùng.

## 16. Tích hợp kiểm tra chuyển hướng và trusted Host vào CI/CD

### 16.1. Phân tách kiểm tra mã, cấu hình và hành vi

```mermaid
flowchart TD
    A[Pull request / commit] --> B[Semgrep / CodeQL trong source]
    A --> C[Review deployment config + redirect policy]
    B --> D[Rà source→barrier→sink]
    C --> E[Kiểm tra allowlist Host, proxy forwarding và canonical origin]
    E --> F[Deploy staging cô lập]
    F --> G[Preflight auth, health, host/route]
    G --> H{Baseline đạt?}
    H -->|Không| FAIL[NO-GO / analysis incomplete]
    H -->|Có| I[Integration tests: edge Host and URL builders]
    I --> J[Browser/API tests: redirect positive/negative]
    J --> K[ZAP scoped evidence / approved dynamic checks]
    K --> L[Postflight health + mail sandbox + cleanup]
    L --> M[Coverage, finding triage, report]
    D --> M
```

Các kiểm tra có vai trò khác nhau:

- **Semgrep/CodeQL:** xác định các nguồn input, sink redirect/URL và validation đáng ngờ.
- **Config review:** xác định virtual hosts, trust proxy chain, forwarded header sanitization, canonical public origin.
- **MockMvc/unit:** kiểm tra logic map key-to-path hoặc parsing ở ứng dụng.
- **Ingress integration:** xác minh Host/:authority và forwarded headers thực tế qua edge.
- **Browser/API/ZAP:** xác minh response 3xx/Location, phiên, mail sandbox và đường đi đã được quan sát.
- **Postflight:** xác nhận không còn tác dụng phụ, rò secret hoặc cache artifact không mong muốn.

Không nên chờ ZAP phát hiện lỗi mới áp dụng allowlist host: đó là **một kiểm soát cấu hình nền tảng**, phải được test trước cả active DAST.

### 16.2. Pseudocode workflow

Những script `./ci/...` chỉ là **đề xuất kiến trúc**, không phải file đã tồn tại hoặc pipeline chạy được nếu copy nguyên:

```yaml
steps:
  - name: SAST rules and code review inputs
    run: ./ci/scan-host-redirect-sources.sh
  - name: Verify approved hosts, origins and reverse-proxy policy
    run: ./ci/validate-public-origin-and-ingress.sh
  - name: Deploy isolated authorized staging
    run: ./ci/deploy-security-lab.sh
  - name: Seed test accounts and mail sink
    run: ./ci/seed-host-redirect-fixtures.sh
  - name: Run canonical host/auth/readiness preflight
    run: ./ci/test-host-preflight.sh
  - name: Test redirect and canonical URL builder positive/negative
    run: ./ci/test-redirect-policy.sh
  - name: Verify ingress ignores untrusted forwarded headers
    run: ./ci/test-ingress-host-policy.sh
  - name: Capture approved traffic and ZAP evidence
    run: ./ci/run-scoped-zap.sh
  - name: Check mail sandbox, health and sanitized report
    run: ./ci/test-host-postflight.sh
  - name: Cleanup test sessions and fixtures regardless of failure
    run: ./ci/cleanup-host-redirect-lab.sh
```

Trong CI thật, cleanup phải chạy theo cơ chế **finally/always-run**; đặt bước cuối không đủ nếu job trước thất bại. Không cho code từ pull request chưa tin cậy tự đặt public origin sang tên miền tùy ý hoặc khiến DAST gửi request ra ngoài allowlist.

### 16.3. Quality gate có nhiều trạng thái

| Tình huống | Kết luận CI/report |
| --- | --- |
| Host canonical không hoạt động, route positive control lỗi | **PRECHECK_FAILED**; chưa thử được policy |
| Unknown Host vẫn được backend phục vụ, trái policy | **HOST_POLICY_VIOLATION**, triage theo mức tác động |
| Client `X-Forwarded-Host` làm đổi link xác nhận giả | **UNTRUSTED_HOST_IN_URL**, cần review/fix |
| Redirect `next` ra đích ngoài allowlist | **OPEN_REDIRECT_FINDING** trong scope đã test |
| Redirect tới IdP đã đăng ký, state/callback đúng | **AUTHORIZED_REDIRECT**, không auto coi là lỗi |
| 302 cuối cùng về login do thiếu session | **AUTH_FAILURE/COVERAGE_INCOMPLETE** |
| 400/421 ở edge nhưng backend bypass chưa được đánh giá | **PARTIAL_VERIFICATION**, ghi giới hạn |
| SAST rule thấy `getServerName()` trong logging | **NEEDS_REVIEW** hoặc false positive khi có bằng chứng |
| ZAP 0 alerts nhưng chỉ quét public health/login | **NOT_TESTED** đối với link builder/reset |
| Tất cả test đạt trong scope | **NO MATCHING FINDINGS IN TESTED SCOPE**, không bảo đảm mọi deployment |

Một finding ở **URL email reset** có thể phải chặn release theo chính sách dù API công khai không có alert. Ngược lại, một test ngoại miền cố ý của SSO có thể là **hành vi hợp lệ**, không cần áp một quy tắc “cấm mọi absolute redirect”.

### 16.4. Không dùng production secrets để test

CI nên dùng:

- staging host đã allowlist và outbound network giới hạn;
- tài khoản test ít quyền, token ngắn hạn;
- mailbox/sink giả, không gửi email thật;
- URL xác nhận với token marker hoặc token chỉ có giá trị trong lab;
- test cleanup và kiểm tra cache/mail artifacts không còn sau run;
- report redacted, quyền xem hạn chế, thời hạn lưu thích hợp;
- scan rate/concurrency/stop conditions rõ ràng;
- policy review khi thêm custom domain/SSO origin mới.

Khi quét từ bên ngoài gateway, những forwarded headers nguy hiểm phải được xử lý **tại ingress**; không cho runner với quyền đặc biệt bypass ingress trừ khi đó là một test đã được owner phê duyệt.

## 17. Bài tập thực hành có đáp án

### Bài 1. Đích redirect do next điều khiển

Một ứng dụng lab có route:

```java
@GetMapping("/continue")
String go(@RequestParam String next) {
    return "redirect:" + next;
}
```

Frontend chỉ gọi `/continue?next=/dashboard` nhưng test trong lab cho thấy một giá trị `next` là absolute URL có thể xuất hiện nguyên dạng trong `Location`.

**Câu hỏi:** đây là lỗi ở frontend hay backend? Đề xuất sửa và kiểm thử.

**Đáp án:** đây là **vấn đề kiểm soát đích redirect ở backend**; frontend chỉ truyền giá trị “đẹp” không ngăn người gọi HTTP dùng tham số khác. Dùng bảng ánh xạ key→path hoặc URI parser + allowlist được kiểm thử; thêm positive control với path hợp lệ, negative control với URL ngoài policy, dạng `//` và giá trị không nhận diện; assert `Location` không bao giờ là đích tùy ý.

### Bài 2. Cả Host canonical và Host lạ đều trả 404

Bạn gửi GET tới `/api/not-found` với Host canonical và Host lạ; cả hai trả 404. Người kiểm thử ghi “Host validation PASS”.

**Câu hỏi:** kết luận có đủ bằng chứng không?

**Đáp án:** chưa. Path có thể không tồn tại ở cả hai trường hợp. Cần **positive control** là endpoint thật sự có nội dung hợp lệ khi Host canonical; sau đó thử Host lạ với cùng path, xác minh edge/backend từ chối hoặc không phục vụ app. Phải đọc routing evidence và không dùng 404 đơn lẻ để kết luận.

### Bài 3. Redirect sau login rơi về trang ngoài

Sau khi đăng nhập bằng tài khoản giả, một route đọc `returnUrl` từ query rồi trả `Location` tới origin không nằm trong danh sách cho phép.

**Câu hỏi:** việc người dùng đã đăng nhập thành công có chứng minh redirect được phép không?

**Đáp án:** không. Xác thực chỉ biết identity; nó **không phê duyệt đích redirect**. Kiểm tra luồng saved request/returnUrl, áp allowlist destination hoặc ánh xạ key, không chuyển token/PII sang origin khác và thêm test theo session đúng.

### Bài 4. X-Forwarded-Host làm đổi link mail sandbox

Bạn có test Host canonical nhưng thêm header `X-Forwarded-Host: untrusted.example.test`. Ứng dụng trả 202 cho thao tác yêu cầu link xác nhận. Trong mailbox giả, liên kết có origin `https://untrusted.example.test`.

**Câu hỏi:** có thể xác nhận điều gì? Cần điều tra tầng nào?

**Đáp án:** có bằng chứng **forwarded host do client gửi đã ảnh hưởng origin của link trong môi trường thử**. Cần xác minh ingress có sanitize header không, backend có tự tin `X-Forwarded-Host`, public-origin có cấu hình không, và mailer lấy URL từ đâu. Không tự tuyên bố đã đánh cắp token thật hoặc poisoning cache; những impact ấy cần bằng chứng riêng.

### Bài 5. HSTS đã bật, vậy còn vấn đề không?

Ứng dụng đặt HSTS và luôn chuyển HTTP sang HTTPS. Tuy nhiên, một endpoint có thể trả `Location` theo hostname trong request chưa được allowlist.

**Đáp án:** HSTS/TLS chỉ bảo vệ việc sử dụng HTTPS đối với origin thuộc chính sách của browser. Nó **không tự xác thực đích chuyển hướng**, không bảo đảm host là domain của tổ chức và không sửa lỗi URL builder từ Host chưa tin cậy. Cần enforce allowlist/canonical origin và kiểm tra ở edge/backend.

### Bài 6. OAuth callback có redirect sang IdP khác origin

Một scanner báo open redirect vì ứng dụng chuyển người dùng tới `https://idp.staging.example.test`. Owner cho biết đây là luồng OIDC test; redirect URI được đăng ký chính xác và có kiểm tra state.

**Đáp án:** khác origin **không đủ** khẳng định có open redirect. Phải xác minh đích nằm trong allowlist, luồng callback/redirect_uri có policy phù hợp, state/PKCE được kiểm tra khi liên quan và không có nguồn input tùy ý chi phối đích. Nếu tất cả đúng, có thể bác bỏ alert cụ thể với bằng chứng; vẫn phải test đích ngoài allowlist bị từ chối.

### Bài 7. CodeQL tìm source→sink, ZAP không thấy

CodeQL tìm đường dữ liệu `request.getHeader("Host")` → xây URL xác nhận tài khoản. ZAP chỉ quét `/health`, `/login`; báo cáo 0 alerts.

**Đáp án:** không thể dùng ZAP 0 alerts để bác bỏ CodeQL. Cần rà code, deployed URL builder và trust proxy, tạo link xác nhận trong **mail sandbox** với host canonical/header lạ theo quyền. Ghi ZAP **COVERAGE_INCOMPLETE** cho route/side effect chưa thử.

### Bài 8. Gateway reject Host lạ nhưng backend được gọi từ đường khác

Ingress chính trả 421 khi Host lạ. Một backend service trong mạng nội bộ vẫn nhận direct request từ hệ thống khác được cấp quyền, có tính năng tạo absolute URL từ `getServerName()`. Các phép thử edge đều PASS.

**Câu hỏi:** có thể đóng hoàn toàn việc kiểm tra Host trust không?

**Đáp án:** chưa. Edge PASS chỉ áp dụng cho **đường ingress đã thử**. Cần xác định có những client/service được phép gọi trực tiếp backend, chính sách forwarding và URL builder với đường đó. Có thể giảm nguy cơ bằng network policy/trusted service authentication và canonical origin; nếu không được phép kiểm thử đường trực tiếp, ghi rõ gap cho owner.

### Bài 9. Route dùng chung cho nhiều tenant

Ứng dụng có `tenant-a.staging.example.test` và `tenant-b.staging.example.test`. Một test với Host B nhưng session Alice tenant A trả dữ liệu của A; nhóm nói “Host B không có hiệu lực, vậy không rủi ro”.

**Đáp án:** chưa thể kết luận. Nếu tenant được xác định theo identity và Host chỉ dùng branding, hành vi có thể hợp lệ theo policy; nhưng nếu host được dùng để chọn tenant, đây là **bất nhất cần điều tra**. Phải hỏi nguồn sự thật về tenant, kiểm tra owner/role ở service và dữ liệu giả A/B, không suy từ tên miền hoặc từ response của một tài khoản.

### Bài 10. Lập test plan cho ứng dụng thực hành

Hãy điền biểu mẫu sau cho một ứng dụng lab do bạn sở hữu:

```text
Approved environment / commit / ingress:
Canonical public origin and host allowlist:
Trusted proxy list / forwarded-header policy:
Redirect endpoints + allowed destinations:
Absolute URL builders (email, SSO, callback, share):
Authentication and role prerequisites:
Positive Host control / negative Host control:
Positive redirect control / negative redirect control:
Expected Location, status and Content-Type:
Browser/HTTP2/SNI behavior in scope:
Evidence at edge, backend and mail sandbox:
SAST source/barrier/sink observations:
State/data integrity, stop condition and cleanup:
Confidence / severity / coverage / owner / retest:
```

Đề bài được xem là hoàn thành khi bạn có thể giải thích **request đi qua lớp nào, giá trị nào được tin, ai quyết định đích cuối và phần nào chưa được xác minh**; không phải khi đã thu được một response 302 bất kỳ.

## 18. Checklist trước khi đóng finding về chuyển hướng hoặc Host

### Scope và trust boundary

- [ ] Có danh sách host/origin/path/port và môi trường **đã được cấp quyền**?
- [ ] Có xác định **người sở hữu canonical public origin** trong deployment config?
- [ ] Có sơ đồ CDN/ingress/proxy/backend và các đường truy cập bypass thuộc phạm vi?
- [ ] Biết proxy nào được tin cậy và nó **xóa/ghi đè** `Forwarded`/`X-Forwarded-*` từ client thế nào?
- [ ] Có kiểm tra HTTP/1.1 Host và các quy tắc HTTP/2 `:authority`/SNI khi phù hợp?
- [ ] Có policy cho multi-tenant/custom domains và quy trình xác minh/revoke domain?

### Redirect policy

- [ ] Đã kiểm kê tất cả route sinh `Location`, `next/returnUrl` và các điểm xây absolute URL?
- [ ] Đã phân biệt root-relative path với network-path reference bắt đầu `//`?
- [ ] Có bảng ánh xạ route hoặc allowlist URI được parse/chuẩn hóa đúng?
- [ ] Không dùng kiểm tra chuỗi yếu như `contains`/`startsWith` thay cho so sánh origin chuẩn?
- [ ] Có test đích hợp lệ, đích ngoài allowlist và fallback/error?
- [ ] Có kiểm tra `301/302/303` khác `307/308` khi method/body có thể được giữ?
- [ ] Có rà redirect HTTP→HTTPS, callback/SSO, OAuth `redirect_uri`, state/PKCE khi liên quan?
- [ ] Không chuyển token/session/PII ra origin chưa được cấp phép?

### Host validation và URL builder

- [ ] Host unknown bị xử lý theo policy và **không được backend phục vụ như canonical** ngoài ý muốn?
- [ ] Có **positive control** đúng host/route trước khi kết luận từ 400/404/421?
- [ ] Client-supplied `X-Forwarded-Host`/`Forwarded` không làm đổi link, tenant hoặc security decision?
- [ ] Có rà `getHeader("Host")`, `getServerName()` và wrapper URL builders trong mã?
- [ ] Password-reset/activation/mail links được lấy từ config/registry đáng tin, không trực tiếp từ request Host?
- [ ] Nếu cần email test, đã dùng **mail sink giả** và không gửi token thật?
- [ ] Có xem cache key/vary và chỉ kết luận poisoning khi có bằng chứng cache được kiểm soát?
- [ ] Có test tenant A/B và user A/B khi Host tham gia chọn tenant?

### Đọc SAST và DAST

- [ ] Rule Semgrep/CodeQL có đường **source → policy barrier → sink** và version/config liên quan?
- [ ] ZAP History có request tới đúng route, đúng auth và đúng gateway không?
- [ ] Có kiểm tra raw `Location` và Content-Type, không chỉ HTTP status hoặc final 200?
- [ ] Có tách edge rejection với backend URL builder verification?
- [ ] Không gọi `0 alerts` của scan thiếu scope/auth/URL builder là bằng chứng an toàn?
- [ ] False positive có **bằng chứng bác bỏ giả thuyết cụ thể**, không chỉ lời giải thích chung?
- [ ] Ghi riêng observed behavior, root cause giả định, confidence, severity và coverage?
- [ ] Artifact đã che cookie/JWT/reset token và bảo vệ HAR/ZAP session theo ACL/TTL?

### CI/CD và hậu kiểm

- [ ] PR/build có SAST và test routing/redirect key chính sách?
- [ ] Staging có ingress integration tests với canonical/unknown Host và forwarded headers?
- [ ] Có test mail sandbox/absolute URL và redirect 3xx với `maxRedirects: 0`?
- [ ] Có xác minh public-origin config của build và không cho PR không tin cậy đổi target host?
- [ ] DAST chỉ quét scope được duyệt, có rate/concurrency/time/stop policy?
- [ ] Test có đủ dữ liệu giả, auth canary và cleanup luôn chạy khi job thất bại?
- [ ] Trạng thái báo cáo phân biệt **FINDING, NEEDS_REVIEW, FALSE_POSITIVE, NOT_TESTED, COVERAGE_INCOMPLETE**?
- [ ] Có owner, phương án sửa, thời điểm retest và bằng chứng sau triển khai?

## 19. Kết luận

**Kiểm tra chính sách chuyển hướng và tiêu đề Host được tin cậy** là bài toán xác định **ai được quyền chọn đích điều hướng và nguồn nào được phép quyết định authority của ứng dụng**. Một tham số `next` không được validate có thể trở thành open redirect; một `Host` hoặc `X-Forwarded-Host` chưa được tin cậy có thể ảnh hưởng `Location`, liên kết xác nhận trong email hoặc cách map tenant. Hai vấn đề có thể tạo ra biểu hiện tương tự nhưng cần **biện pháp phòng vệ và bằng chứng** khác nhau.

Thiết kế bền vững là **host allowlist tại ingress, forwarded headers chỉ từ trusted proxy, canonical public origin từ cấu hình, redirect mapping/URI allowlist rõ ràng, kiểm tra quyền ở endpoint đích và URL builder không sử dụng authority chưa xác minh**. Kết hợp Semgrep/CodeQL để tìm nguồn–sink, ZAP/cURL/Playwright để xác minh HTTP runtime, MockMvc cho logic Spring và mail sandbox cho đường URL có token. Khi ghi đúng **phạm vi, điều đã quan sát và khoảng trống kiểm thử**, rồi biến các ca đối chứng thành quality gate CI/CD, nhóm DevSecOps có thể phòng tránh redirect/Host trust failures mà không đánh đồng một HTTP 302 với lỗ hổng hay một HTTP 404 với bằng chứng an toàn.
