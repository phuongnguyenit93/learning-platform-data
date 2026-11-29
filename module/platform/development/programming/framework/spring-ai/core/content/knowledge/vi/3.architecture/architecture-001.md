# Các lớp trừu tượng Model, ModelRequest, ModelResponse và ModelOptions

Spring AI định nghĩa một hợp đồng chung để ứng dụng gửi dữ liệu tới mô hình AI và nhận kết quả về. Hợp đồng đó được tổ chức quanh bốn abstraction: **`Model`** thực hiện lời gọi, **`ModelRequest`** mô tả đầu vào, **`ModelOptions`** biểu diễn các tùy chọn điều khiển, và **`ModelResponse`** chuẩn hóa đầu ra. Nhờ cách phân chia này, mã nghiệp vụ có thể làm việc với các kiểu Java quen thuộc trong khi integration của từng provider chịu trách nhiệm chuyển đổi sang giao thức riêng.

Bốn abstraction thuộc phần nền tảng của Spring AI Core. Chúng không chỉ dành cho hội thoại văn bản: cùng một mô hình thiết kế còn được dùng cho embedding, sinh ảnh, kiểm duyệt nội dung, chuyển giọng nói thành văn bản và tổng hợp giọng nói. Khi hiểu quan hệ giữa chúng, ta có thể đọc API của Spring AI, biết dữ liệu nào cần tạo, tùy chọn nào cần cấu hình và thông tin nào cần kiểm tra sau khi model trả lời.

Các chữ ký generic trong bài minh họa API Spring AI 2.0.x. Một số phiên bản cũ có thể khác ở tham số generic, package hoặc accessor; khi áp dụng vào dự án, hãy đối chiếu dependency và Javadoc của đúng phiên bản đang dùng.

## 1. Bức tranh tổng thể

Có thể đọc một lần gọi model như một hợp đồng gồm ba phần: request mang nội dung và tùy chọn; model xử lý request; response mang kết quả cùng metadata.

```mermaid
flowchart LR
    A[Ứng dụng Spring Boot] --> B[Model]
    B --> C[Provider integration]
    C --> D[API của provider / runtime]
    D --> C
    C --> B
    B --> E[ModelResponse]
    A -. tạo .-> F[ModelRequest]
    F -. chứa .-> G[Instructions]
    F -. chứa .-> H[ModelOptions]
    E --> I[ModelResult]
    E --> J[ResponseMetadata]
    A --> E
```

Trong sơ đồ, `ModelRequest` và `ModelOptions` là dữ liệu do ứng dụng chuẩn bị. `Model` là abstraction gọi mô hình. Implementation cụ thể của provider chuyển đổi request sang định dạng mà dịch vụ AI yêu cầu, gửi qua mạng hoặc tới runtime nội bộ, rồi chuyển kết quả thành `ModelResponse`. Ứng dụng nhận kiểu Java đã được chuẩn hóa thay vì phải tự phân tích JSON riêng của từng dịch vụ.

Bốn thành phần trả lời bốn câu hỏi khác nhau:

| Abstraction | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| `Model` | Hợp đồng thực thi | Gọi mô hình bằng cách nào? |
| `ModelRequest` | Hợp đồng đầu vào | Cần gửi nội dung hoặc chỉ dẫn nào? |
| `ModelOptions` | Hợp đồng tùy chọn | Muốn điều khiển quá trình suy luận ra sao? |
| `ModelResponse` | Hợp đồng đầu ra | Mô hình trả về kết quả và metadata nào? |

## 2. `Model`: hợp đồng gọi mô hình tổng quát

`Model` là interface generic đại diện cho thao tác gọi một mô hình AI. Thay vì định nghĩa một phương thức riêng cho từng nhà cung cấp, Spring AI dùng kiểu generic để gắn một loại request với một loại response tương ứng.

Lược trích chữ ký của API tổng quát:

```java
public interface Model<
        TReq extends ModelRequest<?>,
        TRes extends ModelResponse<?>> {

    TRes call(TReq request);
}
```

`TReq` là kiểu request mà model chấp nhận; `TRes` là kiểu response mà model trả về. Ràng buộc generic đảm bảo request tuân theo hợp đồng `ModelRequest` và response tuân theo hợp đồng `ModelResponse`. Vì thế, một `EmbeddingModel` không vô tình nhận `Prompt` của chat nếu các kiểu request không tương thích.

Một implementation có thể đại diện cho model được phục vụ qua API cloud, một gateway hoặc runtime chạy trong hạ tầng nội bộ. `Model` không quy định HTTP endpoint, API key hay cấu trúc JSON của provider. Những chi tiết đó nằm trong integration cụ thể.

### 2.1. Vì sao dùng generic?

Các tác vụ AI cần dữ liệu đầu vào và đầu ra khác nhau. Chat cần danh sách message và trả về generation hội thoại; embedding nhận văn bản hoặc tài liệu và trả về vector; image generation nhận chỉ dẫn tạo ảnh và trả về thông tin ảnh. Nếu mọi tác vụ dùng một kiểu `String` duy nhất, ứng dụng sẽ phải tự quy ước dữ liệu và khó kiểm tra kiểu khi biên dịch.

Generic type cho phép Spring AI biểu diễn mối quan hệ rõ ràng:

- Model chat nhận `Prompt` và trả `ChatResponse`.
- Model embedding nhận request embedding và trả `EmbeddingResponse`.
- Model tạo ảnh nhận `ImagePrompt` và trả `ImageResponse`.
- Các model âm thanh hoặc moderation có request và response chuyên biệt.

Nhờ đó, API chung vẫn giữ được tính nhất quán mà không làm mất cấu trúc riêng của từng tác vụ.

### 2.2. `call` và xử lý đồng bộ

`call(request)` biểu diễn một lần gọi theo kiểu đồng bộ: ứng dụng gửi một request và nhận response khi thao tác hoàn tất. Với chat, cách gọi này phù hợp khi ứng dụng cần câu trả lời đầy đủ trước khi tiếp tục xử lý.

Spring AI còn có abstraction streaming riêng. `StreamingModel` cho phép nhận một luồng các response chunk thay vì đợi toàn bộ kết quả. Đây là cách tổ chức khác của cùng hợp đồng request, hữu ích khi muốn hiển thị nội dung dần dần cho người dùng. Mỗi chunk có thể chỉ chứa một phần kết quả, vì vậy không nên xử lý một chunk như thể nó luôn là response cuối cùng.

## 3. `ModelRequest`: đóng gói đầu vào

`ModelRequest<T>` mô tả dữ liệu cần thiết để gọi model. `T` biểu diễn kiểu instructions hoặc input của tác vụ. Ngoài instructions, request còn có thể mang `ModelOptions` để tùy chỉnh cách model xử lý đầu vào.

Lược trích hợp đồng:

```java
public interface ModelRequest<T> {

    T getInstructions();

    ModelOptions getOptions();
}
```

`getInstructions()` trả về nội dung chính mà model cần xử lý. Nội dung này phụ thuộc loại tác vụ: hội thoại có thể là danh sách message; một tác vụ khác có thể nhận văn bản, tài liệu, nội dung đa phương thức hoặc chỉ dẫn tạo ảnh.

`getOptions()` trả về nhóm tùy chọn của request. Giá trị này có thể là `null`, nghĩa là request không chỉ định tùy chọn riêng và implementation có thể sử dụng cấu hình mặc định của model. Quy tắc hợp nhất giữa tùy chọn mặc định và tùy chọn theo request có thể phụ thuộc abstraction cấp cao hơn và integration cụ thể.

### 3.1. Request không phải là HTTP request

`ModelRequest` là đối tượng Java trong ứng dụng. Nó không đồng nghĩa với `HttpRequest`, không chứa sẵn toàn bộ header mạng và không buộc ứng dụng tự tạo JSON theo API của provider.

Provider integration đọc nội dung và options từ request, kiểm tra khả năng hỗ trợ, rồi chuyển chúng sang cấu trúc native của dịch vụ đích. Khi response quay về, integration ánh xạ dữ liệu ngược lại thành kiểu Spring AI. Đây là ranh giới giúp mã nghiệp vụ ít phụ thuộc vào giao thức bên ngoài.

### 3.2. Ví dụ `Prompt` là một `ModelRequest`

Trong API chat, `Prompt` là kiểu request cụ thể. Nó đóng gói danh sách `Message` cùng các tùy chọn chat nếu có.

```java
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import java.util.List;

Prompt prompt = new Prompt(List.of(
    new SystemMessage("Bạn là trợ lý giải thích kiến thức Java."),
    new UserMessage("Giải thích interface generic bằng một ví dụ ngắn.")
));
```

Prompt có thể gồm nhiều message với vai trò khác nhau, chẳng hạn system, user và assistant. Nhờ đó, request giữ được cấu trúc hội thoại thay vì ghép mọi nội dung thành một chuỗi không phân biệt vai trò.

## 4. `ModelOptions`: tùy chỉnh hành vi model

`ModelOptions` là interface đánh dấu (marker interface) cho các tùy chọn có thể truyền tới model. Nó tạo một kiểu chung để các request chứa những cấu hình liên quan, trong khi từng tác vụ có thể định nghĩa bộ options chuyên biệt.

```java
public interface ModelOptions {
}
```

Bản thân `ModelOptions` không áp đặt danh sách thuộc tính như `temperature` hay `maxTokens`. Các interface hoặc class chuyên biệt mới định nghĩa các thuộc tính mà một loại model hỗ trợ. Ví dụ, `ChatOptions` mở rộng `ModelOptions` và có thể biểu diễn model id, temperature, giới hạn token, top-p, top-k hoặc stop sequence.

### 4.1. Vì sao options được tách khỏi instructions?

Instructions mô tả nội dung cần xử lý; options mô tả cách model nên xử lý nội dung đó. Tách hai phần giúp ứng dụng thay đổi cách sinh kết quả mà không phải sửa nội dung prompt.

Ví dụ, cùng một câu hỏi có thể được gửi với cấu hình ưu tiên câu trả lời ổn định hoặc cấu hình cho phép đầu ra đa dạng hơn. Nội dung câu hỏi vẫn giữ nguyên, trong khi các options có thể thay đổi.

Một số nhóm options thường gặp:

| Nhóm tùy chọn | Ý nghĩa | Lưu ý |
|---|---|---|
| Model hoặc deployment | Chọn model/deployment cần gọi | Tên được chấp nhận do provider quy định |
| `temperature` | Điều chỉnh mức độ ngẫu nhiên trong quá trình sinh | Không phải model nào cũng hỗ trợ hoặc diễn giải giống nhau |
| `topP`, `topK` | Điều khiển cách chọn token tiếp theo | Phạm vi và khả năng hỗ trợ phụ thuộc model |
| `maxTokens` | Giới hạn lượng token đầu ra | Tên trường và giới hạn có thể khác theo provider |
| Stop sequences | Các chuỗi có thể khiến quá trình sinh dừng | Không phải API nào cũng hỗ trợ giống nhau |
| Tùy chọn riêng provider | Tham số mở rộng của dịch vụ | Có thể làm giảm tính di động giữa các provider |

Không nên giả định rằng mọi implementation đều hỗ trợ toàn bộ options chung. Một integration có thể bỏ qua, từ chối hoặc chuyển đổi một tùy chọn theo quy tắc của provider. Hãy kiểm tra tài liệu của model cụ thể và đánh giá kết quả thực tế.

### 4.2. Options mặc định và options theo request

Ứng dụng thường cấu hình một số giá trị mặc định khi khởi tạo model, sau đó có thể truyền options riêng cho từng request. Ví dụ, dịch vụ hỗ trợ khách hàng có thể đặt temperature thấp cho câu trả lời nghiệp vụ, nhưng một chức năng sáng tạo nội dung có thể dùng cấu hình khác.

Cần hiểu rõ quy tắc ưu tiên của API đang sử dụng. Với lời gọi trực tiếp `ChatModel.call(Prompt)`, tùy chọn có trong `Prompt` có thể được dùng như một bộ cấu hình đầy đủ và thay thế options mặc định của model; nếu muốn dùng cấu hình mặc định thì có thể để options trong `Prompt` là `null`. `ChatClient` có cơ chế cấu hình mặc định và tùy chỉnh theo request ở mức fluent API. Đừng giả định hai cách gọi hợp nhất options giống hệt nhau.

## 5. `ModelResponse`: chuẩn hóa đầu ra

`ModelResponse<T>` biểu diễn kết quả trả về từ model. Nó cho phép truy cập một kết quả, danh sách kết quả và metadata của toàn bộ response.

Lược trích hợp đồng:

```java
public interface ModelResponse<T extends ModelResult<?>> {

    T getResult();

    List<T> getResults();

    ResponseMetadata getMetadata();
}
```

`getResult()` cung cấp kết quả đầu tiên nếu có. `getResults()` cho phép duyệt tất cả kết quả mà model trả về. `getMetadata()` cung cấp thông tin ở cấp response, chẳng hạn thông tin usage hoặc dữ liệu vận hành do integration hỗ trợ.

Trong một số tình huống, model có thể không trả về kết quả nội dung như ứng dụng mong đợi, vì vậy cần kiểm tra null hoặc danh sách rỗng trước khi truy cập kết quả. Response metadata cũng có thể thiếu một số trường nếu provider không cung cấp chúng.

### 5.1. Phân biệt `ModelResponse` và `ModelResult`

`ModelResponse` là lớp bao ngoài cho một lần gọi. `ModelResult` đại diện cho từng kết quả riêng lẻ và metadata gắn với kết quả đó.

Ví dụ với chat:

- `ChatResponse` là response của một lần gọi chat.
- `Generation` là một kết quả sinh ra từ response.
- `Generation` triển khai `ModelResult<AssistantMessage>`; nội dung assistant nằm trong output của generation.
- `ChatResponseMetadata` chứa metadata của response, trong khi `ChatGenerationMetadata` có thể chứa metadata riêng của từng generation, chẳng hạn finish reason.

Một request có thể sinh nhiều generation nếu cấu hình model yêu cầu nhiều lựa chọn. Khi đó, `getResult()` chỉ giúp lấy kết quả đầu tiên; nếu ứng dụng cần so sánh hoặc hiển thị tất cả lựa chọn thì phải duyệt `getResults()`.

### 5.2. Response không chỉ là nội dung văn bản

Ứng dụng thường chỉ hiển thị phần text, nhưng response có thể mang thêm thông tin quan trọng:

- Số token đầu vào và đầu ra hoặc thông tin usage tương đương.
- Lý do model kết thúc quá trình sinh, ví dụ hoàn tất bình thường, chạm giới hạn token hoặc yêu cầu gọi tool.
- Metadata do provider cung cấp, có thể dùng cho quan sát, tính chi phí hoặc xử lý tiếp.
- Nhiều generation nếu model được cấu hình trả về nhiều lựa chọn.

Vì vậy, nếu chỉ gọi accessor lấy text và bỏ toàn bộ response, ứng dụng có thể mất dữ liệu cần thiết cho logging, kiểm soát chi phí, chẩn đoán lỗi hoặc quyết định bước tiếp theo.

## 6. Kết nối bốn abstraction qua ví dụ ChatModel

API chat là ví dụ trực quan để thấy các abstraction liên hệ với nhau. `ChatModel` là specialization của `Model`, nhận `Prompt` và trả `ChatResponse`.

```java
public interface ChatModel
        extends Model<Prompt, ChatResponse>, StreamingChatModel {

    ChatResponse call(Prompt prompt);
}
```

Trong quan hệ này:

| API chat | Abstraction tổng quát | Vai trò |
|---|---|---|
| `ChatModel` | `Model<Prompt, ChatResponse>` | Gọi model chat |
| `Prompt` | `ModelRequest<List<Message>>` | Chứa message và options của request |
| `ChatOptions` | `ModelOptions` | Chứa các tùy chọn dành cho chat |
| `ChatResponse` | `ModelResponse<Generation>` | Chứa generation và metadata của response |
| `Generation` | `ModelResult<AssistantMessage>` | Chứa output assistant và metadata của generation |

Luồng xử lý có thể biểu diễn như sau:

```mermaid
sequenceDiagram
    participant App as Spring Boot Service
    participant Req as Prompt / ModelRequest
    participant Model as ChatModel
    participant Provider as Provider integration
    participant AI as Model runtime
    participant Res as ChatResponse
    App->>Req: Tạo messages và ChatOptions
    App->>Model: call(prompt)
    Model->>Provider: Chuyển request
    Provider->>AI: Gửi request theo API native
    AI-->>Provider: Kết quả model
    Provider-->>Res: Ánh xạ thành Generation + metadata
    Res-->>App: Trả response chuẩn hóa
    App->>App: Kiểm tra kết quả và xử lý nghiệp vụ
```

### 6.1. Ví dụ gọi trực tiếp

Ví dụ dưới đây tập trung vào kiểu request và response. Provider cụ thể được Spring Boot cấu hình thông qua starter và bean `ChatModel` tương ứng.

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
class KnowledgeAnswerService {

    private final ChatModel chatModel;

    KnowledgeAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    String answer(String question) {
        Prompt request = new Prompt(question);
        ChatResponse response = chatModel.call(request);

        Generation result = response.getResult();
        if (result == null) {
            throw new IllegalStateException("Model không trả về generation");
        }

        return result.getOutput().getText();
    }
}
```

Ở đây, `Prompt` là request cụ thể; `ChatModel` là abstraction thực thi; `ChatResponse` là response tổng thể; `Generation` là một kết quả trong response. Trong ứng dụng thực tế, service còn cần xử lý timeout, lỗi provider, validation nội dung và chính sách dữ liệu.

Nếu cần metadata, có thể giữ lại toàn bộ `ChatResponse` thay vì chỉ trả về chuỗi text. Điều đó cho phép service hoặc một lớp quan sát đọc usage và finish reason khi provider cung cấp.

### 6.2. ChatClient nằm ở đâu?

`ChatClient` là abstraction cấp cao hơn dành cho trải nghiệm gọi chat theo kiểu fluent. Nó giúp xây dựng prompt, truyền thông tin theo ngữ cảnh và chọn cách lấy nội dung hoặc response. `ChatClient` sử dụng `ChatModel` ở phía dưới; nó không thay thế `ModelRequest` hay `ModelResponse` trong hợp đồng generic.

```java
String answer = chatClient.prompt()
    .user("Giải thích ModelOptions trong Spring AI.")
    .call()
    .content();
```

Khi cần kiểm soát chi tiết request hoặc đọc metadata đầy đủ, có thể làm việc với `Prompt`, `ChatModel` và `ChatResponse`. Khi cần API dễ đọc cho logic ứng dụng, `ChatClient` thường là lựa chọn thuận tiện.

## 7. Mẫu thiết kế này áp dụng cho nhiều loại model

Bốn abstraction tạo ra một cấu trúc dùng chung cho nhiều tác vụ. Mỗi tác vụ cung cấp kiểu request, options và response phù hợp:

| Tác vụ | Model abstraction | Request thường gặp | Response thường gặp |
|---|---|---|---|
| Hội thoại | `ChatModel` | `Prompt` | `ChatResponse` |
| Vector embedding | `EmbeddingModel` | `EmbeddingRequest` | `EmbeddingResponse` |
| Sinh ảnh | `ImageModel` | `ImagePrompt` | `ImageResponse` |
| Kiểm duyệt | `ModerationModel` | `ModerationPrompt` | `ModerationResponse` |
| Chuyển âm thanh thành văn bản | `TranscriptionModel` | Prompt/request phiên âm | Response phiên âm |
| Tổng hợp văn bản thành giọng nói | `TextToSpeechModel` | Prompt/request tổng hợp | Response âm thanh |

Tên interface hoặc lớp cụ thể có thể khác theo phiên bản và integration. Điểm chung là mỗi model chuyên biệt vẫn tuân theo cấu trúc request, options, model call và response.

Ví dụ, ứng dụng RAG có thể dùng `EmbeddingModel` để chuyển tài liệu thành vector và `ChatModel` để tạo câu trả lời. Hai model có request và response khác nhau, nhưng cách tổ chức code vẫn quen thuộc: tạo request đúng kiểu, gọi model tương ứng, đọc response và kiểm tra metadata.

## 8. Tùy biến provider mà giữ hợp đồng ứng dụng

Một trong những lợi ích của abstraction là ứng dụng có thể đổi implementation mà không phải viết lại toàn bộ logic nghiệp vụ. Chẳng hạn, service phụ thuộc vào `ChatModel` có thể được cấp một implementation kết nối provider cloud hoặc runtime nội bộ.

Tuy nhiên, hợp đồng Java chung không có nghĩa mọi provider có hành vi giống nhau. Những khác biệt có thể xuất hiện ở:

- Options được hỗ trợ và cách diễn giải chúng.
- Giới hạn context, token, kích thước media hoặc số generation.
- Cấu trúc metadata, finish reason và thông tin usage.
- Hỗ trợ streaming, tool calling, structured output và đa phương thức.
- Quy tắc xác thực, timeout, rate limit và lỗi từ dịch vụ.

Do đó, phần nghiệp vụ nên dựa trên những khả năng chung mà ứng dụng thực sự cần. Nếu cần một tính năng riêng của provider, hãy đặt phần phụ thuộc đó tại ranh giới integration hoặc cấu hình, ghi nhận rõ và kiểm thử khi thay implementation.

## 9. Kiểm tra và xử lý response có trách nhiệm

Response đã được chuyển thành kiểu Java không có nghĩa nội dung bên trong luôn đúng hoặc phù hợp với nghiệp vụ. Ứng dụng cần kiểm tra cả tính đầy đủ của response lẫn ý nghĩa của kết quả.

Một số kiểm tra nên có:

- Response có được trả về hay không; `getResult()` có thể không có giá trị.
- Danh sách `getResults()` có số phần tử như mong đợi hay không.
- Nội dung output có rỗng, vượt giới hạn hoặc sai định dạng hay không.
- Finish reason có cho biết kết quả bị cắt do giới hạn token hoặc cần gọi tool hay không.
- Usage và metadata có sẵn để đo chi phí, latency và chẩn đoán hay không.
- Kết quả có vượt quyền, tiết lộ dữ liệu hoặc đề xuất hành động trái quy tắc nghiệp vụ hay không.

Đối với structured output, bước parse thành Java object mới chỉ là bước chuyển đổi. Ứng dụng vẫn phải xác thực schema, kiểm tra miền giá trị và áp dụng quy tắc nghiệp vụ trước khi lưu hoặc thực thi dữ liệu.

Đối với streaming, cần phân biệt chunk trung gian với response đã được tổng hợp. Một chunk có thể chứa phần văn bản chưa hoàn chỉnh hoặc phần dữ liệu của một tool call; không nên thực thi hành động chỉ từ một phần dữ liệu chưa hoàn tất.

## 10. Kiểm thử các abstraction

Có thể kiểm thử theo ranh giới của từng abstraction để tránh phụ thuộc vào dịch vụ AI thật trong mọi bài test.

### 10.1. Unit test ở tầng nghiệp vụ

Mock `ChatModel` hoặc một interface ứng dụng bọc quanh nó để xác minh service tạo prompt đúng, xử lý response rỗng, xử lý lỗi và áp dụng quy tắc nghiệp vụ. Unit test không cần gọi provider thật.

### 10.2. Test mapping request/response

Với integration tùy chỉnh, kiểm tra việc chuyển `ModelRequest` sang payload native và ánh xạ payload trả về thành `ModelResponse`. Đặc biệt kiểm tra options không được hỗ trợ, metadata thiếu và nhiều kết quả.

### 10.3. Integration test với provider

Dùng môi trường kiểm thử và credentials được quản lý để xác minh cấu hình, endpoint, xác thực và khả năng tương thích của model. Không đưa API key vào mã test hoặc log.

### 10.4. Kiểm thử lỗi và tính không tất định

Mô phỏng timeout, rate limit, response rỗng, lỗi chuyển đổi và nội dung không đạt validation. Khi đánh giá chất lượng model, kiểm tra tiêu chí và ràng buộc của kết quả thay vì yêu cầu một chuỗi văn bản luôn giống hệt nhau.

## 11. Những nhầm lẫn thường gặp

- **`Model` là một model cụ thể.** Đây là interface tổng quát; implementation mới kết nối tới model hoặc runtime cụ thể.
- **`ModelRequest` chính là HTTP request.** Đây là đối tượng Java biểu diễn instructions và options; provider integration mới chuyển đổi nó thành request mạng.
- **`ModelOptions` chứa sẵn mọi tham số.** Đây là marker interface; options chuyên biệt mới khai báo thuộc tính và khả năng hỗ trợ.
- **`ModelResponse` chỉ chứa một chuỗi text.** Response có thể chứa nhiều result, metadata và thông tin kết thúc.
- **`getResult()` luôn có giá trị.** Cần kiểm tra kết quả trước khi truy cập output.
- **`ModelResponse` và `ModelResult` là một.** Response bao ngoài một hoặc nhiều result; mỗi result có output và metadata riêng.
- **Mọi provider hỗ trợ options như nhau.** Hợp đồng chung không xóa bỏ khác biệt về tính năng của model và provider.
- **Dùng `ChatClient` là không cần hiểu `ChatModel`.** `ChatClient` là API cấp cao xây trên `ChatModel`; hiểu lớp bên dưới giúp kiểm soát request và response tốt hơn.

## 12. Tự kiểm tra kiến thức

1. Vì sao `Model` dùng hai tham số generic cho request và response? Lợi ích của cách này so với một interface chỉ nhận và trả về `String` là gì?
2. `ModelRequest` chứa những phần dữ liệu nào? Vì sao instructions và options nên được tách biệt?
3. `ModelOptions` là marker interface có ý nghĩa gì? Vì sao không nên cho rằng mọi provider hỗ trợ tất cả options?
4. Phân biệt `ModelResponse`, `ModelResult` và metadata ở cấp response với metadata ở cấp từng result.
5. Trong API chat, `ChatModel`, `Prompt`, `ChatOptions`, `ChatResponse` và `Generation` tương ứng với abstraction tổng quát nào?
6. Vì sao ứng dụng cần kiểm tra `getResult()` và finish reason trước khi sử dụng nội dung trả về?
7. Nếu chuyển từ một provider cloud sang runtime nội bộ, những phần nào của ứng dụng có thể giữ nguyên và những phần nào cần kiểm thử lại?

## Kết luận

`Model` định nghĩa thao tác gọi AI bằng kiểu request và response rõ ràng. `ModelRequest` đóng gói instructions cùng options; `ModelOptions` cung cấp kiểu chung cho các tùy chọn chuyên biệt; `ModelResponse` chuẩn hóa danh sách kết quả và metadata. Trong chat, quan hệ đó hiện ra qua `ChatModel`, `Prompt`, `ChatOptions` và `ChatResponse`. Nắm được các lớp này giúp xây dựng tích hợp Spring AI có cấu trúc, dễ kiểm thử và có thể thay implementation theo nhu cầu vận hành.

## Tài liệu tham khảo

- [Spring AI Reference: Generic Model API](https://docs.spring.io/spring-ai/reference/api/generic-model.html)
- [Spring AI Reference: Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference: Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI API: `ModelRequest`](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/ModelRequest.html)
- [Spring AI API: `ModelResponse`](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/ModelResponse.html)
