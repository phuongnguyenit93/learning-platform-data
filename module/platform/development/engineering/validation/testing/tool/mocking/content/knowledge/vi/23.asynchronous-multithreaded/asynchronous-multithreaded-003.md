# Chủ động điều khiển completion để kiểm tra thứ tự các nhánh

## 1. Vấn đề: “chờ một lát” không phải cách kiểm thử bất đồng bộ đáng tin

Trong mã Java bất đồng bộ, một service thường gửi yêu cầu đến API, hàng đợi hoặc hệ thống đánh giá rủi ro rồi **chỉ xử lý kết quả khi tác vụ hoàn thành** (*completion*). Tùy kết quả, service có thể chạy nhánh thành công, từ chối hoặc xử lý lỗi.

Ví dụ, khi đánh giá một đơn hàng:

~~~text
                 CheckoutService thật
                        |
                        v
              RiskGateway.assess(order)
                        |
             CompletableFuture CHƯA XONG
                        |
                   completion
                 /      |      \
             APPROVE   REJECT   EXCEPTION
                |        |         |
                v        v         v
            Lưu trạng  Lưu trạng  Đánh dấu
            thái duyệt thái từ chối xem xét lại
                |        |
                v        v
             Gửi tin   Gửi tin
             được duyệt bị từ chối
~~~

Một bài test viết `Thread.sleep(100)` rồi `verify(...)` có thể pass hoặc fail phụ thuộc tải máy, tốc độ thread pool và lịch chạy. Tăng thời gian ngủ thường chỉ làm bộ test chậm hơn; nó không bảo đảm callback đã thực sự chạy hay nhánh nào đã được thực hiện.

**Giải pháp phù hợp cho unit test:** truyền vào service một `CompletableFuture` **chưa hoàn thành**, tự quyết định **khi nào** gọi `complete(value)` hoặc `completeExceptionally(error)`, rồi assert kết quả **trước và sau completion**. Nhờ đó, test điều khiển thứ tự kích hoạt các nhánh mà không dựa vào đồng hồ thật.

Trong chương **Bất đồng bộ và đa luồng**, bài này tập trung vào ba kỹ năng:

- **Kiểm soát cổng hoàn thành:** service chờ kết quả giả lập nhưng không tự biết trước nó thành công hay thất bại.
- **Quan sát trạng thái trước/sau:** trước completion không được có tác động nghiệp vụ cuối; sau completion phải chạy đúng nhánh.
- **Kiểm tra thứ tự cần thiết:** ví dụ ghi trạng thái trước khi gửi thông báo, hoặc cho yêu cầu B hoàn thành trước A và xác nhận thứ tự tác động tương ứng.

Đây là một kỹ thuật kiểm thử **đường đi bất đồng bộ một cách xác định**. Nó **không tự chứng minh** code thread-safe, không thay thế các concurrency test thật và không có nghĩa `CompletableFuture` luôn thực thi callback trên một thread cụ thể.

## 2. Phân biệt bốn thời điểm trong một luồng async

Một unit test tốt cần phân biệt:

| Thời điểm | Sự kiện | Điều test có thể chứng minh |
| --- | --- | --- |
| **1. Đăng ký** | Service gọi `gateway.assess(order)` và nhận future. | Đã gửi yêu cầu tới đúng cổng và nhận một đối tượng future. |
| **2. Đang chờ** | Future nguồn còn `isDone() == false`. | Nếu service thiết kế đúng, chưa chạy nhánh phụ thuộc vào kết quả. |
| **3. Hoàn thành nguồn** | Test gọi `pending.complete(APPROVE)` hoặc `pending.completeExceptionally(error)`. | Test điều khiển loại kết quả được giao cho pipeline. |
| **4. Hoàn thành pipeline** | Future trả về từ service hoàn thành bình thường hoặc thất bại. | Có thể assert kết quả và các tương tác sau xử lý. |

Điểm dễ nhầm: **future nguồn** do gateway trả về và **future kết quả** do service trả về thường là **hai đối tượng khác nhau**:

~~~java
CompletableFuture<Decision> pending = new CompletableFuture<>();
when(gateway.assess(order)).thenReturn(pending);

CompletableFuture<Outcome> result = service.checkout(order);

assertFalse(pending.isDone());
assertFalse(result.isDone());

pending.complete(Decision.APPROVE);
assertEquals(Outcome.APPROVED, result.join());
~~~

Trong ví dụ này, `pending` đại diện completion của gateway; `result` đại diện completion của **cả xử lý nghiệp vụ**. Test cần assert trên `result`, không kết luận service đã hoàn tất chỉ từ `pending.isDone()`.

**Lưu ý về scheduling:** các phương thức như `handle` hoặc `thenApply` không có hậu tố `Async` có thể chạy đoạn tiếp nối ngay trên thread hoàn thành future hoặc thread đăng ký nếu future đã hoàn thành. Với `thenApplyAsync`, callback có thể được lên lịch ở executor khác. Vì vậy, **kiểm soát completion không đồng nghĩa kiểm soát thread thực thi mọi continuation**.

## 3. Chọn test double: mock gateway, giữ service thật

Kịch bản bài học:

- `RiskGateway` là interface trả `CompletableFuture<Decision>`; Mockito **mock** interface này.
- `OrderStatusStore` ghi trạng thái đơn hàng; Mockito **mock** để xác minh điều phối.
- `CustomerNotifier` gửi thông báo; Mockito **mock** để không thực sự gửi email/SMS.
- `CheckoutService` là **đối tượng thật** đang được kiểm thử.

Một số nguyên tắc:

1. **Không mock `CheckoutService.checkout(...)`.** Làm vậy chỉ kiểm tra Mockito trả thứ test tự stub, không kiểm tra các nhánh của service.
2. **Không cần spy future.** Dùng `new CompletableFuture<>()` thật làm “deferred result” có state; đây là object thực, rẻ và điều khiển được.
3. **Không dùng một future chung cho mọi test.** Future sau khi hoàn thành không quay về trạng thái chưa hoàn thành; mỗi kịch bản cần một `pending` mới.
4. **Stub đúng lời gọi gateway.** Khi method trả future mà mock chưa được stub, câu trả lời mặc định có thể là `null`, khiến service lỗi trước khi có dịp đăng ký callback.
5. **Mỗi test chỉ verify tác động thuộc hợp đồng.** Việc đếm toàn bộ helper hoặc ép thứ tự của các bước không quan trọng dễ làm test vỡ khi refactor.

## 4. Ví dụ JUnit Jupiter và Mockito tự chứa

Ví dụ dùng **Java 17**, **JUnit Jupiter 5** và **Mockito 5**. Một dự án Maven có JUnit Platform/Surefire tương thích có thể dùng các dependency minh họa:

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

Đây là bộ phiên bản tham khảo, không hàm ý phiên bản mới nhất. Test dưới đây không kết nối mạng, không chạy database và không cần tạo thread phụ vì mục tiêu là **điều khiển thứ tự completion**.

### 4.1. Thiết kế service và các test

Tạo file `src/test/java/demo/ControlledCompletionTest.java`:

~~~java
package demo;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ControlledCompletionTest {

    record Order(String id, long amountCents) {}

    enum Decision {
        APPROVE, REJECT
    }

    enum Outcome {
        APPROVED, REJECTED, REVIEW
    }

    interface RiskGateway {
        CompletableFuture<Decision> assess(Order order);
    }

    interface OrderStatusStore {
        void markApproved(String orderId);
        void markRejected(String orderId);
        void markForReview(String orderId);
    }

    interface CustomerNotifier {
        void sendApproved(String orderId);
        void sendRejected(String orderId);
    }

    static final class CheckoutService {
        private final RiskGateway riskGateway;
        private final OrderStatusStore statuses;
        private final CustomerNotifier notifications;

        CheckoutService(
                RiskGateway riskGateway,
                OrderStatusStore statuses,
                CustomerNotifier notifications) {
            this.riskGateway = riskGateway;
            this.statuses = statuses;
            this.notifications = notifications;
        }

        CompletableFuture<Outcome> checkout(Order order) {
            if (order == null
                    || order.id() == null
                    || order.id().isBlank()
                    || order.amountCents() <= 0L) {
                return CompletableFuture.failedFuture(
                    new IllegalArgumentException(
                        "Đơn hàng không hợp lệ"));
            }

            // CompletableFuture do gateway cung cấp, chưa chắc xong.
            CompletableFuture<Decision> pending =
                riskGateway.assess(order);

            // handle xử lý completion; không chặn thread để chờ.
            return pending.handle((decision, failure) -> {
                if (failure != null) {
                    statuses.markForReview(order.id());
                    return Outcome.REVIEW;
                }

                if (decision == Decision.APPROVE) {
                    statuses.markApproved(order.id());
                    notifications.sendApproved(order.id());
                    return Outcome.APPROVED;
                }

                if (decision == Decision.REJECT) {
                    statuses.markRejected(order.id());
                    notifications.sendRejected(order.id());
                    return Outcome.REJECTED;
                }

                // Hoàn thành với null không phải một quyết định hợp lệ.
                throw new IllegalStateException(
                    "RiskGateway trả quyết định không hợp lệ");
            });
        }
    }

    @Mock
    RiskGateway riskGateway;

    @Mock
    OrderStatusStore statuses;

    @Mock
    CustomerNotifier notifications;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        // Không stub ở @BeforeEach: mỗi test tự dựng future.
        service = new CheckoutService(
            riskGateway, statuses, notifications);
    }

    @Test
    void approvedBranchWaitsAndStoresBeforeNotifying() {
        Order order = new Order("O-1", 150_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();

        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        verify(riskGateway).assess(order);
        assertFalse(pending.isDone());
        assertFalse(result.isDone());
        verifyNoInteractions(statuses, notifications);

        // Test chủ động kích hoạt nhánh APPROVE.
        assertTrue(pending.complete(Decision.APPROVE));

        assertEquals(Outcome.APPROVED, result.join());

        InOrder orderOfEffects = inOrder(statuses, notifications);
        orderOfEffects.verify(statuses).markApproved("O-1");
        orderOfEffects.verify(notifications).sendApproved("O-1");
    }

    @Test
    void rejectedBranchDoesNotRunApprovedBranch() {
        Order order = new Order("O-2", 20_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        verifyNoInteractions(statuses, notifications);
        assertTrue(pending.complete(Decision.REJECT));
        assertEquals(Outcome.REJECTED, result.join());

        InOrder orderOfEffects = inOrder(statuses, notifications);
        orderOfEffects.verify(statuses).markRejected("O-2");
        orderOfEffects.verify(notifications).sendRejected("O-2");
        verify(statuses, never()).markApproved(anyString());
        verify(notifications, never()).sendApproved(anyString());
    }

    @Test
    void exceptionalGatewayCompletionUsesReviewBranch() {
        Order order = new Order("O-3", 55_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertFalse(result.isDone());
        verifyNoInteractions(statuses, notifications);

        assertTrue(pending.completeExceptionally(
            new IllegalStateException("risk service offline")));

        assertEquals(Outcome.REVIEW, result.join());
        verify(statuses).markForReview("O-3");
        verifyNoInteractions(notifications);
    }

    @Test
    void laterRequestMayFinishBeforeEarlierRequest() {
        Order first = new Order("O-A", 100_000L);
        Order second = new Order("O-B", 200_000L);

        CompletableFuture<Decision> firstPending =
            new CompletableFuture<>();
        CompletableFuture<Decision> secondPending =
            new CompletableFuture<>();
        when(riskGateway.assess(first)).thenReturn(firstPending);
        when(riskGateway.assess(second)).thenReturn(secondPending);

        CompletableFuture<Outcome> firstResult =
            service.checkout(first);
        CompletableFuture<Outcome> secondResult =
            service.checkout(second);

        verifyNoInteractions(statuses, notifications);

        // B được gửi sau nhưng hoàn thành trước.
        assertTrue(secondPending.complete(Decision.REJECT));
        assertEquals(Outcome.REJECTED, secondResult.join());
        assertFalse(firstResult.isDone());

        // Chỉ sau đó mới hoàn tất A.
        assertTrue(firstPending.complete(Decision.APPROVE));
        assertEquals(Outcome.APPROVED, firstResult.join());

        InOrder orderOfWrites = inOrder(statuses);
        orderOfWrites.verify(statuses).markRejected("O-B");
        orderOfWrites.verify(statuses).markApproved("O-A");
    }

    @Test
    void completingSourceTwiceDoesNotTriggerSecondBranch() {
        Order order = new Order("O-5", 75_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertTrue(pending.complete(Decision.APPROVE));
        assertFalse(pending.complete(Decision.REJECT));
        assertEquals(Outcome.APPROVED, result.join());

        verify(statuses, times(1)).markApproved("O-5");
        verify(notifications, times(1)).sendApproved("O-5");
        verify(statuses, never()).markRejected("O-5");
        verify(notifications, never()).sendRejected("O-5");
    }

    @Test
    void statusFailureDoesNotSendApprovalNotification() {
        Order order = new Order("O-6", 90_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        IllegalStateException persistenceFailure =
            new IllegalStateException("status store unavailable");
        doThrow(persistenceFailure)
            .when(statuses).markApproved("O-6");

        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertTrue(pending.complete(Decision.APPROVE));

        CompletionException wrapped = assertThrows(
            CompletionException.class, result::join);
        assertSame(persistenceFailure, wrapped.getCause());

        verify(statuses).markApproved("O-6");
        verifyNoInteractions(notifications);
    }

    @Test
    void invalidOrderReturnsFailedFutureWithoutGatewayCall() {
        CompletableFuture<Outcome> result =
            service.checkout(new Order(" ", 100L));

        CompletionException wrapped = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class, wrapped.getCause());
        verifyNoInteractions(
            riskGateway, statuses, notifications);
    }

    @Test
    void alreadyCompletedGatewayMayRunContinuationImmediately() {
        Order order = new Order("O-8", 12_000L);
        when(riskGateway.assess(order)).thenReturn(
            CompletableFuture.completedFuture(Decision.APPROVE));

        // Ở đây completion đã có trước khi service đăng ký handle.
        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertTrue(result.isDone());
        assertEquals(Outcome.APPROVED, result.join());
        verify(statuses).markApproved("O-8");
        verify(notifications).sendApproved("O-8");
    }
}
~~~

Ví dụ có **tám test độc lập**, bao gồm: thành công, từ chối, gateway lỗi, hai yêu cầu hoàn thành đảo thứ tự, hoàn thành lặp, lỗi ghi trạng thái, input sai và future nguồn đã hoàn thành sẵn. Mỗi test tạo một `CompletableFuture` phù hợp; `MockitoExtension` quản lý các trường `@Mock`, còn `@BeforeEach` chỉ tạo service thật.

Với Maven Surefire đã hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=ControlledCompletionTest test
~~~

Kết quả **dự kiến** là `8 tests, 0 failures, 0 errors` trong môi trường tương thích. Đây là dự kiến dựa trên mã minh họa, không phải xác nhận đã thực thi build trong workspace.

## 5. Kiểm tra trước completion: một assertion quan trọng thường bị bỏ qua

Trong test `approvedBranchWaitsAndStoresBeforeNotifying`:

~~~java
CompletableFuture<Decision> pending =
    new CompletableFuture<>();
when(riskGateway.assess(order)).thenReturn(pending);

CompletableFuture<Outcome> result =
    service.checkout(order);

assertFalse(result.isDone());
verifyNoInteractions(statuses, notifications);
~~~

Những assertion này xác nhận:

1. Service đã nhận future nhưng **chưa** có quyết định rủi ro.
2. Pipeline kết quả chưa hoàn tất.
3. Service chưa lưu trạng thái cuối cùng và chưa gửi thông báo.

Nếu một bug khiến service gửi `sendApproved` **ngay sau khi gọi gateway**, trước khi nhận kết quả, `verifyNoInteractions(notifications)` sẽ phát hiện.

Đây là kiểm tra có ý nghĩa vì các tác động ấy **không được phép xuất hiện trước quyết định**.

**Cẩn trọng với code thật chạy trên executor:** trong ví dụ, lời gọi `service.checkout(order)` đăng ký continuation đồng bộ trên test thread, vì vậy ngay sau khi phương thức trả về, ta biết bước đăng ký đã hoàn tất. Nếu chính `checkout(...)` được submit vào một worker khác, đừng gọi `verifyNoInteractions(...)` quá sớm rồi hiểu rằng worker đã làm xong các bước trước completion. Hãy dùng `Future.get(...)`, tín hiệu `CountDownLatch` hoặc một cơ chế đồng bộ rõ ràng để xác nhận **điểm kiểm tra đã được đạt tới**.

## 6. Kiểm tra sau completion: kết quả và thứ tự tác động

Khi test gọi:

~~~java
assertTrue(pending.complete(Decision.APPROVE));
assertEquals(Outcome.APPROVED, result.join());
~~~

`complete(...)` thay đổi trạng thái future nguồn. `result.join()` đợi **pipeline trả về từ service** hoàn thành, qua đó bảo đảm những bước đồng bộ thuộc pipeline đã hoàn tất trước assertion tiếp theo. Sau đó có thể dùng:

~~~java
InOrder orderOfEffects = inOrder(statuses, notifications);
orderOfEffects.verify(statuses).markApproved("O-1");
orderOfEffects.verify(notifications).sendApproved("O-1");
~~~

Ở hợp đồng ví dụ, ghi trạng thái trước khi thông báo là một yêu cầu hợp lý: không thông báo đơn đã duyệt nếu bước ghi trạng thái ném lỗi.

**Không kiểm tra thứ tự chỉ vì có `InOrder`.** Nếu nghiệp vụ cho phép ghi metrics hoặc audit cùng lúc, việc yêu cầu chúng chạy trước/sau một getter nội bộ sẽ làm test giòn mà không cải thiện độ tin cậy.

### `join()` khác `get()` khi future thất bại

- `join()` chờ hoàn thành và thường ném `CompletionException` khi future hoàn thành exceptionally.
- `get()` là API có checked exceptions như `InterruptedException` và `ExecutionException`; nó có thể hỗ trợ timeout bằng `get(timeout, unit)`.
- Không nên assert trực tiếp `IllegalStateException` từ `result.join()` nếu future chứa lỗi đó; thường phải kiểm tra `wrapped.getCause()`.

Ví dụ:

~~~java
CompletionException wrapped = assertThrows(
    CompletionException.class, result::join);
assertInstanceOf(IllegalStateException.class, wrapped.getCause());
~~~

Khi source của gateway hoàn thành exceptionally, **hợp đồng của `CheckoutService` trong ví dụ** chủ động chuyển sang `Outcome.REVIEW`, nên `result.join()` trả bình thường. Còn exception do chính `statuses.markApproved(...)` ném **bên trong continuation** sẽ khiến future kết quả hoàn thành exceptionally; service không tự chuyển lỗi ghi trạng thái thành `REVIEW`. Đây là hai loại lỗi khác nhau và phải test riêng.

## 7. Cho B hoàn thành trước A: kiểm thử nhánh độc lập không phụ thuộc thứ tự yêu cầu

Giả sử có hai lệnh được gửi theo thứ tự:

~~~text
T0: checkout(A) -> future A pending
T1: checkout(B) -> future B pending
T2: complete(B, REJECT)
    -> markRejected(B)
T3: complete(A, APPROVE)
    -> markApproved(A)
~~~

Trong test `laterRequestMayFinishBeforeEarlierRequest`, hai future nguồn khác nhau cho phép kiểm soát chính xác thứ tự completion:

~~~java
CompletableFuture<Decision> firstPending =
    new CompletableFuture<>();
CompletableFuture<Decision> secondPending =
    new CompletableFuture<>();

when(riskGateway.assess(first)).thenReturn(firstPending);
when(riskGateway.assess(second)).thenReturn(secondPending);

CompletableFuture<Outcome> firstResult =
    service.checkout(first);
CompletableFuture<Outcome> secondResult =
    service.checkout(second);

secondPending.complete(Decision.REJECT);
assertEquals(Outcome.REJECTED, secondResult.join());
assertFalse(firstResult.isDone());

firstPending.complete(Decision.APPROVE);
assertEquals(Outcome.APPROVED, firstResult.join());
~~~

Điểm cần hiểu: test này **không tạo hai thread**. Nó mô phỏng các tác vụ độc lập hoàn tất theo một thứ tự bất kỳ, nhờ đó kiểm tra service không giả định “yêu cầu gửi trước sẽ xử lý trước”.

Nếu production có cơ chế bảo đảm thứ tự theo khóa, serial execution, ordered queue hoặc transaction, cần kiểm thử điều đó bằng mô hình thực thi/adapter phù hợp. Hai future thủ công chỉ chứng minh cách service **phản ứng với thứ tự completion được cung cấp**.

## 8. Completion thất bại, lặp lại và hủy

### `completeExceptionally(error)`: kích hoạt nhánh lỗi có chủ đích

~~~java
CompletableFuture<Decision> pending =
    new CompletableFuture<>();
when(riskGateway.assess(order)).thenReturn(pending);

CompletableFuture<Outcome> result =
    service.checkout(order);

pending.completeExceptionally(
    new IllegalStateException("gateway offline"));

assertEquals(Outcome.REVIEW, result.join());
verify(statuses).markForReview(order.id());
~~~

Không cần để một executor thật ném exception hay chờ gateway timeout để test đường lỗi. Test có thể quyết định chính xác loại lỗi và thời điểm nhận lỗi.

### `complete(...)` lần hai không đổi kết quả đã chốt

Một `CompletableFuture` chỉ hoàn thành ở một trạng thái kết thúc: giá trị, lỗi hoặc bị hủy. Sau khi `pending.complete(APPROVE)` trả `true`, một `pending.complete(REJECT)` tiếp theo sẽ trả `false` và **không chuyển kết quả sang REJECT**.

Điều này bảo vệ kỹ thuật tương lai khỏi một số lỗi test, nhưng **không tự chứng minh nghiệp vụ không xử lý lặp**: một gateway có thể trả **hai future khác nhau**, một message broker có thể gửi **hai event khác nhau**, hoặc service có thể bị gọi lại hai lần. Muốn chứng minh idempotency thực sự cần hợp đồng, khóa nghiệp vụ và test phù hợp.

### `cancel(...)` không tương đương với gateway timeout hay rollback

`CompletableFuture.cancel(true)` thường chuyển future được gọi sang trạng thái hủy và các continuation phụ thuộc có thể quan sát cancellation như exceptional completion. Tuy nhiên:

- Với `CompletableFuture` thông thường, tham số `mayInterruptIfRunning` không bảo đảm dừng một I/O hoặc thread đang chạy.
- Hủy future **trả về từ service** không bảo đảm nó hủy future nguồn do gateway cung cấp.
- Hoàn thành trễ sau cancellation không tự đảo ngược side effect đã xảy ra.
- Chính sách production khi timeout/cancel là bỏ qua, retry, manual review hay bù trừ phải được định nghĩa riêng.

Không biến test `completeExceptionally(new TimeoutException(...))` thành tuyên bố đã thử một timeout thực của HTTP client. Nó chỉ thử cách service phản ứng **nếu được báo lỗi kiểu timeout**.

## 9. Callback truyền thống: giữ callback rồi tự kích hoạt bằng Mockito `Answer`

Không phải API nào cũng trả `CompletableFuture`. Một client legacy có thể nhận callback:

~~~java
interface DecisionCallback {
    void onApproved();
    void onRejected();
    void onError(Throwable cause);
}

interface LegacyRiskClient {
    void assess(Order order, DecisionCallback callback);
}
~~~

Đối với loại này, ta có thể dùng `doAnswer(...)` hoặc `ArgumentCaptor` để **giữ callback mà không kích hoạt ngay**, rồi chọn lúc nào gọi success/failure.

Ví dụ đoạn rút gọn trong một test đã có `LegacyRiskClient client` và `Order order`:

~~~java
AtomicReference<DecisionCallback> captured =
    new AtomicReference<>();

doAnswer(invocation -> {
    captured.set(invocation.getArgument(
        1, DecisionCallback.class));
    return null;
}).when(client).assess(eq(order), any(DecisionCallback.class));

// Act: service đăng ký callback với client.
serviceUsingLegacyClient.checkout(order);

assertNotNull(captured.get());
// Nếu hợp đồng yêu cầu, verify chưa có side effect tại đây.

// Test chủ động kích hoạt nhánh đã duyệt khi sẵn sàng.
captured.get().onApproved();
~~~

Đây là **đoạn minh họa kỹ thuật**, không phải phần có thể ghép trực tiếp vào `ControlledCompletionTest` vì service trong ví dụ hoàn chỉnh dùng `CompletableFuture`, không dùng `LegacyRiskClient`. Khi áp dụng, cần import `AtomicReference`, matcher `eq/any` và tạo service tương ứng.

Sự khác biệt:

| API phụ thuộc | Công cụ điều khiển completion | Điều kiểm tra |
| --- | --- | --- |
| Trả `CompletableFuture<Decision>` | `new CompletableFuture<>()` rồi `complete/completeExceptionally`. | Nhánh phản ứng với giá trị, lỗi hoặc thời điểm hoàn thành future. |
| Nhận callback `DecisionCallback` | `ArgumentCaptor` hoặc `doAnswer` để lưu callback, sau đó gọi `onApproved/onError`. | Nhánh callback được kích hoạt đúng lúc. |
| Trả `CompletionStage<T>` | Có thể trả một `CompletableFuture<T>` vì nó triển khai `CompletionStage`. | Chỉ điều khiển completion qua reference có khả năng complete do test sở hữu. |
| Phát sự kiện qua broker | Fake broker/consumer hoặc test integration phù hợp. | Delivery, duplicate event, ordering thực cần test khác. |

**Không gọi callback ngay trong stubbing nếu bài test muốn kiểm tra trạng thái “chưa hoàn thành”.** Để callback được giữ lại, service phải có cơ hội đăng ký các bước xử lý trước khi test chủ động kích hoạt.

## 10. Khi có executor thật: thêm đồng bộ, không thêm ngủ

Ví dụ hoàn chỉnh ở phần 4 cố ý **không dùng thread phụ**. Điều này loại bỏ tính không xác định khi mục tiêu chỉ là test logic chuyển nhánh. Nhưng khi yêu cầu là “kiểm tra task chạy trong executor”, phải phân biệt:

- **Task đã được gửi** vào executor.
- **Task đã bắt đầu** chạy.
- **Task đã nhận future/callback và đăng ký continuation**.
- **Pipeline đã hoàn thành**, bao gồm những side effect thuộc future kết quả.

Nếu `service.checkout(...)` bản thân được gọi ở worker thread, test cần biết thời điểm gọi service đã kết thúc bước đăng ký:

~~~java
ExecutorService executor =
    Executors.newSingleThreadExecutor();

try {
    Future<CompletableFuture<Outcome>> submitted =
        executor.submit(() -> service.checkout(order));

    // Future ngoài hoàn thành: lời gọi checkout đã trả về.
    CompletableFuture<Outcome> result =
        submitted.get(5, TimeUnit.SECONDS);

    // Nếu gateway mock trả pending chưa hoàn thành,
    // giờ có thể kiểm tra tiền điều kiện trước completion.
    assertFalse(result.isDone());
    verifyNoInteractions(statuses, notifications);

    pending.complete(Decision.APPROVE);
    assertEquals(Outcome.APPROVED,
        result.get(5, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
}
~~~

Đây là **đoạn bổ sung** cần các import `ExecutorService`, `Executors`, `Future`, `TimeUnit` và các biến `service/order/pending/statuses/notifications` từ một test có context tương ứng. Nó minh họa việc chờ **lời gọi checkout trả về** trước khi assert; không phải một file tự chạy riêng.

Trong hệ thống phức tạp, `CountDownLatch` hoặc `CyclicBarrier` giúp dừng task tại một điểm đã biết để ép các interleaving cần kiểm tra. Latch không tự biến unit test thành concurrency proof; test phải **nói rõ mình đang chặn ở bước nào** và phải có timeout, cleanup, điều kiện kết thúc xác định.

**Tránh các mẫu sau:**

~~~java
// Không đáng tin: chỉ hy vọng task đã chạy sau 100 ms.
// Thread.sleep(100);
// verify(notifications).sendApproved("O-1");

// Không khuyến nghị coi đây là điều kiện hoàn tất pipeline:
// verify(notifications, timeout(1000)).sendApproved("O-1");
~~~

`verify(timeout(...))` của Mockito có thể có ích với một số tình huống kiểm tra tương tác eventually, nhưng nó không thay thế hoàn toàn **tín hiệu completion do service trả về**, không làm rõ thứ tự các nhánh và có thể phụ thuộc môi trường. Khi service cung cấp future kết quả, **chờ future đó có timeout hợp lý** thường vừa rõ vừa ổn định hơn.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao sai hoặc dễ vỡ | Cách cải thiện |
| --- | --- | --- |
| Stub gateway trả `completedFuture(APPROVE)` cho mọi test | Nhánh success chạy ngay, không quan sát được trạng thái trước completion. | Dùng `new CompletableFuture<>()` chưa hoàn thành khi cần kiểm soát thời điểm. |
| Gọi `Thread.sleep` để “chờ callback” | Không có bảo đảm task đã đến bước mong muốn. | Test tự `complete(...)`, hoặc chờ `Future.get`/latch có timeout. |
| Verify trước khi worker thực sự đăng ký callback | Có thể thấy “chưa có tương tác” chỉ vì worker chưa chạy. | Đồng bộ ở điểm đã biết trước khi assert trạng thái đang chờ. |
| Dùng một future cho nhiều test | Future đã hoàn thành không reset; test phụ thuộc thứ tự chạy. | Tạo future mới trong từng test. |
| Chỉ kiểm tra `pending.isDone()` sau `complete` | Future nguồn đã xong, chưa chắc mọi bước phụ thuộc đã hoàn tất trong pipeline async. | Assert/chờ **future kết quả của service**. |
| Coi `join` ném nguyên exception nguồn | Lỗi có thể được bọc `CompletionException`. | Kiểm tra `getCause()` hoặc hợp đồng xử lý lỗi của service. |
| Gộp lỗi gateway với lỗi ghi trạng thái | Test không phân biệt nhánh review và pipeline thất bại. | Dùng riêng `completeExceptionally` và `doThrow` trên status mock. |
| Dùng `InOrder` cho mọi helper/getter | Test vỡ khi refactor hợp lệ. | Chỉ kiểm tra thứ tự thuộc hợp đồng, ví dụ lưu trước gửi. |
| Coi hoàn thành nguồn hai lần là bằng chứng idempotency | Các request/event độc lập vẫn có thể xử lý lặp. | Test idempotency key và side effect ở cấp thích hợp. |
| Nghĩ `complete(...)` luôn chạy callback cùng một thread | Scheduler phụ thuộc loại stage và trạng thái đăng ký. | Giữ test nhánh logic độc lập scheduling; test thread riêng khi cần. |
| Gọi `cancel(true)` rồi khẳng định I/O đã bị interrupt | `CompletableFuture` không bảo đảm dừng tác vụ nền. | Kiểm tra contract cancel/timeout thực tế của adapter. |
| Dùng mock callback nhưng kích hoạt ngay trong `doAnswer` | Không còn cơ hội assert trạng thái chưa hoàn thành. | Capture callback, gọi sau các tiền kiểm tra. |

## 12. Bài luyện tập và checklist

Thực hiện các thử nghiệm độc lập trên `ControlledCompletionTest`:

1. **Chưa hoàn thành:** thêm một assertion trước `pending.complete(...)` để xác nhận chưa có lời gọi `sendApproved`. Giải thích vì sao thời điểm đó đã được kiểm soát.
2. **Đảo nhánh:** trong test `approvedBranchWaitsAndStoresBeforeNotifying`, đổi `complete(APPROVE)` thành `complete(REJECT)` nhưng giữ assertion success; quan sát test thất bại và chỉnh lại kỳ vọng theo hợp đồng.
3. **Thứ tự quan trọng:** tạm đổi thứ tự `notifications.sendApproved` và `statuses.markApproved` trong service. Quan sát test `InOrder` phát hiện vi phạm; khôi phục code đúng.
4. **Hai yêu cầu:** cho A và B được gửi theo thứ tự A→B nhưng hoàn thành B→A; thêm assertion B đã xong khi A vẫn pending.
5. **Lỗi gateway:** dùng `completeExceptionally(new TimeoutException("risk timeout"))`, xác nhận nhánh review theo hợp đồng minh họa và không có notification. Đừng khẳng định test này chứng minh timeout mạng thật.
6. **Lỗi ghi trạng thái:** cho `markRejected` ném exception, rồi xác nhận future kết quả thất bại và `sendRejected` chưa chạy.
7. **Completion lặp:** gọi `complete(APPROVE)` hai lần, rồi gọi `completeExceptionally(...)`. Xác nhận chỉ lời gọi đầu đổi trạng thái; giải thích vì sao vẫn cần test idempotency của request độc lập.
8. **Future hoàn thành sẵn:** dùng `completedFuture(REJECT)` và quan sát nhánh xử lý có thể chạy ngay khi đăng ký `handle`; đừng giả định mọi lời gọi trả future đều trì hoãn.
9. **Callback legacy:** viết một service nhận callback; dùng `ArgumentCaptor` hoặc `doAnswer` giữ callback, assert trạng thái trước callback, rồi lần lượt gọi `onApproved`, `onRejected` và `onError` trong các test riêng.
10. **Executor thực:** chạy `service.checkout(...)` trong executor do test quản lý, dùng `Future.get(timeout)` để biết lời gọi đã đăng ký xong, chủ động complete future nguồn rồi đợi future kết quả. Bổ sung cleanup executor trong `finally`.

Khi thiết kế test async, hãy tự hỏi:

- **Ai sở hữu điểm hoàn thành?** Test có giữ được một future chưa xong hoặc callback để kích hoạt sau không?
- **Có assert trước completion không?** Những side effect nào tuyệt đối chưa được phép xảy ra?
- **Sau completion sẽ đi nhánh nào?** Giá trị, exceptional completion hay cancellation?
- **Đang chờ future nguồn hay future kết quả?** Bước nào mới bảo đảm side effect đã kết thúc?
- **Thứ tự nào là hợp đồng?** Lưu trạng thái trước gửi thông báo, hay chỉ có kết quả cuối?
- **Có nhiều yêu cầu độc lập không?** Chúng có được hoàn thành ngược thứ tự đăng ký mà vẫn đúng?
- **Có thread thật không?** Nếu có, test đã đồng bộ ở điểm đã biết và cleanup executor chưa?
- **Assertion có đang hứa quá mức không?** Kiểm thử completion giả lập chưa chứng minh thread safety, delivery hay transaction thật.

**Tiêu chí hoàn thành:** người học tự viết được test dùng `CompletableFuture` chưa hoàn thành, assert không có side effect trước completion, chủ động kích hoạt `complete` và `completeExceptionally`, kiểm tra đúng nhánh và thứ tự tác động quan trọng qua Mockito, đồng thời không nhầm điều khiển completion với kiểm thử concurrency thật.

**Ghi nhớ:** thay vì đợi bằng `Thread.sleep`, hãy **giữ quyền quyết định khi nào future/callback hoàn thành**. Kiểm tra trạng thái trước khi hoàn tất, hoàn tất theo từng giá trị hoặc lỗi có chủ đích, rồi assert **future kết quả của service** và các tương tác quan trọng. Đây là cách làm unit test bất đồng bộ nhanh, xác định, dễ đọc và ít vỡ khi refactor.
