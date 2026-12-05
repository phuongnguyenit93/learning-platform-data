# TimeUnit và biểu diễn đơn vị thời gian

## 1. Vì sao cần TimeUnit?

Một lời gọi như `Thread.sleep(500)` hoặc `future.get(2, ...)` chứa một con số thời gian. Nếu chỉ nhìn vào số `500` hoặc `2`, người đọc phải tự đoán đơn vị là mili giây, giây hay một đơn vị khác. Việc tự nhân/chia giữa các đơn vị cũng dễ tạo lỗi làm tròn, tràn số hoặc truyền nhầm đơn vị vào API.

Java 5 giới thiệu enum **`TimeUnit`** trong `java.util.concurrent` để biểu diễn đơn vị thời gian một cách tường minh. Thay vì truyền một con số không có ngữ cảnh, code có thể viết `TimeUnit.SECONDS`, `TimeUnit.MILLISECONDS` hoặc `TimeUnit.NANOSECONDS`. Enum này còn cung cấp các phương thức chuyển đổi và một số thao tác chờ có thời hạn.

`TimeUnit` vẫn được dùng rộng rãi trong Java hiện đại, đặc biệt ở API đồng thời và lập lịch:

- `Future.get(timeout, unit)`.
- `BlockingQueue.poll(timeout, unit)` và `offer(element, timeout, unit)`.
- `CountDownLatch.await(timeout, unit)`.
- `Lock.tryLock(timeout, unit)`.
- `ExecutorService.awaitTermination(timeout, unit)`.
- `ScheduledExecutorService.schedule(..., delay, unit)`.
- `ThreadPoolExecutor` với `keepAliveTime` và `TimeUnit`.

Bài thuộc chương **Lập lịch tác vụ** của module **JAVA_VERSION_JAVA5**. Trọng tâm là biểu diễn thời lượng, chuyển đổi đơn vị, độ chính xác và giới hạn số học, cách truyền timeout vào API và cách đo thời gian trôi qua đúng trong chương trình đa luồng. Đây là các kiến thức Java 5 vẫn còn áp dụng hiện nay.

## 2. TimeUnit là enum các đơn vị thời gian

`TimeUnit` định nghĩa bảy hằng số:

| Hằng số | Đơn vị | Quan hệ |
|---|---|---|
| `NANOSECONDS` | Nanô giây (ns) | `1 giây = 1.000.000.000 ns` |
| `MICROSECONDS` | Micrô giây (µs) | `1 giây = 1.000.000 µs` |
| `MILLISECONDS` | Mili giây (ms) | `1 giây = 1.000 ms` |
| `SECONDS` | Giây | Đơn vị cơ sở thường dùng cho timeout |
| `MINUTES` | Phút | `1 phút = 60 giây` |
| `HOURS` | Giờ | `1 giờ = 60 phút` |
| `DAYS` | Ngày 24 giờ | `1 ngày = 24 giờ` |

Ví dụ:

~~~java
import java.util.concurrent.TimeUnit;

TimeUnit unit = TimeUnit.SECONDS;

System.out.println(unit.toMillis(5)); // 5000
System.out.println(unit.toMinutes(120)); // 2
~~~

`TimeUnit` là enum, nên các giá trị của nó là tập hằng số cố định. Có thể dùng trực tiếp trong lời gọi API hoặc lưu vào biến để truyền đơn vị cùng giá trị thời gian.

### Vì sao đơn vị tường minh tốt hơn số magic number?

So sánh:

~~~java
// Phải nhớ 3000 là mili giây:
Thread.sleep(3000);

// Đơn vị được thể hiện ngay trong code:
TimeUnit.SECONDS.sleep(3);
~~~

Cách thứ hai giúp người đọc nhận ra ý nghĩa của thời lượng mà không cần tra tài liệu hoặc suy luận từ con số. Nó cũng giảm nguy cơ truyền một giá trị giây vào API đang chờ mili giây.

`TimeUnit` chỉ biểu diễn **đơn vị của một khoảng thời gian**. Nó không tự đại diện cho một thời điểm trên lịch, múi giờ hoặc ngày tháng.

## 3. Chuyển đổi đơn vị bằng các phương thức toX

Mỗi giá trị `TimeUnit` có các phương thức chuyển đổi về đơn vị đích:

- `toNanos(duration)`
- `toMicros(duration)`
- `toMillis(duration)`
- `toSeconds(duration)`
- `toMinutes(duration)`
- `toHours(duration)`
- `toDays(duration)`

Ví dụ:

~~~java
long millis = TimeUnit.SECONDS.toMillis(3);
long seconds = TimeUnit.MILLISECONDS.toSeconds(2500);
long nanos = TimeUnit.MILLISECONDS.toNanos(2);

System.out.println(millis);  // 3000
System.out.println(seconds); // 2
System.out.println(nanos);   // 2000000
~~~

Tên phương thức cho biết **đơn vị kết quả**. Đối tượng enum đứng trước dấu chấm là đơn vị đích:

~~~java
long result = TimeUnit.SECONDS.toMillis(5);
// 5 giây được đổi thành 5000 mili giây.
~~~

Ngược lại:

~~~java
long result = TimeUnit.MILLISECONDS.toSeconds(5500);
// 5500 mili giây được đổi thành 5 giây.
~~~

Không cần tự nhân/chia bằng các hằng số như `1000` hoặc `1_000_000`. Sử dụng `TimeUnit` giúp code thể hiện mục đích và dùng cùng quy tắc chuyển đổi của thư viện.

## 4. convert: chuyển đổi khi đơn vị nguồn được truyền vào

Nếu đơn vị nguồn chỉ được biết tại thời điểm chạy, dùng `convert`:

~~~java
long converted = TimeUnit.SECONDS.convert(
    2500,
    TimeUnit.MILLISECONDS
);

System.out.println(converted); // 2
~~~

Cú pháp:

~~~java
targetUnit.convert(duration, sourceUnit)
~~~

Ví dụ khác:

~~~java
long micros = TimeUnit.MICROSECONDS.convert(
    3,
    TimeUnit.MILLISECONDS
);

System.out.println(micros); // 3000
~~~

Phân biệt hai cách:

| Cách gọi | Ý nghĩa |
|---|---|
| `TimeUnit.SECONDS.toMillis(3)` | Giá trị nguồn là 3 giây, đổi sang mili giây |
| `TimeUnit.MILLISECONDS.convert(3, TimeUnit.SECONDS)` | Giá trị nguồn 3 giây, đơn vị đích là mili giây |
| `TimeUnit.SECONDS.convert(2500, TimeUnit.MILLISECONDS)` | Giá trị nguồn 2500 mili giây, đơn vị đích là giây |

Trong code nghiệp vụ, hãy đọc lời gọi theo thứ tự: **đơn vị đích trước, giá trị và đơn vị nguồn sau**.

## 5. Chuyển từ đơn vị nhỏ sang đơn vị lớn có thể mất phần lẻ

Một điểm quan trọng của `TimeUnit` là các phương thức chuyển đổi trả về số nguyên kiểu `long`. Khi chuyển một khoảng thời gian từ đơn vị nhỏ sang đơn vị lớn hơn, phần lẻ bị loại bỏ theo hướng về 0.

~~~java
long seconds = TimeUnit.SECONDS.convert(
    1999,
    TimeUnit.MILLISECONDS
);

System.out.println(seconds); // 1
~~~

`1999 ms` bằng `1,999 giây`, nhưng kết quả kiểu `long` theo đơn vị giây là `1`.

Tương tự:

~~~java
System.out.println(TimeUnit.SECONDS.convert(
    999, TimeUnit.MILLISECONDS
)); // 0

System.out.println(TimeUnit.MINUTES.convert(
    119, TimeUnit.SECONDS
)); // 1
~~~

Không được diễn giải kết quả `0` là khoảng thời gian nguồn bằng không. Nó có thể là một thời lượng dương nhỏ hơn một đơn vị đích.

Với giá trị âm, việc loại phần lẻ cũng hướng về 0:

~~~java
System.out.println(TimeUnit.SECONDS.convert(
    -1500, TimeUnit.MILLISECONDS
)); // -1
~~~

`-1500 ms` bằng `-1,5 giây`; kết quả chuyển sang `long` giây là `-1`.

### Chọn đơn vị đích theo độ chính xác cần giữ

Nếu cần giữ phần mili giây, không đổi sớm sang giây:

~~~java
long elapsedMillis = 1999;
long elapsedSeconds = TimeUnit.SECONDS.convert(
    elapsedMillis,
    TimeUnit.MILLISECONDS
); // 1, mất 999 ms
~~~

Nếu phần mili giây còn quan trọng, giữ dữ liệu ở mili giây hoặc dùng đơn vị nhỏ hơn:

~~~java
long elapsedMillis = 1999;
long elapsedNanos = TimeUnit.MILLISECONDS.toNanos(elapsedMillis);
~~~

Chuyển sang đơn vị nhỏ hơn giữ được độ phân giải tốt hơn, nhưng vẫn phải xét giới hạn của kiểu `long` và khả năng tràn được xử lý bằng bão hòa.

## 6. Overflow: chuyển đổi có bão hòa thay vì quay vòng

Các chuyển đổi của `TimeUnit` dùng cơ chế bão hòa khi kết quả vượt phạm vi `long`. Nếu giá trị dương quá lớn, kết quả được giới hạn ở `Long.MAX_VALUE`; nếu giá trị âm quá nhỏ, kết quả được giới hạn ở `Long.MIN_VALUE`.

Ví dụ:

~~~java
long hugeNanos = TimeUnit.NANOSECONDS.toNanos(
    Long.MAX_VALUE
);

System.out.println(hugeNanos); // Long.MAX_VALUE
~~~

Ở đây `Long.MAX_VALUE` ngày được đổi sang nanô giây sẽ vượt khả năng biểu diễn của `long`, nên kết quả bão hòa tại giá trị lớn nhất thay vì quay vòng thành số âm.

Ví dụ khác:

~~~java
long nanos = TimeUnit.NANOSECONDS.convert(
    Long.MAX_VALUE,
    TimeUnit.DAYS
);

System.out.println(nanos == Long.MAX_VALUE); // true
~~~

Bão hòa tránh một dạng lỗi số học nguy hiểm, nhưng không làm cho kết quả trở thành thời lượng chính xác. Nếu kết quả bằng `Long.MAX_VALUE`, có thể giá trị thật đã vượt giới hạn.

### Không tự nhân duration nếu chưa kiểm tra overflow

Đoạn sau có thể tràn số:

~~~java
long timeoutMillis = timeoutSeconds * 1000;
~~~

Nếu `timeoutSeconds` quá lớn, phép nhân `long` có thể quay vòng. Có thể viết:

~~~java
long timeoutMillis =
    TimeUnit.SECONDS.toMillis(timeoutSeconds);
~~~

Phương thức chuyển đổi có xử lý bão hòa. Tuy nhiên, nếu hệ thống cần từ chối cấu hình vượt giới hạn thay vì chấp nhận giá trị bão hòa, hãy kiểm tra đầu vào và báo lỗi rõ ràng trước khi chuyển đổi.

## 7. Dùng TimeUnit với Thread.sleep

`TimeUnit.sleep(timeout)` là phương thức tiện ích chuyển đơn vị rồi gọi cơ chế ngủ của `Thread`:

~~~java
import java.util.concurrent.TimeUnit;

public class SleepDemo {
    public static void main(String[] args) throws InterruptedException {
        System.out.println("Bắt đầu");
        TimeUnit.SECONDS.sleep(2);
        System.out.println("Sau khoảng chờ");
    }
}
~~~

Cách này dễ đọc hơn:

~~~java
Thread.sleep(2000);
~~~

Cả hai đều có thể ném `InterruptedException`. Nếu luồng đang ngủ nhận interrupt, thao tác chờ phản hồi bằng ngoại lệ; code gọi cần truyền tiếp hoặc xử lý đúng tín hiệu ngắt.

### Sleep không bảo đảm thức dậy chính xác tại thời điểm yêu cầu

`TimeUnit.SECONDS.sleep(2)` yêu cầu luồng ngủ trong khoảng thời gian đó, nhưng thời điểm thực tế tiếp tục chạy còn phụ thuộc bộ lập lịch hệ điều hành, tải CPU và các yếu tố runtime. Không dùng sleep làm bộ định thời chính xác hoặc cơ chế đồng bộ giữa các luồng.

Nếu cần lập lịch thực thi tác vụ, hãy dùng `ScheduledExecutorService`. Nếu cần chờ một điều kiện, dùng cơ chế như `Condition`, `CountDownLatch` hoặc `BlockingQueue` thay cho việc lặp `sleep` để dò trạng thái.

## 8. Dùng TimeUnit với timedWait và timedJoin

`TimeUnit` cung cấp hai phương thức tiện ích cho thao tác chờ của Java:

- `timedWait(Object obj, long timeout)` gọi cơ chế `Object.wait` với đơn vị đã chọn.
- `timedJoin(Thread thread, long timeout)` gọi cơ chế `Thread.join` với đơn vị đã chọn.

Ví dụ chờ trên monitor:

~~~java
private final Object lock = new Object();

void waitForSignal(long timeoutMillis)
        throws InterruptedException {
    synchronized (lock) {
        TimeUnit.MILLISECONDS.timedWait(lock, timeoutMillis);
    }
}
~~~

Lời gọi `timedWait` phải được thực hiện khi luồng đang sở hữu monitor tương ứng, giống yêu cầu của `Object.wait`. Nếu gọi ngoài khối `synchronized(lock)`, sẽ có `IllegalMonitorStateException`.

Trong code thực tế, phải kiểm tra điều kiện trong vòng lặp vì `wait` có thể thức dậy giả (spurious wakeup), hoặc được đánh thức nhưng điều kiện nghiệp vụ chưa còn đúng:

~~~java
synchronized (lock) {
    while (!conditionSatisfied()) {
        TimeUnit.MILLISECONDS.timedWait(lock, timeoutMillis);
    }
}
~~~

Đây mới chỉ minh họa cấu trúc kiểm tra điều kiện. Nếu cần timeout tổng thể cho cả vòng lặp, phải tính thời gian còn lại sau mỗi lần thức dậy, thay vì truyền lại toàn bộ timeout ở mỗi vòng; phần sau sẽ trình bày cách tính deadline.

Ví dụ chờ một luồng kết thúc:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        doWork();
    }
});

worker.start();
TimeUnit.SECONDS.timedJoin(worker, 5);

if (worker.isAlive()) {
    System.out.println("Worker vẫn chưa kết thúc");
}
~~~

`timedJoin` trả về khi luồng kết thúc hoặc hết thời gian chờ. Vì phương thức không trả boolean, kiểm tra `isAlive()` sau đó để biết worker còn chạy hay không. Lời gọi cũng có thể ném `InterruptedException`.

## 9. TimeUnit trong các API đồng thời có timeout

Một lợi ích lớn của `TimeUnit` là nhiều API Java 5 dùng chung quy ước truyền giá trị và đơn vị:

| API | Ví dụ | Ý nghĩa |
|---|---|---|
| `Future.get` | `future.get(2, TimeUnit.SECONDS)` | Chờ kết quả tối đa hai giây |
| `BlockingQueue.poll` | `queue.poll(500, TimeUnit.MILLISECONDS)` | Chờ lấy phần tử tối đa 500 ms |
| `BlockingQueue.offer` | `queue.offer(task, 1, TimeUnit.SECONDS)` | Chờ chỗ trống tối đa một giây |
| `CountDownLatch.await` | `latch.await(3, TimeUnit.SECONDS)` | Chờ latch mở tối đa ba giây |
| `Lock.tryLock` | `lock.tryLock(100, TimeUnit.MILLISECONDS)` | Chờ lấy khóa tối đa 100 ms |
| `ExecutorService.awaitTermination` | `pool.awaitTermination(30, TimeUnit.SECONDS)` | Chờ pool kết thúc tối đa 30 giây |
| `ScheduledExecutorService.schedule` | `scheduler.schedule(task, 5, TimeUnit.SECONDS)` | Lên lịch chạy sau năm giây |

Ví dụ với `BlockingQueue`:

~~~java
String item = queue.poll(500, TimeUnit.MILLISECONDS);

if (item == null) {
    System.out.println("Chưa có phần tử trong thời gian chờ");
}
~~~

Ví dụ với `Lock`:

~~~java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    handleLockTimeout();
}
~~~

Các API trên có thể có cách diễn giải timeout riêng khi giá trị bằng 0 hoặc âm. Đừng giả định mọi API đều xử lý timeout không dương giống nhau; hãy đọc hợp đồng của phương thức cụ thể. `TimeUnit` chỉ biểu diễn và chuyển đổi đơn vị, không đồng nhất chính sách timeout của các API.

## 10. Đơn vị thời gian trong lập lịch ScheduledExecutorService

`ScheduledExecutorService` dùng `TimeUnit` để biểu diễn độ trễ ban đầu và chu kỳ:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

scheduler.schedule(
    new Runnable() {
        public void run() {
            refreshCache();
        }
    },
    5,
    TimeUnit.SECONDS
);
~~~

Tác vụ được lên lịch chạy sau độ trễ ban đầu năm giây. Độ trễ không phải lời hứa chạy chính xác tại giây thứ năm; executor chỉ có thể bắt đầu khi thời điểm đủ điều kiện và worker sẵn sàng.

Hai API lặp có ngữ nghĩa khác nhau:

~~~java
scheduler.scheduleAtFixedRate(
    refreshTask,
    0,
    10,
    TimeUnit.SECONDS
);

scheduler.scheduleWithFixedDelay(
    cleanupTask,
    0,
    10,
    TimeUnit.SECONDS
);
~~~

- `scheduleAtFixedRate`: các lần chạy được lập lịch theo nhịp cố định tính từ thời điểm bắt đầu dự kiến của lần đầu.
- `scheduleWithFixedDelay`: khoảng delay được tính từ lúc một lần chạy kết thúc đến thời điểm bắt đầu lần kế tiếp.

Nếu một lần chạy fixed-rate kéo dài hơn chu kỳ, các lần chạy tiếp theo không vì thế chạy đồng thời trên cùng một periodic task; chúng có thể bắt đầu muộn hơn nhịp dự kiến. Với fixed-delay, khoảng nghỉ sau khi hoàn tất được giữ theo delay đã cấu hình.

`TimeUnit` xác định đơn vị cho `initialDelay`, `period` hoặc `delay`; nó không thay đổi ngữ nghĩa fixed-rate/fixed-delay.

### Đóng scheduler đúng vòng đời

Scheduler là một `ExecutorService`, nên thành phần sở hữu cần gọi `shutdown()` khi không còn cần lập lịch và chờ kết thúc theo chính sách của ứng dụng. Không tạo scheduler mới cho từng lần schedule nếu có thể tái sử dụng một scheduler có vòng đời phù hợp.

## 11. Duration khác Instant: khoảng thời gian và thời điểm

Một lỗi thiết kế phổ biến là dùng một giá trị thời gian mà không phân biệt nó biểu diễn **khoảng thời gian** hay **thời điểm**.

- **Duration:** một khoảng, ví dụ chờ 5 giây, timeout 200 ms, chu kỳ 1 phút.
- **Instant/time point:** một thời điểm trên dòng thời gian, ví dụ thời điểm tạo bản ghi hoặc thời điểm giao dịch được ghi nhận.

`TimeUnit` phù hợp để biểu diễn đơn vị của duration. Nó không phải kiểu dữ liệu để lưu thời điểm lịch.

Ví dụ, `5000` có thể có nghĩa:

- 5000 mili giây (duration).
- 5000 giây (duration).
- Timestamp 5000 mili giây tính từ epoch (instant được mã hóa theo một quy ước).
- Một con số ID không liên quan thời gian.

Không suy luận ý nghĩa từ kiểu `long`; hãy đặt tên biến và API có đơn vị rõ ràng.

### currentTimeMillis và nanoTime

Java cung cấp hai nguồn thời gian thường gặp:

| API | Mục đích phù hợp | Đặc điểm |
|---|---|---|
| `System.currentTimeMillis()` | Timestamp theo đồng hồ hệ thống, log hoặc trao đổi thời điểm | Có thể thay đổi do đồng hồ hệ thống được điều chỉnh |
| `System.nanoTime()` | Đo thời lượng trôi qua trong cùng tiến trình/JVM | Không biểu diễn ngày giờ; chỉ có ý nghĩa khi lấy hiệu giữa các lần đọc |

Dùng `currentTimeMillis()` khi cần thời điểm theo đồng hồ lịch. Dùng `nanoTime()` khi cần đo thời gian thực sự đã trôi qua hoặc kiểm tra timeout. Không lấy một giá trị `nanoTime()` rồi diễn giải nó thành ngày giờ.

## 12. Tính timeout bằng nanoTime và thời gian còn lại

Nếu một vòng lặp có nhiều lần chờ, không truyền lại toàn bộ timeout ban đầu ở mỗi lần. Làm như vậy có thể khiến tổng thời gian chờ vượt xa giới hạn.

Ví dụ cần chờ một điều kiện tối đa ba giây, có thể dùng mốc bắt đầu và tính thời gian đã trôi qua:

~~~java
long timeoutNanos = TimeUnit.SECONDS.toNanos(3);
long startNanos = System.nanoTime();

while (!conditionSatisfied()) {
    long elapsedNanos = System.nanoTime() - startNanos;
    long remainingNanos = timeoutNanos - elapsedNanos;

    if (remainingNanos <= 0) {
        break;
    }

    TimeUnit.NANOSECONDS.sleep(
        Math.min(
            remainingNanos,
            TimeUnit.MILLISECONDS.toNanos(100)
        )
    );
}
~~~

Ví dụ minh họa nguyên tắc tính thời gian còn lại. Trong code thực tế, nếu điều kiện được đánh thức bởi sự kiện, hãy ưu tiên `Condition.awaitNanos(remainingNanos)` hoặc một API chờ có timeout thay cho polling bằng sleep.

### Vì sao dùng hiệu giữa hai lần nanoTime?

Không nên phụ thuộc vào giá trị tuyệt đối của `System.nanoTime()`. Đồng hồ này có mốc tùy ý; chỉ hiệu giữa hai lần đọc trong cùng JVM mới có ý nghĩa đo thời lượng.

Cách tính:

~~~java
long elapsed = System.nanoTime() - start;
~~~

thường an toàn hơn việc tạo một deadline bằng phép cộng:

~~~java
long deadline = System.nanoTime() + timeoutNanos;
~~~

Phép cộng deadline có thể tràn số nếu timeout rất lớn. Cách so sánh hiệu thời gian được thiết kế để xử lý việc bộ đếm nanoTime quay vòng, miễn là khoảng thời gian đo nhỏ hơn khoảng nửa miền `long` (một giới hạn lớn hơn nhiều so với timeout thông thường).

### Ví dụ với Condition.awaitNanos

`Condition.awaitNanos` trả về ước lượng số nanô giây còn lại khi được đánh thức. Có thể dùng giá trị đó để tiếp tục chờ mà không đặt lại toàn bộ timeout:

~~~java
lock.lock();
try {
    long remaining = TimeUnit.SECONDS.toNanos(3);

    while (!conditionSatisfied() && remaining > 0) {
        remaining = condition.awaitNanos(remaining);
    }

    if (!conditionSatisfied()) {
        handleTimeout();
    }
} finally {
    lock.unlock();
}
~~~

Vòng lặp vẫn cần kiểm tra điều kiện vì có thể thức dậy giả hoặc được đánh thức khi điều kiện không còn đúng. `awaitNanos` hỗ trợ việc quản lý thời gian còn lại theo đồng hồ đơn điệu của API.

## 13. Chọn độ phân giải thời gian phù hợp

Không phải cứ dùng nanô giây là ứng dụng sẽ có độ chính xác nanô giây. Đơn vị biểu diễn và độ phân giải thực tế của đồng hồ/hệ điều hành là hai chuyện khác nhau.

| Đơn vị | Khi thường dùng | Lưu ý |
|---|---|---|
| Ngày/giờ/phút | Lập lịch nghiệp vụ, thời lượng dài | Dễ đọc, ít cần độ phân giải nhỏ |
| Giây | Timeout API, lịch định kỳ thông thường | Phù hợp nhiều cấu hình dịch vụ |
| Mili giây | Chờ I/O, timeout request, đo latency phổ thông | Độ phân giải thực tế phụ thuộc nền tảng |
| Micrô giây | Một số phép đo hoặc giao thức cần đơn vị nhỏ hơn ms | Không bảo đảm scheduler phản hồi chính xác đến µs |
| Nanô giây | Đo thời lượng bằng `nanoTime`, API chờ cần đơn vị nhỏ | Độ chính xác thực tế không đồng nghĩa độ phân giải khai báo |

Nếu một API nhận nanô giây, điều đó có nghĩa nó nhận giá trị timeout theo đơn vị ns; không có nghĩa hệ điều hành sẽ đánh thức luồng đúng từng nanô giây.

Đừng chuyển đổi qua lại giữa các đơn vị nhỏ hơn nếu không cần. Mỗi lần chuyển từ đơn vị nhỏ sang đơn vị lớn có thể loại phần lẻ.

## 14. Những lỗi thường gặp khi dùng TimeUnit

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Truyền nhầm đơn vị vào API | Timeout dài hoặc ngắn hơn dự kiến nhiều lần | Dùng enum `TimeUnit` ngay tại lời gọi |
| Tự nhân `seconds * 1000` | Có thể tràn `long` | Dùng `TimeUnit.SECONDS.toMillis(...)` |
| Đổi ms sang seconds rồi dùng tiếp | Mất phần mili giây | Giữ đơn vị nhỏ đủ cho độ chính xác cần thiết |
| Nghĩ `toSeconds(999 ms)` trả số thập phân | Kết quả là `0` do kiểu `long` | Chọn đơn vị đích nhỏ hơn hoặc dùng kiểu biểu diễn phù hợp |
| Nghĩ `nanoTime()` là timestamp | Giá trị không có mốc epoch | Chỉ dùng hiệu để đo duration |
| Dùng `currentTimeMillis()` đo timeout dài | Đồng hồ hệ thống có thể bị điều chỉnh | Dùng `nanoTime()` để đo thời gian trôi qua |
| Dùng sleep làm đồng bộ | Không tạo quan hệ đồng bộ giữa các luồng | Dùng latch, lock, condition hoặc queue |
| Truyền lại timeout đầy đủ sau mỗi lần thức dậy | Tổng thời gian chờ có thể vượt giới hạn | Tính thời gian còn lại từ một mốc bắt đầu |
| Cho rằng mọi API timeout xử lý 0 giống nhau | Có thể dẫn đến hành vi khác mong đợi | Đọc hợp đồng của API cụ thể |
| Nghĩ đơn vị nanô giây bảo đảm chính xác nanô giây | Hiểu sai khả năng của scheduler và đồng hồ | Phân biệt đơn vị biểu diễn với độ phân giải thực tế |

## 15. Ví dụ thực hành: timeout tổng thể cho một thao tác chờ

Giả sử một thao tác cần đợi dữ liệu xuất hiện. Nó có thể được đánh thức nhiều lần nhưng tổng thời gian chờ không được vượt quá giới hạn. Ta dùng `BlockingQueue.poll` với thời gian còn lại:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class QueueTimeoutDemo {

    static String awaitItem(
            BlockingQueue<String> queue,
            long timeout,
            TimeUnit unit) throws InterruptedException {

        long timeoutNanos = unit.toNanos(timeout);
        long start = System.nanoTime();

        while (true) {
            long elapsed = System.nanoTime() - start;
            long remaining = timeoutNanos - elapsed;

            if (remaining <= 0) {
                return null;
            }

            String item = queue.poll(
                remaining,
                TimeUnit.NANOSECONDS
            );

            if (item != null) {
                return item;
            }

            // poll hết thời gian chờ; vòng lặp kiểm tra lại deadline.
        }
    }
}
~~~

Phương thức nhận timeout cùng đơn vị, đổi sang nanô giây một lần rồi tính thời gian còn lại dựa trên `nanoTime`. `poll` có thể ném `InterruptedException`, được truyền cho caller để caller quyết định chính sách dừng.

Trong ví dụ này, `null` có nghĩa không lấy được phần tử trước khi hết thời gian chờ. Queue không cho phép phần tử `null`, nên kết quả có thể dùng làm tín hiệu timeout. Nếu hệ thống có nhiều trạng thái kết quả hơn, hãy dùng kiểu kết quả riêng để phân biệt timeout, đóng nguồn dữ liệu và các tình huống khác.

Khi `timeout` bằng 0 hoặc âm, phép tính dẫn đến thời gian còn lại không dương và phương thức trả về ngay. Nếu nghiệp vụ cần quy ước khác, hãy xác thực tham số ở đầu phương thức.

## 16. Bài tập tự kiểm tra

### Bài 1 — Chuyển đổi đơn vị

Kết quả của biểu thức sau là bao nhiêu?

~~~java
long value = TimeUnit.SECONDS.convert(
    2750,
    TimeUnit.MILLISECONDS
);
~~~

**Đáp án:** `2`. 2750 ms bằng 2,75 giây; phần lẻ bị loại bỏ khi kết quả là `long` giây.

### Bài 2 — Xác định đơn vị đích

~~~java
long value = TimeUnit.MILLISECONDS.toSeconds(2500);
~~~

**Đáp án:** `2`. Enum đứng trước `toSeconds` là `MILLISECONDS`, nhưng tên phương thức chỉ rõ đơn vị đích là giây.

### Bài 3 — Timeout và độ chính xác

Một lập trình viên gọi `TimeUnit.SECONDS.convert(999, TimeUnit.MILLISECONDS)` rồi nhận `0`. Điều đó có nghĩa thao tác nguồn không tốn thời gian không?

**Đáp án:** Không. Khoảng thời gian là 999 ms, nhỏ hơn một giây; khi chuyển sang `long` giây, phần lẻ bị loại bỏ nên kết quả là 0.

### Bài 4 — Chọn đồng hồ

Một phương thức cần biết đã trôi qua bao lâu kể từ lúc bắt đầu xử lý. Nên dùng `System.currentTimeMillis()` hay `System.nanoTime()`?

**Đáp án:** Dùng `System.nanoTime()` và tính hiệu giữa lần đọc kết thúc với lần đọc bắt đầu. `currentTimeMillis()` phù hợp hơn cho timestamp theo đồng hồ lịch.

### Bài 5 — Phân biệt timeout và duration

`TimeUnit.SECONDS.sleep(5)` có bảo đảm luồng tiếp tục chạy chính xác sau năm giây không?

**Đáp án:** Không. Đây là yêu cầu ngủ theo hợp đồng của thao tác, nhưng thời điểm thực tế được lập lịch chạy lại phụ thuộc hệ điều hành và tải runtime.

### Bài 6 — Timeout tổng thể

Một vòng lặp chờ điều kiện, mỗi lần thức dậy lại gọi `await(5, SECONDS)`. Nếu thức dậy giả ba lần, tổng thời gian có thể vượt năm giây không?

**Đáp án:** Có. Mỗi lần lặp lại đang cấp một timeout đầy đủ mới. Cần ghi nhận thời điểm bắt đầu hoặc thời gian còn lại và giảm timeout sau mỗi lần thức dậy.

### Bài 7 — Bão hòa khi chuyển đổi

Một giá trị thời lượng rất lớn được đổi từ ngày sang nanô giây và kết quả là `Long.MAX_VALUE`. Có thể kết luận thời lượng chính xác bằng giá trị đó không?

**Đáp án:** Không. Đây có thể là kết quả bão hòa vì giá trị thật vượt miền biểu diễn của `long`.

### Bài 8 — Chọn API

Cần chờ một phần tử trong queue tối đa 300 ms, nếu không có thì tiếp tục xử lý timeout. Nên dùng phương thức nào?

**Đáp án:** `queue.poll(300, TimeUnit.MILLISECONDS)`. Phương thức chờ có thời hạn và có thể ném `InterruptedException`, cần được xử lý hoặc truyền tiếp.

## 17. Ghi nhớ khi áp dụng trong Java hiện đại

**`TimeUnit` làm cho đơn vị thời gian trở thành một phần tường minh của lời gọi API.** Enum cung cấp bảy đơn vị từ nanô giây đến ngày, các phương thức `toX` và `convert` để chuyển đổi, cùng các tiện ích chờ như `sleep`, `timedWait` và `timedJoin`. Khi đổi từ đơn vị nhỏ sang lớn, phần lẻ bị loại bỏ; khi kết quả vượt miền `long`, phép chuyển đổi bão hòa thay vì quay vòng.

Dùng `TimeUnit` trực tiếp với `Future`, `BlockingQueue`, `Lock`, `CountDownLatch`, `ExecutorService` và `ScheduledExecutorService`. Phân biệt duration với thời điểm lịch; dùng `System.nanoTime()` để đo thời gian trôi qua và `System.currentTimeMillis()` cho timestamp theo đồng hồ hệ thống. Với timeout tổng thể qua nhiều lần chờ, hãy tính thời gian còn lại từ một mốc bắt đầu thay vì cấp lại toàn bộ timeout. Đơn vị biểu diễn nanô giây không bảo đảm scheduler có độ chính xác nanô giây; luôn thiết kế theo hợp đồng API và độ phân giải thực tế của nền tảng.
