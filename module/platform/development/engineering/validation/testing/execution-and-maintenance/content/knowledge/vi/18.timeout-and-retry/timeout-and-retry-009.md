# Đặt ngân sách thực thi để test treo không giữ tài nguyên vô hạn

Một test bị treo có thể giữ thread, connection database, browser, container, port và worker CI mà không tạo ra tiến triển. Nếu chỉ dựa vào timeout của từng HTTP request, một deadlock trong test code hoặc một future không bao giờ hoàn tất vẫn có thể chiếm runner vô hạn. Nếu chỉ đặt timeout ở cấp CI job, toàn bộ suite có thể bị dừng mà không biết test nào gây ra sự cố và không còn thời gian thu thập bằng chứng.

Ngân sách thực thi cần được đặt theo nhiều lớp: từng thao tác, từng test, test class/suite, worker process và CI job. Mỗi lớp có giới hạn thời gian, tài nguyên và cách dừng riêng. Khi một lớp hết ngân sách, lớp đó phải hủy công việc con, giải phóng tài nguyên trong thời gian cleanup có giới hạn và cung cấp diagnostics trước khi process bị buộc kết thúc.

## 1. Ngân sách thực thi là gì?

Ngân sách thực thi (execution budget) là giới hạn được xác định trước cho thời gian và tài nguyên mà một đơn vị kiểm thử được phép sử dụng. Ngân sách giúp test runner biết khi nào phải dừng chờ, khi nào cần hủy tác vụ và khi nào phải kết thúc process bị treo.

Một ngân sách đầy đủ thường bao gồm:

- **Thời gian:** timeout cho thao tác, test method, class/suite, worker và CI job.
- **CPU:** giới hạn concurrency, số worker và thời gian CPU có thể tiêu thụ.
- **Memory:** heap/process/container memory và ngưỡng xử lý khi gần cạn.
- **Thread/task:** số thread, executor queue và tác vụ nền được phép tồn tại.
- **Network:** connection pool, socket, port và thời gian chờ network.
- **Database:** connection pool, transaction lifetime, lock wait và query timeout.
- **Storage:** dung lượng temp file, browser profile, report và artifact.
- **Cleanup:** thời gian dành cho đóng resource, lưu evidence và thu hồi môi trường.

Timeout chỉ là một phần của ngân sách. Một test hoàn tất trong 10 giây nhưng để lại 500 connection hoặc hàng gigabyte file tạm vẫn có thể làm hỏng các test chạy sau.

## 2. Đặt ngân sách theo nhiều lớp

Một test suite có nhiều cấp thực thi. Timeout ở cấp thấp cần đủ ngắn để lỗi được khoanh vùng; timeout cấp cao cần đủ lớn để setup, chạy test, thu thập evidence và cleanup.

```text
CI job deadline
  |
  +-- Provision / setup budget
  |
  +-- Test worker process budget
  |     |
  |     +-- Test suite / class budget
  |     |      |
  |     |      +-- Test method budget
  |     |      |      |
  |     |      |      +-- HTTP / DB / browser operation timeout
  |     |      |      +-- Condition-wait deadline
  |     |      |
  |     |      +-- Per-test cleanup budget
  |     |
  |     +-- Worker shutdown / diagnostics budget
  |
  +-- Final evidence upload and environment cleanup
```

Ví dụ ngân sách minh họa cho một test job:

| Lớp | Ngân sách ví dụ | Mục đích |
|---|---:|---|
| Một HTTP call | 5 giây | Giới hạn một lần gọi service. |
| Một condition wait | 20 giây | Chờ job hoặc event hoàn tất. |
| Một test method | 35 giây | Bao gồm setup, action, wait, assertion và teardown. |
| Một test class | 3 phút | Ngăn class có nhiều test giữ worker quá lâu. |
| Một worker process | 12 phút | Giới hạn process test và các tài nguyên nó sở hữu. |
| CI job | 20 phút | Bao gồm provision, tất cả worker, report và cleanup. |

Các con số chỉ để minh họa. Timeout thực tế phải dựa trên latency bình thường, SLA/SLO, độ biến thiên trong CI, số lượng test, mức concurrency và thời gian cleanup.

### 2.1. Quan hệ giữa các deadline

Một cấu hình hợp lý thường bảo đảm:

\[
T_{operation} \leq T_{test} < T_{worker} < T_{job}
\]

Trong đó `T_operation` là timeout của một operation; `T_test` là deadline test; `T_worker` là deadline process/worker; `T_job` là deadline CI job. Với condition wait, deadline phải nằm trong ngân sách test và timeout của từng request poll phải nằm trong thời gian condition wait còn lại.

Không chỉ cộng timeout của các test để suy ra CI job timeout nếu suite chạy song song. Thời gian wall-clock phụ thuộc số worker, contention, setup, retry và tài nguyên chung. Hãy đo thời gian suite thực tế trong cấu hình concurrency dự kiến rồi thêm phần dự phòng cho evidence và cleanup.

### 2.2. Dành riêng thời gian cleanup

Không cho test dùng hết toàn bộ deadline của worker. Nếu test method được phép chạy 30 giây và test runner timeout cũng là 30 giây, runner có thể kết thúc process trước khi `@AfterEach` hoặc fixture teardown kịp đóng browser, connection và container.

Thiết kế ngân sách theo dạng:

\[
T_{test} = T_{work} + T_{diagnostics} + T_{cleanup}
\]

Ví dụ, trong 35 giây có thể dành tối đa 27 giây cho công việc chính, 3 giây thu thập diagnostics và 5 giây cleanup. Đây là ngân sách nội bộ; timeout cứng của worker phải lớn hơn để có thể thực hiện các bước cuối.

## 3. Soft timeout và hard timeout

Phân biệt hai kiểu giới hạn:

- **Soft timeout:** báo rằng công việc đã vượt thời gian dự kiến, yêu cầu dừng hoặc phát interrupt/cancellation, đồng thời cho phép cleanup.
- **Hard timeout:** giới hạn cuối cùng; khi hết thời gian, runner hoặc hệ điều hành buộc kết thúc thread/process/container.

Soft timeout hữu ích khi code có thể hợp tác dừng. Hard timeout cần thiết khi code bị deadlock, bỏ qua interrupt hoặc kẹt trong native call. Không nên dùng hard kill ngay khi vừa vượt thời gian vì sẽ mất report, thread dump và cleanup.

```text
Test bắt đầu
   |
   v
Đang chạy trong work budget
   |
   | Soft deadline hết
   v
Yêu cầu cancellation / interrupt
   |
   +--> Công việc dừng và cleanup hoàn tất --> Ghi kết quả timeout
   |
   +--> Không dừng trong grace period
              |
              v
       Thu thập thread dump / log
              |
              v
       Hard deadline hết
              |
              v
       Kết thúc worker process/container
```

Soft timeout không bảo đảm công việc đã dừng. Hard timeout không bảo đảm cleanup code đã chạy. Hệ thống cần cả hai cùng một quy trình thu hồi tài nguyên bên ngoài process.

## 4. Timeout của thread không giống timeout của process

Trong Java, interrupt là cơ chế yêu cầu thread dừng, không phải lệnh cưỡng chế kết thúc thread. Một thread chỉ dừng nhanh nếu code đang chờ ở API hỗ trợ interrupt hoặc thường xuyên kiểm tra interrupt status.

Ví dụ công việc hợp tác với cancellation:

```java
void processItems(List<Item> items) throws InterruptedException {
    for (Item item : items) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Test work was cancelled");
        }
        process(item);
    }
}
```

Nếu `process(item)` gọi thư viện bị treo và không phản hồi interrupt, vòng lặp không thể tự dừng. `Future.cancel(true)` cũng chỉ gửi interrupt tới thread đang chạy; nó không cưỡng chế kết thúc code không hợp tác.

### 4.1. Dùng Future với timeout có giới hạn

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

void runWithBudget() throws ExecutionException, InterruptedException {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Future<Result> future = executor.submit(this::runOperation);

    try {
        Result result = future.get(5, TimeUnit.SECONDS);
        verify(result);
    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new AssertionError("Operation exceeded 5 seconds", timeout);
    } finally {
        executor.shutdownNow();
        try {
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                // Worker vẫn còn sống; ghi diagnostics và để process-level
                // watchdog xử lý nếu nó không thể kết thúc an toàn.
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
```

Đoạn code minh họa timeout của `Future`, không phải hard kill. Nếu task bỏ qua interrupt, executor có thể không kết thúc. Trong test runner, executor phải thuộc fixture và được theo dõi; không tạo thread pool mới cho mỗi lần retry mà không có cơ chế thu hồi.

### 4.2. Không dùng Thread.stop()

Không dùng `Thread.stop()` để kết thúc test treo. Cách này không an toàn vì có thể dừng thread giữa lúc đang cập nhật object hoặc giữ lock, làm trạng thái process không nhất quán. Dùng cancellation hợp tác; nếu không thể kiểm soát, cô lập công việc trong process riêng và kết thúc process đó khi hết hard deadline.

### 4.3. `assertTimeoutPreemptively` và ThreadLocal

JUnit có `assertTimeout` và `assertTimeoutPreemptively`. Preemptive timeout chạy executable trên thread khác để có thể trả timeout trước khi executable kết thúc. Điều này có thể làm thay đổi ngữ cảnh `ThreadLocal`, transaction context, security context hoặc framework request context.

Với test Spring/JPA hoặc code dựa vào transaction gắn với thread, cần hiểu tác động trước khi dùng preemptive timeout. `@Timeout` hoặc assertion timeout không thay thế process watchdog nếu code không phản hồi interrupt.

## 5. Đặt timeout cho test method và lifecycle

JUnit Jupiter hỗ trợ `@Timeout` ở cấp method hoặc class:

```java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class PaymentFlowTest {
    @Test
    @Timeout(value = 20, unit = TimeUnit.SECONDS)
    void completesPaymentFlow() {
        // Arrange, act and assert.
    }
}
```

Có thể cấu hình timeout mặc định theo loại test qua JUnit configuration parameters. Test có nhu cầu đặc biệt có thể override có kiểm soát. Không đặt timeout mặc định quá thấp khiến test hợp lệ trong CI thường xuyên bị dừng.

### 5.1. Timeout không tự cleanup mọi tài nguyên

Khi timeout xảy ra, runner có thể interrupt test thread. Tuy nhiên, cleanup chỉ chạy đúng nếu fixture/framework còn kiểm soát được luồng và teardown không bị kẹt. Một teardown cũng cần timeout riêng hoặc được bảo vệ bởi process-level deadline.

Các resource cần đăng ký ngay khi được tạo:

- Browser context và WebDriver session.
- HTTP response body và streaming response.
- JDBC connection, transaction và statement.
- Executor, scheduled task và background thread.
- Container, temporary directory, file handle và port lease.
- Queue subscription, message consumer và webhook receiver.

Đăng ký cleanup ngay sau khi cấp phát thành công giúp giảm rủi ro bỏ sót nếu bước setup tiếp theo thất bại.

### 5.2. Teardown phải có giới hạn

Không để `@AfterEach` chờ vô hạn khi đóng browser, dừng container hoặc chờ thread. Mỗi thao tác cleanup cần timeout phù hợp. Nếu cleanup không hoàn tất, ghi resource ID và chuyển cho worker/job cleanup bên ngoài process.

## 6. Timeout ở cấp test suite và worker process

Một test method có thể dừng nhưng worker process vẫn giữ thread nền hoặc native resource. Worker process cần deadline riêng để bảo vệ suite và cho phép runner thu hồi toàn bộ tài nguyên thuộc process.

### 6.1. Fork process để cô lập test

Chạy test trong JVM fork riêng giúp process-level watchdog có thể kết thúc toàn bộ JVM nếu thread bị treo. Điều này cũng giới hạn static state, system property và singleton trong vòng đời process.

Trade-off là startup JVM, warm-up framework và cấp phát container/browser có thể tốn thời gian hơn. Có thể tái sử dụng fork cho một nhóm test rồi recycle sau số class nhất định, nhưng cần đo thời gian và rủi ro state leakage.

### 6.2. Maven Surefire/Failsafe

Maven Surefire/Failsafe có cấu hình quản lý forked JVM và timeout cho process theo phiên bản plugin. Khi bật fork, cần xác định:

- Timeout cho test method/framework.
- Thời gian chờ forked JVM kết thúc bình thường.
- Hard timeout để kết thúc fork bị treo.
- Số fork đồng thời và giới hạn tài nguyên mỗi fork.

Ví dụ cấu hình minh họa một số tham số Surefire phổ biến; kiểm tra đúng phiên bản plugin đang dùng vì tên/default và hỗ trợ có thể thay đổi:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.x.y</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <forkedProcessTimeoutInSeconds>300</forkedProcessTimeoutInSeconds>
        <forkedProcessExitTimeoutInSeconds>20</forkedProcessExitTimeoutInSeconds>
    </configuration>
</plugin>
```

`forkedProcessTimeoutInSeconds` giới hạn thời gian process fork được phép chạy; `forkedProcessExitTimeoutInSeconds` giới hạn thời gian chờ process thoát sau khi nhận yêu cầu shutdown theo semantics của plugin. Đây là lớp bảo vệ worker; vẫn cần timeout trong test để xác định test method gây treo.

### 6.3. Gradle test worker

Gradle chạy test trong worker JVM. Có thể quản lý concurrency và vòng đời worker bằng cấu hình test task như `maxParallelForks` và `forkEvery`. `maxParallelForks` giới hạn số worker chạy đồng thời; `forkEvery` cho phép recycle worker sau một số class.

```kotlin
tasks.test {
    maxParallelForks = 2
    forkEvery = 50
}
```

Đây không phải hard timeout cho một test bị treo. Cần cấu hình timeout ở test framework và giới hạn thời gian của CI/build runner hoặc cơ chế process watchdog phù hợp. Đừng nhầm recycle worker với timeout; `forkEvery` không tự kết thúc một test đang chạy mãi.

## 7. Ngân sách tài nguyên ngoài thời gian

Test treo thường đi kèm việc giữ tài nguyên. Nếu chỉ theo dõi thời gian, runner có thể vẫn cạn memory, file descriptor hoặc database connection trước khi timeout xảy ra.

### 7.1. CPU và concurrency

Số worker tối đa nên dựa trên CPU, memory và tài nguyên phụ thuộc dùng chung. Tăng concurrency có thể làm suite nhanh hơn nhưng cũng tăng contention ở database, browser, mock server và service test.

Giới hạn concurrency bằng worker count, thread pool size hoặc semaphore cho tài nguyên độc quyền. Không để số worker tự tăng theo số CPU nếu mỗi test khởi tạo browser và database container nặng.

### 7.2. Memory và heap

Đặt heap/process memory phù hợp cho mỗi worker. Theo dõi heap usage, GC pause, native memory và container memory. Một worker bị OOM có thể làm fail nhiều test cùng process; nếu cần khoanh vùng, chia suite thành process nhỏ hơn.

Không tăng heap vô hạn để né memory leak. Nếu memory tăng theo số test, kiểm tra static cache, retained browser context, response body chưa đóng và object fixture không được giải phóng.

### 7.3. Thread và executor

Mỗi test cần kết thúc background task và executor do nó tạo. Dùng bounded thread pool và bounded queue; tránh tạo thread không giới hạn khi retry hoặc khi polling. Ghi số thread đang sống và tên thread để nhận diện leak.

### 7.4. Connection và database lock

Đặt giới hạn connection pool, query timeout, transaction timeout và lock wait timeout theo DBMS. Khi test hết thời gian, rollback transaction và đóng connection. Nếu database connection bị giữ bởi thread không dừng, process-level termination và server-side idle/statement timeout có thể là lớp bảo vệ cuối.

### 7.5. File, port và container

Giới hạn dung lượng thư mục tạm và artifact; dùng tên theo run/worker ID. Cấp port động hoặc lease port; thu hồi khi test kết thúc. Container cần label theo test run để cleanup job có thể tìm đúng tài nguyên, tránh xóa container thuộc worker khác.

## 8. Quản lý tài nguyên bằng lease và ownership

Khi nhiều worker dùng chung account, browser grid slot, database schema hoặc environment, mỗi tài nguyên mutable cần một owner rõ ràng.

Lease nên có:

- Resource ID và loại tài nguyên.
- Run ID, worker ID và test ID sở hữu.
- Thời điểm cấp và thời hạn lease.
- Heartbeat/renewal nếu công việc kéo dài.
- Cơ chế thu hồi khi owner mất kết nối hoặc process chết.
- Trạng thái cleanup và bằng chứng thu hồi.

TTL/lease expiry giúp thu hồi tài nguyên bị bỏ quên sau crash. Nhưng TTL không thay thế cleanup bình thường; đặt TTL quá ngắn có thể thu hồi tài nguyên test vẫn đang sử dụng. Gia hạn phải có giới hạn tổng và heartbeat phản ánh tiến triển thực tế, không chỉ thread còn sống.

Không dùng một cleanup script xóa tất cả tài nguyên cũ theo thời gian mà không kiểm tra ownership. Cleanup phải lọc theo label/run ID và có dry-run hoặc audit log khi tác động tới môi trường chia sẻ.

## 9. Retry phải nằm trong execution budget

Retry không được tạo một ngân sách mới vô hạn sau mỗi lần thử. Tổng thời gian của lần thử đầu, backoff, lần thử lại, diagnostics và cleanup phải nằm trong deadline của test/worker.

Ví dụ:

| Thành phần | Ngân sách ví dụ |
|---|---:|
| Attempt 1 | 3 giây |
| Backoff 1 | 0,5 giây |
| Attempt 2 | 3 giây |
| Backoff 2 | 1 giây |
| Attempt 3 | 3 giây |
| Diagnostics và cleanup | 2,5 giây |
| Tổng | 13 giây |

Nếu test có deadline 15 giây, không thể thêm một retry 5 giây mà vẫn giữ nguyên giới hạn. Khi gần hết deadline, dừng retry và trả lỗi cuối cùng cùng attempt history.

### 9.1. Không retry test treo trong cùng process vô hạn

Nếu một test bị treo vì deadlock hoặc leaked global state, chạy lại ngay trong cùng worker có thể làm tình trạng nặng hơn. Hủy test, thu thập diagnostics và recycle worker process trước khi retry.

### 9.2. Retry không được nhân đôi side effect

Nếu test đã gửi command tạo dữ liệu nhưng timeout trước khi nhận response, retry có thể tạo bản ghi trùng. Dùng idempotency key hoặc reconciliation theo business key trước khi gửi lại. Cleanup attempt trước phải biết tài nguyên nào đã được tạo.

### 9.3. Ghi nhận attempt và retry reason

Report cần có test ID, attempt number, timeout phase, thời gian đã dùng, lỗi trước đó và quyết định retry. Không gộp tất cả attempt thành một kết quả pass mà bỏ qua lần đầu bị treo; retry success vẫn là tín hiệu flaky cần theo dõi.

## 10. Watchdog và xử lý test bị treo

Watchdog là thành phần giám sát deadline và yêu cầu dừng khi test/worker vượt ngân sách. Watchdog có thể nằm trong test framework, build tool, process supervisor hoặc CI platform.

Một quy trình watchdog tốt:

1. Ghi nhận test/worker bắt đầu và deadline.
2. Theo dõi heartbeat hoặc trạng thái tiến triển.
3. Khi soft deadline hết, gửi cancellation/interrupt.
4. Chờ cleanup grace period có giới hạn.
5. Nếu chưa dừng, thu thập thread dump, process metrics và log.
6. Khi hard deadline hết, kết thúc worker process/container.
7. Chạy cleanup bên ngoài process theo run ID/ownership.

Heartbeat chỉ nên được cập nhật khi có tiến triển hoặc checkpoint có ý nghĩa. Một thread bị deadlock vẫn có thể phát heartbeat từ timer khác; do đó heartbeat phải kết hợp với deadline và quan sát resource, không phải bằng chứng duy nhất rằng test khỏe.

### 10.1. Thread dump trước khi hard kill

Với JVM, thread dump có thể cho thấy thread đang giữ lock, chờ monitor, block ở socket read hoặc mắc trong vòng lặp. Thu thập một hoặc vài dump cách nhau một khoảng ngắn giúp phân biệt deadlock với tác vụ đang xử lý chậm.

Ví dụ lệnh chẩn đoán trong môi trường có quyền:

```bash
jcmd <pid> Thread.print
```

Hoặc:

```bash
jstack <pid>
```

Lệnh cần chạy trên đúng host/container và đúng quyền truy cập process. Không đưa token hoặc dữ liệu nhạy cảm từ command line vào artifact. Gắn dump với worker ID, PID, test ID và timestamp.

### 10.2. Thu thập evidence trước khi kết thúc process

Nếu thời gian cho phép, lưu:

- Test đang chạy và stack trace hiện tại.
- Thread dump và deadlock report.
- CPU, memory, heap/GC và container metrics.
- Số connection pool, active transaction và lock wait.
- Browser screenshot/trace hoặc request journal đã redact.
- Job ID, correlation ID, attempt number và last observation.
- Danh sách tài nguyên có owner/run ID cần cleanup.

Đặt giới hạn dung lượng và thời gian thu thập. Diagnostics không được làm worker vượt hard deadline vô hạn.

### 10.3. Hard kill là bước cuối

Kết thúc process cưỡng bức có thể bỏ qua `finally`, shutdown hook và fixture teardown. Sau hard kill, cần cleanup resource ở ngoài process: container runtime, database lease manager, browser grid, temp directory janitor và credential revocation. Không giả định code cleanup trong JVM sẽ chạy khi process bị kill.

## 11. Cấu hình ngân sách ở CI/CD

CI job timeout là lớp bảo vệ cuối cho toàn job. Nó phải đủ lớn để hoàn tất setup, chạy worker, thu thập evidence và cleanup, nhưng vẫn có giới hạn để không giữ runner vô hạn.

Ví dụ GitHub Actions:

```yaml
jobs:
  integration-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Run integration tests
        run: ./mvnw -B verify
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: target/surefire-reports/
```

`timeout-minutes` giới hạn job; `if: always()` cho phép bước upload report chạy sau khi bước test fail/timeout trong những trường hợp runner còn thực thi được. Nếu job bị hard-kill bởi nền tảng, bước sau có thể không chạy; cần cơ chế artifact/log streaming và cleanup ngoài job cho tài nguyên quan trọng.

### 11.1. Chia suite thành job có phạm vi rõ

Chia unit, integration, browser và stress test thành job riêng khi chúng có đặc tính tài nguyên khác nhau. Browser test cần memory và thời gian khởi động lớn; integration test cần database/service; stress test có thể cần môi trường riêng. Một timeout chung cho mọi nhóm thường quá rộng với nhóm nhẹ và quá chặt với nhóm nặng.

### 11.2. Concurrency phải nằm trong resource budget

Nếu mỗi worker cần 1 GB memory và 2 connection DB, chạy 12 worker trên runner 8 GB có thể làm OOM hoặc cạn connection pool. Ước tính:

\[
Workers_{max} \leq \min\left(
\frac{Memory_{available}}{Memory_{per\ worker}},
\frac{DBConnections_{available}}{Connections_{per\ worker}},
\frac{CPU_{cores\ available}}{CPU_{cores\ per\ worker}}
\right)
\]

Đây là ước lượng lập kế hoạch; cần chừa memory cho OS, build daemon, browser và service phụ trợ. Đo thực tế trên runner mục tiêu trước khi tăng worker count.

### 11.3. Cleanup kể cả khi job bị hủy

Dùng label/run ID cho container, schema, account lease và file tạm. Có janitor job hoặc TTL để thu hồi tài nguyên từ job bị kill. Janitor phải kiểm tra owner/expiry và tránh đụng tài nguyên của job đang chạy.

## 12. Chẩn đoán và phân loại test bị treo

| Dấu hiệu | Nguyên nhân có thể có | Bằng chứng cần xem |
|---|---|---|
| CPU cao liên tục, không có log mới | Vòng lặp bận, retry không giới hạn hoặc serialization lớn. | Thread dump, CPU profile, attempt counter. |
| CPU thấp, thread ở `WAITING` | Future/latch không được hoàn tất hoặc deadlock logic. | Thread dump, lock owner, task lifecycle. |
| Thread ở `BLOCKED` | Chờ monitor/lock do thread khác giữ. | Deadlock report và stack của lock owner. |
| Thread ở socket read | Remote service hoặc network không trả dữ liệu. | HTTP phase, read timeout, server trace. |
| Worker hết memory | Leak, queue không giới hạn, browser context hoặc cache giữ object. | Heap/GC/container memory metrics. |
| Database connection pool cạn | Connection/transaction không được đóng hoặc query treo. | Pool metrics, active transaction, lock wait. |
| Test pass riêng nhưng suite treo | Global state, resource contention hoặc cleanup race. | Worker/thread dump, shared resource ownership. |
| Job bị kill nhưng container còn tồn tại | Cleanup phụ thuộc teardown trong process đã chết. | Container labels, run ID và janitor logs. |
| Retry làm suite lâu hơn dự kiến | Mỗi attempt có timeout riêng không gắn deadline tổng. | Attempt timeline và retry budget. |

Khi phân tích, xác định test đang chạy ở phase nào, thread/process nào sở hữu tài nguyên và deadline nào đã hết. Không chỉ tăng timeout khi chưa biết thread đang chờ điều gì.

## 13. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách thay thế |
|---|---|---|
| Chỉ có CI job timeout | Mất nhiều thời gian mới biết test nào treo. | Timeout từ operation tới test/worker/job. |
| Timeout test bằng đúng timeout worker | Không còn thời gian teardown và diagnostics. | Tách work, diagnostics và cleanup grace. |
| Chỉ dùng thread interrupt làm hard kill | Thread không hợp tác có thể tiếp tục giữ tài nguyên. | Process isolation và hard deadline. |
| Dùng `Thread.stop()` | Có thể làm hỏng trạng thái process và lock. | Cooperative cancellation hoặc kết thúc process cô lập. |
| Retry trong cùng worker sau deadlock | State và resource leak tích lũy. | Thu thập dump, recycle worker rồi mới retry. |
| Tăng concurrency không tính memory/DB pool | OOM, connection exhaustion và test chậm hơn. | Resource budget và admission control. |
| Cleanup toàn bộ tài nguyên theo tuổi | Có thể xóa resource của run đang hoạt động. | Owner, lease, run ID và expiry có kiểm tra. |
| Teardown chờ vô hạn | Test đã fail nhưng worker vẫn không thoát. | Cleanup timeout và external janitor. |
| Không lưu evidence trước hard kill | Mất stack trace và nguyên nhân. | Watchdog thu thập diagnostics trong grace period. |

## 14. Ví dụ lập ngân sách cho một test worker

Giả sử một worker chạy tối đa 20 test integration, mỗi test có thể gọi API và database, dùng một browser context khi cần.

Ngân sách minh họa:

| Thành phần | Giới hạn |
|---|---:|
| Setup worker và dependency | 30 giây |
| Một operation HTTP | 5 giây |
| Một condition wait | 20 giây |
| Một test method | 35 giây |
| Cleanup mỗi test | 5 giây |
| Suite worker | 10 phút |
| Soft shutdown grace | 10 giây |
| Diagnostics grace | 5 giây |
| Hard worker deadline | 11 phút |

Worker có 10 phút chạy suite, sau đó 10 giây yêu cầu dừng và cleanup, thêm tối đa 5 giây lấy diagnostics trước hard termination. CI job cần thêm thời gian provision, khởi chạy worker, upload report và dọn môi trường. Nếu có nhiều worker song song, job timeout dựa trên wall-clock đo được của toàn bộ nhóm worker, không cộng tuyến tính thời gian từng test.

Trong lúc chạy, runner theo dõi số thread, active DB connection, memory, browser context và container. Mỗi resource được gắn worker/run ID. Khi một test method vượt soft deadline, runner interrupt task và ghi test ID. Nếu worker không kết thúc trong grace period, watchdog lấy thread dump rồi kết thúc worker process. Janitor thu hồi container/schema/browser session thuộc worker đã chết.

Ví dụ này tạo được một đường xử lý hoàn chỉnh: timeout test xác định lỗi, worker deadline bảo vệ process, CI deadline bảo vệ runner và cleanup ngoài process xử lý tài nguyên còn sót.

## 15. Checklist review execution budget

### Thời gian và cancellation

- [ ] Có timeout cho operation, test method, suite/worker và CI job.
- [ ] Timeout cấp ngoài đủ lớn cho setup, evidence và cleanup.
- [ ] Có phân biệt soft timeout, cleanup grace và hard timeout.
- [ ] Cancellation/interrupt được xử lý hợp tác và không bị nuốt.
- [ ] Task không phản hồi interrupt được cô lập trong process có thể kết thúc.
- [ ] Retry nằm trong deadline tổng và không tạo side effect trùng.

### Tài nguyên

- [ ] Worker concurrency phù hợp CPU, memory và dependency pool.
- [ ] Thread pool và queue có giới hạn.
- [ ] HTTP response, DB connection, transaction và browser session được đóng.
- [ ] Container, schema, port, file và account có owner/run ID.
- [ ] Lease/TTL có cơ chế gia hạn và thu hồi an toàn.
- [ ] Cleanup có timeout và external janitor cho process bị kill.

### Watchdog và diagnostics

- [ ] Watchdog theo dõi deadline và trạng thái tiến triển.
- [ ] Có thread dump/process metrics trước hard kill khi có thể.
- [ ] Diagnostics có test ID, worker ID, PID và phase.
- [ ] Artifact có giới hạn dung lượng và được redact.
- [ ] Hard kill được ghi nhận riêng với test assertion failure.
- [ ] Retry sau hung test dùng worker sạch hoặc process mới.

### CI/CD

- [ ] CI job timeout bao phủ setup, test, report và cleanup.
- [ ] Test report được upload khi job còn khả năng thực thi.
- [ ] Resource cleanup vẫn chạy khi process/job bị hủy.
- [ ] Có metrics về thời gian, memory, thread, connection và retry.
- [ ] Suite được chia theo loại tải và ngân sách phù hợp.

## 16. Duy trì ngân sách thực thi trong CI/CD

Quản lý timeout và resource limit tập trung trong test framework, build configuration và pipeline. Mỗi thay đổi timeout cần có lý do dựa trên dữ liệu: latency percentile, thời gian setup/cleanup, mức sử dụng CPU/memory và tần suất hung test. Tránh rải các giá trị tùy ý trong từng test method.

Theo dõi tối thiểu các chỉ số: test duration, timeout phase, worker lifetime, retry count, cleanup duration, active threads, DB pool usage, browser sessions, container count và memory peak. Khi một worker vượt ngân sách, lưu evidence đủ để phân tích trước khi recycle.

Định kỳ kiểm tra kịch bản worker bị treo có chủ đích trong môi trường test: một task bỏ qua interrupt, một connection không trả response và một cleanup bị chậm. Xác minh soft timeout kích hoạt, diagnostics được lưu, hard timeout kết thúc process và janitor thu hồi resource đúng owner. Những bài kiểm tra này giúp chứng minh cơ chế bảo vệ hoạt động thực tế.

Ngân sách thực thi tốt bảo đảm một test không thể chiếm tài nguyên vô hạn. Timeout theo từng lớp xác định nơi lỗi xảy ra; cancellation và cleanup grace cho phép dừng an toàn; process watchdog và CI deadline bảo vệ worker cuối cùng; resource ownership giúp thu hồi những gì còn sót sau hard kill. Nhờ đó, test suite có thể tiếp tục vận hành và kết quả vẫn đủ bằng chứng để truy vết.
