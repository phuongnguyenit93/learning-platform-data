# Đo thời gian trôi qua bằng đồng hồ đơn điệu phù hợp

## Mục tiêu

Ứng dụng cần đo thời gian để đặt timeout, tính latency, giới hạn deadline và quyết định có nên tiếp tục retry hay không. Một lỗi phổ biến là dùng đồng hồ lịch như System.currentTimeMillis() để đo khoảng thời gian. Đồng hồ lịch có thể được điều chỉnh bởi đồng bộ thời gian, quản trị viên hoặc môi trường ảo hóa; do đó phép trừ hai timestamp có thể không phản ánh chính xác thời gian đã trôi qua.

Trong Java, System.nanoTime() là nguồn thời gian phù hợp để đo elapsed time trong một JVM. Giá trị trả về không phải timestamp, không có epoch có ý nghĩa và không dùng để hiển thị ngày giờ. Để ghi timestamp cho log, audit hoặc dữ liệu nghiệp vụ, dùng Instant hoặc wall clock.

Sau bài học, người học có thể:

- Phân biệt wall-clock time và monotonic time.
- Dùng System.nanoTime() để đo elapsed duration.
- Phân biệt độ phân giải, độ chính xác và đơn vị nanosecond.
- Tính timeout và deadline an toàn khi giá trị nanoTime tràn số.
- Giữ một deadline xuyên suốt nhiều tầng xử lý.
- Chuyển đổi Duration và TimeUnit mà không vô tình làm mất timeout.
- Tránh dùng timestamp monotonic qua JVM hoặc máy khác.
- Kiểm thử logic timeout bằng clock/ticker có thể điều khiển.
- Kết hợp timestamp cho quan sát với duration cho latency.

Các ví dụ dùng Java. Timeout API và độ phân giải thực tế phụ thuộc JDK, hệ điều hành, driver và thư viện; luôn kiểm tra contract của API đang sử dụng.

## 1. Hai loại thời gian phục vụ hai mục đích khác nhau

Ứng dụng thường cần hai câu trả lời:

1. Sự kiện xảy ra vào ngày giờ nào?
2. Từ lúc bắt đầu tới lúc kết thúc đã trôi qua bao lâu?

Hai câu hỏi này cần hai loại clock:

| Mục đích | Nguồn thời gian phù hợp | Ví dụ |
| --- | --- | --- |
| Timestamp lịch | Wall clock | Instant.now(), Clock.systemUTC() |
| Đo elapsed time | Monotonic clock | System.nanoTime() |

Wall clock gắn với lịch UTC/epoch. Nó có thể được điều chỉnh để đồng bộ với nguồn thời gian bên ngoài. Monotonic clock cung cấp giá trị tăng theo thời gian để so sánh khoảng cách giữa hai lần đọc trong cùng tiến trình.

Không dùng một clock cho mọi mục đích. Timestamp có ý nghĩa khi lưu trữ và trao đổi; monotonic value có ý nghĩa khi đo thời gian trôi qua trong phạm vi cục bộ.

## 2. Wall clock có thể nhảy hoặc bị điều chỉnh

System.currentTimeMillis() trả về số mili giây kể từ Unix epoch. Instant.now() biểu diễn một thời điểm theo UTC. Cả hai dựa trên system wall clock.

Wall clock có thể thay đổi do:

- NTP điều chỉnh đồng hồ để đồng bộ với nguồn thời gian.
- Quản trị viên thay đổi ngày giờ hệ thống.
- VM hoặc host sửa clock sau suspend/resume.
- Đồng bộ thời gian ban đầu phát hiện clock bị lệch đáng kể.
- Môi trường test thay đổi clock có chủ đích.

Nếu thời gian hệ thống nhảy lùi, phép trừ end - start có thể âm. Nếu nhảy tiến, elapsed duration có thể lớn hơn thời gian thực tế đã trôi qua.

Điều chỉnh múi giờ hoặc DST chủ yếu ảnh hưởng cách hiển thị local date-time; tuy nhiên, thay đổi wall clock vẫn có thể ảnh hưởng timestamp. Khi lưu sự kiện, ưu tiên Instant UTC và chỉ chuyển sang timezone khi hiển thị.

## 3. Monotonic clock và System.nanoTime()

System.nanoTime() trả về giá trị từ một nguồn thời gian có tính đơn điệu, phù hợp để đo thời gian giữa hai lần đọc:

~~~java
long startedAt = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - startedAt;
~~~

Điểm quan trọng:

- Giá trị gốc không đại diện cho thời điểm trong ngày.
- Không chuyển nanoTime thành Instant hoặc ngày giờ.
- Không so sánh nanoTime với currentTimeMillis.
- Dùng hiệu hai lần đọc để lấy elapsed duration.
- Dùng cùng nguồn monotonic clock cho start và end.

JDK không cam kết giá trị nanoTime có origin cố định hoặc có thể diễn giải bên ngoài JVM. Origin có thể tùy ý và khác giữa các lần chạy.

## 4. Vì sao không dùng currentTimeMillis để đo latency?

Ví dụ không phù hợp:

~~~java
long startedAt = System.currentTimeMillis();
doWork();
long elapsedMillis = System.currentTimeMillis() - startedAt;
~~~

Nếu wall clock bị chỉnh trong khi doWork() đang chạy, elapsedMillis có thể sai hoặc âm.

Ví dụ phù hợp:

~~~java
long startedAt = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMillis =
    TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
~~~

Chỉ chuyển sang mili giây khi cần hiển thị hoặc export theo đơn vị đó. Giữ nanosecond trong phép tính nội bộ để tránh mất độ phân giải do chuyển đổi sớm.

## 5. Nanosecond là đơn vị, không phải cam kết độ chính xác

Tên nanoTime() và đơn vị nanosecond không có nghĩa clock chính xác tới từng nanosecond.

Phân biệt:

- **Unit**: đơn vị biểu diễn giá trị, ở đây là nanosecond.
- **Resolution**: bước nhỏ nhất mà clock có thể quan sát hoặc thay đổi.
- **Precision**: độ chi tiết và độ ổn định của phép đo.
- **Accuracy**: mức độ gần với khoảng thời gian thực tế cần đo.

Một hệ thống có thể trả giá trị theo nanosecond nhưng clock chỉ thay đổi theo bước lớn hơn. Độ phân giải phụ thuộc nền tảng. Đừng diễn giải một chênh lệch 1 ns là một phép đo chính xác tuyệt đối.

Đối với latency service, điều quan trọng thường là đo nhất quán, dùng đúng clock và có phân bố đủ mẫu, không phải giả định timer chính xác tuyệt đối tới nanosecond.

## 6. Đo elapsed time an toàn

Mẫu cơ bản:

~~~java
long startedAt = System.nanoTime();
try {
    doWork();
} finally {
    long elapsed = System.nanoTime() - startedAt;
    recordLatency(elapsed, TimeUnit.NANOSECONDS);
}
~~~

Đặt phép đọc kết thúc trong finally nếu cần ghi latency cho cả đường thành công và exception. Nếu recordLatency() có thể ném lỗi, không để lỗi ghi metric che mất exception gốc của công việc; implementation telemetry nên nhẹ và không ném exception vào business path.

Nếu chỉ đo một đoạn code thành công, có thể ghi sau lời gọi. Nhưng phải quyết định rõ metric có bao gồm failure hay không và giữ semantics nhất quán.

## 7. Phép trừ nanoTime và overflow

System.nanoTime() trả về long. Vì giá trị là bộ đếm có thể tràn, không nên kiểm tra elapsed bằng cách so sánh hai giá trị tuyệt đối:

~~~java
// Không dùng cách này
if (System.nanoTime() >= deadline) {
    timeout();
}
~~~

Thay vào đó, tính hiệu:

~~~java
long elapsed = System.nanoTime() - startedAt;
if (elapsed >= timeoutNanos) {
    timeout();
}
~~~

Phép trừ giữa hai lần đọc được thiết kế để dùng đo khoảng thời gian, miễn là khoảng cách cần đo nhỏ hơn khoảng 2^63 nanosecond, xấp xỉ 292 năm.

Với timeout của request, connection hoặc task, giới hạn này lớn hơn rất nhiều thời gian vận hành thực tế. Dùng elapsed subtraction thay vì so sánh trực tiếp giá trị nanoTime.

## 8. Deadline tương đối từ một thời điểm bắt đầu

Một deadline trong process có thể được biểu diễn bằng thời điểm bắt đầu monotonic và một budget:

\[
T_{\text{remaining}} =
T_{\text{budget}} - T_{\text{elapsed}}
\]

Trong đó:

\[
T_{\text{elapsed}} = \text{nanoTime}_{\text{now}} -
\text{nanoTime}_{\text{start}}
\]

Nếu remaining nhỏ hơn hoặc bằng 0, deadline đã hết.

Ví dụ:

~~~java
long startedAt = System.nanoTime();
long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(500);

doFirstStep();

long elapsed = System.nanoTime() - startedAt;
long remaining = timeoutNanos - elapsed;
if (remaining <= 0) {
    throw new TimeoutException("Deadline exceeded");
}

doSecondStep(remaining, TimeUnit.NANOSECONDS);
~~~

Timeout còn lại được tính từ cùng startedAt. Không cấp lại 500 ms cho bước thứ hai, vì như vậy tổng thời gian có thể vượt deadline ban đầu.

## 9. Tạo helper Deadline để chia sẻ budget

Một helper có thể đóng gói phép tính elapsed và remaining:

~~~java
public final class Deadline {
    private final long startedAtNanos;
    private final long budgetNanos;

    private Deadline(long budgetNanos) {
        if (budgetNanos < 0) {
            throw new IllegalArgumentException("negative timeout");
        }
        this.startedAtNanos = System.nanoTime();
        this.budgetNanos = budgetNanos;
    }

    public static Deadline after(Duration timeout) {
        if (timeout.isNegative()) {
            throw new IllegalArgumentException("negative timeout");
        }
        long nanos;
        try {
            nanos = timeout.toNanos();
        } catch (ArithmeticException overflow) {
            nanos = Long.MAX_VALUE;
        }
        return new Deadline(nanos);
    }

    public long remainingNanos() {
        long elapsed = System.nanoTime() - startedAtNanos;
        if (elapsed >= budgetNanos) {
            return 0;
        }
        return budgetNanos - elapsed;
    }

    public boolean isExpired() {
        return remainingNanos() == 0;
    }
}
~~~

Đây là ví dụ tối giản cho timeout không âm. Duration.toNanos() có thể ném ArithmeticException nếu giá trị vượt miền long; ví dụ trên chọn bão hòa về Long.MAX_VALUE. Ứng dụng có thể chọn từ chối timeout quá lớn thay vì bão hòa, miễn là policy được ghi rõ.

Deadline dùng nanoTime chỉ có ý nghĩa trong tiến trình tạo nó. Không serialize startedAtNanos để gửi sang máy khác hoặc lưu bền vững.

## 10. Timeout bằng 0 và timeout âm

Các API Java không có cùng semantics cho timeout bằng 0:

- Một số API hiểu 0 là không chờ.
- Một số API hiểu 0 là chờ vô hạn.
- Một số API từ chối giá trị âm.
- Một số API coi timeout âm như hết hạn ngay.

Ví dụ Socket.setSoTimeout(0) nghĩa là blocking read không có timeout. Vì vậy, nếu remaining duration được chuyển xuống 0 do làm tròn, ứng dụng có thể vô tình biến timeout ngắn thành chờ vô hạn.

Chuẩn hóa policy ở tầng ứng dụng:

- Timeout âm: từ chối cấu hình hoặc xử lý như lỗi.
- Timeout bằng 0: định nghĩa rõ là immediate timeout hay unlimited; tránh mơ hồ.
- Timeout dương: chuyển đổi theo semantics của API đích.

Không truyền trực tiếp giá trị 0 tới mọi API mà không đọc tài liệu.

## 11. Chuyển đổi đơn vị có thể làm mất thời gian còn lại

TimeUnit.NANOSECONDS.toMillis() làm tròn xuống. Ví dụ 900.000 ns chuyển thành 0 ms.

Nếu API đích hiểu 0 là vô hạn, phép chuyển đổi này nguy hiểm. Khi chuyển một timeout dương sang đơn vị lớn hơn, có thể cần làm tròn lên:

~~~java
static long nanosToMillisCeiling(long nanos) {
    if (nanos <= 0) {
        return 0;
    }
    return 1 + ((nanos - 1) / 1_000_000);
}
~~~

Sau khi chuyển đổi, vẫn phải áp dụng giới hạn kiểu dữ liệu của API đích. Nếu API chỉ nhận int milliseconds, giá trị quá lớn cần clamp hoặc từ chối theo policy.

Đừng chuyển đổi qua lại nhiều lần giữa nanos, millis và seconds. Giữ một đơn vị nội bộ thống nhất, thường là nanosecond hoặc Duration, rồi chỉ chuyển ở boundary.

## 12. Đặt timeout cho lock và Future bằng remaining budget

ReentrantLock và Future có API nhận timeout:

~~~java
long remaining = deadline.remainingNanos();
if (remaining <= 0 ||
        !lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Timed out waiting for lock");
}
try {
    updateState();
} finally {
    lock.unlock();
}
~~~

Với Future:

~~~java
long remaining = deadline.remainingNanos();
if (remaining <= 0) {
    throw new TimeoutException("Deadline exceeded");
}
Result result = future.get(remaining, TimeUnit.NANOSECONDS);
~~~

Nếu lock wait đã tiêu thụ 100 ms trong budget 500 ms, Future chỉ còn tối đa 400 ms. Không truyền lại toàn bộ 500 ms cho từng bước.

Timeout của Future.get() chỉ giới hạn thời gian caller chờ. Nó không tự bảo đảm công việc nền dừng lại; cần cancellation và cleanup theo ownership.

## 13. Timeout cho socket và API chỉ nhận milliseconds

Một số API mạng dùng int milliseconds. Cần:

1. Đọc remaining monotonic duration.
2. Nếu hết hạn, dừng trước khi gọi API.
3. Chuyển sang milliseconds bằng cách làm tròn lên.
4. Clamp theo giới hạn kiểu int.
5. Sau khi I/O trả về, kiểm tra lại deadline tổng.

Ví dụ chuyển đổi:

~~~java
static int socketTimeoutMillis(long remainingNanos) {
    if (remainingNanos <= 0) {
        throw new IllegalStateException("deadline expired");
    }
    long millis = 1 + ((remainingNanos - 1) / 1_000_000);
    return (int) Math.min(millis, Integer.MAX_VALUE);
}
~~~

Socket SO_TIMEOUT thường áp dụng cho một lần blocking read, không phải tổng thời gian của toàn bộ response. Nếu response gồm nhiều lần read, phải tính lại remaining và cập nhật timeout trước mỗi lần read nếu API cho phép.

Timeout socket không thay thế deadline end-to-end. Một peer có thể gửi từng byte trước khi mỗi lần read hết timeout nhưng tổng response vẫn kéo dài quá lâu.

## 14. Timeout của từng tầng phải nằm trong deadline tổng

Một request có thể đi qua:

~~~text
HTTP request
    |
    +-- acquire connection
    |
    +-- DNS / connect
    |
    +-- write request
    |
    +-- wait response
    |
    +-- parse body
    |
    +-- retry or fallback
    |
    +-- return response
~~~

Nếu mỗi tầng được cấp timeout riêng 500 ms, tổng request có thể kéo dài nhiều giây. Đặt một deadline tổng rồi truyền remaining budget xuống từng bước.

Ví dụ deadline tổng 800 ms:

| Giai đoạn | Thời gian đã dùng | Budget còn lại |
| --- | ---: | ---: |
| Bắt đầu | 0 ms | 800 ms |
| Chờ pool | 120 ms | 680 ms |
| Connect | 180 ms | 500 ms |
| Gửi request | 40 ms | 460 ms |
| Chờ response | 300 ms | 160 ms |
| Parse | 60 ms | 100 ms |

Mỗi bước dùng phần còn lại, không tự khởi động lại đồng hồ.

## 15. Retry và backoff cũng tiêu thụ deadline

Retry không tạo thêm thời gian ngoài deadline tổng. Thời gian backoff, DNS, connection acquisition và mỗi attempt đều phải trừ vào cùng budget.

Trước khi retry:

1. Kiểm tra deadline còn hiệu lực.
2. Tính backoff dự kiến.
3. Nếu remaining không đủ cho backoff và một attempt hữu ích, dừng retry.
4. Sau backoff, tính lại remaining.
5. Cấp timeout attempt không vượt remaining.

Ví dụ:

~~~java
long remaining = deadline.remainingNanos();
long backoff = computeBackoffNanos(attempt);

if (backoff >= remaining ||
        minimumAttemptBudgetNanos > remaining - backoff) {
    throw new TimeoutException("Insufficient budget for retry");
}

sleepNanos(backoff);
long attemptBudget = deadline.remainingNanos();
callDependency(attemptBudget, TimeUnit.NANOSECONDS);
~~~

Đây là pseudocode; backoff và minimumAttemptBudgetNanos phải không âm. Phép kiểm tra dùng remaining - backoff sau khi xác nhận backoff nhỏ hơn remaining để tránh overflow khi cộng hai budget. sleepNanos cần xử lý interruption và deadline; không dùng sleep để thay thế scheduler hoặc asynchronous delay trong workload có concurrency cao.

## 16. Timeout không đồng nghĩa với hủy công việc

Timeout thường có nghĩa caller không thể tiếp tục chờ trong ngân sách. Nó không tự dừng mọi công việc đang chạy.

Ví dụ:

- Future.get(timeout) hết hạn nhưng task vẫn chạy.
- HTTP client ngừng chờ nhưng socket hoặc request body có thể còn hoạt động nếu cancellation không được gửi.
- Thread bị interrupt nhưng thư viện đang block trong native call có thể không dừng ngay.
- JDBC query timeout phụ thuộc driver và database; transaction vẫn cần cleanup.

Khi deadline hết:

- Ngừng bắt đầu công việc mới.
- Hủy hoặc cancel operation nếu API hỗ trợ.
- Đóng resource do caller sở hữu theo contract.
- Giữ cleanup cho tới khi operation thực sự kết thúc nếu nó vẫn dùng resource.
- Không release buffer/connection khi worker khác còn đang sử dụng.

Cancellation phải tuân thủ ownership. Không force-close resource từ thread khác chỉ vì deadline đã hết nếu API không cho phép.

## 17. Wall-clock timestamp và monotonic duration trong log

Log nên có timestamp để sắp xếp sự kiện giữa hệ thống:

~~~java
Instant eventTime = Instant.now();
long startedAt = System.nanoTime();

try {
    handleRequest();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    logRequest(eventTime, elapsedNanos);
}
~~~

Timestamp cho biết thời điểm theo lịch khi event được ghi nhận. elapsedNanos cho biết khoảng thời gian đo bằng monotonic clock.

Không lưu raw nanoTime như timestamp log. Nếu cần correlation qua nhiều service, dùng trace/span ID và timestamp UTC; mỗi service tự đo duration bằng monotonic clock của nó.

## 18. Không so sánh nanoTime giữa JVM hoặc máy khác

Giá trị nanoTime có origin tùy ý. Không gửi giá trị này qua RPC với giả định máy nhận có cùng origin.

Không làm:

~~~text
Service A sends deadlineNanoTime = 123456789
Service B compares it with System.nanoTime()
~~~

Hai tiến trình có thể có origin khác nhau. So sánh đó không có ý nghĩa.

Các lựa chọn khi truyền deadline qua service:

- Truyền remaining timeout theo protocol và để service nhận tạo monotonic deadline cục bộ.
- Dùng deadline wall-clock UTC khi protocol yêu cầu thời điểm tuyệt đối, đồng thời xử lý clock skew.
- Dùng cơ chế deadline propagation của RPC framework nếu có.
- Caller vẫn giữ deadline gốc và hủy request khi budget của caller hết.

Nếu truyền remaining duration, thời gian mạng giữa lúc gửi và lúc nhận có thể chưa được trừ khỏi budget phía server. Với yêu cầu nghiêm ngặt, trừ một safety margin hoặc dùng protocol có semantics deadline rõ ràng; caller vẫn phải enforce deadline end-to-end.

## 19. Clock skew trong hệ thống phân tán

Wall clock của các máy có thể lệch nhau. Nếu Service A gửi absolute deadline UTC và Service B so với clock của nó:

- Nếu clock B chạy chậm, B có thể nghĩ còn nhiều thời gian hơn thực tế.
- Nếu clock B chạy nhanh, B có thể từ chối quá sớm.
- NTP có thể điều chỉnh clock trong lúc request đang chạy.

Absolute deadline thuận tiện để truyền qua nhiều process nhưng cần chính sách skew. Relative timeout tránh phụ thuộc origin giữa máy nhưng cần xử lý thời gian truyền trên mạng.

Không có phép so sánh raw nanoTime xuyên máy nào giải quyết được clock skew. Chọn protocol propagation phù hợp và luôn để caller gốc có quyền kết thúc request theo deadline của nó.

## 20. CPU time khác elapsed time

Elapsed time đo khoảng thời gian trên đồng hồ, bao gồm:

- Thời gian thread thực thi CPU.
- Thời gian chờ lock.
- Thời gian block I/O.
- Thời gian bị scheduler trì hoãn.
- Thời gian chờ queue hoặc downstream.

CPU time chỉ đo thời gian CPU thực sự được dùng bởi thread/process theo công cụ tương ứng.

Một request elapsed 1 giây nhưng CPU time chỉ 20 ms có thể chủ yếu chờ I/O hoặc lock. Một request elapsed 100 ms và CPU time gần 100 ms có thể CPU-bound.

Đừng dùng CPU time để đặt network timeout. Đừng dùng elapsed time để kết luận một thread tiêu thụ CPU bao nhiêu.

## 21. Scheduler và sleep không bảo đảm thức dậy đúng hạn

Thread.sleep(100) yêu cầu thread tạm ngừng trong khoảng thời gian chỉ định, nhưng thời điểm thực tế thread chạy tiếp phụ thuộc timer resolution và scheduler; thread có thể thức dậy muộn do tải hệ thống.

Tương tự:

- ScheduledExecutorService có thể chạy task muộn khi worker bận.
- Condition.await(timeout) có thể trả về do signal, interrupt hoặc timeout.
- Future.get(timeout) giới hạn thời gian chờ caller, không phải hard real-time guarantee.

Sau khi API trả về, kiểm tra remaining deadline thay vì giả định đã thức đúng thời điểm.

## 22. Đo thời gian trong asynchronous pipeline

Trong pipeline bất đồng bộ, bắt đầu và kết thúc có thể ở các thread khác nhau. System.nanoTime() vẫn dùng được để đo khoảng cách trong cùng JVM:

~~~java
long startedAt = System.nanoTime();

return client.sendAsync(request, handler)
    .whenComplete((response, failure) -> {
        long elapsed = System.nanoTime() - startedAt;
        requestTimer.record(elapsed, TimeUnit.NANOSECONDS);
    });
~~~

Metric trên đo tới lúc future hoàn tất. Nếu cần đo thời gian body được tiêu thụ hoặc stream được đóng, đặt mốc kết thúc tại lifecycle tương ứng.

Không đo thời gian chỉ tới lúc nhận response headers rồi gọi đó là toàn bộ download duration nếu body vẫn đang được đọc.

## 23. Kiểm thử timeout bằng clock có thể điều khiển

Code gọi trực tiếp System.nanoTime() ở mọi nơi sẽ khó kiểm thử timeout chính xác. Có thể bọc monotonic source:

~~~java
@FunctionalInterface
interface Ticker {
    long readNanos();
}

final class TestableDeadline {
    private final Ticker ticker;
    private final long startedAt;
    private final long budgetNanos;

    TestableDeadline(Ticker ticker, long budgetNanos) {
        this.ticker = ticker;
        this.startedAt = ticker.readNanos();
        this.budgetNanos = budgetNanos;
    }

    long remainingNanos() {
        long elapsed = ticker.readNanos() - startedAt;
        return elapsed >= budgetNanos ? 0 : budgetNanos - elapsed;
    }
}
~~~

Trong test, ticker giả có thể tăng theo bước:

~~~java
AtomicLong now = new AtomicLong(0);
Ticker ticker = now::get;

TestableDeadline deadline = new TestableDeadline(ticker, 1_000);
now.addAndGet(400);
assertEquals(600, deadline.remainingNanos());
now.addAndGet(600);
assertEquals(0, deadline.remainingNanos());
~~~

Trong production, dùng implementation gọi System.nanoTime(). Với test, điều khiển ticker giúp kiểm tra biên timeout mà không cần sleep thật.

## 24. Những trường hợp biên cần kiểm thử

Kiểm thử deadline và timeout nên bao gồm:

- Timeout bằng 0.
- Timeout âm.
- Duration rất lớn gây overflow khi chuyển sang nanosecond.
- Remaining nhỏ hơn một millisecond.
- Chuyển đổi sang API dùng milliseconds.
- Clock wall time nhảy tiến hoặc lùi.
- Monotonic ticker đi qua vùng giá trị long wrap-around.
- Lock wait tiêu thụ phần lớn budget.
- Retry backoff không còn đủ budget.
- Future timeout nhưng task vẫn chạy.
- Cancellation và interruption.
- RPC transit time và clock skew.
- Timer được ghi khi code ném exception.

Test wall-clock adjustment không nên dùng để xác nhận nanoTime; hãy tách hai nguồn thời gian trong abstraction để chứng minh duration không phụ thuộc timestamp.

## 25. Quan sát timeout và latency

Metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| request_duration_seconds | Elapsed duration end-to-end |
| dependency_duration_seconds | Elapsed duration của dependency |
| timeout_total | Số timeout |
| deadline_remaining_seconds | Budget còn lại tại một boundary |
| retry_backoff_seconds | Thời gian chờ giữa attempt |
| retry_attempts_total | Số attempt |
| cancellation_total | Số operation bị cancel |
| queue_wait_seconds | Thời gian chờ queue |
| lock_wait_seconds | Thời gian chờ lock |

Dùng histogram cho duration và counter cho sự kiện. Không dùng raw request ID làm metric label. Timestamp trong log/trace dùng UTC; elapsed duration dùng monotonic source.

Đo duration ở đúng boundary. Ví dụ HTTP headers latency, response body consumption và total request duration là ba khoảng khác nhau.

## 26. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng currentTimeMillis để đo elapsed | Clock adjustment làm duration sai | Dùng nanoTime |
| Coi nanoTime là timestamp | Không thể diễn giải ngày giờ | Chỉ dùng hiệu giữa hai lần đọc |
| So sánh trực tiếp now >= deadline | Sai khi long wrap-around | So sánh hiệu/remaining |
| Cấp timeout đầy đủ cho mỗi tầng | Tổng request vượt SLA | Truyền remaining budget |
| Retry không tính backoff | Retry tiếp tục sau deadline | Trừ backoff khỏi budget |
| Chuyển nanos sang millis bằng floor | Timeout dương thành 0 | Làm tròn lên tại API boundary |
| Giả định timeout 0 giống nhau ở mọi API | Có thể vô tình chờ vô hạn | Xác minh semantics từng API |
| Gửi nanoTime qua RPC | Clock origin khác nhau | Truyền relative budget hoặc deadline protocol |
| Coi Future timeout là task đã dừng | Task vẫn giữ tài nguyên | Cancellation và cleanup theo owner |
| Coi nanosecond là accuracy | Kết luận quá mức từ timer resolution | Phân biệt unit, resolution, precision |
| Dùng CPU time làm request timeout | Bỏ qua thời gian chờ | Dùng elapsed duration |
| Dùng sleep để canh deadline chính xác | Scheduler có thể thức muộn | Kiểm tra remaining sau khi thức |

## 27. Checklist đo thời gian đơn điệu

- [ ] Dùng System.nanoTime() cho elapsed duration và timeout trong JVM.
- [ ] Dùng Instant/Clock cho timestamp và dữ liệu lịch.
- [ ] Không trộn wall-clock timestamp với nanoTime.
- [ ] Đo elapsed bằng hiệu hai lần đọc monotonic clock.
- [ ] Không so sánh trực tiếp nanoTime với một giá trị deadline tuyệt đối.
- [ ] Hiểu phép trừ long chỉ an toàn cho khoảng đo nhỏ hơn khoảng 2^63 ns.
- [ ] Giữ một budget/deadline cho toàn request.
- [ ] Tính remaining trước mỗi bước và mỗi retry.
- [ ] Trừ backoff, queue wait và acquisition wait khỏi budget.
- [ ] Chuyển đơn vị tại boundary và tránh làm tròn xuống thành timeout 0.
- [ ] Kiểm tra semantics timeout 0 và giá trị âm của API đích.
- [ ] Xử lý Duration.toNanos() overflow.
- [ ] Không truyền raw nanoTime qua JVM/máy khác.
- [ ] Khi truyền deadline qua RPC, xử lý transit time và clock skew.
- [ ] Phân biệt timeout của caller với cancellation của task.
- [ ] Dùng monotonic clock cho asynchronous duration trong cùng JVM.
- [ ] Đo đúng lifecycle, ví dụ body consumption thay vì chỉ headers.
- [ ] Có ticker/clock abstraction để test deterministic.
- [ ] Ghi timestamp UTC cùng elapsed duration trong log/trace khi cần.
- [ ] Đọc duration histogram cùng timeout, retry và cancellation metrics.

Đo thời gian trôi qua bằng monotonic clock giúp timeout và latency không bị sai lệch khi wall clock được điều chỉnh. Trong Java, dùng System.nanoTime() và phép trừ giữa hai lần đọc; dùng Instant cho timestamp lịch. Tạo một deadline từ budget ban đầu, tính remaining ở mỗi tầng và tính cả thời gian chờ, I/O, backoff và retry. Chú ý overflow của long, Duration conversion và semantics timeout bằng 0 ở API đích. Không truyền raw nanoTime qua máy khác; dùng relative timeout hoặc deadline protocol có xử lý clock skew. Cuối cùng, timeout chỉ giới hạn việc chờ; cancellation và cleanup vẫn phải tuân thủ ownership của task và resource.
