# Gắn ChatOptions vào Prompt

`Prompt` mô tả đầu vào mà ứng dụng gửi đến mô hình, còn `ChatOptions` mô tả cách mô hình nên xử lý đầu vào đó. Trong Spring AI, có thể gắn `ChatOptions` trực tiếp vào `Prompt` để mỗi lần gọi mang theo lựa chọn model và các tham số sinh nội dung phù hợp với tác vụ.

Tách message khỏi options giúp ứng dụng quản lý rõ hai phần: nội dung hội thoại và cấu hình suy luận. Cùng một câu hỏi có thể được gửi với cấu hình khác nhau cho tác vụ phân loại, tóm tắt hoặc sáng tạo. Các tùy chọn cụ thể được hỗ trợ phụ thuộc provider, model và phiên bản API.

## 1. ChatOptions có vai trò gì?

`ChatOptions` là abstraction của Spring AI dành cho các tham số điều khiển một lần gọi chat. Tùy provider, options có thể bao gồm:

| Tùy chọn | Ý nghĩa | Tác động thường gặp |
| --- | --- | --- |
| `model` | Model hoặc đích xử lý được chọn | Quyết định model nào nhận request |
| `temperature` | Điều chỉnh độ tập trung của phân phối khi lấy mẫu | Thấp thường ít đa dạng hơn; cao thường tạo nhiều biến thể hơn |
| `topP` | Giới hạn tập token theo xác suất tích lũy | Điều chỉnh phạm vi token được cân nhắc khi lấy mẫu |
| `topK` | Giới hạn số token ứng viên có điểm cao nhất | Chỉ có ở một số model/provider |
| `maxTokens` hoặc giới hạn token đầu ra tương ứng | Giới hạn độ dài phần sinh | Kiểm soát độ dài và chi phí đầu ra |
| `stopSequences` | Các chuỗi có thể làm quá trình sinh dừng lại | Hữu ích khi cần giới hạn định dạng hoặc phần kết quả |
| Penalty | Điều chỉnh xu hướng lặp hoặc sử dụng token | Có thể ảnh hưởng độ lặp và cách diễn đạt |

Tên thuộc tính và cách hỗ trợ không đồng nhất giữa các provider. Một số tham số có thể bị bỏ qua, bị giới hạn hoặc bị từ chối nếu model không hỗ trợ. Vì vậy, `ChatOptions` cung cấp hợp đồng chung, còn implementation của provider quyết định cách ánh xạ từng giá trị sang API thực tế.

`ChatOptions` không phải message và không thay thế `SystemMessage` hay `UserMessage`. Message cho biết nội dung cần xử lý; options điều khiển cách model thực hiện việc sinh kết quả.

## 2. Tạo options cho provider

Có thể dùng kiểu options chuyên biệt do provider cung cấp. Ví dụ với OpenAI, `OpenAiChatOptions` triển khai hợp đồng `ChatOptions` và cung cấp builder để cấu hình các tham số mà OpenAI integration hỗ trợ:

```java
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

ChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .temperature(0.2)
        .topP(0.9)
        .maxTokens(400)
        .build();
```

Ví dụ chọn một model, đặt temperature thấp và giới hạn đầu ra. Model ID và các tham số cần được kiểm tra với phiên bản starter, API và model đang sử dụng. Nếu phiên bản API/provider dùng tên giới hạn token khác, hãy dùng thuộc tính tương ứng được tài liệu của phiên bản đó hỗ trợ.

Khai báo biến với kiểu `ChatOptions` giúp phần code gọi model phụ thuộc vào abstraction chung. Builder vẫn là kiểu riêng của OpenAI, vì vậy phần tạo options còn gắn với provider. Với provider khác, dùng kiểu options tương ứng của integration đó.

## 3. Gắn ChatOptions trực tiếp vào Prompt

`Prompt` có thể nhận danh sách message cùng một đối tượng `ChatOptions`. Khi gọi `ChatModel`, options đi cùng prompt đến implementation của provider:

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
class ProductClassificationService {

    private final ChatModel chatModel;

    ProductClassificationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String classify(String productDescription) {
        ChatOptions options = OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.1)
                .maxTokens(80)
                .build();

        Prompt prompt = new Prompt(
                List.of(
                        new SystemMessage("Phân loại sản phẩm vào một nhãn trong: BOOK, DEVICE, OTHER. Chỉ trả về nhãn."),
                        new UserMessage(productDescription)
                ),
                options
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Ở đây, nội dung message và cấu hình sinh được tạo cùng lúc. `ChatModel` nhận một `Prompt` duy nhất, trong đó có danh sách message và options. Service có thể tạo options khác nhau cho các tác vụ khác mà không phải thay đổi nội dung message.

Temperature thấp phù hợp với mục tiêu giảm biến thiên trong phân loại, nhưng không bảo đảm nhãn luôn đúng. Ứng dụng vẫn cần kiểm tra kết quả thuộc tập nhãn cho phép và xử lý trường hợp model trả về nội dung ngoài dự kiến.

## 4. Gắn options khi dùng ChatClient

Nếu ứng dụng sử dụng `ChatClient`, có thể truyền options ở cấp request bằng `.options(...)`. Đây là cách thuận tiện khi không cần tự khởi tạo `Prompt`:

```java
String summary = chatClient.prompt()
        .options(OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.4)
                .maxTokens(300)
                .build())
        .system("Tóm tắt ngắn gọn, giữ nguyên các dữ kiện quan trọng.")
        .user(documentText)
        .call()
        .content();
```

Options được gắn với lần gọi này. Những lời gọi khác trên cùng `ChatClient` có thể dùng options khác. Điều đó hữu ích khi một ứng dụng có nhiều use case nhưng muốn chia sẻ cùng cấu hình kết nối/provider.

Không nên tạo một đối tượng options dùng chung rồi sửa đổi trạng thái của nó theo từng request. Hãy tạo options cho từng cấu hình cần dùng và giữ việc tạo cấu hình ở một nơi dễ kiểm soát.

## 5. Kết hợp options mặc định và options của từng request

Ứng dụng thường có một cấu hình mặc định ở cấp provider, ví dụ trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.5
          max-tokens: 600
```

Đây là cấu hình mặc định được auto-configuration đưa vào model OpenAI. Một request cụ thể có thể gắn options riêng trong `Prompt` hoặc qua `ChatClient` để điều chỉnh hành vi cho tác vụ đó.

Về mặt thiết kế, hãy phân biệt:

- **Cấu hình mặc định:** áp dụng cho những request không chỉ định giá trị khác; thích hợp cho model mặc định, giới hạn và tham số chung của ứng dụng.
- **Options cấp request:** gắn với một prompt hoặc một lần gọi cụ thể; thích hợp khi tác vụ cần model hoặc tham số khác.

Thông thường, giá trị được chỉ định ở request có thể ghi đè giá trị mặc định tương ứng. Những trường không được chỉ định có thể tiếp tục dùng cấu hình mặc định hoặc mặc định của provider. Quy tắc hợp nhất cụ thể tùy implementation và phiên bản; hãy xác minh với starter đang dùng, đặc biệt khi cần biết chính xác model hoặc giới hạn đầu ra thực tế.

Không nên giả định mọi trường đều được hợp nhất giống nhau. Một số API xem options được truyền vào là một cấu hình hoàn chỉnh; provider khác có thể kết hợp các trường không null với mặc định. Hãy kiểm tra request thực tế trong môi trường thử nghiệm và tránh phụ thuộc vào giá trị ngầm định quan trọng.

## 6. Chọn options theo mục tiêu tác vụ

Một cấu hình phù hợp phụ thuộc loại công việc. Bảng dưới đây là điểm bắt đầu để thử nghiệm, không phải giá trị tối ưu cho mọi model:

| Tác vụ | Hướng cấu hình | Điều cần đánh giá |
| --- | --- | --- |
| Phân loại theo nhãn cố định | Temperature thấp, giới hạn đầu ra ngắn, yêu cầu nhãn rõ ràng | Tỷ lệ đúng nhãn, nhãn ngoài tập và trường hợp không chắc chắn |
| Trích xuất dữ liệu | Temperature thấp, schema rõ, giới hạn token đủ cho cấu trúc | Khả năng parse, trường thiếu, kiểu và miền giá trị |
| Tóm tắt | Giới hạn đầu ra theo độ dài mong muốn; temperature vừa phải | Độ bao phủ, dữ kiện bị bỏ sót và mức độ bịa thông tin |
| Viết nội dung sáng tạo | Có thể tăng temperature và cho phép đầu ra dài hơn | Tính đa dạng, mức phù hợp và chi phí |
| Hỏi đáp theo tài liệu | Cấu hình ổn định, giới hạn output và ngữ cảnh phù hợp | Độ trung thành với nguồn, trích dẫn và câu trả lời khi thiếu dữ kiện |

Không nên điều chỉnh đồng thời nhiều tham số mà không có thiết kế thử nghiệm. Thay đổi từng yếu tố trên một bộ dữ liệu cố định giúp nhận biết tác động của temperature, top-p hoặc giới hạn token. Nếu provider khuyến nghị không đặt temperature và top-p cùng lúc, hãy tuân theo hướng dẫn của provider.

## 7. Kiểm tra giới hạn và tính hợp lệ của options

Trước khi gửi request, ứng dụng nên kiểm tra các giá trị cấu hình:

- Model ID có hợp lệ và tài khoản có quyền sử dụng không.
- Temperature, top-p, top-k và penalty có nằm trong miền được API chấp nhận không.
- Giới hạn token đầu ra có phù hợp với giới hạn model và context window không.
- Stop sequence có làm cắt kết quả quá sớm hoặc phá định dạng mong muốn không.
- Các tùy chọn có tương thích với capability của model như structured output, tool calling hoặc streaming không.

Giới hạn token đầu ra cần được tính cùng token đầu vào và context window. Nếu prompt quá dài, tăng giới hạn output không giải quyết được việc request vượt context. Nếu giới hạn output quá thấp, JSON hoặc câu trả lời có thể bị cắt giữa chừng.

Khi options đến từ cấu hình hoặc yêu cầu API của người dùng, không truyền thẳng các giá trị tùy ý xuống provider. Hãy dùng allowlist model, giới hạn miền tham số và quy tắc phân quyền để tránh người dùng thay đổi model hoặc làm tăng chi phí ngoài dự kiến.

## 8. Quan sát options đã dùng trong mỗi request

Khi chất lượng hoặc chi phí thay đổi, cần biết options nào thực sự được áp dụng. Có thể ghi nhận metadata không nhạy cảm như:

- Provider và model ID hoặc deployment được chọn.
- Các tham số được ứng dụng chỉ định ở cấp request.
- Phiên bản cấu hình mặc định và phiên bản prompt template.
- Correlation ID, thời gian, trạng thái, token usage và lý do kết thúc nếu provider cung cấp.
- Kết quả kiểm tra schema hoặc tiêu chí nghiệp vụ.

Không ghi API key, token xác thực hoặc toàn bộ prompt chứa dữ liệu nhạy cảm vào log thông thường. Nếu provider không trả lại một tham số đã áp dụng, hãy lưu cấu hình request ở tầng ứng dụng để có thể điều tra. Cần phân biệt giá trị ứng dụng yêu cầu với giá trị provider xác nhận thực tế.

## 9. Kiểm thử khi dùng ChatOptions

Unit test có thể kiểm tra việc ứng dụng tạo đúng options cho từng use case bằng cách mock `ChatModel` và kiểm tra `Prompt` được truyền vào. Điều này giúp xác nhận model, temperature và giới hạn token được thiết lập như mong muốn mà không cần gọi API thật.

Với integration test, hãy kiểm tra provider chấp nhận cấu hình, request thành công và response có thể được xử lý. Không nên chỉ dựa vào một response để kết luận temperature hoặc top-p đã tạo ra chất lượng mong muốn. Với tác vụ không tất định, chạy trên tập ví dụ nhiều lần và đánh giá theo schema, nhãn hợp lệ, độ trung thành dữ liệu hoặc rubric.

Một số tình huống cần kiểm thử:

1. Request không chỉ định options sử dụng được cấu hình mặc định.
2. Request có options riêng chọn đúng model và tham số đã định.
3. Model ID không hợp lệ hoặc tham số ngoài miền được xử lý rõ ràng.
4. Giới hạn output thấp gây kết quả bị cắt được phát hiện.
5. Kết quả vẫn được xác thực dù đã yêu cầu temperature thấp hoặc structured output.

## 10. Tự kiểm tra

1. `ChatOptions` mô tả điều gì và khác message trong `Prompt` ở điểm nào?
2. Vì sao `OpenAiChatOptions` có thể được gán cho biến kiểu `ChatOptions`?
3. Việc truyền options vào constructor của `Prompt` có tác dụng gì khi gọi `ChatModel`?
4. Khi dùng `ChatClient`, làm thế nào để chỉ áp dụng options cho một request?
5. Cấu hình mặc định và options cấp request phối hợp với nhau ra sao? Vì sao cần kiểm tra quy tắc hợp nhất của provider?
6. Vì sao temperature thấp và giới hạn token không bảo đảm kết quả đúng hoặc đầy đủ?
7. Cần ghi nhận thông tin nào để điều tra model và options đã dùng cho một request?

Gắn `ChatOptions` vào `Prompt` giúp mỗi lần gọi mô hình mang theo cấu hình phù hợp với tác vụ. Hãy chọn options dựa trên mục tiêu, kiểm tra capability và giới hạn của provider, phân biệt mặc định với cấu hình cấp request, rồi xác thực kết quả sau khi model phản hồi.
