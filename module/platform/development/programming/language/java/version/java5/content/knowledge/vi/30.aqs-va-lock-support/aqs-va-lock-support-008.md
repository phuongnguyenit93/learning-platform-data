# Giấy phép không tích lũy và khả năng unpark trước park

## 1. LockSupport có một permit gắn với từng thread

`LockSupport` cung cấp hai thao tác nền tảng để tạm dừng và đánh thức thread: `park()` và `unpark(thread)`. Điểm quan trọng nhất là mỗi thread có một **permit nhị phân** do LockSupport quản lý:

- Nếu permit chưa có, `park()` có thể chặn thread cho tới khi có tín hiệu đánh thức, thread bị interrupt hoặc thao tác park tự thức dậy.
- `unpark(thread)` cấp permit cho thread đích. Nếu thread đang park, nó có thể tiếp tục; nếu thread chưa park, permit vẫn được giữ cho lần park tiếp theo.
- Permit chỉ có hai trạng thái: có hoặc không. Nhiều lần `unpark()` trước khi permit được tiêu thụ không cộng dồn thành nhiều permit.

Đây là ý nghĩa của **khả năng unpark trước park**: tín hiệu có thể đến trước khi thread bắt đầu park mà không bị mất. Lần `park()` tiếp theo của thread sẽ tiêu thụ permit đang có và không phải chờ vì tín hiệu đó.

Tuy nhiên, LockSupport không phải semaphore đếm. Nếu gọi `unpark(thread)` nhiều lần liên tiếp trước khi thread park, các lần gọi không tạo ra một hàng đợi tín hiệu. Một lần park tiếp theo chỉ tiêu thụ một permit.

`LockSupport` là API chuẩn được sử dụng làm primitive điều phối ở mức thấp trong các synchronizer của JDK, bao gồm những abstraction dựa trên `AbstractQueuedSynchronizer (AQS)`. Ứng dụng thông thường nên ưu tiên `Lock`, `Condition`, `Semaphore`, `CountDownLatch` hoặc `BlockingQueue`; dùng LockSupport trực tiếp khi đang xây dựng một synchronizer hoặc giao thức điều phối chuyên biệt.

Sau bài học, bạn có thể:

1. Giải thích permit một bit gắn với thread.
2. Phân biệt unpark trước park với permit đếm tích lũy.
3. Hiểu vì sao nhiều lần unpark không tạo nhiều lần thức dậy.
4. Viết vòng lặp park dựa trên điều kiện và xử lý spurious return.
5. Hiểu interruption, timeout và memory consistency.
6. Tránh lost wakeup bằng cách công bố trạng thái trước unpark.
7. Phân biệt LockSupport với Semaphore, Condition và AQS.

## 2. Permit không tích lũy

Giả sử thread T chưa park. Một thread khác gọi:

```java
LockSupport.unpark(t);
LockSupport.unpark(t);
LockSupport.unpark(t);
```

LockSupport không lưu ba permit. Trạng thái permit của T chỉ chuyển sang available một lần. Khi T gọi `park()` tiếp theo, thao tác đó tiêu thụ permit và có thể trả về ngay.

Minh họa:

```text
Ban đầu:                 permit = 0
unpark(T):               permit = 1
unpark(T) lần nữa:       permit vẫn = 1
unpark(T) lần thứ ba:    permit vẫn = 1
T gọi park():            tiêu thụ permit, permit = 0
T gọi park() lần nữa:    có thể chặn
```

Đây là lý do không thể dùng chuỗi unpark như một bộ đếm sự kiện. Nếu producer cần báo ba sự kiện và consumer phải xử lý đủ cả ba, hãy dùng queue hoặc counter atomic. Permit của LockSupport chỉ giúp thread không bỏ lỡ một lần đánh thức đang chờ được tiêu thụ.

### 2.1. Một permit thuộc về thread, không thuộc về đối tượng blocker

`park(blocker)` nhận một object để chẩn đoán thread đang chờ. Object blocker không sở hữu permit và không tạo một permit riêng.

Nếu cùng thread park với blocker A rồi sau đó park với blocker B, permit đang có vẫn là permit của thread đó. Không có bộ đếm permit riêng cho từng blocker.

### 2.2. unpark không có thread đích

Gọi `LockSupport.unpark(null)` không có tác dụng. Caller phải có tham chiếu tới đúng thread cần đánh thức và phải công bố/chia sẻ tham chiếu đó an toàn.

Không dựa vào một tham chiếu thread chưa được publish hoặc thread chưa bắt đầu; tài liệu API lưu ý không có bảo đảm unpark có hiệu lực nếu thread đích chưa started.

## 3. unpark trước park không làm mất tín hiệu

Một giao thức thường có dạng:

```text
Thread A (waiter)                 Thread B (signaller)

kiểm tra điều kiện
chuẩn bị park
                                  cập nhật điều kiện
                                  unpark(A)
park()
trở về nhờ permit đã được cấp
kiểm tra lại điều kiện
```

Nếu B gọi unpark sau khi A kiểm tra điều kiện nhưng trước khi A thực sự park, permit được giữ lại. Khi A gọi park, nó tiêu thụ permit và không ngủ vô hạn vì tín hiệu đã đến trước.

Điều này loại bỏ một dạng lost wakeup thường gặp ở primitive chỉ gửi tín hiệu mà không lưu trạng thái đánh thức. Nhưng ứng dụng vẫn phải quản lý **điều kiện nghiệp vụ** riêng. Permit không nói điều kiện nào đã thay đổi, không lưu payload và không thay thế biến trạng thái volatile/atomic.

### 3.1. Luôn kiểm tra điều kiện trước và sau park

`park()` có thể trả về vì nhiều lý do. Do đó, không được hiểu việc park trả về là điều kiện nghiệp vụ đã đúng. Hãy đọc trạng thái trong vòng lặp:

```java
while (!condition) {
    LockSupport.park(blocker);
}
```

Vòng lặp đảm bảo thread chỉ tiếp tục khi điều kiện thực sự đúng. Nếu park trả về giả, do interrupt hoặc do một lần unpark không liên quan, thread sẽ kiểm tra lại điều kiện.

## 4. Ví dụ một tín hiệu một lần

Ví dụ dưới đây minh họa một waiter và một signaler. Trạng thái signalled được công bố bằng volatile; tham chiếu waiter cũng là volatile để signaler nhìn thấy thread đã đăng ký.

```java
import java.util.concurrent.locks.LockSupport;

final class OneShotSignal {
    private volatile boolean signalled;
    private volatile Thread waiter;

    void await() throws InterruptedException {
        waiter = Thread.currentThread();

        while (!signalled) {
            if (Thread.interrupted()) {
                throw new InterruptedException();
            }

            LockSupport.park(this);
        }

        if (Thread.interrupted()) {
            throw new InterruptedException();
        }
    }

    void signal() {
        signalled = true;

        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

Cách hoạt động:

1. Waiter ghi thread hiện tại vào waiter.
2. Waiter kiểm tra signalled.
3. Nếu chưa được signal, waiter park.
4. Signaler ghi signalled = true.
5. Signaler đọc waiter và gọi unpark nếu đã có thread đăng ký.
6. Waiter thức dậy hoặc không park nếu tín hiệu đã đến trước, rồi kiểm tra lại điều kiện.

Ví dụ này chỉ dành cho một waiter và một lần signal. Nó không phải implementation thay thế cho `CountDownLatch` hoặc `Condition`.

### 4.1. Vì sao trạng thái phải được công bố trước unpark?

Thứ tự trong signal là:

```java
signalled = true;
LockSupport.unpark(waiter);
```

Trạng thái được ghi trước khi phát tín hiệu. Ngoài ra, volatile write/read trên signalled tạo quan hệ visibility cho waiter khi kiểm tra điều kiện. Memory consistency effect của unpark/park còn cung cấp cạnh happens-before tương ứng khi park trả về thành công sau unpark.

Không nên đảo thứ tự thành unpark trước rồi mới cập nhật trạng thái. Waiter có thể thức dậy, đọc điều kiện vẫn false, quay lại park; nếu sau đó không có lần unpark mới, nó có thể chờ dù trạng thái đã đổi.

### 4.2. Permit còn lại có thể làm một lần park sau trả về sớm

Có một race hợp lệ trong ví dụ: signaler có thể ghi signalled = true và unpark sau khi waiter đăng ký thread nhưng trước khi waiter kiểm tra điều kiện. Waiter thấy điều kiện true và thoát mà chưa gọi park; permit vẫn còn trên thread đó.

Permit này có thể làm một lần park tiếp theo của cùng thread trả về ngay. Vì park vốn có thể trả về giả, mọi giao thức dùng LockSupport đều phải kiểm tra lại điều kiện sau mỗi lần park. Không xem một lần park trả về là bằng chứng của một tín hiệu riêng biệt.

Trong synchronizer thực tế, cần thiết kế trạng thái hàng đợi, quyền sở hữu node và quy tắc tiêu thụ tín hiệu cẩn thận. Không ghép nhiều giao thức park/unpark độc lập trên cùng thread nếu chúng không phối hợp trạng thái.

## 5. Spurious return: park có thể trả về mà không có unpark tương ứng

`park()` không phải lời gọi chờ có điều kiện tuyệt đối. Nó có thể trả về do:

- Thread đã có permit từ một lần unpark trước.
- Một thread khác gọi unpark cho thread này.
- Thread bị interrupt.
- Park tự thức dậy giả (spurious return).

Vì vậy, mẫu đúng là:

```java
while (!ready) {
    LockSupport.park(this);
}
```

Mẫu sai:

```java
LockSupport.park(this);
processReadyData(); // Sai nếu chưa kiểm tra điều kiện.
```

Nếu park trả về giả, code sai vẫn chạy tiếp dù dữ liệu chưa sẵn sàng.

### 5.1. Unpark không phải thông điệp mang nội dung

Unpark chỉ làm permit của thread đích trở thành available. Nó không mang theo mã sự kiện, số lượng công việc hoặc lý do đánh thức.

Nếu nhiều loại điều kiện có thể đánh thức cùng một thread, thread phải đọc trạng thái riêng để biết công việc nào cần thực hiện.

### 5.2. Không suy ra số lần unpark từ số lần park trả về

Một park có thể trả về do permit, interrupt hoặc spurious return. Một lần unpark cũng có thể được gửi trước khi park và permit được tiêu thụ ở lần park sau. Không có quan hệ một-một để đếm sự kiện bằng số lần park trả về.

## 6. Interruption và trạng thái interrupt

`park()` trả về khi thread bị interrupt, nhưng **không ném `InterruptedException` và không xóa interrupt status**.

Ví dụ:

```java
LockSupport.park(this);

if (Thread.currentThread().isInterrupted()) {
    // Chọn chính sách cancellation.
}
```

Dùng `Thread.currentThread().isInterrupted()` để kiểm tra mà không xóa trạng thái. `Thread.interrupted()` là phương thức static kiểm tra và xóa interrupt status của thread hiện tại; chỉ dùng khi chủ động tiêu thụ tín hiệu interrupt, thường để ném `InterruptedException` hoặc chuyển trạng thái cancellation.

Nếu vòng lặp không xử lý interrupt:

```java
while (!ready) {
    LockSupport.park(this);
}
```

và thread bị interrupt trong khi ready vẫn false, park có thể trả về ngay ở các vòng tiếp theo vì interrupt status vẫn được đặt. Thread có thể quay vòng dùng CPU. Hãy quyết định rõ một trong các chính sách:

- Ném/lan truyền `InterruptedException`.
- Kết thúc tác vụ và giữ interrupt status.
- Chuyển sang trạng thái cancellation được quản lý rõ ràng.

### 6.1. Ví dụ chờ có xử lý interrupt

```java
void awaitReady() throws InterruptedException {
    while (!ready) {
        if (Thread.interrupted()) {
            throw new InterruptedException();
        }
        LockSupport.park(this);
    }

    if (Thread.interrupted()) {
        throw new InterruptedException();
    }
}
```

Method này tiêu thụ interrupt status khi phát hiện và chuyển nó thành `InterruptedException`. Nếu API bên ngoài không thể truyền exception, hãy khôi phục status trước khi trả hoặc kết thúc tác vụ theo contract của ứng dụng.

## 7. parkNanos và parkUntil

LockSupport cung cấp các dạng park có giới hạn thời gian:

| Phương thức | Ý nghĩa |
| --- | --- |
| `park()` | Chờ không có timeout tường minh |
| `park(blocker)` | Như park, có blocker để chẩn đoán |
| `parkNanos(nanos)` | Chờ tối đa số nanosecond được chỉ định |
| `parkNanos(blocker, nanos)` | parkNanos có blocker |
| `parkUntil(deadline)` | Chờ tới mốc thời gian tuyệt đối tính bằng millisecond |
| `parkUntil(blocker, deadline)` | parkUntil có blocker |

Các phương thức timed vẫn có thể trả về sớm vì unpark, interrupt hoặc spurious return. Caller phải kiểm tra điều kiện và thời gian còn lại.

### 7.1. Tính deadline bằng nanoTime

Với timeout tương đối, dùng `System.nanoTime()` để đo thời gian trôi qua:

```java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(500);

while (!ready) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        break;
    }

    LockSupport.parkNanos(this, remaining);

    if (Thread.interrupted()) {
        throw new InterruptedException();
    }
}
```

Không gọi parkNanos với một timeout cố định mới ở mỗi vòng lặp. Nếu park trả về giả nhiều lần, việc reset timeout có thể làm tổng thời gian chờ dài hơn deadline dự kiến.

`parkUntil` dùng mốc thời gian tuyệt đối theo đồng hồ wall-clock. Với timeout elapsed-time trong ứng dụng, deadline dựa trên `nanoTime()` thường phù hợp hơn.

## 8. Blocker giúp chẩn đoán, không thay đổi semantics

Overload `park(Object blocker)` cho phép gắn một object mô tả lý do thread đang park. Có thể truy vấn bằng `LockSupport.getBlocker(thread)`:

```java
Object blocker = new Object();

LockSupport.park(blocker);

// Từ thread giám sát:
Object currentBlocker = LockSupport.getBlocker(workerThread);
```

Blocker giúp thread dump và công cụ giám sát cung cấp thêm ngữ cảnh về lý do chờ. Nó không:

- Cấp permit.
- Là khóa hoặc monitor.
- Được tự động acquire/release.
- Tạo một vùng critical section.
- Bảo vệ dữ liệu mutable.

Chọn blocker có tên lớp hoặc trạng thái dễ hiểu, không chứa dữ liệu nhạy cảm. Không dùng blocker để làm điều kiện đồng bộ; điều kiện phải nằm trong state được công bố bằng volatile, atomic hoặc một giao thức đồng bộ khác.

## 9. park không nhả monitor hoặc lock đang sở hữu

Điểm này rất quan trọng khi so sánh LockSupport với `Object.wait()` hoặc `Condition.await()`:

- `Object.wait()` nhả monitor tương ứng trong lúc chờ rồi reacquire trước khi tiếp tục.
- `Condition.await()` nhả lock liên kết với Condition và reacquire trước khi trả về.
- `LockSupport.park()` không tự nhả monitor hay explicit lock mà thread đang giữ.

Ví dụ nguy hiểm:

```java
synchronized (stateLock) {
    while (!ready) {
        LockSupport.park(this);
    }
}
```

Nếu thread cần đặt ready = true cũng phải lấy stateLock, nó không thể vào vùng synchronized vì waiter vẫn giữ monitor trong lúc park. Hệ thống có thể deadlock.

Nếu cần chờ điều kiện gắn với lock, dùng `Condition.await()` hoặc `Object.wait()` theo đúng monitor protocol. Chỉ park trực tiếp khi giao thức đã quản lý việc nhả tài nguyên và quyền sở hữu rõ ràng.

## 10. LockSupport và Semaphore khác nhau

| Thuộc tính | LockSupport | Semaphore |
| --- | --- | --- |
| Trạng thái permit | Một permit nhị phân cho mỗi thread | Bộ đếm permit của semaphore |
| Tích lũy nhiều lần cấp | Không; nhiều unpark coalesce | Có; release tăng số permit |
| Đích của tín hiệu | Một thread cụ thể | Thread bất kỳ đang chờ acquire |
| Chờ | park/parkNanos/parkUntil | acquire/tryAcquire |
| Trả permit | unpark(thread) cấp cho thread đích | release() tăng permit semaphore |
| Ownership | Permit thuộc thread đích, không phải lock ownership | Không gắn permit với thread acquire |
| Mục tiêu | Primitive park/unpark mức thấp | Giới hạn số quyền truy cập/tài nguyên |

Nếu cần đếm 5 sự kiện, dùng semaphore đếm hoặc queue. Nếu cần đánh thức một thread đang chờ trên một state machine và state được quản lý riêng, LockSupport có thể là primitive phù hợp.

## 11. LockSupport, Condition và AQS

`Condition` biểu diễn một điều kiện gắn với `Lock`; nó quản lý quan hệ chờ/đánh thức theo contract của lock. LockSupport chỉ cung cấp primitive park/unpark và không tự quản lý queue waiter hay predicate nghiệp vụ.

`AbstractQueuedSynchronizer (AQS)` là framework nền tảng trong JDK để xây dựng synchronizer dựa trên trạng thái và hàng đợi thread. Ở mức khái niệm, một synchronizer:

1. Kiểm tra trạng thái cho phép acquire hay không.
2. Nếu không được, đưa waiter vào cấu trúc hàng đợi.
3. Recheck điều kiện để tránh race khi đăng ký chờ.
4. Park thread khi chưa thể tiến triển.
5. Khi trạng thái thay đổi, unpark waiter phù hợp.
6. Thread được đánh thức phải thử acquire và kiểm tra lại điều kiện.

AQS phối hợp trạng thái đồng bộ và hàng đợi; LockSupport không thay thế những phần đó. Ứng dụng thông thường nên dùng các synchronizer công khai của JDK thay vì tự xây AQS hoặc gọi các API nội bộ.

### 11.1. Không phụ thuộc chi tiết triển khai nội bộ

Các lớp như `ReentrantLock`, `Semaphore` và `CountDownLatch` có thể dùng AQS trong triển khai JDK. Đây là chi tiết triển khai, không phải lý do để ứng dụng truy cập field nội bộ, reflection vào AQS hoặc API không công khai.

Nếu cần một synchronizer tùy chỉnh, hãy dùng `AbstractQueuedSynchronizer` theo API được hỗ trợ và kiểm chứng contract acquire/release. Nếu không, chọn abstraction cấp cao đã có sẵn.

## 12. Memory consistency của unpark/park

LockSupport có memory consistency effect: các hành động trước khi gọi `unpark(thread)` xảy ra-before các hành động sau một lần `park()` tương ứng trả về thành công ở thread đích.

Điều này hỗ trợ công bố dữ liệu giữa signaler và waiter. Tuy nhiên, code vẫn nên dùng state volatile/atomic để mô tả điều kiện cần chờ, vì park có thể trả về giả hoặc do interrupt.

Ví dụ:

```java
final class Signal {
    private volatile boolean ready;
    private volatile Thread waiter;

    void await() {
        waiter = Thread.currentThread();

        while (!ready) {
            LockSupport.park(this);
        }
    }

    void signal() {
        ready = true;
        Thread t = waiter;
        if (t != null) {
            LockSupport.unpark(t);
        }
    }
}
```

Volatile state giúp waiter kiểm tra điều kiện nhìn thấy cập nhật. Unpark/park cung cấp cơ chế đánh thức và memory ordering tương ứng. Hai phần có vai trò bổ sung: state nói **điều gì đã xảy ra**, permit giúp **thread chờ có cơ hội kiểm tra lại**.

### 12.1. Một lần unpark không thay thế publication của payload sau đó

Nếu signaler gọi unpark trước rồi mới sửa object payload, waiter có thể thức dậy và đọc trạng thái cũ. Hãy hoàn tất các ghi cần công bố trước unpark và dùng state volatile/atomic hoặc một cơ chế đồng bộ rõ ràng.

Mọi cập nhật xảy ra sau unpark cần một quan hệ đồng bộ khác nếu waiter phải nhìn thấy chúng.

## 13. Nhiều waiter cần một giao thức hàng đợi

Permit của LockSupport thuộc từng thread. Nếu có nhiều waiter, signaler phải biết thread nào cần unpark. Gọi unpark một thread không đánh thức toàn bộ các thread khác.

Không dùng một field `volatile Thread waiter` cho nhiều waiter vì thread đăng ký sau có thể ghi đè tham chiếu thread trước. Với nhiều waiter, cần một queue đăng ký có quản lý trạng thái và loại bỏ waiter đã hoàn tất/cancelled.

Nếu bài toán chỉ là đánh thức nhiều thread khi một latch mở, hãy dùng `CountDownLatch`. Nếu cần chờ phần tử, dùng `BlockingQueue`. Nếu cần chờ predicate dưới lock, dùng `Condition`. Các abstraction đó đã quản lý nhiều waiter và lifecycle phức tạp hơn.

### 13.1. Unpark một thread không bảo đảm thread đó được chạy ngay

Unpark làm permit có sẵn và có thể khiến thread park trở về. Scheduler vẫn quyết định khi nào thread được cấp CPU. Không suy ra latency thực tế hoặc fairness từ việc gọi unpark.

## 14. Thread lifecycle và thứ tự khởi chạy

Không có bảo đảm hữu ích nếu signaler gọi unpark cho thread chưa started. Thiết kế cần công bố thread đích sau khi thread đã được khởi chạy hoặc dùng một cơ chế đồng bộ khác để xác nhận waiter đã sẵn sàng.

Ví dụ một thread đã start và tự đăng ký tham chiếu:

```java
AtomicReference<Thread> waiter = new AtomicReference<>();

Thread worker = new Thread(() -> {
    waiter.set(Thread.currentThread());
    LockSupport.park();
});

worker.start();

// Coordinator chờ waiter được công bố bằng cơ chế phù hợp.
Thread target;
while ((target = waiter.get()) == null) {
    Thread.onSpinWait();
}

LockSupport.unpark(target);
```

Ví dụ trên minh họa publication của thread reference bằng AtomicReference. Vòng spin chỉ để rút gọn demo; trong ứng dụng thật, dùng latch hoặc handshake phù hợp thay vì busy spin.

Nếu signaler chạy trước khi worker ghi waiter, không nên gọi unpark trên một tham chiếu chưa có. Cơ chế handshake cần phân biệt rõ worker chưa start, đã start nhưng chưa đăng ký, đang park và đã hoàn tất.

## 15. Các lỗi thường gặp

| Lỗi/ngộ nhận | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| Nhiều unpark tích lũy thành nhiều permit | Dùng LockSupport như event counter sẽ mất số lượng sự kiện | Permit chỉ một bit cho mỗi thread |
| unpark trước park bị mất | Có thể tạo lost-wakeup giả định sai | Permit được giữ cho lần park tiếp theo nếu thread đích đã started |
| park trả về nghĩa là điều kiện đúng | Spurious return hoặc interrupt làm code chạy sớm | Luôn kiểm tra predicate trong vòng lặp |
| park ném InterruptedException | Code xử lý interrupt sai | park trả về và giữ interrupt status |
| Park tự nhả synchronized monitor | Thread khác không thể lấy monitor để đổi điều kiện | park không nhả monitor hay Lock |
| Blocker là lock | Dùng nhầm blocker làm đồng bộ | Blocker chỉ phục vụ chẩn đoán |
| unpark mang theo payload | Không có dữ liệu sự kiện để consumer đọc | Publish state riêng bằng volatile/atomic |
| Một unpark đánh thức mọi waiter | Các thread khác vẫn có thể tiếp tục park | Quản lý queue hoặc dùng abstraction nhiều waiter |
| Gọi unpark trước khi thread start luôn an toàn | Không có bảo đảm cần thiết | Handshake sau start và publish thread reference |
| Không xử lý interrupt trong vòng park | Thread có thể quay vòng CPU vì park trả về ngay | Xác định cancellation policy |
| Dùng parkNanos timeout cố định trong loop | Spurious return có thể kéo dài tổng thời gian | Tính remaining từ deadline nanoTime |
| Dùng LockSupport thay Condition/BlockingQueue mọi nơi | Tự phải xây queue, predicate, cancellation và lifecycle | Ưu tiên synchronizer cấp cao |

## 16. Bài tập tự đánh giá

### Bài 1. unpark trước park

Thread A chưa park. Thread B gọi `unpark(A)`. Sau đó A gọi `park()`. A có nhất thiết chặn không?

**Đáp án:** Không. Nếu A đã started và permit chưa bị tiêu thụ, park tiếp theo dùng permit và có thể trả về ngay.

### Bài 2. Nhiều lần unpark

B gọi unpark(A) ba lần trước khi A gọi park. A có ba lần park tiếp theo được bảo đảm trả về ngay không?

**Đáp án:** Không. Các lần unpark không tích lũy; permit chỉ có một bit. Một lần park tiêu thụ permit đó.

### Bài 3. Spurious return

A gọi park và trả về dù không có unpark rõ ràng. Có thể coi điều kiện nghiệp vụ đã đúng không?

**Đáp án:** Không. Park có thể trả về giả hoặc do interrupt. A phải kiểm tra lại predicate trong vòng lặp.

### Bài 4. Interrupt status

Thread bị interrupt trong lúc park. park có xóa interrupt status không?

**Đáp án:** Không. park trả về và giữ trạng thái interrupt. Dùng isInterrupted để kiểm tra mà không xóa hoặc Thread.interrupted khi chủ động tiêu thụ cờ.

### Bài 5. Permit thuộc blocker?

Thread park với blocker A, sau đó signaler unpark thread đó. Permit có được lưu riêng cho blocker A không?

**Đáp án:** Không. Permit thuộc thread, blocker chỉ là thông tin chẩn đoán.

### Bài 6. Park khi giữ monitor

Thread giữ monitor stateLock rồi park. Thread khác cần cùng monitor để đặt ready=true và unpark. Điều gì có thể xảy ra?

**Đáp án:** Thread đang park vẫn giữ monitor, thread khác không vào được để đổi điều kiện; hệ thống có thể deadlock. park không tự nhả monitor.

### Bài 7. Nhiều waiter

Có năm thread đang chờ cùng một điều kiện. Signaler gọi unpark cho một thread. Có phải cả năm đều thức dậy không?

**Đáp án:** Không. unpark nhắm tới một thread. Dùng queue và unpark phù hợp hoặc abstraction như CountDownLatch nếu cần đánh thức nhiều waiter.

### Bài 8. Timeout

Một thread gọi parkNanos(100 ms) nhưng park trả về sau 10 ms do spurious return. Nó có nên coi timeout đã hết không?

**Đáp án:** Không. Tính remaining từ deadline nanoTime và tiếp tục vòng lặp nếu điều kiện chưa đúng và còn thời gian.

## 17. Checklist khi dùng LockSupport

1. Permit được cấp cho thread nào và thread đó đã started chưa?
2. Trạng thái nghiệp vụ có được lưu riêng bằng volatile/atomic hoặc cơ chế đồng bộ khác không?
3. Signaler có cập nhật state trước khi unpark không?
4. Waiter có kiểm tra predicate trước và sau mỗi park không?
5. Code có xử lý spurious return không?
6. Interrupt có chính sách kết thúc/chuyển tiếp rõ ràng không?
7. Timed park có dùng deadline và remaining time không?
8. Thread có đang giữ monitor hoặc explicit lock không cần thiết trong lúc park không?
9. Permit còn lại do race có thể tác động tới lần park tiếp theo không?
10. Có nhiều waiter không? Nếu có, queue và lifecycle waiter được quản lý ở đâu?
11. Có đang dùng LockSupport như event counter hoặc rate limiter sai mục đích không?
12. Có thể dùng Lock, Condition, Semaphore, CountDownLatch hoặc BlockingQueue đơn giản hơn không?
13. Blocker có hỗ trợ chẩn đoán mà không chứa dữ liệu nhạy cảm không?
14. Có kiểm thử unpark-before-park, repeated unpark, interrupt, timeout và spurious return không?

## 18. Tài liệu tham khảo

- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): permit theo thread, park/unpark, blocker và memory consistency.
- [Java SE 25 API — AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): framework xây synchronizer và hàng đợi chờ.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): chờ predicate gắn với Lock.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): permit đếm tích lũy.
- [Java SE 25 API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): chờ một sự kiện hoàn tất và đánh thức nhiều waiter.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): công bố tham chiếu thread/state an toàn.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status và trạng thái thread.

**Ghi nhớ:** LockSupport lưu tối đa một permit cho mỗi thread. Vì vậy, unpark có thể đến trước park mà không mất tín hiệu, nhưng nhiều lần unpark không tích lũy thành bộ đếm. park có thể trả về giả hoặc do interrupt; luôn kiểm tra predicate trong vòng lặp. Công bố trạng thái trước unpark, không park khi đang giữ lock mà thread khác cần để đổi điều kiện, và ưu tiên synchronizer cấp cao nếu ứng dụng không cần tự quản lý giao thức waiter.
