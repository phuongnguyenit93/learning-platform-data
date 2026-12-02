# Đồng bộ dữ liệu PostgreSQL sang Elasticsearch bằng outbox hoặc CDC

Trong lab này, bạn xây dựng một luồng đồng bộ từ PostgreSQL sang Elasticsearch. PostgreSQL là nguồn dữ liệu chuẩn (source of truth); Elasticsearch giữ bản chiếu document phục vụ tìm kiếm và phân tích. Mỗi thay đổi nghiệp vụ được ghi nhận bằng transactional outbox hoặc được capture qua Change Data Capture (CDC), sau đó chuyển thành thao tác index/update/delete ở Elasticsearch.

Lab tập trung vào các yêu cầu khiến hệ thống đồng bộ đáng tin cậy: ghi dữ liệu và event trong cùng transaction, document ID ổn định, source version để chống ghi đè dữ liệu cũ, xử lý duplicate, retry theo từng item, checkpoint bền vững, tombstone cho delete và đối soát dữ liệu. Bạn sẽ thực hiện luồng outbox polling trước; phần cuối mô tả cách thay polling relay bằng Debezium CDC.

## 1. Mục tiêu và kiến trúc lab

Sau khi hoàn thành, bạn có thể:

- Thiết kế bảng `outbox_events` và ghi event nguyên tử cùng transaction nghiệp vụ.
- Tạo index Elasticsearch với mapping phù hợp và alias đọc/ghi.
- Đọc event theo batch bằng lease, không để nhiều worker xử lý cùng event đồng thời.
- Ghi bulk document với external versioning để event cũ không ghi đè trạng thái mới.
- Retry lỗi tạm thời, đưa lỗi dữ liệu vào dead-letter queue (DLQ) và theo dõi checkpoint.
- Xử lý delete bằng tombstone để tránh document cũ xuất hiện trở lại.
- Kiểm tra tính đầy đủ và độ trễ đồng bộ.
- So sánh polling outbox với Debezium CDC.

```mermaid
flowchart TD
    APP[Spring Boot / service nghiệp vụ] --> TX[PostgreSQL transaction]
    TX --> P[(products table)]
    TX --> O[(outbox_events table)]
    O --> R[Outbox relay]
    R --> B[Bulk request + source version]
    B --> ES[(Elasticsearch index)]
    ES --> Q[Search API / read alias]
    R --> CP[Checkpoint, retry, DLQ]
    O -. Alternative .-> CDC[Debezium CDC]
    CDC --> K[Kafka / durable event stream]
    K --> C[Elasticsearch consumer]
    C --> B
```

Có hai lựa chọn triển khai:

| Cách | Cơ chế | Khi phù hợp |
|---|---|---|
| Transactional outbox + polling relay | Ứng dụng ghi event vào PostgreSQL; worker claim event và gửi sang Elasticsearch | Lab nhỏ, ít hạ tầng, cần kiểm soát retry/checkpoint trực tiếp |
| Transactional outbox + Debezium CDC | Debezium đọc WAL của PostgreSQL và phát event từ outbox sang Kafka | Throughput lớn, cần streaming bền vững và tách producer/consumer |
| CDC trực tiếp bảng nghiệp vụ | Debezium capture insert/update/delete của bảng nguồn | Có thể chấp nhận event theo cấu trúc row change và tự xử lý transform |

Không chạy polling relay và Debezium cùng publish một bảng outbox trừ khi chủ đích thiết kế hai consumer độc lập. Nếu cả hai cùng ghi một index, event sẽ bị lặp; idempotency giảm tác hại nhưng không thay thế ownership rõ ràng.

## 2. Chuẩn bị môi trường local

Ví dụ sử dụng PostgreSQL 16 và Elasticsearch 8.17.4. Có thể thay bằng các phiên bản tương thích mà dự án đang dùng. Cấu hình dưới đây chỉ dành cho máy local cô lập; Elasticsearch tắt security để giảm bước thiết lập. Không dùng cấu hình này cho staging hoặc production.

Tạo file `compose.yaml`:

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog_app
      POSTGRES_PASSWORD: local_catalog_password
    ports:
      - "5432:5432"
    volumes:
      - pg-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U catalog_app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 20

  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.4
    environment:
      discovery.type: single-node
      xpack.security.enabled: "false"
      ES_JAVA_OPTS: "-Xms1g -Xmx1g"
    ports:
      - "9200:9200"
    volumes:
      - es-data:/usr/share/elasticsearch/data

volumes:
  pg-data:
  es-data:
```

Khởi động:

```bash
docker compose up -d
docker compose ps
```

Kiểm tra PostgreSQL và Elasticsearch:

```bash
docker compose exec postgres pg_isready -U catalog_app -d catalog
curl http://localhost:9200
```

Nếu Docker chạy trên Linux và Elasticsearch báo giới hạn memory map thấp, đặt `vm.max_map_count` theo yêu cầu của phiên bản Elasticsearch trên host. Kiểm tra log khi container chưa healthy:

```bash
docker compose logs postgres
docker compose logs elasticsearch
```

## 3. Tạo schema PostgreSQL

Bảng `products` lưu trạng thái nghiệp vụ hiện tại. Bảng `outbox_events` lưu event bất biến được tạo trong cùng transaction với thay đổi sản phẩm. Mỗi event có `aggregate_version` tăng đơn điệu theo từng sản phẩm.

```sql
CREATE TABLE products (
    product_id       text PRIMARY KEY,
    name             text NOT NULL,
    price            numeric(12, 2) NOT NULL CHECK (price >= 0),
    status           text NOT NULL,
    deleted          boolean NOT NULL DEFAULT false,
    version          bigint NOT NULL DEFAULT 1 CHECK (version > 0),
    updated_at       timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE outbox_events (
    event_id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    aggregate_type    text NOT NULL,
    aggregate_id      text NOT NULL,
    aggregate_version bigint NOT NULL CHECK (aggregate_version > 0),
    event_type        text NOT NULL CHECK (event_type IN ('UPSERT', 'DELETE')),
    payload           jsonb NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT clock_timestamp(),
    published_at      timestamptz,
    attempts          integer NOT NULL DEFAULT 0,
    next_attempt_at   timestamptz NOT NULL DEFAULT clock_timestamp(),
    locked_until      timestamptz,
    lock_owner        text,
    lease_token       uuid,
    last_error        text,
    dead_letter_at    timestamptz,
    UNIQUE (aggregate_type, aggregate_id, aggregate_version)
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (next_attempt_at, created_at)
    WHERE published_at IS NULL AND dead_letter_at IS NULL;

CREATE INDEX outbox_aggregate_order_idx
    ON outbox_events (aggregate_type, aggregate_id, aggregate_version)
    WHERE published_at IS NULL;
```

PostgreSQL 13 trở lên có sẵn `gen_random_uuid()`. Nếu dùng phiên bản cũ hơn, kiểm tra và cài extension cung cấp hàm này. `event_id` nhận diện một event; `aggregate_id` là ID của sản phẩm; `aggregate_version` xác định thứ tự thay đổi của cùng sản phẩm.

Các cột `published_at`, lease, attempts và retry schedule phục vụ polling relay. Nếu chọn Debezium Outbox Event Router, nên dùng bảng outbox append-only riêng, không cập nhật các cột lease/ack trên bảng event được connector capture; phần CDC ở mục 14 giải thích khác biệt này.

## 4. Ghi dữ liệu và outbox trong cùng transaction

Điểm cốt lõi của transactional outbox là thay đổi nghiệp vụ và event phải commit hoặc rollback cùng nhau. Không ghi PostgreSQL xong rồi gọi Elasticsearch trực tiếp trong cùng request HTTP như một dual-write tùy tiện: hai hệ thống không chia sẻ transaction ACID, nên một bên có thể thành công trong khi bên kia thất bại.

### Upsert sản phẩm

CTE dưới đây vừa insert/update `products`, vừa tạo event chứa full document state:

```sql
WITH changed AS (
    INSERT INTO products (
        product_id, name, price, status, deleted, version, updated_at
    )
    VALUES (
        'p-100', 'Mechanical Keyboard', 129.90,
        'ACTIVE', false, 1, clock_timestamp()
    )
    ON CONFLICT (product_id) DO UPDATE
    SET name       = EXCLUDED.name,
        price      = EXCLUDED.price,
        status     = EXCLUDED.status,
        deleted    = false,
        version    = products.version + 1,
        updated_at = clock_timestamp()
    RETURNING product_id, name, price, status, deleted, version, updated_at
)
INSERT INTO outbox_events (
    aggregate_type, aggregate_id, aggregate_version, event_type, payload
)
SELECT
    'product',
    product_id,
    version,
    'UPSERT',
    jsonb_build_object(
        'product_id', product_id,
        'name', name,
        'price', price,
        'status', status,
        'deleted', deleted,
        'source_version', version,
        'updated_at', updated_at
    )
FROM changed;
```

Chạy câu lệnh nhiều lần với cùng `product_id`: `version` tăng mỗi lần cập nhật. Unique constraint trên `(aggregate_type, aggregate_id, aggregate_version)` ngăn tạo hai event khác nhau cho cùng một version. Trong ứng dụng thật, truyền dữ liệu bằng prepared statement hoặc repository; không ghép chuỗi SQL từ input.

### Delete theo kiểu soft delete

Trong lab này, delete được biểu diễn thành tombstone document. PostgreSQL đánh dấu `deleted=true`, tăng version và ghi event `DELETE`:

```sql
WITH changed AS (
    UPDATE products
    SET deleted = true,
        version = version + 1,
        updated_at = clock_timestamp()
    WHERE product_id = 'p-100'
      AND deleted = false
    RETURNING product_id, version, updated_at
)
INSERT INTO outbox_events (
    aggregate_type, aggregate_id, aggregate_version, event_type, payload
)
SELECT
    'product',
    product_id,
    version,
    'DELETE',
    jsonb_build_object(
        'product_id', product_id,
        'source_version', version,
        'deleted', true,
        'updated_at', updated_at
    )
FROM changed;
```

Nếu sản phẩm đã được xóa, câu lệnh không tạo event mới. Tombstone được giữ trong Elasticsearch để một event update cũ đến trễ không thể tạo lại sản phẩm. Khi ứng dụng cần xóa vật lý, chỉ cleanup sau khi replay horizon và retention của event cũ đã kết thúc.

### Vì sao event chứa full state?

Event full state giúp consumer ghi đè document bằng trạng thái hoàn chỉnh, thuận tiện cho retry và replay. Event delta chỉ chứa field thay đổi tiết kiệm dung lượng hơn, nhưng yêu cầu giữ thứ tự nghiêm ngặt, xử lý gap và áp dụng patch đúng trạng thái trước đó. Với lab này, dùng full state để đơn giản hóa idempotency.

## 5. Tạo index và alias trong Elasticsearch

Tạo index với mapping được khai báo trước. `source_version` lưu version nghiệp vụ; `deleted` hỗ trợ tombstone; `price` dùng `scaled_float` với hai chữ số thập phân.

```http
PUT products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "1s"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "status": { "type": "keyword" },
      "deleted": { "type": "boolean" },
      "source_version": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Số shard/replica trên chỉ phù hợp lab một node. Production cần replica, shard count, refresh interval, lifecycle và analyzer dựa trên tải thực tế.

Tạo alias đọc và ghi:

```http
POST _aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Ứng dụng tìm kiếm qua `products-read`; relay ghi qua `products-write`. Trong Elasticsearch, alias chỉ định tuyến request. Nó không tự lọc tombstone, vì vậy query ứng dụng cần thêm `deleted=false`.

Kiểm tra:

```http
GET _alias/products-read
GET _alias/products-write
GET products-v1/_mapping
GET _cluster/health
```

## 6. Claim event bằng lease và giữ thứ tự theo sản phẩm

Polling relay cần claim event để nhiều worker có thể chạy đồng thời mà không xử lý trùng cùng một event. Lease có thời hạn cho phép worker khác tiếp quản nếu worker hiện tại bị dừng đột ngột.

Trước khi publish, relay claim một batch trong transaction ngắn:

```sql
WITH candidates AS (
    SELECT e.event_id
    FROM outbox_events e
    WHERE e.published_at IS NULL
      AND e.dead_letter_at IS NULL
      AND e.next_attempt_at <= clock_timestamp()
      AND (e.locked_until IS NULL OR e.locked_until < clock_timestamp())
      AND NOT EXISTS (
          SELECT 1
          FROM outbox_events older
          WHERE older.aggregate_type = e.aggregate_type
            AND older.aggregate_id = e.aggregate_id
            AND older.aggregate_version < e.aggregate_version
            AND older.published_at IS NULL
      )
    ORDER BY e.created_at, e.event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events e
SET locked_until = clock_timestamp() + interval '2 minutes',
    lock_owner = :worker_id,
    lease_token = gen_random_uuid(),
    attempts = attempts + 1
FROM candidates c
WHERE e.event_id = c.event_id
RETURNING e.*;
```

`:worker_id` là named parameter do ứng dụng truyền vào. Commit transaction claim ngay sau khi lấy batch; không giữ row lock PostgreSQL trong lúc gọi Elasticsearch. `lease_token` nhận diện lần claim cụ thể, tránh worker cũ ack nhầm sau khi lease hết hạn và event đã được worker khác claim lại.

Điều kiện `NOT EXISTS` ngăn claim event version mới khi còn event version cũ chưa được publish cho cùng aggregate. Nếu một event bị dead-letter, event tiếp theo của cùng sản phẩm sẽ bị chặn cho đến khi người vận hành sửa/replay hoặc quyết định bỏ qua có audit. Đây là đánh đổi có chủ ý để không làm sai thứ tự trạng thái.

Lease hai phút chỉ là ví dụ. Chọn thời hạn lớn hơn thời gian xử lý batch thông thường; nếu request có thể kéo dài, gia hạn lease trước khi hết hạn. Không claim batch lớn đến mức lease hết trước khi worker xử lý xong.

## 7. Chuyển event thành Bulk API request

Mỗi event được chuyển thành một cặp dòng NDJSON: action metadata và document source. Dùng `_id` bằng `aggregate_id` và `version` bằng `aggregate_version`.

Ví dụ upsert version 1:

```http
POST _bulk
{"index":{"_index":"products-write","_id":"p-100","version":1,"version_type":"external_gte"}}
{"product_id":"p-100","name":"Mechanical Keyboard","price":129.90,"status":"ACTIVE","deleted":false,"source_version":1,"updated_at":"2026-11-29T10:00:00Z"}
```

Ví dụ tombstone version 2:

```http
POST _bulk
{"index":{"_index":"products-write","_id":"p-100","version":2,"version_type":"external_gte"}}
{"product_id":"p-100","source_version":2,"deleted":true,"updated_at":"2026-11-29T10:10:00Z"}
```

`external_gte` chấp nhận version lớn hơn hoặc bằng version đang có. Vì vậy, event lặp cùng version có thể được áp dụng lại; payload của một aggregate version phải bất biến và luôn giống nhau. Event có version thấp hơn sẽ bị từ chối, tránh snapshot cũ ghi đè trạng thái mới.

Bulk request phải kết thúc bằng newline sau dòng cuối. Nếu gửi nhiều event, giữ mapping thứ tự giữa từng event và từng item trong response để ack/retry đúng item.

### Xử lý response từng item

Bulk API có thể trả HTTP 200 nhưng một số item thất bại. Relay phải kiểm tra `errors` và từng item:

| Kết quả item | Cách xử lý |
|---|---|
| 200/201 | Đánh dấu event đã publish |
| 409 version conflict do event cũ hơn | Xác minh document hiện tại có `source_version` lớn hơn hoặc bằng event; nếu đúng, đánh dấu event cũ đã được supersede |
| 429 hoặc 5xx tạm thời | Retry với backoff và jitter |
| Timeout/network error | Không biết server đã xử lý hay chưa; retry bằng cùng ID và source version |
| 400 mapping/parse error | Đưa vào DLQ, sửa schema hoặc payload trước khi replay |
| 401/403 | Dừng worker và sửa credential/privilege; không retry liên tục |

Không ack cả batch chỉ vì HTTP status là 200. Nếu 99 item thành công và 1 item thất bại, ack 99 item và retry/DLQ item còn lại.

## 8. Ack, retry và dead-letter

Sau khi item được xác nhận thành công, cập nhật `published_at` bằng event ID và lease token:

```sql
UPDATE outbox_events
SET published_at = clock_timestamp(),
    locked_until = NULL,
    lock_owner = NULL,
    lease_token = NULL,
    last_error = NULL
WHERE event_id = :event_id
  AND lease_token = :lease_token
  AND published_at IS NULL;
```

Nếu update ảnh hưởng 0 row, lease có thể đã hết hạn hoặc worker không còn sở hữu event. Không cố ack bằng cách bỏ điều kiện token.

Với lỗi tạm thời, tính delay theo exponential backoff có jitter. Ví dụ `base=1s`, `max=5m`, tối đa 8 lần thử; các con số cần điều chỉnh theo SLO và loại lỗi. Cập nhật retry schedule:

```sql
UPDATE outbox_events
SET locked_until = NULL,
    lock_owner = NULL,
    lease_token = NULL,
    next_attempt_at = clock_timestamp() + (:delay_seconds * interval '1 second'),
    last_error = left(:error_message, 2000),
    dead_letter_at = CASE
        WHEN attempts >= 8 THEN clock_timestamp()
        ELSE NULL
    END
WHERE event_id = :event_id
  AND lease_token = :lease_token
  AND published_at IS NULL;
```

Khi đạt số lần thử tối đa, event được đánh dấu dead-letter và cần xử lý thủ công. Giữ lại payload, event ID, aggregate ID/version và nguyên nhân đã redact. Không xóa event lỗi ngay vì cần khả năng audit và replay.

Nếu event cũ bị dead-letter, các event mới của cùng aggregate vẫn bị chặn bởi ordering query. Người vận hành cần sửa dữ liệu/pipeline rồi replay event, hoặc ghi nhận quyết định skip có kiểm soát và đánh giá trạng thái cuối cùng từ PostgreSQL.

## 9. Kiểm tra dữ liệu được đồng bộ

Sau khi relay chạy, kiểm tra document qua alias đọc:

```http
GET products-read/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "deleted": false } },
        { "term": { "status": "ACTIVE" } }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
```

Đọc một document cụ thể:

```http
GET products-read/_doc/p-100
```

Tombstone vẫn tồn tại nhưng query nghiệp vụ phải loại `deleted=true`. Có thể tạo filter trong repository/service hoặc một alias filter riêng cho read path; không giả định alias filter kiểm soát quyền truy cập hoặc thay thế authorization.

Đối chiếu PostgreSQL:

```sql
SELECT product_id, name, price, status, deleted, version
FROM products
ORDER BY product_id;

SELECT count(*) AS pending_events
FROM outbox_events
WHERE published_at IS NULL AND dead_letter_at IS NULL;

SELECT count(*) AS dead_letter_events
FROM outbox_events
WHERE dead_letter_at IS NOT NULL;
```

Count ở PostgreSQL và Elasticsearch chỉ so sánh trực tiếp được khi áp dụng cùng filter, cùng cách tính tombstone và cùng thời điểm quan sát. Một event có thể đã được index nhưng chưa được ack do worker crash; khi đó event còn pending nhưng document đã tồn tại. Replay cùng ID/version giúp hoàn tất ack an toàn.

## 10. Kịch bản thực hành end-to-end

Thực hiện lần lượt các kịch bản sau. Mỗi kịch bản cần ghi lại event ID, aggregate version, kết quả Bulk API và trạng thái outbox.

### Kịch bản A: Tạo sản phẩm

1. Chạy câu lệnh upsert ở mục 4 cho `p-100`.
2. Kiểm tra PostgreSQL có sản phẩm version 1 và một outbox event `UPSERT` version 1.
3. Chạy relay để claim và gửi bulk event.
4. Kiểm tra outbox có `published_at` và Elasticsearch có `_id=p-100`, `source_version=1`.
5. Search qua `products-read` với `deleted=false` phải trả sản phẩm.

### Kịch bản B: Cập nhật sản phẩm

1. Chạy lại upsert cho `p-100` với tên hoặc giá khác.
2. Xác nhận `products.version` tăng lên 2.
3. Relay gửi version 2.
4. Elasticsearch phải có `source_version=2` và giá trị mới.

### Kịch bản C: Replay duplicate

1. Gửi lại cùng event version 2.
2. Với `external_gte`, Elasticsearch chấp nhận cùng version và trạng thái document vẫn giống nhau.
3. Relay có thể ack event lặp sau khi xác nhận response.
4. Kiểm tra không xuất hiện document thứ hai vì `_id` ổn định.

### Kịch bản D: Event đến sai thứ tự

1. Gửi thử event version 1 sau khi document đã có version 2.
2. Elasticsearch trả version conflict.
3. Đọc `source_version` hiện tại; nếu nó lớn hơn event cũ, đánh dấu event cũ đã được supersede theo chính sách.
4. Xác nhận document không bị lùi về version 1.

### Kịch bản E: Delete và tombstone

1. Chạy câu lệnh soft delete cho `p-100`; version tăng lên 3.
2. Relay index tombstone version 3.
3. Search nghiệp vụ với `deleted=false` không còn trả sản phẩm.
4. Gửi lại một upsert version 2; external version guard phải từ chối event cũ.
5. Kiểm tra tombstone vẫn giữ `source_version=3`.

### Kịch bản F: Elasticsearch tạm thời không sẵn sàng

1. Dừng container Elasticsearch trong lúc outbox có event pending.
2. Chạy relay; request thất bại và event được lên lịch retry.
3. Xác nhận `published_at` vẫn rỗng, `attempts` tăng và `next_attempt_at` nằm trong tương lai.
4. Khởi động lại Elasticsearch.
5. Chờ retry và xác nhận event được publish, không tạo document trùng.

### Kịch bản G: Lỗi mapping

1. Tạo một event có field không có trong mapping strict hoặc sai kiểu dữ liệu.
2. Elasticsearch trả `mapper_parsing_exception` cho item đó.
3. Relay không retry vô hạn; event được đưa vào DLQ sau chính sách retry hoặc phân loại ngay là lỗi không retry.
4. Sửa mapping/payload theo quy trình migration rồi replay event.

## 11. Initial backfill cho bảng đã có dữ liệu

Lab ở trên tạo sản phẩm qua outbox từ đầu. Với hệ thống đã có hàng triệu row, cần nạp snapshot ban đầu rồi tiếp tục đồng bộ thay đổi.

Hai cách triển khai thường dùng:

**Maintenance window:** tạm dừng ghi, đọc toàn bộ bảng hoặc theo keyset batch, bulk index vào Elasticsearch, sau đó bật outbox/CDC và mở lại ghi. Cách này dễ kiểm soát nhưng cần downtime ghi.

**Online snapshot + CDC:** khởi động capture thay đổi từ một watermark T0 được database/connector hỗ trợ, lấy consistent snapshot tương ứng, nạp snapshot vào Elasticsearch và replay event sau T0. Mỗi document mang `source_version`; dùng external versioning để snapshot cũ không ghi đè event mới nếu hai luồng chạy đồng thời.

Không dùng thời gian đồng hồ ứng dụng làm watermark thay cho log position. Snapshot và CDC phải được ghép bằng protocol nhất quán của PostgreSQL/connector. Nếu dùng Debezium, ưu tiên cơ chế initial snapshot và replication slot do connector quản lý.

Đối với keyset backfill, đọc theo primary key:

```sql
SELECT product_id, name, price, status, deleted, version, updated_at
FROM products
WHERE product_id > :last_seen_id
ORDER BY product_id
LIMIT :batch_size;
```

Chỉ cập nhật checkpoint `last_seen_id` sau khi batch đã được ghi thành công hoặc mọi lỗi đã được lưu bền vững vào DLQ. Nếu source snapshot không ổn định trong khi đọc, có thể bỏ sót hoặc đọc lặp row; cần consistent snapshot hoặc CDC catch-up được thiết kế đúng.

## 12. Thay polling relay bằng Debezium CDC

Debezium có thể đọc PostgreSQL Write-Ahead Log (WAL) qua logical replication và phát change event sang Kafka. Có hai kiểu phổ biến:

1. **Capture bảng nghiệp vụ:** connector theo dõi `products`; consumer chuyển row change thành document Elasticsearch. Phải xử lý riêng delete event, schema evolution và source version.
2. **Outbox Event Router:** ứng dụng ghi `outbox_events` trong transaction; Debezium đọc insert từ WAL và transform event thành message theo aggregate. Consumer nhận message và ghi Elasticsearch.

Với Outbox Event Router, nên dùng bảng append-only: event được insert một lần và không cập nhật các cột `published_at`, lease hoặc attempts bởi polling worker. Kafka Connect offset và replication slot đảm nhiệm tiến độ capture. Cleanup event cũ cần dựa trên retention và offset/consumer lag.

### Chuẩn bị PostgreSQL logical replication

PostgreSQL cần `wal_level=logical` và cấu hình replication slot/publication phù hợp. Thay đổi `wal_level` thường cần restart PostgreSQL. Tạo user replication với quyền tối thiểu, chỉ cấp quyền đọc các bảng được capture và quyền replication cần thiết. Không dùng superuser cho connector.

Ví dụ publication cho outbox:

```sql
CREATE PUBLICATION catalog_outbox_publication
FOR TABLE outbox_events;
```

Connector có thể tự tạo publication theo cấu hình nếu được phép; nếu publication được quản lý thủ công, cấu hình connector phải khớp tên và danh sách bảng. Replication slot giữ WAL chưa được connector xác nhận; nếu connector dừng lâu, WAL có thể tăng và lấp đầy disk. Theo dõi slot lag và đặt chính sách alert/retention.

### Cấu hình Debezium ở mức khái niệm

Các trường dưới đây minh họa cấu hình PostgreSQL connector và Outbox Event Router. Tên property và behavior phụ thuộc Debezium version; đối chiếu tài liệu đúng phiên bản trước khi triển khai:

```json
{
  "name": "catalog-outbox-connector",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium",
    "database.password": "${file:/secrets/db.properties:password}",
    "database.dbname": "catalog",
    "topic.prefix": "catalog",
    "plugin.name": "pgoutput",
    "slot.name": "catalog_outbox_slot",
    "publication.name": "catalog_outbox_publication",
    "publication.autocreate.mode": "disabled",
    "table.include.list": "public.outbox_events",
    "transforms": "outbox",
    "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter",
    "transforms.outbox.table.field.event.id": "event_id",
    "transforms.outbox.table.field.event.key": "aggregate_id",
    "transforms.outbox.table.field.event.type": "event_type",
    "transforms.outbox.table.field.event.payload": "payload",
    "transforms.outbox.table.field.event.timestamp": "created_at",
    "transforms.outbox.route.by.field": "aggregate_type"
  }
}
```

Secret trong ví dụ được lấy từ external config provider; không lưu password thật vào connector JSON hoặc Git. Nếu dùng polling schema có các cột lease/ack, không cấu hình Debezium route mọi UPDATE của bảng đó thành event nghiệp vụ. Tạo bảng append-only riêng hoặc cấu hình capture/transform chỉ phát event insert theo hướng dẫn connector.

### Consumer từ Kafka sang Elasticsearch

Consumer đọc message theo partition, parse `aggregate_id`, `aggregate_version`, `event_type` và payload, sau đó tạo bulk action với stable `_id` và external version. Commit Kafka offset chỉ sau khi Elasticsearch item đã thành công hoặc event đã được đưa vào DLQ bền vững theo chính sách.

Để giữ thứ tự, partition key nên là `aggregate_id`, nhờ vậy các event của cùng sản phẩm đi vào cùng partition. Vẫn cần source version guard vì consumer có thể retry, rebalance hoặc xử lý lại message. Kafka offset chỉ có thứ tự trong một partition; không dùng offset của partition khác để so sánh version của cùng aggregate nếu key partitioning không được bảo đảm.

## 13. Quan sát và vận hành

Các metric tối thiểu:

| Metric | Ý nghĩa | Cảnh báo khi |
|---|---|---|
| `outbox_pending_count` | Event chưa publish | Tăng liên tục hoặc vượt ngưỡng |
| `outbox_oldest_pending_age_seconds` | Tuổi event pending lâu nhất | Vượt freshness SLO |
| `outbox_claimed_count` | Event đang có lease | Lease tăng nhưng publish không tiến |
| `outbox_retry_total` | Số lần retry | Tăng đột biến |
| `outbox_dead_letter_count` | Event bị DLQ | Bất kỳ tăng mới nào cần phân loại |
| `elasticsearch_bulk_item_failure_total` | Item bulk thất bại | Tăng theo lỗi mapping/429/5xx |
| `cdc_lag_seconds` | Độ trễ CDC nếu dùng Debezium | Vượt SLO hoặc tăng liên tục |
| `postgres_replication_slot_lag_bytes` | WAL đang giữ bởi slot | Tăng đến gần giới hạn disk |
| `sync_end_to_end_lag_seconds` | Thời gian từ commit nguồn đến khi searchable | Vượt yêu cầu nghiệp vụ |

Không dùng `event_id`, `aggregate_id` hoặc document ID làm metric label vì cardinality rất lớn. Đưa chúng vào structured log/trace để điều tra từng event. Có thể log các trường: `event_id`, `aggregate_id`, `aggregate_version`, `event_type`, attempt, worker ID, lease token rút gọn và outcome; không log toàn bộ payload nếu có dữ liệu nhạy cảm.

### Kiểm tra độ trễ đầu-cuối

`created_at` là thời điểm event được tạo trong PostgreSQL. Khi consumer index thành công, có thể ghi metric thời gian từ `created_at` đến thời điểm hoàn tất. Không nên dùng `updated_at` của document Elasticsearch làm checkpoint CDC; checkpoint phải dựa trên event ID/offset hoặc durable state của relay.

Với polling relay, theo dõi oldest pending event và số event bị lease quá hạn. Với Debezium, theo dõi connector status, replication slot lag, Kafka consumer lag và DLQ. Khi WAL retention bị vượt, connector có thể không còn tiếp tục từ slot cũ; cần runbook snapshot/recovery.

## 14. Bảo mật và quyền truy cập

Trong production:

- PostgreSQL app user chỉ có quyền cần thiết trên bảng nghiệp vụ và outbox.
- Debezium user có quyền replication và đọc các bảng capture, không dùng superuser.
- Elasticsearch relay/consumer dùng API key riêng, chỉ có quyền ghi vào alias/index đích và metadata cần thiết.
- Search application dùng credential chỉ đọc.
- Bật HTTPS, xác minh CA/hostname và lưu secret trong secret manager.
- Không ghi password, API key, payload nhạy cảm hoặc header Authorization vào log.
- Hạn chế truy cập Kafka topic và bảo vệ connector config/secret.
- Dùng network policy/firewall để giới hạn kết nối giữa service, database, broker và Elasticsearch.

Không tắt Elasticsearch security trong môi trường production. Cấu hình local compose ở mục 2 chỉ nhằm chạy lab trên máy cá nhân.

## 15. Tiêu chí nghiệm thu lab

Lab đạt khi tất cả các kiểm tra sau được thực hiện và có kết quả:

- [ ] Một transaction tạo/cập nhật sản phẩm đồng thời tạo đúng một outbox event.
- [ ] Rollback transaction không để lại event mồ côi trong outbox.
- [ ] Relay claim event bằng lease và không giữ transaction DB trong lúc gọi Elasticsearch.
- [ ] Event được index bằng stable `_id` và source version.
- [ ] Duplicate event không tạo document trùng hoặc thay đổi trạng thái sai.
- [ ] Event version cũ không ghi đè document version mới.
- [ ] Delete tạo tombstone và query nghiệp vụ loại sản phẩm đã xóa.
- [ ] Bulk response được kiểm tra từng item; lỗi tạm thời được retry.
- [ ] Lỗi mapping được đưa vào DLQ và có quy trình replay.
- [ ] Worker restart sau khi ES ghi thành công nhưng trước ack vẫn xử lý an toàn.
- [ ] Outbox pending/oldest age/retry/DLQ được quan sát.
- [ ] Nếu dùng CDC, connector bắt đầu từ watermark phù hợp, consumer commit offset sau khi xử lý bền vững và replication slot lag được theo dõi.
- [ ] Count, ID, source version và dữ liệu mẫu giữa PostgreSQL và Elasticsearch được đối soát.

## 16. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| PostgreSQL commit nhưng không có event | App ghi bảng nghiệp vụ và outbox ở hai transaction khác nhau | Đưa hai thao tác vào cùng transaction |
| Event bị publish hai lần | Worker crash sau ES success nhưng trước ack | Stable ID, external version và ack bằng lease token |
| Document quay về dữ liệu cũ | Event xử lý sai thứ tự hoặc thiếu source version | Dùng external version guard và ordering theo aggregate |
| Sản phẩm đã xóa xuất hiện lại | Backfill/update cũ đến sau delete | Giữ tombstone có version và cleanup sau replay horizon |
| Pending event không giảm | Worker lỗi, lease hết hạn, ES quá tải hoặc item bị DLQ | Kiểm tra worker log, lease, bulk response và queue |
| Một sản phẩm không nhận update mới | Event cũ của cùng aggregate đang dead-letter và chặn thứ tự | Sửa/replay event hoặc xử lý skip có audit |
| Bulk trả 200 nhưng document thiếu | Một số item thất bại | Đọc `errors` và từng item trong response |
| PostgreSQL disk tăng nhanh khi dùng CDC | Replication slot giữ WAL do connector dừng | Theo dõi slot lag, khôi phục connector hoặc xử lý slot theo runbook |
| Consumer commit offset trước khi index | Crash làm mất event dù Kafka đã coi là xử lý | Chỉ commit sau ES success hoặc DLQ durable |
| Elasticsearch search chưa thấy document vừa ghi | Refresh chưa diễn ra | Chờ refresh hoặc dùng refresh policy phù hợp trong test |

## 17. Mở rộng sau lab

Sau khi luồng cơ bản hoạt động, có thể mở rộng theo các hướng:

1. Chuyển từ polling relay sang Debezium Outbox Event Router để tách publisher khỏi consumer.
2. Dùng Kafka partition key theo aggregate ID và consumer group để scale ngang.
3. Bổ sung schema version trong event payload và kiểm thử backward/forward compatibility.
4. Tạo DLQ topic/bảng riêng, công cụ xem lỗi và thao tác replay có audit.
5. Tách index version và alias để reindex khi mapping thay đổi.
6. Thực hiện initial snapshot song song CDC theo consistent watermark.
7. Thêm reconciliation job định kỳ so sánh count/hash theo partition.
8. Đo end-to-end freshness SLO và tự động điều tiết batch/concurrency khi Elasticsearch trả 429.

Luồng PostgreSQL sang Elasticsearch đáng tin cậy dựa trên transaction outbox hoặc CDC bền vững, stable document ID, source version, retry có kiểm soát và checkpoint chỉ tiến sau khi xử lý an toàn. Polling outbox phù hợp để bắt đầu với ít thành phần; Debezium phù hợp khi cần capture WAL và streaming ở quy mô lớn. Dù chọn cách nào, hãy kiểm tra từng bulk item, giữ tombstone cho delete, theo dõi lag và đối soát dữ liệu trước khi coi Elasticsearch là bản chiếu đủ mới cho ứng dụng tìm kiếm.
