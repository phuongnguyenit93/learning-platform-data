# Giới hạn chính xác của lịch chạy và hệ điều hành

## 1. Lịch chạy đúng hạn không có nghĩa thread bắt đầu đúng từng mili giây

Một ứng dụng có thể yêu cầu chạy tác vụ sau 100 mili giây, lặp lại mỗi giây hoặc bắt đầu vào một thời điểm cụ thể. API lập lịch của Java cho phép khai báo những yêu cầu đó, nhưng **thời điểm task thực sự bắt đầu không được bảo đảm chính xác tuyệt đối**.

`ScheduledExecutorService` quản lý thời điểm một tác vụ đủ điều kiện được thực thi. Khi thời hạn đến, task vẫn cần một worker thread, CPU và cơ hội được hệ điều hành lập lịch. Nếu máy đang tải cao, worker đang bận, JVM đang thực hiện garbage collection hoặc thread bị chặn bởi I/O/monitor, task có thể bắt đầu muộn hơn thời điểm dự kiến.

Vì vậy cần phân biệt:

- **Scheduled time:** thời điểm dự kiến task đủ điều kiện chạy.
- **Start time:** thời điểm worker thực sự bắt đầu thực thi task.
- **Completion time:** thời điểm task hoàn tất.
- **Lateness:** độ trễ giữa thời điểm bắt đầu thực tế và thời điểm dự kiến.
- **Execution duration:** thời gian task chiếm worker để hoàn tất.

Executor chuẩn của Java chạy trên hệ điều hành đa dụng cung cấp cơ chế lập lịch *best-effort*, không phải hệ thống hard real-time có giới hạn worst-case latency được bảo đảm. Bài học này thuộc chương `Lập lịch tác vụ` của module `JAVA_VERSION_JAVA5`. Các API `ScheduledExecutorService`, `ScheduledThreadPoolExecutor`, `System.nanoTime()` và `java.time` vẫn thiết thực trong Java hiện đại.

Sau bài học, bạn có thể:

- Giải thích vì sao delay và period là yêu cầu thời gian, không phải cam kết bắt đầu chính xác.
- Phân biệt `scheduleAtFixedRate` với `scheduleWithFixedDelay`.
- Hiểu ảnh hưởng của hệ điều hành, CPU, GC, JIT, blocking và container quota.
- Dùng đồng hồ monotonic để đo elapsed time và lateness.
- Phân biệt lịch tương đối với lịch theo giờ/ngày trên wall clock.
- Thiết kế tác vụ ngắn, không chặn scheduler thread và có chính sách xử lý trễ.
- Hiểu việc exception, cancellation và shutdown ảnh hưởng đến lịch định kỳ.
- Đo lường độ trễ bằng metrics thay vì giả định task luôn chạy đúng giờ.

## 2. ScheduledExecutorService hứa điều gì?

`ScheduledExecutorService` mở rộng `ExecutorService` và cung cấp các thao tác lập lịch:

~~~java
public interface ScheduledExecutorService {
    ScheduledFuture<?> schedule(
            Runnable command, long delay, TimeUnit unit);

    <V> ScheduledFuture<V> schedule(
            Callable<V> callable, long delay, TimeUnit unit);

    ScheduledFuture<?> scheduleAtFixedRate(
            Runnable command, long initialDelay,
            long period, TimeUnit unit);

    ScheduledFuture<?> scheduleWithFixedDelay(
            Runnable command, long initialDelay,
            long delay, TimeUnit unit);
}
~~~

Ý nghĩa của các phương thức:

| API | Ý nghĩa |
| --- | --- |
| `schedule(Runnable, delay, unit)` | Chạy một lần sau khoảng delay tương đối |
| `schedule(Callable, delay, unit)` | Chạy một lần sau delay và có kết quả qua Future |
| `scheduleAtFixedRate(...)` | Lập lịch định kỳ theo mốc thời gian danh nghĩa cách đều |
| `scheduleWithFixedDelay(...)` | Lập lịch lần tiếp theo sau một khoảng delay tính từ khi lần trước kết thúc |

Các API này cho phép task chạy **không sớm hơn thời điểm đủ điều kiện theo lịch** trong điều kiện triển khai bình thường, nhưng không đặt ra giới hạn trên cho độ trễ bắt đầu. Ví dụ, lịch đặt 10:00:00 không có nghĩa worker chắc chắn bắt đầu đúng 10:00:00.000.

Thời hạn đến chỉ làm task đủ điều kiện được thực thi. Executor vẫn phải chọn worker và worker phải được hệ điều hành cấp CPU. Nếu mọi worker đều đang bận, task có thể phải chờ thêm. Nếu máy bị pause hoặc JVM bị dừng tạm thời, lịch chạy cũng bị ảnh hưởng.

Đừng dùng từ “chính xác” để mô tả thời điểm bắt đầu nếu hệ thống chưa đo và chưa xác định rõ mức sai lệch cho phép. Với đa số ứng dụng doanh nghiệp, điều cần thiết là một **SLO về độ trễ** (ví dụ p99 lateness dưới một ngưỡng trong điều kiện tải xác định), không phải lời hứa thời gian tuyệt đối.

## 3. Fixed-rate và fixed-delay có mục tiêu khác nhau

Hai API định kỳ dễ bị nhầm vì đều nhận một khoảng thời gian. Khác biệt nằm ở mốc tính lần tiếp theo.

### 3.1. scheduleAtFixedRate: bám theo mốc danh nghĩa

Với `scheduleAtFixedRate(task, initialDelay, period, unit)`, các lần thực thi được lên lịch tại những mốc danh nghĩa:

~~~text
Mốc danh nghĩa:
T0 -------- T0 + P -------- T0 + 2P -------- T0 + 3P
 |              |               |               |
 task 1         task 2          task 3          task 4
~~~

Ví dụ period là 5 giây, các mốc dự kiến là T0, T0+5s, T0+10s... Nếu task lần đầu chạy lâu 7 giây, lần kế tiếp đã đến hạn trong lúc lần trước còn chạy. Tuy nhiên, **các lần thực thi của cùng một periodic task không chồng lấn**; lần sau chỉ bắt đầu sau khi lần trước kết thúc. Nó có thể bắt đầu muộn so với mốc danh nghĩa để bắt kịp lịch.

Một periodic task đơn lẻ không chạy đồng thời chính nó trên nhiều worker chỉ vì period ngắn hơn thời gian xử lý. Các lần chạy trước có quan hệ happens-before với các lần chạy sau của cùng periodic task theo hợp đồng ScheduledExecutorService.

### 3.2. scheduleWithFixedDelay: giữ khoảng nghỉ sau mỗi lần chạy

Với `scheduleWithFixedDelay(task, initialDelay, delay, unit)`, khoảng delay được tính từ **khi lần chạy trước kết thúc** đến khi lần tiếp theo bắt đầu:

~~~text
Bắt đầu       Kết thúc        Chờ delay        Bắt đầu lần sau
   |-------------|----------------|----------------|
       task 1          delay             task 2
~~~

Nếu task mất 7 giây và delay là 5 giây, lần tiếp theo bắt đầu sau khoảng 12 giây kể từ lúc task đầu bắt đầu (7 giây thực thi + 5 giây nghỉ), chưa kể độ trễ lập lịch của hệ thống.

### 3.3. Bảng so sánh

| Tiêu chí | Fixed-rate | Fixed-delay |
| --- | --- | --- |
| Mốc tính lần tiếp theo | Mốc danh nghĩa ban đầu + bội số period | Thời điểm hoàn tất lần trước + delay |
| Task chạy lâu hơn period/delay | Lịch fixed-rate có thể bị trễ, không chồng lấn | Khoảng nghỉ bắt đầu sau khi task kết thúc |
| Nhịp thực tế | Cố gắng bám nhịp danh nghĩa | Nhịp bằng thời gian chạy + delay + scheduler lateness |
| Phù hợp | Lấy mẫu định kỳ, phát heartbeat theo nhịp, tác vụ cần nhịp danh nghĩa | Polling cần nghỉ sau mỗi lần xử lý, tác vụ tránh chạy dồn |
| Có bảo đảm bắt đầu chính xác? | Không | Không |

Ví dụ chọn API:

- Đo metric định kỳ mỗi phút theo nhịp danh nghĩa: cân nhắc fixed-rate nếu việc chạy muộn và các lần sau cần bám mốc cũ.
- Poll dịch vụ từ xa, mỗi lần poll có thể tốn thời gian: fixed-delay thường dễ kiểm soát khoảng nghỉ và tránh tạo nhịp gọi dồn.
- Nếu cần thực thi đúng thời điểm lịch dân sự như 09:00 theo múi giờ, phải tính lịch từ wall clock; period 24 giờ không tự thể hiện đầy đủ ngữ nghĩa lịch ngày.

## 4. Ví dụ chạy định kỳ và quan sát thời gian thực tế

Ví dụ sau ghi lại thời điểm bắt đầu và thời lượng thực thi. Nó không khẳng định output sẽ có khoảng cách chính xác một giây; mục đích là quan sát độ trễ và thời gian xử lý.

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class SchedulingObservationDemo {
    public static void main(String[] args) throws Exception {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(1);

        AtomicInteger runNumber = new AtomicInteger();

        Runnable task = () -> {
            int number = runNumber.incrementAndGet();
            long startedAt = System.nanoTime();

            try {
                System.out.printf(
                        "run=%d start=%d thread=%s%n",
                        number,
                        startedAt,
                        Thread.currentThread().getName());

                // Đại diện cho công việc có thời lượng thay đổi.
                TimeUnit.MILLISECONDS.sleep(350);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            } finally {
                long duration = System.nanoTime() - startedAt;
                System.out.printf("run=%d duration=%d ms%n",
                        number, TimeUnit.NANOSECONDS.toMillis(duration));
            }
        };

        ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
                task, 0, 1, TimeUnit.SECONDS);

        try {
            TimeUnit.SECONDS.sleep(5);
        } finally {
            periodic.cancel(false);
            scheduler.shutdown();
            scheduler.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Task ngủ 350 ms chỉ để tạo thời lượng dễ quan sát. Trong ứng dụng thật, công việc có thể mất thời gian khác nhau tùy I/O, lock contention, GC và tải CPU. Không nên dùng sleep như kỹ thuật căn thời gian chính xác cho production.

Nếu thời gian xử lý vượt period, fixed-rate không chạy chồng lấn cùng periodic task. Các lần kế tiếp có thể bắt đầu sát nhau hơn sau khi task trước kết thúc để xử lý độ trễ tích lũy; nếu ứng dụng không muốn hành vi bắt kịp như vậy, cân nhắc fixed-delay hoặc bỏ qua các tick đã lỡ theo chính sách nghiệp vụ riêng.

## 5. Hệ điều hành quyết định khi nào worker thực sự có CPU

Scheduled executor chạy task bằng thread của JVM. Khi một task đã đến hạn, thread thực thi vẫn cần được hệ điều hành lập lịch. Thời điểm bắt đầu chịu ảnh hưởng của nhiều yếu tố:

- **CPU contention:** nhiều thread/process cùng cần CPU khiến worker phải chờ lượt.
- **OS scheduler:** hệ điều hành đa dụng tối ưu thông lượng và độ phản hồi tổng thể, không cam kết deadline cứng cho một Java thread.
- **Thread priority:** ưu tiên thread là gợi ý cho scheduler và phụ thuộc nền tảng; không phải cơ chế deadline hoặc bảo đảm task chạy trước.
- **CPU quota/container throttling:** container có thể bị giới hạn thời gian CPU; khi dùng hết quota trong chu kỳ, tiến trình có thể bị throttled dù host còn CPU.
- **Virtualization và host load:** VM có thể bị deschedule bởi hypervisor hoặc cạnh tranh tài nguyên với workload khác.
- **Power management:** thay đổi tần số CPU, trạng thái tiết kiệm năng lượng và chuyển trạng thái thiết bị có thể ảnh hưởng latency.

Vì thế, cùng một chương trình và cùng period có thể có độ trễ khác nhau giữa máy phát triển, máy ảo, container và production. Tăng thread priority không biến hệ điều hành đa dụng thành bộ lập lịch real-time.

Nếu cần latency thấp và ổn định hơn, phải đo trong môi trường triển khai thực tế, kiểm soát CPU quota và mức tải, giới hạn concurrency, giảm blocking và xác định SLO có thể đạt. Không thể giải quyết tất cả bằng cách giảm period xuống thật nhỏ.

## 6. JVM cũng có thể làm task bắt đầu muộn

Ngay cả khi hệ điều hành có CPU rảnh, JVM có những hoạt động ảnh hưởng đến thời điểm worker tiếp tục chạy:

| Yếu tố JVM | Tác động có thể có |
| --- | --- |
| Garbage collection | Một số pha GC có thể tạm dừng ứng dụng hoặc làm tăng cạnh tranh CPU |
| Safepoint | Thread có thể cần đi đến safepoint để JVM thực hiện một số thao tác quản lý |
| JIT compilation | Biên dịch mã nóng tiêu thụ CPU; giai đoạn warm-up có hiệu năng khác giai đoạn ổn định |
| Class loading/initialization | Lần chạy đầu có thể phát sinh chi phí nạp và khởi tạo class |
| Lock contention | Worker đủ điều kiện chạy nhưng phải đợi monitor hoặc lock do task khác giữ |
| Blocking I/O | Task hoặc worker có thể chờ network, file, database hoặc thao tác blocking |
| CPU/heap pressure | Allocation, paging, memory pressure và GC có thể làm thời gian xử lý biến động |

Không phải mọi lần GC đều dừng toàn bộ ứng dụng; collector hiện đại có nhiều pha concurrent. Tuy vậy, vẫn có thể có pause và các hiệu ứng gián tiếp lên latency. Hãy đo GC pause, allocation rate, safepoint và CPU cùng với lateness của scheduler nếu yêu cầu thời gian quan trọng.

JIT cũng khiến lần chạy đầu và các lần chạy sau có thể khác nhau. Benchmark scheduler ngay sau khi JVM khởi động có thể đo cả class loading và warm-up, không phản ánh latency ổn định. Nếu có SLO thời gian, hãy xác định rõ có tính giai đoạn khởi động vào SLO hay không.

## 7. Delay tương đối không phải lịch theo giờ trên đồng hồ dân sự

Các phương thức của `ScheduledExecutorService` nhận delay/period tương đối. Ví dụ:

~~~java
scheduler.schedule(task, 30, TimeUnit.SECONDS);
~~~

Nghĩa là yêu cầu chạy sau khoảng 30 giây kể từ lúc schedule được chấp nhận, không phải “chạy lúc 14:30 theo giờ địa phương”. Các API delay không tự cung cấp biểu thức lịch như “mỗi ngày lúc 09:00 tại một múi giờ”.

Cần phân biệt hai loại thời gian:

| Loại thời gian | API/khái niệm | Dùng cho |
| --- | --- | --- |
| Elapsed/monotonic time | `System.nanoTime()` | Đo thời lượng, timeout nội bộ, độ trễ tương đối |
| Wall-clock time | `Instant.now()`, `Clock`, `ZonedDateTime` | Thời điểm thực tế, lịch dân sự, timestamp |
| Local calendar time | `LocalDateTime` kết hợp `ZoneId` | Lịch theo giờ địa phương, cần quy tắc múi giờ |

Đồng hồ wall clock có thể được điều chỉnh bởi đồng bộ NTP, quản trị viên hoặc thay đổi cấu hình thời gian. Vì vậy, không nên dùng phép trừ `System.currentTimeMillis()` để đo thời lượng chính xác. `System.nanoTime()` được thiết kế cho đo elapsed time; giá trị của nó không phải timestamp và không có ý nghĩa chuyển trực tiếp sang ngày/giờ.

Javadoc của ScheduledExecutorService cũng lưu ý thời điểm hết delay tương đối không nhất thiết trùng với một thời điểm Date cụ thể do clock drift, đồng bộ đồng hồ và các yếu tố khác.

## 8. Dùng nanoTime để đo lateness và duration

Để đo task bắt đầu muộn bao nhiêu, cần so thời điểm bắt đầu thực tế với deadline monotonic đã tính. Không dùng currentTimeMillis() cho phép đo elapsed vì wall clock có thể nhảy.

Ví dụ minh họa một lịch tick có period cố định:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class SchedulerLatenessDemo {
    public static void main(String[] args) {
        long periodNanos = TimeUnit.SECONDS.toNanos(1);
        long firstDeadline = System.nanoTime() + periodNanos;
        AtomicLong expectedStart = new AtomicLong(firstDeadline);

        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        ScheduledFuture<?> observation = scheduler.scheduleAtFixedRate(() -> {
            long expected = expectedStart.getAndAdd(periodNanos);
            long actual = System.nanoTime();
            long latenessNanos = actual - expected;

            System.out.printf(
                    "lateness=%.3f ms%n",
                    latenessNanos / 1_000_000.0);
        }, 1, 1, TimeUnit.SECONDS);

        try {
            TimeUnit.SECONDS.sleep(5);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            observation.cancel(false);
            scheduler.shutdown();
        }
    }
}
~~~

Ví dụ chỉ minh họa cách đo; trong production cần quản lý shutdown và xử lý sai lệch ban đầu giữa lúc tính firstDeadline và lúc executor nhận lịch. Với khoảng thời gian nhỏ hơn giới hạn nửa miền long, phép trừ các giá trị nanoTime được thiết kế để dùng so sánh elapsed time an toàn qua hiện tượng wrap-around.

Nên thu thập ít nhất:

- **Scheduled deadline:** mốc dự kiến.
- **Actual start:** thời điểm worker bắt đầu.
- **Lateness:** actual start trừ deadline.
- **Execution duration:** thời điểm kết thúc trừ actual start.
- **Missed/overdue ticks:** số mốc lịch đã trôi qua trước khi task được chạy, nếu nghiệp vụ cần biết.
- **Queue delay/active workers:** tình trạng pool tại thời điểm task bị trễ.

Đo cả p50, p95, p99 và maximum trong một khoảng quan sát đủ dài. Average thấp không loại trừ các lần trễ nghiêm trọng. Không log từng tick ở tần suất cao nếu logging tự tạo thêm tải; ưu tiên metrics hoặc sampling.

## 9. Lịch theo ngày/giờ cần java.time và múi giờ rõ ràng

Nếu nghiệp vụ yêu cầu “mỗi ngày lúc 09:00 theo giờ địa phương”, không nên đơn giản đặt period 24 giờ rồi giả định nó luôn tương đương một ngày lịch. Ngày dân sự có thể dài/ngắn khác 24 giờ khi quy tắc múi giờ đổi theo DST; một số địa phương có giờ không tồn tại hoặc lặp lại khi chuyển DST.

Hãy mô tả lịch bằng `ZonedDateTime`, `ZoneId` và quy tắc xử lý giờ trùng/giờ thiếu. Sau khi xác định instant kế tiếp, chuyển khoảng cách đến instant đó thành delay tương đối rồi schedule. Sau mỗi lần chạy, tính lại lần kế tiếp để thích ứng với thay đổi wall clock và quy tắc lịch.

Ví dụ tính khoảng delay đến 09:00 ngày kế tiếp:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class NextDailyRun {
    static Duration delayUntilNextRun(Instant now, ZoneId zone) {
        ZonedDateTime current = now.atZone(zone);
        ZonedDateTime next = current.toLocalDate()
                .plusDays(1)
                .atTime(LocalTime.of(9, 0))
                .atZone(zone);

        return Duration.between(now, next.toInstant());
    }
}
~~~

Đoạn code minh họa quy tắc chọn lần chạy 09:00 vào ngày lịch tiếp theo. Khi thiết kế hệ thống đa múi giờ, cần quyết định rõ xử lý trường hợp giờ 09:00 rơi vào khoảng DST bất thường (nếu zone có quy tắc đó), giờ bị lặp, ngày nghỉ và thời điểm thay đổi cấu hình. `ZonedDateTime` áp dụng quy tắc của `ZoneRules`; nghiệp vụ vẫn cần xác định lựa chọn mong muốn khi giờ địa phương bị thiếu hoặc trùng.

Không nên lưu duy nhất “09:00” mà không lưu `ZoneId` nếu tác vụ phải chạy nhất quán ở một khu vực. Cũng cần quyết định lịch bám theo wall clock hiện tại hay theo instant đã chốt. Nếu đồng hồ hệ thống được chỉnh sau khi đã tính delay, scheduled delay đang chờ không tự biến thành lịch calendar có khả năng tự tính lại.

Với lịch nghiệp vụ phức tạp, cân nhắc một scheduler chuyên dụng có lưu lịch và khả năng phục hồi sau restart. `ScheduledExecutorService` là công cụ lập lịch trong tiến trình; nó không phải durable scheduler, cron service hay hệ thống phân tán bảo đảm exactly-once.

## 10. Task dài hoặc blocking làm giảm độ chính xác của scheduler

`ScheduledThreadPoolExecutor` dùng một nhóm worker để thực hiện các task đã đến hạn. Nếu mọi worker đều bị chiếm bởi task dài hoặc blocking, task khác dù đã đến hạn vẫn phải chờ.

Ví dụ, một scheduler chỉ có một worker:

~~~java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);

scheduler.scheduleAtFixedRate(
        () -> callSlowRemoteService(),
        0, 1, TimeUnit.SECONDS);

scheduler.schedule(
        () -> refreshLocalStatus(),
        2, TimeUnit.SECONDS);
~~~

Nếu `callSlowRemoteService()` mất 10 giây, task refresh ở giây thứ hai không thể bắt đầu trên worker duy nhất. Deadline đã đến nhưng worker chưa sẵn sàng.

Một thiết kế thường tốt hơn là để scheduler thực hiện **công việc kích hoạt ngắn**, sau đó giao phần xử lý nặng cho executor khác:

~~~java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);

ExecutorService workers =
        Executors.newFixedThreadPool(4);

scheduler.scheduleAtFixedRate(
        () -> workers.execute(this::performSlowWork),
        0, 1, TimeUnit.SECONDS);
~~~

Tuy nhiên, ví dụ này có thể tạo backlog không giới hạn ở workers nếu công việc chậm hơn nhịp phát. Tách scheduler và worker không tự tạo backpressure. Cần giới hạn số công việc đang chạy/chờ bằng bounded queue, semaphore, cờ chống overlap hoặc chính sách bỏ tick.

Nếu nghiệp vụ không cho phép hai lần xử lý chồng nhau, có thể dùng fixed-delay trực tiếp hoặc kiểm soát một cờ/permit. Nếu muốn bỏ qua tick khi lần trước chưa xong, hãy mô tả chính sách đó rõ ràng thay vì âm thầm enqueue mọi tick.

## 11. Số worker và queue của ScheduledThreadPoolExecutor

`Executors.newScheduledThreadPool(n)` tạo scheduler có số core worker cấu hình được. Trong `ScheduledThreadPoolExecutor`:

- `corePoolSize` là số worker cốt lõi để thực thi task.
- Work queue là delayed queue nội bộ, giữ các task cho đến khi đủ hạn.
- `maximumPoolSize` không phải cách điều chỉnh concurrency hữu ích cho implementation này; pool hoạt động như một pool có kích thước core cố định.
- Queue delayed không có capacity hữu hạn do constructor chuẩn cung cấp; lượng task schedule quá lớn có thể giữ nhiều object và tiêu thụ bộ nhớ.
- Task cùng thời điểm kích hoạt được xử lý theo quy tắc queue của implementation; không nên dựa vào thứ tự hoàn tất của các task độc lập.

Vì queue delay không phải bounded work queue thông thường, hãy kiểm soát số lịch được đăng ký và hủy lịch khi không còn cần thiết. Nếu một ứng dụng tạo lịch mới cho từng request rồi quên hủy, các delayed task có thể giữ tham chiếu đến object và context lâu hơn dự kiến.

Đừng tăng `maximumPoolSize` với kỳ vọng ScheduledThreadPoolExecutor sẽ tự mở rộng như ThreadPoolExecutor với ArrayBlockingQueue. Muốn tăng khả năng chạy song song, cấu hình core pool size phù hợp hoặc tách loại công việc sang executor riêng; đồng thời đo contention và chi phí CPU.

## 12. Exception có thể chấm dứt lịch định kỳ

Một periodic task được lập lịch bằng fixed-rate hoặc fixed-delay sẽ không tiếp tục các lần chạy sau nếu một lần thực thi kết thúc bằng exception. `ScheduledFuture` của task đó chuyển sang trạng thái hoàn tất bất thường; các lần chạy định kỳ tiếp theo bị suppressed.

~~~java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(() -> {
    updateMetrics(); // Nếu ném exception thoát ra, chu kỳ sau bị dừng.
}, 0, 10, TimeUnit.SECONDS);
~~~

Nếu lỗi có thể phục hồi và nghiệp vụ yêu cầu tiếp tục lịch, hãy xử lý exception bên trong task với logging/metrics và chính sách retry có giới hạn:

~~~java
Runnable guardedTask = () -> {
    try {
        updateMetrics();
    } catch (RecoverableException e) {
        recordFailure(e);
        // Có thể để lần lịch tiếp theo thử lại theo chính sách.
    }
};
~~~

Không bắt `Throwable` rồi bỏ qua. Lỗi nghiêm trọng như `OutOfMemoryError` không nên bị che giấu để cố tiếp tục chạy scheduler. Cần phân loại lỗi có thể phục hồi, lỗi cấu hình và lỗi nghiêm trọng; nếu retry, tránh retry dồn dập hoặc tạo hiệu ứng phụ lặp.

Có thể kiểm tra `future.isDone()` và gọi `get()` sau khi periodic task dừng để quan sát exception. Với periodic Future, `get()` không trả về bình thường sau từng lần chạy; nó chờ đến khi lịch bị hủy hoặc kết thúc bất thường.

## 13. Cancellation, shutdown và chính sách task đã lên lịch

`ScheduledFuture.cancel(...)` hủy lịch tương lai và có thể yêu cầu interrupt lần chạy hiện tại nếu dùng `true`. Nó không rollback side effect đã xảy ra và không bảo đảm task đang chạy dừng ngay.

~~~java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
        this::refresh,
        0, 30, TimeUnit.SECONDS);

// Không tiếp tục các lần chạy định kỳ:
periodic.cancel(false);
~~~

`ScheduledThreadPoolExecutor` còn có chính sách xử lý task sau shutdown:

| Chính sách | Mặc định của ScheduledThreadPoolExecutor | Ý nghĩa |
| --- | --- | --- |
| `executeExistingDelayedTasksAfterShutdownPolicy` | `true` | Delayed one-shot task đã lên lịch có thể tiếp tục sau shutdown |
| `continueExistingPeriodicTasksAfterShutdownPolicy` | `false` | Periodic task không tiếp tục sau shutdown |

Nếu yêu cầu ứng dụng muốn shutdown thì bỏ các delayed task chưa đến hạn, có thể cấu hình `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`. Nếu cần tiếp tục periodic task qua shutdown theo một quy trình đặc biệt, phải chủ động bật policy tương ứng và hiểu vòng đời executor. Không dựa vào mặc định nếu hợp đồng shutdown của ứng dụng cần hành vi khác.

`shutdown()` ngừng nhận task mới; `shutdownNow()` yêu cầu interrupt worker và trả các task chưa bắt đầu. Với ScheduledThreadPoolExecutor, hãy quản lý Future của các lịch đã tạo, cancel chúng khi chủ sở hữu không còn cần và chờ termination có giới hạn. Scheduler trong tiến trình không tự lưu lịch qua lần JVM restart.

## 14. Vì sao Thread.sleep không phải scheduler chính xác?

`Thread.sleep(duration)` chỉ yêu cầu thread hiện tại tạm ngừng ít nhất khoảng thời gian chỉ định theo ngữ nghĩa API. Khi thời gian ngủ kết thúc, thread vẫn cần được hệ điều hành lập lịch lại. Vì vậy, sleep cũng không bảo đảm thread tiếp tục đúng mili giây mong muốn.

Vòng lặp kiểu:

~~~java
while (running) {
    doWork();
    Thread.sleep(1_000);
}
~~~

thực tế tạo nhịp bằng **thời gian chạy của doWork cộng thời gian sleep**. Nếu công việc mất 200 ms, chu kỳ bắt đầu có thể khoảng 1.2 giây cộng scheduler latency, chứ không phải đúng một giây. Nếu cần bám mốc định kỳ, hãy dùng `scheduleAtFixedRate`; nếu cần khoảng nghỉ sau xử lý, dùng `scheduleWithFixedDelay`.

Cũng không nên dùng busy-wait để chờ đến deadline bằng cách liên tục đọc `nanoTime()`: cách đó tiêu thụ CPU, gây contention và vẫn không bảo đảm OS sẽ chạy thread đúng thời điểm. Scheduler giúp quản lý thời hạn mà không bắt ứng dụng tự quay vòng tiêu tốn CPU.

## 15. Đo và cải thiện độ trễ trong production

Nếu tác vụ có yêu cầu thời gian, hãy định nghĩa chỉ số đo trước:

| Chỉ số | Cách hiểu |
| --- | --- |
| Schedule-to-start latency | Thời gian từ deadline đến lúc task thực sự bắt đầu |
| Execution duration | Thời gian task chạy |
| End-to-end latency | Thời gian từ lúc yêu cầu được tạo đến khi xử lý hoàn tất |
| Missed deadline count | Số lần vượt ngưỡng trễ do nghiệp vụ đặt |
| Queue/backlog | Số task đang chờ hoặc số lịch bị dồn |
| Active worker count | Số worker đang thực thi |
| Rejection/cancellation count | Số task bị từ chối hoặc hủy |

Các biện pháp cải thiện:

1. Giữ task trên scheduler ngắn; chuyển I/O dài sang executor chuyên trách.
2. Đặt giới hạn concurrency và backlog, tránh enqueue không giới hạn.
3. Tránh lock contention và không giữ monitor lâu trong task định kỳ.
4. Theo dõi GC pause, safepoint, CPU utilization, CPU throttling và thread contention.
5. Dùng `nanoTime()` để đo elapsed/lateness; dùng `Instant`/`ZonedDateTime` cho thời gian lịch.
6. Xác định rõ cách xử lý tick bị lỡ: chạy bù, gộp, bỏ qua hay chỉ chạy trạng thái mới nhất.
7. Đặt timeout cho I/O và cancellation hợp tác để worker không bị giữ vô hạn.
8. Tách scheduler theo nhóm công việc có yêu cầu latency khác nhau.
9. Đo percentile trong môi trường production tương tự tải thật.
10. Đặt SLO thực tế thay vì hứa “đúng từng mili giây”.

Nếu tác vụ điều khiển thiết bị, giao dịch tài chính hoặc phát lệnh có deadline nghiêm ngặt, cần đánh giá toàn bộ đường đi từ scheduler, mạng, hệ điều hành, thiết bị đến xác nhận hoàn tất. Một Java timer chỉ là một thành phần trong chuỗi đó.

## 16. Bài tập tình huống

Một dịch vụ cần cập nhật trạng thái cache mỗi 5 giây. Mỗi lần cập nhật mất từ 1 đến 8 giây tùy tải. Nhóm phát triển chọn:

~~~java
scheduler.scheduleAtFixedRate(
        this::refreshCache, 0, 5, TimeUnit.SECONDS);
~~~

**Câu hỏi:**

1. Nếu một lần refresh mất 8 giây, lần kế tiếp có bắt đầu đồng thời trên worker khác không?
2. Khi lần trước kết thúc, lịch fixed-rate có thể bắt đầu lần kế tiếp muộn so với mốc danh nghĩa không?
3. Nếu muốn nghỉ 5 giây sau khi mỗi lần refresh hoàn tất, nên chọn API nào?
4. Nếu mọi worker scheduler đều bị chặn bởi I/O, task khác đã đến hạn có bắt đầu đúng giờ không?
5. Dùng `System.currentTimeMillis()` hay `System.nanoTime()` để đo lateness?
6. Nếu refresh ném exception thoát khỏi Runnable, các lần định kỳ tiếp theo có tiếp tục không?
7. Nếu chuyển công việc I/O sang worker executor khác, cần kiểm soát vấn đề gì để tránh backlog?

### Đáp án định hướng

1. Không. Các lần thực thi của cùng periodic task không chồng lấn.
2. Có. Mốc danh nghĩa đã đến trong lúc lần trước chạy; lần kế tiếp có thể bắt đầu muộn sau khi worker sẵn sàng.
3. `scheduleWithFixedDelay(...)`.
4. Không có bảo đảm. Task đủ hạn vẫn phải chờ worker và CPU.
5. Dùng `System.nanoTime()` để đo khoảng thời gian/lateness.
6. Không. Exception thoát ra làm periodic execution kết thúc bất thường và các lần sau bị suppressed.
7. Giới hạn số task đang chạy/chờ, xác định chính sách bỏ tick hoặc gộp tick, và tránh tạo backlog không giới hạn.

## 17. Checklist thiết kế lịch chạy

Trước khi triển khai scheduler, hãy trả lời:

1. **Loại lịch:** Chạy một lần, fixed-rate, fixed-delay hay theo giờ lịch?
2. **Định nghĩa deadline:** Mốc dự kiến là relative delay hay thời gian dân sự có múi giờ?
3. **Độ trễ chấp nhận:** p95/p99/max lateness được phép là bao nhiêu?
4. **Thời lượng task:** Task có thể lâu hơn period không? Nếu có, xử lý tick bị lỡ thế nào?
5. **Không overlap:** Có cần bảo đảm một lần chạy kết thúc trước lần sau không?
6. **Worker capacity:** Scheduler có đủ worker cho các nhóm task khác nhau không?
7. **Blocking:** Task có I/O hoặc chờ lock lâu không? Có nên chuyển phần nặng sang worker pool khác?
8. **Backpressure:** Queue/backlog có giới hạn không? Khi quá tải sẽ bỏ, gộp hay từ chối?
9. **Clock:** Dùng nanoTime cho elapsed time và java.time cho calendar time chưa?
10. **Failure:** Exception có thể làm lịch định kỳ dừng; ai giám sát và khởi động lại?
11. **Lifecycle:** Future có được cancel và executor có được shutdown đúng lúc?
12. **Observability:** Có metrics lateness, duration, queue, worker, rejection và missed deadline không?
13. **Môi trường:** Đã đo dưới CPU quota, GC, tải mạng và cấu hình production thực tế chưa?
14. **Giới hạn bảo đảm:** Hợp đồng có nói rõ scheduler là best-effort thay vì hard real-time không?

`ScheduledExecutorService` giúp mô tả thời điểm và nhịp chạy một cách rõ ràng, nhưng không điều khiển độc quyền CPU hay scheduler của hệ điều hành. Fixed-rate bám mốc danh nghĩa; fixed-delay tính khoảng nghỉ sau khi lần trước kết thúc. Cả hai đều chịu độ trễ do worker, OS, JVM, GC, JIT, I/O và tải hệ thống. Khi cần lịch đáng tin cậy, hãy chọn đúng loại thời gian, đo lateness bằng đồng hồ monotonic, giữ scheduler task ngắn, kiểm soát backlog và định nghĩa cách xử lý tick bị lỡ. Đây là cách dùng API lập lịch Java hiện đại với kỳ vọng thực tế và có thể vận hành.
