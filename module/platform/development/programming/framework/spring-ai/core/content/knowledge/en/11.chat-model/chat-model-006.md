# Truyền tùy chọn riêng cho một lần gọi

Một ứng dụng Spring AI thường dùng cùng một `ChatModel` cho nhiều tác vụ: phân loại, tóm tắt, hỏi đáp hoặc tạo nội dung. Các tác vụ này có thể cần model và tham số sinh khác nhau. Thay vì đổi cấu hình chung của bean mỗi khi có request, ứng dụng có thể gắn `ChatOptions` vào `Prompt` của lần gọi đó.

`ChatModel` nhận `Prompt` và thực hiện lời gọi. Khi `Prompt` mang theo `ChatOptions`, provider integration có thể dùng các giá trị này để cấu hình request tương ứng. Nhờ vậy, một bean `ChatModel` có thể phục vụ nhiều use case với cấu hình riêng cho từng lần gọi, trong phạm vi các options mà provider và model hỗ trợ.

## 1. ChatOptions nằm ở đâu trong lời gọi ChatModel?

`Prompt` chứa hai nhóm thông tin chính:

- Danh sách message, chẳng hạn `SystemMessage` và `UserMessage`, mô tả nội dung hội thoại.
- `ChatOptions`, mô tả cách model được yêu cầu xử lý prompt.

Luồng xử lý có thể hình dung như sau:

```mermaid
flowchart TD
    A[Use case xác định tác vụ] --> B[Tạo message]
    A --> C[Tạo ChatOptions riêng]
    B --> D[Prompt: messages + options]
    C --> D
    D --> E[ChatModel.call]
    E --> F[Provider integration]
    F --> G[Request tới model]
    G --> H[ChatResponse]
    H --> I[Kiểm tra và xử lý kết quả]
```

`ChatOptions` không phải một lời gọi độc lập và cũng không thay thế `Prompt`. Nó được gắn vào prompt để provider biết các tham số cần áp dụng cho request hiện tại.

## 2. Tạo ChatOptions riêng cho một lần gọi

Các options chung được định nghĩa trong abstraction `ChatOptions`. Khi cần cấu hình cụ thể cho một provider, có thể dùng implementation options của provider đó. Ví dụ với OpenAI, `OpenAiChatOptions` cung cấp builder:

```java
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

ChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .temperature(0.2)
        .topP(0.9)
        .build();
```

Ví dụ chọn model và đặt các tham số sinh cho một request. `gpt-4o-mini` chỉ là model ID minh họa; hãy thay bằng model được tài khoản, endpoint và phiên bản API hiện tại hỗ trợ. `temperature` và `topP` cũng cần nằm trong miền giá trị mà model chấp nhận.

Biến có kiểu `ChatOptions` cho phép phần code sử dụng prompt làm việc với abstraction chung. Tuy nhiên, builder `OpenAiChatOptions` vẫn gắn với OpenAI. Khi chuyển sang provider khác, cần dùng options class tương ứng và kiểm tra khả năng ánh xạ các trường.

## 3. Gắn options vào Prompt rồi gọi ChatModel

Constructor của `Prompt` có thể nhận danh sách message và options. Khi truyền prompt cho `ChatModel.call(...)`, cấu hình riêng sẽ đi cùng request:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.stereotype.Service;

@Service
class ClassificationService {

    private final ChatModel chatModel;

    ClassificationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String classify(String description) {
        ChatOptions options = OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.1)
                .build();

        Prompt prompt = new Prompt(
                List.of(
                        new SystemMessage("Chọn đúng một nhãn: BOOK, DEVICE hoặc OTHER. Chỉ trả về nhãn."),
                        new UserMessage(description)
                ),
                options
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Trong ví dụ, options được tạo bên trong phương thức `classify`, nên nó gắn với lần gọi đang xử lý. `ChatModel` vẫn được inject như một bean dùng chung. Service không cần thay đổi cấu hình toàn cục của model để đặt temperature riêng cho tác vụ phân loại.

Kết quả vẫn phải được kiểm tra. Với tác vụ phân loại, ứng dụng nên xác nhận nội dung trả về thuộc tập `BOOK`, `DEVICE`, `OTHER`; temperature thấp không bảo đảm model luôn chọn đúng nhãn.

## 4. Chọn options theo loại tác vụ

Một ứng dụng có thể định nghĩa cấu hình riêng cho từng use case. Ví dụ:

```java
enum AiTask {
    CLASSIFICATION,
    SUMMARY,
    CREATIVE_WRITING
}

ChatOptions optionsFor(AiTask task) {
    return switch (task) {
        case CLASSIFICATION -> OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.1)
                .build();
        case SUMMARY -> OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.3)
                .build();
        case CREATIVE_WRITING -> OpenAiChatOptions.builder()
                .model("gpt-4o")
                .temperature(0.8)
                .build();
    };
}
```

Đây là ví dụ minh họa cách tổ chức chính sách theo tác vụ. Model ID và temperature chỉ là giá trị khởi đầu; cần đánh giá bằng dữ liệu đại diện, chi phí và khả năng thực tế. Trong code hoàn chỉnh, đặt phương thức này trong một service hoặc factory và import `OpenAiChatOptions`.

Không lấy tên model tùy ý từ request của người dùng rồi đưa thẳng vào options. Hãy ánh xạ tác vụ sang một tập model được cho phép, do ứng dụng hoặc cấu hình vận hành kiểm soát. Điều này ngăn người dùng tự chọn model đắt hơn, model không được phê duyệt hoặc model không phù hợp với chính sách dữ liệu.

## 5. Phân biệt cấu hình mặc định và options cấp request

Provider thường có thể được cấu hình mặc định qua `application.yml`, ví dụ:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.5
```

Đây là cấu hình chung mà auto-configuration dùng để tạo OpenAI `ChatModel`. Một `Prompt` cụ thể có thể mang options riêng để điều chỉnh request cho một tác vụ.

| Phạm vi | Mục đích | Ví dụ |
| --- | --- | --- |
| Cấu hình provider/model | Đặt mặc định cho bean và ứng dụng | Model mặc định, endpoint, API key, temperature mặc định |
| `ChatOptions` trong `Prompt` | Điều chỉnh một lần gọi | Chọn model trong allowlist hoặc temperature riêng cho phân loại |
| Quy tắc nghiệp vụ | Quyết định tác vụ được phép dùng cấu hình nào | Tác vụ tài chính chỉ dùng model đã được phê duyệt |

Thông thường, options cấp request được dùng để ghi đè các giá trị mặc định tương ứng. Tuy nhiên, cách hợp nhất các trường có giá trị và trường bị bỏ trống phụ thuộc implementation cùng phiên bản provider. Một số integration có thể kết hợp các trường không null với mặc định; một số API có cách xử lý khác. Hãy kiểm tra tài liệu của phiên bản đang dùng và xác minh request trong môi trường thử nghiệm. Không dựa vào giá trị ngầm định nếu nó ảnh hưởng đến chi phí, model hoặc chính sách dữ liệu.

## 6. Không thay đổi cấu hình dùng chung giữa các request

Một `ChatModel` thường được dùng đồng thời bởi nhiều request. Nếu ứng dụng sửa options mặc định của bean trước mỗi lần gọi, hai request có thể ảnh hưởng lẫn nhau: request phân loại thay đổi temperature trong lúc request tóm tắt đang chạy.

Hãy tạo options cho từng prompt và truyền chúng cùng lần gọi tương ứng. Tránh lưu một options object có thể thay đổi ở biến dùng chung rồi cập nhật nó theo request. Cách này giữ cấu hình của từng tác vụ tách biệt và giảm lỗi do tranh chấp trạng thái trong môi trường đa luồng.

## 7. Truyền options cho lời gọi streaming

Nếu cần streaming, nguyên tắc vẫn là tạo `Prompt` chứa message và options trước khi gửi đến API streaming mà phiên bản Spring AI/provider hỗ trợ:

```java
import reactor.core.publisher.Flux;

Prompt prompt = new Prompt(
        List.of(new UserMessage("Tóm tắt tài liệu sau: " + documentText)),
        OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.3)
                .build()
);

Flux<ChatResponse> responses = chatModel.stream(prompt);
```

`stream(prompt)` trả về các phần response theo thời gian thay vì đợi một response hoàn chỉnh. Kiểu trả về và cách tiêu thụ cụ thể cần đối chiếu API của phiên bản Spring AI đang dùng. Tầng ứng dụng vẫn phải xử lý lỗi giữa luồng, hủy subscription và trạng thái kết thúc. Không thực hiện hành động nghiệp vụ dựa trên một phần nội dung chưa hoàn tất.

## 8. Chọn và xác thực options

Trước khi gửi request, hãy kiểm tra:

- Model được chọn nằm trong allowlist và tài khoản có quyền sử dụng.
- Provider/model hỗ trợ từng tham số được đặt.
- Temperature, top-p, top-k và penalty nằm trong miền API chấp nhận.
- Giới hạn đầu ra phù hợp với context window và độ dài kết quả mong muốn.
- Tác vụ có được phép gửi dữ liệu đến provider/model đó theo chính sách của ứng dụng không.
- Cấu hình không làm vượt ngân sách hoặc giới hạn tốc độ dự kiến.

Không phải mọi provider đều hỗ trợ cùng một tập `ChatOptions`. Một trường trong abstraction chung có thể không được provider ánh xạ, hoặc có thể bị API từ chối. Nếu ứng dụng cần một tính năng bắt buộc, hãy xác nhận khả năng của model đích thay vì chỉ dựa vào việc code biên dịch được.

## 9. Quan sát options đã áp dụng

Khi điều tra chất lượng hoặc chi phí, cần biết request đã yêu cầu cấu hình nào và provider thực tế trả về thông tin gì. Có thể ghi nhận:

- Provider và model ID được chọn.
- Loại tác vụ và phiên bản chính sách chọn options.
- Các tham số ứng dụng truyền trong prompt.
- Correlation ID, thời gian, trạng thái, số lần retry và token usage nếu có.
- Metadata model hoặc lý do kết thúc trong `ChatResponse` khi provider cung cấp.

Phân biệt options ứng dụng yêu cầu với metadata provider xác nhận. Không phải API nào cũng trả lại đầy đủ temperature hoặc mọi tham số đã dùng. Không ghi API key, access token hoặc prompt chứa dữ liệu nhạy cảm vào log thông thường.

## 10. Kiểm thử options theo từng lần gọi

Unit test nên xác minh service tạo đúng options cho từng use case và gắn chúng vào `Prompt` được truyền đến `ChatModel`. Có thể mock `ChatModel` để kiểm tra prompt nhận được mà không cần gọi API thật.

Các tình huống cần kiểm tra:

1. Tác vụ phân loại tạo đúng model và temperature đã quy định.
2. Tác vụ tóm tắt dùng options riêng mà không làm thay đổi cấu hình của request khác.
3. Model ID ngoài allowlist bị từ chối trước khi gọi provider.
4. Tham số ngoài miền hoặc không được provider hỗ trợ tạo lỗi có thể giải thích.
5. Kết quả vẫn được xác thực dù đã dùng temperature thấp.
6. Lời gọi streaming xử lý được lỗi giữa luồng và tín hiệu hủy.

Integration test với provider thật nên chạy trong môi trường kiểm soát credential, quota và ngân sách. Vì đầu ra model không tất định, đánh giá theo nhãn hợp lệ, schema, ràng buộc hoặc rubric qua nhiều lần chạy thay vì so sánh nguyên văn một câu trả lời.

## 11. Tự kiểm tra

1. `Prompt` mang `ChatOptions` đến `ChatModel` bằng cách nào?
2. Vì sao nên tạo options riêng cho từng lần gọi thay vì sửa cấu hình của bean dùng chung?
3. Cấu hình provider mặc định và options cấp request khác nhau ở phạm vi áp dụng nào?
4. Vì sao quy tắc hợp nhất options cần được xác minh theo provider và phiên bản?
5. Khi định tuyến tác vụ đến nhiều model, vì sao cần allowlist thay vì nhận model ID trực tiếp từ client?
6. Những thông tin nào giúp truy vết options đã dùng mà không làm lộ dữ liệu nhạy cảm?

Truyền `ChatOptions` qua `Prompt` giúp `ChatModel` nhận cấu hình riêng cho từng lần gọi. Hãy tạo options dựa trên use case, giới hạn model và tham số bằng chính sách ứng dụng, không sửa trạng thái dùng chung giữa các request, rồi kiểm tra response và metadata sau khi model xử lý.
