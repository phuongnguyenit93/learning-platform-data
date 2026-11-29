# Dùng ChatModel giả để kiểm tra prompt mà không phụ thuộc dịch vụ LLM

Khi kiểm thử một trợ lý Spring AI có **ChatMemory**, câu trả lời của mô hình thường **không phải thứ cần kiểm tra đầu tiên**. Điều quan trọng hơn là: ChatClient đã gửi **đúng UserMessage**, đúng lịch sử hội thoại, đúng **SystemMessage**, đúng thứ tự và đúng phạm vi conversation hay chưa? Nếu dùng API của một nhà cung cấp LLM thật để trả lời các câu hỏi đó, test có thể chậm, tốn tiền, phụ thuộc mạng, cần secret và khó lặp lại vì model có thể tạo nhiều cách diễn đạt khác nhau.

Một **ChatModel giả** (*fake ChatModel*) giải quyết vấn đề bằng cách thực thi giao diện `ChatModel` ngay trong tiến trình test: nó **ghi nhận `Prompt` đi vào** và **trả `ChatResponse` xác định**. Nhờ vậy, ta chạy **ChatClient cùng Advisor thật**, nhưng **không gọi nhà cung cấp LLM**. Cách làm đặc biệt hữu ích cho kiểm thử **MessageChatMemoryAdvisor**, **MessageWindowChatMemory**, **ChatMemoryRepository**, cách truyền conversation ID, RAG, giới hạn cửa sổ và streaming.

Bài thuộc chương **Kiểm thử** của module **SPRING_AI_MEMORY_ADVISORS**. Module nghiên cứu quản lý ngữ cảnh với ChatMemory, ChatMemoryRepository và Advisor của ChatClient; lưu/truy xuất thông điệp, memory window, semantic memory với Vector Store, quyền riêng tư, chi phí và tính nhất quán. Phạm vi của bài là **kiểm tra prompt thực tế tới ChatModel bằng fake**; không dùng đầu ra của fake để tuyên bố một mô hình AI thật sẽ hiểu, tuân thủ hay trả lời đúng.

> **Nguyên tắc:** thay thế **ChatModel ở ranh giới cuối**, giữ nguyên những Advisor và repository đang muốn kiểm thử. Sau đó assert trên **`Prompt.getInstructions()`** cùng trạng thái memory. Fake phải tạo phản hồi xác định, không tự bổ sung lịch sử thay cho Advisor.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **unit test cấu trúc prompt**, **integration test của Advisor/repository** và **evaluation về chất lượng câu trả lời LLM**.
2. Giải thích đường dữ liệu từ ChatClient → Advisor Chain → Prompt → ChatModel.
3. Tạo một `RecordingChatModel` bằng Java, không dùng SDK của nhà cung cấp hoặc API key.
4. Tạo `ChatResponse` cố định với `AssistantMessage` và `Generation`.
5. Assert đúng **vai trò Message, nội dung, thứ tự, lịch sử và conversation ID** bằng JUnit 5 + AssertJ.
6. Kiểm thử hai lượt hội thoại: lượt 2 có history của lượt 1 nhưng không lấy của conversation khác.
7. Dùng fake để kiểm tra **MessageWindowChatMemory.maxMessages** và phân biệt prompt đang gửi với dữ liệu đã lưu.
8. Dùng **Mockito ArgumentCaptor** như một lựa chọn khác khi chỉ muốn quan sát lời gọi `call(Prompt)`.
9. Mô phỏng `stream(Prompt)` bằng Reactor `Flux` để kiểm tra subscription, completion, error và cancellation.
10. Cô lập RAG bằng **DocumentRetriever giả** và hiểu ranh giới kiểm thử của ToolCallingAdvisor.
11. Thiết kế test độc lập, không rò rỉ dữ liệu hoặc state giữa các ca, không phụ thuộc API LLM bên ngoài.

Kiến thức nền: Java 17+, JUnit 5, Spring AI ChatClient, `Prompt`, `Message`, và một ít Reactor cho phần streaming.

## 2. Fake ChatModel thực sự kiểm tra điều gì?

Hãy xét chuỗi xử lý:

~~~mermaid
flowchart LR
    T["JUnit test"] --> C["ChatClient thật"]
    C --> A["Advisor Chain thật"]
    A --> M["MessageWindowChatMemory thật"]
    M <--> R[("InMemoryChatMemoryRepository")]
    A --> F["RecordingChatModel giả"]
    F --> P[("Danh sách Prompt đã ghi")]
    F --> S["ChatResponse xác định"]
    S --> A
    P --> T
    A --> T
~~~

Test có thể trả lời những câu hỏi **quan sát được**:

| Cần kiểm tra | Cách quan sát | Dùng LLM thật? |
|---|---|---|
| ChatClient có gửi UserMessage hiện tại không? | Kiểm tra `Prompt.getInstructions()` | Không |
| Lượt 2 có history của lượt 1 không? | So sánh Prompt lần 1/lần 2 | Không |
| Conversation A có lộ memory của B? | Gửi với hai ID, xem Prompt | Không |
| Advisor có giữ Message role và thứ tự? | Assert `MessageType`, text | Không |
| Cửa sổ memory có giới hạn lịch sử? | Gửi nhiều lượt, đọc Prompt/repository | Không |
| Stream chạy khi subscribe hay assembly? | Fake `Flux.defer` + counter | Không |
| Một RAG Advisor đưa Document vào prompt? | Fake retriever và Prompt capture | Không |
| Model thật có hiểu lịch sử đúng ý người dùng? | Evaluation với model + bộ câu hỏi | **Có** hoặc hình thức đánh giá khác |
| Provider trả usage/token/latency thực? | Integration với provider/observability | **Có** |

### 2.1. Test boundary quan trọng

Để kiểm tra **Memory Advisor**, không nên mock luôn Advisor:

~~~text
NÊN:  ChatClient thật + Memory Advisor thật + repository test + ChatModel giả
TRÁNH: Mock ChatClient + mock Advisor + mock repository + mock model
       rồi kết luận Memory Advisor đã được kiểm thử
~~~

Một test mock mọi thành phần chỉ chứng minh **các stub trả đúng dữ liệu bạn đã lập trình cho chúng**. Nó không cho biết memory có thực sự được thêm vào prompt của ChatClient hay không.

### 2.2. Fake, stub, spy và mock

| Test double | Đặc trưng | Khi dùng |
|---|---|---|
| **Fake** | Có logic đơn giản, ghi Prompt và trả lời cố định | Nhiều tình huống ChatClient/Advisor |
| **Stub** | Cung cấp kết quả lập trình sẵn | Đơn giản hóa phản hồi mô hình |
| **Spy** | Quan sát lời gọi của implementation thật hoặc wrapper | Đếm get/add/stream và lưu lịch sử |
| **Mock** | Thiết lập kỳ vọng lời gọi và verify | Một test ngắn về argument/interaction |
| **Real LLM** | Dùng endpoint nhà cung cấp | Evaluation ngôn ngữ, chất lượng model và tích hợp nhà cung cấp |

Trong bài này, `RecordingChatModel` là **fake có chức năng capture**, còn ví dụ Mockito ở phần sau là lựa chọn thay thế.

## 3. Môi trường và dependency

Ví dụ dưới đây dùng API ChatModel/ChatClient của Spring AI **2.0.x/2.1.x**. Hãy quản lý version bằng BOM đồng bộ; khi sử dụng legacy ChatMemory trên 2.1 sẽ có cảnh báo deprecated.

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- ChatClient, Memory Advisor và mô hình giao diện -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-client-chat</artifactId>
    </dependency>

    <!-- Một số lớp có thể đến từ dependency bắc cầu;
         có thể khai báo trực tiếp để hợp đồng rõ ràng. -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-model</artifactId>
    </dependency>

    <!-- Kiểm thử; project Spring Boot thường dùng starter-test. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Dùng StepVerifier khi kiểm tra Flux. -->
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các dependency này chỉ minh họa phần giao diện/kiểm thử. Nếu dự án **không dùng Spring Boot test starter**, có thể thay bằng JUnit Jupiter, AssertJ và Mockito như dependency test độc lập. Với bài có RAG modular ở mục 12, bổ sung `org.springframework.ai:spring-ai-rag` theo Spring AI BOM.

**Không cần** `spring-ai-starter-model-openai`, API key, Ollama server, tài khoản cloud hay database ngoài để chạy những test thuần Java dùng `RecordingChatModel` và `InMemoryChatMemoryRepository`. Nếu ứng dụng Spring Boot đang tự tạo ChatModel bean thật qua một starter, trong test nên **không tải bean thật** hoặc thay nó bằng fake qua test configuration.

### 3.1. Chọn Java test thay vì Spring context khi có thể

Đối với bài toán inspect prompt, có thể chạy **JUnit test không có `@SpringBootTest`**:

~~~text
Test method
  -> new RecordingChatModel()
  -> new InMemoryChatMemoryRepository()
  -> MessageWindowChatMemory.builder()...
  -> ChatClient.builder(fake)...
  -> assert
~~~

Ít khởi tạo bean hơn, chạy nhanh hơn, không cần profile hay credentials, và không bị auto-configuration của model provider ảnh hưởng. Chỉ thêm Spring context test khi bạn thực sự cần kiểm tra wiring, bean qualifiers, properties hoặc security integration.

## 4. Viết RecordingChatModel tối giản nhưng hữu dụng

Theo Spring AI, `ChatModel` là interface nhận `Prompt` và trả `ChatResponse`; nhánh streaming nhận `Prompt` và trả `Flux<ChatResponse>`. Với một fake test, ta không cần tokenizer, HTTP client hay phép suy luận LLM.

### 4.1. File test helper: RecordingChatModel.java

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;

public final class RecordingChatModel implements ChatModel {

    private final CopyOnWriteArrayList<Prompt> prompts =
            new CopyOnWriteArrayList<>();
    private final AtomicInteger streamSubscriptions =
            new AtomicInteger();

    @Override
    public ChatResponse call(Prompt prompt) {
        prompts.add(prompt);
        // Cố định kết quả, không đọc mạng và không phát sinh ngôn ngữ.
        return reply("FAKE-ANSWER");
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        // defer giúp đo đúng số lần upstream được subscribe.
        return Flux.defer(() -> {
            prompts.add(prompt);
            streamSubscriptions.incrementAndGet();
            return Flux.just(
                    reply("FAKE-"),
                    reply("STREAM"));
        });
    }

    public List<Prompt> recordedPrompts() {
        return List.copyOf(prompts);
    }

    public int streamSubscriptionCount() {
        return streamSubscriptions.get();
    }

    private static ChatResponse reply(String text) {
        return new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage(text))));
    }
}
~~~

**Giải thích:**

1. `ChatModel.call(Prompt)` ghi Prompt vào collection rồi trả lời cố định.
2. `ChatResponse` chứa `Generation` với `AssistantMessage` hợp lệ; `.call().content()` có thể lấy text `FAKE-ANSWER`.
3. `CopyOnWriteArrayList` an toàn khi nhiều test worker cùng ghi, nhưng **không tạo ra thứ tự lượt hội thoại được bảo đảm khi request thực thi đồng thời**.
4. `stream(Prompt)` dùng `Flux.defer`: Prompt chỉ được record ở thời điểm có subscription vào nguồn fake; số lần subscription được đếm riêng.
5. Hai chunk `FAKE-` và `STREAM` chỉ để test **đường dữ liệu streaming**, không đại diện token hoặc response metadata thật của một provider.
6. `recordedPrompts()` trả bản sao danh sách, tránh test vô ý sửa cấu trúc lưu trong fake.

**Giới hạn:** `Prompt` có thể tham chiếu cấu trúc tùy chọn/metadata do framework sở hữu. Với các test cần chứng minh trạng thái immutable ở thời điểm gọi, nên chụp một **snapshot chỉ gồm role, text và metadata cần thiết** ngay bên trong `call`/`stream`, thay vì giữ tham chiếu rồi cho code khác sửa sau đó. Ví dụ đơn giản hiện tại phù hợp để học cách capture Prompt.

### 4.2. Không để fake tự làm nhiệm vụ của Memory Advisor

Không nên lập trình fake:

~~~java
// ANTI-PATTERN cho test Advisor:
public ChatResponse call(Prompt prompt) {
    List<Message> history = memory.get(conversationId);
    // Fake tự thêm history rồi trả lời ...
}
~~~

Nếu fake tự truy cập memory, test **không thể biết Advisor có thực hiện đúng việc truy xuất hay không**. Fake tốt nên quan sát đầu vào đã đi qua pipeline, không tự sửa chúng để “cứu” lỗi của Advisor.

## 5. Test đầu tiên: ChatClient truyền đúng prompt và nhận đáp án giả

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientPromptTest {

    @Test
    void receivesUserMessageAndReturnsFixedAnswer() {
        RecordingChatModel fake = new RecordingChatModel();
        ChatClient client = ChatClient.builder(fake).build();

        String result = client.prompt()
                .user("Giải thích Java record.")
                .call()
                .content();

        assertThat(result).isEqualTo("FAKE-ANSWER");
        assertThat(fake.recordedPrompts()).hasSize(1);

        Prompt captured = fake.recordedPrompts().get(0);
        assertThat(captured.getInstructions())
                .anySatisfy(message -> {
                    assertThat(message.getMessageType())
                            .isEqualTo(MessageType.USER);
                    assertThat(message.getText())
                            .isEqualTo("Giải thích Java record.");
                });
    }
}
~~~

Test này chứng minh **một request đã đi tới ChatModel giả với UserMessage đúng text**. Nó **không chứng minh** một model thật sẽ giải thích Java record chính xác. Câu `assertThat(result).isEqualTo("FAKE-ANSWER")` chỉ bảo đảm ChatClient xử lý đầu ra fake đúng.

### 5.1. Assert trên Message thay vì so sánh Prompt.toString

Đừng test bằng:

~~~java
assertThat(captured.toString())
        .contains("Giải thích Java record.");
~~~

`toString()` của Prompt hoặc Message có thể thay đổi theo version, thêm metadata và đặc biệt có nguy cơ làm lộ dữ liệu nếu copy nguyên prompt ra log. Assert **các trường cấu trúc** qua `getInstructions()`, `getMessageType()` và `getText()`.

### 5.2. Kiểm tra system message

~~~java
ChatClient client = ChatClient.builder(fake)
        .defaultSystem("Bạn là trợ lý hỗ trợ học Java.")
        .build();

client.prompt().user("Java record là gì?").call().content();

Prompt captured = fake.recordedPrompts().get(0);
assertThat(captured.getInstructions())
        .anySatisfy(m -> {
            if (m.getMessageType() == MessageType.SYSTEM) {
                assertThat(m.getText())
                        .contains("trợ lý hỗ trợ học Java");
            }
        });
~~~

Đoạn `anySatisfy` với `if` ở trên chỉ minh họa truy xuất, **chưa phải assertion mạnh**: nếu không có system message, điều kiện không chạy nhưng một USER message vẫn có thể khiến test pass. Nên dùng cách lọc role thực sự:

~~~java
var systemMessages = captured.getInstructions().stream()
        .filter(m -> m.getMessageType() == MessageType.SYSTEM)
        .map(m -> m.getText())
        .toList();

assertThat(systemMessages)
        .contains("Bạn là trợ lý hỗ trợ học Java.");
~~~

Một test tốt phải **fail khi trường cần bảo đảm bị thiếu**, không chỉ pass vì tìm được một message bất kỳ.

## 6. Kiểm thử MessageChatMemoryAdvisor qua hai lượt hội thoại

Mục tiêu quan trọng nhất trong module memory là quan sát **Prompt đi tới ChatModel ở lượt thứ hai**. Vì ChatModel giả trả câu trả lời cố định, ta biết mọi khác biệt trong Prompt là do ChatClient/Advisor/repository thực hiện, không do mô hình suy luận.

### 6.1. Tạo fixture bộ nhớ riêng cho mỗi test

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

public final class MemoryTestFixture {

    public final RecordingChatModel fake;
    public final ChatMemory memory;
    public final ChatClient client;

    public MemoryTestFixture(int windowSize) {
        fake = new RecordingChatModel();

        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(windowSize)
                .build();

        client = ChatClient.builder(fake)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

**Mỗi test tạo mới một fixture**, không dùng repository static/chung cho toàn bộ test class. Nhờ đó không có message từ ca trước làm một test sau pass hoặc fail sai. Nếu đang dùng backend test chung, cần conversation IDs khác nhau cùng chính sách cleanup rõ ràng.

### 6.2. Kiểm tra lượt 2 có lịch sử lượt 1

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class ChatMemoryPromptTest {

    @Test
    void secondTurnContainsPreviousUserAndAssistantMessages() {
        MemoryTestFixture fixture = new MemoryTestFixture(20);
        String id = "conv-test-001";

        String first = fixture.client.prompt()
                .user("Lượt 1: Tôi đang học ChatMemory.")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();

        String second = fixture.client.prompt()
                .user("Lượt 2: Nhắc lại chủ đề trước.")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();

        assertThat(first).isEqualTo("FAKE-ANSWER");
        assertThat(second).isEqualTo("FAKE-ANSWER");
        assertThat(fixture.fake.recordedPrompts()).hasSize(2);

        Prompt firstPrompt =
                fixture.fake.recordedPrompts().get(0);
        Prompt secondPrompt =
                fixture.fake.recordedPrompts().get(1);

        // Lần đầu không có message của lượt thứ hai.
        assertThat(messageTexts(firstPrompt))
                .doesNotContain("Lượt 2: Nhắc lại chủ đề trước.");

        // Lần thứ hai nhận lại USER của lượt 1,
        // câu trả lời ASSISTANT đã lưu và USER hiện tại.
        assertThat(messageTexts(secondPrompt))
                .containsSubsequence(
                        "Lượt 1: Tôi đang học ChatMemory.",
                        "FAKE-ANSWER",
                        "Lượt 2: Nhắc lại chủ đề trước.");

        assertThat(fixture.memory.get(id))
                .anySatisfy(message -> {
                    assertThat(message.getMessageType())
                            .isEqualTo(MessageType.ASSISTANT);
                    assertThat(message.getText())
                            .isEqualTo("FAKE-ANSWER");
                });
    }

    private static List<String> messageTexts(Prompt prompt) {
        return prompt.getInstructions().stream()
                .map(Message::getText)
                .toList();
    }
}
~~~

**Điểm mạnh của test:** nó kiểm tra **cấu trúc Prompt sau khi Advisor xử lý**, thay vì chỉ kiểm tra `ChatMemory.get(id)`. Một repository có message không có nghĩa Advisor đã đưa đúng message vào prompt; hai phép assert bổ sung cho nhau.

### 6.3. Vì sao dùng containsSubsequence thay vì equals?

Một ChatClient có thể có thêm SystemMessage, các Advisor khác hoặc những message metadata hợp lệ tùy version. So sánh toàn bộ `List<Message>` với một chuỗi cứng dễ gây test vỡ khi metadata hoặc format thay đổi dù hành vi nghiệp vụ vẫn đúng.

Nên chọn mức độ kiểm tra theo nhu cầu:

- **Chính xác tuyệt đối** khi test một serializer, message ordering hay prompt template cố định.
- **Theo subsequence** khi test history xuất hiện đúng thứ tự trong một pipeline có thể chứa thêm system/context.
- **Theo role và text** khi test cách tách USER/ASSISTANT/TOOL.
- **Theo metadata/correlation** khi test session, tool call ID hoặc quyền.

Đừng nới lỏng quá mức: test security cần **khẳng định không có dữ liệu trái quyền**, chứ không chỉ kiểm tra một message hợp lệ có xuất hiện.

## 7. Kiểm thử cách ly hai conversation ID

Mỗi conversation phải có lịch sử riêng. Nếu ứng dụng vô tình dùng một ID mặc định cho mọi user, test một cuộc hội thoại sẽ không phát hiện lỗi.

~~~java
@Test
void conversationBDoesNotReceiveHistoryFromConversationA() {
    MemoryTestFixture f = new MemoryTestFixture(20);

    f.client.prompt()
            .user("PRIVATE-A-MARKER: chỉ thuộc conversation A")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, "conv-A"))
            .call()
            .content();

    f.client.prompt()
            .user("PUBLIC-B-QUESTION")
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, "conv-B"))
            .call()
            .content();

    Prompt bPrompt = f.fake.recordedPrompts().get(1);
    String bText = bPrompt.getInstructions().stream()
            .map(Message::getText)
            .filter(java.util.Objects::nonNull)
            .collect(java.util.stream.Collectors.joining("\n"));

    assertThat(bText)
            .contains("PUBLIC-B-QUESTION")
            .doesNotContain("PRIVATE-A-MARKER");

    assertThat(f.memory.get("conv-A"))
            .anySatisfy(m ->
                    assertThat(m.getText())
                            .contains("PRIVATE-A-MARKER"));

    assertThat(f.memory.get("conv-B"))
            .noneSatisfy(m ->
                    assertThat(m.getText())
                            .contains("PRIVATE-A-MARKER"));
}
~~~

Đoạn test là một **method bổ sung trong class test có import JUnit/AssertJ và Message/Prompt** như ở mục 6. Định danh marker là dữ liệu giả; test tuyệt đối không đưa thông tin cá nhân thật vào fixture.

**Giới hạn bảo mật:** test này kiểm tra **cách ly dữ liệu theo key** của Memory Advisor. Nó **không chứng minh** API kiểm tra user A có quyền dùng `conv-A`. Nếu người dùng tự gửi `conversationId` của người khác, backend vẫn phải đối chiếu owner/tenant **trước khi gọi ChatClient**. Cần một test authorization riêng.

### 7.1. Kiểm thử conversation ID bắt buộc

Spring AI **2.0+** yêu cầu conversation ID được cung cấp cho các Memory Advisor qua advisor context; không còn `ChatMemory.DEFAULT_CONVERSATION_ID`. Đối với một ChatClient đã gắn Memory Advisor:

~~~java
// Thiếu conversation ID — hành vi cần bị từ chối.
fixture.client.prompt()
        .user("Thiếu ID")
        .call()
        .content();
~~~

Test nên assert một lỗi thích hợp theo version, **không chấp nhận** việc tự dùng một kho lịch sử chung cho mọi user. Không cần assert nguyên exception message (nó có thể thay đổi khi nâng cấp thư viện).

## 8. Kiểm tra role và thứ tự bằng MessageType

Hai prompt có cùng text nối lại chưa chắc giống nhau. ChatModel phân biệt các role như SYSTEM, USER, ASSISTANT và TOOL; một test dùng `String.join` đơn thuần có thể bỏ sót việc một ASSISTANT message bị lưu nhầm thành USER.

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

List<Message> messages =
        fixture.fake.recordedPrompts().get(1).getInstructions();

int indexOldUser = -1;
int indexOldAssistant = -1;
int indexCurrentUser = -1;

for (int i = 0; i < messages.size(); i++) {
    Message message = messages.get(i);

    if (message.getMessageType() == MessageType.USER
            && "Lượt 1: Tôi đang học ChatMemory."
                    .equals(message.getText())) {
        indexOldUser = i;
    }

    if (message.getMessageType() == MessageType.ASSISTANT
            && "FAKE-ANSWER".equals(message.getText())) {
        indexOldAssistant = i;
    }

    if (message.getMessageType() == MessageType.USER
            && "Lượt 2: Nhắc lại chủ đề trước."
                    .equals(message.getText())) {
        indexCurrentUser = i;
    }
}

assertThat(indexOldUser).isGreaterThanOrEqualTo(0);
assertThat(indexOldAssistant).isGreaterThan(indexOldUser);
assertThat(indexCurrentUser).isGreaterThan(indexOldAssistant);
~~~

Đây là đoạn assert đặt **trong test có dữ liệu từ mục 6**, không phải Java class độc lập. Nó chứng minh message của lượt 1 có role đúng và xuất hiện trước message mới của lượt 2.

### 8.1. Cẩn trọng với nhiều ASSISTANT messages giống nhau

Fake đang trả `FAKE-ANSWER` cho **mọi lượt**. Khi test 10 lượt, tìm text bằng `indexOf("FAKE-ANSWER")` có thể trỏ đến lần trả lời không đúng lượt. Nếu cần kiểm tra một cuộc hội thoại dài, mở rộng fake để trả **`FAKE-ANSWER-<attemptIndex>`** hoặc gắn source turn ID ở fixture, rồi assert chính xác vị trí mong muốn.

Không dùng random text cho mỗi lượt chỉ để tránh trùng. Test nên **xác định trước** tập câu trả lời, không phụ thuộc UUID/time khi không cần.

## 9. Kiểm thử MessageWindowChatMemory mà không đoán số token

`MessageWindowChatMemory` giữ một cửa sổ theo **số message**, không phải số token. Một SystemMessage có thể được giữ theo chính sách riêng; trong một số tình huống, các message cũ được loại để không cắt đôi một turn.

### 9.1. Trường hợp nhiều lượt vượt maxMessages

~~~java
@Test
void oldTurnEventuallyFallsOutOfWindow() {
    MemoryTestFixture f = new MemoryTestFixture(4);
    String id = "conv-window";

    for (int i = 1; i <= 6; i++) {
        f.client.prompt()
                .user("QUESTION-" + i)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
    }

    assertThat(f.fake.recordedPrompts()).hasSize(6);

    Prompt last = f.fake.recordedPrompts().get(5);
    List<String> texts = last.getInstructions().stream()
            .map(Message::getText)
            .toList();

    assertThat(texts)
            .contains("QUESTION-6")
            .doesNotContain("QUESTION-1");

    // Kiểm tra bộ nhớ sau khi hoàn thành đủ sáu lượt.
    assertThat(f.memory.get(id).stream()
            .map(Message::getText).toList())
            .doesNotContain("QUESTION-1");
}
~~~

Test **không nói** fake sử dụng đúng số token hay model sẽ nhớ được điều gì. Nó chứng minh một câu hỏi quá cũ **không còn nằm trong window/prompt** sau đủ lượt, theo policy đang kiểm thử.

### 9.2. Hai điều phải phân biệt

| Thắc mắc | Cách kiểm chứng |
|---|---|
| Repository còn chứa message nào? | `memory.get(id)` hoặc truy vấn repository phù hợp |
| ChatModel thực sự nhận message nào? | `fake.recordedPrompts()` |
| Token budget có vượt không? | Dùng tokenizer/bộ đếm token phù hợp model; không đếm ký tự giả định |
| TTL của DB đã xóa message chưa? | Backend integration test theo retention, không suy ra từ window |

**Không chốt một quy tắc cứng “cửa sổ 4 luôn là hai lượt USER/ASSISTANT”.** Các kiểu message (SYSTEM, TOOL, đa phương thức), chính sách cắt lượt và implementation có thể ảnh hưởng số item thực tế. Khi bắt buộc kiểm tra chính xác maxMessages, hãy chuẩn bị fixture message types rõ ràng và xác minh contract của phiên bản.

## 10. Lựa chọn khác: Mockito ArgumentCaptor trên ChatModel

Nếu test chỉ có một hoặc hai lời gọi, một **Mockito mock** có thể ngắn hơn fake viết tay. Quan trọng là mock **ChatModel**, không mock `ChatClient` và `MessageChatMemoryAdvisor` — vì chúng chính là đối tượng cần chạy thật trong test.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class MockitoPromptTest {

    @Test
    void capturesPromptSentToChatModel() {
        // CALLS_REAL_METHODS giúp các default methods của
        // ChatModel (như getOptions trên 2.x) còn hoạt động.
        ChatModel model = mock(ChatModel.class, CALLS_REAL_METHODS);

        ChatResponse fixed = new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage("FAKE-MOCK"))));

        when(model.call(any(Prompt.class))).thenReturn(fixed);

        ChatClient client = ChatClient.builder(model).build();

        assertThat(client.prompt()
                .user("Một câu hỏi cố định")
                .call()
                .content())
                .isEqualTo("FAKE-MOCK");

        ArgumentCaptor<Prompt> captor =
                ArgumentCaptor.forClass(Prompt.class);
        verify(model).call(captor.capture());

        Prompt prompt = captor.getValue();
        assertThat(prompt.getInstructions()).anySatisfy(m -> {
            assertThat(m.getMessageType())
                    .isEqualTo(MessageType.USER);
            assertThat(m.getText())
                    .isEqualTo("Một câu hỏi cố định");
        });
    }
}
~~~

Đối với model mock, phương thức `call(Prompt)` là abstract nên Mockito trả `null` nếu không stub. `ChatClient` thường không thể lấy `.content()` từ response `null`. `CALLS_REAL_METHODS` ở đây nhằm cho phép các **default method** như `getOptions()` hoạt động theo interface ở dòng 2.x; nó không tạo response từ không khí. Vì vậy cần stub `call(Prompt)` như trên.

### 10.1. Khi nào Mockito thích hợp?

| Tình huống | Lựa chọn |
|---|---|
| Một lời gọi cần kiểm tra Prompt | Mockito + ArgumentCaptor |
| Nhiều lượt và nhiều Prompt cần quan sát | RecordingChatModel rõ ràng hơn |
| Streaming cần kiểm soát subscribe/Flux lifecycle | Fake `stream` với `Flux.defer` |
| Một lỗi cụ thể cần mô phỏng | Mockito `thenThrow` hoặc fake được cấu hình |
| Cần test integration với provider | Mock **không đủ**; dùng một môi trường provider riêng |

**Lưu ý code test:** `verify(model).call(...)` kỳ vọng một lần. Nếu một Advisor như query rewrite/tool loop có chủ đích gọi model nhiều lần, hãy dùng `times(n)` hoặc capture nhiều lượt **và kiểm tra lý do của từng lần gọi**. Không cố ép mọi pipeline có đúng một model call.

## 11. Streaming: fake phải thực sự hỗ trợ stream(Prompt)

Spring AI phân biệt:

~~~java
ChatResponse call(Prompt prompt);          // Một response.
Flux<ChatResponse> stream(Prompt prompt);  // Nhiều response signals.
~~~

Không thể gọi `.stream().content()` rồi kỳ vọng ChatClient tự dùng implementation của `call(Prompt)`. Fake ở mục 4 đã override cả hai phương thức.

### 11.1. Kiểm tra chỉ subscribe mới làm fake stream chạy

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingPromptTest {

    @Test
    void subscriptionTriggersRecordingAndStreamingOutput() {
        RecordingChatModel fake = new RecordingChatModel();
        ChatClient client = ChatClient.builder(fake).build();

        Flux<String> chunks = client.prompt()
                .user("Giải thích Memory Advisor")
                .stream()
                .content();

        // Với RecordingChatModel dùng Flux.defer, upstream
        // streaming chưa record trước khi subscribe.
        assertThat(fake.streamSubscriptionCount()).isZero();

        StepVerifier.create(
                chunks.collectList()
                        .map(list -> String.join("", list)))
                .expectNext("FAKE-STREAM")
                .verifyComplete();

        assertThat(fake.streamSubscriptionCount()).isEqualTo(1);
        assertThat(fake.recordedPrompts()).hasSize(1);
        assertThat(fake.recordedPrompts().get(0)
                .getInstructions())
                .anySatisfy(m ->
                        assertThat(m.getText())
                                .contains("Giải thích Memory Advisor"));
    }
}
~~~

Đây là test về **nguồn streaming fake đã được định nghĩa**, không phải bằng chứng mọi provider real đều tạo chunk giống nhau. `String.join` kiểm tra nội dung tổng hợp mà không gắn test quá chặt với số chunk do layer ChatClient phát ra.

**Thời điểm quan trọng:** với một Publisher lạnh được tạo bằng `Flux.defer`, lần subscribe có thể kích hoạt một execution mới. Trong ChatClient thực tế, một số công việc chuẩn bị tham số hoặc Advisor có thể diễn ra ở thời điểm assembly; không mặc định **mọi side effect** đều phải đợi subscription.

### 11.2. Hai lần subscribe vào cùng Publisher

~~~java
Flux<String> chunks = client.prompt()
        .user("Cùng một yêu cầu")
        .stream()
        .content();

chunks.collectList().block(); // Subscription 1, chỉ minh họa test.
chunks.collectList().block(); // Subscription 2, chỉ minh họa test.

assertThat(fake.streamSubscriptionCount()).isEqualTo(2);
~~~

Đoạn này dùng `block()` **chỉ trong test đồng bộ**, không phải mẫu dùng trong WebFlux controller. Vì fake được định nghĩa là cold `Flux.defer`, mỗi lần subscribe sẽ tăng counter. Trong ứng dụng thực, hai subscription có thể gây **hai lần gọi ChatModel, hai lần retrieval và side effect Memory Advisor lặp**.

Thay vì `subscribe()` thủ công để log rồi trả nguyên Flux cho WebFlux, nên quan sát trên **cùng pipeline** với `doOnSubscribe`, `doOnNext`, `doOnError` và `doFinally`.

### 11.3. Test lỗi và cancel không cần model thật

Tạo một Publisher giả chờ mãi để kiểm tra cancellation:

~~~java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

AtomicReference<SignalType> end = new AtomicReference<>();

Flux<String> never = Flux.<String>never()
        .doFinally(end::set);

StepVerifier.create(never)
        .thenCancel()
        .verify();

assertThat(end.get()).isEqualTo(SignalType.CANCEL);
~~~

Đây là phép thử **Reactor lifecycle thuần**, không kiểm chứng ChatMemory Advisor sẽ ghi AssistantMessage vào thời điểm nào khi cancel. Muốn kiểm thử tích hợp, thay `RecordingChatModel.stream` bằng fake trả `Flux` theo kịch bản, gắn Memory Advisor thật, rồi **đọc lại repository sau cancel/error/complete**.

Một kịch bản lỗi có thể:

~~~java
Flux<ChatResponse> failed = Flux.concat(
        Flux.just(new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage("FAKE-PARTIAL"))))),
        Flux.error(new IllegalStateException(
                "fake upstream failure")));
~~~

Khi kiểm thử đường lỗi, lưu ý **response đã stream ra có thể không bị thu hồi**. Nếu dùng `retry`, nó có thể gọi lại model và đưa những chunk mới nối sau partial cũ; vì vậy test cần xác định chính sách phát lại/khôi phục rõ ràng.

### 11.4. Giả lập streaming có kết quả công cụ

Trong Spring AI 2.1, ToolCallingAdvisor có thể kiểm tra response chứa `AssistantMessage.ToolCall`, gọi `ToolCallback`, rồi gửi `ToolResponseMessage` lại vào model. Một fake chỉ trả các đoạn text không đi vào nhánh tool.

Muốn test tool loop, cần một **fake theo kịch bản**: response đầu có tool call hợp lệ, response thứ hai là final assistant answer; kết hợp tool giả có bộ đếm và giới hạn quyền. Không chỉ assert `.content()` là “thành công”; phải assert **tool nào được thực thi**, arguments, ToolContext và số lần thực thi. Chi tiết này là bài kiểm thử tool integration, không phải điều mà fake trả text ở mục 4 tự bao phủ.

## 12. Kết hợp RAG bằng DocumentRetriever giả

Trong một ChatClient có **RetrievalAugmentationAdvisor**, có thể có hai nguồn biến động:

1. ChatModel thật tạo lời đáp không xác định.
2. VectorStore và EmbeddingModel trả Document theo chỉ mục/threshold, có thể thay đổi khi data hoặc model đổi.

Nếu mục tiêu là **kiểm tra tài liệu đã được chèn vào prompt đúng cách**, hãy cô lập **cả hai ranh giới**:

~~~mermaid
flowchart TD
    T["JUnit test"] --> C["ChatClient thật + RAG Advisor thật"]
    C --> R["DocumentRetriever giả"]
    R --> D["Document text cố định + metadata"]
    C --> F["RecordingChatModel"]
    F --> P["Prompt capture"]
    P --> T
~~~

### 12.1. Fake DocumentRetriever không cần VectorStore

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Objects;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;

class RagPromptTest {

    @Test
    void retrievedDocumentIsAddedBeforeFakeModelCall() {
        RecordingChatModel fake = new RecordingChatModel();
        List<Query> queries = new CopyOnWriteArrayList<>();

        DocumentRetriever retriever = query -> {
            queries.add(query);
            return List.of(new Document(
                    "FAKE-DOC-CONTEXT-001: Redis có TTL cấu hình."));
        };

        var rag = RetrievalAugmentationAdvisor.builder()
                .documentRetriever(retriever)
                .build();

        ChatClient client = ChatClient.builder(fake)
                .defaultAdvisors(rag)
                .build();

        client.prompt()
                .user("Tài liệu Redis nói gì về TTL?")
                .call()
                .content();

        assertThat(queries).hasSize(1);
        assertThat(queries.get(0).text())
                .contains("Redis");

        String promptText = fake.recordedPrompts().get(0)
                .getInstructions().stream()
                .map(m -> m.getText())
                .filter(Objects::nonNull)
                .collect(Collectors.joining("\n"));

        assertThat(promptText)
                .contains("FAKE-DOC-CONTEXT-001");
    }
}
~~~

Test này **không kiểm tra vector similarity, EmbeddingModel hoặc filter của database thật**. Nó kiểm tra RAG Advisor nhận một Document cố định và đưa nội dung đó vào Prompt mà ChatModel sẽ thấy. Với kiểm thử quyền tenant, phải test riêng **DocumentRetriever backend/filter** và đảm bảo tài liệu tenant khác không bao giờ được trả.

### 12.2. Nếu RAG dùng QueryTransformer gọi model

Một `RewriteQueryTransformer` hoặc `CompressionQueryTransformer` có thể gọi thêm ChatModel. Khi đó **số Prompt ghi được có thể lớn hơn một request của người dùng**.

Nên tách:

- ChatModel fake A cho **query rewrite** (trả query độc lập cố định);
- DocumentRetriever fake trả Document xác định;
- ChatModel fake B cho **final answer**, ghi Prompt cuối;
- Assertions trên query trước/sau transform và ngữ cảnh cuối.

Nếu dùng **cùng một ChatClient có RAG Advisor để thực hiện query rewrite**, cần kiểm tra tránh vòng lặp gọi chính Advisor. Test có thể phát hiện sự cố bằng counter và hạn mức số call, không đợi treo vô hạn.

### 12.3. VectorStoreChatMemoryAdvisor khác RAG tài liệu

`VectorStoreChatMemoryAdvisor` truy xuất **văn bản hội thoại gần nghĩa** để bổ sung semantic memory, trong khi RetrievalAugmentationAdvisor thường truy xuất **Document kiến thức**. Khi test, hãy đánh dấu nguồn rõ ràng:

~~~text
CHAT-MEMORY-FACT-A: sở thích ví dụ bằng Java
RAG-KNOWLEDGE-DOC-B: quy tắc TTL của Redis
~~~

Kiểm tra cả **Conversation ID filter** của vector memory và **tenant/project filter** của knowledge retriever. Không xem việc xuất hiện marker là bằng chứng filter thật hoạt động nếu retriever đã bị mock để trả marker bất kể quyền.

## 13. Spring AI 2.1: kiểm thử Session Memory với cùng fake

Từ Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` được đánh dấu **deprecated**, dự kiến bị loại bỏ ở 3.0.0. Spring AI khuyến nghị **Session Memory** cho ứng dụng mới. Một session lưu sự kiện theo log và tạo view cho prompt, cho phép quản lý các lượt hội thoại/phản hồi công cụ theo ranh giới rõ hơn.

Điểm tích cực: **RecordingChatModel không phụ thuộc backend memory**, nên có thể dùng lại để test Session Advisor. Chỉ cần thay phần khởi tạo fixture.

### 13.1. Fixture Session Memory thuần Java

Ví dụ cho Spring AI 2.1, cần dependency:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-session-advisor</artifactId>
</dependency>
~~~

Java:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

RecordingChatModel fake = new RecordingChatModel();

SessionService sessions = DefaultSessionService.builder()
        .sessionRepository(
                InMemorySessionRepository.builder().build())
        .build();

ChatClient client = ChatClient.builder(fake)
        .defaultAdvisors(
                SessionAdvisors.builder(sessions).build())
        .build();

String sessionId = "session-test-001";

client.prompt()
        .user("Lượt 1: Tôi đang học Java.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

client.prompt()
        .user("Lượt 2: Chủ đề là gì?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

assertThat(fake.recordedPrompts()).hasSize(2);
assertThat(fake.recordedPrompts().get(1)
        .getInstructions().stream()
        .map(m -> m.getText()).toList())
        .contains("Lượt 1: Tôi đang học Java.");
~~~

Đây là **đoạn code đặt trong test method** có import AssertJ/JUnit phù hợp. Session ID là giá trị test, không phải bằng chứng quyền sở hữu. Session Advisor có thể tạo session khi được dùng lần đầu; với dữ liệu production phải đảm bảo session thuộc actor được xác thực, áp dụng TTL/ACL phù hợp.

### 13.2. Không so sánh Session Memory với MessageWindow chỉ bằng số message

| ChatMemory legacy | Session Memory 2.1 |
|---|---|
| `MessageChatMemoryAdvisor` | `SessionAdvisors.builder(sessionService)` |
| `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(id)` hoặc `MemoryAdvisor.CONVERSATION_ID` |
| `MessageWindowChatMemory.maxMessages` | EventFilter/compaction theo chính sách session |
| `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` |
| `InMemoryChatMemoryRepository` | `InMemorySessionRepository` |
| Lịch sử message theo window | Event log với active view/turn-aware compaction |

Khi chuyển phiên bản, giữ cùng một **bộ câu hỏi kiểm thử về prompt, role, thứ tự, cách ly ID, cancel và tool calls**, nhưng điều chỉnh assertions theo hợp đồng Session Memory thực tế. Không bắt một session lưu event log y hệt danh sách message cũ.

**Quan trọng:** Session Memory 2.1 có hai Advisor (`SessionTurnAdvisor`, `SessionMemoryAdvisor`) do `SessionAdvisors` cấu hình chung. Đừng chỉ tự tạo một Advisor rồi kết luận mọi lifecycle của session đã được ghi, nhất là tool loop và compaction.

## 14. Kiểm thử khi ChatModel gặp lỗi

Fake hữu ích vì có thể chủ động tạo lỗi ở thời điểm cố định. Với Mockito:

~~~java
ChatModel model = mock(ChatModel.class, CALLS_REAL_METHODS);
when(model.call(any(Prompt.class)))
        .thenThrow(new IllegalStateException(
                "synthetic model failure"));
~~~

Sau đó gọi ChatClient/Memory Advisor để quan sát:

1. Exception có được báo tới caller ở dạng hợp đồng phù hợp không?
2. UserMessage có được lưu trước lỗi hay không?
3. AssistantMessage có bị lưu như một final answer dù model thất bại không?
4. Các lượt sau có nhìn thấy thông điệp lỗi/partial ngoài ý muốn không?
5. Retry có gọi `ChatModel.call(Prompt)` nhiều lần và có làm memory trùng không?

**Không mặc định** mọi Spring AI version và mọi Advisor có cùng chính sách ghi khi lỗi. Hãy assert trạng thái cụ thể sau khi chạy test và ghi lại baseline của version đang dùng. Nếu một test chỉ kiểm tra exception mà không đọc lại repository, nó có thể bỏ sót một **side effect lưu memory**.

### 14.1. Kiểm thử retry bằng counter

Một fake có thể lập trình “lần đầu lỗi, lần hai thành công” bằng `AtomicInteger`:

~~~java
AtomicInteger attempts = new AtomicInteger();

ChatModel flaky = mock(ChatModel.class, CALLS_REAL_METHODS);
when(flaky.call(any(Prompt.class))).thenAnswer(invocation -> {
    if (attempts.incrementAndGet() == 1) {
        throw new IllegalStateException("synthetic transient failure");
    }
    return new ChatResponse(List.of(
            new Generation(new AssistantMessage("RETRY-OK"))));
});
~~~

**Giới hạn:** fake chỉ mô phỏng lỗi, không tạo chính sách retry. Nếu pipeline chưa cấu hình retry, gọi một lần sẽ thất bại đúng như lập trình. Chỉ đưa retry vào khi cần kiểm tra **một Retry Advisor hoặc service retry thật**, và phải giới hạn số lần, deadline, backoff và side effect.

Đặc biệt, retry toàn bộ hội thoại sau khi model đã phát text partial có thể tăng chi phí và làm sai lịch sử. Fake có thể tái hiện điều đó mà không tốn token.

## 15. Kiểm thử đồng thời: Prompt capture không tự tạo thứ tự nghiệp vụ

Một ChatMemoryRepository có thể dùng `ConcurrentHashMap` an toàn luồng nhưng cả chuỗi **đọc–sửa–ghi** của hai lượt AI không tự nhiên trở thành nguyên tử. Hai request cùng ID có thể đọc chung một history snapshot rồi hoàn tất theo thứ tự khác nhau.

### 15.1. Vì sao không assert thứ tự khi chạy hai thread ngẫu nhiên?

~~~text
Thread A: đọc history → gọi fake A → ghi response A
Thread B: đọc history → gọi fake B → ghi response B
~~~

Nếu hai thread chạy đồng thời, việc nào đến trước còn phụ thuộc scheduler. Một test kỳ vọng “A chắc chắn xuất hiện trước B” chỉ vì bạn gọi `executor.submit(A)` trước `submit(B)` sẽ gây flaky test.

Muốn kiểm tra một race:

- dùng `CountDownLatch` hoặc `CyclicBarrier` để chặn ở điểm xác định;
- cho fake model chờ tới khi cả hai request đã nhận Prompt;
- ghi lại snapshot message của mỗi prompt;
- thả cho B hoàn tất trước A rồi kiểm tra repository;
- so sánh với **invariant đã định**: không lost update, không duplicate final, hoặc detect stale snapshot.

Không tạo một fake model tự lock từng request trừ khi ứng dụng thật có chính sách serialize turns: fake có thể vô tình **che lấp race** của Memory Advisor.

### 15.2. Trạng thái riêng theo test hoặc theo attempt

Nếu fake có biến:

~~~java
private int numberOfCalls;
~~~

thì tăng biến này từ nhiều thread không an toàn. Dùng `AtomicInteger` để đếm, `CopyOnWriteArrayList` để capture, hoặc snapshot hóa state dưới khóa được kiểm soát. Tuy vậy, **test double thread-safe** chỉ bảo đảm ghi lại được số lần gọi; **nó không tự làm repository có transaction**.

### 15.3. Không thay thế integration test JDBC/Redis

Fake ChatModel kết hợp **repository thật ở Testcontainers** có thể kiểm tra concurrency ở storage mà vẫn không gọi dịch vụ LLM. Ví dụ:

~~~text
Testcontainers PostgreSQL/Redis thật
  + ChatMemoryRepository thật
  + MessageWindowChatMemory / SessionService thật
  + ChatClient thật + RecordingChatModel
  -> kiểm tra thứ tự, transaction, phục hồi, TTL, query
~~~

Đây là **integration test với kho lưu trữ**, không còn là unit test thuần RAM, nhưng vẫn không phụ thuộc nhà cung cấp model. Nếu không cần kiểm tra persistence, dùng InMemory repository cho nhanh.

## 16. Bảo mật khi ghi lại prompt trong test

Prompt có thể chứa system instruction, lịch sử chat, retrieved Document, thông tin cá nhân, tool output hoặc thông tin bí mật. Một fake test có thể ghi lại Prompt rất chi tiết — điều này hữu ích, nhưng cũng tạo nguy cơ lộ dữ liệu qua **test logs, JUnit report hoặc CI artifacts**.

Quy tắc:

1. Dùng **dữ liệu giả** (`USER-A-MARKER`, `DOC-TENANT-A`), không copy transcript production vào fixture.
2. Không dùng `System.out.println(prompt)` để debug trên CI.
3. Assert vai trò/text/metadata cần thiết thay vì snapshot toàn bộ prompt ngoài ý muốn.
4. Không đưa API key, JWT, password hoặc nguyên tool credential vào fake `Prompt` để test.
5. Khi cần golden prompt snapshot, **xóa/che thông tin nhạy cảm** và quản lý file snapshot theo quy trình review.
6. Kiểm thử quyền **trước khi ChatClient được gọi**, không mặc định memory ID là một access token.
7. Nếu test chứa thông tin nhạy cảm giả lập, đánh dấu rõ chỉ dùng cho kiểm thử; tách khỏi vector index dùng chung.

**Fake model không có nghĩa pipeline không bao giờ gọi mạng.** Một Advisor tự triển khai, EmbeddingModel thật, retriever HTTP, tool callback hoặc một query transformer dùng ChatClient khác vẫn có thể gọi dịch vụ bên ngoài. Muốn test hoàn toàn offline, phải kiểm soát **toàn bộ những ranh giới I/O** đó, không chỉ thay ChatModel cuối.

## 17. Các tầng kiểm thử cần kết hợp

| Tầng | Fake thành phần nào? | Thành phần thật | Phát hiện được |
|---|---|---|---|
| **Pure unit test** | Model, mọi I/O ngoài | Service logic | Logic quyết định/tham số |
| **ChatClient + Advisor test** | ChatModel | ChatClient, Memory Advisor, memory RAM | Prompt role/history/window |
| **RAG prompt test** | ChatModel + DocumentRetriever | RAG Advisor | Document augmentation, query routing |
| **Repository integration** | ChatModel | ChatClient, Advisor, JDBC/Redis test | Persistence, transaction, backend behavior |
| **Spring context test** | ChatModel bean | Boot config, security/filter, Advisor beans | Bean wiring, qualifiers, properties |
| **Provider contract test** | Không | Provider sandbox/LLM và adapter | SDK payload, auth, provider semantics |
| **LLM evaluation** | Không hoặc có một model chấm riêng | Prompt/model thực, dataset và evaluator | Relevance, grounding, hallucination, wording |

**Fake prompt test không thay thế LLM evaluation.** Ngược lại, evaluation với model thật không tự chứng minh tenant isolation hoặc Memory Advisor đã giữ role chính xác. Hai nhóm test bổ sung nhau.

## 18. Checklist thiết kế test prompt đáng tin cậy

### 18.1. Trước khi viết test

1. Xác định **đối tượng thật cần kiểm tra**: Memory Advisor, Session Advisor, RAG Advisor, ChatClient builder hay service?
2. Quyết định **cần một fake model hay mock bằng Mockito**.
3. Chọn **boundary I/O** sẽ giả lập: model, retriever, embedding, tool, clock, repository.
4. Chọn **dữ liệu giả** ngắn nhưng có marker duy nhất theo conversation/tenant.
5. Viết **invariant có thể quan sát**: role, history, ordering, isolation, window, filter hay số lần thực thi.
6. Nếu cần test lịch sử nhiều lượt, tạo fixture **không rò rỉ trạng thái giữa các test**.
7. Kiểm tra phiên bản Spring AI; dùng ChatMemory legacy hay Session Memory 2.1 theo API dự án.

### 18.2. Trong khi viết test

| Điều cần làm | Tránh |
|---|---|
| Kiểm tra `Prompt.getInstructions()` | Chỉ so sánh `.content()` của fake |
| Assert role bằng `MessageType` | Ghép tất cả message vào một chuỗi rồi bỏ qua role |
| Dùng `containsSubsequence` hoặc vị trí đã rõ | Phụ thuộc vào `toString()`/format nội bộ |
| Tạo fake response có `Generation` hợp lệ | Trả `null` hoặc một chuỗi khác kiểu `ChatResponse` |
| Kiểm tra isolation với hai conversation ID | Chỉ thử một ID và kết luận multi-tenant safe |
| Kiểm tra memory `get` và Prompt | Chỉ kiểm tra repository hoặc chỉ kiểm tra fake |
| Đếm call/subscription thật | Mặc định một HTTP request = một ChatModel call |
| Tạo exception/stream có điều khiển | Dựa vào mạng chập chờn để “may ra” test lỗi |
| Chọn scope chính xác của fake | Mock cả Advisor khiến test không còn ý nghĩa |
| Giữ dữ liệu test không nhạy cảm | Dump prompt thật ra stdout/CI |

### 18.3. Sau khi test pass

Đặt câu hỏi: **Nếu Memory Advisor bị bỏ đi hoàn toàn, test này có fail không?**

Nếu câu trả lời là **không**, test có thể chỉ đang kiểm tra fake trả đúng constant. Hãy thêm assert rằng lượt hai **có** UserMessage/AssistantMessage của lượt một, hoặc một test có dữ liệu khác biệt theo conversation ID. Đây là cách thực tế để đánh giá **sức phát hiện lỗi** của test.

Một phép thử hồi quy khác: tạm thời **đổi conversation ID ở lượt thứ hai**. Test history phải fail theo cách có ý nghĩa, vì memory không còn thuộc ID ban đầu. Không sửa code production chỉ để “làm test xanh”.

## 19. Ma trận kiểm thử gợi ý cho module SPRING_AI_MEMORY_ADVISORS

| Mục tiêu | Fixture | Assertion cốt lõi |
|---|---|---|
| ChatClient không có Memory Advisor | RecordingChatModel | Prompt chỉ có message do request gửi và các defaults hợp lệ |
| Một lượt có Memory Advisor | MemoryTestFixture | USER hiện tại đến model, response giả được xử lý |
| Hai lượt cùng ID | MemoryTestFixture | Lượt hai có USER/ASSISTANT từ lượt một |
| Hai ID khác nhau | MemoryTestFixture | Không có marker của A trong Prompt B |
| Thiếu ID | ChatClient + Memory Advisor | Bị từ chối thay vì gộp history mặc định |
| System policy | ChatClient.defaultSystem | SYSTEM vẫn là SYSTEM, không bị thay bằng USER |
| Message window | maxMessages nhỏ, nhiều lượt | Lượt quá cũ ra khỏi view, không kết luận TTL |
| Session Memory 2.1 | InMemorySessionRepository | Lượt sau có active view phù hợp |
| RAG Document augmentation | Fake DocumentRetriever | Marker Document xuất hiện trong Prompt |
| RAG ACL | Retriever/vector test thật | Document tenant khác **không được trả** |
| Semantic memory | Vector adapter giả + scope | Đúng fact theo conversation/tenant, không tự sinh quyền |
| Streaming | Flux.defer + StepVerifier | Subscription/complete/cancel/error |
| Retry | Fake lỗi rồi thành công | Attempt count, memory side effects và giới hạn |
| Tool calling | Fake tool call + tool có spy | Chỉ tool được cấp quyền chạy; arguments/side effect đúng |
| Concurrency | Latches + repository test | Không lost update hoặc conflict được báo rõ |
| TTL và cleanup | Clock giả + repository | Sau hạn không còn quyền truy xuất/ghi |
| Revoke quyền | Fake model chậm + ACL test | Quyền được kiểm tra ở điểm tool/backend thực thi |

**Không nhất thiết chạy mọi test trên mỗi commit.** Nên có **test offline nhanh** cho phần lớn logic, **integration test có backend thật** cho storage và ACL, và một **bộ evaluation LLM nhỏ** chạy khi cần kiểm tra thay đổi prompt/model hoặc trước phát hành.

## 20. Lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách khắc phục |
|---|---|---|
| Test pass dù gỡ Memory Advisor | Chỉ assert phản hồi constant của fake | Assert Prompt lượt hai và memory state |
| ChatClient trả `null` hoặc NPE | Mockito mock chưa stub `call(Prompt)` | Trả `ChatResponse` hợp lệ |
| Model fake không hỗ trợ streaming | Chỉ implement `call`, `stream` dùng default unsupported | Override `stream(Prompt)` |
| Test đôi lúc thiếu message | Dùng shared fixture, concurrency không kiểm soát | Fixture riêng, latch/synchronization có chủ đích |
| Lịch sử hai test trộn nhau | Shared repository hoặc một conversation ID chung | Reset state, ID khác nhau, lifecycle test rõ |
| USER/ASSISTANT sai role nhưng test vẫn pass | So sánh một chuỗi text nối từ mọi role | Assert `MessageType` và vị trí |
| Test chờ mạng dù đã fake ChatModel | Advisor/retriever/tool còn dùng HTTP hoặc LLM riêng | Cô lập tất cả I/O boundaries liên quan |
| Unit test phụ thuộc API key | Auto-config khởi tạo provider thật | Pure JUnit hoặc test bean fake, không load starter không cần |
| Lỗi “missing conversation id” | Chưa truyền advisor context | Dùng ID server sinh và `ChatMemory.CONVERSATION_ID`/session key |
| Prompt có hai bản lịch sử | Đăng ký Memory Advisor hai lần hoặc tool loop cấu hình sai | Kiểm tra Advisor chain, version, order |
| Kiểm tra số message cố định bị vỡ | Chính sách System/TOOL/window khác nhau | Assert invariants và đọc tài liệu version |
| RAG test không có tài liệu | Retriever fake trả list rỗng | Cung cấp Document fixture hoặc test empty-context riêng |
| RAG test pass nhưng production lộ tenant | Fake retriever không kiểm tra ACL | Backend/vector integration test với filter thật |
| StepVerifier treo | Flux.never không có timeout/cancel | `thenCancel()` hoặc giới hạn tín hiệu |
| Retry làm tăng số lần gọi | Resubscribe nguồn lạnh hoặc advisor retry | Đo attempt, áp dụng idempotency và policy |
| `verify(model).call(...)` fail vì nhiều call | Query rewrite, tool loop, retry có gọi thêm model | Capture tất cả và phân loại theo mục đích |
| Golden prompt snapshot đổi khi nâng version | Format/metadata thay đổi không ảnh hưởng nghiệp vụ | Assert role/text/metadata cần thiết |
| Test kết luận “LLM hiểu câu hỏi” | Fake luôn trả một câu constant | Tách evaluation model thật |
| Prompt bị in đầy đủ vào CI log | Debug bằng `toString()` | Dùng dữ liệu giả và assert cấu trúc |

## 21. Bài thực hành

### Bài 1 — Viết RecordingChatModel

Tự tạo class `RecordingChatModel` có `call(Prompt)`, `stream(Prompt)`, lưu các Prompt đã nhận và trả phản hồi cố định. Không phụ thuộc OpenAI/Ollama/provider.

**Tiêu chí đạt:** `ChatClient.builder(fake)` có thể gọi `.call().content()`; số Prompt ghi lại đúng số lần gọi và không có kết nối mạng.

### Bài 2 — Kiểm tra role SYSTEM/USER

Đặt defaultSystem cho ChatClient và gửi hai câu User. Đọc Prompt để kiểm tra **SystemMessage có vai trò SYSTEM**, UserMessage có vai trò USER và không bị nhập thành một chuỗi.

**Tiêu chí đạt:** test fail nếu SystemMessage bị xóa, đổi role hoặc user text sai.

### Bài 3 — Hai lượt ChatMemory

Dùng MemoryTestFixture với `maxMessages=20`. Gửi `U1` rồi `U2` cùng ID. Kiểm tra lần gọi model thứ hai có `U1`, `A1` và `U2`.

**Tiêu chí đạt:** test vẫn chạy nếu fake luôn trả `A1`; không cần model “nhớ” thật.

### Bài 4 — Tách hai cuộc hội thoại

Tạo conversation-A với marker `ONLY-A-221`; gửi câu vào conversation-B. Kiểm tra Prompt của B **không chứa marker của A**.

**Tiêu chí đạt:** có negative assertion bảo vệ cách ly ID, không chỉ kiểm tra câu hỏi B xuất hiện.

### Bài 5 — Cửa sổ giới hạn message

Tạo `MessageWindowChatMemory` maxMessages nhỏ và gửi sáu lượt. Đánh dấu `QUESTION-1` và `QUESTION-6`.

**Tiêu chí đạt:** câu cũ được loại khỏi window/prompt theo hợp đồng, câu mới vẫn còn; biết phân biệt cửa sổ message với TTL/prompt token budget.

### Bài 6 — Mockito ArgumentCaptor

Không viết RecordingChatModel, dùng Mockito mock ChatModel và `ArgumentCaptor<Prompt>`. Stub `call(Prompt)` trả `ChatResponse` hợp lệ.

**Tiêu chí đạt:** verify được model nhận đúng Prompt; biết khi nào Mockito ngắn hơn fake viết tay.

### Bài 7 — Streaming

Sử dụng fake `Flux.defer` và StepVerifier. Kiểm tra **trước subscribe chưa record streaming**, sau subscribe có Prompt và text tổng hợp đúng. Subscribe hai lần để so sánh counter.

**Tiêu chí đạt:** giải thích vì sao một cold Publisher có thể chạy lại upstream và ảnh hưởng memory/cost.

### Bài 8 — Lỗi, hủy và retry

Tạo fake stream phát một chunk rồi lỗi; một fake stream không kết thúc để test cancel. Cắm Memory Advisor thật và đọc repository sau từng kịch bản.

**Tiêu chí đạt:** không nhầm `onComplete` với `cancel`, đo số attempt và không tự suy ra response đã lưu trọn vẹn khi lỗi.

### Bài 9 — RAG không cần VectorStore

Tạo `DocumentRetriever` fake trả một Document chứa marker `RAG-TEST-001`; nối RetrievalAugmentationAdvisor vào ChatClient dùng RecordingChatModel.

**Tiêu chí đạt:** marker xuất hiện trong Prompt của fake, nhưng nhóm học biết đây **không phải bài test ACL/similarity của vector database thật**.

### Bài 10 — Kiểm thử Session Memory 2.1

Dùng `DefaultSessionService`, `InMemorySessionRepository` và `SessionAdvisors` để thay legacy fixture. Chạy lại hai lượt cùng session ID và hai lượt khác session ID.

**Tiêu chí đạt:** khẳng định active view đúng, biết phân biệt SessionEvent log với MessageWindow.

### Bài 11 — Test security và thay đổi quyền

Tạo service kiểm tra owner/tenant trước khi ChatClient được gọi. Cho actor B cố dùng conversation ID của actor A.

**Tiêu chí đạt:** request bị từ chối **trước khi** fake ChatModel ghi Prompt mới; không đưa dữ liệu A vào model của B.

### Bài 12 — Phân cấp bộ test của dự án

Thiết kế ba nhóm: offline prompt tests, repository integration tests, LLM evaluation tests. Ghi rõ nhóm nào cần network, API key, database thật và dữ liệu test.

**Tiêu chí đạt:** test chạy thường xuyên không cần LLM; evaluation được dùng cho chất lượng câu trả lời, không thay kiểm tra quyền/Prompt.

## 22. Câu hỏi tự kiểm tra

1. Vì sao kiểm tra Prompt quan trọng hơn kiểm tra text trả về trong bài học về Memory Advisor?
2. Fake ChatModel khác API LLM thật ở điểm nào?
3. `ChatModel.call(Prompt)` và `stream(Prompt)` khác nhau về kiểu dữ liệu trả về ra sao?
4. `ChatResponse` cần có cấu trúc gì để `ChatClient.call().content()` đọc được?
5. Vì sao một fake không nên tự lấy ChatMemory rồi thêm history?
6. `Prompt.getInstructions()` cho biết điều gì mà `ChatMemory.get(id)` chưa chứng minh?
7. Làm sao assert UserMessage và AssistantMessage có role đúng?
8. Vì sao so sánh toàn bộ `Prompt.toString()` thường là lựa chọn kém bền vững?
9. Test hai lượt cùng conversation ID nên quan sát những message nào ở lượt hai?
10. Test hai conversation ID phải có negative assertion nào?
11. Memory window giới hạn message có đồng nghĩa TTL hay giới hạn token không?
12. Vì sao nên tạo một repository test mới cho từng test method?
13. Mockito ArgumentCaptor có ưu thế gì so với fake trong test một lời gọi?
14. Khi nào cần `CALLS_REAL_METHODS` hoặc stub options trên ChatModel mock?
15. `Flux.defer` liên quan thế nào đến thời điểm fake record một streaming Prompt?
16. Nếu cùng cold Flux bị subscribe hai lần, fake có thể ghi mấy Prompt?
17. `StepVerifier.thenCancel()` kiểm tra signal gì, và nó chưa kiểm tra điều gì về ChatMemory?
18. Vì sao một test trả lời đúng nhờ fake không chứng minh model thật không hallucinate?
19. Khi dùng RetrievalAugmentationAdvisor, nên fake những ranh giới nào để kiểm tra riêng prompt augmentation?
20. Vì sao fake DocumentRetriever không đủ chứng minh một metadata filter thực sự an toàn?
21. Query rewrite có thể khiến một ChatClient request có bao nhiêu model calls?
22. Spring AI 2.1 khuyến nghị cơ chế memory nào cho dự án mới?
23. Vì sao test đồng thời cần latch hoặc dữ liệu điều khiển thay vì dựa may rủi?
24. Tại sao thay ChatModel không có nghĩa một pipeline chắc chắn không gọi network?
25. Việc log toàn bộ Prompt trên CI có thể lộ những loại dữ liệu nào?

## 23. Tổng kết

**Một ChatModel giả cho phép kiểm tra trực tiếp cấu trúc Prompt mà không cần gọi dịch vụ LLM.** Thiết kế hữu ích nhất là giữ **ChatClient và Memory Advisor thật**, dùng repository RAM/test backend để quản lý lịch sử, và đưa **RecordingChatModel** vào ranh giới model. Fake ghi Prompt rồi trả **ChatResponse có Generation/AssistantMessage xác định**, nhờ đó unit test có thể kiểm tra USER/ASSISTANT/SYSTEM, lịch sử nhiều lượt, thứ tự, message window và cách ly conversation ID một cách nhanh, ổn định và không tốn token.

Với **Mockito**, dùng ArgumentCaptor khi chỉ cần ghi nhận một vài Prompt; với **Reactor streaming**, fake cần implement `stream(Prompt)` và dùng StepVerifier để kiểm tra lifecycle. Với **RAG**, thêm fake DocumentRetriever để test augmentation; với **Session Memory 2.1**, giữ nguyên fake model và thay fixture session tương ứng. Đừng coi test offline là bằng chứng về chất lượng câu trả lời LLM thật, độ chính xác của vector search, giao thức provider hoặc authorization của backend khi những ranh giới đó đã bị mock.

**Chiến lược tốt:** phần lớn regression chạy offline và assert trực tiếp các bất biến prompt/memory; các test database thật xử lý persistence, concurrency và quyền; các evaluation có kiểm soát xử lý chất lượng sinh ngôn ngữ. Như vậy, một thay đổi nhỏ trong Advisor hoặc cấu hình conversation ID có thể bị phát hiện sớm mà không cần phụ thuộc mạng hoặc phí LLM.

### Tài liệu tham khảo

- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): interface `ChatModel`, `Prompt`, `ChatResponse`, synchronous/streaming calls.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): tạo ChatClient, `call()`, `stream()` và API Advisor.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): MessageChatMemoryAdvisor, MessageWindowChatMemory, repository và hướng thay thế Session Memory.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): SessionService, InMemorySessionRepository, SessionAdvisors và active view.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): ánh xạ ChatMemory legacy sang Session Memory.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): thứ tự thực thi, context và chức năng của các Advisor.
- [Spring AI — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): RetrievalAugmentationAdvisor, DocumentRetriever, query transformation và Document augmentation.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluation về độ phù hợp, groundedness/fact checking; khác với test prompt dùng fake.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier`, test Publisher hoàn tất/lỗi/hủy.
- [Mockito — ArgumentCaptor](https://site.mockito.org/): capture đối số và xác minh tương tác trong unit test.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): tổ chức test và assertions với Jupiter.




