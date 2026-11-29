# Gọi phần tử tiếp theo bằng nextCall hoặc nextStream

Một **Advisor** trong Spring AI có thể đọc yêu cầu, thêm ngữ cảnh, kiểm tra điều kiện, ghi nhận thông tin vận hành hoặc xử lý phản hồi. Khi có nhiều Advisor được đăng ký vào **ChatClient**, chúng tạo thành một **chuỗi xử lý (Advisor Chain)**. Điểm quyết định một Advisor có chuyển yêu cầu tới phần tử kế tiếp hay không chính là lời gọi **nextCall(request)** đối với luồng đồng bộ, hoặc **nextStream(request)** đối với luồng streaming.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chuỗi này đặc biệt quan trọng vì **MessageChatMemoryAdvisor** cần đưa lịch sử từ **ChatMemory** và **ChatMemoryRepository** vào prompt trước khi ChatModel xử lý, sau đó cập nhật thông điệp mới. Các Advisor truy xuất thông tin từ **Vector Store**, ghi metric, kiểm soát chi phí và quyền riêng tư cũng có thể tham gia chuỗi. Thứ tự thực thi ảnh hưởng trực tiếp tới dữ liệu mà mỗi Advisor nhìn thấy và cách phản hồi trở về ứng dụng.

Bài học thuộc chương **Chuỗi Advisor**. Nội dung tập trung vào **gọi phần tử tiếp theo bằng nextCall hoặc nextStream**, hiểu đúng kiểu dữ liệu, thứ tự trước/sau, lifecycle của Flux, cách viết Advisor và lỗi phát sinh khi không chuyển tiếp đúng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **CallAdvisor** và **StreamAdvisor**, cùng hai chain tương ứng.
2. Giải thích chính xác **nextCall(ChatClientRequest)** và **nextStream(ChatClientRequest)** làm gì, nhận gì và trả về gì.
3. Diễn giải thứ tự thực thi request/response khi có nhiều Advisor với **getOrder()** khác nhau.
4. Viết Advisor riêng để quan sát hoặc biến đổi request mà vẫn chuyển tiếp chuỗi đúng cách.
5. Hiểu sự khác biệt giữa **ChatClientResponse** đơn lẻ và **Flux<ChatClientResponse>** khi streaming.
6. Kết hợp custom Advisor với **MessageChatMemoryAdvisor** và các Advisor khác mà không vô ý nhân đôi thao tác.
7. Xử lý ngoại lệ, cancellation, retry và backpressure theo đúng đặc tính của luồng xử lý.
8. Thiết kế kiểm tra thứ tự Advisor và giám sát hiệu năng mà không làm lộ nội dung hội thoại.

Yêu cầu đầu vào: Java, lập trình hướng đối tượng, ChatClient cơ bản và kiến thức Reactive Streams/Reactor ở mức nhập môn đối với phần streaming.

## 2. Advisor Chain là gì?

Thay vì tạo một lớp ChatClient chứa mọi thao tác, Spring AI cho phép ghép nhiều Advisor để mỗi thành phần giải quyết một mối quan tâm riêng: bộ nhớ, truy xuất tài liệu, ghi metric, kiểm soát yêu cầu hay điều chỉnh prompt.

~~~mermaid
sequenceDiagram
    participant C as ChatClient
    participant A as Advisor A (order 10)
    participant B as Advisor B (order 20)
    participant M as ChatModel
    C->>A: ChatClientRequest
    Note over A: before A
    A->>B: nextCall(request)
    Note over B: before B
    B->>M: nextCall(request)
    M-->>B: ChatClientResponse
    Note over B: after B
    B-->>A: return response
    Note over A: after A
    A-->>C: ChatClientResponse
~~~

Khi tất cả Advisor đều gọi tiếp, cách hiểu trực quan là **A bao quanh B, rồi B bao quanh ChatModel**. Yêu cầu đi từ ngoài vào trong; phản hồi đi ngược từ trong ra ngoài. Spring AI thêm phần tử cuối cùng có nhiệm vụ gọi ChatModel, nên code của bạn không cần tự tạo một “advisor gọi model” cho đường đi chuẩn.

Ví dụ hai Advisor chạy tuần tự:

~~~text
ChatClient
  A.before
    B.before
      ChatModel.call
    B.after
  A.after
Trả kết quả
~~~

Đây là mô hình cho request đồng bộ. Với streaming, thay vì chờ một ChatClientResponse hoàn chỉnh, chuỗi trả **Flux** để các tín hiệu phản hồi có thể đi ngược qua các Advisor khi stream được subscribe.

## 3. Các kiểu dữ liệu và giao diện cốt lõi

Các giao diện tiêu biểu trong Spring AI 1.x và 2.0 được đặt tại package **org.springframework.ai.chat.client.advisor.api**.

~~~java
public interface Advisor extends Ordered {
    String getName();
}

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

public interface CallAdvisorChain extends AdvisorChain {
    ChatClientResponse nextCall(ChatClientRequest request);
    List<CallAdvisor> getCallAdvisors();
}

public interface StreamAdvisorChain extends AdvisorChain {
    Flux<ChatClientResponse> nextStream(ChatClientRequest request);
    List<StreamAdvisor> getStreamAdvisors();
}
~~~

Đoạn trên rút gọn **chữ ký liên quan đến bài học**, không phải yêu cầu bạn tự định nghĩa lại các interface của thư viện. Khi triển khai, sử dụng các kiểu do dependency Spring AI cung cấp.

| Thành phần | Ý nghĩa |
|---|---|
| **ChatClientRequest** | Yêu cầu ChatClient đang được chuẩn bị gửi xuống chuỗi; mang prompt và context dành cho Advisor |
| **ChatClientResponse** | Phản hồi ở tầng ChatClient có thể được Advisor quan sát hoặc xử lý |
| **CallAdvisor** | Xử lý một yêu cầu kiểu không streaming trong **adviseCall(...)** |
| **CallAdvisorChain** | Cho phép tiếp tục nhánh đồng bộ bằng **nextCall(...)** |
| **StreamAdvisor** | Xử lý nhánh streaming trong **adviseStream(...)** |
| **StreamAdvisorChain** | Cho phép tiếp tục nhánh streaming bằng **nextStream(...)** |
| **getOrder()** | Xác định ưu tiên/thứ tự Advisor; số nhỏ hơn chạy trước ở chiều request |
| **getName()** | Tên nhận diện Advisor, hữu ích cho quan sát và chẩn đoán |

**Không nhầm hai tầng response:** bên trong StreamAdvisor, bạn thao tác với **Flux<ChatClientResponse>**; khi gọi **chatClient.prompt().stream().content()**, phía ứng dụng thường nhận **Flux<String>** nội dung được ánh xạ từ phản hồi. Tính chất reactive của hai tầng có liên quan nhưng kiểu dữ liệu không giống nhau.

## 4. nextCall: chuyển tiếp đúng một lời gọi đồng bộ

Trong phương thức **adviseCall(...)**, ta gọi:

~~~java
ChatClientResponse response = chain.nextCall(request);
~~~

Ý nghĩa gồm ba bước:

1. Gửi **ChatClientRequest** hiện tại cho Advisor kế tiếp trong nhánh **CallAdvisor**.
2. Cho phần tử tiếp theo thực hiện phần việc của nó; khi đến cuối chuỗi, model được gọi.
3. Nhận **ChatClientResponse** rồi có thể xử lý thêm trước khi trả về cho phần tử đứng trước.

Mẫu code ngắn nhất cho một Advisor trung gian chỉ chuyển tiếp:

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    return chain.nextCall(request);
}
~~~

Với một yêu cầu thông thường, **gọi nextCall đúng một lần** là lựa chọn dễ dự đoán. Nếu không gọi, bạn đã dừng chuỗi ở Advisor hiện tại; khi đó Advisor phải có chủ đích xử lý yêu cầu và tạo **ChatClientResponse hợp lệ**, nếu không client không có kết quả mong đợi. Nếu gọi nhiều lần, các phần tử phía sau có thể chạy nhiều lần, dẫn đến tăng chi phí mô hình hoặc lặp các thao tác ghi bộ nhớ.

### 4.1. Advisor bao quanh phần tử kế tiếp

~~~java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    beforeRequest(request);

    ChatClientResponse response = chain.nextCall(request);

    afterResponse(response);
    return response;
}
~~~

Đây là cách thể hiện “around advice” trong lập trình. **beforeRequest** chạy trước các phần tử sau; **afterResponse** chỉ chạy khi **nextCall** trả về bình thường. Nếu phần tử sau ném exception, code sau lời gọi sẽ không chạy, trừ khi bạn có **try/catch/finally** thích hợp.

### 4.2. Biến đổi request rồi chuyển tiếp

Một Advisor có thể tạo request mới từ request ban đầu thông qua **mutate()**, thay prompt và chuyển request mới:

~~~java
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class ExplanationStyleAdvisor implements CallAdvisor {

    @Override
    public String getName() {
        return "explanation-style";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        ChatClientRequest modified = request.mutate()
                .prompt(request.prompt().augmentUserMessage(
                        "Hãy giải thích rõ thuật ngữ trong câu trả lời."))
                .build();

        return chain.nextCall(modified);
    }
}
~~~

**augmentUserMessage(...)** là API chỉnh sửa UserMessage của prompt trong phiên bản Spring AI tương ứng. Hãy kiểm tra hợp đồng của API và cách kết hợp văn bản trước khi dùng trong sản phẩm. Mục tiêu của ví dụ là cho thấy **request được sửa ở trước, sau đó được truyền bằng nextCall**, thay vì chỉ sửa một biến cục bộ rồi vô tình chuyển tiếp request cũ.

Khi ứng dụng có nhiều Advisor cũng biến đổi prompt, thứ tự áp dụng sẽ quyết định nội dung mà ChatModel nhận. Vì vậy nên tránh giả định mọi Advisor hoán đổi vị trí được mà không ảnh hưởng hành vi.

## 5. nextStream: chuyển tiếp một luồng phản hồi

Trong **adviseStream(...)**, thay vì nhận một ChatClientResponse hoàn chỉnh, ta nhận một **Flux<ChatClientResponse>**:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return chain.nextStream(request);
}
~~~

**nextStream(request)** tiếp tục phần còn lại của **nhánh StreamAdvisor**. Flux có thể phát nhiều phần phản hồi, thông báo lỗi hoặc tín hiệu hoàn tất; người dùng hoặc tầng gọi phía trên có thể hủy subscription trước khi stream kết thúc.

### 5.1. Vì sao không được coi nextStream là nextCall?

| Tiêu chí | **nextCall** | **nextStream** |
|---|---|---|
| Context thực thi | **CallAdvisor.adviseCall(...)** | **StreamAdvisor.adviseStream(...)** |
| Tham số | **ChatClientRequest** | **ChatClientRequest** |
| Kết quả | **ChatClientResponse** | **Flux<ChatClientResponse>** |
| Xử lý hậu kỳ | Sau khi lời gọi trả response | Qua các Reactor operator như **doOnNext**, **map**, **doFinally** |
| Hoàn tất | Trả về một response hoặc ném lỗi | Stream có thể hoàn tất, lỗi hoặc bị cancel |
| Điều cần tránh | Gọi lại không chủ đích gây trùng yêu cầu | **block()**, **subscribe()** nội bộ hoặc gom toàn bộ stream ngoài chủ đích |

Trong code của StreamAdvisor, **không gọi chain.nextStream(request).blockFirst()** để biến stream thành kết quả đồng bộ. Cách làm đó phá vỡ lợi ích streaming, có thể chặn thread, bỏ mất chunk và làm khó việc quản lý cancellation/backpressure.

### 5.2. Flux thường được thực thi khi có subscription

Một điểm khác biệt là **Flux có thể lazy**: tạo Publisher chưa đồng nghĩa phần xử lý downstream đã được chạy ngay. Với các stream cold thông thường, mỗi subscription có thể làm phát sinh một lần xử lý. Điều này quan trọng với metric, ghi bộ nhớ và retry.

Ví dụ muốn ghi nhận một lần bắt đầu cho mỗi subscription và một lần kết thúc kể cả khi bị cancel:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return Flux.defer(() -> {
        long started = System.nanoTime();
        log.debug("Bắt đầu subscription");

        return chain.nextStream(request)
                .doOnNext(chunk -> log.trace("Nhận một chunk"))
                .doOnError(error -> log.warn(
                        "Luồng phản hồi thất bại: {}",
                        error.getClass().getSimpleName()))
                .doFinally(signal -> log.debug(
                        "Kết thúc stream ({}) sau {} ns",
                        signal, System.nanoTime() - started));
    });
}
~~~

Đoạn này là ví dụ **phương thức trong một class đã khai báo log và implements StreamAdvisor**; xem phần 6 để có một class hoàn chỉnh. **doOnNext** có thể chạy rất nhiều lần, nên không thực hiện truy vấn database nặng hoặc ghi log toàn bộ nội dung tại mỗi chunk. **doFinally** chạy khi stream kết thúc bình thường, thất bại hoặc bị cancel; còn **doOnComplete** không phản ánh các tình huống lỗi/hủy.

**Flux.defer** chỉ trì hoãn việc tạo luồng downstream đến khi có subscription; nó không biến code blocking thành non-blocking. Nếu bổ sung tra cứu DB đồng bộ trước **nextStream**, cần xử lý scheduler và giới hạn tải phù hợp với Reactor.

## 6. Ví dụ đầy đủ: Advisor ghi nhận vòng đời call và stream

Ví dụ sau dùng một Advisor triển khai **cả CallAdvisor và StreamAdvisor**, ghi thông tin vận hành tổng quát mà không ghi câu hỏi, prompt hay văn bản phản hồi. Kiểu log này phù hợp để học thứ tự sự kiện và giảm nguy cơ lộ thông tin riêng tư.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;

import reactor.core.publisher.Flux;

public final class LifecycleTraceAdvisor
        implements CallAdvisor, StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(LifecycleTraceAdvisor.class);

    @Override
    public String getName() {
        return "lifecycle-trace";
    }

    @Override
    public int getOrder() {
        return 50;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();
        log.debug("CallAdvisor: before");
        try {
            ChatClientResponse response = chain.nextCall(request);
            log.debug("CallAdvisor: after {} ns",
                    System.nanoTime() - started);
            return response;
        }
        catch (RuntimeException ex) {
            log.warn("CallAdvisor: failed ({})",
                    ex.getClass().getSimpleName());
            throw ex;
        }
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            long started = System.nanoTime();
            log.debug("StreamAdvisor: subscribed");

            return chain.nextStream(request)
                    .doOnNext(response ->
                            log.trace("StreamAdvisor: chunk"))
                    .doOnError(error ->
                            log.warn("StreamAdvisor: error ({})",
                                    error.getClass().getSimpleName()))
                    .doFinally(signal ->
                            log.debug(
                                    "StreamAdvisor: finally={}, ns={}",
                                    signal,
                                    System.nanoTime() - started));
        });
    }
}
~~~

Phần gọi **nextCall(request)** giữ đường xử lý đồng bộ, còn **nextStream(request)** giữ đường xử lý streaming. **getOrder()** của cùng class được dùng để sắp vị trí khi tham gia chuỗi tương ứng.

Khi muốn hỗ trợ cả hai kiểu gọi của ChatClient, implement **cả hai interface** là cách rõ ràng. Nếu Advisor chỉ implement CallAdvisor, đừng kỳ vọng nó tự động chạy trên mọi đường **stream()**; tương tự, StreamAdvisor không mặc định được gọi trên **call()**.

### 6.1. Gắn Advisor vào ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(new LifecycleTraceAdvisor())
        .build();
~~~

Sau đó dùng cùng ChatClient ở hai chế độ:

~~~java
// Không streaming: vào nhánh CallAdvisor.
String answer = chatClient.prompt()
        .user("MessageWindowChatMemory dùng để làm gì?")
        .call()
        .content();

// Streaming: vào nhánh StreamAdvisor.
Flux<String> pieces = chatClient.prompt()
        .user("Giải thích cách dùng ChatMemoryRepository.")
        .stream()
        .content();

// Tầng sử dụng Publisher quyết định cách subscribe.
~~~

Ở chế độ call, code thực thi qua **adviseCall(...)**. Ở chế độ stream, code của Advisor tạo ra **Flux<ChatClientResponse>**; sau đó API **stream().content()** của ChatClient ánh xạ kết quả cho người sử dụng. Ví dụ không gọi **subscribe()** trong Advisor, vì subscriber nên được điều khiển bởi caller, web framework hoặc pipeline ứng dụng.

### 6.2. Khi nào dùng defaultAdvisors, khi nào dùng advisors theo lời gọi?

**defaultAdvisors(...)** gắn Advisor vào mọi lần gọi qua ChatClient được xây dựng. Với Advisor chỉ cần trong một yêu cầu hoặc cần tham số runtime, có thể thêm qua **.advisors(...)** ở **prompt()**.

~~~java
String answer = chatClient.prompt()
        .user("Tôi đang học Spring AI.")
        .advisors(spec -> spec.param(
                "request.category", "learning"))
        .call()
        .content();
~~~

Đoạn trên minh họa **tham số context do ứng dụng đặt**, không phải property chuẩn của Spring AI. Tham số chỉ có tác dụng nếu một Advisor trong chuỗi chủ động đọc và xử lý nó; truyền param không tự bật tính năng mới. Hãy dùng key có quy ước, tránh xung đột với các key do framework hoặc Advisor khác sử dụng.

## 7. getOrder(): yêu cầu xuôi, phản hồi ngược

Spring AI dùng **getOrder()** để xác định thứ tự, theo quy ước **số nhỏ hơn có ưu tiên cao hơn**. Giả sử có ba Advisor:

| Advisor | getOrder() | Thời điểm xử lý request | Thời điểm xử lý response |
|---|---:|---:|---:|
| A | 10 | Thứ 1 | Thứ 3 |
| B | 20 | Thứ 2 | Thứ 2 |
| C | 30 | Thứ 3 | Thứ 1 |

Luồng xử lý:

~~~text
Request:
  A.before -> B.before -> C.before -> ChatModel

Response:
  ChatModel -> C.after -> B.after -> A.after
~~~

Điều này có các hệ quả thực tế:

- **A** nhìn thấy request trước khi các thay đổi của B/C được áp dụng; sau khi **nextCall** trả về, A lại thấy response đã đi qua C và B.
- **C** gần model hơn ở chiều request và quan sát response sớm hơn ở chiều phản hồi.
- Nếu A không gọi nextCall, B/C và model không được đi tới theo đường xử lý thông thường.
- Nếu nhiều Advisor có **cùng giá trị order**, không nên phụ thuộc vào thứ tự tương đối của chúng. Hãy chọn các số riêng khi thứ tự có ý nghĩa nghiệp vụ.

**Đăng ký theo thứ tự trong defaultAdvisors(...) không thay thế việc hiểu getOrder().** Các giá trị order của từng Advisor mới quyết định ưu tiên. Nếu cần một Advisor nằm phía ngoài Advisor bộ nhớ, hãy so sánh order thực tế của cả hai; đừng đoán bằng tên lớp hoặc vị trí trong danh sách constructor.

### 7.1. Quan sát request và response ở cả hai phía

Đôi khi bạn muốn một thành phần chạy **trước mọi Advisor khác trên request**, nhưng một thành phần khác chạy **sớm nhất khi response trở về**. Do tính chất stack, một Advisor duy nhất không thể đồng thời đứng đầu cả hai hướng nếu các Advisor khác còn xử lý ở giữa.

Khi bài toán yêu cầu hai vị trí quan sát khác nhau, có thể dùng **hai Advisor với order khác nhau**, chia sẻ correlation ID qua context của Advisor. Cần định nghĩa rõ vòng đời và hạn mức dữ liệu ghi, đặc biệt nếu response đang stream.

## 8. Kết hợp chuỗi Advisor với ChatMemory

Ứng dụng hội thoại nhiều lượt thường sử dụng **MessageChatMemoryAdvisor** để thêm lịch sử gần vào prompt và lưu những thông điệp cần thiết sau lời gọi mô hình. Tầng lưu có thể là **InMemoryChatMemoryRepository**, JDBC hoặc repository khác được phiên bản Spring AI hỗ trợ.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

public class MemoryAwareClientFactory {

    public static ChatClient create(
            ChatModel model, ChatMemory memory) {

        return ChatClient.builder(model)
                .defaultAdvisors(
                        new LifecycleTraceAdvisor(),
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

Gọi tiếp với **conversation ID** do ứng dụng đã xác thực:

~~~java
String result = chatClient.prompt()
        .user("Hãy giải thích tiếp ví dụ trước.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

**MessageChatMemoryAdvisor** cần được gọi qua chuỗi để tham gia xử lý ngữ cảnh. Nếu custom Advisor đứng trước nó rồi **không gọi nextCall**, Advisor bộ nhớ có thể không thực hiện được phần công việc. Nếu một custom Advisor gọi lại nextCall nhiều lần, cần xét nguy cơ gọi nhiều lần mô hình hoặc ghi lịch sử nhiều lần.

Trong trường hợp streaming, việc lưu message hoàn chỉnh phụ thuộc hành vi của Advisor bộ nhớ, thời điểm stream hoàn tất và phiên bản Spring AI. Không nên tự giả định các chunk có thể được lưu như một câu trả lời hoàn chỉnh nếu luồng đã bị hủy giữa chừng.

### 8.1. Khi kết hợp bộ nhớ và Vector Store

Một ứng dụng có thể có:

1. Advisor đưa lịch sử từ **ChatMemory** vào prompt.
2. Advisor truy xuất đoạn dữ liệu liên quan từ **Vector Store**.
3. Advisor giám sát độ trễ hoặc chi phí.

Khi đó phải quyết định **thứ tự retrieval và memory**: một Advisor truy xuất ở phía ngoài có thể chưa nhìn thấy các message lịch sử được Advisor bộ nhớ thêm vào phía trong. Điều này ảnh hưởng các thuật toán tìm kiếm dựa trên câu hỏi hiện tại hay toàn bộ ngữ cảnh.

**Vector Store** tìm ngữ nghĩa từ tài liệu hoặc thông tin đã index; nó không tự bảo toàn trình tự USER–ASSISTANT và không thay thế **ChatMemoryRepository**. Kết quả truy xuất cũng cần lọc theo tenant/user để không đưa dữ liệu của người khác vào prompt.

### 8.2. Tool calling khiến thứ tự Advisor còn quan trọng hơn

Một lượt dùng công cụ có thể có **USER → ASSISTANT(tool call) → TOOL(response) → ASSISTANT(final)**. Tùy cách đặt **ToolCallingAdvisor** so với Advisor bộ nhớ và custom Advisor, một Advisor có thể quan sát:

- **Một lần gọi tổng thể** với phản hồi cuối cùng, hoặc
- **Nhiều vòng xử lý bên trong tool-call loop**, bao gồm các message trung gian.

Các phiên bản Spring AI mới hơn có **ToolCallingAdvisor** để điều phối vòng gọi công cụ. Trước khi thiết kế ghi audit hoặc replay tool call, hãy kiểm tra order thực tế và các message mà Advisor nhận ở chính phiên bản đang chạy. **Không dùng việc đã gọi nextCall/nextStream làm bằng chứng rằng mọi bước công cụ đều đã được lưu.**

## 9. Gọi tiếp, chặn, retry và lỗi

### 9.1. Khi nào được phép không gọi nextCall?

Một Advisor có thể cố ý chặn yêu cầu (ví dụ vi phạm chính sách) hoặc trả kết quả từ một cache. Nhưng như vậy nó **trở thành điểm kết thúc của phần chuỗi phía sau**. Cách thực hiện cần có **ChatClientResponse đúng hợp đồng** hoặc cơ chế báo lỗi rõ ràng; trả **null** hoặc tự tạo response thiếu dữ liệu có thể làm hỏng downstream.

Nếu bạn chỉ muốn đo thời gian hoặc ghi metric, không có lý do để chặn: hãy gọi tiếp và xử lý response.

### 9.2. Retry không chỉ là gọi nextCall hai lần

Ví dụ sai về mặt ý đồ:

~~~java
ChatClientResponse first = chain.nextCall(request);
ChatClientResponse second = chain.nextCall(request);
return second;
~~~

Chuỗi có thể đã thực hiện nhiều side effect như truy xuất dữ liệu, ghi lịch sử hoặc gọi API tính phí. Tùy triển khai chain, lời gọi thứ hai cũng không bảo đảm hành vi mong muốn khi một phần chuỗi đã được tiêu thụ.

Khi thật sự cần retry, phải xác định **loại lỗi có thể retry**, chống trùng yêu cầu, tính idempotent của công cụ và repository, giới hạn số lần, backoff và deadline tổng. Một số phiên bản hỗ trợ **chain.copy(this)** để tạo lại phần chain sau Advisor hiện tại cho các kịch bản gọi lặp; hãy kiểm tra API của bản đang sử dụng thay vì đoán khả năng gọi lại.

### 9.3. Lỗi đồng bộ và lỗi streaming có hình thức khác nhau

Với **nextCall**, downstream thường trả về **ChatClientResponse** hoặc ném exception. Dùng **try/catch/finally** để quản lý metric và cleanup.

Với **nextStream**, lỗi có thể phát trong quá trình Flux được subscribe, kể cả sau khi một số chunk đã đến. Dùng **doOnError**, **onErrorResume** hoặc operator khác nếu có chính sách fallback rõ ràng; dùng **doFinally** để ghi nhận hoàn tất/cancel. Không đổi mọi lỗi thành response thành công vì điều đó che giấu lỗi thật của ứng dụng.

### 9.4. Cancellation và backpressure

Khi client HTTP đóng kết nối hoặc người dùng dừng đọc stream, Publisher có thể nhận tín hiệu **cancel**. Advisor cần tôn trọng cancellation và tránh tự subscribe một luồng khác khiến model tiếp tục chạy ngoài ý muốn. Các phép biến đổi Reactor nên bảo toàn việc truyền request về downstream và tín hiệu ngược từ subscriber.

Với pipeline nặng, giám sát số chunk, thời gian và bộ nhớ; tránh gom toàn bộ stream để “đợi đủ” nếu UI cần phản hồi từng phần. Nếu cần log toàn bộ câu trả lời hoàn chỉnh, chỉ tổng hợp ở vị trí phù hợp và tuân thủ chính sách xử lý thông tin nhạy cảm.

## 10. Quyền riêng tư và quan sát vận hành

**Advisor là vị trí có thể nhìn thấy prompt và response**, đôi khi gồm lịch sử từ ChatMemory, tài liệu được lấy từ Vector Store, thông tin công cụ và nội dung do người dùng nhập. Vì vậy, một Logger Advisor ghi nguyên đối tượng request/response có thể vô tình làm lộ dữ liệu.

Thay vì log toàn văn, ưu tiên:

- Tên Advisor, request/correlation ID không chứa dữ liệu nhận dạng nhạy cảm.
- Thời gian xử lý, trạng thái hoàn tất/lỗi/cancel và số lần gọi downstream.
- Token usage và chi phí ở nơi có dữ liệu đáng tin cậy; không đoán chỉ từ độ dài chuỗi.
- Số lượng message/đoạn truy xuất, tên loại công cụ được cho phép, nếu chính sách dữ liệu chấp nhận.
- Chỉ số sai lỗi theo tenant ở dạng tổng hợp, có kiểm soát quyền truy cập.

Không đưa API key, thông điệp hệ thống bí mật, cookie, token phiên, thông tin khách hàng hoặc kết quả công cụ nhạy cảm vào log. Dù đã dùng **MessageWindowChatMemory** để giới hạn số message, đoạn lịch sử còn lại vẫn có thể chứa dữ liệu riêng tư và vẫn được Advisor nhìn thấy.

## 11. Kiểm chứng thứ tự Advisor mà không phụ thuộc văn bản do model sinh

Một mô hình sinh ngôn ngữ có thể trả câu chữ khác nhau giữa các lần thử. Để kiểm tra **thứ tự nextCall**, nên dùng một model giả lập có phản hồi xác định hoặc kiểm tra ở mức unit test của Advisor Chain.

### 11.1. Ghi nhận trình tự vào một list

Ví dụ một Advisor quan sát đơn giản:

~~~java
import java.util.List;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class OrderProbeAdvisor implements CallAdvisor {

    private final String name;
    private final int order;
    private final List<String> events;

    public OrderProbeAdvisor(
            String name, int order, List<String> events) {
        this.name = name;
        this.order = order;
        this.events = events;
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
            ChatClientRequest request,
            CallAdvisorChain chain) {

        events.add(name + ":before");
        ChatClientResponse response = chain.nextCall(request);
        events.add(name + ":after");
        return response;
    }
}
~~~

Khi gắn hai Advisor với **order 10** và **order 20**, chỉ một lần gọi đi hết chuỗi sẽ tạo danh sách kỳ vọng:

~~~text
A:before
B:before
B:after
A:after
~~~

Nếu có Advisor khác được đăng ký, danh sách này mô tả **thứ tự tương đối** giữa A/B; model và các thành phần khác có thể thực hiện ở giữa. Với request đồng thời, không dùng một ArrayList chung không có đồng bộ để khẳng định thứ tự toàn cục giữa nhiều request; hãy ghi theo request ID hoặc dùng cấu trúc phù hợp.

### 11.2. Kiểm tra nhánh stream

Với StreamAdvisor, cần kiểm tra ba kịch bản:

1. Subscriber đọc đủ stream: **nextStream** được gọi và các chunk truyền đến caller, sau đó phát tín hiệu hoàn tất.
2. Downstream phát lỗi: Advisor quan sát lỗi và truyền trạng thái phù hợp, không nuốt lỗi ngoài chủ đích.
3. Subscriber hủy sớm: **doFinally** nhận signal cancel, pipeline không tạo subscription phụ.

Một kiểm thử reactive có thể dùng **StepVerifier** và Publisher giả lập để tạo các tín hiệu xác định; không cần gọi mô hình thật để kiểm tra cơ chế chuyển tiếp. Khi ứng dụng có memory hoặc tool calls, bổ sung kiểm thử tích hợp tại phiên bản Spring AI đang dùng.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Request không tới mô hình | Advisor quên gọi **nextCall** hoặc **nextStream** | Kiểm tra nhánh thực thi và điểm dừng có chủ ý |
| Có nhiều lời gọi mô hình cho một yêu cầu | Gọi **nextCall** lặp hoặc subscribe stream nhiều lần | Giữ một lần chuyển tiếp, kiểm soát retry và subscription |
| Dùng stream nhưng Advisor không chạy | Custom Advisor chỉ implement **CallAdvisor** | Implement thêm **StreamAdvisor** cho đường **stream()** |
| Thứ tự log ngược dự đoán | Response quay ngược theo stack | Vẽ rõ before/after theo **getOrder()** |
| Hai Advisor chạy thứ tự không ổn định | Cùng giá trị **getOrder()** | Dùng order phân biệt khi cần kiểm soát |
| Stream bị chậm hoặc treo | Gọi **block()** hoặc thực hiện I/O blocking trong operator | Dùng API non-blocking hay scheduler thích hợp |
| Không thấy log cuối khi người dùng hủy stream | Chỉ ghi trong **doOnComplete** | Dùng **doFinally** để quan sát cancel/error/complete |
| Lịch sử ChatMemory không được cập nhật | Advisor memory không chạy, thiếu conversation ID hoặc stream chưa hoàn tất | Kiểm tra cấu hình Advisor, ID và lifecycle |
| Message được lưu hai lần | Custom Advisor/Service ghi trùng với memory advisor | Xác định một điểm sở hữu ghi và idempotency |
| Dữ liệu nhạy cảm xuất hiện trong log | Log nguyên request hoặc response chứa prompt/history | Chuyển sang metric và metadata tối thiểu |
| Kết quả tool call không có trong audit | Advisor đứng ngoài tool loop hoặc framework không đưa message trung gian qua nơi đó | Xác minh order và cơ chế audit theo phiên bản |

## 13. Bài thực hành

### Bài 1 — Dự đoán thứ tự chain

Cho ba Advisor **A(order=5)**, **B(order=10)** và **C(order=30)**, đều gọi **nextCall(request)** đúng một lần và ghi sự kiện **before/after**.

Hãy viết thứ tự sự kiện trước và sau khi ChatModel trả về. Sau đó thay order của C thành 1 và dự đoán lại. Giải thích vì sao **đảo thứ tự Advisor** có thể làm thay đổi dữ liệu mà mỗi Advisor nhìn thấy.

**Đáp án kiểm tra:** với order ban đầu, request đi A → B → C → model; response về C → B → A. Khi C có order 1, C đứng ngoài A và B.

### Bài 2 — Xây một CallAdvisor

Tạo class **DurationCallAdvisor** implement CallAdvisor, đặt getOrder() bằng 100, đo thời gian từ trước khi gọi **nextCall** đến sau khi phản hồi trở về. Ghi thời gian ngay cả khi downstream ném exception.

**Tiêu chí đạt:** mọi đường đi đều ghi metric phù hợp, không lộ prompt, ngoại lệ tiếp tục được truyền lên caller.

### Bài 3 — Xây StreamAdvisor tương ứng

Tạo **DurationStreamAdvisor** implement StreamAdvisor, dùng **Flux.defer**, **nextStream**, **doOnNext** và **doFinally**. Viết kiểm thử cho hoàn tất thành công, lỗi và cancellation.

**Tiêu chí đạt:** không sử dụng **block()** hoặc tự **subscribe()** trong Advisor; số lần gọi downstream được kiểm soát.

### Bài 4 — Thêm MessageChatMemoryAdvisor

Tạo ChatMemory có maxMessages = 6; đăng ký MessageChatMemoryAdvisor cùng một custom logging Advisor. Gửi hai câu trong cùng conversation ID, rồi đổi ID. Quan sát lịch sử theo từng ID và order các Advisor.

**Tiêu chí đạt:** hội thoại khác ID không trộn lịch sử; Advisor tùy biến không chặn chuỗi và không ghi trùng message.

### Bài 5 — Phân tích yêu cầu sử dụng công cụ

Giả sử một request gọi công cụ hai lần trước phản hồi cuối cùng. Hãy xác định custom Advisor cần đứng **trong hay ngoài** ToolCallingAdvisor để đo mỗi vòng gọi công cụ. Nêu những dữ liệu không nên ghi log và những điểm cần xác minh bằng kiểm thử.

**Tiêu chí đạt:** phân biệt được số lần gọi model/tool trong một lượt với số lần người dùng gửi request.

## 14. Câu hỏi tự kiểm tra

1. **nextCall** và **nextStream** khác nhau về kiểu trả về và thời điểm thực thi như thế nào?
2. Vì sao **CallAdvisorChain** không thể thay thế tùy ý cho **StreamAdvisorChain**?
3. Advisor với getOrder() = 10 chạy ở đâu so với Advisor getOrder() = 20?
4. Vì sao Advisor đầu tiên nhận request cũng thường là Advisor cuối cùng nhận response?
5. Điều gì xảy ra nếu một Advisor không gọi tiếp phần tử tiếp theo?
6. Tại sao gọi nextCall nhiều lần có thể gây lỗi về chi phí và tính nhất quán?
7. Vì sao tránh **block()** và **subscribe()** bên trong StreamAdvisor?
8. **doFinally** cho biết điều gì mà **doOnComplete** không bao quát?
9. Khi có ChatMemory và Vector Store, vì sao thứ tự Advisor quan trọng?
10. Làm sao kiểm tra thứ tự thực thi mà không cần dựa vào phản hồi ngẫu nhiên của mô hình?
11. Vì sao việc log toàn bộ ChatClientRequest và ChatClientResponse có nguy cơ lộ dữ liệu?
12. Tại sao vị trí Advisor so với tool-call loop ảnh hưởng thông tin quan sát được?

## 15. Tổng kết

Trong chuỗi Advisor của Spring AI, **nextCall(request)** chuyển yêu cầu đồng bộ tới phần tử kế tiếp và trả về một **ChatClientResponse**; **nextStream(request)** chuyển yêu cầu streaming và trả về **Flux<ChatClientResponse>**. Hai phương thức là điểm nối quan trọng để custom Advisor tham gia luồng xử lý ChatClient. Với nhiều Advisor, **getOrder() nhỏ chạy trước ở chiều request** và phản hồi trở về theo **thứ tự ngược**.

Khi viết Advisor, hãy quyết định rõ **trước khi chuyển tiếp cần làm gì, có biến đổi request hay không và xử lý response như thế nào**. Trong nhánh stream, xử lý tín hiệu complete/error/cancel bằng các Reactor operator phù hợp, giữ lazy subscription và tránh blocking. Khi ghép với ChatMemory, repository, Vector Store và tool calling, kiểm tra order và tác động side effect để bảo đảm đúng ngữ cảnh, quyền truy cập, tính nhất quán và chi phí.

### Tài liệu tham khảo

- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): giao diện CallAdvisor, StreamAdvisor, nextCall, nextStream và getOrder.
- [Spring AI 2.0 Reference — Advisors API](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html): mô hình chuỗi và các ví dụ implementation.
- [Spring AI Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): ảnh hưởng của vị trí Advisor trong vòng gọi công cụ.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): khai báo Advisor trong ChatClient và phương thức call/stream.
