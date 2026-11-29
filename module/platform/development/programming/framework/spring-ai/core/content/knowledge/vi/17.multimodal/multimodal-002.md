# Media, MIME type và Resource trong thông điệp

Một thông điệp gửi tới chat model không nhất thiết chỉ chứa văn bản. Spring AI cho phép đính kèm ảnh, âm thanh, video hoặc tài liệu vào `UserMessage` thông qua `Media`. Mỗi media có một MIME type mô tả định dạng và dữ liệu được lấy từ `Resource`, `URI` hoặc dạng dữ liệu được hỗ trợ khác.

Ba khái niệm này giải quyết ba câu hỏi khác nhau:

- **`Media`** mô tả một tệp hoặc nội dung đa phương thức được đính kèm vào message.
- **MIME type** cho biết dữ liệu thuộc định dạng nào, ví dụ `image/png` hoặc `application/pdf`.
- **`Resource`** cung cấp cách truy cập nội dung từ classpath, filesystem, bộ nhớ hoặc nguồn dữ liệu khác.

Trong Spring AI 2.1.0, nội dung `UserMessage` được biểu diễn bằng danh sách `MessagePart` có thứ tự, gồm `TextPart` và `MediaPart`. Điều này cho phép kết hợp văn bản và nhiều media trong cùng một message.

## 1. Media nằm ở đâu trong message?

`Media` thuộc package `org.springframework.ai.content`. Một đối tượng `Media` chứa MIME type, dữ liệu thô và metadata tùy chọn như `id` hoặc `name`. Nó được dùng làm nội dung của `MediaPart` trong `UserMessage`.

```mermaid
flowchart TD
    A[Prompt] --> B[UserMessage]
    B --> C[TextPart: câu hỏi / chỉ dẫn]
    B --> D[MediaPart]
    D --> E[Media]
    E --> F[MimeType]
    E --> G[Resource / URI / bytes]
    B --> H[MessagePart có thứ tự]
```

Một message có thể chỉ có văn bản, chỉ có media hoặc kết hợp cả hai. Với tác vụ đa phương thức, ứng dụng thường gửi câu hỏi bằng text cùng một hay nhiều media để model phân tích.

Ví dụ: người dùng hỏi “Biểu đồ này cho thấy xu hướng nào?” và đính kèm ảnh PNG. Câu hỏi nằm trong `TextPart`, ảnh nằm trong `MediaPart`.

## 2. Tạo Media với MIME type và Resource

Constructor cơ bản của `Media` nhận `MimeType` và `Resource`:

```java
import org.springframework.ai.content.Media;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.util.MimeTypeUtils;

Resource image = new ClassPathResource("/images/sales-chart.png");

Media media = new Media(
    MimeTypeUtils.IMAGE_PNG,
    image
);
```

`MimeTypeUtils.IMAGE_PNG` biểu diễn `image/png`. MIME type là thông tin định dạng được gửi cùng media để adapter/provider biết cách diễn giải dữ liệu. Nó không tự kiểm tra nội dung file có thực sự là PNG hay không.

Có thể tạo `Media` bằng builder khi cần thêm tên hoặc ID:

```java
Media media = Media.builder()
    .mimeType(MimeTypeUtils.IMAGE_PNG)
    .data(new ClassPathResource("/images/sales-chart.png"))
    .name("sales-chart")
    .build();
```

`Media.Builder` hỗ trợ dữ liệu từ `Resource`, `byte[]`, `String`, `URI` hoặc `URL`. `mimeType` và `data` là bắt buộc khi gọi `build()`. Khi đọc nội dung `Resource` thất bại, builder có thể ném `IllegalArgumentException`.

Tên media là nhãn hướng tới model. Hãy dùng tên trung tính như `sales-chart` hoặc `attachment-01`; tránh đặt tên mang nội dung như một chỉ thị. Tên media có thể ảnh hưởng cách model diễn giải dữ liệu và cần được kiểm soát như một phần của prompt.

## 3. MIME type là gì và chọn như thế nào?

MIME type (media type) mô tả loại dữ liệu theo dạng `type/subtype`, đôi khi kèm tham số. Spring AI dùng `org.springframework.util.MimeType` của Spring Framework.

Một số MIME type thường gặp:

| Nội dung | MIME type ví dụ |
|---|---|
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| GIF | `image/gif` |
| WebP | `image/webp` |
| PDF | `application/pdf` |
| MP3 | `audio/mp3` hoặc giá trị provider yêu cầu |
| WAV | `audio/wav` |
| MP4 | `video/mp4` |

Có thể dùng hằng có sẵn trong `MimeTypeUtils` hoặc parse chuỗi MIME type:

```java
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;

MimeType pdfType = MimeTypeUtils.parseMimeType("application/pdf");
MimeType audioType = MimeTypeUtils.parseMimeType("audio/mp3");
```

Chọn MIME type theo nội dung thực tế và hợp đồng của provider. Không suy ra chắc chắn chỉ từ phần mở rộng tên file. Ví dụ, đổi tên `report.txt` thành `report.pdf` không biến dữ liệu văn bản thành PDF.

### 3.1. MIME type không bảo đảm model hỗ trợ media

MIME type chỉ mô tả định dạng; khả năng tiếp nhận còn phụ thuộc chat model, provider, endpoint và cấu hình. Một provider có thể nhận PNG nhưng không nhận GIF; một model có thể hiểu ảnh nhưng không hỗ trợ audio hoặc video.

Trước khi gửi media, kiểm tra:

- Model và endpoint có hỗ trợ modality đó hay không.
- Định dạng MIME type có nằm trong danh sách được provider chấp nhận không.
- Có giới hạn kích thước, thời lượng, độ phân giải hoặc số lượng media không.
- Provider nhận dữ liệu thô, URL hay cả hai.
- Model cần một định dạng cụ thể, ví dụ audio WAV thay vì MP3, hay không.

Ví dụ, tài liệu OpenAI Chat của Spring AI nêu các loại audio input được hỗ trợ cho integration đó là `audio/mp3` và `audio/wav`; giới hạn này không nên suy rộng sang provider hoặc endpoint khác.

## 4. Resource là gì?

`Resource` là abstraction của Spring để truy cập nội dung mà không buộc mã ứng dụng phụ thuộc vào một loại nguồn cụ thể. Thay vì tự mở file hoặc tự đọc stream trong từng provider adapter, ứng dụng truyền một `Resource` cho `Media`.

Các implementation thường dùng:

| Resource | Nguồn dữ liệu | Khi sử dụng |
|---|---|---|
| `ClassPathResource` | Tệp đóng gói trong classpath | Ảnh mẫu, tài liệu đi kèm ứng dụng |
| `FileSystemResource` | Tệp trên filesystem | Tệp trong thư mục upload hoặc vùng lưu trữ được kiểm soát |
| `ByteArrayResource` | Mảng byte trong bộ nhớ | Dữ liệu upload đã đọc hoặc nội dung được tạo trong ứng dụng |
| `InputStreamResource` | Một input stream | Luồng dữ liệu chỉ đọc một lần, cần quản lý vòng đời cẩn thận |

Ví dụ với classpath:

```java
Resource image = new ClassPathResource("/images/product.png");
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);
```

Ví dụ với filesystem:

```java
import org.springframework.core.io.FileSystemResource;

Resource image = new FileSystemResource(
    "/srv/app/uploads/product-123.png");
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);
```

Ví dụ với byte array:

```java
import org.springframework.core.io.ByteArrayResource;

byte[] imageBytes = loadValidatedImageBytes();
Resource image = new ByteArrayResource(imageBytes);
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);
```

Tên hàm `loadValidatedImageBytes()` ở ví dụ đại diện cho bước đọc và xác thực dữ liệu của ứng dụng.

### 4.1. Chọn Resource có thể đọc lại

Một số `Resource` có thể mở stream nhiều lần, ví dụ `ClassPathResource`, `FileSystemResource` và `ByteArrayResource`. `InputStreamResource` thường đại diện cho stream một lần; nếu provider adapter cần đọc lại nội dung hoặc request được retry, stream có thể đã bị tiêu thụ.

Với nội dung có thể được gửi nhiều lần, hãy ưu tiên Resource có thể đọc lại hoặc lưu byte array đã xác thực. Cân nhắc bộ nhớ khi tải file lớn vào `ByteArrayResource`.

Không phải `Resource` nào cũng có `contentLength()` đáng tin cậy. Nếu cần giới hạn kích thước, hãy kiểm tra ở bước nhận file hoặc dùng metadata của nguồn lưu trữ thay vì giả định mọi Resource đều có kích thước xác định.

## 5. Dùng URI thay cho Resource

`Media` cũng có constructor nhận `MimeType` và `URI`. Cách này có thể phù hợp khi provider hỗ trợ tham chiếu media bằng URL:

```java
import java.net.URI;
import org.springframework.ai.content.Media;
import org.springframework.util.MimeTypeUtils;

Media media = new Media(
    MimeTypeUtils.IMAGE_PNG,
    URI.create("https://cdn.example.com/images/chart.png")
);
```

URI tham chiếu đến tài nguyên, không phải nội dung file đã được ứng dụng đọc vào bộ nhớ. Khả năng sử dụng URI phụ thuộc provider: có adapter gửi URL cho dịch vụ AI, có adapter hoặc endpoint yêu cầu dữ liệu thô.

Nếu dùng URL, hãy bảo đảm provider có thể truy cập tài nguyên. URL nội bộ như `localhost`, đường dẫn filesystem trên máy ứng dụng hoặc URL chỉ truy cập được trong mạng riêng thường không thể được dịch vụ cloud tải về.

Không đưa URL do người dùng cung cấp trực tiếp vào request mà không kiểm tra. Nếu ứng dụng tự tải nội dung từ URL, cần chống SSRF bằng cách giới hạn scheme `https`, allowlist host khi phù hợp, chặn địa chỉ loopback/private/link-local, kiểm soát redirect, timeout và kích thước tải.

## 6. Gắn media vào UserMessage

Trong chat, media đầu vào thường được đính kèm vào `UserMessage`. Cách đơn giản là dùng builder với `.text(...)` và `.media(...)`:

```java
import org.springframework.ai.chat.messages.UserMessage;

UserMessage userMessage = UserMessage.builder()
    .text("Hãy mô tả biểu đồ và nêu xu hướng chính.")
    .media(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/sales-chart.png")
    ))
    .build();
```

Cách viết này tạo message gồm phần text và media. Với builder tiện ích `.text(...).media(...)`, text được đặt trước media.

Có thể tạo `Prompt` và gọi `ChatModel`:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

ChatResponse response = chatModel.call(new Prompt(userMessage));
String answer = response.getResult().getOutput().getText();
```

Model cần hỗ trợ modality tương ứng. Nếu model chỉ nhận text, việc tạo `Media` thành công ở phía Java không làm model tự hiểu được nội dung ảnh hoặc audio.

## 7. Điều khiển thứ tự TextPart và MediaPart

Từ Spring AI 2.1.0, `UserMessage` lưu nội dung dưới dạng danh sách `MessagePart` có thứ tự. Khi cần xen kẽ text và media, hãy thêm từng part theo đúng thứ tự:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.part.MediaPart;
import org.springframework.ai.chat.messages.part.TextPart;

UserMessage userMessage = UserMessage.builder()
    .part(TextPart.of("Đây là biểu đồ doanh thu quý I: "))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/q1.png")
    )))
    .part(TextPart.of(" Còn đây là biểu đồ quý II: "))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/q2.png")
    )))
    .part(TextPart.of("Hãy so sánh hai giai đoạn."))
    .build();
```

Thứ tự part là thứ tự nội dung được gửi tới model. Điều này quan trọng khi văn bản tham chiếu đến một ảnh hoặc tài liệu cụ thể.

Có thể truyền message đã tạo vào `ChatClient` bằng `.messages(userMessage)`:

```java
String answer = chatClient.prompt()
    .messages(userMessage)
    .call()
    .content();
```

`ChatClient` không có `part(...)` trên user spec. Khi cần xen kẽ nhiều phần text/media, hãy xây dựng `UserMessage` bằng `MediaPart` và `TextPart`, sau đó truyền qua `.messages(...)`.

## 8. Dùng media qua ChatClient fluent API

Với trường hợp chỉ cần text trước media, `ChatClient` có API ngắn gọn:

```java
String answer = chatClient.prompt()
    .user(user -> user
        .text("Mô tả sản phẩm trong ảnh và đọc nhãn nếu nhìn thấy.")
        .media(
            MimeTypeUtils.IMAGE_PNG,
            new ClassPathResource("/images/product.png")
        ))
    .call()
    .content();
```

Cách này phù hợp cho một user message gồm văn bản và một media. Nếu cần nhiều media hoặc muốn đặt media giữa các đoạn text, hãy tạo `UserMessage` với ordered parts như phần trước.

## 9. Gắn nhiều media vào cùng message

Một message có thể chứa nhiều ảnh hoặc các loại media khác nhau nếu provider và model hỗ trợ. Ví dụ so sánh hai ảnh:

```java
UserMessage comparison = UserMessage.builder()
    .part(TextPart.of("So sánh sản phẩm trong hai ảnh sau:"))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/product-a.png")
    )))
    .part(MediaPart.of(new Media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/images/product-b.png")
    )))
    .build();

String answer = chatClient.prompt()
    .messages(comparison)
    .call()
    .content();
```

Nếu trộn nhiều modality, hãy viết prompt chỉ rõ vai trò từng media và thứ tự liên quan. Không giả định provider hỗ trợ mọi tổ hợp, ví dụ ảnh cộng video cộng audio trong một request.

## 10. Dùng Media cho PDF và audio

Cách biểu diễn `Media` không giới hạn ở ảnh. Có thể tạo media cho tài liệu hoặc audio bằng MIME type phù hợp, nếu chat model và provider chấp nhận định dạng đó.

Ví dụ minh họa PDF:

```java
import org.springframework.util.MimeTypeUtils;

Resource pdf = new ClassPathResource("/documents/policy.pdf");
Media pdfMedia = new Media(
    MimeTypeUtils.parseMimeType("application/pdf"),
    pdf
);

UserMessage message = UserMessage.builder()
    .text("Tóm tắt các điều khoản chính trong tài liệu.")
    .media(pdfMedia)
    .build();
```

Ví dụ minh họa audio:

```java
Resource audio = new ClassPathResource("/audio/meeting.mp3");
Media audioMedia = new Media(
    MimeTypeUtils.parseMimeType("audio/mp3"),
    audio
);

UserMessage message = UserMessage.builder()
    .text("Tóm tắt nội dung cuộc họp trong bản ghi âm này.")
    .media(audioMedia)
    .build();
```

Đây là cách tạo message ở tầng Spring AI. Việc request thực sự chạy được còn phụ thuộc endpoint/model hỗ trợ PDF hoặc audio input. Một số tác vụ audio có thể cần API chuyên biệt như speech-to-text thay vì chat model đa phương thức.

## 11. Nhận biết media trong message

`UserMessage` cung cấp `getParts()` để đọc toàn bộ nội dung theo thứ tự và `getMedia()` để lấy các media part. `getText()` là góc nhìn tiện ích về phần văn bản.

```java
var parts = userMessage.getParts();
var mediaItems = userMessage.getMedia();

for (Media mediaItem : mediaItems) {
    var mimeType = mediaItem.getMimeType();
    String name = mediaItem.getName();

    log.debug("Message media: type={}, name={}", mimeType, name);
}
```

`getMedia()` là danh sách xem các media part theo thứ tự; không nên sửa danh sách trả về để thêm media. Hãy thêm part thông qua `UserMessage.Builder`.

Nếu cần kiểm tra nội dung, `Media` cung cấp `getData()` và `getDataAsByteArray()`. Hãy tránh log byte array hoặc nội dung media vì chúng có thể chứa dữ liệu cá nhân, bí mật hoặc tài liệu nội bộ.

## 12. Xử lý file upload an toàn trước khi tạo Media

MIME type do trình duyệt hoặc client gửi lên không đáng tin cậy. Tên file và phần mở rộng cũng có thể bị giả mạo. Trước khi tạo `Media`, ứng dụng nên:

1. Giới hạn kích thước file và số lượng file trong một request.
2. Kiểm tra MIME type theo allowlist của nghiệp vụ và provider.
3. Kiểm tra chữ ký nội dung (magic bytes) hoặc dùng thư viện nhận diện định dạng phù hợp.
4. Quét malware khi quy trình dữ liệu yêu cầu.
5. Từ chối file hỏng, mã hóa không hỗ trợ hoặc nội dung vượt giới hạn.
6. Dùng tên media trung tính; không chuyển nguyên tên file do người dùng kiểm soát thành chỉ dẫn cho model.
7. Kiểm soát quyền truy cập tới file trước khi đưa nó vào prompt.

Ví dụ, một ảnh hóa đơn có thể chứa tên, địa chỉ và số tài khoản. Chỉ gửi những dữ liệu người dùng hiện tại được phép xử lý, và chỉ lưu nội dung theo chính sách retention của ứng dụng.

### 12.1. Kiểm soát URL và URI

Nếu nhận URL từ người dùng, không tải tùy ý mọi địa chỉ. Kẻ tấn công có thể cung cấp địa chỉ metadata service, localhost hoặc máy chủ nội bộ. Dùng allowlist host khi có thể, chặn địa chỉ private và link-local, giới hạn redirect và không cho phép scheme không cần thiết.

Khi dùng `Media.Builder.data(URL)`, Spring AI giữ protocol của URL để lớp phía sau có thể thực hiện kiểm tra bảo mật, ví dụ chặn scheme khác HTTP/HTTPS hoặc địa chỉ nội bộ. Ứng dụng vẫn phải áp dụng chính sách URL trước khi tạo media.

## 13. Giới hạn kích thước và hiệu năng

Media có thể làm request lớn hơn đáng kể so với text prompt. Ảnh độ phân giải cao, audio dài hoặc PDF nhiều trang có thể làm tăng thời gian xử lý, token usage và chi phí.

Một số cách giảm tải:

- Resize ảnh về độ phân giải phù hợp với tác vụ.
- Nén ảnh khi không ảnh hưởng tới chi tiết cần nhận diện.
- Cắt audio theo đoạn có ý nghĩa hoặc dùng speech-to-text trước.
- Chỉ chọn trang PDF liên quan thay vì gửi toàn bộ tài liệu.
- Giới hạn số media và tổng kích thước request.
- Lưu file ở object storage và dùng URI có thời hạn ngắn nếu provider hỗ trợ URL.
- Theo dõi latency, lỗi upload, token usage và kích thước payload.

Không nên đọc mọi file lớn vào `byte[]` nếu có thể xử lý bằng Resource hoặc URL được kiểm soát. Ngược lại, với file nhỏ cần gửi lặp lại, `ByteArrayResource` có thể đơn giản và dễ đọc lại.

## 14. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Provider báo unsupported media type | MIME type hoặc modality không được endpoint hỗ trợ | Đối chiếu MIME type và model support matrix |
| Model không nhận ra ảnh | Chọn model chỉ hỗ trợ text | Chọn model vision/multimodal tương thích |
| File đọc thất bại | Resource không tồn tại hoặc stream đã bị tiêu thụ | Kiểm tra Resource và dùng nguồn có thể đọc lại |
| Nội dung bị hiểu sai định dạng | MIME type không khớp nội dung thực | Kiểm tra chữ ký file và MIME type trước khi tạo Media |
| URL media không truy cập được | Provider không thể truy cập URL hoặc URL hết hạn | Dùng URL công khai có thời hạn phù hợp hoặc gửi Resource bytes |
| Request quá lớn hoặc timeout | File lớn, audio dài hoặc nhiều media | Resize, nén, chia đoạn và giới hạn payload |
| Text tham chiếu nhầm ảnh | Các part được thêm không đúng thứ tự | Dùng `TextPart` và `MediaPart` theo đúng trình tự mong muốn |
| Nội dung media bị lộ trong log | Log toàn bộ message hoặc byte array | Chỉ log metadata cần thiết và che thông tin nhạy cảm |

## 15. Kiểm thử message chứa media

Có thể kiểm tra cấu trúc message mà không gọi model thật. Những điều nên xác minh:

- `UserMessage` chứa đúng số lượng part.
- Text và media xuất hiện theo thứ tự dự kiến.
- MIME type của mỗi media chính xác.
- Resource có thể đọc và có dữ liệu.
- Trường hợp Resource không tồn tại hoặc rỗng được xử lý rõ ràng.
- File sai MIME type hoặc vượt kích thước bị từ chối trước khi gọi model.

Ví dụ kiểm tra media được tạo từ byte array:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.ai.content.Media;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.util.MimeTypeUtils;

class MediaMessageTest {

    @Test
    void createsPngMediaWithExpectedTypeAndBytes() {
        byte[] bytes = new byte[] { 1, 2, 3, 4 };
        Media media = new Media(
            MimeTypeUtils.IMAGE_PNG,
            new ByteArrayResource(bytes)
        );

        assertEquals(MimeTypeUtils.IMAGE_PNG, media.getMimeType());
        assertArrayEquals(bytes, media.getDataAsByteArray());
    }
}
```

Mảng byte trong test chỉ là dữ liệu giả để kiểm tra mapping; đây không phải file PNG thực. Integration test với provider cần một file hợp lệ và model có hỗ trợ modality đó.

## 16. Tự kiểm tra kiến thức

1. `Media`, MIME type và `Resource` giải quyết ba trách nhiệm khác nhau nào?
2. Vì sao phần mở rộng `.png` không đủ để xác nhận dữ liệu là PNG?
3. Khi nào nên dùng `ClassPathResource`, `FileSystemResource` và `ByteArrayResource`?
4. Khác biệt giữa truyền `Resource` và truyền `URI` là gì?
5. Vì sao thứ tự `TextPart` và `MediaPart` có thể ảnh hưởng cách model hiểu prompt?
6. Khi nào nên dùng `.messages(userMessage)` thay vì `.user(...)` của ChatClient?
7. Vì sao không nên dùng `InputStreamResource` một cách tùy tiện trong luồng có retry?
8. Những kiểm tra bảo mật nào cần thực hiện trước khi tạo `Media` từ file upload hoặc URL?

## Kết luận

`Media` gắn dữ liệu đa phương thức vào message; MIME type mô tả định dạng; `Resource` hoặc `URI` xác định cách ứng dụng cung cấp nội dung. Dùng `UserMessage` để kết hợp text và media, dùng `TextPart`/`MediaPart` khi cần kiểm soát thứ tự, và truyền message vào `Prompt` hoặc `ChatClient`. MIME type phải khớp dữ liệu thực, Resource phải đọc được, còn provider/model phải hỗ trợ modality tương ứng. Trước khi gửi, hãy giới hạn kích thước, xác thực nội dung, kiểm soát URL và bảo vệ dữ liệu nhạy cảm.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Multimodality API](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
- [Spring AI 2.1.0 – Media API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.html)
- [Spring AI 2.1.0 – Media.Builder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/content/Media.Builder.html)
- [Spring AI 2.1.0 – UserMessage API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/UserMessage.html)
- [Spring AI 2.1.0 – OpenAI Chat multimodal support](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring Framework – Resource abstraction](https://docs.spring.io/spring-framework/reference/core/resources.html)
