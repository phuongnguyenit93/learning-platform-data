# Giới hạn token đầu ra và tham số tương ứng của từng mô hình

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot dùng Spring AI để gọi mô hình thông qua `ChatModel` và `ChatClient`. Một trong những tùy chọn quan trọng của lần gọi là giới hạn số token mà mô hình được phép tạo ra. Giới hạn này ảnh hưởng đến độ dài câu trả lời, khả năng hoàn thành nội dung có cấu trúc, thời gian xử lý và chi phí sử dụng.

Các provider không dùng chung một tên tham số hoặc quy tắc áp dụng giới hạn. Ví dụ, OpenAI dùng `max_completion_tokens` cho API Chat Completions hiện đại, Anthropic dùng `max_tokens`, Gemini dùng `maxOutputTokens`, còn Ollama dùng `num_predict`. Spring AI cung cấp các options theo provider để ánh xạ cấu hình Java sang API tương ứng. Vì vậy, khi đổi model hoặc provider, cần kiểm tra lại tham số được hỗ trợ và giới hạn tối đa của model đích.

Sau bài học, người học có thể:

- Giải thích token đầu ra và phân biệt giới hạn đầu ra với cửa sổ ngữ cảnh.
- Cấu hình giới hạn token bằng options của Spring AI.
- Nhận diện tên tham số tương ứng ở một số provider phổ biến.
- Chọn ngân sách token phù hợp với tác vụ và định dạng phản hồi.
- Phát hiện phản hồi bị cắt ngắn, xử lý lỗi giới hạn và kiểm thử khi thay model.

## 1. Token đầu ra là gì?

Token là đơn vị mà mô hình dùng để mã hóa và xử lý văn bản. Một token có thể tương ứng với một từ ngắn, một phần của từ, dấu câu hoặc một nhóm ký tự. Vì vậy, không thể quy đổi chính xác số token sang số từ bằng một tỷ lệ cố định. Với tiếng Việt, cách tách token phụ thuộc tokenizer của model; cùng một câu có thể có số token khác nhau giữa các model.

Token đầu ra (*output token*) là token được mô hình tạo trong quá trình trả lời. Nội dung này có thể gồm văn bản, cấu trúc JSON, mã gọi công cụ hoặc phần nội dung khác tùy tác vụ và API. Giới hạn token đầu ra quy định số token tối đa mà một lần sinh được phép tạo theo quy tắc của provider.

Ví dụ, nếu request đặt giới hạn 500 token, mô hình có thể dừng sớm khi đã hoàn thành câu trả lời sau 180 token. Con số 500 là mức trần, không phải yêu cầu mô hình phải tạo đủ 500 token.

## 2. Phân biệt output limit và context window

Hai giới hạn thường bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Khi vượt giới hạn |
|---|---|---|
| Output token limit | Số token tối đa mà lần sinh hiện tại được phép tạo. | Phản hồi có thể dừng trước khi hoàn tất; provider có thể trả finish reason cho biết đã chạm giới hạn. |
| Context window | Tổng lượng token mà model có thể xử lý trong một request, thường tính cả đầu vào và phần đầu ra theo quy tắc model. | Request có thể bị từ chối hoặc phải rút gọn dữ liệu đầu vào/đầu ra. |

Output limit không làm tăng context window. Nếu prompt chứa lịch sử hội thoại, tài liệu truy xuất và hướng dẫn dài, chúng đã tiêu thụ một phần ngân sách ngữ cảnh trước khi mô hình bắt đầu sinh. Ứng dụng phải kiểm tra cả kích thước đầu vào lẫn giới hạn đầu ra của model.

```mermaid
flowchart TD
    A[Request] --> B[System instructions]
    A --> C[User message]
    A --> D[Conversation / retrieved context]
    B --> E[Input tokens]
    C --> E
    D --> E
    E --> F[Context window]
    F --> G[Generation]
    G --> H[Output token limit]
    H --> I[Response]
```

Mỗi model có cửa sổ ngữ cảnh và mức output tối đa riêng. Các con số này còn có thể phụ thuộc phiên bản model, endpoint, tài khoản hoặc cấu hình provider. Không nên lấy giới hạn của một model rồi áp dụng cho tất cả model cùng họ.

## 3. Vì sao cần giới hạn token đầu ra?

Giới hạn đầu ra giúp ứng dụng kiểm soát nhiều khía cạnh:

- **Độ dài phản hồi:** tránh câu trả lời quá dài so với giao diện hoặc mục đích sử dụng.
- **Chi phí:** giảm nguy cơ sinh nội dung vượt ngân sách. Cách tính phí cụ thể phụ thuộc provider và loại token.
- **Độ trễ:** giới hạn hợp lý có thể giúp tránh thời gian sinh kéo dài khi tác vụ chỉ cần câu trả lời ngắn.
- **Định dạng:** cấp đủ token cho JSON, bản tóm tắt, danh sách hoặc nội dung có cấu trúc để hoàn tất.
- **Kiểm soát vận hành:** đặt ngân sách khác nhau cho phân loại, hỏi đáp, tóm tắt và sinh nội dung dài.

Giới hạn quá thấp có thể làm câu trả lời bị cắt giữa câu, thiếu trường JSON hoặc thiếu phần kết luận. Giới hạn quá cao không buộc model sinh dài hơn, nhưng có thể làm tăng mức chi phí tối đa và cho phép đầu ra dài ngoài mong muốn. Cần chọn mức trần theo tác vụ thay vì dùng một con số chung cho toàn hệ thống.

## 4. Tên tham số theo từng provider/model

Các API không chuẩn hóa tên giới hạn token đầu ra. Bảng sau liệt kê những tên thường gặp ở các tích hợp phổ biến; đây là tên tham số ở API/provider, không phải bảo đảm rằng mọi phiên bản starter đều dùng đúng tên Java giống nhau.

| Provider/API | Tên tham số thường dùng | Lưu ý |
|---|---|---|
| OpenAI Chat Completions | `max_completion_tokens` | Tham số hiện đại cho giới hạn token completion; `max_tokens` là tên cũ/deprecated trong API này và không tương thích với một số model mới. |
| OpenAI Responses API | `max_output_tokens` | Đây là tên ở Responses API; không nhầm với tham số của Chat Completions. |
| Anthropic Messages API | `max_tokens` | Là giới hạn token đầu ra trong request Messages; một số model/API có yêu cầu riêng về giá trị tối thiểu hoặc mức trần. |
| Google Gemini | `maxOutputTokens` | Thường nằm trong `generationConfig`; mức hỗ trợ phụ thuộc model và API Gemini đang dùng. |
| Ollama | `num_predict` | Tùy chọn sinh trong cấu hình model; có thể được biểu diễn trong Spring AI bằng thuộc tính Java tương ứng như `numPredict`. |
| Mistral API | `max_tokens` | Tên tham số giới hạn completion; mức tối đa phụ thuộc model và endpoint. |
| Amazon Bedrock Converse | `maxTokens` | Là trường trong cấu hình inference của Converse API; từng model trên Bedrock có giới hạn riêng. |
| Azure OpenAI | `max_tokens` hoặc `max_completion_tokens` | Phụ thuộc API version, deployment và model; cần kiểm tra tài liệu của deployment đang dùng. |

Tên tham số trong Java thường dùng camelCase hoặc tên thuộc tính riêng của lớp options, trong khi HTTP JSON có thể dùng snake_case. Spring AI chịu trách nhiệm ánh xạ giữa options Java và request của provider. Khi cập nhật Spring AI hoặc đổi starter, hãy kiểm tra API của đúng phiên bản đang được quản lý trong dự án.

## 5. Cấu hình giới hạn token với Spring AI

### 5.1. Dùng OpenAiChatOptions cho ChatClient

Với tích hợp OpenAI Chat Completions, có thể đặt giới hạn completion theo options riêng của provider. Ví dụ dưới đây dùng `maxCompletionTokens`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;

// chatClient được inject từ cấu hình Spring.
String answer = chatClient.prompt()
    .user("Giải thích dependency injection trong tối đa năm ý.")
    .options(OpenAiChatOptions.builder()
        .maxCompletionTokens(512)
        .build())
    .call()
    .content();
```

`maxCompletionTokens(512)` đặt ngân sách tối đa cho phần completion theo API mà tích hợp OpenAI đang sử dụng. Đây là ví dụ cho phiên bản Spring AI có thuộc tính `maxCompletionTokens`; nếu dự án đang dùng phiên bản cũ, API có thể cung cấp `maxTokens` hoặc cách cấu hình khác. Hãy đối chiếu Javadoc và tài liệu của đúng starter thay vì thay tên một cách máy móc.

### 5.2. Dùng Prompt và ChatModel

Nếu service tạo `Prompt` trực tiếp, có thể gắn options vào prompt:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;

List<Message> messages = List.of(
    new UserMessage("Tóm tắt nội dung tài liệu trong khoảng 150 từ.")
);

Prompt prompt = new Prompt(
    messages,
    OpenAiChatOptions.builder()
        .maxCompletionTokens(512)
        .build()
);

ChatResponse response = chatModel.call(prompt);
```

Ví dụ giả định `chatModel` đã được inject và cấu hình với OpenAI integration tương thích. `Prompt` giữ message cùng options của request; `ChatModel` gửi chúng đến provider. Có thể đọc `ChatResponse` để kiểm tra nội dung và metadata thay vì chỉ lấy một chuỗi.

### 5.3. Cấu hình mặc định của provider

Có thể đặt giới hạn làm mặc định cho model trong cấu hình ứng dụng, tùy thuộc tên property được starter hỗ trợ. Ví dụ minh họa cho OpenAI:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          max-completion-tokens: 512
```

Nếu phiên bản starter đang dùng chỉ hỗ trợ property cũ `max-tokens`, cần dùng đúng property theo phiên bản đó. Không khai báo cả hai tên cùng lúc nếu không hiểu rõ quy tắc ưu tiên. Giá trị theo request có thể ghi đè hoặc kết hợp với mặc định tùy cơ chế merge options của provider integration.

## 6. Options tương ứng ở các provider khác

Mỗi tích hợp Spring AI có lớp options riêng. Tên lớp, builder và thuộc tính Java phụ thuộc module/provider và phiên bản Spring AI. Các ví dụ sau minh họa cách đối chiếu tên thuộc tính; hãy kiểm tra đúng API đã cài trước khi sao chép vào dự án.

| Provider | Tên trường API | Dạng tên Java thường gặp trong options | Ý nghĩa |
|---|---|---|---|
| OpenAI Chat Completions | `max_completion_tokens` | `maxCompletionTokens` | Ngân sách token completion. |
| Anthropic | `max_tokens` | `maxTokens` | Giới hạn token phản hồi. |
| Gemini | `maxOutputTokens` | `maxOutputTokens` | Số token đầu ra tối đa trong generation config. |
| Ollama | `num_predict` | `numPredict` | Số token tối đa dự đoán/sinh. |
| Mistral | `max_tokens` | `maxTokens` | Giới hạn token completion. |
| Bedrock Converse | `maxTokens` | Tên thuộc tính theo inference configuration của model | Giới hạn đầu ra trong request Converse. |

Không nên tạo một lớp options chung chứa mọi tên tham số của mọi provider. Hãy phụ thuộc vào abstraction chung khi ứng dụng chỉ cần hành vi chuẩn hóa; dùng options riêng khi cần tính năng đặc thù. Nếu cần chuyển provider, hãy đặt phần cấu hình riêng trong lớp adapter hoặc cấu hình bean tương ứng để phần nghiệp vụ không phụ thuộc tên trường của nhà cung cấp.

Với một số model suy luận, giới hạn completion có thể tính cả token suy luận nội bộ cùng token hiển thị cho người dùng. Khi đó, phần văn bản nhìn thấy có thể ngắn hơn giới hạn được đặt. Cách tính chính xác phụ thuộc model và API; hãy xem mô tả usage của provider khi ước lượng ngân sách.

## 7. Chọn ngân sách token theo loại tác vụ

Không có một giá trị tối ưu cho mọi tác vụ. Có thể bắt đầu từ mục tiêu đầu ra, sau đó thử nghiệm trên bộ dữ liệu đại diện:

| Tác vụ | Đặc điểm đầu ra | Cách chọn giới hạn |
|---|---|---|
| Phân loại một yêu cầu | Nhãn ngắn hoặc một đối tượng nhỏ. | Đặt mức thấp, đủ cho nhãn và giải thích ngắn nếu cần. |
| Trả lời FAQ | Một vài đoạn văn. | Cấp đủ cho kết luận, căn cứ và bước tiếp theo; giới hạn độ dài theo giao diện. |
| Tóm tắt tài liệu | Độ dài phụ thuộc tài liệu và mức tóm tắt. | Xác định độ dài mục tiêu và dự phòng cho tiêu đề/định dạng. |
| Structured output/JSON | Nhiều trường, mảng hoặc nội dung lồng nhau. | Ước lượng toàn bộ schema và giá trị; tránh giới hạn quá thấp khiến JSON không hoàn chỉnh. |
| Sinh mã hoặc nội dung dài | Đầu ra có thể gồm nhiều đoạn và ký tự cấu trúc. | Đặt ngân sách cao hơn, chia tác vụ thành phần và kiểm tra việc hoàn tất. |
| Tool calling | Có thể sinh tên công cụ và tham số gọi. | Cấp đủ cho tool call; tính thêm các vòng gọi tiếp theo và kết quả tool đưa vào context. |

Các giá trị trong bảng là hướng dẫn định tính, không phải preset cố định. Cần đánh giá với model, ngôn ngữ, prompt và giới hạn chi phí thực tế. Với tiếng Việt hoặc đầu ra có nhiều mã, JSON và trích dẫn, số token có thể khác đáng kể so với ước lượng dựa trên số từ.

### Ngân sách cho structured output

Giả sử ứng dụng yêu cầu model trả một đối tượng có các trường `title`, `summary`, `tags` và `sources`. Nếu đặt output limit quá thấp, model có thể dừng sau trường `summary`, khiến JSON không hợp lệ. Cần dự trù token cho dấu ngoặc, tên trường, dấu phân cách, chuỗi escape và toàn bộ giá trị.

Không giải quyết lỗi JSON bị cắt bằng cách nối thêm dấu ngoặc một cách mù quáng. Hãy xác định phản hồi đã kết thúc do giới hạn hay lỗi khác, rồi chọn một trong các cách: tăng ngân sách trong giới hạn model, giảm độ dài từng trường, chia kết quả thành nhiều bước hoặc yêu cầu tạo lại có giới hạn.

## 8. Điều gì xảy ra khi chạm giới hạn?

Khi mô hình chạm output limit, provider thường kết thúc generation với một finish reason hoặc trạng thái tương ứng, chẳng hạn `length` hay `max_tokens`. Cách đặt tên và metadata phụ thuộc provider. Phản hồi có thể:

- Dừng giữa câu hoặc giữa một mục trong danh sách.
- Trả JSON hoặc structured output chưa đóng đủ cấu trúc.
- Dừng trước khi cung cấp căn cứ hoặc bước tiếp theo.
- Kết thúc một phần luồng streaming mà không có nội dung hoàn chỉnh.

Ứng dụng nên quan sát finish reason nếu provider cung cấp. Với Spring AI, metadata có thể được truy cập qua `ChatResponse` và `Generation`; tên trường cụ thể tùy phiên bản và provider.

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

ChatResponse response = chatModel.call(prompt);

if (response.getResults().isEmpty()) {
    throw new IllegalStateException("Model không trả về generation");
}

Generation generation = response.getResults().get(0);
String answer = generation.getOutput().getText();
String finishReason = generation.getMetadata().getFinishReason();

// Ánh xạ finishReason theo provider để phát hiện đầu ra bị giới hạn.
```

Đoạn mã minh họa đường truy cập metadata; cần kiểm tra kiểu và khả năng null của metadata trong phiên bản Spring AI/provider đang dùng. Không phải provider nào cũng trả finish reason. Nếu không có metadata, ứng dụng có thể kiểm tra schema, trạng thái parse và tính đầy đủ theo quy tắc nghiệp vụ.

Không hiển thị một kết quả bị cắt như thể đã hoàn tất. Với nội dung có tác động, hãy chuyển sang trạng thái cần xử lý lại hoặc xem xét thủ công. Nếu cần gọi lại model, giới hạn số lần và cân nhắc chi phí vì kết quả lần sau có thể khác.

## 9. Ảnh hưởng đến streaming và tool calling

### Streaming

Khi dùng `stream()`, output limit áp dụng cho quá trình sinh của request theo quy tắc provider, không phải là giới hạn riêng cho từng chunk. Các chunk chỉ là phần nội dung được phát ra trong quá trình sinh.

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.openai.OpenAiChatOptions;

// chatClient được inject từ cấu hình Spring.
Flux<String> chunks = chatClient.prompt()
    .user("Viết phần giải thích ngắn về Spring Bean.")
    .options(OpenAiChatOptions.builder()
        .maxCompletionTokens(512)
        .build())
    .stream()
    .content();
```

Ứng dụng có thể hiển thị chunk khi nhận được, nhưng cần phân biệt trạng thái đang sinh, hoàn tất và lỗi. Nếu stream kết thúc do giới hạn, nội dung đã phát ra có thể chưa đủ. Không lưu một phần nội dung như câu trả lời cuối cùng hoặc thực hiện hành động nghiệp vụ dựa trên chunk chưa được xác thực.

### Tool calling

Một vòng tool calling có thể gồm nhiều lần model generation:

1. Model tạo yêu cầu gọi công cụ cùng các tham số.
2. Backend xác thực quyền và tham số rồi thực thi công cụ.
3. Kết quả công cụ được đưa trở lại hội thoại.
4. Model tiếp tục tạo câu trả lời cuối.

Output limit của một lần sinh có thể được áp dụng riêng cho từng request/turn. Kết quả tool thường trở thành input ở lần gọi tiếp theo và tiêu thụ context token. Hãy kiểm soát cả giới hạn đầu ra của tool call lẫn ngân sách context của vòng tiếp theo. Không cho phép model tạo một tool call bị cắt hoặc thiếu tham số được backend thực thi.

## 10. Kết hợp output limit với các tham số khác

Output limit là một tham số độc lập với các tùy chọn sinh khác:

| Tham số | Tác động chính | Không thay thế cho |
|---|---|---|
| Output token limit | Giới hạn lượng nội dung được sinh. | Kiểm tra độ đúng hoặc phạm vi nghiệp vụ. |
| `temperature` | Ảnh hưởng mức độ đa dạng/ngẫu nhiên ở model hỗ trợ. | Giới hạn độ dài đầu ra. |
| `topP` / `topK` | Điều chỉnh cách lấy mẫu token theo hỗ trợ của model. | Ngân sách token. |
| Stop sequences | Yêu cầu dừng khi gặp chuỗi đã cấu hình theo hỗ trợ của provider. | Bảo đảm đầu ra hoàn chỉnh hoặc đúng schema. |
| Context window | Giới hạn tổng ngữ cảnh mà model xử lý. | Output limit của một lần sinh. |

Giảm temperature không làm output dài hơn hoặc ngắn hơn theo một quy tắc chắc chắn. Stop sequence có thể kết thúc phản hồi trước khi chạm output limit. Các tham số cần được đánh giá cùng nhau trên tác vụ thật.

## 11. Kiểm thử và quan sát giới hạn token

Nên kiểm thử ít nhất các trường hợp sau:

| Trường hợp | Điều cần xác minh |
|---|---|
| Đầu ra ngắn hơn giới hạn | Model có thể kết thúc bình thường mà không cố sinh đủ ngân sách. |
| Đầu ra chạm giới hạn | Ứng dụng phát hiện finish reason hoặc nhận diện nội dung chưa hoàn chỉnh. |
| Structured output dài | JSON/schema được parse và validate; nếu bị cắt, không xử lý như dữ liệu hợp lệ. |
| Model/provider không hỗ trợ option | Ứng dụng nhận lỗi cấu hình rõ ràng hoặc bỏ qua có chủ đích theo tài liệu provider. |
| Đổi model | Kiểm tra lại giới hạn tối đa, tên option, tokenizer, độ trễ và chi phí. |
| Streaming bị giới hạn hoặc lỗi | Phân biệt hoàn tất bình thường với stream kết thúc bất thường. |

Theo dõi usage token đầu vào/đầu ra nếu provider cung cấp metadata. Có thể ghi nhận model, provider, giới hạn được yêu cầu, usage thực tế, finish reason, độ trễ và trạng thái validator. Không ghi API key, dữ liệu nhạy cảm hoặc toàn bộ prompt vào log nếu không có cơ sở và biện pháp bảo vệ phù hợp.

Khi đánh giá prompt, hãy dùng tập câu hỏi đại diện có câu trả lời ngắn, dài, đa ngôn ngữ, JSON và tool calling. Đừng chỉ kiểm tra một trường hợp thành công. Model có thể thay đổi cách diễn đạt hoặc mức token khi đổi phiên bản dù prompt giữ nguyên.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Property không có tác dụng | Sai tên property hoặc starter không hỗ trợ trường đó. | Kiểm tra namespace, phiên bản và binding options của provider. |
| Request bị từ chối vì giới hạn | Giá trị vượt mức model hoặc không tương thích với endpoint. | Đối chiếu giới hạn model và API version; giảm về mức được hỗ trợ. |
| Đầu ra bị cắt giữa JSON | Output limit quá thấp so với schema và giá trị. | Tăng ngân sách hợp lý, rút gọn trường hoặc chia tác vụ. |
| Model dừng sớm hơn dự kiến | Stop sequence, từ chối nội dung hoặc provider kết thúc generation vì lý do khác. | Kiểm tra finish reason và metadata thay vì chỉ suy luận từ độ dài. |
| Đổi provider làm cấu hình lỗi | Tên option và cách diễn giải khác nhau. | Dùng options theo provider và kiểm thử lại sau khi chuyển. |
| Chi phí tăng ngoài dự kiến | Giới hạn quá cao, nhiều candidate hoặc nhiều vòng gọi model. | Theo dõi usage thực tế, đặt ngân sách theo tác vụ và giới hạn số lần retry/tool round. |

## 13. Checklist cấu hình output token limit

- [ ] Đã xác định model/provider và API endpoint cụ thể.
- [ ] Đã dùng đúng tên tham số cho API, ví dụ `maxCompletionTokens`, `maxTokens`, `maxOutputTokens` hoặc `numPredict` theo tích hợp.
- [ ] Đã kiểm tra output limit tối đa mà model hiện tại hỗ trợ.
- [ ] Đã tính đến token của định dạng, JSON, trích dẫn và tool arguments.
- [ ] Output limit phù hợp với mục tiêu độ dài và ngân sách chi phí.
- [ ] Context window còn đủ chỗ cho prompt, lịch sử, dữ liệu truy xuất và phần đầu ra.
- [ ] Có xử lý finish reason hoặc validator để phát hiện nội dung bị cắt.
- [ ] Streaming chỉ được xem là hoàn tất khi luồng kết thúc bình thường.
- [ ] Tool call được kiểm tra tham số và quyền trước khi thực thi.
- [ ] Đã chạy đánh giá lại khi đổi model, provider hoặc phiên bản Spring AI.

Giới hạn token đầu ra giúp ứng dụng Spring AI kiểm soát độ dài, chi phí và khả năng hoàn tất phản hồi. Vì mỗi provider có tên tham số và quy tắc riêng, hãy cấu hình qua options tương ứng, quan sát trạng thái kết thúc và kiểm thử trên tác vụ thực tế trước khi đưa model vào vận hành.
