# BaseAdvisor và các điểm mở rộng before, after

> **Chương:** Chuỗi Advisor  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — học cách quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và Advisor kết nối `ChatClient`; thực hành cửa sổ thông điệp, kết hợp Vector Store, kiểm soát riêng tư, chi phí và tính nhất quán.

## 1. Mục tiêu bài học

Sau khi học, bạn có thể:

1. Giải thích đường đi của request và response trong một Advisor chain, bao gồm thứ tự trước/sau theo `getOrder()`.
2. Phân biệt `BaseAdvisor` với `CallAdvisor`, `StreamAdvisor`; chọn đúng giao diện theo nhu cầu.
3. Tự viết `BaseAdvisor` có `before(ChatClientRequest, AdvisorChain)`, `after(ChatClientResponse, AdvisorChain)` và `getOrder()`.
4. Truyền trạng thái trong một lượt qua advisor context, không để request của những người dùng đồng thời ảnh hưởng nhau.
5. Đặt Advisor quan sát, bộ nhớ và truy xuất ngữ nghĩa đúng thứ tự.
6. Biết giới hạn của `after` ở streaming, ngoại lệ và vòng lặp gọi công cụ.
7. Xây dựng phép thử kiểm tra thứ tự, tính nhất quán, latency, chi phí và quyền riêng tư.

**Bối cảnh phiên bản:** Những ví dụ chính dùng giao diện `org.springframework.ai.chat.client.advisor.api.BaseAdvisor` từ các nhánh Spring AI 1.0.x, 2.0 và 2.1. API từ các bản milestone trước 1.0 có tên và chữ ký khác. Tool calling tự động và một số memory advisor thay đổi theo nhánh; hãy đối chiếu phiên bản Spring AI được dependency management giải quyết trước khi áp dụng vào sản phẩm.

---

## 2. Advisor chain giải quyết vấn đề gì?

Xét một trợ lý học Spring AI hỗ trợ nhiều lượt trò chuyện:

1. Người học hỏi: “Ở buổi trước tôi đang học gì?”
2. Ứng dụng xác thực người dùng và `conversationId`.
3. Bộ nhớ lấy lịch sử từ `ChatMemory` và `ChatMemoryRepository`.
4. Nếu cần tài liệu cũ, một bước retrieval tìm trong Vector Store đã lọc quyền.
5. `ChatModel` tạo câu trả lời.
6. Ứng dụng lưu thông điệp mới và ghi nhận độ trễ, token, lỗi.

Nếu nhồi mọi bước vào một phương thức, việc đổi thứ tự hay tái sử dụng khó khăn. `ChatClient` cung cấp các Advisor để bổ sung hành vi theo chuỗi, tương tự filter hoặc middleware. Mỗi Advisor được đặt vào một vị trí xác định; nó có thể kiểm tra và thay đổi request trước khi mô hình thấy, rồi xử lý response khi quay trở ra.

### 2.1. Hình dung chuỗi

~~~mermaid
flowchart LR
    U["Ứng dụng gọi ChatClient"] --> A["Advisor A: đo lường"]
    A --> B["Advisor B: bộ nhớ"]
    B --> C["Advisor C: truy xuất"]
    C --> M["ChatModel"]
    M --> C2["Response qua C"]
    C2 --> B2["Response qua B"]
    B2 --> A2["Response qua A"]
    A2 --> O["Ứng dụng nhận kết quả"]
~~~

Sơ đồ là tình huống thông thường khi tất cả Advisor tiếp tục chuỗi. Một `CallAdvisor` tùy biến có thể trả phản hồi sớm hoặc gọi phần chuỗi phía sau nhiều lần; `BaseAdvisor` cung cấp cấu trúc trước/sau đơn giản cho một lần đi qua.

### 2.2. Chiều vào và chiều ra ngược nhau

Với A, B, C có `getOrder()` bằng 10, 20, 30:

~~~text
Chiều request:
  A.before(10)
    B.before(20)
      C.before(30)
        ChatModel

Chiều response:
      C.after(30)
    B.after(20)
  A.after(10)
Ứng dụng nhận kết quả.
~~~

Advisor chạy trước ở chiều request thường chạy sau ở chiều response. Vì vậy, thời gian A đo được có thể bao gồm thời gian của B, C và model.

### 2.3. Khi nào chain có thể không đi hết?

- Một Advisor có thể chặn request và tự tạo response; các Advisor ở phía sau nó không chạy.
- Tool calling hoặc retry có thể gọi một đoạn phía sau chuỗi nhiều lần.
- Exception hoặc hủy stream có thể dừng quá trình trước khi có response hoàn chỉnh.

Do đó, không coi `after` là một callback “chắc chắn chạy trong mọi hoàn cảnh”.

---

## 3. Các giao diện và điểm mở rộng

### 3.1. Vai trò các thành phần

| Kiểu API | Vai trò | Điểm cần nhớ |
| --- | --- | --- |
| `Advisor` | Giao diện nền, có `getName()` và `getOrder()`. | Tên để định danh; order để sắp vị trí. |
| `CallAdvisor` | Xử lý đường `call()` đồng bộ. | Tự triển khai `adviseCall(request, chain)` và điều khiển `chain.nextCall(request)`. |
| `StreamAdvisor` | Xử lý `stream()` reactive. | Tự triển khai `adviseStream(request, chain)`, trả `Flux<ChatClientResponse>`. |
| `BaseAdvisor` | Interface kế thừa cả CallAdvisor và StreamAdvisor. | Chỉ cần thực hiện `before`, `after`, `getOrder`; có implementation mặc định cho call/stream. |
| `CallAdvisorChain` | Phần chuỗi tiếp theo ở chế độ đồng bộ. | `nextCall(request)`. |
| `StreamAdvisorChain` | Phần chuỗi tiếp theo ở chế độ streaming. | `nextStream(request)`. |
| `ChatClientRequest` | Prompt cùng context ở chiều request. | `prompt()`, `context()`, `mutate()`. |
| `ChatClientResponse` | Kết quả cùng context ở chiều response. | `chatResponse()`, `context()` và `mutate()`. |

`BaseAdvisor` là một **interface**. Trong Java, lớp tùy biến dùng `implements BaseAdvisor` chứ không `extends BaseAdvisor`.

### 3.2. Hai chữ ký quan trọng

~~~java
ChatClientRequest before(
        ChatClientRequest request,
        AdvisorChain chain
);

ChatClientResponse after(
        ChatClientResponse response,
        AdvisorChain chain
);
~~~

- `before` chạy khi request đi xuống chain: có thể đọc dữ liệu, tạo request mới bằng `mutate()` hoặc giữ nguyên request.
- `after` chạy khi một response quay về: có thể quan sát, biến đổi có kiểm soát hoặc giữ nguyên response.
- `BaseAdvisor` cung cấp hai phương thức mặc định `adviseCall` và `adviseStream` để kết nối phần chain tiếp theo.
- Trong một `BaseAdvisor` thông thường, **không tự gọi `chain.nextCall` hoặc `chain.nextStream` từ `before/after`**; framework đã điều phối việc gọi tiếp.

Nếu phải trả lời sớm không gọi model, retry một phần chuỗi hoặc sửa từng chunk, lựa chọn đúng thường là tự triển khai `CallAdvisor` hoặc `StreamAdvisor`.

### 3.3. Ma trận chọn giao diện

| Yêu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Thêm ngữ cảnh trước model và quan sát response | `BaseAdvisor` | Có before/after cho call và stream. |
| Gắn correlation ID, đo duration | `BaseAdvisor` | Dữ liệu per-call trong context. |
| Chặn nội dung và trả phản hồi ngay | `CallAdvisor`, cùng `StreamAdvisor` nếu cần | Kiểm soát trực tiếp việc gọi chain. |
| Retry, loop hoặc gọi phần chain nhiều lần | `CallAdvisor` / `StreamAdvisor` | Phải tự xác định khi nào gọi `nextCall` / `nextStream`. |
| Chỉnh sửa từng chunk stream | `StreamAdvisor` | `BaseAdvisor.after` chỉ xử lý chunk có finish reason. |
| Dọn dẹp cả khi lỗi/hủy stream | `StreamAdvisor` với Reactor terminal signals | `after` không đảm bảo nhận terminal error/cancel. |

### 3.4. Cảnh giác ví dụ Spring AI milestone cũ

Một số bài viết trước Spring AI 1.0 chính thức còn dùng `CallAroundAdvisor`, `StreamAroundAdvisor`, `AdvisedRequest` và `AdvisedResponse`. Ở Spring AI 1.0.0 các tên liên quan được thay bằng `CallAdvisor`, `StreamAdvisor`, `ChatClientRequest` và `ChatClientResponse`.

Không nên chép nguyên code milestone vào 1.x/2.x mà chưa xem đúng tài liệu và Javadoc.

---

## 4. Thứ tự xử lý do getOrder quyết định

Theo hợp đồng `Ordered`:

- **Order nhỏ hơn chạy sớm hơn** ở chiều request.
- **Order lớn hơn chạy gần model hơn** và thường chạy sớm hơn khi response quay về.
- `Ordered.HIGHEST_PRECEDENCE` là mốc giá trị thấp nhất, `Ordered.LOWEST_PRECEDENCE` là mốc cao nhất.
- **Hai Advisor cùng order không có thứ tự tương đối đáng tin cậy**. Nếu có phụ thuộc, đặt order khác nhau.

Một đoạn ví dụ về thứ tự **do ứng dụng tự chọn**:

~~~text
A.getOrder() -> 10
B.getOrder() -> 20
C.getOrder() -> 30
Model        -> cuối chuỗi
~~~

Các số này không phải mặc định của Advisor tích hợp Spring AI. Thứ tự thật của Memory Advisor, RAG, ToolCallingAdvisor cần kiểm tra theo đúng phiên bản.

~~~mermaid
sequenceDiagram
    autonumber
    actor App as Ứng dụng
    participant A as A (10)
    participant B as B (20)
    participant C as C (30)
    participant M as ChatModel
    App->>A: request
    Note over A: A.before
    A->>B: request đã cập nhật
    Note over B: B.before
    B->>C: request đã cập nhật
    Note over C: C.before
    C->>M: prompt
    M-->>C: response
    Note over C: C.after
    C-->>B: response
    Note over B: B.after
    B-->>A: response
    Note over A: A.after
    A-->>App: response cuối
~~~

B nhìn thấy thay đổi request mà A đã đưa vào. A.after có thể nhìn thấy thay đổi response từ B/C. Một Advisor ở **ngoài cùng** có thể là nơi thích hợp để đo tổng thời gian hoặc gắn trace ID; một Advisor ở bên trong có thể đo riêng phần model/retrieval.

---

## 5. Viết BaseAdvisor đo thời lượng cho một request

Bài thực hành đầu tiên tạo một Advisor chuyên đo thời gian chạy của phần chain nằm sau nó.

### 5.1. Cài đặt Java

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class RequestTimingAdvisor implements BaseAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(RequestTimingAdvisor.class);

    private static final String START_KEY =
            RequestTimingAdvisor.class.getName() + ".startNanos";

    private final int order;

    public RequestTimingAdvisor(int order) {
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain
    ) {
        return request.mutate()
                .context(START_KEY, System.nanoTime())
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain
    ) {
        Object raw = response.context().get(START_KEY);
        if (raw instanceof Long startedNanos) {
            long elapsedNanos = System.nanoTime() - startedNanos;
            log.info("Inner advisor chain completed in {} ms",
                    elapsedNanos / 1_000_000);
        }

        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }

    // getName() có sẵn dưới dạng default từ BaseAdvisor.
}
~~~

**Đọc code theo từng bước:**

1. `before` được gọi đầu tiên trên đường vào, lấy `System.nanoTime()` để đo duration.
2. Giá trị được đưa vào `request.context()` thông qua `request.mutate().context(...).build()`.
3. Phần chuỗi tiếp theo chạy; context đi cùng request/response.
4. `after` lấy mốc thời gian từ `response.context()` và tính độ dài thời gian.
5. Hàm trả `response` nguyên vẹn, không sửa nội dung mô hình.

`System.nanoTime()` phù hợp đo khoảng thời gian, **không** phải dấu thời gian lịch để hiển thị “người dùng gửi lúc 10:30”. Nếu muốn giờ nhận request, dùng `Instant.now()` tại điểm nghiệp vụ thích hợp và lưu theo chính sách riêng.

### 5.2. Trạng thái per-request không được lưu vào field mutable

Nếu dùng:

~~~java
// Không nên dùng cho trạng thái của từng request.
private long startNanos;

@Override
public ChatClientRequest before(
        ChatClientRequest request, AdvisorChain chain
) {
    startNanos = System.nanoTime();
    return request;
}
~~~

thì một instance Advisor có thể bị nhiều request gọi đồng thời. Request B ghi đè `startNanos` trước khi request A chạy `after`, khiến kết quả đo sai.

Dùng context của request tránh được tình trạng này. Đặt key có namespace (như `RequestTimingAdvisor.class.getName()`) giúp không đụng các key của Advisor khác.

### 5.3. Khi context không có key

`after` kiểm tra `instanceof Long`. Điều này tránh exception trong trường hợp response tùy biến hoặc chuyển context khác dự kiến. Trong triển khai production, một key thiếu bất thường có thể cần metric riêng. Đừng in raw prompt hoặc dữ liệu nhạy cảm chỉ để điều tra lỗi đo thời gian.

### 5.4. Đừng hiểu duration lồng nhau như các đoạn độc lập

Nếu A bao B, thời lượng A có thể bao gồm B. Ví dụ:

~~~text
A.duration = 180 ms
B.duration = 120 ms
ChatModel = 95 ms
~~~

**Không cộng 180 + 120 + 95 để được thời gian request.** Đây là các span lồng nhau. Spring AI có cơ chế Observability cho Advisor; khi xây hệ thống thật, ưu tiên dùng trace/metric hiện có, và chỉ thêm metric riêng khi cần.

---

## 6. Đăng ký BaseAdvisor vào ChatClient

### 6.1. Đăng ký trên builder cho mọi lượt

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

public ChatClient newClient(ChatModel model) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    new RequestTimingAdvisor(
                            Ordered.HIGHEST_PRECEDENCE + 100
                    )
            )
            .build();
}
~~~

`defaultAdvisors(...)` áp dụng cho các lần gọi sử dụng client đó.

### 6.2. Đăng ký riêng một lần gọi

~~~java
String answer = chatClient.prompt()
        .user("Giải thích BaseAdvisor với ví dụ Java.")
        .advisors(
                new RequestTimingAdvisor(
                        Ordered.HIGHEST_PRECEDENCE + 100
                )
        )
        .call()
        .content();
~~~

Chọn builder cho quy tắc cần áp dụng thường xuyên; chọn từng call cho quy tắc chỉ áp dụng một tình huống. Tránh đăng ký trùng **cùng một chức năng** ở cả hai nơi khiến log hoặc side effect lặp.

### 6.3. Gắn với MessageChatMemoryAdvisor

Khi dự án sử dụng API Chat Memory tương thích:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

public ChatClient newClientWithMemory(
        ChatModel model,
        ChatMemory memory
) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    new RequestTimingAdvisor(
                            Ordered.HIGHEST_PRECEDENCE + 100
                    ),
                    MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
}
~~~

Mỗi lần gọi truyền ID hội thoại **được server kiểm tra quyền sở hữu**:

~~~java
String answer = client.prompt()
        .user("Hôm trước tôi đang học đến đâu?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

Đây là ví dụ cho nhánh `ChatMemory`/`MessageChatMemoryAdvisor`. Một số API Chat Memory cũ được đánh dấu deprecated từ Spring AI 2.1, nơi có Session Memory và các Advisor tương ứng. Cần chọn cấu hình theo phiên bản và mục tiêu thực tế.

**Thứ tự đăng ký trong danh sách không thay thế `getOrder()`**. Khi bạn muốn timing chạy ngoài memory, đảm bảo order nhỏ hơn. Không tự đưa cùng history vào prompt một lần nữa nếu Memory Advisor đã thực hiện công việc này.

---

## 7. Viết BaseAdvisor biến đổi request trong before

Không phải Advisor nào cũng chỉ quan sát. Ví dụ, muốn nhắc mô hình đọc lại câu hỏi khi giải thích bài học Java, ta có thể bổ sung một đoạn vào `UserMessage` trong `before`.

### 7.1. ReReadingAdvisor

~~~java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class ReReadingAdvisor implements BaseAdvisor {

    private final int order;

    public ReReadingAdvisor(int order) {
        this.order = order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain
    ) {
        var currentUser = request.prompt().getUserMessage();
        if (currentUser == null
                || currentUser.getText() == null
                || currentUser.getText().isBlank()) {
            return request;
        }

        String question = currentUser.getText();
        String augmented = question
                + "\nHãy đọc lại câu hỏi trước khi trả lời: "
                + question;

        return request.mutate()
                .prompt(request.prompt().augmentUserMessage(augmented))
                .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain
    ) {
        return response;
    }

    @Override
    public int getOrder() {
        return order;
    }
}
~~~

Phần code minh họa một phép biến đổi request, **không khẳng định kỹ thuật lặp câu hỏi luôn cải thiện chất lượng**. Kiểm thử trên hội thoại đại diện và đo token, độ trễ, tỷ lệ trả lời đúng.

Trường hợp có tool calling, request của vòng model thứ hai có thể kết thúc bằng `ToolResponseMessage`, không có user message hiện tại. Kiểm tra null trong ví dụ giúp không đổ lỗi ngay, nhưng nếu ý định chỉ thay đổi lời người dùng lần đầu, hãy đặt Advisor **trước** vòng tool và kiểm thử order cụ thể.

### 7.2. Những biến đổi nên tránh

Custom `BaseAdvisor` không nên tự ý:

- Thay `conversationId` bằng ID do người dùng nhập chưa được xác thực.
- Lấy dữ liệu từ tenant khác rồi đưa vào prompt.
- Nâng nội dung chat hay tài liệu từ nguồn ngoài thành `SystemMessage` có quyền ưu tiên cao.
- Ghi toàn bộ prompt/response hoặc bí mật người dùng vào log.
- Tự thêm trùng lịch sử trong khi Memory Advisor đã làm.
- Lưu tài liệu chỉ được truy xuất tạm thời thành ký ức dài hạn không có chính sách.

Cửa sổ thông điệp `MessageWindowChatMemory.maxMessages` cũng chỉ giới hạn **số message**, không giới hạn token. Mỗi lần `before` chèn văn bản dài đều tăng nguy cơ prompt quá lớn.

---

## 8. Context trong chuỗi Advisor

### 8.1. Context chỉ sống trong một lần gọi

`ChatClientRequest` chứa hai nhóm dữ liệu:

- `prompt()` mô tả phần nội dung gửi tới mô hình và các thành phần prompt đang được chuẩn bị.
- `context()` là một map ngữ cảnh để các Advisor và chính nó trao đổi thông tin trong một lần xử lý.

`ChatClientResponse` cũng mang context, vì vậy thông tin đặt trong `before` có thể được đọc khi `after` nhận kết quả. Tình huống điển hình:

~~~text
TimingAdvisor.before:
  context["app.timing.startedNanos"] = 1234

MemoryAdvisor.before:
  đọc conversationId từ context và lấy lịch sử

RetrievalAdvisor.before:
  lấy metadata phạm vi truy xuất

ChatModel:
  tạo kết quả

TimingAdvisor.after:
  đọc context["app.timing.startedNanos"]
~~~

### 8.2. Metadata nào nên đặt trong context?

| Trường | Phù hợp với context? | Lưu ý |
| --- | --- | --- |
| `startedNanos` | Có | Trạng thái tạm để đo một lần gọi. |
| `traceId` | Có, sau khi có từ tầng quan sát đáng tin | Không tự trở thành bằng chứng phân quyền. |
| `documentCount` | Có | Chỉ là số đo, không chứng minh tài liệu đúng. |
| `conversationId` đã xác thực | Có, khi Memory Advisor cần tham số | Vẫn phải kiểm tra quyền tại server. |
| Sở thích học lâu dài | Chưa đủ | Cần ChatMemory/Session Memory hoặc nguồn dữ liệu nghiệp vụ được thiết kế. |
| Trạng thái đã thanh toán | Không nên xem context là nguồn sự thật | Kiểm tra từ hệ thống thanh toán có thẩm quyền. |
| Mật khẩu, access token | Không nên tùy tiện lưu hoặc ghi log | Tránh sao chép bí mật qua nhiều thành phần. |

Các khóa context nên có namespace như `com.example.TimingAdvisor.startNanos` để không đè key của thư viện hoặc Advisor khác.

### 8.3. Context khác gì với ChatMemory và Vector Store?

| Cơ chế | Vòng đời | Mục đích |
| --- | --- | --- |
| **Advisor context** | Một lần gọi và các vòng đi qua chain liên quan | Truyền tham số, trạng thái tạm giữa các Advisor. |
| **ChatMemory / Session Memory** | Nhiều lượt hội thoại, tùy cấu hình và chính sách lưu | Khôi phục các thông điệp hoặc sự kiện hội thoại cần thiết. |
| **Vector Store** | Tùy chính sách lập chỉ mục và xóa | Tìm nội dung liên quan theo ngữ nghĩa; cần lọc quyền và hiệu lực. |
| **Nguồn nghiệp vụ** | Theo vòng đời dữ liệu của miền ứng dụng | Lưu trạng thái có thẩm quyền, ví dụ quyền học, thanh toán, tiến độ. |

Nếu chỉ gọi `request.mutate().context("learningGoal", ...)` ở lượt thứ nhất, không được mặc định giá trị sẽ tự xuất hiện ở lượt thứ hai. Context không phải nơi lưu bộ nhớ bền vững. Muốn mô hình nhớ qua lượt, cần một cơ chế thích hợp và chính sách cho phép lưu.

### 8.4. Đừng dùng context như khóa chống trùng dài hạn

Một Advisor trong vòng tool hoặc retry có thể xử lý một yêu cầu nhiều lần. Một cờ `alreadySaved=true` đặt vào context không bảo đảm chặn được các lần client gửi lại request ở những thời điểm khác nhau.

Với thao tác phải thực hiện đúng một lần như lưu giao dịch, gửi thông báo hoặc ghi một bản sự kiện, ứng dụng cần `requestId`, trạng thái trong kho bền vững và cơ chế idempotency riêng. Thứ tự trong chain không thay thế tính đúng đắn của tầng nghiệp vụ.

---

## 9. BaseAdvisor trong call() và stream()

### 9.1. Đường đồng bộ

Lệnh gọi:

~~~java
String answer = client.prompt()
        .user("Hãy giải thích vai trò BaseAdvisor.")
        .call()
        .content();
~~~

`BaseAdvisor` có cách điều phối có thể hình dung bằng **giả mã**:

~~~text
adjustedRequest = before(request, chain)
response = chain.nextCall(adjustedRequest)
adjustedResponse = after(response, chain)
return adjustedResponse
~~~

Với trường hợp thành công và không có vòng lặp, `before` chạy một lần trước phần chuỗi sau, `after` chạy một lần khi response quay về.

### 9.2. Đường streaming

Ví dụ:

~~~java
Flux<String> chunks = client.prompt()
        .user("Hãy giải thích Spring AI Advisor chain.")
        .stream()
        .content();
~~~

`BaseAdvisor.adviseStream(...)` đã có cách nối chuỗi mặc định, nhưng có điểm khác so với `call()`:

1. `before(...)` được thực thi trên `Scheduler` trả về từ `getScheduler()`. Mặc định là `Schedulers.boundedElastic()`; nó có thể thực hiện công việc blocking như đọc JDBC khi cần.
2. `after(...)` **chỉ chạy cho chunk mang finish reason**, thường ở cuối luồng. Những chunk không có finish reason đi qua mà không gọi `after`.
3. Nếu luồng bị lỗi hoặc bị hủy trước khi có chunk kết thúc, `after` có thể không chạy.

Điều này đặc biệt quan trọng với `RequestTimingAdvisor`: nó không đo riêng `time-to-first-token`, và cũng không bảo đảm có metric kết thúc khi client hủy stream. Để bắt cả kết thúc, lỗi và hủy, hãy dùng `StreamAdvisor` tự triển khai với các terminal signals của Reactor.

### 9.3. Ma trận hành vi

| Tình huống | `before` | `after` |
| --- | --- | --- |
| `call()` thành công | Chạy trước phần còn lại. | Chạy khi response quay về. |
| `call()` bị lỗi ở phía sau | Có thể đã chạy. | Không bảo đảm chạy nếu không có response. |
| `stream()` hoàn tất với finish reason | Chạy theo scheduler. | Chạy trên chunk kết thúc phù hợp. |
| Một chunk ở giữa stream | Không gọi lại theo từng chunk. | Không xử lý từng chunk. |
| Stream lỗi hoặc client hủy sớm | Có thể đã chạy. | Không bảo đảm chạy. |
| Advisor nằm trong vòng tool đệ quy | Có thể chạy mỗi vòng. | Có thể chạy mỗi vòng có response kết thúc. |

Không dùng `after` làm `finally` duy nhất cho mở/đóng kết nối, giải phóng tài nguyên hay ghi nhận trạng thái nghiệp vụ phải đảm bảo chạy khi lỗi.

### 9.4. Khi cần xử lý từng chunk

Một `StreamAdvisor` tùy biến có thể dùng Reactor để can thiệp từng chunk:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
) {
    return Mono.just(request)
            .publishOn(Schedulers.boundedElastic())
            .map(this::augmentRequest)
            .flatMapMany(chain::nextStream)
            .map(this::inspectChunk);
}
~~~

Đây là **mảnh code minh họa**, giả định lớp có hai hàm `augmentRequest` và `inspectChunk`. Khi dùng thật, thêm imports Reactor, định nghĩa các hàm đúng kiểu và kiểm soát trạng thái theo từng subscription.

Với stream, không thực hiện JDBC blocking hoặc tác vụ xử lý nặng trực tiếp trên luồng giao các chunk. Nếu cần toàn bộ nội dung cuối để logging hoặc kiểm tra, có thể xem cơ chế tổng hợp như `ChatClientMessageAggregator` phù hợp với phiên bản thay vì tự nối chuỗi thiếu kiểm soát.

---

## 10. Kết hợp Memory Advisor và truy xuất Vector Store

### 10.1. Thứ tự làm thay đổi dữ liệu bước sau nhìn thấy

Một chuỗi thiết kế theo mục tiêu hỏi–đáp hội thoại:

~~~mermaid
flowchart TD
    In["Người dùng đã được xác thực"] --> T["Timing.before"]
    T --> Mem["Memory Advisor: thêm lịch sử"]
    Mem --> RAG["Retrieval Advisor: tìm nội dung liên quan"]
    RAG --> Model["ChatModel"]
    Model --> RAG2["Retrieval response path"]
    RAG2 --> Mem2["Memory response path"]
    Mem2 --> T2["Timing.after"]
    T2 --> Out["Trả phản hồi"]
~~~

Sơ đồ là mô hình khái niệm khi các Advisor tiếp tục chuỗi bình thường. Bước memory có thể bổ sung lịch sử trước RAG, để retrieval có thêm ngữ cảnh giải nghĩa câu “vấn đề đó” hoặc “buổi trước”. Nếu đảo thứ tự, retrieval có thể xử lý câu hỏi hiện tại độc lập hơn.

Tính phù hợp còn phụ thuộc thiết kế truy vấn retrieval. Nhiều tài liệu cũ có thể tạo nhiễu, nên không mặc định **memory trước retrieval luôn tốt hơn**. Cần đo chất lượng truy xuất và phản hồi trên hội thoại đại diện.

### 10.2. Tính tổng ngân sách token

Prompt có thể bao gồm:

~~~text
system instruction
+ nội dung do BaseAdvisor.before thêm vào
+ lịch sử ChatMemory
+ đoạn tài liệu từ Vector Store
+ câu hỏi hiện tại
+ kết quả tool (nếu có)
~~~

`MessageWindowChatMemory.maxMessages(12)` giới hạn **số thông điệp**, không giới hạn token. Nếu ReReadingAdvisor lặp một câu hỏi dài và retrieval đưa thêm nhiều đoạn tài liệu, chi phí có thể tăng đáng kể.

Đo token thực gửi tới model và p95 latency, không chỉ `ChatMemory.get(...).size()`. Áp dụng ngân sách token cho từng nguồn, lọc tài liệu liên quan và rút gọn theo mục tiêu ứng dụng.

### 10.3. Không dùng Advisor thay thế phân quyền

Một câu hướng dẫn `SystemMessage` rằng “chỉ trả lời bằng dữ liệu của người hiện tại” không ngăn một truy vấn Vector Store lấy nhầm tài liệu tenant khác. Tầng API và kho dữ liệu phải thực thi:

1. Xác thực người dùng/tenant trên server.
2. Xác minh quyền đọc `conversationId` trước khi sử dụng ChatMemory.
3. Lọc `tenantId`, nguồn và trạng thái hiệu lực trong truy vấn Vector Store.
4. Chỉ đưa dữ liệu được phép và đủ căn cứ vào prompt.
5. Kiểm thử chống rò rỉ giữa hai tenant ở cả `call()` và `stream()`.

Nội dung lấy từ lịch sử hoặc nguồn bên ngoài có thể mang prompt injection; một `BaseAdvisor` không nên tự nâng những đoạn này thành chỉ thị hệ thống có độ ưu tiên cao.

---

## 11. BaseAdvisor và ToolCallingAdvisor trong Spring AI 2.1

### 11.1. Vòng tool làm thay đổi số lần Advisor chạy

Ở Spring AI 2.1, `ChatClient` có `ToolCallingAdvisor` tham gia chuỗi theo cấu hình tự động. Một yêu cầu có thể yêu cầu nhiều lượt model gọi công cụ, nhận kết quả và gọi model tiếp.

- Advisor có **order nhỏ hơn** `ToolCallingAdvisor` nằm bên ngoài vòng tool; thường chạy **một lần cho cả lượt người dùng**.
- Advisor có **order lớn hơn** nằm bên trong vòng tool; có thể chạy **mỗi lần mô hình được gọi**.
- Nếu một Advisor đệ quy khác như validator có retry, logic tương tự: Advisor ở sau nó có thể chạy nhiều lần.

### 11.2. Order mặc định tham khảo trong 2.1

| Advisor | Order mặc định (theo tài liệu 2.1) | Vị trí |
| --- | --- | --- |
| `SessionTurnAdvisor`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor` | `HIGHEST_PRECEDENCE + 200` | Trước tool loop. |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Bao quanh các vòng tool. |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Bên trong tool loop. |
| `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor` | `0` | Bên trong loop khi để mặc định. |
| `ChatModelCallAdvisor` / `ChatModelStreamAdvisor` | `LOWEST_PRECEDENCE` | Cuối chain, gọi model. |

Các giá trị này là của **nhánh 2.1**; có thể thay qua builder và thay đổi khi nâng cấp. Không giả định các order này đúng cho 1.x.

Ví dụ bố trí:

~~~text
RequestTimingAdvisor (order thấp, ngoài loop)
  ToolCallingAdvisor
    Memory / Retrieval Advisor (order cao hơn, trong loop)
      ChatModel
~~~

Đặt TimingAdvisor ngoài vòng nếu muốn đo toàn bộ yêu cầu. Đặt một Advisor trong vòng nếu muốn đo mỗi round. Nếu ghi audit mỗi lượt, tránh tạo nhiều sự kiện trùng do vị trí Advisor.

### 11.3. Để ý prompt ở những vòng sau

Ở vòng thứ hai, request có thể chứa kết quả tool thay vì câu hỏi người dùng mới. Không giả định `request.prompt().getUserMessage()` luôn có dữ liệu. Nếu phép biến đổi chỉ dành cho câu hỏi mới, đặt Advisor trước loop và kiểm tra sự tồn tại của user message.

Tương tự, khi một Memory Advisor quản lý history bên trong tool loop, ứng dụng phải xác định rõ ai đưa các tool messages vào prompt để tránh gắn lặp hoặc làm mất thông điệp cần thiết.

### 11.4. Side effect và tính lặp lại

Một Advisor thực hiện gửi thông báo hoặc ghi vào DB có thể bị chạy lại do:

- ToolCallingAdvisor gọi nhiều vòng.
- Validator yêu cầu gọi lại model.
- Client retry sau timeout.
- Người dùng gửi lại cùng thao tác.

Đừng dựa vào biến mutable hay context để hứa **exactly-once**. Xây dựng `requestId`/`operationId`, unique constraint và quy tắc trạng thái nghiệp vụ riêng.

---

## 12. Điều gì xảy ra khi trước/sau gặp lỗi?

### 12.1. Lỗi trong before

~~~text
A.before() -> OK
B.before() -> ném exception
C.before() -> chưa chạy
ChatModel  -> chưa gọi
A.after()  -> không bảo đảm chạy
~~~

Không mở transaction hoặc giữ tài nguyên quan trọng trong `before` rồi mặc định `after` luôn đóng chúng. Với yêu cầu cleanup chắc chắn, quản lý `try/finally` ở nơi thực sự điều khiển lời gọi (chẳng hạn `CallAdvisor` tự viết) hoặc terminal signals ở `StreamAdvisor`.

### 12.2. Lỗi từ mô hình hoặc repository

Một yêu cầu có thể gọi model thành công nhưng lỗi khi Memory Advisor ghi phản hồi vào JDBC. Ngược lại, model có thể timeout trước khi có response. BaseAdvisor quan sát request/response không tự mang lại một transaction chung cho:

~~~text
đọc ChatMemory -> truy xuất Vector Store -> gọi model -> ghi ChatMemory
~~~

Khi cần tính nhất quán, ứng dụng phải có chính sách retry, idempotency, thứ tự xử lý cùng conversation, error metric và cách phản hồi đúng trạng thái thực tế.

### 12.3. after và kết quả người dùng nhìn thấy

Giả sử custom Advisor thay đổi nội dung trả lời trong `after`. Nếu Memory Advisor lưu câu trả lời **trước** bước sửa nhưng ứng dụng trả câu đã sửa, lịch sử cho lượt sau có thể khác câu người dùng đã nhìn thấy.

Trước khi can thiệp response, xác định:

- Advisor nào lưu message vào `ChatMemory`/Session Memory?
- Nó nằm trước hay sau custom Advisor ở chiều request?
- `after` của nó chạy khi nào ở chiều response?
- Nội dung được lưu là bản gốc hay bản đã biến đổi?
- Streaming có giữ đúng metadata và finish reason không?

Nếu không cần biến đổi thật, giữ `return response` là lựa chọn dễ kiểm chứng hơn.

### 12.4. Khi Advisor chặn hoặc trả từ cache

Một `CallAdvisor` có thể trả một response mà không gọi `chain.nextCall`, ví dụ từ cache hoặc guardrail. Các Advisor **phía sau điểm chặn** không chạy. Advisor ở ngoài vẫn có thể nhận response trở về trên đường bình thường.

Vì vậy, đừng đặt một thao tác audit bắt buộc ở phía sau Advisor có thể short-circuit rồi giả định audit luôn chạy. Cần định nghĩa rõ phạm vi và luồng lỗi.

---

## 13. Quan sát và bảo mật trong production

### 13.1. Observability có sẵn

Spring AI hỗ trợ observation/trace cho Advisor, thường với tên `spring.ai.advisor` và thông tin như name, order. Thời lượng một Advisor có thể bao gồm thời gian các Advisor nằm trong nó.

Trong production, có thể đo:

| Chỉ số | Ý nghĩa | Cách hiểu đúng |
| --- | --- | --- |
| p50/p95 tổng thời gian | Tốc độ phản hồi. | Phân biệt request thông thường và phiên dài. |
| Input/output tokens | Thành phần chi phí model. | History + retrieval + prompt augmentation đều góp phần. |
| Số vòng tool | Số lần chạy model trong một request. | Advisor trong loop có thể chạy nhiều lần. |
| Lỗi memory read/write | Khả năng giữ ngữ cảnh. | Model trả lời thành công không chứng minh đã lưu JDBC thành công. |
| Lỗi retrieval | Sự sẵn sàng của nguồn ngoài. | Đo timeout, lỗi bộ lọc, tài liệu không còn hiệu lực. |
| Lỗi quyền dữ liệu | Rò rỉ hoặc đọc sai tenant. | Là điều kiện bắt buộc, không đánh đổi lấy chất lượng. |

Không log nguyên văn prompt/response chỉ để lấy metric. Nếu cần dữ liệu debug, áp dụng redaction, quyền truy cập, sampling và retention thích hợp.

### 13.2. Context, bộ nhớ và khả năng quên

`ChatMemory.clear(conversationId)` xóa lịch sử theo backend memory đang quản lý; nó không tự xóa embedding, tóm tắt, log hoặc bản sao khác. Một `BaseAdvisor` có thể tham gia ghi dấu nguồn hoặc quan sát trạng thái xóa, nhưng quy trình quên thực tế cần phối hợp các kho theo quyền và chính sách dữ liệu.

Việc giữ nhiều message nhằm chất lượng câu trả lời có thể tăng token và mức phơi lộ dữ liệu. Đặt giới hạn cửa sổ phù hợp, chỉ giữ dữ liệu cần thiết và kiểm chứng quyền khi truy xuất.

---

## 14. Thực hành theo từng bước

### Bài A — Xác minh thứ tự trước/sau

Tạo ba `BaseAdvisor` nhỏ A, B, C với `getOrder()` lần lượt bằng 10, 20, 30. Trong môi trường test, ghi tên event vào một bộ thu thập riêng, không chứa nội dung chat. Chạy một `call()` thành công không kích hoạt tool.

**Kết quả kỳ vọng:**

~~~text
A.before
B.before
C.before
C.after
B.after
A.after
~~~

Thử hoán đổi thứ tự đăng ký. Nếu order không đổi, trình tự mong đợi vẫn như trên. Thử hai Advisor cùng order và giải thích vì sao không được dùng thứ tự không xác định làm hợp đồng.

### Bài B — Đo duration an toàn

1. Đăng ký `RequestTimingAdvisor` với order thấp hơn các Advisor cần quan sát.
2. Gọi hai request đồng thời.
3. Kiểm tra hai khoảng thời gian không bị trộn.
4. So sánh với observation/traces của Spring AI (nếu có).
5. Giải thích vì sao không cộng các duration của span lồng nhau.

**Đạt khi:** không có field instance mutable để giữ trạng thái per-request; metric không chứa dữ liệu nhạy cảm.

### Bài C — So sánh khi bật ReReadingAdvisor

1. Tạo ba câu hỏi ngắn và ba câu hỏi dài về Spring AI.
2. Gọi model khi không có Advisor này, ghi đáp án và token/latency.
3. Gọi lại cùng bộ câu hỏi với Advisor.
4. Đánh giá chất lượng bằng tiêu chí định sẵn, ghi nhận chi phí tăng.
5. Thử trường hợp prompt không có user message nếu có tool loop.

**Đạt khi:** code không lỗi khi user message không tồn tại; không kết luận câu hỏi lặp luôn làm mô hình tốt hơn.

### Bài D — Memory và Vector Store

1. Tạo hai hội thoại demo thuộc hai user khác nhau.
2. Với user A, lượt đầu khai báo “Tôi đang học JDBC trên PostgreSQL”.
3. Lượt sau hỏi “Có tài liệu nào về lỗi của tôi?”
4. Quan sát history do Memory Advisor lấy và tài liệu Vector Store truy xuất.
5. Đảo thứ tự memory/retrieval có kiểm soát rồi so sánh.
6. Kiểm chứng không thể truy xuất dữ liệu thuộc user B.

**Đạt khi:** biết thứ tự ảnh hưởng bối cảnh của retrieval; phân quyền vẫn được thực thi tại nguồn.

### Bài E — Streaming và cancellation

1. Gọi `stream()` cùng `BaseAdvisor` có event ghi `before`/`after`.
2. Đếm các chunk và vị trí chunk có finish reason.
3. Xác nhận `after` không chạy cho từng chunk trung gian.
4. Hủy stream sớm, kiểm tra callback nào chạy.
5. Đề xuất `StreamAdvisor` để quan sát terminal signals khi cần.

**Đạt khi:** không phụ thuộc `BaseAdvisor.after` như `finally` cho mọi trường hợp.

### Bài F — Vòng tool và idempotency

1. Trên Spring AI 2.1 có ToolCallingAdvisor, đặt một Advisor trước tool loop và một Advisor sau tool loop.
2. Dùng yêu cầu giả lập khiến model cần nhiều vòng gọi tool.
3. Đếm `before/after` của từng Advisor.
4. Nếu có side effect, thêm `requestId` và kiểm thử retry.
5. Xác định cơ chế đảm bảo một bản ghi nghiệp vụ không bị tạo trùng.

**Đạt khi:** số lần Advisor chạy khớp với vị trí trong chain; thao tác cần exactly-once có cơ chế ngoài context.

### Ma trận kiểm thử tối thiểu

| Tình huống | Khẳng định cần kiểm tra |
| --- | --- |
| Ba Advisor order 10/20/30 | `before` tăng dần, `after` giảm dần. |
| Context xuyên hai chiều | `after` đọc đúng key đặt ở `before`. |
| Hai request đồng thời | Thời gian/context không bị trộn. |
| before biến đổi prompt | Model nhận nội dung đã biến đổi đúng một lần. |
| after quan sát | Giữ nguyên response khi không có yêu cầu sửa. |
| before hoặc model lỗi | Không giả định after luôn được gọi. |
| Stream hoàn tất | after chạy ở chunk có finish reason. |
| Stream hủy sớm | Cleanup không phụ thuộc duy nhất after. |
| Tool loop nhiều vòng | Số lần Advisor chạy phù hợp order. |
| Memory + RAG | Không lặp lịch sử và đúng tenant. |
| Retry cùng request | Side effect không ghi trùng theo yêu cầu nghiệp vụ. |
| User không có quyền | Chặn truy cập ChatMemory/Vector Store trước khi lộ dữ liệu. |

---

## 15. Các lỗi phổ biến

**Lỗi 1 — Tự gọi `nextCall` từ `BaseAdvisor.before`.**  
`BaseAdvisor` đã điều phối tiếp chuỗi. Khi cần tự điều khiển, dùng `CallAdvisor`/`StreamAdvisor` trực tiếp.

**Lỗi 2 — Dựa vào thứ tự truyền trong `defaultAdvisors`.**  
Thứ tự thực thi do `getOrder()`. Hai Advisor cùng order không có thứ tự tương đối bảo đảm.

**Lỗi 3 — Lưu biến bắt đầu đo trong field mutable.**  
Một instance được chia sẻ giữa các request; dùng context per-call.

**Lỗi 4 — Xem after là finally.**  
Exception, cancellation hoặc response đặc biệt có thể ngăn callback. Xử lý lỗi/tài nguyên tại nơi kiểm soát luồng thật.

**Lỗi 5 — Dùng BaseAdvisor để kiểm tra mọi chunk.**  
`after` mặc định chạy trên chunk kết thúc, không phải mọi token.

**Lỗi 6 — Thêm lại câu hỏi ở mọi vòng tool.**  
Vòng sau có thể chỉ chứa tool response. Kiểm tra kiểu message và vị trí tương đối với tool loop.

**Lỗi 7 — Dùng context thay kho memory.**  
Context chỉ giữ trạng thái trong lần xử lý; muốn nhớ qua lượt cần bộ nhớ hoặc nguồn dữ liệu có vòng đời phù hợp.

**Lỗi 8 — Tự thêm history khi Memory Advisor đã làm.**  
Prompt có thể bị lặp, tăng token và làm câu trả lời kém chính xác.

**Lỗi 9 — Dùng lời nhắc thay cho kiểm tra quyền.**  
Lọc tenant, user và nguồn ở tầng dữ liệu trước khi đưa thông tin vào prompt.

**Lỗi 10 — Dựa vào chain để bảo đảm transaction phân tán.**  
Memory, Vector Store, model và DB nghiệp vụ không tự có chung một transaction; cần idempotency, trạng thái và xử lý lỗi thích hợp.

---

## 16. Checklist trước khi triển khai

- [ ] Đã xác định phiên bản Spring AI và đúng chữ ký `BaseAdvisor`.
- [ ] Chỉ dùng `BaseAdvisor` khi cần before/after thông thường; chọn giao diện khác nếu cần tự điều khiển call/stream.
- [ ] `getOrder()` được xác định theo dependency giữa các Advisor.
- [ ] Không dựa vào thứ tự giữa hai Advisor có cùng order.
- [ ] Trạng thái per-call được lưu trong context với key có namespace.
- [ ] Không giữ trạng thái per-request trong field instance dùng chung.
- [ ] `before` chỉ biến đổi prompt theo mục đích và không thêm dữ liệu trùng.
- [ ] `after` không bị xem như callback luôn chạy trên exception/cancel.
- [ ] Stream được kiểm thử với chunk cuối, error và cancellation.
- [ ] Vị trí tương đối với ToolCallingAdvisor được kiểm tra theo phiên bản.
- [ ] Side effect quan trọng có idempotency và ràng buộc nghiệp vụ.
- [ ] Lịch sử ChatMemory và kết quả Vector Store có phân quyền đúng user/tenant.
- [ ] Có đo token, latency và lỗi mà không log lộ dữ liệu nhạy cảm.
- [ ] Có test order, concurrency, lỗi, retry và cách memory lưu response đã biến đổi.
- [ ] Chính sách lưu, hết hạn và quên bao trùm các kho dữ liệu liên quan.

## 17. Câu hỏi tự đánh giá

1. Vì sao A có order thấp nhất chạy trước trong `before` nhưng cuối cùng trong `after`?
2. `BaseAdvisor` khác `CallAdvisor` thế nào khi cần chặn request không gọi model?
3. Trong một `BaseAdvisor`, vì sao không tự gọi `chain.nextCall` trong `before`?
4. Vì sao field `private long startNanos` không an toàn khi nhiều người dùng gọi đồng thời?
5. Context của Advisor có lưu sở thích qua các lượt trò chuyện theo mặc định không?
6. Đặt Memory Advisor trước Retrieval Advisor có thể thay đổi điều gì?
7. Vì sao `maxMessages(12)` không thể hiện ngân sách token?
8. Ở streaming, `BaseAdvisor.after` xử lý bao nhiêu chunk?
9. Nếu stream bị hủy sớm, nên dùng `after` làm cơ chế duy nhất đóng tài nguyên không?
10. Một Advisor nằm sau ToolCallingAdvisor có thể chạy bao nhiêu lần trong một yêu cầu?
11. Vì sao cần idempotency ở tầng bền vững với thao tác chỉ được thực hiện một lần?
12. Tại sao một prompt “đừng tiết lộ thông tin người khác” không thay thế lọc quyền trong Vector Store?
13. Nếu `after` chỉnh response sau khi Memory Advisor đã lưu, rủi ro nhất quán nào có thể xuất hiện?

**Gợi ý đối chiếu:** (1) chain hoạt động như stack; (2) CallAdvisor tự quyết định gọi phần sau hay trả sớm; (3) BaseAdvisor đã điều phối; (4) trạng thái per-call bị ghi đè; (5) không, cần memory/repository; (6) retrieval có thể nhìn thấy thêm history; (7) số message khác token và còn dữ liệu khác; (8) chỉ chunk mang finish reason, thường cuối; (9) không; (10) theo số vòng tool; (11) loop/retry có thể lặp side effect; (12) bảo mật phải thực thi ở nguồn; (13) lịch sử và câu người dùng nhìn thấy khác nhau.

---

## 18. Tài liệu tham khảo

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): giao diện Advisor, chain và các API mở rộng.
- [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): ví dụ `BaseAdvisor.before/after`, context, streaming và recursive advisors. Đây là tài liệu nhánh snapshot, cần đối chiếu stable version của dự án.
- [Spring AI — Advisors & Order (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/index.html): thứ tự, tool loop và các Advisor tích hợp.
- [BaseAdvisor Javadoc — Spring AI 1.0.1](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): chữ ký `before`, `after`, `adviseCall` và `adviseStream`.
- [BaseAdvisor Javadoc — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): API của nhánh 2.1.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): đăng ký Advisor ở builder/lần gọi và tham số context.

### Ghi nhớ

`BaseAdvisor` cho phép thêm hành vi **trước** khi request đi xuống phần còn lại của chain và **sau** khi response quay ngược về. Khả năng phối hợp chính xác dựa vào `getOrder()`, ngữ cảnh riêng của mỗi lần gọi, hiểu cách `call()` và `stream()` khác nhau, đồng thời biết liệu Advisor nằm trong hay ngoài các vòng tool/retry. Bộ nhớ hội thoại, truy xuất ngữ nghĩa, quyền riêng tư và giao dịch nghiệp vụ vẫn cần cơ chế quản lý chuyên trách; một custom Advisor hữu ích nhất khi nó làm một việc cụ thể, có thể kiểm chứng và không nhân đôi dữ liệu hay tác dụng phụ.
