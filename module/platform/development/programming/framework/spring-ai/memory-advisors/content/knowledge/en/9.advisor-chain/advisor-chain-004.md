# ChatClientRequest, ChatClientResponse và dữ liệu ngữ cảnh dùng chung

> **Chương:** Chuỗi Advisor  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi:** Cơ chế truyền yêu cầu, phản hồi và `context` giữa các Advisor của `ChatClient` trong Spring AI; liên hệ với `ChatMemory`, `ChatMemoryRepository`, truy xuất ngữ nghĩa qua `VectorStore` và các yêu cầu về riêng tư, chi phí, tính nhất quán.

## 1. Vì sao cần hiểu request, response và context?

Một trợ lý học Java thường làm nhiều công việc quanh mỗi lần gọi mô hình:

- Xác định **mã hội thoại** để truy xuất lịch sử gần đây từ `ChatMemory`.
- Truy xuất tài liệu học phù hợp thông qua một Advisor dùng `VectorStore`.
- Ghi nhận thời gian hoặc nhãn đo lường mà không để dữ liệu nội bộ lọt vào prompt.
- Kiểm soát dữ liệu người dùng được truy cập và trả về cho đúng đối tượng.
- Có thể kết thúc sớm nếu một điều kiện nghiệp vụ không được đáp ứng.

Những bước này không nhất thiết thuộc cùng một lớp Java. Spring AI cho phép ghép nhiều **Advisor** thành chuỗi; mỗi Advisor có thể quan sát hoặc điều chỉnh yêu cầu trước khi gọi bước tiếp theo, sau đó quan sát hoặc điều chỉnh phản hồi.

Hai đối tượng di chuyển qua chuỗi là:

- **`ChatClientRequest`**: mang `Prompt` và bản đồ `context`.
- **`ChatClientResponse`**: mang `ChatResponse` và bản đồ `context` được truyền theo quá trình xử lý.

Điểm học thuật quan trọng: **`context` là kênh thông tin nghiệp vụ/kỹ thuật giữa các Advisor; nó không tự biến thành nội dung gửi vào mô hình**. Chỉ khi một Advisor chủ động chuyển thông tin từ `context` sang `Prompt`, mô hình mới nhận phần thông tin đó.

### Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân biệt `ChatClientRequest` với `ChatClientResponse` và các đối tượng mà chúng chứa.
2. Trình bày cách một yêu cầu đi xuống chuỗi Advisor và phản hồi quay lên theo thứ tự ngược.
3. Hiểu cách truyền tham số `context` từ `ChatClient.prompt().advisors(...)`.
4. Viết Advisor dùng `request.mutate()` và `response.mutate()` để tạo bản đã điều chỉnh.
5. Chia sẻ một giá trị do Advisor đầu tiên tạo để Advisor phía sau và luồng phản hồi sử dụng.
6. Nhận ra ranh giới giữa `context`, `Prompt`, `ChatMemoryRepository`, `VectorStore` và `Reactor Context`.
7. Xử lý các điểm cần lưu ý khi có stream, tool calling, nhiều yêu cầu song song và dữ liệu nhạy cảm.

## 2. Vị trí trong vòng đời ChatClient

Một Advisor triển khai `CallAdvisor` cho kiểu gọi đồng bộ hoặc `StreamAdvisor` cho luồng phản hồi. Spring AI tạo chuỗi theo thứ tự ưu tiên của các Advisor đã đăng ký. Phần tử cuối của chuỗi chịu trách nhiệm gọi `ChatModel`.

~~~mermaid
flowchart TD
    A["Ứng dụng gọi ChatClient.prompt(...)"]
    B["Tạo ChatClientRequest<br/>Prompt + context"]
    C["Advisor A: kiểm tra / bổ sung dữ liệu"]
    D["Advisor B: dùng context, tùy chỉnh prompt"]
    E["Advisor C: truy xuất bộ nhớ hoặc tài liệu"]
    F["Advisor cuối: gọi ChatModel"]
    G["ChatClientResponse<br/>ChatResponse + context"]
    H["Advisor C: xử lý phản hồi"]
    I["Advisor B: xử lý phản hồi"]
    J["Advisor A: xử lý phản hồi"]
    K["Ứng dụng nhận kết quả"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J --> K
~~~

Giả sử A có `getOrder() = -200`, B có `getOrder() = -100` và C có `getOrder() = 0`:

~~~text
Chiều đi:   ChatClient -> A.before -> B.before -> C.before -> ChatModel
Chiều về:   ChatModel -> C.after -> B.after -> A.after -> ChatClient
~~~

Giá trị order **nhỏ hơn chạy sớm hơn** khi xử lý yêu cầu. Ở chiều phản hồi, Advisor ngoài cùng nhận kết quả cuối cùng. Nếu hai Advisor có cùng order, **không được dựa vào một thứ tự ngầm định**; đặt order riêng khi tính đúng đắn phụ thuộc thứ tự.

Đây là mô hình logic của chuỗi. Trong Spring AI hiện đại, các Advisor như `ToolCallingAdvisor` hoặc Advisor validation có thể **gọi phần chuỗi bên trong nhiều lần**; vì vậy không phải mọi Advisor đều chỉ chạy đúng một lần trên mỗi yêu cầu từ người dùng.

## 3. ChatClientRequest: dữ liệu đi vào chuỗi

Theo Javadoc Spring AI 2.1.0, `ChatClientRequest` nằm trong package **`org.springframework.ai.chat.client`** và là một Java `record` có hai thành phần:

~~~java
// Chữ ký tóm lược để học, không cần tự khai báo record này:
public record ChatClientRequest(
        Prompt prompt,
        Map<String, Object> context) {
}
~~~

Các accessor được dùng:

~~~java
Prompt prompt = request.prompt();
Map<String, Object> context = request.context();
~~~

> Một số phiên bản Java/Spring AI sử dụng annotation nullable trên kiểu giá trị của context; ở mức học tập, hãy xem `context` là `Map<String, Object>` và luôn kiểm tra giá trị lấy ra trước khi ép kiểu.

### 3.1. Thành phần prompt

`Prompt` đại diện cho thông tin sẽ được chuẩn bị để gửi đến `ChatModel`, có thể bao gồm:

- System message: chỉ dẫn cấp ứng dụng.
- User message: yêu cầu của người dùng.
- Các Assistant/Tool message được cung cấp thêm, nếu có.
- Tùy chọn mô hình hoặc cấu hình liên quan đến yêu cầu.

Ví dụ:

~~~java
String answer = chatClient.prompt()
        .system("Bạn là gia sư Spring AI. Trả lời bằng tiếng Việt.")
        .user("Giải thích ChatMemoryRepository")
        .call()
        .content();
~~~

Trên đường qua Advisor, request có thể được bổ sung lịch sử từ `ChatMemory`, tài liệu từ RAG, hoặc các chỉ dẫn được ứng dụng cho phép. Vì vậy, `request.prompt()` ở Advisor A **có thể khác** `request.prompt()` ở Advisor B nếu A đã tạo một yêu cầu mới và chuyển tiếp nó.

### 3.2. Thành phần context

`context` là bản đồ khóa–giá trị dành cho chuỗi Advisor:

~~~text
context
  "chat_memory_conversation_id" : "course-42"
  "lesson.request.category"     : "memory"
  "lesson.trace.startedNanos"   : 123456789L
~~~

Những khóa trên minh họa hai loại:

- Khóa theo **hợp đồng của Spring AI**, ví dụ `MemoryAdvisor.CONVERSATION_ID` được Memory Advisor đọc để xác định đúng hội thoại.
- Khóa **do ứng dụng tự đặt**, nên có namespace rõ ràng như `lesson.trace.startedNanos` để tránh va chạm với key của thư viện hoặc Advisor khác.

**Không gửi bí mật chỉ vì có chỗ đặt trong context.** Context vẫn tồn tại trong bộ nhớ ứng dụng và có thể bị lộ qua log, tracing hoặc xử lý sai. Nên giới hạn ở dữ liệu thật sự cần thiết, không lưu raw token truy cập, password hay cả hồ sơ cá nhân vào đó.

### 3.3. Request không nên được sửa bằng phép put trực tiếp

Một cách viết cần tránh:

~~~java
// Tránh giả định map là mutable hoặc thao tác này
// sẽ được mọi phiên bản/Advisor quan sát đúng:
request.context().put("lesson.trace.status", "checked");
~~~

Hãy dùng API `mutate()` và builder:

~~~java
ChatClientRequest updated = request.mutate()
        .context("lesson.trace.status", "checked")
        .build();

ChatClientResponse response = chain.nextCall(updated);
~~~

`mutate()` cho phép xây dựng **bản request đã điều chỉnh**. Muốn Advisor phía sau nhận thay đổi, phải **chuyển chính bản `updated`** vào `nextCall(updated)`.

Nếu chỉ tạo bản mới rồi gọi `chain.nextCall(request)` với bản cũ, Advisor kế tiếp sẽ không nhận giá trị bạn muốn bổ sung.

## 4. ChatClientResponse: dữ liệu quay về qua chuỗi

`ChatClientResponse` cũng nằm trong **`org.springframework.ai.chat.client`**. Javadoc biểu diễn dưới dạng một Java record với hai thành phần:

~~~java
// Chữ ký tóm lược:
public record ChatClientResponse(
        ChatResponse chatResponse,
        Map<String, Object> context) {
}
~~~

Các accessor:

~~~java
ChatResponse response = chatClientResponse.chatResponse();
Map<String, Object> context = chatClientResponse.context();
~~~

`chatResponse()` có thể **null** theo hợp đồng API. Vì vậy, một Advisor tùy chỉnh không nên lập tức dereference giá trị này. Với trường hợp trả lời được cung cấp bởi cache, guardrail hoặc một Advisor dừng chuỗi, hãy xem chính phản hồi thực tế mà Advisor đó trả về.

### 4.1. ChatResponse khác ChatClientResponse

| Kiểu | Vai trò |
| --- | --- |
| `ChatResponse` | Phản hồi ở tầng mô hình, gồm các generation/result và metadata tương ứng. |
| `ChatClientResponse` | Kết quả đi qua chuỗi ChatClient: **`ChatResponse` + `context`**. |
| `String` từ `.call().content()` | Nội dung văn bản thuận tiện cho ứng dụng; không giữ trực tiếp toàn bộ context và metadata. |
| `ChatClientResponse` từ `.call().chatClientResponse()` | Cho ứng dụng đọc cả dữ liệu mô hình và thông tin context của chuỗi. |

Ví dụ:

~~~java
ChatClientResponse result = chatClient.prompt()
        .user("Xin chào")
        .call()
        .chatClientResponse();

Object duration = result.context()
        .get("lesson.metrics.elapsedMs");

ChatResponse modelResponse = result.chatResponse();
if (modelResponse != null) {
    // Xử lý metadata mô hình theo nhu cầu nghiệp vụ.
}
~~~

Việc lấy `.chatClientResponse()` chỉ có ý nghĩa khi ứng dụng cần thông tin chi tiết của chuỗi. Phần lớn endpoint chat thông thường có thể chỉ cần `.content()`.

### 4.2. Điều chỉnh phản hồi

Tương tự request, có thể dùng:

~~~java
ChatClientResponse annotated = response.mutate()
        .context("lesson.audit.outcome", "completed")
        .build();

return annotated;
~~~

Một Advisor nằm bên ngoài có thể đọc key `lesson.audit.outcome` khi phản hồi đi ngược lên chuỗi; ứng dụng cũng có thể đọc từ `.call().chatClientResponse().context()`.

Không nên sửa nội dung response chỉ để chuyển trạng thái kỹ thuật. Context là kênh phù hợp cho một dấu đo lường hoặc trạng thái nội bộ, còn câu trả lời gửi người dùng phải được xử lý theo hợp đồng sản phẩm.

## 5. Shared context: chia sẻ dữ liệu theo từng lần gọi

Một cuộc trò chuyện được hỏi hai lượt:

~~~text
Lượt 1: ChatClientRequest(context A) -> Advisors -> ChatClientResponse(context A)
Lượt 2: ChatClientRequest(context B) -> Advisors -> ChatClientResponse(context B)
~~~

**Context A và context B là dữ liệu thuộc các lần gọi riêng biệt**. Nó không tự trở thành kho lưu trữ lịch sử và không tự đồng bộ giữa các lượt hỏi.

Khi tài liệu gọi đó là **shared context**, cần hiểu là **các Advisor trong cùng quy trình xử lý có thể truyền và đọc các khóa context**. Không được hiểu rằng ứng dụng có một bản đồ toàn cục được chia sẻ an toàn giữa mọi request, mọi người dùng và mọi tiến trình.

Trong Spring AI, `ChatClient` tạo context từ các giá trị của lần gọi, bao gồm tham số cung cấp qua `advisors(...)` và thông tin nội bộ. Mỗi Advisor có thể giữ nguyên hoặc thay đổi context trong request được chuyển tiếp, và các dữ liệu thích hợp quay trở lại cùng phản hồi.

### 5.1. Gửi tham số vào context từ ứng dụng

~~~java
String conversationId = "lesson-42";
String course = "spring-ai";

ChatClientResponse response = chatClient.prompt()
        .user("Nhắc lại chủ đề tôi đã chọn")
        .advisors(spec -> spec
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId)
                .param("lesson.course", course))
        .call()
        .chatClientResponse();
~~~

`MemoryAdvisor.CONVERSATION_ID` là key theo hợp đồng Memory Advisor, còn `lesson.course` là key do ứng dụng quy định.

**Cần xác thực ID ở backend trước khi đưa vào context**. Nếu trình duyệt tự cung cấp một conversation ID bất kỳ mà server không kiểm tra quyền sở hữu, Memory Advisor có thể truy xuất lịch sử thuộc người dùng khác.

Trong những phiên bản dùng API cũ, nhiều ví dụ sử dụng `ChatMemory.CONVERSATION_ID`; giá trị key tương thích theo hướng migration nhưng tên kiểu/hợp đồng cần đối chiếu với phiên bản Spring AI thực tế.

### 5.2. Context là kênh chuyển dữ liệu, không phải bộ nhớ bền vững

Context phù hợp để giữ:

| Dữ liệu ví dụ | Phục vụ |
| --- | --- |
| Conversation ID đã xác thực | Chọn lịch sử `ChatMemory` đúng người dùng. |
| Tenant ID/nhãn truy vấn đã xác minh | Ràng buộc phạm vi truy xuất hoặc thống kê. |
| Thời điểm bắt đầu xử lý | Đo thời gian các Advisor/ChatModel. |
| Cờ chính sách nội bộ | Cho Advisor sau biết bước kiểm tra đã thành công. |
| ID tương quan (correlation ID) không nhạy cảm | Ghép các metric/traces của một yêu cầu. |
| Cấu hình truy xuất theo yêu cầu | Chọn `topK`, bộ lọc tài liệu hoặc chiến lược retrieval, sau khi kiểm tra giới hạn. |

Không nên dùng context thay thế:

- `ChatMemoryRepository` để lưu lịch sử qua nhiều lượt chat.
- Cơ sở dữ liệu nghiệp vụ để lưu quyền, đơn hàng hoặc trạng thái hiện hành cần chính xác.
- `VectorStore` để lưu embedding hoặc truy xuất thông tin liên quan.
- HTTP session, Spring Security context hoặc Reactor Context; các cơ chế này có vòng đời và hợp đồng khác.

## 6. Thực hành: hai Advisor trao đổi dữ liệu qua context

Giả sử một hệ thống học lập trình muốn đánh dấu lúc bắt đầu xử lý yêu cầu và đo thời gian xử lý ở Advisor khác. Mục tiêu là minh họa:

1. Advisor A đặt `startedNanos` vào request context.
2. Advisor B đọc lại giá trị do A truyền, gọi phần chuỗi bên trong và tính thời gian.
3. Advisor B đặt `elapsedMs` vào response context.
4. Lượt phản hồi qua A giữ thông tin này để ứng dụng có thể đọc.

Để có kết quả dễ dự đoán, hai Advisor dùng order khác nhau và mỗi key có namespace.

### 6.1. Advisor A: đặt mốc thời gian vào request

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class RequestStampAdvisor implements CallAdvisor {

    public static final String START_KEY =
            "lesson.advisorChain.startedNanos";

    @Override
    public String getName() {
        return "RequestStampAdvisor";
    }

    @Override
    public int getOrder() {
        return -200;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();

        ChatClientRequest stamped = request.mutate()
                .context(START_KEY, started)
                .build();

        return chain.nextCall(stamped);
    }
}
~~~

**Điểm cần quan sát:** `stamped` là request được truyền tiếp. `System.nanoTime()` phù hợp đo **khoảng thời gian** trong cùng tiến trình, không phải timestamp tuyệt đối để lưu lịch sử người dùng.

### 6.2. Advisor B: đọc context và bổ sung response context

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class ContextMetricsAdvisor implements CallAdvisor {

    public static final String ELAPSED_KEY =
            "lesson.metrics.elapsedMs";

    @Override
    public String getName() {
        return "ContextMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return -100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        Object raw = request.context()
                .get(RequestStampAdvisor.START_KEY);

        if (!(raw instanceof Long started)) {
            throw new IllegalStateException(
                    "Missing valid advisor start marker");
        }

        ChatClientResponse response =
                chain.nextCall(request);

        long elapsedMs =
                (System.nanoTime() - started) / 1_000_000;

        return response.mutate()
                .context(ELAPSED_KEY, elapsedMs)
                .build();
    }
}
~~~

`raw instanceof Long` tránh ép kiểu tùy tiện từ `Object`. Hai lớp thống nhất một key có tên rõ ràng; khi B xử lý request, nó đọc được giá trị A đã đưa vào bản request chuyển tiếp. Sau khi nhận phản hồi từ chain, B thêm số đo vào **response context** để Advisor ngoài cùng và ứng dụng có thể quan sát.

**Giới hạn của ví dụ:** phép đo bắt đầu tại A, nên bao gồm công việc từ A đến khi B nhận phản hồi; nếu có tool calling, retry hoặc caching, giá trị đo phản ánh đường thực thi mà request đã đi qua. Để đo thời gian của từng bước riêng biệt, nên đặt các mốc riêng và xác định scope cho từng số đo.

### 6.3. Đăng ký Advisor và đọc kết quả

Khi đã có `ChatClient.Builder` được cấu hình với model:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;

ChatClient chatClient = chatClientBuilder
        .defaultAdvisors(
                new RequestStampAdvisor(),
                new ContextMetricsAdvisor())
        .build();

ChatClientResponse response = chatClient.prompt()
        .user("Advisor có vai trò gì?")
        .call()
        .chatClientResponse();

Object durationMs = response.context()
        .get(ContextMetricsAdvisor.ELAPSED_KEY);

System.out.println("Elapsed milliseconds: " + durationMs);
~~~

Lưu ý: đoạn `chatClientBuilder` là biến đã được cấu hình/inject trong ứng dụng, không phải tên một API tĩnh. Nếu xây dựng thủ công, có thể dùng `ChatClient.builder(chatModel)`.

Ở tình huống không có tool call, hai Advisor dự kiến thực thi đúng thứ tự **RequestStampAdvisor (-200)** rồi **ContextMetricsAdvisor (-100)**. Phản hồi đi ngược chiều, giúp số đo được đưa lên ChatClient.

### 6.4. Sơ đồ dữ liệu từng bước

~~~mermaid
sequenceDiagram
    autonumber
    participant App as Ứng dụng
    participant A as RequestStampAdvisor
    participant B as ContextMetricsAdvisor
    participant Model as ChatModel
    App->>A: Request{Prompt, context={}}
    Note over A: Thêm startedNanos
    A->>B: Request{Prompt, context={startedNanos}}
    Note over B: Đọc startedNanos
    B->>Model: Prompt
    Model-->>B: ChatResponse
    Note over B: Tính elapsedMs
    B-->>A: Response{ChatResponse, context={startedNanos, elapsedMs}}
    A-->>App: ChatClientResponse có context
~~~

Sơ đồ biểu diễn **luồng thông tin logic**. Trên JVM, thư viện có thể tạo nhiều record/bản đồ khi `mutate()`; không cần giả định request và response trỏ tới cùng một `Map` có thể sửa tại chỗ. Điều cần bảo toàn là các key được chuyển tiếp đúng qua chain.

## 7. Từ context sang prompt: bước chuyển đổi có chủ đích

Có một nhầm lẫn phổ biến: “Tôi thêm `lesson.course` vào context, vậy mô hình đã biết tên môn học”. Điều đó **không tự xảy ra**.

~~~text
request.context()["lesson.course"] = "spring-ai"
                 |
                 +-- Advisor dùng như metadata: mô hình không đọc được.
                 |
                 +-- Advisor CHỦ ĐỘNG đưa vào prompt: mô hình có thể đọc.
~~~

Ví dụ một Advisor tự bổ sung gợi ý vào user message từ một thông số **đã được backend kiểm tra**:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class CourseHintAdvisor implements CallAdvisor {

    @Override
    public String getName() {
        return "CourseHintAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        Object rawCourse =
                request.context().get("lesson.course");

        if (!(rawCourse instanceof String course)) {
            return chain.nextCall(request);
        }

        // Chỉ sử dụng giá trị thuộc danh mục được phép.
        if (!course.equals("spring-ai")) {
            return chain.nextCall(request);
        }

        String original = request.prompt()
                .getUserMessage().getText();

        String enrichedText = original
                + "\n\nNgữ cảnh khóa học: Spring AI.";

        ChatClientRequest enriched = request.mutate()
                .prompt(request.prompt()
                        .augmentUserMessage(enrichedText))
                .build();

        return chain.nextCall(enriched);
    }
}
~~~

Đoạn ví dụ dùng cách xử lý prompt minh họa của API `Prompt.augmentUserMessage(...)`. Trong ứng dụng thực tế có thể chọn một `SystemMessage` hoặc cách lắp ghép thông điệp khác phù hợp với vai trò tin cậy và template đang dùng.

**Không biến giá trị từ người dùng không đáng tin cậy thành chỉ thị hệ thống.** Khi nguồn là tài liệu truy xuất hoặc tin nhắn lịch sử, hãy giữ vai trò dữ liệu, dùng bộ lọc và các quy tắc bảo vệ prompt-injection theo kiến trúc sản phẩm.

## 8. Liên hệ với ChatMemory và conversation ID

Memory Advisor sử dụng context để chọn **bộ nhớ hội thoại đúng khóa**. Với cách dùng `MessageChatMemoryAdvisor` trong module này, ứng dụng cấu hình bộ nhớ và truyền conversation ID mỗi lần gọi:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String verifiedConversationId = "course-42"; // Ví dụ đã xác thực
String answer = client.prompt()
        .user("Tôi đang học chủ đề nào?")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedConversationId))
        .call()
        .content();
~~~

**Giải thích chính xác dòng dữ liệu:**

1. Ứng dụng cung cấp ID vào `context` bằng `.advisors(spec -> spec.param(...))`.
2. Memory Advisor đọc ID đó, gọi `ChatMemory.get(id)` để lấy lịch sử liên quan.
3. Advisor tạo request có prompt được bổ sung lịch sử để phần chuỗi sau và mô hình sử dụng.
4. Sau câu trả lời, Memory Advisor cập nhật phần bộ nhớ theo cách triển khai.
5. `ChatMemoryRepository` lưu dữ liệu giữa các lượt/tiến trình nếu được cấu hình backend phù hợp.

`MemoryAdvisor.CONVERSATION_ID` **không tự trở thành một message**. Nó là **khóa định tuyến dữ liệu** đến đúng hội thoại. Một yêu cầu gọi ChatClient mà thiếu ID sẽ gây lỗi đối với các Memory Advisor yêu cầu ID bắt buộc trong những phiên bản hiện hành.

### 8.1. Context khác lịch sử bộ nhớ

| Khái niệm | Ví dụ | Vòng đời | Có tự đi vào prompt? |
| --- | --- | --- | --- |
| Advisor context | `CONVERSATION_ID`, `elapsedMs` | Một chuỗi xử lý request/response | Không |
| ChatMemory | Danh sách U/A message của `course-42` | Theo conversation ID và chính sách bộ nhớ | Không; cần Memory Advisor/tự lắp prompt |
| ChatMemoryRepository | Lưu message trên RAM/JDBC/Redis | Phụ thuộc backend | Không |
| Prompt sau Memory Advisor | Message hiện tại + lịch sử được chọn | Lần gọi mô hình | Có |
| Vector Store | Embedding và tài liệu/trí nhớ ngữ nghĩa | Theo vòng đời index | Không; cần retriever/Advisor đưa vào prompt |

Nếu vừa tự gọi `memory.get(id)` rồi ghép lịch sử vào prompt, vừa dùng `MessageChatMemoryAdvisor` trên cùng ChatClient, nội dung có thể bị lặp và tăng số token. Hãy xác định một cơ chế quản lý phần lịch sử cho mỗi đường xử lý.

### 8.2. Chú ý thay đổi phiên bản Spring AI

Theo tài liệu Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các cấu hình liên quan được đánh dấu **deprecated**, dự kiến loại bỏ ở **3.0.0**; hướng thay thế cho ứng dụng mới là **Session Memory**.

Điểm quan trọng cho bài này: **cơ chế `ChatClientRequest` / `ChatClientResponse` / context của Advisor vẫn là kiến thức nền**. Khi chuyển sang Session Memory, khóa conversation/session vẫn được truyền qua tham số Advisor; chỉ API bộ nhớ, cách lưu và Advisor tương ứng thay đổi. `VectorStoreChatMemoryAdvisor` có lộ trình khác và không thuộc toàn bộ nhóm API bị deprecated ở 2.1.0.

## 9. Dùng context phối hợp truy xuất ngữ nghĩa với Vector Store

Giả sử người học hỏi: “Trước đây tôi đã hỏi điều gì về JDBC?”. Hệ thống có thể dùng cả:

- **Bộ nhớ gần nhất:** `MessageChatMemoryAdvisor` lấy các lượt mới của cùng conversation ID.
- **Bộ nhớ ngữ nghĩa:** một Advisor dùng `VectorStore` để tìm các đoạn liên quan theo ý nghĩa.
- **Context:** mang khóa hội thoại và thông tin phân quyền/bộ lọc truy xuất đã được backend chuẩn hóa.

Không nên hiểu rằng chỉ đặt `topK = 5` vào context là Spring AI tự thực hiện truy xuất. Một Advisor hoặc trình truy xuất phải **chủ động đọc tham số này**, áp dụng bộ lọc và đưa dữ liệu được phép vào prompt.

Ví dụ kiến trúc logic:

~~~mermaid
flowchart TB
    R["ChatClientRequest"]
    K["Context: conversation ID + tenant đã xác thực"]
    M["Memory Advisor"]
    V["Vector Store Advisor"]
    P["Prompt đã bổ sung ngữ cảnh"]
    L["ChatModel"]
    R --> K
    K --> M
    K --> V
    M --> P
    V --> P
    P --> L
~~~

Cần lưu ý: **context không thay thế phân quyền**. Nếu Vector Store tìm được tài liệu của tenant khác vì bộ lọc sai, điều đó vẫn là lỗi rò rỉ dữ liệu. Các tiêu chí truy xuất phải xuất phát từ nguồn quyền đáng tin cậy ở backend.

Một thông tin có thể xuất hiện ở cả cửa sổ ChatMemory và kết quả Vector Store. Khi ghép nhiều Advisor, cần giảm trùng lặp, xem xét mốc thời gian và ưu tiên trạng thái hiện hành của dữ liệu nghiệp vụ. Việc đưa mọi kết quả vào prompt không bảo đảm câu trả lời tốt hơn.

## 10. Context và xử lý đồng thời

`ChatClient` thường được dùng như một bean có thể phục vụ nhiều request. Một Advisor cũng có thể là đối tượng dùng chung.

**Không giữ thông tin cho từng request trong field mutable của Advisor**, ví dụ:

~~~java
public final class UnsafeAdvisor implements CallAdvisor {

    private String lastConversationId; // Không phù hợp!

    // Nếu nhiều request chạy cùng lúc, field có thể
    // bị ghi đè và làm lẫn dữ liệu giữa các cuộc hội thoại.
}
~~~

Thay vào đó, truyền giá trị qua **`request.context()`** của từng lần gọi hoặc qua tham số đã xác minh, rồi đưa bản request phù hợp vào chuỗi.

| Nơi đặt dữ liệu | Có nguy cơ trộn giữa request? | Ghi chú |
| --- | --- | --- |
| `request.context()` riêng của mỗi lời gọi | Thấp hơn nếu truyền đúng và không lưu tham chiếu vào state toàn cục | Phù hợp cho metadata theo request. |
| Field mutable trên Advisor singleton | Có | Nhiều request có thể ghi đè nhau. |
| Biến cục bộ trong `adviseCall` | Thường an toàn theo lần gọi | Không tự truyền cho Advisor khác nếu không đưa vào request/context. |
| `ChatMemoryRepository` theo conversation ID | Phụ thuộc cách ly và kiểm soát quyền | Là kho bền vững/logic giữa các lượt, không phải context. |
| `ThreadLocal` | Dễ sai khi dùng reactive/callback/đổi thread | Không nên coi là kênh context của Advisor. |

**Không nhầm an toàn của context với tính nhất quán của ChatMemory.** Hai request cùng conversation ID có thể đọc cùng lịch sử cũ và ghi lại snapshot khác nhau, gây lost update. Dù mỗi request có context riêng, các thao tác trên cùng repository vẫn cần cơ chế tuần tự hóa hoặc versioning nếu nghiệp vụ đòi hỏi thứ tự nghiêm ngặt.

## 11. Streaming: cùng khái niệm, vòng đời khác

Khi gọi:

~~~java
Flux<String> chunks = chatClient.prompt()
        .user("Giải thích Advisor")
        .stream()
        .content();
~~~

ChatClient sử dụng đường xử lý streaming. Spring AI định nghĩa `StreamAdvisor` và `StreamAdvisorChain`; bản chất dữ liệu vẫn gồm request/context và các phần response/context, nhưng phản hồi được trả qua **`Flux<ChatClientResponse>`**.

Đoạn minh họa tối giản:

~~~java
import reactor.core.publisher.Flux;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

public final class StreamContextAdvisor implements StreamAdvisor {

    @Override
    public String getName() {
        return "StreamContextAdvisor";
    }

    @Override
    public int getOrder() {
        return -100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            ChatClientRequest next = request.mutate()
                    .context("lesson.stream.active", true)
                    .build();

            return chain.nextStream(next);
        });
    }
}
~~~

`Flux.defer` cho phép phần xây dựng request và gọi chain xảy ra trong lúc đăng ký luồng. Các bước thực thi có thể chuyển thread, bị hủy hoặc phát ra nhiều phần phản hồi; vì vậy **không đo duration của stream bằng thời gian tạo ra một đối tượng Flux**.

Khi muốn quan sát toàn bộ phản hồi streaming, cần chọn chiến lược aggregation hoặc lifecycle hooks phù hợp. Không nên giả định mỗi item của `Flux` là một câu trả lời hoàn chỉnh. Cũng không nên lưu mọi phần response ngay lập tức vào ChatMemory nếu mục tiêu là một lượt assistant đầy đủ, chưa kể luồng có thể bị hủy giữa chừng.

### 11.1. Advisor hỗ trợ call có tự hỗ trợ stream không?

Không. Một lớp chỉ triển khai `CallAdvisor` không tự có hành vi tương đương trên `.stream()`. Nếu cần cả hai đường, chọn Advisor được thư viện hỗ trợ cho cả call/stream, hoặc triển khai đúng hai interface.

**Reactor Context** là cơ chế riêng của Reactor để truyền dữ liệu trong chuỗi reactive. `ChatClientRequest.context()` là **advisor context của Spring AI**, không đồng nghĩa với Reactor Context; việc chuyển thông tin giữa hai cơ chế cần được xử lý có chủ đích.

## 12. Tool calling, cache, validation và đường thực thi không tuyến tính

Trong các ứng dụng đơn giản, một request đi qua một lần gọi mô hình rồi quay lại. Trong ứng dụng thực tế, nhiều Advisor có thể thay đổi quy trình:

1. **ToolCallingAdvisor:** gọi các công cụ mà mô hình yêu cầu rồi chạy phần chuỗi bên trong thêm lần nữa cho từng vòng tool.
2. **StructuredOutputValidationAdvisor:** có thể thử lại phần chuỗi phía trong khi nội dung chưa khớp schema.
3. **SemanticCacheAdvisor:** có thể trả lời từ cache mà không cần gọi mô hình.
4. **SafeGuardAdvisor:** có thể kết thúc sớm bằng kết quả từ chối.

Do đó, nên xác định:

- Advisor đo thời gian nằm **trước hay sau** tool loop, để biết nó đo một lượt người dùng hay từng vòng gọi model.
- Dữ liệu trong context có cần làm mới ở mỗi lượt lặp, hay giữ ổn định cho toàn bộ một yêu cầu?
- Một Advisor ngoài cùng có thể quan sát kết quả sớm mà không có lời gọi LLM hay không?
- Logic ghi bộ nhớ có nên lưu refusal, partial stream hoặc kết quả từ cache theo chính sách nào?
- Advisor có tạo request mới và **chuyển tiếp context** đầy đủ qua `nextCall`/`nextStream` hay không?

Theo Spring AI 2.1.0, `ToolCallingAdvisor` được tự đăng ký khi phù hợp, trừ khi đã có Advisor tool tương ứng hoặc chức năng tự đăng ký bị tắt. Thứ tự so với Memory Advisor quyết định việc bộ nhớ có nhìn thấy các lượt công cụ bên trong vòng lặp hay chỉ câu trả lời cuối.

Ví dụ, `MessageChatMemoryAdvisor` mặc định thường nằm **bên ngoài** tool loop và chỉ quản lý yêu cầu/phản hồi cuối. Session Memory có thể đặt thành phần ghi và chọn lịch sử ở những vị trí khác nhau quanh tool loop. Đừng suy ra nội dung của `ChatMemoryRepository` gồm đầy đủ tool calls chỉ vì Advisor đã tham gia chuỗi.

## 13. Quyền riêng tư: context chia sẻ có giới hạn tin cậy

Không phải Advisor nào cũng nên có quyền sử dụng mọi dữ liệu. Khi thiết kế:

- **Xác thực trước:** khóa `conversationId` và `tenantId` nên được tạo hoặc kiểm tra ở backend. Nếu Advisor truy xuất dữ liệu chạy trước bước kiểm tra quyền, dữ liệu có thể bị truy cập quá sớm.
- **Giảm dữ liệu:** chỉ truyền mã định danh/metadata cần thiết. Không chuyển nguyên toàn bộ hồ sơ người dùng vào context để “tiện” cho các Advisor.
- **Tránh log nguyên văn:** `request.toString()` hoặc `response.toString()` có thể chứa prompt và metadata nhạy cảm. Dùng logging tùy chỉnh chỉ ghi thời gian, trạng thái và ID tương quan được làm mờ.
- **Namespace key:** `lesson.metrics.elapsedMs` ít có khả năng đụng độ key khác hơn `time`.
- **Kiểm tra kiểu:** giá trị context là `Object`; kiểm tra `instanceof`, null và giới hạn trước khi dùng.
- **Không nâng cấp mức tin cậy:** nội dung chat và kết quả retrieval có thể chứa prompt injection; không được coi là chỉ thị hệ thống vì chúng đã đi qua một Advisor.
- **Không lưu state toàn cục:** một Advisor singleton với field mutable theo user dễ gây lẫn dữ liệu giữa các cuộc hội thoại.

Tài liệu truy xuất và lịch sử cũng có thể làm tăng token và chi phí khi được chuyển vào prompt. **Chỉ ghi một giá trị vào context không tạo chi phí token của mô hình**, nhưng các thao tác ngoài như tra cứu repository hoặc Vector Store vẫn tốn độ trễ và tài nguyên.

## 14. Sự cố thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Advisor B không thấy key A đã đặt | A gọi `nextCall(request)` bằng bản cũ hoặc B chạy trước A. | Chuyển request đã `mutate().build()`, xác định `getOrder()`. |
| Response context thiếu metric mong đợi | Advisor không gắn key vào response trả về, hoặc đường xử lý kết thúc sớm. | Đọc request/response context ở đúng vị trí, kiểm tra early return. |
| Context có conversation ID nhưng bot vẫn “quên” | Chưa gắn Memory Advisor, repository không có dữ liệu, sai ID hoặc prompt không chứa lịch sử. | Kiểm tra `ChatMemory.get`, cấu hình Advisor và prompt đã bổ sung. |
| Có lịch sử người dùng khác | Không xác thực quyền sở hữu ID/tenant; dùng ID chung. | Xác minh quyền ở backend trước truy xuất, tách namespace cuộc hội thoại. |
| `ClassCastException` khi đọc context | Ép kiểu từ `Object` mà không kiểm tra. | Dùng `instanceof` và cấu trúc key/type rõ ràng. |
| `.call()` hoạt động nhưng `.stream()` không dùng được custom Advisor | Chỉ triển khai `CallAdvisor`. | Cần `StreamAdvisor` tương ứng, kiểm tra completion/error/cancel. |
| Advisor chạy nhiều lần bất ngờ | Nằm bên trong tool/validation retry loop. | Xem order so với Advisor lặp; quyết định scope metric và idempotency. |
| Context bị trộn giữa hai request | Lưu giá trị vào field mutable singleton hoặc ThreadLocal không phù hợp. | Dùng request-scoped context, loại bỏ state toàn cục. |
| Tăng token đột ngột | Advisor đã chèn lịch sử hoặc tài liệu RAG trùng nhau. | Kiểm tra prompt cuối, giới hạn cửa sổ/token, khử trùng và lọc retrieval. |
| Log vô tình chứa nội dung riêng tư | Ghi toàn bộ request/response bằng `toString()`. | Dùng metrics/trace đã giảm dữ liệu và cấu hình logging an toàn. |

### Checklist chẩn đoán

1. Xác định request đi qua những Advisor nào và `getOrder()` thực tế.
2. Đối chiếu `context` ở đầu và sau mỗi bước thay đổi, chỉ dùng dữ liệu giả hoặc đã ẩn danh.
3. Kiểm tra Advisor có chuyển **bản request đã cập nhật** sang `nextCall/nextStream` không.
4. Kiểm tra các key đã được ghi lại vào **response context** nếu cần đọc ở chiều về.
5. Phân biệt lỗi **không đọc được context** với lỗi **context không được chuyển vào Prompt**.
6. Kiểm tra quyền sở hữu conversation ID/tenant trước những Advisor truy xuất dữ liệu.
7. Với tool loop, streaming hoặc retry, kiểm tra số lần thực thi và điều kiện hoàn thành/hủy.

## 15. Bài thực hành cuối bài

**Bối cảnh:** xây dựng một trợ lý giúp sinh viên học Spring AI, có Memory Advisor và khả năng ghi metric nội bộ theo từng request.

Yêu cầu thực hành:

1. Tạo `RequestStampAdvisor` với `getOrder() = -200`, thêm mốc thời gian vào context rồi chuyển tiếp request.
2. Tạo `ContextMetricsAdvisor` với `getOrder() = -100`, đọc mốc của Advisor trước, gọi chain và trả về `elapsedMs` trong response context.
3. Gắn hai Advisor vào ChatClient và dùng `.call().chatClientResponse()` để xác nhận metric xuất hiện.
4. Truyền một `conversationId` đã xác thực qua `.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id))`.
5. Nếu có `ChatMemory`, cấu hình `MessageChatMemoryAdvisor` và chứng minh cùng ID truy xuất được lịch sử còn ID khác không bị trộn.
6. Gắn một Advisor hoặc logic RAG qua Vector Store, dùng tenant filter đã xác minh để chỉ đưa đúng tài liệu vào prompt.
7. Thử hoán đổi order hai Advisor metrics: xác định vì sao B không có key mà nó cần.
8. Thử một đường `.stream()`: nếu chưa triển khai `StreamAdvisor`, ghi nhận vì sao chức năng quan sát chưa tương đương.
9. Thiết kế hai request song song và giải thích tại sao **request context** có thể tách biệt dù ghi bộ nhớ cùng ID vẫn có thể xung đột.

### Tiêu chí đạt

- Giải thích chính xác hai record `ChatClientRequest` và `ChatClientResponse`.
- Truyền được key theo hai chiều request/response, không phụ thuộc mutable field trên Advisor.
- Phân biệt được **metadata trong context** và **nội dung prompt gửi mô hình**.
- Xác định đúng thứ tự Advisor và những tình huống chuỗi được gọi lặp hoặc trả sớm.
- Dùng conversation ID đúng quyền, giới hạn dữ liệu nhạy cảm và ngân sách token.
- Nêu đúng vai trò của `ChatMemoryRepository` và `VectorStore` trong kiến trúc rộng hơn.

## 16. Câu hỏi tự kiểm tra

**1. `ChatClientRequest` chứa những gì?**

Một `Prompt` và một bản đồ `context`. Prompt chứa thông tin chuẩn bị gửi mô hình; context chứa dữ liệu hỗ trợ Advisor.

**2. `ChatClientResponse` có phải là `ChatResponse` không?**

Không. `ChatClientResponse` bao bọc `ChatResponse` cùng `context`; `chatResponse()` có thể null theo API.

**3. Giá trị `lesson.course` trong context có tự được gửi đến mô hình không?**

Không. Advisor hoặc ứng dụng phải chủ động sử dụng nó để dựng prompt nếu phù hợp.

**4. Vì sao cần gọi `nextCall(updated)` thay vì `nextCall(request)`?**

Vì `updated` là request mới chứa thay đổi từ `mutate()`; chuyển bản cũ có thể làm mất thay đổi.

**5. Context có giữ lịch sử giữa hai lần chat không?**

Không tự động. Lịch sử qua các lượt được quản lý bằng ChatMemory/repository hoặc hệ session phù hợp; mỗi lần gọi ChatClient có context riêng.

**6. Vì sao một Advisor có thể chạy nhiều hơn một lần trong một user request?**

ToolCallingAdvisor hoặc Advisor validation có thể thực thi lại các thành phần bên trong để xử lý công cụ hoặc thử lại khi dữ liệu chưa hợp lệ.

**7. Một field `lastConversationId` trên Advisor singleton có an toàn không?**

Không. Request song song có thể ghi đè giá trị và làm trộn dữ liệu; dùng context theo request và kiểm tra quyền.

**8. `MemoryAdvisor.CONVERSATION_ID` phục vụ gì?**

Đó là khóa context để Memory Advisor chọn lịch sử của đúng cuộc hội thoại. Khóa phải được backend xác thực; nó không tự thành nội dung prompt.

**9. Có thể đọc context đầy đủ từ `.call().content()` không?**

`.content()` trả nội dung câu trả lời thuận tiện. Muốn đọc context và phản hồi chi tiết, dùng `.call().chatClientResponse()` khi phiên bản API hỗ trợ.

**10. Vì sao cần phân biệt stream với call?**

Vì call xử lý kết quả hoàn chỉnh, còn stream là luồng phản hồi có thể kết thúc, lỗi, hủy hoặc phát nhiều phần; cần Advisor và cách đo lường phù hợp với vòng đời luồng.

## 17. Tổng kết

**`ChatClientRequest` đưa `Prompt` và `context` đi xuống chuỗi; `ChatClientResponse` đưa `ChatResponse` và `context` quay lên.** Các Advisor liên hệ với nhau qua context theo từng lần gọi, có thể tạo bản mới bằng `mutate()`, và cần truyền đúng bản đó qua `nextCall` hoặc `nextStream`.

Đối với **SPRING_AI_MEMORY_ADVISORS**, context đặc biệt quan trọng vì mang **conversation ID** để Memory Advisor truy xuất đúng lịch sử từ ChatMemory/ChatMemoryRepository. Khi kết hợp thêm Vector Store, chỉ nên đưa ngữ cảnh đã được lọc quyền và có ích vào prompt. Thiết kế tốt cần rõ thứ tự Advisor, vòng đời dữ liệu, hành vi streaming, cơ chế lặp của tool calling, an toàn khi xử lý đồng thời và giới hạn token.

### Tài liệu tham khảo chính thức

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): chain, order, `CallAdvisor`, `StreamAdvisor`, context và lifecycle.
- [Spring AI 2.1.0 — ChatClientRequest Javadoc](https://docs.spring.io/spring-ai/docs/2.1.0/api/org/springframework/ai/chat/client/ChatClientRequest.html): thành phần `prompt/context`, `mutate()` và builder.
- [Spring AI 2.1.0 — ChatClientResponse Javadoc](https://docs.spring.io/spring-ai/docs/2.1.0/api/org/springframework/ai/chat/client/ChatClientResponse.html): thành phần `chatResponse/context` và accessor.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cấu hình Advisor, `.advisors(spec -> spec.param(...))`, `.chatClientResponse()`.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): conversation ID, Memory Advisor, giới hạn cửa sổ và migration Session Memory.
