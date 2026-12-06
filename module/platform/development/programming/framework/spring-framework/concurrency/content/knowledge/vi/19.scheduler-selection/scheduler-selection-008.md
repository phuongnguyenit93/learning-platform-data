# Tách bộ lập lịch khỏi nhóm luồng xử lý khi cần kiểm soát hai loại tải

Một hệ thống có thể phát tín hiệu đúng mỗi giây nhưng vẫn xử lý công việc chậm hàng phút. Ngược lại, worker có thể còn rảnh trong khi một tác vụ dài chiếm thread lập lịch và làm các tác vụ khác khởi chạy muộn. Hai hiện tượng này thuộc hai năng lực khác nhau: **quyết định khi nào công việc đến hạn** và **cung cấp tài nguyên để thực hiện công việc**.

Trong chương **Chọn scheduler** của **Spring Concurrency (`SPRING_CONCURRENCY`)**, bài này trình bày khi nào nên tách `TaskScheduler` khỏi `TaskExecutor`, cách nối hai thành phần và những hợp đồng phải xác định lại khi việc lập lịch chỉ còn làm nhiệm vụ giao việc. Nội dung liên hệ với `@Scheduled`, `@Async`, xử lý quá tải, timeout, ngữ cảnh và trạng thái bean; các giới hạn đó vẫn cần thiết dù worker sử dụng platform threads hay virtual threads.

## 1. Scheduler và worker trả lời hai câu hỏi khác nhau

**Scheduler** quản lý thời điểm: một tác vụ đến hạn lúc nào, khi nào cần gọi callback tiếp theo và một lịch đăng ký còn hoạt động hay đã bị hủy.

**Worker executor** quản lý thực thi: công việc có được nhận hay không, phải đợi trong hàng đợi bao lâu và bao nhiêu công việc được chạy đồng thời.

| Thành phần | Đầu vào | Công việc chính | Dấu hiệu quá tải cần quan sát |
|---|---|---|---|
| Scheduler | Thời điểm, khoảng lặp hoặc biểu thức cron | Gọi callback khi lịch đến hạn | Callback bắt đầu muộn, thread lập lịch bị giữ lâu |
| Dispatcher | Một lần gọi callback | Kiểm tra điều kiện nhận và giao việc | Bỏ qua, gộp, từ chối hoặc giao việc thất bại |
| Worker executor | Đơn vị công việc đã được nhận | Xếp hàng và thực thi thân tác vụ | Queue dài, chờ lâu, từ chối, quá nhiều tác vụ đồng thời |
| Tài nguyên nghiệp vụ | Truy vấn, HTTP, CPU, dữ liệu chung | Hoàn thành thao tác thực tế | Connection cạn, API đích chậm, CPU đầy, tranh khóa |

Dispatcher không nhất thiết là một framework riêng. Nó có thể chỉ là method `@Scheduled` làm một ít kiểm tra rồi gọi `executor.execute(...)`.

Tách hai thành phần cho phép điều chỉnh chúng độc lập. Điều đó không tự làm năng lực xử lý tăng lên: scheduler và worker vẫn có thể dùng chung CPU, heap, connection pool và dịch vụ hạ nguồn.

## 2. Hai mô hình thực thi

### 2.1. Scheduler chạy trực tiếp toàn bộ công việc

```text
Thread scheduler:
  đến hạn -> đọc dữ liệu -> gọi HTTP -> ghi kết quả -> method trả về
```

Một method `@Scheduled` đồng bộ thông thường có thể chạy toàn bộ logic trên thread của scheduler được cấu hình cho nó. Khi method chờ HTTP hoặc JDBC, thread đó vẫn bị giữ trong vòng đời lần thực thi.

Mô hình này có ưu điểm:

- Ít thành phần, dễ theo dõi thời điểm bắt đầu và kết thúc.
- Hợp đồng lịch gắn trực tiếp với thân method.
- Có thể phù hợp với tác vụ ngắn, ít lịch và tải đã được kiểm soát.

Nhược điểm xuất hiện khi một scheduler hữu hạn phải phục vụ nhiều công việc dài. Một công việc có thể giữ thread trong nhiều giây trong khi callback của công việc khác đã đến hạn. Thêm thread scheduler có thể giảm cạnh tranh ở đây, nhưng cũng tăng số thân tác vụ nghiệp vụ được phép chạy đồng thời.

### 2.2. Scheduler chỉ giao việc, worker thực hiện thân tác vụ

```text
Thread scheduler:
  đến hạn -> kiểm tra -> submit -> callback trả về
                            |
                            v
Worker executor:
  nhận hoặc từ chối -> có thể xếp hàng -> xử lý -> ghi kết quả
```

Thread scheduler được trả lại sớm nếu thao tác giao việc ngắn và không blocking. Tác vụ nghiệp vụ dài được điều khiển bằng giới hạn riêng của worker.

Đổi lại, một lần callback trả về không còn chứng minh công việc đã hoàn tất. Từ thời điểm này, ứng dụng phải phân biệt tối thiểu:

```text
Lịch đến hạn
    != đã nhận công việc
    != đã bắt đầu xử lý
    != đã xử lý thành công
```

Nếu log `success` ngay sau `execute(...)`, log đó chỉ phản ánh việc gọi submission không báo thất bại theo cách đang dùng; nó không chứng minh nghiệp vụ thành công.

## 3. Khi nào việc tách có ích?

Cân nhắc tách khi có một hoặc nhiều nhu cầu sau:

- Có nhiều lịch, trong đó vài công việc có thời gian xử lý dài hoặc biến động lớn.
- Cần giới hạn số lời gọi đồng thời tới database hoặc API đích độc lập với số callback lập lịch.
- Muốn nhóm tác vụ CPU và nhóm tác vụ chờ I/O có executor khác nhau.
- Cần theo dõi riêng độ trễ phát lịch và thời gian chờ thực thi.
- Cần chính sách nhận việc rõ ràng: bỏ lần chạy mới, gộp nhiều tín hiệu hoặc chuyển vào hàng đợi bền vững.
- Một callback đến hạn phải tiếp tục được quan sát ngay cả khi worker đang đầy, để ghi nhận quá tải hoặc áp dụng chính sách bỏ qua.

Không nhất thiết tách mọi tác vụ. Một tác vụ ngắn, ít cạnh tranh, với yêu cầu “xong lần trước rồi mới chờ và chạy lần sau” có thể dễ hiểu hơn khi thực thi trực tiếp trên scheduler phù hợp.

Một dấu hiệu đáng chú ý là cấu hình scheduler đang phải đồng thời đáp ứng hai mục tiêu mâu thuẫn: tăng pool để tránh trễ lịch, nhưng giảm pool để bảo vệ database. Việc tách giúp biểu diễn hai giới hạn đó bằng hai cấu hình riêng.

## 4. Hợp đồng thời gian thay đổi ngay khi callback chỉ còn giao việc

### 4.1. fixedDelay tính theo việc hoàn tất callback được lập lịch

Xét method trực tiếp:

```java
@Scheduled(fixedDelay = 1_000)
public void run() {
    processBatch(); // Giả sử mất 5 giây.
}
```

Với cách thực thi đồng bộ thông thường, khoảng delay được tính sau khi lần gọi method kết thúc. Nếu lần chạy mất 5 giây và delay là 1 giây, lần tiếp theo dự kiến bắt đầu sau đó khoảng 1 giây, còn chịu độ trễ thực thi của hệ thống.

Nếu sửa thành:

```java
@Scheduled(fixedDelay = 1_000)
public void dispatch() {
    worker.execute(this::processBatch);
}
```

callback có thể trả về sau vài mili giây. Khoảng delay tiếp theo được tính từ lúc `dispatch()` kết thúc, không phải từ lúc `processBatch()` của worker kết thúc. Sau khoảng 1 giây, hệ thống có thể giao thêm một công việc dù công việc trước vẫn đang chạy.

| Thuộc tính | Chạy trực tiếp | Callback giao việc |
|---|---|---|
| Công việc mà lịch quan sát | Toàn bộ thân method nghiệp vụ | Thân method dispatcher |
| Điểm kết thúc để tính fixedDelay | Method nghiệp vụ trả về | Dispatcher trả về |
| Nhiều thân tác vụ có thể tồn tại đồng thời | Phụ thuộc các đăng ký lịch và cơ chế thực thi | Có thể có nếu không thêm điều kiện kiểm soát |
| Exception mà scheduler có thể thấy trực tiếp | Exception thoát khỏi callback | Lỗi submission; lỗi worker xuất hiện ở luồng khác |

Nếu yêu cầu nghiệp vụ là **hoàn thành xử lý rồi mới đợi 1 giây**, chỉ đổi sang dispatcher không giữ được yêu cầu đó. Có thể giữ mô hình trực tiếp hoặc xây dựng cơ chế đăng ký lần chạy kế tiếp sau khi worker thực sự hoàn tất. Cơ chế tự đăng ký lại còn phải xử lý lỗi, shutdown và quyền sở hữu lịch.

### 4.2. fixedRate không phải cam kết công việc hoàn thành đúng nhịp

`fixedRate` thể hiện nhịp lập lịch dự kiến. Nó không tạo thêm CPU, worker hay connection khi công việc chậm hơn nhịp phát sinh.

Khi callback chỉ submit, scheduler có thể phát công việc đều trong lúc queue worker tăng liên tục. Những đặc tính ngăn chạy chồng lấn của một periodic runnable trong executor lập lịch bên dưới cũng chỉ áp dụng cho runnable đó; chúng không tự ngăn các runnable con đã giao sang executor khác chạy đồng thời.

Với cron, cần xác định cách scheduler và trigger xử lý thời điểm bị lỡ. Không được mặc nhiên hiểu rằng mỗi mốc cron sẽ trở thành một bản ghi nghiệp vụ bền vững và được chạy bù đầy đủ sau khi ứng dụng ngừng hoạt động.

### 4.3. Kết hợp @Scheduled và @Async cũng cần cùng sự thận trọng

Việc chuyển method lập lịch sang cơ chế bất đồng bộ có thể làm thời gian callback trả về khác với thời gian công việc hoàn thành. Những vấn đề về chồng lấn, exception và admission vẫn tồn tại.

Nếu cần kiểm soát rõ từng bước, một dispatcher gọi executor được đặt tên thường dễ thể hiện hợp đồng hơn việc dựa vào nhiều annotation mà không chỉ rõ nơi thực thi và cách nhận việc.

## 5. Chọn chính sách khi lần đến hạn mới xuất hiện

Trước khi viết code, hãy quyết định “một lần đến hạn” có ý nghĩa gì với nghiệp vụ.

| Chính sách | Hành vi khi công việc trước chưa xong | Phù hợp khi |
|---|---|---|
| Cho chạy chồng lấn | Nhận thêm nếu còn dung lượng | Các đơn vị độc lập, giới hạn đồng thời đã rõ |
| Bỏ lần mới | Không tạo thêm công việc | Một lần quét dữ liệu mới sẽ nhìn thấy trạng thái mới nhất |
| Gộp tín hiệu | Ghi nhớ cần chạy thêm một lần sau khi xong | Nhiều tick chỉ biểu thị “có thể cần cập nhật” |
| Xếp hàng hữu hạn | Giữ một số lần đến hạn trong bộ nhớ | Có thể chấp nhận chờ ngắn và mất khi tiến trình chết |
| Ghi nhận bền vững | Lưu đơn vị công việc vào kho hoặc queue bền vững | Mỗi mốc nghiệp vụ cần được theo dõi và khôi phục |

**Bỏ lần mới** khác **gộp tín hiệu**. Bỏ lần mới không lưu lời hứa chạy bù. Gộp thường cần thêm trạng thái “còn một lượt đang chờ” và cơ chế bảo đảm trạng thái đó được xử lý sau khi lượt hiện tại kết thúc.

Nếu mỗi mốc đại diện cho một kỳ đối soát khác nhau, chỉ dùng `Runnable` trong queue bộ nhớ có thể không đủ. Nên mang theo định danh kỳ xử lý, trạng thái và khóa chống trùng ở lớp nghiệp vụ. Khi đó scheduler đóng vai trò phát hiện hoặc tạo các kỳ cần xử lý.

## 6. Cấu hình Spring với scheduler và worker riêng

Ví dụ sau dùng platform threads và tách rõ hai bean:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.SchedulingConfigurer;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.scheduling.config.ScheduledTaskRegistrar;

@Configuration
@EnableScheduling
public class JobExecutionConfiguration implements SchedulingConfigurer {
    @Bean
    public ThreadPoolTaskScheduler triggerScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("trigger-");
        return scheduler;
    }

    @Bean("jobWorkerExecutor")
    public ThreadPoolTaskExecutor jobWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("job-worker-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }

    @Override
    public void configureTasks(ScheduledTaskRegistrar registrar) {
        registrar.setScheduler(triggerScheduler());
    }
}
```

Các giá trị 2, 4 và 8 chỉ minh họa cách tách cấu hình. Cần chọn lại bằng thời gian xử lý, nhịp phát sinh, tài nguyên hạ nguồn và yêu cầu latency thực tế.

Ở đây, `SchedulingConfigurer` chỉ định rõ scheduler dùng cho đăng ký tác vụ. `@Bean` trong cấu hình này được Spring quản lý, bao gồm khởi tạo và hủy bean theo vòng đời ứng dụng. Không cần gọi `initialize()` thủ công trong các method tạo bean trên.

Không nên coi pool của scheduler là giới hạn tiếp nhận cho thân nghiệp vụ: callback có thể submit nhiều việc sang worker theo thời gian. Tương tự, queue của worker phải được giới hạn và có chính sách khi đầy. Đặt một queue rất lớn chỉ dời biểu hiện quá tải từ exception sang thời gian chờ và bộ nhớ.

## 7. Dispatcher minh họa: tối đa một lượt của một job trong JVM

Giả sử `ReconciliationService` là một Spring bean có method `runOneBatch()`. Method này thực hiện toàn bộ một lượt đối soát đồng bộ: chỉ trả về khi lượt đó đã hoàn tất hoặc thất bại.

Chính sách chọn cho ví dụ:

- Nếu đã có một lượt đang xếp hàng hoặc đang chạy, bỏ tick mới.
- Nếu worker từ chối submission, giải phóng quyền nhận lượt và ghi nhận lỗi nhận việc.
- Nếu nghiệp vụ thất bại, ghi lỗi tại worker và giải phóng quyền nhận lượt khi thân tác vụ thoát.
- Tick đã bỏ không được lưu để chạy bù.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ReconciliationDispatcher {
    private static final Logger LOG =
            Logger.getLogger(ReconciliationDispatcher.class.getName());

    private final AtomicBoolean inFlight = new AtomicBoolean(false);
    private final TaskExecutor worker;
    private final ReconciliationService service;

    public ReconciliationDispatcher(
            @Qualifier("jobWorkerExecutor") TaskExecutor worker,
            ReconciliationService service) {
        this.worker = worker;
        this.service = service;
    }

    @Scheduled(fixedDelayString = "${jobs.reconcile.tick-ms:1000}")
    public void tick() {
        if (!inFlight.compareAndSet(false, true)) {
            // Trong hệ thống thật: tăng counter skipped_already_in_flight.
            return;
        }

        try {
            worker.execute(this::runOnWorker);
        } catch (TaskRejectedException ex) {
            inFlight.set(false);
            // Trong hệ thống thật: tăng counter rejected.
            LOG.log(Level.WARNING, "Worker từ chối lượt đối soát", ex);
        } catch (RuntimeException ex) {
            inFlight.set(false);
            // Lỗi submission ngoài trường hợp từ chối dự kiến.
            throw ex;
        }
    }

    private void runOnWorker() {
        try {
            service.runOneBatch();
            // Chỉ tại đây mới ghi nhận completed_success.
        } catch (Exception ex) {
            // Trong hệ thống thật: tăng counter failed và áp dụng retry policy.
            LOG.log(Level.SEVERE, "Lượt đối soát thất bại", ex);
        } finally {
            inFlight.set(false);
        }
    }
}
```

`AtomicBoolean` cần thiết vì scheduler và worker cùng truy cập trạng thái. `compareAndSet(false, true)` đặt quyền nhận việc trước khi submission; nếu chỉ kiểm tra rồi gán bằng hai thao tác rời nhau, các lời gọi đồng thời có thể cùng nhận một lượt.

Tên `inFlight` bao gồm cả thời gian ở queue. Tác vụ chưa bắt đầu cũng đã giữ quyền, nhờ vậy tick sau không liên tục xếp thêm các lượt của cùng job.

### Giới hạn của ví dụ

Đây là kiểm soát **cục bộ trên một đối tượng dispatcher trong một JVM**. Nó không tạo khóa dùng chung giữa nhiều replica. Mỗi replica có thể có `inFlight = false` của riêng mình và cùng chạy đối soát.

Ngoài ra:

- Nếu `runOneBatch()` tự khởi động công việc bất đồng bộ rồi trả về ngay, cờ được xóa quá sớm. Hợp đồng đồng bộ của service là một phần quan trọng của ví dụ.
- Nếu JVM dừng đột ngột, cờ và các tác vụ trong queue không được lưu bền vững.
- Nếu một tác vụ đã được nhận nhưng bị loại khỏi queue trước khi bắt đầu, khối `finally` trong thân nó không chạy. Cơ chế hủy, shutdown hoặc quản lý task phải tính đến việc giải phóng trạng thái tương ứng.
- Nếu công việc treo mãi, cờ tiếp tục giữ trạng thái đang có lượt. Cần timeout ở thao tác blocking và đường quan sát tác vụ chạy quá lâu.
- Nếu gặp lỗi nghiêm trọng ngoài `Exception`, `finally` vẫn là nơi giải phóng cờ khi luồng thực thi thoát qua khối này; điều đó không biến lỗi nghiêm trọng thành kết quả nghiệp vụ thành công.

Một hệ thống cần khôi phục và kiểm soát nhiều instance thường cần mô hình trạng thái công việc trong kho dùng chung, cơ chế claim phù hợp và thao tác nghiệp vụ có tính idempotent. Khóa phân tán có thời hạn cũng cần xử lý tình huống chủ cũ tiếp tục chạy sau khi lease hết hạn.

## 8. Hai cách vô tình nối tải worker trở lại scheduler

### 8.1. CallerRunsPolicy có thể khiến scheduler chạy thân tác vụ

Nếu worker dùng `CallerRunsPolicy`, khi executor quá tải trong điều kiện policy cho phép, chính thread gọi submission có thể thực hiện task.

Trong mô hình này, thread gọi là thread scheduler:

```text
Worker đầy
  -> scheduler gọi execute(...)
  -> rejection policy chạy task ngay trên scheduler
  -> scheduler bị giữ bởi JDBC/HTTP/CPU của nghiệp vụ
```

Cơ chế này có thể là một lựa chọn tạo sức ép ngược trong thiết kế khác. Nhưng nó phá vỡ giả định “callback luôn trả về nhanh” nếu bạn dùng việc tách pool để bảo vệ độ đúng giờ của scheduler.

Ví dụ trên chọn `AbortPolicy` để đường quá tải hiện rõ bằng lỗi submission. Hệ thống phải ghi nhận và quyết định xử lý lỗi đó; không thể xem việc từ chối là một lượt đã hoàn thành.

### 8.2. Blocking khi nhận việc cũng giữ thread scheduler

Một dispatcher vẫn có thể chặn dù không dùng `CallerRunsPolicy`, chẳng hạn:

- Gọi `put()` vào một blocking queue đang đầy.
- Gọi `semaphore.acquire()` khi không còn permit.
- Chờ `future.get()` hoặc `join()` sau khi submit.
- Gọi database hoặc HTTP để kiểm tra điều kiện nhận trong thời gian dài.

Nếu mục tiêu là callback ngắn, cần giới hạn thời gian của cả bước nhận việc. Có thể dùng thao tác thử nhận ngay hoặc chờ hữu hạn rồi áp dụng chính sách bỏ qua/từ chối. Việc chọn bỏ hay đợi phải xuất phát từ ý nghĩa nghiệp vụ của tick.

## 9. Tính năng lực worker độc lập với nhịp scheduler

Giả sử cứ 1 giây có một đơn vị công việc mới, mỗi đơn vị mất trung bình 8 giây trên worker và hệ thống cho phép 4 công việc độc lập chạy đồng thời.

Mô hình đơn giản cho biết:

```text
Tốc độ phát sinh:      1 công việc/giây
Năng lực worker:      4 / 8 = 0,5 công việc/giây
Phần tồn đọng tăng:   khoảng 0,5 công việc/giây
```

Các con số này giả định thời gian xử lý ổn định và không tăng khi chạy đồng thời. Trong thực tế, tranh connection, CPU hoặc API quota có thể khiến năng lực thấp hơn.

Tăng scheduler từ 2 lên 10 thread không thay đổi phép tính năng lực worker. Tăng queue từ 8 lên 800 có thể kéo dài thời gian hệ thống tích lũy công việc trước khi từ chối, nhưng không sửa được mất cân bằng tốc độ.

Những lựa chọn hợp lý phụ thuộc hợp đồng:

- Giảm lượng công việc phát sinh hoặc giãn nhịp.
- Giảm thời gian xử lý mỗi đơn vị.
- Tăng đồng thời khi tài nguyên hạ nguồn còn khả năng phục vụ.
- Bỏ hoặc gộp tick khi chỉ cần cập nhật trạng thái mới nhất.
- Lưu backlog bền vững khi mỗi đơn vị đều cần được xử lý và chấp nhận hoàn thành trễ.

Nếu dùng chính sách một lượt đang tồn tại như ví dụ dispatcher, các tick mới bị bỏ khi lượt trước chưa hoàn tất. Khi đó không có cam kết một lượt xử lý cho mỗi tick. Metric `skipped` thể hiện điều này, không nên bị ẩn trong một metric “scheduler vẫn chạy bình thường”.

## 10. Exception, timeout và retry phải thuộc đúng giai đoạn

### 10.1. Tách lỗi nhận việc khỏi lỗi thực thi

Có hai đường lỗi khác nhau:

```text
Lỗi nhận việc:
  scheduler -> dispatcher -> submit bị từ chối

Lỗi thực thi:
  submit thành công -> worker chạy -> nghiệp vụ ném exception
```

`try/catch` quanh `worker.execute(...)` không bắt được exception phát sinh sau đó trong worker. Ngược lại, `try/catch` trong thân task không xử lý được việc task chưa từng được executor nhận.

Nếu dùng `submit(...)` và lấy `Future`, exception thực thi thường được chuyển qua kết quả future. Nếu không theo dõi kết quả, đường lỗi có thể bị bỏ qua. Cần quyết định ai sở hữu việc quan sát kết quả: wrapper task, thành phần quản lý job hoặc callback hoàn tất.

### 10.2. Timeout không đồng nghĩa tác vụ đã dừng

Một bộ đếm timeout có thể kết luận rằng lượt chạy đã vượt thời hạn, nhưng công việc JDBC hoặc HTTP bên dưới vẫn còn diễn ra nếu chưa có cơ chế dừng phù hợp.

Không nên xóa `inFlight` chỉ vì timer báo hết hạn trong khi thân task còn chạy. Tick tiếp theo có thể bắt đầu một lượt mới và tạo chồng lấn ngoài ý muốn. Cần phân biệt:

- Đánh dấu kết quả quá hạn.
- Yêu cầu hủy hoặc interrupt.
- Thao tác I/O thực sự kết thúc.
- Giải phóng connection, lock và quyền nhận lượt.

Timeout ở client, transaction hoặc thao tác truy cập tài nguyên cần được chọn phù hợp. Interrupt là một tín hiệu phối hợp; khả năng phản ứng phụ thuộc code và thư viện.

### 10.3. Retry cũng tạo thêm tải

Nếu mỗi tick thất bại lại tạo nhiều retry trong khi tick mới vẫn tới đều, worker có thể bị lấp bởi cả công việc mới và công việc thử lại.

Retry cần có giới hạn số lần, thời gian chờ, điều kiện lỗi được retry và cách tránh xử lý trùng. Không nên đặt `sleep()` dài trong callback scheduler để chờ retry. Nếu một lần thử có thể đã tạo tác dụng bên ngoài rồi mới báo lỗi, tính idempotent của nghiệp vụ là điều cần xem xét trước khi lặp lại.

## 11. Ngữ cảnh và tài nguyên không tự đi theo việc giao task

Khi dispatcher giao việc sang worker, thread thay đổi. Những thông tin gắn với thread như MDC, security context hoặc transaction không mặc nhiên được chuyển sang theo ý nghĩa mong muốn.

Một tác vụ định kỳ thường không có request HTTP đang hoạt động. Nên tạo ngữ cảnh riêng cho mỗi lượt, chẳng hạn:

- Tên job và định danh lượt thực thi.
- Thời điểm dự kiến của kỳ nghiệp vụ, nếu có ý nghĩa.
- Thời điểm được nhận, bắt đầu và hoàn tất.
- Thông tin partition hoặc tenant được truyền rõ bằng dữ liệu.

Nếu dùng `TaskDecorator` hay cơ chế truyền context, cần bảo đảm dọn context sau khi task kết thúc để worker dùng lại không mang dữ liệu của lượt trước. Đừng chỉ sao chép mọi `ThreadLocal` mà không xác định chúng có hợp lệ ở worker hay không.

Transaction cho xử lý nghiệp vụ nên có ranh giới rõ ở phía service được worker gọi qua Spring proxy phù hợp. Mở transaction ở callback rồi submit công việc không tự làm công việc ở thread khác tham gia transaction đó.

Với virtual threads, cơ chế lập lịch có thể hỗ trợ nhiều công việc chờ hơn về mặt chi phí thread. Tuy nhiên, giới hạn connection, CPU, quota và số lượt của một job vẫn cần được biểu diễn. Tách hai loại tải là quyết định kiến trúc về trách nhiệm và giới hạn, không chỉ là quyết định chọn loại thread.

## 12. Quan sát riêng bốn mốc thời gian

Nên phân biệt các mốc sau nếu hệ thống có yêu cầu theo dõi lịch:

```text
T_due       : thời điểm dự kiến cần kích hoạt
T_callback  : dispatcher thực sự bắt đầu
T_start     : thân nghiệp vụ thực sự bắt đầu trên worker
T_end       : thân nghiệp vụ thực sự kết thúc
```

Từ đó có các đại lượng khác nhau:

| Đại lượng | Cách hiểu | Thường giúp phát hiện |
|---|---|---|
| `T_callback - T_due` | Độ trễ kích hoạt | Scheduler thiếu khả năng phục vụ, JVM bị dừng, CPU cạnh tranh |
| `T_start - thời điểm submit` | Thời gian chờ worker | Queue worker dài hoặc worker bị chiếm lâu |
| `T_end - T_start` | Thời gian thực hiện | Nghiệp vụ, database, HTTP, CPU hoặc lock chậm |
| `T_end - T_due` | Độ trễ hoàn tất so với kỳ dự kiến | Tác động tổng hợp lên mục tiêu nghiệp vụ |

Annotation `@Scheduled` không tự cung cấp đầy đủ mọi mốc cho code nghiệp vụ. Muốn đo `T_due` chính xác cần quản lý hoặc ghi nhận thời điểm dự kiến trong cơ chế lập lịch hay dữ liệu kỳ công việc. Đừng lấy thời điểm callback bắt đầu rồi gọi đó là thời điểm dự kiến, vì như vậy độ trễ kích hoạt luôn bị che mất.

Ngoài thời gian, cần có các bộ đếm:

- Số lần đến hạn quan sát được.
- Số task được nhận, bị từ chối, bị bỏ do đang có lượt và bị hủy.
- Số lượt thành công, thất bại và vượt thời hạn.
- Active worker, queue depth và tuổi công việc lâu nhất trong queue.
- Mức dùng CPU, connection pool và lỗi của dịch vụ đích.

Metric và log nên có tên job, nhưng không dùng một định danh lượt khác nhau làm nhãn metric có số lượng giá trị không giới hạn. Định danh chi tiết phù hợp hơn trong log hoặc trace.

## 13. Shutdown cũng cần hai giai đoạn

Khi dừng ứng dụng, cần phân biệt **ngừng tạo thêm lượt** và **kết thúc công việc đã nhận**.

Một thiết kế shutdown có chủ đích thường đi theo hướng:

1. Ngừng nguồn phát lịch hoặc khóa đường nhận lượt mới.
2. Quyết định công việc còn trong queue được xử lý tiếp, hủy hay đưa về trạng thái có thể khôi phục.
3. Cho công việc đang chạy một khoảng thời gian hữu hạn để hoàn tất hoặc phản ứng với yêu cầu dừng.
4. Ghi nhận các lượt chưa có kết quả cuối cùng theo mô hình lưu trạng thái của hệ thống.

Chỉ đặt thời gian đợi shutdown trên worker chưa chứng minh thứ tự này đã được bảo đảm giữa mọi bean. Cần kiểm tra vòng đời, quan hệ phụ thuộc và cấu hình thực tế của ứng dụng.

Trong lúc shutdown, submission có thể bị từ chối vì executor không còn nhận việc, dù queue chưa từng đầy trong vận hành bình thường. Đường xử lý từ chối vẫn phải hoạt động. Queue trong bộ nhớ cũng không trở thành bền vững chỉ vì có graceful shutdown; tiến trình vẫn có thể chết ngoài dự kiến.

## 14. Các lỗi thiết kế thường gặp

| Thiết kế | Hậu quả | Hướng điều chỉnh |
|---|---|---|
| Tách worker nhưng gọi `join()` ngay trong callback | Scheduler vẫn bị giữ cho tới khi xử lý xong | Giữ mô hình trực tiếp có chủ đích hoặc dùng hoàn tất bất đồng bộ với quyền sở hữu kết quả rõ |
| Dùng queue không giới hạn để tránh từ chối | Backlog và độ trễ tăng khó kiểm soát | Giới hạn queue, đo tuổi task, xác định admission policy |
| Dùng CallerRuns nhưng giả định scheduler luôn rảnh | Thân nghiệp vụ quay lại chạy trên thread lập lịch | Chọn rejection policy phù hợp mục tiêu cách ly |
| Log thành công sau submission | Báo thành công trước khi nghiệp vụ thực thi | Phân biệt accepted, started và completed |
| Đổi fixedDelay sang dispatcher mà không kiểm tra chồng lấn | Nhiều lượt xử lý cùng dữ liệu | Định nghĩa lại hợp đồng và thêm kiểm soát phù hợp |
| Dùng boolean thường để kiểm tra lượt đang chạy | Race và vấn đề hiển thị giữa thread | Dùng cơ chế nguyên tử hoặc đồng bộ hóa đúng |
| Coi AtomicBoolean là khóa toàn cụm | Mỗi replica vẫn có thể chạy một lượt | Dùng mô hình phối hợp dùng chung khi yêu cầu nghiệp vụ cần |
| Xóa cờ khi timeout mà task chưa dừng | Lượt mới chạy cùng lượt cũ | Gắn giải phóng quyền với kết thúc thực tế và mô hình hủy |
| Tăng scheduler để sửa queue worker dài | Không xử lý đúng nút thắt | Đo worker và tài nguyên hạ nguồn trước khi tăng tải |

## 15. Tự kiểm tra quyết định kiến trúc

**Một job mất 20 giây, tick mỗi giây và chỉ cần quét dữ liệu mới nhất.** Có thể chọn một lượt đang tồn tại và bỏ tick trong thời gian đó. Cần chấp nhận rằng không có 20 lượt chạy bù sau khi job xong.

**Mỗi 5 phút phải xử lý riêng một kỳ, không được bỏ kỳ khi ứng dụng restart.** Tick cần gắn với mô hình kỳ công việc được lưu bền vững và có cơ chế phát hiện kỳ chưa hoàn tất. Một scheduler trong tiến trình và queue bộ nhớ chưa đủ để cam kết yêu cầu này.

**Nhiều lịch đều bị muộn, nhưng worker vẫn rảnh.** Kiểm tra callback có đang chạy nghiệp vụ, chờ lock, chờ future hoặc bị rejection policy bắt chạy task hay không. Đừng chỉ tăng worker khi nút thắt nằm trên đường scheduler.

**Callback chạy đúng giờ, nhưng kết quả hoàn tất ngày càng muộn.** Kiểm tra tốc độ phát sinh so với năng lực xử lý, thời gian chờ queue và dịch vụ hạ nguồn. Độ đúng giờ của callback không chứng minh hệ thống theo kịp công việc.

Tách scheduler khỏi worker có ích khi nó giúp thể hiện rõ hai giới hạn và hai vòng đời. Thiết kế hoàn chỉnh còn phải nói được tick nào được nhận, công việc nào có thể chạy cùng lúc, lỗi được quan sát ở đâu và điều gì xảy ra khi không còn khả năng tiếp nhận.