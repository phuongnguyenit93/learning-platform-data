# Xử lý sự kiện trễ, mất sự kiện và sai thứ tự

## 1. Vì sao sự kiện invalidation không phải lúc nào cũng đến đúng lúc?

Trong chương **Vô hiệu hóa** của module **DATA_CACHING**, ứng dụng không chỉ cần xóa cache khi dữ liệu nguồn thay đổi mà còn phải bảo đảm việc xóa đó vẫn đáng tin cậy khi hệ thống thực tế gặp lỗi mạng, quá tải, restart hoặc xử lý song song.

Giả sử hệ thống quản lý sản phẩm có các thành phần:

- **Database** giữ dữ liệu nguồn, bao gồm tên, danh mục và `revision` của sản phẩm.
- **Application A/B/C** phục vụ API; mỗi instance có thể dùng **Caffeine L1**.
- **Redis L2** lưu cache dùng chung giữa các instance.
- **Event broker / consumer** thông báo việc cập nhật để xóa cache liên quan.

Một request đọc `GET /products/42` có thể lấy từ Caffeine, Redis hoặc DB. Khi nhân viên sửa tên sản phẩm từ “Bàn phím A” thành “Bàn phím B”, DB commit thành công nhưng sự kiện `ProductChanged` có thể:

1. **Đến trễ:** được nhận sau vài giây hoặc vài phút, trong lúc cache tiếp tục trả tên A.
2. **Bị mất:** không tới consumer, hoặc tới rồi nhưng xử lý lỗi và vẫn bị đánh dấu hoàn tất.
3. **Đến sai thứ tự:** cập nhật phiên bản 12 được xử lý trước phiên bản 11; một handler không cẩn thận có thể ghi lại dữ liệu cũ.

Cả ba tình huống trực tiếp ảnh hưởng đến mục tiêu **giảm độ trễ, giảm tải nguồn dữ liệu nhưng giữ đúng đắn, độ mới và dung lượng cache**. Chỉ thêm TTL hoặc gọi `@CacheEvict` trong happy path chưa đủ.

Sau bài học, người học cần nhận diện cơ chế lỗi, thiết kế thông điệp đủ thông tin, dùng **transactional outbox**, **retry và idempotency**, xử lý thứ tự bằng **revision**, phối hợp invalidation nhiều tầng và kiểm chứng hành vi dưới tải với **Spring Cache, Caffeine, Redis**.

## 2. Xác định cam kết độ mới trước khi chọn giải pháp

Một hệ thống phải nói rõ người dùng được phép thấy dữ liệu cũ trong điều kiện nào.

| Ví dụ dữ liệu | Cam kết minh họa | Hệ quả thiết kế |
| --- | --- | --- |
| Mô tả sản phẩm công khai | Chấp nhận stale tối đa 60 giây trong điều kiện vận hành đã nêu | Có thể dùng cache-aside, event invalidation và TTL dự phòng |
| Số liệu dashboard tham khảo | Chấp nhận trễ vài phút | Có thể refresh theo chu kỳ và đối soát |
| Giá chốt thanh toán/tồn kho khi đặt hàng | Phải kiểm tra theo quy tắc nhất quán của giao dịch | Không dùng dữ liệu cache cũ làm nguồn quyết định cuối cùng |
| Quyền truy cập đã bị thu hồi | Không cho phép truy cập trái phép | Xác thực và phân quyền từ nguồn đáng tin cậy; cache không thay thế kiểm tra quyền |

**60 giây trong bảng là ví dụ giả định**, không phải giá trị mặc định của module. Nếu event có thể thất lạc và TTL là 5 phút, không thể cam kết stale tối đa 60 giây chỉ bằng lời hứa “event thường đến nhanh”.

Để phân tích chính xác, cần phân biệt ít nhất bốn thời điểm:

~~~text
t0: transaction DB commit phiên bản mới
t1: sự kiện được lưu bền vững / sẵn sàng phát
t2: consumer nhận sự kiện
t3: mọi tầng cache cần thiết đã ngừng phục vụ phiên bản cũ
~~~

Các độ trễ đáng quan tâm:

~~~text
delivery_lag    = t2 - t0
apply_lag       = t3 - t2
invalidation_lag = t3 - t0
~~~

Nếu `t3` chưa đạt do một instance không nhận được invalidation, chỉ đo độ trễ tới Redis sẽ **đánh giá thiếu** thời gian stale mà người dùng thực sự có thể thấy.

**TTL** thường giới hạn tuổi entry tính từ khi ghi, không trực tiếp giới hạn thời gian kể từ lần DB cập nhật. Một reader có thể nạp phiên bản cũ từ replica trễ sau lúc writer commit và làm mới TTL cho giá trị đó. Vì vậy, yêu cầu độ mới nghiêm ngặt còn cần kiểm soát phiên bản, nguồn đọc và luồng cập nhật.

## 3. Định nghĩa rõ ba loại lỗi của kênh sự kiện

### 3.1. Sự kiện đến trễ

Event trễ khi khoảng cách giữa `committedAt` và thời điểm áp dụng invalidation vượt kỳ vọng. Nguyên nhân có thể là hàng đợi quá tải, consumer bị pause, retry/backoff, network partition hoặc một consumer bị mắc ở sự kiện lỗi.

Ví dụ:

~~~text
10:00:00 DB commit Product 42, revision=11, name="B"
10:00:01 Client đọc Caffeine L1 còn name="A"
10:00:10 Redis vẫn giữ bản cũ
10:00:25 Consumer mới nhận ProductChanged(revision=11)
10:00:26 L2 bị invalidated; L1 một instance còn giữ A
~~~

Sự kiện đã được nhận **không có nghĩa** tất cả tầng cache đã được làm mới. Cần có đường truyền đến từng JVM, TTL L1 dự phòng hoặc một cơ chế kiểm tra revision để tránh phục vụ dữ liệu cũ lâu hơn hợp đồng.

### 3.2. Sự kiện bị mất

Event có thể thất lạc tại các điểm khác nhau:

- DB đã commit nhưng process chết trước khi phát event.
- Broker gửi không thành công mà ứng dụng không retry.
- Consumer nhận message, xóa Redis thất bại nhưng vẫn ACK/commit offset.
- Subscriber Redis Pub/Sub tạm offline và **bỏ lỡ** thông báo.
- Sự kiện bị chuyển sang dead-letter queue (DLQ) nhưng không ai xử lý lại.
- TTL lưu message/retention hết trước khi consumer kịp nhận.

“Có broker” không mặc nhiên nghĩa là không mất event từ **DB đến broker**, và “đã consume” không mặc nhiên nghĩa là **đã hoàn tất mọi thao tác invalidation**.

### 3.3. Sự kiện đến sai thứ tự

Hai lần cập nhật liên tiếp của sản phẩm 42:

~~~text
E11: revision=11, name="B"
E12: revision=12, name="C"
~~~

Event có thể được delivery theo `E12 → E11` khi có nhiều producer, consumer song song, retry hoặc các partition khác nhau. Nếu handler của E11 **refresh cache bằng payload cũ**, nó có thể ghi B đè lên C. Nếu handler chỉ **evict**, nhận E11 sau E12 có thể gây thêm một cache miss nhưng thường không trực tiếp ghi value cũ; tuy nhiên vẫn cần xét các nhóm phụ thuộc và các reader nạp chậm.

Một số broker bảo đảm thứ tự **trong cùng partition/stream theo điều kiện nhất định**. Bảo đảm này không tự mở rộng sang mọi partition, consumer, DB transaction hoặc side effect nhiều tầng. Thiết kế consumer phải xử lý được event trùng và sai thứ tự khi hệ thống có retry.

## 4. Thiết kế event có đủ dữ liệu để xử lý lại

Một thông điệp invalidation nên có định danh ổn định và thông tin cho phép xử lý độc lập. Ví dụ minh họa:

~~~json
{
  "eventId": "e4f6d40f-71d2-4a61-9b18-dacfa85df94b",
  "eventType": "ProductChanged",
  "schemaVersion": 1,
  "tenantId": "t17",
  "productId": 42,
  "productRevision": 12,
  "oldCategoryId": 7,
  "newCategoryId": 9,
  "changedFields": ["name", "category"],
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `eventId` | Dùng nhận diện một lần thay đổi, chống xử lý trùng khi retry/replay | Cố định khi phát lại; không tạo UUID mới cho cùng event |
| `eventType`, `schemaVersion` | Consumer hiểu hành vi và định dạng | Không nhầm version schema với revision dữ liệu |
| `tenantId`, `productId` | Xác định phạm vi tài nguyên | Tenant lấy từ ngữ cảnh nguồn tin cậy |
| `productRevision` | Cho biết thứ tự phiên bản **của sản phẩm này** | Monotonic theo cùng aggregate; không phải đồng hồ toàn hệ thống |
| `oldCategoryId`, `newCategoryId` | Xóa cả nhóm cũ và mới sau khi di chuyển | Không đủ nếu payload đã bỏ mất quan hệ cũ |
| `changedFields` | Chọn các projection/search/list phụ thuộc cần làm mới | Phải có bản đồ phụ thuộc đáng tin cậy |
| `committedAt` | Đo độ trễ end-to-end, phân tích vận hành | Timestamp không thay thế revision để giải quyết xung đột |

**Không dùng timestamp làm thứ tự cập nhật duy nhất**: đồng hồ các máy có thể lệch, độ chính xác khác nhau và nhiều cập nhật có thể gần nhau. Tốt hơn là DB quản lý `revision` tăng đơn điệu **trong cùng một aggregate**, ví dụ cập nhật với optimistic locking (`WHERE revision = expectedRevision`) hoặc cập nhật có khóa phù hợp.

Điểm quan trọng: **revision sản phẩm không đồng nghĩa revision của nhóm danh mục**. Nếu nhiều sản phẩm cùng thay đổi trong category 7, revision của sản phẩm A và B không có quan hệ thứ tự toàn cục. Không thể lấy `max(productRevision)` làm generation của cache toàn category.

Tránh đưa thông tin nhạy cảm, token hoặc payload PII không cần thiết vào event. Event đã lưu bền vững thường được nhiều hệ thống quan sát, vì vậy chỉ gửi trường đủ để invalidation và kiểm soát truy cập với broker.

## 5. Chặn mất event ở khoảng hở giữa DB commit và publish

### 5.1. Vì sao “ghi DB rồi publish” không đáng tin tuyệt đối?

Một mã giả ngắn:

~~~text
DB.updateProduct(42, "B")   // commit thành công
broker.publish(ProductChanged(...))
~~~

Nếu process chết **sau commit nhưng trước publish**, dữ liệu nguồn đã đổi mà không có thông điệp invalidation. Đảo thứ tự publish trước commit cũng không giải quyết: consumer có thể xóa cache hoặc tải dữ liệu cũ khi transaction chưa commit, rồi writer rollback.

### 5.2. Transactional outbox

Cách phổ biến là ghi **sự kiện vào bảng outbox cùng transaction DB** với cập nhật nghiệp vụ:

~~~mermaid
flowchart LR
    W[Product writer] --> TX[DB transaction]
    TX --> P[Update product và revision]
    TX --> O[Insert outbox event]
    O --> C[Commit cùng transaction]
    C --> R[Outbox relay / CDC]
    R --> B[Durable broker]
    B --> H[Invalidation consumer]
    H --> CACHE[Caffeine / Redis]
~~~

Nếu transaction rollback, cả bản ghi sản phẩm và outbox event đều không được commit. Nếu process ứng dụng chết sau commit, outbox row vẫn còn để relay phát lại khi hệ thống hoạt động trở lại.

Ví dụ phác thảo Spring; các import, repository và entity được lược bỏ:

~~~java
@Service
public class ProductWriteService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriteService(ProductRepository products,
                               OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void rename(String tenantId, long productId, String newName) {
        Product product =
            products.loadForUpdate(tenantId, productId);
        product.rename(newName);                  // cập nhật nội dung
        product.incrementRevision();             // tăng revision trong DB
        products.save(product);

        outbox.save(OutboxEvent.productChanged(
            UUID.randomUUID(), tenantId,
            productId, product.revision(),
            product.categoryId(), product.categoryId()));
    }
}
~~~

**Giả định:** `loadForUpdate` bảo vệ thứ tự cập nhật cùng một sản phẩm bằng khóa hoặc optimistic concurrency phù hợp; DB transaction bao gồm cả `products.save` và `outbox.save`. Ví dụ chưa phải một dự án Java hoàn chỉnh; `OutboxEvent.productChanged` là factory tự định nghĩa.

Outbox relay có thể dùng polling hoặc change data capture (CDC). Relay phát message tới broker **và chỉ đánh dấu/ghi checkpoint xử lý outbox khi broker đã xác nhận**. Dù vậy, quá trình có thể publish thành công rồi crash trước khi ghi checkpoint, khiến event được publish lại. Vì thế thiết kế thực tế thường nhắm tới **at-least-once delivery với consumer idempotent**, thay vì giả định mỗi event chỉ đến một lần.

Các điều kiện cần kiểm tra:

1. Outbox và bản ghi nghiệp vụ dùng **cùng database transaction**.
2. Relay có retry/backoff, theo dõi age của bản ghi chưa phát, và chiến lược không làm mất message khi restart.
3. Broker có độ bền/retention/ACK thích hợp với hợp đồng vận hành.
4. Consumer **chỉ ACK sau khi side effect đã đạt tiêu chí hoàn tất** hoặc message đã được chuyển sang cơ chế xử lý lỗi có giám sát.
5. Quy trình replay/khắc phục DLQ được kiểm tra định kỳ.

### 5.3. Vì sao `@TransactionalEventListener(AFTER_COMMIT)` chưa đủ?

Spring có thể chạy callback **sau commit** để tránh xóa cache trước khi transaction thành công:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void invalidate(ProductChanged event) {
    // Evict cache sau commit.
}
~~~

Cách này hữu ích cho yêu cầu đơn giản trong **một process**, nhưng event nằm trong bộ nhớ có thể mất nếu process chết đúng lúc; callback lỗi không làm DB commit biến mất. Khi yêu cầu không bỏ sót invalidation qua crash, cần outbox hoặc cơ chế bền vững tương đương. Có thể kết hợp listener để tối ưu độ trễ, nhưng đường bền vững vẫn cần đảm bảo replay và xử lý trùng.

## 6. Sự kiện đến trễ: đánh giá độ mới theo tuổi phiên bản

### 6.1. Đo độ trễ thật thay vì chỉ đo độ trễ broker

Đo tối thiểu:

~~~text
outbox_age                 = now - committedAt của event chưa publish
event_delivery_lag         = receivedAt - committedAt
cache_invalidation_lag     = appliedAt - committedAt
oldest_unprocessed_age     = now - committedAt của event đang chờ lâu nhất
~~~

Dùng mốc thời gian đã được đồng bộ tương đối tốt giữa các hệ thống và chấp nhận sai lệch clock khi diễn giải. Nếu có nhiều instance Caffeine, `appliedAt` của một consumer Redis chỉ đại diện cho L2; để tuyên bố L1 đã đồng bộ cần quan sát ACK từng instance hoặc xác nhận bằng version/TTL theo hợp đồng.

Những chỉ số này nên có percentiles, ví dụ p50/p95/p99 của lag, và **độ tuổi event chưa xử lý**. Một hệ thống xử lý 99% event rất nhanh vẫn có thể để lại 1% event kẹt hàng giờ.

### 6.2. Khi event đã quá hạn

Giả sử metadata sản phẩm chỉ cho phép stale 30 giây nhưng hàng đợi đã chậm 90 giây. Không nên tiếp tục tuyên bố cache “đáp ứng SLA” chỉ vì event cuối cùng vẫn được xử lý. Hành vi phụ thuộc mức độ quan trọng:

- Cảnh báo vận hành và ưu tiên khôi phục consumer.
- Tạm bypass cache hoặc đọc lại phiên bản từ nguồn đáng tin cậy cho dữ liệu nhạy với độ mới.
- Dùng **version/generation** để ngăn các entry cũ được phục vụ sau khi hệ thống đã biết revision mới.
- Giới hạn fallback xuống DB (rate limit, bulkhead); nếu mọi request cùng bypass cache khi Redis/broker lỗi, DB có thể bị dồn tải.
- Với dữ liệu dễ chấp nhận cũ hơn, trả stale trong giới hạn đã **công bố rõ** và đối soát khi hệ thống phục hồi.

### 6.3. TTL dự phòng có tác dụng tới đâu?

TTL 120 giây có thể giúp một cache entry cũ tự hết hạn khi event đến trễ hoặc mất, **trong điều kiện entry đã được ghi từ trước**. Nhưng một loader đang chạy có thể ghi bản cũ vào cache sau khi DB đã commit; TTL lại bắt đầu từ thời điểm put mới. Cache nhiều tầng cũng có thể cấp TTL L1 mới khi đọc từ L2.

Do đó, để có giới hạn stale đủ chặt, cần phối hợp TTL với:

- Đọc DB chính hoặc nguồn có cơ chế đọc đủ mới khi miss.
- So sánh version/revision trong đường nạp.
- Không cho phép put bản cũ sau khi hệ thống đã biết revision mới.
- Phối hợp TTL giữa L1 và L2; không mặc nhiên đặt TTL L1 dài hơn thời gian hiệu lực còn lại của giá trị L2.

## 7. Mất sự kiện: retry, replay và đối soát

### 7.1. Hình dung cơ chế ACK đúng

Một consumer invalidation có thể xử lý như sau:

~~~text
onMessage(event):
    validate(event)                 # schema, tenant, định danh
    invalidateRelevantCache(event)  # xóa tất cả key/nhóm cần thiết
    acknowledge(event)             # chỉ ACK khi hoàn tất hợp lệ
~~~

Nếu `invalidateRelevantCache` thất bại, **không ACK như thành công**. Để message được redeliver, cần cấu hình consumer/broker theo mô hình retry phù hợp. Retry nên có backoff và jitter, tránh gây quá tải Redis. Khi retry quá nhiều, chuyển DLQ theo chính sách, nhưng **DLQ là hàng chờ xử lý lỗi, không phải bằng chứng dữ liệu đã được sửa**.

Bảng xử lý lỗi:

| Nơi phát sinh | Biện pháp thường dùng | Điều cần giám sát |
| --- | --- | --- |
| DB commit thành công, process chết trước publish | Transactional outbox | Outbox backlog/age |
| Publish thành công, relay chưa ghi checkpoint | Cho phép duplicate, dùng event ID | Tỉ lệ publish/replay trùng |
| Consumer xóa cache thất bại | Không ACK, retry; cảnh báo | Retry count, invalidation error |
| Consumer nhận message lỗi định dạng | DLQ và phân loại phiên bản event | DLQ age, số message chưa xử lý |
| Redis Pub/Sub subscriber mất kết nối | Kênh bền vững hoặc TTL/revision đối soát | Trạng thái subscriber, lost notifications |
| Consumer bị offline quá retention | Đối soát/rebuild, khôi phục từ nguồn bền vững | Event gap, độ dài khoảng không được xử lý |

Redis Pub/Sub có đặc điểm phát thông điệp tới subscriber đang kết nối mà **không lưu để phát lại** khi họ offline. Với yêu cầu đảm bảo delivery, cân nhắc Redis Streams, Kafka hoặc một broker bền vững với cấu hình retention/ack/replay thích hợp. Dù chọn broker nào, **khoảng hở commit DB → publish** vẫn cần được giải quyết.

### 7.2. Đối soát (reconciliation) khi không thể tin rằng mọi event đã tới

Đối soát kiểm tra trạng thái cache so với nguồn tin cậy hoặc version/generation đã được công bố. Ví dụ:

- Lấy mẫu những key quan trọng, so sánh `cachedRevision` với `dbRevision`.
- Kiểm tra các event outbox đã commit nhưng không có dấu hiệu xử lý sau thời gian giới hạn.
- Theo dõi khoảng thiếu của sequence nếu producer cam kết tạo sequence liên tục **theo một phạm vi cụ thể**.
- Theo định kỳ tái tạo namespace/generation cho các nhóm bị nghi ngờ sai, hoặc xóa những key có thể bị ảnh hưởng.
- Trong trường hợp phát hiện mất dữ liệu lịch sử và không thể xác định key chính xác, dùng invalidation diện rộng **có kiểm soát tải**, tránh xóa hàng loạt vào giờ cao điểm.

Không được mặc định rằng sequence `11, 13` luôn chứng minh mất event `12` nếu producer có thể bỏ qua số, filter loại event không liên quan hoặc mỗi partition đánh số độc lập. Cơ chế phát hiện gap phải dựa trên hợp đồng sequence thực.

### 7.3. Sự kiện xóa dữ liệu và tombstone

Nếu sản phẩm 42 bị xóa ở revision 13 nhưng event cũ revision 12 đến muộn, consumer tuyệt đối không được “hồi sinh” sản phẩm bằng cách refresh từ payload của event 12. Sử dụng trạng thái **tombstone** hoặc revision xóa, và chỉ chấp nhận kết quả mới hơn theo quy tắc version. Khi truy vấn DB trả “không tồn tại”, việc negative caching cũng cần TTL/invalidation và quyền truy cập thích hợp.

## 8. Sai thứ tự: biết khi nào có thể bỏ qua event cũ

### 8.1. Chỉ xóa theo key: xóa lặp thường an toàn về mặt dữ liệu

Giả sử `E12` đến trước `E11`. Handler **chỉ làm `evict(productKey)`**, không mang value từ event để ghi cache. Nhận `E11` sau đó sẽ xóa lại key và có thể gây thêm miss; nó thường không trực tiếp đưa dữ liệu version 11 vào cache. Việc đọc lại từ DB sau event vẫn phải dùng nguồn đủ mới và chống stale-fill race.

Vì thế, với invalidation thuần, ưu tiên tính **idempotent**: cùng một event được xử lý nhiều lần không làm sai trạng thái, dù có thể có chi phí tải lại. Trường hợp này cũng cần tránh cho event không cùng tenant xóa nhầm key.

### 8.2. Refresh/cache write từ event: bắt buộc kiểm tra revision

Nếu event chứa snapshot hoặc payload mới và consumer chọn **cập nhật cache** thay vì evict, phải bảo đảm bản cũ không ghi đè bản mới.

Ví dụ:

~~~text
DB: Product 42, revision=12, name="C"
Cache: Product 42, revision=12, name="C"

E11 đến muộn, payload revision=11, name="B"
=> KHÔNG ghi B lên revision 12.
~~~

Một nguyên tắc:

~~~text
applyValue(incoming):
    current = cache.get(key)

    if current is absent:
        # Không tự cho rằng incoming là mới nhất.
        # Tùy chính sách: evict / đọc nguồn đủ mới / xác minh revision.
        return

    if incoming.revision > current.revision:
        atomicCompareAndSet(key, incoming)
    else:
        ignoreOlderOrDuplicateValue()
~~~

So sánh rồi `SET` tách rời **không đủ** dưới nhiều consumer: hai handler có thể cùng đọc revision 10, sau đó handler 12 ghi trước và handler 11 ghi sau. Cần thao tác **so sánh và ghi nguyên tử** (ví dụ Lua script hoặc transaction/CAS phù hợp với Redis) và xem xét ràng buộc Redis Cluster. Một số kiến trúc chỉ **evict và tải từ DB** để tránh nhu cầu ghi value từ event.

Một biến thể mạnh hơn là giữ **watermark revision** ở vị trí đáng tin cậy. Khi nạp từ nguồn, chỉ put value nếu `loadedRevision >= requiredRevision` tại thời điểm ghi; cần thực hiện kiểm tra và put an toàn trước race. Watermark vẫn có thể cần được phục hồi sau khi cache Redis mất dữ liệu, vì thế lựa chọn nơi lưu watermark phải xét yêu cầu độ bền.

### 8.3. Nguy hiểm khi bỏ qua event cũ theo revision của một sản phẩm

Đây là lỗi tinh vi khi invalidation theo nhóm.

~~~text
Ban đầu: Product 42 thuộc Category 7

E11: Product 42 chuyển Category 7 → 9
E12: Product 42 chuyển Category 9 → 12

Consumer nhận E12 trước E11.
~~~

Nếu consumer xử lý E12, ghi `lastProcessedProductRevision=12`, rồi **bỏ toàn bộ E11** vì `11 < 12`, nhóm **Category 7** có thể chưa từng được invalidated. E12 chỉ biết `old=9, new=12`; nó không bao gồm phụ thuộc Category 7 còn lưu trong cache.

Vì vậy:

- **Cập nhật snapshot chi tiết:** có thể bỏ cập nhật value từ phiên bản cũ nếu đã có phiên bản mới hơn.
- **Invalidation tác động lên nhiều nhóm:** không mặc định bỏ sự kiện cũ chỉ bằng `productRevision`; cần xử lý các phụ thuộc cũ/mới của **mỗi lần chuyển trạng thái**, hoặc thiết kế một event tổng hợp đã bao trùm mọi nhóm có thể bị ảnh hưởng.
- **Group generation:** nếu muốn bỏ event cũ an toàn, cần có **revision riêng tăng đơn điệu cho từng group**, hoặc một cơ chế chứng minh group đó đã được làm mới ở phiên bản bao phủ event bị bỏ. Không dùng revision sản phẩm A để so thứ tự của sản phẩm B trong cùng nhóm.

Ví dụ khi event cho hai lần chuyển danh mục đến sai thứ tự, xóa danh sách cả 7, 9 và 12 theo các event tương ứng là **idempotent và đúng phạm vi phụ thuộc**, dù có thể dẫn tới một số miss thừa.

### 8.4. Cẩn thận với tăng generation không idempotent

Một chiến lược vô hiệu hóa nhóm là tăng `generation` để reader sử dụng key mới:

~~~text
category-list:t17:category=7:gen=31:page=0
~~~

Nếu consumer gọi `INCR groupGeneration` **mỗi khi nhận một event**, redelivery cùng `eventId` có thể tăng generation thêm nhiều lần, khiến miss và bộ nhớ tăng ngoài ý muốn. Cách tiếp cận phù hợp hơn khi cần tính idempotent:

1. Tăng **group revision bền vững** cùng transaction thay đổi dữ liệu nguồn; event mang revision của từng nhóm bị ảnh hưởng. Consumer chỉ nâng watermark group theo `max(current, incomingGroupRevision)` qua thao tác nguyên tử.
2. Hoặc lưu dấu xử lý `eventId` và phối hợp việc deduplicate với thao tác tăng generation đủ nguyên tử; nếu crash giữa hai bước, hệ thống vẫn phải có đường khôi phục đúng.

Không đơn giản “đánh dấu đã xử lý” trước rồi mới tăng generation: crash ở giữa sẽ làm message bị bỏ qua sau replay dù invalidation chưa thực hiện.

## 9. Race nạp chậm: event đúng thứ tự vẫn có thể trả dữ liệu cũ

Ngay cả khi consumer nhận E11 đúng giờ và gọi evict thành công:

| Thời điểm | Reader R | Writer W | Cache |
| --- | --- | --- | --- |
| t1 | Miss, bắt đầu đọc phiên bản 10 | | Trống |
| t2 | Đã đọc version 10 nhưng chưa put | Commit version 11 | Trống |
| t3 | Đang xử lý kết quả | E11 đến, evict | Trống |
| t4 | Put version 10 | | **Version 10 quay lại** |
| t5 | Request khác hit | | Trả phiên bản cũ |

Đây là **stale-fill race**. Event không mất, không trễ, không sai thứ tự mà dữ liệu cache vẫn cũ vì hoạt động **load và put không được đồng bộ** với invalidation.

Các hướng giảm rủi ro:

- **Versioned cache key:** thêm revision đã được xác minh vào key; reader khi biết revision 11 chỉ đọc `product:42:rev=11`. Kết quả loader version 10 bị ghi vào namespace cũ, không còn được reader mới sử dụng. Cần xác định cách lấy revision đủ mới.
- **So sánh revision lúc put:** từ chối put value có revision thấp hơn watermark; kiểm tra và ghi phải nguyên tử ở phạm vi cache liên quan.
- **Đọc từ nguồn nhất quán phù hợp:** tránh nạp một bản cũ từ replica đang lag sau khi đã biết revision mới.
- **Không cache dữ liệu yêu cầu read-after-write mạnh** nếu hệ thống chưa chứng minh được các điều kiện trên.

Single-flight giúp giảm số loader đồng thời khi miss; nó **không tự giải quyết stale-fill race** giữa reader và writer. TTL cũng không đảm bảo vì entry cũ có thể vừa được put lại.

## 10. Nhiều tầng cache: event phải tới đúng nơi

Với ứng dụng có **L1 Caffeine mỗi JVM, L2 Redis dùng chung, DB là nguồn**, sự kiện chỉ xóa Redis là chưa đủ nếu các instance giữ bản sao cũ trong Caffeine.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant O as Outbox/Broker
    participant R as Redis L2
    participant A as JVM A / Caffeine L1
    participant B as JVM B / Caffeine L1
    W->>DB: Commit revision 12 + outbox event
    DB-->>O: Outbox relay phát E12
    O->>R: Xóa L2 / nâng revision
    O->>A: Xóa L1 A
    Note over B: Subscriber offline, bỏ lỡ thông báo
    B->>B: Hit L1 vẫn là revision 11
~~~

**Phương án phòng thủ theo tầng:**

| Tầng | Cơ chế đề xuất | Điểm còn cần xử lý |
| --- | --- | --- |
| DB | Revision do transaction tạo, dữ liệu nguồn chính xác | Replica lag và race giữa cập nhật |
| Event transport | Outbox + durable broker + replay | At-least-once, duplicate, lag, retention |
| Redis L2 | Evict key/nhóm hoặc revision watermark có kiểm soát | Cache fill race, lỗi Redis, sai nhóm phụ thuộc |
| Caffeine L1 | Nhận invalidation, TTL ngắn hoặc kiểm tra revision | Instance offline có thể mất thông báo, stale trong L1 |
| Reader/API | Authorize, key đúng tenant và version, chính sách bypass khi cần | Không được trả dữ liệu vượt mức stale đã cam kết |

Có thể dùng **Redis Pub/Sub** để truyền thông báo nhanh cho L1, nhưng vì thông báo không được phát lại cho subscriber offline, phải kết hợp TTL dự phòng, revision check hoặc một kênh bền vững nếu yêu cầu độ mới cao.

Nếu L1 dùng TTL 15 giây, L2 TTL 120 giây, con số này chỉ là **cấu hình minh họa để thí nghiệm**. Không được suy ra hệ thống bảo đảm stale tối đa 15 giây nếu L1 có thể nạp lại bản cũ từ L2, hoặc nếu bản cũ được ghi sau một lần evict. Để có cam kết, phải kiểm tra đường dữ liệu và giới hạn độ tuổi thực.

## 11. Xử lý idempotent và ACK trong consumer

Một handler chỉ thực hiện invalidation có thể được mô tả:

~~~text
handle(event):
    validateSchema(event)
    validateTrustedScope(event.tenantId, event.productId)

    evictProductDetailVariants(event.tenantId, event.productId)
    invalidateGroupsAffectedBy(event)   # old + new + dependent views
    publishOrApplyL1Invalidation(event)

    acknowledgeOnlyAfterRequiredEffectsSucceed()
~~~

Đây là **mã giả về trách nhiệm**, không phải transaction nguyên tử giữa DB, broker, Redis và mọi JVM. Các side effect phải chịu được retry và có quy trình giám sát nếu một phần thất bại.

Ba nguyên tắc chính:

**1. Idempotent theo tác dụng.** `DEL key` lặp lại không làm dữ liệu sai. Với event xóa nhóm, dùng danh sách phụ thuộc đúng và hành vi an toàn khi cùng key đã bị xóa. Nếu dùng `INCR` hoặc refresh, cần dedup/version tương ứng.

**2. ACK sau thành công bắt buộc.** Nếu xóa L2 xong nhưng invalidation L1 chưa được lưu/phát theo cơ chế đã cam kết, chưa được coi toàn bộ hệ thống đã xử lý nếu hợp đồng yêu cầu cả hai. Có thể ACK sau khi đã **ghi bền vững một công việc phát L1** rồi để consumer riêng hoàn tất; cần mô tả rõ “xử lý xong” trong thiết kế.

**3. Đừng để dedup che side effect chưa hoàn tất.** Đánh dấu `processedEventId` trước khi evict có thể khiến retry bỏ qua một event chưa hề xóa cache. Nếu lưu dấu hoàn tất vào DB sau khi evict Redis, crash giữa hai bước có thể khiến event xử lý lại; side effect phải an toàn khi lặp. Với pipeline nhiều bước, dùng trạng thái tiến độ hoặc thiết kế mỗi bước idempotent.

**Exactly-once** do một broker quảng bá (nếu có) thường liên quan tới phạm vi giao dịch của chính broker; **không mặc nhiên đảm bảo transaction đúng một lần giữa DB, Redis và mọi JVM**. Giải quyết bài toán bằng *at-least-once delivery + thao tác idempotent + revision/đối soát* là cách tiếp cận có thể kiểm chứng được.

## 12. Quan sát và ứng phó khi sự kiện lỗi

### 12.1. Các chỉ số bắt buộc

| Chỉ số | Cách đọc | Mối nguy phát hiện |
| --- | --- | --- |
| `outbox_pending_count`, `oldest_outbox_age` | Số event chưa publish và tuổi event già nhất | DB đã đổi nhưng event chưa ra khỏi outbox |
| `consumer_lag`, `oldest_unprocessed_age` | Độ trễ và tuổi message chưa xử lý | Hàng đợi kẹt hoặc consumer dừng |
| `invalidation_duration_ms` | Từ commit tới khi tầng tương ứng đã xong | Event tới chậm hoặc áp dụng chậm |
| `invalidation_error_total`, `retry_total` | Số lỗi và retry | Redis lỗi hoặc consumer xử lý không ổn định |
| `dlq_count`, `dlq_oldest_age` | Lỗi không xử lý tự động được | “Sự kiện mất khỏi đường chính” nhưng chưa được sửa |
| `stale_read_over_slo_total` | Response stale quá giới hạn đo được | Vi phạm freshness contract |
| `cache_hit_ratio` theo L1/L2 | Tỉ lệ phục vụ từ cache | Evict quá rộng làm giảm hiệu năng |
| `db_reads_per_second`, API p95/p99 | Tải và độ trễ người dùng | Cache stampede sau invalidation hoặc khi bypass cache |
| `replayed_duplicate_total`, `old_revision_ignored_total` | Số event lặp và snapshot cũ bị từ chối | Sai thứ tự, retry và nguồn event không ổn định |

Một điểm quan trọng: không log đầy đủ token, thông tin nhạy cảm hay payload người dùng trong event hoặc cache key. Với metric, tránh label độ phân biệt quá cao như `eventId` hoặc `productId` trên mọi request. Giữ chi tiết điều tra trong log/trace có giới hạn phù hợp.

### 12.2. Quy trình khi consumer lag tăng

1. **Đo phạm vi:** loại sự kiện, tenant/nhóm bị ảnh hưởng, sự kiện già nhất, DB revision so với cached revision.
2. **Bảo vệ độ đúng:** nếu sắp vượt freshness SLO, bật đường đọc an toàn cho phạm vi dữ liệu quan trọng hoặc giảm tạm thời việc dùng cache theo chính sách.
3. **Bảo vệ nguồn:** kiểm soát tốc độ bypass và rewarm, tránh đẩy đồng thời mọi request xuống DB.
4. **Khôi phục sự kiện:** sửa lỗi consumer/broker, retry/replay outbox và DLQ theo thứ tự/phạm vi phù hợp. Kiểm tra dedup và version trước khi phát lại.
5. **Đối soát:** so sánh mẫu revision nguồn/cache, thực hiện invalidation có mục tiêu hoặc đổi generation khi không biết chắc key nào còn stale.
6. **Xác nhận phục hồi:** độ trễ event giảm, không còn stale read vượt ngưỡng, hit rate và DB QPS ổn định lại.

Không xóa toàn bộ Redis một cách tùy tiện chỉ vì thấy lag: nếu hệ thống có hàng triệu key và DB không đủ capacity để nạp lại, thao tác này có thể gây sự cố lớn hơn. Nếu buộc phải xóa rộng, dùng kế hoạch tải lại có giới hạn.

## 13. Bộ kịch bản kiểm thử có điều khiển

Các bài test đáng giá là những bài chủ động thay đổi **thời điểm và thứ tự** hoạt động, thay vì chỉ test happy path.

| Tình huống | Cách mô phỏng | Điều phải kiểm chứng |
| --- | --- | --- |
| Event trễ 30 giây | Tạm dừng consumer sau DB commit | Đo thời gian stale, báo động khi vượt SLO |
| Process chết sau commit, trước publish | Crash writer ngay sau DB transaction | Outbox còn event và relay phát lại |
| Publish thành công nhưng relay crash | Crash trước checkpoint outbox | Event có thể đến hai lần; consumer xử lý idempotent |
| Redis xóa lỗi | Tạo timeout khi evict | Không ACK như thành công; retry hoặc xử lý lỗi có theo dõi |
| Subscriber L1 offline | Ngắt instance B trong lúc E12 phát | L1 B không stale quá hợp đồng sau reconnect/TTL/revision |
| E12 tới trước E11 | Điều khiển thứ tự delivery | Không ghi snapshot rev11 đè lên rev12 |
| Chuyển category 7→9→12 | Gửi E12 trước E11 | Cả nhóm 7, 9, 12 được làm mới đúng |
| Event E12 bị phát lại 3 lần | Retry/redelivery cùng `eventId` | Không tăng generation vô ích, không trả sai dữ liệu |
| Xóa product rev13, rồi nhận rev12 | Replay event trước khi xóa | Không hồi sinh dữ liệu đã xóa |
| Loader cũ put sau evict | Chặn reader sau khi đọc DB rev10; cho writer commit rev11 | Revision/generation chặn stale-fill vượt cam kết |
| Replica DB chậm | Cố tình đọc từ replica chưa có rev mới | Không cache lại snapshot lạc hậu nếu watermark đã biết |
| Outbox/DLQ tồn lâu hơn SLO | Tạm dừng relay rồi khôi phục | Có cảnh báo, replay và đối soát dữ liệu |

Với event bền vững, nên kiểm tra cả thời điểm **trước/giữa/sau** từng side effect vì crash thường xảy ra ở các khoảng hở này. Bài test cần khẳng định **giá trị API trả về**, không chỉ rằng handler đã gọi một phương thức `evict`.

### Ví dụ timeline kiểm thử sai thứ tự

~~~text
Given:
  Product 42 revision=10, category=7
  Cache detail rev10, category 7 list đã warm

When:
  DB commit E11: category 7 -> 9
  DB commit E12: category 9 -> 12
  Consumer nhận E12 trước E11

Then:
  detail cache không phục vụ snapshot cũ sau khi biết rev12
  invalidation được áp dụng cho category 7, 9 và 12
  E11 không được dùng để ghi payload rev11 đè lên rev12
  một lần replay E11 không làm generation nhóm tăng tùy tiện
~~~

Kiểm thử nhóm này phát hiện lỗi rất hay bị bỏ qua: “bỏ event cũ theo product revision” có thể giữ lại một **danh sách phụ thuộc cũ** chưa từng bị invalidated.

## 14. Bài thực hành cuối: pipeline invalidation chịu lỗi

Xây một dịch vụ tối thiểu có `Product(id, tenantId, name, categoryId, revision)`, một cache detail và một cache danh sách theo category. Chạy **hai instance Spring Boot**, mỗi instance có **Caffeine L1**, dùng chung **Redis L2**, và một kênh sự kiện bền vững.

Các phần bàn giao:

1. **Hợp đồng độ mới.** Chọn mức stale chấp nhận được cho tên/danh mục, nêu hành vi khi sự kiện bị trễ và khi Redis/broker không sẵn sàng. Phân biệt dữ liệu công khai với quyết định nhạy cảm về giá/tồn kho/quyền truy cập.
2. **Event schema và outbox.** Gồm `eventId`, `productRevision`, tenant, product, danh mục cũ/mới và thời điểm commit; lưu outbox cùng transaction DB, relay với retry và checkpoint.
3. **Consumer idempotent.** Evict detail và hai nhóm danh mục liên quan; xử lý cùng `eventId` nhiều lần mà không làm hỏng state, chỉ ACK theo điều kiện thành công được xác định.
4. **Kiểm soát sai thứ tự.** Thử E12 trước E11 và stale-fill race; nếu dùng refresh từ event hoặc generation, dùng revision/check atomic phù hợp, không dựa vào timestamp đơn thuần.
5. **Phục hồi lỗi.** Làm consumer offline, Redis timeout và relay crash; replay sự kiện, đối soát cache với DB, theo dõi event lag và DLQ.
6. **Đo hiệu quả vận hành.** So sánh trước/sau cải tiến bằng stale reads, thời gian invalidation, p95/p99 API, tỉ lệ hit theo tầng, số truy vấn DB, số retry và memory.

### Câu hỏi tự đánh giá

- Nếu DB commit xong và ứng dụng chết trước publish, sự kiện còn ở đâu để phát lại?
- Vì sao `@TransactionalEventListener(AFTER_COMMIT)` không tự bảo đảm event bền vững?
- Khi E12 tới trước E11, khác biệt giữa **evict key** và **ghi payload event vào cache** là gì?
- Vì sao bỏ E11 theo `productRevision < 12` có thể khiến danh mục 7 vẫn stale?
- Tại sao `INCR generation` cho mỗi lần nhận event có thể gây miss không cần thiết khi replay?
- Bằng cách nào một loader đang chạy bị chặn ghi phiên bản cũ **sau** invalidation?
- Khi subscriber Caffeine L1 mất sự kiện nhưng Redis L2 đã evict, điều gì ngăn L1 phục vụ dữ liệu cũ?
- Metric nào chứng minh dữ liệu API đạt freshness SLO, thay vì chỉ chứng minh broker đã gửi message?

**Điểm cốt lõi:** đường invalidation chịu lỗi phải được thiết kế như một quy trình **có lưu vết, có thể phát lại, xử lý trùng an toàn và kiểm soát phiên bản**. Khi event trễ, mất hoặc đảo thứ tự, ứng dụng vẫn cần biết phạm vi dữ liệu bị ảnh hưởng và có cách bảo vệ mức độ mới đã cam kết. Đây là điều kiện để cache Caffeine/Redis với Spring Cache thực sự giảm tải nguồn dữ liệu mà không đánh đổi sự đúng đắn một cách không kiểm soát.
