# Advisor, getName và getOrder trong chuỗi xử lý

> **Chương:** Chuỗi Advisor  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Bối cảnh:** Quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository`, các Advisor gắn với `ChatClient`, kết hợp memory ngữ nghĩa từ `VectorStore` và kiểm soát quyền riêng tư, chi phí, tính nhất quán.  
> **Nhánh API cho ví dụ:** Spring AI **2.0.x**, Java **17+**. Đối chiếu lại API và thứ tự mặc định khi nâng lên nhánh khác.

## 1. Vì sao chuỗi Advisor cần thứ tự rõ ràng?

Trong ứng dụng Spring AI, một lượt gọi model thường phải thực hiện nhiều công việc: xác định người dùng và conversation ID, đưa lịch sử vào prompt, truy hồi tài liệu liên quan, chặn yêu cầu không hợp lệ, gọi model, ghi lại phần memory mới và thống kê chi phí. Spring AI tổ chức các công việc có thể tái sử dụng này thành **Advisor** gắn với `ChatClient`.

Với module **SPRING_AI_MEMORY_ADVISORS**, thứ tự không phải chi tiết trang trí. Ví dụ:

- Nếu kiểm tra quyền truy cập chạy sau một Advisor đọc memory, ứng dụng có thể đã truy xuất ngữ cảnh của người khác trước khi chặn request.
- Nếu Advisor biến đổi câu hỏi chạy trước bước tìm kiếm vector, kết quả truy hồi có thể khác với khi tìm kiếm trên câu hỏi gốc.
- Nếu logging diễn ra bên ngoài memory Advisor, nó có thể nhìn request **trước khi** lịch sử được ghép vào prompt; logging bên trong có thể thấy nội dung dài và nhạy cảm hơn.
- Nếu Advisor ghi memory chỉ thấy câu trả lời cuối sau tool loop, nó sẽ không tự lưu mọi tool call/response trung gian.

Hai phương thức nằm ở trung tâm của cách Spring AI điều phối chuỗi:

- **`getName()`:** trả về tên của Advisor, dùng để nhận diện trong việc quan sát, ghi log và phân tích chuỗi.
- **`getOrder()`:** trả về một số nguyên thể hiện độ ưu tiên; **số càng nhỏ, Advisor càng chạy trước ở chiều request**.

Mục tiêu của bài là hiểu rõ hợp đồng API, mô phỏng đúng thứ tự request/response, tự viết một Advisor đơn giản, ghép memory và retrieval hợp lý, đồng thời phát hiện các lỗi hay xảy ra ở môi trường thực tế.

## 2. Advisor là gì? Các giao diện của Spring AI

`Advisor` không phải chính model; nó là thành phần **bao quanh** một phần hoặc toàn bộ quy trình gọi model. Advisor có thể đọc/biến đổi request, gọi bước tiếp theo, đọc/biến đổi response, cập nhật context hoặc từ chối tiếp tục chuỗi.

Các giao diện chính trên nhánh Spring AI 2.0.x:

```java
// Lược trích chữ ký API để hiểu quan hệ; không phải tệp Java độc lập.
public interface Advisor extends org.springframework.core.Ordered {
    String getName();
}

public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain);
}

public interface StreamAdvisor extends Advisor {
    reactor.core.publisher.Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain);
}

public interface CallAdvisorChain extends AdvisorChain {
    ChatClientResponse nextCall(ChatClientRequest request);
    List<CallAdvisor> getCallAdvisors();
}

public interface StreamAdvisorChain extends AdvisorChain {
    reactor.core.publisher.Flux<ChatClientResponse> nextStream(
            ChatClientRequest request);
    List<StreamAdvisor> getStreamAdvisors();
}
```

**Package của các kiểu:** `Advisor`, `CallAdvisor`, `StreamAdvisor`, `CallAdvisorChain` và `StreamAdvisorChain` thuộc `org.springframework.ai.chat.client.advisor.api`; riêng `ChatClientRequest` và `ChatClientResponse` thuộc `org.springframework.ai.chat.client`. Phân biệt vị trí này để tránh lỗi import khi viết Advisor.

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| `Advisor` | Hợp đồng chung, có `getName()` và kế thừa `Ordered` | Parent interface |
| `CallAdvisor` | Xử lý lời gọi đồng bộ `.call()` | Kiểm tra policy hoặc đo thời gian |
| `StreamAdvisor` | Xử lý luồng bất đồng bộ `.stream()` | Thống kê sự kiện stream, biến đổi Flux |
| `CallAdvisorChain` | Tiếp tục xuống mắt xích kế tiếp bằng `nextCall` | Gọi bước retrieval rồi model |
| `StreamAdvisorChain` | Tiếp tục chuỗi streaming bằng `nextStream` | Trả về `Flux<ChatClientResponse>` |
| `ChatClientRequest` | Giữ `Prompt` chưa niêm phong và context đi kèm | `request.prompt()`, `request.context()` |
| `ChatClientResponse` | Giữ `ChatResponse` và context của chuỗi | `response.chatResponse()`, `response.context()` |

Spring AI còn cung cấp `BaseAdvisor` để triển khai theo mẫu `before()/after()`. Trong bài, ta triển khai `CallAdvisor` trực tiếp để thấy rõ dòng điều khiển.

## 3. Vai trò của getName()

`getName()` trả về một `String` giúp nhận diện Advisor trong chuỗi. Ví dụ:

```java
@Override
public String getName() {
    return "LearningMemoryTraceAdvisor";
}
```

Tên hữu ích khi:

1. Tìm Advisor đang làm tăng độ trễ khi xem trace/metric.
2. Đối chiếu danh sách Advisor được lắp vào một `ChatClient`.
3. Xác định ai đã sửa prompt hoặc chặn request.
4. Phân tích log khi nhiều lớp cùng thực hiện truy hồi, lưu memory và kiểm tra an toàn.

### Quy tắc đặt tên

- Chọn tên **ổn định, có ý nghĩa và phân biệt được** giữa các Advisor cùng dùng trong một chuỗi.
- Nếu tạo nhiều instance của cùng một class cho những nhiệm vụ khác nhau, cung cấp tên riêng như `"tenant-access-check"` và `"memory-window-trace"`.
- Tránh đưa ID người dùng, API key, dữ liệu riêng tư hay giá trị thay đổi theo từng request vào `getName()`.
- `getName()` **không quyết định thứ tự thực thi**; đổi tên không thay vị trí trong chuỗi. Thứ tự phải đi qua `getOrder()`.

Tài liệu gọi đây là một tên **duy nhất**. Ứng dụng nên bảo đảm tính phân biệt khi cấu hình, nhưng không nên mặc định rằng mọi phiên bản thư viện sẽ tự từ chối mọi trường hợp trùng tên.

## 4. Vai trò của getOrder()

`Advisor` kế thừa `org.springframework.core.Ordered`, vì vậy mỗi Advisor có `int getOrder()`. Spring AI sắp xếp các Advisor theo giá trị này trước khi chạy chuỗi.

| `getOrder()` | Ưu tiên ở chiều request | Ý nghĩa |
| ---: | --- | --- |
| `-100` | Sớm hơn | Chạy trước `0` và `100` |
| `0` | Giữa | Chạy sau `-100`, trước `100` |
| `100` | Muộn hơn | Chạy sau `0` |

Hằng số Spring:

```java
Ordered.HIGHEST_PRECEDENCE == Integer.MIN_VALUE; // -2147483648
Ordered.LOWEST_PRECEDENCE  == Integer.MAX_VALUE; //  2147483647
```

Do đó, **giá trị âm lớn về độ lớn thường ưu tiên cao hơn giá trị 0**. Với hai Advisor `A(-100)` và `B(100)`, A chạy trước B ở chiều request, dù B được khai báo trước trong `defaultAdvisors(...)`.

### Không dùng cùng một order nếu phụ thuộc thứ tự

Nếu hai Advisor cùng trả về `getOrder() == 0`, **thứ tự tương đối của chúng không được đảm bảo**. Dù một lần chạy có vẻ đúng theo thứ tự khai báo, đó không phải hợp đồng để dựa vào. Hãy đặt giá trị riêng cho những Advisor cần phụ thuộc nhau:

```text
Kiểm tra quyền truy cập: -100
Chuẩn hóa input:        -50
Truy hồi dữ liệu:        100
Log kết thúc:           200
```

Đây chỉ là thứ tự minh họa giữa **các Advisor tự viết**. Khi ghép với memory hoặc tool advisor của Spring AI, phải xem cả các thứ tự mặc định (mục 10); giá trị `-100` không đồng nghĩa “đứng đầu toàn bộ chuỗi”.

**Lưu ý khi tính order:** các biểu thức kiểu `Ordered.HIGHEST_PRECEDENCE + 200` là cộng vào `Integer.MIN_VALUE` để dành vùng ưu tiên sớm. Tránh tự cộng/trừ vượt miền `int` hoặc tự ghi đè thứ tự của Advisor framework mà không hiểu hệ quả.

## 5. Chiều request và response tạo thành một stack

Giả sử có ba Advisor tự viết:

| Advisor | getName() | getOrder() |
| --- | --- | ---: |
| A | `"validate"` | `-100` |
| B | `"retrieve"` | `0` |
| C | `"trace"` | `100` |

Thứ tự thực thi:

```text
REQUEST:
A.before -> B.before -> C.before -> ChatModel.call()

RESPONSE:
ChatModel.call() -> C.after -> B.after -> A.after
```

```mermaid
sequenceDiagram
    participant Client as ChatClient
    participant A as A (-100)
    participant B as B (0)
    participant C as C (100)
    participant LLM as ChatModel
    Client->>A: ChatClientRequest
    Note over A: before A
    A->>B: chain.nextCall(request)
    Note over B: before B
    B->>C: chain.nextCall(request)
    Note over C: before C
    C->>LLM: nextCall -> gọi model
    LLM-->>C: ChatClientResponse
    Note over C: after C
    C-->>B: response
    Note over B: after B
    B-->>A: response
    Note over A: after A
    A-->>Client: response cuối
```

Quy tắc cần nhớ:

- **Order nhỏ nhất → đầu tiên ở chiều request.**
- **Order nhỏ nhất → cuối cùng ở chiều response.**
- Advisor đứng **ngoài** một Advisor khác có thể tác động trước khi gửi request xuống và sau khi nhận response trả về.
- Mắt xích cuối cùng do framework cung cấp gọi `ChatModel`. Không cần tự viết Advisor cuối cùng cho trường hợp sử dụng `ChatClient` tiêu chuẩn.

Nếu muốn một tác vụ chạy **đầu tiên ở cả hai chiều**, không thể đạt bằng một Advisor thông thường chỉ đổi `getOrder()`: một vị trí trong stack luôn cho thứ tự trước/sau đối xứng. Hãy tách thành các Advisor khác nhau hoặc thiết kế logic/context thích hợp.

## 6. Ví dụ Java hoàn chỉnh: TraceCallAdvisor

Ví dụ dưới đây triển khai một Advisor chỉ ghi **tên giai đoạn**, không ghi prompt hoặc câu trả lời của người học. Đây là cách an toàn hơn để quan sát thứ tự mà không vô tình đưa dữ liệu riêng tư vào log.

```java
package com.example.springai.advisor;

import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class TraceCallAdvisor implements CallAdvisor {

    private final String name;
    private final int order;
    private final Consumer<String> recorder;

    public TraceCallAdvisor(
            String name, int order, Consumer<String> recorder) {
        this.name = Objects.requireNonNull(name);
        this.order = order;
        this.recorder = Objects.requireNonNull(recorder);
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        recorder.accept(name + ".before");

        // Đây là điểm chuyển quyền xử lý cho advisor tiếp theo.
        ChatClientResponse response = chain.nextCall(request);

        recorder.accept(name + ".after");
        return response;
    }
}
```

`getName()` và `getOrder()` là thuộc tính của **instance**; `adviseCall()` mới là logic chạy ở mỗi yêu cầu. Trong ví dụ, `nextCall(request)` được gọi **đúng một lần** nên mỗi request thông thường chỉ đi qua phần còn lại của chuỗi một lần.

> Nếu `nextCall()` ném exception, dòng `".after"` trong ví dụ sẽ không chạy. Với mục tiêu đo đầy đủ kết quả thành công/thất bại, dùng `try/finally` hoặc bắt lỗi có chủ đích; khi dùng `finally` cần phân biệt thông báo “đã kết thúc” với “đã thành công”.

### 6.1. Tự kiểm tra thứ tự metadata, không cần gọi model

```java
import java.util.Comparator;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;

Queue<String> events = new ConcurrentLinkedQueue<>();

CallAdvisor late = new TraceCallAdvisor("late", 100, events::add);
CallAdvisor early = new TraceCallAdvisor("early", -100, events::add);
CallAdvisor middle = new TraceCallAdvisor("middle", 0, events::add);

List<String> orderedNames = List.of(late, early, middle).stream()
        .sorted(Comparator.comparingInt(CallAdvisor::getOrder))
        .map(CallAdvisor::getName)
        .toList();

// ["early", "middle", "late"]
System.out.println(orderedNames);
```

Đây là phép kiểm tra **metadata và nguyên tắc sắp xếp**, chưa thực thi `adviseCall` hay `ChatClient`. Nó không cần mạng/API key. Để kiểm tra thứ tự chạy thực tế, xem mục tiếp theo.

### 6.2. Gắn các Advisor vào ChatClient

```java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

// chatModel đã được cung cấp bởi model starter hoặc bean cấu hình.
Queue<String> events = new ConcurrentLinkedQueue<>();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new TraceCallAdvisor("late", 100, events::add),
                new TraceCallAdvisor("early", -100, events::add),
                new TraceCallAdvisor("middle", 0, events::add))
        .build();

String answer = chatClient.prompt()
        .user("Hãy nêu một ứng dụng của ChatMemory.")
        .call()
        .content();

System.out.println(events);
```

Nếu cuộc gọi hoàn tất bình thường, **thứ tự sự kiện tương đối giữa ba Advisor trên** sẽ là:

```text
early.before
middle.before
late.before
late.after
middle.after
early.after
```

Với `ChatClient` Spring AI 2.0.x, framework còn có thể tự thêm Advisor phục vụ tool calling và model; chúng không xuất hiện trong queue vì ta chỉ ghi sự kiện từ ba instance `TraceCallAdvisor`. Ví dụ chạy thực tế yêu cầu có `ChatModel` hoạt động, cấu hình provider và có thể phát sinh chi phí.

## 7. Chuỗi không phải một danh sách callback một chiều

Tại mỗi Advisor, bạn có ba lựa chọn xử lý chính:

1. **Đọc hoặc sửa request**, sau đó gọi `chain.nextCall(updatedRequest)`.
2. **Chuyển tiếp và xử lý response**, nhận kết quả từ `chain.nextCall` rồi biến đổi hoặc ghi nhận thông tin trước khi trả về.
3. **Không gọi tiếp chuỗi** khi đã có kết quả phù hợp hoặc khi request phải bị chặn; lúc đó Advisor chịu trách nhiệm về cách báo kết quả/lỗi.

Ví dụ một policy Advisor phát hiện người dùng không có quyền truy cập conversation ID có thể **ném ngoại lệ nghiệp vụ** trước khi gọi `nextCall`. Request sẽ không xuống các Advisor phía trong. Đây là một biện pháp phòng vệ bổ sung; kiểm tra phân quyền tại API/service vẫn cần được thực hiện độc lập.

Không gọi `nextCall` hai lần trong một Advisor thông thường: cách đó có thể khiến model được gọi hai lần, phát sinh chi phí, ghi memory trùng hoặc làm kết quả khó dự đoán. Chỉ các Advisor **cố ý đệ quy**, retry hoặc orchestration mới nên gọi phần chuỗi tiếp theo nhiều lần, với chính sách số lần gọi, lỗi và idempotency rõ ràng.

### ChatClientRequest và ChatClientResponse

Các lớp này chứa dữ liệu chính và một map `context` cho các Advisor phối hợp:

```java
ChatClientRequest updated = request.mutate()
        .context("app.trace.phase", "memory-checked")
        .build();

ChatClientResponse response = chain.nextCall(updated);

Object phase = response.context().get("app.trace.phase");
```

Đoạn minh họa đặt **metadata không nhạy cảm** trong context; `ChatClientRequest`/`ChatClientResponse` có API builder/mutate tương ứng. Tránh sửa trực tiếp `request.context()` như một map toàn cục có thể thay đổi; ưu tiên xây lại request qua `mutate().context(...).build()` và truyền request mới xuống chain.

`context` truyền dữ liệu giữa các Advisor của **một lượt gọi**, không thay thế `ChatMemoryRepository` để lưu thông điệp nhiều lượt, và cũng không tự bảo đảm rằng state sẽ còn sau lần gọi tiếp theo. Không đưa API key, token phiên đăng nhập, prompt nguyên văn hay PII không cần thiết vào context.

## 8. Advisor đồng bộ và streaming

`CallAdvisor` xử lý yêu cầu kiểu `chatClient.prompt().call()`. Để logic cũng hoạt động khi gọi `.stream()`, cần triển khai `StreamAdvisor`. Chỉ triển khai `CallAdvisor` rồi giả định nó luôn chạy trong streaming có thể làm mất kiểm tra, tracing hoặc memory ở nhánh stream.

Ví dụ một Advisor stream ghi nhận **thời điểm đăng ký và kết thúc subscription**, không lưu nội dung chunk:

```java
package com.example.springai.advisor;

import java.util.Objects;
import java.util.function.Consumer;

import reactor.core.publisher.Flux;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

public final class StreamLifecycleAdvisor implements StreamAdvisor {
    private final String name;
    private final int order;
    private final Consumer<String> recorder;

    public StreamLifecycleAdvisor(
            String name, int order, Consumer<String> recorder) {
        this.name = Objects.requireNonNull(name);
        this.order = order;
        this.recorder = Objects.requireNonNull(recorder);
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            recorder.accept(name + ".subscribed");
            return chain.nextStream(request)
                    .doFinally(signal ->
                            recorder.accept(name + ".terminated:" + signal));
        });
    }
}
```

Điểm khác cần hiểu:

- `Flux` thường được thực thi khi **subscribe**; thời điểm gọi method và thời điểm hoàn tất response có thể khác nhau.
- `doFinally` chạy khi hoàn tất, lỗi hoặc hủy subscription; `CANCEL` không phải kết thúc thành công.
- Một message của model có thể được chia thành nhiều chunk. Đừng tự coi mỗi chunk là một lượt chat đã hoàn chỉnh để lưu vào `ChatMemory`.
- Nếu cần đọc toàn bộ nội dung trước khi đo hoặc kiểm tra, phải có cơ chế tổng hợp có giới hạn bộ nhớ và xử lý cancellation; tài liệu Spring AI cung cấp `ChatClientMessageAggregator` cho các tình huống quan sát response hoàn chỉnh.

Trong bài, hai class `TraceCallAdvisor` và `StreamLifecycleAdvisor` có thể được đăng ký riêng để minh họa. Trong ứng dụng cần cùng một policy cho cả `call()` và `stream()`, nên thiết kế **một Advisor triển khai cả hai interface** hoặc các thành phần chia sẻ cùng quy tắc, rồi kiểm thử hai đường thực thi.

## 9. Đăng ký Advisor mặc định và Advisor theo request

Spring AI cho phép lắp Advisor ở mức `ChatClient.Builder`:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new TraceCallAdvisor("outer-check", -100, events::add),
                new TraceCallAdvisor("inner-trace", 100, events::add))
        .build();
```

Hoặc thêm cho một request:

```java
String answer = chatClient.prompt()
        .user("ChatMemory lưu gì?")
        .advisors(new TraceCallAdvisor("one-request", 50, events::add))
        .call()
        .content();
```

**Thứ tự thực thi vẫn dựa vào `getOrder()`**, không dựa vào vị trí được viết trong `defaultAdvisors(...)` hoặc thời điểm gọi `advisors(...)`. Request sẽ dùng Advisor mặc định cộng các Advisor được khai báo riêng cho lượt đó, sau khi framework áp dụng quy tắc xây dựng và sắp xếp chain.

Đối với tham số ngữ cảnh, sử dụng `.advisors(a -> a.param(key, value))`:

```java
String answer = chatClient.prompt()
        .user("Bài trước tôi đang học gì?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Đoạn này yêu cầu một memory Advisor đã được đăng ký và `conversationId` được backend xác định/kiểm tra quyền. **Thêm parameter không tự đăng ký `MessageChatMemoryAdvisor`**. Chỉ khai báo `defaultAdvisors(...)` cũng không tự cấp conversation ID cho request.

## 10. Thứ tự khi kết hợp Memory, Vector Store và Tool Calling

Trong Spring AI 2.0.x, `MessageChatMemoryAdvisor` nạp history từ `ChatMemory` và lưu lượt user/assistant qua `ChatMemoryRepository`. `QuestionAnswerAdvisor` có thể lấy tài liệu từ `VectorStore` để làm RAG, còn `VectorStoreChatMemoryAdvisor` truy hồi ký ức theo ngữ nghĩa. Các Advisor này thay đổi ngữ cảnh trước model, nên phải xem **thứ tự thực tế**, không chỉ danh sách cấu hình.

### 10.1. Memory và RAG

Ví dụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel, chatMemory và vectorStore đã được cấu hình ở nơi khác.
var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory).build();
var ragAdvisor = QuestionAnswerAdvisor.builder(vectorStore).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor, ragAdvisor)
        .build();

String answer = client.prompt()
        .user("Liên hệ câu hỏi hiện tại với nội dung tôi đã học.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Đừng suy luận “memory chạy trước RAG” chỉ vì nó đứng trước trong lời gọi `defaultAdvisors`. Với nhánh Spring AI 2.0.x, memory thường có mức ưu tiên rất sớm, nhưng thứ tự của mọi Advisor phải được kiểm tra bằng `getOrder()` trên đối tượng được tạo.

Ví dụ in thông tin để xác nhận:

```java
System.out.println(memoryAdvisor.getName()
        + " order=" + memoryAdvisor.getOrder());
System.out.println(ragAdvisor.getName()
        + " order=" + ragAdvisor.getOrder());
```

**Phân biệt RAG với memory:** `QuestionAnswerAdvisor` truy hồi tri thức từ vector store để trả lời câu hỏi; `VectorStoreChatMemoryAdvisor` truy hồi nội dung hội thoại có liên quan theo ngữ nghĩa. Truy hồi theo similarity không bảo đảm thứ tự thời gian, nên không được dùng thay thế transcript có `sequenceId` khi cần theo dõi quá trình thay đổi quyết định.

### 10.2. Memory ở ngoài vòng gọi tool: mặc định của nhánh 2.0.x

Spring AI 2.0.x tự đăng ký `ToolCallingAdvisor` trong `ChatClient`, trừ khi được tắt có chủ đích. Theo tài liệu cho nhánh này:

| Advisor | `getOrder()` mặc định | Vị trí tương đối |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | **Ngoài** tool loop: đọc memory trước, lưu final answer sau |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | **Trong** vòng thực thi do memory Advisor bao quanh |
| Advisor nghiệp vụ với order `0` | `0` | Ở trong (sau) cả hai Advisor trên, nếu cùng được đăng ký |

Vì `Integer.MIN_VALUE + 200` nhỏ hơn `Integer.MIN_VALUE + 300`, memory Advisor chạy trước tool Advisor ở chiều request và chạy sau khi tool loop hoàn tất ở chiều response.

```mermaid
flowchart TD
    M["Memory Advisor (+200)<br/>đọc history của conversation"] --> T["ToolCallingAdvisor (+300)<br/>quản lý nhiều vòng model/tool"]
    T --> L["Model / Tool / Model ..."]
    L --> T2["ToolCallingAdvisor<br/>hoàn thành lượt"]
    T2 --> M2["Memory Advisor<br/>ghi user + assistant cuối"]
    M2 --> R["ChatClient trả response"]
```

Trong cấu hình mặc định, memory Advisor **không thấy toàn bộ tool call và tool response trung gian**. Đây là chủ đích an toàn vì nhiều `ChatMemoryRepository` truyền thống chưa hỗ trợ đầy đủ loại message đó.

Nếu muốn đặt memory Advisor **bên trong vòng tool**, phải chỉnh order lớn hơn tool Advisor, chẳng hạn `HIGHEST_PRECEDENCE + 400`, đồng thời bảo đảm repository lưu được tool messages và xử lý tránh lưu lặp. Với tool Advisor tự đăng ký, Spring AI có cơ chế phối hợp internal conversation history; khi tự tạo tool Advisor, cần xem tùy chọn vô hiệu hóa lịch sử nội bộ theo tài liệu của đúng phiên bản. Đừng thay order chỉ để “thấy nhiều message hơn” khi chưa có yêu cầu và kiểm thử tool flow.

### 10.3. Không lắp hai memory Advisor trùng nhiệm vụ một cách vô tình

Nếu `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor` đều được đăng ký, chúng có thể cùng bổ sung dữ liệu lịch sử theo **hai chiến lược khác nhau**: message window gần đây và truy hồi ngữ nghĩa. Bạn cần kiểm tra:

- Cùng một nội dung cũ có bị thêm lặp vào prompt không?
- Các Advisor có order bằng nhau hoặc cùng thay system/user message không?
- Vector retrieval có phân vùng theo tenant và conversation ID không?
- Nội dung đã bị xóa khỏi repository có còn tồn tại ở vector index không?
- Tổng token và chi phí có tăng ngoài dự kiến không?

Đăng ký nhiều Advisor có mục tiêu khác nhau là hợp lệ khi cấu hình rõ ràng; không nên coi việc thêm Advisor tự động giúp memory nhất quán giữa mọi kho dữ liệu.

## 11. Các lỗi thường gặp với getName/getOrder

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng khắc phục |
| --- | --- | --- |
| Advisor chạy sai thứ tự khai báo | Framework sắp xếp theo `getOrder()` | In `getName/getOrder` và đặt giá trị phân biệt |
| Response chạy thứ tự “ngược” | Chuỗi là stack, response đi ngược request | Ghi nhớ `A.before → B.before → B.after → A.after` |
| Hai Advisor khi đúng khi sai thứ tự | Trùng `getOrder()` | Đặt order khác nhau khi có quan hệ phụ thuộc |
| `getName()` giống nhau gây khó đọc trace | Tái sử dụng tên cho nhiều nhiệm vụ | Đặt tên có ý nghĩa, ổn định, phân biệt |
| Không thấy Advisor tự viết khi `.stream()` | Chỉ triển khai `CallAdvisor` | Thêm `StreamAdvisor` hoặc dùng `BaseAdvisor` phù hợp |
| Ghi memory trùng sau một lượt | Advisor lưu memory và code ứng dụng lại `memory.add` | Chọn một cơ chế ghi nhất quán |
| Lịch sử hội thoại bị lộ | Truy xuất memory trước khi kiểm tra quyền, ID dùng chung | Kiểm tra tại service trước khi gọi ChatClient; phân tách tenant/user/thread |
| Không thấy các tool message trong memory | Memory Advisor ở ngoài tool loop, repository không lưu tool message | Hiểu thứ tự +200/+300 và khả năng repository trước khi điều chỉnh |
| Độ trễ/chi phí tăng bất ngờ | Advisor gọi `nextCall` nhiều lần, retrieval dư hoặc prompt trùng | Đếm số model calls và token; kiểm tra chuỗi và retry |
| Logging thiếu message hoặc lộ dữ liệu | Trace đặt ở vị trí khác dự kiến hoặc log toàn bộ prompt | Chỉ log metadata/trace ID đã kiểm soát; xác định order cần thiết |
| Không đọc được kết quả của Advisor trước | Lưu state sai vị trí hoặc tự sửa map context | Truyền request mới qua `mutate()`, dùng context với key rõ ràng |
| Nhầm API do copy ví dụ cũ | Dùng `CallAroundAdvisor` hoặc `AdvisedRequest` của bản cũ | Với Spring AI 2.0.x dùng `CallAdvisor`, `ChatClientRequest`, `ChatClientResponse` |

## 12. Kiểm thử chuỗi xử lý

Để kiểm chứng thứ tự, tốt nhất dùng **fake/mock `ChatModel`** trong test thay vì gọi model có phí. Quan sát danh sách sự kiện từ các Advisor như ví dụ `TraceCallAdvisor`. Bảng kiểm thử gợi ý:

| Ca | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Sắp xếp không theo khai báo | Đăng ký `late(100)` trước `early(-100)` | Event thực tế bắt đầu từ `early.before` |
| Request và response | `A(-100)`, `B(100)` | `A.before, B.before, B.after, A.after` |
| Hai order giống nhau | `A(0)`, `B(0)` | Không dựa vào thứ tự tương đối; test cấu hình nên phát hiện trùng khi phụ thuộc nhau |
| Advisor không gọi `nextCall` | Policy chặn trước model | Model không được gọi; response/lỗi thuộc trách nhiệm Advisor |
| Advisor có exception | Model ném exception sau `nextCall` | Không báo thành công; có log lỗi theo chính sách |
| Stream hoàn tất | `StreamLifecycleAdvisor` | Có event subscribe và terminate theo đúng signal |
| Stream bị hủy | Client ngắt subscription | `doFinally` thấy `CANCEL`, không ghi nhầm “thành công” |
| Memory theo ID | Hai conversation ID khác nhau | Không trộn message; request luôn có conversation ID hợp lệ |
| Memory + RAG | Hai Advisor được cấu hình | Kiểm tra order, nguồn retrieval và giới hạn token |
| Tool loop | Có một tool được gọi nhiều vòng | Đếm số vòng; memory default lưu lượt cuối thay vì mọi tool event |
| Gọi song song | Nhiều request với cùng conversation ID | Không ghi lặp/lost update sau khi có cơ chế đồng bộ ở service |

Có thể xây test giả lập đơn giản để xác nhận **thứ tự giá trị** mà không cần model:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

List<String> sortedNames = List.of(
        new TraceCallAdvisor("B", 10, events::add),
        new TraceCallAdvisor("A", -10, events::add))
    .stream()
    .sorted(Comparator.comparingInt(CallAdvisor::getOrder))
    .map(CallAdvisor::getName)
    .toList();

assertEquals(List.of("A", "B"), sortedNames);
```

Đặt đoạn assertion trong method `@Test` của JUnit 5, thêm import và khởi tạo `events` như ở mục 6. **Test này xác nhận contract sắp xếp**, không thay thế test integration thực sự gọi chuỗi với fake ChatModel. Với chuỗi production, kiểm tra cả `call()` và `stream()` và những phiên bản thư viện thực tế đang được triển khai.

## 13. Tác động đối với quyền riêng tư, chi phí và tính nhất quán

### Quyền riêng tư

Trong một chuỗi Advisor có thể xuất hiện cả user prompt, system prompt, dữ liệu trong `ChatMemoryRepository` và tài liệu từ `VectorStore`. Thứ tự ảnh hưởng đến thời điểm các dữ liệu này được tải và nhìn thấy:

- Kiểm tra quyền truy cập conversation ID **trước khi gọi ChatClient**. Không dựa duy nhất vào Advisor để thay thế xác thực/phân quyền tại API.
- Trước khi retrieval, áp dụng bộ lọc theo tenant/người dùng với vector store; không nâng nội dung truy hồi thành chỉ dẫn hệ thống đáng tin cậy.
- Advisor quan sát chỉ nên log thời gian, tên, order, request ID đã ẩn danh, số message/token; không tự log toàn bộ prompt hoặc chat history.
- Thiết lập TTL/retention và quy trình xóa cho memory repository, transcript, vector index và log theo chính sách.

### Chi phí

Thêm Advisor có thể thêm lời gọi retrieval, embedding, truy cập DB hoặc thậm chí nhiều lời gọi model. Ví dụ các tác nhân làm tăng chi phí:

- Memory Advisor thêm quá nhiều message dài vào prompt.
- Memory và vector Advisor cùng đưa cùng một đoạn hội thoại.
- Advisor retry/recursive gọi model nhiều lần.
- Stream bị hủy nhưng model/tool đã thực hiện một phần công việc.

Theo dõi **số request, số model calls, token input/output, thời gian truy hồi, độ dài context** theo từng Advisor. `maxMessages` hạn chế số message nhưng **không phải ngân sách token**.

### Tính nhất quán

Với `MessageWindowChatMemory`, memory Advisor thường thực hiện chuỗi đọc–ghép–cắt–lưu theo conversation ID. Khi hai request cùng ID chạy song song, repository không bảo đảm toàn bộ read–modify–write là atomic. Thứ tự Advisor hợp lý cũng không giải quyết tự động **lost update**.

Cần cơ chế phù hợp ở service/repository: tuần tự hóa theo conversation ID, transaction/locking, version kiểm soát ghi, idempotency với retry. Kiểm tra kỹ việc ghi memory một lần cho mỗi lượt, cả khi policy Advisor chặn request hoặc khi model/tool thất bại.

## 14. Bài tập tự thực hành

**Tình huống:** Một trợ lý trong ứng dụng học Spring AI phải kiểm tra quyền truy cập, nạp memory từ repository, tìm tài liệu liên quan bằng Vector Store, gọi model và lưu câu trả lời. Nhóm muốn kiểm soát thứ tự để tránh lộ thông tin và phát sinh phí ngoài dự kiến.

1. Viết `TraceCallAdvisor` theo ví dụ, đăng ký ba instance có `getOrder()` lần lượt `100`, `-100` và `0` nhưng đảo thứ tự khai báo trong `defaultAdvisors(...)`. Ghi lại chính xác 6 event `before/after`.
2. Đổi cả ba về `order=0`. Giải thích tại sao không thể cam kết chúng chạy theo thứ tự khai báo trong mọi môi trường.
3. Giải thích vì sao Advisor có tên `"audit"` và `getOrder()=-100` chạy đầu tiên ở chiều request nhưng cuối cùng ở chiều response.
4. Thêm `MessageChatMemoryAdvisor` và `QuestionAnswerAdvisor`. In tên và order thực tế của từng Advisor. Xác định nơi kiểm tra quyền truy cập để không đọc memory của người dùng khác.
5. Giải thích sự khác nhau giữa `CallAdvisor` và `StreamAdvisor`. Viết thêm ca kiểm thử khi người dùng hủy stream trước khi model kết thúc.
6. Giả sử `MessageChatMemoryAdvisor` có order `HIGHEST_PRECEDENCE+200`, `ToolCallingAdvisor` có `HIGHEST_PRECEDENCE+300`. Xác định ai chạy trước, ai bao quanh ai và những tool event nào memory sẽ nhìn thấy theo cấu hình mặc định.
7. Đề xuất cách đo chi phí và ngăn ghi memory trùng khi một lượt bị retry hoặc Advisor gọi nhiều lần.

**Tiêu chí đạt:** phân biệt được **getName để nhận diện** và **getOrder để sắp xếp**; xác định đúng thứ tự hai chiều của chuỗi; viết được Advisor dùng `nextCall`; hiểu `call/stream`, vị trí memory, tool loop, Vector Store và những giới hạn về quyền riêng tư, chi phí, tính nhất quán.

## 15. Tài liệu tham khảo và lưu ý phiên bản

Các ví dụ dựa trên Spring AI **2.0.x**:

- [Spring AI 2.0 — Advisors API: getName, getOrder, CallAdvisor và StreamAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0 — ChatClient API, đăng ký Advisor](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0.1 Javadoc — Advisor](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/Advisor.html)
- [Spring AI 2.0.1 Javadoc — ChatClientRequest](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI 2.0.1 Javadoc — CallAdvisorChain](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/CallAdvisorChain.html)
- [Spring AI 2.0 — Tool Calling, thứ tự và memory ngoài tool loop](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI — ToolCallingAdvisor và cách đặt memory trong/ngoài tool loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — Upgrade Notes, thay đổi thứ tự và Session Memory](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

**Lưu ý nâng cấp:** từ Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và một số API memory truyền thống được đánh dấu deprecated để chuyển sang **Session Memory**; nhưng các nguyên tắc cốt lõi của Advisor chain về `getName()`, `getOrder()`, thứ tự request/response và phân tách `call/stream` vẫn cần được nắm vững. Không nên sao chép order mặc định hoặc API memory của phiên bản này vào một nhánh khác mà không đối chiếu tài liệu và Javadoc.
