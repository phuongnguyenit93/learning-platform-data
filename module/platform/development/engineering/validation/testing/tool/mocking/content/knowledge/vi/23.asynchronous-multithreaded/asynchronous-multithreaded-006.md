# `timeout` và `after` trong verification: phạm vi và giới hạn

Khi một service xử lý công việc bất đồng bộ, lời gọi tới dependency có thể xảy ra sau khi method ban đầu đã trả về. Một test viết `verify(publisher).publish("O-42")` ngay sau khi gọi service có thể chạy trước worker thread và thất bại dù logic cuối cùng vẫn đúng. Mockito cung cấp hai verification mode có thời gian chờ là **`timeout(...)`** và **`after(...)`** để kiểm tra tương tác xuất hiện trong một khoảng thời gian.

Hai API này có vẻ giống nhau nhưng trả lời những câu hỏi khác nhau:

- `timeout(500)` chờ **tối đa** 500 mili giây và dừng ngay khi điều kiện verification đạt.
- `after(500)` chờ **đủ** 500 mili giây rồi mới kiểm tra điều kiện tại thời điểm kết thúc.

Sự khác nhau này đặc biệt quan trọng khi kiểm tra **số lần gọi chính xác**, **không được gọi**, hoặc **không được gọi quá số lần cho phép**. Dùng sai mode có thể khiến test pass quá sớm, bỏ sót lời gọi trùng hoặc tạo ra race condition.

Bài học thuộc chương **Bất đồng bộ và đa luồng** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành Java, JUnit 5 và Mockito; so sánh `timeout` với `after`, kết hợp `times`, `never`, `atLeast`, `atMost`, kiểm tra callback chạy trên executor, sử dụng `Future`/`CompletableFuture`/`CountDownLatch`, và hiểu giới hạn của kiểm thử dựa trên thời gian. Mục tiêu là kiểm tra **hành vi quan sát được** mà không làm test chậm, ngẫu nhiên hoặc dễ vỡ khi refactor.

## 1. Vì sao verification thông thường có thể thất bại với async?

Giả sử service đưa việc gửi event sang một executor:

```java
import java.util.concurrent.Executor;

interface EventPublisher {
    void publish(String eventId);
}

final class AsyncOrderNotifier {
    private final Executor executor;
    private final EventPublisher publisher;

    AsyncOrderNotifier(Executor executor, EventPublisher publisher) {
        this.executor = executor;
        this.publisher = publisher;
    }

    void notifyPaid(String orderId) {
        executor.execute(() -> publisher.publish(orderId));
    }
}
```

Lời gọi `notifyPaid("O-42")` chỉ xếp công việc lên executor. Worker có thể chưa chạy đến `publisher.publish(...)` khi test kiểm tra:

```java
notifier.notifyPaid("O-42");
verify(publisher).publish("O-42"); // Có thể kiểm tra quá sớm.
```

Đây là race giữa thread JUnit và worker. Mockito không tự chờ các thread hoàn thành công việc trước khi `verify(...)` chạy. Một cách để quan sát lời gọi bất đồng bộ là dùng verification mode có thời gian chờ:

```java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

notifier.notifyPaid("O-42");
verify(publisher, timeout(500)).publish("O-42");
```

Mockito sẽ chờ tối đa 500 ms để điều kiện xác minh trở thành đúng. Tuy nhiên, trước khi dùng `timeout`, hãy hỏi liệu SUT có cung cấp một `Future`, `CompletionStage`, callback hoặc latch để test chờ hoàn thành một cách xác định hơn không. **Chờ completion của công việc thường đáng tin cậy hơn chờ một invocation xuất hiện.**

## 2. Khác biệt cốt lõi giữa `timeout` và `after`

| Verification mode | Cách hoạt động | Khi điều kiện đạt sớm | Câu hỏi phù hợp |
| --- | --- | --- | --- |
| `timeout(500)` | Kiểm tra lặp lại trong thời gian tối đa 500 ms | Dừng ngay khi verification pass | “Lời gọi này có xuất hiện kịp thời không?” |
| `after(500)` | Chờ hết 500 ms rồi mới thực hiện verification | Không dừng sớm; luôn chờ hết khoảng thời gian | “Đến cuối khoảng quan sát, số lời gọi là bao nhiêu?” |

### `timeout`: chờ đến khi đạt hoặc hết hạn

```java
verify(publisher, timeout(500)).publish("O-42");
```

Nếu lời gọi xảy ra sau 20 ms, verification có thể pass và trả về ngay, không phải chờ đủ 500 ms. Nếu không có lời gọi khớp, verification đợi đến giới hạn rồi thất bại.

### `after`: chờ hết khoảng thời gian rồi mới kiểm tra

```java
verify(publisher, after(500)).publish("O-42");
```

Verification chờ đủ khoảng 500 ms rồi mới đánh giá. Nếu lời gọi đã xảy ra một lần trong thời gian đó, điều kiện mặc định `times(1)` đạt; nếu không có lời gọi, verification thất bại.

**Nhớ rằng:** `timeout` là *deadline để điều kiện trở thành đúng*; `after` là *độ trễ trước khi đánh giá điều kiện*. Hai mode đều nhận thời gian tính bằng mili giây. Chúng không đặt timeout cho HTTP request, không hủy task, không giới hạn thời gian chạy của SUT và không thay thế timeout ở tầng ứng dụng.

## 3. Sử dụng `timeout` với lời gọi async

Khi một API chỉ phát lệnh rồi trả về, test có thể cần đợi event tới mock:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

class AsyncOrderNotifierTimeoutTest {
    @Test
    void observesPublishedEventBeforeDeadline() throws InterruptedException {
        EventPublisher publisher = mock(EventPublisher.class);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            AsyncOrderNotifier notifier =
                new AsyncOrderNotifier(executor, publisher);

            notifier.notifyPaid("O-42");

            verify(publisher, timeout(500)).publish("O-42");
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

Test dùng executor riêng để có thể dọn dẹp thread sau khi chạy. `timeout(500)` kiểm tra rằng `publish("O-42")` được ghi nhận trước khi hết deadline. Nếu worker không chạy hoặc gọi sai ID, verification thất bại.

Ví dụ này cố ý kiểm tra một lời gọi fire-and-forget. Nếu `notifyPaid(...)` ném lỗi bên trong worker, verification thường không thấy invocation và cuối cùng thất bại; trong hệ thống thật nên có error handler hoặc completion channel để quan sát lỗi async rõ ràng hơn.

### Không dùng timeout quá ngắn

`timeout(5)` hoặc `timeout(10)` dễ thất bại trên CI, máy bận hoặc môi trường chạy test song song dù code không có bug. Deadline nên đủ rộng để bao gồm scheduling overhead trong môi trường được hỗ trợ. Đừng tăng lên hàng chục giây chỉ để che một task bị treo; hãy kiểm tra executor, deadlock, điều kiện hoàn thành và lỗi trong worker.

Thời gian của Mockito là thời gian thực, chịu ảnh hưởng bởi scheduler của JVM và hệ điều hành. Không có cam kết rằng verification sẽ thức dậy chính xác tại mili giây cuối cùng.

## 4. Dùng `after` để kiểm tra số lần gọi tại cuối khoảng quan sát

Giả sử hệ thống được yêu cầu phát đúng một event trong 300 ms. Nếu chỉ dùng:

```java
verify(publisher, timeout(300).times(1)).publish("O-42");
```

verification có thể pass ngay sau lần gọi đầu tiên. Nếu worker phát thêm một event trùng sau đó, test đã kết thúc verification và có thể bỏ sót lỗi.

Khi cần kiểm tra **chính xác số lần gọi tại cuối khoảng quan sát**, dùng:

```java
verify(publisher, after(300).times(1)).publish("O-42");
```

Mockito chờ hết 300 ms rồi xác minh tổng số lời gọi khớp tại thời điểm kiểm tra. Nếu không có lời gọi hoặc có hai lời gọi, `times(1)` thất bại.

| Mong muốn | Ví dụ | Điều kiện được kiểm tra |
| --- | --- | --- |
| Có ít nhất một lời gọi trong deadline | `timeout(500).atLeast(1)` | Dừng khi đã thấy ít nhất một |
| Đạt đủ hai lời gọi sớm nhất có thể | `timeout(500).times(2)` | Dừng khi số lời gọi đúng bằng hai ở một lần kiểm tra |
| Cuối cửa sổ có đúng một lời gọi | `after(500).times(1)` | Chờ hết 500 ms, rồi đếm chính xác |
| Cuối cửa sổ có tối đa hai lời gọi | `after(500).atMost(2)` | Chờ hết 500 ms, rồi kiểm tra không vượt hai |
| Cuối cửa sổ không có lời gọi khớp | `after(500).never()` | Chờ hết 500 ms, rồi xác minh số lời gọi bằng 0 |

**Chú ý về “đúng một lần”:** `after(500).times(1)` chỉ kiểm tra lịch sử invocation mà mock đang ghi nhận khi hết thời gian. Nó không bảo đảm trong tương lai sẽ không có lời gọi thứ hai sau khi verification kết thúc. Muốn kiểm tra lifecycle dài hơn, phải xác định rõ thời điểm công việc kết thúc hoặc khoảng quan sát cần bảo vệ.

## 5. `never()` và lỗi thường gặp với `timeout`

`never()` tương đương `times(0)`: điều kiện verification đạt khi chưa có lời gọi khớp. Vì điều kiện đó đúng ngay khi bắt đầu nếu mock chưa nhận lời gọi, biểu thức sau **không chờ để quan sát một khoảng thời gian không có lời gọi**:

```java
// Không dùng để chứng minh trong 500 ms không có event:
verify(publisher, timeout(500).never()).publish(any());
```

`timeout(500).never()` có thể pass ngay lập tức vì số lời gọi đang là 0. Một event xuất hiện 100 ms sau đó sẽ không làm verification vừa pass quay lại thất bại.

Để chờ hết khoảng quan sát rồi xác minh không có lời gọi:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.after;
import static org.mockito.Mockito.verify;

verify(publisher, after(500).never()).publish(any());
```

Trong ví dụ này, `any()` tổng quát khớp cả `null`; nếu dùng `anyString()`, matcher chỉ khớp chuỗi khác null theo hành vi matcher của Mockito. Chọn matcher theo đúng phạm vi cần cấm.

### Cấm một method hay cấm mọi tương tác?

`after(500).never()` được gắn với **một invocation cụ thể**:

```java
verify(publisher, after(500).never()).publish(any());
```

Nó cấm lời gọi `publish(...)` khớp matcher trong lịch sử được kiểm tra. Nếu mock còn method `flush()` hoặc `close()`, những method đó không nằm trong assertion này.

`verifyNoInteractions(mock)` là API khác, không nhận `VerificationMode` như `after(...)`. Nếu yêu cầu là “không có bất kỳ tương tác nào với object trong khoảng quan sát”, hãy thiết kế test với mock mới, kiểm soát worker bằng latch/future và xác minh các method liên quan theo hợp đồng; đừng giả định `after(...).never()` tự động bao phủ toàn bộ method của mock.

## 6. Phạm vi của `after`: lịch sử invocation không tự bắt đầu lại

Một điểm dễ hiểu nhầm: `after(300)` **không tạo một bộ đếm mới chỉ cho những invocation xuất hiện sau khi gọi `verify`**. Mockito kiểm tra lịch sử invocation của mock khi verification được thực hiện. Những lời gọi đã xảy ra trước đó cũng có thể được tính.

Ví dụ, nếu mock đã nhận `publish("O-42")` một lần trước khi bắt đầu verification, thì:

```java
verify(publisher, after(300).times(1)).publish("O-42");
```

vẫn có thể pass sau khi đợi 300 ms dù không có lời gọi mới trong chính 300 ms đó. Nó xác minh tổng số invocation khớp trong lịch sử tại thời điểm kiểm tra, không phải “đếm riêng sự kiện mới trong cửa sổ”.

Để một test về khoảng quan sát có ý nghĩa rõ:

- Tạo mock mới cho từng test nếu có thể.
- Khởi động worker sau khi test đã chuẩn bị xong.
- Dùng `CountDownLatch`/`Future` để xác định worker đã ở trạng thái mong đợi.
- Không gọi `reset(mock)` giữa chừng chỉ để làm bộ đếm về 0; `reset` xóa cả stubbing và lịch sử, có thể che tương tác trước đó.
- Nếu thật sự cần bỏ lịch sử trước một giai đoạn đo, hiểu rõ `clearInvocations(mock)` chỉ xóa invocation history và không xóa stubbing; chỉ dùng khi ranh giới đo được mô tả tường minh.

Trong các ví dụ bên dưới, mock được tạo mới trong test và chưa có invocation nào trước cửa sổ quan sát.

## 7. Ví dụ xác định cho `after(...).never()` bằng `CountDownLatch`

Ta muốn chứng minh worker **chưa phát event trước khi được giải phóng**. Thay vì chỉ khởi động worker rồi hy vọng nó chưa chạy, dùng latch để kiểm soát thời điểm:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.after;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

class DelayedEventTest {
    @Test
    void eventIsAbsentUntilWorkerIsReleased() throws Exception {
        EventPublisher publisher = mock(EventPublisher.class);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch workerReady = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);

        try {
            Future<?> task = executor.submit(() -> {
                workerReady.countDown();
                releaseWorker.await();
                publisher.publish("O-42");
                return null;
            });

            assertTrue(workerReady.await(1, TimeUnit.SECONDS));

            // Worker đã sẵn sàng nhưng còn bị chặn; trong 100 ms
            // không được có lời gọi publish nào.
            verify(publisher, after(100).never()).publish(any());

            releaseWorker.countDown();
            task.get(1, TimeUnit.SECONDS);

            verify(publisher).publish("O-42");
        } finally {
            releaseWorker.countDown();
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

Lý do ví dụ này đáng tin cậy hơn một `after(100).never()` đặt ngay sau `executor.execute(...)`:

1. `workerReady` cho biết worker đã bắt đầu và đi đến điểm chờ.
2. `releaseWorker` giữ worker lại, nên không phụ thuộc tốc độ scheduler để hy vọng nó chưa gọi mock.
3. `after(100).never()` quan sát khoảng không có invocation khi worker vẫn bị chặn.
4. Test giải phóng worker, chờ `Future` hoàn tất, rồi xác minh event đã được phát.
5. `finally` luôn giải phóng latch và dừng executor kể cả khi assertion thất bại.

Khoảng 100 ms ở đây là **khoảng quan sát được chọn cho ví dụ**, không phải một bảo đảm real-time. Nếu chỉ cần chứng minh worker bị chặn trước latch, assertion trên latch đã là bằng chứng đồng bộ mạnh; `after` được dùng để minh họa cách kiểm tra lịch sử invocation trong một khoảng thời gian.

## 8. `timeout(...).times(1)` có thể bỏ sót lời gọi trùng

Giả sử một consumer có bug phát cùng event hai lần nhưng lần thứ hai xảy ra sau lần đầu một khoảng ngắn. Với:

```java
verify(publisher, timeout(500).times(1)).publish("O-42");
```

Mockito có thể quan sát lần đầu, thấy `times(1)` đạt và kết thúc verification ngay. Lần thứ hai có thể xảy ra **sau khi verification đã trả về**; test vẫn pass.

Nếu hợp đồng là “đến cuối cửa sổ 500 ms phải có đúng một event”, hãy dùng:

```java
verify(publisher, after(500).times(1)).publish("O-42");
```

Điều này chờ đủ khoảng thời gian rồi kiểm tra chính xác số lượng. Nhưng cũng phải đảm bảo:

- Event dự kiến có đủ thời gian xuất hiện trước khi hết cửa sổ.
- Không có invocation cũ từ setup hoặc test trước.
- Worker không còn có thể phát event sau khi cửa sổ đóng nếu mục tiêu là xác minh toàn bộ lifecycle.

**Không dùng `timeout(...).times(1)` như một công cụ chống duplicate.** Nó phù hợp để xác nhận có ít nhất một lời gọi đúng trong deadline; kiểm tra số lượng cuối khoảng cần `after(...)` hoặc đồng bộ với completion rồi verify thông thường.

## 9. `atLeast`, `atMost` và cách kết hợp với thời gian

Mockito cho phép kết hợp các verification mode:

```java
verify(listener, timeout(500).atLeast(2)).onMessage(any());
verify(listener, after(500).atMost(3)).onMessage(any());
verify(listener, after(500).times(2)).onMessage(any());
```

Ý nghĩa:

- `timeout(500).atLeast(2)`: chờ đến khi thấy ít nhất hai invocation hoặc hết hạn. Khi đã có hai, verification có thể pass ngay; lời gọi thứ ba sau đó không bị kiểm tra bởi lần verify này.
- `after(500).atMost(3)`: đợi hết 500 ms rồi xác nhận tổng số invocation khớp không vượt ba. Nếu có 0, 1, 2 hoặc 3 thì điều kiện `atMost(3)` đạt.
- `after(500).times(2)`: đợi hết 500 ms rồi xác nhận đúng hai invocation.

### Bẫy với điều kiện “tối đa” dùng cùng `timeout`

Không nên viết:

```java
// Không chờ 500 ms để xem có lời gọi vượt giới hạn hay không:
verify(listener, timeout(500).atMost(3)).onMessage(any());
```

Khi chưa có invocation nào, điều kiện “tối đa ba” đã đúng ngay. `timeout` có thể kết thúc trước khi bất kỳ message nào tới, nên không bảo vệ cửa sổ quan sát.

Tương tự, `timeout(500).never()` không phù hợp để xác nhận vắng mặt. Với điều kiện phủ định hoặc giới hạn trên cần đánh giá sau một khoảng thời gian, dùng `after(...)` hoặc đồng bộ với lifecycle hoàn thành rồi verify thông thường.

| Điều kiện | Mode phù hợp hơn | Lý do |
| --- | --- | --- |
| Có ít nhất một event trong deadline | `timeout(...).atLeast(1)` | Muốn dừng sớm khi có event |
| Chờ đủ số event tối thiểu để xử lý tiếp | `timeout(...).times(n)`/`atLeast(n)` | Không cần đợi hết deadline khi đã đạt |
| Không có event trong cửa sổ | `after(...).never()` | Điều kiện zero-call đúng ngay lúc đầu nên không dùng timeout |
| Chính xác N event tại cuối cửa sổ | `after(...).times(n)` | Phát hiện cả thiếu và thừa |
| Không vượt quá N event tại cuối cửa sổ | `after(...).atMost(n)` | Chỉ cần bảo vệ giới hạn trên |

## 10. Thời điểm bắt đầu và kết thúc cửa sổ

Thời gian trong `timeout(...)` hoặc `after(...)` bắt đầu từ lúc verification mode được thực thi, không phải tự động từ lúc ứng dụng khởi tạo hoặc từ lúc một message được đưa vào queue.

Ví dụ:

```java
notifier.notifyPaid("O-42");
// Công việc có thể đã nằm trong queue ở đây.

verify(publisher, timeout(500)).publish("O-42");
```

Deadline bắt đầu khi Mockito thực hiện verification. Nếu muốn đo từ lúc enqueue, cần ghi nhận mốc thời gian đó trong test hoặc điều khiển lifecycle bằng latch/future. Không nên lấy thời gian bắt đầu của test method làm mốc ngầm định.

Với `after(500)`, thời điểm đánh giá cũng bắt đầu từ khi verification được gọi. Những invocation xảy ra trước thời điểm đó vẫn có trong lịch sử mock và có thể được tính. Nếu test cần quan sát một giai đoạn cụ thể sau khi một điều kiện đã đạt, hãy tạo mock riêng cho giai đoạn đó hoặc quản lý mốc invocation một cách tường minh.

## 11. Ưu tiên `Future`/`CompletableFuture` khi có completion signal

Nếu API trả về `Future` hoặc `CompletionStage`, thường không cần `timeout` trong Mockito để chờ lời gọi. Ta có thể chờ task hoàn tất với timeout ở chính thao tác đồng bộ, sau đó verify bình thường.

Ví dụ service có thể trả `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

final class FutureOrderNotifier {
    private final Executor executor;
    private final EventPublisher publisher;

    FutureOrderNotifier(Executor executor, EventPublisher publisher) {
        this.executor = executor;
        this.publisher = publisher;
    }

    CompletableFuture<Void> notifyPaid(String orderId) {
        return CompletableFuture.runAsync(
            () -> publisher.publish(orderId),
            executor
        );
    }
}
```

Test:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class FutureOrderNotifierTest {
    @Test
    void waitsForCompletionThenVerifies() throws Exception {
        EventPublisher publisher = mock(EventPublisher.class);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            FutureOrderNotifier notifier =
                new FutureOrderNotifier(executor, publisher);

            notifier.notifyPaid("O-42").get(1, TimeUnit.SECONDS);

            // Future đã hoàn tất nên không cần polling verification.
            verify(publisher).publish("O-42");
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

`get(1, TimeUnit.SECONDS)` chờ completion tối đa một giây; nếu task ném exception, lỗi được chuyển tới test qua `ExecutionException`. Đây thường là tín hiệu mạnh hơn chỉ quan sát một lời gọi mock, vì nó còn cho biết tác vụ async đã kết thúc.

### Completion của một stage không luôn đồng nghĩa với delivery cuối cùng

Nếu `CompletableFuture` chỉ đại diện việc **đưa thông báo vào queue**, future hoàn tất khi enqueue thành công chứ không phải khi email/SMS đã được giao. Test cần hiểu rõ contract của stage:

- `submitted`/`accepted`: yêu cầu được tiếp nhận.
- `queued`: công việc đã vào hàng đợi.
- `delivered`: có tín hiệu xác nhận giao theo định nghĩa của provider.
- `read/opened`: sự kiện ở mức người dùng, nếu provider hỗ trợ.

Chờ future đúng lifecycle mà API cam kết, không diễn giải quá mức kết quả.

## 12. Dùng `CountDownLatch` để kiểm soát thời điểm, không dùng `sleep`

`Thread.sleep(100)` trong test thường tạo race: worker có thể chạy xong trước khi ngủ, hoặc chưa được scheduler cấp CPU khi test thức dậy. Latch thể hiện một điều kiện đồng bộ cụ thể.

Ví dụ:

```java
CountDownLatch published = new CountDownLatch(1);

executor.execute(() -> {
    publisher.publish("O-42");
    published.countDown();
});

assertTrue(published.await(1, TimeUnit.SECONDS));
verify(publisher).publish("O-42");
```

Đoạn này giả định `publisher`, `executor` đã được tạo và test đã import `assertTrue`. Latch được giảm sau invocation; khi `await` trả về true, test biết worker đã đi qua điểm đồng bộ. Nếu worker có thể ném lỗi trước `countDown`, hãy đặt `countDown` trong `finally` và truyền lỗi qua `Future` hoặc một error channel để test không nhầm “task đã dừng” với “task thành công”.

### `CountDownLatch` và `timeout` giải quyết hai câu hỏi khác nhau

- Latch: **một sự kiện đồng bộ cụ thể đã xảy ra chưa?**
- `timeout`: **Mockito đã quan sát thấy invocation khớp trong deadline chưa?**

Có thể dùng cả hai nếu mỗi thứ bảo vệ một hợp đồng khác nhau. Nhưng nếu latch đã đảm bảo task hoàn tất sau khi publish, verification thường có thể dùng `verify(...)` bình thường; không cần thêm timeout chỉ để lặp lại việc chờ.

## 13. Không dựa vào `timeout` để xác minh thứ tự giữa nhiều thread

Giả sử service phát hai event:

```java
publisher.publish("STARTED");
publisher.publish("COMPLETED");
```

Nếu hai lời gọi xảy ra trên cùng thread theo trình tự đồng bộ, thứ tự có thể được kiểm tra bằng `InOrder`. Nhưng nếu chúng được phát từ các worker khác nhau, lịch chạy có thể thay đổi. Hai câu lệnh:

```java
verify(publisher, timeout(500)).publish("STARTED");
verify(publisher, timeout(500)).publish("COMPLETED");
```

chỉ xác minh từng invocation xuất hiện trước deadline của từng lần verify. Chúng **không tự chứng minh** thứ tự xảy ra thực tế giữa hai event.

Nếu thứ tự là hợp đồng, hãy:

1. Thiết kế SUT để tuần tự hóa các bước cần thứ tự, ví dụ một queue partition hoặc một executor đơn luồng.
2. Chờ completion/latch tại các điểm ranh giới.
3. Sau khi luồng đã hoàn thành, dùng `InOrder` để xác minh thứ tự invocation trên mock.

Không dùng khoảng thời gian ngắn giữa hai `timeout` như một cách suy ra thứ tự. Đó là suy luận dựa trên lịch scheduler, không phải quan hệ happens-before được bảo đảm.

## 14. Thread safety và trạng thái mock

Mockito có thể ghi nhận lời gọi mock từ worker thread trong những tình huống thông thường. Tuy nhiên, test nên tuân theo các nguyên tắc:

- **Stub trước khi khởi chạy worker.** Không vừa thay stubbing vừa để thread khác gọi cùng mock.
- **Đợi worker dừng hoặc đạt điểm đồng bộ trước khi teardown.** Nếu task còn chạy sau khi test kết thúc, nó có thể tác động tới mock hoặc tài nguyên dùng chung của test khác.
- **Không chia sẻ mock giữa test song song** trừ khi có thiết kế đồng bộ rõ ràng. Tạo mock riêng trong từng test thường đơn giản hơn.
- **Không dùng một `ArgumentCaptor` chung để nhiều thread cùng capture** rồi giả định thứ tự ổn định nếu thứ tự đó không được đồng bộ.
- **Không gọi `reset(mock)` trong khi worker còn hoạt động.** Reset xóa stubbing và invocation history, có thể tạo kết quả phụ thuộc timing.
- **Không verify trước khi hoàn tất stubbing** hoặc trong lúc một thread khác đang cấu hình mock.

Mockito verification có thể quan sát invocation được ghi nhận, nhưng không phải công cụ đồng bộ tổng quát cho mọi biến trạng thái của ứng dụng. Nếu worker cập nhật một `ArrayList` dùng chung rồi gọi mock, việc verification pass **không nên được dùng làm bằng chứng thay thế** cho đồng bộ memory visibility của list đó. Dùng `Future`, latch, queue hoặc cấu trúc concurrent thích hợp để thiết lập quan hệ happens-before.

## 15. `timeout` không phải timeout của tác vụ

Đoạn:

```java
verify(publisher, timeout(500)).publish("O-42");
```

không:

- Hủy task nếu worker không gọi mock sau 500 ms.
- Ngắt thread đang chạy.
- Đặt timeout cho HTTP/SMTP/database.
- Bảo đảm queue đã drain.
- Bảo đảm toàn bộ xử lý sau `publish(...)` đã kết thúc.
- Bảo đảm không có invocation muộn hơn sau khi verification pass.

Nếu timeout hết, Mockito báo verification không đạt; **task nền có thể vẫn tiếp tục chạy**. Test phải tự quản lý executor, future, cancellation hoặc shutdown theo lifecycle. Đừng xem một assertion thất bại là cơ chế cleanup cho thread.

Ví dụ xấu:

```java
// Dễ rò rỉ worker nếu verify thất bại và test không dọn executor:
executor.execute(() -> notifier.notifyPaid("O-42"));
verify(publisher, timeout(100)).publish("O-42");
```

Ví dụ tốt hơn:

```java
try {
    executor.execute(() -> notifier.notifyPaid("O-42"));
    verify(publisher, timeout(500)).publish("O-42");
} finally {
    executor.shutdownNow();
    executor.awaitTermination(1, TimeUnit.SECONDS);
}
```

Đoạn tốt hơn vẫn cần chọn chính sách shutdown phù hợp. `shutdownNow()` gửi interrupt tới task; nếu task phải hoàn tất bình thường, có thể gọi `shutdown()` rồi `awaitTermination(...)`, sau đó mới cân nhắc `shutdownNow()` khi hết hạn. Quan trọng là **mọi đường test thành công và thất bại đều có cleanup rõ**.

## 16. Khi nào dùng `timeout`, `after`, latch hay future?

| Công cụ | Dùng khi | Hạn chế |
| --- | --- | --- |
| `verify(mock, timeout(ms))` | API fire-and-forget; cần chờ invocation tới mock trong deadline | Có thể pass sớm; không bảo vệ duplicate muộn |
| `verify(mock, after(ms))` | Cần đánh giá số lượng invocation sau một khoảng quan sát | Chờ đủ thời gian; phụ thuộc wall clock và lịch sử mock |
| `Future.get(timeout, unit)` | Executor trả `Future`; cần biết task đã hoàn thành hoặc thất bại | Chỉ phù hợp khi có handle của task |
| `CompletableFuture`/`CompletionStage` | API bất đồng bộ có completion signal | Phải hiểu stage đại diện accepted, queued hay completed |
| `CountDownLatch` | Cần đồng bộ tại một sự kiện cụ thể hoặc giữ worker ở trạng thái xác định | Cần quản lý count và release để tránh deadlock |
| `CyclicBarrier`/`Phaser` | Nhiều thread cần gặp nhau tại điểm đồng bộ | Phức tạp hơn nếu chỉ có một tín hiệu |
| `Thread.sleep` | Hầu như không nên dùng làm cơ chế chờ trong unit test | Chậm, race, không tạo quan hệ đồng bộ |

### Quy tắc chọn nhanh

1. **Có completion handle?** Chờ `Future`/`CompletionStage` với deadline, rồi verify bình thường.
2. **Chỉ cần biết invocation có tới không?** Dùng `timeout(...)`.
3. **Cần xác nhận không có hoặc không vượt số lần trong một cửa sổ?** Dùng `after(...)`, với mock mới và mốc quan sát rõ.
4. **Cần điều khiển thứ tự/thread?** Dùng latch, barrier hoặc executor kiểm soát được.
5. **Cần test logic thời gian (retry sau 5 giây, scheduler)?** Tiêm `Clock`/scheduler hoặc dùng virtual time nếu framework hỗ trợ, tránh chờ thời gian thực trong mọi unit test.

## 17. Lỗi thường gặp khi dùng timeout và after

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `timeout(500).never()` để khẳng định không có lời gọi | Điều kiện zero-call có thể đúng ngay và verification pass sớm | Dùng `after(500).never()` |
| Dùng `timeout(500).atMost(1)` để kiểm tra không gửi trùng | Điều kiện “tối đa một” đúng khi count đang bằng 0; có thể pass sớm | Dùng `after(...).atMost(1)` hoặc đồng bộ rồi verify |
| Dùng `timeout(...).times(1)` để bảo đảm chỉ một lần trong toàn lifecycle | Có thể pass sau invocation đầu và bỏ lỡ invocation muộn | Dùng `after(...).times(1)` cho cửa sổ xác định hoặc đợi completion rồi verify |
| Nghĩ `after(500)` chỉ đếm lời gọi mới sau khi bắt đầu verify | Invocation cũ cũng có thể được tính | Dùng mock mới, mốc invocation rõ hoặc `clearInvocations` có chủ đích |
| Dùng deadline vài mili giây | Flaky trên CI/máy bận | Deadline đủ rộng, ưu tiên latch/future |
| Dùng `Thread.sleep` thay synchronization | Không biết worker thực sự đã tới đâu | Dùng latch/future/barrier |
| Cho rằng timeout hủy task | Worker vẫn có thể chạy sau khi test fail | Quản lý executor/cancellation riêng |
| Verify nhiều method trên mock trước khi worker dừng | Kết quả thay đổi theo race | Đồng bộ hoặc chờ completion trước verification cuối |
| Dùng `after` để kiểm tra “không tương tác với toàn mock” | Chỉ một method/argument được xác minh | Xác định và kiểm tra đúng từng method thuộc hợp đồng |
| Dùng `InOrder` cùng nhiều timeout để suy ra thứ tự | Deadline của từng verify không tạo happens-before | Đồng bộ luồng rồi verify thứ tự |
| Bỏ cleanup executor khi assertion thất bại | Thread sống sót và làm nhiễm test sau | `try/finally`, shutdown và await termination |
| Coi invocation đã xảy ra là task đã hoàn tất | Phần xử lý sau invocation có thể còn chạy | Chờ completion signal riêng |

## 18. Ví dụ so sánh cùng một kịch bản

Giả sử mock `EventPublisher` mới, chưa nhận lời gọi nào; một worker sẽ phát đúng một event trong 200 ms. Các verification sau không tương đương:

```java
// A. Chờ đến khi có một event; có thể pass ngay khi event đầu tiên tới.
verify(publisher, timeout(200).times(1)).publish("O-42");

// B. Chờ đủ 200 ms; tại cuối khoảng phải có đúng một event.
verify(publisher, after(200).times(1)).publish("O-42");

// C. Chờ đủ 200 ms; không được có event nào trong lịch sử mock.
verify(publisher, after(200).never()).publish(any());

// D. Không phù hợp để kiểm tra một khoảng không có event:
verify(publisher, timeout(200).never()).publish(any());
```

Không chạy cả bốn verification nối tiếp trên **cùng một mock** như một test thực tế: chúng là các ví dụ thay thế để so sánh semantics. Sau A, B hoặc C, lịch sử invocation vẫn tồn tại và ảnh hưởng tới verification tiếp theo.

| Ví dụ | Có chờ đủ 200 ms? | Có thể pass trước khi có event? | Phát hiện event thứ hai tới muộn trong khoảng? |
| --- | --- | --- | --- |
| A `timeout(200).times(1)` | Không nhất thiết | Không, vì đang đòi đúng một | Không chắc; có thể đã dừng sau event đầu |
| B `after(200).times(1)` | Có | Không nếu không có event | Có, nếu event thứ hai được ghi nhận trước lúc kiểm tra cuối |
| C `after(200).never()` | Có | Có nếu không có event trong khoảng | Không áp dụng; event nào khớp đều làm fail |
| D `timeout(200).never()` | Không nhất thiết | Có ngay khi chưa có event | Không; có thể pass trước khi event tới |

## 19. Câu hỏi tự kiểm tra

**Câu 1.** `timeout(500)` và `after(500)` khác nhau ở điểm nào quan trọng nhất?

**Trả lời:** `timeout` dừng ngay khi điều kiện verification đạt, còn `after` chờ hết 500 ms rồi mới kiểm tra. Một cái chờ đến khi đạt; một cái chờ đến lúc đánh giá.

**Câu 2.** Vì sao `timeout(500).never()` không phù hợp để chứng minh trong 500 ms không có lời gọi?

**Trả lời:** Khi chưa có invocation, `never()` đã đạt ngay. `timeout` có thể pass trước khi event xuất hiện. Dùng `after(500).never()` để đánh giá sau toàn bộ khoảng chờ.

**Câu 3.** Khi nào `timeout(500).times(1)` có thể bỏ sót duplicate?

**Trả lời:** Khi invocation đầu tiên tới, verification pass và trả về ngay; invocation thứ hai xảy ra sau đó không còn được lần verify này quan sát. Dùng `after(...).times(1)` cho cửa sổ xác định hoặc chờ task hoàn tất rồi verify.

**Câu 4.** `after(500).times(1)` có chỉ đếm lời gọi xuất hiện sau khi bắt đầu verification không?

**Trả lời:** Không. Mockito kiểm tra lịch sử invocation của mock; lời gọi đã xảy ra trước khi bắt đầu verify vẫn có thể được tính.

**Câu 5.** Nếu service trả `CompletableFuture`, có nhất thiết dùng `verify(timeout(...))` không?

**Trả lời:** Thường không. Chờ future hoàn tất bằng `get(timeout, unit)` hoặc `join()` theo contract, rồi dùng `verify(...)` bình thường. Chỉ dùng timeout verification nếu điều cần kiểm tra là invocation đến trước deadline và completion handle không đủ để diễn đạt điều đó.

**Câu 6.** Mockito `timeout(500)` có hủy worker nếu không thấy invocation không?

**Trả lời:** Không. Nó chỉ làm verification thất bại sau thời gian chờ. Executor, task cancellation và cleanup vẫn là trách nhiệm của test/ứng dụng.

**Câu 7.** `after(300).never()` có chứng minh không method nào trên mock được gọi không?

**Trả lời:** Không. Nó xác minh một method với matcher cụ thể. Các method khác không nằm trong assertion đó; `verifyNoInteractions` không nhận timed verification mode.

**Câu 8.** Vì sao không nên dùng `Thread.sleep(100)` rồi verify?

**Trả lời:** Sleep không cho biết worker đã hoàn thành hay đang bị scheduler trì hoãn; nó tạo test chậm và flaky. Dùng `Future`, latch hoặc cơ chế đồng bộ rõ ràng.

**Ghi nhớ:** `timeout(ms)` chờ **tối đa** cho tới khi verification pass và có thể dừng sớm; `after(ms)` chờ **đủ khoảng thời gian** rồi mới đánh giá lịch sử invocation. Vì vậy, dùng `timeout` để chờ event xuất hiện, dùng `after` khi cần kiểm tra số lượng hoặc sự vắng mặt ở cuối cửa sổ. Cả hai đều dựa trên thời gian thực và không hủy task, không đồng bộ toàn bộ ứng dụng, không thay thế `Future`/`CompletableFuture`/`CountDownLatch`. Chọn công cụ theo hợp đồng cần kiểm tra, quản lý executor đúng vòng đời và chỉ verify tương tác cần thiết để test async Java đáng tin cậy khi chạy song song và khi refactor.
