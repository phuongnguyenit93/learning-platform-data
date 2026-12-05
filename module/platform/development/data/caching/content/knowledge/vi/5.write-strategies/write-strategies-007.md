# Xử lý ghi thành công ở nguồn nhưng thất bại ở cache

> **Chương:** Chiến lược ghi  
> **Module:** `DATA_CACHING`

## 1. Tình huống cốt lõi: dữ liệu gốc đã đổi, cache chưa đổi

Giả sử dịch vụ bán hàng dùng PostgreSQL làm nguồn dữ liệu có thẩm quyền và Redis để tăng tốc đọc sản phẩm. Ứng dụng cập nhật giá sản phẩm `P42` từ **100.000 đồng** lên **120.000 đồng**; transaction trong PostgreSQL đã **commit thành công**, nhưng lệnh xóa `product:P42` khỏi Redis gặp timeout. Lần đọc kế tiếp vẫn thấy giá 100.000 đồng nếu Redis còn giữ bản cũ. Đây là lỗi **ghi thành công ở nguồn nhưng cập nhật/invalidation cache thất bại**.

Kịch bản này quan trọng vì module **DATA_CACHING** hướng tới việc giảm độ trễ và tải nguồn bằng cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis và Spring Cache **mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Một lần ghi DB thành công không có nghĩa mọi bản sao trong cache đã được đồng bộ.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as ProductService
    participant DB as Database
    participant R as Redis
    C->>S: PUT /products/P42 (giá 120.000)
    S->>DB: UPDATE và COMMIT
    DB-->>S: Commit thành công
    S->>R: DEL product:P42
    R--xS: Timeout hoặc mất kết nối
    Note over DB,R: DB có v2; cache có thể còn v1
    S-->>C: Phản hồi theo hợp đồng ghi đã định
```

Điểm cần chú ý: **timeout Redis không chứng minh lệnh DEL thất bại**. Lệnh có thể đã thực thi tại Redis nhưng phản hồi bị mất; hoặc chưa hề tới Redis. Kết quả của thao tác cache có thể ở trạng thái **không xác định**, trong khi kết quả ghi DB đã chắc chắn thành công.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao commit ở nguồn và ghi/xóa cache không tạo thành một transaction nguyên tử mặc định.
2. Phân biệt các trạng thái “cache còn cũ”, “cache đã được xóa” và “không biết cache có được xóa hay chưa”.
3. Thiết kế chính sách trả kết quả API, retry, TTL và phục hồi khi hậu xử lý cache lỗi.
4. Dùng **transactional outbox** để không làm mất ý định invalidation khi tiến trình chết.
5. Nhận diện race giữa loader, invalidation và event đến sai thứ tự; chọn cơ chế version thích hợp.
6. Kiểm chứng độ mới, tải nguồn, độ trễ và tình trạng backlog bằng tình huống lỗi thực tế.

## 2. Xác định ranh giới nhất quán trước khi sửa lỗi

Trước khi quyết định retry hay trả lỗi, cần ghi rõ **hợp đồng nhất quán** của từng thao tác.

| Dữ liệu/thao tác | Nguồn có thẩm quyền | Có thể đọc bản cũ? | Quyết định khi cache đồng bộ thất bại |
| --- | --- | --- | --- |
| Mô tả sản phẩm trên trang danh mục | Database sản phẩm | Có thể, trong giới hạn vài chục giây do sản phẩm quy định | Chấp nhận đồng bộ cuối cùng, theo dõi độ cũ và phục hồi |
| Giá hiển thị trên danh sách | Database giá | Có điều kiện, cần xác nhận thời điểm và ngân sách độ mới | Hiển thị theo hợp đồng; bước đặt hàng kiểm tra lại giá |
| Giá khi chốt đơn | Nguồn giá có thẩm quyền | Thường không | Đọc/xác minh nguồn trước khi tạo giao dịch |
| Tồn kho dùng để trừ hàng | Hệ thống quản lý tồn kho có thẩm quyền | Không dùng snapshot cũ để quyết định | Ghi có kiểm soát concurrency/transaction ở nguồn |
| Vai trò và quyền truy cập nhạy cảm | Nguồn xác thực/phân quyền có thẩm quyền | Phụ thuộc yêu cầu bảo mật, thường rất hạn chế | Kiểm tra nguồn hoặc fail closed khi không xác minh được |

**Câu hỏi phải chốt:** sau khi API ghi trả thành công, những lần đọc nào phải lập tức thấy giá trị mới? Đây là yêu cầu **read-your-writes**, có thể chỉ áp dụng cho người vừa ghi hoặc cho mọi client. Nếu phải bảo đảm mạnh, **xóa cache rồi hy vọng lần đọc sau nạp mới** chưa đủ: nhiều instance, replica lag và các lần load đang chạy có thể đưa dữ liệu cũ quay lại.

Đừng gộp ba mục tiêu khác nhau:

- **Tính đúng đắn nghiệp vụ:** không cho phép quyết định thanh toán dựa trên bản cache cũ.
- **Độ mới:** bản thay đổi phải xuất hiện trong giới hạn thời gian đã cam kết.
- **Tính sẵn sàng:** endpoint tiếp tục đáp ứng **đúng hợp đồng** khi Redis hoặc DB lỗi, không chỉ trả HTTP 200.

## 3. Vì sao hai lần ghi không nguyên tử?

Một transaction database có thể commit hoặc rollback các thay đổi **bên trong chính database**. Redis thông thường nằm ngoài transaction này. Mã dạng:

```java
updateProductInDatabase(product);   // DB commit thành công
redis.delete("product:" + product.id()); // có thể thất bại
```

chứa **hai side effect độc lập**. Không có phép bảo đảm mặc định rằng cả hai cùng thành công hoặc cùng rollback. Các trường hợp:

| Trạng thái nguồn | Trạng thái cache | Hệ quả |
| --- | --- | --- |
| Commit thành công | Invalidation thành công | Lần đọc sau sẽ miss và có cơ hội nạp dữ liệu mới |
| Commit thành công | Invalidation thất bại | Cache có thể tiếp tục chứa bản cũ |
| Commit thành công | Invalidation không rõ kết quả | Không thể kết luận cache hiện còn entry hay đã xóa |
| Commit thành công | Ứng dụng chết trước khi invalidation | Nếu không có nhật ký bền vững, ý định xóa có thể mất |
| Commit thất bại | Cache đã bị cập nhật hoặc xóa trước commit | Có thể cache thông tin chưa commit, hoặc bị miss không cần thiết |

Lỗi thứ tư đặc biệt nguy hiểm: ứng dụng không sống đủ lâu để retry, nên “thêm khối `catch`” không thể tự khôi phục. Lỗi cuối cho thấy vì sao **thực hiện thao tác cache trước khi DB commit** có thể tạo trạng thái khó giải thích.

### 3.1. Cảnh báo về `@Transactional`

`@Transactional` của Spring thường điều khiển transaction của database/JPA, **không tự biến lệnh Redis hoặc Caffeine thành một phần của commit nguyên tử**. Nếu gọi `@CacheEvict` hoặc một thao tác Redis khi phương thức `@Transactional` vẫn đang chạy, thứ tự thực tế giữa interception, commit và cache operation phụ thuộc cách các proxy/aspect được áp dụng. Không nên suy đoán annotation nào “chạy sau cùng”; phải thiết kế ranh giới rõ ràng và kiểm thử.

Một cách an toàn hơn cho invalidation thông thường là **chỉ phát lệnh xóa sau khi commit DB được xác nhận**; cách đáng tin cậy hơn khi không được mất ý định xóa là ghi **outbox event trong cùng transaction DB**.

## 4. Các cách ứng xử sau khi DB đã commit

### 4.1. Best-effort invalidation sau commit

Ở hệ thống cho phép dữ liệu cũ trong thời gian ngắn, có thể:

1. Commit DB.
2. Thử xóa key hoặc các key liên quan.
3. Nếu Redis lỗi, ghi metric, log có ngữ cảnh và đưa công việc phục hồi vào cơ chế retry nếu có.
4. Để TTL làm lớp dự phòng cuối cùng, nếu hợp đồng độ mới cho phép.

```text
DB commit ──success──> DEL key ──success──> kết thúc
                         │
                         └─timeout/error──> ghi nhận, retry có hạn, cảnh báo
```

**Ưu điểm:** triển khai tương đối đơn giản, đường ghi không cần chờ cache sửa xong. **Nhược điểm:** nếu tiến trình chết ngay sau commit hoặc hệ thống mất log, tác vụ invalidation có thể không được thực hiện; không phù hợp nếu yêu cầu độ mới được cam kết nghiêm ngặt mà chưa có cơ chế phục hồi khác.

TTL có thể giúp **giới hạn thời gian tồn tại của một entry** khi dùng `expireAfterWrite`/expiry cố định và nguồn nạp không trả phiên bản cũ. Tuy nhiên, TTL **không tự bảo đảm** một bản cập nhật được nhìn thấy trong thời gian cố định: một loader có thể ghi lại phiên bản cũ, replica đọc trễ hoặc hệ thống vẫn phục vụ stale theo chính sách khác.

### 4.2. Retry lệnh xóa có kiểm soát

Xóa cùng một key bằng `DEL` nhiều lần có tính **idempotent về trạng thái cuối của key**: key tồn tại thì bị xóa, key đã không tồn tại thì vẫn không tồn tại. Vì vậy khi timeout và không rõ kết quả, retry DEL thường an toàn về mục đích xóa. Tuy nhiên, một lần retry muộn cũng có thể xóa bản mới vừa được cache điền lại, gây miss và tăng tải nguồn; cần giới hạn và theo dõi.

Quy tắc retry:

- Retry chỉ với lỗi có khả năng phục hồi: timeout, mất kết nối, Redis tạm không sẵn sàng. Lỗi cấu hình/key sai cần cảnh báo và sửa nguyên nhân.
- **Exponential backoff kèm jitter** để tránh hàng nghìn request cùng retry một thời điểm.
- Giới hạn tổng số lần retry, thời gian chờ và concurrency; có hàng đợi/DLQ hoặc cảnh báo khi vượt ngưỡng.
- Không retry **toàn bộ thao tác ghi nghiệp vụ** chỉ để thử xóa cache: DB đã commit, gửi lại `POST`/`PUT` có thể tạo side effect mới nếu không idempotent.
- Ghi rõ trạng thái “đã nhận yêu cầu invalidation” khác “Redis xác nhận đã xử lý”.

Trong thao tác xóa bằng Redis, phản hồi timeout có thể đi kèm kết quả không xác định. Không được coi mọi timeout là bảo đảm chưa xóa.

### 4.3. Trả lỗi hay thành công cho client?

Giả sử DB đã commit giá 120.000 đồng nhưng Redis invalidation thất bại. Nếu API trả HTTP 500 “cập nhật thất bại”, client có thể hiểu rằng DB chưa đổi và gửi lại request. Điều này nguy hiểm nếu thao tác có tính cộng dồn, gửi thông báo hoặc phát sinh giao dịch.

Với hợp đồng ghi mà **DB commit là mốc hoàn thành nghiệp vụ** và cache chỉ là bản sao tăng tốc, phản hồi `200/204` cho thay đổi đã hoàn tất thường phù hợp hơn. Tình trạng đồng bộ cache được xử lý như một công việc phục hồi độc lập, có metric và cảnh báo. Điều này chỉ hợp lệ nếu **đường đọc thực thi đúng giới hạn stale đã cam kết**.

Nếu hợp đồng yêu cầu đọc ngay lập tức trên mọi client, không thể chỉ báo thành công rồi mặc kệ stale. Phải thêm cơ chế đáp ứng hợp đồng, như buộc các lượt đọc liên quan kiểm tra nguồn/phiên bản tối thiểu, hoặc thiết kế hệ thống có đồng bộ mạnh hơn. Phản hồi HTTP `202 Accepted` cũng không tự biến hai thao tác thành nguyên tử; nó chỉ có ý nghĩa nếu API thực sự quy định yêu cầu được chấp nhận để xử lý bất đồng bộ.

## 5. Chiến lược phục hồi bền vững: transactional outbox

**Transactional outbox** giải quyết điểm mất mát giữa “DB commit xong” và “dịch vụ kịp gửi thông báo xóa cache”. Ý tưởng: **cập nhật dữ liệu nghiệp vụ và ghi một outbox event cùng một transaction trong DB**. Worker độc lập đọc event đã commit và thực hiện invalidation, retry cho đến khi hoàn thành hoặc được xử lý vận hành.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as WriteService
    participant DB as DB + Outbox
    participant W as Outbox Worker
    participant R as Redis
    C->>S: Cập nhật sản phẩm
    S->>DB: BEGIN
    S->>DB: UPDATE product, tăng version
    S->>DB: INSERT outbox event
    S->>DB: COMMIT
    DB-->>S: Commit thành công
    S-->>C: Trả thành công nghiệp vụ
    W->>DB: Lấy event chưa xử lý
    W->>R: DEL key liên quan
    alt Redis xác nhận
        R-->>W: Thành công
        W->>DB: Mark event delivered
    else Redis timeout/lỗi
        R--xW: Không xác định hoặc thất bại
        W->>DB: Đặt retryAt, tăng attempt
    end
```

### 5.1. Ghi dữ liệu và event trong một transaction

Ví dụ SQL **minh họa cho PostgreSQL**; `version` là số phiên bản tăng dần của bản ghi:

```sql
BEGIN;

UPDATE products
SET price = 120000,
    version = version + 1
WHERE id = 'P42'
RETURNING version;  -- giả sử kết quả 8

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, status, created_at
) VALUES (
    'evt-7f9...', 'PRODUCT', 'P42',
    8, 'PRODUCT_CHANGED', 'PENDING', now()
);

COMMIT;
```

Nếu transaction rollback, cả `products` và `outbox_events` cùng rollback. Nếu transaction commit, event trở thành bản ghi bền vững để worker tiếp tục thực hiện. Event chứa **key/aggregate chính xác**, `version`, định danh duy nhất, timestamp và loại thay đổi; không nên đẩy thông tin nhạy cảm hoặc toàn bộ payload không cần thiết vào event.

> **Lưu ý:** Outbox không làm DB và Redis cùng commit. Nó bảo đảm ý định đồng bộ tồn tại cùng lần ghi DB, còn việc áp dụng lên cache là **bất đồng bộ** và có thể lặp lại. Muốn phục hồi cuối cùng phải có worker chạy, chính sách retry, giám sát và xử lý lỗi kéo dài.

### 5.2. Worker chuyển outbox event thành invalidation

Pseudo-code:

```text
processPendingOutbox():
    events = outbox.claimDueEvents(limit=100, lease=30s)
    for event in events:
        try:
            cache.invalidate(keysFor(event.aggregateId))
            outbox.markDelivered(event.eventId)
        catch TransientCacheFailure as error:
            outbox.scheduleRetry(
                event.eventId,
                nextAttempt=backoffWithJitter(event.attempts)
            )
        catch NonRetryableFailure as error:
            outbox.markNeedsAttention(event.eventId, error)
```

Để chạy nhiều worker, việc **claim event** phải tránh hai worker cùng lấy cùng công việc ở trạng thái bình thường (ví dụ dùng lease và `FOR UPDATE SKIP LOCKED` trong DB). Vẫn phải thiết kế giả định **at-least-once**: worker có thể đã xóa cache rồi chết trước khi đánh dấu delivered, dẫn đến xử lý lại event.

Các điều cần có:

1. **Event ID ổn định:** dùng cho log, theo dõi, deduplication và điều tra.
2. **Idempotency:** xử lý event trùng không làm thay đổi sai trạng thái. Với invalidation thuần, xóa key lần nữa thường vô hại về correctness nhưng có thể giảm hit rate.
3. **Lease và retry:** worker chết không giữ event vĩnh viễn; retry có backoff, jitter và giới hạn tải.
4. **Thứ tự và version:** nếu dùng **ghi giá trị mới vào cache** thay vì chỉ xóa, không được để event v7 đến muộn ghi đè giá trị v8.
5. **Dead-letter / trạng thái cần xử lý:** sự kiện lỗi quá lâu phải hiển thị trên dashboard, không được biến mất âm thầm.
6. **Retention:** dọn event đã xử lý có kiểm soát; giữ đủ dữ liệu điều tra theo chính sách.

### 5.3. Không đồng nhất “đã gửi event” với “cache đã mới”

Một event `PRODUCT_CHANGED v8` chỉ cho biết thay đổi đã commit và ý định invalidation được ghi nhận. Trước khi worker chạy, Redis vẫn có thể giữ v7. Sau khi worker xóa, request đọc có thể tải lại bản v7 từ replica đang trễ. Vì thế cần **đo độ mới end-to-end** bằng version hoặc thời điểm cập nhật, không chỉ đo số event đã chuyển.

## 6. Race condition: đã xóa cache nhưng dữ liệu cũ vẫn quay lại

Thiết kế “commit DB → DEL cache” là cơ sở tốt, nhưng cần xét các lượt đọc đang nạp khi có ghi.

### 6.1. Race giữa loader và invalidation

```text
T1: Request A cache miss, bắt đầu đọc DB version v7
T2: Request B commit DB version v8
T3: Request B xóa cache key thành công
T4: Request A hoàn tất muộn, cache.put(key, v7)
T5: Request C cache hit và nhận v7
```

Redis không hỏng ở tình huống này; thứ tự tác vụ mới là nguyên nhân. Một invalidation được xác nhận thành công **không nhất thiết** khiến mọi lượt đọc sau commit nhận phiên bản mới.

Giải pháp phụ thuộc yêu cầu:

- **TTL làm lưới an toàn:** phiên bản v7 không tồn tại mãi, nhưng không loại bỏ cửa sổ stale; replica lag có thể tiếp tục nạp bản cũ.
- **Version check hoặc fencing:** lưu version nguồn trong payload; không cho phép loader đã bắt đầu với thế hệ cũ ghi vào thế hệ cache hiện tại nếu có cơ chế so sánh bảo đảm.
- **Key có version:** `product:P42:v8` không bị ghi đè bởi request nạp `product:P42:v7`. Tuy nhiên, nơi giữ **version hiện hành** vẫn phải được cập nhật nhất quán; nếu pointer “latest=v7” vẫn stale thì versioned key đơn lẻ chưa đủ.
- **Read path có yêu cầu phiên bản tối thiểu:** sau thao tác ghi, client hoặc service mang theo version v8 và yêu cầu đọc từ nguồn nếu entry cache có version nhỏ hơn v8.
- **Đọc nguồn có thẩm quyền:** endpoint đòi nhất quán mạnh có thể bypass cache cho bước quan trọng.

Nếu phải dùng lock, cần xác định phạm vi của lock (một JVM hay toàn cluster), lease hết hạn và cách xử lý writer cũ. Lock không có fencing/version có thể không loại bỏ việc ghi muộn khi lease đã hết.

### 6.2. Event đến sai thứ tự

Đối với kiểu **update cache**:

```text
DB commit v8 → event E8 đến trước: cache = v8
DB commit v9 → event E9 đến sau:  cache = v9
Mạng làm E8 bị retry muộn:        cache = v8  (sai)
```

Không nên lấy thứ tự event **nhận được** làm thứ tự commit. Cần dùng version tăng dần, áp dụng cập nhật cache chỉ khi `incomingVersion >= currentVersion` bằng thao tác so sánh/ghi **nguyên tử** phù hợp provider (ví dụ script Redis để kiểm tra version và cập nhật trong một lệnh). Nếu dùng Redis `SET` riêng sau một `GET` kiểm tra version, hai writer có thể race giữa hai lệnh.

Đối với **invalidation chỉ xóa key**, một event cũ đến muộn thường gây mất cache hit và nạp lại, không trực tiếp ghi giá trị cũ; nhưng race với loader vẫn cần được xử lý. Do đó, nếu không bắt buộc đẩy ngay giá trị mới, **invalidate + read-through/cache-aside** thường có mô hình lỗi đơn giản hơn “update cache bằng mọi event”.

## 7. Cache phân tán và nhiều lớp: xóa ở đâu mới đủ?

Giả sử ứng dụng có **Caffeine L1 trên bốn JVM** và **Redis L2**:

```text
Request → Caffeine L1 (mỗi instance) → Redis L2 → Database
```

Xóa `product:P42` trên Redis **không tự xóa** entry Caffeine đang nằm trong heap của bốn JVM. Một instance tiếp tục hit L1 với giá cũ mà không hề tra Redis. Các lựa chọn:

| Cách đồng bộ | Đặc tính | Rủi ro cần xét |
| --- | --- | --- |
| Broadcast invalidation đến từng instance | Giảm cửa sổ stale nếu subscriber hoạt động | Instance offline, mất message, thứ tự event |
| Redis Pub/Sub để phát tín hiệu | Độ trễ phân phối thấp | Pub/Sub không lưu lịch sử để instance kết nối lại nhận bù |
| Stream/message broker có cơ chế replay | Có thể tiêu thụ lại sau gián đoạn | Duplicate, lag, ordering, retention và consumer offset |
| TTL ngắn ở L1 | Đơn giản, giới hạn tuổi entry theo cấu hình | Có thể stale trong TTL; tăng L2 load |
| Đọc/so sánh version trước hành động quan trọng | Bảo vệ các quyết định nhạy cảm | Thêm round trip và phụ thuộc nguồn version tin cậy |

Với Pub/Sub thuần, một lần publish thành công **không bảo đảm mọi instance đã nhận và áp dụng** thông điệp. Nếu cần chắc chắn qua thời gian ngừng hoạt động, phải có durable event, replay hoặc đối chiếu version/TTL phù hợp. Trong kiến trúc L1+L2, outbox có thể phát event cho hệ thống phân phối; cần xác định rõ **đã xóa L2** và **đã invalidation tất cả L1** được kiểm chứng như thế nào.

**Chi phí hiệu năng:** invalidation nhiều key hoặc invalidation dồn đợt có thể làm hit ratio giảm mạnh, tạo stampede. Giới hạn concurrency nạp lại, dùng jitter/prewarm hợp lý, đo origin QPS sau phục hồi để tránh khắc phục stale bằng cách làm database quá tải.

## 8. Minh họa với Spring Boot, Caffeine và Redis

### 8.1. Mô hình ngắn gọn cho đường đọc

Trong Spring Cache, `@Cacheable` thường kiểm tra cache trước khi thực thi phương thức và cache kết quả khi miss:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#productId")
    public ProductView read(String productId) {
        return repository.loadView(productId);
    }
}
```

`ProductRepository` và `ProductView` là các kiểu của ứng dụng. CacheManager có thể dùng Caffeine hoặc Redis; các đặc tính TTL, kích thước và lỗi phụ thuộc provider. Bản thân `@Cacheable` không biết lúc nào DB được thay đổi nếu không có cơ chế invalidation phù hợp.

### 8.2. Mô hình ghi với outbox, không dual-write tùy cơ hội

Mã dưới đây là **pseudo-code theo phong cách Spring** để diễn đạt ranh giới transaction; repository và outbox phải dùng **cùng một database transaction**:

```java
@Service
public class ProductWriteService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriteService(ProductRepository products, OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public long changePrice(String productId, long newPrice) {
        // Lấy và khóa bản ghi theo quy tắc concurrency của ứng dụng.
        Product product = products.lockById(productId);
        product.setPrice(newPrice);
        product.setVersion(product.getVersion() + 1);
        products.save(product);

        outbox.insert(OutboxEvent.invalidateProduct(
            UUID.randomUUID(), productId, product.getVersion()
        ));
        return product.getVersion();
    }
}
```

Ở ví dụ, `lockById` và cách tăng version là các hợp đồng **tự xây dựng của repository**; nếu dùng JPA `@Version`, không tự ý tăng cùng field `@Version` như đoạn minh họa mà phải để cơ chế versioning của JPA quản lý và lấy version mới đúng thời điểm flush. Phải bảo đảm outbox ghi version đã commit thực tế; dùng `UPDATE ... RETURNING` như ví dụ SQL ở phần trước là một lựa chọn. Đoạn mã không phải ứng dụng hoàn chỉnh để copy chạy ngay.

Một worker khác đọc outbox và xóa Redis/Caffeine theo hệ thống phát thông điệp đã chọn. Nếu chỉ có **một CacheManager trên một JVM**, `@CacheEvict` có thể hữu ích để xóa key sau ghi; với nhiều JVM và yêu cầu phục hồi bền vững, annotation đó đơn lẻ không thay thế outbox + phân phối invalidation.

### 8.3. Tách hai kết quả để tránh hiểu nhầm

Trong observability, nên phân biệt:

```text
business_write_commit = SUCCESS
cache_invalidation  = PENDING | SUCCESS | RETRYING | NEEDS_ATTENTION
```

Các trạng thái invalidation thường là trạng thái nội bộ, không nhất thiết trả cho client trong mọi response. Nếu API có hợp đồng đọc tức thời, phải thiết kế thêm cách bảo vệ ngay tại read path, vì trạng thái `PENDING` có thể tồn tại sau phản hồi ghi thành công.

## 9. Kiểm soát độ cũ và tải nguồn trong lúc lỗi kéo dài

### 9.1. Đặt ngân sách độ mới có thể đo

Ví dụ: “99,9% bản ghi cập nhật hiển thị bản mới qua API đọc thông thường trong **30 giây** kể từ thời điểm DB commit; không trả phiên bản cũ trong API xác nhận thanh toán”. Đây là **SLO minh họa**, không phải cam kết sẵn có của Redis/Caffeine.

Để kiểm chứng, mỗi bản ghi có `version` hoặc thời điểm cập nhật nguồn. Đo:

- `committedVersion` của cập nhật DB.
- `servedVersion` của phản hồi đọc.
- Thời gian từ DB commit đến khi các client/instance nhìn thấy version đạt yêu cầu.
- Outbox event lag, tuổi event chưa xử lý, số lần retry và cache eviction/expiration.

TTL 60 giây có thể giúp phần lớn entry bị thay thế sau thời gian ngắn, nhưng không đủ để tự khẳng định SLO 30 giây; tải lại từ replica cũ hoặc race vẫn có thể kéo dài sự sai lệch.

### 9.2. Tránh phục hồi bằng cách làm quá tải database

Nếu Redis lỗi 2 phút, tất cả request có thể chuyển sang nguồn. Giả sử endpoint nhận **2.000 request/giây** với cache hit 95%, mỗi miss gọi DB một lần:

```text
Khi cache bình thường:
Origin QPS ≈ 2.000 × (1 − 0,95) = 100

Khi mọi request fallback trực tiếp DB:
Origin QPS ≈ 2.000
```

Tải ước tính tăng **20 lần**, chưa tính retry và refresh. Do đó fallback cần **rate limit, bulkhead, timeout và circuit breaker**; endpoint nhạy cảm có thể phải từ chối tạm thời thay vì gây domino failure. Với API cho phép stale, chỉ trả bản cũ trong **hard TTL** và chính sách đã định, không trả stale vô thời hạn để che giấu lỗi.

### 9.3. Cảnh báo và runbook khôi phục

| Tín hiệu | Điều có thể xảy ra | Hành động ưu tiên |
| --- | --- | --- |
| Outbox pending age tăng | Worker chết, lỗi Redis hoặc queue tắc | Kiểm tra worker, Redis, retry/DLQ, khôi phục tiêu thụ event |
| Cache invalidation timeout tăng | Redis/network/client quá tải | Kiểm tra latency/connection pool và timeout; không retry đồng loạt |
| `servedVersion < committedVersion` kéo dài | Stale vượt ngân sách | Xác định key/instance; replay invalidation hoặc bypass cache theo hợp đồng |
| Cache hit rate tụt, origin QPS tăng | Flush diện rộng, eviction hoặc retry invalidation nhiều | Hạn chế load đồng thời, kiểm tra hot keys và prewarm có chọn lọc |
| Event lỗi không retry được | Key mapping sai, dữ liệu event không hợp lệ | Sửa mapping; replay có idempotency và quan sát |
| L1 vẫn cũ sau L2 invalidation | Instance mất event hoặc TTL L1 quá dài | Kiểm tra subscriber, replay và đối chiếu version |

Không sử dụng `FLUSHALL` hoặc xóa toàn bộ cache như phản ứng mặc định đối với một key không nhất quán. Việc xóa diện rộng có thể làm database quá tải và tăng thời gian phục hồi. Nếu cần xóa phạm vi lớn, hãy tính trước lượng miss, khả năng nguồn và kế hoạch làm ấm có giới hạn.

## 10. Kiểm thử bằng fault injection

Có thể triển khai bài thực hành trong môi trường thử nghiệm với một dịch vụ Spring Boot, DB giả lập/PostgreSQL và Redis hoặc cache giả lập.

### 10.1. Kiểm thử cơ bản

1. Ghi v1 vào DB và làm đầy cache bằng v1.
2. Thực hiện thay đổi thành v2, bảo đảm DB commit.
3. Ngay sau commit, mô phỏng Redis timeout hoặc mất kết nối khi invalidation.
4. Kiểm tra DB đã là v2 và cache có thể còn v1 hoặc trạng thái không rõ.
5. Xác nhận API ghi trả kết quả **phù hợp hợp đồng**, không khiến client lặp thao tác nghiệp vụ sai.
6. Khôi phục kết nối và chạy retry/outbox worker.
7. Kiểm tra cache key được xóa/cập nhật và các lần đọc đủ điều kiện nhận v2.
8. Đo thời gian hội tụ từ commit v2 đến khi phản hồi đọc thấy v2.

### 10.2. Các trường hợp bắt buộc mở rộng

| Test | Mô phỏng | Điều cần chứng minh |
| --- | --- | --- |
| Process chết sau DB commit | Kill service trước lúc gọi Redis | Event outbox đã bền vững và worker vẫn xử lý được |
| Redis thực thi DEL nhưng mất response | Timeout sau khi Redis nhận lệnh | Retry invalidation không tạo side effect nghiệp vụ |
| Worker chết sau DEL, trước mark delivered | Thử xử lý event lặp | At-least-once/idempotency và trạng thái event tiến triển |
| Hai cập nhật v8 rồi v9 | Đảo thứ tự event, retry v8 đến muộn | Không update cache bằng v8 sau khi đã thấy v9 |
| Loader đọc v7 chậm | Commit v8, xóa cache khi loader còn chạy | Không cho đọc sai vượt hợp đồng; có fencing/version hoặc bypass |
| Redis L2 xóa, Caffeine L1 không nhận event | Ngắt subscriber một JVM | Có replay/TTL/version guard để L1 cuối cùng hội tụ |
| Cache mất kết nối dài | Chặn mạng Redis tại peak load | DB QPS, concurrency và p99 không vượt ngân sách vận hành |
| Nguồn đọc từ replica lag | Del xong nhưng load v7 | Cơ chế đọc đúng version hoặc SLO độ mới phát hiện vi phạm |
| Outbox event có mapping key sai | Invalidation không trúng key thực tế | Cảnh báo/dedupe/truy vết và kế hoạch sửa lỗi |

### 10.3. Các chỉ số tối thiểu nên có trên dashboard

| Nhóm | Chỉ số |
| --- | --- |
| Ghi nghiệp vụ | DB commit success/failure, write latency, idempotency duplicate rate |
| Đồng bộ cache | Invalidation success/error/unknown, retry count, outbox pending age, DLQ count |
| Đọc | Hit/miss ratio, p95/p99, stale response rate, sourceVersion vs servedVersion |
| Nguồn | DB QPS, connection pool, query latency, CPU, timeout |
| Cache | Redis command latency, eviction, memory, network; Caffeine estimated size, GC |
| Nhiều instance | Invalidation lag theo instance, subscriber liveness, event replay |

**Success metric quan trọng nhất:** phiên bản được đọc phù hợp với cam kết nghiệp vụ và thời gian hội tụ nằm trong SLO, ngay cả khi Redis/worker bị gián đoạn. Số lượng log “invalidate success” chỉ là tín hiệu trung gian.

## 11. Bảng chọn phương án theo mức độ yêu cầu

| Yêu cầu | Phương án khởi đầu | Phần phải bổ sung |
| --- | --- | --- |
| Dữ liệu hiển thị, chịu stale ngắn, nhỏ về quy mô | Commit DB → best-effort DEL sau commit → TTL | Log/metric, timeout, retry có giới hạn |
| Không được mất ý định invalidation sau crash | **Transactional outbox** cùng DB transaction | Worker, retry bền vững, monitoring, replay |
| Nhiều JVM với Caffeine L1 và Redis L2 | Outbox → durable event → invalidation L2 và L1 | Subscriber/replay, TTL, đối chiếu version |
| Event có thể đến trễ/sai thứ tự và cập nhật giá trị cache | Payload có version; conditional atomic write | Dedupe/fencing và test concurrency |
| API phải đọc bản mới ngay sau ghi | Read-your-writes bằng min-version hoặc nguồn có thẩm quyền | Kiểm tra version ở read path, thiết kế consistency rõ |
| Nguồn/cache đang lỗi nhưng API cho phép degraded | Stale có hard limit, fallback có kiểm soát | Age/version, dấu hiệu stale, rate limit và cảnh báo |

Độ phức tạp nên tăng theo **mức độ nghiêm ngặt của hợp đồng**, không theo việc hệ thống đã có sẵn broker hay muốn dùng càng nhiều kỹ thuật càng tốt.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** DB đã commit v2, lệnh `DEL` Redis trả timeout. Có thể kết luận Redis vẫn đang giữ v1 không?

*Gợi ý:* Không. Timeout có thể xảy ra sau khi Redis đã xử lý DEL; trạng thái của cache là không xác định.

**Câu 2.** Tại sao gọi `@CacheEvict` trong một phương thức `@Transactional` không tự làm DB và Redis cùng commit?

*Gợi ý:* Chúng thuộc hai hệ thống với cơ chế transaction khác nhau; thứ tự aspect và thời điểm commit cần được xác định rõ.

**Câu 3.** Tại sao chỉ dùng `try/catch` retry ngay sau commit chưa đủ trong trường hợp tiến trình bị kill?

*Gợi ý:* Tiến trình chết không thể chạy khối catch. Cần một bản ghi ý định bền vững, chẳng hạn outbox cùng transaction DB.

**Câu 4.** Event cập nhật cache v9 đến trước v8. Nếu áp dụng theo thứ tự nhận, lỗi gì xảy ra?

*Gợi ý:* Event v8 muộn có thể ghi đè v9. Dùng version và conditional atomic update, hoặc invalidation thay vì update nếu phù hợp.

**Câu 5.** Vì sao xóa Redis không tự khắc phục stale trên tất cả instance Caffeine?

*Gợi ý:* Mỗi JVM có bản L1 riêng. Cần invalidation liên instance, TTL, event replay hoặc kiểm tra version.

**Câu 6.** Dịch vụ đang nhận 2.000 RPS, hit rate 95%, một miss đọc DB một lần. Nếu cache mất hoàn toàn và mọi request trực tiếp đọc DB, QPS nguồn từ luồng này thay đổi thế nào?

*Gợi ý:* Từ khoảng 100 QPS lên khoảng 2.000 QPS, tức tăng khoảng 20 lần, trước khi tính retry và các consumer khác.

## Ghi nhớ

**DB commit thành công nhưng cache thất bại là một lỗi nhất quán giữa hai hệ thống độc lập.** Hãy xác định nguồn có thẩm quyền và hợp đồng độ mới; thực hiện invalidation sau commit, xử lý Redis timeout như kết quả có thể không xác định và không báo nhầm rằng nghiệp vụ chưa ghi. Với yêu cầu phục hồi bền vững, ghi **transactional outbox** trong cùng transaction DB, dùng worker retry idempotent, theo dõi backlog và độ trễ hội tụ. Để giữ tính đúng đắn khi có concurrency, chú ý loader ghi muộn, event đến sai thứ tự, các lớp Caffeine/Redis và version của dữ liệu. Một giải pháp chỉ đạt mục tiêu **DATA_CACHING** khi độ trễ, tải nguồn, độ mới, tính đúng đắn và dung lượng cùng nằm trong giới hạn vận hành đã đặt.
