# Kafka Console và quan hệ giữa topic, broker, schema, service

Một topic bị lag không tự nói broker hỏng. Consumer có thể không giải mã được một schema mới, một partition có tải lệch hoặc dịch vụ downstream làm xử lý chậm. Ngược lại, broker/replication bất ổn có thể ảnh hưởng nhiều service cùng lúc dù code ứng dụng không đổi.

Bài học thuộc chương **Luồng dữ liệu**, sử dụng Datadog Kafka Console để nối sức khỏe Kafka với producer/consumer, schema và dữ liệu ứng dụng. Trọng tâm là đọc quan hệ và chọn hướng điều tra. Các cluster, topic, offset, schema và số liệu dưới đây là ví dụ tự dựng; không có thao tác trên cluster Kafka thật.

## 1. Kafka Console là góc nhìn gì trong Datadog?

Kafka Console thuộc Data Streams Monitoring, tập hợp góc nhìn cluster, broker, topic và partition cùng khả năng liên hệ producer/consumer, cấu hình và schema khi dữ liệu được thu phù hợp. Nó giúp bắt đầu từ tài nguyên Kafka rồi đi tới dịch vụ bị ảnh hưởng. [Datadog: Kafka Console](https://docs.datadoghq.com/data_streams/kafka/).

Phân biệt ba phần:

| Phần | Câu hỏi chính | Điều cần xác nhận |
| --- | --- | --- |
| Sức khỏe cluster/topic/broker | Tài nguyên Kafka đang vận hành ra sao? | Check/integration, quyền và dữ liệu cần thiết |
| Luồng dịch vụ và schema | Ai phát/đọc, dữ liệu nào liên quan? | Instrumentation, registry hoặc nguồn metadata |
| Actions tùy quyền | Có thể đọc message hoặc quản lý topic không? | Thiết lập và quyền riêng, không suy từ quyền xem |

Bài học dùng phần quan sát làm nền. Việc một giao diện hiển thị nút hành động không đồng nghĩa người xem được phép thay đổi cluster hoặc cần bật chức năng ấy để điều tra metrics.

## 2. Mô hình quan hệ cần nhớ

```mermaid
flowchart LR
    P[Producer service] --> T[Topic]
    T --> C[Consumer service qua consumer group]
    T --> PT[Các partition]
    PT --> B[Replica trên các broker]
    P --> S[Serializer và schema]
    C --> D[Deserializer và contract xử lý]
    S --- R[Schema Registry nếu sử dụng]
    D --- R
```

Topic là tên luồng dữ liệu logic. Partition là đơn vị log/phân phối; các replica của partition nằm trên broker. Producer và consumer là chương trình/service tương tác qua client. Schema mô tả cấu trúc dữ liệu theo format và hệ sinh thái dùng kèm, không phải một broker chứa riêng “logic nghiệp vụ của topic”.

Một service có thể dùng nhiều topic; một topic có nhiều producer và nhiều nhóm consumer. Một schema có thể liên quan nhiều topic tùy naming strategy và contract. Những quan hệ này cần được xác nhận, không ghép một-một chỉ vì tên gần giống.

Kafka lưu và vận chuyển record dưới dạng dữ liệu client trao đổi. Cách ứng dụng serialize/deserialize cùng cơ chế schema enforcement của hệ thống cần được xem riêng; không mặc định Kafka broker tự bảo đảm mọi message đúng schema nghiệp vụ. [Apache Kafka: Introduction](https://kafka.apache.org/41/getting-started/introduction/).

## 3. Topic khác partition và khác replica

Giả sử topic `orders.created` có sáu partition và replication factor ba. Trong mô hình ví dụ, có sáu log partition logic và mười tám bản replica được đặt trên các broker, không phải mười tám partition độc lập cho consumer group.

Một phần placement giả định:

| Partition | Leader tại thời điểm quan sát | Broker có replica |
| --- | --- | --- |
| 0 | broker-1 | broker-1, broker-2, broker-3 |
| 1 | broker-2 | broker-2, broker-3, broker-1 |
| 2 | broker-3 | broker-3, broker-1, broker-2 |

Leader có thể thay đổi theo thời gian và topology. Topic không “thuộc vĩnh viễn” một broker duy nhất. Một broker có thể giữ replica/leader của nhiều partition từ nhiều topic.

Ordering gắn với partition và cách producer gửi, không có một thứ tự toàn cục tự động cho mọi record trong topic nhiều partition. Key/partitioner và thay đổi số partition có thể ảnh hưởng phân bố mà ứng dụng dựa vào.

Khi đọc topic health, đi xuống partition để biết trung bình có che một điểm lệch không. Một partition nóng có thể giới hạn throughput dù tổng broker CPU còn thấp.

## 4. Broker health khác sức khỏe consumer

Broker phản ánh năng lực lưu/đọc/replicate và xử lý request ở tầng Kafka. Consumer còn có poll, deserialize, business processing, downstream, commit và chính sách retry.

Các nguồn cần tách:

- Metrics broker/topic/partition cho replication, request, throughput và tài nguyên tương ứng.
- Offset/lag của consumer group để biết vị trí tiến triển theo định nghĩa nguồn.
- DSM/APM/logs để nối với service và xử lý message.
- Registry/schema metadata để đọc contract dữ liệu nếu được cấu hình.

Kafka Broker integration của Datadog thu các metric JMX phù hợp nhánh triển khai; Kafka Consumer integration thu offset và tính lag. Managed Kafka có thể dùng integration/provider path khác. Đừng mặc định một check thay toàn bộ những nguồn còn lại. [Datadog: Kafka Broker](https://docs.datadoghq.com/integrations/kafka/), [Kafka Consumer](https://docs.datadoghq.com/integrations/kafka-consumer/).

Broker khỏe không chứng minh handler thành công. Consumer lag cao cũng không tự chứng minh broker thiếu tài nguyên. Luôn xác định tầng có bằng chứng trước khi đề xuất tăng broker, partition hay consumer.

## 5. Consumer group không đồng nhất với service

Trong mô hình consumer group thông thường được dùng trong ví dụ này, các thành viên chia nhau partition của subscription để xử lý; group có trạng thái offset theo partition. Service là định danh ứng dụng/ownership trong observability.

Một service có thể chạy nhiều replica cùng group. Một ứng dụng có thể dùng nhiều group hoặc nhiều client. Hai service dùng group khác nhau có thể cùng đọc toàn bộ topic cho hai mục đích độc lập. Kafka còn có các mô hình/khả năng tiêu thụ khác theo phiên bản; không áp quy tắc group truyền thống cho mọi API mới mà chưa kiểm tra.

Ví dụ:

```text
orders.created
  -> group billing-v1    -> billing-worker replicas
  -> group analytics-v2  -> analytics-worker replicas
```

Lag của billing không mô tả tiến độ analytics. Nếu cả hai group có cùng topic nhưng một group bị lỗi schema, trung bình toàn topic có thể che phạm vi ảnh hưởng.

Ghi cả `service`, group, cluster, topic và partition trong hồ sơ điều tra. Không đổi tên service theo group ngắn hạn chỉ để ghép metric; cần mapping ổn định theo cấu hình thực và dữ liệu được thu.

## 6. Đọc offset và lag với đúng đơn vị

Một cách hình dung lag là khoảng cách giữa vị trí mới của log và vị trí consumer group được nguồn quan sát. Tuy nhiên, cần đọc chính xác integration đang dùng end/high-watermark, committed offset hay vị trí nào, cùng thời điểm lấy mẫu.

Ví dụ mô hình đơn giản, các offset biểu diễn vị trí kế tiếp tương thích:

```text
Partition 0: end position 12000, committed position 11800
Khoảng cách offset: 200
```

Đó không tự là “200 giao dịch nghiệp vụ chưa thành công”. Offset có thể gắn với commit policy, transaction, filtering và các đặc tính log khác. Consumer có thể commit trước khi công việc ngoài Kafka hoàn tất hoặc chỉ commit theo batch sau nhiều xử lý.

Tách lag theo offset và lag theo thời gian. Ước lượng lag thời gian cần hiểu cơ chế nguồn, không lấy mọi offset gap chia một rate tức thời rồi coi là thời gian đợi chính xác. Đối chiếu xu hướng, worst partition/group và mục tiêu độ tươi dữ liệu.

Kafka thiết kế cách lưu log, offset và consumer độc lập theo các ràng buộc của hệ thống; dùng định nghĩa engine/client và integration khi suy kết quả xử lý. [Apache Kafka: Design](https://kafka.apache.org/41/design/design/).

## 7. Replication health: under-replicated khác offline

Under-replicated partition cho biết bộ replica in-sync chưa đạt trạng thái kỳ vọng theo nguồn đo. Nó là dấu hiệu cần điều tra độ bền/khả năng chịu lỗi và nguyên nhân replication, không đồng nghĩa mọi đọc/ghi của partition đã dừng.

Offline/unavailable partition là tình huống khác, cần kiểm tra leadership và khả năng phục vụ. Chỉ số cụ thể cùng điều kiện sinh phải được đọc theo phiên bản/integration. Không gộp hai trạng thái thành một nhãn “broker down”.

Khi có bất thường, xem partition nào, leader/replica ở broker nào, thời gian, tài nguyên và sự kiện thay đổi. Nếu nhiều topic cùng có replica chậm trên một broker, phạm vi broker/storage/network có thể đáng ưu tiên hơn từng service.

Các thiết lập như replication factor, `min.insync.replicas`, producer acknowledgment và chính sách election tương tác với yêu cầu độ bền/khả dụng. Không giảm replication hoặc bỏ ràng buộc acknowledgment để làm health chart đẹp mà chưa đánh giá hợp đồng dữ liệu. [Apache Kafka: Topic Configs](https://kafka.apache.org/41/configuration/topic-configs/).

## 8. Điều kiện để Kafka Console có dữ liệu

Tài liệu Datadog hiện hành yêu cầu Agent phù hợp và bật `enable_cluster_monitoring: true` trong Kafka Consumer integration để sử dụng Kafka Console. Quyền mô tả cluster/topic/config/group và đường truy cập phải theo môi trường. [Datadog: Kafka Console Setup](https://docs.datadoghq.com/data_streams/kafka/setup/).

Trước khi dùng view để ra quyết định, xác nhận:

```text
Cluster ID/name, environment và bootstrap endpoint:
Agent/check version và cấu hình hiệu lực:
Network, TLS/SASL và principal giám sát:
Quyền metadata/config/group cần thiết:
Nguồn broker metrics, DSM service và schema metadata:
Dữ liệu mới nhất cùng khoảng trống đã biết:
```

Bootstrap server là điểm ban đầu để lấy metadata, không có nghĩa mọi traffic Kafka chỉ tới một địa chỉ. Collector/client cần truy cập các endpoint liên quan theo topology và cấu hình advertised phù hợp. Đăng nhập được một endpoint chưa chứng minh toàn bộ check hoạt động.

Không cần copy credential vào tài liệu bàn giao. Lưu secret reference và owner; kiểm tra lỗi quyền/mạng cụ thể trước khi mở rộng principal hoặc dùng quyền quản trị toàn cluster.

## 9. Đi từ cluster xuống topic, partition và broker

Một quy trình đọc có thứ tự:

1. Chọn đúng cluster và thời gian, tránh topic cùng tên ở cluster khác.
2. Xem có bất thường diện rộng hay tập trung một topic.
3. Mở topic để kiểm tra throughput, group lag và partition health.
4. Nếu lệch một partition, đối chiếu leader/replica và phân bố tải.
5. Mở broker liên quan để xem tài nguyên/request/replication và các topic khác.
6. Nối service/schema khi bằng chứng hướng tới producer hoặc consumer.

Đây là quy trình điều tra, không phải thứ tự bắt buộc của UI. Tên tab và trường hiển thị có thể thay đổi; giữ cùng định danh khi chuyển màn hình.

Ví dụ một partition có lag cao không đủ để tăng số consumer. Nếu partition ấy chỉ được một thành viên xử lý trong group truyền thống, thêm replica app có thể không chia nhỏ công việc đó. Cần xem key distribution, tốc độ xử lý, lỗi và thiết kế partition trước.

Ngược lại, một broker giữ nhiều leader nóng có thể làm nhiều topic chậm. Chỉ xem service logs từng topic có thể bỏ sót tài nguyên chung ấy.

## 10. Schema mô tả dữ liệu, không mô tả nơi lưu vật lý

Schema mô tả cấu trúc key/value theo định dạng và hệ sinh thái serialization. Broker/partition mô tả cách log được phân phối/lưu/replicate. Một schema không “nằm trên broker-2” theo nghĩa chỉ broker đó mới đọc được dữ liệu có schema ấy.

Key schema và value schema cần phân biệt. Key còn có thể liên quan partitioning/compaction theo ứng dụng và cấu hình, nên đổi key không chỉ là thay một field trong payload.

Schema Registry là thành phần riêng khi hệ thống sử dụng nó; consumer cần serializer/deserializer và cách truy cập/resolve schema phù hợp. Có thể gặp lỗi registry hoặc thiếu schema ID dù Kafka đọc record thành công.

Confluent Schema Registry có các subject naming strategies như theo topic hoặc theo record, nên quan hệ topic–subject–schema không luôn một-một. [Confluent: Formats, Serializers, and Deserializers](https://docs.confluent.io/platform/current/schema-registry/fundamentals/serdes-develop/index.html).

Đừng áp tên subject `<topic>-value` như chân lý cho mọi hệ thống. Kiểm tra registry, format, key/value và strategy thực trước khi nói topic đang dùng schema nào.

## 11. Schema ID, subject version và app version khác nhau

| Định danh | Đại diện cho | Lỗi suy diễn thường gặp |
| --- | --- | --- |
| App version | Bản code/config ứng dụng | Mặc định bằng schema version |
| Subject | Phạm vi quản lý/version/compatibility trong registry | Mặc định bằng tên topic |
| Schema version | Thứ tự phiên bản trong subject tương ứng | So số version giữa subject như cùng một chuỗi |
| Schema ID | Định danh schema theo registry/context cụ thể | Dùng riêng ID xuyên mọi registry để nhận diện toàn cầu |
| Offset | Vị trí trong một partition | Dùng làm event ID xuyên mọi topic |

Ví dụ app B vẫn có thể phát schema cũ; app A nâng cấu hình có thể chọn schema khác. Một topic có thể chứa record cũ và mới trong retention, nên consumer mới cần đọc lịch sử phù hợp khi replay.

Ghi registry/subject/key-value/version cùng thời gian khi bàn giao. Nếu UI chỉ hiển thị schema hiện tại, đừng suy record ở một offset cũ chắc chắn có schema đó. Đối chiếu metadata/serialization và dữ liệu sample được phép xem.

Một schema giống về cấu trúc vẫn có thể thay ý nghĩa nghiệp vụ. Field `amount` giữ kiểu số nhưng đổi đơn vị từ cent sang đồng tiền chính là thay đổi ngữ nghĩa, không tự được mọi kiểm tra schema phát hiện.

## 12. Đọc schema và thay đổi cấu hình trong ngữ cảnh

Kafka Console có góc nhìn schema key/value và lịch sử/so sánh theo dữ liệu được cấu hình, đồng thời hỗ trợ liên hệ các thay đổi với health metrics. Cần xác nhận nguồn schema registry và mức bao phủ của môi trường thật. [Datadog: Kafka Console workflows](https://docs.datadoghq.com/data_streams/kafka/).

Khi thấy lag tăng sau một thay đổi, lưu hai loại thông tin: thay đổi cụ thể và tác động theo thời gian. Một mốc nằm trước spike chưa chứng minh nó là nguyên nhân. Có thể cùng lúc producer traffic tăng hoặc broker bảo trì.

Đọc config diff trong phạm vi topic/broker đúng. Một thay đổi retention có ý nghĩa khác đổi producer serialization hoặc consumer concurrency. Ghi lúc cấu hình có hiệu lực, không chỉ lúc pipeline bắt đầu.

Với schema, kiểm tra field thêm/bỏ, type, default/optional và phiên bản consumer thật đang chạy. Tính compatible phụ thuộc format, mode và lịch sử được kiểm tra, không chỉ “có thêm field nên chắc an toàn”. [Confluent: Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html).

## 13. Nối topic với producer và consumer service

Trong topic detail, xác nhận các service được nhận diện là producer hay consumer. Đối chiếu với inventory ứng dụng và DSM instrumentation thay vì coi danh sách đang thấy là mọi client từng dùng topic.

Một producer có thể serialize lỗi trước khi gửi, nên topic không tăng incoming dù request app vẫn tới. Consumer có thể đọc record nhưng deserialize lỗi trước business handler. Trong hai trường hợp, cần app/tracer/logs ở đúng giai đoạn.

Service identity nên ổn định và phân biệt environment. Group ID và `client.id` có thể hỗ trợ kiểm tra nhưng không mặc định là tên owner/service chuẩn trong mọi ứng dụng.

Nếu có Catalog ownership, dùng để tìm team, repository hoặc on-call theo dữ liệu đã được tổ chức cấu hình. Metadata owner có thể thiếu/cũ; đừng suy tên topic đủ xác định người chịu trách nhiệm.

Việc chuyển sang team hoặc tool tiếp theo nên mang theo cluster, topic, group, partition, schema/change và thời gian. Một thông báo “Kafka lag cao” không có phạm vi sẽ làm nhiều nhóm cùng tìm lại từ đầu.

## 14. Ví dụ mô hình quan hệ cho một pipeline

Hồ sơ giả định:

```yaml
cluster: staging-orders
source_topic:
  name: orders.created
  partitions: 6
  replication_factor: 3
producer:
  service: orders-api
  app_version: 2026.11.29.1
consumers:
  - service: billing-worker
    group: billing-main
  - service: analytics-worker
    group: analytics-main
schema:
  registry: staging-registry
  subject_example: orders.created-value
  note: ten_subject_chi_dung_khi_strategy_thuc_te_khop
```

YAML là mẫu ghi chép, không phải payload API Datadog hoặc cấu hình Kafka có thể apply. Nó nối tài nguyên với các thực thể liên quan mà không gộp chúng thành một tên.

Từ hồ sơ ấy, một broker lỗi có thể ảnh hưởng một số replica/partition; một schema không tương thích có thể chỉ làm billing-main lỗi; analytics có thể vẫn đọc bình thường. Cần xem metric theo đúng nhóm để phân biệt.

Nếu producer đổi partition key, lag lệch có thể xuất hiện mà schema value không đổi. Nếu consumer gọi database chậm, Kafka/registry khỏe nhưng completion vẫn chậm. Những quan hệ này giúp chọn nguồn kiểm chứng tiếp theo.

## 15. Tình huống: lag tăng do lỗi deserialize

Giả sử billing-main tăng lag sau deploy producer, analytics-main vẫn theo kịp. Broker/replication không có bất thường tương ứng trong phạm vi đã thu. Logs billing ghi lỗi deserialize ở một schema mới.

Quy trình điều tra:

1. Khóa cluster/topic/group và thời gian; xem partition bị ảnh hưởng.
2. Xác nhận message/schema liên quan bằng nguồn được phép, không suy từ schema mới nhất chung.
3. So producer app version và schema/serializer đổi lúc nào.
4. Kiểm tra consumer version, deserializer và contract mà billing hỗ trợ.
5. Xác nhận commit/retry policy và trạng thái nghiệp vụ của các record liên quan.

Điều này hỗ trợ giả thuyết consumer không đọc được dữ liệu mới. Nó không tự nói cần thêm broker hoặc tăng partition. Nếu một poison record giữ tiến độ partition, cách xử lý phải bảo toàn dữ liệu/hợp đồng nghiệp vụ.

Không dùng reset offset, bỏ record hoặc xóa topic như bước làm sạch cảnh báo. Đó là quyết định vận hành có thể thay kết quả dữ liệu, cần quy trình riêng và bằng chứng đủ về hậu quả.

## 16. Tình huống: nhiều topic ảnh hưởng cùng một broker

Một broker có replication/request bất thường, nhiều partition leader hoặc replica ở đó bị tác động và nhiều group lag tăng cùng cửa sổ. Schema không đổi hoặc chưa có bằng chứng liên quan.

Ưu tiên đối chiếu broker resources, storage/network, request metrics, ISR/leadership và mốc bảo trì. Các service dùng nhiều topic khác nhau có thể cùng chịu tác động tài nguyên chung; không cần giả định tất cả cùng có bug code.

Vẫn cần kiểm tra khối lượng: một producer mới hoặc payload lớn có thể làm broker bận, còn một broker đang chậm có thể làm client retry tăng. Timeline giúp phân biệt đầu mối và vòng khuếch đại.

Không kết luận một broker CPU cao là root cause chỉ từ một điểm. Tài nguyên cao có thể là phản ứng với workload; cần cơ chế giải thích và phép kiểm chứng phù hợp. Một biến động leadership dự kiến trong bảo trì cũng cần được đặt cạnh tác động thực tế.

## 17. Tình huống: lag tập trung một partition

Trong một topic sáu partition, năm partition gần bắt kịp còn partition 2 tăng lag. Có thể key skew làm phần lớn message vào partition 2, consumer xử lý dữ liệu nhóm đó chậm, một poison payload hoặc replica/leader của partition có vấn đề.

Xem traffic và lag theo partition, leader/broker liên quan, consumer assignment và logs của xử lý. So payload/schema của phần được phép kiểm tra, không chỉ volume topic tổng.

Tăng consumer replicas không chắc giúp một partition được xử lý song song hơn trong group truyền thống. Đổi partition count/key cũng có tác động tới phân bố và ordering mà ứng dụng dựa vào. Đề xuất sau khi biết cơ chế, không chỉ sau khi thấy một đường lag.

Nếu một partition có payload lớn hơn hoặc xử lý nghiệp vụ khác, cùng số record vẫn có thể khác đáng kể về byte và thời gian. Kết hợp DSM payload/throughput với app metrics theo phạm vi tương ứng nếu nguồn hỗ trợ.

## 18. Retention là ràng buộc phục hồi cần đọc theo chính sách

Consumer lag gần thời gian dữ liệu còn được giữ là dấu hiệu rủi ro cần xem sớm. Nhưng retention có thể phụ thuộc thời gian, kích thước, cleanup policy, segment và loại dữ liệu; không chỉ một con số “giữ bảy ngày”.

Với topic compacted, offset gap và dữ liệu còn tồn tại có đặc tính khác log chỉ xóa theo thời gian. Consumer không bắt kịp có thể cần kế hoạch phục hồi phù hợp contract; không mặc định mọi offset cũ luôn còn đọc được.

Kiểm tra config có hiệu lực ở topic và các giá trị kế thừa liên quan. Một thay đổi retention không tạo lại record đã bị xóa. Một monitor ước lượng đang gần retention giúp ưu tiên, không bảo đảm số phút còn lại chính xác cho mọi partition.

Datadog có template về consumer lag, incoming rate và replication/partition health. Chọn ngưỡng theo mục tiêu độ tươi, thời gian phản ứng và chính sách dữ liệu của pipeline. [Datadog: Kafka monitors and automation](https://docs.datadoghq.com/data_streams/kafka/monitors_and_automation/).

## 19. Message inspection là quyền đọc dữ liệu riêng

Kafka Console có khả năng đọc message theo partition/offset khi được bật và cấp quyền phù hợp; nó không phải điều kiện bắt buộc để xem monitoring. Remote Configuration, Agent ACL và quyền người dùng Datadog cần được đáp ứng theo action. [Datadog: Enable Kafka actions](https://docs.datadoghq.com/data_streams/kafka/setup/#enable-kafka-actions).

Message có thể chứa dữ liệu nghiệp vụ nhạy cảm. Ưu tiên schema/metadata và lỗi đã được giảm dữ liệu trước, chỉ xem payload khi có mục đích cùng phạm vi được phép. Không đính kèm payload thật vào chat/ticket ngoài quy định để minh họa lỗi serializer.

Khi kiểm tra record, ghi cluster, topic, partition, offset và thời điểm. Offset một mình không xác định duy nhất record xuyên nhiều partition/topic. Record mẫu cũng không đại diện toàn topic.

Đừng suy message inspection là thao tác consume của group nghiệp vụ hoặc rằng nó tự thay commit của group đó. Đọc semantics action hiện hành và bảo toàn group/offset trong mọi bài thử; không dùng một công cụ consumer tạm tùy ý để “xem nhanh” nếu nó có thể tác động tiến độ nhóm thật.

## 20. Quyền quan sát và quyền quản lý topic cần tách

Tài liệu hiện hành của Kafka Console có các action đọc message, tạo topic và xóa topic với ACL/quyền bổ sung. Không mô tả Console như công cụ vĩnh viễn chỉ đọc, cũng không cấp tất cả action chỉ để hoàn tất monitoring.

Một principal giám sát và một người xem metrics có thể có phạm vi khác. API key/Agent dùng chạy action ở cluster, trong khi người dùng Datadog cần quyền tương ứng để yêu cầu action. Review cả hai phía, không chỉ role ở UI.

Bài học tập trung đọc quan hệ nên không cần tạo/xóa topic hay reset offset để nghiệm thu. Nếu bài tập riêng yêu cầu thay đổi, chuẩn bị đích lab cụ thể, nội dung thay đổi và cách xác nhận hậu quả trước.

Một workflow tự động khi lag cao cũng là hành động khác quan sát. Không tự động tăng partition, xóa consumer state hoặc bỏ message từ một ngưỡng đơn lẻ nếu chưa có thiết kế và quyền rõ cho thao tác ấy.

## 21. Nối Console với DSM, APM, logs và hạ tầng

Kafka Console giúp chọn tài nguyên, còn DSM cho đường dữ liệu theo instrumentation. APM có thể cho thời gian xử lý/downstream của một số message; logs xác nhận deserialize, retry, commit hoặc kết quả nghiệp vụ; hạ tầng giải thích tài nguyên.

Giữ cùng identity/time khi chuyển: cluster/topic/group, service/version, pod/host và partition nếu nguồn có. Metric broker tổng có thể bao gồm nhiều service; trace một consumer không đại diện mọi group đọc cùng topic.

Một trace dài trong consumer có thể do database downstream, không phải đợi Kafka. Một broker metric đến trễ cần được đọc với thời gian của dữ liệu chứ không chỉ lúc xuất hiện trên UI. Không gộp các độ trễ thành một số nếu ranh giới khác nhau.

Schema Tracking của DSM còn có phạm vi hỗ trợ riêng theo ngôn ngữ/format. Có schema registry metadata trong Console và có schema được quan sát ở service là hai nguồn liên quan nhưng không nên tự coi luôn đầy đủ như nhau. [Datadog: Schema Tracking](https://docs.datadoghq.com/data_streams/schema_tracking/).

## 22. Thực hành đọc quan hệ trong lab

Chuẩn bị cluster/topic lab hoặc dữ liệu minh họa nếu chưa có quyền cluster. Có Console/integration đã được người phụ trách cấu hình, producer/consumer dùng dữ liệu giả và hạn mức rõ. Không thực hiện action quản lý trên cluster thật trong bài tập đọc dữ liệu.

### Bước 1: Ghi bản đồ thực thể

Điền cluster, topic, partition count, replication factor, broker placement được quan sát, producer service và từng consumer group. Ghi key/value format, registry/subject nếu có và version app.

### Bước 2: Kiểm tra đường cơ sở

Gửi số message nhỏ trong lab, xem incoming/consume/lag và trạng thái partition. Ghi nguồn metric và đơn vị. Đừng yêu cầu mọi count bằng nhau nếu có batch, fan-out, filter hoặc retry theo hợp đồng.

### Bước 3: Đọc schema và config

Mở metadata được phép; xác nhận key/value, version và thời điểm thu. So với contract ứng dụng và schema dùng thực. Nếu dữ liệu schema chưa có, ghi thiếu nguồn thay vì suy topic không có cấu trúc.

### Bước 4: Tìm owner và dữ liệu ứng dụng

Từ topic chuyển tới producer/consumer đã nhận diện, kiểm tra owner và log/trace đại diện. Xác nhận service/group mapping và version bằng cấu hình/dữ liệu thật của lab.

### Bước 5: Phân tích một tình huống giả định

Chọn một trong ba mẫu: schema lỗi ở một group, broker chung ảnh hưởng nhiều topic hoặc lag lệch một partition. Viết bằng chứng cần có và phản chứng, không cần gây hỏng cluster để hoàn thành bài.

### Bước 6: Kết thúc

Dừng producer thử và debug bổ sung; giữ dữ liệu theo quy trình lab. Không purge topic hoặc reset group để làm biểu đồ trở về zero. Bàn giao bảng định danh, kết quả và phần chưa có dữ liệu.

## 23. Mẫu điều tra xuyên topic–broker–schema–service

```text
Phạm vi:
  Cluster ID/name, environment, thời gian và múi giờ:
  Topic, partition và consumer group:

Kafka:
  Throughput/lag và định nghĩa đơn vị:
  Leader/replica/broker liên quan tại thời điểm ấy:
  Replication/partition health và config hiệu lực:

Dữ liệu:
  Key/value format, registry, subject, schema ID/version:
  Record reference được phép xem nếu cần:
  Config/schema change và mốc có hiệu lực:

Ứng dụng:
  Producer/consumer service, app version và owner:
  Logs/traces, deserialize/processing/commit evidence:
  Trạng thái nghiệp vụ và phần chưa xác nhận:

Kết luận:
  Điều đã biết, giả thuyết, phản chứng và nguồn thiếu:
  Bước kiểm chứng tiếp, người phụ trách và phạm vi quyền:
```

Đọc Kafka Console hiệu quả là giữ được quan hệ nhiều-nhiều: topic chia thành partition, partition có replica trên broker, schema/serialization mô tả dữ liệu và service thực thi nghiệp vụ qua các client/group. Khi đi từ triệu chứng sang đúng thực thể và nguồn bằng chứng, có thể phân biệt sự cố hạ tầng Kafka, hợp đồng dữ liệu và xử lý ứng dụng mà không dùng một chỉ số lag để giải thích mọi vấn đề.
