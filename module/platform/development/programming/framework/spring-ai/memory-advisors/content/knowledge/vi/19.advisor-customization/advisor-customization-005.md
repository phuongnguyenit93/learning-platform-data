# Chọn tên, thứ tự và khóa ngữ cảnh tránh xung đột

> **Chương:** Tùy biến Advisor  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Bối cảnh học tập:** Quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor của `ChatClient`; lưu/truy xuất message, giới hạn cửa sổ, truy hồi ngữ nghĩa với `VectorStore`, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.  
> **Nhánh API thực hành:** Spring AI **2.0.x**, Java **17+**. Phần cuối phân biệt với Session Memory trên nhánh 2.1.x. Các khóa bắt đầu bằng `com.example.learning` trong bài là **quy ước của ứng dụng**, không phải hằng số do Spring AI cấp.

## 1. Vì sao ba chi tiết nhỏ có thể làm sai cả hội thoại?

Giả sử một trợ giảng có chuỗi Advisor:

- Một Advisor kiểm tra quyền truy cập hội thoại.
- `MessageChatMemoryAdvisor` nạp những message gần đây.
- Một Advisor tự viết ghi nhận thời gian xử lý.
- `QuestionAnswerAdvisor` truy hồi tri thức từ `VectorStore`.
- `ToolCallingAdvisor` xử lý những lần gọi tool khi cần.

Ba nhóm phát triển tạo Advisor theo cách độc lập. Một nhóm gọi tên cả hai Advisor là `"AuditAdvisor"`, một nhóm đặt cùng `getOrder() = 0`, còn nhóm thứ ba dùng chung khóa context `"conversationId"` để lưu thông tin chưa được xác thực.

Khi chạy, bạn có thể gặp những biểu hiện khó tái hiện:

1. Trace có hai bước cùng tên nên không phân biệt được Advisor nào gây chậm.
2. Thứ tự kiểm tra và đọc memory thay đổi, dẫn đến dữ liệu được truy xuất **trước khi** ứng dụng xác minh quyền.
3. Một Advisor ghi đè khóa context của Advisor khác; bộ nhớ truy xuất sai conversation.
4. Một request bổ sung tham số `TOP_K` cho vector retrieval nhưng Advisor tùy biến lại dùng tên khóa đó cho một loại dữ liệu khác.
5. Hai lời gọi đồng thời dùng chung một field mutable của Advisor; request A mang thông tin của request B.

Vì vậy khi tùy biến Advisor, phải kiểm soát **ba hợp đồng độc lập**:

| Hợp đồng | API chính | Câu hỏi phải trả lời |
| --- | --- | --- |
| **Danh tính** | `Advisor.getName()` | Advisor nào chịu trách nhiệm cho bước này? Tên có ổn định và phân biệt không? |
| **Vị trí** | `Advisor.getOrder()` | Ai chạy trước khi gửi request; ai xử lý trước ở chiều response? |
| **Dữ liệu trao đổi** | `ChatClientRequest.context()` / `ChatClientResponse.context()` | Mỗi khóa có namespace, chủ sở hữu, kiểu dữ liệu, phạm vi sống và quyền ghi rõ ràng chưa? |

**Mục tiêu:** đặt tên không xung đột, chọn thứ tự dựa trên phụ thuộc thực sự, thiết kế các khóa context không lẫn với hằng số của framework, viết Advisor đồng bộ/streaming, tích hợp memory và kiểm thử những ca lỗi khó thấy.

## 2. Cấu trúc của Advisor Chain trên Spring AI 2.0.x

Spring AI đặt các interface chính trong package `org.springframework.ai.chat.client.advisor.api`:

```java
// Trích hợp đồng API, không phải một file Java độc lập.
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
```

`ChatClientRequest` và `ChatClientResponse` thuộc package `org.springframework.ai.chat.client`, không nằm cùng package với `Advisor`.

| Thành phần | Công việc |
| --- | --- |
| `getName()` | Trả tên của Advisor; hữu ích cho observability, log và phân tích cấu hình |
| `getOrder()` | Trả số nguyên ưu tiên; giá trị **nhỏ hơn** chạy trước trên chiều request |
| `adviseCall(request, chain)` | Thực hiện logic cho `chatClient.prompt().call()` |
| `adviseStream(request, chain)` | Trả `Flux<ChatClientResponse>` cho `chatClient.prompt().stream()` |
| `chain.nextCall(updatedRequest)` | Chuyển request đến Advisor kế tiếp hoặc model |
| `chain.nextStream(updatedRequest)` | Chuyển lời gọi streaming đến phần chuỗi còn lại |
| `request.context()` | `Map<String, Object>` giữ metadata trong quá trình xử lý request |
| `response.context()` | Context đi kèm kết quả sau khi đi qua Advisor chain |

```mermaid
sequenceDiagram
    participant User as ChatClient
    participant Auth as PolicyAdvisor (-100)
    participant Memory as MemoryAdvisor
    participant Trace as TraceAdvisor
    participant Model as ChatModel
    User->>Auth: ChatClientRequest
    Note over Auth: Trước: kiểm tra request
    Auth->>Memory: nextCall(request)
    Memory->>Trace: nextCall(prompt + history)
    Trace->>Model: nextCall(request)
    Model-->>Trace: ChatClientResponse
    Trace-->>Memory: response đã xử lý
    Memory-->>Auth: response + memory state
    Auth-->>User: Kết quả cuối
```

Sơ đồ chỉ minh họa **quan hệ bao quanh**; các giá trị order thật của memory/tool Advisor có thể nằm gần `Integer.MIN_VALUE`, không phải `0`. Không suy thứ tự từ cách liệt kê class hoặc tên hiển thị trong sơ đồ.

**Hai chiều đảo thứ tự như stack:** nếu `A` chạy trước `B` ở chiều request, sau khi model trả kết quả thì `B` có cơ hội xử lý response **trước** `A`. Muốn một bước chạy đầu tiên ở cả hai chiều, thường cần tách thành hai Advisor khác order hoặc thiết kế phụ thuộc bằng context.

## 3. getName(): một tên có ý nghĩa, ổn định và phân biệt

`getName()` trả về tên của Advisor, không phải tên conversation, tên request hay tên người dùng.

```java
@Override
public String getName() {
    return "learning-scope-trace";
}
```

### 3.1. Quy tắc đặt tên

Nên chọn dạng ổn định, diễn đạt **mục đích nghiệp vụ**:

| Tên | Đánh giá | Lý do |
| --- | --- | --- |
| `learning-scope-trace` | Tốt | Rõ nhiệm vụ và tương đối khác biệt |
| `com.example.learning.advisor.scope-trace` | Tốt | Có namespace khi hệ thống có nhiều nhóm |
| `Advisor` | Kém | Quá chung, không truy ngược được bước thực thi |
| `MyAdvisor` | Kém | Không nói về trách nhiệm |
| `MemoryAdvisor` cho hai instance khác nhau | Kém | Dễ nhầm các instance trong trace |
| `trace-user-482919` | Không phù hợp | Tên thay đổi theo user, có thể làm lộ dữ liệu |

- Dùng một tên **duy nhất trong chuỗi đang cấu hình**. Spring AI mô tả `getName()` như một tên định danh; không nên giả định phiên bản nào cũng tự phát hiện hoặc từ chối mọi tên trùng.
- Nếu cùng class được tạo hai instance với **hai mục tiêu khác nhau**, truyền tên riêng qua constructor.
- Giữ tên **cố định qua các request** để metric/trace có cardinality thấp; không gắn `requestId`, `userId`, `conversationId`, timestamp hay exception text vào tên.
- Đổi tên có thể ảnh hưởng dashboard và truy vết; coi việc đổi tên như thay đổi observability contract.
- Không dùng `getName()` làm khóa xóa memory hoặc cơ sở phân quyền. Đổi tên không làm thay đổi repository hay thứ tự thực thi.

### 3.2. Phân biệt tên Advisor và tên class

`this.getClass().getSimpleName()` là một default tiện lợi; tuy nhiên **hai instance của cùng class** sẽ có tên giống nhau. Nếu tạo nhiều cấu hình:

```java
var first = new NamedTraceAdvisor("learning-trace-before-retrieval", -10);
var second = new NamedTraceAdvisor("learning-trace-after-retrieval", 10);
```

Đó là **mã minh họa cách truyền tên** (giả sử `NamedTraceAdvisor` có constructor tương ứng), chưa phải một class đã có trong Spring AI. Tên là nhãn định danh để quan sát; **order mới quyết định vị trí** của từng instance.

## 4. getOrder(): số nhỏ chạy trước, response quay ngược

`Advisor` kế thừa `org.springframework.core.Ordered`. Hai hằng số của Spring:

```java
Ordered.HIGHEST_PRECEDENCE == Integer.MIN_VALUE; // -2147483648
Ordered.LOWEST_PRECEDENCE  == Integer.MAX_VALUE; //  2147483647
```

Giả sử chỉ xét ba custom Advisor:

| Advisor | `getOrder()` | Request | Response |
| --- | ---: | ---: | ---: |
| `scope-check` | -100 | 1 | 3 |
| `trace` | 0 | 2 | 2 |
| `retrieval-observer` | 100 | 3 | 1 |

```text
Request:  scope-check.before -> trace.before -> retrieval-observer.before -> model
Response: model -> retrieval-observer.after -> trace.after -> scope-check.after
```

**Không có quy tắc “đăng ký trước thì chạy trước”.** `defaultAdvisors(A, B, C)` và `.advisors(A, B, C)` là nơi lắp cấu hình; framework vẫn sắp xếp theo `getOrder()`. Nếu **hai Advisor cùng order**, Spring AI nói rõ thứ tự tương đối **không được bảo đảm**. Đừng dựa vào việc một lần chạy trùng thứ tự khai báo.

### 4.1. Thứ tự thật khi có memory và tool calling

Trên Spring AI **2.0.x**, thứ tự mặc định liên quan memory/tool thường là:

| Thành phần | Order mặc định | Ý nghĩa |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | Bao ngoài vòng tool theo mặc định |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | Nằm trong memory Advisor |
| Custom Advisor order `-100` | `-100` | **Sau cả hai Advisor trên** ở chiều request nếu cùng đăng ký |

Đây là cái bẫy quan trọng: `-100` nhỏ hơn `0`, nhưng **lớn hơn rất nhiều** so với `Integer.MIN_VALUE + 200`. Một Advisor chỉ định `-100` **không** tự chạy trước khi memory được đọc.

Nếu bạn thật sự cần Advisor kiểm tra scope **trước memory**, có thể chọn vùng sớm hơn, ví dụ `Ordered.HIGHEST_PRECEDENCE + 100`, **sau khi** kiểm tra các Advisor framework và ràng buộc của ứng dụng. Tuy vậy, cơ chế **xác thực và phân quyền chính** vẫn phải chạy ở controller/service *trước khi gọi ChatClient*, vì các Advisor không thay thế toàn bộ ranh giới bảo mật.

### 4.2. Chọn các khoảng order theo phụ thuộc

Ví dụ một quy ước nội bộ:

```text
Ordered.HIGHEST_PRECEDENCE + 100 : Quan sát/kiểm tra scope trước memory
Ordered.HIGHEST_PRECEDENCE + 200 : MessageChatMemoryAdvisor (mặc định)
Ordered.HIGHEST_PRECEDENCE + 300 : ToolCallingAdvisor (mặc định)
0                                : Advisor nghiệp vụ không yêu cầu chạy sớm
100                              : Logger/metric sau các bước augment
```

Đây là **quy ước minh họa**, không phải bảng order chuẩn cho mọi component Spring AI. Hãy in `getName()` và `getOrder()` của các instance thực tế sau khi cấu hình; có thể phiên bản khác hoặc ứng dụng tự chỉnh order.

Không dùng cùng order cho hai bước có phụ thuộc bắt buộc. Không tự cộng/trừ vượt phạm vi `int` khi tính order gần `Integer.MIN_VALUE`. Khi thay order của memory Advisor, kiểm thử đầy đủ tool-call history và repository: việc chuyển memory vào trong vòng tool có thể đòi hỏi lưu các message TOOL mà backend truyền thống không hỗ trợ.

## 5. Khóa context: namespace, chủ sở hữu và kiểu dữ liệu

`ChatClientRequest` là một Java record chứa `Prompt` và `Map<String, Object> context`. `ChatClientResponse` chứa `ChatResponse` và `context` được truyền trong chuỗi. Map này là kênh chia sẻ **trong một lần xử lý**, không phải persistence của `ChatMemoryRepository` và cũng **không phải** Reactor `Context`.

Các loại dữ liệu cần phân biệt:

| Dữ liệu | Đặt ở đâu? | Vòng đời |
| --- | --- | --- |
| Conversation ID để memory Advisor đọc/ghi | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | Tham số mỗi lần gọi |
| Thông điệp hội thoại lâu dài | `ChatMemory` → `ChatMemoryRepository` | Nhiều lượt, theo retention |
| Ký ức ngữ nghĩa dài hạn | `VectorStore` | Theo index, policy và thời gian lưu |
| Correlation ID/trace flag nghiệp vụ | `ChatClientRequest.context()`, khóa namespaced | Một lần gọi Advisor chain |
| Template variable `{language}` | `.system(s -> s.param("language", value))` hoặc `.user(...)` | Render prompt |
| Temperature/model options | `.options(...)` hoặc `defaultOptions(...)` | Cấu hình model request |
| Reactor subscriber state | Reactor `Context` / stream operators | Theo subscription reactive |

### 5.1. Bảng registry khóa context

Một nhóm phát triển nên công bố **key registry** đơn giản:

| Khóa | Owner | Kiểu | Ai được ghi? | Mục đích |
| --- | --- | --- | --- | --- |
| `ChatMemory.CONVERSATION_ID` | Spring AI Memory | `String` | Service sau khi xác minh thread | Chọn hội thoại để đọc/ghi memory |
| `VectorStoreChatMemoryAdvisor.TOP_K` | Spring AI vector memory | `Integer` | Service/retrieval policy | Giới hạn số kết quả semantic retrieval |
| `com.example.learning.trace.request_id` | Ứng dụng | `String` | Service | Correlation ID của request |
| `com.example.learning.trace.seen` | Custom Trace Advisor | `Boolean` | Chỉ Advisor này | Marker nội bộ của một chain |
| `com.example.learning.retrieval.scope_id` | Custom Retrieval Advisor | `String` | Service/policy được phép | Scope truy hồi đã được cấp quyền |
| `com.example.learning.audit.result` | Custom Audit Advisor | Giá trị có schema/enum | Audit Advisor | Kết quả kiểm tra nhỏ gọn |

Hai khóa chứa `com.example.learning.*` và những khóa khác cùng prefix trong bảng là **tự định nghĩa**. Chúng chỉ có tác dụng khi code nghiệp vụ hoặc một Advisor thực sự đọc chúng. Không nên xem những giá trị này là tính năng mặc định của Spring AI.

### 5.2. Quy tắc tránh xung đột

1. **Dùng namespace sở hữu rõ ràng:** ví dụ `com.example.learning.trace.request_id` thay vì `"id"` hay `"context"`.
2. **Không chiếm khóa của framework:** đặc biệt không đặt một giá trị khác vào `ChatMemory.CONVERSATION_ID` hoặc `VectorStoreChatMemoryAdvisor.TOP_K`.
3. **Không dùng một key cho nhiều kiểu:** `String` và `Integer` cùng được lưu trong `Map<String,Object>` nên Java không bảo vệ bạn khỏi sai kiểu lúc runtime.
4. **Một người ghi chính (single writer):** phân định Advisor/service nào được tạo/sửa key; các thành phần khác chỉ đọc.
5. **Nếu key đã tồn tại, xử lý có chủ đích:** không âm thầm `put` và ghi đè; với key bất biến từ service, tốt hơn nên từ chối.
6. **Đặt hạn sử dụng:** request context không phải biến global hay kho lưu thông tin cá nhân lâu dài.
7. **Giữ schema/version ổn định:** nếu đổi kiểu hoặc tên key, cập nhật đồng bộ tất cả các Advisor cùng đọc/ghi.

Đặt tên dài không tự ngăn lỗi: hai thư viện vẫn có thể chọn cùng key. Registry, kiểm tra ở lúc khởi tạo và test hợp đồng mới là cách duy trì tính phân biệt.

## 6. Ví dụ xung đột: chiếm nhầm khóa conversation của memory

Giả sử service đã đưa ID chính xác:

```java
chatClient.prompt()
    .user("Tôi đang học gì?")
    .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, canonicalConversationId))
    .call().content();
```

Một custom Advisor lỗi viết:

```java
// SAI: tự ghi đè khóa của Memory Advisor bằng ID không được xác minh.
ChatClientRequest unsafe = request.mutate()
        .context(ChatMemory.CONVERSATION_ID, incomingUserText)
        .build();
return chain.nextCall(unsafe);
```

Từ đó `MessageChatMemoryAdvisor` có thể đọc/ghi nhầm hội thoại hoặc ném lỗi, tùy order và nội dung. Một lỗi “dùng sai namespace” trở thành lỗi **phân tách dữ liệu**.

Nguyên tắc sửa:

- Không cho Advisor tracing/retrieval tùy ý sửa `ChatMemory.CONVERSATION_ID`.
- Service xác thực user và tra ownership của thread, rồi **cấp canonical ID** cho đúng request.
- Custom Advisor cần ID riêng hãy dùng một key riêng, chẳng hạn `com.example.learning.trace.request_id`; đừng tái sử dụng ID memory để ghi metadata khác.
- Nếu có xung đột `ChatMemory.CONVERSATION_ID`, fail closed và ghi metric **không chứa ID thô**; không tự sửa thành một ID default dùng chung.

Spring AI 2.0.x bắt buộc `ChatMemory.CONVERSATION_ID` khi dùng memory Advisor, và đã bỏ `ChatMemory.DEFAULT_CONVERSATION_ID`. Không tự quay lại mẫu `"default"` cho nhiều tenant để né exception.

## 7. Custom Advisor mẫu: tên cố định, order rõ ràng và key riêng

Ví dụ sau thực hiện **trace metadata**, không log prompt/response và không quyết định phân quyền. Nó minh họa bốn nguyên tắc:

1. `getName()` là một hằng số ổn định.
2. `getOrder()` đặt ở vùng sớm để nằm ngoài memory Advisor mặc định của Spring AI 2.0.x.
3. Request ID được service truyền qua **key do ứng dụng sở hữu**, không chiếm `ChatMemory.CONVERSATION_ID`.
4. Advisor đánh dấu đã xử lý qua một key khác và **từ chối xung đột** thay vì âm thầm ghi đè.

```java
package com.example.learning.advisor;

import java.util.Objects;
import java.util.function.Consumer;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class LearningTraceAdvisor
        implements CallAdvisor, StreamAdvisor {

    public static final String NAME = "learning-trace-advisor";

    public static final String REQUEST_ID_KEY =
            "com.example.learning.trace.request_id";

    public static final String MARKER_KEY =
            "com.example.learning.trace.seen";

    // Nhỏ hơn order mặc định của MessageChatMemoryAdvisor (+200).
    // Không thay thế kiểm tra quyền của service.
    public static final int ORDER =
            Ordered.HIGHEST_PRECEDENCE + 100;

    private final Consumer<String> recorder;

    public LearningTraceAdvisor(Consumer<String> recorder) {
        this.recorder = Objects.requireNonNull(recorder);
    }

    @Override
    public String getName() {
        return NAME;
    }

    @Override
    public int getOrder() {
        return ORDER;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        requireRequestId(request);
        ChatClientRequest enriched = markRequest(request);
        recorder.accept(NAME + ".before");

        try {
            ChatClientResponse response = chain.nextCall(enriched);
            recorder.accept(NAME + ".after");
            return response;
        }
        catch (RuntimeException ex) {
            recorder.accept(NAME + ".error");
            throw ex;
        }
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        // Thời điểm subscribe khác thời điểm khai báo Flux.
        return Flux.defer(() -> {
            requireRequestId(request);
            ChatClientRequest enriched = markRequest(request);
            recorder.accept(NAME + ".subscribed");

            return chain.nextStream(enriched)
                    .doFinally(signal ->
                            recorder.accept(
                                    NAME + ".terminated:" + signal));
        });
    }

    private static String requireRequestId(ChatClientRequest request) {
        Object value = request.context().get(REQUEST_ID_KEY);
        if (!(value instanceof String id) || id.isBlank()) {
            throw new IllegalArgumentException(
                    "Required application request ID is missing");
        }
        return id;
    }

    private static ChatClientRequest markRequest(
            ChatClientRequest request) {
        if (request.context().containsKey(MARKER_KEY)) {
            throw new IllegalStateException(
                    "Advisor context marker collision");
        }
        return request.mutate()
                .context(MARKER_KEY, Boolean.TRUE)
                .build();
    }
}
```

**Các chi tiết cần hiểu:**

- `ChatClientRequest.mutate()` trả builder; `Builder.context(String, Object)` và `build()` là API có trên Spring AI 2.0.1.
- `request.context()` chứa những giá trị do framework và các Advisor khác truyền. Ví dụ dùng `mutate().context(KEY, value).build()` thay vì trực tiếp `request.context().put(...)`, để biểu diễn rõ request mới được chuyển xuống chain.
- `requireRequestId` chỉ **kiểm tra có ID và đúng kiểu**. Nó **không** xác minh request có quyền đọc thread; bước đó thuộc service.
- `MARKER_KEY` do **duy nhất instance Advisor này** sở hữu. Nếu cố đăng ký hai instance cùng loại trong một chain, instance sau sẽ thấy marker đã có và báo xung đột; hãy dùng một instance hoặc thiết kế key riêng cho hai nhiệm vụ thật sự khác nhau.
- `recorder` chỉ nhận tên giai đoạn và signal, không nhận câu hỏi, conversation ID hay dữ liệu trả lời. Nếu sử dụng logging/metric thật, cần giới hạn cardinality.
- `Flux.defer` khiến logic validation/mark chạy ở **lúc subscribe**. Đăng ký lại một cold stream có thể thực thi model lần nữa; không subscribe hai lần chỉ để thu log.
- Nếu `chain.nextCall` ném lỗi, ví dụ ghi sự kiện `error` rồi truyền tiếp, không nuốt exception. Với stream, `doFinally` phân biệt `ON_COMPLETE`, `ON_ERROR` và `CANCEL`.

Code này chỉ minh họa cơ chế context và tracing; production cần chú ý lỗi khi callback `recorder` ném exception, metric blocking và bảo vệ dữ liệu nhạy cảm. Không nên cho việc ghi metric phụ phá hỏng câu trả lời nếu nghiệp vụ không yêu cầu.

## 8. Lắp vào ChatClient cùng MessageChatMemoryAdvisor

Spring AI cho phép gắn Advisor mặc định ở `ChatClient.Builder` rồi truyền tham số thay đổi theo **mỗi request**.

```java
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

// chatModel đã cấu hình từ model starter.
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(12)
        .build();

LearningTraceAdvisor trace = new LearningTraceAdvisor(
        event -> metrics.record(event));

ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem("""
                Bạn là trợ giảng Java và Spring AI.
                Trả lời tiếng Việt, chỉ dùng dữ liệu đúng quyền truy cập.
                """)
        .defaultAdvisors(
                trace,
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

// canonicalConversationId đã được service kiểm tra ownership.
String requestId = UUID.randomUUID().toString();

String answer = client.prompt()
        .user("ChatMemoryRepository khác ChatMemory ở đâu?")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, canonicalConversationId)
                .param(LearningTraceAdvisor.REQUEST_ID_KEY, requestId))
        .call()
        .content();
```

`metrics` là thành phần ứng dụng tự triển khai, **không phải một Spring AI API**; `canonicalConversationId` là ID lấy từ service sau xác thực/ủy quyền. Khi không cần ví dụ logger, có thể truyền `event -> {}` để không ghi gì.

Hai giá trị **khác nhau**:

- `ChatMemory.CONVERSATION_ID`: khóa framework dùng để tải/ghi memory theo hội thoại.
- `LearningTraceAdvisor.REQUEST_ID_KEY`: khóa nghiệp vụ để liên kết những sự kiện của *một lần gọi*, không phải memory key.

**`ChatClient` có thể dùng lại**, nhưng `requestId` và `conversationId` phải được xác định **cho mỗi request**. Không đặt `currentRequestId` hoặc `currentConversationId` làm field mutable của Advisor singleton.

### 8.1. Đặt Validator ở đâu để thật sự chạy trước memory?

Giả sử ứng dụng có một custom Advisor kiểm tra thêm metadata hợp lệ. Nếu muốn nó chạy trước `MessageChatMemoryAdvisor` của nhánh 2.0, giá trị order như `Ordered.HIGHEST_PRECEDENCE + 100` đáp ứng quan hệ với memory mặc định `+200`. Tuy nhiên, cách **an toàn hơn** là service kiểm tra ownership **trước khi gọi `client.prompt()`**:

```java
public String ask(
        VerifiedIdentity identity, UUID threadId, String question) {
    // accessPolicy là service nghiệp vụ đã kết nối ownership database.
    String canonicalId = accessPolicy
            .requireConversationOwner(identity, threadId);

    return client.prompt()
            .user(question)
            .advisors(a -> a
                    .param(ChatMemory.CONVERSATION_ID, canonicalId)
                    .param(LearningTraceAdvisor.REQUEST_ID_KEY,
                            UUID.randomUUID().toString()))
            .call()
            .content();
}
```

`VerifiedIdentity` và `accessPolicy` là **kiểu/thành phần giả định của ứng dụng**. Không tạo identity từ `userId` người dùng tự gửi rồi tin rằng nó đã được xác thực.

## 9. Context data đi từ request sang response thế nào?

Trên nhánh 2.0.1, `ChatClientRequest` và `ChatClientResponse` là record có component `context`:

```java
// Chữ ký rút gọn từ Javadoc Spring AI 2.0.1.
public record ChatClientRequest(
        Prompt prompt, Map<String, Object> context) {
    public Builder mutate() { /* ... */ }
}

public record ChatClientResponse(
        ChatResponse chatResponse, Map<String, Object> context) {
    public Builder mutate() { /* ... */ }
}
```

Trong thực tế, context được chuyển qua Advisor chain. `request.mutate().context(key, value).build()` có thể tạo một request cập nhật trước khi gọi `nextCall`; với response, API builder tương ứng là `response.mutate().context(key, value).build()` khi muốn thêm metadata kết quả.

Ví dụ xử lý response có kiểm tra xung đột:

```java
// Chỉ là đoạn trong một custom CallAdvisor, không phải file Java độc lập.
ChatClientResponse response = chain.nextCall(enrichedRequest);

String resultKey = "com.example.learning.audit.result";
if (response.context().containsKey(resultKey)) {
    throw new IllegalStateException(
            "Audit result key is already owned by another advisor");
}

return response.mutate()
        .context(resultKey, "COMPLETED")
        .build();
```

**Phạm vi:** key ở response cho phép Advisor bên ngoài nhận kết quả và phân loại/ghi metric; nó **không tự lưu** `COMPLETED` sang `ChatMemoryRepository`. Nếu cần trạng thái lâu dài hoặc audit qua nhiều request, hãy ghi vào kho nghiệp vụ có idempotency và retention riêng.

### 9.1. Tránh các giả định không có trong hợp đồng

- `Map<String,Object>` **không kiểm tra kiểu** khi compile. Consumer phải kiểm tra `instanceof` và giá trị null/rỗng.
- Không suy rằng context là một global map được chia sẻ giữa **mọi** request. Không đưa nó vào field static để làm cache.
- Không tự cho phép user nhập một key/value tùy ý nhằm điều khiển Advisor. Service nên ánh xạ input đã xác thực sang các key **allowlisted**.
- Không giả định mọi Advisor tự ghi đè key theo một cách “thông minh”. Nếu hai component ghi cùng key, cần chính sách ownership và kiểm thử rõ ràng.
- Không suy mọi field của response wrapper đều có nội dung: `response.chatResponse()` có thể là `null` ở một số đường xử lý; guard trước khi truy cập.

## 10. Tên khóa không trùng nhưng ngữ nghĩa vẫn có thể xung đột

Hai key khác tên chưa chắc đã an toàn:

```text
com.example.learning.auth.tenant_id        = "tenant-A"
com.example.learning.retrieval.scope_id    = "tenant-B"
```

Một Advisor dùng tenant A để cấp quyền memory, Advisor khác dùng tenant B để lọc vector retrieval: tên không trùng, nhưng **sai invariant bảo mật**. Vì thế cần thêm các quy tắc logic:

1. Tạo **canonical scope** tại service, lấy từ nguồn nhận dạng đã xác thực.
2. Nếu có nhiều representation của scope, xác định conversion rõ ràng; không coi hai chuỗi tùy ý là tương đương.
3. Các Advisor nhận scope dạng **read-only semantic**; không tự thay đổi tenant/conversation trong quá trình chạy.
4. Đặt invariant “memory scope, vector scope và tool scope đều thuộc người dùng hiện tại” trong test integration.
5. Với long-term memory/RAG, áp dụng metadata filter **tại vector store**, không chỉ lọc kết quả sau khi đã đưa dữ liệu sai quyền về ứng dụng.

Một cuộc hội thoại có thể dùng song song `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor`, nhưng chúng không tự bảo đảm quyền hạn đồng bộ. Tách biệt **phân quyền**, **khóa định danh** và **context metadata** là trách nhiệm của kiến trúc ứng dụng.

## 11. Thứ tự và context trong streaming

Với `.stream()`, sử dụng `StreamAdvisor` và `StreamAdvisorChain.nextStream`. Một custom Advisor chỉ triển khai `CallAdvisor` sẽ không cung cấp logic tương đương cho lời gọi streaming; nếu policy bắt buộc cho cả hai chế độ, triển khai cả hai hoặc cung cấp service check độc lập.

Ví dụ sử dụng cùng client như mục 8:

```java
import reactor.core.publisher.Flux;

Flux<String> chunks = client.prompt()
        .user("Giải thích getOrder và request context.")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, canonicalConversationId)
                .param(LearningTraceAdvisor.REQUEST_ID_KEY, requestId))
        .stream()
        .content();
```

Hãy nhớ:

- Reactive `Flux` có thể được subscribe sau khi tạo. Không phụ thuộc `ThreadLocal` hoặc mutable field toàn cục để tìm conversation ID tại thời điểm đó.
- `ON_COMPLETE`, `ON_ERROR` và `CANCEL` là trạng thái khác nhau. Không ghi “response thành công” khi bị hủy.
- Không subscribe nguồn nhiều lần chỉ để log; một cold publisher có thể chạy model nhiều lần và tăng chi phí.
- Không lưu từng chunk thành một `AssistantMessage` riêng; memory Advisor có cơ chế tổng hợp response trên đường stream khi có thể hoàn tất.
- Context dùng để truyền metadata của từng request, **không đồng nghĩa** Reactor `Context`. Nếu cần Reactor context, thiết kế riêng và kiểm thử việc truyền giữa scheduler/subscriber.
- Không giữ toàn bộ `Flux<ChatClientResponse>` hoặc các chunks vô hạn vào context map; tránh tăng bộ nhớ và vô tình lưu dữ liệu riêng tư.

## 12. Phân biệt context key với prompt variable và model options

Spring AI có nhiều phương thức `param` nhưng không cùng mục đích:

| Ví dụ | Đến đâu? | Tác dụng |
| --- | --- | --- |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | Advisor context | Chọn chat memory |
| `.advisors(a -> a.param(LearningTraceAdvisor.REQUEST_ID_KEY, rid))` | Advisor context | Cấp correlation ID cho custom Advisor |
| `.system(s -> s.param("language", "vi"))` | System prompt template | Render biến `{language}` |
| `.user(u -> u.param("topic", "Java"))` | User prompt template | Render biến `{topic}` |
| `.options(...)` | Model request options | Temperature, model, output budget theo provider |

**Không thay thế lẫn nhau.** Viết `"conversationId=xyz"` vào system/user text chỉ thêm một chuỗi vào prompt; nó không cấp `ChatMemory.CONVERSATION_ID` cho memory Advisor. Ngược lại, đặt `"language"` vào Advisor context không tự render `{language}` trong prompt template.

Ngoài ra, một custom Advisor không nên tự ghi `ChatMemory.CONVERSATION_ID` khi ý định chỉ là trace hoặc đưa tham số prompt; hành động đó có thể làm lộ dữ liệu conversation sai scope.

## 13. Kiểm thử hợp đồng tên, order và context

Không nên lấy một câu trả lời của LLM làm bằng chứng rằng các Advisor đã chạy đúng. Response của model có thể khác nhau giữa các lần thử và bị ảnh hưởng bởi prompt. Với bài này, phần lớn điều kiện có thể test **không cần API key, không cần gọi model**.

### 13.1. Kiểm tra tên và thứ tự cấu hình

Đối với tập Advisor mà ứng dụng chủ động lắp, có thể kiểm tra metadata:

```java
import java.util.Comparator;
import java.util.List;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.memory.ChatMemory;

var trace = new LearningTraceAdvisor(event -> {});
var memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

List<Advisor> installed = List.of(memoryAdvisor, trace);

List<String> orderedNames = installed.stream()
        .sorted(Comparator.comparingInt(Advisor::getOrder))
        .map(Advisor::getName)
        .toList();

System.out.println(orderedNames);
System.out.println(trace.getOrder());
System.out.println(memoryAdvisor.getOrder());
```

`chatMemory` là một bean/đối tượng đã khởi tạo. Code chỉ kiểm tra **metadata của hai instance**, chưa mô phỏng tất cả Advisor mà `ChatClient` có thể tự thêm (ví dụ `ToolCallingAdvisor`). Khi kiểm tra thứ tự thật, bổ sung test integration cho chuỗi đã xây hoặc dùng công cụ quan sát Advisor của phiên bản đang chạy.

### 13.2. Fail fast khi hai Advisor trùng tên

Đây là **helper do ứng dụng tự viết**, không phải API kiểm tra sẵn có của Spring AI:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.ai.chat.client.advisor.api.Advisor;

public final class AdvisorConfigurationChecks {

    private AdvisorConfigurationChecks() {}

    public static void requireDistinctNames(
            List<? extends Advisor> advisors) {
        Set<String> names = new HashSet<>();

        for (Advisor advisor : advisors) {
            String name = advisor.getName();
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("Empty advisor name");
            }
            if (!names.add(name)) {
                throw new IllegalStateException(
                        "Duplicate advisor name: " + name);
            }
        }
    }
}
```

Chạy helper khi xây tập Advisor của ứng dụng. Nếu framework tự đăng ký thêm Advisor, danh sách bạn đưa vào helper **chưa chắc là toàn bộ chuỗi cuối cùng**. Ngoài tên, nên kiểm tra những cặp Advisor **có phụ thuộc thứ tự** không cùng order. Không phải mọi giá trị order trùng đều là lỗi chức năng: chỉ yêu cầu duy nhất khi chuỗi thật sự phụ thuộc vào thứ tự tương đối.

### 13.3. JUnit 5 và Mockito: không làm hỏng key framework

Test sau gọi custom `CallAdvisor` với fake chain. Nó xác minh hai điều: marker nội bộ được thêm, còn `ChatMemory.CONVERSATION_ID` đã được service cấp **không bị đổi**.

```java
package com.example.learning.advisor;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.HashMap;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class LearningTraceAdvisorTest {

    @Test
    void preservesConversationIdAndAddsItsOwnMarker() {
        Queue<String> events = new ConcurrentLinkedQueue<>();
        var advisor = new LearningTraceAdvisor(events::add);

        Map<String, Object> context = new HashMap<>();
        context.put(ChatMemory.CONVERSATION_ID, "thread-A");
        context.put(LearningTraceAdvisor.REQUEST_ID_KEY, "request-001");

        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("Xin chào")), context);

        CallAdvisorChain chain = mock(CallAdvisorChain.class);
        when(chain.nextCall(any(ChatClientRequest.class)))
                .thenAnswer(invocation -> {
                    ChatClientRequest next = invocation.getArgument(0);

                    assertEquals("thread-A",
                            next.context().get(ChatMemory.CONVERSATION_ID));
                    assertEquals("request-001",
                            next.context().get(
                                    LearningTraceAdvisor.REQUEST_ID_KEY));
                    assertEquals(Boolean.TRUE,
                            next.context().get(
                                    LearningTraceAdvisor.MARKER_KEY));

                    return new ChatClientResponse(null, next.context());
                });

        ChatClientResponse returned = advisor.adviseCall(request, chain);

        assertNotNull(returned);
        assertEquals("thread-A",
                returned.context().get(ChatMemory.CONVERSATION_ID));
        assertEquals(
                java.util.List.of(
                        LearningTraceAdvisor.NAME + ".before",
                        LearningTraceAdvisor.NAME + ".after"),
                java.util.List.copyOf(events));
        verify(chain, times(1)).nextCall(any(ChatClientRequest.class));
    }

    @Test
    void rejectsCollisionBeforeReachingDownstream() {
        var advisor = new LearningTraceAdvisor(event -> {});
        Map<String, Object> context = new HashMap<>();
        context.put(LearningTraceAdvisor.REQUEST_ID_KEY, "request-002");
        context.put(LearningTraceAdvisor.MARKER_KEY, "overwritten-by-other");

        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("Kiểm tra")), context);
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        assertThrows(IllegalStateException.class,
                () -> advisor.adviseCall(request, chain));
        verifyNoInteractions(chain);
    }

    @Test
    void rejectsWrongRequestIdType() {
        var advisor = new LearningTraceAdvisor(event -> {});
        Map<String, Object> context = Map.of(
                LearningTraceAdvisor.REQUEST_ID_KEY, 12345);
        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("Kiểm tra")), context);
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        assertThrows(IllegalArgumentException.class,
                () -> advisor.adviseCall(request, chain));
        verifyNoInteractions(chain);
    }
}
```

**Giới hạn của test:** fake `CallAdvisorChain` chứng minh hợp đồng của **custom Advisor**, nhưng chưa xác nhận cách framework lắp chain với memory, tool, RAG hoặc streaming. Cần thêm integration test có fake `ChatModel` / repository in-memory và các test thật cho database/Vector Store khi kiểm tra những ranh giới đó.

### 13.4. Ma trận test tổng quát

| Ca | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Trùng `getName` | Hai instance trả cùng tên | Helper kiểm tra cấu hình phát hiện |
| Trùng `getOrder` có phụ thuộc | A và B cùng order 0 | Không dựa vào thứ tự ngẫu nhiên; đổi order hoặc thiết kế lại |
| Thứ tự request/response | A(-10), B(10) | `A.before → B.before → B.after → A.after` |
| `getOrder` với memory | Custom -100 và memory +200 gần MIN_VALUE | Memory chạy trước custom -100 |
| Thiếu request ID | Không truyền `REQUEST_ID_KEY` | Custom Advisor fail có chủ đích |
| Sai kiểu request ID | Giá trị `Integer` thay vì `String` | Không cast tùy tiện; ném lỗi rõ ràng |
| Marker đã có | Context chứa `MARKER_KEY` | Từ chối ghi đè |
| Bảo toàn conversation ID | Custom Advisor chạy trước memory | Không thay key của framework |
| Hai conversation cùng ChatClient | A và B thay phiên gọi | Memory không trộn; context mỗi request độc lập |
| RAG sai tenant | Metadata filter dùng scope khác người dùng | Access policy chặn; không đưa dữ liệu sai quyền vào model |
| Stream hoàn tất | `Flux` complete | Ghi lifecycle event thành công |
| Stream bị hủy/lỗi | `CANCEL` hoặc `ON_ERROR` | Không báo success, không lưu chunks như câu trả lời hoàn chỉnh |
| Retry cùng requestId | Client gửi lại khi timeout | Idempotency nghiệp vụ, tránh ghi memory trùng |
| Đổi version Spring AI | Nâng từ 2.0 lên 2.1 | Cập nhật reserved keys, order và Advisor API đúng bản |

**Khi viết assert:** so sánh **tên, order, danh sách event, context key/type và memory theo conversation ID**; không chỉ assert câu trả lời LLM có vài từ mong đợi.

## 14. Bảo mật, tính nhất quán và chi phí trong chuỗi tùy biến

### 14.1. Tên và khóa không phải cơ chế bảo mật

Một key được đặt `"verified.tenantId"` không có nghĩa nó thực sự đã được xác minh. Một Advisor chỉ nhìn thấy chuỗi `tenant-A` cũng không tự biết người dùng có quyền đọc tài liệu của tenant A.

Ranh giới đúng:

```mermaid
flowchart LR
    API["HTTP/API"] --> AUTH["Xác thực principal"]
    AUTH --> ACCESS["Kiểm tra quyền thread/tenant"]
    ACCESS --> SCOPE["Tạo canonical conversation ID<br/>và authorized retrieval scope"]
    SCOPE --> CTX["ChatClient prompt<br/>advisors params"]
    CTX --> MEM["Memory / Vector / Tools"]
    MEM --> MODEL["ChatModel"]
```

Luồng bảo mật nên **fail closed**: nếu không biết owner, không tiếp tục đọc memory hoặc gọi tool. Áp dụng ACL riêng cho repository và Vector Store; không chỉ thêm role text vào prompt và hy vọng model giữ bí mật.

### 14.2. Thứ tự Advisor không giải quyết lost update

Hai request cùng conversation ID có thể cùng nạp snapshot cũ, gọi model rồi ghi message mới. Ngay cả nếu Advisor được sắp đúng và repository `saveAll` thay snapshot atomically, toàn bộ quy trình read–modify–write vẫn có thể **lost update**. Cần tuần tự hóa theo conversation, optimistic locking/versioning hoặc một event/session architecture phù hợp.

Với retry, một `requestId` có thể giúp nhận diện một lượt logic, **không dùng `conversationId` làm idempotency key** vì một hội thoại chứa nhiều lượt. Context key chỉ truyền ID; hệ thống nghiệp vụ mới quyết định retry nào được ghi hoặc phát lại.

### 14.3. Chi phí và token

Đổi order có thể khiến một Advisor đọc prompt **trước hoặc sau khi** memory/RAG thêm dữ liệu. Một logger đặt ngoài memory có thể không đo đúng số token được thêm; một logger đặt trong có thể quan sát nội dung nhạy cảm. Do đó cần:

- Đo token input/output bằng metadata provider hoặc observability phù hợp, không suy từ `getText().length()`.
- Giám sát `maxMessages`, `TOP_K`, số đoạn retrieval và tool calls để tránh prompt phình to.
- Không log toàn bộ `request.context()`, `ChatClientResponse.toString()` hoặc prompt sau khi ghép memory/RAG.
- Không dùng user ID/conversation ID làm metric label có cardinality cao; dùng key đã ẩn danh hoặc tổng hợp theo tenant được phép.
- Không gọi `nextCall` hai lần trong một Advisor bình thường: có thể tạo hai model calls, ghi memory trùng và phát sinh chi phí.

### 14.4. Những gì có thể lưu và nên xóa

Context của một request không tự trở thành một bản ghi trong `ChatMemoryRepository`. Ngược lại, một custom Advisor có thể chủ động ghi log/audit lâu dài; khi đó phải có chính sách lưu trữ, thời hạn xóa và quyền truy cập riêng.

Nếu ứng dụng đồng thời dùng `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor`, thao tác `chatMemory.clear(id)` chỉ xóa repository tương ứng; dữ liệu vector cần quy trình xóa riêng. Các key context tự đặt cũng không tạo ra cơ chế “xóa ở mọi backend”.

## 15. Những sai lầm và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần xem | Hướng xử lý |
| --- | --- | --- |
| Trace có hai bước giống tên | Hai Advisor trùng `getName()` | Đặt tên phân biệt, kiểm tra cấu hình lúc khởi động |
| Đổi tên nhưng thứ tự không đổi | `getName()` không sắp xếp chain | Kiểm tra `getOrder()` |
| Logger chạy trước nhưng thấy lịch sử đã thêm | Memory có order gần `Integer.MIN_VALUE` | In order thật; xác định “trước” tương đối với memory |
| Hai Advisor cùng order, hành vi không ổn định | Thứ tự bằng nhau không được bảo đảm | Dùng order khác nhau khi có phụ thuộc |
| Không có memory mặc dù đã thêm Advisor | Thiếu `ChatMemory.CONVERSATION_ID` | Truyền ID ở mỗi request bằng `AdvisorSpec.param` |
| Memory của hai user bị trộn | ID chung, bị sửa hoặc thiếu kiểm tra quyền | Tạo canonical ID từ backend, cấm ghi đè key framework |
| `ClassCastException` ở context | Cùng key có nhiều kiểu dữ liệu | Registry/namespace, `instanceof` và fail fast |
| Một flag của Advisor bị đổi ngẫu nhiên | Hai component dùng cùng key hoặc field singleton | Single-writer key, local state theo request |
| RAG lấy dữ liệu sai tenant | Scope vector không đồng nhất scope memory | Kiểm tra quyền và metadata filter tại nguồn |
| Custom Advisor không chạy trong stream | Chỉ triển khai `CallAdvisor` | Thêm `StreamAdvisor` và test `.stream()` |
| Mất event cuối khi stream cancel | Publisher chưa hoàn tất | Phân biệt COMPLETE/ERROR/CANCEL |
| Context “biến mất” ở lượt tiếp theo | Hiểu sai phạm vi context | Sử dụng repository/event log nếu cần lưu lâu |
| Lỗi tăng token/chi phí | Advisor gọi next nhiều lần hoặc retrieval lặp | Theo dõi model calls, budget và idempotency |
| API không compile sau nâng cấp | Copy `AdvisedRequest` hoặc API memory cũ | Đối chiếu Spring AI 2.0+ Javadoc và migration |

## 16. Bài tập tình huống

**Tình huống:** Ứng dụng đào tạo Java sử dụng một `ChatClient` chung. Team A viết `TenantScopeAdvisor`, team B viết `LearningTraceAdvisor`, team C bật `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor`. Có hai học viên cùng tên thread “lesson-1”, thuộc hai tenant khác nhau.

Các Advisor tùy biến ban đầu có:

```text
TenantScopeAdvisor:
  getName() = "Advisor"
  getOrder() = -100
  context key = "conversationId"

LearningTraceAdvisor:
  getName() = "Advisor"
  getOrder() = -100
  context key = "conversationId"

MessageChatMemoryAdvisor:
  getOrder() = Ordered.HIGHEST_PRECEDENCE + 200
```

**Yêu cầu:**

1. Chỉ ra ít nhất **ba xung đột** từ tên, thứ tự và context trong cấu hình trên.
2. Đặt lại `getName()` cho hai custom Advisor theo quy ước có namespace, không lộ ID người dùng.
3. Chọn một giá trị order để validation chạy **trước** memory (và giải thích tại sao `-100` không đáp ứng khi memory ở `HIGHEST_PRECEDENCE + 200`).
4. Tạo ba key riêng: canonical conversation ID của Spring AI, trace request ID và một cờ validation nhỏ gọn; xác định owner/type/lifetime của từng key.
5. Giả sử tenant A và B cùng có thread “lesson-1”. Backend cần sinh/tra cứu conversation ID thế nào để không đọc nhầm lịch sử?
6. Viết một `CallAdvisor` giữ nguyên `ChatMemory.CONVERSATION_ID`, thêm marker bằng `request.mutate().context(...)` rồi gọi `nextCall` đúng một lần.
7. Viết test chứng minh hai Advisor cùng `getOrder()=0` không được xem là có thứ tự bảo đảm.
8. Viết test custom Advisor từ chối một giá trị request ID kiểu `Integer` và một marker đã tồn tại.
9. Mở rộng sang `.stream()`: state nào thuộc mỗi subscription, cách đo `ON_COMPLETE/CANCEL` và lý do không dùng `ThreadLocal` chung?
10. Khi người dùng xóa hội thoại, hãy phân biệt xóa `ChatMemoryRepository`, Vector Store, audit log và các key chỉ tồn tại trong request context.
11. Nếu token tăng mạnh sau khi thêm RAG, bạn sẽ đo số lượng retrieval, vị trí Advisor và model calls như thế nào?

**Đối chiếu trọng tâm:** `getName()` phải phân biệt; `getOrder()` nhỏ hơn chạy trước ở chiều request, response đi ngược; một key context chỉ có một owner và kiểu rõ ràng. `ChatMemory.CONVERSATION_ID` là khóa framework bắt buộc theo request, **không dùng làm chỗ ghi trace ID** và cũng không thay thế xác thực/phân quyền.

## 17. Checklist triển khai và nguồn tham khảo

### Checklist trước khi phát hành

- [ ] Mỗi Advisor trong chain có `getName()` ổn định, phân biệt và không chứa PII.
- [ ] Các Advisor có phụ thuộc logic không dùng chung `getOrder()`.
- [ ] Đã kiểm tra thứ tự thật của memory, tool calling và các Advisor nghiệp vụ.
- [ ] Biết request chạy theo order tăng dần còn response quay ngược.
- [ ] Có registry khóa context với owner/type/schema/lifetime cho các key tùy biến.
- [ ] Không chiếm `ChatMemory.CONVERSATION_ID`, `VectorStoreChatMemoryAdvisor.TOP_K` hoặc các key framework khác.
- [ ] Không chuyển raw user input vào key dành cho scope/authorization.
- [ ] Dữ liệu quan trọng được cấp/kiểm tra quyền ở service trước khi gọi ChatClient.
- [ ] Custom Advisor dùng `request.mutate().context(key,value).build()` khi cần request mới.
- [ ] Có kiểm tra xung đột, null, sai kiểu và không âm thầm ghi đè key.
- [ ] Có test cho `CallAdvisor` và `StreamAdvisor` nếu logic áp dụng cả hai.
- [ ] Không dùng field mutable singleton/ThreadLocal làm conversation ID dùng chung.
- [ ] Có test hai user/tenant với ID khác nhau và RAG metadata filter.
- [ ] Có idempotency, giới hạn token, retention và test request đồng thời.
- [ ] Log/metric không chứa prompt nguyên văn, context nhạy cảm hoặc tool arguments.
- [ ] Khi nâng Spring AI, xác minh lại reserved keys và order mặc định của phiên bản thực tế.

### Tài liệu Spring AI chính thức

- [Spring AI 2.0 — Advisors API: getName, getOrder, CallAdvisor và StreamAdvisor](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0.1 — Javadoc Advisor và các hằng số order](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/Advisor.html)
- [Spring AI 2.0.1 — Javadoc ChatClientRequest: prompt/context/mutate](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.html)
- [Spring AI 2.0.1 — Javadoc ChatClientRequest.Builder.context](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.Builder.html)
- [Spring AI 2.0.1 — Javadoc ChatClientResponse và Builder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientResponse.html)
- [Spring AI 2.0 — ChatClient API và tham số Advisor theo request](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Chat Memory và conversation ID bắt buộc](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Tool Calling và vị trí memory ngoài vòng tool](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0 — Upgrade Notes, thay đổi khóa conversation](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI — API Session Memory và context keys của nhánh mới](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Chat Memory deprecation và hướng dẫn chuyển Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

**Lưu ý nâng cấp:** từ Spring AI **2.1.0**, các API `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống bị đánh dấu deprecated để chuyển sang **Session Memory**; riêng `VectorStoreChatMemoryAdvisor` không bị deprecated theo tài liệu hiện hành. Session Memory có những **context keys và Advisor khác** (ví dụ `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY`). Không tự dùng các hằng số hoặc giả định về order của Spring AI 2.0 cho Session Memory mà chưa đối chiếu API phiên bản đích.

**Kết luận:** Tùy biến Advisor đáng tin cậy bắt đầu từ ba quyết định nhỏ nhưng có sức ảnh hưởng lớn: **tên Advisor phân biệt và ổn định**, **thứ tự phản ánh đúng phụ thuộc request/response**, **khóa context có namespace và quyền sở hữu rõ ràng**. Kết hợp chúng với quyền truy cập conversation tại service, kiểm thử chuỗi thực tế, giới hạn ghi nhớ và kiểm soát dữ liệu nhạy cảm để tránh một thay đổi logging hay retrieval làm sai toàn bộ hội thoại.
