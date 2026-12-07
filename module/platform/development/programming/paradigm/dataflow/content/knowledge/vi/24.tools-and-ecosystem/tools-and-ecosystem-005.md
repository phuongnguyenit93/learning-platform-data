# Phân biệt mô hình dataflow với dịch vụ Google Cloud Dataflow

Từ “dataflow” có thể chỉ một cách thiết kế chương trình, một mô hình lập trình dữ liệu hoặc tên một dịch vụ cloud. Ba khái niệm này liên quan nhưng không đồng nghĩa.

**Dataflow programming paradigm** là cách biểu diễn phép tính thành các node và luồng dữ liệu giữa chúng. **Apache Beam** là một mô hình lập trình và bộ SDK giúp mô tả pipeline batch hoặc streaming theo cách portable. **Google Cloud Dataflow** là dịch vụ được quản lý của Google Cloud để thực thi pipeline Apache Beam, cung cấp runner và hạ tầng vận hành trên cloud.

Nếu gọi mọi pipeline chạy trên Google Cloud Dataflow là “mô hình dataflow”, ta sẽ nhầm lẫn giữa ý tưởng kiến trúc, API lập trình và sản phẩm thực thi. Phân biệt đúng giúp chọn framework, runner, nền tảng triển khai và cách vận hành phù hợp.

Bài thuộc chương **Công cụ và hệ sinh thái** của module DATAFLOW_PROGRAMMING. Nội dung giải thích ba lớp khái niệm, mối quan hệ giữa Beam và Dataflow service, batch/stream, event time, windowing, execution graph, vận hành, bảo mật, chi phí và ví dụ Java.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích dataflow programming paradigm bằng graph node, edge và dependency.
2. Phân biệt paradigm tổng quát với framework, SDK, runner và dịch vụ cloud.
3. Mô tả vai trò của Apache Beam trong việc xây dựng pipeline portable.
4. Giải thích Google Cloud Dataflow thực thi pipeline Beam như một managed service.
5. Phân biệt PCollection, PTransform, DoFn, Pipeline và Runner.
6. Nhận biết bounded data và unbounded data trong batch/stream processing.
7. Giải thích event time, processing time, window, trigger, watermark và late data.
8. Hiểu vì sao graph logic của Beam không nhất thiết ánh xạ một-một thành worker hoặc process.
9. Chọn khi nào dùng DirectRunner để phát triển và khi nào dùng cloud runner để triển khai.
10. Đánh giá trade-off về portability, vận hành, hiệu năng, chi phí và lock-in.
11. Xây dựng ví dụ Java Beam có thể chạy bằng Dataflow runner.
12. Nhận diện các yêu cầu về IAM, network, staging, monitoring và lifecycle của job.

## 2. Ba lớp khái niệm cần phân biệt

Ba lớp thường xuất hiện cùng nhau:

| Lớp | Khái niệm | Câu hỏi nó trả lời |
| --- | --- | --- |
| Programming paradigm | Dataflow programming | Chương trình được mô hình hóa và thực thi theo quan hệ dữ liệu như thế nào? |
| Programming model/framework | Apache Beam | Developer mô tả source, transform, window và sink bằng API nào? |
| Managed execution service | Google Cloud Dataflow | Pipeline được triển khai, cấp tài nguyên, chạy và giám sát ở đâu? |

### 2.1. Dataflow programming paradigm

Dataflow là cách biểu diễn chương trình như một đồ thị:
- Node đại diện cho phép tính, operator hoặc stage.
- Edge đại diện cho dữ liệu được truyền giữa các node.
- Dependency thể hiện node nào cần dữ liệu từ node nào.
- Runtime lập lịch node khi input sẵn sàng và tài nguyên cho phép.

Mô hình này có thể dùng trong một process, trên nhiều thread hoặc trên một cụm máy phân tán. Nó không bắt buộc phải chạy trên cloud, cũng không bắt buộc dùng Apache Beam.

Ví dụ một pipeline xử lý đơn hàng:

~~~mermaid
flowchart LR
    S["Read orders"] --> V["Validate"]
    V --> E["Enrich customer"]
    E --> A["Aggregate by store"]
    A --> W["Write report"]
~~~

Graph trên mô tả luồng dữ liệu và dependency. Nó có thể được triển khai bằng Java Stream, CompletableFuture, Reactive Streams, Apache Beam hoặc một framework dataflow khác, tùy semantics và yêu cầu vận hành.

### 2.2. Apache Beam

Apache Beam cung cấp một programming model thống nhất để mô tả batch và streaming pipeline:
- Pipeline là đồ thị xử lý cấp cao.
- PCollection biểu diễn tập dữ liệu có thể hữu hạn hoặc không giới hạn.
- PTransform biến đổi PCollection.
- DoFn định nghĩa logic xử lý phần tử.
- Window, trigger và watermark mô tả cách xử lý dữ liệu theo thời gian.
- Runner chịu trách nhiệm thực thi pipeline trên một runtime cụ thể.

Beam SDK là công cụ để developer viết pipeline. Beam không đồng nghĩa với một cụm máy hoặc dịch vụ cloud cụ thể.

### 2.3. Google Cloud Dataflow

Google Cloud Dataflow là dịch vụ managed để thực thi Apache Beam pipeline trên hạ tầng Google Cloud. Dịch vụ đảm nhận nhiều phần vận hành như:
- Tiếp nhận và khởi chạy job.
- Cấp phát và quản lý worker.
- Điều phối thực thi phân tán.
- Điều chỉnh tài nguyên theo cấu hình và khả năng autoscaling.
- Theo dõi trạng thái, metric và log của job.
- Hỗ trợ các workflow batch và streaming.

Dataflow service là một nơi chạy pipeline Beam. Nó không phải định nghĩa của dataflow paradigm và cũng không phải tên khác của Apache Beam.

## 3. Kiến trúc từ code tới dịch vụ chạy

Một pipeline Beam được mô tả trong code, chuyển thành graph logic rồi giao cho runner. Nếu chọn DataflowRunner, graph được gửi tới Google Cloud Dataflow để thực thi.

~~~mermaid
flowchart TD
    A["Java application code"] --> B["Apache Beam SDK"]
    B --> C["Pipeline graph<br/>PCollection + PTransform"]
    C --> R{"Selected runner"}
    R --> D["DirectRunner<br/>local execution"]
    R --> F["Flink / Spark runner"]
    R --> G["DataflowRunner"]
    G --> S["Google Cloud Dataflow service"]
    S --> W["Managed workers"]
    W --> O["External sinks"]
~~~

Cần phân biệt:
- Code là cách developer mô tả pipeline.
- Beam graph là mô hình logic của pipeline.
- Runner chuyển graph thành kế hoạch thực thi phù hợp với engine.
- Dataflow service vận hành job và worker trên cloud.

Một transform trong code không nhất thiết trở thành một process hoặc worker riêng. Runner có thể tối ưu graph, gộp các transform tương thích, phân chia stage theo shuffle hoặc ranh giới cần thiết.

## 4. Apache Beam và Google Cloud Dataflow không phải một sản phẩm

| Tiêu chí | Apache Beam | Google Cloud Dataflow |
| --- | --- | --- |
| Bản chất | Open-source programming model và SDK | Managed cloud service/runner |
| Vai trò | Mô tả pipeline | Thực thi và vận hành pipeline |
| API developer | Java, Python, Go SDK và các abstraction của Beam | Dùng Beam SDK cùng cấu hình Dataflow runner |
| Runtime | Không tự quy định một engine duy nhất | Hạ tầng thực thi do Google Cloud quản lý |
| Portability | Có thể chạy qua các runner tương thích | Pipeline Beam chạy bằng DataflowRunner |
| Hạ tầng | Tùy runner | Worker và tài nguyên trên Google Cloud |
| Vận hành | Phụ thuộc runner được chọn | Có tích hợp job management, monitoring và autoscaling |
| Lock-in | Model hướng tới portability, nhưng connector và feature có thể khác nhau | Gắn với dịch vụ, IAM, storage, network và tích hợp Google Cloud |

### 4.1. Beam có thể chạy ở đâu?

Một pipeline Beam có thể được thực thi bằng nhiều runner:
- DirectRunner phục vụ phát triển và kiểm thử local; không đại diện đầy đủ hiệu năng hoặc semantics phân tán của production.
- Flink Runner dùng Apache Flink làm execution engine.
- Spark Runner dùng Apache Spark làm execution engine.
- Dataflow Runner gửi pipeline tới Google Cloud Dataflow.

Không phải mọi runner đều hỗ trợ giống hệt nhau cho mọi capability, connector hoặc feature. Kiểm tra ma trận capability và phiên bản SDK/runner trước khi dựa vào một tính năng cụ thể.

### 4.2. Dataflow service không thay thế Beam SDK

Developer vẫn phải mô tả:
- Source và sink.
- Transform logic.
- Key và grouping.
- Window và trigger.
- Error handling.
- Schema và serialization.

Dataflow quản lý execution environment và vận hành job. Nó không tự suy ra ý nghĩa nghiệp vụ của dữ liệu hoặc tự thiết kế pipeline đúng.

## 5. Các abstraction chính trong Apache Beam

| Abstraction | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Pipeline | Đồ thị xử lý tổng thể | Order processing |
| PCollection<T> | Tập dữ liệu được xử lý qua graph | PCollection<Order> |
| PTransform | Phép biến đổi input thành output | ParDo, GroupByKey, Count |
| DoFn | Logic xử lý phần tử trong ParDo | ValidateOrderFn |
| PBegin/PDone | Điểm bắt đầu hoặc kết thúc của transform | Read/write boundary |
| PipelineOptions | Cấu hình khi tạo và chạy pipeline | Project, region, runner |
| Runner | Thành phần thực thi graph | DirectRunner, DataflowRunner |

### 5.1. PCollection không phải List

PCollection là abstraction phân tán, không nên xem nó như một collection nằm trọn trong bộ nhớ của một JVM.

Một PCollection có thể:
- Chia thành nhiều bundle/partition.
- Được xử lý trên nhiều worker.
- Chứa dữ liệu bounded hoặc unbounded.
- Mang windowing strategy và coder/schema.
- Được materialize hoặc truyền qua các stage tùy runner.

Không nên gọi các thao tác duyệt toàn bộ PCollection theo tư duy List nếu chúng yêu cầu gom dữ liệu về một process. Hãy dùng transform phân tán như Combine, GroupByKey hoặc ParDo.

### 5.2. PTransform biểu diễn phép biến đổi

PTransform nhận một input abstraction và tạo output abstraction. Một pipeline thường nối nhiều transform:

~~~mermaid
flowchart LR
    A["PCollection<Order>"] --> B["Filter valid"]
    B --> C["Map to store key"]
    C --> D["Combine per key"]
    D --> E["PCollection<StoreTotal>"]
    E --> F["Write sink"]
~~~

Graph logic cho phép runner phân tích dependency và tối ưu cách thực thi. Developer nên biểu diễn transform theo semantics rõ ràng, tránh side effect ẩn trong code không được quản lý.

## 6. Bounded và unbounded data

Beam phân biệt dữ liệu hữu hạn và không giới hạn:

- **Bounded PCollection:** có tập phần tử hữu hạn, ví dụ file CSV đã đóng hoặc một tập dữ liệu lịch sử.
- **Unbounded PCollection:** dữ liệu tiếp tục xuất hiện theo thời gian, ví dụ message từ Pub/Sub hoặc event từ Kafka.

| Đặc điểm | Bounded | Unbounded |
| --- | --- | --- |
| Kết thúc nguồn | Có thể xác định | Không nhất thiết có |
| Mô hình phổ biến | Batch | Streaming |
| Kết quả | Có thể chốt khi input hoàn tất | Có thể cập nhật theo window/trigger |
| Thách thức | Throughput, shuffle, memory, skew | Event time, watermark, late data, state và backpressure |
| Ví dụ | Phân tích file đơn hàng ngày trước | Đếm đơn hàng đang phát sinh |

Batch và streaming không phải hai programming paradigm hoàn toàn tách biệt trong Beam. Cùng một model có thể mô tả cả bounded và unbounded collection, dù semantics và vận hành có khác nhau.

## 7. Windowing và event time trong streaming

Với dữ liệu streaming, câu hỏi không chỉ là event được nhận lúc nào mà còn là event thuộc thời điểm nghiệp vụ nào.

Các khái niệm:
- **Event time:** thời điểm sự kiện thực sự xảy ra theo timestamp của event.
- **Processing time:** thời điểm hệ thống xử lý event.
- **Window:** nhóm event theo một khoảng hoặc quy tắc thời gian.
- **Watermark:** ước lượng tiến độ hoàn tất của event time.
- **Trigger:** quy tắc phát kết quả của window.
- **Late data:** event tới sau khi hệ thống đã tiến qua mốc event time liên quan.

Ví dụ, dashboard đếm số đơn hàng theo từng phút. Một đơn xảy ra lúc 10:02 nhưng tới hệ thống lúc 10:05:
- Nếu nhóm theo processing time, đơn có thể rơi vào phút 10:05.
- Nếu nhóm theo event time, đơn thuộc window 10:02.
- Watermark và allowed lateness quyết định event muộn được chấp nhận và cập nhật kết quả tới mức nào.

~~~mermaid
flowchart TD
    E["Incoming events"] --> T["Assign event timestamps"]
    T --> W["Window by event time"]
    W --> M["Watermark / trigger"]
    M --> A["Aggregate window"]
    A --> S["Emit result or update"]
    L["Late event"] --> W
~~~

### 7.1. Fixed, sliding và session windows

- Fixed window: chia thời gian thành các khoảng không chồng lấn, ví dụ mỗi phút.
- Sliding window: các khoảng chồng lấn, ví dụ 5 phút trượt mỗi phút.
- Session window: nhóm event dựa trên khoảng im lặng giữa các event của cùng key.

Chọn window theo câu hỏi nghiệp vụ. Cùng một event có thể xuất hiện trong nhiều sliding window; điều này ảnh hưởng số lần aggregate và chi phí.

### 7.2. Watermark không phải đồng hồ chính xác

Watermark là ước lượng tiến độ event time của nguồn hoặc runtime. Nó không đảm bảo mọi event trước timestamp đó đã xuất hiện tuyệt đối. Event muộn vẫn có thể tới tùy nguồn và policy.

Nếu kết quả cần correction, sink phải hỗ trợ update/upsert hoặc biểu diễn delta. Không ghi mỗi lần trigger thành một row mới mà không xác định cách hợp nhất, nếu không tổng có thể bị đếm lặp.

## 8. Key, grouping, shuffle và aggregation

Một pipeline thường cần gom dữ liệu theo key, ví dụ tổng doanh thu theo cửa hàng. Trong Beam, dữ liệu có thể được biểu diễn dưới dạng KV<K,V> rồi áp dụng GroupByKey hoặc Combine.

- GroupByKey gom các value có cùng key.
- CombinePerKey tổng hợp theo key và cho phép runner thực hiện partial combine nếu phép tổng hợp có contract phù hợp.
- Shuffle có thể cần truyền dữ liệu qua network để đưa cùng key về đúng nơi xử lý.

~~~mermaid
flowchart LR
    A["Worker A<br/>store-1: 10, 20"] --> C["Local partial combine"]
    B["Worker B<br/>store-1: 30"] --> D["Local partial combine"]
    C --> X["Shuffle by key"]
    D --> X
    X --> R["Final combine"]
    R --> O["store-1: 60"]
~~~

Khi thiết kế CombineFn, cần bảo đảm accumulator có thể merge theo contract. Nếu phép tính phụ thuộc thứ tự hoặc không associative, không thể tùy tiện chia và gộp partial state.

### 8.1. Dataflow service và shuffle

Trong một job phân tán, shuffle là ranh giới tốn tài nguyên vì dữ liệu phải được phân phối lại theo key hoặc partition. Runner có thể tối ưu partial aggregation, fusion và stage boundaries, nhưng developer vẫn cần quan sát:
- Key cardinality.
- Hot key và skew.
- Kích thước accumulator.
- Byte shuffle.
- Worker CPU/memory.
- Thời gian chờ ở downstream.

Không phải mọi transform đều tạo network shuffle. Hãy đọc execution graph và job metrics để biết ranh giới thực tế.

## 9. Ví dụ Java: Word Count với Apache Beam

Ví dụ batch dưới đây:
1. Đọc file text.
2. Tách dòng thành từ.
3. Đếm số lần xuất hiện của mỗi từ.
4. Ghi kết quả.

~~~java
import java.util.Locale;

import org.apache.beam.sdk.Pipeline;
import org.apache.beam.sdk.io.TextIO;
import org.apache.beam.sdk.options.PipelineOptionsFactory;
import org.apache.beam.sdk.options.PipelineOptions;
import org.apache.beam.sdk.transforms.Count;
import org.apache.beam.sdk.transforms.DoFn;
import org.apache.beam.sdk.transforms.MapElements;
import org.apache.beam.sdk.transforms.ParDo;
import org.apache.beam.sdk.values.PCollection;
import org.apache.beam.sdk.values.TypeDescriptors;

public class BeamWordCount {
    static class Tokenize extends DoFn<String, String> {
        @ProcessElement
        public void process(
                @Element String line,
                OutputReceiver<String> output) {

            for (String word :
                    line.toLowerCase(Locale.ROOT).split("\\W+")) {
                if (!word.isBlank()) {
                    output.output(word);
                }
            }
        }
    }

    public static void main(String[] args) {
        PipelineOptions options =
            PipelineOptionsFactory.fromArgs(args)
                .withValidation()
                .as(PipelineOptions.class);

        Pipeline pipeline = Pipeline.create(options);

        PCollection<String> lines = pipeline.apply(
            "Read input",
            TextIO.read().from("gs://BUCKET/input.txt")
        );

        PCollection<String> words = lines.apply(
            "Tokenize lines",
            ParDo.of(new Tokenize())
        );

        PCollection<String> counts = words
            .apply("Count each word", Count.perElement())
            .apply(
                "Format counts",
                MapElements.into(TypeDescriptors.strings())
                    .via(kv -> kv.getKey() + ": " + kv.getValue())
            );

        counts.apply(
            "Write output",
            TextIO.write()
                .to("gs://BUCKET/output/word-count")
                .withSuffix(".txt")
        );

        pipeline.run();
    }
}
~~~

Đây là Beam pipeline; chưa gắn riêng với một runner. Runner được chọn qua PipelineOptions hoặc cấu hình lúc triển khai. Để chạy trên Google Cloud Dataflow, dùng DataflowRunner và DataflowPipelineOptions.

### 9.1. Chọn DataflowRunner

Cấu hình tối thiểu thường gồm:
- Project ID.
- Region.
- Temporary/staging location trên Cloud Storage.
- Runner class.
- Các quyền IAM cần thiết cho tài khoản chạy job.

Ví dụ phần cấu hình runner:

~~~java
import org.apache.beam.runners.dataflow.DataflowRunner;
import org.apache.beam.runners.dataflow.options.DataflowPipelineOptions;
import org.apache.beam.sdk.Pipeline;
import org.apache.beam.sdk.options.PipelineOptionsFactory;

DataflowPipelineOptions options =
    PipelineOptionsFactory.fromArgs(args)
        .withValidation()
        .as(DataflowPipelineOptions.class);

options.setRunner(DataflowRunner.class);
options.setProject("PROJECT_ID");
options.setRegion("REGION");
options.setTempLocation("gs://BUCKET/dataflow-temp");

Pipeline pipeline = Pipeline.create(options);
// Khai báo transforms trên pipeline.
pipeline.run();
~~~

Tên bucket, project và region là giá trị môi trường cần cung cấp. Không commit credential vào source code. Dataflow job sử dụng service account và IAM permissions để truy cập source, sink, staging và tài nguyên liên quan.

### 9.2. Chạy local với DirectRunner

Trong giai đoạn phát triển, có thể dùng DirectRunner để kiểm tra logic pipeline trên dữ liệu nhỏ. Thay runner bằng DirectRunner và dùng file local hoặc test source.

DirectRunner hữu ích cho:
- Kiểm tra transform logic.
- Unit test DoFn và CombineFn.
- Phát hiện schema/coder issue cơ bản.
- Chạy pipeline nhỏ khi phát triển.

DirectRunner không chứng minh pipeline sẽ có cùng performance, scaling, shuffle behavior hoặc mọi runtime semantics trên Dataflow service. Cần integration test và job thử trên môi trường cloud phù hợp.

## 10. Streaming pipeline với Pub/Sub và window

Một ví dụ streaming có thể đọc message từ Pub/Sub, parse thành event có timestamp, nhóm theo window và tính số lượng.

~~~java
import org.apache.beam.sdk.io.gcp.pubsub.PubsubIO;
import org.apache.beam.sdk.transforms.Count;
import org.apache.beam.sdk.transforms.ParDo;
import org.apache.beam.sdk.transforms.WithKeys;
import org.apache.beam.sdk.transforms.windowing.FixedWindows;
import org.apache.beam.sdk.transforms.windowing.Window;
import org.apache.beam.sdk.values.KV;
import org.apache.beam.sdk.values.PCollection;
import org.joda.time.Duration;

PCollection<String> messages = pipeline.apply(
    "Read events",
    PubsubIO.readStrings()
        .fromSubscription(
            "projects/PROJECT_ID/subscriptions/orders-sub"
        )
);

PCollection<OrderEvent> events = messages.apply(
    "Parse events",
    ParDo.of(new ParseOrderEvent())
);

PCollection<KV<String, Long>> countsPerMinute = events
    .apply(
        "Window by event time",
        Window.into(
            FixedWindows.of(Duration.standardMinutes(1))
        )
    )
    .apply(
        "Key by store",
        WithKeys.of((OrderEvent event) -> event.storeId())
    )
    .apply("Count by store", Count.perKey());
~~~

Đây là ví dụ minh họa transform; cần định nghĩa OrderEvent, ParseOrderEvent, timestamp policy và sink trong ứng dụng thực tế. ParseOrderEvent phải phát OrderEvent với event timestamp lấy từ payload (ví dụ dùng outputWithTimestamp) trước khi windowing. Nếu không, window có thể dùng timestamp mặc định không phù hợp với nghiệp vụ. Count.perKey đếm số event theo store trong từng window; nếu cần tổng doanh thu, chuyển sang KV<storeId, amount> rồi dùng Combine.perKey với phép cộng phù hợp.

### 10.1. Trigger và allowed lateness

Window không tự quyết định đầy đủ thời điểm phát kết quả. Trigger quy định khi nào phát pane; allowed lateness xác định khoảng thời gian hệ thống tiếp tục chấp nhận event tới trễ cho window đã qua watermark.

Một dashboard có thể phát kết quả sớm rồi cập nhật lại khi late event tới. Một báo cáo tài chính có thể cần policy chốt dữ liệu chặt hơn và quy trình correction rõ ràng.

### 10.2. Streaming state và timer

Một số phép xử lý cần giữ state theo key hoặc đặt timer. State có lifecycle và chi phí:
- State size tăng khi key cardinality cao.
- TTL/cleanup phải phù hợp với nghiệp vụ.
- Timer gắn với event time hoặc processing time có semantics khác nhau.
- Rescale và recovery cần lưu/khôi phục state.
- Late data có thể cập nhật state sau lần emit trước.

Đừng giữ state vô hạn chỉ vì nguồn không có điểm kết thúc.

## 11. Từ Beam graph tới execution graph

Beam graph là mô hình logic. Runner có thể tối ưu thành execution graph khác với cấu trúc code ban đầu.

Các tối ưu có thể gồm:
- Fusion: gộp các transform có thể chạy cùng stage.
- Partial aggregation: tổng hợp cục bộ trước shuffle.
- Parallelization: chia bundle và phân phối tới worker.
- Shuffle: repartition dữ liệu theo key.
- Scheduling: lập lịch stage theo dependency và tài nguyên.

Vì vậy:
- Một transform không nhất thiết tương ứng một worker.
- Một worker có thể thực hiện nhiều transform fused.
- Một stage có thể dùng nhiều worker.
- Số node trong code không cho biết chính xác số process hoặc chi phí network.

Khi điều tra hiệu năng, xem execution graph/job graph và metrics của runner, thay vì suy ra từ số lượng dòng code.

## 12. Google Cloud Dataflow quản lý job như thế nào?

Ở mức tổng quát, vòng đời job gồm:

1. Developer tạo Beam pipeline và cấu hình Dataflow runner.
2. Client validate options, đóng gói dependency và submit job.
3. Dataflow service tiếp nhận job và chuẩn bị execution environment.
4. Worker được cấp phát theo cấu hình và chính sách autoscaling.
5. Runner phân phối bundle/stage tới worker.
6. Worker đọc source, xử lý transform và ghi sink.
7. Service thu thập trạng thái, metric, log và điều phối lifecycle.
8. Job hoàn tất, bị lỗi, bị drain hoặc bị hủy theo yêu cầu.

~~~mermaid
sequenceDiagram
    participant App as Beam application
    participant API as Dataflow service
    participant W as Managed workers
    participant S as Source / Sink
    App->>API: Submit pipeline graph
    API->>API: Validate and prepare job
    API->>W: Provision and schedule
    W->>S: Read input
    W->>W: Execute transforms
    W->>S: Write output
    W-->>API: Progress and metrics
    API-->>App: Job status
~~~

Các bước chi tiết phụ thuộc loại job, runner configuration, connector và tính năng Dataflow đang sử dụng. Mô hình trên giúp phân biệt trách nhiệm của ứng dụng Beam và dịch vụ thực thi.

## 13. Autoscaling và resource management

Dataflow có thể điều chỉnh worker theo workload và cấu hình autoscaling. Điều này giúp hệ thống thích nghi khi throughput thay đổi, nhưng không loại bỏ giới hạn của source, sink hoặc một key nóng.

Các yếu tố ảnh hưởng:
- Số lượng và kích thước bundle.
- CPU và memory mỗi worker.
- Parallelism của transform.
- Shuffle volume.
- Key skew.
- Throughput của Pub/Sub, BigQuery, database hoặc API.
- Giới hạn quota và network.
- Startup time và thời gian scale worker.

### 13.1. Autoscaling không chữa được hot key

Nếu một key chiếm phần lớn dữ liệu và mọi record của key đó phải đi qua một aggregation state duy nhất, tăng số worker không tự chia được công việc theo semantics. Có thể cần salting, hai tầng aggregation hoặc thiết kế lại partition key nếu phép toán cho phép merge.

### 13.2. Scale source và sink cùng pipeline

Worker có thể xử lý nhanh hơn source cấp dữ liệu hoặc sink nhận kết quả. Khi đó bottleneck nằm ngoài worker. Theo dõi lag, retry, throttling và throughput ở từng connector.

Không tăng worker liên tục khi database đang bị giới hạn connection hoặc quota. Điều đó có thể làm tải downstream tệ hơn.

## 14. Reliability, retry và side effect

Một pipeline phân tán có thể gặp:
- Worker restart.
- Network timeout.
- Source redelivery.
- Sink tạm thời unavailable.
- Bundle retry.
- Job update hoặc drain.
- Duplicate event.

Do đó, transform nên tránh side effect không kiểm soát. Nếu một DoFn gọi API thanh toán, retry có thể khiến cùng nghiệp vụ được gọi lại.

Các hướng thiết kế:
- Dùng idempotency key ổn định.
- Ghi output theo upsert hoặc transaction phù hợp.
- Tách validation và computation khỏi side effect.
- Đưa lỗi record vào dead-letter path khi nghiệp vụ cho phép.
- Định nghĩa retry policy và giới hạn số lần thử.
- Theo dõi duplicate, retry và lỗi sink.

Không suy ra exactly-once end-to-end chỉ từ việc runner hỗ trợ processing guarantee nhất định. Source, transform, sink và side effect bên ngoài đều có semantics riêng. Hãy xác định guarantee thực tế của toàn đường đi dữ liệu.

## 15. Testing và phát triển pipeline

Nên kiểm thử theo nhiều lớp:

| Loại test | Mục tiêu |
| --- | --- |
| Unit test DoFn | Kiểm tra logic xử lý một record |
| Unit test CombineFn | Kiểm tra accumulator và merge |
| Pipeline test | Kiểm tra chuỗi transform với dữ liệu nhỏ |
| Window/trigger test | Kiểm tra event time, late data và pane |
| Serialization/coder test | Kiểm tra schema và khả năng encode/decode |
| Integration test | Kiểm tra source/sink thật hoặc môi trường giả lập |
| Runner test | Xác minh pipeline trên runner mục tiêu |
| Load test | Đo throughput, latency, skew và resource |

DirectRunner phù hợp với vòng phản hồi nhanh nhưng không thay thế integration test trên Dataflow. Các vấn đề như IAM, quota, network, worker startup, shuffle và autoscaling chỉ được kiểm tra đầy đủ trong môi trường gần production.

### 15.1. Test tính đúng đắn của CombineFn

Nếu CombineFn được chia partial và merge theo thứ tự khác nhau, hãy kiểm tra:
- Identity accumulator.
- Merge hai accumulator.
- Merge theo nhiều cách phân nhóm.
- Kết quả có ổn định theo contract hay không.
- Overflow và precision.
- Empty input.

### 15.2. Test late data

Tạo event với event timestamp cũ nhưng processing time mới. Kiểm tra watermark, trigger, allowed lateness và sink update. Đừng chỉ test các event tới đúng thứ tự timestamp.

## 16. Monitoring và vận hành

Dataflow job cần được quan sát cả ở mức pipeline và từng transform.

Các nhóm metric quan trọng:
- Job state và worker count.
- Element throughput.
- System lag hoặc data freshness.
- Processing latency.
- CPU/memory utilization.
- Shuffle bytes và shuffle time.
- Bundle processing time.
- Failed/retried bundles.
- User counter và distribution.
- Source backlog và sink throttling.

Log cần có job ID, transform name, key/partition context ở mức an toàn và correlation ID. Tránh log toàn bộ payload nhạy cảm hoặc secret.

### 16.1. Tìm bottleneck theo graph

Khi pipeline chậm:
1. Xác định stage có processing time hoặc backlog cao.
2. Kiểm tra source có cấp đủ dữ liệu không.
3. Kiểm tra shuffle và skew.
4. Kiểm tra worker CPU/memory.
5. Kiểm tra sink throttling.
6. Kiểm tra retry, exception và hot key.
7. Thay đổi một yếu tố rồi đo lại.

Không nên mặc định tăng worker là giải pháp đầu tiên. Bottleneck có thể nằm ở một transform không song song hóa được hoặc ở hệ thống ngoài.

## 17. Bảo mật và quyền truy cập

Một Dataflow job thường truy cập nhiều tài nguyên:
- Cloud Storage cho staging/temp hoặc file.
- Pub/Sub cho streaming source/sink.
- BigQuery hoặc storage/database cho output.
- Artifact/container registry hoặc dependency location.
- Network/VPC và private endpoint.

Cần phân biệt:
- Danh tính người submit job.
- Service account mà worker dùng khi chạy.
- Quyền truy cập source/sink.
- Quyền đọc artifact và ghi staging/temp.
- Quyền quản trị job và xem log/metric.

Áp dụng least privilege, dùng service account phù hợp, quản lý secret qua secret manager và tránh lưu credential thô trong PipelineOptions hoặc source code.

## 18. Chi phí và trade-off khi dùng Google Cloud Dataflow

Managed service giảm công việc quản lý cluster nhưng không loại bỏ chi phí hạ tầng.

Các yếu tố chi phí có thể gồm:
- Worker compute và thời gian chạy.
- Memory/CPU configuration.
- Shuffle và data movement.
- Storage staging/temp.
- Streaming-specific resources hoặc engine options.
- Network transfer.
- Logging, monitoring và dịch vụ source/sink.
- Job idle hoặc worker giữ tài nguyên lâu hơn cần thiết.

### 18.1. Khi nào Dataflow phù hợp?

- Pipeline batch hoặc streaming cần chạy phân tán.
- Tổ chức đã dùng Google Cloud và cần tích hợp Pub/Sub, BigQuery, Cloud Storage.
- Muốn giảm công sức tự quản lý cluster/worker.
- Cần autoscaling và job monitoring do dịch vụ cung cấp.
- Muốn dùng Beam model để mô tả pipeline portable, đồng thời chọn Dataflow làm runner production.

### 18.2. Khi nào cân nhắc lựa chọn khác?

- Workload nhỏ có thể chạy đơn giản trong một ứng dụng.
- Tổ chức cần kiểm soát sâu runtime/cluster và đã vận hành Flink hoặc Spark.
- Pipeline phụ thuộc connector hoặc feature chỉ có trên một runner khác.
- Yêu cầu latency, network topology hoặc deployment model không phù hợp dịch vụ managed.
- Chi phí managed service không phù hợp workload hoặc pattern sử dụng.

Đánh giá dựa trên workload, kỹ năng vận hành, portability, feature support, latency, throughput, security và tổng chi phí. Không chọn chỉ vì một sản phẩm có tên trùng với khái niệm kiến trúc.

## 19. Bảng so sánh: dataflow paradigm, Beam và Cloud Dataflow

| Câu hỏi | Dataflow paradigm | Apache Beam | Google Cloud Dataflow |
| --- | --- | --- | --- |
| Đây là gì? | Mô hình thiết kế/thực thi | Programming model và SDK | Managed execution service |
| Có phải sản phẩm cloud? | Không | Không bắt buộc | Có |
| Có API Java? | Không có API duy nhất | Có Beam Java SDK | Dùng Beam SDK với Dataflow runner |
| Có graph? | Có, ở mức khái niệm | Có pipeline graph | Thực thi graph đã được runner lập kế hoạch |
| Có batch/stream? | Tùy hệ thống | Có model bounded/unbounded | Hỗ trợ pipeline batch và streaming |
| Quản lý worker? | Runtime quyết định | Runner quyết định | Dịch vụ quản lý |
| Có thể chạy local? | Có thể | DirectRunner | Không phải mục tiêu của managed service |
| Portability? | Không phụ thuộc sản phẩm | Có nhiều runner, nhưng feature khác nhau | Gắn với Google Cloud runtime và tích hợp |

## 20. Lỗi hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế | Cách sửa |
| --- | --- | --- |
| Dataflow paradigm chính là Google Cloud Dataflow | Một bên là paradigm, một bên là dịch vụ | Phân biệt kiến trúc và sản phẩm |
| Beam và Dataflow là cùng một thứ | Beam mô tả pipeline; Dataflow chạy pipeline | Tách SDK và runner |
| Mọi Beam pipeline chạy ở đâu cũng giống nhau | Runner capability và semantics có thể khác | Kiểm tra capability matrix |
| PCollection là List | PCollection là abstraction phân tán/bounded hoặc unbounded | Dùng transform phân tán |
| Một transform tương ứng một worker | Runner có thể fusion và tối ưu graph | Xem execution graph |
| Autoscaling luôn giải quyết chậm | Hot key, sink throttle và source lag vẫn có thể giới hạn | Xác định bottleneck |
| Event time bằng processing time | Event có thể đến trễ hoặc lệch thứ tự | Dùng timestamp, watermark và window policy |
| Retry đồng nghĩa không có duplicate | Side effect ngoài có thể được gọi lại | Idempotency và transaction |
| DirectRunner chứng minh production behavior | Local runner không mô phỏng đầy đủ phân tán | Integration/load test trên runner mục tiêu |
| Managed service không cần vận hành | Vẫn cần IAM, monitoring, quota, cost và schema management | Thiết kế operational ownership |

## 21. Bài tập thực hành

Một nền tảng thương mại điện tử nhận OrderCreated event từ Pub/Sub, cần tính doanh thu theo cửa hàng trong từng phút và ghi kết quả vào BigQuery. Nhóm phát triển đang cân nhắc dùng Java Beam và Google Cloud Dataflow.

Yêu cầu:

1. Giải thích phần nào của giải pháp là dataflow paradigm, phần nào là Beam và phần nào là Cloud Dataflow.
2. Vẽ graph từ Pub/Sub source qua parse, validation, event-time window, aggregation tới BigQuery sink.
3. Xác định PCollection bounded hay unbounded.
4. Chọn timestamp event và giải thích khác biệt giữa event time và processing time.
5. Thiết kế fixed window một phút, watermark, trigger và allowed lateness phù hợp.
6. Chọn CombinePerKey hay GroupByKey rồi tự reduce; giải thích trade-off.
7. Nêu cách xử lý event đến trễ sau khi dashboard đã nhận kết quả đầu tiên.
8. Đề xuất idempotency/upsert policy ở sink để xử lý retry.
9. Xác định quyền IAM/service account cần thiết cho source, sink và staging.
10. Đề xuất metric phát hiện source backlog, hot key, shuffle bottleneck và sink throttling.
11. Mô tả cách chạy unit test bằng DirectRunner rồi integration test trên Dataflow.
12. So sánh Dataflow service với Flink runner trong trường hợp tổ chức muốn tự quản lý runtime.

### Gợi ý đối chiếu

- Dataflow paradigm là graph dữ liệu; Beam là SDK/model; Dataflow service là managed runner trên Google Cloud.
- Pub/Sub tạo unbounded PCollection; event timestamp cần được gán trước windowing.
- Window một phút nhóm theo event time; watermark và allowed lateness quyết định xử lý late event.
- CombinePerKey phù hợp aggregate mergeable; GroupByKey cần khi phải xử lý toàn bộ values theo key.
- Late event có thể tạo update/correction; sink cần upsert hoặc delta semantics.
- Retry có thể lặp side effect; dùng idempotency key và transaction/upsert.
- IAM cần least privilege cho worker service account và tài nguyên tương ứng.
- Metrics cần theo dõi throughput, lag, shuffle, skew, worker resources, retry và sink latency.
- DirectRunner hỗ trợ test nhanh; Dataflow integration test xác minh runtime/cloud behavior.
- Flink runner có thể phù hợp khi cần tự quản lý engine hoặc hạ tầng; so sánh cả vận hành và feature support.

## 22. Ghi nhớ

- Dataflow programming paradigm mô hình hóa computation thành graph node, edge và data dependency.
- Apache Beam là programming model/SDK thống nhất cho batch và streaming pipeline.
- Google Cloud Dataflow là managed service/runner thực thi Beam pipeline trên Google Cloud.
- Beam pipeline có thể chạy trên nhiều runner; capability và semantics có thể khác.
- PCollection không phải List; nó biểu diễn dữ liệu phân tán, bounded hoặc unbounded.
- PTransform và DoFn mô tả phép biến đổi; runner lập execution plan và tối ưu graph.
- Streaming cần event time, processing time, window, trigger, watermark và late-data policy.
- CombinePerKey, GroupByKey và shuffle ảnh hưởng hiệu năng, memory và network.
- Autoscaling không tự giải quyết hot key, sink throttling hoặc source bottleneck.
- Retry và processing guarantee không tự bảo đảm side effect ngoài là exactly-once; cần idempotency/transaction.
- DirectRunner hữu ích cho local test nhưng không thay integration test trên Dataflow.
- Managed service vẫn cần quản lý IAM, service account, network, quota, monitoring và chi phí.

Khi lựa chọn công nghệ, hãy xác định rõ **mình đang chọn mô hình lập trình, SDK mô tả pipeline hay dịch vụ thực thi**. Dataflow paradigm giúp tư duy về dependency; Beam cung cấp cách diễn đạt pipeline portable; Google Cloud Dataflow cung cấp môi trường managed để vận hành pipeline đó.
