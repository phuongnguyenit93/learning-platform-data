# Phân biệt `parallelStream` với một công cụ xử lý phân tán

## 1. Cùng một bài toán, hai quy mô thực thi khác nhau

Trong module **DATA_PROCESSING**, người học xây dựng pipeline **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp** bằng Java Collections và Stream API, đồng thời phân biệt xử lý **batch**, **streaming** và **phân tán**. Một câu hỏi thiết kế thường gặp là: *“Tôi đã dùng `parallelStream()` để chạy nhiều lõi CPU; vậy có cần Apache Spark khi dữ liệu tăng lớn không?”*

Hai công nghệ đều có thể thực thi phép biến đổi dữ liệu song song, nhưng **phạm vi song song** và **cơ chế vận hành** khác nhau:

- **`parallelStream()`**: API song song của Java Stream trong **một tiến trình JVM**, chủ yếu tận dụng các lõi CPU trên **một máy**.
- **Apache Spark**: một hệ thống xử lý dữ liệu phân tán. Một ứng dụng Spark có thể được phân thành nhiều **partition**, giao cho các **executor** chạy trên **nhiều máy**; trong môi trường `local[*]`, Spark cũng có thể chạy chỉ trên một máy để phát triển và kiểm thử.

Bài này lấy **Apache Spark với Java RDD API** làm công cụ xử lý phân tán đại diện, nhằm so sánh trực tiếp với Java Stream API. Đây không phải khẳng định Spark là lựa chọn bắt buộc cho mọi pipeline lớn: cơ sở dữ liệu, engine SQL, hệ thống streaming hoặc công cụ khác cũng có thể phù hợp tùy yêu cầu.

**Mục tiêu học tập:**

1. Hiểu `parallelStream` song song hóa trong JVM như thế nào và giới hạn nằm ở đâu.
2. Hiểu các khái niệm Spark: driver, executor, partition, transformation, action, shuffle và khôi phục khi lỗi.
3. Viết hai phiên bản tổng hợp doanh thu theo khu vực và so sánh kết quả.
4. Phân tích chi phí I/O, bộ nhớ, truyền mạng, tính đúng đắn, xử lý lỗi và độ trễ.
5. Chọn cách thực thi cho batch, streaming và xử lý phân tán theo bằng chứng đo đạc.

## 2. `parallelStream()` hoạt động thế nào?

`parallelStream()` tạo một Java Stream có chế độ xử lý song song từ một `Collection`. Tương tự, một Stream thông thường có thể gọi `parallel()`. Nguồn dữ liệu được phân chia thành các phần nhỏ nếu có thể, các thao tác được chạy song song rồi kết quả được kết hợp lại bởi terminal operation.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> regions = Arrays.asList("HN", "HCM", "DN", "HN");

List<String> normalized = regions.parallelStream()
        .map(String::trim)
        .map(String::toUpperCase)
        .collect(Collectors.toList());
```

Trong đoạn trên:

- `parallelStream()` yêu cầu pipeline chạy ở chế độ song song khi có thể.
- Các bước `map` là **intermediate operations**, thường được đánh giá lười (*lazy*).
- `collect(...)` là **terminal operation** kích hoạt việc xử lý.
- Mọi phần tử và thread vẫn thuộc **cùng một ứng dụng JVM**, dùng chung heap và tài nguyên tiến trình.

Java Stream song song thường sử dụng các worker của `ForkJoinPool.commonPool()`; chi tiết thực thi phụ thuộc JDK, nguồn Stream và ngữ cảnh gọi. `parallelStream()` **không tự động tạo cụm máy, gửi phần tử qua mạng hay lưu checkpoint**.

```mermaid
flowchart TD
    A["Collection / nguồn Stream trong JVM"] --> B["Spliterator chia dữ liệu"]
    B --> W1["Worker CPU 1"]
    B --> W2["Worker CPU 2"]
    B --> W3["Worker CPU n"]
    W1 --> R["Terminal operation / kết hợp kết quả"]
    W2 --> R
    W3 --> R
    R --> O["Kết quả trong cùng JVM"]
```

**Điểm mạnh:** mã ngắn, gần cách viết Stream tuần tự; hữu ích với nhiều phép biến đổi thuần CPU trên dữ liệu đã nằm trong bộ nhớ. **Giới hạn:** công việc vẫn bị ràng buộc bởi CPU, RAM và vòng đời của một tiến trình. Nhiều thread không biến một heap 4 GB thành bộ nhớ của cả cụm máy.

## 3. Apache Spark phân phối công việc như thế nào?

Spark tổ chức một ứng dụng quanh các thành phần:

- **Driver**: tạo ứng dụng Spark, mô tả các phép biến đổi, lập lịch và điều phối việc chạy job.
- **Executor**: tiến trình thực thi các task trên các partition, giữ dữ liệu và kết quả trung gian theo cơ chế của Spark.
- **Partition**: đơn vị chia dữ liệu cho xử lý song song. Một tập dữ liệu phân tán thường gồm nhiều partition.
- **Transformation**: mô tả cách biến đổi dữ liệu như `map`, `filter`, `reduceByKey`. Với RDD, transformation thường **lazy**.
- **Action**: yêu cầu thực thi và trả/ghi kết quả, ví dụ `count()`, `collect()`, `collectAsMap()` hoặc `saveAsTextFile(...)`.
- **Shuffle**: sự phân phối lại dữ liệu giữa các partition, thường gồm truyền mạng, serialization và có thể đọc/ghi đĩa. Phép gộp theo khóa như `reduceByKey` thường cần shuffle.

```mermaid
flowchart TB
    D["Driver: mô tả job và lập lịch"] --> E1["Executor máy A"]
    D --> E2["Executor máy B"]
    D --> E3["Executor máy C"]
    I[("Nguồn dữ liệu phân tán")] --> P1["Partition 1"]
    I --> P2["Partition 2"]
    I --> P3["Partition 3"]
    P1 --> E1
    P2 --> E2
    P3 --> E3
    E1 --> S["Shuffle / gộp theo khóa"]
    E2 --> S
    E3 --> S
    S --> O["Kết quả phân tán hoặc dữ liệu nhỏ về driver"]
```

Một ứng dụng Spark thường được triển khai qua trình quản lý cụm như Spark Standalone, YARN hoặc Kubernetes; cấu hình cụ thể phụ thuộc môi trường. Khi chạy với `--master "local[*]"`, Spark mô phỏng luồng xử lý bằng các thread trên máy cục bộ; **chạy Spark local không chứng minh rằng công việc đã phân tán qua nhiều máy**.

Spark có khả năng **chạy lại các task bị lỗi** và với RDD có thể **tái tính toán partition từ lineage** trong nhiều trường hợp. Đây là cơ chế tăng khả năng chịu lỗi so với Java Stream đơn tiến trình, nhưng **không bảo đảm mọi job đều thành công, cũng không tự đảm bảo ghi dữ liệu chính xác một lần từ đầu đến cuối**. Hành vi thực tế còn phụ thuộc nguồn, sink, cấu hình retry, checkpoint và tác dụng phụ của task.

## 4. Bảng so sánh theo đặc tính kỹ thuật

| Tiêu chí | Java `parallelStream()` | Apache Spark |
| --- | --- | --- |
| **Phạm vi thực thi** | Các thread trong một JVM | Task trên nhiều executor; có thể trải trên nhiều máy |
| **Mục tiêu điển hình** | Tăng tốc tính toán trong bộ nhớ trên một máy | Xử lý batch lớn, phân tích và tổng hợp nhiều partition |
| **Dữ liệu đầu vào** | Collection, mảng, nguồn Java Stream | Hệ thống tệp phân tán, lưu trữ đối tượng, database, tập dữ liệu phân vùng |
| **Bộ nhớ** | Chủ yếu heap của một JVM | Bộ nhớ của nhiều executor; vẫn có giới hạn từng executor |
| **Lập lịch** | Cơ chế thực thi song song của Java Stream/ForkJoin | Spark driver lập lịch job, stage và task |
| **Trao đổi dữ liệu** | Dùng chung bộ nhớ trong tiến trình | Serialization, shuffle, truyền mạng hoặc đĩa giữa các partition |
| **Khôi phục khi lỗi** | Không có hệ thống retry/lineage phân tán tích hợp | Có retry task và lineage/checkpoint tùy API, cấu hình |
| **Chi phí khởi động** | Thấp khi đã có JVM và Collection | Có thêm chi phí tạo SparkContext, lập lịch, executor, shuffle |
| **Kết quả** | Thường trả về dữ liệu trong cùng JVM | Có thể lưu kết quả phân tán; thu về driver chỉ khi đủ nhỏ |
| **Trật tự phần tử** | Có thể giữ encounter order bằng một số terminal operation, nhưng thêm chi phí | Dữ liệu phân tán không nên mặc định có thứ tự toàn cục |
| **Xử lý liên tục/cửa sổ** | Không tự hỗ trợ watermark, state/checkpoint hay backpressure | Spark Structured Streaming có API và cơ chế cho trạng thái, window, checkpoint |
| **Độ phức tạp triển khai** | Thấp, dùng trực tiếp trong ứng dụng Java | Cao hơn: dependency, cấu hình, cluster, monitoring, nguồn/sink |

**Hai cách đều có thể chậm** nếu chọn sai. Với vài nghìn phần tử, chi phí chia nhỏ và gom lại của `parallelStream` có thể lớn hơn lợi ích. Với dữ liệu vừa trong RAM một máy, chi phí điều phối và shuffle của Spark có thể làm tổng thời gian tăng thay vì giảm.

## 5. Bài toán chung: tổng hợp doanh thu theo khu vực

Cho dữ liệu giao dịch dạng CSV:

```csv
region,amount
HN,120000
HCM,80000
HN,250000
DN,45000
HCM,70000
DN,5000
```

Yêu cầu nghiệp vụ:

1. Bỏ dòng tiêu đề và các dòng rỗng.
2. Chuẩn hóa khu vực: loại bỏ khoảng trắng và đổi thành chữ hoa.
3. Biến đổi chuỗi tiền thành số nguyên `long`.
4. Nhóm theo khu vực và cộng doanh thu.
5. Không để sai số âm thầm khi tổng vượt giới hạn của `long`.

Kết quả chuẩn cần thu được:

| Khu vực | Số bản ghi | Tổng doanh thu (VND) |
| --- | ---: | ---: |
| HN | 2 | 370.000 |
| HCM | 2 | 150.000 |
| DN | 2 | 50.000 |
| **Tổng** | **6** | **570.000** |

Phép tổng hợp chỉ đúng khi cùng quy tắc parse và cùng xử lý bản ghi lỗi; chạy song song hay phân tán **không tự cải thiện chất lượng dữ liệu đầu vào**.

## 6. Lời giải A: `parallelStream()` trên một JVM

Ví dụ Java 8+ sau dùng danh sách dòng CSV đã nằm trong bộ nhớ. Ta dùng `Collectors.groupingByConcurrent` để gộp các bản ghi từ Stream song song theo khu vực và `Collectors.reducing` cùng `Math.addExact` để cộng doanh thu có kiểm tra tràn số.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public final class ParallelSales {
    static final class Sale {
        final String region;
        final long amount;

        Sale(String region, long amount) {
            this.region = region;
            this.amount = amount;
        }
    }

    static Sale parse(String line) {
        String[] parts = line.split(",", -1);
        if (parts.length != 2 || parts[0].trim().isEmpty()) {
            throw new IllegalArgumentException("Dòng CSV không hợp lệ: " + line);
        }
        String region = parts[0].trim().toUpperCase(Locale.ROOT);
        long amount = Long.parseLong(parts[1].trim());
        return new Sale(region, amount);
    }

    public static void main(String[] args) {
        List<String> lines = Arrays.asList(
                "region,amount",
                "HN,120000", "HCM,80000",
                "HN,250000", "DN,45000",
                "HCM,70000", "DN,5000"
        );

        ConcurrentMap<String, Long> totalByRegion = lines.parallelStream()
                .map(String::trim)
                .filter(line -> !line.isEmpty())
                .filter(line -> !line.equalsIgnoreCase("region,amount"))
                .map(ParallelSales::parse)
                .collect(Collectors.groupingByConcurrent(
                        sale -> sale.region,
                        Collectors.reducing(
                                0L, sale -> sale.amount, Math::addExact)
                ));

        // TreeMap chỉ để hiển thị theo thứ tự khóa dễ kiểm tra.
        System.out.println(new TreeMap<>(totalByRegion));
        // {DN=50000, HCM=150000, HN=370000}
    }
}
```

### Giải thích và giới hạn

- Dữ liệu đầu vào đã có trong `List<String>`. Nếu lấy từ `Files.readAllLines(...)`, cả file phải được nạp vào RAM trước khi chạy phần tính toán; việc này không phù hợp với file quá lớn.
- `map` và `filter` biểu diễn **chuẩn hóa, lọc và biến đổi**. Các phép tính ở đây độc lập, không cần sửa trạng thái bên ngoài.
- `groupingByConcurrent(...)` dùng container tích lũy đồng thời. Kết quả là `ConcurrentMap<String, Long>`; thứ tự khóa không được bảo đảm nên dùng `TreeMap` khi in.
- `reducing(0L, mapper, Math::addExact)` phát hiện khi một bước cộng vượt giới hạn `long`. Đây là lựa chọn minh họa cho yêu cầu kiểm chứng; `summingLong` ngắn hơn nhưng không tự kiểm tra tràn số. Với số tiền có phần thập phân, cân nhắc mô hình phù hợp như `BigDecimal`.
- Không nên kết luận `groupingByConcurrent` luôn nhanh hơn `groupingBy`: với rất ít khóa và nhiều phần tử, việc nhiều thread tranh cùng khóa có thể trở thành nút thắt.

Nếu không có yêu cầu hiệu năng rõ ràng, có thể bắt đầu bằng `lines.stream()` rồi đo trước khi chuyển sang `lines.parallelStream()`. Với ít bản ghi, bản tuần tự thường đủ và dễ theo dõi hơn.

## 7. Lời giải B: Apache Spark với Java RDD API

Ví dụ sau sử dụng **Spark Java API**. Mã được viết để chạy qua `spark-submit` trên môi trường đã cài đặt Spark và thư viện tương thích. Driver đọc **đường dẫn dữ liệu do người chạy cung cấp**; trong cụm nhiều máy, đường dẫn cần truy cập được từ các executor (ví dụ đường dẫn HDFS hoặc object storage được cấu hình thích hợp).

```java
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

import org.apache.spark.SparkConf;
import org.apache.spark.api.java.JavaPairRDD;
import org.apache.spark.api.java.JavaRDD;
import org.apache.spark.api.java.JavaSparkContext;

import scala.Tuple2;

public final class DistributedSales {
    static Tuple2<String, Long> parse(String line) {
        String[] parts = line.split(",", -1);
        if (parts.length != 2 || parts[0].trim().isEmpty()) {
            throw new IllegalArgumentException("Dòng CSV không hợp lệ: " + line);
        }
        String region = parts[0].trim().toUpperCase(Locale.ROOT);
        long amount = Long.parseLong(parts[1].trim());
        return new Tuple2<>(region, amount);
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Cách dùng: DistributedSales <input-csv-uri>");
            return;
        }

        SparkConf config = new SparkConf().setAppName("SalesByRegion");
        JavaSparkContext context = new JavaSparkContext(config);
        try {
            JavaRDD<String> lines = context.textFile(args[0]);

            JavaPairRDD<String, Long> byRegion = lines
                    .map(String::trim)
                    .filter(line -> !line.isEmpty())
                    .filter(line -> !line.equalsIgnoreCase("region,amount"))
                    .mapToPair(DistributedSales::parse)
                    .reduceByKey((a, b) -> Math.addExact(a, b));

            // Chỉ thích hợp nếu số khóa khu vực đủ nhỏ để chứa trong driver.
            Map<String, Long> summary = byRegion.collectAsMap();
            System.out.println(new TreeMap<>(summary));
            // {DN=50000, HCM=150000, HN=370000}
        } finally {
            context.close();
        }
    }
}
```

**Cách chạy minh họa:** đóng gói class cùng cấu hình dependency Spark tương thích rồi chạy bằng công cụ Spark:

```bash
spark-submit --class DistributedSales --master "local[*]" \
  distributed-sales.jar data/sales.csv
```

Chế độ `local[*]` dùng máy cục bộ để thử pipeline. Khi triển khai thật, chọn cluster manager phù hợp và sử dụng URI dữ liệu chung mà các executor đọc được. Đường dẫn `data/sales.csv` chỉ là ví dụ đối với chế độ local.

### Vì sao phiên bản Spark có thể phân tán?

1. `context.textFile(...)` tạo một RDD các dòng từ nguồn dữ liệu, Spark chia chúng thành partition.
2. `map` và `filter` chỉ mô tả các transformation, có thể thực thi trên nhiều executor.
3. `mapToPair` tạo các cặp `(khu vực, doanh thu)`.
4. `reduceByKey` gộp các giá trị cùng khóa. Spark có thể gộp cục bộ trên từng partition rồi thực hiện **shuffle** để đưa dữ liệu của cùng khóa về các task tổng hợp phù hợp.
5. `collectAsMap` là action kích hoạt job và chuyển kết quả map **về driver**.

Nếu có hàng triệu khóa nhóm, `collectAsMap` có thể làm hết bộ nhớ driver. Khi đó nên **ghi kết quả theo partition ra kho dữ liệu** thay vì thu hết về một `Map` trên driver, ví dụ xây đường ghi kết quả bằng RDD/DataFrame và sink phù hợp.

Trong Spark, `reduceByKey` có cơ chế gộp theo khóa và shuffle. Nó không hoàn toàn tương đương với việc gọi một `HashMap.merge` trong JVM; chi phí mạng và serialization có thể lớn. Đổi lại, dữ liệu có thể được xử lý với dung lượng tổng vượt giới hạn một máy.

## 8. Hai pipeline đi qua những bước nào?

```mermaid
flowchart LR
    subgraph JVM["parallelStream - một JVM"]
        A1["List<Sale> trong heap"] --> A2["Chia việc giữa thread"]
        A2 --> A3["filter / map"]
        A3 --> A4["Collector trong JVM"]
    end
    subgraph SPARK["Spark - nhiều partition / executor"]
        B1["Nguồn dữ liệu chung"] --> B2["Nhiều partition"]
        B2 --> B3["filter / map trên executor"]
        B3 --> B4["shuffle, reduceByKey"]
        B4 --> B5["Lưu kết quả hoặc thu về driver"]
    end
```

Điểm cần phân biệt:

- Trong `parallelStream`, việc chia nhỏ thường dựa trên `Spliterator` của nguồn Java; dữ liệu, bộ nhớ và kết quả thuộc một JVM.
- Trong Spark, dữ liệu đã hoặc có thể được chia thành partition; task chạy trên executor, có thể ở máy khác. Các bước **wide transformation** như `reduceByKey` có thể tạo ranh giới stage do phải shuffle.
- Spark cần lập lịch, truyền dữ liệu và quản lý bộ nhớ ở nhiều tiến trình; các chi phí này không xuất hiện theo cùng cách trong `parallelStream`.
- Cả hai đều cần thiết kế hàm biến đổi **thuần**, tránh phụ thuộc vào thứ tự chạy hoặc tác dụng phụ.

Đặc biệt, `parallelStream` chạy nhiều thread **không phải** là xử lý phân tán. Tương tự, chạy Spark ở chế độ `local[*]` **không phải** bằng chứng ứng dụng đang sử dụng nhiều máy.

## 9. Khác biệt quan trọng về lỗi và tính nhất quán

### 9.1. Lỗi trong một JVM

Ở `parallelStream`, nếu một phần tử gây `NumberFormatException` hoặc logic biến đổi ném ngoại lệ, terminal operation có thể thất bại. Java Stream không có cơ chế checkpoint/lineage phân tán để tự chạy lại phần dữ liệu lỗi. Ứng dụng phải xác định chính sách: từ chối batch, ghi các bản ghi lỗi, tiếp tục sau khi xác thực, hay chạy lại toàn bộ.

### 9.2. Lỗi trong Spark

Spark có thể thử lại task thất bại và tái dựng partition từ lineage. Tuy nhiên:

- Bản ghi hỏng một cách **xác định** vẫn có thể làm task thất bại lặp lại; retry không biến dữ liệu sai thành đúng.
- Nếu một task gọi API bên ngoài hoặc ghi dữ liệu có **tác dụng phụ**, việc chạy lại task có thể lặp tác dụng phụ. Không mặc nhiên coi các side effect như gửi email, ghi DB hay cộng số dư là *exactly once*.
- Trạng thái và checkpoint của **Structured Streaming** có quy tắc riêng; bảo đảm đầu cuối phụ thuộc source, sink, cấu hình và cách xử lý trùng lặp.
- Lỗi ở driver, thiếu tài nguyên, lỗi quyền truy cập dữ liệu hoặc hỏng môi trường có thể khiến cả job thất bại.

**Quy tắc thực hành:** hàm `map` / `filter` / `reduceByKey` nên không phụ thuộc vào trạng thái biến đổi bên ngoài. Khi ghi kết quả, cần thiết kế retry, idempotency và khóa bản ghi thích hợp theo nghiệp vụ.

### 9.3. Thứ tự và tính xác định của tổng hợp

Thực thi song song có thể thay đổi **thứ tự xử lý**. Trong ví dụ doanh thu, phép cộng số nguyên không tràn là kết hợp được, nên kết quả hợp lệ không phụ thuộc vào việc gộp HN trước hay sau. Với số thực dấu phẩy động, việc đổi thứ tự cộng có thể sinh sai khác làm tròn. Với phép gộp không có tính kết hợp, chẳng hạn trừ hoặc nối chuỗi theo thứ tự không xác định, kết quả có thể thay đổi.

Không dùng kết quả `Map.toString()` mặc định để suy ra thứ tự nhóm. Nếu kết quả cuối cần thứ tự hiển thị, hãy sắp xếp ở bước xuất báo cáo; với Spark, muốn thứ tự toàn cục thì phải trả chi phí cho cơ chế sắp xếp phân tán hoặc chỉ sắp xếp sau khi đã thu một kết quả nhỏ về driver.

## 10. Khi nào công cụ phân tán có thể chậm hơn?

“Phân tán” không đồng nghĩa “nhanh hơn” trong mọi tình huống. Xét các chi phí:

| Tình huống | Hệ quả | Hướng cân nhắc |
| --- | --- | --- |
| Dữ liệu nhỏ, tính toán đơn giản | Chi phí tạo job Spark, lập lịch và truyền dữ liệu có thể lấn át công việc | Ưu tiên Stream tuần tự hoặc `parallelStream` nếu đo được lợi ích |
| Dữ liệu lớn hơn RAM một máy | Java Stream trên dữ liệu đã nạp hết có thể cạn heap | Cân nhắc Spark, batch từng khối hoặc công cụ ngoài bộ nhớ tùy bài toán |
| Nhóm theo rất ít khóa nhưng cực nhiều bản ghi | Tranh chấp cập nhật trong JVM; shuffle và skew trong Spark | Đo và chọn chiến lược gộp, partition, kết hợp cục bộ |
| Join dữ liệu lớn theo khóa | Lượng dữ liệu trao đổi qua mạng có thể rất cao | Chọn partition, broadcast join khi phù hợp, theo dõi shuffle và skew |
| Dữ liệu lệch khóa (*data skew*) | Một vài partition xử lý lâu hơn phần còn lại | Phân tích phân bố khóa và điều chỉnh cách phân vùng/tổng hợp |
| Dữ liệu từ API có rate limit | Nhiều worker dễ vượt giới hạn nguồn | Giới hạn số request đồng thời, retry có backoff, điều tiết tải |
| Cần kết quả nhanh cho từng sự kiện | Batch Spark không phù hợp nếu yêu cầu độ trễ rất thấp | Xem xét Structured Streaming hoặc engine streaming chuyên dụng |

**Một lưu ý về CPU và I/O:** `parallelStream` thường phù hợp hơn với thao tác tính toán trên dữ liệu sẵn trong RAM. Chạy nhiều lời gọi I/O blocking trong common pool có thể làm chiếm worker và ảnh hưởng các tác vụ khác. Với Java bất đồng bộ, dùng executor tường minh và giới hạn concurrent I/O khi cần; đối với Spark, cấu hình số partition/task song song và giới hạn nguồn dữ liệu ngoài.

## 11. Batch, streaming, trạng thái và cửa sổ thời gian

Yêu cầu xử lý quyết định nhiều hơn tên công nghệ:

### Batch hữu hạn

Nếu có danh sách vài chục nghìn giao dịch đã nạp trong bộ nhớ và mỗi giao dịch cần kiểm tra CPU nặng, Java Stream tuần tự hoặc `parallelStream` là lựa chọn dễ triển khai. Nếu nguồn là tập dữ liệu rất lớn được phân vùng trên kho dữ liệu chung, Spark batch sẽ có lợi thế về tổ chức xử lý đa máy, đọc/ghi phân tán và khôi phục task.

### Streaming liên tục

`parallelStream` **không tự cung cấp** event-time window, watermark, checkpoint trạng thái, chính sách xử lý sự kiện trễ hay backpressure. Để tự xây pipeline streaming trong Java, phải bổ sung hạ tầng quản lý các yếu tố đó.

**Spark Structured Streaming** hỗ trợ xử lý dòng dữ liệu ở mức cao hơn RDD API, gồm các phép tổng hợp và window có trạng thái, checkpoint và nhiều nguồn/sink tích hợp. Các bảo đảm về độ trễ và chính xác phụ thuộc chế độ xử lý cùng cấu hình. Không nên hiểu mọi cấu hình Spark Streaming đều bảo đảm *exactly once* tới mọi đích ghi dữ liệu.

### Join và trạng thái phân tán

Một phép join lớn có thể cần đưa các bản ghi cùng khóa về chung vị trí xử lý; với Spark, điều này có thể gây shuffle. Trong streaming, khi hai nguồn tới khác thời điểm, cần quyết định **giữ trạng thái join bao lâu**, xử lý sự kiện trễ thế nào và khi nào được loại trạng thái cũ. Các nhu cầu này vượt xa khả năng cơ bản của `parallelStream`.

## 12. Kiểm chứng kết quả giữa hai cách thực thi

Hai chương trình ở phần 6 và 7 phải tạo ra cùng một map logic:

```text
DN  ->  50000
HCM -> 150000
HN  -> 370000
Tổng -> 570000
```

Để kiểm chứng chặt chẽ hơn, áp dụng cùng bộ dữ liệu và cùng quy tắc nghiệp vụ cho cả hai:

1. **Đường chuẩn tuần tự:** tính tổng bằng vòng lặp hoặc `stream()` tuần tự trên tập dữ liệu nhỏ, đối chiếu với hai cách song song.
2. **Chuẩn hóa:** thử khóa `"hn"`, `" HN "` và `"HN"` để chắc chắn chúng thuộc cùng nhóm.
3. **Dữ liệu lỗi:** thử số không hợp lệ, dòng thiếu cột, dòng rỗng, header xuất hiện ngoài vị trí dự kiến; thống nhất chính sách báo lỗi hoặc loại bỏ.
4. **Ranh giới số:** kiểm tra trường hợp tổng có nguy cơ tràn `long`; dùng biểu diễn số học hoặc phép cộng đáp ứng yêu cầu.
5. **Tính xác định:** thay đổi số thread Java, số partition Spark và thứ tự dòng, rồi kiểm tra map theo giá trị thay vì thứ tự in.
6. **Kiểm chứng đầy đủ:** so sánh số bản ghi hợp lệ, số bản ghi bị loại, tổng số tiền và danh sách file/partition thất bại.
7. **Chạy lại:** mô phỏng lỗi một phần và kiểm tra đầu ra có bị thiếu hoặc trùng khi retry, nhất là với tác vụ ghi hệ thống ngoài.

Chỉ so sánh tốc độ khi **kết quả nghiệp vụ tương đương**. Một công cụ xử lý nhanh nhưng bỏ mất bản ghi hoặc cộng trùng sau retry không đạt mục tiêu pipeline.

### Đo hiệu năng có ý nghĩa

Giữ cùng dữ liệu và tài nguyên so sánh trong từng phép thử; làm nóng JVM khi cần, đo nhiều lần và chú ý cache:

| Chỉ số | `parallelStream` | Spark |
| --- | --- | --- |
| Throughput | Bản ghi/giây trong tiến trình | Bản ghi/giây toàn job hoặc toàn cụm |
| Thời gian | Đọc nguồn, xử lý, gom kết quả | Khởi động, đọc nguồn, stage, shuffle, ghi đích |
| Tài nguyên | CPU, heap, GC, common pool | CPU/RAM executor, task, shuffle read/write, network |
| Nút thắt | Cạnh tranh khóa, tác vụ blocking, GC | Skew, shuffle, partition quá lớn/nhỏ, giới hạn nguồn |
| Chất lượng | Bản ghi lỗi, kết quả tổng hợp | Bản ghi lỗi, retry, kết quả tổng hợp, checkpoint nếu cần |

Việc tăng partition không vô hạn: quá ít partition làm mất khả năng song song, quá nhiều partition tạo thêm task và chi phí lập lịch. Tương tự, tăng thread Java quá số lõi không tự giúp công việc thiên về CPU chạy nhanh hơn.

## 13. Quy tắc chọn công cụ cho pipeline DATA_PROCESSING

| Câu hỏi quyết định | Hướng lựa chọn |
| --- | --- |
| Dữ liệu vừa RAM và CPU của một máy, logic đơn giản? | Ưu tiên Java Stream tuần tự, đo rồi mới dùng `parallelStream` |
| Dữ liệu nằm trên một máy nhưng quá lớn để nạp hết? | Xem cách đọc theo khối, external aggregation, hoặc engine phân tán nếu đáng chi phí vận hành |
| Khối lượng tính toán/bộ nhớ vượt khả năng một JVM? | Xem xét Apache Spark hoặc nền tảng phân tán tương ứng |
| Nguồn và đích chủ yếu là DB, bài toán chỉ là SQL tổng hợp? | Kiểm tra khả năng đẩy phép tính xuống DB trước khi di chuyển dữ liệu |
| Có nhiều phép join, nhóm theo khóa và đọc/ghi partition lớn? | Spark có hệ sinh thái xử lý phân tán; cần đánh giá shuffle, skew và cấu trúc dữ liệu |
| Nguồn sự kiện liên tục, cần window/state/watermark? | Đánh giá Structured Streaming hoặc engine streaming chuyên dụng |
| Có yêu cầu rất chặt về độ trễ, duplicate và ghi ngoài hệ thống? | Thiết kế SLA, retry/idempotency, giới hạn tài nguyên và chọn engine theo mô hình thực tế |

Một quy trình ra quyết định có thể áp dụng:

1. **Xác định nghiệp vụ:** lọc, chuẩn hóa, tổng hợp, join hay thống kê trạng thái qua thời gian?
2. **Xác định kích thước dữ liệu:** tổng dung lượng, tốc độ đến, số khóa phân biệt, phân bố khóa và nơi lưu dữ liệu.
3. **Xác định mục tiêu:** batch hay streaming, throughput, độ trễ, tính nhất quán và khả năng phục hồi.
4. **Tạo baseline đơn giản:** chạy một luồng Java, đo, rồi thử `parallelStream` khi công việc thực sự thiên về CPU.
5. **Ước lượng chi phí phân tán:** số partition, shuffle, network, yêu cầu quản trị, monitoring và dữ liệu đầu ra.
6. **Đo trên dữ liệu đại diện:** so sánh cả thời gian và kết quả đúng trước khi chọn giải pháp.

**Ghi nhớ:** `parallelStream` là **song song trong một JVM**; Apache Spark có thể **phân tán dữ liệu và công việc trên nhiều executor/máy**. Sự khác biệt nằm ở mô hình thực thi, quản lý dữ liệu, lỗi và tài nguyên — không chỉ ở số thread chạy cùng lúc. Chọn công cụ theo quy mô, loại nguồn dữ liệu, mức chấp nhận độ trễ và khả năng kiểm chứng kết quả.
