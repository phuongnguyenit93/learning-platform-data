# Phân biệt thứ tự lời gọi với thứ tự hoàn thành công việc

Trong unit test Java với Mockito, câu lệnh `InOrder.verify(...)` thường được dùng để chứng minh các phương thức trên một hoặc nhiều mock đã được gọi theo một thứ tự nhất định. Tuy nhiên, **“phương thức A được gọi trước phương thức B” không đồng nghĩa “công việc A đã hoàn tất trước khi công việc B bắt đầu”**. Sự khác nhau trở nên đặc biệt quan trọng với xử lý bất đồng bộ, message queue, callback, `CompletableFuture` hoặc các thao tác gửi yêu cầu tới hệ thống bên ngoài.

Ví dụ, service có thể gọi `repository.save(...)` rồi `publisher.publish(...)` theo đúng thứ tự trong mã Java. Nếu `save(...)` chỉ *khởi động một yêu cầu ghi bất đồng bộ*, lời gọi `publish(...)` hoàn toàn có thể xảy ra **trước khi dữ liệu được lưu thành công**. Một test chỉ dùng `InOrder` có thể vẫn đạt, dù yêu cầu nghiệp vụ “chỉ phát sự kiện sau khi lưu xong” đã bị vi phạm.

Bài học thuộc chương **Thứ tự lời gọi** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Mục tiêu là dùng test double và Mockito để cô lập phụ thuộc, biết xác minh thứ tự tương tác bằng `InOrder`, kiểm tra **trạng thái hoàn thành** bằng công cụ phù hợp, và tránh tạo test dễ vỡ khi refactor vì xác minh quá nhiều bước triển khai.

## 1. Ba thời điểm không được đánh đồng

Với một thao tác có thể chạy bất đồng bộ, nên phân biệt:

| Khái niệm | Điều gì đã xảy ra? | Quan sát bằng gì trong unit test? |
| --- | --- | --- |
| **Lời gọi bắt đầu (invocation)** | Mã gọi `port.save(id)` hoặc `port.send(event)` | Mockito `verify`, `InOrder`; kiểm tra đối số bằng matcher hoặc `ArgumentCaptor` |
| **Phương thức trả quyền điều khiển (return)** | Lời gọi Java trả về một giá trị, ví dụ `CompletableFuture` | Assertion trên giá trị trả về, hoặc dùng test double mô phỏng kết quả trả về |
| **Công việc thực sự hoàn tất (completion)** | Lưu dữ liệu xong, thanh toán thành công, callback nhận phản hồi, future complete | Kiểm tra `isDone()`, kết quả future/callback, trạng thái nghiệp vụ hoặc tín hiệu hoàn thành có chủ đích |

Đối với **phương thức đồng bộ** và triển khai đúng hợp đồng, hai câu lệnh gọi liên tiếp trên một thread thường có thứ tự: lời gọi thứ nhất trả về trước khi câu lệnh thứ hai được thực thi. Nhưng điều đó chỉ nói **phương thức đã trả về**. Nếu phương thức thứ nhất chỉ gửi yêu cầu sang queue hoặc tạo tác vụ chạy nền, công việc mà nó khởi động có thể còn dang dở.

```mermaid
flowchart TD
    A["Gọi save(id)"] --> B["save trả CompletableFuture đang pending"]
    B --> C["Gọi publish(event)"]
    C --> D["save mới hoàn tất"]
    A -. "InOrder nhận ra" .-> C
    D -. "Cần kiểm tra completion riêng" .-> E["Kết quả future hoặc trạng thái nghiệp vụ"]
```

**Kết luận nền tảng:** `InOrder` quan sát **thứ tự các lời gọi được Mockito ghi nhận trên mock**. Nó không tự biết tác vụ sau mỗi lời gọi đã ghi database, thanh toán, gửi email hay hoàn tất xử lý từ xa hay chưa.

## 2. `InOrder` làm được gì?

Mockito cho phép tạo đối tượng xác minh thứ tự bằng:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(firstMock, secondMock);
order.verify(firstMock).firstMethod();
order.verify(secondMock).secondMethod();
```

Trong đoạn minh họa, `firstMock`, `secondMock` là các mock đã được tạo; `firstMethod()` và `secondMethod()` là phương thức của hai interface tương ứng. Ý nghĩa: có các **lời gọi khớp được ghi nhận** theo thứ tự đã yêu cầu.

- `inOrder(mock1, mock2)` có thể kiểm tra trình tự giữa **nhiều mock**.
- `inOrder(mock)` cũng dùng được khi kiểm tra thứ tự các lời gọi trên **cùng một mock**.
- `order.verify(mock).method(...)` vẫn dùng được `eq`, `argThat`, `anyString`, `times(...)` và các matcher/chế độ tương thích.
- `order.verify(...)` kiểm tra tương tác, **không trả về kết quả công việc đã hoàn thành**.
- `order.verifyNoMoreInteractions()` có thể kiểm tra không còn tương tác chưa được xác minh **sau điểm đang xét trong thứ tự**; không nên thêm theo thói quen khi các tương tác khác không thuộc hợp đồng.

Không cần dùng `InOrder` nếu chỉ muốn biết một lời gọi đã xảy ra:

```java
verify(repository).save("O-42");
```

`verify(...)` ở đây chỉ xác minh lời gọi `save("O-42")`, không khẳng định nó xảy ra trước hoặc sau bất cứ lời gọi nào khác.

## 3. Ví dụ đồng bộ: thứ tự gọi phản ánh hợp đồng quy trình

Giả sử quy trình mua hàng có ba bước **đồng bộ**: giữ tồn kho, thu tiền, xuất thông báo. Mã minh họa dùng Java 17 và JUnit 5.

### Mã nghiệp vụ

```java
interface InventoryPort {
    String reserve(String sku, int quantity);
}

interface BillingPort {
    String charge(String reservationId);
}

interface ReceiptPort {
    void publish(String paymentId);
}

record PurchaseReceipt(String reservationId, String paymentId) {}

final class PurchaseService {
    private final InventoryPort inventory;
    private final BillingPort billing;
    private final ReceiptPort receiptPort;

    PurchaseService(
        InventoryPort inventory,
        BillingPort billing,
        ReceiptPort receiptPort
    ) {
        this.inventory = inventory;
        this.billing = billing;
        this.receiptPort = receiptPort;
    }

    PurchaseReceipt buy(String sku, int quantity) {
        String reservationId = inventory.reserve(sku, quantity);
        String paymentId = billing.charge(reservationId);
        receiptPort.publish(paymentId);
        return new PurchaseReceipt(reservationId, paymentId);
    }
}
```

### Test kết quả và thứ tự tương tác

```java
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PurchaseServiceTest {
    @Test
    void reservesBeforeChargingAndPublishesReceiptLast() {
        InventoryPort inventory = mock(InventoryPort.class);
        BillingPort billing = mock(BillingPort.class);
        ReceiptPort receiptPort = mock(ReceiptPort.class);

        when(inventory.reserve("SKU-7", 2)).thenReturn("RES-1");
        when(billing.charge("RES-1")).thenReturn("PAY-9");

        PurchaseService service =
            new PurchaseService(inventory, billing, receiptPort);

        PurchaseReceipt result = service.buy("SKU-7", 2);

        assertEquals(new PurchaseReceipt("RES-1", "PAY-9"), result);

        InOrder order = inOrder(inventory, billing, receiptPort);
        order.verify(inventory).reserve("SKU-7", 2);
        order.verify(billing).charge("RES-1");
        order.verify(receiptPort).publish("PAY-9");
    }
}
```

Ở đây `InOrder` có giá trị khi yêu cầu **giữ chỗ trước khi thu tiền, thu tiền trước khi công bố biên nhận** là một ràng buộc thực sự. Stubbing quy định dữ liệu các dependency trả về, assertion kiểm tra `PurchaseReceipt`, còn `InOrder` kiểm tra trình tự tương tác với các cổng ngoài.

Nếu thứ tự chỉ là một cách triển khai và bài test chỉ cần bảo đảm mã biên nhận cuối cùng chính xác, việc verify cả ba bước có thể là **over-verification**: thay đổi kiến trúc nội bộ hợp lệ sẽ làm test vỡ. Hãy xác nhận xem thứ tự có phải hợp đồng nghiệp vụ hoặc yêu cầu an toàn dữ liệu không.

**Giới hạn ngay trong ví dụ này:** mock `receiptPort.publish(...)` là `void` nên không xuất bản thông báo thật. Test xác minh *lời gọi xuất bản đã được yêu cầu*, không chứng minh hệ thống downstream đã nhận hoặc xử lý thông báo.

## 4. Bẫy bất đồng bộ: `InOrder` đạt nhưng công việc chưa xong

Thay vì trả kết quả đồng bộ, giả sử bộ lưu trữ trả về một `CompletableFuture`. Service gọi lưu tài liệu rồi thông báo đã nhận tài liệu:

```java
import java.util.concurrent.CompletableFuture;

interface StoragePort {
    CompletableFuture<String> save(String documentId);
}

interface MessagePort {
    void publishSaved(String documentId);
}

final class SubmissionService {
    private final StoragePort storage;
    private final MessagePort messages;

    SubmissionService(StoragePort storage, MessagePort messages) {
        this.storage = storage;
        this.messages = messages;
    }

    CompletableFuture<String> submit(String documentId) {
        CompletableFuture<String> result = storage.save(documentId);
        messages.publishSaved(documentId);
        return result;
    }
}
```

Đoạn code trên **có thể sai nghiệp vụ** nếu sự kiện `publishSaved` phải chỉ xuất hiện *sau khi việc lưu hoàn tất*. Lời gọi `save` được thực hiện trước `publishSaved`, nhưng future `result` có thể vẫn đang chờ.

### Test chứng minh lời gọi đúng thứ tự nhưng chưa hoàn thành

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class SubmissionServiceInvocationTest {
    @Test
    void showsPublishingCanHappenBeforeSaveCompletes() {
        StoragePort storage = mock(StoragePort.class);
        MessagePort messages = mock(MessagePort.class);
        CompletableFuture<String> pendingSave = new CompletableFuture<>();
        when(storage.save("DOC-1")).thenReturn(pendingSave);

        CompletableFuture<String> result =
            new SubmissionService(storage, messages).submit("DOC-1");

        InOrder order = inOrder(storage, messages);
        order.verify(storage).save("DOC-1");
        order.verify(messages).publishSaved("DOC-1");

        // Dù lời gọi publish đã xảy ra, thao tác lưu vẫn chưa hoàn tất.
        assertFalse(pendingSave.isDone());
        assertFalse(result.isDone());

        pendingSave.complete("STORED");
        assertEquals("STORED", result.join());
        verify(messages).publishSaved("DOC-1");
    }
}
```

Test minh họa này **pass** nhưng cho thấy một thiết kế chưa đủ bảo đảm. `InOrder` chứng minh thứ tự **gọi phương thức**; hai assertion `isDone()` chứng minh lúc thông báo đã được gửi thì future lưu vẫn chưa hoàn tất.

Việc `pendingSave.complete("STORED")` xảy ra **sau** bước `verify` là do test tự điều khiển. Không cần `Thread.sleep(...)`, executor thật hay chờ theo thời gian nên kết quả có tính xác định.

**Phân biệt ý nghĩa của hai lời gọi**:

- `storage.save("DOC-1")`: yêu cầu lưu đã được chuyển sang dependency.
- `pendingSave.complete("STORED")`: kết quả lưu giả lập được test đánh dấu là đã hoàn thành.

Trong một hệ thống thật, future có thể hoàn tất thành công, hoàn tất lỗi hoặc không bao giờ hoàn tất; các tình huống đó phải được xử lý ở mức ứng dụng. `InOrder` không cho biết trạng thái nào đã xảy ra.

## 5. Sửa luồng: chỉ thông báo sau khi future hoàn tất

Nếu quy tắc là **chỉ phát sự kiện sau khi lưu thành công**, hãy liên kết thông báo với sự hoàn thành của `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;

final class AfterSaveService {
    private final StoragePort storage;
    private final MessagePort messages;

    AfterSaveService(StoragePort storage, MessagePort messages) {
        this.storage = storage;
        this.messages = messages;
    }

    CompletableFuture<String> submit(String documentId) {
        return storage.save(documentId)
            .thenApply(savedId -> {
                messages.publishSaved(documentId);
                return savedId;
            });
    }
}
```

`thenApply(...)` chạy hàm chuyển đổi sau khi stage `save` hoàn tất **thành công**. Trong ví dụ này, callback gọi `publishSaved` rồi trả lại `savedId`; future kết quả chỉ hoàn tất bình thường sau khi callback đã kết thúc. Nếu stage lưu hoàn tất lỗi, `thenApply` không chạy nên thông báo không được gửi.

### Test đúng vào ranh giới “chưa xong / đã xong”

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AfterSaveServiceTest {
    @Test
    void publishesOnlyAfterSaveCompletesSuccessfully() {
        StoragePort storage = mock(StoragePort.class);
        MessagePort messages = mock(MessagePort.class);
        CompletableFuture<String> pendingSave = new CompletableFuture<>();
        when(storage.save("DOC-1")).thenReturn(pendingSave);

        CompletableFuture<String> result =
            new AfterSaveService(storage, messages).submit("DOC-1");

        verify(storage).save("DOC-1");
        verifyNoInteractions(messages); // Chưa có kết quả lưu.
        assertFalse(result.isDone());

        pendingSave.complete("STORED");

        assertEquals("STORED", result.join());
        verify(messages).publishSaved("DOC-1");

        InOrder order = inOrder(storage, messages);
        order.verify(storage).save("DOC-1");
        order.verify(messages).publishSaved("DOC-1");
    }
}
```

Điểm then chốt không phải chỉ là hai câu `InOrder.verify(...)` ở cuối, mà là **`verifyNoInteractions(messages)` trước khi hoàn tất future**. Nó chứng minh không gửi thông báo quá sớm. Sau `pendingSave.complete(...)`, test kiểm tra cả kết quả công việc và lời gọi gửi thông báo.

Trong một triển khai khác, nếu gọi `publishSaved` là thao tác bất đồng bộ và bản thân nó trả về `CompletableFuture<Void>`, chỉ đợi future lưu thôi **vẫn chưa bảo đảm publish hoàn tất**. Khi đó cần chờ stage của publish bằng cách kết hợp futures, ví dụ `thenCompose(...)`.

### Kiểm thử đường lỗi, không phát sự kiện khi lưu thất bại

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AfterSaveFailureTest {
    @Test
    void doesNotPublishIfSaveFails() {
        StoragePort storage = mock(StoragePort.class);
        MessagePort messages = mock(MessagePort.class);
        CompletableFuture<String> pending = new CompletableFuture<>();
        when(storage.save("DOC-BAD")).thenReturn(pending);

        CompletableFuture<String> result =
            new AfterSaveService(storage, messages).submit("DOC-BAD");

        pending.completeExceptionally(
            new IllegalStateException("Storage unavailable")
        );

        assertThrows(java.util.concurrent.CompletionException.class, result::join);
        verifyNoInteractions(messages);
    }
}
```

Trường hợp này bảo đảm “không thông báo thành công nếu lưu thất bại”. Nó kiểm tra một **điều kiện nghiệp vụ**, không phải thứ tự triển khai tùy ý.

## 6. `thenApply`, `thenCompose` và `thenCombine`: quan hệ nào giữa các tác vụ?

Các phương thức `CompletableFuture` thể hiện những quan hệ khác nhau:

| Cách nối | Ý nghĩa | Có ràng buộc thứ tự hoàn thành? |
| --- | --- | --- |
| `first.thenApply(value -> transform(value))` | Chỉ tính toán sau khi `first` hoàn tất thành công | Có, `transform` phụ thuộc kết quả `first` |
| `first.thenCompose(value -> nextAsync(value))` | Chỉ bắt đầu stage tiếp theo sau khi `first` hoàn tất thành công, rồi **làm phẳng** future lồng nhau | Có quan hệ nhân quả: stage sau chỉ được bắt đầu khi stage trước thành công |
| `first.thenCombine(second, (a, b) -> ...)` | Chờ **cả hai** future hoàn tất thành công rồi kết hợp kết quả | Không đòi `first` hoàn tất trước `second` |
| `CompletableFuture.allOf(first, second)` | Chờ cả hai future hoàn tất | Không tự ấn định thứ tự hoàn thành giữa chúng |

Ví dụ cần **giữ chỗ thành công trước khi gọi thanh toán**:

```java
import java.util.concurrent.CompletableFuture;

interface ReservationPort {
    CompletableFuture<String> reserve(String orderId);
}

interface ChargePort {
    CompletableFuture<String> charge(String reservationId);
}

final class AsyncCheckoutService {
    private final ReservationPort reservation;
    private final ChargePort charge;

    AsyncCheckoutService(ReservationPort reservation, ChargePort charge) {
        this.reservation = reservation;
        this.charge = charge;
    }

    CompletableFuture<String> checkout(String orderId) {
        return reservation.reserve(orderId)
            .thenCompose(charge::charge);
    }
}
```

`thenCompose(charge::charge)` tạo **ràng buộc phụ thuộc**: không thể gọi `charge` trước khi `reserve` hoàn tất thành công và cung cấp `reservationId`. Kết quả trả về của `checkout` còn chờ future thanh toán hoàn tất.

### Test hai mốc hoàn thành

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AsyncCheckoutServiceTest {
    @Test
    void startsChargeOnlyAfterReservationCompletes() {
        ReservationPort reservation = mock(ReservationPort.class);
        ChargePort charge = mock(ChargePort.class);
        CompletableFuture<String> reservationDone = new CompletableFuture<>();
        CompletableFuture<String> chargeDone = new CompletableFuture<>();

        when(reservation.reserve("O-42")).thenReturn(reservationDone);
        when(charge.charge("RES-42")).thenReturn(chargeDone);

        CompletableFuture<String> result =
            new AsyncCheckoutService(reservation, charge).checkout("O-42");

        verify(reservation).reserve("O-42");
        verifyNoInteractions(charge);
        assertFalse(result.isDone());

        reservationDone.complete("RES-42");
        verify(charge).charge("RES-42");
        assertFalse(result.isDone()); // Thanh toán còn đang chờ.

        chargeDone.complete("PAY-42");
        assertEquals("PAY-42", result.join());

        InOrder order = inOrder(reservation, charge);
        order.verify(reservation).reserve("O-42");
        order.verify(charge).charge("RES-42");
    }
}
```

Test kiểm tra **ba điều quan trọng khác nhau**: lời gọi reserve đã xảy ra; **chưa** có charge khi reserve chưa hoàn tất; và future trả về của checkout chỉ hoàn tất sau khi charge cũng hoàn tất. `InOrder` kiểm tra thứ tự lời gọi như một bằng chứng bổ sung, nhưng không thay thế hai assertion về trạng thái future.

Nếu chỉ kiểm tra `order.verify(reservation).reserve(...)` rồi `order.verify(charge).charge(...)`, một triển khai gọi thanh toán quá sớm vẫn có thể vượt qua test.

## 7. Hai lời gọi theo thứ tự A → B nhưng hoàn thành B → A

Đôi khi hệ thống cố ý **khởi động hai công việc độc lập**, không cần chờ công việc thứ nhất xong mới khởi động công việc thứ hai:

```java
import java.util.concurrent.CompletableFuture;

interface JobPort {
    CompletableFuture<String> run(String jobId);
}

final class ParallelCoordinator {
    private final JobPort jobs;

    ParallelCoordinator(JobPort jobs) {
        this.jobs = jobs;
    }

    CompletableFuture<String> runBoth() {
        CompletableFuture<String> a = jobs.run("A");
        CompletableFuture<String> b = jobs.run("B");
        return a.thenCombine(b, (av, bv) -> av + "+" + bv);
    }
}
```

Test cho hai future hoàn tất theo **thứ tự ngược lại**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ParallelCoordinatorTest {
    @Test
    void invocationOrderAndCompletionOrderCanBeOpposite() {
        JobPort jobs = mock(JobPort.class);
        CompletableFuture<String> futureA = new CompletableFuture<>();
        CompletableFuture<String> futureB = new CompletableFuture<>();
        List<String> completions = new ArrayList<>();
        futureA.thenRun(() -> completions.add("A"));
        futureB.thenRun(() -> completions.add("B"));

        when(jobs.run("A")).thenReturn(futureA);
        when(jobs.run("B")).thenReturn(futureB);

        CompletableFuture<String> combined =
            new ParallelCoordinator(jobs).runBoth();

        InOrder order = inOrder(jobs);
        order.verify(jobs).run("A");
        order.verify(jobs).run("B");

        futureB.complete("B-DONE");
        assertFalse(combined.isDone());
        futureA.complete("A-DONE");

        assertEquals(List.of("B", "A"), completions);
        assertEquals("A-DONE+B-DONE", combined.join());
    }
}
```

Tại đây:

- **Thứ tự lời gọi** tới mock: `run("A")` rồi `run("B")`; `InOrder` xác minh đúng.
- **Thứ tự hoàn thành** do test chủ động quyết định: future B complete rồi mới đến A; danh sách `completions` là `["B", "A"]`.
- `thenCombine` tạo kết quả khi **cả hai** future đã hoàn tất, không bắt buộc A hoàn tất trước B.

Đây **không phải** race condition ngẫu nhiên: test thực hiện hai `complete(...)` tuần tự trong cùng thread, không cần `Thread.sleep`. Trong môi trường chạy thật, thứ tự hoàn thành có thể phụ thuộc lịch thực thi của thread, network hoặc hệ thống ngoài.

## 8. Kiểm thử thời điểm hoàn thành: chọn bằng chứng đúng

| Yêu cầu cần chứng minh | Công cụ/quan sát nên dùng |
| --- | --- |
| Gọi `reserve` trước `charge` | `InOrder` trên các mock |
| `charge` **chưa được gọi** trước khi reserve complete | Future pending do test kiểm soát + `verifyNoInteractions(charge)` tại mốc trước complete |
| Workflow chưa hoàn tất khi charge còn pending | `assertFalse(result.isDone())` |
| Workflow hoàn tất thành công sau khi charge complete | `chargeFuture.complete(...)` + `assertEquals(expected, result.join())` |
| Khi reserve lỗi, charge không được gọi | `completeExceptionally(...)` + `assertThrows(...)` + `verifyNoInteractions(charge)` |
| Hai tác vụ độc lập được khởi động A rồi B nhưng kết thúc B rồi A | `InOrder` cho invocation; các future chủ động complete và quan sát kết quả cho completion |
| Có sự kiện xuất hiện chỉ **sau** khi giao dịch thực sự commit | Xác nhận tín hiệu commit/hợp đồng kết quả phù hợp; thường cần cả integration test với tài nguyên thật |

**Điều `verify(..., timeout(ms))` không chứng minh:** Mockito có thể chờ đến khi **lời gọi mock xuất hiện** và xác minh nó, nhưng bản thân API đó **không chờ tác vụ bất đồng bộ phía sau lời gọi hoàn tất**. Tương tự, `after(ms)` liên quan việc xác minh tương tác theo khoảng thời gian, không phải một cam kết hoàn tất nghiệp vụ.

Vì thế, với unit test, nên ưu tiên future/callback hoặc scheduler do test điều khiển thay vì ngủ cố định rồi đoán việc đã chạy xong. Với integration test có tác vụ thật, dùng cơ chế chờ có deadline (ví dụ `get(timeout, unit)`) và quan sát tín hiệu hoàn thành đáng tin cậy, tránh treo vô hạn.

### Khi test có nhiều thread

Mockito ghi nhận các lời gọi mà mock nhận được. Nếu hai thread gọi hai mock độc lập mà không có quan hệ *happens-before* rõ ràng, thứ tự thực tế phụ thuộc việc lập lịch; dùng `InOrder` để khẳng định một thứ tự **không được hợp đồng yêu cầu** sẽ dễ tạo test chập chờn.

Nếu yêu cầu nghiệp vụ thật sự cần A trước B, hãy thiết kế quan hệ đồng bộ rõ ràng (future chaining, latch/coordination phù hợp, hoặc giao thức dịch vụ) rồi kiểm thử nó. Đừng dựa vào thứ tự log hoặc những lần chạy “trông có vẻ đúng”.

`InOrder` có thể hữu ích để chẩn đoán thứ tự các lời gọi quan sát được giữa nhiều mock, nhưng không thay thế mô hình đồng bộ của chương trình; càng không đủ để chứng minh transaction commit, Kafka acknowledgment hoặc email đã được nhận.

## 9. `InOrder` với matcher và `ArgumentCaptor`

Khi đối số phức tạp, ta có thể xác minh thứ tự và kiểm tra dữ liệu ở ranh giới. Ví dụ, một phiên bản của `ReceiptPort` có phương thức `publish(PaymentEvent)`:

```java
record PaymentEvent(String orderId, String paymentId) {}

interface EventPort {
    void publish(PaymentEvent event);
}
```

Nếu service gửi sự kiện sau khi gọi `billing.charge(...)`, test có thể sử dụng:

```java
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;

ArgumentCaptor<PaymentEvent> eventCaptor =
    ArgumentCaptor.forClass(PaymentEvent.class);
InOrder order = inOrder(billing, eventPort);

order.verify(billing).charge("RES-1");
order.verify(eventPort).publish(eventCaptor.capture());

assertEquals("PAY-9", eventCaptor.getValue().paymentId());
```

Đoạn trên minh họa một **ngữ cảnh test đã có** `billing`, `eventPort` là mock và service đã được chạy. `ArgumentCaptor` thu thập đối số đã gửi, còn `InOrder` kiểm tra thứ tự **lời gọi**. Không cái nào tự chứng minh sự kiện đã được message broker xác nhận.

Để so khớp trực tiếp điều kiện:

```java
import static org.mockito.ArgumentMatchers.argThat;

order.verify(eventPort).publish(argThat((PaymentEvent e) ->
    e != null && "PAY-9".equals(e.paymentId())
));
```

Ví dụ `argThat` là **cách thay thế** cho dòng `order.verify(eventPort).publish(eventCaptor.capture())`, không phải một phép verify thêm vào cùng chuỗi khi không có lời gọi khác. Dùng `ArgumentCaptor` khi muốn nhiều assertion chi tiết, dùng `argThat` khi điều kiện nghiệp vụ ngắn và rõ.

## 10. Những lỗi thiết kế test dễ gặp

| Hiểu lầm hoặc thói quen | Nguy cơ | Cách làm đúng |
| --- | --- | --- |
| `InOrder` đạt nên A đã xong trước B | Bắt đầu A không đồng nghĩa A hoàn tất | Kiểm tra future/callback hoặc trạng thái hoàn thành thực |
| `verify(mock).send(...)` nên người nhận chắc chắn đã xử lý | Mock chỉ ghi nhận một invocation | Phân biệt request, acknowledgment và kết quả downstream |
| Dùng `Thread.sleep(500)` rồi assert | Test chập chờn, nhanh/chậm tùy máy | Điều khiển future, callback, scheduler hoặc chờ tín hiệu có deadline |
| Gọi hai API bất đồng bộ tuần tự và giả định hoàn thành tuần tự | Tác vụ có thể hoàn thành ngược thứ tự | Dùng `thenCompose`/cơ chế phối hợp nếu bắt buộc phụ thuộc nhau |
| Bắt buộc mọi lời gọi nội bộ theo thứ tự cố định | Refactor hợp lệ làm hỏng test | Chỉ dùng `InOrder` cho trình tự thật sự thuộc hợp đồng |
| Thêm `verifyNoMoreInteractions` vào mọi test | Cấm cả lời gọi phụ hợp lệ không liên quan | Chỉ dùng khi mọi tương tác ngoài tập đã verify đều bị cấm |
| Chỉ verify thứ tự, không assert kết quả | Test có thể đạt khi kết quả nghiệp vụ sai | Kết hợp assertion trên kết quả và trạng thái |
| Dùng spy để thử một tiến trình có I/O thật | Lời gọi chưa stub có thể chạy tác dụng phụ | Mock đúng ranh giới; dùng fake tối giản khi cần mô phỏng trạng thái |
| Kiểm thử thứ tự giữa các thread không có đồng bộ | Kết quả phụ thuộc scheduling | Thiết kế/kiểm tra *happens-before* thay vì đoán thứ tự |

**Không dùng `reset(mock)` chỉ để làm “sạch” thứ tự tương tác giữa các pha**, vì nó xóa cả stubbing và lịch sử xác minh, làm test khó hiểu. Tạo mock riêng cho mỗi test và dùng fixture có phạm vi rõ ràng thường tốt hơn.

## 11. Quy trình quyết định có cần `InOrder` hay không

1. **Xác định hành vi quan sát được.** Ví dụ mã biên nhận, trạng thái workflow, ngoại lệ hay event phát ra.
2. **Hỏi thứ tự có thuộc hợp đồng không.** “Không charge trước khi giữ chỗ thành công” khác với “tôi muốn kiểm tra đúng từng dòng triển khai”.
3. **Phân biệt lời gọi và completion.** Nếu dependency trả `CompletableFuture` hoặc chỉ gửi lệnh vào queue, việc method trả về chưa phải công việc hoàn tất.
4. **Chọn test double tối thiểu.** Mock/stub giá trị đơn giản; fake nhỏ khi cần nhiều trạng thái; tránh spy chạy tác dụng phụ thật ngoài ý muốn.
5. **Đặt future ở trạng thái pending trước.** Gọi SUT, kiểm tra những lời gọi chưa được phép và `result.isDone()` khi nhiệm vụ chưa hoàn tất.
6. **Kích hoạt completion có chủ đích.** `complete(...)` hoặc `completeExceptionally(...)` để kiểm thử cả nhánh thành công/lỗi.
7. **Xác minh đúng điều kiện.** Dùng `InOrder` nếu yêu cầu là thứ tự gọi; dùng assertion trên future/trạng thái để chứng minh đã hoàn thành và kiểm tra chính sách “không sớm hơn”.
8. **Giữ test bền vững khi refactor.** Không khóa chặt thứ tự những thao tác phụ trợ không ảnh hưởng hợp đồng.

### Câu hỏi tự kiểm tra

**Câu 1.** `InOrder` xác nhận `storage.save("A")` xảy ra trước `publisher.publish("A")`. Có chắc dữ liệu A đã được lưu xong trước khi publish không?

**Trả lời:** Không. Nếu `save` trả future pending, lời gọi publish có thể xuất hiện trước khi lưu hoàn tất. Cần kiểm tra trạng thái future hoặc tín hiệu hoàn thành.

**Câu 2.** Vì sao test `verifyNoInteractions(publisher)` **trước khi** `pendingSave.complete(...)` có giá trị?

**Trả lời:** Nó chứng minh service chưa phát sự kiện khi kết quả lưu chưa được cung cấp. Đây là kiểm tra ranh giới thời điểm, không chỉ thứ tự hai lời gọi.

**Câu 3.** Hai công việc được gọi theo thứ tự A rồi B. Có thể hoàn thành B trước A không?

**Trả lời:** Có, nếu hai công việc chạy độc lập/bất đồng bộ. `InOrder` có thể đạt trong khi future B hoàn tất trước future A.

**Câu 4.** Muốn chỉ bắt đầu thanh toán sau khi future giữ chỗ hoàn tất thành công, nên dùng `thenCompose` hay gọi `charge` ngay sau `reserve`?

**Trả lời:** Dùng `reserve(...).thenCompose(reservationId -> charge(reservationId))` hoặc cơ chế phối hợp tương đương. Gọi hai method tuần tự trong mã không bảo đảm reservation bất đồng bộ đã xong.

**Câu 5.** `verify(mock, timeout(1000)).send(event)` chứng minh điều gì?

**Trả lời:** Mockito chờ trong một khoảng thời gian để xác minh lời gọi `send(event)` được ghi nhận; nó **không** chứng minh phía nhận đã xử lý xong sự kiện.

**Câu 6.** Khi nào không nên dùng `InOrder`?

**Trả lời:** Khi việc đổi thứ tự các thao tác phụ trợ không làm thay đổi hợp đồng và kết quả cần kiểm tra. Khi đó assertion kết quả hoặc verify một tương tác quan trọng thường phù hợp hơn.

**Ghi nhớ:** `InOrder` chứng minh **trình tự các lời gọi mock quan sát được**, không phải **trình tự công việc bất đồng bộ hoàn tất**. Với workflow có dependency bất đồng bộ, cần ràng buộc thực sự bằng `thenCompose` hoặc cơ chế tương đương, rồi kiểm tra các mốc pending/success/failure bằng future hoặc tín hiệu hoàn thành. Chỉ xác minh thứ tự khi nó thuộc hợp đồng; kết hợp assertion và interaction verification vừa đủ để unit test Mockito phản ánh đúng nghiệp vụ mà vẫn ổn định khi refactor.
