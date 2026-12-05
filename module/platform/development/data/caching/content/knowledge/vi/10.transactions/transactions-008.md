# Mẫu transactional outbox cho sự kiện đồng bộ cache

> **Chương:** Giao dịch  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Bảo đảm *ý định đồng bộ cache không bị mất* khi dữ liệu nguồn được commit, đồng thời thiết kế consumer chịu được lỗi, phát lặp và đảo thứ tự mà không làm cache trả sai phiên bản.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **transactional outbox** giải quyết khe hở nào giữa ghi cơ sở dữ liệu và phát sự kiện invalidation/refresh.
2. Xác định rõ **phạm vi nguyên tử của transaction DB**, điểm xác nhận thao tác ghi và phần bất đồng bộ vẫn có thể trễ.
3. Thiết kế bảng outbox, transaction ghi nghiệp vụ và outbox trong cùng database, rồi xuất bản qua polling relay hoặc CDC.
4. Xử lý delivery **at-least-once**, event trùng, sai thứ tự, retry, poison message và consumer mất kết nối.
5. Thiết kế sự kiện cache có đủ key/revision/dependency nhưng không lộ dữ liệu nhạy cảm, phối hợp với Redis, Caffeine L1 và Spring Cache.
6. Kiểm thử những race quan trọng giữa writer, loader, invalidation và fallback; đo từ DB commit đến khi người dùng không còn được phục vụ bản cũ.

## 1. Bài toán: DB đã commit nhưng cache vẫn cũ

Giả sử dịch vụ sản phẩm lưu trạng thái chính thức trong PostgreSQL và dùng Redis để phục vụ lượt đọc. Một request đổi tên sản phẩm chạy:

```text
1. UPDATE products ... ; COMMIT
2. redis.del("product:t42:p17")
3. Trả kết quả
```

Nếu bước 1 thành công nhưng ứng dụng chết trước bước 2, bản Redis cũ vẫn tồn tại. Nó chỉ biến mất khi TTL, eviction hoặc một đường repair khác xử lý. Với dữ liệu có yêu cầu độ mới chặt, điều này có thể vi phạm hợp đồng nghiệp vụ.

Đảo thứ tự cũng không giải quyết được:

```text
1. redis.del("product:t42:p17")
2. UPDATE products ... ; COMMIT
```

Giữa hai bước, một reader có thể miss và nạp giá trị **cũ** từ DB rồi lưu lại cache. Nếu DB rollback, ứng dụng còn phải xử lý thêm hậu quả từ việc invalidate quá sớm.

**Vấn đề cốt lõi:** hai hệ thống độc lập — SQL database và Redis/broker — không tự thuộc cùng một transaction nguyên tử. Việc gọi hai API tuần tự, hoặc thêm annotation giao dịch ở application, không tự đóng khe hở này.

Transactional outbox giải quyết phần quan trọng: **nếu DB commit thay đổi nghiệp vụ, thông tin cần thiết để xử lý sự kiện cache cũng được commit bền vững trong cùng DB transaction**.

Nó **không** mặc định làm cache cập nhật tức thì, và **không** tạo giao dịch nguyên tử giữa PostgreSQL, Redis và mọi JVM.

## 2. Transactional outbox là gì?

**Transactional outbox** là mẫu thiết kế trong đó writer thay đổi dữ liệu nghiệp vụ và ghi một bản ghi sự kiện vào bảng *outbox* **trong cùng một giao dịch của nguồn dữ liệu**. Một thành phần khác, thường gọi là **relay/publisher**, đọc các bản ghi đã commit rồi gửi chúng đến broker hoặc consumer đồng bộ cache.

```mermaid
flowchart LR
    A["HTTP write request"] --> B["DB transaction"]
    B --> C["Thay đổi bản ghi + INSERT outbox"]
    C --> D["COMMIT"]
    D --> E["Relay: polling hoặc CDC"]
    E --> F["Broker / event consumer"]
    F --> G["Redis L2 invalidate/refresh"]
    G --> H["Caffeine L1 invalidate"]
    E -. "Retry khi thất bại" .-> E
```

Trong database transaction:

- Nếu transaction **rollback**, cả thay đổi nghiệp vụ và outbox record cùng rollback.
- Nếu transaction **commit**, outbox record tồn tại để relay xử lý khi dịch vụ hoặc đường mạng hồi phục.
- Relay có thể phát event **nhiều lần** khi gặp timeout hoặc crash, vì vậy consumer phải idempotent và tôn trọng thứ tự phiên bản.

### So sánh với cách phát sự kiện trực tiếp

| Cách làm | Nếu tiến trình chết sau DB commit, trước publish | Đặc tính |
| --- | --- | --- |
| DB commit rồi gọi Redis | Invalidation có thể mất | Đơn giản nhưng có khe hở dual-write |
| Publish event trước DB commit | Có thể phát event cho thay đổi bị rollback | Nguy cơ read/load bản chưa commit |
| DB commit rồi gửi broker | Có thể mất publish sau commit | Không nguyên tử giữa DB và broker |
| **DB update + INSERT outbox trong cùng transaction** | Ý định publish còn trong DB sau commit | Cần relay/retry/consumer; phát lặp là khả năng bình thường |
| Distributed transaction / 2PC | Phụ thuộc hỗ trợ và đặc tính hệ thống | Phức tạp; không mặc nhiên sẵn có ở DB, Redis, broker |

Điểm mới là đưa **trạng thái cần phát sự kiện** vào cùng ranh giới transaction mà database kiểm soát, không phải gọi Redis đồng bộ trong SQL transaction.

## 3. Ranh giới nguyên tử và hợp đồng xác nhận

Giả sử transaction sửa sản phẩm và ghi outbox commit ở thời điểm `t0`:

```text
t0           DB COMMIT sản phẩm revision 30 + outbox event
t0 + 20 ms   HTTP trả kết quả ghi thành công
t0 + 80 ms   Relay nhận thấy event
t0 + 130 ms  Consumer invalidate Redis
t0 + 170 ms  Các L1 nhận invalidation
```

Các mốc chỉ minh họa. **Tại t0, nguồn đã thay đổi nhưng cache vẫn có thể còn bản cũ.**

Nên phân biệt ba cam kết:

1. **DB committed + event durable:** thao tác dữ liệu nguồn và ý định đồng bộ cache đã lưu bền vững theo DB transaction.
2. **Event delivered/processed:** relay hoặc consumer đã xác nhận một phần công việc. Thành công ở broker không tự chứng minh mọi cache đã cập nhật.
3. **Read-path freshness:** sau một mốc xác định, mọi đường đọc liên quan thực sự ngừng trả revision cũ hoặc biết từ chối/bypass khi không thể xác minh.

Transactional outbox trực tiếp hỗ trợ **mức 1**. Để đạt mức 2 và 3 còn cần consumer, versioning, monitoring, xử lý sự cố và chính sách đọc.

### Read-your-writes không tự xuất hiện

Một client vừa gọi `PUT /products/p17` nhận HTTP 200 ngay sau DB commit rồi gọi `GET /products/p17` có thể vẫn gặp cache v29 khi relay chưa chạy. Nếu nghiệp vụ yêu cầu **đọc lại thấy chính bản vừa ghi**, cần thêm một trong các cơ chế:

- Trả revision 30 trong response ghi và yêu cầu đường đọc chấp nhận tối thiểu revision 30.
- Bypass cache và đọc nguồn có thẩm quyền trong session sau ghi.
- Chờ xác nhận invalidation đủ phạm vi, với timeout và phương án fallback rõ ràng.
- Dùng snapshot/versioned key mà reader lựa chọn từ thông tin phiên bản đáng tin cậy.

Không ghi trong tài liệu API “ghi đồng bộ thành công nghĩa là mọi Redis/Caffeine đã có bản mới” chỉ vì có outbox.

## 4. Thành phần của kiến trúc

| Thành phần | Trách nhiệm | Lỗi cần quan sát |
| --- | --- | --- |
| **Write service** | Validate, authorize, cập nhật DB và ghi outbox trong một transaction | Rollback, optimistic-lock conflict, transaction timeout |
| **DB/business table** | Lưu trạng thái chính thức và source revision | Transaction conflict, failover, replica lag |
| **Outbox table** | Lưu sự kiện cần xử lý sau commit | Bảng tăng lớn, index/retention, lỗi ghi |
| **Relay/publisher** | Đọc outbox đã commit, chuyển event tới broker hoặc consumer | Lag, crash, duplicate publish, lease timeout |
| **Broker** (nếu có) | Giữ và phân phối event theo hợp đồng delivery | Backlog, retry, ordering/partition, mất kết nối |
| **Cache consumer** | Tính key bị ảnh hưởng, invalidate/refresh và xác nhận xử lý | Redis timeout, event cũ, thiếu phụ thuộc, lỗi serializer |
| **L1 invalidation** | Loại bỏ bản cũ trong cache JVM của từng instance | Instance offline, event không durable, phiên bản cũ |
| **Repair/audit** | Phát hiện và sửa trạng thái lệch sau sự cố hoặc mất event | Nguồn quá tải, false positive, race với writer |

Có thể bỏ broker và để relay gọi trực tiếp cache consumer. Dù topology thế nào, **chỗ nào xác nhận đã xử lý event** phải được mô tả chính xác để tránh đánh dấu thành công trước khi thao tác bắt buộc hoàn tất.

## 5. Thiết kế sự kiện dùng để đồng bộ cache

Event phải có đủ thông tin để consumer **tính được phạm vi key cần xử lý** và **phân biệt phiên bản cũ/mới**.

Ví dụ event tối giản:

```json
{
  "eventId": "8e0f0a12-7aa8-4ccc-903b-2ed8c0b3c019",
  "eventType": "PRODUCT_CHANGED",
  "eventSchemaVersion": 1,
  "tenantId": "t42",
  "aggregateType": "PRODUCT",
  "aggregateId": "p17",
  "aggregateRevision": 30,
  "projectionVersion": "product-v3",
  "occurredAt": "2026-12-05T09:00:00Z"
}
```

Ý nghĩa:

- `eventId`: ID duy nhất của event để deduplicate/retry.
- `eventType`: `CREATED`, `UPDATED`, `DELETED` hoặc một sự kiện domain có nghĩa rõ ràng.
- `tenantId` và `aggregateId`: xác định đúng phạm vi dữ liệu; kiểm tra quyền của worker.
- `aggregateRevision`: thứ tự phiên bản **do nguồn có thẩm quyền cấp** trong phạm vi aggregate.
- `eventSchemaVersion`: schema của chính event, khác với cache key/value schema.
- `projectionVersion`: hỗ trợ routing hoặc invalidation khi cách dựng DTO thay đổi.
- `occurredAt`: phục vụ quan sát, **không** mặc định bằng thời điểm commit chính xác nếu nó được tạo trước commit.

Thông điệp nên càng nhỏ càng tốt nhưng đủ ngữ nghĩa. Với cache-aside, **event mang identity + revision để invalidate** thường an toàn và dễ duy trì hơn phát toàn bộ DTO cần đồng bộ serializer/schema với nhiều consumer.

Không đưa mật khẩu, token, thông tin người dùng nhạy cảm hoặc payload đầy đủ vào event nếu không cần. Broker, outbox, log và backup có thể giữ event lâu hơn cache.

### Định danh cache và các phụ thuộc

Một update sản phẩm có thể ảnh hưởng:

```text
product:v3:t42:p17:vi-VN
product:v3:t42:p17:en-US
catalog-list:v5:t42:category-8:vi-VN
search-results:v4:t42:<filterDigest>
```

Event `PRODUCT_CHANGED` chưa nói rõ mọi query tìm kiếm chứa sản phẩm đó. Cần thiết kế **dependency map, generation theo nhóm hoặc invalidation có phạm vi**, không giả định chỉ xóa detail key là đủ.

## 6. Schema PostgreSQL minh họa

Giả sử sản phẩm là aggregate có revision tăng đơn điệu:

```sql
CREATE TABLE products (
    tenant_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    name TEXT NOT NULL,
    revision BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE cache_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    tenant_id TEXT NOT NULL,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    event_schema_version INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Các trường ví dụ cho polling relay:
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until TIMESTAMPTZ,
    claimed_by TEXT,
    attempts INT NOT NULL DEFAULT 0,
    delivered_at TIMESTAMPTZ
);

CREATE INDEX cache_outbox_pending_idx
    ON cache_outbox (available_at, id)
    WHERE delivered_at IS NULL;
```

Trong schema này:

- `id` giúp phân trang/polling. **ID tăng không chứng minh thứ tự commit tuyệt đối** giữa các transaction cạnh tranh; consumer vẫn cần `aggregateRevision`.
- `created_at` được gán trong transaction, **không phải commit timestamp được DB bảo đảm**.
- `lease_until/claimed_by/attempts` dùng cho một ví dụ polling có nhiều worker.
- `delivered_at` cần được hiểu theo hợp đồng: đã được broker ack, hoặc cache consumer đã xác nhận xử lý trực tiếp; hai mốc này **không giống nhau**.
- Bảng này không có chính sách phân vùng/xóa bản ghi lịch sử. Production cần thiết kế retention, archiving và index dựa trên volume.

Một hệ thống có hàng triệu event mỗi ngày nên cân nhắc partition/retention để tránh outbox trở thành nút thắt dung lượng và ghi WAL. Nếu mỗi transaction domain tạo nhiều event, phải xác định ID, thứ tự logic và chính sách dedup từng loại.

## 7. Đường ghi: hai thay đổi trong một transaction

Ví dụ SQL (minh họa, tham số do application bind):

```sql
BEGIN;

UPDATE products
SET name = :new_name,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND revision = :expected_revision
RETURNING revision;

-- Nếu UPDATE không trả đúng một hàng: ROLLBACK, không ghi outbox.
-- Giả sử revision mới lấy được là :new_revision.

INSERT INTO cache_outbox (
    event_id, tenant_id, aggregate_type, aggregate_id,
    aggregate_revision, event_type, event_schema_version, payload
) VALUES (
    :event_id, :tenant_id, 'PRODUCT', :product_id,
    :new_revision, 'PRODUCT_CHANGED', 1, :payload_json
);

COMMIT;
```

**Bất biến giao dịch:**

> Không được có trường hợp thay đổi sản phẩm commit nhưng **không có** bản ghi outbox tương ứng cho một thay đổi cần đồng bộ cache, miễn là cả hai được thực hiện trong cùng transaction DB thành công.

Nếu INSERT outbox lỗi, transaction phải rollback cả update sản phẩm. Nếu database sử dụng nhiều datasource hoặc transaction manager khác nhau cho hai bảng, bất biến đó **không tự còn đúng**.

Cần kiểm thử cả conflict revision: hai request ghi cùng revision đầu vào thì một request có thể thành công, request còn lại phải xử lý optimistic-lock conflict thay vì âm thầm cập nhật dữ liệu và tạo event sai thứ tự.

### Vì sao không gọi Redis trực tiếp bên trong transaction?

Nếu giữ SQL transaction mở trong lúc chờ Redis hoặc broker:

- Transaction dài hơn, giữ lock và connection lâu hơn.
- Redis ghi thành công rồi SQL rollback vẫn gây lệch.
- DB và Redis không trở thành atomic chỉ vì lệnh cache chạy trong một khối `@Transactional`.

Transactional outbox để phần phát sự kiện ngoài đường commit, đổi lại chấp nhận **eventual propagation** và cần cơ chế quan sát/khắc phục.

## 8. Spring Boot: viết nghiệp vụ và outbox cùng transaction

Mã minh họa dùng Spring và `NamedParameterJdbcTemplate`. Các class DTO/result và cách mapping HTTP do ứng dụng định nghĩa; đoạn code tập trung vào thứ tự các thao tác.

```java
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {
    private final NamedParameterJdbcTemplate jdbc;

    public ProductCommandService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public long rename(
            String tenantId, String productId,
            long expectedRevision, String newName) {

        Long newRevision = jdbc.queryForObject(
            """
            UPDATE products
               SET name = :name, revision = revision + 1
             WHERE tenant_id = :tenant
               AND product_id = :product
               AND revision = :expected
             RETURNING revision
            """,
            Map.of(
                "name", newName,
                "tenant", tenantId,
                "product", productId,
                "expected", expectedRevision
            ),
            Long.class
        );
        // Nếu không có hàng, queryForObject ném exception:
        // cần map optimistic-lock conflict thành HTTP 409 tại ranh giới API.

        jdbc.update(
            """
            INSERT INTO cache_outbox (
                event_id, tenant_id, aggregate_type, aggregate_id,
                aggregate_revision, event_type,
                event_schema_version, payload
            )
            VALUES (
                :eventId, :tenant, 'PRODUCT', :product,
                :revision, 'PRODUCT_CHANGED', 1,
                CAST(:payload AS jsonb)
            )
            """,
            Map.of(
                "eventId", UUID.randomUUID(),
                "tenant", tenantId,
                "product", productId,
                "revision", newRevision,
                "payload", "{}"
            )
        );
        return newRevision;
    }
}
```

**Điều kiện cần khi sử dụng ví dụ:**

1. Cả hai lệnh phải tham gia **cùng transaction manager và cùng database**. Kết nối/transaction phải được Spring quản lý chính xác; transaction không áp dụng qua self-invocation proxy theo cấu hình thông dụng.
2. `tenantId`/`productId` đã được validate và authorize; key/tenant không được dựa trên header không đáng tin mà bỏ qua kiểm soát truy cập.
3. Payload event thực tế nên chứa metadata cần thiết hoặc đủ thông tin để consumer tra cứu, trong ví dụ chỉ là `{}`.
4. `@Transactional` không làm Redis hay broker tham gia transaction. Relay chạy **sau DB commit**, độc lập.
5. Tại API, response có thể trả revision mới và một trạng thái cho biết dữ liệu nguồn đã commit; **không** gọi đó là “tất cả cache đã đồng bộ”.

### Vì sao `@TransactionalEventListener(AFTER_COMMIT)` chưa thay thế outbox?

Listener chạy sau commit có ích để **kích hoạt nhanh** một công việc, nhưng nếu process chết ngay sau commit và trước khi listener hoàn tất, ý định publish có thể mất nếu nó chỉ nằm trong bộ nhớ. Outbox lưu công việc trong DB, để relay khôi phục sau restart. Có thể dùng callback sau commit làm *tín hiệu đánh thức relay* nhưng không được coi callback đó là nguồn độ bền duy nhất.

## 9. Relay bằng polling: đọc event đã commit

Một polling relay định kỳ lấy các event chưa xử lý từ outbox, claim một batch rồi gửi tới broker/consumer.

Ví dụ PostgreSQL dùng `FOR UPDATE SKIP LOCKED` để nhiều worker không claim cùng một hàng **trong cùng thời điểm transaction claim**:

```sql
WITH selected AS (
    SELECT id
      FROM cache_outbox
     WHERE delivered_at IS NULL
       AND available_at <= now()
       AND (lease_until IS NULL OR lease_until < now())
     ORDER BY id
     FOR UPDATE SKIP LOCKED
     LIMIT 100
)
UPDATE cache_outbox AS o
   SET claimed_by = :worker_id,
       lease_until = now() + INTERVAL '30 seconds',
       attempts = attempts + 1
  FROM selected
 WHERE o.id = selected.id
RETURNING
    o.id, o.event_id, o.tenant_id, o.aggregate_id,
    o.aggregate_revision, o.event_type, o.payload;
```

**Quy trình đúng về ý nghĩa:**

1. Claim batch trong một **transaction ngắn**, commit lease.
2. Ngoài transaction claim, gửi từng event tới broker hoặc chạy consumer; có timeout/bounded concurrency.
3. Chỉ đánh dấu `delivered_at` sau khi nhận được **ACK có ý nghĩa chính xác theo tầng cần bảo đảm**.
4. Nếu thất bại, đặt `available_at` theo retry/backoff, giải phóng hoặc để lease hết hạn có kiểm soát.
5. Khi worker chết, lease hết hạn và worker khác nhận lại event, tạo khả năng delivery lặp.

**Lưu ý race lease:** worker A có thể hết lease nhưng vẫn đang publish, trong khi worker B claim cùng event. Vì vậy cần event ID cố định, consumer idempotent và thao tác cache theo revision. Việc claim với `SKIP LOCKED` **không mang lại exactly-once processing**.

Không giữ transaction DB mở trong suốt một lần gọi broker/Redis chậm; lock dài và connection pressure có thể ảnh hưởng đường ghi. Lease cần được gia hạn có kiểm soát nếu xử lý dài, với token/owner khi ACK để worker cũ không đánh dấu nhầm hàng đã được claim lại.

### ACK đúng thời điểm

Nếu publish lên broker:

```text
DB outbox -> publish -> broker ACK -> đánh dấu delivered_at
```

Nếu process chết **sau broker ACK nhưng trước khi đánh dấu delivered_at**, relay sẽ gửi lại event. Đó là một dạng duplicate bình thường.

Nếu relay gọi Redis trực tiếp, chỉ ACK outbox sau khi lệnh invalidation/repair đạt tiêu chí chấp nhận; nếu còn Caffeine L1 phải nhận thông báo, ACK Redis không tự đồng nghĩa mọi L1 đã xử lý.

## 10. Relay bằng CDC (change data capture)

Một phương án khác dùng CDC đọc thay đổi đã commit từ transaction log của DB, ví dụ một nền tảng CDC chuyển bản ghi INSERT outbox sang broker.

Ưu điểm tiềm năng:

- Không cần ứng dụng polling liên tục bảng outbox.
- Có thể giảm tải truy vấn bảng khi số event lớn và phù hợp hệ sinh thái streaming.
- Dùng commit log giúp xác định các thay đổi đã commit theo khả năng của connector.

Rủi ro/công việc vẫn cần xử lý:

- Connector, replication slot/log retention, broker và schema event có vòng đời vận hành riêng.
- Failover/restart có thể dẫn đến duplicate hoặc replay; cần idempotency.
- Thứ tự giữa các aggregate, partition và topic không tự bảo đảm global order.
- Nếu connector bị tụt hậu lâu, dữ liệu cache vẫn stale; cần monitoring lag và phương án bypass/repair.
- Không được đồng nhất “CDC đọc được commit” với “mọi reader đã nhìn thấy revision mới”.

**Chọn polling hay CDC:** dựa vào throughput, năng lực vận hành, latency mong muốn, dung lượng WAL, độ phức tạp và yêu cầu replay. Cả hai vẫn tuân thủ nguyên lý cốt lõi: **business update và outbox record commit nguyên tử**.

## 11. Consumer: invalidate hay refresh?

Khi nhận `PRODUCT_CHANGED(t42, p17, revision 30)`, consumer thường có hai hướng.

### 11.1. Invalidate theo key

Tính những key bị ảnh hưởng và xóa chúng:

```text
event: PRODUCT_CHANGED(t42,p17,30)
  -> invalidate product detail variants
  -> invalidate category/list dependencies
  -> publish invalidation to L1
  -> next read loads source
```

**Ưu điểm:** không cần dựng DTO tại consumer; tránh ghi một payload lấy từ event đã cũ. Dễ phối hợp cache-aside.

**Giới hạn:** request sau khi xóa có thể miss và tạo tải nguồn; nếu nhiều key bị xóa cùng lúc, cần single-flight/rate limit. Một loader đã đọc bản v29 **trước** invalidation vẫn có thể hoàn tất muộn và đưa v29 trở lại, trừ khi có version/generation guard.

### 11.2. Refresh/materialize ngay

Consumer đọc nguồn và put payload revision mới vào cache.

**Ưu điểm:** hot key có thể hit ngay sau đồng bộ, tránh một số cold miss.

**Giới hạn:** consumer phải dựng đúng projection, locale và dependency; tăng tải DB ngay khi có write. Nếu đọc một read replica bị lag, nó có thể nạp bản trước đó; nếu event cũ đến muộn, consumer có thể ghi lùi.

**Lựa chọn thường phù hợp:** invalidate là mặc định dễ an toàn hơn cho dữ liệu dẫn xuất phức tạp; refresh cần revision-aware publish và đo lợi ích so với chi phí. Với cả hai, quyết định cần gắn với hợp đồng freshness và hot-key working set.

## 12. At-least-once: xử lý event trùng là yêu cầu bắt buộc

Outbox với relay retry thường cung cấp hiệu quả vận hành **at-least-once delivery**, không phải exactly once.

Ví dụ:

```text
t0  Relay gửi event E30 lên broker
t1  Broker ghi thành công, nhưng response ACK bị mất
t2  Relay timeout, không đánh dấu outbox delivered
t3  Relay retry E30
t4  Consumer nhận E30 lần thứ hai
```

Một consumer phù hợp cần:

1. Gắn mọi lần retry với **cùng eventId**.
2. Xử lý `DEL`/invalidate một key lặp lại như một hành động có thể chấp nhận.
3. Nếu có nghiệp vụ phụ, không tạo side effect không idempotent mỗi lần thấy event.
4. Với refresh, so `aggregateRevision` để không ghi revision cũ lên revision mới.
5. Khi có inbox/dedup table, dùng uniqueness theo event ID và **đặt đúng ranh giới atomic** giữa ghi nhận đã xử lý và thay đổi trạng thái đích.

Nếu consumer có một bảng `processed_events` nhưng insert vào đó xong rồi crash trước Redis invalidate, lần retry có thể bị bỏ qua và cache vẫn cũ. Việc dedup phải được thiết kế cùng phạm vi trạng thái tiêu thụ hoặc dùng cơ chế idempotent có retry; **“đã thấy ID” không tự đồng nghĩa “đã hoàn tất invalidation”**.

## 13. Sai thứ tự: revision mới đến trước revision cũ

Giả sử DB cập nhật theo thứ tự revision 30 rồi 31, nhưng event tới consumer như sau:

```text
Event E31 -> tới trước
Event E30 -> tới sau (retry/broker partition/job chậm)
```

Nếu consumer **ghi đè payload trong event** mà không kiểm tra version, bản v30 có thể ghi đè v31.

### Phân biệt hai chính sách

- **Invalidate không điều kiện:** event cũ đến sau thường gây thêm miss khi nó xóa entry mới, nhưng không trực tiếp ghi payload cũ. Dẫu vậy, load race vẫn có thể tái tạo bản cũ, và xóa nhiều lần gây tải.
- **Refresh có điều kiện:** chỉ publish nếu revision không cũ hơn entry hiện tại và cùng domain/version; thao tác kiểm tra+ghi phải đủ nguyên tử tại cache.

Ví dụ nếu Redis lưu giá trị trong hash có field `revision`:

```lua
-- KEYS[1] = cache key
-- ARGV[1] = aggregateRevision của event
local current = redis.call("HGET", KEYS[1], "revision")
if current == false then
    return 0
end
if tonumber(current) < tonumber(ARGV[1]) then
    return redis.call("UNLINK", KEYS[1])
end
return 0
```

Script này là minh họa **invalidate có điều kiện theo revision**, tránh event v30 xóa một entry đã ở v31.

**Giới hạn bắt buộc hiểu:**

- Redis key phải là hash với trường `revision` như giả định; `HGET` không áp dụng cho string/JSON value.
- Cần biết revision thuộc cùng aggregate/version domain; list cache phụ thuộc nhiều entity không có cùng revision đơn.
- Trạng thái “key trống” không lưu giữ được min revision. Một loader cũ có thể put v30 vào key trống; cần generation/fencing hoặc kiểm tra nguồn ở mọi đường populate.
- So sánh version và chỉnh sửa phải nằm trong thao tác nguyên tử thích hợp. Script Redis không làm DB và Redis trở thành một transaction.
- Delete event có thể cần tombstone/revision xóa để ngăn event cũ tạo lại dữ liệu đã xóa.

## 14. Race còn lại: loader cũ ghi lại sau invalidation

Outbox bảo đảm event không bị mất do application crash sau commit, nhưng **không tự chặn một loader đang chạy**:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as DB
    participant W as Writer
    participant O as Outbox consumer
    participant Cache as Cache
    R->>Cache: Miss key K
    R->>DB: Load revision 29
    W->>DB: COMMIT revision 30 + outbox
    O->>Cache: Invalidate K
    Cache-->>O: ACK
    DB-->>R: Kết quả revision 29
    R->>Cache: Put revision 29 và TTL mới
    Note over Cache: Cache có thể lại chứa bản cũ!
```

Bảo vệ cần đặt tại **đường đọc và populate**, không chỉ consumer:

- Sử dụng generation/version của nguồn để từ chối put từ loader cũ.
- Đảm bảo mọi đường ghi cache (read-through, refresh, write-through, consumer) áp dụng cùng quy tắc không ghi lùi.
- Với cache theo versioned key, reader phải chọn **current version** từ nguồn tin cậy; con trỏ version cũng có thể stale nếu chỉ cache với TTL dài.
- Với dữ liệu yêu cầu đúng đắn mạnh, có thể bypass cache hoặc xác minh minimum revision trước khi trả.

Một hàng rào chỉ so với revision hiện có trong cache còn thiếu khi entry bị eviction hoặc invalidation khiến slot trống. Trường hợp đó cần **dấu mốc current/min revision không bị mất theo entry**, hoặc kiểm tra nguồn ở điểm phù hợp.

## 15. Đối tượng bị xóa, negative cache và event CREATE

Các sự kiện cần được thiết kế đầy đủ cho vòng đời entity:

| Sự kiện | Cache có thể còn gì? | Điều cần xử lý |
| --- | --- | --- |
| **CREATE revision 1** | Negative entry “NOT_FOUND” | Invalidate negative cache; nạp bản mới theo nguồn |
| **UPDATE revision 30** | Detail/list bản cũ | Invalidate/refresh đúng key phụ thuộc |
| **DELETE revision 31** | Payload revision 30 | Invalidate hoặc tombstone có version |
| **RECREATE** cùng ID | Tombstone cũ hoặc entry từ lifecycle trước | Cần identity/generation phân biệt incarnation nếu revision có thể reset |

Nếu xóa vật lý bản ghi, nguồn có thể không còn row để cấp revision cho sự kiện DELETE. Có thể cần bảng tombstone/change sequence hoặc một aggregate version registry bền vững. Nếu recreate cùng ID và reset revision về 1, so sánh đơn giản `1 < 31` có thể từ chối một bản mới hợp lệ; cần một **generation/incarnation ID** hoặc quy tắc version không tái sử dụng.

Không cache kết quả phân quyền như một negative entry dùng chung giữa tenant/user nếu key không bao gồm phạm vi truy cập. Cache invalidation không thay thế authorization.

## 16. Khi một event ảnh hưởng nhiều key

Một thay đổi giá sản phẩm có thể làm stale:

- `product-detail:{tenant}:{id}:{locale}`
- `category-products:{tenant}:{category}:{locale}`
- `search-results:{tenant}:{filterDigest}`
- `cart-preview:{tenant}:{cartId}`
- `recommendations:{tenant}:{segment}:{modelVersion}`

Nếu không thể liệt kê toàn bộ query key liên quan bằng một danh mục hữu hạn, nên dùng:

1. **Generation theo nhóm:** thay `catalogGeneration` khiến request mới dùng namespace/key khác.
2. **Dependency index:** track quan hệ nguồn → cache key, nếu chi phí và tính đầy đủ chấp nhận được.
3. **TTL có hợp đồng độ mới phù hợp:** dùng làm lớp dự phòng, không giả định thay thế nhất quán mạnh.
4. **Đọc nguồn có thẩm quyền** tại các điểm quyết định quan trọng.
5. **Invalidation theo vùng nhỏ** có giới hạn và kiểm soát stampede, nếu không có key mapping chi tiết.

Không dùng `KEYS search:*` trên Redis production để xóa mọi kết quả tìm kiếm mỗi khi sản phẩm đổi. Nếu cần quét, phải thiết kế `SCAN` có giới hạn, nhưng quét keyspace không tạo ra dependency map chính xác ngay tại commit.

## 17. Redis L2 và Caffeine L1: outbox đồng bộ những tầng nào?

Ví dụ hệ thống:

```text
DB + outbox -> broker -> Redis invalidator
                              |
                              +--> thông báo invalidate
                                      |
                                      +--> App A / Caffeine L1
                                      +--> App B / Caffeine L1
                                      +--> App C / Caffeine L1
```

Nếu Redis đã xóa v29 nhưng App B mất thông báo, Caffeine của B có thể còn trả v29. Một event outbox duy nhất **không tự được chuyển đến tất cả L1**.

Cần chọn và ghi rõ mô hình:

| Phương án | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Chỉ Redis L2, không dùng L1 cho dữ liệu nhạy cảm | Ít phạm vi lệch, đơn giản hơn | Thêm một lượt mạng cho hit |
| Redis L2 + L1 TTL ngắn | Đọc nhanh, giới hạn một phần tuổi L1 | Không tự có bounded staleness so với DB |
| Durable consumer per service group | Theo dõi ACK/backlog tốt hơn | Cần group/partition và chiến lược phân phối tới từng replica |
| Broadcast event tới các L1 | Phản ứng nhanh khi kết nối tốt | Broadcast không bền vững có thể mất event lúc instance offline |
| Version/generation check ở read path | Giảm rủi ro L1 bị lỡ sự kiện | Cần nguồn current version đủ đáng tin và chi phí kiểm tra |

**Phân biệt fan-out:** trong nhiều message broker, một consumer group chỉ giao một event cho **một** thành viên của group, không phải cho mọi instance. Nếu yêu cầu mỗi L1 đều nhận invalidation, cần broadcast phù hợp, group riêng theo instance với lifecycle rõ ràng, hoặc version-check/resync. Không mặc định “cả ba app cùng subscribe topic” nghĩa mỗi app đều nhận bản tin.

Với Redis Pub/Sub, thông điệp có thể mất đối với subscriber offline. Vì vậy cần cơ chế resync generation hoặc TTL/bypass với giới hạn rõ ràng khi instance reconnect. Việc một L1 bỏ lỡ event không được biến thành stale vô hạn.

## 18. Spring Cache: outbox không thay cho cache API và ngược lại

Spring Cache cung cấp cách dùng `@Cacheable`, `@CacheEvict`, `@CachePut` hoặc `CacheManager` để thao tác cache. Nó **không tự lưu outbox event cùng transaction nghiệp vụ**, không tự chạy relay và không bảo đảm transaction xuyên DB–Redis.

Ví dụ consumer sau khi nhận event có thể gọi:

```java
public void onProductChanged(ProductChanged event) {
    // Ví dụ cache dạng key đơn giản; thực tế tính tất cả key liên quan.
    String key = event.tenantId() + ":" + event.productId();

    org.springframework.cache.Cache cache =
        cacheManager.getCache("product-details");

    if (cache != null) {
        cache.evict(key);
    }
}
```

Đây là mã phác họa, không chứa các class/bean đầy đủ. Trong thực tế:

- Nếu key do SpEL/KeyGenerator tạo, consumer phải tái tạo **chính xác** format tương ứng, hoặc adapter cung cấp một hàm key chung.
- `cache.evict(key)` tác động tới provider tương ứng. Nếu CacheManager là Caffeine tại một instance, nó **không evict mọi JVM**.
- Với cache nhiều tầng, cần điều phối cả Redis L2 và Caffeine L1 theo cùng chuẩn.
- Phải định nghĩa thời điểm ACK consumer, xử lý exception và retry.
- Không nhầm thứ tự `@Transactional`/`@CacheEvict` với một bảo đảm tự động “sau commit, event không mất”; outbox giải quyết độ bền của sự kiện ở DB, nhưng còn phải tích hợp consumer.

## 19. Retry, poison event và dead-letter queue

Có ba loại lỗi nên phân biệt:

1. **Tạm thời:** Redis timeout, broker unavailable, database failover. Có thể retry với exponential backoff và jitter.
2. **Dữ liệu không hợp lệ/không tương thích:** event schema lạ, không decode được. Không retry dày vô hạn; đưa vào quarantine/DLQ để xử lý.
3. **Lỗi logic hoặc nhất quán:** event revision cũ, thiếu dependency, tenant/key sai. Cần chẩn đoán, có thể bỏ qua có lý do hoặc chuyển sang repair có điều kiện.

Một event bị lỗi cố định không nên làm tắc vô hạn mọi event sau nó. Tuy nhiên, bỏ qua nó cũng không được khiến cache stale vượt yêu cầu nghiệp vụ. Cần chính sách theo aggregate/partition, khả năng xử lý sự kiện mới hơn và một đường **read safety fallback** cho dữ liệu quan trọng.

### Đánh dấu thành công là quyết định nghiệp vụ

Với một consumer invalidate Redis và gửi thông báo L1, cần mô tả:

- `DEL/UNLINK` thành công tại Redis = hoàn thành bước Redis.
- Broker ACK sau Redis = broker không cần phát lại cho bước Redis, nhưng L1 có thể chưa xóa.
- Mọi L1 nhận/ACK hoặc version-read đủ tin cậy = gần hơn với mục tiêu phục vụ dữ liệu mới.
- Nguồn và reader được xác minh không stale quá giới hạn = kết quả end-to-end cần đo.

Nếu producer chỉ cần *at-least-once delivery* còn consumer L1 là eventual, đừng đặt tên metric `cache_fully_synced_total` ngay sau Redis ACK.

## 20. TTL và eviction là hàng phòng vệ, không phải cơ chế phát event

Khi consumer bị chậm, Redis entry có TTL có thể cuối cùng hết hạn. Điều này hữu ích nhưng:

- TTL không gắn với thời điểm commit DB.
- L1 có thể cấp lại TTL khi nạp từ Redis cũ.
- Read replica lag có thể refill bản cũ sau khi entry hết hạn.
- Async loader cũ có thể publish sau invalidation.
- Negative cache hoặc key dẫn xuất có thể không nằm trong sự kiện đã xử lý.

Do đó outbox + TTL không tự chứng minh mạnh hơn “có cơ hội hội tụ sau một thời gian” nếu chưa có các invariant và retry/read fallback phù hợp.

Nếu hệ thống yêu cầu “sau commit 5 giây phải thấy bản mới”, cần cách phát hiện event lag và **dừng phục vụ bản không thể xác minh** trước khi vượt hạn. Một job đối soát định kỳ chạy mỗi 10 phút không thể thay thế cơ chế cho hạn 5 giây.

### Tác động lên dung lượng

Outbox có chi phí lưu trữ riêng: event chờ, bản tin đã gửi giữ để audit, retry metadata, index, WAL và backup. Nếu relay dừng, bảng có thể tăng nhanh và ảnh hưởng DB vốn phục vụ nghiệp vụ chính. Cần theo dõi backlog và chính sách xóa/partition/archiving bản ghi đã xử lý, tránh xóa event pending chưa được xác nhận.

## 21. SLO và phép đo thực tế

Ví dụ mục tiêu vận hành:

> 99,9% thay đổi cấu hình đã commit khiến tất cả đường đọc phục vụ bản mới trong 5 giây. Khi không thể xác nhận độ mới, request phải bypass cache hoặc trả lỗi theo hợp đồng.

Đây chỉ là **SLO minh họa**, không phải một cam kết cứng mặc định. Nếu nghiệp vụ yêu cầu mọi request phải đúng tức thời, phải dùng thiết kế nhất quán chặt hơn; tỷ lệ 99,9% không thay thế bảo đảm tuyệt đối.

### Các chỉ số cần thu thập

| Metric | Mục đích |
| --- | --- |
| `outbox_pending_events` | Số event chưa được giao/ACK |
| `outbox_oldest_pending_age_seconds` | Tuổi event pending lâu nhất |
| `outbox_publish_latency_seconds` | Thời gian relay gửi và nhận ACK |
| `outbox_delivery_attempts_total` | Số attempt, retry và duplicate |
| `outbox_dlq_total` | Event bị cách ly vì lỗi không thể xử lý tự động |
| `cache_invalidation_errors_total` | Lỗi xóa/refresh Redis hoặc L1 |
| `cache_invalidation_lag_seconds` | Thời gian từ mốc nguồn được công nhận đến khi cache xử lý |
| `cache_revision_mismatch_total` | Số entry không đúng revision đã kiểm tra |
| `cache_stale_served_total` | Số request thực sự phục vụ bản cũ so với nguồn |
| `cache_stale_age_seconds` | Độ cũ của kết quả phục vụ tính từ commit/snapshot thích hợp |
| `cache_hit/miss/eviction` | Hiệu quả cache và áp lực dung lượng |
| `db_source_qps, api_latency_p95/p99` | Tác động khi invalidation làm tăng miss |

**Lưu ý timestamp:** `outbox.created_at` có thể được ghi trước khi transaction commit và không phải timestamp commit chính xác. Nếu đo SLO từ commit, phải có cách lấy mốc commit hoặc một proxy được mô tả sai số, tránh suy ra số liệu chính xác từ timestamp không đúng nghĩa.

Metric nên phân theo loại event/cache/consumer và có số nhãn hữu hạn. Không dùng raw `tenantId`, `productId` hoặc user input làm metric label có cardinality lớn hoặc nguy cơ lộ thông tin.

## 22. Kịch bản lỗi phải diễn tập

| Tình huống | Cách mô phỏng | Kỳ vọng |
| --- | --- | --- |
| INSERT outbox thất bại | Gây lỗi khi ghi event trong transaction | Business update rollback, không có commit thiếu event |
| DB commit thành công, app chết | Kill process sau commit trước publish | Relay đọc outbox sau restart và xử lý |
| Broker ACK bị mất | Publish thành công nhưng relay timeout | Có thể phát lặp; consumer xử lý idempotent |
| Worker hết lease | Tạm dừng lâu giữa claim và ACK | Worker khác claim lại, không mất event |
| Event đến sai thứ tự | Phát E31 rồi E30 | Cache không bị ghi lùi revision |
| Consumer gặp event schema lạ | Đưa payload không decode được | Quarantine/DLQ, cảnh báo, không retry vô hạn |
| Redis unavailable | Tắt Redis khi xử lý event | Retry/backoff; outbox không bị ACK sai |
| Một Caffeine L1 offline | Ngắt kênh invalidation ở một instance | Resync/version check, không stale quá hợp đồng |
| Loader cũ hoàn tất muộn | Load v29; commit v30; invalidate; put v29 | Version/generation chặn tái tạo v29 |
| DB read replica lag | Primary v30, replica v29 | Không refresh cache bằng v29 nếu min revision là 30 |
| Negative cache sau CREATE | Cache NOT_FOUND rồi insert bản mới | Event xóa negative entry |
| DELETE và replay update cũ | Delete revision 31, nhận lại event revision 30 | Không tái tạo object đã xóa |
| Backlog nhiều giờ | Dừng relay lâu rồi khôi phục | Có theo dõi oldest age, throttling và chính sách read safety |
| Rolling deploy schema event | Producer mới gửi event khi consumer cũ còn chạy | Chấp nhận/route theo schema version hoặc dừng có kiểm soát |
| Outbox tăng kích thước | Cho pending accumulation | DB vẫn còn headroom, retention không xóa event chưa xử lý |

Với test concurrency, tạo chủ động thứ tự hoàn tất khác nhau thay vì chỉ gửi request tuần tự và hy vọng race tự xảy ra.

## 23. Ví dụ end-to-end: thay đổi quy tắc giao hàng

Một dịch vụ tính phí có:

- PostgreSQL lưu quy tắc theo `tenantId + regionId` và revision.
- Redis L2 cache rule để giảm tải DB.
- Bốn replica Spring Boot có Caffeine L1.
- Consumer outbox xử lý thay đổi rule sau commit.
- Hợp đồng: sau khi admin cập nhật được xác nhận, request tính phí mới phải dùng rule mới trong tối đa **5 giây**; bước chốt đơn phải xác minh rule/snapshot có thẩm quyền.

### Thiết kế đề xuất

**Write path:**

1. Validate/authorize thay đổi.
2. Trong cùng PostgreSQL transaction, tăng `rulesRevision` và INSERT event `SHIPPING_RULE_CHANGED`.
3. Commit, trả revision trong response. Không cam kết cache đã hoàn tất nếu chỉ DB commit.
4. Relay đọc outbox đã commit và publish event với ID cố định.

**Event consumer:**

1. Xác minh event schema, tenant, region và revision.
2. Invalidate hoặc chuyển generation của Redis rule cache.
3. Thông báo L1; instance không nhận event phải có đường resync/version check.
4. ACK theo mốc đã định, retry khi lỗi và không ghi đè revision mới bằng event cũ.

**Read path:**

1. Tính key đủ tenant, region, rule version và tham số thực sự ảnh hưởng phép tính.
2. Nếu có minimum accepted revision, không trả entry thấp hơn revision đó.
3. Nếu cache không chứng minh được độ mới trong giới hạn 5 giây, bypass sang nguồn có thẩm quyền hoặc trả lỗi phù hợp, giới hạn tải nguồn.
4. Khi nạp cache, dùng generation/version guard để chống loader cũ publish.

**Chốt đơn:** áp transaction hoặc bước xác minh có thẩm quyền về phiên bản rule và số tiền tại điểm quyết định. Một cache hit ngay sau outbox event **không tự thay thế** bước này.

### Sơ đồ kiểm soát hoàn chỉnh

```mermaid
flowchart TD
    A["Admin thay đổi rule"] --> B["DB TX: update + outbox"]
    B --> C{"COMMIT?"}
    C -- "Không" --> D["Rollback cả hai"]
    C -- "Có" --> E["Trả revision nguồn"]
    E --> F["Relay publish/retry"]
    F --> G["Consumer invalidate Redis + báo L1"]
    G --> H["ACK theo hợp đồng"]
    I["Request tính phí"] --> J{"Cache đáp ứng min revision/freshness?"}
    J -- "Có" --> K["Dùng giá trị hợp lệ"]
    J -- "Không" --> L["Đọc nguồn/phiên bản có thẩm quyền"]
    L --> M["Put có generation guard"]
    M --> K
```

Hệ thống này dùng TTL/eviction để kiểm soát dung lượng, outbox để không mất **ý định cập nhật**, revision để tránh sử dụng bản quá cũ và đường đọc có bảo vệ để đáp ứng ràng buộc nghiệp vụ.

## 24. Bài thực hành tự thiết kế

Cho hệ thống danh mục:

- 10 replica ứng dụng.
- PostgreSQL primary và một read replica có thể lag vài giây.
- Redis L2 cùng Caffeine L1 ở mỗi replica.
- Một triệu cache key, gồm detail, list và negative cache.
- Khi thay đổi trạng thái xuất bản sản phẩm, kết quả hiển thị phải cập nhật trong 10 giây.
- Relay dùng polling; trong một sự cố, broker mất kết nối 15 phút.
- Admin có thể rollback release trong 1 giờ; consumer nhận event lặp và sai thứ tự.

**Câu hỏi:**

1. Thiết kế business transaction và bảng outbox để không mất event khi DB commit.
2. Định nghĩa payload của một `PRODUCT_PUBLICATION_CHANGED` event, phân biệt `eventId` và `aggregateRevision`.
3. Viết điều kiện claim/lease và giải thích vì sao ACK bị mất có thể tạo duplicate.
4. Làm sao xử lý event `revision 51` đến trước `revision 50`?
5. Những key nào bị ảnh hưởng khi một sản phẩm chuyển từ unpublished sang published?
6. Nếu Redis invalidation thành công nhưng một L1 bỏ lỡ thông báo, chuyện gì xảy ra?
7. Khi broker dừng 15 phút, chỉ dựa vào outbox và TTL có chắc đáp ứng SLO 10 giây không?
8. Chọn metric/fault injection cho mục tiêu kiểm chứng end-to-end.

### Đáp án gợi ý

**1. Transaction:** cập nhật bản ghi có optimistic locking/revision và INSERT outbox trong cùng DB transaction. Nếu một bước thất bại phải rollback cả hai.

**2. Event:** ID duy nhất, tenant/product, trạng thái/loại thay đổi, revision, schema version; chỉ chứa dữ liệu cần để consumer tính dependency. Event ID dùng dedup, revision dùng để so thứ tự và bảo vệ không ghi lùi.

**3. Delivery:** relay claim bằng lease có owner/token, phát ngoài transaction claim và chỉ ACK sau mốc yêu cầu. Nếu publish thành công nhưng ACK/mark-delivered lỗi, event sẽ được phát lại. Không suy ra exactly once.

**4. Ordering:** với payload refresh, từ chối bản 50 sau 51 theo compare-and-publish nguyên tử. Với invalidate, tránh xóa không cần thiết bản 51 và vẫn bảo vệ loader cũ.

**5. Dependencies:** detail theo tenant/locale, danh sách danh mục, search results, negative cache liên quan và các aggregation phụ thuộc publish state. Cần generation/dependency index khi không thể biết hết bộ lọc query.

**6. L1:** mỗi JVM giữ bản riêng. Redis DEL không tự evict L1; cần broadcast + resync/version check hoặc giới hạn tuổi có thể chứng minh phù hợp.

**7. Backlog:** không. Outbox giữ event để xử lý sau, nhưng không rút ngắn khoảng 15 phút. Đường đọc cần bảo vệ freshness hoặc bypass cache trong thời gian consumer tụt hậu.

**8. Đo:** thời gian từ commit đến last stale read theo từng replica; oldest pending age, processing lag, retry, DLQ, revision mismatch, cache stale age, Redis errors, p95 latency, DB QPS. Mô phỏng crash sau commit, mất ACK, replica lag, sự kiện đảo thứ tự và loader hoàn tất muộn.

## 25. Checklist triển khai transactional outbox cho cache

- [ ] Business update và INSERT outbox dùng **cùng transaction DB thực sự**.
- [ ] Nếu outbox insert lỗi, business transaction không được commit đơn lẻ.
- [ ] Event có ID ổn định, tenant/aggregate ID, revision và schema version.
- [ ] Không đặt payload nhạy cảm không cần thiết trong outbox/broker/log.
- [ ] Relay có polling/CDC, retry, lease/checkpoint và xử lý restart.
- [ ] Phạm vi ACK được định nghĩa rõ: broker accepted, Redis invalidated hay reader safe.
- [ ] Consumer idempotent; duplicate không làm phát sinh side effect sai.
- [ ] Các event sai thứ tự không ghi đè hoặc hồi sinh dữ liệu phiên bản cũ.
- [ ] Mọi loader/refresh/cache writer cùng áp version/generation guard khi cần.
- [ ] CREATE/UPDATE/DELETE, negative cache và bản ghi được tạo lại đều được xử lý.
- [ ] Dependency map bao phủ detail, list, search và kết quả dẫn xuất quan trọng.
- [ ] Redis L2 và các instance Caffeine L1 có cơ chế sync/resync phù hợp.
- [ ] Chính sách read-your-writes/bounded staleness được thiết kế **ngoài outbox**.
- [ ] Có TTL/eviction, nhưng không dùng chúng như bằng chứng duy nhất cho nhất quán.
- [ ] Có SLO/metric commit-to-fresh, backlog, retry, DLQ, cache mismatch.
- [ ] Đã kiểm thử crash sau commit, ACK bị mất, event đảo thứ tự, Redis lỗi, replica lag.
- [ ] Có retention/partition/archiving outbox mà không xóa nhầm event chưa xử lý.
- [ ] Có runbook cho backlog vượt giới hạn, poison event và chế độ bypass cache.

## Kết luận

**Transactional outbox giúp bảo đảm rằng khi dữ liệu nguồn commit, ý định phát sự kiện đồng bộ cache cũng được lưu trong cùng một giao dịch.** Nó giải quyết khe hở có thể mất invalidation giữa DB commit và lời gọi Redis/broker, đặc biệt khi ứng dụng crash.

Tuy nhiên, outbox không tự đem lại **exactly-once processing, thứ tự toàn cục, read-your-writes hoặc nhất quán mạnh** giữa PostgreSQL, Redis và Caffeine. Thành công của kiến trúc phụ thuộc relay đáng tin, consumer idempotent/version-aware, chống loader cũ ghi trở lại, kiểm soát các key dẫn xuất, cơ chế resync nhiều tầng và phép đo độ mới trên đường đọc.

Khi kết hợp đúng outbox với cache key, TTL, eviction, invalidation, chống cache stampede và đo lường vận hành, hệ thống DATA_CACHING có thể giảm độ trễ và tải nguồn mà vẫn có cơ chế phục hồi có thể kiểm chứng sau các lỗi giao dịch và phân tán.
