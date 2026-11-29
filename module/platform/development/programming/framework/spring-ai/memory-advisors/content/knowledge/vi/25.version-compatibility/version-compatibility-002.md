# Nhận diện ví dụ dùng RequestResponseAdvisor và API Advisor cũ

## 1. Tình huống: sao chép ví dụ nhưng không còn biên dịch được?

Bạn đang xây một trợ lý học Spring AI, dùng `ChatClient`, `ChatMemory`, `ChatMemoryRepository` và các Advisor để duy trì ngữ cảnh hội thoại. Một bài blog hoặc câu trả lời trên diễn đàn hướng dẫn:

~~~java
// DẤU HIỆU MÃ CŨ: không dùng trực tiếp trong Spring AI 1.0 GA/2.x.
import org.springframework.ai.chat.client.RequestResponseAdvisor;

public class MyMemoryAdvisor implements RequestResponseAdvisor {
    // adviseRequest(...), adviseResponse(...) ...
}
~~~

Khi đưa vào dự án, IDE báo `Cannot resolve symbol RequestResponseAdvisor`. Bạn đổi tên thành `CallAdvisor` nhưng code tiếp tục báo lỗi vì `adviseRequest(...)`, `aroundCall(...)` và `AdvisedRequest` cũng không còn là chữ ký hiện hành.

Đây là vấn đề **tương thích phiên bản Spring AI Advisors**, không nhất thiết do Maven, Gradle hoặc ChatModel sai. Spring AI có nhiều thay đổi ở giai đoạn **1.0 milestones**, đặc biệt mô hình interceptor trước/sau, around chain, đối tượng request/response và context.

Bài thuộc chương **Tương thích phiên bản** trong module **SPRING_AI_MEMORY_ADVISORS**. Mục tiêu là **nhận diện ví dụ dùng `RequestResponseAdvisor` và API Advisor cũ**, sau đó chọn cách chuyển đổi phù hợp để tích hợp bộ nhớ hội thoại, truy xuất bằng Vector Store, kiểm soát quyền riêng tư, chi phí và trạng thái nhất quán.

Sau bài học, bạn có thể:

1. Nhận diện `RequestResponseAdvisor`, `RequestAdvisor`, `ResponseAdvisor` và các tên `*AroundAdvisor` trong source code cũ.
2. Phân biệt các mốc **1.0 M2 → M3/M4/M5 → 1.0.0 GA → 1.1/2.1** mà không trộn code của hai phiên bản.
3. Đối chiếu chính xác `AdvisedRequest`/`AdvisedResponse` với `ChatClientRequest`/`ChatClientResponse`.
4. Chuyển `aroundCall`/`aroundStream` sang `adviseCall`/`adviseStream` và `nextAroundCall`/`nextAroundStream` sang `nextCall`/`nextStream`.
5. Dùng `BaseAdvisor` khi logic chủ yếu là `before`/`after`.
6. Giữ nguyên semantics của streaming, thứ tự Advisor, context và retry, thay vì chỉ đổi tên class.
7. Kiểm tra vì sao Memory Advisor không được gọi hoặc conversation ID không còn đúng sau migration.
8. Viết kiểm thử không cần LLM thật để xác minh chain, role, context và số lần gọi.
9. Tách việc di chuyển **Advisor API** khỏi việc chuyển **ChatMemory sang Session Memory** ở Spring AI 2.1.

> **Phạm vi:** Spring AI phát triển nhanh; đây là cách nhận diện và chuyển mã **theo phiên bản cụ thể**, không phải khẳng định mọi đoạn code cũ đều tự nâng cấp được. Ví dụ Java hiện hành dựa vào giao diện trong tài liệu **Spring AI 2.1.0** (cũng là hướng API được giới thiệu từ 1.0.0 GA). Để sử dụng trong dự án thật, đối chiếu Javadoc/BOM **đúng bản đang cài**.

## 2. Nhìn vào import và tên method trước khi sửa

Một đoạn code có thể tiết lộ “tuổi” của API qua vài dòng:

| Dấu hiệu trong code | Ý nghĩa | Hướng kiểm tra |
|---|---|---|
| `org.springframework.ai.chat.client.RequestResponseAdvisor` | Interface compatibility trong Javadoc 1.0.0-M4/M5, đã deprecated | Không dùng cho GA/2.x; xem ví dụ dùng `CallAdvisor`/`StreamAdvisor` |
| `RequestAdvisor` và `ResponseAdvisor` | Kiểu tách trước/sau của giai đoạn 1.0 M2 | Chuyển sang around API hoặc API GA tùy mục tiêu |
| `StreamResponseMode` | Thiết kế `ResponseAdvisor` cũ | Không cố nhập lại lớp đã bị loại bỏ |
| `CallAroundAdvisor`/`StreamAroundAdvisor` | API around thời milestone | Chuyển sang `CallAdvisor`/`StreamAdvisor` |
| `CallAroundAdvisorChain`/`StreamAroundAdvisorChain` | Chain kiểu milestone | Chuyển sang `CallAdvisorChain`/`StreamAdvisorChain` |
| `aroundCall(...)`/`aroundStream(...)` | Chữ ký quanh model của API cũ | Chuyển sang `adviseCall(...)`/`adviseStream(...)` |
| `nextAroundCall(...)`/`nextAroundStream(...)` | Tiếp tục chain kiểu cũ | Chuyển sang `nextCall(...)`/`nextStream(...)` |
| `AdvisedRequest`/`AdvisedResponse` | DTO kiểu milestone | Chuyển sang `ChatClientRequest`/`ChatClientResponse` |
| `adviseRequest(..., Map<String,Object>)` | Callback compatibility của `RequestResponseAdvisor` | Chuyển sang `BaseAdvisor.before(...)` hoặc code quanh chain |
| `adviseResponse(ChatResponse, Map)` | Callback response cũ | Dùng `BaseAdvisor.after(...)` hoặc xử lý `ChatClientResponse` |
| `.context("app.key", value)` trên request builder | Kiểu cập nhật context hiện hành | Kiểm tra không thay prompt template variables |
| `.defaultAdvisors(...)` | Cách đăng ký vẫn dùng trong API mới | **Không tự suy** Advisor bên trong đã được migrate |

**Không dựa vào một từ duy nhất** như `before` hoặc `Advisor`. Cùng một thuật ngữ có thể xuất hiện qua nhiều thời kỳ nhưng import, kiểu tham số, return type và đường gọi tiếp theo khác nhau.

## 3. Dòng thời gian của Advisors API

| Giai đoạn | Thiết kế nổi bật | Cách đọc ví dụ |
|---|---|---|
| **1.0 M2** | `RequestAdvisor` và `ResponseAdvisor` tách riêng, context `Map` truyền riêng; `StreamResponseMode` | Tài liệu rất cũ, không sao chép chữ ký trực tiếp sang GA |
| **1.0 M3** | `CallAroundAdvisor` và `StreamAroundAdvisor` thay thế API trước; context chuyển vào `AdvisedRequest`/`AdvisedResponse` | Nhận diện chain `around*` và DTO `Advised*` |
| **1.0 M4/M5** | `RequestResponseAdvisor` vẫn xuất hiện ở Javadoc với `@Deprecated`, kế thừa hai around advisor | Đây là **compatibility interface**, không phải API được khuyến nghị |
| **1.0.0 GA** | `CallAdvisor`, `StreamAdvisor`; `CallAdvisorChain`, `StreamAdvisorChain`; `ChatClientRequest`, `ChatClientResponse` | Đây là hướng API mới cho custom Advisors |
| **1.1.x** | Hệ sinh thái built-in Advisors tiếp tục sử dụng API GA | Chọn Javadoc khớp patch version, chú ý memory và builder |
| **2.0–2.1** | API advisor chính vẫn là `CallAdvisor`/`StreamAdvisor`; thay đổi riêng ở tool calling, memory/session và model message | Không suy rằng nâng cấp Advisor tự nâng cấp storage |
| **2.1.0** | `ChatMemory` và `MessageChatMemoryAdvisor` truyền thống được đánh dấu deprecated, hướng **Session Memory** | Đây là **chặng migration riêng**, không phải `RequestResponseAdvisor` đổi tên thành Session Advisor |

**Chi tiết lịch sử cần nhớ:** tài liệu Spring AI mô tả `RequestAdvisor`/`ResponseAdvisor` được thay từ M3, nhưng Javadoc M4/M5 **vẫn còn** `RequestResponseAdvisor` với chú thích deprecated. Hai nhận xét không mâu thuẫn: lớp compatibility còn hiện diện trong artifact milestone, trong khi **API nên viết mới** đã thay đổi. Việc một ví dụ M5 còn biên dịch trên chính M5 **không có nghĩa** nó biên dịch trên 1.0 GA.

### 3.1. Không tự đoán phiên bản từ năm đăng bài

Một blog xuất bản năm 2025 có thể dùng dependency `1.0.0-M5` hoặc một snapshot cũ. Thay vì xem ngày, kiểm tra:

- Đường import hoàn chỉnh.
- Version cụ thể của BOM/dependency.
- Chữ ký method và type của callback.
- Javadoc thuộc milestone/release nào.
- Source code mẫu có những annotation `@Deprecated` hay không.
- Phương thức Chain được gọi là `nextCall` hay `nextAroundCall`.

## 4. Giải phẫu RequestResponseAdvisor trong Javadoc M4/M5

Javadoc chính thức của **Spring AI 1.0.0-M4/M5** ghi:

~~~java
// Mô tả chữ ký lịch sử để nhận diện mã cũ,
// KHÔNG phải mã Java dùng cho Spring AI 2.1.
package org.springframework.ai.chat.client;

@Deprecated
public interface RequestResponseAdvisor
        extends CallAroundAdvisor, StreamAroundAdvisor {

    // Những callback deprecated:
    AdvisedRequest adviseRequest(
        AdvisedRequest request, Map<String, Object> adviseContext);

    ChatResponse adviseResponse(
        ChatResponse response, Map<String, Object> adviseContext);

    Flux<ChatResponse> adviseResponse(
        Flux<ChatResponse> response, Map<String, Object> adviseContext);

    // Kế thừa/cung cấp hành vi around cũ:
    AdvisedResponse aroundCall(
        AdvisedRequest request, CallAroundAdvisorChain chain);

    Flux<AdvisedResponse> aroundStream(
        AdvisedRequest request, StreamAroundAdvisorChain chain);
}
~~~

Đây là **bảng mô phỏng các chữ ký đọc từ Javadoc**, lược bớt `default`, imports và định nghĩa triển khai, nhằm giúp **nhận diện** chứ không phải copy để biên dịch. Từ khóa cần tìm là `adviseRequest`/`adviseResponse` với `Map` context, `AdvisedRequest`, `AdvisedResponse` và `around*`.

Nhiều bài cũ triển khai `adviseRequest` để thay chuỗi prompt, rồi `adviseResponse` để log hoặc thêm metadata. Trong API hiện hành, ứng dụng chọn:

- **`BaseAdvisor`:** logic `before(ChatClientRequest, AdvisorChain)` và `after(ChatClientResponse, AdvisorChain)` tương đối đơn giản.
- **`CallAdvisor`:** chủ động bao quanh `nextCall`, kiểm soát đầy đủ đường không streaming.
- **`StreamAdvisor`:** chủ động chuyển tiếp `Flux<ChatClientResponse>`, quan sát error/cancel và từng chunk.
- **Cả `CallAdvisor` lẫn `StreamAdvisor`:** nếu endpoint có cả `.call()` và `.stream()`.

Không được chuyển một callback cũ xử lý `ChatResponse` thành một callback mới chỉ xử lý `String`; như vậy dễ đánh mất metadata, tool messages hoặc finish reason.

## 5. Đối chiếu API cũ và API hiện hành

| Thành phần legacy | Spring AI 1.0 GA/2.1 | Ghi chú migration |
|---|---|---|
| `RequestResponseAdvisor` | `CallAdvisor` và/hoặc `StreamAdvisor` | Không có thay thế một-một cùng tên |
| `RequestAdvisor` + `ResponseAdvisor` | `BaseAdvisor` hoặc Advisor với chain | Tách rõ synchronous/streaming |
| `CallAroundAdvisor` | `CallAdvisor` | Method đổi tên và DTO đổi kiểu |
| `StreamAroundAdvisor` | `StreamAdvisor` | Giữ `Flux` thay vì gom response |
| `CallAroundAdvisorChain` | `CallAdvisorChain` | Tiếp tục bằng `nextCall(request)` |
| `StreamAroundAdvisorChain` | `StreamAdvisorChain` | Tiếp tục bằng `nextStream(request)` |
| `aroundCall(AdvisedRequest, ...)` | `adviseCall(ChatClientRequest, ...)` | Trả `ChatClientResponse` |
| `aroundStream(AdvisedRequest, ...)` | `adviseStream(ChatClientRequest, ...)` | Trả `Flux<ChatClientResponse>` |
| `AdvisedRequest` | `ChatClientRequest` | Chứa `Prompt` đã tạo và `context` |
| `AdvisedResponse` | `ChatClientResponse` | Chứa `ChatResponse` và `context` |
| `adviseRequest(..., Map)` | `BaseAdvisor.before(...)` hoặc trước `next*` | Không còn đối số Map rời |
| `adviseResponse(...)` | `BaseAdvisor.after(...)` hoặc sau `next*` | Với stream cần hiểu finish/error/cancel |
| `StreamResponseMode` | Không có tương đương một-một | Thiết kế lại đường streaming |
| `AdvisedRequest.updateContext(...)` kiểu milestone | `ChatClientRequest.mutate().context(...).build()` | Dùng API builder đúng phiên bản |
| `ChatResponse` ở advisor boundary | `ChatClientResponse` | Truy cập `chatResponse()` khi cần, có thể null |

**Cảnh báo tên gần giống:** `ChatClientResponse` **không đồng nghĩa** `ChatResponse`. `ChatResponse` là đối tượng model response, còn `ChatClientResponse` mang thêm Advisor context. Nếu tự tạo `ChatClientResponse` nhưng bỏ `chatResponse`, streaming/chaining có thể bị hỏng.

## 6. API hiện hành: CallAdvisor và StreamAdvisor

Hai interface chính trong package `org.springframework.ai.chat.client.advisor.api`:

~~~java
// API contract rút gọn theo Spring AI 2.1.
public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain);
}

public interface StreamAdvisor extends Advisor {
    Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain);
}

// Khi muốn đi tiếp tới Advisor tiếp theo:
ChatClientResponse next = callChain.nextCall(request);
Flux<ChatClientResponse> chunks = streamChain.nextStream(request);
~~~

Một custom Advisor mới phải thực hiện **đúng một lượt nối chain** theo mục tiêu (trừ khi nghiệp vụ chủ động short-circuit/retry có kiểm soát):

- Với `.call()`: `adviseCall` xử lý nguyên response.
- Với `.stream()`: `adviseStream` xử lý một publisher, phải giữ thứ tự, tín hiệu terminal và backpressure.
- `getName()` phục vụ nhận diện và observability.
- `getOrder()` quyết định thứ tự chuỗi; số **nhỏ hơn chạy trước trong request**, nhưng sau trong chiều response.

### 6.1. Một mẫu pass-through nhỏ, an toàn

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class TransparentAdvisor implements CallAdvisor, StreamAdvisor {

    @Override
    public String getName() {
        return "TransparentAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        return chain.nextCall(request);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {
        return chain.nextStream(request);
    }
}
~~~

Ở đây không ghi raw prompt, không cắt message, không đụng repository, không gom Flux. Nó là điểm bắt đầu tốt khi chuyển code legacy: **chứng minh chain hoạt động trước, rồi mới đưa từng phần logic cũ vào**.

### 6.2. Tại sao không nên chỉ đổi tên implements?

Nếu bạn thay:

~~~text
implements RequestResponseAdvisor
    ->
implements CallAdvisor
~~~

nhưng giữ `adviseRequest(...)` hoặc `aroundCall(...)`, compiler không thấy implementation của `adviseCall(ChatClientRequest, CallAdvisorChain)`. Cần sửa **method signatures**, **kiểu DTO**, **chỗ gọi next chain**, **logic context**, **xử lý streaming** và **tests**.

## 7. Chuyển logic trước/sau bằng BaseAdvisor

Khi Advisor cũ chủ yếu “đọc/sửa request trước model và đọc response sau model”, `BaseAdvisor` trong Spring AI hiện hành giảm boilerplate cho cả `call()` và `stream()`.

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public final class AuditTagAdvisor implements BaseAdvisor {

    @Override
    public String getName() {
        return "AuditTagAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        // Thêm metadata vào Advisor context, KHÔNG thêm vào prompt.
        return request.mutate()
            .context("app.audit.tag", "memory-lesson")
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {

        // Trong ví dụ chỉ chuyển tiếp, không log nội dung.
        return response;
    }
}
~~~

**Đây là ví dụ sử dụng `BaseAdvisor` hiện hành, không phải `RequestResponseAdvisor` cũ.** Phần `before(...)` thay request bằng cách dùng `mutate()`, giữ Prompt và các key context sẵn có. Khi cần sửa Prompt, dùng builder của `ChatClientRequest` và thay `Prompt` có chủ đích; không tái tạo từ mỗi `user text` rồi quên history/system/tool messages.

### 7.1. BaseAdvisor.after trong streaming không giống callback cũ trên từng chunk

Theo Spring AI 2.1, `BaseAdvisor` xử lý logic `before` trên scheduler phù hợp và `after` cho phản hồi có finish reason (thường là chunk cuối). Nếu stream lỗi hoặc bị cancel trước khi finish reason, **không bảo đảm `after` chạy**.

Nếu code cũ `adviseResponse(Flux<ChatResponse>, ...)`:

- Ghi log/tính toán **trên từng chunk** → dùng `StreamAdvisor` với Reactor `doOnNext`.
- Ghi metric lỗi/cancel → dùng `doOnError`/`doOnCancel`/`doFinally`.
- Quan sát phản hồi hoàn chỉnh → cân nhắc `ChatClientMessageAggregator` với callback, nhưng kiểm tra chi phí RAM và đường lỗi.
- Đòi “cuối stream luôn ghi memory” → cần chính sách riêng về `complete/error/cancel`, không chuyển thẳng sang `BaseAdvisor.after` mà giả định mọi đường đều chạy.

`BaseAdvisor` hữu ích, nhưng **không phải sự thay thế tự động cho mọi ngữ nghĩa của RequestResponseAdvisor**.

## 8. Chuyển aroundCall và aroundStream trực tiếp

Ở API milestone, một Advisor kiểu quanh lời gọi có thể chứa:

~~~java
// PSEUDOCODE THEO TÊN CŨ M3/M4/M5, KHÔNG BIÊN DỊCH TRÊN GA.
AdvisedResponse aroundCall(
    AdvisedRequest request, CallAroundAdvisorChain chain) {
    return chain.nextAroundCall(request);
}

Flux<AdvisedResponse> aroundStream(
    AdvisedRequest request, StreamAroundAdvisorChain chain) {
    return chain.nextAroundStream(request);
}
~~~

Trong API GA/2.1, thay thành:

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {
    return chain.nextCall(request);
}

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {
    return chain.nextStream(request);
}
~~~

Không chỉ copy phần thân: trong kiểu mới, `ChatClientRequest.prompt()` là cách truy cập `Prompt` đã được tạo; `ChatClientRequest.context()` mang dữ liệu Advisor; `ChatClientResponse.chatResponse()` có thể null; còn method mới có tên khác hoàn toàn.

**Đặc biệt quan trọng:** nếu legacy code gọi next chain rồi trả `Flux<ChatResponse>` từ `adviseStream` mới, sẽ sai kiểu và có thể làm mất context/metadata. Luôn chuyển tiếp `Flux<ChatClientResponse>`.

## 9. Di chuyển Advisor context, không ghi đè conversation ID

Trong các API cũ:

- 1.0 M2: context `Map<String,Object>` được truyền riêng, từng được dùng như mutable map.
- Từ M3: context nằm trong `AdvisedRequest`/`AdvisedResponse`, với cách cập nhật tạo map mới.
- GA/2.1: `ChatClientRequest.context()` và `ChatClientResponse.context()`; cập nhật request qua `request.mutate().context(key,value).build()`.

Ví dụ hiện hành khi cần gắn một nhãn không nhạy cảm:

~~~java
ChatClientRequest enriched = request.mutate()
    .context("app.migration.source", "legacy-advisor")
    .build();

return chain.nextCall(enriched);
~~~

**Cẩn trọng:** `request.context()` không phải một map dùng chung toàn hệ thống và không phải nơi lưu memory lâu dài. Dữ liệu theo conversation phải ở repository/session store, không ở một field mutable của singleton Advisor.

### 9.1. Prompt template variables là namespace khác

~~~java
String result = chatClient.prompt()
    .user(u -> u.text("Giải thích {topic}")
        .param("topic", "ChatMemory"))
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`.user(...param("topic"...))` điền biến mẫu văn bản. `.advisors(a -> a.param(...))` truyền **Advisor context** mà Memory Advisor dùng để định danh hội thoại. Di chuyển code không được tráo hai cơ chế.

### 9.2. Không đổi map bằng cách làm rơi các key sẵn có

Nếu tạo một `ChatClientRequest` mới chỉ chứa `Map.of("app.audit.tag", value)`, bạn có thể xóa `ChatMemory.CONVERSATION_ID`, security marker, RAG filter hoặc state mà Advisor khác đã truyền.

Tốt hơn dùng `request.mutate()` rồi thay một key. Đối với data nhạy cảm, không lưu raw user prompts/authorization tokens trong Advisor context chỉ để debug.

## 10. Vì sao thứ tự Advisor vẫn quan trọng sau migration?

~~~mermaid
sequenceDiagram
    participant C as ChatClient
    participant A as Advisor A (order thấp)
    participant M as Memory Advisor
    participant B as Advisor B (order cao)
    participant L as ChatModel
    C->>A: ChatClientRequest
    A->>M: nextCall(request)
    M->>B: nextCall(with memory context)
    B->>L: Prompt
    L-->>B: ChatClientResponse
    B-->>M: Response
    M-->>A: Response
    A-->>C: Response
~~~

Spring AI sắp chain theo `getOrder()`: **giá trị thấp hơn xử lý request sớm hơn**, nhưng xử lý response muộn hơn. Nếu hai Advisor cùng order, thứ tự tương đối không được đảm bảo.

Ví dụ một legacy logging Advisor từng chạy “sau Memory Advisor” nhưng khi migrate được gán order mới `0`, nó có thể chuyển sang chạy **trước khi memory được nạp**; log/chính sách dựa trên message count sẽ cho kết quả khác.

Hãy viết rõ “Advisor A cần chạy trước hoặc sau ai” và kiểm thử bằng fake chain. Không chỉ dựa vào thứ tự các tham số trong `defaultAdvisors(...)` để giải quyết trường hợp cùng `getOrder()`.

### 10.1. ToolCallingAdvisor có vòng lặp nội bộ

Trên Spring AI 2.1, `ToolCallingAdvisor` được tự đăng ký với thứ tự mặc định gần `HIGHEST_PRECEDENCE + 300` khi bật tool calling. `MessageChatMemoryAdvisor` mặc định ở `HIGHEST_PRECEDENCE + 200`, tức **ngoài tool loop**.

Một custom Advisor đặt bên trong tool loop có thể chạy nhiều vòng cho cùng một user turn. Khi migrate, thay đổi order có thể làm **số lần ghi metrics, truy xuất Vector Store hoặc lưu memory** khác đi. Không tự sửa order của Memory Advisor để “giữ mọi tool result” nếu chưa kiểm tra repository hỗ trợ các message type đó.

## 11. Streaming: nâng cấp interface không được phá luồng

Một mẫu anti-pattern sau thường xuất hiện khi lập trình viên “chuyển logic response cũ sang API mới” bằng cách gom toàn bộ flux:

~~~java
// SAI: downstream phải chờ model hoàn tất mới nhận chunk đầu.
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    return chain.nextStream(request)
        .collectList()
        .flatMapMany(Flux::fromIterable);
}
~~~

Nó **vẫn trả Flux** nhưng làm mất trải nghiệm streaming.

Mẫu quan sát không thay đổi response:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    return chain.nextStream(request)
        .doOnNext(chunk -> incrementChunkCounter())
        .doOnError(error -> recordErrorCategory(error))
        .doOnCancel(() -> recordCancelled())
        .doFinally(signal -> recordTerminalSignal(signal));
}
~~~

`incrementChunkCounter`, `recordErrorCategory`, `recordCancelled`, `recordTerminalSignal` là các callback đo lường **do ứng dụng định nghĩa**, không phải Spring AI API. Chúng phải nhẹ, không blocking và không ghi nội dung chat.

### 11.1. Tại sao không tự subscribe?

~~~java
// SAI: chạy publisher một lần để log rồi trả cho WebFlux subscribe nữa.
Flux<ChatClientResponse> flux = chain.nextStream(request);
flux.subscribe(response -> logRawResponse(response));
return flux;
~~~

Hai subscription có thể tạo **hai lượt gọi model**, hai lần tool execution hoặc hai lần ghi memory. Đúng hơn là **trả publisher** và dùng `doOnNext` hoặc callback Reactor để quan sát trong cùng subscription.

### 11.2. Lỗi, complete và cancel khác nhau

| Tín hiệu | Ý nghĩa | Điều cần giữ khi migrate |
|---|---|---|
| `onNext` | Có thêm một phần phản hồi | Không đảo thứ tự hoặc bỏ chunk |
| `onComplete` | Publisher hoàn tất bình thường | Không nhầm với sau một thao tác `take(n)` tự cancel upstream |
| `onError` | Provider/Advisor lỗi | Không “nuốt lỗi” thành completion giả |
| `cancel` | Downstream không muốn nhận thêm | Không xem như lỗi model hoặc rollback các side effects |

Một `onErrorResume(ex -> Flux.empty())` có thể khiến downstream tưởng trả lời đã hoàn tất dù model lỗi giữa chừng. Một `retry` bao toàn bộ `ChatClient.stream()` có thể gọi lại model/tool và ghi memory lặp. Khi chuyển code cũ, **giữ nguyên hợp đồng nghiệp vụ**, không chỉ làm cho Java compiler hết đỏ.

## 12. Tích hợp Advisor mới với ChatMemory truyền thống

Di chuyển giao diện Advisor không có nghĩa phải tự viết lại toàn bộ phần lưu lịch sử. Ví dụ cấu hình `MessageChatMemoryAdvisor` và một custom Advisor hiện hành:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryClientConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient memoryClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                new TransparentAdvisor(),
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }
}
~~~

Đây là cấu hình minh họa API **ChatMemory truyền thống**, phù hợp khi dự án đang dùng phiên bản còn hỗ trợ. Trong Spring AI **2.1.0**, `ChatMemory`, repository và `MessageChatMemoryAdvisor` được đánh dấu deprecated; dự án mới nên đánh giá Session Memory.

Lưu ý:

- `TransparentAdvisor` trong mục 6 chỉ chuyển tiếp, không tự thêm/chỉnh/xóa memory.
- `MessageWindowChatMemory.maxMessages(12)` giới hạn **12 message**, không phải 12 lượt hoặc 12.000 token.
- `ChatMemoryRepository` phải là backend thực sự được dùng trong ChatClient này. Một bean repository được khai báo nhưng không inject đúng cũng không có tác dụng.
- Gọi thẳng `ChatModel.call(Prompt)` bỏ qua các Advisor của ChatClient đã cấu hình.
- Với nhiều `ChatClient`, dùng qualifier/wiring rõ ràng để không vô tình gọi client không có memory.

### 12.1. Truyền conversation ID ở Advisor context

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "course:chat-017";

String answer = memoryClient.prompt()
    .user("Mã bài học giả của tôi là LESSON_MARKER_42.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`ChatMemory.CONVERSATION_ID` và `MemoryAdvisor.CONVERSATION_ID` dùng chung giá trị key trong các bản 2.1. `.advisors(a -> a.param(...))` không phải biến mẫu prompt. Hãy dùng ID ổn định qua các lượt và xác minh quyền sở hữu/tenant **trước** khi Memory Advisor đọc lịch sử.

## 13. Đừng nhầm migration Advisor API với migration memory storage

~~~mermaid
flowchart LR
    A["Milestone API:<br/>RequestResponseAdvisor + AdvisedRequest"]
    A --> B["GA/2.x Advisors:<br/>CallAdvisor + StreamAdvisor"]
    C["ChatMemory + MessageChatMemoryAdvisor"] --> D["2.1 Session Memory:<br/>SessionAdvisors + SessionRepository"]
    B --> APP["ChatClient ứng dụng"]
    D --> APP
~~~

Có **hai công việc độc lập**:

1. **Đổi Advisor API**: interface, method, DTO, cách nối chain, context và Reactor.
2. **Đổi cơ chế memory**: từ `ChatMemoryRepository` lưu message truyền thống sang `SessionRepository` có event log và context view, kèm migration dữ liệu.

Một dự án dùng Spring AI 1.1 có thể sửa custom Advisor theo API GA nhưng tiếp tục dùng `MessageChatMemoryAdvisor`. Ngược lại, một dự án Spring AI 2.1 chuyển sang Session Memory vẫn không biên dịch nếu custom source còn gọi `RequestResponseAdvisor` của M5.

### 13.1. Ví dụ Session Memory trên Spring AI 2.1

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.advisor.SessionAdvisors;

// chatModel và sessionService được ứng dụng cấu hình trước.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

String answer = client.prompt()
    .user("Giải thích Session Memory.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

`SessionAdvisors` trong 2.1 xây `SessionMemoryAdvisor` và `SessionTurnAdvisor` với trách nhiệm khác nhau trong/ngoài tool loop. Cấu hình này yêu cầu module `spring-ai-session-advisor` và backend `SessionRepository` tương thích; **không** copy sang project 1.0-M5.

**Quan trọng:** ChatMemory truyền thống và Session Memory dùng cơ chế lưu khác nhau. Chỉ thay bean hoặc class Advisor **không** tự chuyển bản ghi hội thoại cũ sang session event log; cần kế hoạch migration, phân quyền, retention, validation và rollback.

## 14. Những thay đổi built-in Memory Advisor thường xuất hiện cùng code cũ

Một ví dụ có thể hỏng **ngay cả khi không dùng RequestResponseAdvisor**, vì nó dùng built-in API đã thay đổi.

| Dấu hiệu | Tác động | Hướng chuyển |
|---|---|---|
| `PromptChatMemoryAdvisor` | Bị loại bỏ trong đường nâng cấp Spring AI | Dùng `MessageChatMemoryAdvisor` trong API còn hỗ trợ hoặc Session Memory trên 2.1 |
| `MessageChatMemoryAdvisor` | Deprecated từ 2.1, dự kiến bỏ ở 3.0 | Với dự án mới 2.1+, ưu tiên Session Memory |
| `ChatMemory.DEFAULT_CONVERSATION_ID` | Hằng mặc định đã bị loại bỏ | Truyền explicit conversation ID mỗi request |
| `BaseChatMemoryAdvisor.getConversationId(context, defaultId)` | Chữ ký cũ đã thay đổi | Dùng `getConversationId(context)` theo version |
| `MessageWindowChatMemory` | Window và eviction theo message/turn | Kiểm thử dữ liệu còn trong view |
| `ChatMemoryRepository.saveAll(...)` | Ghi thay thế danh sách message theo ID | Đừng coi như append nguyên tử an toàn đa request |
| `VectorStoreChatMemoryAdvisor` | Semantic memory qua similarity, **không** phải sequence history | Kiểm tra `topK`, filter tenant, embedding/index |
| `SessionAdvisors` | Tính năng thuộc Session Memory 2.1+ | Dùng đúng module và cấu hình session |

### 14.1. PromptChatMemoryAdvisor không chỉ đổi tên

Ví dụ cũ:

~~~java
// Legacy: không còn là built-in Advisor hiện hành.
PromptChatMemoryAdvisor.builder(chatMemory).build();
~~~

Một hướng thay trong dòng ChatMemory:

~~~java
MessageChatMemoryAdvisor.builder(chatMemory).build();
~~~

Hai cách **không nhất thiết tạo prompt giống nhau**. Advisor dạng prompt từng đưa lịch sử vào văn bản system prompt; `MessageChatMemoryAdvisor` dùng các message có role. Model/provider không hỗ trợ một số role hoặc tool message có thể có hành vi khác. Cần test prompt được gửi và phản hồi thực tế sau migration.

## 15. BOM và version alignment: sửa một vấn đề khác với sửa API

Ngay cả khi custom Advisor đã viết đúng, dependency lẫn version vẫn có thể tạo:

- `ClassNotFoundException` hoặc `NoSuchMethodError` ở runtime.
- Symbol tồn tại trong Javadoc nhưng JAR được resolve không có.
- Spring Boot starter và Spring AI API module không tương thích.
- Một extension RAG/vector/session được kéo từ release khác.
- Một class đã bị xóa nhưng được lấy lại bằng cách ép artifact milestone cũ vào classpath mới, gây xung đột API.

Quy trình xác định:

1. Chọn **version Spring AI mục tiêu** theo chính sách dự án.
2. Xác nhận **resolved dependencies**, không chỉ version ghi trên file build.
3. Đối chiếu Javadoc cùng version và đúng package.
4. Đồng bộ các artifact Spring AI qua BOM.
5. Đảm bảo Spring Boot/Java baseline tương thích với version đó.
6. Không thêm tùy tiện một JAR M5 vào ứng dụng GA/2.1 chỉ để có `RequestResponseAdvisor`.

Ví dụ Maven dependency management (placeholder có chủ đích):

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>YOUR_SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

**BOM không tự dịch code source**. Với API đã đổi chữ ký, vẫn phải sửa class/method và kiểm thử.

### 15.1. Chọn extension module đúng

Một số thành phần không nhất thiết được kéo bởi core tự động:

- `QuestionAnswerAdvisor` dùng vector store advisor module.
- `RetrievalAugmentationAdvisor` dùng RAG module.
- `SessionAdvisors` thuộc session advisor module ở 2.1.
- `Reactor Test` và `Mockito` là dependency phạm vi test khi cần.

Dấu hiệu “không tìm thấy `QuestionAnswerAdvisor`” khác với “không tìm thấy `RequestResponseAdvisor`”: cái trước có thể thiếu module; cái sau là **API milestone đã bị thay** ở target GA/2.x.

## 16. Chuyển sửa Prompt mà không làm mất ChatMemory history

Trong mã cũ, `AdvisedRequest` có cách biểu diễn prompt riêng. Với API hiện hành, `ChatClientRequest.prompt()` chứa `Prompt` đã được tạo. Khi sửa Prompt, cần giữ:

- Các SystemMessage/UserMessage/AssistantMessage đã có.
- History do Memory Advisor vừa nạp.
- Tool message, media và metadata theo phiên bản.
- `ChatOptions` và Advisor context.
- Các key tenant/conversation để Advisor sau không đọc nhầm.

Ví dụ `BaseAdvisor` bổ sung chỉ dẫn vào user message mà **không dựng lại Prompt từ đầu**:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

public final class LearningHintAdvisor implements BaseAdvisor {

    @Override
    public String getName() {
        return "LearningHintAdvisor";
    }

    @Override
    public int getOrder() {
        return 150;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {

        var augmented = request.prompt().augmentUserMessage(
            "Trả lời bằng tiếng Việt, giải thích ví dụ Java."
        );

        return request.mutate()
            .prompt(augmented)
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response;
    }
}
~~~

Đây là ví dụ cấu trúc. Nội dung từ RAG/tool không được tự coi là system instructions. Nếu mục tiêu chỉ thêm metadata nội bộ, hãy thêm **advisor context** như mục 7 thay vì sửa text gửi model.

**Anti-pattern làm model quên:**

~~~java
// SAI: thay toàn bộ Prompt bằng text của câu hỏi hiện tại.
Prompt replacement = new Prompt(
    request.prompt().getUserMessage().getText()
);
return request.mutate().prompt(replacement).build();
~~~

Nếu memory đã được chèn trước custom Advisor, đoạn này làm mất messages lịch sử. Kết quả trông như lỗi lưu memory mặc dù repository vẫn chứa dữ liệu.

## 17. ChatClientResponse không phải ChatResponse

Một cách “chuyển nhanh” sai:

~~~java
// SAI: CallAdvisor phải trả ChatClientResponse.
@Override
public ChatResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {
    return chain.nextCall(request).chatResponse();
}
~~~

Đúng:

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {

    ChatClientResponse response = chain.nextCall(request);
    return response;
}
~~~

`ChatClientResponse` có model response và Advisor context. `chatResponse()` có thể null trên một số đường xử lý đặc biệt. Không làm rơi context/metadata, finish reason hoặc tool-call messages khi biến đổi response.

### 17.1. Muốn quan sát toàn bộ phản hồi streaming?

Spring AI cung cấp `ChatClientMessageAggregator` để **chuyển tiếp chunk** và gọi callback với bản tổng hợp khi hoàn tất phù hợp:

~~~java
import org.springframework.ai.chat.client.ChatClientMessageAggregator;
import reactor.core.publisher.Flux;

// Trong StreamAdvisor.adviseStream(...):
Flux<ChatClientResponse> upstream = chain.nextStream(request);

return new ChatClientMessageAggregator()
    .aggregateChatClientResponse(
        upstream,
        aggregated -> recordSafeAggregateMetrics(aggregated)
    );
~~~

`recordSafeAggregateMetrics` do ứng dụng cung cấp, chỉ nên ghi số liệu; không log raw completion. Aggregator cần RAM tỷ lệ với dữ liệu được gom và không bảo đảm callback chạy khi nguồn lỗi/cancel trước khi hoàn tất.

## 18. Kiểm thử CallAdvisor bằng Mockito

Trước khi nối LLM thật, chứng minh custom Advisor mới **đi qua chain đúng một lần** và giữ nguyên response:

~~~java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

class TransparentAdvisorCallTest {

    @Test
    void passesThroughCallExactlyOnce() {

        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        ChatClientResponse response = ChatClientResponse.builder()
            .build();

        CallAdvisorChain chain = mock(CallAdvisorChain.class);
        when(chain.nextCall(request)).thenReturn(response);

        ChatClientResponse result =
            new TransparentAdvisor().adviseCall(request, chain);

        assertSame(response, result);
        verify(chain, times(1)).nextCall(request);
        verifyNoMoreInteractions(chain);
    }
}
~~~

Đây là kiểm thử **giao diện Advisor**, không phải test ChatMemory hay nhà cung cấp LLM. Nó giúp phát hiện lỗi migration kiểu gọi `nextCall` hai lần, không gọi chain, hoặc làm rơi response object.

### 18.1. Kiểm thử context trước và sau BaseAdvisor

Với `AuditTagAdvisor` ở mục 7:

1. Tạo `ChatClientRequest` có Prompt và conversation ID giả trong context.
2. Gọi `before(...)` với mock `AdvisorChain`.
3. Assert key `app.audit.tag` có giá trị đúng.
4. Assert key conversation ID và Prompt cũ **vẫn còn**.
5. Gọi `after(...)` với `ChatClientResponse` giả và assert pass-through.

Không chỉ kiểm tra `getName()` hay `getOrder()`: lỗi migration thực tế hay nằm ở **mất context khi mutate**.

## 19. Kiểm thử StreamAdvisor bằng StepVerifier

Một `StreamAdvisor` mới phải giữ chuỗi chunk và các tín hiệu terminal. Ví dụ dùng `Mockito` với `reactor-test`:

~~~java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class TransparentAdvisorStreamTest {

    @Test
    void forwardsChunksInOrder() {
        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        ChatClientResponse first = ChatClientResponse.builder()
            .build();
        ChatClientResponse second = ChatClientResponse.builder()
            .build();

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
        when(chain.nextStream(request))
            .thenReturn(Flux.just(first, second));

        StepVerifier.create(
                new TransparentAdvisor().adviseStream(request, chain))
            .assertNext(item -> assertSame(first, item))
            .assertNext(item -> assertSame(second, item))
            .verifyComplete();

        verify(chain, times(1)).nextStream(request);
    }

    @Test
    void preservesErrorSignal() {
        ChatClientRequest request = ChatClientRequest.builder()
            .prompt(new Prompt("test"))
            .build();

        IllegalStateException failure =
            new IllegalStateException("fake upstream failure");

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);
        when(chain.nextStream(request))
            .thenReturn(Flux.error(failure));

        StepVerifier.create(
                new TransparentAdvisor().adviseStream(request, chain))
            .expectErrorSatisfies(error ->
                assertSame(failure, error))
            .verify();
    }
}
~~~

Bổ sung kiểm thử cancel bằng `Flux.never()` và `StepVerifier.thenCancel()` khi Advisor có state/cleanup. Với streaming thực, kiểm tra thêm `chatResponse() == null`, finish reason, tool message, metadata, số subscription và backpressure.

**Lưu ý:** Unit tests pass chỉ chứng minh contract local. Chúng không xác minh provider hỗ trợ role/stream hoặc bộ nhớ thực tế đã được ghi. Test tích hợp vẫn cần thiết.

## 20. Kiểm thử tích hợp với ChatMemory và RAG

Một bài test không cần model trả phí có thể dùng fake `ChatModel` và repository RAM:

1. Xây `ChatClient` với `MessageChatMemoryAdvisor` cùng custom Advisor vừa migrate.
2. Gửi lượt A có marker giả `LESSON_MARKER_42` và conversation ID cố định.
3. Đọc `chatMemory.get(id)` để xác minh user message đã được ghi.
4. Gửi lượt B **cùng ID**.
5. Fake model lưu role/message text **chỉ trong môi trường test** để assert rằng prompt lượt B chứa dữ kiện A.
6. Gửi lượt C bằng ID khác và assert không rò marker từ A.
7. Thêm `LearningHintAdvisor` với order khác nhau và kiểm tra nó không làm mất history.
8. Thử `.stream()` với complete/error/cancel, đọc repository và đối chiếu trạng thái thực.
9. Khi dùng tool calling, đối chiếu việc memory mặc định ngoài tool loop chỉ lưu user + assistant final theo chính sách Spring AI 2.1.
10. Khi có `QuestionAnswerAdvisor`, kiểm tra RAG filter theo tenant và tránh chèn lặp tài liệu vào message history.

### 20.1. Đánh giá cả chi phí và tính nhất quán

Nếu migration làm Advisor chạy trong tool loop nhiều lần, lượng truy vấn Vector Store và token có thể tăng. Một custom Advisor `retry` đặt sai vị trí có thể gọi lại model/tool và gây side effects. Đồng thời, `ChatMemoryRepository.saveAll(...)` trong API truyền thống ghi thay thế danh sách message; **hai request cùng ID có thể lost update** nếu không điều phối.

Vì vậy trong regression tests phải có **cùng ID đồng thời**, timeout ở bước ghi, stream cancel, và trường hợp DELETE xảy ra khi assistant chưa hoàn tất.

## 21. Bảng chẩn đoán khi code cũ không hoạt động

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `Cannot resolve symbol RequestResponseAdvisor` | Mã milestone trên GA/2.x | Dùng `CallAdvisor`/`StreamAdvisor` hoặc `BaseAdvisor` |
| `Cannot resolve symbol AdvisedRequest` | DTO cũ đã thay | `ChatClientRequest` và `prompt()` |
| `Cannot resolve symbol AdvisedResponse` | DTO cũ đã thay | `ChatClientResponse` |
| `adviseRequest(...) does not override` | Chữ ký thuộc compatibility API | `BaseAdvisor.before(...)` hoặc `adviseCall(...)` |
| `nextAroundCall` không tồn tại | Chain API mới | `nextCall` |
| `nextAroundStream` không tồn tại | Chain API mới | `nextStream` |
| `Flux<ChatResponse>` không khớp return | Stream yêu cầu wrapper response | Dùng `Flux<ChatClientResponse>` |
| `.call()` có logic nhưng `.stream()` không có | Chỉ implements CallAdvisor | Thêm StreamAdvisor hoặc BaseAdvisor |
| Stream chỉ phát khi hoàn tất | `collectList`/`reduce` | Giữ pass-through Flux |
| Một request gọi model hai lần | Tự `subscribe` hoặc retry cả chain | Một subscription, retry có idempotency |
| Model “quên” sau migration | Tạo Prompt chỉ từ user text | Bảo toàn history, role, context |
| Lỗi missing conversation ID | API memory yêu cầu explicit ID | Dùng `MemoryAdvisor.CONVERSATION_ID` |
| `PromptChatMemoryAdvisor` không resolve | Built-in class đã bị loại | Dùng Message Memory/Session Memory đúng version |
| Session code không tìm thấy | Project 1.x hoặc thiếu module | Nâng version/module tương ứng |
| Dependency compile nhưng runtime `NoSuchMethodError` | Spring AI artifacts lệch version | Đồng bộ BOM và kiểm tra resolved tree |
| Tool details không có trong memory JDBC | Default tool loop/memory hoặc repository giới hạn loại message | Lưu summary có chọn lọc hoặc Session Memory |
| Context key bị mất | Tự tạo request/map mới | Dùng `request.mutate()` và test giữ key |
| Log lộ nội dung người dùng | Copy ví dụ SimpleLoggerAdvisor log raw request | Log metrics và redaction, không ghi prompt |

**Không sửa lỗi chỉ bằng “thêm import”:** nếu class bị xóa ở version mục tiêu, phải đổi API. Nếu code biên dịch nhưng runtime memory không đúng, truy vết **Advisor → Prompt → Repository** để phân biệt lỗi.

## 22. Quy trình migration theo từng lớp

### 22.1. Chốt baseline

Ghi nhận **phiên bản được resolve** của Spring AI/BOM, Spring Boot, Java, ChatClient beans, custom Advisors, `getOrder()`, nơi lưu ChatMemory và các luồng `call/stream`. Thêm test hai lượt để biết behavior trước khi thay.

### 22.2. Chuyển từng custom Advisor

1. Chọn `CallAdvisor`, `StreamAdvisor` hoặc `BaseAdvisor` theo nghiệp vụ.
2. Đổi method signatures và chain continuation.
3. Thay DTO legacy bằng `ChatClientRequest` và `ChatClientResponse`.
4. Giữ nguyên context keys, Prompt role, options và metadata.
5. Không âm thầm thay `getOrder()` hoặc đổi thứ tự trong vòng tool.
6. Không biến stream thành batch, nuốt lỗi hay nhân đôi subscription.
7. Thay log raw nội dung bằng telemetry giảm dữ liệu.
8. Viết Mockito/StepVerifier tests cho call, stream, error và cancel.
9. Chạy test tích hợp ChatClient với fake model và memory.
10. Thêm regression tests cho concurrency, DELETE, multi-tenant và cost.

### 22.3. Chuyển built-in Memory khi version yêu cầu

Nếu dự án lên Spring AI 2.1+, lập kế hoạch riêng cho `ChatMemory` → `Session Memory`. Kiểm tra session ID, event log, active view, compaction, repository schema và migration dữ liệu. Không xem việc compile của custom Advisor là xác nhận dữ liệu cũ đã chuyển thành công.

### 22.4. Triển khai có khả năng quay lui

Dùng staging/canary, đo lỗi repository, số lần model call, token, latency, index queries và tỷ lệ sai history. Khi rollback, kiểm tra **schema dữ liệu/event** đã ghi bởi bản mới có tương thích với binary cũ không; rollback code không tự hoàn nguyên storage.

## 23. Bài tập thực hành

### Bài A — Nhận diện từng thế hệ API

Phân loại ba đoạn code:

~~~java
// A: milestone compatibility, đã deprecated
class A implements RequestResponseAdvisor {
    // adviseRequest(...) / adviseResponse(...)
}

// B: quanh call theo milestone
class B implements CallAroundAdvisor {
    // aroundCall(AdvisedRequest, CallAroundAdvisorChain)
}

// C: API GA/2.x
class C implements CallAdvisor {
    // adviseCall(ChatClientRequest, CallAdvisorChain)
}
~~~

**Tiêu chí đạt:** nêu đúng thế hệ, import và chữ ký khác nhau; giải thích vì sao A/B không nên copy sang ứng dụng Spring AI 2.1.

### Bài B — Viết lại TransparentAdvisor

Triển khai hai interface hiện hành, test bằng Mockito và StepVerifier. Trước tiên chỉ pass-through, sau đó thêm metrics không chạm raw content.

**Tiêu chí đạt:** chain chạy đúng số lần, dữ liệu/chunk giữ nguyên, lỗi/cancel không bị che.

### Bài C — Migrate callback trước/sau

Lấy ví dụ `adviseRequest/adviseResponse` cũ chỉ gắn audit tag, chuyển sang `BaseAdvisor.before/after`. Kiểm tra `Prompt` và conversation ID không bị mất.

**Tiêu chí đạt:** request context có tag mới nhưng lịch sử và system message không biến mất.

### Bài D — Tìm lỗi “quên” do dựng Prompt

Viết một Advisor cố ý dùng `new Prompt(request.prompt().getUserMessage().getText())`. Test hai lượt với marker giả rồi sửa bằng `request.prompt().augmentUserMessage(...)`.

**Tiêu chí đạt:** chứng minh đúng điểm làm mất memory; không đổ lỗi cho repository khi dữ liệu còn đủ.

### Bài E — Streaming migration

Sửa `collectList()` và `subscribe()` thủ công thành pass-through với các Reactor hooks. Kiểm tra chunk đầu đến sớm, thứ tự và tín hiệu error/cancel.

**Tiêu chí đạt:** không còn hai subscription, không có completion giả hoặc nhiều tool calls bất ngờ.

### Bài F — Chọn memory API theo phiên bản

So sánh ba dự án dùng `1.0.0-M5`, `1.1.x` và `2.1.x`. Đề xuất cách dùng `MessageChatMemoryAdvisor`, `PromptChatMemoryAdvisor`, `ChatMemory.DEFAULT_CONVERSATION_ID` và `SessionAdvisors` mà không trộn artifact hoặc chữ ký.

**Tiêu chí đạt:** tách migration interface Advisor và storage; có kiểm thử conversation ID, dữ liệu cũ và plan rollback.

### Câu hỏi tự kiểm tra

1. `RequestResponseAdvisor` nằm ở package nào của M4/M5?
2. Vì sao Javadoc M5 vẫn có `RequestResponseAdvisor` dù nó deprecated?
3. Spring AI 1.0 GA dùng interface nào cho call và stream?
4. `CallAroundAdvisorChain.nextAroundCall` đổi thành method nào?
5. `AdvisedRequest` và `AdvisedResponse` được thay bằng gì?
6. Vì sao `ChatResponse` và `ChatClientResponse` không hoán đổi được?
7. Khi nào nên dùng `BaseAdvisor` thay vì viết StreamAdvisor trực tiếp?
8. Vì sao `collectList()` làm hỏng trải nghiệm streaming?
9. Nếu tự `subscribe()` lần hai, Memory Advisor có thể gặp gì?
10. `getOrder()` thay đổi request/response order ra sao?
11. Vì sao không tự dựng Prompt chỉ từ user text sau Memory Advisor?
12. `.user().param(...)` có thay thế `MemoryAdvisor.CONVERSATION_ID` không?
13. Built-in Chat Memory API nào deprecated từ Spring AI 2.1?
14. `SessionRepository` có dùng chung storage model với ChatMemoryRepository không?
15. Vì sao BOM đồng version không làm code M5 tự biên dịch trên GA?
16. Kiểm thử Advisor mới mà không gọi LLM trả phí như thế nào?
17. Vì sao việc đặt Advisor trong tool loop có thể tăng chi phí?
18. Khi rollback, cần xem xét điều gì ngoài Java binary?

## 24. Tổng kết

Nhận diện ví dụ dùng **`RequestResponseAdvisor` và API Advisor cũ** bằng tổ hợp **import, chữ ký, DTO, chain method và phiên bản dependency**. Không chỉ nhìn ngày đăng bài hay tên `Advisor`.

- 1.0 M2: `RequestAdvisor` và `ResponseAdvisor`.
- Các milestone tiếp theo: `CallAroundAdvisor`/`StreamAroundAdvisor` và `AdvisedRequest`/`AdvisedResponse`; `RequestResponseAdvisor` còn như interface compatibility đã deprecated ở M4/M5.
- Từ **1.0.0 GA**: `CallAdvisor`, `StreamAdvisor`, `ChatClientRequest`, `ChatClientResponse`, `nextCall` và `nextStream`.
- `BaseAdvisor` phù hợp cho callback trước/sau đơn giản; streaming cần giữ semantics của `Flux`, error/cancel và subscription.
- Từ **2.1.0**, chuyển ChatMemory truyền thống sang Session Memory là **một công việc riêng**, có ảnh hưởng tới lưu trữ, lịch sử và context view.

Trong **SPRING_AI_MEMORY_ADVISORS**, migration thành công không chỉ là hết lỗi compile: phải bảo toàn **conversation ID, quyền user/tenant, dữ liệu history, thứ tự Advisor, lifecycle streaming, tính nhất quán repository, ngân sách token và an toàn logging**.

### Tài liệu tham khảo

- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`/`StreamAdvisor`, `BaseAdvisor`, thứ tự thực thi và lịch sử breaking changes.
- [Spring AI 1.0.0-M4 — RequestResponseAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/1.0.0-M4/api/org/springframework/ai/chat/client/RequestResponseAdvisor.html): interface deprecated và các callback legacy.
- [Spring AI 1.0.0-M5 — RequestResponseAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/1.0.0-M5/api/org/springframework/ai/chat/client/RequestResponseAdvisor.html): bằng chứng interface compatibility còn ở milestone.
- [Spring AI 1.0.0-M5 — CallAroundAdvisorChain](https://docs.spring.io/spring-ai/docs/1.0.0-M5/api/org/springframework/ai/chat/client/advisor/api/CallAroundAdvisorChain.html): `nextAroundCall(AdvisedRequest)`.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): API `call`/`stream`, Advisor context và prompt.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, window, conversation ID và deprecation.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view và migration.
- [Spring AI 2.1 — Session + ChatClient](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors` và Session lifecycle.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): các breaking changes cho memory và tool calling.
- [Spring AI — Custom Advisors](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): triển khai `BaseAdvisor` và streaming aggregator.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): error, cancellation và subscriber semantics.
- [Spring Framework — Ordered](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html): quy tắc `getOrder()`.



