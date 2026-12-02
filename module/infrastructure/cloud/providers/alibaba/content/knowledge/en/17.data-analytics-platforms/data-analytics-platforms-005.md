# Realtime Compute for Apache Flink và pipeline streaming trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vai trò của **Realtime Compute for Apache Flink** trong kiến trúc dữ liệu Alibaba Cloud và phân biệt **stream processing**, **batch processing**, **CDC**, **ETL**, **streaming aggregation** và **serving layer**.
2. Thiết kế pipeline từ **Apache Kafka / Message Queue for Apache Kafka, Simple Log Service (SLS), RDS MySQL CDC** tới **Hologres, Paimon, MaxCompute, OSS** hoặc hệ thống phù hợp.
3. Hiểu **workspace, namespace, resource queue, SQL draft, deployment, JobManager, TaskManager, operator và parallelism**, cũng như sự khác biệt giữa job phát triển và job đang chạy.
4. Viết Flink SQL cơ bản dùng **source/sink tables**, filter, computed columns, **event time, watermark và tumbling window**; phân biệt SQL job với **Flink CDC ingestion YAML** và **DataStream JAR**.
5. Thiết kế **state**, **checkpoint** và **savepoint**, hiểu vì sao **at-least-once** hoặc **exactly-once** chỉ có ý nghĩa khi xem cả source, Flink và sink.
6. Chẩn đoán **backpressure, source lag, watermark không tiến, checkpoint timeout, dữ liệu đến muộn, schema drift và sink throughput bottleneck**.
7. Bảo mật pipeline với **VPC, vSwitch, RAM roles, database grants, secret variables, TLS** và phân quyền theo môi trường.
8. Ước tính resource **Compute Units (CUs)**, chi phí workspace/management, checkpoint OSS, network và downstream; triển khai lab có cách nghiệm thu và cleanup.

## 1. Realtime analytics cần giải quyết bài toán gì?

Trong module **CLOUD_PROVIDERS_ALIBABA**, một ứng dụng thương mại điện tử chạy Spring Boot trên ECS hoặc ACK, lưu đơn hàng vào ApsaraDB RDS, ghi access/event logs vào SLS và dùng OSS cho tệp. Doanh nghiệp muốn xem **số đơn mỗi phút, doanh thu theo cửa hàng, hàng tồn kho có biến động, tỷ lệ lỗi thanh toán** mà không phải chạy full-table SQL query lên RDS liên tục.

**Realtime Compute for Apache Flink** là dịch vụ managed stream/batch processing dựa trên Apache Flink do Alibaba Cloud cung cấp. Thay vì tự quản lý cluster Flink, JobManager, TaskManager, checkpoint infrastructure và nâng cấp runtime trên ECS/ACK, người vận hành phát triển job, cấp resources, cấu hình data connectors, quản lý deployments và giám sát job qua console/API.

~~~mermaid
flowchart LR
    WEB["Spring Boot / Web / Apps"] --> KAFKA["Message Queue for Apache Kafka"]
    WEB --> SLS["SLS logs"]
    RDS["RDS MySQL orders"] --> CDC["MySQL binlog CDC source"]
    KAFKA --> FLINK["Realtime Compute for Apache Flink"]
    SLS --> FLINK
    CDC --> FLINK
    FLINK --> HG["Hologres realtime serving"]
    FLINK --> PAIMON["Paimon / OSS data lake"]
    FLINK --> MC["MaxCompute offline analytics"]
    HG --> BI["Dashboard / API"]
    MC --> BI
~~~

**Đường dữ liệu không chỉ là copy từng record.** Flink có thể làm sạch JSON, chuẩn hóa thời gian, loại duplicate events, join thông tin danh mục, tính cửa sổ theo phút và xuất **updates/changelog** về nơi lưu kết quả.

### 1.1. Batch, streaming và CDC khác nhau ra sao?

| Kiểu xử lý | Input | Thời điểm xử lý | Ví dụ | Đánh đổi |
| --- | --- | --- | --- | --- |
| **Batch ETL** | Dữ liệu hữu hạn ở OSS/RDS/MaxCompute | Theo lịch hoặc theo batch | Báo cáo cuối ngày | Đơn giản hơn, độ trễ lớn |
| **Event streaming** | Kafka/SLS events liên tục | Khi event đến | Page views, order-created events | Cần time semantics/state/recovery |
| **Database CDC** | Snapshot + transaction changes/binlog | Theo thay đổi DB | Đồng bộ orders từ RDS | Yêu cầu binlog, schema, privileges |
| **Streaming enrichment** | Stream + dimension tables | Theo từng event | Join order với thông tin sản phẩm | Cần cache/lookup, temporal consistency |
| **Streaming aggregation** | Stream có event time | Theo window/keys | Doanh thu mỗi phút | Watermark/late events/state |
| **Stream–batch unification** | Cả finite/bounded và unbounded | Theo chế độ job | Backfill + xử lý incremental | Connector/SQL semantics có thể khác |

**Flink không thay thế trực tiếp RDS** làm transactional database và **Hologres không phải Kafka message broker**. Mỗi lớp có nhiệm vụ: broker giữ input log, Flink biến đổi/trạng thái, storage/sink phục vụ analytics.

### 1.2. Nên dùng Flink khi nào?

**Nên cân nhắc Flink** khi yêu cầu tổng hợp liên tục, event-time windows, nhiều sources, stateful joins, phát hiện pattern, CDC và pipeline có yêu cầu phục hồi. **Không nhất thiết cần Flink** cho một dashboard đọc vài bảng mỗi giờ: MaxCompute scheduled SQL hoặc một API query RDS được tối ưu có thể rẻ và đơn giản hơn.

Một pipeline trung bình vẫn có thể có **latency vài giây hoặc hơn**, tùy broker lag, watermark, checkpoint, sink buffering và trạng thái resource. “Realtime” là một mục tiêu đo bằng **event-to-visibility latency**, không đồng nghĩa kết quả luôn xuất hiện tức thì.

## 2. Kiến trúc dịch vụ và các khối điều hành

### 2.1. Từ workspace đến running operators

~~~mermaid
flowchart TB
    WS["Flink Workspace trong Region + VPC"] --> NS["Namespace: dev / prod"]
    NS --> DRAFT["Data Development: SQL draft / JAR / Python / YAML CDC"]
    DRAFT --> DEPLOY["Deployment: version + settings"]
    DEPLOY --> QUEUE["Resource Queue: CUs / capacity"]
    QUEUE --> JM["JobManager: scheduling, checkpoint coordination"]
    JM --> TM1["TaskManager / Subtasks"]
    JM --> TM2["TaskManager / Subtasks"]
    TM1 --> STATE["Checkpoint / Savepoint state storage"]
    TM2 --> STATE
~~~

| Thành phần | Trách nhiệm | Lưu ý vận hành |
| --- | --- | --- |
| **Workspace** | Ranh giới region/network/billing và console | Có VPC/vSwitch khi tạo; phí management có thể còn dù job dừng |
| **Namespace** | Tổ chức tài nguyên, quyền và môi trường trong workspace | Không tự thay network isolation/app authentication |
| **SQL draft** | Mã SQL trong Data Development | Sửa draft **chưa tự đổi** running job |
| **Artifact** | JAR/Python dependency đưa lên môi trường | Quản lý checksum/versions, tránh upload secret |
| **Deployment** | Bản job có thể start/restart với cấu hình cụ thể | Deploy xong **chưa phải** job đang Running |
| **Resource queue** | Capacity và phân phối CUs cho jobs | Thiếu capacity có thể khiến job Pending/Failed |
| **JobManager (JM)** | Điều phối, scheduling, recovery/checkpoints | Lỗi JM ảnh hưởng availability |
| **TaskManager (TM)** | Thực thi các operator subtasks | Memory/CPU/network/backpressure |
| **Operator** | Source, filter, join, aggregation, sink | Mỗi operator có parallelism/state khác nhau |
| **Checkpoint/savepoint** | Lưu state để phục hồi/migration | Không thay backup/retention của sink |

### 2.2. Alibaba Cloud Ververica Runtime (VVR)

Dịch vụ managed sử dụng **Ververica Runtime (VVR)** với phiên bản/tính năng có thể khác một Apache Flink tự cài. Khi mở SQL draft/JAR deployment, cần chọn **engine version** đang được hỗ trợ và đánh dấu **Recommended** hoặc **Stable** trên console.

Một số ví dụ về khác biệt theo tài liệu năm 2026:

- **Flink CDC YAML ingestion** yêu cầu **VVR 8.0.9 trở lên**.
- Kafka dùng làm **source trong YAML ingestion** có yêu cầu phiên bản riêng, ví dụ VVR 8.0.10 trở lên.
- Các connector mới như PostgreSQL CDC hoặc Iceberg trong **YAML ingestion** có giới hạn VVR cao hơn; không tự suy hỗ trợ từ Apache Flink upstream.
- Một số chức năng đặc thù như **APPLY_WATERMARK** yêu cầu **VVR 11.9+**, không dùng trong lab phiên bản cũ mà thiếu feature.
- Python DataFrame API trong VVR 11.8+ có cách chuẩn bị dependency riêng, không giống PyFlink của mọi bản mã nguồn mở.

**Bắt buộc đối chiếu connector support matrix theo đúng VVR version** trước khi triển khai. Một job Flink SQL chạy ở máy local có thể không chạy nguyên trạng trên managed VVR nếu connector JAR, option hoặc UDF khác.

### 2.3. SQL, JAR, Python và YAML CDC

| Hình thức | Nên dùng khi | Ưu điểm | Cần kiểm tra |
| --- | --- | --- | --- |
| **Flink SQL** | Filter, join, aggregation, CDC sources, sinks | Tương đối ít code, dễ review | SQL dialect, changelog semantics, connectors |
| **DataStream JAR (Java/Scala)** | Stateful logic đặc thù, timers, custom process | Linh hoạt, type/state APIs | Dependencies, UIDs, serializer/state compatibility |
| **Python / PyFlink** | Logic Python hỗ trợ trong managed runtime | Quen thuộc cho Python teams | Version Python, packaging, performance/UDF |
| **Flink CDC YAML ingestion** | Full DB snapshot + incremental schema/data sync | Khai báo source/sink data ingestion | VVR/version và supported connectors |

**YAML ingestion là một loại job riêng**, không phải file YAML Kubernetes Deployment. Một SQL CDC table và một Flink CDC ingestion YAML đều có thể đọc MySQL changes nhưng có cấu hình và khả năng schema evolution khác nhau.

### 2.4. Kiến trúc phát triển và production

Theo tài liệu Alibaba Cloud, deployment tách môi trường phát triển khỏi production: **edit draft → validate/preview → deploy → start/restart**. Thay đổi SQL draft không tự cập nhật job đang chạy. **Session cluster** có thể tiện cho debugging nhưng theo tài liệu không hỗ trợ đầy đủ monitoring/alerting/auto-tuning và không nên dùng làm production deployment target.

Với team có GitOps/CI:

1. SQL/JAR được version control, review schema/connector options.
2. Secret values không hardcode trong Git; lưu trong managed secret variables.
3. Build artifact theo version/hash, deploy vào namespace dev.
4. Validate schema, checkpoint/recovery, dữ liệu đối chiếu.
5. Promote vào resource queue/namespace prod có quota và alerts.
6. Khi đổi operator/state, chuẩn bị **savepoint + compatibility plan** thay vì restart stateless tùy tiện.

## 3. Data pipeline từ ingestion đến serving

### 3.1. Kiến trúc thực tế cho doanh thu đơn hàng

~~~mermaid
flowchart TB
    API["Spring Boot Order API"] -->|"order-created / paid events"| KAFKA["Kafka topic: shop-order-events"]
    RDS["RDS MySQL: orders"] -->|"CDC initial snapshot + binlog"| CDC["Flink MySQL CDC"]
    KAFKA --> ETL["Flink SQL: parse, dedup, event-time window"]
    CDC --> DIM["Flink SQL: upsert / enrich"]
    DIM --> ETL
    ETL --> HG["Hologres: sales_by_minute"]
    ETL --> LAKE["Paimon / OSS analytic lake"]
    HG --> DASH["Sales dashboard"]
    LAKE --> MC["MaxCompute batch analytics"]
~~~

Hai dòng dữ liệu **events do ứng dụng phát** và **CDC từ DB** có thể biểu diễn cùng một sự kiện kinh doanh. Nếu kết hợp cả hai mà không thiết kế correlation/deduplication, dashboard có thể **đếm doanh thu hai lần**. Chọn nguồn chuẩn (ví dụ RDS orders CDC hoặc outbox event) cho từng chỉ số, gắn event ID/transaction ID và xác định semantics rõ ràng.

### 3.2. Các lựa chọn source

| Source | Dữ liệu và cơ chế | Khả năng | Cần lưu ý |
| --- | --- | --- | --- |
| **Apache Kafka/Message Queue for Apache Kafka** | Message log theo partition/offset | Event stream, replay theo retention | Partitions, consumer group, offset retention |
| **RDS MySQL CDC** | Snapshot sau đó đọc binlog | Đồng bộ thay đổi INSERT/UPDATE/DELETE | Binlog retention, quyền user, PK, schema changes |
| **SLS (Simple Log Service)** | Logs/events theo Logstore, shards/cursor | Clickstreams, access/security logs | Project/Logstore, token, quotas, timestamps |
| **OSS/Paimon/MaxCompute** | Bounded hoặc analytic tables theo connector | Backfill, lakehouse/batch | Connector mode, partition/commit semantics |
| **RocketMQ/EventBridge** | Event messaging/integration | Theo loại connector tương thích | Delivery/retry, schema, version support |

Không suy một connector có hỗ trợ **source/sink/lookup/batch/stream** chỉ từ tên dịch vụ. Ví dụ **Kafka SQL connector** chủ yếu dùng append event, còn **Hologres** và **Paimon** có thể giữ update/delete changelog tùy configuration; phải kiểm tra ma trận connector của VVR.

### 3.3. Lựa chọn sink

| Sink | Dùng khi | Cần cân nhắc |
| --- | --- | --- |
| **Hologres** | Phân tích tương tác gần realtime, serving aggregates/BI | Primary key/upsert, write capacity, transactions |
| **Paimon (data lake)** | Upsert lakehouse, snapshot và stream-batch analytic | Table catalog/storage, file compaction, schema evolution |
| **MaxCompute** | Dữ liệu quy mô lớn, báo cáo batch/warehouse | Sink mode, partition/watermark, độ trễ visibility |
| **OSS** | Raw/archive và intermediate storage | Không tự tạo transaction/changelog trên file rời |
| **Kafka** | Đưa enriched events cho downstream | Append vs upsert/retract, topic retention |
| **RDS MySQL** | Một số kết quả nhỏ cần phục vụ OLTP | Connection/TPS limit, không dùng làm massive write sink |
| **Print** | Debug và học SQL | In vào TaskManager logs, **không phải production sink** |

Nếu muốn **dashboard cập nhật số doanh thu phút hiện tại**, thường cân nhắc **Hologres upsert**; nếu chỉ cần phân tích cuối ngày, dữ liệu vào **MaxCompute/Paimon/OSS** có thể đủ.

### 3.4. Schema contract và chất lượng dữ liệu

Sự kiện order ví dụ:

~~~json
{
  "event_id": "evt-20261129-0001",
  "order_id": 1200456,
  "shop_id": 42,
  "user_id": 907,
  "event_type": "ORDER_PAID",
  "amount": "250000.00",
  "currency": "VND",
  "event_time_text": "2026-11-29 10:01:12"
}
~~~

**Các trường quan trọng:**

- **event_id** giúp deduplicate khi producer/retry phát trùng.
- **order_id** liên kết dữ liệu nghiệp vụ, không dùng làm event ID nếu một order có nhiều events.
- **event_type** phân biệt CREATE, PAID, CANCELLED và REFUNDED; tính **gross vs net revenue** phải quy định từ đầu.
- **amount** nên biểu diễn bằng DECIMAL (hoặc integer minor units) thay vì FLOAT/DOUBLE nếu cần tổng tiền chính xác.
- **event_time_text** thể hiện business event time; với production nên chuẩn hóa timestamp kèm timezone/UTC/epoch từ nguồn.
- **currency** bắt buộc nếu nhiều đồng tiền; cộng amount đa tiền tệ mà không chuyển đổi là sai.

Một pipeline chuẩn cần **schema version**, nullability, accepted event types, error handling cho JSON hỏng, PII minimization và retention. Không để biến đổi schema âm thầm khiến ORDER_PAID đổi tên trường mà dashboard vẫn cho số 0 không cảnh báo.

## 4. Event time, processing time, watermark và kết quả đến muộn

### 4.1. Ba khái niệm thời gian

| Time | Nguồn | Ví dụ | Mục đích |
| --- | --- | --- | --- |
| **Event time** | Timestamp khi nghiệp vụ thật sự xảy ra | User thanh toán lúc 10:00:05 | Cửa sổ theo thời gian thực tế |
| **Ingestion time** | Khi broker/ingestion nhận event | Kafka nhận lúc 10:00:08 | Quan sát delay ingestion |
| **Processing time** | Clock của Flink lúc xử lý | Flink xử lý lúc 10:00:12 | Dễ chạy, nhưng kết quả chịu ảnh hưởng lag |

Với doanh thu “mỗi phút”, **event time** thường đúng hơn: nếu một event của 10:00 đến lúc 10:03, nó thuộc phút 10:00. Dùng processing time sẽ đưa nó sang phút 10:03 và gây lệch báo cáo.

### 4.2. Watermark là tiến độ event-time, không phải timeout

Trong Flink SQL:

~~~sql
-- Trích đoạn định nghĩa table; connector thật cấu hình ở phần WITH.
event_time_text STRING,
event_time AS TO_TIMESTAMP(event_time_text, 'yyyy-MM-dd HH:mm:ss'),
WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
~~~

Watermark biểu thị **nhận định có tiến bộ theo event time**: engine tin rằng dữ liệu cũ hơn watermark có khả năng rất thấp còn đến, nên có thể hoàn tất các event-time windows. Dùng watermark trễ 5 giây **không bảo đảm** tất cả events đến trong 5 giây; những events đến sau có thể bị bỏ, đưa sang late side output (DataStream) hoặc xử lý theo semantics tương ứng.

~~~text
Event time       Event đến ở Flink       Cửa sổ 1 phút
10:00:10         10:00:10               [10:00,10:01)
10:00:55         10:00:57               [10:00,10:01)
10:00:45         10:01:02 (late 17s)    [10:00,10:01)
10:01:12         10:01:13               [10:01,10:02)

Kết quả phút 10:00 chỉ chốt khi watermark đã đi qua ranh giới window
và theo chiến lược lateness/trigger mà job hỗ trợ.
~~~

### 4.3. TUMBLE, HOP và SESSION windows

| Kiểu | Ý nghĩa | Ví dụ ứng dụng |
| --- | --- | --- |
| **Tumbling window** | Cửa sổ có kích thước cố định, không chồng lấn | Doanh thu mỗi phút |
| **Hopping window** | Cửa sổ trượt theo bước nhảy, chồng lấn | Tổng doanh thu 10 phút gần nhất, cập nhật mỗi phút |
| **Session window** | Nhóm sự kiện theo khoảng im lặng | Một phiên tương tác của user |
| **Global/keyed state** | Không chia cửa sổ cố định, quản lý state liên tục | Last known status, dedup, CEP |

Trong Flink SQL VVR, **table-valued window functions** với cú pháp TUMBLE(TABLE ..., DESCRIPTOR(time_col), INTERVAL ...) là dạng thực hành phù hợp. Một số tài liệu cũ dùng group window TUMBLE(time_col, ...); không trộn các cú pháp của phiên bản khác trong cùng ví dụ.

### 4.4. Watermark bị đứng và dữ liệu đến trễ

Watermark có thể chậm hoặc không tiến khi một **Kafka partition idle**, một source shard có sự kiện cũ bất thường, upstream lag hoặc operator bị backpressure. Khi đó:

- Window chưa được chốt, dashboard ít cập nhật dù job vẫn Running.
- State/window size tăng, checkpoint nặng.
- Sau restart, event-time windows có thể chốt một loạt khi watermark bắt kịp.

Để xử lý, kiểm tra **watermark per subtask**, Kafka lag, source idle handling và watermark strategy tương ứng. **Không tăng watermark delay vô hạn** để “không mất sự kiện”, vì thời gian chốt kết quả và state cost cũng tăng. Với báo cáo cần đối soát, dùng **correction/upsert/backfill** cho dữ liệu quá muộn.

### 4.5. Changelog output khác append-only

Một query tính tổng theo một key trên stream liên tục có thể phát nhiều lần cập nhật:

~~~text
shop_id=42  revenue=250000   (+INSERT)
shop_id=42  revenue=370000   (+UPDATE)
shop_id=42  revenue=350000   (+UPDATE sau refund/correction)
~~~

Không phải sink nào cũng nhận **UPDATE/DELETE/retraction**. Đưa một **updating stream** vào Kafka append-only sink hoặc một file sink chỉ nhận INSERT có thể không hợp lệ hoặc dẫn đến nhiều hàng đại diện cùng một business key. Với Hologres/Paimon, phải khai báo **PRIMARY KEY ... NOT ENFORCED** theo đúng connector và cấu hình upsert/changelog đúng.

## 5. Lab SQL không phụ thuộc hệ thống ngoài: Datagen → TUMBLE → Print

### 5.1. Vì sao bắt đầu bằng Datagen và Print?

Khi mới học Flink SQL, việc phải tạo Kafka topic, security group, MySQL account, Hologres table và chỉnh quyền VPC cùng lúc dễ khiến người học không phân biệt được **lỗi SQL** với **lỗi connector/network**. Alibaba Cloud có **Datagen connector** phát sinh dữ liệu thử và **Print connector** ghi kết quả vào **TaskManager logs**.

Lab này cần **một Flink workspace được cấp quyền và ít CUs**, không cần Kafka/RDS/Hologres. Đây là stream **giả lập**, không tạo doanh thu thật và không làm thay đổi database nào.

### 5.2. Mã Flink SQL cho processing-time window

~~~sql
-- SQL draft: sales-by-user-lab
-- Datagen tạo order_id tuần tự và user_id ngẫu nhiên.
-- pt AS PROCTIME() là processing-time column cho lab.
CREATE TEMPORARY TABLE orders_demo (
  order_id BIGINT,
  user_id BIGINT,
  amount DECIMAL(10, 2),
  pt AS PROCTIME()
) WITH (
  'connector' = 'datagen',
  'rows-per-second' = '10',
  'fields.order_id.kind' = 'sequence',
  'fields.order_id.start' = '1',
  'fields.order_id.end' = '1000000',
  'fields.user_id.kind' = 'random',
  'fields.user_id.min' = '1',
  'fields.user_id.max' = '20'
);

-- Print nhận dữ liệu để kiểm tra, không dùng làm sink production.
CREATE TEMPORARY TABLE sales_print (
  window_start TIMESTAMP(3),
  window_end TIMESTAMP(3),
  user_id BIGINT,
  order_count BIGINT,
  total_amount DECIMAL(20, 2)
) WITH (
  'connector' = 'print',
  'logger' = 'true'
);

INSERT INTO sales_print
SELECT
  window_start,
  window_end,
  user_id,
  COUNT(*) AS order_count,
  SUM(amount) AS total_amount
FROM TABLE(
  TUMBLE(TABLE orders_demo, DESCRIPTOR(pt), INTERVAL '1' MINUTE)
)
GROUP BY window_start, window_end, user_id;
~~~

**Điều cần lưu ý về đoạn SQL:**

- Cú pháp **PROCTIME()** dùng clock xử lý; kết quả dễ kiểm tra nhưng **không phù hợp** để tính business minutes khi Kafka events đến muộn.
- Datagen **không cung cấp dữ liệu giao dịch cố định**, nên amount là random và số liệu thay đổi theo lần chạy.
- Ví dụ khai báo **order_id sequence 1..1.000.000** cho lab hữu hạn; khi nguồn hoàn tất hoặc replay phải nhận biết điều đó.
- Với SQL engine/connector version khác, có thể cần điều chỉnh loại số, giới hạn datagen hoặc supported options. Validate draft trong console trước khi deploy.
- **Print output nằm trong TaskManager logs**, không phải dòng dữ liệu hiển thị trong SQL editor như một query SELECT ở database.
- Một số VVR sử dụng các cách cấu hình logger/print output khác; đối chiếu **Print connector** theo engine version.

### 5.3. Quy trình trên console

1. Trong Realtime Compute console, chọn workspace và mở **Console**.
2. Vào **Data Development / Development → ETL**, tạo **New Blank Stream Draft**.
3. Đặt tên **sales-by-user-lab**, chọn VVR version có nhãn Recommended/Stable.
4. Dán SQL, lưu, chạy **syntax validation/deep check** và **Debug/Preview** nếu có.
5. Chọn **Deploy**, đặt target resource queue.
6. Vào **O&M / Operation Center → Deployments / Job O&M**, tìm deployment.
7. **Start** ở Initial Mode; quan sát trạng thái **Running**, JobManager/TaskManager và metrics.
8. Trong **Logs → Running Task Managers**, mở TaskManager log và tìm **PrintSinkOutputWriter** hoặc log từ Print connector.
9. Sau khi lấy đủ mẫu, **Cancel/Stop job lab** và xác minh job không còn chạy.

**Không coi Deploy tương đương Start.** Tài liệu Alibaba Cloud nhấn mạnh bản deployment chỉ có hiệu lực chạy sau khi start/restart. Đổi SQL hoặc connector options cần redeploy và kiểm tra trạng thái khởi động.

### 5.4. Kết quả mong đợi

Với mỗi cửa sổ 1 phút, có một kết quả cho từng user ID xuất hiện. Bảng giả định:

| window_start | window_end | user_id | order_count | total_amount |
| --- | --- | --- | --- | --- |
| 10:00:00 | 10:01:00 | 1 | 32 | 145623.90 |
| 10:00:00 | 10:01:00 | 2 | 27 | 110834.20 |
| 10:01:00 | 10:02:00 | 1 | 29 | 138402.10 |

**Số trong bảng chỉ minh họa**, không phải kết quả thực tế Datagen. Nếu không thấy output ngay, có thể do **window chưa kết thúc**, log level, job chưa Running, sink lỗi hoặc source không phát rows.

### 5.5. Đổi thành event-time lab

Khi dùng **Kafka/SLS với timestamp thật**, thay processing time bằng computed event time:

~~~sql
-- Trích đoạn trong CREATE TABLE kafka_orders, xem phần tiếp theo.
event_time_text STRING,
event_time AS TO_TIMESTAMP(event_time_text, 'yyyy-MM-dd HH:mm:ss'),
WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
~~~

Sau đó thay **DESCRIPTOR(pt)** bằng **DESCRIPTOR(event_time)**. Đối chiếu timezone: chuỗi không kèm timezone phải có **quy ước** (ví dụ UTC), và các SQL timestamp types/SESSION LOCAL TIME ZONE có thể ảnh hưởng ranh giới cửa sổ. Production nên dùng timestamp có offset/UTC và kiểm thử daylight-saving time nếu phục vụ nhiều Region.

## 6. Pipeline Kafka → Flink SQL → Hologres

### 6.1. Khi nào đưa Kafka vào kiến trúc?

Kafka tạo **durable event log** với partitions và retention, cho phép Flink xử lý/replay theo offsets và nhiều consumers độc lập. Trường hợp tốt là **order events** phát từ outbox của Spring Boot/RDS qua event publisher có retry/deduplication.

~~~mermaid
flowchart LR
    API["Spring Boot"] --> OUTBOX["RDS outbox / reliable producer"]
    OUTBOX --> KAFKA["Kafka topic: shop-order-events"]
    KAFKA --> FLINK["Flink SQL Kafka Source"]
    FLINK --> FILTER["Filter / Dedup / Window"]
    FILTER --> HOLO["Hologres order_sales_1m"]
    HOLO --> DASH["Dashboard"]
~~~

**Không gửi business event vào Kafka trước khi DB transaction COMMIT rồi giả định chúng là atomic**; nếu DB rollback, Kafka có thể đã nhận event. Transactional outbox hoặc một cơ chế dual-write đáng tin cậy giúp gắn event vào DB commit. Bản thân Flink checkpoint không sửa được dual-write ở producer.

### 6.2. Topic và schema contract

Ví dụ topic: **shop-order-events**, key là **shop_id** hoặc **order_id** theo yêu cầu ordering. JSON value:

~~~json
{
  "event_id": "evt-001",
  "order_id": 1200456,
  "shop_id": 42,
  "event_type": "ORDER_PAID",
  "amount": 250000.00,
  "currency": "VND",
  "event_time_text": "2026-11-29 10:01:12"
}
~~~

Kafka **chỉ bảo đảm thứ tự trong một partition**, không toàn bộ topic. Nếu dùng order_id làm key để giữ thứ tự các trạng thái của một order, phần tổng hợp theo shop_id vẫn có thể nhận events từ nhiều partitions; cần phân tích duplicate/out-of-order riêng.

### 6.3. SQL Kafka Source với watermark

~~~sql
-- Các giá trị host/topic/group là placeholder.
-- Không hardcode SASL password hoặc AccessKey vào SQL source control.
CREATE TEMPORARY TABLE kafka_orders (
  event_id STRING,
  order_id BIGINT,
  shop_id BIGINT,
  event_type STRING,
  amount DECIMAL(18, 2),
  currency STRING,
  event_time_text STRING,
  event_time AS TO_TIMESTAMP(event_time_text, 'yyyy-MM-dd HH:mm:ss'),
  WATERMARK FOR event_time AS event_time - INTERVAL '5' SECOND
) WITH (
  'connector' = 'kafka',
  'topic' = 'shop-order-events',
  'properties.bootstrap.servers' = 'KAFKA_BROKER_1:9092,KAFKA_BROKER_2:9092',
  'properties.group.id' = 'flink-shop-sales-v1',
  'properties.auto.offset.reset' = 'earliest',
  'scan.startup.mode' = 'group-offsets',
  'format' = 'json',
  'json.ignore-parse-errors' = 'false'
);
~~~

**Quan trọng về offsets:**

- Với **stateful restart từ checkpoint/savepoint**, Flink ưu tiên **offset trong state** thay vì tùy ý đọc lại từ earliest.
- Với **Initial/Stateless start**, lựa chọn **scan.startup.mode** và consumer group quyết định điểm đọc.
- Nếu group mới chưa có committed offsets, **properties.auto.offset.reset = earliest** là fallback; mặc định và behavior có thể khác theo connector version.
- Nếu Kafka retention đã xóa các offsets cần cho recovery, job có thể lỗi hoặc reset theo policy, gây **data gap hoặc replay**. Theo dõi retention và backup/backfill plan.

**Không dùng earliest-offset trên production mà chưa dự toán replay volume và sink deduplication.** Một job báo cáo tiền có thể đếm đôi cả tháng dữ liệu nếu làm lại từ đầu và sink chỉ append.

### 6.4. Định nghĩa bảng kết quả Hologres

Giả sử DBA đã tạo bảng **shop_sales_1m** trong Hologres, có primary key **(shop_id, window_start)**. Flink SQL sink template:

~~~sql
-- Template cấu hình theo Hologres connector version.
-- Physical table phải tồn tại và kiểu cột/primary key phải khớp.
CREATE TEMPORARY TABLE hologres_sales_1m (
  window_start TIMESTAMP(3),
  window_end TIMESTAMP(3),
  shop_id BIGINT,
  order_count BIGINT,
  total_amount DECIMAL(20, 2),
  PRIMARY KEY (shop_id, window_start) NOT ENFORCED
) WITH (
  'connector' = 'hologres',
  'dbname' = 'shop_analytics',
  'tablename' = 'shop_sales_1m',
  'endpoint' = 'HOLOGRES_VPC_ENDPOINT',
  'username' = '${secret_values.holo_user}',
  'password' = '${secret_values.holo_password}'
);
~~~

**Đây là template cần thay placeholders và xác minh trên VVR/Hologres phiên bản thật.** Tùy version, options cho conflict resolution, changelog, flush, partial update và chính sách upsert khác nhau. Với VVR 11+ có thể có **sink.on-conflict-action**; không trộn bất cẩn với các options VVR 8 cũ.

**PRIMARY KEY ... NOT ENFORCED** trong Flink SQL khai báo kỳ vọng/khả năng connector, **không tự tạo constraint vật lý** ở Hologres. DBA phải tạo schema/primary key/sort/distribution phù hợp và kiểm chứng update semantics.

### 6.5. Window aggregation về Hologres

~~~sql
-- Giả định đã khai báo kafka_orders và hologres_sales_1m ở trên.
INSERT INTO hologres_sales_1m
SELECT
  window_start,
  window_end,
  shop_id,
  COUNT(*) AS order_count,
  SUM(amount) AS total_amount
FROM TABLE(
  TUMBLE(
    TABLE kafka_orders,
    DESCRIPTOR(event_time),
    INTERVAL '1' MINUTE
  )
)
WHERE event_type = 'ORDER_PAID'
  AND currency = 'VND'
GROUP BY window_start, window_end, shop_id;
~~~

**Ví dụ này đếm ORDER_PAID events, không phải số order duy nhất và cũng chưa tính refunds.** Nếu producer có thể phát nhiều ORDER_PAID cho cùng một order/event ID, cần **deduplication** trước aggregation. Nếu có ORDER_REFUNDED hoặc ORDER_CANCELLED, muốn **net revenue** phải có logic changelog/bù trừ riêng và sink hỗ trợ updates; không được gọi kết quả trên là doanh thu ròng.

### 6.6. Hologres sink và end-to-end exactly-once

Một aggregation window có thể xuất kết quả cuối theo watermark, nhưng **replay sau lỗi** vẫn có thể khiến sink nhận lại cùng window aggregate. **Flink exactly-once state không có nghĩa mọi external sink đều exactly-once**.

| Kỹ thuật | Đạt được gì? | Điều kiện |
| --- | --- | --- |
| Kafka offsets trong checkpoint | Khôi phục vị trí đọc nhất quán với state | Checkpoint thành công, offsets còn trong retention |
| Stateful window checkpoint | Không mất kết quả tích lũy nội bộ trước checkpoint | State compatible, storage phục hồi |
| Hologres PK + upsert | Replay cùng key cập nhật/ghi đè record | PK vật lý và connector conflict semantics đúng |
| Transactional/2PC sink | Có thể commit đồng bộ với checkpoint | Connector và sink hỗ trợ thực sự |
| event_id dedup state | Giảm trùng business events | TTL đủ dài, event IDs chính xác |
| Data reconciliation | Phát hiện sai lệch sau outage/replay | Có nguồn sự thật RDS/ledger đối chiếu |

**Không dùng PK upsert như bằng chứng tổng tiền chắc chắn đúng** nếu tính SUM từ dữ liệu producer trùng lặp: upsert chỉ tránh duplicate rows ở **kết quả cuối**, không tránh giá trị aggregate bị đếm trùng bên trong.

### 6.7. Nếu dashboard cần “đang diễn ra” thay vì chỉ cửa sổ đã chốt

Tumbling-window append kết quả khi window chốt theo watermark; dashboard có thể thiếu số **phút hiện tại**. Có thể:

- Dùng **continuous/over aggregation** và upsert changelog vào Hologres.
- Thiết kế một table cho **provisional metrics** và một table cho **finalized metrics**.
- Chấp nhận dashboard cập nhật trễ một cửa sổ nhưng kết quả rõ nghĩa.
- Khi dùng early firing hoặc custom triggers, phải kiểm chứng connector changelog support và late corrections.

Lựa chọn nào cũng phải định nghĩa **event-to-visibility latency**, freshness SLO và dữ liệu sửa lại khi event quá muộn.

## 7. MySQL CDC: snapshot + binlog → pipeline

### 7.1. Vì sao cần CDC?

Không phải ứng dụng nào cũng có event publisher tin cậy. **Change Data Capture (CDC)** đọc changes từ **RDS MySQL binlog**, cho phép lấy snapshot lịch sử rồi tiếp tục đọc INSERT/UPDATE/DELETE gần realtime. Với analytics order table, CDC giúp bám sát dữ liệu đã **commit**.

~~~mermaid
flowchart LR
    RDS["RDS MySQL orders"] --> SNAP["Full snapshot / incremental snapshot"]
    RDS --> BINLOG["MySQL binlog updates"]
    SNAP --> FLINK["Flink CDC state + offset"]
    BINLOG --> FLINK
    FLINK --> DEDUP["Normalize & DDL/schema handling"]
    DEDUP --> PAIMON["Paimon / Hologres upsert"]
~~~

Theo Alibaba Cloud MySQL connector 2026, MySQL CDC source thường:

1. Phân chia bảng theo primary key để **scan dữ liệu ban đầu**.
2. Ghi **binlog offset** và snapshot progress vào state/checkpoints.
3. Hoàn tất snapshot và chuyển sang **binlog streaming**.
4. Khi job failure, có thể resume chunks/offsets đã checkpointed, nếu dữ liệu và binlog còn khả dụng.

### 7.2. Điều kiện trước khi bật MySQL CDC

| Điều kiện | Vì sao |
| --- | --- |
| Engine/edition/version RDS hỗ trợ binlog CDC | Connector cần đọc thay đổi |
| Binlog enabled và retention đủ | Job outage lâu có thể mất offsets |
| User riêng với quyền SELECT/REPLICATION cần thiết | Least privilege, không dùng root |
| Table có primary key ổn định | Snapshot partitioning và upsert semantics |
| VPC/private endpoint đúng | Flink workspace cần reachability đến RDS |
| Server ID / replication connection uniqueness | Tránh collision khi parallel CDC readers |
| Snapshot workload/baseline RDS | Initial scan có thể gây I/O/CPU |
| Schema evolution policy | ADD/DROP/RENAME/type changes tác động sink |
| Backup/PITR và rollback | CDC không thay RDS backups |

**Bảo mật:** User quyền đọc binlog chỉ nên được cấp đúng phạm vi, các secret variables/credentials quản lý trong console được cấp quyền. Không lưu plaintext RDS password trong SQL repo hoặc in logs.

### 7.3. SQL CDC Source template

~~~sql
-- Template RDS MySQL; kiểm tra connector version trước khi deploy.
CREATE TEMPORARY TABLE mysql_orders_cdc (
  order_id BIGINT,
  shop_id BIGINT,
  user_id BIGINT,
  order_status STRING,
  amount DECIMAL(18, 2),
  updated_at TIMESTAMP(3),
  PRIMARY KEY (order_id) NOT ENFORCED
) WITH (
  'connector' = 'mysql',
  'hostname' = 'RDS_MYSQL_PRIVATE_ENDPOINT',
  'port' = '3306',
  'username' = '${secret_values.cdc_user}',
  'password' = '${secret_values.cdc_password}',
  'database-name' = 'shop',
  'table-name' = 'orders'
);
~~~

Một số MySQL connector examples dùng **server-id**, **scan.incremental.snapshot.enabled**, **server-time-zone**, **debezium.* options**. Các options/version có thể thay đổi; không copy options từ tài liệu cũ nếu connector mới có semantics khác. Với binary logs và clock/timezone, phải kiểm tra tính đúng của **updated_at**, đặc biệt TIMESTAMP vs DATETIME.

### 7.4. SQL CDC table và YAML Flink CDC ingestion

**SQL CDC source** đọc table changes để dùng trong ETL, join và aggregation. **YAML Flink CDC ingestion** phục vụ đồng bộ dữ liệu/bảng, mapping schema và có thể hỗ trợ full database sync vào sinks như Paimon/Hologres.

Ví dụ định dạng tối giản của **YAML ingestion**, chỉ để đọc cấu trúc:

~~~yaml
# Pseudoconfiguration, KHÔNG phải file deploy hoàn chỉnh.
source:
  type: mysql
  name: MySQL Source
  hostname: RDS_MYSQL_PRIVATE_ENDPOINT
  port: 3306
  username: "${secret_values.cdc_user}"
  password: "${secret_values.cdc_password}"
  tables: "shop.orders"
  server-id: 7601-7604

sink:
  type: paimon
  name: Paimon Sink
  # Bổ sung catalog/warehouse/table mapping theo VVR và docs.
~~~

**Cảnh báo:** Đây là **khung mô tả**, thiếu Paimon catalog/warehouse config và các required options. Không apply trực tiếp. VVR 8.0.9+ hỗ trợ YAML ingestion, các loại source/sink được bổ sung theo phiên bản; xem **Supported Flink CDC source and sink modules** trước khi chọn.

### 7.5. Vì sao CDC không tự bảo đảm đúng business revenue?

Một đơn có lifecycle:

~~~text
10:00  INSERT order status=PENDING amount=250000
10:02  UPDATE status=PAID
10:10  UPDATE status=REFUNDED
~~~

Nếu analytics đếm **INSERT + UPDATE** như ba đơn khác nhau, doanh thu sai. **CDC là changelog**, không phải một dòng append event cho mỗi giao dịch kinh tế. Phải xác định:

- Latest-state view: upsert theo **order_id**.
- Paid orders metric: chuyển từ **PENDING → PAID** mới cộng.
- Refund metric: **PAID → REFUNDED** mới trừ theo business rules.
- Handling update-before/update-after và delete events theo connector changelog.
- RDS corrections/reversals có thể yêu cầu retractions/upserts ở sink.

Với kế toán/thanh toán, pipeline analytics chỉ phục vụ giám sát; số quyết toán cần đối soát với ledger giao dịch chính thức.

### 7.6. CDC schema evolution

Thay đổi schema RDS là sự kiện vận hành:

| DDL | Nguy cơ |
| --- | --- |
| ADD nullable column | Sink cũ có thể bỏ qua, schema mapping cần update |
| RENAME column | SQL source/sink reference không còn hợp lệ |
| Change DECIMAL precision/scale | Tràn/sai số hoặc incompatible schema |
| DROP column | Sink/SQL UDF lỗi, cần migration |
| Alter primary key | Snapshot/upsert/state key semantics thay đổi |

Phải phối hợp **DB migration → connector validation → sink schema → Flink savepoint/restart**, có canary/backfill, không để CI của API tự đổi schema trong lúc streaming job đang chạy mà không đánh giá downstream.

## 8. Stateful streaming, checkpoints, savepoints và recovery

### 8.1. Stateful vs stateless operators

**Stateless operators** như SELECT projection hoặc filter có thể xử lý từng record độc lập. **Stateful operators** như keyed aggregate, join, deduplication, session window và CEP phải nhớ dữ liệu của các records trước.

~~~mermaid
flowchart LR
    SRC["Kafka source offsets"] --> MAP["Filter / Map: stateless"]
    MAP --> KEY["KeyBy shop_id"]
    KEY --> WIN["Window Aggregate: stateful"]
    WIN --> SINK["Hologres sink"]
    WIN -. "Local state snapshots" .-> CHECKPOINT["Checkpoint storage"]
    SRC -. "Offset state" .-> CHECKPOINT
~~~

State có thể gồm:

- Số đơn/doanh thu đang cộng dồn theo shop_id và window.
- Event IDs đã xử lý để deduplicate.
- Hai phía của stream join đang chờ match.
- Temporal dimension version/cache.
- Timers, watermarks và operator state theo từng parallel subtask.

**State lớn làm checkpoint, memory, disk/network và recovery nặng hơn.** Với endless aggregation, nếu không có retention/window/TTL đúng, state có thể tăng vô hạn, dù lượng input nhỏ.

### 8.2. Checkpoint là gì?

**Checkpoint** ghi một snapshot nhất quán của **operator state** và **source positions/offsets** để job khôi phục sau lỗi. Flink dùng cơ chế **barriers** đi trong dataflow; khi mọi subtask liên quan đã snapshot phù hợp, coordinator đánh dấu checkpoint thành công.

~~~mermaid
sequenceDiagram
    participant JM as Checkpoint Coordinator
    participant S as Kafka Source
    participant O as Stateful Aggregate
    participant K as Sink
    participant ST as Durable State Storage
    JM->>S: Trigger checkpoint #42
    S->>S: Record source offsets
    S->>O: Checkpoint barrier #42
    O->>O: Snapshot keyed state
    O->>K: Forward barrier
    O->>ST: Persist state snapshot
    S->>ST: Persist offset state
    K-->>JM: Ack / sink commit phase if supported
    ST-->>JM: State uploaded
    JM-->>JM: Complete checkpoint #42
~~~

**Flink checkpoint không phải một snapshot đồng bộ toàn bộ RDS/Kafka/Hologres.** Nó ghi tiến độ và state của job. Kết quả end-to-end phụ thuộc connector:

- Source phải resume/replay được đúng offsets/records.
- Stateful transformations phải restore đúng schema/serializer.
- Sink phải idempotent, transactional hoặc xử lý replay theo cơ chế tương thích.

### 8.3. Alibaba Cloud: system checkpoints và savepoints

Theo tài liệu **Manage state sets (12/08/2026)**, cả checkpoints và savepoints thuộc nhóm **state sets**, nhưng vòng đời khác:

| Thuộc tính | **System Checkpoint** | **Savepoint** |
| --- | --- | --- |
| Mục đích | Auto recovery định kỳ khi job lỗi | Dừng/chuyển version/scale có kiểm soát |
| Tạo | Flink system khi đã bật interval | User kích hoạt hoặc lịch savepoint |
| Delete | Hệ thống quản lý lifecycle | User quản lý/cleanup theo retention |
| State | Offset + operator state | Offset + operator state có khả năng chuyển job |
| Lúc dùng | Crash recovery | Planned upgrade, migrate, A/B testing |
| Rủi ro | Chưa có successful checkpoint → mất resume state | Savepoint không tương thích job mới |

Theo docs, service mặc định giữ **một system checkpoint** cho job recovery theo chính sách hệ thống, nhưng retention/cơ chế có thể cấu hình khác theo version. **Đừng tự xóa OSS object chứa state** hoặc giả định giữ vô hạn; savepoints thủ công có thể vẫn tính phí OSS cho đến khi dọn.

### 8.4. Checkpoint Interval, Timeout, Minimum Pause

| Tham số | Ý nghĩa | Mốc lab tham khảo |
| --- | --- | --- |
| **Checkpoint Interval** | Bao lâu Flink thử tạo checkpoint mới | 60 giây |
| **Checkpoint Timeout** | Tối đa cho một checkpoint hoàn tất | 10 phút theo default docs |
| **Min Pause Between Checkpoints** | Khoảng nghỉ tối thiểu sau checkpoint | 10–30 giây |
| **Max Concurrent Checkpoints** | Số checkpoint in-flight nếu cấu hình hỗ trợ | Thường bắt đầu 1 |
| **State TTL** | Giới hạn tuổi state SQL theo policy | Theo max event lateness/dedup/business retention |
| **Restart Strategy** | Khi operator/job lỗi thì thử lại thế nào | Fixed-delay có giới hạn, backoff |

**Quan trọng:** Tài liệu **Configure deployment** nêu **nếu không cấu hình checkpoint interval thì checkpointing có thể bị tắt**, trong khi workspace defaults có thể cấu hình giá trị chung theo version. Vì vậy phải **đọc effective deployment configuration**, không đoán interval mặc định của một workspace khác.

### 8.5. Trade-off của checkpoint

**Interval ngắn:**

- Giảm số records cần replay sau failure.
- Tăng overhead snapshot/OSS writes/IO/network.
- Với state lớn có thể tạo backpressure và khó hoàn tất đúng hạn.

**Interval dài:**

- Giảm overhead checkpoint.
- Tăng thời gian/source data cần replay khi lỗi.
- Có thể làm **sink commit/visibility latency** dài hơn ở connector phụ thuộc checkpoint.

Mục tiêu không phải đặt 1 giây cho mọi job. Cần đo checkpoint **duration, size, alignment, async upload**, Kafka lag và recovery duration thực tế.

### 8.6. Vì sao checkpoint timeout?

Theo Alibaba Cloud hướng dẫn cập nhật **02/11/2026**:

- **Sync / alignment phase**: barriers truyền qua operators; khi job bị **backpressure** hoặc input bị lệch, barriers đến chậm.
- **Async phase**: operator upload state về durable storage; state lớn hoặc OSS/network throughput thấp gây thời gian dài.

| Dấu hiệu | Nguyên nhân nghi ngờ | Bước tiếp |
| --- | --- | --- |
| Alignment Duration cao | Backpressure, skew, slow sink | Xem operator/subtask metrics |
| Async Duration cao | State quá lớn/OSS upload bottleneck | Kiểm tra checkpoint bytes, state layout |
| Checkpoint size tăng liên tục | TTL không phù hợp, join/window giữ state lâu | Inspect keys/retention, state cleanup |
| Source offset không cập nhật | Upstream stall/checkpoint fail | Check Kafka/SLS lag và checkpoint history |
| Job restart lặp | Restart policy, SQL/connector exception | JobManager/TaskManager logs và failed checkpoint |

**Không chỉ tăng Checkpoint Timeout** nếu alignment/async duration đang tăng vô hạn. Sửa bottleneck, giảm state/khai báo TTL đúng, tăng resources khi có bằng chứng rồi mới chỉnh timeout.

### 8.7. Savepoint trước khi chỉnh code hoặc parallelism

Quy trình thay đổi stateful streaming job:

1. Ghi current **deployment name/version, engine version, source offsets, state size**, business KPIs.
2. Xác minh checkpoint gần nhất thành công, sink không còn lỗi.
3. **Create savepoint** hoặc chọn stop-with-savepoint theo cách console hỗ trợ.
4. Lưu savepoint ID/location và thời điểm, đặt retention đủ cho rollback.
5. Review thay đổi **operator topology, UID, state type/serializer, primary keys**.
6. Deploy artifact mới và **start from specific state/savepoint** khi tương thích.
7. Giám sát watermark/lag, output correctness, duplicates, checkpoint success.
8. Nếu fail, rollback artifact/config và restore từ savepoint cũ sau khi kiểm tra state/sink consistency.

**Restore từ Latest State/Specific State** có cơ chế **state compatibility check** theo tài liệu. Nếu incompatibility được báo, **không bỏ qua cảnh báo rồi start production**; việc thay keyed state type, UID hoặc keyBy có thể làm state không thể restore.

### 8.8. Stateless start là thay đổi có hậu quả dữ liệu

**Start without state/Initial Mode** có thể bỏ toàn bộ window/join/dedup state và dùng startup offsets theo policy. Với Kafka, nếu chọn earliest, job có thể replay hàng triệu events; nếu chọn latest, có thể bỏ qua events đã tích lũy trong lúc job dừng.

Không dùng stateless restart làm cách chữa checkpoint errors ở production khi không có **backfill/reconciliation plan**. Chuyển stateful sang stateless cần một quyết định được phê duyệt vì thay đổi kết quả analytics.

### 8.9. State TTL ảnh hưởng độ đúng

Giả sử dùng state lưu event_id để dedup **30 ngày** nhưng set TTL **1 giờ**. Một event trùng đến sau 2 giờ có thể không bị phát hiện và bị đếm lại.

| State | TTL nên dựa vào |
| --- | --- |
| Deduplication event IDs | Max replay window + event retry TTL + margin |
| Event-time window | Window size + allowed lateness + downstream visibility |
| Session window | Session gap, late events, business lifecycle |
| Temporal join cache/state | Dimension consistency và valid time |
| Long-lived aggregate | Business reset/backfill policy; có thể không TTL ngắn được |

**TTL quá dài** làm state phình, còn **TTL quá ngắn** gây sai kết quả. Tài liệu Flink SQL 2026 còn cảnh báo một số mini-batch aggregates xử lý state expiration khác với non-mini-batch; cần test chính xác khi bật mini-batch và update sinks.

## 9. Độ tin cậy end-to-end, duplicate events và corrections

### 9.1. Bốn lớp “exactly-once” khác nhau

| Phạm vi | Ví dụ | Có bảo đảm không? |
| --- | --- | --- |
| **Producer → broker** | Spring Boot tạo outbox event rồi publish Kafka | Tùy transactional outbox, producer config, dedup |
| **Broker → Flink source** | Kafka offset trong checkpoint | Có cơ chế replay/recovery nhất quán nếu offsets còn |
| **Trong Flink state** | SUM/COUNT/keyed state | Checkpoint barrier-based consistency khi bật đúng |
| **Flink → external sink** | Hologres upsert, Kafka transactional sink, Paimon commit | Tùy connector/commit/replay semantics |

Nói “Flink hỗ trợ exactly-once” chỉ đúng ở những **điều kiện cụ thể**. Với sink chỉ **append INSERT** và job replay cùng input sau failure, có thể xuất trùng rows. Với sink **upsert theo business key**, replay có thể ghi đè, nhưng aggregate vẫn sai nếu source có **duplicate business events**.

### 9.2. Tình huống thiếu exactly-once

~~~text
Checkpoint #100 lưu Kafka offset=5000, sum=1.000.000
Flink xử lý offsets 5001..5010 và ghi sink
Job crash trước checkpoint #101
Restore từ #100, xử lý lại 5001..5010

Nếu sink append-only:
  Có thể có 2 bản ghi cho cùng event/window.
Nếu sink upsert theo PK (shop_id, window_start):
  Có thể tránh duplicate result row, nếu value tính nhất quán.
Nếu side effect ngoài DB không idempotent:
  Có thể gây double notification/payout.
~~~

Không gửi **payment payout** hoặc tác vụ không idempotent trực tiếp trong Flink UDF/sink mà không có transaction/outbox/idempotency. Streaming engine không tự biến mọi HTTP call ra ngoài thành exactly-once.

### 9.3. Idempotency và deduplication

Một event có các trường:

~~~text
event_id
order_id
event_type
event_time
producer_version
~~~

Với event có thể được publish lại, dedup theo **event_id**; với thay đổi trạng thái của một đơn, có thể cần identity khác như **order_id + state_version**. **ROW_NUMBER() OVER(PARTITION BY event_id ...)** là một cách thể hiện dedup trong SQL streaming nhưng cần state TTL/ordering rõ ràng và có thể sinh update/retract changelog; không mặc định dùng cho mọi connector/sink.

~~~sql
-- Ví dụ ý tưởng dedup với row number, không phải job hoàn chỉnh.
SELECT *
FROM (
  SELECT event_id, order_id, event_type, event_time,
         ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY event_time ASC
         ) AS rn
  FROM kafka_orders
)
WHERE rn = 1;
~~~

**Chú ý:** Khi hai events cùng event_id nhưng khác payload/event_time, phải có quy tắc conflict, không chỉ lấy đại bản nào đến trước. Dùng event time làm sort key mà dữ liệu null/trùng timestamp có thể không xác định được winner; có thể cần sequence/producer offset.

### 9.4. Late events và reconciliation

Nếu một ORDER_PAID đến sau watermark và kết quả 10:00 đã được ghi, hệ thống phải có policy:

- **Drop with metric/alert** nếu chỉ cần số gần đúng.
- **Late data side output** (DataStream) vào DLQ/topic để backfill.
- **Upsert correction** về Hologres hoặc Paimon khi business chấp nhận sửa số liệu.
- **Daily reconciliation** với RDS/ledger và correction report cho số tài chính.

Không âm thầm coi window output là kết quả tài chính cuối cùng khi dữ liệu late, duplicate, refund hoặc lỗi sink có thể xảy ra.

### 9.5. Retry, backoff và dead-letter

Một connector lỗi do rate limit có thể retry có backoff. Tuy nhiên:

- **Authentication denied** không tự sửa bằng retry.
- **Schema incompatible** cần migration, không nên retry vô hạn.
- **Malformed JSON** cần error output/quarantine record, không silently skip nếu KPI quan trọng.
- **Sink overloaded** cần backpressure/resources/partitioning, không chỉ tăng retries.
- **Poison record** lặp lại có thể giữ job FAILED, cần DLQ và thao tác vận hành được kiểm soát.

Các connector có options cụ thể cho parse errors/ignore fail/retry. Việc bật **json.ignore-parse-errors=true** có thể **bỏ qua dữ liệu**; nếu bật trong sản xuất phải có metric, audit và cơ chế thu thập rejected records.

## 10. Performance: parallelism, partitions, skew và backpressure

### 10.1. Throughput không chỉ phụ thuộc số CUs

Lưu lượng hiệu quả bị ràng buộc bởi nhiều lớp:

~~~mermaid
flowchart LR
    K["Kafka partitions / source rate"] --> S["Flink source parallelism"]
    S --> T["Transform/UDF state CPU"]
    T --> A["Aggregation / shuffle"]
    A --> H["Hologres sink throughput"]
    H --> D["Dashboard visibility"]
~~~

Nếu Kafka chỉ có **2 partitions** nhưng Flink source parallelism **16**, nhiều source subtasks không thể đọc partition có dữ liệu và thêm 14 subtask không làm tăng input throughput. Ngược lại, sink Hologres ghi chậm sẽ tạo **backpressure ngược** lên toàn bộ dataflow dù Kafka còn partitions.

### 10.2. Parallelism và keyBy distribution

**Parallelism** là số subtasks của một operator. Tăng parallelism có thể:

- Tăng CPU/bộ nhớ/throughput khi dữ liệu phân bố đều.
- Tăng network shuffle, số connections tới sink và checkpoint state partitions.
- Tạo gánh nặng rescale state khi đổi số subtasks.

**Key skew** xảy ra khi một shop_id hoặc user_id có tỉ lệ event lớn bất thường. Vì các records cùng key phải gặp nhau tại cùng operator keyed-state, một hot key có thể làm một subtask chậm dù các subtasks khác rảnh.

~~~text
Flink aggregate parallelism = 4
Subtask 0: 75% events (shop_id=42 hot)
Subtask 1:  9%
Subtask 2:  8%
Subtask 3:  8%

→ Tăng parallelism lên 8 không tự chia shop_id=42 ra.
~~~

Giải pháp có thể dùng **two-stage aggregation/salting** cho các phép toán kết hợp được như SUM/COUNT, sau đó merge theo shop. Với DISTINCT, ordered events, session state hoặc transaction semantics phức tạp phải đánh giá cẩn thận trước khi tách key.

### 10.3. Backpressure là triệu chứng, không phải nguyên nhân cuối

**Backpressure:** downstream tiêu thụ chậm hơn upstream sản xuất. Buffer/capacity đầy khiến upstream giảm tốc; nếu kéo dài sẽ làm Kafka lag tăng và watermark/checkpoint chậm.

| Quan sát | Nơi nghi ngờ | Hành động |
| --- | --- | --- |
| Source lag cao, CPU operators thấp | Kafka partitions/network/source config | Kiểm tra source, ACL, broker lag |
| Transform CPU 100%, UDF latency cao | Slow parsing/UDF/serialization | Profile, tối ưu UDF, tăng CU nếu phù hợp |
| Chỉ một subtask 100% | Hot key/skew | Repartition/two-stage agg |
| Sink busy/backpressured | Hologres/MaxCompute/OSS throttling | Check sink QPS/TPS/connection/flush |
| Checkpoint alignment duration cao | Backpressure upstream/downstream | Sửa bottleneck trước tuning checkpoint |
| Watermark đứng dù input có data | Idle partitions/out-of-order records | Check per-subtask watermark/idle |
| State size tăng liên tục | TTL/window/join behavior | Cleanup state và kiểm tra SQL |

### 10.4. CPU, memory và state backend

Flink TaskManager cần memory cho operators, network buffers, RocksDB/other state backend, JVM overhead và serialization. **Tăng heap** không luôn chữa state lớn; hiệu quả phụ thuộc state backend, checkpoint mode, managed memory và UDF heap/native allocations.

Chỉ chỉnh parameters như **parallelism, slots, taskmanager memory, checkpoint interval, state TTL** sau khi xem resource usage và connector throughput. Thay đổi keyBy/serializer/operator UID có thể ảnh hưởng restore state; sử dụng savepoint và compatibility check.

### 10.5. Scaling resource queues và tự động tuning

Realtime Compute hỗ trợ cấp CUs/resource queue, dynamic tuning và các cách scale thủ công/tự động theo version. Với workload ổn định:

1. Đo current input records/s, output/s, lag, p95 event-to-visible latency.
2. Xác định operator backpressured/hot subtask.
3. So CPU/memory, network, sink TPS và state/checkpoint size.
4. Tăng resource hoặc parallelism **đúng operator** nếu có khả năng song song.
5. Chạy với cùng dataset; so throughput/lag/cost trước–sau.
6. Nếu giảm scale, kiểm tra lag catch-up, restore compatibility và SLA.

**Không bật auto-tuning mặc định cho mọi production job** khi chưa xem quyền, chi phí, state migration và giới hạn của phiên bản VVR. Session clusters theo docs không hỗ trợ đầy đủ các chức năng production monitoring/auto tuning.

## 11. DataStream API và các pattern ngoài SQL

### 11.1. Khi nào cần Java DataStream?

Flink SQL tốt cho relational transformations, aggregations, temporal joins và CDC pipelines. **DataStream API** phù hợp khi cần:

- Custom **KeyedProcessFunction** với timers, state và business decision logic.
- Advanced **CEP** hoặc event correlation phức tạp.
- Stateful deduplication với nhiều quy tắc thời gian/order.
- Side outputs cho late events hoặc poison records.
- Integrations đặc thù không sẵn SQL connector.

DataStream có thể viết bằng Java/Scala phù hợp VVR, package thành **JAR artifact** và tạo JAR deployment ở console. Không nên chuyển tất cả SQL sang DataStream chỉ vì team Java quen code hơn; DataStream tăng trách nhiệm quản lý **state serializer, operator IDs, type information và dependencies**.

### 11.2. Ví dụ skeleton Java DataStream

~~~java
// Skeleton minh họa các khái niệm, không phải chương trình hoàn chỉnh.
// Bổ sung imports, dependency versions, source/sink connector, timestamps,
// checkpoint storage và serialization khi chạy trên VVR thực tế.
StreamExecutionEnvironment env =
    StreamExecutionEnvironment.getExecutionEnvironment();

env.enableCheckpointing(60_000L);

DataStream<OrderEvent> input = createKafkaOrderSource(env);

DataStream<OrderEvent> valid = input
    .filter(e -> e != null && e.getOrderId() != null)
    .name("validate-orders");

DataStream<OrderEvent> timed = valid
    .assignTimestampsAndWatermarks(
       WatermarkStrategy.<OrderEvent>forBoundedOutOfOrderness(
           Duration.ofSeconds(5))
         .withTimestampAssigner(
           (event, recordTimestamp) -> event.getEventEpochMillis()));

DataStream<ShopMetric> metrics = timed
    .keyBy(OrderEvent::getShopId)
    .process(new StatefulShopMetricFunction())
    .name("shop-metrics");

metrics.sinkTo(createIdempotentAnalyticSink())
       .name("analytics-sink");

env.execute("shop-streaming-metrics");
~~~

Đây là **pseudocode gần Java**, các helper **createKafkaOrderSource**, **StatefulShopMetricFunction**, **createIdempotentAnalyticSink** chưa được định nghĩa. Không copy chạy nguyên. Khi viết production:

1. Chọn Flink/VVR-supported Java version và connector JAR versions.
2. Gắn **operator UIDs ổn định** trước khi tạo production state nếu cần hỗ trợ savepoint migration.
3. Quản lý **KeyedState/ValueState/MapState** với serializer tương thích.
4. Dùng allowed lateness/side outputs theo yêu cầu, không chỉ gắn watermark.
5. Tránh gọi RDS/OSS HTTP sync chậm ngay trong operator hot path nếu có thể.
6. Sử dụng checkpointed/idempotent sink thật, không giả định một method có tên “idempotent” đã đáp ứng.

### 11.3. Dedupe với keyed state

Một dạng xử lý event ID:

~~~text
Incoming event e(event_id, order_id, event_time)
  1. keyed state lookup event_id
  2. Nếu chưa thấy: emit, đánh dấu seen
  3. Nếu đã thấy: metric duplicate_count++, bỏ qua
  4. Đặt timer/TTL phù hợp replay window
~~~

Lưu ý: **state read/write** của một key trong một operator theo Flink semantics không đồng nghĩa cả pipeline external sink đã exactly-once. Khi một event có cùng event_id nhưng payload đổi, cần policy xử lý conflict và audit.

### 11.4. UDF nên thuần và kiểm soát side effects

SQL UDF/Java map/filter lý tưởng nên **deterministic**:

- Cùng input + cùng reference data version cho cùng output.
- Không gửi email, trừ tiền, ghi external API không idempotent trong map.
- Không phụ thuộc clock hiện tại tùy tiện nếu cần replay đúng.
- Hạn chế global mutable state, thread-safety issues và hidden network calls.
- Log error code/request ID nhưng không in raw PII/token.

**Replay từ checkpoint** có thể chạy lại cùng record; side effect trong UDF có thể bị thực thi lại. Với yêu cầu gửi notification, tốt hơn phát event đến broker/sink có retry/idempotency, rồi để worker độc lập xử lý.

## 12. VPC, RAM, secrets và quản trị dữ liệu

### 12.1. Network setup phải đúng ngay từ workspace

Theo **Create workspace** trên Alibaba Cloud 2026:

- Chọn **Region** gần data sources/sinks để giảm latency và cross-region transfer.
- Chọn **VPC** theo yêu cầu connector; workspace có ràng buộc VPC **không thể thay đổi trực tiếp sau khi kích hoạt** trong quy trình nêu ở docs.
- Chọn **vSwitch**, có thể dùng hai vSwitch khác AZ khi yêu cầu cross-zone.
- Đảm bảo đủ **private IP capacity** và network routing cho Flink workers.
- Nếu sink/source ở **VPC khác**, cần network connectivity theo giải pháp/giới hạn sản phẩm; không giả định workspace tự xuyên VPC.

~~~mermaid
flowchart TB
    subgraph VPC["VPC analytics"]
      FLINK["Flink Workspace vSwitch AZ A/B"]
      SLS["SLS endpoint"]
      KAFKA["Kafka VPC endpoint"]
      HOLO["Hologres VPC endpoint"]
    end
    FLINK --> KAFKA
    FLINK --> SLS
    FLINK --> HOLO
    RDS["RDS MySQL private endpoint"] -->|"VPC network reachability"| FLINK
    FLINK --> OSS["OSS private endpoint / state storage"]
~~~

Với **MySQL Catalog** trong tài liệu Flink, tính năng này có yêu cầu Flink workspace và MySQL instance **cùng VPC**. Đừng suy rằng chỉ bật CEN là một catalog hoặc CDC connector sẽ chạy khi tài liệu feature yêu cầu same VPC; xác minh đúng connector/mode, route và endpoint.

### 12.2. Bộ kiểm tra network trước khi deploy

| Thành phần | Cần xác minh |
| --- | --- |
| **Flink workspace** | Region, VPC, vSwitch, AZ, IP capacity, target namespace |
| **Kafka** | Broker private endpoints, TLS/SASL, ACL/topic permissions |
| **RDS MySQL** | Private endpoint, port, IP whitelist/security group, binlog/CDC grants |
| **Hologres** | VPC endpoint, DB user, table grants, PK schema và TPS |
| **SLS** | Project/Logstore region, account/RAM policies, read cursor |
| **OSS** | Bound workspace bucket, artifact/state paths, RAM access |
| **Cross-account access** | Role trust/authorization/namespace permissions |
| **DNS/time** | Resolver, TLS hostname, timezone/event timestamps |

**Không mở RDS/Kafka/Hologres public endpoint để chữa nhanh timeout**. Lỗi networking thường phải sửa VPC, route, whitelist, domain/TLS hoặc credential, không loại bỏ lớp bảo mật.

### 12.3. Quyền RAM và quyền dữ liệu là hai lớp

**RAM/namespace permission** quyết định ai được tạo workspace, quản lý artifacts, deploy/start/stop jobs và xem logs. **Database credentials/OSS/SLS/Kafka ACLs** quyết định job được đọc/ghi dữ liệu nào.

| Actor | Quyền nên có | Tránh |
| --- | --- | --- |
| Developer Flink dev | Edit SQL draft, debug, deploy dev | Stop prod job hoặc read prod secrets |
| Production operator | Start/stop/recover prod theo approval | RDS root/OSS full admin không cần |
| Flink job runtime | Read topic/source, write sink/OSS state đúng scope | Admin toàn account |
| DBA | Quản lý RDS CDC user, Hologres table/privileges | Chia sẻ master password cho Flink job |
| Security/Compliance | Audit, metadata/log access có kiểm soát | Expose PII trong logs |

Với workspace có nhiều namespaces/teams, thiết lập quyền theo namespace, namespace-resource queue allocation và audit actions. **Namespace là ranh giới quản trị, không tự động thay mọi cơ chế network/data isolation**.

### 12.4. Secrets và biến cấu hình

Trong Flink SQL/YAML:

- Dùng cơ chế **managed variables/secret variables** do console hỗ trợ, ví dụ variable substitution theo docs.
- Không commit AccessKey, Kafka SASL password, RDS/Hologres password vào SQL/JAR resources.
- Đặt aliases/env-specific parameters, không copy production password sang dev.
- Chỉ log connection ID/endpoint đã được làm sạch, không in full URL chứa credentials.
- Xoay mật khẩu/AK hoặc STS roles theo lịch, test running job recovery sau rotation.
- Audit quyền xem/edit job config vì connector options có thể chứa sensitive metadata.

**Một secret variable được sử dụng trong SQL không tự bảo đảm job có database permissions**. Cần cấu hình đúng grants/roles tại source/sink.

### 12.5. Data governance, PII và retention

Trước khi stream logs hoặc orders vào analytics:

1. Chỉ lấy các trường cần báo cáo, **minimize PII** (email, phone, address).
2. Gắn schema/version, currency/unit/UTC convention.
3. Quy định dữ liệu nào được lưu Raw/Silver/Gold và retention.
4. Dùng masking/tokenization cho user IDs nếu dashboard không cần danh tính thật.
5. Phân quyền Hologres/MaxCompute/Paimon tables theo team.
6. Thiết kế **right-to-delete/correction** xuyên source→sink; late updates phải phản ánh ở serving tables.
7. Không lưu raw payload có AccessKey, session cookie, Bearer token vào Print logs.

**Print connector chỉ dùng debug** vì nó ghi rows vào TaskManager logs, nơi có thể được nhiều operators xem. Với dữ liệu thật, phải làm sạch fields hoặc dùng synthetic data.

### 12.6. Multi-zone HA và Region DR

Workspace có thể chọn **cross-zone deployment** khi dịch vụ và Region hỗ trợ; nhưng điều đó **không tự tạo DR ở Region khác**. Pipeline DR phải xem xét:

- Nơi đặt Kafka topics, binlog retention, OSS state/checkpoints.
- Khả năng tạo workspace trong Region khác và phiên bản connector tương thích.
- Restore từ savepoint/checkpoint có truy cập được state files và endpoints sau DR không.
- Hologres/MaxCompute target data replication/availability.
- Exactly-once/idempotency khi chuyển sang consumer group hoặc sink khác.
- DNS/service routing và chi phí network cross-region.

Không gọi job Running ở Region B là hệ thống DR hoàn chỉnh khi input offsets, state và sink vẫn chỉ tồn tại ở Region A.

## 13. Quan sát, cảnh báo và runbook production

### 13.1. Một job Running chưa chắc đang xử lý data đúng

Job có thể **Running** nhưng:

- Kafka lag tăng vì sink chậm.
- Watermark đứng vì source partition idle.
- Checkpoints liên tục fail nhưng operator chưa chết.
- Hologres đang rate limit và không ghi data đúng SLO.
- Schema version mới làm parser bỏ qua một loại event.
- Aggregation đếm trùng order hoặc thiếu refund logic.

Vì vậy monitoring phải có **technical metrics + business metrics** và cảnh báo riêng cho **freshness**.

### 13.2. Dashboard tối thiểu

| Nhóm | Metric | Mục đích |
| --- | --- | --- |
| Job availability | Running/Restarting/Failed; restarts | Phát hiện job chết hoặc crash loop |
| Source freshness | Kafka/SLS backlog, lag by partition | Đánh giá khả năng bắt kịp dữ liệu |
| Dataflow throughput | numRecordsIn/Out, bytes in/out | Xác định operator nghẽn |
| Operator health | busy/idle/backpressure time, CPU | Phân biệt CPU bound, idle và blocked |
| Watermarks | Low Watermark, per-subtask watermark | Window có thể chốt đúng hạn không? |
| State | State size, keyed state count, RocksDB/native pressure | TTL/joins/dedup có phình không? |
| Checkpoints | lastCheckpointDuration, lastCheckpointSize, failed checkpoints | Recovery còn đáng tin không? |
| Sink | Hologres write TPS/errors, Paimon commit time | Kết quả có được persist không? |
| Data quality | Invalid records, duplicate event IDs, null/unknown types | Không silently bỏ event quan trọng |
| Business | Revenue per minute, order count vs RDS watermark | Phát hiện sai logic dù job khỏe |
| Cost | CU allocated/consumed, source/sink/OSS costs | Ngăn scale không kiểm soát |

Theo Alibaba Cloud **Monitoring and Alerting Best Practices 2026**, cần cảnh báo **job restart**, **checkpoint failures**, input/output anomalies và backlog. Ngưỡng nên dựa trên baseline/traffic pattern, không có một con số áp dụng cho mọi cửa hàng.

### 13.3. Cảnh báo có hành động cụ thể

| Điều kiện ví dụ | Severity | Người nhận | Phản ứng |
| --- | --- | --- | --- |
| Job FAILED hoặc restart liên tục | P0/P1 | Data on-call | Đọc JM/TM exceptions, rollback/restore |
| Không có successful checkpoint trong nhiều chu kỳ | P0/P1 | Flink operator | Kiểm tra backpressure, storage/state |
| Kafka lag tăng liên tục 15 phút | P1/P2 | Data + Kafka team | Kiểm tra broker, source, downstream |
| Watermark không tiến 10 phút khi có input | P1/P2 | Data pipeline owner | Kiểm tra partition idle, event timestamps |
| Hologres write errors/429 vượt ngưỡng | P1 | DBA + data owner | Throttle, batch/flush, capacity |
| Schema validation errors tăng | P1/P2 | Producer + data owner | Quarantine, sửa mapping, không bỏ thầm |
| Business sales metric lệch ledger | P0 nếu tài chính | Data quality + finance | Dừng publish con số sai, reconcile |
| Checkpoint OSS storage gần ngưỡng | P2 | Platform | Retention/cleanup theo ownership |

**Không dùng trạng thái no records như incident bắt buộc** nếu cửa hàng đóng/nguồn hợp pháp không phát event. Dùng **expectation theo giờ và calendar**, phân biệt idle thật với ingestion outage.

### 13.4. Operator metrics và Flink Web UI

Theo tài liệu Flink UI, ở **O&M → Deployments → Job Details → Logs / Checkpoints / Metrics** có thể xem:

- **Job graph** và operator relationships.
- Operator/subtask **Busy/Idle/Backpressured**.
- **Source lag/bytes/records** theo connector.
- **Watermarks** ở subtask khác nhau.
- **Checkpoint History**, size, sync/async/alignment durations.
- **JobManager/TaskManager logs**, exceptions và restart count.

Nhiều metrics có tên/đường dẫn khác theo VVR/version/connector. Không xem raw machine CPU thấp là bằng chứng pipeline không bị backpressure; một sink chờ network/DB có thể khiến CPU thấp nhưng latency cao.

### 13.5. Ba đường thời gian cần đo

~~~text
Business event time = 10:00:00
Kafka append time   = 10:00:01
Flink processing    = 10:00:04
Hologres visible    = 10:00:06
Dashboard refresh   = 10:00:10

Ingestion latency      = 1 s
Processing+sink latency= 5 s
Event-to-visible       = 6 s
User-view freshness    = 10 s
~~~

Các giá trị **giả định**. Cần thống nhất UTC/clock sync và định nghĩa mốc đo. Flink processing latency thấp **không bảo đảm dashboard đúng hạn** nếu Hologres/query cache/dashboard refresh chậm.

### 13.6. Checkpoint failure runbook

1. Đọc job trạng thái, số failed checkpoints và thời điểm checkpoint cuối thành công.
2. Vào **Checkpoint History**, xem End-to-End/Sync/Async/Alignment Duration.
3. Nếu **Alignment cao**, điều tra operator backpressure/skew/sink.
4. Nếu **Async cao**, xem state bytes, OSS upload latency, network/bandwidth.
5. Nếu state tăng mãi, đánh giá TTL/window/join và data skew.
6. Nếu object storage permission denied, sửa RAM/OSS grants thay vì tăng CPU.
7. Sau mitigation, chạy qua nhiều successful checkpoints; đo lag catch-up và sink correctness.
8. Ghi rollback/rescale details và điều kiện phục hồi từ last good state.

Không xóa checkpoint/savepoint mà job đang dùng chỉ để “giải phóng disk” khi chưa có backup/recovery plan.

### 13.7. Schema break runbook

Ví dụ producer đổi **amount** từ DECIMAL string sang object:

~~~json
{
  "event_id": "evt-002",
  "amount": {"value": 250000, "currency": "VND"}
}
~~~

Nếu Flink source khai báo **amount DECIMAL(18,2)**, parse có thể lỗi hoặc được đánh dấu null tùy connector/options. Quy trình:

1. Phát hiện số parse failures, timestamp và topic partition.
2. Giữ một vài sample payload **đã che PII**.
3. Xác nhận change có được versioned và producer contract approval không.
4. Điều chỉnh SQL schema/UDF hoặc áp schema registry compatibility.
5. Tạo state/savepoint nếu cần, deploy canary ở dev, kiểm tra backfill.
6. Reprocess failed data nếu retention còn, không tự bỏ qua.
7. Update schema ownership/SLO và postmortem.

### 13.8. Analytics correctness runbook

Trong một giờ sale, dashboard báo **1.000 orders paid**, nhưng RDS có **980**:

- Có duplicate events/replay không?
- Có CANCELLED/REFUNDED bị đếm không?
- Event time vs processing time có lệch window không?
- Có records vượt watermark/late ignored không?
- Có source Kafka topic khác cũng được nhập vào không?
- Sink có upsert key đúng hay append duplicate window rows?
- Có filter currency/shop/timezone không?

Không “sửa số” bằng cách xóa all Hologres table và replay ngay. Phải xác định **range, source of truth, idempotent reprocessing plan, ảnh hưởng BI và cost**.

## 14. Compute Units, billing và capacity planning

### 14.1. Compute Unit (CU) có nghĩa gì?

Theo **Flink Billable Items (19/08/2026)**, **1 CU** tương đương tài nguyên quy ước:

**1 CPU core + 4 GiB memory + 20 GB local storage**.

Local storage chủ yếu phục vụ logs/checkpoint-related local tasks; **durable state/checkpoints/savepoints** sử dụng cơ chế storage theo dịch vụ, không có nghĩa 20 GB local disk là nơi giữ duy nhất mọi state.

Tài liệu nhà cung cấp có benchmark tham khảo:

| Loại workload | Throughput tham khảo trên 1 CU |
| --- | --- |
| Filter/cleaning streaming đơn giản | Khoảng **40.000–55.000 records/s** |
| Aggregation/UDF phức tạp | Khoảng **5.000–10.000 records/s** |

**Đây là benchmark nội bộ giả định điều kiện riêng**, không bao gồm performance của Kafka/RDS/Hologres hay những event payload lớn. Không lấy 55.000 rồi chia event rate để cam kết job production chạy đúng số CU.

### 14.2. Hai nhóm chi phí của workspace

| Billable item | Thành phần | Lưu ý |
| --- | --- | --- |
| **Management resources** | Development console, workspace components | Tài liệu nêu **khoảng 2 CU/workspace** |
| **Computing resources** | CUs thực thi Flink deployments | Job count, parallelism, resources, billing method |
| **OSS state/artifacts** | Checkpoints, savepoints, JAR/Python, data lake | Storage/requests/retention riêng |
| **Kafka/SLS/Hologres/MaxCompute/RDS** | Source và sink services | Dịch vụ riêng có compute/storage/network pricing |
| **Cross-zone/cross-region network** | HA/DR/network routes | Kiểm tra data transfer và architecture pricing |
| **Logs/monitoring** | SLS/ARMS/alerts khi có | Retention/query/ingest fees |

**Quan trọng:** Pay-as-you-go workspace có thể **vẫn bị tính phí management resources ngay cả khi không có deployment nào đang chạy**. Theo Alibaba Cloud billing FAQ năm 2026, để ngừng **toàn bộ workspace charges**, thường phải **release workspace** theo quy trình, chứ không chỉ Stop SQL job. Release có thể xóa deployment metadata và là hành động phá hủy, phải kiểm tra ownership.

### 14.3. Subscription, Pay-as-you-go và Hybrid

| Model | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| **Subscription** | Job production chạy liên tục, capacity tương đối ổn định | Prepay CUs, có thể trả tiền cho CUs không dùng |
| **Pay-as-you-go** | Lab, test, nhu cầu biến động | Cần quản lý idle management fees, capacity availability |
| **Hybrid billing** | Có baseline ổn định + burst periods | Phải quản lý baseline/elastic ceiling và phiên bản hỗ trợ |

Theo docs, **pay-as-you-go** có khả năng cần tài nguyên vật lý mới khi start/restart; nếu Region/AZ thiếu capacity, job có thể không start kịp. Với hệ thống nhạy cảm SLO, chọn billing và reserve resources phải tính cả khả năng sẵn tài nguyên, không chỉ đơn giá.

### 14.4. Công thức tính CU sơ bộ

Với resource cần **CPU cores** và **memory GiB** trong quy tắc phân bổ tương ứng, có thể ước lượng:

\[
\text{CU} \approx \max\left(
\lceil \text{CPU cores} \rceil,\;
\left\lceil \frac{\text{memory GiB}}{4} \right\rceil
\right).
\]

Ví dụ job/queue cần **8 CPU cores và 24 GiB RAM**:

\[
\text{CU} \approx \max(8,\lceil24/4\rceil)=8.
\]

**Chú ý:** Đây là mô hình resource conversion dùng trong documentation, **không thay quy tắc booking/CU allocation cụ thể của workspace**, resource queues, session clusters hoặc billing plan. Vẫn có chi phí management và service khác.

### 14.5. Mô hình tổng chi phí

\[
\begin{aligned}
C_{\text{total}} &= C_{\text{management}}
 + C_{\text{Flink compute}}\\
&\quad + C_{\text{OSS state}} + C_{\text{Kafka/SLS}}\\
&\quad + C_{\text{Hologres/MaxCompute/RDS}} + C_{\text{network}}.
\end{aligned}
\]

Không gán đơn giá USD/CU cố định cho mọi Region vì giá thay đổi theo Region, cross-zone, architecture, subscription discount và thời điểm mua. Đánh giá **cost per million valid events** hoặc **cost per business metric** cùng với latency/SLO, không chỉ chi phí CU.

### 14.6. Ước tính CU theo throughput: cách không dùng sai benchmark

Giả sử stream có **100.000 events/s**, tính aggregation phức tạp:

~~~text
Benchmark manufacturer reference: 5k–10k records/s/CU (internal processing only)
Naive estimate: 100000 / 10000 = 10 CU
Conservative estimate: 100000 / 5000 = 20 CU
~~~

**Đây không phải sizing production cuối cùng.** Cần thêm:

- Serialization/JSON parsing overhead, event size.
- Kafka partitions, watermark skew, state size.
- Kafka/source read quota và Hologres sink TPS limits.
- Checkpoint/saving overhead, late data, dedup TTL.
- Burst headroom, multi-zone design, restart/recovery capacity.
- Actual CPU/memory/latency và cost sau load test.

Trong môi trường thật, **operator profile và bottleneck** quyết định nên tăng CU hay sửa SQL/partitioning/sink. Một job sink-bound có thể không hưởng lợi đáng kể từ thêm CUs.

### 14.7. Cost guardrails

1. Gắn tags **owner, project, environment, costcenter** cho workspace/jobs.
2. Dùng resource queues tách dev/prod, đặt quotas phù hợp.
3. Thiết lập Budget/Cost Management alerts cho Flink/OSS/Kafka/Hologres.
4. Dọn artifacts/savepoints đã được xác định không còn dùng.
5. Giới hạn print/debug logs, không lưu raw PII.
6. Stop job lab sau test và xác minh **workspace management charges còn hay không**.
7. Chỉ release workspace lab nếu ownership rõ và không có job người khác.
8. So dùng subscription vs pay-as-you-go/hybrid dựa trên traffic theo giờ/tháng và kế hoạch recovery.

## 15. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân nghi ngờ | Bước xác minh |
| --- | --- | --- |
| SQL draft Deploy thành công nhưng không có data | Job chưa Start, Print logs không xem đúng TM | Deployment status, TaskManager logs |
| Job stuck Pending | Resource queue/CU quota thiếu | Resource queues, billing/capacity |
| Kafka connector timeout | VPC, broker endpoints, ACL, SASL/TLS | Network reachability, Kafka auth logs |
| No data with group-offsets | Consumer group offset đang ở cuối/không có data | Kafka consumer group, startup policy |
| Sau restart replay từ đầu | Start stateless, group/offset changed | State recovery mode, Kafka connector config |
| Kafka offset expired | Retention quá ngắn so outage | Broker retention, reset policy, backfill |
| CDC không đọc được RDS | VPC, whitelist, grants, binlog off | MySQL CDC permissions/instance logs |
| CDC snapshot kéo dài | RDS query/PK/snapshot chunking và CU | CDC progress, RDS performance |
| Job crash khi RDS schema đổi | DDL/field/serializer incompatible | Source/sink schemas, migration plan |
| Watermark không tiến | Idle source partition/old timestamp | Per-subtask watermarks, source idle |
| Window không xuất kết quả | Window chưa đóng, watermark chậm | Watermark vs window end |
| Event quá muộn không được tính | Watermark đã chốt window | Late data policy, correction/backfill |
| Hologres trả write errors | PK/schema grants, QPS/TPS/connection | Sink logs, Hologres monitoring |
| Hologres có nhiều rows cùng window | Append vs upsert, PK sai | Physical PK, Flink NOT ENFORCED, sink mode |
| Revenue cao hơn RDS ledger | Duplicate events, replay, wrong status | Event ID dedup, filter, replay plan |
| Checkpoint timeout | Backpressure, large state/OSS upload | Alignment/Async durations, state size |
| Savepoint không restore | Operator UID/serializer/graph mismatch | State compatibility check |
| Increasing memory/CPU over time | State TTL không đúng hoặc join unbounded | Keyed state counts, TTL |
| Một subtask 100% và các subtask rảnh | Hot key/partition skew | Key distribution, subtask metrics |
| CU tăng mà lag không giảm | Sink/broker bottleneck | Sink TPS/latency, Kafka partition count |
| Job Running nhưng output stale | Watermark, sink buffering, dashboard refresh | End-to-end freshness timeline |
| Job không chạy sau deploy VVR mới | Connector API/options incompatible | Release notes, connector matrix |
| Debug log chứa PII/secret | Print/raw logging sai | Redaction, permissions, log retention |
| Workspace dừng jobs nhưng vẫn có phí | Management 2 CU và resources | Billing, active workspace, owner |

### 15.1. Trình tự điều tra theo hop

~~~mermaid
flowchart TD
    ERR["Dashboard stale / wrong KPI"] --> SRC{"Source đang có event?"}
    SRC -- "Không" --> BROKER["Kafka/SLS/RDS CDC/network"]
    SRC -- "Có" --> LAG{"Source lag/backpressure tăng?"}
    LAG -- "Có" --> PERF["Partitions, parallelism, skew, sink bottleneck"]
    LAG -- "Không" --> W{"Watermark/window chốt đúng?"}
    W -- "Không" --> TIME["Event time, idle partitions, late events"]
    W -- "Có" --> ST{"State/checkpoint/sink OK?"}
    ST -- "Không" --> REC["Checkpoint history, state, Hologres sink"]
    ST -- "Có" --> BIZ["Schema, dedup, refund rules, ledger reconciliation"]
~~~

### 15.2. Chuẩn đoán source vs sink

**Nếu Kafka lag tăng và Flink source records/s giảm:** Kiểm tra consumer lag, broker quotas, auth, partitions, backpressure. Source có thể không phải bottleneck nếu downstream làm nó chậm.

**Nếu Kafka lag ổn nhưng Hologres data không đổi:** Kiểm tra window watermark, sink flush/commit, errors và dashboard refresh. Một job có thể xử lý input nhưng không tạo final window output do watermark đứng.

**Nếu Flink có output nhưng BI thiếu rows:** Đọc physical schema/partition/PK và dashboard query filter/timezone. Không kết luận từ Flink sink success metric rằng mọi bảng BI đã chính xác.

### 15.3. Kỹ thuật tối ưu sai cần tránh

- Tăng parallelism vô hạn khi chỉ có 2 Kafka partitions.
- Chọn watermark delay 1 giờ để khỏi mất event nhưng dashboard phải realtime.
- Tắt checkpoint để tăng throughput mà không chấp nhận data loss/replay.
- Giảm TTL state rất thấp khiến dedup mất tác dụng.
- Chọn Initial start sau khi error để job Running lại, nhưng không đối soát replay/gaps.
- Dùng Print connector/JSON raw logs chứa dữ liệu khách hàng ở production.
- Tăng CU khi Hologres sink bị giới hạn TPS/RDS thiếu index.
- Mở public MySQL/Kafka endpoint hoặc cấp RAM FullAccess để chữa lỗi connector.
- Không có savepoint trước khi đổi operator UID/engine version.

## 16. Bài thực hành tổng hợp: pipeline doanh thu theo phút

### 16.1. Yêu cầu nghiệp vụ

Team thương mại điện tử muốn một dashboard gần realtime:

- **ORDER_PAID** mỗi phút theo **shop_id**.
- **Gross revenue VND** từ các events đã thanh toán.
- Cập nhật sau khi event phát sinh trong khoảng **10–30 giây** ở baseline, trừ khi window cần chốt theo watermark.
- Không đếm trùng **event_id**, tách **ORDER_REFUNDED** khỏi gross revenue.
- Có đường **reconciliation** với RDS MySQL ledger/order table.
- Có alarm khi Kafka lag, Flink failures hoặc Hologres write errors.
- Các tài nguyên được giới hạn trong tài khoản/namespace lab; có owner và budget.

**SLO, traffic và schema chỉ để học**, không phải cam kết hiệu năng Alibaba Cloud. Có thể nộp thiết kế và giả lập kết quả nếu không có account được phép. Chỉ thao tác trên môi trường lab, không dùng database/order production.

### 16.2. Ba cấp độ lab

| Cấp độ | Nguồn | Sink | Mục tiêu |
| --- | --- | --- | --- |
| **A – Không external source/sink** | Datagen | Print | Hiểu Flink SQL, window, deployment |
| **B – Event streaming** | Kafka topic lab | Hologres lab hoặc Print | Event time, watermark, lag, upsert, checkpoint |
| **C – CDC analytics** | RDS MySQL lab | Paimon/Hologres lab | Snapshot+binlog, schema evolution, state recovery |

Thực hành cấp A trước vì chỉ cần workspace. Cấp B/C có thêm Kafka, RDS, Hologres, OSS, RAM và network costs; **không tự tạo tài nguyên có phí nếu không được giao**.

### 16.3. Nhiệm vụ A – Thiết kế kiến trúc và phân quyền

Vẽ sơ đồ:

~~~mermaid
flowchart TB
    BROWSER["Orders / Checkout API"] --> OUT["RDS outbox producer"]
    OUT --> KAFKA["Kafka topic: shop-order-events"]
    RDS["RDS MySQL orders"] --> CDC["CDC alternative / reconciliation"]
    KAFKA --> FLINK["Flink Workspace / prod queue"]
    FLINK --> HOLO["Hologres sales_by_minute"]
    FLINK --> LAKE["Paimon / OSS raw/corrections"]
    HOLO --> BI["Dashboard"]
    CDC --> LAKE
    FLINK --> STATE["Checkpoint/Savepoint OSS"]
    FLINK --> MON["CloudMonitor / alerts"]
~~~

Lập bảng với các trường:

| Quyết định | Lựa chọn lab tham khảo | Lý do |
| --- | --- | --- |
| Region | Cùng Region Kafka, RDS, Hologres | Giảm latency/egress |
| VPC/vSwitch | Same VPC, private endpoints | Reachability/bảo mật |
| Workspace | Pay-as-you-go nếu chỉ lab | Dễ tạo, nhưng management có phí |
| Namespace | shop-analytics-dev | Tách quyền/quota |
| Engine | VVR Recommended/Stable | Connector/SQL compatibility |
| SQL source | Kafka hoặc Datagen ở cấp A | Reproduce/replay |
| Event schema | event_id, order_id, shop_id, status, amount, event_time | Dedup/consistency |
| Watermark | Event time − 5s lab | Cho phép trễ nhỏ |
| Window | TUMBLE 1 phút | Metric theo phút |
| Sink | Hologres upsert theo shop_id/window_start | Dashboard near real time |
| State | Checkpoint 60s, savepoint trước upgrade | Recover và rollback |
| Budget | CU cap + alerts | Kiểm soát phí |

**Không coi tên Kafka consumer group là security feature**; job phải có Kafka ACL, network reachability và credential.

### 16.4. Nhiệm vụ B – Tạo workspace và kiểm tra chi phí

1. Mở **Realtime Compute for Apache Flink console**.
2. Chọn Region; ghi rõ Region/AZ, VPC và vSwitch.
3. Chọn billing model theo ngân sách, đọc phí management/compute.
4. Tạo namespace/resource queue lab với CUs nhỏ nhưng đủ chạy window job.
5. Gắn tags owner/project/environment và Budget alert.
6. Kiểm tra RAM namespace permissions và OSS artifacts/state paths.
7. Ghi **workspace ID**, queue, VVR engine version, CU allocation.

**Dừng lại trước khi tạo** nếu workspace VPC sai hoặc không có cách truy cập Kafka/RDS lab; docs có ràng buộc VPC tại thời điểm kích hoạt workspace.

### 16.5. Nhiệm vụ C – Chạy SQL Datagen → Print

Sao chép SQL ở **mục 5**, dùng đúng VVR version tương thích:

1. **Create SQL draft** với tên mới.
2. Validate syntax/DDL/compute columns.
3. **Deploy** vào resource queue lab, **Start Initial Mode**.
4. Tìm Print rows trong TaskManager logs.
5. Đối chiếu số rows trong 1 phút và tổng amount với dataset giả lập.
6. Quan sát Source/Sink records in/out và watermarks (nếu processing time window, watermark behavior khác event time).
7. Dừng job khi đủ dữ liệu và ghi resource usage.

Đầu ra cần nêu rõ: **Flink SQL draft ≠ running deployment**, Print sink logs ≠ Hologres persisted data.

### 16.6. Nhiệm vụ D – Cấu hình Kafka events lab

Nếu có Kafka lab, tạo topic **shop-order-events-lab** với số partitions được cấp phép (ví dụ 3). Producer phát một bộ dữ liệu có kiểm soát:

| event_id | order_id | shop_id | event_type | amount | event_time_text |
| --- | --- | --- | --- | --- | --- |
| e001 | 101 | 42 | ORDER_PAID | 250000 | 10:00:10 |
| e002 | 102 | 42 | ORDER_PAID | 180000 | 10:00:30 |
| e003 | 103 | 43 | ORDER_PAID | 400000 | 10:00:45 |
| e004 | 104 | 42 | ORDER_REFUNDED | 50000 | 10:00:50 |
| e002 | 102 | 42 | ORDER_PAID | 180000 | 10:00:30 |

**e002 bị phát lặp** để kiểm thử dedup; **e004 là refund**, không được tính vào gross revenue. Bảng thời gian rút gọn chỉ minh họa, payload thật dùng date+time/UTC theo schema contract.

Kết quả **gross paid** kỳ vọng nếu dedup đúng:

~~~text
shop_id 42, minute 10:00 → 2 unique paid events
gross amount = 250000 + 180000 = 430000 VND

shop_id 43, minute 10:00 → 1 unique paid event
gross amount = 400000 VND

Refund 50000 VND là chỉ tiêu riêng; không cộng vào gross.
~~~

**Nếu chạy SQL aggregation đơn giản ở mục 6 mà chưa thêm dedup, số e002 lặp có thể bị tính hai lần**; bài lab phải phát hiện sai lệch đó và thiết kế bước dedup thích hợp.

### 16.7. Nhiệm vụ E – Thử event time và late arrivals

1. Chạy Kafka source SQL với **WATERMARK - 5 SECOND**.
2. Gửi các events theo thứ tự business time ban đầu.
3. Gửi thêm event có timestamp 10:00:20 **sau khi hệ thống đã xử lý event 10:01:30**.
4. Quan sát event có được tính hay bị coi late, dựa trên **watermark actual**.
5. Thay watermark strategy ở môi trường lab, đo time-to-finalization và sự thay đổi kết quả.
6. Thiết kế **correction/backfill** khi event quá muộn.
7. Viết rõ trade-off **freshness vs completeness**.

**Không cho rằng event được coi late chỉ do wall-clock delay.** Điều kiện chính là watermark đã tiến qua ranh giới event-time window, cùng semantics connector/SQL.

### 16.8. Nhiệm vụ F – Ghi Hologres bằng primary key

Nếu được phép tạo Hologres table lab:

1. Tạo physical table **shop_sales_1m_lab** với primary key tương ứng.
2. Tạo Flink Hologres sink table khớp schema/PK.
3. Dùng một source có duplicate events cố ý để thấy vấn đề.
4. Thêm dedup theo event_id/unique business event identity.
5. Chạy lại, so Hologres rows và business totals.
6. So sánh **append rows vs upsert** và các conflict semantics.
7. Xác minh truy vấn dashboard chỉ đọc finalized/corrected metric phù hợp.

Ví dụ SQL đọc kết quả trong Hologres:

~~~sql
-- Tham khảo, phải thay schema/table theo physical Hologres lab.
SELECT shop_id, window_start, window_end,
       order_count, total_amount
FROM shop_sales_1m_lab
WHERE window_start >= TIMESTAMP '2026-11-29 10:00:00'
  AND window_start < TIMESTAMP '2026-11-29 11:00:00'
ORDER BY shop_id, window_start;
~~~

Đừng chạy full scan tài khoản Hologres production chỉ để kiểm tra một window. Giới hạn range/partition và có owner được cấp quyền.

### 16.9. Nhiệm vụ G – Checkpoint, state và restart

1. Bật **Checkpoint Interval = 60s** hoặc giá trị lab tương tự.
2. Chờ **ít nhất một successful checkpoint**, lưu ID/offset/state size.
3. Khi được phép, dừng/restart job từ **Latest State**, không đổi SQL logic.
4. Ghi source offsets trước/sau, số events replay và sink rows.
5. Thử **manual savepoint**, lưu metadata và kế hoạch cleanup.
6. Thay một cấu hình **không phá state** rồi start từ savepoint khi tương thích.
7. So sánh với **Initial/Stateless start** trên bảng test riêng: dữ liệu có thể replay hoặc mất.
8. Ghi cách phát hiện duplicate rows hoặc missing windows.

**Không bắt buộc cố tình kill TaskManager** trên managed service. Stop/restart từ state theo console đủ để luyện basic recovery; failure injection thật chỉ trên lab được phê duyệt và không ảnh hưởng shared workspace.

### 16.10. Nhiệm vụ H – CDC snapshot+binlog trên RDS lab

Nếu có RDS lab và quyền CDC:

1. Tạo bảng **shop.orders_lab** có primary key, vài chục rows dữ liệu giả.
2. Bật/kiểm tra binlog retention và permissions.
3. Tạo MySQL CDC SQL source hoặc YAML ingestion được VVR hỗ trợ.
4. Chạy snapshot, ghi số rows lịch sử đọc được.
5. Thêm INSERT/UPDATE/DELETE, kiểm tra changelog vào Hologres/Paimon sink.
6. Stop/restart từ checkpoint, xác nhận không bỏ hoặc double-apply changes.
7. Mô phỏng schema ADD nullable column với phê duyệt, quan sát compatibility.
8. Kiểm tra RDS CPU/QPS trong snapshot và giới hạn tài nguyên để không ảnh hưởng OLTP.

**Không dùng tài khoản root/RDS production để học CDC**; dùng DB lab, grants tối thiểu và backup trước thay đổi schema.

### 16.11. Nhiệm vụ I – Backpressure và capacity

1. Trong lab, giảm sink throughput giả lập hoặc tăng Datagen rows-per-second ở mức cho phép.
2. Theo dõi **records in/out, busy, backpressured, watermark, checkpoint duration**.
3. Xác định operator/subtask nghẽn.
4. Tăng parallelism/capacity trong giới hạn budget, đo lại.
5. Nếu Kafka topic chỉ có ít partitions, giải thích tại sao tăng source parallelism không giúp.
6. Nếu một shop_id quá hot, mô tả two-stage aggregation và state implications.
7. Ghi **cost/CU và p95 freshness** trước–sau.

**Không tạo traffic storm vào Kafka/Hologres production.** Có thể chỉ phân tích bộ metrics giả lập nếu không có lab.

### 16.12. Nhiệm vụ J – Alerting và DR review

Cấu hình hoặc viết thiết kế cho:

- Job Failed/restarts.
- Consecutive checkpoint failures.
- Kafka/SLS lag vượt ngưỡng.
- Watermark đứng dù events mới vẫn đến.
- Hologres write failures.
- Business reconciliation sai lệch.
- Workspace budget vượt dự báo.

Lập runbook **Kafka outage 15 phút**: khi broker hồi phục, liệu retention đủ, offsets/state còn dùng được, Flink có catch up không, dữ liệu late có làm lệch windows không? Sau đó lập **Region disaster scenario** với Flink workspace + Kafka + Hologres + OSS state và single-source-of-truth policy.

### 16.13. Nhiệm vụ K – Tính chi phí và cleanup

Lập bảng:

| Item | Qty | Unit | Price source | Estimated cost |
| --- | --- | --- | --- | --- |
| Workspace management | Khoảng 2 | CU | Billing region | Điền |
| Flink compute | Theo allocation/usage | CU-hours hoặc CU-months | Billing plan | Điền |
| Kafka | Topics/partitions/storage/traffic | Theo broker plan | Kafka bill | Điền |
| Hologres | Compute/storage | Theo tier | Hologres bill | Điền |
| OSS | State/savepoints/artifacts | GB-month/requests | OSS bill | Điền |
| SLS/monitoring | Data ingest/retention | Theo service | SLS bill | Điền |
| Network | Cross-zone/Region | GB transfer | Network bill | Điền |

**Không xóa workspace/các state sets có owner khác.** Sau lab:

1. Stop deployments lab và xác minh chúng đã dừng.
2. Xác định savepoints/artifacts/outputs lab còn cần cho báo cáo/rollback không.
3. Kiểm tra workspace pay-as-you-go **vẫn có management fee** nếu không release.
4. Release chỉ **workspace lab thuộc quyền sở hữu** đã được phê duyệt; thao tác này có thể xóa metadata deployments.
5. Xác nhận billing/account đã trở về mức dự kiến, ghi cleanup checklist.

### 16.14. Kết quả cần nộp

| Kết quả | Tiêu chí đạt |
| --- | --- |
| **Architecture diagram** | Đủ source, Flink workspace, sink, OSS state, monitoring |
| **Flink SQL** | Validated source/window/print sink hoặc tương đương |
| **Event-time analysis** | Giải thích timestamp, watermark, late event |
| **Data correctness** | Event ID dedup, refund policy, đối soát RDS |
| **State recovery** | Có checkpoint/savepoint và start modes |
| **Sink semantics** | Phân biệt append/changelog/upsert/transactional |
| **Capacity plan** | CU/parallelism/partitions/bottleneck có bằng chứng |
| **Security review** | VPC, IAM/database grants, TLS, secrets, PII |
| **Monitoring** | Job failures, lag, watermark, checkpoint, business KPI |
| **Cost plan** | Management vs compute và chi phí nguồn/đích |
| **Rollback/cleanup** | Savepoint compatibility, ownership, retention |

Một báo cáo tốt **phân biệt giả định, số đo thực tế và điều kiện chưa được kiểm chứng**, không đưa bảng benchmark nhà cung cấp thành kết quả chạy trên hệ thống của mình.

## 17. Sai lầm phổ biến khi xây dựng pipeline streaming

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Coi Flink như RDS transactional database | Không có nguồn dữ liệu giao dịch chính thức | RDS/ledger là source of truth; Flink xử lý stream |
| Dùng processing time cho business order minute | Sai window khi Kafka lag | Dùng event time + watermark |
| Đặt watermark delay tùy ý quá ngắn | Bỏ/thiếu late events | Đo event lateness distribution |
| Đặt watermark delay quá dài | Dashboard chậm chốt window, state tăng | Chọn freshness/completeness trade-off |
| Coi watermark là timeout | Thiết kế sai triggering | Theo dõi per-subtask watermarks |
| Không xử lý idle Kafka partitions | Watermark có thể đứng | Idle detection theo connector/version |
| Coi ORDER_PAID events luôn duy nhất | Doanh thu bị đếm đôi | Event ID/transaction ID dedup |
| Tính mọi UPDATE CDC là một đơn hàng mới | Overcount | Model changelog/latest-state |
| Cộng nhiều currencies mà không chuẩn hóa | Tổng doanh thu vô nghĩa | Currency contract và conversion |
| Dùng DOUBLE cho tiền | Sai số số học | DECIMAL hoặc integer minor units |
| Ghép cả Kafka order events và RDS CDC vào một COUNT | Double-count cùng nghiệp vụ | Chọn canonical event source |
| Không có schema version | Parser lỗi khi producer đổi payload | Schema compatibility/registry |
| Bật ignore-parse-errors mà không báo | Mất data thầm lặng | Quarantine + audit metrics |
| Dùng append sink cho updating stream | Duplicate/retraction errors | Connector changelog/upsert support |
| Coi PK NOT ENFORCED tự tạo constraint vật lý | Sink trùng business key | Tạo PK/unique ở storage thật |
| Coi exactly-once trong Flink là exactly-once mọi HTTP side effect | Duplicate payment/email | Idempotent sink/outbox |
| Dùng Kafka earliest sau lỗi để “cho chắc” | Replay lớn, đếm trùng | Restore checkpoint và đối soát |
| Giảm Kafka retention thấp hơn downtime dự kiến | Không resume offset | Retention/replay/DR plan |
| Quên bật checkpoint interval | Job stateless khi recovery | Kiểm tra effective config |
| Chỉ tăng checkpoint timeout | Không sửa backpressure/state size | Xem alignment và async phases |
| TTL state quá ngắn | Mất dedup/join history | TTL theo replay/business window |
| Đổi state serializer/UID không savepoint test | Restore thất bại | State compatibility check |
| Tăng parallelism khi Kafka chỉ có ít partitions | Tốn CU không tăng throughput | Đo source partitioning |
| Dồn mọi event vào một shop_id hot | Một subtask quá tải | Two-stage aggregation khi hợp lệ |
| Tăng CU khi Hologres bị rate-limit | Vẫn chậm, tốn tiền | Tối ưu sink/backpressure |
| Dùng Print connector cho production PII | Lộ thông tin và tốn log | Synthetic data/debug only |
| Cho RAM FullAccess để chữa connector error | Tăng security exposure | Least privilege/ACL |
| Hardcode Kafka SASL/RDS password vào SQL | Lộ credentials | Managed secret variables |
| Thử CDC snapshot trên production không giới hạn | Ảnh hưởng RDS OLTP | Lab, capacity plan, throttle |
| Đổi RDS schema không báo pipeline owner | CDC job lỗi | Migration coordination |
| Coi cross-zone tương đương cross-region DR | Vẫn mất khi Region lỗi | DR workspace/source/state/sink |
| Dừng deployments rồi nghĩ pay-as-you-go hết phí | Management CUs vẫn bị tính | Billing review/release có approval |
| Release workspace dùng chung để cleanup | Mất deployments/state metadata | Ownership và change plan |

## 18. Câu hỏi tự kiểm tra

**1. Flink thuộc lớp nào trong kiến trúc dữ liệu Alibaba Cloud?**

Là **stream/batch processing engine**, đọc source streams/tables, xử lý operators/state và ghi kết quả tới sink. Không thay transactional RDS, Kafka broker hoặc Hologres serving database.

**2. Batch và streaming khác nhau thế nào?**

Batch xử lý tập dữ liệu hữu hạn theo từng lượt; streaming xử lý dòng dữ liệu liên tục, thường dùng state/watermark/checkpoint để quản lý time và recovery.

**3. Flink SQL draft, deployment và Running job có đồng nghĩa không?**

Không. Draft là mã phát triển; deployment là bản job có cấu hình; Running job chỉ xuất hiện sau khi start, và thay đổi draft không tự áp dụng vào job đang chạy.

**4. Khi nào nên chọn DataStream JAR thay vì Flink SQL?**

Khi cần custom stateful logic/timers/side outputs/CEP hoặc connector đặc thù mà SQL chưa diễn đạt tốt; đổi lại phải quản lý artifacts/serializer/UID.

**5. Datagen và Print dùng để làm gì?**

Datagen sinh test events, Print ghi rows ra TaskManager logs. Chúng phù hợp lab/debug, không thay Kafka/Hologres production.

**6. Vì sao event time phù hợp với doanh thu mỗi phút hơn processing time?**

Sự kiện đến muộn vẫn thuộc thời điểm nghiệp vụ đã xảy ra; processing time gắn sự kiện với lúc Flink xử lý và có thể lệch window.

**7. Watermark FOR ts AS ts - INTERVAL '5' SECOND có bảo đảm không có event nào trễ quá 5 giây không?**

Không. Nó là heuristic/event-time progress để chốt windows. Events quá muộn vẫn có thể đến, cần policy xử lý.

**8. TUMBLE và HOP khác nhau thế nào?**

TUMBLE tạo cửa sổ cố định không chồng lấn; HOP tạo các cửa sổ trượt chồng lấn theo kích thước và bước nhảy.

**9. Một Kafka topic có 3 partitions mà source parallelism=12 có tự tăng throughput gấp 4 không?**

Không. Mỗi Kafka partition chỉ phục vụ giới hạn nguồn đồng thời nhất định; có thể có subtasks rảnh. Phải xem partitions, operator và sink bottlenecks.

**10. Checkpoint chứa gì?**

Source positions/offsets và operator state tại một thời điểm nhất quán, phục vụ khôi phục Flink job theo cấu hình; không phải database backup của sink.

**11. Savepoint khác checkpoint ở điểm nào?**

Savepoint có lifecycle do người vận hành chủ động dùng cho planned stop/upgrade/migration; system checkpoint chủ yếu dùng recovery tự động.

**12. Nếu job đổi operator UID/type serializer có thể restore từ savepoint cũ không?**

Có thể **không** nếu state incompatible. Cần state compatibility check/test và migration plan.

**13. Chỉ bật checkpoint thì mọi sink có exactly-once không?**

Không. Cần transactional/idempotent sink hoặc connector commit semantics phù hợp. Side effects external không được Flink tự bảo đảm.

**14. Vì sao Kafka offset trong checkpoint được ưu tiên hơn scan.startup.mode?**

Stateful restore phải tiếp tục ở vị trí đã snapshot để đồng bộ với operator state; stateless/initial start mới dùng startup policy.

**15. Điều gì xảy ra nếu Kafka xóa log chứa offset job cần khi restart?**

Job có thể lỗi hoặc reset offset theo policy, dẫn đến gap/replay. Cần retention và backup/backfill plan.

**16. Kafka event ORDER_PAID được publish hai lần có làm aggregate sai không?**

Có thể, dù mỗi event được xử lý exactly-once trong Flink. Cần business event ID dedup hoặc event producer có bảo đảm tương ứng.

**17. MySQL CDC đọc dữ liệu theo trình tự cơ bản nào?**

Snapshot bảng ban đầu, lưu progress/binlog offset, sau đó đọc binlog changes liên tục. Checkpoint giúp resume nếu state/log còn.

**18. Dùng CDC UPDATE để đếm số đơn mới có đúng không?**

Không. UPDATE là thay đổi trạng thái của cùng row; cần model lifecycle và changelog, không mặc định mỗi UPDATE tương đương một đơn.

**19. PRIMARY KEY NOT ENFORCED của Flink có tự tạo unique index ở Hologres không?**

Không. Đó là metadata/contract trong Flink SQL; Hologres physical table phải có PK/constraints đúng.

**20. Vì sao dashboard có thể không cập nhật dù job Running?**

Watermark chưa chốt window, Kafka lag, checkpoint/sink buffering, Hologres write errors, query cache/dashboard refresh hoặc lỗi logic.

**21. Backpressure là gì?**

Downstream chậm hơn upstream, làm buffers/flow control giảm tốc ngược lên trước. Cần tìm bottleneck thay vì chỉ thêm CPU.

**22. Nếu checkpoint Alignment Duration lớn, cần xem gì trước?**

Operator/subtask backpressure và barrier progress. Nếu Async Duration lớn cùng state size lớn, kiểm tra state upload/storage.

**23. TTL state quá ngắn ảnh hưởng deduplication ra sao?**

Seen-event IDs bị xóa trước khi duplicate tới, dẫn tới cùng event bị tính thêm lần nữa.

**24. Một CU tương đương bao nhiêu tài nguyên theo docs 2026?**

Theo mô hình quy đổi: **1 CPU core, 4 GiB memory và 20 GB local storage**. Sizing/billing thực phải xem workspace và resource policy.

**25. Dừng toàn bộ deployments trong workspace pay-as-you-go có ngừng hết phí không?**

Không nhất thiết. Tài liệu nêu **management resources ~2 CU** vẫn có thể bị tính phí khi workspace idle. Release workspace chỉ sau khi xác nhận ownership và cleanup plan.

**26. Khi nào dùng Hologres thay cho MaxCompute?**

Hologres phù hợp với realtime serving và interactive SQL/updates; MaxCompute phù hợp với large-scale warehousing/batch. Độ trễ/connector mode theo sản phẩm phải được xác minh.

**27. Vì sao Kafka order events và RDS CDC có thể tạo double count?**

Vì cả hai có thể mô tả cùng một business transition. Nếu union/aggregate mà không correlation/dedup, doanh thu bị đếm hai lần.

**28. Source lag thấp nhưng dashboard lệch ledger nên làm gì?**

Kiểm tra business filters, event ID dedup, refunds, event-time window, sink upsert keys và reconciliation. Lag thấp không chứng minh dữ liệu đúng.

**29. Vì sao SQL/CDC cần đặt workspace trong VPC phù hợp ngay từ đầu?**

Workspace có network/VPC constraints; private Kafka/RDS/Hologres endpoints phải reachable. Một số features như MySQL catalog yêu cầu same VPC.

**30. Cross-zone Flink workspace có tự bảo vệ khỏi outage toàn Region không?**

Không. Phải có DR cho workspace, source streams, state storage, sink data và cutover ở Region khác theo RPO/RTO.

## 19. Thuật ngữ

| Thuật ngữ | Diễn giải |
| --- | --- |
| **Apache Flink** | Distributed stream/batch processing engine |
| **Realtime Compute for Apache Flink** | Managed Flink service của Alibaba Cloud |
| **VVR** | Ververica Runtime, engine distribution/version dùng trong dịch vụ |
| **Workspace** | Phạm vi vận hành, VPC/Region và billing Flink |
| **Namespace** | Phạm vi logic/permissions tổ chức jobs trong workspace |
| **Resource Queue** | Cấu hình phân phối capacity/CUs cho deployments |
| **SQL Draft** | Mã SQL đang phát triển |
| **Deployment** | Job artifact/config đã deploy, cần start để chạy |
| **JobManager** | Điều phối scheduling/checkpoints/recovery |
| **TaskManager** | Thực thi operator subtasks |
| **Operator / Subtask** | Bước xử lý Flink và một bản thực thi song song |
| **Parallelism** | Số instances/subtasks của operator |
| **Source / Sink** | Đầu vào / đầu ra pipeline |
| **Connector** | Thành phần tích hợp Flink với Kafka/RDS/Hologres/SLS/Paimon |
| **ETL** | Extract–Transform–Load: trích xuất, biến đổi, nạp |
| **CDC** | Change Data Capture, lấy thay đổi DB từ transaction logs |
| **Full Snapshot** | Chụp/đọc dữ liệu hiện hữu trước stream changes |
| **Binlog** | MySQL binary log chứa thay đổi |
| **Event Time** | Thời điểm nghiệp vụ phát sinh event |
| **Processing Time** | Thời điểm Flink xử lý event |
| **Watermark** | Tiến độ ước lượng event-time để chốt windows |
| **TUMBLE/HOP/SESSION** | Fixed non-overlap / sliding / session windows |
| **Late Event** | Event đến sau mốc tiến độ xử lý/watermark |
| **Changelog** | Dòng INSERT/UPDATE/DELETE thể hiện biến động dữ liệu |
| **Upsert** | Insert hoặc update theo business/primary key |
| **State** | Dữ liệu operator nhớ qua events |
| **Keyed State** | State phân vùng theo key |
| **Checkpoint** | Snapshot state/source positions phục vụ recovery |
| **Savepoint** | Snapshot có quản lý phục vụ planned restore/upgrade |
| **Barrier** | Dấu mốc đồng bộ state trong distributed graph |
| **Exactly-once** | Mỗi record/effect đúng một lần trong phạm vi điều kiện đã định |
| **At-least-once** | Có thể xử lý lặp lại sau retry |
| **Idempotency** | Lặp thao tác không tạo side effect trùng |
| **Outbox Pattern** | Ghi business data và event record trong cùng DB transaction |
| **Backpressure** | Downstream chậm gây giảm tốc upstream |
| **Data Skew** | Data/keys phân bố lệch giữa subtasks |
| **Kafka Consumer Group/Offset** | Nhóm đọc và vị trí đọc log Kafka |
| **SLS** | Simple Log Service |
| **Hologres** | Real-time interactive analytics/serving database |
| **Paimon** | Lakehouse table format phục vụ stream/batch |
| **MaxCompute** | Large-scale data warehouse/analytics service |
| **OSS** | Object Storage Service, chứa artifacts/state/lake files |
| **CU** | Compute Unit, đơn vị capacity/billing Flink |
| **RAM** | Alibaba Cloud Resource Access Management |
| **RPO / RTO** | Mức mất dữ liệu/thời gian phục hồi chấp nhận |
| **SLO / p95** | Mục tiêu chất lượng và phân vị latency |
| **Schema Evolution** | Thay đổi định nghĩa dữ liệu qua thời gian |
| **DLQ** | Dead-letter queue, giữ records xử lý thất bại |

## Tài liệu tham khảo chính thức

Các tài liệu bên dưới thuộc **Alibaba Cloud Documentation Center**, ưu tiên nội dung cập nhật trong **năm 2026**. Hướng dẫn và connector options có thể thay đổi theo **VVR/Flink version, Region, runtime, workspace network mode và edition**; phải kiểm tra tại thời điểm triển khai. Một số ví dụ trong bài là **template/pseudocode có placeholders**, không phải cấu hình production áp dụng nguyên trạng.

1. [Realtime Compute for Apache Flink – Product overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/what-is-alibaba-cloud-realtime-compute-for-apache-flink).
2. [Realtime Compute – Feature overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/product-function-custom-node-sc-normal).
3. [Realtime Compute – Create a workspace](https://www.alibabacloud.com/help/en/flink/realtime-flink/getting-started/activate-fully-managed-flink).
4. [Realtime Compute – Flink SQL quick start](https://www.alibabacloud.com/help/en/flink/realtime-flink/getting-started/getting-started-for-a-flink-sql-deployment).
5. [Realtime Compute – Deploy SQL, JAR, Python or YAML jobs](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/create-a-deployment).
6. [Realtime Compute – Start a Flink deployment](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/start-a-deployment).
7. [Realtime Compute – Configure deployment resources and state](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/configure-a-deployment).
8. [Realtime Compute – Workspace configuration defaults](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/configuration-management).
9. [Realtime Compute – Supported connector overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/connectors/).
10. [Realtime Compute – Kafka SQL connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/kafka-connector/).
11. [Realtime Compute – MySQL SQL/CDC connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/mysql-connector/).
12. [Realtime Compute – Hologres connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/hologres-connector).
13. [Realtime Compute – Flink CDC source/sink modules](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/source-and-sink-modules).
14. [Realtime Compute – Manage MySQL Catalogs](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/manage-mysql-catalogs).
15. [Realtime Compute – Datagen connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/datagen-connector).
16. [Realtime Compute – Print connector](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/print-connector).
17. [Realtime Compute – TUMBLE window function](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/tumble).
18. [Realtime Compute – Window functions overview](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/window-functions-1/).
19. [Realtime Compute – APPLY_WATERMARK VVR function](https://www.alibabacloud.com/help/en/flink/realtime-flink/developer-reference/apply-watermark).
20. [Realtime Compute – Manage checkpoint and savepoint state sets](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/manage-a-state-set).
21. [Realtime Compute – Checkpoint/savepoint troubleshooting](https://www.alibabacloud.com/help/en/flink/realtime-flink/use-cases/prevent-checkpoint-and-savepoint-timeout).
22. [Realtime Compute – Checkpoint/savepoint FAQ](https://www.alibabacloud.com/help/en/flink/realtime-flink/support/faq-about-checkpoints-or-savepoints-of-a-deployment).
23. [Realtime Compute – Monitoring and alerting best practices](https://www.alibabacloud.com/help/en/flink/realtime-flink/user-guide/best-practices-for-monitoring-and-alerting).
24. [Realtime Compute – Billable items and CU definition](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/billable-items).
25. [Realtime Compute – Pay-as-you-go billing](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/pay-as-you-go).
26. [Realtime Compute – Subscription billing](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/subscription).
27. [Realtime Compute – Hybrid billing](https://www.alibabacloud.com/help/en/flink/realtime-flink/product-overview/hybrid-pricing).
28. [Realtime Compute – Billing and permissions FAQ](https://www.alibabacloud.com/help/en/flink/realtime-flink/support/faq-about-activation-and-billing).

**Ghi nhớ:** Một pipeline Flink đáng tin cậy không chỉ là **source → SQL → sink**. Cần chọn **event time/watermark**, định nghĩa **schema và business deduplication**, bật **checkpoint/savepoint**, kiểm tra **changelog và sink commit semantics**, đo **lag/backpressure/end-to-end freshness**, bảo vệ **VPC/RAM/secrets**, rồi tối ưu **CUs và chi phí workspace**. Trước mọi upgrade/restore, phải có kế hoạch **state compatibility, replay, reconciliation và rollback**.
