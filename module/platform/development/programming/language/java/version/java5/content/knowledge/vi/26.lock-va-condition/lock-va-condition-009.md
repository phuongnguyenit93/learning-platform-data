# Nhả khóa khi await và giành lại khóa trước khi tiếp tục

## 1. Condition giải quyết vấn đề gì?

Khi nhiều luồng phối hợp trên cùng một trạng thái, một luồng đôi khi phải chờ đến khi điều kiện nghiệp vụ trở thành đúng. Ví dụ:

- Consumer chờ đến khi buffer có phần tử để lấy.
- Producer chờ đến khi buffer còn chỗ để thêm.
- Worker chờ một job chuyển sang trạng thái sẵn sàng.
- Một luồng chờ tài nguyên được giải phóng trước khi tiếp tục.

Nếu luồng giữ khóa trong lúc chờ, các luồng khác không thể vào vùng mã cần thiết để thay đổi trạng thái. Điều đó có thể tạo deadlock: luồng chờ điều kiện nhưng chính nó đang giữ khóa khiến luồng có thể làm điều kiện đúng không thể tiến hành.

Java cung cấp interface **Condition** trong package java.util.concurrent.locks từ Java 5. Một Condition gắn với một Lock và cho phép luồng:

1. Giữ Lock để kiểm tra một điều kiện.
2. Gọi await để nhả Lock và chờ.
3. Được đánh thức bởi signal, signalAll, interrupt hoặc timeout.
4. **Giành lại chính Lock đó trước khi await trả về hoặc ném InterruptedException.**
5. Kiểm tra lại điều kiện trong khi đang giữ Lock rồi mới tiếp tục.

Điểm cốt lõi của bài học là hợp đồng nhả và giành lại khóa. await không phải thao tác sleep thông thường; nó phối hợp việc chờ với quyền sở hữu Lock.

## 2. Condition được tạo từ Lock

Một Condition được tạo bằng phương thức newCondition() trên Lock:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class Gate {
    private final Lock lock = new ReentrantLock();
    private final Condition opened = lock.newCondition();
    private boolean isOpen;

    // Các phương thức phối hợp dùng lock và opened.
}
~~~

Một Lock có thể tạo nhiều Condition khác nhau. Mỗi Condition biểu diễn một nhóm luồng đang chờ một loại điều kiện cụ thể.

Ví dụ trong bounded buffer:

- notEmpty: consumer chờ buffer có phần tử.
- notFull: producer chờ buffer còn chỗ.

Cả hai Condition có thể dùng chung một ReentrantLock. Điều này giúp bảo vệ cùng một trạng thái buffer, nhưng tách các nhóm waiter theo điều kiện mà họ cần.

Condition không phải một khóa độc lập. Nó không thay thế Lock và không tự bảo vệ biến trạng thái. Mọi thao tác đọc/ghi điều kiện cần tuân theo cùng giao thức khóa.

## 3. Điều kiện tiên quyết: phải sở hữu Lock khi gọi await

Luồng phải đang giữ Lock liên kết với Condition khi gọi await hoặc các biến thể của nó. Nếu không sở hữu Lock, thao tác có thể ném IllegalMonitorStateException.

Ví dụ đúng:

~~~java
lock.lock();
try {
    while (!isOpen) {
        opened.await();
    }

    useResource();
} finally {
    lock.unlock();
}
~~~

Ví dụ sai:

~~~java
// Không acquire lock trước khi gọi await:
opened.await();
~~~

Lock cần được giữ khi kiểm tra predicate để tránh race giữa việc kiểm tra điều kiện và bắt đầu chờ. Condition bảo đảm việc nhả khóa và đưa luồng vào trạng thái chờ được phối hợp nguyên tử theo hợp đồng của nó, nhờ đó tránh bỏ lỡ tín hiệu trong giao thức được thiết kế đúng.

Không gọi await bên ngoài vùng try/finally quản lý Lock. Nếu có ngoại lệ khi luồng đã giành lại khóa, finally vẫn phải giải phóng Lock.

## 4. await nhả Lock khi chờ

Khi một luồng gọi await trong lúc đang sở hữu Lock, hợp đồng của Condition quy định:

- Luồng được đưa vào trạng thái chờ.
- Lock liên kết được nhả ra trong quá trình bắt đầu chờ.
- Một luồng khác có thể acquire Lock và cập nhật trạng thái.
- Luồng đang chờ được đánh thức bởi signal, signalAll, interrupt hoặc điều kiện chờ khác theo overload.
- Trước khi await trả về bình thường, luồng phải giành lại Lock liên kết.

Có thể hình dung:

~~~text
Thread A                         Thread B
--------                         --------
lock.lock()
kiểm tra predicate = false
await()
  |
  +-- nhả Lock -----------------> lock.lock()
                                  cập nhật trạng thái
                                  signal()
                                  unlock()
  |
  +<----------------------------- A được đánh thức
giành lại Lock
await() trả về
kiểm tra lại predicate
tiếp tục công việc
unlock()
~~~

Nếu await không nhả Lock, Thread B sẽ không thể acquire Lock để cập nhật trạng thái. Vì vậy, việc nhả Lock trong lúc chờ là phần thiết yếu của Condition.

Lưu ý rằng await không bảo đảm luồng được đánh thức ngay sau signal. Luồng có thể phải chờ scheduler và phải cạnh tranh để giành lại Lock.

## 5. await chỉ tiếp tục sau khi giành lại Lock

Một điểm thường bị hiểu nhầm: signal không chuyển quyền sở hữu Lock trực tiếp cho luồng đang chờ.

Giả sử Thread A đang await. Thread B acquire Lock, thay đổi trạng thái và gọi signal. Sau khi signal, Thread B vẫn tiếp tục giữ Lock cho đến khi tự gọi unlock. Thread A chỉ có thể hoàn tất await sau khi giành lại được Lock.

~~~java
lock.lock();
try {
    isOpen = true;
    opened.signal();

    // Thread B vẫn đang giữ lock ở đây.
    finishCurrentUpdate();
} finally {
    lock.unlock();
}
~~~

Thread A có thể được chuyển từ hàng đợi Condition sang trạng thái chờ acquire Lock, nhưng không thể đọc trạng thái được bảo vệ cho đến khi nó lấy lại được Lock.

Do đó:

- signal không làm luồng chờ chạy ngay lập tức.
- signal không tự unlock Lock.
- Luồng gọi signal phải tự giải phóng Lock.
- Luồng thức dậy phải acquire lại Lock trước khi tiếp tục sau await.

Nếu Lock có chính sách fairness, thứ tự giành lại Lock chịu ảnh hưởng của chính sách đó và các luồng cạnh tranh khác. Fairness không đồng nghĩa với deadline hoặc thời gian chờ tối đa.

## 6. Vì sao phải dùng while thay vì if?

Condition cho phép **spurious wakeup**: await có thể trả về dù không có signal tương ứng theo cách ứng dụng mong đợi. Ngoài ra, sau khi một luồng được signal, trạng thái có thể bị luồng khác thay đổi trước khi waiter giành lại Lock.

Vì vậy, luôn kiểm tra lại predicate trong vòng lặp:

~~~java
lock.lock();
try {
    while (!isOpen) {
        opened.await();
    }

    useResource();
} finally {
    lock.unlock();
}
~~~

Không nên viết:

~~~java
lock.lock();
try {
    if (!isOpen) {
        opened.await();
    }

    // Có thể điều kiện vẫn chưa đúng.
    useResource();
} finally {
    lock.unlock();
}
~~~

Với if, luồng có thể tiếp tục sau một lần wakeup dù điều kiện vẫn false. Với while, luồng chỉ tiếp tục khi predicate thực sự đúng dưới Lock.

Quy tắc này áp dụng cả khi dùng await không timeout và các biến thể chờ có thời hạn. **Tín hiệu chỉ có nghĩa là hãy kiểm tra lại điều kiện**, không phải bằng chứng rằng điều kiện đã đúng.

## 7. signal và signalAll

Condition cung cấp hai phương thức đánh thức:

| Phương thức | Hành vi |
| --- | --- |
| signal() | Đánh thức một waiter đang chờ trên Condition, nếu có |
| signalAll() | Đánh thức tất cả waiter đang chờ trên Condition |

Thông thường, phải đang giữ Lock liên kết khi gọi signal hoặc signalAll. Việc cập nhật predicate và gửi tín hiệu nên nằm trong cùng vùng khóa:

~~~java
lock.lock();
try {
    isOpen = true;
    opened.signalAll();
} finally {
    lock.unlock();
}
~~~

**signal không tự làm predicate đúng.** Ứng dụng phải cập nhật trạng thái trước khi phát tín hiệu. Nếu gọi signal nhưng điều kiện vẫn false, waiter thức dậy sẽ kiểm tra lại trong while và tiếp tục chờ.

Chọn signal khi một thay đổi trạng thái chỉ cho phép một waiter tiến triển. Chọn signalAll khi thay đổi có thể làm điều kiện của nhiều waiter cùng đúng, hoặc khi muốn mọi waiter tự kiểm tra predicate của mình.

signalAll có thể khiến nhiều luồng cùng thức dậy và cạnh tranh một Lock. Nếu chỉ một luồng có thể lấy tài nguyên, các luồng còn lại có thể quay lại chờ. Đây là hiện tượng đôi khi gọi là thundering herd; dùng signalAll có chủ đích thay vì gọi ở mọi nơi.

## 8. Ví dụ cổng chờ điều kiện

Ví dụ dưới đây triển khai một cổng chỉ cho phép worker đi qua sau khi được mở:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class StartGate {
    private final Lock lock = new ReentrantLock();
    private final Condition opened = lock.newCondition();
    private boolean open;

    public void awaitOpen() throws InterruptedException {
        lock.lock();
        try {
            while (!open) {
                opened.await();
            }
        } finally {
            lock.unlock();
        }
    }

    public void open() {
        lock.lock();
        try {
            open = true;
            opened.signalAll();
        } finally {
            lock.unlock();
        }
    }
}
~~~

Các điểm quan trọng:

- open được đọc và ghi dưới cùng Lock.
- awaitOpen kiểm tra predicate trong while.
- opened.await nhả Lock trong lúc chờ.
- open cập nhật trạng thái trước khi gọi signalAll.
- awaitOpen chỉ thoát khỏi vòng lặp sau khi đã giành lại Lock và thấy open là true.

Nếu open được gọi trước khi worker vào awaitOpen, worker đọc thấy open là true và không cần chờ. Tín hiệu không cần được lưu lại vì trạng thái predicate mới là nguồn sự thật.

Đây là lý do nên thiết kế dựa trên trạng thái và predicate, không dựa vào việc đếm số lần signal.

## 9. await có thể bị interrupt

Phương thức await() khai báo InterruptedException. Khi luồng đang chờ bị interrupt, await có thể kết thúc bằng cách ném ngoại lệ.

Hợp đồng quan trọng: **trước khi ném InterruptedException, Condition phải giành lại Lock liên kết**. Do đó, trong catch hoặc finally sau await, luồng đang giữ Lock và phải giải phóng theo giao thức bình thường.

~~~java
lock.lock();
try {
    while (!ready) {
        try {
            readyCondition.await();
        } catch (InterruptedException ex) {
            // await đã giành lại lock trước khi ném ngoại lệ.
            recordInterruptedWait();
            throw ex;
        }
    }

    consumeReadyState();
} finally {
    lock.unlock();
}
~~~

Khi await ném InterruptedException, trạng thái interrupt của thread bị xóa theo quy tắc của InterruptedException. Nếu tầng hiện tại không truyền ngoại lệ lên mà muốn giữ yêu cầu interrupt, cần khôi phục cờ:

~~~java
try {
    condition.await();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Không nuốt interrupt rồi tiếp tục chờ vô hạn. Interrupt thường biểu thị yêu cầu hủy, shutdown hoặc dừng công việc.

## 10. awaitUninterruptibly

Nếu giao thức yêu cầu luồng tiếp tục chờ cho đến khi điều kiện được đáp ứng, bất kể bị interrupt, có thể dùng awaitUninterruptibly():

~~~java
lock.lock();
try {
    while (!ready) {
        condition.awaitUninterruptibly();
    }

    consumeReadyState();
} finally {
    lock.unlock();
}
~~~

Phương thức này cũng nhả Lock khi chờ và giành lại Lock trước khi trả về. Khác biệt là nó không ném InterruptedException; nếu bị interrupt trong lúc chờ, nó tiếp tục đợi và trạng thái interrupt được duy trì khi kết thúc chờ theo hợp đồng API.

Chỉ dùng khi thật sự cần ngữ nghĩa không thể hủy trong lúc chờ. Nếu hệ thống cần shutdown nhanh hoặc tác vụ phải phản hồi hủy, await() thường phù hợp hơn.

Không dùng awaitUninterruptibly chỉ để tránh viết catch. Nó có thể khiến quá trình dừng ứng dụng hoặc hủy tác vụ bị trì hoãn.

## 11. awaitNanos và quản lý thời hạn chờ

awaitNanos(long nanosTimeout) chờ có giới hạn theo nano giây và trả về ước lượng thời gian còn lại khi thức dậy. Giá trị dương thường cho biết vẫn còn thời gian trong ngân sách; giá trị không dương cho biết thời hạn đã hết hoặc đã vượt qua.

Ví dụ:

~~~java
lock.lock();
try {
    long remaining = TimeUnit.SECONDS.toNanos(5);

    while (!ready && remaining > 0L) {
        remaining = readyCondition.awaitNanos(remaining);
    }

    if (ready) {
        consumeReadyState();
    } else {
        handleTimeout();
    }
} finally {
    lock.unlock();
}
~~~

Cách dùng này có ưu điểm là giữ một ngân sách thời gian tổng thể cho cả vòng lặp. Nếu waiter thức dậy giả hoặc do tín hiệu nhưng predicate vẫn false, nó tiếp tục chờ với thời gian còn lại thay vì bắt đầu lại toàn bộ năm giây.

Không viết lại remaining thành năm giây sau mỗi lần thức dậy; làm vậy có thể kéo dài thời gian chờ vượt giới hạn nghiệp vụ.

Để kiểm soát deadline nhiều bước phức tạp, có thể tính deadline bằng System.nanoTime() và tính thời gian còn lại trước mỗi lần await. nanoTime phù hợp để đo thời lượng, không phải đồng hồ ngày giờ lịch.

## 12. await(timeout, unit) và awaitUntil

Condition cung cấp thêm các biến thể chờ có giới hạn:

| Phương thức | Kiểu thời hạn | Kết quả |
| --- | --- | --- |
| awaitNanos(nanos) | Thời lượng nano giây | Trả về thời gian còn lại ước lượng |
| await(time, unit) | Thời lượng và TimeUnit | Trả boolean cho biết được signal trước timeout theo hợp đồng phương thức |
| awaitUntil(Date deadline) | Thời điểm deadline dạng Date | Trả boolean cho biết có signal trước deadline hay không |

Ví dụ await với thời lượng:

~~~java
lock.lock();
try {
    while (!ready) {
        boolean signalled =
                readyCondition.await(2, TimeUnit.SECONDS);

        if (!signalled && !ready) {
            handleTimeout();
            break;
        }
    }
} finally {
    lock.unlock();
}
~~~

Ví dụ awaitUntil dùng Date:

~~~java
Date deadline = new Date(System.currentTimeMillis() + 2000L);

lock.lock();
try {
    while (!ready) {
        boolean signalled = readyCondition.awaitUntil(deadline);

        if (!signalled && !ready) {
            handleTimeout();
            break;
        }
    }
} finally {
    lock.unlock();
}
~~~

awaitUntil dựa trên thời điểm lịch Date, vì vậy có thể bị ảnh hưởng khi đồng hồ hệ thống thay đổi. Với timeout theo thời lượng trong mã mới, thường ưu tiên awaitNanos hoặc await(time, unit), vốn thể hiện ngân sách chờ tương đối rõ hơn.

Dù dùng overload nào, vẫn phải kiểm tra lại predicate. Boolean báo hiệu không thay thế điều kiện nghiệp vụ.

## 13. Ví dụ bounded buffer với hai Condition

Bounded buffer là ví dụ kinh điển cho hai nhóm luồng chờ:

- Producer chờ khi buffer đầy.
- Consumer chờ khi buffer rỗng.

~~~java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class BoundedBuffer<E> {
    private final Queue<E> queue = new ArrayDeque<E>();
    private final int capacity;

    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (queue.size() == capacity) {
                notFull.await();
            }

            queue.add(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (queue.isEmpty()) {
                notEmpty.await();
            }

            E item = queue.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Khi producer thêm một phần tử, nó phát signal cho một consumer đang chờ notEmpty. Khi consumer lấy một phần tử, nó phát signal cho một producer đang chờ notFull.

Hai predicate được bảo vệ bởi cùng Lock. Các vòng while bảo đảm waiter kiểm tra lại trạng thái sau khi giành lại Lock.

Ví dụ này minh họa Condition. Trong ứng dụng thực tế, nếu chỉ cần producer-consumer queue, thường nên ưu tiên BlockingQueue có sẵn như ArrayBlockingQueue hoặc LinkedBlockingQueue để giảm mã đồng bộ tự viết.

## 14. Vì sao tách nhiều Condition?

Nếu dùng một Condition duy nhất cho cả producer và consumer, signal có thể đánh thức nhầm loại waiter.

Ví dụ buffer đầy: producer đang chờ notFull. Consumer lấy phần tử làm buffer có chỗ, nhưng signal trên Condition chung có thể đánh thức một consumer khác đang chờ buffer không rỗng thay vì producer. Consumer được đánh thức thấy điều kiện vẫn sai rồi lại chờ; producer vẫn ngủ dù có chỗ trống.

Dùng hai Condition:

- notEmpty chỉ dành cho consumer.
- notFull chỉ dành cho producer.

Khi consumer lấy phần tử, signal notFull đánh thức đúng nhóm producer. Khi producer thêm phần tử, signal notEmpty đánh thức đúng nhóm consumer.

Tách Condition giúp giảm wakeup không cần thiết và làm rõ predicate. Tuy nhiên, nó không thay thế vòng while và không tự đảm bảo mỗi signal đều làm một thao tác nghiệp vụ thành công.

## 15. Khác biệt giữa Condition.await và Object.wait

Cả Condition.await và Object.wait đều có thể nhả một khóa khi chờ, nhưng chúng thuộc hai mô hình đồng bộ khác nhau.

| Tiêu chí | Condition.await | Object.wait |
| --- | --- | --- |
| Khóa liên kết | Lock do ứng dụng quản lý | Monitor của object |
| Tạo đối tượng chờ | lock.newCondition() | Mỗi object có wait set riêng |
| Điều kiện chờ | Có thể tạo nhiều Condition trên một Lock | Thường dùng object monitor và predicate tương ứng |
| Đánh thức | signal / signalAll | notify / notifyAll |
| Điều kiện gọi | Phải sở hữu Lock liên kết | Phải sở hữu monitor của object |
| Khi thức dậy | Giành lại Lock trước khi trả về | Giành lại monitor trước khi trả về |
| Timeout | Nhiều overload với TimeUnit/nanos | Overload millis/nanos |

Không trộn hai giao thức: không gọi signal để đánh thức luồng đang Object.wait, và không dùng notify để đánh thức luồng đang Condition.await.

Trong mã mới dùng ReentrantLock, hãy sử dụng Condition đi kèm Lock đó. Trong mã dùng intrinsic monitor, dùng wait/notify theo đúng monitor và luôn kiểm tra predicate trong while.

## 16. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi await khi chưa giữ Lock | IllegalMonitorStateException | Acquire Lock trước khi chờ |
| Dùng if thay vì while | Spurious wakeup hoặc trạng thái thay đổi làm luồng chạy khi predicate sai | Kiểm tra predicate trong while |
| Nghĩ await giữ Lock trong lúc ngủ | Luồng khác không thể cập nhật trạng thái, có thể deadlock | Dựa vào hợp đồng await nhả Lock khi chờ |
| Nghĩ signal chuyển Lock cho waiter | Hiểu sai thứ tự thực thi | Signaller vẫn giữ Lock đến khi unlock; waiter phải acquire lại |
| Gọi signal trước khi cập nhật predicate | Waiter thức dậy nhưng điều kiện vẫn sai | Cập nhật trạng thái rồi signal trong cùng vùng khóa |
| Quên unlock trong finally | Rò khóa, luồng khác bị chặn | Dùng try/finally quanh mọi lần acquire |
| Bắt InterruptedException rồi bỏ qua | Mất tín hiệu hủy | Truyền tiếp hoặc khôi phục cờ interrupt |
| Dùng awaitUninterruptibly ở mọi nơi | Shutdown/hủy có thể bị trì hoãn | Chỉ dùng khi không thể hủy lúc chờ |
| Reset timeout đầy đủ sau mỗi lần wakeup | Tổng thời gian chờ vượt deadline | Dùng awaitNanos và ngân sách còn lại |
| Dùng một Condition chung cho các predicate khác nhau | Đánh thức nhầm waiter, tăng wakeup không cần thiết | Tách Condition theo nhóm điều kiện |
| Nghĩ signalAll làm tất cả waiter tiếp tục ngay | Các waiter vẫn phải cạnh tranh Lock và kiểm tra predicate | Thiết kế predicate và vùng khóa phù hợp |
| Trộn Condition với wait/notify | Hai nhóm waiter không đánh thức lẫn nhau | Dùng đúng cơ chế với đúng Lock/monitor |

## 17. Bài tập thực hành

**Bài tập 1 — Quan sát nhả và giành lại Lock.** Tạo một Lock và Condition. Cho Thread A acquire Lock rồi gọi await. Cho Thread B acquire cùng Lock, cập nhật predicate, gọi signal và giữ Lock thêm một khoảng ngắn trước khi unlock. Quan sát Thread A chỉ tiếp tục sau khi B nhả Lock và A acquire lại được.

**Bài tập 2 — Spurious wakeup và while.** Viết phương thức chờ predicate bằng while. Tạo một tín hiệu không làm predicate đúng, rồi quan sát waiter quay lại chờ. Giải thích vì sao if không đủ.

**Bài tập 3 — Interrupt.** Cho thread chờ trong await, interrupt nó và ghi nhận InterruptedException. Trong catch, kiểm tra rằng luồng đã giành lại Lock trước khi xử lý. Đảm bảo cuối cùng vẫn unlock.

**Bài tập 4 — Timeout tổng thể.** Dùng awaitNanos với deadline 3 giây. Phát một số signal nhưng không thay đổi predicate. Xác minh tổng thời gian chờ không bị reset sau mỗi signal.

**Bài tập 5 — Hai Condition.** Hoàn thiện bounded buffer với notEmpty và notFull. Chạy nhiều producer và consumer, kiểm tra không lấy từ buffer rỗng và không thêm khi buffer đầy.

**Bài tập 6 — signal và signalAll.** Tạo nhiều waiter trên cùng predicate. So sánh signal với signalAll, quan sát số luồng được đánh thức và số luồng thực sự đi qua vùng điều kiện.

**Bài tập 7 — So sánh Condition và wait/notify.** Viết cùng một cổng chờ bằng ReentrantLock/Condition và synchronized/wait/notifyAll. So sánh cách quản lý nhiều nhóm điều kiện và xử lý interrupt.

## 18. Ghi nhớ

- Condition được tạo từ Lock bằng newCondition(); nó không phải khóa độc lập.
- Luồng phải sở hữu Lock liên kết khi gọi await, signal hoặc signalAll.
- await nhả Lock khi bắt đầu chờ và **giành lại Lock trước khi trả về hoặc ném InterruptedException**.
- signal chỉ đánh thức waiter; nó không chuyển quyền sở hữu Lock. Luồng gọi signal tiếp tục giữ khóa cho đến khi unlock.
- Luôn đặt predicate trong vòng while vì có spurious wakeup và trạng thái có thể đổi trước khi waiter giành lại khóa.
- Cập nhật trạng thái trước khi signal trong cùng vùng khóa; waiter phải kiểm tra lại trạng thái sau khi thức dậy.
- awaitNanos và các overload timeout giúp giới hạn thời gian chờ; giữ một deadline chung thay vì reset toàn bộ timeout sau mỗi wakeup.
- Tách nhiều Condition khi có nhiều predicate hoặc nhóm waiter khác nhau; dùng signal hay signalAll theo số waiter có thể tiến triển.
- Interrupt là tín hiệu hủy cần được xử lý có chủ đích; không nuốt InterruptedException.
- Dùng Condition cho giao thức Lock tương ứng và wait/notify cho monitor; không trộn hai cơ chế.

