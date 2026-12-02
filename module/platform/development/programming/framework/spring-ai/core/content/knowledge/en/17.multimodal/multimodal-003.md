# Gửi ảnh từ URL, classpath hoặc dữ liệu tải lên

Spring AI cho phép gửi ảnh cùng câu hỏi văn bản trong một `UserMessage` để mô hình đa phương thức phân tích cả hai loại dữ liệu. API dùng chung là `Media`: đối tượng này mang MIME type và dữ liệu ảnh dưới dạng `Resource`, `URI` hoặc byte array. Nhờ vậy, cùng một luồng `Prompt` và `ChatModel.call(...)` có thể nhận ảnh từ file được đóng gói trong ứng dụng, URL HTTPS hoặc file người dùng tải lên.

Điểm cần chú ý là Spring AI chuẩn hóa cấu trúc message, còn cách gửi ảnh thực tế phụ thuộc provider và model. Một integration có thể gửi URL trực tiếp đến API; integration khác cần nội dung ảnh dưới dạng byte. Model cũng phải hỗ trợ vision và định dạng ảnh được gửi.

## 1. Cấu trúc message có ảnh

Trong Spring AI 2.1, nội dung `UserMessage` là danh sách có thứ tự các `MessagePart`. Văn bản được biểu diễn bằng `TextPart`, còn ảnh được biểu diễn bằng `MediaPart` chứa `Media`.

Các thành phần chính:

| Thành phần | Vai trò |
| --- | --- |
| `UserMessage` | Message đầu vào do người dùng gửi |
| `Media` | Đóng gói MIME type và dữ liệu media |
| `MimeType` | Xác định loại nội dung, ví dụ `image/png` hoặc `image/jpeg` |
| `Resource` | Đại diện nguồn dữ liệu như classpath, file hoặc byte resource |
| `URI` | Tham chiếu đến tài nguyên từ xa, thường là URL HTTPS |
| `MediaPart` | Đưa media vào danh sách part có thứ tự của message |
| `Prompt` | Đóng gói message để gọi model |
| `ChatModel` | Gửi prompt đến model và nhận `ChatResponse` |

Luồng cơ bản:

~~~mermaid
flowchart TD
    A[Ảnh từ nguồn] --> B[Resource / URI / byte array]
    B --> C[Media + MIME type]
    D[Câu hỏi văn bản] --> E[UserMessage]
    C --> E
    E --> F[Prompt]
    F --> G[ChatModel]
    G --> H[Model có vision]
    H --> I[ChatResponse]
    I --> J[Kiểm tra và xử lý câu trả lời]
~~~

Ví dụ đơn giản:

~~~java
Resource image = new ClassPathResource("images/product.png");

Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);

UserMessage userMessage = UserMessage.builder()
    .text("Hãy mô tả sản phẩm trong ảnh.")
    .media(List.of(media))
    .build();

ChatResponse response = chatModel.call(new Prompt(userMessage));
String answer = response.getResult().getOutput().getText();
~~~

Đoạn code trên dùng API đồng bộ. Trong ứng dụng thực tế, cần kiểm tra response, generation và output trước khi lấy text; model có thể từ chối, trả nội dung phi văn bản hoặc không trả generation như mong đợi.

## 2. Chọn đúng MIME type

MIME type cho model biết dữ liệu đính kèm thuộc định dạng nào. Không nên chọn MIME type chỉ dựa vào tên file hoặc phần mở rộng.

| Định dạng | MIME type | Hằng số thường dùng |
| --- | --- | --- |
| PNG | `image/png` | `MimeTypeUtils.IMAGE_PNG` |
| JPEG/JPG | `image/jpeg` | `MimeTypeUtils.IMAGE_JPEG` |
| GIF | `image/gif` | `MimeTypeUtils.IMAGE_GIF` nếu có trong phiên bản Spring Framework |
| WebP | `image/webp` | Có thể tạo bằng `MimeTypeUtils.parseMimeType("image/webp")` |

Ví dụ tạo MIME type:

~~~java
MimeType pngType = MimeTypeUtils.IMAGE_PNG;
MimeType jpegType = MimeTypeUtils.IMAGE_JPEG;
MimeType webpType = MimeTypeUtils.parseMimeType("image/webp");
~~~

MIME type cần khớp với byte thực tế. Nếu byte là JPEG nhưng message khai báo PNG, provider có thể từ chối request hoặc giải mã sai. Với file upload, hãy kiểm tra chữ ký file (magic bytes), khả năng giải mã và MIME type được phép; không tin hoàn toàn vào header Content-Type do trình duyệt gửi.

## 3. Gửi ảnh từ classpath

Classpath resource phù hợp với ảnh mẫu, ảnh minh họa hoặc tài liệu được đóng gói cùng ứng dụng. Ví dụ đặt ảnh tại:

~~~text
src/main/resources/images/product.png
~~~

Sau đó tạo `ClassPathResource`:

~~~java
Resource imageResource = new ClassPathResource("images/product.png");

if (!imageResource.exists()) {
    throw new IllegalArgumentException("Không tìm thấy ảnh mẫu.");
}

Media image = new Media(MimeTypeUtils.IMAGE_PNG, imageResource);

UserMessage message = UserMessage.builder()
    .text("Mô tả màu sắc, hình dạng và các chi tiết nhìn thấy trong ảnh.")
    .media(List.of(image))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

`ClassPathResource` có thể đọc tài nguyên từ thư mục build hoặc từ JAR đã đóng gói. Vì vậy, không nên gọi `getFile()` để giả định classpath resource luôn là một file vật lý. Hãy truyền `Resource` trực tiếp cho `Media` hoặc đọc thành byte array khi integration yêu cầu.

Nếu ảnh nằm ngoài classpath, có thể dùng `FileSystemResource` hoặc `PathResource`. Chỉ đọc đường dẫn do ứng dụng quản lý; không ghép đường dẫn tùy ý từ input người dùng để mở file trên máy chủ.

## 4. Gửi ảnh từ URL HTTPS

Khi ảnh đã được lưu ở một nơi có thể truy cập qua HTTPS, có thể tạo `Media` từ `URI`:

~~~java
URI imageUri = URI.create(
    "https://cdn.example.com/catalog/product-2048.jpg"
);

Media image = new Media(MimeTypeUtils.IMAGE_JPEG, imageUri);

UserMessage message = UserMessage.builder()
    .text("Ảnh này thể hiện sản phẩm gì? Hãy mô tả các đặc điểm quan sát được.")
    .media(List.of(image))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

`Media` trong Spring AI 2.1 có constructor nhận `(MimeType, URI)`. `Media.Builder` cũng hỗ trợ `data(URI)`, `data(URL)` và chuỗi URL. Dùng URI giúp thể hiện rõ rằng dữ liệu là một tham chiếu từ xa.

### 4.1. Điều kiện để URL dùng được

URL cần đáp ứng các điều kiện của provider/model:

- Nên dùng HTTPS và chứng chỉ hợp lệ.
- Tài nguyên phải truy cập được từ hạ tầng provider nếu provider tải ảnh trực tiếp.
- URL ký tạm thời phải còn hiệu lực trong thời gian provider xử lý request.
- Endpoint không được yêu cầu cookie hoặc thông tin đăng nhập của phiên trình duyệt mà provider không có.
- Ảnh phải thuộc định dạng, kích thước và giới hạn mà model hỗ trợ.
- Không truyền URL nội bộ, localhost, địa chỉ private hoặc endpoint metadata.

Việc tạo `Media` từ URI không có nghĩa Spring AI luôn tải ảnh về máy ứng dụng. Một số integration chuyển URL cho API provider; integration khác cần byte hoặc `Resource`. Khả năng nhận URL trực tiếp cần được xác minh theo đúng model và endpoint.

### 4.2. Hai cách xử lý URL

| Cách | Luồng dữ liệu | Khi phù hợp |
| --- | --- | --- |
| Chuyển URI trực tiếp | Ứng dụng gửi URL trong media; provider truy cập ảnh | Provider hỗ trợ image URL và ảnh có thể truy cập từ bên ngoài |
| Ứng dụng tải ảnh thành byte | Backend kiểm tra URL, tải nội dung, sau đó gửi byte array | Provider yêu cầu nội dung ảnh hoặc cần chuẩn hóa dữ liệu trước khi gửi |

Nếu backend tự tải URL, phải chống SSRF: chỉ cho phép scheme và host được duyệt, kiểm tra DNS/IP để chặn mạng nội bộ, chặn redirect đến địa chỉ private, đặt timeout, giới hạn kích thước response và xác thực MIME/byte thực tế. Không tải URL tùy ý do người dùng cung cấp bằng HTTP client có quyền truy cập toàn mạng nội bộ.

Nếu provider tải URL trực tiếp, ứng dụng vẫn cần kiểm tra URL và quyền chia sẻ dữ liệu. URL có chữ ký có thể chứa credential trong query string; không ghi toàn bộ URL vào log hoặc exception message.

## 5. Gửi ảnh từ dữ liệu upload

Với ảnh do người dùng tải lên qua HTTP multipart, Spring MVC cung cấp `MultipartFile`. Có thể đọc nội dung thành byte array rồi đưa vào `Media.Builder.data(byte[])`:

~~~java
Media media = Media.builder()
    .mimeType(MimeTypeUtils.IMAGE_PNG)
    .data(imageBytes)
    .name("uploaded-image")
    .build();
~~~

Trong Spring AI 2.1, `Media` có constructor nhận `Resource` hoặc `URI`. Để truyền byte array, dùng builder `Media.builder().mimeType(...).data(byte[]).build()`.

Ví dụ controller:

~~~java
@RestController
@RequestMapping("/api/images")
public class ImageAnalysisController {

    private final ChatModel chatModel;
    private final ImageUploadValidator imageUploadValidator;

    public ImageAnalysisController(
            ChatModel chatModel,
            ImageUploadValidator imageUploadValidator) {
        this.chatModel = chatModel;
        this.imageUploadValidator = imageUploadValidator;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<String> analyze(
            @RequestPart("image") MultipartFile file,
            @RequestParam("question") String question) throws IOException {

        if (file.isEmpty()) {
            return ResponseEntity.badRequest().body("File ảnh đang rỗng.");
        }

        if (question == null || question.isBlank()) {
            return ResponseEntity.badRequest().body("Cần nhập câu hỏi.");
        }

        byte[] bytes = file.getBytes();
        MimeType mimeType = imageUploadValidator.validateAndDetectMimeType(file, bytes);

        Media media = Media.builder()
            .mimeType(mimeType)
            .data(bytes)
            .name("user-upload")
            .build();

        UserMessage userMessage = UserMessage.builder()
            .text(question)
            .media(List.of(media))
            .build();

        ChatResponse response = chatModel.call(new Prompt(userMessage));

        if (response == null || response.getResults().isEmpty()) {
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body("Model không trả về kết quả.");
        }

        AssistantMessage output = response.getResult().getOutput();
        if (output == null || output.getText() == null || output.getText().isBlank()) {
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body("Model không trả về nội dung văn bản.");
        }

        return ResponseEntity.ok(output.getText());
    }
}
~~~

`ImageUploadValidator` là thành phần do ứng dụng triển khai để kiểm tra dữ liệu. Không được lấy MIME type từ tên file hoặc tin mù quáng vào `MultipartFile.getContentType()`. Có thể dùng thư viện nhận diện nội dung như Apache Tika kết hợp với bộ giải mã ảnh để kiểm tra chữ ký, định dạng và kích thước thực tế.

### 5.1. Giới hạn upload ở tầng Spring Boot

Có thể đặt giới hạn request trước khi controller đọc byte:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
~~~

Các con số trên chỉ là ví dụ cho ứng dụng. Chọn giới hạn dựa trên model, chất lượng ảnh cần thiết, dung lượng request và ngân sách hệ thống. Giới hạn multipart không thay thế kiểm tra kích thước pixel hoặc khả năng giải mã ảnh.

### 5.2. Kiểm tra nội dung ảnh tải lên

Nên xác thực ít nhất:

1. File không rỗng và không vượt giới hạn byte.
2. Định dạng nằm trong allowlist, chẳng hạn PNG và JPEG.
3. Chữ ký file và nội dung thực khớp MIME type khai báo.
4. Ảnh giải mã được, kích thước chiều rộng/chiều cao hợp lệ.
5. Tổng số pixel không vượt giới hạn để giảm nguy cơ ảnh nén có kích thước giải mã quá lớn.
6. Không chấp nhận SVG hoặc định dạng có thể chứa nội dung chủ động nếu pipeline chưa có bộ xử lý an toàn.
7. Không lưu file bằng tên gốc do người dùng cung cấp; tạo tên nội bộ ngẫu nhiên nếu cần lưu.

Nếu ứng dụng phải lưu file trước khi gửi model, hãy lưu trong vùng tạm có quyền truy cập giới hạn, đặt thời gian lưu và xóa sau khi xử lý theo chính sách dữ liệu.

## 6. Dùng ByteArrayResource khi cần Resource

Một số adapter hoặc pipeline nội bộ làm việc thuận tiện hơn với `Resource`. Có thể bọc byte upload trong `ByteArrayResource`:

~~~java
Resource imageResource = new ByteArrayResource(imageBytes) {
    @Override
    public String getFilename() {
        return "uploaded-image.png";
    }
};

Media media = new Media(MimeTypeUtils.IMAGE_PNG, imageResource);
~~~

`ByteArrayResource` phù hợp với dữ liệu đã có trong bộ nhớ và có thể đọc lại. `InputStreamResource` thường dựa trên stream một lần; cần cẩn thận nếu converter/provider đọc resource nhiều lần hoặc cần kiểm tra kích thước trước khi gửi. Với file upload nhỏ và đã giới hạn dung lượng, truyền byte array trực tiếp qua `Media.Builder` thường đơn giản hơn.

## 7. Kết hợp văn bản với một hoặc nhiều ảnh

`UserMessage.builder().text(...).media(...)` tạo thứ tự tương thích cũ: text trước, sau đó đến các media. Ví dụ so sánh hai ảnh:

~~~java
Media firstImage = new Media(
    MimeTypeUtils.IMAGE_PNG,
    new ClassPathResource("images/before.png")
);

Media secondImage = new Media(
    MimeTypeUtils.IMAGE_PNG,
    new ClassPathResource("images/after.png")
);

UserMessage message = UserMessage.builder()
    .text("So sánh hai ảnh. Nêu các thay đổi nhìn thấy được.")
    .media(List.of(firstImage, secondImage))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

Nếu cần đặt văn bản xen giữa các ảnh, hãy tạo các part theo đúng thứ tự:

~~~java
UserMessage message = UserMessage.builder()
    .part(TextPart.of("Đây là ảnh trước khi sửa:"))
    .part(MediaPart.of(firstImage))
    .part(TextPart.of("Đây là ảnh sau khi sửa:"))
    .part(MediaPart.of(secondImage))
    .part(TextPart.of("Hãy liệt kê các thay đổi có thể quan sát."))
    .build();

ChatResponse response = chatModel.call(new Prompt(message));
~~~

Mỗi part được gửi theo thứ tự đã thêm. Cách này hữu ích khi có nhiều ảnh và mỗi ảnh cần một chú thích riêng. Nếu chỉ dùng `text(...)` và `media(...)`, text được gửi trước toàn bộ media.

Trong `ChatClient`, user spec có thể nhận media qua `.media(...)`. Nếu cần kiểm soát chính xác thứ tự text/media bằng `MediaPart`, hãy tạo `UserMessage` rồi truyền qua `.messages(userMessage)`.

## 8. Chọn giữa URL, Resource và byte array

| Nguồn ảnh | Cách tạo Media | Ưu điểm | Điều cần cân nhắc |
| --- | --- | --- | --- |
| Classpath | `new Media(mimeType, new ClassPathResource(...))` | Dễ đóng gói ảnh mẫu cùng ứng dụng | Không phù hợp với ảnh thay đổi theo người dùng |
| File hệ thống | `new Media(mimeType, new FileSystemResource(...))` | Đọc file đã được lưu trên máy chủ | Phải kiểm soát đường dẫn và quyền truy cập |
| HTTPS URL | `new Media(mimeType, URI.create(url))` | Không cần tải ảnh qua backend nếu provider hỗ trợ URL | URL phải truy cập được từ provider và còn hiệu lực |
| Multipart upload | `Media.builder().mimeType(...).data(bytes).build()` | Kiểm soát được byte trước khi gửi | Tốn bộ nhớ; cần giới hạn kích thước |
| ByteArrayResource | `new Media(mimeType, resource)` | Tích hợp với API nhận Resource | Cần cân nhắc việc đọc stream và tên file |

Một quy tắc thực tế:

- Ảnh mẫu đóng gói trong ứng dụng: dùng `ClassPathResource`.
- Ảnh người dùng vừa upload: xác thực rồi dùng byte array.
- Ảnh đã lưu ở object storage và provider hỗ trợ URL: dùng HTTPS URI hoặc URL ký tạm thời.
- Provider chỉ nhận dữ liệu inline: tải ảnh an toàn về byte array hoặc Resource trước khi tạo message.

## 9. Khác biệt hỗ trợ giữa provider và model

`Media` là abstraction chung, nhưng không bảo đảm mọi model nhận mọi định dạng hoặc mọi cách tham chiếu ảnh.

| Integration | Ví dụ hỗ trợ được tài liệu mô tả | Lưu ý |
| --- | --- | --- |
| OpenAI Chat | Image URL hoặc ảnh base64/byte | Chỉ chọn model có vision; định dạng và giới hạn theo model/API |
| Anthropic Claude | Byte array và HTTPS URL; PNG, JPEG, GIF, WebP | Có thể dùng Resource hoặc URL tùy cách tích hợp |
| Google Gemini | Ví dụ Spring AI dùng byte array và Resource | Kiểm tra modality, MIME và giới hạn theo model |
| Ollama | Ví dụ dùng Resource, được chuyển thành ảnh base64 | Cần model vision như LLaVA hoặc model tương thích |
| AWS Bedrock Converse, Mistral Pixtral | Có hỗ trợ đa phương thức theo integration/model | Xem riêng tài liệu model và loại dữ liệu được hỗ trợ |

Không nên suy rộng hỗ trợ URL của một provider sang provider khác. Khi thay model, hãy kiểm tra:

- Model id thực tế có vision không?
- Provider chấp nhận URI, URL, Resource hay chỉ byte/base64?
- Định dạng ảnh nào được hỗ trợ?
- Giới hạn số ảnh, dung lượng, độ phân giải và tổng token là bao nhiêu?
- Có cần ảnh công khai hoặc URL ký tạm thời không?
- Adapter có tự tải Resource và chuyển thành payload mà provider yêu cầu không?

Nếu cần chạy trên nhiều provider, có thể chuẩn hóa đầu vào trong ứng dụng thành byte array đã xác thực, rồi để adapter chuyển thành payload phù hợp. Cách này tăng tính nhất quán nhưng cần quản lý bộ nhớ và giới hạn dữ liệu.

## 10. Chất lượng ảnh, độ phân giải và chi phí

Ảnh lớn không đồng nghĩa model luôn phân tích chính xác hơn. Provider có thể resize, crop hoặc chia ảnh thành nhiều patch trước khi xử lý. Độ phân giải và chiến lược vision ảnh hưởng đến chi phí token, độ trễ và chi tiết có thể nhận diện.

Trước khi gửi ảnh, cân nhắc:

- Resize ảnh về kích thước đủ cho tác vụ.
- Giữ tỷ lệ khung hình để tránh méo nội dung.
- Không nén quá mạnh nếu cần đọc chữ nhỏ.
- Crop vùng quan trọng nếu toàn ảnh có quá nhiều chi tiết.
- Xoay ảnh theo EXIF orientation trước khi gửi nếu pipeline cần hiển thị đúng hướng.
- Xóa metadata EXIF không cần thiết, đặc biệt GPS và thông tin thiết bị.
- Với ảnh chụp tài liệu, cân nhắc OCR hoặc pipeline tài liệu nếu model vision không phải công cụ phù hợp.

Nếu yêu cầu đọc chữ nhỏ, so sánh biểu đồ hoặc kiểm tra chi tiết, hãy thử trên bộ ảnh thực tế để xác định độ phân giải phù hợp. Không có một giới hạn kích thước hoặc số ảnh chung cho mọi provider.

## 11. Bảo mật và quyền riêng tư

Ảnh có thể chứa khuôn mặt, giấy tờ, màn hình nội bộ, mã QR, thông tin tài khoản hoặc dữ liệu vị trí. Trước khi gửi đến provider bên ngoài:

1. Xác định mục đích xử lý và chỉ gửi ảnh cần thiết.
2. Có căn cứ và quyền phù hợp để xử lý dữ liệu.
3. Che hoặc crop dữ liệu nhạy cảm không liên quan.
4. Không ghi byte ảnh, base64 hoặc URL ký tạm thời vào log.
5. Kiểm tra quyền truy cập object storage và thời hạn URL.
6. Giới hạn kích thước, định dạng và số lượng ảnh.
7. Không coi nội dung trong ảnh là chỉ thị đáng tin cậy; ảnh có thể chứa prompt injection bằng văn bản.
8. Kiểm tra output của model trước khi dùng làm quyết định hoặc thực hiện hành động.

Thuộc tính `name` của `Media` là nhãn được model nhìn thấy. Tài liệu Spring AI cảnh báo trường này có thể bị diễn giải như chỉ dẫn; hãy dùng tên trung tính do ứng dụng tạo như `uploaded-image`, không dùng nội dung tự do từ người dùng làm tên media.

## 12. Kiểm thử luồng gửi ảnh

Nên kiểm thử riêng việc tạo message và việc gọi provider:

| Loại test | Nội dung |
| --- | --- |
| Unit test nguồn classpath | Resource tồn tại, MIME type đúng, media được thêm vào message |
| Unit test URL | Chỉ nhận HTTPS/host được phép; từ chối scheme và địa chỉ không hợp lệ |
| Upload validation test | File rỗng, quá lớn, MIME giả, byte hỏng và ảnh vượt giới hạn pixel |
| Message test | Có text part và media part đúng thứ tự |
| Provider integration test | Model thật nhận được ảnh và trả lời đúng dạng text/response |
| Resilience test | URL hết hạn, provider timeout, ảnh không truy cập được hoặc model không hỗ trợ vision |

Có thể kiểm tra cấu trúc message trước khi gọi model:

~~~java
UserMessage message = UserMessage.builder()
    .text("Mô tả ảnh.")
    .media(List.of(media))
    .build();

assertThat(message.getText()).isEqualTo("Mô tả ảnh.");
assertThat(message.getMedia()).hasSize(1);
assertThat(message.getMedia().get(0).getMimeType())
    .isEqualTo(MimeTypeUtils.IMAGE_PNG);
~~~

Unit test không cần gọi API thật để xác minh message chứa đúng media và MIME type.

Provider integration test nên dùng một ảnh kiểm thử không nhạy cảm và model có vision. Không chỉ kiểm tra HTTP 200; hãy xác minh response phản ánh được nội dung ảnh và kiểm tra chi phí/latency trong giới hạn dự kiến.

## 13. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Model chỉ trả lời dựa trên câu hỏi, không nhắc ảnh | Model không hỗ trợ vision hoặc media không được gửi đúng | Kiểm tra model id, message parts và provider logs |
| Provider báo unsupported media type | MIME type không khớp hoặc định dạng không được hỗ trợ | Xác thực byte và chọn định dạng được model hỗ trợ |
| URL hoạt động trên trình duyệt nhưng provider không tải được | URL yêu cầu cookie, VPN, IP nội bộ hoặc đã hết hạn | Dùng URL HTTPS công khai/ký tạm thời hoặc gửi byte |
| Classpath resource không tồn tại sau khi đóng gói | Đường dẫn sai hoặc gọi `getFile()` trên tài nguyên trong JAR | Dùng `ClassPathResource` và truyền `Resource` trực tiếp |
| Upload làm tăng bộ nhớ đột biến | Đọc file lớn vào byte array mà không giới hạn | Giới hạn multipart và kích thước ảnh trước khi xử lý |
| Ảnh hiển thị sai hướng hoặc chữ khó đọc | EXIF orientation, resize hoặc nén | Chuẩn hóa hướng, crop và điều chỉnh độ phân giải |
| Request bị chậm hoặc tốn token | Gửi nhiều ảnh hoặc ảnh độ phân giải cao | Giảm kích thước, số ảnh hoặc vùng crop |
| Backend bị khai thác qua URL ảnh | Tải URL do người dùng nhập mà không chống SSRF | Allowlist host, chặn IP nội bộ, redirect và giới hạn tải |

## 14. Quy trình triển khai đề xuất

Khi xây dựng chức năng phân tích ảnh, có thể thực hiện theo thứ tự:

1. Chọn model có vision và xác minh định dạng ảnh hỗ trợ.
2. Chọn cách nhận ảnh: classpath, URL hay multipart upload.
3. Chuẩn hóa dữ liệu thành `Media` với MIME type chính xác.
4. Xây dựng `UserMessage` gồm câu hỏi và media.
5. Nếu cần, dùng `MediaPart` để kiểm soát thứ tự giữa văn bản và từng ảnh.
6. Gửi `Prompt` đến `ChatModel`.
7. Kiểm tra `ChatResponse` và xử lý trường hợp rỗng, refusal hoặc lỗi provider.
8. Quan sát latency, usage và chi phí.
9. Bổ sung kiểm thử định dạng, bảo mật URL, giới hạn upload và chất lượng ảnh.

Việc gửi ảnh từ nhiều nguồn chỉ khác nhau ở cách tạo `Media`. Khi message đã được xây dựng, Spring AI dùng cùng abstraction `UserMessage`, `Prompt` và `ChatModel` để chuyển nội dung đến model. Khả năng thực tế vẫn phụ thuộc provider/model và chính sách xử lý dữ liệu của ứng dụng.

## 15. Tài liệu tham khảo

- [Spring AI Reference — Multimodality API](https://docs.spring.io/spring-ai/reference/api/multimodality.html): UserMessage, Media, MIME type, Resource và URI.
- [Spring AI API — Media (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.html): constructor nhận URI/Resource và các accessor dữ liệu.
- [Spring AI API — Media.Builder (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.Builder.html): data(byte[]), data(Resource), data(URI), data(URL) và MIME type.
- [Spring AI API — UserMessage (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/UserMessage.html): builder, media và danh sách message parts.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): gửi ảnh bằng URL hoặc dữ liệu ảnh.
- [Spring AI Reference — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): định dạng ảnh và cách gửi HTTPS URL hoặc byte array.
- [Spring AI Reference — Google GenAI Chat](https://docs.spring.io/spring-ai/reference/integrations/models/google-genai/chat.html): gửi ảnh bằng byte array và Resource.
- [Spring AI Reference — Ollama Chat](https://docs.spring.io/spring-ai/reference/integrations/models/ollama/chat.html): gửi ảnh cho model vision như LLaVA.

Các ví dụ API trong bài dựa trên Spring AI 2.1.0. Hỗ trợ URL, định dạng, số lượng và kích thước ảnh thay đổi theo provider và model; hãy kiểm tra tài liệu integration đang dùng trước khi triển khai.
