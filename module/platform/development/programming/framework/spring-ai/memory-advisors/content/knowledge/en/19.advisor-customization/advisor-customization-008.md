# Xử lý lỗi và giải phóng tài nguyên trong Advisor tùy biến

Khi phát triển `ChatClient` trong Spring AI, một `Advisor` tùy biến có thể kiểm tra quyền truy cập hội thoại, bổ sung lịch sử từ `ChatMemory`, gọi `VectorStore`, đo chi phí hoặc ngăn request không hợp lệ. Nhưng điều gì xảy ra nếu **mô hình lỗi ở giữa phản hồi, database không ghi được, người dùng hủy stream, hoặc một công cụ đã thực hiện tác vụ rồi kết nối bị ngắt**?

Một implementation hoạt động đúng ở trường hợp thành công vẫn có thể làm **rò tài nguyên**, giữ khóa conversation mãi mãi, lưu nửa lời đáp như một kết quả hoàn chỉnh, hoặc âm thầm gọi mô hình lần thứ hai khi retry. Vì vậy, xử lý lỗi và dọn tài nguyên là một phần của **hợp đồng vòng đời Advisor**, không chỉ là thêm `try/catch` vào cuối method.

Bài học thuộc chương **Tùy biến Advisor** của module **SPRING_AI_MEMORY_ADVISORS**. Ta sẽ so sánh `BaseAdvisor`, `CallAdvisor` và `StreamAdvisor`, thực hành `try-with-resources` và Reactor `Flux.usingWhen`, phân loại lỗi, đo trạng thái hoàn tất/hủy, kiểm soát side effect của memory/RAG/tools, và thiết kế bộ test bảo đảm tài nguyên được nhả ở đúng phạm vi.

> **Phiên bản:** các ví dụ sử dụng API `ChatClientRequest`, `ChatClientResponse` và Advisor chain của Spring AI **2.1.0**. Các chỉ dẫn về `Flux` dựa trên Reactor. Nhóm `ChatMemory`/`MessageChatMemoryAdvisor` đã deprecated từ Spring AI 2.1.0 và được định hướng thay bằng **Session Memory**, nhưng nguyên tắc tài nguyên và lỗi vẫn áp dụng. Code service mang tên `PermitService`, `Metrics` hay `ConversationAccessService` trong bài là **abstraction của ứng dụng**, không phải lớp có sẵn trong Spring AI.

## 1. Hiểu đúng “một Advisor hoàn tất” nghĩa là gì

Một lời gọi thông thường có các giai đoạn:

```mermaid
flowchart LR
    A["Controller + xác thực"] --> B["Advisor ngoài: before"]
    B --> C["Memory / RAG / Tool Advisor"]
    C --> D["ChatModel / provider"]
    D --> E["Response đi ngược chain"]
    E --> F["Advisor ngoài: after"]
    F --> G["Trả kết quả tới caller"]
```

Nhưng ở đường lỗi, không phải mọi ô trên đều chạy. Ví dụ `before` ném exception thì `after` có thể không được gọi; provider lỗi thì response bình thường không xuất hiện; client hủy streaming thì không có `onComplete`.

| Sự kiện | Ý nghĩa chắc chắn | Không nên suy diễn |
| --- | --- | --- |
| `before(...)` chạy | Advisor bắt đầu xử lý request. | Model đã được gọi hoặc đã có phản hồi. |
| `chain.nextCall(request)` trả về | Phần còn lại của chain trả một `ChatClientResponse` ở chế độ đồng bộ. | Tất cả kho/audit ngoài chain đã commit. |
| `after(...)` chạy | Advisor đang xử lý response theo đường hợp lệ của `BaseAdvisor`. | Không có lỗi nào từng xảy ra ở tool/repository, hoặc browser đã nhận kết quả. |
| `Flux.onNext` | Một phần tử đã đi qua publisher tại vị trí quan sát. | Browser đã hiển thị hoặc assistant đã lưu. |
| `Flux.onComplete` | Publisher kết thúc thành công tại vị trí quan sát. | Mọi cleanup bất đồng bộ ở hệ thống khác đã xong. |
| `Flux.onError` | Chuỗi kết thúc bằng lỗi. | Không có side effect nào đã commit trước đó. |
| `Flux.CANCEL` | Subscriber đã hủy subscription. | Model, tool và mọi thao tác backend chắc chắn đã ngừng ngay. |

**Kết luận:** cần phân biệt **request được nhận**, **model sinh xong**, **dữ liệu memory được lưu**, **client nhận kết quả** và **tài nguyên được nhả**. Đây là các trạng thái khác nhau.

## 2. Inventory tài nguyên trước khi viết code

Không phải đối tượng nào xuất hiện trong Advisor cũng nên được `close()`.

| Loại tài nguyên | Phạm vi sở hữu phổ biến | Ai đóng hoặc giải phóng? |
| --- | --- | --- |
| `ChatModel`, `ChatClient`, `VectorStore` bean | Toàn ứng dụng; nhiều request dùng chung. | Spring container / cấu hình bean lifecycle; **không đóng mỗi request**. |
| `DataSource`, HTTP connection pool, embedding client | Dùng chung toàn ứng dụng. | Framework/pool quản lý vòng đời. |
| JDBC `Connection`/`ResultSet` được mượn trực tiếp | Một thao tác DB riêng. | Service/repository; `try-with-resources` hoặc Spring transaction. |
| File tạm, stream đọc file, cursor, file descriptor | Một request/attempt. | Component đã tạo và sở hữu nó. |
| Semaphore permit, lock, slot quota in-flight | Một request/subscription hoặc một phần critical section. | Bên acquire phải release ở cả thành công/lỗi/hủy. |
| Subscription Reactor, task timeout | Một stream/attempt. | Reactive lifecycle/cancellation; kiểm tra release riêng. |
| Bản ghi memory/history đã commit | Dữ liệu bền vững, không phải tài nguyên RAM tạm. | Workflow retention/delete; không “close” bằng `finally`. |
| Scheduler `Schedulers.boundedElastic()` dùng chung | Scheduler được Reactor quản lý. | Không gọi `dispose()` sau từng stream. |
| Scheduler được ứng dụng tự tạo | Theo scope khai báo của ứng dụng. | Chủ sở hữu scheduler, thường khi bean shutdown. |

Một lỗi dễ gặp là tạo `ChatClient`/HTTP client mới trong `adviseCall` và cố đóng nó ở cuối method. Thông thường hãy **inject bean đã cấu hình**, tận dụng connection pool, để Spring quản lý shutdown. Chỉ tự đóng tài nguyên **thực sự được tạo hoặc mượn có ownership riêng**.

### Ba câu hỏi quyết định cleanup

1. **Ai sở hữu?** Nếu service trả về `AutoCloseable` do caller phải đóng, Advisor có trách nhiệm đó. Nếu service tự quản lý transaction/pool, không đóng lại ở Advisor.
2. **Tồn tại đến lúc nào?** Trong `.call()` là trước khi method trả về; trong `.stream()` thường phải đến khi subscription **complete/error/cancel**, không phải khi method trả `Flux`.
3. **Cleanup có thể lỗi hay block?** Nếu có, phải chọn đúng cơ chế, scheduler, log/metric và chính sách khi cleanup thất bại.

## 3. Phân loại lỗi trước khi chọn catch, fallback hoặc retry

| Nhóm lỗi | Ví dụ | Cách xử lý ưu tiên | Có nên retry toàn lời gọi? |
| --- | --- | --- | --- |
| Input không hợp lệ | `conversationId` rỗng, tham số `topK` âm. | Từ chối sớm, trả lỗi nghiệp vụ an toàn. | **Không**. |
| Không đủ quyền | User A yêu cầu history/tài liệu tenant B. | Fail closed trước memory/RAG/tool; audit metadata tối thiểu. | **Không**. |
| Hết ngân sách | Context quá dài, quota request đã đạt. | Giảm context theo chính sách hoặc từ chối rõ ràng. | Không retry cùng payload. |
| Transient I/O | Timeout khi tìm tài liệu công khai, kết nối DB tạm lỗi. | Giới hạn thời gian, retry **đúng thao tác an toàn**, quan sát. | Có điều kiện nếu thao tác idempotent. |
| Model/provider | Rate limit, service unavailable, lỗi model. | Propagate/mapping hợp lệ, giới hạn retry và chi phí. | Chỉ khi chưa tạo side effect hoặc có idempotency. |
| Tool thực hiện tác vụ rồi response lỗi | Đã gửi email/thay đổi đơn hàng nhưng phản hồi bị ngắt. | Tra cứu trạng thái nghiệp vụ bằng idempotency key. | **Không** tự gọi lại tool. |
| Lưu history thất bại | Repository thêm user nhưng không lưu assistant; Session event write lỗi. | Ghi trạng thái không chắc chắn, đồng bộ/khôi phục có kiểm soát. | Không giả định toàn bộ transaction đã rollback. |
| Stream bị cancel | Browser đóng tab, `take(n)` hủy upstream. | Nhả tài nguyên, ghi metric `CANCEL`, xử lý response partial. | Không khởi động lại stream tự động. |
| Cleanup thất bại | `close()` lỗi, hủy giao dịch lỗi. | Ghi nhận, giữ nguyên nguyên nhân chính khi có thể, tạo cảnh báo vận hành. | Chỉ retry cleanup nếu được thiết kế an toàn. |

Không dùng một `catch (Exception e) { return "Thử lại sau"; }` duy nhất cho mọi trường hợp. Cách đó che mất lỗi phân quyền, biến lỗi lưu memory thành thành công giả và khiến caller không thể phân biệt tình huống đã được commit hay chưa.

## 4. Chọn đúng điểm xử lý: service, Advisor hay repository?

**Không phải mọi lỗi trong quá trình chat đều nên được bắt tại Advisor.**

| Điểm | Nhiệm vụ thích hợp |
| --- | --- |
| Controller/Spring Security | Xác thực principal, xác định tenant, kiểm tra input và request ID. |
| Service nghiệp vụ | ACL, quota, quản lý conversation/session, idempotency và transaction. |
| Custom Advisor | Áp chính sách xuyên các lời gọi `ChatClient`, tăng observability, kiểm tra context, giới hạn việc gọi downstream. |
| Memory/Session repository | Giao dịch và tính nhất quán của thao tác lưu/truy xuất message. |
| RAG retrieval service | Enforce metadata/ACL filter, timeout và lỗi vector backend. |
| Tool service | Xác nhận quyền, kiểm tra tham số, idempotency cho side effect. |
| HTTP/SSE gateway/client | Gửi tín hiệu hoàn tất/lỗi, phát lại event theo request ID nếu được thiết kế. |

Ví dụ, nếu `VectorStore` không tìm được tài liệu vì timeout, một **RAG tùy chọn** có thể cho phép trả lời không có tài liệu và gắn nhãn thiếu căn cứ, nếu chính sách sản phẩm cho phép. Nhưng **không bao giờ** biến lỗi lọc tenant thành tìm kiếm không filter để “có câu trả lời”.

Advisor phù hợp để **điều phối** những quyết định đó; việc đóng `Connection` thuộc repository nên để repository xử lý, thay vì rải cleanup ở nhiều Advisor.

## 5. Ba interface ảnh hưởng trực tiếp đến đường lỗi

Spring AI 2.1 cung cấp ba lựa chọn quen thuộc:

| Interface | Hành vi | Liên quan đến xử lý lỗi |
| --- | --- | --- |
| `BaseAdvisor` | Tự điều phối `before(request, chain)`, `after(response, chain)` và hỗ trợ `call/stream`. | Tiện để biến đổi request/response **thành công**; `after` không thay `finally`. |
| `CallAdvisor` | Tự gọi `chain.nextCall(request)`, có thể short-circuit hoặc điều phối nhiều lời gọi. | Có thể bọc downstream bằng `try/catch/finally` / `try-with-resources`. |
| `StreamAdvisor` | Trả `Flux<ChatClientResponse>` từ `chain.nextStream(request)`. | Dùng `doOnError`, `doFinally`, `using` hoặc `usingWhen` theo **subscription**. |

`BaseAdvisor` trong đường streaming chạy `before(...)` trên scheduler do `getScheduler()` quy định (mặc định bounded elastic). `after(...)` chỉ chạy trên chunk chứa **finish reason**, thường là cuối stream. Khi upstream lỗi, bị cancel hoặc không có finish reason như dự kiến, `after` **không phải callback cleanup đáng tin cậy**.

Một thiết kế sai:

```java
// Phản ví dụ: không sở hữu tài nguyên theo vòng đời stream.
@Override
public ChatClientRequest before(ChatClientRequest req, AdvisorChain chain) {
    this.permit = permits.acquire(); // field dùng chung, sai cả concurrency
    return req;
}

@Override
public ChatClientResponse after(ChatClientResponse res, AdvisorChain chain) {
    this.permit.close(); // có thể không được gọi khi stream lỗi/cancel
    return res;
}
```

Ngoài chuyện `after` bị bỏ qua, bean Advisor thường dùng chung giữa các request, nên field `permit` có thể bị request khác ghi đè. Hãy thiết kế **tài nguyên theo lần gọi/subscription**, không theo instance Advisor.

## 6. Đường đồng bộ: try-with-resources quanh nextCall

Khi tài nguyên phải sống trong toàn bộ một `.call()`, `try-with-resources` của Java là lựa chọn tự nhiên.

Giả sử ứng dụng có một dịch vụ cấp permit để giới hạn **một lượt ChatClient cho mỗi conversation**. Các interface sau do ứng dụng tự định nghĩa:

```java
// Hai interface đặt trong các file Java thích hợp của ứng dụng.
public interface CallPermit extends AutoCloseable {
    @Override
    void close(); // Override bỏ checked Exception.
}

public interface PermitService {
    // Kiểm tra ACL và acquisition tại đây, có thể ném lỗi.
    CallPermit acquire(String conversationId);
}
```

Custom `CallAdvisor`:

```java
import java.util.Objects;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.core.Ordered;

public final class PerConversationPermitCallAdvisor implements CallAdvisor {

    private final PermitService permitService;

    public PerConversationPermitCallAdvisor(PermitService permitService) {
        this.permitService = permitService;
    }

    @Override
    public String getName() {
        return "PerConversationPermitCallAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        String id = Objects.requireNonNull(
                (String) request.context().get(MemoryAdvisor.CONVERSATION_ID),
                "Thiếu conversationId");

        try (CallPermit permit = permitService.acquire(id)) {
            // Chỉ khi downstream hoàn tất hoặc ném lỗi, scope mới kết thúc.
            return chain.nextCall(request);
        }
    }
}
```

**Điều được bảo đảm bởi Java:** nếu `acquire` trả về một permit, `close()` sẽ được gọi khi rời block, dù downstream trả về hay ném exception. Nếu cả lời gọi chính và `close()` cùng ném lỗi, `try-with-resources` ưu tiên lỗi chính và đưa lỗi đóng vào `suppressed exceptions`. Vì thế không cần tự viết `finally` dài và dễ sai.

**Điều chưa được bảo đảm:**

- Nếu một tool đã cập nhật database hoặc gửi email trước khi downstream lỗi, `close()` permit **không rollback** side effect đó.
- Nếu `acquire` thất bại trước khi trả permit, chưa có permit để đóng; implementation `PermitService` phải tự xử lý việc acquire thất bại nửa chừng.
- Nếu `chain.nextCall` phát sinh luồng phụ/async work vượt khỏi lời gọi, permit có thể được nhả khi method trả về dù công việc phụ vẫn chạy. Scope cần khớp vòng đời thật.
- `CallAdvisor` ở trên chỉ hỗ trợ **`.call()`**, không tự bảo vệ `.stream()`.

Tránh khóa global không có giới hạn thời gian. Một request bị treo hoặc exception bất ngờ không nên giữ permit mãi mãi. `PermitService` cần timeout, metrics và nếu khóa phân tán thì cơ chế lease expiration/fencing token theo kiến trúc của backend.

## 7. Đừng chuyển lỗi gốc thành “thành công” giả

Một custom Advisor có thể thêm quan sát lỗi mà vẫn giữ exception cho caller xử lý:

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request, CallAdvisorChain chain) {

    try {
        return chain.nextCall(request);
    }
    catch (RuntimeException ex) {
        metrics.countFailure("chatclient", classify(ex));
        // Không ghi raw prompt, API key, token xác thực hay plaintext memory.
        throw ex;
    }
}
```

`metrics` và `classify` là các thành phần của ứng dụng. Nếu muốn chuyển thành lỗi nghiệp vụ có mã ổn định, có thể bọc exception và giữ `cause`, nhưng **không** để response HTTP lộ stack trace hoặc nội dung nhạy cảm.

```java
// Chỉ minh họa mapping một lỗi đã xác định.
catch (TransientBackendException ex) {
    throw new ChatBackendUnavailableException(
            "Hệ thống lưu trữ tạm thời không sẵn sàng", ex);
}
```

Hai exception ở ví dụ trên là **loại nghiệp vụ tự định nghĩa**, không phải class mặc định Spring AI. Chỉ retry lỗi tạm thời khi thao tác an toàn và trạng thái commit đã rõ. Lỗi `SecurityException` hoặc lỗi validation phải được trả về đúng nhóm, không gắn nhãn `5xx` tùy tiện.

### Nếu muốn trả lời từ chối thay vì ném exception?

`CallAdvisor` có thể **không gọi `nextCall`**, và trả một `ChatClientResponse` chứa `GuardrailRefusal.generation(...)`. Đó là đường xử lý **refusal có chủ đích** cho một policy cho phép từ chối bằng câu trả lời, khác với lỗi mất kết nối/ghi database.

Không dùng refusal để che lỗi quyền dữ liệu hoặc sự cố integrity. Với yêu cầu trái quyền, service nên từ chối ở boundary bảo mật **trước khi** bất cứ Advisor memory/RAG nào có thể đọc dữ liệu.

## 8. Đường streaming: tạo Flux chưa đồng nghĩa tài nguyên đã được dùng

`ChatClient.prompt().stream().content()` trả về một `Flux<String>`, còn `StreamAdvisor.adviseStream(...)` trả `Flux<ChatClientResponse>`. Một `Flux` thường **lười thực thi (cold)**: phần lớn công việc chỉ diễn ra khi có subscriber.

Nếu tạo permit **trước khi** trả `Flux`:

```java
// PHẢN VÍ DỤ:
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    CallPermit permit = permits.acquire(id);
    Flux<ChatClientResponse> result = chain.nextStream(request);
    permit.close();
    return result; // permit bị đóng trước khi stream phát chunk!
}
```

Tệ hơn, nếu không ai subscribe, việc acquire có thể đã xảy ra dù model chưa được gọi. Nếu có nhiều subscriber, một permit duy nhất có thể bị chia sẻ sai.

**Nguyên tắc:** tài nguyên thuộc stream phải được **acquire theo subscription** và giải phóng khi subscription **hoàn tất, lỗi hoặc bị hủy**.

```mermaid
sequenceDiagram
    participant UI as Subscriber
    participant Adv as StreamAdvisor
    participant P as Permit / Resource
    participant Down as Next stream
    UI->>Adv: subscribe()
    Adv->>P: acquire resource
    Adv->>Down: chain.nextStream(request)
    loop onNext
        Down-->>UI: ChatClientResponse chunk
    end
    alt Hoàn tất
        Down-->>Adv: onComplete
        Adv->>P: cleanup
    else Lỗi
        Down-->>Adv: onError
        Adv->>P: cleanup
    else Client hủy
        UI->>Adv: cancel
        Adv->>P: cleanup
    end
```

Sơ đồ biểu diễn **vòng đời một subscription trong cùng tiến trình còn hoạt động**, không cam kết cleanup vẫn chạy nếu máy bị kill, JVM crash hoặc hạ tầng gặp sự cố nghiêm trọng.

## 9. Quan sát terminal signal bằng doOnError và doFinally

Nếu chỉ cần **metric nhẹ** mà không có tài nguyên bất đồng bộ cần chờ release, `doFinally` rất phù hợp.

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class StreamLifecycleMetricsAdvisor implements StreamAdvisor {

    private final StreamMetrics metrics;

    public StreamLifecycleMetricsAdvisor(StreamMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "StreamLifecycleMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 110;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            long started = System.nanoTime(); // mỗi subscription một biến
            return chain.nextStream(request)
                    .doOnNext(chunk -> metrics.countChunk())
                    .doOnError(error -> metrics.countFailure(classify(error)))
                    .doFinally(signal -> metrics.recordEnd(
                            signal.name(), System.nanoTime() - started));
        });
    }
}
```

`StreamMetrics` và `classify(...)` là API nghiệp vụ do ứng dụng tự xây. Chúng phải **nhanh, thread-safe và không log raw output**. `Flux.defer` đặt `started` trong scope của **mỗi subscription**, không lưu ở field singleton.

| Reactor operator | Khi nào chạy | Có phù hợp cho cleanup? |
| --- | --- | --- |
| `doOnNext` | Mỗi chunk qua vị trí operator. | Không; chunk không phải terminal signal. |
| `doOnComplete` | Chuỗi hoàn tất bình thường. | Không đủ vì bỏ qua error/cancel. |
| `doOnError` | Một lỗi đi qua. | Để đo lỗi; không tự chặn/khôi phục lỗi. |
| `doOnCancel` | Subscriber hủy upstream. | Tín hiệu quan sát cancel; cleanup vẫn cần ownership rõ. |
| `doFinally` | Complete, error hoặc cancel. | Tốt cho metric/cleanup đồng bộ nhỏ, **không await I/O async**. |
| `onErrorResume` | Chuyển đường lỗi sang publisher fallback. | Không phải cleanup; có thể che lỗi thật. |
| `Flux.using` | Tạo resource cho subscriber và cleanup đồng bộ. | Phù hợp với resource có `close()` nhanh. |
| `Flux.usingWhen` | Tạo resource/cleanup bằng publisher, hỗ trợ ba đường terminal. | Phù hợp cho I/O hoặc cleanup bất đồng bộ. |

`doFinally` là callback sau termination tại vị trí operator; nó không phải một transaction coordinator. Nếu code cần **chờ xác nhận release** trước khi báo request thành công, hãy dùng một publisher cleanup được quản lý bởi `usingWhen` hoặc giao dịch cụ thể thay vì một `doFinally` chứa lời gọi bất đồng bộ fire-and-forget.

## 10. Flux.using cho tài nguyên đồng bộ nhẹ

Một permit có `close()` nhanh, không block và không làm I/O có thể dùng `Flux.using`:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {

    String id = requiredConversationId(request);

    return Flux.using(
            () -> permitService.acquireFast(id),   // cấp permit theo subscribe
            permit -> chain.nextStream(request),    // stream còn sống khi permit tồn tại
            CallPermit::close                       // complete/error/cancel
    );
}
```

`requiredConversationId(...)` và `acquireFast` là helper tự triển khai; **`acquireFast` phải thực sự không block** nếu đoạn này chạy trên event-loop. Nếu `acquire` phải gọi JDBC, Redis, khóa phân tán hoặc chờ semaphore, chuyển sang `usingWhen` và scheduler phù hợp.

Ưu điểm:

- Mỗi subscription có resource riêng.
- Khi publisher nguồn kết thúc hoặc bị cancel, cleanup chạy.
- `chain.nextStream(request)` được gọi trong scope đã cấp permit.
- Không cần lưu permit vào state của singleton Advisor.

**Không nên** đặt resource acquisition ở constructor của Advisor, `defaultAdvisors` builder hoặc ở method tạo `Flux` nếu nó thuộc mỗi lần thực thi. Những nơi đó không khớp vòng đời subscription.

## 11. Flux.usingWhen cho acquisition và cleanup bất đồng bộ

Với một `PermitService.acquire(...)` có thể block (ví dụ Redis lock hoặc database), ứng dụng có thể chuyển thao tác này sang `Schedulers.boundedElastic()`. `Flux.usingWhen` có overload riêng cho **cleanup khi hoàn tất**, **cleanup khi lỗi** và **cleanup khi cancel**.

Giả định hai abstraction tự viết:

```java
// Định nghĩa trong các file Java của ứng dụng:
public interface CallPermit {
    void release(); // có thể chạm hệ thống ngoài
}

public interface PermitService {
    CallPermit acquireBlocking(String conversationId);
}
```

Ví dụ một custom `StreamAdvisor`:

```java
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class StreamPermitAdvisor implements StreamAdvisor {

    private final PermitService permits;

    public StreamPermitAdvisor(PermitService permits) {
        this.permits = permits;
    }

    @Override
    public String getName() {
        return "StreamPermitAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        String id = (String) request.context()
                .get(MemoryAdvisor.CONVERSATION_ID);
        if (id == null || id.isBlank()) {
            return Flux.error(new IllegalArgumentException(
                    "Thiếu conversationId"));
        }

        // Mỗi subscriber lấy permit mới; không chặn event-loop.
        Mono<CallPermit> acquire = Mono.fromCallable(
                () -> permits.acquireBlocking(id))
                .subscribeOn(Schedulers.boundedElastic());

        return Flux.usingWhen(
                acquire,
                permit -> chain.nextStream(request),
                permit -> cleanup(permit),              // complete
                (permit, error) -> cleanup(permit),     // error
                permit -> cleanup(permit)               // cancel
        );
    }

    private Mono<Void> cleanup(CallPermit permit) {
        return Mono.fromRunnable(permit::release)
                .subscribeOn(Schedulers.boundedElastic())
                .then();
    }
}
```

Trong code trên, `Mono.fromCallable` chạy khi có subscribe, còn `Mono.fromRunnable` thực thi cleanup khi `usingWhen` đăng ký cleanup publisher. `Schedulers.boundedElastic()` xử lý đoạn blocking và tránh giữ luồng phát chunk.

**Lưu ý ownership:** hai interface `CallPermit` ở ví dụ `try-with-resources` và ví dụ `usingWhen` minh họa **hai kiểu API thay thế**, không yêu cầu định nghĩa đồng thời hai interface trùng tên trong cùng package. Trong dự án thật, dùng một abstraction duy nhất, ví dụ `PermitLease extends AutoCloseable` với `close()` được triển khai theo hợp đồng đã chọn.

### Cleanup lỗi ảnh hưởng kết quả ra sao?

Khác `doFinally` vốn là side effect, `usingWhen` **chờ publisher cleanup** trước khi chuyển một số tín hiệu terminal xuống downstream. Nếu cleanup itself bị lỗi, lỗi cleanup có thể thay thế hoặc bổ sung trạng thái lỗi nguồn, tùy overload và đường kết thúc.

Vì vậy:

- Giới hạn thời gian cleanup nếu backend có thể treo; bảo vệ không giữ request vô hạn.
- Ghi metric riêng `resource.cleanup.failure` và tạo cảnh báo.
- Không log khóa, token, prompt, contents của memory để debug.
- Với lỗi nguồn trước đó, giữ được cause/suppressed exception trong telemetry nội bộ nếu có thể; không trả raw exception message cho user.
- Viết cleanup theo hướng **idempotent** khi có thể, để retry khôi phục trạng thái mà không gây hại.

Không tuyên bố `usingWhen` sẽ “đảm bảo 100% close ngay cả khi JVM chết”; trong tình huống crash cần thêm **lease TTL/expiration** hoặc cơ chế sửa trạng thái khi khởi động lại.

## 12. Dùng Reactor operator đúng để không nuốt lỗi

Các toán tử xử lý lỗi có khác biệt quan trọng:

```java
Flux<ChatClientResponse> original = chain.nextStream(request);

// Quan sát lỗi rồi chuyển tiếp lỗi:
Flux<ChatClientResponse> observed = original
        .doOnError(ex -> metrics.recordFailure(classify(ex)));
```

`doOnError` **không** biến lỗi thành thành công. Nếu cần map một lỗi backend đã nhận biết:

```java
Flux<ChatClientResponse> mapped = original
        .onErrorMap(
                KnownBackendTimeout.class,
                ex -> new ChatDependencyUnavailableException(
                        "Backend tạm thời không sẵn sàng", ex));
```

Hai loại exception minh họa là **class tự định nghĩa của ứng dụng**, cần import/triển khai trong project thật. Chỉ map lỗi đã nhận biết và giữ nguyên cause.

Cẩn thận với:

```java
// Phản ví dụ: mọi lỗi trở thành hoàn tất bình thường.
Flux<ChatClientResponse> dangerous = original.onErrorComplete();
```

Nếu đặt `onErrorComplete` **bên trong** memory Advisor hoặc trước điểm tổng hợp assistant, một stream lỗi giữa chừng có thể trông như **hoàn tất bình thường**; logic lưu/quan sát có thể diễn giải sai. `onErrorResume` cũng tạo publisher fallback mới, chứ không “hồi sinh” stream nguồn đã lỗi.

Nếu giao diện cần thông báo thất bại sau khi đã nhận vài delta, thường nên trả **một sự kiện lỗi riêng ở tầng HTTP/SSE** với trạng thái nghiệp vụ, không biến các delta dở dang thành `AssistantMessage` hoàn chỉnh trong `ChatMemory`.

## 13. Timeout, retry và cancellation: ai đang được hủy?

Một request có thể timeout ở nhiều tầng: HTTP gateway, WebFlux, Vector Store, embedding client, ChatModel provider, tool service hoặc repository. Vì chúng có vòng đời riêng, **timeout bên ngoài không chắc đã hủy ngay tác vụ bên trong**.

```mermaid
flowchart TD
    I["Stream / model call"] --> T{"Kết thúc bằng gì?"}
    T -- "Complete" --> C["Cleanup + commit theo policy"]
    T -- "Error" --> E["Cleanup + ghi trạng thái lỗi"]
    T -- "Cancel/timeout" --> X["Cleanup + hủy upstream khi có thể"]
    C --> S["Đối chiếu persistence / metric"]
    E --> S
    X --> S
    S --> R["Caller nhận trạng thái thích hợp"]
```

**Timeout** trên một `Flux` thường có thể dẫn tới cancellation upstream. Nhưng provider đã có thể tạo token hoặc tool đã gửi side effect trước khi hủy. Không dùng “request timeout” làm bằng chứng “chắc chắn không có thay đổi nào”.

### Retry có thể tạo lượt chat trùng

`retry()`/`retryWhen()` trong Reactor hoạt động bằng cách **subscribe lại** upstream. Nếu upstream bao gồm `MessageChatMemoryAdvisor`/`SessionAdvisors`/tool-calling, lần subscribe tiếp theo có thể:

- Ghi `UserMessage` một lần nữa.
- Gọi model và tính phí thêm.
- Chạy tool hoặc ghi session events thêm.
- Cấp/release một permit mới.
- Phát lại các delta mà browser đã thấy, tạo output lặp.

Không đặt `.retry(3)` mù quáng ngoài toàn bộ `ChatClient.stream()`. Chỉ retry **từng thao tác phụ** mà bạn kiểm soát được tính idempotent (ví dụ một truy vấn read-only), hoặc dùng request ID/attempt ID và trạng thái bền vững để quyết định một attempt có thể lặp hay không.

### Cách giữ khóa và trạng thái khi hủy

Khi client hủy trong lúc model đang trả về:

1. `usingWhen` ở ứng dụng còn sống sẽ nhận cancellation để chạy cleanup.
2. Nếu `chain.nextStream(...)` đang làm một I/O bất đồng bộ thật, cancellation có thể đến downstream provider.
3. Nếu bên trong là thao tác blocking không hỗ trợ interruption, nó có thể vẫn chạy và phát side effect dù downstream đã hủy.
4. Trước khi cấp một lượt mới trên cùng `conversationId`, cần biết request cũ đã hoàn tất/được vô hiệu hóa generation nào.
5. Không để cleanup release một khóa quá sớm trong khi một tool cũ vẫn có thể commit. Với tính nhất quán nghiêm ngặt, dùng **fencing token, version/lease và commit validation**.

Một semaphore trong JVM chỉ giới hạn các request đến cùng process; khi scale nhiều instance, cần coordination chung ở database/queue/lock service hoặc thiết kế per-conversation serialization.

## 14. Tác động đến ChatMemory, Session Memory và VectorStore

### ChatMemory API cũ

`MessageChatMemoryAdvisor` có thể ghi `UserMessage` trước khi gọi model, sau đó thêm `AssistantMessage` khi có phản hồi. Với streaming, Advisor tổng hợp các chunk rồi mới lưu assistant. Nếu downstream lỗi/hủy, history có thể **đã có user mà chưa có assistant**.

```text
Memory trước request:       [U1, A1]
Request U2 bắt đầu:         [U1, A1, U2]      (có thể đã lưu)
LLM trả vài chunk rồi lỗi:  [U1, A1, U2]      (chưa có A2 hoàn chỉnh)
Request mới:                phải hiểu U2 là lượt lỗi/dở dang
```

Một custom Advisor có `finally` không thể tự “rollback” các entry đã lưu trong repository khác. Hành vi chính xác còn tùy version, order và callback. Đừng ghi `AssistantMessage` giả “Hoàn tất” để che lỗi.

### Session Memory 2.1

`SessionService` và `SessionRepository` giữ event log append-only; `SessionAdvisors` gồm hai Advisor có nhiệm vụ khác nhau:

- `SessionTurnAdvisor` nằm **ngoài** tool loop; quản lý cả lượt và compaction.
- `SessionMemoryAdvisor` nằm **trong** vòng tool; lưu event của từng model round và thông điệp công cụ.

Vì vậy một custom Advisor đặt **sau** `ToolCallingAdvisor` có thể chạy nhiều lần và phải xử lý cleanup/metrics theo **model round**, không nhầm thành một lượt người dùng. Hướng dẫn Session Memory yêu cầu **mỗi session chỉ có một ChatClient call đang hoạt động tại một thời điểm** để tránh event tool xen kẽ.

**Đừng coi compaction là rollback.** Compaction thay active view nhưng event log vẫn có thể giữ sự kiện cũ; khi cần xóa session hoặc thực hiện erasure, dùng workflow riêng.

### VectorStoreChatMemoryAdvisor và RAG

Một `VectorStoreChatMemoryAdvisor` có thể phát sinh embedding/write phía sau câu trả lời; một `QuestionAnswerAdvisor`/`RetrievalAugmentationAdvisor` có thể gọi vector search. Lỗi ở các bước này không nhất thiết giống lỗi model:

| Lỗi | Quy tắc gợi ý |
| --- | --- |
| Truy hồi RAG không tìm thấy tài liệu | Nếu câu hỏi cần nguồn chắc chắn, trả “không đủ dữ liệu”; nếu RAG tùy chọn, fallback có thông báo rõ. |
| Vector Store timeout | Giới hạn timeout/retry thao tác read-only, không bỏ ACL. |
| Metadata filter không có hiệu lực | **Fail closed**, không truy vấn lại toàn bộ corpus. |
| Embedding/write memory thất bại | Đánh dấu memory chưa được lưu; không hứa lượt sau sẽ nhớ. |
| Tool đã sửa dữ liệu rồi trả lỗi | Tra trạng thái operation ID trước retry, không thực thi lại mù quáng. |

Một custom Advisor không nên đồng thời gọi `chatMemory.add(...)` cho lượt do memory Advisor đã ghi, vì có thể nhân đôi lịch sử. Thiết kế rõ **một owner cho mỗi thao tác ghi**.

## 15. Resource pooling, connection và scheduler: tránh leak âm thầm

Các nhóm tài nguyên thường bị quản lý sai:

**Connection pool.** Khi dùng Spring Data JDBC, MongoDB, Redis hoặc WebClient, inject bean/pool. Không tạo connection client riêng mỗi chunk; không đóng pool trong `doFinally`.

**File tạm.** Nếu request tạo file tạm cho upload tài liệu, phải có ownership rõ: file cần sống tới khi tool đọc xong, sau đó được xóa dù response thành công hay lỗi. Với streaming, nên đặt xóa file vào `usingWhen`/tầng service có vòng đời được await, không đặt ngay trước `return Flux`.

**Buffer lớn.** Không giữ toàn bộ chat history và RAG document trong field singleton. Nếu dùng `collectList()` để tổng hợp stream, số chunk chưa biết trước có thể tạo OOM; sử dụng `ChatClientMessageAggregator` khi thực sự cần response tổng hợp và kiểm soát kích thước/timeout.

**Schedulers.** `Schedulers.boundedElastic()` mặc định được chia sẻ. Không gọi `dispose()` trên scheduler chung sau mỗi request. Nếu tự tạo `Schedulers.newBoundedElastic(...)`, gắn lifecycle vào bean/application chứ không phải chặn/hủy bừa theo từng chunk.

**Lock.** Phân biệt release lock tài nguyên sau request với tính hợp lệ của một write đã phát sinh. Nếu lock có TTL và request vượt TTL, có thể có hai writer cùng lúc; fencing/version checks ở điểm commit mới bảo vệ dữ liệu.

**Context.** `Advisor context` là state theo request; các entry được tạo ở một vòng tool có thể không tồn tại ở vòng tiếp theo. Không dùng context làm một kho idempotency bền vững hoặc nơi giữ resource lâu hơn request.

## 16. Bảo mật và quyền riêng tư khi báo lỗi

Lỗi là nơi dễ rò rỉ dữ liệu nhất. Một exception của LLM, SQL, vector DB hoặc tool có thể chứa query, tham số hoặc một phần nội dung người dùng.

Nên ghi:

- Mã lỗi nội bộ, tên component, trạng thái `complete/error/cancel`.
- Loại request đã được rút gọn, model/provider, thời gian xử lý, retry count.
- Số message, token ước lượng, số tài liệu RAG, số resource đang giữ.
- `requestId`/`conversationId` ở dạng cho phép truy vết nhưng không công khai danh tính nếu không cần.
- Cleanup success/failure và duration để phát hiện leak.

Không nên ghi:

- Plaintext chat history, prompt/system secrets, API key, access token.
- Nội dung tài liệu RAG mà người xem log không có quyền.
- Full HTTP headers hoặc tool arguments chứa dữ liệu riêng tư.
- Stack trace từ provider vào response trả browser.

Nếu lỗi xảy ra khi truy cập conversation của người khác, **không gửi nội dung history vào prompt rồi mới kiểm tra quyền**. Authorization phải được thực thi trước khi memory Advisor đọc dữ liệu; custom Advisor chỉ là một lớp bảo vệ bổ sung, không phải hệ thống ACL duy nhất.

### Phân biệt cleanup và xóa dữ liệu

`permit.release()` hoặc `Connection.close()` **không** xóa `ChatMemory`, Session events, embedding trong `VectorStore`, log, cache hay backup. Khi người dùng yêu cầu xóa dữ liệu, cần workflow erasure và xác nhận phạm vi riêng; không cố “dọn history” trong `finally` sau mỗi request.

## 17. Kiểm thử ba đường terminal: complete, error và cancel

Chỉ viết test happy path là chưa đủ. Một custom `StreamAdvisor` cần đi qua các tình huống **stream hoàn tất, lỗi từ upstream, hủy subscription, lỗi trong cleanup, retry và nhiều subscriber**.

Một bài test Reactor nhỏ minh họa cách kiểm tra release khi cancel. Đây là test **cơ chế tài nguyên**, không đòi model/API key và không thay thế integration test Advisor thật.

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LeaseCleanupTest {

    record Lease(AtomicInteger released) {
        void release() {
            released.incrementAndGet();
        }
    }

    @Test
    void cancellationReleasesResource() {
        AtomicInteger releases = new AtomicInteger();

        Flux<String> stream = Flux.usingWhen(
                Mono.fromSupplier(() -> new Lease(releases)),
                lease -> Flux.concat(
                        Flux.just("chunk-1"),
                        Flux.<String>never()),
                lease -> Mono.fromRunnable(lease::release),
                (lease, failure) -> Mono.fromRunnable(lease::release),
                lease -> Mono.fromRunnable(lease::release)
        );

        StepVerifier.create(stream)
                .expectNext("chunk-1")
                .thenCancel()
                .verify();

        assertEquals(1, releases.get());
    }
}
```

Đối với Reactor test, cần dependency `reactor-test` trong test scope. **Không dùng `Thread.sleep` để đo chính xác cancellation**; `StepVerifier` dễ tái lập và có thể dùng virtual time khi cần.

### Các ca test tiếp theo

| Ca | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| T1 — complete | `Flux.just(...)` rồi `onComplete`. | Release một lần, metric `ON_COMPLETE`. |
| T2 — error | `Flux.concat(Flux.just(...), Flux.error(...))`. | Release một lần, lỗi được propagate, không bị giả thành success. |
| T3 — cancel | `Flux.never()` rồi `thenCancel()`. | Release được gọi, không còn permit đang giữ. |
| T4 — acquire fail | `Mono.error(...)` ở resource supplier. | Không gọi downstream; không cleanup resource chưa được cấp. |
| T5 — cleanup fail | Publisher cleanup ném lỗi. | Test lỗi cleanup được quan sát, không lặng lẽ trả trạng thái sai. |
| T6 — nhiều subscription | Hai lần subscribe cùng cold Flux. | Mỗi subscription acquire/release resource riêng; tránh gọi model lần hai không chủ đích. |
| T7 — retry | Retry sau lỗi upstream. | Nhận biết attempt mới, không ghi memory/tool side effect trùng. |
| T8 — multi-tenant | Hai principal/conversation chạy song song. | Không trộn permit/context, không đọc chéo memory/RAG. |
| T9 — reset giữa stream | Gọi `ChatMemory.clear(id)` hoặc xóa session khi model vẫn chạy. | Ngăn late write hoặc đổi generation/ID theo policy. |
| T10 — timeout | Hết thời gian chờ provider. | Hủy upstream khi khả thi, release permit, metric timeout/cancel đúng. |

Một test integration quan trọng: đăng ký Advisor trước `SessionAdvisors` hoặc `MessageChatMemoryAdvisor`, làm model lỗi sau vài chunk, sau đó **đọc lại repository**. Ghi nhận cả trạng thái bộ nhớ, số lần release và số lần model call; không chỉ dựa vào UI.

## 18. Bài thực hành: xây một Advisor không rò permit

**Bối cảnh:** chatbot hỗ trợ học Java với memory, RAG và một tool đọc tài liệu. Mỗi conversation chỉ được có **một lời gọi ChatClient đang chạy** tại một thời điểm, nhưng người dùng có thể hủy streaming.

### Phần A — xác định ownership

1. Dùng `ChatClient` với `SessionAdvisors` ở Spring AI 2.1, hoặc `MessageChatMemoryAdvisor` cho dự án cũ.
2. Định nghĩa `PermitService` quản lý đồng thời theo conversation ID.
3. Đảm bảo conversation ID được xác thực ở service **trước** khi cấp permit.
4. Chọn kiểu permit có `close()/release()` idempotent và thống kê số permit đang hoạt động.
5. Kiểm tra bean `ChatModel`, `VectorStore`, `DataSource` là tài nguyên dùng chung, **không** đóng trong Advisor.

### Phần B — hỗ trợ call và stream

1. Viết `PerConversationPermitCallAdvisor` với `try-with-resources` cho `.call()`.
2. Viết `StreamPermitAdvisor` với `Flux.usingWhen` cho `.stream()`.
3. Đăng ký hai Advisor ở đúng chain; nếu ứng dụng dùng cả `call` và `stream`, đảm bảo chúng cùng chính sách acquire/release.
4. Thử `.call()` thành công rồi lỗi; permit luôn trở về 0 khi scope kết thúc.
5. Với `.stream()`, dùng `StepVerifier` cho complete, error, cancel; quan sát cleanup tương ứng.
6. Không gọi `chain.nextCall` trên nhánh stream hoặc `chain.nextStream` trên nhánh call.

### Phần C — failure injection và retry

1. Giả lập Vector Store timeout trước model: kiểm tra không bỏ filter tenant để retry.
2. Giả lập provider trả 3 chunk rồi `onError`: xác minh UI partial không bị đánh dấu assistant hoàn tất.
3. Giả lập cleanup thất bại: log error code, giữ nguyên causal context, kiểm tra không giữ permit vĩnh viễn nếu có TTL.
4. Thử hai subscription trên cùng stream; giải thích vì sao có thể tạo hai model calls và hai lần ghi memory.
5. Thử retry sau timeout khi tool trước đó đã có side effect; dùng operation ID để tra trạng thái thay vì thực thi lại.
6. Thử cancel sau khi đã gọi `ChatMemory.add` hoặc lưu Session event; phân biệt việc hủy model với rollback dữ liệu.

### Phần D — đánh giá hiệu năng và an toàn

1. Đo latency `.call()` và streaming time-to-first-token; `usingWhen` không được block luồng phát chunk.
2. Xác minh không có resource leak khi chạy nhiều request song song đến các conversation khác nhau.
3. Giới hạn tối đa request đồng thời, thời gian giữ permit và số lần retry.
4. Đối chiếu token usage/cost thực tế; streaming hủy không mặc nhiên miễn phí.
5. Kiểm tra lỗi HTTP không trả stack trace, history, tool result hoặc secret.
6. Kiểm tra người dùng B không thể tự cấp `conversationId` của A để lấy permit rồi đọc memory của A.

**Tiêu chí đạt:** trong mọi đường complete/error/cancel, permit được nhả khi có resource đã cấp và process vẫn hoạt động; lỗi không bị che thành assistant thành công; request không ghi trùng side effect; có bằng chứng từ metrics, test và readback repository. Chỉ sau các kiểm tra đó custom Advisor mới đủ điều kiện đưa vào luồng production.

## 19. Checklist vận hành và xử lý sự cố

| Dấu hiệu | Nguyên nhân có thể | Chẩn đoán và biện pháp |
| --- | --- | --- |
| Số permit tăng mà không giảm | Acquire trước khi tạo Flux, chỉ release ở `BaseAdvisor.after`. | Chuyển về `using/usingWhen` theo subscription; thêm metrics. |
| Người dùng hủy mà permit vẫn bị giữ | Dọn chỉ trong `doOnComplete`. | Bổ sung cancel cleanup và test `thenCancel()`. |
| `.call()` ổn, `.stream()` rò | Chỉ implement `CallAdvisor` hoặc stream có acquire ngoài subscription. | Kiểm thử hai interface và ownership riêng. |
| Stream treo khi gọi RAG/JDBC | Blocking trên event-loop. | Chuyển thao tác blocking sang boundedElastic hoặc dùng driver reactive. |
| Cleanup lỗi làm mất dấu lỗi model | Cleanup không có telemetry hoặc thay thế lỗi upstream. | Theo dõi cả upstream failure và cleanup failure, giữ cause/suppressed. |
| Client thấy câu trả lời nhưng lần sau model “quên” | Memory/Session/VectorStore write lỗi sau khi phát output. | Đọc lại repository, đánh dấu `PERSISTED` riêng với `DELIVERED`. |
| `onErrorComplete` biến lỗi thành thành công | Recovery đặt sai vị trí. | Không nuốt lỗi persistence/authorization; dùng status nghiệp vụ rõ. |
| Hai lần subscribe gọi LLM hai lần | Cold publisher và retry/reconnect. | Dùng request/attempt ID, một subscription mỗi attempt. |
| Email gửi hai lần | Retry hoặc Advisor trong tool loop. | Đưa email vào tool/service với idempotency key bền vững. |
| Memory trộn message hai người | `conversationId` không được xác minh owner. | AuthZ trước memory, tenant filter ở kho và test cross-tenant. |
| Memory ghi user nhưng thiếu assistant | Provider lỗi hoặc stream cancel sau `before`. | Giữ trạng thái PARTIAL/FAILED ở history nghiệp vụ, không tự tạo assistant giả. |
| Lỗi cleanup chỉ khi high load | Close/blocking trong event-loop hoặc pool exhaustion. | Đo pool, scheduler, timeout cleanup, load test. |
| Quy trình xóa lịch sử không đầy đủ | Nhầm resource cleanup với data erasure. | Workflow riêng cho memory, Session, VectorStore, cache và backup. |

## 20. Câu hỏi tự kiểm tra

1. Vì sao `BaseAdvisor.after` không nên dùng làm nơi duy nhất để nhả một permit khi streaming?
2. Khi `chain.nextCall(request)` ném exception, `try-with-resources` xử lý `close()` ra sao?
3. Nếu cả lỗi model và lỗi `close()` xảy ra, Java giữ lỗi nào làm lỗi chính?
4. Vì sao tạo `Flux` mà chưa có subscriber là lý do không acquire tài nguyên ngay trong `adviseStream(...)`?
5. `doOnComplete` và `doFinally` khác nhau thế nào khi browser đóng tab?
6. Vì sao `doFinally` không phù hợp để chờ một thao tác giải phóng khóa bất đồng bộ lâu?
7. `Flux.using` và `Flux.usingWhen` khác nhau ở loại cleanup nào?
8. Một lần `retryWhen` có thể làm gì với ChatMemory/Session Memory và tool side effect?
9. Vì sao không coi `onErrorComplete` là cách “sửa” lỗi từ Memory Advisor?
10. Cần bảo vệ thông tin nào khi log exception từ RAG hoặc model provider?
11. Vì sao cleanup permit không tự rollback `ChatMemory.add` hay xóa embedding?
12. Khi nào nên đặt Advisor trước, khi nào nên đặt sau `ToolCallingAdvisor`?
13. Làm sao dùng `StepVerifier` chứng minh tài nguyên được nhả sau cancellation?
14. Nếu resource supplier lỗi trước khi cấp permit, callback cleanup có phải được gọi không?
15. Vì sao hai request đồng thời cùng conversation ID đòi hỏi coordination mà bản thân Advisor context không cung cấp?
16. Một request stream kết thúc bình thường nhưng save memory thất bại thì UI nên thể hiện điều gì?
17. Khi đổi từ Chat Memory sang Session Memory 2.1, những nguyên tắc xử lý lỗi và tài nguyên nào vẫn không đổi?
18. Tại sao không được đóng `ChatModel` hoặc `DataSource` bean trong `finally` của mỗi request?

## Tài liệu tham khảo

- [Spring AI 2.1 — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor chain, order, memory/RAG/tools và interface mở rộng.
- [Spring AI — Writing an Advisor (2.1-SNAPSHOT)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `BaseAdvisor`, `CallAdvisor`, `StreamAdvisor`, scheduler, xử lý response và các vòng tool; đối chiếu với bản dependency ổn định.
- [Spring AI — BaseAdvisor Javadoc (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/BaseAdvisor.html): `before`, `after`, `getScheduler` và `adviseStream`.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()`, `stream()`, memory và advisor context.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, scheduler, event writes, tool loop và concurrency.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): custom Advisor đặt cạnh Session Memory, order và trạng thái session.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và cảnh báo deprecated.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, tool execution và recursion.
- [Project Reactor — Handling Errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `doOnError`, `doFinally`, `using` và retry.
- [Project Reactor — Flux Javadoc](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `usingWhen`, async cleanup khi complete/error/cancel, `doOnCancel` và `doFinally`.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` và kiểm thử terminal/cancel.

