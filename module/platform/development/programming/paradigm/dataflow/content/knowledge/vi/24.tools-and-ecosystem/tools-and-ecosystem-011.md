# Giới hạn khi chuyển một thiết kế giữa các nền tảng

> **Ý chính:** Apache Beam giúp mô tả pipeline bằng một mô hình lập trình chung, nhưng khả năng chuyển một thiết kế giữa các runner không có nghĩa mọi runner sẽ hỗ trợ cùng tính năng, tạo cùng execution plan, có cùng delivery guarantee hoặc đạt cùng hiệu năng. Portability cần được đánh giá ở nhiều lớp: API và transform, semantics dữ liệu, connector, window/state/timer, coder, môi trường runtime, vận hành, bảo mật và chi phí. Một pipeline chỉ thực sự có thể chuyển nền tảng khi các hợp đồng quan trọng của nó được xác minh trên runner đích.

Bài học thuộc chương **Công cụ và hệ sinh thái** của module **DATAFLOW_PROGRAMMING**. Module nghiên cứu mô hình dataflow, pipeline, quan hệ phụ thuộc, lập lịch, backpressure, xử lý phân tán và các cách hiện thực bằng CompletableFuture hoặc Reactive Streams. Trong bối cảnh Apache Beam, bài này tập trung vào giới hạn khi chuyển một thiết kế giữa DirectRunner, DataflowRunner, FlinkRunner, SparkRunner hoặc một môi trường thực thi khác. Mục tiêu là biết phần nào thuộc mô hình Beam, phần nào phụ thuộc runner, và cách kiểm chứng trước khi migration.

## 1. Portability không chỉ là biên dịch thành công

Một pipeline có thể biên dịch với Beam SDK nhưng vẫn không chạy được trên runner đích vì runner thiếu capability cần thiết, connector không tương thích hoặc cấu hình triển khai chưa đầy đủ.

Ngay cả khi job chạy thành công, hành vi vận hành vẫn có thể khác:
- Transform được fusion thành stage khác nhau.
- Shuffle và serialization tạo chi phí network khác nhau.
- Parallelism, worker sizing và autoscaling khác nhau.
- Window trigger, state, timer hoặc late-data behavior có thể có giới hạn theo runner/version.
- Source/sink có delivery semantics và checkpoint integration khác nhau.
- Logging, metrics, IAM, network và secret management khác nhau.

~~~mermaid
flowchart TD
    D["Beam pipeline design"] --> A["API and transform portability"]
    A --> S["Data semantics portability"]
    S --> I["IO and delivery portability"]
    I --> R["Runtime and deployment portability"]
    R --> O["Operations and security portability"]
    O --> P["Performance and cost portability"]
~~~

Vì vậy, portability không phải một thuộc tính yes/no. Cần xác định lớp nào có thể chuyển, lớp nào cần adapter hoặc cấu hình riêng, và lớp nào buộc phải thay đổi thiết kế.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Beam programming model với capability của runner.
2. Đánh giá portability ở lớp API, semantics, IO, runtime và vận hành.
3. Nhận diện khác biệt của bounded/unbounded, window, trigger, state và timer.
4. Kiểm tra coder, schema, key và serialization khi đổi môi trường.
5. Phân tích delivery guarantee, retry và side effect của source/sink.
6. Tránh phụ thuộc vào local state, filesystem, thứ tự hoặc cấu hình riêng runner.
7. Lập capability matrix và kế hoạch kiểm thử migration.
8. Chọn điểm đánh đổi giữa portability, hiệu năng và tính năng nền tảng.

## 2. Beam tách mô hình logic khỏi runner

Beam SDK cung cấp API để xây dựng graph gồm Pipeline, PCollection và PTransform. Runner nhận graph rồi chuyển thành công việc thực thi trên môi trường cụ thể.

| Thành phần | Vai trò | Phụ thuộc nền tảng đến mức nào? |
| --- | --- | --- |
| Pipeline graph | Mô tả quan hệ source, transform và sink | Thường có tính portable cao |
| PCollection | Mô tả tập dữ liệu bounded/unbounded | Semantics chung, chi tiết runtime có thể khác |
| PTransform | Mô tả phép biến đổi | Cần runner hỗ trợ transform/capability tương ứng |
| DoFn | Logic xử lý phần tử | Có thể portable nếu tuân thủ contract và runtime |
| IO connector | Đọc/ghi nguồn và đích | Phụ thuộc connector, runner và dịch vụ |
| PipelineOptions | Cấu hình job | Thường có phần chung và phần riêng runner |
| Runner | Thực thi graph | Gắn với môi trường triển khai |

Một graph có thể dùng cùng code transform trên nhiều runner, nhưng không có nghĩa runner sẽ dùng cùng cách phân vùng, scheduling, fusion hoặc resource.

### 2.1. Graph construction không phải execution plan

Lời gọi apply tạo graph logic. Runner mới quyết định cách triển khai graph thành stage, bundle, worker, shuffle và checkpoint.

Không nên dùng thứ tự gọi apply trong source code để suy ra thứ tự xử lý toàn cục. PCollection phân tán không mặc định có thứ tự như List.

### 2.2. Portability của API và portability của behavior

- **API portability:** code dùng API Beam chung và biên dịch với SDK.
- **Graph portability:** runner hiểu các transform và có thể tạo execution plan.
- **Semantic portability:** kết quả đáp ứng cùng hợp đồng nghiệp vụ, timestamp, window, ordering và failure behavior.
- **Operational portability:** job có thể triển khai, quan sát, bảo mật và khôi phục trên môi trường mới.
- **Performance portability:** đạt throughput, latency và cost phù hợp.

Đạt lớp API chưa chứng minh các lớp còn lại.

## 3. Lập capability matrix trước khi migration

Trước khi chuyển runner, hãy liệt kê feature thực sự mà graph đang sử dụng và kiểm tra hỗ trợ theo phiên bản Beam SDK, runner, connector và môi trường.

| Capability cần kiểm tra | Câu hỏi |
| --- | --- |
| Core transforms | Runner có hỗ trợ các transform trong graph không? |
| Unbounded source | Có đọc streaming source và checkpoint tiến độ không? |
| Event time/window | Có hỗ trợ window, trigger và allowed lateness cần thiết không? |
| Stateful processing | Có hỗ trợ state và timer đang sử dụng không? |
| Splittable DoFn | Có hỗ trợ mô hình source/transform cần split động không? |
| Side input/output | Có giới hạn về kích thước, window mapping hoặc materialization không? |
| Coder/schema | Kiểu dữ liệu và coder có được hỗ trợ, ổn định không? |
| IO connector | Connector có tương thích với runner và phiên bản đích không? |
| Metrics | Metric tùy biến và hệ thống export có hoạt động không? |
| Retry/checkpoint | Failure recovery và commit semantics có đáp ứng yêu cầu không? |
| Deployment | SDK harness, artifact, container và dependency có tương thích không? |

Không nên dựa vào một bảng capability cũ hoặc tên runner chung. Tính năng có thể thay đổi theo phiên bản SDK, runner, connector và cấu hình. Ghi lại nguồn xác minh, phiên bản đã thử và giới hạn còn lại.

## 4. DirectRunner không phải bản mô phỏng production

DirectRunner hữu ích để phát triển, debug và kiểm thử transform với dữ liệu nhỏ. Nó không đại diện đầy đủ cho hành vi của runner phân tán.

Các khác biệt có thể xuất hiện ở:
- Số worker và mức parallelism.
- Shuffle qua network.
- Bundle size và fusion.
- Checkpoint, retry và recovery.
- Autoscaling và worker lifecycle.
- Connector authentication và network.
- State backend, timer và watermark.
- Resource limit và throughput.

Một test DirectRunner pass chỉ cho thấy pipeline chạy được trong môi trường test đó. Trước khi migration, phải chạy integration test và load test trên runner đích.

## 5. Transform chung và transform phụ thuộc runner

Các transform cốt lõi như MapElements, FlatMapElements, Filter, ParDo, GroupByKey, Combine, Flatten và Window thường là điểm bắt đầu tốt cho graph portable. Tuy vậy, capability cụ thể vẫn cần kiểm tra theo runner/version.

Rủi ro tăng khi dùng:
- Transform chỉ có trong một SDK extension hoặc runner.
- Connector phụ thuộc dịch vụ cloud cụ thể.
- Native library chỉ có trong một image.
- Custom transform dựa vào API nội bộ của runtime.
- Tính năng state/timer mới chưa được runner khác hỗ trợ.
- External transform cần expansion service riêng.

### 5.1. Tách logic nghiệp vụ khỏi adapter nền tảng

Một cách tổ chức tốt là giữ logic nghiệp vụ trong transform độc lập và đặt phần phụ thuộc nền tảng ở boundary.

~~~mermaid
flowchart LR
    S["Portable domain transforms"] --> A["Source adapter"]
    S --> B["Sink adapter"]
    A --> R1["Runner A IO"]
    A --> R2["Runner B IO"]
    B --> W1["Runner A sink"]
    B --> W2["Runner B sink"]
~~~

Ví dụ, logic chuẩn hóa đơn hàng không nên biết dữ liệu đến từ Kafka hay Pub/Sub. Source adapter chịu trách nhiệm đọc, gắn timestamp và tạo PCollection theo contract chung. Sink adapter chịu trách nhiệm ghi theo semantics của hệ thống đích.

Không nên trừu tượng hóa mọi khác biệt bằng một interface quá chung. Nếu hai nền tảng có delivery hoặc transaction semantics khác nhau, adapter phải thể hiện rõ khác biệt đó.

## 6. Bounded và unbounded data khi đổi runner

Bounded PCollection biểu diễn dữ liệu có điểm kết thúc; unbounded PCollection có thể tiếp tục nhận phần tử.

Một pipeline batch có thể chạy tốt trên local runner nhưng khi đổi sang streaming runner cần xem lại:
- Source có khả năng split và đọc song song không?
- Offset hoặc cursor có được checkpoint không?
- Event timestamp được tạo ở đâu?
- Watermark được phát triển từ source như thế nào?
- Window và trigger có kết quả đúng không?
- Sink có xử lý update hoặc late result không?

Đổi một nguồn file bounded sang topic unbounded không chỉ là thay một IO transform. Nó làm thay đổi lifecycle của dữ liệu và cách xác định kết quả cuối.

### 6.1. Không giả định unbounded pipeline sẽ kết thúc

Một streaming job thường chạy lâu dài. Global aggregation hoặc terminal behavior phù hợp với batch có thể không phù hợp khi input không kết thúc.

Hãy xác định rõ output là:
- Một kết quả cuối cùng khi nguồn kết thúc.
- Các pane cập nhật theo window.
- Một snapshot định kỳ.
- Một luồng delta liên tục.

## 7. Window, watermark và trigger là điểm nhạy cảm

Windowing là một phần quan trọng của semantics streaming. Khi đổi runner, phải xác minh toàn bộ hợp đồng:
- Window type: fixed, sliding hay session.
- Timestamp source và timestamp assignment.
- Watermark behavior.
- Trigger và early/late firing.
- Accumulation mode.
- Allowed lateness.
- Timestamp combiner.
- Cleanup và state retention.

~~~mermaid
flowchart LR
    E["Events with event time"] --> W["Window assignment"]
    W --> T["Trigger and watermark"]
    T --> P["Pane outputs"]
    P --> S["Sink with update semantics"]
~~~

Hai runner có thể đều hỗ trợ windowing nhưng khác nhau về khả năng, cấu hình hoặc cách vận hành một tính năng cụ thể. Không nên suy ra cùng output timing chỉ từ việc cùng dùng FixedWindows.

### 7.1. Event time và processing time

Nếu nghiệp vụ dựa vào lúc sự kiện xảy ra, timestamp phải được gắn từ nguồn đáng tin cậy. Khi chuyển runner, không để timestamp vô tình đổi sang thời điểm worker nhận record.

Nếu timestamp sai, watermark và late-data policy cũng sai dù transform logic giống nhau.

### 7.2. Sink phải hiểu pane/update

Nếu trigger phát nhiều pane cho một window, sink cần biết output là:
- Append-only event.
- Upsert theo key/window.
- Delta cần cộng dồn.
- Snapshot thay thế kết quả cũ.

Một sink chỉ hỗ trợ append có thể tạo dữ liệu trùng nếu pipeline phát lại pane cập nhật mà không có dedup hoặc update key.

## 8. Stateful DoFn và timer

Stateful processing phụ thuộc vào key, window, state coder, timer domain và lifecycle. Runner cần hỗ trợ những capability này và lưu/khôi phục state đúng contract.

Trước khi chuyển runner, kiểm tra:
1. Key có deterministic coder không?
2. State thuộc key và window nào?
3. State type có được hỗ trợ không?
4. Timer theo event time hay processing time?
5. Timer có thể được khôi phục sau failure không?
6. Late event có thể thay đổi state đã phát không?
7. Cleanup và TTL có tương thích không?
8. State schema có migration khi đổi version không?

Không dùng static field, singleton hoặc local map trong DoFn để lưu state phân tán. Worker có thể bị thay thế, bundle được retry và cùng key có thể được xử lý ở worker khác.

Nếu chỉ cần aggregate có thể merge, Combine thường portable và dễ tối ưu hơn stateful custom logic.

## 9. Coder, schema và serialization

PCollection được phân phối qua worker, shuffle hoặc checkpoint nên dữ liệu cần được serialize. Coder ảnh hưởng cả correctness lẫn hiệu năng.

Khi chuyển nền tảng, cần kiểm tra:
- Coder được suy luận hay khai báo tường minh?
- Key coder có deterministic không?
- Cùng một logical key có cùng encoding không?
- Class Java có phụ thuộc serialization nội bộ không?
- Schema evolution xử lý field thêm/bỏ/đổi kiểu thế nào?
- Null, timezone, decimal và precision được biểu diễn ra sao?
- Runtime có cùng dependency và class definition không?

### 9.1. Key encoding phải ổn định

GroupByKey và stateful processing cần so sánh key nhất quán. Một coder không deterministic có thể làm cùng một logical key có biểu diễn khác nhau, ảnh hưởng grouping hoặc state lookup.

Dùng key type bất biến, quy tắc canonical rõ ràng và coder đã kiểm thử. Không dùng object mutable hoặc identity của object làm business key.

### 9.2. Schema evolution

Nếu producer và consumer triển khai khác thời điểm, schema có thể lệch version. Cần xác định compatibility:
- Field mới có default hay optional?
- Field bị đổi tên có mapping không?
- Thay đổi enum có làm consumer cũ lỗi không?
- Coder cũ có đọc được dữ liệu mới không?
- Replay từ dữ liệu lịch sử có còn hợp lệ không?

Đổi runner thường là thời điểm phát hiện schema coupling đã tồn tại từ trước.

## 10. Source và sink connector không portable tuyệt đối

IO connector phụ thuộc vào dịch vụ nguồn/đích và capability của runner.

Ví dụ, KafkaIO, PubsubIO, TextIO hoặc connector database có thể khác về:
- Authentication và credential.
- Network route và firewall.
- Partition discovery.
- Offset/checkpoint integration.
- Timestamp và watermark.
- Retry và duplicate behavior.
- Transaction/commit semantics.
- Parallel read/write và throughput.
- Connector version và dependency.

Một source connector hoạt động trên runner A không chứng minh nó có thể chạy trên runner B với cùng semantics. Phải xác minh connector có hỗ trợ runner đích hay không.

### 10.1. Delivery guarantee là thuộc tính của toàn đường đi

Không nên gắn nhãn exactly-once cho toàn pipeline chỉ vì một source hoặc runner có checkpoint. Cần xét:
- Source replay và offset commit.
- Runner checkpoint/recovery.
- Transform side effect.
- Sink transaction/commit.
- Idempotency hoặc dedup.
- Retry khi worker lỗi sau khi side effect đã xảy ra.

Nếu một đoạn chỉ at-least-once, toàn đường đi có thể tạo duplicate trừ khi sink hoặc ứng dụng xử lý idempotent.

### 10.2. Idempotent sink

Một sink upsert theo event ID hoặc business key thường dễ kiểm soát retry hơn append mù. Tuy nhiên, key và version phải phản ánh đúng semantics để update cũ không ghi đè dữ liệu mới.

Với side effect không thể transaction cùng runner, cân nhắc outbox, idempotency key hoặc reconciliation.

## 11. Side input, side output và dữ liệu phụ

Side input có thể được materialize hoặc phân phối theo window; cách triển khai và giới hạn kích thước có thể khác giữa runner.

Trước khi chuyển, kiểm tra:
- Side input có bounded hay unbounded?
- Kích thước có nằm trong giới hạn runner không?
- Window mapping có đúng không?
- Có phải cập nhật lookup data thường xuyên không?
- Worker có cần cache cục bộ không?
- Cache có thể stale giữa các worker không?

Nếu lookup dataset lớn hoặc thay đổi liên tục, side input có thể không còn phù hợp. Có thể cần join phân tán, keyed state hoặc external lookup service.

Side output cũng cần kiểm tra cách sink, error routing và retry hoạt động trên môi trường mới.

## 12. Splittable DoFn và parallelization

Splittable DoFn cho phép một công việc được chia thành restriction nhỏ hơn để xử lý song song hoặc tiếp tục dần. Đây là capability cần kiểm tra kỹ vì runner phải hỗ trợ cách split, checkpoint và resume tương ứng.

Đối với source lớn:
- Kiểm tra khả năng chia source thành partition.
- Kiểm tra restriction tracker và progress reporting.
- Kiểm tra runner có hỗ trợ SDF version đang dùng.
- Đo độ cân bằng giữa các restriction.
- Xác minh resume sau worker failure.

Không nên giả định mọi runner xử lý custom source hoặc SDF theo cùng cách. Nếu portability quan trọng, ưu tiên IO connector có hỗ trợ rõ ràng trên runner đích.

## 13. SDK harness, dependency và runtime environment

Beam có thể tách runner khỏi SDK harness, nhưng việc triển khai vẫn cần môi trường tương thích.

Các khác biệt thường gặp:
- Java/Python SDK version.
- Beam SDK version và runner version.
- JDK/Python runtime.
- Dependency graph và thư viện native.
- Container image và architecture.
- Classpath/module conflicts.
- Artifact staging và package access.
- Startup time và worker initialization.
- Environment variable và local file assumption.

### 13.1. Không dựa vào filesystem cục bộ của worker

Worker có thể chạy trên máy/container khác nhau và filesystem có lifecycle riêng. Không dùng đường dẫn cục bộ để trao đổi dữ liệu giữa worker hoặc lưu state lâu dài.

Dùng Beam IO, object storage hoặc hệ thống lưu trữ được quản lý. Nếu cần file cấu hình, đóng gói artifact hoặc tải từ nguồn được kiểm soát với version rõ ràng.

### 13.2. Dependency phải tái lập

Khóa version dependency, build artifact có thể tái tạo và kiểm tra tương thích runtime. Tránh phụ thuộc thư viện có sẵn tình cờ trên máy phát triển.

Một pipeline chạy local nhờ classpath của IDE có thể thất bại trên worker sạch.

## 14. PipelineOptions và runner-specific configuration

PipelineOptions thường chứa cấu hình chung và cấu hình riêng runner. Ví dụ project, region, staging location, worker type, autoscaling, temp location hoặc endpoint.

Không nên rải kiểm tra runner khắp DoFn. Hãy tách:
- Logic nghiệp vụ portable.
- Pipeline construction.
- Runner options và deployment profile.
- Secret/IAM/network configuration.
- Monitoring/alert configuration.

Ví dụ đọc options từ command line:

~~~java
PipelineOptions options =
    PipelineOptionsFactory.fromArgs(args)
        .withValidation()
        .create();

Pipeline pipeline = Pipeline.create(options);
~~~

Runner có thể được chọn qua option phù hợp trong môi trường triển khai. Các option riêng runner nên nằm trong profile hoặc cấu hình deploy, không làm thay đổi logic nghiệp vụ nếu không cần thiết.

## 15. Fusion, shuffle và physical execution plan

Runner có thể fuse các transform liền nhau để giảm overhead, hoặc tách stage tại boundary cần shuffle, materialization hay parallel exchange.

Cùng một graph có thể có:
- Số stage khác nhau.
- Bundle size khác nhau.
- Shuffle strategy khác nhau.
- Worker parallelism khác nhau.
- Scheduling và autoscaling khác nhau.
- Memory pressure khác nhau.

### 15.1. Không dựa vào fusion để bảo đảm side effect

Fusion là tối ưu physical plan, không phải contract nghiệp vụ. Không dùng thứ tự callback hoặc ranh giới fusion để đảm bảo một side effect chỉ xảy ra một lần.

Side effect phải idempotent và có failure semantics rõ.

### 15.2. Shuffle và hot key

GroupByKey, CoGroupByKey hoặc join có thể yêu cầu dữ liệu cùng key được trao đổi giữa worker. Chi phí phụ thuộc:
- Tổng bytes.
- Số key.
- Phân phối key.
- Kích thước value.
- Serialization.
- Network và spill.
- Skew và parallelism.

Một runner có thể chịu shuffle tốt hơn runner khác, nhưng hot key vẫn là vấn đề của semantics và phân phối dữ liệu. Có thể dùng pre-aggregation, salting hoặc partial combine nếu phép toán cho phép merge đúng.

## 16. Ordering và determinism

PCollection không mặc định có thứ tự toàn cục. Khi chuyển runner, không nên dựa vào thứ tự tình cờ thấy trong test local.

Nếu thứ tự quan trọng:
- Đưa sequence/version vào event.
- Partition theo entity key.
- Xác định ordering boundary cụ thể.
- Dùng state/logic phát hiện event đến sai thứ tự.
- Sắp xếp trong phạm vi hữu hạn khi semantics cho phép.
- Kiểm tra sink có yêu cầu monotonic version không.

### 16.1. Deterministic transform

Transform nên cho cùng output với cùng input và cùng configuration. Tránh:
- Đọc system clock tùy tiện bên trong DoFn.
- Random không seed hoặc không gắn vào input.
- Phụ thuộc biến static thay đổi theo worker.
- Đọc file local chưa được version hóa.
- Gọi API bên ngoài có response thay đổi mà không ghi lại kết quả.
- Dựa vào thứ tự xử lý không được bảo đảm.

Nếu cần thời gian hiện tại, random hoặc external lookup, hãy biến dependency đó thành input hoặc contract rõ ràng.

## 17. Retry, checkpoint và side effect

Runner phân tán có thể retry bundle hoặc khôi phục từ checkpoint. Một phần tử có thể được xử lý lại tùy source, runner và failure boundary.

Hãy xác định:
- Retry xảy ra ở mức bundle, task hay job?
- Source offset được commit khi nào?
- Sink commit có atomic với checkpoint không?
- Side effect đã thực hiện nhưng acknowledgement bị mất sẽ xử lý thế nào?
- Có idempotency key không?
- Có thể replay một khoảng dữ liệu không?
- Có cơ chế dedup và reconciliation không?

Exactly-once là thuộc tính của cả source, runner, transform và sink trong cấu hình cụ thể. Không nên suy ra guarantee end-to-end từ tên framework.

## 18. Security, IAM và data residency

Code có thể portable nhưng quyền truy cập và ranh giới bảo mật không portable tự động.

Khi đổi nền tảng, cần xem:
- Service identity của worker.
- Quyền đọc source và ghi sink.
- Secret distribution và rotation.
- Network egress, private endpoint và firewall.
- Encryption in transit/at rest.
- Data residency và region.
- Audit logging.
- Quyền truy cập artifact registry và staging bucket.
- PII trong log, metric và dead-letter payload.

Không nhúng credential vào source code hoặc PipelineOptions lưu trong repository. Dùng secret manager hoặc identity mechanism của nền tảng đích.

## 19. Observability không đồng nhất giữa runner

Beam Metrics cung cấp abstraction để transform ghi counter, distribution và gauge, nhưng cách export, truy vấn và hiển thị phụ thuộc runner.

Cần xác minh:
- Metric custom có xuất hiện trên runner đích không?
- Label/cardinality có bị giới hạn không?
- Log của DoFn được gom và truy vấn ở đâu?
- Trace context có đi qua worker boundary không?
- Watermark lag và backlog có thể quan sát không?
- Bundle retry và worker failure có metric không?
- Alert có thể được cấu hình theo cùng ngưỡng không?

Nên định nghĩa SLI ở mức nghiệp vụ: event age, end-to-end latency, completeness, duplicate rate, error rate và freshness. Sau đó ánh xạ SLI sang metric của từng nền tảng.

## 20. Performance và cost không tự chuyển theo graph

Một graph đúng semantics có thể chạy với throughput hoặc chi phí rất khác giữa các runner.

Các yếu tố ảnh hưởng:
- Worker startup và autoscaling delay.
- CPU/memory/network của worker.
- Shuffle implementation.
- Fusion và bundle size.
- Serialization/coder.
- Connector throughput.
- State backend và checkpoint.
- Minimum worker count và idle cost.
- Data egress và storage.
- Managed service pricing hoặc cluster utilization.

### 20.1. Benchmark phải đại diện

Không so sánh runner chỉ bằng một test nhỏ. Benchmark cần:
- Dataset đủ lớn.
- Phân phối key giống production.
- Burst và sustained load.
- Payload size đại diện.
- Window/late event thực tế.
- Failure/retry.
- Warm-up và thời gian autoscale.
- Sink và network gần production.

Đo throughput, p50/p95/p99 latency, event age, resource utilization, shuffle bytes, checkpoint time và cost trên cùng một workload.

## 21. Tránh khóa chặt vào nền tảng nhưng không xóa mọi khác biệt

Portability cao thường cần giới hạn phần graph vào API và semantics được các runner mục tiêu hỗ trợ. Tuy nhiên, không phải mọi khác biệt nền tảng đều cần bị loại bỏ.

Một tính năng managed có thể đem lại lợi ích lớn về autoscaling, security, monitoring hoặc operational simplicity. Nếu lợi ích đó quan trọng hơn khả năng chuyển runner, có thể chấp nhận dùng runner-specific capability.

Hãy ghi rõ quyết định:
- Phần nào portable.
- Phần nào phụ thuộc nền tảng.
- Lý do chấp nhận coupling.
- Chi phí khi cần migration.
- Adapter hoặc fallback nào tồn tại.
- Ai chịu trách nhiệm duy trì capability đó.

Đừng tạo abstraction giả vờ portable nếu semantics hai nền tảng khác nhau.

## 22. Quy trình migration giữa hai runner

1. **Chốt hợp đồng nghiệp vụ:** output, ordering, freshness, completeness và duplicate tolerance.
2. **Lập inventory graph:** transforms, connectors, coders, windows, state, timers và side inputs.
3. **Ghi phiên bản:** SDK, runner, connector, runtime và dependency.
4. **Lập capability matrix:** đánh dấu supported, unsupported, conditional và unknown.
5. **Tìm platform assumption:** filesystem, environment, clock, static state, IAM và network.
6. **Tách adapter:** source, sink, options, metrics và deployment.
7. **Xử lý semantics khác biệt:** timestamp, trigger, late data, retry và delivery.
8. **Tạo test dữ liệu chuẩn:** input, expected output, edge case và replay.
9. **Chạy DirectRunner:** xác minh logic cơ bản.
10. **Chạy integration trên runner đích:** xác minh connector, state, timer, security và deployment.
11. **Load/failure test:** đo throughput, latency, retry, checkpoint và recovery.
12. **Canary hoặc shadow run:** so sánh kết quả trước khi chuyển traffic.
13. **Chuyển dần:** có rollback và đối soát dữ liệu.
14. **Theo dõi sau migration:** SLI, cost, backlog và data completeness.

Không nên cut over chỉ vì job mới ở trạng thái RUNNING. Cần so sánh kết quả nghiệp vụ và hành vi dưới tải.

## 23. Ma trận kiểm chứng migration

Có thể dùng bảng sau làm checklist trong review:

| Hạng mục | Kiểm thử | Tiêu chí chấp nhận |
| --- | --- | --- |
| Transform graph | Chạy input chuẩn trên cả hai runner | Kết quả nghiệp vụ tương đương |
| Boundedness | Batch và streaming source | Lifecycle đúng |
| Window/trigger | Event đúng giờ, trễ và ngoài lateness | Pane và output đúng contract |
| State/timer | Restart và restore | State tiếp tục đúng |
| Coder/schema | Serialize, deserialize và replay | Key/value ổn định, schema tương thích |
| Source | Restart sau khi đọc một phần | Không mất hoặc duplicate ngoài contract |
| Sink | Retry sau commit/timeout | Idempotent hoặc duplicate được xử lý |
| Ordering | Event cùng key đảo thứ tự | Version/sequence được áp dụng đúng |
| Security | Worker đọc/ghi đúng resource | Least privilege, không lộ secret |
| Operations | Worker failure, autoscale và shutdown | Có recovery và quan sát |
| Performance | Sustained load và burst | Đạt SLO |
| Cost | Workload đại diện | Nằm trong ngân sách |

Ghi lại evidence cho từng hàng: phiên bản, cấu hình, test run, kết quả và giới hạn chưa giải quyết.

## 24. Ví dụ: tách graph portable khỏi cấu hình runner

Logic nghiệp vụ có thể giữ trong Beam transform chung:

~~~java
PCollection<OrderSummary> summaries =
    orders
        .apply("Validate", ParDo.of(new ValidateOrderFn()))
        .apply("Normalize", MapElements
            .into(TypeDescriptor.of(OrderSummary.class))
            .via(OrderSummary::from));
~~~

Cấu hình runner được truyền từ môi trường deploy:

~~~java
PipelineOptions options =
    PipelineOptionsFactory.fromArgs(args)
        .withValidation()
        .create();

Pipeline pipeline = Pipeline.create(options);
buildGraph(pipeline);
pipeline.run();
~~~

Cách tổ chức này giúp cùng graph có thể được khởi chạy với options khác nhau. Tuy nhiên, nó chỉ portable nếu:
- Runner đích hỗ trợ các transform đã dùng.
- Coder và schema tương thích.
- IO adapter tương thích.
- Window/state/timer capability đáp ứng semantics.
- Runtime image chứa đủ dependency.
- Security và network được cấu hình.
- Sink/source giữ delivery contract.

Tách options không tự làm một graph trở nên portable; nó chỉ giữ cấu hình môi trường ở đúng boundary.

## 25. Chọn giữa portability và tính năng nền tảng

| Ưu tiên | Hướng thiết kế |
| --- | --- |
| Có thể chuyển runner trong tương lai | Ưu tiên Beam core transforms, coder rõ ràng và connector đa runner |
| Cần managed autoscaling/operations | Chấp nhận runner-specific deployment options khi có lợi |
| Cần state/timer phức tạp | Chọn runner theo capability đã kiểm chứng |
| Cần connector chuyên biệt | Đánh giá connector support trước khi chọn runner |
| Cần latency thấp | Benchmark physical plan và network trên runner đích |
| Cần replay và delivery chặt | Ưu tiên source/sink có semantics phù hợp và idempotency |
| Cần data residency | Chọn region, network và dịch vụ đáp ứng yêu cầu trước khi tối ưu portability |

Portability là một mục tiêu kiến trúc có chi phí. Hãy chọn rõ mức portability cần đạt thay vì cố làm mọi thứ hoàn toàn độc lập với nền tảng.

## 26. Những lỗi thường gặp khi chuyển nền tảng

### 26.1. Chỉ đổi Runner class

Runner khác có thể yêu cầu connector, options, artifact và capability khác. Đổi một class không hoàn tất migration.

### 26.2. Chỉ kiểm thử bằng DirectRunner

Local runner không mô phỏng đầy đủ shuffle, checkpoint, autoscaling, IAM hoặc failure của production runner.

### 26.3. Giả định cùng API nghĩa là cùng semantics

Cùng transform API không đảm bảo timing, pane, retry hoặc delivery giống nhau trong mọi cấu hình.

### 26.4. Dùng local mutable state trong DoFn

Worker có thể thay thế và bundle có thể retry. Dùng Beam state hoặc external durable store theo contract.

### 26.5. Dựa vào thứ tự quan sát được ở local

PCollection không có global ordering mặc định. Dùng key và sequence nếu ordering là yêu cầu.

### 26.6. Bỏ qua sink khi đánh giá exactly-once

Checkpoint source không tự làm side effect ở sink exactly-once. Kiểm tra toàn đường đi.

### 26.7. Tăng worker để chữa hot key

Thêm worker không chia được một key nóng nếu mọi record vẫn phải xử lý cùng key. Cần thay đổi chiến lược aggregate hoặc key khi semantics cho phép.

### 26.8. Dùng buffer lớn để chữa overload

Buffer lớn chỉ trì hoãn saturation và có thể tăng memory, event age và recovery time. Cần capacity control và xử lý chênh lệch arrival/service rate.

## 27. Bài thực hành: chuyển pipeline từ DirectRunner sang runner phân tán

Một pipeline đọc OrderEvent, chuẩn hóa, nhóm theo store, tính doanh thu theo cửa sổ 5 phút và ghi vào warehouse. Pipeline dùng:
- ParDo để validate.
- GroupByKey để gom payment theo store.
- Window và trigger để phát kết quả định kỳ.
- Một DoFn gọi HTTP service để enrich.
- Sink append kết quả vào bảng.

Hãy lập kế hoạch chuyển sang một runner phân tán khác và trả lời:

1. Những transform nào có thể giữ nguyên?
2. Cần kiểm tra capability nào của runner đích?
3. HTTP call trong DoFn có thể bị retry không? Làm sao tránh side effect trùng?
4. GroupByKey tạo shuffle nào và key skew có thể xảy ra ra sao?
5. Window trigger có thể phát nhiều pane; warehouse sink cần xử lý thế nào?
6. Event time và watermark được lấy từ đâu?
7. Coder của key store có deterministic không?
8. Nếu worker restart, source offset và sink commit được phối hợp thế nào?
9. Cần cấu hình IAM, network và secret nào?
10. Test nào cần chạy trước canary?
11. Metric nào chứng minh runner mới đạt freshness, completeness và SLO?
12. Khi nào nên rollback?

<details>
<summary>Gợi ý lời giải</summary>

Có thể giữ các transform nghiệp vụ thuần nếu runner hỗ trợ API tương ứng. Cần kiểm tra GroupByKey, window/trigger, state/timer nếu có, connector và coder. HTTP enrichment là side effect phụ thuộc ngoài nên phải có timeout, idempotency hoặc cache/result record; bundle retry có thể gọi lại service.

GroupByKey tạo shuffle theo store; store nóng có thể tập trung tải vào một worker. Nếu trigger phát nhiều pane, sink append cần pane identity/dedup hoặc chuyển sang upsert theo store-window và version. Timestamp phải lấy từ event time đáng tin cậy, watermark và allowed lateness phải đáp ứng yêu cầu. Kiểm tra coder deterministic, source checkpoint và sink commit/retry semantics.

Trước canary, chạy transform tests, TestPipeline/PAssert, streaming tests với late event, integration trên runner đích, restart/retry test, load test và security validation. Theo dõi watermark lag, event age, duplicate rate, missing event, shuffle bytes, worker saturation, sink latency và cost. Rollback khi output lệch contract, completeness giảm, duplicate không kiểm soát, SLO vi phạm kéo dài hoặc security boundary không đáp ứng.

</details>

### Câu hỏi tự kiểm tra

1. **Portability có phải chỉ là biên dịch thành công?** Không; còn semantics, IO, runtime, operations, security, performance và cost.
2. **DirectRunner chứng minh được điều gì?** Logic cơ bản trong môi trường local; không chứng minh production runner behavior.
3. **Vì sao cần capability matrix?** Để đối chiếu feature graph với SDK/runner/connector version đích.
4. **Window trigger ảnh hưởng điều gì?** Thời điểm và số lần phát pane, late data và sink update semantics.
5. **Coder deterministic quan trọng khi nào?** Grouping, key comparison và state lookup cần encoding ổn định.
6. **Exactly-once end-to-end phụ thuộc gì?** Source, runner checkpoint, transform side effect và sink commit/idempotency.
7. **Vì sao không dựa vào thứ tự local?** PCollection phân tán không có global order mặc định.
8. **Có nên loại bỏ mọi runner-specific feature?** Không; cần cân bằng portability với giá trị vận hành của tính năng nền tảng.
9. **Khi nào cần benchmark lại?** Mỗi khi đổi runner, connector, topology, data distribution hoặc runtime đáng kể.
10. **Khi nào migration đủ điều kiện cut over?** Khi semantics, completeness, reliability, SLO, security và cost đã được xác minh trên runner đích.

## 28. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Portability** | Khả năng chuyển thiết kế giữa SDK, runner hoặc môi trường |
| **Runner capability** | Tập tính năng runner hỗ trợ |
| **Semantic portability** | Giữ nguyên hợp đồng kết quả và xử lý |
| **Operational portability** | Có thể triển khai, quan sát và khôi phục trên môi trường mới |
| **Capability matrix** | Bảng đối chiếu feature với hỗ trợ của nền tảng |
| **Runner-specific option** | Cấu hình riêng cho runner |
| **SDK harness** | Môi trường thực thi code SDK trên worker |
| **Coder** | Cơ chế serialize/deserialize dữ liệu |
| **Watermark** | Ước lượng tiến độ event time |
| **Trigger** | Quy tắc phát pane của window |
| **Stateful DoFn** | DoFn quản lý state theo key/window |
| **Shuffle** | Trao đổi dữ liệu phân tán theo key |
| **Fusion** | Gộp các transform thành stage thực thi |
| **Idempotency** | Xử lý lặp mà không tạo side effect sai |
| **Canary migration** | Chuyển một phần workload để kiểm chứng trước cutover |
| **Shadow run** | Chạy song song để so sánh output trước khi chuyển traffic |

## 29. Kết luận

Apache Beam tạo một mô hình lập trình chung cho pipeline, nhưng runner vẫn quyết định cách graph được thực thi và tích hợp với nền tảng. Khả năng chuyển thiết kế phụ thuộc vào transform, boundedness, window, trigger, state, timer, coder, connector, retry, runtime, security và operational model.

Hãy xác định mức portability cần đạt, lập capability matrix theo phiên bản cụ thể và kiểm tra toàn bộ source-to-sink semantics. Dùng DirectRunner cho logic cơ bản, sau đó kiểm thử integration, failure và tải trên runner đích. Tách logic nghiệp vụ khỏi adapter và cấu hình nền tảng, giữ side effect idempotent, đo SLI và có kế hoạch canary/rollback. Chuyển nền tảng chỉ hoàn tất khi kết quả nghiệp vụ, độ tin cậy, vận hành và chi phí đều đáp ứng hợp đồng đã đặt ra.
