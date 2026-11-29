# Gọi mô hình bằng chuỗi văn bản

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `ChatModel` trong Spring AI và cách ứng dụng gửi một chuỗi văn bản đến mô hình.
- Sử dụng `ChatModel.call(String)` cho yêu cầu đơn giản.
- Tạo `Prompt` với system instruction và user message khi cần kiểm soát cấu trúc đầu vào.
- Đọc nội dung từ `ChatResponse` và phân biệt nội dung sinh với metadata.
- Xử lý đầu vào không hợp lệ, lỗi provider, timeout và đầu ra không tất định.
- Kiểm thử service gọi mô hình mà không phụ thuộc vào một provider thật.

## 1. ChatModel trong Spring AI

`ChatModel` là abstraction cốt lõi của Spring AI dành cho mô hình hội thoại. Ứng dụng gửi một yêu cầu dạng `Prompt` đến model và nhận về `ChatResponse`. Provider integration cụ thể chịu trách nhiệm chuyển yêu cầu sang giao thức của nhà cung cấp, gọi dịch vụ và ánh xạ kết quả trở lại các kiểu dữ liệu chung của Spring AI.

Nhờ abstraction này, service nghiệp vụ có thể phụ thuộc vào `ChatModel` thay vì tự tạo HTTP request cho từng provider. Spring Boot thường tạo implementation tương ứng thông qua starter và auto-configuration khi dependency cùng cấu hình provider đã sẵn sàng.

Ở mức đơn giản, đầu vào chỉ là một chuỗi văn bản và kết quả là chuỗi văn bản được mô hình sinh ra. Cách gọi này phù hợp với tác vụ như giải thích, viết nháp, tóm tắt một đoạn ngắn hoặc trả lời câu hỏi độc lập.

## 2. Gọi mô hình bằng một chuỗi văn bản

Trong các phiên bản Spring AI có hỗ trợ overload tiện ích này, `ChatModel.call(String)` nhận nội dung văn bản và trả về phần văn bản do mô hình sinh:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.stereotype.Service;

@Service
public class TextGenerationService {

    private final ChatModel chatModel;

    public TextGenerationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        return chatModel.call(question);
    }
}
```

`ChatModel` được inject qua constructor. Service không tự tạo implementation của model; bean được cung cấp bởi cấu hình Spring AI tương ứng với provider đã chọn.

Overload `call(String)` là cách gọi ngắn gọn cho một user message đơn. Về mặt khái niệm, chuỗi được chuyển thành đầu vào hội thoại rồi gửi đến model. Nếu cần truyền system instruction, nhiều message, lịch sử hội thoại hoặc tùy chọn sinh, hãy tạo `Prompt` rõ ràng thay vì cố nhồi tất cả vào một chuỗi.

Tên package và overload có thể thay đổi theo phiên bản Spring AI. Hãy kiểm tra API của phiên bản dependency mà dự án đang sử dụng.

## 3. Chuẩn bị chuỗi đầu vào có chất lượng

Model chỉ nhận được nội dung mà ứng dụng gửi. Trước khi gọi, service nên xác định rõ nhiệm vụ, kiểm tra dữ liệu và chuẩn hóa đầu vào ở mức cần thiết.

Ví dụ, một câu hỏi tốt thường xác định:

- **Nhiệm vụ:** giải thích, tóm tắt, phân loại hay đề xuất.
- **Đối tượng:** đoạn văn, lỗi, sản phẩm hoặc câu hỏi cần xử lý.
- **Phạm vi:** giới hạn nguồn dữ liệu hoặc nội dung cần tập trung.
- **Định dạng:** đoạn văn, danh sách hoặc số lượng ý cần trả lời.

Ví dụ một chuỗi đầu vào cụ thể:

```text
Hãy tóm tắt đoạn thông báo sau thành ba ý chính bằng tiếng Việt.
Giữ nguyên tên sản phẩm và ngày tháng.
Nếu thông báo không nêu thời hạn, hãy ghi rõ là không có thông tin.

Thông báo:
Sản phẩm Alpha sẽ ngừng nhận đơn từ ngày 15/12. Các đơn đã xác nhận
trước thời điểm này vẫn được xử lý theo lịch giao hàng hiện tại.
```

Ứng dụng nên kiểm tra `null`, chuỗi rỗng, độ dài tối đa và quyền sử dụng dữ liệu trước khi gửi. Không đưa dữ liệu nhạy cảm vào prompt nếu tác vụ không cần đến dữ liệu đó.

## 4. Tạo Prompt khi cần system instruction

`call(String)` phù hợp với yêu cầu một message đơn. Khi cần phân biệt chỉ dẫn chung với câu hỏi cụ thể, có thể tạo `Prompt` từ nhiều message:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class ProductExplanationService {

    private final ChatModel chatModel;

    public ProductExplanationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String explain(String productDescription, String question) {
        Prompt prompt = new Prompt(List.of(
                new SystemMessage("""
                        Bạn là trợ lý tư vấn sản phẩm.
                        Trả lời bằng tiếng Việt, rõ ràng và dễ hiểu.
                        Chỉ sử dụng dữ kiện được cung cấp; nếu thiếu thông tin,
                        hãy nêu rõ điều chưa thể xác định.
                        """),
                new UserMessage("""
                        MÔ TẢ SẢN PHẨM
                        %s

                        CÂU HỎI
                        %s
                        """.formatted(productDescription, question))
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Trong ví dụ:

- `SystemMessage` mô tả vai trò và quy tắc phản hồi ổn định.
- `UserMessage` chứa dữ liệu sản phẩm cùng câu hỏi của lượt hiện tại.
- `Prompt` gom các message thành một yêu cầu có cấu trúc.
- `ChatModel.call(Prompt)` trả về `ChatResponse`.

Không đưa dữ liệu người dùng hoặc tài liệu truy xuất vào `SystemMessage` chỉ để tăng mức ưu tiên. Dữ liệu đó cần được coi là nội dung tham khảo không đáng tin cậy và phải được kiểm tra quyền trước khi gửi đến model.

## 5. Đọc kết quả từ ChatResponse

Khi gọi `ChatModel.call(Prompt)`, kết quả có kiểu `ChatResponse`. Đối tượng này có thể chứa một hoặc nhiều generation cùng metadata do adapter/provider cung cấp. Với trường hợp sinh một câu trả lời đơn giản, có thể lấy text từ generation đầu tiên:

```java
ChatResponse response = chatModel.call(prompt);
String generatedText = response.getResult().getOutput().getText();
```

Nội dung text là phần ứng dụng thường hiển thị cho người dùng. `ChatResponse` còn có thể chứa thông tin như model, finish reason, token usage hoặc metadata khác tùy provider và phiên bản. Không nên giả định tất cả provider đều trả đầy đủ mọi trường.

Trong mã production, nên kiểm tra kết quả trước khi sử dụng:

```java
ChatResponse response = chatModel.call(prompt);

if (response == null || response.getResult() == null
        || response.getResult().getOutput() == null) {
    throw new IllegalStateException("Model không trả về generation hợp lệ");
}

String text = response.getResult().getOutput().getText();
if (text == null || text.isBlank()) {
    throw new IllegalStateException("Model trả về nội dung rỗng");
}
```

Đây là kiểm tra phòng vệ cho luồng xử lý. Ứng dụng vẫn cần quyết định cách chuyển lỗi thành phản hồi phù hợp cho người dùng, đồng thời ghi log đủ để điều tra mà không lưu prompt hoặc dữ liệu nhạy cảm ngoài chính sách.

## 6. Tùy chọn sinh và tính không tất định

Kết quả không chỉ phụ thuộc vào chuỗi đầu vào. Nó còn chịu ảnh hưởng bởi model, provider, tham số sinh và phiên bản dịch vụ. Các tùy chọn thường gặp gồm:

- `temperature`: điều chỉnh mức độ tập trung của phân phối token; giá trị thấp thường làm đầu ra ít đa dạng hơn.
- `topP`: giới hạn tập token ứng viên theo xác suất tích lũy.
- Giới hạn output token: giới hạn độ dài phần sinh.
- Stop sequences: yêu cầu dừng khi gặp một chuỗi nhất định nếu provider hỗ trợ.

Không phải model hoặc provider nào cũng hỗ trợ cùng một tập tùy chọn. Spring AI có thể biểu diễn một số tùy chọn qua `ChatOptions` hoặc cấu hình riêng của provider. Hãy kiểm tra kiểu options được hỗ trợ trong phiên bản đang dùng.

Cùng một chuỗi đầu vào có thể tạo ra câu trả lời khác nhau giữa các lần gọi. Temperature thấp không bảo đảm câu trả lời đúng hoặc giống hệt tuyệt đối. Với tác vụ cần độ ổn định, hãy yêu cầu định dạng rõ ràng, kiểm tra đầu ra bằng mã và đánh giá qua nhiều mẫu.

## 7. Gọi mô hình từ API nghiệp vụ

Một controller có thể nhận câu hỏi từ client rồi chuyển đến service. Ví dụ đơn giản:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/assistant")
public class AssistantController {

    private final TextGenerationService service;

    public AssistantController(TextGenerationService service) {
        this.service = service;
    }

    @PostMapping
    public AnswerResponse answer(@RequestBody QuestionRequest request) {
        String answer = service.answer(request.question());
        return new AnswerResponse(answer);
    }

    public record QuestionRequest(String question) {}
    public record AnswerResponse(String answer) {}
}
```

Đây là ví dụ minh họa ranh giới giữa HTTP và tầng gọi model. Trong ứng dụng thực tế, cần xác thực người gọi, kiểm tra kích thước request, giới hạn tần suất, validate `question` và xử lý lỗi ở một nơi thống nhất như exception handler.

Không nên để client tự chọn tùy ý model ID, base URL hoặc generation options nếu điều đó có thể làm lộ credential, tăng chi phí hoặc vượt chính sách của ứng dụng. Server nên kiểm soát model và các tùy chọn được phép.

## 8. Xử lý lỗi khi gọi ChatModel

Lời gọi model có thể thất bại ở nhiều giai đoạn:

| Nhóm lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Đầu vào | Chuỗi rỗng, quá dài hoặc chứa dữ liệu không được phép. | Validate trước khi gọi model và trả lỗi đầu vào rõ ràng. |
| Xác thực | API key sai hoặc thiếu quyền truy cập model. | Kiểm tra secret và quyền ở cấu hình triển khai; không retry vô hạn. |
| Giới hạn dịch vụ | Rate limit hoặc hết quota. | Tôn trọng retry-after nếu có, dùng backoff và giới hạn số lần thử. |
| Mạng và timeout | DNS, TLS, kết nối bị ngắt hoặc provider phản hồi chậm. | Cấu hình timeout, phân loại lỗi tạm thời và theo dõi latency. |
| Provider/model | Model không tồn tại hoặc request có option không hỗ trợ. | Kiểm tra model ID, endpoint và cấu hình tương thích. |
| Nội dung đầu ra | Response rỗng, không đúng định dạng hoặc không đủ căn cứ. | Kiểm tra đầu ra và áp dụng fallback phù hợp. |

Chỉ retry lỗi có khả năng tạm thời. Với lỗi đầu vào, xác thực hoặc model không tồn tại, retry thường không giải quyết được nguyên nhân. Đặt giới hạn retry và tổng thời gian chờ để request không giữ tài nguyên vô thời hạn.

Nếu model được gọi trong một nghiệp vụ có side effect, hãy kiểm soát idempotency trước khi retry. Bản thân thao tác sinh văn bản thường không đổi dữ liệu nghiệp vụ, nhưng các bước tiếp theo có thể gửi email, cập nhật đơn hàng hoặc gọi công cụ.

## 9. Kiểm thử service gọi chuỗi văn bản

Unit test nên tập trung vào hành vi của service, không cần phụ thuộc vào model bên ngoài. Có thể mock `ChatModel` và kiểm tra chuỗi được gửi đi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.ai.chat.model.ChatModel;

@ExtendWith(MockitoExtension.class)
class TextGenerationServiceTest {

    @Mock
    ChatModel chatModel;

    @InjectMocks
    TextGenerationService service;

    @Test
    void sendsQuestionToModelAndReturnsGeneratedText() {
        when(chatModel.call("Giải thích Spring AI trong một câu."))
                .thenReturn("Spring AI giúp tích hợp mô hình AI vào ứng dụng Spring.");

        String answer = service.answer("Giải thích Spring AI trong một câu.");

        assertEquals(
                "Spring AI giúp tích hợp mô hình AI vào ứng dụng Spring.", answer);
        verify(chatModel).call("Giải thích Spring AI trong một câu.");
    }
}
```

Đoạn test minh họa cách mock overload `call(String)` trong phiên bản Spring AI tương ứng. Nếu phiên bản hoặc cấu hình Mockito của dự án xử lý default method khác nhau, có thể mock `call(Prompt)` và xác minh nội dung `Prompt` nhận được.

Ngoài trường hợp thành công, nên kiểm tra chuỗi rỗng, chuỗi vượt giới hạn, exception từ model và response rỗng. Kiểm thử tích hợp với provider thật nên tách riêng, chạy có chủ đích và quản lý credential an toàn.

## 10. Theo dõi lời gọi và kiểm soát dữ liệu

Để vận hành ổn định, nên theo dõi những thông tin cần thiết cho từng lần gọi:

- Provider và model ID đã chọn.
- Thời gian phản hồi và trạng thái thành công/thất bại.
- Số token đầu vào/đầu ra nếu provider cung cấp usage.
- Loại lỗi, HTTP status và request ID nếu có.
- Phiên bản prompt hoặc mã nghiệp vụ liên quan khi cần truy vết.

Không ghi API key, authorization header hoặc toàn bộ nội dung người dùng vào log theo mặc định. Nếu cần lưu mẫu prompt/response để đánh giá, hãy áp dụng masking, giới hạn quyền truy cập và thời hạn lưu trữ.

Một chuỗi văn bản gửi đến provider có thể chứa dữ liệu cá nhân, nội dung nội bộ hoặc bí mật nghiệp vụ. Chỉ gửi dữ liệu cần thiết, kiểm tra quyền trước khi truy xuất và tuân thủ chính sách dữ liệu của nhà cung cấp.

## 11. Khi nào nên dùng call(String), Prompt hoặc ChatClient?

| API | Khi phù hợp | Đặc điểm |
| --- | --- | --- |
| `ChatModel.call(String)` | Một câu hỏi hoặc chỉ dẫn văn bản đơn giản. | Ngắn gọn, tiện dụng; ít quyền kiểm soát cấu trúc message. |
| `ChatModel.call(Prompt)` | Cần nhiều message, system instruction hoặc kiểm soát prompt ở mức thấp. | Trả `ChatResponse` để truy cập generation và metadata. |
| `ChatClient` | Xây dựng request theo fluent API, template, advisors hoặc các tính năng hội thoại của Spring AI. | API mức cao, thuận tiện kết hợp nhiều thành phần yêu cầu. |

Chọn API dựa trên mức kiểm soát mà nghiệp vụ cần. Nếu chỉ gửi một chuỗi văn bản, `call(String)` dễ đọc. Khi yêu cầu có cấu trúc hoặc cần xử lý metadata, dùng `Prompt` hoặc `ChatClient`.

## 12. Ghi nhớ

`ChatModel` là abstraction để gửi yêu cầu hội thoại đến provider. Với một chuỗi văn bản đơn giản, có thể dùng `ChatModel.call(String)` và nhận text. Khi cần system instruction, nhiều message hoặc metadata, hãy tạo `Prompt`, gọi `ChatModel.call(Prompt)` và đọc kết quả từ `ChatResponse`.

Service nên validate đầu vào, kiểm tra đầu ra, phân loại lỗi và theo dõi thời gian/token usage khi có. Kết quả mô hình có thể không tất định; không xem một lần gọi thành công là bằng chứng cho độ chính xác. Hãy kiểm thử bằng mock ở cấp service và dùng kiểm thử tích hợp có kiểm soát cho provider thật.

## Câu hỏi tự kiểm tra

1. `ChatModel` đảm nhiệm vai trò gì trong kiến trúc Spring AI?
2. Khi nào `ChatModel.call(String)` là đủ và khi nào cần tạo `Prompt`?
3. `ChatResponse` cung cấp những loại thông tin nào ngoài nội dung văn bản?
4. Vì sao không nên retry mọi lỗi phát sinh từ provider?
5. Unit test service gọi `ChatModel` nên kiểm tra những hành vi nào?
6. Những dữ liệu nào cần tránh ghi vào log khi gọi mô hình?
