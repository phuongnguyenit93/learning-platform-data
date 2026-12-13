# An toàn luồng khi sử dụng, khai báo hành vi và kiểm chứng mock

## 1. Vấn đề: một mock có thể được gọi từ nhiều luồng, nhưng test vẫn phải đồng bộ đúng

Trong unit test Java, Mockito thường thay thế repository, HTTP client hoặc cổng gửi thông báo để service thật có thể chạy mà không cần hạ tầng bên ngoài. Khi service dùng `ExecutorService`, `CompletableFuture` hoặc callback, **nhiều thread có thể cùng gọi một mock**.

Điều đó tạo ra ba hoạt động cần phân biệt:

1. **Khai báo hành vi (stubbing):** test viết `when(mock.method(...)).thenReturn(...)` hoặc `thenAnswer(...)`.
2. **Sử dụng mock (invocation):** production code, có thể chạy ở thread khác, gọi phương thức trên mock.
3. **Kiểm chứng (verification):** test viết `verify(mock).method(...)`, `ArgumentCaptor` hoặc `InOrder` để kiểm tra tương tác đã xảy ra.

Ba việc này không nên được thực hiện tùy tiện **đồng thời trên cùng một mock**. Mockito hỗ trợ mô hình thông thường là **cấu hình mock trước, cho các worker cùng sử dụng, chờ chúng kết thúc, rồi verify sau**. Nhưng việc thay đổi stubbing, reset hoặc verify trong lúc những thread khác đang tiếp tục dùng cùng mock có thể tạo race và kết quả kiểm thử khó đoán.

~~~text
                    JUnit test thread
                           |
                 Arrange: tạo mock,
                  khai báo stubbing
                           |
                   Khởi chạy worker
                     /           \
                    v             v
               Thread A       Thread B
                  |              |
                  +--- gọi cùng --+
                       mock
                  |              |
                  v              v
              Hoàn thành A    Hoàn thành B
                     \           /
                      v         v
               Chờ toàn bộ kết quả
                           |
                  Assert + verify
                           |
                     Dọn executor
~~~

Đây là nội dung trọng tâm của chương **Bất đồng bộ và đa luồng** thuộc module thực hành **test double và Mockito**: mock giúp cô lập dependency, nhưng **không thay thế việc đồng bộ các thread, không tự bảo vệ state trong `Answer`, và không chứng minh service thật không có race condition**.

**Nguyên tắc chính:** *stubbing trước khi chạy đồng thời, invocation trong các worker, verification sau một điểm đồng bộ xác định*.

## 2. Cần hiểu đúng “thread-safe” trong ngữ cảnh Mockito

Một câu nói chung chung như “Mockito thread-safe” hoặc “Mockito không thread-safe” đều có thể khiến người học dùng sai. Cần chia theo hoạt động:

| Hoạt động | Cách sử dụng được khuyến nghị | Cạm bẫy |
| --- | --- | --- |
| Các worker gọi cùng một mock đã cấu hình xong | Phù hợp với kiểu test dùng mock chung và các lời gọi đồng thời; chờ mọi worker hoàn tất trước khi assert lịch sử. | `Answer` tự viết có state không an toàn; phụ thuộc vào thứ tự gọi không được bảo đảm. |
| Test gọi `when(...).thenReturn(...)` | Làm trong giai đoạn Arrange, trước khi giao mock cho worker. | Cấu hình stub mới khi worker vẫn đang gọi mock là tình huống cần tránh. |
| Test gọi `verify(...)` hoặc `ArgumentCaptor` | Làm sau `Future.get(...)`, `CompletableFuture.allOf(...)` hoặc tín hiệu hoàn thành thích hợp. | Verify khi worker đang chạy có thể quan sát **lịch sử chưa hoàn chỉnh**. |
| Test gọi `reset(mock)` hoặc `clearInvocations(mock)` | Chỉ khi chắc chắn không có lời gọi đang diễn ra; thường tránh trong unit test thông thường. | Xóa cấu hình/lịch sử ngay khi worker vẫn đang sử dụng. |
| `Answer` ghi vào một collection/counter của test | Sử dụng cơ chế đồng bộ như `AtomicInteger`, `ConcurrentLinkedQueue` hoặc lock theo hợp đồng. | `ArrayList`/`HashMap` hoặc biến `int` chia sẻ không tự bảo đảm an toàn luồng. |
| Static mocking / construction mocking theo scope | Tạo, dùng và đóng trong thread sở hữu scope khi cần. | Không mặc định scope trên test thread áp dụng cho lời gọi ở worker thread. |

Các API stubbing và verification của Mockito không phải là **giao thức đồng bộ hóa nghiệp vụ**. Chúng không thay cho `CountDownLatch`, `Future.get`, `CompletableFuture` hoặc cơ chế điều phối mà test thật sự cần.

### Một mẫu dễ gây test giòn

~~~java
// Test thread:
when(gateway.send(any(Request.class))).thenReturn(ok);
service.dispatchAsync(request);

// SAI VỀ THỜI ĐIỂM: worker có thể chưa chạy.
verify(gateway).send(request);
~~~

Không thể khẳng định `verify` sẽ chạy sau worker chỉ vì code test được viết ở dòng dưới. `dispatchAsync` có thể mới **xếp task vào executor** rồi trả ngay; việc gọi `verify` lập tức có thể thất bại hoặc tình cờ thành công tùy lịch chạy.

Cách chắc chắn hơn: giữ `CompletableFuture` mà service trả về, chờ nó hoàn tất **bao gồm tương tác cần kiểm tra**, rồi mới verify.

## 3. Thiết kế test double và service cho ví dụ

Ta xét một service gửi yêu cầu giao hàng:

- `DeliveryGateway` là dependency bên ngoài: `send(Request)` trả `Receipt` hoặc ném exception.
- `AuditLog` ghi nhận mã yêu cầu **sau khi gateway chấp nhận**.
- `DeliveryService` là **đối tượng thật**. Nó gửi từng yêu cầu vào một `Executor` do caller cung cấp và trả `CompletableFuture<Receipt>`.

~~~text
DeliveryService.dispatch(request)
              |
              v
     Executor.execute(task)
              |
              v
       Worker thread chạy
              |
              v
      gatewayMock.send(req)
           /       \
       success     exception
          |           |
          v           v
   auditMock.record   Future thất bại
          |
          v
   Future hoàn thành
~~~

Việc inject `Executor` rất quan trọng: test không phải phụ thuộc vào một thread pool toàn cục khó kiểm soát. Ta có thể dùng `Executors.newFixedThreadPool(2)` để quan sát lời gọi đồng thời, hoặc `newSingleThreadExecutor()` khi hợp đồng thật sự yêu cầu thứ tự xử lý tuần tự.

**Không mock chính `DeliveryService`.** Mục tiêu là kiểm tra logic thật: gửi yêu cầu, xử lý kết quả, chỉ ghi audit trên thành công và trả về một future phản ánh kết quả.

### Hợp đồng của các kịch bản

1. Hai yêu cầu có thể gọi cùng một `DeliveryGateway` mock từ hai thread mà không cần cấu hình lại mock trong lúc worker chạy.
2. Khi cả hai worker đang bị chặn trong gateway giả, chưa được có lời gọi audit.
3. Khi các future kết quả đã hoàn thành, test xác minh mỗi yêu cầu đã được gửi và ghi audit chính xác.
4. Một yêu cầu gửi trước vẫn có thể hoàn thành sau yêu cầu gửi sau; test không được mặc định thứ tự hoàn tất.
5. Gateway ném lỗi ở một worker không làm test giả định các worker khác cũng thất bại.
6. Một `Answer` có counter dùng chung phải quản lý cập nhật đồng thời đúng cách.
7. Chỉ khi executor cam kết xử lý tuần tự, test mới nên bắt buộc thứ tự tương tác tương ứng.

## 4. Ví dụ hoàn chỉnh JUnit 5 và Mockito

Ví dụ dùng **Java 17**, **JUnit Jupiter 5** và **Mockito 5**. Trong dự án Maven có JUnit Platform/Surefire phù hợp, có thể khai báo các dependency minh họa:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Đây là bộ phiên bản được ghim để minh họa, **không** phải khẳng định các bản mới nhất. Mã sau không cần Spring, HTTP server hay database thật.

### 4.1. File Java tự chứa

Tạo `src/test/java/demo/ConcurrentMockSafetyTest.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ConcurrentMockSafetyTest {

    record Request(String id) {}
    record Receipt(String id, boolean accepted) {}

    interface DeliveryGateway {
        Receipt send(Request request);
    }

    interface AuditLog {
        void record(String requestId);
    }

    static final class DeliveryService {
        private final DeliveryGateway gateway;
        private final AuditLog audit;
        private final Executor executor;

        DeliveryService(
                DeliveryGateway gateway,
                AuditLog audit,
                Executor executor) {
            this.gateway = gateway;
            this.audit = audit;
            this.executor = executor;
        }

        CompletableFuture<Receipt> dispatch(Request request) {
            if (request == null
                    || request.id() == null
                    || request.id().isBlank()) {
                return CompletableFuture.failedFuture(
                    new IllegalArgumentException(
                        "Yêu cầu không hợp lệ"));
            }

            return CompletableFuture.supplyAsync(() -> {
                Receipt receipt = gateway.send(request);

                if (receipt.accepted()) {
                    audit.record(request.id());
                }

                // Future chỉ hoàn thành sau các thao tác ở trên.
                return receipt;
            }, executor);
        }
    }

    @Mock
    DeliveryGateway gateway;

    @Mock
    AuditLog audit;

    @Test
    void workersUseOneStubbedMockThenTestVerifiesAfterCompletion()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch enteredGateway = new CountDownLatch(2);
        CountDownLatch releaseGateway = new CountDownLatch(1);

        try {
            // ARRANGE: cấu hình TRƯỚC khi worker được chạy.
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);

                    enteredGateway.countDown();

                    if (!releaseGateway.await(
                            10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "Test chưa mở cổng gateway");
                    }
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            Request first = new Request("A");
            Request second = new Request("B");

            CompletableFuture<Receipt> a =
                service.dispatch(first);
            CompletableFuture<Receipt> b =
                service.dispatch(second);

            // Hai worker đã vào Answer và đang chờ.
            assertTrue(enteredGateway.await(
                10, TimeUnit.SECONDS));
            assertFalse(a.isDone());
            assertFalse(b.isDone());
            verifyNoInteractions(audit);

            // Cho cả hai worker tiếp tục.
            releaseGateway.countDown();

            assertEquals(
                new Receipt("A", true),
                a.get(10, TimeUnit.SECONDS));
            assertEquals(
                new Receipt("B", true),
                b.get(10, TimeUnit.SECONDS));

            // VERIFY: chỉ sau khi cả hai future đã hoàn thành.
            ArgumentCaptor<Request> sent =
                ArgumentCaptor.forClass(Request.class);
            verify(gateway, times(2)).send(sent.capture());

            assertEquals(
                Set.of(first, second),
                new HashSet<>(sent.getAllValues()));
            verify(audit).record("A");
            verify(audit).record("B");
        } finally {
            // Kể cả khi assertion fail, mở cổng để không treo worker.
            releaseGateway.countDown();
            pool.shutdownNow();
        }
    }

    @Test
    void secondRequestCanCompleteBeforeFirst()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch enteredGateway = new CountDownLatch(2);
        CompletableFuture<Receipt> firstReply =
            new CompletableFuture<>();
        CompletableFuture<Receipt> secondReply =
            new CompletableFuture<>();

        try {
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);
                    enteredGateway.countDown();

                    CompletableFuture<Receipt> reply =
                        "A".equals(request.id())
                            ? firstReply : secondReply;
                    return reply.get(10, TimeUnit.SECONDS);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);

            CompletableFuture<Receipt> a =
                service.dispatch(new Request("A"));
            CompletableFuture<Receipt> b =
                service.dispatch(new Request("B"));

            assertTrue(enteredGateway.await(
                10, TimeUnit.SECONDS));

            // B gửi sau nhưng gateway trả kết quả trước.
            assertTrue(secondReply.complete(
                new Receipt("B", true)));
            assertEquals(
                new Receipt("B", true),
                b.get(10, TimeUnit.SECONDS));
            assertFalse(a.isDone());

            assertTrue(firstReply.complete(
                new Receipt("A", true)));
            assertEquals(
                new Receipt("A", true),
                a.get(10, TimeUnit.SECONDS));

            // Thứ tự này có cơ sở: test ép B xong hẳn rồi
            // mới mở future A, không dựa vào scheduling ngẫu nhiên.
            InOrder effects = inOrder(audit);
            effects.verify(audit).record("B");
            effects.verify(audit).record("A");
        } finally {
            firstReply.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            secondReply.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            pool.shutdownNow();
        }
    }

    @Test
    void oneWorkerFailureDoesNotHideOtherSuccess()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            // Answer không thay đổi cấu hình mock khi đang chạy.
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);
                    if ("B".equals(request.id())) {
                        throw new IllegalStateException(
                            "Gateway từ chối B");
                    }
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            CompletableFuture<Receipt> a =
                service.dispatch(new Request("A"));
            CompletableFuture<Receipt> b =
                service.dispatch(new Request("B"));

            assertEquals(
                new Receipt("A", true),
                a.get(10, TimeUnit.SECONDS));

            ExecutionException wrapped = assertThrows(
                ExecutionException.class,
                () -> b.get(10, TimeUnit.SECONDS));
            assertInstanceOf(
                IllegalStateException.class, wrapped.getCause());

            // Sau khi cả hai task đã kết thúc mới verify.
            verify(gateway, times(2))
                .send(any(Request.class));
            verify(audit).record("A");
            verify(audit, never()).record("B");
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    void validationReturnsFailedFutureWithoutWorkerCalls() {
        // Executor chạy trực tiếp, nhưng nhánh validation
        // đã kết thúc trước khi scheduling xảy ra.
        Executor sameThread = Runnable::run;
        DeliveryService service =
            new DeliveryService(gateway, audit, sameThread);

        CompletableFuture<Receipt> result =
            service.dispatch(new Request(" "));

        CompletionException failure = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class, failure.getCause());
        verifyNoInteractions(gateway, audit);
    }

    @Test
    void singleThreadExecutorHasARealSequentialOrderingContract()
            throws Exception {

        ExecutorService pool =
            Executors.newSingleThreadExecutor();
        try {
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    Request request = invocation.getArgument(
                        0, Request.class);
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            Request a = new Request("A");
            Request b = new Request("B");

            CompletableFuture<Receipt> resultA =
                service.dispatch(a);
            CompletableFuture<Receipt> resultB =
                service.dispatch(b);

            assertEquals(
                new Receipt("A", true),
                resultA.get(10, TimeUnit.SECONDS));
            assertEquals(
                new Receipt("B", true),
                resultB.get(10, TimeUnit.SECONDS));

            // FIFO executor tuần tự là một điều kiện được
            // chọn rõ ràng, không suy luận từ pool đa luồng.
            InOrder effects = inOrder(gateway, audit);
            effects.verify(gateway).send(a);
            effects.verify(audit).record("A");
            effects.verify(gateway).send(b);
            effects.verify(audit).record("B");
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    void sharedAnswerCounterUsesAtomicInteger()
            throws Exception {

        ExecutorService pool = Executors.newFixedThreadPool(4);
        int requestCount = 20;
        AtomicInteger callsSeen = new AtomicInteger();

        try {
            // Counter có thể được tăng đồng thời từ 4 worker.
            when(gateway.send(any(Request.class)))
                .thenAnswer(invocation -> {
                    callsSeen.incrementAndGet();
                    Request request = invocation.getArgument(
                        0, Request.class);
                    return new Receipt(request.id(), true);
                });

            DeliveryService service =
                new DeliveryService(gateway, audit, pool);
            List<CompletableFuture<Receipt>> results =
                new ArrayList<>();

            for (int i = 0; i < requestCount; i++) {
                results.add(
                    service.dispatch(new Request("Q-" + i)));
            }

            CompletableFuture.allOf(
                results.toArray(new CompletableFuture[0]))
                .get(10, TimeUnit.SECONDS);

            assertEquals(requestCount, callsSeen.get());
            verify(gateway, times(requestCount))
                .send(any(Request.class));
            verify(audit, times(requestCount))
                .record(anyString());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

File ví dụ có **sáu test độc lập**. Hai bài đầu cố ý đồng bộ các worker bằng latch/future để điều khiển thời điểm tương tác. Bài thứ ba kiểm tra exception trên một request không làm kết quả request còn lại bị mất; bài thứ tư kiểm tra validation; bài thứ năm chỉ dùng `InOrder` vì đã **chọn executor tuần tự**; bài thứ sáu cho thấy `Answer` cần một counter thread-safe.

Có thể chạy trong dự án Maven có Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=ConcurrentMockSafetyTest test
~~~

Kết quả **dự kiến** của ví dụ là `6 tests, 0 failures, 0 errors` trong môi trường hỗ trợ Java 17, JUnit Jupiter và Mockito phù hợp. Đây là dự kiến theo mã bài học; **không phải kết quả build đã chạy** trong workspace.

## 5. Tại sao phải phân biệt “worker đã gọi mock” với “worker đã kết thúc”?

Trong test `workersUseOneStubbedMockThenTestVerifiesAfterCompletion`, cả hai worker chạy vào `gateway.send(...)` và bị chặn ở:

~~~java
enteredGateway.countDown();

if (!releaseGateway.await(10, TimeUnit.SECONDS)) {
    throw new IllegalStateException(
        "Test chưa mở cổng gateway");
}
~~~

Khi `enteredGateway.await(...)` trên test thread trả `true`, ta biết **hai worker đã đi tới điểm đồng bộ**; nhưng **chưa biết chúng đã rời khỏi gateway, gửi audit hoặc hoàn thành future**.

Đó là lúc có thể assert:

~~~java
assertFalse(a.isDone());
assertFalse(b.isDone());
verifyNoInteractions(audit);
~~~

`verifyNoInteractions(audit)` ở đây có cơ sở: các worker **chưa thể tiến đến `audit.record(...)`** khi latch `releaseGateway` chưa được mở. Đây không phải thao tác verify tùy tiện trong lúc audit cũng đang bị các thread cập nhật.

Tiếp theo:

~~~java
releaseGateway.countDown();
a.get(10, TimeUnit.SECONDS);
b.get(10, TimeUnit.SECONDS);
~~~

Vì `DeliveryService` gọi `audit.record(...)` trước khi lambda của `supplyAsync` trả về, hai lệnh `Future.get(...)` thành công xác nhận **hai lambda đã kết thúc**, nên việc verify lịch sử của gateway và audit sau đó có ranh giới đồng bộ rõ ràng.

**Lưu ý:** một future hoàn tất không đồng nghĩa **mọi fire-and-forget task** mà callback có thể sinh ra cũng đã xong. Điều gì được bảo đảm còn phụ thuộc cách service xây dựng pipeline. Nếu service khởi chạy tác vụ phụ rồi không nối nó vào future trả về, cần kiểm thử và đồng bộ tác vụ phụ riêng.

## 6. Stubbing khi nhiều thread hoạt động: không cập nhật hành vi giữa chừng

Một bẫy dễ gặp là test “đổi ý” về câu trả lời của mock trong khi worker đang chạy:

~~~java
// MINH HỌA CÁCH KHÔNG NÊN LÀM:
when(gateway.send(any(Request.class)))
    .thenReturn(new Receipt("A", true));

CompletableFuture<Receipt> running =
    service.dispatch(new Request("A"));

// Không nên khai báo lại stub trong lúc worker có thể
// vẫn đang gọi cùng mock.
when(gateway.send(any(Request.class)))
    .thenThrow(new IllegalStateException("đổi giữa chừng"));

// verify(...) hoặc reset(mock) ngay tại đây cũng thiếu
// ranh giới đồng bộ nếu running chưa kết thúc.
~~~

Trong đoạn trên, không có bảo đảm worker đã lấy câu trả lời nào, đã bắt đầu lời gọi hay chưa. Những lần stubbing chồng lên nhau không phải cơ chế điều phối thread.

Nếu muốn kiểm tra **hai nhánh khác nhau**, dùng một trong các cách rõ ràng hơn:

**Cách A — Cấu hình theo đối số trước khi khởi chạy:**

~~~java
when(gateway.send(new Request("A")))
    .thenReturn(new Receipt("A", true));
when(gateway.send(new Request("B")))
    .thenThrow(new IllegalStateException("B lỗi"));

// Sau đó mới submit A và B.
~~~

Đây là stub theo giá trị `record`; hai worker không cần thay đổi cấu hình khi đang chạy.

**Cách B — Dùng `Answer` bất biến hoặc an toàn luồng:**

~~~java
when(gateway.send(any(Request.class)))
    .thenAnswer(invocation -> {
        Request request = invocation.getArgument(
            0, Request.class);
        if ("B".equals(request.id())) {
            throw new IllegalStateException("B lỗi");
        }
        return new Receipt(request.id(), true);
    });
~~~

Answer không sửa stubbing giữa các lời gọi; nó tính kết quả theo đầu vào. Với state chia sẻ như counter hoặc bộ nhớ giả, dùng cấu trúc đồng bộ phù hợp.

**Cách C — Điều khiển completion bằng future riêng cho mỗi request:** nếu API dependency trả `CompletionStage`, tạo những `CompletableFuture` chưa hoàn thành rồi chủ động `complete` từng future. Cách này phù hợp hơn việc đồng thời gọi `when(...)` lên cùng mock để thay kết quả sau khi service đã khởi chạy.

## 7. `Answer` có state: chính test có thể tạo race condition

Một Mockito `Answer` được gọi trên **thread đang gọi phương thức mock**. Với service có hai worker, một Answer được gắn vào `gateway.send(...)` có thể được chạy **đồng thời** từ hai thread.

Không nên viết:

~~~java
// KHÔNG NÊN khi các thread đồng thời vào Answer:
int[] counter = {0};

when(gateway.send(any(Request.class)))
    .thenAnswer(invocation -> {
        counter[0]++; // Không phải cập nhật nguyên tử.
        Request request = invocation.getArgument(0);
        return new Receipt(request.id(), true);
    });
~~~

`counter[0]++` gồm nhiều bước đọc và ghi; các thread có thể mất lượt tăng (*lost update*). Mã test có thể fail không phải vì bug trong service, mà vì **counter tự viết trong test** không an toàn.

Sử dụng:

~~~java
AtomicInteger counter = new AtomicInteger();

when(gateway.send(any(Request.class)))
    .thenAnswer(invocation -> {
        counter.incrementAndGet();
        Request request = invocation.getArgument(
            0, Request.class);
        return new Receipt(request.id(), true);
    });
~~~

Với tập dữ liệu chia sẻ:

| Nhu cầu | Lựa chọn thường phù hợp |
| --- | --- |
| Đếm số lần gọi từ nhiều worker | `AtomicInteger` hoặc `LongAdder` tùy mục tiêu. |
| Thu thập giá trị để xem sau khi tất cả tác vụ xong | `ConcurrentLinkedQueue`, collection đồng bộ hoặc dữ liệu được thu sau `join/get`. |
| Một map có cập nhật đồng thời | `ConcurrentHashMap` với thao tác nguyên tử phù hợp. |
| Điều phối các worker đi đến một mốc | `CountDownLatch` hoặc `CyclicBarrier`. |
| Cho một thread phát tín hiệu hoàn tất công việc | `CompletableFuture` hoặc `Future`. |

`ConcurrentHashMap` hay `AtomicInteger` giúp bảo vệ **dữ liệu chia sẻ của test**, nhưng không tự sửa bug concurrency của service. Ví dụ, một test chỉ verify số lời gọi trên mock không chứng minh nghiệp vụ “trừ tồn kho” là nguyên tử trong database.

### Tránh suy luận thứ tự từ collection kết quả

Nếu hai worker cùng thêm vào một queue, thứ tự `queue.poll()` phụ thuộc vào **thời điểm add**, không nhất thiết trùng thứ tự yêu cầu được submit. Tương tự, `ArgumentCaptor.getAllValues()` thu được các đối số theo thứ tự invocation mà Mockito quan sát, nhưng thứ tự đó không nhất thiết phản ánh **thứ tự hoàn thành nghiệp vụ**.

Nếu hợp đồng chỉ yêu cầu nhận đủ A và B, kiểm tra tập giá trị:

~~~java
ArgumentCaptor<Request> sent =
    ArgumentCaptor.forClass(Request.class);
verify(gateway, times(2)).send(sent.capture());

assertEquals(
    Set.of(new Request("A"), new Request("B")),
    new HashSet<>(sent.getAllValues()));
~~~

Đó là lý do test đầu dùng `Set` thay vì cố định “A phải là phần tử thứ nhất”. Nếu thứ tự là hợp đồng, phải **tạo hoặc chứng minh** ràng buộc thứ tự đó bằng executor, future hoặc đồng bộ phù hợp.

## 8. Verification sau task: tại sao không nên dùng `timeout` để che thiếu đồng bộ?

Một cách viết dễ thấy:

~~~java
// KHÔNG ƯU TIÊN làm cơ chế đồng bộ chính:
service.dispatch(request);
verify(gateway, timeout(1000)).send(request);
~~~

`timeout(...)` là cơ chế Mockito chờ một tương tác xuất hiện trong khoảng thời gian nhất định. Nó **có thể hữu ích** khi test một tương tác “eventually” không có tín hiệu hoàn thành sẵn, nhưng không chứng minh tác vụ đã **kết thúc toàn bộ**.

Trong ví dụ, gateway có thể đã nhận `send(request)` trong khi Answer vẫn đang bị chặn và `audit.record(...)` chưa xảy ra. Test nếu chỉ đợi `send` có thể kết luận thành công quá sớm.

Khi service trả `CompletableFuture<Receipt>`, nên dùng:

~~~java
CompletableFuture<Receipt> result =
    service.dispatch(request);

Receipt receipt = result.get(10, TimeUnit.SECONDS);
assertTrue(receipt.accepted());
verify(gateway).send(request);
verify(audit).record(request.id());
~~~

`get(timeout, unit)` vừa đưa ra **điểm đồng bộ**, vừa có hạn chờ để tránh treo test vô thời hạn. Timeout ở đây là giới hạn bảo vệ test, **không phải cơ chế tạo thứ tự bằng độ trễ**.

### So sánh các tín hiệu đồng bộ

| Cơ chế | Bảo đảm điều gì? | Không nên suy diễn |
| --- | --- | --- |
| `CountDownLatch.await(...)` | Các thread đã gọi `countDown` đủ số lần ở điểm đã chọn. | Tất cả công việc **sau điểm đó** cũng đã hoàn thành. |
| `Future.get(timeout, unit)` | Tác vụ tương ứng đã kết thúc hoặc thất bại; kết quả/exception được báo cho caller. | Các task phụ không được nối vào future cũng đã xong. |
| `CompletableFuture.allOf(...).get(...)` | Tất cả future nguồn trong mảng đã hoàn tất; nếu có lỗi, `get` sẽ báo lỗi cho caller. | Toàn bộ hệ thống phân tán hoặc I/O ngoài scope đã ổn định. |
| `verify(mock, timeout(...))` | Một tương tác khớp đã xuất hiện trong giới hạn chờ. | Nghiệp vụ đã hoàn tất và mọi side effect đã bền vững. |
| `Thread.sleep(...)` | Thread test ngừng chạy một khoảng thời gian. | Worker đã tới đúng bước; đặc biệt không bảo đảm. |

Nếu một future kết thúc exceptionally, `get(...)` có thể ném `ExecutionException`; khi đó cần kiểm tra **nguyên nhân** và chờ/quan sát các future khác theo hợp đồng, thay vì bỏ qua chúng rồi verify một lịch sử vẫn đang thay đổi.

## 9. `InOrder` trong đa luồng: khi nào kiểm tra thứ tự là hợp lệ?

Trong một `ExecutorService` có nhiều worker, hai lời gọi độc lập:

~~~text
Worker A: gateway.send(A)  -> audit.record(A)
Worker B: gateway.send(B)  -> audit.record(B)
~~~

có thể tạo nhiều thứ tự tương tác hợp lệ:

~~~text
send(A), send(B), record(B), record(A)
send(B), record(B), send(A), record(A)
send(A), record(A), send(B), record(B)
...
~~~

**Không nên ép**:

~~~java
// Khẳng định này không có cơ sở khi A và B chạy
// độc lập trong thread pool đa luồng:
// InOrder order = inOrder(gateway);
// order.verify(gateway).send(new Request("A"));
// order.verify(gateway).send(new Request("B"));
~~~

Nếu hợp đồng chỉ yêu cầu **mỗi yêu cầu được gửi một lần**, hãy verify đủ hai giá trị, không áp thứ tự submit lên thứ tự chạy.

Có hai trường hợp `InOrder` có cơ sở hơn:

1. **Service dùng executor tuần tự theo hợp đồng.** `newSingleThreadExecutor()` chạy task theo thứ tự nhận vào hàng đợi; test `singleThreadExecutorHasARealSequentialOrderingContract` cố ý chọn mô hình đó.
2. **Test chủ động tạo quan hệ happens-before.** Trong `secondRequestCanCompleteBeforeFirst`, test mở completion của B, chờ kết quả B **xong hẳn**, rồi mới mở completion của A. Vì vậy `audit.record("B")` đã xảy ra trước `audit.record("A")` theo đúng điều kiện test tạo ra.

Không vì `InOrder` có thể ghi nhận lịch sử mock mà suy ra một tính chất của thread scheduler hoặc luồng production chưa được kiểm soát. Nếu thứ tự xử lý là yêu cầu nghiệp vụ, hệ thống phải có cơ chế **thực sự bảo đảm thứ tự đó**.

## 10. `reset`, `clearInvocations` và kiểm tra khi test chạy song song

Mockito có các API:

~~~java
reset(gateway);
clearInvocations(gateway);
~~~

Chúng có mục đích khác nhau:

- `reset(mock)` xóa cấu hình stubbing và lịch sử tương tác của mock.
- `clearInvocations(mock)` xóa lịch sử tương tác nhưng **giữ stubbing** đang có.

Cả hai đều cần được đối xử thận trọng trong test đa luồng. Nếu worker đang gọi cùng mock:

~~~text
Test thread                         Worker thread
-----------                         -------------
                                    gateway.send(A)
clearInvocations(gateway)
                                    gateway.send(B)
verify(gateway, times(1)) ...
~~~

thì kết quả verification có thể chỉ phản ánh một phần những tương tác đã xảy ra hoặc đua nhau thay đổi lịch sử.

**Khuyến nghị:** mỗi `@Test` dùng mock mới do `MockitoExtension` quản lý; nếu cần nhiều giai đoạn xử lý, chia thành test độc lập hoặc chờ giai đoạn trước kết thúc bằng future/latch rồi mới thao tác tiếp. Không dùng reset để giải quyết một fixture quá rộng hoặc mock chia sẻ state giữa các test.

### JUnit Jupiter chạy test song song

Một class có `@TestInstance(PER_CLASS)`, field `static` giữ mock hoặc đối tượng trạng thái dùng chung có thể khiến **nhiều test khác nhau đồng thời stubbing và verify cùng một mock** khi runner bật parallel execution.

Mẫu có nguy cơ:

~~~java
// KHÔNG NÊN làm trạng thái chung cho các test độc lập:
static final DeliveryGateway SHARED_GATEWAY =
    mock(DeliveryGateway.class);

// Test 1 stubs SHARED_GATEWAY;
// test 2 cũng stubs/verify SHARED_GATEWAY cùng lúc.
~~~

Nên dùng mock riêng cho mỗi test:

~~~java
@ExtendWith(MockitoExtension.class)
class IsolatedTests {
    @Mock DeliveryGateway gateway;

    @Test
    void caseA() {
        // Test riêng của case A.
    }
}
~~~

Đây là phác thảo về **phạm vi test instance**, không phải một file hoàn chỉnh vì thiếu khai báo `DeliveryGateway` ở lớp này. Với vòng đời `PER_METHOD` mặc định, mỗi test có instance và phiên Mockito riêng; điều đó làm giảm nguy cơ chia sẻ mock giữa các test, nhưng không tự xử lý thread mà **một test tự tạo ra** và quên dọn.

Luôn bảo đảm các executor được shutdown, không có task nền tiếp tục gọi mock sau khi test kết thúc, và không để một worker của test trước ảnh hưởng kiểm chứng của test sau.

## 11. Static mock và constructor mock có ranh giới thread khác mock instance

Phải phân biệt:

**Mock instance:**

~~~java
DeliveryGateway gateway = mock(DeliveryGateway.class);
// Test inject cùng instance gateway vào service được worker sử dụng.
~~~

Với cách dùng hợp lý, các thread gọi phương thức trên **cùng một mock instance** đã được cấu hình trước. Mockito ghi nhận tương tác để test verify sau khi đồng bộ.

**Static mock scoped:**

~~~java
try (MockedStatic<LegacyClock> mocked =
         mockStatic(LegacyClock.class)) {
    // Scope static mock được quản lý theo thread sở hữu.
    // Không mặc định áp dụng cho lệnh gọi từ worker khác.
}
~~~

Đoạn này là minh họa cú pháp và cần có class `LegacyClock` cùng import `MockedStatic`. Static mocking của Mockito có phạm vi theo thread trong cơ chế scoped thông dụng; một `mockStatic(...)` trên test thread **không tự lan** sang `CompletableFuture.supplyAsync(...)` trong executor khác.

Tương tự, khi dùng `MockedConstruction<T>` để intercept `new`, không nên suy luận scope mở ở test thread tự bao phủ việc tạo object trên mọi worker.

**Hướng thiết kế ổn định:** inject `Clock`, interface, factory hoặc một mock instance qua constructor của đối tượng được kiểm thử, thay vì phụ thuộc vào việc “truyền scope static” không được hỗ trợ sang các thread khác.

## 12. Mức chứng minh: Mockito không tự chứng minh thread safety nghiệp vụ

Giả sử `DeliveryService` không chỉ gửi thông báo mà còn ghi trạng thái đơn hàng hoặc trừ tồn kho. Unit test dùng mock gateway và audit có thể xác nhận **các lời gọi** trong kịch bản điều khiển; nó **không** chứng minh:

- Hai request cùng cập nhật một hàng database không gây lost update.
- `@Transactional` hoạt động đúng, commit/rollback nguyên tử.
- Các callback từ HTTP client thật được chạy trên đúng executor.
- Bộ nhớ chung của service dùng `volatile`, lock hoặc cấu trúc nguyên tử đúng.
- Message broker không phân phối trùng hoặc đảo thứ tự.
- Static mock hay mock constructor phủ toàn bộ luồng bất đồng bộ.

Nếu yêu cầu là kiểm chứng một bất biến concurrency thật, hãy chạy **đối tượng giữ state thật** và điều phối thread bằng latch/barrier. Với dữ liệu persistence, cần integration test dùng transaction manager và database phù hợp. Nếu chỉ muốn kiểm tra service phản ứng với kết quả từ một dependency, mock + future điều khiển được là hợp lý.

| Điều muốn kiểm tra | Test phù hợp |
| --- | --- |
| Service gọi đúng gateway và ghi audit khi thành công | Unit test Mockito, đợi completion rồi verify. |
| Service không ghi audit nếu gateway ném lỗi | Unit test với `thenAnswer`/`thenThrow`, assert future lỗi. |
| Hai yêu cầu có thể hoàn thành theo thứ tự khác nhau | Hai future/latch do test điều khiển; không cần dựa vào sleep. |
| Một counter trong `Answer` không bị mất lượt tăng | Dùng `AtomicInteger` trong test; chỉ chứng minh state của Answer được kiểm soát. |
| Service bảo vệ cùng một entity khỏi ghi đồng thời | Concurrent integration/domain test với state thật, lock/version phù hợp. |
| HTTP client thật gọi callback trên thread nào | Test integration của adapter/executor thật. |
| Transaction hoặc broker giữ đúng thứ tự và tính bền vững | Integration/contract test theo ranh giới hệ thống. |

## 13. Những lỗi và hiểu nhầm thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| `Wanted but not invoked` xuất hiện ngẫu nhiên | `verify` chạy trước worker. | Chờ future/task hoàn tất rồi verify. |
| Test xanh khi chạy riêng, fail khi chạy suite | Mock hoặc executor được chia sẻ, worker rò rỉ sau test. | Mock per-test, cleanup executor, loại bỏ state `static` không cần. |
| Đếm số lời gọi trong Answer bị thiếu | Counter `int++` không an toàn khi nhiều worker cùng cập nhật. | `AtomicInteger` hoặc cơ chế đồng bộ khác. |
| `InOrder` thất bại dù mỗi request đều thành công | Test áp đặt một thứ tự không được bảo đảm trong thread pool. | Kiểm tra không phụ thuộc thứ tự, hoặc bảo đảm order rõ bằng synchronization. |
| Lần gọi thứ hai có phản hồi sai hoặc khó đoán | Cùng mock bị restub khi worker đang dùng. | Cấu hình trước tất cả nhánh, dùng Answer dựa trên đối số/future riêng. |
| `ArgumentCaptor` đọc thiếu dữ liệu | Verification trước khi mọi worker hoàn tất. | Chờ `allOf/get`; capture rồi kiểm tra tập giá trị. |
| `reset(mock)` làm test mất tương tác | Reset giữa lúc worker đang gọi. | Đợi worker xong; tốt nhất tạo mock mới cho mỗi test. |
| `timeout(...)` pass nhưng audit chưa xong | Chỉ đợi một lời gọi xuất hiện, không đợi pipeline kết thúc. | Chờ future của service chứa cả giai đoạn audit. |
| Static mock trên test thread không có tác dụng ở worker | Static scope không tự kế thừa sang thread khác. | Inject abstraction hoặc scope đúng thread khi test legacy có kiểm soát. |
| Test lặp rất nhiều lần vẫn không bắt được bug concurrency | Scheduler không bị ép đi vào interleaving gây lỗi, hoặc dependency là mock không state. | Dùng barrier/latch, state thật và concurrency/integration test đúng mục tiêu. |

## 14. Bài luyện tập và checklist

Từ `ConcurrentMockSafetyTest`, thực hành từng trường hợp riêng:

1. **Đặt verification đúng thời điểm:** trong test hai worker, chuyển `verify(gateway, times(2))` lên trước `enteredGateway.await(...)` trong bản thử nghiệm. Giải thích vì sao kết quả có thể không ổn định; khôi phục verification sau khi hai future hoàn tất.
2. **Phân biệt điểm đồng bộ:** tại lúc `enteredGateway.await(...)` trả `true`, kiểm tra vì sao `a.isDone()` và `b.isDone()` vẫn `false`. Phân biệt “worker đã vào gateway” với “service đã xong”.
3. **Quan sát thứ tự bất kỳ:** tạo hai request trong fixed pool nhưng **không** dùng `InOrder` ép A trước B. Chỉ assert cả hai giá trị đã được gửi và audit tương ứng.
4. **Ép thứ tự có cơ sở:** dùng hai `CompletableFuture<Receipt>` trong Answer, hoàn thành B trước, đợi `b.get(...)`, sau đó mới hoàn thành A. Giải thích vì sao lúc này `InOrder` audit B rồi A có thể dùng.
5. **So sánh executor:** thay pool hai thread bằng `newSingleThreadExecutor()` để xem test có giả định hai worker cùng vào `CountDownLatch(2)` sẽ không hoàn tất. **Không dùng cùng test chờ hai worker trong pool một thread**; hãy thiết kế lại điều kiện đồng bộ phù hợp.
6. **State trong Answer:** thay `AtomicInteger` tạm thời bằng biến `int[]` rồi thử chạy nhiều lời gọi. Giải thích vì sao test có race ngay cả khi service không sai; khôi phục `AtomicInteger`.
7. **Lỗi một worker:** cho request B ném exception, A trả thành công; kiểm tra nguyên nhân `ExecutionException` và chỉ ghi audit A. Không đặt kỳ vọng chung về thứ tự A/B.
8. **Không reset trong lúc chạy:** mô tả hậu quả nếu test gọi `reset(gateway)` trong khi hai worker đang bị chặn trong Answer; đề xuất cách tách test thay vì reset.
9. **Lịch sử invocation:** dùng `ArgumentCaptor<Request>` sau completion và so sánh bằng `Set`. Khi nào kiểm tra theo `List` và `InOrder` là hợp lệ?
10. **JUnit parallel:** chuyển một mock thành field `static` dùng chung cho hai test chạy song song. Phân tích rủi ro về stubbing, verification và state dùng chung, rồi đưa mock về phạm vi per-test.
11. **Static mocking:** thay một dependency instance bằng lời gọi static trong worker; giải thích vì sao scope `mockStatic` tạo trên test thread có thể không áp dụng. Đề xuất abstraction inject qua constructor.
12. **Concurrency thật:** thiết kế một test cho hai request cùng cập nhật một sản phẩm, dùng latch/barrier để tạo xung đột ở dữ liệu thật và assert bất biến thay vì chỉ `verify(save, times(2))`.

### Checklist trước khi cho một test Mockito đa luồng chạy trong CI

- **Mock thuộc test nào?** Có bị chia sẻ giữa các test chạy song song không?
- **Stubbing đã hoàn tất trước khi submit worker chưa?** Có restub/reset/clear trong lúc worker đang dùng không?
- **Answer có state chia sẻ không?** Counter, collection, map và callback có an toàn luồng không?
- **Đã biết worker đến điểm nào chưa?** `CountDownLatch` báo “đã đến mốc”, hay `Future.get` báo “đã kết thúc”?
- **Verification có diễn ra sau khi mọi tác vụ cần kiểm tra hoàn tất không?**
- **Có phụ thuộc vào thứ tự thread scheduler không?** Nếu dùng `InOrder`, nguồn bảo đảm thứ tự nằm ở đâu?
- **Timeout chỉ để bảo vệ test hay bị dùng thay cho đồng bộ?**
- **Executor có được đóng trong `finally` và worker có thể thoát khi test thất bại không?**
- **Test đang khẳng định tương tác mock hay thread safety/durability của hệ thống thật?**

**Tiêu chí hoàn thành:** người học giải thích được vì sao các worker có thể cùng **gọi** mock đã cấu hình nhưng không nên đồng thời **stubbing/verification/reset** cùng mock; tự viết test chờ completion rồi verify; dùng counter/collection thread-safe trong `Answer`; và không áp đặt thứ tự cho các tác vụ độc lập nếu không có ràng buộc đồng bộ.

**Ghi nhớ:** khi kiểm thử Java đa luồng với Mockito, hãy **Arrange stubbing trước → chạy các worker → đợi completion một cách xác định → Assert và verify sau**. Mock chỉ ghi nhận những lời gọi đã được thực hiện trong kịch bản test, không tự cấp lock hay transaction cho nghiệp vụ. Chọn `InOrder` khi thứ tự thật sự được bảo đảm, bảo vệ state trong `Answer` và tách riêng các bài kiểm thử concurrency/integration cho bất biến thực.
