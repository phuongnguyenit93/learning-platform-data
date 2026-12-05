# SimpleAsyncTaskScheduler tách cơ chế kích hoạt với cách chạy tác vụ

Một scheduler phải giải quyết hai câu hỏi khác nhau: **khi nào công việc đến hạn**, và **công việc sẽ thực thi ở đâu**. Trong ứng dụng Spring, việc tách hai câu hỏi này giúp hiểu đúng tại sao lịch vẫn kích hoạt đều nhưng database đã quá tải, hoặc tại sao một cấu hình dùng virtual threads vẫn có những tác vụ chạy tuần tự.

`SimpleAsyncTaskScheduler` là một lựa chọn của Spring Framework từ dòng 6.1, phù hợp với mô hình tạo một luồng cho mỗi lần thực thi và có thể sử dụng virtual threads trên Java 21 trở lên. Điểm quan trọng của nó không nằm ở một pool worker lớn: với các kiểu lịch phù hợp, scheduler phát công việc đến hạn rồi chuyển việc chạy thân tác vụ sang luồng thực thi khác.

Bài này giải thích ranh giới kích hoạt và thực thi, ngoại lệ của fixed delay, cách cấu hình trong Spring và các hệ quả đối với chồng lấn, quá tải, timeout, ngữ cảnh và dừng ứng dụng.

## 1. Phân biệt thời điểm đến hạn và thời điểm hoàn tất

Một lần chạy công việc định kỳ có ít nhất các thời điểm sau:

```text
t_due       t_dispatch       t_start                  t_finish
  |             |              |                         |
  | đến hạn     | bàn giao     | bắt đầu xử lý            | xong nghiệp vụ
  +-------------+--------------+-------------------------+
```

- `t_due`: lịch xác định rằng công việc nên được kích hoạt.
- `t_dispatch`: scheduler bàn giao công việc cho cơ chế thực thi.
- `t_start`: luồng thực thi bắt đầu chạy mã nghiệp vụ.
- `t_finish`: mã nghiệp vụ hoàn tất hoặc thất bại.

Trong điều kiện lý tưởng, ba thời điểm đầu gần nhau. Khi hệ thống bận, chúng có thể cách xa nhau. “Lịch đã kích hoạt” không đồng nghĩa “báo cáo đã tạo xong”, và “đã tạo virtual thread” cũng không đồng nghĩa “đã lấy được kết nối database”.

Điều cần xác định khi chọn scheduler là: luồng theo dõi lịch có phải chạy toàn bộ mã nghiệp vụ hay chỉ làm bước bàn giao?

## 2. Mô hình thực thi của SimpleAsyncTaskScheduler

Với fixed rate và các lịch trigger như cron, có thể hình dung mô hình như sau:

```text
           Nhánh theo dõi lịch và kích hoạt

Lịch A đến hạn ──► bàn giao A ──► tiếp tục theo dõi lịch
Lịch B đến hạn ──► bàn giao B ──► tiếp tục theo dõi lịch
                       |
                       v
              Cơ chế thực thi tác vụ
                ├── luồng cho A
                ├── luồng cho B
                └── luồng cho lần A tiếp theo
```

Nhánh kích hoạt dùng một luồng lập lịch để theo dõi và phát các lần chạy. Theo cấu hình mặc định của cơ chế thực thi, các lần thực thi được đưa sang những luồng mới thay vì tái sử dụng một pool worker cố định. Bật virtual threads sẽ dùng virtual thread cho các lần thực thi theo mô hình này.

Hai hệ quả quan trọng:

1. Một tác vụ fixed-rate hoặc cron chạy lâu không nhất thiết giữ luồng kích hoạt trong suốt thời gian xử lý nghiệp vụ.
2. Việc luồng kích hoạt được giải phóng sớm cho phép nhiều lần chạy cùng tồn tại. Nó không tạo bảo đảm chỉ có một lần chạy của một công việc tại một thời điểm.

Phần “async” trong tên lớp cần được hiểu theo cơ chế thực thi cụ thể này. Nó không có nghĩa mọi kiểu lịch và mọi callback đều chạy độc lập theo cùng một cách.

## 3. Ngoại lệ cần nhớ: fixed delay

Fixed delay quy định khoảng nghỉ tính từ **sau khi lần chạy trước hoàn tất** đến lúc bắt đầu lần chạy kế tiếp.

Để giữ ngữ nghĩa đó, `SimpleAsyncTaskScheduler` thực thi các tác vụ fixed-delay trên luồng lập lịch dành cho fixed-delay, thay vì áp dụng cách tạo một luồng thực thi mới cho từng lần chạy như fixed rate hoặc cron. Các công việc fixed-delay trên cùng scheduler vì vậy có thể cản trở lẫn nhau.

```text
fixedDelay = 5 giây, thân công việc mất 12 giây

0s                     12s       17s                    29s
|------ xử lý lần 1 -----| nghỉ 5s |------ xử lý lần 2 ----|
```

Nếu có thêm công việc fixed-delay khác chạy chung scheduler, một lần xử lý dài sẽ làm công việc đó chờ đến khi luồng fixed-delay sẵn sàng. Bật virtual threads không biến nhóm fixed-delay này thành nhóm tác vụ độc lập chạy song song.

Điều này không có nghĩa mọi tác vụ cron và fixed-rate đều chạy thân công việc trên cùng luồng fixed-delay. Cần phân biệt nhánh kích hoạt và từng kiểu lịch, thay vì suy rộng từ chữ “single thread”.

Nếu hệ thống có nhiều công việc fixed-delay cần thực thi độc lập, hãy cân nhắc `ThreadPoolTaskScheduler` hoặc thiết kế phân tách scheduler theo nhu cầu. Không nên đổi fixed delay thành fixed rate chỉ để có thêm song song khi nghiệp vụ vẫn yêu cầu chờ lần trước hoàn tất rồi mới nghỉ.

## 4. Fixed rate không tự chống chạy chồng lấn

Giả sử công việc được cấu hình:

```java
@Scheduled(fixedRate = 5_000)
public void refresh() {
    // Một lần xử lý có thể mất 12 giây.
}
```

Với cách phát tác vụ sang luồng mới của `SimpleAsyncTaskScheduler`, luồng thời gian có thể là:

```text
Lần 1: 0s  ─────────────────── 12s
Lần 2:     5s  ─────────────────── 17s
Lần 3:          10s ─────────────────── 22s
Lần 4:               15s ─────────────────── 27s
```

Đây là minh họa trong điều kiện hệ thống có đủ khả năng tiếp nhận; thời gian thực tế có thể trễ. Điểm cần nhớ là lần 2 có thể bắt đầu trong khi lần 1 vẫn đang xử lý.

Không được lấy một bảo đảm quen thuộc của một cách thực thi khác rồi áp nguyên sang mô hình này. Chẳng hạn, với `ThreadPoolTaskScheduler`, thân tác vụ thông thường được chạy ngay trong worker của scheduler. Với `SimpleAsyncTaskScheduler`, lần kích hoạt có thể chỉ thực hiện việc bàn giao, trong khi công việc nghiệp vụ tiếp tục chạy ở nơi khác.

Nếu mỗi lần chạy xử lý cùng một tập dữ liệu, sự chồng lấn có thể gây:

- Gửi thông báo trùng.
- Hai lần cập nhật cùng bản ghi và ghi đè kết quả.
- Tạo nhiều báo cáo giống nhau.
- Dùng hết connection pool dù từng lần chạy riêng lẻ vẫn hợp lệ.

Ngữ nghĩa “mỗi N giây thử khởi chạy một công việc” và “chờ công việc xong rồi nghỉ N giây” phải được lựa chọn theo nghiệp vụ.

## 5. Cron cũng cần chính sách chồng lấn riêng

Cron mô tả những thời điểm trên lịch, chẳng hạn đầu mỗi phút. Nó không tự là khóa ngăn hai phiên xử lý nghiệp vụ cùng tồn tại.

Với scheduler bàn giao công việc sang luồng thực thi khác, việc hoàn tất bước bàn giao có thể sớm hơn rất nhiều so với hoàn tất thân công việc. Không nên dựa vào tên `CronTrigger` hoặc một cách tính lần kích hoạt tiếp theo để kết luận rằng mã nghiệp vụ chắc chắn đã xong trước lần cron kế tiếp.

Ví dụ: một công việc cron chạy đầu mỗi phút, trong khi mỗi lần cần ba phút để đồng bộ dữ liệu. Nếu cho phép mỗi mốc lịch khởi động một lần xử lý mới, nhiều phiên đồng bộ sẽ cùng tồn tại.

Trước khi triển khai, phải xác định rõ một chính sách:

| Chính sách nghiệp vụ | Khi mốc mới đến mà lần cũ chưa xong |
|---|---|
| Cho phép chạy song song | Chạy thêm trong giới hạn tài nguyên đã thiết kế |
| Bỏ lần mới | Ghi nhận một lần bị bỏ, giữ lần đang chạy |
| Gộp yêu cầu | Chỉ giữ dấu hiệu cần chạy lại một lần sau khi hoàn tất |
| Xếp hàng | Lưu yêu cầu để xử lý sau, có giới hạn và chính sách quá hạn |

Bản thân biểu thức cron không quyết định thay ứng dụng các chính sách này. Nếu mỗi mốc lịch là một sự kiện bắt buộc phải lưu bền vững, cần thêm cơ chế lưu trữ, hàng đợi hoặc nền tảng lập lịch phù hợp với yêu cầu đó.

## 6. Cấu hình tường minh trong Spring

Ví dụ sau yêu cầu Spring Framework 6.1 trở lên và Java 21 trở lên vì bật virtual threads:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.concurrent.SimpleAsyncTaskScheduler;

@Configuration
@EnableScheduling
public class SchedulingConfig {
    @Bean("taskScheduler")
    public SimpleAsyncTaskScheduler taskScheduler() {
        SimpleAsyncTaskScheduler scheduler =
                new SimpleAsyncTaskScheduler();

        scheduler.setThreadNamePrefix("maintenance-");
        scheduler.setVirtualThreads(true);
        return scheduler;
    }
}
```

Đặt scheduler thành bean để Spring quản lý vòng đời. Trong cấu hình này, bean tên `taskScheduler` cung cấp lựa chọn rõ ràng cho cơ chế đăng ký `@Scheduled` thông thường. Nếu ứng dụng có nhiều scheduler hoặc tùy chỉnh việc đăng ký lịch, phải kiểm tra công việc thực sự được nối đến scheduler nào.

Khi chưa bật virtual threads, cơ chế tạo luồng mới cho từng tác vụ sử dụng platform threads. Do đó không nên cho rằng chỉ cần chọn `SimpleAsyncTaskScheduler` là mọi tác vụ đã dùng virtual threads.

Nếu ứng dụng dùng cấu hình tự động của Spring Boot, cần kiểm tra phiên bản Boot và các bean đã khai báo. Một bean scheduler tùy chỉnh có thể làm thay đổi lựa chọn mà auto-configuration sẽ thực hiện. Ví dụ tường minh ở trên giúp nhìn rõ kiểu scheduler đang được dùng mà không dựa vào suy đoán từ một property.

## 7. Giới hạn đồng thời không giống kích thước pool

`SimpleAsyncTaskScheduler` kế thừa khả năng cấu hình giới hạn đồng thời của cơ chế thực thi đơn giản. Có thể đặt giới hạn, chẳng hạn:

```java
scheduler.setConcurrencyLimit(64);
```

Không nên diễn giải câu lệnh này là “tạo pool 64 luồng” hoặc “có hàng đợi 64 phần tử”. Cơ chế này giới hạn số tác vụ thực thi đồng thời qua đường thực thi tương ứng; nó không biến scheduler thành `ThreadPoolTaskExecutor`.

Với cơ chế throttling chờ thông thường, khi đã chạm giới hạn, bên gửi công việc có thể phải chờ một chỗ trống. Nếu bên gửi chính là nhánh kích hoạt, áp lực sẽ truyền ngược đến bước phát lịch và làm các lần kích hoạt khác bị trễ. Không giả định nhánh fixed-delay được kiểm soát giống nhánh tạo luồng mới.

Điều này dẫn đến hai loại giới hạn khác nhau:

- **Giới hạn thực thi của scheduler:** kiểm soát số tác vụ đang chạy qua cơ chế của nó.
- **Giới hạn tài nguyên nghiệp vụ:** kiểm soát số công việc được cùng gọi database, dịch vụ ngoài hoặc xử lý một loại dữ liệu.

Giới hạn nghiệp vụ thường cần được đặt gần tài nguyên cần bảo vệ. Ví dụ, công việc A và B có thể dùng cùng scheduler nhưng chỉ A cần tối đa hai truy vấn nặng. Một semaphore riêng cho A diễn đạt yêu cầu này chính xác hơn việc làm giảm toàn bộ năng lực thực thi của scheduler.

Không nên tăng số tác vụ đồng thời chỉ vì virtual threads có chi phí luồng thấp hơn. Số kết nối database, quota API, bộ nhớ giữ dữ liệu và băng thông mạng vẫn có giới hạn.

## 8. Ví dụ: bỏ lần kích hoạt mới khi công việc cũ còn chạy

Nếu một công việc làm mới dữ liệu chỉ cần tối đa một phiên xử lý trên mỗi instance ứng dụng, có thể đặt cổng vào ngay trong thân công việc:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class CatalogRefreshJob {
    private static final Logger log =
            LoggerFactory.getLogger(CatalogRefreshJob.class);

    private final AtomicBoolean running = new AtomicBoolean();
    private final CatalogRefreshService service;

    public CatalogRefreshJob(CatalogRefreshService service) {
        this.service = service;
    }

    @Scheduled(fixedRate = 5_000)
    public void refresh() {
        if (!running.compareAndSet(false, true)) {
            log.info("Bỏ lần refresh vì phiên trước đang chạy");
            return;
        }

        long started = System.nanoTime();
        try {
            service.refresh();
        } catch (RuntimeException ex) {
            log.error("Refresh thất bại", ex);
        } finally {
            running.set(false);
            long elapsedMillis =
                    (System.nanoTime() - started) / 1_000_000;
            log.info("Refresh kết thúc sau {} ms", elapsedMillis);
        }
    }

    public interface CatalogRefreshService {
        void refresh();
    }
}
```

Ứng dụng cần cung cấp bean triển khai `CatalogRefreshService`. Ví dụ giữ việc xử lý trong lời gọi `service.refresh()`; phương thức đó phải chỉ trả về khi công việc cần bảo vệ đã thực sự kết thúc.

`AtomicBoolean` bảo đảm chỉ một lời gọi đi qua cổng cùng lúc. `finally` trả lại trạng thái ngay cả khi mã nghiệp vụ ném ngoại lệ runtime. Việc ghi log trong `catch` là một chính sách lỗi minh họa; hệ thống thực tế cần thêm số đếm lỗi và cảnh báo thích hợp.

Giới hạn của cách làm này:

- Chỉ có hiệu lực trong một JVM và một instance bean.
- Không lưu lại những lần đã bỏ.
- Không ngăn hai replica của ứng dụng cùng chạy.
- Không kiểm soát một tác vụ nền khác mà `service.refresh()` tự khởi động rồi trả về sớm.

Nếu cần ngăn chồng lấn giữa nhiều instance, phải có cơ chế phối hợp phân tán và thiết kế xử lý lỗi khi instance chết. Nếu không được phép bỏ mốc lịch, cần hàng đợi hoặc sổ công việc thay cho cổng bỏ qua.

## 9. Vì sao thêm @Async có thể làm thay đổi ngữ nghĩa?

`SimpleAsyncTaskScheduler` đã có cơ chế phân phối tác vụ cho fixed rate và cron. Thêm một lớp `@Async` có thể tạo thêm lần bàn giao:

```text
Mốc lịch
   → scheduler
      → luồng thực thi được scheduler chọn
         → proxy @Async
            → executor khác
               → mã nghiệp vụ thực sự
```

Lúc này, thời điểm lời gọi mà scheduler theo dõi trả về có thể chỉ là thời điểm tác vụ đã được gửi sang executor thứ hai.

Điều này đặc biệt dễ gây hiểu nhầm với fixed delay. Nếu phương thức được lập lịch trả về ngay sau một lần gửi async, khoảng delay được tính quanh lời gọi đó, chứ không tự chờ đến khi công việc ở executor thứ hai hoàn tất. Chính sách “nghỉ sau khi nghiệp vụ xong” có thể bị phá vỡ.

Ngoài ra, hai lớp thực thi tạo ra hai nơi cấu hình giới hạn, hai nơi có thể từ chối công việc và những đường xử lý ngoại lệ khác nhau. Chỉ thêm tầng async khi có mục tiêu rõ ràng, chẳng hạn tách tài nguyên xử lý sang executor chuyên biệt và đã thiết kế giao thức theo dõi hoàn tất.

## 10. Dùng target executor: vẫn phải tính đường đi của tải

`SimpleAsyncTaskScheduler` có khả năng bàn giao việc thực thi sang một target executor được cấu hình. Khi dùng khả năng này, cần đọc mô hình theo hai tầng:

```text
Lịch đến hạn
    → scheduler phát công việc
        → target executor nhận, xếp hàng hoặc từ chối
            → worker thực thi
```

Khi đó, đặc tính thực thi chịu ảnh hưởng của target executor: pool size, queue capacity và rejection policy có thể trở thành những yếu tố quyết định tải thực tế. Không nên suy ra rằng công việc vẫn luôn có một virtual thread mới chỉ vì scheduler đã được bật virtual threads.

Một hàng đợi dài có thể khiến lịch vẫn phát đều nhưng tác vụ chạy với dữ liệu hoặc ý nghĩa thời gian đã lỗi hạn. Ví dụ, một công việc lấy snapshot “tại thời điểm hiện tại” có thể bắt đầu muộn vài phút sau mốc dự kiến.

Trước khi tách target executor, hãy xác định rõ:

1. Khi executor bão hòa, scheduler bị chặn, công việc bị từ chối hay được đưa vào hàng đợi?
2. Nếu công việc đến hạn bị từ chối, ai ghi nhận và có cần phục hồi không?
3. Mỗi lần chạy có hạn sử dụng hay bắt buộc phải xử lý tất cả?
4. Việc hoàn tất được theo dõi tại bước bàn giao hay tại worker?

Không mặc định một rejection policy sẽ phù hợp cho mọi lịch. Ví dụ, chính sách chạy công việc ngay trên luồng gửi có thể làm mã nghiệp vụ quay lại chiếm luồng kích hoạt, ảnh hưởng những lịch khác.

## 11. Theo dõi hoàn tất, lỗi và timeout đúng tầng

Vì kích hoạt và thực thi có thể tách rời, thông tin “đã kích hoạt thành công” chưa nói được kết quả nghiệp vụ.

Không mặc định `ScheduledFuture` trả về khi đăng ký lịch là một future mang kết quả nghiệp vụ của từng lần chạy. Với nhánh thực thi được bàn giao sang luồng khác, trạng thái của thao tác lập lịch có thể liên quan đến bước phân phối trong khi thân công việc còn chạy. Một lịch lặp lại cũng không phải một lần gọi đơn lẻ có một kết quả duy nhất để lấy.

Nếu ứng dụng cần theo dõi từng phiên xử lý, hãy tạo định danh cho mỗi phiên và ghi nhận trạng thái quanh mã nghiệp vụ thực sự:

```text
runId, scheduledAt, startedAt, finishedAt,
status, duration, errorType, processedCount
```

Những metric có ích gồm:

| Metric | Câu hỏi được trả lời |
|---|---|
| Số lần đến hạn | Lịch có đang phát theo mong đợi không? |
| Số phiên thực sự bắt đầu | Công việc có qua được bước tiếp nhận không? |
| Số phiên đang chạy | Có chồng lấn hoặc tăng tải không? |
| Độ trễ bắt đầu | Bao lâu từ mốc dự kiến đến lúc xử lý? |
| Thời lượng nghiệp vụ | Một phiên xử lý mất bao lâu? |
| Số lần bỏ, từ chối, thất bại | Công việc mất ở tầng nào? |

Timeout cũng cần đặt đúng tầng. Timeout cho HTTP client hoặc truy vấn database giới hạn thời gian giữ một tài nguyên cụ thể. Timeout của bên quan sát không tự dừng worker. Việc hủy hoặc interrupt chỉ có hiệu quả khi mã và thư viện đang chạy hợp tác với cơ chế đó.

Với xử lý có side effect, cần tính idempotent và cơ chế xác định một phiên đã thực sự hoàn tất. Không cho phép một phiên mới sửa cùng dữ liệu chỉ vì bên quan sát phiên cũ đã hết thời gian chờ.

## 12. Ngữ cảnh và trạng thái không tự được giải quyết bởi virtual threads

Tách kích hoạt khỏi thực thi đồng nghĩa mã nghiệp vụ có thể chạy trên luồng khác. Vì vậy:

- Không kỳ vọng MDC hoặc một `ThreadLocal` đặt ở nơi đăng ký lịch sẽ tự có giá trị phù hợp cho mọi phiên chạy.
- Mỗi phiên nên tạo hoặc nhận một correlation ID rõ ràng và dọn ngữ cảnh sau khi dùng.
- Transaction gắn với luồng không tự đi theo một lần bàn giao. Ranh giới giao dịch phải bao quanh phần xử lý thực sự ở luồng thực thi thích hợp.
- Bean singleton vẫn được chia sẻ giữa các lần chạy. Các biến đếm, bộ đệm và dữ liệu mutable trong bean vẫn cần cơ chế đồng bộ.

Ví dụ, bật virtual threads không làm `processed++` trong một bean singleton trở thành nguyên tử. Nó cũng không cho phép nhiều phiên cùng sử dụng một entity hoặc persistence context như một kho dữ liệu chia sẻ an toàn.

Với công việc định kỳ, thường dễ kiểm soát hơn nếu mỗi phiên lấy đầu vào riêng, dùng biến cục bộ và ghi kết quả qua ranh giới lưu trữ được thiết kế rõ ràng.

## 13. Dừng lịch không đồng nghĩa mọi tác vụ đã dừng

Cần tách các bước sau khi ứng dụng đóng:

```text
Ngừng nhận mốc lịch mới
    → ngừng bàn giao công việc mới
        → chờ hoặc yêu cầu dừng công việc đang chạy
            → đóng các tài nguyên mà công việc đang dùng
```

Trong mô hình tạo luồng và bàn giao, việc không còn mốc kích hoạt mới chưa đủ chứng minh mọi luồng nghiệp vụ đã kết thúc. Hãy kiểm tra cấu hình vòng đời và khả năng chờ hoàn tất của phiên bản scheduler đang dùng. Nếu dùng target executor, cần quản lý cả vòng đời executor đó.

Thời gian chờ shutdown phải phù hợp với timeout của các thao tác bên trong. Nếu worker có thể mắc vô thời hạn trong một cuộc gọi mạng, chỉ tăng thời gian chờ shutdown sẽ không tạo được quy trình dừng tin cậy.

Công việc cần lưu tiến độ hoặc xử lý lại sau khi tiến trình dừng phải có trạng thái bền vững bên ngoài JVM. `SimpleAsyncTaskScheduler` phục vụ lập lịch trong tiến trình; bản thân nó không cung cấp sổ công việc bền vững để tự khôi phục các lần chạy sau một lần restart.

## 14. Khi nào lựa chọn này phù hợp?

| Nhu cầu | Đánh giá |
|---|---|
| Nhiều công việc fixed-rate hoặc cron, chủ yếu chờ I/O | Phù hợp để cân nhắc cùng virtual threads và giới hạn tài nguyên rõ ràng |
| Nhiều fixed-delay cần thực thi độc lập | Cần thận trọng vì nhánh fixed-delay chạy tuần tự; cân nhắc scheduler dùng pool |
| Công việc CPU nặng, số lõi là giới hạn chính | Thường cần kiểm soát song song chặt; virtual threads không tăng số lõi |
| Không cho phép hai phiên cùng xử lý một đối tượng | Phải có cổng vào, khóa hoặc cơ chế điều phối thích hợp |
| Mỗi mốc lịch phải được lưu và phục hồi sau restart | Cần thêm cơ chế lưu bền vững hoặc nền tảng lập lịch phù hợp |
| Muốn giới hạn rõ worker và hàng đợi cho phần xử lý | Có thể cân nhắc pool hoặc target executor, đồng thời thiết kế chính sách quá tải |

Để kiểm tra lựa chọn trong ứng dụng thực tế, hãy tạo tình huống thời lượng công việc lớn hơn chu kỳ, làm chậm tài nguyên bên ngoài và quan sát số phiên đang chạy. Đồng thời kiểm tra fixed-delay riêng, kiểm tra bão hòa và thử dừng ứng dụng khi còn công việc.

Một cấu hình đúng phải trả lời được cả bốn câu hỏi: mốc nào làm công việc đến hạn, luồng nào chạy thân công việc, khi nào công việc được coi là hoàn tất và điều gì xảy ra khi lần kế tiếp đến quá sớm. Đó là cách vận dụng việc tách cơ chế kích hoạt khỏi cách chạy tác vụ vào một hệ thống Spring có giới hạn tài nguyên thực tế.