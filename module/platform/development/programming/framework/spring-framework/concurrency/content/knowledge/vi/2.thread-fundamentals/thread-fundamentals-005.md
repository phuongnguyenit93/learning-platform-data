# Quan hệ happens-before khi gửi tác vụ và nhận kết quả

Trong Spring, chuyển một đoạn xử lý sang `TaskExecutor`, `@Async` hoặc một chuỗi `CompletableFuture` không chỉ thay đổi luồng thực thi. Nó còn tạo ra các điểm bàn giao dữ liệu giữa những luồng có thể đang chạy trên các lõi CPU khác nhau.

Một câu hỏi quan trọng là: **tác vụ nền có chắc nhìn thấy dữ liệu mà luồng gọi vừa chuẩn bị, và luồng gọi có chắc nhìn thấy dữ liệu mà tác vụ vừa tạo ra không?** Quan hệ *happens-before* trong Java Memory Model trả lời câu hỏi này. Hiểu đúng quan hệ đó giúp tránh hai thái cực: thêm khóa ở mọi nơi, hoặc cho rằng dùng executor sẽ tự động làm mọi đối tượng được chia sẻ trở nên an toàn.

Bài này thuộc phần nền tảng luồng của Spring Concurrency. Mục tiêu là thiết kế đúng việc bàn giao đầu vào, nhận kết quả và quản lý trạng thái trong ứng dụng sử dụng pool luồng, tác vụ bất đồng bộ và xử lý đồng thời.

## 1. Happens-before bảo đảm điều gì?

Giả sử luồng A ghi vào một trường, sau đó luồng B đọc trường ấy. Việc câu lệnh ghi diễn ra trước theo đồng hồ không đủ chứng minh rằng B sẽ đọc được giá trị mới nhất.

Java Memory Model quy định các quan hệ giúp xác định khi nào tác động của một hành động phải được nhìn thấy bởi một hành động khác. Nếu hành động A *happens-before* hành động B, các ảnh hưởng bộ nhớ của A được bảo đảm có hiệu lực đối với B theo mô hình bộ nhớ. Điều này bao gồm những ràng buộc về khả năng nhìn thấy dữ liệu và thứ tự cần thiết cho chương trình đa luồng.

Có hai quy tắc nền tảng cần dùng trong bài:

- **Thứ tự trong một luồng:** mỗi hành động happens-before các hành động đứng sau nó theo thứ tự chương trình của luồng ấy.
- **Tính bắc cầu:** nếu A happens-before B và B happens-before C, thì A happens-before C.

Ký hiệu `A →HB B` dưới đây có nghĩa là A happens-before B. Đây là quan hệ bảo đảm của chương trình; không nên đọc ký hiệu này như một phép đo thời gian thực tế.

Happens-before cũng không có nghĩa mọi thao tác đều được thực hiện nguyên tử. Ví dụ, có một đường bàn giao dữ liệu hợp lệ không biến `counter++` thành thao tác an toàn khi nhiều tác vụ cùng cập nhật `counter`.

## 2. Hai điểm bàn giao của executor và Future

Các API concurrency của Java cung cấp các bảo đảm nhất quán bộ nhớ quan trọng:

1. Những hành động trong luồng gửi xảy ra trước khi gửi một tác vụ đến `Executor` happens-before việc thực thi tác vụ đó bắt đầu.
2. Với `ExecutorService`, những hành động trước khi gửi tác vụ happens-before các hành động của tác vụ; các hành động của tác vụ lại happens-before việc lấy kết quả qua `Future.get()` tương ứng.

Để vận dụng quy tắc thứ hai rõ ràng, các ví dụ trong bài xét trường hợp `get()` trả về kết quả thành công. Timeout, ngắt chờ và hủy tác vụ cần được xét riêng.

```text
Luồng gọi                         Luồng chạy tác vụ

Chuẩn bị đầu vào
       |
       | thứ tự chương trình
       v
Gửi tác vụ ---------------------> Bắt đầu tác vụ
               happens-before           |
                                        v
                                  Đọc đầu vào
                                        |
                                        v
                                  Tính toán, ghi kết quả
                                        |
Nhận kết quả bằng get() <----------------+
               happens-before
       |
       v
Sử dụng kết quả
```

Có thể rút gọn thành chuỗi:

```text
ghi đầu vào
    →HB thực thi tác vụ
    →HB nhận kết quả qua Future.get()
    →HB sử dụng kết quả trong luồng nhận
```

Đầu vào phải được chuẩn bị **trước điểm gửi**, còn đầu ra cần được đọc **sau điểm nhận kết quả hợp lệ**. Cả hai phía đều quan trọng.

## 3. Ví dụ: một tác vụ sở hữu đầu vào, một luồng nhận đầu ra

Ví dụ dưới đây dùng API Java để làm rõ hợp đồng của executor. Cú pháp `record` yêu cầu Java 17 trở lên trong ngữ cảnh ứng dụng Spring Boot hiện đại.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SubmissionExample {
    static final class Draft {
        String customerId;
        final List<String> lines = new ArrayList<>();
    }

    record Report(String customerId, int lineCount) {}

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Draft draft = new Draft();
            draft.customerId = "customer-42";
            draft.lines.add("item-A");
            draft.lines.add("item-B");

            Future<Report> future = executor.submit(() ->
                new Report(draft.customerId, draft.lines.size())
            );

            // Không sửa draft hoặc draft.lines sau khi gửi tác vụ.
            Report report = future.get();
            System.out.println(report.customerId());
            System.out.println(report.lineCount()); // 2
        } finally {
            executor.shutdown();
        }
    }
}
```

Các trường của `Draft` không phải `volatile`, và `ArrayList` không phải collection hỗ trợ truy cập đồng thời. Tuy nhiên, ví dụ vẫn có cách sử dụng đúng vì:

1. Luồng gọi chuẩn bị đầy đủ `draft` trước `submit()`.
2. Điểm gửi tác vụ cung cấp quan hệ happens-before từ các thao tác chuẩn bị đến tác vụ.
3. Luồng gọi ngừng sửa `draft` sau khi gửi; tác vụ chỉ đọc nó.
4. Tác vụ tạo `Report` và trả về.
5. Luồng gọi lấy kết quả bằng `get()` rồi mới sử dụng.

Sự an toàn ở đây đến từ **bàn giao đúng cách kết hợp với quyền sở hữu dữ liệu**, không đến từ bản thân lớp `Draft`. Nếu thêm một luồng khác sửa danh sách cùng lúc, lập luận trên không còn đủ.

Trong mã nghiệp vụ, nên ưu tiên đầu vào bất biến để quy tắc sở hữu này dễ duy trì hơn. Dùng đối tượng mutable chỉ để minh họa rằng điểm bàn giao đã có một bảo đảm bộ nhớ cụ thể.

## 4. Gửi tác vụ không tạo bản sao dữ liệu

Executor nhận một tác vụ có tham chiếu đến đối tượng đầu vào. Nó không tự sao chép toàn bộ cây đối tượng mà tác vụ có thể truy cập.

Đoạn sau có tranh chấp:

```java
Draft draft = new Draft();
draft.customerId = "customer-42";
draft.lines.add("item-A");

Future<Report> future = executor.submit(() ->
    new Report(draft.customerId, draft.lines.size())
);

draft.lines.add("item-B"); // Có thể chồng lấn với lúc tác vụ đọc.
```

Thao tác thêm `item-B` diễn ra sau khi gửi tác vụ. Vì vậy, quy tắc bàn giao tại `submit()` không bảo đảm tác vụ nhìn thấy thao tác này theo một thứ tự được kiểm soát. Hai luồng đang truy cập cùng `ArrayList`, có ít nhất một luồng ghi và thiếu cơ chế đồng bộ phù hợp.

Không nên sửa bằng cách thêm `Thread.sleep()` để “cho luồng kia chạy xong”. Ngủ không tạo quan hệ happens-before cần thiết, và lịch chạy sẽ thay đổi theo tải hệ thống.

Một cách thiết kế rõ ràng hơn là tạo snapshot:

```java
record ReportRequest(String customerId, List<String> lines) {
    ReportRequest {
        lines = List.copyOf(lines);
    }
}

ReportRequest request = new ReportRequest(
    draft.customerId,
    draft.lines
);

Future<Report> future = executor.submit(() ->
    new Report(request.customerId(), request.lines().size())
);
```

Ví dụ này dùng phần tử `String`, vốn bất biến. `List.copyOf()` chỉ sao chép cấu trúc danh sách; nếu phần tử là các đối tượng mutable, những đối tượng ấy vẫn có thể được chia sẻ. Ngoài ra, việc tạo snapshot phải diễn ra khi nguồn đang được sở hữu riêng hoặc được bảo vệ đúng cách. Sao chép một collection trong lúc luồng khác đang sửa nó không tự làm thao tác sao chép an toàn.

## 5. Áp dụng trong Spring với ThreadPoolTaskExecutor

Có thể dùng một executor được Spring quản lý để gửi tác vụ và giữ lại `Future`. Cấu hình dưới đây giới hạn số luồng và số tác vụ chờ nhằm làm rõ cả điểm bàn giao lẫn giới hạn tài nguyên.

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ReportExecutorConfig {
    @Bean("reportExecutor")
    public ThreadPoolTaskExecutor reportExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("report-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        return executor;
    }
}
```

Spring quản lý việc khởi tạo và vòng đời của bean này. Các con số trên chỉ phục vụ ví dụ; cấu hình thực tế cần dựa vào tải, thời gian chờ I/O và giới hạn của database hoặc dịch vụ được gọi.

```java
import java.util.List;
import java.util.concurrent.Future;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    private final AsyncTaskExecutor executor;

    public ReportService(
            @Qualifier("reportExecutor") AsyncTaskExecutor executor) {
        this.executor = executor;
    }

    public Future<Report> createReport(ReportRequest request) {
        return executor.submit(() ->
            new Report(request.customerId(), request.lines().size())
        );
    }

    public record ReportRequest(String customerId, List<String> lines) {
        public ReportRequest {
            lines = List.copyOf(lines);
        }
    }

    public record Report(String customerId, int lineCount) {}
}
```

Trong cách dùng này, `ThreadPoolTaskExecutor` bàn giao công việc qua cơ chế executor của Java. Đầu vào đã được chuẩn bị trước khi gửi sẽ được tác vụ nhìn thấy đúng theo điểm bàn giao. Người gọi nhận kết quả qua `Future.get()`.

Nếu pool và hàng đợi đều hết khả năng nhận thêm công việc, việc gửi có thể bị từ chối. Với executor của Spring, cần xử lý `TaskRejectedException` ở biên ứng dụng thích hợp. Quan hệ bộ nhớ không phải bảo đảm rằng mọi yêu cầu đều được nhận hoặc chắc chắn chạy xong.

## 6. Nhận kết quả: chờ thành công, timeout và ngắt chờ

Một luồng nhận kết quả thường cần giới hạn thời gian chờ thay vì gọi `get()` vô thời hạn:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public ReportService.Report awaitReport(
        Future<ReportService.Report> future) {
    try {
        return future.get(500, TimeUnit.MILLISECONDS);
    } catch (TimeoutException ex) {
        future.cancel(true);
        throw new IllegalStateException("Quá thời gian tạo báo cáo", ex);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Luồng chờ bị ngắt", ex);
    } catch (ExecutionException ex) {
        throw new IllegalStateException(
            "Tác vụ tạo báo cáo thất bại", ex.getCause()
        );
    }
}
```

Phương thức này là ví dụ về một chính sách lỗi đơn giản. API thực tế có thể chuyển các trường hợp đó thành lỗi nghiệp vụ hoặc trạng thái HTTP phù hợp.

Cần tách ba ý:

- `get()` có timeout trả về thành công: đã nhận được kết quả của tác vụ và có thể sử dụng kết quả theo hợp đồng bàn giao.
- `get()` ném `TimeoutException`: chỉ biết thời gian chờ đã hết. Không thể suy ra tác vụ đã kết thúc hoặc các side effect đã dừng.
- `cancel(true)`: yêu cầu hủy và có thể gửi interrupt cho luồng thực thi; đây không phải lệnh cưỡng bức dừng mọi đoạn mã.

Sau timeout hoặc cancellation, không đọc một đối tượng đầu ra mutable mà tác vụ có thể còn đang ghi. Nếu cần biết một công việc có side effect đã dừng thực sự hay chưa, thiết kế thêm giao thức xác nhận kết thúc, tính idempotent hoặc trạng thái nghiệp vụ thích hợp.

`Future.get()` cũng có thể ném `CancellationException` nếu future đã bị hủy. Đoạn ví dụ để ngoại lệ runtime này truyền ra; một API hoàn chỉnh nên quyết định cách biểu diễn tình huống hủy cho bên gọi.

## 7. Các điểm quan sát dễ bị nhầm với nhận kết quả

| Cách quan sát | Có thể kết luận gì? | Cách dùng phù hợp |
|---|---|---|
| `future.get()` trả về thành công | Có kết quả và bảo đảm bộ nhớ gắn với việc nhận kết quả | Đọc kết quả được trả về |
| `future.get(timeout, unit)` hết thời gian | Việc chờ đã hết hạn | Chọn chính sách timeout; không tự đọc trạng thái trung gian |
| `future.isDone()` trả về `true` | Future đã hoàn tất, có thể do thành công, lỗi hoặc hủy | Kiểm tra trạng thái; tiếp tục dùng API nhận kết quả để phân biệt kết cục |
| `Thread.sleep(...)` đã kết thúc | Luồng hiện tại đã đợi một khoảng thời gian | Không dùng để chứng minh công việc khác đã hoàn tất |
| Thấy log “done” | Một câu log đã được ghi | Chẩn đoán vận hành; không thay giao thức bàn giao kết quả |

Đặc biệt, không dựa riêng vào `isDone()` để suy diễn toàn bộ hợp đồng nhất quán bộ nhớ được nêu cho `Future.get()`. Nếu cần kết quả, hãy nhận kết quả qua API thích hợp thay vì dùng một cờ quan sát rồi đọc trường chia sẻ bên ngoài.

## 8. @Async giữ nguyên yêu cầu về dữ liệu đầu vào và đầu ra

Khi một lời gọi `@Async` được xử lý qua proxy của Spring và được gửi đến executor, ranh giới gửi tác vụ vẫn là điểm cần quan tâm. Lời gọi đó không tạo bản sao các đối số.

Ví dụ, nếu `@Async` nhận một `ReportRequest` chứa danh sách mutable và luồng HTTP tiếp tục sửa danh sách sau khi phương thức trả về future, hai luồng vẫn có thể tranh chấp. Nên chuẩn bị đầu vào độc lập hoặc bất biến trước lời gọi qua proxy.

Một số điểm cần nhớ:

- Cần bật hỗ trợ async và gọi qua bean/proxy thích hợp để `@Async` có hiệu lực trong mô hình proxy thông dụng của Spring.
- Lời gọi nội bộ từ một phương thức sang một phương thức khác trong cùng đối tượng thường không đi qua proxy. Không được giả định nó tạo thêm một lần bàn giao giữa các luồng.
- `@Async` trả về `Future` hoặc `CompletableFuture` cho phép người gọi theo dõi và nhận kết quả. Chỉ khai báo kiểu trả về không có nghĩa người gọi đã chờ kết quả.
- `@Async void` không cung cấp kết quả để người gọi `get()`. Xử lý lỗi qua cơ chế dành cho async void không tự tạo một giao thức nhận dữ liệu đầu ra.

Cần phân biệt “phương thức đã trả về” và “công việc đã hoàn thành”. Với lời gọi async, phương thức phía người gọi có thể đã nhận được một future trong khi công việc vẫn nằm trong hàng đợi.

## 9. CompletableFuture: mô tả phụ thuộc bằng stage

`CompletableFuture` giúp thể hiện một bước chỉ chạy sau khi bước trước hoàn thành. Thay vì để nhiều tác vụ cùng đọc ghi một biến dùng chung, hãy truyền giá trị qua chuỗi kết quả:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<ReportService.Report> buildReport(
        ReportService.ReportRequest request,
        Executor reportExecutor) {
    return CompletableFuture
        .supplyAsync(
            () -> new ReportService.Report(
                request.customerId(), request.lines().size()
            ),
            reportExecutor
        )
        .thenApply(report -> {
            if (report.lineCount() == 0) {
                throw new IllegalArgumentException("Báo cáo rỗng");
            }
            return report;
        });
}
```

Ở đây, stage kiểm tra nhận chính kết quả mà stage trước cung cấp. `thenApply()` không bắt buộc chạy trên một luồng mới; nó có thể chạy trong luồng hoàn tất stage trước hoặc một luồng tham gia xử lý completion. Không dùng tên phương thức để đoán luồng thực thi.

Khi cần tiếp tục thực thi trên executor được chọn, có thể dùng `thenApplyAsync(function, executor)`. Việc đổi luồng không tạo thêm bản sao của `report` và không cho phép một nhánh khác tự do sửa cùng đối tượng đó.

Nếu sử dụng `get()` để nhận kết quả cuối cùng, `CompletableFuture` cũng là một `Future`. `join()` là một cách nhận kết quả phổ biến khác với cách biểu diễn lỗi khác; không nên suy rộng từ hai cách nhận kết quả này rằng các phép kiểm tra trạng thái hoặc đọc biến bên ngoài đều là điểm bàn giao tương đương.

Một `CompletableFuture` rời rạc không tự tạo phụ thuộc với một future khác. Hãy dùng `thenCompose()`, `thenCombine()` hoặc cơ chế kết hợp thích hợp nếu kết quả của bước sau thực sự phụ thuộc vào bước trước.

## 10. Hai lần gửi liên tiếp không làm hai tác vụ phụ thuộc nhau

Một hiểu nhầm phổ biến là: luồng gọi gửi A rồi gửi B, vì vậy B chắc chắn thấy mọi thay đổi của A.

```java
final class SharedState {
    int value;
}

SharedState state = new SharedState();

Future<?> first = executor.submit(() -> state.value = 42);
Future<Integer> second = executor.submit(() -> state.value);
```

Với pool nhiều luồng, hai tác vụ có thể chạy đồng thời. Việc gửi B sau khi gửi A không tạo đường happens-before từ hành động ghi bên trong A đến hành động đọc bên trong B. Không thể yêu cầu `second.get()` luôn trả về `42`.

Cách sửa đơn giản về mặt lập luận là nhận kết quả của A trước khi gửi B:

```java
Future<?> first = executor.submit(() -> state.value = 42);
first.get();

Future<Integer> second = executor.submit(() -> state.value);
int value = second.get(); // 42, nếu không có luồng khác sửa state.
```

Lúc này có chuỗi bắc cầu:

```text
A ghi state.value
    →HB first.get() nhận kết quả
    →HB gửi B
    →HB B đọc state.value
```

Tuy nhiên, chặn luồng để nối từng bước thường không phải cách triển khai tốt cho luồng xử lý bất đồng bộ dài. Truyền `42` như một giá trị kết quả và nối stage thường dễ đọc, dễ kiểm thử và tránh trạng thái chia sẻ hơn.

Đừng đưa mẫu “gửi tác vụ con rồi chờ nó” vào bên trong một pool giới hạn mà không phân tích tài nguyên. Nếu mọi worker đều đang chờ các tác vụ con cũng cần chính pool đó, công việc có thể bị nghẽn. Đúng về quan hệ bộ nhớ chưa đủ để bảo đảm tiến độ thực thi.

## 11. Bean singleton vẫn có thể bị tranh chấp

Phần lớn service của Spring được dùng dưới dạng singleton. Nhiều request hoặc nhiều tác vụ có thể gọi cùng một instance.

```java
@Service
public class UnsafeCounterService {
    private int completed;

    public void markCompleted() {
        completed++;
    }
}
```

Ngay cả khi mỗi tác vụ được gửi và nhận kết quả đúng cách, nhiều tác vụ vẫn có thể cùng thực hiện `completed++`. Đây là tổ hợp đọc, cộng và ghi; hai lần cập nhật có thể ghi đè nhau.

Tùy ý nghĩa nghiệp vụ, có thể dùng `AtomicInteger`, khóa bảo vệ một invariant nhiều trường, hoặc đưa dữ liệu về nơi quản lý trạng thái thích hợp. Chỉ đổi `completed` thành `volatile` không làm phép tăng trở thành nguyên tử.

Một thiết kế thường dễ kiểm soát hơn là để service giữ dependency ổn định và biến cục bộ của từng công việc, rồi trả về kết quả độc lập. Khi có trạng thái dùng chung, hãy xác định rõ cơ chế đồng bộ riêng cho trạng thái đó.

## 12. Khả năng nhìn thấy dữ liệu không phải truyền ngữ cảnh

Bảo đảm bộ nhớ tại thời điểm gửi không đồng nghĩa worker có cùng `ThreadLocal` với luồng gửi. Trong ứng dụng Spring, điều này ảnh hưởng đến MDC, security context, thông tin request và giao dịch gắn với luồng.

Ví dụ, luồng HTTP đặt correlation ID vào MDC rồi gửi một tác vụ. Worker có thể nhìn thấy đối tượng `request` được bàn giao đúng cách nhưng vẫn không có correlation ID trong MDC của chính nó.

Những việc này cần được giải quyết bằng cơ chế truyền ngữ cảnh thích hợp, chẳng hạn `TaskDecorator` cho ngữ cảnh logging hoặc cơ chế tích hợp tương ứng cho security context. Khi cài đặt ngữ cảnh trên worker, cần dọn dẹp hoặc khôi phục trong `finally` để tránh rò ngữ cảnh sang công việc tiếp theo.

Tương tự, transaction gắn với luồng gọi không tự đi theo tác vụ async. Không truyền entity mutable hoặc tài nguyên gắn với persistence context sang worker rồi chỉ dựa vào happens-before để kết luận chúng dùng được an toàn. Hãy truyền dữ liệu cần thiết và thiết kế ranh giới transaction cho công việc nền.

Virtual threads cũng không thay đổi các lập luận nền tảng trong bài: vẫn phải bàn giao dữ liệu, quản lý trạng thái chia sẻ và chọn điểm nhận kết quả đúng. Tăng số luồng không giải quyết được data race hoặc giới hạn kết nối database.

## 13. Cách kiểm tra một luồng xử lý thực tế

Với một công việc tạo báo cáo chạy nền, có thể lần theo đường dữ liệu như sau:

1. **Đầu vào được tạo ở đâu?** Xác định tất cả đối tượng worker sẽ đọc, kể cả các phần tử nằm sâu trong collection.
2. **Điểm gửi chính xác là gì?** Đó có thể là `submit()`, `execute()` hoặc lời gọi `@Async` thực sự đi qua proxy.
3. **Sau điểm gửi, ai còn ghi đầu vào?** Nếu có nhiều bên cùng ghi hoặc đọc ghi, cần tách dữ liệu hoặc bổ sung đồng bộ.
4. **Đầu ra được nhận bằng cách nào?** Ưu tiên trả kết quả qua future hoặc chuỗi stage. Với `execute(Runnable)`, phải thiết kế cơ chế hoàn tất riêng nếu bên gọi cần chờ.
5. **Khi chờ thất bại thì sao?** Timeout, interrupt và cancellation không được biến thành quyền đọc dữ liệu dở dang.
6. **Có trạng thái chung hoặc ngữ cảnh theo luồng không?** Xử lý hai vấn đề này riêng khỏi điểm bàn giao đầu vào và đầu ra.
7. **Các tác vụ có phụ thuộc hoặc chờ lẫn nhau không?** Kiểm tra cả thứ tự dữ liệu lẫn khả năng pool còn worker để chạy công việc được chờ.

Hãy chứng minh một đường happens-before cụ thể cho mỗi chỗ bàn giao dữ liệu. Nếu lời giải thích chỉ là “tác vụ chắc đã chạy rồi”, “đã chờ đủ lâu” hoặc “đã dùng Spring nên an toàn”, thiết kế vẫn thiếu một mắt xích cần thiết.