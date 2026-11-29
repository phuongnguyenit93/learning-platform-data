# Vai trò của Spring AI giữa ứng dụng, mô hình và nhà cung cấp

Khi một ứng dụng Spring Boot cần dùng AI tạo sinh, ứng dụng phải gửi ngữ cảnh và yêu cầu đến một mô hình, nhận kết quả rồi đưa kết quả đó vào luồng nghiệp vụ. Ứng dụng cũng phải xử lý những khác biệt giữa các dịch vụ AI: cách xác thực, định dạng request, tùy chọn sinh nội dung, streaming và lỗi từ API.

Spring AI đứng ở giữa ứng dụng và các nhà cung cấp mô hình. Thư viện đưa ra các API Java quen thuộc để ứng dụng làm việc với mô hình, đồng thời cung cấp các phần tích hợp riêng cho từng nhà cung cấp. Nhờ đó, mã nghiệp vụ có thể tập trung vào mục đích của yêu cầu AI thay vì tự xây dựng HTTP request cho từng dịch vụ.

## 1. Phân biệt ứng dụng, Spring AI, nhà cung cấp và mô hình

Bốn thành phần này có trách nhiệm khác nhau:

| Thành phần | Vai trò | Ví dụ trách nhiệm |
| --- | --- | --- |
| Ứng dụng Spring Boot | Điều phối nghiệp vụ và quyết định khi nào cần AI | Kiểm tra quyền, lấy dữ liệu sản phẩm, tạo ngữ cảnh, gọi AI và kiểm tra kết quả trước khi trả về người dùng |
| Spring AI | Cung cấp abstraction và API Java thống nhất | Biểu diễn prompt, gọi mô hình, nhận response, hỗ trợ streaming và chuyển đổi đầu ra có cấu trúc |
| Nhà cung cấp (provider) | Cung cấp dịch vụ hoặc runtime để truy cập mô hình | Xác thực, endpoint, giới hạn sử dụng, tính phí, triển khai và các tính năng riêng của dịch vụ |
| Mô hình (model) | Thực hiện suy luận trên đầu vào để sinh đầu ra | Hiểu yêu cầu, tạo văn bản, phân tích hình ảnh hoặc thực hiện tác vụ theo khả năng của mô hình |

Ví dụ, một ứng dụng có thể dùng Spring AI để gọi một mô hình chat do OpenAI, Azure OpenAI, Anthropic, Amazon Bedrock hoặc một máy chủ Ollama cung cấp. Tên nhà cung cấp cho biết dịch vụ hoặc runtime được gọi; tên model cho biết mô hình hay deployment cụ thể được chọn trong dịch vụ đó. Hai khái niệm này không đồng nghĩa: một nhà cung cấp có thể cung cấp nhiều model, và cùng một họ model có thể được truy cập qua những hình thức triển khai khác nhau.

Spring AI không phải là mô hình AI và cũng không tự lưu trữ mọi mô hình. Nó là lớp tích hợp giúp ứng dụng giao tiếp với mô hình thông qua API và implementation tương ứng.

## 2. Spring AI nằm ở đâu trong kiến trúc

Luồng gọi chat thường đi qua các lớp sau:

```mermaid
flowchart LR
    A[Ứng dụng Spring Boot\nnghiệp vụ và dữ liệu] --> B[Spring AI API\nChatClient / ChatModel]
    B --> C[Provider integration\nimplementation cụ thể]
    C --> D[API hoặc runtime của provider]
    D --> E[Mô hình được chọn]
    E --> D --> C --> B --> A
```

Ở chiều gửi đi, ứng dụng chuẩn bị câu hỏi và ngữ cảnh. Spring AI biểu diễn chúng thành request theo abstraction chung, implementation của provider chuyển request sang giao thức và định dạng mà dịch vụ đó yêu cầu, rồi dịch vụ chuyển đầu vào đến model được chọn. Ở chiều trả về, dữ liệu từ provider được chuyển thành các kiểu response của Spring AI để ứng dụng xử lý.

Ranh giới này có ý nghĩa thực tế:

- Ứng dụng giữ quyền kiểm soát nghiệp vụ: dữ liệu nào được phép gửi, người dùng nào được gọi AI, kết quả cần được xác thực ra sao và khi nào phải từ chối.
- Spring AI gom các thao tác phổ biến vào API Java và che đi nhiều khác biệt giao tiếp giữa các provider.
- Provider integration đảm nhiệm chi tiết tích hợp của dịch vụ cụ thể, bao gồm cấu hình endpoint, xác thực, ánh xạ tùy chọn và chuyển đổi dữ liệu.
- Provider và model quyết định khả năng thực tế, giới hạn, độ trễ và chất lượng đầu ra.

Vì vậy, thay provider thường không đòi hỏi viết lại toàn bộ nghiệp vụ, nhưng vẫn có thể cần điều chỉnh cấu hình, tùy chọn và cách xử lý những tính năng riêng của model.

## 3. Các API nền tảng của Spring AI

Các kiểu API thường gặp tạo thành một chuỗi từ yêu cầu đến kết quả:

| API | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| `ChatModel` | Abstraction cấp thấp để gọi một mô hình chat | Khi cần kiểm soát trực tiếp `Prompt`, `ChatOptions` hoặc response |
| `ChatClient` | API fluent cấp cao, giúp xây dựng lời gọi chat dễ đọc | Trong service nghiệp vụ cần ghép system message, user message, template, output và streaming |
| `Prompt` | Biểu diễn đầu vào gửi đến mô hình, thường gồm các message và tùy chọn | Khi tạo request rõ ràng hoặc gọi trực tiếp `ChatModel` |
| `ChatResponse` | Kết quả có cấu trúc trả về từ `ChatModel`, có thể chứa một hay nhiều generation và metadata | Khi cần đọc nội dung, thông tin model hoặc metadata của lần sinh |

`ChatClient` thường được xây dựng dựa trên một `ChatModel`. Có thể hiểu `ChatClient` là giao diện tiện dụng cho luồng ứng dụng; `ChatModel` là hợp đồng gọi mô hình mà implementation của provider thực hiện.

### ChatModel: hợp đồng gọi mô hình

`ChatModel` cung cấp cách gọi mô hình qua một abstraction chung. Với lời gọi đồng bộ, ứng dụng truyền vào `Prompt` và nhận về `ChatResponse`:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
class DirectChatService {

    private final ChatModel chatModel;

    DirectChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String ask(String question) {
        Prompt prompt = new Prompt(new UserMessage(question));
        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Ví dụ tập trung vào đường đi cơ bản của dữ liệu. Trong ứng dụng thật, cần kiểm tra đầu vào, bổ sung chỉ dẫn hệ thống và ngữ cảnh được phép chia sẻ, đồng thời xử lý trường hợp response không có nội dung như mong đợi. Cấu hình provider tương ứng phải được cung cấp để Spring Boot tạo implementation `ChatModel`.

### ChatClient: API thuận tiện cho mã nghiệp vụ

Với phần lớn service ứng dụng, `ChatClient` giúp lời gọi rõ ràng hơn. Khi dùng starter của một provider và cấu hình hợp lệ, Spring AI có thể cung cấp `ChatClient.Builder` dựa trên `ChatModel` đã được cấu hình:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Service nghiệp vụ có thể sử dụng client đó:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class SupportAnswerService {

    private final ChatClient chatClient;

    SupportAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String answer(String question) {
        return chatClient.prompt()
                .system("Bạn là trợ lý hỗ trợ khách hàng. Trả lời rõ ràng và không tự bịa chính sách.")
                .user(question)
                .call()
                .content();
    }
}
```

`ChatClient` giúp ghép nhiều phần của một prompt theo cách dễ đọc. Ứng dụng vẫn chịu trách nhiệm quyết định nội dung system message, dữ liệu nào được đưa vào user message và cách kiểm tra câu trả lời.

### Prompt và ChatResponse: hai đầu của một lần gọi

`Prompt` mô tả điều ứng dụng gửi đi. Một prompt có thể chứa nhiều message với vai trò khác nhau, chẳng hạn system message định hướng hành vi và user message chứa yêu cầu hiện tại. Tùy provider và model, request còn có thể mang các `ChatOptions` như model được chọn, giới hạn token đầu ra hoặc tham số điều khiển cách sinh.

`ChatResponse` mô tả điều nhận về. Response chứa các generation; mỗi generation có output và có thể kèm metadata. Với ví dụ đơn giản, `getResult().getOutput().getText()` lấy văn bản của generation đầu tiên. Khi cần xử lý nhiều lựa chọn, lý do kết thúc hoặc thông tin sử dụng token, hãy đọc các phần tương ứng của response thay vì chỉ lấy chuỗi nội dung.

## 4. Provider integration giúp ứng dụng thay đổi đến mức nào?

Mỗi provider có implementation `ChatModel` riêng. Starter tương ứng thường cung cấp dependency, auto-configuration và các thuộc tính để thiết lập API key, endpoint, model cùng tùy chọn mặc định. Ứng dụng chọn một starter phù hợp, cấu hình thông tin kết nối qua cơ chế cấu hình của Spring Boot và inject abstraction cần dùng.

Khi chuyển sang provider khác, các phần có thể giữ nguyên thường là service sử dụng `ChatClient`, cấu trúc prompt và phần lớn logic nghiệp vụ. Những phần cần xem xét lại gồm:

- Dependency và thuộc tính cấu hình của provider mới.
- Tên model hoặc deployment, giới hạn token, giá trị mặc định và các `ChatOptions` được hỗ trợ.
- Khả năng streaming, structured output, function calling và đầu vào đa phương thức.
- Cách provider trả lỗi, giới hạn tốc độ, metadata và thông tin usage.
- Yêu cầu về vùng lưu trữ dữ liệu, quyền riêng tư, mạng nội bộ và chính sách vận hành.

Abstraction giúp giảm phụ thuộc vào giao thức cụ thể, nhưng không làm mọi provider có hành vi giống hệt nhau. Nếu ứng dụng phụ thuộc vào một tính năng riêng, hãy kiểm tra implementation và model đích có hỗ trợ tính năng đó hay không, rồi cô lập phần cấu hình hoặc logic đặc thù ở một ranh giới rõ ràng.

## 5. Những khả năng đi qua cùng ranh giới tích hợp

Sau khi có `ChatClient` hoặc `ChatModel`, ứng dụng có thể sử dụng các khả năng của Spring AI tùy theo provider và model:

- **Prompt template:** chèn dữ liệu nghiệp vụ vào mẫu prompt để tạo request nhất quán. Dữ liệu đưa vào template vẫn phải được kiểm tra và giới hạn.
- **Streaming:** nhận nội dung theo từng phần để giao diện có thể hiển thị dần. Với `ChatClient`, luồng nội dung có thể được lấy qua `stream().content()`; tầng web cần chuyển tiếp luồng và xử lý hủy kết nối.
- **Structured output:** chuyển kết quả sang DTO hoặc kiểu Java bằng cơ chế chuyển đổi đầu ra. Cần kiểm tra dữ liệu sau chuyển đổi vì nội dung do mô hình sinh không mặc nhiên hợp lệ.
- **Đa phương thức:** gửi thêm loại dữ liệu như hình ảnh hoặc âm thanh khi API, provider và model được chọn hỗ trợ. Không phải mọi model chat đều xử lý mọi phương thức đầu vào.

Các tính năng này là năng lực của cả chuỗi tích hợp. API chung có thể cung cấp cách biểu diễn thống nhất, nhưng khả năng cuối cùng vẫn phụ thuộc vào provider, model, phiên bản thư viện và cấu hình đang chạy.

## 6. Ranh giới trách nhiệm khi vận hành

Đặt Spring AI ở giữa không có nghĩa là giao toàn bộ quyết định cho thư viện. Ứng dụng cần giữ các trách nhiệm sau:

1. **Bảo vệ dữ liệu:** chỉ gửi dữ liệu cần thiết; loại bỏ bí mật, thông tin xác thực và dữ liệu cá nhân không cần cho tác vụ. API key nên được cấp qua biến môi trường hoặc hệ thống quản lý bí mật, không ghi cứng vào mã nguồn.
2. **Kiểm soát kết quả:** coi văn bản và structured output là dữ liệu chưa đáng tin cậy. Kiểm tra schema, quyền truy cập, quy tắc nghiệp vụ và các hành động có tác động trước khi sử dụng kết quả.
3. **Xử lý lỗi theo nguồn:** phân biệt lỗi cấu hình hoặc xác thực, lỗi mạng, timeout, giới hạn tốc độ, lỗi từ provider và trường hợp model trả về nội dung rỗng hay không phù hợp. Chỉ retry khi thao tác có thể lặp an toàn; dùng backoff và giới hạn số lần thử.
4. **Quan sát chi phí và chất lượng:** ghi nhận provider, model, thời gian xử lý, trạng thái, token usage nếu có và kết quả đánh giá phù hợp. Không ghi toàn bộ prompt hoặc response chứa dữ liệu nhạy cảm vào log.
5. **Kiểm thử có kiểm soát:** kiểm thử logic nghiệp vụ bằng mock hoặc implementation giả của abstraction, sau đó chạy một số integration test có chủ đích với provider thật. Không nên yêu cầu câu trả lời văn bản phải giống từng ký tự giữa các lần chạy.

Đầu ra của mô hình có tính không tất định: cùng một prompt vẫn có thể cho kết quả khác nhau do tham số sinh, phiên bản model, cập nhật phía provider hoặc ngữ cảnh vận hành. Vì vậy, kiểm thử nên xác minh cấu trúc, các ràng buộc và hành vi nghiệp vụ quan trọng thay vì so sánh toàn bộ câu chữ với một chuỗi cố định.

## 7. Cách chọn điểm tích hợp cho một tác vụ

Khi thiết kế một tính năng AI, hãy bắt đầu từ hợp đồng nghiệp vụ: đầu vào nào được phép, kết quả cần ở dạng gì, sai số nào chấp nhận được và tác vụ cần phản hồi đồng bộ hay streaming. Sau đó chọn provider và model dựa trên chất lượng cho tác vụ, hỗ trợ ngôn ngữ và phương thức dữ liệu, độ trễ, chi phí, giới hạn, vị trí xử lý dữ liệu và yêu cầu bảo mật.

Trong mã ứng dụng, ưu tiên inject `ChatClient` cho luồng hội thoại thông thường. Dùng `ChatModel` trực tiếp khi cần làm việc ở mức `Prompt`, `ChatOptions` hoặc `ChatResponse` chi tiết hơn. Giữ phần chọn provider và cấu hình model ở cấu hình triển khai; giữ quy tắc nghiệp vụ, kiểm tra dữ liệu và chính sách sử dụng AI trong lớp ứng dụng.

## 8. Tự kiểm tra

1. Trong kiến trúc trên, thành phần nào chịu trách nhiệm chuyển request chung của Spring AI sang giao thức riêng của một dịch vụ AI?
2. `ChatClient` và `ChatModel` khác nhau ở vai trò nào?
3. Vì sao thay provider có thể giữ nguyên phần lớn service nhưng vẫn cần kiểm tra lại tính năng structured output hoặc streaming?
4. Vì sao ứng dụng phải kiểm tra kết quả do mô hình sinh ra trước khi dùng kết quả để thực hiện nghiệp vụ?

Nếu có thể giải thích được đường đi từ service Spring Boot qua `ChatClient`/`ChatModel`, provider integration, dịch vụ provider đến model và ngược lại, bạn đã nắm được vị trí cũng như trách nhiệm cốt lõi của Spring AI.
