# Apache Beam: mô hình pipeline, PCollection và runner

> **Ý chính:** Apache Beam tách mô hình lập trình data processing khỏi engine thực thi. Lập trình viên mô tả một đồ thị pipeline bằng các transform trên PCollection; runner chịu trách nhiệm thực thi đồ thị đó trên môi trường như DirectRunner, Flink, Spark hoặc Google Cloud Dataflow. PCollection biểu diễn dữ liệu phân tán, có thể hữu hạn hoặc liên tục; transform mô tả cách đọc, lọc, biến đổi, nhóm và ghi dữ liệu. Hiểu rõ ranh giới giữa mô hình logic và runner giúp thiết kế pipeline có thể kiểm thử, mở rộng và chuyển môi trường với ít phụ thuộc nhất.

Bài học thuộc chương **Công cụ và hệ sinh thái** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối Apache Beam với mô hình dataflow: source, graph, operator, key, window, scheduler và sink. Trọng tâm là hiểu Pipeline, PCollection, PTransform và runner; phân biệt bounded với unbounded data; nắm các transform phổ biến; hiểu coder, windowing và shuffle; đồng thời chọn runner phù hợp với yêu cầu vận hành.

## 1. Apache Beam giải quyết bài toán gì?

Một hệ thống dữ liệu thường phải đọc từ nhiều nguồn, chuẩn hóa, lọc, kết hợp, tổng hợp rồi ghi ra nhiều đích. Nếu logic xử lý gắn chặt với một engine cụ thể, việc chuyển từ chạy local sang cluster hoặc đổi nền tảng có thể buộc đội ngũ viết lại nhiều phần.

Apache Beam cung cấp một mô hình lập trình thống nhất để mô tả batch và streaming pipeline. Pipeline được viết bằng SDK như Java, Python hoặc Go; runner triển khai cách thực thi trên một engine hoặc dịch vụ cụ thể.

Ví dụ một pipeline xử lý đơn hàng:

~~~mermaid
flowchart LR
    S["Source<br/>Orders"] --> V["Validate"]
    V --> F["Filter valid"]
    F --> E["Enrich customer"]
    E --> G["Group / aggregate"]
    G --> K["Sink<br/>Warehouse"]
~~~

Đồ thị trên mô tả quan hệ dữ liệu. Nó chưa chỉ định mỗi operator chạy trên máy nào, có bao nhiêu worker hoặc shuffle được thực hiện bằng dịch vụ nào. Những quyết định thực thi thuộc runner và cấu hình pipeline.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa Beam programming model và runner.
2. Mô tả vai trò của Pipeline, PCollection và PTransform.
3. Phân biệt bounded và unbounded PCollection.
4. Chọn transform phù hợp cho ParDo, GroupByKey, Combine và Window.
5. Hiểu coder, serialization, key và shuffle.
6. Chọn DirectRunner, FlinkRunner, SparkRunner hoặc DataflowRunner theo nhu cầu.
7. Kiểm thử pipeline và đánh giá khả năng portability trước khi triển khai.

## 2. Programming model: mô tả dữ liệu và phép biến đổi

Beam biểu diễn pipeline như một đồ thị có hướng. Node là transform; edge mang PCollection từ transform này sang transform khác.

Một pipeline thường có:
- **Source / Read:** tạo PCollection từ nguồn dữ liệu.
- **Transform:** biến đổi một hoặc nhiều PCollection.
- **Sink / Write:** ghi kết quả ra hệ thống đích.
- **Runner:** thực thi graph.
- **Pipeline options:** cấu hình runner và môi trường chạy.

Trong Java SDK, các khái niệm chính:

| Thành phần | Vai trò |
| --- | --- |
| Pipeline | Đồ thị xử lý cấp cao nhất |
| PCollection<T> | Tập dữ liệu phân tán có phần tử kiểu T |
| PTransform<Input, Output> | Phép biến đổi nhận một đầu vào và tạo đầu ra |
| DoFn | Hàm xử lý phần tử trong ParDo |
| PBegin / PDone | Kiểu biểu diễn điểm bắt đầu hoặc kết thúc của transform |
| PipelineOptions | Cấu hình pipeline và runner |
| Runner | Engine hoặc dịch vụ thực thi graph |

### 2.1. Graph construction và graph execution

Khi gọi các phép apply, chương trình đang xây dựng graph:

~~~java
Pipeline pipeline = Pipeline.create(options);

PCollection<String> lines =
    pipeline.apply("ReadLines", TextIO.read().from(inputPath));

PCollection<String> normalized =
    lines.apply("Normalize", MapElements.into(TypeDescriptors.strings())
        .via(line -> line.trim().toLowerCase(Locale.ROOT)));
~~~

Ở thời điểm này, pipeline chưa nhất thiết đọc file và xử lý dữ liệu. SDK ghi nhận source và các transform vào graph. Việc thực thi được khởi động khi gọi:

~~~java
PipelineResult result = pipeline.run();
~~~

Tùy runner, run có thể trả về khi job đã được submit hoặc khi runner bắt đầu thực thi. Với batch job, có thể chờ kết quả kết thúc bằng waitUntilFinish; với streaming job chạy lâu dài, lời gọi này có thể chờ cho tới khi job dừng.

### 2.2. Vì sao tách graph và execution hữu ích?

- Có thể kiểm tra cấu trúc logic trước khi chạy.
- Có thể dùng cùng logic pipeline với nhiều runner tương thích.
- Runner có thể tối ưu graph và lập lịch theo môi trường.
- Cấu hình môi trường không phải trộn vào từng transform.
- Có thể test transform bằng dữ liệu nhỏ trước khi chạy dữ liệu lớn.

## 3. PCollection là gì?

PCollection là abstraction trung tâm của Beam. Nó biểu diễn một tập phần tử phân tán mà các transform có thể đọc và tạo ra.

Một PCollection:
- Có kiểu phần tử, ví dụ String, Order hoặc KV<String, Long>.
- Có thể bounded hoặc unbounded.
- Có thể được phân vùng trên nhiều worker.
- Không phải Java List và không nên giả định toàn bộ dữ liệu nằm trong memory của một process.
- Không cung cấp thứ tự tổng thể như một List.
- Có coder để serialize và deserialize phần tử.
- Có windowing strategy và thông tin event-time liên quan.

~~~mermaid
flowchart TD
    P["PCollection<Order>"] --> A["Worker 1<br/>subset"]
    P --> B["Worker 2<br/>subset"]
    P --> C["Worker 3<br/>subset"]
    A --> T["PTransform"]
    B --> T
    C --> T
    T --> O["PCollection<Summary>"]
~~~

PCollection là immutable theo mô hình lập trình: transform tạo PCollection mới thay vì sửa collection đầu vào tại chỗ. Điều này giúp runner có thể chia partition, chạy song song và tối ưu graph.

### 3.1. Không xem PCollection như collection cục bộ

Không nên:
- Duyệt PCollection bằng vòng for như List.
- Giữ toàn bộ PCollection trong một biến Java rồi kỳ vọng truy cập phần tử trực tiếp.
- Dựa vào thứ tự record toàn cục.
- Dùng biến mutable ở process JVM để phối hợp state giữa worker.

Hãy dùng transform để biểu diễn xử lý phân tán. Nếu cần kết quả nhỏ để kiểm tra trong test, dùng test utilities hoặc materialize có chủ đích ở một sink phù hợp.

## 4. Bounded và unbounded PCollection

Beam hỗ trợ hai loại dữ liệu chính:

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Bounded** | Có điểm kết thúc và số phần tử hữu hạn | File trong object storage, bảng snapshot |
| **Unbounded** | Có thể tiếp tục nhận phần tử theo thời gian | Kafka topic, Pub/Sub subscription, event stream |

Bounded data thường được xử lý như batch. Unbounded data thường được xử lý liên tục và cần semantics về event time, window, watermark và trigger.

Một PCollection không nhất thiết được xử lý theo cùng cách vật lý ở mọi runner. Nhưng boundedness là một phần của mô hình dữ liệu để pipeline và runner hiểu nguồn có kết thúc hay không.

### 4.1. Bounded pipeline

Ví dụ đọc file và đếm số dòng:

~~~java
PCollection<String> lines =
    pipeline.apply("Read", TextIO.read().from(inputPath));

PCollection<Long> lineCount =
    lines.apply("CountLines", Count.globally());
~~~

Nguồn hữu hạn có thể kết thúc, vì vậy kết quả tổng hợp toàn bộ dữ liệu có thể được phát khi runner hoàn thành xử lý.

### 4.2. Unbounded pipeline

Nguồn streaming có thể không bao giờ kết thúc. Nếu cần tổng hợp theo thời gian, không thể chỉ chờ toàn bộ PCollection hoàn tất.

Cần xác định:
- Event timestamp lấy từ đâu.
- Window nào gom các event.
- Watermark biểu diễn tiến độ event time ra sao.
- Trigger khi nào phát kết quả.
- Late event được xử lý thế nào.
- State được giữ và cleanup khi nào.

Không nên dùng một global aggregation mặc định cho unbounded input rồi kỳ vọng nó tự phát kết quả định kỳ. Hãy định nghĩa window/trigger phù hợp với mục tiêu.

## 5. PTransform: mô tả một bước xử lý

PTransform nhận một input và tạo output. Transform có thể là phép biến đổi đơn giản hoặc một graph con gồm nhiều transform.

Các transform phổ biến:

| Transform | Vai trò | Ví dụ |
| --- | --- | --- |
| Create | Tạo PCollection từ dữ liệu có sẵn | Dữ liệu test hoặc cấu hình nhỏ |
| MapElements | Ánh xạ một phần tử thành một phần tử | Order thành OrderSummary |
| FlatMapElements | Một phần tử tạo ra không hoặc nhiều phần tử | Tách dòng thành từ |
| Filter | Giữ phần tử thỏa predicate | Chỉ giữ order hợp lệ |
| ParDo | Xử lý tùy biến theo phần tử, có thể phát nhiều output | Validate/enrich |
| GroupByKey | Gom value theo key | Các event theo customer |
| Combine | Tổng hợp dữ liệu | Sum/count/min/max |
| Window | Chia dữ liệu theo cửa sổ thời gian | Tổng doanh thu mỗi 5 phút |
| Flatten | Ghép nhiều PCollection cùng kiểu | Gộp các nguồn tương thích |
| CoGroupByKey | Ghép nhiều PCollection theo key | Join nhiều luồng KV |

### 5.1. ParDo và DoFn

ParDo chạy một DoFn trên các phần tử của PCollection. Một lần xử lý có thể phát không, một hoặc nhiều output.

~~~java
PCollection<Order> validOrders =
    orders.apply("ValidateOrders", ParDo.of(
        new DoFn<Order, Order>() {
            @ProcessElement
            public void processElement(@Element Order order,
                                       OutputReceiver<Order> out) {
                if (order.id() != null && order.totalCents() >= 0) {
                    out.output(order);
                }
            }
        }
    ));
~~~

DoFn phù hợp khi cần logic phức tạp hơn map/filter đơn giản. Có thể dùng tagged outputs để phát record lỗi sang nhánh khác thay vì làm hỏng toàn bộ pipeline.

### 5.2. Transform có thể là composite

Một transform cấp cao có thể bao gồm nhiều bước: parse, validate, normalize và enrich. Đóng gói thành composite PTransform giúp graph dễ đọc và tái sử dụng.

Không nên tạo một DoFn quá lớn làm tất cả mọi việc. Tách theo trách nhiệm giúp quan sát, test và tối ưu từng phần dễ hơn.

## 6. Key-value data và GroupByKey

Beam thường dùng KV<K, V> khi cần nhóm hoặc tổng hợp theo key.

Ví dụ:

~~~java
PCollection<KV<String, Long>> storeAmounts =
    payments.apply("ToStoreAmount", MapElements
        .into(TypeDescriptors.kvs(
            TypeDescriptors.strings(),
            TypeDescriptors.longs()))
        .via(payment -> KV.of(payment.storeId(), payment.amountCents())));
~~~

GroupByKey gom các value có cùng key:

~~~java
PCollection<KV<String, Iterable<Long>>> grouped =
    storeAmounts.apply("GroupByStore", GroupByKey.create());
~~~

Sau GroupByKey, mỗi key có một Iterable chứa các value được gom. Runner thường phải thực hiện data exchange/shuffle để đưa các phần tử cùng key về nơi có thể nhóm.

### 6.1. Shuffle là ranh giới tốn chi phí

Shuffle có thể cần:
- Serialize key và value.
- Gửi dữ liệu qua network.
- Ghi spill ra disk.
- Phân phối lại dữ liệu theo key.
- Đồng bộ giữa các worker.

Vì vậy:
- Lọc sớm trước shuffle nếu semantics cho phép.
- Chỉ giữ field cần cho bước sau.
- Tránh key cardinality hoặc skew bất thường.
- Ưu tiên Combine nếu chỉ cần aggregate thay vì giữ toàn bộ Iterable.
- Theo dõi bytes shuffled và hot key.

### 6.2. Key coder phải ổn định

Key được serialize để shuffle và so sánh. Coder phải tạo biểu diễn ổn định cho cùng một key. Không dùng object mutable hoặc equality/hash không nhất quán làm key.

Với KV, Beam cần coder cho cả key và value; trong nhiều trường hợp SDK suy luận được, nhưng kiểu tùy biến có thể cần khai báo coder rõ.

## 7. Combine: tổng hợp mà không giữ toàn bộ group

Nếu mục tiêu là sum hoặc count, thường không cần materialize toàn bộ Iterable sau GroupByKey. Combine cho phép runner tích lũy partial result rồi merge.

Ví dụ đếm payment theo cửa hàng:

~~~java
PCollection<KV<String, Long>> paymentCounts =
    storeAmounts.apply("CountByStore", Count.perKey());
~~~

Ví dụ cộng doanh thu:

~~~java
PCollection<KV<String, Long>> revenue =
    storeAmounts.apply("RevenueByStore",
        Sum.longsPerKey());
~~~

Runner có thể thực hiện partial combine ở worker trước khi shuffle phần kết quả, giảm lượng dữ liệu truyền qua network.

### 7.1. Điều kiện cho CombineFn

Một combine operation nên có:
- Accumulator có thể đại diện cho kết quả partial.
- Hàm addInput để thêm một input.
- Hàm mergeAccumulators để kết hợp partial accumulators.
- Hàm extractOutput để tạo kết quả cuối.

Phép merge phải phù hợp với semantics của aggregate. Với phép cộng số nguyên, cần xem xét overflow; với average, phải giữ sum và count chứ không lấy trung bình không trọng số của các average partial.

## 8. Windowing cho dữ liệu streaming

Windowing chia unbounded PCollection thành các nhóm hữu hạn theo thời gian hoặc session.

Các loại window phổ biến:

| Window | Cách chia | Trường hợp dùng |
| --- | --- | --- |
| Fixed | Các khoảng cố định, không chồng lấp | Doanh thu mỗi 5 phút |
| Sliding | Các khoảng cố định có thể chồng lấp | Tổng số sự kiện trong 10 phút cập nhật mỗi phút |
| Session | Nhóm event theo khoảng im lặng | Phiên hoạt động của user |

Ví dụ fixed window:

~~~java
PCollection<Payment> windowed =
    payments.apply("FiveMinuteWindows",
        Window.into(FixedWindows.of(Duration.standardMinutes(5))));
~~~

Beam Java SDK sử dụng kiểu Duration của Joda trong các API windowing phổ biến. Hãy kiểm tra import và phiên bản SDK đang dùng khi tích hợp vào project.

### 8.1. Event time và processing time

- **Event time:** thời điểm sự kiện thực sự xảy ra theo timestamp gắn với event.
- **Processing time:** thời điểm hệ thống xử lý event.
- **Ingestion time:** thời điểm event được đưa vào hệ thống ingest.

Nếu event đến muộn do network hoặc producer retry, processing time có thể khác event time. Window theo event time giúp kết quả phản ánh thời điểm nghiệp vụ thay vì thời điểm worker nhận dữ liệu.

### 8.2. Watermark, trigger và allowed lateness

Watermark là ước lượng tiến độ của event time. Nó giúp runner quyết định khi nào một window có thể được xem là đã đủ dữ liệu để phát kết quả theo trigger.

Trigger quyết định khi nào phát pane/result. Allowed lateness xác định thời gian hệ thống tiếp tục chấp nhận event đến muộn sau khi watermark vượt qua cuối window.

Các lựa chọn này ảnh hưởng:
- Kết quả có được cập nhật nhiều lần hay không.
- Late event được đưa vào pane bổ sung hay bị loại.
- State được giữ bao lâu.
- Sink có cần hỗ trợ update/retraction không.

Window không tự bảo đảm dữ liệu đúng nếu timestamp nguồn sai hoặc watermark strategy không phù hợp.

## 9. Coder và serialization

Runner có thể phân phối phần tử qua network, lưu vào state hoặc checkpoint. Vì vậy Beam cần coder để serialize/deserialize kiểu dữ liệu.

Ví dụ coder phổ biến:
- StringUtf8Coder cho String.
- VarLongCoder cho long.
- KvCoder cho KV.
- SerializableCoder cho một số kiểu Java Serializable.
- Schema-aware coder cho kiểu dữ liệu có schema.

Không nên mặc định Java serialization luôn là lựa chọn tốt. Coder rõ ràng thường giúp:
- Kiểm soát format dữ liệu.
- Giảm overhead serialization.
- Bảo đảm key encoding ổn định.
- Tránh lỗi khi class thay đổi giữa worker.
- Tương thích tốt hơn với schema evolution.

### 9.1. Type inference và coder inference

Beam SDK cố gắng suy luận type/coder từ transform và type descriptor. Khi kiểu generic bị mất hoặc dùng class tùy biến, cần khai báo rõ bằng setCoder hoặc đăng ký coder phù hợp.

Nếu coder không tương thích với kiểu dữ liệu thực tế, pipeline có thể lỗi lúc construction, serialization hoặc khi runner thực thi.

## 10. Side inputs và side outputs

Không phải mọi dữ liệu đều đi theo main input/output.

- **Side input:** dữ liệu bổ trợ nhỏ hoặc được truy cập theo window, ví dụ bảng cấu hình hoặc mapping.
- **Side output:** nhánh output phụ từ một ParDo, ví dụ record lỗi hoặc event cần kiểm tra thủ công.

Side input hữu ích khi cần lookup một tập dữ liệu nhỏ trong lúc xử lý main input. Nếu side input lớn, việc materialize hoặc phân phối nó tới worker có thể tốn memory và network; khi đó cần cân nhắc join hoặc lookup service.

Side output giúp tách luồng dữ liệu hợp lệ và không hợp lệ:

~~~mermaid
flowchart TD
    I["Input records"] --> P["ParDo validate"]
    P -->|valid| V["Main PCollection"]
    P -->|invalid| E["Error side output"]
    V --> S["Business processing"]
    E --> D["Dead-letter sink"]
~~~

## 11. I/O connectors: đọc và ghi dữ liệu

Beam SDK có các IO transforms để kết nối với nguồn và đích dữ liệu. Ví dụ:
- TextIO cho text file.
- AvroIO cho Avro.
- FileIO cho file matching và xử lý file.
- KafkaIO cho Kafka.
- PubsubIO cho Google Cloud Pub/Sub.
- JDBC hoặc connector tương ứng cho database theo hỗ trợ của SDK/connector.

Chọn IO theo semantics nguồn:
- Bounded file hay unbounded message stream.
- Có hỗ trợ replay/offset không.
- Timestamp và watermark được tạo từ đâu.
- Source có thể split để parallelize không.
- Sink hỗ trợ append, upsert hay transaction thế nào.
- Connector có hỗ trợ exactly-once hoặc chỉ at-least-once trong điều kiện nào.

Tên connector không tự đảm bảo delivery guarantee. Hãy đọc contract của connector và runner đang dùng, đặc biệt với retry và side effect.

## 12. Runner là gì?

Runner là implementation thực thi Beam pipeline. Nó nhận graph logic và chuyển thành execution plan trên một môi trường cụ thể.

Một số runner thường gặp:

| Runner | Môi trường | Khi phù hợp |
| --- | --- | --- |
| DirectRunner | Local JVM | Phát triển, debug và test nhỏ |
| DataflowRunner | Google Cloud Dataflow | Managed batch/stream processing trên GCP |
| FlinkRunner | Apache Flink | Chạy Beam trên Flink cluster |
| SparkRunner | Apache Spark | Chạy Beam trên Spark runtime |
| Portable runner endpoint | Runtime hỗ trợ Beam portability | Khi triển khai qua job service/SDK harness phù hợp |

Khả năng hỗ trợ transform, state, timer, trigger, connector và portability khác nhau theo runner và phiên bản. Không nên giả định pipeline chạy được trên DirectRunner thì chắc chắn chạy y hệt trên mọi production runner.

### 12.1. DirectRunner

DirectRunner hữu ích cho:
- Kiểm tra logic pipeline.
- Chạy test nhỏ trong JVM.
- Debug transform và coder.
- Thử nghiệm dữ liệu mẫu.

DirectRunner không phải benchmark production. Nó có thể thực thi khác về parallelism, resource isolation, shuffle và failure behavior so với runner phân tán.

### 12.2. DataflowRunner

DataflowRunner gửi pipeline lên dịch vụ Google Cloud Dataflow. Dịch vụ quản lý worker, autoscaling, monitoring và execution infrastructure theo cấu hình hỗ trợ.

Cần cấu hình phù hợp như project, region, staging location, temp location, worker settings và quyền truy cập dịch vụ. Những chi tiết này thuộc triển khai runner, không nên hardcode vào logic transform.

### 12.3. FlinkRunner và SparkRunner

Hai runner này ánh xạ Beam graph sang runtime Flink hoặc Spark. Chúng phù hợp khi tổ chức đã vận hành cluster tương ứng hoặc muốn dùng hạ tầng hiện có.

Cần kiểm tra:
- Phiên bản Beam SDK và runner.
- Phiên bản engine.
- Transform và capability được hỗ trợ.
- Checkpoint/recovery semantics.
- State backend và window behavior.
- Deployment artifact và dependency.
- Metrics và logging tích hợp.

## 13. PipelineOptions và cấu hình môi trường

PipelineOptions tách cấu hình khỏi logic xử lý. Options có thể chỉ định runner, project, region, staging/temp location, streaming mode hoặc các tham số riêng của ứng dụng.

Ví dụ:

~~~java
PipelineOptions options = PipelineOptionsFactory.create();
options.setRunner(DirectRunner.class);

Pipeline pipeline = Pipeline.create(options);
~~~

Trong production, thường truyền arguments từ command line và tạo options interface riêng cho tham số ứng dụng. Không đặt secret hoặc credential nhạy cảm trực tiếp trong source code hay log.

Cấu hình nên được quản lý theo môi trường:
- Local development.
- Integration test.
- Staging.
- Production.

Cùng một graph có thể dùng options khác nhau, nhưng phải kiểm tra runner capability và resource thực tế.

## 14. Ví dụ Java hoàn chỉnh: WordCount

Ví dụ dưới đây đọc text file, tách từ, đếm số lần xuất hiện và ghi kết quả. Cần thêm Beam SDK core, DirectRunner và các dependency tương ứng vào project Maven/Gradle trước khi chạy.

~~~java
import java.util.Arrays;
import java.util.Locale;

import org.apache.beam.sdk.Pipeline;
import org.apache.beam.sdk.io.TextIO;
import org.apache.beam.sdk.options.PipelineOptions;
import org.apache.beam.sdk.options.PipelineOptionsFactory;
import org.apache.beam.sdk.runners.PipelineRunner;
import org.apache.beam.sdk.transforms.Count;
import org.apache.beam.sdk.transforms.Filter;
import org.apache.beam.sdk.transforms.FlatMapElements;
import org.apache.beam.sdk.transforms.MapElements;
import org.apache.beam.sdk.values.KV;
import org.apache.beam.sdk.values.PCollection;
import org.apache.beam.sdk.values.TypeDescriptors;
import org.apache.beam.runners.direct.DirectRunner;

public class WordCount {
    public static void main(String[] args) {
        String input = args[0];
        String outputPrefix = args[1];

        PipelineOptions options = PipelineOptionsFactory.create();
        options.setRunner(DirectRunner.class);

        Pipeline pipeline = Pipeline.create(options);

        PCollection<String> lines =
            pipeline.apply("ReadLines", TextIO.read().from(input));

        PCollection<String> words = lines
            .apply("ExtractWords",
                FlatMapElements.into(TypeDescriptors.strings())
                    .via((String line) ->
                        Arrays.asList(
                            line.toLowerCase(Locale.ROOT).split("\\W+")
                        )
                    ))
            .apply("KeepNonEmpty", Filter.by(word -> !word.isBlank()));

        PCollection<KV<String, Long>> counts = words
            .apply("CountWords", Count.perElement());

        counts
            .apply("FormatCounts",
                MapElements.into(TypeDescriptors.strings())
                    .via(kv -> kv.getKey() + ": " + kv.getValue()))
            .apply("WriteCounts", TextIO.write().to(outputPrefix));

        pipeline.run().waitUntilFinish();
    }
}
~~~

Graph logic:

~~~mermaid
flowchart LR
    R["TextIO.read"] --> F["FlatMapElements<br/>split words"]
    F --> V["Filter<br/>non-empty"]
    V --> C["Count.perElement"]
    C --> M["MapElements<br/>format"]
    M --> W["TextIO.write"]
~~~

Các điểm cần hiểu:
1. TextIO tạo PCollection từ file.
2. FlatMapElements thay đổi grain từ dòng thành từ.
3. Filter loại token rỗng.
4. Count.perElement nhóm theo word và đếm.
5. MapElements định dạng kết quả.
6. TextIO.write ghi các shard output do runner tạo.

Output thường gồm một hoặc nhiều file shard với prefix đã cấu hình; không nên giả định luôn có đúng một file. Trong production, runner thường được chọn qua command-line options hoặc deployment configuration thay vì cố định DirectRunner trong source.

## 15. Runner tối ưu graph như thế nào?

Beam pipeline là graph logic. Runner có thể:
- Fuse các transform liền nhau để giảm overhead.
- Tách stage tại boundary cần shuffle hoặc materialization.
- Chia source thành bundle/partition.
- Lập lịch bundle lên worker.
- Retry bundle khi có lỗi theo semantics của runner.
- Quản lý state, timer, checkpoint và watermark.
- Điều chỉnh parallelism theo resource/capacity.

Fusion giúp giảm serialization và scheduling overhead giữa các transform trong cùng stage. Nhưng không nên dựa vào ranh giới fusion cụ thể để đảm bảo side effect hoặc thứ tự. Runner có quyền tối ưu physical plan trong phạm vi semantics Beam.

GroupByKey thường tạo một boundary cần trao đổi dữ liệu theo key. Đây là nơi cần chú ý network, skew và lượng state.

## 16. Determinism, side effect và retry

Runner phân tán có thể thực thi lại bundle hoặc task khi worker lỗi. Vì vậy DoFn nên được thiết kế để xử lý retry an toàn.

Nguyên tắc:
- Không dựa vào thứ tự xử lý toàn cục.
- Không dùng biến static hoặc mutable singleton làm state phân tán.
- Không giả định mỗi phần tử chỉ được gọi đúng một lần trong mọi failure scenario.
- Làm side effect idempotent hoặc dùng sink/connector có commit semantics phù hợp.
- Dùng event ID hoặc idempotency key để chống ghi trùng.
- Tránh tạo random/time-dependent value nếu kết quả phải tái lập, trừ khi giá trị đó được gắn vào input.

Beam model và runner có thể cung cấp các guarantee khác nhau theo source/sink/connector. Exactly-once end-to-end không tự xuất hiện chỉ vì pipeline viết bằng Beam; phải xem toàn bộ đường đi dữ liệu.

## 17. State và timer trong xử lý theo key

Một số pipeline cần giữ state qua nhiều event cùng key, ví dụ theo dõi số lần retry hoặc trạng thái phiên.

Beam hỗ trợ stateful processing và timer trong DoFn theo key/window. Khi dùng, cần xác định:
- Key nào sở hữu state.
- State thuộc window nào.
- State schema và coder.
- Timer theo event time hay processing time.
- Cleanup và TTL.
- Behavior khi late event đến.
- Runner capability và recovery semantics.

Stateful DoFn không phải nơi lưu mọi dữ liệu vô hạn. State cần giới hạn theo key/window và lifecycle rõ ràng. Nếu chỉ cần tổng hợp associative, Combine thường đơn giản và hiệu quả hơn.

## 18. Kiểm thử pipeline

Có thể kiểm thử pipeline ở nhiều cấp:

- Unit test cho hàm parse/normalize độc lập.
- Transform test với PCollection nhỏ.
- Pipeline test dùng TestPipeline và PAssert để kiểm tra output.
- Streaming test dùng TestStream để phát event và watermark có kiểm soát.
- Integration test với connector/source/sink thật hoặc môi trường tương thích.
- Runner validation trên đúng runner production trước khi phát hành.

Ví dụ kiểm tra output:

~~~java
PCollection<String> output =
    input.apply("Uppercase", MapElements.into(TypeDescriptors.strings())
        .via(String::toUpperCase));

PAssert.that(output).containsInAnyOrder("A", "B", "C");
~~~

PCollection không có thứ tự tổng thể mặc định, vì vậy test thường nên kiểm tra nội dung không phụ thuộc order. Chỉ kiểm tra ordering khi pipeline có contract cụ thể bảo đảm thứ tự đó.

## 19. Quan sát và vận hành

Khi chạy trên runner phân tán, cần quan sát cả graph và hạ tầng:

- Element count ở input/output mỗi transform.
- Processing time và throughput.
- Bundle size và retry count.
- Shuffle bytes và hot key.
- Worker CPU, memory và autoscaling.
- Backlog, watermark lag và event age.
- State size và checkpoint duration.
- Sink latency, write failure và duplicate.
- Error/DLQ count.
- Job status và thời gian khôi phục.

Đừng chỉ nhìn tổng job duration. Một transform có output/input ratio bất thường, một key nóng hoặc sink chậm có thể là bottleneck thực sự.

## 20. Chọn runner theo yêu cầu

Trước khi chọn runner, hãy trả lời:

1. Pipeline là batch hay streaming?
2. Dữ liệu nằm ở cloud, cluster nội bộ hay local?
3. Có yêu cầu autoscaling và managed operations không?
4. Connector và transform cần dùng có được runner hỗ trợ không?
5. Có state, timer, custom window trigger hoặc side input lớn không?
6. Cần kiểm soát network, IAM, data residency và chi phí ra sao?
7. Đội ngũ đang vận hành Flink/Spark hay muốn dùng managed service?
8. Có thể chạy integration test trên runner đích không?

Một quyết định thực tế:
- Dùng DirectRunner cho local development và test logic nhỏ.
- Dùng DataflowRunner khi cần managed service trên Google Cloud.
- Dùng FlinkRunner hoặc SparkRunner khi muốn chạy trên engine cluster tương ứng và capability phù hợp.
- Chọn theo feature support, operational model và chi phí, không chỉ theo tốc độ benchmark đơn lẻ.

## 21. Những lỗi thường gặp khi thiết kế Beam pipeline

### 21.1. Xem PCollection như List

PCollection là dữ liệu phân tán, không có API truy cập phần tử cục bộ tùy ý. Dùng transform để xử lý.

### 21.2. Cho rằng pipeline chạy ngay khi apply

Apply xây dựng graph. Pipeline.run khởi động thực thi.

### 21.3. Bỏ qua boundedness

Unbounded input cần windowing/trigger phù hợp cho aggregate có kết quả định kỳ.

### 21.4. Dùng GroupByKey khi chỉ cần sum/count

Giữ toàn bộ Iterable có thể tốn memory và shuffle. Ưu tiên Combine khi semantics cho phép.

### 21.5. Dùng key skew

Một key nhận phần lớn dữ liệu có thể tạo hot worker. Theo dõi phân phối key và cân nhắc sharding/partial aggregation nếu có thể merge đúng.

### 21.6. Dựa vào thứ tự xử lý

Runner chạy phân tán và có thể retry. Không giả định record được xử lý theo thứ tự source.

### 21.7. Giả định DirectRunner chứng minh production behavior

DirectRunner hữu ích cho test nhưng không mô phỏng đầy đủ cluster, shuffle, autoscaling, checkpoint và failure behavior của runner production.

### 21.8. Giả định mọi runner hỗ trợ mọi feature

Kiểm tra compatibility của SDK, runner, connector và feature state/window trước khi triển khai.

## 22. Quy trình xây dựng một Beam pipeline

1. **Xác định input/output contract:** schema, boundedness, timestamp và delivery guarantee.
2. **Chọn source/sink IO:** connector, replay và commit semantics.
3. **Thiết kế graph:** transform nhỏ, trách nhiệm rõ.
4. **Chọn key:** join/grouping key ổn định, tránh skew.
5. **Chọn window/trigger:** nếu xử lý unbounded data.
6. **Xác định coder/schema:** serialization và schema evolution.
7. **Thiết kế retry/idempotency:** xử lý bundle retry và side effect.
8. **Viết unit/transform test:** kiểm tra logic với dữ liệu nhỏ.
9. **Chạy DirectRunner:** kiểm tra graph cơ bản.
10. **Kiểm tra runner đích:** connector, state, trigger và deployment.
11. **Đo performance:** shuffle, worker, state, throughput và latency.
12. **Triển khai có quan sát:** alert, backlog, watermark, retry và sink failure.

Mỗi pipeline nên có tài liệu về runner, options, source/sink, key, window, coder, delivery semantics và cách replay.

## 23. Bài thực hành: xây dựng pipeline đếm từ

Một hệ thống nhận log từ file batch và một topic streaming. Cả hai cần:
- Chuẩn hóa chữ thường.
- Tách từ.
- Bỏ token rỗng.
- Đếm số lần xuất hiện theo từ.
- Batch ghi kết quả cuối khi nguồn kết thúc.
- Streaming phát kết quả theo cửa sổ 5 phút và chấp nhận event đến muộn 2 phút.

Hãy thiết kế pipeline và trả lời:

1. Có thể dùng chung các transform normalize/split/filter cho hai nguồn không?
2. PCollection của file và topic khác nhau thế nào về boundedness?
3. Tại sao streaming count cần windowing?
4. Nên dùng Count.perElement hay GroupByKey rồi tự đếm?
5. Event timestamp lấy từ log field hay thời điểm ingest?
6. Watermark và allowed lateness ảnh hưởng kết quả ra sao?
7. Coder nào phù hợp cho String và KV<String, Long>?
8. DirectRunner kiểm tra được điều gì và không chứng minh được điều gì?
9. Runner production cần hỗ trợ những feature nào?
10. Metric nào giúp phát hiện hot word hoặc sink chậm?

<details>
<summary>Gợi ý lời giải</summary>

Có thể tái sử dụng transform normalize/split/filter vì chúng mô tả logic độc lập với runner. File là bounded PCollection; topic thường là unbounded. Streaming count cần window để tạo kết quả hữu hạn theo từng khoảng thời gian. Count.perElement diễn đạt trực tiếp phép đếm và cho runner cơ hội combine; GroupByKey chỉ cần khi cần xử lý toàn bộ values theo key.

Event time nên lấy từ timestamp nghiệp vụ trong log nếu đáng tin cậy; ingest time phù hợp khi câu hỏi nghiệp vụ dựa trên thời điểm hệ thống nhận. Watermark xác định tiến độ event time; allowed lateness cho phép cập nhật kết quả sau khi window đã phát. Dùng StringUtf8Coder và KV coder phù hợp hoặc để SDK suy luận khi an toàn. DirectRunner kiểm tra logic cơ bản; cần integration/runner validation để kiểm tra connector, shuffle, state, autoscaling và failure behavior. Theo dõi key frequency, hot key, shuffle bytes, watermark lag, sink latency và retry.

</details>

### Câu hỏi tự kiểm tra

1. **Pipeline là gì?** Đồ thị logic gồm source, transform và sink.
2. **PCollection là gì?** Tập phần tử phân tán, bounded hoặc unbounded.
3. **PTransform làm gì?** Biến đổi một hoặc nhiều PCollection thành output.
4. **Pipeline.run có vai trò gì?** Gửi graph cho runner để thực thi.
5. **Runner quyết định điều gì?** Cách graph được lập lịch và chạy trên môi trường cụ thể.
6. **GroupByKey có thể tốn chi phí gì?** Shuffle, serialization, network và state.
7. **Khi nào dùng Combine?** Khi có thể tổng hợp partial result và merge đúng semantics.
8. **Vì sao unbounded aggregate cần window?** Để xác định phạm vi dữ liệu và thời điểm phát kết quả.
9. **Coder có vai trò gì?** Serialize/deserialize phần tử và key.
10. **DirectRunner có thay thế production runner test không?** Không; cần kiểm thử trên runner đích.

## 24. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Apache Beam** | Mô hình lập trình thống nhất cho batch và streaming data processing |
| **Pipeline** | Đồ thị xử lý logic |
| **PCollection** | Tập dữ liệu phân tán |
| **PTransform** | Phép biến đổi dữ liệu |
| **DoFn** | Hàm xử lý phần tử trong ParDo |
| **Runner** | Engine/dịch vụ thực thi Beam graph |
| **Bounded** | Dữ liệu hữu hạn có điểm kết thúc |
| **Unbounded** | Dữ liệu liên tục không có điểm kết thúc cố định |
| **Coder** | Cơ chế serialize/deserialize dữ liệu |
| **GroupByKey** | Gom values theo key |
| **Combine** | Tổng hợp dữ liệu qua partial accumulator |
| **Shuffle** | Trao đổi dữ liệu giữa worker theo key |
| **Window** | Nhóm dữ liệu theo khoảng thời gian hoặc session |
| **Watermark** | Ước lượng tiến độ event time |
| **Trigger** | Quy tắc phát kết quả của window |
| **Allowed lateness** | Khoảng thời gian chấp nhận event đến muộn |
| **DirectRunner** | Runner local cho phát triển và test |
| **DataflowRunner** | Runner cho Google Cloud Dataflow |
| **FlinkRunner / SparkRunner** | Runner thực thi trên Apache Flink hoặc Spark |

## 25. Kết luận

Apache Beam cho phép mô tả pipeline dưới dạng graph logic độc lập tương đối với engine thực thi. Pipeline kết nối source, PTransform và sink; PCollection biểu diễn dữ liệu phân tán bounded hoặc unbounded; runner biến graph thành công việc trên môi trường cụ thể.

Để thiết kế pipeline tốt, cần hiểu boundedness, key, coder, shuffle, window, watermark và semantics của source/sink. Chọn runner dựa trên môi trường, feature support, khả năng vận hành và chi phí. Dùng DirectRunner để phát triển và kiểm thử logic, sau đó xác minh trên runner production. Khi tách đúng mô hình logic khỏi thực thi, pipeline dễ kiểm thử, mở rộng và vận hành hơn mà vẫn giữ semantics dữ liệu rõ ràng.
