# Giới hạn tính độc lập nhà cung cấp của ChatModel

Spring AI thiết kế Chat Model API như một lớp giao tiếp chung với nhiều dịch vụ và mô hình chat. Ứng dụng có thể gửi một Prompt đến ChatModel và nhận ChatResponse mà không cần gọi trực tiếp SDK riêng của OpenAI, Anthropic, Google GenAI hay Ollama. Nhờ abstraction này, thay provider thường chỉ cần đổi starter, cấu hình kết nối và bean được inject.

Tuy nhiên, tính độc lập đó có giới hạn. ChatModel chuẩn hóa cách gửi message và nhận response; nó không làm cho mọi model có cùng khả năng, tham số, chất lượng, giới hạn ngữ cảnh, metadata hoặc hành vi vận hành. Khi ứng dụng dùng tùy chọn riêng của provider hay tính năng mà model khác không hỗ trợ, mã nguồn và hành vi sẽ phụ thuộc vào lựa chọn đó.

Bài học này giải thích phần nào của ChatModel có thể dùng chung, phần nào vẫn gắn với provider/model và cách tổ chức ứng dụng để có thể thay đổi nhà cung cấp với chi phí kiểm soát được.

## 1. Tính độc lập provider có nghĩa gì?

Trong Spring AI, ChatModel là interface cấp thấp để gửi yêu cầu chat đến provider. Nó nhận Prompt và trả về ChatResponse; interface này cũng kế thừa StreamingChatModel để hỗ trợ API streaming.

Luồng cơ bản:

~~~mermaid
flowchart LR
    A[Service nghiệp vụ] --> B[ChatModel]
    B --> C[Provider integration]
    C --> D[API hoặc runtime của model]
    D --> C
    C --> E[ChatResponse]
    E --> A
~~~

Mã nghiệp vụ có thể phụ thuộc vào ChatModel, Prompt, Message, ChatOptions và ChatResponse. Provider integration chịu trách nhiệm chuyển những đối tượng chung này thành request của dịch vụ cụ thể và ánh xạ response ngược lại.

Tính độc lập đó có ba mức:

1. **Độc lập về kiểu API:** mã ứng dụng gọi cùng interface và làm việc với cùng cấu trúc Prompt/ChatResponse.
2. **Độc lập một phần về cấu hình:** các tùy chọn chung có thể được dùng ở nhiều provider, nhưng mức hỗ trợ và cách diễn giải có thể khác.
3. **Độc lập về hành vi:** chất lượng, năng lực, độ trễ, giới hạn, lỗi và chi phí có giống nhau hay không. Mức này không được bảo đảm chỉ bởi việc dùng ChatModel.

Spring AI giúp giảm phụ thuộc vào SDK và giao thức riêng trong phần lớn luồng chat thông thường. Ứng dụng vẫn cần đánh giá model thực tế trước khi thay provider.

## 2. Phần được chuẩn hóa bởi ChatModel

ChatModel cung cấp hợp đồng chung để gửi prompt và nhận response. Các thành phần quan trọng gồm:

| Thành phần | Vai trò chung |
| --- | --- |
| ChatModel | Gọi model đồng bộ bằng Prompt và nhận ChatResponse |
| StreamingChatModel | Nhận các phần response theo luồng reactive |
| Prompt | Đóng gói danh sách Message và tùy chọn gọi model |
| Message | Biểu diễn nội dung và vai trò như system, user, assistant hoặc tool |
| ChatOptions | Tập tùy chọn chat có tính portable |
| ChatResponse | Bao bọc các Generation và metadata của response |
| Generation | Đại diện cho một phương án đầu ra và metadata tương ứng |

Ví dụ gọi model thông qua interface:

~~~java
@Service
public class AssistantService {
    private final ChatModel chatModel;

    public AssistantService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(
            List.of(new UserMessage(question))
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult()
            .getOutput()
            .getText();
    }
}
~~~

Service này không tham chiếu class implementation của một provider. Khi cấu hình Spring context với ChatModel khác, phần gọi API vẫn giữ nguyên. Trong ứng dụng production, nên bổ sung kiểm tra response rỗng, trạng thái kết thúc và đầu ra không có văn bản trước khi trả kết quả.

Với streaming, cùng abstraction cho phép nhận Flux của ChatResponse:

~~~java
public Flux<ChatResponse> streamAnswer(String question) {
    Prompt prompt = new Prompt(
        List.of(new UserMessage(question))
    );
    return chatModel.stream(prompt);
}
~~~

Hình dạng API thống nhất giúp service có thể làm việc với luồng dữ liệu chung. Thời gian đến chunk đầu tiên, cách chia chunk, metadata trong từng chunk, hủy subscription và khả năng streaming thực tế vẫn cần kiểm tra theo integration và model.

## 3. ChatOptions portable và tùy chọn riêng provider

ChatOptions định nghĩa một tập tham số phổ biến như model, temperature, maxTokens, topP, topK, frequencyPenalty, presencePenalty và stopSequences. Đây là lớp giao tiếp chung để cấu hình hành vi sinh.

Ví dụ:

~~~java
ChatOptions options = ChatOptions.builder()
    .model("model-id")
    .temperature(0.2)
    .maxTokens(500)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Tóm tắt Spring Boot trong ba ý.")),
    options
);

ChatResponse response = chatModel.call(prompt);
~~~

Đoạn mã chỉ dùng các trường phổ biến của ChatOptions. Tuy nhiên, cùng một tên thuộc tính không bảo đảm mọi provider xử lý giống nhau. Một model có thể bỏ qua một tham số, giới hạn miền giá trị khác hoặc hỗ trợ tham số đó theo cách riêng.

Provider integration còn có class options riêng, ví dụ OpenAiChatOptions, AnthropicChatOptions hoặc MistralAiChatOptions. Chúng có thể mở thêm các trường không có trong ChatOptions chung, chẳng hạn seed, logit bias, response format hay cấu hình reasoning đặc thù.

| Lựa chọn | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| ChatOptions chung | Dễ tái sử dụng và thay provider | Chỉ có tập tham số phổ biến; mức hỗ trợ vẫn tùy model |
| Options riêng provider | Truy cập đầy đủ tính năng đặc thù | Mã cấu hình phụ thuộc class và semantics của provider |
| Cấu hình qua application properties | Tách cấu hình khỏi mã nguồn, thuận tiện theo môi trường | Tên thuộc tính và cấu trúc vẫn theo provider |

Nên giữ ChatOptions chung ở tầng nghiệp vụ. Nếu một tính năng cần tùy chọn riêng, hãy chuyển đổi từ cấu hình nghiệp vụ sang options của provider trong lớp tích hợp. Tránh để domain service nhận hoặc trả về OpenAiChatOptions hay AnthropicChatOptions.

Lưu ý về cách hợp nhất options: khi gọi trực tiếp ChatModel.call(Prompt) hoặc stream(Prompt), Prompt có options sẽ được dùng thay cho options mặc định của model. Nếu muốn dùng mặc định của model, tạo Prompt không có options. Khi dùng ChatClient, API options có cơ chế customizer/delta để ghi đè một phần giá trị mặc định. Hãy kiểm tra semantics của phiên bản Spring AI đang dùng trước khi dựa vào việc hợp nhất cấu hình.

## 4. Những khác biệt vẫn phụ thuộc provider và model

### 4.1. Khả năng của model

Một provider có thể cung cấp nhiều model với tập tính năng khác nhau. Model văn bản có thể không nhận hình ảnh; model đa phương thức có thể nhận ảnh nhưng không xử lý audio; model khác có thể hỗ trợ video hoặc tài liệu.

Các khả năng cần kiểm tra gồm:

- Streaming và định dạng chunk.
- Tool/function calling.
- Structured output hoặc JSON Schema native.
- Hình ảnh, audio, video và tài liệu.
- Context window và giới hạn output token.
- Embedding, reranking hoặc moderation nếu ứng dụng cần các model khác ngoài chat.
- Reasoning hoặc metadata đặc thù.

Không thể kết luận một model hỗ trợ tính năng chỉ vì provider của nó có một model khác hỗ trợ. Hãy kiểm tra đúng model id, phiên bản API và integration được cấu hình.

### 4.2. Tham số và cách diễn giải

Temperature, topP, topK và maxTokens là các tên quen thuộc, nhưng provider có thể có miền giá trị, mặc định hoặc giới hạn khác nhau. Một số model không hỗ trợ sampling control hoặc không cho phép thay đổi một vài tham số.

Khi đổi model, cần kiểm tra:

1. Tham số có được provider hỗ trợ không?
2. Miền giá trị hợp lệ có giống nhau không?
3. Tên max token có tương ứng giới hạn input, output hay tổng cộng không?
4. Model có bỏ qua tham số mà không báo lỗi không?
5. Kết quả có thay đổi đáng kể dù cấu hình giữ nguyên không?

Không giả định temperature bằng 0 tạo ra kết quả hoàn toàn xác định. Model version, prompt, backend và các yếu tố khác vẫn có thể làm đầu ra thay đổi.

### 4.3. Structured output

Spring AI có thể hướng model trả nội dung theo schema và chuyển response thành DTO thông qua ChatClient. Cách chuyển đổi ở tầng ứng dụng giúp giảm phụ thuộc vào JSON format riêng của một provider.

Tuy nhiên, structured output có hai dạng khác nhau:

- **Chuyển đổi ở tầng Spring AI:** ứng dụng hướng dẫn model tạo JSON rồi parse thành kiểu Java. Đây là cơ chế chung, nhưng model vẫn có thể trả nội dung sai schema.
- **Structured output native:** provider nhận schema hoặc response format ở API và áp dụng ràng buộc tại phía dịch vụ. Mức hỗ trợ phụ thuộc provider và model.

Nếu ứng dụng cần kết quả có cấu trúc, hãy parse và validate DTO sau khi nhận response. Khi dùng native structured output, kiểm tra provider/model đích có hỗ trợ đúng chế độ schema cần thiết không. Không coi việc deserialize thành công là bằng chứng dữ liệu đúng nghiệp vụ.

### 4.4. Tool calling

Tool calling có thể được biểu diễn qua abstraction chung, nhưng cách thực thi vòng lặp phụ thuộc API và phiên bản Spring AI.

Trong Spring AI 2.1, gọi trực tiếp ChatModel với tool definitions sẽ trả về response chứa yêu cầu gọi tool. ChatModel không tự thực thi tool và không tự gọi lại model. Caller phải kiểm tra tool call, xác thực quyền, thực thi tool rồi gửi lịch sử cập nhật cho model.

Với ChatClient, ToolCallingAdvisor có thể quản lý vòng lặp tool calling và kết hợp với advisor khác. Điều này làm cho ChatClient phù hợp với phần lớn ứng dụng chat, RAG và assistant. Dùng ChatModel trực tiếp khi ứng dụng cần tự điều khiển orchestrator hoặc xây dựng hạ tầng cấp thấp.

Không nên giả định mã xử lý tool calling từ Spring AI 1.x có cùng hành vi với 2.x. Hãy đọc upgrade notes khi nâng phiên bản.

### 4.5. Đa phương thức và message parts

Message API của Spring AI có thể biểu diễn văn bản, media, tool call, tool result và một số phần nội dung khác. Việc truyền được MediaPart qua abstraction chung không có nghĩa mọi model nhận được mọi loại media.

Kiểm tra định dạng MIME, kích thước, số lượng ảnh, giới hạn file, cách truyền dữ liệu và modality được hỗ trợ. Model có thể nhận ảnh nhưng không nhận video; một integration có thể hỗ trợ PDF trong khi integration khác yêu cầu ứng dụng trích xuất nội dung trước.

### 4.6. Metadata và payload riêng

ChatResponse và Generation cung cấp metadata chung, nhưng các provider có thể trả thêm trường riêng. Ví dụ finish reason, usage, model identifier, refusal marker hoặc thông tin reasoning có thể không giống nhau.

Trong API mới, một số nội dung reasoning có thể mang OpaquePayload gắn với provider. Model đã tạo payload có thể yêu cầu ứng dụng gửi lại nguyên vẹn ở lượt tiếp theo. Provider khác có thể bỏ qua payload đó. Vì vậy, lịch sử hội thoại có thể được chuyển giữa provider ở phần message chung, nhưng không bảo đảm mọi metadata hoặc nội dung đặc thù được giữ nguyên ý nghĩa.

Nếu ứng dụng cần audit hoặc tính chi phí, hãy chuẩn hóa các trường có ý nghĩa chung trong lớp tích hợp và giữ dữ liệu riêng provider ở vùng metadata mở rộng.

### 4.7. Lỗi, retry và quan sát

Các provider có thể dùng mã lỗi và loại exception khác nhau cho:

- Xác thực thất bại hoặc thiếu quyền.
- Hết quota hoặc rate limit.
- Request không hợp lệ.
- Model không tồn tại hoặc không khả dụng.
- Timeout, lỗi mạng hoặc lỗi dịch vụ.
- Nội dung bị từ chối hoặc giới hạn chính sách.

Spring AI và các thư viện nền có thể cung cấp retry hoặc observability, nhưng cách provider trả usage, trạng thái, trace và lỗi vẫn khác. Không retry mọi exception. Retry chỉ nên áp dụng cho lỗi tạm thời, có giới hạn số lần, backoff, timeout tổng và cân nhắc chi phí.

## 5. ChatModel và ChatClient ở ranh giới provider

ChatModel là interface thấp để gửi Prompt và nhận ChatResponse. Nó phù hợp khi cần điều khiển trực tiếp request/response hoặc xây dựng một orchestrator riêng.

ChatClient là API fluent cấp ứng dụng. Nó giúp tạo prompt, cấu hình mặc định và ghép advisors cho memory, retrieval, observability hoặc tool calling. Đối với chat app thông thường, ChatClient thường là điểm vào tiện lợi hơn.

~~~mermaid
flowchart TD
    A[Service nghiệp vụ] --> B[ChatClient hoặc cổng ứng dụng]
    B --> C[Prompt / ChatOptions chung]
    C --> D[ChatModel]
    D --> E[Provider adapter]
    E --> F[Cloud API hoặc local runtime]
    F --> E
    E --> G[ChatResponse chung + metadata]
    G --> B
    B --> H[Kiểm tra và ánh xạ domain]
~~~

Để giữ ranh giới rõ ràng:

- Domain chỉ biết yêu cầu nghiệp vụ và kiểu kết quả của ứng dụng.
- Application service gọi một port hoặc gateway nội bộ.
- Adapter Spring AI ánh xạ port sang Prompt, ChatOptions và ChatResponse.
- Provider-specific options và error mapping nằm trong adapter.
- Cấu hình chọn provider/model nằm ở tầng deployment hoặc Spring configuration.

## 6. Thiết kế một gateway để giới hạn phụ thuộc

Với ứng dụng có nhiều tính năng AI, có thể định nghĩa một interface nội bộ thể hiện nhu cầu nghiệp vụ:

~~~java
public interface SupportAssistant {
    SupportAnswer answer(SupportQuestion question);
}
~~~

Implementation dùng Spring AI:

~~~java
@Service
public class SpringAiSupportAssistant implements SupportAssistant {
    private final ChatModel chatModel;

    public SpringAiSupportAssistant(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    @Override
    public SupportAnswer answer(SupportQuestion question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage(
                "Bạn là trợ lý hỗ trợ. Trả lời ngắn gọn và nêu rõ khi thiếu dữ kiện."
            ),
            new UserMessage(question.text())
        ));

        ChatResponse response = chatModel.call(prompt);
        String text = response.getResult().getOutput().getText();

        return new SupportAnswer(text);
    }
}
~~~

Đây là ví dụ tối giản để minh họa ranh giới. Ứng dụng thực tế cần validate response, xử lý tool call/refusal, timeout, lỗi và schema. Khi thay provider, adapter có thể giữ nguyên nếu chỉ dùng API chung; nếu cần một tính năng riêng, thay đổi được giới hạn trong cấu hình hoặc implementation của adapter.

Không nên tạo một gateway tổng quát đến mức làm mất ý nghĩa nghiệp vụ. Các phương thức như answerSupportQuestion, summarizeDocument hoặc classifyTicket thường dễ kiểm soát và kiểm thử hơn một phương thức nhận map tùy ý.

## 7. Chuyển provider mà không làm thay đổi toàn bộ ứng dụng

Một lần chuyển provider thường cần các bước sau:

1. Chọn model đích và kiểm tra tính năng bắt buộc.
2. Thay starter dependency và cấu hình provider trong môi trường triển khai.
3. Cấu hình credential, endpoint, model id và giới hạn request.
4. Ánh xạ ChatOptions chung và loại bỏ hoặc thay thế options riêng provider.
5. Kiểm tra lại prompt, message roles, tool calling và structured output.
6. Chạy contract test và evaluation test với bộ dữ liệu đại diện.
7. So sánh chất lượng, latency, throughput, usage, lỗi và chi phí.
8. Triển khai có kiểm soát và giữ khả năng quay lại cấu hình cũ.

Nếu mã ứng dụng chỉ dùng abstraction chung, thay provider có thể không cần sửa domain service. Tuy nhiên, vẫn phải đánh giá lại hành vi vì cùng prompt không bảo đảm tạo ra kết quả tương đương.

## 8. Fallback giữa các provider không phải lúc nào cũng an toàn

Có thể cấu hình model dự phòng khi provider chính gặp lỗi. Nhưng không nên coi fallback là thao tác đổi URL đơn giản.

Trước khi gửi request sang provider dự phòng, cần xác minh:

- Dữ liệu của request có được phép chuyển sang provider đó không?
- Model dự phòng có hỗ trợ modality và tool cần thiết không?
- Schema, giới hạn token và cách xử lý refusal có tương thích không?
- Kết quả từ model dự phòng có đáp ứng ngưỡng chất lượng không?
- Retry hoặc fallback có làm tăng chi phí và thời gian vượt ngân sách không?
- Có cần thông báo cho người dùng hoặc ghi nhận model đã xử lý request không?

Với thao tác nhạy cảm, có thể chọn fail closed hoặc chuyển cho người vận hành thay vì tự động chuyển sang provider khác. Fallback cần là một chính sách nghiệp vụ có kiểm soát.

## 9. Kiểm thử mức độ portable

Không có một unit test duy nhất chứng minh ứng dụng portable. Nên kiểm thử ở nhiều lớp:

| Loại kiểm thử | Điều cần xác minh |
| --- | --- |
| Unit test của domain service | Service dùng đúng port, kiểm tra kết quả và áp dụng quy tắc nghiệp vụ |
| Adapter test | Prompt, message, options và response được ánh xạ đúng |
| Provider contract test | Model đích hỗ trợ streaming, tools, media và options cần thiết |
| Evaluation test | Chất lượng câu trả lời, schema, trích dẫn và tỷ lệ cần con người sửa |
| Resilience test | Timeout, rate limit, retry, fallback và hủy streaming |
| Cost/performance test | Latency, token usage, throughput và chi phí theo tải dự kiến |

Unit test nên mock ChatModel hoặc gateway để kiểm tra logic mà không gọi mạng. Provider contract test nên chạy với từng provider/model được hỗ trợ. Evaluation test dùng bộ prompt và dữ liệu đại diện, không chỉ so sánh chuỗi đầu ra chính xác vì mô hình có tính không tất định.

Nên có một ma trận khả năng theo tác vụ:

| Tác vụ | Yêu cầu tối thiểu | Cách xác minh |
| --- | --- | --- |
| Hỏi đáp văn bản | System/user message, giới hạn token | Kiểm tra chất lượng và ngôn ngữ |
| Streaming | Chunk, hủy, lỗi giữa luồng | Đo thời gian chunk đầu và tổng thời gian |
| Trích xuất DTO | JSON/schema, parser và validation | Test schema hợp lệ và dữ liệu sai |
| Tool calling | Gửi tool schema và xử lý kết quả | Test quyền, tham số, nhiều vòng gọi |
| Hình ảnh/tài liệu | Media type và giới hạn payload | Test file thực tế theo MIME/size |
| Fallback | Chính sách dữ liệu và năng lực model dự phòng | Mô phỏng lỗi và kiểm tra tuyến xử lý |

## 10. Checklist trước khi cam kết hỗ trợ nhiều provider

- [ ] Domain không tham chiếu class options hoặc exception riêng của provider.
- [ ] Có adapter/gateway rõ ràng cho luồng gọi model.
- [ ] Cấu hình provider, model id và credential nằm ngoài domain.
- [ ] Các ChatOptions được dùng đã được xác minh trên từng model.
- [ ] Streaming, tool calling, structured output và media đã được kiểm thử riêng.
- [ ] Metadata riêng được lưu ở vùng mở rộng, không ép thành trường chung sai nghĩa.
- [ ] Có mapping lỗi và chính sách retry theo loại lỗi.
- [ ] Fallback tuân thủ chính sách dữ liệu, chất lượng và chi phí.
- [ ] Có contract test và evaluation test cho từng model triển khai.
- [ ] Có thể nhận diện provider/model/version trong log và trace mà không lộ dữ liệu nhạy cảm.

## 11. Kết luận

ChatModel làm cho phần giao tiếp cơ bản với mô hình chat có một hợp đồng Java thống nhất. Điều này giảm phụ thuộc trực tiếp vào SDK và giúp thay provider với ít thay đổi hơn ở mã ứng dụng.

Giới hạn xuất hiện khi ứng dụng cần tính năng riêng, tham số đặc thù hoặc dựa vào hành vi cụ thể của model. Vì vậy, tính portable phải được thiết kế qua ranh giới domain, adapter, cấu hình và bộ kiểm thử cho từng provider. Dùng ChatModel là nền tảng để giảm coupling; kiểm thử năng lực và hành vi thực tế mới cho biết việc chuyển đổi có an toàn hay không.

## 12. Tài liệu tham khảo

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): hợp đồng ChatModel, Prompt, ChatOptions, ChatResponse và message parts.
- [Spring AI Reference — Chat Models Comparison](https://docs.spring.io/spring-ai/reference/api/chat/comparison.html): so sánh modality, tool calling, streaming, retry, observability và structured output theo integration.
- [Spring AI Reference — Prompt Engineering Patterns](https://docs.spring.io/spring-ai/reference/api/chat/prompt-engineering-patterns.html): ChatOptions portable và model-specific options.
- [Spring AI Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): hành vi gọi tool ở tầng ChatModel và vòng lặp thực thi.
- [Spring AI Reference — Choosing a Model Provider](https://docs.spring.io/spring-ai/reference/get-started/choose-provider.html): chuyển provider và sử dụng nhiều model.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi API và hành vi giữa các phiên bản.

Các chi tiết về tool calling, options và metadata trong bài dựa trên Spring AI 2.1.0. Nếu dự án dùng dòng 1.x hoặc phiên bản khác, hãy đối chiếu Javadoc và upgrade notes trước khi áp dụng.
