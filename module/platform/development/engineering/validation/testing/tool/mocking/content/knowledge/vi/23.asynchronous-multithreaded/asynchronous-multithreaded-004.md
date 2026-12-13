# Mock callback và kích hoạt từng đường đi thành công hoặc lỗi

## 1. Bài toán: kết quả đến sau lời gọi đăng ký

Trong một dịch vụ gửi thông báo Java, cổng ra ngoài có thể không trả kết quả trực tiếp:

~~~java
gateway.deliver(request, new DeliveryCallback() {
    @Override
    public void onSuccess(DeliveryReceipt receipt) {
        // Provider chấp nhận thông báo.
    }

    @Override
    public void onFailure(Throwable error) {
        // Provider báo gửi thất bại.
    }
});
~~~

`DeliveryGateway.deliver(...)` trả `void` ngay sau khi **đăng ký** yêu cầu. Kết quả thực tế được đưa về qua callback, có thể xảy ra ngay trong phương thức đăng ký, sau vài mili-giây, trên thread khác hoặc không bao giờ.

Nếu một test chỉ viết:

~~~java
verify(gateway).deliver(
        eq(request), any(DeliveryCallback.class));
~~~

test mới biết SUT đã gọi gateway, **chưa biết nhánh thành công hay thất bại đã được thực thi**. Callback mà SUT tạo có thể vẫn chưa được gọi.

Điểm mấu chốt: để kiểm tra logic xử lý callback, Mockito cần giả lập **dependency nhận callback**, rồi test phải **chủ động kích hoạt callback do SUT truyền vào**.

Bài thuộc chương **Bất đồng bộ và đa luồng** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, với mục tiêu thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing và argument matcher đến `verify` và `ArgumentCaptor`. Ta giữ lớp nghiệp vụ thật, chỉ mock cổng ngoài, kiểm tra tương tác vừa đủ để test không dễ vỡ khi refactor.

Sau bài, bạn có thể:

1. Dùng `doAnswer` để kích hoạt `onSuccess` và `onFailure` trên API có method `void`.
2. Dùng `ArgumentCaptor<Callback>` để lấy callback từ invocation và phát phản hồi **sau** khi SUT trả về.
3. Phân biệt lỗi lúc đăng ký với lỗi được callback trả về.
4. Assert kết quả bằng `CompletableFuture`, `ExecutionException` và chờ có timeout.
5. Kiểm tra callback đến đồng bộ, trễ, đảo thứ tự, trùng lặp hoặc chạy từ thread khác.
6. Tránh `Thread.sleep`, shared mutable state và verification quá mức.
7. Hiểu vì sao kiểm tra callback bằng mock khác với kiểm thử network, broker hay database thật.

## 2. Ba kiểu API và vị trí xuất hiện kết quả

| Kiểu API | Chữ ký ví dụ | Kết quả ở đâu? |
| --- | --- | --- |
| Đồng bộ | `Receipt send(Request)` | Return value / exception |
| Bất đồng bộ qua callback | `void send(Request, Callback)` | `onSuccess` / `onFailure` |
| Bất đồng bộ qua future | `CompletionStage<Receipt> send(Request)` | Future completed / exceptionally |

Trong bài, **gateway** dùng callback, còn **SUT** chuyển callback thành `CompletableFuture<DeliveryResult>`. Vì vậy test có thể kiểm chứng cả việc đăng ký và kết quả cuối cùng.

### 2.1. Hai cách điều khiển callback

**Immediate:** Mockito `doAnswer` thực hiện callback trong lúc SUT gọi gateway. Kỹ thuật này kiểm tra khả năng xử lý callback **reentrant**, tức xảy ra ngay trước khi phương thức đăng ký trả về.

**Deferred:** Gateway mock không gọi callback; test dùng `ArgumentCaptor` lấy callback, assert future vẫn pending, rồi gọi `callback.onSuccess(...)` hoặc `onFailure(...)` vào đúng thời điểm muốn thử.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as SUT thật
    participant G as Gateway mock
    participant C as Callback của SUT
    participant D as StatusStore mock

    T->>S: send(request)
    S->>G: deliver(request, callback)
    Note over G,C: Test capture callback
    G-->>S: return void
    S-->>T: CompletableFuture pending
    T->>C: onSuccess(receipt)
    C->>D: markSent(id, providerId)
    C-->>T: future completed
    T->>T: Assert result + verify
~~~

### 2.2. Không mock nhầm đối tượng

Trong ví dụ, **SUT tự tạo callback**. Nếu test dựng một `mock(DeliveryCallback.class)` riêng rồi verify nó, chưa chắc test đã chạy implementation callback của SUT. Cần **lấy chính callback được SUT truyền cho gateway** và gọi các method của nó.

Có thể mock một **listener bên ngoài do caller truyền vào**, nếu nhiệm vụ của SUT là chuyển tiếp callback cho listener đó. Nhưng callback SUT tạo trong nội bộ phải được kiểm tra bằng cách chạy logic thật.

## 3. Giao kèo callback phải rõ trước khi viết test

Các câu hỏi cần trả lời:

- Gateway có thể gọi callback ngay trong `deliver` hay chỉ về sau?
- Callback luôn chạy trên cùng thread hay có thể chuyển thread?
- `onSuccess` và `onFailure` là hai sự kiện kết thúc loại trừ nhau, hay SDK còn sự kiện tiến trình/retry?
- Nhà cung cấp bảo đảm callback tối đa một lần không?
- `deliver` có thể ném exception đồng bộ trước khi đăng ký được không?
- Nếu không callback nào tới, hệ thống thực hiện timeout thế nào?
- Nếu callback đến sau khi caller cancel, hệ thống làm gì?
- Nếu có hai request, callback có thể đến đảo thứ tự không?

**Hợp đồng minh họa của bài:**

1. `onSuccess(receipt)` báo provider chấp nhận request. Nếu receipt hợp lệ, SUT ghi `markSent` rồi hoàn thành future thành công.
2. `onFailure(error)` báo provider thất bại. SUT ghi `markFailed` rồi hoàn thành future exceptional với lỗi gốc.
3. Callback terminal **đầu tiên** quyết định kết quả; callback terminal trùng đến sau bị bỏ qua.
4. `deliver` ném exception **ngay khi đăng ký**: SUT hoàn thành future exceptional nhưng không ghi `markFailed`, vì chưa có callback từ provider.
5. Khi chưa callback và không lỗi đăng ký: future vẫn pending.
6. Mỗi lần gọi `send` có future và trạng thái callback riêng.

Đây là lựa chọn để thực hành test, **không mặc nhiên là hợp đồng của mọi thư viện SDK**. Nếu API có `onProgress`, retry hoặc có thể báo lỗi tạm rồi thành công, cần mô hình state machine khác.

## 4. Chọn ranh giới test double

Một `DeliveryService` có hai cộng tác viên:

- `DeliveryGateway`: cổng giao tiếp provider bên ngoài, có thể là SDK/HTTP.
- `DeliveryStatusStore`: cổng cập nhật trạng thái, thường là repository hoặc event writer.

Trong unit test:

- Mock `DeliveryGateway`, không kết nối provider thật.
- Mock `DeliveryStatusStore`, không ghi database/broker thật.
- Giữ **DeliveryService thật** để kiểm tra validation, callback và future.
- Không dùng spy của HTTP client hay DB repository; method thật chưa stub có thể gây I/O ngoài ý muốn.

~~~mermaid
flowchart TD
    A["DeliveryService.send"] --> B{"Input hợp lệ?"}
    B -- "Không" --> X["IllegalArgumentException"]
    B -- "Có" --> C["Tạo future + callback + AtomicBoolean"]
    C --> D["Gateway.deliver(request, callback)"]
    D --> E{"Sự kiện nhận được"}
    E -- "onSuccess" --> F{"Receipt hợp lệ?"}
    F -- "Có" --> G["StatusStore.markSent"]
    G --> H["Future completed"]
    F -- "Không" --> I["Future exceptional"]
    E -- "onFailure" --> J["StatusStore.markFailed"]
    J --> K["Future exceptional"]
    E -- "Registration throw" --> L["Future exceptional"]
    E -- "Chưa có callback" --> M["Future pending"]
~~~

### 4.1. Không dùng when(...).thenReturn trên void

~~~java
// Sai: deliver trả void nên biểu thức không hợp lệ.
when(gateway.deliver(request, callback))
        .thenReturn(receipt);
~~~

Muốn mô phỏng lời gọi callback:

~~~java
doAnswer(invocation -> {
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);
    callback.onSuccess(new DeliveryReceipt("PROV-9"));
    return null;
}).when(gateway).deliver(
        eq(request), any(DeliveryCallback.class));
~~~

`doAnswer` phù hợp vì `deliver` trả `void`. `return null` là giá trị của Mockito Answer cho invocation void, không phải `DeliveryReceipt` trả về từ gateway.

## 5. Production Java 17: DeliveryService

Đặt toàn bộ ví dụ trong `src/main/java/com/example/delivery/DeliveryService.java`:

~~~java
package com.example.delivery;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DeliveryService {
    private final DeliveryGateway gateway;
    private final DeliveryStatusStore status;

    public DeliveryService(
            DeliveryGateway gateway,
            DeliveryStatusStore status) {
        this.gateway = Objects.requireNonNull(gateway);
        this.status = Objects.requireNonNull(status);
    }

    public CompletableFuture<DeliveryResult> send(
            DeliveryRequest request) {

        if (request == null
                || request.messageId() == null
                || request.messageId().isBlank()
                || request.destination() == null
                || request.destination().isBlank()
                || request.body() == null
                || request.body().isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid delivery request");
        }

        CompletableFuture<DeliveryResult> outcome =
                new CompletableFuture<>();

        // Mỗi request có trạng thái terminal riêng.
        AtomicBoolean terminal = new AtomicBoolean(false);

        DeliveryCallback callback = new DeliveryCallback() {
            @Override
            public void onSuccess(DeliveryReceipt receipt) {
                if (!terminal.compareAndSet(false, true)) {
                    return; // Callback đầu tiên đã quyết định.
                }

                try {
                    if (receipt == null
                            || receipt.providerId() == null
                            || receipt.providerId().isBlank()) {
                        throw new IllegalArgumentException(
                                "Invalid provider receipt");
                    }

                    status.markSent(
                            request.messageId(),
                            receipt.providerId());

                    outcome.complete(new DeliveryResult(
                            request.messageId(),
                            receipt.providerId()));
                } catch (RuntimeException error) {
                    outcome.completeExceptionally(error);
                }
            }

            @Override
            public void onFailure(Throwable error) {
                if (!terminal.compareAndSet(false, true)) {
                    return;
                }

                Throwable reason = error != null
                        ? error
                        : new IllegalStateException(
                                "Callback failure without cause");

                try {
                    status.markFailed(
                            request.messageId(),
                            reason.getClass().getSimpleName());
                    outcome.completeExceptionally(reason);
                } catch (RuntimeException storageError) {
                    outcome.completeExceptionally(storageError);
                }
            }
        };

        try {
            gateway.deliver(request, callback);
        } catch (RuntimeException registrationError) {
            if (terminal.compareAndSet(false, true)) {
                outcome.completeExceptionally(registrationError);
            }
        }

        return outcome;
    }
}

record DeliveryRequest(
        String messageId,
        String destination,
        String body) {}

record DeliveryReceipt(String providerId) {}

record DeliveryResult(
        String messageId,
        String providerId) {}

interface DeliveryGateway {
    void deliver(
            DeliveryRequest request,
            DeliveryCallback callback);
}

interface DeliveryCallback {
    void onSuccess(DeliveryReceipt receipt);
    void onFailure(Throwable error);
}

interface DeliveryStatusStore {
    void markSent(String messageId, String providerId);
    void markFailed(String messageId, String failureType);
}

final class GatewayUnavailableException
        extends RuntimeException {
    GatewayUnavailableException(String message) {
        super(message);
    }
}
~~~

Một public class và các kiểu top-level package-private có thể ở cùng file Java này. Trong dự án sản phẩm, có thể tách chúng ra thành file riêng theo module.

### 5.1. AtomicBoolean để chống callback trùng

Tình huống nguy hiểm:

~~~java
if (!done) {
    done = true;
    status.markSent(...);
}
~~~

Nếu hai thread cùng đọc `done == false`, cả hai có thể tạo side effect. `AtomicBoolean.compareAndSet(false, true)` chọn **một tín hiệu terminal thắng** theo cách nguyên tử cho mỗi lần `send`.

Điều này chỉ đảm bảo **at-most-once xử lý trong SUT instance/invocation**. Nó không đảm bảo gateway gửi thông báo đúng một lần qua nhiều lần retry hoặc nhiều JVM. Hệ thống phân tán cần idempotency key và trạng thái durable riêng.

### 5.2. Vì sao complete future sau khi ghi status?

Trong ví dụ:

~~~java
status.markSent(messageId, providerId);
outcome.complete(result);
~~~

Future thành công biểu thị **đã có provider receipt và việc ghi trạng thái không ném lỗi**. Caller chờ `outcome.get()` xong mới verify status sẽ tránh race giữa xử lý status và hoàn thành future.

Nếu code đổi thành:

~~~java
outcome.complete(result);
status.markSent(messageId, providerId);
~~~

caller có thể thấy future hoàn tất **trước** khi status ghi xong. Test cần bám theo hợp đồng hoàn tất đã định nghĩa, không tự giả định future đại diện cho bước nào.

### 5.3. Chính sách khi status store lỗi

`onSuccess` và `onFailure` bắt `RuntimeException` từ status store để future không bị treo. Nếu store không ghi được, future exceptional. Bài **không** tự chuyển lỗi ghi `markSent` thành callback failure thứ hai, và không ngầm rollback thông báo mà provider đã chấp nhận.

Trong production cần quyết định retry, outbox, trạng thái chưa biết và bù trừ phù hợp. Mockito unit test chỉ bảo vệ logic tại ranh giới; không chứng minh DB commit hoặc gateway delivery thật.

### 5.4. Callback reentrant

Một gateway có thể gọi callback ngay **trong `deliver`**. Vì thế SUT phải tạo `outcome`, `terminal` và callback **trước** khi gọi gateway. Đoạn mã trên làm đúng điều đó.

Một singleton service không nên đặt `currentCallback` hoặc `currentFuture` trong field mutable dùng chung cho mọi request; khi hai request xen kẽ, callback A có thể ghi nhầm future B.

## 6. Gradle, JUnit Jupiter và Mockito

Dùng Java 17, JUnit 5 và Mockito. Ví dụ `build.gradle` theo Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Các phiên bản được **cố định để minh họa**, không phải tuyên bố bản mới nhất. Cấu trúc:

~~~text
src/
├── main/java/com/example/delivery/
│   └── DeliveryService.java
└── test/java/com/example/delivery/
    └── DeliveryServiceTest.java
~~~

Chạy lớp test:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.delivery.DeliveryServiceTest"
~~~

~~~bash
# macOS / Linux
./gradlew test --tests 'com.example.delivery.DeliveryServiceTest'
~~~

Không cần kết nối provider, broker, HTTP hay database. Mọi callback đều do test điều khiển.

## 7. doAnswer: kích hoạt nhánh thành công ngay lập tức

~~~java
doAnswer(invocation -> {
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);

    callback.onSuccess(new DeliveryReceipt("PROV-9"));
    return null;
}).when(gateway).deliver(
        eq(request),
        any(DeliveryCallback.class));
~~~

Khi `DeliveryService` gọi `gateway.deliver(request, callback)`, Mockito chạy Answer:

1. Lấy callback ở **index 1**, vì `request` ở index 0.
2. Gọi `onSuccess` trên callback **thật do SUT tạo**.
3. SUT chạy `markSent` và hoàn thành `CompletableFuture`.
4. `deliver` trả về `void` sau khi Answer trả `null`.

Nếu callback thành công được kích hoạt trong `doAnswer`, future có thể **đã hoàn thành** khi `service.send(...)` trả về. Test không được giả định mọi callback chạy ở thread khác.

### 7.1. doAnswer: kích hoạt nhánh lỗi

~~~java
GatewayUnavailableException failure =
        new GatewayUnavailableException("Provider timeout");

doAnswer(invocation -> {
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);

    callback.onFailure(failure);
    return null;
}).when(gateway).deliver(
        eq(request),
        any(DeliveryCallback.class));
~~~

`onFailure` chạy logic failure của SUT. Future hoàn thành exceptional và status được yêu cầu ghi lỗi. Đây là **callback failure**, khác hẳn `doThrow(...)` trên `gateway.deliver`.

### 7.2. Một phương thức khác vị trí callback sẽ có index khác

`invocation.getArgument(1, DeliveryCallback.class)` chỉ đúng khi chữ ký là `deliver(DeliveryRequest, DeliveryCallback)`. Với API như `send(callback, options, request)`, callback ở index 0. Hãy bám theo interface thực tế, không sao chép index máy móc.

## 8. ArgumentCaptor: trì hoãn callback đến khi test muốn

Mockito mock method `void` mặc định không làm gì. Vì vậy, bạn có thể gọi SUT **mà không stub gateway**, sau đó capture callback:

~~~java
CompletableFuture<DeliveryResult> future =
        service.send(request);

ArgumentCaptor<DeliveryCallback> captor =
        ArgumentCaptor.forClass(DeliveryCallback.class);

verify(gateway).deliver(
        eq(request),
        captor.capture());

assertFalse(future.isDone());
verifyNoInteractions(status);

// Test chủ động phát sự kiện phản hồi.
captor.getValue().onSuccess(
        new DeliveryReceipt("PROV-9"));

assertEquals(
        new DeliveryResult("MSG-42", "PROV-9"),
        future.get(1, TimeUnit.SECONDS));
~~~

Phân biệt rõ:

- `captor.capture()` chỉ **lấy** callback mà SUT đã truyền.
- `callback.onSuccess(...)` hoặc `onFailure(...)` mới **kích hoạt** nhánh.
- `assertFalse(future.isDone())` trước callback kiểm tra SUT **không hoàn tất quá sớm**.
- `verifyNoInteractions(status)` trước callback kiểm tra **chưa ghi trạng thái**.
- Sau callback, test cần assert giá trị/cause và verify tác động ngoài.

### 8.1. Tại sao captor thường nằm ở verify?

`ArgumentCaptor` phù hợp trong bước **Assert/Verify** sau khi SUT đã chạy phần đăng ký, vì test quan sát một đối số mà SUT đã chuyển tới mock. Không cần đưa captor vào stubbing chỉ để lấy callback; `doAnswer` đã cho phép đọc đối số invocation trực tiếp.

### 8.2. So sánh immediate và deferred

| Kịch bản | Cách kiểm soát | Điều test có thể quan sát |
| --- | --- | --- |
| Success ngay trong `deliver` | `doAnswer` gọi `onSuccess` | SUT chịu được reentrant callback |
| Failure ngay trong `deliver` | `doAnswer` gọi `onFailure` | SUT xử lý lỗi và cause đúng |
| Success sau khi `send` trả về | Captor rồi `onSuccess` | Pending trước, completed sau |
| Failure sau khi `send` trả về | Captor rồi `onFailure` | Pending trước, exceptional sau |
| Hai callback trùng | Captor, gọi nhiều lần | At-most-once local handling |
| Hai request đảo thứ tự | Giữ callback theo ID | Không ghép nhầm kết quả |

## 9. Bộ unit test JUnit Jupiter đầy đủ

Lưu vào `src/test/java/com/example/delivery/DeliveryServiceTest.java`:

~~~java
package com.example.delivery;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DeliveryServiceTest {
    @Mock DeliveryGateway gateway;
    @Mock DeliveryStatusStore status;

    private DeliveryService service;

    @BeforeEach
    void setUp() {
        service = new DeliveryService(gateway, status);
    }

    private DeliveryRequest request() {
        return request("MSG-42");
    }

    private DeliveryRequest request(String messageId) {
        return new DeliveryRequest(
                messageId, "alice@example.test", "Hello");
    }

    @Test
    void doAnswerCanTriggerSynchronousSuccess()
            throws Exception {

        doAnswer(invocation -> {
            DeliveryCallback callback = invocation.getArgument(
                    1, DeliveryCallback.class);

            callback.onSuccess(
                    new DeliveryReceipt("PROV-9"));
            return null;
        }).when(gateway).deliver(
                eq(request()),
                any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        assertEquals(
                new DeliveryResult("MSG-42", "PROV-9"),
                future.get(1, TimeUnit.SECONDS));

        verify(gateway).deliver(
                eq(request()),
                any(DeliveryCallback.class));

        verify(status).markSent("MSG-42", "PROV-9");
        verify(status, never())
                .markFailed(anyString(), anyString());
    }

    @Test
    void doAnswerCanTriggerSynchronousFailure()
            throws Exception {

        GatewayUnavailableException failure =
                new GatewayUnavailableException("Provider timeout");

        doAnswer(invocation -> {
            DeliveryCallback callback = invocation.getArgument(
                    1, DeliveryCallback.class);

            callback.onFailure(failure);
            return null;
        }).when(gateway).deliver(
                eq(request()),
                any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markFailed(
                "MSG-42", "GatewayUnavailableException");
        verify(status, never())
                .markSent(anyString(), anyString());
    }

    @Test
    void capturedCallbackStaysPendingUntilSuccess()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        assertFalse(future.isDone());
        verifyNoInteractions(status);

        captor.getValue().onSuccess(
                new DeliveryReceipt("PROV-9"));

        assertEquals(
                new DeliveryResult("MSG-42", "PROV-9"),
                future.get(1, TimeUnit.SECONDS));

        verify(status).markSent("MSG-42", "PROV-9");
    }

    @Test
    void capturedCallbackCanFailAfterRegistration()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        assertFalse(future.isDone());
        verifyNoInteractions(status);

        GatewayUnavailableException failure =
                new GatewayUnavailableException("Provider refused");

        captor.getValue().onFailure(failure);

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markFailed(
                "MSG-42", "GatewayUnavailableException");
        verify(status, never())
                .markSent(anyString(), anyString());
    }

    @Test
    void laterDuplicateFailureDoesNotOverrideSuccess()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        DeliveryCallback callback = captor.getValue();

        callback.onSuccess(new DeliveryReceipt("PROV-9"));
        callback.onFailure(
                new GatewayUnavailableException("duplicate"));
        callback.onSuccess(new DeliveryReceipt("PROV-10"));

        assertEquals(
                new DeliveryResult("MSG-42", "PROV-9"),
                future.get(1, TimeUnit.SECONDS));

        verify(status).markSent("MSG-42", "PROV-9");
        verify(status, never())
                .markFailed(anyString(), anyString());
        verify(status, never())
                .markSent("MSG-42", "PROV-10");
    }

    @Test
    void laterSuccessDoesNotOverrideFirstFailure()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        GatewayUnavailableException failure =
                new GatewayUnavailableException("first failure");

        captor.getValue().onFailure(failure);
        captor.getValue().onSuccess(
                new DeliveryReceipt("PROV-9"));

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markFailed(
                "MSG-42", "GatewayUnavailableException");
        verify(status, never())
                .markSent(anyString(), anyString());
    }

    @Test
    void invalidRequestDoesNotRegisterAnyCallback() {

        DeliveryRequest invalid =
                new DeliveryRequest("", "alice@example.test", "Hello");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.send(invalid));

        verifyNoInteractions(gateway, status);
    }

    @Test
    void synchronousRegistrationErrorCompletesExceptionally()
            throws Exception {

        GatewayUnavailableException registrationError =
                new GatewayUnavailableException("Registration rejected");

        doThrow(registrationError)
                .when(gateway)
                .deliver(
                        eq(request()),
                        any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> future.get(1, TimeUnit.SECONDS));

        assertSame(registrationError, observed.getCause());
        verifyNoInteractions(status);
    }

    @Test
    void callbacksFromDifferentRequestsCanArriveOutOfOrder()
            throws Exception {

        Map<String, DeliveryCallback> callbacks =
                new HashMap<>();

        doAnswer(invocation -> {
            DeliveryRequest sent = invocation.getArgument(
                    0, DeliveryRequest.class);

            DeliveryCallback callback = invocation.getArgument(
                    1, DeliveryCallback.class);

            callbacks.put(sent.messageId(), callback);
            return null;
        }).when(gateway).deliver(
                any(DeliveryRequest.class),
                any(DeliveryCallback.class));

        CompletableFuture<DeliveryResult> first =
                service.send(request("MSG-A"));

        CompletableFuture<DeliveryResult> second =
                service.send(request("MSG-B"));

        assertFalse(first.isDone());
        assertFalse(second.isDone());

        callbacks.get("MSG-B").onSuccess(
                new DeliveryReceipt("PROV-B"));

        assertEquals(
                new DeliveryResult("MSG-B", "PROV-B"),
                second.get(1, TimeUnit.SECONDS));
        assertFalse(first.isDone());

        GatewayUnavailableException failure =
                new GatewayUnavailableException("A failed");

        callbacks.get("MSG-A").onFailure(failure);

        ExecutionException observed = assertThrows(
                ExecutionException.class,
                () -> first.get(1, TimeUnit.SECONDS));

        assertSame(failure, observed.getCause());

        verify(status).markSent("MSG-B", "PROV-B");
        verify(status).markFailed(
                "MSG-A", "GatewayUnavailableException");
    }

    @Test
    void callbackCanRunOnAnotherThreadWithoutSleeping()
            throws Exception {

        CompletableFuture<DeliveryResult> future =
                service.send(request());

        ArgumentCaptor<DeliveryCallback> captor =
                ArgumentCaptor.forClass(DeliveryCallback.class);

        verify(gateway).deliver(
                eq(request()), captor.capture());

        assertFalse(future.isDone());

        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<?> task = executor.submit(
                    () -> captor.getValue().onSuccess(
                            new DeliveryReceipt("PROV-9")));

            task.get(1, TimeUnit.SECONDS);

            assertEquals(
                    new DeliveryResult("MSG-42", "PROV-9"),
                    future.get(1, TimeUnit.SECONDS));

            verify(status).markSent("MSG-42", "PROV-9");
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

Bộ mã có **10 test**, không dùng hệ thống ngoài hay sleep. `MockitoExtension` cung cấp mock riêng cho mỗi test, và `@BeforeEach` tạo SUT mới. Tất cả state callback nằm trong từng lần gửi.

### 9.1. Đọc test thành công theo vòng đời

- **Create:** tạo mock gateway/status và SUT thật.
- **Stub:** `doAnswer` mô phỏng provider gọi `onSuccess`.
- **Act:** `service.send(request)`.
- **Assert:** kiểm tra `DeliveryResult` từ future.
- **Verify:** `markSent` đúng ID và không có `markFailed`.

Test thất bại dùng `onFailure`, assert **cause** từ future exceptional và verify `markFailed`. Test delayed thêm giai đoạn **pending** và **trigger callback** do test điều khiển.

### 9.2. Test hai callback đến đảo thứ tự

`callbacksFromDifferentRequestsCanArriveOutOfOrder` lưu callback theo `messageId` và cố tình hoàn tất B trước A. Test chứng minh outcome và status của hai request không bị ghép nhầm, **không cần chạy nhiều thread thật** cho một quy tắc ánh xạ dữ liệu.

### 9.3. Vì sao không reset giữa các test?

Mỗi test được cấp mock mới qua `MockitoExtension`. Không cần `reset(gateway)` hay `reset(status)`. Một Map hay captor được tạo trong test cũng không bị chia sẻ giữa các test.

## 10. Dùng future để assert kết quả và lỗi

Khi future hoàn thành thành công:

~~~java
DeliveryResult result =
        future.get(1, TimeUnit.SECONDS);

assertEquals(
        new DeliveryResult("MSG-42", "PROV-9"),
        result);
~~~

Khi SUT gọi `outcome.completeExceptionally(error)`, `CompletableFuture.get` ném `ExecutionException`, lỗi gốc nằm tại `getCause()`:

~~~java
ExecutionException observed = assertThrows(
        ExecutionException.class,
        () -> future.get(1, TimeUnit.SECONDS));

assertSame(originalFailure, observed.getCause());
~~~

Nếu dùng `join()`, lỗi thường được bọc trong `CompletionException`:

~~~java
CompletionException observed = assertThrows(
        CompletionException.class,
        future::join);
~~~

`join()` không có tham số timeout; với callback có khả năng không bao giờ đến, `get(timeout)` giúp test thất bại hữu hạn thay vì bị kẹt vô hạn.

### 10.1. get(timeout) không phải sleep

`future.get(1, TimeUnit.SECONDS)` trả về **ngay khi future hoàn thành**. Một giây chỉ là giới hạn trên khi xảy ra bug. Đây không phải “đợi một giây cho chắc” như `Thread.sleep(1000)`.

### 10.2. assert isDone chưa đủ

~~~java
assertTrue(future.isDone());
~~~

không cho biết future thành công hay lỗi, cause là gì, hoặc status đã được ghi đúng nhánh không. Kiểm tra kết quả/cause và side effect mới bảo vệ logic nghiệp vụ.

### 10.3. doThrow khác onFailure

~~~java
doThrow(new GatewayUnavailableException("Registration rejected"))
        .when(gateway)
        .deliver(eq(request), any(DeliveryCallback.class));
~~~

mô phỏng **`gateway.deliver` ném ngay khi đăng ký**. Nó **không gọi** `callback.onFailure`. Trong hợp đồng của bài, registration error hoàn thành future exceptional nhưng **không** gọi `markFailed`.

Muốn test nhánh callback failure, bắt buộc kích hoạt `onFailure` bằng `doAnswer` hoặc callback đã capture.

## 11. Callback đồng bộ và reentrant

Một SDK có thể callback ngay khi `deliver` được gọi:

~~~mermaid
sequenceDiagram
    participant Caller
    participant S as DeliveryService
    participant G as Gateway mock
    participant C as Callback thật

    Caller->>S: send(request)
    S->>G: deliver(request, callback)
    G->>C: onSuccess(receipt) từ doAnswer
    C-->>S: Ghi status, complete future
    G-->>S: return void
    S-->>Caller: future đã hoàn tất
~~~

Vì thế SUT phải khởi tạo future và state trước lời gọi gateway. Nếu implementation chỉ khởi tạo future **sau** `deliver`, callback reentrant có thể sử dụng tham chiếu chưa sẵn sàng.

Không dùng field `currentFuture` hoặc `currentCallback` chung cho nhiều request trong một singleton service mà không có một state machine được đồng bộ và ánh xạ theo ID. Biến local capture trong callback đơn giản hơn cho kịch bản mỗi request có một future.

## 12. Captor và lịch callback đảo thứ tự

Hai thứ tự cần phân biệt:

1. **Đăng ký request:** A đến trước B.
2. **Hoàn thành callback:** B có thể đến trước A.

Trong test:

~~~java
Map<String, DeliveryCallback> callbacks =
        new HashMap<>();

doAnswer(invocation -> {
    DeliveryRequest request =
            invocation.getArgument(0, DeliveryRequest.class);
    DeliveryCallback callback =
            invocation.getArgument(1, DeliveryCallback.class);

    callbacks.put(request.messageId(), callback);
    return null;
}).when(gateway).deliver(
        any(DeliveryRequest.class),
        any(DeliveryCallback.class));
~~~

Sau khi đăng ký hai request:

~~~java
CompletableFuture<DeliveryResult> a =
        service.send(request("MSG-A"));

CompletableFuture<DeliveryResult> b =
        service.send(request("MSG-B"));

callbacks.get("MSG-B")
        .onSuccess(new DeliveryReceipt("PROV-B"));

assertFalse(a.isDone());

callbacks.get("MSG-A")
        .onFailure(new GatewayUnavailableException("A failed"));
~~~

Test nên assert **mỗi kết quả gắn với đúng messageId**, thay vì yêu cầu request đăng ký trước phải hoàn thành trước.

`HashMap` ở đây chỉ được truy cập trên thread test trong lịch mô phỏng tuần tự. Nếu có nhiều thread cùng ghi callback, dùng cấu trúc thread-safe hoặc đồng bộ phù hợp và quản lý thời điểm đọc, không dùng chung một static Map giữa các test.

## 13. Callback trên worker thread: kiểm tra mà không sleep

Test `callbackCanRunOnAnotherThreadWithoutSleeping` lấy callback bằng captor rồi tạo một executor có một thread:

~~~java
ExecutorService executor =
        Executors.newSingleThreadExecutor();

try {
    Future<?> task = executor.submit(
            () -> callback.onSuccess(
                    new DeliveryReceipt("PROV-9")));

    task.get(1, TimeUnit.SECONDS);

    assertEquals(
            expected,
            outcome.get(1, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
}
~~~

Trong test đầy đủ, `callback` chính là `captor.getValue()` sau khi `verify(gateway).deliver(...)`. Không tự tạo callback mới.

### 13.1. Tại sao đợi Future<?> của worker?

`task.get(timeout)` xác nhận công việc callback trên worker đã kết thúc hoặc báo lỗi, và đưa exception từ worker về test dưới dạng `ExecutionException`. `outcome.get(timeout)` sau đó kiểm tra kết quả cuối cùng mà SUT cam kết cho caller.

Nếu chỉ viết:

~~~java
executor.submit(() -> callback.onSuccess(receipt));

verify(status).markSent("MSG-42", "PROV-9");
~~~

verification có thể xảy ra **trước** khi worker được lên lịch, dẫn tới test flaky. Đây là lỗi về synchronization, không phải vì Mockito không ghi nhận lời gọi.

### 13.2. Cleanup thread/executor

Test tạo executor phải dọn nó. Với Java 17:

~~~java
ExecutorService executor =
        Executors.newSingleThreadExecutor();

try {
    // Submit, chờ kết quả, assert.
} finally {
    executor.shutdownNow();
}
~~~

`shutdownNow` không phải rollback tác dụng đã xảy ra, và không bảo đảm có thể dừng ngay mọi tác vụ; vì vậy nên **chờ task kết thúc một cách có giới hạn** trước khi cleanup. Nếu cần graceful shutdown, có thể `shutdown()` rồi `awaitTermination(...)` theo yêu cầu riêng.

Đừng để callback vẫn chạy sau khi test kết thúc, vì nó có thể gọi mock đang được test khác sử dụng hoặc gây lỗi rất khó lặp lại.

### 13.3. Không thay stubbing khi worker còn sử dụng mock

Đặt Mockito stubbing **trước** khi kích hoạt callback có thể chạy trên thread khác. Đợi completion rồi mới verify. Việc vừa `reset(mock)`, vừa re-stub hoặc xóa lịch sử trong lúc worker gọi mock không phải cách tổ chức test an toàn.

Một số interaction trên mock từ thread khác vẫn có thể được ghi lại, nhưng phải có quan hệ đồng bộ rõ trước assertion. Cố định lịch hoàn tất giúp test đáng tin hơn việc tăng timeout một cách tùy ý.

## 14. Vì sao Thread.sleep và verify(timeout) không đồng nghĩa hoàn tất?

Anti-pattern:

~~~java
service.send(request);

Thread.sleep(100);

verify(status).markSent("MSG-42", "PROV-9");
~~~

Test giả định công việc sẽ xong sau 100 ms. Nếu CI bận, scheduler trì hoãn hoặc provider mock không thực sự gọi callback, test có thể fail ngẫu nhiên. Nếu máy nhanh, test vẫn chờ dư.

Khi SUT expose future, ưu tiên:

~~~java
CompletableFuture<DeliveryResult> outcome =
        service.send(request);

// Callback phải được trigger trong fixture trước hoặc trong lúc chờ.
DeliveryResult actual =
        outcome.get(1, TimeUnit.SECONDS);

assertEquals(expected, actual);
verify(status).markSent("MSG-42", "PROV-9");
~~~

**Điều kiện:** fixture phải làm callback được kích hoạt. Nếu gateway mock không gọi callback và test cũng không trigger qua captor, future sẽ pending và `get(timeout)` sẽ ném `TimeoutException`. Đây là tín hiệu bug/test setup, không phải chứng cứ provider đã thất bại.

### 14.1. Khi không có future: CountDownLatch

Một API callback truyền ra listener có thể không trả future. Khi đó dùng một completion signal có giới hạn:

~~~java
CountDownLatch callbackFinished = new CountDownLatch(1);

doAnswer(invocation -> {
    DeliveryCallback callback = invocation.getArgument(
            1, DeliveryCallback.class);

    callback.onSuccess(new DeliveryReceipt("PROV-9"));
    callbackFinished.countDown();

    return null;
}).when(gateway).deliver(
        eq(request),
        any(DeliveryCallback.class));

service.send(request);

assertTrue(
        callbackFinished.await(1, TimeUnit.SECONDS));
~~~

Cần import `java.util.concurrent.CountDownLatch`, `java.util.concurrent.TimeUnit` và static import `assertTrue`. Đoạn này minh họa latch; với `DeliveryService` đầy đủ, chờ `outcome` là cách thể hiện kết quả tự nhiên hơn.

**Đặt tín hiệu sau công việc cần đợi.** Nếu `countDown()` xảy ra trước khi SUT cập nhật trạng thái, test vẫn có thể race với các side effect đến sau.

### 14.2. Mockito timeout verification hữu ích nhưng có giới hạn

Mockito có:

~~~java
verify(status, timeout(1000))
        .markSent("MSG-42", "PROV-9");
~~~

Đây là cách chờ tới khi **một invocation phù hợp được ghi nhận**. Nó không nhất thiết chứng minh toàn bộ callback pipeline đã hoàn tất, future đã complete, hay hậu quả ngoài đã được commit.

Khi có completion signal đáng tin, chờ signal rồi assert và verify thường rõ hơn. `verify(timeout(...))` chỉ nên dùng khi interaction chính là tín hiệu quan sát có ý nghĩa, và đã cân nhắc các side effect khác có thể tiếp tục chạy.

## 15. Callback trùng và yêu cầu at-most-once

Giả sử provider vô tình gọi:

~~~java
callback.onSuccess(new DeliveryReceipt("PROV-9"));
callback.onFailure(new GatewayUnavailableException("duplicate"));
callback.onSuccess(new DeliveryReceipt("PROV-10"));
~~~

Nếu SUT không có kiểm soát, có thể:

- Ghi `markSent` hai lần với hai provider ID.
- Ghi `markFailed` sau khi đã ghi thành công.
- Phát event hoặc ghi hóa đơn trùng lặp.
- Tạo trạng thái mâu thuẫn giữa hệ thống ngoài và database.

Trong `DeliveryService`, mỗi request tạo:

~~~java
AtomicBoolean terminal = new AtomicBoolean(false);
~~~

và mỗi callback:

~~~java
if (!terminal.compareAndSet(false, true)) {
    return;
}
~~~

chỉ **tín hiệu đầu tiên** được xử lý. Test `laterDuplicateFailureDoesNotOverrideSuccess` và `laterSuccessDoesNotOverrideFirstFailure` bảo vệ hai thứ tự phổ biến.

### 15.1. Cái gì được bảo đảm, cái gì không?

| Cấp độ | Có được bảo đảm bởi AtomicBoolean local? |
| --- | --- |
| Một lần `send` chỉ chấp nhận một callback terminal | Có |
| Hai thread cùng callback không vượt qua CAS đồng thời | Có |
| Một callback accepted dẫn đến một lần xử lý status theo logic mẫu | Có, nếu execution không crash giữa các bước |
| Provider chỉ gửi đúng một request trong toàn hệ thống | Không |
| DB commit exactly-once khi ứng dụng restart | Không |
| Callback không đến trễ hoặc không bị gửi lại sau restart | Không |
| Sự kiện xuyên nhiều JVM không bao giờ bị trùng | Không |

**At-most-once processing local khác exactly-once delivery phân tán.** Với hệ thống thật, dùng idempotency key và trạng thái durable, xác định retry/compensation, rồi kiểm tra qua integration test thích hợp.

### 15.2. First-wins không phải hợp đồng mặc định của mọi SDK

Có SDK phát nhiều sự kiện **không-terminal**, ví dụ `onProgress`, `onRetryScheduled`, rồi mới gửi `onSuccess` hoặc `onFailure` terminal. Nếu SUT xem mọi callback đầu tiên là terminal, nó có thể kết thúc quá sớm.

Trước khi áp dụng mẫu CAS, xác định callback nào là terminal, callback nào là progress; thiết kế state machine tương ứng.

## 16. Các nhánh lỗi sâu hơn: receipt và status store

Bộ test chính có success/failure, nhưng một callback thành công vẫn có thể mang dữ liệu không hợp lệ:

~~~java
callback.onSuccess(null);
~~~

hoặc:

~~~java
callback.onSuccess(new DeliveryReceipt(" "));
~~~

Trong code mẫu, SUT trả future exceptional với `IllegalArgumentException` và không ghi status:

~~~java
CompletableFuture<DeliveryResult> future =
        service.send(request);

ArgumentCaptor<DeliveryCallback> captor =
        ArgumentCaptor.forClass(DeliveryCallback.class);

verify(gateway).deliver(eq(request), captor.capture());

captor.getValue().onSuccess(new DeliveryReceipt(" "));

ExecutionException error = assertThrows(
        ExecutionException.class,
        () -> future.get(1, TimeUnit.SECONDS));

assertInstanceOf(
        IllegalArgumentException.class,
        error.getCause());

verifyNoInteractions(status);
~~~

Cần static import `org.junit.jupiter.api.Assertions.assertInstanceOf` cho đoạn này.

### 16.1. Store ném lỗi khi markSent

Khi `status.markSent(...)` ném `RuntimeException`, callback bắt nó và hoàn thành future exceptional, tránh future treo mãi:

~~~java
doThrow(new IllegalStateException("DB unavailable"))
        .when(status)
        .markSent("MSG-42", "PROV-9");
~~~

Sau đó trigger `onSuccess`; assert future exceptional và kiểm tra exception. Không tự giả định provider phải gửi lại thông báo vì status store lỗi: provider có thể đã chấp nhận thao tác, cần chính sách reconciliation/idempotency riêng.

### 16.2. Store ném lỗi khi markFailed

Nếu `status.markFailed(...)` cũng lỗi, code mẫu dùng `storageError` làm exceptional cause. Điều này có thể che đi lỗi gốc từ provider; đây là **chính sách minh họa** chứ không nhất thiết phù hợp mọi domain.

Một thiết kế production có thể giữ cả hai lỗi, dùng suppressed exception, outbox hoặc dead-letter queue. Viết test cho chính sách đã được quyết định, không tự suy diễn.

### 16.3. Null error trong onFailure

Nếu provider vi phạm hợp đồng và gọi `onFailure(null)`, code tạo `IllegalStateException("Callback failure without cause")` để future vẫn có cause có nghĩa.

Đây là một đường lỗi khác với receipt không hợp lệ: nó vẫn đi qua `markFailed` và hoàn thành future exceptional theo contract mẫu.

## 17. Lịch chạy, happens-before và race condition

Khi callback chạy trên thread pool, cần phân biệt:

1. **Thứ tự đăng ký:** request A được gửi trước B.
2. **Thứ tự provider phản hồi:** B có thể hoàn tất trước A.
3. **Thứ tự side effect và future complete:** tùy code SUT, một số công việc có thể tiếp diễn sau khi future hoàn thành.

Ở đây `markSent/markFailed` chạy trước `outcome.complete(...)`. `future.get(timeout)` là một điểm đồng bộ hợp lý để test quan sát kết quả và các thao tác đã thực hiện trước complete.

Nếu đổi code thành:

~~~java
outcome.complete(result);
status.markSent(messageId, providerId);
~~~

caller có thể thấy future hoàn tất nhưng status vẫn đang ghi. Test verify ngay sau `get` có thể race. Cần mô tả chính xác future đại diện cho **mức độ hoàn tất nào**, và thiết kế theo hợp đồng ấy.

### 17.1. Dùng hai latch để điều khiển một điểm race cụ thể

Nếu cần kiểm tra future còn pending khi worker đã được tạo nhưng chưa được phép gọi callback:

~~~java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

Future<?> task = executor.submit(() -> {
    started.countDown();

    try {
        if (!release.await(1, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Test worker was not released");
        }
    } catch (InterruptedException error) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(error);
    }

    callback.onSuccess(new DeliveryReceipt("PROV-9"));
});
~~~

Phía test:

~~~java
assertTrue(started.await(1, TimeUnit.SECONDS));
assertFalse(outcome.isDone());

release.countDown();
task.get(1, TimeUnit.SECONDS);
assertEquals(expected, outcome.get(1, TimeUnit.SECONDS));
~~~

**Bắt buộc có cleanup:** trong `finally`, luôn gọi `release.countDown()` để không giữ worker bị kẹt nếu assertion trước release thất bại, đồng thời shutdown executor. Đoạn trên là mô tả các phần của một test nâng cao, không phải class hoàn chỉnh để copy từng mảnh ngoài ngữ cảnh.

Với kịch bản success/failure bình thường, captor rồi gọi callback trực tiếp vừa dễ đọc vừa ổn định hơn việc khởi tạo thread thật.

### 17.2. Không cố áp đặt thứ tự không thuộc nghiệp vụ

Nếu domain không yêu cầu A hoàn tất trước B, không viết test phụ thuộc thứ tự scheduling đó. Test cần kiểm tra **mỗi callback gắn đúng request**; đừng biến lịch tình cờ của JVM thành một quy tắc nghiệp vụ.

## 18. Timeout và cancellation cần hợp đồng riêng

Nếu gateway mock không callback và không ném lỗi đăng ký:

~~~java
CompletableFuture<DeliveryResult> outcome =
        service.send(request);
~~~

thì outcome có thể pending vô thời hạn. Trong test:

~~~java
assertThrows(
        TimeoutException.class,
        () -> outcome.get(50, TimeUnit.MILLISECONDS));
~~~

chỉ kiểm tra **test đã chờ quá giới hạn**. Nó **không** khiến future tự hoàn thành exceptional, không hủy request tại gateway, không gọi `markFailed`.

### 18.1. Timeout ở production là một sự kiện terminal riêng

Một service thực có thể cần định nghĩa:

- Deadline dựa trên `Clock` hay một nguồn đo thời gian trôi?
- Scheduler nào sẽ kích hoạt timeout?
- Callback tới sau timeout có bị bỏ qua?
- Timeout có ghi `markFailed` hay chỉ trả lỗi cho caller?
- Có tự retry và có cần idempotency key không?
- Lỗi timeout có nghĩa provider thất bại, hay trạng thái **chưa biết**?

Nếu đưa timeout vào state machine, timeout sẽ cạnh tranh với `onSuccess` và `onFailure`. Cần test chính sách ai thắng, và bảo đảm không tạo tác động status hai lần.

**Bài này không tự thêm timeout production vào `DeliveryService`**, bởi đề tài trực tiếp là điều khiển callback success/failure. Lý do là timeout và hủy thao tác cần một hợp đồng nghiệp vụ rõ.

### 18.2. Cancel future không tự hủy gateway

~~~java
outcome.cancel(true);
~~~

chỉ tác động tới future của caller theo API `CompletableFuture`. Nó không mặc nhiên gửi hủy đến SDK/network. Trong code bài, một callback đến sau cancellation vẫn có thể chạy logic ghi status, vì `terminal` chưa được liên kết với cancellation.

Nếu yêu cầu nghiệp vụ là “hủy request tại provider”, cần một handle hoặc cancellation API do gateway cung cấp và test riêng tương tác ấy. Không coi `future.cancel` là bảo đảm mạng đã ngừng gửi.

## 19. Một biến thể: SUT nhận ResultHandler từ caller

Không phải mọi SUT đều trả `CompletableFuture`. Một facade có thể nhận callback của caller rồi **chuyển tiếp** callback từ gateway:

~~~java
interface ResultHandler {
    void success(String providerId);
    void failure(Throwable error);
}

final class DeliveryFacade {
    private final DeliveryGateway gateway;

    DeliveryFacade(DeliveryGateway gateway) {
        this.gateway = gateway;
    }

    void send(DeliveryRequest request, ResultHandler handler) {
        gateway.deliver(request, new DeliveryCallback() {
            @Override
            public void onSuccess(DeliveryReceipt receipt) {
                handler.success(receipt.providerId());
            }

            @Override
            public void onFailure(Throwable error) {
                handler.failure(error);
            }
        });
    }
}
~~~

Test có thể dùng:

1. `ResultHandler handler = mock(ResultHandler.class)` — callback **của caller**, cần verify.
2. `DeliveryFacade service = new DeliveryFacade(gateway)` — SUT thật.
3. `service.send(request, handler)`.
4. `ArgumentCaptor<DeliveryCallback>` capture callback **SUT tạo cho gateway**.
5. Trigger `onSuccess` rồi `verify(handler).success("PROV-9")`.
6. Hoặc trigger `onFailure(error)` rồi `verify(handler).failure(error)`.

Đây là trường hợp **có lý do để mock một callback**: observer được caller đưa vào là một collaborator. Còn callback nội bộ do SUT tạo vẫn phải được kích hoạt thật để chạy logic forwarding.

### 19.1. Chọn mức verification

Với facade, hợp đồng có thể là “chuyển success/failure đúng dữ liệu”. Không cần verify thứ tự từng helper hay cách lambda được tạo. `verify(handler).success(...)` và `verify(handler, never()).failure(...)` sau trigger đủ khi test nhánh thành công.

Nếu API yêu cầu callback được gọi đúng một lần dù provider báo trùng, cần logic guard trong facade và test tương ứng. Ví dụ facade đơn giản ở trên **chưa có guard**; không nên tuyên bố nó đã đảm bảo at-most-once.

## 20. Mockito API và những bẫy matcher/captor

| API | Công dụng | Điểm cần lưu ý |
| --- | --- | --- |
| `doAnswer(...).when(gateway).deliver(...)` | Tạo callback success/failure hay giữ callback | Đúng cho phương thức void |
| `doThrow(...).when(gateway).deliver(...)` | Mô phỏng exception đồng bộ lúc đăng ký | Không kích hoạt `onFailure` |
| `ArgumentCaptor<DeliveryCallback>` | Lấy callback từ lời gọi gateway | Capture sau Act qua verify |
| `verify(gateway).deliver(...)` | Chứng minh request đã đăng ký | Không chứng minh callback đã đến |
| `verify(status).markSent(...)` | Xác minh side effect khi thành công | Chờ callback/complete trước verify |
| `verify(status).markFailed(...)` | Xác minh side effect khi lỗi | Kiểm tra cause và messageId |
| `verifyNoInteractions(status)` | Cấm mọi tác động status | Có ý nghĩa ở trạng thái pending |
| `verify(status, timeout(n))` | Đợi một invocation phù hợp | Không thay thế future/completion signal |
| `when(mock.nonVoid()).thenReturn(...)` | Stub method trả value | Không dùng trực tiếp với void deliver |

### 20.1. Dùng eq và any nhất quán

Đúng:

~~~java
doAnswer(answer)
        .when(gateway)
        .deliver(
                eq(request),
                any(DeliveryCallback.class));
~~~

Sai:

~~~java
// Trộn giá trị thô với matcher trong cùng lời gọi.
doAnswer(answer)
        .when(gateway)
        .deliver(
                request,
                any(DeliveryCallback.class));
~~~

Mockito yêu cầu mọi đối số trong cùng invocation được viết bằng matcher khi đã dùng matcher cho một đối số. `eq(request)` giữ yêu cầu kiểm tra đúng dữ liệu, `any(DeliveryCallback.class)` chỉ khớp callback có đúng kiểu, không null.

### 20.2. Matcher quá rộng che sai request

~~~java
verify(gateway).deliver(
        any(DeliveryRequest.class),
        any(DeliveryCallback.class));
~~~

có thể pass dù SUT chuyển sai `messageId`, `destination` hoặc `body`. Nếu request là phần hợp đồng, dùng `eq(expectedRequest)` hoặc `ArgumentCaptor<DeliveryRequest>` để kiểm tra các trường.

### 20.3. Không dùng captor trước Act

Chỉ khi SUT đã gọi gateway, Mockito mới có invocation để capture. Làm rõ vòng đời:

~~~text
Arrange -> service.send(request) -> verify(gateway).deliver(...capture())
        -> callback.onSuccess(...) -> Assert/Verify
~~~

Không đưa mock callback vào SUT rồi tự gọi callback khác; test phải thực thi chính implementation của SUT.

### 20.4. Chú ý strict stubbing

Với `MockitoExtension`, stub không được sử dụng có thể gây `UnnecessaryStubbingException`. Test validation hoặc deferred callback **không cần doAnswer**; test immediate success/failure mới cần.

Đừng bật `lenient()` chỉ vì một test không dùng stub đã đặt trong `@BeforeEach`. Giữ setup chỉ để lắp SUT; đặt stub trong chính test cần nó.

## 21. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Gateway được verify nhưng nhánh success không chạy | Callback chưa được kích hoạt | `doAnswer` hoặc capture rồi `onSuccess` |
| Test callback failure dùng `doThrow` trên gateway | Đang mô phỏng registration error | Gọi `callback.onFailure` |
| `when(gateway.deliver(...))` không biên dịch | Method trả `void` | Dùng `doAnswer`/`doThrow` |
| Future pending mãi | Không có callback hoặc code SUT không complete | Trigger callback; chờ bằng `get(timeout)` |
| Assertion trên future pass nhưng status chưa xong | Future complete trước side effect | Xác định hoàn tất theo contract, đồng bộ đúng |
| Verify ngay sau submit flaky | Worker chưa chạy callback | Chờ `Future<?>` hoặc outcome |
| Hai request nhận nhầm kết quả | SUT có shared callback/future field | State riêng mỗi request, map theo ID |
| Một request ghi hai trạng thái | Callback trùng hoặc race | Terminal guard theo hợp đồng |
| `AtomicBoolean` mà vẫn duplicate qua restart | Guard chỉ local JVM | Idempotency durable |
| `markSent` lỗi làm future treo | Callback không xử lý exception của store | Complete exceptionally có kiểm soát |
| Receipt null dẫn đến NPE khó hiểu | Không validate callback payload | Validate và assert error path |
| Mockito báo matcher misuse | Trộn `eq` với argument thô | Dùng matcher cho mọi tham số |
| Captor không có value | Chưa có invocation hoặc capture trước Act | Gọi SUT rồi verify/capture |
| Callback task còn chạy sau test | Chưa chờ task/shutdown executor | Wait bounded và cleanup |
| Test riêng pass, cả suite fail | Dùng chung mock/Map/Answer/callback | Fixture mới mỗi test |
| `future.cancel` mà gateway vẫn gửi | Cancel chỉ tác động future | Thiết kế cancellation gateway |
| Test pass nhưng provider thật lỗi | Chỉ mock adapter, chưa integration test | Test contract/adapter riêng |

### 21.1. Debug theo năm lớp

**Lớp 1 — Registration:** SUT có thực sự gọi `gateway.deliver` với đúng request và callback không?

**Lớp 2 — Trigger:** Ai gọi `onSuccess`/`onFailure`? `doAnswer`, captor hay worker? Có chờ đúng tín hiệu chưa?

**Lớp 3 — State:** Future pending, completed hay completed exceptionally? Với lỗi, cause có đúng không?

**Lớp 4 — Side effect:** `markSent`/`markFailed` được gọi khi nào và với dữ liệu gì? Có tác động bị cấm không?

**Lớp 5 — Concurrency:** Có shared state, duplicate callback, cancellation hoặc thread còn chạy sau test không?

Không bắt đầu bằng tăng `Thread.sleep` hay timeout nếu chưa kiểm tra các tầng này.

## 22. Bài tập thực hành

### Bài 1 — doAnswer thành công

Stub `DeliveryGateway.deliver` bằng `doAnswer`, lấy callback index `1` và gọi `onSuccess(new DeliveryReceipt("PROV-42"))`. Assert `DeliveryResult` và verify `markSent`.

### Bài 2 — doAnswer thất bại

Kích hoạt `onFailure(new GatewayUnavailableException("timeout"))`. Assert `ExecutionException.getCause()` là error gốc, verify `markFailed` và cấm `markSent`.

### Bài 3 — Registration error khác callback error

Viết một test dùng `doThrow` trên `gateway.deliver`, một test dùng `doAnswer` gọi `onFailure`. So sánh future và tương tác status store.

### Bài 4 — Capture callback, kiểm tra pending

Không stub gateway. Gọi `service.send(request)`, capture callback, assert `future.isDone() == false` và `verifyNoInteractions(status)`. Gọi `onSuccess` rồi assert hoàn tất.

### Bài 5 — Callback lỗi trễ

Lấy callback bằng captor, gọi `onFailure` sau khi `send` trả về, assert exceptional cause và messageId khi ghi trạng thái.

### Bài 6 — Callback trùng

Lần lượt gọi `onSuccess("PROV-9")`, `onFailure(...)`, `onSuccess("PROV-10")` trên cùng callback; kiểm tra providerId ban đầu không bị đổi và store chỉ nhận success đầu.

### Bài 7 — Lỗi đến trước success

Gọi `onFailure` rồi `onSuccess`. Assert future giữ lỗi đầu tiên. Giải thích khi nào chính sách first-wins không phù hợp với SDK có sự kiện retry không-terminal.

### Bài 8 — Hai request đảo thứ tự

Lưu callback theo ID trong map; kích hoạt request B thành công trước khi request A thất bại. Kiểm tra mỗi future và status gắn đúng ID.

### Bài 9 — Worker thread không dùng sleep

Lấy callback bằng captor, chạy nó trên `ExecutorService`; chờ `Future.get(timeout)` và `outcome.get(timeout)`, rồi verify. Đóng executor trong `finally`.

### Bài 10 — Receipt không hợp lệ

Gọi `onSuccess(null)` hoặc receipt với providerId rỗng. Assert future exceptional và không có tương tác status.

### Bài 11 — Không nhận callback

Chỉ gọi SUT với gateway mock không có behavior. Assert future pending, thử `get(timeout)` nhận `TimeoutException`. Giải thích vì sao timeout của test không có nghĩa SUT đã tự timeout.

### Bài 12 — Callback forward tới caller

Dùng `DeliveryFacade` và `ResultHandler` ở mục 19; capture callback nội bộ, kích hoạt success/failure và verify handler mock được gọi tương ứng.

### Bài 13 — Race trong xử lý callback

Giả lập hai callback từ hai worker bằng một completion barrier/latch; sau khi cả hai hoàn tất, kiểm tra future chỉ có một terminal outcome và status không bị ghi hai nhánh. Phân biệt kiểm thử race local và bảo đảm exactly-once phân tán.

### Bài 14 — Chuyển một test flaky sang test xác định

Thay `Thread.sleep(100); verify(status).markSent(...)` bằng signal hoàn tất qua future hoặc latch. Giải thích vì sao tăng sleep lên 500 ms không loại bỏ race.

### Bài 15 — Thiết kế timeout/cancellation

Đề xuất interface deadline/scheduler/cancellation handle để mô hình hóa ba tín hiệu cạnh tranh success, failure và timeout. Xác định hành vi khi callback đến sau timeout; nêu unit test và integration test cần có.

## 23. Checklist kết thúc bài

- [ ] Hiểu khác biệt giữa đăng ký request và nhận kết quả qua callback.
- [ ] Giữ SUT thật; mock gateway và status store ở ranh giới I/O.
- [ ] Dùng `doAnswer` cho phương thức callback trả `void`.
- [ ] Lấy đúng callback do SUT tạo từ `InvocationOnMock.getArgument`.
- [ ] Biết `doThrow` trên gateway mô phỏng lỗi đăng ký, không phải callback failure.
- [ ] Dùng `ArgumentCaptor<Callback>` để giữ callback rồi kích hoạt sau.
- [ ] Kiểm tra future pending trước callback khi hợp đồng yêu cầu.
- [ ] Kiểm tra `onSuccess` dẫn đến result đúng và `markSent`.
- [ ] Kiểm tra `onFailure` dẫn đến cause đúng và `markFailed`.
- [ ] Phân biệt `ExecutionException` từ `get` và `CompletionException` từ `join`.
- [ ] Dùng `get(timeout)` thay chờ vô hạn hoặc `Thread.sleep`.
- [ ] Không verify khi worker mới được submit mà chưa đợi callback hoàn thành.
- [ ] Biết callback có thể đồng bộ reentrant hoặc được gọi từ worker thread.
- [ ] Mỗi request có callback/future/terminal state riêng.
- [ ] Biết duplicate callback cần terminal policy nhất quán.
- [ ] Không hiểu nhầm `AtomicBoolean` là bảo đảm exactly-once delivery xuyên nhiều JVM.
- [ ] Biết callback các request khác nhau có thể đến đảo thứ tự.
- [ ] Dùng `eq` và `any` đúng quy tắc, không che sai dữ liệu request.
- [ ] Không dùng static Map hoặc shared mock giữa nhiều test.
- [ ] Cleanup executor và latch khi tạo thread trong test.
- [ ] Không coi `CompletableFuture.cancel` là hủy request ở provider.
- [ ] Không suy luận việc ghi DB hoặc giao tới broker thật chỉ từ Mockito verification.
- [ ] Chỉ verify các tác động thuộc hợp đồng nghiệp vụ.
- [ ] Biết trường hợp cần integration test cho adapter, retry, timeout và idempotency.

**Ghi nhớ:** Với API trả kết quả qua callback, **verify lời gọi đăng ký chưa đủ để kiểm tra nhánh nghiệp vụ**. Dùng Mockito `doAnswer` để kích hoạt `onSuccess` hoặc `onFailure` ngay, hoặc `ArgumentCaptor` để giữ callback và chủ động kích hoạt sau. Kết hợp trạng thái pending, kết quả/cause của `CompletableFuture` và verification đối với tác động ngoài; đồng bộ bằng future, task hoặc latch thay cho `Thread.sleep`. Một unit test tốt giữ SUT thật, điều khiển được thời điểm callback và không phụ thuộc vào lịch mạng hay tốc độ CPU.


