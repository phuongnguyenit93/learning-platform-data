# Đo độ trễ và thông lượng với dữ liệu cùng tải truy cập thực tế

Hiệu năng của ứng dụng Spring Data KeyValue không thể được đánh giá chỉ bằng một lần gọi `findById` trên vài entity mẫu. Độ trễ và thông lượng phụ thuộc vào kích thước keyspace, kích thước object, phân bố khóa, tỷ lệ đọc/ghi, độ chọn lọc của query, số luồng truy cập và adapter đang dùng. Một phép đo có ích cần mô phỏng dữ liệu và tải gần với cách ứng dụng thực sự hoạt động.

Trong `SPRING_DATA_KEY_VALUE`, entity được ánh xạ vào keyspace và được thao tác qua `KeyValueTemplate` hoặc repository. Với Map adapter, dữ liệu nằm trong bộ nhớ của tiến trình; truy vấn theo ID, quét theo thuộc tính, sắp xếp và cập nhật có chi phí khác nhau. Kết quả benchmark của Map adapter cũng không đại diện trực tiếp cho adapter kết nối một store bên ngoài.

## 1. Hai chỉ số cần đo: latency và throughput

**Latency (độ trễ)** là thời gian một thao tác hoàn tất. Có thể đo theo microsecond hoặc millisecond. Không chỉ nhìn giá trị trung bình; cần quan sát phân bố độ trễ:

- **p50:** một nửa thao tác hoàn tất trong thời gian này hoặc nhanh hơn.
- **p95:** 95% thao tác hoàn tất trong thời gian này hoặc nhanh hơn.
- **p99:** 99% thao tác hoàn tất trong thời gian này hoặc nhanh hơn.
- **Max:** độ trễ lớn nhất được ghi nhận trong khoảng đo; nhạy với outlier và thời gian đo.

**Throughput (thông lượng)** là số thao tác hoàn tất trong một đơn vị thời gian, thường là operations/second (ops/s) hoặc requests/second (req/s). Throughput cao không đồng nghĩa mọi request đều nhanh: hệ thống có thể xử lý nhiều request mỗi giây nhưng một nhóm request vẫn có p99 cao.

| Chỉ số | Câu hỏi trả lời | Cách đọc |
|---|---|---|
| p50 latency | Trải nghiệm điển hình nhanh đến đâu? | Đại diện phần giữa của phân bố |
| p95 latency | Nhóm request chậm hơn thường gặp ra sao? | Hữu ích cho SLO của phần lớn request |
| p99 latency | Đuôi độ trễ có vấn đề không? | Phát hiện pause GC, tranh chấp hoặc tải nền |
| Throughput | Hệ thống hoàn tất bao nhiêu thao tác mỗi giây? | So sánh năng lực xử lý ở cùng workload |
| Error rate | Bao nhiêu thao tác thất bại? | Không được bỏ qua khi throughput tăng |
| Heap / allocation / GC | Chi phí bộ nhớ và thu gom rác ra sao? | Giải thích latency tăng khi tải kéo dài |

Không so sánh hai cấu hình chỉ bằng throughput nếu tỷ lệ lỗi, số kết quả trả về hoặc workload khác nhau. Cũng không so sánh p99 khi số mẫu quá ít; percentile ở đuôi cần đủ số lượng thao tác để có ý nghĩa.

## 2. Thiết kế dữ liệu gần với thực tế

Benchmark với mười entity nhỏ thường chỉ đo chi phí tối thiểu. Dữ liệu thử nghiệm nên phản ánh những đặc điểm có ảnh hưởng đến đường truy cập:

| Đặc điểm dữ liệu | Câu hỏi cần đặt ra |
|---|---|
| Số entity trong keyspace | Ứng dụng thường có 1 nghìn, 100 nghìn hay nhiều triệu entity? |
| Kích thước entity | Có bao nhiêu property, chuỗi dài bao nhiêu, object lồng nhau sâu đến đâu? |
| Phân bố key | Khóa phân bố đều hay có nhóm key nóng được truy cập thường xuyên? |
| Phân bố thuộc tính | Category/trạng thái có đồng đều hay một vài giá trị chiếm phần lớn dữ liệu? |
| Tỷ lệ query match | Một truy vấn trả về 1 entity, 1% keyspace hay gần như toàn bộ keyspace? |
| Tỷ lệ đọc/ghi | Workload là 95% đọc, 5% ghi hay có nhiều cập nhật/xóa? |
| Mức thay đổi dữ liệu | Dữ liệu ổn định hay liên tục thêm, sửa và xóa? |
| Working set | Phần dữ liệu thường truy cập có nằm gọn trong heap không? |

Ví dụ, nếu production thường tìm sản phẩm theo category và mỗi category có khoảng 5% tổng số sản phẩm, benchmark chỉ dùng một category có một kết quả sẽ đánh giá thấp chi phí lọc và materialize kết quả. Nếu người dùng thường xuyên xem một nhóm sản phẩm phổ biến, phân bố truy cập đồng đều cũng không mô phỏng được key nóng.

Nên chuẩn bị ít nhất ba cỡ dữ liệu: nhỏ để kiểm tra baseline, trung bình gần môi trường staging và lớn gần mức dự kiến khi vận hành. Với mỗi cỡ, giữ nguyên cấu trúc entity và phân bố thuộc tính. Ghi rõ cách tạo dữ liệu để có thể lặp lại cùng một benchmark.

## 3. Mô hình hóa tải truy cập

Tải thực tế thường là hỗn hợp nhiều thao tác. Ví dụ một service quản lý sản phẩm có thể có workload:

| Loại thao tác | Tỷ lệ ví dụ | Mục đích |
|---|---:|---|
| Tra cứu theo ID | 60% | Đọc một entity đã biết khóa |
| Tìm theo category | 20% | Lọc một nhóm entity theo thuộc tính |
| Cập nhật entity | 15% | Đọc/sửa/lưu hoặc ghi đè entity hiện có |
| Tạo/xóa entity | 5% | Thay đổi kích thước keyspace |

Các tỷ lệ này chỉ là ví dụ. Hãy lấy tỷ lệ từ access log, metric hoặc hành vi nghiệp vụ thật nếu có. Cần ghi rõ thao tác được tính là một operation: ví dụ “cập nhật” gồm một lần `findById`, thay đổi property và một lần `save`, hay chỉ đo riêng `save`.

Đối với mỗi loại query, cần xác định:

1. Tham số có phân bố như thế nào? Giá trị ngẫu nhiên, tuần tự hay tập trung vào một số key nóng?
2. Kết quả thường có bao nhiêu entity?
3. Có sort, paging hoặc mapping sang DTO không?
4. Có thực hiện thêm xử lý nghiệp vụ sau khi đọc không?
5. Các request chạy đồng thời ở mức nào?

Đừng benchmark riêng một thao tác rẻ rồi suy ra toàn bộ endpoint sẽ có cùng latency. Endpoint có thể bao gồm validation, mapping, serialization, logging và các bước gọi service khác.

## 4. Phân biệt microbenchmark và load test

Hai loại kiểm thử trả lời hai câu hỏi khác nhau:

| Loại kiểm thử | Công cụ phù hợp | Dùng để trả lời |
|---|---|---|
| Microbenchmark trong JVM | JMH | Chi phí một method/repository operation dưới điều kiện được kiểm soát |
| Load test ở cấp API | Gatling, k6 hoặc công cụ tương đương | Ứng dụng xử lý request thực tế ra sao khi có tải đồng thời |
| Profiling | Java Flight Recorder (JFR), async-profiler | CPU, allocation, GC và điểm nóng trong code |
| Quan sát khi chạy | Micrometer/Actuator và hệ thống metrics | Hành vi theo thời gian trong môi trường vận hành |

JMH giúp kiểm soát warm-up, fork và đo lặp lại trong JVM. Load test đưa request qua HTTP server, thread pool, serialization, network và các tầng ứng dụng. Không dùng kết quả JMH để thay thế load test cho endpoint.

## 5. Chuẩn bị benchmark bằng JMH

Thêm JMH core và annotation processor vào cấu hình benchmark của dự án. Annotation processor tạo metadata để JMH phát hiện benchmark method. Nên đặt benchmark trong source set hoặc module riêng để dependency benchmark không đi vào artifact production.

Một cấu hình JMH thường cần:

```java
@BenchmarkMode(Mode.SampleTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
```

- `SampleTime` lấy mẫu thời gian thực hiện để phân tích phân bố latency.
- `Throughput` đo số operation hoàn tất trong một đơn vị thời gian.
- `Warmup` cho JVM thời gian nạp class, JIT compile và ổn định đường chạy.
- `Measurement` xác định các vòng đo được dùng cho kết quả.
- `Fork` chạy các JVM process riêng để giảm ảnh hưởng của trạng thái JVM từ lần benchmark khác.

Thông số trên là điểm bắt đầu, không phải bộ giá trị đúng cho mọi ứng dụng. Benchmark dài hơn khi workload có GC hoặc trạng thái bộ nhớ cần thời gian mới ổn định. Với kết quả quan trọng, chạy lại nhiều lần và báo cáo cả cấu hình JVM lẫn máy thử nghiệm.

## 6. Ví dụ benchmark repository trên Map adapter

Giả sử có entity `Product` với `@Id`, `category`, `name` và `price`, cùng repository:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;
    private String category;
    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String category, String name, long price) {
        this.id = id;
        this.category = category;
        this.name = name;
        this.price = price;
    }

    public String getId() { return id; }
    public String getCategory() { return category; }
    public String getName() { return name; }
    public long getPrice() { return price; }
}
```

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Cấu hình Map repositories trong một class cấu hình benchmark:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.product.repository")
public class BenchmarkConfiguration {
}
```

JMH benchmark khởi tạo Spring context và nạp dữ liệu một lần ở `Level.Trial`, không tính thời gian seed vào mỗi operation:

```java
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.TearDown;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.infra.Blackhole;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

@State(Scope.Benchmark)
@BenchmarkMode(Mode.SampleTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ProductRepositoryBenchmark {

    @Param({"1000", "100000"})
    public int datasetSize;

    private AnnotationConfigApplicationContext context;
    private ProductRepository repository;

    @Setup(Level.Trial)
    public void setUp() {
        context = new AnnotationConfigApplicationContext(
                BenchmarkConfiguration.class
        );
        repository = context.getBean(ProductRepository.class);

        for (int i = 0; i < datasetSize; i++) {
            String category = "category-%02d".formatted(i % 20);
            repository.save(new Product(
                    "p-" + i,
                    category,
                    "Product " + i,
                    1000L + (i % 50000)
            ));
        }
    }

    @Benchmark
    public Product findById() {
        int index = ThreadLocalRandom.current().nextInt(datasetSize);
        return repository.findById("p-" + index).orElse(null);
    }

    @Benchmark
    public void findByCategory(Blackhole blackhole) {
        List<Product> matches = repository.findByCategory("category-03");
        matches.forEach(blackhole::consume);
    }

    @TearDown(Level.Trial)
    public void tearDown() {
        if (context != null) {
            context.close();
        }
    }
}
```

Ví dụ minh họa hai đường đọc: tra cứu theo ID và lọc theo category. `@State(Scope.Benchmark)` chia sẻ repository và keyspace cho các benchmark thread trong cùng fork. `@Param` chạy với hai kích thước dữ liệu. JMH tiêu thụ giá trị trả về của `findById`; benchmark danh sách dùng `Blackhole` để tiêu thụ từng phần tử thay vì chỉ tạo collection rồi bỏ qua nội dung.

`ThreadLocalRandom` được gọi trong vùng đo để mô phỏng khóa được chọn ngẫu nhiên; chi phí chọn khóa vì vậy cũng nằm trong latency. Nếu cần cô lập chi phí repository hơn nữa, hãy tạo sẵn một trace ID trong `@Setup` rồi duyệt trace bằng cursor riêng cho từng benchmark thread. Chọn cách nào cũng được, miễn là ghi rõ phân bố truy cập đang mô phỏng.

Đoạn code dùng `String.formatted`, cần Java 15 trở lên. Nếu dự án dùng Java thấp hơn, thay bằng `String.format(Locale.ROOT, "category-%02d", i % 20)`. Đảm bảo package scan chứa đúng repository interface và benchmark được chạy trong module có JMH annotation processor.

Có thể chạy phép đo latency và throughput riêng với cùng benchmark class:

```text
java -jar target/benchmarks.jar ProductRepositoryBenchmark -t 1 -bm sample -tu us
java -jar target/benchmarks.jar ProductRepositoryBenchmark -t 8 -bm thrpt -tu s
```

Lệnh đầu lấy mẫu thời gian theo microsecond; lệnh thứ hai đo throughput theo operations/second với tám thread. Chạy thêm các mức `-t` khác trong những lần riêng và giữ nguyên dataset, fork, warm-up cùng measurement để so sánh.

Đây là benchmark đọc trên tập dữ liệu được nạp trước. Khi đo ghi, hãy tạo benchmark riêng với ID duy nhất cho insert hoặc ID đã seed cho update. Không để nhiều thread cùng sửa một object mutable nếu mục tiêu là đo chi phí store; việc tranh chấp object sẽ làm thay đổi workload. Ghi rõ `save` đang đo insert, update hay upsert theo semantics của adapter.

## 7. Warm-up, fork và tách setup khỏi phép đo

Một benchmark JVM có thể cho kết quả sai lệch nếu đo ngay lần gọi đầu:

- Class loading và linking có thể xảy ra trong lần đầu.
- JIT compiler có thể biên dịch lại code khi benchmark đang chạy.
- Map và entity có thể chưa được nạp hoặc chưa đạt working set thực tế.
- GC có thể chưa xuất hiện trong vòng đo ngắn nhưng lại chi phối khi chạy lâu.

Đặt khởi tạo Spring context, seed dữ liệu và tạo cấu trúc test ở `@Setup(Level.Trial)`. Chỉ đặt thao tác cần đo trong `@Benchmark`. Không seed lại toàn bộ Map trong mỗi invocation nếu production không làm như vậy.

Fork riêng giúp giảm nhiễu do profiling hoặc benchmark trước đó. Nếu benchmark phụ thuộc kích thước dữ liệu, chạy mỗi giá trị `@Param` qua warm-up và measurement tương ứng. Đừng dùng một fork duy nhất để kết luận khi kết quả biến động đáng kể.

## 8. Đo tải đồng thời và tranh chấp

Sau baseline một thread, tăng số benchmark thread theo từng mức, ví dụ 1, 2, 4, 8 và 16. Quan sát:

- Throughput có tăng gần tương ứng với số thread hay bắt đầu bão hòa?
- p95/p99 latency tăng từ mức concurrency nào?
- CPU đạt bão hòa hay thread bị chờ lock?
- Allocation rate và GC pause thay đổi ra sao?
- Query scan có làm chậm các thao tác tra cứu ID khi chạy đồng thời không?

Với Map adapter, loại Map và cách adapter truy cập Map có ảnh hưởng tới concurrency. `ConcurrentHashMap` hỗ trợ thao tác Map đồng thời, nhưng điều đó không làm cho chuỗi nhiều thao tác như `findById` → sửa entity → `save` trở thành atomic. Benchmark cần mô phỏng đúng kiểu truy cập mà service sử dụng, bao gồm cả lock hoặc synchronization nếu ứng dụng có dùng.

Khi đo API bằng load test, xác định mô hình tải:

- **Closed-loop:** một số virtual user gửi request tiếp theo sau khi request trước hoàn tất. Phù hợp mô hình client chờ response, nhưng khi hệ thống chậm thì tốc độ phát request tự giảm.
- **Open-loop:** phát request theo arrival rate đã định trước. Hữu ích để quan sát queueing và saturation khi lượng request đến không giảm theo tốc độ xử lý.

Open-loop giúp thấy rõ độ trễ khi hệ thống quá tải; closed-loop có thể che một phần hiện tượng do coordinated omission. Khi báo cáo, ghi rõ mô hình, số virtual user hoặc arrival rate, ramp-up, thời gian giữ tải và thời gian cooldown.

## 9. Đo allocation, heap và garbage collection

Map adapter giữ entity trong heap của JVM. Khi keyspace lớn, bộ nhớ tiêu thụ không chỉ là kích thước field của entity mà còn gồm object header, reference, node của Map, String backing storage, collection, object lồng nhau và overhead của framework.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Heap used / committed / max | Mức sử dụng heap và giới hạn JVM |
| Allocation rate | Lượng object mới được tạo theo thời gian |
| GC count / pause time | Tần suất và thời gian dừng do GC |
| Old generation occupancy | Dữ liệu sống lâu được giữ trong heap |
| Object histogram | Những loại object chiếm nhiều bộ nhớ |
| CPU utilization | CPU có phải nút thắt hay không |

Java Flight Recorder có thể ghi profile CPU, allocation và GC. Có thể bật recording khi chạy ứng dụng:

```text
-XX:StartFlightRecording=filename=keyvalue-benchmark.jfr,settings=profile,dumponexit=true
```

Với JDK 17 trở lên, GC logging có thể bật bằng:

```text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
```

Đừng chỉ nhìn heap ngay sau khi seed. Chạy workload đủ lâu để quan sát heap sau GC, allocation liên tục và hành vi khi dữ liệu tăng. Một Map không có eviction sẽ tiếp tục giữ entry cho tới khi ứng dụng xóa chúng hoặc tiến trình kết thúc.

## 10. Đo độ trễ theo percentile trong load test

Ở cấp API, thu thập histogram hoặc distribution summary thay vì chỉ ghi thời gian trung bình. Một báo cáo có thể có dạng:

| Scenario | p50 | p95 | p99 | Throughput | Error rate |
|---|---:|---:|---:|---:|---:|
| Get by ID | đo thực tế | đo thực tế | đo thực tế | req/s thực tế | % lỗi |
| Find by category | đo thực tế | đo thực tế | đo thực tế | req/s thực tế | % lỗi |
| Update product | đo thực tế | đo thực tế | đo thực tế | req/s thực tế | % lỗi |
| Mixed workload | đo thực tế | đo thực tế | đo thực tế | req/s thực tế | % lỗi |

Không điền số giả định vào báo cáo. Mỗi hàng phải đến từ cùng một khoảng đo với workload, dataset và concurrency được ghi rõ. Nếu API trả nhiều entity, cần đo cả thời gian query và serialization response; kích thước response có thể chi phối latency tổng.

Nếu chỉ dùng timer quanh repository method, số đo là thời gian ở tầng repository trong JVM, không bao gồm HTTP, network và serialization. Gắn nhãn metric theo tầng để không so sánh nhầm.

## 11. Tách chi phí từng tầng khi cần tìm bottleneck

Một endpoint có thể tốn thời gian ở nhiều chỗ. Có thể đo riêng:

1. Gọi repository `findById` để biết chi phí proxy, mapping và adapter trên đường ID.
2. Gọi derived query như `findByCategory` để đo query creation/execution và lọc.
3. Dùng `KeyValueTemplate` trực tiếp để so sánh với đường repository nếu cần phân tích overhead abstraction.
4. Đo mapping DTO và serialization riêng để biết chi phí sau khi đọc dữ liệu.
5. Đo toàn endpoint bằng load test để thấy chi phí thực tế khi có HTTP và concurrency.

Không loại bỏ proxy hoặc framework trong benchmark chính nếu production dùng repository proxy. Benchmark direct adapter chỉ là phép đo chẩn đoán để tách overhead, không đại diện cho trải nghiệm ứng dụng.

## 12. Quy trình benchmark có thể lặp lại

Một quy trình đo đáng tin cậy nên thực hiện theo các bước:

1. Chốt câu hỏi cần trả lời: so sánh adapter, so sánh query, xác định concurrency tối đa hay theo dõi heap.
2. Ghi phiên bản JDK, Spring Boot, Spring Data, adapter, OS, CPU, RAM và JVM flags.
3. Chuẩn bị dataset với số entity, kích thước object và phân bố thuộc tính gần thực tế.
4. Xác định workload mix, query selectivity, key hotness và tỷ lệ đọc/ghi.
5. Tách seed/setup khỏi phần đo; xác định rõ trạng thái dữ liệu trước mỗi lượt.
6. Chạy warm-up, nhiều measurement iteration và nhiều fork cho JMH.
7. Đo latency percentile, throughput và error rate ở nhiều mức concurrency.
8. Ghi heap, allocation, GC pause và CPU trong cùng khoảng tải.
9. Lặp lại trên cùng môi trường và so sánh cùng workload, không chỉ cùng số request.
10. Lưu kết quả thô, cấu hình và mã benchmark để có thể tái tạo.

## 13. Những lỗi thường gặp khi đo

**Đo khi chưa warm-up.** Kết quả chịu ảnh hưởng class loading và JIT. Dùng warm-up phù hợp và fork riêng.

**Seed dữ liệu trong benchmark method.** Thời gian chuẩn bị dữ liệu bị cộng vào latency. Đặt seed trong setup hoặc đo seed thành scenario riêng nếu đó là workload production.

**Dataset quá nhỏ.** Một Map vài chục phần tử không mô phỏng được heap, GC và chi phí scan khi keyspace lớn. Chạy nhiều cỡ dữ liệu.

**Chỉ đo findById.** Kết quả không phản ánh query theo thuộc tính, sort, paging, update hoặc mixed workload. Đo từng đường truy cập quan trọng.

**Chỉ báo cáo average latency.** Average có thể che p95/p99. Thu thập percentile và error rate.

**Không tiêu thụ kết quả query.** Benchmark có thể bỏ qua phần xử lý kết quả mà ứng dụng thật cần. Tiêu thụ hoặc xử lý toàn bộ entity như workload thực.

**Chạy mọi thứ trên cùng máy đang tải nặng.** CPU, disk và GC của tác vụ khác làm kết quả nhiễu. Dùng môi trường cô lập và ghi nhận điều kiện chạy.

**So sánh Map với adapter ngoài bằng một phép đo duy nhất.** Map không có network và persistence I/O. Mỗi adapter cần benchmark trên cấu hình và môi trường đại diện cho cách triển khai thực tế.

**Tăng concurrency nhưng không ghi rõ model tải.** Số thread của JMH và arrival rate của load test là hai cách tạo tải khác nhau. Ghi rõ mô hình và số lượng client/thread.

## 14. Diễn giải kết quả và chọn hướng tối ưu

Một số dấu hiệu có thể giúp xác định bottleneck:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| `findById` ổn định nhưng `findByCategory` tăng tuyến tính theo dataset | Query thuộc tính đang quét nhiều entity; xem xét index hoặc adapter khác |
| Throughput không tăng khi thêm thread, CPU cao | CPU-bound, predicate/mapping hoặc serialization tốn CPU |
| p99 tăng mạnh cùng GC pause | Allocation nhiều hoặc heap pressure |
| Heap tăng liên tục sau mỗi batch ghi | Entry không được xóa/evict hoặc object được giữ tham chiếu |
| Latency tăng khi nhiều request cùng ghi | Contention, lock, cấu trúc Map hoặc thao tác đồng thời |
| JMH tốt nhưng API load test kém | Bottleneck nằm ở HTTP, queue, serialization, thread pool hoặc hạ tầng khác |

Nếu query theo thuộc tính là điểm nóng, cân nhắc chỉ mục phụ hoặc store có query index. Nếu heap là điểm nóng, xem kích thước object, vòng đời entry, eviction và giới hạn dung lượng. Nếu throughput bão hòa do contention, kiểm tra lock scope và semantics đồng thời của adapter. Mỗi thay đổi cần được benchmark lại bằng cùng dataset và workload.

Map adapter phù hợp cho học tập, kiểm thử và dữ liệu tạm trong một JVM. Số đo trên Map giúp hiểu chi phí của mapping, query và truy cập bộ nhớ trong cấu hình đó; nó không chứng minh hệ thống đã đáp ứng yêu cầu durability, chia sẻ nhiều instance hoặc hiệu năng của một store bên ngoài.

## 15. Checklist báo cáo benchmark

- [ ] Ghi rõ adapter, JDK, Spring Data version, CPU, RAM và JVM flags.
- [ ] Ghi số lượng entity và kích thước dữ liệu.
- [ ] Ghi phân bố key, thuộc tính, query selectivity và key nóng.
- [ ] Ghi tỷ lệ read/write/delete và định nghĩa mỗi operation.
- [ ] Ghi warm-up, measurement duration, số fork và concurrency.
- [ ] Báo cáo p50, p95, p99 latency, throughput và error rate.
- [ ] Theo dõi heap, allocation rate, GC pause và CPU.
- [ ] Tách setup/seed khỏi thời gian đo nếu production không tính bước đó.
- [ ] Lưu raw result, benchmark source và cách chạy để tái lập.
- [ ] Nêu rõ giới hạn: Map in-memory không đại diện trực tiếp cho adapter/store khác.

Khi dữ liệu, tải và môi trường đo phản ánh đúng cách ứng dụng vận hành, latency và throughput mới có ý nghĩa để so sánh. Kết hợp percentile với throughput, error rate và số đo bộ nhớ giúp xác định liệu bottleneck nằm ở truy vấn, adapter, contention hay garbage collection.
