# Gọi mô hình bằng Prompt và nhận ChatResponse

`ChatModel` là abstraction cốt lõi của Spring AI để gửi một yêu cầu hội thoại đến mô hình và nhận kết quả. Ứng dụng chuẩn bị `Prompt`, gọi `ChatModel.call(...)`, sau đó đọc `ChatResponse` để lấy nội dung do mô hình sinh và metadata mà provider cung cấp. Nắm được luồng này giúp ta hiểu rõ phần việc của ứng dụng, Spring AI và model, đồng thời tạo nền tảng để dùng `ChatClient` ở mức trừu tượng cao hơn.

Trong `SPRING_AI_CORE`, `ChatModel` thường được Spring Boot tự cấu hình từ starter của provider đã chọn. Mã nghiệp vụ chỉ cần phụ thuộc vào interface `ChatModel`; provider adapter xử lý giao thức cụ thể. Các ví dụ Java dưới đây theo API phổ biến của Spring AI 1.x. Tên package, tùy chọn provider và một số chữ ký có thể thay đổi giữa các phiên bản, nên cần đối chiếu dependency BOM đang dùng.

## 1. ChatModel làm nhiệm vụ gì?

`ChatModel` đại diện cho một mô hình hội thoại có thể nhận prompt và trả phản hồi. Nó tách code ứng dụng khỏi chi tiết gọi API của từng nhà cung cấp. Ví dụ, ứng dụng có thể dùng một `ChatModel` được cấu hình cho OpenAI, Ollama hoặc provider khác mà phần service vẫn gọi cùng phương thức ở mức abstraction.

Luồng xử lý cơ bản:

1. Ứng dụng nhận yêu cầu và kiểm tra dữ liệu, quyền truy cập.
2. Ứng dụng tạo `Prompt` từ các message và tùy chọn cần thiết.
3. `ChatModel` chuyển prompt qua provider adapter.
4. Adapter gửi request đến model server hoặc dịch vụ từ xa.
5. Model thực hiện suy luận và provider trả kết quả.
6. Spring AI chuyển phản hồi thành `ChatResponse` để ứng dụng xử lý.

```mermaid
sequenceDiagram
    participant C as Controller / Use case
    participant M as ChatModel
    participant A as Provider adapter
    participant P as Model provider
    C->>C: Kiểm tra quyền và chuẩn bị dữ liệu
    C->>M: call(Prompt)
    M->>A: Chuyển prompt thành request provider
    A->>P: Gửi request
    P-->>A: Nội dung sinh và metadata
    A-->>M: ChatResponse
    M-->>C: ChatResponse
    C->>C: Kiểm tra và chuyển đổi kết quả
```

`ChatModel` thực hiện lời gọi suy luận. Nó không tự lấy dữ liệu nghiệp vụ từ database, không xác thực quyền người dùng và không đảm bảo câu trả lời luôn đúng. Những trách nhiệm đó thuộc về ứng dụng.

## 2. Phân biệt ChatModel, Prompt và ChatResponse

| Thành phần | Vai trò | Câu hỏi mà nó trả lời |
|---|---|---|
| `ChatModel` | Interface gọi mô hình hội thoại | Gửi yêu cầu đến mô hình bằng cách nào? |
| `Prompt` | Đầu vào của lần suy luận | Gửi những message và tùy chọn nào? |
| `Message` | Một phần nội dung hội thoại có vai trò cụ thể | Ai đang nói và nội dung là gì? |
| `ChatOptions` | Các tùy chọn sinh chung hoặc theo provider | Mô hình được cấu hình sinh như thế nào? |
| `ChatResponse` | Phản hồi tổng thể từ lần gọi | Mô hình trả những kết quả và metadata nào? |
| `Generation` | Một kết quả sinh trong phản hồi | Một phương án đầu ra cụ thể là gì? |

`Prompt` thường chứa danh sách message và có thể kèm tùy chọn. `ChatResponse` có thể chứa một hoặc nhiều `Generation`, cùng metadata của phản hồi. Trong trường hợp phổ biến chỉ lấy một kết quả, `getResult()` là cách truy cập nhanh đến generation đầu tiên; nếu cần xử lý nhiều phương án, hãy duyệt `getResults()`.

## 3. Tạo Prompt từ message

Một prompt hội thoại có thể gồm nhiều message với vai trò khác nhau:

- `SystemMessage`: chỉ dẫn ổn định về vai trò, giới hạn và cách trả lời.
- `UserMessage`: yêu cầu hoặc dữ liệu của người dùng.
- `AssistantMessage`: nội dung assistant đã có trong lịch sử, nếu ứng dụng gửi hội thoại nhiều lượt.

Ví dụ tạo prompt với system message và user message:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(List.of(
    new SystemMessage("Bạn là trợ lý kỹ thuật. Trả lời rõ ràng bằng tiếng Việt."),
    new UserMessage("Giải thích sự khác nhau giữa ChatModel và ChatClient.")
));
```

Tách vai trò giúp mô hình hiểu đâu là quy tắc chung và đâu là yêu cầu cụ thể. Khi ứng dụng duy trì hội thoại, cần thêm lịch sử có liên quan theo đúng thứ tự. Không gửi toàn bộ lịch sử một cách vô hạn; hãy giới hạn độ dài, chọn phần có ích và tuân thủ quyền truy cập dữ liệu.

Có thể tạo prompt ngắn hơn bằng constructor nhận chuỗi:

```java
Prompt prompt = new Prompt("Hãy giải thích ngắn gọn dependency injection trong Spring.");
```

Constructor chuỗi tiện cho thử nghiệm hoặc yêu cầu đơn giản. Với ứng dụng cần kiểm soát vai trò, lịch sử và định dạng, nên tạo message rõ ràng.

## 4. Gọi ChatModel và đọc nội dung phản hồi

Provider starter thường tự cấu hình bean `ChatModel`. Có thể inject interface này vào service bằng constructor injection:

```java
package com.example.ai;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class TechnicalAnswerService {

    private final ChatModel chatModel;

    public TechnicalAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(question);
        ChatResponse response = chatModel.call(prompt);

        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalStateException("Model returned no generation");
        }

        Generation generation = response.getResult();
        String text = generation.getOutput().getText();

        if (text == null || text.isBlank()) {
            throw new IllegalStateException("Model returned empty content");
        }

        return text;
    }
}
```

Phương thức `call(Prompt)` là lời gọi đồng bộ: luồng gọi chờ provider phản hồi hoặc ném lỗi. Sau khi nhận `ChatResponse`, service kiểm tra có generation hay không rồi đọc nội dung văn bản từ `Generation` → `AssistantMessage` → `getText()`.

Trong ứng dụng thực tế, cần kiểm tra đầu vào trước khi tạo prompt và xử lý lỗi provider ở ranh giới service. Không nên trả stack trace hoặc thông tin xác thực ra API. Ví dụ trên cố ý ném lỗi khi response không có nội dung để caller có thể chuyển nó thành lỗi nghiệp vụ hoặc HTTP response phù hợp.

## 5. Đọc ChatResponse và Generation

`ChatResponse` là đối tượng phản hồi tổng thể. Những phần thường cần quan tâm:

- `getResults()`: danh sách các generation mà model trả về.
- `getResult()`: generation đầu tiên, tiện cho trường hợp thông thường.
- `getMetadata()`: metadata cấp phản hồi, có thể chứa thông tin model, usage hoặc dữ liệu do provider cung cấp.

Mỗi `Generation` chứa output message và metadata riêng của phương án sinh đó. Output thường là `AssistantMessage`, có thể đọc nội dung bằng `getText()`. Generation metadata có thể cung cấp finish reason hoặc thông tin liên quan tùy phiên bản và provider.

Ví dụ duyệt tất cả generation:

```java
ChatResponse response = chatModel.call(prompt);

for (Generation generation : response.getResults()) {
    String candidateText = generation.getOutput().getText();
    System.out.println(candidateText);
}
```

Trong sản phẩm, không nên `System.out.println` nội dung có thể chứa dữ liệu nhạy cảm. Hãy dùng logging đã được cấu hình, che thông tin nhạy cảm và chỉ ghi những trường thực sự cần cho chẩn đoán.

Nếu ứng dụng yêu cầu một kết quả duy nhất, hãy xác định rõ chính sách chọn generation. Không nên mặc định rằng mọi provider luôn trả đúng một generation hoặc rằng các generation là các token nối tiếp nhau. Chúng là các phương án đầu ra riêng biệt.

## 6. Đọc metadata và usage

Ngoài nội dung, `ChatResponse` có thể cung cấp metadata hữu ích để quan sát và kiểm soát chi phí:

| Thông tin | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Model | Model hoặc model ID được dùng nếu provider trả về | Ghi nhận để so sánh chất lượng và truy nguyên thay đổi |
| Usage | Số token đầu vào, đầu ra hoặc tổng token nếu provider cung cấp | Ước tính chi phí và phát hiện prompt quá dài |
| Finish reason | Lý do generation kết thúc nếu provider cung cấp | Phát hiện kết quả bị dừng do giới hạn token hoặc điều kiện khác |
| Provider metadata | Thông tin đặc thù của adapter/provider | Chẩn đoán hành vi tích hợp khi cần |

Không phải provider nào cũng trả đầy đủ metadata. Trường usage có thể vắng mặt, khác nhau giữa model hoặc được cập nhật theo phiên bản API. Vì vậy, ứng dụng cần xử lý metadata theo hướng tùy chọn; không dùng một trường usage thiếu làm lý do khiến toàn bộ chức năng trả lời thất bại.

Ví dụ truy cập metadata tổng thể:

```java
ChatResponse response = chatModel.call(prompt);

var metadata = response.getMetadata();
var usage = metadata.getUsage();

if (usage != null) {
    // Gửi các số liệu usage có sẵn đến metrics/telemetry.
    // Tên accessor cụ thể phụ thuộc phiên bản Spring AI.
}
```

Khi ghi telemetry, nên lưu model/provider, thời gian, trạng thái, usage nếu có và correlation ID. Không ghi API key, header xác thực hoặc toàn bộ prompt/response nếu chúng có thể chứa dữ liệu cá nhân hay bí mật nghiệp vụ.

## 7. Truyền tùy chọn cho lần gọi

`Prompt` có thể mang `ChatOptions`. Tùy chọn chung biểu diễn các tham số phổ biến như model, temperature hoặc giới hạn đầu ra nếu abstraction và provider hỗ trợ. Provider có thể cung cấp lớp options riêng với những thuộc tính đặc thù.

Ví dụ minh họa với OpenAI options trong Spring AI 1.x:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("gpt-4o-mini")
    .temperature(0.2)
    .maxTokens(300)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Tóm tắt vai trò của ChatModel trong 3 câu.")),
    options
);

ChatResponse response = chatModel.call(prompt);
```

Đây là ví dụ theo API OpenAI của một dòng Spring AI 1.x; model ID, tên tùy chọn và giới hạn có thể thay đổi theo provider hoặc phiên bản. Không phải model nào cũng hỗ trợ mọi tham số. Nếu truyền tùy chọn không được provider hỗ trợ, request có thể bị từ chối hoặc provider có thể bỏ qua chúng.

Temperature ảnh hưởng đến cách lấy mẫu trong các provider hỗ trợ; nó không kiểm soát trực tiếp độ dài hoặc tính đúng đắn. Giới hạn token đầu ra kiểm soát lượng nội dung sinh, nhưng đặt quá thấp có thể làm câu trả lời hoặc cấu trúc JSON bị cắt. Hãy chọn giá trị theo use case và kiểm thử với model thực tế.

## 8. Phân biệt ChatModel và ChatClient

`ChatModel` là abstraction trực tiếp để làm việc với `Prompt` và `ChatResponse`. `ChatClient` là API fluent cấp cao hơn, giúp ghép message, template, advisors, tool và chuyển đổi kết quả thuận tiện.

| Tiêu chí | ChatModel | ChatClient |
|---|---|---|
| Mức trừu tượng | Thấp hơn, gần request/response của model | Cao hơn, tập trung vào cách xây dựng yêu cầu |
| Đầu vào | `Prompt` | Builder fluent cho system/user message và tùy chọn |
| Đầu ra | `ChatResponse` | Có thể lấy `.content()`, `.entity(...)` hoặc response tùy API |
| Khi nên dùng | Cần kiểm soát prompt, generation và metadata trực tiếp | Cần code hội thoại dễ đọc, template, advisor hoặc tool calling |

Hai abstraction có thể dùng chung provider được cấu hình. Chọn `ChatModel` khi cần hiểu hoặc xử lý response ở mức thấp; chọn `ChatClient` khi cần API thuận tiện cho luồng nghiệp vụ. Không cần tạo hai kết nối model riêng chỉ vì dùng hai abstraction này.

## 9. Xử lý lỗi khi gọi model

Lời gọi `chatModel.call(prompt)` có thể thất bại vì cấu hình, mạng, xác thực, quota hoặc lỗi từ provider. Hãy phân loại lỗi ở tầng tích hợp:

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Cấu hình | Thiếu bean, model ID không hợp lệ | Phát hiện khi khởi động và báo lỗi cấu hình rõ ràng |
| Xác thực/quyền | API key sai, không có quyền dùng model | Không retry tự động; kiểm tra secret và quyền ở provider |
| Giới hạn sử dụng | Rate limit, quota hoặc billing limit | Giới hạn đồng thời, backoff có giới hạn và theo dõi quota |
| Mạng/dịch vụ | Timeout, DNS, TLS, provider tạm ngừng | Timeout rõ ràng, retry có điều kiện và fallback nếu use case cho phép |
| Phản hồi | Không có generation, nội dung rỗng hoặc bị cắt | Kiểm tra response và finish reason; xử lý theo hợp đồng đầu ra |

Một số lỗi tạm thời có thể thử lại với exponential backoff và jitter. Không retry vô hạn, không retry lỗi xác thực hoặc lỗi request không hợp lệ, và không gửi lại thao tác có tác động nếu chưa đảm bảo idempotency. Khi lỗi được trả về người dùng, hãy dùng thông báo đã chuẩn hóa, không lộ stack trace hoặc nội dung nội bộ của provider.

## 10. Gọi streaming khi cần nhận kết quả theo luồng

Ngoài `call(Prompt)` đồng bộ, `ChatModel` trong các API Spring AI 1.x thường cung cấp `stream(Prompt)` trả về `Flux<ChatResponse>`. Cách này phù hợp khi giao diện muốn hiển thị nội dung dần trong lúc model sinh.

```java
import reactor.core.publisher.Flux;

public Flux<String> answerStream(Prompt prompt) {
    return chatModel.stream(prompt)
        .map(response -> response.getResult().getOutput().getText())
        .filter(text -> text != null && !text.isBlank());
}
```

Mỗi phần tử trong stream là một phản hồi/chunk theo cách adapter triển khai; không nên giả định mỗi phần tử luôn tương ứng đúng một token. Provider có thể phát các chunk rỗng hoặc metadata riêng. Ứng dụng cần xử lý lỗi giữa luồng, client hủy kết nối, timeout và giải phóng tài nguyên. Khả năng streaming phải được xác nhận với provider/model đang dùng.

## 11. Kiểm thử service sử dụng ChatModel

Nên tách kiểm thử thành hai lớp:

1. **Unit test:** mock `ChatModel` để kiểm tra service tạo prompt và xử lý response rỗng, response hợp lệ hoặc exception. Không cần gọi provider thật.
2. **Integration test:** dùng provider thật hoặc runtime cục bộ trong môi trường kiểm soát để xác minh credential, model ID, kết nối, metadata và khả năng sinh nội dung.

Unit test nên kiểm tra những hành vi xác định được, chẳng hạn service từ chối câu hỏi rỗng, chuyển đúng message vào model và không trả nội dung rỗng. Integration test có thể tiêu thụ token hoặc tài nguyên máy; hãy gắn tag riêng, chạy có chủ đích và không đưa secret vào source control.

Vì đầu ra model không tất định, không nên yêu cầu integration test so sánh nguyên văn câu trả lời với một chuỗi cố định. Thay vào đó, kiểm tra response có nội dung, có cấu trúc hợp lệ và đáp ứng tiêu chí chất lượng phù hợp.

## 12. Quy trình gọi model trong ứng dụng

1. Nhận yêu cầu và xác thực người dùng, quyền truy cập.
2. Kiểm tra dữ liệu đầu vào và giới hạn kích thước.
3. Chuẩn bị message, lịch sử liên quan và `Prompt`.
4. Chọn `ChatOptions` phù hợp với provider và use case.
5. Gọi `ChatModel.call(prompt)` hoặc `stream(prompt)`.
6. Kiểm tra generation, nội dung, metadata và trạng thái kết thúc.
7. Xác thực đầu ra theo hợp đồng nghiệp vụ trước khi trả cho caller.
8. Ghi telemetry an toàn để theo dõi độ trễ, usage và lỗi.

`ChatModel` cung cấp điểm gọi thống nhất giữa ứng dụng Spring Boot và các provider AI. `Prompt` xác định đầu vào của lần suy luận; `ChatResponse` cho biết mô hình đã trả về những generation và metadata nào. Khi đọc và kiểm tra phản hồi một cách có chủ đích, ứng dụng có thể xử lý kết quả tin cậy hơn, quan sát được chi phí và lỗi, đồng thời giữ logic nghiệp vụ độc lập với chi tiết của nhà cung cấp.
