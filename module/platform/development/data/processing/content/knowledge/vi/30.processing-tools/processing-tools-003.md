# Vai trò Spring Batch với công việc theo lô có tiến độ

Trong một hệ thống xử lý dữ liệu, không phải mọi công việc đều kết thúc sau một yêu cầu HTTP hoặc có thể giữ toàn bộ dữ liệu trong bộ nhớ. Một đợt nhập một triệu bản ghi, chuẩn hóa dữ liệu khách hàng vào cuối ngày hay đối soát đơn hàng tháng có thể kéo dài hàng phút đến hàng giờ. Người vận hành cần trả lời được: **công việc đã xử lý đến đâu, phần nào đã ghi thành công, gặp lỗi ở bước nào, có thể tiếp tục từ điểm đã dừng hay phải chạy lại toàn bộ?**

**Spring Batch** là framework thuộc hệ sinh thái Spring dành cho **xử lý dữ liệu theo lô có trạng thái và vòng đời rõ ràng**. Framework cung cấp mô hình `Job`, `Step`, `ItemReader`, `ItemProcessor`, `ItemWriter`, ranh giới giao dịch, cơ chế lưu metadata và khả năng khởi động lại công việc. Đây là một công cụ phù hợp với mô-đun **DATA_PROCESSING**, nơi pipeline cần thực hiện chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java, Java Collections hoặc Stream API, đồng thời kiểm soát lỗi, điều tiết tải và kiểm chứng kết quả.

Bài học thuộc chương **Công cụ xử lý**. Trọng tâm là vai trò của Spring Batch khi xử lý **theo lô có tiến độ**, không phải giới thiệu một thư viện thay thế toàn bộ Java Stream API hay một hệ thống streaming phân tán.

## 1. Tại sao một chương trình xử lý lô cần framework?

Hãy xét yêu cầu nhập 800.000 giao dịch từ tệp CSV vào cơ sở dữ liệu. Từng dòng cần được chuẩn hóa tên khách hàng, kiểm tra số tiền, loại bỏ bản ghi không hợp lệ theo quy tắc, rồi ghi vào bảng đích.

Một vòng lặp Java đơn giản có thể xử lý dữ liệu:

```java
for (TransactionRow row : rows) {
    if (isValid(row)) {
        TransactionRow normalized = normalize(row);
        save(normalized);
    }
}
```

Đoạn mã minh họa logic biến đổi; các kiểu và hàm ở đây là thành phần giả định của ứng dụng. Với tập dữ liệu nhỏ, cách làm này có thể đủ. Nhưng khi dữ liệu lớn và quá trình có thể bị gián đoạn, ứng dụng còn phải tự giải quyết các câu hỏi vận hành:

- Nếu tiến trình chết ở dòng thứ 370.000, làm thế nào biết phần nào đã commit?
- Nên ghi từng bản ghi hay theo nhóm để giảm số lần giao dịch và hạn chế bộ nhớ?
- Nếu 20 dòng sai định dạng nhưng các dòng còn lại hợp lệ, có bỏ qua và ghi nhận lỗi hay dừng cả lô?
- Nếu cơ sở dữ liệu tạm thời mất kết nối, có thể thử lại bao nhiêu lần và ở bước nào?
- Khi cần xem tiến độ, các số `read`, `processed`, `written`, `skipped` và `failed` lấy từ đâu?
- Làm sao phân biệt một lần chạy đã hoàn thành với một lần bị dừng hoặc thất bại?

Spring Batch cung cấp cấu trúc để trả lời các câu hỏi này. Logic nghiệp vụ như `normalize` và `isValid` vẫn do lập trình viên viết; Spring Batch quản lý cách dữ liệu đi qua các bước và cách lưu thông tin thực thi.

### Phân biệt vai trò các công cụ

| Công cụ | Mạnh ở đâu? | Chưa tự giải quyết điều gì? |
| --- | --- | --- |
| **Java Collections / Stream API** | Biến đổi, lọc, gom nhóm, join và tổng hợp dữ liệu trong ứng dụng Java. | Không tự lưu tiến độ chạy dài, trạng thái Job hay checkpoint để restart sau khi JVM dừng. |
| **ExecutorService / CompletableFuture** | Chạy đồng thời, chờ kết quả, giới hạn số luồng, hủy tác vụ. | Không tự bảo đảm lịch sử thực thi, checkpoint dữ liệu hay khôi phục batch. |
| **Spring Batch** | Điều phối công việc theo lô, chia Step/Chunk, quản lý giao dịch và metadata, restart, retry/skip. | Không thay thế logic biến đổi, không tự tạo kết quả đúng cho mọi nguồn dữ liệu và không mặc nhiên bảo đảm exactly-once với hệ thống bên ngoài. |
| **Công cụ lập lịch** (cron, Kubernetes CronJob, bộ lập lịch ứng dụng) | Quyết định **khi nào** bắt đầu công việc. | Không tự xử lý từng bản ghi hoặc lưu trạng thái nội bộ của từng Step theo mô hình Spring Batch. |

Spring Batch có thể chạy trong ứng dụng Spring Boot, trong một quy trình được lên lịch hoặc được kích hoạt theo yêu cầu. Cơ chế lên lịch và cơ chế xử lý batch là hai trách nhiệm khác nhau.

## 2. Kiến trúc cơ bản: Job, Step và Chunk

Một Job biểu diễn **một công việc nghiệp vụ hoàn chỉnh** như “nhập doanh số ngày 29-11”. Một Job có thể gồm nhiều Step để đọc, làm sạch, ghi dữ liệu và đối soát.

```mermaid
flowchart TD
    T[Scheduler / API / CLI] --> L[JobLauncher]
    L --> J[Job: importSalesJob]
    J --> S1[Step 1: đọc và làm sạch CSV]
    S1 --> R[ItemReader]
    R --> P[ItemProcessor]
    P --> W[ItemWriter]
    S1 --> S2[Step 2: đối soát sau nhập]
    J -. metadata chạy .-> Repo[(JobRepository)]
    S1 -. checkpoint / counts .-> Repo
    S2 -. kết quả Step .-> Repo
```

| Khái niệm | Vai trò | Ví dụ trong pipeline |
| --- | --- | --- |
| `Job` | Định nghĩa quy trình hoàn chỉnh gồm một hoặc nhiều Step. | `importSalesJob`. |
| `JobParameters` | Tham số xác định lần xử lý, có tham số tham gia nhận dạng `JobInstance`. | Đường dẫn tệp, ngày dữ liệu, mã nguồn. |
| `JobInstance` | Định danh logic của một Job với tập tham số nhận dạng. | Nhập doanh số ngày 29-11 từ nguồn A. |
| `JobExecution` | Thông tin **một lần thực thi** của một JobInstance. | Lần đầu FAILED, lần chạy lại COMPLETED. |
| `Step` | Đơn vị xử lý có ranh giới trạng thái và giao dịch riêng. | Đọc CSV, làm sạch, ghi dữ liệu. |
| `StepExecution` | Thông tin thực thi một Step: trạng thái, bộ đếm, thời gian, lỗi. | Đã đọc 12.000, ghi 11.950, lọc 50. |
| `ItemReader<T>` | Lấy dần từng đơn vị dữ liệu từ nguồn. | Đọc từng dòng CSV hoặc từng dòng JDBC. |
| `ItemProcessor<I,O>` | Biến đổi, kiểm tra hoặc lọc từng item. | Chuẩn hóa tên; trả `null` để lọc bỏ. |
| `ItemWriter<O>` | Ghi nhóm item đầu ra. | Batch insert vào bảng đích. |
| `JobRepository` | Lưu metadata Job/Step, execution và execution context. | Trạng thái COMPLETED/FAILED, counts và checkpoint. |
| `JobExplorer` | Cung cấp API đọc metadata thực thi. | Màn hình theo dõi tiến độ hoặc truy vấn lịch sử. |

`JobRepository` là bộ phận quan trọng giúp Spring Batch quản lý công việc **qua nhiều lần thực thi**. Trong hệ thống cần restart tin cậy, hãy cấu hình repository bền vững, thường bằng cơ sở dữ liệu quan hệ và các bảng metadata được khởi tạo đúng phiên bản Spring Batch.

### Hai cách viết Step thường gặp

- **Chunk-oriented Step**: đọc từng item, xử lý rồi ghi theo nhóm; thích hợp nhập tệp, chuyển đổi bản ghi, load dữ liệu sang bảng đích.
- **Tasklet Step**: chạy một thao tác tùy biến, chẳng hạn kiểm tra sự tồn tại của tệp, di chuyển tệp sau khi nhập hoặc gọi một thủ tục đối soát. Cần quản lý trạng thái và tính có thể chạy lại phù hợp.

Chọn theo ranh giới nghiệp vụ. Không cần ép mọi thao tác thành reader–processor–writer, nhưng cũng không nên nhét toàn bộ quá trình dài vào một Tasklet duy nhất nếu cần theo dõi số item và checkpoint theo nhóm.

## 3. Chunk-oriented processing tạo tiến độ và ranh giới giao dịch như thế nào?

Giả sử Step sử dụng `chunk(100, transactionManager)`:

1. `ItemReader` lần lượt đọc tối đa 100 item (hoặc đến khi hết dữ liệu).
2. `ItemProcessor` xử lý từng item; item trả về `null` được **lọc**, không đưa vào writer.
3. `ItemWriter` nhận một `Chunk` gồm các item còn lại và ghi chúng.
4. Nếu xử lý và ghi thành công, giao dịch của chunk được commit; metadata, counts và trạng thái của các thành phần có hỗ trợ `ItemStream` được cập nhật theo cơ chế checkpoint.
5. Tiếp tục chunk kế tiếp cho tới khi nguồn dữ liệu kết thúc hoặc Step bị lỗi/dừng.

```mermaid
flowchart LR
    I[(CSV / JDBC)] --> R[Reader]
    R --> P[Processor]
    P -->|item hợp lệ| B[Chunk tối đa 100 item đọc]
    P -->|trả về null| F[Lọc]
    B --> W[Writer]
    W -->|Commit thành công| DB[(Bảng đích)]
    W -. rollback khi lỗi .-> RR[Retry / Skip / Fail]
```

Sơ đồ minh họa luồng khái niệm: thực tế chunk gom item đầu vào, processor lọc/biến đổi và writer nhận tập đầu ra sau xử lý. Khi một chunk đọc 100 bản ghi nhưng lọc 5, writer có thể chỉ nhận 95 bản ghi. Vì vậy **`readCount` và `writeCount` khác nhau là bình thường**, không tự động là mất dữ liệu.

### Chunk size ảnh hưởng điều gì?

| Chunk size | Điểm mạnh | Đánh đổi |
| --- | --- | --- |
| Rất nhỏ, ví dụ 1–10 | Giao dịch ngắn; khi lỗi dễ thu hẹp phần cần làm lại. | Nhiều lượt commit, overhead cao; throughput có thể thấp. |
| Trung bình, ví dụ 100–1.000 | Cân bằng số lần ghi, bộ nhớ và khả năng rollback. | Phải đo theo kích thước item và độ trễ DB. |
| Rất lớn, ví dụ hàng chục nghìn | Có thể giảm số lần commit với một số tải. | Giữ nhiều dữ liệu, giao dịch dài, lock lâu và rollback tốn kém. |

**Chunk size không phải số luồng** và cũng không có nghĩa Spring Batch đọc toàn bộ tệp vào RAM. Một reader phù hợp có thể đọc tuần tự từng item; số item đang giữ còn phụ thuộc processor, writer, buffering, retry và cấu hình truy cập dữ liệu.

Với nguồn/đích giao dịch qua nhiều hệ thống, chỉ một ranh giới chunk **không** bảo đảm tất cả tác dụng phụ được rollback cùng nhau. Ví dụ: nếu Step vừa ghi vào DB vừa gọi một API ngoài, DB rollback không thu hồi được API call đã hoàn thành.

## 4. Tiến độ thực thi nằm ở đâu?

Mỗi lần Step chạy có một `StepExecution`. Spring Batch theo dõi các bộ đếm và trạng thái hữu ích:

| Thuộc tính | Diễn giải | Khi cần xem |
| --- | --- | --- |
| `readCount` | Số item được reader đọc thành công. | Lượng dữ liệu đầu vào đã đi vào xử lý. |
| `writeCount` | Số item được writer ghi theo thống kê Step. | Lượng đầu ra mà Step đã ghi thành công theo ranh giới thực thi. |
| `filterCount` | Số item processor loại bỏ bằng cách trả về `null`. | Bao nhiêu item bị lọc theo quy tắc nghiệp vụ. |
| `readSkipCount` | Số item bị skip do lỗi khi đọc. | Lỗi định dạng hoặc đọc nguồn được cấu hình cho phép bỏ qua. |
| `processSkipCount` | Số item bị skip do lỗi khi xử lý. | Lỗi validation/biến đổi được cấu hình cho phép bỏ qua. |
| `writeSkipCount` | Số item bị skip khi ghi. | Lỗi đầu ra được cấu hình cho phép bỏ qua. |
| `commitCount` | Số lần giao dịch Step được commit theo bộ đếm. | Tốc độ commit và nhịp checkpoint, không phải tổng item. |
| `rollbackCount` | Số lần rollback trong phạm vi Step. | Chẩn đoán retry, lỗi giao dịch hoặc dữ liệu. |
| `BatchStatus` / `ExitStatus` | Trạng thái kỹ thuật và kết quả kết thúc của Step/Job. | Phân biệt STARTED, COMPLETED, FAILED, STOPPED với kết quả nghiệp vụ. |

Bộ đếm phục vụ quan sát thực thi; chúng không thay thế kiểm chứng số bản ghi tại hệ thống đích. Nếu writer tạo side effect ở dịch vụ ngoài, các bộ đếm không đủ để chứng minh nơi nhận đã commit chính xác từng item.

### Công thức % tiến độ: có điều kiện

Nếu biết trước **tổng số item đầu vào ổn định** là `totalInput`, ước lượng sơ bộ:

```text
readProgressPercent = 100 * readCount / totalInput
```

Ví dụ, tệp có 80.000 bản ghi đầu vào và Step đã đọc 20.000 bản ghi thành công thì có thể hiển thị khoảng **25% dữ liệu đã đọc**. Đây **không phải** “25% thời gian còn lại” và cũng không phải “25% dữ liệu đã được ghi chính xác”.

Những giới hạn cần ghi rõ trên giao diện:

- Nếu reader bỏ qua item hỏng bằng `readSkipCount`, tỷ lệ dựa riêng trên `readCount` có thể nhỏ hơn tiến độ thực tế.
- Nếu job có nhiều Step khác nhau, không lấy `readCount` của một Step để thay cho tiến độ tổng Job. Có thể hiển thị tiến độ riêng từng Step hoặc trọng số thời gian đã đo thực tế.
- Nếu dùng nguồn streaming hoặc truy vấn mà tổng số bản ghi chưa biết/đang thay đổi, không thể tính % chính xác từ một mẫu đếm tĩnh. Hãy hiển thị “đã đọc N”, tốc độ items/s và trạng thái.
- Khi Step đang chạy, số đếm đọc từ repository có thể chỉ phản ánh **các mốc metadata đã được commit/cập nhật**, không phải từng item trong thời gian thực.
- Chỉ hiển thị **hoàn thành** khi Job/Step có trạng thái kết thúc phù hợp; không suy ra COMPLETED từ phép chia chạm 100%.

Ngoài số lượng, giao diện vận hành nên hiển thị thời điểm bắt đầu, thời gian chạy, throughput, lỗi gần nhất, mã batch và kết quả đối soát sau ghi.

## 5. Ví dụ Spring Batch: nhập CSV, làm sạch và ghi JDBC theo chunk

Cấu hình minh họa sau theo kiểu API của **Spring Batch 5.x với Java 17**, dùng Spring Framework, Spring JDBC và một `JobRepository`/`PlatformTransactionManager` đã được ứng dụng cấu hình. Ví dụ viết rõ ranh giới của framework; cấu hình cơ sở dữ liệu, nguồn tệp và cơ chế chạy Job do ứng dụng Spring Boot hoặc hạ tầng đảm nhiệm.

Đầu vào CSV có header:

```csv
orderId,customer,amount
O-101,  Nguyen An  ,120.50
O-102, ,45.00
O-103,Tran Binh,230.00
```

Mục tiêu là viết vào bảng:

```sql
CREATE TABLE normalized_sale (
    order_id VARCHAR(50) PRIMARY KEY,
    customer VARCHAR(200) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL
);
```

Cấu hình Java:

```java
import java.math.BigDecimal;
import java.util.Locale;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class SalesImportJobConfig {

    public record RawSale(
            String orderId, String customer, BigDecimal amount) {}

    public record NormalizedSale(
            String orderId, String customer, BigDecimal amount) {}

    @Bean
    @StepScope
    public FlatFileItemReader<RawSale> saleReader(
            @Value("#{jobParameters['inputFile']}") String inputFile) {
        return new FlatFileItemReaderBuilder<RawSale>()
                .name("saleReader")
                .resource(new FileSystemResource(inputFile))
                .linesToSkip(1)
                .delimited()
                .names("orderId", "customer", "amount")
                .fieldSetMapper(fields -> new RawSale(
                        fields.readString("orderId"),
                        fields.readString("customer"),
                        fields.readBigDecimal("amount")))
                .build();
    }

    @Bean
    public ItemProcessor<RawSale, NormalizedSale> saleProcessor() {
        return row -> {
            String customer = row.customer().trim();
            if (customer.isEmpty()) {
                return null; // Lọc khỏi đầu ra; tăng filterCount.
            }
            if (row.amount().signum() < 0) {
                throw new IllegalArgumentException("Amount must be >= 0");
            }

            return new NormalizedSale(
                    row.orderId().trim(),
                    customer.toUpperCase(Locale.ROOT),
                    row.amount());
        };
    }

    @Bean
    public JdbcBatchItemWriter<NormalizedSale> saleWriter(DataSource ds) {
        return new JdbcBatchItemWriterBuilder<NormalizedSale>()
                .dataSource(ds)
                .sql("""
                     INSERT INTO normalized_sale (order_id, customer, amount)
                     VALUES (:id, :customer, :amount)
                     """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("id", item.orderId())
                                .addValue("customer", item.customer())
                                .addValue("amount", item.amount()))
                .build();
    }

    @Bean
    public Step importSalesStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<RawSale> saleReader,
            ItemProcessor<RawSale, NormalizedSale> saleProcessor,
            JdbcBatchItemWriter<NormalizedSale> saleWriter) {

        return new StepBuilder("importSalesStep", repository)
                .<RawSale, NormalizedSale>chunk(100, transactionManager)
                .reader(saleReader)
                .processor(saleProcessor)
                .writer(saleWriter)
                .build();
    }

    @Bean
    public Job importSalesJob(
            JobRepository repository, Step importSalesStep) {

        return new JobBuilder("importSalesJob", repository)
                .start(importSalesStep)
                .build();
    }
}
```

Mã minh họa sử dụng text block Java 17, có thể điều chỉnh theo schema và phiên bản dependency thực tế. Spring Batch cung cấp cấu trúc Step/Job; ứng dụng phải cấu hình hạ tầng batch metadata, transaction manager, datasource và cách kích hoạt Job. Khi dùng Spring Boot, cần phối hợp với cấu hình tự động của Boot theo phiên bản đang chạy; không thêm cấu hình `@EnableBatchProcessing` một cách tùy tiện khi chưa hiểu ảnh hưởng đến auto-configuration.

### Phân tích cách dữ liệu đi qua Step

Với ba bản ghi đầu vào trên:

- Reader bỏ qua dòng header nhờ `linesToSkip(1)` rồi tạo `RawSale` cho từng dòng.
- Processor chuẩn hóa khách hàng, giữ số tiền, và **lọc** `O-102` vì tên rỗng. `null` ở processor là phép lọc hợp lệ, không phải một lỗi mặc định.
- Writer gửi hai item còn lại xuống JDBC theo chunk; khóa `order_id` giúp nhận diện bản ghi.
- Nếu một bản ghi có số tiền âm, `IllegalArgumentException` khiến Step thất bại theo cấu hình hiện tại; chương trình chưa cấu hình skip hoặc retry.
- Với `chunk(100)`, ba dòng chỉ tạo một nhóm cuối nhỏ hơn 100 item. Với tệp lớn, Step tiếp tục chia chunk.

Lưu ý: `trim()` trên trường `customer` giả định không có giá trị `null`. Nếu dữ liệu thật có giá trị thiếu hoặc malformed, cần viết validation và chính sách xử lý lỗi tương ứng.

### Vì sao ví dụ hỗ trợ khái niệm restart?

`FlatFileItemReader` có khả năng tham gia vòng đời `ItemStream` và lưu trạng thái đọc qua `ExecutionContext` khi được cấu hình, gắn tên riêng và sử dụng đúng trong Step. `JobRepository` giữ metadata phục vụ khôi phục theo các ranh giới đã commit. Khi Job FAILED rồi khởi chạy lại **cùng JobInstance**, Spring Batch có thể tiếp tục từ checkpoint phù hợp thay vì tự động bắt đầu từ dòng đầu.

Điều đó phụ thuộc vào nhiều điều kiện: nguồn tệp cần giữ nội dung và vị trí tương thích giữa các lần chạy; metadata repository phải bền vững; writer và giao dịch phải bảo đảm việc ghi chunk/đánh dấu checkpoint nhất quán. Nếu writer gửi dữ liệu sang hệ thống ngoài giao dịch, hoặc tệp bị thay đổi sau lỗi, cần thiết kế idempotency và cơ chế đối soát riêng.

Trong ví dụ, `JdbcBatchItemWriter` dùng `DataSource`; để phối hợp commit nghiệp vụ với checkpoint JDBC một cách đáng tin cậy, transaction manager và repository phải có cấu hình tương thích với các nguồn tài nguyên thực tế. Không tự giả định hai cơ sở dữ liệu độc lập sẽ commit nguyên tử chỉ vì đều nằm trong một Spring Batch Job.

## 6. Đọc tiến độ và lịch sử bằng `JobExplorer`

Một trang giám sát có thể đọc metadata từ `JobExplorer`. Đoạn mã minh họa này chạy trong lớp service đã được Spring inject `JobExplorer`, với `executionId` là ID của lần chạy cần kiểm tra:

```java
JobExecution job = jobExplorer.getJobExecution(executionId);

if (job == null) {
    throw new IllegalArgumentException("Unknown executionId");
}

System.out.println("Job status: " + job.getStatus());
System.out.println("Job exit: " + job.getExitStatus());

for (StepExecution step : job.getStepExecutions()) {
    System.out.printf(
        "%s status=%s read=%d written=%d filtered=%d "
                + "readSkip=%d processSkip=%d writeSkip=%d "
                + "commit=%d rollback=%d%n",
        step.getStepName(),
        step.getStatus(),
        step.getReadCount(),
        step.getWriteCount(),
        step.getFilterCount(),
        step.getReadSkipCount(),
        step.getProcessSkipCount(),
        step.getWriteSkipCount(),
        step.getCommitCount(),
        step.getRollbackCount());
}
```

Các kiểu được dùng gồm `org.springframework.batch.core.JobExecution`, `org.springframework.batch.core.StepExecution` và `org.springframework.batch.core.explore.JobExplorer`. Đoạn trích chỉ đọc metadata; việc lưu/chia sẻ `executionId` cần thực hiện ở bước khởi chạy.

Với một dashboard thực tế, nên phân biệt:

1. **Tiến độ kỹ thuật:** trạng thái Job/Step, số item đã đọc/ghi/lọc/skip, tốc độ và thời gian thực thi.
2. **Tiến độ nghiệp vụ:** bao nhiêu ngày dữ liệu/đơn hàng/khoảng thời gian đã đối soát và xác nhận thành công.
3. **Khả năng xử lý lại:** danh sách bản ghi lỗi, checkpoint cuối, tham số Job và kết quả lần thử lại.

Không nên truy vấn repository quá dày hoặc dùng polling để tạo cảm giác “thời gian thực” khi metadata chủ yếu cập nhật ở ranh giới chunk. Với hệ thống lớn, có thể bổ sung metrics từ Micrometer/observability, listener hoặc sự kiện chuyên dụng; vẫn dùng JobRepository làm nguồn trạng thái thực thi có thể kiểm chứng.

## 7. JobInstance, JobExecution và khởi động lại sau lỗi

Ba khái niệm rất dễ bị hiểu lẫn:

```mermaid
flowchart TD
    D[Job definition: importSalesJob] --> I[JobInstance: inputFile=A, batchDate=D]
    I --> E1[JobExecution #1: FAILED]
    I --> E2[JobExecution #2: COMPLETED sau restart]
    D --> I2[JobInstance khác: inputFile=B, batchDate=D]
    I2 --> E3[JobExecution #3: COMPLETED]
```

- **Job definition** chỉ là cấu hình quy trình.
- **JobInstance** được xác định theo tên Job và các `JobParameters` mang tính nhận dạng. JobInstance mô tả **cùng một đơn vị công việc logic**.
- **JobExecution** là từng lần thử thực thi JobInstance. Nếu lần đầu thất bại và được restart đúng cách, repository có thể lưu một JobExecution mới cho **cùng JobInstance**.
- Sau khi JobInstance đã COMPLETED, Spring Batch thông thường không cho chạy lại cùng instance như một lần mới; để xử lý bộ dữ liệu mới, dùng tham số nhận dạng mới phù hợp.

Ví dụ gọi `JobLauncher` (đặt trong lớp service có sẵn biến `jobLauncher` và `importSalesJob`, với xử lý checked exception ở tầng gọi):

```java
JobParameters params = new JobParametersBuilder()
        .addString("inputFile", "/data/sales-2026-11-29.csv")
        .addString("batchDate", "2026-11-29")
        .toJobParameters();

JobExecution execution = jobLauncher.run(importSalesJob, params);
System.out.println(execution.getId());
```

Các import chính là `org.springframework.batch.core.JobParameters`, `org.springframework.batch.core.JobExecution`, `org.springframework.batch.core.JobParametersBuilder`, `org.springframework.batch.core.launch.JobLauncher` và `org.springframework.batch.core.Job`.

**Quan trọng:** Muốn restart công việc đã thất bại, phải sử dụng cùng các tham số nhận dạng và chính sách restart hợp lệ. Nếu tự động tăng `run.id` hoặc gắn timestamp mới cho mỗi lần thử, bạn thường tạo **JobInstance mới**, dẫn đến đọc lại dữ liệu từ đầu thay vì khôi phục lần trước.

### `ExecutionContext` không phải cơ chế lưu mọi trạng thái nghiệp vụ

Spring Batch có `ExecutionContext` ở phạm vi Job và Step để lưu những giá trị cần thiết cho thực thi lại, chẳng hạn vị trí reader, trang dữ liệu hoặc checkpoint có thể tuần tự hóa. Các thành phần `ItemStream` tương tác với context qua `open`, `update` và `close`.

Nhưng `ExecutionContext` không phù hợp để lưu hàng triệu bản ghi, object lớn hoặc dữ liệu nhạy cảm chưa được quản lý. Cần giữ state ngắn gọn, ổn định qua các lần chạy; dữ liệu nghiệp vụ lớn nên được lưu tại DB, file hoặc storage chuyên dụng. Nếu reader không hỗ trợ checkpoint, thứ tự dữ liệu thay đổi hoặc dữ liệu nguồn biến động, phải thiết kế khóa tiến độ ở tầng nghiệp vụ.

## 8. Xử lý lỗi theo chính sách: fail, filter, skip và retry

Bốn hành vi này có ý nghĩa khác nhau:

| Cách xử lý | Khi nào chọn? | Ảnh hưởng kết quả |
| --- | --- | --- |
| **Filter** | Bản ghi hợp lệ nhưng không thuộc phạm vi xử lý. | Processor trả `null`, tăng `filterCount`. |
| **Skip** | Bản ghi lỗi có thể bỏ qua theo chính sách đã định. | Tăng skip count; ghi nhận bản ghi lỗi để đối soát. |
| **Retry** | Lỗi tạm thời có khả năng tự hết, chẳng hạn DB/network quá tải trong thời gian ngắn. | Thử lại có giới hạn; có thể làm tăng thời gian xử lý và số lần tương tác với nguồn ngoài. |
| **Fail** | Lỗi nghiêm trọng hoặc vượt giới hạn skip/retry. | Step/Job FAILED; xử lý dữ liệu và restart tùy checkpoint/giao dịch. |

Một phần cấu hình fault tolerance có thể được thêm vào Step (mã minh họa, giả định có lớp ngoại lệ `InvalidRowException` và một hệ thống dùng Spring JDBC):

```java
return new StepBuilder("importSalesStep", repository)
        .<RawSale, NormalizedSale>chunk(100, transactionManager)
        .reader(saleReader)
        .processor(saleProcessor)
        .writer(saleWriter)
        .faultTolerant()
        .retry(org.springframework.dao.TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidRowException.class)
        .skipLimit(10)
        .build();
```

`InvalidRowException` ở đây là kiểu exception do ứng dụng định nghĩa. Đây là **biến thể cấu hình** của Step trong mục 5, không đặt đồng thời hai bean Step cùng tên trong cùng cấu hình. Chính sách thực tế cần chọn rõ loại ngoại lệ, số lần cho phép và trách nhiệm lưu các bản ghi đã bị skip. `skipLimit(10)` đặt trần số item được skip trước khi Step chuyển sang lỗi.

Các nguyên tắc cần bảo đảm:

- Không retry vô hạn cho dữ liệu lỗi cố định, ví dụ mã sản phẩm thiếu hoặc số tiền âm.
- Không dùng skip để che lấp lỗi hệ thống nghiêm trọng; cần giới hạn tỷ lệ lỗi hoặc dừng batch theo yêu cầu nghiệp vụ.
- Retry lời gọi có side effect ở hệ thống ngoài cần **idempotency**, vì một lần trước có thể đã thành công dù caller không nhận được phản hồi.
- Khi một chunk rollback, một số item có thể phải được xử lý lại; processor có side effect hoặc phụ thuộc thời gian cần được thiết kế phù hợp.
- Việc `ItemWriter` báo thành công không thay thế đối soát đầu ra, đặc biệt nếu có nhiều đích hoặc dữ liệu bị ghi ngoài giao dịch Step.

## 9. Thiết kế tiến độ và khả năng vận hành cho batch thực tế

Giả sử hệ thống cần nhập 500.000 dòng mỗi đêm, dữ liệu có những dòng sai, nguồn cung cấp thỉnh thoảng chậm và khách hàng muốn có trang theo dõi tiến độ.

Một thiết kế thực dụng:

1. **Định danh lô rõ ràng:** tham số `batchDate`, mã nguồn dữ liệu và phiên bản đầu vào. Đảm bảo mỗi JobInstance tương ứng đúng một đơn vị dữ liệu có thể kiểm chứng.
2. **Tách Step hợp lý:** xác minh đầu vào → nhập/chuyển đổi → đối soát → đánh dấu hoàn thành. Mỗi Step có kết quả và thông tin lỗi dễ hiểu.
3. **Chọn reader restartable:** dùng reader có checkpoint phù hợp với CSV/JDBC; giữ nguồn dữ liệu nhất quán giữa các lần chạy.
4. **Chọn chunk size sau khi đo:** bắt đầu với mức vừa phải, đo bộ nhớ, thời gian commit, throughput và chi phí rollback.
5. **Ghi đầu ra an toàn:** xác định khóa duy nhất, upsert/idempotency hoặc chính sách chống ghi trùng. Nếu dùng nhiều cơ sở dữ liệu, xác định rõ bảo đảm giao dịch.
6. **Giới hạn lỗi:** phân loại bản ghi sai, lỗi tạm thời và lỗi nghiêm trọng; đặt retry/skip limit, lưu file/bảng lỗi phục vụ đối soát.
7. **Theo dõi tiến độ đúng nghĩa:** lấy metadata từ JobRepository/JobExplorer, bổ sung throughput và timestamp; % chỉ dùng khi mẫu số ổn định.
8. **Vận hành restart có kiểm soát:** khi FAILED/STOPPED, kiểm tra checkpoint, tham số Job, side effect và kết quả đã commit trước khi chạy lại cùng JobInstance.
9. **Đối soát cuối Job:** xác nhận số lượng đọc, lọc, skip, ghi và số bản ghi thực tế tại hệ thống đích; chỉ đánh dấu nghiệp vụ thành công khi đạt các tiêu chí.

### Tiến độ không phải chỉ là một con số %

Một dashboard có thể trình bày:

```text
Job: importSalesJob
Batch: 2026-11-29 / source-A
Status: STARTED
Step: importSalesStep

Input total (snapshot): 500,000 rows
Read successfully:      318,000
Filtered:                 12,000
Skipped on read:             150
Written:                 305,850
Last checkpoint:         10:42:30
Throughput:              1,850 rows/s (rolling)
Business reconciliation: PENDING
```

Đây là bộ số **minh họa**. Khi dùng thực tế, cần định nghĩa nhất quán mẫu số: số dòng dữ liệu, số item được đọc, số item bỏ qua do lỗi, số item bị filter và số item ghi. Không mặc định mọi số đọc/ghi trong một snapshot đều đã tương ứng chính xác với nhau tại từng thời điểm lấy mẫu.

## 10. Giới hạn của Spring Batch và cách kết hợp với các mô hình khác

Spring Batch chuyên xử lý công việc **có điểm bắt đầu, phạm vi hữu hạn và trạng thái kết thúc**. Framework có thể tích hợp message broker hoặc xử lý theo kiểu phân vùng, nhưng không tự biến một Job thành engine streaming vô hạn với watermark, window event-time và state phân tán.

| Nhu cầu | Hướng tiếp cận phù hợp |
| --- | --- |
| Nhập hàng triệu bản ghi cuối ngày, cần restart và báo cáo tiến độ | Spring Batch theo Job/Step/Chunk. |
| Biến đổi `List` hoặc `Stream` nhỏ ngay trong một request | Java Collections / Stream API. |
| Chạy đồng thời một số thao tác I/O độc lập | `ExecutorService` / `CompletableFuture`; quản lý giới hạn và hủy. |
| Xử lý sự kiện đến liên tục theo cửa sổ thời gian và event-time | Xem xét engine streaming phù hợp; Spring Batch có thể dùng cho công đoạn offline hoặc backfill. |
| Chạy một Job trên nhiều nút | Cần thiết kế partitioning/remote chunking, phân chia dữ liệu và hạ tầng phù hợp; Spring Batch không tự tạo bảo đảm phân tán nếu chưa cấu hình. |
| Kích hoạt Job đúng lịch | Scheduler hoặc orchestration bên ngoài kết hợp JobLauncher. |

Khi bật thực thi song song trong Spring Batch, cần kiểm tra **thread safety của reader/writer**, thứ tự đầu ra, tính nhất quán checkpoint và khả năng truy cập đồng thời vào một tập dữ liệu. Không tự chia sẻ một `FlatFileItemReader` có trạng thái giữa nhiều luồng mà chưa có thiết kế đồng bộ hoặc phân vùng nguồn phù hợp. Tăng số luồng cũng không giải quyết được giới hạn kết nối DB, tốc độ API, dung lượng bộ nhớ hay kích thước transaction log.

### Hiểu đúng các bảo đảm dữ liệu

**“Job đã COMPLETED”** biểu thị trạng thái thực thi theo framework. Nó không tự động chứng minh mọi nghiệp vụ liên quan đã hoàn tất đúng trên hệ thống ngoài. Với dữ liệu quan trọng, cần các ràng buộc DB, giao dịch, khóa định danh, log sự kiện và bước đối soát.

**“Có thể restart”** phụ thuộc vào reader/writer và hạ tầng có khả năng khôi phục trạng thái. Khi dữ liệu đầu vào thay đổi hoặc output không idempotent, restart có thể tạo trùng lặp hay bỏ sót nếu không thiết kế trước.

**“Có progress”** nghĩa là có metadata để quan sát trạng thái và các bộ đếm. Phần trăm thời gian còn lại chỉ là dự báo khi có mẫu số và tốc độ tương đối ổn định; trạng thái xử lý không phải là sự bảo đảm về thời gian hoàn tất.

## 11. Tình huống tự kiểm tra

**Tình huống A:** Một Step đọc 1.000 bản ghi, processor trả `null` cho 100 bản ghi không thuộc phạm vi, 900 bản ghi được ghi thành công. `readCount` và `writeCount` khác nhau có phải do mất dữ liệu?

**Trả lời:** Không. Đây có thể là kết quả lọc được chủ đích. Cần đối chiếu `filterCount`, các bộ đếm skip và dữ liệu đầu ra trước khi kết luận.

**Tình huống B:** Job nhập CSV bị lỗi sau khi đã commit nhiều chunk. Người vận hành thêm tham số `run.id` mới và chạy lại để “tiếp tục”. Liệu công việc có restart từ checkpoint cũ?

**Trả lời:** Thông thường không. Tham số nhận dạng mới tạo JobInstance mới; lần chạy có nguy cơ bắt đầu lại từ đầu. Muốn restart, phải dùng cùng JobInstance, metadata repository bền vững và reader/writer hỗ trợ trạng thái khôi phục.

**Tình huống C:** Giao diện hiển thị `readCount / total = 100%` nhưng Job có trạng thái FAILED vì writer không commit được chunk cuối. Có được thông báo “thành công” không?

**Trả lời:** Không. Số item đã đọc không thay thế trạng thái Job hay kết quả đối soát. Cần xử lý lỗi, kiểm tra những bản ghi đã commit và kết thúc Job theo tiêu chí nghiệp vụ.

**Tình huống D:** Một Step gọi API để cập nhật dữ liệu ngoài DB rồi retry khi timeout. Retry có thể cập nhật dữ liệu hai lần không?

**Trả lời:** Có. Timeout không chứng minh yêu cầu đầu tiên thất bại. Cần idempotency key hoặc cơ chế đối soát, cùng chính sách retry có giới hạn.

**Ghi nhớ:** Trong hệ thống DATA_PROCESSING, Spring Batch tạo cấu trúc cho **công việc theo lô có tiến độ và có thể khôi phục**: Job định nghĩa mục tiêu; Step và Chunk chia xử lý thành đơn vị quản lý được; JobRepository lưu lịch sử và checkpoint; JobExplorer hỗ trợ quan sát. Logic biến đổi dữ liệu, quy tắc retry/skip, tính nhất quán nguồn–đích và việc đối soát cuối cùng vẫn là trách nhiệm thiết kế của ứng dụng.

