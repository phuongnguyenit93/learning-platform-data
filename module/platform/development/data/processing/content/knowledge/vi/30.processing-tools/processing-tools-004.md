# Mô hình ItemReader, ItemProcessor và ItemWriter

Trong chương **Công cụ xử lý** của module **DATA_PROCESSING**, chúng ta đã có thể hình dung pipeline từ các thao tác chuẩn hóa, lọc, biến đổi, gom nhóm, join đến tổng hợp bằng Java Collections và Stream API. Khi dữ liệu tăng lên hàng triệu bản ghi hoặc cần chạy lại sau lỗi, một vòng lặp `for` hay một chuỗi `stream()` thường chưa đủ để quản lý giao dịch, checkpoint, ghi kết quả, thử lại và giám sát.

Mô hình **ItemReader → ItemProcessor → ItemWriter** tách pipeline thành ba trách nhiệm: **đọc**, **xử lý**, **ghi**. Đây là mô hình nổi bật trong **Spring Batch**, thường kết hợp với cơ chế xử lý theo *chunk* (lô nhỏ), transaction và trạng thái thực thi để xây dựng các job xử lý dữ liệu theo batch. Những nguyên tắc về ranh giới dữ liệu, tài nguyên, lỗi và kiểm chứng cũng giúp hiểu điểm khác biệt giữa batch, streaming và xử lý phân tán.

Sau bài này, bạn có thể:

- Giải thích nhiệm vụ và hợp đồng của `ItemReader<I>`, `ItemProcessor<I, O>`, `ItemWriter<O>`.
- Mô tả cách một step xử lý chunk, thời điểm ghi và commit.
- Phân biệt kết thúc dữ liệu, lọc bản ghi và lỗi xử lý.
- Thiết kế ví dụ Java/Spring Batch có đọc, chuẩn hóa, lọc và ghi xuống DB.
- Nhận biết giới hạn của restart, checkpoint, retry, skip, transaction và việc dùng chung trạng thái trong các bước xử lý song song.
- Chọn mô hình phù hợp với bài toán cần dữ liệu đúng, phục hồi được và không làm quá tải nguồn/đích.

## 1. Bức tranh tổng thể: pipeline theo từng item

Một **item** là đơn vị dữ liệu được xử lý: một dòng CSV, một giao dịch, một đơn hàng, một đối tượng Java hoặc một bản ghi đọc từ DB. Item không bắt buộc tương ứng với một dòng vật lý; việc chọn đơn vị phụ thuộc vào bài toán.

```mermaid
flowchart LR
    A["Nguồn: CSV / DB / API"] --> B["ItemReader<I>"]
    B --> C["ItemProcessor<I,O>"]
    C --> D["Chunk<O>"]
    D --> E["ItemWriter<O>"]
    E --> F["Đích: DB / file / dịch vụ"]
    G["Step + transaction + trạng thái"] -. giám sát .-> B
    G -. điều phối .-> C
    G -. commit / rollback .-> E
```

Ví dụ trong nghiệp vụ dữ liệu: đọc các dòng `RawTransaction`, loại giao dịch không hợp lệ theo chính sách, chuẩn hóa mã vùng, đổi đơn vị tiền tệ và ghi thành `NormalizedTransaction`. Sau đó, step khác có thể tổng hợp doanh thu hoặc join với thông tin khách hàng.

Tách trách nhiệm mang lại những lợi ích thực tế:

1. **Đọc độc lập với xử lý:** Thay CSV bằng DB mà không phải viết lại quy tắc chuẩn hóa.
2. **Xử lý độc lập với ghi:** Cùng một processor có thể dùng với writer lưu DB hoặc writer xuất file.
3. **Kiểm thử dễ hơn:** Có thể đưa một item đầu vào vào processor, đối chiếu đầu ra mà không cần mở DB.
4. **Vận hành rõ ràng:** Framework theo dõi số item đọc, lọc, ghi, bỏ qua và số lần commit/rollback.
5. **Quản lý ranh giới:** Transaction thường gắn với từng chunk, giúp không phải giữ cả tập dữ liệu trong RAM.

Đây là mô hình **xử lý theo đợt (batch)**. Một ItemReader có thể đọc tuần tự từ tệp, DB hoặc một adapter khác; chỉ bản thân ba interface này không tự tạo cơ chế event-time window, checkpoint phân tán hay backpressure từ nguồn phát streaming.

## 2. Ba hợp đồng quan trọng

Trong Spring Batch hiện đại, ba thành phần có hình thức khái quát như sau (rút gọn để thấy ý tưởng):

```java
public interface ItemReader<T> {
    T read() throws Exception;
}

public interface ItemProcessor<I, O> {
    O process(I item) throws Exception;
}

public interface ItemWriter<T> {
    void write(Chunk<? extends T> chunk) throws Exception;
}
```

`Chunk` ở đoạn trên là kiểu của Spring Batch; với API Spring Batch 5, `ItemWriter.write` nhận `Chunk<? extends T>`. Khi đọc tài liệu hoặc mã dự án sử dụng phiên bản cũ hơn, bạn có thể gặp chữ ký writer nhận `List<? extends T>`; cần căn cứ đúng phiên bản dependency đang dùng.

| Thành phần | Đầu vào | Đầu ra | Trách nhiệm |
| --- | --- | --- | --- |
| `ItemReader<I>` | Nguồn dữ liệu và trạng thái đọc | Một `I` hoặc `null` | Lần lượt cung cấp item cho step |
| `ItemProcessor<I,O>` | Một item kiểu `I` | Một `O` hoặc `null` | Chuẩn hóa, xác thực, biến đổi, lọc |
| `ItemWriter<O>` | Một chunk gồm các item kiểu `O` | Không trả dữ liệu | Ghi kết quả theo lô xuống đích |

### 2.1. `ItemReader<I>`: đọc từng item

Mỗi lần gọi `read()`, reader trả về **một item tiếp theo**. Giá trị **`null` báo hết dữ liệu** cho step. Đây là hợp đồng quan trọng:

```text
read() → giao dịch A
read() → giao dịch B
read() → giao dịch C
read() → null             # kết thúc nguồn
```

Nếu gặp dòng CSV sai định dạng, reader có thể ném lỗi để cơ chế skip/retry được xử lý theo chính sách của step. Không dùng `null` để âm thầm bỏ qua một dòng không hợp lệ: framework sẽ coi đó là **hết dữ liệu**, có nguy cơ làm mất toàn bộ phần dữ liệu phía sau.

Reader phải xác định được ranh giới item và đảm bảo mỗi lần đọc tiến lên đúng vị trí. Các loại reader thường gặp:

- `FlatFileItemReader`: đọc file văn bản theo dòng, kết hợp tokenizer và mapper để chuyển thành đối tượng.
- `JdbcCursorItemReader`: đọc kết quả truy vấn bằng cursor JDBC; cần cân nhắc thời gian giữ kết nối và mức dùng tài nguyên.
- `JdbcPagingItemReader`: đọc theo trang; cần khóa sắp xếp ổn định để không bỏ sót hoặc lặp dữ liệu khi restart hay khi nguồn thay đổi.
- Reader tùy biến: đọc API, hàng đợi hoặc hệ thống đặc thù; phải tự thiết kế phân trang, timeout, trạng thái và khả năng đọc lại.

### 2.2. `ItemProcessor<I, O>`: biến đổi hoặc lọc

`process(item)` nhận một item, có thể trả về kiểu khác. Ví dụ: `RawOrder` chứa chuỗi số tiền, còn `NormalizedOrder` chứa `BigDecimal` và mã vùng chuẩn hóa.

Có ba kết quả cần phân biệt:

| Kết quả processor | Ý nghĩa | Step thông thường xử lý ra sao? |
| --- | --- | --- |
| Trả một đối tượng `O` | Item được chuyển đổi và giữ lại | Đưa vào chunk cho writer |
| Trả `null` | **Lọc** item theo nghiệp vụ | Không chuyển item đó cho writer; tăng `filterCount` |
| Ném ngoại lệ | **Lỗi** trong quá trình xử lý | Step thất bại, hoặc retry/skip nếu được cấu hình phù hợp |

Ví dụ:

```java
ItemProcessor<RawOrder, NormalizedOrder> processor = raw -> {
    BigDecimal amount = new BigDecimal(raw.amountText().trim());
    if (amount.signum() == 0) {
        return null; // Lọc: giao dịch bằng 0 không cần xuất.
    }
    if (amount.signum() < 0) {
        throw new IllegalArgumentException("Số tiền âm: " + raw.orderId());
    }
    return new NormalizedOrder(
        raw.orderId().trim(),
        amount,
        raw.region().trim().toUpperCase(Locale.ROOT)
    );
};
```

Ví dụ trên giả định đã có hai record `RawOrder`, `NormalizedOrder` và các import `BigDecimal`, `Locale`, `ItemProcessor`. Phân biệt **lọc có chủ đích** với **dữ liệu lỗi**: quy tắc nghiệp vụ quyết định giao dịch bằng 0 được loại khỏi báo cáo hay phải được ghi nhận riêng. Không nên dùng `null` để che mọi ngoại lệ parse.

### 2.3. `ItemWriter<O>`: ghi một nhóm kết quả

Writer nhận **chunk**, không nhất thiết được gọi một lần cho mỗi item. Nó có thể ghi nhiều bản ghi trong một câu lệnh batch JDBC, xuất nhiều dòng ra tệp hoặc gọi một API hỗ trợ bulk request.

```java
ItemWriter<NormalizedOrder> writer = chunk -> {
    for (NormalizedOrder order : chunk) {
        System.out.println(order);
    }
};
```

Đây chỉ là writer minh họa để quan sát dữ liệu. `System.out` không tham gia DB transaction và không thể rollback output đã in. Với ghi dữ liệu thật, ưu tiên writer hỗ trợ transaction hoặc một chiến lược idempotency rõ ràng.

**Lưu ý:** Chunk nhận vào writer có thể ít phần tử hơn số item đã đọc vì một số item bị filter; nếu tất cả đều bị filter, writer có thể không nhận lần ghi tương ứng tùy đường thực thi. Đừng suy ra "đọc 100 = ghi 100" khi có lọc, skip hoặc lỗi.

## 3. Chunk-oriented processing: đọc nhiều, ghi một lần

Trong mô hình chunk-oriented, step đọc lần lượt nhiều item, xử lý từng item, gom các kết quả rồi gọi writer và commit theo ranh giới chunk.

Giả sử `chunkSize = 3` và nguồn có 7 bản ghi:

```text
Chunk 1:
  read A → process A → write candidate A
  read B → process B → null (filtered)
  read C → process C → write candidate C
  writer([A, C]) → commit

Chunk 2:
  read D → process D → write candidate D
  read E → process E → write candidate E
  read F → process F → write candidate F
  writer([D, E, F]) → commit

Chunk 3:
  read G → process G → write candidate G
  read() → null (EOF)
  writer([G]) → commit
```

Sơ đồ đơn giản:

```mermaid
sequenceDiagram
    participant S as Chunk Step
    participant R as Reader
    participant P as Processor
    participant W as Writer
    participant DB as Transactional DB
    S->>DB: Begin transaction
    loop cho đến chunkSize item hoặc EOF
        S->>R: read()
        R-->>S: Item I
        S->>P: process(I)
        P-->>S: O hoặc null
    end
    S->>W: write(Chunk<O>)
    W->>DB: Batch INSERT/UPDATE
    S->>DB: Commit
```

**Chi tiết quan trọng:**

- Trong cấu hình chunk cơ bản, kích thước chunk đếm số item được **đọc để xử lý**. Sau lọc, số phần tử chuyển cho writer có thể ít hơn.
- Một chunk thành công thường tạo một điểm commit; khi lỗi, transaction của chunk hiện tại có thể rollback. Các chunk đã commit trước đó thường không bị rollback cùng.
- Với nguồn đọc không giao dịch như file, rollback DB không tự tua lại file; Spring Batch cần phối hợp buffer, trạng thái reader và cơ chế retry/restart. Vì vậy không được giả định mọi nguồn có cùng tính chất như DB transactional.
- Ghi ra hệ thống ngoài transaction như file, REST API hoặc gửi email có thể đã gây side effect trước khi chunk thất bại; rollback của step không thể đảo ngược các tác động ấy.

Một chunk quá lớn giữ nhiều item trong bộ nhớ và có thể làm transaction kéo dài; một chunk quá nhỏ làm tăng số lần commit và chi phí I/O. Cần đo dựa trên kích thước item, thời gian truy vấn, yêu cầu phục hồi và giới hạn của DB/API.

## 4. Ví dụ thực hành: chuẩn hóa đơn hàng và ghi JDBC

Ta xây dựng một step batch thực hiện:

1. Đọc 4 đơn hàng mẫu dưới dạng `RawOrder`.
2. Chuẩn hóa `orderId`, `region` và chuyển `amountText` thành `BigDecimal`.
3. Lọc đơn hàng có số tiền bằng 0.
4. Ghi các đơn hợp lệ vào bảng `normalized_orders` bằng batch JDBC.

Ví dụ dùng Java 17 và **phong cách cấu hình Spring Batch 5**, với `StepBuilder` nhận `JobRepository` và `chunk(size, transactionManager)`. Các import và dependency Spring Batch/Spring JDBC được giả định đã có trong dự án; việc tạo `Job`, `JobRepository`, `DataSource`, chạy job và cấu hình schema metadata là phần setup của ứng dụng.

### 4.1. Bảng đích

Ví dụ DDL tổng quát (cần điều chỉnh cú pháp khi dùng DB cụ thể):

```sql
CREATE TABLE normalized_orders (
    order_id VARCHAR(64) PRIMARY KEY,
    amount_vnd DECIMAL(19, 0) NOT NULL,
    region VARCHAR(16) NOT NULL
);
```

Khóa chính `order_id` giúp phát hiện một số trường hợp ghi trùng. Trong production, cần chọn chiến lược ghi lại rõ ràng: bỏ qua bản ghi đã có, upsert, xóa theo partition rồi nạp lại hoặc lưu phiên bản dữ liệu theo job run. Việc có khóa chính **không tự biến toàn bộ pipeline thành exactly-once**.

### 4.2. Cấu hình step

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Locale;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.support.ListItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

record RawOrder(String orderId, String amountText, String region) {}
record NormalizedOrder(String orderId, BigDecimal amountVnd, String region) {}

@Configuration
public class OrderBatchStepConfig {

    @Bean
    @StepScope
    public ListItemReader<RawOrder> orderReader() {
        return new ListItemReader<>(List.of(
            new RawOrder(" O-001 ", "150000", " vn "),
            new RawOrder("O-002", "0", "VN"),
            new RawOrder("O-003", "90000", "us"),
            new RawOrder("O-004", "40000", "VN")
        ));
    }

    @Bean
    public ItemProcessor<RawOrder, NormalizedOrder> orderProcessor() {
        return raw -> {
            String id = raw.orderId().trim();
            String region = raw.region().trim().toUpperCase(Locale.ROOT);
            BigDecimal amount = new BigDecimal(raw.amountText().trim());

            if (id.isEmpty() || region.isEmpty()) {
                throw new IllegalArgumentException("Thiếu mã đơn/vùng");
            }
            if (amount.signum() == 0) {
                return null; // Lọc item theo quy tắc báo cáo.
            }
            if (amount.signum() < 0) {
                throw new IllegalArgumentException("Số tiền âm: " + id);
            }
            if (amount.scale() > 0) {
                throw new IllegalArgumentException("VND phải là số nguyên: " + id);
            }

            return new NormalizedOrder(id, amount, region);
        };
    }

    @Bean
    public JdbcBatchItemWriter<NormalizedOrder> orderWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<NormalizedOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_orders
                    (order_id, amount_vnd, region)
                VALUES (:orderId, :amountVnd, :region)
                """)
            .itemSqlParameterSourceProvider(item ->
                new MapSqlParameterSource()
                    .addValue("orderId", item.orderId())
                    .addValue("amountVnd", item.amountVnd())
                    .addValue("region", item.region()))
            .build();
    }

    @Bean
    public Step normalizeOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ListItemReader<RawOrder> orderReader,
            ItemProcessor<RawOrder, NormalizedOrder> orderProcessor,
            JdbcBatchItemWriter<NormalizedOrder> orderWriter) {

        return new StepBuilder("normalizeOrdersStep", jobRepository)
            .<RawOrder, NormalizedOrder>chunk(2, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .build();
    }
}
```

Chương trình sử dụng các thành phần chính của Spring Batch:

- `ListItemReader` dùng danh sách có sẵn để trình bày interface đọc. Nó phù hợp cho demo và **không phải một reader có checkpoint bền vững để restart production**. `@StepScope` cho mỗi step execution một instance reader thay vì tái sử dụng iterator đã chạy hết giữa những lượt thực thi.
- `ItemProcessor` viết bằng lambda vì quy tắc thuần túy, dễ kiểm thử. Nó không sửa dữ liệu đầu vào và trả `null` để lọc đơn có số tiền 0.
- `JdbcBatchItemWriter` tạo các câu lệnh batch với giá trị tham số an toàn; ví dụ dùng `MapSqlParameterSource` để ánh xạ rõ các accessor của Java record.
- `StepBuilder` ghép ba thành phần với `chunk(2, transactionManager)`. Step commit theo các chunk có tối đa 2 item được đọc theo chính sách cơ bản.
- DB transaction chỉ đảm bảo đúng khi writer dùng connection được quản lý tương thích với `PlatformTransactionManager` đang cấu hình; cả reader và writer không mặc nhiên chung transaction nếu dùng hai `DataSource` khác nhau.

**Kết quả dự kiến:** Đọc 4 item, lọc 1 item (`O-002`), ghi 3 item; tổng `amount_vnd` ở bảng đích là `150000 + 90000 + 40000 = 280000`. Chuẩn hóa mã vùng của `O-001` và `O-004` thành `VN`, `O-003` thành `US`. Nếu chạy lại job với cùng dữ liệu trên bảng đã có khóa chính và câu lệnh `INSERT` thuần túy, có thể phát sinh lỗi trùng khóa. Cần chính sách idempotency và restart rõ ràng.

### 4.3. Cùng bài toán với Java Collections và Stream API

Để đối chiếu, với dữ liệu nhỏ đang ở trong bộ nhớ, có thể dùng:

```java
List<NormalizedOrder> normalized = rawOrders.stream()
    .map(raw -> {
        BigDecimal amount = new BigDecimal(raw.amountText().trim());
        return new NormalizedOrder(
            raw.orderId().trim(),
            amount,
            raw.region().trim().toUpperCase(Locale.ROOT)
        );
    })
    .filter(order -> order.amountVnd().signum() > 0)
    .toList();
```

Đoạn này minh họa luồng `map → filter → collect`, giả định `rawOrders` đã tồn tại và các dữ liệu bắt buộc hợp lệ. Nó chưa định nghĩa cách ghi xuống đích, transaction, restart hay lỗi từng item. Nếu phải xử lý file hàng chục GB, tái chạy sau sự cố hoặc ghi DB theo chunk, mô hình Spring Batch hữu ích hơn. Với tập dữ liệu nhỏ và thao tác thuần Java, Stream API có thể là lựa chọn đơn giản.

## 5. Trạng thái, vòng đời và restart

Một số reader/writer cần lưu **vị trí đang xử lý**: số dòng CSV, trang DB, offset hoặc bản ghi cuối đã hoàn tất. Spring Batch có giao diện `ItemStream` để quản lý tài nguyên và checkpoint:

```java
public interface ItemStream {
    void open(ExecutionContext executionContext)
            throws ItemStreamException;
    void update(ExecutionContext executionContext)
            throws ItemStreamException;
    void close() throws ItemStreamException;
}
```

`ExecutionContext` là nơi các thành phần có thể lưu trạng thái cần cho một lần thực thi và restart. Khi framework điều phối chunk, nó gọi các hook mở, cập nhật và đóng của item stream phù hợp. Trong thiết kế restartable, chỉ nên ghi checkpoint đại diện cho phần dữ liệu đã được xử lý/commit an toàn, thay vì cập nhật trạng thái tùy ý ngay mỗi lần gọi `read()`.

Luồng đời sống đơn giản:

```mermaid
flowchart TD
    A["Khởi động Step"] --> B["ItemStream.open(context)"]
    B --> C["Đọc & xử lý chunk"]
    C --> D["Writer + cập nhật state + commit"]
    D --> E{"Hết dữ liệu?"}
    E -->|Chưa| C
    E -->|Rồi| F["ItemStream.close()"]
    D --> G["Lỗi"]
    G --> H["Rollback chunk / fail Step"]
    H --> I["Restart từ state bền vững nếu được hỗ trợ"]
```

**Những giới hạn cần nắm:**

- `ItemReader` không bắt buộc implement `ItemStream`. Không có trạng thái lưu bền vững thì reader tùy biến có thể không restart đúng vị trí.
- Một reader từ file/DB có thể hỗ trợ restart nhưng điều đó còn phụ thuộc cấu hình `saveState`, khóa context, metadata job và khả năng nguồn dữ liệu ổn định giữa hai lần chạy.
- Với dữ liệu DB thường xuyên bị thêm/xóa/sửa trong khi đang paging, hãy có snapshot hoặc tiêu chí phân trang ổn định; chỉ ghi "số trang hiện tại" có thể không đủ để tránh đọc lặp hoặc bỏ sót.
- Một số writer cần quản lý trạng thái output, ví dụ file writer có thể cần khôi phục vị trí ghi sau sự cố; một writer HTTP thông thường không thể tự rollback request đã gửi.
- Việc thực thi lại processor sau rollback/retry có thể xảy ra. Processor nên **deterministic** và hạn chế side effect. Đừng gửi email, trừ tiền hoặc cập nhật hệ thống khác ngay trong processor nếu chưa thiết kế idempotency và bảo đảm giao dịch phù hợp.

Checkpoint là công cụ để **giảm số phần cần làm lại**, không phải lời hứa mặc định về exactly-once end-to-end. Cần kết hợp với transaction, khóa dữ liệu và khả năng ghi lại an toàn.

## 6. Xử lý lỗi: filter, skip, retry và rollback

Một pipeline tốt cần phân biệt lỗi dữ liệu vĩnh viễn với lỗi hạ tầng có thể khôi phục.

| Tình huống | Ví dụ | Hướng xử lý hợp lý |
| --- | --- | --- |
| **Filter** | Đơn giá trị 0 được chủ động loại khỏi báo cáo | Processor trả `null`, tăng `filterCount` |
| **Validation error** | Số tiền âm / ngày sai định dạng | Ném ngoại lệ; có thể skip với giới hạn nếu nghiệp vụ cho phép |
| **Transient error** | DB mất kết nối tạm thời / timeout ngắn | Retry có giới hạn, backoff và timeout |
| **Writer error** | Vi phạm khóa chính, ràng buộc DB | Rollback chunk hoặc xử lý theo chính sách lỗi |
| **Infrastructure error** | Disk đầy, DB ngừng hoạt động | Dừng job, cảnh báo, khôi phục rồi restart |

### Cấu hình fault tolerance

Với Spring Batch 5, có thể bổ sung khả năng chịu lỗi ở step (ví dụ rút gọn):

```java
return new StepBuilder("normalizeOrdersStep", jobRepository)
    .<RawOrder, NormalizedOrder>chunk(100, transactionManager)
    .reader(orderReader)
    .processor(orderProcessor)
    .writer(orderWriter)
    .faultTolerant()
    .skip(BadInputException.class)
    .skipLimit(20)
    .retry(TransientDataAccessException.class)
    .retryLimit(3)
    .build();
```

Đoạn trên giả định đã định nghĩa `BadInputException` cho lỗi dữ liệu, import `TransientDataAccessException` từ Spring và các bean giống ví dụ trước; đây là ví dụ **thay thế phần cấu hình step**, không phải khai báo thêm một step trùng tên. Một lỗi `IllegalArgumentException` trong processor ở ví dụ chính sẽ **không** được skip bởi cấu hình chỉ liệt kê `BadInputException`; cần thống nhất loại ngoại lệ phát ra với chính sách skip.

Các điểm cần suy xét:

- `skipLimit(20)` là tổng ngân sách skip của step cho các lỗi được cấu hình, không phải 20 lỗi cho từng loại mặc định.
- `retryLimit(3)` là số lần thử tối đa theo chính sách retry; cần kiểm tra cách loại lỗi và giới hạn của step cụ thể trước khi dùng trong production.
- Retry có thể làm processor chạy lại, writer có thể được gọi lại trên những item trong chunk; vì vậy side effect phải có cơ chế chống ghi trùng.
- Khi ghi ra DB transactional, rollback thường đảo các lệnh SQL trong chunk hiện tại. Với việc ghi file, gửi HTTP hoặc gọi service ngoài, **không được giả định rollback của DB hoàn tác những side effect đó**.
- Skip không phải xóa lỗi: cần ghi số lượng, mã bản ghi, nguyên nhân và vị trí nguồn để có thể tái xử lý hoặc đưa vào khu vực quarantine/dead-letter.

### Một ví dụ cần phân biệt

Giả sử đọc 100 bản ghi, 6 bản ghi được filter vì giá trị bằng 0, 2 bản ghi sai số tiền được skip theo chính sách, 92 bản ghi được ghi thành công. Khi hoàn tất mà không có lỗi ngoài dự kiến:

```text
readCount   = 100
filterCount = 6
skipCount   = 2
writeCount  = 92
```

Đẳng thức `read = filter + skip + write` chỉ là cách đối soát dễ hiểu trong **pipeline một-đầu-vào/không-mở-rộng**, khi mỗi item hợp lệ được ghi đúng một lần và có thể bỏ qua các chi tiết vận hành. Với retry, rollback, writer xử lý side effect ngoài hệ thống, processor mở rộng thành nhiều đầu ra, hoặc trạng thái còn dang dở, cần xem các chỉ số thực tế và định nghĩa chính xác của từng counter thay vì dùng một công thức cho mọi trường hợp.

## 7. Phân biệt trạng thái của reader, processor và writer

Mỗi thành phần có những loại trạng thái khác nhau:

| Thành phần | Trạng thái thường gặp | Rủi ro khi chia sẻ sai |
| --- | --- | --- |
| Reader | Cursor, offset, trang, connection, vị trí file | Đọc trùng, bỏ sót, đọc lẫn giữa các thread |
| Processor | Bảng tra cứu, cache, bộ đếm, context quy tắc | Race condition, kết quả không ổn định |
| Writer | Buffer, file handle, transaction, kết nối DB | Ghi trùng, sai thứ tự, mất dữ liệu |

Một processor chỉ sử dụng tham số đầu vào và cấu hình bất biến thường dễ song song hóa hơn processor cập nhật biến mutable chung. Reader sử dụng cursor hoặc giữ offset **thường không an toàn thread** nếu không có thiết kế đồng bộ/chia partition rõ ràng. Nếu step dùng nhiều luồng, phải kiểm tra tính an toàn của từng reader/processor/writer, ranh giới transaction, thứ tự kết quả và hành vi restart.

Có các chiến lược mở rộng:

1. **Single-threaded chunk step:** Dễ dự đoán thứ tự và checkpoint; phù hợp để bắt đầu.
2. **Multi-threaded step:** Nhiều chunk/tác vụ có thể chạy đồng thời tùy cấu hình; cần kiểm tra thread safety và khả năng đọc/ghi theo thứ tự.
3. **Partitioning:** Chia dữ liệu thành các vùng không giao nhau, mỗi worker có reader và trạng thái độc lập, sau đó đối soát tổng.
4. **Remote chunking:** Manager gửi các chunk cần xử lý qua middleware đến worker, cần bảo đảm giao nhận và kiểm soát trùng lặp.

Không chỉ tăng số luồng rồi cho tất cả chia sẻ một `ResultSet` hoặc `Iterator` chưa đồng bộ. Khi thực hiện partition, khóa phân vùng và watermark/range phải tránh giao nhau, kể cả trong tình huống restart.

## 8. Chọn reader/writer phù hợp với nguồn và đích

| Nhu cầu | Reader / Writer gợi ý | Lưu ý thiết kế |
| --- | --- | --- |
| Đọc CSV lớn | `FlatFileItemReader` | Encoding, delimiter, header, schema, malformed row, restart |
| Đọc DB theo luồng kết quả | `JdbcCursorItemReader` | Kết nối dài, driver, fetch size, transaction |
| Đọc DB theo trang | `JdbcPagingItemReader` | Sort key ổn định, snapshot, checkpoint |
| Ghi DB theo lô | `JdbcBatchItemWriter` | Transaction, batch size, khóa duy nhất, upsert |
| Xuất file | `FlatFileItemWriter` | Ghi tạm, rename an toàn, append/restart, encoding |
| Gọi HTTP API | Reader/Writer tùy biến hoặc adapter thích hợp | Timeout, rate limit, semaphore, idempotency, backpressure |

Khi phải join dữ liệu:

- Với dữ liệu nhỏ, có thể nạp bảng tra cứu vào `Map<K,V>` bất biến rồi lookup trong processor.
- Với dữ liệu lớn, tránh gọi DB **một lần cho mỗi item** (*N+1 queries*) nếu có thể join/prefetch theo batch ở nguồn hoặc trong SQL.
- Với API bên ngoài, dùng cache, bulk endpoint và giới hạn concurrency/rate để không làm cạn tài nguyên.
- Với tổng hợp cần gom nhóm, không nên mặc định để mỗi processor cập nhật `HashMap` dùng chung; có thể tổng hợp cục bộ rồi reduce hoặc tổ chức step chuyên biệt.

Điều này liên kết trực tiếp các kiến thức về Java Collections, Stream API, join và aggregation với mô hình tổ chức pipeline bằng công cụ xử lý dữ liệu.

## 9. Kiểm chứng pipeline end-to-end

Kiểm thử không nên dừng ở chuyện "job chạy không lỗi". Hãy xác định **bất biến dữ liệu** và thử các tình huống lỗi có chủ đích.

### Kiểm thử mức thành phần

**Reader:** Với tập có 3 item, gọi `read()` liên tiếp phải trả đúng 3 item và sau đó `null`. Kiểm thử thêm malformed row, EOF và trường hợp kết nối bị cắt.

**Processor:** Với dữ liệu hợp lệ, so sánh chính xác trường đã chuẩn hóa; với số tiền 0, kỳ vọng `null`; với dữ liệu âm/sai định dạng, kỳ vọng ngoại lệ cụ thể. Một processor thuần túy phải cho cùng đầu ra với cùng đầu vào.

**Writer:** Ghi một chunk vào DB thử nghiệm, xác nhận số dòng, giá trị và transaction. Cố tình ghi trùng khóa, kiểm tra rollback và cách step báo lỗi.

### Kiểm thử step/job

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Nguồn rỗng | Step hoàn tất, writer không tạo dữ liệu giả |
| Chunk cuối ít hơn `chunkSize` | Tất cả item cuối vẫn được ghi |
| Một số item được filter | `readCount`, `filterCount`, `writeCount` có quan hệ hợp lý |
| Dữ liệu hỏng ở giữa file | Job xử lý theo đúng skip policy; không coi dòng lỗi là EOF |
| DB lỗi ở chunk thứ ba | Các chunk trước đã commit, chunk hiện tại rollback theo transaction |
| Restart sau lỗi | Đọc lại đúng phạm vi, không mất/ghi trùng dữ liệu |
| Retry do lỗi tạm thời | Giới hạn số lượt, không gây side effect trùng |
| Nguồn đổi trong lúc job chạy | Kết quả nhất quán theo snapshot/chính sách đã chọn |
| Tải lớn / nhiều partition | Không vượt memory, connection pool, rate limit và không trùng partition |

Đối với ví dụ đơn hàng, sau một lần chạy thành công phải có đúng 3 mã `O-001`, `O-003`, `O-004` và tổng 280.000 VND. Đối soát danh sách ID đã đọc với danh sách ID đã ghi giúp phát hiện thiếu/lặp, còn phép tính tổng phát hiện các lỗi biến đổi số tiền.

Với pipeline có nhiều step (chuẩn hóa → join → gom nhóm → tổng hợp), hãy lưu lại batch ID hoặc job parameter để truy nguyên dữ liệu đầu vào, phiên bản quy tắc và kết quả cuối; có thể dùng bảng staging và chuyển đổi trạng thái atomically khi phù hợp.

## 10. Hiệu năng, độ tin cậy và khả năng mở rộng

Các điểm cần đo khi đưa pipeline vào vận hành:

- **Throughput:** item/giây ở mỗi step, tổng thời gian job, số item/transaction.
- **I/O:** số connection đang dùng, thời gian lấy connection, latency và lỗi DB/API.
- **Memory:** kích thước item, kích thước chunk, hàng đợi, cache và áp lực GC.
- **Quality:** read/filter/write/skip counts, tỷ lệ lỗi, số bản ghi đối soát sai.
- **Recovery:** checkpoint gần nhất, số bản ghi phải chạy lại, thời gian restart.

Khuyến nghị triển khai:

1. Bắt đầu bằng step đơn luồng với chunk vừa phải (ví dụ 100 hoặc 500 item), đo rồi mới điều chỉnh.
2. Không cấu hình nhiều luồng trước khi biết reader/writer có thread-safe và nguồn/đích chịu được tải.
3. Đặt timeout, bounded queue, connection limit và rate limit cho lời gọi ngoài; Spring Batch không tự làm thay các giới hạn của API/DB.
4. Dùng unique key, transaction, upsert hoặc idempotency key cho sink có thể được ghi lại sau rollback/restart.
5. Khi cần nhiều máy, phân vùng dữ liệu theo khóa ổn định, theo dõi trạng thái từng partition và xác định chính sách duplicate/replay.

### Batch, streaming và xử lý phân tán

| Tiêu chí | Batch dùng Reader–Processor–Writer | Streaming liên tục | Phân tán nhiều worker |
| --- | --- | --- | --- |
| Đầu vào | Tập dữ liệu hữu hạn hoặc snapshot | Sự kiện tiếp diễn theo thời gian | Nhiều partition nguồn |
| Tiến độ | Chunk, commit, checkpoint của job | Offset, checkpoint, watermark tùy nền tảng | Tiến độ/checkpoint của từng partition |
| Kiểm soát tải | Chunk size, pool/queue, limiter | Backpressure, điều tiết tốc độ nguồn | Điều tiết theo worker và toàn cụm |
| Trạng thái | ExecutionContext và trạng thái step | Stateful operator/window nếu có | Trạng thái và phục hồi phân tán |
| Điểm khó | Restart, writer idempotent, lỗi một chunk | Out-of-order, late events, window, state | Chia việc, kết quả trùng/lệch, đồng bộ và lỗi node |

Ba interface trong bài cung cấp **cấu trúc xử lý item** rất rõ, nhưng không mặc nhiên bao gồm tất cả ngữ nghĩa của streaming/phân tán. Chọn công cụ cần bắt đầu từ đặc tính dữ liệu và yêu cầu nghiệp vụ thay vì chỉ nhìn vào mức song song có thể đạt.

## 11. Bài tập tự thực hành

**Bài 1 — Phân biệt filter và lỗi:** Tạo `ItemProcessor<RawOrder, NormalizedOrder>` với quy tắc đơn 0 VND được lọc, đơn âm ném `BadInputException` và đơn hợp lệ được giữ. Viết unit test cho ba trường hợp, giải thích khi nào cần skip thay vì dừng step.

**Bài 2 — Thay nguồn:** Thay `ListItemReader` trong ví dụ bằng `FlatFileItemReader` đọc CSV có các cột `order_id,amount_vnd,region`. Cấu hình header, tokenizer, mapper; thử file trống, dòng sai và file có 1.001 dòng với chunk 100.

**Bài 3 — Restart có kiểm chứng:** Chạy step với writer DB, gây lỗi ở chunk thứ ba rồi sửa nguyên nhân và restart cùng job instance theo cơ chế Spring Batch phù hợp. Kiểm tra khóa, số item đã commit và không có bản ghi trùng sau restart.

**Bài 4 — Chunk và hiệu năng:** Thử các chunk size 10, 100, 500 trên cùng dữ liệu, đo throughput, số commit, bộ nhớ và thời gian DB. Phân tích vì sao chunk lớn nhất không nhất thiết là tốt nhất.

**Bài 5 — Pipeline nhiều bước:** Từ bảng `normalized_orders`, tạo một step khác nhóm tổng tiền theo `region` và ghi bảng báo cáo. Đối soát tổng từ bảng nguồn, bảng chuẩn hóa và bảng báo cáo theo batch ID.

## Ghi nhớ

**ItemReader** chịu trách nhiệm lấy item và trả `null` khi **thật sự hết nguồn**; **ItemProcessor** chuẩn hóa, biến đổi hoặc trả `null` để **lọc có chủ đích**; **ItemWriter** nhận **chunk** để ghi dữ liệu. Một step batch ghép ba thành phần này với ranh giới transaction, checkpoint và chính sách lỗi để tạo pipeline có thể giám sát và phục hồi.

Đối với module **DATA_PROCESSING**, mô hình này giúp đưa logic Collections và Stream API vào quy trình xử lý batch có cấu trúc. Độ đúng của kết quả vẫn phụ thuộc vào kiểm chứng dữ liệu, lựa chọn ranh giới đọc/ghi, trạng thái restart, idempotency, giới hạn tải và cách xử lý thất bại ở từng thành phần.
