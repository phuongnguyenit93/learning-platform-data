# Cache dữ liệu bắt buộc mới mà thiếu cơ chế kiểm chứng

## 1. Lỗi thiết kế: gọi dữ liệu là “bắt buộc mới” nhưng chỉ kiểm tra cache hit

Một hệ thống thanh toán dùng Redis để cache giá sản phẩm. Product API cập nhật giá từ 120.000 xuống 100.000 đồng. Database đã commit giá mới, nhưng sự kiện invalidation đang nằm trong hàng đợi. Một checkout request đọc Redis, nhận giá 120.000 và tiếp tục tạo đơn.

```text
10:00:00.000  DB commit price=100.000, revision=42
10:00:00.010  Outbox event PriceChanged(42) vẫn pending
10:00:00.020  Redis trả cache price=120.000, revision=41
10:00:00.025  Checkout chốt đơn theo revision=41
10:00:00.100  Consumer mới nhận event và xóa key
```

Redis hoạt động bình thường. Cache hit nhanh. TTL vẫn còn. Consumer cũng đã xử lý event sau đó. Nhưng checkout đã sử dụng một phiên bản cũ trong khoảng thời gian mà nghiệp vụ không cho phép.

Đây là lỗi thiết kế **cache dữ liệu bắt buộc mới mà thiếu cơ chế kiểm chứng**: hệ thống tuyên bố một read phải dùng dữ liệu mới nhất hoặc ít nhất phải đạt một revision đã xác nhận, nhưng đường đọc chỉ kiểm tra cache còn entry hay không. Nó không có bằng chứng đủ tin cậy để quyết định candidate đó có được phép sử dụng hay không.

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu, đồng thời phải kiểm soát tính đúng đắn, độ mới và dung lượng. Bài thuộc chương **Lỗi thiết kế**, tập trung vào ranh giới quan trọng: **không thể cam kết freshness bắt buộc chỉ bằng cache hit, TTL hoặc một cơ chế invalidation bất đồng bộ**.

Sau bài học, bạn có thể:

1. Viết freshness contract có thể kiểm tra cho từng nghiệp vụ.
2. Phân biệt snapshot age, source version, known revision floor và authoritative latest.
3. Nhận diện các anti-pattern khiến hệ thống trả dữ liệu cũ mà dashboard vẫn xanh.
4. Chọn giữa direct authoritative read, revision validation, watermark, lease hoặc conditional request.
5. Thiết kế cache L1/L2, replica, CDN và invalidation mà không hạ thấp consistency contract.
6. Kiểm tra TOCTOU, stale fill, out-of-order event và read-your-writes.
7. Đặt metrics, tests, SLO và runbook để biết khi nào dữ liệu được xác minh, bị từ chối hoặc chưa thể xác minh.

## 2. “Mới nhất” phải được định nghĩa theo một mốc có thể kiểm chứng

Từ “fresh” thường được dùng quá chung. Một hệ thống cần trả lời: mới nhất **so với nguồn nào, tại thời điểm nào, trong phạm vi nào và theo mức bảo đảm nào?**

| Hợp đồng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Bounded staleness** | Dữ liệu có thể chậm tối đa một khoảng đã phê duyệt | Catalog được chậm tối đa 30 giây |
| **Read-your-writes** | Sau khi caller ghi revision N, lần đọc tiếp theo của caller phải thấy ít nhất N | Admin đổi giá rồi xem lại |
| **Monotonic reads** | Một caller không bị trả revision thấp hơn revision đã quan sát trước đó | Session đọc lần lượt revision 18 rồi không quay về 17 |
| **Known-version minimum** | Read phải đạt revision floor mà hệ thống đã biết | Request mang minRevision=42 |
| **Authoritative read** | Giá trị được đọc từ nguồn có thẩm quyền theo consistency level xác định | Checkout lấy quote hiện hành |
| **Snapshot consistency** | Một tập dữ liệu được đọc từ cùng snapshot/transaction boundary | Báo cáo nhiều bảng |

Các hợp đồng này không tương đương. “Không cũ hơn 5 giây” là một budget thời gian; “phải thấy revision 42” là một điều kiện phiên bản; “latest tại thời điểm commit giao dịch” cần một consistency boundary cụ thể.

### 2.1. Hỏi “latest tại thời điểm nào?”

Giả sử API đọc revision 42 lúc 10:00:00.100, rồi nguồn commit revision 43 lúc 10:00:00.101. Không hệ thống đọc nào có thể đảm bảo kết quả vừa trả luôn là latest mãi mãi sau khi response đi ra.

Vì vậy, contract thực tế thường là một trong các dạng:

- **Linearizable read:** read có vẻ xảy ra tại một điểm duy nhất giữa lúc bắt đầu và kết thúc, theo authority được chọn.
- **Read-your-writes:** không thấp hơn token/revision do lần ghi trước trả về.
- **Read at least revision N:** phải đạt một lower bound cụ thể.
- **Consistent transaction snapshot:** mọi dữ liệu được đọc nhất quán tại snapshot transaction.
- **Bounded staleness:** có thể cũ nhưng không quá budget đã xác định.

Đừng ghi SLO “luôn mới nhất” nếu hệ thống thực tế chỉ có invalidation event bất đồng bộ và TTL 60 giây.

### 2.2. Freshness là thuộc tính của response theo contract

Một cached object có thể còn TTL nhưng không hợp lệ cho checkout; một snapshot vài giờ tuổi có thể vẫn đúng với catalog ít thay đổi; một response mới nạp từ replica một giây trước có thể vẫn thấp hơn primary. Do đó cần đánh giá **response cuối cùng**, gắn với domain và mức bằng chứng, không gắn nhãn “fresh” chỉ từ tuổi entry.

## 3. Phân biệt age, version và khả năng xác minh

| Khái niệm | Định nghĩa | Nó không chứng minh |
| --- | --- | --- |
| Snapshot age | `servedAt - loadedAt` | Nguồn không có write mới |
| Source commit age | `servedAt - sourceCommittedAt` của snapshot đang dùng | Snapshot bằng revision mới nhất |
| Invalidation lag | Thời gian từ source commit tới khi cache tier áp sự kiện | Mọi reader đã nhận event |
| Cached revision | Revision gắn với payload cache | Revision hiện hành của authority |
| Known revision floor | Lower bound hệ thống đã biết | Không có revision cao hơn chưa được phát event |
| Authoritative latest | Revision đọc từ authority theo consistency boundary | Không có write mới sau điểm kiểm tra |
| Verification coverage | Phần response/candidate có reference được kiểm tra | Phần chưa kiểm tra cũng đúng |

### 3.1. Age nhỏ nhưng vẫn stale

```text
Primary DB:       revision=105
Read replica:     revision=104
Redis loadedAt:   10:00:00.000
Request at:       10:00:00.500
Snapshot age:     500 ms
Actual version:   behind primary by one revision
```

Nếu loader đọc replica, đặt `loadedAt=now` chỉ nói snapshot vừa được nạp. Nó không biến revision 104 thành 105.

### 3.2. Age lớn nhưng có thể vẫn đúng phiên bản

Một danh mục không thay đổi từ hôm qua có thể vẫn mang revision mới nhất. Snapshot age lớn không tự chứng minh sai dữ liệu. Tuy nhiên, nếu contract yêu cầu revalidation mỗi 5 phút, entry đó vẫn quá hạn policy. **Đúng phiên bản** và **được phép dùng theo policy** là hai điều kiện riêng.

### 3.3. Không phải revision nào cũng so sánh được

Chỉ so revision trong cùng logical resource, tenant, variant và epoch/generation. Revision 90 của tenant A không “mới hơn” revision 80 của tenant B. Khi migrate source và reset sequence, epoch phải được xét trước revision.

## 4. Vì sao TTL không thể bảo đảm dữ liệu bắt buộc mới?

TTL trả lời: “Cache entry được giữ bao lâu trước khi hết hạn theo cấu hình?” Nó không trả lời: “Nguồn đã thay đổi chưa?”

```text
DB revision=17, Redis revision=17, TTL=30s
DB commits revision=18 one millisecond later
Redis TTL still has 29.999s
Reader returns revision=17
```

Trong trường hợp này, TTL hoạt động đúng theo cấu hình nhưng freshness contract bị vi phạm.

### 4.1. TTL chỉ tạo một giới hạn lưu giữ tương đối

Nếu source không đổi và entry được tạo từ snapshot đúng, TTL có thể giúp giới hạn tuổi cache. Nhưng nó không tự phát hiện write mới ngay sau khi cache được fill. Nếu contract chấp nhận tối đa 30 giây stale, TTL có thể là một phần chính sách. Nếu contract cấm stale sau commit, TTL 1 giây vẫn có cửa sổ sai.

### 4.2. Reset TTL có thể che giấu dữ liệu cũ

Một job copy cache v2 sang v3 rồi đặt TTL mới 10 phút không làm payload mới hơn. Không reset `sourceCommittedAt`, `loadedAt`, `freshUntil` hoặc `staleUntil` chỉ vì entry vừa được migrate/refresh wrapper.

### 4.3. TTL không thay thế business expiry

Giá khuyến mãi, quyền truy cập, quote hoặc token có thể hết hiệu lực theo thời gian nghiệp vụ dù cache key còn tồn tại. Phải kiểm tra `businessValidUntil`/hard deadline theo nguồn có thẩm quyền.

## 5. Vì sao invalidation bất đồng bộ không tạo bảo đảm tức thời?

Mô hình cache-aside thường làm:

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant O as Outbox/Broker
    participant C as Cache
    participant R as Reader
    W->>DB: Commit revision N
    DB-->>W: Commit acknowledged
    DB->>O: Event becomes available
    Note over O,C: Delivery có thể trễ, retry hoặc duplicate
    O->>C: Invalidate key / advance floor
    R->>C: GET trong lúc event pending
    C-->>R: Có thể trả revision N-1
```

Outbox giúp tránh mất event giữa DB commit và publish, nhưng không làm delivery đồng bộ với mọi request đọc. Consumer lag, broker outage, pod offline, Redis failover hoặc L1 local cache đều có thể kéo dài cửa sổ stale.

### 5.1. DEL Redis không xóa Caffeine trên mọi pod

Redis L2 là shared; Caffeine L1 là state riêng theo JVM. Một lệnh `DEL` thành công chỉ nói key trong Redis đã bị xóa. Pod B có thể còn L1 entry cũ. Nếu Pod B không nhận event hoặc không kiểm tra version, nó vẫn trả stale.

### 5.2. Pub/Sub không lưu event cho subscriber offline

Redis Pub/Sub thông thường không có durable replay. Pod restart trong lúc event được phát có thể bỏ lỡ invalidation. Nếu yêu cầu correctness dựa vào event, phải có durable catch-up/reconciliation hoặc read guard độc lập.

### 5.3. Consumer ACK không có nghĩa toàn hệ đã áp

Consumer đã nhận event không chứng minh Redis primary, replica, mọi pod L1 và CDN đã chuyển sang version mới. Cần đo đúng điểm: received, applied, floor published, pod acknowledged và response revision observed.

## 6. Anti-pattern: cache hit được coi là bằng chứng freshness

Một đoạn code dễ gây hiểu nhầm:

```java
@Cacheable(cacheNames = "prices", key = "#p0")
public PriceSnapshot getPrice(String sku) {
    // Method body chỉ chạy khi cache miss.
    return repository.loadPrice(sku);
}
```

Khi cache hit, Spring Cache interceptor có thể trả entry trước khi method body chạy. Nếu việc kiểm tra revision/authorization được đặt trong method này, nó không được thực hiện trên cache hit.

### 6.1. Các biến thể nguy hiểm

| Anti-pattern | Vì sao không đủ |
| --- | --- |
| `cache.get(key) != null` | Chỉ chứng minh entry tồn tại |
| `TTL > 0` | Chỉ chứng minh còn thời gian lưu |
| Redis `PING` thành công | Chỉ chứng minh endpoint trả lời |
| Event consumer healthy | Không chứng minh mọi reader đã cập nhật |
| `loadedAt = now` | Không chứng minh source snapshot mới |
| Cache hit rate cao | Không đo stale responses |
| Replica query vừa chạy | Replica có thể lag |
| `@CacheEvict` đã gọi | Có thể trước commit hoặc sai key/region |
| Stale-while-revalidate | Cho phép trả stale trong lúc refresh |
| Fallback to cache on error | Có thể trả known-bad data cho strict path |

### 6.2. Không đặt freshness guard duy nhất bên trong loader

Loader chỉ được gọi khi miss. Guard phải nằm ở **read boundary trước khi quyết định dùng cached candidate**, hoặc dùng cơ chế tương đương được thực thi cho mọi response.

## 7. Chọn đúng chính sách theo loại dữ liệu

| Loại dữ liệu | Stale có thể chấp nhận? | Cơ chế phù hợp |
| --- | --- | --- |
| Catalog public | Có thể trong budget | TTL + invalidation + age budget |
| Giá hiển thị | Tùy contract | Version floor, `dataAsOf`, revalidation |
| Giá chốt checkout | Thường không cho known-bad | Authoritative quote/version + commit validation |
| Tồn kho/reservation | Không chỉ dựa cache | Atomic reservation tại nguồn |
| Permission/ACL | Theo revocation contract nghiêm | Policy revision/lease + authorization guard |
| Feature flag critical | Theo blast radius | Versioned config, bounded lease/refresh |
| Dashboard/reporting | Có thể theo snapshot | Snapshot timestamp/version hiển thị rõ |
| Rate limit/idempotency | Không được mất state tùy tiện | Durable/atomic state, không coi là disposable cache |

Không có một TTL chung cho mọi domain. Chính sách phải dựa vào hậu quả khi dùng stale, tần suất thay đổi, nguồn authoritative và khả năng kiểm chứng.

## 8. Cách chọn kiến trúc khi freshness là bắt buộc

Không có một giải pháp duy nhất cho mọi read. Chọn cơ chế dựa trên contract và chi phí kiểm chứng:

| Cách làm | Bằng chứng có được | Chi phí | Phù hợp |
| --- | --- | --- | --- |
| Đọc thẳng primary/authority | Giá trị từ nguồn theo consistency level đã chọn | Cao hơn cache hit | Checkout, reservation, permission critical |
| Cache + authoritative revision check | Candidate đạt revision đọc từ authority tại điểm kiểm tra | Thêm read/metadata query | Dữ liệu lớn nhưng revision nhỏ, endpoint cần strict read |
| Cache + trusted minimum revision | Candidate không thấp hơn token do writer/caller đã nhận | Thấp nếu token/floor đáng tin | Read-your-writes, workflow nhiều bước |
| Cache + known revision floor từ event | Candidate không thấp hơn watermark đã nhận | Thấp, nhưng phụ thuộc propagation | Bounded/eventual path, hot traffic |
| Cache + lease có hạn | Source cho phép dùng snapshot trong một khoảng có điều kiện | Quản lý lease/revoke | Config/metadata ít thay đổi |
| Conditional validation (ETag/version) | Authority xác nhận representation chưa đổi tại lần validate | Network/source roundtrip | HTTP/cache gateway, tài liệu |
| Snapshot/quote bất biến | Dùng một quote/snapshot đã chốt theo contract | Tạo/lưu versioned artifact | Giá quote, báo cáo, giao dịch |

### 8.1. Đường strict có thể bỏ qua cache

Nếu mỗi checkout bắt buộc xác nhận giá và tồn kho tại thời điểm commit, việc thêm một Redis revision check vẫn chưa chắc giảm được nhiều chi phí. Có thể dùng cache để hiển thị gợi ý, nhưng **quyết định cuối cùng** đọc/validate tại nguồn trong transaction hoặc bằng một quote có version và thời hạn.

### 8.2. Không cache khi chi phí chứng minh lớn hơn lợi ích

Nếu mỗi request phải query authority để xác minh revision, cache body có thể chỉ giảm bytes hoặc CPU deserialize, nhưng không loại được roundtrip chính. So sánh tổng latency, source load và độ phức tạp; đôi khi direct read là thiết kế rõ và an toàn hơn.

### 8.3. Tách response preview khỏi command decision

Trang checkout có thể hiển thị một mức giá preview từ cache, nhưng command tạo đơn phải nhận quote token/price revision hợp lệ. UI preview và giao dịch commit có contract khác nhau; không dùng giá đã hiển thị làm bằng chứng rằng giá vẫn hiện hành.

## 9. Nguồn authoritative: kiểm tra đúng nơi, đúng consistency level

Một revision check chỉ hữu ích khi reference đến từ nguồn đủ tin cậy.

```mermaid
flowchart TD
    A["Cached candidate rev=41"] --> B["Read reference"]
    B --> C{"Reference source?"}
    C -->|Primary/strong read| D["Authoritative at defined snapshot"]
    C -->|Read replica| E["May lag primary"]
    C -->|Event watermark| F["Only latest known delivered event"]
    C -->|TTL timestamp| G["No source revision evidence"]
    D --> H["Compare scope + epoch + revision"]
    E --> I["Compare only against replica guarantee"]
    F --> J["Compare against known lower bound"]
    G --> K["Cannot prove latest"]
```

### 9.1. Read replica có thể trả dữ liệu cũ dù query vừa hoàn tất

Replica trả một row hợp lệ theo trạng thái của chính replica. Nếu replication chưa bắt kịp primary, `SELECT revision` từ replica không chứng minh revision mới nhất ở primary. Với strict path:

- Đọc primary hoặc một consistency mechanism đủ mạnh;
- Chờ replica đạt watermark/LSN được yêu cầu;
- Hoặc từ chối/đợi khi replica chưa đạt minRevision.

Không gọi mọi read replica là stale; nhiều hệ có consistency guarantees cụ thể. Nhưng phải **nêu và kiểm tra guarantee thực tế**, không giả định.

### 9.2. Một query version riêng có thể lệch payload query

Anti-pattern:

```text
Query 1: SELECT revision FROM primary -> 42
Query 2: SELECT payload FROM replica -> revision 41
Envelope: {revision: 42, payload: old row}
```

Metadata và payload phải đến từ **cùng một snapshot/consistency boundary**, hoặc payload tự mang version để đối chiếu. Không gắn revision mới vào body cũ.

### 9.3. JPA `@Version` không tự là commit timestamp

Optimistic version field thường là counter/version token. Nó không tự cho biết thời điểm transaction commit, và không phải global sequence giữa các tenants/entities. Nếu cần commit marker, LSN, event sequence hoặc transaction snapshot, lấy từ cơ chế có semantics rõ.

### 9.4. Đọc authority cũng có điểm tuyến tính hóa

Ngay sau khi revision check thành công, một writer khác có thể commit revision cao hơn. Nếu chỉ cần “đạt revision đã biết lúc kiểm tra”, check là đủ theo contract đó. Nếu command phải bảo đảm dữ liệu không đổi giữa validate và commit, cần transaction isolation, optimistic conditional update, lock/fencing hoặc quote semantics ở chính nguồn.

## 10. Read-your-writes bằng revision token

Một writer sau khi commit có thể nhận revision 42:

```text
PUT /prices/SKU-42
  -> DB COMMIT revision=42
  <- response {revision: 42}

GET /prices/SKU-42
  -> caller sends minimum revision 42
  -> cache rev=41 is rejected
  -> read path waits/reloads until rev>=42 or returns bounded error
```

Token có thể là field response, opaque consistency token hoặc metadata trong session. Nếu client gửi token, server phải ràng buộc nó với đúng tenant/resource/epoch và xác thực ngữ cảnh. Không dùng token client tự chọn để bypass authorization.

### 10.1. Minimum revision không có nghĩa “latest”

Nếu cache revision 42 đạt `minRevision=42`, nhưng DB đã commit 43 và token chưa cập nhật, read-your-writes vẫn đạt. Đây là đúng contract, không phải bằng chứng cache bằng latest global. Tên metric nên là `meets_min_revision`, không gọi `is_latest`.

### 10.2. Revision floor phải tăng đơn điệu trong cùng epoch

Nếu event 43 đến trước event 42, floor phải giữ 43. Duplicate event 43 không làm state đổi. Khi source epoch thay đổi, so epoch trước; không cho revision sequence reset làm floor giảm sai.

### 10.3. Token hết hạn hoặc không còn được hỗ trợ

Nếu token cũ không thể được kiểm chứng do retention/floor đã mất, strict read không nên âm thầm bỏ token và trả cache bất kỳ. Có thể query authority, trả lỗi consistency tạm thời hoặc yêu cầu workflow khởi tạo lại theo contract.

## 11. Known revision floor: hữu ích nhưng không phải authoritative latest

Outbox/event consumer có thể duy trì `knownRevisionFloor` theo logical key:

```text
DB committed revision=42
Outbox event revision=42 delivered
Cache floor advanced to 42
Cached candidate revision=41
-> below floor; reject
```

Điều này chặn các bản cũ **đã biết**. Nhưng nếu DB đã commit 43 mà event 43 chưa đến:

```text
DB primary revision=43
Event 43 pending
Known floor=42
Cached revision=42
Check 42 >= 42 -> pass
Actual primary latest=43
```

Đây là giới hạn quan trọng: floor là **lower bound**, không phải oracle cho latest.

### 11.1. Dùng floor đúng chỗ

- Bảo vệ monotonic/read-your-writes khi token/floor đã được xác nhận;
- Chặn late loader ghi lùi;
- Tăng hiệu quả kiểm tra trên traffic lớn;
- Hỗ trợ invalidation và reconciliation.

### 11.2. Không dùng floor như bằng chứng tuyệt đối khi event có thể trễ

Nếu business cấm mọi stale ngay sau commit, cần đồng bộ write/read boundary mạnh hơn: authoritative check, lease revocation đồng bộ, hoặc commit token được truyền tới reader. Không có cách đặt tên metric nào biến asynchronous watermark thành linearizable read.

### 11.3. Floor phải có lifecycle an toàn

Floor có thể bị mất do Redis eviction/failover, TTL hết hạn, key schema migration hoặc restore snapshot cũ. Nếu mất floor, hệ thống phải ghi `verification_unknown`, reload/reconcile hoặc fail-closed theo domain; không mặc định floor 0 là “mọi version đều mới”.

## 12. Lease: cache được phép dùng dữ liệu trong một khoảng có điều kiện

Lease là một lời cho phép có thời hạn từ authority. Ví dụ:

```text
Authority issues:
  key = policy:tenant-A
  revision = 52
  leaseValidUntil = 10:00:30

Reader may use revision 52 before 10:00:30
provided the lease has not been revoked under the contract.
```

Lease hữu ích khi authority có thể bảo đảm không phát hành conflicting write hoặc có cơ chế revoke/fence lease trước khi write có hiệu lực.

### 12.1. Lease TTL không tự là lease correctness

Nếu writer commit thay đổi ngay sau khi cấp lease 30 giây mà không revoke/invalidate lease đồng bộ, reader có thể dùng policy cũ trong 30 giây. Khi đó đây chỉ là **bounded staleness 30 giây**, không phải strict freshness.

### 12.2. Clock skew và lease deadline

Lease dựa timestamp cần quy định authority, clock assumptions, safety margin và behavior khi không xác định được thời gian. Với cross-host duration, không lấy `System.nanoTime()` của máy A trừ cho máy B. Một lease hết hạn phải được xử lý conservative, không cộng thêm grace period không có trong contract.

### 12.3. Fail-closed khi lease không xác minh được

Đối với permission/critical config, nếu không xác minh được lease do source/clock/network outage, không kéo dài quyền sử dụng cũ vô hạn. Có thể trả degraded/error hoặc yêu cầu revalidation; policy phải được phê duyệt theo hậu quả nghiệp vụ.

## 13. Conditional validation bằng ETag/version

HTTP cache và API có thể dùng validator:

```http
GET /catalog/SKU-42
If-None-Match: "price-rev-42"

HTTP/1.1 304 Not Modified
ETag: "price-rev-42"
```

304 cho biết representation không đổi theo validator tại điểm server kiểm tra. Nó không tự chứng minh:

- Client có quyền đọc resource sau khi authorization thay đổi;
- Variant tenant/currency/locale là đúng;
- Một business deadline chưa hết;
- Nguồn không đổi sau khi 304 được phát.

### 13.1. ETag phải đại diện đúng representation

Nếu response phụ thuộc tenant, locale, currency, permission hoặc content negotiation, validator phải phân biệt các variants. Một ETag chỉ theo SKU có thể làm cache dùng chung representation sai ngữ cảnh.

### 13.2. Conditional validation vẫn cần authority

Nếu API validator đọc từ replica đang lag, nó có thể trả 304 cho representation cũ. ETag không mạnh hơn nguồn tạo ra nó. Với strict path, validation phải đi qua authority/consistency boundary phù hợp.

### 13.3. CDN và browser nằm ngoài telemetry của application

CDN có thể trả HIT mà không gọi Spring. Nếu freshness contract bao gồm dữ liệu client thực nhận, cần edge logs/headers/synthetic probes và cấu hình cache-control phù hợp. Dashboard controller không thấy mọi response đã được edge phục vụ.

## 14. Guard phải chạy trên mọi đường trả response

Một cấu trúc rõ ràng tách cache lookup, validation và quyết định trả dữ liệu:

```mermaid
flowchart TD
    A["Request + identity + consistency token"] --> B["Authorize request"]
    B --> C["Read cache candidate"]
    C --> D{"Candidate usable under contract?"}
    D -->|Yes| E["Return verified/allowed snapshot"]
    D -->|No| F["Load/validate at authoritative source"]
    F --> G{"Source can meet required revision?"}
    G -->|Yes| H["Conditional cache publish"]
    H --> I["Return source snapshot"]
    G -->|No / timeout| J["Wait, bounded error or approved degrade"]
    J --> K["Record unknown / rejected outcome"]
```

### 14.1. Các bước không được bỏ qua

1. Xác thực principal và scope của resource.
2. Đọc candidate từ L1/L2.
3. Kiểm tra schema, tenant, logical key, variant và epoch.
4. Xác minh revision theo contract (minimum token, trusted floor hoặc authority).
5. Kiểm tra hard validity và business deadline.
6. Chỉ trả candidate nếu mọi điều kiện bắt buộc đạt.
7. Nếu candidate không đạt, load nguồn trong deadline/concurrency budget hoặc trả trạng thái degraded được phép.
8. Ghi rõ `fresh`, `stale_allowed`, `rejected`, `unknown` hay `error` ở response boundary.

### 14.2. Authorization nằm ngoài cached loader

Không đặt duy nhất `accessPolicy.assertCanRead(...)` trong method có `@Cacheable`. Một cache hit có thể short-circuit method body. Authorization phải chạy ở boundary thực thi cho mỗi request hoặc có một security decision cache riêng với revision/lease contract được kiểm chứng.

### 14.3. Không coi null là bằng chứng dữ liệu vắng mặt

Redis timeout, decode failure hoặc source timeout là trạng thái unknown/error. Chỉ cache negative result khi authority xác nhận NOT_FOUND và có TTL/invalidation policy riêng. Nếu không, lỗi tạm thời có thể bị lưu như “resource không tồn tại”.

## 15. Ví dụ Java: đọc strict với revision authority

Ví dụ dưới đây dùng cache adapter tường minh để tránh Spring Cache trả hit trước khi freshness guard chạy:

```java
import java.time.Instant;

record PriceKey(String tenantId, String sku, String currency) {}

record PriceSnapshot(
    long epoch,
    long revision,
    Instant freshUntil,
    Instant staleUntil,
    long amountMinor,
    String currency
) {}

record CacheEnvelope<T>(
    PriceKey key,
    T payload
) {}

record AuthoritativeVersion(long epoch, long revision) {}

interface PriceCache {
    CacheEnvelope<PriceSnapshot> get(PriceKey key);
    void invalidate(PriceKey key);
    void publishIfNotOlder(
        PriceKey key, CacheEnvelope<PriceSnapshot> candidate);
}

interface PriceAuthority {
    AuthoritativeVersion currentVersion(PriceKey key);
    PriceSnapshot loadAuthoritative(PriceKey key);
}
```

Một reader minh họa:

```java
import java.time.Clock;
import java.util.Objects;

final class StrictPriceReader {
    private final PriceCache cache;
    private final PriceAuthority authority;
    private final Clock clock;

    StrictPriceReader(
            PriceCache cache,
            PriceAuthority authority,
            Clock clock) {
        this.cache = cache;
        this.authority = authority;
        this.clock = clock;
    }

    PriceSnapshot read(PriceKey key) {
        CacheEnvelope<PriceSnapshot> envelope = cache.get(key);
        if (envelope != null && usableAtCheck(key, envelope)) {
            return envelope.payload();
        }

        cache.invalidate(key);
        PriceSnapshot fresh = authority.loadAuthoritative(key);
        if (!fresh.currency().equals(key.currency())) {
            throw new IllegalStateException("Source variant mismatch");
        }
        cache.publishIfNotOlder(key, new CacheEnvelope<>(key, fresh));
        return fresh;
    }

    private boolean usableAtCheck(
            PriceKey requested, CacheEnvelope<PriceSnapshot> envelope) {
        if (!requested.equals(envelope.key())) {
            return false;
        }
        PriceSnapshot candidate = envelope.payload();
        if (!requested.currency().equals(candidate.currency())) {
            return false;
        }
        if (!clock.instant().isBefore(candidate.freshUntil())) {
            return false;
        }
        AuthoritativeVersion current = authority.currentVersion(requested);
        return candidate.epoch() == current.epoch()
            && candidate.revision() == current.revision();
    }
}
```

### 15.1. Điều kiện của ví dụ

- `currentVersion` phải đọc từ authority có consistency guarantee đủ cho contract, không âm thầm dùng replica lag.
- Payload và revision phải được lưu như một snapshot bất biến; không lấy revision mới ghép với payload cũ.
- `publishIfNotOlder` phải là atomic compare-and-publish theo key/epoch/revision; một `GET` rồi `SET` riêng lẻ có race.
- `loadAuthoritative` phải đọc đúng nguồn/variant và kiểm tra revision theo policy. Ví dụ rút gọn không thể thay implementation transaction của từng database.
- `freshUntil` là policy freshness; `staleUntil` có thể cần cho bounded-stale path. Strict reader này không dùng stale fallback.

### 15.2. Giới hạn TOCTOU của revision check

Reader kiểm tra revision 42, rồi một writer commit 43 trước khi response đến client. Read có thể được xem là hợp lệ tại điểm kiểm tra theo một contract đọc thông thường, nhưng không bảo đảm revision vẫn latest tại mọi thời điểm sau đó.

Nếu response được dùng để **thực hiện giao dịch**, không dừng ở `currentVersion()` rồi commit sau. Cần đưa version vào transaction/conditional write của authority, hoặc dùng quote có version/lease với semantics được đảm bảo.

## 16. Giao dịch quan trọng: kiểm tra freshness tại điểm commit

Một pattern an toàn là đọc giá/stock và ghi order trong cùng transaction boundary theo khả năng của nguồn:

```sql
BEGIN;

SELECT price_minor, revision
FROM product_price
WHERE tenant_id = :tenant
  AND sku = :sku
  AND currency = :currency
FOR UPDATE;

-- Validate quote, quantity, policy and current revision.
INSERT INTO orders (..., price_revision, ...)
VALUES (..., :revision, ...);

COMMIT;
```

`FOR UPDATE` là ví dụ cho database hỗ trợ row-level locking; isolation/locking semantics cụ thể phải theo hệ quản trị và schema thực tế. Một lựa chọn khác là optimistic conditional write:

```sql
UPDATE product_price
SET ...
WHERE tenant_id = :tenant
  AND sku = :sku
  AND currency = :currency
  AND revision = :expected_revision;
```

Nếu số rows affected bằng 0, dữ liệu đã đổi hoặc không còn đúng điều kiện; ứng dụng phải đọc lại/retry có giới hạn. Đừng dựa cache revision để bỏ qua điều kiện tại commit.

### 16.1. Cache có thể phục vụ preview

Có thể dùng Redis/Caffeine để render preview, nhưng order command nhận `quoteId`, `revision`, expiry và các điều kiện được ký/kiểm tra ở server. Tại commit, authority xác nhận quote còn hiệu lực và thực hiện reserve/update atomic.

### 16.2. Giá và tồn kho cần cùng một business boundary

Nếu giá lấy từ một snapshot nhưng tồn kho từ một thời điểm khác, hệ có thể tạo order theo tổ hợp không hợp lệ. Nếu nghiệp vụ yêu cầu giá/stock đồng bộ, cần transaction, reservation protocol hoặc snapshot/version vector của nhiều nguồn; cache freshness từng key riêng lẻ không đảm bảo consistency toàn aggregate.

### 16.3. Không giữ DB transaction mở để chờ Redis/network vô hạn

Nếu transaction cần lock row, tránh gọi Redis hoặc message broker chậm trong lúc giữ lock. Định nghĩa transaction boundary ngắn, dùng outbox sau commit và retry/reconcile ngoài transaction; nếu cần strict distributed invariant, thiết kế protocol phù hợp thay vì kéo dài lock.

## 17. Transactional outbox hỗ trợ invalidation, nhưng không thay read guard

Outbox gắn thay đổi domain và event vào cùng transaction:

```mermaid
sequenceDiagram
    participant A as Application
    participant DB as Database
    participant D as Dispatcher
    participant C as Cache consumers
    A->>DB: Update source + insert outbox event
    DB-->>A: COMMIT both atomically
    D->>DB: Read pending outbox
    DB-->>D: Event revision N
    D->>C: Publish event
    C->>C: Advance floor / invalidate
    Note over C: Delivery remains asynchronous
```

Outbox bảo đảm event record không bị mất chỉ vì app chết giữa commit và publish (nếu được triển khai đúng). Nó **không bảo đảm** event đến mọi reader trước request tiếp theo.

### 17.1. Consumer phải idempotent và không ghi lùi

```text
receive event revision=43 -> floor=43
receive event revision=42 -> ignore older event
receive duplicate revision=43 -> no-op
```

So sánh phải cùng tenant/resource/variant/epoch. Khi event cũ đến sau event mới, floor không giảm. Nếu epoch thay đổi, xử lý generation transition riêng.

### 17.2. Event apply và response freshness là hai metrics khác nhau

Một event được apply không chứng minh request đã trả revision mới. Một mismatch candidate bị reject không phải stale response đã phục vụ. Cần counters riêng cho event received/applied, candidate detected/rejected, response served và verification unknown.

### 17.3. Reconciliation xử lý khoảng trống

Nếu pod offline, consumer mất event hoặc Redis failover làm floor lùi, cần durable replay/reconciliation hoặc authoritative check. Chỉ chờ TTL hết không phù hợp với strict path.

## 18. Stale fill: invalidation đúng vẫn có thể bị ghi đè bởi loader cũ

Một race thường gặp:

```mermaid
sequenceDiagram
    participant L as Old loader
    participant DB as Source
    participant W as Writer
    participant R as Redis
    L->>DB: Read revision 41
    DB-->>L: Payload 41
    W->>DB: Commit revision 42
    W->>R: Advance floor to 42
    L->>R: SET payload revision 41
    Note over R: Old data may reappear without fencing
```

Giải pháp là version-aware conditional publish:

- Kiểm tra epoch/revision và floor **nguyên tử** tại điểm ghi;
- Hoặc dùng immutable versioned keys và một pointer/generation được cập nhật có kiểm soát;
- Hoặc đảm bảo loader sau invalidation không thể publish candidate cũ;
- Có test race được điều phối bằng latch/barrier, không trông chờ xác suất.

### 18.1. Hai roundtrips GET rồi SET không nguyên tử

Nếu loader đọc floor 41, writer nâng floor 42, rồi loader mới SET payload 41, check trước đó không còn giá trị. Redis Lua/CAS phù hợp có thể gộp compare-and-publish trong một thao tác server-side; trong Redis Cluster, các keys của script phải thỏa hash-slot constraint.

### 18.2. Version floor có thể bị mất

Nếu floor là một Redis key có TTL ngắn hoặc bị eviction, nó có thể mất trước snapshot. Strict reader không được coi floor không tồn tại là floor 0 hợp lệ. Cần durable source/replay hoặc chuyển sang authoritative validation.

## 19. Multi-level cache: mỗi tầng phải giữ cùng contract

```mermaid
flowchart TD
    Q["Request + consistency requirement"] --> A["Authorization boundary"]
    A --> L1["Caffeine L1"]
    L1 --> V1{"Version + scope + hard age valid?"}
    V1 -->|Yes| R["Return permitted snapshot"]
    V1 -->|No / miss| L2["Redis L2"]
    L2 --> V2{"Version + scope + hard age valid?"}
    V2 -->|Yes| R
    V2 -->|No / miss| S["Authoritative source"]
    S --> P["Conditional publish L2/L1"]
    P --> R
```

Không phải hệ thống nào cũng kiểm tra authority ở mọi L1/L2 hit; cách kiểm chứng phải phù hợp contract. Nhưng nếu một tầng có thể bypass guard, toàn bộ đường đọc yếu nhất ở tầng đó.

### 19.1. TTL L1 ngắn hơn L2 không chứng minh freshness

Ví dụ L1 TTL 5 giây, L2 TTL 60 giây. L1 hết hạn rồi đọc L2 revision cũ; request vẫn stale dù L1 rất ngắn. TTL hai tầng quản lý retention khác nhau, không thay revision validation.

### 19.2. Invalidate L2 không xóa L1

Mỗi pod có Caffeine state riêng. Cần event delivery/reconciliation, local revision floor, hard freshness policy hoặc guard ở mỗi pod. Dashboard average không được che một pod bị mất event.

### 19.3. CDN/browser là một cache tier nữa

Nếu client nhận response từ CDN, Spring có thể không thấy request. Khi contract là dữ liệu người dùng thực nhận, cần edge cache-control, ETag, age/header inspection và synthetic probes. Không thể dùng mỗi Redis metric để tuyên bố end-to-end freshness.

### 19.4. Personalized/authorized response cần cache key và authorization đúng

Một public cache key dùng chung cho response phụ thuộc principal, tenant hoặc quyền có thể leak data. Key scoping và authorization boundary phải kiểm tra riêng; version mới không sửa được lỗi thiếu scope.

## 20. Stale-while-revalidate và stale-if-error: chỉ dùng khi hợp đồng cho phép

Các chiến lược này hữu ích để giữ availability:

- **Stale-while-revalidate:** trả bản stale trong khi refresh nền.
- **Stale-if-error:** khi nguồn lỗi, có thể trả bản cũ trong giới hạn.

Chúng có thể phù hợp catalog public, dashboard hoặc cấu hình có bounded-stale policy. Chúng **không phù hợp** cho dữ liệu mà nghiệp vụ cấm sử dụng bản đã biết cũ, trừ khi có một guard độc lập chứng minh candidate vẫn đạt contract.

### 20.1. Hard stale deadline không được kéo dài

Nếu `staleUntil` đã qua, refresh thất bại không cho phép reset mốc này chỉ để tiếp tục phục vụ. Một request mới phải đi qua degraded/error path được phê duyệt.

### 20.2. Phân biệt “stale được phép” và “known-bad”

Một candidate quá soft TTL nhưng chưa có revision mới hơn có thể được phục vụ theo policy; candidate revision 41 khi reader yêu cầu minRevision 42 là known-bad theo contract. Hai trạng thái cần metrics và quyết định riêng.

### 20.3. Không dùng fallback chung cho mọi endpoint

Một `CacheErrorHandler` toàn cục bỏ qua mọi lỗi Redis có thể biến timeout thành fallback stale ở checkout/ACL. Fallback phải được quyết định theo domain/operation, không phải theo một catch-all.

## 21. Query cache cũng phải kiểm chứng freshness của tập kết quả

Entity cache và query-result cache giữ hai loại thông tin khác nhau:

```text
Query: active products ordered by updatedAt
Cached query result IDs = [1, 2]
Product 3 changes DRAFT -> ACTIVE
Entity L2 for Product 3 is current
Cached query result still omits Product 3
```

Entity L2 có thể chứa entity mới nhất nhưng danh sách ID/order của query result vẫn cũ. Freshness cần xét membership, filter, sort, pagination và query dependencies.

### 21.1. Query-space invalidation

Với Hibernate query cache hoặc cache kết quả query tùy chỉnh, cần biết bảng/query spaces phụ thuộc. Native SQL hoặc writer bên ngoài ORM có thể không đi qua cùng invalidation path; kiểm thử những write paths thực tế.

### 21.2. Query có phụ thuộc thời gian

Query dùng `CURRENT_TIMESTAMP`, trạng thái promo hết hạn hoặc điều kiện dựa trên ngày có thể đổi kết quả dù không có DB write để phát event. Cần time-based validity/revalidation hoặc không cache query đó quá lâu.

### 21.3. Pagination cần ordering ổn định

Nếu `ORDER BY` không có tie-breaker ổn định, các page có thể khác nhau ngay cả khi dữ liệu không đổi. Đây là vấn đề semantics query, không thể sửa chỉ bằng tăng TTL hoặc flush cache.

## 22. Các tình huống bắt buộc freshness thường bị bỏ sót

| Tình huống | Vì sao cache dễ sai | Cơ chế bảo vệ |
| --- | --- | --- |
| Admin vừa sửa giá | Event chưa tới reader | Read-your-writes token/minRevision |
| Permission vừa revoke | Cached ALLOW vẫn còn TTL | Policy revision/lease và auth boundary |
| Promo vừa hết hạn | Không có DB write để invalidate | Business hard deadline |
| Replica lag | Loader vừa nạp nhưng snapshot cũ | Primary/replica watermark |
| Pod offline khi event phát | L1 bỏ lỡ event | Durable replay/reconcile + local guard |
| Redis failover | Floor/entry có thể lùi | Durable authority/revalidation |
| Late loader | Ghi cũ sau invalidation | Atomic conditional publish |
| CDN hit | App không thấy request | Edge validation/telemetry |
| Query result cache | Entity mới nhưng IDs/order cũ | Query-space/generation validation |
| Tenant/currency variant | Cache key thiếu scope | Canonical key + authorization |
| Negative cache | Timeout bị coi là NOT_FOUND | Phân biệt confirmed absence và unknown |
| Restore backup | Snapshot cũ quay lại | Reconcile revision/floor sau restore |

## 23. Khi không thể xác minh: unknown phải là một kết quả thật

Một lỗi thiết kế khác là ép mọi request thành `fresh` hoặc `stale` dù reference không truy cập được. Trong thực tế cần ít nhất:

```text
FRESH_VERIFIED
STALE_ALLOWED
STALE_REJECTED
VERSION_MISMATCH
UNKNOWN_REFERENCE
SOURCE_TIMEOUT
SERIALIZATION_ERROR
SCOPE_MISMATCH
BUSINESS_EXPIRED
```

`UNKNOWN_REFERENCE` không có nghĩa dữ liệu sai; nó có nghĩa hệ thống **không có đủ bằng chứng** để khẳng định candidate đạt freshness contract.

### 23.1. Fail-open hay fail-closed phụ thuộc hậu quả

- Public catalog có thể cho phép bounded stale nếu snapshot còn hard validity.
- Checkout/authorization không nên dùng một candidate đã biết sai hoặc không thể kiểm chứng khi contract yêu cầu strict.
- Báo cáo có thể trả snapshot kèm `asOf` rõ ràng.

Không dùng một global exception handler để chọn cùng một fallback cho mọi domain.

### 23.2. Unknown phải được quan sát

Nếu Redis floor mất, authority timeout hoặc verifier bị disable, dashboard phải tăng `verification_unknown_total`/`verification_error_total` và coverage giảm. Nếu không, việc mất khả năng kiểm chứng sẽ trông giống như cache tự nhiên hết mismatch.

### 23.3. Đừng giả vờ kiểm chứng bằng một nguồn không đủ mạnh

Nếu chỉ có event floor, gọi kết quả `meets_known_floor`; không gọi `authoritative_latest`. Nếu kiểm tra từ replica, label phải nói rõ reference là replica. Tên metric và API metadata phải phản ánh bằng chứng thực sự.

## 24. Thiết kế fallback có deadline và giới hạn tải nguồn

Khi cache candidate bị reject, hệ thống thường gọi source. Nếu hàng nghìn requests cùng thấy stale/miss, nguồn có thể bị quá tải.

```mermaid
flowchart TD
    A["Candidate miss/rejected"] --> B["Single-flight by key"]
    B --> C["Global source bulkhead + deadline"]
    C --> D{"Source load completes?"}
    D -->|Yes and version meets contract| E["Conditional publish + return"]
    D -->|No| F{"Domain allows bounded stale?"}
    F -->|Yes and candidate within hard bound| G["Return stale_allowed + record age"]
    F -->|No| H["Fail closed / bounded retry / error"]
```

### 24.1. Single-flight chỉ giảm trùng lặp cùng key

Single-flight giúp nhiều requests cùng key chia sẻ một source load. Nhưng nếu 50.000 distinct keys cùng miss sau đổi namespace, single-flight không giới hạn tổng QPS. Cần global/per-dependency bulkhead, queue limit, rate limit và load shedding.

### 24.2. Retry phải tính trong deadline tổng

Một request có deadline 500 ms không thể dùng Redis timeout 300 ms, retry thêm 300 ms rồi query DB 800 ms. Deadline con phải dùng remaining budget, có bounded attempts/backoff và cancellation/I/O timeout thực.

### 24.3. Không cache lỗi nguồn thành giá trị hợp lệ

Timeout/connection error không phải NOT_FOUND. Không publish null/default/empty object như một cached success trừ khi đó là domain result đã xác nhận. Negative caching cần TTL và invalidation contract riêng.

## 25. Đo lường: phát hiện, từ chối và thực sự phục vụ là ba việc khác nhau

Một request có thể kiểm tra nhiều candidate:

```text
GET L1 -> revision 40, floor 42 -> mismatch + reject
GET L2 -> revision 41, floor 42 -> mismatch + reject
Load authority -> revision 42
Return revision 42
```

Đây là hai mismatch candidate, hai lần reject và **không có stale response**. Nếu chỉ có một counter “stale count”, dashboard sẽ không phân biệt hệ thống phát hiện và chặn lỗi tốt hay đã phục vụ dữ liệu sai.

### 25.1. Metric theo đơn vị

```text
cache_version_check_total{tier,reference,outcome}
cache_version_mismatch_detected_total{tier,reason}
cache_version_mismatch_rejected_total{tier,reason}
cache_version_mismatch_served_total{domain}
cache_response_total{domain,result}
cache_verification_unknown_total{domain,reason}
cache_snapshot_age_seconds (histogram, served snapshots)
cache_invalidation_lag_seconds (histogram, applied events)
cache_oldest_pending_event_age_seconds (gauge)
```

Các tên trên là custom metrics minh họa. Tên, đơn vị và điểm tăng counter phải được thống nhất trong ứng dụng.

### 25.2. Mẫu số phải cùng đơn vị

- Candidate mismatch rate: mismatched checks / comparable checks.
- Rejection rate: rejected candidates / detected mismatches.
- Stale served rate: stale responses / eligible final responses.
- Verification coverage: verified responses / responses in scope.

Không lấy số candidate checks chia cho số responses rồi gọi đó là tỷ lệ request stale. Một request có thể check L1, L2 và source nhiều lần.

### 25.3. Unknown coverage là cảnh báo riêng

Nếu authority timeout, floor mất hoặc verifier ngừng chạy, mismatch count có thể giảm về 0. Điều đó không chứng minh cache tốt hơn. Theo dõi `verification_unknown_total`, attempts/successes, last successful verification và sample coverage.

### 25.4. Không dùng raw key làm metric label

Dùng labels bounded như `domain`, `tier`, `reference_type`, `outcome`, `region`. Không gắn SKU, tenant ID, user ID, Redis key hoặc token vào Prometheus labels; cardinality và privacy sẽ trở thành vấn đề vận hành.

## 26. Freshness SLI/SLO phải phản ánh hợp đồng nghiệp vụ

Ví dụ định nghĩa:

| Domain | SLI | Mục tiêu minh họa |
| --- | --- | --- |
| Catalog public | Response age nằm trong hard budget | 99,9% trong 60 giây |
| Giá preview | Response đáp ứng known revision floor và hiển thị data-as-of | 99,9% trong policy |
| Checkout | Không commit quote/price đã biết sai version | Zero known-bad commits |
| Permission | Không sử dụng stale ALLOW ngoài revocation contract | Zero forbidden stale ALLOW |
| Outbox | Event apply lag và oldest pending age | Theo budget của domain |

Các con số là ví dụ để thiết kế SLO, không phải cấu hình mặc định. Một lần cross-tenant leak hoặc commit giá sai có thể là incident dù tỷ lệ toàn hệ thống rất thấp.

### 26.1. Đừng gộp mọi domain thành “99,99% fresh”

Catalog có thể cho phép stale ngắn; checkout có thể yêu cầu quote có thẩm quyền; ACL có thể cần fail-closed. Một tỷ lệ trung bình có thể che một lỗi nghiêm trọng ở traffic ít.

### 26.2. Histogram invalidation lag cần pending age

Histogram chỉ chứa event đã apply. Nếu consumer dừng, không có mẫu mới và p99 có thể biến mất/đứng yên. Theo dõi oldest pending event age, backlog, consumer heartbeat và liveness.

### 26.3. Không đặt SLO latest nếu chỉ có known floor

Nếu evidence chỉ là event floor, SLI nên nói “đạt known floor”. Muốn cam kết latest cần reference authority với consistency level phù hợp hoặc một protocol đảm bảo write/read boundary.

## 27. Ví dụ PromQL để tránh dashboard gây hiểu nhầm

Giả sử exporter có counters:

```text
cache_version_check_total{domain,tier,reference,outcome}
cache_response_total{domain,result}
cache_verification_attempt_total{domain}
cache_verification_success_total{domain}
```

### 27.1. Candidate mismatch rate

```promql
sum(rate(cache_version_check_total{
  outcome="below_floor"
}[5m]))
/
clamp_min(
  sum(rate(cache_version_check_total{
    outcome=~"meets_floor|below_floor"
  }[5m])),
  1e-9
)
```

Đây là tỷ lệ trên **các check có floor comparable**, không phải response stale rate và không đo những revision mới chưa đến floor.

### 27.2. Stale response rate

```promql
sum(rate(cache_response_total{
  domain="checkout",result="stale_allowed"
}[5m]))
/
clamp_min(
  sum(rate(cache_response_total{
    domain="checkout",
    result=~"fresh|stale_allowed|unknown|error"
  }[5m])),
  1e-9
)
```

Phải thống nhất mẫu số là attempts hay successful responses. Nếu error được đưa vào mẫu số, panel đo một ý nghĩa khác với tỷ lệ stale trong các responses thành công.

### 27.3. Verification coverage

```promql
sum(rate(cache_verification_success_total[5m]))
/
clamp_min(
  sum(rate(cache_verification_attempt_total[5m])),
  1e-9
)
```

Đây là tỷ lệ verifier thành công trên attempts, không phải coverage trên tất cả responses. Muốn coverage theo response, cần một response-level metric cho biết request có được verify hay không.

## 28. Kiểm thử phải tái tạo được khoảng stale và race

Một test chỉ seed cache rồi GET hai lần không kiểm chứng mandatory freshness. Cần test những tình huống khiến reference mới hơn candidate.

### 28.1. Unit tests cho policy

Tối thiểu:

- Candidate cùng tenant/key/epoch và revision đạt minRevision;
- Candidate thấp hơn minRevision;
- Candidate khác epoch;
- Candidate sai tenant/variant/schema;
- Freshness deadline đã qua;
- Reference unknown/timeout;
- Known floor thấp hơn authoritative latest;
- Stale allowed chỉ trong domain và hard bound được phép.

Dùng fake `Clock` cho business time; không dùng `Thread.sleep` để kiểm tra policy logic.

### 28.2. Integration test event bị trễ

```text
1. Seed DB revision=41 and Redis/Caffeine revision=41.
2. Commit DB revision=42, hold outbox consumer.
3. Issue strict read requiring current/at-least-42.
4. Assert cached revision=41 is rejected or read waits/fails per contract.
5. Release consumer and apply event=42.
6. Assert next read can use revision=42.
```

Nếu test chỉ chờ event apply rồi mới GET, nó không kiểm tra cửa sổ stale cần được bảo vệ.

### 28.3. Test late loader bằng latch

```text
Loader A reads revision 41 and pauses before cache publish.
Writer commits revision 42 and advances floor.
Resume Loader A.
Assert publish of 41 is rejected atomically.
Assert final cache cannot regress below 42.
```

### 28.4. Test TOCTOU tại commit

```text
Checkout reads price revision=41.
Writer changes price and commits revision=42.
Checkout attempts to commit order with expected revision=41.
Expected:
  conditional DB write/transaction rejects stale revision;
  order is retried with valid quote or fails safely.
```

Test này chứng minh điều kiện tại **commit boundary**, không chỉ ở thời điểm cache read.

### 28.5. Test replica lag

Cho primary ở revision 42, replica giữ 41. Kiểm tra:

- Reference từ replica không được gắn nhãn authoritative latest;
- Strict read chờ/bypass replica hoặc trả bounded error;
- Không tạo envelope revision 42 với payload replica 41;
- Metrics ghi rõ reference source và unknown/lag outcome.

### 28.6. Test pod bỏ lỡ event

Pod B offline khi event revision 42 được phát. Khi reconnect, nó phải replay/reconcile hoặc không phục vụ stale theo strict policy. Redis Pub/Sub không tự replay message đã mất.

### 28.7. Test Redis failover/restore

Nếu floor có thể lùi sau failover hoặc restore snapshot, strict reader phải phát hiện reference không đáng tin và revalidate/fail-closed. Test standalone không chứng minh Sentinel/Cluster/replication behavior; dùng topology phù hợp nếu production có.

## 29. Ma trận lỗi và expected behavior

| Lỗi được tiêm | Dấu hiệu | Hành vi đúng với strict data |
| --- | --- | --- |
| Outbox consumer lag | Oldest pending age tăng | Known floor không được gọi là latest; verify hoặc reject |
| Redis timeout | Cache state unknown | Không biến thành NOT_FOUND |
| L1 pod missed event | Một pod có candidate cũ | Local guard/reconcile, không trả known-bad |
| Read replica lag | Replica revision thấp hơn primary | Không dùng làm authority nếu contract không cho |
| Stale loader | Publish revision cũ sau write | Atomic conditional publish reject |
| Redis floor eviction | Không còn reference | Unknown, revalidate hoặc fail-closed |
| CDN stale HIT | App không thấy request | Edge validation/telemetry |
| Promo deadline passed | Version không đổi nhưng business hết hạn | Reject theo hard expiry |
| Permission revoke | Cached ALLOW cũ | Authorization/policy guard reject |
| Verifier disabled | Mismatch count giảm | Coverage alert, không kết luận khỏe |

## 30. Runbook khi phát hiện dữ liệu bắt buộc mới không được bảo đảm

### 30.1. Xác định contract và phạm vi ảnh hưởng

1. Endpoint/domain nào tuyên bố strict freshness?
2. “Mới” được đo bằng revision, lease, source snapshot hay time budget?
3. Reference hiện tại là primary, replica, event floor hay chỉ TTL?
4. Có response known-bad đã phục vụ, hay candidate cũ đã bị reject?
5. Có cross-tenant, authorization, giá chốt hoặc inventory impact không?

### 30.2. Bảo vệ user trước

- Ngừng phục vụ known-bad candidate ở strict endpoints.
- Nếu authority không thể xác minh, fail-closed hoặc trả degraded/error theo contract.
- Với public display, chỉ stale fallback trong hard bound đã duyệt.
- Không reset `loadedAt`/`freshUntil` để che tuổi dữ liệu.
- Không flush toàn Redis nếu chưa tính source capacity và các namespace không-disposable.

### 30.3. Tìm nơi evidence bị mất

```text
source commit/revision
outbox oldest pending age and dispatcher health
broker delivery / consumer lag
revision floor epoch/value and persistence
Caffeine L1 state per pod
Redis L2 primary/replica/failover state
CDN/browser cache headers and edge logs
authoritative verifier success/coverage
```

### 30.4. Khôi phục và xác minh

1. Reconcile floor/event từ nguồn bền vững.
2. Chặn stale fill bằng conditional publish.
3. Bypass replica nếu chưa đạt watermark.
4. Đọc lại qua API thật với minRevision/authority requirement.
5. Kiểm tra response version, tenant, hard age và authorization.
6. Đo source QPS/p99 và giới hạn warm-up.
7. Chỉ đóng incident khi verification coverage trở lại và strict path có bằng chứng.

### 30.5. Bằng chứng hậu kiểm

Ghi revision đã commit, revision candidate/served, nguồn reference, thời gian event apply, số mismatch detected/rejected/served, coverage, request impact, quyết định fallback và regression test. Không dùng một ảnh dashboard xanh sau recovery làm bằng chứng duy nhất.

## 31. Những nhầm lẫn phổ biến

| Nhầm lẫn | Điều đúng hơn |
| --- | --- |
| “TTL còn hạn nghĩa là dữ liệu mới nhất.” | TTL chỉ điều khiển retention; write mới có thể đã commit |
| “Redis hit nghĩa là source chưa đổi.” | Hit chỉ nói key có entry |
| “Consumer đã nhận event nên mọi pod đã invalidated.” | Consumer ACK không chứng minh L1/CDN đã áp |
| “Outbox làm invalidation đồng bộ.” | Outbox bền hơn nhưng delivery vẫn bất đồng bộ |
| “Revision floor bằng latest.” | Floor là lower bound đã biết |
| “Floor không có nghĩa revision 0.” | Mất floor là unknown, không phải bằng chứng match |
| “Replica vừa query xong nên là latest.” | Replica có thể lag |
| “Đọc revision rồi đọc payload riêng vẫn an toàn.” | Hai reads có thể khác snapshot |
| “JPA `@Version` là commit timestamp.” | Version counter không tự là commit time |
| “loadedAt mới thì payload mới.” | Loader có thể đọc snapshot cũ |
| “Reset TTL sau migration làm data fresh.” | TTL mới không thay đổi source version |
| “Cache miss sau invalidation là an toàn.” | Late loader có thể ghi lại bản cũ |
| “GET floor rồi SET value là atomic.” | Hai roundtrips có race |
| “DEL Redis xóa Caffeine mọi pod.” | L1 là state riêng từng JVM |
| “Pub/Sub sẽ phát lại cho pod offline.” | Pub/Sub thường không durable replay |
| “Stale-while-revalidate phù hợp mọi endpoint.” | Chỉ dùng khi business cho phép stale |
| “Stale-if-error giữ availability nên luôn tốt.” | Có thể phục vụ known-bad data |
| “Checkout dùng cache price rồi commit ngay là đủ.” | Cần quote/transaction/version validation tại commit |
| “Revision check trước commit không thể bị TOCTOU.” | Writer khác có thể commit sau check |
| “ETag 304 chứng minh quyền vẫn còn.” | Authorization/variant phải kiểm tra riêng |
| “CDN hit có trong controller metrics.” | Edge có thể không gọi origin |
| “Entity L2 mới nghĩa query result mới.” | Query membership/order có lifecycle riêng |
| “Không có mismatch count nghĩa không có stale.” | Verifier có thể không chạy hoặc coverage mất |
| “Unknown có thể coi là fresh để giữ 200.” | Unknown là thiếu bằng chứng |
| “Một global CacheErrorHandler có thể fallback stale.” | Fallback phải theo domain/contract |
| “Single-flight giới hạn tổng source QPS.” | Nó chủ yếu gom requests cùng key |
| “TTL 1 giây loại bỏ mọi stale window.” | Vẫn có cửa sổ sau write và clock/replica issues |
| “Một lần kiểm tra latest bảo đảm latest đến lúc commit.” | Commit boundary cần transaction/conditional update |
| “Known-bad served rate thấp nên có thể bỏ qua.” | Một lần checkout/ACL sai có thể là incident |

## 32. Thực hành: thiết kế lại checkout đang dùng giá cache

### 32.1. Bối cảnh

Một service có:

```text
Spring Boot API
Caffeine L1, TTL 5 seconds
Redis L2, TTL 60 seconds
Pricing DB primary + asynchronous read replica
Outbox PriceChanged events
Checkout endpoint uses @Cacheable price loader
```

Hiện tại code trả cache hit ngay và method loader mới gọi repository. Yêu cầu nghiệp vụ: **không commit order theo giá đã biết sai revision; sau khi admin update giá và nhận revision N, request tiếp theo của admin phải đọc ít nhất N.**

### 32.2. Hãy xác định contract

1. `minRevision` từ writer response bảo đảm read-your-writes cho admin.
2. Checkout commit phải validate giá tại authoritative transaction boundary.
3. Catalog preview có thể dùng bounded stale nếu hard deadline còn hiệu lực.
4. Read replica không được dùng cho strict check nếu chưa đạt watermark.
5. Outbox chỉ hỗ trợ propagation; không thay read guard.

### 32.3. Kiến trúc mục tiêu

```mermaid
flowchart TD
    A["Admin update"] --> B["DB commit revision N"]
    B --> C["Return consistency token N"]
    B --> D["Transactional outbox"]
    D --> E["Advance floor + invalidate L1/L2"]
    U["Admin read with minRevision N"] --> F["Authorize + read cache candidate"]
    F --> G{"Candidate >= N and valid?"}
    G -->|Yes| H["Return verified for read-your-writes"]
    G -->|No| I["Read primary / wait for replica watermark"]
    I --> J["Conditional publish"]
    J --> H
    X["Checkout command"] --> K["Authoritative quote/transaction"]
    K --> L["Conditional commit using quote revision"]
```

### 32.4. Test cases cần viết

- Cache revision N-1, request minRevision N: reject cache.
- Outbox event N chưa đến: read-your-writes vẫn đạt qua token/authority.
- Replica giữ N-1: strict read không coi replica là latest.
- Loader N-1 pause, writer commit N, loader resume: publish N-1 bị reject.
- Checkout đọc quote N, writer commit N+1 trước order commit: conditional commit reject/requote.
- Redis timeout: không biến thành NOT_FOUND, checkout không chốt bằng stale.
- Pod B bỏ lỡ event: floor/reconcile hoặc minRevision guard vẫn bảo vệ.
- Admin A và tenant B cùng SKU: key/scope không trộn.
- Permission bị revoke khi Redis HIT: authorization vẫn chặn.

### 32.5. Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Read-your-writes | Request minRevision N không trả N-1 |
| Checkout correctness | Order commit kiểm tra quote/revision tại source boundary |
| Replica safety | Lagging replica không bị gắn nhãn authoritative |
| Stale-fill protection | Conditional publish không cho revision lùi |
| Event resilience | Duplicate/out-of-order/missed event không phá floor |
| Error semantics | Timeout/unknown khác NOT_FOUND |
| Authorization | Cache hit vẫn kiểm tra quyền |
| Observability | Detected/rejected/served/unknown và coverage tách riêng |
| Capacity | Source load bounded khi cache miss/reject đồng loạt |

## 33. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao TTL còn hạn không chứng minh cached value mới nhất?

**Câu 2.** Một entry mới nạp từ read replica 200 ms trước có thể stale không? Vì sao?

**Câu 3.** Phân biệt snapshot age, source commit age và invalidation lag.

**Câu 4.** “Fresh nhất” phải được định nghĩa theo những yếu tố nào?

**Câu 5.** Bounded staleness khác read-your-writes như thế nào?

**Câu 6.** Vì sao known revision floor không phải authoritative latest?

**Câu 7.** Event revision 43 đến trước revision 42. Consumer phải giữ floor nào?

**Câu 8.** Nếu Redis floor bị eviction, có thể mặc định floor=0 rồi tiếp tục không?

**Câu 9.** Vì sao `@Cacheable` có thể làm freshness check trong method body không chạy?

**Câu 10.** Tại sao authorization không nên chỉ nằm bên trong cached loader?

**Câu 11.** Outbox bảo đảm điều gì và không bảo đảm điều gì?

**Câu 12.** Vì sao Redis Pub/Sub không đủ để đảm bảo L1 của pod offline được invalidated?

**Câu 13.** Một query đọc revision từ primary rồi payload từ replica có thể tạo lỗi gì?

**Câu 14.** JPA `@Version` có tự là commit timestamp hoặc global sequence không?

**Câu 15.** Một revision check thành công rồi writer commit ngay sau đó. Đây là TOCTOU như thế nào?

**Câu 16.** Vì sao checkout phải kiểm tra quote/revision tại commit boundary?

**Câu 17.** ETag/304 có chứng minh user vẫn còn quyền đọc resource không?

**Câu 18.** Vì sao CDN freshness không thể chỉ quan sát bằng Spring controller metrics?

**Câu 19.** L1 TTL 5 giây và L2 TTL 60 giây có bảo đảm response không stale không?

**Câu 20.** Vì sao DEL Redis không tự xóa mọi Caffeine entries?

**Câu 21.** Một loader đọc revision 41 trước write 42 rồi SET sau invalidation. Cơ chế nào chặn stale fill?

**Câu 22.** Vì sao GET floor rồi SET value không phải conditional publish nguyên tử?

**Câu 23.** Stale-while-revalidate có phù hợp với checkout bắt buộc latest không?

**Câu 24.** Khi source timeout, có thể cache NOT_FOUND để giảm tải không?

**Câu 25.** Phân biệt mismatch detected, mismatch rejected và stale response served.

**Câu 26.** Nếu mismatch count về 0 cùng lúc verification coverage về 0, kết luận gì?

**Câu 27.** Vì sao histogram invalidation lag cần đi cùng oldest pending event age?

**Câu 28.** Một request check L1 và L2, cả hai mismatch nhưng DB trả mới. Có bao nhiêu stale responses?

**Câu 29.** Single-flight theo key có giới hạn tổng QPS khi hàng nghìn keys khác nhau cùng miss không?

**Câu 30.** Nếu policy lease hết hạn mà authority không liên lạc được, permission endpoint nên làm gì?

**Câu 31.** Entity L2 mới nhất nhưng query cache IDs cũ có thể làm danh sách kết quả sai không?

**Câu 32.** Vì sao một response có thể stale về business dù revision không đổi?

**Câu 33.** Có nên dùng một global exception handler để fallback cache cho mọi domain?

**Câu 34.** Khi nào cache có thể phục vụ preview nhưng command phải đọc nguồn?

**Câu 35.** Vì sao `loadedAt=now` khi migrate cache không làm payload mới?

**Câu 36.** Một lần known-bad checkout served có thể là incident dù tỷ lệ toàn hệ thấp không?

**Câu 37.** Test nào chứng minh TOCTOU được bảo vệ tại commit?

**Câu 38.** Tại sao test chỉ chờ event apply xong mới GET không kiểm chứng cửa sổ invalidation lag?

**Câu 39.** `UNKNOWN_REFERENCE` nên được ghi nhận như thế nào?

**Câu 40.** Một SLO “99,99% latest” có hợp lệ nếu chỉ dùng asynchronous event floor không?

### Đáp án gợi ý

1. Write mới có thể commit ngay sau khi cache được fill; TTL chỉ là retention.
2. Có; replica có thể chưa bắt kịp primary dù snapshot vừa nạp.
3. Snapshot age tính từ loadedAt; source commit age tính từ commit của snapshot; invalidation lag tính từ commit revision mới đến lúc cache áp update.
4. Nguồn authority, thời điểm/consistency boundary, logical scope, version/epoch và mức stale cho phép.
5. Bounded staleness cho phép chậm tối đa một khoảng; read-your-writes phải đạt ít nhất revision caller vừa ghi.
6. Floor chỉ là lower bound đã biết; event cao hơn có thể còn pending.
7. Giữ 43; không hạ floor về 42.
8. Không; floor mất là unknown, phải revalidate/reconcile hoặc fail-closed.
9. Cache interceptor có thể trả entry trước khi method body chạy.
10. Vì cache hit có thể bypass method body; quyền phải được kiểm tra ở boundary mỗi request.
11. Outbox gắn event record với DB commit trong transaction; delivery đến consumers vẫn bất đồng bộ.
12. Pub/Sub không lưu/replay event cho subscriber offline.
13. Envelope có thể gắn revision mới với payload cũ.
14. Không; `@Version` là version token/counter theo entity, không tự là commit timestamp hay global sequence.
15. Revision check chỉ hợp lệ tại điểm kiểm tra; write mới có thể xảy ra trước commit/response.
16. Để bảo đảm giao dịch commit không dùng giá/stock đã đổi sau lần đọc.
17. Không; authorization và scope/variant phải được kiểm tra riêng.
18. CDN HIT có thể trả response mà không gọi origin/controller.
19. Không; L1 miss có thể đọc L2 cũ.
20. Caffeine là state local theo JVM.
21. Atomic conditional publish/fencing theo epoch/revision/floor.
22. Writer có thể nâng floor giữa hai roundtrips.
23. Không nếu contract cấm stale; chỉ dùng khi bounded stale được phép.
24. Không; timeout là unknown, không phải confirmed absence.
25. Detected là tìm thấy candidate sai; rejected là không dùng candidate; served là response cuối cùng thực sự trả stale.
26. Không thể kết luận cache khỏe; hệ thống mất khả năng kiểm chứng.
27. Histogram chỉ có event đã apply; pending backlog không tạo sample.
28. Zero stale responses nếu source trả đúng và cuối cùng fresh.
29. Không; cần global/per-dependency bulkhead và rate limit.
30. Theo revocation/security contract, thường fail-closed hoặc trả degraded/error; không kéo dài ALLOW vô hạn.
31. Có; membership/order của query result vẫn cũ.
32. Promo/quote/business deadline có thể hết hạn dù data revision không đổi.
33. Không; fallback phải theo domain/operation contract.
34. Preview chấp nhận bounded stale, còn command cần authoritative quote/transaction validation.
35. Timestamp nạp không thay đổi thời điểm source commit hay version của payload.
36. Có; hậu quả nghiệp vụ có thể nghiêm trọng dù tỷ lệ nhỏ.
37. Điều phối writer commit giữa read và commit; assert conditional update rejects old revision.
38. Vì nó chỉ kiểm tra trạng thái sau khi event đã đến, bỏ qua khoảng event pending.
39. Ghi metric riêng, giảm verification coverage và áp policy theo domain; không tính là match.
40. Không; asynchronous floor không chứng minh latest nếu event có thể trễ.

## 34. Checklist trước khi tuyên bố một cache path bắt buộc fresh

### 34.1. Contract và authority

- [ ] Đã xác định domain có bounded staleness, read-your-writes, minRevision, monotonic read hay authoritative read.
- [ ] Định nghĩa rõ “latest” tại consistency boundary nào.
- [ ] Xác định source of truth và read consistency level; không mặc định replica là primary-equivalent.
- [ ] Revision có tenant/resource/variant/epoch scope rõ và payload metadata cùng snapshot.
- [ ] Business hard expiry được kiểm tra độc lập với Redis TTL.
- [ ] Với command/commit critical, freshness được xác minh tại commit boundary hoặc quote/lease contract tương đương.

### 34.2. Read path và cache tiers

- [ ] Freshness guard chạy trên mọi đường trả response, kể cả L1/L2 hit.
- [ ] Authorization nằm ở boundary không bị cache interceptor bỏ qua.
- [ ] Caffeine L1, Redis L2, HTTP/CDN và browser đều được xem xét nếu nằm trong response path.
- [ ] TTL chỉ được dùng trong đúng bounded-stale policy; không gọi TTL là proof of latest.
- [ ] Stale-while-revalidate/stale-if-error chỉ bật ở domain cho phép và có hard stale bound.
- [ ] Negative cache phân biệt confirmed NOT_FOUND với timeout/unknown.
- [ ] Key chứa đúng tenant, locale, currency, price list, resource variant và schema generation.

### 34.3. Version, event và concurrency

- [ ] Có minRevision/known floor/authoritative check phù hợp contract.
- [ ] Dashboard/API phân biệt known floor với authoritative latest.
- [ ] Outbox/event delivery có retry/replay/reconciliation, nhưng read path vẫn có guard khi event trễ.
- [ ] Duplicate/out-of-order events không làm revision floor giảm.
- [ ] Floor mất/lùi sau Redis failover/eviction được xử lý như unknown.
- [ ] Conditional publish nguyên tử chặn stale loader ghi đè version mới.
- [ ] Multi-pod L1 không phụ thuộc duy nhất Redis DEL hoặc best-effort Pub/Sub.
- [ ] Lease có authority, revoke semantics, deadline và clock assumptions rõ.
- [ ] TOCTOU giữa validate và commit được giải quyết ở transaction/conditional write.

### 34.4. Quan sát và vận hành

- [ ] Có counters riêng cho detected, rejected, served, unknown và final response outcomes.
- [ ] Verification coverage và last successful verification được đo.
- [ ] Snapshot age, invalidation lag, oldest pending event age và source/replica lag được tách riêng.
- [ ] SLO được định nghĩa theo domain và consequence, không chỉ một tỷ lệ cache hit.
- [ ] Không dùng raw SKU/tenant/user/cache key làm metric labels.
- [ ] Fallback có deadline, single-flight, global bulkhead, rate limit và source load shedding.
- [ ] Runbook phân biệt known-bad served với candidate cũ đã bị reject.
- [ ] Test có event delay, replica lag, missed pod event, late loader, failover và TOCTOU.
- [ ] Có test authorization sau cache HIT/revoke và tenant/variant isolation.
- [ ] Nếu không thể kiểm chứng, hệ thống trả unknown/degraded/error theo policy thay vì tự gắn fresh.

## 35. Kết luận: freshness bắt buộc cần bằng chứng, không chỉ cần cache

```mermaid
flowchart TD
    A["Request + freshness contract"] --> B["Authorize + scope"]
    B --> C["Read cache candidate"]
    C --> D["Check schema, epoch, revision, hard validity"]
    D --> E{"Evidence sufficient?"}
    E -->|Yes| F["Return only if contract is met"]
    E -->|No| G["Authoritative validation / minRevision wait"]
    G --> H{"Can meet contract within budget?"}
    H -->|Yes| I["Conditional publish and return"]
    H -->|No| J["Approved bounded stale or fail closed"]
    F --> K["Record final response outcome"]
    I --> K
    J --> K
```

Trong module **DATA_CACHING**, cache là công cụ giảm latency và tải nguồn. Nhưng khi một nghiệp vụ yêu cầu dữ liệu bắt buộc mới, hệ thống phải có **bằng chứng kiểm chứng được** rằng snapshot đang dùng đạt contract. TTL, Redis hit, event consumer ACK, `loadedAt` mới hay một revision floor bất đồng bộ đều chỉ cung cấp một phần thông tin.

Những nguyên tắc cần giữ:

1. **Định nghĩa freshness theo nghiệp vụ:** bounded staleness, read-your-writes, minRevision và authoritative read là những contract khác nhau.
2. **Xác minh tại read boundary:** guard phải chạy kể cả khi cache hit; authorization không nằm duy nhất trong cached loader.
3. **Dùng đúng authority:** replica, event floor và TTL không tự chứng minh latest primary.
4. **Bảo vệ commit boundary:** nếu dữ liệu dùng để chốt giao dịch, kiểm tra version/quote trong transaction hoặc conditional write, không chỉ trước đó ở cache.
5. **Chặn stale fill và missed invalidation:** dùng fencing/version-aware publish, durable replay/reconciliation và guard trên từng L1/L2.
6. **Không che giấu unknown:** thiếu reference là một kết quả riêng; không được tự đổi thành fresh để giữ HTTP 200.
7. **Đo response thực tế:** detected, rejected, stale served, verification coverage và business consequence phải được tách riêng.

**Kết luận cốt lõi:** Nếu dữ liệu bắt buộc mới mà hệ thống không có cơ chế kiểm chứng, cache hit chỉ chứng minh có bản sao, không chứng minh bản sao đó được phép sử dụng. Hãy chọn một freshness contract có thể kiểm tra, xác minh đúng nguồn và đúng thời điểm, bảo vệ cả read lẫn commit boundary, rồi đo những gì người dùng thực sự nhận. Nếu không đủ bằng chứng, hãy trả unknown hoặc degraded theo chính sách thay vì tuyên bố dữ liệu fresh.
