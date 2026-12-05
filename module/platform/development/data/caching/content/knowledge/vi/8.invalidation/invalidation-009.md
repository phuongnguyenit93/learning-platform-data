# Thiết kế sự kiện vô hiệu hóa có thể xử lý lặp

## Mục tiêu học tập

Trong chương **Vô hiệu hóa** của module **DATA_CACHING**, bài học này tập trung vào một yêu cầu khó nhưng rất thực tế: **sự kiện invalidation có thể được nhận và xử lý nhiều lần mà vẫn giữ đúng trạng thái cache**. Sau bài học, bạn có thể:

- Giải thích vì sao hệ thống phân tán thường giao sự kiện theo mô hình **at-least-once**, dẫn đến giao trùng, retry và sự kiện đến sai thứ tự.
- Phân biệt **lệnh xóa key có tính idempotent** với **toàn bộ handler sự kiện có tính idempotent**, kể cả khi handler tăng generation, làm mới cache hoặc phát sự kiện tiếp.
- Thiết kế hợp đồng sự kiện với `eventId`, `aggregateId`, `sourceVersion`, phạm vi tenant/domain, thời điểm commit và thông tin xác định key bị ảnh hưởng.
- Chọn giải pháp **dedup theo eventId**, **version/fencing**, **invalidation theo generation** hoặc **tái kiểm chứng từ nguồn** để xử lý lặp và chống ghi lùi.
- Phối hợp transaction, transactional outbox, ACK, retry, DLQ và truyền invalidation tới các tầng **Caffeine, Redis, Spring Cache**.
- Thiết kế thử nghiệm và chỉ số đo tính đúng đắn, độ mới, độ trễ, tải nguồn, backlog và dung lượng của hệ thống invalidation.

## 1. Tại sao sự kiện vô hiệu hóa thường được giao lặp?

Giả sử dịch vụ `catalog` cập nhật giá sản phẩm thành công trong database, sau đó phát `ProductChanged` để các cache loại bản sao cũ. Consumer nhận sự kiện và gọi Redis `DEL`, nhưng **mất kết nối trước khi ACK** cho message broker:

```text
T1  Database commit Product v42
T2  Broker giao event e42 cho consumer A
T3  Consumer A xóa cache
T4  Consumer A mất kết nối trước ACK
T5  Broker giao lại event e42 cho consumer B
T6  Consumer B xử lý event e42 lần thứ hai
```

Nhận lặp **không nhất thiết là lỗi của broker**. Với mô hình giao ít nhất một lần (*at-least-once delivery*), broker có thể phát lại message sau timeout, crash hoặc mất ACK để tránh bỏ sót tác vụ.

Những nguồn gây lặp khác:

- Publisher gửi lại vì không nhận được xác nhận publish dù broker đã lưu message.
- Worker retry khi nhận lỗi tạm thời sau khi đã thực thi một phần công việc.
- Consumer khởi động lại và đọc lại message trong pending log/queue.
- Người vận hành replay sự kiện khi phục hồi dữ liệu hoặc dựng lại hệ thống.
- Hai cơ chế cùng phát sự kiện cho một lần thay đổi nếu thiết kế không thống nhất.

Vì vậy mục tiêu không phải “broker sẽ không bao giờ giao trùng”, mà là **nhận lặp không gây kết quả nghiệp vụ sai hoặc làm gián đoạn cache quá mức**.

### 1.1. Tính idempotent nghĩa là gì?

Một thao tác `f` có tính idempotent khi việc áp dụng lặp không thay đổi kết quả cuối so với áp dụng một lần, trong điều kiện và phạm vi đã định:

```text
f(f(state, event), event) = f(state, event)
```

Ví dụ, với một key cụ thể:

```text
DEL product:SKU-123
DEL product:SKU-123
```

Sau cả hai lần, key đều không còn tồn tại. Ở mức **trạng thái key cuối cùng**, xóa lặp là idempotent. Nhưng nếu mỗi lần xử lý còn ghi audit, gửi thông báo, đếm một lần thay đổi, làm lạnh nhiều cache hoặc **tăng generation**, các tác dụng phụ đó **có thể không idempotent**.

Cũng cần phân biệt **idempotency** với **commutativity**:

- Idempotency: cùng một event được áp dụng hai lần không gây khác biệt so với một lần.
- Commutativity: xử lý hai event theo thứ tự A rồi B cho kết quả giống B rồi A.

Một handler có thể idempotent với sự kiện trùng nhưng vẫn **sai khi sự kiện đến ngược thứ tự**. Thiết kế phải xét cả hai.

## 2. Ba rủi ro độc lập: trùng, sai thứ tự và ghi lại dữ liệu cũ

| Tình huống | Ví dụ | Hậu quả nếu xử lý thiếu |
| --- | --- | --- |
| **Duplicate** | `e42` đến hai lần | Tăng generation hai lần, làm lạnh cache/lãng phí tài nguyên |
| **Out-of-order** | `e43` đến trước `e42` | Handler cũ có thể làm mới từ payload cũ hoặc bỏ sót nhóm cần evict |
| **Stale refill race** | Request tải bản cũ và ghi cache sau khi đã evict | Bản sao cũ “hồi sinh” dù invalidation từng thành công |

Các biện pháp khác nhau phục vụ các mục tiêu khác nhau:

- **Dedup eventId:** biết “đã xử lý chính event này chưa”.
- **Source version/sequence:** biết “trạng thái của entity này có mới hơn trạng thái đã xử lý không”.
- **Generation/fencing token:** làm cho request đọc theo phiên bản điều khiển mới **không tiếp tục dùng key/cache thế hệ cũ**.
- **Nguồn có thẩm quyền + kiểm chứng:** xác nhận tình trạng hiện hành khi một quyết định cần tính đúng đắn cao.

**Không nên đánh đồng** một cơ chế với tất cả các vấn đề.

## 3. Hợp đồng sự kiện tối thiểu

Một event invalidation nên chứa đủ thông tin để consumer **xác định đúng phạm vi cần làm mất hiệu lực**, so sánh/loại bỏ event cũ theo quy tắc và xử lý lặp mà không phải đoán ý nghĩa.

Ví dụ một sự kiện thay đổi sản phẩm:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-9d87",
  "eventType": "PRODUCT_UPDATED",
  "source": "catalog",
  "tenantId": "42",
  "aggregateType": "PRODUCT",
  "aggregateId": "SKU-123",
  "sourceVersion": 42,
  "committedAt": "2026-12-05T03:15:00Z",
  "before": {
    "category": "keyboards",
    "status": "ACTIVE"
  },
  "after": {
    "category": "accessories",
    "status": "ACTIVE"
  },
  "affectedDomains": [
    "product-detail",
    "category-list",
    "product-search"
  ]
}
```

| Trường | Công dụng | Lưu ý |
| --- | --- | --- |
| `schemaVersion` | Giải mã sự kiện qua các phiên bản triển khai | Khác với phiên bản nguồn dữ liệu |
| `eventId` | Định danh **một lần thay đổi/sự kiện** để dedup | Phải ổn định khi cùng sự kiện được phát lại |
| `eventType` | Phân biệt create/update/delete/restore | Không suy tất cả sự kiện đều cần cùng một hành vi |
| `source`, `tenantId` | Xác định dịch vụ/chủ dữ liệu và phạm vi | Không để dữ liệu tenant A làm ảnh hưởng tenant B |
| `aggregateId` | Key nghiệp vụ mà event tác động | Dùng canonical ID theo hợp đồng |
| `sourceVersion` | Phiên bản đã commit của cùng aggregate | Chỉ so thứ tự nếu nguồn bảo đảm tăng đơn điệu trong phạm vi đó |
| `committedAt` | Truy vết thời điểm thay đổi nguồn | Không mặc định timestamp giữa các máy cung cấp thứ tự tuyệt đối |
| `before`, `after` | Phân loại nhóm query/list bị ảnh hưởng | Cần cả nhóm cũ và mới khi đổi category/status |
| `affectedDomains` | Định tuyến consumer, hạn chế xóa sai miền | Có thể là gợi ý, không thay thế logic phụ thuộc chính xác |

**Không bắt buộc mọi event phải mang đầy đủ dữ liệu nghiệp vụ.** Với danh sách hoặc tìm kiếm, một event chỉ chứa `entityId` có thể không đủ để xác định mọi query phụ thuộc. Nếu event chứa `before/after`, chỉ đưa các trường cần thiết, tránh phát thông tin cá nhân, bí mật hoặc dữ liệu thuộc quyền hạn khác.

### 3.1. Phiên bản phải có phạm vi so sánh rõ ràng

`sourceVersion=42` có thể chỉ là số tăng theo **SKU-123**, không phải số phiên bản toàn bộ catalog. Không so phiên bản của SKU-123 với SKU-456 để kết luận event nào mới hơn.

Nếu `sourceVersion` là UUID/ETag opaque, thường chỉ so **bằng/khác**, không dùng `>` để suy thứ tự. Timestamp `committedAt` không nên dùng thay sequence nếu clock có thể lệch hoặc độ phân giải không đủ.

Khi một event ảnh hưởng **nhiều aggregate hoặc nhiều nhóm danh sách**, cần hợp đồng thứ tự/phiên bản cho từng phụ thuộc, hoặc chọn chiến lược invalidation bảo thủ hơn. Không được tự coi phiên bản riêng một entity là phiên bản đồng bộ của toàn hệ thống.

## 4. Từ database commit đến sự kiện bền vững

### 4.1. Vì sao “commit rồi publish” có cửa sổ mất event?

Một cách viết đơn giản:

```text
BEGIN
  UPDATE product ...
COMMIT
publish(ProductChanged)
```

Nếu tiến trình chết **sau COMMIT nhưng trước publish**, database đã thay đổi mà cache không nhận sự kiện. Một lần `cache.evict(...)` trong mã sau commit cũng có cùng cửa sổ lỗi.

Ngược lại, publish **trước commit** có nguy cơ consumer invalidation quá sớm, rồi đọc lại nguồn vẫn chưa có thay đổi.

### 4.2. Transactional outbox

Khi yêu cầu độ tin cậy đủ cao, có thể ghi **dữ liệu nghiệp vụ** và **event outbox** trong **cùng transaction nguồn**:

```mermaid
flowchart TD
    A[API cập nhật sản phẩm] --> B[Transaction DB]
    B --> C[Ghi Product v42]
    C --> D[Ghi OutboxEvent e42]
    D --> E{Commit thành công?}
    E -->|Không| F[Rollback cả dữ liệu và outbox]
    E -->|Có| G[Outbox publisher gửi event]
    G --> H[Durable broker hoặc stream]
    H --> I[Invalidation consumer]
    I --> J[Đổi trạng thái cache có điều kiện]
    J --> K[ACK sau xử lý thành công]
```

Publisher có thể **gửi lại** sau crash; việc gửi lặp là điều phải chấp nhận và xử lý ở consumer. Outbox giúp giảm tình trạng **database thay đổi nhưng không có bản ghi sự kiện cần phát**; nó **không tự cấp** exactly-once delivery xuyên DB, broker và cache.

Nếu event được xuất từ **change data capture** (CDC), vẫn phải biết thứ tự commit, phạm vi sequence, độ trễ của pipeline và cơ chế replay. CDC không tự làm một handler thiếu idempotency trở nên an toàn.

### 4.3. ACK chỉ khi đã thực hiện điều kiện được cam kết

Nếu consumer cần xóa Redis trước khi coi event hoàn thành:

1. Nhận event và kiểm tra schema, tenant, quyền/phạm vi xử lý.
2. Thực hiện invalidation/dedup/version theo thứ tự nguyên tử cần thiết.
3. Đảm bảo thao tác cache hoặc trạng thái điều khiển đã được xác nhận theo hợp đồng.
4. **ACK** broker.

Nếu ACK trước khi invalidation thành công, crash có thể làm mất cơ hội retry. Nếu invalidation thành công nhưng ACK lỗi, event sẽ phát lại; handler phải chịu được lặp.

**Giới hạn:** nếu mục tiêu là xóa L1 Caffeine ở **mọi instance**, ACK của một consumer Redis **chưa chứng minh tất cả L1 đã nhận thông báo**. Cần một hợp đồng phân phối phù hợp cho mỗi instance, hoặc generation/TTL bảo vệ những instance bỏ lỡ thông báo.

## 5. Mức 1: lệnh xóa key có thể thực thi lặp

Ở mức đơn giản, handler nhận event và xóa đúng key:

```text
DEL catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:vi
```

Thực hiện lại `DEL` với **cùng key** không gây lỗi logic chỉ vì key đã không tồn tại. Redis trả số key thực sự bị xóa; số này có thể khác giữa lần đầu và lần sau, nhưng trạng thái cuối vẫn là “không còn key”.

Với Caffeine, `cache.invalidate(key)` lặp lại cũng dẫn đến key không còn trong cache object hiện tại. Với Spring Cache, `Cache.evict(key)` có tác dụng loại entry; cần kiểm tra provider và phạm vi key.

**Tuy nhiên, hành vi đầy đủ vẫn có tác dụng phụ:**

```text
T1: xử lý event e42 -> DEL -> key không có
T2: request đọc nguồn v42 và nạp lại cache v42
T3: event e42 bị giao lại -> DEL -> xóa cả bản v42 vừa nạp
```

Trạng thái sau lần xử lý lại không còn cache, gây **miss và tải nguồn không cần thiết**. Nếu chỉ có logic cache-aside và truy vấn từ nguồn chính xác, lần miss mới thường sẽ nạp lại dữ liệu hiện hành. Nhưng đây không phải tính idempotent của **toàn bộ hệ thống về độ trễ/tải**, và các request đang bay có thể tạo race khi nạp.

Đặc biệt với cache của danh sách/trang, việc xóa lặp hàng nghìn key có thể gây bão cache miss. **Dedup giúp cả correctness lẫn hiệu năng.**

## 6. Mức 2: dedup theo eventId

Một consumer có thể duy trì bản ghi `processed(eventId)` và bỏ qua các bản đã hoàn tất.

```text
onEvent(e):
    if processed(e.eventId):
        ACK, không xử lý lại

    invalidateAffectedCache(e)
    recordProcessed(e.eventId)
    ACK
```

**Mã giả này chưa an toàn nếu các bước độc lập:** hai consumer có thể cùng đọc “chưa xử lý” rồi cùng invalidation; hoặc invalidation thành công nhưng crash trước `recordProcessed`. Muốn tránh tác dụng phụ không idempotent cần **thao tác nguyên tử**, hoặc thiết kế để việc retry trong cửa sổ lỗi vẫn an toàn.

### 6.1. Lựa chọn lưu dedup

| Nơi lưu dấu đã xử lý | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Bộ nhớ cục bộ của consumer | Rất nhanh | Mất sau restart; không chia sẻ giữa các instance |
| Redis key theo `eventId` có TTL | Dễ triển khai, chia sẻ giữa consumer | TTL dedup phải bao phủ cửa sổ replay; nhiều event tạo nhiều key |
| Database với unique constraint `eventId` | Có thể dùng transaction nguồn với side effect cùng DB | Không tự nguyên tử với Redis và message broker khác |
| Durable message log/state store | Hữu ích khi stream processor hỗ trợ trạng thái | Cần hiểu chính xác guarantees/retention của nền tảng |

**Không đặt dấu “đã xử lý” trước side effect rồi coi như thành công.** Nếu marker được ghi nhưng thao tác invalidation lỗi, lần retry có thể bị bỏ qua và cache sẽ không được cập nhật. Đây là một lỗi thiết kế phổ biến.

Có thể xử lý bằng một thao tác **nguyên tử** vừa dedup vừa cập nhật trạng thái điều khiển trong cùng Redis hash slot; hoặc để tác dụng phụ idempotent có thể thực thi lại và chỉ đánh dấu `done` sau khi hoàn tất.

### 6.2. Chọn thời gian giữ dedup

Nếu broker có thể replay event sau 7 ngày mà dedup key chỉ tồn tại 1 giờ, một event cũ có thể được coi là mới. Điều này không nhất thiết làm sai trạng thái nếu invalidation là `DEL` và có kiểm soát version, nhưng vẫn có thể gây tăng tải không cần thiết.

Cần xác định:

- Cửa sổ broker retention/retry và khả năng replay thủ công.
- Dung lượng cho các `eventId` đã xử lý.
- Có cơ chế version monotonic bổ sung để từ chối event cũ sau khi marker dedup hết hạn không?
- Nếu cần kiểm toán lâu dài, liệu dedup có nên nằm ở kho bền vững hơn cache thông thường?

**EventId chỉ trả lời trùng chính sự kiện đó**; hai event khác ID nhưng mang cùng thay đổi nguồn vẫn cần logic nghiệp vụ/version phù hợp.

## 7. Mức 3: xử lý theo phiên bản nguồn và fencing

Nếu dữ liệu nguồn phát `sourceVersion` **tăng đơn điệu theo cùng aggregate**, handler có thể bỏ qua event có version không mới hơn version đã xử lý:

```text
lastAppliedVersion[tenant-42/SKU-123] = 42

Event (SKU-123, v42) -> bỏ qua vì đã áp dụng
Event (SKU-123, v41) -> bỏ qua vì là bản cũ
Event (SKU-123, v43) -> xem xét áp dụng
```

Quy tắc này hữu ích để chống lặp và sai thứ tự, **nhưng phải được áp dụng đúng phạm vi**:

- `sourceVersion` phải được nguồn cập nhật và commit đáng tin cậy.
- Marker `lastAppliedVersion` cần được lưu và cập nhật nguyên tử với side effect tương ứng hoặc có cơ chế retry phục hồi.
- Nếu consumer xử lý thay đổi `v43` trước `v42`, việc bỏ qua `v42` chỉ an toàn **khi side effect của v43 đã bao phủ mọi phụ thuộc cần xử lý của v42**, hoặc consumer có chính sách xử lý đầy đủ từng event.
- Không mặc định một phiên bản entity có thể thay thế cho generation của mọi nhóm query.

### 7.1. Một tình huống bỏ sót nhóm nếu dùng lastVersion sai

Giả sử sản phẩm chuyển:

```text
v41: category = A
v42: category = B
v43: category = C
```

Event v43 đến trước, consumer chỉ invalidation nhóm B và C, rồi lưu `lastVersion=43`. Event v42 đến sau và bị bỏ qua vì `42 <= 43`. Nhóm **A** có thể chưa từng được invalidation!

Để tránh, có thể:

1. **Bảo đảm xử lý có thứ tự theo aggregate** và không bỏ qua các chuyển đổi ảnh hưởng nhóm.
2. **Lấy trạng thái nguồn và tập nhóm cũ có thể bị ảnh hưởng** theo một hợp đồng đủ mạnh, rồi invalidation theo superset.
3. **Dùng generation thô hơn** theo tenant/domain/index nếu số nhóm phụ thuộc không thể suy đầy đủ.
4. **Lưu dấu tác động theo từng group** hoặc dùng sự kiện mang đủ dữ liệu tổng hợp để version mới bao phủ các thay đổi trước.
5. Bổ sung TTL/reconciliation cho trường hợp mất event.

**Bài học:** bỏ event cũ dựa trên `sourceVersion` có thể hợp lý cho **một cache chi tiết entity**, nhưng chưa chắc an toàn cho **list/search với phụ thuộc thay đổi qua nhiều phiên bản**.

### 7.2. Version của nội dung khác generation của cache

- `sourceVersion`: phiên bản dữ liệu nguồn của một entity/aggregate.
- `cacheSchemaVersion`: phiên bản cấu trúc key/value, ví dụ `product-detail:v3`.
- `groupGeneration`: thế hệ của nhóm cache (category, tenant, index), đổi khi cần làm tất cả key cũ của nhóm không còn được dùng.

Các số này có ý nghĩa và phạm vi khác nhau; không dùng thay thế tùy tiện.

## 8. Generation: làm lần xử lý lại không tạo thêm thế hệ vô ích

Một cách invalidate nhiều query result là đưa generation vào key:

```text
Metadata:
catalog:prod:gen:tenant-42:category-accessories = 17

Query key:
catalog:prod:category-list:v3:tenant-42:accessories:g17:page-1
```

Sau event thay đổi category, consumer tăng generation thành 18. Các reader đọc generation 18 sẽ tra key `...:g18:...` và không dùng bản sao `g17`.

**Lỗi idempotency điển hình:**

```text
Lần 1 xử lý e42: INCR generation 17 -> 18
Lần 2 xử lý e42: INCR generation 18 -> 19
Lần 3 xử lý e42: INCR generation 19 -> 20
```

Kết quả cache của `g18` vừa được làm ấm cũng bị bỏ, gây nhiều miss. Không thể gọi toàn bộ handler là idempotent chỉ vì lệnh `INCR` nguyên tử. **Atomicity khác idempotency**.

Cách tiếp cận là **dedup eventId và tăng generation trong cùng một thao tác nguyên tử** tại nơi lưu trạng thái; nếu phải đổi nhiều nhóm/cluster slot, cần một thiết kế phục hồi hoặc điều phối riêng.

### 8.1. Ví dụ Lua: dedup và tăng generation nguyên tử cho một nhóm

Ví dụ dưới đây **chỉ minh họa một group** và hai key cùng Redis hash slot; không phải giải pháp giao dịch nhiều group/tenant toàn cục.

```lua
-- KEYS[1] = processed-event marker key (theo eventId và group)
-- KEYS[2] = generation key của group
-- ARGV[1] = thời gian giữ marker, tính bằng giây, > 0

local ttl = tonumber(ARGV[1])
if not ttl or ttl <= 0 then
    return redis.error_reply("invalid dedup ttl")
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    return {0, redis.call("GET", KEYS[2]) or "0"}
end

local generation = redis.call("INCR", KEYS[2])
redis.call("SET", KEYS[1], "done", "EX", ttl)
return {1, tostring(generation)}
```

Hai thao tác `INCR` và `SET marker` thực hiện nguyên tử trong cùng script trên một Redis server/slot: không có luồng khác chen vào giữa; với cấu trúc key đúng, sự kiện trùng trong cửa sổ marker còn sống sẽ không làm tăng generation lần nữa.

Các giả định và giới hạn bắt buộc:

- Hai key **phải ở cùng hash slot** khi dùng Redis Cluster; có thể dùng hash tag **theo group cụ thể** nếu thật cần atomic multi-key, nhưng tránh dồn nhiều nhóm nóng vào cùng slot.
- Generation key phải được **bảo vệ khỏi eviction/reset** nếu việc reset làm reader có thể dùng lại key thế hệ cũ. Không coi nó là cache result có TTL tùy ý.
- `eventId` phải ổn định và marker dedup phải phân biệt **event + group**. Một event tác động hai nhóm cần xử lý từng nhóm theo hợp đồng, không dùng marker chung để vô tình bỏ nhóm thứ hai.
- Marker có TTL nên **không chống replay vĩnh viễn**. Phối hợp source version hoặc một trạng thái bền vững hơn khi cần.
- Nếu nhiều Redis shard hoặc nhiều loại side effect, script **không tạo giao dịch toàn hệ thống**.
- Với lỗi Redis/timeouts, consumer chỉ ACK khi nhận được kết quả phù hợp; nếu không biết script đã chạy chưa, retry an toàn trong giới hạn marker là một lợi thế.
- Cần kiểm thử kích thước số generation, chính sách tràn, quyền thực thi và giám sát sức nóng của key; đây là ví dụ thuật toán, không phải cấu hình production đầy đủ.

**Quan trọng:** script này bảo đảm **mỗi cặp eventId/group tăng thế hệ tối đa một lần khi marker còn tồn tại**, nhưng không tự biết event đó có đúng logic ảnh hưởng group hay không, hoặc index tìm kiếm đã đồng bộ chưa.

### 8.2. Generation và race của request đang nạp dữ liệu cũ

```text
T1  Request A đọc generation=17, bắt đầu tải trang từ nguồn
T2  Database commit update, consumer tăng generation lên 18
T3  Request A ghi kết quả cũ vào key ...:g17:page-1
T4  Request B đọc generation=18, dùng key ...:g18:page-1
```

Request B không hit bản cũ mà A vừa ghi nếu **B nhìn thấy generation mới**. Tuy nhiên:

- Nếu instance B còn cache generation 17 ở L1, nó vẫn có thể đọc key cũ.
- Nếu invalidation tăng generation trước khi search index áp dụng update, query `g18` có thể vẫn lấy **kết quả index cũ** và lưu lâu theo TTL.
- Generation cũ cần TTL hoặc dọn dẹp có kiểm soát để không chiếm bộ nhớ vô hạn.

Generation giúp chống **stale refill vào key cũ**, nhưng không thay thế bảo đảm về nguồn dữ liệu hoặc phân phối metadata generation.

## 9. Đừng lạm dụng “xóa lặp luôn an toàn” cho refresh và negative cache

### 9.1. Evict và refresh có độ rủi ro khác nhau

Với một event cũ `e41`:

- **Evict** một key chi tiết có thể gây miss phụ, nhưng thường không ghi nội dung cũ vào cache.
- **Refresh bằng payload kèm trong e41** có thể ghi đè bản `v42` mới hơn nếu không có version check.

Ví dụ:

```text
T1  Event v42 tới trước, cache chứa Product v42
T2  Event v41 tới sau
T3  Handler dùng payload v41 để cache.put(key, v41)
T4  Người dùng đọc bản cũ v41
```

Khi làm mới bằng event payload, cần **chỉ ghi phiên bản mới hơn**, bằng phép so và ghi nguyên tử theo key ở provider phù hợp. Nếu event chỉ có ID, worker có thể chọn invalidation rồi tải lại từ nguồn; vẫn phải chống race do request tải chậm.

### 9.2. Cache kết quả âm (NOT_FOUND) và sự kiện CREATE

Một key chưa tồn tại có thể được negative cache:

```text
catalog:prod:product-lookup:v1:sku-SKU-999 = NOT_FOUND
```

Sau khi database tạo SKU-999, event `PRODUCT_CREATED` phải làm mất hiệu lực marker âm. **TTL âm ngắn** giúp giới hạn thời gian sai lệch nhưng không bảo đảm tạo mới hiển thị ngay.

Một race phổ biến:

```text
T1  Request A đọc DB: NOT_FOUND, chưa kịp ghi cache
T2  Transaction tạo SKU-999 commit
T3  Consumer evict negative marker (lúc đó chưa có)
T4  Request A ghi NOT_FOUND cũ
```

Dùng generation/version/fencing hoặc một cơ chế phối hợp nguồn thích hợp khi yêu cầu cao. **Evict lặp không đủ để chống race tái tạo.**

### 9.3. DELETE và RESTORE: tombstone hoặc phiên bản xóa

Nếu entity bị xóa ở `v44`, request chậm nạp `v43` không được tái tạo cache với value cũ khi nghiệp vụ yêu cầu không cho đọc bản đã xóa. Một **tombstone có version**, hoặc cơ chế generation/fencing, có thể giữ thông tin “trạng thái mới nhất là đã xóa”.

Chỉ gọi `DEL` mà không lưu bất kỳ dấu phiên bản xóa nào có thể để request cũ ghi lại bản trước delete. Trên một số hệ thống, cần xác minh tại nguồn có thẩm quyền trước khi quyết định nhạy cảm.

## 10. Phạm vi invalidation phải giống phạm vi phụ thuộc

Sự kiện idempotent nhưng xóa sai key vẫn là một thiết kế sai. Hãy xác định **đơn vị phụ thuộc**:

| Loại cache | Phạm vi sự kiện cần xem xét | Lưu ý |
| --- | --- | --- |
| Chi tiết sản phẩm | Tenant + productId + locale/schema | Dễ xác định key nếu hợp đồng ổn định |
| Danh sách theo category | Category cũ và mới, filter, sort, page | Một create/delete có thể dịch nhiều trang |
| Kết quả tìm kiếm | Index, tenant, query group, ranking/facet | Khó liệt kê mọi query chỉ từ productId |
| Giá theo hợp đồng | Tenant, price-list, currency, productId | Tránh xóa/ghi nhầm giữa tenant |
| Cache phân quyền | User/scope/role, version chính sách | Rủi ro cao; kiểm tra nguồn khi quyết định nếu cần |
| L1/L2 | Instance JVM + Redis/shared metadata | Evict ở L2 không tự evict mọi L1 |

Nếu event `v43` thay đổi category B → C, nhưng event `v42` thay đổi A → B, consumer không được bỏ qua `v42` chỉ vì version thấp hơn mà vẫn cần vô hiệu hóa A. Một lựa chọn an toàn là invalidation theo **domain rộng hơn**, kết hợp TTL/admission/đo cold miss; đánh đổi là tăng tải nguồn.

Không dùng `FLUSHALL` hoặc `FLUSHDB` để xử lý một event trong Redis dùng chung: phạm vi quá lớn. Tránh quét `KEYS pattern` trong đường request; `SCAN` duyệt tăng dần nhưng không tạo một giao dịch xóa nguyên tử cho toàn keyspace.

## 11. Phân phối sự kiện đến nhiều tầng cache

Một kiến trúc thường gặp:

```text
Catalog database
      |
  Durable outbox
      |
 Broker / event log
      |
      +--> Invalidation worker --> Redis L2 / group generation
      |
      +--> Thông báo các application instances
                                  |
                                  +--> Caffeine L1 ở A
                                  +--> Caffeine L1 ở B
                                  +--> Caffeine L1 ở C
```

**Redis Pub/Sub** có thể giúp broadcast thông báo nhanh, nhưng subscriber offline có thể **bỏ lỡ** thông báo. Nếu thông báo là điều kiện bắt buộc để bảo đảm độ mới, cần cơ chế phục hồi/replay hoặc bảo vệ bằng generation/TTL.

Với **Redis Streams consumer group**, nhiều consumer trong **cùng một group** thường chia sẻ công việc xử lý message; không mặc định mỗi instance đều nhận bản sao để xóa L1 của nó. Muốn broadcast tới mọi instance, phải thiết kế đường fan-out, group riêng theo nhu cầu hoặc cơ chế kiểm tra generation phù hợp.

Các ứng dụng có thể dùng:

- **L1 Caffeine:** xóa key tại instance hiện tại khi nhận event, có TTL ngắn phù hợp.
- **L2 Redis:** xóa key chia sẻ hoặc tăng generation theo group.
- **Điều khiển generation:** reader kiểm tra thế hệ mới (hoặc nhận thông báo cập nhật thế hệ) để tránh dùng lại cache cũ.

Không nên giả định ACK của một invalidation worker đồng nghĩa **mọi bản cache trên mọi máy đã được xóa**. Hợp đồng độ mới phải định nghĩa chính xác mốc nào được tính là hoàn tất.

## 12. Caffeine, Redis và Spring Cache trong handler sự kiện

### 12.1. Caffeine: idempotent ở cache object hiện tại

Ví dụ local:

```java
import com.github.benmanes.caffeine.cache.Cache;

void onProductChanged(
        ProductChanged event,
        Cache<String, ProductDetail> localCache) {

    String key = keyBuilder.detail(
            event.tenantId(),
            event.aggregateId());

    localCache.invalidate(key);
}
```

Đây là ví dụ rút gọn; `ProductChanged` và `keyBuilder` là các thành phần nghiệp vụ giả định. Hai lần `invalidate(key)` không làm cache object chứa hai trạng thái khác nhau vì key đều không còn.

**Giới hạn:** nếu handler còn phát sự kiện, tăng số revision hoặc refresh bằng payload, các tác dụng phụ đó cần kiểm soát riêng. Caffeine là cache trong JVM, **không lưu dấu dedup bền vững xuyên restart** và không invalidation các JVM khác. Một consumer chỉ xử lý message trong A không tự làm B và C xóa L1.

### 12.2. Redis: exact-key DEL và generation nguyên tử

Đối với key chi tiết xác định được:

```text
DEL catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:vi
```

Đối với danh sách nhiều biến thể, có thể dùng generation theo nhóm thay vì tìm và xóa hàng nghìn query key:

```text
GET catalog:prod:gen:tenant-42:category-accessories
```

Redis `INCR` là **nguyên tử** nhưng **không idempotent**. Nếu mỗi lần event lặp làm `INCR` thì generation vẫn tăng và gây cold miss. Cần dedup gắn với thay đổi thế hệ bằng script/giao dịch phù hợp với topo Redis, như ví dụ ở phần 8.

Một key `lastProcessedVersion` đặt trong Redis với TTL phải được đánh giá kỹ: khi nó bị eviction/hết hạn, consumer có thể nhận event cũ và coi như mới. Với các metadata điều khiển quan trọng, cần có giải pháp giữ bền vững/khôi phục đúng mức, hoặc đọc version từ nguồn.

### 12.3. Spring Cache: annotation không tạo exactly-once

Ví dụ:

```java
@CacheEvict(
    cacheNames = "product-detail",
    key = "#event.tenantId() + ':' + #event.aggregateId()"
)
public void evictProduct(ProductChanged event) {
    // Phương thức được intercept theo cấu hình Spring Cache.
}
```

`@CacheEvict` giúp mô tả thao tác xóa. Nó **không tự kiểm tra `eventId`**, không sắp thứ tự message, không đảm bảo outbox, không đồng bộ tất cả L1 và không tự có giao dịch nguyên tử giữa DB, broker và Redis.

Cần lưu ý:

- Với cơ chế proxy thông thường, lời gọi nội bộ `this.evictProduct(event)` có thể không đi qua cache interceptor.
- Provider phải dùng đúng cache name, prefix và key generator như nơi cache được ghi.
- `allEntries = true` có thể làm lạnh **toàn bộ cache name**, bao gồm tenant/domain khác nếu cấu hình phạm vi quá rộng.
- `@TransactionalEventListener(phase = AFTER_COMMIT)` chạy logic sau commit trong tiến trình, **không thay thế durable outbox** khi yêu cầu không được mất event sau crash.

Khi cần handler phức tạp, nên xây một **invalidation service có hợp đồng rõ ràng**, dùng Spring Cache như công cụ thao tác cache chứ không coi annotation là chiến lược phân tán hoàn chỉnh.

## 13. Retry, lỗi một phần và dead-letter queue

### 13.1. Phân loại lỗi

| Lỗi | Hướng xử lý | Không nên làm |
| --- | --- | --- |
| Redis timeout không rõ thao tác đã chạy chưa | Retry handler idempotent; kiểm soát retry/backoff | Đánh dấu done không có xác nhận phù hợp |
| Broker gửi trùng | Kiểm tra eventId/version và bỏ side effect không cần thiết | Tăng generation mỗi lần nhận |
| Một cache group xóa thành công, group khác lỗi | Retry phần chưa hoàn tất hoặc dùng marker theo group | Ghi “đã xử lý toàn bộ event” quá sớm |
| Event sai schema hoặc thiếu tenant | Đưa vào hàng xử lý lỗi/DLQ và cảnh báo theo chính sách | Tự đoán key rồi xóa rộng |
| Phiên bản đến sai thứ tự | Áp quy tắc nguồn/group hoặc invalidation bảo thủ | Ghi value cũ vào cache |
| Consumer bị chậm kéo dài | Backpressure, scale có kiểm soát, giám sát oldest pending | ACK trước khi xử lý chỉ để giảm backlog |
| Redis hoặc L1 không khả dụng | Retry/reconciliation, TTL fallback, fail-safe theo domain | Báo bảo đảm độ mới khi không đạt |
| Event bị replay sau khi dedup marker hết hạn | Dùng version/fencing/superset phù hợp | Mặc định TTL của marker bảo vệ mãi mãi |

### 13.2. Nếu event tác động nhiều key/group

Ví dụ event thay đổi category A → B và phải tăng generation của **hai nhóm**. Nếu A thành công nhưng B thất bại:

```text
process(e42, group=A) -> DONE
process(e42, group=B) -> ERROR
```

Một cơ chế đơn giản là lưu dấu **(eventId, group)**, không phải chỉ `eventId`. Khi retry, A được bỏ qua, B được thực hiện lại. Khi hai group ở Redis Cluster trên các hash slot khác nhau, không thể dùng một Lua script cross-slot để biến cả hai thành giao dịch nguyên tử. Cần chọn một trong các cách:

- Chấp nhận **eventual invalidation từng group** với retry và trạng thái tiến độ bền vững.
- Dùng một store điều phối phù hợp cho transaction/bộ trạng thái cần thiết.
- Mở rộng phạm vi generation/domain để giảm số group cần cập nhật, chấp nhận cold miss lớn hơn.
- Với yêu cầu nghiêm ngặt, thiết kế giải pháp nhất quán ở tầng dữ liệu/điều khiển, không cố ép Redis Cluster cung cấp một transaction đa slot.

### 13.3. DLQ và replay không phải kết thúc vòng đời

Một message vào **DLQ** phải có người hoặc hệ thống xử lý nguyên nhân, quyết định replay hay đánh dấu thất bại. Khi replay event cũ, hãy kiểm tra:

- EventId, schemaVersion, tenant và key scope có còn hợp lệ?
- Có thể xử lý theo phiên bản hiện hành hay phải invalidation domain rộng hơn?
- Có nguy cơ ghi đè nội dung mới bằng payload cũ?
- Có SLA độ mới bị vi phạm trong thời gian event ở DLQ không?

Không xóa dedup marker chỉ để buộc replay một event đã xử lý một phần mà không hiểu trạng thái các group; có thể làm tăng generation không cần thiết hoặc bỏ qua tác vụ chưa hoàn thành.

## 14. Đo tính đúng đắn và chi phí của sự kiện lặp

Một hệ thống có thể “không làm sai dữ liệu” khi nhận event trùng nhưng vẫn gây **cache miss storm**, khiến nguồn dữ liệu và p99 bị ảnh hưởng. Vì thế cần đo cả tính đúng đắn lẫn hiệu quả vận hành.

| Metric | Câu hỏi kiểm chứng |
| --- | --- |
| **Events received / unique events** | Bao nhiêu event được giao, bao nhiêu event khác nhau? |
| **Duplicate suppressed rate** | Bao nhiêu event trùng đã được bỏ qua side effect? |
| **Out-of-order / stale event rate** | Có bao nhiêu event có version thấp hơn trạng thái đã xử lý? |
| **Invalidation lag** | Từ commit nguồn đến khi các reader được bảo vệ khỏi dùng cache cũ mất bao lâu? |
| **Event backlog / oldest pending age** | Consumer đang theo kịp tốc độ thay đổi nguồn không? |
| **Retry, DLQ, partial failure count** | Có lỗi lặp kéo dài hoặc group bị bỏ sót không? |
| **Generation increments per unique event/group** | Một event trùng có làm tăng thế hệ nhiều lần không? |
| **Cache hit/miss và origin QPS** | Dedup/invalidation có làm lạnh cache quá nhiều không? |
| **p50/p95/p99 latency** | Hệ thống đọc bị ảnh hưởng ra sao sau đợt invalidation? |
| **Stale served / correctness violations** | Có trả dữ liệu cũ sau mốc độ mới được cam kết? |
| **Generation metadata size / old-key bytes** | Metadata và key thế hệ cũ có chiếm nhiều bộ nhớ không? |
| **L1 vs L2 invalidation discrepancy** | Có instance nào vẫn phục vụ bản cũ dù Redis đã xóa không? |

**Không dùng từng `eventId` hoặc cache key làm nhãn time-series** ở hệ thống có lượng event lớn; cardinality cao có thể làm hệ thống metrics quá tải. Có thể dùng log/trace theo eventId có retention và kiểm soát quyền, còn metrics tổng hợp theo app, environment, domain và loại kết quả.

### 14.1. Ma trận kiểm thử nên có

| Tình huống | Điều kiện PASS |
| --- | --- |
| Giao một event hai lần liên tiếp | Handler không tạo side effect không idempotent ngoài mong muốn |
| Giao trùng khi worker xử lý đồng thời | Không tăng generation hai lần hoặc thực hiện side effect trùng trên cùng group |
| Crash sau invalidation trước ACK | Retry không làm sai trạng thái; có thể kết thúc xử lý |
| Crash sau ghi marker nhưng trước side effect | Thiết kế không bỏ mất invalidation |
| Event v43 đến trước v42 | Không ghi lùi; không bỏ sót nhóm query cũ/mới |
| Request cache miss cũ hoàn tất sau invalidation | Reader thế hệ mới không hit kết quả cũ |
| Event CREATE khi negative cache còn sống | NOT_FOUND bị invalidation hoặc version/fencing bảo vệ |
| Event DELETE rồi RESTORE | Không hồi sinh giá trị cũ; trạng thái hiện hành được quan sát đúng |
| Một event tác động hai group, group thứ hai lỗi | Retry xử lý group thứ hai mà không làm lạnh group thứ nhất lặp vô hạn |
| Redis L2 đã xóa, L1 instance offline | Có cơ chế TTL/generation/reconciliation theo SLA |
| Consumer mất broker message, outbox còn | Replay/reconciliation có thể phát lại và xử lý an toàn |
| Dedup TTL hết rồi replay rất cũ | Version hoặc chiến lược bảo thủ chặn sai lệch |
| Search index cập nhật trễ | Không nhầm “cache đã evict” với “search index đã mới” |
| Cache bị giới hạn RAM | Metadata generation/dedup được quản lý không gây reset sai |

### 14.2. Thử tải có chủ đích

Tạo workload mô phỏng:

- 1.000 lượt đọc/giây của 100 key, trong đó 10 key rất nóng.
- 100 event cập nhật/phút, broker thử gửi mỗi event 1–3 lần.
- Một số event bị đảo thứ tự và một số request nạp lại hoàn tất chậm.
- TTL, eviction và giới hạn bộ nhớ giống hệ thống dự kiến.

Đo so sánh handler **không dedup** và handler **dedup + generation**. Kỳ vọng của mô hình là giảm số lần tăng generation không cần thiết và miss phát sinh do event trùng, nhưng số liệu thật vẫn phụ thuộc hot set, khả năng tải lại và phương án điều phối.

**Không đánh đồng “đã ACK” với “mọi reader đều nhìn thấy dữ liệu mới”.** Cần đo đến đúng mốc của hợp đồng tính nhất quán.

## 15. Bài tập tình huống

Dịch vụ catalog có một cache chi tiết sản phẩm và các cache danh sách theo category. Mỗi thay đổi database phát sự kiện ra broker at-least-once; sản phẩm `SKU-123` chuyển:

```text
v41: category = A
v42: category = B
v43: category = C
```

Có hai instance ứng dụng dùng Caffeine L1 và chung Redis L2. Hệ thống giữ generation theo category. Worker dùng `INCR` mỗi khi nhận `ProductChanged`.

Broker giao event `e43` trước, sau đó giao `e42` hai lần. Trong khi đó, một request nạp trang danh sách category A đang chạy chậm.

**Câu hỏi:**

1. Vì sao at-least-once có thể giao `e42` hai lần dù lần xử lý đầu đã xóa cache?
2. `DEL` cùng một key hai lần có tính idempotent về trạng thái key không? Vì sao điều đó **không đủ** để gọi toàn bộ pipeline idempotent?
3. Với cách làm `INCR` mỗi lần nhận, một event lặp ảnh hưởng generation thế nào?
4. `eventId` và `sourceVersion` giải quyết hai vấn đề khác nhau như thế nào?
5. Nếu worker chỉ giữ `lastVersion=43` rồi bỏ qua mọi event version thấp hơn, category **A** có thể bị bỏ sót invalidation vì sao?
6. Thiết kế lưu trạng thái nào cho phép xử lý một event tác động **category A và B** mà không đánh dấu DONE toàn bộ khi chỉ có A thành công?
7. Khi request nạp dữ liệu cũ từ generation 17 trả về sau khi generation tăng 18, vì sao nó không nên được reader thế hệ 18 sử dụng?
8. Xóa Redis có đảm bảo L1 Caffeine ở hai instance đã được xóa không? Nếu không, cần điều gì?
9. Khi consumer xử lý invalidation xong nhưng mất ACK, xử lý replay như thế nào?
10. Những chỉ số nào chứng minh giải pháp vừa **không bỏ sót bản cũ**, vừa **không làm cache lạnh vì sự kiện trùng**?

**Gợi ý đối chiếu:**

- At-least-once ưu tiên giao lại khi chưa có ACK chắc chắn; duplicate là tình huống dự kiến.
- `DEL` lặp giữ key ở trạng thái không tồn tại, nhưng handler có thể còn tăng generation, gửi thông báo, refresh, log hoặc gây miss sau khi key đã được nạp lại.
- `INCR` không idempotent: event lặp khiến thế hệ tăng thêm, entry thế hệ trước vừa được làm ấm bị bỏ.
- `eventId` dùng dedup chính một sự kiện; `sourceVersion` so độ mới/thứ tự của thay đổi thuộc **cùng entity** theo hợp đồng nguồn.
- `e43` chỉ thể hiện chuyển B → C, còn `e42` có thể là lần duy nhất mô tả chuyển A → B; bỏ e42 có thể bỏ quên A. Cần thứ tự theo aggregate, phụ thuộc được bao phủ hoặc invalidation rộng hơn.
- Theo dõi tiến độ `(eventId, group)`; một group hoàn thành không làm group còn lại bị bỏ qua, đồng thời dedup và đổi generation phải có bảo đảm nguyên tử hoặc retry an toàn.
- Reader đọc generation 18 sẽ dùng key `g18`, không lấy value `g17`; cần bảo đảm generation mới đã đến reader.
- Không; Caffeine là cache trong từng JVM. Cần fan-out, TTL hoặc chiến lược generation/reconciliation cho L1.
- Retry an toàn; eventId/group/version ngăn tác dụng phụ lặp trong cửa sổ bảo vệ; ACK sau khi đạt trạng thái yêu cầu.
- Đo stale served, invalidation lag, duplicate suppressed, generation increments per event/group, L1/L2 divergence, origin QPS và p95/p99.

## Ghi nhớ

**Thiết kế sự kiện vô hiệu hóa có thể xử lý lặp không chỉ là gọi `DEL` nhiều lần.** Hãy đặt hợp đồng sự kiện có `eventId` và version/phạm vi rõ ràng, đảm bảo nguồn thay đổi và sự kiện phát ra đáng tin (khi cần dùng outbox), ACK sau khi hoàn tất công việc đã cam kết, rồi áp dedup và xử lý thứ tự/phiên bản đúng phạm vi. Với group generation, **`INCR` là nguyên tử nhưng không idempotent**: cần gắn dedup với thao tác đổi thế hệ, đồng thời không bỏ qua các thay đổi phụ thuộc chưa được invalidation. Hãy kiểm soát race nạp dữ liệu cũ, negative cache, nhiều tầng Caffeine/Redis, retries, DLQ, TTL và bộ nhớ của metadata. Spring Cache hỗ trợ thao tác cache, không tự cung cấp exactly-once và nhất quán toàn hệ thống. Cuối cùng, kiểm chứng thiết kế bằng **độ mới, số sự kiện trùng bị triệt tiêu, độ trễ invalidation, origin QPS, p95/p99 và dung lượng**.
