# Dùng phiên bản hoặc kiểm tra độ mới khi đọc tầng L1

> **Module:** DATA_CACHING · **Chương:** Cache nhiều tầng
>
> Trong hệ thống có **L1 Caffeine** tại từng JVM và **L2 Redis** dùng chung, request thường trả rất nhanh khi hit L1. Nhưng chính lợi thế này tạo một rủi ro: **L1 không cần hỏi Redis nên có thể trả giá trị đã cũ dù L2 hoặc database đã có phiên bản mới**. Bài học hướng dẫn sử dụng revision/version, kiểm tra độ mới trên đường đọc L1 và giới hạn thời gian tin tưởng bản sao, đồng thời đo đúng đánh đổi giữa độ trễ, tải nguồn, bộ nhớ và tính nhất quán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả rủi ro stale read khi **L1 cache hit bỏ qua L2** và những điều Redis `DEL`, TTL, replication không tự bảo đảm.
2. Phân biệt **data revision**, **cache key/schema version**, **epoch/generation** và **timestamp** khi đánh giá độ mới.
3. So sánh TTL cứng, invalidation push, **version check khi đọc L1**, versioned key và bypass cache cho thao tác cần nguồn hiện hành.
4. Thiết kế nguồn cung cấp revision đáng tin, xử lý event sau commit, tránh version regression và xác định phạm vi nhất quán thực sự đạt được.
5. Triển khai luồng đọc Java/Spring dùng Caffeine L1, Redis L2 và nguồn DB; hiểu chi phí của một Redis round trip trên mỗi L1 hit.
6. Nhận diện race giữa check revision và return, reader ghi lại bản cũ, lag replica, cache stampede và những failure mode khi version key mất.
7. Kiểm thử và theo dõi độ mới, read-your-writes, tải Redis/DB, hit rate theo tầng và p95/p99 để chọn chính sách hợp lý.

## 2. Vì sao một L1 hit có thể sai dù L2 đã được cập nhật?

Giả sử ứng dụng có ba pod; mỗi pod lưu một `ProductCard` trong Caffeine. Redis chứa bản sao L2, DB primary là nguồn có thẩm quyền:

~~~text
                       DB primary (revision 12)
                             ▲
                             |
                  Redis L2 (revision 12)
                     ▲        ▲
                     |        |
            Pod A Caffeine   Pod B Caffeine
             revision 11      revision 12
                  ▲                ▲
             Client A           Client B
~~~

Nếu Pod A có `revision=11` và xử lý `GET` bằng một Caffeine hit, nó **không hề chạm Redis**. Redis đang giữ revision 12 không giúp Pod A phát hiện rằng L1 cũ. Vì vậy:

- L2 cập nhật hoặc bị invalidate **không đồng nghĩa L1 của mọi pod đã thay đổi**.
- TTL của Redis **không giới hạn tuổi entry Caffeine** nếu L1 có TTL độc lập.
- L1 hit rate cao có thể đi cùng độ trễ thấp **và** dữ liệu stale nghiêm trọng.
- Sau khi nguồn commit, đường đọc của một pod có thể trả revision mới, pod khác còn trả revision cũ.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB Primary
    participant R as Redis L2
    participant A as Pod A L1
    participant B as Pod B L1
    participant U as Client
    Note over A,B: Ban đầu đều có rev 11
    W->>D: UPDATE -> COMMIT rev 12
    W->>R: DEL dataKey hoặc refresh rev 12
    R-->>W: ACK
    U->>A: GET product
    A-->>U: Hit L1, rev 11
    U->>B: GET product
    B-->>U: Có thể hit rev 12
    Note over A,R: Không có cơ chế đồng bộ L1 tự động
~~~

**Hai câu hỏi cần tách biệt:** (1) bản cache *được tạo từ phiên bản nào*? (2) phiên bản đó *có còn là bản được phép trả ở thời điểm đọc không*? Chỉ lưu revision cùng value trả lời được câu thứ nhất.

## 3. Những loại “phiên bản” không được dùng lẫn nhau

| Loại | Ví dụ | Dùng để làm gì? | Không tự chứng minh |
| --- | --- | --- | --- |
| **Source/data revision** | `productId=982, revision=42` | So sánh phiên bản **nghiệp vụ** của một aggregate/đối tượng | Revision hiện hành nếu chỉ nhìn con số trong cache |
| **Cache key version** | `product-card:v3:tenant:42:id:982` | Đổi namespace khi sửa cách tạo key/hợp đồng cache | DB đã có dữ liệu mới hay chưa |
| **Serialization/schema version** | `schemaVersion=2` trong DTO | Chọn cách đọc/ghi value và tương thích rolling deploy | Nội dung nghiệp vụ đã được cập nhật |
| **Epoch/generation** | `catalogEpoch=18` | Vô hiệu hóa một **nhóm** key khi thế hệ dữ liệu thay đổi | Key nào trong nhóm có payload mới nhất nếu epoch không được cập nhật đáng tin |
| **Source updatedAt** | `2026-12-05T02:10:00Z` | Thông tin thời điểm nguồn thay đổi, hỗ trợ audit | Đồng hồ giữa các hệ thống đã đồng bộ tuyệt đối hoặc bản cache đã stale |
| **ObservedAt/fetchedAt** | `10:02:03` | Giới hạn **tuổi từ lần quan sát nguồn** | Không có commit mới từ sau lần quan sát |

**Khuyến nghị về revision:** Với mỗi đối tượng, dùng revision được tăng/định nghĩa theo một quy tắc rõ ràng tại nguồn. Nếu revision là số tăng đơn điệu theo cùng aggregate, có thể so sánh `42 > 41`. Không so sánh revision của hai đối tượng khác nhau hoặc hai epoch không tương thích như một thứ tự toàn cục.

Nếu có thao tác DELETE rồi CREATE lại cùng ID, cần xử lý **thế hệ danh tính/tombstone**. Việc reset revision về 1 sau khi đã có revision 50 có thể khiến cache hoặc consumer hiểu nhầm value cũ “mới hơn”. Dùng epoch cho vòng đời ID, version tăng đúng phạm vi, hoặc quy ước không tái sử dụng ID tùy nghiệp vụ.

### Một value envelope dễ quan sát

~~~json
{
  "schemaVersion": 2,
  "tenantId": 42,
  "productId": 982,
  "dataRevision": 42,
  "sourceObservedAt": "2026-12-05T02:10:03Z",
  "displayName": "Sổ tay kỹ thuật",
  "displayPrice": "120000"
}
~~~

`dataRevision` là phần thông tin để so sánh; muốn kết luận value có thể trả, đường đọc **còn cần biết revision tối thiểu/hiện hành** từ nguồn metadata đáng tin hoặc một hợp đồng TTL/invalidation có giới hạn.

## 4. Các chiến lược điều khiển độ mới của L1

| Chiến lược | Khi L1 hit | Lợi ích | Giới hạn chính |
| --- | --- | --- | --- |
| **TTL cứng ở L1** | Trả nếu entry chưa hết hạn | Không cần Redis trên hit, rất nhanh | Có thể stale tới giới hạn TTL, và source/replica lag có thể kéo dài sai lệch |
| **Push invalidation** | Trả hit trừ khi đã nhận event invalidate | Hit local rẻ; chủ động giảm stale | Event chậm/mất, pod nghỉ khi event phát, race nạp lại bản cũ |
| **Pull version mỗi lần L1 hit** | GET current revision/epoch từ Redis/nguồn rồi so với L1 | Phát hiện mismatch ngay **khi metadata đã cập nhật** | Mỗi hit thêm network call; metadata lag/timeout vẫn là rủi ro |
| **Pull version theo chu kỳ/check interval** | Trong khoảng tin tưởng, trả L1; hết hạn thì kiểm tra phiên bản | Giảm chi phí Redis so với check mọi lần | Có thêm cửa sổ stale tối đa theo lịch check cộng độ trễ metadata |
| **Versioned key/epoch key** | Xác định current revision/epoch rồi truy cập L1 key chứa version | Bản cũ không thể ghi đè **cùng key** bản mới | Cần nguồn current version đáng tin; version cũ chiếm RAM nếu không cleanup |
| **Bypass L1/L2 cho đường quyết định** | Đọc/kiểm tra ngay tại nguồn có thẩm quyền | Phù hợp thao tác có consistency requirement mạnh | Tăng chi phí đọc; giao dịch/conditional update vẫn cần xử lý cạnh tranh |

Không có chiến lược nào tốt nhất cho mọi API. Thẻ sản phẩm hiển thị có thể cho phép stale vài chục giây; quyền truy cập bị thu hồi hoặc tồn kho dùng để xác nhận giao dịch thường cần một đường kiểm tra tại nguồn phù hợp, thay vì tin một L1 hit.

### Một cảnh báo về “check khi đọc”

**L1 revision = Redis current revision** chỉ chứng minh **hai nơi đồng ý về một giá trị phiên bản**. Nó **không chứng minh** phiên bản ở Redis mới nhất so với DB primary. Nếu outbox chậm hoặc metadata Redis chưa cập nhật, L1 revision 41 có thể khớp Redis revision 41 trong khi DB đã commit revision 42.

Vì vậy phiên bản dùng để kiểm tra phải đi kèm hợp đồng cập nhật metadata và cách xử lý lỗi. Nếu yêu cầu thật sự là thấy mọi commit ngay lập tức trên mọi request, một GET Redis ngoài transaction DB không tạo ra bảo đảm đó.

## 5. Vòng đời đọc L1 với revision check

Luồng có kiểm soát:

1. Xác thực và kiểm tra quyền; chuẩn hóa key đầy đủ tenant, locale, projection và schema.
2. Lấy L1 entry (nếu có) cùng source revision và metadata quan sát.
3. Theo chính sách, **kiểm tra current revision** từ metadata store phù hợp.
4. Nếu metadata **đáng tin**, revision khớp và entry chưa quá hard age: trả L1.
5. Nếu mismatch, xóa/bỏ qua L1 cũ; tra L2 với kiểm tra revision.
6. Nếu L2 không tồn tại hoặc không đạt điều kiện, đọc nguồn có thẩm quyền, tạo DTO đúng phiên bản, ghi cache an toàn.
7. Nếu metadata không khả dụng, **không tự coi là khớp**. Chọn fallback theo hợp đồng độ mới: đọc nguồn, cho phép stale có giới hạn, hoặc trả lỗi.

~~~mermaid
flowchart TD
    A["Auth + chuẩn hóa key"] --> B["GET Caffeine L1"]
    B --> C{"Có L1 entry?"}
    C -->|Có| D["Kiểm tra revision/epoch theo policy"]
    D --> E{"Metadata đáng tin, revision khớp, hard age đạt?"}
    E -->|Có| F["Return L1"]
    E -->|Không| G["Bỏ qua hoặc evict L1 cũ"]
    C -->|Không| G
    G --> H["GET Redis L2"]
    H --> I{"L2 hợp lệ với revision yêu cầu?"}
    I -->|Có| J["Populate L1 đúng version"]
    I -->|Không| K["Đọc nguồn đủ mới + single-flight"]
    K --> L["Ghi L2 và L1 có guard"]
    L --> M["Return kết quả hợp lệ"]
    J --> M
~~~

Sơ đồ mô tả hướng thiết kế; với lỗi metadata, nhánh fallback **phải được hiện thực riêng** theo ngân sách stale. Đừng âm thầm đi từ “không lấy được revision” đến “chấp nhận value cũ” ở các API yêu cầu đọc mới.

## 6. Revision dùng để kiểm tra phải đến từ đâu?

Một thiết kế nguy hiểm là lấy revision từ chính L1 value và so sánh value với nó; phép kiểm tra đó luôn đúng nhưng không phát hiện dữ liệu mới ở nguồn. Cần xác định **nguồn tham chiếu độc lập**:

| Nơi giữ revision tham chiếu | Ưu điểm | Rủi ro/độ trễ |
| --- | --- | --- |
| **DB primary** | Gần nguồn có thẩm quyền nhất | Mỗi L1 hit phải gọi DB; transaction/isolation vẫn quyết định trạng thái quan sát |
| **Read replica** | Giảm tải primary | Có lag; version có thể chưa theo kịp commit |
| **Redis current-revision key** được duy trì từ commit | Lệnh GET nhẹ hơn đọc full DB; chia sẻ cho nhiều pod | Event sau commit có thể chậm/mất, Redis key có thể bị eviction/expire, failover có thể làm mất cập nhật |
| **Pub/Sub invalidation + L1 epoch** | L1 hit hoàn toàn local; chi phí thấp | Subscriber mất kết nối có thể bỏ lỡ message; cần replay/reconciliation và hard expiry |
| **Kafka/CDC/outbox offset hay epoch** | Có lịch sử và cơ chế phục hồi nếu thiết kế phù hợp | Consumer lag, ordering, trạng thái áp dụng tại từng pod và chi phí vận hành |
| **Revision token từ client/session** | Hỗ trợ read-your-writes nếu token được ký/xác thực và có ràng buộc | Client chỉ biết một số commit; không tự biết commit từ người khác |

Trong bài này, gọi `knownRevision` là **revision tối thiểu đã được nguồn tin cậy công bố cho reader**. Nó không nhất thiết là revision mới nhất tại DB nếu sự kiện chưa lan tới Redis. Nếu revision tăng đơn điệu theo đối tượng và không có reset:

~~~text
cached.dataRevision < knownRevision  => cache chắc chắn đã cũ theo metadata
cached.dataRevision = knownRevision  => cache khớp mốc đã biết
cached.dataRevision > knownRevision  => cache có thể đã lấy bản mới hơn feed
                                     (cần xác minh provenance/nguồn đọc)
~~~

Nếu `knownRevision` là **mốc tối thiểu đã biết** thay vì current revision tuyệt đối, so sánh an toàn trong phạm vi giả định có thể là `cachedRevision >= knownRevision`. Nếu metadata công bố **phiên bản hiện hành chính xác** với semantics phù hợp, có thể yêu cầu equality. Không áp dụng so sánh số cho version không có thứ tự, epoch khác hoặc aggregate khác.

### Điều kiện cho một version feed đáng tin

- **Cập nhật sau DB commit**, không công bố revision của transaction sẽ rollback.
- **Không đi lùi** khi event revision 42 đến trước event 41. Update kiểu “lấy max”/CAS nguyên tử theo key nếu revision thuộc cùng lineage.
- **Không mất ý định cập nhật** khi service crash: outbox/CDC có retry và quan sát backlog là lựa chọn cần cân nhắc.
- **Không hiểu key vắng là revision 0** rồi chấp nhận mọi L1 value. Key có thể bị evict, xóa nhầm hoặc mất khi Redis failover.
- **Có quy tắc cho DELETE, tombstone, tái sử dụng ID, migration và reset revision**.
- **Có phạm vi độc lập theo tenant/aggregate** và không nhầm source revision với schema/key version.

Nếu các giả định này không thể bảo đảm, hãy mô tả version feed là tín hiệu tối ưu hóa với **độ trễ hội tụ**, không tuyên bố nó chứng minh linearizable reads.

## 7. Luồng ghi: DB commit, cập nhật version feed rồi hội tụ L1

Một kiến trúc điển hình là nguồn DB + transactional outbox:

~~~mermaid
sequenceDiagram
    participant W as Write API
    participant D as DB Primary
    participant O as Outbox worker
    participant R as Redis revision feed + L2
    participant L as Caffeine L1
    W->>D: BEGIN; UPDATE rev 42; INSERT outbox; COMMIT
    D-->>W: Commit OK
    Note over D,R: Cửa sổ metadata có thể còn rev 41
    O->>D: Đọc event rev 42 đã commit
    D-->>O: ProductChanged rev 42
    O->>R: Advance minRevision to 42 (không đi lùi)
    O->>R: Invalidate L2 snapshot cũ
    O-->>L: Publish invalidation hint (nếu có)
    Note over R,L: Request check rev sẽ phát hiện L1 rev 41
~~~

**Ghi nguồn và ghi Redis không có transaction chung**. Outbox đưa ý định xử lý event vào cùng transaction DB nhưng Redis vẫn được cập nhật sau commit. Nếu worker chậm, L1 có thể khớp Redis revision cũ dù DB đã có bản mới; TTL cứng và monitoring đặt một giới hạn bổ sung khi phù hợp.

### 7.1. Thứ tự cập nhật version và L2

Nếu worker ghi revision mới vào Redis nhưng chưa xóa L2 old value, reader thấy mismatch và đi L2; nếu **không kiểm tra revision của L2**, nó có thể nạp bản cũ vào L1 trở lại. Vì thế reader cần so sánh **ở cả L1 và L2** trước khi dùng value.

Nếu worker xóa L2 trước rồi cập nhật version, một reader có thể đọc L2 miss, nạp bản cũ từ replica lag và ghi L2 ngay trước khi version mới đến. Metadata sau đó phải giúp nhận diện và loại snapshot cũ.

Không có thứ tự hai lệnh Redis độc lập nào tự biến DB, metadata, L2 và các L1 thành **một giao dịch phân tán**. Có thể dùng Redis Lua/transaction để phối hợp trạng thái **trong Redis** khi phù hợp, nhưng vẫn cần xử lý gap với DB và thứ tự giữa load/commit.

### 7.2. Chống event cũ ghi đè version mới

Ví dụ cùng một product:

~~~text
Event E42 -> Redis knownRevision = 42
Event E41 đến muộn

Sai: SET knownRevision = 41
Đúng theo revision đơn điệu: giữ max(42, 41) = 42
~~~

Nếu cần update chỉ khi giá trị mới lớn hơn, thao tác read-compare-write phải **nguyên tử** (ví dụ script Redis, thay vì hai lệnh GET/SET giữa những worker cạnh tranh). Cũng cần xác định semantic version khi DELETE/CREATE lại; **max numeric** không đủ nếu revision bị reset.

Version feed có thể cần cơ chế tombstone hoặc retention riêng. Nếu `minRevision` bị eviction/expire, reader phải coi metadata **không xác định** và sử dụng fallback đã định nghĩa, không coi cache cũ là hợp lệ vì không tìm thấy version.

## 8. Đánh đổi của việc check version trên mỗi L1 hit

L1 Caffeine hữu ích vì tra cứu trong RAM của JVM. Nếu trước khi trả mọi hit đều gọi Redis `GET knownRevision`, đường đọc không còn hoàn toàn local:

~~~text
Không version check:
    request -> Caffeine L1 hit -> return

Check mỗi hit:
    request -> Caffeine L1 hit -> network Redis GET revision
            -> compare -> return
~~~

| Phương án | Chi phí trên L1 hit | Độ mới kỳ vọng khi metadata đã theo kịp |
| --- | --- | --- |
| TTL-only | Tra RAM local | Bản cũ có thể tồn tại tới hard TTL |
| Push invalidation đáng tin trong phạm vi đã định | Tra RAM local + xử lý event nền | Hội tụ theo độ trễ event, vẫn cần khôi phục event bị mất |
| Check Redis trên mỗi hit | Ít nhất một round trip Redis | Phát hiện mismatch khi Redis có version mới |
| Check Redis mỗi 5 giây / mỗi K request | Phần lớn là RAM local, định kỳ gọi Redis | Có cửa sổ chưa kiểm tra sau metadata thay đổi |
| Lấy version từ request/session token | Có thể tra RAM nếu token đã có và đáng tin | Chỉ biết những revision mà token đại diện |
| Bypass cache | Tăng chi phí nguồn | Phụ thuộc transaction và consistency của nguồn được chọn |

**Điểm tối ưu hóa cần đo:** Nếu 95% request hit L1, việc GET Redis revision ở **mọi request** có thể làm Redis xử lý gần bằng toàn bộ lưu lượng API, dù số DB reads giảm. Nó tăng network dependency, p99 và khả năng lỗi khi Redis outage. Trong trường hợp mục tiêu chính là giảm độ trễ dưới mili giây, cần cân nhắc **push invalidation + periodic validation/hard TTL** thay vì pull revision mỗi lần.

### 8.1. Ví dụ ước lượng tải check

Giả sử API 10.000 request/giây, L1 hit rate 90%:

~~~text
L1 hit mỗi giây = 10.000 × 90% = 9.000

Check Redis revision trên mọi L1 hit:
    ít nhất ~9.000 GET revision/giây chỉ cho L1 hits

Nếu kiểm tra một lần/5 giây cho mỗi key đang hot:
    số GET revision phụ thuộc số key hoạt động và cách coalesce check,
    KHÔNG thể suy trực tiếp chỉ từ RPS tổng.
~~~

Các giá trị minh họa chưa tính L1 miss, L2 GET, retry, pooling, replication hay những request nạp metadata song song. Kiểm tra theo thời gian giảm tải đáng kể khi nhiều request cùng hot key, nhưng nếu có hàng triệu key ít lặp, metadata cache có thể vẫn tốn RAM và tạo nhiều lookup.

### 8.2. Cửa sổ stale khi check theo chu kỳ

Giả sử mỗi L1 key chỉ kiểm tra metadata tối đa mỗi 5 giây, metadata feed hội tụ trong tối đa 4 giây **nếu hệ thống thực sự có cận đó**, và không xảy ra race khác. Trong tình huống xấu, request có thể tiếp tục nhận bản cũ trong khoảng:

~~~text
knownRevision propagation lag (4s)
+ L1 revalidation interval (5s)
≈ 9 giây kể từ commit, trước khi xét race/clock skew/replica
~~~

Đây chỉ là **mô hình ngân sách có điều kiện**, không phải bằng chứng một hard bound. Nếu outbox event mất, worker treo hoặc check đi tới Redis replica lag, metadata propagation **không còn cận 4 giây**. Nếu L1 đã nạp bản cũ ngay sau check, hard TTL tính từ lúc nạp cũng phải được kiểm tra; có thể cần reconciliation và age bound ở các tầng.

## 9. Ví dụ Java: kiểm tra revision trước khi trả L1

Ví dụ tiếp theo minh họa **read path** cho thẻ sản phẩm đã được phép cache. Giả định:

- DB primary là nguồn có thẩm quyền; mọi `ProductCard` lấy từ nguồn có `dataRevision` tăng đơn điệu trong vòng đời aggregate.
- Một **Redis version feed** được duy trì bởi outbox sau commit, cho biết `minRevision` đã biết của từng product.
- L1 dùng Caffeine; L2 dùng Redis và lưu DTO kèm revision và thời điểm quan sát.
- Khi **không thể tin metadata**, ví dụ mất Redis hoặc key revision không tồn tại, đường đọc này **bypass cache và đọc primary**. Đây là chính sách nghiêng về độ mới, không phải lựa chọn chung cho mọi sản phẩm.

### 9.1. Kiểu dữ liệu và hợp đồng phụ thuộc

~~~java
// ProductKey.java
public record ProductKey(long tenantId, long productId) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long dataRevision,
        String title) {}

// CachedCard.java
import java.time.Instant;
public record CachedCard(ProductCard card, Instant sourceObservedAt) {}
~~~

Trong Java, các `public` type trên phải đặt ở file riêng có cùng tên; đây là ba trích đoạn minh họa. Những interface sau tách việc đọc revision, Redis L2 và DB:

~~~java
// Dependency contracts; ứng dụng phải hiện thực và cấu hình thật.
interface RevisionFeed {
    java.util.OptionalLong minRevision(ProductKey key);
}

interface L2CardStore {
    java.util.Optional<CachedCard> find(ProductKey key);

    // Chỉ ghi nếu không làm hạ revision đã công bố trong Redis.
    // Phải thực hiện kiểm tra/ghi atomically nếu cần tính chất này.
    void putIfRevisionAllowed(ProductKey key, CachedCard candidate);
}

interface ProductSource {
    ProductCard loadFromPrimary(ProductKey key);
}
~~~

`L2CardStore.putIfRevisionAllowed` là **hợp đồng mong muốn**, không phải phương thức sẵn có của `RedisCacheManager`. Một implementation Redis phải định nghĩa rõ nguồn revision/fencing và xử lý atomic update trong Redis nếu tuyên bố tránh ghi ngược. Nó **không tự atomically đồng bộ với DB primary**.

### 9.2. Service kiểm tra version cho cả hai tầng

~~~java
// VersionAwareProductReader.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.OptionalLong;

public final class VersionAwareProductReader {
    private static final Duration MAX_L1_AGE =
            Duration.ofSeconds(30);

    private final Cache<ProductKey, CachedCard> l1 =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(MAX_L1_AGE)
                    .recordStats()
                    .build();

    private final RevisionFeed revisions;
    private final L2CardStore l2;
    private final ProductSource source;
    private final Clock clock;

    public VersionAwareProductReader(
            RevisionFeed revisions,
            L2CardStore l2,
            ProductSource source,
            Clock clock) {
        this.revisions = revisions;
        this.l2 = l2;
        this.source = source;
        this.clock = clock;
    }

    public ProductCard read(ProductKey key) {
        // Đã xác thực principal, kiểm tra tenant và quyền ở boundary.
        // minRevision() có thể ném lỗi nếu Redis không sẵn sàng.
        OptionalLong required = revisions.minRevision(key);
        if (required.isEmpty()) {
            return source.loadFromPrimary(key); // Không tin L1/L2.
        }

        long minRevision = required.getAsLong();
        CachedCard local = l1.getIfPresent(key);
        if (isUsable(local, key, minRevision)) {
            return local.card();
        }

        l1.invalidate(key);
        Optional<CachedCard> remote = l2.find(key);
        if (remote.isPresent()
                && isUsable(remote.get(), key, minRevision)) {
            l1.put(key, remote.get());
            return remote.get().card();
        }

        ProductCard fresh = source.loadFromPrimary(key);
        if (fresh.dataRevision() < minRevision) {
            // Primary/route có vấn đề hoặc feed không cùng lineage.
            throw new IllegalStateException("Source behind known revision");
        }

        CachedCard candidate = new CachedCard(fresh, clock.instant());
        // Kiểm tra lại để giảm khả năng công bố từ một flight đã cũ.
        OptionalLong afterLoad = revisions.minRevision(key);
        if (afterLoad.isPresent()
                && fresh.dataRevision() >= afterLoad.getAsLong()) {
            l2.putIfRevisionAllowed(key, candidate);
            l1.put(key, candidate);
        }
        return fresh; // Snapshot primary tại thời điểm load.
    }

    private boolean isUsable(
            CachedCard entry, ProductKey key, long minRevision) {
        if (entry == null) return false;
        ProductCard card = entry.card();
        if (card.tenantId() != key.tenantId()
                || card.productId() != key.productId()) return false;
        if (card.dataRevision() < minRevision) return false;
        Instant hardExpiry = entry.sourceObservedAt()
                .plus(MAX_L1_AGE);
        return !clock.instant().isAfter(hardExpiry);
    }
}
~~~

Đây là **ví dụ thiết kế có giới hạn**, không phải một bản triển khai được chứng nhận linearizable. Điều kiện `>= minRevision` giả định revision đơn điệu và feed là **mốc tối thiểu đã biết**; nếu feed công bố current revision **chính xác** thì cần chính sách kiểm tra khác. Ví dụ cũng chưa biểu diễn `NotFound`/DELETE/tombstone, timeout, serializer, Redis exception handling, metrics, version update atomicity và sự kiện invalidation đa node; những thành phần đó phải được thiết kế khi đưa vào hệ thống thật.

Đặc biệt, kiểm tra lần hai **vẫn có một khoảng hở** giữa `afterLoad` và `l1.put`. Một writer có thể commit ngay sau khi kiểm tra và trước khi cache được ghi. Muốn không ghi bản cũ trái hợp đồng cần **revision fence/epoch, protocol đồng bộ phù hợp hoặc source-only** cho đường quyết định. Không quảng bá mẫu code này như bảo đảm “không bao giờ stale”.

### 9.3. Redis version feed tối thiểu bằng StringRedisTemplate

~~~java
// RedisRevisionFeed.java
import java.util.OptionalLong;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisRevisionFeed implements RevisionFeed {
    private final StringRedisTemplate redis;

    public RedisRevisionFeed(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public OptionalLong minRevision(ProductKey key) {
        String redisKey = "meta:product:minrev:tenant:"
                + key.tenantId() + ":id:" + key.productId();
        String value = redis.opsForValue().get(redisKey);
        if (value == null) return OptionalLong.empty();
        return OptionalLong.of(Long.parseLong(value));
    }
}
~~~

`OptionalLong.empty()` có nghĩa **không có metadata**, không có nghĩa revision là 0. Redis lỗi kết nối sẽ ném exception theo client/framework; tại service boundary phải quyết định **fail closed**, đọc primary hoặc stale có giới hạn nếu được phép. Không nên bắt tất cả exception và trả `OptionalLong.of(0)`, vì làm L1 cũ đột ngột được xem là hợp lệ.

**Lưu ý availability:** Ví dụ kiểm tra Redis metadata trên mỗi request (kể cả khi L1 miss), phù hợp để minh họa correctness theo version feed nhưng có thể quá đắt. Các chính sách giảm tần suất check, push invalidate hoặc key version dưới đây cần được đo trước khi chọn.

## 10. Dùng versioned key để tách thế hệ dữ liệu trong L1

Thay vì giữ một key `product:982` và so sánh revision của value, có thể đưa revision vào cache key:

~~~text
L1:
  product-card:v3:tenant:42:id:982:rev:41 -> ProductCard(rev=41)
  product-card:v3:tenant:42:id:982:rev:42 -> ProductCard(rev=42)

Metadata current revision:
  meta:product:tenant:42:id:982 -> 42
~~~

Đường đọc:

1. Xác định `requiredRevision` từ nguồn phiên bản đáng tin theo hợp đồng.
2. Tạo key chứa revision đó.
3. Nếu L1 có entry của revision đó, trả value sau khi xác minh scope/hard age.
4. Nếu miss, hỏi L2 hoặc nguồn, **chỉ cache với key revision phù hợp nội dung**.
5. Hết TTL/evict các key revision cũ; không để chúng tích lũy vô hạn.

Ưu điểm lớn: leader đang nạp revision 41 **không thể ghi đè entry của revision 42 nếu chúng dùng hai key khác nhau**. Tuy vậy, nếu reader còn dùng `requiredRevision=41` vì metadata chậm, nó vẫn có thể tiếp tục đọc bản 41. Versioned key giải quyết **đè key sai phiên bản**, không tự bảo đảm feed current revision mới ngay.

### 10.1. Spring Cache với tham số revision tường minh

Mẫu sau dùng một bean đọc current version và một bean cache value theo version. Mã trình bày giản lược để làm rõ việc **revision phải là một phần của cache key**.

~~~java
// RevisionScopedCardLoader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class RevisionScopedCardLoader {
    private final ProductSource source;

    public RevisionScopedCardLoader(ProductSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "cardsByRevision",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':rev:' + #p1",
        sync = true
    )
    public ProductCard load(ProductKey key, long requiredRevision) {
        ProductCard fromPrimary = source.loadFromPrimary(key);
        if (fromPrimary.dataRevision() != requiredRevision) {
            // Không gắn snapshot revision khác vào cache key đã chọn.
            throw new IllegalStateException("Revision changed; retry routing");
        }
        return fromPrimary;
    }
}
~~~

~~~java
// ProductCardFacade.java
import org.springframework.stereotype.Service;

@Service
public class ProductCardFacade {
    private final RevisionFeed revisions;
    private final RevisionScopedCardLoader loader;
    private final ProductSource source;

    public ProductCardFacade(
            RevisionFeed revisions,
            RevisionScopedCardLoader loader,
            ProductSource source) {
        this.revisions = revisions;
        this.loader = loader;
        this.source = source;
    }

    public ProductCard read(ProductKey key) {
        var version = revisions.minRevision(key);
        if (version.isEmpty()) return source.loadFromPrimary(key);
        return loader.load(key, version.getAsLong());
    }
}
~~~

Điểm kỹ thuật: `loader.load(...)` được gọi **từ bean khác qua Spring proxy**, vì self-invocation thường bỏ qua `@Cacheable` trong chế độ proxy. Cần `@EnableCaching`, cấu hình `CacheManager` bằng Caffeine nếu mục tiêu là L1 và cấu hình timeout/TTL/maximumSize. `sync=true` có thể giảm nạp trùng cùng key **trong phạm vi provider hỗ trợ**, không tạo distributed single-flight cho nhiều JVM.

**Đánh đổi của ví dụ:** Nếu version feed chưa theo kịp DB, `requiredRevision=41` nhưng primary đã là 42, method sẽ ném lỗi. Ứng dụng production cần chính sách retry hữu hạn, đọc và cập nhật revision đáng tin hoặc bypass cache để trả snapshot primary; không retry vô hạn. Ngay cả khi method đang lưu key rev 42, một event làm key rev 41 hết giá trị vẫn cần cơ chế TTL/eviction để thu hồi bộ nhớ.

### 10.2. Khi nào dùng epoch thay vì revision từng ID?

Nếu cập nhật một bộ catalog ảnh hưởng **hàng nghìn key dẫn xuất**, việc xóa từng key có thể tốn kém và dễ bỏ sót. Một lựa chọn là **epoch theo tenant/nhóm truy vấn**:

~~~text
meta:catalog-epoch:tenant:42           = 19
L1 key: catalog-card:v3:tenant:42:epoch:19:product:982
L1 key: catalog-search:v3:tenant:42:epoch:19:filter:{digest}
~~~

Khi dữ liệu nguồn có thay đổi thuộc phạm vi catalog, tăng epoch đáng tin; request về sau dùng key theo epoch mới. Điều này giúp cắt tập cache cũ theo **thế hệ**, nhưng có chi phí:

- Một thay đổi nhỏ có thể làm miss toàn bộ cache trong cùng epoch, gây tải nguồn/cold start.
- Các key epoch cũ vẫn chiếm RAM cho đến khi TTL/eviction dọn.
- Reader phải biết epoch mới; feed epoch chậm vẫn cho phép reader dùng epoch cũ.
- Nếu epoch chỉ được lưu ở Redis và bị mất, không được khởi tạo lại từ 0 rồi trùng key với thế hệ cũ chưa hết hạn.
- Scope của epoch cần phù hợp tenant, locale, loại view hoặc nhóm dependency; không bump epoch toàn hệ thống cho một cập nhật nhỏ nếu không cần.

Chỉ nên dùng epoch lớn khi chi phí invalidation nhiều key thực sự là nút thắt, và đã tính tải nguồn sau khi đổi thế hệ.

## 11. Thời điểm kiểm tra revision vẫn có race

Một lần check revision không biến GET cache thành transaction với DB.

### 11.1. Writer commit giữa lúc check và trả kết quả

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant V as Redis revision feed
    participant L as Caffeine L1
    participant W as Writer
    participant D as DB Primary
    R->>V: GET minRevision
    V-->>R: 41
    R->>L: GET card
    L-->>R: rev 41
    W->>D: COMMIT revision 42
    R-->>R: Revision khớp mốc 41 đã đọc
    R-->>R: Return card revision 41
    Note over R,D: Bản cũ có thể được trả sau commit 42
~~~

Đây là **time-of-check-to-time-of-use race**. Kể cả khi metadata Redis cập nhật ngay sau commit, reader đã lấy mốc 41 trước đó. Một retry check sau khi chuẩn bị trả cũng chỉ dời điểm xảy ra race; không biến thao tác đọc ở các hệ thống độc lập thành một snapshot nguyên tử.

Nếu API chỉ yêu cầu *bounded staleness*, có thể quản lý bằng cận lan truyền metadata, revalidation interval và hard expiry; kiểm thử với barrier. Nếu nghiệp vụ yêu cầu một quyết định dựa trên trạng thái hiện hành **tại thời điểm commit của giao dịch**, phải kiểm tra điều kiện trong transaction/conditional update ở nguồn, không quyết định từ L1 snapshot.

### 11.2. Reader cũ ghi lại L1/L2 sau writer invalidate

~~~mermaid
sequenceDiagram
    participant R as Reader leader
    participant D as DB Primary
    participant W as Writer
    participant C as Redis L2
    participant L as Caffeine L1
    R->>C: GET card -> miss
    R->>D: SELECT card -> rev 41
    W->>D: COMMIT rev 42
    W->>C: DEL old card
    C-->>W: ACK
    R->>C: SET card rev 41
    R->>L: put card rev 41
    Note over C,L: Stale-write race sau invalidation
~~~

Để giảm rủi ro:

1. Lưu `sourceRevision` trong value, không chỉ trong key hoặc log.
2. Trước khi publish cache, kiểm tra mốc version mới nhất đã biết và không ghi version thấp hơn.
3. Nếu cần bảo đảm mạnh hơn, dùng **fencing/epoch** được bảo vệ nguyên tử với thao tác ghi cache. Version fence phải **không biến mất cùng key data**.
4. Nếu dùng versioned key, bảo đảm old leader chỉ ghi vào old revision key; reader phải xác định current revision đúng.
5. Khi metadata không đáng tin hoặc có tranh chấp, trả source snapshot theo hợp đồng và tránh cache mù quáng.

**Không đủ:** Redis script “chỉ SET nếu candidate.rev lớn hơn revision của value hiện tại” có thể vẫn thất bại khi writer vừa `DEL` key: revision hiện có đã bị xóa, old reader thấy key trống rồi ghi bản cũ. Phải so với **fence/metadata đúng lineage** ở nơi đáng tin, không chỉ so với value còn lưu.

### 11.3. Mất event và đọc từ replica chậm

Version check có thể không phát hiện stale khi:

- DB primary đã commit rev 42 nhưng outbox worker chưa phát hoặc đang backlog; Redis feed vẫn 41.
- Consumer đã nâng feed nhưng Redis failover khiến key revision quay về trạng thái cũ theo topology/persistence.
- L1 miss nạp dữ liệu từ DB read replica đang ở rev 41 rồi ghi TTL mới, dù primary đã rev 42.
- Pub/Sub invalidation chỉ phát khi pod offline và không có replay; pod khởi động lại với cache local tồn tại (trong một số dạng cache/disk riêng) hoặc instance khác vẫn giữ bản cũ.

Nếu feed là nguồn tham chiếu nhanh, phải có **cơ chế phục hồi và reconciliation**: outbox/CDC có retry, monitor tuổi sự kiện, xử lý event đảo thứ tự, hard TTL, kiểm tra version định kỳ và fallback phù hợp. Đừng dùng một mốc Redis có thể expire tự do làm bằng chứng tuyệt đối rằng L1 còn mới.

## 12. Khi metadata hoặc cache gặp lỗi: chính sách phải rõ

Version check tạo thêm một dependency: Redis metadata store hoặc dịch vụ cấp revision. Nếu nơi đó lỗi, ứng dụng phải biết **có được phép phục vụ L1 cũ không**.

| Tình huống | Chính sách cho đường hiển thị cho phép stale | Chính sách cho đường yêu cầu dữ liệu hiện hành |
| --- | --- | --- |
| Redis version GET timeout | Có thể trả L1 chưa quá **hard age** trong cửa sổ stale đã duyệt, ghi metric degraded | Bypass cache và dùng nguồn đủ mạnh hoặc trả lỗi kiểm soát |
| Version key không tồn tại | Coi metadata không xác định; có thể dùng L1 khi contract cho phép, có hạn | Không mặc định revision=0; đọc primary/current version |
| Redis L2 timeout nhưng revision đã lấy được | Có thể dùng L1 nếu đạt revision; nếu miss thì fallback nguồn có giới hạn | Source path theo hợp đồng |
| DB primary tạm thời lỗi | Có thể trả stale thêm trong ngưỡng cho phép riêng | Trả lỗi/không xác nhận giao dịch, không giả tạo nguồn |
| L1 giữ revision thấp hơn mốc đã biết | **Không trả** giá trị stale theo version guard; evict/bypass | Source-only hoặc trả lỗi khi không thể xác minh |
| Revision feed lớn hơn DB primary đang đọc | Có khả năng route nhầm replica/region, mismatch lineage hoặc lỗi metadata | Không ghi revision thấp vào cache; điều tra nguồn, fail có kiểm soát |
| Key bị eviction vì thiếu RAM | L1 miss; nạp L2 hoặc nguồn | Không coi eviction là lỗi nhất quán tự thân |
| Event phát lại hoặc sai thứ tự | Cập nhật revision feed đơn điệu, invalidate idempotent | Không hạ version hay công bố snapshot cũ |
| Đối tượng bị DELETE | Dùng tombstone/version thích hợp, xóa Found cũ | Không dùng Found cache để khẳng định đối tượng vẫn tồn tại |

**Không dùng `try/catch (Exception) { return l1.getIfPresent(key); }`** cho mọi API. Một fallback như vậy có thể trả quyền truy cập đã thu hồi, số dư cũ hoặc giá giao dịch sai. Khả năng chịu lỗi và tính đúng đắn là **hai hợp đồng** phải đánh giá cùng nhau.

### 12.1. Read-your-writes và minimum revision token

Giả sử user vừa sửa product và DB commit revision 42. Response có thể trả bản dữ liệu đã commit hoặc một token chứa:

~~~text
minimumVisibleRevision = 42
aggregate = tenant:42:product:982
~~~

Ở lần đọc tiếp theo, reader phải bảo đảm value được trả có revision **không thấp hơn 42**. Nếu L1 rev 41 dù Redis feed chưa kịp nâng, token của request vẫn ngăn việc trả bản cũ. Có thể route sang primary hoặc đợi có giới hạn cho L2/replica theo kịp.

Điều kiện bảo mật: client không được tự cấp một minimum revision tùy ý để vượt quyền; token cần gắn đúng danh tính/aggregate/tenant và có kiểm tra hợp lệ. Token dùng để yêu cầu **mức dữ liệu tối thiểu**, không cấp quyền truy cập. Mỗi request vẫn cần authorization.

Nếu user không gửi token, version feed chung vẫn được dùng theo mức consistency đã công bố. Read-your-writes cho **chính writer** không đồng nghĩa mọi reader khác đều linearizable ngay sau commit.

### 12.2. Negative caching và bản ghi bị xóa

L1 có thể lưu `NotFound` thay vì `Found`. Cần gắn kết quả âm với quy tắc version/tombstone phù hợp, vì trạng thái có thể chuyển:

~~~text
Không tồn tại -> CREATE -> Found
Found -> DELETE -> Không tồn tại
DELETE -> CREATE cùng ID (nếu được phép) -> Found thế hệ mới
~~~

Không dùng revision đơn điệu của value dương để giả định một `NotFound` luôn cũ hơn hoặc mới hơn: negative result không tự có source revision trừ khi nguồn cung cấp một mốc/version/tombstone hợp lệ. Đặt TTL âm ngắn, invalidate sau CREATE và bảo vệ race reader SET NotFound sau commit. Đường read-after-create quan trọng có thể bypass negative L1/L2.

### 12.3. Quyền truy cập và key đúng scope

Một product card có thể khác nhau theo tenant, locale, currency, projection và chính sách hiển thị. Nếu check một `productId` chung nhưng cache value được phân theo người dùng, version comparison đúng vẫn không sửa được key sai scope:

~~~text
Sai:    L1 key = "product:982"
Đúng hơn cho ví dụ:
       "product-card:v3:tenant:42:id:982:locale:vi:currency:VND"
~~~

Không phải mọi chiều đều cần đưa vào key; chỉ những chiều thật sự ảnh hưởng value. Nhưng mọi request đều phải xác thực/kiểm tra quyền **trước khi trả dữ liệu**, dù L1 hit và version khớp. Metadata version cũng cần namespace/scope tương ứng để tenant A không vô tình ảnh hưởng B.

## 13. TTL, dung lượng, eviction và stampede trong L1/L2

Version check không thay thế cache lifecycle. Một entry L1 có version đúng vẫn có thể hết TTL, bị eviction theo `maximumSize` hoặc mất khi JVM restart.

### 13.1. TTL của các tầng có thể tạo ra cửa sổ stale nối tiếp

Giả sử Redis L2 được cập nhật theo event, Caffeine L1 có `expireAfterWrite(5 phút)`. Nếu L1 chỉ dựa TTL mà không check version, một giá trị có thể tiếp tục được phục vụ dù Redis mới hơn từ lâu.

Ngược lại, nếu mỗi lần L1 miss đều lấy snapshot từ Redis L2 **đã cũ** và đặt lại TTL L1, bạn có thể kéo dài thời gian phục vụ bản cũ. Nên lưu `sourceObservedAt`/revision trong envelope và kiểm tra hard age trên **nguồn quan sát** chứ không tự làm mới metadata thời gian mỗi khi copy từ L2 lên L1.

| Sự kiện | Ảnh hưởng tới dữ liệu | Liên hệ với version check |
| --- | --- | --- |
| L1 TTL hết hạn | L1 miss; có thể nạp từ L2 | Không tự chứng minh L2 có revision hiện hành |
| L1 capacity eviction | Key mất dù TTL còn | Một lượt miss mới cần kiểm tra metadata, có thể làm Redis QPS tăng |
| L2 TTL hết hạn | Redis miss | L1 vẫn có thể hit nếu giữ độc lập; phải áp quy tắc độ mới cho L1 |
| L2 capacity eviction | L2 key có thể mất trước TTL | Source load tăng; metadata key cũng có nguy cơ bị evict nếu dùng chung Redis |
| Redis restart/failover | Value/metadata có thể không sẵn sàng hoặc mất tiến độ theo cấu hình | Đường đọc không được mặc định thiếu metadata = phiên bản 0 |
| Pod Caffeine restart | L1 mất hoàn toàn | Nhiều pod cold start đồng thời có thể tạo miss burst |

Khi version feed nằm trong Redis cache chia sẻ với data value, cần xem liệu `maxmemory-policy` có thể loại **version marker quan trọng** không. Nếu dữ liệu metadata là cơ chế quyết định consistency, nên cân nhắc lưu tách vùng/tầng có độ tin cậy tương ứng; tối thiểu phải có fallback đúng khi marker không tồn tại.

### 13.2. L1 invalidation tạo đợt miss đồng loạt

Một event bump epoch của cả tenant có thể khiến hàng nghìn L1 keys trở thành miss cùng lúc. Đó là một dạng cache stampede dù trước đó mọi key đều hot. Các phương án:

- **Single-flight/coalescing theo key** trong một JVM (ví dụ Caffeine loading API); hiểu rằng nhiều pod vẫn có leader riêng.
- **TTL jitter** cho các key khác nhau nếu không cần đồng hạn tuyệt đối; nó không gộp request cùng một key.
- **Warmup chọn lọc** cho nhóm key nóng, giới hạn concurrency để không đập DB.
- **Source bulkhead/rate limit**, timeout và backpressure phù hợp khi Redis không sẵn sàng.
- **Refresh ahead** hoặc staggered invalidation **chỉ nếu** hợp đồng độ mới cho phép; không giữ quyền cũ chỉ để giảm miss.

Giảm TTL L1 từ 5 phút xuống 5 giây có thể giảm stale nhưng làm Redis/DB QPS tăng mạnh. Tăng TTL lên 30 phút cải thiện hit rate nhưng không sửa lỗi thiếu invalidation. Phải đo đồng thời **hit rate, stale violations, p99 và tải nguồn** để đánh giá.

## 14. Đo độ mới của L1 và giá của việc kiểm tra phiên bản

Không đánh giá kết quả chỉ bằng cache hit rate. Nếu chính sách cũ trả L1 revision 41 trong khi DB đã rev 42, tỷ lệ hit có thể rất cao **nhưng sai hợp đồng**. Nếu chính sách mới kiểm tra Redis mỗi request, dữ liệu có thể mới hơn **nhưng độ trễ và Redis QPS tăng**.

| Nhóm | Metric cần có | Câu hỏi cần trả lời |
| --- | --- | --- |
| **L1** | Local hit/miss, eviction/expiration, entry count, heap | L1 có thực sự tiết kiệm chi phí và còn đủ working set không? |
| **Version check** | Checks/sec, match/mismatch/unknown, cache metadata error, check latency p95/p99 | Bao nhiêu L1 hit được chấp nhận? Giá phải trả cho việc kiểm tra? |
| **L2 Redis** | Hit/miss, GET data QPS, GET revision QPS, memory, expired/evicted keys, network latency | Kiểm tra version có biến mọi request thành Redis dependency không? |
| **Source DB** | Read QPS, p95/p99, CPU/pool, replica lag | Việc invalidation hoặc mismatch có dội tải nguồn? |
| **Event** | Commit-to-revision-feed lag, outbox backlog, retries, event age, missed/reconciled versions | Vì sao metadata vẫn chưa thấy commit mới? |
| **Consistency** | L1 revision gap, stale reads over budget, read-your-writes violations | Bản sao có đạt cam kết nghiệp vụ không? |
| **Đồng thời** | Concurrent loads per key, duplicate leaders, cache stampede bursts | Có cần single-flight/refresh để giảm dồn tải không? |
| **Khả năng phục hồi** | Redis unavailable, metadata absent, fallback-to-source count, fail-closed error | Mất version feed có làm hệ thống sai hoặc sập nguồn không? |

### 14.1. Hit rate phải có mẫu số đúng theo tầng

Ví dụ 1.000 request:

~~~text
800 requests: L1 hit sau kiểm tra version hợp lệ
150 requests: L1 miss/mismatch, L2 hit hợp lệ
 50 requests: L1/L2 miss, đọc nguồn

Tỷ lệ tránh gọi nguồn = (800 + 150) / 1.000 = 95%
Tỷ lệ L1 được phục vụ = 800 / 1.000 = 80%
Tỷ lệ hit L2 trên lượt cần L2 = 150 / (150 + 50) = 75%
~~~

Đây là mô hình đơn giản bỏ qua background refresh, bypass, batch read và retry. Nếu mọi request đều đọc Redis revision trước khi quyết định, **100% request có thể đã tạo ít nhất một truy vấn metadata Redis**, dù 80% được phục vụ nội dung từ L1. Vì vậy cần phân biệt **data hit** và **metadata check**.

### 14.2. Đo stale thật thay vì dùng tuổi value làm đại diện duy nhất

Để phát hiện cache stale, cần so phiên bản được reader trả với **revision đã commit tại nguồn** trong phạm vi hợp đồng:

~~~text
sourceRevisionAtCheck = 42
returnedRevision = 41
=> stale theo phép kiểm thử/quan sát này
~~~

Nhưng một phép đo source revision tại thời điểm khác request có thể phản ánh race hợp lệ theo consistency model. Khi đo SLO, định nghĩa **thời điểm commit, thời điểm bắt đầu/kết thúc đọc và điều kiện vi phạm** cụ thể. Dùng synthetic probe hoặc sample có kiểm soát, và theo dõi timestamp/sequence đáng tin; không kết luận từ `now - sourceUpdatedAt` vì một đối tượng không đổi nhiều năm vẫn có thể đúng.

Phân biệt **SLO theo phân vị** với **giới hạn cứng**: 99,9% invalidation events dưới 5 giây không chứng minh tất cả event dưới 30 giây nếu còn 0,1% không có cận trên. Nếu nghiệp vụ hứa deadline cứng, cơ chế fallback/expiry phải có phương án cho event bị mất.

### 14.3. Tránh metric có cardinality và rủi ro dữ liệu

Không đưa raw key, product ID, tenant ID, token người dùng hoặc query parameters nhạy cảm làm nhãn Prometheus/Micrometer. Sử dụng nhãn hữu hạn như `cache_name`, `layer=L1/L2`, `check_result=match/mismatch/unknown`, `fallback_reason`, API operation và nhóm payload/TTL. Khi cần điều tra một key, dùng trace có sampling và ẩn danh có phân quyền.

## 15. Kiểm thử đa tầng theo lịch xen kẽ có kiểm soát

Một unit test “Caffeine hit đúng version trong cùng thread” chỉ chứng minh đường cơ bản. Hãy chủ động tạo các mốc mà hai luồng reader/writer, worker event và Redis có thể xen kẽ:

| Kịch bản | Cách tạo tình huống | Kỳ vọng |
| --- | --- | --- |
| L1 rev 41, L2 rev 42, metadata 42 | Gắn state khác nhau ở hai tầng | L1 mismatch bị bỏ qua; L2 rev 42 được dùng |
| L1 rev 41, L2 rev 41, metadata 42 | Đổi metadata trước khi refresh L2 | Không nạp bản L2 cũ vào L1 dù L2 hit |
| DB rev 42, Redis metadata còn 41 | Làm chậm outbox worker | Đo staleness theo contract; không khẳng định metadata check loại hết stale |
| Reader check 41, writer commit 42 ngay sau đó | Barrier giữa check và return | Phát hiện time-of-check race; không tuyên bố linearizable |
| Reader nạp 41, writer commit + DEL, reader put 41 | Barrier trước cache SET | Versioned key/fence hoặc giới hạn stale xử lý đúng |
| Event rev 42 rồi rev 41 | Giao event sai thứ tự | Redis minRevision không đi lùi |
| Cùng ID bị DELETE rồi CREATE | Mô phỏng vòng đời ID với reset revision | Tombstone/epoch tránh nhầm generation |
| Version key bị eviction | Xóa riêng metadata key | Không mặc định version=0 và trả L1 cũ |
| Redis timeout khi L1 hit | Ngắt Redis chỉ cho metadata GET | Bypass, stale-with-budget hoặc lỗi theo hợp đồng |
| Redis data GET lỗi nhưng metadata còn | L1 mismatch rồi L2 lỗi | Fallback nguồn có giới hạn; không trả bản mismatch |
| Replica lag | DB primary rev 42, read replica rev 41 | Không công bố rev 41 khi minRevision đã là 42 |
| Mất event khi một pod offline | Ngắt subscriber, commit nhiều lần, bật lại | Reconciliation/hard TTL đưa pod trở lại đúng version |
| Một pod A evict L1, pod B còn rev 41 | Đọc xen kẽ nhiều pod | SLO độ mới áp dụng đúng phạm vi reader |
| Epoch cả tenant tăng | Nhiều key thay version cùng lúc | Đánh giá peak Redis/DB QPS và chống stampede |
| User vừa update và đọc ngay | Truyền minimum revision token 42 | Không trả revision dưới 42 dù feed còn 41 |
| Hai tenant cùng product ID | Truy cập song song tenant 42/84 | Không chung key/value/version feed sai scope |
| Cache cold start | Restart Caffeine/Redis trong môi trường test | Không quá tải DB; có single-flight/rate limit |

### Barrier test cho reader check trước commit

~~~text
Reader R: Redis GET minRevision -> 41
             [đợi tại barrier]
Writer W: DB COMMIT -> revision 42
Writer W: Outbox/Redis metadata -> 42
             [cho R tiếp tục]
Reader R: L1 GET rev 41
Reader R: nếu chỉ tin check trước đó -> return rev 41
~~~

Test này phải được ghi nhận là bằng chứng **có khoảng race**, không nhất thiết là bug nếu hợp đồng cho phép bounded staleness. Nếu yêu cầu user sau khi tự update phải thấy rev 42, thêm minimum revision token/bypass primary và test trên đúng đường đọc đó.

### Barrier test cho stale repopulation

~~~text
Reader A: Cache miss, SELECT DB -> rev 41
             [đợi trước khi ghi Redis L2]
Writer B: COMMIT rev 42
Writer B: Advance minRevision to 42; invalidate old cache
             [cho Reader A tiếp tục]
Reader A: cố SET rev 41 vào Redis L2
Reader C: GET qua L1/L2
~~~

Nếu có atomic revision guard đúng, Reader A không được công bố rev 41 như một value còn hợp lệ sau fence. Nếu chỉ có TTL/best-effort invalidation, cần xác minh mức stale có chấp nhận được và thử thêm điều kiện worker chậm hoặc mất event.

**Không dùng `sleep(100)` để hy vọng race xuất hiện**. Barrier/latch hoặc mock các chặng `check → source read → commit → cache put` tạo lịch xen kẽ có thể tái hiện. Fault injection Redis/DB phải thực hiện ở môi trường kiểm soát, không gây lỗi cố ý trên dữ liệu khách hàng thật.

## 16. Tình huống thực hành

### A. L1 hit rất cao nhưng sản phẩm sau cập nhật vẫn hiện tên cũ

Pod A giữ Caffeine rev 11 với TTL 10 phút. DB đã commit rev 12, Redis L2 đã được refresh, nhưng Pod A tiếp tục hit L1 không hỏi Redis.

**Phân tích:** L2 có bản mới không đồng nghĩa L1 tự cập nhật. Nếu hợp đồng cho phép stale tối đa 30 giây, phải dùng TTL/hard expiry L1 trong phạm vi đó, invalidation đa pod có giám sát, hoặc revision check theo chính sách có cận trễ phù hợp. Đo commit-to-visible tại **từng pod**, không chỉ phiên bản Redis.

### B. Check Redis mỗi request khiến L1 không còn nhanh

API có 50.000 request/giây, L1 hit rate 98%. Sau khi thêm `GET revision` trước mỗi L1 hit, p99 tăng và Redis network QPS tăng mạnh dù DB QPS giảm.

**Phân tích:** Chi phí version check có thể gần bằng số request toàn API. Nếu nghiệp vụ chấp nhận một cửa sổ stale hữu hạn, đánh giá push invalidation có replay, check định kỳ được coalesce theo key và hard TTL. Thử canary với nguồn tải đại diện; không giảm tần suất check nếu làm vi phạm freshness SLO.

### C. Outbox chậm, L1 và Redis đồng ý về version cũ

Primary đã commit rev 99. Redis metadata vẫn 98 vì worker bị kẹt. L1 và L2 đều giữ rev 98. Service so sánh hai revision, thấy khớp và trả về.

**Phân tích:** Đây là tình huống **cả hai cache đồng ý nhưng đều stale**. Cần monitoring event age/backlog, điều kiện fallback sau hard TTL, periodic source reconciliation hoặc minimum revision token cho user vừa cập nhật. Chỉ kiểm tra equality giữa L1 và Redis không phát hiện commit chưa được lan truyền.

### D. Metadata key bị Redis evict

Redis cấu hình `allkeys-lru` và vừa thiếu bộ nhớ, khiến key `meta:product:minrev:...` bị evict; L1 vẫn giữ rev 18. Developer viết “nếu Redis GET trả null thì current revision = 0” và cho L1 hit.

**Phân tích:** Null metadata nghĩa là **không xác định**, không có nghĩa revision 0. Phải chọn đọc DB hoặc stale có giới hạn nếu hợp đồng cho phép; xem cách cô lập version metadata khỏi data cache và xử lý Redis maxmemory/failover. Việc cache value còn TTL không khẳng định current revision.

### E. Versioned key tránh ghi đè nhưng không ngăn đọc phiên bản cũ

Reader A đã tra metadata epoch 7; writer bump epoch thành 8; reader A tiếp tục trả value từ `catalog:epoch:7`. Không có lệnh SET nào ghi đè key epoch 8.

**Phân tích:** Versioned key ngăn **đè dữ liệu mới cùng key**, không tự bảo đảm reader dùng epoch mới. Cần định nghĩa cửa sổ stale hợp lệ giữa lúc lấy metadata và lúc trả. Với read-your-writes sau cập nhật, dùng token/nguồn có bảo đảm phù hợp.

### F. Thay một sản phẩm làm cold start cả tenant

Nhóm bump `catalogEpoch` toàn tenant sau mỗi lần cập nhật title sản phẩm. Mỗi lần bump, hàng nghìn key tìm kiếm/thẻ sản phẩm bị miss cùng lúc và DB QPS tăng đột biến.

**Phân tích:** Epoch quá rộng có thể gây cache stampede và tăng chi phí. Cân nhắc epoch theo nhóm phụ thuộc nhỏ hơn, invalidation chọn lọc và coalescing. Đo số key bị ảnh hưởng, tỷ lệ reuse, memory của epoch cũ và peak source QPS trước khi chấp nhận thiết kế.

### G. Client vừa tạo sản phẩm nhưng vẫn nhận NotFound ở L1

API lưu `Missing` trong L1; user tạo sản phẩm tại DB primary, nhưng Redis feed chưa công bố revision/tombstone mới. Request GET được điều phối sang pod khác.

**Phân tích:** Cache kết quả âm cũng cần version/freshness guard. Với read-after-create, trả object từ response commit, truyền minimum revision token hoặc bypass negative L1/đọc primary; invalidation sau CREATE nên có cơ chế retry/outbox. Không cache lỗi replica lag thành Missing lâu.

### H. Bước xác nhận thanh toán dùng giá đã qua revision check

Ứng dụng dùng giá từ L1 rev 42 vì metadata Redis cũng trả rev 42. Ngay sau check, DB commit giá rev 43. API vẫn dùng giá 42 để chốt giao dịch.

**Phân tích:** Version check của cache không phải transaction/isolation của nghiệp vụ. Chốt đơn cần kiểm tra giá/khuyến mãi/tồn kho ở nguồn trong một giao dịch/conditional update phù hợp và xác định giá cam kết theo hợp đồng; không ra quyết định cuối cùng chỉ từ một cache snapshot đã kiểm tra trước đó.

## 17. Checklist thiết kế L1 có version-awareness

- [ ] Đã phân biệt data revision, schema/key version, epoch và các timestamp; không dùng nhầm một loại làm bằng chứng freshness.
- [ ] Đã xác định **nguồn có thẩm quyền**, revision lineage và nơi reader lấy current/minimum revision.
- [ ] Đã ghi rõ hợp đồng stale theo từng nghiệp vụ; đường quyết định giao dịch có nguồn kiểm tra phù hợp.
- [ ] Khi L1 hit, có chính sách TTL cứng, push invalidation, pull version hoặc kết hợp được lựa chọn bằng số đo.
- [ ] Nếu dùng revision feed Redis, đã đánh giá event lag, lost event, outbox/CDC recovery và xử lý update không đi lùi.
- [ ] Khi revision key mất hoặc Redis lỗi, **không** mặc định version bằng 0 rồi dùng L1 vô điều kiện.
- [ ] Version check ở L1 và L2 có cùng semantics; không nạp bản L2 dưới minRevision trở lại L1.
- [ ] Cache key chứa đầy đủ tenant/scope/projection/locale liên quan; authorization vẫn thực hiện trên từng request.
- [ ] Với versioned key/epoch, đã xác định nơi lấy **version hiện hành** và dọn key generation cũ.
- [ ] Đã xét stale-write race sau invalidation và time-of-check-to-time-of-use race; biết giới hạn của `DEL` và equality check.
- [ ] Nếu cần bảo vệ ghi, có revision fence/epoch và cập nhật nguyên tử đúng phạm vi; không chỉ so revision với cache value có thể đã bị xóa.
- [ ] Đã xét read replica lag, negative cache, DELETE/CREATE cùng ID, rolling deployment và schema migration.
- [ ] Nếu check revision định kỳ, đã tính ngân sách metadata propagation + revalidation interval và điều kiện khi event mất.
- [ ] Đã đo riêng L1 hit, L2 hit, Redis metadata QPS, cache miss/eviction, version mismatch và source QPS.
- [ ] Có metrics freshness: revision gap, commit-to-visible, event backlog, stale violations và read-your-writes.
- [ ] Đã bảo vệ nguồn bằng single-flight, concurrency limit, timeout và warmup khi epoch/TTL gây nhiều cache miss.
- [ ] Đã kiểm thử race có barrier, Redis outage/eviction, event đảo thứ tự, pod offline, multi-tenant và cold start.
- [ ] Đã thử nghiệm canary và có rollback khi version checks làm tăng p99 hoặc khi thay policy làm vượt stale budget.

**Ghi nhớ:** **L1 có version không tự động là L1 có dữ liệu mới nhất.** Muốn đánh giá một L1 hit, reader phải biết phiên bản nào đang được phép dùng, thông tin ấy đến từ nguồn nào và độ trễ cập nhật của nguồn tham chiếu ra sao. Chọn kiểm tra revision, key theo version, push invalidation và TTL theo **hợp đồng nghiệp vụ**, đo cả chi phí Redis trên đường hit và độ mới đầu cuối, đồng thời chấp nhận rằng giao dịch cần trạng thái hiện hành phải được bảo vệ tại nguồn có thẩm quyền.
