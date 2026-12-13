# answersWithDelay và giới hạn của việc tạo độ trễ giả lập

Trong unit test Java, có lúc ta muốn một cộng tác viên trả lời chậm: cổng HTTP được mock trả giá trị sau vài chục mili giây, hệ thống kiểm tra rủi ro mất thời gian xử lý, hoặc một thao tác `void` phản hồi muộn. Mockito cung cấp `AdditionalAnswers.answersWithDelay(...)` để gói một **Answer tùy biến** cùng thời gian chờ trước khi trả lời.

Tuy nhiên, **độ trễ giả lập không đồng nghĩa mô phỏng mạng hoặc kiểm thử timeout**. `answersWithDelay` làm lời gọi mock chậm đi; nó không tự tạo luồng bất đồng bộ, deadline, cơ chế hủy hay retry. Nếu lạm dụng, các unit test sẽ chậm và dễ *flaky* vì phụ thuộc vào đồng hồ và lịch chạy thread.

Bài thuộc chương **Answer tùy biến**, trong module thực hành Mockito và test double để cô lập phụ thuộc Java. Mục tiêu là dùng đúng `thenAnswer`, biết giới hạn của delay, chọn mock/spy/fake hợp lý và giữ test tập trung vào hành vi nghiệp vụ thay vì những assertion thời gian dễ vỡ.

## 1. Chữ ký API và cách hiểu đúng

Mockito khai báo phương thức tĩnh trong `org.mockito.AdditionalAnswers`:

~~~java
public static <T> Answer<T> answersWithDelay(
    long sleepyTime,
    Answer<T> answer
);
~~~

- `sleepyTime` là số **mili giây** cần chờ trước khi Answer được ủy quyền tạo ra kết quả.
- `answer` là một `org.mockito.stubbing.Answer<T>`, có thể được viết bằng lambda, đọc đối số trong `InvocationOnMock`, trả một giá trị kiểu `T` hoặc ném ngoại lệ.
- Kết quả của `answersWithDelay` vẫn là **`Answer<T>`**, không phải dữ liệu `T`. Ta truyền nó cho `thenAnswer(...)` hoặc một API stubbing nhận Answer.

Ví dụ ngắn:

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface GreetingPort {
    String greeting(String userId);
}

GreetingPort greetings = mock(GreetingPort.class);

when(greetings.greeting("U-7")).thenAnswer(
    answersWithDelay(40L, invocation -> "Xin chào!")
);

String value = greetings.greeting("U-7"); // "Xin chào!"
~~~

Ở bước khai báo `when(...).thenAnswer(...)`, Mockito chỉ **lưu quy tắc stubbing**. Khoảng chờ xuất hiện khi lời gọi `greetings.greeting("U-7")` thực sự khớp và chạy trên mock. Lời gọi với ID khác không tự nhận cùng delayed answer nếu chưa có matcher hoặc stubbing tương ứng.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as SUT thật
    participant M as Mockito mock
    participant A as Delayed Answer
    T->>M: when(...).thenAnswer(answersWithDelay(...))
    Note over M: Đăng ký stub, chưa chờ
    T->>S: Gọi hành vi
    S->>M: method(args)
    M->>A: Lời gọi khớp
    Note over A: Chờ số mili giây yêu cầu
    A-->>M: Giá trị hoặc exception
    M-->>S: Hoàn thành lời gọi
    S-->>T: Kết quả nghiệp vụ
~~~

Khi chỉ cần một hằng số, `thenReturn(value)` ngắn gọn hơn. Khi cần phản hồi tính từ argument, `thenAnswer(...)` không delay là đủ. Chỉ thêm `answersWithDelay` khi **độ chậm của phụ thuộc** là một phần của tình huống cần minh họa hoặc chẩn đoán.

## 2. Service mẫu: kiểm tra rủi ro qua một cổng ngoài

Giả sử `RiskDecisionService` lấy kết quả từ `RiskPort`, sau đó quyết định duyệt, từ chối hoặc báo dịch vụ không khả dụng. Trong production, `RiskPort` có thể là adapter HTTP; trong unit test, đó là Mockito mock.

~~~java
import java.util.Objects;

enum RiskLevel {
    LOW, HIGH
}

interface RiskPort {
    RiskLevel check(String requestId);
}

enum DecisionStatus {
    APPROVED, REJECTED, UNAVAILABLE
}

record RiskDecision(String requestId, DecisionStatus status) {}

final class RiskGatewayUnavailableException extends RuntimeException {
    RiskGatewayUnavailableException(String message) {
        super(message);
    }
}

final class RiskDecisionService {
    private final RiskPort risk;

    RiskDecisionService(RiskPort risk) {
        this.risk = Objects.requireNonNull(risk);
    }

    RiskDecision decide(String requestId) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId không hợp lệ");
        }

        try {
            RiskLevel level = Objects.requireNonNull(
                risk.check(requestId), "RiskPort trả về null"
            );
            return new RiskDecision(
                requestId,
                level == RiskLevel.LOW
                    ? DecisionStatus.APPROVED
                    : DecisionStatus.REJECTED
            );
        } catch (RiskGatewayUnavailableException error) {
            return new RiskDecision(
                requestId, DecisionStatus.UNAVAILABLE
            );
        }
    }
}
~~~

Đây là **logic SUT thật**: `LOW` → `APPROVED`, `HIGH` → `REJECTED`, còn exception tạm thời → `UNAVAILABLE`. Service chưa có deadline hoặc timeout riêng. Vì vậy, một mock chậm chỉ làm nó đợi lâu hơn chứ không buộc nó từ chối yêu cầu sau một hạn mức.

~~~mermaid
flowchart LR
    J["JUnit Jupiter"] --> S["RiskDecisionService<br/>SUT thật"]
    S --> R["RiskPort<br/>Mockito mock"]
    R --> A["answersWithDelay<br/>Answer tùy biến"]
    R -. "thay cổng" .-> E["Risk API / HTTP thật"]
    A --> O["RiskLevel hoặc exception"]
    O --> S
~~~

## 3. Test thành công: delay ngắn, assertion tập trung vào kết quả

Với JUnit Jupiter và `MockitoExtension`, tạo mock cho `RiskPort` và truyền nó trực tiếp vào SUT:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RiskDecisionServiceDelayedAnswerTest {
    @Mock RiskPort risk;

    @Test
    void phanHoiChamNhungHopLeThiVanPheDuyet() {
        // Given: cổng trả LOW sau một khoảng chờ ngắn.
        when(risk.check("REQ-17")).thenAnswer(
            answersWithDelay(40L, invocation -> RiskLevel.LOW)
        );
        RiskDecisionService service = new RiskDecisionService(risk);

        // When: chạy service thật.
        RiskDecision actual = service.decide("REQ-17");

        // Then: kiểm tra kết quả nghiệp vụ.
        assertEquals(
            new RiskDecision("REQ-17", DecisionStatus.APPROVED),
            actual
        );

        // Chỉ cần nếu kiểm tra đúng requestId là yêu cầu riêng.
        verify(risk).check("REQ-17");
    }
}
~~~

Ý nghĩa của bài test: khi cộng tác viên cuối cùng trả `LOW`, service quyết định `APPROVED`. Nó **không chứng minh** HTTP thật có latency `40 ms`, không đo SLA và cũng không chứng minh cơ chế timeout.

Một vài nguyên tắc:

- `40L` là **40 mili giây** minh họa, không phải thời gian tối ưu cho mọi bài test.
- `thenAnswer(answersWithDelay(...))` đúng vì `thenAnswer` chấp nhận `Answer<T>`. `thenReturn(answersWithDelay(...))` sai vì `thenReturn` cần một `RiskLevel`.
- Mockito chỉ áp dụng stub lên **đúng mock, đúng method và đối số khớp**.
- Không cần đo `System.currentTimeMillis()` rồi assert đúng `40 ms`. Assertion thời gian quá sát phụ thuộc CPU, GC, scheduler và CI.

Trong unit test chỉ quan tâm quyết định của service, thay dòng delayed answer bằng `thenReturn(RiskLevel.LOW)` sẽ nhanh và ít rủi ro hơn.

## 4. Answer tùy biến theo đối số, không chỉ trả hằng số

Delegate bên trong `answersWithDelay` có thể đọc tham số qua `InvocationOnMock`:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.when;

when(risk.check(anyString())).thenAnswer(
    answersWithDelay(25L, invocation -> {
        String requestId = invocation.getArgument(0, String.class);
        return requestId.startsWith("HIGH-")
            ? RiskLevel.HIGH
            : RiskLevel.LOW;
    })
);
~~~

Nếu SUT gọi với `"HIGH-18"`, Answer trả `HIGH`; với `"REQ-17"`, nó trả `LOW`. Đây là ví dụ một Answer **quyết định phản hồi theo đối số thật** và thêm độ trễ trước khi đưa ra kết quả.

Lưu ý `anyString()` là matcher của Mockito, không tạo request ID. `anyString()` thường chỉ khớp chuỗi **không null**; dữ liệu truyền vào SUT vẫn phải là string thật. Nếu đúng ID là điều quan trọng cần chứng minh, dùng stub literal `"REQ-17"` thay matcher rộng để không che lỗi định tuyến.

So sánh ba kiểu stubbing:

| Nhu cầu | Cú pháp | Có chờ thật? |
| --- | --- | --- |
| Giá trị cố định | `thenReturn(RiskLevel.LOW)` | Không. |
| Giá trị tính từ argument | `thenAnswer(invocation -> ...)` | Không, trừ khi callback tự chờ. |
| Giá trị tính từ argument **và chờ** | `thenAnswer(answersWithDelay(ms, invocation -> ...))` | Có, khi lời gọi khớp. |

Chọn phương án **đơn giản nhất đáp ứng đúng mục tiêu** thay vì luôn tạo Answer tùy biến cho các trường hợp chỉ cần một hằng số.

## 5. Mô phỏng lỗi đến chậm

Một cổng không phải lúc nào cũng trả kết quả; đôi khi nó chờ một lúc rồi báo lỗi. `Answer` có thể ném một exception phù hợp:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.when;

// Đoạn này nằm trong một phương thức test có @Mock RiskPort risk.
when(risk.check("REQ-18")).thenAnswer(
    answersWithDelay(30L, invocation -> {
        throw new RiskGatewayUnavailableException("Risk API unavailable");
    })
);

RiskDecision actual =
    new RiskDecisionService(risk).decide("REQ-18");

assertEquals(
    new RiskDecision("REQ-18", DecisionStatus.UNAVAILABLE),
    actual
);
~~~

Service bắt `RiskGatewayUnavailableException` nên kết quả mong đợi là `UNAVAILABLE`, **không phải** `assertThrows` tại mức service. Nếu yêu cầu của service là lan truyền exception thì mới dùng `assertThrows(...)`.

Trường hợp chỉ muốn test chính sách xử lý lỗi, không cần chờ:

~~~java
when(risk.check("REQ-18")).thenThrow(
    new RiskGatewayUnavailableException("Risk API unavailable")
);
~~~

Hai stub đều mô phỏng lỗi. Chúng không chứng minh mạng thật bị timeout, mất kết nối hay retry thành công. Chỉ khác nhau ở việc phiên bản đầu đưa thêm **wall-clock delay** vào đường gọi mock.

## 6. Với method void, dùng doAnswer thay vì when

Java không cho viết `when(audit.record(...)).thenAnswer(...)` khi `record` trả `void` vì biểu thức gọi method không có giá trị. Với một mock `void`, có thể dùng `doAnswer(...)` để thêm chờ:

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

interface AuditPort {
    void record(String requestId);
}

AuditPort audit = mock(AuditPort.class);

doAnswer(
    answersWithDelay(20L, invocation -> null)
).when(audit).record("REQ-17");

audit.record("REQ-17");
verify(audit).record("REQ-17");
~~~

Lambda trả `null` vì method `void` không có dữ liệu kết quả. Đây là **stubbing**, không phải verification; `verify` là bước riêng. Đối với mock `void` thông thường, không cấu hình gì cũng đã không chạy tác động thật. Vì vậy, chỉ dùng delay khi có lý do kiểm thử cụ thể.

Với **spy**, `doAnswer(...).when(spy).method(...)` còn giúp tránh gọi method thật ngay trong bước cấu hình. Tuy nhiên, các lời gọi không khớp stub có thể chạy code thật, nên spy không phải cách cô lập I/O tuyệt đối. Nếu cần tránh HTTP, database hoặc filesystem trong unit test, ưu tiên mock một interface nhỏ.

## 7. Delayed Answer chặn lời gọi, không tạo bất đồng bộ

Đây là giới hạn quan trọng nhất. Với lời gọi đồng bộ:

~~~java
RiskLevel level = risk.check("REQ-17");
~~~

thread đang gọi `risk.check(...)` phải đợi đến khi delayed answer hoàn thành rồi mới tiếp tục chạy logic phụ thuộc vào `level`. `answersWithDelay` **không tự chạy Answer trong thread riêng**, không tạo một `CompletableFuture` pending và không tự cài đặt timeout cho `RiskDecisionService`.

Đặc biệt cần thận trọng với API trả future:

~~~java
import java.util.concurrent.CompletableFuture;

interface AsyncRiskPort {
    CompletableFuture<RiskLevel> checkAsync(String requestId);
}

// Giả định asyncPort là Mockito mock.
when(asyncPort.checkAsync("REQ-17")).thenAnswer(
    answersWithDelay(
        100L,
        invocation -> CompletableFuture.completedFuture(RiskLevel.LOW)
    )
);
~~~

Đoạn này gây chờ **trước khi `checkAsync(...)` trả đối tượng future**. Sau đó future được trả đã hoàn thành. Nó không mô phỏng tình huống service nhận future **ngay** rồi callback được kích hoạt `100 ms` sau.

| Tình huống | `answersWithDelay` làm được | Điều không được bảo đảm |
| --- | --- | --- |
| Cổng đồng bộ trả chậm | Chặn lời gọi mock trước khi Answer trả kết quả. | Không giống chính xác network latency hay socket I/O. |
| Cổng đồng bộ ném lỗi chậm | Chặn rồi chạy Answer ném exception. | Không tự tái hiện cơ chế timeout/hủy request thật. |
| Cổng trả `CompletableFuture<T>` | Có thể trì hoãn **thời điểm trả future**. | Không tự trì hoãn **thời điểm hoàn thành future**. |
| Luồng thực thi đa thread | Có thể ảnh hưởng khi thread gọi mock. | Không phải công cụ đồng bộ hóa, điều phối thread hay chống race. |

Nếu SUT không có cơ chế timeout nào, delayed Answer không thể làm nó tự trả về `TIMEOUT`. Nó chỉ làm service đợi phụ thuộc lâu hơn.

## 8. Kiểm thử bất đồng bộ ổn định bằng future điều khiển được

Khi muốn kiểm thử trạng thái *pending → completed*, dùng `CompletableFuture` **chưa hoàn thành** rồi chủ động quyết định lúc nào nó hoàn thành, thay vì `Thread.sleep(...)`.

Service async ví dụ:

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

interface AsyncRiskPort {
    CompletableFuture<RiskLevel> checkAsync(String requestId);
}

final class AsyncRiskDecisionService {
    private final AsyncRiskPort port;

    AsyncRiskDecisionService(AsyncRiskPort port) {
        this.port = Objects.requireNonNull(port);
    }

    CompletableFuture<RiskDecision> decideAsync(String requestId) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId không hợp lệ");
        }
        return port.checkAsync(requestId).thenApply(level ->
            new RiskDecision(
                requestId,
                level == RiskLevel.LOW
                    ? DecisionStatus.APPROVED
                    : DecisionStatus.REJECTED
            )
        );
    }
}
~~~

Unit test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class AsyncRiskDecisionServiceTest {
    @Test
    void chiCoKetQuaKhiFutureDuocComplete() {
        AsyncRiskPort port = mock(AsyncRiskPort.class);
        CompletableFuture<RiskLevel> pending =
            new CompletableFuture<>();

        when(port.checkAsync("REQ-19")).thenReturn(pending);

        CompletableFuture<RiskDecision> result =
            new AsyncRiskDecisionService(port).decideAsync("REQ-19");

        assertFalse(result.isDone());

        assertTrue(pending.complete(RiskLevel.LOW));

        assertEquals(
            new RiskDecision("REQ-19", DecisionStatus.APPROVED),
            result.join()
        );
    }
}
~~~

Test này không ngủ, không dựa vào CPU nhanh/chậm và vẫn chứng minh kết quả chỉ có sau khi cộng tác viên hoàn thành. Để thử nhánh lỗi, có thể dùng `pending.completeExceptionally(error)` rồi assert hành vi lỗi mà SUT thực sự quy định.

Với **deadline/retry**, nên inject scheduler hoặc cơ chế thời gian có thể kiểm soát và mô phỏng “đến hạn” bằng tín hiệu/test clock. Lưu ý `Clock.fixed(...)` không tự điều khiển thời gian của mọi thư viện: chỉ code **đọc clock đã inject** mới bị ảnh hưởng. `CompletableFuture.orTimeout(...)` có scheduler nội bộ nên không thể mặc nhiên kiểm soát chỉ bằng `Clock.fixed(...)`.

## 9. Những lý do delay thật làm unit test khó tin cậy

### Chênh lệch thời gian và flakiness

`sleepyTime` đo bằng mili giây, nhưng thời gian quan sát được còn chịu tác động của thread scheduling, GC, tải CPU, JIT và môi trường CI. Ví dụ assertion:

~~~java
// Đừng dùng như kiểm chứng nghiệp vụ bền vững:
// assertTrue(elapsedMillis >= 50);
// assertTrue(elapsedMillis <= 55);
~~~

có thể thất bại vì sai số wall-clock không liên quan đến code nghiệp vụ. Thời gian thực tế có thể **dài hơn** thời gian chờ được yêu cầu; không thể lấy khoảng ngủ của mock làm số đo SLA của HTTP thật.

### Tăng thời gian chạy của cả test suite

Nếu 200 bài test đều chờ `100 ms` và chạy tuần tự, chỉ riêng phần delay đã tiêu tốn khoảng `20 giây`. Với một vòng lặp gọi cùng stub 10 lần, mỗi lời gọi khớp có thể thêm delay. Chạy song song không biến chi phí thành miễn phí: vẫn tốn tài nguyên và có nguy cơ tranh chấp.

### Không thể coi delay là timeout

Một service đơn giản chỉ gọi `risk.check(id)` sẽ chờ mock trả về; delay không buộc nó tự hủy sau deadline. Nếu SUT có timeout thật, phải xác định timeout nằm ở HTTP client, executor, future, scheduler hay logic nghiệp vụ trước khi chọn cách mô phỏng.

### Thread interruption và cleanup

Đừng suy ra rằng delayed Answer sẽ hủy request, đóng socket, rollback database hoặc xử lý interrupt giống production adapter. Các hành vi đó phụ thuộc vào code và thư viện ở từng tầng. Mockito mock chỉ là test double bên trong JVM; kiểm tra transport và tài nguyên thật cần integration test tương ứng.

## 10. Không nhầm với Mockito timeout hoặc JUnit timeout

| Công cụ | Mục đích | Điểm khác với `answersWithDelay` |
| --- | --- | --- |
| `AdditionalAnswers.answersWithDelay(ms, answer)` | Thêm chờ thật trước khi mock trả lời. | Không tạo deadline hay future pending. |
| `thenAnswer(invocation -> ...)` | Tính phản hồi theo đối số. | Không thêm chờ mặc định. |
| `verify(mock, timeout(ms)).method(...)` | Poll đến khi tương tác xuất hiện, hữu ích với một số lời gọi async. | Không làm method chậm, không áp timeout cho SUT. |
| `assertTimeout(...)` của JUnit | Kiểm tra thời gian thực thi đoạn code có vượt ngưỡng hay không. | Dạng non-preemptive không ngắt code chỉ vì quá ngưỡng. |
| `assertTimeoutPreemptively(...)` của JUnit | Chạy code trong thread khác và kiểm tra timeout theo cách preemptive. | Không mô phỏng network; cần thận trọng với thread-local/transaction và tác dụng ngoài. |
| `CountDownLatch` hoặc `Phaser` | Đồng bộ thread theo tín hiệu. | Hữu ích để dựng race/đường xử lý đồng thời, không dựa vào đoán thời gian ngủ. |
| `CompletableFuture` điều khiển được | Tạo trạng thái đang chờ, trả kết quả hoặc lỗi theo lệnh test. | Thường ổn định hơn để kiểm thử luồng async. |
| Fake `Clock`/`Scheduler` được inject | Điều khiển thời điểm hoặc task đến hạn nếu kiến trúc hỗ trợ. | Phù hợp hơn cho retry/backoff/deadline logic. |

`Mockito.verify(mock, timeout(200)).publish(event)` có nghĩa gần như “chờ tối đa để xem tương tác được ghi nhận”, **không** có nghĩa “mock publish thực thi tối đa 200 ms”. Cũng đừng dùng `Thread.sleep(200)` làm bằng chứng rằng worker chắc chắn đã xử lý xong; các primitive đồng bộ phù hợp thường rõ ràng hơn.

Nếu cần đo hiệu năng thật, hãy dùng phép đo với nhiều mẫu và môi trường kiểm soát. Unit test Mockito không thể thay thế benchmark hoặc bài kiểm tra latency có hạ tầng.

## 11. Mock, spy, fake và integration test: chọn đúng ranh giới

**Mock với Answer tùy biến:** tốt khi cần một phản hồi cụ thể theo đối số, có hoặc không có delay. Không tự mô phỏng toàn bộ remote service.

**Spy:** giữ khả năng chạy phương thức thật; nếu cần chặn trong lúc cấu hình, dùng `doAnswer(...).when(spy).method(...)`. Với HTTP/file/database, spy có thể gọi code thật ở những lời gọi không khớp stub — không phải lựa chọn cách ly mặc định.

**Fake có trạng thái:** tốt nếu cần mô phỏng nhiều lần gọi, hàng đợi, dữ liệu thay đổi hoặc các future được hoàn thành do test điều khiển. Fake thường rõ hơn chuỗi dài `thenAnswer(...)` kèm `sleep` khi kịch bản stateful phức tạp.

**Integration/contract test:** dùng server thử nghiệm hoặc hạ tầng kiểm thử thích hợp khi cần xác nhận socket timeout, HTTP header, retry của client thật, queue/broker hoặc database thực. Các bài unit test có delay chỉ chứng minh SUT xử lý **một mock chậm** đúng theo cách được cấu hình.

Đặt các thành phần này cạnh mục tiêu kiểm thử giúp tránh sai lầm “càng ngủ nhiều trong mock thì càng giống production”.

## 12. Bảng chẩn đoán các lỗi thường gặp

| Dấu hiệu | Lý do có thể gặp | Cách xử lý |
| --- | --- | --- |
| Không thấy test chậm | SUT không gọi đúng mock/method/đối số đã stub. | Kiểm tra mock được inject và matcher; không chỉ gọi mock trực tiếp để thử Mockito. |
| `UnnecessaryStubbingException` | Stub delay đã khai báo nhưng test không dùng. | Xóa stub thừa, đặt ở test cụ thể. |
| `WrongTypeOfReturnValue` | Answer trả kiểu không tương thích. | Kiểm tra `Answer<T>` và chữ ký method. |
| `InvalidUseOfMatchersException` | Trộn matcher với literal hoặc matcher nằm ngoài Mockito. | Dùng `eq(...)` cho đối số literal khi cần; chỉ đặt matcher trong lời gọi mock. |
| Future trả về đã hoàn thành ngay | Delegate dùng `completedFuture(...)` sau khi ngủ. | Tạo future pending rồi `complete(...)` theo tín hiệu test. |
| Test chỉ fail trên CI | Assertion thời gian quá sát hoặc lịch thread khác. | Dùng tín hiệu, fake clock/scheduler hoặc bỏ assertion thời gian không thuộc hợp đồng. |
| Suite chậm rõ rệt | Nhiều test đều giả lập delay không cần thiết. | Dùng `thenReturn`/`thenAnswer` không delay cho test nghiệp vụ. |
| SUT không timeout dù mock chờ lâu | SUT chưa có timeout, hoặc delay nằm ngoài phạm vi deadline. | Test thiết kế timeout đúng tầng; không kỳ vọng Mockito tạo timeout. |
| Spy chạy HTTP thật | Stub không khớp hoặc còn method chưa được chặn. | Ưu tiên mock interface; dùng spy có kiểm soát. |
| Test verify mọi method và dễ vỡ | Đang khóa chặt chi tiết cài đặt. | Assert kết quả và chỉ verify tương tác thuộc hợp đồng. |

## 13. Bài tập thực hành và checklist

Một `QuoteService` nhận `QuotePort.fetch(String sku)`. Nhóm muốn thêm `answersWithDelay(300L, ...)` vào mọi unit test để “giống mạng thật”.

**Câu hỏi:**

1. Viết stub cho `fetch("SKU-7")` trả `expectedQuote` sau `30 ms`.
2. Kịch bản này chứng minh được gì và không chứng minh được gì về transport/timeout?
3. Nếu `fetchAsync(...)` trả `CompletableFuture<Quote>`, hãy mô phỏng phản hồi *pending → complete* mà không dùng `Thread.sleep`.
4. Khi test chỉ kiểm tra tổng giá, có cần chờ `300 ms` không?
5. Nếu `QuoteService` phải ngừng chờ và trả `TIMEOUT` sau một deadline, cần thay đổi những gì trong SUT và cách test?

Khung gợi ý:

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;
import static org.mockito.Mockito.when;

// Giả định port là Mockito mock, expectedQuote là dữ liệu thật.
when(port.fetch("SKU-7")).thenAnswer(
    answersWithDelay(30L, invocation -> expectedQuote)
);
~~~

Bài test hoàn chỉnh phải **gọi QuoteService thật** và assert `QuoteResult`. Không chỉ gọi mock rồi assert bằng giá trị mình đã stub. Với API async, dùng một `CompletableFuture<Quote>` chưa hoàn thành, kiểm tra trạng thái pending, sau đó `complete(expectedQuote)`. Với timeout, cần có deadline/cancellation logic trong code thật và cơ chế thời gian có thể điều khiển; delay đơn thuần không cung cấp chính sách timeout.

**Checklist trước khi sử dụng `answersWithDelay`:**

- Đã import từ `org.mockito.AdditionalAnswers`?
- Số mili giây và kiểu trả về của `Answer<T>` có hợp lệ?
- Dùng `thenAnswer(answersWithDelay(...))`, không nhầm với `thenReturn`?
- Stub gắn với đúng instance, method và đối số mà SUT sẽ gọi?
- Với method `void`, đã dùng `doAnswer(...)`?
- SUT đồng bộ hay async; có đang nhầm delay trả future với delay hoàn thành future?
- Độ trễ có thực sự cần để kiểm chứng điều kiện, hay chỉ làm suite chậm?
- Có tránh assertion wall-clock quá sát và các test phụ thuộc vào scheduler?
- Có cơ chế timeout/retry thật trong SUT nếu muốn kiểm chứng deadline?
- Test đã assert hành vi công khai và chỉ verify tương tác nghiệp vụ cần thiết?
- Adapter mạng/database thực có integration/contract test riêng nếu cần?

**Tài liệu tham khảo:** [Mockito `AdditionalAnswers.answersWithDelay`](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/AdditionalAnswers.html), [JUnit Jupiter — timeout assertions](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions-timeouts) và [Java 17 `CompletableFuture`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html). Đường dẫn Javadoc là tài liệu để tra API, không hàm ý phiên bản dự án đã dùng hay bản mới nhất.

**Ghi nhớ:** `answersWithDelay(ms, answer)` giúp mô phỏng **một lời gọi mock đồng bộ trả lời chậm**. Nó không thay thế việc mô hình hóa future đang chờ, cơ chế timeout thực tế hoặc đo hiệu năng ngoài JVM. Hãy dùng delay có chủ đích, ưu tiên phản hồi xác định khi chỉ kiểm tra quy tắc nghiệp vụ, và dùng future/scheduler điều khiển được khi kiểm thử async hoặc deadline. Như vậy, test double giúp cô lập phụ thuộc mà các unit test Java vẫn nhanh, dễ hiểu và ít vỡ khi refactor.

