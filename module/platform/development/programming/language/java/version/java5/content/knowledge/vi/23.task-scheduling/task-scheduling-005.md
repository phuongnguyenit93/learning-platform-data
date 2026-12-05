# Tác vụ chạy lâu hơn chu kỳ và giới hạn chồng lặp

Khi lập lịch một công việc định kỳ, thời gian thực thi có thể dài hơn khoảng chu kỳ. Ví dụ, một tác vụ đồng bộ dữ liệu được lên lịch mỗi 30 giây nhưng có lúc cần 50 giây để hoàn tất. Nếu không hiểu rõ chính sách lập lịch, ứng dụng có thể tạo ra các lần chạy chồng lặp, xử lý cùng dữ liệu đồng thời, tranh chấp tài nguyên hoặc tích tụ công việc.

Trong Java hiện đại, `ScheduledExecutorService` cung cấp hai chính sách định kỳ quan trọng:

- **Fixed rate** qua `scheduleAtFixedRate`: xác định nhịp chạy theo lịch bắt đầu dự kiến.
- **Fixed delay** qua `scheduleWithFixedDelay`: tính khoảng nghỉ sau khi lần chạy trước kết thúc.

Với một periodic task được đăng ký đúng một lần, executor bảo đảm các lần thực thi của chính task đó **không chồng lặp**. Nếu một lần chạy kéo dài quá chu kỳ, lần tiếp theo có thể bắt đầu trễ hoặc chạy ngay sau khi lần trước kết thúc. Tuy nhiên, nếu cùng một công việc được đăng ký nhiều lần hoặc được kích hoạt từ nhiều nguồn, các bản đăng ký riêng biệt vẫn có thể chạy đồng thời.

## 1. Chu kỳ lập lịch và thời gian thực thi là hai đại lượng khác nhau

Gọi:

- `P`: khoảng chu kỳ mong muốn giữa các thời điểm bắt đầu theo lịch.
- `T`: thời gian thực tế một lần chạy.
- `D`: khoảng delay tính từ lúc lần chạy trước hoàn tất đến lúc lần kế tiếp bắt đầu.

Với fixed rate, lịch được neo theo nhịp ban đầu. Các thời điểm bắt đầu dự kiến là `t0`, `t0 + P`, `t0 + 2P`, ... Nếu `T` lớn hơn `P`, một lần chạy kết thúc sau thời điểm bắt đầu dự kiến tiếp theo. Executor không chạy chồng lặp cùng periodic task; lần kế tiếp có thể bắt đầu trễ, ngay sau lần trước, rồi tiếp tục theo lịch đã neo.

Với fixed delay, lần chạy tiếp theo chỉ được lên lịch sau khi lần trước kết thúc và đã qua thêm `D`. Vì vậy khoảng cách giữa hai lần bắt đầu xấp xỉ `T + D`.

```text
FIXED RATE (P = 30s, task duration T = 50s)

Lịch bắt đầu dự kiến:
0s          30s          60s          90s
|------------|------------|------------|
[------ run 1: 50s ------]
                         [------ run 2: 50s ------]
                                                      [run 3 ...]

Các lần chạy của cùng periodic task không chồng lặp.
Lần kế tiếp có thể bắt đầu trễ và có thể nối sát lần trước.

FIXED DELAY (D = 30s, task duration T = 50s)

0s                         50s                         130s
|--------------------------|---------------------------|
[------ run 1: 50s ------]  <--- wait 30s ---> [run 2 ...]

Khoảng nghỉ D bắt đầu sau khi lần chạy trước hoàn tất.
```

Không được nhầm chu kỳ `P` với thời gian thực thi `T`. Một lịch “mỗi 30 giây” không có nghĩa mọi lần chạy chắc chắn bắt đầu đúng mỗi 30 giây trong điều kiện hệ thống tải cao.

## 2. Fixed rate: giữ nhịp theo lịch bắt đầu dự kiến

`scheduleAtFixedRate` nhận thời gian chờ ban đầu, chu kỳ và đơn vị thời gian:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                refreshMetrics();
            }
        },
        0,
        30,
        TimeUnit.SECONDS
);
```

Các lần thực thi được lên lịch theo fixed rate, dựa trên thời điểm bắt đầu dự kiến của lần đầu và chu kỳ. Nếu một lần chạy mất nhiều thời gian hơn chu kỳ:

- Executor không thực thi đồng thời hai lần của cùng periodic task.
- Lần chạy kế tiếp có thể bắt đầu trễ.
- Nếu lịch đã bị trễ, lần tiếp theo có thể bắt đầu ngay sau khi lần trước kết thúc, không có khoảng nghỉ bổ sung.
- API không tạo một thread riêng cho từng tick và không chạy song song các lần của cùng periodic task để “bắt kịp”.

Fixed rate phù hợp khi nhịp theo lịch có ý nghĩa, chẳng hạn phát số liệu định kỳ hoặc kiểm tra trạng thái theo cadence. Tuy nhiên, nếu tác vụ thường xuyên chạy lâu hơn chu kỳ, các lần chạy có thể nối tiếp sát nhau và làm worker gần như luôn bận.

### 2.1. Fixed rate không phải cam kết thời gian thực

`scheduleAtFixedRate` không bảo đảm tác vụ bắt đầu chính xác tại từng mốc đồng hồ. Lịch có thể bị trễ bởi:

- Thread scheduler đang bận chạy tác vụ khác.
- Hệ điều hành chưa cấp CPU cho worker.
- Tác vụ trước kéo dài hơn dự kiến.
- JVM đang thực hiện garbage collection hoặc có tải hệ thống cao.
- Tài nguyên bên ngoài như database hoặc network phản hồi chậm.

Nếu yêu cầu là “chạy lúc 08:00 theo múi giờ địa phương mỗi ngày”, `scheduleAtFixedRate` không tự giải quyết lịch theo lịch dân sự, thay đổi DST hoặc việc đồng hồ hệ thống được chỉnh. Cần tính thời điểm kế tiếp theo `java.time` (Java 8+) hoặc dùng scheduler có hỗ trợ calendar/cron phù hợp.

## 3. Fixed delay: chờ sau khi công việc hoàn tất

`scheduleWithFixedDelay` xác định khoảng nghỉ giữa lúc một lần chạy kết thúc và lúc lần kế tiếp bắt đầu:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                synchronizeRemoteData();
            }
        },
        0,
        30,
        TimeUnit.SECONDS
);
```

Nếu `synchronizeRemoteData()` mất 50 giây, executor chờ thêm 30 giây rồi mới bắt đầu lần tiếp theo. Nhịp bắt đầu vì thế tự giãn theo thời gian xử lý thực tế.

Fixed delay phù hợp với công việc:

- Cần một khoảng nghỉ sau mỗi lần xử lý.
- Có thời gian chạy thay đổi theo lượng dữ liệu hoặc độ trễ hệ thống ngoài.
- Không nên chạy dồn dập ngay sau một lần thực thi quá dài.
- Cần giảm áp lực lên dịch vụ phụ thuộc sau mỗi đợt đồng bộ.

Ví dụ, nếu một tác vụ kiểm tra endpoint đôi khi mất 8 giây, dùng fixed delay 20 giây sẽ bảo đảm có khoảng nghỉ 20 giây sau khi mỗi lần kiểm tra kết thúc.

## 4. So sánh fixed rate và fixed delay

| Tiêu chí | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Mốc tính lịch | Các thời điểm bắt đầu dự kiến theo chu kỳ | Thời điểm kết thúc lần trước cộng delay |
| Khi task chạy lâu hơn khoảng cấu hình | Lần kế tiếp trễ; có thể bắt đầu ngay sau lần trước | Vẫn chờ đủ delay sau khi lần trước kết thúc |
| Chồng lặp cùng periodic task | Không | Không |
| Khoảng cách start-to-start | Thường gần chu kỳ khi task nhanh; có thể ngắn sát nhau khi lịch bị trễ | Thời gian chạy thực tế cộng delay |
| Phù hợp | Cadence theo lịch | Nghỉ một khoảng sau mỗi lần hoàn tất |
| Nguy cơ khi tác vụ thường xuyên quá lâu | Các lần chạy có thể nối tiếp, ít thời gian nghỉ | Chu kỳ tổng tự kéo dài |

### Chọn theo ý nghĩa nghiệp vụ

- Chọn **fixed rate** nếu thời điểm dự kiến có ý nghĩa và tác vụ cần duy trì nhịp lịch, đồng thời chấp nhận các lần chạy trễ khi hệ thống bận.
- Chọn **fixed delay** nếu cần khoảng nghỉ ổn định sau mỗi lần hoàn tất và không muốn lần chạy sau bắt đầu ngay khi lần trước bị trễ.
- Nếu yêu cầu là **bỏ qua tick đã lỡ**, chỉ giữ một lần chạy đang hoạt động hoặc gộp nhiều tick thành một lần xử lý, hãy mô hình hóa chính sách đó rõ ràng. Không suy ra rằng fixed rate tự động bỏ hết tick bị lỡ.

## 5. Bảo đảm không chồng lặp áp dụng cho một periodic registration

Hợp đồng của `ScheduledExecutorService` bảo đảm các lần thực thi liên tiếp của cùng một periodic task không chồng lặp. Ngay cả khi scheduler có nhiều worker, lần thực thi tiếp theo của cùng periodic registration chỉ được bắt đầu sau khi lần trước kết thúc.

Ví dụ:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(4);

Runnable onePeriodicTask = new Runnable() {
    public void run() {
        rebuildIndex();
    }
};

// Chỉ đăng ký một periodic task.
scheduler.scheduleAtFixedRate(
        onePeriodicTask, 0, 1, TimeUnit.MINUTES);
```

Với một lần đăng ký như trên, `rebuildIndex()` không bị gọi đồng thời bởi hai lần chạy của chính periodic task đó. Tính chất này được giữ ngay cả khi `rebuildIndex()` mất hơn một phút.

### 5.1. Nhiều bản đăng ký vẫn có thể chồng lặp

Đoạn mã sau tạo **hai periodic registration độc lập**:

```java
Runnable job = new Runnable() {
    public void run() {
        rebuildIndex();
    }
};

scheduler.scheduleAtFixedRate(job, 0, 1, TimeUnit.MINUTES);
scheduler.scheduleAtFixedRate(job, 0, 1, TimeUnit.MINUTES);
```

Executor chỉ bảo đảm không chồng lặp các lần chạy trong từng registration. Hai registration khác nhau có thể chạy đồng thời trên hai worker. Tương tự, một lần chạy được gọi trực tiếp từ request handler hoặc một executor khác không thuộc chuỗi periodic registration đó.

Các tình huống dễ tạo nhiều nguồn kích hoạt:

- Ứng dụng tạo nhiều instance service và mỗi instance tự đăng ký cùng một job.
- Nhiều node trong cluster cùng chạy lịch mà không có cơ chế leader election hoặc distributed lock.
- Job vừa được scheduler gọi, vừa được endpoint quản trị kích hoạt thủ công.
- Một lần chạy retry được submit sang worker pool trong khi lần periodic tiếp theo tiếp tục được kích hoạt.

Nếu nghiệp vụ yêu cầu chỉ một lần xử lý trên toàn hệ thống, bảo đảm không chồng lặp của một `ScheduledFuture` trong một JVM là chưa đủ. Cần một cơ chế phối hợp liên tiến trình, ví dụ database lease, distributed lock hoặc phân công một node làm scheduler leader.

## 6. Dùng AtomicBoolean để bỏ qua kích hoạt trùng từ nhiều nguồn

Khi cùng một job có thể được kích hoạt bởi periodic scheduler và một nguồn khác, có thể dùng `AtomicBoolean` để chỉ cho phép một lần xử lý chạy tại một thời điểm trong cùng JVM:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class NonOverlappingJob implements Runnable {
    private final AtomicBoolean running = new AtomicBoolean(false);

    public void run() {
        if (!running.compareAndSet(false, true)) {
            // Đã có một lần chạy; bỏ qua trigger này.
            return;
        }

        try {
            performWork();
        } finally {
            running.set(false);
        }
    }

    private void performWork() {
        // Xử lý công việc.
    }
}
```

`compareAndSet(false, true)` là thao tác nguyên tử: chỉ một caller chuyển trạng thái từ rảnh sang đang chạy thành công. Các trigger đến trong lúc job đang chạy bị bỏ qua.

Đây là chính sách **skip while running**. Nó phù hợp khi một lần chạy mới chỉ cần xử lý trạng thái mới nhất và các trigger trùng không cần xếp hàng. Nếu mỗi trigger đại diện cho một công việc riêng không được mất, không được bỏ qua như ví dụ; cần queue hoặc cơ chế lưu công việc bền vững.

`AtomicBoolean` chỉ bảo vệ các trigger trong cùng một process. Hai instance ứng dụng trên hai máy có hai `AtomicBoolean` riêng, nên vẫn có thể chạy đồng thời.

### 6.1. Tránh reset cờ không nằm trong finally

Nếu `performWork()` ném exception mà cờ không được reset, mọi lần kích hoạt sau đều bị bỏ qua:

```java
if (running.compareAndSet(false, true)) {
    performWork();      // Nếu ném lỗi...
    running.set(false); // ...dòng này không chạy.
}
```

Luôn đặt thao tác giải phóng trạng thái trong `finally`. Nếu cần phân biệt job thất bại với job đang chạy, hãy lưu trạng thái và metrics riêng; đừng dùng một boolean duy nhất để biểu diễn toàn bộ lifecycle nghiệp vụ.

## 7. Tác vụ định kỳ ném exception sẽ ngừng các lần chạy sau

Một khác biệt quan trọng của periodic task: nếu một lần thực thi ném exception không được xử lý, các lần thực thi tiếp theo bị suppressed (không tiếp tục chạy).

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                refreshCache(); // Nếu ném RuntimeException...
            }
        },
        0,
        30,
        TimeUnit.SECONDS
);
```

Nếu `refreshCache()` ném exception ra khỏi `run()`:

- Lần thực thi hiện tại kết thúc bất thường.
- Periodic task không được lên lịch thực thi tiếp.
- `ScheduledFuture` chuyển sang trạng thái hoàn tất bất thường.
- Gọi `future.get()` sẽ ném `ExecutionException` với nguyên nhân gốc; với một periodic task vẫn chạy bình thường, `get()` không trả về sau từng chu kỳ mà tiếp tục chờ cho đến khi task bị hủy hoặc kết thúc bất thường.

### 7.1. Nếu lỗi tạm thời và muốn tiếp tục chu kỳ

Hãy bắt những exception dự kiến bên trong task, ghi nhận lỗi và áp dụng chính sách retry/backoff phù hợp:

```java
Runnable periodicJob = new Runnable() {
    public void run() {
        try {
            refreshCache();
            recordSuccess();
        } catch (RuntimeException ex) {
            recordFailure(ex);
            // Không ném lại nếu chính sách yêu cầu chu kỳ sau tiếp tục.
        }
    }
};

ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        periodicJob, 0, 30, TimeUnit.SECONDS);
```

Không bắt mọi `Throwable` rồi bỏ qua. Các lỗi nghiêm trọng như `OutOfMemoryError` không nên bị coi như lỗi nghiệp vụ thông thường. Nếu lỗi cho thấy trạng thái không còn an toàn, để task kết thúc bất thường và để tầng giám sát xử lý.

Nếu task tiếp tục sau lỗi, phải xác định trạng thái dữ liệu dở dang có thể được phục hồi ở lần sau hay không. Chỉ log rồi tiếp tục không đủ nếu thao tác trước đó đã tạo side effect một phần.

### 7.2. Theo dõi Future của periodic task

```java
if (future.isDone()) {
    try {
        future.get();
    } catch (java.util.concurrent.ExecutionException ex) {
        reportFailure(ex.getCause());
    } catch (java.util.concurrent.CancellationException ex) {
        recordCancelled();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
}
```

`isDone()` của periodic future thường vẫn là `false` khi lịch đang hoạt động. Nó trở thành `true` khi periodic task bị hủy hoặc kết thúc bất thường. Có thể giám sát trạng thái bằng metrics hoặc một thành phần theo dõi riêng thay vì polling bận.

## 8. Tác vụ lâu không nên chiếm worker scheduler của các job khác

`ScheduledThreadPoolExecutor` dùng một pool worker để chạy các task đã đến hạn. Với pool có một worker, một tác vụ định kỳ chạy lâu có thể làm các tác vụ độc lập khác bắt đầu trễ.

Ví dụ:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                generateLargeReport(); // Có thể mất vài phút.
            }
        },
        0, 1, TimeUnit.MINUTES);

scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                publishHealthMetric();
            }
        },
        0, 10, TimeUnit.SECONDS);
```

Nếu `generateLargeReport()` chiếm worker lâu, `publishHealthMetric()` có thể bị trễ dù chu kỳ của nó ngắn. Cần chọn một trong các cách:

- Dùng scheduler có nhiều worker nếu các job độc lập có thể chạy đồng thời.
- Tách lịch kích hoạt khỏi worker xử lý nặng: scheduler phát tín hiệu, worker pool xử lý.
- Tách executor theo nhóm công việc để một job dài không làm trễ job quan trọng khác.
- Giới hạn thời gian I/O và thời gian xử lý của từng lần chạy.

Tăng số worker không làm cùng một periodic registration chồng lặp, nhưng cho phép **các task khác nhau** chạy song song. Cần kiểm tra thread safety của tài nguyên dùng chung.

### 8.1. Scheduler chỉ phát trigger, worker pool làm việc nặng

Một mẫu tách vai trò:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);
ExecutorService workers = Executors.newFixedThreadPool(4);

Runnable trigger = new Runnable() {
    public void run() {
        workers.execute(new Runnable() {
            public void run() {
                performHeavyWork();
            }
        });
    }
};

scheduler.scheduleWithFixedDelay(
        trigger, 0, 30, TimeUnit.SECONDS);
```

Mẫu này tránh để scheduler trực tiếp làm việc nặng, nhưng **có thể tạo overlap**: worker pool nhận một task mới mỗi chu kỳ ngay cả khi task trước vẫn chạy. Nếu yêu cầu không chồng lặp, cần guard như `AtomicBoolean` ở phần 6 hoặc một cơ chế queue/coalescing có giới hạn.

Nếu dùng `AtomicBoolean`, hãy đặt guard quanh phần submit và thực thi sao cho cờ chỉ được reset sau khi worker hoàn tất, không phải ngay khi trigger vừa submit xong. Ví dụ:

```java
final AtomicBoolean running = new AtomicBoolean(false);

Runnable trigger = new Runnable() {
    public void run() {
        if (!running.compareAndSet(false, true)) {
            return; // Bỏ tick khi worker trước vẫn chạy.
        }

        try {
            workers.execute(new Runnable() {
                public void run() {
                    try {
                        performHeavyWork();
                    } finally {
                        running.set(false);
                    }
                }
            });
        } catch (RejectedExecutionException ex) {
            running.set(false);
            recordRejected(ex);
        }
    }
};
```

Trong ví dụ, cờ được reset trong worker sau khi công việc kết thúc; nếu submit bị từ chối thì reset ngay trong catch. Nếu worker pool có rejection handler âm thầm bỏ task, guard có thể bị giữ mãi vì worker không chạy để reset cờ. Do đó, dùng rejection policy báo rõ hoặc thiết kế completion callback bảo đảm giải phóng trạng thái.

## 9. Chọn chính sách khi một chu kỳ bị lỡ

Khi task lâu hơn chu kỳ, câu hỏi nghiệp vụ không chỉ là fixed rate hay fixed delay; còn phải quyết định **các tick bị lỡ có ý nghĩa gì**.

| Chính sách | Hành vi mong muốn | Cách triển khai gợi ý |
| --- | --- | --- |
| Chạy ngay khi có thể | Giữ cadence gần lịch, chấp nhận các lần chạy sát nhau | `scheduleAtFixedRate` với một periodic registration |
| Nghỉ sau khi hoàn tất | Không chạy dồn; luôn có khoảng nghỉ sau xử lý | `scheduleWithFixedDelay` |
| Bỏ qua trigger khi đang chạy | Chỉ xử lý một lần; trigger trùng không cần giữ | `AtomicBoolean` guard với skip |
| Gộp nhiều trigger | Nhiều lần kích hoạt khi bận chỉ cần một lần xử lý tiếp theo | Cờ pending/coalescing hoặc queue dung lượng 1 |
| Không được mất công việc | Mỗi yêu cầu là một đơn vị cần xử lý | Durable queue hoặc queue có giới hạn và backpressure |
| Chỉ một node được chạy | Lịch chạy phân tán trong cluster | Leader election, lease hoặc distributed lock |

Không chọn chính sách chỉ vì API dễ gọi. Ví dụ, báo cáo tổng hợp trạng thái mới nhất thường có thể gộp tick; xử lý từng hóa đơn hoặc sự kiện thì không được bỏ trigger nếu mỗi sự kiện là một công việc riêng.

## 10. Hủy periodic task và dừng scheduler

`scheduleAtFixedRate` và `scheduleWithFixedDelay` trả về `ScheduledFuture<?>`. Có thể hủy registration:

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        periodicJob, 0, 30, TimeUnit.SECONDS);

// Ngăn các lần thực thi tiếp theo.
future.cancel(false);
```

- `cancel(false)` ngăn lần chạy tiếp theo và không yêu cầu interrupt lần đang chạy.
- `cancel(true)` có thể yêu cầu interrupt thread đang chạy task.
- Hủy Future không thay thế việc shutdown scheduler nếu ứng dụng sở hữu scheduler.
- Nếu task đang chạy, cancellation không bảo đảm code đã thoát ngay; task cần hợp tác với interruption.

Khi ứng dụng dừng, owner cần ngừng producer, hủy các lịch không còn cần thiết và shutdown executor theo chính sách lifecycle. Không để các service mượn scheduler tự ý đóng scheduler dùng chung.

## 11. Những lỗi thường gặp

| Nhầm lẫn | Điều thực sự xảy ra | Cách xử lý |
| --- | --- | --- |
| Fixed rate tạo một thread mới cho mỗi tick | Các lần của cùng registration không chồng lặp | Hiểu lịch trễ và thời điểm lần tiếp theo |
| Task dài hơn period sẽ chạy song song với chính nó | Executor tuần tự hóa các lần của cùng periodic task | Không cần guard bổ sung nếu chỉ có một registration |
| Fixed rate tự bỏ mọi tick bị lỡ | Lần kế tiếp có thể bắt đầu sát sau lần trước để tiếp tục lịch | Xác định chính sách skip/coalesce riêng nếu cần |
| Fixed delay tính từ lúc bắt đầu lần trước | Delay bắt đầu sau khi lần trước kết thúc | Chọn theo thời gian nghỉ mong muốn |
| Hai lần đăng ký cùng Runnable vẫn không overlap | Hai periodic registration độc lập có thể chạy đồng thời | Chỉ đăng ký một lần hoặc dùng guard |
| Tăng pool size làm một task định kỳ chạy song song | Một periodic registration vẫn không overlap | Pool size chỉ giúp task khác chạy đồng thời |
| Task ném exception rồi lịch vẫn tiếp tục | Exception thoát khỏi periodic run sẽ suppress các lần sau | Bắt lỗi dự kiến và ghi nhận hoặc để task kết thúc có chủ đích |
| `get()` của periodic Future trả sau mỗi chu kỳ | Future chỉ hoàn tất khi bị cancel hoặc task kết thúc bất thường | Dùng metrics/trạng thái để quan sát hoạt động |
| `get(timeout)` timeout nghĩa task đã dừng | Task có thể vẫn đang chạy | Xử lý timeout và cancellation riêng |
| Scheduler một worker phù hợp cho mọi loại job | Job lâu có thể làm trễ các job khác | Tách pool hoặc tăng worker theo mức cô lập cần thiết |
| AtomicBoolean bảo vệ toàn cluster | Nó chỉ bảo vệ trong một JVM | Dùng distributed coordination nếu cần |
| Scheduler bảo đảm đúng giờ tuyệt đối | Thread scheduling và tải hệ thống có thể gây trễ | Dùng scheduler calendar phù hợp và theo dõi độ trễ |

## 12. Bài tập thực hành

### Bài 1 — Chọn fixed rate hay fixed delay

Một tác vụ đồng bộ dữ liệu mất từ 5 đến 40 giây. Nghiệp vụ yêu cầu luôn nghỉ ít nhất 15 giây sau khi mỗi lần đồng bộ kết thúc.

**Đáp án:** dùng `scheduleWithFixedDelay` với delay 15 giây. Fixed rate không bảo đảm khoảng nghỉ sau khi lần chạy kết thúc; nếu lịch bị trễ, lần sau có thể bắt đầu ngay.

### Bài 2 — Task chạy lâu hơn period

Một periodic task được đăng ký một lần với `scheduleAtFixedRate`, period 10 giây, nhưng một lần chạy mất 25 giây. Hai lần thực thi của cùng registration có chạy đồng thời không?

**Đáp án:** không. Lần kế tiếp bắt đầu trễ; nếu lịch đã bị trễ, nó có thể bắt đầu ngay sau khi lần trước kết thúc. Không có overlap giữa các lần của cùng periodic registration.

### Bài 3 — Cùng Runnable đăng ký hai lần

Một object `Runnable` được gửi vào `scheduleAtFixedRate` hai lần trên scheduler có hai worker. Có thể có hai lần `run()` đồng thời không?

**Đáp án:** có. Đây là hai periodic registration khác nhau. Bảo đảm không overlap chỉ áp dụng cho các lần thực thi trong cùng registration. Dùng một registration hoặc guard nguyên tử nếu nghiệp vụ cần skip khi đang chạy.

### Bài 4 — Vì sao lịch ngừng sau một lần lỗi?

Một periodic task ném `RuntimeException` ở lần chạy thứ ba. Vì sao các lần tiếp theo không chạy?

**Đáp án:** exception không được bắt làm periodic computation kết thúc bất thường; executor suppress các lần thực thi tiếp theo và Future hoàn tất exceptional. Nếu lỗi có thể phục hồi và cần tiếp tục, bắt exception dự kiến trong `run()`, ghi nhận và áp dụng chính sách retry rõ ràng.

### Bài 5 — Scheduler trigger và worker pool

Scheduler gửi một tác vụ nặng sang worker pool mỗi 20 giây. Tác vụ mất 45 giây. Vì sao có thể có overlap dù periodic trigger chỉ có một registration?

**Đáp án:** periodic `run()` chỉ submit task rồi kết thúc nhanh; lần trigger tiếp theo có thể submit task mới trong khi worker trước vẫn chạy. Muốn không overlap, guard phải được giữ đến khi worker hoàn tất hoặc dùng queue/coalescing phù hợp.

## Ghi nhớ

- `scheduleAtFixedRate` giữ nhịp theo các thời điểm bắt đầu dự kiến; khi task chạy lâu, lần tiếp theo bị trễ và có thể nối sát sau lần trước.
- `scheduleWithFixedDelay` bắt đầu đếm delay sau khi lần chạy trước kết thúc; phù hợp khi cần khoảng nghỉ sau công việc.
- Các lần thực thi của **cùng một periodic registration** không chồng lặp, kể cả khi task lâu hơn period.
- Đăng ký cùng Runnable nhiều lần, kích hoạt thủ công hoặc submit sang worker pool có thể tạo các lần xử lý độc lập chạy đồng thời.
- Nếu cần skip hoặc coalesce trigger, thiết kế chính sách rõ ràng; `AtomicBoolean` chỉ bảo vệ trong một JVM.
- Exception thoát khỏi periodic task sẽ suppress các lần chạy tiếp theo; bắt lỗi dự kiến và quan sát Future/metrics theo chính sách.
- Tách scheduler khỏi worker pool khi công việc nặng có thể làm trễ job khác; nếu tách, phải kiểm soát overlap ở tầng worker.
- Lập lịch không bảo đảm thời gian thực tuyệt đối. Chọn chính sách theo yêu cầu nghiệp vụ, theo dõi độ trễ và quản lý cancellation/lifecycle rõ ràng.
