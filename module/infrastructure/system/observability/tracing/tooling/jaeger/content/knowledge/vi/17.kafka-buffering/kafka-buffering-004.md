# Topic, partition, consumer group và khả năng chạy nhiều ingester

Kafka có thể được đặt giữa tầng tiếp nhận trace và tầng ghi storage để hấp thụ burst, tách tốc độ ingest khỏi tốc độ lưu trữ và cho phép tăng số tiến trình tiêu thụ độc lập. Trong mô hình này, Collector nhận OTLP từ ứng dụng rồi publish trace vào Kafka; các ingester đọc topic và chuyển span sang Jaeger storage. Với Jaeger v2, các vai trò này có thể được triển khai bằng OpenTelemetry Collector và các component Kafka tương ứng, tùy distribution được build.

Để scale đúng, cần hiểu bốn khái niệm: **topic** là luồng dữ liệu logic; **partition** chia topic thành các log độc lập để tăng song song; **consumer group** là nhóm consumer cùng chia tải trên các partition; **ingester** là tiến trình đọc record từ Kafka và ghi vào backend trace. Số partition, số consumer trong group, cách commit offset và năng lực storage quyết định throughput cũng như khả năng phục hồi khi có lỗi.

Kafka không tự làm cho Jaeger storage bền vững. Kafka giữ record theo retention của topic; ingester vẫn phải ghi dữ liệu vào backend và Query Service vẫn đọc từ backend đó. Nếu topic hết retention trước khi dữ liệu được ingest, record chưa xử lý có thể bị mất khỏi cửa sổ replay. Nếu consumer ghi thành công nhưng commit offset thất bại, record có thể được đọc lại và tạo duplicate tùy semantics của storage exporter.

## Kiến trúc Kafka buffering cho Jaeger v2

Một kiến trúc điển hình tách ingest và storage thành hai chặng:

~~~mermaid
flowchart LR
    A["Ứng dụng / OpenTelemetry SDK"] -->|"OTLP"| B["Jaeger v2 hoặc OTel Collector gateway"]
    B -->|"Kafka exporter"| C[("Kafka topic: traces")]
    C --> P0["Partition 0"]
    C --> P1["Partition 1"]
    C --> P2["Partition 2"]
    P0 --> I1["Ingester 1"]
    P1 --> I2["Ingester 2"]
    P2 --> I3["Ingester 3"]
    I1 --> S[("Jaeger trace storage")]
    I2 --> S
    I3 --> S
    S --> Q["Jaeger Query Extension / UI"]
~~~

Trong kiến trúc này:

- **Ingest gateway** nhận OTLP, xác thực và publish dữ liệu lên Kafka.
- **Topic** lưu record trong thời hạn được cấu hình.
- **Partitions** cho phép nhiều consumer xử lý song song.
- **Consumer group** phân chia partition cho các ingester cùng group.
- **Ingester** decode record, chuyển span vào Jaeger storage và commit offset theo chính sách.
- **Jaeger Query** đọc trace từ storage, không truy vấn Kafka như trace database thông thường.

Jaeger v2 dựa trên OpenTelemetry Collector. Kafka exporter/receiver là component trong OpenTelemetry Collector Contrib ở các distribution có build component đó. Không giả định mọi image Jaeger v2 đều chứa Kafka exporter hoặc receiver. Hãy kiểm tra component catalog của binary đang triển khai; nếu thiếu, dùng Collector Contrib gateway/ingester riêng và forward dữ liệu hợp lệ đến Jaeger v2 qua OTLP hoặc storage exporter tương thích.

Kafka là lớp buffer và transport. Backend trace vẫn cần được cấu hình, giám sát và bảo vệ độc lập.

## Topic: luồng dữ liệu logic

Topic là tên logic của một luồng record, ví dụ:

~~~text
otel-traces
otel-traces-retry
otel-traces-deadletter
~~~

Một topic có thể lưu record theo nhiều partition. Producer gửi record vào topic; Kafka chọn partition dựa trên partitioner và key, hoặc theo chiến lược phân phối khi không có key.

Đối với trace, record có thể chứa một batch span đã được serialize thành OTLP protobuf hoặc encoding khác được hai phía thống nhất. Cần bảo đảm producer và consumer dùng cùng encoding, schema và phiên bản tương thích. Không trộn JSON, OTLP protobuf và envelope riêng trong cùng topic nếu consumer không thể phân biệt và giải mã chúng.

### Chọn một hay nhiều topic?

Có thể bắt đầu với một topic trace chính cho toàn bộ traffic. Khi cần cách ly workload hoặc quản lý retention khác nhau, có thể tách topic theo môi trường, tenant hoặc lớp dữ liệu. Ví dụ:

| Topic | Mục đích | Lưu ý |
| --- | --- | --- |
| otel-traces-prod | Trace production | Throughput và retention chính |
| otel-traces-staging | Trace staging | Tránh trộn dữ liệu thử nghiệm với production |
| otel-traces-quarantine | Record cần điều tra | Cần quyền truy cập và quy trình replay riêng |
| otel-traces-retry | Record cần thử gửi lại | Chỉ dùng khi có workflow retry chuyên biệt |

Không tạo topic riêng cho từng service nếu số lượng service lớn và không có yêu cầu cô lập rõ ràng. Quá nhiều topic/partition làm tăng metadata, file handle, memory và chi phí vận hành.

### Retention của topic

Kafka giữ record theo policy topic, thường dựa trên thời gian hoặc dung lượng. Retention cần đủ dài để chịu được thời gian storage backend gián đoạn và thời gian vận hành khắc phục.

Ví dụ, nếu backend có thể gián đoạn vài giờ, topic cần giữ record lâu hơn thời gian phục hồi dự kiến, cộng thêm khoảng đệm cho backlog. Nếu retention ngắn hơn outage, Kafka có thể xóa record cũ trước khi ingester kịp xử lý.

Retention không phải cam kết record sẽ được lưu mãi. Khi hết hạn hoặc log segment bị loại theo policy, record không còn sẵn sàng để consumer replay.

## Partition: đơn vị song song và thứ tự trong Kafka

Partition là một log có thứ tự riêng. Mỗi record trong partition có offset tăng dần. Kafka bảo đảm thứ tự đọc trong một partition theo offset, nhưng không có thứ tự tổng thể giữa nhiều partition.

~~~mermaid
flowchart TB
    T["Topic: otel-traces"] --> P0["Partition 0<br/>offset 0, 1, 2, ..."]
    T --> P1["Partition 1<br/>offset 0, 1, 2, ..."]
    T --> P2["Partition 2<br/>offset 0, 1, 2, ..."]
    P0 --> C0["Consumer A"]
    P1 --> C1["Consumer B"]
    P2 --> C2["Consumer C"]
~~~

Số partition quyết định mức song song tối đa của một consumer group. Nếu topic có 12 partition, một group có thể phân phối công việc cho tối đa 12 consumer đang hoạt động cùng lúc; thêm consumer thứ 13 không làm tăng số partition được xử lý đồng thời và consumer dư sẽ không được gán partition.

### Chọn partition count

Khi chọn partition count, xem xét:

- Throughput ingest và throughput tiêu thụ cần đạt.
- Số ingester dự kiến chạy đồng thời.
- Khả năng tăng tải trong tương lai.
- Kích thước record và thời gian xử lý mỗi record.
- Số topic, broker, replication factor và giới hạn tài nguyên cluster.
- Yêu cầu thứ tự theo trace hoặc tenant.

Ví dụ, một topic có 8 partition có thể tận dụng tối đa 8 consumer trong một group. Nếu muốn chạy 12 ingester để tăng khả năng xử lý song song, cần tăng partition count hoặc chia workload qua nhiều topic/group phù hợp. Tăng số Pod mà không tăng partition hoặc throughput storage có thể không cải thiện tốc độ ingest.

Không nên tạo số partition quá lớn ngay từ đầu. Nhiều partition làm tăng chi phí metadata, file segment, replication và rebalance. Việc tăng partition có thể ảnh hưởng partition mapping của key; giảm partition thường phức tạp và có thể cần tạo topic mới cùng quy trình chuyển dữ liệu.

### Partition key và quan hệ trace

Producer có thể chọn key để các record liên quan được đưa vào cùng partition. Ví dụ dùng trace ID làm key có thể giữ các record cùng trace trên cùng partition, từ đó duy trì thứ tự record của trace trong luồng Kafka.

Tuy nhiên, điều này chỉ có ích nếu producer tạo record theo cùng quy tắc key, một trace không bị chia thành nhiều key khác nhau, batch giữ được trace ID để tính partition key và consumer không thay đổi thứ tự xử lý trong cùng partition.

Nếu key là service name, traffic của một service lớn có thể dồn vào một partition gây hot partition. Nếu không có key, record được phân phối để cân bằng tải nhưng các span của cùng trace có thể nằm ở nhiều partition. Jaeger trace storage thường ghép span theo trace ID; nó không yêu cầu Kafka phải cung cấp thứ tự toàn cục cho mọi span.

### Thay đổi partition count

Tăng partition count có thể tăng mức song song trong consumer group, nhưng cũng có thể thay đổi partition mà một key được ánh xạ tới. Nếu cần giữ thứ tự theo key xuyên suốt thời gian, hãy cân nhắc tác động này. Với workload trace, thứ tự span thường không phải yêu cầu tuyệt đối vì mỗi span có timestamp và quan hệ parent/span ID, nhưng phải kiểm tra logic của consumer và storage.

## Consumer group: chia tải giữa nhiều ingester

Consumer group cho phép nhiều consumer cùng đọc một topic mà không xử lý trùng cùng partition trong một thời điểm bình thường. Kafka gán mỗi partition cho tối đa một consumer trong cùng group. Các group khác nhau có thể đọc độc lập cùng topic.

~~~mermaid
flowchart TD
    T["Topic: otel-traces (6 partitions)"]
    T --> P0["P0"]
    T --> P1["P1"]
    T --> P2["P2"]
    T --> P3["P3"]
    T --> P4["P4"]
    T --> P5["P5"]
    subgraph G1["Consumer group: jaeger-ingesters"]
      C1["Ingester A<br/>P0, P1"]
      C2["Ingester B<br/>P2, P3"]
      C3["Ingester C<br/>P4, P5"]
    end
    P0 --> C1
    P1 --> C1
    P2 --> C2
    P3 --> C2
    P4 --> C3
    P5 --> C3
~~~

Với 6 partition và 3 consumer trong cùng group, Kafka có thể phân phối mỗi consumer 2 partition. Khi tăng lên 6 consumer, mỗi consumer có thể nhận một partition. Khi tăng lên 7 consumer, ít nhất một consumer sẽ không có partition.

### Consumer group ID

Các ingester cùng đọc một luồng trace và cùng ghi vào một Jaeger storage nên thường dùng cùng một group ID, ví dụ:

~~~text
group.id = jaeger-ingesters-prod
~~~

Nếu mỗi ingester dùng group ID khác nhau, mỗi group sẽ đọc toàn bộ topic độc lập. Điều này tạo bản sao công việc, tăng tải Kafka và có thể ghi duplicate trace vào storage. Chỉ dùng group ID riêng khi thực sự cần một consumer độc lập, chẳng hạn một pipeline archive hoặc analytics riêng.

Group ID cần ổn định qua lần restart. Nếu vô tình thay đổi group ID khi triển khai, Kafka xem đó là group mới và consumer có thể đọc lại từ offset theo auto.offset.reset, gây replay lượng lớn record.

### Nhiều ingester cùng group

Scale ngang ingester có thể tăng throughput nếu số partition và storage đủ năng lực:

1. Tăng partition count theo mức song song cần thiết.
2. Triển khai nhiều ingester với cùng group ID.
3. Bảo đảm mỗi consumer có đủ CPU/RAM và network.
4. Theo dõi lag theo partition, không chỉ lag tổng.
5. Kiểm tra storage write throughput để bảo đảm backend không trở thành bottleneck.

Consumer group chỉ chia tải ở tầng Kafka. Nó không tự cân bằng shard/index của Elasticsearch hoặc OpenSearch và không bảo đảm mọi ingester ghi storage với cùng tốc độ.

## Khả năng scale và giới hạn song song

Số consumer hoạt động hữu ích trong một group bị giới hạn bởi số partition được gán. Có thể mô tả mức song song tối đa:

\[
\text{Consumer hoạt động tối đa} \leq \text{Số partition}
\]

Ví dụ:

| Partitions | Ingester replicas | Consumer có partition | Consumer không có partition |
| ---: | ---: | ---: | ---: |
| 4 | 1 | 1 | 0 |
| 4 | 4 | 4 | 0 |
| 4 | 6 | 4 | 2 |
| 8 | 4 | 4 | 0 |
| 8 | 8 | 8 | 0 |
| 8 | 12 | 8 | 4 |

Đây là giới hạn phân phối partition, không phải công thức dự báo throughput. Một consumer có thể xử lý nhiều partition nếu mỗi partition có lưu lượng thấp; ngược lại một partition nóng có thể làm một consumer quá tải dù các consumer khác nhàn rỗi.

### Storage có thể giới hạn khả năng scale

Nếu Kafka có thể cung cấp 100.000 span/giây nhưng Elasticsearch chỉ ghi bền vững được 60.000 span/giây, tăng ingester sẽ làm queue phía consumer và Kafka lag tăng thay vì tăng throughput đầu cuối.

Theo dõi Kafka consumer lag theo partition và group, consumer processing rate và batch size, storage exporter latency, retry và write rejection, Elasticsearch/OpenSearch indexing rate, shard health, CPU, memory, network, GC và rebalance duration.

Khi lag tăng, xác định bottleneck trước khi tăng replicas. Nếu storage chậm, scale thêm consumer có thể làm backend quá tải hơn.

## Offset: vị trí đã đọc và đã xử lý

Mỗi record trong partition có một offset. Consumer group lưu committed offset để biết vị trí sẽ tiếp tục đọc sau restart hoặc rebalance.

Điểm quan trọng là **đã đọc record không có nghĩa đã xử lý thành công**. Đối với ingester, nên commit offset sau khi dữ liệu đã được ghi thành công vào storage theo semantics được chọn. Nếu commit trước khi ghi storage, crash có thể khiến record bị bỏ qua khi khởi động lại.

### Commit trước hay sau khi ghi storage?

| Thứ tự | Khi crash | Hệ quả |
| --- | --- | --- |
| Commit offset trước, rồi ghi storage | Crash sau commit nhưng trước write | Record có thể bị mất vì Kafka không gửi lại |
| Ghi storage trước, rồi commit offset | Crash sau write nhưng trước commit | Record có thể được đọc lại và ghi duplicate |

Đa số pipeline ưu tiên tránh mất dữ liệu và chấp nhận khả năng duplicate bằng cách ghi storage trước khi commit offset. Đây là mô hình at-least-once nếu backend write và offset commit không có transaction chung.

Không giả định Kafka transaction tự động bao trùm thao tác ghi Elasticsearch/OpenSearch. Exactly-once end-to-end cần sự phối hợp transaction/idempotency ở mọi ranh giới và thường không được bảo đảm chỉ bằng Kafka consumer group.

### Idempotency và duplicate

Khi consumer ghi storage thành công nhưng chưa commit offset, record sẽ được đọc lại sau crash/rebalance. Cách hạn chế duplicate:

- Giữ trace ID và span ID gốc.
- Dùng document ID ổn định nếu storage exporter hỗ trợ cách ghi idempotent.
- Kiểm tra backend có overwrite cùng document ID hay tạo document mới.
- Theo dõi duplicate rate và số lần retry.
- Tránh tạo ID mới khi replay record cũ.

Không tự kết luận Jaeger storage exporter bảo đảm exactly-once. Hành vi phụ thuộc backend và implementation cụ thể.

## Rebalance: thay đổi phân công partition

Kafka rebalance xảy ra khi consumer gia nhập/rời group, mất heartbeat, xử lý quá lâu hoặc khi partition assignment thay đổi. Trong quá trình rebalance, một số partition có thể tạm ngừng xử lý rồi được gán cho consumer khác.

Các nguyên nhân phổ biến:

- Tăng/giảm số ingester replicas.
- Pod restart hoặc bị OOMKilled.
- Network partition giữa consumer và broker.
- Consumer xử lý record quá lâu và vượt giới hạn poll interval.
- Broker/partition metadata thay đổi.
- Thời gian ghi storage lớn hơn timeout hoặc cấu hình consumer.

Rebalance có thể làm lag tăng tạm thời. Nếu xảy ra liên tục, throughput giảm và cùng một record có thể được xử lý lại sau khi partition chuyển consumer.

### Giảm rebalance không cần thiết

- Đặt CPU/RAM đủ cho ingester.
- Giữ thời gian xử lý mỗi batch trong giới hạn poll/heartbeat.
- Cấu hình batch size vừa phải để tránh một lần xử lý quá lâu.
- Dùng cooperative assignment nếu client và broker hỗ trợ, giảm phạm vi dừng khi rebalance.
- Tránh rollout tất cả ingester cùng lúc nếu không cần thiết.
- Dùng readiness/liveness probe phản ánh đúng trạng thái process.
- Theo dõi log group membership và partition assignment.

Tên cấu hình consumer và hành vi cooperative rebalance phụ thuộc Kafka client được dùng bên trong exporter/receiver. Không sao chép tùy chọn của Java Kafka consumer vào Collector Kafka component nếu component không expose tùy chọn tương ứng.

## Cấu hình minh họa Kafka exporter và receiver

Một OpenTelemetry Collector Contrib có thể dùng Kafka exporter để gửi trace record đến topic:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  kafka/traces:
    brokers: ["kafka-1:9092", "kafka-2:9092", "kafka-3:9092"]
    topic: otel-traces-prod
    encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [kafka/traces]
~~~

Ở phía ingester, Kafka receiver đọc topic và chuyển trace sang Jaeger v2 qua OTLP:

~~~yaml
receivers:
  kafka/traces:
    brokers: ["kafka-1:9092", "kafka-2:9092", "kafka-3:9092"]
    topic: otel-traces-prod
    group_id: jaeger-ingesters-prod
    encoding: otlp_proto

exporters:
  otlp/jaeger:
    endpoint: jaeger-v2:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [kafka/traces]
      exporters: [otlp/jaeger]
~~~

Hai đoạn cấu hình là ví dụ khung cho Collector Contrib; cần kết hợp với processor, authentication, TLS, retry, queue, telemetry và cấu trúc pipeline hoàn chỉnh. Tên component và tùy chọn có thể thay đổi theo phiên bản Contrib. Encoding OTLP protobuf phải được producer và consumer thống nhất.

Trong ví dụ này, nhiều ingester replicas chạy cùng cấu hình group ID là jaeger-ingesters-prod. Kafka phân chia partition của topic cho các replicas. Tất cả ingester forward dữ liệu đến cùng Jaeger v2 endpoint hoặc storage backend tương thích.

Nếu muốn ingester ghi trực tiếp vào Jaeger storage bằng Jaeger storage exporter, cấu hình backend và exporter phải thuộc Jaeger v2 distribution hỗ trợ component đó. Không trộn cấu hình exporter của một bản build với receiver của bản build khác mà chưa kiểm tra component catalog.

## Ví dụ Kubernetes: nhiều ingester

Một Deployment có thể chạy nhiều replicas của Collector Contrib Kafka ingester:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-kafka-ingester
spec:
  replicas: 4
  selector:
    matchLabels:
      app: jaeger-kafka-ingester
  template:
    metadata:
      labels:
        app: jaeger-kafka-ingester
    spec:
      containers:
        - name: ingester
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/etc/otelcol-contrib/config.yaml"]
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          volumeMounts:
            - name: config
              mountPath: /etc/otelcol-contrib
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: jaeger-kafka-ingester
~~~

Đây là mẫu Deployment minh họa, cần tạo ConfigMap, Service nếu cần, secret cho Kafka, TLS/SASL và probe theo môi trường. Image nên pin một phiên bản cụ thể đã được kiểm thử; không để placeholder hoặc tag trôi nổi trong production.

Với 4 replicas và 12 partitions, group có thể phân bổ trung bình 3 partition cho mỗi ingester. Nếu giảm replicas xuống 2, mỗi ingester có thể nhận 6 partition; nếu tăng lên 16, chỉ 12 consumer có partition và 4 consumer còn lại không nhận partition.

Khi rollout Deployment, Kubernetes có thể tạo hoặc dừng Pod theo chiến lược cập nhật. Cần thiết kế maxUnavailable, maxSurge, termination grace period và consumer shutdown để hạn chế gián đoạn. Ingester nên dừng nhận partition, hoàn tất batch đang xử lý, ghi storage và commit offset trước khi process thoát nếu client/component hỗ trợ graceful shutdown.

## Chọn partition và số ingester trong thực tế

Một cách bắt đầu có kiểm soát:

1. Đo ingest rate trung bình và peak theo record/giây và byte/giây.
2. Đo thời gian một ingester xử lý batch và ghi vào storage.
3. Chọn partition count đủ để hỗ trợ số consumer dự kiến cộng headroom.
4. Chạy một consumer group trong staging và tăng replicas từng bước.
5. Quan sát lag, throughput, storage latency và rebalance.
6. Điều chỉnh partition count hoặc resource dựa trên bottleneck thực tế.

Ví dụ, nếu mục tiêu chạy tối đa 8 ingester, có thể bắt đầu với 8–12 partition để có mức song song tương ứng và một ít headroom. Tuy nhiên, số partition tối ưu phụ thuộc throughput mỗi partition, kích thước record, broker capacity và consumer processing time; không có tỷ lệ cố định phù hợp mọi hệ thống.

### Khi nào tăng partitions?

Tăng partitions khi:

- Consumer group có ít partition hơn số consumer mong muốn.
- Một partition bị nóng và không thể tăng song song trong partition đó.
- Throughput broker và storage còn headroom.
- Consumer lag tăng do năng lực xử lý không đủ và các consumer hiện tại đã bận.

Không tăng partitions khi bottleneck nằm ở storage backend hoặc network. Trước hết kiểm tra bulk write, shard pressure, rejection, disk watermark và latency.

### Khi nào tăng ingester replicas?

Tăng replicas khi:

- Có partition chưa được xử lý song song do consumer hiện tại quá tải.
- Số partition đủ để phân phối cho consumer mới.
- Storage có đủ năng lực nhận thêm write.
- CPU/RAM của các ingester hiện tại là giới hạn.

Nếu consumer lag thấp nhưng Jaeger Query chậm, tăng ingester có thể không giúp; vấn đề có thể nằm ở index, shard, query backend hoặc refresh.

## Giám sát topic, partition và consumer group

Các chỉ số vận hành quan trọng:

| Thành phần | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Topic | Bytes in/out, records in, retention size | Tốc độ và dung lượng dữ liệu |
| Partition | Leader, ISR, under-replicated partitions | Sức khỏe replication |
| Consumer group | Lag theo partition, committed offset | Khoảng cách giữa dữ liệu mới và dữ liệu đã xử lý |
| Ingester | Records processed, batch latency, errors | Năng lực xử lý thực tế |
| Storage | Write latency, bulk rejection, indexing rate | Khả năng tiếp nhận đầu cuối |
| Rebalance | Rebalance count, duration, assignment changes | Mức ổn định của group |

Consumer lag là số record consumer còn chậm so với log end offset. Lag tăng liên tục nghĩa là tốc độ ingest đang cao hơn tốc độ tiêu thụ hoặc consumer không tiến triển. Lag cao nhưng giảm dần có thể chỉ là backlog đang được xử lý sau một đợt burst.

Theo dõi lag theo partition để phát hiện hot partition. Tổng lag có thể che khuất tình trạng một partition bị nghẽn trong khi các partition khác gần như không có dữ liệu.

### Kiểm tra bằng Kafka CLI

Các lệnh minh họa dưới đây dùng Kafka distribution có kafka-topics.sh và kafka-consumer-groups.sh:

~~~bash
# Xem partition của topic
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic otel-traces-prod

# Xem consumer group và lag
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod

# Xem trạng thái group
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --group jaeger-ingesters-prod \
  --state
~~~

Nếu cluster bật SASL/TLS, truyền client properties qua file cấu hình được bảo vệ. Không đưa password trực tiếp vào command line hoặc shell history.

## Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Tăng ingester nhưng throughput không tăng | Số partition ít hơn số consumer hoặc storage là bottleneck | Xem partition assignment, consumer lag và storage write latency |
| Một ingester lag cao hơn hẳn | Hot partition hoặc consumer xử lý batch chậm | Kiểm tra lag từng partition, key distribution và processing time |
| Nhiều ingester đọc toàn bộ topic | Mỗi ingester dùng group ID khác nhau | Dùng chung group ID cho cùng workload |
| Record bị xử lý lặp sau restart | Write storage xong nhưng offset chưa commit | Kiểm tra commit order, idempotency và duplicate behavior |
| Trace không xuất hiện trong Jaeger | Kafka receiver chưa đọc, exporter ghi storage lỗi hoặc query backend sai | Theo dõi end-to-end từ offset đến storage và Query |
| Consumer group rebalance liên tục | Pod restart, heartbeat/poll timeout hoặc xử lý quá lâu | Kiểm tra logs, resource, timeout và rollout |
| Lag tăng dù consumer vẫn hoạt động | Storage ghi chậm hoặc record size tăng | Kiểm tra exporter latency, bulk rejection và backend capacity |
| Record cũ không thể replay | Topic retention đã xóa segment | Kiểm tra retention và tuổi backlog |
| Consumer không nhận partition | Số consumer vượt số partition hoặc group assignment lỗi | Kiểm tra partition count và group state |
| Partition không có dữ liệu | Key distribution lệch hoặc producer routing không đều | Kiểm tra partitioner và record key |
| Trace thiếu span | Producer/consumer drop, sampling, partial failure hoặc record hết retention | Đối chiếu trace ID, offsets, export errors và sampling |

## Thiết kế độ bền dữ liệu với Kafka

Kafka tăng khả năng đệm và replay, nhưng độ bền phụ thuộc cấu hình producer, broker, topic và consumer:

- Producer cần xác định acknowledgement phù hợp, ví dụ chờ replica xác nhận theo chính sách cluster.
- Topic cần replication factor và min.insync.replicas phù hợp với failure model.
- Broker cần lưu segment trên storage bền vững và có monitoring disk.
- Consumer cần commit offset sau khi ghi storage thành công nếu ưu tiên tránh mất record.
- Retention phải đủ dài cho thời gian outage và xử lý backlog.
- Consumer group cần graceful shutdown và khả năng phục hồi sau rebalance.

Một cấu hình producer phổ biến cho độ tin cậy cao có thể dùng acks=all và idempotence nếu Kafka client hỗ trợ. Nhưng các tùy chọn này phải được cấu hình tại exporter thực tế; không phải mọi Kafka exporter expose toàn bộ producer properties.

Kafka không bảo đảm exactly-once giữa topic và Jaeger storage nếu không có transaction chung. Mô hình thường gặp là at-least-once: ưu tiên không mất record, chấp nhận duplicate có thể xảy ra và thiết kế storage/consumer để xử lý an toàn.

## Thực hành tốt

- Dùng một consumer group ID ổn định cho các ingester cùng xử lý một topic.
- Chọn partition count theo throughput đo được và số consumer dự kiến.
- Không tăng ingester replicas vượt số partition nếu mục tiêu là tăng song song trong cùng group.
- Dùng trace ID làm key chỉ khi cần thứ tự theo trace và đã đánh giá nguy cơ hot partition.
- Thống nhất encoding/schema giữa Kafka exporter và receiver.
- Đặt topic retention dài hơn thời gian backend outage và backlog recovery dự kiến.
- Theo dõi consumer lag theo partition, không chỉ lag tổng.
- Commit offset sau khi storage ghi thành công nếu cần ưu tiên tránh mất record.
- Chấp nhận và kiểm soát duplicate theo mô hình at-least-once; không giả định exactly-once end-to-end.
- Giám sát storage backend để tránh scale ingester vượt năng lực ghi.
- Giảm rebalance bằng resource đủ dùng, graceful shutdown và timeout hợp lý.
- Dùng TLS/SASL, ACL theo topic/group và secret management cho credential.
- Tách topic quarantine/retry khi có workflow vận hành rõ ràng; không tạo topic theo từng service một cách tùy tiện.
- Kiểm thử broker outage, ingester restart, rebalance, storage outage, backlog recovery và retention expiry trong staging.
- Xác minh Kafka components có trong đúng Collector/Jaeger binary trước khi triển khai.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector Contrib – Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib – Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
- [Apache Kafka – Introduction](https://kafka.apache.org/documentation/#intro_concepts_and_terms)
- [Apache Kafka – Consumer Groups](https://kafka.apache.org/documentation/#intro_consumers)
- [Apache Kafka – Topic configuration](https://kafka.apache.org/documentation/#topicconfigs)
