# Đồng thời trong Spring: mục đích và các tình huống sử dụng

Một API có thể xử lý đúng khi chỉ có một người dùng nhưng chậm hoặc trả kết quả sai khi nhiều yêu cầu xuất hiện cùng lúc. Một tác vụ gửi email có thể giữ luồng xử lý HTTP quá lâu. Một lịch đồng bộ dữ liệu có thể tranh giành kết nối cơ sở dữ liệu với luồng phục vụ khách hàng. Đây đều là vấn đề về cách nhiều công việc cùng tiến triển và chia sẻ tài nguyên.

Trong module `SPRING_CONCURRENCY`, xử lý đồng thời được tiếp cận qua `TaskExecutor`, `@Async`, `CompletableFuture`, task scheduling và tích hợp virtual threads. Mục tiêu là chọn cách tổ chức công việc phù hợp, đồng thời kiểm soát số tác vụ, thời gian chờ, trạng thái bean, ngữ cảnh và lỗi. Bài mở đầu này giúp xác định khi nào nên dùng các công cụ đó trước khi đi vào cấu hình chi tiết.

Sau bài học, bạn cần giải thích được:

- Đồng thời, song song và bất đồng bộ khác nhau ở điểm nào.
- Một yêu cầu nghiệp vụ cần kết quả ngay, cần xử lý nền hay cần chạy theo lịch.
- Thành phần nào trong Spring phù hợp với từng nhu cầu.
- Vì sao thêm luồng có thể làm hệ thống chậm hơn hoặc sai dữ liệu nếu thiếu giới hạn.

## 1. Đồng thời, song song và bất đồng bộ

**Đồng thời — concurrency** là việc nhiều công việc có vòng đời chồng lấp và cùng có cơ hội tiến triển. Không bắt buộc tất cả phải thực sự chạy trên CPU tại cùng một thời điểm. Một luồng đang chờ phản hồi mạng có thể nhường tài nguyên xử lý cho công việc khác.

**Song song — parallelism** là việc nhiều phần tính toán thực sự được thực hiện cùng thời điểm, thường trên nhiều lõi CPU. Khả năng song song phụ thuộc phần cứng, hạn mức CPU và mức độ độc lập của các phần việc.

**Bất đồng bộ — asynchronous execution** mô tả quan hệ giữa bên gọi và công việc được giao: bên gọi không phải đợi công việc hoàn thành ngay tại lời gọi đó. Kết quả có thể được nhận sau qua future, callback hoặc một cơ chế thông báo khác.

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Đồng thời | Những công việc nào đang cùng tồn tại và tiến triển? | Nhiều yêu cầu đặt hàng cùng truy cập dịch vụ |
| Song song | Những phép tính nào thực sự chạy cùng lúc? | Hai phần xử lý ảnh chạy trên hai lõi CPU |
| Bất đồng bộ | Bên gọi có phải chờ hoàn thành ngay không? | Gửi yêu cầu tạo báo cáo và nhận một mã công việc |

Ba khái niệm có thể cùng xuất hiện nhưng không đồng nghĩa. Một lời gọi trả về `CompletableFuture` có thể đã có sẵn kết quả, vì vậy kiểu trả về này tự nó không chứng minh có một luồng mới. Một tác vụ được chuyển sang worker vẫn có thể dùng HTTP client dạng blocking và chờ mạng bên trong worker. Chuyển nơi chờ không biến thư viện blocking thành thư viện non-blocking.

Đồng thời cũng đã tồn tại trong nhiều ứng dụng Spring trước khi lập trình viên thêm `@Async`: máy chủ HTTP thường phục vụ nhiều yêu cầu, listener nhận nhiều thông điệp, lịch chạy có thể hoạt động cùng lúc với request. Vì vậy, tránh dùng annotation bất đồng bộ không có nghĩa là tránh được mọi vấn đề chia sẻ dữ liệu.

## 2. Đồng thời nhằm cải thiện điều gì?

### Giảm thời gian chờ của một yêu cầu

Giả sử màn hình tổng quan cần thông tin khách hàng từ dịch vụ A mất khoảng 180 ms và lịch sử mua hàng từ dịch vụ B mất khoảng 260 ms. Nếu hai truy vấn độc lập:

```text
Tuần tự:     A ── 180 ms ──> B ── 260 ms ──> ghép kết quả
Đồng thời:   A ── 180 ms ──┐
             B ── 260 ms ──┴──> ghép kết quả
```

Trong điều kiện không phải xếp hàng, thời gian cho hai nhánh có thể gần nhánh chậm hơn thay vì tổng hai nhánh. Các con số này minh họa cách suy luận, không phải cam kết hiệu năng: vẫn có chi phí gửi việc, ghép kết quả, mạng và tranh chấp tài nguyên.

Nếu truy vấn B cần mã do A vừa tạo, phải giữ đúng thứ tự phụ thuộc. Cố chạy hai bước đồng thời sẽ làm sai nghiệp vụ hoặc phải thêm cơ chế chờ phức tạp mà không đạt lợi ích mong muốn.

### Giữ luồng phục vụ người dùng tập trung vào công việc cần thiết

Việc tạo báo cáo lớn có thể mất vài chục giây. Thay vì buộc người dùng giữ kết nối HTTP đến khi hoàn thành, hệ thống có thể nhận yêu cầu, tạo bản ghi công việc và trả mã để tra cứu trạng thái.

Cần phân biệt ba mốc nghiệp vụ: **đã nhận yêu cầu**, **đã đưa vào xử lý** và **đã hoàn thành**. Trả HTTP 202 chỉ thể hiện yêu cầu đã được chấp nhận xử lý; không nên hiển thị như báo cáo đã tạo thành công. Một thiết kế có thể dùng các trạng thái `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED` để người dùng theo dõi.

### Tăng khả năng phục vụ khi phần lớn thời gian là chờ I/O

Một tác vụ gọi mạng hoặc truy vấn cơ sở dữ liệu có thể dành nhiều thời gian chờ hơn tính toán. Cho các tác vụ độc lập cùng tiến triển giúp sử dụng thời gian chờ đó. Nhưng nếu mọi tác vụ cùng dồn vào một cơ sở dữ liệu đã bão hòa, thêm concurrency chỉ tạo thêm người xếp hàng.

Với tác vụ nặng CPU như nén hoặc xử lý ảnh, giới hạn CPU là yếu tố chính. Chia nhỏ công việc và chạy song song chỉ có ích khi phần việc đủ lớn, đủ độc lập và chi phí phối hợp hợp lý. Việc tạo nhiều luồng vượt xa khả năng CPU không tự tạo thêm năng lực tính toán.

### Chủ động khởi chạy công việc theo thời gian

Đối soát, đồng bộ dữ liệu và dọn dữ liệu hết hạn cần một nguồn kích hoạt theo thời gian. Bài toán này khác việc tách một lời gọi khỏi luồng đang phục vụ request, dù khi chạy chúng vẫn phải chia sẻ CPU, bộ nhớ, kết nối và các bean với phần còn lại của ứng dụng.

## 3. Các công cụ nằm ở đâu trong Spring?

| Thành phần | Vai trò | Điểm cần nhớ |
| --- | --- | --- |
| `TaskExecutor` | Tiếp nhận một tác vụ để thực thi theo chiến lược đã cấu hình | Đây là abstraction; không phải mọi implementation đều chạy bất đồng bộ |
| `ThreadPoolTaskExecutor` | Quản lý thực thi bằng thread pool có thể cấu hình | Cần chọn số worker, sức chứa hàng đợi và chính sách từ chối |
| `@Async` | Khai báo một phương thức bean cần thực thi qua executor | Cần bật hỗ trợ và gọi qua Spring proxy ở chế độ mặc định |
| `CompletableFuture` | Biểu diễn kết quả sẽ hoàn thành và ghép các bước xử lý | Là API Java; cách thực thi phụ thuộc cách tạo future và executor |
| `TaskScheduler`, `@Scheduled` | Khởi chạy công việc theo thời điểm hoặc chu kỳ | Lịch chạy không thay thế việc quản lý trạng thái nghiệp vụ |
| Virtual threads | Một lựa chọn thực thi luồng nhẹ của JVM | Phù hợp để cân nhắc cho nhiều công việc chờ I/O; tài nguyên ngoài JVM vẫn hữu hạn |

Spring cung cấp hai abstraction riêng cho thực thi công việc và lập lịch là `TaskExecutor` và `TaskScheduler`. Với chế độ proxy mặc định của `@Async`, lời gọi nội bộ như `this.doWork()` không đi qua proxy nên không được chuyển sang thực thi bất đồng bộ nhờ annotation đó. Tách phương thức xử lý sang bean khác là cách thường dùng để thể hiện ranh giới lời gọi. Xem [tài liệu Task Execution and Scheduling của Spring](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

Không nên coi `@Async` là một nền tảng hàng đợi bền vững. Tác vụ chỉ đang nằm trong bộ nhớ của tiến trình có thể mất khi tiến trình dừng đột ngột. Nếu yêu cầu là tiếp tục sau restart, retry có kiểm soát và tra cứu được lịch sử, cần thiết kế lưu trạng thái, hàng đợi bền vững hoặc hạ tầng xử lý công việc thích hợp.

## 4. Những tình huống sử dụng thường gặp

### 4.1. Tổng hợp dữ liệu từ nhiều dịch vụ độc lập

Một trang chi tiết sản phẩm lấy giá, tồn kho và đánh giá. Có thể khởi chạy các truy vấn độc lập rồi ghép kết quả. Trước khi triển khai cần quyết định:

- Trường nào bắt buộc, trường nào được phép thiếu hoặc dùng dữ liệu cũ.
- Deadline chung của yêu cầu và timeout của từng client là bao lâu.
- Một nhánh thất bại thì trả lỗi toàn bộ hay trả phản hồi có phần dữ liệu thiếu.
- Bao nhiêu cuộc gọi được phép đồng thời đến từng dịch vụ phía sau.

Không nên tự động thay lỗi tồn kho bằng `0`: người dùng có thể hiểu sản phẩm hết hàng dù hệ thống chỉ không truy vấn được dữ liệu. Fallback phải mang ý nghĩa nghiệp vụ rõ ràng.

### 4.2. Thực hiện công việc sau một thao tác chính

Sau khi đơn hàng được ghi nhận, hệ thống có thể gửi email hoặc cập nhật một báo cáo phụ. Việc tách phần này giúp giảm thời gian phản hồi nếu nghiệp vụ cho phép hoàn thành sau.

Tuy nhiên, gửi tác vụ trong lúc transaction tạo đơn hàng chưa commit có thể khiến worker đọc chưa thấy đơn hàng hoặc gửi thông báo cho một đơn hàng cuối cùng bị rollback. Cần xác định mốc phát việc sau commit. Nếu không được phép mất sự kiện khi tiến trình dừng giữa commit và gửi việc, cần một cơ chế bền vững như transactional outbox; một lời gọi `@Async` đơn lẻ không giải quyết khoảng trống đó.

### 4.3. Xử lý lô có giới hạn

Nhập danh sách khách hàng, sinh hóa đơn hoặc chuyển đổi nhiều tệp là các bài toán có thể tách thành từng phần. Đơn vị chia việc phải đủ nhỏ để theo dõi lỗi nhưng không quá nhỏ đến mức chi phí lập lịch chiếm phần lớn thời gian.

Không gửi hàng trăm nghìn tác vụ vào executor trong một vòng lặp mà không kiểm soát sức chứa. Một đợt nhập lớn có thể chiếm toàn bộ bộ nhớ hoặc làm các yêu cầu trực tuyến không còn tài nguyên. Có thể chia lô, giới hạn số phần việc đang chạy, lưu tiến độ và tách ngân sách tài nguyên cho xử lý nền.

### 4.4. Đồng bộ hoặc dọn dữ liệu theo lịch

Một công việc cần chạy sau mỗi lần trước kết thúc có thể phù hợp với fixed delay; một công việc theo lịch giờ trong ngày có thể phù hợp với cron. Hãy chọn lịch từ yêu cầu nghiệp vụ thay vì từ giá trị annotation dễ viết nhất.

Cần hỏi thêm: công việc kéo dài hơn chu kỳ dự kiến thì sao, lần chạy trước thất bại xử lý thế nào, và ứng dụng có nhiều instance không? Một annotation trong từng instance không tự tạo ra quyền thực thi duy nhất cho toàn cụm. Khi chỉ được phép có một instance thực hiện, cần cơ chế điều phối hoặc khóa phân tán phù hợp; thao tác cũng nên có khả năng chạy lặp an toàn.

### 4.5. Phục vụ nhiều lời gọi blocking bằng virtual threads

Virtual threads có thể giúp tăng khả năng phục vụ khi rất nhiều công việc dành phần lớn thời gian chờ I/O, trong khi vẫn giữ cách viết mã tuần tự. Chúng không làm một phép tính CPU chạy nhanh hơn. Xem [hướng dẫn Virtual Threads của Java 21](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html).

Trong Spring Boot có hỗ trợ phù hợp, lựa chọn virtual threads cần Java 21 trở lên và có thể được bật bằng `spring.threads.virtual.enabled=true`. Executor tự cấu hình còn phụ thuộc các bean executor mà ứng dụng đã khai báo. Vì vậy phải xác nhận cấu hình thực tế của phiên bản đang dùng thay vì mặc định rằng mọi pool và scheduler đã đổi sang virtual threads. Xem [Task Execution and Scheduling của Spring Boot](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html).

Dù có rất nhiều virtual threads, cơ sở dữ liệu vẫn có thể chỉ cấp vài chục kết nối và dịch vụ đối tác vẫn có quota. Cần giới hạn số thao tác đang sử dụng các tài nguyên này; đổi loại luồng không thay thế kiểm soát quá tải.

## 5. Ví dụ: lấy hai nguồn dữ liệu cho màn hình tổng quan

Giả sử thông tin khách hàng và lịch sử mua hàng là hai dữ liệu độc lập. Ví dụ dưới đây minh họa ranh giới giữa cấu hình executor, công việc I/O và bước ghép kết quả. Các lớp được đặt trong những file riêng thuộc package được Spring quét; bỏ qua khai báo `package` cho ngắn gọn. Cú pháp `record` yêu cầu Java 16 trở lên.

### Bước 1: Khai báo executor có giới hạn

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncConfiguration {
    @Bean("lookupExecutor")
    public ThreadPoolTaskExecutor lookupExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("lookup-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

Các giá trị 4, 8 và 20 chỉ để minh họa, cần điều chỉnh từ tải và giới hạn của dịch vụ phía sau. Khi các core worker đều bận, tác vụ được xếp hàng; khi hàng đợi đầy, pool mới có thể tăng đến giới hạn tối đa. Nếu vẫn không nhận thêm được việc, chính sách trên từ chối tác vụ. `ThreadPoolTaskExecutor` có thể báo `TaskRejectedException`; bên gửi việc phải xử lý tình huống này. Spring quản lý vòng đời executor được khai báo qua `@Bean`. Xem [API ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html).

### Bước 2: Đặt các lời gọi I/O trong một bean riêng

Giả định ứng dụng đã có hai bean `CustomerClient` và `OrderClient`. Mỗi client cung cấp phương thức `fetch(long customerId)` trả về `String`, dùng client HTTP hoặc tầng truy cập dữ liệu được cấu hình timeout. Đây là các điểm tích hợp cần cung cấp trong ứng dụng thực tế; ví dụ không phải toàn bộ một dự án có thể chạy độc lập.

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class DashboardLookups {
    private final CustomerClient customerClient;
    private final OrderClient orderClient;

    public DashboardLookups(CustomerClient customerClient,
                            OrderClient orderClient) {
        this.customerClient = customerClient;
        this.orderClient = orderClient;
    }

    @Async("lookupExecutor")
    public CompletableFuture<String> customer(long customerId) {
        String customer = customerClient.fetch(customerId);
        return CompletableFuture.completedFuture(customer);
    }

    @Async("lookupExecutor")
    public CompletableFuture<String> orders(long customerId) {
        String orders = orderClient.fetch(customerId);
        return CompletableFuture.completedFuture(orders);
    }
}
```

`completedFuture(...)` ở đây đóng gói giá trị sau khi client đã trả kết quả trong worker. Future mà bên gọi nhận từ proxy dùng để theo dõi toàn bộ lần thực thi bất đồng bộ. Phương thức `@Async` có thể trả `void` hoặc kiểu `Future`, trong đó `CompletableFuture` thuận tiện cho bước ghép kết quả. Xem [API @Async](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/annotation/Async.html).

Các client dùng chung cũng phải hỗ trợ cách truy cập đồng thời này. Không truyền một entity đang gắn với persistence context hoặc một đối tượng chứa trạng thái request có thể thay đổi vào worker rồi giả định nó an toàn.

### Bước 3: Ghép kết quả mà không chờ tuần tự từng nhánh

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Service;

@Service
public class DashboardService {
    private final DashboardLookups lookups;

    public DashboardService(DashboardLookups lookups) {
        this.lookups = lookups;
    }

    public CompletableFuture<Dashboard> load(long customerId) {
        CompletableFuture<String> customer = lookups.customer(customerId);
        CompletableFuture<String> orders = lookups.orders(customerId);

        return customer.thenCombine(orders, Dashboard::new)
                .orTimeout(800, TimeUnit.MILLISECONDS);
    }

    public record Dashboard(String customer, String orders) {}
}
```

Hai lời gọi được gửi trước khi ghép kết quả, vì vậy có cơ hội tiến triển đồng thời nếu executor và các nguồn dữ liệu có năng lực. `thenCombine` chỉ tạo kết quả thành công khi cả hai đầu vào thành công; lỗi của một nhánh dẫn đến kết quả ghép thất bại. Tầng gọi phải quan sát và ánh xạ lỗi đó thành phản hồi thích hợp, thay vì bỏ qua future.

`orTimeout` giới hạn thời gian chờ hoàn thành future ghép kể từ khi được áp dụng, không tự bảo đảm dừng các lời gọi HTTP hoặc JDBC đang chạy. Timeout trên từng client và deadline của toàn yêu cầu vẫn cần thiết. Các hàm như `supplyAsync` nếu không truyền executor thường sử dụng common pool; các bước `thenCombine` không có hậu tố `Async` không bảo đảm chạy trên một pool riêng. Xem [API CompletableFuture của Java](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

Nếu executor từ chối ngay ở bước gửi việc, lời gọi phương thức có thể ném lỗi trước khi trả future; timeout trên future không xử lý thay tình huống này. Nếu nhánh đầu đã được nhận nhưng nhánh sau bị từ chối, nhánh đầu cũng không tự động bị hủy. Đây là lý do cần thiết kế cả giới hạn nhận việc và cách xử lý thất bại khi gửi từng nhánh.

Ví dụ này vẫn cần hai nguồn dữ liệu thật, timeout của client và xử lý lỗi ở tầng gọi trước khi dùng trong một chức năng hoàn chỉnh. Nó thể hiện cấu trúc tổ chức công việc, không đưa ra cấu hình pool tối ưu cho mọi ứng dụng.

## 6. Các ranh giới an toàn phải xác định từ đầu

### Trạng thái dùng chung trong bean

Spring mặc định dùng singleton scope: một bean definition thường tương ứng với một instance trong một container. Nhiều request hoặc worker có thể cùng gọi instance đó. Scope này không tự biến các field có thể thay đổi thành dữ liệu an toàn cho nhiều luồng. Xem [Bean Scopes của Spring](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html).

Ví dụ sau nguy hiểm vì thông tin của một lần gọi được giữ ở field dùng chung:

```java
@Service
public class UnsafeReportService {
    private String currentCustomerId;

    public String build(String customerId) {
        currentCustomerId = customerId;
        return "Báo cáo của " + currentCustomerId;
    }
}
```

Một lần gọi khác có thể ghi đè `currentCustomerId` giữa phép gán và phép đọc. Dùng tham số và biến cục bộ cho dữ liệu riêng của lần gọi giúp loại bỏ trạng thái chia sẻ không cần thiết:

```java
public String build(String customerId) {
    String reportOwner = customerId;
    return "Báo cáo của " + reportOwner;
}
```

Biến cục bộ không làm đối tượng mà nó tham chiếu trở thành bất biến. Nếu nhiều luồng vẫn giữ cùng một `List` có thể sửa, tranh chấp vẫn tồn tại. Với trạng thái bắt buộc chia sẻ, cần xác định thao tác nguyên tử, dùng cấu trúc phù hợp hoặc cơ chế đồng bộ. Các ràng buộc số dư, tồn kho hay tính duy nhất thường còn cần được bảo vệ ở tầng dữ liệu, nhất là khi có nhiều instance ứng dụng.

### Ngữ cảnh và transaction khi chuyển luồng

Không nên giả định mọi dữ liệu gắn với luồng gọi đều xuất hiện ở worker. Trace ID, MDC phục vụ logging, thông tin xác thực hoặc tenant cần được truyền theo cơ chế phù hợp và dọn sạch khi dùng lại worker. Chỉ truyền dữ liệu cần thiết và tránh giữ tham chiếu đến cả request lâu hơn vòng đời của nó.

Với transaction dạng imperative được quản lý bằng `PlatformTransactionManager`, ngữ cảnh transaction gắn với luồng hiện tại và không tự truyền sang luồng mới. Nếu worker cần transaction riêng, phải xác định ranh giới của nó; transaction đó không mặc nhiên trở thành một phần nguyên tử của transaction bên gọi. Xem [API @Transactional](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html).

### Lỗi, quá tải và thời gian chờ

Một thiết kế đồng thời cần trả lời ít nhất bốn câu hỏi:

| Câu hỏi | Hệ quả nếu bỏ qua |
| --- | --- |
| Ai quan sát lỗi sau khi bên gọi đã tiếp tục? | Công việc thất bại nhưng người dùng hoặc bộ phận vận hành không biết |
| Khi worker và hàng đợi đầy thì xử lý thế nào? | Tải dồn kéo dài hoặc công việc bị mất mà không được ghi nhận |
| Sau bao lâu một kết quả không còn hữu ích? | Tác vụ tiếp tục tiêu tốn tài nguyên cho yêu cầu đã hết hạn |
| Có được phép làm lại cùng công việc không? | Retry hoặc gửi trùng có thể tạo hai hóa đơn, hai email hoặc hai giao dịch |

Với `@Async` trả `void`, lỗi không được truyền về bên gọi qua giá trị kết quả; cần cơ chế quan sát như `AsyncUncaughtExceptionHandler`. Một `try/catch` chỉ bao quanh lời gọi bên ngoài không bắt được lỗi phát sinh muộn trong worker. Nếu retry, cần giới hạn số lần, thời gian chờ và điều kiện retry; tránh nhiều tác vụ cùng retry ngay lúc dịch vụ phía sau đang quá tải. Cơ chế xử lý lỗi của annotation được mô tả trong [tài liệu Spring về @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async).

## 7. Chọn hướng xử lý từ yêu cầu nghiệp vụ

| Nhu cầu | Hướng cân nhắc | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Một thao tác ngắn, cần ngay kết quả | Giữ luồng xử lý đơn giản | Đã đo được nút thắt thực sự chưa? |
| Nhiều truy vấn độc lập trong cùng phản hồi | Executor và ghép future | Deadline chung, giới hạn fan-out, chính sách lỗi từng nhánh |
| Công việc phụ được phép hoàn thành sau | Tác vụ nền có quan sát kết quả | Có được mất việc khi restart không? Có cần chạy sau commit không? |
| Công việc dài cần theo dõi và phục hồi | Lưu trạng thái và hạ tầng xử lý công việc phù hợp | Tiến độ, retry, idempotency, phục hồi sau sự cố |
| Chạy theo thời gian | Scheduling | Múi giờ, thời lượng chạy, điều phối khi nhiều instance |
| Rất nhiều thao tác blocking chờ I/O | Cân nhắc virtual threads khi nền tảng hỗ trợ | Giới hạn kết nối, quota, bộ nhớ và cấu hình thực tế |
| Phép tính nặng CPU | Chia việc và giới hạn mức song song | CPU được cấp, chi phí chia/ghép và tác động lên request khác |

Không chọn kích thước pool chỉ từ số request mong muốn. Ví dụ mỗi request tạo ba truy vấn sẽ gây áp lực khác với một request chỉ tạo một truy vấn. Cần nhìn toàn bộ đường đi: số yêu cầu vào, số nhánh mỗi yêu cầu, hàng đợi, worker, connection pool và năng lực của dịch vụ đích.

Khi đánh giá một phương án, nên đo thời gian phản hồi ở các phân vị như p95/p99, số tác vụ đang chạy, thời gian xếp hàng, số lần bị từ chối, timeout và mức sử dụng kết nối. Kết quả trung bình đẹp có thể che giấu một nhóm người dùng phải chờ rất lâu khi hàng đợi bắt đầu tích tụ.

## 8. Tự kiểm tra qua một tình huống

Một hệ thống bán hàng thực hiện ba việc khi khách xác nhận đơn: lưu đơn, gọi dịch vụ gợi ý sản phẩm và gửi email. Khi tải tăng, API chậm và đôi lúc email báo một đơn hàng không tồn tại.

Hãy phân tích theo các câu hỏi sau:

1. Việc nào quyết định thành công của đơn hàng, việc nào được phép thất bại riêng?
2. Gợi ý sản phẩm có thực sự phải nằm trên đường phản hồi xác nhận đơn không?
3. Email được phát trước hay sau khi transaction lưu đơn commit?
4. Nếu ứng dụng dừng sau commit, yêu cầu gửi email còn được giữ ở đâu?
5. Khi dịch vụ email chậm, số tác vụ và hàng đợi có giới hạn không?
6. Bean gửi email có giữ thông tin đơn hàng hiện tại trong field dùng chung không?

Một hướng thiết kế hợp lý là giữ phần xác nhận đơn ở ranh giới transaction rõ ràng, xác định việc gợi ý có cần chờ hay có thể bỏ qua theo chính sách nghiệp vụ, và phát yêu cầu gửi email từ thông tin đã commit. Nếu email bắt buộc phải được gửi dù tiến trình gặp sự cố, cần lưu yêu cầu bền vững cùng cơ chế xử lý lại an toàn. Sau đó mới lựa chọn executor, scheduling hoặc cơ chế tiêu thụ hàng đợi phù hợp với mức độ bảo đảm đã yêu cầu.