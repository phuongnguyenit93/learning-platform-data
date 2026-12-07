# Phát hiện SSRF trong HTTP client và mã gọi dịch vụ ngoài

Một API Spring có thể hoạt động bình thường khi nhận URL hợp lệ, nhưng lại trở thành điểm trung gian để truy cập mạng nội bộ nếu URL đó do người dùng điều khiển. Lỗ hổng **Server-Side Request Forgery (SSRF)** xuất hiện khi ứng dụng phía máy chủ thực hiện yêu cầu mạng đến đích mà người gọi có thể chi phối, trong khi thiếu các ràng buộc cần thiết về đích và hành vi kết nối. Rủi ro không giới hạn ở việc tải nội dung một trang web: ứng dụng có thể kết nối dịch vụ quản trị, metadata của môi trường cloud, endpoint nội bộ hoặc dịch vụ đối tác ngoài phạm vi dự kiến.

Bài học thuộc chương **SAST Java và Spring** của mô-đun **DEVSECOPS_SAST_DAST**. Mục tiêu chung của mô-đun là phân biệt **SAST** (phân tích bảo mật tĩnh) với **DAST** (kiểm thử bảo mật động), lựa chọn phương pháp phát hiện lỗ hổng, đọc và xác minh finding, xử lý cảnh báo sai và tích hợp các phép kiểm tra vào CI/CD với Semgrep, CodeQL, OWASP ZAP. Trong bài này, ta tập trung vào **đường dữ liệu từ nguồn không tin cậy đến HTTP client và mã gọi dịch vụ ngoài** ở Java/Spring, cách đọc dấu hiệu SSRF trong mã, thiết kế biện pháp phòng vệ và xác minh trong môi trường thử nghiệm an toàn.

Sau khi học, bạn có thể:

- Mô tả SSRF theo mô hình **source → propagation → sink** và phân biệt với việc trình duyệt tự tải tài nguyên hoặc open redirect.
- Tìm luồng URL/host/path bị ảnh hưởng bởi người dùng trong Spring MVC, REST API, webhook, trình tải ảnh, tích hợp đối tác và xử lý bất đồng bộ.
- Nhận diện các HTTP client liên quan như **RestTemplate, RestClient, WebClient, java.net.http.HttpClient** và **URLConnection**.
- Đọc finding **CodeQL java/ssrf** và viết quy tắc Semgrep taint bước đầu cho một nhóm sink có phạm vi rõ.
- Phân biệt việc kiểm **cú pháp URL**, **allowlist đích**, **địa chỉ IP sau DNS**, **redirect** và **hàng rào outbound network**.
- Xây bộ test không chạm đến hệ thống ngoài quyền, xác minh false positive/false negative và đưa việc kiểm tra vào CI/CD.

> **Nguyên tắc:** Nếu nghiệp vụ chỉ cần gọi các dịch vụ xác định trước, hãy giữ **đích HTTP trong cấu hình phía máy chủ** và cho người dùng chọn **định danh nghiệp vụ**. Không nhận một URL tùy ý rồi cố gắng “làm sạch” bằng vài phép kiểm chuỗi.

## 1. SSRF là gì và vì sao Java/Spring dễ gặp?

**CWE-918 (Server-Side Request Forgery)** mô tả tình huống ứng dụng phía máy chủ bị ảnh hưởng để gửi yêu cầu tới đích ngoài ý muốn. Ví dụ điển hình là một API “xem trước đường dẫn” cho phép người gọi đưa vào URL, sau đó backend tải nội dung URL ấy rồi trả một phần dữ liệu về.

~~~mermaid
sequenceDiagram
    participant U as Người gọi API
    participant S as Spring backend
    participant C as HTTP client
    participant T as Dịch vụ đích
    U->>S: GET /preview?url=...
    S->>C: Tạo request tới URL nhận từ input
    C->>T: Kết nối từ mạng của server
    T-->>C: Phản hồi
    C-->>S: Body / status / lỗi kết nối
    S-->>U: Kết quả preview
~~~

Điểm đáng chú ý là **request thứ hai xuất phát từ máy chủ**, với quyền truy cập mạng, danh tính, đường proxy hoặc credential có thể khác người dùng. Vì vậy, một đích không truy cập trực tiếp được từ máy khách vẫn có thể được backend kết nối tới nếu chính sách outbound không hạn chế.

### 1.1. Các chức năng thường tạo bề mặt SSRF

| Chức năng | Đầu vào có thể kiểm soát | Thao tác phía server |
|---|---|---|
| Xem trước URL/bài viết | Tham số **url** | Backend tải nội dung từ URL |
| Nhập ảnh đại diện bằng liên kết | URL ảnh | Server tải ảnh và lưu |
| Webhook / callback | **callbackUrl**, **webhookUrl** | Server gửi thông báo tới URL |
| Đồng bộ đối tác | Mã đối tác, host hoặc base URL | HTTP client gọi API bên ngoài |
| HTML-to-PDF / tạo thumbnail | HTML, liên kết ảnh, CSS | Renderer tải tài nguyên từ URL trong tài liệu |
| Kiểm tra đường dẫn | URL/host truyền vào | Server thử kết nối hoặc HEAD |
| Xử lý file/XML | Đường dẫn/tài nguyên tham chiếu | Parser hoặc thư viện tự tải URL |
| Job nền đọc từ queue | URL lưu trong message hoặc database | Worker thực hiện outbound request |

Không phải mọi hàm xử lý URL đều có SSRF. Nếu ứng dụng chỉ lưu chuỗi URL hoặc gửi URL về trình duyệt mà **không tự kết nối**, cần xem loại rủi ro khác, chẳng hạn open redirect, XSS hoặc client-side request. Đặc trưng của SSRF là **có một hành vi truy cập đích từ phía server hoặc thành phần xử lý phía server**.

### 1.2. SSRF có thể xảy ra qua nhiều giao thức và lớp

Phần lớn ví dụ dùng **HTTP/HTTPS**, nhưng một số thư viện có thể xử lý URL scheme hoặc kết nối mạng khác. Công cụ phân tích cần nhìn cả **URL được tạo** lẫn **API thực sự thực hiện kết nối**. Một lời gọi **URI.create(...)** chỉ tạo đối tượng URI; riêng thao tác đó chưa tự phát request. Ngược lại, tạo **HttpRequest** rồi gọi **client.send(...)** hoặc **RestClient.retrieve()** mới thể hiện hành vi outbound cụ thể.

## 2. Tư duy source → propagation → sink khi phát hiện SSRF

Trong SAST, một quy tắc SSRF nên trả lời ba câu hỏi: **dữ liệu đến từ đâu**, **được biến đổi thế nào** và **được dùng để chọn đích kết nối ở đâu**.

| Thành phần | Ví dụ trong Java/Spring | Ý nghĩa |
|---|---|---|
| **Source** | **@RequestParam**, **@PathVariable**, **@RequestBody**, **HttpServletRequest.getParameter**, dữ liệu queue | Đầu vào có thể bị chi phối từ ngoài |
| **Propagation** | Gán biến, nối chuỗi, **URI.create**, **new URL**, DTO, helper, service layer | Dữ liệu tiếp tục ảnh hưởng host/path/URI |
| **Sink** | **RestTemplate.getForObject**, **RestClient.uri(...).retrieve**, **WebClient.uri(...).retrieve**, **HttpClient.send**, **URL.openConnection** | Vị trí kết nối outbound được chuẩn bị hoặc thực hiện |
| **Barrier/validation** | Chọn đích cố định, so host chính xác, chặn IP không được phép, không follow redirect | Cắt hoặc giới hạn ảnh hưởng dữ liệu vào đích |
| **Finding** | Cảnh báo có thể có luồng từ request tới outbound URL | Giả thuyết cần xem code và xác minh |

**Một giá trị bị đánh dấu tainted không có nghĩa nó chứa payload tấn công.** Taint chỉ nói giá trị có thể bị kiểm soát bởi nguồn không tin cậy.

~~~mermaid
flowchart LR
    A["Nguồn HTTP / queue / DB"] --> B["Biến/DTO/helper"]
    B --> C["Chuỗi URL hoặc URI"]
    C --> D{"Đích có chịu policy không?"}
    D -- "Không / không đủ" --> E["HTTP client → outbound sink"]
    D -- "Có" --> F["Chỉ đích được cấp quyền"]
    E --> G["Finding SSRF cần xác minh"]
~~~

**Nguồn nằm ở nơi khác với sink** là tình huống phổ biến: controller nhận input, service ghép URL, repository hoặc gateway gọi HTTP. Vì thế một rule chỉ tìm **RestTemplate.getForObject(...)** không đủ đánh giá nguồn dữ liệu, trong khi rule chỉ tìm **@RequestParam** lại không biết dữ liệu có được sử dụng ở sink hay không.

## 3. Những HTTP client và mẫu mã cần chú ý

Java/Spring có nhiều lớp tạo request. Spring Framework cung cấp **RestClient** (đồng bộ, fluent), **WebClient** (reactive), **RestTemplate** (API đồng bộ truyền thống, hiện có định hướng thay bằng RestClient trong Spring mới) và các proxy HTTP service; mỗi client có thể dựa trên request factory/connector khác nhau. Khi review, kiểm **cấu hình client thực tế** thay vì mặc định mọi client có cùng hành vi redirect hoặc DNS.

| API | Vị trí mang đích truy cập | Cần kiểm tra |
|---|---|---|
| **RestTemplate.getForObject(url, ...)** | **url** ở đối số đầu | URL từ đâu, là String/URI, có redirect không |
| **RestTemplate.exchange(url, ...)** | **url** ở đối số đầu | Input từ caller, method, credential, response |
| **RestClient.get().uri(uri).retrieve()** | **uri(...)** của request spec | Có dùng absolute URI từ người dùng; request factory có tự theo redirect |
| **WebClient.get().uri(uri).retrieve()** | **uri(...)**, hoặc **WebClient.create(baseUrl)** | Base URL, URI builder, connector Reactor Netty/khác, redirect |
| **HttpRequest.newBuilder(uri) + HttpClient.send(...)** | URI của HttpRequest | Dữ liệu từ đâu; chính sách **followRedirects** của HttpClient |
| **new URL(...).openConnection()** | URL ở constructor; kết nối khi sử dụng connection | Scheme, host, redirect, protocol handler |
| **HttpURLConnection / Apache HttpClient** | URI/HttpHost hoặc request được tạo | Redirect strategy, proxy, target validation |
| **Feign / HTTP interface** | URL từ cấu hình, dynamic target hoặc method argument | Client backend nào phát request, có cho thay host/đường dẫn không |
| **Tích hợp gián tiếp** | Thư viện tải ảnh, PDF renderer, XML parser | Có tải tài nguyên phụ hay chuyển sang giao thức khác không |

**Một lời gọi tới HTTP client không tự động là lỗ hổng.** Ví dụ đích được cấu hình ở server, request chỉ thay query parameter đã encode và hệ thống chặn redirect/egress là tình huống khác với chấp nhận nguyên URL từ người dùng.

### 3.1. Mức độ nguy hiểm khác nhau theo phần URL bị ảnh hưởng

| Dữ liệu người gọi điều khiển | Rủi ro chính | Kiểm tra cần thực hiện |
|---|---|---|
| Toàn bộ URL | Có thể thay scheme, host, port, path | Ưu tiên loại bỏ thiết kế này; nếu bắt buộc phải ràng buộc nghiêm ngặt |
| Host/subdomain | Có thể điều hướng sang hệ thống khác | So host exact allowlist; kiểm DNS và kết nối |
| Port | Có thể tới dịch vụ trên port khác | Chỉ cho port đã cấp phép |
| Path | Có thể tới endpoint nhạy cảm trên host hợp lệ | Path allowlist, phân quyền nghiệp vụ, canonicalization |
| Query parameter | Tác động đầu vào cho dịch vụ đích | Encode/bind đúng chỗ, kiểm quyền và giới hạn nội dung |
| Redirect target | Đích mới sau response 30x | Kiểm lại từng hop hoặc tắt auto-follow |
| DNS resolution | Tên nhìn có vẻ hợp lệ nhưng kết nối IP ngoài quyền | Kiểm IP và buộc kết nối tới đích đã kiểm |
| Header/credential outbound | Có thể lộ token khi bị redirect hoặc đổi host | Chặn gửi credential ngoài đích đã xác nhận |

## 4. Ví dụ có nguy cơ: URL người dùng đi thẳng vào RestTemplate

Đoạn mã dưới đây cố ý thiếu kiểm soát đích:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@RestController
class PreviewController {
    private final RestTemplate restTemplate = new RestTemplate();

    @GetMapping("/preview")
    String preview(HttpServletRequest request) {
        String target = request.getParameter("url"); // SOURCE
        return restTemplate.getForObject(target, String.class); // SINK
    }
}
~~~

**Đường taint:** **request.getParameter("url") → target → RestTemplate.getForObject(target, ...)**.

Bất cứ khi nào backend dùng tham số **url** để chọn đích truy cập mạng mà không ràng buộc, cần điều tra SSRF. Không cần biết một URL độc hại cụ thể mới có thể nhận ra thiết kế rủi ro.

**Điều cần xác minh khi triage:**

1. Endpoint **/preview** có cho người ngoài hoặc tài khoản ít quyền gọi được không?
2. **target** có được thay bằng URL cố định hoặc kiểm đích tại một tầng khác không?
3. Client có tự theo redirect, qua proxy hoặc gọi host sau phân giải DNS nào?
4. Backend có đường outbound tới mạng nội bộ, cloud metadata hoặc hệ thống khác không?
5. Response, status, độ trễ hay thông báo lỗi có tiết lộ thông tin kết nối không?
6. Có giới hạn dữ liệu trả về, timeout, kích thước phản hồi và rate limit không? Đây là các lớp giảm tác động, **không thay thế kiểm đích**.

### 4.1. Biến thể dùng WebClient

~~~java
import org.springframework.web.reactive.function.client.WebClient;

class LinkPreviewService {
    private final WebClient webClient = WebClient.create();

    String load(String urlFromRequest) {
        return webClient.get()
                .uri(urlFromRequest) // URL động từ caller
                .retrieve()
                .bodyToMono(String.class)
                .block();
    }
}
~~~

**bodyToMono(...).block()** ở đây minh họa nơi request được thực thi và đọc kết quả, không phải lời khuyên dùng blocking trong toàn bộ ứng dụng reactive. Nếu URL đến từ bên ngoài, phải kiểm luồng caller và cấu hình client/connector. Đặc biệt, một **baseUrl cố định không bảo đảm an toàn** khi code vẫn cho phép một absolute URI do người dùng cung cấp để thay đổi đích.

### 4.2. Biến thể dùng Java HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

class DownloadService {
    private final HttpClient client = HttpClient.newHttpClient();

    String download(String rawUrl) throws Exception {
        HttpRequest outgoing = HttpRequest.newBuilder()
                .uri(URI.create(rawUrl))
                .GET()
                .build();
        return client.send(outgoing, HttpResponse.BodyHandlers.ofString()).body();
    }
}
~~~

**URI.create(...)** chỉ parse/tạo URI. Đích được dùng để thực hiện kết nối khi **client.send(...)** chạy. Một engine SAST có thể coi bước tạo request là “sink đại diện” vì nó biết request ấy cuối cùng được gửi; khi review, cần đọc cả luồng thực thi.

### 4.3. Vì sao kiểm Regex đơn giản thường không đủ?

Ví dụ cách kiểm sau **không phù hợp**:

~~~java
if (rawUrl.contains("partner.test")) {
    return restTemplate.getForObject(rawUrl, String.class);
}
~~~

Điều kiện này không ràng buộc **hostname thực sự**, vì một chuỗi khác vẫn có thể chứa **partner.test** ở phần path, query, userinfo hoặc tên host gần giống. Tương tự, **startsWith("https://partner.test")** có thể nhận cả hostname dài hơn ngoài ý muốn.

Cần parse URL bằng **URI**, lấy **getScheme/getHost/getPort/getUserInfo**, so host chính xác và kiểm ràng buộc ở nơi kết nối. Hơn nữa, **host hợp lệ ở thời điểm parse không chứng minh đích mạng hợp lệ sau DNS hay redirect**.

## 5. Cách sửa ưu tiên: chọn đích từ dữ liệu phía máy chủ

Trong nhiều nghiệp vụ, người dùng chỉ cần chọn một bản ghi, ảnh hoặc đối tác, **không cần quyết định toàn bộ URL**.

Thay vì nhận:

~~~text
GET /preview?url=https://some-server.example.test/path
~~~

hãy thiết kế:

~~~text
GET /catalog/items/ITEM_42
~~~

Backend quản lý host dịch vụ và cấu trúc endpoint. Một ví dụ sử dụng **Spring RestClient** với JDK HttpClient được cấu hình **không tự theo redirect**:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.regex.Pattern;

import org.springframework.http.HttpStatus;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;

@RestController
class CatalogController {
    private static final Pattern ITEM_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,40}");

    private final RestClient catalog;

    CatalogController() {
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        catalog = RestClient.builder()
                .baseUrl("https://catalog.staging.example.test")
                .requestFactory(new JdkClientHttpRequestFactory(httpClient))
                .build();
    }

    @GetMapping("/catalog/items/{id}")
    String item(@PathVariable String id) {
        if (!ITEM_ID.matcher(id).matches()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid item id");
        }

        return catalog.get()
                .uri(b -> b.pathSegment("v1", "items", id).build())
                .retrieve()
                .body(String.class);
    }
}
~~~

**Vì sao cấu trúc này tốt hơn ví dụ trước?**

- Đích upstream **catalog.staging.example.test** được định nghĩa ở server; người dùng không truyền scheme/hostname/port.
- Người dùng chỉ truyền **định danh id** theo tập ký tự và độ dài cho phép.
- **pathSegment(...)** xây đường dẫn theo segment; không nối tùy ý một URL đầu vào vào đầu chuỗi.
- JDK HttpClient ở ví dụ được cấu hình **Redirect.NEVER**, tránh tự đi tiếp theo Location sang host khác.
- Cần triển khai thêm timeout đọc/response size, xử lý status, chính sách egress, TLS trust và phân quyền nghiệp vụ theo nhu cầu thực tế.

**Giới hạn quan trọng:** đây là ví dụ giảm bề mặt SSRF bằng **đích cố định**. Nó không thay thế kiểm tra DNS/đích kết nối và egress policy; một hostname cấu hình sai hoặc DNS bị chi phối vẫn có thể trỏ tới đích ngoài quyền. **Không tự gắn thêm absolute URI từ request** vào RestClient này, vì như vậy sẽ phá ranh giới thiết kế.

### 5.1. Khi một hệ thống có nhiều đối tác

Thay vì nhập URL, cho người gọi chọn **partnerId**, rồi ánh xạ server-side:

~~~java
import java.net.URI;
import java.util.Map;

class PartnerRegistry {
    private static final Map<String, URI> ENDPOINTS = Map.of(
            "alpha", URI.create("https://alpha.partner.test/v1"),
            "beta", URI.create("https://beta.partner.test/v1")
    );

    static URI endpointOf(String partnerId) {
        URI endpoint = ENDPOINTS.get(partnerId);
        if (endpoint == null) {
            throw new IllegalArgumentException("Unknown partner");
        }
        return endpoint;
    }
}
~~~

Danh sách ở đây chỉ minh họa host **.test**. Trong ứng dụng thật, endpoint phải được quản trị và phê duyệt, xác minh TLS/DNS/egress, kiểm phân quyền chọn partner. Nếu đối tác có nhiều endpoint, duy trì cấu hình theo mục đích nghiệp vụ thay vì xây host tùy ý từ string.

## 6. Khi bắt buộc phải nhận URL: kiểm tra theo nhiều lớp

Một vài sản phẩm thực sự cần tải URL do người dùng cung cấp, ví dụ trình nhập ảnh hoặc dịch vụ webhook. Trường hợp này phức tạp hơn và đòi hỏi **mô hình chính sách outbound** rõ ràng. Không có một regex duy nhất nào bảo đảm an toàn.

### 6.1. Kiểm cú pháp URL và allowlist theo origin

Đối với hệ thống chỉ cho gọi vài host, có thể bắt đầu bằng bộ kiểm tra URI thuần túy:

~~~java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

final class UrlPolicy {
    private static final Set<String> APPROVED_HOSTS = Set.of(
            "images.partner.test",
            "media.partner.test"
    );

    static URI precheck(String input) {
        final URI uri;
        try {
            uri = URI.create(input);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid URL");
        }

        if (uri.isOpaque()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getHost() == null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URL not allowed");
        }

        String host = uri.getHost().toLowerCase(Locale.ROOT);
        if (!APPROVED_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Host not allowed");
        }

        if (uri.getPort() != -1 && uri.getPort() != 443) {
            throw new IllegalArgumentException("Port not allowed");
        }

        return uri;
    }
}
~~~

Bộ kiểm tra này:

- Chỉ nhận **HTTPS** với host chính xác thuộc danh sách.
- Loại URL có **userinfo** (dạng chứa ký tự **@**), URI không có host và fragment không cần thiết.
- Giới hạn port mặc định/443; có thể tăng giới hạn path theo nghiệp vụ.
- Dùng parser để phân biệt host thật thay vì tìm chuỗi **contains**.

**Đây chỉ là precheck, chưa phải bộ chặn SSRF hoàn chỉnh.** Với hệ thống có URL Unicode/IDNA, hostname có dấu chấm cuối hoặc representation khác, chính sách cần chuẩn hóa bằng thư viện phù hợp rồi so sánh chính xác. Nếu không cần hỗ trợ các dạng ấy, có thể từ chối thay vì cố tự biến đổi. Đặc biệt, hàm trên **chưa kiểm địa chỉ IP sau DNS, không pin kết nối, chưa xử lý redirect và chưa chặn request đi ngoài proxy**.

### 6.2. DNS không phải bằng chứng đích đáng tin

Tên host **đúng allowlist** vẫn có thể phân giải ra IP không được phép, ví dụ địa chỉ loopback, link-local, mạng riêng ngoài chính sách hoặc IP metadata cloud. Những IP này không nhất thiết sai trong mọi ứng dụng: nếu gọi **dịch vụ nội bộ được phê duyệt**, một dải private có thể hợp lệ; nếu tải URL từ Internet thì những dải đó thường phải bị từ chối.

Chính sách cần:

1. Xác nhận hostname thuộc danh sách **đích ứng dụng tin cậy**.
2. Kiểm các bản ghi **A và AAAA**, phân loại IP theo những mạng đã được cho phép; từ chối IP đặc biệt/không xác định nếu không được phê duyệt.
3. Đảm bảo **kết nối thực sự đến địa chỉ đã được kiểm**, tránh tình huống “kiểm DNS một lần, HTTP client tự phân giải lại khi kết nối” (**DNS rebinding / TOCTOU**).
4. Khi kết nối theo IP đã xác minh, vẫn bảo toàn **host gốc** để TLS SNI, xác minh chứng chỉ và HTTP Host hoạt động đúng; không tắt xác thực TLS để “dễ kết nối”.
5. Áp chính sách lại với retry, fallback DNS, proxy và redirect.
6. Kết hợp **outbound firewall/egress policy** để client không thể đi tới mạng ngoài phạm vi dù một bước kiểm tra ứng dụng bị sai.

Không giải quyết vấn đề này bằng cách gọi **InetAddress.getByName(host)** rồi trả nguyên URL cho **RestTemplate/WebClient** dùng resolver độc lập. Hai lần resolve có thể khác nhau; cần hỗ trợ từ HTTP transport, service mesh hoặc gateway bảo đảm quyết định kiểm tra gắn với kết nối thật.

### 6.3. Các dải địa chỉ đặc biệt cần đưa vào kiểm thử âm tính

Một danh sách tham khảo cho **môi trường tải URL bên ngoài** gồm:

| Nhóm đích | Ví dụ/đặc điểm | Cách xử lý |
|---|---|---|
| Loopback | 127.0.0.0/8, ::1 | Không cho tới host cục bộ trừ khi được phê duyệt rõ |
| Link-local | 169.254.0.0/16, fe80::/10 | Chặn truy cập tới mạng liên kết/metadata không được phép |
| Private IPv4 | 10/8, 172.16/12, 192.168/16 | Chặn nếu URL ngoài không được phép tới mạng nội bộ |
| IPv6 ULA | fc00::/7 | Tương tự private IPv4, tùy policy |
| Unspecified/multicast | 0.0.0.0, ::, dải multicast | Không coi là IP đích bên ngoài hợp lệ |
| IPv4-mapped IPv6 và dạng mã hóa khác | Biểu diễn có thể trỏ lại IPv4 | Chuẩn hóa rồi áp cùng chính sách IP |
| Cloud instance metadata | Endpoint metadata nội bộ của môi trường cloud | Tách mạng, bảo vệ credential; không để URL ngoài truy cập |
| IP của dịch vụ đối tác được duyệt | Có thể là public hoặc private | Chỉ cho phép theo danh sách cụ thể đã phê duyệt |

**Denylist IP đơn lẻ không đủ:** có nhiều kiểu biểu diễn địa chỉ, cả IPv4 và IPv6, cùng khả năng thay IP theo DNS. Ưu tiên **allowlist đích được phép** và enforcement ở kết nối, rồi bổ sung các chặn đối với địa chỉ nhạy cảm.

### 6.4. Redirect phải được kiểm như một request mới

Giả sử URL ban đầu là host hợp lệ, nhưng response trả:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.test/internal
~~~

Nếu client tự follow mà không kiểm đích mới, allowlist của URL ban đầu không còn tác dụng. Các HTTP status **301, 302, 303, 307, 308** có thể dẫn tới request mới; **307/308** có thể giữ lại method/body của request.

Cách xử lý ưu tiên cho những use case không cần redirect: **tắt auto-follow**. Nếu bắt buộc theo redirect:

- Kiểm lại **scheme, host, port, path, IP đích** của từng hop.
- Giới hạn số hop; từ chối vòng lặp và đích ngoài policy.
- Không gửi token, cookie hoặc Authorization header sang host khác nếu không có lý do và quyền rõ ràng.
- Không cho phép chuyển sang giao thức hoặc network transport ngoài chính sách.
- Ghi nhận redirect bị chặn để điều tra, nhưng **không chủ động truy cập đích ngoài quyền**.

Trong Java, ví dụ về chính sách ở **JDK HttpClient**:

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Trong Spring, hành vi redirect phụ thuộc **request factory/connector** thực tế. Spring Boot phiên bản hỗ trợ cấu hình HTTP clients có thể cung cấp tùy chọn **redirects: dont-follow**; cần kiểm tra đúng version, loại client và kết nối được áp chính sách. Không suy từ tên **RestClient** hoặc **WebClient** rằng mặc định lúc nào cũng có cùng hành vi.

## 7. Thiết kế quy tắc Semgrep phát hiện luồng SSRF

Một rule SAST có giá trị khi nó kết nối được **source chưa tin cậy** với **đối số đích** của HTTP client, thay vì báo mọi lời gọi outbound.

### 7.1. Đặc tả rule phạm vi hẹp

Ở vòng đầu, tập trung:

- **Ngôn ngữ:** Java.
- **Source:** giá trị trả về từ **getParameter(...)** của request servlet.
- **Sink:** đối số **URL** được truyền vào **RestTemplate.getForObject**, **getForEntity**, **exchange**.
- **Propagation:** phép gán, nối chuỗi và những bước mà engine hỗ trợ.
- **Sanitizer:** chưa khai báo, vì không có hàm “làm sạch URL” tổng quát.
- **Những gì chưa bao phủ:** **@RequestParam** không đi qua getParameter, DTO request body, **RestClient/WebClient** và client tùy chỉnh, dữ liệu từ queue/DB, luồng liên tệp tùy engine.

### 7.2. Rule taint minh họa

~~~yaml
rules:
  - id: java-servlet-input-to-resttemplate-ssrf
    languages: [java]
    severity: ERROR
    message: >
      Request-controlled data may reach a RestTemplate URL.
      Restrict outbound destinations before making the call.
    mode: taint
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $REST.getForObject($URL, ...)
          - focus-metavariable: $URL
      - patterns:
          - pattern: $REST.getForEntity($URL, ...)
          - focus-metavariable: $URL
      - patterns:
          - pattern: $REST.exchange($URL, ...)
          - focus-metavariable: $URL
~~~

**Cách hiểu:**

- **$REQ.getParameter(...)** được coi là nguồn đầu vào. Bản mẫu có thể khớp cả phương thức cùng tên ở đối tượng khác; cần làm hẹp theo kiểu/framework để đạt precision tốt.
- **$URL** là đối số ảnh hưởng tới đích của RestTemplate; **focus-metavariable** giúp tránh coi mọi đối số method là sink.
- **mode: taint** yêu cầu phân tích luồng từ source đến sink theo khả năng engine.
- Không khai báo **pattern-sanitizers** chỉ vì gặp helper tên **validateUrl** hoặc **sanitizeUrl**; cần chứng minh helper kiểm đích, redirect và kết nối đúng policy.
- Rule chỉ phát hiện các mẫu đã được mô hình hóa; **không phải bảo đảm phát hiện mọi SSRF của Java/Spring**.

**Lưu ý:** Đây là rule minh họa dùng để học cách thiết kế và phải được kiểm tra bằng phiên bản Semgrep của nhóm. Các API, thứ tự tham số, overload và khả năng theo xuyên hàm/phân tích xuyên tệp phụ thuộc ngôn ngữ và engine. Khi cần bao phủ **RestClient/WebClient**, viết thêm rule hoặc model theo **uri(...)**, **baseUrl(...)**, callback URI builder và ngữ cảnh phát request, rồi kiểm thử các trường hợp chưa thực thi request để hạn chế false positive.

### 7.3. Bộ test dương tính/âm tính cho rule

Giả sử hai tệp **java-servlet-input-to-resttemplate-ssrf.yml** và **java-servlet-input-to-resttemplate-ssrf.java** dùng cùng tên gốc. Nội dung test minh họa:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.client.RestTemplate;

class SsrfRuleExamples {
    void vulnerable(HttpServletRequest request, RestTemplate rest) {
        String url = request.getParameter("url");
        // ruleid: java-servlet-input-to-resttemplate-ssrf
        rest.getForObject(url, String.class);
    }

    void stillVulnerable(HttpServletRequest request, RestTemplate rest) {
        String name = request.getParameter("host");
        String url = "https://" + name + "/v1/data";
        // ruleid: java-servlet-input-to-resttemplate-ssrf
        rest.getForEntity(url, String.class);
    }

    void fixedHost(RestTemplate rest) {
        // ok: java-servlet-input-to-resttemplate-ssrf
        rest.getForObject(
                "https://catalog.staging.example.test/v1/items",
                String.class);
    }

    void valueAsPathData(HttpServletRequest req, RestTemplate rest) {
        String itemId = req.getParameter("id");
        // ok: java-servlet-input-to-resttemplate-ssrf
        rest.getForObject(
                "https://catalog.staging.example.test/v1/items/{id}",
                String.class, itemId);
    }
}
~~~

**Chú thích trong test**:

- **ruleid:** vị trí kỳ vọng rule báo.
- **ok:** vị trí rule không nên báo.

Ở case **valueAsPathData**, URL host là hằng; ta vẫn cần kiểm **itemId** theo nghiệp vụ, giới hạn path, redirects và egress. Test này chỉ nói rule **SSRF URL đích ở đối số đầu** không nên báo một source chỉ dùng làm template variable trong tình huống cụ thể. Nếu user input thay đổi path tới endpoint không được phép thì có thể là vấn đề phân quyền hoặc path injection khác.

**Lệnh kiểm tra rule** trong môi trường Semgrep CLI được chuẩn bị sẵn:

~~~bash
semgrep --validate --config rules/java-servlet-input-to-resttemplate-ssrf.yml
semgrep --test rules/
semgrep scan --config rules/java-servlet-input-to-resttemplate-ssrf.yml \
  --json --output ssrf-semgrep.json src/
~~~

Bộ test phải xác nhận **đúng vị trí alert** với engine đang dùng. Nếu rule không nhận ra data flow qua helper hoặc báo sai ở overload, không “sửa expected outcome cho xanh” mà phải xác định nguyên nhân và giới hạn rule. Không có finding chỉ là **không thấy trường hợp khớp mô hình đã chạy**, không thể kết luận toàn bộ service an toàn.

### 7.4. Mở rộng source/sink có kế hoạch

| Mở rộng | Source/sink cần xét | Test mới cần bổ sung |
|---|---|---|
| Spring MVC **@RequestParam** | Giá trị parameter truyền trực tiếp vào service | Controller có annotation, service cùng và khác file |
| **@RequestBody** DTO | url, host, callbackUrl từ JSON | Field/lombok getter, validation và alias |
| Webhook persisted | URL từ DB hoặc message queue | Second-order SSRF sau khi job nền chạy |
| **RestClient** | .uri(...), .baseUrl(...), dynamic target | URI absolute so với relative, baseUrl server-side |
| **WebClient** | .uri(...), .baseUrl(...), Reactor Netty | Request động, client connector, redirect |
| **java.net.http.HttpClient** | HttpRequest.uri/newBuilder rồi client.send | Chỉ builder không gửi request vs thực sự send |
| **URLConnection/Apache HttpClient** | new URL, openConnection hoặc execute | Scheme, cách follow redirect và proxy |
| Nội dung render PDF/HTML | URL trong img/src, CSS, parser | Asset thứ cấp được renderer tự tải |

Một rule “bao phủ nhiều API hơn” chỉ thực sự hữu ích khi test cả **true positive** lẫn **false positive** mới. Cũng cần đo overhead của phân tích liên tệp và giữ đủ thời gian chạy trong CI.

## 8. Đọc CodeQL java/ssrf và hiểu đường dữ liệu

**CodeQL** có truy vấn bảo mật Java ID **java/ssrf**, thuộc nhóm **path-problem** và gắn với **CWE-918**. Truy vấn này tìm các đường đi nơi dữ liệu từ nguồn ngoài có thể ảnh hưởng tới yêu cầu mạng. Khi dùng code scanning, report có thể hiển thị source, các bước trung gian và sink.

### 8.1. Đọc finding theo sáu câu hỏi

1. **Source thực tế là gì?** Controller parameter, HttpServletRequest, DTO body, dữ liệu được ghi trước đó hay message queue?
2. **Dữ liệu đi qua những đâu?** Gán, nối chuỗi, URI builder, method call, field hoặc wrapper.
3. **Sink thuộc client nào?** RestTemplate, RestClient, WebClient, java.net.http, URLConnection hoặc thư viện khác?
4. **Người dùng điều khiển phần nào của URL?** Toàn bộ URL, hostname, port, path, query hay chỉ ID?
5. **Có ranh giới đã được thực thi?** Exact host allowlist, redirect disabled/validated, DNS+connection enforcement, egress?
6. **Đường đi có thể chạy ở môi trường mục tiêu không?** Nhánh điều kiện, quyền, feature flag, trạng thái đăng nhập và dữ liệu tiền đề.

**Path trong CodeQL là đường dữ liệu theo mô hình truy vấn**, không tự chứng minh mọi điều kiện runtime đều khả thi hoặc endpoint có thể bị khai thác. Trường hợp source ở file controller và sink ở một HTTP gateway khác file phải xem call chain và model thư viện tương ứng.

### 8.2. Những điểm dễ nhầm khi triage

| Quan sát | Giải thích có thể | Cần xác minh |
|---|---|---|
| Input đi tới **URI.create(...)** | Tạo URI chưa phải đã phát request | Xem URI có đi tới client.send/retrieve/execute không |
| Source chỉ thay **ID trong path** của host cố định | Có thể không thay được host | Kiểm URI builder, encoding, redirect, endpoint trong host |
| Host được so với allowlist | Có cơ chế kiểm tra | Kiểm so exact sau parse, cả DNS và mỗi hop |
| URL sinh từ mapping server-side partnerId | Thường giảm mạnh SSRF | Xem caller có thể đưa absolute URI khác vào không |
| Response 30x xuất hiện | Có thể thay đích sau URL hợp lệ | Kiểm client có follow redirect và kiểm hop không |
| Dữ liệu từ database | Có thể là URL do người dùng đã lưu | Truy nguồn ở bước ghi, không mặc định DB là trusted |
| CodeQL không báo SSRF | Có thể là code an toàn hoặc khoảng trống model/scope | Kiểm version, source/sink, language build, ruleset |

**Ví dụ thay đổi ở engine:** bản ghi cập nhật CodeQL Java/Kotlin phiên bản **2.26.1 (15/07/2026)** cho biết truy vấn **java/ssrf** bổ sung mô hình sink cho đối số đầu của phương thức **WebClient.UriSpec.uri**. Điều này minh họa rằng **phạm vi phát hiện phụ thuộc phiên bản query và mô hình thư viện**; nâng phiên bản có thể làm xuất hiện alert mới mà code ứng dụng chưa hề thay đổi.

### 8.3. Khi nào cần CodeQL custom query?

Dùng query/model riêng khi tổ chức có HTTP wrapper không nằm trong thư viện mặc định, chẳng hạn:

~~~java
class PartnerGateway {
    String fetch(String remoteUrl) {
        return transportClient.callRemote(remoteUrl);
    }
}
~~~

Nếu **callRemote** cuối cùng tự xây HTTP request, engine cần hiểu quan hệ **remoteUrl → outbound target**. Có thể bổ sung model source/sink hoặc flow step tùy ngôn ngữ và CodeQL version. Trước khi phát triển query mới, hãy kiểm xem **java/ssrf** đã báo được ca thử nhỏ tối thiểu hay chưa; ưu tiên tinh chỉnh mô hình thiếu thực tế, tránh viết một bộ taint mới cho những API đã được thư viện hỗ trợ.

## 9. Các biến thể Java/Spring khiến SAST dễ bỏ sót

### 9.1. Truy cập qua helper hoặc service nhiều lớp

~~~java
class Controller {
    private final ReportService service;

    Controller(ReportService service) {
        this.service = service;
    }

    String preview(String reportUrl) {
        return service.load(reportUrl);
    }
}

class ReportService {
    private final RestTemplate restTemplate = new RestTemplate();

    String load(String target) {
        return restTemplate.getForObject(target, String.class);
    }
}
~~~

Ở đây source có thể được gán từ **@RequestParam** tại controller thật, nhưng service chỉ nhận String. Phân tích **nội hàm** có thể không thấy source, trong khi phân tích **liên hàm** có model phù hợp sẽ theo được. Cần kiểm call site thay vì kết luận mọi biến **target** đều không đáng tin.

### 9.2. Base URL cố định nhưng có override

Nếu một client được tạo với base URL cố định, phương thức **uri(...)** vẫn có thể nhận **absolute URI** do người gọi đưa vào. Khi review, xem cách URI được dựng và API nào ưu tiên baseUrl hay absolute URI. **Có baseUrl trong cấu hình không tự chứng minh đã chặn SSRF.**

### 9.3. Host được ghép vào chuỗi

~~~java
String host = request.getParameter("host");
String target = "https://" + host + "/v1/lookup";
~~~

Tiền tố **https://** không hạn chế host. Một công cụ SAST cần theo được taint của **host** tới URL, dù request ban đầu không trực tiếp truyền cả URL.

### 9.4. Data từ database, cache hoặc queue

Một user có thể lưu **webhookUrl** trong database, sau đó worker nền dùng giá trị này để gửi request. Endpoint gửi có thể không xuất hiện trong cùng transaction HTTP ban đầu, nhưng vẫn cần kiểm SSRF. Nếu source model chỉ bao gồm request controller, cảnh báo có thể bị bỏ sót.

### 9.5. Renderer, thư viện phụ và side effects

Dịch vụ tạo PDF có thể tải ảnh/CSS/iframe từ URL nằm trong HTML. Khi đó caller có thể không gọi **RestTemplate** trực tiếp; sink nằm trong thư viện renderer. Test cần kiểm sandbox của renderer, chặn network không được phép và các tài nguyên thứ cấp.

## 10. Phân loại false positive, false negative và khoảng trống kiểm thử

### 10.1. False positive có lý do kỹ thuật

Một finding có thể là **false positive** nếu chứng minh được luồng từ input tới outbound host **không khả thi** hoặc đích đã bị giới hạn đúng cách. Ví dụ người dùng chỉ chọn **partnerId** trong tập enum, server ánh xạ sang một URI cố định, client không follow redirect và outbound network bị ràng buộc. Tuy vậy, cần lưu **bằng chứng từng lớp**, không đóng alert chỉ vì có helper tên **isSafeUrl**.

Các nguyên nhân khác gồm:

- Engine gộp input của hai call site độc lập.
- Gộp field **userSelectedId** với field **serverConfiguredBaseUrl** trong cùng DTO.
- Bỏ qua nhánh xác thực hoặc một return sớm bảo đảm chỉ dùng URL đã duyệt.
- Gắn “sink” tại **URI.create(...)** nhưng URI không được dùng cho kết nối.
- Không hiểu helper mapping enum → URL hằng.

### 10.2. False negative và model thiếu

Một lỗ hổng SSRF thật có thể không được báo vì:

- **Source** là **@RequestBody.callbackUrl**, queue hoặc DB mà rule không nhận diện.
- **Sink** là **RestClient/WebClient** hoặc HTTP wrapper nội bộ chưa được model.
- Đường đi qua helper khác file bị vượt quá khả năng **interprocedural**.
- Rule coi **validateUrl** là sanitizer dù chỉ kiểm chuỗi.
- Engine không theo được mutation/field hoặc hàm async.
- Một tệp bị loại khỏi scope scan, code build thất bại hoặc quá thời gian.
- Redirect/DNS thay đổi đích **chỉ ở runtime**, ngoài mô hình luồng từ string tới sink.

**Phân biệt:**

| Tình trạng | Ý nghĩa | Hành động |
|---|---|---|
| **Confirmed** | Có luồng nguy hiểm khả thi và tác động phù hợp | Sửa thiết kế, test hồi quy |
| **False positive** | Có bằng chứng kỹ thuật chứng minh finding không áp dụng | Ghi rõ vì sao, bổ sung ca âm tính |
| **Needs investigation** | Thiếu dữ kiện về caller, client hoặc network | Tìm thêm code, config hoặc test |
| **False negative** | Lỗi thật được xác nhận nhưng rule không phát hiện | Thêm ca dương tính, model/rule |
| **Coverage gap** | Endpoint, library hoặc môi trường chưa được quét/test | Ghi rõ phạm vi chưa kiểm |
| **Accepted risk** | Rủi ro thật có quyết định ngoại lệ có thời hạn | Theo quy trình duyệt, không ngụy thành false positive |

Không nên coi **“ZAP không thấy SSRF”** là bằng chứng bác bỏ cảnh báo SAST; có thể DAST không đến được endpoint, không có tài khoản phù hợp hoặc không quan sát được outbound network.

## 11. Xác minh SSRF an toàn bằng test và DAST

SSRF liên quan mạng nội bộ, nên cách xác minh ưu tiên là **môi trường cô lập với dịch vụ giả lập**, không chủ động thử lên mạng thật, metadata thật hoặc hệ thống ngoài quyền.

### 11.1. Chuẩn bị mô hình kiểm thử

- Ứng dụng Spring chạy trên **staging hoặc test container** được phép.
- Một **HTTP stub** tượng trưng cho host được cho phép, với log request nhận được.
- Một **HTTP stub khác** tượng trưng cho host bị cấm; có thể chỉ được dùng làm điểm đếm kết nối trong mạng test.
- Một URL stub hợp lệ trả HTTP **302** tới stub bị cấm để kiểm redirect.
- Network egress policy chỉ cho phép app gửi tới các đích cần thiết; mọi đích khác bị chặn.
- Tài khoản và dữ liệu giả; request/response được che credential khi ghi log.

~~~mermaid
flowchart LR
    T["Test client / ZAP"] --> A["Spring test app"]
    A --> P{"Kiểm URL policy"}
    P -- "Cho phép" --> H["Allowed HTTP stub"]
    P -- "Chặn" --> X["Không có outbound request"]
    H -. "HTTP 302" .-> R["Redirect guard"]
    R -- "Đích cấm" --> X
    N["Egress policy"] -. "Giới hạn đường ra" .-> A
~~~

Mấu chốt là kiểm **request outbound thực sự**, không chỉ status của API: trả 400 chưa chứng minh không có kết nối nếu ứng dụng đã thử kết nối rồi mới xử lý lỗi.

### 11.2. Ma trận test tối thiểu

| Input hoặc tình huống | Kỳ vọng | Bằng chứng cần thu |
|---|---|---|
| Định danh hợp lệ, host cấu hình sẵn | Cho phép | Stub hợp lệ nhận một request đúng path |
| URL tùy ý khác allowlist | Từ chối | Stub bị cấm nhận **0 request** |
| Host giả có hậu tố gần giống | Từ chối | Không có kết nối outbound |
| URL dùng scheme không cho phép | Từ chối | Không có kết nối outbound |
| Port không được duyệt | Từ chối | Không có kết nối outbound |
| Userinfo/host nhập nhằng | Từ chối | Parse đúng host và chặn |
| Host trả redirect tới host bị cấm | Không follow | Stub đích redirect nhận **0 request** |
| Chuỗi redirect vượt giới hạn | Dừng | Log số hop, không có request ngoài scope |
| Host hợp lệ phân giải thành IP không được phép | Chặn ở kết nối | Egress/transport log xác nhận không có kết nối |
| Host thuộc mạng nội bộ được cấp quyền đặc biệt | Chỉ cho trong scope riêng | Policy cho phép đúng đích, đúng quyền |
| Request lớn hoặc phản hồi chậm | Dừng theo timeout/quota | Không làm cạn tài nguyên service |

Các URL chứa địa chỉ loopback, link-local hoặc metadata dùng làm **test input ở lớp policy hoặc stub cô lập**; không biến chúng thành request thật tới máy chủ/hạ tầng cloud. Khi cần xác minh tình huống DNS rebinding, dùng **DNS/HTTP stub điều khiển được** để tạo kết quả A/AAAA theo kịch bản, không dùng tên miền Internet không thuộc quyền.

### 11.3. DAST và kiểm thử thủ công bổ sung gì?

**OWASP ZAP** có thể giúp kiểm tra endpoint HTTP, thu thập request/response, xác thực và phân luồng theo role trên staging. Tuy nhiên, ZAP chỉ nhìn được **lưu lượng inbound tới ứng dụng và phản hồi** trừ khi có tích hợp quan sát outbound. Để xác minh SSRF, cần ghép bằng chứng ZAP với **HTTP stub/egress logs** cho biết server đã cố kết nối đi đâu.

Nếu ZAP phát hiện một request có tham số **url**, đó chỉ là điểm bắt đầu. Không được tự chạy active scan lan ra host nằm ngoài quyền; kiểm soát **scope, redirect, tài khoản test, rate limit** ở cả phía scanner và phía ứng dụng.

### 11.4. Mẫu báo cáo finding SSRF

Một báo cáo có thể gồm:

| Trường | Nội dung |
|---|---|
| Finding ID | Quy tắc CodeQL/Semgrep, CWE-918 |
| Code | Commit, file, method, source, sink và call chain |
| Môi trường | Build/staging, phiên bản ứng dụng và HTTP client |
| Bằng chứng | Request đầu vào được phép, kết quả stub/egress đã làm sạch |
| Chính sách bị vi phạm | Host/port/path, redirect hoặc IP không được duyệt |
| Tác động | Đọc dữ liệu, thay đổi trạng thái, kết nối mạng ngoài dự định — chỉ ghi điều đã xác minh |
| Trạng thái | Confirmed, false positive, needs investigation... |
| Bản sửa | Đích server-side, URL guard, DNS/redirect, egress |
| Hồi quy | Test dương tính/âm tính, trạng thái chạy lại SAST/DAST |

Không lưu session token, Authorization header, dữ liệu cá nhân hoặc nội dung trả về từ dịch vụ nhạy cảm trong artifact công khai.

## 12. Đưa SSRF checks vào CI/CD với Semgrep, CodeQL, ZAP

Một pipeline nên phát hiện sớm tại PR và xác minh có kiểm soát sau khi deploy staging:

~~~mermaid
flowchart TD
    A["Pull request Java/Spring"] --> B["Build + unit tests"]
    B --> C["Semgrep rule tests + scan"]
    C --> D["CodeQL java/ssrf"]
    D --> E{"Finding mới vượt ngưỡng?"}
    E -- "Có" --> F["Triage source→sink, sửa, thêm test"]
    F --> A
    E -- "Không" --> G["Deploy staging cô lập"]
    G --> H["Kiểm URL policy và egress"]
    H --> I["ZAP / integration tests với HTTP stub"]
    I --> J{"Có outbound trái policy?"}
    J -- "Có" --> F
    J -- "Không" --> K["Lưu báo cáo, coverage, ngoại lệ"]
    K --> L["Release gate"]
~~~

### 12.1. Các phép kiểm tra theo giai đoạn

| Giai đoạn | Thao tác | Điều kiện đủ tin cậy |
|---|---|---|
| Rule PR | Validate YAML, test **ruleid/ok** | Rule báo ca dương tính, bỏ ca âm tính hợp lý |
| Java PR | Semgrep/CodeQL scan trên commit | Quét đúng module/ngôn ngữ; build/extraction thành công |
| Unit tests | Policy URL thuần túy | Reject host giả, scheme sai, port lạ, path sai |
| Integration tests | HTTP client với mock/stub + redirect | Chứng minh request thật chỉ đến đích được phép |
| Staging DAST | ZAP/thủ công trong scope, egress log | Đúng account, endpoint, không chạm dịch vụ khác |
| Release gate | Findings đã triage và coverage gap | Không dùng scan lỗi hoặc chưa đủ phạm vi làm PASS |

### 12.2. Lệnh Semgrep minh họa

Giả sử đội đã lưu rule và fixture ở thư mục riêng, môi trường có Semgrep CLI:

~~~bash
semgrep --validate --config rules/java-servlet-input-to-resttemplate-ssrf.yml
semgrep --test rules/
semgrep scan --config rules/ --json \
  --output semgrep-ssrf.json src/
~~~

Cấu hình **exit status**, ngưỡng severity và cách xử lý finding cần theo chính sách CI của nhóm. Việc tạo báo cáo JSON không tự chứng minh job kiểm tra thành công; lưu cả trạng thái thực thi, version scanner và số file thực sự được phân tích.

### 12.3. Chạy CodeQL Java có chủ đích

Khi cấu hình CodeQL code scanning cho Java/Kotlin, cần:

1. Chọn module/language có backend thực sự tạo outbound request.
2. Bảo đảm quá trình build/extraction phù hợp để cơ sở dữ liệu CodeQL chứa code cần kiểm.
3. Xác nhận truy vấn **java/ssrf** trong query suite đang sử dụng; ghi version CodeQL và suite.
4. Review đường source–sink cùng cấu hình request factory/connector và allowlist/redirect.
5. Không coi kết quả rỗng là PASS nếu có lỗi build, skipped file hoặc model thiếu.
6. Khi nâng version, kiểm regression vì source/sink model có thể thay đổi, đặc biệt đối với WebClient/RestClient.

### 12.4. Đặt quality gate theo bằng chứng

- Chặn PR đối với **finding SSRF mới, có mức tin cậy và tác động vượt ngưỡng** theo chính sách.
- Với finding khó xác minh, yêu cầu review code và test đúng luồng thay vì tự động tắt rule.
- Tách **scanner failed/incomplete** khỏi “scanner thành công, không có finding”.
- Lưu lý do cho ngoại lệ có thời hạn, người phụ trách và điều kiện xem xét lại.
- Theo dõi số **true positive, false positive, false negative** và **coverage gap** khi nâng library hoặc đổi HTTP client.
- Bổ sung test khi thay request factory, service mesh, DNS resolver hoặc redirect policy; đây là thay đổi có thể ảnh hưởng hành vi dù code xử lý input không đổi.

## 13. Bài tập thực hành và lời giải

### Bài A — Nhận diện source, sink

~~~java
@GetMapping("/health/remote")
String check(@RequestParam String url) {
    return restTemplate.getForEntity(url, String.class).getBody();
}
~~~

**Câu hỏi:** source, sink và nguy cơ?

**Lời giải:** **@RequestParam url** là dữ liệu người gọi điều khiển, **getForEntity(url, ...)** là sink HTTP. Nếu không có ranh giới chặn đích ở tầng khác, có nguy cơ SSRF. Kiểm thêm caller, redirect, DNS/egress và quyền gọi endpoint.

### Bài B — Phân biệt URL do server quyết định

~~~java
@GetMapping("/catalog/{sku}")
String item(@PathVariable String sku) {
    return restTemplate.getForObject(
        "https://catalog.staging.example.test/items/{sku}",
        String.class,
        sku
    );
}
~~~

**Câu hỏi:** có thể kết luận SSRF chỉ vì sku do người dùng nhập?

**Lời giải:** Không. Host được viết cố định trong template URL và sku đi qua biến path, nên nguy cơ điều khiển **host outbound** thấp hơn nhiều so với URL tự do. Tuy nhiên phải xem encoding/path, chính sách endpoint, redirect và kết nối thực tế. Đừng nhầm “không tìm thấy SSRF qua host” với “mọi hành vi của endpoint đều an toàn”.

### Bài C — Allowlist chưa đủ

~~~java
URI uri = UrlPolicy.precheck(userSuppliedUrl);
return restTemplate.getForObject(uri, String.class);
~~~

**Câu hỏi:** chỉ cần precheck như phần 6.1 là đủ chưa?

**Lời giải:** Chưa. Cần kiểm DNS A/AAAA và kết nối tới địa chỉ đã kiểm, xử lý redirect từng hop hoặc tắt follow, giới hạn egress và cấu hình client. Nếu RestTemplate tự resolve lại sau precheck, vẫn có rủi ro TOCTOU/DNS rebinding.

### Bài D — Truy vấn CodeQL báo nhưng test ZAP chưa thấy lỗi

**Câu hỏi:** nên đóng finding không?

**Lời giải:** Không vội. Xem ZAP đã vào đúng endpoint, role, điều kiện nhánh chưa; xem sink có gửi request thật không và có log egress không. Nếu việc kết nối bị chặn chính xác bởi policy có bằng chứng, cân nhắc false positive/mitigated theo quy trình; nếu thiếu độ phủ, giữ **needs investigation**.

### Bài E — Viết hai ca test bổ sung cho Semgrep

**Yêu cầu:** tạo một ca **source từ request body qua service** tới WebClient.uri(...) và một ca **URL do enum server-side chọn**, sau đó đánh giá quy tắc hiện tại.

**Gợi ý:** rule hiện tại chỉ nhận **getParameter** và ba sink RestTemplate, nên ca WebClient có thể không báo: đây là **coverage gap**, cần rule/model mới. Ca enum server-side không nên báo nếu không có đường taint tới host. Viết test regression riêng để tránh mở rộng quá mức tạo false positive.

## 14. Các ngộ nhận thường gặp

| Nhận định | Cách hiểu đúng |
|---|---|
| “Có HTTP client trong code thì chắc chắn có SSRF.” | Cần source chưa tin cậy có khả năng điều khiển outbound target. |
| “Chỉ cần URL bắt đầu bằng https://.” | HTTPS bảo vệ kênh, không quyết định host/port/path có được phép không. |
| “contains("trusted.test") là đủ để allowlist.” | Cần parse và so hostname chính xác, không so chuỗi con. |
| “Đã kiểm host thì không còn SSRF.” | Redirect, DNS rebinding, kết nối IP và egress vẫn có thể thay đích. |
| “Chặn mọi private IP giải quyết mọi use case.” | Dịch vụ nội bộ được cấp quyền có thể dùng private IP; phải thiết kế policy theo mục tiêu và enforcement. |
| “Có baseUrl cố định nên URI khác không thể thay host.” | Absolute URI hoặc cấu hình client khác có thể thay đổi đích; cần kiểm thực tế. |
| “URI.create(...) là request mạng.” | Đây là thao tác tạo URI; cần lần tới bước send/retrieve/openConnection. |
| “CodeQL java/ssrf luôn phát hiện mọi WebClient.” | Phụ thuộc version, source/sink model, query suite và cách xây request. |
| “Semgrep rule không báo nghĩa là không có SSRF.” | Có thể thiếu source, sink, propagation hoặc phân tích xuyên hàm. |
| “ZAP không tái hiện được nghĩa SAST false positive.” | Có thể ZAP thiếu role, endpoint, trạng thái hoặc không có outbound log. |
| “Disable redirect đủ để an toàn.” | Đó chỉ là một lớp; còn host allowlist, DNS, port, transport và egress. |
| “Scan vượt scope một chút để chứng minh lỗ hổng.” | Không phù hợp; dùng stub và staging được cấp phép để có bằng chứng. |

## 15. Câu hỏi tự đánh giá

**Câu 1.** Dữ liệu đi từ **@RequestParam url** qua service tới **RestClient.get().uri(url)**. Đó có phải finding cần điều tra không?

**Đáp án:** Có. Luồng cho thấy nguồn bên ngoài ảnh hưởng đích của HTTP client. Kiểm chính sách đích, request thực tế, redirect và network egress để xác minh.

**Câu 2.** Vì sao **new URL(raw)** hoặc **URI.create(raw)** chưa đủ làm sink xác nhận đã có request?

**Đáp án:** Chúng có thể chỉ tạo đối tượng biểu diễn URL/URI. Cần lần tới bước mở kết nối/gửi request hoặc API client thực sự tiêu thụ đối tượng đó.

**Câu 3.** Một host nằm trong allowlist nhưng DNS trả địa chỉ nội bộ không được cấp phép. Có được kết nối không?

**Đáp án:** Không. Cần chính sách IP theo kết quả phân giải và bảo đảm transport kết nối đúng địa chỉ đã được kiểm, kết hợp egress enforcement.

**Câu 4.** Một URL ngoài có thể redirect tới host nội bộ trong một hop. Chỉ đặt giới hạn redirect tối đa bằng 2 đã an toàn chưa?

**Đáp án:** Chưa. Phải kiểm lại từng hop hoặc tắt auto-follow. Giới hạn số hop không giới hạn đích.

**Câu 5.** Quy tắc Semgrep chỉ kiểm **getParameter → getForObject** có bắt được webhook URL lấy từ database rồi được WebClient gọi không?

**Đáp án:** Không thể khẳng định; source và sink ấy không nằm trong phạm vi quy tắc mẫu. Cần mô hình riêng và kiểm regression.

**Câu 6.** Khi nào chọn SAST, DAST hoặc cả hai để kiểm SSRF?

**Đáp án:** Dùng SAST sớm để tìm luồng source→HTTP client trong mã. Dùng DAST/test tích hợp trên staging cô lập để xác minh request outbound, redirect, DNS/egress và hành vi runtime. Kết hợp cả hai khi có mã nguồn và môi trường thử nghiệm được cấp phép.

**Câu 7.** Đâu là hướng sửa ưu tiên nếu nghiệp vụ chỉ cần tải sản phẩm theo SKU?

**Đáp án:** Giữ host upstream trong cấu hình server, nhận SKU có giới hạn, xây URI path/query có cấu trúc, không tự follow redirect và chặn network ngoài đích được duyệt.

## Tài liệu tham khảo

- [OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlist, DNS pinning/TOCTOU, redirect và defense in depth.
- [MITRE CWE-918](https://cwe.mitre.org/data/definitions/918.html) — định nghĩa SSRF và các hệ quả bảo mật.
- [CodeQL — Server-side request forgery (Java, java/ssrf)](https://codeql.github.com/codeql-query-help/java/java-ssrf/) — query ID, mô hình finding và cách phòng vệ.
- [CodeQL CLI 2.26.1 changelog](https://codeql.github.com/docs/codeql-overview/codeql-changelog/codeql-cli-2.26.1/) — cập nhật mô hình SSRF sink cho WebClient.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, WebClient, RestTemplate và Client Request Factories.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html) — cấu hình HTTP clients và redirect theo phiên bản hỗ trợ.
- [Semgrep — Taint Analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — source, sink, sanitizer và taint rule.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST, cấu hình scope và xác minh HTTP trên môi trường được cấp phép.

**Ghi nhớ:** phát hiện SSRF đòi hỏi nhìn **nguồn dữ liệu ảnh hưởng tới đích**, **bước thực hiện kết nối** và **các lớp policy hoạt động tại runtime**. Một URL hợp lệ về cú pháp hoặc một hostname nằm trong allowlist vẫn có thể dẫn tới đích ngoài quyền qua redirect/DNS. Trong Java/Spring, ưu tiên **đích cấu hình server-side**, dùng Semgrep/CodeQL để tìm đường dữ liệu đáng ngờ, dùng test stub và ZAP trên staging để xác minh, rồi duy trì kiểm tra đó trong CI/CD.
