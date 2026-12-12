# Tích hợp xử lý batch với database, tệp hoặc broker

## 1. Bài toán: một job không chỉ là một phương thức chạy nền

Trong một nền tảng học tập, mỗi đêm hệ thống nhập danh sách ghi danh từ tệp CSV của đối tác, cập nhật PostgreSQL và phát sự kiện để dịch vụ cấp quyền, phân tích và gửi thông báo xử lý tiếp. Một đợt nhập có thể chứa vài bản ghi hoặc hàng triệu dòng. Giữa chừng, một dòng sai định dạng, PostgreSQL bị ngắt, broker tạm unavailable hoặc container ứng dụng bị khởi động lại.

Để kiểm thử đáng tin cậy, không thể chỉ viết:

```java
verify(repository).saveAll(any());
verify(eventPublisher).publish(any());
```

Hai lời gọi trên không chứng minh rằng tệp được parse đúng, database đã commit, message được broker ghi nhận, job có thể restart hay xử lý lần hai không tạo dữ liệu trùng. Cũng không thể chạy job rồi lập tức khẳng định thành công: tác vụ nền có thể đang thực thi trên executor hoặc đang chờ retry.

**Kiểm thử tích hợp xử lý batch** phải đặt ranh giới rõ giữa nguồn dữ liệu, step/chunk processing, transaction PostgreSQL, tệp đầu ra và broker. Mỗi ranh giới có hợp đồng, failure mode và tín hiệu hoàn tất khác nhau.

Bài học thuộc chương **Tác vụ nền và theo lịch** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu của module là thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt job, step, chunk, tasklet, job instance, execution và checkpoint trong Spring Batch.
2. Thiết kế kiểm thử cho ba đường dữ liệu: **tệp → database**, **database → tệp** và **database ↔ broker**.
3. Khởi chạy một job thật bằng JUnit/Spring TestContext, không mock tầng đang cần kiểm chứng.
4. Sử dụng PostgreSQL Testcontainers và migration thật để xác minh commit, unique constraint và trạng thái job.
5. Kiểm soát fixture tệp UTF-8, đường dẫn, CSV quoting, lỗi dòng và dọn dữ liệu.
6. Phân biệt transactional chunk với tác dụng phụ ngoài database không có cùng ACID transaction.
7. Kiểm tra retry, skip, rollback, idempotency, checkpoint và restart sau khi job thất bại.
8. Kiểm tra publish/consume qua Kafka hoặc RabbitMQ thật khi messaging nằm trong scope.
9. Cô lập scheduler, job parameters và background workers khi CI chạy song song.
10. Đưa ra oracle có thể kiểm chứng: dữ liệu committed, file hoàn chỉnh, broker record và JobExecution.

## 2. Mô hình tư duy: điều gì là “hoàn thành”?

Một lệnh chạy job có thể trả về trong nhiều giai đoạn:

```mermaid
flowchart LR
    T["JUnit test"] --> L["JobLauncher"]
    L --> R["JobRepository"]
    L --> J["Job / Steps"]
    J --> READ["Reader"]
    READ --> PROCESS["Processor"]
    PROCESS --> WRITE["Writer"]
    WRITE --> PG[("PostgreSQL")]
    WRITE -. "Không tự atomic" .-> FILE["Tệp ngoài DB"]
    WRITE -. "Không tự atomic" .-> BROKER[("Kafka / RabbitMQ")]
    R --> META[("Batch metadata")]
    T -. "Status + counters" .-> META
    T -. "DB oracle" .-> PG
    T -. "File oracle" .-> FILE
    T -. "Broker oracle" .-> BROKER
```

Sáu câu hỏi khác nhau:

- **Đã được nhận lịch chạy?** Scheduler/API đã gửi yêu cầu.
- **Job thực sự bắt đầu?** Có `JobExecution` ở trạng thái STARTING/STARTED.
- **Step xử lý bao nhiêu bản ghi?** `StepExecution` có read/write/filter/skip/rollback counts.
- **PostgreSQL đã commit?** Một kết nối/transaction độc lập đọc được dữ liệu bền vững.
- **Tệp đã sẵn sàng cho hệ khác?** Final artifact tồn tại, checksum/manifest hợp lệ, không phải file viết dở.
- **Broker đã nhận và consumer đã xử lý?** Đó có thể là hai mốc khác nhau; producer acknowledgment không có nghĩa consumer DB đã commit.

Khi test nói “job COMPLETED”, phải nêu **COMPLETED của Spring Batch có bao trùm những side effect nào?** Nếu gửi Kafka async hoặc publish file sau khi job kết thúc, `BatchStatus.COMPLETED` chưa tự chứng minh những tác vụ ấy đã hoàn tất.

## 3. Chọn đúng ranh giới kiểm thử

| Loại test | Thành phần thật | Thành phần được thay | Kết luận hợp lệ |
| --- | --- | --- | --- |
| Unit của processor | Mapping/validation nghiệp vụ | Reader/writer giả | Quy tắc chuyển đổi từng record |
| Reader integration | `FlatFileItemReader`, resource thực | Service/DB có thể bỏ qua | Encoding, delimiter, quoting, header và lỗi dòng |
| Writer integration | Writer thực → PostgreSQL | Reader giả | SQL mapping, constraint và batch update |
| Spring Batch job integration | `JobLauncher`, `JobRepository`, step, JDBC, file | Broker nếu không thuộc scope | Commit, counters, metadata, restart |
| Broker integration | Producer/consumer thật → Kafka/RabbitMQ Testcontainer | DB nếu không thuộc scope | Serialization, topic/queue, ack, routing |
| Job + outbox + broker | Job, PostgreSQL, outbox publisher, broker | External consumer khác nếu không thuộc scope | Event tương ứng committed DB và được publish |
| API → background batch | Controller, service, launcher, DB và worker | Phụ thuộc ngoài không cần thiết | Request accepted, execution theo dõi được, side effects cuối |

**Không thêm PostgreSQL/Kafka vào mọi test chỉ để “trông giống integration”.** Phạm vi quyết định từ invariant và failure mode, không từ số container. Ngược lại, không mock `JdbcBatchItemWriter` rồi tuyên bố transaction SQL đã được kiểm tra.

## 4. Spring Batch: job, step, chunk, repository và restart

Spring Batch là framework cho quy trình xử lý dữ liệu có trạng thái. Với Spring Batch 5.x (thường dùng cùng Spring Boot 3.x), các khái niệm chính:

| Khái niệm | Vai trò | Cần kiểm tra |
| --- | --- | --- |
| `Job` | Một workflow batch gồm một hay nhiều steps | Status tổng, transition, parameter identity |
| `Step` | Đơn vị công việc chunk hoặc tasklet | Read/write/skip/rollback counts, trạng thái |
| `ItemReader` | Đọc mỗi item từ file/DB/queue | EOF, parsing, cursor/checkpoint |
| `ItemProcessor` | Validate/chuyển đổi; có thể filter bằng return null | Mapping, business filtering, deterministic |
| `ItemWriter` | Ghi một chunk items | SQL mapping, constraint, duplicate handling |
| `JobRepository` | Lưu metadata JobInstance/JobExecution/StepExecution | Restart, status, execution context |
| `JobParameters` | Định danh input/tham số của lần chạy | Identity, restart vs new run |
| `ExecutionContext` | State lưu để restart/checkpoint | Vị trí reader, keys bền vững |
| `JobExplorer` | Truy vấn metadata | Lịch sử/diagnostics, không tự chạy job |
| `JobLauncher` | Khởi động job | Execution synchronous/async behavior |
| `Skip/Retry policy` | Cho phép đi qua record lỗi theo giới hạn | Không nuốt dữ liệu sai một cách im lặng |

### Chu trình chunk đơn giản

```mermaid
sequenceDiagram
    participant Test as JUnit / JobLauncher
    participant Job as Spring Batch Step
    participant Reader as File Reader
    participant DB as PostgreSQL
    participant Repo as JobRepository
    Test->>Job: run(jobParameters)
    loop mỗi chunk, ví dụ 100 items
        Job->>Reader: read() nhiều lần
        Reader-->>Job: ImportRow / EOF
        Job->>Job: process, filter, validate
        Job->>DB: BEGIN; batch write
        Job->>Repo: Update execution state/checkpoint
        DB-->>Job: COMMIT hoặc ROLLBACK
    end
    Job-->>Test: JobExecution status
```

Sơ đồ mang tính khái niệm: thứ tự chi tiết metadata update, transaction manager, connection và checkpoint tùy step/repository configuration. Điều phải kiểm chứng là **chunk boundary** và nguồn state restart, không suy luận từ sơ đồ rằng file/broker bên ngoài cũng được rollback.

### JobInstance khác JobExecution

**JobInstance** được xác định bởi tên job và các *identifying job parameters*. Cùng JobInstance có thể có nhiều **JobExecution** khi restart một execution FAILED/STOPPED. Khi instance đã COMPLETED, thử chạy lại cùng identifying parameters thường sinh `JobInstanceAlreadyCompleteException`.

Vì vậy có hai kiểu test khác nhau:

- **Chạy mới:** dùng một `importId` mới làm identifying parameter.
- **Restart đúng run cũ:** giữ nguyên identifying parameters và chạy lại sau FAILED/STOPPED, nếu job được cấu hình restartable.

Không tự thêm timestamp ngẫu nhiên trong test **restart**, vì làm vậy tạo JobInstance mới và không kiểm tra checkpoint/restart thực sự.

## 5. Case study xuyên suốt: CSV ghi danh → PostgreSQL → broker

Ví dụ có file import từ hệ thống đối tác:

```csv
externalId,userId,courseId,registeredAt
enr-001,11111111-1111-4111-8111-111111111111,22222222-2222-4222-8222-222222222222,2027-03-01T08:00:00Z
enr-002,33333333-3333-4333-8333-333333333333,44444444-4444-4444-8444-444444444444,2027-03-01T08:01:00Z
```

Hợp đồng **giả định cho bài học**:

1. Mỗi file được tải vào thư mục staging có mã `importId`, checksum và tên nguồn.
2. Bản ghi được nhận diện bằng `(source_system, external_id)`, không dựa vào số dòng hoặc timestamp hiện tại.
3. Reader đọc CSV UTF-8 theo định dạng đã thỏa thuận; processor kiểm tra UUID, thời điểm và nghiệp vụ.
4. Một chunk ghi các enrollment vào PostgreSQL qua JDBC/JPA phù hợp.
5. Với enrollment mới hoặc thay đổi thực sự, transaction ghi thêm **outbox event** cùng lúc.
6. Sau commit, publisher đọc outbox rồi phát lên Kafka topic hoặc RabbitMQ exchange.
7. Có report kết quả theo importId gồm read/write/filter/skip/reject counts và lỗi từng dòng theo policy.
8. Nếu job bị ngắt rồi restart, dữ liệu đã commit không bị nhân đôi; dữ liệu chưa commit được xử lý lại an toàn.

Đây không phải schema/API có thật của nền tảng; tất cả bảng, DTO và field trong ví dụ là giả định để mô tả cách xây test. Với hệ thống khác, cần thay hợp đồng theo domain thực.

### Bản đồ đường đi

```mermaid
flowchart LR
    File["CSV trong staging"] --> Reader["FlatFileItemReader"]
    Reader --> Processor["Validation / normalization"]
    Processor --> Writer["JdbcBatchItemWriter"]
    Writer --> PG[("PostgreSQL enrollments")]
    Writer --> Outbox[("PostgreSQL outbox")]
    Outbox --> Publisher["Outbox publisher"]
    Publisher --> Broker[("Kafka topic / RabbitMQ exchange")]
    Broker --> Consumer["Consumer / projection"]
    JobRepo[("Batch metadata")] -. "Job/Step ExecutionContext" .-> Reader
    JobRepo -. "Status" .-> Writer
```

Oracle test ở những điểm **không phụ thuộc nhau**: CSV fixture đã biết, PostgreSQL rows từ query, Batch metadata, broker record với eventId/importId, rồi consumer side effects khi nằm trong scope.

## 6. Data contract và schema database

Một thiết kế PostgreSQL minh họa:

```sql
-- Các bảng ứng dụng được tạo bằng Flyway/Liquibase migration.
CREATE TABLE import_runs (
    import_id UUID PRIMARY KEY,
    source_system TEXT NOT NULL,
    file_sha256 CHAR(64) NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    source_system TEXT NOT NULL,
    external_id TEXT NOT NULL,
    user_id UUID NOT NULL,
    course_id UUID NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL,
    UNIQUE (source_system, external_id)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
```

**Hai loại bảng khác nhau:** các bảng `import_runs`/`enrollments`/`outbox_events` thuộc ứng dụng; `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION` và các bảng metadata khác thuộc Spring Batch JobRepository. Spring Batch cần schema metadata tương thích với database/platform và phiên bản framework. Không tự tạo “vài bảng metadata tương tự” rồi hy vọng restart hoạt động.

### Một constraint chống duplicate

`UNIQUE (source_system, external_id)` đặt bất biến tại database. Processor không nên chỉ làm kiểm tra `SELECT exists` trước khi `INSERT` rồi cho rằng hoàn toàn chống được race: hai job đồng thời có thể cùng thấy chưa tồn tại. Dùng unique constraint và chính sách `ON CONFLICT`/upsert có chủ đích.

### Outbox atomicity

Để bảo đảm enrollment và outbox có cùng commit/rollback, hai write cần dùng **cùng database transaction**. Nếu enrollment writer ghi trong chunk transaction nhưng một listener khác gọi publisher trực tiếp trước commit, không có atomicity. Test phải kiểm tra cả hai bảng sau commit và sau rollback có kiểm soát.

## 7. Reader: tệp thật là một dependency cần kiểm tra

Một flat file reader đúng hợp đồng phải xử lý:

- UTF-8 và quy tắc BOM, newline CRLF/LF, header có/không.
- Separator, dấu quote, dấu phẩy trong giá trị được quote.
- Các field bắt buộc, trường dư/thiếu, khoảng trắng, giá trị null.
- Dòng trùng, ID sai, timestamp không đúng ISO-8601.
- File không tồn tại, không đọc được, bị thay đổi giữa chừng.
- Input path không được trỏ ra ngoài staging root.
- Checkpoint theo line/cursor và tính xác định khi restart.

### DTO dùng record, không dùng JPA entity làm file DTO

```java
import java.util.UUID;
import java.time.Instant;

public record ImportRow(
    String externalId,
    String userId,
    String courseId,
    String registeredAt
) {}

public record NormalizedEnrollment(
    UUID enrollmentId,
    String sourceSystem,
    String externalId,
    UUID userId,
    UUID courseId,
    Instant registeredAt
) {}
```

### FlatFileItemReader sử dụng job parameter

```java
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;

@Bean
@StepScope
FlatFileItemReader<ImportRow> enrollmentCsvReader(
        @Value("#{jobParameters['inputFile']}") String inputFile) {

    return new FlatFileItemReaderBuilder<ImportRow>()
        .name("enrollmentCsvReader")
        .resource(new FileSystemResource(inputFile))
        .encoding("UTF-8")
        .linesToSkip(1)
        .strict(true)
        .delimited()
        .names("externalId", "userId", "courseId", "registeredAt")
        .fieldSetMapper(fields -> new ImportRow(
            fields.readString("externalId"),
            fields.readString("userId"),
            fields.readString("courseId"),
            fields.readString("registeredAt")
        ))
        .build();
}
```

Đoạn này giả định Spring Batch 5.x, các imports đầy đủ và resource path được validate trước khi job chạy. `@StepScope` quan trọng để job parameter được resolve **khi step chạy**, không phải lúc Spring context đang tạo singleton reader.

**Không đồng nhất parsing với business validation.** Reader có thể đọc một trường ngày dạng chuỗi; processor quyết định format nào được chấp nhận. `DelimitedLineTokenizer` hỗ trợ cách xử lý delimiter/quote ở mức CSV đơn giản nhưng không phải parser đa chuẩn tự động hiểu mọi dialect, escape rule và header được bên thứ ba dùng. Nếu input có nhiều dialect hoặc quoted multiline phức tạp, chọn parser phù hợp và test fixture thực.

### An toàn đường dẫn

Nếu `inputFile` lấy từ API, không dùng trực tiếp path do client gửi mà không kiểm soát. Service nên resolve file dưới staging root, canonicalize/normalize và xác minh đường dẫn thuộc vùng cho phép; cân nhắc symlink, quyền truy cập và race khi đổi file. Integration test cần thử file ngoài staging và path traversal để bảo đảm job không mở file nhạy cảm.

## 8. Processor: deterministic và phân biệt reject, filter, skip

Một processor mẫu:

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.batch.item.ItemProcessor;

class EnrollmentNormalizer
        implements ItemProcessor<ImportRow, NormalizedEnrollment> {

    private final String sourceSystem;

    EnrollmentNormalizer(String sourceSystem) {
        this.sourceSystem = sourceSystem;
    }

    @Override
    public NormalizedEnrollment process(ImportRow raw) {
        if (raw.externalId() == null || raw.externalId().isBlank()) {
            throw new InvalidImportRowException("externalId is blank");
        }

        return new NormalizedEnrollment(
            enrollmentIdFor(sourceSystem, raw.externalId()),
            sourceSystem,
            raw.externalId().trim(),
            UUID.fromString(raw.userId().trim()),
            UUID.fromString(raw.courseId().trim()),
            Instant.parse(raw.registeredAt().trim())
        );
    }
}
```

`InvalidImportRowException` và `enrollmentIdFor` là các thành phần cần định nghĩa. Nếu dùng UUID được sinh mới mỗi lần xử lý lại, checkpoint/restart có thể tạo ID khác; một cách là deterministic ID từ khóa business đã chuẩn hóa hoặc lookup/upsert theo unique key. **Tuy nhiên**, không tự động coi mọi dòng có cùng externalId là bản ghi mới: quy tắc duplicate, update và version phải thuộc contract.

Spring Batch phân biệt:

- Processor **trả null** → item bị *filter* có chủ đích; tăng filter count, không ghi.
- Reader/processor/writer ném exception **được cấu hình skippable** → item bị skip theo limit/policy.
- Exception không được skip/retry thành công → step/job có thể FAILED và chunk hiện tại rollback.

Không dùng `catch (Exception) { return null; }` cho mọi lỗi. Nó biến lỗi database, parser và bug code thành những item “bị lọc hợp lệ”, khiến job báo thành công giả.

## 9. Writer: commit dữ liệu và oracle độc lập

### 9.1. JdbcBatchItemWriter

Với Spring Batch 5, writer thường nhận một `Chunk<? extends T>`; `JdbcBatchItemWriter` giúp mapping dữ liệu vào câu SQL tham số:

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder
    .JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
JdbcBatchItemWriter<NormalizedEnrollment> enrollmentWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedEnrollment>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO enrollments (
                enrollment_id, source_system, external_id,
                user_id, course_id, registered_at
            ) VALUES (
                :enrollmentId, :sourceSystem, :externalId,
                :userId, :courseId, :registeredAt
            )
            ON CONFLICT (source_system, external_id)
            DO NOTHING
            """)
        .beanMapped()
        .assertUpdates(false)
        .build();
}
```

`assertUpdates(false)` có ý nghĩa nếu `ON CONFLICT DO NOTHING` trả update count bằng 0; nhưng **đừng lạm dụng** cài đặt này khi nghiệp vụ yêu cầu mỗi input row tạo bản ghi mới. Nếu vô tình bỏ sót record, writer vẫn không ném lỗi. Hãy kiểm tra riêng số unique rows và các duplicate IDs mà test chủ động tạo.

### 9.2. Không suy từ write count ra số row mới

`StepExecution.getWriteCount()` đếm items được đưa vào writer theo framework semantics, **không nhất thiết bằng** số INSERT thực sự tạo mới nếu SQL dùng `DO NOTHING` hoặc merge. Test cần oracle ở database:

```sql
SELECT source_system, external_id, user_id, course_id
FROM enrollments
WHERE source_system = 'partner-A'
ORDER BY external_id;
```

Nếu cần biết số row thực sự chèn mới, dùng SQL returning/audit hoặc một service/process riêng ghi thống kê đúng nghiệp vụ. Không đoán bằng counters của Spring Batch khi conflict behavior thay đổi row effects.

### 9.3. Outbox cùng transaction

Nếu nghiệp vụ yêu cầu phát `EnrollmentCreated` **chỉ với row mới**, writer dùng `DO NOTHING` chưa cho biết row nào thực sự được insert. Có thể dùng SQL `INSERT ... ON CONFLICT ... RETURNING` hoặc thiết kế thủ tục/staging/merge ghi outbox **trong cùng transaction** cho các thay đổi đã được chấp nhận. Tránh tạo event cho mọi input item rồi để consumer tự chịu duplicate không cần thiết.

Một integration test nên query **enrollments** và **outbox_events** theo importId/eventId để kiểm chứng 1-to-1 giữa thay đổi thực và sự kiện, sau mỗi chunk commit.

## 10. Cấu hình Step và Job trong Spring Batch 5

### 10.1. Chunk transaction

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class EnrollmentImportJobConfiguration {

    @Bean
    Step importEnrollmentsStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<ImportRow> enrollmentCsvReader,
            ItemProcessor<ImportRow, NormalizedEnrollment> processor,
            JdbcBatchItemWriter<NormalizedEnrollment> enrollmentWriter) {

        return new StepBuilder("importEnrollmentsStep", jobRepository)
            .<ImportRow, NormalizedEnrollment>chunk(
                100, transactionManager)
            .reader(enrollmentCsvReader)
            .processor(processor)
            .writer(enrollmentWriter)
            .build();
    }

    @Bean
    Job enrollmentImportJob(
            JobRepository jobRepository,
            Step importEnrollmentsStep) {
        return new JobBuilder("enrollmentImportJob", jobRepository)
            .start(importEnrollmentsStep)
            .build();
    }
}
```

Đây là cấu hình **skeleton** cho Spring Batch 5.x: phải cung cấp `processor` bean, reader/writer của các mục trước và JobRepository/transaction manager từ Spring context. Boot có thể tự cấu hình Batch infrastructure khi dependency/properties phù hợp. Trong Spring Boot 3.x, thêm `@EnableBatchProcessing` không có chủ đích có thể thay đổi đường auto-configuration; không gắn annotation này theo thói quen nếu đang dùng Boot-managed Batch infrastructure.

Kích thước chunk 100 là một tham số minh họa, không phải mặc định tối ưu. Với một file 250 bản ghi: dự kiến có hai chunk 100 và một chunk 50; nhưng read count, commit count và retry có thể thay đổi khi có filter/skip/fault. Nên test chức năng với chunk nhỏ, dễ quan sát; performance test dùng dữ liệu lớn.

### 10.2. Nếu job cần fault tolerance

```java
new StepBuilder("importEnrollmentsStep", jobRepository)
    .<ImportRow, NormalizedEnrollment>chunk(
        100, transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .faultTolerant()
    .skip(InvalidImportRowException.class)
    .skipLimit(5)
    .build();
```

Đây là một lựa chọn policy, không phải thứ nên bật vô điều kiện. Nếu file có sáu dòng không hợp lệ, step có thể thất bại khi vượt skip limit; nếu có một dòng lỗi hệ thống `DataAccessException` nhưng không được cấu hình skippable, step nên fail thay vì mất dữ liệu.

**Điểm quan trọng với parser:** exception có thể xuất hiện trong `reader` như `FlatFileParseException`, hoặc trong `processor` như `InvalidImportRowException`. Skip policy phải phân biệt hai trường hợp và lưu thông tin dòng lỗi nếu nghiệp vụ cần. Đừng cấu hình `skip(Exception.class)` không giới hạn cho một batch tài chính/ghi danh quan trọng.

### 10.3. Test step-level khác job-level

Test chạy riêng `importEnrollmentsStep` có thể chứng minh reader/processor/writer, nhưng không chạy job-level listeners, transitions, các step tiếp sau hoặc post-processing file/broker. Khi invariant liên quan đến **workflow hoàn chỉnh**, hãy khởi chạy `Job` thật và đọc `JobExecution` cuối.

## 11. JobParameters: định danh một lần nhập và khả năng chạy lại

`JobParameters` không đơn thuần là arguments. Các parameter được đánh dấu *identifying* quyết định danh tính JobInstance.

### Một lần nhập mới

```java
UUID importId = UUID.randomUUID();

JobParameters parameters = new JobParametersBuilder()
    .addString("importId", importId.toString())
    .addString("inputFile", csvPath.toAbsolutePath().toString())
    .addString("sourceSystem", "partner-A")
    .toJobParameters();

JobExecution execution =
    jobLauncher.run(enrollmentImportJob, parameters);
```

Ví dụ giả định đã inject `JobLauncher jobLauncher` và `Job enrollmentImportJob`. Các parameter được thêm bằng overload trên thường là identifying theo mặc định. Cùng bộ identifying parameters = cùng JobInstance; nếu job completed, khởi chạy lại cùng bộ parameter không tạo một lần nhập mới.

### Retry và restart khác nhau

| Hoạt động | Identifying parameters | Mục đích | Cách test |
| --- | --- | --- | --- |
| Retry **một lỗi tạm trong chunk** | Không thay đổi | Thử lại thao tác theo policy trong execution | Đếm attempts, rollback/commit |
| Restart **JobExecution FAILED** | Giữ nguyên | Tiếp tục JobInstance theo checkpoint | Kiểm tra chỉ xử lý phần còn lại |
| Rerun nghiệp vụ mới | `importId` khác | Xử lý file đợt khác | Kiểm tra idempotent theo business key |
| Reprocess cùng file để reconciliation | Tùy thiết kế, thường run mới có source checksum | Kiểm tra dữ liệu bền vững đã có | Không phát side effect kép |

Nếu mỗi lần thử job đều thêm `timestamp=now()` identifying, bạn vô tình tạo một JobInstance mới và làm cho **test restart luôn pass sai mục tiêu**. Nếu thay path file nhưng giữ lại JobInstance cũ, checkpoint có thể trỏ vào nội dung khác. Vì vậy input phải **immutable hoặc có checksum/manifest được xác minh khi restart**.

### Trạng thái cuối

```java
assertThat(execution.getStatus())
    .isEqualTo(BatchStatus.COMPLETED);
assertThat(execution.getExitStatus().getExitCode())
    .isEqualTo(ExitStatus.COMPLETED.getExitCode());
```

`BatchStatus` và `ExitStatus` khác nhau: một flow có thể dùng custom exit status hoặc chạy nhánh transition; hãy kiểm tra điều nào thuộc contract. Với JobLauncher bất đồng bộ, `run` có thể trả execution đang STARTING/STARTED: phải chờ trạng thái cuối qua JobExplorer/JobRepository với deadline, không assert COMPLETED ngay.

## 12. Chunk transaction: dữ liệu nào rollback được?

Một chunk thường gồm đọc, process, write, update checkpoint và commit. Với JDBC writer cùng transaction manager:

```text
Chunk #1: rows 1,2 → INSERT PostgreSQL → COMMIT
Chunk #2: rows 3,4 → INSERT PostgreSQL → lỗi → ROLLBACK
JobExecution: FAILED

Nếu restart đúng JobInstance:
  Checkpoint sau chunk #1
  Đọc lại rows 3,4
  Chạy writer → COMMIT
```

Chi tiết state checkpoint phụ thuộc reader `ItemStream`, transaction manager, lưu metadata và policy skip/retry. **Đừng giả định một exception bất kỳ luôn rollback mọi item của toàn bộ file**: các chunk đã commit trước đó thường vẫn còn.

### Ba loại tác dụng phụ

| Tác dụng phụ | Có thể tham gia transaction PostgreSQL? | Sau rollback |
| --- | --- | --- |
| `INSERT` enrollment qua cùng datasource/transaction manager | Có | Chunk chưa commit bị rollback |
| `INSERT` outbox trong cùng transaction | Có | Outbox tương ứng rollback |
| Ghi bytes ra file thường | Không có chung ACID với DB | Bytes đã ghi có thể còn |
| Gửi Kafka record | Không tự chung ACID với PostgreSQL | Broker có thể đã nhận dù DB rollback |
| Gửi RabbitMQ message | Không tự chung ACID với PostgreSQL | Queue có thể đã nhận dù DB rollback |
| Gọi HTTP partner | Không | Remote side effect có thể đã xảy ra |

Vì vậy, không gửi Kafka/HTTP một cách vô điều kiện ngay trong writer rồi khẳng định retry an toàn do writer chạy trong `@Transactional`.

### Kịch bản lỗi cần test

1. **Lỗi row trước insert:** không thêm DB row của dòng lỗi; step skip/fail đúng policy.
2. **Lỗi constraint ở giữa chunk:** toàn chunk rollback nếu dùng cùng JDBC transaction và không có logic partial commit khác.
3. **Process chết sau commit:** checkpoint/JobRepository cho phép restart; idempotency vẫn chống replay không mong muốn.
4. **Publisher chết sau broker ack nhưng trước đánh dấu outbox published:** record có thể publish lại, consumer phải idempotent.

## 13. Restart và checkpoint của FlatFileItemReader

Spring Batch `FlatFileItemReader` triển khai `ItemStream` và có khả năng lưu vị trí đọc trong ExecutionContext khi state saving được bật và stream được quản lý bởi Step. Khi restart, nó có thể tìm vị trí checkpoint để tiếp tục, thay vì đọc toàn file từ đầu.

### Những điều kiện tiên quyết

- Reader được đăng ký đúng trong Step lifecycle, có tên duy nhất trong phạm vi step metadata.
- `JobRepository` metadata bền vững và không bị xóa giữa FAILED execution và restart.
- Input file không bị thay đổi, xóa, reorder hay truncate trước restart.
- Identifying JobParameters giống nhau.
- Transaction/checkpoint configuration phù hợp, không tự giả định file đã rollback.
- Writer/side effects có cơ chế idempotent khi một item bị xử lý lại.

### Một bài test restart có sức phát hiện

```text
Given:
  File có 5 rows; chunk size = 2.
  Test-controlled processor/writer sẽ fail ở row 3,
  lỗi không skippable và chỉ xảy ra trong execution đầu.

First run:
  Chunk rows 1,2 COMMIT.
  Row 3 làm job FAILED.

Assert:
  DB có chính xác rows 1,2.
  Batch metadata FAILED, checkpoint đã được lưu.
  Không có row 3/4/5 hoặc outbox của chunk chưa commit.

Restart with SAME identifying parameters:
  Processor không còn lỗi.

Assert:
  Job cuối COMPLETED.
  DB có đúng 5 business keys duy nhất.
  Không có outbox duplicate/event trùng cho rows 1,2.
```

**Chú ý**: gây lỗi theo số lần `process()` một cách quá đơn giản có thể thất thường do Spring Batch rollback/retry gọi lại processor. Nên chèn fault theo **business row ID** và **lần execution** có kiểm soát; nếu restart khác context, inject flag/fake fault service riêng cho test. Muốn chứng minh checkpoint thật, cần kiểm tra read/processed IDs từng execution, không chỉ tổng số rows vì unique constraint có thể che việc job đọc lại toàn file.

### Bẫy skip và restart

Nếu bài test skip row 3, job có thể COMPLETED với `skipCount=1` và không còn lý do restart. Một bài test restart phải cố ý làm job FAILED/STOPPED, không “skip hết lỗi rồi chạy lại” mà gọi đó là restart.

## 14. Tích hợp tệp đầu ra: database → CSV/report

Nhiều job không chỉ nhập dữ liệu; chúng còn xuất báo cáo đăng ký, file settlement hoặc danh sách quyền truy cập để đối tác tải về.

### Ranh giới không transactionally atomic

```mermaid
sequenceDiagram
    participant Job as Batch export step
    participant DB as PostgreSQL
    participant File as Filesystem/object store
    Job->>DB: SELECT committed data
    DB-->>Job: Rows
    Job->>File: Write report.csv.tmp
    Job->>DB: Update export metadata
    DB-->>Job: COMMIT
    Job->>File: Rename tmp → report.csv
    Note over Job,File: Crash giữa commit và rename làm trạng thái lệch
```

Một `FlatFileItemWriter` có thể tham gia buffering của transaction theo cách Spring Batch hỗ trợ, nhưng **filesystem không có chung atomic transaction với PostgreSQL**. Nếu chương trình chết giữa các bước, file tạm hoặc bytes đã ghi có thể tồn tại dù chunk DB rollback. Với object storage (S3, GCS...), rename thường không phải thao tác atomic filesystem đơn giản; có thể cần upload vào key staging, verify ETag/checksum, copy/commit manifest và cleanup.

### Mẫu publish file theo hai giai đoạn

1. Ghi file vào **temporary path riêng theo exportId** trong cùng filesystem khi muốn rename atomic.
2. Flush/đóng writer; xác minh số dòng, checksum và schema report.
3. Chỉ sau khi nội dung hoàn chỉnh, move/rename sang tên công bố; áp dụng overwrite policy rõ.
4. Ghi manifest hoặc metadata trạng thái `PUBLISHED` theo thứ tự/recovery protocol đã thiết kế.
5. Khi restart, phát hiện file tạm/manifest và resume hoặc dọn theo chính sách.

Ví dụ thao tác filesystem:

```java
Path temporary = outputDir.resolve(exportId + ".csv.tmp");
Path finalFile = outputDir.resolve(exportId + ".csv");

// Writer ghi và đóng file temporary trước đoạn này.
try {
    Files.move(
        temporary, finalFile,
        StandardCopyOption.ATOMIC_MOVE
    );
} catch (AtomicMoveNotSupportedException unsupported) {
    // Chỉ fallback nếu hợp đồng công bố chấp nhận:
    // rename/copy không atomic có thể lộ file chưa hoàn chỉnh.
    throw new ExportPublicationException(
        "Atomic file publish is not supported", unsupported);
}
```

Các class `exportId`, `outputDir`, `ExportPublicationException` là phần giả định của application. `ATOMIC_MOVE` chỉ bảo đảm khả năng rename atomic khi filesystem/provider hỗ trợ và các điều kiện được thỏa; nó không tự bảo đảm durable bytes sau power loss hoặc atomic giữa file + DB. Nếu cần durability cao, cần flush/fsync và recovery protocol phù hợp nền tảng.

### Test tệp đầu ra

```text
Given: PostgreSQL có 3 records đã commit.
When: Export job chạy.
Then:
  JobExecution COMPLETED theo contract.
  Final file tồn tại ở path được cho phép.
  File UTF-8, header và thứ tự ổn định.
  Có đúng 3 business rows, không thiếu/nhân đôi.
  SHA-256, manifest và DB export status khớp.
  Không có file .tmp chưa được cleanup sau success.
```

Với lỗi giữa write và publish, test cần assert **không có final artifact bị lộ**, file tạm có thể được recovery dọn hoặc tiếp tục. Không khẳng định tệp xuất và database có chung rollback.

## 15. CSV ingestion: dữ liệu xấu và xử lý file an toàn

### Ma trận input

| Input | Policy có thể lựa chọn | Test oracle |
| --- | --- | --- |
| File hợp lệ 0 rows | COMPLETED 0 records hoặc REJECTED_EMPTY | Status và count rõ |
| Chỉ header | Không ghi enrollment | DB count = 0 |
| File không tồn tại | FAILED trước khi side effects | Không tạo DB/outbox rows |
| Wrong encoding/BOM | Reject hoặc normalize theo contract | Không tạo chuỗi Unicode hỏng |
| Thiếu field/UUID sai | Skip có giới hạn hoặc fail-fast | Row number và error category |
| Quoted comma | Reader parse một field hợp lệ | Giá trị không bị tách sai |
| CSV field chứa newline trong quote | Dùng parser hỗ trợ dialect | Không tăng logical row count sai |
| Một dòng có email/PII | Mask trong test logs | Không lộ dữ liệu thật |
| File thay đổi khi restart | Hash mismatch → từ chối hoặc reprocess policy | Không resume trên dữ liệu khác |
| File quá lớn | Bounded memory và throughput policy | Không đọc toàn bộ vào RAM |
| File symlink/path traversal | Validation chặn truy cập ngoài staging | Không mở file nhạy cảm |
| Duplicate external ID | Upsert/do-nothing hoặc conflict policy | Không sinh side effect kép |

### Không dùng fixture quá sạch

Nếu test chỉ có hai dòng ASCII đẹp, nó chưa kiểm tra quote, Unicode, ký tự `,`, CRLF, header hoặc malformed input. Nên có một bộ fixture nhỏ nhưng **phân biệt được các lỗi**: ít nhất một dòng hợp lệ, một duplicate business key, một malformed UUID và một quoted field theo đúng dialect.

Đối với import nhạy cảm, hãy lưu checksum và source metadata ngay khi nhận file. Không thử tìm “file mới nhất trong thư mục chung” khi nhiều test chạy song song.

## 16. Tích hợp broker: vì sao không gửi message trực tiếp từ writer?

Một thiết kế ngây thơ:

```java
void write(Chunk<? extends NormalizedEnrollment> chunk) {
    jdbcBatchInsert(chunk);
    for (NormalizedEnrollment item : chunk) {
        kafkaTemplate.send("enrollment-events", item.enrollmentId(), item);
    }
}
```

**Rủi ro:**

- Kafka ghi nhận event nhưng PostgreSQL chunk rollback → consumer thấy enrollment chưa tồn tại.
- PostgreSQL commit nhưng send Kafka thất bại → mất event.
- Kafka send là async; `send(...)` chưa chứng minh broker ack hoặc consumer đã xử lý.
- Restart chunk có thể publish lại events.
- Writer chịu network latency, retry và broker outage khi DB transaction còn mở.

Một lựa chọn thường phù hợp hơn là **transactional outbox**: chunk ghi enrollment + outbox trong cùng DB transaction, publisher riêng gửi broker sau commit. Test broker integration vẫn cần thật khi muốn kiểm chứng routing/serialization/ack.

### Ba ranh giới cần kiểm tra

| Ranh giới | Giữ thật | Oracle |
| --- | --- | --- |
| Batch writer → PostgreSQL/outbox | Chunk transaction, DB thật | Enrollment/outbox commit cùng nhau |
| Outbox publisher → broker | Publisher, serializer, broker container | Record đúng topic/exchange, key, headers, event ID |
| Broker → consumer → DB | Broker, listener, service, DB | Consumer commit side effect, duplicate handled |

### Không mặc định exactly-once xuyên hệ thống

Kafka transactions/exactly-once processing có điều kiện và phạm vi cụ thể. Nó không tự tạo một transaction chung với PostgreSQL hay filesystem. RabbitMQ publisher confirms/acks cũng không tự biến DB + broker thành một tài nguyên ACID duy nhất. Với batch, hãy thiết kế **at-least-once delivery + idempotent processing** hoặc cơ chế bù trừ/reconciliation tùy hợp đồng.

## 17. Kafka: từ outbox sang topic thật bằng Testcontainers

Một bài test kiểm tra publisher riêng có thể dùng Kafka Testcontainers.

### 17.1. Broker và cấu hình động

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class OutboxPublisherKafkaIT {
    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
```

Ví dụ giả định dùng module Kafka Testcontainers và package API mới tương thích với image đã pin; những dự án ở thế hệ Testcontainers khác có package/container riêng. **Không dùng version image trong bài như lời khuyên “bản mới nhất”.** Chọn tổ hợp đã được repository kiểm thử.

### 17.2. Tạo topic và consumer probe trước publish

Một topology test nên dùng `KafkaAdmin/NewTopic` hoặc `AdminClient` tạo topic với partition count mong muốn, đợi metadata visible, sau đó khởi động consumer group riêng và đợi assignment. Chỉ sau đó gọi outbox publisher cho event test.

```text
Given:
  Kafka topic it-enrollment-{runId} đã tồn tại.
  Consumer group it-probe-{runId} đã được assign.
  PostgreSQL có outbox event E, published_at=NULL.

When:
  OutboxPublisher.publishPending() chạy.

Then:
  Kafka consumer nhận record có eventId=E.
  Key=enrollmentId, type/schema headers đúng contract.
  PostgreSQL published_at được cập nhật theo policy.
  Không có event của importId khác bị nhận nhầm.
```

**Publisher ack ≠ consumer completed.** `KafkaTemplate.send(...).get(...)` chỉ đợi kết quả producer send, không bảo đảm consumer service đã commit. Nếu cần kiểm thử consumer, phải đợi effect tại DB đích/ack state với timeout.

### 17.3. Lỗi “publish xong nhưng chưa mark outbox”

Thử fault sau khi Kafka nhận event nhưng trước khi DB đánh dấu `published_at`. Lần publisher sau có thể gửi E lại; test phải xác minh consumer xử lý idempotent theo `eventId`. **Không sửa writer để ngăn duplicate bằng cách bỏ Kafka message trước khi transaction commit** vì như vậy có nguy cơ mất event.

## 18. RabbitMQ: queue, exchange và worker batch

Không phải tất cả batch đều dùng Kafka. Một số hệ thống nhận yêu cầu import từ RabbitMQ hoặc phát thông báo kết quả vào exchange.

### 18.1. Topology minh họa

```mermaid
flowchart LR
    API["Import API"] --> EX["Exchange: import.requests"]
    EX -->|routing key import.csv| Q["Queue: import.worker"]
    Q --> WORKER["Worker khởi chạy Job"]
    WORKER --> PG[("PostgreSQL + JobRepository")]
    WORKER --> OUTBOX[("outbox_events")]
    OUTBOX --> P["Publisher"]
    P --> RES["Exchange: import.results"]
    RES --> CQ["Queue: notifications"]
```

Spring AMQP có thể khai báo `DirectExchange`, `Queue` và `Binding` là bean để `RabbitAdmin` provision khi context kết nối broker:

```java
@Bean
DirectExchange importExchange() {
    return new DirectExchange("import.requests", true, false);
}

@Bean
Queue importWorkerQueue() {
    return QueueBuilder.durable("import.worker")
        .deadLetterExchange("import.dlx")
        .deadLetterRoutingKey("failed")
        .build();
}

@Bean
Binding importWorkerBinding(
        Queue importWorkerQueue,
        DirectExchange importExchange) {
    return BindingBuilder.bind(importWorkerQueue)
        .to(importExchange)
        .with("import.csv");
}
```

Ví dụ phải có **import.dlx**, queue DLQ và binding tương ứng nếu muốn quan sát dead lettering; chỉ viết tên DLX vào queue arguments không tự tạo exchange đó. Nếu queue cùng tên đã tồn tại với arguments khác, RabbitMQ có thể trả lỗi redeclare. Dùng RabbitMQ Testcontainers hoặc broker fixture cô lập để tránh đụng topology thật.

### 18.2. Broker container

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

@Container
static final RabbitMQContainer rabbit =
    new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:3.13-management-alpine")
    );

@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbit::getHost);
    registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
    registry.add("spring.rabbitmq.username",
        rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password",
        rabbit::getAdminPassword);
}
```

Các đoạn được đặt trong test class có `@Testcontainers` và `@Container`; pin image theo chuẩn repository. `RabbitAdmin`, listener container và queue/binding phải sẵn sàng trước khi publish. `RabbitTemplate.convertAndSend` không chứng minh consumer đã xử lý. Cần quan sát message được nhận hoặc DB side effect theo `importId`.

### 18.3. Ack, job execution và redelivery

Nếu `@RabbitListener` khởi chạy một job dài rồi return ngay, ack AUTO có thể xảy ra khi **chỉ mới enqueue/launch**, không phải khi job completed. Đó có thể là thiết kế hợp lệ nếu request đã được lưu bền vững và có cơ chế monitor/retry; nhưng không được tuyên bố ack nghĩa là batch thành công.

Hai cách tiếp cận:

1. **Command intake bền vững:** listener validate request, lưu `import_runs`, ack, worker/scheduler riêng launch job. Trạng thái job độc lập với broker delivery.
2. **Consumer đồng bộ điều phối job:** listener chỉ ack khi job xử lý xong theo contract, nhưng thời gian dài có thể gây connection/consumer timeout hoặc concurrency bottleneck; cần cân nhắc giới hạn phù hợp.

Nếu listener bị gọi lại do requeue, unique `importId`/business key phải khiến lần thứ hai nhận ra job đã được chấp nhận/đang chạy/đã hoàn tất, không khởi chạy hai job gây side effect kép.

### 18.4. Test DLQ

```text
Given:
  Queue import.worker bound đúng routing key.
  Request không hợp lệ, consumer từ chối theo policy.
When:
  Publish request có importId riêng.
Then:
  Message xuất hiện trong DLQ hoặc trạng thái rejected
  theo hợp đồng đã định; số lần delivery hữu hạn.
  Không có enrollment hoặc outbox mới.
```

Để kiểm tra thực, dùng RabbitMQ management API/consumer probe trên DLQ **không cạnh tranh** với production listener của queue chính. Với TTL delay, chờ điều kiện hữu hạn; không dùng `Thread.sleep` rồi đoán message đã dead-letter.

## 19. Scheduler: khi nào “theo lịch” là một integration boundary?

Một batch có thể được kích hoạt từ cron, webhook, HTTP command, Kafka/RabbitMQ hoặc file watcher. Test job processing không nhất thiết phải đợi đến nửa đêm; tách **trigger** khỏi **business job**.

### 19.1. Scheduled trigger mỏng

```java
import org.springframework.boot.autoconfigure.condition
    .ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.import.scheduler.enabled",
    havingValue = "true"
)
class NightlyImportScheduler {
    private final ImportJobStarter starter;

    NightlyImportScheduler(ImportJobStarter starter) {
        this.starter = starter;
    }

    @Scheduled(cron = "${app.import.cron}", zone = "UTC")
    void trigger() {
        starter.launchPendingImports();
    }
}
```

Ở đây `ImportJobStarter` là service thật cần thiết kế: nó cấp importId, kiểm tra file đã staged, dùng lock/idempotency và khởi chạy job. Annotation `@Scheduled` cần có scheduling được enable trong application configuration tương ứng. Dùng `@ConditionalOnProperty` khiến CI có thể disable trigger tự động bằng `app.import.scheduler.enabled=false`, thay vì để một test khởi chạy job bất ngờ khi context mở.

### 19.2. Test scheduler không cần ngủ đến cron

- Unit/component test gọi `trigger()` hoặc starter method với clock giả để kiểm tra logic quyết định lịch.
- Kiểm thử tích hợp khởi chạy `ImportJobStarter`/`JobLauncher` thật với JobParameters do test chuẩn bị, không chờ cron.
- Nếu cần chứng minh wiring cron/scheduler, dùng clock/scheduler controllable hoặc integration test giới hạn cho trigger, không trộn vào mọi test CSV.

### 19.3. Đa instance và chạy trùng

Nếu triển khai ba application instances đều bật `@Scheduled`, cả ba có thể cùng chạy trigger. `@Scheduled` đơn thuần không cung cấp distributed lock. Cần DB lock, job claiming với unique key, scheduler tập trung hoặc thư viện locking phù hợp. Test concurrency có thể cố tình gọi `starter.launchPendingImports` hai lần song song rồi assert **chỉ một JobInstance/claim thực thi** theo contract.

JobRepository giúp quản lý cùng JobInstance, nhưng không tự thay thế toàn bộ cơ chế distributed scheduling/fencing trong mọi topology; một job tên khác hoặc parameter khác vẫn có thể chạy đồng thời.

## 20. JUnit + PostgreSQL Testcontainers: chạy job thật

Khi muốn chứng minh CSV được đọc và dữ liệu đã commit vào PostgreSQL, dùng Dockerized PostgreSQL qua Testcontainers thay vì in-memory H2.

### 20.1. Những dependency cần có

- Spring Batch infrastructure và Spring Batch Test (nếu dùng `@SpringBatchTest`/test utilities).
- Spring Boot Test, JUnit Jupiter, AssertJ.
- PostgreSQL JDBC, Spring JDBC, Flyway/Liquibase migrations ứng dụng.
- `org.testcontainers:junit-jupiter` và `org.testcontainers:postgresql`.
- Không cần Kafka module trong test chỉ kiểm tra CSV → DB.

Spring Boot 3.x thường có batch auto configuration qua starter/dependencies và `spring.batch.job.enabled` để điều khiển job tự chạy lúc startup. Trong test gọi JobLauncher thủ công, nên disable auto-run để không xử lý file trước khi fixture đã sẵn sàng.

### 20.2. Một test class với broker ngoài scope

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("integration")
@Tag("batch")
@Testcontainers
@SpringBootTest(properties = {
    "spring.batch.job.enabled=false",
    "spring.batch.jdbc.initialize-schema=always",
    "app.import.scheduler.enabled=false"
})
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class EnrollmentImportJobIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired JobLauncher launcher;

    @Autowired
    @Qualifier("enrollmentImportJob")
    Job job;

    @Autowired JdbcTemplate jdbc;

    @TempDir Path tempDir;

    // Test methods ở mục kế tiếp.
}
```

**Điều kiện:** PostgreSQL Testcontainer cần Docker/engine tương thích; Flyway/Liquibase tạo application tables còn `spring.batch.jdbc.initialize-schema=always` yêu cầu Boot-managed initialization phù hợp phiên bản framework để tạo Batch metadata. Nếu migration của dự án cũng quản lý Batch tables, **không chạy đồng thời hai cơ chế tạo cùng tables**. Cấu hình thực tế phải nhất quán và được xác minh khi Spring context startup.

`@DirtiesContext(AFTER_CLASS)` giúp ngăn context có datasource trỏ tới PostgreSQL container đã dừng bị cache qua lớp sau. Trong suite lớn, có thể thay bằng container sống cùng context/suite; không dùng `@DirtiesContext` cho mỗi method chỉ để dọn fixture.

### 20.3. Positive test: CSV → database

```java
@Test
void importsCsvIntoCommittedPostgresRows() throws Exception {
    Path input = tempDir.resolve("enrollments.csv");
    Files.writeString(input, """
        externalId,userId,courseId,registeredAt
        enr-001,11111111-1111-4111-8111-111111111111,22222222-2222-4222-8222-222222222222,2027-03-01T08:00:00Z
        enr-002,33333333-3333-4333-8333-333333333333,44444444-4444-4444-8444-444444444444,2027-03-01T08:01:00Z
        """, StandardCharsets.UTF_8);

    UUID importId = UUID.randomUUID();
    JobParameters parameters = new JobParametersBuilder()
        .addString("importId", importId.toString())
        .addString("inputFile", input.toAbsolutePath().toString())
        .addString("sourceSystem", "partner-A")
        .toJobParameters();

    JobExecution execution = launcher.run(job, parameters);
    assertThat(execution.getStatus())
        .isEqualTo(BatchStatus.COMPLETED);

    Integer count = jdbc.queryForObject(
        """
        SELECT count(*) FROM enrollments
        WHERE source_system = ?
          AND external_id IN (?, ?)
        """,
        Integer.class,
        "partner-A", "enr-001", "enr-002");
    assertThat(count).isEqualTo(2);

    var rows = jdbc.queryForList(
        """
        SELECT external_id, user_id, course_id
        FROM enrollments
        WHERE source_system = ?
          AND external_id IN (?, ?)
        ORDER BY external_id
        """,
        "partner-A", "enr-001", "enr-002");

    assertThat(rows).hasSize(2);
    assertThat(rows.get(0).get("external_id"))
        .isEqualTo("enr-001");
    assertThat(rows.get(1).get("external_id"))
        .isEqualTo("enr-002");
}
```

Đoạn test giả định `sourceSystem` được processor bind vào job parameter, schema/migration khớp mục 6, writer chạy cùng datasource thật. Với JobLauncher **bất đồng bộ**, cần đợi JobExecution terminal status qua `JobExplorer` hoặc tín hiệu có timeout **trước khi assert**. Không tự gọi test method `@Transactional` rồi tin rằng dữ liệu đã commit; query qua JDBC sau job return trong transaction riêng là oracle đáng tin cậy hơn.

### 20.4. Assert thêm counters và outbox nếu thuộc contract

```java
var steps = execution.getStepExecutions();
assertThat(steps).hasSize(1);
var step = steps.iterator().next();
assertThat(step.getReadCount()).isEqualTo(2);
assertThat(step.getWriteCount()).isEqualTo(2);
assertThat(step.getSkipCount()).isZero();
```

Đối với duplicate/upsert `DO NOTHING`, **write count không bảo đảm số row mới**. Oracle DB vẫn cần. Nếu use case yêu cầu event, query outbox theo importId/aggregateId và assert đúng business changes, không suy từ readCount ra số event được publish.

### 20.5. Test @SpringBatchTest là tùy chọn

`@SpringBatchTest` hỗ trợ `JobLauncherTestUtils`, `JobRepositoryTestUtils` và utilities khác trong Spring Batch Test, thích hợp chạy job/step hoặc dọn metadata khi cần. Tuy nhiên, job configuration có nhiều Job beans phải set Job được kiểm tra đúng; tránh test utils tự chọn job khác. Với test cần bảo toàn metadata để restart, **không dùng cleanup JobRepository giữa lần thất bại và restart**.

`@SpringBatchTest` không tự biến test mock thành integration test; DB/broker boundary được quyết định bởi cấu hình thật và dữ liệu/assertions.

## 21. Failure injection: kiểm tra rollback của một chunk

### 21.1. Không chỉ mock writer ném lỗi

Mock writer ném exception kiểm tra Job/Step flow, nhưng **không kiểm chứng rollback PostgreSQL**. Muốn khẳng định rollback SQL, hãy dùng DB thật và một lỗi có kiểm soát: ví dụ constraint violation của một row trong chunk, hoặc hook fault đặt ngay trước commit theo transaction semantics.

### 21.2. Kịch bản chunk size hai

```text
Given:
  File gồm enr-001, enr-002, enr-003, enr-004, enr-005.
  Chunk size = 2; DB đang sạch theo các external IDs này.
  Fault trigger khi xử lý enr-003 ở execution đầu,
  policy không skip và không retry thành công.

When: Chạy job.

Then:
  JobExecution FAILED.
  PostgreSQL có enr-001, enr-002 đã commit.
  Không có enr-003/004/005.
  Không có outbox event cho rows chưa commit.
  Metadata/ExecutionContext cho phép restart đúng run.
```

Với lỗi trong reader/processor của chunk mới, chunk trước có thể đã commit. Nếu một transaction khác hoặc tasklet cleanup xóa dữ liệu đã commit, kết quả sẽ khác; test phải phản ánh policy thực.

### 21.3. Restart không tạo duplicate

Sau khi tắt fault:

```java
JobExecution restarted =
    launcher.run(job, sameIdentifyingParameters);

assertThat(restarted.getStatus())
    .isEqualTo(BatchStatus.COMPLETED);

Integer uniqueKeys = jdbc.queryForObject(
    """
    SELECT count(*) FROM enrollments
    WHERE source_system = 'partner-A'
      AND external_id IN (
          'enr-001', 'enr-002', 'enr-003', 'enr-004', 'enr-005'
      )
    """,
    Integer.class);
assertThat(uniqueKeys).isEqualTo(5);
```

`sameIdentifyingParameters` là đúng bộ JobParameters **đã dùng cho FAILED execution**, không phải một bộ mới có timestamp khác. Test nên assert row values, số event outbox, read positions/checkpoint và side effects sau restart, vì unique constraint có thể che việc reader thực ra đã đọc lại từ đầu.

### 21.4. Khi job có skip

Nếu policy skip 1 malformed record, test khác phải kiểm tra:

- Step COMPLETED nhưng có `readCount`, `skipCount`, `writeCount` đúng.
- Reject report chứa external ID và reason (không lộ PII).
- DB không có row sai.
- Nếu vượt `skipLimit`, job FAILED và chunk rollback phù hợp.

Không đánh đồng **skipped items có chủ đích** với **filtered items**; chúng có counters khác và ý nghĩa nghiệp vụ khác.

## 22. Xử lý file đã commit nhưng file output/publish thất bại

Đây là một ca khôi phục khó: database chứa kết quả mới, nhưng report CSV chưa xuất bản hoặc broker chưa nhận event.

### Các trạng thái cần mô hình hóa

| DB state | File tạm | Final file | Broker | Phản ứng dự kiến |
| --- | --- | --- | --- | --- |
| Input accepted | Chưa có | Chưa có | Chưa publish | Job có thể bắt đầu |
| Chunk commit một phần | Có thể đang ghi | Chưa có | Outbox chờ publish | Restart từ checkpoint |
| DB COMPLETED | Temp hoàn chỉnh | Chưa có | Outbox chưa publish | Recovery publish file và outbox |
| DB COMPLETED | Đã move | Có | Outbox đã publish | Kết thúc workflow sau xác minh |
| DB FAILED | Temp dở | Không có | Không publish event của rollback | Cleanup/resume theo policy |

Đừng dùng `JobExecution.COMPLETED` làm trạng thái duy nhất của **toàn bộ workflow** nếu report publication/notification thực hiện sau khi job kết thúc. Có thể dùng một state machine cấp ứng dụng (`PROCESSING`, `DB_COMMITTED`, `FILE_PUBLISHED`, `EVENT_PUBLISHED`) có idempotent transitions, hoặc thiết kế các step/job flows mà mọi trạng thái được lưu/recover rõ.

### Kiểm thử failure window

Một test có thể inject lỗi **sau khi temp file đóng nhưng trước atomic move**; assert:

1. Final file chưa tồn tại.
2. Temporary file có manifest/importId và sẽ được cleanup hoặc retry đúng policy.
3. Không tạo final file nửa chừng trong quá trình retry.
4. Khi chạy recovery, final file chứa đúng dữ liệu, checksum.
5. Không gửi lại event đã được publish ngoài policy idempotency.

Nếu filesystem không hỗ trợ atomic move, test phải khẳng định một protocol khác (manifest ready marker, versioned object key, two-phase file handoff) thay vì âm thầm fallback sang copy không atomic.

## 23. API kích hoạt batch: 202 không có nghĩa đã xử lý xong

Một HTTP endpoint có thể nhận yêu cầu import:

```http
POST /api/imports HTTP/1.1
Content-Type: application/json

{"fileKey":"staging/partner-a/file-001.csv"}
```

Phản hồi hợp lý cho workflow bất đồng bộ:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/imports/81c8b695-d49a-4ce1-bcaf-61a4ff08ad62

{"importId":"81c8b695-d49a-4ce1-bcaf-61a4ff08ad62","status":"ACCEPTED"}
```

`202 Accepted` chỉ xác nhận yêu cầu được tiếp nhận theo contract, **không** chứng minh import đã COMPLETED. Client có thể gọi `GET /api/imports/{importId}` hoặc subscribe SSE để theo dõi; API status nên lấy từ dữ liệu job/import_runs nhất quán, không dựa vào một biến singleton chỉ nằm trên một instance.

### Test API + job với hai oracle

1. Gửi request vào controller thật qua MockMvc hoặc HTTP cổng động.
2. Assert `202`, `Location` và `importId` không rỗng; invalid input nhận 4xx.
3. Đợi `import_runs`/`JobExecution` chuyển trạng thái cuối bằng Awaitility/JobExplorer và deadline.
4. Query PostgreSQL thấy committed enrollments/outbox đúng với importId.
5. Nếu có Kafka/RabbitMQ trong scope, xác minh record và consumer side effects theo correlation ID.

Không dùng `@WebMvcTest` với `@MockitoBean ImportJobStarter` rồi nói job/chunk/database đã được tích hợp. Đó chỉ là controller slice test, vẫn rất hữu ích cho request validation nhưng khác ranh giới.

## 24. Tài nguyên chia sẻ và xử lý song song: không để hai job ghi đè nhau

Trong CI hoặc production, hai batch executions có thể chạy đồng thời:

- Hai đợt import khác nhau ghi vào cùng bảng enrollments.
- Hai workers cùng nhận một importId vì broker redelivery.
- Hai scheduled instances cùng quét thư mục staging.
- Một export job đọc bảng trong lúc import đang commit các chunks.
- Hai test classes dùng chung Kafka group/queue/file path hoặc cùng static `JobRepository`.

### 24.1. Ba cấp độ isolation

| Cấp | Chiến lược | Kiểm tra |
| --- | --- | --- |
| Job identity | Identifying `JobParameters`/importId, unique claim row | Không có hai executions không kiểm soát cùng business run |
| Data/business key | Unique constraint + upsert/version | Không có duplicate enrollment/event |
| Resources | File path/DB schema/topic/group độc lập | Không có fixture test khác can thiệp |

JobRepository chỉ quản lý danh tính và execution metadata Spring Batch; nó không tự tạo distributed lock cho mọi file path hay entity. Nếu job A và B có importId khác nhau nhưng cùng source file hoặc cùng business keys, cần policy xử lý trùng ở tầng nghiệp vụ.

### 24.2. Test claim đồng thời

Một kiểm thử race có thể dùng `CountDownLatch`/barrier:

```text
Given: Hai worker cùng nhận ImportRequested(importId=X).
When: Cả hai cố claim X tại gần cùng một thời điểm.
Then: Một worker nhận quyền xử lý theo unique/lock policy.
And: Không có hai JobExecutions active gây side effect kép.
And: Worker còn lại trả ALREADY_RUNNING/ALREADY_ACCEPTED
     hoặc trạng thái tương đương theo contract.
```

Không giải quyết bài test bằng `synchronized` trên một object trong cùng JVM rồi tuyên bố đã kiểm tra multi-instance: lock trong JVM không điều phối hai application processes. Dùng database unique/compare-and-set, lease/fencing token hoặc distributed scheduler lock đúng kiến trúc; test nhiều instance cần chạy qua cùng PostgreSQL/broker.

### 24.3. Đừng xóa dữ liệu dùng chung trong @BeforeEach

`TRUNCATE enrollments CASCADE` trong test A có thể phá fixture test B chạy song song. Ưu tiên importId/source key/UUID riêng và cleanup theo ownership. Với bảng không có namespace, tạo schema/database riêng cho từng test class hoặc tắt parallelism có chủ đích.

### 24.4. File input phải immutable cho restart

Đường dẫn có thể vẫn giống nhau nhưng nội dung đã bị overwrite bởi một import khác. Lưu hash SHA-256/size/mtime hoặc snapshot immutable; khi restart, so với manifest trước khi dùng checkpoint line number. Test cố ý thay nội dung file giữa FAILED và restart, xác minh hệ thống từ chối/khôi phục đúng policy; đừng âm thầm đọc vị trí thứ ba của một file khác.

## 25. Batch processing và nguồn dữ liệu database

Không phải mọi batch bắt đầu từ file. Có job đọc records từ PostgreSQL:

- Dọn những import_runs quá hạn.
- Tạo report theo trạng thái enrollment đã commit.
- Tính lại projection từ bảng outbox/event log.
- Xử lý retryable commands còn tồn.

### 25.1. Paging/cursor readers

Spring Batch có các loại reader như JDBC cursor/paging và JPA paging. Các lựa chọn khác nhau về:

| Thuộc tính | Cursor reader | Paging reader |
| --- | --- | --- |
| Mô hình | Duy trì result set/cursor | Query các trang |
| Kết nối | Có thể giữ connection lâu | Tách theo page/query |
| Chụp nhất quán | Phụ thuộc isolation/transaction và driver | Phụ thuộc thứ tự/paging key và writes đồng thời |
| Restart | ItemStream/checkpoint | Page/position/checkpoint theo reader |
| Rủi ro | Long-lived transaction/connection | Offset pagination có thể lặp/bỏ sót nếu dữ liệu thay đổi |

Nếu nguồn vừa được update trong lúc đọc, paging bằng `OFFSET/LIMIT` theo một sort key không ổn định có thể bỏ qua hoặc đọc trùng rows. Keyset pagination hoặc snapshot/cursor theo contract có thể phù hợp hơn. Test cần tạo concurrent inserts/updates và chứng minh không mất bản ghi quan trọng.

### 25.2. Thời điểm snapshot

Một export report có thể cần trạng thái “as of” một mốc. Chạy qua nhiều chunks dưới `READ COMMITTED` không tự có một snapshot nhất quán cho toàn job: các rows có thể thay đổi giữa các queries. Nếu nghiệp vụ cần snapshot, thiết kế isolation level, event version cutoff hoặc snapshot table riêng. Đừng tuyên bố báo cáo nhất quán chỉ vì từng chunk có transaction.

### 25.3. N+1 và tải DB

Processor gọi repository một lần cho từng row có thể tạo N+1 queries. Test hiệu năng có thể đo query counts và throughput với fixture lớn, nhưng cần tách khỏi test chức năng nhỏ. Không dùng thời gian chạy tuyệt đối trên CI dùng chung làm bằng chứng duy nhất; so sánh số SQL calls, memory và throughput tương đối với ngưỡng được hiệu chuẩn.

## 26. Phân biệt ba loại completion khi dùng broker

Một import có thể đi theo tuyến:

```mermaid
sequenceDiagram
    participant API as Import API
    participant Batch as Spring Batch
    participant DB as PostgreSQL
    participant Pub as Outbox publisher
    participant Broker as Kafka / RabbitMQ
    participant Consumer as Downstream worker
    API->>Batch: Start import
    Batch->>DB: Commit enrollments + outbox
    DB-->>Batch: Commit success
    Batch-->>API: Job status COMPLETED
    Pub->>DB: Read pending outbox
    Pub->>Broker: Publish event
    Broker-->>Pub: Broker confirmation
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Apply business effect
    Note over API,Consumer: Job completed != broker ack != consumer applied
```

**Completion A – Batch:** Job/Step `COMPLETED`, database state đạt mục tiêu.

**Completion B – Messaging:** Broker đã xác nhận record theo producer configuration; outbox publisher cập nhật publish state khi phù hợp.

**Completion C – Consumer:** Downstream service nhận, xử lý idempotently và commit business effect.

Test A không tự chứng minh B/C. Một suite nên có test phân tầng và một số kịch bản xuyên hệ thống đại diện nếu failure ảnh hưởng nghiệp vụ.

### Quan sát từ phía consumer

Với Kafka, consumer group có committed offset, nhưng offset commit không tự chứng minh database downstream đã commit đúng nếu container ack quá sớm. Với RabbitMQ, message đã ack không tự chứng minh action DB thành công nếu code ack trước business transaction. Oracle mạnh nhất là **business side effect đã commit** gắn đúng eventId, kết hợp metadata/ack khi cần kiểm tra giao thức.

## 27. Chạy trong CI: tốc độ, nguồn lực và tính lặp lại

### 27.1. Phân tầng test

| Nhóm | Tần suất gợi ý | Nội dung |
| --- | --- | --- |
| Unit processor/validator | Mọi PR | Invalid rows, deterministic mapping, filtering |
| Reader/file integration | Mọi PR | UTF-8, CSV dialect, header, EOF và malformed data |
| JDBC writer integration | Mọi PR/CI integration | PostgreSQL constraint, upsert, transaction |
| Full Spring Batch + PostgreSQL | CI integration | Job/Step metadata, commit, restart, counters |
| Publisher/consumer broker | CI integration | Kafka/RabbitMQ topology, serialization, ack, DLQ |
| File publication and recovery | CI integration | Temp/final path, checksum, crash windows |
| Load/soak/fault injection | Lịch chuyên biệt | Dữ liệu lớn, broker outage, multi-instance race |

Không buộc mỗi commit phải chạy một job nhiều triệu dòng nếu một bộ fixture nhỏ có thể phát hiện lỗi contract. Tách benchmark/soak có tài nguyên CI dành riêng. Nhưng không bỏ hẳn restart/idempotency test khỏi pipeline vì đây là failure mode quyết định chất lượng batch.

### 27.2. JUnit tags và task test

```java
@Tag("integration")
@Tag("batch")
@Tag("postgres")
class EnrollmentImportJobIT {
    // ...
}
```

JUnit tags chỉ hỗ trợ phân loại; cần Gradle/Maven task được cấu hình để discover và chạy đúng suite. CI report phải thể hiện số bài test executed, skipped và failure, không chỉ dòng `BUILD SUCCESSFUL`.

### 27.3. Container images và tài nguyên

- Pin image/version Testcontainers và PostgreSQL/Kafka/RabbitMQ theo policy.
- Sử dụng mapped port/container bootstrap URL, không hardcode localhost:5432/9092/5672.
- Bảo đảm CI runner có Docker-compatible engine và đủ memory/CPU/disk.
- Không tái dùng service container production/staging để chạy fixture phá hoại.
- Dọn temporary files, container resources và database namespace theo ownership.
- Nếu bật container reuse, xác minh test isolation; reuse không tương đương database mới sạch.

### 27.4. Không để scheduler chạy bất ngờ trong CI

Khi Spring context chứa `@Scheduled` jobs hoặc Kafka listeners, chúng có thể kích hoạt side effects trước khi test đăng ký stub/seed fixture. Dùng test profile/`@ConditionalOnProperty` để chỉ bật những background processes thuộc scope. Nếu test chính là scheduler, bật riêng trigger đó và kiểm soát clock/readiness.

### 27.5. Secrets và dữ liệu nhạy cảm

Fixture phải dùng user/course IDs giả, không chứa PII thật. Đừng in toàn CSV nếu chứa thông tin cá nhân khi parse lỗi. Mask broker credentials, DB password, access token và webhook secrets trong log/CI artifacts. Chỉ lưu row number, importId/eventId và error code có thể debug.

## 28. Ma trận lỗi: phát hiện “test xanh, production đỏ”

| Triệu chứng | Nguyên nhân thường gặp | Bằng chứng đầu tiên |
| --- | --- | --- |
| Job tự chạy khi context startup | `spring.batch.job.enabled`/scheduler chưa disable | Test profile, startup logs |
| `JobInstanceAlreadyCompleteException` | Chạy lại cùng identifying parameters | Job name + parameter identity |
| `JobExecutionAlreadyRunningException` | Có execution cùng instance đang chạy | Batch metadata, scheduler/job claim |
| Restart chạy từ đầu | Metadata/checkpoint mất, reader không lưu state hoặc input đổi | ExecutionContext, JobRepository, file checksum |
| Restart bỏ sót dòng | Reader cursor sai, input bị reorder | Checkpoint/line IDs và file manifest |
| H2 pass nhưng PostgreSQL fail | SQL dialect, constraint, transaction khác | PostgreSQL Testcontainer migrations |
| WriteCount=100 nhưng chỉ 98 rows mới | `ON CONFLICT DO NOTHING`/filter logic | SQL row counts và business keys |
| Job COMPLETED nhưng downstream không nhận event | Outbox publisher chưa chạy/broker lỗi | Outbox published_at, broker journal |
| Kafka send success nhưng consumer DB chưa có row | Listener chưa xử lý hoặc transaction fail | Consumer logs, DB query theo eventId |
| File final bị thiếu dòng | Write chưa close/flush, rename quá sớm | File checksum/manifest/row count |
| Có file .tmp sau failure | Publication crash/recovery không dọn | Temp folder theo exportId |
| CSV bị cắt field có dấu phẩy | Quote/dialect reader sai | Raw fixture + parsed object |
| Test chạy riêng pass, suite fail | Shared file path/topic/group/metadata | ImportId/resource namespace |
| CI treo | Scheduler/launcher async không có timeout | JobExplorer status/thread dumps |
| Hai instances cùng xử lý file | Thiếu claim/lock/fencing | Import_runs unique/active executions |
| Duplicate event sau retry | Publisher gửi lại sau ack nhưng chưa mark | Outbox eventId, consumer idempotency |
| Message vào DLQ sai | Routing key/DLX/ack config sai | Broker topology/message headers |
| Job COMMITTED DB nhưng export file chưa có | Không atomic DB/filesystem | Export state machine, temp file |
| Lỗi parse nhưng job COMPLETED không báo | Skip/filter quá rộng, không báo rejects | StepExecution skip/filter counts và error report |

### Quy trình triage có thứ tự

```mermaid
flowchart TD
    A["Batch integration test thất bại"] --> B{"Job có start?"}
    B -->|Không| C["Kiểm tra JobParameters, JobRepository,<br/>launcher, scheduler, container startup"]
    B -->|Có| D{"Reader parse đúng input?"}
    D -->|Không| E["CSV/path/encoding/header/line errors"]
    D -->|Có| F{"Chunk DB commit đúng?"}
    F -->|Không| G["Transaction manager, SQL constraint,<br/>skip/retry/checkpoint"]
    F -->|Có| H{"File publication hoặc outbox/broker đúng?"}
    H -->|Không| I["Temp/final file, manifest,<br/>outbox publisher, broker ack"]
    H -->|Có| J{"Downstream consumer đã hoàn tất?"}
    J -->|Không| K["Group/queue readiness, offset/ack,<br/>consumer DB side effects"]
    J -->|Có| L["Kiểm tra oracle và thời điểm assert"]
```

Trước tiên xác định **ranh giới đỏ**, sau đó sửa đúng tầng. Nếu job không start vì cùng JobInstance đã COMPLETED, chỉnh matcher Kafka không có ích. Nếu DB commit đúng nhưng file final không có, không nới lỏng SQL assertion để che lỗi publication.

### Diagnostics nên lưu khi test đỏ

- Job name, JobInstance ID, JobExecution ID, identifying parameters **đã mask**.
- Step names, BatchStatus/ExitStatus, read/write/filter/skip/rollback/commit counts.
- Tên input file trong thư mục test, byte size, SHA-256, delimiter/encoding.
- SQLSTATE/constraint violation (không log PII).
- Outbox event IDs/aggregate IDs và trạng thái publish.
- Kafka topic/partition/offset/group ID hoặc RabbitMQ exchange/queue/routing key, ack/DLQ reason.
- Correlation ID xuyên API → Job → DB → broker → consumer.
- Spring TestContext logs, Testcontainers startup logs, lược đồ migration.

Đừng dump raw input từ khách hàng hoặc credential trong exception diagnostics.

## 29. Bài thực hành tổng hợp

### Đề bài

Xây dựng một integration test suite cho import ghi danh theo `importId`:

```text
Input:
  CSV được stage dưới đường dẫn dành riêng cho importId.
  Mỗi row: externalId, userId, courseId, registeredAt.

Processing:
  Reader + Processor + Writer (chunk size 2).
  PostgreSQL là source of truth.
  Unique(source_system, external_id).
  Ghi outbox cùng transaction với enrollment mới.

Downstream:
  Kafka topic "enrollment-events" có message key=enrollmentId.
  Consumer projection idempotent theo eventId.

Output:
  Report summary CSV qua temporary file → final artifact.
  Import state/JobExecution có thể truy vấn.
```

### Các bài cần viết

1. **Happy path:** CSV hai rows, JobExecution COMPLETED, DB có đúng hai enrollments và outbox đúng.
2. **Duplicate input:** import lại cùng externalId, không tạo row/outbox mới ngoài policy.
3. **Malformed row:** UUID sai, assert skip/fail, row number và error report theo policy.
4. **Constraint failure:** chunk hiện tại rollback, chunk trước vẫn commit.
5. **Restart:** cố ý fail ở row 3, restart cùng identifying parameters, assert năm rows cuối và không có duplicate events.
6. **Input changed:** sửa CSV giữa failure và restart, job phát hiện checksum mismatch.
7. **Publish Kafka:** tạo topic/consumer group riêng, đợi assignment, assert broker record có eventId/key đúng.
8. **Outbox publish failure:** inject lỗi sau broker ack trước mark, chạy lại publisher, consumer vẫn idempotent.
9. **File export:** assert final CSV header/rows/checksum; inject lỗi trước rename và test recovery.
10. **Concurrent trigger:** hai requests cùng importId, chỉ một claim được chạy theo policy.
11. **Scheduler off:** Spring context trong test không tự khởi động job trước khi fixture sẵn sàng.
12. **Suite isolation:** chạy song song hai imports ở temp dirs riêng, không xóa dữ liệu của nhau.

### Bảng Given–When–Then mẫu

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `importsValidCsv` | File hai dòng, DB sạch theo IDs | JobLauncher.run | COMPLETED + hai rows committed |
| `rejectsInvalidUuid` | Row có userId sai | Job run | FAILED/skip đúng policy, không có row sai |
| `rollsBackCurrentChunk` | Chunk đầu hợp lệ, chunk hai lỗi | Job run | Chunk đầu còn, chunk hai không |
| `restartsFromCheckpoint` | Execution đầu FAILED sau chunk 1 | Run lại same params | Job COMPLETED, không duplicate |
| `keepsOutboxAtomic` | Writer failure giữa chunk | Run job | Enrollment/outbox rollback cùng nhau |
| `publishesToKafka` | Outbox pending, consumer ready | Publisher run | Record broker đúng, published status đúng |
| `replaysWithoutDoubleEffect` | Cùng eventId được gửi hai lần | Consumer thật xử lý | Projection duy nhất |
| `publishesReportAtomically` | Report staged | Export finalize | Final file hoàn chỉnh |
| `preventsDoubleClaim` | Hai workers cùng importId | Concurrent launch | Một claim hợp lệ |

### Thử kiểm tra sức phát hiện

Thực hiện từng mutation trong nhánh thực hành:

- Xóa unique constraint trên `(source_system, external_id)`.
- Sinh `UUID.randomUUID()` mới cho mỗi row sau restart.
- Đặt `writeCount` làm oracle duy nhất và bỏ query DB.
- Gọi Kafka publish trực tiếp trong chunk trước DB commit.
- Thêm timestamp identifying khi restart.
- Đổi input file giữa hai executions nhưng bỏ checksum validation.
- Ghi file final trực tiếp, không qua temporary path.
- Để hai workers dùng cùng file output path.

Một suite tốt phải **đỏ đúng invariant** khi từng lỗi được cài. Sau thí nghiệm, khôi phục code và schema.

## 30. Câu hỏi tự đánh giá

1. Một `Job` khác `Step` và `chunk` ở điểm nào?
2. Vì sao `BatchStatus.COMPLETED` chưa đủ chứng minh Kafka consumer đã xử lý?
3. `JobInstance` được xác định bằng những giá trị nào?
4. Vì sao thêm timestamp mới khi restart lại kiểm tra sai mục tiêu?
5. Vai trò của `JobRepository` và `ExecutionContext` trong restart là gì?
6. Chunk trước đã commit có rollback khi chunk sau failed không?
7. `readCount`/`writeCount` khác số rows INSERT thành công như thế nào khi dùng `ON CONFLICT DO NOTHING`?
8. Processor trả null khác exception được skip ra sao?
9. Vì sao `skip(Exception.class)` không giới hạn là nguy hiểm?
10. Những lỗi CSV nào có thể bị bỏ sót nếu chỉ test file ASCII đơn giản?
11. Tại sao input file phải immutable hoặc có checksum khi restart?
12. `@StepScope` giúp reader nhận job parameters lúc nào?
13. Ghi tệp và PostgreSQL có chung ACID transaction không?
14. `ATOMIC_MOVE` bảo đảm điều gì và không bảo đảm điều gì?
15. Vì sao không gửi Kafka ngay trong JDBC chunk writer?
16. Transactional outbox loại bỏ cửa sổ lỗi nào và vẫn còn duplicate nào?
17. Kafka producer acknowledgment có chứng minh downstream DB commit không?
18. RabbitMQ ack sau khi launch job bất đồng bộ có nghĩa job đã hoàn tất không?
19. Cần chờ tín hiệu nào trước khi assert consumer đã xử lý?
20. Vì sao một application có ba instances chạy `@Scheduled` có thể tạo ba triggers?
21. Vì sao `@Transactional` trên method JUnit có thể che lỗi liên quan commit thật?
22. Vì sao một test chạy riêng pass nhưng chạy song song cùng suite lại fail?
23. Với database paging reader, sort key không ổn định có thể gây lỗi gì?
24. Khi nào nên dùng PostgreSQL Testcontainers thay cho H2?
25. Oracle nào chứng minh batch hoàn tất sau khi crash và restart?

## 31. Checklist review trước khi đưa batch integration test vào CI

- [ ] Ranh giới kiểm thử rõ: file, DB, JobRepository, broker, consumer và API nào chạy thật.
- [ ] `Job`/`Step`, JobParameters và restart semantics được định nghĩa.
- [ ] Input file nằm trong staging root được phép; path traversal/symlink được xử lý.
- [ ] Fixture UTF-8, delimiter/quotes/header/line errors đúng contract.
- [ ] Input immutable hoặc có checksum validation khi restart.
- [ ] `@StepScope`/late binding được dùng đúng cho reader phụ thuộc job parameters.
- [ ] Processor có validation, filtering và reject policy rõ.
- [ ] Skip/retry có giới hạn; không nuốt exception hệ thống.
- [ ] Chunk transaction manager và datasource thực được kết nối đúng.
- [ ] PostgreSQL Testcontainers chạy migrations/constraint thật khi nằm trong scope.
- [ ] Spring Batch metadata schema tồn tại và có lifecycle phù hợp.
- [ ] Test kiểm tra BatchStatus, ExitStatus và StepExecution counters.
- [ ] Có query DB độc lập cho các business rows đã commit.
- [ ] Không dùng `writeCount` thay số rows thực sự INSERT khi upsert/do-nothing.
- [ ] Có test chunk rollback và restart bằng **same identifying parameters**.
- [ ] Có test duplicate business key và idempotency ở database.
- [ ] Enrollment và outbox nằm trong cùng DB transaction nếu contract yêu cầu.
- [ ] Outbox publisher được test với broker thật khi messaging nằm trong scope.
- [ ] Topic/queue, group ID/binding và consumer readiness được kiểm soát.
- [ ] Không nhầm broker ack với consumer business completion.
- [ ] Retry/DLT/DLQ và duplicate delivery được kiểm tra khi có yêu cầu.
- [ ] File output ghi staging, kiểm tra checksum/row count và publish bằng protocol rõ.
- [ ] Không xem filesystem/HTTP/Kafka/RabbitMQ tự rollback cùng PostgreSQL.
- [ ] Có fault injection cho window trước/sau commit và publication.
- [ ] Scheduler có thể disable trong test; trigger được gọi có chủ đích.
- [ ] Multi-instance/concurrent import có claim/lock/idempotency hợp đồng.
- [ ] Test dùng importId, eventId, file path, topic/group namespace riêng.
- [ ] Không `TRUNCATE`/purge tài nguyên dùng chung khi test chạy song song.
- [ ] Spring TestContext cache và Testcontainers lifecycle tương thích.
- [ ] Mọi đợi background work đều có readiness/terminal condition và timeout hữu hạn.
- [ ] CI thực sự discover/chạy đúng test, thu thập logs/counters, mask secrets/PII.

## 32. Tổng kết

**Batch integration test không dừng ở việc JobLauncher trả về hay repository.saveAll được gọi.** Nó phải kiểm chứng hành vi liên tục từ **tệp hoặc nguồn dữ liệu → reader/processor/writer → chunk transaction → PostgreSQL/JobRepository**, rồi mở rộng sang **file publication hoặc broker/consumer** khi những ranh giới đó thuộc hợp đồng.

Spring Batch cung cấp Job/Step, chunk, JobRepository, checkpoint và restart; PostgreSQL Testcontainers giúp kiểm tra constraints và commit thật; JUnit/Spring TestContext giúp khởi chạy, cô lập fixture và quan sát trạng thái có timeout. Nhưng **tệp, database và broker không tự có một transaction ACID chung**. Vì vậy cần idempotent business keys, input immutability, outbox/reconciliation, publication protocol và test fault windows.

Khi thiết kế suite, hãy phân biệt **job completed**, **database committed**, **file published**, **broker acknowledged** và **consumer applied**. Đặt oracle độc lập cho từng mốc, kiểm tra rollback/restart/duplicate, điều khiển scheduler và chờ background task bằng điều kiện hữu hạn. Kết hợp các nguyên tắc đó sẽ tạo nên bộ kiểm thử tích hợp xử lý batch ổn định, có khả năng phát hiện lỗi vận hành thực tế và an toàn khi chạy trong CI.
