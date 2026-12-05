# Giới hạn fixed-delay chạy trên luồng scheduler của SimpleAsyncTaskScheduler

`SimpleAsyncTaskScheduler` phù hợp với cách thực thi một luồng cho mỗi tác vụ và thường được cân nhắc khi dùng virtual threads. Tuy nhiên, **fixed-delay là một ngoại lệ quan trọng: phần thân tác vụ được thực thi trên một luồng scheduler chung cho các tác vụ fixed-delay của instance đó**. Một job chậm có thể làm các job fixed-delay khác trễ theo, dù CPU chưa bận và ứng dụng đã bật virtual threads.

Trong chương **Chọn scheduler** của module `SPRING_CONCURRENCY`, bài này giúp nhận diện giới hạn đó, phân biệt nguyên nhân với thiếu worker, và chọn phương án thay thế mà vẫn giữ đúng yêu cầu nghiệp vụ về khoảng nghỉ giữa các lần chạy. Phạm vi chính là các tác vụ Java imperative có phần thân thực thi đồng bộ.

## 1. Fixed-delay đo khoảng thời gian nào?

Giả sử một lần chạy bắt đầu tại giây 0, kết thúc tại giây 8 và được cấu hình `fixedDelay = 5000`:

```text
0 s                      8 s             13 s
|------ chạy công việc ----|-- nghỉ 5 s ---| lần tiếp theo có thể bắt đầu
```

Khoảng delay được tính từ **kết thúc lần trước** đến lúc bắt đầu lần sau, không phải từ thời điểm bắt đầu lần trước. Nếu không có trở ngại khác, chu kỳ quan sát được gần bằng thời lượng công việc cộng delay.

Với một đăng ký lịch mà scheduler trực tiếp thực hiện toàn bộ phần thân đồng bộ, có thể biểu diễn:

```text
start(k + 1) >= finish(k) + delay
```

Dấu `>=` cần được giữ: tới hạn không có nghĩa là chắc chắn được chạy ngay. Scheduler có thể đang thực hiện công việc khác, tiến trình có thể tạm dừng hoặc tài nguyên hệ thống đang bị tranh chấp.

`@Scheduled(fixedDelay = 5000)` áp dụng ý nghĩa này cho lần gọi phương thức mà scheduler nhìn thấy. Nếu phương thức chỉ gửi việc sang nơi khác rồi trả về, “kết thúc” ở đây là kết thúc lần gửi việc, không mặc nhiên là kết thúc công việc nghiệp vụ phía sau. Định nghĩa các thuộc tính và lựa chọn scheduler được mô tả trong [API @Scheduled của Spring 6.2.0](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/scheduling/annotation/Scheduled.html).

Một tình huống phù hợp với fixed-delay là polling: lấy một lô dữ liệu, xử lý xong, nghỉ một khoảng rồi mới lấy tiếp. Cách này tránh lập tức dồn các lượt polling theo nhịp bắt đầu cố định khi lượt trước kéo dài.

## 2. Vì sao SimpleAsyncTaskScheduler có ngoại lệ này?

Ở đường thực thi theo mô hình thread-per-task, scheduler có thể chỉ kích hoạt rồi chuyển công việc sang một luồng khác. Nếu áp dụng cách chuyển việc đó cho fixed-delay và coi việc chuyển xong là hoàn tất, scheduler không biết lúc công việc thật sự kết thúc để tính khoảng nghỉ.

`SimpleAsyncTaskScheduler` giữ ý nghĩa fixed-delay truyền thống bằng cách chạy tác vụ trên một luồng scheduler. Tài liệu của lớp khuyến nghị ưu tiên fixed-rate hoặc cron cho mô hình scheduler này khi những lựa chọn đó phù hợp với nghiệp vụ. Xem [API SimpleAsyncTaskScheduler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/SimpleAsyncTaskScheduler.html).

Có thể hình dung hai đường thực thi:

```text
Fixed-rate / cron:
    tới hạn -> scheduler kích hoạt -> chuyển sang luồng thực thi -> chạy job

Fixed-delay:
    tới hạn -> luồng scheduler chạy job -> job kết thúc -> tính delay tiếp theo
```

Điểm giới hạn là **một luồng logic thực hiện các phần thân fixed-delay**, không chỉ là chi phí tạo luồng. Đường thực thi này không trở thành một pool nhiều worker chỉ vì tên lớp có chữ `Async`.

### Virtual threads không thay đổi quan hệ tuần tự

Một virtual thread chờ I/O có thể cho phép JVM sử dụng carrier thread cho công việc khác. Nhưng virtual thread đó vẫn đang ở giữa lần thực hiện job; nó chưa quay lại vòng lấy tác vụ tiếp theo của scheduler.

Vì thế cần phân biệt:

- Carrier thread được JVM tận dụng cho công việc khác là vấn đề sử dụng tài nguyên thực thi.
- Job fixed-delay tiếp theo của cùng scheduler có được gọi hay chưa là vấn đề thứ tự và luồng logic của scheduler.

Bật `setVirtualThreads(true)` không biến một luồng scheduler thành nhiều luồng thực thi fixed-delay song song. Tương tự, tăng giới hạn concurrency của phần thực thi bất đồng bộ không nhân số luồng trên đường fixed-delay này.

## 3. Một job chậm ảnh hưởng đến những job nào?

Giả sử hai job A và B được đăng ký trên cùng instance `SimpleAsyncTaskScheduler`:

| Job | Thời lượng mỗi lần | Fixed delay | Lần đầu dự kiến |
| --- | --- | --- | --- |
| A: đồng bộ đối tác | 2 giây | 1 giây | Giây 0 |
| B: làm mới trạng thái | 0,1 giây | 1 giây | Giây 0,1 |

Một lịch thực thi minh họa:

```text
Thời gian     0          2  2,1       3          5  5,1
Luồng delay   [---- A ----][B]  rảnh  [---- A ----][B]
B tới hạn       ^ 0,1 s                  ^ 3,1 s
B thực chạy                ^ 2 s                    ^ 5 s
```

B rất ngắn nhưng vẫn đợi vì khi B tới hạn, luồng fixed-delay đang thực hiện A. Sau khi B kết thúc khoảng giây 2,1, lần B tiếp theo đủ điều kiện ở giây 3,1; nó lại có thể gặp A đang chạy.

Hệ quả vận hành có thể gồm:

- Dữ liệu trạng thái bị cũ lâu hơn mức người thiết kế dự kiến.
- Tác vụ gia hạn, dọn dữ liệu hoặc kiểm tra sức khỏe nội bộ bị trễ do một job khác chờ mạng.
- CPU và số kết nối còn thấp nhưng độ trễ lịch chạy vẫn tăng.
- Job A retry hoặc chờ timeout lâu hơn dự kiến khiến B bị ảnh hưởng dù B không dùng cùng dịch vụ đích.

Đây là hiện tượng một công việc giữ tài nguyên thực thi chung và khiến các công việc chờ phía sau bị chậm. Nếu A có một lời gọi không bao giờ kết thúc, các job fixed-delay khác trên cùng đường thực thi có thể không còn cơ hội chạy. Timeout ở các lời gọi bên trong job vì vậy có ý nghĩa đối với cả những job khác.

### Cần phân biệt phiên bản khi nói về fixed-rate và cron

Không nên mở rộng kết luận thành “một fixed-delay chậm luôn chặn mọi lịch của `SimpleAsyncTaskScheduler`”. Chi tiết nội bộ đã thay đổi:

| Phiên bản được đối chiếu | Tổ chức nội bộ liên quan | Hệ quả cần hiểu |
| --- | --- | --- |
| Spring Framework 6.1.0 | Một `scheduledExecutor` được dùng cho cả kích hoạt và fixed-delay | Job fixed-delay dài có thể giữ luôn luồng dùng để kích hoạt các lịch khác |
| Spring Framework 6.2.0 | Có `triggerExecutor` và `fixedDelayExecutor` riêng, mỗi executor có một luồng | Các job fixed-delay vẫn chặn nhau; không được suy ra từ đó rằng chúng cũng giữ luồng trigger riêng |

Bảng này dựa trên [mã nguồn SimpleAsyncTaskScheduler 6.1.0](https://github.com/spring-projects/spring-framework/blob/v6.1.0/spring-context/src/main/java/org/springframework/scheduling/concurrent/SimpleAsyncTaskScheduler.java) và [mã nguồn SimpleAsyncTaskScheduler 6.2.0](https://github.com/spring-projects/spring-framework/blob/v6.2.0/spring-context/src/main/java/org/springframework/scheduling/concurrent/SimpleAsyncTaskScheduler.java). Đây là đối chiếu hai phiên bản cụ thể, không phải cam kết rằng mọi phiên bản patch hoặc phiên bản sau đều có cùng chi tiết nội bộ.

Việc có luồng trigger riêng cũng không cô lập CPU, cơ sở dữ liệu hay dịch vụ phía sau. Hai loại job vẫn có thể ảnh hưởng nhau qua các tài nguyên chung đó.

## 4. Minh họa bằng hai tác vụ fixed-delay

Ví dụ sau sử dụng Java 21 trở lên, Spring Framework từ 6.1 và `spring-context` trên classpath. Không cần Spring Boot hoặc `@EnableScheduling` vì lịch được đăng ký trực tiếp bằng API. Dùng `Thread.sleep` ở đây chỉ để tạo thời lượng quan sát được trong ví dụ.

```java
import java.time.Duration;
import java.time.Instant;
import org.springframework.scheduling.concurrent.SimpleAsyncTaskScheduler;

public class FixedDelayDemo {
    private static final long ORIGIN = System.nanoTime();

    public static void main(String[] args) throws InterruptedException {
        try (SimpleAsyncTaskScheduler scheduler =
                     new SimpleAsyncTaskScheduler()) {
            scheduler.setThreadNamePrefix("delay-demo-");
            scheduler.setVirtualThreads(true);

            Instant firstStart = Instant.now();
            scheduler.scheduleWithFixedDelay(
                    () -> runJob("A", 2_000),
                    firstStart,
                    Duration.ofSeconds(1));

            scheduler.scheduleWithFixedDelay(
                    () -> runJob("B", 100),
                    firstStart.plusMillis(100),
                    Duration.ofSeconds(1));

            Thread.sleep(6_500);
        }
    }

    private static void runJob(String job, long durationMillis) {
        log(job, "START");
        try {
            Thread.sleep(durationMillis);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } finally {
            log(job, "END");
        }
    }

    private static void log(String job, String event) {
        long elapsedMillis =
                (System.nanoTime() - ORIGIN) / 1_000_000;
        Thread thread = Thread.currentThread();
        System.out.printf("%5d ms %s %s thread=%s virtual=%s%n",
                elapsedMillis, job, event,
                thread.getName(), thread.isVirtual());
    }
}
```

Kết quả cần quan sát là B chỉ bắt đầu sau khi A trả quyền điều khiển cho luồng scheduler, đồng thời hai job có cùng tên luồng thực thi trong giai đoạn quan sát. Không dùng các mốc millisecond để khẳng định độ chính xác của scheduler: quá trình khởi động JVM, logging và lập lịch của hệ điều hành tạo sai lệch.

Một đoạn log minh họa, không phải kết quả benchmark:

```text
   30 ms A START thread=delay-demo-1 virtual=true
 2032 ms A END   thread=delay-demo-1 virtual=true
 2033 ms B START thread=delay-demo-1 virtual=true
 2134 ms B END   thread=delay-demo-1 virtual=true
 3033 ms A START thread=delay-demo-1 virtual=true
 5034 ms A END   thread=delay-demo-1 virtual=true
 5035 ms B START thread=delay-demo-1 virtual=true
```

Khi thoát khối `try`, scheduler được đóng; một lần chạy đang chờ có thể bị interrupt. Nhãn `END` trong ví dụ chỉ có nghĩa là luồng đã đi vào `finally`, không khẳng định một công việc nghiệp vụ đã thành công. Trong ứng dụng thực tế cần ghi nhận riêng thành công, thất bại và bị hủy.

Đổi `setVirtualThreads(true)` thành `false` không loại bỏ sự tuần tự giữa A và B. Điều thay đổi là loại luồng được sử dụng, còn một luồng fixed-delay vẫn chỉ thực hiện một phần thân tác vụ tại một thời điểm.

## 5. Những thay đổi cấu hình dễ bị hiểu nhầm

| Thay đổi | Có tạo thêm luồng thực thi fixed-delay cho cùng instance không? | Điều cần phân biệt |
| --- | --- | --- |
| Bật virtual threads | Không | Luồng nhẹ hơn không thay đổi đường thực thi tuần tự |
| Tăng `setConcurrencyLimit(...)` | Không | Giới hạn cho công việc đi qua cơ chế thực thi bất đồng bộ không biến nhánh fixed-delay thành pool |
| Gắn một executor nhiều worker bằng `setTargetTaskExecutor(...)` | Không phải cách khắc phục cho fixed-delay trực tiếp | Cần xem nhánh scheduling thực tế; không mặc định mọi loại lịch đều chuyển qua target executor |
| Tăng một thuộc tính pool của Boot | Không thể kết luận chỉ từ thuộc tính | Phải kiểm tra scheduler bean thực tế và loại scheduler mà thuộc tính đó áp dụng |
| Đổi fixed-delay thành fixed-rate | Đổi cách thực thi và ngữ nghĩa | Các lần chạy nghiệp vụ có thể chồng lấp; cần giới hạn và chính sách quá tải |
| Chuyển sang `ThreadPoolTaskScheduler` và cấu hình pool phù hợp | Có nhiều scheduler worker | Nhiều job độc lập có thể chạy đồng thời, vẫn chịu hạn mức pool |

Ở mã nguồn 6.2.0, `scheduleWithFixedDelay` chạy runnable trên `fixedDelayExecutor`; đường chuyển việc qua `execute(...)` và target executor được dùng ở các nhánh khác. Vì vậy một cấu hình target executor có 20 worker không làm hai job fixed-delay trực tiếp tự nhiên chạy trên hai worker đó. Khi đối chiếu một phiên bản khác, cần kiểm tra đúng implementation thay vì chỉ nhìn kiểu `Executor` đã được tiêm vào.

Cũng cần phân biệt giữa `SimpleAsyncTaskScheduler` và `ThreadPoolTaskScheduler`. Chúng cùng triển khai `TaskScheduler`, nhưng cấu hình và hành vi luồng không thể thay thế cho nhau chỉ bằng một con số “pool size”.

## 6. Giữ fixed-delay bằng scheduler có pool

Nếu nghiệp vụ yêu cầu mỗi job nghỉ sau khi hoàn tất, đồng thời các job độc lập không phải chờ nhau trên một luồng duy nhất, `ThreadPoolTaskScheduler` là lựa chọn nên cân nhắc.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
@EnableScheduling
public class PollingConfiguration {
    @Bean("pollingScheduler")
    public ThreadPoolTaskScheduler pollingScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(3);
        scheduler.setThreadNamePrefix("polling-");
        return scheduler;
    }
}
```

Các phương thức `@Scheduled` cần chỉ rõ scheduler này, nhất là khi ứng dụng có nhiều scheduler bean. Thuộc tính `scheduler` của `@Scheduled` có từ Spring Framework 6.1:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class PollingJobs {
    private final PartnerPollingService partnerPolling;
    private final StatusRefreshService statusRefresh;

    public PollingJobs(PartnerPollingService partnerPolling,
                       StatusRefreshService statusRefresh) {
        this.partnerPolling = partnerPolling;
        this.statusRefresh = statusRefresh;
    }

    @Scheduled(scheduler = "pollingScheduler", fixedDelay = 1_000)
    public void pollPartner() {
        partnerPolling.pollOnce();
    }

    @Scheduled(scheduler = "pollingScheduler", fixedDelay = 1_000)
    public void refreshStatus() {
        statusRefresh.refreshOnce();
    }
}
```

`PartnerPollingService` và `StatusRefreshService` là các bean nghiệp vụ mà ứng dụng cần cung cấp. Các phương thức trong ví dụ phải thực hiện trọn lượt công việc trước khi trả về để fixed-delay phản ánh đúng khoảng nghỉ nghiệp vụ.

`ThreadPoolTaskScheduler` thực hiện công việc trên chính các scheduler worker, và mặc định cũng chỉ có một worker. Cần chủ động đặt pool size lớn hơn một nếu muốn nhiều job độc lập có cơ hội chạy đồng thời. Xem [API ThreadPoolTaskScheduler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskScheduler.html).

Pool 3 không bảo đảm job quan trọng luôn được chạy ngay: nếu cả ba worker đang bị giữ bởi ba công việc dài, job thứ tư vẫn phải chờ. Hãy chọn kích thước pool từ số job có thể cùng chạy, thời lượng, timeout và năng lực của tài nguyên phía sau. Tăng pool quá nhiều có thể chuyển nút thắt sang cơ sở dữ liệu.

Đối với một đăng ký fixed-delay trực tiếp, tăng pool cho phép các job khác nhau chạy đồng thời; không có nghĩa là tự ý cho hai lượt liên tiếp của chính đăng ký đó chồng lấp. Nhiều annotation, nhiều bean instance hoặc nhiều instance ứng dụng lại tạo ra nhiều đăng ký độc lập, cần được đánh giá riêng.

## 7. Khi nào giữ SimpleAsyncTaskScheduler?

### Số job fixed-delay ít và thời lượng ngắn, có giới hạn

Có thể chấp nhận đường thực thi tuần tự nếu các job ngắn, độc lập về dữ liệu và độ trễ chéo nằm trong giới hạn cho phép. Ví dụ một nhóm tác vụ bảo trì nhẹ không yêu cầu thời điểm chạy chính xác.

Điều kiện cần được đo bằng thời gian xấu, không chỉ thời gian trung bình. Một job thường chạy 20 ms nhưng thỉnh thoảng chờ mạng 30 giây vẫn có thể làm cả nhóm fixed-delay trễ đáng kể.

### Nghiệp vụ thực sự cần fixed-rate hoặc cron

Nếu yêu cầu là khởi động theo nhịp hoặc theo thời điểm lịch, có thể dùng fixed-rate hoặc cron với scheduler này. Đây là quyết định thay đổi ngữ nghĩa, cần được xác nhận bằng yêu cầu công việc.

Ví dụ “sau khi gửi xong một lô, nghỉ ít nhất 5 giây” khác với “cứ mỗi 5 giây khởi phát một lượt”. Ở mô hình chuyển việc sang luồng riêng, lượt mới có thể bắt đầu trong khi lượt nghiệp vụ cũ chưa xong. Các phần dữ liệu dùng chung, giới hạn kết nối và hành vi khi nhiều lượt cùng tới hạn phải được thiết kế lại.

Không đổi annotation chỉ để che hiện tượng trễ lịch. Trước khi chuyển, cần lựa chọn rõ: cho phép chồng lấp, bỏ qua lượt khi đang bận, xếp hàng có giới hạn hay gộp các tín hiệu chạy. Mỗi lựa chọn có ý nghĩa nghiệp vụ khác nhau.

### Cần cô lập một số nhóm lịch

Có thể dành một scheduler riêng cho một nhóm job để giảm ảnh hưởng chéo. Hai instance `SimpleAsyncTaskScheduler` có hai đường fixed-delay riêng; giới hạn một luồng nói trong bài được xét trên từng instance.

Cách này tạo thêm các thành phần cần quản lý vòng đời và theo dõi. Khi số nhóm tăng lên, một scheduler có pool hoặc hệ thống điều phối job có thể dễ quản lý hơn. Dù tách scheduler, vẫn phải tính tổng áp lực lên CPU, kết nối và dịch vụ đích.

## 8. Vì sao thêm @Async hoặc tự gửi việc không giữ nguyên ý nghĩa?

Một thay đổi thường gặp là giữ `@Scheduled(fixedDelay = 1000)` nhưng để phương thức chỉ chuyển job sang executor:

```text
scheduler gọi -> gửi việc sang worker -> phương thức trả về
                              |
                              +------ công việc thật còn đang chạy ------+

scheduler thấy đã xong -> nghỉ 1 giây -> có thể gửi tiếp một công việc mới
```

Thay đổi đó làm luồng scheduler rảnh nhanh, nhưng khoảng nghỉ giờ được tính từ khi gửi việc xong. Nếu worker mất 10 giây và lịch gửi thêm sau mỗi 1 giây, có thể có nhiều lượt cùng hoạt động hoặc một hàng đợi tăng dần.

`@Async` chỉ có hiệu lực khi lời gọi đi qua cơ chế proxy phù hợp ở chế độ mặc định; tự gọi nội bộ cùng bean có thể không tạo ra ranh giới bất đồng bộ như dự định. Quan hệ giữa scheduling và asynchronous execution cần được nhìn từ đường gọi thực tế. Xem [tài liệu Spring về scheduling và @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

Ngược lại, nếu gửi sang worker rồi gọi `future.get()` hoặc `join()` để đợi toàn bộ công việc hoàn tất, scheduler lại bị giữ trong thời gian chờ. Đây có thể giữ ý nghĩa “xong rồi nghỉ”, nhưng không giải phóng được luồng fixed-delay chung đang gây ảnh hưởng chéo.

Nếu cần một mô hình chuyển việc vẫn bảo đảm chỉ có một lượt đang chạy và nghỉ sau khi lượt đó hoàn tất, phải thiết kế việc lập lịch tiếp theo từ tín hiệu hoàn thành, cùng xử lý lỗi, hủy và shutdown. Không thể giả định việc ghép hai annotation tự cung cấp đầy đủ những bảo đảm này.

## 9. Chẩn đoán đúng trước khi thay scheduler

Một báo cáo “job không chạy đúng mỗi giây” chưa đủ để kết luận thiếu CPU hoặc thiếu thread pool. Hãy ghi nhận các dữ liệu sau:

| Dữ liệu | Mục đích |
| --- | --- |
| Loại scheduler bean và phiên bản Spring thực tế | Xác định implementation đang điều khiển lịch |
| Tên job, mã lượt chạy, thời điểm bắt đầu và kết thúc | Đo thời lượng và phát hiện ảnh hưởng chéo |
| Tên luồng, trạng thái luồng và stack trace khi chậm | Kiểm tra job có cùng dùng một luồng fixed-delay không |
| Thời gian gọi mạng, timeout và chờ lấy connection | Tìm bước giữ luồng lâu |
| Số lần thành công, lỗi, bị hủy và thời điểm thành công gần nhất | Tránh nhầm “vẫn được kích hoạt” với “vẫn hoàn thành hữu ích” |
| Số lượt đang chạy và mức dùng tài nguyên phía sau | Kiểm tra tác động nếu mở rộng đồng thời |

Đối với fixed-delay, đừng so mọi lần bắt đầu với một lưới thời gian cố định như `0, 1, 2, 3...`. Mốc đủ điều kiện cho lượt sau phụ thuộc kết thúc lượt trước. Có thể ước lượng độ trễ chờ thêm bằng:

```text
eligible(k + 1) = finish(k) + delay
extraWait(k + 1) = start(k + 1) - eligible(k + 1)
```

Nếu thời lượng của B rất ngắn nhưng `extraWait` tăng theo thời lượng của A, đồng thời cả hai dùng chung luồng fixed-delay, đó là bằng chứng phù hợp với hiện tượng được mô tả trong bài. Số đo vẫn cần được xem cùng lịch sử GC, tải máy và giới hạn môi trường để tránh quy toàn bộ độ trễ cho scheduler.

Timeout nên được cấu hình ở tầng thực hiện thao tác thật. Một cảnh báo “job đã quá thời gian” không tự dừng HTTP request hoặc truy vấn JDBC. Việc hủy cũng cần cơ chế hợp tác và đánh giá xem thao tác đã có tác dụng phụ đến đâu; không tự động retry một thao tác ghi chưa rõ kết quả.

## 10. Bài tập quyết định scheduler

Một ứng dụng có ba job fixed-delay dùng cùng `SimpleAsyncTaskScheduler`:

- A đồng bộ đối tác, có thể mất 25 giây, nghỉ 5 giây giữa các lượt.
- B gia hạn một trạng thái nội bộ, cần hoàn thành đều và mất khoảng 100 ms.
- C dọn dữ liệu, mất 1 giây và không yêu cầu thời điểm chính xác.

Hãy đánh giá ba phương án:

| Phương án | Đánh giá |
| --- | --- |
| Chỉ bật virtual threads | Không loại bỏ việc A giữ luồng logic fixed-delay; B vẫn có thể bị trễ |
| Chuyển toàn bộ sang fixed-rate | Cần thay đổi chính sách chồng lấp và quá tải; chưa chứng minh đáp ứng yêu cầu nghỉ sau khi A hoàn tất |
| Dùng scheduler có pool và cô lập job B nếu cần | Giữ được cách chạy fixed-delay trực tiếp, giảm ảnh hưởng chéo khi có đủ worker; vẫn cần timeout và ngân sách tài nguyên |

Một phương án có thể là chuyển các job polling sang `ThreadPoolTaskScheduler` với pool được đo và giới hạn phù hợp, đồng thời dành năng lực riêng cho B nếu độ trễ của B là yêu cầu nghiêm ngặt. A vẫn cần timeout, giới hạn retry và chính sách khi đối tác chậm. Nếu ứng dụng chạy nhiều instance, còn phải xác định B hoặc A được phép chạy trên mọi instance hay cần một chủ sở hữu duy nhất trong cụm.

Tiêu chí lựa chọn là giữ đúng thời điểm hoàn thành mà nghiệp vụ yêu cầu, giảm ảnh hưởng giữa các job và giới hạn được tài nguyên khi có sự cố. Tên scheduler hoặc việc sử dụng virtual threads chỉ là một phần của quyết định đó.