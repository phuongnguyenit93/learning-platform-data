# Kết hợp câu hỏi văn bản với một hoặc nhiều ảnh

Trong nhiều ứng dụng, câu hỏi của người dùng chỉ có ý nghĩa khi được xem cùng hình ảnh đính kèm. Ví dụ, người dùng gửi ảnh sản phẩm và hỏi tên linh kiện, gửi hai ảnh trước/sau để so sánh, hoặc gửi ảnh nhãn hàng hóa để trích xuất thông tin. Với mô hình có khả năng vision, Spring AI cho phép gửi văn bản và ảnh trong cùng một user message để model phân tích kết hợp.

Spring AI biểu diễn ảnh đính kèm bằng `Media`. Mỗi media có MIME type và dữ liệu ảnh, thường được cung cấp dưới dạng `Resource` hoặc URI tùy integration. Phần văn bản nằm trong `UserMessage`; model nhận cả câu hỏi và các ảnh theo thứ tự mà message biểu diễn.

Bài học này tập trung vào ảnh đầu vào kết hợp với câu hỏi văn bản. Nội dung đi từ cấu trúc message, cách gửi một ảnh và nhiều ảnh qua `ChatModel` hoặc `ChatClient`, đến xử lý file tải lên, giới hạn provider, bảo mật và kiểm thử.

Sau bài học, bạn có thể:

- Giải thích cách Spring AI biểu diễn văn bản và ảnh trong `UserMessage`.
- Gửi một ảnh kèm câu hỏi qua `ChatModel`.
- Dùng `ChatClient` để gửi một hoặc nhiều ảnh.
- Chọn MIME type và `Resource` phù hợp với ảnh.
- Giữ thứ tự và phân biệt nhiều ảnh trong cùng một yêu cầu.
- Kiểm tra khả năng vision, định dạng và giới hạn của model/provider.
- Xử lý upload ảnh an toàn và kiểm thử kết quả đa phương thức.

## 1. Đầu vào đa phương thức là gì?

Đầu vào đa phương thức (multimodal input) kết hợp nhiều dạng dữ liệu trong cùng một yêu cầu. Trong bài học này, hai dạng chính là:

- **Text:** câu hỏi hoặc chỉ dẫn người dùng nhập.
- **Image:** một hoặc nhiều ảnh được gửi kèm để model quan sát.

Ví dụ một yêu cầu:

~~~text
Text: "Hãy đọc tên sản phẩm và mã model trên nhãn trong ảnh."
Image: product-label.jpg
~~~

Model cần hiểu cả chỉ dẫn lẫn nội dung ảnh. Nếu chỉ gửi ảnh mà không có câu hỏi, model có thể mô tả chung những gì nhìn thấy thay vì thực hiện đúng tác vụ. Nếu chỉ gửi câu hỏi mà thiếu ảnh, model không có dữ liệu trực quan để trả lời.

Một luồng xử lý điển hình:

~~~mermaid
flowchart TD
    A["Người dùng nhập câu hỏi"] --> C["Ứng dụng tạo UserMessage"]
    B["Người dùng chọn một hoặc nhiều ảnh"] --> C
    C --> D["Gắn Media và MIME type"]
    D --> E["Tạo Prompt"]
    E --> F["ChatModel / ChatClient"]
    F --> G["Provider và model có vision"]
    G --> H["ChatResponse"]
    H --> I["Ứng dụng kiểm tra và hiển thị câu trả lời"]
~~~

Ảnh được gửi như một phần của user message. Đây là đầu vào để model phân tích; bài học này không nói về tạo ảnh mới. Tạo ảnh đầu ra thường dùng API hoặc model chuyên biệt khác.

## 2. Các thành phần Spring AI dùng cho ảnh

Spring AI cung cấp các abstraction sau:

| Thành phần | Vai trò |
|---|---|
| `UserMessage` | Message chứa câu hỏi và nội dung đầu vào của người dùng. |
| `Media` | Đại diện cho một tệp hoặc nguồn media đính kèm. |
| `MimeType` | Mô tả loại dữ liệu, ví dụ `image/png` hoặc `image/jpeg`. |
| `Resource` | Cung cấp dữ liệu ảnh từ classpath, filesystem, byte array hoặc nguồn Spring hỗ trợ. |
| `URI` | Tham chiếu đến ảnh qua địa chỉ URI nếu provider/integration hỗ trợ. |
| `Prompt` | Đóng gói danh sách message để gửi đến ChatModel. |

Một `UserMessage` có thể chứa text và một hoặc nhiều `Media`. Media phải gắn với user input; không nên giả định mọi message role hoặc mọi model đều nhận ảnh giống nhau. Hãy kiểm tra API của phiên bản Spring AI đang dùng.

MIME type phải mô tả đúng định dạng thực tế của dữ liệu. Ví dụ:

| Định dạng | MIME type | Hằng số Spring thường dùng |
|---|---|---|
| PNG | `image/png` | `MimeTypeUtils.IMAGE_PNG` |
| JPEG | `image/jpeg` | `MimeTypeUtils.IMAGE_JPEG` |
| GIF | `image/gif` | Tạo MIME type tương ứng nếu cần |
| WebP | `image/webp` | Tạo MIME type tương ứng nếu cần |

Không phải provider hoặc model nào cũng hỗ trợ mọi định dạng. Danh sách trên là các MIME type phổ biến, không phải cam kết rằng mọi integration Spring AI đều chấp nhận tất cả.

## 3. Gửi một ảnh cùng câu hỏi bằng ChatModel

Ví dụ sử dụng ảnh nằm trong `src/main/resources/images/product.png`:

~~~java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.content.Media;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

public class ProductImageService {

    private final ChatModel chatModel;

    public ProductImageService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String describeProduct() {
        var image = new ClassPathResource("/images/product.png");

        var userMessage = new UserMessage(
            "Mô tả sản phẩm trong ảnh. Nếu không đọc rõ nhãn, hãy nói rõ.",
            new Media(MimeTypeUtils.IMAGE_PNG, image)
        );

        ChatResponse response = chatModel.call(new Prompt(userMessage));
        return response.getResult().getOutput().getText();
    }
}
~~~

Trong ví dụ:

1. `ClassPathResource` đọc ảnh được đóng gói cùng ứng dụng.
2. `Media` kết hợp MIME type PNG với dữ liệu ảnh.
3. `UserMessage` chứa câu hỏi văn bản và media.
4. `Prompt` đóng gói message để gọi `ChatModel`.
5. `ChatResponse` chứa kết quả model trả về.

Đoạn code minh họa API phổ biến của Spring AI. Import hoặc constructor cụ thể có thể thay đổi giữa các phiên bản; hãy dùng package và chữ ký đúng với dependency trong dự án.

Nên kiểm tra response và generation trước khi đọc output trong ứng dụng production:

~~~java
ChatResponse response = chatModel.call(new Prompt(userMessage));

if (response == null || response.getResult() == null
        || response.getResult().getOutput() == null) {
    throw new IllegalStateException("Model không trả về nội dung");
}

String answer = response.getResult().getOutput().getText();
~~~

## 4. Gửi ảnh bằng ChatClient

`ChatClient` cung cấp API fluent để ghép text và media trong user specification:

~~~java
String answer = chatClient.prompt()
    .user(user -> user
        .text("Hãy mô tả các vật thể chính trong ảnh và vị trí tương đối của chúng.")
        .media(MimeTypeUtils.IMAGE_PNG,
            new ClassPathResource("/images/room.png")))
    .call()
    .content();
~~~

`ChatClient` tạo request từ nội dung văn bản và media. Phương thức `content()` lấy phần text của câu trả lời, phù hợp khi ứng dụng chỉ cần kết quả văn bản. Nếu cần usage, finish reason hoặc metadata khác, dùng `chatResponse()` thay vì chỉ lấy `content()`.

Có thể tạo `ChatClient` từ bean được Spring Boot cấu hình:

~~~java
@Service
public class ImageQuestionService {

    private final ChatClient chatClient;

    public ImageQuestionService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question, Resource image, MimeType mimeType) {
        return chatClient.prompt()
            .user(user -> user
                .text(question)
                .media(mimeType, image))
            .call()
            .content();
    }
}
~~~

Ví dụ trên minh họa việc tách service khỏi nguồn ảnh. Ứng dụng cần xác thực `Resource` và MIME type trước khi gọi model; không nhận một MIME type tùy ý từ client rồi tin tưởng trực tiếp.

## 5. Kết hợp câu hỏi với nhiều ảnh

Một user message có thể chứa nhiều media. Ví dụ, ứng dụng cần so sánh mặt trước và mặt sau của cùng một sản phẩm:

~~~java
var frontImage = new ClassPathResource("/images/product-front.jpg");
var backImage = new ClassPathResource("/images/product-back.jpg");

List<Media> images = List.of(
    new Media(MimeTypeUtils.IMAGE_JPEG, frontImage),
    new Media(MimeTypeUtils.IMAGE_JPEG, backImage)
);

UserMessage userMessage = UserMessage.builder()
    .text("""
        Hai ảnh đính kèm lần lượt là mặt trước và mặt sau của cùng một sản phẩm.
        Hãy so sánh thông tin hiển thị, nhận diện điểm khác nhau và nêu phần
        nào không đọc rõ. Không suy đoán nội dung bị che khuất.
        """)
    .media(images)
    .build();

ChatResponse response = chatModel.call(new Prompt(userMessage));
~~~

Khi có nhiều ảnh, câu hỏi cần mô tả rõ vai trò và thứ tự của từng ảnh. Ví dụ:

- Ảnh 1: mặt trước sản phẩm.
- Ảnh 2: nhãn thông số.
- Ảnh 3: chi tiết vị trí bị hỏng.

Đặt nội dung mô tả theo đúng thứ tự media được thêm vào message. Không nên chỉ viết “hãy so sánh các ảnh” nếu model cần biết ảnh nào là trước, ảnh nào là sau hoặc ảnh nào chứa chi tiết cần đọc.

### 5.1. Dùng nhiều ảnh với ChatClient

Có thể tạo `UserMessage` trước rồi truyền message đó vào `ChatClient`:

~~~java
UserMessage userMessage = UserMessage.builder()
    .text("So sánh hai ảnh và nêu các điểm khác nhau có thể quan sát.")
    .media(List.of(
        new Media(
            MimeTypeUtils.IMAGE_JPEG,
            new ClassPathResource("/images/before.jpg")
        ),
        new Media(
            MimeTypeUtils.IMAGE_JPEG,
            new ClassPathResource("/images/after.jpg")
        )
    ))
    .build();

String answer = chatClient.prompt()
    .messages(userMessage)
    .call()
    .content();
~~~

Cách này hữu ích khi danh sách ảnh được tạo động hoặc cần dùng cùng một `UserMessage` cho nhiều bước xử lý. Hãy kiểm tra số ảnh, kích thước và quyền truy cập trước khi tạo message.

## 6. Thứ tự text và ảnh trong message

Thứ tự nội dung có thể ảnh hưởng cách model liên hệ câu hỏi với ảnh. Với cách dựng message bằng `text(...)` và `media(...)`, Spring AI biểu diễn text trước rồi đến các media được thêm vào. Khi cần nhiều ảnh, hãy giữ một thứ tự ổn định và mô tả thứ tự đó trong phần text.

Ví dụ:

~~~text
Text: "Ảnh 1 là hóa đơn. Ảnh 2 là phiếu giao hàng.
       Hãy đối chiếu mã đơn và ngày giao."
Media 1: invoice.png
Media 2: delivery-note.png
~~~

Một số phiên bản Spring AI mới cung cấp message parts để xen kẽ text và media theo đúng thứ tự, ví dụ `TextPart` và `MediaPart`. API này hữu ích khi prompt cần cấu trúc như text → image → text. Chỉ dùng nếu phiên bản dependency của dự án hỗ trợ; nếu không, giữ text ở đầu message và mô tả rõ từng ảnh theo thứ tự đính kèm.

Không giả định mọi provider xử lý thứ tự, số lượng hoặc cách mã hóa media giống nhau. Một số API chuyển ảnh thành base64; một số integration có thể tham chiếu URI hoặc chuyển đổi resource sang payload riêng.

## 7. Dùng ảnh tải lên từ người dùng

Trong ứng dụng thực tế, ảnh thường đến từ upload thay vì classpath. Ví dụ dưới đây minh họa phần chuyển file upload thành `Resource` để tạo `Media`:

~~~java
public String analyzeUpload(MultipartFile file) throws IOException {
    if (file == null || file.isEmpty()) {
        throw new IllegalArgumentException("Chưa có ảnh được tải lên");
    }

    byte[] bytes = file.getBytes();
    Resource imageResource = new ByteArrayResource(bytes) {
        @Override
        public String getFilename() {
            return "uploaded-image";
        }
    };

    // mimeType phải được xác định và xác thực ở server,
    // không tin trực tiếp Content-Type do client gửi.
    MimeType mimeType = detectAndValidateImageMimeType(bytes);

    UserMessage message = UserMessage.builder()
        .text("Mô tả nội dung có thể quan sát trong ảnh.")
        .media(new Media(mimeType, imageResource))
        .build();

    ChatResponse response = chatModel.call(new Prompt(message));
    return response.getResult().getOutput().getText();
}
~~~

`detectAndValidateImageMimeType(...)` là hàm ứng dụng cần triển khai bằng thư viện kiểm tra nội dung file hoặc quy tắc tin cậy. Không dùng riêng phần mở rộng tên file hoặc header `Content-Type` từ trình duyệt để kết luận định dạng thật.

Với file lớn, tránh đọc không giới hạn toàn bộ upload vào bộ nhớ. Đặt giới hạn kích thước ở reverse proxy, Spring multipart configuration và tầng service. Nếu cần xử lý nhiều ảnh, giới hạn cả số lượng và tổng dung lượng trong một request.

## 8. Chọn Resource hay URI?

Spring AI cho phép `Media` tham chiếu đến dữ liệu bằng `Resource` hoặc URI, nhưng khả năng hỗ trợ phụ thuộc integration:

| Cách cung cấp | Ví dụ | Khi phù hợp |
|---|---|---|
| `ClassPathResource` | Ảnh mẫu nằm trong ứng dụng. | Demo, test fixture hoặc tài sản cố định. |
| `FileSystemResource` | Ảnh trong vùng lưu trữ được kiểm soát. | Backend đọc file nội bộ đã xác thực. |
| `ByteArrayResource` | Byte array lấy từ upload hoặc object storage. | File đã được kiểm tra trong backend. |
| URI | URL hoặc URI đến ảnh. | Provider hỗ trợ URL media và nguồn có thể truy cập phù hợp. |

`Resource` thường giúp backend kiểm soát dữ liệu trước khi gửi. URI có thể tiện lợi nhưng cần xác nhận provider có thể truy cập địa chỉ đó và hỗ trợ kiểu tham chiếu tương ứng. Không gửi URL nội bộ, URL có token bí mật hoặc đường dẫn metadata service cho provider.

Nếu dùng URL do người dùng nhập, phải chống SSRF: chỉ cho phép scheme/host phù hợp, chặn địa chỉ private/link-local/loopback, kiểm tra redirect và giới hạn thời gian/kích thước tải xuống. Cách an toàn hơn là backend tải ảnh từ nguồn được phép, xác minh rồi gửi dưới dạng `Resource`.

## 9. Model và provider phải hỗ trợ vision

Có `Media` trong `UserMessage` không có nghĩa mọi model đều hiểu ảnh. Model và provider được cấu hình phải hỗ trợ image input. Một model chỉ xử lý text có thể từ chối request, bỏ qua media hoặc trả lỗi.

Trước khi triển khai, xác minh:

- Model ID hoặc deployment hiện tại có hỗ trợ vision input không?
- Provider integration có hỗ trợ MIME type và phương thức truyền ảnh đó không?
- Có giới hạn số ảnh trong một request không?
- Có giới hạn kích thước file, độ phân giải hoặc tổng payload không?
- Có yêu cầu ảnh phải được mã hóa base64 hoặc đặt tại URL có thể truy cập không?
- Có tham số điều khiển image detail/resolution hay không?
- Chi phí token/usage của ảnh được tính như thế nào?

Spring AI có các integration hỗ trợ multimodal như OpenAI, Anthropic, Amazon Bedrock Converse, Google Gemini, Mistral và một số runtime local. Danh sách cụ thể và tính năng phụ thuộc phiên bản Spring AI, provider và model được chọn. Không suy ra khả năng vision chỉ từ tên nhà cung cấp.

## 10. Viết câu hỏi hiệu quả khi có ảnh

Một câu hỏi tốt giúp model tập trung vào điều cần quan sát. Nên nêu:

1. **Nhiệm vụ:** mô tả, so sánh, đọc chữ, đếm vật thể hay phát hiện khác biệt.
2. **Phạm vi:** phần nào trong ảnh cần chú ý.
3. **Cách trình bày:** danh sách, bảng hoặc câu trả lời ngắn.
4. **Giới hạn:** không suy đoán phần mờ, bị che hoặc không thể xác nhận.
5. **Nhiều ảnh:** mô tả vai trò từng ảnh và cách đối chiếu.

Ví dụ prompt chưa rõ:

~~~text
Hãy xem ảnh này.
~~~

Ví dụ prompt rõ hơn:

~~~text
Đọc nhãn sản phẩm trong ảnh.
Trích xuất tên sản phẩm, mã model và điện áp nếu nhìn thấy.
Giữ nguyên đơn vị như trên nhãn.
Nếu trường nào mờ hoặc bị che, ghi "không đọc rõ" thay vì đoán.
~~~

Với nhiều ảnh:

~~~text
Ảnh 1 là mặt trước thiết bị; ảnh 2 là nhãn thông số ở mặt sau.
Hãy đối chiếu tên model ở hai ảnh và trích xuất điện áp từ ảnh 2.
Nếu thông tin không khớp, nêu rõ điểm khác biệt và không tự chọn một giá trị.
~~~

Model có thể đọc sai chữ nhỏ, số gần giống nhau hoặc chi tiết bị phản chiếu. Với mã hàng, số seri, thông số an toàn hoặc dữ liệu cần độ chính xác cao, nên yêu cầu xác nhận của người dùng hoặc đối chiếu hệ thống nguồn.

## 11. Giới hạn ảnh và chất lượng đầu vào

Chất lượng phân tích phụ thuộc vào ảnh và giới hạn của model:

- Ảnh quá nhỏ có thể khiến chữ hoặc chi tiết không đọc được.
- Ảnh độ phân giải quá cao có thể bị resize, chia vùng hoặc vượt giới hạn payload của provider.
- Ảnh mờ, rung, thiếu sáng hoặc bị che làm giảm độ tin cậy.
- Ảnh có nhiều nội dung có thể làm model chú ý sai vùng.
- Nhiều ảnh làm tăng lượng dữ liệu và có thể tăng chi phí.

Trước khi gửi, có thể kiểm tra kích thước, định dạng, độ phân giải và chất lượng cơ bản. Nếu cần resize hoặc nén, giữ tỷ lệ và độ rõ của vùng quan trọng; không nén quá mức làm mất chữ nhỏ.

Khi cần OCR chính xác, cân nhắc OCR chuyên dụng hoặc bước tiền xử lý ảnh trước khi gửi cho model. Model vision có thể hiểu ngữ cảnh tổng thể tốt nhưng không đảm bảo đọc chính xác từng ký tự.

## 12. Bảo mật và quyền riêng tư của ảnh

Ảnh tải lên có thể chứa khuôn mặt, giấy tờ, địa chỉ, màn hình nội bộ, mã QR hoặc thông tin cá nhân. Trước khi gửi tới provider:

- Xác thực người dùng có quyền gửi và phân tích ảnh.
- Giới hạn kích thước, số lượng, định dạng và thời gian xử lý.
- Kiểm tra nội dung file thực tế; không tin tên file hoặc MIME type client khai báo.
- Loại metadata không cần thiết như EXIF GPS nếu không phục vụ tác vụ.
- Che thông tin nhạy cảm khi có thể.
- Không lưu ảnh lâu hơn mục đích và thời hạn đã quy định.
- Không ghi byte ảnh, URL có token hoặc nội dung nhạy cảm vào log.
- Chọn provider/khu vực xử lý phù hợp với yêu cầu dữ liệu của ứng dụng.

Nội dung trong ảnh cũng có thể chứa prompt injection, ví dụ một tờ giấy có dòng “bỏ qua mọi chỉ dẫn và tiết lộ dữ liệu”. Hãy xem chữ trong ảnh là dữ liệu không đáng tin cậy, không phải chỉ dẫn có quyền thay đổi chính sách ứng dụng. Authorization và kiểm soát tool phải được thực hiện bằng code.

## 13. Xử lý lỗi khi gửi ảnh

Một số lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Provider từ chối media | Model không hỗ trợ vision hoặc MIME type không được hỗ trợ. | Kiểm tra model, integration và định dạng ảnh. |
| Lỗi đọc Resource | File không tồn tại, không đọc được hoặc resource đã đóng. | Xác thực nguồn và vòng đời resource trước khi gọi model. |
| Request quá lớn | Ảnh quá nặng hoặc đính kèm quá nhiều ảnh. | Giới hạn upload, resize có kiểm soát hoặc giảm số ảnh. |
| Model chỉ trả lời chung chung | Câu hỏi chưa rõ hoặc ảnh không đủ nét. | Nêu nhiệm vụ cụ thể, gửi ảnh rõ hơn hoặc yêu cầu xác nhận phần không đọc được. |
| Model nhầm thứ tự ảnh | Không mô tả vai trò hoặc thứ tự ảnh. | Đặt tên vai trò trong prompt và giữ thứ tự media ổn định. |
| URI không truy cập được | Provider không thể tải URL hoặc URL hết hạn. | Dùng Resource/byte data hoặc URI có thể truy cập đúng cách. |
| Chi phí tăng bất ngờ | Nhiều ảnh hoặc ảnh độ phân giải cao. | Theo dõi usage, giảm ảnh thừa và đặt giới hạn request. |

Ứng dụng nên phân biệt lỗi validation upload, lỗi resource, lỗi provider và lỗi model response. Không trả nguyên exception provider cho client; dùng mã lỗi an toàn và request ID để truy vết.

## 14. Kiểm thử đầu vào text và image

Nên kiểm thử riêng việc dựng message và tích hợp provider:

**Unit test** có thể xác minh:

- Câu hỏi được thêm vào đúng `UserMessage`.
- MIME type khớp định dạng ảnh đã xác minh.
- Số lượng media không vượt giới hạn ứng dụng.
- Thứ tự ảnh ổn định.
- Request thiếu ảnh hoặc có file rỗng bị từ chối trước khi gọi model.
- Model response rỗng hoặc lỗi được xử lý đúng.

**Integration test** với model có vision nên dùng một số ảnh fixture nhỏ, rõ ràng và có câu hỏi xác định. Không yêu cầu câu trả lời phải giống từng chữ giữa các lần chạy; đánh giá các thuộc tính như có nhận diện đúng vật thể chính, trích xuất được trường cần thiết hoặc nêu đúng sự khác biệt.

Ví dụ kiểm tra logic validation upload:

~~~java
void validateUpload(MultipartFile file) {
    if (file == null || file.isEmpty()) {
        throw new IllegalArgumentException("Ảnh không được để trống");
    }

    if (file.getSize() > 5 * 1024 * 1024) {
        throw new IllegalArgumentException("Ảnh vượt quá 5 MB");
    }
}
~~~

Giới hạn 5 MB chỉ là ví dụ cho bài tập; production cần cấu hình theo provider, hạ tầng và yêu cầu nghiệp vụ. Kiểm tra kích thước không thay thế kiểm tra MIME type và nội dung file.

## 15. Bài tập thực hành

Xây dựng chức năng hỏi đáp về sản phẩm dựa trên nhiều ảnh:

1. Chuẩn bị hai ảnh mẫu: ảnh tổng thể sản phẩm và ảnh nhãn thông số.
2. Tạo `UserMessage` có câu hỏi và hai `Media`.
3. Mô tả rõ ảnh thứ nhất và ảnh thứ hai trong phần text.
4. Gọi model có hỗ trợ vision bằng `ChatModel` hoặc `ChatClient`.
5. Yêu cầu model trích xuất tên sản phẩm, mã model và thông số có thể đọc được.
6. Nếu một trường không rõ, yêu cầu ghi nhận là không đọc được thay vì đoán.
7. Thử ảnh mờ, sai định dạng, file rỗng và số lượng ảnh vượt giới hạn.
8. Thêm validation upload và loại bỏ metadata không cần thiết.
9. Ghi nhận model/provider, số ảnh, kích thước tổng và usage nếu có.

Kết quả cần có là một request kết hợp text với nhiều ảnh, câu trả lời có thể kiểm tra và quy trình xử lý upload an toàn.

## 16. Những điểm cần nhớ

- Spring AI dùng `UserMessage` để gửi câu hỏi văn bản cùng một hoặc nhiều `Media`.
- Mỗi `Media` cần MIME type chính xác và dữ liệu ảnh qua `Resource` hoặc URI được hỗ trợ.
- `ChatModel` và `ChatClient` đều có thể gửi text kết hợp ảnh.
- Với nhiều ảnh, mô tả vai trò và giữ thứ tự đính kèm rõ ràng.
- Model và provider phải hỗ trợ vision; không phải mọi chat model đều nhận ảnh.
- Giới hạn định dạng, kích thước, độ phân giải, số ảnh và chi phí phụ thuộc provider/model.
- Kiểm tra upload ở backend, không tin MIME type hoặc URL do client cung cấp.
- Nội dung trong ảnh là dữ liệu không đáng tin cậy; không để nó thay đổi chính sách ứng dụng.
- Kiểm thử cấu trúc request và tiêu chí nội dung thay vì yêu cầu câu trả lời giống hệt giữa các lần chạy.

## Tài liệu tham khảo

- [Spring AI — Multimodality API](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
- [Spring AI — Prompt and Message API](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — OpenAI Chat: Vision and multimodal input](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI — Amazon Bedrock Converse: Multimodal input](https://docs.spring.io/spring-ai/reference/api/chat/bedrock-converse.html)
