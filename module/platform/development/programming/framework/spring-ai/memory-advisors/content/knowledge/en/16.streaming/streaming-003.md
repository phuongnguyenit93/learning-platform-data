# Tổng hợp phản hồi từng phần trước khi lưu câu trả lời

Một chatbot có giao diện streaming thường hiển thị câu trả lời ngay khi mô hình sinh ra từng phần. Người dùng nhìn thấy “Để cấu hình ChatMemory…” trước khi trợ lý hoàn thành toàn bộ hướng dẫn. Tuy nhiên, **các đoạn được phát trong luồng (chunk hoặc delta) không phải những câu trả lời hoàn chỉnh độc lập**. Nếu ứng dụng lưu từng đoạn thành một AssistantMessage, lịch sử có thể chứa hàng chục thông điệp dở dang, mất mạch hội thoại và làm sai ngữ cảnh của lượt sau.

Bài học thuộc chương **Streaming** của **SPRING_AI_MEMORY_ADVISORS**. Chúng ta sẽ học cách **tổng hợp các phần phản hồi theo đúng thứ tự rồi mới lưu câu trả lời**, phân biệt đường xử lý của ChatClient, Memory Advisor, ChatMemory và ChatMemoryRepository, cùng chính sách dành cho **complete, error, cancel**. Bài còn xem xét việc phối hợp MessageWindowChatMemory với Vector Store, quyền riêng tư, ngân sách token, tình huống nhiều request chạy đồng thời và cách kiểm thử các luồng mà không cần gọi LLM thật.

## 1. Streaming khác với nhận một câu trả lời hoàn chỉnh như thế nào?

Với lời gọi đồng bộ, code có thể nhận toàn bộ nội dung sau khi ChatModel xử lý:

~~~java
String answer = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .call()
        .content();
~~~

Ở thời điểm lời gọi thành công, biến answer chứa văn bản hoàn chỉnh mà API trả về. Với streaming, ChatClient có thể cung cấp **Flux<String>** gồm nhiều đoạn văn bản:

~~~java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
        .user("Giải thích MessageWindowChatMemory.")
        .stream()
        .content();
~~~

Giả sử luồng phát:

~~~text
Chunk 1: "MessageWindow"
Chunk 2: "ChatMemory là "
Chunk 3: "một cách quản lý "
Chunk 4: "các thông điệp gần nhất."
~~~

Sau khi nối đúng thứ tự, ta có:

~~~text
MessageWindowChatMemory là một cách quản lý các thông điệp gần nhất.
~~~

Một **chunk** không nhất thiết đúng một token, từ hoặc câu. Ranh giới mỗi đoạn phụ thuộc vào luồng nhà cung cấp, adapter, buffer và các operator đang dùng. Vì vậy:

- **Chunk/delta** là đơn vị truyền dữ liệu trong luồng.
- **AssistantMessage** là thông điệp hội thoại logic; một phản hồi có thể chứa rất nhiều chunk.
- **ChatMemory** quản lý lịch sử theo conversation ID.
- **ChatMemoryRepository** là tầng lưu trữ của ChatMemory, có thể trong RAM hoặc JDBC.
- **Memory Advisor** có thể tự chịu trách nhiệm nạp và ghi bộ nhớ trong vòng đời ChatClient.

Tính năng streaming giúp giảm thời gian người dùng phải đợi **đoạn trả lời đầu tiên**, không tự bảo đảm bộ nhớ được commit đúng lúc hoặc dữ liệu đã được lưu bền vững.

## 2. Sai lầm: gọi ChatMemory.add trên mỗi phần nội dung

Giả sử mô hình trả lời câu hỏi về repository bằng ba đoạn:

~~~text
Delta 1: "Bạn nên dùng "
Delta 2: "JDBC ChatMemoryRepository "
Delta 3: "nếu cần lưu qua restart."
~~~

Nếu mỗi lần nhận đoạn lại ghi một AssistantMessage, bộ nhớ có thể thành:

~~~text
UserMessage("Tôi nên dùng repository nào?")
AssistantMessage("Bạn nên dùng ")
AssistantMessage("JDBC ChatMemoryRepository ")
AssistantMessage("nếu cần lưu qua restart.")
~~~

Những thông điệp này không còn phản ánh một lượt hỏi đáp thông thường. Khi Advisor lấy lịch sử cho lượt tiếp, mô hình có thể thấy ba AssistantMessage tách rời, mất mạch câu trả lời, hoặc lẫn với các request khác.

Thông thường, với phản hồi văn bản thành công, ta muốn:

~~~text
UserMessage("Tôi nên dùng repository nào?")
AssistantMessage(
  "Bạn nên dùng JDBC ChatMemoryRepository nếu cần lưu qua restart."
)
~~~

Bảng so sánh:

| Cách lưu | Hệ quả |
| --- | --- |
| Lưu mỗi chunk thành AssistantMessage | Lịch sử phân mảnh, sai cấu trúc lượt, tăng số Message |
| Ghép chunk nhưng lưu giữa chừng | Có nguy cơ lưu câu trả lời thiếu phần cuối |
| Ghép đủ rồi lưu sau khi stream complete | Phù hợp cho phản hồi văn bản hoàn chỉnh |
| Để Memory Advisor ghi và service cũng tự ghi | Có thể tạo hai bản lưu cho cùng lượt |
| Lưu bản nháp có trạng thái PARTIAL riêng | Hữu ích nếu sản phẩm cần resume/kiểm toán, nhưng không nên giả làm Message hoàn chỉnh |

**Mục tiêu không phải giảm mọi phản hồi xuống một chuỗi văn bản.** Với tool call hoặc dữ liệu đa phương thức, một lượt có thể có nhiều Message với cấu trúc cần giữ. Bài này tập trung trước vào **AssistantMessage thuần văn bản** để làm rõ quy tắc tổng hợp.

## 3. Tín hiệu complete, error và cancel có ý nghĩa khác nhau

Một luồng Reactor có thể phát nhiều onNext rồi kết thúc theo một trong các cách:

| Tín hiệu/sự kiện | Ý nghĩa | Hướng xử lý bộ nhớ |
| --- | --- | --- |
| onNext(delta) | Có thêm một phần nội dung | Phát ra UI và cộng vào bộ đệm, không commit ngay |
| onComplete | Upstream kết thúc bình thường | Có thể coi phản hồi hoàn chỉnh nếu hợp lệ, sau đó lưu |
| onError(error) | Stream thất bại | Không coi phần đã phát là câu trả lời hoàn chỉnh |
| cancel | Subscriber dừng theo dõi luồng | Chính sách riêng; không mặc định đã hoàn thành |
| resubscribe/retry | Có thể tạo lại một lượt xử lý | Cần chống tạo dữ liệu trùng nếu nghiệp vụ yêu cầu |

Một đường thành công của **service tự quản lý việc ghi**:

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant UI as Giao diện
    participant S as Streaming service
    participant L as ChatModel
    participant M as ChatMemory

    User->>UI: Gửi câu hỏi
    UI->>S: Subscribe luồng
    S->>L: Prompt có ngữ cảnh
    L-->>S: Delta 1
    S-->>UI: Hiển thị Delta 1
    L-->>S: Delta 2
    S-->>UI: Hiển thị Delta 2
    L-->>S: Delta N
    S-->>UI: Hiển thị Delta N
    L-->>S: onComplete
    S->>S: Nối Delta 1...N
    S->>M: Ghi phản hồi hoàn chỉnh
    M-->>S: Commit thành công
    S-->>UI: Báo trạng thái saved
~~~

Nếu upstream lỗi hoặc bị hủy sau khi phát vài phần, chuỗi trên **không đi đến bước commit thành công** theo chính sách mặc định của ví dụ. Dữ liệu mà UI đã hiển thị có thể chỉ là một bản nháp chưa hoàn tất.

~~~mermaid
flowchart TD
    START["Subscribe"] --> PART["Nhận và phát các delta"]
    PART --> END{"Tín hiệu kết thúc?"}
    END -- "complete" --> VALID["Kiểm tra phản hồi hợp lệ"]
    VALID --> SAVE["Lưu AssistantMessage một lần"]
    SAVE --> ACK["Báo đã lưu"]
    END -- "error" --> FAIL["Đánh dấu lỗi, không lưu partial như hoàn chỉnh"]
    END -- "cancel" --> STOP["Đánh dấu đã dừng; áp dụng chính sách bản nháp"]
~~~

**Lưu ý:** người dùng thấy một đoạn văn trông đã đủ dấu chấm **không chứng minh** onComplete đã xảy ra hay database đã lưu thành công.

## 4. Chọn một bên chịu trách nhiệm ghi bộ nhớ

Trong ứng dụng Spring AI có hai chiến lược điển hình:

| Chiến lược | Ai lấy lịch sử? | Ai tổng hợp và ghi? | Khi phù hợp |
| --- | --- | --- | --- |
| **A. Dùng Memory Advisor** | Advisor tương tác với ChatMemory | Advisor theo hợp đồng streaming của phiên bản đang dùng | Muốn ChatClient quản lý bộ nhớ theo cơ chế framework |
| **B. Tự quản lý trong service** | Service gọi ChatMemory.get | Service tích lũy delta và gọi ChatMemory.add | Cần quyết định rõ commit, trạng thái UI hoặc logic nghiệp vụ đặc thù |

**Không nên kết hợp A và B để lưu cùng một lượt** khi chưa có thiết kế chống ghi trùng. Nếu Advisor đã ghi UserMessage và AssistantMessage, việc service lại gọi ChatMemory.add có thể làm lịch sử chứa bản sao hoặc các Message xen kẽ.

Một ứng dụng có thêm Vector Store cần quyết định **bên nào ghi ChatMemory** và **bên nào lưu các dữ kiện ngữ nghĩa được phép giữ lâu dài**; hai kho không mặc định thay thế nhau.

## 5. Phương án A: sử dụng MessageChatMemoryAdvisor với ChatClient

Với phong cách API phổ biến của Spring AI 1.x, cấu hình ChatClient có thể như sau:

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
public class StreamingMemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Repository in-memory phù hợp cho ví dụ. Muốn dữ liệu bền vững sau restart hoặc dùng giữa nhiều instance, có thể sử dụng repository JDBC phù hợp và kiểm tra các điều kiện transaction/thứ tự.

Mỗi lần gọi cần truyền conversation ID đã kiểm tra quyền:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

String conversationId = "tenant-a:thread-42";

Flux<String> stream = chatClient.prompt()
        .user("Hãy giải thích ChatMemory bằng ví dụ Java.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .stream()
        .content();
~~~

Khi dùng Memory Advisor, **không tự lưu thêm một lần sau mỗi chunk hoặc khi stream kết thúc**, trừ khi ứng dụng đã chủ động thiết kế lại trách nhiệm ghi. Phải kiểm tra hành vi ở **phiên bản Spring AI của dự án**, bởi khả năng stream, loại Message và thời điểm cập nhật bộ nhớ có thể khác giữa các Advisor hoặc phiên bản.

### Những hành vi cần xác minh thay vì giả định

1. Memory Advisor có hỗ trợ đường stream được gọi hay không.
2. UserMessage được ghi khi bắt đầu hay sau khi lời gọi hoàn tất.
3. AssistantMessage được ghi hoàn chỉnh hay có tình huống lưu dở dang.
4. Khi cancel, timeout hoặc onError, ChatMemory còn Message nào.
5. Có ghi trùng nếu client retry hoặc ứng dụng gọi lại cùng request.
6. Với tool call, những Message nào được giữ và role có đúng không.

Muốn trả lời các câu hỏi này, dùng **ChatModel stub + ChatMemory có thể kiểm tra**, không chỉ dựa vào nội dung mô hình sinh ra.

### Quan sát kích thước phản hồi mà không tự ghi lại

Một service có thể quan sát các chunk để đo metric:

~~~java
import reactor.core.publisher.Flux;

public Flux<String> streamWithAdvisor(
        String authorizedConversationId, String question) {

    return Flux.defer(() -> {
        StringBuilder observed = new StringBuilder();

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .stream()
                .content()
                .doOnNext(observed::append)
                .doOnComplete(() ->
                        recordCompletedLength(observed.length()))
                .doOnError(error ->
                        recordErrorType(error.getClass().getSimpleName()))
                .doOnCancel(() -> recordCancelled());
    });
}
~~~

Các hàm recordCompletedLength, recordErrorType và recordCancelled là **chức năng metric tùy chỉnh**, không phải API Spring AI. Không nên ghi nội dung thực vào log. Dùng Flux.defer tạo một buffer quan sát riêng theo subscription, nhưng **không biến một Flux được subscribe nhiều lần thành một tác vụ duy nhất**.

## 6. Phương án B: tổng hợp stream và tự lưu câu trả lời hoàn chỉnh

Khi cần tự kiểm soát thời điểm commit, service phải thực hiện đầy đủ việc đọc lịch sử, ghép Prompt, phát delta, tích lũy nội dung và ghi Message. **ChatClient trong ví dụ này không gắn Advisor ghi cùng Message vào ChatMemory**.

Một thiết kế đơn giản:

1. Đọc ChatMemory.get(conversationId) sau khi xác minh quyền.
2. Gửi các Message lịch sử và UserMessage mới tới ChatModel qua ChatClient.
3. Trả các delta ngay cho client, đồng thời nối chúng theo đúng thứ tự.
4. Khi luồng văn bản complete thành công, kiểm tra nội dung không rỗng hoặc quá dài.
5. Gọi ChatMemory.add một lần với UserMessage và AssistantMessage hoàn chỉnh.
6. Nếu lỗi/hủy, không commit AssistantMessage như phản hồi thành công.

### Ví dụ Java: lưu sau completion nhưng vẫn phát delta ngay

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class ManualStreamingMemoryService {

    private static final int MAX_ANSWER_CHARS = 100_000;

    private final ChatClient chatClientWithoutMemoryAdvisor;
    private final ChatMemory memory;

    public ManualStreamingMemoryService(
            ChatClient chatClientWithoutMemoryAdvisor,
            ChatMemory memory) {
        this.chatClientWithoutMemoryAdvisor =
                chatClientWithoutMemoryAdvisor;
        this.memory = memory;
    }

    public Flux<String> streamAnswer(
            String authorizedConversationId, String question) {

        return Mono.fromCallable(
                    () -> memory.get(authorizedConversationId))
                .subscribeOn(Schedulers.boundedElastic())
                .flatMapMany(history -> Flux.defer(() -> {
                    StringBuilder completed = new StringBuilder();

                    Flux<String> body = chatClientWithoutMemoryAdvisor
                            .prompt()
                            .messages(history)
                            .user(question)
                            .stream()
                            .content()
                            .doOnNext(delta -> {
                                if (completed.length() + delta.length()
                                        > MAX_ANSWER_CHARS) {
                                    throw new IllegalStateException(
                                            "Phản hồi vượt giới hạn");
                                }
                                completed.append(delta);
                            });

                    Mono<Void> persist = Mono.fromRunnable(() -> {
                                if (completed.length() == 0) {
                                    throw new IllegalStateException(
                                            "Phản hồi rỗng");
                                }
                                memory.add(authorizedConversationId,
                                        List.of(
                                                new UserMessage(question),
                                                new AssistantMessage(
                                                        completed.toString())
                                        ));
                            })
                            .subscribeOn(Schedulers.boundedElastic())
                            .then();

                    // Chỉ bắt đầu persist sau khi body complete.
                    // Không phát thêm "chunk giả" cho bước ghi.
                    return body.concatWith(
                            persist.thenMany(Flux.<String>empty()));
                }));
    }
}
~~~

**Những điểm quan trọng của code:**

- **Mono.fromCallable và boundedElastic** hỗ trợ chuyển việc đọc ChatMemory đồng bộ/JDBC ra khỏi luồng event-loop nếu cần.
- **messages(history)** giữ các Message đã được đọc, còn **user(question)** thêm câu hỏi mới.
- **Flux.defer** tạo StringBuilder riêng cho lần subscribe. Đừng dùng một buffer dùng chung trên singleton service.
- **doOnNext** vừa bảo toàn từng delta cho giao diện, vừa nối vào buffer theo thứ tự tín hiệu.
- **concatWith** chỉ chạy persist **khi body complete bình thường**. Lỗi hoặc cancel trước đó không dẫn đến bước lưu trong pipeline này.
- **boundedElastic** cho persist giảm nguy cơ chặn event-loop khi repository là JDBC đồng bộ.
- **memory.add** chỉ chạy một lần sau completion trong **một subscription thành công**, chưa mang bảo đảm exactly-once cho toàn hệ thống.

Đây là **mẫu cho text streaming**. Chữ ký phương thức có thể cần điều chỉnh theo API của phiên bản Spring AI được khóa trong dự án. Nếu phản hồi chứa tool call hoặc media, chỉ ghép các đoạn text là chưa đủ để bảo toàn toàn bộ cấu trúc Message.

### Nếu bước ghi thất bại sau khi UI đã thấy đủ chữ?

Người dùng có thể nhận toàn bộ delta, nhưng Mono persist bị lỗi JDBC. Flux sẽ kết thúc bằng **onError**, không phải onComplete. Giao diện phải phân biệt **“đã hiển thị đầy đủ”** và **“đã lưu thành công”**, không tự thông báo saved=true chỉ vì không còn thấy mô hình phát chữ.

Nếu ChatMemory.add ở repository không bảo đảm transaction cho toàn bộ danh sách Message, vẫn có nguy cơ trạng thái lưu một phần. Với yêu cầu bền vững cao, cần cơ chế transaction hoặc kho trạng thái lượt riêng.

## 7. Tại sao collectList rồi mới phát không còn streaming thực sự?

Một cách đơn giản để ghép các delta là:

~~~java
Mono<String> completedText = deltas
        .collectList()
        .map(parts -> String.join("", parts));
~~~

Cách này thích hợp khi chỉ muốn **nội dung hoàn chỉnh**, nhưng nếu code đợi completedText rồi mới gửi kết quả tới UI, lợi ích phát từng phần theo thời gian không còn.

Với streaming thật, hai thao tác diễn ra song song theo dòng tín hiệu:

~~~text
Model gửi delta -> UI hiển thị ngay
                -> buffer của request append

Model onComplete -> kiểm tra buffer
                 -> commit bộ nhớ
                 -> xác nhận completion
~~~

Buffer vẫn tiêu thụ bộ nhớ của ứng dụng. Đặt **giới hạn ký tự/token**, giới hạn độ dài output từ model, tránh log nội dung thô và xác định phải làm gì khi vượt ngưỡng sau một số delta đã gửi.

**Số ký tự không phải số token**. Một câu trả lời được lưu thành một AssistantMessage vẫn có thể rất dài và tốn nhiều token khi được đưa lại vào Prompt ở những lượt sau.

## 8. Commit sau completion chưa phải exactly-once

Trong hệ thống production, **một lượt người dùng gửi** không đồng nghĩa với **chỉ một lần subscribe** hay **chỉ một lần ChatMemory.add**. Có thể xảy ra retry, reconnect, timeout hoặc lỗi mạng sau khi database đã commit.

Ví dụ:

~~~text
T0: Client gửi requestId = R-123.
T1: Backend phát hết các chunk.
T2: ChatMemoryRepository commit thành công.
T3: Kết nối mạng đứt trước khi client nhận xác nhận.
T4: Client gửi lại R-123.
T5: Backend gọi ChatModel lần nữa và lưu lần nữa nếu không chống trùng.
~~~

Pipeline dùng concatWith đảm bảo **thứ tự giữa body và persist trong một lần subscribe thành công**. Nó không tự giải quyết trường hợp T4–T5.

Để chống ghi trùng theo nghiệp vụ, có thể dùng:

- **requestId/turnId ổn định** do client hoặc server cấp và được kiểm tra phạm vi hội thoại.
- Kho trạng thái request có ràng buộc **UNIQUE(conversationId, requestId)**.
- Cơ chế đọc lại phản hồi đã hoàn tất khi cùng requestId được gửi lại, thay vì gọi model tiếp.
- Transaction/outbox khi cần phối hợp nhiều bước lưu; bản ghi trạng thái **GENERATING, COMPLETED, FAILED, CANCELLED** do ứng dụng quản lý.
- Điều kiện phiên bản/epoch nếu người dùng đã xóa hoặc làm mới hội thoại.

ChatMemory.add(List<Message>) **không tự bảo đảm exactly-once** trong mọi repository. Hệ thống cần phân biệt rõ **số lượt user** với **số lần gọi model** và **số lần ghi database**.

### Ranh giới nguy hiểm giữa onComplete và persist

Ngay cả khi model đã phát onComplete, kết nối có thể bị hủy trước hoặc trong bước persist. Việc hủy từ subscriber **không nhất thiết hoàn tác** một lệnh INSERT đã được gửi đến database; ngược lại, nó cũng có thể ngăn bước persist kịp bắt đầu.

Vì thế không nên dựa duy nhất vào callback Reactor để cam kết mạnh như “đã hoàn tất là chắc chắn đã lưu” hoặc “hủy là chắc chắn không có dữ liệu”. Muốn bảo đảm nghiêm ngặt, cần trạng thái bền vững, cơ chế idempotent và xử lý transaction/ack tương ứng.

## 9. Biểu diễn trạng thái lưu trong giao diện streaming

Một giao diện chỉ có biểu tượng “đang gõ” có thể che giấu những trường hợp quan trọng:

| Trạng thái sản phẩm | Người dùng đã nhìn thấy gì? | Cách xử lý hợp lý |
| --- | --- | --- |
| **GENERATING** | Một số delta | Hiển thị đang tạo, chưa đánh dấu lưu |
| **COMPLETED_AND_SAVED** | Đã nhận toàn bộ nội dung; commit thành công | Có thể tiếp tục hội thoại theo lịch sử đã lưu |
| **COMPLETED_NOT_SAVED** | Nội dung đã được phát nhưng commit lỗi | Thông báo chưa lưu, có đường thử lại an toàn |
| **CANCELLED** | Có thể chỉ nhận một phần | Hiển thị đã dừng; không biến partial thành Message hoàn chỉnh |
| **GENERATION_FAILED** | Có thể không có hoặc có vài delta | Báo lỗi, quản lý retry và trạng thái của lượt |
| **EMPTY_RESPONSE** | Luồng hoàn tất nhưng không có nội dung text | Quy định rõ ghi bản rỗng, bỏ qua hoặc báo lỗi |

Những tên trạng thái này chỉ là **quy ước của ứng dụng**, không phải enum bắt buộc của Spring AI.

### SSE: delta và xác nhận hoàn tất là hai sự kiện khác nhau

Một giao thức Server-Sent Events có thể phát:

~~~text
event: delta
data: Chào

event: delta
data:  bạn.

event: completed
data: {"saved":true}
~~~

**completed(saved=true)** chỉ được gửi sau khi hệ thống nhận xác nhận lưu theo hợp đồng của nó. Nếu persist lỗi sau khi đã phát đủ delta, UI phải nhận tín hiệu lỗi phù hợp; không được tự nhận là lưu thành công.

Nếu sử dụng một endpoint tạo phản hồi với SSE, cần tính tới **auto-reconnect của client**. Kết nối mới không được tùy tiện tạo thêm một lượt ChatModel và ChatMemory. Một giải pháp có thể dùng requestId để **replay sự kiện từ lượt đã tạo** hoặc nối lại vào stream đang tồn tại theo chính sách truy cập.

Với HTTP GET có tác dụng phụ tạo lượt, phải đặc biệt thận trọng với cache và reconnect. Có thể thiết kế POST cho việc bắt đầu lượt và một kênh sự kiện riêng để nhận stream, nhưng vẫn phải kiểm tra quyền và idempotency.

## 10. Cancel khác error và complete: không nên dùng doFinally để lưu mù quáng

Những lý do thường làm subscriber hủy subscription:

1. Người dùng bấm **Dừng tạo**.
2. Trình duyệt đóng hoặc kết nối mạng mất.
3. Gateway, proxy hoặc frontend timeout.
4. Code dùng một operator như take(1) khiến upstream bị cancel.
5. Ứng dụng hủy request để xử lý một yêu cầu ưu tiên hơn.

Một phản hồi đã phát một phần có thể được xử lý theo vài chính sách:

| Chính sách | Ưu điểm | Điều cần cân nhắc |
| --- | --- | --- |
| Không lưu AssistantMessage | Bộ nhớ chỉ có lượt hoàn chỉnh | UI từng hiển thị phần chữ không tồn tại trong lịch sử |
| Lưu **bản nháp PARTIAL** ở kho trạng thái riêng | Hỗ trợ resume, giải thích vì sao đã dừng | Cần định dạng và vòng đời riêng |
| Lưu thông tin đã dừng với marker rõ ràng | Có thể giữ dấu vết cho người dùng | Không được giả làm nội dung hoàn chỉnh ở Prompt sau |

Reactor có operator **doFinally(signalType)** nhận tín hiệu kết thúc như ON_COMPLETE, ON_ERROR và CANCEL. Nếu đặt memory.add bên trong doFinally mà không xét trạng thái, ứng dụng có thể lưu một phần câu trả lời **khi cancel hoặc error**.

Nếu cần một thao tác ghi bền vững mà lỗi phải phản ánh tới client, nên dùng bước persist **nằm trong chuỗi Publisher** như concatWith hoặc thiết kế trạng thái riêng, không chỉ sử dụng side-effect fire-and-forget.

**Lưu ý:** doOnComplete không chạy trên đường onError, nhưng riêng một callback cũng không giải quyết transaction, idempotency hoặc rủi ro cancellation khi bắt đầu commit.

## 11. Không tự subscribe vào cùng nguồn streaming để ghi dữ liệu

Đây là anti-pattern dễ gặp:

~~~java
Flux<String> deltas = chatClient.prompt()
        .user(question)
        .stream()
        .content();

// Sai nếu muốn một lần gọi model cho một lượt:
deltas.subscribe(delta -> savePartial(delta));

// Subscriber của HTTP stream lại subscribe lần nữa:
return deltas;
~~~

Nhiều publisher của ChatClient mang đặc tính **cold**: một lần subscribe khác có thể tạo thêm một lời gọi mô hình. Hậu quả là chi phí tăng, kết quả có thể khác và dữ liệu bị ghi trùng.

**Nguyên tắc:** một lượt chat có một pipeline do server quản lý; logic tổng hợp, trạng thái và commit nằm trong cùng vòng đời đó. Tránh gọi subscribe() bên trong service khi framework HTTP đã chịu trách nhiệm subscribe.

Nếu thật sự cần nhiều consumer quan sát cùng một stream, phải thiết kế cơ chế **multicast hoặc replay có định danh**, cùng quyền truy cập, vòng đời và chính sách retry. Thêm share()/cache() không tự biến một request thành một transaction bền vững qua nhiều instance.

### Buffer cũng cần được cô lập theo lượt

Một singleton service không được chứa trường StringBuilder chung rồi để các request cùng append. Ví dụ hai lượt A và B sẽ dễ tạo văn bản:

~~~text
A: "Xin "
B: "Chào "
A: "bạn"
=> Buffer chung: "Xin Chào bạn" (không phải câu trả lời hợp lệ của A/B)
~~~

Trong mã mẫu, Flux.defer tạo buffer của mỗi subscription. Ngoài ra, cần xác định liệu một requestId có được subscribe hai lần hay không; buffer riêng không giải quyết vấn đề tạo **hai lần gọi mô hình độc lập**.

## 12. Thứ tự chunk, backpressure và phản hồi dài

Một stream text phải được ghép **đúng thứ tự onNext**:

~~~text
1. "Không "
2. "nên "
3. "lưu từng chunk."
~~~

Nếu tự đưa xử lý append sang parallel() hoặc flatMap bất đồng bộ không có thứ tự rõ, nội dung có thể bị đảo và StringBuilder có thể gặp race. Với pipeline thông thường, hãy để một luồng tín hiệu tuần tự cập nhật buffer và chỉ song song hóa những thao tác không đụng vào trạng thái chung.

### Cần phân biệt backpressure và kích thước bộ nhớ

Reactor có cơ chế backpressure để subscriber điều chỉnh nhu cầu nhận tín hiệu, nhưng **không phải mô hình streaming nào cũng tuân thủ backpressure end-to-end tới nhà cung cấp**. Nếu UI chậm, nhiều delta hoặc dữ liệu có thể bị buffer ở tầng network/adapter.

Ứng dụng nên theo dõi:

- Kích thước tối đa câu trả lời và giới hạn token sinh từ ChatModel.
- Giới hạn bộ nhớ cho buffer nội dung hoàn chỉnh.
- Timeout, tốc độ gửi và thời gian giữ kết nối.
- Khi kết nối hủy, việc sinh và lưu còn tiếp tục hay đã dừng.
- Số lượng request streaming đồng thời đang hoạt động.

Nếu vượt giới hạn sau khi UI nhận một số delta, luồng nên thất bại rõ ràng, **không được tự ghi những gì đã tích lũy thành một AssistantMessage hoàn chỉnh**.

## 13. Khi có tool call hoặc nội dung đa phương thức

Không phải mọi kết quả streaming đều được tái tạo đầy đủ bằng cách nối Flux<String>.

Ví dụ một lượt hỏi về đơn hàng có thể gồm:

~~~text
UserMessage: "Đơn hàng 42 đã giao chưa?"
AssistantMessage/tool-call: gọi OrderService.getStatus(42)
ToolResponseMessage: trạng thái trả về từ dịch vụ đơn hàng
AssistantMessage: "Đơn hàng đang được vận chuyển."
~~~

Nếu chỉ dùng stream().content(), ta có thể mất metadata của lời gọi tool, kết quả công cụ, finish reason, usage hoặc những loại nội dung khác mà ứng dụng cần giữ. Vì vậy:

- Khi chỉ muốn **text hiển thị cho UI**, ghép delta văn bản có thể đủ.
- Khi cần **khôi phục Message đầy đủ cho ChatModel**, phải xem hợp đồng streaming ChatResponse và các loại Message được framework hỗ trợ.
- Với tool call, cần giữ mối liên hệ giữa yêu cầu tool và ToolResponseMessage, không biến toàn bộ thành các dòng văn bản tùy ý.
- Không đưa kết quả công cụ hoặc dữ liệu retrieval thành SystemMessage có quyền ưu tiên cao chỉ để đơn giản hóa việc lưu.

Một thiết kế ghi memory toàn diện cần sử dụng API/lifecycle tương ứng với **phiên bản Spring AI và ChatModel thực tế**, thay vì mặc định rằng mọi phản hồi đều là chuỗi delta có thể cộng lại thành một Message text duy nhất.

## 14. Vector Store nên nhận dữ kiện có nghĩa, không nhận từng delta

Bộ nhớ ngắn hạn và bộ nhớ ngữ nghĩa phục vụ hai nhu cầu khác nhau:

| Thành phần | Đơn vị điển hình | Vai trò |
| --- | --- | --- |
| **ChatMemory** | Message hội thoại | Duy trì mạch hỏi đáp với role/thứ tự |
| **MessageWindowChatMemory** | Cửa sổ các Message | Giới hạn ngữ cảnh gần nhất |
| **ChatMemoryRepository** | Dữ liệu lưu cho ChatMemory | In-memory hoặc JDBC tùy triển khai |
| **Vector Store** | Document/đoạn/fact có embedding và metadata | Tìm dữ kiện tương đồng khi cần |
| **Advisor gắn với ChatClient** | Xử lý trước/sau lời gọi | Cung cấp lịch sử hoặc retrieval, có thể tham gia ghi bộ nhớ |

Không nên đưa từng delta như “Không”, “nên”, “lưu” vào Vector Store. Những mảnh nhỏ đó khó có ý nghĩa độc lập và có thể làm chỉ mục phình to, tăng số lần tạo embedding, tạo kết quả similarity search nhiễu.

Nếu sản phẩm có bộ nhớ ngữ nghĩa dài hạn, nên cân nhắc **chọn dữ kiện được phép lưu và đã được xác nhận** sau khi lượt hoàn tất. Ví dụ một câu do user xác nhận “Từ giờ dùng Kotlin cho ví dụ” có giá trị hơn việc index mọi mẩu text mà assistant vừa phát.

~~~mermaid
flowchart TD
    U["UserMessage + conversation ID"] --> H["ChatMemory: các Message gần nhất"]
    U --> V["Truy xuất dữ kiện có quyền từ Vector Store"]
    H --> P["Prompt có ngữ cảnh đúng"]
    V --> P
    P --> L["ChatModel streaming"]
    L --> D["Các delta truyền đến UI"]
    D --> B["Tổng hợp theo thứ tự"]
    B --> FIN{"Hoàn tất thành công?"}
    FIN -- "Có" --> M["Ghi AssistantMessage bằng một cơ chế duy nhất"]
    FIN -- "Không" --> PARTIAL["Trạng thái lỗi/hủy, không ghi như hoàn chỉnh"]
    M --> F["Tùy chính sách: chọn facts đã xác nhận"]
    F --> VS[("Vector Store")]
~~~

Sơ đồ là **kiến trúc ứng dụng minh họa**, không khẳng định mọi Advisor của Spring AI thực hiện theo đúng trình tự này. Khi dùng MessageChatMemoryAdvisor và VectorStoreChatMemoryAdvisor trong cùng hệ thống, cần xác định nơi nào **ghi bản sao của Message** và nơi nào **truy xuất** để quản lý xóa, chi phí và tính nhất quán.

### Tránh tạo ký ức sai từ phản hồi mô hình

Nếu khi thiếu dữ kiện, assistant đoán “Có lẽ bạn chọn PostgreSQL”, không nên lưu câu đoán ấy như một **fact đã được user xác nhận**. Bộ nhớ dài hạn cần metadata nguồn, phạm vi user/thread/tenant, thời điểm, phiên bản và chính sách sửa/xóa. Stream hoàn tất không đồng nghĩa toàn bộ nội dung đều đúng về mặt nghiệp vụ.

## 15. Conversation ID và tính nhất quán của các stream đồng thời

Mọi luồng cần một conversation ID **ổn định trong thread** và đã được kiểm tra quyền ở tầng ứng dụng. ID không phải là mật khẩu; chỉ biết chuỗi ID không có nghĩa được đọc hoặc ghi hội thoại tương ứng.

Một rủi ro thường gặp:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Stream A
    participant B as Stream B
    participant M as ChatMemory
    participant L as ChatModel

    A->>M: get(thread-X)
    M-->>A: History tại T
    B->>M: get(thread-X)
    M-->>B: History tại T
    A->>L: Gửi Prompt A
    B->>L: Gửi Prompt B
    L-->>B: B hoàn tất trước
    B->>M: Ghi một lượt B
    L-->>A: A hoàn tất sau
    A->>M: Ghi một lượt A
    Note over M: Thứ tự commit có thể khác thứ tự gửi
~~~

Hai stream dùng **đúng cùng ID** vẫn có thể đọc cùng một lịch sử ban đầu rồi ghi theo thứ tự hoàn tất. Nếu ứng dụng yêu cầu hội thoại tuyến tính, có thể dùng hàng đợi theo thread, khóa/phiên bản hoặc một cơ chế điều phối liên instance.

### Clear khi một stream còn chạy

Giả sử stream A đã đọc lịch sử, user gọi ChatMemory.clear(thread-X), rồi A hoàn tất và ghi phản hồi. ChatMemory có thể **xuất hiện dữ liệu mới sau thao tác xóa** dù người dùng mong đã quên hết.

Nếu sản phẩm cam kết xóa có hiệu lực ngay:

- Tăng epoch/version của hội thoại khi clear.
- Gắn epoch cho stream từ lúc bắt đầu.
- Trước commit, xác minh epoch vẫn hợp lệ và bảo vệ việc check–write bằng transaction/đồng bộ phù hợp.
- Hủy hoặc từ chối các request của thế hệ cũ theo chính sách.
- Xử lý những bản sao ở transcript và Vector Store riêng.

Cũng cần xét việc thu hồi quyền user **giữa lúc một stream đang chạy**. Việc kiểm tra quyền ở đầu request có thể chưa đủ nếu ứng dụng đòi hỏi ngăn trả dữ liệu hoặc ghi dữ liệu sau khi quyền đã thay đổi.

## 16. Unit test: chứng minh chỉ commit sau hoàn tất

Một test trực tiếp qua LLM có thể cho kết quả không ổn định. Hãy kiểm thử logic Reactor với Flux.just, Flux.error và StepVerifier trước, rồi làm integration test với ChatClient và repository.

Ta có thể tách logic tổng hợp thành một helper minh họa:

~~~java
import java.util.function.Consumer;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class StreamingCommitSupport {

    private StreamingCommitSupport() {}

    public static Flux<String> aggregateThenCommit(
            Flux<String> deltas,
            Consumer<String> commit) {

        return Flux.defer(() -> {
            StringBuilder buffer = new StringBuilder();

            return deltas
                    .doOnNext(buffer::append)
                    .concatWith(
                            Mono.fromRunnable(
                                    () -> commit.accept(buffer.toString()))
                                .thenMany(Flux.<String>empty())
                    );
        });
    }
}
~~~

Helper chỉ xác minh **thứ tự sự kiện**, chưa có giới hạn buffer, phản hồi rỗng, phân quyền, scheduling JDBC hoặc idempotency. Các điều kiện sản xuất cần được bổ sung ở service.

### Test đường thành công

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StreamSuccessTest {

    @Test
    void savesJoinedTextAfterCompletion() {
        AtomicReference<String> saved = new AtomicReference<>();

        Flux<String> output =
                StreamingCommitSupport.aggregateThenCommit(
                        Flux.just("Xin ", "chào ", "bạn."),
                        saved::set
                );

        StepVerifier.create(output)
                .expectNext("Xin ", "chào ", "bạn.")
                .verifyComplete();

        assertEquals("Xin chào bạn.", saved.get());
    }
}
~~~

Test chỉ chứng minh **một lần subscribe thành công** có chuỗi tổng hợp đúng. Nó không chứng minh exactly-once qua retry HTTP hoặc nhiều instance.

### Test lỗi giữa chừng

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertNull;

class StreamErrorTest {

    @Test
    void doesNotCommitWhenUpstreamFails() {
        AtomicReference<String> saved = new AtomicReference<>();

        Flux<String> source = Flux.concat(
                Flux.just("Một phần..."),
                Flux.error(new IllegalStateException("model error"))
        );

        Flux<String> output =
                StreamingCommitSupport.aggregateThenCommit(
                        source, saved::set
                );

        StepVerifier.create(output)
                .expectNext("Một phần...")
                .expectError(IllegalStateException.class)
                .verify();

        assertNull(saved.get());
    }
}
~~~

Dù UI đã nhận một phần nội dung, không có commit sau khi nguồn phát onError.

### Test hủy sau phần đầu

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertNull;

class StreamCancellationTest {

    @Test
    void doesNotCommitCancelledPartialText() {
        AtomicReference<String> saved = new AtomicReference<>();

        Flux<String> output =
                StreamingCommitSupport.aggregateThenCommit(
                        Flux.just("Phần một. ", "Phần hai."),
                        saved::set
                );

        StepVerifier.create(output.take(1))
                .expectNext("Phần một. ")
                .verifyComplete();

        assertNull(saved.get());
    }
}
~~~

Operator take(1) khiến upstream bị cancel sau delta đầu. Dù **Flux đã giới hạn ở subscriber** phát onComplete, nguồn chính không được tiêu thụ hết và bước commit sau body không chạy. Đây là điểm cần phân biệt khi đọc kết quả test.

### Ma trận kiểm thử bổ sung

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Một stream gồm nhiều delta | Một AssistantMessage có nội dung đúng thứ tự |
| Stream không phát text | Chính sách bỏ qua/lỗi phản hồi rỗng |
| Cancel trước completion | Không lưu partial như hoàn chỉnh |
| Error sau vài delta | Không commit bản nháp |
| Save ném lỗi | Client không nhận xác nhận saved=true |
| Memory Advisor và service cùng ghi | Phát hiện/loại bỏ ghi trùng |
| Subscriber đăng ký hai lần | Không vô tình tạo hai lượt nếu nghiệp vụ yêu cầu idempotent |
| Retry sau commit | Dùng requestId để tránh bản lưu thứ hai |
| Restart với JDBC | Đọc lại Message hoàn chỉnh đúng role/thứ tự |
| Hai tenant/thread | Không trộn dữ liệu nhờ quyền và ID |
| Hai stream cùng thread | Thứ tự commit theo quy tắc nghiệp vụ |
| Clear hoặc thu hồi quyền khi còn stream | Không ghi/đưa ra dữ liệu trái chính sách |
| Tool call nhiều Message | Giữ đúng cấu trúc và liên kết công cụ |
| Vector Store | Không tạo embedding cho từng chunk hoặc fact chưa xác nhận |

## 17. Integration test trên ChatClient và ChatMemory

Unit test Reactor chưa chứng minh ChatClient và Advisor thật đã phối hợp đúng. Một bài integration test nên làm:

1. Cấu hình ChatMemoryRepository có thể quan sát và một ChatClient với **chính xác một chiến lược ghi**.
2. Dùng ChatModel stub phát các delta xác định, ví dụ “Xin ”, “chào ”, “bạn.”.
3. Gửi request cùng conversation ID đã được cấp quyền, subscribe toàn bộ luồng.
4. Kiểm tra những delta mà UI nhận; lưu thứ tự của chúng.
5. Sau khi pipeline báo hoàn tất/lưu thành công, gọi ChatMemory.get(conversationId).
6. Xác nhận có **một AssistantMessage hoàn chỉnh**, không phải ba AssistantMessage của ba delta.
7. Lặp lại với error, cancel, retry và hai conversation ID khác nhau.
8. Nếu cần JDBC, khởi tạo lại ChatMemory với cùng database rồi kiểm tra lịch sử qua restart.

Đối với **MessageChatMemoryAdvisor**, cần kiểm tra cả thời điểm ghi UserMessage trong đường lỗi. Một số ứng dụng có thể chủ động lưu UserMessage trước khi sinh, những ứng dụng khác chỉ commit cả cặp khi hoàn tất; không nên suy ra chính sách dự án từ một test helper.

Đối với lời gọi tool hoặc output có cấu trúc, stub phải phản ánh ChatResponse tương ứng, không chỉ phát Flux<String>.

## 18. Quan sát và kiểm soát chi phí trong streaming

Streaming thường cải thiện **time to first chunk**, nhưng không tự giảm tổng token mô hình sinh, số lần retrieval hoặc chi phí của bộ nhớ.

| Chỉ số | Câu hỏi nó trả lời |
| --- | --- |
| time_to_first_chunk | Người dùng nhận chữ đầu tiên nhanh đến đâu? |
| stream_duration | Luồng sinh nội dung mất bao lâu? |
| completion_rate | Bao nhiêu stream kết thúc bình thường? |
| cancellation_rate | Bao nhiêu stream bị hủy? |
| generation_error_rate | Bao nhiêu stream gặp lỗi mô hình/transport? |
| memory_commit_success | Bao nhiêu phản hồi hoàn tất đã được lưu thành công? |
| memory_commit_latency | Bước persist mất bao lâu? |
| duplicate_turn_rate | Retry/reconnect có tạo lượt lặp không? |
| prompt_tokens, output_tokens | Chi phí ngữ cảnh và phản hồi |
| active_streams | Có bao nhiêu luồng đang giữ tài nguyên? |

Không log nguyên văn các delta, Prompt hoặc lịch sử thô chỉ để tính metric. Nội dung có thể chứa dữ liệu cá nhân, thông tin nội bộ hay đầu ra từ công cụ. Nên đo thời gian, độ dài cho phép, số phần, mã lỗi và trạng thái commit với định danh đã giảm nhạy cảm.

Nếu dùng JDBC repository đồng bộ, commit trực tiếp trên event-loop có thể khiến nhiều stream khác bị chậm. Có thể chuyển bước blocking sang scheduler phù hợp, nhưng **không dùng fire-and-forget** khi cần bảo đảm thông báo saved chỉ gửi sau commit.

Một Message hoàn chỉnh vẫn có thể rất dài. maxMessages(20) giới hạn **số Message**, không giới hạn token. Cần tính ngân sách Prompt gồm lịch sử, UserMessage, retrieval từ Vector Store, tool schema và phần output dự kiến.

## 19. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra |
| --- | --- | --- |
| Nhiều AssistantMessage cho một lượt | Lưu trong doOnNext | Kiểm tra các lần memory.add |
| Một câu trả lời bị ghi hai lần | Advisor và service cùng ghi | Xác định một chủ sở hữu việc commit |
| UI thấy đủ nhưng lượt sau không nhớ | Save lỗi hoặc cancel trước persist | Kiểm tra trạng thái hoàn tất và repository |
| Nhấn dừng vẫn lưu như thành công | Ghi trong doFinally không phân biệt tín hiệu | Đối chiếu completion/cancel/error |
| Bản lưu thiếu cuối câu | Commit quá sớm hoặc buffer sai thứ tự | So sánh delta với ChatMemory.get |
| Văn bản trong DB sai thứ tự | Ghép phần trong các tác vụ song song | Kiểm tra parallel/flatMap và buffer shared |
| Reconnect tạo câu trả lời mới | Subscribe lại cold Flux | requestId và replay/idempotency |
| Cuối luồng chậm bất thường | JDBC commit blocking/chậm | Đo commit latency và scheduler |
| Tool call bị mất trong lịch sử | Chỉ nối stream().content | Kiểm tra ChatResponse và Message có cấu trúc |
| Sau clear xuất hiện Message mới từ lượt cũ | Stream cũ commit muộn | Version/epoch, điều phối |
| Memory của tenant khác xuất hiện | Sai ID hoặc thiếu ACL | Kiểm tra phân quyền trước khi đọc/ghi |
| Câu trả lời rất dài làm tràn bộ nhớ | Buffer không giới hạn | Giới hạn output và kích thước buffer |
| Vector Store chứa nhiều mảnh vô nghĩa | Index từng delta | Lựa chọn dữ kiện ngữ nghĩa sau hoàn tất |

## 20. Bài thực hành tổng hợp

Hãy xây một chatbot Spring AI có ChatClient streaming, ChatMemory/ChatMemoryRepository, tùy chọn MessageChatMemoryAdvisor và một Vector Store nhỏ cho dữ kiện dài hạn.

**Giai đoạn A — Nhận và tổng hợp delta**

1. Gọi stream().content() với một câu hỏi đơn giản, quan sát các đoạn trả về.
2. Tạo buffer theo một request và nối các đoạn theo đúng thứ tự.
3. So sánh nội dung tổng hợp với văn bản đã hiển thị.
4. Thêm giới hạn độ dài, mô phỏng phản hồi vượt ngưỡng và giải thích trạng thái UI.

**Giai đoạn B — Chọn một cách ghi bộ nhớ**

1. Bật MessageChatMemoryAdvisor, truyền conversation ID theo từng lượt.
2. Kiểm tra ChatMemory.get sau khi stream hoàn tất để hiểu behavior Advisor của phiên bản dự án.
3. Tạo ChatClient **không gắn Advisor ghi memory**, dùng service tổng hợp và commit thủ công.
4. Chứng minh hai phương án không được cùng ghi cho một lượt khi chưa có chống trùng.
5. Với mỗi lượt thành công, kiểm tra chỉ có một AssistantMessage văn bản hoàn chỉnh.

**Giai đoạn C — Lỗi, hủy và retry**

1. Dùng Flux.just tạo ba delta cố định; test nội dung được ghép đúng.
2. Dùng Flux.error sau delta đầu; test không commit partial.
3. Dùng take(1) mô phỏng cancel; kiểm tra không ghi AssistantMessage hoàn chỉnh.
4. Cho persist ném exception; đảm bảo UI không hiển thị saved=true.
5. Mô phỏng retry với cùng requestId, thiết kế chống ghi trùng ở tầng dữ liệu.

**Giai đoạn D — Bảo mật, tính nhất quán và chi phí**

1. Tạo hai conversation ID thuộc hai user; kiểm tra không trộn lịch sử.
2. Chuyển repository sang JDBC, restart rồi đọc lại Message hoàn chỉnh.
3. Mô phỏng hai stream cùng thread và clear khi stream chưa kết thúc.
4. Nếu dùng Vector Store, chỉ ghi dữ kiện có giá trị đã được phép lưu, không index từng delta.
5. Đo time_to_first_chunk, token, thời gian commit, tỷ lệ cancel và lỗi.

### Câu hỏi tự đánh giá

1. Vì sao chunk không phải AssistantMessage?
2. onComplete, onError và cancel dẫn tới ba chính sách lưu khác nhau ra sao?
3. Điều gì xảy ra nếu gọi ChatMemory.add trong doOnNext?
4. Vì sao không nên lưu thêm khi Memory Advisor đã quản lý bộ nhớ?
5. Vì sao collectList rồi mới gửi toàn bộ text không còn lợi ích của streaming?
6. concatWith giúp kiểm soát thứ tự nào, và chưa bảo đảm điều gì về exactly-once?
7. Nếu UI đã nhận hết nội dung nhưng JDBC commit lỗi, phải hiển thị trạng thái gì?
8. Vì sao take(1) có thể cancel source dù Flux quan sát bên ngoài verifyComplete?
9. Tại sao subscribe hai lần có thể dẫn tới hai lời gọi mô hình?
10. Khi nào cần bản nháp PARTIAL riêng với AssistantMessage hoàn chỉnh?
11. Vì sao cùng conversation ID không đảm bảo hai request chạy tuần tự?
12. Vì sao Vector Store không nên tạo embedding từ từng delta?
13. Làm sao tránh stream cũ ghi Message trở lại sau ChatMemory.clear?
14. Unit test và integration test cần kiểm tra những gì để xác nhận bộ nhớ đúng?

## Tổng kết

**Streaming chia việc truyền câu trả lời thành nhiều delta; bộ nhớ phải phản ánh đúng một lượt hội thoại logic.** Hãy ghép nội dung theo thứ tự, chỉ coi nó hoàn chỉnh sau tín hiệu kết thúc thành công và đặt chính sách rõ cho error/cancel. Nếu dùng Memory Advisor, tránh tự lưu trùng; nếu tự quản lý, không gắn một Advisor khác cũng ghi cùng lượt. Một pipeline chỉ lưu sau completion **không tự bảo đảm exactly-once** qua retry, reconnect hoặc nhiều instance. Kết hợp conversation ID đã phân quyền, kiểm soát cửa sổ Message/token, xử lý request đồng thời và lưu ngữ nghĩa có chọn lọc vào Vector Store sẽ giúp ứng dụng vừa phát phản hồi mượt, vừa giữ lịch sử chính xác, an toàn và nhất quán.
