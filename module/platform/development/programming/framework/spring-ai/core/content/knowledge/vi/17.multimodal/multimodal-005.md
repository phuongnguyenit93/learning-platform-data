# Đa phương thức

## Kiểm tra dung lượng, định dạng và quyền truy cập dữ liệu

Khi gửi ảnh, PDF, âm thanh hoặc video cho mô hình đa phương thức, ứng dụng phải kiểm tra dữ liệu trước khi đưa nó vào prompt. Một tệp có thể quá lớn, sai định dạng, bị hỏng, chứa nội dung độc hại hoặc thuộc về người dùng khác. Nếu chỉ dựa vào tên tệp hay `Content-Type` do trình duyệt gửi lên, ứng dụng có thể gửi dữ liệu không phù hợp đến provider, phát sinh chi phí lớn hoặc làm lộ thông tin.

Trong Spring AI, message của người dùng có thể chứa văn bản cùng media. `Media` biểu diễn loại nội dung và `Resource` cung cấp dữ liệu cho tích hợp model. Các abstraction này giúp tạo prompt đa phương thức, nhưng không thay thế bước kiểm tra tệp và phân quyền của ứng dụng. Hãy xác thực request, kiểm tra kích thước và định dạng thực tế, xác minh người dùng có quyền đọc đối tượng, sau đó mới tạo `UserMessage`.

```mermaid
flowchart TD
    A[Người dùng gửi media] --> B[Xác thực request và user/tenant]
    B --> C[Giới hạn request và kích thước tệp]
    C --> D[Đưa tệp vào vùng quarantine]
    D --> E[Phát hiện MIME từ nội dung]
    E --> F[Kiểm tra signature và giải mã an toàn]
    F --> G[Kiểm tra dimensions/pages/duration]
    G --> H[Quét malware và kiểm tra chính sách]
    H --> I[Kiểm tra quyền truy cập đối tượng]
    I --> J{Tất cả kiểm tra đạt?}
    J -->|Không| K[Từ chối và ghi nhận lý do]
    J -->|Có| L[Tạo Resource đã được kiểm duyệt]
    L --> M[UserMessage + Media]
    M --> N[ChatClient / ChatModel]
```

### 1. Vì sao phải kiểm tra media trước khi gọi model?

Media đầu vào ảnh hưởng đến cả tính đúng đắn, an toàn và chi phí của request:

- **Dung lượng:** tệp quá lớn làm tăng bộ nhớ, băng thông, thời gian tải lên và có thể vượt giới hạn của provider.
- **Định dạng:** phần mở rộng `.png` không chứng minh nội dung là PNG; header MIME do client gửi cũng có thể bị giả mạo.
- **Khả năng giải mã:** tệp có thể bị hỏng, mã hóa không hỗ trợ hoặc chứa cấu trúc gây tiêu thụ tài nguyên bất thường.
- **Kích thước nội dung:** ảnh có thể có độ phân giải rất lớn; PDF có thể có hàng nghìn trang; audio/video có thể kéo dài nhiều giờ.
- **Quyền truy cập:** người dùng có thể gửi ID tệp của tenant khác hoặc URL trỏ đến dữ liệu riêng tư.
- **Chi phí model:** ảnh độ phân giải cao, nhiều trang và media dài có thể tiêu thụ nhiều token hoặc đơn vị xử lý hơn văn bản ngắn.

Kiểm tra sớm giúp từ chối dữ liệu không hợp lệ trước khi tạo prompt hoặc gửi request tính phí. Đồng thời, ứng dụng có thể trả lỗi cụ thể cho người dùng và ghi nhận nguyên nhân ở phía server.

### 2. Xác định giới hạn cho từng loại media

Không nên dùng một giới hạn chung cho mọi loại tệp. Chính sách cần dựa trên năng lực của ứng dụng, model, provider, cách lưu trữ và trải nghiệm người dùng.

| Loại media | Kiểm tra dung lượng | Kiểm tra nội dung bổ sung |
| --- | --- | --- |
| Ảnh | Số byte tối đa | MIME thực tế, chiều rộng/cao, tổng pixel, số frame nếu ảnh động |
| PDF | Số byte tối đa | Số trang, kích thước trang, mã hóa, khả năng trích xuất hoặc render |
| Audio | Số byte tối đa | Codec, sample rate, số kênh, thời lượng, bitrate |
| Video | Số byte tối đa | Container, codec, thời lượng, độ phân giải, frame rate, số frame cần lấy |
| Tài liệu văn bản | Số byte tối đa | Encoding, số trang/đoạn, loại nội dung nhúng và giới hạn trích xuất |

Các giới hạn ví dụ để bắt đầu thiết kế có thể là ảnh 10 MB, PDF 20 MB, audio 25 MB và video 50 MB; đây chỉ là giá trị minh họa, không phải giới hạn chung của Spring AI hay mọi provider. Trước khi triển khai, cần kiểm tra giới hạn API của model đang dùng và thử với tải thực tế. Nếu provider cho phép tệp lớn hơn, ứng dụng vẫn có thể đặt giới hạn thấp hơn theo ngân sách và chính sách bảo mật.

Giới hạn cần được kiểm tra ở nhiều tầng: reverse proxy/ingress, web server, framework multipart hoặc WebFlux, rồi đến service nghiệp vụ. Nếu chỉ kiểm tra trong service, server có thể đã phải nhận và buffer một request quá lớn trước khi từ chối.

### 3. Giới hạn upload ở tầng HTTP

Với Spring MVC, có thể đặt giới hạn multipart trong cấu hình Spring Boot:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

`max-file-size` giới hạn một phần tệp; `max-request-size` giới hạn tổng request multipart. Các giá trị trên chỉ là ví dụ cho một endpoint nhận ảnh đơn giản. Nếu request có nhiều tệp hoặc metadata, tổng request cần lớn hơn giới hạn của một tệp nhưng vẫn phải nằm trong ngân sách hệ thống.

Với WebFlux, cần cấu hình giới hạn bộ nhớ và cách xử lý multipart/DataBuffer phù hợp với phiên bản Spring Boot, codec và hạ tầng đang dùng. Không áp dụng thuộc tính `spring.servlet.multipart.*` cho ứng dụng WebFlux rồi giả định nó kiểm soát upload. Cần kiểm tra cả giới hạn của reverse proxy và gateway.

Trong controller, kiểm tra sơ bộ trước khi gọi service:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.multipart.MultipartFile;

@PostMapping("/images")
public ImageAnalysisReply analyze(
        @RequestPart("file") MultipartFile file,
        Authentication authentication) {

    if (file.isEmpty()) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Tệp ảnh không được để trống.");
    }

    if (file.getSize() > MAX_IMAGE_BYTES) {
        throw new ResponseStatusException(
            HttpStatus.PAYLOAD_TOO_LARGE, "Tệp ảnh vượt giới hạn cho phép.");
    }

    return imageService.analyze(file, authentication);
}
```

Đây mới là kiểm tra đầu vào ban đầu. Service vẫn cần xác minh MIME, signature, khả năng giải mã và quyền truy cập. Giới hạn ở controller cũng không thay thế giới hạn request ở proxy hoặc container.

### 4. Không tin phần mở rộng và Content-Type do client gửi

Tên tệp và MIME do trình duyệt gửi là dữ liệu do client kiểm soát:

- `invoice.png` có thể chứa HTML, executable hoặc dữ liệu nhị phân khác.
- Header `Content-Type: image/png` có thể được đặt tùy ý.
- Tệp không có phần mở rộng vẫn có thể là ảnh hợp lệ.
- Một tệp có thể chứa định dạng polyglot được nhiều parser diễn giải khác nhau.

Vì vậy, nên kết hợp nhiều kiểm tra:

1. Kiểm tra phần mở rộng theo allowlist nếu sản phẩm yêu cầu tên tệp có phần mở rộng.
2. Phát hiện MIME từ nội dung bằng thư viện nhận diện định dạng hoặc file signature.
3. Kiểm tra magic bytes/header phù hợp với loại tệp dự kiến.
4. Thử parse/giải mã bằng parser phù hợp trong môi trường có giới hạn tài nguyên.
5. Kiểm tra metadata và các giới hạn riêng của loại media.

Không dùng một kiểm tra đơn lẻ làm bằng chứng tuyệt đối. Magic bytes có thể bị giả mạo; parser có thể có lỗ hổng; MIME được nhận diện vẫn chưa chứng minh tệp an toàn. Với nội dung tải lên từ người dùng, cần cân nhắc quét malware và xử lý trong vùng quarantine trước khi cho phép dùng.

### 5. Dùng allowlist MIME và kiểm tra chữ ký tệp

Nên xác định rõ các MIME được phép cho từng chức năng. Ví dụ chức năng phân tích ảnh chỉ chấp nhận một số định dạng raster:

```java
import java.util.Set;

private static final Set<String> ALLOWED_IMAGE_TYPES = Set.of(
    "image/jpeg",
    "image/png",
    "image/webp"
);
```

Không nên cho phép mọi loại MIME chỉ vì provider có thể nhận media. Một ứng dụng chỉ cần phân tích ảnh sản phẩm không có lý do nhận SVG, HTML, executable hoặc archive. Nếu cần PDF hoặc audio, tạo policy riêng với parser và giới hạn tương ứng.

Có thể định nghĩa abstraction để nhận diện nội dung:

```java
import java.io.IOException;
import java.io.InputStream;
import java.time.Duration;

public interface MediaInspector {
    DetectedMedia inspect(InputStream content) throws IOException;
}

public record DetectedMedia(
    String mimeType,
    long sizeBytes,
    long width,
    long height,
    long pageCount,
    Duration duration
) {}
```

`MediaInspector` và `DetectedMedia` là kiểu do ứng dụng định nghĩa, không phải API Spring AI. Phần triển khai có thể dùng Apache Tika để nhận diện MIME, parser ảnh/PDF/audio/video chuyên dụng để kiểm tra cấu trúc và công cụ quét malware theo hạ tầng. Cần đặt giới hạn thời gian, bộ nhớ và số lượng byte đọc cho từng inspector.

Không nên đọc một tệp không giới hạn vào `byte[]` chỉ để nhận diện MIME. Với tệp lớn, hãy stream vào vùng quarantine hoặc file tạm có quota, kiểm tra số byte thực tế trong quá trình ghi và chỉ chuyển sang vùng đã duyệt sau khi mọi bước thành công.

### 6. Kiểm tra khả năng giải mã và kích thước thực tế

Một ảnh có thể chỉ vài MB nhưng giải mã thành hàng trăm triệu pixel, tiêu thụ bộ nhớ lớn. PDF nhỏ có thể chứa rất nhiều trang hoặc ảnh nhúng có kích thước cao. Audio/video có thể có thời lượng dài dù bitrate thấp.

Đối với ảnh, nên kiểm tra:

- Định dạng có được decoder của ứng dụng và model hỗ trợ không.
- Chiều rộng, chiều cao và tổng số pixel có nằm trong giới hạn không.
- Ảnh động có bao nhiêu frame và ứng dụng có thực sự cần xử lý animation không.
- Metadata EXIF có chứa vị trí hoặc thông tin cá nhân cần loại bỏ không.
- Tệp có giải mã được hoàn chỉnh không; có lỗi checksum hoặc cấu trúc bất thường không.

Đối với PDF:

- Số trang tối đa và tổng số trang sau khi render.
- Tệp có mật khẩu hoặc mã hóa không; ứng dụng có được phép xử lý không.
- Có form, annotation, tệp đính kèm hoặc nội dung nhúng cần bỏ qua không.
- Parser có thể trích xuất text hay cần render trang thành ảnh.
- Kích thước trang và độ phân giải render có vượt giới hạn không.

Đối với audio/video:

- Codec, container và sample rate có được pipeline hỗ trợ không.
- Thời lượng có vượt giới hạn nghiệp vụ hoặc model không.
- Video cần lấy toàn bộ frame hay chỉ các frame đại diện theo khoảng thời gian.
- Có cần chuyển đổi âm thanh/video sang định dạng provider hỗ trợ không.
- Quá trình chuyển mã có được giới hạn CPU, bộ nhớ và thời gian không.

### 7. Chuẩn hóa media trước khi gửi provider

Sau khi kiểm tra, ứng dụng có thể chuẩn hóa media để phù hợp với model:

- Chuyển ảnh sang JPEG hoặc PNG phù hợp, đồng thời giới hạn kích thước pixel.
- Xoay ảnh theo EXIF orientation rồi loại bỏ metadata không cần thiết.
- Render một tập trang PDF được phép thành ảnh hoặc trích xuất text theo chính sách.
- Chuyển audio sang codec/sample rate được provider hỗ trợ.
- Lấy frame video theo chiến lược lấy mẫu có giới hạn.
- Loại bỏ metadata, track hoặc attachment không cần thiết.

Chuẩn hóa phải giữ nguyên ý nghĩa cần phân tích. Không tự giảm chất lượng đến mức mất chi tiết quan trọng như chữ nhỏ trên hóa đơn hoặc số serial. Nếu phải resize/crop, lưu lại metadata transform và thông báo giới hạn khi nó có thể ảnh hưởng kết quả.

Không thực thi parser hoặc converter trên tệp chưa được kiểm tra trong cùng process có quyền cao mà không có giới hạn. Với loại tệp phức tạp, dùng worker/process cô lập, giới hạn CPU, bộ nhớ, thời gian và quyền truy cập filesystem.

### 8. Kiểm tra quyền truy cập dữ liệu trước khi tạo Resource

Một tệp hợp lệ về định dạng vẫn có thể không thuộc quyền của người gửi request. Khi người dùng truyền `fileId`, `documentId` hoặc URL, ứng dụng phải xác định đối tượng đó và kiểm tra quyền đọc theo user, tenant, project hoặc conversation.

Quy trình authorization nên diễn ra trước khi tải nội dung hoặc tạo `Resource`:

1. Xác thực danh tính người gọi.
2. Tra cứu metadata của tệp bằng ID nội bộ.
3. Kiểm tra tenant/owner và quyền đọc đối tượng.
4. Kiểm tra trạng thái tệp đã qua quarantine và được duyệt chưa.
5. Tạo resource giới hạn đúng đối tượng và thời gian sử dụng.
6. Chỉ đưa nội dung đã được cấp quyền vào prompt.

Không dựa vào việc client biết UUID hoặc tên tệp để kết luận họ có quyền truy cập. Đây là lỗi IDOR (Insecure Direct Object Reference) thường gặp: người dùng thay ID trong request để đọc tệp của người khác. Truy vấn dữ liệu nên gắn điều kiện tenant/user ngay từ database hoặc storage policy, thay vì tải object rồi mới kiểm tra sau.

Ví dụ service kiểm tra quyền trước khi lấy resource:

```java
public Resource loadAuthorizedMedia(String mediaId, UserPrincipal user) {
    MediaRecord record = mediaRepository
        .findReadableByIdAndTenant(mediaId, user.tenantId())
        .orElseThrow(() -> new AccessDeniedException(
            "Không có quyền truy cập media này."));

    if (record.status() != MediaStatus.APPROVED) {
        throw new IllegalStateException("Media chưa được duyệt để xử lý.");
    }

    return mediaStorage.getResource(record.storageKey());
}
```

`MediaRecord`, `MediaRepository`, `MediaStorage` và `UserPrincipal` là thành phần minh họa thuộc ứng dụng. Điều kiện `tenantId` phải được áp dụng trong truy vấn có thẩm quyền; không chỉ dựa vào giá trị do client gửi. Thông báo lỗi cho client có thể dùng chung cho không tồn tại và không có quyền để tránh tiết lộ sự tồn tại của tệp.

### 9. Không tải URL tùy ý từ người dùng

Một số API hoặc provider cho phép tham chiếu media bằng URL. Nếu server tự tải URL do người dùng gửi, ứng dụng có thể bị SSRF: kẻ tấn công yêu cầu server truy cập địa chỉ nội bộ, metadata service hoặc hệ thống quản trị.

Ưu tiên lấy media từ storage đã được ứng dụng quản lý. Nếu nghiệp vụ bắt buộc nhận URL:

- Chỉ cho phép scheme `https` và host trong allowlist khi có thể.
- Chặn địa chỉ loopback, private, link-local, multicast và dải dành riêng.
- Kiểm tra DNS resolution và địa chỉ IP đích; chống DNS rebinding.
- Không tự động theo redirect sang host không được phép.
- Giới hạn timeout, số redirect, dung lượng tải và thời gian đọc.
- Không gửi credential nội bộ hoặc cookie của server đến URL ngoài.
- Kiểm tra MIME và nội dung sau khi tải như với upload thông thường.

Không dùng `new UrlResource(userSuppliedUrl)` hoặc HTTP client mặc định rồi tin rằng URL đó an toàn. Việc validate chuỗi URL trước khi tải chưa đủ vì địa chỉ DNS có thể trỏ đến IP nội bộ hoặc thay đổi giữa các lần kiểm tra.

### 10. Tạo UserMessage có media trong Spring AI

Sau khi tệp đã được kiểm tra và người dùng được phép truy cập, có thể thêm media vào `UserMessage`. Ví dụ dưới đây gửi một ảnh PNG đã được ứng dụng duyệt:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.content.Media;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

Resource approvedImage = mediaService.loadAuthorizedImage(mediaId, currentUser);

UserMessage userMessage = new UserMessage(
    "Hãy mô tả sản phẩm trong ảnh và đọc nhãn nếu có.",
    List.of(new Media(MimeTypeUtils.IMAGE_PNG, approvedImage))
);

Prompt prompt = new Prompt(List.of(userMessage));
ChatResponse response = chatModel.call(prompt);
```

Ví dụ minh họa API `Media` và `UserMessage` của Spring AI; hãy đối chiếu constructor/import với release train đang dùng. `approvedImage` phải là `Resource` do service nội bộ tạo sau authorization và validation, không phải đường dẫn tùy ý do client cung cấp.

Nếu MIME thực tế là JPEG hoặc WebP, hãy dùng đúng `MimeType` sau khi đã xác minh và kiểm tra provider/model hỗ trợ. Không khai báo `IMAGE_PNG` chỉ để ép một tệp không phải PNG được chấp nhận. Với PDF, audio hoặc video, cần kiểm tra khả năng của provider starter và model; việc `Media` biểu diễn được một MIME type không đồng nghĩa model đích có thể xử lý loại đó.

### 11. Quyền truy cập khi dùng URL hoặc signed URL

Nếu provider yêu cầu URL thay vì nội dung inline, signed URL có thể giúp cấp quyền tạm thời cho đúng object. Cần áp dụng:

- URL chỉ trỏ đến một object cụ thể, quyền chỉ đọc và thời hạn ngắn.
- Không chứa quyền truy cập rộng đến bucket/container hoặc thư mục.
- Không dùng URL của object thuộc tenant khác.
- Không ghi signed URL đầy đủ vào log, analytics hoặc thông báo lỗi.
- Có thể thu hồi hoặc hết hạn sau khi provider tải xong.
- Kiểm tra provider có thể truy cập URL từ mạng bên ngoài hay cần upload qua API riêng.

Signed URL là bearer token: bất kỳ ai có URL trong thời hạn hiệu lực có thể sử dụng quyền được cấp. Không trả signed URL cho frontend nếu chỉ provider server cần truy cập. Nếu provider giữ URL hoặc tải media bất đồng bộ, thời hạn URL phải đủ cho quy trình đó nhưng không nên dài hơn cần thiết.

### 12. Giới hạn theo model và provider

Spring AI chuẩn hóa cách biểu diễn message và media, nhưng khả năng thực tế khác nhau theo provider/model:

| Khả năng | Cần xác minh |
| --- | --- |
| Ảnh | MIME được hỗ trợ, số ảnh mỗi request, kích thước/độ phân giải, cách tính token ảnh |
| PDF | Provider nhận PDF trực tiếp hay cần chuyển trang thành ảnh/text; giới hạn trang và dung lượng |
| Audio | Codec, sample rate, thời lượng, tác vụ transcription hay audio understanding |
| Video | Có hỗ trợ video input trực tiếp không; giới hạn duration, frame rate và cách truyền frame |
| URL media | Provider có tải URL trực tiếp không; loại URL, quyền và thời hạn cần thiết |
| Streaming đa phương thức | Nội dung nào có thể phát theo chunk và metadata nào được giữ |

Giới hạn thay đổi theo model, phiên bản API, khu vực và loại tài khoản. Đọc tài liệu provider cho model cụ thể và kiểm thử trong môi trường tương ứng. Không suy ra rằng mọi model cùng provider có cùng capability.

### 13. Xử lý lỗi và trạng thái media

Nên quản lý vòng đời media theo trạng thái rõ ràng, ví dụ `UPLOADED`, `QUARANTINED`, `VALIDATING`, `APPROVED`, `REJECTED` và `DELETED`. Chỉ `APPROVED` mới được dùng trong prompt.

| Lỗi | Cách xử lý |
| --- | --- |
| Tệp rỗng hoặc vượt giới hạn | Từ chối upload với HTTP 400 hoặc 413 |
| MIME không nằm trong allowlist | Từ chối; ghi nhận loại phát hiện được, không tin MIME client |
| Signature và MIME không khớp | Đưa vào trạng thái rejected/quarantine để điều tra |
| Parser không giải mã được | Từ chối hoặc yêu cầu tải lại định dạng hỗ trợ |
| Quá nhiều pixel/trang/thời lượng | Từ chối hoặc yêu cầu chia nhỏ theo chính sách |
| Malware hoặc nội dung nguy hiểm | Cách ly, không tạo resource cho model |
| Người dùng không có quyền | Trả 403 hoặc 404 theo chính sách, không tải nội dung |
| Provider không hỗ trợ media | Báo lỗi capability hoặc chọn pipeline đã được phê duyệt |
| Provider từ chối do kích thước/format | Ánh xạ lỗi rõ ràng; không retry cùng payload không thay đổi |

Không chuyển tệp sang `APPROVED` chỉ vì quá trình upload thành công. Approval phải xảy ra sau khi tất cả bước kiểm tra đã hoàn tất và có thể truy vết.

### 14. Quan sát, lưu trữ và bảo vệ dữ liệu media

Media có thể chứa khuôn mặt, địa chỉ, hóa đơn, giấy tờ hoặc thông tin sức khỏe. Ứng dụng nên có chính sách rõ về lưu trữ, thời hạn giữ, xóa, mã hóa và sử dụng cho provider:

- Lưu file ở object storage riêng tư, không public bucket.
- Mã hóa khi truyền và khi lưu theo tiêu chuẩn hạ tầng.
- Tách metadata của tệp khỏi nội dung; dùng storage key do server sinh.
- Ghi audit ai upload, ai truy cập, mục đích và thời điểm xử lý.
- Xóa file tạm/quarantine theo TTL và chính sách retention.
- Không ghi nội dung base64, ảnh hoặc signed URL vào log.
- Chỉ gửi media cần thiết đến provider và tuân thủ chính sách dữ liệu của tổ chức.

Metadata quan sát hữu ích gồm media ID nội bộ, MIME phát hiện được, số byte, dimensions/pages/duration, trạng thái kiểm duyệt, tenant, model/provider được chọn và kết quả request. Không ghi dữ liệu nhạy cảm để đạt mục tiêu quan sát; dùng ID và metric đã lọc.

### 15. Kiểm thử pipeline media

Kiểm thử nên bao gồm cả dữ liệu hợp lệ lẫn trường hợp giả mạo:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Ảnh PNG hợp lệ trong giới hạn | Được duyệt và có thể tạo `Media` |
| Đổi tên executable thành `.png` | MIME/signature mismatch; bị từ chối |
| Header khai báo `image/png` nhưng nội dung JPEG | Dùng MIME phát hiện thực tế và xử lý theo allowlist |
| Tệp vượt max size | Bị từ chối trước khi đọc toàn bộ vào bộ nhớ |
| Ảnh có dimensions quá lớn | Bị từ chối hoặc chuẩn hóa trong worker giới hạn tài nguyên |
| PDF quá nhiều trang | Bị từ chối hoặc chia nhỏ theo chính sách |
| Tệp hỏng hoặc parser timeout | Không được đánh dấu `APPROVED` |
| Người dùng đổi media ID sang tenant khác | Authorization từ chối trước khi lấy resource |
| URL trỏ tới localhost/private IP | SSRF policy chặn request |
| Signed URL hết hạn hoặc sai object | Provider không truy cập được; xử lý lỗi mà không mở rộng quyền |
| Provider không hỗ trợ MIME | Không gửi request hoặc trả lỗi capability rõ ràng |

Unit test nên mock `MediaInspector`, storage và authorization để kiểm tra thứ tự xử lý. Integration test cần dùng bộ tệp mẫu an toàn, kích thước giới hạn và model/provider thử nghiệm. Không cần gửi tệp nhạy cảm thật đến provider trong mỗi lần chạy test.

### 16. Checklist trước khi đưa media vào prompt

- [ ] Request được xác thực và gắn với user/tenant hiện tại.
- [ ] Proxy, server và framework có giới hạn request/upload.
- [ ] Tệp không rỗng và nằm trong giới hạn byte.
- [ ] MIME được phát hiện từ nội dung và nằm trong allowlist.
- [ ] Signature/header và parser xác nhận định dạng phù hợp.
- [ ] Dimensions, pages, duration, codec và metadata nằm trong giới hạn.
- [ ] Tệp đã qua quarantine, quét malware và được duyệt.
- [ ] Người dùng có quyền đọc đúng object trước khi tạo Resource.
- [ ] Không tải URL tùy ý hoặc mở đường SSRF.
- [ ] Provider/model hỗ trợ MIME và kích thước media.
- [ ] Chỉ gửi nội dung cần thiết; signed URL có scope và TTL ngắn nếu sử dụng.
- [ ] Log không chứa nội dung media, secret hoặc URL mang quyền truy cập.
- [ ] Có kiểm thử cho tệp giả mạo, quá lớn, hỏng và truy cập trái phép.

### Tóm tắt

Trước khi gửi media cho Spring AI, hãy kiểm tra giới hạn upload ở tầng HTTP, xác định MIME từ nội dung, xác minh signature và khả năng giải mã, kiểm tra dimensions/pages/duration, rồi xác thực quyền đọc đúng object. Chỉ sau khi media được duyệt mới tạo `Resource`, `Media` và `UserMessage`. Spring AI cung cấp abstraction để gửi nội dung đa phương thức đến model; ứng dụng vẫn chịu trách nhiệm về kích thước, định dạng, quyền truy cập, lưu trữ và chính sách dữ liệu. Cách kiểm tra theo từng lớp giúp giảm lỗi provider, hạn chế chi phí và ngăn việc gửi nhầm dữ liệu hoặc dữ liệu không được phép.
