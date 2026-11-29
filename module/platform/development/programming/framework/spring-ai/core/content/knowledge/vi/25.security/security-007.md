# Kiểm soát URL và tệp phương tiện để giảm nguy cơ SSRF

Ứng dụng Spring AI thường nhận hình ảnh, tài liệu hoặc audio từ người dùng để đưa vào model. Dữ liệu có thể được tải lên trực tiếp hoặc được tham chiếu bằng URL. Nếu backend tự truy cập URL do người dùng, model hoặc một tài liệu cung cấp, kẻ tấn công có thể lợi dụng máy chủ ứng dụng làm trung gian truy cập mạng nội bộ. Đây là nhóm rủi ro Server-Side Request Forgery (SSRF).

SSRF có thể xảy ra trước khi Spring AI gọi model: backend tải ảnh, PDF hoặc nội dung từ URL để tạo `Resource` rồi đưa vào `Media`. Rủi ro cũng xuất hiện khi ứng dụng tự tải URL do model trả về, theo redirect đến đích khác hoặc cho phép provider truy cập URL bên ngoài thay mặt ứng dụng. Vì vậy, cần kiểm soát cả URL, quá trình tải và file media trước khi đưa chúng vào pipeline AI.

## 1. SSRF trong ứng dụng tích hợp AI

SSRF xảy ra khi một thành phần phía server thực hiện request đến địa chỉ do nguồn không đáng tin cậy kiểm soát. Nếu không giới hạn đích, backend có thể bị dụ truy cập:

- Dịch vụ nội bộ chỉ có thể truy cập từ mạng máy chủ.
- Endpoint metadata của hạ tầng cloud hoặc môi trường container.
- Giao diện quản trị, database proxy hoặc service discovery không công khai.
- Địa chỉ loopback, private network, link-local hoặc các dải IP đặc biệt.
- Một hostname công khai ban đầu nhưng chuyển hướng hoặc phân giải DNS đến địa chỉ nội bộ.

Trong ứng dụng Spring AI, các đường đi thường gặp gồm:

1. Người dùng gửi URL ảnh và backend tải ảnh về để tạo `Media`.
2. Người dùng gửi URL PDF, audio hoặc video để backend tải và xử lý.
3. Model trả về URL trong nội dung hoặc tool arguments; backend tự động tải URL đó.
4. Một tài liệu retrieval chứa URL và pipeline tự động tải tài nguyên được tham chiếu.
5. Ứng dụng chuyển URL không kiểm tra đến API provider để provider tự tải media.

Không phải cứ dùng Spring AI `Media` là phát sinh SSRF. Rủi ro xuất hiện ở thành phần nào thực sự truy cập URL. Cần xác định rõ backend, proxy, MCP server hay provider là bên tải dữ liệu và áp dụng chính sách tại đúng ranh giới đó.

## 2. Luồng an toàn cho URL và media

Một pipeline nên kiểm tra URL trước khi tạo request mạng và kiểm tra nội dung sau khi tải:

```mermaid
flowchart TD
    A[URL hoặc file từ người dùng] --> B[Xác thực người dùng và quyền]
    B --> C[Kiểm tra URL hoặc upload metadata]
    C --> D{Đích được cho phép?}
    D -->|Không| X[Từ chối]
    D -->|Có| E[Outbound fetch có giới hạn]
    E --> F[Kiểm tra status, redirect, size và MIME]
    F --> G[Kiểm tra magic bytes và giải mã media]
    G --> H[Quét/loại metadata theo chính sách]
    H --> I[Tạo Resource đã xác thực]
    I --> J[Spring AI Media và Prompt]
    J --> K[Model xử lý]
```

Nguyên tắc quan trọng là không để một chuỗi URL đi thẳng từ request vào HTTP client hoặc `ResourceLoader`. URL phải đi qua một thành phần fetch có chính sách rõ ràng; dữ liệu nhận được phải qua kiểm tra định dạng, kích thước và nội dung trước khi chuyển sang model.

## 3. Chỉ cho phép scheme, host và port cần thiết

Nếu use case chỉ cần tải ảnh từ CDN đối tác, hãy cấu hình allowlist host cụ thể. Một chính sách cơ bản thường:

- Chỉ cho phép `https`.
- Chỉ cho phép port mặc định hoặc port được phê duyệt, thường là 443.
- Từ chối URL chứa username/password (`userinfo`).
- Từ chối hostname không có hoặc URL không phải absolute URI.
- Từ chối IP literal nếu use case chỉ cho phép hostname đã phê duyệt.
- So khớp hostname chính xác với allowlist; không dùng kiểm tra chuỗi kiểu `endsWith("example.com")` thiếu ranh giới domain.
- Giới hạn độ dài URL và số lượng URL trong một request.
- Không cho phép scheme như `file:`, `ftp:`, `gopher:` hoặc scheme tùy biến nếu không có nhu cầu và kiểm soát riêng.

Ví dụ, `images.partner.example` có thể được cho phép, còn `images.partner.example.attacker.invalid` phải bị từ chối. Kiểm tra hậu tố chuỗi không đúng ranh giới hostname có thể cho phép domain giả mạo.

## 4. Kiểm tra URL bằng policy ở backend

Có thể đóng gói quy tắc URL thành một component để mọi luồng tải media sử dụng chung:

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Set;

import org.springframework.stereotype.Component;

@Component
class MediaUrlPolicy {

    private static final Set<String> ALLOWED_HOSTS = Set.of(
            "images.partner.example",
            "cdn.example.net"
    );

    URI validate(String rawUrl) {
        if (rawUrl == null || rawUrl.isBlank() || rawUrl.length() > 2048) {
            throw new IllegalArgumentException("URL không hợp lệ.");
        }

        final URI uri;
        try {
            uri = URI.create(rawUrl).normalize();
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("URL không hợp lệ.");
        }

        if (!uri.isAbsolute()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getHost() == null
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URL không được phép.");
        }

        String host;
        try {
            host = IDN.toASCII(uri.getHost(), IDN.USE_STD3_ASCII_RULES)
                    .toLowerCase(Locale.ROOT);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Hostname không hợp lệ.");
        }

        if (host.endsWith(".")) {
            host = host.substring(0, host.length() - 1);
        }

        if (!ALLOWED_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Host không nằm trong allowlist.");
        }

        return uri;
    }
}
```

Danh sách host trong ví dụ là giá trị minh họa; production phải lấy từ cấu hình được quản lý và review. So khớp chính xác sau khi chuẩn hóa IDN giúp tránh nhiều kiểu hostname giả mạo. Không đưa host do người dùng gửi vào allowlist động.

Đoạn code này là một lớp kiểm tra đầu vào, chưa tự giải quyết DNS rebinding hoặc đảm bảo IP mà socket kết nối đến là IP đã được kiểm tra. Cần kết hợp với kiểm soát DNS/egress ở tầng mạng như các phần sau.

## 5. Chặn địa chỉ IP nội bộ và DNS rebinding

Allowlist hostname là lựa chọn tốt nhất khi nghiệp vụ biết trước các domain cần truy cập. Nếu use case phải nhận hostname linh hoạt, cần kiểm tra kết quả DNS và chặn toàn bộ địa chỉ không công khai hoặc không được phép, bao gồm:

- IPv4 private, loopback, link-local, unspecified, multicast, reserved và dải carrier-grade NAT.
- IPv6 loopback, link-local, unique-local, multicast và các dải đặc biệt.
- IPv4-mapped IPv6 hoặc cách biểu diễn địa chỉ có thể vượt qua bộ lọc chỉ kiểm tra IPv4.
- Mọi địa chỉ thuộc mạng nội bộ, VPN, VPC, Kubernetes hoặc dải mạng quản trị của tổ chức.

Không chỉ kiểm tra một địa chỉ DNS đầu tiên. Một hostname có thể trả nhiều bản ghi A/AAAA; cần đánh giá tất cả địa chỉ có thể được sử dụng. Một số API tiện ích như `InetAddress.isSiteLocalAddress()` không bao phủ đầy đủ mọi dải IP đặc biệt và không nên được xem là bộ lọc SSRF hoàn chỉnh.

### DNS rebinding

Trong DNS rebinding, hostname có thể phân giải thành IP công khai khi ứng dụng kiểm tra, nhưng trả IP nội bộ khi HTTP client thực hiện kết nối sau đó. Nếu chỉ gọi DNS để kiểm tra rồi để client tự phân giải lại, có thể xảy ra TOCTOU (time-of-check to time-of-use).

Các biện pháp phù hợp gồm:

1. Ưu tiên allowlist hostname cố định.
2. Dùng outbound proxy hoặc egress gateway có khả năng kiểm tra đích sau phân giải DNS và tại thời điểm kết nối.
3. Chặn ở firewall các dải nội bộ, loopback, link-local, metadata và cổng quản trị.
4. Nếu cần pin IP, bảo đảm TLS vẫn xác minh certificate theo hostname gốc và xử lý đúng SNI/Host header; không tự thay URL bằng IP rồi bỏ xác minh TLS.
5. Kiểm tra lại mọi đích redirect trước khi tạo kết nối tiếp theo.

Không nên tự viết một bộ lọc IP bằng vài điều kiện đơn giản rồi coi đó là lớp bảo vệ duy nhất. Chính sách mạng egress là lớp phòng thủ quan trọng vì nó áp dụng ngay cả khi logic URL trong ứng dụng có lỗi.

## 6. Redirect phải được kiểm soát

Một URL thuộc allowlist có thể trả HTTP redirect đến hostname hoặc IP khác. Nếu HTTP client tự động theo redirect, request thứ hai có thể đi đến đích không được phép.

Đối với media fetch:

- Tắt automatic redirect nếu không thực sự cần.
- Nếu cần hỗ trợ redirect, giới hạn số hop nhỏ và kiểm tra lại scheme, host, port, DNS/IP ở từng hop.
- Không cho redirect từ HTTPS xuống HTTP.
- Không chuyển credential, cookie hoặc header xác thực sang host khác.
- Từ chối redirect đến IP literal, hostname ngoài allowlist hoặc địa chỉ nội bộ.
- Ghi nhận redirect bị chặn dưới dạng metadata, không log URL có token hoặc query nhạy cảm.

Ví dụ cấu hình Reactor Netty để không tự động theo redirect:

```java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient httpClient = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(5));

WebClient mediaWebClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .codecs(codecs -> codecs.defaultCodecs().maxInMemorySize(5 * 1024 * 1024))
        .build();
```

Giới hạn `maxInMemorySize` trong ví dụ là 5 MiB và cần điều chỉnh theo use case. Cấu hình này kiểm soát redirect và bộ nhớ giải mã của codec; nó không thay thế URL allowlist, DNS/egress filtering, kiểm tra status hoặc xác thực nội dung file.

## 7. Giới hạn request tải media

Ngay cả URL hợp lệ cũng có thể trả nội dung quá lớn hoặc phản hồi rất chậm. Một fetcher an toàn cần giới hạn:

| Giới hạn | Mục đích |
| --- | --- |
| Connect timeout | Không chờ vô hạn khi không thiết lập được kết nối |
| Response/read timeout | Hạn chế thời gian chờ dữ liệu |
| Tổng thời gian request | Giới hạn toàn bộ quá trình tải và redirect nếu có |
| Content-Length | Từ chối sớm khi kích thước khai báo vượt ngưỡng |
| Kích thước body thực tế | Bắt trường hợp thiếu/sai Content-Length hoặc transfer chunked |
| Số redirect | Tránh chuỗi redirect dài hoặc vòng lặp |
| Số URL trên request | Tránh một request kích hoạt quá nhiều outbound fetch |
| Concurrent fetches | Bảo vệ connection pool, thread và bộ nhớ |

Không tin `Content-Length` do server từ xa cung cấp. Nó có thể vắng mặt hoặc không phản ánh chính xác số byte thực tế. Phải giới hạn body khi đọc, kể cả với response truyền theo chunk.

Chỉ nhận HTTP status thành công theo chính sách, kiểm tra `Content-Type` và xác minh nội dung byte. Không tự động tải lại nhiều lần khi gặp 403, 404 hoặc định dạng không hỗ trợ; retry chỉ phù hợp với lỗi tạm thời đã xác định.

## 8. Kiểm tra MIME type và nội dung thực tế

Header `Content-Type` hoặc phần mở rộng file không chứng minh nội dung thật. Kẻ tấn công có thể gửi file HTML hoặc dữ liệu tùy ý nhưng khai báo `image/png`.

Trước khi tạo `Media`, backend nên:

1. Đọc MIME type khai báo và đối chiếu với allowlist.
2. Kiểm tra magic bytes hoặc signature bằng thư viện nhận dạng file phù hợp.
3. Giải mã bằng parser/thư viện chuyên dụng để xác minh file thực sự hợp lệ.
4. Kiểm tra kích thước ảnh, số pixel, số frame, thời lượng audio hoặc số trang PDF.
5. Đặt giới hạn cho dữ liệu sau giải nén/giải mã để tránh decompression bomb hoặc image bomb.
6. Quét malware khi loại file và quy trình của hệ thống yêu cầu.
7. Từ chối file hỏng, định dạng không hỗ trợ hoặc file có cấu trúc bất thường.

Ví dụ, một ảnh JPEG 200 KB có thể khai báo kích thước pixel rất lớn khiến thư viện giải mã tiêu thụ nhiều bộ nhớ. Chỉ kiểm tra kích thước file nén là chưa đủ; cần giới hạn kích thước sau giải mã.

## 9. Kiểm soát tệp upload trực tiếp

Upload trực tiếp thường dễ kiểm soát hơn việc tải từ URL tùy ý vì backend nhận byte ngay trong request. Tuy nhiên, file upload vẫn là dữ liệu không tin cậy.

Với Spring Boot, controller có thể nhận `MultipartFile`, nhưng không nên chuyển ngay `getOriginalFilename()` hoặc `getContentType()` thành quyết định tin cậy. Cần:

- Xác thực người dùng và quyền upload.
- Giới hạn request size ở cả reverse proxy/gateway và ứng dụng.
- Kiểm tra byte thực tế, MIME signature và khả năng giải mã.
- Sinh tên file mới ở backend; không dùng tên hoặc path do client kiểm soát làm đường dẫn lưu.
- Lưu file tạm ngoài web root, với quyền filesystem tối thiểu.
- Giới hạn pixel, frame, duration, page count và kích thước sau giải mã.
- Xóa file tạm khi thành công, thất bại, timeout hoặc client hủy.
- Không cho parser xử lý file tùy ý trong tiến trình có quyền truy cập rộng.

Nếu file được lưu lâu dài, dùng object storage với bucket policy, mã hóa, quyền truy cập và thời hạn lưu rõ ràng. URL tải về nên được tạo bởi ứng dụng sau khi xác thực quyền, không phải URL do người dùng cung cấp.

## 10. Chỉ tạo Spring AI Media từ Resource đã kiểm tra

Sau khi dữ liệu đã được tải hoặc upload và xác thực, có thể tạo `Resource` do backend kiểm soát rồi gắn vào `Media`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

byte[] validatedImageBytes = mediaValidationService.validateImage(downloadedBytes);

Resource imageResource = new ByteArrayResource(validatedImageBytes) {
    @Override
    public String getFilename() {
        return "validated-image.png";
    }
};

UserMessage message = new UserMessage(
        "Mô tả những chi tiết quan sát được trong ảnh.",
        List.of(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
);
```

Ví dụ giả định `mediaValidationService` đã kiểm tra signature, giải mã, kích thước và chính sách file. MIME type trong `Media` phải phản ánh định dạng thực tế sau kiểm tra hoặc chuyển đổi. Không gắn `IMAGE_PNG` cho byte JPEG chỉ vì tên file có đuôi `.png`.

Ưu tiên truyền `Resource` từ byte đã kiểm soát hoặc storage nội bộ. Tránh tạo `UrlResource` trực tiếp từ URL người dùng rồi đưa vào model pipeline nếu chưa có fetch policy riêng.

## 11. Nếu provider tự tải URL media

Một số API provider có thể nhận URL ảnh hoặc tài liệu thay vì byte upload. Khi đó, provider sẽ truy cập URL từ hạ tầng của họ. Cần phân biệt:

- Nếu backend tải URL trước rồi gửi byte, backend chịu trách nhiệm SSRF trong bước tải.
- Nếu backend gửi URL để provider tải, cần xác minh provider có hỗ trợ URL đó, quyền truy cập và thời hạn URL; không giả định chính sách SSRF của provider giống ứng dụng.
- Nếu URL chứa chữ ký truy cập (signed URL), URL đó là credential tạm thời; phải giới hạn quyền, thời hạn, object cụ thể và không ghi query string vào log.
- Không gửi URL nội bộ, URL có thể truy cập tài nguyên private hoặc URL chứa thông tin xác thực.

Nếu cần provider tải media, cách an toàn hơn thường là lưu file vào object storage do ứng dụng quản lý rồi tạo signed URL ngắn hạn, chỉ có quyền đọc đúng một object. Chỉ dùng cách này khi provider được phép truy cập storage đó và chính sách dữ liệu cho phép.

## 12. URL do model hoặc tool trả về cũng không đáng tin

Model có thể tạo URL trong câu trả lời, structured output hoặc tool arguments. Nội dung này vẫn là dữ liệu không tin cậy. Không tự động:

- Tải mọi URL mà model đề xuất.
- Dùng URL trong markdown image để render qua backend proxy.
- Mở URL trong server-side browser hoặc HTTP client mà không áp dụng policy.
- Theo redirect hoặc gửi credential đến URL do model tạo.
- Gọi tool `fetch_url` với đích do model tự chọn mà không giới hạn.

Nếu use case cần tải tài nguyên được model tham chiếu, hãy đưa URL qua cùng `MediaUrlPolicy` và fetcher đã kiểm soát. Model không có quyền nới rộng allowlist hoặc thay đổi cấu hình mạng.

## 13. Bảo vệ network egress

Kiểm tra ở tầng ứng dụng nên được bổ sung bằng chính sách mạng:

- Chặn outbound đến loopback, private, link-local, multicast, metadata và dải quản trị không cần thiết.
- Chỉ cho phép ứng dụng kết nối đến proxy hoặc dịch vụ ngoài được phê duyệt.
- Dùng egress proxy để ghi nhận và áp dụng policy tập trung nếu kiến trúc hỗ trợ.
- Tách network segment của dịch vụ AI khỏi database và control plane.
- Không cho tiến trình tải media có quyền truy cập rộng đến service nội bộ.
- Giới hạn DNS resolver và chỉ dùng resolver được tổ chức quản lý.
- Theo dõi outbound destination bất thường và từ chối kết nối ngoài chính sách.

Network policy là lớp phòng thủ bổ sung cho lỗi trong parser, URL validator hoặc thư viện HTTP. Nếu ứng dụng bị khai thác qua một đường tải URL khác, egress firewall vẫn có thể ngăn kết nối đến tài nguyên nội bộ.

## 14. Xử lý lỗi và phản hồi API

Phân loại lỗi theo giai đoạn để client nhận phản hồi phù hợp:

| Lỗi | Phản hồi có thể dùng | Hành động nội bộ |
| --- | --- | --- |
| URL sai scheme/host hoặc ngoài allowlist | `400 Bad Request` hoặc `422 Unprocessable Entity` | Từ chối trước outbound request |
| File upload vượt giới hạn | `413 Payload Too Large` | Hủy xử lý và giải phóng file tạm |
| MIME/định dạng không hỗ trợ | `415 Unsupported Media Type` | Không gọi model |
| Host đích không truy cập được hoặc timeout | `502 Bad Gateway` hoặc trạng thái retry phù hợp | Ghi mã lỗi, không lộ IP nội bộ hoặc DNS chi tiết |
| Nội dung media hỏng | `422 Unprocessable Entity` | Ghi nhận lỗi validation |
| Provider AI từ chối media | Lỗi tích hợp AI đã chuẩn hóa | Kiểm tra capability và định dạng |

Không trả cho người dùng địa chỉ IP nội bộ, kết quả DNS, stack trace, URL signed đầy đủ hoặc thông tin header xác thực. Thông báo bên ngoài nên ngắn gọn; log nội bộ giữ mã lỗi và correlation ID với quyền truy cập hạn chế.

## 15. Kiểm thử SSRF và media validation

Test nên bao phủ cả URL parser, HTTP fetcher, network policy và media decoder:

1. URL `https` đến hostname allowlist hợp lệ được chấp nhận.
2. Scheme không được phép, port lạ, userinfo hoặc URL không hợp lệ bị từ chối.
3. Hostname giả mạo như `allowed.example.attacker.invalid` không vượt qua allowlist.
4. IP loopback, private, link-local, IPv6 local và dải đặc biệt bị chặn.
5. Hostname phân giải nhiều A/AAAA record có một IP không được phép phải bị từ chối.
6. DNS rebinding hoặc thay đổi DNS giữa kiểm tra và kết nối bị ngăn ở tầng egress/pinning.
7. Redirect đến host ngoài allowlist hoặc IP nội bộ bị chặn.
8. Redirect loop hoặc quá số hop bị từ chối.
9. Response không có Content-Length hoặc dùng chunked vẫn bị giới hạn body thực tế.
10. Timeout, body quá lớn, status lỗi và Content-Type sai được xử lý.
11. File khai MIME giả, magic bytes không hợp lệ hoặc parser lỗi bị từ chối.
12. Ảnh có pixel quá lớn, audio quá dài, PDF quá nhiều trang hoặc file nén bất thường bị giới hạn.
13. URL do model/tool tạo phải đi qua cùng policy.
14. Query chứa token hoặc signed URL không xuất hiện trong log.

Có thể dùng mock HTTP server và DNS resolver kiểm thử để mô phỏng redirect, response chậm, record DNS thay đổi và body lớn. Không cần gọi địa chỉ nội bộ thật để kiểm tra chính sách; dùng test double và môi trường cô lập.

## 16. Quan sát mà không làm lộ URL nhạy cảm

Nên ghi nhận metadata đủ để điều tra:

- Correlation ID, use case và user/tenant scope theo định danh đã bảo vệ.
- Scheme, hostname đã chuẩn hóa hoặc nhóm host, không ghi toàn bộ query string.
- Kết quả allowlist, số redirect, thời gian DNS/connect/read và HTTP status.
- Kích thước byte thực tế, MIME đã xác minh, loại media và kết quả giải mã.
- Model/provider đích và trạng thái request AI sau khi media đã qua validation.
- Mã lỗi, timeout, retry và lý do từ chối.

Không log signed URL, token trong query, cookie, API key, nội dung file hoặc transcript nhạy cảm theo mặc định. Nếu cần đối chiếu URL, có thể lưu fingerprint hoặc ID tài nguyên đã khử nhạy cảm thay vì giá trị đầy đủ. Tránh đưa URL hoặc user ID có cardinality cao vào metric label.

## 17. Tự kiểm tra

1. SSRF có thể xuất hiện ở những bước nào trong pipeline multimodal của Spring AI?
2. Vì sao allowlist hostname chính xác an toàn hơn kiểm tra hậu tố chuỗi?
3. DNS rebinding tạo ra khoảng trống nào giữa bước kiểm tra và bước kết nối?
4. Vì sao cần tắt automatic redirect hoặc xác thực lại từng redirect hop?
5. Content-Type và phần mở rộng file không đủ để xác nhận media hợp lệ vì sao?
6. Những giới hạn nào cần áp dụng khi tải media từ URL từ xa?
7. Khi provider tự tải URL, trách nhiệm và rủi ro khác gì so với backend tự tải?
8. Vì sao URL do model hoặc tool tạo vẫn phải qua cùng policy?
9. Network egress policy bổ sung lớp bảo vệ nào cho URL validator trong ứng dụng?

Kiểm soát URL và media là một phần của ranh giới bảo mật khi đưa dữ liệu bên ngoài vào Spring AI. Hãy xác thực scheme/host/port, kiểm soát DNS và redirect, giới hạn outbound request, xác minh byte thực tế trước khi tạo `Media`, và áp dụng egress policy ở tầng mạng. Không để URL do người dùng, tài liệu, tool hoặc model tự quyết định đích mà backend được phép truy cập.
