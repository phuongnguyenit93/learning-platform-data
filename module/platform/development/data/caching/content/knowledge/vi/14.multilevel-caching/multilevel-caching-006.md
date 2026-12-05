# Xử lý tiến trình bỏ lỡ sự kiện vô hiệu hóa

## 1. Tình huống: Redis đã mới nhưng một JVM vẫn trả dữ liệu cũ

Trong chương **Cache nhiều tầng** của module **DATA_CACHING**, ta dùng cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Một kiến trúc thường gặp là:

- **L1 — Caffeine:** cache trong bộ nhớ của **từng JVM**, có độ trễ đọc rất thấp nhưng không tự đồng bộ với JVM khác.
- **L2 — Redis:** cache dùng chung cho nhiều instance ứng dụng, thường có TTL và giới hạn `maxmemory`.
- **Database:** nguồn dữ liệu chính thức; các giao dịch ghi diễn ra tại đây.
- **Kênh sự kiện:** thông báo cho các instance rằng một key hoặc nhóm key đã thay đổi và cần vô hiệu hóa.

Giả sử có ba instance Spring Boot: A, B và C. Cả ba từng lưu sản phẩm 42 với tên “Bàn phím A” trong Caffeine L1. Writer A thay tên thành “Bàn phím B” và commit vào database. Redis L2 được xóa đúng key, nhưng B bị mất kết nối với kênh thông báo trong vài giây.

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Database
    participant R as Redis L2
    participant E as Invalidation channel
    participant B as JVM B / Caffeine L1
    W->>DB: UPDATE Product 42, COMMIT revision 12
    W->>R: EVICT Product 42
    W->>E: Publish ProductChanged(42, rev12)
    Note over B: B mất kết nối, không nhận event
    E--xB: Invalidation bị bỏ lỡ
    B->>B: GET Product 42 -> L1 HIT revision 11
    Note over B: Trả dữ liệu cũ dù Redis L2 đã bị xóa
~~~

**Vấn đề then chốt:** một tiến trình đã bỏ lỡ sự kiện **không thể suy ra rằng cache L1 còn hợp lệ chỉ vì kết nối vừa phục hồi**. Tất cả các lần hit L1 có thể bỏ qua Redis và database, nên việc Redis L2 đã được invalidated không cứu được những entry đang nằm trong bộ nhớ của B.

Bài này trả lời: làm sao phát hiện JVM không còn đồng bộ, xử lý L1 trong thời gian mất kết nối, khôi phục sau khi reconnect, tránh khoảng hở mới trong lúc khôi phục và kiểm chứng sự nhất quán mà không làm mất toàn bộ lợi ích của cache nhiều tầng?

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả chính xác phạm vi của invalidation ở L1, L2 và nguồn dữ liệu; nhận diện các đường bỏ lỡ sự kiện.
2. Phân biệt **Redis Pub/Sub**, stream/broker **có phát lại**, TTL dự phòng và **revision/generation check**.
3. Thiết kế cơ chế **L1 coherence gate**: khi không chắc đã nhận đủ invalidation, tạm không tin vào L1 cũ.
4. Khôi phục tiến trình bằng replay offset hoặc đối soát version, có xử lý lỗi retention và sự kiện sai thứ tự.
5. Giải quyết stale-fill race, retry, cache stampede và xử lý event nhóm key trong cụm nhiều instance.
6. Đo thời gian stale, độ trễ phục hồi, hit rate từng tầng, DB QPS, Redis memory và API p95/p99.

## 2. Phân biệt trạng thái dữ liệu giữa các tầng

Caffeine L1, Redis L2 và database có thời gian sống và cơ chế invalidation **khác nhau**. Không có transaction ACID tự động gắn cả ba tầng thành một đơn vị nguyên tử.

| Thành phần | Phạm vi chia sẻ | Khi một instance gọi evict | Điều kiện trả dữ liệu đúng |
| --- | --- | --- | --- |
| Database | Nguồn chính thức, có transaction | Không bị ảnh hưởng bởi evict | Đọc phiên bản được commit theo mức isolation/consistency phù hợp |
| Redis L2 | Nhiều JVM/ứng dụng được phép dùng chung | Key Redis bị xóa khi lệnh thực thi thành công | Key/TTL/revision phù hợp và không nạp lại bản cũ |
| Caffeine L1 của A | Chỉ JVM A | Chỉ mất entry nếu A thực sự evict | Không còn bản cũ vượt freshness contract |
| Caffeine L1 của B | Chỉ JVM B | **Không tự bị xóa** khi A evict | B nhận invalidation hoặc xác minh lại độ mới |
| Browser/CDN nếu có | Ngoài ứng dụng | Không tự thay đổi theo evict Redis/Caffeine | Cần HTTP cache policy/invalidation riêng |

Nếu writer A gọi `cacheManager.getCache("productSummary").evict(key)` với cache manager Caffeine trên A, chỉ **Caffeine của A** được tác động. Nếu gọi với Redis CacheManager, Redis được tác động nhưng **Caffeine của B và C vẫn có thể giữ dữ liệu cũ**. Phải biết chính xác cache manager/adapter đang sở hữu entry nào.

Trong **Spring Cache**, `CompositeCacheManager` **không tự xây** đường đọc L1 → L2 → DB và cũng không tự phát invalidation đến các instance. Muốn hai tầng đúng nghĩa phải có một adapter/service hoặc thư viện đã xác minh được hành vi của read-through, populate, TTL và fan-out.

### 2.1. TTL L1 không phải bảo đảm tất cả instance lập tức đồng bộ

Giả sử Redis L2 TTL 120 giây, Caffeine L1 có `expireAfterWrite(15 giây)`. Khi B bỏ lỡ thông báo, L1 có thể tiếp tục trả entry cũ trong khoảng còn lại của TTL. Sau khi hết hạn, B sẽ hỏi Redis; nếu Redis đã xóa đúng và đường tải từ nguồn nhất quán, B có thể nhận bản mới.

Nhưng cần hiểu giới hạn:

- **15 giây tính từ lúc ghi entry vào L1**, không phải từ lúc database commit thay đổi. Nếu đường populate L1 không kiểm tra revision và nạp lại bản cũ từ L2/replica, stale có thể kéo dài thêm.
- `expireAfterAccess` có thể được gia hạn bởi hit liên tục, không phù hợp làm **giới hạn tuổi dữ liệu** duy nhất cho hot key.
- TTL chỉ giảm rủi ro bỏ lỡ event, không thay thế yêu cầu phải xác nhận quyền truy cập hoặc tính mới chặt đối với giá/tồn kho giao dịch.
- Caffeine có thể loại sớm do dung lượng; eviction bất ngờ không chứng minh event đã được nhận.

**Hợp đồng độ mới (freshness contract)** phải nói rõ người dùng có thể thấy stale trong bao lâu và hệ thống ứng xử ra sao khi không thể xác minh phiên bản.

## 3. Tiến trình bỏ lỡ invalidation theo những cách nào?

Đường bỏ lỡ không chỉ là “JVM tắt máy”.

| Nguyên nhân | Điều xảy ra | Vì sao dễ bị bỏ sót |
| --- | --- | --- |
| Kết nối Redis Pub/Sub bị ngắt | B không nhận message khi offline | Pub/Sub không lưu để phát lại cho subscriber vắng mặt |
| Mạng bị chia cắt nhưng API B còn hoạt động | B vẫn phục vụ L1 hit cũ | Request thành công khiến health check HTTP vẫn xanh |
| GC pause / event loop bị tắc | Consumer xử lý message trễ; buffer có thể bị gián đoạn | Độ trễ lan truyền không xuất hiện trong API metrics nếu chỉ thấy hit |
| Listener throw exception | Evict key chưa thành công hoặc message bị xử lý lỗi | Nếu lỗi bị nuốt, hệ thống tưởng đã xử lý |
| Consumer ACK quá sớm | Offset đã tiến nhưng evict L1 thất bại | Replay từ offset mới sẽ bỏ qua event chưa áp dụng |
| Restart / rolling deploy | L1 của process mới trống nhưng trạng thái event stream chưa rõ | Không được tự cho rằng mọi tầng khác cũng mới |
| Đọc stream sau retention | Các event cũ đã bị trim/xóa | Không thể replay phần đã mất |
| Cùng consumer group chia event giữa các JVM | Mỗi event chỉ tới **một** thành viên nhóm | Nhầm work queue với broadcast khiến B/C thiếu thông báo |
| Mất sự kiện ngay sau DB commit | Event chưa từng được lưu bền vững | Broker dù có replay vẫn không phục hồi message chưa từng publish |

Có thêm lỗi **sai key hoặc thiếu phụ thuộc nhóm**: listener nhận event nhưng chỉ evict chi tiết, quên danh sách/search. Đây là lỗi *phạm vi invalidation* chứ không phải mất message, nhưng biểu hiện đối với người dùng giống nhau: dữ liệu stale.

### 3.1. Redis Pub/Sub là truyền trực tiếp, không phải lịch sử sự kiện

Ví dụ:

~~~text
PUBLISH cache:invalidate '{"tenant":"t17","product":42,"revision":12}'
SUBSCRIBE cache:invalidate
~~~

Một subscriber chỉ nhận message khi **đang đăng ký và kết nối**. Khi B mất mạng đúng lúc `PUBLISH`, Redis không cung cấp một replay cursor hay ACK cho message Pub/Sub đó. Việc B tự subscribe lại **không** làm Redis gửi những thông báo đã bị bỏ lỡ.

Vì vậy có thể dùng Pub/Sub làm **kênh tăng tốc**, nhưng nếu correctness yêu cầu khôi phục sự kiện qua disconnect, cần một cơ chế khác: lịch sử bền vững, revision/generation nguồn tin cậy hoặc ít nhất xóa L1 một cách an toàn khi reconnect với mức stale cho phép.

## 4. Trạng thái của tiến trình: chỉ tin L1 khi chứng minh được đồng bộ

Một cách thiết kế là gắn **trạng thái coherence** cho tiến trình:

~~~text
STARTING      : JVM mới chạy, L1 chưa được xem là đáng tin.
READY         : Đã xác nhận subscription/replay/revision theo chính sách.
SUSPECT       : Phát hiện mất kết nối, lag vượt SLO, lỗi apply event hoặc gap.
CATCHING_UP   : Đang replay / đối soát / clear L1 để khôi phục.
DEGRADED      : Chưa thể khôi phục; dùng đường đọc an toàn hoặc trả lỗi có kiểm soát.
~~~

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> CATCHING_UP: Khởi tạo kênh và đồng bộ
    CATCHING_UP --> READY: Đã xác minh mốc đồng bộ
    READY --> SUSPECT: Disconnect / gap / lag / apply failed
    SUSPECT --> CATCHING_UP: Có khả năng replay/đối soát
    SUSPECT --> DEGRADED: Không xác minh được trạng thái
    DEGRADED --> CATCHING_UP: Nguồn xác minh phục hồi
    READY --> [*]: Tắt tiến trình
~~~

**Quy tắc quan trọng:** ở `SUSPECT`, `CATCHING_UP` và `DEGRADED`, **không phục vụ L1 hit cũ như thể chúng chắc chắn còn mới**. Có thể bypass L1 và đọc Redis L2 (nếu L2 đáng tin), hoặc đọc nguồn đủ mới theo chính sách. Nếu đường dự phòng có nguy cơ làm quá tải DB, đặt timeout, bulkhead, rate limit và giới hạn concurrency thay vì cho mọi request đổ về nguồn.

### 4.1. Nhận biết disconnect không phải tức thời

Có thể mất một khoảng thời gian từ lúc mạng bị lỗi đến khi client Redis/broker báo disconnected. Trong khoảng đó, tiến trình vẫn tưởng trạng thái `READY`. Để hạn chế thời gian mù:

- Giám sát trạng thái kết nối thật của consumer, heartbeat và thời gian **event mới nhất được xác nhận**.
- Với stream bền vững, theo dõi consumer lag và thời gian từ lúc phát tới lúc xử lý.
- Đối với dữ liệu đòi hỏi freshness chặt, kiểm tra watermark/revision ở nguồn tin cậy theo yêu cầu, thay vì chỉ chờ phát hiện đứt kết nối.
- Định nghĩa độ trễ tối đa chấp nhận được và hành vi khi không thể kiểm chứng.

Không xem “không nhận message trong 5 phút” là bằng chứng đã mất event: có thể hệ thống không có cập nhật nào. Cần heartbeat/đồng bộ mốc hoặc kiểm tra trạng thái kênh, không chỉ đếm số thông báo.

## 5. Chiến lược A: clear L1 khi kết nối bị nghi ngờ hoặc phục hồi

Đây là phương án đơn giản để bắt đầu khi L1 tương đối nhỏ và **Redis L2 được quản lý đúng độ mới**:

1. Ngay khi phát hiện mất khả năng nhận invalidation, **đóng cổng tin cậy L1**.
2. Vô hiệu hóa các entry L1 hiện có; dùng đường đọc fallback có giới hạn trong lúc không đồng bộ.
3. Khi kết nối và điều kiện đồng bộ đã được khôi phục, chỉ mở lại L1 sau khi xác nhận rằng không có khoảng hở chưa được giải quyết.
4. Cho L1 làm nóng dần theo traffic; không ép nạp toàn bộ hot set cùng lúc.

~~~text
On disconnect:
    l1Ready = false
    l1Fence += 1
    l1.invalidateAll()
    readPath = L2_OR_TRUSTED_SOURCE_WITH_LIMITS

On reconnect:
    establishReliableSubscriptionOrVersionBarrier()
    reconcileAnyGapOrClearAgain()
    verifyL2IsAcceptable()
    l1Fence += 1
    l1.invalidateAll()
    l1Ready = true
~~~

**Cảnh báo về thứ tự:** nếu chỉ gọi `invalidateAll` rồi **mới subscribe** lại Pub/Sub, một sự kiện có thể đến **giữa** hai bước và tiếp tục bị bỏ lỡ. Để dùng phương án Pub/Sub + clear, phải thiết lập đăng ký được xác nhận **trước** khi chốt việc clear và mở cổng, đồng thời bảo đảm listener tiếp nhận event trong lúc chuyển trạng thái. Một thiết kế sử dụng stream/phiên bản nguồn tin cậy dễ kiểm chứng hơn việc dựa hoàn toàn vào timing của subscribe.

Ngoài ra, một loader bắt đầu **trước** khi clear có thể hoàn tất **sau** clear và populate L1 bằng giá trị cũ. Vì vậy cần **fence/generation** hoặc cơ chế guarded put, không chỉ một lần `invalidateAll()`.

### Trade-off

| Lợi ích | Đánh đổi |
| --- | --- |
| Không cần biết từng key đã bị bỏ lỡ khi L1 được clear an toàn | Mất hit toàn bộ L1; Redis/DB có thể bị tăng tải |
| Logic phục hồi đơn giản cho L1 nhỏ | Có thể gây stampede sau reconnect |
| Dễ triển khai với Caffeine `invalidateAll` | Chưa giải quyết nguồn L2 stale, event bị mất trước khi vào broker hoặc stale-fill |
| TTL L1 có thể làm dự phòng khi chưa phát hiện disconnect | Không đưa ra giới hạn stale tức thời nếu không có revision check |

Phương án này **không được gọi là bảo đảm nhất quán mạnh**. Nó là giảm rủi ro khi thông báo bị bỏ lỡ, hữu ích nếu freshness SLO có thể chấp nhận khoảng trễ phát hiện và khôi phục.

## 6. Chiến lược B: lưu sự kiện bền vững và replay từ mốc đã xử lý

Nếu mỗi instance phải nhận đủ invalidation khi offline ngắn, dùng một lịch sử có khả năng **replay và checkpoint**: Redis Streams, Kafka hoặc broker tương đương với retention và ACK phù hợp.

Ví dụ sự kiện:

~~~json
{
  "eventId": "f13877e0-e296-45be-9bfd-fcd7f1c26f01",
  "eventType": "ProductMoved",
  "schemaVersion": 1,
  "tenantId": "t17",
  "productId": 42,
  "productRevision": 12,
  "oldCategoryId": 7,
  "newCategoryId": 9,
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

Consumer cần biết **đã áp dụng thành công tới offset nào**, không chỉ “đã đọc message nào”. Trong một consumer đơn giản:

~~~text
lastAppliedOffset = durableCheckpoint(instanceOrSubscription)

loop:
    events = stream.readAfter(lastAppliedOffset)

    for event in events:
        validateSchemaAndScope(event)
        invalidateL2IfThisConsumerOwnsThatResponsibility(event)
        invalidateL1AndAffectedGroups(event)
        persistCheckpointAfterRequiredEffects(event.offset)
        lastAppliedOffset = event.offset
~~~

Nếu process crash sau evict nhưng trước checkpoint, event có thể được xử lý lại. **Evict theo key nên idempotent** để replay an toàn. Nếu handler dùng `INCR generation`, việc lặp lại event có thể tăng generation không cần thiết; cần dedup gắn với side effect đủ nguyên tử, hoặc revision bền vững do nguồn phát cấp sẵn.

### 6.1. Redis Streams không giống Redis Pub/Sub

Redis Streams giữ một chuỗi entry để consumer có thể đọc từ ID xác định khi dữ liệu còn trong retention:

~~~text
XADD cache:invalidations * eventId e-12 tenant t17 productId 42 revision 12
XREAD COUNT 100 BLOCK 5000 STREAMS cache:invalidations 0-0
~~~

Ví dụ `0-0` chỉ để minh họa **đọc từ đầu stream**. Production phải dùng ID/checkpoint đã xác định và đặt retention phù hợp; đọc từ đầu trong hệ thống stream lớn có thể cực kỳ tốn kém. `XREAD` với mỗi reader/cursor riêng có thể cho từng JVM đọc cùng lịch sử; còn `XREADGROUP` trong **cùng một consumer group** phân phối message giữa các consumer để xử lý công việc, **không tự broadcast mỗi message tới tất cả JVM**.

Với Kafka cũng tương tự: các consumer trong **cùng group** nhận các partition được phân công, chứ không bảo đảm mỗi JVM nhận mọi invalidation. Muốn mọi L1 được thông báo, cần thiết kế rõ **subscription riêng theo instance, một nhóm riêng hoặc cơ chế fan-out nội bộ**, chấp nhận chi phí retention/cursor của số lượng instance. Nếu instance được tạo/hủy liên tục, có thể đơn giản hơn khi L1 mới khởi động trống và dùng barrier revision thay vì cố replay lịch sử cho những instance đã không còn tồn tại.

### 6.2. Replay cần bảo đảm không có “khoảng trống thứ hai”

Một quy trình khôi phục từ stream bền vững:

1. Đóng L1 read gate; đánh dấu `CATCHING_UP` và ghi mốc offset cuối **đã apply**.
2. Khởi động lại consumer trên **cùng stream**, đọc tiếp từ offset checkpoint; không tự nhảy sang latest chỉ vì muốn bắt kịp nhanh.
3. Áp dụng invalidation idempotent, kiểm tra event schema, key và nhóm phụ thuộc; chỉ checkpoint sau khi effect bắt buộc được xử lý.
4. Tiếp tục consume tới một **barrier/high-watermark** được lấy từ stream và chứng minh các event trước barrier đã apply.
5. Clear/kiểm tra L1 theo chính sách, xử lý các loader đang chạy bằng fence, rồi mở lại L1; **consumer vẫn phải tiếp tục xử lý event mới** trên cùng luồng, không ngắt giữa replay và live.
6. Nếu không thể replay vì event bị trim, offset mất hoặc scope không rõ, chuyển sang **full L1 invalidate + đối chiếu version nguồn** thay vì coi như đã đồng bộ.

High-watermark phải được định nghĩa theo **đúng phạm vi stream/partition**; không dùng một “offset lớn nhất” để thay thế cho tiến độ của nhiều partition. Trên Kafka, mỗi partition có offset riêng. Mọi barrier đều phải gắn với quy tắc xem một event đã được xử lý đến mức nào trước khi trả L1 hit.

Một cách triển khai đơn giản là **tiếp tục tắt L1 trong suốt replay**; khi đã qua barrier, reset local state và mở lại. Nếu có message tới khi mở gate, chúng phải được listener xử lý theo cùng thứ tự và cơ chế đồng bộ của cache, không có khe hở subscribe/replay mới.

### 6.3. Xử lý retention gap

Nếu một instance mất mạng lâu hơn thời gian broker lưu sự kiện, message cũ có thể bị xóa. Không thể khẳng định “đã replay hết” chỉ vì consumer đọc không thấy gì. Cần:

- Phát hiện checkpoint nằm **ngoài lịch sử còn lại** hoặc broker xác nhận offset không hợp lệ.
- Xóa L1 và đối soát với revision/generation đáng tin cậy; xem lại L2 đã được invalidated độc lập hay chưa.
- Với dữ liệu quan trọng, dùng đường đọc nguồn đủ mới cho tới khi trạng thái phục hồi được chứng minh.
- Ghi metric `replay_gap_detected_total` và cảnh báo, thay vì âm thầm tiếp tục phục vụ cache.

## 7. Chiến lược C: revision/generation đáng tin cậy thay vì phụ thuộc mọi event

Một cách khác là mỗi bản dữ liệu hoặc nhóm key có một **revision/generation** do nguồn tin cậy công bố. Reader chỉ trả L1 hit khi entry thuộc phiên bản đang được chấp nhận.

Ví dụ:

~~~text
authoritativeVersion(product:t17:42) = 12

L1 entry:
  key = product:t17:42
  version = 11
  value = "Bàn phím A"

Reader kiểm version:
  11 < 12 -> L1 entry không hợp lệ, bỏ qua và load lại
~~~

Một biến thể đặt version trực tiếp trong key:

~~~text
product-summary:v2:tenant=t17:id=42:rev=12
~~~

Tác vụ đã nạp bản rev11 chỉ có thể ghi ở namespace rev11, không làm ô nhiễm rev12. Nhưng reader **phải biết revision 12 từ nguồn đủ mới**. Nếu bản thân revision bị cache ở L1 lâu và tiến trình bỏ lỡ invalidation, lỗi vẫn còn.

### 7.1. Điểm đặt version/watermark

Có thể giữ revision trong database hoặc tại Redis nếu Redis được quản lý đủ bền vững và luôn được cập nhật theo thay đổi DB. Hai lựa chọn có khác biệt:

| Nơi kiểm tra | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| DB nguồn | Revision có cùng transaction với dữ liệu | Đọc DB mỗi lần có thể làm mất lợi ích L1 |
| Redis version key được bảo vệ | Kiểm tra nhanh hơn DB | Vẫn thêm RTT; phải xử lý crash DB→Redis, Redis failover/eviction |
| Cache version cục bộ được đồng bộ bằng event | Hit rất nhanh | Khi mất event, revision local cũng có thể cũ |
| Revision theo nhóm | Một version bảo vệ nhiều key list/search | Một lần update có thể invalidate nhóm rộng, tăng miss/entry cũ |

**Không được dựa vào key version Redis có thể bị eviction/reset tùy ý** nếu tính đúng đắn phụ thuộc vào nó. Một version token bị quay lại giá trị trước đó có thể tạo **ABA**: loader cũ thấy token khớp lần nữa và ghi snapshot sai. Nên có revision không tái sử dụng, chính sách phục hồi khi Redis restart và nguồn bền vững làm chuẩn.

### 7.2. Tần suất revalidation của L1

Nếu kiểm revision từ Redis **trên mỗi L1 hit**, cơ chế có thể phát hiện phiên bản mới mà không cần chờ Pub/Sub, nhưng sẽ tốn một RTT mạng mỗi request, làm giảm lợi thế độ trễ của L1. Nếu chỉ revalidate mỗi 5 giây, hệ thống chấp nhận **cửa sổ có thể stale** phụ thuộc chu kỳ, độ trễ truyền version và thời điểm DB commit.

Một thiết kế kết hợp:

- Dùng Pub/Sub hoặc stream để **evict nhanh** trong điều kiện bình thường.
- Giữ TTL L1 ngắn hoặc revalidate revision có chu kỳ **có giới hạn rõ**.
- Khi consumer mất kết nối hoặc xác minh revision thất bại, đóng cổng L1 và dùng đường đọc an toàn.
- Dùng generation/guarded put để ngăn loader nạp trước invalidation ghi sau invalidation.

Mức stale tối đa chỉ được cam kết sau khi đã xét **mọi khoảng hở**: commit→version update, version update→reader kiểm, kết nối lỗi và read replica lag. Chỉ ghi “TTL 5 giây” không tự chứng minh đáp ứng SLO 5 giây.

## 8. Mẫu Java: L1 coherence gate và chống stale-fill trong một JVM

Ví dụ sau minh họa cách **không tin L1 khi đã mất đồng bộ**, đồng thời dùng một `fence` cục bộ để từ chối kết quả nạp bắt đầu trước một lần invalidation. Mã giả định Caffeine `Cache<String, ProductView>` đã được inject; class là một phần của ứng dụng, không bao gồm cấu hình kết nối broker.

~~~java
import com.github.benmanes.caffeine.cache.Cache;

public final class L1CoherenceGate {
    private final Object mutex = new Object();
    private final Cache<String, ProductView> l1;

    private long fence = 0;
    private boolean ready = false; // Mới startup: chưa xác minh đồng bộ.

    public L1CoherenceGate(Cache<String, ProductView> l1) {
        this.l1 = l1;
    }

    public ProductView getIfTrusted(String key) {
        synchronized (mutex) {
            if (!ready) return null;
            return l1.getIfPresent(key);
        }
    }

    public long captureFence() {
        synchronized (mutex) {
            return fence;
        }
    }

    public boolean putIfStillTrusted(
            String key, long observedFence, ProductView loaded) {
        synchronized (mutex) {
            if (!ready || observedFence != fence) {
                return false; // Loader cũ: không populate L1.
            }
            l1.put(key, loaded);
            return true;
        }
    }

    public void onInvalidation(String key) {
        synchronized (mutex) {
            fence++;
            l1.invalidate(key);
        }
    }

    public void onConnectionLost() {
        synchronized (mutex) {
            ready = false;
            fence++;
            l1.invalidateAll();
        }
    }

    public void onVerifiedCatchUp() {
        synchronized (mutex) {
            // Chỉ gọi khi stream/revision/L2 được xác minh theo hợp đồng.
            fence++;
            l1.invalidateAll();
            ready = true;
        }
    }
}
~~~

**Các giới hạn quan trọng của ví dụ:**

- `fence` là **fence cấp toàn JVM**, dễ hiểu nhưng có thể khiến loader của key A bị reject khi key B thay đổi. Production có thể dùng generation theo key/nhóm và lock mịn hơn.
- `synchronized` tạo ranh giới tương đối dễ kiểm chứng giữa `put` và `invalidate` **trong một JVM**; không bao phủ Redis hoặc các JVM khác. Không giữ lock khi truy vấn database/network.
- `getIfTrusted` chỉ khẳng định L1 phù hợp với **trạng thái coherence đã biết tại thời điểm đọc**; event vẫn có độ trễ tới listener, và đây không phải bảo đảm giao dịch tuyến tính với DB.
- `onVerifiedCatchUp` **không tự kiểm chứng** gì; caller có trách nhiệm replay/đối soát, đảm bảo listener vẫn nhận event mới, và chứng minh L2 an toàn trước khi gọi.
- Khi `ready = false`, `getIfTrusted` trả null để bypass L1. Caller phải phân biệt “L1 không đáng tin” với “L1 miss” trong metric và không tự ghi lại L1 qua đường khác.
- Việc tăng `long fence` cần chính sách tránh tràn số trên hệ thống chạy lâu; đây là mô hình học tập, không phải cơ chế fencing bền vững cho toàn cụm.
- Nếu dữ liệu có ràng buộc độ mới chặt, `ProductView` nên mang `revision` và đường populate cần so sánh với watermark nguồn, không chỉ fence local.

### 8.1. Đường đọc phối hợp với gate

~~~text
readProduct(key):
    snapshotFence = l1Gate.captureFence()
    local = l1Gate.getIfTrusted(key)
    if local != null:
        return local

    shared = redisL2.getValidated(key)
    if shared != null:
        l1Gate.putIfStillTrusted(key, snapshotFence, shared)
        return shared  # Chỉ nếu version/projection phù hợp.

    loaded = db.loadFromSufficientlyFreshSource(key)
    publishToL2WithRevisionGuard(key, loaded)
    l1Gate.putIfStillTrusted(key, snapshotFence, loaded)
    return loaded
~~~

Đường này chỉ là **mã giả**. Nếu cache L2 cũng bị mất invalidation và còn value cũ, `getValidated` phải dùng version hoặc freshness rule đáng tin; không trả L2 chỉ vì Redis GET thành công. Nếu `putIfStillTrusted` từ chối, caller phải đánh giá liệu `loaded` còn được phép trả cho request hiện tại hay cần retry theo freshness contract. **Chặn populate sai không tự bảo đảm dữ liệu trả về là mới nhất.**

## 9. Khởi động, disconnect và reconnect: quy trình không tạo thêm khoảng hở

### 9.1. JVM mới khởi động

Một process mới không có các entry cũ trong Caffeine (trừ khi ứng dụng chủ động restore snapshot), nên không nhất thiết phải replay toàn bộ lịch sử invalidation L1 từ trước khi nó tồn tại. Nhưng nó vẫn cần:

1. Thiết lập listener hoặc cơ chế đọc revision theo cách có thể chứng minh không có khoảng hở.
2. Xác minh Redis L2 không tồn tại bản cũ trái với hợp đồng (hoặc thiết kế đường đọc tự đối chiếu version).
3. Đặt L1 `READY` khi điều kiện an toàn được thỏa.
4. Warm L1 có giới hạn tốc độ/concurrency để tránh stampede khi nhiều JVM cùng deploy.

**Không tự bật `READY` trước khi subscription thực sự hoạt động**, rồi mới đi đăng ký listener sau. Nếu dùng broker bền vững, nên có một mốc bắt đầu rõ và tiếp tục consume từ mốc đó.

### 9.2. JVM vẫn phục vụ API nhưng mất connection tới event channel

Đây là trường hợp nguy hiểm hơn restart: Caffeine L1 cũ **vẫn nằm trong RAM**. Khi phát hiện mất kết nối:

- Đánh dấu `SUSPECT` và ngừng trả L1 hit chưa xác minh.
- Tăng fence, clear L1 và chặn loader cũ populate L1.
- Tiếp tục phục vụ qua L2/DB với **circuit breaker, bulkhead, timeout** và giới hạn số loader nếu đường đó được tin cậy.
- Đo thời gian mất kết nối; nếu vượt SLO thì báo động và áp dụng chế độ vận hành an toàn theo nghiệp vụ.

Nếu Redis L2 đồng thời không sẵn sàng, không “fail open” bằng cách trả cache stale tùy tiện cho dữ liệu nhạy cảm. Dữ liệu cho phép stale có thể dùng `stale-if-error` **trong cửa sổ đã công bố**, được kiểm tra minh bạch, không kéo dài vô hạn.

### 9.3. Reconnect

Khi kết nối trở lại, **đừng mở gate trước rồi mới bắt đầu xử lý message**:

~~~text
SUSPECT -> CATCHING_UP:
    pause L1 hits / block old in-flight puts
    establish confirmed stream subscription OR version authority
    replay pending invalidations to barrier / reconcile versions
    verify L2 coherence and event scope
    clear L1, advance local fence
    enable L1 only while listener continues uninterrupted
    monitor lag; fall back to SUSPECT on new failure
~~~

Nếu replay không thể hoàn tất, không được mặc định các key còn hợp lệ. Có thể dùng cách rộng hơn là **clear L1 và bắt đầu từ version barrier đáng tin cậy**, hoặc giữ DEGRADED cho tới khi khôi phục được nguồn kiểm tra.

## 10. Thứ tự event, idempotency và phụ thuộc nhóm

Một event không chỉ ảnh hưởng một key chi tiết. Giả sử sản phẩm 42 di chuyển:

~~~text
E11: Product 42, rev11, category 7 -> 9
E12: Product 42, rev12, category 9 -> 12
~~~

Nếu JVM B bỏ lỡ E11, rồi chỉ nhận E12, việc evict detail 42 và category 9/12 **chưa làm mới category 7**. Thậm chí nếu replay nhận E12 trước E11, listener không được đơn giản bỏ toàn bộ E11 vì `11 < 12` khi E11 vẫn là sự kiện duy nhất mang phụ thuộc category 7.

Yêu cầu event group:

- Mang đủ **tenant, product, nhóm cũ và nhóm mới**, các projection/list/search bị ảnh hưởng, cùng revision/schema version.
- **Evict** theo key/nhóm thường an toàn khi lặp lại. Nếu dùng generation với `INCR` mỗi lần nhận event, duplicate có thể tăng generation vô ích và tiêu tốn RAM.
- Nếu consumer **put/refresh** value từ payload event, phải ngăn snapshot revision thấp ghi đè revision cao bằng một thao tác kiểm tra/ghi nguyên tử.
- Nếu group có nhiều tài nguyên, **productRevision không phải groupRevision**. Đừng bỏ invalidation của một nhóm theo watermark của một sản phẩm khác.
- Trên Redis Cluster, thao tác nhiều key/script phải tuân thủ quy tắc hash slot, không mặc định giao dịch giữa nhiều node là nguyên tử.

### 10.1. Stale-fill race kể cả khi event đã nhận

~~~text
R1 (JVM B): Cache miss -> đọc DB Product rev11; tạm dừng trước put.
W1 (JVM A): DB commit rev12 -> evict Redis và phát invalidation.
B: Nhận event, invalidate L1.
R1: Tỉnh lại, put rev11 vào L1 sau invalidation.
~~~

Nếu không có fence/generation, **entry cũ quay lại** dù B đã nhận đúng event. Vì vậy khôi phục event phải gắn với **guarded put**, không chỉ gọi `invalidateAll`.

Lưu ý ngược lại: một loader bắt đầu **sau** khi L1 đã chuyển sang generation mới nhưng đọc DB replica còn phiên bản cũ vẫn có thể put stale nếu chỉ so sánh generation. Khi yêu cầu mới chặt, dùng `loadedRevision >= requiredRevision` hoặc đọc nguồn đủ mới.

## 11. L2 cũng có thể không nhất quán: xử lý khoảng DB commit → publish

Giả sử quy trình writer là:

~~~text
DB.commit(Product rev12)
process crash
redis.evict(Product 42) chưa chạy
broker.publish(E12) chưa chạy
~~~

Khi đó không chỉ L1 mà cả L2 có thể stale. Dù tất cả subscriber đều kết nối ổn định, **không có event nào để xử lý**.

Một giải pháp bền vững là **transactional outbox**:

~~~mermaid
flowchart LR
    W[Writer] --> TX[DB transaction]
    TX --> UP[Update product + revision]
    TX --> OB[Insert outbox event]
    UP --> CM[Commit]
    OB --> CM
    CM --> RELAY[Outbox relay / CDC]
    RELAY --> BROKER[Durable broker/stream]
    BROKER --> L2[Apply L2 invalidation]
    BROKER --> L1[Fan-out cho L1 các JVM]
~~~

Outbox lưu sự kiện cùng transaction thay đổi dữ liệu, nên process writer chết sau commit vẫn để lại bản ghi cho relay phát khi phục hồi. Tuy nhiên relay có thể publish trùng; consumer phải idempotent, retry an toàn và ACK **sau khi effect bắt buộc đã hoàn tất**. Outbox không biến DB, Redis và mọi Caffeine JVM thành một transaction nguyên tử; vẫn có thời gian trễ giữa commit và các cache được cập nhật.

Với dữ liệu cần read-after-write mạnh, cache-aside + invalidation bất đồng bộ có thể **không đáp ứng**. Cần kiểm tra version trên đường đọc, bypass cache hoặc phối hợp transaction/nguồn dữ liệu theo yêu cầu nghiệp vụ.

## 12. Khi không thể đồng bộ: chọn fail-safe thay vì hồi sinh cache cũ

Một tiến trình phải có chính sách khi broker, Redis hoặc DB không sẵn sàng:

| Tình huống | Phương án bảo vệ | Giới hạn cần nêu |
| --- | --- | --- |
| Mất chỉ Pub/Sub, Redis L2 vẫn đáng tin | Đóng gate L1, bypass sang L2; clear/reconcile trước reopen | L2 phải có đường invalidation đúng và nguồn nạp đủ mới |
| Stream/broker mất kết nối, còn checkpoint | Tắt L1, reconnect và replay từ offset đã apply | Retention đủ; kiểm tra khoảng hở |
| Stream bị trim mất offset | Full clear L1 + xác minh L2/revision, hoặc dùng nguồn tin cậy | Không thể chứng minh replay đầy đủ |
| Redis L2 lỗi nhưng DB còn | Bypass L2 với rate limit/single-flight theo chính sách | Tránh dồn hàng nghìn request lên DB |
| Redis và nguồn kiểm tra đều lỗi | Trả lỗi kiểm soát hoặc stale giới hạn nếu nghiệp vụ cho phép | Không tự trả dữ liệu quyền truy cập/giá nhạy cảm từ cache không xác minh |
| Message lỗi liên tục | Retry/backoff, DLQ có người xử lý, gate tùy mức quan trọng | DLQ không đồng nghĩa invalidation đã xong |
| Evict nhiều key sau reconnect | Rewarm theo hot set, giới hạn tốc độ/concurrency | Tránh stampede và eviction vì thiếu RAM |

### 12.1. Không dùng clear toàn Redis như phản xạ mặc định

Nếu chỉ JVM B bỏ lỡ event, **clear riêng L1 B** thường phù hợp hơn xóa toàn bộ Redis hoặc clear L1 của mọi JVM. Xóa rộng làm giảm hit rate và khiến DB bị nạp lại nhiều hơn. Chỉ invalidate vùng rộng khi không xác định được phạm vi hoặc có bằng chứng Redis L2 không đáng tin, với kế hoạch giới hạn tải nguồn.

### 12.2. Tránh nhân tải khi nhiều instance reconnect

Nếu 20 JVM cùng mất kết nối rồi reconnect, tất cả có thể đồng loạt clear L1 và nạp lại hot key. Dùng:

- **Single-flight trong JVM** cho loader cùng key; `@Cacheable(sync = true)` có thể giúp tùy cache provider nhưng không tự đồng bộ giữa JVM.
- **Distributed rate limit hoặc coordinator** khi Redis/DB không chịu nổi số loader toàn cụm.
- **TTL jitter** khi phù hợp với freshness contract, tránh nhiều key hết hạn cùng lúc.
- **Bounded preload**, không khởi chạy “warm toàn bộ cache” ngay sau reconnect.
- **Caffeine maximumSize/maximumWeight**, Redis `maxmemory` và giám sát eviction/memory.

Một cơ chế tránh stale làm hệ thống sập vì tải nguồn cũng chưa phải thiết kế thành công.

## 13. Đo lường: biết tiến trình đã đồng bộ trở lại bằng cách nào?

Chỉ đếm `invalidation_received_total` không đủ: message nhận được có thể không được apply thành công, message bị mất không hề được đếm, hoặc L1 đang giữ data cũ vì loader ghi muộn.

| Nhóm | Metric | Điều cần biết |
| --- | --- | --- |
| Kết nối | `invalidation_channel_connected`, reconnect count | Instance có giữ được subscription không? |
| Trạng thái | `l1_coherence_state`, thời gian ở SUSPECT/CATCHING_UP | Bao lâu L1 không được tin tưởng? |
| Độ trễ | `commit_to_l1_visible_ms` p50/p95/p99 | Sau DB commit, bao lâu mọi L1 liên quan không phục vụ bản cũ? |
| Stream | consumer lag, `last_applied_offset`, oldest pending age | Replay có bắt kịp thật không? |
| Khoảng hở | `replay_gap_detected_total`, reconciliation result | Có lịch sử nào không thể phát lại không? |
| Side effect | `invalidation_apply_failed_total`, retry count | Evict/advance generation có thất bại? |
| Độ mới | `stale_read_over_slo_total`, sampled revision mismatch | Người dùng có thấy dữ liệu quá cũ không? |
| Cache | L1/L2 hit rate, miss, eviction, Redis used memory | Clear/reconnect ảnh hưởng hiệu quả thế nào? |
| Nguồn | DB reads/giây, connection pool saturation | Bypass/rebuild có gây quá tải DB? |
| Latency | API p95/p99, load duration, timeout | Tail latency có tăng trong lúc phục hồi? |
| Concurrency | stale-fill rejected, in-flight loads, cache stampede | Loader cũ có ghi sau invalidation? |

Với Redis, `keyspace_hits` và `keyspace_misses` là các bộ đếm ở **cấp Redis instance**; cần đo theo ứng dụng hoặc tầng L1/L2 khi có nhiều workload dùng chung. Với Caffeine, `recordStats()` giúp ghi nhận hit/miss/load/eviction nhưng không trực tiếp nói entry có stale hay không.

Đo `commit_to_l1_visible_ms` cần xác định phạm vi và cách kiểm chứng: listener nhận event chưa đồng nghĩa mọi request đang chạy hoặc mọi cache browser/CDN đã hết stale. Không thể suy ra bảo đảm nhất quán chỉ từ broker latency.

Metric không nên dùng `productId` hoặc `eventId` làm label cardinality cao cho mọi request. Trường hợp cần điều tra, lưu trace/log có giới hạn và tránh ghi token, dữ liệu cá nhân hoặc payload nhạy cảm.

## 14. Kiểm thử: ép JVM bỏ lỡ sự kiện thay vì trông vào may rủi

Dựng hai instance A/B cùng Redis L2 và DB, làm ấm entry Product 42 tại cả A lẫn B. Dùng proxy mạng/adapter consumer trong test để **ngắt subscription của B nhưng giữ API B còn hoạt động**.

| Kịch bản | Cách tạo tình huống | Kỳ vọng |
| --- | --- | --- |
| Pub/Sub B offline | Ngắt subscription B, writer A commit rev12 và publish | B không thể tự lấy lại event Pub/Sub cũ sau reconnect |
| B còn HTTP healthy | B mất kênh invalidation nhưng request vẫn đến | Coherence gate chặn L1 cũ khi đã phát hiện SUSPECT |
| Reconnect rồi clear | Kiểm tra lúc subscribe/clear xen nhau | Không tồn tại khe hở khiến event mới bị bỏ lỡ |
| Stream replay đầy đủ | B có checkpoint, offline khi E11/E12 xảy ra | B apply các event còn trong retention trước READY |
| Shared consumer group nhầm cấu hình | A/B dùng cùng một group phân phối | Test phát hiện không phải tất cả JVM đều nhận event |
| Retention bị trim | Giữ B offline quá retention | Phát hiện gap, clear/đối soát hoặc degrade, không âm thầm READY |
| Apply event lỗi | Listener nhận nhưng evict throw | Không checkpoint/ACK như thành công |
| Trùng message | Replay cùng `eventId` hai lần | Evict idempotent; generation không tăng vô hạn |
| Sai thứ tự theo nhóm | E12 đến trước E11, category 7→9→12 | Nhóm 7, 9 và 12 đều không còn stale vượt hợp đồng |
| Stale-fill sau evict | R1 ở B load rev11, A commit rev12, B evict, R1 put | Fence/guard từ chối loader cũ |
| DB replica lag | B fetch L2 miss nhưng replica còn rev11 | Không populate rev11 nếu đã biết required rev12 |
| Redis L2 stale | DB commit xong rồi writer crash trước evict | Outbox/đối soát hoặc đường đọc có version check khôi phục |
| JVM mới khởi động | Caffeine trống, event channel chưa ready | Không warm L1 bằng dữ liệu không xác minh |
| Hàng loạt JVM reconnect | 10 instance cùng clear/warm | Global DB QPS, queue và p99 vẫn trong ngân sách |
| Event liên quan tenant | A cập nhật Product 42 tenant t17 | Không evict nhầm t18; không trả dữ liệu t17 cho t18 |

### 14.1. Test stale-fill có barrier

Không dùng `Thread.sleep` ngẫu nhiên để hy vọng xảy ra race. Với Java, có thể dùng `CountDownLatch`:

~~~java
CountDownLatch oldValueLoaded = new CountDownLatch(1);
CountDownLatch mayPublish = new CountDownLatch(1);

// Trong test loader:
ProductView view = repository.loadFromPrimary("t17", 42L);
long observedFence = l1Gate.captureFence();
oldValueLoaded.countDown();

if (!mayPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting to resume loader");
}

// Thread test đã cho writer commit và chạy invalidation trước bước này.
boolean accepted =
    l1Gate.putIfStillTrusted("t17:42", observedFence, view);
~~~

Thread điều phối đợi `oldValueLoaded`, commit bản mới rev12 và xác nhận listener/guard đã chuyển state, sau đó mới cho `mayPublish.countDown()`. Kỳ vọng `accepted == false` nếu fence thay đổi. Cần test thêm **giá trị API trả về** sau bước đó, không chỉ lời gọi `evict`.

Đoạn test là khung minh họa, cần fixture repository, Spring beans/import và transaction thực. Nếu phương thức test có `@Transactional` mặc định rollback, `@TransactionalEventListener(AFTER_COMMIT)` có thể không chạy; dùng `TransactionTemplate` hoặc điều khiển commit rõ ràng.

### 14.2. Test kết nối và phục hồi phải theo thời gian hữu hạn

Mỗi test nên có timeout và chứng cứ:

~~~text
Given: B đã warm L1 revision 11
When:
  ngắt B khỏi event stream
  A commit revision 12
  B phát hiện mất đồng bộ và đóng L1 gate
  khôi phục stream, replay tới checkpoint/barrier

Then:
  B không trả rev11 quá freshness SLO
  B không mở READY trước khi hoàn tất đối soát
  B phục vụ rev12 sau khi kênh đồng bộ
  số truy vấn DB/Redis khi khôi phục không vượt ngân sách đã đặt
~~~

Nếu bài test chỉ nhìn thấy Redis đã xóa key, nó chưa chứng minh B đã ngừng trả Caffeine L1 cũ.

## 15. Bài thực hành tổng hợp và tự đánh giá

Xây ứng dụng Spring Boot với:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

Cấu hình **hai JVM có Caffeine L1**, một **Redis L2 dùng chung**, database và kênh invalidation có thể chủ động ngắt kết nối trong test.

**Các phần cần hoàn thành:**

1. **Định nghĩa freshness contract:** dữ liệu nào cho phép stale bao lâu; khi broker/Redis lỗi có bypass, giới hạn tải hoặc trả lỗi nào.
2. **Thiết kế event/schema:** tenant, product ID, revision, nhóm cũ/mới, event ID ổn định và thời điểm commit; không chứa token hoặc PII không cần thiết.
3. **Xây L1 coherence gate:** lúc startup/disconnect/lag thì không tin L1; hỗ trợ clear, fence và bật lại sau verified catch-up.
4. **Chọn một chiến lược khôi phục:** Pub/Sub + clear an toàn với giới hạn stale, hoặc stream replay với checkpoint, hoặc revision/generation check ở nguồn tin cậy. Giải thích trade-off latency, độ phức tạp và bộ nhớ.
5. **Đảm bảo L2 đúng:** sau commit có invalidation bền vững, chống loader cũ put trở lại và xử lý event sai thứ tự.
6. **Thử lỗi:** B offline giữa E11/E12, stream hết retention, subscriber reconnect, writer crash sau commit, loader stale-fill, Redis timeout và 10 JVM warm đồng thời.
7. **Đo vận hành:** thời gian commit→L1 visible, số stale read vượt SLO, hit rate L1/L2, p95/p99, DB QPS, số lần replay và memory.

### Câu hỏi tự kiểm tra

- Vì sao một lần xóa Redis L2 không loại entry Caffeine L1 đang nằm trong JVM khác?
- Redis Pub/Sub có phát lại những thông báo B bỏ lỡ khi B offline không?
- Nếu A và B cùng `XREADGROUP` trong một consumer group, mỗi event có đến **cả A và B** không?
- Vì sao chỉ clear L1 **trước khi** subscribe lại có thể tạo một khoảng hở mới?
- Khi checkpoint nằm ngoài retention stream, vì sao không được coi “không thấy event mới” là đã đồng bộ?
- `onVerifiedCatchUp()` phải được gọi sau khi chứng minh điều gì?
- Nếu reader đã đọc revision 11 trước invalidation, điều gì ngăn reader đó put revision 11 sau khi B đã clear?
- Nếu L1 có TTL 15 giây nhưng nạp lại bản stale từ L2 hoặc DB replica, liệu có tự động đảm bảo stale tối đa 15 giây không?
- Khi event ProductMoved 7→9 đến sau event 9→12, vì sao không nên bỏ toàn bộ event cũ?
- Nếu B không thể xác minh revision và dữ liệu liên quan tới quyền truy cập, có được “fail open” bằng L1 stale không?

**Kết luận:** Trong hệ **cache nhiều tầng**, một tiến trình bỏ lỡ sự kiện vô hiệu hóa có thể tiếp tục trả kết quả cũ từ Caffeine dù Redis L2 đã được cập nhật. Cách xử lý đúng không phải chỉ “subscribe lại” mà là **nhận biết lúc không còn đồng bộ, tạm ngừng tin vào L1, replay/đối soát hoặc xác minh revision, chặn loader cũ, rồi mở lại L1 theo một mốc được chứng minh**. Thiết kế đồng thời phải giữ giới hạn tải nguồn, TTL và dung lượng, để DATA_CACHING thực sự giảm độ trễ mà không đánh đổi sự đúng đắn và độ mới của dữ liệu.
