# Tạo Advisor kiểm soát ngân sách hoặc chọn bộ nhớ theo yêu cầu

Trong ứng dụng Spring AI, cùng một ChatClient có thể phục vụ nhiều lượt hội thoại với mục đích rất khác nhau. Một câu “Xin chào” không cần nạp hàng chục Message và tài liệu RAG; câu “Hãy đối chiếu quyết định thiết kế tuần trước” có thể cần lịch sử và ký ức ngữ nghĩa rộng hơn. Nếu ứng dụng dùng **một cấu hình ngữ cảnh cố định** cho mọi yêu cầu, chi phí token dễ tăng, câu trả lời bị nhiễu hoặc dữ liệu từ nguồn không cần thiết được chuyển tới mô hình.

**Advisor tùy biến** cho phép can thiệp vào chuỗi xử lý của **ChatClient** để áp dụng một chính sách thống nhất: từ chối request vượt ngân sách, chọn phạm vi đọc bộ nhớ, giới hạn retrieval, đưa ra metric và quyết định khi nào nên hỏi người dùng thay vì mở rộng ngữ cảnh. Nhưng Advisor **không tự sinh ra token budget thực** hay **tự phân quyền dữ liệu**. Muốn an toàn, ta phải phân biệt mức giới hạn ước lượng với số token chính xác, phạm vi lưu trữ với phạm vi được phép đọc, và chính sách có thể thay đổi theo request với trạng thái dùng chung.

Bài học thuộc chương **Tùy biến Advisor** của module **SPRING_AI_MEMORY_ADVISORS**. Chúng ta sẽ xây một **CallAdvisor + StreamAdvisor kiểm tra kích thước Prompt**, tích hợp MessageChatMemoryAdvisor, phân tích cách chọn bộ nhớ theo request, đưa ra hướng cập nhật với Session Memory 2.1 và kết nối Vector Store/RAG. Các ví dụ đi cùng thử nghiệm cho quyền riêng tư, chi phí, tính nhất quán, streaming và nhiều người dùng đồng thời.

> **Phạm vi phiên bản:** Mẫu CallAdvisor, StreamAdvisor, ChatClientRequest và ChatClientResponse ở đây áp dụng cho dòng API Spring AI 1.0+ có các giao diện đó. Từ Spring AI **2.1.0**, ChatMemory, ChatMemoryRepository và MessageChatMemoryAdvisor được đánh dấu deprecated để chuyển sang **Session Memory**; VectorStoreChatMemoryAdvisor vẫn được hỗ trợ. Vì vậy cần chốt phiên bản dependency và chạy integration test trước khi dùng mã trong production.

## 1. Khi nào nên viết Advisor tùy biến?

Spring AI đã có nhiều Advisor thông dụng: MessageChatMemoryAdvisor, VectorStoreChatMemoryAdvisor, QuestionAnswerAdvisor, RetrievalAugmentationAdvisor và các Advisor phục vụ session. Không nên viết lại chúng nếu chỉ cần cấu hình mặc định.

Một Advisor tùy biến phù hợp khi cần quy tắc **cắt ngang nhiều lời gọi**, ví dụ:

| Nhu cầu | Có nên dùng Advisor tùy biến? | Giới hạn phải hiểu |
| --- | --- | --- |
| Từ chối Prompt quá lớn trước khi gửi tới ChatModel | Có; dễ áp dụng chung cho call/stream | Cần đếm đúng token thực nếu muốn cam kết theo token |
| Áp dụng hạn mức mặc định theo nhóm user/tenant | Có thể | Phải lấy quyền từ server, không tin cấu hình do client tự khai |
| Theo dõi token/chi phí và loại request | Có thể kết hợp Advisor và telemetry | Usage thực tế chỉ biết sau lời gọi, có thể thiếu ở một số stream |
| Chọn cửa sổ lịch sử ngắn hoặc dài | Có, hoặc cấu hình Session Memory theo request | Phải xét API bộ nhớ hỗ trợ policy runtime |
| Chọn kho memory in-memory/JDBC cho từng request | Nên cân nhắc service/router có kiểm soát | Không được làm thay đổi trạng thái mutable của một Advisor singleton |
| Chọn topK theo loại câu hỏi RAG | Có thể điều phối bằng Advisor/param được hỗ trợ | topK không bằng ngân sách token hay kiểm tra quyền |
| Giới hạn số lượt gọi tool | Nên dùng cơ chế tool-call limits chuyên dụng trước | Memory Advisor không thay thế giới hạn thực thi tool |
| Phân quyền conversation ID hoặc Document | Thực thi tại tầng nghiệp vụ/repository; Advisor có thể kiểm tra thêm | Không được xem Prompt là ranh giới bảo mật |

**Quy tắc ưu tiên:** dùng tính năng chuẩn trước; viết Advisor khi có **chính sách xử lý request** cần tái sử dụng, cần audit/metric hoặc cần điều phối các thành phần khác.

## 2. Nhìn đúng vị trí của Advisor trong ChatClient

Advisor là thành phần bao quanh lời gọi ChatModel. API Spring AI có các giao diện chính:

- **CallAdvisor** và **CallAdvisorChain** cho lời gọi đồng bộ.
- **StreamAdvisor** và **StreamAdvisorChain** cho streaming.
- **ChatClientRequest** mang Prompt và context của lần gọi.
- **ChatClientResponse** mang kết quả và context của chuỗi xử lý.
- **getOrder()** quyết định thứ tự Advisor; số **nhỏ hơn** chạy trước ở chiều request.
- **getName()** giúp định danh Advisor trong quan sát và kiểm thử.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant A as Service đã xác thực
    participant C as ChatClient
    participant M as Memory Advisor
    participant B as Budget Advisor tùy biến
    participant L as ChatModel

    U->>A: Hỏi trong thread T
    A->>A: Kiểm tra tenant/user và chính sách
    A->>C: UserMessage + conversationId + profile
    C->>M: Đọc lịch sử theo thread T
    M->>B: Prompt đã tăng ngữ cảnh
    B->>B: Kiểm tra giới hạn đã định
    alt Trong giới hạn
        B->>L: Cho phép request
        L-->>B: ChatResponse
        B-->>M: ChatClientResponse
        M-->>C: Cập nhật memory theo hợp đồng
        C-->>A: Câu trả lời
    else Vượt giới hạn
        B-->>M: Exception, không gọi ChatModel
        M-->>C: Xử lý lỗi theo contract
        C-->>A: Báo vượt giới hạn
    end
~~~

Đây là **sơ đồ khái niệm** với Memory Advisor nằm trước Budget Advisor. Không phải mọi Advisor đều xây Prompt theo cách giống nhau; cần kiểm tra getOrder thực tế và những phần dữ liệu xuất hiện ở thời điểm kiểm tra.

### Vì sao thứ tự quan trọng?

Giả sử Budget Advisor kiểm tra câu hỏi “Xin chào” chỉ có 9 ký tự **trước** khi Memory Advisor tải 200 Message dài vào Prompt. Quyết định ngân sách của nó chỉ dựa vào câu hỏi thô, không đại diện cho ngữ cảnh mô hình thực sự nhận.

Ngược lại, nếu đặt Budget Advisor **sau** Memory Advisor và Retrieval Advisor, nó có thể thấy những nội dung đã được bổ sung trước đó. Tuy nhiên, việc đọc ChatMemory hoặc tìm Vector Store có thể **đã tốn tài nguyên** trước khi budget chặn lời gọi mô hình.

Vì vậy có thể cần hai điểm kiểm tra:

1. **Early gate:** kiểm tra quyền, quota, số request/phút và mức input cực lớn **trước** khi truy xuất memory/RAG.
2. **Late gate:** kiểm tra Prompt sau khi các thành phần liên quan đã bổ sung ngữ cảnh, nhưng **trước** khi gửi tới ChatModel.

Một custom Advisor duy nhất không tự bao phủ được mọi chi phí nếu dữ liệu tiếp tục phát sinh ở những Advisor phía sau hoặc trong vòng lặp gọi tool.

## 3. Bốn loại ngân sách dễ bị nhầm

| Ngân sách | Đơn vị | Đặt ở đâu? | Giới hạn |
| --- | --- | --- | --- |
| **Kích thước input** | Ký tự/byte | API hoặc Advisor | Không đo chính xác token |
| **Token Prompt** | Token theo tokenizer của model | Estimator hoặc tầng xây Prompt | Phải tính Message, tool schema, media, retrieval |
| **Token output** | Token sinh tối đa | Model-specific ChatOptions | Không phải param tùy ý của Advisor |
| **Ngân sách tiền/chi phí** | Đơn vị tiền, quota đã cấp | Quota service + usage meter | Giá theo model, vùng, cache, embedding/tool |
| **Ngân sách retrieval** | topK, số đoạn, byte hoặc token | Retrieval Advisor/Vector Store | topK giới hạn Document, không giới hạn token |
| **Ngân sách thời gian** | Deadline/timeout | HTTP, ChatModel, tool, Reactor | Timeout không hủy chắc chắn mọi side effect |

Ở mức tối thiểu, một **Prompt hợp lệ** phải dành chỗ cho:

~~~text
Ngân sách cửa sổ ngữ cảnh của model
  = SystemMessage
  + các Message từ ChatMemory/Session Memory
  + UserMessage mới
  + Document/đoạn RAG được chèn
  + mô tả công cụ hoặc tool results
  + overhead định dạng/role theo provider
  + token dự phòng cho phản hồi
~~~

Nếu model có context window C, thiết kế có thể yêu cầu:

~~~text
estimatedInputTokens + reservedOutputTokens <= C - safetyMargin
~~~

Đây là **bất đẳng thức thiết kế**. Nó chỉ có ý nghĩa khi estimate đủ thành phần, phù hợp model và tính đến overhead. Lấy độ dài String chia cho bốn không thể trở thành cam kết token chính xác cho mọi ngôn ngữ, model hoặc đầu vào đa phương thức.

### Budget “trước request” và “sau request”

**Trước lời gọi:** có thể ước lượng token/input, kiểm tra quota còn lại hoặc chặn yêu cầu vượt giới hạn.

**Sau lời gọi:** ChatResponse có thể cung cấp usage thực tế và chi phí có thể được tính/đối soát. Usage sau lời gọi **không thể tự ngăn** request vừa hoàn tất tiêu tiền. Với quota tài chính chặt, cần **reserve quota trước**, finalize/rollback theo usage thực tế sau, cùng chính sách cho lỗi, streaming và retry.

## 4. Thiết kế một custom Advisor kiểm tra ngân sách kích thước Prompt

Ta bắt đầu với giới hạn **ký tự của các Message dạng văn bản**. Đây là bước dễ hiểu, có tác dụng bảo vệ tối thiểu, nhưng **không được gọi nó là token budget chính xác**.

Chính sách minh họa:

~~~text
Profile STRICT:
  maxPromptTextChars = 4_000

Profile STANDARD:
  maxPromptTextChars = 12_000

Nếu thiếu profile:
  Dùng STRICT (không tự nâng hạn mức)

Nếu profile lạ:
  Từ chối (fail closed)

Nếu vượt giới hạn:
  Không gọi nextCall / nextStream
~~~

Giá trị profile phải được chọn bởi **server sau khi xác thực và phân quyền**. Nếu client được tự gửi profile STANDARD, một người có thể tự nâng ngân sách nếu không có bước kiểm tra quyền.

### Cấu trúc Advisor

Một custom Advisor triển khai **CallAdvisor và StreamAdvisor** để cùng chính sách hoạt động trên hai đường xử lý:

~~~java
import java.util.Objects;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.Message;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class PromptCharacterBudgetAdvisor
        implements CallAdvisor, StreamAdvisor {

    public static final String PROFILE_KEY = "app.budget.profile";

    public enum Profile {
        STRICT, STANDARD
    }

    @Override
    public String getName() {
        return "PromptCharacterBudgetAdvisor";
    }

    @Override
    public int getOrder() {
        // Ví dụ: sau MessageChatMemoryAdvisor mặc định (+200)
        // nhưng trước ToolCallingAdvisor mặc định (+300).
        return Ordered.HIGHEST_PRECEDENCE + 250;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        check(request);
        return chain.nextCall(request);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            check(request);
            return chain.nextStream(request);
        });
    }

    void check(ChatClientRequest request) {
        Objects.requireNonNull(request, "request");

        Object raw = request.context().get(PROFILE_KEY);
        Profile profile;

        if (raw == null) {
            profile = Profile.STRICT;
        }
        else if (raw instanceof Profile value) {
            profile = value;
        }
        else {
            throw new IllegalArgumentException(
                    "Budget profile không hợp lệ");
        }

        long limit = switch (profile) {
            case STRICT -> 4_000L;
            case STANDARD -> 12_000L;
        };

        long chars = request.prompt()
                .getInstructions()
                .stream()
                .map(Message::getText)
                .filter(Objects::nonNull)
                .mapToLong(String::length)
                .sum();

        if (chars > limit) {
            // Không log nội dung Message hoặc token nhạy cảm.
            throw new PromptSizeExceededException(
                    "Kích thước Prompt vượt chính sách");
        }
    }

    public static final class PromptSizeExceededException
            extends RuntimeException {

        public PromptSizeExceededException(String message) {
            super(message);
        }
    }
}
~~~

**Những giới hạn phải ghi rõ khi dùng mẫu này:**

- Chỉ cộng **ký tự trong Message.getText()**, không tính toàn bộ media, tool schema, overhead định dạng provider hay chi phí embedding.
- Chỉ nhìn thấy **Prompt tại đúng vị trí order +250**. Nếu RAG chạy sau Advisor này hoặc tool output được thêm ở vòng lặp sau, phần đó chưa nằm trong phép đếm.
- Không cắt bớt Message hay tạo Prompt mới; Advisor **chặn request** khi quá ngưỡng. Đây là chính sách minh họa, không phải bộ nén/compactor.
- Một số Message có nội dung phi văn bản; kiểm tra riêng kích thước media, số tool definitions và payload khác.
- Không sử dụng exception chung này làm thông báo HTTP lộ kích thước hoặc nội dung Prompt. Ánh xạ lỗi sang trạng thái API rõ ràng, ví dụ request too large, nhưng không đưa dữ liệu riêng tư ra log.
- Với streaming, **Flux.defer** thực hiện kiểm tra lúc subscribe, tránh gọi nextStream khi đã bị chặn; nó không tự xử lý quota, retry hay idempotency.

### Vì sao getOrder +250?

Theo cấu hình mặc định trong tài liệu Spring AI 2.x, **MessageChatMemoryAdvisor** thường ở **HIGHEST_PRECEDENCE + 200**, còn **ToolCallingAdvisor** ở **+300**. Budget Advisor +250 được đặt **sau** bộ nhớ Message nhưng **trước** vòng tool, giúp kiểm tra phần lịch sử đã bổ sung ở lần gọi ban đầu.

Tuy nhiên, nếu một Retrieval Advisor ở order **lớn hơn +250**, nó sẽ chạy sau budget gate và có thể bổ sung hàng nghìn ký tự tài liệu mà gate chưa thấy. Nếu dùng Session Memory 2.1, **SessionMemoryAdvisor** mặc định ở **+1000 bên trong vòng tool**, nên +250 cũng không nhìn thấy view lịch sử của session. **Không dùng getOrder +250 làm một bảo đảm token cap toàn diện** cho mọi cấu hình.

Nếu muốn budget gate có khả năng nhìn thấy Prompt cuối:

1. Quy định thứ tự tất cả Advisor liên quan trong dự án.
2. Kiểm tra giá trị getOrder thực tế, không phụ thuộc thứ tự khai báo trong danh sách.
3. Thử nghiệm với Memory/RAG/tool đều bật, chụp Prompt mà ChatModel stub nhận.
4. Đặt gate hoặc cơ chế kiểm tra bổ sung ngay tại ranh giới trước ChatModel trong trường hợp cần.
5. Không để một Advisor phía sau gate thêm dữ liệu vượt giới hạn mà không được kiểm tra lại.

## 5. Tích hợp Budget Advisor với ChatMemory và ChatClient

Một cấu hình demo với Spring AI ChatMemory API:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BudgetChatConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory memory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build(),
                        new PromptCharacterBudgetAdvisor()
                )
                .build();
    }
}
~~~

Hệ thống production có thể dùng ChatMemoryRepository JDBC để lưu bền vững. Cần tính đến chi phí đọc/ghi và khả năng nhiều instance cùng xử lý một conversation.

Một lời gọi có **conversation ID** và **budget profile** riêng:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
        .user("Hãy giải thích cách MessageChatMemoryAdvisor hoạt động.")
        .advisors(spec -> spec
                .param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId)
                .param(
                        PromptCharacterBudgetAdvisor.PROFILE_KEY,
                        PromptCharacterBudgetAdvisor.Profile.STRICT))
        .call()
        .content();
~~~

**authorizedConversationId** phải là giá trị do tầng nghiệp vụ ánh xạ sau khi kiểm tra quyền tenant/user/thread. **STRICT** trong ví dụ là lựa chọn của server, không phải một trường mà người dùng tùy ý chỉnh để vượt quota.

Cần nhớ: tham số trong **advisors(spec -> spec.param(...))** dùng cho Advisor, **khác** với biến template trong **user(spec -> spec.param(...))** hoặc tùy chọn model như max output tokens.

### Khi một ChatClient được dùng chung

Một ChatClient bean có thể phục vụ nhiều request đồng thời, nhưng Advisor không được đặt trường mutable kiểu:

~~~java
private String currentConversationId;
private long remainingTokens;
~~~

rồi cập nhật trên mỗi lời gọi. Khi hai user gửi request song song, trường này có thể bị ghi đè và làm áp dụng sai quota hoặc memory.

Hãy giữ **policy theo request** trong context bất biến và giữ hạn mức/usage dùng chung trong một **quota service có transaction/atomic update**. Nếu nhiều instance cùng phục vụ một tenant, một biến AtomicLong trong một JVM cũng không đủ làm nguồn kiểm soát quota toàn hệ thống.

## 6. Nâng từ kiểm tra ký tự sang kiểm soát token và tiền

Đối với giới hạn token thật, nên tách **quyết định chính sách** khỏi **cách ước lượng Prompt**. Có thể định nghĩa giao diện của ứng dụng:

~~~java
import org.springframework.ai.chat.prompt.Prompt;

public interface PromptTokenEstimator {

    // Ước lượng theo provider/model đang dùng,
    // tính cả Message, tool schema, media và retrieval cần thiết.
    long estimateInputTokens(Prompt prompt);
}
~~~

Một budget gate nâng cao có thể sử dụng:

~~~java
long estimatedInput = estimator.estimateInputTokens(
        request.prompt());

long reservedOutput = policy.reservedOutputTokens();

long total = Math.addExact(
        estimatedInput,
        reservedOutput
);

if (total > policy.contextWindowTokens()) {
    throw new PromptBudgetExceededException(
            "Không còn đủ ngân sách ngữ cảnh");
}
~~~

Đây là **đoạn minh họa thuật toán**, không phải API token counting có sẵn tự động hoạt động với mọi ChatModel. Các biến estimator và policy cần do ứng dụng định nghĩa, gắn với model/provider và có test. Nếu model/adapter cung cấp API token count chính xác, ưu tiên dùng nó; nếu chỉ có estimator, giữ safety margin và hiệu chỉnh từ usage thực tế.

### Ngân sách tổng hợp của một request

~~~mermaid
flowchart TD
    API["API: actor đã xác thực"] --> EARLY["Early quota/rate gate"]
    EARLY --> MEMORY["Memory Advisor nạp lịch sử"]
    MEMORY --> RAG["Retrieval Advisor lấy Document được phép"]
    RAG --> FINAL["Ước lượng Prompt đã tăng ngữ cảnh"]
    FINAL --> CHECK{"Trong token/tiền budget?"}
    CHECK -- "Không" --> POLICY["Rút gọn có kiểm soát hoặc từ chối"]
    CHECK -- "Có" --> MODEL["ChatModel call/stream"]
    MODEL --> USAGE["Đọc usage nếu có"]
    USAGE --> SETTLE["Đối soát quota, metric, cost"]
~~~

Nếu budget bị vượt, có thể **từ chối ngay**, **giảm số Document retrieval**, **chọn cửa sổ history ngắn hơn**, **tóm tắt có nguồn** hoặc **yêu cầu người dùng thu hẹp câu hỏi**. Không nên cắt bỏ nửa của một cặp ToolResponseMessage hay xóa SystemMessage quan trọng để đủ chỗ.

**Quota tiền khác budget Prompt:** token model, embedding, truy vấn Vector Store, tool bên ngoài, retry và cache có cách tính chi phí khác nhau. Một Advisor chặn Prompt quá lớn chưa tự thực hiện toàn bộ billing.

## 7. Các lựa chọn khi vượt ngân sách

Một giải pháp có trách nhiệm không nên xử lý mọi trường hợp bằng việc cắt String thô.

| Chiến lược | Lợi ích | Rủi ro và điều kiện |
| --- | --- | --- |
| Từ chối sớm | Không gọi model với Prompt vượt cap | UX cần giải thích rõ vì sao không xử lý |
| Giảm topK RAG | Ít Document hơn | Có thể bỏ sót bằng chứng quan trọng |
| Giảm độ dài chunk | Cắt bớt phần ít liên quan | Cắt mất phủ định/định nghĩa có thể đảo nghĩa |
| Lọc nội dung trùng | Giảm token không cần thiết | Cần giữ thông tin nguồn và ngữ cảnh |
| Chọn Message gần nhất | Phù hợp câu hỏi tiếp diễn ngắn | Mất dữ kiện cũ |
| Tóm tắt history/compaction | Có thể giữ ý chính trong ít token | Tóm tắt có thể sai và có chi phí riêng |
| Truy xuất ký ức ngữ nghĩa | Chỉ lấy dữ kiện gần nghĩa | Phải kiểm tra nguồn, quyền và tính hiện hành |
| Chuyển sang model có context lớn | Giữ nhiều ngữ cảnh hơn | Có thể tăng chi phí và khác chính sách dữ liệu |

Với **MessageWindowChatMemory**, giới hạn maxMessages là **số Message được giữ** và có thể có điều kiện giữ nguyên SystemMessage hoặc ranh giới lượt. Nó không đồng nghĩa giới hạn token. Không nên đổi maxMessages của một bean singleton ngay giữa request A và B để thay policy runtime.

Trong Spring AI 2.1, Session Memory tách event log bền vững khỏi active view, nên dễ áp dụng **EventFilter/compaction** để chọn lượng lịch sử hiện ra ở từng lời gọi mà không bắt buộc xóa lịch sử gốc.

## 8. “Chọn bộ nhớ theo yêu cầu” thực chất gồm ba quyết định

Cụm “chọn bộ nhớ” có thể chỉ ba vấn đề hoàn toàn khác nhau:

| Quyết định | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Chọn kho lưu** | Lưu/đọc ở đâu? | RAM, JDBC, Redis hoặc SessionRepository |
| **Chọn phạm vi** | Dữ liệu của conversation/tenant nào được dùng? | Thread A được cấp quyền của user X |
| **Chọn phần lịch sử đưa vào Prompt** | Đọc bao nhiêu Message, sự kiện hoặc tài liệu? | 5 lượt gần nhất, 10 lượt hoặc ký ức ngữ nghĩa liên quan |

Một chính sách “ngắn” có thể chỉ nghĩa là **đọc ít history**, không phải chuyển sang một database in-memory khác. Nếu cùng conversation chuyển từ JDBC sang RAM mà không có kế hoạch di chuyển, chatbot sẽ như “quên” dữ kiện, mặc dù dữ liệu JDBC vẫn tồn tại.

Vì thế, trước khi viết **MemoryRoutingAdvisor**, hãy xác định rõ đầu ra mong muốn:

- **View policy:** điều chỉnh số Message/event được đưa vào Prompt nhưng **không đổi nguồn dữ liệu**.
- **Storage policy:** chủ động chọn repository và thời hạn lưu, có yêu cầu migration khi đổi loại.
- **Retrieval policy:** có dùng Vector Store hay không, topK bao nhiêu và lọc nguồn nào.
- **Access policy:** điều gì người dùng được phép đọc, không phải lựa chọn dựa vào mức tương đồng.

### Hai loại policy theo nghiệp vụ

~~~text
SHORT:
  Đọc ít Message/event.
  Không cần lấy ký ức dài hạn nếu câu hỏi không phụ thuộc quá khứ.
  Dành ít token hơn cho lịch sử.

DEEP:
  Đọc nhiều Message/event hơn trong phạm vi được phép.
  Có thể truy xuất ký ức ngữ nghĩa và tài liệu có nguồn.
  Vẫn chịu token/cost budget và quyền truy cập.
~~~

Cả SHORT và DEEP có thể dùng **cùng repository bền vững**, chỉ khác **view** và retrieval policy. Đây thường là thiết kế hợp lý nếu người dùng muốn cùng một hội thoại khi chuyển chế độ.

**Không nên đồng nhất DEEP với “đọc toàn bộ dữ liệu”.** Chế độ này vẫn cần lọc theo conversation, tenant, quyền, tính hiện hành và ngân sách token.

## 9. Cách đơn giản, rõ trách nhiệm: service chọn ChatClient đã cấu hình sẵn

Trong kiến trúc Spring AI 1.x có ChatMemory API, một cách dễ hiểu là cấu hình **hai ChatClient bất biến** với chính sách memory riêng, sau đó để service chọn dựa trên cấu hình đã được xác thực.

~~~mermaid
flowchart TD
    REQ["HTTP request: actor + thread + câu hỏi"] --> AUTH["Kiểm tra tenant/user/thread"]
    AUTH --> POLICY["Memory policy của thread hoặc actor"]
    POLICY --> CHOOSE{"Profile?"}
    CHOOSE -- "SHORT" --> CLIENT1["ChatClient short"]
    CHOOSE -- "DURABLE" --> CLIENT2["ChatClient durable"]
    CLIENT1 --> MEM1["MessageWindowChatMemory nhỏ"]
    CLIENT2 --> MEM2["MessageWindowChatMemory bền vững"]
    MEM1 --> REPO1[("Repository A")]
    MEM2 --> REPO2[("Repository B")]
    CLIENT1 --> MODEL["ChatModel"]
    CLIENT2 --> MODEL
~~~

**Quan trọng:** sơ đồ cho thấy hai kho khác nhau, nên lịch sử **không được mặc định dùng chung**. Đây là lựa chọn **storage policy**, không phải cách tối ưu để đổi cửa sổ ngữ cảnh của một thread đang hoạt động ở mỗi lượt.

### Cấu hình minh họa hai profile lưu trữ

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

public final class MemoryProfileClients {

    public enum StorageProfile {
        EPHEMERAL, DURABLE
    }

    public static Map<StorageProfile, ChatClient> create(
            ChatModel model,
            ChatMemoryRepository durableRepository) {

        ChatMemory ephemeral = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(8)
                .build();

        ChatMemory durable = MessageWindowChatMemory.builder()
                .chatMemoryRepository(durableRepository)
                .maxMessages(24)
                .build();

        ChatClient ephemeralClient = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                ephemeral).build(),
                        new PromptCharacterBudgetAdvisor()
                )
                .build();

        ChatClient durableClient = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                durable).build(),
                        new PromptCharacterBudgetAdvisor()
                )
                .build();

        return Map.of(
                StorageProfile.EPHEMERAL, ephemeralClient,
                StorageProfile.DURABLE, durableClient
        );
    }

    private MemoryProfileClients() {}
}
~~~

Ở đây **durableRepository** được cấp từ cấu hình ứng dụng (ví dụ JDBC), không được tạo bằng cách dùng cùng một in-memory repository rồi gọi là durable. Ví dụ tạo hai Memory khác nhau có tính chất **lưu trữ khác nhau** và hai cửa sổ khác nhau.

**Hạn chế:** mỗi profile có một vùng dữ liệu. Nếu cùng thread chuyển EPHEMERAL sang DURABLE, lịch sử không tự chuyển. Cần tạo thread mới có thông báo rõ, hoặc triển khai migration có transaction, kiểm tra quyền và kiểm tra tính toàn vẹn. Dùng profile nhằm thay đổi số Message được đọc trong **cùng một hội thoại** thì nên chọn cách khác.

### Service kiểm tra quyền và chọn theo trạng thái server

~~~java
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public final class ProfiledChatService {

    public record Actor(UUID tenantId, UUID userId) {}

    public record AuthorizedThread(
            String memoryKey,
            MemoryProfileClients.StorageProfile storageProfile) {}

    public interface ThreadPolicyDirectory {

        // Kiểm tra quyền rồi trả memoryKey + profile đáng tin cậy.
        AuthorizedThread requireWritableThread(
                Actor actor, UUID threadId);
    }

    private final Map<MemoryProfileClients.StorageProfile, ChatClient>
            clients;
    private final ThreadPolicyDirectory directory;

    public ProfiledChatService(
            Map<MemoryProfileClients.StorageProfile, ChatClient> clients,
            ThreadPolicyDirectory directory) {
        this.clients = Map.copyOf(clients);
        this.directory = directory;
    }

    public String ask(
            Actor actor, UUID threadId, String question) {

        AuthorizedThread thread =
                directory.requireWritableThread(actor, threadId);

        ChatClient client = clients.get(thread.storageProfile());

        if (client == null) {
            throw new IllegalStateException(
                    "Profile bộ nhớ không được hỗ trợ");
        }

        return client.prompt()
                .user(question)
                .advisors(spec -> spec
                        .param(
                                ChatMemory.CONVERSATION_ID,
                                thread.memoryKey())
                        .param(
                                PromptCharacterBudgetAdvisor.PROFILE_KEY,
                                PromptCharacterBudgetAdvisor.Profile.STRICT))
                .call()
                .content();
    }
}
~~~

**Actor** phải lấy từ phiên xác thực của server. ThreadPolicyDirectory là hợp đồng nghiệp vụ do ứng dụng tự triển khai; nó cần kiểm tra tenant, thành viên thread, quyền ghi và profile của chính thread. Đoạn service trên không được nhận memoryKey hoặc storageProfile chưa kiểm tra trực tiếp từ client rồi mặc định tin chúng.

Bản thân việc **chọn giữa hai ChatClient** diễn ra ở service, không phải một Advisor tự thay đổi repository trong lúc chạy. Đây là chủ đích: các Memory Advisor vẫn chịu trách nhiệm đọc/ghi đúng repository; service không gọi thêm ChatMemory.add và không sinh trạng thái mutable dùng chung.

### Vì sao không tạo ChatClient hoặc ChatMemory mới cho từng request?

Tạo một repository in-memory mới ở mỗi request sẽ làm mất ngữ cảnh. Tạo ChatClient và Memory Advisor có cấu hình lưu trữ động liên tục cũng làm khó quản lý kết nối, cache, observability và dependency. Hãy tạo những cấu hình bất biến ở startup hoặc trong factory có vòng đời rõ ràng, sau đó chọn bằng định danh thread đã được xác thực.

## 10. Cách ưu tiên cho cùng một hội thoại: đổi view, không đổi kho

Nếu mục tiêu thực sự là **đọc ít hoặc nhiều lịch sử của cùng thread**, tốt hơn nên giữ **một nguồn memory** và chọn **view** của nó theo request.

### Vì sao không sửa maxMessages trên một bean đang dùng chung?

Với **MessageWindowChatMemory** trong ChatMemory API, maxMessages là một phần của chính sách memory đã xây. Việc tạo hai MessageWindowChatMemory với maxMessages khác nhau nhưng cùng **một ChatMemoryRepository** cũng không mặc nhiên tạo hai read-only view:

- Một memory có cửa sổ ngắn có thể **thực sự loại Message cũ khỏi repository**.
- Memory thứ hai với cửa sổ dài sẽ không đọc lại dữ liệu đã bị loại.
- Hai policy đồng thời ghi vào cùng conversation ID có thể dẫn tới kết quả khó dự đoán.
- Đây không phải cách tương đương “đọc 5 Message thay vì đọc 20” trên một transcript bền vững đầy đủ.

Vì vậy, nếu dùng ChatMemory 1.x mà muốn **điều chỉnh số Message theo request** nhưng vẫn giữ dữ liệu đầy đủ, cần một kho transcript riêng và một **view builder/read policy** thiết kế độc lập, hoặc chuyển sang Session Memory có cơ chế event log/view.

### Spring AI 2.1: EventFilter theo request

Trong Spring AI **2.1**, Session Memory phân biệt:

- **SessionRepository/event log:** dữ liệu của session đã được ghi.
- **Active view:** các event hiện đang được đưa vào Prompt.
- **EventFilter:** lựa chọn sự kiện sẽ được nạp vào view cho từng lần gọi.
- **MessageFilter:** lựa chọn loại Message sẽ được lưu trong log; **không phải** giới hạn đọc.

Ví dụ dùng **SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY** để thay cửa sổ đọc ở từng request:

~~~java
// Spring AI 2.1; các import cần lấy từ version project.
// chatClient đã được gắn SessionAdvisors cho cùng SessionService.

int historyLimit = 5; // Do policy server quyết định, không tin client.

String answer = chatClient.prompt()
        .user("Tóm tắt quyết định gần nhất.")
        .advisors(a -> a
                .param(
                        SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY,
                        authorizedSessionId)
                .param(
                        SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY,
                        EventFilter.lastN(historyLimit)))
        .call()
        .content();
~~~

Đây là API được tài liệu Spring AI 2.1 mô tả, **không phải phương thức có sẵn của MessageWindowChatMemory 1.x**. Cần có SessionService/SessionAdvisors đúng phiên bản. Một window theo event log có thể được mở rộng tới **ranh giới turn hợp lệ**, để không trả ToolResponseMessage mồ côi hoặc nửa lượt đã bị cắt.

**EventFilter điều khiển việc đọc, không tự xóa những event đã lưu**. Nếu application muốn giảm thời gian lưu bền vững, cần chính sách retention/delete riêng.

### Có cần custom Advisor để chọn view không?

Nếu chỉ cần chọn **EventFilter.lastN(5)** hay **lastN(20)** theo request, tốt hơn dùng tham số runtime của built-in SessionMemoryAdvisor. Custom Advisor vẫn hữu ích để **quyết định và xác minh** giá trị historyLimit, nhưng không nên sao chép lại toàn bộ logic Session Memory.

Một thiết kế có thể gồm:

~~~text
Authenticated request
  -> PolicyService xác định historyLimit theo actor/thread/intent
  -> Advisor param(EventFilter.lastN(historyLimit))
  -> SessionMemoryAdvisor áp dụng view theo request
  -> Budget Advisor quan sát/giới hạn thêm
  -> ChatModel
~~~

Nếu cần tạo Advisor riêng để đọc một kho memory tùy chỉnh, phải đảm nhận cả việc ghép role, thứ tự, ghi Message, xử lý lỗi, streaming, tool-call integrity và clear. Không được coi **đặt một khóa tùy chỉnh trong request.context** là đủ để các Memory Advisor mặc định tự chuyển kho.

## 11. Chọn bộ nhớ ngữ nghĩa với Vector Store theo loại câu hỏi

Không phải câu hỏi nào cũng cần Vector Store. Ví dụ:

~~~text
User: "Tính 2 + 2"
  -> Không cần đọc ký ức cá nhân hay tài liệu dự án.

User: "Hãy tiếp tục ví dụ Java tôi vừa yêu cầu."
  -> Lịch sử ngắn hạn cùng conversation có thể đủ.

User: "Chúng ta quyết định chính sách lưu dữ liệu tháng trước thế nào?"
  -> Có thể cần truy xuất quyết định cũ từ transcript/Vector Store.

User: "Trạng thái đơn hàng hiện tại là gì?"
  -> Cần hệ thống nghiệp vụ có thẩm quyền hơn là memory cũ.
~~~

Một **RetrievalPolicy** có thể chọn:

| Loại câu hỏi | Nguồn ưu tiên | Policy |
| --- | --- | --- |
| Kiến thức chung | Prompt hiện tại và hệ thống | RAG tắt nếu không cần |
| Theo mạch gần đây | ChatMemory hoặc Session view của cùng thread | Cửa sổ nhỏ, ưu tiên lượt mới |
| Hồi tưởng dài hạn | Vector Store hoặc kho transcript đã được phép | topK nhỏ vừa đủ, nguồn và thời điểm |
| So sánh nhiều quyết định | Transcript có thứ tự và RAG theo nguồn | Có thể lấy nhiều ứng viên, rerank |
| Dữ liệu thay đổi nhanh | API/system of record | Không tin memory cũ làm nguồn cuối |
| Yêu cầu nhạy cảm | Nguồn có quyền và xác nhận | Không fallback sang tenant/user khác |

Một Advisor chính sách có thể quyết định **có gọi retrieval hay không**, hoặc cung cấp tham số cho Retrieval Advisor phù hợp. Nhưng phải phân biệt:

- **Câu hỏi ngắn/mơ hồ** có thể cần viết lại dựa trên lịch sử trước khi retrieval.
- **topK** là số Document ứng viên, không phải số token.
- **Similarity threshold** không phải xác suất chính xác.
- **Filter metadata** phải thực sự được Vector Store/backend áp dụng.
- **Quyền truy cập** được xác minh ở tầng nghiệp vụ và truy vấn; mô hình không được tự quyết định dữ liệu nào hợp lệ.

### Không cho policy tự tăng quyền khi “không có hit”

Nếu User A tìm không thấy tài liệu trong tenant A, **không được tự động tìm trong tenant B** để “đủ ngữ cảnh”. Một request bị thiếu dữ kiện phải được phép trả lời thiếu bằng chứng hoặc hỏi làm rõ.

Bộ nhớ ngữ nghĩa giúp tìm dữ kiện xa hơn, **không tạo ngoại lệ cho ACL**.

## 12. Thiết kế Advisor chính sách có thể kiểm thử

Một custom Advisor tốt nên có ít trách nhiệm rõ ràng:

~~~mermaid
flowchart TD
    IN["ChatClientRequest + context"] --> READ["Đọc profile do server đặt"]
    READ --> VALID{"Profile hợp lệ?"}
    VALID -- "Không" --> FAIL["Reject, không gọi next"]
    VALID -- "Có" --> CHECK["Tính ngân sách trên dữ liệu thấy được"]
    CHECK --> ENOUGH{"Trong giới hạn?"}
    ENOUGH -- "Không" --> LIMIT["Reject hoặc yêu cầu giảm ngữ cảnh"]
    ENOUGH -- "Có" --> NEXT["chain.nextCall hoặc nextStream"]
    NEXT --> OBS["Ghi metric an toàn / theo dõi usage"]
~~~

Các nguyên tắc thiết kế:

1. **Một trách nhiệm:** Budget Advisor làm budget; AccessPolicyService làm quyền; Memory Advisor làm memory. Nếu phải phối hợp, dùng policy service có hợp đồng rõ.
2. **Tham số theo request:** dùng context hoặc các tham số Advisor, không lưu state user hiện tại trên singleton.
3. **Không tin param từ client:** service phải kiểm tra trước khi đặt budget/profile.
4. **Fail closed:** khi profile không hợp lệ hoặc không xác minh được quyền, từ chối thay vì bật mode không giới hạn.
5. **Không che giấu lỗi backend thành không có memory:** phân biệt permission denied, no-match và retrieval failure.
6. **Có cả call và stream:** nếu chỉ làm CallAdvisor thì đường stream có thể **không thực thi cùng chính sách**.
7. **Lập ngân sách đủ nguồn:** tránh cam kết số token khi chỉ đếm ký tự.
8. **Có metric nhưng tránh log nội dung:** số lượng Message, token ước lượng, lý do chặn, độ trễ và usage phù hợp.

### Tại sao không tự thay đổi context trực tiếp?

Trong Spring AI, context của ChatClientRequest là dữ liệu truyền giữa Advisor. Tùy version, context có thể được tạo bất biến. Nếu muốn thay đổi Prompt hoặc context, nên dùng **request.mutate()** và các API builder tương ứng, thay vì ép kiểu để sửa một Map chia sẻ.

Ví dụ khái niệm:

~~~java
// Khi phiên bản dùng ChatClientRequest.Builder:
ChatClientRequest changed = request.mutate()
        .context("app.policy.checked", Boolean.TRUE)
        .build();

return chain.nextCall(changed);
~~~

Đoạn này **chỉ gắn cờ ngữ cảnh nội bộ**. Cờ không có giá trị bảo mật nếu một Advisor khác hoặc client có thể giả mạo nó; nơi đọc cờ phải tin đúng tầng tạo giá trị và không bỏ qua kiểm tra quyền thực.

**Không nên tạo prompt từ raw text rồi tự nhúng lịch sử toàn bộ khi một Memory Advisor khác đã thêm lịch sử**, vì có thể tạo Message trùng và tăng token.

## 13. StreamAdvisor không phải chỉ là CallAdvisor được gọi nhiều lần

Trong đường streaming, ChatModel có thể phát nhiều ChatClientResponse theo thời gian. **StreamAdvisor** nhận một Flux và phải duy trì đúng hợp đồng reactive.

Mã mẫu ở phần 4 đặt **check(request)** bên trong **Flux.defer**, nghĩa là:

~~~text
subscribe
  -> validate profile
  -> measure visible prompt
  -> if pass: subscribe chain.nextStream
  -> if fail: emit onError, không gọi model
~~~

Một số lỗi dễ mắc:

- Gọi **subscribe()** trong Advisor để tự xử lý luồng, rồi trả cùng Flux ra ngoài. Có thể tạo hai request mô hình.
- Dùng **block()** trên event loop hoặc thực hiện JDBC đồng bộ trong callback không có scheduler phù hợp.
- Lưu một StringBuilder chung trên singleton Advisor khiến delta của các request khác nhau bị trộn.
- Gọi **nextStream** trước khi kiểm tra rồi mới ném lỗi, khiến lời gọi mô hình có thể đã bắt đầu tiêu tiền.
- Coi **onComplete** là bảo đảm đã commit memory; điều đó phụ thuộc vị trí Advisor và repository.
- Bắt lỗi rồi trả phản hồi giả “thành công”, khiến quota và trạng thái memory không nhất quán.

Nếu chính sách chỉ **kiểm tra trước request**, không cần tổng hợp mọi chunk. Nếu muốn đo token/chi phí sau stream, cần API usage phù hợp và thiết kế lúc nào usage được gửi, nhất là khi cancel hoặc timeout.

### Budget cancellation và retry

Một request streaming có thể bị hủy sau khi tiêu thụ một phần token. Quota service phải xác định có giữ lại ước lượng, đối soát usage khi có, hay áp dụng chính sách chi phí thất bại. Không mặc định lỗi hoặc hủy đồng nghĩa **không mất chi phí**.

Khi ứng dụng retry sau timeout, cùng một lượt có thể tạo thêm token và đôi khi ghi Message lần thứ hai. Cần requestId/turnId và chính sách idempotency độc lập với việc chặn Prompt.

## 14. Quota tenant và người dùng trong môi trường nhiều instance

Giới hạn kích thước Prompt là một phần nhỏ của **ngân sách vận hành**. Với nhiều tenant, thường cần quota:

~~~text
Tenant Alpha:
  maxRequestsPerMinute = 100
  maxEstimatedTokensPerDay = 1_000_000

User Lan:
  maxConcurrentRequests = 2
  maxContextTokensPerRequest = 10_000

Thread T:
  memoryProfile = SHORT
  retrievalTopK = 3
~~~

Các con số ở đây là **ví dụ nghiệp vụ**, không phải mặc định Spring AI.

Nếu mỗi instance dùng một AtomicLong để ghi usage, hai instance có thể cùng cho phép vượt hạn mức. Hệ thống sản xuất cần một quota service có lưu trữ **atomic**, transaction hoặc hệ thống rate limit phân tán.

### Chu trình reserve/settle

~~~mermaid
sequenceDiagram
    autonumber
    participant API as API
    participant QUOTA as QuotaService
    participant MEM as Memory/Retrieval
    participant LLM as ChatModel

    API->>QUOTA: Reserve theo actor/model/requestId
    alt Quota không đủ
        QUOTA-->>API: Reject
    else Quota còn
        QUOTA-->>API: ReservationId
        API->>MEM: Nạp ngữ cảnh được phép
        MEM-->>API: Prompt đã chọn
        API->>LLM: call/stream
        LLM-->>API: Kết quả và usage nếu có
        API->>QUOTA: Settle theo usage thực tế
    end
~~~

Reservation phải có **requestId ổn định** để retry hoặc concurrent request không đặt chỗ hai lần ngoài ý muốn. Với quá trình sinh thất bại, phải có chính sách settle/expire thích hợp; không giải phóng toàn bộ quota nếu đã có chi phí thực tế.

**Advisor không tự thay thế billing ledger.** Có thể dùng Advisor để đo và yêu cầu reserve, nhưng nguyên tắc đồng bộ và độ bền nằm ở QuotaService/DB.

## 15. Cửa sổ ChatMemory và bộ nhớ ngữ nghĩa có giới hạn khác nhau

Để kết hợp policy memory với budget, cần hiểu rõ từng tầng:

| Thành phần | Giới hạn tự nhiên | Không tự giải quyết |
| --- | --- | --- |
| MessageWindowChatMemory | Số Message được giữ trong cửa sổ | Ngân sách token chính xác và lưu đầy đủ transcript |
| ChatMemoryRepository | Nơi đọc/ghi Message theo conversation ID | Phân quyền tenant và quota |
| SessionMemoryAdvisor | EventFilter trên active view | Giới hạn chi phí từ tool/RAG nằm ngoài view |
| VectorStoreChatMemoryAdvisor | Tìm ký ức tương đồng qua Vector Store | Chất lượng, freshness và quyền tài liệu nếu chưa thiết kế |
| QuestionAnswerAdvisor/RAG | Thêm tài liệu liên quan vào Prompt | Chi phí của memory, tool schema và output |
| Custom Budget Advisor | Chặn/điều phối theo policy nhìn thấy được | Nguồn dữ liệu thêm sau gate và token thực nếu không có estimator |

Ví dụ muốn giảm Prompt khi hỏi tiếp về ChatMemory, ta có thể giữ **5 Message gần nhất**; nhưng nếu hệ thống dùng RAG với topK = 10 và mỗi Document dài, tổng Prompt vẫn có thể quá lớn.

Ngược lại, một memory window có maxMessages = 20 nhưng 20 Message chỉ vài từ có thể rẻ hơn 3 Message chứa tài liệu dài. Do đó **maxMessages và topK không phải đơn vị tiền hoặc token**.

### Không trộn dữ kiện đã lỗi thời vào Prompt chỉ để đủ ngữ cảnh

Một ký ức từ Vector Store có thể nói người dùng thích Java, nhưng Message mới trong thread xác nhận họ chuyển sang Kotlin. Nếu Advisor chọn thêm cả hai nguồn mà không xử lý thứ tự/thời điểm, model có thể trả lời sai.

Cần lưu **source, updatedAt, phiên bản, trạng thái xác nhận** cho ký ức ngữ nghĩa, và ưu tiên dữ kiện hiện hành, đáng tin, đúng phạm vi.

## 16. Trách nhiệm với tool call và Message có cấu trúc

Một số lượt ChatClient có tool call hoặc ToolResponseMessage. **Không được cắt Message tùy tiện** để giảm token mà làm vỡ chuỗi:

~~~text
UserMessage("Đơn hàng 42?")
AssistantMessage(toolCall id=call-7)
ToolResponseMessage(id=call-7, status=IN_TRANSIT)
AssistantMessage("Đơn hàng đang vận chuyển")
~~~

Nếu bỏ AssistantMessage có tool call nhưng giữ ToolResponseMessage, một số provider không chấp nhận Prompt vì tool result không có lời gọi tương ứng. Nếu giữ tool call mà bỏ response, Prompt cũng có thể thiếu dữ liệu cần thiết.

Vì vậy custom Advisor **không nên xóa Message theo thứ tự từ đầu danh sách một cách mù quáng**. Khi muốn giảm lịch sử, ưu tiên:

- Giới hạn ở **ranh giới turn** (một UserMessage và những Message tiếp theo thuộc lượt đó).
- Không tách các cặp tool call–response.
- Tóm tắt hoặc compact toàn lượt theo cơ chế phù hợp.
- Dùng **Session Memory** trong phiên bản 2.1 để tách log và view, đồng thời giữ tính toàn vẹn của các Message có cấu trúc.

Trong Spring AI 2.x, **ToolCallingAdvisor** có thể xử lý nhiều vòng gọi tool trong một ChatClient call. Budget gate trước tool loop chỉ thấy ngữ cảnh **trước những tool result tương lai**; cần giới hạn **số vòng gọi, kích thước tool output và token** ở từng vòng phù hợp.

## 17. Quyền riêng tư và phân quyền khi chọn memory

Một memory profile tùy biến không được trở thành lối tắt vượt quyền.

Ví dụ nguy hiểm:

~~~text
Request của user-A:
  conversationId = "tenant-B:thread-secret"
  memoryProfile = "DEEP"
  retrievalTopK = 50
~~~

Nếu Advisor chỉ tin các tham số này rồi đọc dữ liệu, có thể rò rỉ hội thoại của tenant B. Cần xác định dữ liệu được phép từ **actor đã xác thực** và **bảng quyền thread**, không phải từ tên profile hoặc request body chưa được kiểm chứng.

Quy tắc:

1. Xác thực tenant và user.
2. Kiểm tra user có quyền với thread/memoryKey.
3. Lấy policy/profile từ một bản ghi đáng tin cậy hoặc kiểm tra từng yêu cầu thay đổi.
4. Lọc Vector Store theo tenant, scope, user/thread và ACL dữ liệu nguồn.
5. Không đưa bí mật hoặc dữ liệu không được phép vào Prompt, log, trace.
6. Không tự mở rộng tìm kiếm sang tenant khác khi không có hit.
7. Kiểm tra lại quyền hoặc phiên bản khi stream dài, nhất là nếu user bị thu hồi quyền giữa lúc xử lý.

**Context param chỉ chuyển dữ liệu runtime tới Advisor; nó không tạo ACL.**

### Khi cần xóa bộ nhớ

ChatMemory.clear(conversationId) quản lý dữ liệu trong ChatMemory tương ứng, không tự xóa transcript, Session Memory, Vector Store hoặc backup. Tương tự, chuyển từ memory profile DURABLE sang EPHEMERAL **không tự xóa lịch sử đã lưu lâu dài**.

Nếu sản phẩm có chức năng “Quên dữ liệu”, cần định nghĩa phạm vi xóa và xử lý **request cũ đang chạy** có thể ghi lại lịch sử sau thao tác clear. Có thể dùng epoch/version và transaction/điều phối theo conversation.

## 18. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| Budget Advisor báo pass nhưng model trả context length exceeded | Gate chỉ đếm ký tự hoặc chạy trước RAG/tool | Kiểm tra Prompt cuối, tokenizer/model và thứ tự Advisor |
| Một request dùng policy của user khác | Advisor/service giữ profile trong field mutable | Dùng context theo request, service stateless |
| Trợ lý quên khi đổi memory profile | Hai ChatClient trỏ vào hai repository khác nhau | Xác định storage policy và migration |
| maxMessages thay đổi nhưng không đọc được dữ liệu cũ | Cửa sổ đã loại Message khỏi repository | Không coi cửa sổ lưu trữ là view read-only |
| Request stream vượt budget dù call bị chặn | Chỉ viết CallAdvisor mà không có StreamAdvisor | Implement và test cả hai |
| Tài liệu RAG vẫn quá dài | RAG chạy sau budget check hoặc topK quá lớn | Điều chỉnh chain và giới hạn retrieval |
| Người dùng tự chọn profile rất lớn | Tin input client | Validate/quyết định bằng policy server |
| Quota vượt khi chạy nhiều instance | Counter trên bộ nhớ tiến trình | QuotaService atomic và reserve/settle |
| Rate limit pass nhưng tốn tiền quá nhiều | Chỉ giới hạn số request | Tính cả output, tool, embedding, retry |
| ChatMemory bị trộn tenant | Trùng conversation ID hoặc thiếu ACL | Kiểm tra mapping và quyền trước get/add/clear |
| Khối tool response bị cắt | Tối ưu Prompt theo Message rời rạc | Compact theo turn, bảo toàn tool-call pair |
| Vector Store lấy dữ kiện cũ | Thiếu version/freshness | Lọc nguồn và cập nhật dữ kiện |
| Gọi memory.add hai lần | Advisor và service cùng lưu | Định rõ một nơi sở hữu việc ghi |
| Lỗi quota bị trả về thành response mô hình | Bắt exception và tự tạo câu trả lời không phù hợp | Xử lý trạng thái lỗi riêng, không ghi memory sai |

## 19. Kiểm thử Custom Advisor độc lập bằng JUnit và Mockito

Để xác nhận Budget Advisor **thực sự chặn** trước khi gọi ChatModel, cần test trực tiếp **CallAdvisorChain.nextCall** và **StreamAdvisorChain.nextStream**, không chỉ hỏi LLM “Có nhớ không?” hoặc xem ngoại lệ ở frontend.

### 19.1. Test request hợp lệ được đi tiếp

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.*;

class PromptCharacterBudgetAdvisorTest {

    private final PromptCharacterBudgetAdvisor advisor =
            new PromptCharacterBudgetAdvisor();

    private ChatClientRequest request(
            String text,
            PromptCharacterBudgetAdvisor.Profile profile) {

        return new ChatClientRequest(
                new Prompt(List.of(new UserMessage(text))),
                Map.of(
                        PromptCharacterBudgetAdvisor.PROFILE_KEY,
                        profile
                )
        );
    }

    @Test
    void passesWithinBudgetToNextAdvisor() {
        ChatClientRequest req = request(
                "Xin chào",
                PromptCharacterBudgetAdvisor.Profile.STRICT
        );

        CallAdvisorChain chain = mock(CallAdvisorChain.class);
        ChatClientResponse expected = mock(ChatClientResponse.class);

        when(chain.nextCall(req)).thenReturn(expected);

        ChatClientResponse actual = advisor.adviseCall(req, chain);

        assertSame(expected, actual);
        verify(chain, times(1)).nextCall(req);
        verifyNoMoreInteractions(chain);
    }

    @Test
    void blocksOversizedRequestWithoutCallingNextAdvisor() {
        ChatClientRequest req = request(
                "x".repeat(4001),
                PromptCharacterBudgetAdvisor.Profile.STRICT
        );
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        org.junit.jupiter.api.Assertions.assertThrows(
                PromptCharacterBudgetAdvisor
                        .PromptSizeExceededException.class,
                () -> advisor.adviseCall(req, chain)
        );

        verifyNoInteractions(chain);
    }
}
~~~

Test thứ nhất chứng minh một request **đạt điều kiện** được chuyển nguyên vẹn cho Advisor kế tiếp đúng một lần. Test thứ hai chứng minh request vượt ngưỡng ký tự **không gọi nextCall**.

**Lưu ý:** test trên xây một Prompt chỉ có UserMessage và dùng số ký tự, chưa chứng minh tính chính xác của tokenizer, vị trí trong chuỗi Memory/RAG Advisor hay khả năng trả lỗi HTTP. Các bước này cần kiểm thử tích hợp.

### 19.2. Test streaming bị chặn trước khi bắt đầu upstream

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.test.StepVerifier;

import static org.mockito.Mockito.*;

class StreamBudgetAdvisorTest {

    @Test
    void rejectsOverBudgetOnSubscription() {
        PromptCharacterBudgetAdvisor advisor =
                new PromptCharacterBudgetAdvisor();

        ChatClientRequest req = new ChatClientRequest(
                new Prompt(List.of(
                        new UserMessage("x".repeat(12001))
                )),
                Map.of(
                        PromptCharacterBudgetAdvisor.PROFILE_KEY,
                        PromptCharacterBudgetAdvisor.Profile.STANDARD
                )
        );

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);

        StepVerifier.create(advisor.adviseStream(req, chain))
                .expectError(
                        PromptCharacterBudgetAdvisor
                                .PromptSizeExceededException.class)
                .verify();

        verifyNoInteractions(chain);
    }
}
~~~

Khi Flux được subscribe, **check(request)** ném lỗi; vì chưa gọi nextStream nên không có request mô hình nào được khởi động qua chain này.

Một test bổ sung nên dùng một StreamAdvisorChain stub trả vài ChatClientResponse và xác minh **không có buffer dùng chung**, response được phát đúng thứ tự, đồng thời không có subscribe phụ gây nhân đôi lời gọi.

### 19.3. Test profile hợp lệ, thiếu hoặc sai kiểu

| Đầu vào context | Kết quả theo Advisor minh họa |
| --- | --- |
| Không có PROFILE_KEY | Chọn STRICT |
| PROFILE_KEY = STRICT | Giới hạn 4.000 ký tự |
| PROFILE_KEY = STANDARD | Giới hạn 12.000 ký tự |
| PROFILE_KEY = "STANDARD" dạng String | Từ chối vì code yêu cầu enum, không tự ép kiểu |
| PROFILE_KEY = số nguyên hoặc Map | Từ chối |
| User thiếu quyền nâng cấp | Tầng service phải chọn STRICT hoặc từ chối trước khi gọi ChatClient |

Không nên cho phép profile được chọn qua tên String bất kỳ mà không có cơ chế chuyển đổi, validate và phân quyền phù hợp.

## 20. Kiểm thử tích hợp với Memory Advisor và ChatModel stub

Unit test custom Advisor **không chứng minh Prompt cuối đã được đo đúng**. Cần tạo một ChatModel stub có thể thu danh sách Message thực sự được gửi, rồi thiết lập các tình huống:

1. Đăng ký **MessageChatMemoryAdvisor** và **PromptCharacterBudgetAdvisor** với order xác định.
2. Tạo hai conversation ID được cấp quyền khác nhau A và B.
3. Lưu lịch sử ngắn vào A, lịch sử dài vào B.
4. Gửi một câu hỏi rất ngắn ở cả hai thread.
5. Với A, xác nhận model được gọi khi Prompt còn trong ngưỡng.
6. Với B, xác nhận gate chặn **nếu lịch sử đã được thêm trước gate và vượt ngưỡng**.
7. Đổi order của Budget Advisor trong test để chứng minh kiểm tra quá sớm có thể bỏ sót lịch sử.
8. Bật Retrieval Advisor và kiểm tra liệu tài liệu RAG có được tính trong giới hạn hay không.
9. Xác minh không có Message từ A lọt vào Prompt của B.
10. Khi gọi stream(), xác minh đường chặn và đường pass tương đương về policy.

**Quan trọng:** không giả lập kết quả RAG bằng cách đưa dữ liệu tenant B vào Prompt rồi sau đó mới kiểm tra quyền. Dữ liệu **không được phép** không được truy xuất hoặc cung cấp cho mô hình ngay từ đầu.

### Ma trận kiểm thử hệ thống

| Tình huống | Kết quả yêu cầu |
| --- | --- |
| Prompt chỉ có UserMessage | Có thể pass khi đủ ngân sách |
| Lịch sử ChatMemory làm Prompt lớn | Budget sau memory nhận diện được nội dung đã thêm |
| RAG chạy sau Budget Advisor | Test phát hiện gate không còn là giới hạn toàn diện |
| Tool result lớn | Cần giới hạn kích thước output tại tool và từng vòng |
| Stream bị chặn | nextStream/ChatModel không được gọi |
| Stream bị hủy | Quota/usage có chính sách riêng; không mặc định miễn phí |
| Hai request song song | Không trộn profile hoặc conversation ID |
| Hai instance cùng tenant | Quota không vượt vì cập nhật không atomic |
| Chuyển EPHEMERAL → DURABLE | Không giả định history tự được di chuyển |
| Session Memory EventFilter.lastN | View thay đổi, event log vẫn được giữ theo chính sách |
| Clear khi request cũ còn chạy | Request thế hệ cũ không ghi dữ liệu trái mong đợi |
| User chọn profile trái quyền | Bị từ chối hoặc giới hạn về profile được phép |
| Document RAG sai tenant | Bị chặn bởi ACL/filter, không đi vào Prompt |
| Token estimator thiếu tool schema | Integration test phát hiện usage cao hơn dự báo |
| Model trả content-filter/truncated | Không ghi nhận hoàn tất hoặc chi phí như một reply bình thường nếu chính sách khác |

### Dữ liệu test nên có những gì?

Hãy dùng các Message giả không chứa thông tin cá nhân:

~~~text
Tenant Alpha / Thread A:
  User: "Tôi thích Java."
  Assistant: "Đã rõ."

Tenant Alpha / Thread B:
  User: "Tôi thích Kotlin."
  Assistant: "Đã rõ."

Tenant Beta / Thread C:
  User: "Tôi cần hướng dẫn Spring AI."
  Assistant: "Đã rõ."
~~~

Một lượt của A có thể cần history của A, nhưng **không được** nhìn thấy history của B hoặc C chỉ vì budget profile là DEEP. Độ sâu memory và quyền truy cập là hai chính sách độc lập.

## 21. Trường hợp cần một Advisor “chọn bộ nhớ” thực sự

Đôi khi hệ thống bắt buộc phải có **một CallAdvisor tùy chỉnh** trực tiếp lựa chọn nguồn và đưa dữ liệu vào Prompt, ví dụ một agent dùng nhiều kho memory nghiệp vụ. Nếu vậy, công việc không dừng ở lựa chọn Map chứa tên kho.

Một MemoryRoutingAdvisor hoàn chỉnh phải xác định:

1. Conversation ID và tenant/user của request đã được xác thực.
2. Kho nào được phép truy xuất trong profile này.
3. Trình tự và role của các Message được đọc từ kho.
4. SystemMessage nào cần giữ độc lập với dữ liệu lịch sử.
5. Cách ghép Message để không đưa lịch sử của request hiện tại vào hai lần.
6. Có hay không một Memory Advisor khác đang tự nạp hoặc ghi những Message ấy.
7. Khi call thành công, Message nào được ghi lại; khi lỗi/hủy thì trạng thái ra sao.
8. Với streaming, lúc nào có AssistantMessage hoàn chỉnh và bao giờ commit.
9. Khi tool call, cách giữ cặp tool-call/tool-response hợp lệ.
10. Khi user clear hoặc bị thu hồi quyền, cơ chế chặn request cũ ghi lại dữ liệu.

### Pseudocode kiến trúc cho một MemoryRoutingAdvisor

~~~text
adviseCall(request, chain):
  actor = trustedActorFromServerContext(request)
  thread = authorizeAndResolveThread(actor, request)
  policy = policyService.resolve(actor, thread)

  repository = memoryRouter.chooseAllowedRepository(policy, thread)
  history = repository.readAuthorizedHistory(thread.memoryKey)

  filteredHistory = memoryView.selectByTurnAndTokenBudget(history)
  forwardedRequest = mergePreservingRoles(
      originalSystemMessages,
      filteredHistory,
      currentRequestMessages
  )

  response = chain.nextCall(forwardedRequest)

  if responseIsSuccessfulAndPersistable(response):
      commitConversationTurnExactlyOnce(
          thread, request.turnId, response
      )

  return response
~~~

**Đây là pseudocode, không phải API Java của Spring AI.** Những hàm được đặt tên để thể hiện trách nhiệm bắt buộc, không có sẵn trong framework. Đặc biệt, **mergePreservingRoles** và **commitConversationTurnExactlyOnce** cần triển khai và test riêng; không được dùng một ví dụ pseudocode này làm bằng chứng có thể phát lại tool transcript hoặc có transaction exactly-once.

Nếu có thể đạt mục tiêu bằng cách **chọn ChatClient bất biến ở service** hoặc **đặt EventFilter cho SessionMemoryAdvisor theo request**, hãy ưu tiên hai cách đó vì ít phải viết lại cơ chế memory phức tạp.

### Kịch bản “hybrid memory”

Một trường hợp hợp lý để có Advisor điều phối là:

~~~text
Conversation context:
  Last N turns from Session Memory

Long-term personal memory:
  Verified preferences belonging to actor

Project reference:
  RAG documents from tenant-allowed project

Current status:
  Live API call to source of record
~~~

Advisor có thể quyết định **có sử dụng từng nguồn hay không**, nhưng không được tự nhập tất cả các kết quả thành một chuỗi “history” làm mất vai trò và nguồn. Mỗi nhóm dữ liệu có độ tin cậy khác nhau.

Nếu kết quả retrieval rỗng, không suy ra người dùng chưa từng nói dữ kiện đó. Nếu lỗi backend, không được coi như danh sách rỗng rồi tự đoán. Nếu không có quyền, phải từ chối thay vì nới filter.

## 22. Bài thực hành tổng hợp

Hãy xây một chatbot nhiều thread với ChatClient, Memory Advisor, Budget Advisor và tùy chọn Vector Store.

**Giai đoạn A — Budget Advisor**

1. Sao chép PromptCharacterBudgetAdvisor vào dự án dùng API Spring AI tương ứng.
2. Đăng ký Advisor với ChatClient có MessageChatMemoryAdvisor.
3. Gọi cùng câu hỏi ở profile STRICT và STANDARD.
4. Tạo Prompt đủ lớn để STRICT chặn nhưng STANDARD pass.
5. Kiểm tra CallAdvisorChain.nextCall được gọi **không quá một lần**.
6. Viết StepVerifier chứng minh StreamAdvisor chặn **trước** nextStream.
7. Thay giới hạn ký tự bằng một PromptTokenEstimator đã được hiệu chỉnh cho model thật, giữ safety margin.

**Giai đoạn B — Chọn bộ nhớ theo policy**

1. Tạo một ThreadPolicyDirectory ánh xạ actor/thread đến memoryKey và policy được phép.
2. Tạo hai ChatClient với kho memory riêng: EPHEMERAL và DURABLE.
3. Gửi hai lượt cùng thread với policy không đổi, kiểm tra history được tiếp tục.
4. Cố ý đổi profile của thread để thấy dữ liệu không tự migrate giữa hai kho.
5. Thiết kế chính sách migration rõ ràng, hoặc chuyển sang một SessionService bền vững có active view theo request.
6. Trong Spring AI 2.1, dùng EventFilter.lastN(5) và lastN(20) để so sánh lượng lịch sử được nạp mà không đổi kho.

**Giai đoạn C — RAG và ngân sách tổng**

1. Thêm Vector Store với Document có metadata tenant, owner, sourceId và updatedAt.
2. Tạo các câu hỏi chỉ cần ngữ cảnh ngắn hạn và các câu cần ký ức dài hạn.
3. Đo topK và kích thước Document đã thêm vào Prompt.
4. Thử đặt Budget Advisor trước và sau Retrieval Advisor; xác minh sự khác biệt.
5. Lọc tài liệu theo ACL thực sự, không dựa vào câu lệnh trong Prompt.
6. Đặt giới hạn tool output và số vòng tool riêng với giới hạn memory.

**Giai đoạn D — Khả năng vận hành**

1. Tạo hai user cùng tenant và một user tenant khác; chạy request song song.
2. Kiểm tra context profile/conversation ID không bị ghi đè.
3. Dùng một QuotaService giả có reservation; thử retry cùng requestId.
4. Kiểm tra lỗi billing/quota, cancel và timeout không tạo trạng thái “đã lưu/đã tính tiền” sai.
5. Mô phỏng clear khi model còn chạy để xem cần epoch/version hay không.
6. Đo prompt tokens, output tokens, retrieval latency, quota rejection và memory read size.

### Bảng tiêu chí chấp nhận

| Tiêu chí | Cách xác nhận |
| --- | --- |
| Tất cả call/stream đi qua gate | Test CallAdvisor và StreamAdvisor |
| Budget theo user/tenant đã xác thực | Test actor không được tự nâng quyền |
| Memory tách biệt theo thread | Test ChatMemory.get/session view cho từng ID |
| Không mất history khi chỉ muốn giảm view | Dùng Session EventFilter hoặc read-only view phù hợp |
| Không gọi ChatModel khi gate chặn | Mockito verifyNoInteractions hoặc stub counter |
| Không hứa token cap khi chỉ đếm chars | Doc và test phân biệt estimator/usage |
| Tool/RAG không phá ngân sách | Test integration với Prompt cuối và tool output |
| Không lộ dữ liệu qua log | Review metric và test payload nhạy cảm |
| Quota trên nhiều instance nhất quán | Test race trên QuotaService atomic |
| Clear và retry không ghi trùng | Test requestId/epoch |

## 23. Câu hỏi tự đánh giá

1. Vì sao cần kiểm tra budget cả **trước** và **sau** khi Memory/Retrieval Advisor bổ sung ngữ cảnh?
2. **CallAdvisor** khác **StreamAdvisor** ở đầu vào, đầu ra và thời điểm thực thi như thế nào?
3. getOrder ảnh hưởng tới chiều request và response trong chuỗi Advisor ra sao?
4. Vì sao một gate cộng độ dài Message.getText() **không phải** bộ đếm token chính xác?
5. Vì sao maxMessages = 10 hoặc topK = 5 không cam kết Prompt luôn nằm trong giới hạn token?
6. Khi dùng Memory Advisor, chuyện gì xảy ra nếu service tự gọi memory.add thêm một lần?
7. Vì sao **Profile.STANDARD** không được tự động cấp chỉ vì client gửi trường standard?
8. Dùng hai repository riêng cho một thread có thể gây quên dữ kiện khi chuyển profile thế nào?
9. Trong Spring AI 2.1, EventFilter và MessageFilter khác nhau ra sao?
10. Tại sao EventFilter.lastN không đồng nghĩa xóa dữ liệu đã lưu trong session log?
11. Khi RAG không tìm được hit, có được mở truy vấn sang tenant khác không?
12. Vì sao một custom Advisor singleton không nên giữ currentConversationId trong field mutable?
13. Một request stream đã bị cancel có chắc chắn miễn phí và không tạo dữ liệu không?
14. Quota reserve/settle khác một lệnh kiểm tra Prompt quá dài thế nào?
15. Nếu tool call phải phát lại, tại sao không nên cắt lẻ ToolResponseMessage?
16. Khi cần làm một Advisor chọn nguồn memory trực tiếp, những trách nhiệm tối thiểu ngoài chọn repository là gì?

## Tài liệu tham khảo chính thức

- Spring AI — Advisors API: https://docs.spring.io/spring-ai/reference/api/advisors.html
- Spring AI — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI — Chat Memory: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — ChatClient Integration with Session Memory: https://docs.spring.io/spring-ai/reference/api/session/chat-client.html
- Spring AI — Tool Calling: https://docs.spring.io/spring-ai/reference/api/tools.html

Các ví dụ có nhiều thành phần **do ứng dụng tự định nghĩa** như PromptTokenEstimator, ThreadPolicyDirectory, QuotaService và memoryRouter. Chúng cần được triển khai và kiểm thử trong ngữ cảnh dự án; không mặc nhiên là API có sẵn của Spring AI. Các lớp Memory Advisor của dòng ChatMemory cần được xem xét lộ trình chuyển sang Session Memory từ Spring AI 2.1.

## Tổng kết

**Custom Advisor hữu ích khi biến chính sách xử lý ngữ cảnh thành một thành phần có thể tái sử dụng và kiểm thử**, nhưng hiệu lực của nó luôn phụ thuộc vào **thứ tự Advisor, dữ liệu mà nó thực sự nhìn thấy và quyền do backend cấp**. Hãy dùng CallAdvisor/StreamAdvisor để chặn Prompt vượt ngưỡng, tách kiểm tra ký tự khỏi ước lượng token, xác nhận usage thực tế và kiểm soát quota bằng kho trạng thái phù hợp. Khi “chọn bộ nhớ theo yêu cầu”, hãy phân biệt **đổi repository** với **đổi lượng lịch sử trong Prompt**: chọn ChatClient bất biến nếu thực sự đổi kho; dùng **Session Memory EventFilter** nếu chỉ đổi view của cùng hội thoại. Cuối cùng, bảo vệ conversation ID và Vector Store bằng ACL, tránh lưu trùng khi có Memory Advisor, tôn trọng cấu trúc tool call, và đo token/chi phí khi chạy streaming hoặc nhiều request đồng thời. Đó là cách tùy biến Advisor để chatbot vừa nhớ đúng ngữ cảnh, vừa vận hành có ngân sách, riêng tư và nhất quán.
