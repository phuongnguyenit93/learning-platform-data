# Cấu hình thứ tự thực thi và scheduler theo API phiên bản

> **Chương:** MessageChatMemoryAdvisor  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và Advisor gắn với `ChatClient`; kết hợp Vector Store khi cần, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hai cấu hình của `MessageChatMemoryAdvisor.Builder`: `order(int)` và `scheduler(Scheduler)`.
2. Giải thích quy tắc Advisor có order thấp chạy trước khi xử lý request và chạy sau khi phản hồi quay về.
3. Đặt Memory Advisor trước/sau các Advisor truy xuất dữ liệu và xác định vị trí tương đối với `ToolCallingAdvisor` ở Spring AI 2.x.
4. Phân tích vì sao scheduler chủ yếu ảnh hưởng đường `stream()`; không dùng scheduler để thay đổi `call()` đồng bộ.
5. Chọn Reactor Scheduler thích hợp cho những thao tác đọc/ghi memory có thể blocking và xác định giới hạn khi stream bị lỗi, hủy.
6. Phân biệt chữ ký API và order mặc định giữa Spring AI 1.x, 2.0 và 2.1.
7. Thiết kế phép thử kiểm tra order, thread, độ trễ, lỗi, hội thoại đồng thời và quyền sở hữu dữ liệu.

**Câu hỏi chính:** Khi `ChatClient` có Memory Advisor, RAG Advisor và vòng gọi công cụ, làm thế nào biết Memory Advisor sẽ đọc/ghi lúc nào, chạy ở đâu và cấu hình ra sao để hệ thống đúng ngữ cảnh?

Các ví dụ Java tập trung vào API `MessageChatMemoryAdvisor.builder(chatMemory).order(...).scheduler(...).build()` được Javadoc Spring AI 2.0.1 xác nhận. Những phiên bản khác phải đối chiếu dependency thực tế trước khi dùng. Spring AI 2.1 đánh dấu Chat Memory API cũ là deprecated và định hướng chuyển sang Session Memory.

---

## 2. Vai trò của MessageChatMemoryAdvisor

`ChatModel` tự nó không có lịch sử hội thoại lâu dài giữa các lần gọi độc lập. `MessageChatMemoryAdvisor` là điểm nối từ `ChatClient` tới `ChatMemory`.

Ở chiều request, Advisor lấy lịch sử theo `conversationId`, bổ sung các thông điệp vào prompt và ghi nhận thông điệp người dùng hiện tại theo cơ chế của phiên bản. Ở chiều response, Advisor lưu thông điệp trợ lý. Repository ở dưới có thể lưu trong RAM, JDBC hoặc một backend phù hợp.

Ví dụ hai lượt:

~~~text
Lượt 1
User:      Tôi học Spring AI bằng Java.
Assistant: Chúng ta sẽ dùng các ví dụ Java.

Lượt 2
User:      Hãy cho tôi một ví dụ theo ngữ cảnh vừa nói.
~~~

Khi hai lượt cùng dùng ID hội thoại đã được server xác minh quyền sở hữu, Memory Advisor giúp lượt 2 nhìn thấy lịch sử lượt 1. Điều này phụ thuộc vào repository, cấu hình cửa sổ và thứ tự Advisor, không phải mô hình tự lưu ký ức.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người học
    participant A as Ứng dụng
    participant C as ChatClient
    participant M as MessageChatMemoryAdvisor
    participant R as ChatMemory / Repository
    participant L as ChatModel
    U->>A: Câu hỏi
    A->>A: Xác thực quyền conversationId
    A->>C: prompt + conversationId
    C->>M: Request
    M->>R: get(conversationId)
    R-->>M: History
    M->>R: Ghi user message theo phiên bản
    M->>L: Prompt có history
    L-->>M: ChatResponse
    M->>R: Ghi assistant message
    M-->>C: Response
    C-->>A: Nội dung
    A-->>U: Trả lời
~~~

Sơ đồ diễn tả luồng thông thường. Việc đọc memory, gọi mô hình và ghi memory **không tự tạo thành một transaction nguyên tử**. Nếu ghi sau phản hồi lỗi hoặc hai yêu cầu đồng thời, ứng dụng phải có cơ chế xử lý riêng.

---

## 3. Ba biến cấu hình dễ bị nhầm

| Thành phần | Ý nghĩa | Điều nó quyết định | Điều nó không quyết định |
| --- | --- | --- | --- |
| `order(int)` trên Advisor | Giá trị ưu tiên trong chuỗi `ChatClient`. | Vị trí tương đối so với Memory, RAG, ToolCalling và custom Advisor khác. | Không chọn thread, không bảo đảm ghi dữ liệu bền vững. |
| `scheduler(Scheduler)` trên Advisor | Reactor Scheduler cho đường xử lý streaming của Advisor. | Nơi một số phần trong `adviseStream` được lên lịch, đặc biệt `before` đọc memory. | Không điều chỉnh Advisor order, không ép mọi I/O thành non-blocking, không tự tuần tự hóa hội thoại. |
| `maxMessages(int)` của `MessageWindowChatMemory` | Kích thước cửa sổ bộ nhớ theo số lượng thông điệp. | Thông điệp nào còn trong ngữ cảnh được quản lý. | Không phải ngân sách token, không chọn thread hoặc vị trí Advisor. |

`conversationId` là khóa thứ tư không thể thiếu: nó xác định lịch sử cần đọc/ghi. Nhưng ID là dữ liệu định tuyến, **không phải bằng chứng phân quyền**. Server phải gắn nó với người dùng/tenant được phép.

### 3.1. Vì sao cần thiết lập order?

Giả sử có một Advisor truy xuất từ Vector Store. Nếu memory chạy trước retrieval, truy xuất có thể sử dụng bối cảnh từ cuộc hội thoại để giải nghĩa câu “vấn đề vừa nói”. Nếu retrieval chạy trước, nó có thể dựa chủ yếu vào câu hỏi hiện tại.

Cả hai thứ tự đều có thể hợp lý trong một ứng dụng cụ thể. Điều quan trọng là lựa chọn theo mục đích và kiểm thử thay vì phụ thuộc thứ tự đăng ký.

### 3.2. Vì sao cần scheduler?

Đường `stream()` thường dùng Reactor; `ChatMemoryRepository` sử dụng JDBC thì thao tác đọc/ghi có thể blocking. Một Scheduler thích hợp giúp chuyển **đoạn công việc được lên lịch** ra khỏi luồng nhạy cảm với I/O. Đổi Scheduler không thay đổi thứ tự các Advisor.

---

## 4. Khác biệt theo phiên bản Spring AI

### 4.1. Ma trận API và mặc định

| Phiên bản | Builder API | Order và tool loop | Lưu ý triển khai |
| --- | --- | --- | --- |
| **Milestone trước 1.0** | Có bài hướng dẫn cũ dùng kiểu `CallAroundAdvisor` hoặc constructor khác. | Không suy order từ API ổn định. | Dùng Javadoc của chính milestone hoặc nâng cấp. |
| **Spring AI 1.0.x** | Javadoc liệt kê `order(int)` và `scheduler(Scheduler)`. Một số bản đầu còn có `conversationId(String)` trên builder, bản sau đã bỏ. | `Advisor.DEFAULT_CHAT_MEMORY_PRECEDENCE_ORDER` ở họ `HIGHEST_PRECEDENCE + 1000`; tool calling chưa tích hợp vòng điều phối trong Advisor chain như 2.x. | Nên truyền conversation ID theo từng call. |
| **Spring AI 2.0.x** | Javadoc 2.0.1 có `order(int)`, `scheduler(Scheduler)` và `build()`. | Tài liệu tool calling 2.0 mô tả memory `HIGHEST_PRECEDENCE + 200` và ToolCallingAdvisor `+300`. | Có thể quyết định memory ở ngoài/trong vòng tool; xác nhận constant khi chạy. |
| **Spring AI 2.1.x** | `order(int)` và `scheduler(Scheduler)` vẫn có; `MessageChatMemoryAdvisor` được đánh dấu deprecated. | Tài liệu 2.1 mô tả mặc định memory `+200`, tool `+300`. | Với dự án mới, cân nhắc Session Memory; Chat Memory API cũ dự kiến loại bỏ ở 3.0. |

**Lưu ý:** Tài liệu nâng cấp có đoạn ghi default đổi từ `HIGHEST_PRECEDENCE + 1000` sang `+200`, trong khi tài liệu một số bản 2.0 cũng ghi `+200`. Đừng quyết định behavior theo một dòng tutorial; kiểm tra `advisor.getOrder()` và constant từ artifact thực tế.

### 4.2. Chữ ký builder cần nhớ

~~~java
MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(customOrder)
                .scheduler(customScheduler)
                .build();
~~~

Các phương thức liên quan:

~~~text
Builder.order(int)
Builder.scheduler(reactor.core.scheduler.Scheduler)
Builder.build()
MessageChatMemoryAdvisor.getOrder()
MessageChatMemoryAdvisor.getScheduler()
~~~

Có ví dụ trong upgrade notes dùng tên `advisorOrder(...)`, nhưng Javadoc builder 2.0.1 và 2.1 liệt kê `order(int)`. Nếu IDE báo không có `advisorOrder`, kiểm tra Javadoc của dependency rồi dùng `order`. Không sửa bừa theo hướng dẫn thuộc version khác.

### 4.3. Conversation ID theo API

Đoạn code dùng Chat Memory API:

~~~java
String answer = chatClient.prompt()
        .user("Tôi đang học đến đâu?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

Ở Spring AI 2.1, khóa `MemoryAdvisor.CONVERSATION_ID` dùng chung cho memory/session advisors và có cùng giá trị với khóa `ChatMemory.CONVERSATION_ID` cũ. Chọn hằng phù hợp với phiên bản biên dịch.

**Không sử dụng một ID cố định cho tất cả người dùng.** Phải có phiên đăng nhập, xác thực quyền sở hữu hội thoại và phạm vi tenant. Các phiên bản mới yêu cầu ID ở mỗi lượt; thiếu ID có thể làm Advisor ném `IllegalArgumentException`.

### 4.4. Kiểm tra phiên bản trong dự án

Với Maven:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
~~~

Với Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Đây là các lệnh tham khảo để người học tự chạy trong dự án của mình. Bài viết không giả định một code snippet từ nhánh 2.1 có thể biên dịch nguyên vẹn trong nhánh 1.0.

---

## 5. Thứ tự thực thi trong Advisor chain

### 5.1. Quy tắc getOrder

Spring AI dùng `getOrder()` để sắp xếp Advisor. Giá trị nhỏ chạy trước khi xử lý request, và thường chạy sau khi response quay ra, theo dạng các lớp bao nhau. Hai Advisor bằng order **không có thứ tự tương đối được bảo đảm**.

Ví dụ thứ tự **tự chọn để minh họa**, không phải giá trị mặc định thư viện:

~~~text
TracingAdvisor: 10
MemoryAdvisor:  20
RagAdvisor:     30
~~~

Chiều request:

~~~text
Tracing.before
  Memory.before  -> lấy lịch sử
    RAG.before   -> truy xuất tài liệu
      ChatModel
~~~

Chiều response:

~~~text
      ChatModel
    RAG.after
  Memory.after   -> lưu phản hồi
Tracing.after
~~~

~~~mermaid
sequenceDiagram
    participant App as ChatClient
    participant T as Timing(10)
    participant M as Memory(20)
    participant R as RAG(30)
    participant L as ChatModel
    App->>T: Request
    Note over T: before
    T->>M: Request
    Note over M: before
    M->>R: Request có history
    Note over R: before
    R->>L: Prompt
    L-->>R: Response
    Note over R: after
    R-->>M: Response
    Note over M: after
    M-->>T: Response
    Note over T: after
    T-->>App: Result
~~~

Trong streaming, lời gọi `after` chịu ảnh hưởng của tín hiệu kết thúc luồng và có thể không chạy nếu luồng lỗi/hủy trước khi có phản hồi đủ điều kiện.

### 5.2. Không dùng thứ tự đăng ký thay getOrder()

~~~java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor, retrievalAdvisor)
        .build();
~~~

Đây là cách **đăng ký**, không có nghĩa thứ tự execution sẽ giống thứ tự truyền đối số trong mọi trường hợp. Nếu retrieval cần thấy history thì xác minh:

~~~java
int memoryOrder = memoryAdvisor.getOrder();
int retrievalOrder = retrievalAdvisor.getOrder();

if (memoryOrder >= retrievalOrder) {
    throw new IllegalStateException(
            "Ứng dụng này cần memory chạy trước retrieval"
    );
}
~~~

Đây là phép kiểm tra cho một **yêu cầu thiết kế cụ thể**; không phải tất cả hệ thống RAG đều bắt buộc memory trước retrieval.

### 5.3. Order không trao thêm quyền truy cập

Advisor chạy trước không có nghĩa dữ liệu nó truy xuất đáng tin hơn. Một Vector Store phải lọc tenant, user và nguồn dữ liệu ở tầng truy vấn. Prompt yêu cầu mô hình “chỉ dùng dữ liệu đúng người” không thay thế cơ chế phân quyền.

---

## 6. Cấu hình ChatClient cơ bản

Đoạn code dùng API ổn định kiểu Spring AI 2.0.1:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

public final class MemoryClientFactory {

    public ChatClient create(
            ChatModel model,
            ChatMemory chatMemory
    ) {
        MessageChatMemoryAdvisor memoryAdvisor =
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .order(Ordered.HIGHEST_PRECEDENCE + 200)
                        .build();

        return ChatClient.builder(model)
                .defaultAdvisors(memoryAdvisor)
                .build();
    }
}
~~~

Giải thích:

- `.order(...)` minh họa cách đặt vị trí tường minh; không bắt buộc phải override khi default đúng mục tiêu.
- Không đặt scheduler thì builder dùng `BaseAdvisor.DEFAULT_SCHEDULER`.
- `ChatMemory` cần được cung cấp từ bean/repository phù hợp.
- `conversationId` vẫn phải được truyền theo từng request.
- Với tool loop trên 2.x, `+200` thường đặt memory phía ngoài `ToolCallingAdvisor` `+300`.

### 6.1. Cửa sổ memory độc lập với order

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
~~~

`maxMessages(12)` giới hạn số lượng message, không phải 12 lượt hoặc 12 token. Một lịch sử dài và truy xuất Vector Store có thể làm prompt tốn nhiều token dù window nhỏ.

### 6.2. Tránh lưu hoặc đưa history hai lần

Nếu `MessageChatMemoryAdvisor` đã đưa lịch sử vào prompt, một custom Advisor không nên tự thêm lại nguyên danh sách từ `ChatMemory.get(conversationId)`. Việc thêm lặp dễ gây nhiễu, làm tăng token và làm sai dữ kiện ưu tiên.

Ngược lại, khi gọi trực tiếp `ChatModel.call(...)`, Memory Advisor gắn với `ChatClient` sẽ không tự chạy. Khi đó ứng dụng phải tự quản lý `get/add` hoặc chuyển sang `ChatClient`.

---

## 7. Scheduler ảnh hưởng đường xử lý nào?

### 7.1. `call()` là đường đồng bộ

~~~java
String answer = chatClient.prompt()
        .user("Hãy giải thích ChatMemory.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

Đây là `call()` đồng bộ. Đọc memory, gọi mô hình và ghi memory thực hiện trong luồng xử lý của lời gọi đó. `MessageChatMemoryAdvisor.builder(...).scheduler(...)` **không tự biến `call()` thành bất đồng bộ** hoặc đẩy toàn bộ truy vấn JDBC sang pool riêng. Muốn tối ưu độ trễ ở đường này, cần quan sát model, JDBC, connection pool, timeout, contention và tải đồng thời.

### 7.2. `stream()` sử dụng Reactor

~~~java
Flux<String> chunks = chatClient.prompt()
        .user("Hãy tiếp tục bài học vừa nói.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .stream()
        .content();
~~~

`MessageChatMemoryAdvisor` cung cấp `adviseStream`; cấu trúc triển khai đã công bố có thể diễn giải bằng **giả mã**:

~~~text
Mono.just(request)
    .publishOn(getScheduler())
    .map(request -> before(request, streamAdvisorChain))
    .flatMapMany(streamAdvisorChain::nextStream)
    .transform(aggregateResponseAndCallAfter)
~~~

Điều quan trọng:

- Scheduler từ `getScheduler()` được dùng tại `publishOn(...)`; bước `before` lấy lịch sử từ `ChatMemory` được đưa lên Scheduler đó.
- Bước `nextStream` tiếp tục chuỗi và trả luồng từ model/advisor phía sau.
- Việc lưu response trong `after` được gọi qua bộ tổng hợp response; nó không phải callback cho **mỗi token**.
- **Không giả định** mọi thao tác `after`, mọi tín hiệu publisher và mọi bước downstream đều chạy trên đúng Scheduler đã cấu hình. Reactor/provider có thể đổi thread ở các toán tử khác.

Nếu bắt buộc chuyển riêng **mọi thao tác JDBC** lên một pool, cần kiểm chứng thread thực tế và có thể dùng `StreamAdvisor` tùy biến hoặc một repository có hợp đồng reactive phù hợp. Đổi `scheduler(...)` một mình không đủ để kết luận không còn blocking ở những bước khác.

### 7.3. Scheduler mặc định

Builder lấy Scheduler mặc định từ `BaseAdvisor.DEFAULT_SCHEDULER`. Tài liệu Spring AI mô tả nhóm mặc định dạng `Schedulers.boundedElastic()`, phù hợp cho những đoạn có khả năng blocking. Reactor vẫn có giới hạn tài nguyên; không nên nghĩ rằng đây là pool vô hạn.

Nếu default đã đáp ứng được mục tiêu, không nhất thiết phải cấu hình Scheduler riêng.

### 7.4. Các lựa chọn Reactor Scheduler

| Scheduler | Mục đích | Đánh giá với JDBC blocking |
| --- | --- | --- |
| `Schedulers.boundedElastic()` | Shared pool dành cho tác vụ có thể blocking, có kiểm soát giới hạn. | Khởi điểm hợp lý trong nhiều trường hợp. |
| `Schedulers.newBoundedElastic(threads, queued, name)` | Pool riêng, hạn chế worker và hàng đợi. | Hữu ích khi cần cô lập tải, phải quản lý lifecycle. |
| `Schedulers.parallel()` | Tác vụ CPU ngắn, không chặn lâu. | Không nên dùng để chờ JDBC blocking kéo dài. |
| `Schedulers.single()` | Một worker shared. | Dễ tắc khi nhiều hội thoại truy cập DB đồng thời. |
| `Schedulers.immediate()` | Thực thi ngay trên thread hiện tại. | Có nguy cơ chạy blocking trên thread nhạy cảm của ứng dụng reactive. |
| `Schedulers.newSingle(...)` | Một worker chuyên biệt. | Chỉ dùng khi thật sự cần; không đảm bảo thứ tự giữa nhiều JVM. |

Đừng nhầm việc dùng một worker với tính nhất quán hội thoại. Hai request cùng ID có thể đọc cùng lịch sử và ghi cạnh tranh. Scheduler không thay thế queue/lock/version ở tầng nghiệp vụ.

---

## 8. Cấu hình scheduler riêng bằng Spring Boot

### 8.1. Một ví dụ đầy đủ

Giả định ứng dụng đã có bean `ChatMemory` và `ChatClient.Builder` tương ứng với model provider:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Configuration
public class MemoryAdvisorConfiguration {

    @Bean(name = "memoryAdvisorScheduler", destroyMethod = "dispose")
    Scheduler memoryAdvisorScheduler() {
        // 4 worker, giới hạn tối đa 128 task chờ mỗi worker.
        // Chỉ là ví dụ; cần benchmark với database thật.
        return Schedulers.newBoundedElastic(
                4, 128, "memory-advisor-io"
        );
    }

    @Bean
    MessageChatMemoryAdvisor messageChatMemoryAdvisor(
            ChatMemory chatMemory,
            @Qualifier("memoryAdvisorScheduler") Scheduler scheduler
    ) {
        return MessageChatMemoryAdvisor.builder(chatMemory)
                .order(Ordered.HIGHEST_PRECEDENCE + 200)
                .scheduler(scheduler)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            MessageChatMemoryAdvisor memoryAdvisor
    ) {
        return builder.defaultAdvisors(memoryAdvisor).build();
    }
}
~~~

- `newBoundedElastic` tạo một Scheduler mới có giới hạn; không phải một Scheduler dùng chung do Reactor quản lý.
- `destroyMethod = "dispose"` bảo đảm bean Scheduler do ứng dụng tạo được giải phóng khi Spring context dừng.
- `.order(...)` quyết định vị trí Advisor trong chain; `.scheduler(...)` quyết định Scheduler dùng cho phần streaming được lên lịch.
- `ChatMemory` cần cấu hình repository riêng, ví dụ `MessageWindowChatMemory` với JDBC backend.
- Nếu dự án đã auto-configure `ChatClient` hoặc một Memory Advisor khác, tránh tạo bean trùng hoặc gắn cùng chức năng hai lần.

**Không tự dispose `Schedulers.boundedElastic()` dùng chung** của Reactor. Chỉ quản lý việc dispose Scheduler riêng do bạn tạo.

### 8.2. Khi nào nên giữ mặc định?

Cấu hình ngắn gọn hơn:

~~~java
MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(desiredOrder)
                .build(); // BaseAdvisor.DEFAULT_SCHEDULER
~~~

Giữ mặc định nếu không có lý do hiệu năng rõ ràng. Khi muốn thay đổi, hãy so sánh p50/p95, saturation, lỗi scheduling, tốc độ JDBC và số lượng cuộc hội thoại đồng thời. Một pool 4 worker có thể quá nhỏ khi 100 request cùng chờ DB, còn tăng lên 100 worker có thể tạo áp lực cho connection pool chỉ có 10 kết nối.

### 8.3. Không hiểu nhầm backpressure

Scheduler chỉ quyết định một số task được thực thi ở đâu. JDBC blocking vẫn chiếm worker trong lúc chờ I/O; backpressure không tạo thêm kết nối database, không tự sửa lỗi nạp quá nhiều lịch sử và không bảo đảm ghi đúng thứ tự. Cần giới hạn request, timeout, connection pool và cơ chế hủy phù hợp với sản phẩm.

---

## 9. Order của memory so với Vector Store và RAG

Một trợ lý học lập trình có hội thoại:

~~~text
Lượt trước: Tôi đang gỡ lỗi JDBC với PostgreSQL.
Lượt này:  Có tài liệu nào về vấn đề đó không?
~~~

### 9.1. Memory trước RAG

~~~mermaid
flowchart TD
    U["Câu hỏi: vấn đề đó"] --> M["Memory Advisor: đưa history vào prompt"]
    M --> R["RAG Advisor: truy xuất theo ngữ cảnh"]
    R --> L["ChatModel"]
    L --> O["Phản hồi có nguồn"]
~~~

Một RAG pipeline có khả năng dùng history sẽ hiểu rõ hơn cụm “vấn đề đó”. Nhưng đây không phải điều chắc chắn cho mọi RAG Advisor: một số triển khai chỉ dùng thông điệp user mới để tìm kiếm.

### 9.2. RAG trước Memory

~~~mermaid
flowchart TD
    U["Câu hỏi: vấn đề đó"] --> R["RAG: truy vấn trước khi có history"]
    R --> M["Memory: bổ sung history sau"]
    M --> L["ChatModel"]
    L --> O["Trả lời"]
~~~

Trường hợp này có thể truy xuất nhầm tài liệu hoặc thiếu keyword dù ChatModel cuối cùng nhận thêm lịch sử. Với RAG dùng truy vấn độc lập mỗi lượt, thứ tự này vẫn có thể hợp lý. Hãy đánh giá trên hội thoại đại diện thay vì tuyên bố luôn sai.

### 9.3. Quy tắc thứ tự do ứng dụng chọn

Nếu muốn retrieval sử dụng memory:

~~~text
TimingAdvisor.order() < MemoryAdvisor.order()
MemoryAdvisor.order() < RetrievalAdvisor.order()
RetrievalAdvisor.order() < ChatModelAdvisor.order()
~~~

Đây là quan hệ mong muốn, không phải các hằng số mặc định. Đặc biệt nếu ToolCallingAdvisor tham gia, hãy kiểm tra vị trí tất cả Advisor trong chain đã sắp xếp.

### 9.4. Bảo mật không phụ thuộc order

RAG/Vector Store phải lọc quyền tenant, user, nguồn và trạng thái hiệu lực ngay tại bước truy vấn. Một đoạn truy xuất có độ tương đồng cao chưa chắc chính xác hoặc còn hợp lệ. Nội dung lịch sử và kết quả RAG có thể chứa prompt injection; không tự nâng chúng thành `SystemMessage` có quyền cao hơn.

---

## 10. Đặt Memory Advisor so với vòng ToolCallingAdvisor

### 10.1. Vị trí mặc định trên Spring AI 2.x

Spring AI 2.0/2.1 đưa vòng gọi công cụ vào Advisor chain. Theo tài liệu cho các bản 2.x tương ứng:

~~~text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
~~~

Order nhỏ hơn làm Memory Advisor nằm **ngoài** vòng tool. Nó lấy lịch sử trước vòng, sau đó chỉ ghi cặp user/assistant cuối khi vòng hoàn tất. ToolCallingAdvisor tự quản lý các message trung gian trong vòng hiện tại.

~~~mermaid
flowchart TD
    M1["Memory trước vòng tool"] --> T["ToolCallingAdvisor"]
    T --> L["ChatModel"]
    L --> D{"Model muốn gọi tool?"}
    D -->|Có| X["Gọi tool, bổ sung tool result"]
    X --> T
    D -->|Không| M2["Memory sau vòng tool"]
    M2 --> O["Kết quả cuối"]
~~~

### 10.2. Vì sao đây thường là mặc định phù hợp?

Các repository của Chat Memory cũ không đồng nhất khả năng lưu thông điệp tool; `JdbcChatMemoryRepository` không lưu đầy đủ `AssistantMessage` có tool calls và `ToolResponseMessage`. Đặt Memory Advisor ngoài loop giúp tránh phụ thuộc các kiểu message mà repository cũ có thể không hỗ trợ.

### 10.3. Khi muốn memory nằm trong vòng tool

Ở Spring AI 2.1, có thể cố ý chọn order lớn hơn ToolCallingAdvisor:

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(Ordered.HIGHEST_PRECEDENCE + 400)
                .build();
~~~

Nhưng hãy thực hiện điều này chỉ khi:

- Backend thực sự hỗ trợ những loại tool message bạn cần ghi.
- Bạn có cách tránh lưu trùng lịch sử giữa memory và ToolCallingAdvisor.
- Bạn đã thử lỗi tool, hủy stream và nhiều vòng tool.
- Bạn đã đo số message, token, latency và thứ tự của các vòng.

Tài liệu 2.1 nói `DefaultChatClient` có thể tự phát hiện `MemoryAdvisor` nằm trong loop để vô hiệu hóa việc giữ history nội bộ của ToolCallingAdvisor được auto-register. Nếu bạn **tự tạo ToolCallingAdvisor**, cần cấu hình `disableInternalConversationHistory()` đúng theo API phiên bản.

### 10.4. Hướng Session Memory ở 2.1

`MessageChatMemoryAdvisor` và Chat Memory API cũ deprecated từ Spring AI 2.1, dự kiến loại bỏ ở 3.0. Session Memory xây dựng dựa trên `Session`, `SessionEvent` và các Session Advisors để giữ event và dựng active view; đây là hướng cần cân nhắc khi xây ứng dụng mới cần lịch sử tool đầy đủ. `VectorStoreChatMemoryAdvisor` phục vụ memory ngữ nghĩa và có trạng thái API khác, đừng mặc định nó bị deprecated chỉ vì có chữ ChatMemoryAdvisor trong tên.


---

## 11. Lỗi, hủy stream và tính nhất quán

### 11.1. Model hoàn tất nhưng lưu memory lỗi

~~~text
1. ChatModel trả lời thành công.
2. Memory Advisor gọi ChatMemory.add(...).
3. JDBC báo timeout hoặc kết nối bị ngắt.
4. Lượt tiếp theo không được mặc định rằng câu trả lời đã được nhớ.
~~~

Thay đổi `order` hoặc `scheduler` không tự xử lý transaction thất bại. Ứng dụng cần có trạng thái request, metric lỗi, retry có giới hạn và cách thông báo đúng những bước đã thành công. Khi một yêu cầu bắt buộc được lưu, nên có `requestId` và cơ chế idempotency ở tầng nghiệp vụ.

### 11.2. Stream bị hủy giữa chừng

Client có thể đóng kết nối trước chunk cuối. Lúc đó callback tổng hợp response hoặc bước `after` có thể chưa chạy; **không khẳng định trợ lý đã ghi đủ AssistantMessage** nếu repository chưa xác nhận. Nếu cần lưu sự kiện hủy để xử lý sau, dùng kho sự kiện riêng có chính sách phù hợp, tránh đưa thông điệp chưa hoàn tất vào history như một phản hồi chắc chắn.

### 11.3. Hai request cùng conversationId

A và B có thể cùng đọc một snapshot H rồi gọi model song song; thao tác ghi có thể đảo thứ tự. Một Scheduler một thread **không** bảo đảm thứ tự trong ứng dụng nhiều node và cũng không biến `get → call → add` thành transaction. Nếu hội thoại cần tuần tự mạnh, thiết kế queue, khóa theo hội thoại hoặc version/optimistic locking ở tầng phù hợp.

### 11.4. Xóa và quyền riêng tư

`ChatMemory.clear(conversationId)` xóa thông điệp theo backend memory, **không tự xóa** bản nhúng Vector Store, tóm tắt, cache, log hay backup. Cần kiểm tra quyền sở hữu trước thao tác đọc/ghi/xóa và quản lý dữ liệu dẫn xuất theo cùng phạm vi xóa. Không đưa raw prompt, token API hoặc nội dung nhạy cảm vào log chỉ để đo Scheduler.

---

## 12. Kiểm thử đúng hai cấu hình

### 12.1. Test builder ở mức đơn vị

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

class MemoryAdvisorSettingsTest {

    @Test
    void keepsOrderAndScheduler() {
        ChatMemory memory = MessageWindowChatMemory.builder().build();
        Scheduler scheduler = Schedulers.newBoundedElastic(
                2, 32, "memory-test"
        );
        try {
            MessageChatMemoryAdvisor advisor =
                    MessageChatMemoryAdvisor.builder(memory)
                            .order(1234)
                            .scheduler(scheduler)
                            .build();

            assertEquals(1234, advisor.getOrder());
            assertSame(scheduler, advisor.getScheduler());
        }
        finally {
            scheduler.dispose();
        }
    }
}
~~~

Test xác nhận builder nhận đúng giá trị nhưng **chưa chứng minh** thứ tự runtime trong chuỗi hay Thread mà JDBC thực sự sử dụng. Phải có test tích hợp cho những điều đó, với ChatModel và repository giả lập.

### 12.2. Ma trận kiểm thử tích hợp

| Tình huống | Điều kiện cần xác minh |
| --- | --- |
| Advisor order 10/20/30 | `before` tăng dần, `after` giảm dần khi `call()` thành công. |
| Hai Advisor cùng order | Không phụ thuộc thứ tự ngẫu nhiên. |
| `advisor.getOrder()` | Bằng giá trị đã cấu hình cho đúng phiên bản. |
| `advisor.getScheduler()` | Cùng Scheduler đã truyền vào builder. |
| `call()` | Không coi scheduler là cách biến call thành bất đồng bộ. |
| `stream()` | Memory `before` đi qua đoạn được Scheduler lên lịch. |
| Stream hủy sớm | Không coi assistant response đã ghi khi readback chưa xác nhận. |
| JDBC chậm | Đo queue, độ trễ, lỗi và connection pool. |
| Memory trước RAG | Retrieval nhìn thấy đúng phạm vi history mà thiết kế mong muốn. |
| Memory ngoài/vào vòng tool | Kiểm tra số lượt đọc/ghi và kiểu message repository hỗ trợ. |
| Hai request cùng hội thoại | Có quy tắc thứ tự/phiên bản nếu nghiệp vụ đòi hỏi. |
| Hai tenant | Không truy xuất history/vector của người không có quyền. |
| Retry cùng requestId | Không lặp tác vụ nghiệp vụ quan trọng. |

Một fake repository có thể ghi `Thread.currentThread().getName()` ở `get/add`. Khi streaming, kiểm tra thread đọc memory, nhưng không viết test buộc **mọi** callback downstream hoặc `after` chạy đúng một thread: provider/Reactor có thể chuyển thread. Với lỗi/hủy, quan sát các sự kiện terminal và trạng thái memory thực sau khi kết thúc.

---

## 13. Bài thực hành

### Bài A — Dự đoán order

Tạo một Advisor quan sát với order 10, Memory Advisor order 20 và RAG mock order 30. Chạy một request không có tool và ghi event `before/after` bằng dữ liệu giả lập.

**Kết quả mong đợi:**

~~~text
Observer.before
Memory.before
Rag.before
Model
Rag.after
Memory.after
Observer.after
~~~

Sau đó chuyển Memory Advisor sang order 40 và giải thích liệu truy vấn RAG có thể nhìn thấy history hay không.

### Bài B — So sánh scheduler

Chạy cùng bộ hội thoại giả lập qua `stream()` với Scheduler mặc định và một `newBoundedElastic(4, 128, "memory-test")`. Đo p50/p95, thời gian đọc memory, số worker và lỗi quá tải.

**Đạt khi:** dùng kết quả đo để đánh giá Scheduler, không tự kết luận tạo thêm pool luôn nhanh hơn.

### Bài C — Call và stream

Sử dụng cùng Advisor đã cấu hình scheduler, gọi một lần bằng `call()` và một lần bằng `stream()` với model mock. Quan sát thread tại `ChatMemory.get/add`.

**Đạt khi:** phân biệt được tác dụng của Scheduler giữa hai đường và không nhầm scheduler với order.

### Bài D — Tool loop

Trên Spring AI 2.x, chạy một yêu cầu cần tool với Memory Advisor order `+200`; ghi số lần đọc/ghi memory và loại message. Sau đó thiết kế phép thử cho `+400` cùng repository hỗ trợ tool messages.

**Đạt khi:** hiểu vì sao mặc định memory nằm ngoài loop và không dùng JDBC chat memory cũ như event log đầy đủ.

### Bài E — Đồng thời và phân quyền

Tạo hai hội thoại thuộc hai người dùng giả lập; thử lấy ID hội thoại của người kia, thử hai yêu cầu cùng ID gần như đồng thời, rồi thử xóa dữ liệu dẫn xuất.

**Đạt khi:** mọi truy xuất trái quyền bị chặn từ server; tính nhất quán và yêu cầu xóa được kiểm tra ở từng kho.

---

## 14. Lỗi phổ biến

**“Order nhỏ nghĩa là Scheduler có ưu tiên cao.”** Sai: order là vị trí trong chain, scheduler là điều phối công việc.

**“Thay scheduler làm call() non-blocking.”** Sai: cấu hình builder này chủ yếu liên quan đường streaming.

**“Tất cả lời gọi add() luôn chạy trong Scheduler cấu hình.”** Không có bảo đảm chung; cần quan sát thread ở callback downstream.

**“Scheduler single sẽ xếp đúng lượt mọi conversationId.”** Không: nhiều instance, retry và các bước nằm ngoài scheduler vẫn có thể cạnh tranh.

**“Thứ tự đăng ký defaultAdvisors luôn quyết định thứ tự chạy.”** Không dựa vào điều đó khi Advisor có `getOrder()`.

**“Mọi phiên bản có method advisorOrder().”** Javadoc `MessageChatMemoryAdvisor.Builder` 2.0.1/2.1 liệt kê `order(int)`.

**“Có Memory Advisor nghĩa là lưu đủ mọi tool message.”** JDBC Chat Memory cũ có giới hạn với tool call/response.

**“maxMessages(12) là 12 token.”** Không: cửa sổ tính theo số message, còn token tùy độ dài nội dung.

**“conversationId là chứng cứ xác thực quyền.”** Không: phải kiểm tra quyền server-side trước khi truy cập repository.

---

## 15. Checklist triển khai

- [ ] Xác nhận phiên bản Spring AI từ dependency được resolve.
- [ ] Đối chiếu Javadoc của `MessageChatMemoryAdvisor.Builder`.
- [ ] Biết `getOrder()` của memory, RAG, tool và các custom Advisor.
- [ ] Đặt thứ tự theo nhu cầu thực sự, tránh trùng order cho các bước có phụ thuộc.
- [ ] Biết memory đang nằm trước hay sau vòng ToolCallingAdvisor.
- [ ] Chọn Scheduler phù hợp với đường `stream()` và repository đang dùng.
- [ ] Nếu tự tạo boundedElastic, đã giới hạn worker/queue và dispose đúng vòng đời.
- [ ] Có kiểm thử `call()`, `stream()`, lỗi, cancellation và readback.
- [ ] Đã đo connection pool, p95 latency, token, queue và tỷ lệ lỗi.
- [ ] Không dùng scheduler thay cho lock, transaction hoặc idempotency.
- [ ] `conversationId` được liên kết với quyền user/tenant đã xác thực.
- [ ] Memory, tóm tắt và Vector Store tuân theo chính sách lưu/xóa.
- [ ] Nếu dùng 2.1+, đã đánh giá hướng Session Memory thay API deprecated.

## 16. Câu hỏi tự đánh giá

1. `order` và `scheduler` trên builder giải quyết hai nhiệm vụ nào?
2. Vì sao Memory Advisor có order 20 chạy trước RAG order 30 trên request nhưng `after` chạy sau?
3. Vì sao `Schedulers.parallel()` không phù hợp với JDBC blocking dài?
4. Đổi Scheduler có chắc `after` chạy trên thread của Scheduler đó không?
5. Đối với 2.x, order memory `+200` và tool `+300` đặt memory ở đâu?
6. Nếu đặt memory `+400`, cần quan tâm loại message và cơ chế lưu history nào?
7. Hai request cùng ID có thể ghi sai thứ tự dù dùng `boundedElastic` không?
8. Vì sao stream bị hủy chưa đủ bằng chứng rằng AssistantMessage đã được persist?
9. Vì sao không nên lấy một ví dụ `advisorOrder(...)` ở tài liệu khác version làm căn cứ duy nhất?
10. `maxMessages(12)` có giới hạn token tuyệt đối không?
11. Vì sao lọc tenant phải thực thi ngay tại dữ liệu?
12. Spring AI 2.1 định hướng API bộ nhớ hội thoại nào thay cho Chat Memory cũ?

**Gợi ý đối chiếu:** (1) thứ tự chain và môi trường xử lý streaming; (2) cơ chế stack; (3) blocking chặn worker CPU; (4) không; (5) ngoài loop; (6) hỗ trợ tool messages và tránh history trùng; (7) có; (8) callback cuối có thể không chạy; (9) chữ ký API khác; (10) không; (11) prompt không thay thế phân quyền; (12) Session Memory.

---

## 17. Tài liệu tham khảo chính thức

- [MessageChatMemoryAdvisor.Builder 1.0.1 Javadoc](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): `order`, `scheduler` và API builder cũ.
- [MessageChatMemoryAdvisor.Builder 2.0.1 Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): chữ ký builder ổn định.
- [BaseAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): `DEFAULT_SCHEDULER` và `getScheduler`.
- [Spring AI Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): quy tắc `getOrder()`.
- [Spring AI Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): MessageChatMemoryAdvisor, conversation ID, hướng Session Memory.
- [Spring AI Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí trong/ngoài vòng tool.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): default order và deprecation.
- [MessageChatMemoryAdvisor source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): đối chiếu `before`, `after`, `adviseStream`; nhánh main có thể khác bản đã phát hành.

### Ghi nhớ trọng tâm

`MessageChatMemoryAdvisor.builder(...).order(...)` quyết định **vị trí logic trong chuỗi Advisor**; `scheduler(...)` chọn **Scheduler cho đoạn xử lý streaming được lên lịch**. Hai cấu hình độc lập, phụ thuộc vào API Spring AI đang dùng và phải được kiểm chứng khi có RAG, JDBC hoặc tool loop. Độ bền repository, thứ tự hội thoại, quyền riêng tư, chi phí token và khả năng quên vẫn cần cơ chế quản lý ở tầng dữ liệu và ứng dụng.
