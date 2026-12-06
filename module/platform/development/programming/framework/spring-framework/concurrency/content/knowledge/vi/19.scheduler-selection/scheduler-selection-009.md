# Chọn cách theo dõi hoàn tất theo hợp đồng của từng scheduler

Một công việc “đã hoàn tất” có thể mang nhiều nghĩa: mốc lịch đã được xử lý, tác vụ đã được bàn giao sang executor, phương thức nghiệp vụ đã trả về, hoặc dữ liệu đã được ghi bền vững. Nếu chọn sai tín hiệu, ứng dụng có thể thông báo thành công khi báo cáo vẫn đang chạy, mở khóa quá sớm hoặc dừng tiến trình trong lúc worker còn ghi dữ liệu.

Trong Spring Concurrency, cách theo dõi hoàn tất phải dựa vào **đối tượng mà scheduler thực sự quản lý**. `ThreadPoolTaskScheduler` thường chạy thân tác vụ trên worker của chính scheduler. `SimpleAsyncTaskScheduler` có thể chỉ quản lý bước kích hoạt rồi bàn giao thân tác vụ sang luồng khác. Một `ScheduledFuture` của hai mô hình này không nên được hiểu như cùng một lời hứa về kết quả nghiệp vụ.

Bài này hướng dẫn chọn tín hiệu hoàn tất cho tác vụ chạy một lần, công việc lặp lại và xử lý có thêm tầng bất đồng bộ; đồng thời phân biệt thành công, lỗi, timeout, hủy và dừng thực sự.

## 1. Xác định điều cần chờ trước khi chọn API

Trước khi viết `get()`, `isDone()` hoặc `cancel()`, hãy trả lời: **sự kiện nào cho phép bước tiếp theo của nghiệp vụ diễn ra?**

Ví dụ với công việc tạo báo cáo:

```text
Đăng ký lịch
   → đến hạn
      → bàn giao tác vụ
         → bắt đầu đọc dữ liệu
            → tạo file
               → lưu file thành công
                  → ghi trạng thái báo cáo thành công
```

Nếu bước tiếp theo là gửi đường dẫn tải báo cáo, chờ “đã bàn giao tác vụ” là quá sớm. Nếu bước tiếp theo chỉ là hiển thị “yêu cầu đã được lên lịch”, chờ đến khi file được tạo xong lại không cần thiết.

Nên đặt tên các tín hiệu theo điều chúng chứng minh:

- `scheduled`: yêu cầu đã được scheduler chấp nhận.
- `started`: mã nghiệp vụ thực sự đã bắt đầu.
- `businessCompleted`: phần nghiệp vụ được định nghĩa đã hoàn tất.
- `persisted`: kết quả đã được xác nhận lưu bền vững.
- `terminated`: worker đã ra khỏi vùng xử lý cần theo dõi.

Không dùng một cờ `done` cho tất cả các nghĩa trên. Những tên riêng giúp phát hiện việc đang dùng một tín hiệu quá sớm để quyết định một hành động quan trọng.

## 2. ScheduledFuture theo dõi công việc nào?

`ScheduledFuture` kết hợp khả năng chờ, hủy và kiểm tra trạng thái của `Future` với thông tin về thời điểm trễ của tác vụ được lập lịch. Tuy nhiên, điều then chốt vẫn là: **Runnable mà future đại diện thực hiện toàn bộ nghiệp vụ hay chỉ làm bước bàn giao?**

So sánh hai mô hình:

```text
Mô hình thực thi trực tiếp

ScheduledFuture ── theo dõi ──► Runnable chạy nghiệp vụ
                                 |
                                 └── trả về sau khi xử lý xong

Mô hình bàn giao

ScheduledFuture ── theo dõi ──► Runnable kích hoạt/phân phối
                                 |
                                 └── executor khác nhận công việc
                                        |
                                        └── nghiệp vụ còn đang chạy
```

Trong mô hình thứ hai, không thể tự mở rộng ý nghĩa của future từ “bước phân phối đã xong” thành “worker đã hoàn tất”. Muốn có bảo đảm đó, phải có một tín hiệu nối từ worker thực sự về bên quan sát.

Đây cũng là lý do `Future.get()` không phải một phép đồng bộ chung cho mọi công việc liên quan. Nó chỉ cung cấp bảo đảm tương ứng với công việc mà future đó đại diện, không tự chờ mọi luồng mà công việc đã khởi tạo.

## 3. ThreadPoolTaskScheduler: thân tác vụ thường chạy trên worker của scheduler

`ThreadPoolTaskScheduler` bọc một cơ chế lập lịch dùng pool. Với một `Runnable` đồng bộ thông thường, worker của scheduler thực thi chính thân `Runnable` đó.

Ví dụ một lần chạy:

```java
ScheduledFuture<?> scheduled = scheduler.schedule(
    () -> reportService.generateAndStore(),
    Instant.now().plusSeconds(10)
);
```

Nếu `generateAndStore()` chỉ trả về sau khi hoàn tất toàn bộ phần nghiệp vụ cần chờ, thì việc tác vụ một lần hoàn thành bình thường có thể dùng làm tín hiệu rằng lời gọi đó đã kết thúc. `scheduled.get()` là một cách chờ tác vụ được đại diện hoàn tất.

Cần xét thêm hai điều kiện:

1. `generateAndStore()` không tự gửi công việc sang nơi khác rồi trả về sớm.
2. Chính sách xử lý lỗi của scheduler không che giấu một lỗi mà bên gọi muốn phân biệt với thành công.

Ví dụ sau làm thay đổi hoàn toàn ranh giới:

```java
ScheduledFuture<?> scheduled = scheduler.schedule(
    () -> asyncReportService.generate(),
    Instant.now().plusSeconds(10)
);
```

Nếu `generate()` thực sự đi qua proxy `@Async`, Runnable được scheduler chạy có thể chỉ chờ đến lúc lời gọi async được bàn giao. Future của scheduler khi đó không tự trở thành future kết quả của công việc async.

Vì vậy, ngay cả khi chọn `ThreadPoolTaskScheduler`, vẫn phải lần theo mã thực thi đến điểm kết thúc nghiệp vụ thật sự.

## 4. ConcurrentTaskScheduler: xem executor được bọc

`ConcurrentTaskScheduler` là một adapter có thể bọc `ScheduledExecutorService`. Khi dùng một implementation JDK thông thường và đưa vào một Runnable đồng bộ, future được trả về phản ánh việc thực thi tác vụ theo hợp đồng của executor được bọc.

Không nên kết luận chỉ từ tên adapter rằng có thêm một tầng thực thi bất đồng bộ độc lập, hoặc rằng nó có cùng pool size với một scheduler khác trong ứng dụng.

Khi đánh giá cấu hình, cần kiểm tra:

- `ScheduledExecutorService` nào được cung cấp?
- Runnable có chạy toàn bộ nghiệp vụ không?
- Có wrapper nào làm thay đổi cách xử lý ngoại lệ không?
- Có lớp nào trong chuỗi tiếp tục gửi sang executor khác không?

Nếu sử dụng một `TaskScheduler` tự viết hoặc thư viện cung cấp implementation riêng, hãy xác minh hợp đồng của implementation đó. Interface chung không cho phép suy ra toàn bộ chi tiết thực thi, vòng đời và xử lý lỗi của mọi scheduler.

## 5. SimpleAsyncTaskScheduler: phân biệt future của lịch và hoàn tất của worker

`SimpleAsyncTaskScheduler` được đưa vào Spring Framework 6.1. Với fixed rate và trigger như cron, nó tách bước kích hoạt khỏi việc chạy thân công việc; theo cách thực thi thông thường, mỗi lần chạy được đưa sang một luồng khác. Trên Java 21 trở lên, có thể cấu hình sử dụng virtual threads.

Do đó, bước mà lịch quản lý có thể đã hoàn thành việc bàn giao trong khi phần nghiệp vụ vẫn tiếp tục. Không dùng future của lịch làm bằng chứng tổng quát rằng worker đã xong, file đã tồn tại hoặc transaction đã commit.

Ngoại lệ quan trọng là fixed delay: scheduler này thực thi các công việc fixed-delay trên luồng dành cho nhánh fixed-delay để giữ khoảng nghỉ sau khi lời gọi trước kết thúc. Nhánh này có đặc tính thực thi khác với nhánh bàn giao fixed-rate hoặc cron.

Tuy vậy, ngay cả trong nhánh fixed-delay, nếu Runnable tự gọi một API async rồi trả về, ranh giới hoàn tất vẫn dừng ở lời gọi đồng bộ mà scheduler thấy. Không có scheduler nào tự suy ra toàn bộ công việc nền mà ứng dụng đã tách ra.

Đối với `SimpleAsyncTaskScheduler`, khi cần theo dõi kết quả nghiệp vụ, nên đặt tín hiệu hoàn tất quanh **thân công việc thực sự** thay vì suy luận từ việc mốc lịch đã được phát.

## 6. Một lần chạy và một lịch lặp lại là hai đối tượng khác nhau

Với một tác vụ một lần, có một điểm kết thúc tự nhiên: lần thực thi đó trả về hoặc thất bại.

Với lịch lặp lại, có ít nhất hai đối tượng cần theo dõi:

```text
Lịch định kỳ: tồn tại qua nhiều lần kích hoạt
    ├── phiên chạy 101: thành công
    ├── phiên chạy 102: thất bại
    ├── phiên chạy 103: đang chạy
    └── phiên chạy 104: chưa đến hạn
```

Future đại diện cho một lịch lặp lại không phải future kết quả của riêng phiên 101. Với các tác vụ periodic của `ScheduledExecutorService`, chờ `get()` không phải cách nhận một kết quả sau mỗi chu kỳ; lịch thường tiếp tục hoạt động cho đến khi bị hủy hoặc kết thúc bất thường.

Không viết mã kiểu sau để “chờ lần tiếp theo chạy xong”:

```java
ScheduledFuture<?> recurring = scheduler.scheduleAtFixedRate(
    this::refresh,
    Duration.ofSeconds(30)
);

recurring.get(); // Không phải tín hiệu riêng cho lần refresh kế tiếp.
```

Nếu cần biết từng phiên chạy, hãy tạo một `runId`, một trạng thái và một tín hiệu riêng cho mỗi phiên. Nếu cần biết toàn bộ lịch đã bị ngừng, dùng handle của lịch nhưng vẫn phải kiểm tra những phiên đã được bàn giao và còn chạy.

Đối với lịch theo `Trigger`, còn có điều kiện kết thúc do trigger không cung cấp thời điểm tiếp theo. Khi đăng ký bằng `TaskScheduler.schedule(Runnable, Trigger)`, cần xét khả năng không có lịch để chạy thay vì mặc định luôn nhận được một handle hữu dụng.

## 7. Chọn tín hiệu theo mục tiêu

| Mục tiêu cần chứng minh | Tín hiệu nên dùng | Điều phải kiểm tra thêm |
|---|---|---|
| Đăng ký lịch thành công | Kết quả gọi API đăng ký, không có lỗi tiếp nhận | Chưa chứng minh thân công việc đã chạy |
| Runnable một lần chạy đồng bộ đã kết thúc | Future của tác vụ đó, nếu hợp đồng scheduler đại diện cho thân Runnable | Không có bàn giao async ẩn; hiểu chính sách lỗi |
| Worker ở tầng khác đã hoàn tất | Future, completion stage hoặc callback do worker hoàn tất | Hoàn tất tại đúng cuối phần nghiệp vụ |
| Một phiên của lịch lặp lại đã xong | Tín hiệu riêng gắn với `runId` | Không nhầm với future của toàn lịch |
| Kết quả đã commit/lưu bền vững | Xác nhận từ ranh giới transaction hoặc nơi lưu trữ | Hoàn thành phép tính trong bộ nhớ chưa đủ |
| Công việc không còn sử dụng tài nguyên | Xác nhận worker đã thoát vùng xử lý | Timeout hoặc yêu cầu hủy chưa đủ |
| Tất cả công việc cần chờ đã kết thúc | Tổng hợp các tín hiệu hoàn tất tương ứng | Tập công việc phải được xác định và không tiếp tục tăng ngoài kiểm soát |

Lựa chọn đúng thường là giữ riêng handle điều khiển lịch và tín hiệu kết quả nghiệp vụ. Hai đối tượng này có trách nhiệm khác nhau và có thể đi đến trạng thái kết thúc ở những thời điểm khác nhau.

## 8. Ví dụ: phát tín hiệu từ thân công việc thực sự

Ví dụ dưới đây tạo một handle cho lần chạy duy nhất. Phần lập lịch và phần nghiệp vụ được biểu diễn riêng. Ví dụ dùng cú pháp record của Java 17 trở lên.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ScheduledFuture;
import org.springframework.scheduling.TaskScheduler;

public class ReportRunService {
    private final TaskScheduler scheduler;
    private final ReportWork work;

    public ReportRunService(TaskScheduler scheduler, ReportWork work) {
        this.scheduler = scheduler;
        this.work = work;
    }

    public RunHandle scheduleOne(Instant when) {
        String runId = UUID.randomUUID().toString();
        CompletableFuture<RunResult> outcome = new CompletableFuture<>();

        Runnable observedWork = () -> {
            long started = System.nanoTime();
            try {
                // Phải trả về sau khi phần nghiệp vụ cần chờ đã hoàn tất.
                work.generateAndStore(runId);
                Duration elapsed = Duration.ofNanos(
                        System.nanoTime() - started
                );
                outcome.complete(new RunResult(runId, elapsed));
            } catch (RuntimeException | Error ex) {
                outcome.completeExceptionally(ex);
                throw ex;
            }
        };

        try {
            ScheduledFuture<?> scheduled =
                    scheduler.schedule(observedWork, when);
            return new RunHandle(
                    runId,
                    scheduled,
                    outcome.minimalCompletionStage()
            );
        } catch (RuntimeException ex) {
            outcome.completeExceptionally(ex);
            throw ex;
        }
    }

    public interface ReportWork {
        void generateAndStore(String runId);
    }

    public record RunResult(String runId, Duration elapsed) {}

    public record RunHandle(
            String runId,
            ScheduledFuture<?> scheduled,
            CompletionStage<RunResult> outcome) {}
}
```

`outcome` được hoàn tất trong wrapper bao quanh nghiệp vụ. Vì vậy nó không báo thành công ngay khi bước bàn giao kết thúc. `minimalCompletionStage()` cung cấp stage quan sát mà không trao trực tiếp quyền gọi `complete()` trên future nội bộ.

Đoạn này minh họa **quan sát công việc sau khi wrapper được thực thi**, chưa phải một hệ thống quản lý job hoàn chỉnh. Có những trường hợp wrapper không bao giờ được vào:

- Lịch bị hủy trước khi đến hạn.
- Scheduler hoặc target executor từ chối bước bàn giao ở thời điểm kích hoạt.
- Ứng dụng dừng trước khi công việc bắt đầu.

Trong các trường hợp ấy, không có worker để gọi `outcome.complete(...)`. Một hệ thống cần mọi run đều có trạng thái kết thúc phải bổ sung điều phối cancellation, tiếp nhận lỗi phân phối và phát hiện run không khởi động. Chỉ thêm `CompletableFuture` quanh thân hàm không giải quyết được mọi trạng thái vòng đời.

Tương tự, không thay `generateAndStore()` bằng một phương thức chỉ gửi việc sang executor khác. Nếu nghiệp vụ tiếp tục async, hãy nối outcome với future thực sự của nghiệp vụ thay vì hoàn tất ngay sau lời gọi gửi.

## 9. Quan sát bất đồng bộ thay vì chặn luồng scheduler

Sau khi có một stage đại diện đúng cho kết quả nghiệp vụ, có thể đăng ký callback:

```java
ReportRunService.RunHandle handle = service.scheduleOne(
    Instant.now().plusSeconds(5)
);

handle.outcome().whenComplete((result, error) -> {
    if (error != null) {
        log.error("Run {} thất bại", handle.runId(), error);
    } else {
        log.info("Run {} xong trong {} ms",
                result.runId(), result.elapsed().toMillis());
    }
});
```

Callback không có hậu tố `Async` có thể chạy ngay trên luồng hoàn tất stage. Hãy giữ nó ngắn; nếu cần thực hiện một bước nặng, dùng executor được chọn rõ ràng và tiếp tục theo dõi kết quả của bước đó.

Tránh chặn worker của một pool giới hạn để chờ công việc cũng cần chính pool ấy:

```text
Worker 1: chờ công việc con trong cùng pool
Worker 2: chờ công việc con trong cùng pool
Hàng đợi: các công việc con chưa có worker để chạy
```

Một future đúng về ý nghĩa vẫn có thể dẫn đến nghẽn tiến độ nếu cách chờ chiếm hết tài nguyên thực thi. Với các bước phụ thuộc, nối completion stage hoặc tổ chức lại luồng xử lý thường phù hợp hơn việc đặt `get()` bên trong công việc được lập lịch.

## 10. isDone không có nghĩa thành công

`Future.isDone()` chỉ cho biết future đã kết thúc theo một trong các cách mà nó quản lý. Các khả năng có thể bao gồm hoàn thành bình thường, thất bại hoặc bị hủy.

Vì vậy:

```java
if (future.isDone()) {
    // Không được tự kết luận nghiệp vụ thành công.
}
```

Nếu cần phân biệt kết cục của một future có ý nghĩa phù hợp, hãy nhận kết quả và xử lý lỗi qua API tương ứng. Với một `Future` tác vụ thông thường, `get()` có thể:

- Trả về bình thường.
- Ném `ExecutionException` khi tác vụ thất bại và lỗi được truyền qua future.
- Ném `CancellationException` khi future bị hủy.
- Ném `InterruptedException` khi luồng chờ bị interrupt.
- Với phiên bản có timeout, ném `TimeoutException` khi thời gian chờ hết.

Khi bắt `InterruptedException` mà không truyền tiếp, cần khôi phục trạng thái interrupt theo chính sách của ứng dụng. Không chuyển mọi trường hợp thành cùng một thông báo “job hoàn tất”.

Ngay cả một lần `get()` trả về bình thường cũng chỉ chứng minh điều mà future đại diện. Nếu future theo dõi bước bàn giao hoặc wrapper đã nuốt lỗi, kết luận nghiệp vụ phải được điều chỉnh tương ứng.

## 11. Chính sách xử lý ngoại lệ làm thay đổi cách quan sát

Trong cơ chế scheduling của Spring, lỗi trong tác vụ có thể được đi qua `ErrorHandler`. Với cách xử lý mặc định thông thường, tác vụ lặp lại được xử lý theo hướng ghi nhận lỗi để lịch có thể tiếp tục, còn tác vụ một lần có cách truyền lỗi khác. Cấu hình tùy chỉnh có thể thay đổi hành vi này.

Điều đó tạo ra hai câu hỏi riêng:

1. Lần chạy hiện tại đã thất bại chưa?
2. Lịch còn tiếp tục chạy các lần sau không?

Một lịch vẫn hoạt động không chứng minh các lần chạy trước thành công. Ngược lại, để một lỗi chấm dứt cơ chế lặp lại có thể khiến công việc im lặng ngừng chạy nếu không có cảnh báo.

Nên đặt việc ghi nhận kết quả từng phiên ở biên nghiệp vụ và cấu hình chính sách lỗi của scheduler có chủ đích. Không chỉ quan sát trạng thái của lịch tổng thể.

Trong mô hình bàn giao sang worker khác, lỗi nghiệp vụ có thể xảy ra sau khi bước kích hoạt đã kết thúc. Không mong future của bước kích hoạt tự thu thập lỗi từ một worker mà nó không đại diện.

## 12. Timeout và cancellation không chứng minh worker đã dừng

Giả sử bên gọi chờ kết quả tối đa 500 ms. Khi hết hạn, có thể xảy ra đồng thời hai sự thật:

```text
Bên gọi: đã timeout, không chờ nữa
Worker: vẫn đang gọi database hoặc ghi file
```

Timeout của người quan sát chỉ giới hạn thời gian người đó đợi. Nó không tự rollback transaction, xóa file đang tạo hoặc đóng một cuộc gọi mạng.

Tương tự, `cancel(true)` là một yêu cầu hủy có thể gửi interrupt theo cơ chế của future. Nó không bảo đảm mọi mã đang chạy lập tức dừng. Với lịch có bước bàn giao, hủy handle của lịch cũng không tự đồng nghĩa tất cả công việc đã bàn giao được hủy.

Nếu cần biết lúc nào có thể giải phóng một khóa nghiệp vụ hoặc cho phép phiên kế tiếp, hãy dùng tín hiệu cho thấy worker đã thoát phần xử lý cần bảo vệ. Có thể mô hình hóa riêng:

```text
RUNNING
   ├── xử lý xong       → SUCCEEDED
   ├── xử lý lỗi        → FAILED
   └── nhận yêu cầu hủy → CANCEL_REQUESTED
                              |
                              └── worker xác nhận thoát → kết thúc thực tế
```

Không đặt trạng thái thành công hoặc “đã dừng an toàn” chỉ vì một đồng hồ chờ đã hết. Nếu công việc có thể kết thúc muộn, trạng thái nghiệp vụ cần xử lý được khả năng đó, đặc biệt khi có side effect hoặc retry.

## 13. Hoàn tất phương thức chưa chắc đã commit dữ liệu

Vị trí đặt tín hiệu hoàn tất so với transaction rất quan trọng.

Nếu một wrapper bên ngoài gọi một bean qua proxy `@Transactional`, và lời gọi chỉ trả về sau khi interceptor xử lý transaction thành công, việc hoàn tất tín hiệu sau lời gọi đó có thể phản ánh ranh giới commit phù hợp.

Ngược lại, nếu code bên trong chính phương thức transactional gọi `outcome.complete(...)` trước khi phương thức trả về, callback có thể được kích hoạt trong khi transaction chưa commit. Commit sau đó vẫn có thể thất bại.

Tùy yêu cầu, có thể đặt tín hiệu ở phía ngoài ranh giới transactional hoặc dùng cơ chế sau commit thích hợp. Nếu cần truyền sự kiện bền vững đến hệ thống khác, còn phải xét lỗi tiến trình và khoảng trống giữa commit dữ liệu với phát sự kiện.

Cũng không nên dùng log “done” hoặc trạng thái trong một `ConcurrentHashMap` làm bằng chứng dữ liệu đã được lưu bền vững. Future trong bộ nhớ bị mất khi JVM dừng. Với job cần phục hồi qua restart, phải có bản ghi trạng thái và cơ chế đối soát bên ngoài tiến trình.

## 14. Theo dõi toàn bộ vòng đời của lịch và các phiên chạy

Một hệ thống định kỳ có thể cần hai nhóm dữ liệu:

| Dữ liệu của lịch | Dữ liệu của mỗi phiên |
|---|---|
| Định danh lịch, biểu thức hoặc chu kỳ | `runId`, định danh lịch nguồn |
| Lịch đang bật hay đã ngừng | Thời điểm đến hạn, bắt đầu, kết thúc |
| Thời điểm kích hoạt gần nhất | Trạng thái thành công, lỗi, bị bỏ hoặc chờ |
| Handle để hủy lịch | Kết quả, loại lỗi và tiến độ |
| Chính sách sau lỗi | Yêu cầu hủy và xác nhận worker đã thoát |

Khi dừng ứng dụng, cần ngừng phát phiên mới rồi theo dõi các phiên đang chạy. Đóng scheduler không phải lúc nào cũng có cùng ý nghĩa với chờ hoàn tất mọi tác vụ đã bàn giao; nếu có target executor, cần quản lý cả vòng đời executor đó.

Với nhiều replica, trạng thái cục bộ chỉ phản ánh một JVM. Theo dõi “mọi công việc đã hoàn tất” phải xác định phạm vi: một lịch trên một instance, toàn bộ replica, hay toàn bộ batch có danh sách công việc bền vững.

Các ví dụ trong bài sử dụng Runnable đồng bộ. Với công việc reactive hoặc API có vòng đời subscription riêng, phải quan sát completion của phần xử lý đó; việc tạo hoặc trả về một publisher không tự chứng minh dữ liệu đã xử lý xong.

## 15. Quy trình lựa chọn trong một tình huống thực tế

Giả sử ứng dụng tạo báo cáo mỗi phút và cần cho phép tải file sau khi hoàn tất:

1. Xác định scheduler cụ thể và xem nó chạy thân hàm hay bàn giao sang worker.
2. Xác định một phiên báo cáo độc lập bằng `runId`; không dùng future của toàn lịch để đại diện từng báo cáo.
3. Đặt tín hiệu thành công sau bước lưu file và ranh giới cập nhật trạng thái cần thiết.
4. Ghi nhận lỗi ngay tại biên nghiệp vụ, đồng thời cấu hình việc lịch có tiếp tục sau lỗi hay không.
5. Quy định rõ timeout của người chờ, timeout tài nguyên và cách yêu cầu dừng worker.
6. Thiết kế trạng thái cho phiên không khởi động, bị từ chối hoặc bị hủy trước lúc bắt đầu.
7. Lưu trạng thái bên ngoài JVM nếu người dùng cần truy vấn hoặc phục hồi sau restart.

Cách lựa chọn có thể được kiểm chứng bằng các tình huống: công việc chạy lâu hơn chu kỳ, lỗi sau khi bàn giao, timeout trong lúc worker còn chạy, hủy trước khi bắt đầu và dừng ứng dụng giữa chừng. Mỗi tín hiệu phải tiếp tục chứng minh đúng sự kiện mà nó được đặt tên.

Một tín hiệu hoàn tất đáng tin cậy được tạo tại ranh giới công việc mà nghiệp vụ thật sự cần chờ. Scheduler quyết định thời điểm và cách kích hoạt; ứng dụng phải nối đúng tín hiệu từ phần thực thi đến nơi ra quyết định.