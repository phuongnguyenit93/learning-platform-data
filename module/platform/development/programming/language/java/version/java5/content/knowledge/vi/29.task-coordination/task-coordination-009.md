# Chính sách công bằng của Semaphore

## 1. Bối cảnh và mục tiêu

`Semaphore` là bộ đồng bộ trong `java.util.concurrent` dùng để quản lý một số lượng permit hữu hạn. Một luồng phải lấy đủ permit trước khi đi vào phần công việc được giới hạn; khi hoàn tất, nó trả permit để luồng khác có thể tiếp tục.

Java 5 bổ sung `Semaphore` cùng cơ chế chọn chính sách công bằng (fairness). Khi bật fairness, các luồng đang chờ lấy permit được phục vụ theo thứ tự FIFO tại các điểm xếp hàng nội bộ của semaphore. Khi tắt fairness, một luồng đến sau có thể lấy permit trước luồng đã chờ.

Chính sách này hữu ích khi giới hạn số request đồng thời, kết nối, worker truy cập một dịch vụ hoặc tài nguyên có số slot cố định. Tuy nhiên, fairness có chi phí điều phối và không bảo đảm thứ tự bắt đầu hay hoàn tất tuyệt đối của toàn bộ công việc.

Sau bài học, bạn có thể:

- Tạo semaphore công bằng và không công bằng.
- Hiểu FIFO áp dụng cho thứ tự được cấp permit ở đâu và có giới hạn gì.
- Nhận biết hiện tượng barging khi dùng `tryAcquire()` không timeout.
- Cân nhắc thông lượng, độ trễ và nguy cơ starvation khi chọn fairness.
- Phân biệt semaphore với mutex/lock về quyền sở hữu và reentrancy.
- Quản lý permit, interrupt và memory visibility đúng cách.

## 2. Semaphore quản lý permit như thế nào?

Một semaphore giữ số permit có thể cấp. Với semaphore có ba permit:

~~~text
Semaphore(3)

Permit:  [1] [2] [3]

Thread A acquire() -> lấy 1 permit -> tiếp tục
Thread B acquire() -> lấy 1 permit -> tiếp tục
Thread C acquire() -> lấy 1 permit -> tiếp tục
Thread D acquire() -> chưa có permit -> phải chờ

Một thread release() -> trả 1 permit
Thread D có thể được cấp permit và tiếp tục
~~~

Các thao tác chính:

| Phương thức | Hành vi |
| --- | --- |
| `acquire()` | Lấy một permit; nếu chưa có thì chờ và có thể bị interrupt. |
| `acquire(int permits)` | Chờ cho đến khi lấy đủ số permit yêu cầu. |
| `release()` | Trả một permit, làm tăng số permit khả dụng và có thể đánh thức waiter. |
| `release(int permits)` | Trả nhiều permit. |
| `tryAcquire()` | Thử lấy permit ngay; trả `false` nếu không có permit. |
| `tryAcquire(timeout, unit)` | Chờ tối đa thời gian chỉ định; trả `false` nếu hết hạn. |
| `availablePermits()` | Quan sát số permit hiện có tại thời điểm gọi. |

Ví dụ tạo semaphore:

~~~java
import java.util.concurrent.Semaphore;

Semaphore slots = new Semaphore(3);
Semaphore fairSlots = new Semaphore(3, true);
~~~

Tham số thứ hai của constructor là `fair`:

- `false`: chế độ không công bằng, cũng là mặc định của constructor chỉ nhận số permit.
- `true`: chế độ công bằng, ưu tiên các luồng chờ theo thứ tự FIFO tại điểm xếp hàng của thao tác acquire.

## 3. Fairness bảo đảm điều gì?

Với semaphore công bằng, các luồng gọi phương thức acquire được lựa chọn cấp permit theo thứ tự FIFO tại những điểm nội bộ mà thao tác được đưa vào hàng đợi. Một luồng đã chờ trước thường được xét trước luồng đến sau.

Ví dụ có một permit đang được giữ:

~~~text
Permit hiện tại: 0

Thread A gọi acquire() -> chờ trước
Thread B gọi acquire() -> chờ sau
Thread C gọi acquire() -> chờ cuối

Khi có release():
Fair semaphore: ưu tiên A, rồi B, rồi C
Non-fair semaphore: luồng đến sau có thể giành permit trước
~~~

Đây là thứ tự phục vụ waiter, không phải cam kết rằng:

- Thread gọi phương thức sớm nhất luôn đến điểm xếp hàng nội bộ sớm nhất.
- Thread được cấp permit sẽ được CPU chạy ngay lập tức.
- Công việc của thread đó sẽ hoàn tất trước các thread khác.
- Mọi hoạt động trong ứng dụng đều tuân theo cùng thứ tự FIFO.

Hai luồng có thể gọi `acquire()` theo thứ tự A rồi B nhưng B tới điểm xếp hàng nội bộ trước A do khác biệt lịch chạy. Fairness dựa trên thứ tự tại điểm đồng bộ đó.

Khi semaphore có nhiều permit, nhiều waiter có thể được cấp permit và chạy đồng thời. FIFO quyết định thứ tự waiter được xét để cấp permit; nó không biến semaphore thành hàng đợi xử lý tuần tự.

## 4. Tạo semaphore công bằng và không công bằng

Ví dụ giới hạn tối đa bốn request truy cập đồng thời:

~~~java
import java.util.concurrent.Semaphore;

public class RequestGate {
    private final Semaphore permits;

    public RequestGate(boolean fair) {
        permits = new Semaphore(4, fair);
    }

    public void handleRequest() throws InterruptedException {
        permits.acquire();
        try {
            callRemoteService();
        } finally {
            permits.release();
        }
    }

    private void callRemoteService() {
        // Xử lý request.
    }
}
~~~

Khi tạo `RequestGate(true)`, các request đang chờ được cấp slot theo chính sách FIFO của semaphore. Với `RequestGate(false)`, hệ thống có thể ưu tiên luồng vừa đến nếu nó tranh được permit trước waiter cũ.

Fairness đặc biệt đáng cân nhắc khi:

- Nhiều luồng chờ lâu và cần giảm nguy cơ một waiter bị bỏ đói.
- Thời gian chờ giữa các request cần ổn định hơn.
- Tác vụ có mức ưu tiên ngang nhau và không muốn luồng mới liên tục chen lên trước.

Nếu ưu tiên thông lượng tối đa và starvation không phải vấn đề thực tế, semaphore không công bằng có thể phù hợp hơn.

## 5. Barging: tryAcquire không timeout bỏ qua fairness

Một chi tiết quan trọng trong hợp đồng API: `tryAcquire()` không có timeout không tuân theo chính sách fairness. Nếu permit đang khả dụng, lời gọi có thể lấy permit ngay cả khi có luồng khác đang chờ trong hàng đợi.

Hiện tượng luồng đến sau lấy permit trước waiter cũ được gọi là **barging**:

~~~text
Fair Semaphore, một permit vừa được release

Thread A: đã chờ acquire() từ trước
Thread B: vừa gọi tryAcquire()

tryAcquire() không timeout có thể lấy permit trước A.
~~~

Nếu cần một lần thử không chờ nhưng vẫn tôn trọng fairness, có thể dùng overload có timeout bằng 0:

~~~java
boolean acquired = semaphore.tryAcquire(
        0,
        java.util.concurrent.TimeUnit.SECONDS);
~~~

Overload có timeout tuân theo chính sách fairness, kể cả timeout bằng 0. Nó có thể ném `InterruptedException`, nên caller phải xử lý interrupt.

So sánh:

| Cách gọi | Có chờ? | Tuân theo fairness? |
| --- | --- | --- |
| `tryAcquire()` | Không | Không; có thể barging. |
| `tryAcquire(0, unit)` | Không chờ quá thời hạn 0 | Có; vẫn xét thứ tự fairness. |
| `tryAcquire(timeout, unit)` | Chờ tối đa timeout | Có. |
| `acquire()` | Chờ đến khi lấy được hoặc bị interrupt | Có. |

Không dùng `tryAcquire()` trong một luồng phụ nếu mục tiêu của hệ thống là bảo đảm waiter cũ được ưu tiên. Một lời gọi duy nhất có thể phá vỡ kỳ vọng FIFO mà bạn đã bật fairness để đạt được.

## 6. Fairness và thông lượng

Fairness cần theo dõi cả lợi ích và chi phí:

| Tiêu chí | Fair semaphore | Non-fair semaphore |
| --- | --- | --- |
| Thứ tự waiter | Ưu tiên FIFO tại điểm xếp hàng acquire. | Không cam kết FIFO; có thể barging. |
| Nguy cơ starvation | Giảm nguy cơ một waiter bị vượt liên tục. | Có thể cao hơn khi tranh chấp kéo dài. |
| Thông lượng | Có thể thấp hơn do điều phối theo hàng đợi. | Thường có cơ hội đạt thông lượng cao hơn. |
| Độ trễ chờ | Dễ dự đoán thứ tự hơn, nhưng không bảo đảm deadline. | Có thể biến động; waiter cũ có thể phải chờ lâu. |
| Phù hợp | Tính công bằng và thời gian chờ tương đối ổn định quan trọng. | Ưu tiên throughput và chấp nhận thứ tự không nghiêm ngặt. |

Không có kết luận rằng fair luôn tốt hơn hoặc non-fair luôn nhanh hơn trong mọi workload. Thời gian giữ permit, số waiter, số CPU, chi phí critical section và hành vi scheduler đều ảnh hưởng kết quả.

Hãy đo các chỉ số như throughput, p95/p99 wait time, số waiter tồn tại lâu và thời gian giữ permit. Nếu bật fairness nhưng mỗi critical section chỉ mất vài nano/micro giây, chi phí điều phối có thể lớn hơn lợi ích.

### 6.1. Head-of-line blocking khi yêu cầu nhiều permit

Fairness FIFO có thể làm giảm mức sử dụng permit trong một trường hợp: waiter đầu hàng đợi yêu cầu nhiều permit hơn số permit hiện đang rảnh, trong khi waiter phía sau chỉ cần một permit.

Ví dụ:

~~~text
Semaphore còn 2 permit

Thread A đứng đầu, acquire(3) -> chưa đủ permit nên tiếp tục chờ
Thread B đứng sau, acquire(1) -> có thể dùng 1 permit đang rảnh

Fair mode giữ thứ tự A trước B -> B phải chờ A
~~~

Đây là head-of-line blocking: một yêu cầu lớn ở đầu hàng đợi trì hoãn các yêu cầu nhỏ hơn phía sau dù hiện tại có thể phục vụ một phần trong số đó. Non-fair mode có thể cho B lấy permit trước, đổi lại thứ tự FIFO không còn được bảo đảm. Nếu workload thường xuyên yêu cầu số permit khác nhau, hãy cân nhắc tách nhóm tài nguyên, chuẩn hóa kích thước yêu cầu hoặc chọn chính sách phù hợp với mức ưu tiên và thông lượng.

## 7. Semaphore không phải mutex

Semaphore có thể giới hạn số luồng vào một vùng công việc, nhưng nó không có ngữ nghĩa quyền sở hữu như `ReentrantLock`:

- Thread A có thể gọi `acquire()`.
- Thread B vẫn có thể gọi `release()` để trả permit.
- API không ghi nhận permit thuộc quyền sở hữu của thread A.
- Semaphore không tự reentrant; acquire thêm permit có thể khiến cùng thread tự chờ nếu đã lấy hết permit.

Ví dụ:

~~~java
Semaphore semaphore = new Semaphore(1);

semaphore.acquire(); // Thread A lấy permit
// Một thread khác có thể gọi:
semaphore.release(); // Thread B trả permit
~~~

Khả năng release từ thread khác hữu ích trong một số giao thức producer-consumer hoặc signaling, nhưng cũng làm lỗi đếm permit dễ xảy ra. Nếu cần mutex với quy tắc chỉ chủ sở hữu được unlock và hỗ trợ reentrancy, dùng `synchronized` hoặc `ReentrantLock`.

Semaphore không tự bảo vệ dữ liệu. Nó chỉ quản lý permit; mọi thao tác dùng chung vẫn phải tuân theo giao thức đồng bộ thích hợp.

## 8. Quản lý permit chính xác

Một lỗi phổ biến là release nhiều lần hơn số permit đã acquire. Semaphore không biết thread nào sở hữu permit và không tự chặn over-release:

~~~java
Semaphore semaphore = new Semaphore(2);
semaphore.release(); // Tăng permit khả dụng lên 3
~~~

Nếu permit biểu diễn slot tài nguyên, over-release có thể khiến số hoạt động đồng thời vượt giới hạn thiết kế. Cần quy định rõ ai chịu trách nhiệm trả permit và bảo đảm mỗi acquire thành công có đúng số release tương ứng.

Mẫu an toàn:

~~~java
semaphore.acquire();
try {
    useResource();
} finally {
    semaphore.release();
}
~~~

Nếu dùng `tryAcquire`, chỉ release khi kết quả là `true`:

~~~java
if (!semaphore.tryAcquire()) {
    return;
}
try {
    useResource();
} finally {
    semaphore.release();
}
~~~

Không viết `release()` trong finally nếu acquire chưa thành công. Với `acquire(int n)`, cần release đúng số permit đã lấy thành công; thao tác acquire nhiều permit chỉ trả về sau khi lấy đủ số lượng yêu cầu.

`availablePermits()` chỉ là số liệu quan sát tại thời điểm gọi. Không dùng mẫu “đọc availablePermits rồi quyết định acquire” như một giao dịch; luồng khác có thể thay đổi số permit ngay sau lần đọc.

## 9. Interrupt và timeout khi chờ permit

`acquire()` và `acquire(int)` có thể bị interrupt:

~~~java
try {
    semaphore.acquire();
    try {
        useResource();
    } finally {
        semaphore.release();
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Khi `InterruptedException` được ném, lời gọi acquire chưa lấy được permit; vì vậy không được release một permit cho lần acquire thất bại đó. Exception cũng xóa trạng thái interrupt của thread. Nếu không truyền exception lên caller, hãy khôi phục cờ bằng `Thread.currentThread().interrupt()` rồi kết thúc hoặc chuyển sang trạng thái hủy.

Nếu chỉ có thể chờ trong thời gian giới hạn, dùng:

~~~java
boolean acquired = semaphore.tryAcquire(
        2,
        java.util.concurrent.TimeUnit.SECONDS);

if (!acquired) {
    // Hết thời hạn mà chưa có đủ permit.
    return;
}
try {
    useResource();
} finally {
    semaphore.release();
}
~~~

Timeout giúp request có deadline không chờ vô hạn. Khi không lấy được permit, ứng dụng có thể trả trạng thái bận, thử lại với backoff hoặc đưa công việc vào một hàng đợi có giới hạn.

## 10. Memory consistency

`Semaphore` không chỉ quản lý số permit mà còn có hiệu ứng đồng bộ bộ nhớ. Các hành động trong một thread trước khi gọi `release()` xảy ra-before các hành động tiếp theo sau một lần `acquire()` thành công tương ứng ở thread khác.

Ví dụ:

~~~java
final class SharedResult {
    String value;
}

final SharedResult result = new SharedResult();
final Semaphore ready = new Semaphore(0);

// Producer:
result.value = "completed";
ready.release();

// Consumer:
ready.acquire();
System.out.println(result.value); // completed
~~~

Producer ghi dữ liệu trước khi release. Consumer acquire thành công rồi đọc dữ liệu đã được công bố. Trong ứng dụng thật, cần bảo đảm producer và consumer đang dùng cùng semaphore và giao thức permit tương ứng.

Memory consistency không làm object mutable an toàn cho mọi lần sửa sau đó. Nếu nhiều thread tiếp tục thay đổi `result.value` mà không có thêm đồng bộ, vẫn có thể xảy ra data race.

## 11. Ví dụ: giới hạn truy cập tài nguyên bằng fair semaphore

Ví dụ sau giới hạn tối đa hai công việc đồng thời và bật fairness:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public class FairResourceLimiter {
    private final Semaphore permits = new Semaphore(2, true);

    public boolean execute() throws InterruptedException {
        boolean acquired = permits.tryAcquire(
                1,
                2,
                TimeUnit.SECONDS);

        if (!acquired) {
            return false;
        }

        try {
            performWork();
            return true;
        } finally {
            permits.release();
        }
    }

    private void performWork() {
        // Gọi dịch vụ hoặc sử dụng tài nguyên được giới hạn.
    }
}
~~~

Ở đây:

- Tối đa hai lần `performWork` có thể chạy đồng thời qua limiter này.
- Luồng chờ được xét theo fairness của semaphore.
- Nếu không có permit trong hai giây, phương thức trả `false`.
- Permit luôn được trả trong `finally` sau khi acquire thành công.
- `tryAcquire(timeout, unit)` tôn trọng fairness và có thể ném `InterruptedException`.

Fairness chỉ áp dụng cho các luồng dùng cùng instance semaphore. Nếu ứng dụng tạo nhiều limiter riêng cho cùng một tài nguyên bên ngoài, tổng số hoạt động vẫn có thể vượt giới hạn toàn cục.

## 12. Khi nào nên bật fairness?

| Tình huống | Gợi ý |
| --- | --- |
| Tất cả request có mức ưu tiên ngang nhau và waiter cũ không nên bị vượt liên tục | Cân nhắc fair semaphore. |
| Hệ thống cần throughput cao, critical section ngắn và không có starvation đáng kể | Cân nhắc non-fair semaphore. |
| Một số request có deadline nghiêm ngặt | Fairness không thay thế deadline; dùng timeout và chính sách từ chối. |
| Cần ưu tiên request theo business priority | Semaphore FIFO không đủ; cần scheduler/priority queue riêng. |
| Cần khóa độc quyền có ownership | Dùng Lock hoặc synchronized thay cho Semaphore. |
| Cần giới hạn tài nguyên đồng thời theo số slot | Semaphore phù hợp; chọn fair theo yêu cầu chờ. |

Đừng dùng fairness để mô phỏng ưu tiên nghiệp vụ. FIFO không biết request nào quan trọng hơn, sắp hết deadline hơn hoặc có mức dịch vụ cao hơn.

## 13. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Fair semaphore bảo đảm thread gọi trước luôn chạy trước. | FIFO được xét tại điểm xếp hàng nội bộ; scheduler vẫn ảnh hưởng thời điểm chạy thực tế. |
| Fairness bảo đảm công việc hoàn tất theo thứ tự. | Nó chỉ điều phối việc cấp permit, không quyết định thời gian hoàn tất. |
| `tryAcquire()` không timeout cũng tuân fairness. | Overload này bỏ qua fairness và có thể barging. |
| `tryAcquire(0, unit)` giống `tryAcquire()` về fairness. | Overload timeout tuân theo fairness, kể cả timeout bằng 0. |
| Semaphore là mutex có ownership. | Thread khác có thể release permit; semaphore không theo dõi chủ sở hữu. |
| Mỗi acquire luôn được tự động trả khi thread kết thúc. | Ứng dụng phải release đúng permit sau khi acquire thành công. |
| `availablePermits()` bảo đảm còn chỗ cho lần acquire tiếp theo. | Đây chỉ là quan sát tức thời; thread khác có thể lấy permit trước. |
| Fairness luôn tăng hiệu năng. | Điều phối FIFO có thể giảm throughput; phải đo workload. |
| Semaphore tự bảo vệ object dùng chung. | Nó quản lý permit; dữ liệu vẫn cần memory protocol và invariant đúng. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Constructor nào tạo semaphore có ba permit và fairness bật?

**Đáp án:** `new Semaphore(3, true)`.

**Câu 2.** Fair semaphore có bảo đảm thread gọi acquire trước luôn hoàn tất công việc trước không?

**Đáp án:** Không. Fairness điều phối thứ tự waiter được cấp permit tại điểm xếp hàng nội bộ; scheduler và thời gian xử lý vẫn ảnh hưởng thứ tự chạy/hoàn tất.

**Câu 3.** `tryAcquire()` không timeout có tuân theo fairness không?

**Đáp án:** Không. Nó có thể lấy permit ngay và vượt waiter cũ.

**Câu 4.** Cách thử không chờ nhưng vẫn tuân fairness là gì?

**Đáp án:** Dùng `tryAcquire(0, TimeUnit.SECONDS)`; overload này có thể ném `InterruptedException`.

**Câu 5.** Thread A acquire permit, thread B release permit có hợp lệ không?

**Đáp án:** Có. Semaphore không có khái niệm ownership của permit như Lock.

**Câu 6.** Vì sao phải release trong finally?

**Đáp án:** Để permit được trả ngay cả khi phần công việc ném exception hoặc return sớm, tránh làm cạn permit ngoài ý muốn.

**Câu 7.** Fair semaphore có phù hợp để ưu tiên request VIP hơn request thường không?

**Đáp án:** Không. FIFO chỉ ưu tiên theo thứ tự chờ, không hiểu business priority; cần một cơ chế lập lịch ưu tiên riêng.

## Ghi nhớ

Fair semaphore ưu tiên cấp permit theo FIFO tại điểm xếp hàng nội bộ của các thao tác acquire. Nó giảm nguy cơ waiter bị vượt liên tục nhưng có thể giảm throughput và không bảo đảm thứ tự CPU chạy hay hoàn tất. `tryAcquire()` không timeout bỏ qua fairness và có thể barging; overload `tryAcquire(timeout, unit)` tuân fairness kể cả timeout bằng 0. Semaphore quản lý số permit, không có ownership hoặc reentrancy như mutex. Mỗi acquire thành công phải được release đúng số lần trong `finally`; xử lý interrupt, timeout và memory visibility theo hợp đồng API.

### Tài liệu tham khảo

- [Java SE API — `Semaphore`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): fairness, acquire/release, tryAcquire và memory consistency.
- [Java SE API — `TimeUnit`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): đơn vị thời gian cho thao tác chờ có timeout.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): đối chiếu ngữ nghĩa ownership và khóa độc quyền.
