# Livelock, starvation và chính sách công bằng

## 1. Tiến triển của tác vụ không chỉ là tránh deadlock

Một hệ thống đồng thời có thể không deadlock nhưng vẫn không hoàn thành công việc đúng hạn. Một số thread liên tục chạy, nhả lock, retry hoặc nhường lượt, nhưng trạng thái nghiệp vụ không tiến triển. Một số thread khác phải chờ quá lâu vì luôn bị tác vụ mới vượt qua hoặc vì tài nguyên được cấp phát không công bằng.

Ba hiện tượng cần phân biệt:

- **Deadlock:** một nhóm thread chờ lẫn nhau theo chu trình phụ thuộc; không thread nào trong nhóm có thể tiếp tục nếu không có can thiệp bên ngoài.
- **Livelock:** các thread vẫn hoạt động và phản ứng với nhau, nhưng hành động lặp đi lặp lại khiến không có công việc hữu ích hoàn tất.
- **Starvation:** một thread hoặc nhóm tác vụ liên tục không nhận được CPU, lock, connection, permit hoặc cơ hội thực thi cần thiết, trong khi các tác vụ khác vẫn tiến triển.

**Fairness (công bằng)** là chính sách nhằm phân phối cơ hội truy cập tài nguyên hoặc thứ tự phục vụ giữa các bên đang cạnh tranh. Fairness có thể giảm starvation, nhưng thường phải đánh đổi throughput, độ trễ trung bình hoặc tính linh hoạt. Không có một chính sách công bằng duy nhất phù hợp với mọi tài nguyên.

Trong **RUNTIME_RESOURCE_MANAGEMENT**, cần quan sát cả thời gian chờ lẫn tiến triển thực tế. Một pool có active thread, CPU usage hoặc lock activity cao chưa chắc đang xử lý được nhiều công việc hữu ích.

## 2. Deadlock, livelock và starvation khác nhau thế nào?

| Hiện tượng | Thread có hoạt động? | Công việc hữu ích có tiến triển? | Dấu hiệu thường gặp |
|---|---|---|---|
| Deadlock | Các thread liên quan thường bị block/wait | Không | Chu trình chờ lock/resource |
| Livelock | Có; các thread liên tục chạy, retry, release hoặc yield | Không hoặc rất ít | CPU có hoạt động nhưng cùng thao tác lặp lại |
| Starvation | Một số thread vẫn chạy; thread bị đói có thể chờ liên tục | Hệ thống vẫn tiến triển cho nhóm khác | Wait time của một số tác vụ rất dài |
| Slow progress | Có | Có nhưng chậm | Queue, dependency hoặc CPU gần bão hòa |

Các hiện tượng có thể xuất hiện cùng nhau. Ví dụ, một livelock retry liên tục có thể chiếm CPU và khiến request khác bị starvation. Một deadlock trong một pool có thể làm queue tăng và gây starvation cho các task đang chờ.

### 2.1. Deadlock: chờ theo chu trình

Giả sử thread A giữ lock X và chờ lock Y, trong khi thread B giữ Y và chờ X. Cả hai không thể tiếp tục.

~~~mermaid
flowchart TD
    A[Thread A giữ Lock X] --> B[Chờ Lock Y]
    C[Thread B giữ Lock Y] --> D[Chờ Lock X]
    B --> C
    D --> A
~~~

Deadlock thường được tìm qua thread dump, monitor/lock ownership và chu trình chờ. Livelock lại có thể không có chu trình block vì thread liên tục nhả lock và thử lại.

### 2.2. Livelock: hoạt động nhưng không hoàn thành

Ví dụ hai worker cùng cố nhường đường cho nhau:

1. Worker A giữ tài nguyên X, cần Y.
2. Worker B giữ Y, cần X.
3. Khi thấy bên kia đang chờ, cả hai đều nhả tài nguyên đang giữ để tránh deadlock.
4. Cả hai cùng thử lại gần như đồng thời và lấy lại tài nguyên cũ.
5. Chu kỳ nhường đường lặp lại.

Các thread vẫn chạy, nhưng không bên nào hoàn thành thao tác. CPU có thể tăng, log retry xuất hiện dày và số task completed không tăng tương ứng.

### 2.3. Starvation: một bên không bao giờ đến lượt

Một lock không công bằng có thể cho thread mới đến lấy lock trước một thread đã chờ lâu. Nếu luồng request mới liên tục xuất hiện, thread cũ có thể bị trì hoãn vô thời hạn trên thực tế.

Starvation cũng có thể xảy ra ở ngoài lock:

- Một task ít ưu tiên liên tục bị task ưu tiên cao chiếm worker.
- Một tenant lớn liên tục chiếm connection hoặc permit.
- Một queue không công bằng phục vụ producer nhanh hơn và khiến nhóm producer khác chờ.
- Một thread cần CPU nhưng bị scheduler hoặc workload khác chiếm phần lớn thời gian.
- Task cha giữ worker và chờ task con trong cùng pool hữu hạn.

## 3. Livelock thường xuất hiện từ đâu?

Livelock thường xuất hiện khi các bên có chính sách phản ứng giống nhau và đồng bộ với nhau.

### 3.1. Retry đồng thời theo cùng lịch

Hai hoặc nhiều client gặp lỗi tạm thời, cùng retry sau một khoảng cố định. Khi server vừa phục hồi, tất cả retry cùng lúc và lại làm server quá tải. Server từ chối request, client tiếp tục retry theo cùng nhịp.

Đây là một dạng retry storm. Các client đều hoạt động nhưng hệ thống không tiến triển vì tải retry liên tục chiếm năng lực xử lý.

### 3.2. Acquire/release lock theo chiến lược nhường đường

Một thread lấy lock thứ nhất, không lấy được lock thứ hai thì nhả lock đầu tiên để tránh deadlock. Nếu nhiều thread thực hiện cùng chiến lược và cùng retry ngay lập tức, chúng có thể va chạm lặp lại.

### 3.3. Đồng bộ cập nhật trạng thái

Nhiều worker đọc cùng version, tính kết quả rồi cập nhật bằng compare-and-set. Nếu tất cả cùng thất bại và lập tức chạy lại trên cùng trạng thái, chúng có thể tạo ra lượng retry lớn mà số transaction thành công tăng rất ít.

### 3.4. Đồng bộ hóa theo nhịp

Nhiều worker dùng cùng chu kỳ poll, timeout hoặc lịch refresh. Chúng liên tục thức dậy, kiểm tra một tài nguyên chưa sẵn sàng rồi ngủ lại cùng lúc. Nếu không có jitter hoặc cơ chế phân phối lượt, các đợt thức dậy có thể tạo contention lặp lại.

## 4. Ví dụ livelock với hai lock

Đoạn code khái niệm sau minh họa chiến lược nhả lock khi không lấy được lock thứ hai:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class TwoResourceWorker {
    private final Lock left = new ReentrantLock();
    private final Lock right = new ReentrantLock();

    boolean attemptLeftFirst() {
        return attempt(left, right);
    }

    boolean attemptRightFirst() {
        return attempt(right, left);
    }

    private boolean attempt(Lock first, Lock second) {
        if (!first.tryLock()) {
            return false;
        }

        try {
            if (!second.tryLock()) {
                return false;
            }
            try {
                performWork();
                return true;
            } finally {
                second.unlock();
            }
        } finally {
            first.unlock();
        }
    }

    private void performWork() {
        // Cập nhật trạng thái nghiệp vụ khi đã giữ cả hai lock.
    }
}
~~~

Giả sử hai worker dùng chung hai lock nhưng gọi **attempt(left, right)** và **attempt(right, left)** theo thứ tự ngược nhau. Nếu cả hai cùng lấy được lock đầu tiên, mỗi bên có thể thất bại khi lấy lock thứ hai, nhả lock đang giữ rồi retry. Khi các lần retry tiếp tục đồng bộ, chúng có thể va chạm lặp lại. Code không deadlock vì không chờ lock thứ hai trong khi giữ lock thứ nhất, nhưng vẫn có thể livelock.

Đoạn code trên cũng minh họa vì sao **tryLock()** không phải lời giải đầy đủ. Nó giúp tránh chờ vô hạn trong một số thiết kế, nhưng retry không có backoff, deadline hoặc chính sách phân xử vẫn có thể gây vòng lặp vô ích.

## 5. Cách giảm livelock

### 5.1. Dùng thứ tự lock toàn cục

Một cách đơn giản để ngăn deadlock do nhiều lock là áp dụng thứ tự lấy lock nhất quán. Ví dụ, mọi thread luôn lấy resource có ID nhỏ hơn trước, rồi mới lấy resource có ID lớn hơn.

~~~java
void transfer(Account source, Account target, long amount) {
    Account first = source.id() < target.id() ? source : target;
    Account second = source.id() < target.id() ? target : source;

    synchronized (first) {
        synchronized (second) {
            source.debit(amount);
            target.credit(amount);
        }
    }
}
~~~

Thứ tự nhất quán loại bỏ chu trình chờ do hai thread lấy cùng cặp lock theo thứ tự ngược nhau. Cần bảo đảm ID dùng để sắp xếp là duy nhất và ổn định. Với nhiều loại resource, định nghĩa một thứ tự tổng quát và áp dụng ở mọi call path.

Không thay đổi thứ tự lock tùy ý giữa các method. Một method lấy A rồi B trong khi method khác lấy B rồi A có thể tạo deadlock dù mỗi method riêng lẻ trông hợp lý.

### 5.2. Dùng backoff

Nếu không thể tránh retry, thêm khoảng chờ trước lần thử tiếp theo. Backoff làm giảm tốc độ retry và giảm xác suất các thread va chạm liên tục.

Một số chiến lược:

- **Fixed backoff:** chờ một khoảng cố định.
- **Exponential backoff:** tăng thời gian chờ theo số lần thất bại.
- **Exponential backoff with jitter:** thêm ngẫu nhiên vào thời gian chờ để các thread/client không retry cùng nhịp.
- **Bounded backoff:** giới hạn thời gian chờ tối đa để retry không bị kéo dài vô hạn.

Ví dụ exponential backoff có jitter:

~~~java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

void retryWithBackoff(int attempt) throws InterruptedException {
    long baseMillis = 10;
    long maxMillis = 1_000;

    int exponent = Math.max(0, Math.min(attempt, 10));
    long cap = Math.min(maxMillis, baseMillis << exponent);
    long delay = ThreadLocalRandom.current().nextLong(cap + 1);

    TimeUnit.MILLISECONDS.sleep(delay);
}
~~~

Đây là ví dụ đơn giản cho khoảng chờ ngẫu nhiên từ 0 tới cap. Trong code production, cần kiểm tra overflow, giới hạn số lần retry, deadline tổng và cancellation. Không retry lỗi vĩnh viễn như validation failure hoặc quyền truy cập bị từ chối.

Backoff giảm va chạm nhưng không bảo đảm công bằng hoặc thành công. Nếu một thread luôn gặp bất lợi, cần thêm cơ chế thứ tự, queue hoặc admission control.

### 5.3. Thêm jitter cho lịch poll và retry

Nếu nhiều worker poll cùng một dịch vụ mỗi 5 giây, có thể phân tán thời điểm poll bằng jitter. Cách này giảm đỉnh tải đồng bộ. Jitter nên nằm trong giới hạn latency và deadline của nghiệp vụ.

Với scheduled task, tránh để tất cả instance cùng chạy refresh, cleanup hoặc retry vào đúng một thời điểm sau khi deploy. Có thể thêm initial delay ngẫu nhiên hoặc phân phối lịch theo instance/partition.

### 5.4. Giới hạn retry và chuyển sang trạng thái rõ ràng

Retry vô hạn khiến task giữ thread, context, buffer và các tham chiếu khác. Nên có:

- Số lần retry tối đa hoặc deadline tổng.
- Phân loại lỗi retryable/non-retryable.
- Circuit breaker hoặc load shedding khi dependency không khỏe.
- Trạng thái cuối như failed, expired hoặc sent-to-dead-letter.
- Metric cho retry count, retry delay và task age.

Khi đạt giới hạn, hệ thống phải đưa ra kết quả có thể quan sát thay vì tiếp tục vòng lặp không điểm dừng.

## 6. Starvation trong lock và chính sách fairness

Một lock có fairness policy cố gắng phục vụ các thread chờ theo thứ tự phù hợp, thường ưu tiên thread đã chờ lâu hơn. Mục tiêu là giảm khả năng thread mới liên tục vượt qua thread cũ.

Tuy nhiên, fairness có chi phí. Một lock công bằng có thể giảm throughput do hạn chế barging và giảm khả năng tận dụng thread vừa được đánh thức hoặc CPU cache nóng. Nó cũng không bảo đảm thời gian chờ tối đa tuyệt đối vì scheduler, GC pause, I/O và các tài nguyên khác vẫn có thể trì hoãn thread.

### 6.1. ReentrantLock không công bằng và công bằng

**ReentrantLock** mặc định là non-fair. Có thể yêu cầu chế độ fair qua constructor:

~~~java
import java.util.concurrent.locks.ReentrantLock;

ReentrantLock nonFairLock = new ReentrantLock();
ReentrantLock fairLock = new ReentrantLock(true);
~~~

Với fair lock, khi có contention, lock có xu hướng cấp quyền cho thread chờ lâu nhất. Điều này làm giảm khả năng thread mới liên tục vượt qua queue chờ.

Một số lưu ý:

- Fairness là chính sách cấp lock trong điều kiện contention, không phải bảo đảm scheduler sẽ chạy thread được cấp lock ngay lập tức.
- Fair lock thường có throughput thấp hơn non-fair lock trong một số workload.
- Nếu không có contention, khác biệt có thể không đáng kể.
- **tryLock()** không tham số có thể lấy lock ngay cả khi lock được cấu hình fair, nếu lock đang rảnh; nó không tuân theo fairness queue.
- **tryLock(timeout, unit)** có thể tôn trọng fairness policy của lock khi chờ.

Không bật fair lock cho mọi nơi theo mặc định. Hãy dùng khi có bằng chứng starvation hoặc yêu cầu công bằng rõ ràng, sau đó benchmark throughput và latency.

### 6.2. Ví dụ fair lock với timeout

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class Inventory {
    private final ReentrantLock lock = new ReentrantLock(true);

    boolean reserve() throws InterruptedException {
        if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
            return false;
        }

        try {
            return reserveItem();
        } finally {
            lock.unlock();
        }
    }

    private boolean reserveItem() {
        // Cập nhật tồn kho trong critical section ngắn.
        return true;
    }
}
~~~

Timeout giúp caller không chờ vô hạn khi lock bị giữ quá lâu. Fair lock giúp giảm barging trong hàng chờ; timeout bảo vệ deadline của caller. Hai cơ chế giải quyết hai vấn đề khác nhau.

### 6.3. Fairness trong synchronized

Java intrinsic monitor dùng bởi **synchronized** không cung cấp tham số để chọn fair hoặc non-fair. JVM không cam kết thứ tự FIFO cho thread chờ monitor.

Nếu ứng dụng cần chính sách fairness có thể cấu hình, cân nhắc **ReentrantLock** hoặc primitive phù hợp. Nhưng không chuyển tất cả synchronized sang fair lock một cách máy móc; có thể làm code phức tạp và throughput giảm mà không giải quyết bottleneck thật.

## 7. Fairness trong semaphore và queue

### 7.1. Semaphore

**Semaphore** có constructor nhận cờ fairness:

~~~java
import java.util.concurrent.Semaphore;

Semaphore nonFair = new Semaphore(10);
Semaphore fair = new Semaphore(10, true);
~~~

Fair semaphore áp dụng thứ tự phục vụ cho các thread chờ theo điểm phân xử nội bộ của semaphore. Điều này hữu ích khi nhiều nhóm request cùng cạnh tranh một số permit giới hạn.

Tuy nhiên, fairness không thay thế timeout, admission control hoặc giới hạn tổng tải. Nếu mọi caller được xếp hàng vô hạn, hệ thống vẫn có thể tích tụ task và tăng heap.

Một lưu ý API: **tryAcquire()** không tham số có thể lấy permit ngay cả khi semaphore được cấu hình fair nếu permit đang sẵn có. Nếu cần chờ theo fairness policy, dùng overload có timeout hoặc phương thức acquire phù hợp.

### 7.2. ArrayBlockingQueue

**ArrayBlockingQueue** có constructor cho phép bật fairness:

~~~java
import java.util.concurrent.ArrayBlockingQueue;

ArrayBlockingQueue<Runnable> fairQueue =
    new ArrayBlockingQueue<>(256, true);
~~~

Fair queue có thể phân phối quyền truy cập giữa producer/consumer chờ theo thứ tự FIFO nội bộ. Chi phí có thể là throughput thấp hơn trong một số workload.

Fairness của queue không bảo đảm công bằng nghiệp vụ giữa tenant hoặc user nếu một producer tạo nhiều task hơn. Muốn cách ly tenant, có thể cần queue riêng, quota, weighted scheduling hoặc admission control theo tenant.

### 7.3. Executor không tự động công bằng ở mọi tầng

Một executor có queue FIFO không có nghĩa toàn bộ request được phục vụ công bằng:

- Task có thời gian chạy dài có thể chiếm worker lâu.
- Một tenant có thể gửi nhiều task và chiếm phần lớn queue.
- Task retry có thể quay lại queue nhiều lần.
- Task ưu tiên cao có thể liên tục vượt task ưu tiên thấp.
- Dependency downstream có thể phân phối connection theo chính sách khác.

Cần xác định fairness cần đạt ở tầng nào: nhận request, xếp queue, lấy worker, lấy permit, lấy connection hay thực thi CPU.

## 8. Starvation do thread pool

Một dạng starvation phổ biến xảy ra khi task giữ worker của pool trong lúc chờ task con được submit vào chính pool đó.

Ví dụ, một fixed thread pool có hai worker. Hai task cha cùng chiếm hai worker, mỗi task submit một task con rồi gọi **Future.get()**. Task con nằm trong queue nhưng không có worker rảnh để chạy. Task cha không nhả worker vì đang chờ task con.

~~~mermaid
flowchart TD
    A[Pool có 2 worker] --> B[Parent task A chiếm worker 1]
    A --> C[Parent task B chiếm worker 2]
    B --> D[Submit child A và chờ Future]
    C --> E[Submit child B và chờ Future]
    D --> F[Child A nằm trong queue]
    E --> G[Child B nằm trong queue]
    F --> H[Không còn worker rảnh]
    G --> H
    H --> I[Thread starvation trong executor]
~~~

Đây có thể là thread-starvation deadlock: không có chu trình lock, nhưng worker pool bị chiếm bởi task đang chờ task khác cần chính pool đó.

Cách tránh:

- Không block worker chờ task con trên cùng pool hữu hạn nếu không có cơ chế đảm bảo worker tiến triển.
- Dùng executor riêng cho loại công việc có dependency khác nhau.
- Dùng composition bất đồng bộ như **CompletableFuture** khi phù hợp.
- Giới hạn fan-out và tránh tạo cây task không kiểm soát.
- Theo dõi queue depth, active worker, task age và queue wait.
- Thiết kế deadline để task cha không chờ vô hạn.

Tăng pool size có thể che triệu chứng trong một số trường hợp nhưng không giải quyết cấu trúc phụ thuộc nếu số task cha tiếp tục tăng.

## 9. Starvation do priority và tài nguyên downstream

### 9.1. Priority scheduling

Nếu hệ thống luôn ưu tiên task high-priority, task low-priority có thể không bao giờ được chọn khi high-priority workload liên tục đến. Đây là starvation dù scheduler đang làm đúng policy đã cấu hình.

Một số cách giảm starvation:

- Dùng weighted fair scheduling để mỗi nhóm có một phần năng lực.
- Aging: tăng dần effective priority của task chờ lâu.
- Đặt quota hoặc concurrency budget riêng cho nhóm.
- Dành một phần worker/permit cho công việc nền quan trọng.
- Đặt deadline và bỏ task đã hết giá trị.

Java thread priority chỉ là gợi ý cho scheduler nền tảng; không dùng nó như cơ chế đảm bảo fairness nghiệp vụ. Nếu cần phân phối công bằng giữa tenant hoặc task class, thực hiện ở tầng executor/queue/application.

### 9.2. Connection pool và semaphore

Một tenant hoặc loại request có thể giữ connection lâu hơn, làm các request khác chờ. Fair semaphore hoặc queue có thể giúp phân phối permit theo thứ tự chờ, nhưng không giải quyết việc một task giữ permit quá lâu.

Cần kết hợp:

- Giới hạn thời gian acquire.
- Query/network timeout.
- Deadline tổng của request.
- Giới hạn thời gian giữ connection.
- Pool metrics: active, idle, pending, acquire wait.
- Quota hoặc bulkhead theo tenant/operation khi cần cách ly.

Không giữ lock hoặc semaphore permit trong lúc thực hiện I/O không cần thiết. Nếu critical section bao gồm network/database call, các task khác có thể bị chặn trong suốt thời gian chờ dependency.

## 10. Priority inversion

Priority inversion xảy ra khi một thread ưu tiên cao cần tài nguyên đang bị giữ bởi thread ưu tiên thấp. Nếu thread ưu tiên thấp lại bị thread trung bình chiếm CPU, thread ưu tiên cao có thể phải chờ rất lâu.

Ví dụ:

1. Thread low-priority lấy lock.
2. Thread high-priority cần lock và bị block.
3. Thread medium-priority liên tục chạy, khiến low-priority khó có CPU để nhả lock.
4. High-priority bị trì hoãn bởi medium-priority gián tiếp.

Một số hệ điều hành có priority inheritance hoặc priority ceiling trong một số primitive, nhưng Java API portable không cung cấp bảo đảm chung rằng mọi monitor/lock sẽ áp dụng priority inheritance. Thread priority cũng không phải cơ chế kiểm soát deadline đáng tin cậy xuyên nền tảng.

Cách giảm rủi ro:

- Giữ critical section ngắn.
- Tránh I/O, sleep hoặc callback dài khi đang giữ lock.
- Không dùng thread priority để thay thế resource ownership.
- Giảm contention bằng sharding hoặc cấu trúc dữ liệu phù hợp.
- Nếu cần deadline nghiêm ngặt, chọn runtime/OS và cơ chế scheduling có guarantee đã được kiểm chứng.

## 11. Fairness và throughput: chọn trade-off có chủ đích

Fairness có thể cải thiện worst-case wait hoặc giảm starvation nhưng làm giảm throughput trong một số workload. Non-fair policy có thể cho phép thread vừa chạy tiếp tục lấy lock khi lock rảnh, tận dụng cache và giảm context switch.

| Mục tiêu | Chính sách có thể phù hợp | Trade-off |
|---|---|---|
| Throughput cao, wait time phân bố chấp nhận được | Non-fair lock/queue mặc định | Một số waiter có thể chờ lâu hơn |
| Giảm nguy cơ thread bị vượt lượt liên tục | Fair lock/semaphore | Throughput có thể thấp hơn |
| Cách ly tenant | Queue/quota/worker riêng hoặc weighted scheduling | Tăng cấu hình và có thể để tài nguyên nhàn rỗi |
| Bảo vệ deadline | Timed acquire, deadline và rejection | Một số task bị từ chối dù sau đó tài nguyên có thể rảnh |
| Giảm retry storm/livelock | Exponential backoff với jitter và retry budget | Tăng thời gian hoàn thành một số task |
| Ngăn task cũ bị bỏ đói | Aging hoặc giới hạn overtaking | Task mới có thể chờ lâu hơn |

Không có fairness tuyệt đối chỉ từ một lock. Công bằng end-to-end phải xem cả admission, queue, worker, resource permit và dependency.

## 12. Đo starvation và tiến triển của tác vụ

Thread dump là ảnh chụp trạng thái tại một thời điểm. Để xác định starvation, cần theo dõi xu hướng thời gian và phân bố wait.

Các metric nên có:

| Metric | Ý nghĩa | Dấu hiệu đáng chú ý |
|---|---|---|
| lock_wait_duration | Thời gian chờ lock | p95/p99 tăng hoặc một nhóm thread chờ rất lâu |
| lock_hold_duration | Thời gian giữ lock | Một owner giữ lock lâu bất thường |
| permit_wait_duration | Thời gian chờ semaphore | Một số caller liên tục timeout |
| queue_wait_duration | Thời gian task nằm trong queue | Tuổi task tăng dù queue vẫn xử lý |
| task_age | Thời gian từ lúc task được nhận đến hiện tại | Task cũ không hoàn tất |
| task_completed_total | Số task hoàn tất | Không tăng dù thread activity cao |
| retry_total | Số lần retry | Retry tăng nhanh hơn số success |
| retry_attempts | Số lần thử theo task | Một số task lặp lại sát giới hạn |
| rejected_total | Số task bị từ chối | Admission đang bảo vệ capacity |
| per_tenant_wait | Wait theo nhóm tenant bounded | Một tenant bị đói hoặc chiếm quá nhiều capacity |

Không đưa task ID, user ID hoặc thread ID làm metric label không giới hạn. Dùng label bounded như component, operation, tenant tier hoặc priority class; trace/log có sampling để điều tra từng task cụ thể.

### 12.1. Tiến triển hữu ích quan trọng hơn CPU activity

Một thread có thể tiêu thụ CPU liên tục trong vòng retry mà không hoàn thành transaction. Do đó, kết hợp:

- CPU usage và runnable thread count.
- Số task bắt đầu, hoàn tất, thất bại và bị hủy.
- Retry/success ratio.
- Queue depth và tuổi task lâu nhất.
- Lock/permit acquire wait và hold time.
- Số connection đang dùng và thời gian giữ.
- Deadline miss, timeout và rejection.

Nếu CPU tăng nhưng completed task rate không tăng, hãy tìm retry/livelock, spin loop, contention hoặc công việc không tạo tiến triển nghiệp vụ.

### 12.2. Heartbeat và progress marker

Với tác vụ dài, một heartbeat có thể cho biết worker còn sống, nhưng heartbeat đơn thuần không chứng minh tác vụ đang tiến triển. Nên ghi thêm progress marker như số record xử lý, phase hiện tại, offset đã commit hoặc thời điểm bước nghiệp vụ cuối cùng hoàn tất.

Phân biệt:

- **Liveness:** thread/process còn tồn tại và có thể phản hồi.
- **Progress:** trạng thái công việc thực sự thay đổi theo hướng hoàn thành.
- **Completion:** tác vụ đã đạt trạng thái terminal thành công/thất bại/hủy.

Một task có heartbeat đều nhưng lặp lại cùng một bước retry có thể đang livelock. Cần phát hiện tiến triển bằng counter hoặc checkpoint có ý nghĩa.

## 13. Thiết kế timeout, deadline và cancellation

Fairness không loại bỏ việc chờ vô hạn. Một tác vụ có thể được xếp đúng thứ tự nhưng vẫn chờ quá lâu vì owner không nhả tài nguyên hoặc dependency không phản hồi.

Các lớp giới hạn:

- **Acquire timeout:** thời gian tối đa chờ lock/permit/connection.
- **Operation timeout:** thời gian tối đa cho một lần gọi I/O hoặc xử lý.
- **Request deadline:** tổng ngân sách thời gian cho toàn bộ request.
- **Retry budget:** số lần hoặc tổng thời gian được phép retry.
- **Queue expiry:** thời điểm task không còn giá trị để bắt đầu.

Khi timeout, phải xác định rõ task được hủy, từ chối hay chuyển trạng thái. Không tự động retry mọi timeout vì retry có thể làm hệ thống quá tải nặng hơn.

### 13.1. Dùng tryLock với timeout

~~~java
if (lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    recordLockTimeout();
    // Trả lỗi hoặc xử lý theo policy của caller.
}
~~~

Timed tryLock giới hạn thời gian chờ. Nếu thread bị interrupt trong lúc chờ, method có thể ném InterruptedException. Caller nên truyền interruption lên hoặc xử lý cancellation theo contract; không được nuốt interrupt rồi tiếp tục retry vô hạn.

### 13.2. Giữ deadline xuyên suốt các bước

Không đặt timeout mới đầy đủ cho mỗi bước nếu request có deadline tổng. Ví dụ request có 500 ms nhưng lần acquire lock dùng 500 ms, sau đó database lại dùng 500 ms và HTTP client thêm 500 ms thì tổng thời gian có thể vượt xa deadline.

Tính thời gian còn lại từ deadline chung rồi truyền vào từng bước. Khi deadline hết, dừng công việc mới, cancel thao tác đang chạy nếu API hỗ trợ và giải phóng tài nguyên trong finally/try-with-resources.

## 14. Kiểm chứng chính sách fairness

Trước khi bật fair lock hoặc đổi queue policy, cần tạo workload có contention và đo cả throughput lẫn tail wait.

Một quy trình:

1. Xác định resource đang tranh chấp và nhóm caller.
2. Đo baseline với policy hiện tại.
3. Tạo workload có arrival rate, concurrency và thời gian giữ tài nguyên đại diện.
4. Ghi throughput, p50/p95/p99 wait, max wait, task completion và rejection.
5. Thử fair policy hoặc backoff như một thay đổi riêng.
6. Lặp lại nhiều lần trong cùng môi trường.
7. Kiểm tra cả burst, soak và hành vi khi tải giảm.
8. Chấp nhận thay đổi khi starvation giảm và SLO tổng thể vẫn đạt.

Ví dụ bảng so sánh giả định:

| Metric | Non-fair | Fair |
|---|---:|---:|
| Throughput | 18.000 ops/s | 16.900 ops/s |
| Median wait | 0,4 ms | 0,8 ms |
| p99 wait | 85 ms | 24 ms |
| Max wait trong phép thử | 1,8 s | 190 ms |
| Task timeout | 35 | 4 |

Các số liệu giả định cho thấy fair policy giảm tail wait và timeout nhưng throughput giảm. Đây có thể là trade-off hợp lý nếu yêu cầu dịch vụ ưu tiên giới hạn thời gian chờ. Không dùng bảng ví dụ này làm kỳ vọng chung; kết quả thực tế phụ thuộc lock hold time, scheduler, CPU, contention và workload.

## 15. Ví dụ điều tra: CPU cao nhưng số transaction hoàn tất không tăng

Một service có 32 worker cùng cập nhật một nhóm record. Dashboard cho thấy CPU cao, retry count tăng nhanh, nhưng số transaction commit gần như đứng yên.

Quy trình:

1. Xác định các task có cùng key hoặc cùng tập lock.
2. Dùng JFR hoặc profiler để xem CPU sample và call path retry.
3. Chụp nhiều thread dump cách nhau một khoảng để xem worker có lặp lại cùng trạng thái hay không.
4. Đối chiếu lock wait/hold time, retry count và transaction success.
5. Kiểm tra xem các thread có cùng nhả và lấy lock theo một nhịp không.
6. Áp dụng lock ordering, backoff có jitter hoặc phân vùng dữ liệu theo key.
7. Đặt retry budget/deadline và theo dõi success rate sau thay đổi.

Nếu các thread vẫn chạy nhưng cùng retry và không commit, nghi ngờ livelock. Nếu chỉ một nhóm key/tenant có wait time rất cao trong khi nhóm khác vẫn hoàn tất, nghi ngờ starvation hoặc phân phối tài nguyên không công bằng.

## 16. Những sai lầm thường gặp

- **Đồng nhất livelock với deadlock:** livelock có hoạt động nhưng không tạo tiến triển hữu ích.
- **Cho rằng retry nhanh luôn phục hồi nhanh:** retry đồng bộ có thể tạo livelock hoặc retry storm.
- **Chỉ thêm sleep cố định:** nhiều worker có thể thức dậy cùng lúc và va chạm lại.
- **Bật fair lock ở mọi nơi:** throughput có thể giảm mà không có starvation thực tế.
- **Cho rằng fair lock bảo đảm deadline:** scheduler, GC, I/O và owner vẫn có thể trì hoãn thread.
- **Dùng tryLock không timeout rồi retry liên tục:** tránh block nhưng có thể spin/livelock.
- **Không đặt giới hạn retry:** task có thể giữ context và tài nguyên vô hạn.
- **Chỉ xem CPU:** CPU activity không chứng minh task tiến triển.
- **Chỉ xem thread dump một lần:** cần nhiều snapshot và metric theo thời gian để phân biệt chờ lâu với lặp lại.
- **Để task cha chờ task con trong cùng pool hữu hạn:** có thể gây thread-starvation deadlock.
- **Dùng Thread priority như fairness policy:** priority không bảo đảm thứ tự phục vụ portable.
- **Giữ lock trong lúc I/O:** làm tăng hold time và khiến waiter starvation.
- **Không đo theo tenant/operation:** một nhóm có thể chiếm capacity trong khi nhóm khác bị đói.

## 17. Checklist thiết kế livelock, starvation và fairness

- [ ] Phân biệt deadlock, livelock và starvation bằng nhiều snapshot và metric tiến triển.
- [ ] Xác định resource bị tranh chấp: lock, permit, worker, queue, CPU hay connection.
- [ ] Áp dụng lock ordering nhất quán khi một thao tác cần nhiều lock.
- [ ] Dùng backoff có jitter và giới hạn retry cho tình huống retry đồng thời.
- [ ] Đặt deadline và timeout cho acquire/wait.
- [ ] Chỉ bật fair lock/semaphore/queue khi yêu cầu và phép đo chứng minh lợi ích.
- [ ] Đánh giá throughput cùng p95/p99/max wait và timeout.
- [ ] Tránh blocking task cha chờ task con trong cùng pool hữu hạn.
- [ ] Giới hạn thời gian giữ lock, permit và connection.
- [ ] Theo dõi queue depth, task age, retry/success ratio và completed rate.
- [ ] Dùng progress marker có ý nghĩa, không chỉ heartbeat.
- [ ] Kiểm tra burst, soak và tải giảm sau khi thay đổi policy.
- [ ] Có phương án rejection, cancellation và recovery khi deadline hết.

## 18. Nguyên tắc áp dụng

- Deadlock là chờ theo chu trình; livelock là hoạt động lặp lại không tiến triển; starvation là một bên bị thiếu cơ hội sử dụng tài nguyên.
- Fairness là trade-off cần chọn ở đúng tầng tài nguyên.
- Lock ordering giúp loại bỏ một số chu trình chờ; backoff/jitter giảm va chạm retry.
- Fair **ReentrantLock**, **Semaphore** hoặc **ArrayBlockingQueue** có thể giảm overtaking nhưng không bảo đảm thời gian chờ tuyệt đối.
- **synchronized** không cung cấp lựa chọn fairness FIFO.
- Thread priority không phải cơ chế fairness nghiệp vụ đáng tin cậy.
- Timeout, deadline, retry budget và cancellation ngăn task chờ hoặc retry vô hạn.
- Quan sát task completed/progress, queue age, wait time và retry ratio cùng CPU/thread dump.
- Bảo vệ dependency bằng admission control và giới hạn thời gian giữ resource.
- Kiểm chứng fairness bằng workload đại diện và đo cả tail latency lẫn throughput.

Một hệ thống đồng thời khỏe mạnh không chỉ tránh deadlock mà còn phải bảo đảm tác vụ có cơ hội tiến triển và hoàn tất trong giới hạn chấp nhận được. Nhận diện livelock, starvation và chọn fairness đúng tầng giúp kiểm soát lock contention, retry, queue và tài nguyên dùng chung mà không đánh đổi throughput một cách thiếu chủ đích.
