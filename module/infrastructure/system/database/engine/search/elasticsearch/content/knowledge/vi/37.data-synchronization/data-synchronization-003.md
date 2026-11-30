# Transactional outbox, CDC và luồng sự kiện cập nhật

Bài học thuộc chương **Đồng bộ dữ liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Khi một nghiệp vụ cập nhật dữ liệu trong cơ sở dữ liệu quan hệ và đồng thời phải cập nhật Elasticsearch, ứng dụng thường gặp bài toán dual-write: ghi database thành công nhưng ghi Elasticsearch thất bại, hoặc ngược lại. Nếu hai thao tác không nằm trong cùng một transaction phân tán được quản lý chặt chẽ, hệ thống có thể tạo ra trạng thái lệch giữa nguồn dữ liệu chuẩn và search projection.

Transactional outbox kết hợp Change Data Capture (CDC) giải quyết phần lớn vấn đề này bằng cách ghi thay đổi nghiệp vụ và sự kiện vào cùng một database transaction, sau đó đọc sự kiện từ transaction log để chuyển qua message broker. Consumer cập nhật Elasticsearch theo cách idempotent, có kiểm soát thứ tự và có khả năng replay khi cần phục hồi.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích dual-write problem và vai trò của transactional outbox.
- Thiết kế outbox table cùng event envelope có version và schema.
- Ghi business data và outbox event trong cùng transaction.
- Phân biệt polling publisher với CDC dựa trên transaction log.
- Cấu hình Debezium Outbox Event Router và Kafka topic key.
- Xây dựng consumer cập nhật Elasticsearch bằng Bulk API.
- Xử lý duplicate, retry, out-of-order event và version conflict.
- Thiết kế delete/tombstone, dead-letter queue và replay.
- Theo dõi replication lag, Kafka lag và projection lag.
- Rebuild index từ snapshot kết hợp CDC mà không mất thay đổi.
- Vận hành schema evolution, retention, bảo mật và reconciliation.

## 1. Bài toán đồng bộ database và Elasticsearch

### 1.1. Database là nguồn dữ liệu chuẩn

Trong nhiều hệ thống, PostgreSQL hoặc MySQL quản lý giao dịch và ràng buộc nghiệp vụ. Elasticsearch giữ một projection được tối ưu cho tìm kiếm, lọc, sort và aggregation.

Ví dụ khi đơn hàng chuyển sang trạng thái PAID, hệ thống cần:

1. Cập nhật trạng thái đơn hàng trong database.
2. Cập nhật projection đơn hàng trong Elasticsearch.
3. Có thể phát thông báo cho billing, analytics hoặc notification service.

Database thường là source of truth. Elasticsearch là read model có thể tái tạo từ dữ liệu chuẩn và luồng sự kiện.

### 1.2. Dual-write tạo ra khoảng hở lỗi

Một đoạn code đơn giản có thể ghi hai hệ thống:

```java
@Transactional
public void markOrderPaid(String orderId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow();

    order.markPaid();
    orderRepository.save(order);

    elasticsearchOperations.save(
        OrderDocument.from(order)
    );
}
```

Annotation Transactional thường chỉ điều khiển transaction của database được cấu hình với transaction manager đó. Elasticsearch không tự tham gia cùng transaction quan hệ. Nếu database commit nhưng request Elasticsearch timeout, hai nơi lệch nhau. Nếu ghi Elasticsearch trước rồi database rollback, search projection có thể hiển thị trạng thái chưa từng được commit.

Các tình huống thường gặp:

| Thời điểm lỗi | Database | Elasticsearch | Hệ quả |
|---|---|---|---|
| DB commit, ES timeout | Đã cập nhật | Chưa cập nhật | Search dữ liệu cũ |
| ES ghi thành công, DB rollback | Không cập nhật | Đã cập nhật | Search hiển thị trạng thái ma |
| Ứng dụng crash giữa hai lệnh | Có thể đã commit | Không rõ | Không biết chắc phải retry phần nào |
| Retry cả nghiệp vụ | Có thể ghi lặp | Có thể ghi lặp | Duplicate event hoặc side effect |

Một distributed transaction có thể phối hợp nhiều resource nếu tất cả tham gia cùng protocol, nhưng Elasticsearch và nhiều message broker không phải lúc nào cũng phù hợp với mô hình XA/2PC. Outbox tránh yêu cầu một transaction bao trùm database, broker và search engine.

### 1.3. Luồng tổng thể

```mermaid
flowchart LR
    A["Business service"] -->|"one DB transaction"| B[("Business tables")]
    A -->|"same DB transaction"| C[("Outbox table")]
    C -->|"WAL / binlog CDC"| D["Debezium connector"]
    D --> E["Kafka topic"]
    E --> F["Projection consumer"]
    F -->|"Bulk API"| G[("Elasticsearch index")]
    F --> H["Retry / DLQ"]
    I["Monitoring and replay"] -.-> D
    I -.-> E
    I -.-> F
```

Database commit là ranh giới nguyên tử của business update và outbox record. CDC đọc transaction log đã commit rồi chuyển sự kiện sang Kafka. Consumer xây dựng projection trong Elasticsearch.

## 2. Transactional outbox hoạt động thế nào?

### 2.1. Ý tưởng cốt lõi

Thay vì ghi trực tiếp sang Elasticsearch trong transaction nghiệp vụ, ứng dụng ghi một outbox event vào cùng database transaction với thay đổi domain.

Nếu transaction rollback, cả business row và outbox row đều rollback. Nếu transaction commit, cả hai cùng tồn tại và CDC có thể đọc event sau đó.

Outbox không làm database và Elasticsearch trở thành một transaction nguyên tử. Nó tạo một nguồn sự kiện bền vững để hệ thống có thể chuyển tiếp và retry cho đến khi projection được cập nhật.

### 2.2. Outbox event là sự kiện nghiệp vụ

Nên ghi event thể hiện điều gì đã xảy ra, ví dụ:

- OrderPlaced.
- OrderPaid.
- OrderAddressChanged.
- ProductPriceChanged.
- CustomerDeactivated.

Tránh chỉ phát một thông báo chung chung như RowUpdated nếu consumer phải tự suy luận ý nghĩa nghiệp vụ từ cấu trúc bảng.

Event contract nên có đủ metadata để consumer xác định entity, thứ tự và cách diễn giải payload.

Một envelope thường có dạng:

```json
{
  "eventId": "01936a9e-3c88-7d40-a4ef-0c8c2f01b001",
  "eventType": "OrderPaid",
  "aggregateType": "Order",
  "aggregateId": "ORD-1001",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T10:15:30Z",
  "schemaVersion": 1,
  "payload": {
    "orderId": "ORD-1001",
    "customerId": "CUS-88",
    "status": "PAID",
    "total": 1250000,
    "currency": "VND"
  }
}
```

Các trường quan trọng:

| Trường | Mục đích |
|---|---|
| eventId | ID duy nhất để deduplicate và truy vết |
| eventType | Tên sự kiện nghiệp vụ |
| aggregateType | Loại thực thể phát sinh sự kiện |
| aggregateId | Khóa thực thể, thường dùng làm Kafka key |
| aggregateVersion | Version tăng đơn điệu theo aggregate |
| occurredAt | Thời điểm nghiệp vụ xảy ra |
| schemaVersion | Phiên bản event contract |
| payload | Dữ liệu consumer cần để cập nhật projection |

Không dùng timestamp làm version nếu hai event có thể cùng timestamp hoặc đồng hồ nguồn không đồng bộ. Aggregate version hoặc sequence do database/domain quản lý phù hợp hơn để kiểm soát thứ tự.

### 2.3. Event đầy đủ hay event tham chiếu?

Có hai cách phổ biến:

- **Event mang dữ liệu cần thiết:** payload chứa snapshot của phần dữ liệu mà consumer cần để tạo projection. Consumer không phải gọi ngược database.
- **Event chỉ mang ID:** consumer nhận ID rồi đọc lại entity từ source. Cách này giảm kích thước message nhưng có thể đọc trạng thái mới hơn event đang xử lý, làm mất ý nghĩa của thứ tự sự kiện.

Với projection cập nhật theo event, payload đủ dữ liệu thường giúp xử lý độc lập và replay ổn định hơn. Tuy nhiên, không nên đưa toàn bộ row hoặc thông tin nhạy cảm vào message nếu consumer không cần.

## 3. Thiết kế outbox table

### 3.1. Schema PostgreSQL mẫu

Debezium Outbox Event Router có convention cho các cột như id, aggregatetype, aggregateid, type và payload. Có thể mở rộng bảng với aggregate version, timestamp và trace context:

```sql
CREATE TABLE outbox_event (
    id                UUID PRIMARY KEY,
    aggregatetype     VARCHAR(255) NOT NULL,
    aggregateid       VARCHAR(255) NOT NULL,
    type              VARCHAR(255) NOT NULL,
    payload           JSONB NOT NULL,
    aggregate_version BIGINT NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    schema_version    INTEGER NOT NULL DEFAULT 1,
    trace_id          VARCHAR(64)
);

CREATE INDEX outbox_event_occurred_at_idx
    ON outbox_event (occurred_at);
```

Các cột theo convention giúp cấu hình Outbox Event Router đơn giản. Cột bổ sung có thể được đưa vào header hoặc envelope nếu connector được cấu hình tương ứng.

### 3.2. Quy tắc thiết kế

- `id` phải duy nhất và bất biến.
- `aggregateid` phải ổn định; dùng cùng ID cho các event của một aggregate.
- `aggregatetype` xác định nhóm topic hoặc routing rule.
- `type` mô tả event.
- `payload` phải tuân theo event schema đã công bố.
- `aggregate_version` tăng đơn điệu trong phạm vi aggregate.
- Event đã commit không được sửa nội dung.
- Outbox event chỉ được insert; tránh update row sau khi CDC đã phát.
- Retention/cleanup phải tính đến connector lag và khả năng replay.

Không dùng outbox như bảng trạng thái xử lý mà liên tục update cột `published=true` nếu đang dùng Debezium Outbox Event Router. Router kỳ vọng insert event; update có thể bị cảnh báo hoặc xử lý theo cấu hình invalid operation. CDC đã theo dõi vị trí transaction log, vì vậy không cần đánh dấu từng row là published theo cách polling truyền thống.

Outbox Event Router tự lọc các thao tác DELETE trên bảng outbox; cleanup row không được hiểu là một business delete event. Nếu consumer cần xóa Product hoặc Order khỏi projection, phải phát một event nghiệp vụ riêng như ProductDeleted trước khi cleanup outbox record.

### 3.3. Partition và retention

Outbox có thể tăng nhanh. Cần lập kế hoạch:

- Index theo thời gian nếu cần cleanup hoặc tra cứu vận hành.
- Partition theo tháng/ngày khi lượng event lớn và database hỗ trợ phù hợp.
- Xóa dữ liệu cũ sau khoảng retention đã xác định.
- Theo dõi dung lượng table, index và transaction log.
- Không cleanup chỉ dựa trên tuổi row nếu connector còn lag hoặc cần replay lịch sử.

Nếu dùng partitioned table, phải kiểm tra yêu cầu primary key/unique constraint của database và khả năng nhận diện table của connector. Đừng áp dụng partitioning trước khi đo kích thước và tốc độ tăng trưởng.

## 4. Ghi business data và outbox trong cùng transaction

### 4.1. Ví dụ service Java/Spring

Giả sử service cập nhật order và lưu outbox entity bằng cùng datasource và transaction manager:

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;
    private final ObjectMapper objectMapper;

    public OrderApplicationService(
        OrderRepository orderRepository,
        OutboxRepository outboxRepository,
        ObjectMapper objectMapper
    ) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void markPaid(String orderId) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow();

        order.markPaid();
        order.incrementVersion();

        orderRepository.save(order);

        OrderPaidPayload payload = new OrderPaidPayload(
            order.getId(),
            order.getCustomerId(),
            order.getStatus().name(),
            order.getTotal(),
            order.getVersion()
        );

        outboxRepository.save(new OutboxEvent(
            UUID.randomUUID(),
            "Order",
            order.getId(),
            "OrderPaid",
            toJson(payload),
            order.getVersion(),
            Instant.now()
        ));
    }

    private String toJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", e
            );
        }
    }
}
```

Nếu serialization lỗi, exception phải làm transaction rollback. Không bắt exception rồi tiếp tục commit business update khi outbox row chưa được ghi.

Hai repository phải dùng cùng database transaction manager. Nếu outbox ghi vào datasource khác, atomicity giữa business row và event không còn được bảo đảm.

Khi nhiều transaction có thể cập nhật cùng một aggregate, việc tăng version phải được bảo vệ bằng row lock, optimistic locking hoặc câu lệnh cập nhật nguyên tử. Không đọc version 6 ở hai transaction rồi để cả hai cùng phát event version 7. Nếu xảy ra lost update ở nguồn, external versioning phía Elasticsearch cũng không thể tự khôi phục thứ tự nghiệp vụ đã mất.

### 4.2. Ví dụ SQL cùng transaction

Có thể biểu diễn cùng ý tưởng bằng SQL:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1,
    updated_at = now()
WHERE id = 'ORD-1001';

INSERT INTO outbox_event (
    id,
    aggregatetype,
    aggregateid,
    type,
    payload,
    aggregate_version,
    occurred_at,
    schema_version
)
VALUES (
    '01936a9e-3c88-7d40-a4ef-0c8c2f01b001',
    'Order',
    'ORD-1001',
    'OrderPaid',
    '{"orderId":"ORD-1001","status":"PAID","total":1250000}',
    7,
    now(),
    1
);

COMMIT;
```

Trong code thực tế, payload và aggregate version nên được lấy từ kết quả cập nhật đã commit trong cùng transaction. Cần kiểm tra số row được update; nếu không có order phù hợp, không được phát OrderPaid.

### 4.3. Transaction boundary và event timing

Outbox row chỉ xuất hiện trong transaction log sau khi transaction commit. CDC không nên phát event của transaction đã rollback.

Không gọi Kafka producer trực tiếp trong transaction method rồi hy vọng database rollback sẽ thu hồi message. Message broker có transaction riêng và không tự đồng bộ với database transaction.

## 5. Polling publisher và CDC

### 5.1. Polling outbox

Một background worker định kỳ truy vấn các row chưa được đánh dấu đã gửi, khóa theo batch, publish Kafka rồi cập nhật trạng thái.

Ưu điểm:

- Dễ triển khai với database và broker phổ biến.
- Không cần đọc transaction log.
- Có thể kiểm soát batch và lịch chạy.

Nhược điểm:

- Phải quản lý lease/locking giữa nhiều worker.
- Polling tạo query định kỳ và độ trễ theo chu kỳ.
- Có cửa sổ lỗi giữa publish và đánh dấu đã gửi.
- Cần xử lý duplicate và cleanup state.

Polling publisher vẫn phải thiết kế at-least-once và idempotent. Nếu worker publish thành công nhưng crash trước khi cập nhật sent flag, event sẽ được gửi lại.

### 5.2. CDC đọc transaction log

Change Data Capture đọc thay đổi từ log của database thay vì quét bảng liên tục:

- PostgreSQL: logical decoding qua WAL, thường dùng plugin `pgoutput`.
- MySQL: binlog.
- SQL Server: transaction log/CDC mechanism.
- Oracle: redo log hoặc cơ chế CDC tương ứng.

Debezium là nền tảng CDC phổ biến, thường chạy qua Kafka Connect. Connector đọc transaction log, quản lý offset/LSN và phát change event lên Kafka.

### 5.3. Vì sao CDC phù hợp với outbox?

CDC giúp:

- Chỉ phát event từ transaction đã commit.
- Giảm polling query vào outbox table.
- Theo dõi thay đổi theo vị trí log.
- Phát hiện event mới với độ trễ thấp.
- Dễ mở rộng sang nhiều consumer độc lập qua Kafka.

CDC vẫn cần vận hành replication slot, log retention, connector offsets và schema evolution. Nếu connector dừng lâu, WAL/binlog có thể bị giữ lại làm database tăng dung lượng.

### 5.4. CDC trực tiếp bảng nghiệp vụ hay CDC outbox?

| Tiêu chí | CDC trực tiếp bảng nghiệp vụ | CDC outbox |
|---|---|---|
| Sự kiện | Thay đổi row/column | Sự kiện nghiệp vụ có tên |
| Coupling | Consumer phụ thuộc schema DB | Consumer phụ thuộc event contract |
| Ý nghĩa | Insert/update/delete kỹ thuật | OrderPaid, ProductPriceChanged |
| Join dữ liệu | Có thể cần ghép nhiều bảng | Payload có thể chứa dữ liệu cần thiết |
| Schema evolution | Dễ ảnh hưởng consumer khi đổi bảng | Có thể version event độc lập |
| Phù hợp | Đồng bộ row hoặc data lake | Tích hợp service và cập nhật projection |

CDC trực tiếp có thể phù hợp khi xây dựng replica dữ liệu hoặc pipeline phân tích theo schema nguồn. Với sự kiện nghiệp vụ, outbox thường thể hiện contract rõ ràng hơn.

## 6. Debezium Outbox Event Router

### 6.1. Convention của Outbox Event Router

Debezium Outbox Event Router (SMT) đọc change event từ outbox table và chuyển thành message có cấu trúc phù hợp.

Convention phổ biến:

| Cột | Ý nghĩa trong message |
|---|---|
| id | Event ID, thường được đưa vào header `id` |
| aggregatetype | Dùng để định tuyến topic |
| aggregateid | Kafka message key |
| type | Event type |
| payload | Message value hoặc phần payload của envelope |

Mặc định, topic được đặt theo dạng `outbox.event.<aggregatetype>`. Kafka key dùng aggregateid giúp các event cùng aggregate đi vào cùng partition khi partitioner mặc định theo key được sử dụng. Điều này hỗ trợ giữ thứ tự trong phạm vi aggregate.

### 6.2. Ví dụ cấu hình PostgreSQL connector

Đây là cấu hình minh họa cho Kafka Connect với Debezium PostgreSQL Connector. Các trường password, plugin version, publication, replication slot và converter phải được cấu hình theo môi trường thực tế:

```json
{
  "name": "orders-outbox-connector",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium",
    "database.password": "<INJECT_FROM_SECRET_PROVIDER>",
    "database.dbname": "orders",
    "topic.prefix": "commerce",
    "plugin.name": "pgoutput",
    "slot.name": "orders_outbox_slot",
    "publication.name": "orders_outbox_publication",
    "table.include.list": "public.outbox_event",
    "tombstones.on.delete": "false",
    "transforms": "outbox",
    "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter",
    "transforms.outbox.table.field.event.id": "id",
    "transforms.outbox.table.field.event.key": "aggregateid",
    "transforms.outbox.table.field.event.payload": "payload",
    "transforms.outbox.route.by.field": "aggregatetype"
  }
}
```

Đây là cấu hình mẫu, không phải file production hoàn chỉnh. Kiểm tra tên property theo phiên bản Debezium đang triển khai, Kafka Connect converter, plugin và cơ chế quản lý secret. Không commit password thật vào connector config.

### 6.3. Điều kiện phía PostgreSQL

Vận hành logical decoding thường cần:

- `wal_level=logical`.
- Số lượng `max_replication_slots` và `max_wal_senders` đủ.
- Replication slot riêng cho connector.
- Publication bao gồm bảng outbox.
- Database user có quyền đọc schema/table và quyền replication phù hợp.
- Giám sát WAL retained bởi replication slot.

Replication slot giúp connector tiếp tục từ vị trí đã lưu, nhưng slot bị bỏ quên có thể giữ WAL lâu dài. Theo dõi khoảng cách giữa current WAL LSN và confirmed flush LSN, dung lượng WAL và trạng thái connector.

Khi bootstrap connector hoặc thay đổi offset/snapshot mode, xác định rõ cách xử lý các row outbox đã tồn tại. Kiểm thử snapshot policy trong môi trường lab và bảo đảm consumer có idempotency trước khi cho connector phát lại dữ liệu cũ.

### 6.4. Topic key và thứ tự

Outbox Event Router mặc định dùng aggregateid làm Kafka key. Đây là lựa chọn quan trọng:

- Event của cùng aggregate thường vào cùng partition.
- Kafka bảo đảm thứ tự trong một partition.
- Kafka không bảo đảm thứ tự toàn cục giữa các partition.
- Nếu key thay đổi hoặc partition count thay đổi, mapping key-to-partition có thể thay đổi theo partitioner.

Nếu consumer cần xử lý theo thứ tự của một order, tất cả event của order đó phải có cùng key và consumer không được xử lý song song các event của cùng partition theo cách làm đảo thứ tự.

### 6.5. Payload và schema

Outbox Event Router có thể chuyển payload JSON, Avro hoặc format được converter hỗ trợ. Với JSONB, payload thường được truyền như JSON. Nếu dùng Avro hoặc schema registry, cần quản lý schema compatibility và serializer/converter tương ứng.

Đặt `schemaVersion` trong event envelope hoặc dùng schema registry để consumer biết cách giải mã. Khi thêm field mới, ưu tiên thay đổi backward-compatible: consumer cũ bỏ qua field lạ và consumer mới có default hợp lý cho field vắng mặt.

## 7. Consumer cập nhật Elasticsearch

### 7.1. Projection consumer

Consumer đọc event từ Kafka, xác thực schema, chuyển payload thành document và ghi vào Elasticsearch. Một consumer thường có các bước:

1. Parse event envelope.
2. Kiểm tra eventId, aggregateId và aggregateVersion.
3. Kiểm tra schemaVersion/eventType được hỗ trợ.
4. Xây dựng document projection.
5. Ghi bằng Bulk API.
6. Phân loại kết quả từng item.
7. Retry lỗi tạm thời hoặc đưa poison event vào DLQ.
8. Chỉ commit Kafka offset sau khi mọi event trước offset đó đã được xử lý an toàn.

Consumer nên tách logic xử lý event khỏi transport Kafka để có thể kiểm thử bằng event fixture và replay độc lập.

### 7.2. Dùng aggregateId làm Elasticsearch _id

Với projection đại diện cho trạng thái hiện tại của một order, dùng aggregateId làm `_id`:

```http
POST /_bulk?require_alias=true
{"index":{"_index":"orders-write","_id":"ORD-1001","version":7,"version_type":"external"}}
{"orderId":"ORD-1001","status":"PAID","total":1250000,"aggregateVersion":7,"updatedAt":"2026-11-29T10:15:30Z"}
```

Dùng cùng `_id` khiến event lặp không tạo nhiều document. `require_alias=true` yêu cầu action nhắm qua alias; nhờ đó producer không ghi nhầm vào physical index trong quá trình rollover hoặc rebuild.

Nếu muốn lưu event history thay vì trạng thái hiện tại, `_id` nên là eventId hoặc một khóa duy nhất cho event. Chọn document identity theo mục đích projection.

### 7.3. Bulk API và kết quả từng item

Bulk API giảm round-trip và phù hợp với consumer xử lý batch. Tuy nhiên, HTTP response thành công không có nghĩa mọi item đều thành công. Consumer phải đọc `errors` và kết quả từng item.

```http
POST /_bulk?require_alias=true
{"index":{"_index":"orders-write","_id":"ORD-1001","version":7,"version_type":"external"}}
{"orderId":"ORD-1001","status":"PAID","aggregateVersion":7}
{"index":{"_index":"orders-write","_id":"ORD-1002","version":4,"version_type":"external"}}
{"orderId":"ORD-1002","status":"SHIPPED","aggregateVersion":4}
```

Phân loại lỗi:

| Lỗi item | Hướng xử lý |
|---|---|
| 2xx created/updated | Đã xử lý |
| 409 version conflict | Có thể là event cũ hoặc duplicate; kiểm tra version/ordering |
| 429 rejected execution | Retry có backoff và giới hạn concurrency |
| 5xx/transient unavailable | Retry có giới hạn, giữ offset chưa commit |
| 400 mapping/parsing | Poison event; đưa DLQ và cảnh báo |
| 401/403 | Lỗi cấu hình credential/privilege; dừng hoặc mở circuit |

Không retry vô hạn lỗi mapping hoặc schema. Một poison event không được làm mất dữ liệu; phải lưu đủ event, topic, partition, offset, key, headers, exception và số lần retry trong DLQ.

## 8. Idempotency và duplicate delivery

### 8.1. Vì sao duplicate là bình thường?

Consumer có thể ghi Elasticsearch thành công rồi crash trước khi commit Kafka offset. Khi restart, Kafka phát lại event đó. Đây là hành vi bình thường của at-least-once processing.

Không thể mặc định có exactly-once end-to-end giữa database, Kafka và Elasticsearch chỉ vì bật Kafka idempotent producer hoặc transaction. Các hệ thống có transaction boundary riêng.

### 8.2. Idempotent projection

Một projection consumer nên:

- Dùng document ID ổn định.
- Ghi kết quả theo kiểu thay thế trạng thái có thể lặp lại.
- Dùng aggregateVersion để loại event cũ.
- Deduplicate eventId nếu event tạo side effect ngoài Elasticsearch.
- Chỉ commit offset sau khi Elasticsearch xác nhận ghi thành công hoặc event được phân loại là duplicate/stale hợp lệ.

Nếu cùng một event được xử lý nhiều lần, kết quả projection cuối cùng phải giống nhau.

### 8.3. External versioning

Elasticsearch hỗ trợ external versioning trên thao tác index/delete. Với `version_type=external`, document chỉ được ghi khi version từ event lớn hơn version hiện tại. Điều này giúp event cũ đến sau không ghi đè dữ liệu mới hơn.

```http
PUT /orders-v1/_doc/ORD-1001?version=7&version_type=external
{
  "orderId": "ORD-1001",
  "status": "PAID",
  "aggregateVersion": 7
}
```

Khi event version 6 đến sau version 7, Elasticsearch trả version conflict thay vì ghi đè projection mới hơn.

`external_gte` cho phép version bằng nhau hoặc lớn hơn. Cách này chỉ nên dùng khi cùng một version luôn đại diện cho cùng payload bất biến; nếu hai payload khác nhau cùng version, lần ghi sau có thể ghi đè dữ liệu trước.

External versioning có ý nghĩa khi version được tạo và tăng ở nguồn dữ liệu chuẩn, không phải sequence tự tăng riêng ở từng consumer.

### 8.4. Phân biệt stale event với conflict thật

Không coi mọi 409 là thành công một cách mù quáng. Có thể đọc version hiện tại hoặc đối chiếu aggregateVersion trong document:

- Version đích lớn hơn event: event cũ, có thể đánh dấu stale/duplicate.
- Version đích bằng event và eventId/payload tương ứng: duplicate.
- Version bằng nhau nhưng payload khác: lỗi contract hoặc nguồn version.
- Version đích thấp hơn nhưng vẫn conflict: kiểm tra request và cơ chế concurrency.

Ghi metric cho stale event và conflict bất thường để phát hiện producer tạo version sai.

## 9. Thứ tự sự kiện và cập nhật ngoài thứ tự

### 9.1. Kafka ordering chỉ theo partition

Kafka giữ thứ tự record trong một partition. Nếu cùng aggregateId luôn dùng cùng key, các event của aggregate đó được đưa vào cùng partition.

Tuy vậy, thứ tự vẫn có thể bị ảnh hưởng bởi:

- Nhiều producer phát event đồng thời.
- Consumer xử lý song song các record trong cùng partition.
- Retry một event trong khi các event sau tiếp tục chạy.
- Rebalance và replay.
- Topic partition count thay đổi.

Vì vậy, Kafka key là một lớp hỗ trợ ordering, còn aggregateVersion là hàng rào kiểm soát thứ tự ở tầng projection.

### 9.2. Version phải được cấp ở nguồn

Trong cùng transaction cập nhật aggregate, tăng version và ghi cùng version vào outbox. Ví dụ order version 7 phát OrderPaid, version 8 phát OrderShipped.

Không tạo version ở consumer bằng cách cộng một đơn vị mỗi lần nhận event. Duplicate hoặc replay sẽ làm version tăng sai và không thể so sánh với thứ tự nguồn.

### 9.3. Full-state event và delta event

- **Full-state event:** chứa snapshot trạng thái projection sau thay đổi. Nếu event mới đến trước event cũ, external versioning có thể loại event cũ.
- **Delta event:** chỉ chứa thay đổi như tăng quantity thêm 1 hoặc cộng amount. Nếu xử lý sai thứ tự hoặc lặp event, kết quả có thể sai.

Với Elasticsearch search projection, full-state event thường đơn giản và dễ idempotent hơn. Delta event cần sequence, dedupe bền vững và logic áp dụng event chính xác.

## 10. Delete event và tombstone

### 10.1. Xóa thực thể trong nguồn

Khi order hoặc product bị xóa, cần phát event có ý nghĩa như ProductDeleted. Consumer phải xóa hoặc đánh dấu document đích.

Nếu chỉ phát event sau khi xóa row mà payload không có aggregateId/version, consumer có thể không biết document nào cần xóa. Do đó, event xóa cần giữ khóa và version của aggregate.

### 10.2. Soft-delete/tombstone document

Một cách an toàn cho projection là ghi tombstone document:

```http
PUT /products-write/_doc/PRD-1001?version=12&version_type=external
{
  "productId": "PRD-1001",
  "aggregateVersion": 12,
  "deleted": true,
  "deletedAt": "2026-11-29T11:00:00Z"
}
```

Search query của ứng dụng loại document có `deleted=true`. Cách dùng `must_not term deleted:true` vẫn giữ các document cũ chưa có field deleted; nếu dùng `term deleted:false`, phải bảo đảm mọi document hiện hữu đều được backfill giá trị false. Tombstone giữ lại version để event cũ đến sau không tái tạo document đã xóa.

Có thể cleanup tombstone sau thời gian đủ dài, nhưng phải tính tới replay window, Kafka retention và snapshot/rebuild. Nếu xóa tombstone quá sớm, event cũ có thể tạo lại document.

### 10.3. Physical delete

Bulk API hỗ trợ delete action với version/version_type. Tuy nhiên, Elasticsearch chỉ giữ delete-version tombstone trong một khoảng thời gian cấu hình được. Sau khi thông tin xóa hết hạn, một event cũ có thể tạo lại document nếu consumer replay không còn biết version xóa.

Với hệ thống có khả năng replay dài ngày, soft-delete tombstone hoặc deletion ledger bền vững thường dễ kiểm soát hơn physical delete đơn thuần.

## 11. Retry, DLQ và replay

### 11.1. Retry theo loại lỗi

Retry có backoff cho lỗi tạm thời như 429, 502, 503 hoặc network timeout. Nên có exponential backoff, jitter và giới hạn số lần retry.

Không retry liên tục:

- Mapping exception do field sai kiểu.
- Event schema không hỗ trợ.
- Document vượt giới hạn hoặc malformed.
- Authorization failure.
- Version conflict đã được xác định là stale.

### 11.2. Dead-letter queue

Khi event không thể xử lý sau chính sách retry, lưu vào DLQ. Một record DLQ nên có:

- Event envelope gốc.
- Topic, partition, offset và Kafka key.
- Event ID và aggregate ID/version.
- Lỗi và stack/context cần thiết.
- Thời điểm thất bại và retry count.
- Consumer version và schema version.

DLQ cần quyền truy cập, retention và quy trình sửa/replay. Payload có thể chứa dữ liệu nhạy cảm nên phải mã hóa và giới hạn quyền đọc.

### 11.3. Replay có kiểm soát

Trước khi replay:

1. Xác định lỗi gốc đã được sửa.
2. Xác định event có stale hay không.
3. Giữ nguyên eventId, aggregateId và aggregateVersion.
4. Không phát lại bằng một version mới tự tạo.
5. Replay theo aggregate key nếu ordering quan trọng.
6. Theo dõi version conflict và projection lag.
7. Đánh dấu DLQ record đã xử lý sau khi kết quả được xác minh.

Không replay toàn bộ DLQ vào production một cách đồng loạt nếu chưa ước lượng tải Elasticsearch và khả năng ảnh hưởng consumer đang chạy.

## 12. Commit Kafka offset đúng thời điểm

### 12.1. Ghi ES trước, commit offset sau

Với consumer thủ công, thứ tự cơ bản:

```text
poll Kafka records
validate and transform event
write event to Elasticsearch
wait for per-item bulk results
commit offset only after safe completion
```

Nếu commit offset trước khi Elasticsearch xác nhận, consumer crash có thể làm event bị bỏ qua vĩnh viễn. Nếu ghi ES xong nhưng chưa commit, event có thể được phát lại; idempotency và external versioning xử lý trường hợp đó.

### 12.2. Xử lý batch và offset theo partition

Một poll có thể trả record từ nhiều partition. Chỉ commit offset đã xử lý liên tục theo thứ tự trong từng partition.

Nếu record offset 12 lỗi nhưng offset 13 đã ghi thành công, không commit tới 14 nếu làm như vậy sẽ bỏ qua offset 12 khi restart. Có thể tạm dừng partition, retry/DLQ record lỗi rồi tiếp tục commit theo contiguous completed offset.

Nếu xử lý song song, cần giữ trạng thái completion theo partition và tránh để record sau được commit vượt qua record trước chưa hoàn tất.

### 12.3. Consumer rebalance

Khi partition được thu hồi và giao cho consumer khác:

- Dừng nhận thêm công việc từ partition sắp mất.
- Chờ hoặc hủy xử lý đang chạy theo chính sách.
- Commit offset cuối cùng đã hoàn tất an toàn.
- Không commit record đang còn Bulk request chưa xác nhận.
- Bảo đảm worker mới có thể xử lý lại event chưa commit.

Dùng cooperative rebalancing hoặc cấu hình phù hợp có thể giảm gián đoạn, nhưng không thay thế idempotent processing.

## 13. Rebuild Elasticsearch index từ snapshot và CDC

### 13.1. Vì sao cần rebuild?

Projection có thể cần rebuild khi:

- Mapping thay đổi không tương thích.
- Logic transform event thay đổi.
- Index bị hỏng hoặc dữ liệu bị xóa nhầm.
- Cần chuyển sang shard layout mới.
- Cần backfill field hoặc tái tính toán dữ liệu.

Không nên phụ thuộc vào việc replay Kafka vô thời hạn. Kafka retention có giới hạn và topic có thể không chứa toàn bộ lịch sử cần thiết.

### 13.2. Tạo index version mới

Tạo index mới với mapping, settings và lifecycle đã kiểm tra:

```http
PUT /orders-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "orderId": { "type": "keyword" },
      "status": { "type": "keyword" },
      "aggregateVersion": { "type": "long" },
      "updatedAt": { "type": "date" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

Consumer cần hỗ trợ destination alias hoặc cấu hình target index để có thể nạp dữ liệu vào index mới mà không sửa business service.

### 13.3. Đồng bộ snapshot với CDC

Một quy trình rebuild phải xác định ranh giới nhất quán giữa snapshot và event stream. Nếu export database trước rồi mới bật CDC, thay đổi xảy ra ở khoảng giữa có thể bị mất. Nếu replay CDC rồi ghi snapshot cũ đè lên projection mới, dữ liệu có thể lùi version.

Một cách tiếp cận:

1. Tạo index đích mới.
2. Bắt đầu hoặc xác định CDC stream tại một LSN/offset có thể khôi phục.
3. Lấy consistent snapshot của dữ liệu nguồn theo chiến lược được database/CDC connector hỗ trợ.
4. Nạp snapshot vào index mới với aggregateVersion nguồn.
5. Phát lại CDC sau ranh giới snapshot vào cùng index.
6. Dùng external versioning để event có version cao hơn thắng snapshot cũ.
7. Chờ consumer lag về mức chấp nhận được.
8. Reconcile số lượng và dữ liệu mẫu.
9. Swap read alias nguyên tử sang index mới.
10. Giữ index cũ trong cửa sổ rollback.

Debezium có cơ chế snapshot và offset riêng theo connector. Khi dùng snapshot mode, hãy hiểu rõ connector sẽ snapshot bảng nào, bắt đầu streaming ở vị trí nào và cách resume sau restart. Không tự giả định một lần export SQL thông thường đã đồng bộ với LSN.

### 13.4. Alias cutover

Dùng một Update Aliases request để chuyển read alias:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-v1",
        "alias": "orders-read"
      }
    },
    {
      "add": {
        "index": "orders-v2",
        "alias": "orders-read"
      }
    }
  ]
}
```

Alias update được áp dụng nguyên tử trong cluster metadata. Trước cutover, kiểm tra index mới đã có đủ dữ liệu và consumer có thể tiếp tục ghi đúng destination sau khi đổi alias.

## 14. Event schema evolution

### 14.1. Version hóa event

Event schema có thể thay đổi theo thời gian. Hãy định nghĩa rõ:

- Event type.
- Schema version.
- Required/optional fields.
- Default value.
- Semantic meaning của từng field.
- Compatibility policy.

Ví dụ thêm trường `paymentMethod` có thể backward-compatible nếu consumer cũ bỏ qua field lạ. Đổi `total` từ đơn vị đồng sang đơn vị xu mà không đổi tên hoặc version có thể làm consumer hiểu sai dữ liệu.

### 14.2. Consumer upcasting

Consumer có thể chuyển event schema cũ về model nội bộ hiện tại bằng upcaster:

- Version 1 không có currency: gán default đã được định nghĩa.
- Version 2 có currency: đọc trực tiếp.
- Version 3 đổi cấu trúc address: chuyển sang canonical address model.

Không dùng suy đoán tùy tiện để chuyển dữ liệu cũ. Quy tắc upcast cần deterministic và có test fixture cho từng version.

### 14.3. Topic và schema registry

Với nhiều producer/consumer, schema registry giúp quản lý compatibility. Cần quyết định compatibility mode phù hợp với thứ tự triển khai producer và consumer.

Không thay đổi schema event chỉ vì mapping Elasticsearch đổi. Event contract phản ánh nghiệp vụ; projection mapping là quyết định riêng của consumer.

## 15. Monitoring và đo projection lag

### 15.1. Các tầng cần quan sát

| Thành phần | Chỉ số |
|---|---|
| Database | Transaction rate, outbox insert rate, WAL/binlog growth |
| Replication slot | Retained WAL, confirmed flush LSN, slot lag |
| Debezium | Connector/task state, source lag, snapshot progress, errors |
| Kafka | Topic throughput, partition distribution, consumer lag |
| Consumer | Records processed, retry, DLQ, rebalance, processing latency |
| Elasticsearch | Bulk latency, item failures, 429, indexing pressure, cluster health |
| Projection | Event age, source version so với destination version, missing aggregate |

### 15.2. Định nghĩa projection lag

Một phép đo đơn giản:

```text
projection_lag =
    elasticsearch_applied_at - event_occurred_at
```

Nên đo thêm thời gian từ database commit đến Kafka publish và Kafka publish đến Elasticsearch apply. `occurredAt` có thể phản ánh thời điểm nghiệp vụ, không phải thời điểm commit; dùng CDC source timestamp hoặc commit timestamp nếu cần phân rã chính xác từng chặng.

Theo dõi percentile p50/p95/p99 thay vì chỉ trung bình. Một số aggregate có thể bị chậm lâu do poison event hoặc partition nóng dù lag trung bình vẫn thấp.

### 15.3. Cảnh báo

Thiết lập cảnh báo cho:

- Connector task FAILED hoặc không tiến LSN.
- Replication slot giữ WAL vượt ngưỡng.
- Kafka consumer lag tăng liên tục.
- DLQ rate lớn hơn 0 hoặc tăng đột biến.
- Elasticsearch bulk 429/5xx tăng.
- Projection lag vượt SLA.
- Event version gap hoặc conflict bất thường.
- Destination index bị read-only hoặc cluster red.

## 16. Bảo mật và quyền dữ liệu

- Dùng database role riêng cho ứng dụng và Debezium.
- Cấp quyền replication và đọc bảng cần thiết ở mức tối thiểu.
- Mã hóa kết nối database, Kafka và Elasticsearch.
- Quản lý credential qua secret manager.
- Không đưa password vào connector config được commit.
- Loại bỏ hoặc token hóa PII không cần thiết trong event payload.
- Giới hạn quyền consumer ghi vào đúng Elasticsearch alias/index.
- Dùng `require_alias=true` khi bulk write để ngăn ghi nhầm physical index.
- Bảo vệ DLQ vì nó chứa payload và lỗi gốc.
- Ghi audit cho thao tác replay, rebuild và đổi alias.

Outbox có thể chứa dữ liệu nhạy cảm được copy từ domain. Cần xác định retention, encryption at rest, quyền truy cập và quy trình xóa theo chính sách dữ liệu.

## 17. Các lựa chọn kiến trúc

| Kiến trúc | Ưu điểm | Giới hạn |
|---|---|---|
| App dual-write DB + ES | Dễ bắt đầu | Không nguyên tử, dễ lệch dữ liệu |
| Transactional outbox + polling | Không cần CDC connector | Polling, locking và publish/mark race |
| Transactional outbox + Debezium + Kafka | Durable stream, fan-out, replay, CDC offset | Nhiều thành phần cần vận hành |
| CDC trực tiếp bảng nghiệp vụ | Tốt cho row replication/data lake | Coupling với schema DB, thiếu domain intent |
| DB transaction + after-commit callback | Đơn giản cho tác vụ phụ | Process crash sau commit có thể mất callback nếu không có durable queue |

Không có lựa chọn duy nhất cho mọi hệ thống. Với nghiệp vụ cần đồng bộ đáng tin cậy và nhiều consumer, outbox + CDC thường đáng cân nhắc. Với ứng dụng nhỏ và yêu cầu đơn giản, polling outbox có thể đủ.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Business row có nhưng không có event | Outbox không cùng transaction hoặc code path bỏ qua insert | Kiểm tra transaction manager và mọi nhánh nghiệp vụ |
| Event xuất hiện trùng | Consumer crash trước commit offset hoặc connector replay | Dùng eventId, document ID và version |
| Event bị đảo thứ tự | Key không ổn định, nhiều partition hoặc xử lý song song | Dùng aggregateId làm key và aggregateVersion |
| Connector không tiến LSN | Replication slot, permission hoặc task lỗi | Kiểm tra connector logs, slot và PostgreSQL |
| WAL tăng liên tục | Slot giữ log vì connector dừng/lag | Khôi phục connector hoặc xử lý slot theo runbook |
| Kafka lag tăng | Consumer chậm, partition nóng hoặc ES overload | Scale consumer, batch phù hợp, backpressure |
| Bulk có HTTP 200 nhưng dữ liệu thiếu | Một số bulk item thất bại | Đọc từng item và retry/DLQ |
| 409 version conflict tăng | Event cũ, duplicate hoặc version source sai | So sánh aggregateVersion và eventId |
| Document bị hồi sinh sau delete | Tombstone bị xóa quá sớm hoặc delete không version-aware | Dùng soft-delete tombstone và replay policy |
| Rebuild thiếu thay đổi | Snapshot và CDC không có boundary nhất quán | Phối hợp snapshot/LSN và replay |
| Consumer poison event lặp mãi | Mapping hoặc schema incompatibility | DLQ, sửa contract/mapper rồi replay |
| Alias cutover gây gián đoạn ghi | Consumer ghi physical index hoặc alias chưa có write index | Dùng alias ổn định và smoke test trước cutover |

## 19. Bài thực hành end-to-end

Xây dựng pipeline đồng bộ đơn hàng từ PostgreSQL sang Elasticsearch.

### 19.1. Chuẩn bị database

Tạo bảng orders và outbox_event. Outbox chứa eventId, aggregateType, aggregateId, type, payload, aggregateVersion và occurredAt.

### 19.2. Tạo transaction nghiệp vụ

Viết service `markPaid`:

1. Đọc order.
2. Chuyển trạng thái sang PAID.
3. Tăng aggregate version.
4. Lưu order.
5. Tạo OrderPaid payload.
6. Insert outbox event.
7. Commit một transaction.

Thử gây exception sau khi insert outbox nhưng trước commit và xác minh cả hai thay đổi rollback.

### 19.3. Cấu hình Debezium

1. Bật logical replication ở PostgreSQL lab.
2. Tạo replication role, publication và slot.
3. Đăng ký PostgreSQL connector.
4. Cấu hình table include list cho outbox.
5. Bật Outbox Event Router.
6. Xác minh topic `outbox.event.Order`.
7. Kiểm tra message key là aggregateId và header có event ID.

### 19.4. Xây dựng consumer

1. Consume OrderPaid event.
2. Validate event schema.
3. Map payload sang OrderDocument.
4. Index qua alias `orders-write`.
5. Dùng aggregateVersion với external versioning.
6. Commit offset sau khi mọi bulk item được xử lý.
7. Tạo tình huống duplicate và xác minh document không bị nhân đôi.
8. Phát event version 8 trước version 7 và xác minh version 7 không ghi đè.
9. Tạo mapping failure để kiểm thử DLQ.

### 19.5. Rebuild và cutover

1. Tạo `orders-v2`.
2. Nạp snapshot với source aggregateVersion.
3. Replay CDC sau snapshot boundary.
4. Đợi consumer lag về ngưỡng chấp nhận được.
5. So sánh count và sample document.
6. Swap `orders-read` sang `orders-v2`.
7. Kiểm tra truy vấn ứng dụng.
8. Giữ `orders-v1` trong cửa sổ rollback.

### 19.6. Kịch bản lỗi cần thử

- Kill application sau khi database commit.
- Restart Debezium connector.
- Dừng Kafka consumer trước khi commit offset.
- Làm Elasticsearch trả 429.
- Gửi duplicate event.
- Gửi event out-of-order.
- Gửi event có schemaVersion không hỗ trợ.
- Replay DLQ sau khi sửa lỗi.
- Tạo tombstone rồi replay event cũ.
- Rebuild index trong khi nguồn vẫn tiếp tục có giao dịch mới.

## 20. Checklist production

- [ ] Database là source of truth và projection Elasticsearch có thể rebuild.
- [ ] Business update và outbox insert nằm trong cùng DB transaction.
- [ ] Event có eventId duy nhất, aggregateId và aggregateVersion.
- [ ] Event payload có schemaVersion và contract rõ ràng.
- [ ] Outbox row bất biến, chỉ insert theo convention của router.
- [ ] Đã chọn polling hay CDC dựa trên tải và yêu cầu vận hành.
- [ ] Debezium connector có replication slot/publication/permission phù hợp.
- [ ] Outbox Event Router dùng aggregateId làm Kafka key.
- [ ] Consumer idempotent và xử lý duplicate.
- [ ] Version nguồn bảo vệ projection khỏi event cũ.
- [ ] Bulk item errors được xử lý riêng, không chỉ kiểm tra HTTP status.
- [ ] Kafka offset chỉ commit sau khi record được xử lý an toàn.
- [ ] Retry có backoff; poison event có DLQ và replay runbook.
- [ ] Delete event có version/tombstone strategy.
- [ ] Snapshot rebuild được phối hợp với CDC boundary/LSN.
- [ ] Destination được kiểm chứng trước alias cutover.
- [ ] Có reconciliation giữa source và projection.
- [ ] Theo dõi WAL, connector lag, Kafka lag, DLQ và projection lag.
- [ ] Event payload và DLQ được bảo vệ như dữ liệu nghiệp vụ.
- [ ] Có runbook cho connector restart, replay, rebuild và rollback.

## 21. Câu hỏi ôn tập

1. Vì sao ghi database rồi ghi Elasticsearch trong cùng method không tạo thành một transaction nguyên tử?
2. Transactional outbox bảo đảm điều gì khi business transaction commit hoặc rollback?
3. Vì sao event nên mô tả hành động nghiệp vụ thay vì chỉ phát row update?
4. CDC đọc WAL/binlog khác polling table ở điểm nào?
5. Debezium Outbox Event Router sử dụng aggregateid làm Kafka key để làm gì?
6. Kafka bảo đảm ordering ở phạm vi nào?
7. Vì sao consumer phải chấp nhận duplicate delivery?
8. AggregateVersion giúp bảo vệ projection ra sao?
9. Khác biệt giữa external và external_gte versioning là gì?
10. Vì sao soft-delete tombstone hữu ích khi replay event cũ?
11. Vì sao HTTP 200 của Bulk API chưa đủ để commit offset?
12. Tại sao phải commit offset sau khi Elasticsearch xác nhận?
13. Làm thế nào xử lý offset khi một record trong batch lỗi?
14. Vì sao snapshot và CDC cần một ranh giới nhất quán?
15. Cần theo dõi chỉ số nào để phát hiện projection lag?
16. Khi nào nên dùng DLQ và điều kiện để replay event là gì?

## 22. Tài liệu tham khảo

- [Debezium Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [Debezium PostgreSQL Connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
- [Debezium Architecture](https://debezium.io/documentation/reference/stable/architecture.html)
- [Elasticsearch Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elasticsearch Index API and versioning](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index)
- [Elasticsearch Delete API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete)
- [Kafka Consumer configuration](https://kafka.apache.org/documentation/#consumerconfigs)
- [Kafka design and delivery semantics](https://kafka.apache.org/documentation/#design)

Transactional outbox kết hợp CDC tạo ra một đường đi bền vững từ transaction nghiệp vụ đến search projection. Database chỉ cần commit một lần cho business state và outbox event; connector chuyển event đã commit sang Kafka; consumer cập nhật Elasticsearch bằng document ID ổn định và version từ nguồn. Khi kết hợp idempotency, ordering, DLQ, replay, snapshot/CDC boundary và reconciliation, hệ thống có thể chịu được retry, restart và rebuild mà vẫn kiểm soát được độ lệch dữ liệu.

