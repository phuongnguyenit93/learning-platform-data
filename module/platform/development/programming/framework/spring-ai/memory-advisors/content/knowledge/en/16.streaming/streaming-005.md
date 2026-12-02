# Phân biệt nội dung đã gửi cho người dùng với phản hồi đã lưu

Trong một ứng dụng dùng `ChatClient.stream()`, người dùng có thể thấy trợ lý đang viết từng chữ ngay khi mô hình sinh ra. Nhưng việc giao diện đã hiện dòng **“Xin chào, tôi có thể giúp…”** không có nghĩa dòng đó đã được ghi vào `ChatMemoryRepository`, và ngược lại: có trường hợp hệ thống lưu xong phản hồi nhưng trình duyệt chỉ nhận được một phần.

Bài học thuộc chương **Streaming** của module **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là nhận diện **ranh giới giữa phản hồi được mô hình phát ra, dữ liệu đi qua stream HTTP, dữ liệu người dùng thực sự quan sát và bản ghi được Memory Advisor lưu lại**. Ta sẽ xem cách `MessageChatMemoryAdvisor` phối hợp với `ChatMemory`, `ChatMemoryRepository` và `ChatClient`; thử các tình huống hoàn tất, ngắt kết nối, lỗi giữa chừng, retry; cùng những điều cần kiểm soát khi dùng `VectorStoreChatMemoryAdvisor`, tool calling và Session Memory 2.1.

> **Phạm vi phiên bản:** Nội dung về `MessageChatMemoryAdvisor` dựa trên Spring AI 2.0/2.1. Từ **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã được đánh dấu *deprecated*, dự kiến loại bỏ trong 3.0.0; hướng mới là **Session Memory**. Khi đánh giá thời điểm lưu một phản hồi, phải kiểm chứng **đúng dependency và Advisor chain** của ứng dụng; đừng suy diễn rằng mọi phiên bản hoặc custom Advisor đều lưu đúng cùng một thời điểm.

## 1. Bốn sự kiện khác nhau trong một lời gọi streaming

Một luồng có thể trải qua các thời điểm sau:

1. **Model phát ra delta:** provider gửi một phần `AssistantMessage`, ví dụ `"Xin "`.
2. **Backend phát delta vào HTTP/SSE:** một phần nội dung đi qua `Flux` và được framework chuyển thành dữ liệu cho network.
3. **Client nhận và hiển thị:** browser/app thực sự xử lý dữ liệu tới nơi, nối thành chuỗi trên giao diện.
4. **Repository ghi phản hồi:** `MessageChatMemoryAdvisor` hoặc một thành phần khác lưu **AssistantMessage đã tổng hợp** vào `ChatMemory`.

Chúng không nhất thiết xảy ra đồng thời.

| Tín hiệu | Điều chứng minh được | Điều **chưa** chứng minh được |
| --- | --- | --- |
| Model phát `ChatResponse` chunk | Model đã tạo một phần output. | Browser đã nhận hoặc memory đã lưu. |
| `Flux.doOnNext` ở backend chạy | Publisher đã chuyển một phần tử cho subscriber tiếp theo. | Byte chắc chắn đã tới client qua mạng. |
| Server ghi một frame SSE | HTTP layer đã bắt đầu gửi frame. | Browser đã render nó hoặc người dùng đã đọc. |
| Browser xử lý sự kiện `delta` | Client đã nhận payload và có thể hiển thị. | Repository có bản assistant hoàn chỉnh; người dùng đã thực sự đọc. |
| `Flux` hoàn tất bình thường | Chuỗi publisher quan sát được đã có terminal signal `onComplete`. | Các hệ thống persistence/audit ngoài chain đã commit; UI chắc chắn nhận hết. |
| `ChatMemory.get(id)` trả assistant | Backend lưu trữ đang trả được một bản assistant. | Bản này trùng với những gì mọi thiết bị của user đã nhìn thấy. |

Đây là lý do một chatbot production nên phân biệt **generated**, **emitted**, **client-received** và **persisted** thay vì có một boolean `completed` duy nhất cho tất cả.

### Ví dụ một lượt phản hồi

```text
Thời gian        Model/Flux          Giao diện           ChatMemory
t0               Bắt đầu            Đang tải            Có thể đã lưu U1
t1               "Xin "             Hiện "Xin "         Chưa chắc có A1
t2               "chào, "           Hiện "Xin chào, "  Chưa chắc có A1
t3               "bạn!"             Hiện trọn câu      Đang tổng hợp A1
t4               onComplete         Kết thúc stream    Advisor có thể ghi A1
t5               Readback           Không đổi UI        get(id) có A1
```

Thứ tự t3–t5 là minh họa đường xử lý thông thường, **không phải cam kết thời gian cụ thể**. Scheduler của Advisor, exception của repository, buffering HTTP và việc client ngắt kết nối có thể làm kết quả khác đi.

## 2. Các lớp tham gia: ChatClient, Reactor, HTTP và memory

`ChatClient` cung cấp cả chế độ gọi một lần và streaming:

| API | Kiểu kết quả thường dùng | Khi thích hợp |
| --- | --- | --- |
| `client.prompt().call().content()` | `String` đã hoàn chỉnh. | Tác vụ cần toàn bộ lời đáp trước khi trả về. |
| `client.prompt().call().chatResponse()` | `ChatResponse` toàn bộ. | Cần metadata, usage và finish reason. |
| `client.prompt().stream().content()` | `Flux<String>` các đoạn text. | Giao diện muốn thấy nội dung tăng dần. |
| `client.prompt().stream().chatResponse()` | `Flux<ChatResponse>`. | Cần các chunk có metadata/tool information theo khả năng provider. |

`Flux` của Reactor là chuỗi bất đồng bộ có ba dạng tín hiệu: `onNext` (dữ liệu), `onComplete` (kết thúc thành công) và `onError` (kết thúc lỗi). Ngoài ra, subscriber có thể **cancel** subscription.

```mermaid
sequenceDiagram
    autonumber
    participant Browser as Trình duyệt
    participant API as WebFlux / HTTP SSE
    participant Adv as MessageChatMemoryAdvisor
    participant LLM as ChatModel
    participant Mem as ChatMemoryRepository
    Browser->>API: POST /stream (user message + conversationId)
    API->>Adv: Subscribe ChatClient.stream()
    Adv->>Mem: get(id); add(id, UserMessage)
    Adv->>LLM: Gửi prompt kèm history
    loop Mỗi chunk
        LLM-->>Adv: ChatResponse delta
        Adv-->>API: Flux onNext
        API-->>Browser: SSE delta (nếu kết nối còn)
    end
    LLM-->>Adv: onComplete
    Adv->>Adv: Tổng hợp các chunk
    Adv->>Mem: add(id, AssistantMessage tổng hợp)
    Mem-->>Adv: Ghi xong / lỗi
    Adv-->>API: Hoàn tất chuỗi
    API-->>Browser: Kết thúc HTTP (nếu còn kết nối)
```

Sơ đồ biểu diễn **luồng thành công thông thường**, đã giản lược các lớp scheduling, buffer, proxy và tool loop. Không suy rằng server nhận được `onComplete` thì browser chắc chắn đã nhận tất cả byte.

## 3. MessageChatMemoryAdvisor xử lý streaming thế nào?

Đây là điểm cốt lõi của bài. Trong mã nguồn `MessageChatMemoryAdvisor` hiện hành (nhánh 2.1), Advisor có hai giai đoạn tách biệt:

**Trước lời gọi (`before`):**

- Lấy `conversationId` từ Advisor context của request.
- `chatMemory.get(conversationId)` để đọc lịch sử.
- Ghép lịch sử với các message của prompt và xử lý `SystemMessage`.
- `chatMemory.add(conversationId, userMessage)` **trước khi** gửi request đi tiếp.

**Sau khi có phản hồi hoàn chỉnh (`after`):**

- Lấy các `AssistantMessage` từ `ChatResponse.getResults()`.
- Thêm chúng vào `ChatMemory` bằng `chatMemory.add(conversationId, assistantMessages)`.

Riêng `adviseStream(...)`, implementation đưa `Flux<ChatClientResponse>` qua `ChatClientMessageAggregator.aggregateChatClientResponse(...)` và gọi `after(...)` với **phản hồi đã tổng hợp**.

```text
before():
  history = memory.get(id)
  prompt = merge(history, currentPrompt)
  memory.add(id, currentUserMessage)

adviseStream():
  Flux<ChatClientResponse>
      -> ChatClientMessageAggregator
           -> sau quá trình tổng hợp: after(aggregatedResponse)

after():
  memory.add(id, aggregatedAssistantMessage)
```

Đoạn trên là **pseudocode giải thích ý tưởng**, không phải mã Java đầy đủ để copy biên dịch.

### Hệ quả đối với những gì được lưu

Trong một lần streaming đơn giản hoàn tất bình thường, `ChatMemory` thường chứa **một `UserMessage` và một `AssistantMessage` tổng hợp**, chứ **không** lưu riêng một row cho từng text chunk. Đó là hành vi của Advisor, không phải tính năng tự động của JDBC/MongoDB/Redis.

Ví dụ model phát:

```text
Chunk #1: "Spring "
Chunk #2: "AI "
Chunk #3: "quản lý bộ nhớ."
```

Sau khi tổng hợp thành công, nội dung text của assistant trong memory dự kiến gần với:

```text
"Spring AI quản lý bộ nhớ."
```

Tuy nhiên, **đừng khẳng định chỉ nối các chuỗi đã hiển thị là luôn tạo được đúng đối tượng AssistantMessage đã lưu**. Stream có thể chứa message parts, metadata, tool calls, finish reason và các chunk không mang text; `ChatClientMessageAggregator` tái tạo response theo hợp đồng streaming của bản Spring AI, không chỉ `StringBuilder.append`.

### Streaming chưa kết thúc thì sao?

Vì `before` có thể đã ghi `UserMessage` còn `after` phụ thuộc việc tổng hợp phản hồi, tại thời điểm giữa stream ta có thể thấy **câu hỏi đã lưu nhưng câu trả lời chưa có**. Nếu upstream lỗi hoặc bị hủy, callback tổng hợp/ghi assistant có thể không chạy, hoặc một implementation tùy chỉnh có thể có chính sách ghi phần dở dang.

Không nên tuyên bố tuyệt đối “cancel sẽ không bao giờ lưu gì”, hay “hủy stream sẽ luôn lưu phần đã nhận”. **Hành vi thực tế cần được kiểm chứng theo version, loại lỗi, thứ tự Advisor và thời điểm cancel.**

## 4. Mã Java: stream ra UI và không tự ghi memory hai lần

Ví dụ sau giả định ứng dụng đã có `ChatModel`, một `ChatMemoryRepository` phù hợp và một `ChatClient` dùng chung với memory Advisor. Để tập trung vào streaming, có thể bắt đầu với repository in-memory ở môi trường lab:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StreamingMemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient streamingChatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Mỗi request phải truyền **conversation ID đã được xác minh thuộc user đang đăng nhập**. ID không được mặc định dùng chung cho nhiều người.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
class StreamingChatService {

    private final ChatClient client;

    StreamingChatService(ChatClient streamingChatClient) {
        this.client = streamingChatClient;
    }

    Flux<String> reply(String authorizedConversationId, String question) {
        // Caller phải kiểm tra chủ sở hữu và trạng thái conversation.
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .stream()
                .content();
    }
}
```

Đây là **streaming thực sự**: subscriber nhận `Flux<String>` và có thể hiển thị từng đoạn mà không cần chờ hoàn tất. Khi dùng `MessageChatMemoryAdvisor`, **không** gọi thêm `chatMemory.add` trong `doOnNext` hoặc trong controller cho cùng lượt chat. Advisor đã chịu trách nhiệm ghi message user và assistant theo vòng đời của nó.

### Nếu muốn dùng Server-Sent Events (SSE)

`Flux<String>` có thể được đưa qua HTTP theo dạng SSE. Ví dụ service bọc dữ liệu bằng `ServerSentEvent` để đánh dấu loại sự kiện:

```java
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

public Flux<ServerSentEvent<String>> toSse(
        String authorizedConversationId, String question) {

    return reply(authorizedConversationId, question)
            .map(delta -> ServerSentEvent.<String>builder()
                    .event("delta")
                    .data(delta)
                    .build());
}
```

Đặt method này trong `StreamingChatService` hoặc một service tương tự. Khi định nghĩa endpoint WebFlux, dùng `produces = MediaType.TEXT_EVENT_STREAM_VALUE`, cung cấp authentication/authorization phía server và trả về `Flux<ServerSentEvent<String>>`.

Nếu request chat **ghi memory**, endpoint `POST` thường biểu đạt ý nghĩa tốt hơn `GET`. `EventSource` tiêu chuẩn của browser dùng `GET`; nếu phải hỗ trợ streaming `POST`, client có thể dùng `fetch` + `ReadableStream` hoặc giao thức phù hợp. Không dùng auto-reconnect của SSE theo cách tự ý tạo một lượt chat mới cho mỗi lần kết nối lại.

## 5. Một sự kiện doOnNext chưa phải thông điệp đã “giao tận tay”

Đây là khác biệt quan trọng về mặt mạng.

```java
Flux<String> stream = service.reply(authorizedId, question)
        .doOnNext(delta -> metrics.countServerEmittedChunk())
        .doOnComplete(() -> metrics.countUpstreamCompleted())
        .doOnError(error -> metrics.countUpstreamFailed())
        .doFinally(signal -> metrics.recordTermination(signal.name()));
```

`metrics` là abstraction do ứng dụng tự triển khai; ví dụ không yêu cầu log nội dung nhạy cảm. Phép đo:

- `doOnNext` chứng minh operator đã thấy chunk đi qua **trong tiến trình server**.
- `doOnComplete` ghi nhận upstream hoàn tất bình thường **tại vị trí operator**.
- `doOnError` ghi nhận lỗi upstream nếu tín hiệu lỗi đi qua.
- `doFinally` chạy với tín hiệu terminal hoặc `CANCEL`, có ích cho telemetry nhưng **không phải nơi an toàn để mặc định commit toàn bộ assistant**.

Nó **không** chứng minh browser đã hiển thị chunk. Các lớp socket, TCP buffer, proxy/gateway và việc client đóng tab nằm ngoài quan sát của `doOnNext` tại server.

### Muốn biết browser đã nhận, cần tín hiệu từ client

Một ứng dụng có thể đánh số thứ tự `seq` cho mỗi event SSE và để browser gửi `ack` sau khi xử lý:

```json
{
  "requestId": "req-101",
  "conversationId": "8f0a3b8c-73d5-43ec-900c-9cf3abfa2339",
  "lastReceivedSequence": 7
}
```

`ack` này do **ứng dụng tự thiết kế**, Spring AI không tự cung cấp. Nó là bằng chứng client **báo đã nhận** đến sequence 7, không phải bằng chứng người dùng đã đọc, và cần xác thực request/owner, idempotency và giới hạn độ dài. Một client độc hại có thể nói dối về ack; không dùng ack như cơ chế bảo mật hay nguồn sự thật duy nhất về nội dung.

Nếu chỉ cần hiển thị bình thường, có thể không cần ack từng chunk. Nhưng khi sản phẩm cần audit chính xác **phần người dùng đã thấy trước khi mất kết nối**, một giao thức delivery/ack riêng cần được thiết kế ngoài ChatMemory.

## 6. Bốn kịch bản mà UI và memory có thể lệch nhau

Xét một câu trả lời dài “`A1 = a + b + c + d`”, model truyền tuần tự từng phần.

| Kịch bản | UI có thể quan sát | Memory có thể chứa | Điểm cần kiểm chứng |
| --- | --- | --- | --- |
| **A. Hoàn tất bình thường** | Toàn bộ `abcd`. | `UserMessage` và assistant đã tổng hợp. | Đọc lại assistant sau khi stream kết thúc và persistence hoàn tất. |
| **B. Model lỗi ở giữa** | Chỉ `ab`, sau đó báo lỗi. | User đã được lưu; assistant có thể thiếu hoặc có phần dở dang tùy implementation. | Terminal `ON_ERROR`, repository readback, chính sách retry. |
| **C. Browser đóng tab** | Có thể chỉ `a` hoặc `ab`. | Có thể không có assistant nếu upstream bị hủy; **cũng có thể** có bản hoàn chỉnh nếu xử lý vẫn tiếp tục ở server. | Cancellation có thực sự lan tới model/Advisor không? |
| **D. Model hoàn tất, network gãy muộn** | UI có thể chỉ `abc`. | Assistant hoàn chỉnh có thể đã được lưu. | Phân biệt upstream completed với delivery completed. |
| **E. Backend lưu assistant lỗi** | UI có thể thấy đủ `abcd`. | Lịch sử thiếu A1, lỗi hoặc trạng thái không chắc chắn. | Ghi DB thành công? Bất kỳ exception nào sau khi đã phát chunk? |
| **F. Client retry cùng yêu cầu** | UI có thể hiển thị trùng hoặc câu trả lời mới khác. | Có nguy cơ hai lượt user/assistant. | Request ID, idempotency và thứ tự các request. |

**Không thể suy ra trạng thái persistence chỉ từ ảnh chụp màn hình chat.** Cần biết liệu request đã terminal bình thường, Advisor callback chạy, repository xác nhận commit và không có request retry/ghi cạnh tranh.

### A — Luồng hoàn tất

Trong luồng hoàn tất, `MessageChatMemoryAdvisor` thường ghi assistant tổng hợp khi kết thúc stream. Dữ liệu memory sau khi đọc lại nên chứa câu trả lời tương ứng với phần text model sinh, dù việc hiển thị có thể thay đổi Markdown rendering (ví dụ xuống dòng, code block).

### B — Lỗi giữa stream

Một model có thể phát hai chunk rồi báo `onError`. UI đã thấy đoạn ngắn; Advisor đã có thể ghi câu hỏi vào memory trước đó. Nếu phần assistant chưa được commit, request tiếp theo khi truy xuất lịch sử có thể thấy một **UserMessage không có AssistantMessage**. Ứng dụng cần quyết định chính sách: cho phép user hỏi lại, thêm thông báo hệ thống ở tầng history nghiệp vụ, hay đánh dấu lần sinh bị gián đoạn.

Không nên tự tạo một `AssistantMessage("Đã hoàn tất")` để che lỗi. Nếu cần lưu transcript dở dang, hãy dùng **kho history nghiệp vụ** với trạng thái `PARTIAL/FAILED` rõ ràng, khác với thông điệp hoàn chỉnh dùng trong prompt.

### C — Hủy kết nối và cancel

Trong WebFlux, một subscriber hủy có thể lan tín hiệu `cancel` về upstream và ngừng phát token tiếp theo. Tuy nhiên, proxy buffer, xử lý tách rời request hoặc scheduler có thể làm model vẫn chạy tiếp một thời gian. Vì thế chỉ từ việc browser đóng tab **không thể kết luận** ChatMemory có hoặc không có assistant.

### D — Network lỗi sau khi model xong

Nếu backend đã hoàn tất stream nguồn và lưu memory nhưng browser mất kết nối trước khi nhận hết, server và client có thể nhìn thấy hai bản khác nhau. Khi mở lại cuộc chat, frontend không nên dùng ngay chuỗi partial đang ở UI làm “bản chuẩn” của assistant; nên đồng bộ từ API history có trạng thái đã commit.

### E — Lỗi ghi kho memory

Với repository lưu bền, lỗi DB/network giữa quá trình commit có thể xảy ra sau khi nhiều chunk đã được phát. ChatMemory và HTTP stream **không có một giao dịch phân tán nguyên tử chung**: không thể “thu hồi” tất cả chunk đã hiển thị nếu việc lưu thất bại. Cần xử lý trạng thái không chắc chắn thay vì đánh dấu hoàn thành vì đã gửi đủ text.

## 7. Đọc lại bộ nhớ để xác minh, không suy từ chunk

Để xác minh ở môi trường thử, hãy cho stream chạy **đến kết thúc** rồi đọc lại history. Với một test/debug chạy tuần tự, có thể thu toàn bộ `Flux` thành chuỗi:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Flux;

// Chỉ dành cho lab: .block() sẽ CHỜ stream kết thúc và
// không còn cung cấp trải nghiệm token-by-token cho UI.
Flux<String> deltas = streamingChatService.reply(
        authorizedConversationId, "Giải thích ChatMemoryAdvisor.");

List<String> chunks = deltas.collectList().block();
String renderedText = chunks == null ? "" : String.join("", chunks);

// Sau khi Flux kết thúc, đọc lại repository đúng conversation.
List<Message> stored = chatMemory.get(authorizedConversationId);
String storedLastAssistantText = stored.stream()
        .filter(m -> m.getMessageType()
                == org.springframework.ai.chat.messages.MessageType.ASSISTANT)
        .reduce((left, right) -> right)
        .map(Message::getText)
        .orElse(null);

System.out.println("UI-simulated length = " + renderedText.length());
System.out.println("Stored assistant length = " +
        (storedLastAssistantText == null ? 0 : storedLastAssistantText.length()));
```

Ở đây `streamingChatService` và `chatMemory` là các bean đã cấu hình của lab; `authorizedConversationId` là ID kiểm thử riêng. So sánh **độ dài** hoặc hash trong thử nghiệm giúp giảm rủi ro lộ plaintext vào log.

**Điều kiện quan trọng:** bài thử trên chỉ tương đối có ý nghĩa khi **một request duy nhất** ghi vào conversation trong lúc test. Với hai request đồng thời, “assistant cuối cùng” trong `get(id)` có thể thuộc request khác. Với `MessageWindowChatMemory`, history còn chịu giới hạn `maxMessages`; nếu vừa ghi nhiều lượt, dữ liệu cũ có thể đã bị cắt.

### Tại sao không dùng collectList trong HTTP streaming production?

`collectList().block()` (hoặc `collectList().map(...)` rồi mới trả về HTTP) **chờ đủ tất cả chunk**. Nó phục vụ xác minh trong lab, không phải cách viết endpoint streaming: browser không được nhận các delta theo thời gian thực.

Để giữ streaming, hãy để `Flux` được trả về cho framework, và lưu các sự kiện vận hành/kiểm tra theo các điểm xử lý phù hợp.

## 8. Trạng thái riêng cho UI/history: STARTED, PARTIAL, COMPLETED

Nếu sản phẩm cần phân biệt **“nội dung đang hiện trên màn hình”** với **“phản hồi đã ghi bền vững”**, nên có **bản ghi nghiệp vụ riêng**. Đây không phải cấu trúc mà `MessageChatMemoryAdvisor` tự tạo.

Ví dụ trạng thái của một yêu cầu chat:

| Trạng thái | Ý nghĩa | Giao diện nên hiển thị |
| --- | --- | --- |
| `ACCEPTED` | Backend đã nhận yêu cầu và xác minh quyền. | Đang xử lý. |
| `STREAMING` | Có ít nhất một delta được server quan sát/phát. | Hiển thị text đến hiện tại, nhãn đang tạo. |
| `MODEL_COMPLETED` | Model stream hoàn tất bình thường. | Có thể đã có đủ text; **chưa đồng nghĩa đã commit history**. |
| `PERSISTED` | Bản assistant đã được kho lịch sử có trách nhiệm xác nhận commit. | Trạng thái hoàn thành đáng tin cậy theo chính sách lưu. |
| `FAILED` | Lỗi model, Advisor hoặc lưu; có thể đã phát text partial. | Gắn nhãn gián đoạn; không giả là câu trả lời hoàn chỉnh. |
| `CANCELLED` | Một subscriber/request bị hủy theo quan sát backend. | Cho phép thử lại, phân biệt với lỗi model. |

Có thể cần một trạng thái `DELIVERY_ACKNOWLEDGED` nếu client có giao thức xác nhận đã nhận payload. **Không tự coi `PERSISTED` là `DELIVERED`** hoặc ngược lại.

### Mô hình dữ liệu nghiệp vụ minh họa

```text
chat_turns
  request_id           UUID / idempotency key
  conversation_id      UUID
  tenant_id, owner_id  theo ACL
  status               ACCEPTED | STREAMING | ...
  started_at
  model_completed_at
  persisted_at
  last_emitted_seq
  last_client_ack_seq
  response_hash        tùy yêu cầu, không bắt buộc
  error_code           không chứa prompt/secret
```

Kho này được ứng dụng quản lý theo transaction riêng, cùng với quy tắc idempotency. `ChatMemoryRepository` không có nghĩa vụ giữ nguyên cấu trúc trên.

**Tránh ghi toàn bộ buffer vào database ở mỗi chunk** nếu không có nhu cầu rõ ràng: I/O lớn, race condition với hủy request, chi phí tăng và nguy cơ lưu nội dung chưa được kiểm tra. Có thể chọn snapshot định kỳ hoặc commit cuối, nhưng phải có thiết kế bền vững và chính sách khi thất bại.

## 9. Chọn một chính sách nhất quán khi stream bị gián đoạn

Có ba chiến lược thường gặp. Không có chiến lược duy nhất phù hợp mọi chatbot:

| Chiến lược | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Chỉ ghi câu trả lời hoàn chỉnh** | Memory advisor mặc định tổng hợp và ghi assistant khi phản hồi hoàn tất. | UI có thể hiển thị text partial nhưng memory không chứa; cần xử lý retry. |
| **Lưu partial có trạng thái** | Kho nghiệp vụ ghi chunk/snapshot với `PARTIAL`; không đưa vào prompt như assistant hoàn chỉnh nếu chưa kiểm tra. | Tăng storage/I/O, yêu cầu xử lý thứ tự và kiểm soát privacy. |
| **Tách transcript chính thức với UI stream** | UI nhận delta để xem nhanh; history chỉ đánh dấu `PERSISTED` sau commit, rồi UI có thể đồng bộ lại. | Độ phức tạp protocol cao hơn nhưng rõ ràng về nguồn sự thật. |

Một thiết kế an toàn thường **không** tự ghi partial vào `ChatMemory` khi người dùng bấm dừng, vì model ở lượt sau có thể diễn giải câu chưa xong như một ý đã được trợ lý khẳng định. Nếu sản phẩm cần “tiếp tục sinh từ nửa câu”, đó là workflow riêng, cần lưu context partial với trạng thái và chính sách dựng prompt có nhận thức.

### Nếu lưu partial, cần giữ ranh giới lượt

Giả sử history chứa `U1` rồi response A1 dang dở. Đừng chỉ giữ `A1_partial` rồi bỏ `U1`, hoặc chèn một `ToolResponseMessage` thiếu tool call tương ứng vào prompt. Cửa sổ `MessageWindowChatMemory` xử lý ranh giới khi tràn, nhưng **không tự kiểm soát** trạng thái hoàn tất của nội dung mà custom code đã lưu vào memory.

## 10. Dùng doFinally đúng nghĩa: quan sát, không commit bừa

`doFinally(signal -> ...)` sẽ chạy với `SignalType.ON_COMPLETE`, `ON_ERROR` hoặc `CANCEL`. Nó rất hữu ích để biết một subscription kết thúc ra sao:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> observed = Flux.defer(() -> {
    long startedAt = System.nanoTime();

    return streamingChatService.reply(authorizedConversationId, question)
            .doFinally(signal -> {
                long elapsedMs =
                        (System.nanoTime() - startedAt) / 1_000_000;
                metrics.recordStreamFinished(signal.name(), elapsedMs);
            });
});
```

`Flux.defer` giúp tạo biến cục bộ cho **mỗi subscription**. `metrics` là abstraction của ứng dụng, không cần ghi plaintext. Trong code production, kiểm soát số subscriber để không vô tình gọi model hai lần.

**Không gọi `chatMemory.add(id, new AssistantMessage(buffer.toString()))` vô điều kiện trong `doFinally`**. Khi `CANCEL`, buffer có thể thiếu đuôi; khi `ON_ERROR`, model đã thất bại; khi `ON_COMPLETE`, `MessageChatMemoryAdvisor` có thể đã ghi đủ, gây **trùng message**.

Với Reactor, một side effect ở `doFinally` cũng không phải điểm đồng bộ transaction/persistence đáng tin cậy cho kết quả mà subscriber ngay lập tức đọc ở một thread khác. Nếu cần xác nhận commit, phải thiết kế bước lưu riêng và kiểm tra thành công của nó.

### Hai lần subscribe có thể tạo hai model calls

Publisher thường là **cold**: tạo biến `Flux<String> answer = chatClient.prompt()...stream().content()` chưa đồng nghĩa model đã chạy. Các subscription độc lập có thể thực thi lại lời gọi và các side effect memory:

```java
Flux<String> answer = streamingChatService.reply(id, question);

// Phản ví dụ: hai subscriber độc lập có thể gọi LLM hai lần.
answer.subscribe(delta -> renderToLogOnlyInLab(delta));
answer.subscribe(delta -> recordMetricInLab(delta));
```

Để quan sát một lời gọi duy nhất, gắn telemetry vào **cùng chuỗi** rồi subscribe một lần, hoặc chia sẻ stream theo thiết kế Reactor với quy tắc backpressure/lifecycle phù hợp. `publish().refCount(...)` và `share()` có thể thay đổi hành vi khi client rời đi và khi subscriber mới đến; không dùng chúng như một “bảo đảm exactly-once” cho persistence.

## 11. Retry và idempotency: tránh lịch sử nhân đôi

Khi network lỗi sau hai chunk, client thường muốn bấm “Thử lại”. Nếu request lặp lại mà không có idempotency, hệ thống có thể:

1. Ghi `U1` cho lần thử thứ nhất.
2. Model sinh `A1_partial` và gặp lỗi; assistant có thể chưa được lưu.
3. Client gửi lại `U1`, Advisor ghi thêm `U1`.
4. Model sinh `A1_retry` và lưu nó.
5. History thành `[U1, U1, A1_retry]` hoặc biến thể khác, không giống hai lượt thông thường.

**Không cho rằng `ChatMemory` tự deduplicate theo request ID.** API `add(conversationId, message)` của Chat Memory không có khóa idempotency ở mức nghiệp vụ cho HTTP request.

Cách xử lý gợi ý:

- Server cấp hoặc chấp nhận một `requestId` có định dạng hợp lệ, gắn với **đúng owner và conversation**.
- Lưu trạng thái request trong registry có **unique constraint** theo tenant/conversation/requestId.
- Nếu retry cùng ID đang chạy, **không tự tạo model call thứ hai**. Trả trạng thái hiện hành hoặc hỗ trợ phát lại sự kiện nếu có event log riêng.
- Nếu lần đầu thất bại, quyết định cho phép **một attempt mới** với ID/generation riêng, ghi nhận quan hệ với lần lỗi và ngăn lưu trùng user/assistant.
- Không dựa vào đồng nhất chuỗi text để xác định duplicate: cùng câu hỏi có thể là hai lượt hợp lệ khác nhau.

### SSE reconnect và Last-Event-ID

`EventSource` có thể tự kết nối lại một nguồn SSE. Nếu endpoint mỗi lần được mở đều bắt đầu một `ChatClient.stream()` mới, hành vi reconnect có thể **gọi model lần nữa và ghi memory trùng**. Nếu muốn resume chính xác, cần event log có sequence theo `requestId` và hỗ trợ `Last-Event-ID`; nếu không, hãy tắt/kiểm soát reconnect hoặc hiển thị trạng thái cần tạo lượt mới.

Dữ liệu đã gửi đến client qua mạng có thể là chunk số 1–5, trong khi memory có thể đã commit toàn bộ assistant. Một endpoint replay nên lấy đúng **event history của request** hoặc bản persisted đã xác minh, **không** gọi model lại chỉ để “điền cho đủ những chữ còn thiếu”.

## 12. Streaming và ToolCallingAdvisor: cần thêm lớp phân biệt

Spring AI 2.0+ có `ToolCallingAdvisor` điều phối những vòng:

```text
UserMessage
  -> Model stream #1: assistant yêu cầu tool
  -> ToolResponseMessage: dữ liệu trả về
  -> Model stream #2: assistant trả lời cuối
```

`MessageChatMemoryAdvisor` theo order mặc định nằm **ngoài vòng tool** và thông thường lưu user + assistant cuối thay vì các message công cụ trung gian. Nếu dùng `.stream().content()`, giao diện thường chỉ nhận **text deltas**; các chunk tool/reasoning có thể không có text và không xuất hiện trong `Flux<String>`.

Một cấu hình tùy chỉnh có thể bật **streaming tool call responses** để UI nhận sự kiện tool. Khi đó cần thận trọng với cách aggregator gộp những chunk của nhiều vòng: một số trường hợp đã được báo cáo có `AssistantMessage` lưu cả **tool calls của vòng trước** và **text câu trả lời cuối**, nhưng không có `ToolResponseMessage` tương ứng. Khi replay ở lượt sau, provider có thể trả lỗi `400` vì mất cặp tool call–response.

Đây là vấn đề đã được báo cáo trong [Spring AI issue #6340 (08/06/2026)](https://github.com/spring-projects/spring-ai/issues/6340). **Không suy rằng mọi bản Spring AI đều còn lỗi này**, cũng không suy rằng mọi cấu hình có tool streaming đều gặp. Nếu ứng dụng dùng `ToolCallingAdvisor.streamToolCallResponses(true)`, phải kiểm thử bản dependency thực tế trên một lượt có công cụ rồi đọc lại memory và gọi **lượt tiếp theo**.

### Các kiểm tra cần có

| Kiểm tra | Mục tiêu |
| --- | --- |
| `.call()` không streaming + tool calling | Có lưu cặp user/final assistant đúng không? |
| `.stream().content()` + tool calling | Có mất/vỡ text hoặc lưu tool call mồ côi không? |
| `.stream().chatResponse()` + tool events | Dữ liệu event có tương thích cách UI hiển thị và cách memory tổng hợp không? |
| Đọc lại từ `ChatMemory.get(id)` | Có assistant message chứa `toolCalls` mà thiếu tool response? |
| Hỏi lượt kế tiếp cùng `conversationId` | Model/provider có chấp nhận lịch sử vừa lưu không? |

Với agent cần lưu đầy đủ từng bước tool, **Session Memory** 2.1 và event log thích hợp hơn kiểu cửa sổ message cũ. Khi tự xây stream tool UI, không dùng `content()` làm nguồn duy nhất để audit toàn bộ diễn biến công cụ.

## 13. VectorStoreChatMemoryAdvisor và lời đáp đã stream

`VectorStoreChatMemoryAdvisor` dùng `VectorStore` để lưu/truy hồi **nội dung văn bản** của các message và bổ sung ký ức tương đồng vào prompt. Vì khác `ChatMemoryRepository`, nó không có cùng cách gọi `chatMemory.get(id)` để chứng minh đã lưu.

Nếu ứng dụng vừa streaming vừa dùng semantic memory, cần phân biệt:

- `topK` quyết định số document **được yêu cầu truy hồi** cho một prompt, không phải số chunk sẽ lưu.
- Đoạn text đã stream đến UI **chưa chứng minh** embedding cho `AssistantMessage` đã được tạo và lưu thành `Document`.
- Pipeline ghi Vector Store có thể phát sinh lỗi embedding, timeout hoặc index eventual consistency sau khi UI đã thấy câu trả lời.
- Muốn xóa semantic memory phải xóa document/embedding theo quy trình backend, không chỉ gọi `ChatMemory.clear(id)`.
- Khi hỏi lại ngay sau stream, document mới có thể chưa searchable ở một số backend; cần kiểm tra trạng thái index và độ trễ nhất quán.

Với tính riêng tư, `conversationId`/tenant filter phải được kiểm tra; lưu một assistant hoàn chỉnh vào vector DB có thể chứa nội dung nhạy cảm dù UI đã cắt bớt/chưa hiển thị hết.

**Không đăng ký hai Advisor cùng mục đích ghi history trùng lặp** mà không có kế hoạch rõ về nơi nào là nguồn sự thật. Nếu dùng Session Memory và Vector Store song song, cần quy định chính sách retention/xóa ở từng kho.

## 14. Session Memory 2.1: lưu event và phát stream

Spring AI **2.1.0** bổ sung `SessionService`, `SessionRepository`, `SessionMemoryAdvisor` và `SessionTurnAdvisor`, gộp qua `SessionAdvisors`. Session là **event log append-only**; prompt lấy một *active view* qua window/compaction mà không xóa event cũ.

Cấu hình ví dụ:

```java
// ChatModel và SessionService đã được cấu hình qua bean/starter.
ChatClient sessionClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

Flux<String> chunks = sessionClient.prompt()
        .user("Giải thích streaming và memory.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .stream()
        .content();
```

`SessionAdvisors.builder(...).build()` tạo cặp Advisor cho vòng đời session. Trong streaming, việc đọc/ghi session và tổng hợp reply được phân phối qua Scheduler, nhằm không làm các thao tác blocking chạy trên thread streaming model.

**Điểm cần phân biệt:** event log ghi lại **các sự kiện mà Session Advisor quan sát và lưu**, chứ không tự ghi “mỗi frame SSE mà browser nhận”. Một stream bị cancel không đồng nghĩa event log có thể dựng lại chính xác phần UI đã render; vẫn cần telemetry hoặc delivery ack nếu sản phẩm yêu cầu.

### So sánh dữ liệu sau stream

| Tiêu chí | ChatMemory + MessageChatMemoryAdvisor | Session Memory 2.1 |
| --- | --- | --- |
| Dữ liệu lâu dài | Danh sách message trong repository, có thể bị giới hạn bởi window. | Event log session append-only, view được chọn riêng. |
| Bản assistant | Advisor gộp các chunk thành assistant khi phản hồi hoàn tất theo implementation. | Advisor lưu reply thành event sau khi xử lý/tổng hợp; phụ thuộc vòng model và message filter. |
| Tool loop | Theo mặc định chỉ ghi user và final assistant. | SessionMemoryAdvisor nằm trong tool loop và lưu cấu trúc tool calls/results. |
| Cắt ngữ cảnh | `MessageWindowChatMemory` loại message cũ khỏi cửa sổ. | Window/compaction thay view, không tự xóa log. |
| Lỗi/hủy giữa stream | Cần kiểm tra message nào đã commit. | Cần kiểm tra event nào đã append, trạng thái lượt và tool integrity. |
| UI đã nhận bao nhiêu chunk | Không có API xác nhận delivery. | Event log cũng không tự là HTTP delivery log. |

### Đọc lại session đúng cách

Sau một lượt hoàn tất và không có thao tác ghi đồng thời, dùng:

```java
var active = sessionService.getActiveMessages(authorizedSessionId);
var all = sessionService.getMessages(authorizedSessionId);
```

`active` là phần history được đưa vào prompt; `all` là các message trong event log đã lưu. Cả hai khác với số `delta` đã xuất qua `Flux<String>`. Session có thể có các event bị lọc khỏi active view hoặc các event công cụ không mang text; không nên so sánh “số event bằng số chunk”.

Một số message có thể bị `MessageFilter` loại khỏi phần lưu (ví dụ assistant rỗng), trong khi tool call/result được Session Advisor bảo toàn để tránh một nửa cặp tool. Khi có lỗi hoặc cancel, điều cần xác minh là **event log thực tế và tính hợp lệ để replay**, không chỉ text hiện tại của UI.

## 15. Không để request đồng thời làm lệch phản hồi

Ngay cả khi stream hoàn tất bình thường, hai request cùng `conversationId` có thể gây:

- **Lẫn thứ tự hiển thị:** UI ghép chunk của A và B vào chung một bubble.
- **Mất cập nhật:** `ChatMemory.add` có thể dùng read–modify–saveAll; hai request đồng thời ghi cùng ID có thể ghi đè nhau.
- **Readback sai request:** `get(id)` trả assistant cuối không phải assistant mà test đang kiểm tra.
- **Cancel nhầm:** đóng tab A hủy nhầm publisher B nếu share state không theo request.
- **Reset giữa stream:** `clear(id)` có thể xóa memory rồi response muộn ghi trở lại.

Kiến trúc tối thiểu cần có **conversationId**, **requestId/turnId**, **attemptId** và thứ tự chunk nội bộ của **mỗi request**. Các định danh này có vai trò khác nhau:

| Khóa | Phạm vi |
| --- | --- |
| `conversationId` | Toàn bộ cuộc hội thoại, dùng cho `ChatMemoryRepository`. |
| `requestId` | Một yêu cầu nghiệp vụ, dùng cho idempotency và audit. |
| `attemptId` | Một lần thử gọi model; retry có thể tạo attempt mới. |
| `sequence` | Vị trí chunk/event trong một attempt/stream. |

Đừng đưa các khóa này vào nội dung user prompt rồi mong LLM dùng chúng để đảm bảo consistency. Chúng thuộc **metadata điều khiển ở server**, được kiểm tra bằng code.

Với Session Memory 2.1, tài liệu chính thức lưu ý **mỗi session chỉ nên chạy một ChatClient call tại một thời điểm**; các lượt song song có thể làm tool events bị đan xen. Quy tắc serialize theo session/conversation vẫn cần thiết.

## 16. Kiểm thử streaming mà không cần gọi model thật

Ta có thể dùng Reactor để mô phỏng chunk và terminal signal; bài kiểm thử này làm rõ semantics của `Flux` nhưng **không chứng minh Advisor tự lưu memory như thế nào**. Để kiểm tra integration, cần chạy thêm fake `ChatModel`/test double `ChatMemoryRepository` hoặc provider thử nghiệm.

### 16.1. Stream hoàn tất

```java
import reactor.core.publisher.Flux;
import java.time.Duration;
import java.util.List;

Flux<String> fakeModel = Flux.just("Xin ", "chào", "!")
        .delayElements(Duration.ofMillis(10));

List<String> chunks = fakeModel.collectList().block();
// Dự kiến: ["Xin ", "chào", "!"]
// Các chuỗi đã xuất hiện trong Flux, không có memory repository ở đây.
```

### 16.2. Stream lỗi giữa chừng

```java
Flux<String> broken = Flux.concat(
        Flux.just("Xin ", "chào"),
        Flux.error(new IllegalStateException("Lỗi từ provider"))
);

broken
        .doOnNext(part -> System.out.println("Chunk length=" + part.length()))
        .doOnError(error -> System.out.println("FAILED"))
        .onErrorResume(error -> Flux.empty())
        .blockLast();

// UI giả lập đã thấy 2 phần, nhưng Flux gốc kết thúc bằng onError.
// onErrorResume biến lỗi thành hoàn tất cho SUBSCRIBER ngoài,
// không tự hoàn tất thành công lời đáp ở Memory Advisor bên trong.
```

Đặc biệt lưu ý vị trí `onErrorResume`. Nếu đặt recovery **trước** Advisor aggregator hoặc tạo một fallback text rồi cho Advisor xem như phản hồi thành công, nội dung fallback có thể được lưu như assistant hoàn chỉnh. Đây là lý do chính sách lỗi phải xét vị trí trong chain, không chỉ tên operator.

### 16.3. Stream bị hủy

```java
import reactor.core.publisher.SignalType;

Flux<String> longStream = Flux.just("A", "B", "C", "D")
        .delayElements(Duration.ofMillis(50))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                System.out.println("Subscriber đã cancel.");
            }
        });

longStream.take(2).collectList().block();
// Dự kiến subscriber chỉ nhận A, B và nguồn nhận CANCEL
// khi take(2) đã lấy đủ 2 phần tử.
```

Trong môi trường test Reactor, có thể dùng `StepVerifier` và `VirtualTimeScheduler` để kiểm tra chính xác hoàn tất/hủy mà không dùng `Thread.sleep`. Không cần chạy công cụ này ở bước viết bài; khi triển khai hệ thống, bổ sung dependency `reactor-test` với scope test.

## 17. Bài thực hành chính: đối chiếu UI với persistence

**Mục tiêu:** tạo chatbot streaming và ghi lại **chính xác hai kết quả tách biệt**: những delta quan sát ở subscriber và những message thực sự đọc được từ kho.

### Chuẩn bị

- Một `ChatClient` dùng `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và `ChatMemoryRepository`. Ở lab có thể dùng in-memory.
- Một fake `ChatModel` hoặc nhà cung cấp model thử nghiệm; tránh dùng dữ liệu nhạy cảm hoặc khóa production.
- `conversationId` của test riêng, `requestId` để phân biệt các lần thử.
- Một nơi lưu trạng thái thử nghiệm (biến cục bộ hoặc bảng test) không chứa nội dung cá nhân thật.

### Phép thử A — Hoàn tất bình thường

1. Dùng `.stream().content()`, thu chunk vào một buffer **chỉ trong lab** và để publisher hoàn tất.
2. Đọc `chatMemory.get(id)` sau khi hoàn tất; tìm assistant message mới.
3. Đối chiếu vai trò USER/ASSISTANT, chuỗi text, số message và thứ tự.
4. Kiểm tra `String.join("", chunks)` với `AssistantMessage.getText()`. Nếu khác, xem provider có gửi content phi văn bản/tool/reasoning không.
5. Dùng conversation mới để tránh bị ảnh hưởng bởi window cũ.

### Phép thử B — Provider lỗi sau hai chunk

1. Fake model gửi hai chunk rồi `Flux.error(...)`.
2. Ghi trạng thái `FAILED`; UI vẫn có thể hiện hai chunk.
3. Đọc repository, ghi nhận `UserMessage` và `AssistantMessage` thực sự có hay không.
4. Thử hỏi lại cùng ID và kiểm tra prompt có chứa phần dở dang không.
5. **Không khẳng định thất bại đồng nghĩa không có bất kỳ dữ liệu nào đã được lưu.**

### Phép thử C — Cancel giữa chừng

1. Hủy subscription sau hai chunk bằng `take(2)` hoặc cách kiểm soát cancel khác.
2. Ghi `SignalType.CANCEL` ở upstream nếu tín hiệu đến đó.
3. Đọc history rồi so với buffer UI.
4. Lặp thử với HTTP thật: ngắt browser, tắt proxy/buffering nếu có yêu cầu thấp latency, kiểm tra hành vi cancellation thực tế.
5. Kết luận dựa vào quan sát từng version, không suy từ bài thử `Flux.just`.

### Phép thử D — Lỗi lưu memory

1. Dùng test double repository có thể chủ động làm `saveAll` thất bại khi ghi assistant.
2. Xác nhận UI có thể đã thấy text, nhưng trạng thái persistence thất bại.
3. Kiểm tra server trả lỗi/telemetry phù hợp, không báo `PERSISTED`.
4. Thiết kế chính sách retry có `requestId` để tránh ghi lại cùng user nhiều lần.

### Phép thử E — Tool calling

1. Tạo một tool giả được phép và một câu hỏi buộc gọi tool.
2. So sánh `.call()` với `.stream().content()`, đặc biệt khi chọn streaming tool events.
3. Đọc assistant message đã lưu: không còn `toolCalls` mồ côi nếu không có tool responses.
4. Gửi lượt thứ hai cùng ID, xác minh provider chấp nhận lịch sử.
5. Nếu cần lưu tool events đầy đủ, thử `SessionAdvisors` 2.1 và xem event log.

### Ma trận báo cáo

| Ca | Chunk UI quan sát | Kết thúc upstream | USER đã lưu? | ASSISTANT đã lưu? | Status nghiệp vụ |
| --- | --- | --- | --- | --- | --- |
| A: hoàn tất | Toàn bộ | `ON_COMPLETE` | Kiểm tra | Kiểm tra | `PERSISTED` nếu commit xác nhận |
| B: lỗi | Partial | `ON_ERROR` | Kiểm tra | Kiểm tra | `FAILED` |
| C: cancel | Partial | `CANCEL` nếu propagate | Kiểm tra | Kiểm tra | `CANCELLED` |
| D: DB fail | Có thể toàn bộ | Có thể hoàn tất model nhưng lỗi sau | Kiểm tra | Lỗi/không chắc chắn | `FAILED` hoặc `UNKNOWN` |
| E: tool | Text và/hoặc tool events | Phụ thuộc loop | Kiểm tra | Kiểm tra cấu trúc | Theo kết quả và commit |

Bài lab đạt khi bạn có thể giải thích **vì sao một ô “UI đã thấy” không suy ra ô “ASSISTANT đã lưu”**, và ngược lại; kết quả phải có evidence từ cả subscription và repository, không chỉ từ giao diện.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Người dùng nhìn thấy nửa câu, tải lại không thấy gì | Stream bị hủy/lỗi trước khi assistant được tổng hợp và lưu. | Hiển thị trạng thái partial, cho retry có idempotency; xác minh repository. |
| Người dùng chỉ thấy nửa câu nhưng khi mở lại có cả câu | Model/Advisor đã lưu xong trong khi mạng tới browser đứt muộn. | Đồng bộ giao diện từ bản persisted sau reconnect. |
| Assistant hiện hai lần trong memory | Gọi `chatMemory.add` thủ công trong `doFinally/doOnComplete` ngoài Advisor. | Chọn **một** owner của thao tác ghi; bỏ duplicate write. |
| Câu hỏi bị lưu nhưng không có assistant | Advisor ghi user trước, stream lỗi/hủy. | Theo dõi trạng thái request, không coi mọi U cần có A hoàn chỉnh ngay. |
| `doOnNext` báo nhiều token nhưng browser không thấy | Server operator thấy chunk, socket/proxy/client chưa nhận. | Đo client ack/telemetry, kiểm tra HTTP buffers. |
| Một request gọi model hai lần | Hai lần `subscribe` hoặc SSE reconnect tự khởi động lại. | Một subscription cho một attempt; requestId và replay event log. |
| `onErrorResume` làm lưu fallback như câu trả lời thành công | Recovery được đặt trước điểm tổng hợp/lưu. | Rà soát vị trí operator và quy tắc đánh dấu lỗi. |
| Tool-calling streaming tạo lịch sử lỗi 400 | Assistant chứa tool call thiếu tool response; có thể do aggregator multi-round. | Kiểm tra order/tool streaming, phiên bản, issue #6340, cân nhắc Session Memory. |
| Memory có đủ assistant nhưng RAG Vector Store không tìm thấy | Ghi/embedding/index vector async hoặc backend không nhận dữ liệu. | Kiểm tra commit và trạng thái index riêng. |
| Stream chạy tốt nhưng log đầy plaintext | Bật logger trực tiếp trên chunk, prompt hoặc memory. | Ghi metric/tình trạng đã loại thông tin nhạy cảm. |
| Lượt của hai tab bị xen kẽ | Request đồng thời dùng cùng ID, UI không tách requestId. | Serialize theo conversation; phân biệt seq/attempt ở UI. |
| `clear(id)` xong nhưng câu trả lời cũ xuất hiện lại | Stream đang chạy ghi muộn sau reset. | Đóng ID/generation cũ, điều phối in-flight writes. |
| `SessionService.getMessages` có nhiều event hơn chunk | Event log lưu typed messages/tool events, không phải SSE deltas. | So đúng đơn vị: event/message/stream chunk. |

## 19. Quyền riêng tư, chi phí và tính nhất quán

**Quyền riêng tư:** `conversationId` phải được server xác minh thuộc user/tenant hiện tại **trước khi subscribe** stream, vì Advisor có thể đọc history và lưu user message khi subscription bắt đầu. Không đưa transcript, khóa mô hình, token xác thực hay tool result nhạy cảm vào log chunk. Nếu UI cần resume, event log cũng phải chịu ACL, retention và cơ chế xóa.

**Chi phí:** hủy browser stream không bảo đảm provider dừng ngay việc sinh token hoặc không tính phí những phần đã xử lý. Streaming giúp giảm thời gian chờ hiển thị đầu tiên (*time to first token*), **không** tự giảm số token tính phí. Quản lý output limit, context budget, timeout, rate limit, tool-loop iterations và chi phí embedding khi có `VectorStoreChatMemoryAdvisor`.

**Tính nhất quán:** không có một transaction nguyên tử bao trùm model provider, WebFlux HTTP connection, browser render và database. Đặt rõ **nguồn sự thật**: nội dung memory dùng để dựng prompt, transcript nghiệp vụ dùng để hiển thị, event log/ack dùng để kiểm toán delivery (nếu cần). Mỗi hệ thống có cơ chế commit và lỗi riêng.

**Dữ liệu dở dang:** không đưa partial content trở lại prompt với quyền như một assistant hoàn chỉnh nếu chưa có quy tắc kiểm soát. Với câu trả lời chứa code, một dấu ngoặc hoặc điều kiện an toàn chưa kịp stream có thể khiến phần hiển thị bị hiểu nhầm là đáp án cuối; UI nên gắn nhãn “đang tạo” hoặc “bị gián đoạn”.

**Thử nghiệm có kiểm soát:** việc đọc `ChatMemory.get(id)` trong lúc stream đang chạy hoặc khi có request đồng thời có thể thấy dữ liệu trung gian. Luôn tách trạng thái theo request/attempt và chỉ đánh dấu `PERSISTED` khi kho có trách nhiệm lưu xác nhận thành công.

## 20. Câu hỏi tự kiểm tra

1. Tại sao `Flux.doOnNext` không chứng minh browser đã nhận một chunk?
2. `MessageChatMemoryAdvisor` ghi `UserMessage` trước hay sau khi model sinh assistant?
3. Vì sao Advisor không mặc định ghi một assistant message cho **mỗi** chunk?
4. Sau hai chunk thì `onError`: vì sao lịch sử có thể đã có USER mà chưa có ASSISTANT?
5. Browser đóng tab có bảo đảm `ChatMemory` không ghi assistant không? Vì sao?
6. Nếu model đã hoàn tất nhưng mạng đứt trước chunk cuối, có thể có trạng thái UI/memory nào?
7. Vì sao không nên dùng `doFinally` để `chatMemory.add` một assistant vô điều kiện?
8. Hai lần `subscribe` trên một cold `Flux` có thể gây điều gì?
9. `requestId`, `attemptId` và `conversationId` giải quyết những vấn đề khác nhau thế nào?
10. Nếu muốn resume SSE sau mất kết nối mà **không gọi model lại**, cần lưu những gì?
11. Khi dùng `ToolCallingAdvisor.streamToolCallResponses(true)`, cần kiểm tra điều gì ở assistant memory để tránh lỗi tool-call history?
12. `VectorStoreChatMemoryAdvisor` có bảo đảm document assistant đã searchable ngay khi UI thấy text không?
13. Từ Spring AI 2.1, `SessionMemoryAdvisor` và `SessionTurnAdvisor` có nhiệm vụ gì khác nhau?
14. Vì sao event log Session Memory không phải log “những byte browser đã nhận”?
15. Nếu một người dùng yêu cầu xóa hội thoại khi stream đang chạy, cần xử lý in-flight writes và các kho dữ liệu ra sao?

## Tài liệu tham khảo và lưu ý phiên bản

- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.stream().content()`, `.stream().chatResponse()` và `.call()`.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `ChatMemoryRepository` và bắt buộc `conversationId`.
- [Spring AI — MessageChatMemoryAdvisor.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): `before` thêm user, `after` thêm assistant và `adviseStream` dùng `ChatClientMessageAggregator`; xem đúng Git tag của dependency nếu cần điều tra regression.
- [Spring AI 2.1 — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `StreamAdvisor`, `ChatClientMessageAggregator` và quan sát phản hồi hoàn chỉnh.
- [Spring AI — MessageAggregator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/model/MessageAggregator.html): tổng hợp các streaming `ChatResponse` thành assistant message.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí Memory Advisor với ToolCallingAdvisor và cơ chế lưu các vòng tool.
- [Spring AI GitHub Issue #6340](https://github.com/spring-projects/spring-ai/issues/6340): báo cáo trường hợp gộp sai tool calls khi dùng streaming tool events, cần kiểm tra bản sửa/bản triển khai thực tế.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): vòng đời event, streaming scheduler, `MessageFilter` và tool integrity.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view và compaction.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Flux`, cancel, terminal signals và cách quan sát/reactive operators.

