# Phân biệt change stream, CDC, stream sự kiện và thông báo không lưu bền

Giả sử một nền tảng học tập Java lưu khóa học trong MongoDB, dùng Redis cho cache, Cassandra để ghi dữ liệu theo khóa, Neo4j để truy vấn quan hệ và Elasticsearch/OpenSearch để tìm kiếm. Khi khóa học đổi tiêu đề từ **“Java cơ bản”** thành **“Java và bảo mật”**, hệ thống muốn **xóa cache**, **cập nhật chỉ mục tìm kiếm**, **gửi tín hiệu tới dịch vụ gợi ý**, đồng thời có thể cần **phát lại các thay đổi** sau một giờ hệ thống tìm kiếm bị ngừng.

Có nhiều cơ chế nghe giống nhau: **change stream**, **change data capture (CDC)**, **event stream** và **thông báo không lưu bền** như Redis Pub/Sub. Nhưng chúng không đồng nghĩa:

- Một **change stream** là một API/luồng quan sát thay đổi của nguồn dữ liệu, ví dụ **MongoDB Change Streams**. Nó có thể sử dụng dữ liệu thay đổi được ghi trong log nội bộ database, nhưng không tự thay thế một hàng đợi lưu bền cho mọi consumer.
- **CDC** là nhóm kỹ thuật thu nhận những thay đổi đã xảy ra trong datastore, chẳng hạn đọc oplog/WAL/binlog hoặc sử dụng native change stream. CDC có thể tạo ra record thay đổi **trước/sau**, không nhất thiết là một **business event** có ý nghĩa nghiệp vụ.
- Một **stream sự kiện (event stream)** biểu diễn các sự kiện được phát và tiêu thụ theo thời gian. Khi chạy trên **durable log/broker** có chính sách retention, offsets và cơ chế replay, consumer có thể đọc lại trong cửa sổ lưu giữ. Nhưng không phải stream nào cũng lưu bền.
- Một **thông báo không lưu bền (ephemeral notification)** thường chỉ đẩy tới subscriber **đang kết nối tại thời điểm phát**. Nếu consumer offline, thông báo có thể mất và không có log lịch sử để đọc lại.

**Điểm mấu chốt: nguồn phát hiện thay đổi và khả năng lưu bền của kênh phân phối là hai trục khác nhau.** CDC có thể được xuất vào Kafka, Redis Streams hoặc một transport khác; một business event có thể được ghi vào outbox rồi xuất ra durable broker; hoặc một thay đổi chỉ được báo bằng Pub/Sub để cập nhật UI thời gian thực. Cần xác định rõ **điều gì tuyệt đối không được mất** và **khả năng khôi phục từ thời điểm nào** trước khi chọn công nghệ.

Bài thuộc chương **Thay đổi và đồng bộ** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong bối cảnh ứng dụng Java truy cập NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j, bài giải thích cơ chế bắt thay đổi, lưu trữ và phân phối sự kiện, bảo đảm khi retry/consumer offline, cập nhật search/cache/read model, xử lý xóa, giao dịch, tính nhất quán và vận hành.

Sau bài này, bạn có thể:

- Phân biệt **thay đổi dữ liệu cấp lưu trữ**, **business/domain event**, **delivery message** và **notification**.
- Xác định vai trò và giới hạn của MongoDB Change Streams, CDC connectors, Kafka-style durable logs, Redis Streams và Redis Pub/Sub.
- Giải thích **retention, checkpoint, offset, resume token, ack, pending entries, replay, ordering scope, at-most-once và at-least-once**.
- Nhận biết “đã ghi primary database” khác với “event đã được phát”, “consumer đã xử lý” và “read model đã cập nhật”.
- Thiết kế **transactional outbox**, initial snapshot + catch-up, idempotency, event versioning, delete/tombstone và reconciliation.
- Viết Java adapter mẫu cho MongoDB Change Streams và Redis Pub/Sub/Streams, đồng thời kiểm tra các giới hạn trước production.
- Xây quy trình phục hồi và test mất kết nối/consumer crash/replay phù hợp với SLO đồng bộ.

## 1. Một thay đổi có thể đi qua bốn lớp khác nhau

Hãy phân biệt:

~~~text
Nguồn sự thật
  MongoDB Course đổi title, revision 18
       |
       v
Phát hiện thay đổi
  MongoDB Change Stream hoặc CDC connector
       |
       v
Đóng gói và phân phối
  Kafka topic / Redis Stream / outbox relay
       |
       v
Consumer nghiệp vụ
  Search indexer / cache invalidator / recommendation projector
       |
       v
Read models và các side effects
  Elasticsearch index / Redis cache / giao diện
~~~

**Không phải mọi hệ thống phải có đủ bốn lớp.** Một cache invalidation nhẹ có thể đi trực tiếp từ service sang Redis Pub/Sub. Một ứng dụng đơn giản có thể đọc MongoDB Change Stream trực tiếp rồi cập nhật Elasticsearch. Nhưng khi cần **không mất event, nhiều consumer độc lập, phát lại nhiều ngày và khôi phục có kiểm toán**, hệ thống thường cần thêm một **durable event log/outbox** hoặc cơ chế lưu bền có bảo đảm tương đương.

### 1.1. Phân biệt trạng thái nghiệp vụ và thông tin thay đổi

Ví dụ source:

~~~json
{
  "tenantId": "org-42",
  "courseId": "course-100",
  "title": "Java và bảo mật",
  "status": "PUBLISHED",
  "revision": 18
}
~~~

Một **CDC/change-stream record** có thể nói:

~~~json
{
  "operationType": "update",
  "documentKey": {
    "_id": "source-mongo-id"
  },
  "updateDescription": {
    "updatedFields": {
      "title": "Java và bảo mật",
      "revision": 18
    },
    "removedFields": []
  }
}
~~~

Đây là **payload giản lược minh họa** theo ý nghĩa MongoDB change event; event thật có metadata như **_id resume token**, namespace, clusterTime và các trường phụ thuộc operation/options/version. CDC record diễn tả **điều gì đã đổi trong database**.

Một **domain event** được ứng dụng thiết kế có thể là:

~~~json
{
  "eventId": "evt-9001",
  "eventType": "CoursePublished",
  "eventVersion": 1,
  "tenantId": "org-42",
  "courseId": "course-100",
  "aggregateRevision": 18,
  "occurredAt": "2026-11-29T09:00:00Z"
}
~~~

Domain event diễn đạt **sự kiện có ý nghĩa trong ngôn ngữ nghiệp vụ**, không chỉ “field status đã đổi”. Một UPDATE nhiều field có thể liên quan một hành động nghiệp vụ, nhưng **không phải mọi UPDATE đều là event domain**, và một business event có thể đòi thêm ngữ cảnh không nằm trong row change.

### 1.2. Nguồn sự thật và consumer phải có ranh giới rõ

Trong hệ thống này:

| Thành phần | Vai trò | Độ nhất quán điển hình |
| --- | --- | --- |
| MongoDB Course aggregate | Nguồn có thẩm quyền về khóa học | Theo read/write/transaction semantics được chọn |
| Redis cache | Bản sao để đọc nhanh | Có thể stale, TTL/invalidation |
| Elasticsearch/OpenSearch | Search projection | Eventual consistency do lag/refresh |
| Neo4j graph projection | Quan hệ dẫn xuất nếu được đồng bộ | Có thể trễ theo event |
| Kafka/Redis Streams | Vận chuyển/lưu sự kiện | Phụ thuộc acks, retention, durability/replication config |
| Redis Pub/Sub | Thông báo thời gian thực | Mất khi subscriber không nghe, không replay lịch sử |

Một event vừa phát **không đồng nghĩa search index đã cập nhật**, và search hit mới xuất hiện **không chứng minh quyền/trạng thái hiện hành**. Các endpoint cấp quyền, thanh toán hoặc tải nội dung vẫn phải kiểm tra nguồn có thẩm quyền.

## 2. Bảng so sánh bốn khái niệm

| Câu hỏi | Change stream | CDC | Durable event stream | Ephemeral notification |
| --- | --- | --- | --- | --- |
| Bản chất | API/luồng quan sát thay đổi nguồn | Kỹ thuật thu thay đổi từ dữ liệu/log | Luồng record có lưu giữ/offset/replay | Tín hiệu gửi cho listeners hiện tại |
| Phần dữ liệu chính | Insert/update/delete và metadata | Row/document changes, snapshot/log positions | Business events hoặc change records | ID, hint, invalidation signal |
| Nguồn tạo | Native DB API | Log-based, trigger, native API, polling tùy hệ | Application/outbox/CDC connector/producer | Producer gửi trực tiếp |
| Lưu bền sau phát | Theo log của nguồn, retention hữu hạn | **Không tự bảo đảm**, tùy sink | Có khi broker/storage cấu hình durability phù hợp | Thường **không** |
| Đọc lại sau offline | Chỉ trong cửa sổ resume/log còn hợp lệ | Tùy source/checkpoint/sink | Theo retention, offsets và quyền | Không có lịch sử để replay |
| Delivery semantics | Tùy cursor/token và xử lý consumer | Tùy connector và checkpoint | Tùy broker/consumer ack/commit | Thường best-effort/at-most-once |
| Ordering | Tùy source và topology | Tùy partition/log connector | Thường theo partition/key, không global | Thời gian nhận không là global order |
| Xử lý gap dài | Snapshot/reconcile khi log hết hạn | Bootstrap hoặc resnapshot | Retention/replay hoặc resnapshot | Không khôi phục từ kênh này |
| Ví dụ | MongoDB Change Streams | Debezium từ DB log, Mongo change capture | Kafka topic, Redis Stream theo cấu hình phù hợp | Redis Pub/Sub, WebSocket notification không có replay |
| Use case | Đồng bộ gần nguồn, audit/change feed | Tạo pipeline thay đổi dữ liệu | Nhiều consumers, replay, projection | Thông báo UI, invalidate cache có repair |

**Đây không phải bốn loại công nghệ loại trừ nhau.** MongoDB Change Streams là một API có thể được dùng như **nguồn CDC**. CDC connector có thể **publish vào durable event stream**. Một consumer durable event stream lại có thể gửi Redis Pub/Sub để báo UI “dữ liệu mới, hãy fetch lại”.

### 2.1. Ba trục thiết kế nên hỏi độc lập

1. **Nguồn gốc**: thay đổi được bắt từ database log, từ outbox được ghi trong transaction, hay application chủ động phát domain event?
2. **Lưu giữ và replay**: dữ liệu được lưu bền ở đâu, bao lâu, ai giữ checkpoint, consumer offline có đọc lại được không?
3. **Ngữ nghĩa và hậu quả**: record là diff dữ liệu, business event, command, hay chỉ thông báo gợi ý; mất/nhận trùng/đảo thứ tự có gây sai nghiệp vụ không?

Ví dụ “làm mới danh sách khóa học trên browser” có thể chấp nhận mất một notification vì trang sẽ refresh lại. Nhưng “đồng bộ sự kiện CourseRevoked để gỡ nội dung khỏi search index” có thể cần replay và xác nhận mạnh hơn; chỉ dùng Pub/Sub ephemeral là một rủi ro về quyền truy cập.

## 3. Change stream: nhìn thấy thay đổi từ database

**MongoDB Change Streams** là native API để theo dõi những biến đổi dữ liệu được MongoDB ghi nhận, thông qua aggregate **$changeStream** và các driver watch methods. Trong mô hình triển khai phổ biến, change streams dựa trên log replication của MongoDB và yêu cầu **replica set hoặc sharded cluster** với cấu hình/phiên bản phù hợp.

Một event thông thường có thể mang:

- **Operation type**: insert, update, replace, delete, invalidate và các loại khác tùy server version.
- **Document key**: khóa xác định document nguồn.
- **Namespace**: database/collection tương ứng.
- **Cluster time** và metadata phục vụ quan sát thứ tự theo semantics nguồn.
- **Resume token**: giá trị opaque trong trường **_id** của change stream event.
- **Full document** nếu cấu hình cho phép/được hỗ trợ, với caveat về thời điểm truy vấn.
- **Update description**: những trường được sửa/xóa theo sự kiện update.

Điều quan trọng: **change stream không phải một Kafka topic**. Consumer không thể mặc định quay lại một sự kiện bất kỳ sau nhiều tháng chỉ từ resume token. Khi oplog/log dữ liệu cần resume không còn hoặc stream bị invalidated, việc tiếp tục từ token có thể thất bại; cần **rebuild/snapshot/reconciliation**.

### 3.1. Resume token là vị trí kỹ thuật, không phải business ID

Resume token giúp driver/server xác định chỗ tiếp tục theo API. Nhưng:

- Nó là **opaque**: không tự parse rồi suy business revision, epoch hay tenant.
- Không tự bảo đảm tồn tại mãi mãi; bị giới hạn bởi log retention/stream validity.
- Không nên lưu chung với eventId như thể chúng có cùng định danh/ngữ nghĩa.
- Lưu checkpoint trước khi consumer side effect thành công có thể làm mất dữ liệu khi process crash.
- Lưu checkpoint sau side effect thành công có thể dẫn tới **at-least-once** (xử lý trùng nếu crash trước checkpoint).
- Nếu consumer xử lý nhiều event song song, phải bảo vệ thứ tự/checkpoint theo **contiguous progress**, không chỉ checkpoint event hoàn thành nhanh nhất.

### 3.2. Một native change stream có cần broker ở giữa không?

Không bắt buộc. Worker có thể xem MongoDB change stream trực tiếp và cập nhật Redis/Elasticsearch. Nhưng nếu nhiều consumer cần replay độc lập hoặc consumer down lâu hơn oplog window, một durable broker/outbox thường hợp lý hơn. **Một change stream không đồng nghĩa log CDC lịch sử vô hạn và không thay thế bảo đảm của một broker lưu bền.**

## 4. CDC: kỹ thuật bắt thay đổi, không phải đồng nghĩa với business event

**Change Data Capture (CDC)** là một khái niệm rộng: thu nhận insert/update/delete từ hệ lưu trữ để đưa sang một nơi khác. Các hướng thường thấy:

| Cách CDC | Ưu điểm | Hạn chế/tradeoff |
| --- | --- | --- |
| **Log-based CDC** | Đọc thay đổi đã commit từ WAL/binlog/oplog theo khả năng nguồn, tránh scan mọi bản ghi | Retention, quyền đọc log, schema evolution, checkpoint và recovery |
| **Native change stream** | API chính thức từ DB, driver tích hợp | Phụ thuộc version, oplog/change history, invalidation, options |
| **Trigger-based** | Có thể ghi record khi bảng/document thay đổi | Tăng overhead đường ghi, phụ thuộc DB trigger support |
| **Polling theo updatedAt/version** | Dễ triển khai khi DB không có change feed tốt | Có thể bỏ sót xóa, timestamp trùng, scan lớn, race |
| **Application transactional outbox** | Chủ động chọn event nghiệp vụ, gắn chặt với transaction nguồn nếu được hỗ trợ | Phải vận hành relay, outbox cleanup, dedup và schema |

**Không mọi datastore trong module hỗ trợ mọi phương án.** MongoDB Change Streams là ví dụ native, một số phiên bản/tính năng Cassandra có cơ chế CDC với quy trình tiêu thụ/retention khác; DynamoDB Streams cung cấp stream thay đổi theo chính sách lưu giữ và API riêng; Neo4j CDC có tính năng và giới hạn phụ thuộc phiên bản/edition. Không lấy API MongoDB watch áp nguyên vẹn cho Cassandra hoặc Neo4j.

### 4.1. CDC record là thay đổi vật lý/logical tùy connector

Một update dữ liệu có thể được biểu diễn là:

~~~json
{
  "source": "courses",
  "op": "u",
  "before": {
    "courseId": "course-100",
    "status": "DRAFT"
  },
  "after": {
    "courseId": "course-100",
    "status": "PUBLISHED"
  }
}
~~~

Đây là **envelope khái niệm** để phân biệt before/after, không phải payload có thể dùng ngay cho mọi Debezium connector hoặc source. Có những connector chỉ cung cấp key và modified fields; **before image/full document** còn phụ thuộc nguồn, cấu hình, snapshot, update semantics và retention.

Từ CDC **status DRAFT → PUBLISHED**, ứng dụng có thể suy ra business event CoursePublished, nhưng không nên suy bừa từ mỗi thao tác vật lý. Một update được chạy để sửa dữ liệu lỗi, migration, retry hoặc một workflow phát lại có thể mang ngữ nghĩa khác. Nếu domain consumer cần sự kiện nghiệp vụ chính xác, **application outbox/domain event thường biểu diễn ý định rõ hơn raw CDC**.

### 4.2. CDC có tính đến trạng thái ban đầu không?

Không mặc định. Nếu connector bắt đầu lúc 10:00, dữ liệu đã tồn tại từ hôm trước **không tự xuất hiện như thay đổi mới**, trừ khi pipeline có **initial snapshot/backfill** hoặc connector phát snapshot records theo cấu hình. Một projection mới thường cần:

~~~text
1. Chụp snapshot/backfill ở điểm nguồn xác định.
2. Ghi nhận log position/resume point tương ứng.
3. Tiếp nhận/catch up các thay đổi xảy ra lúc backfill.
4. Giải quyết event đến sai thứ tự và delete trong backfill.
5. Đối soát projection và chuyển hướng đọc.
~~~

**Snapshot + live stream không đơn giản là đọc lần lượt hai tập rồi nối vào nhau.** Nếu source thay đổi ngay giữa việc đọc snapshot và bật stream, có thể có gap hoặc duplicate. Cần dùng khả năng **consistent snapshot + log position** của connector/DB, hoặc một giao thức watermark/version/reconciliation được kiểm chứng.

## 5. Durable event stream: lưu sự kiện để nhiều consumer tự theo dõi tiến độ

Khi có yêu cầu **consumer được phép ngừng trong một khoảng thời gian rồi đọc lại**, cần một kênh có log/bộ nhớ lưu giữ phù hợp. Kafka là ví dụ điển hình của **append-only event log** phân vùng; Redis Streams cũng cung cấp lưu entries, IDs và consumer groups trong Redis, nhưng độ bền phụ thuộc cấu hình persistence/replication/failover và retention/trimming.

Một record trong Kafka topic có thể có:

~~~text
topic:    course-events
key:      org-42/course-100
value:    {"eventId":"evt-9001","type":"CoursePublished",...}
partition: 3
offset:    50981
~~~

Đây là ví dụ khái niệm: topic, partition và offset là metadata của broker; **eventId/aggregateRevision** do ứng dụng định nghĩa. Số partition không phải số thứ tự nghiệp vụ xuyên toàn hệ. Trong Kafka, consumer group có thể theo dõi vị trí đọc; sự kiện được lưu theo retention/compaction cho tới khi bị xóa khỏi log theo chính sách. **Commit offset không xóa record ra khỏi Kafka topic**, cũng không chứng minh side effect ở Elasticsearch đã hoàn tất nếu code commit sai thời điểm.

### 5.1. Consumer độc lập và phát lại

~~~mermaid
flowchart LR
    A["Outbox / CDC producer"] --> B["Durable topic: course-events"]
    B --> C["Consumer group Search"]
    B --> D["Consumer group Analytics"]
    B --> E["Consumer group Graph"]
    C --> F["Search index"]
    D --> G["Metrics / reports"]
    E --> H["Neo4j projection"]
~~~

Mỗi group có vị trí tiêu thụ riêng theo cơ chế của broker. Worker Search có thể down rồi bắt kịp trong cửa sổ lưu giữ, trong khi Analytics vẫn hoạt động. Khi thêm một consumer mới, **khả năng replay từ đầu** chỉ đúng nếu log còn các events cần thiết theo retention/compaction policy; nếu không, phải dùng snapshot/backfill.

### 5.2. Event stream không đồng nghĩa nghiệp vụ exactly-once

Các mô hình delivery thường gặp:

| Mô hình | Ý nghĩa ở ranh giới cụ thể | Rủi ro |
| --- | --- | --- |
| **At-most-once** | Có thể nhận một lần hoặc không nhận, thường không retry khi mất | Mất event |
| **At-least-once** | Có retry/replay đến khi xử lý theo chính sách; cùng event có thể được nhận nhiều lần | Duplicate side effects |
| **Exactly-once** trong phạm vi hỗ trợ | Bảo đảm ở ranh giới và giao thức xác định, ví dụ giao dịch đọc/ghi log của một broker | Không tự bảo đảm transaction với mọi database bên ngoài |

**Kafka có các cơ chế idempotent producer và transactions**, nhưng điều đó **không tạo atomicity tự động giữa Kafka consumer offset và MongoDB/Elasticsearch/Redis write**. Nếu một consumer cập nhật search index xong rồi crash trước khi commit offset, event có thể xuất hiện lại. Đây là **đường xử lý at-least-once**, cần deterministic ID và idempotent/version-aware processing.

### 5.3. Ordering chỉ có phạm vi

Một topic partition thường có thứ tự append theo offset, nhưng:

- Không có **total order** được bảo đảm xuyên mọi partitions.
- Hai aggregates khác key có thể được xử lý song song khác thứ tự.
- Một aggregate đổi partition do key khác/partitioner thay có thể mất kỳ vọng ordering cũ.
- Consumer dùng async worker pool có thể **hoàn thành** các events khác thứ tự dù đã **nhận** theo thứ tự.
- Retried events có thể tới sau một version mới hơn.

Khi đồng bộ một Course aggregate, thường chọn partition key ổn định như **tenantId + courseId** để giữ thứ tự liên quan trong một partition, đồng thời sử dụng **aggregateRevision tăng đơn điệu** ở nguồn để chống race/replay. Nếu throughput lớn, thiết kế phân phối hot keys cẩn thận.

## 6. Redis Pub/Sub: tín hiệu tức thời, không phải kho lịch sử

**Redis Pub/Sub** phát message đến những subscriber đang đăng ký channel. Đây là công cụ hữu ích cho thông báo ngắn, chẳng hạn “khóa course-100 đã thay đổi, hãy fetch lại” hoặc “đẩy sự kiện UI tới một connection hiện có”.

~~~text
Publisher:
  PUBLISH course.changed "org-42/course-100"

Subscriber A: đang kết nối => nhận (nếu đường truyền bình thường).
Subscriber B: mất kết nối    => không có lịch sử để đọc lại.
Subscriber C: subscribe sau => không được phát lại message cũ.
~~~

Trong Redis Pub/Sub thông thường, **không có persisted message ID, consumer group pending list hay offset cho replay**. Người gửi thấy số lượng subscribers trong kết quả PUBLISH (tùy lệnh/topology) **không chứng minh các subscriber đã xử lý thành công**. Đây là cơ chế phân phối best-effort/at-most-once theo ngữ cảnh hoạt động, không nên là nguồn duy nhất để thực hiện một side effect bắt buộc.

### 6.1. Khi nào Pub/Sub phù hợp?

| Use case | Có thể dùng Redis Pub/Sub? | Vì sao |
| --- | --- | --- |
| Báo UI “có khóa học mới” | Có | User có thể refresh/fetch hiện trạng |
| Cache invalidation có TTL/repair | Có, nếu chấp nhận stale window | Mất thông báo được sửa nhờ TTL/reconcile |
| Tín hiệu đánh thức background worker | Có, nếu worker vẫn có durable queue để đọc | Message chỉ là hint, không phải nguồn sự thật |
| Ghi nhận thanh toán bắt buộc | Không nên làm kênh duy nhất | Subscriber offline có thể mất message |
| Đồng bộ xóa dữ liệu nhạy cảm bắt buộc | Không nên làm kênh duy nhất | Không replay khi consumer down |
| Rebuild toàn bộ search index từ lịch sử | Không | Không có log events |

**Thông báo không lưu bền có thể được dùng bổ sung cho durable event stream**: worker lưu sự kiện vào broker/outbox, rồi Pub/Sub chỉ gửi “có event mới” để UI/worker wake up. Nếu mất hint, worker vẫn đọc từ durable store theo lịch/checkpoint.

### 6.2. Phân biệt WebSocket/SSE với nơi lưu sự kiện

**WebSocket và Server-Sent Events (SSE)** là phương tiện giao tiếp client/server. Chúng không tự có event history bền vững. SSE có trường **id** và browser có thể gửi **Last-Event-ID**, nhưng khả năng resume thực sự phụ thuộc **server có lưu event theo ID và còn khả năng replay hay không**. Nếu backend chỉ forward Redis Pub/Sub, Last-Event-ID không thể hồi sinh thông báo đã mất.

## 7. Redis Streams: có entry IDs, consumer groups và ACK

**Redis Streams** khác **Redis Pub/Sub** ở khả năng lưu các entries vào một stream key, cung cấp stream IDs và các lệnh như **XADD, XREAD, XREADGROUP, XACK, XPENDING, XCLAIM/XAUTOCLAIM** tùy phiên bản. Redis Streams có thể là một kênh sự kiện cần consumer phục hồi, nhưng phải thiết kế **persistence, retention, pending entries, failover và trimming**.

~~~text
XADD course-events * eventId evt-9001 type CoursePublished courseId course-100
XGROUP CREATE course-events search-group 0 MKSTREAM
XREADGROUP GROUP search-group worker-1 COUNT 10 STREAMS course-events >
... worker xử lý projection ...
XACK course-events search-group <entry-id>
~~~

Đây là **chuỗi lệnh minh họa** chứ không phải một transaction xuyên database và Redis. XREADGROUP với **>** nhận các entries mới chưa được giao cho group theo semantics consumer groups; một message đã giao nhưng chưa ACK nằm trong **Pending Entries List (PEL)** và cần recovery. **XACK** đánh dấu đã xử lý trong nhóm, không xóa entry khỏi stream. Nếu stream được trim/delete trước khi xử lý, lịch sử có thể mất ngay cả khi có consumer groups.

### 7.1. Redis Streams không phải Kafka theo một đổi tên

| Điểm | Redis Streams | Kafka-style durable topic |
| --- | --- | --- |
| Định danh | Redis Stream ID (thường ms-sequence) | Topic-partition-offset |
| Consumer group | Có, pending/ack/reclaim | Có, assignment/committed offsets |
| Lưu trữ | Redis memory + persistence theo config | Broker log storage/retention/replication config |
| Replay | Đọc stream ID/consumer group semantics khi entry còn | Seek/reset offsets khi records còn |
| Xóa lịch sử | XTRIM/MAXLEN/MINID/DEL tùy thao tác | Retention/compaction/delete policy |
| Failover/durability | Phụ thuộc AOF/RDB, replication, acknowledgement/failover | Phụ thuộc acks/replication/min ISR/retention và vận hành |
| Phân vùng/thứ tự | Theo stream key/entry IDs | Theo partition/key |

Đây là so sánh **tính năng và mô hình**, không khẳng định một cấu hình Redis Streams đạt độ bền ngang mọi cấu hình Kafka. Muốn dùng Redis Streams cho event nghiệp vụ quan trọng, phải xem xét **độ bền của Redis write**, chính sách AOF fsync/RDB, failover, eviction/memory policy và khả năng phục hồi khi crash. Không đánh đồng **XADD trả thành công** với một transaction bền vững xuyên hệ.

### 7.2. Các trạng thái sau khi tiêu thụ

~~~mermaid
flowchart TD
    A["XADD: entry trong stream"] --> B["XREADGROUP: giao cho consumer"]
    B --> C["Pending entry (chưa ACK)"]
    C --> D{"Xử lý thành công?"}
    D -- "Có" --> E["XACK"]
    D -- "Crash / timeout" --> F["Pending giữ lại nếu entry còn"]
    F --> G["Consumer khác claim theo chính sách"]
    G --> D
~~~

Worker crash sau khi cập nhật Elasticsearch nhưng trước **XACK** → message còn pending và có thể được xử lý lại. Do đó cần **idempotent consumer**. Ngược lại, **XACK trước khi cập nhật thành công** → worker có thể bỏ lỡ side effect khi crash.

**Pending entries không tự được xử lý lại chỉ bằng cách luôn XREADGROUP với >.** Cần quy trình đọc PEL/reclaim, ví dụ XPENDING và XAUTOCLAIM phù hợp Redis version, xác định idle threshold, giới hạn số lần retry, DLQ/poison message policy và ownership.

## 8. Không lưu bền, lưu bền ở đâu và lâu bao lâu?

Đặt câu hỏi **“dữ liệu event tồn tại sau crash của thành phần nào?”** cụ thể hơn “nền tảng này có durable không”.

| Sự cố | MongoDB Change Stream | Kafka-style topic | Redis Stream | Redis Pub/Sub |
| --- | --- | --- | --- | --- |
| Consumer process restart | Có thể resume nếu token/log còn hợp lệ | Có thể đọc từ offset khi log còn | Có thể đọc từ ID/PEL nếu entries còn | Mất messages khi offline |
| Consumer down lâu | Resume có thể thất bại khi oplog trôi | Phụ thuộc retention/log compaction | Phụ thuộc trim/persistence | Không replay |
| Broker/database crash | Phụ thuộc durability/replica/transaction nguồn | Phụ thuộc acks, replication, storage config | Phụ thuộc AOF/RDB/replica/failover | Không có lịch sử |
| Consumer nhận trùng | Có thể khi checkpoint sau side effect | Có thể khi commit offset sau side effect | Có thể sau crash trước XACK | Có thể không replay; không có dedup mặc định |
| Đọc toàn bộ lịch sử nhiều tháng | Không bảo đảm | Khi retention phù hợp hoặc archive | Khi retention/storage phù hợp | Không |

**At-least-once không có nghĩa “không bao giờ mất event” trong mọi sự cố.** Nó chỉ là một bảo đảm ở ranh giới xác định và phụ thuộc record đã được lưu đúng, retention còn, offset/checkpoint không sai, broker còn hoạt động và recovery được vận hành. Khi consumer offline lâu hơn nguồn lưu giữ, phải có cách **snapshot/reconciliation**.

### 8.1. Ack, commit, checkpoint và resume khác nhau

- **Ack**: consumer xác nhận một message với broker/group, ví dụ XACK.
- **Commit offset**: consumer lưu một vị trí tiến độ trong một log phân vùng.
- **Checkpoint**: ứng dụng/connector ghi một mốc xử lý bền vững, ví dụ resume token.
- **Resume**: thử tiếp tục từ mốc đã lưu trong phạm vi hỗ trợ.

Các hành động này **không tự chứng minh side effect đã bền vững**, trừ khi quy trình đã bảo đảm đúng thứ tự/transaction boundary. Với consumer đồng bộ search index, checkpoint chỉ sau khi write/commit side effect theo contract; với xử lý nhiều sự kiện song song, checkpoint theo **contiguous processed position** để không vượt những event cũ còn lỗi.

## 9. Java và MongoDB Change Streams: đọc thay đổi từ nguồn

Trong một ứng dụng Java có MongoDB replica set, một worker có thể theo dõi một collection bằng **watch()**. Có synchronous và Reactive Streams MongoDB drivers. Cùng tên method nhưng kiểu trả về/execution semantics khác nhau.

### 9.1. Synchronous MongoDB Java Driver: cursor có thể chặn thread

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoChangeStreamCursor;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.Document;

public final class SyncCourseChangeReader {
    private final MongoCollection<Document> collection;

    public SyncCourseChangeReader(
            MongoCollection<Document> collection) {
        this.collection = collection;
    }

    public void loop() {
        try (MongoChangeStreamCursor<ChangeStreamDocument<Document>>
                 cursor = collection.watch().cursor()) {
            while (cursor.hasNext()) {
                ChangeStreamDocument<Document> event =
                    cursor.next();
                // Không chỉ log rồi bỏ event:
                processOne(event);
            }
        }
    }

    private void processOne(
            ChangeStreamDocument<Document> event) {
        // Adapter ứng dụng: xử lý, checkpoint, retry.
    }
}
~~~

Đây là **skeleton để đọc API**, chưa có reconnect/backoff, resume token store và graceful shutdown. **hasNext()/next()** có thể chờ batch mới, vì vậy **không chạy loop trên WebFlux/Netty event loop**. Nếu cần dùng synchronous API, vận hành trên worker/dedicated thread có lifecycle rõ, không tạo một MongoClient trên mỗi event.

**processOne** không được xem là xử lý thành công nếu nó chỉ enqueue một tác vụ không bền vững rồi return. Nếu checkpoint ngay lúc đó, worker crash có thể làm mất event chưa áp dụng tới projection.

### 9.2. MongoDB Reactive Streams Driver + Reactor

~~~java
import com.mongodb.reactivestreams.client.MongoCollection;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import com.mongodb.client.model.changestream.FullDocument;
import org.bson.Document;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveCourseChangeReader {
    private final MongoCollection<Document> collection;
    private final CourseProjector projector;
    private final ChangeCheckpointStore checkpoint;

    public ReactiveCourseChangeReader(
            MongoCollection<Document> collection,
            CourseProjector projector,
            ChangeCheckpointStore checkpoint) {
        this.collection = collection;
        this.projector = projector;
        this.checkpoint = checkpoint;
    }

    public Flux<ChangeStreamDocument<Document>> events() {
        return Flux.from(collection.watch()
            .fullDocument(FullDocument.UPDATE_LOOKUP));
    }

    public Mono<Void> runUntilCancelled() {
        return events()
            .concatMap(event ->
                projector.apply(event)
                    .then(checkpoint.save(
                        event.getResumeToken()))
            )
            .then();
    }
}
~~~

**CourseProjector** và **ChangeCheckpointStore** là interface giả định của application. **projector.apply** và **checkpoint.save** phải trả **Mono<Void>** biểu diễn kết quả đã được xác nhận theo hợp đồng, và chính các implementation này không nên chặn event loop. Với **concatMap**, ví dụ xử lý tuần tự trong một subscription, giúp đơn giản hóa thứ tự checkpoint; đổi sang **flatMap** song song cần thiết kế lại contiguous checkpoint.

Lưu ý quan trọng:

- **fullDocument(UPDATE_LOOKUP)** có thể lấy **document hiện hành tại thời điểm lookup**, không nhất thiết là trạng thái đúng ngay tại thời điểm sự kiện update nếu document đã bị sửa tiếp; không dùng nó làm immutable event snapshot khi cần lịch sử chính xác.
- Đối với **delete**, fullDocument có thể không có document; dùng documentKey, operationType và metadata phù hợp.
- **Resume token** là **BsonDocument opaque**; phải serialize/restore đúng kiểu và lưu sau khi side effect đã thành công.
- Có thể có **invalidate** hoặc lỗi resume khi namespace đổi/xóa hoặc log quá cũ; phải xây recovery policy, không retry token hết hạn vô hạn.
- Đoạn mẫu bắt đầu watch theo vị trí mặc định khi subscribe; **chưa tự load checkpoint/resumeAfter**, chưa giải quyết initial snapshot, retry, backoff, loss window hoặc auth.
- MongoDB Change Streams yêu cầu deployment/privileges phù hợp và cần kiểm tra đúng phiên bản server/driver.

### 9.3. Resume từ checkpoint đã lưu

Ví dụ cấu trúc:

~~~java
import org.bson.BsonDocument;
import com.mongodb.reactivestreams.client.MongoCollection;
import com.mongodb.reactivestreams.client.ChangeStreamPublisher;
import com.mongodb.client.model.changestream.ChangeStreamDocument;
import org.bson.Document;

ChangeStreamPublisher<Document> publisher =
    collection.watch();

if (storedResumeToken != null) {
    publisher = publisher.resumeAfter(storedResumeToken);
}

// Flux.from(publisher) cho phép xử lý event tiếp theo.
~~~

Đây là **fragment minh họa**, biến **collection** và **storedResumeToken: BsonDocument** do adapter cung cấp. Một resume token được lưu đúng định dạng không bảo đảm server còn log tương ứng. Cần phân biệt lỗi connection tạm thời với lỗi **history lost/invalid resume token**; với loại sau thường phải **rebuild snapshot/catch-up** theo quy trình riêng.

**Không xây cơ chế khôi phục bằng cách âm thầm bỏ resume token cũ và bắt đầu từ “now”** nếu pipeline đòi không mất sự kiện: các thay đổi trong khoảng offline sẽ bị bỏ qua. Chỉ chấp nhận việc “bắt đầu mới” nếu nghiệp vụ cho phép mất hoặc sau khi đã backfill/reconcile.

### 9.4. Java checkpoint store phải bền vững và có quan hệ với side effect

Một checkpoint interface có thể là:

~~~java
import org.bson.BsonDocument;
import reactor.core.publisher.Mono;

public interface ChangeCheckpointStore {
    Mono<BsonDocument> load(String consumerId);
    Mono<Void> save(BsonDocument token);
}

public interface CourseProjector {
    Mono<Void> apply(
        com.mongodb.client.model.changestream
            .ChangeStreamDocument<org.bson.Document> event);
}
~~~

Đây là **interface mẫu**, cần thống nhất cách store xác định consumerId trong **save** khi sản phẩm triển khai; có thể sửa contract thành save(consumerId, token). Vấn đề quan trọng hơn tên signature: checkpoint phải **bền vững** và cập nhật theo thứ tự thích hợp. Nếu cùng event được reprocess sau crash, consumer phải **idempotent**.

## 10. Java và Redis Pub/Sub: không có API replay

Với Jedis synchronous API, có thể publish/subcribe như sau (tên class/method cần khóa theo version thư viện):

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public final class CourseNoticeSubscriber {
    public void listen() {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.subscribe(new JedisPubSub() {
                @Override
                public void onMessage(
                        String channel, String message) {
                    System.out.println(
                        "Notice " + channel + ": " + message);
                }
            }, "course.changed");
        }
    }
}
~~~

**subscribe** trong ví dụ Jedis synchronous là lời gọi chờ trên thread đang gọi; đừng đặt trong WebFlux event-loop callback. Ví dụ cũng chỉ minh họa API, **chưa xử lý TLS/auth, reconnect, shutdown hay parsing**. Trong production không in raw event chứa PII vào log.

Producer:

~~~java
import redis.clients.jedis.Jedis;

try (Jedis jedis = new Jedis("localhost", 6379)) {
    jedis.publish("course.changed", "org-42/course-100");
}
~~~

Nếu subscriber bị ngắt kết nối khi producer publish, **không có offset hoặc persisted entry để nó đọc bù**. Sau reconnect, subscriber nhận các notices mới. Vì vậy một consumer thực hiện side effect quan trọng không nên phụ thuộc duy nhất vào Pub/Sub.

### 10.1. Pub/Sub phù hợp làm invalidation hint

Thiết kế cache có thể gửi:

~~~json
{
  "type": "COURSE_CHANGED",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 18
}
~~~

Subscriber khi nhận thì **không tin payload là trạng thái mới nhất**, mà dùng business key để invalidation hoặc fetch lại từ source. Nếu miss notification, **TTL** và reconciliation bảo vệ khỏi stale vô hạn. Với thay đổi quyền/visibility nhạy cảm, chỉ TTL dài + Pub/Sub có thể không đạt yêu cầu; cân nhắc nguồn quyết định quyền hiện hành hoặc durable invalidation.

### 10.2. Hai nhầm lẫn của Pub/Sub

- **PUBLISH thành công** không đồng nghĩa mọi subscriber nhận và xử lý thành công.
- Một **message ID do ứng dụng tự thêm trong JSON** không tạo ra replay nếu không có một storage/log lưu các messages theo ID.

Muốn bảo đảm khôi phục, phải có durable event store/queue (Redis Streams, Kafka, outbox hoặc cơ chế khác với config phù hợp) hoặc chấp nhận việc mất notification và có repair mechanism.

## 11. Java và Redis Streams: ACK sau xử lý, không phải trước

Redis Streams thường được vận hành với consumer group. Một giao thức consumer tối giản:

~~~text
Producer:
  XADD course-events * tenant org-42 course course-100 revision 18

Worker:
  XREADGROUP GROUP search-group search-1
             COUNT 10 BLOCK 1000 STREAMS course-events >
  for mỗi entry:
      validate event schema và tenant
      update search index idempotent theo tenant/course/revision
      nếu success: XACK course-events search-group entry-id
      nếu transient error: giữ pending để retry/reclaim
      nếu poison event: ghi DLQ bền vững rồi xử lý policy

Recovery:
  XPENDING ... để xem unacked entries
  XAUTOCLAIM ... theo idle time/Redis version
  process retry theo giới hạn, rồi XACK khi success
~~~

**Đây là pseudocode giao thức**, không phải một đoạn shell có thể chạy nguyên khối. Các lệnh cần đúng cú pháp/điều kiện Redis instance và consumer group tồn tại. **XACK** xác nhận ở group nhưng không xóa stream entry. Stream được trim theo retention; nếu trim quá sớm, group có thể không còn dữ liệu để recover.

### 11.1. Crash window của Redis Streams

| Thời điểm crash | Tình trạng | Phải xử lý |
| --- | --- | --- |
| Trước XREADGROUP | Event còn trong stream nếu lưu bền/retention | Consumer có thể đọc |
| Sau XREADGROUP, trước side effect | Event pending | Claim và xử lý lại |
| Sau cập nhật search, trước XACK | Search có thể đã cập nhật, event pending | Retry idempotent; không ghi trùng/đảo revision |
| Sau XACK | Group coi đã xử lý | Reconcile nếu side effect thật chưa bền |
| Entry bị trim trước khi xử lý | Lịch sử có thể mất | Báo data gap và snapshot/rebuild |

Trên một Redis cluster không cấu hình durability phù hợp, producer thấy XADD trả lời không bảo đảm entry vẫn còn sau crash/failover. **Lưu bền là thuộc tính của deployment**, không chỉ thuộc lệnh XADD.

### 11.2. Khi không nên dùng Redis Streams

Nếu cần giữ nhiều năm sự kiện lớn, tái xử lý lịch sử dài, nhiều consumer groups phức tạp hoặc tải vượt RAM/độ bền Redis chấp nhận được, có thể nên dùng broker/log chuyên biệt hoặc object archive. Ngược lại, một workload vừa phải với Redis Streams cấu hình persistence/retention và repair rõ ràng có thể phù hợp. Chọn từ **RPO/RTO, SLO, dung lượng, số consumer và operational expertise**, không từ nhãn “stream”.

## 12. Java và Kafka-style consumer: commit offset đúng lúc

Một worker Search sử dụng Kafka clients có thể đọc records tuần tự theo batch và **chỉ commit khi tất cả records cần cam kết đã được xử lý xong**:

~~~java
import java.time.Duration;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;

public final class CourseEventConsumer {
    private final KafkaConsumer<String, String> consumer;
    private final CourseIndexWriter indexWriter;

    public CourseEventConsumer(
            KafkaConsumer<String, String> consumer,
            CourseIndexWriter indexWriter) {
        this.consumer = consumer;
        this.indexWriter = indexWriter;
    }

    public void run() {
        consumer.subscribe(
            java.util.List.of("course-events"));

        try {
            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> batch =
                    consumer.poll(Duration.ofSeconds(1));

                for (ConsumerRecord<String, String> record
                        : batch) {
                    indexWriter.applyIdempotent(
                        record.key(), record.value());
                }

                // Chỉ sau khi toàn batch đã xử lý thành công.
                consumer.commitSync();
            }
        } finally {
            consumer.close();
        }
    }
}
~~~

**CourseIndexWriter** là adapter do ứng dụng định nghĩa và **applyIdempotent** phải báo thành công sau khi downstream đã xử lý tới độ bền mà contract yêu cầu. Mẫu này giả định cấu hình consumer có **enable.auto.commit=false**, xử lý đồng bộ tuần tự, một thread dùng KafkaConsumer và không catch lỗi để giả success. Nó không tự hoàn chỉnh các vấn đề như rebalance, wakeup/shutdown, partial batch failure, long processing vượt max.poll.interval.ms, DLQ, partition-wise commits, backpressure và metrics.

Crash sau khi indexWriter thành công, trước commitSync → các records có thể được giao lại. **Lưu offset không cùng atomic transaction với Elasticsearch write**, vì vậy indexer phải idempotent/version-aware. Nếu chạy xử lý song song, không commit offset vượt records chưa xong ở partition đó; phải track **contiguous processed offsets** riêng.

### 12.1. Không dùng một consumer group cho mọi projection độc lập

Nếu Search và Analytics cần **mỗi bên đọc tất cả events**, dùng **consumer groups riêng** trong mô hình Kafka. Hai worker trong cùng một group thường chia partitions cho cùng workload, không phải mỗi worker đều nhận mọi event. Với Redis Streams, consumer group cũng phân phối entries giữa các consumers trong cùng group; các nhóm khác nhau có vị trí riêng.

## 13. Transactional outbox: giải quyết khoảng trống giữa DB commit và publish

Giả sử API Java thực hiện:

~~~text
1. MongoDB Course update thành công.
2. Java gọi producer.send(Kafka/Redis Streams).
3. Producer báo thành công.
4. HTTP response 200.
~~~

Đây là **dual-write xuyên hai hệ độc lập**. Nếu process crash ngay sau bước 1 và trước bước 2, trạng thái source đã đổi nhưng consumer không nhận event. Nếu producer thành công trước khi DB commit và DB rollback, consumer lại thấy event cho một thay đổi **chưa xảy ra**. Không có một transaction tự động giữa hai tài nguyên chỉ vì code gọi chúng trong cùng một method.

**Transactional outbox** giải quyết khoảng trống này bằng cách ghi **thay đổi nghiệp vụ** và **bản ghi outbox** trong cùng phạm vi transaction của **source datastore**, sau đó một relay độc lập phát outbox ra broker.

~~~mermaid
flowchart LR
    A["HTTP đổi Course"] --> B["MongoDB transaction"]
    B --> C["Update Course revision 18"]
    B --> D["Insert outbox event evt-9001"]
    C --> E["Commit cùng outbox"]
    D --> E
    E --> F["Outbox relay poll/CDC"]
    F --> G["Durable broker"]
    G --> H["Search indexer"]
    G --> I["Graph projector"]
    H --> J["Elasticsearch/OpenSearch"]
    I --> K["Neo4j"]
~~~

Sơ đồ mô tả **một source transaction trong MongoDB**, không phải một transaction phân tán bao trùm Kafka/Neo4j/Elasticsearch.

### 13.1. Mẫu outbox record

~~~json
{
  "_id": "evt-9001",
  "aggregateType": "COURSE",
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "aggregateRevision": 18,
  "eventType": "CoursePublished",
  "schemaVersion": 1,
  "payload": {
    "title": "Java và bảo mật",
    "status": "PUBLISHED"
  },
  "createdAt": "2026-11-29T09:15:00Z",
  "publicationStatus": "PENDING"
}
~~~

Đây là **schema ứng dụng tự thiết kế**, không phải một document phải có mọi trường theo một chuẩn cố định. Một thiết kế khác có thể lưu ID + revision rồi relay/consumer hydrate lại source. Cần phân biệt:

- **eventId**: định danh phát lại/dedup của một logical event.
- **aggregateId + tenantId**: xác định object nghiệp vụ.
- **aggregateRevision**: version tăng đơn điệu cho aggregate khi source hỗ trợ.
- **schemaVersion**: version của event envelope/payload, không phải version dữ liệu Course.
- **createdAt**: hữu ích quan sát lag, **không thay được ordering/version key**.
- **publicationStatus**: state quản lý relay; không phải sự thật rằng search index đã cập nhật.

Outbox không nên chứa secrets, raw payment information hay PII không cần cho consumers. Khi cần xóa dữ liệu cá nhân, phải có chính sách retention/purge cho outbox, durable broker, DLQ và backups phù hợp.

### 13.2. Java: ghi aggregate và outbox trong một MongoDB transaction

Ví dụ dưới sử dụng **MongoDB synchronous Java Driver** và hai collections trong cùng MongoDB deployment có hỗ trợ transaction. Không chạy trực tiếp đoạn này trên WebFlux/Netty event loop; dùng service imperative, offload hoặc reactive transaction API tương ứng.

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

public final class CoursePublishWithOutbox {
    private final MongoClient client;
    private final MongoCollection<Document> courses;
    private final MongoCollection<Document> outbox;

    public CoursePublishWithOutbox(
            MongoClient client,
            MongoCollection<Document> courses,
            MongoCollection<Document> outbox) {
        this.client = client;
        this.courses = courses;
        this.outbox = outbox;
    }

    public void publish(
            String tenantId,
            String courseId,
            long expectedRevision,
            String eventId) {

        long nextRevision = expectedRevision + 1;

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                UpdateResult result = courses.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("tenantId", tenantId),
                        Filters.eq("courseId", courseId),
                        Filters.eq("revision", expectedRevision)),
                    Updates.combine(
                        Updates.set("status", "PUBLISHED"),
                        Updates.set("revision", nextRevision)));

                if (result.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                        "Revision conflict or course missing");
                }

                Document event = new Document("_id", eventId)
                    .append("eventType", "CoursePublished")
                    .append("tenantId", tenantId)
                    .append("aggregateId", courseId)
                    .append("aggregateRevision", nextRevision)
                    .append("schemaVersion", 1)
                    .append("publicationStatus", "PENDING");

                outbox.insertOne(session, event);
                return null;
            });
        }
    }
}
~~~

**Đây là ví dụ nguyên lý, không phải production-ready transaction handler.** Cần có:

- MongoDB **replica set/sharded deployment** và cấu hình transaction/write concern phù hợp.
- **eventId ổn định** cho một logical action, lý tưởng do request idempotency/business operation xác định; không tạo một ID mới mỗi lần retry bên ngoài.
- Quy tắc retry transaction/unknown commit result theo driver/documentation; **withTransaction có thể chạy callback lại** trong các trường hợp retry.
- Unique constraints/index theo tenantId/courseId và outbox eventId, xử lý duplicate/conflict.
- Không gọi HTTP, gửi broker, email, thanh toán hoặc side effect ngoài DB **bên trong callback transaction** vì callback có thể được thực thi lại.
- Kiểm tra authorization trước khi thay đổi course và validation của source state.
- Retention/purge outbox có kiểm soát và metrics sự kiện pending quá hạn.

**Atomicity chỉ bao phủ Course update và outbox insert trong cùng MongoDB transaction.** Relay gửi ra broker và các projector ở những DB khác diễn ra sau commit, theo eventual consistency.

### 13.3. Relay: send thành công rồi crash vẫn có duplicate

Luồng:

~~~text
Outbox event PENDING
  -> relay đọc
  -> publish event vào Kafka/Redis Streams
  -> broker xác nhận
  -> relay đánh dấu SENT/checkpoint
~~~

Nếu relay crash **sau publish nhưng trước đánh dấu SENT**, event sẽ được publish lại. Đây là lý do outbox thường cung cấp **ít nhất một lần** theo điều kiện lưu bền, chứ không hứa exactly-once xuyên mọi hệ. Consumer phải dùng **eventId, deterministic target ID, revision/version và các phương pháp dedup**.

Nếu relay đánh dấu SENT **trước publish**, crash có thể khiến event bị mất. Không đảo thứ tự vì muốn tránh duplicate. Ưu tiên duplicate có thể xử lý idempotently hơn mất event không thể khôi phục.

### 13.4. Outbox có nhất thiết phải relay qua CDC?

Không. Relay có thể **poll một outbox collection** với claim/lease, hoặc CDC connector đọc các insert/update outbox từ DB log. **Outbox là mô hình ghi atomic trong source**, CDC là **cách phát hiện/phát bản ghi đã commit**, còn Kafka/Redis Streams là **kênh tiêu thụ**.

Khi poll outbox:

- Có index theo trạng thái/createdAt và limit để tránh scan lớn.
- Có lease/claim hoặc quy tắc phân phối để nhiều workers không xử lý xung đột ngoài dự tính.
- Có backoff và trạng thái failed/poison events, không giữ transaction DB suốt lúc gửi broker.
- Khi cleanup, không xóa outbox records quá sớm trước retention, audit và yêu cầu replay.

Khi CDC outbox:

- Cần filter outbox đúng namespace/schema.
- Có initial snapshot/snapshot mode được hiểu rõ để tránh publish lại lịch sử ngoài ý muốn.
- Relay/connector checkpoint sau khi sink đạt bảo đảm cần thiết.
- Có chiến lược khi nguồn log mất và không còn resume được.

## 14. Initial snapshot + live changes: tránh gap trong lúc bootstrap

Giả sử Search index mới bắt đầu từ rỗng, primary DB có 1 triệu Course documents. Nếu chỉ nghe change stream từ thời điểm này, 1 triệu khóa học cũ **không tự xuất hiện**. Nếu chỉ scan source trong 3 giờ rồi bật stream khi scan xong, các thay đổi trong 3 giờ có thể bị bỏ qua.

~~~mermaid
sequenceDiagram
    participant DB as MongoDB Source
    participant Feed as Change feed
    participant Backfill as Snapshot job
    participant Search as Search index v2
    DB->>Feed: Ghi nhận điểm bắt đầu L
    DB->>Backfill: Đọc snapshot/source
    Backfill->>Search: Upsert documents với revision
    DB->>Feed: Thay đổi trong lúc backfill
    Feed->>Search: Replay từ L theo version
    Backfill->>Search: Đối soát IDs/revisions/deletes
    Search-->>Backfill: Ready sau catch-up
~~~

Sơ đồ mô tả ý tưởng. Để xây thành hệ thống thật, phải **chọn một thuật toán consistent snapshot + log offset** được source/connector hỗ trợ, hoặc chiến lược scan/reconcile với revision đủ mạnh. Một change-stream resume point không tự cho phép MongoDB snapshot read ở “cùng thời điểm” nếu bạn chưa cấu hình read concern/transaction hay snapshot mechanism đúng.

### 14.1. Race phổ biến khi backfill

~~~text
T1: Backfill đọc Course v17, title cũ.
T2: Source cập nhật Course v18, title mới.
T3: Live consumer ghi search doc v18.
T4: Backfill chậm ghi search doc v17 -> title bị cũ trở lại.
~~~

Không giải quyết bằng việc “chờ backfill xong rồi phát stream” nếu retention/ordering không bảo đảm. Cần **version-aware upsert**, hoặc tuần tự hóa/catch-up/reconciliation đúng thiết kế. Định nghĩa version tăng đơn điệu cho mỗi (tenantId, courseId), và chỉ cho phép snapshot/event mới hơn ghi đè.

### 14.2. Deletes không xuất hiện trong snapshot

Khi một Course bị xóa giữa lúc snapshot và live catch-up, nó không còn trong lần scan nguồn nhưng search v2 có thể đã nhận bản sao cũ. Pipeline cần **delete/tombstone events** và kiểm chứng rằng không có document đã xóa bị hồi sinh. Đối với quyền/PRIVATE, đây không chỉ là lỗi UX mà có thể gây lộ metadata/nguồn truy cập.

### 14.3. Khi log hết hạn phải làm gì?

Nếu consumer down lâu hơn oplog retention hoặc Kafka/Redis Streams retention và không còn thể replay:

1. **Phát hiện gap**: dựa vào lỗi resume, offset out-of-range, missing entries, revision drift, age/backlog metrics.
2. **Không âm thầm skip** sang vị trí mới nếu pipeline quan trọng.
3. Tạm ngừng hoặc giới hạn side effects có nguy cơ sai; quyết định fail-safe theo business impact.
4. Chạy **snapshot/reindex/reconcile** từ source có thẩm quyền.
5. Bắt kịp event mới qua một điểm chuyển giao có kiểm soát.
6. Kiểm chứng counts, revisions, deletes, tenant visibility, và chỉ sau đó đánh dấu healthy.

Không có một protocol khôi phục duy nhất phù hợp mọi datastore: MongoDB, DynamoDB Streams, Cassandra CDC và Neo4j CDC có retention, checkpoint, topology và cơ chế snapshot khác nhau.

## 15. Duplicates, out-of-order và idempotent consumers

Khi dùng CDC/change stream/durable broker, **xử lý trùng** không chỉ có thể xảy ra mà thường là một phần dự kiến của cơ chế phục hồi:

~~~text
Event E18 = CourseUpdated(revision=18)

Consumer:
  nhận E18
  ghi Elasticsearch doc revision=18 thành công
  crash trước checkpoint/ack

Restart:
  nhận E18 thêm lần nữa
  -> phải trả về kết quả tương đương như đã xử lý một lần.
~~~

Nếu mỗi lần nhận event đều tạo một search document với **random ID**, một Course sẽ có nhiều hits. Nếu mỗi lần event đều chạy **INCR viewCount**, kết quả sẽ sai. Đặt nguyên tắc:

1. **Business key ổn định**: (tenantId, aggregateType, aggregateId).
2. **Event ID ổn định**: retry/relay không sinh ID mới cho cùng logical event.
3. **Revision/sequence ổn định**: version tăng đơn điệu theo aggregate hoặc một ordering scheme có hợp đồng rõ.
4. **Operation idempotent**: upsert theo deterministic ID/version, hoặc dedup table/conditional write.
5. **Side effects riêng**: gửi email, trừ tiền, phát notification có operation ID/dedup và giao thức riêng.
6. **Checkpoint sau success**: tiến độ lưu sau khi xác nhận side effect theo contract.

### 15.1. Dùng revision thay vì thời gian nhận event

~~~text
Source Course:
  v18: title = "Java căn bản"
  v19: title = "Java bảo mật"

Worker B xử lý v19 nhanh -> Search = v19
Worker A xử lý v18 muộn -> Search = v18 nếu upsert vô điều kiện
~~~

**Event order** tại broker chỉ giúp trong phạm vi partition/consumer. Một consumer có nhiều workers, retry hoặc pipeline rebuild vẫn có thể xử lý sai thứ tự. Với read model, có thể dùng conditional compare-and-set theo **revision** hoặc external versioning phù hợp engine. Quan trọng là không cho v18 ghi đè v19.

Không dùng **occurredAt** làm version duy nhất nếu clock của producers khác nhau hoặc timestamp không đủ độ phân giải. Nếu không có revision tại source, cần thiết kế một ordering/watermark bền vững, có thể gồm source log position và aggregate identity, nhưng phải hiểu các giới hạn của nguồn.

### 15.2. Sự kiện DELETE và tombstone

Một ca nguy hiểm:

~~~text
v18 Course = PUBLISHED
v19 Course = PRIVATE / DELETE

Worker xử lý v19 trước -> gỡ Course khỏi search.
Worker xử lý lại v18 -> upsert Course cũ.

Hậu quả: nội dung đã ẩn xuất hiện lại trong tìm kiếm.
~~~

Giải pháp có thể bao gồm:

- **Tombstone record** chứa business key + revision tại projection state hoặc nơi có thể replay bền vững.
- Conditional write chỉ áp event mới hơn revision cuối được chấp nhận.
- Consumer hydrate source hiện hành trước khi cho phép public projection; đặc biệt với quyền.
- Reconcile định kỳ, so sánh source/projection và xử lý xóa.
- Khi bootstrap index mới, bảo vệ không cho snapshot cũ hồi sinh item đã delete.

**Không dựa vào version metadata của một search engine như một tombstone vĩnh viễn.** Với một số cách versioning/delete, history bị giới hạn thời gian lưu; sau reindex hoặc cleanup, delayed old event có thể hồi sinh document. Khi tính đúng quan trọng, cần một **durable revision watermark** hoặc cơ chế source verification cho DELETE/PRIVATE.

### 15.3. Kafka log compaction tombstone khác tombstone nghiệp vụ

Trong một **compacted Kafka topic**, tombstone có thể là **record có key và null value** để biểu diễn xóa key trong compaction protocol. Nó khác với domain event:

~~~json
{
  "eventType": "CourseDeleted",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 19
}
~~~

Một topic có thể dùng full event envelopes và xóa record theo retention, hoặc dùng state changelog với null tombstones theo compaction. Chọn mô hình rõ; **đừng coi việc xóa record khỏi broker tương đương xóa Course ở source**, và đừng coi retention của tombstone như khả năng giữ delete watermark mãi mãi.

### 15.4. Consumer xử lý event trùng nhưng gửi email trùng

Giả sử indexer có tác vụ:

~~~text
apply search projection
send notification email
save checkpoint
~~~

Nếu crash sau gửi email, retry sẽ gửi lần nữa dù search upsert idempotent. Điều đó chứng tỏ **idempotency phải được xét theo từng side effect**, không phải chỉ theo search document ID. Với email, thanh toán và quyền truy cập, thiết kế operation ledger/dedup key và trạng thái phù hợp hoặc tách sang một outbox chuyên trách.

## 16. Khác nhau giữa source change, domain event và command

Ba loại message dễ bị gọi chung là “event” nhưng mang hợp đồng khác:

| Loại | Ví dụ | Ý nghĩa | Câu hỏi cần hỏi |
| --- | --- | --- | --- |
| **CDC/source change** | Course document updated fields | Một write vào source đã xảy ra | Có đủ dữ liệu để cập nhật projection? |
| **Domain event** | CoursePublished v18 | Một thay đổi nghiệp vụ đã xảy ra | Định nghĩa event type/version và invariants? |
| **Command** | PublishCourse(courseId) | Yêu cầu thực hiện hành động, có thể bị từ chối | Ai sở hữu hành động, idempotency và response? |
| **Notification/hint** | CourseChanged(courseId) | Nên kiểm tra lại trạng thái | Có thể mất mà không sai lâu dài? |

Một **command** không phải bằng chứng hành động đã thành công. Một **notification** không cần chứa full state. Một **CDC record** có thể là update do migration và không diễn đạt trực tiếp domain action. Một **domain event** chỉ nên phát khi nghiệp vụ đã được commit theo giao thức định nghĩa.

### 16.1. Event-carried state transfer hay fetch nguồn?

Có hai cách cập nhật projection từ event:

**Cách A — Event mang đủ projection fields:**

~~~json
{
  "eventType": "CourseChanged",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 18,
  "publicSearchDocument": {
    "title": "Java và bảo mật",
    "status": "PUBLISHED",
    "tags": ["java", "security"]
  }
}
~~~

**Ưu điểm:** consumer không cần fetch source cho mỗi event; có dữ liệu gắn với revision. **Đánh đổi:** nhiều dữ liệu hơn ở broker, thay schema khó hơn, dễ nhân bản nội dung nhạy cảm; cập nhật projection cần tách whitelist field.

**Cách B — Event chỉ mang key + revision:**

~~~json
{
  "eventType": "CourseChanged",
  "tenantId": "org-42",
  "courseId": "course-100",
  "revision": 18
}
~~~

**Ưu điểm:** event nhỏ, schema ổn định hơn; consumer fetch current source. **Đánh đổi:** tăng DB reads, source có thể đã sang revision 19 khi consumer xử lý event v18, hoặc document đã xóa. Consumer phải có giao thức **hydrate current state + apply latest revision**, không nhầm read snapshot hiện hành với dữ liệu lịch sử chính xác ở revision v18.

### 16.2. Thông báo chỉ là hint phù hợp khi có đường tái dựng

Nếu browser chỉ cần báo “dữ liệu đã đổi, hãy GET lại”, một Pub/Sub notification ngắn có thể đủ. Nếu Search indexer cần rebuild một index mới từ lịch sử có thứ tự, một hint không lưu bền không đủ. Phân loại message theo **hậu quả nếu mất**, không theo việc payload trông giống JSON event.

## 17. Schema evolution: source thay đổi không được làm vỡ mọi consumer

Một nguồn MongoDB có thể đổi field **title** sang **displayName**; một CDC connector có thể phát thêm metadata; một domain event có thể phát triển từ v1 sang v2. Mọi consumer phải có chiến lược tương thích.

### 17.1. Event envelope độc lập với aggregate version

~~~json
{
  "eventId": "evt-9002",
  "type": "CourseUpdated",
  "schemaVersion": 2,
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "aggregateRevision": 19,
  "occurredAt": "2026-11-29T09:16:00Z",
  "payload": {
    "displayName": "Java bảo mật",
    "visibility": "PUBLIC"
  }
}
~~~

**schemaVersion=2** nói về **format** của payload, còn **aggregateRevision=19** nói về **lần thay đổi dữ liệu của Course**. Không dùng schemaVersion làm ordering key.

### 17.2. Quy tắc tương thích

- Định nghĩa **required/optional fields**, defaults và quy tắc null/missing.
- Dùng schema registry hoặc hợp đồng versioned JSON/Avro/Protobuf khi phù hợp.
- Consumer v1 có thể xử lý v2 không? Nếu không, cần deploy tương thích theo nhiều giai đoạn.
- Nếu CDC nguồn đổi kiểu BSON/JSON (String → UUID/ObjectId, timestamp seconds → millis), consumer phải chuyển đổi có kiểm chứng.
- Không đổi ý nghĩa của một event type cũ một cách âm thầm; cân nhắc event type/version mới.
- Giữ event IDs, business IDs và tenant IDs ổn định qua migration.
- Reprocess/replay dữ liệu lịch sử phải có **decoder cho schema cũ** trong retention window.
- Với breaking change ở projection mapping/analyzer, tạo index version mới, backfill và chuyển alias sau catch-up.

### 17.3. Event không phải nơi lưu secrets để “tiện cho consumer”

CDC có thể sao chép những field nguồn nhạy cảm mà domain event không cần. Trước khi đưa vào broker:

1. Chọn đúng fields theo data minimization.
2. Áp controls bảo mật transport/storage, TLS, credentials và ACL.
3. Quy định quyền topic/channel/consumer group theo service.
4. Mask/loại PII trong logs, DLQ, metrics và traces.
5. Thiết kế delete/retention cho log, snapshots và backups; một delete ở nguồn không tự xóa mọi event cũ.

Nếu một event chứa trạng thái **PRIVATE**, việc broker có ACL không tự chứng minh API dùng projection đã ngừng trả dữ liệu cũ. Cần visibility validation ở read side và consumer lag monitoring.

## 18. Bảo đảm giao dịch và nhất quán xuyên nhiều hệ

Một pipeline có ít nhất ba mốc:

~~~text
T0: MongoDB Course commit.
T1: CDC/outbox event published vào broker.
T2: Consumer ghi search index thành công.
T3: Search index refresh, người dùng query nhìn thấy dữ liệu.
~~~

**T0 ≠ T1 ≠ T2 ≠ T3.** Dù các bước đều hoạt động đúng, chúng có thể lệch nhau. Một API không được khẳng định “Course đã publish nên search luôn nhìn thấy ngay” nếu pipeline có latency.

### 18.1. Bảo đảm ở từng điểm

| Ranh giới | Điều có thể bảo đảm | Không tự bảo đảm |
| --- | --- | --- |
| Source transaction commit | Thay đổi nghiệp vụ và outbox cùng commit nếu transaction đúng | Event đã ở broker hoặc search |
| Change stream nhận event | Nguồn ghi log/thay đổi được quan sát | Consumer đã ghi read model |
| Broker publish ack | Broker xác nhận theo acks/durability config | Mọi consumer đã xử lý |
| Consumer poll/XREADGROUP | Worker đã nhận message | Side effect đã thành công |
| Consumer XACK/offset commit | Tiến độ theo group/consumer được ghi | Độ bền của DB ngoài nếu code ack sai |
| Search index write ack | Search engine xác nhận operation theo API | Document lập tức searchable ở mọi query |
| Search refresh | Tài liệu có thể hiển thị trong search theo NRT semantics | Source vẫn còn cho phép truy cập |

Không có một lời hứa **“exactly-once end-to-end giữa mọi NoSQL systems”** chỉ từ việc bật một tùy chọn broker. Cần transactional boundaries, idempotent consumers và reconciliation theo mỗi side effect.

### 18.2. Transactional outbox không thay thế access control

Outbox đảm bảo event không tách khỏi source commit trong phạm vi transaction, nhưng một consumer bị trễ vẫn có thể trả dữ liệu PUBLISHED đã bị chuyển PRIVATE ở nguồn. Đối với download nội dung hoặc hành động tài chính, tiếp tục kiểm tra authorization và current state ở nguồn.

## 19. Chọn cơ chế theo mức độ quan trọng và khả năng phục hồi

Không có một câu trả lời “chọn Kafka cho mọi thứ” hoặc “Redis Pub/Sub nhanh nhất nên đủ”. Hãy bắt đầu từ **tính đúng nếu một event bị mất**:

| Nhu cầu | Cơ chế thường phù hợp | Lý do |
| --- | --- | --- |
| Browser hiển thị dấu hiệu “course có cập nhật” | Redis Pub/Sub, WebSocket/SSE notification | Mất hint có thể được sửa bằng fetch lại |
| Cache invalidation với TTL ngắn, có lazy refresh | Pub/Sub + TTL/periodic refresh | Mất notification không làm stale vô hạn nếu policy đúng |
| Search index phải bắt kịp MongoDB trong một khoảng ngắn | MongoDB Change Streams/CDC + checkpoint/reconcile | Bắt dữ liệu đã commit, phải xử lý oplog gap |
| Nhiều projection độc lập cần replay | CDC/outbox → Kafka-style durable topic | Retention, consumer groups độc lập, replay theo offset |
| Hàng đợi ứng dụng nhỏ/vừa đã có Redis, cần ack/reclaim | Redis Streams với persistence/retention đúng | Stream IDs, consumer groups, pending list |
| Phát domain event gắn với transaction Course | Transactional outbox → relay → broker | Tránh khoảng trống dual-write |
| Tái tạo toàn bộ read model mới | Source snapshot + event catch-up | Lịch sử event có thể không đủ nếu retention hạn chế |
| Đồng bộ quyền/PRIVATE nhạy cảm | Durable change path + revision/delete + source authorization | Mất event có thể thành rò dữ liệu |
| Thông báo “worker nên quét queue ngay” | Pub/Sub có thể dùng làm hint | Hàng đợi bền vững vẫn là nguồn công việc |
| Ghi transaction tài chính giữa nhiều DB | Outbox/saga/ledger/idempotency | Không dựa vào Pub/Sub hoặc broker như distributed ACID |

### 19.1. Câu hỏi thiết kế cần trả lời trước khi chọn

1. **Mất một event có được phép không?** Nếu có, thời gian stale tối đa và cơ chế tự sửa là gì?
2. **Consumer có thể offline bao lâu?** 1 phút, 1 giờ, 1 tuần? Log retention thực tế có đáp ứng không?
3. **Ai có trách nhiệm phát lại?** Driver/connector, broker consumer, outbox relay hay reconciler?
4. **Có cần bootstrap dữ liệu lịch sử không?** Nếu có, snapshot consistency và cutover làm thế nào?
5. **Nhiều consumer có cần đọc cùng event độc lập?** Groups/partitions/checkpoints được tổ chức ra sao?
6. **Tính thứ tự cần tới mức nào?** Theo một aggregate, tenant, partition hay toàn hệ?
7. **Event có thể đến trùng hoặc muộn không?** Phương pháp idempotency/versioning là gì?
8. **Có thay đổi DELETE/PRIVATE không?** Làm sao chặn delayed old event hồi sinh dữ liệu?
9. **Nếu broker mất lịch sử thì sao?** Có source-of-truth, reconciliation, full rebuild và runbook không?
10. **Ai sở hữu schema và quyền?** Có data minimization, ACL, retention, tenant isolation không?

### 19.2. Decision tree đơn giản

~~~mermaid
flowchart TD
    A["Dữ liệu đổi: cần báo consumer"] --> B{"Mất notification có gây sai nghiệp vụ?"}
    B -- "Không, có refresh/reconcile" --> C["Ephemeral notification có thể phù hợp"]
    B -- "Có hoặc không chắc" --> D{"Thay đổi gắn với source commit?"}
    D -- "Có" --> E["CDC/change stream hoặc transactional outbox"]
    D -- "Business event chủ động" --> F["Outbox/domain event producer có durable contract"]
    E --> G{"Nhiều consumers cần replay độc lập?"}
    F --> G
    G -- "Có" --> H["Durable event log/broker + groups + retention"]
    G -- "Không, source retention đủ" --> I["Direct CDC consumer + checkpoint/reconcile"]
    H --> J["Idempotent projection + ack/commit sau success"]
    I --> J
~~~

Đây là **hướng lựa chọn**, không thay thử nghiệm vận hành. Ví dụ direct CDC có thể đủ cho một consumer nhỏ, nhưng yêu cầu recovery dài có thể khiến durable broker trở thành cần thiết. Với Redis Streams, phải đánh giá durability/retention theo triển khai, không chỉ thấy từ “Streams”.

## 20. Quy trình theo dõi: quan sát lag, mất event và drift

Một pipeline có thể vẫn trả HTTP 200 trên source API trong khi Search hoặc Graph projector đã ngừng nhiều giờ. **Không chỉ đo “producer đã gửi thành công”**; cần đo end-to-end:

~~~text
Source commit time:        T0
Outbox/CDC captured:       T1
Event acknowledged broker: T2
Consumer processed:        T3
Projection visible:        T4

Capture lag:       T1 - T0
Publish lag:       T2 - T1
Consumer lag:      T3 - T2
Read-model lag:    T4 - T0
~~~

Tất cả timestamp lag này cần đo với **nguồn clock, timestamp semantic và sampling** nhất quán. Không dùng event **occurredAt** do client tự cung cấp làm nguồn thời gian đáng tin duy nhất nếu clocks không đồng bộ. Với search index, **T3 (index write ack) có thể trước T4 (search refresh)**.

### 20.1. Metrics quan trọng

| Metric | Nó cảnh báo điều gì? |
| --- | --- |
| **Oldest unprocessed event age** | Event cũ nhất chưa xử lý còn kẹt |
| **Checkpoint/resume position age** | Reader đã dừng hoặc tụt so với nguồn |
| **Broker consumer lag** | Chênh offset/message, cần kết hợp age và throughput |
| **Outbox pending count/age** | Relay không phát hoặc không xác nhận |
| **Redis Streams XPENDING counts/idle** | Pending entries không được ACK/reclaim |
| **DLQ age/size** | Poison messages cần điều tra/sửa |
| **Duplicate/stale event rate** | Relay/retry/out-of-order vượt kỳ vọng |
| **Version gap/revision drift** | Projection lệch với source-of-truth |
| **Consumer error/429/5xx** | Downstream quá tải hoặc sai contract |
| **Log retention remaining** | Nguy cơ mất khả năng replay trước khi bắt kịp |
| **Reconnect/resume failures** | Mất kết nối, token invalid, oplog lag |
| **Delete/PRIVATE propagation lag** | Rủi ro dữ liệu cần thu hồi vẫn còn hiển thị |

**Consumer lag theo số records chưa đủ:** 10.000 records có thể là 1 giây hoặc 1 ngày công việc tùy throughput và kích thước record. Kết hợp lag theo **thời gian**, bytes/s, retry count, PEL và rate processing.

### 20.2. SLO minh họa

~~~text
Search indexing lag p95:     <= 10 seconds
Cache invalidation lag p95:  <= 3 seconds
Unprocessed event older 5m: trigger alert
DLQ active backlog:          trigger investigation
Unauthorized metadata leak:  zero accepted incidents
~~~

Đây là **SLO ví dụ để thảo luận**, không phải giới hạn cố định của MongoDB/Redis/Kafka. Quy định ngưỡng theo mức độ rủi ro. Đối với **PRIVATE/delete**, việc cho phép một độ trễ cụ thể cần được review theo yêu cầu bảo mật của hệ thống; nơi không được chậm thì **đọc quyền hiện hành từ source** hoặc dùng fail-closed.

### 20.3. Metrics/trace không được làm lộ PII

Không đưa tenantId, courseId, email hay resume token raw làm metric labels cardinality cao và có nguy cơ lộ dữ liệu. Log **eventId, hashed business key, event type/version, correlation ID, consumer group, partition/offset/checkpoint đã sanitize**, latency và error classification; cấu hình quyền audit riêng khi cần giữ dữ liệu đầy đủ phục vụ điều tra.

## 21. Phục hồi: runbook sau khi consumer down quá retention

Tình huống: search indexer ngừng 2 ngày; khi chạy lại, MongoDB Change Stream báo không thể resume từ token vì lịch sử đã bị cắt.

**Runbook đề xuất:**

1. **Xác nhận mức độ ảnh hưởng**: consumer nào, từ revision/checkpoint nào, thuộc tenant/index nào, thời gian mất kết nối.
2. **Không tự skip tới token mới nhất** và đánh dấu healthy nếu cần bảo đảm không mất cập nhật.
3. **Bảo vệ dữ liệu nhạy cảm**: quyết định tạm khóa một số đường search/access hoặc kiểm tra source ở thời điểm đọc, tùy chính sách.
4. **Tạo nguồn phục hồi**: snapshot/backfill từ primary DB, có version watermark hoặc cơ chế snapshot nhất quán.
5. **Chạy catch-up các thay đổi mới** với ordering/ID/tombstones và khả năng retry.
6. **So sánh source và projection**: counts, sampled IDs, revisions, deletes, tenant visibility; phát hiện drift.
7. **Chuyển traffic/alias hoặc bật consumer lại** khi đã chứng minh projection đủ mới/đúng.
8. **Kiểm tra lại alert thresholds và log retention**: vì sao offline vượt cửa sổ, tăng capacity/retention/recovery automation nếu cần.
9. **Ghi báo cáo sự cố và học được**: checkpoint policy, recovery duration, side effects bị lặp, security impact.

**Reconciliation không phải một SELECT COUNT(*) rồi kết luận đúng.** Cùng số lượng documents nhưng một document thiếu và một document dư vẫn cho count bằng nhau; cần đối soát business keys/revisions/delete state và sample hoặc hash/range comparisons theo thiết kế.

### 21.1. Khi DLQ có poison event

Một record schemaVersion không được decoder hỗ trợ hoặc document vượt giới hạn mapping có thể gây lỗi lặp lại:

- Không retry payload lỗi schema vô hạn trên hot loop.
- Ghi **DLQ bền vững** cùng eventId, source position, error class, sanitized payload/reference và thời gian.
- Quyết định **có được tiếp tục checkpoint qua event lỗi hay không**: nếu đây là sự kiện bắt buộc cho một aggregate, skip có thể gây mất tính đúng; DLQ không tự sửa projection.
- Sau khi sửa decoder/mapping, replay với eventId/revision gốc.
- Theo dõi DLQ age và đảm bảo retention đủ cho thời gian sửa lỗi.

**Gửi DLQ thành công trước khi ACK nguồn** là điều kiện cần nếu policy cho phép tách poison event, nhưng còn phải xem transaction/ack boundary để không mất cả event lẫn DLQ record trong crash window. Không coi “đã lưu vào DLQ” là “đã áp side effect nghiệp vụ”.

## 22. Bảo mật và nhiều tenant trong pipeline thay đổi

Nếu một durable broker chứa events của nhiều tổ chức, quyền sử dụng topic/group cũng quan trọng như quyền đọc DB:

- **Producer ACL:** chỉ service sở hữu dữ liệu được publish vào topic/channel tương ứng.
- **Consumer ACL:** worker Search không tự có quyền đọc dữ liệu thanh toán/PII của Analytics.
- **Payload minimization:** publish key, revision, field được phép; tránh full source BSON chứa secrets.
- **Tenant isolation:** luôn kiểm tra tenant ở source, event envelope, projection write và consumer query.
- **Event provenance:** không coi một JSON Pub/Sub có type CourseDeleted do bất kỳ client nào gửi là bằng chứng hợp lệ.
- **Idempotency replay:** eventId/aggregate key không cho phép consumer thực hiện side effect vào tenant khác.
- **DLQ/storage encryption:** logs, snapshots và backups giữ bản sao event nhạy cảm.
- **Schema migration:** kiểm soát compatibility và decoder fallback.
- **Revocation:** việc user bị thu hồi quyền không được dựa chỉ trên pipeline eventual consistency nếu có yêu cầu deny ngay.

### 22.1. Thứ tự event và quyền truy cập

~~~text
v19: PUBLISHED -> PRIVATE (gỡ quyền ngay tại source)
v20: PRIVATE -> PUBLISHED (cấp quyền lại)

Consumer nhận v20 trước v19:
  nếu áp v19 sau: search sẽ ẩn sai trạng thái mới nhất.

Consumer nhận v19 trước v20:
  nếu v19 bị mất: search có thể lộ trạng thái cũ tùy thời gian.
~~~

**Revision-based compare-and-set** và source verification giúp đạt trạng thái cuối đúng. Trong thời gian lag, endpoint nhạy cảm vẫn cần kiểm tra quyền hiện hành. Không dùng Pub/Sub không lưu bền làm cơ chế duy nhất chuyển chính sách quyền.

## 23. Các kiểm thử quan trọng hơn việc “message có được nhận”

Unit test một handler xử lý payload JSON là cần thiết, nhưng không kiểm tra được crash window, oplog retention, topic offsets hoặc Redis PEL. Cần kiểm thử theo ranh giới:

| Tầng test | Mục tiêu | Tình huống |
| --- | --- | --- |
| **Schema contract** | Event v1/v2 và field optional | Unknown version, missing tenantId, invalid revision |
| **Source transaction** | Course và outbox atomic | Rollback transaction, duplicate eventId, revision conflict |
| **Change capture** | Resume/checkpoint | Restart reader, transient disconnection, invalid token |
| **Broker consumer** | ACK/offset đúng | Crash trước/sau side effect, rebalance, partial batch |
| **Redis Streams** | PEL/reclaim | Consumer crash trước XACK, XAUTOCLAIM, trim |
| **Redis Pub/Sub** | Không replay khi offline | Subscriber disconnect, publish, reconnect |
| **Projection** | Idempotent/out-of-order | v18 sau v19, duplicate evt, tombstone |
| **Bootstrap** | Snapshot/live cutover | Update/delete trong lúc backfill |
| **Security** | Tenant/visibility | Pub/Sub forged event, wrong-tenant message, PRIVATE |
| **Load/recovery** | Lag và tài nguyên | Consumer dừng lâu, backlog lớn, downstream 429 |

### 23.1. Test Pub/Sub offline

~~~text
1. Subscriber A nhận thông báo COURSE_CHANGED v17.
2. Ngắt A.
3. Publisher gửi v18 vào Redis Pub/Sub.
4. Kết nối lại A.
5. Kiểm tra A KHÔNG nhận v18 chỉ vì đã reconnect.
6. A fetch current state từ source/repair path.
~~~

**Kỳ vọng:** mất thông báo là hành vi của mô hình, không phải bug trong test. Nếu nghiệp vụ không chấp nhận, cần thay kênh hoặc bổ sung durable event path.

### 23.2. Test durable stream crash sau side effect

~~~text
1. XADD/produce event E18.
2. Worker nhận E18.
3. Worker cập nhật search projection v18.
4. Kill worker trước XACK/commit offset.
5. Worker khởi động lại/reclaim.
6. E18 có thể được xử lý lần nữa.
7. Search có đúng một document tại revision 18.
~~~

**Kỳ vọng:** duplicate event không tạo duplicate projection; checkpoint được cập nhật đúng sau success. Với external versioning kiểu reject equal, handler phải nhận diện equal-version duplicate một cách phù hợp; không retry conflict vô hạn.

### 23.3. Test out-of-order và delete

~~~text
Source:
  E18 = CoursePublic
  E19 = CoursePrivate

Consumer:
  xử lý E19 trước, xóa khỏi public index;
  xử lý lại E18 sau.

Kỳ vọng:
  document không được xuất hiện lại.
~~~

Kiểm tra cả trường hợp **tombstone đã qua thời hạn retention của search engine**, hoặc rebuild index mới chưa có delete watermark. Không chỉ test trong vài giây ngay sau DELETE.

### 23.4. Test snapshot/CDC race

~~~text
Backfill đọc Course v17.
Source update v18.
Live worker ghi v18.
Backfill ghi v17 sau.

Kỳ vọng search v18 vẫn thắng.
~~~

Thử thêm source DELETE trong khi backfill và một event log quá hạn cần snapshot lại. Nếu chỉ test happy path có ít records, sẽ dễ bỏ sót race phát sinh khi quét hàng triệu documents.

### 23.5. Không thử phá dữ liệu trên production

Integration/fault tests cần test environment với Redis persistence/replica, MongoDB replica set và broker config tương đương đủ mức để tái hiện. Không kill production database hoặc thay log retention của cluster thật chỉ để kiểm chứng. Tách dữ liệu test, topic namespace và secrets theo nguyên tắc least privilege.

## 24. Bảng khắc phục sự cố

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| MongoDB change stream không nhận event | Không ở replica set/sharded deployment phù hợp, permission/watch sai namespace, writer chưa commit | Xác minh deployment, quyền, watch scope, read preference/server config |
| Resume từ token cũ báo lỗi | Oplog history bị cắt, namespace invalidated hoặc token sai | Phân loại lỗi; backfill/rebuild thay vì skip |
| Change stream nhận update nhưng fullDocument là bản mới hơn | UPDATE_LOOKUP fetch current document sau thay đổi khác | Dùng revision/patch event semantics, pre/post images khi có hỗ trợ |
| Consumer thấy chỉ dữ liệu mới, thiếu toàn bộ dữ liệu cũ | Chưa bootstrap snapshot | Snapshot + catch-up có watermark |
| Redis Pub/Sub subscriber offline mất message | Kênh không có history | Chấp nhận hint + repair hoặc dùng durable stream |
| XADD thành công nhưng failover mất entries | Redis persistence/replication/ack durability config không đáp ứng | Review AOF/RDB, replication/failover và RPO |
| Redis Streams PEL tăng mãi | Worker crash, quên XACK, thiếu reclaim, poison event | XPENDING/XAUTOCLAIM, DLQ, retry policy |
| Redis Stream bị trim trước khi consumer đọc | Retention quá ngắn hoặc trimming sai | Kéo retention, tăng capacity, snapshot/reconcile |
| Kafka consumer nhận lại record sau restart | Offset commit sau side effect; crash trước commit | Thiết kế idempotent consumer/version |
| Một event làm cả Kafka partition đứng | Poison message, xử lý không phân loại | DLQ/recovery với checkpoint policy có trách nhiệm |
| Analytics chỉ thấy một phần messages khi dùng chung group với Search | Hai workloads trong cùng consumer group được chia partition | Groups độc lập cho projections |
| Event đến đúng thứ tự nhưng search update ngược | Parallel worker hoàn thành khác thứ tự | Revision/CAS, per-key serialization |
| Event CourseDeleted nhưng search vẫn còn | Consumer lag, skip/delete failed, replay bug | Đo delete lag, reconcile và source authorization |
| Outbox pending tăng liên tục | Relay lỗi, broker down, lease/retry bug | Monitor pending age, retry bounded, backpressure |
| Source commit thành công nhưng không có outbox | Ghi outbox ngoài transaction hoặc nhánh code bỏ sót | Atomic transaction + coverage tests |
| Consumer lag về 0 nhưng dữ liệu sai | Checkpoint quá sớm, projection lỗi mapping hoặc stale event | Revision reconciliation, DLQ audit, repair |
| Backfill làm hồi sinh document cũ | Snapshot v17 ghi sau event v18/v19 | Conditional version + tombstone watermark |
| CDC payload đổi cấu trúc làm consumer crash | Schema breaking change, decoder không tương thích | Versioned schema, rollout, DLQ/replay |
| Dashboard chỉ đo event count mà không thấy chậm | Thiếu age/oldest event metrics | Thêm end-to-end lag, p95/p99 freshness |
| Topic event chứa PII ngoài nhu cầu | CDC raw payload được forward toàn bộ | Projection whitelist, ACL, retention, scrub logs |

### 24.1. Một consumer không được đo healthy chỉ vì process đang chạy

Worker có thể **alive** và vẫn poll broker nhưng mọi event đều bị ghi DLQ, projection bị từ chối vì mapping lỗi, hoặc ghi checkpoint trước khi side effect thành công. Health cần phản ánh **tiến độ hữu ích**:

- Có apply thành công bao nhiêu event trong khoảng thời gian gần nhất?
- Event age/oldest lag có giảm không?
- Last successful projection revision có gần source không?
- DLQ/retry backlog có được xử lý?
- Có private/deleted items bị hồi sinh?

**Liveness và correctness là hai chỉ số khác nhau.**

## 25. Checklist thiết kế pipeline thay đổi

- Đã phân biệt **CDC/source change**, **domain event**, **command** và **ephemeral notification**?
- Biết kênh phát hiện thay đổi là **Mongo Change Stream, CDC connector hay application outbox**?
- Có xác định **source of truth** và transaction boundary?
- Event mất có được phép không, nếu có cơ chế repair và thời gian stale tối đa?
- Broker/stream có **persistence, retention, replication, acknowledgement policy** phù hợp?
- Consumer offline dài nhất bao lâu; log có đủ cửa sổ replay?
- MongoDB Change Streams có đúng deployment/permission và resume policy?
- Checkpoint/resume token/offset **không được commit trước side effect success**?
- Consumer group được chia đúng theo workloads/independent projections?
- Redis Pub/Sub có chỉ được dùng cho hint/UI hoặc use case cho phép mất?
- Redis Streams có chiến lược **XACK, XPENDING/XAUTOCLAIM, trimming, DLQ**?
- Kafka partitions/keys bảo toàn **ordering scope** cần thiết?
- Event có **eventId, tenantId, aggregateId, revision, schemaVersion** được định nghĩa đúng?
- Có giải pháp **duplicate/retry/out-of-order** cho từng side effect?
- DELETE/PRIVATE có tombstone/watermark, chống stale resurrection?
- Có initial snapshot/backfill và **catch-up** nếu cần rebuild từ đầu?
- Nếu log history quá hạn, có runbook **gap detection + reconciliation** thay vì skip?
- Outbox ghi **atomic** với thay đổi primary database trong transaction thực được hỗ trợ?
- Relay có xử lý **publish success rồi crash trước checkpoint**?
- Có giới hạn retry/backoff, transient vs poison errors và DLQ durable?
- Schema evolution có contract cho v1/v2 và replay dữ liệu lịch sử?
- Events, logs, DLQ, snapshots chỉ chứa field cần thiết, không rò PII?
- Quyền topic/stream/tenant được kiểm tra ở producer/consumer?
- Có monitoring **end-to-end lag, oldest event, PEL, pending outbox, drift, DLQ**?
- Đã test outage, consumer restart, snapshot/update/delete races, duplicate/out-of-order và recovery?
- Không nhầm **broker ACK** với **projector đã xử lý**, hay **index write ACK** với **search đã nhìn thấy**?

## 26. Những hiểu lầm phổ biến

**“CDC và Change Streams là hai công nghệ hoàn toàn tách biệt.”** Không. Change stream của database có thể là một cách triển khai CDC; CDC là khái niệm rộng hơn.

**“CDC record đồng nghĩa CoursePublished domain event.”** Không. CDC có thể chỉ là status field update; domain semantics cần app contract.

**“Event stream luôn lưu bền.”** Không. Event có thể chảy qua Pub/Sub không lưu giữ; durability thuộc transport/storage và configuration.

**“MongoDB change stream resume token có thể dùng lại mãi.”** Không. Resume phụ thuộc log còn tương ứng và stream validity.

**“Chỉ cần watch MongoDB là các course đã có từ tháng trước xuất hiện trong index mới.”** Không. Cần snapshot/backfill.

**“Bật change stream rồi scan database lúc nào cũng không mất/gấp đôi event.”** Không. Snapshot/stream handoff cần watermark và handling race.

**“Redis Pub/Sub PUBLISH trả về số subscribers nghĩa đã xử lý thành công.”** Không. Không có xử lý ACK/replay mặc định.

**“Đưa eventId vào JSON Pub/Sub tạo được replay.”** Không. Nếu không có nơi lưu lịch sử, eventId chỉ là dữ liệu trong message.

**“Redis Streams XADD tự bảo đảm chống mất event sau mọi failover.”** Không. Phụ thuộc persistence/replication và RPO.

**“Redis Streams XACK xóa record khỏi stream.”** Không. XACK xác nhận trong consumer group, entry vẫn có thể còn cho tới trim/delete.

**“Chỉ cần XREADGROUP với > là xử lý lại mọi pending.”** Không. Pending/reclaim cần giao thức riêng.

**“Kafka commit offset nghĩa Elasticsearch đã ghi bền.”** Chỉ khi code đã liên kết đúng thứ tự/contract; bản thân commit offset không kiểm tra DB ngoài.

**“Kafka exactly-once tự bao trùm MongoDB/Redis/Neo4j.”** Không. Các bảo đảm có phạm vi; external side effects phải idempotent/reconcile.

**“Mỗi Kafka consumer trong một group nhận đủ tất cả events.”** Không. Các consumers của cùng group chia work theo partitions.

**“Kafka bảo đảm toàn bộ events mọi partitions có thứ tự toàn cục.”** Không. Ordering có phạm vi partition.

**“Có aggregate revision rồi là event chắc chắn đến theo thứ tự.”** Không. Revision giúp **phát hiện/xử lý** out-of-order, không bắt transport truyền đúng thứ tự.

**“Dùng timestamp làm version sẽ luôn giải quyết race.”** Không. Clock skew, resolution và thời điểm ghi/nhận có thể làm sai.

**“Delete khỏi index rồi thì event cũ không bao giờ hồi sinh document.”** Không. Cần durable tombstone/watermark và cơ chế versioning phù hợp.

**“Transactional outbox nghĩa broker publish cũng nằm trong transaction MongoDB.”** Không. Outbox chỉ atomic trong source; relay là bước sau commit.

**“Relay không thể publish duplicate nếu có outbox.”** Sai. Crash sau broker ACK nhưng trước checkpoint có thể tạo duplicate.

**“Một event bị đưa DLQ nghĩa nghiệp vụ đã được thực hiện.”** Không. DLQ chỉ giữ lỗi để can thiệp; tính đúng vẫn cần repair.

**“Consumer lag bằng 0 tức search index đã đúng.”** Không. Có thể checkpoint sai, skip poison event hoặc apply stale version.

**“Một lần đọc count bằng nhau chứng minh projection đúng.”** Không. Có thể có item thừa/thiếu bù nhau.

**“Delete nguồn xóa luôn dữ liệu trong broker/snapshots.”** Không. Retention/xóa trên bản sao cần kế hoạch riêng.

**“SSE Last-Event-ID tự khôi phục được event Redis Pub/Sub đã mất.”** Không. Server phải có history tương ứng để replay.

**“Chỉ cần nhiều consumer workers là sửa được mọi lag.”** Không. DB sink, hot partition, ordering, pool và rate limits có thể là nút thắt.

## 27. Bài tập tình huống

**Câu 1 — Phân loại.** Một service Java nghe MongoDB Change Stream để biết trường title thay đổi. Đây là CDC, domain event, durable broker hay ephemeral notification? Có thể thuộc nhiều loại không?

**Câu 2 — Domain semantics.** MongoDB CDC trả bản ghi update status DRAFT → PUBLISHED. Vì sao không nên suy mọi update tương tự đều là CoursePublished domain event nếu chưa có hợp đồng nghiệp vụ?

**Câu 3 — Redis Pub/Sub offline.** Subscriber mất kết nối 15 phút, trong lúc đó producer PUBLISH 100 notifications. Sau khi kết nối lại có thể nhận 100 thông báo cũ không?

**Câu 4 — SSE Last-Event-ID.** Một WebSocket/SSE gateway chỉ forward Redis Pub/Sub nhưng frontend gửi Last-Event-ID khi reconnect. Nó có phát lại các events bị mất không?

**Câu 5 — Source snapshot.** Một index mới được tạo sau khi MongoDB đã có 10 triệu Course documents. Chỉ watch từ lúc index tạo có xây lại toàn bộ index được không?

**Câu 6 — Oplog retention.** Indexer MongoDB down lâu hơn retention của log. ResumeAfter token cũ thất bại. Có nên bỏ token và bắt đầu tại hiện tại để pipeline xanh ngay không?

**Câu 7 — Full document lookup.** MongoDB UPDATE_LOOKUP của sự kiện update v18 trả document đã ở revision v19. Vì sao và consumer nên ghi version nào?

**Câu 8 — CDC vs event stream.** Một Debezium connector đọc log dữ liệu rồi publish các change records vào Kafka. Cơ chế nào là CDC, cơ chế nào là durable event stream?

**Câu 9 — Kafka group.** Search và Analytics dùng cùng một consumer group. Analytics không thấy một số events mà Search thấy. Tại sao?

**Câu 10 — Kafka partition order.** Producer gửi Course v18 và v19 lên các partitions khác nhau vì key thay đổi. Có bảo đảm consumer luôn áp v18 trước v19 không?

**Câu 11 — Kafka offset.** Worker cập nhật search thành công, crash trước khi commitSync. Điều gì xảy ra sau restart và consumer cần tính chất gì?

**Câu 12 — Early commit.** Worker commit offset ngay sau poll nhưng chưa ghi search. Nó crash. Rủi ro?

**Câu 13 — Redis XACK.** Worker XREADGROUP, cập nhật search thành công và XACK. XACK có xóa stream entry không?

**Câu 14 — Pending Redis entry.** Worker crash sau XREADGROUP nhưng trước XACK. Consumer mới chỉ dùng XREADGROUP với >. Có tự nhận lại pending đó không?

**Câu 15 — Redis durability.** Ứng dụng dùng XADD cho events quan trọng nhưng Redis không có persistence phù hợp. XADD trả thành công có đủ kết luận mất điện không làm mất event?

**Câu 16 — Dual write.** API cập nhật MongoDB rồi gửi Kafka. Crash giữa hai bước làm gì? Transactional outbox giúp như thế nào?

**Câu 17 — Relay duplicate.** Outbox relay gửi event lên broker thành công rồi crash trước khi đánh dấu SENT. Khi chạy lại điều gì có thể xảy ra?

**Câu 18 — Outbox transaction.** Developer insert outbox trước, commit, sau đó update Course ngoài transaction và update thất bại. Có đúng pattern không?

**Câu 19 — Checkpoint.** Change stream consumer lưu resume token rồi mới cập nhật Elasticsearch. Process crash giữa hai lệnh. Rủi ro nào?

**Câu 20 — Parallel processing.** Consumer xử lý record offsets 100, 101, 102 song song. Offset 102 xong trước, 101 lỗi. Có nên checkpoint sau 102?

**Câu 21 — Revisions.** Course v18 rồi v19. Worker v19 ghi trước; worker v18 chạy chậm ghi sau. Dùng giải pháp nào bảo vệ trạng thái cuối?

**Câu 22 — Delete.** v19 gỡ khóa học khỏi public index, sau đó replay v18 làm document hiện lại. Làm sao bảo vệ lâu dài?

**Câu 23 — Backfill race.** Snapshot job đọc v17, event consumer ghi v18, snapshot job đến muộn ghi v17. Cần gì?

**Câu 24 — Schema version.** Event schemaVersion=3 và aggregateRevision=100. Trường nào dùng kiểm tra decoder, trường nào dùng ordering business aggregate?

**Câu 25 — PII.** CDC connector publish nguyên MongoDB document chứa email và ghi chú nội bộ ra shared broker topic. Có nguy cơ gì và sửa thế nào?

**Câu 26 — Cache invalidation.** Ứng dụng chấp nhận cache stale tối đa 30 giây và có TTL tương ứng, dùng Pub/Sub để invalidate sớm. Có thể phù hợp không?

**Câu 27 — Authorization.** Course chuyển PRIVATE tại primary DB, search index trễ 5 giây. Endpoint download chỉ tin search hit. Đúng không?

**Câu 28 — End-to-end lag.** Outbox relay publish trong 20 ms nhưng consumer search chờ 15 phút và refresh sau đó. SLO “publish latency dưới 100 ms” có chứng minh UI mới nhất không?

**Câu 29 — DLQ.** Consumer đưa event mapping lỗi vào DLQ, ACK nguồn và tiếp tục. Tại sao không được đánh dấu projection đã đúng chỉ nhờ DLQ?

**Câu 30 — Recovery.** Kafka retention chỉ giữ 2 ngày nhưng consumer down 1 tuần. Hướng khôi phục khi không còn records cần đọc?

**Câu 31 — Kafka exactly-once.** Hệ dùng Kafka transactions cho producer, consumer vẫn cập nhật Neo4j ngoài Kafka transaction. Có thể khẳng định chính xác một lần xuyên cả hai không?

**Câu 32 — Redis Streams vs Pub/Sub.** Một nhóm cần nhiều consumers cùng nhóm chia công việc, ACK sau xử lý và recover worker crash. Redis nào phù hợp hơn và cần cấu hình gì?

**Câu 33 — Native change stream.** Hai consumers trực tiếp xem MongoDB change stream, mỗi bên có resume token. Làm thế nào tránh một consumer lag khiến mất khả năng resume?

**Câu 34 — CDC polling.** Một job dùng updatedAt > lastSeen để đồng bộ nhưng source hard-delete record. Vì sao nó có thể bỏ sót thao tác xóa?

**Câu 35 — Consumer lag.** Dashboard cho biết consumer lag=0 nhưng search chứa dữ liệu sai revision. Những điều gì có thể đã xảy ra?

**Câu 36 — Event ordering.** Vì sao eventId và timestamp không thể mặc định thay aggregateRevision hoặc source ordering key?

### Gợi ý trả lời

1. MongoDB Change Streams là **native change-stream API** và có thể được dùng làm **nguồn CDC**; nó không tự là một broker lưu lịch sử vô hạn, và record không mặc định là domain event.
2. CDC thấy **thao tác cập nhật ở storage**, có thể do migration, manual repair hoặc workflow khác; một domain event cần định nghĩa rõ ý nghĩa/nguyên nhân nghiệp vụ và commit boundary.
3. **Không.** Pub/Sub thường chỉ gửi tới subscriber đang kết nối; không có log lịch sử để replay khi subscriber reconnect.
4. **Không.** Last-Event-ID chỉ có ý nghĩa replay khi gateway/server có durable history theo ID; forward Pub/Sub đơn thuần không đủ.
5. **Không.** Live change feed chỉ có thay đổi trong cửa sổ theo dõi; cần snapshot/backfill từ nguồn và catch-up changes đúng thuật toán.
6. **Không nếu cần bảo đảm không mất.** Phát hiện gap, snapshot/rebuild/reconcile, catch up đúng watermark rồi mới báo pipeline healthy.
7. UPDATE_LOOKUP có thể đọc **current state sau event**, không phải immutable snapshot v18. Cần xác định revision của document thực tế và dùng version-aware processing hoặc event payload/preimages phù hợp.
8. **Debezium/log reader là CDC**, còn Kafka topic là kênh durable event stream theo cấu hình. CDC record và event log message có thể là cùng payload nhưng khác vai trò.
9. Trong cùng group, partitions được **phân phối** cho các consumers. Dùng groups riêng để mỗi projection nhận toàn bộ topic theo retention/assignment.
10. **Không.** Kafka ordering có phạm vi partition; chọn stable key cho aggregate và xử lý revision khi cần.
11. Record có thể được phát lại; index writer phải **idempotent/version-aware** bằng business ID, eventId/revision.
12. Offset vượt việc xử lý thực tế, crash có thể làm record **không được xử lý lại** theo group; rủi ro mất side effect.
13. **Không.** XACK đánh dấu acknowledged trong group, entry còn ở stream tới khi trim/delete.
14. **Không mặc định.** Pending cần xem qua PEL/reclaim, ví dụ XPENDING/XAUTOCLAIM theo Redis version/idle threshold.
15. **Không.** Cần Redis persistence/replication/failover/ack config có RPO phù hợp; chỉ XADD trả lời không đủ bảo đảm mọi sự cố.
16. Source đã commit nhưng event chưa publish, gây thiếu đồng bộ. **Outbox ghi thay đổi và event cùng source transaction**, relay sẽ phát sau commit.
17. Event có thể publish **lặp lại**. Consumer cần dedup/idempotency thay vì giả định relay exactly-once.
18. **Không.** Outbox và thay đổi nghiệp vụ phải nằm trong cùng transaction được source hỗ trợ; nếu không có event giả hoặc mất event.
19. Checkpoint được lưu quá sớm; crash khiến event không được replay nhưng search chưa cập nhật. Đặt checkpoint sau success và dự phòng retry duplicate.
20. **Không** nếu 101 chưa xong: checkpoint vượt nó tạo gap. Track contiguous progress theo partition/stream, xử lý partial failures.
21. Dùng **aggregateRevision tăng đơn điệu**, conditional compare-and-set/external versioning và deterministic search ID. Event cũ không thắng revision mới.
22. Dùng **durable delete watermark/tombstone**, source-state verification và replay/reindex protocol; không chỉ dựa version metadata tạm của search engine.
23. Dùng version-aware snapshot writes và live catch-up với watermark; chỉ áp snapshot khi không mới hơn current revision.
24. **schemaVersion** dùng chọn decoder/schema compatibility; **aggregateRevision** dùng version ordering trong một aggregate.
25. Rủi ro phát tán PII qua broker, logs, DLQ và backups. Whitelist projection fields, mask/loại dữ liệu, TLS/ACL, retention/xóa theo policy.
26. **Có thể.** Pub/Sub chỉ giúp refresh sớm, TTL/repair là cơ chế bảo vệ khi mất notification; xác nhận stale window thực sự đạt yêu cầu.
27. **Không.** Search là projection eventual; download phải xác nhận quyền/trạng thái hiện hành ở source-of-truth hoặc một hệ quyền có bảo đảm phù hợp.
28. **Không.** Publish latency đo T1/T2; người dùng nhìn thấy sau consumer apply và refresh T4. Đo end-to-end source-to-visible lag.
29. DLQ giữ message lỗi để repair, **không áp projection**. Phải xử lý lại hoặc có cơ chế consistency/fail-safe trước khi đánh dấu đúng.
30. Phải **rebuild từ source snapshot**, replay phần log còn nếu có, xử lý revision/delete và reconcile; không tự reset offset rồi giả không mất dữ liệu.
31. **Không.** Kafka transactions chỉ bảo đảm trong phạm vi Kafka được cấu hình; Neo4j side effect ngoài transaction cần idempotency/operationId/reconciliation.
32. **Redis Streams** phù hợp hơn: XREADGROUP/XACK/PEL/reclaim, nhưng cần persistence, retention, failover, bounded consumers và DLQ đúng cấu hình.
33. Monitor lag/oldest event từng consumer, tăng oplog window nếu cần, hoặc xuất sang durable broker với retention và recovery/reconcile phù hợp. Resume token của mỗi consumer vẫn có giới hạn.
34. Hard delete xóa bản ghi nên không còn row với updatedAt mới để polling nhìn thấy. Cần soft-delete/tombstone, CDC log hoặc delete feed có bảo đảm.
35. Có thể commit/checkpoint trước apply, bỏ qua poison event, sai schema/mapping, mất event giữa snapshot/live, áp stale version hoặc delete bị hồi sinh; reconcile theo IDs/revisions/deletes.
36. **eventId** nhận diện message; **timestamp** chịu clock skew và độ phân giải. AggregateRevision/log position có hợp đồng thứ tự rõ hơn theo đúng phạm vi.

## Ghi nhớ

**Change stream, CDC, event stream và thông báo không lưu bền mô tả những tầng và bảo đảm khác nhau.** Change stream là cách quan sát thay đổi từ database; CDC là kỹ thuật bắt thay đổi đã commit; durable event stream là kênh lưu giữ records với retention/checkpoint/replay; Redis Pub/Sub là ví dụ thông báo tức thời có thể mất khi subscriber offline. Trong ứng dụng Java kết hợp MongoDB, Redis, Cassandra, Neo4j và search index, hãy xác định trước **source-of-truth, điểm commit, mức mất dữ liệu cho phép, khả năng replay, event identity/version và thời gian recovery**. Với cập nhật quan trọng, thường cần **outbox hoặc CDC có checkpoint, durable transport khi phù hợp, idempotent/version-aware consumers, snapshot + catch-up, delete tombstones và reconciliation**. Cuối cùng, đo **source-to-visible lag**, phân quyền event/tenant và kiểm thử crash/reconnect/replay thay vì kết luận thành công chỉ vì publisher hay consumer đã nhận một message.
