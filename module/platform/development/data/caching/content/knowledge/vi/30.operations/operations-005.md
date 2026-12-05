# Lập phương án quay lui khi khóa hoặc serializer thay đổi

> **Học phần:** DATA_CACHING · **Chương:** Vận hành

Một dịch vụ Spring Boot tra cứu chi tiết khóa học qua Caffeine L1 và Redis L2. Bản phát hành cũ dùng Redis key `course-detail:v4:t17:id735:vi` và giá trị JSON biểu diễn `CourseViewV4`. Bản mới thay key thành `course-detail:v5:tenant17:course735:locale=vi:projection=public`, đổi tên field `priceCents` thành `priceMinorUnits` và chuyển serializer để có envelope mang `schemaVersion`, `sourceRevision`, thời điểm nạp. Canary hoạt động tốt, nên nhóm tăng rollout lên 60%. Nhưng một serializer option sai làm 25% keys mới không thể giải mã. Nhóm rollback application về bản cũ, rồi phát hiện Redis đang chứa những value mà bản cũ không hiểu, L1 một số JVM vẫn có dữ liệu cũ, và sự kiện invalidate chỉ xử lý namespace v5. Một sự cố tưởng là lỗi cache hit ratio trở thành lỗi độ mới, tải nguồn và an toàn dữ liệu.

**Rollback code không đồng nghĩa rollback trạng thái cache.** Cache keys, serialized values, TTL, generation, Caffeine local state và invalidation events có vòng đời độc lập với bản deployment. Khi một phiên bản được hạ xuống, các phiên bản dữ liệu tồn tại trong Redis **không tự quay ngược**; dữ liệu trong database cũng không nên bị đổi theo một thao tác rollback chỉ liên quan cache.

Bài học thuộc module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và ứng dụng Caffeine, Redis, Spring Cache. Trọng tâm ở đây là xây dựng **kế hoạch triển khai, phát hiện lỗi, ra quyết định và quay lui an toàn** khi *key schema* hoặc *value serializer* thay đổi, kể cả khi nhiều phiên bản ứng dụng cùng hoạt động.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt thay **cache key identity**, **cache namespace**, **value schema**, **serialization format**, **codec configuration** và **business source schema**.
2. Lập **ma trận tương thích reader/writer** giữa các bản ứng dụng và dữ liệu cache, từ đó chọn cutover, dual-read, dual-write hay versioned namespace.
3. Xác định rollback target, rollback window, điều kiện dừng, RTO/RPO theo nghĩa phù hợp, freshness budget và source capacity.
4. Thiết kế key có **namespace/schema version, tenant, locale, projection, filter, generation** mà không gây collision hoặc rò rỉ PII.
5. Dùng envelope có `formatVersion`, `sourceRevision`, `loadedAt` và `hardExpiresAt` để chọn đúng value, không tự gia hạn tuổi dữ liệu khi migrate.
6. Tổ chức gradual rollout và rollback qua feature flags/control plane độc lập, bảo đảm old/new code chạy song song mà không đọc nhầm format.
7. Phối hợp Caffeine L1, Redis L2, Spring Cache, invalidation outbox và Redis Cluster khi có hai namespace tạm thời.
8. Chặn stale fill, out-of-order invalidation, replica lag và cache stampede trong lúc cutover/rollback.
9. Xây dashboard, canary, rollback gates, test contract và fault-injection cases có thể kiểm chứng.
10. Viết runbook bao gồm *ai quyết định, khi nào rollback, rollback những gì, bảo vệ nguồn ra sao và xác minh khôi phục thế nào*.

## 2. Mô hình rủi ro: có nhiều trạng thái hơn artifact ứng dụng

~~~mermaid
flowchart LR
    Client["HTTP request"] --> A["App version A hoặc B"]
    A --> L1["Caffeine L1: local entries"]
    L1 --> L2["Redis L2: v4/v5 namespaces"]
    L2 --> DB["DB: source of truth"]
    W["Writer + transaction"] --> DB
    W --> O["Outbox / invalidation"]
    O --> L1
    O --> L2
    Flags["Release flags / config"] --> A
~~~

Cần quản lý các trục trạng thái:

| Trục | Ví dụ | Khi rollback code |
| --- | --- | --- |
| Application version | Spring Boot build A và B | Có thể về A |
| Key format/namespace | `course:v4` và `course:v5` | Cả hai có thể còn |
| Value codec | Generic JSON cũ và typed JSON envelope mới | Không tự chuyển |
| Schema compatibility | `CourseViewV4`, `CourseViewV5` | Reader A có thể không đọc V5 |
| Cache TTL/hard freshness | Old v4 còn 3 phút, new v5 15 phút | Không tự hết hạn cùng lúc |
| Caffeine L1 | Value deserialized từng JVM | Pods cũ/mới chứa bản khác nhau |
| Invalidation generation | `category:g31`, `category:g32` | Event/pointer không rollback |
| Source revision | DB v43 sau commit | **Không được đưa về v42** chỉ vì app rollback |
| Release flags | Read-v5, write-v5, fallback-v4 | Có thể đổi nếu control plane còn hoạt động |
| Shared traffic/topology | Redis shards, clients, HPA replicas | Không theo trạng thái một pod |

**Rollback an toàn** là chuyển các *read/write paths* về một tổ hợp tương thích, không vi phạm quyền, dữ liệu và độ mới. Nếu bản cũ không thể đọc giá trị mới hoặc không biết generation mới, chỉ “redeploy bản cũ” là không đủ.

### 2.1. Đối tượng cần bảo toàn

1. **Correctness:** không trả value cho sai tenant, locale, permission scope hoặc filter.
2. **Freshness:** không phục vụ source revision cũ hơn mức request yêu cầu hoặc quá hard deadline.
3. **Availability:** ứng dụng còn phục vụ được khi cần, nhưng không bypass authorization hoặc đổ tải vô hạn sang DB.
4. **Consistency:** một phiên bản mới không được ghi đè snapshot có version mới bằng loader cũ.
5. **Resource safety:** Redis memory, DB QPS, cache refill, serializer CPU và các retry có giới hạn.
6. **Recoverability:** có thể dừng canary, cô lập namespace hỏng và tiếp tục đọc nguồn một cách có kiểm soát.

### 2.2. Không đồng nhất rollback cache với rollback database

Nếu deployment B đồng thời **migrate DB schema**, thì việc trả app về A chỉ hợp lệ khi A vẫn tương thích DB hiện tại. Bài này nói về quay lui **key/serializer cache**, không khẳng định hệ có thể rollback các transaction đã commit hoặc đảo schema database bằng xóa Redis. Mọi thay đổi DB cần kế hoạch expand/contract và backward compatibility riêng.

## 3. Phân loại thay đổi: thay gì thì mức rủi ro khác nhau

| Thay đổi | Ví dụ | Rủi ro chính | Chiến lược điển hình |
| --- | --- | --- | --- |
| Key prefix | `course:v4` → `course:v5` | Cold misses, orphaned old keys | Namespace cutover |
| Key identity | Thêm `locale`, `tenantId`, `projection` | Collision/sai scope nếu thiếu | V5 key factory, tests |
| Key canonicalization | Sort tags, chuẩn hóa query params | Miss tăng hoặc nhầm query | Version namespace, contract tests |
| Key hash/alias | HMAC secret rotation | Không tìm lại key, phân phối khác | New namespace + bounded transition |
| JSON field rename | `priceCents` → `priceMinorUnits` | Reader cũ thiếu field | DTO compatibility/mapping |
| JSON data type | String ISO date → epoch millis | Deserialize fail/sai nghĩa | New formatVersion + codec |
| Polymorphic serialization | Java typing metadata → explicit type | Type safety/RCE khi sai cấu hình | Bounded allowlist, separate codec |
| Serialization binary | JSON → CBOR/Protobuf | Không đọc được bytes cũ | Versioned key + migration |
| Compression | Plain JSON → compressed payload | Old decoder đọc sai | Envelope codec marker / namespace |
| Encryption at rest | Plain → encrypted value | Key management, wrong decoder | Separate namespace, key rotation |
| TTL/freshness | 60 s → 600 s | Old data được giữ quá lâu | Hard deadline policy |
| Event/pointer generation | g42 → g43 | L1 không nhận event, stale fill | Monotonic revision/fencing |

**Đổi serializer mặc định không phải lúc nào cũng đổi DTO**; một serializer có thể đổi cách encode nulls, type information hoặc numeric values mà mọi field Java vẫn giữ nguyên. Ngược lại, đổi DTO mà giữ codec cũng có thể phá khả năng đọc. Test phải kiểm tra **bytes thực của từng phiên bản**, không chỉ so source-code classes.

## 4. Định nghĩa “quay lui thành công” trước khi phát hành

Một kế hoạch rollback không thể chỉ ghi “nếu lỗi thì redeploy A”. Cần một *rollback contract*:

~~~text
Rollback target:
  App build A vẫn triển khai được trên DB schema hiện tại
  A đọc namespace v4 và codec cũ ổn định

Correctness:
  tenant/locale/projection không trộn
  hard freshness deadline không bị vượt
  không phục vụ permission decision cũ sau revoke

Resource:
  Redis L2 GET/PUT nằm trong budget
  DB source reads/s tăng trong giới hạn
  new v5 keys có TTL và không chiếm memory vô hạn

Operations:
  feature flags được điều khiển từ control plane đáng tin
  rollback chỉ dừng đúng writer/reader v5, không xóa toàn Redis
  alert và audit cho cutover/rollback rõ
~~~

### 4.1. RTO và RPO trong ngữ cảnh cache

- **RTO (Recovery Time Objective):** thời gian mục tiêu để API trở lại mức phục vụ chấp nhận được sau khi quyết định quay lui. Không khẳng định tất cả cache keys đã “khôi phục” trong RTO.
- **RPO (Recovery Point Objective):** thường áp cho dữ liệu lưu trữ bền vững; vì cache có thể dựng lại từ nguồn, hãy định nghĩa riêng **loss of cache warmness**, mức tăng source load và freshness tolerance. Không gọi TTL cache là RPO của database.
- **Freshness budget:** tuổi tối đa của dữ liệu được phép phục vụ theo từng API; khác thời gian rollback.
- **Abort threshold:** giá trị cụ thể p99/error/DB headroom/freshness violation khiến phải dừng phát hành.

Không dùng một ngưỡng tùy tiện cho tất cả cache families. Public catalog chấp nhận stale ngắn có policy khác permission/session/quota.

### 4.2. Điều kiện có thể rollback

Trước deploy B cần xác minh:

~~~text
App A vẫn chạy được với DB và message schema mới?
Cache namespace v4 còn hợp lệ và có thể nạp lại từ nguồn?
Events trong rollback window có cập nhật/invalidate v4?
Có đủ source capacity nếu phần lớn v4 keys đã hết TTL?
Có kill switch chỉ tắt v5 đọc/ghi mà không phá auth?
Codec A có đang gặp dữ liệu mới không được cô lập?
L1 đã được đổi version/cache name hoặc được invalidate an toàn?
~~~

Nếu một câu trả lời là “không biết”, rollback có thể không khả thi tại thời điểm incident; cần chuẩn bị **rollforward/hotfix**, read-through source có giới hạn hoặc hỗ trợ tương thích trước khi cutover.

## 5. Ma trận tương thích reader/writer: quyết định chiến lược

Ký hiệu:

- **A:** ứng dụng cũ, tạo/đọc `K4` + `ValueV4`.
- **B:** ứng dụng mới, có `K5` + `ValueV5`.
- **A+:** bản A đã bổ sung khả năng bỏ qua/đọc định dạng mới an toàn khi cần.
- **Readers:** những pod/worker thực tế đang đọc, kể cả cron/prewarm/event consumer.
- **Writers:** code có thể PUT, refresh, invalidate hoặc bump generation.

### 5.1. Nếu dùng cùng Redis key mà đổi format

| Reader \ Value | V4 bytes | V5 bytes | Hành vi |
| --- | --- | --- | --- |
| A | Đọc được | Thường không chắc | Có thể deserialize lỗi hoặc hiểu sai |
| B | Tùy converter | Đọc được | Nếu không hỗ trợ V4, cold/error |
| A+ | Có thể đọc được hoặc reject typed | Có thể đọc nếu triển khai compatibility | Cần test bytes thật |

Chỉ khi **cả A và B đọc được tất cả giá trị có thể xuất hiện** mới cân nhắc reuse cùng physical key; còn không, hãy tách namespace/codec marker. Việc B xử lý unknown JSON fields không đảm bảo A hiểu field rename hoặc type change.

### 5.2. Nếu tách namespace

| Reader | K4 + ValueV4 | K5 + ValueV5 | Lựa chọn |
| --- | --- | --- | --- |
| A | Đọc/ghi được | Không dùng | Rollback có thể về K4 |
| B | Có thể đọc có điều kiện | Đọc/ghi được | Canary, dual-read an toàn nếu cần |
| A+ | Đọc được | Có thể hiểu V5 nếu hỗ trợ | Bridge release tùy chọn |

Tách namespace tránh **reader A vô tình lấy bytes V5 rồi giải mã bằng codec V4**. Tuy vậy, nó không tự giải quyết TTL, invalidation, sourceVersion, DB load, Redis memory và các event đang chạy.

### 5.3. Thành phần khác cũng là reader/writer

Đừng chỉ kiểm tra HTTP service. Một hệ có thể còn:

~~~text
Spring @Cacheable reader
Prewarm worker / async refresh scheduler
Kafka event consumer xóa cache
Batch report job và admin task
Redis Lua/Function publish
Caffeine L1 invalidation subscriber
CDN/HTTP cache nếu response policy phụ thuộc backend
Shadow reader / migration verifier
~~~

Mỗi thành phần cần nằm trong **compatibility matrix** và deployment order. Một worker cũ tiếp tục publish K4 sau khi B đã cutover có thể tạo stale entries nếu không có version fence.

## 6. Chọn chiến lược: namespace mới, dual-read hay dual-write?

### 6.1. Phương án mặc định an toàn: namespace versioned + lazy fill

~~~text
Before:
  A reads/writes course:v4:...

Canary:
  B reads/writes course:v5:... (new format)
  A continues course:v4:...

Rollback:
  Route traffic back to A, stop K5 writes/reads
  A reads/fills K4 from authoritative source
~~~

Ưu điểm: ít rủi ro decode nhầm, dễ cô lập namespace hỏng, không đòi thay bytes cũ tại chỗ. Nhược điểm: **cold-start**, memory nhân đôi trong một thời gian, invalidation phải duy trì trên cả paths và nguồn cần đủ capacity.

### 6.2. Dual-read: chỉ khi compatibility được chứng minh

Pattern:

~~~text
Try K5 -> if valid, serve.
If K5 MISS:
  optionally read K4 -> decode V4 -> validate scope/version/age
  convert semantic DTO -> V5
  publish K5 only if sourceVersion/generation remain valid
If neither valid:
  bounded load authoritative source
~~~

**Không fallback K4 chỉ vì K5 có decode error mà không ghi alert/quarantine.** Với lỗi serializer, fallback có thể giảm tác động tới user nhưng phải **phân biệt ERROR và MISS**; không che sự cố khiến phát hành B tiếp tục. K4 chỉ được dùng nếu business cho phép độ mới của value và old key chứa đầy đủ context của request.

### 6.3. Dual-write: lựa chọn tốn kém và có nhiều race

~~~text
source load / domain event
  -> write K4 with serializer V4
  -> write K5 with serializer V5
~~~

Lợi ích: rollback về A có thể giữ K4 ấm. Rủi ro: nhân đôi bytes/network, hai PUT không atomic, một PUT lỗi, format mapping mất trường, stale writes sau invalidation, TTL lệch, secret exposure và writer cũ/ mới đua nhau. Không chọn dual-write chỉ vì nghe như “zero downtime”; phải tính write amplification và reconciliation.

**Với dữ liệu chỉ là derived cache, thường chấp nhận cold cache hoặc prewarm có ngân sách hơn là duy trì dual-write phức tạp.** Nếu business cần rollback nóng tức thì, dual-write có thể phù hợp với policy và tests đầy đủ.

### 6.4. Shadow-read

B có thể đọc K5/shadow decode để kiểm chứng nhưng **không phục vụ** result từ shadow khi chưa xác nhận. Tránh double-load nguồn trên mỗi request và tránh shadow instrumentation kéo Redis/DB quá tải. Ghi mismatch qua **hệ aggregate đã loại PII**, không log toàn V4/V5 payload.

### 6.5. Không rewrite key tại chỗ như mặc định

Một lệnh `RENAME` giữa K4 và K5 không chuyển JSON V4 thành JSON V5; Redis `DUMP/RESTORE` cũng không tự nâng cấp business schema. Các lệnh thao tác nhiều keys hoặc qua slots Redis Cluster còn có giới hạn riêng; thay vì “đổi tên toàn Redis” trong production, cân nhắc lazy refill/versioned namespace theo lifecycle.

## 7. Key schema phải đủ khác biệt nhưng vẫn giữ đúng identity

Ví dụ key factory:

~~~text
course-detail:v5:
  tenantAlias=<opaque>
  courseId=<canonical>
  locale=vi-VN
  projection=public
  generation=43
~~~

Một physical key có thể được encode thành một chuỗi không xuống dòng như `course-detail:v5:tX:c735:vi-VN:public:g43`. Ví dụ dùng alias thay email hoặc tenant name ở dạng raw. Những thành phần trong cache key phải phản ánh **tất cả dimensions làm thay đổi result** nhưng tránh dữ liệu nhạy cảm thô.

### 7.1. Kiểm tra identity trước hiệu năng

| Dimension | Nếu bỏ sót | Test |
| --- | --- | --- |
| Tenant | Lộ dữ liệu chéo tenant | Hai tenant cùng courseId |
| User/audience | Chia sẻ private result sai quyền | Hai principal khác quyền |
| Locale/currency | Trả sai ngôn ngữ/đơn vị | vi/en, VND/USD |
| Projection | Public/private DTO trộn | Summary/detail |
| Filter/sort/page | Query cache collision | Deep page, sort variants |
| Schema version | Reader dùng sai codec | A/B mixed traffic |
| Source revision/generation | Stale fill | Commit v43 sau load v42 |

**Không tăng hit ratio bằng cách bỏ dimension cần thiết.** Một key không đúng có thể tạo “hit” rất nhiều nhưng trả dữ liệu sai.

### 7.2. Canonicalization phải được version hóa

~~~text
tags=[2,5] và tags=[5,2] -> cùng query nếu tags là một tập
sort=popular và default sort=popular -> cùng query nếu semantics đúng
locale=vi và locale=vi-VN -> KHÔNG mặc nhiên cùng representation
tenantId khác nhau -> KHÔNG được gộp
~~~

Khi thay cách canonicalize, key identity thực tế có thể đổi. Không để A và B cùng namespace mà dùng hai hàm key khác nhau không rõ; dùng contract tests, versioned namespace và đo cold misses.

### 7.3. Redis Cluster hash tags

~~~text
course:{tenant17}:v5:c735
course:{tenant17}:v5:c736
~~~

Hai key cùng `{tenant17}` map cùng Redis hash slot. Điều này có thể cần cho atomic multi-key protocol, nhưng gây hot slot khi tenant lớn. Khi thay prefix/hashtag trong migration, theo dõi per-primary skew, không chỉ hit ratio. Đừng giả định đổi tên key không ảnh hưởng phân phối trên Redis Cluster.

### 7.4. Không dùng key version làm auth

Biết K5 hoặc dùng HMAC alias không cho phép client tự truy cập resource. App vẫn phải xác minh tenant/permission trước mỗi cache hit. Rollback phải giữ nguyên bảo vệ này ngay cả khi v4 code có logic cũ.

## 8. Định dạng value có version và provenance

Nên phân biệt ba loại phiên bản:

1. **Format/codec version:** bytes được mã hóa bằng JSON/CBOR/Protobuf, compression/encryption như thế nào?
2. **Business projection schema version:** những field trong course DTO có nghĩa gì?
3. **Source revision/generation:** phiên bản dữ liệu nguồn và phạm vi invalidation nào là hiện hành?

Ba con số này có thể tăng **khác nhau**. Đổi từ JSON sang CBOR không làm business record mới hơn; DB revision v43 không chứng minh codec đang ở version 5.

### 8.1. Envelope minh họa

~~~json
{
  "formatVersion": 2,
  "projectionSchema": "CoursePublicV5",
  "tenantAlias": "t_opaque_17",
  "sourceRevision": 43,
  "generation": 8,
  "loadedAt": "2026-12-05T03:00:00Z",
  "softExpiresAt": "2026-12-05T03:01:00Z",
  "hardExpiresAt": "2026-12-05T03:02:00Z",
  "value": {
    "id": 735,
    "title": "Redis cơ bản",
    "priceMinorUnits": 199000
  }
}
~~~

Đây là **schema ví dụ**, không phải payload Redis cố định. Nếu `formatVersion` nằm bên trong JSON nhưng serializer mới chuyển thành binary, decoder phải biết **đủ thông tin để chọn codec trước khi parse JSON**: có thể dựa trên key namespace, magic header hoặc content-type metadata tin cậy. Không thể kiểm tra trường JSON trong một blob mà reader hoàn toàn chưa giải mã được.

### 8.2. Các bất biến của envelope

~~~text
entry.tenantScope == request.authenticatedTenantScope
entry.projection == requestedProjection
entry.schema supported by reader
entry.sourceRevision >= request.requiredMinRevision (nếu có)
entry.generation == currentSelectedGeneration
now < entry.hardExpiresAt
entry.loadedAt <= now (+ clock skew tolerance có chủ đích)
entry.value passes semantic validation
~~~

Không dùng `hardExpiresAt` một mình để bỏ qua permission revocation; một cache chứa quyết định quyền có thể cần authoritative epoch/short freshness khác public catalog. Nếu sourceVersion thiếu hoặc không đủ tin cậy, không đánh dấu data “fresh” chỉ vì JSON parse thành công.

### 8.3. Không reset tuổi khi V4 → V5

~~~text
T0      V4 source-loadedAt, hardExpiresAt=T0+120s.
T0+90s  B đọc K4 và chuyển V4→V5.
T0+90s  B không được tự set hardExpiresAt=T0+210s.
T0+120s Entry đã đạt hard age, cả B và A phải ngừng serve.
~~~

Cache refill dựa trên một **entry được chuyển đổi** không giống đọc lại source. Giữ original loadedAt/sourceRevision và giới hạn Redis TTL của K5 theo **remaining lifetime**; nếu cần TTL mới dài hơn, phải load/verify authoritative source theo contract.

### 8.4. Physical TTL và logical hard deadline

Redis `EXPIRE 120` có thể bắt đầu từ lúc K5 được PUT. Nếu đó là value đã 90 giây tuổi, TTL 120 giây mới khiến Redis còn value quá hard deadline. Có thể:

~~~text
physicalTtl = min(configuredCacheTtl, hardExpiresAt - now)
if physicalTtl <= 0 -> do not cache/serve
~~~

Client vẫn phải kiểm tra envelope hoặc đáp ứng version/epoch contract trên hit. Đồng hồ các JVM có thể lệch; kiểm tra đồng bộ thời gian và policy tolerance, không tự nới hạn mức mà business không cho phép.

### 8.5. Không tin envelope do tenant/user cung cấp

Metadata như `sourceRevision` và `tenantAlias` phải được tạo/xác minh bởi source/ứng dụng, không lấy nguyên JSON request của client làm cache envelope. Nếu attacker sửa field revision để “nâng” độ mới, reader có thể nhận dữ liệu sai. Validation và authorization là bước bắt buộc dù payload đã được serialize.

## 9. JSON backward compatibility: “đọc được” chưa chắc “đúng nghĩa”

Ví dụ:

V4 semantic shape:

~~~json
{
  "id": 735,
  "priceCents": 19900,
  "currency": "USD"
}
~~~

~~~json
{
  "id": 735,
  "priceMinorUnits": 19900,
  "currency": "USD",
  "displayPrice": "$199.00"
}
~~~

Một JSON reader với `ignoreUnknown=true` có thể bỏ `priceMinorUnits` và để `priceCents=0`, khiến code tiếp tục chạy nhưng **tính giá sai**. Thành công về mặt deserialize **không đồng nghĩa** compatible về semantics. Cần mapping tường minh và validation các fields bắt buộc.

### 9.1. Tương thích tiến/lùi

- **Backward reader compatibility:** B đọc bytes do A ghi và hiểu đúng nghĩa.
- **Forward reader compatibility:** A đọc bytes do B ghi và hiểu đúng nghĩa.
- **Full mixed-version compatibility:** mọi reader đang chạy có thể đọc dữ liệu mà mọi writer đang chạy có thể publish trong transition.

JSON hỗ trợ unknown fields nhưng không tự giải quyết renamed fields, required defaults, enum variants, numeric precision, null-vs-absent hoặc changed timezone. Binary schema registry cũng chỉ kiểm tra một phần cú pháp, chưa bảo đảm semantic compatibility.

### 9.2. Test các giá trị ranh giới

~~~text
0 vs missing price vs null
integer lớn vượt giới hạn Java int
double/BigDecimal precision & rounding
timestamp time zone và daylight saving
empty list vs null list
unknown enum mới
polymorphic DTO có subtype mới
non-ASCII title, escaped characters
serialization compression/cipher metadata mismatch
payload từ phiên bản app cũ thực tế
~~~

Đừng lấy một JSON mẫu đẹp chứa đủ field làm toàn bộ contract test. Test nên dùng **golden bytes được tạo bởi codec A/B** (có kiểm tra nguồn/tính ổn định), không chỉ gọi serializer và deserializer của cùng build B rồi tuyên bố hỗ trợ A.

### 9.3. Không dùng Java native deserialization cho dữ liệu tùy ý

Không dùng `ObjectInputStream` hoặc Jackson polymorphic default typing quá rộng để “đọc được mọi type cũ”. Điều này có thể mở gadget/deserialization vulnerabilities khi value bị kiểm soát hoặc tampered. Ưu tiên DTO typed, allowed schema IDs, giới hạn payload size/depth và xác thực nguồn dữ liệu. Một rollback plan **không được giảm bảo mật** để cứu decode.

## 10. Java codec registry có giới hạn

Một interface ví dụ:

~~~java
public interface CacheValueCodec {
    byte[] encode(CacheEnvelope<?> envelope);
    DecodedEnvelope decode(byte[] bytes) throws CacheDecodeException;
}

public record DecodedEnvelope(
    int formatVersion,
    String projectionSchema,
    long sourceRevision,
    long generation,
    Instant hardExpiresAt,
    Object value
) {}
~~~

Đây là **giao diện minh họa**, không phải production-ready: trong implementation nên dùng typed sealed variants hoặc mapper có validation theo projection, thay vì trả `Object` tùy ý cho business layer.

### 10.1. Chọn codec theo namespace hoặc magic bytes

~~~text
if keyNamespace == course:v4:
    bytes -> V4JsonCodec -> CourseViewV4 -> validate

if keyNamespace == course:v5:
    bytes -> V5EnvelopeCodec -> CourseViewV5 -> validate

unknown namespace/format:
    return UNSUPPORTED_FORMAT
    do not fall back to Java arbitrary-object deserialization
~~~

Không dùng một thử nghiệm decode V5 bị fail rồi liên tục thử mọi codec có thể (guessing) trên bytes độc hại. Chỉ cho phép một tập codec biết trước và budget CPU/payload để tránh tài nguyên bị cạn.

### 10.2. Chuẩn hóa lỗi đọc cache

~~~java
sealed interface CacheLookupResult<T>
    permits CacheHit, CacheMiss, CacheUnavailable,
            CacheUnsupportedFormat, CacheInvalidEnvelope {}

record CacheHit<T>(T value) implements CacheLookupResult<T> {}
record CacheMiss<T>() implements CacheLookupResult<T> {}
record CacheUnavailable<T>(String errorClass)
    implements CacheLookupResult<T> {}
record CacheUnsupportedFormat<T>(int formatCode)
    implements CacheLookupResult<T> {}
record CacheInvalidEnvelope<T>(String reasonCode)
    implements CacheLookupResult<T> {}
~~~

Các records/code minh họa Java 17+, không bao gồm package/imports và các adapters thực. **MISS khác ERROR/UNSUPPORTED_FORMAT/INVALID_ENVELOPE**. Một invalid envelope có thể cần evict/quarantine hoặc bypass nguồn có giới hạn, nhưng không biến thành `404 Not Found` hoặc tự cache `null`.

### 10.3. Lỗi deserialize có thể tạo stampede

Nếu mọi K5 entry đều hỏng, mỗi request GET dẫn tới decode error rồi cùng đi DB, làm DB bùng tải. Cache adapter nên có:

~~~text
bounded Redis timeout/error classifier
per-key single-flight (same scope & revision)
global source bulkhead
short circuit / negative diagnostic cache for known corrupt bytes
safe bypass / reject when source budget exhausted
~~~

Thay vì log raw payload, ghi `formatVersion` (khi xác minh), error taxonomy, family, size bucket, traceId. Không mặc định xóa tất cả Redis keys để tránh corruption, vì Redis có thể chứa session/limiter/lock namespaces quan trọng.

## 11. Spring Cache: cache name và key/codec là một phần của hợp đồng

Trong Spring Cache:

~~~java
@Cacheable(
    cacheNames = "courseDetailV4",
    key = "@courseKeyFactory.v4(#tenantId, #courseId, #locale)"
)
public CourseViewV4 getCourseV4(
        long tenantId, long courseId, String locale) {
    return repository.loadV4(tenantId, courseId, locale);
}
~~~

Khi đổi sang B:

~~~java
@Cacheable(
    cacheNames = "courseDetailV5",
    key = "@courseKeyFactory.v5(#tenantId, #courseId, #locale)"
)
public CourseViewV5 getCourseV5(
        long tenantId, long courseId, String locale) {
    return repository.loadV5(tenantId, courseId, locale);
}
~~~

`CourseViewV4/V5` và repository là types minh họa. **Tên cache khác nhau** giúp định hướng codec/namespace riêng trong CacheManager nếu được cấu hình đúng. Đừng chỉ đổi tên annotation mà quên Redis key prefix, serializer, L1 cache name, TTL và invalidation consumer. Cũng đừng cho hai methods trên phục vụ chung một public API bằng cách chọn tùy tiện giữa hai version mà không có routing/validation policy.

### 11.1. Một key factory có testable contract

~~~java
public final class CourseKeyFactory {
    public String v4(long tenantId, long courseId, String locale) {
        return "course-detail:v4:t" + tenantId
             + ":id" + courseId + ":" + normalizeLocale(locale);
    }

    public String v5(long tenantId, long courseId, String locale) {
        return "course-detail:v5:tenant=" + tenantId
             + ":course=" + courseId
             + ":locale=" + normalizeLocale(locale)
             + ":projection=public";
    }

    private String normalizeLocale(String value) {
        return Locale.forLanguageTag(value).toLanguageTag();
    }
}
~~~

Đây là code giáo dục: cần validate `locale` đầu vào, quyết định default hợp lệ, xử lý tenant alias/PII, thêm source generation và các dimensions thực sự ảnh hưởng DTO. Key `tenant=17` có thể phải dùng alias có khóa nếu tenant ID nhạy cảm. Với data private, **không** dùng cùng public key factory rồi tin rằng auth sẽ tự phân biệt người dùng.

### 11.2. RedisCacheManager/RedisCacheConfiguration

Có thể cấu hình riêng serializer/TTL/prefix theo cache name. Ví dụ cấu trúc ý tưởng:

~~~java
RedisCacheConfiguration v5Config =
    RedisCacheConfiguration.defaultCacheConfig()
        .computePrefixWith(name -> "lp:" + name + "::")
        .entryTtl(Duration.ofMinutes(2))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(v5RedisSerializer));

Map<String, RedisCacheConfiguration> byName = Map.of(
    "courseDetailV5", v5Config);

RedisCacheManager manager = RedisCacheManager.builder(connectionFactory)
    .withInitialCacheConfigurations(byName)
    .build();
~~~

Đây là **khung cấu hình minh họa** theo Spring Data Redis API tương ứng, giả định `v5RedisSerializer`/`connectionFactory` đã được khởi tạo và imports đầy đủ. V4 có thể được cấu hình ở CacheManager khác hoặc một registry với prefix/codec riêng. Nếu `computePrefixWith` dùng `name` thì key thực sẽ chứa cả `courseDetailV5::` và key expression; cần kiểm tra **physical key output** để tránh version prefix trùng hoặc vô tình cùng namespace.

### 11.3. Caffeine L1 và Redis L2 không tự ghép thành pipeline

`CompositeCacheManager` thường tìm một cache theo tên ở danh sách managers, không tự thực hiện `Caffeine → Redis → DB` read-through. Nếu có multi-level caching, nên có **explicit Cache port/decorator** để kiểm soát hit/miss/error/codec, invalidation và rollback. Nếu code dùng `@Cacheable` trên một RedisCacheManager, Caffeine L1 phải được tích hợp có chủ đích, không được đoán là tự tồn tại.

### 11.4. Self-invocation có thể che regression

Một lời gọi `this.getCourseV5(...)` từ cùng bean trong proxy mode có thể bỏ qua `@Cacheable`. Khi test migration, gọi qua Spring bean/proxy từ context; nếu test khởi tạo service bằng `new`, nó không xác nhận cache name/serializer đã được áp dụng. Cần integration test actual Spring configuration.

### 11.5. CacheErrorHandler và rollback policy

`CacheErrorHandler` có thể phân biệt GET/PUT/EVICT/CLEAR; không nên nuốt mọi lỗi mà không có metrics/nguồn dự phòng. Đặc biệt, **EVICT lỗi sau DB commit** không đồng nghĩa DB transaction rollback. Nếu writer commit rồi invalidation v4/v5 thất bại, cần outbox/durable intent và freshness fences, không chỉ trả HTTP 503 khiến client retry một write đã commit.

## 12. Cache port rõ ràng cho dual-read có điều kiện

Khi rollout phức tạp, explicit service logic dễ review hơn annotation:

~~~java
public record CacheReadRequest(
    long tenantId,
    long courseId,
    Locale locale,
    Long requiredMinRevision
) {}

public interface VersionedCourseCache {
    CacheLookupResult<CourseViewV5> readV5(CacheReadRequest req);
    CacheLookupResult<CourseViewV4> readV4(CacheReadRequest req);
    void putV5IfCurrent(CacheReadRequest req,
                        CourseViewV5 value, long sourceRevision);
}

public interface AuthoritativeCourseSource {
    CourseSnapshot loadAtLeast(CacheReadRequest req);
}
~~~

`CacheLookupResult` là typed outcome ở phần 10; `CourseSnapshot`/`CourseViewV4/V5` là DTO cần định nghĩa. Một service có thể dùng state machine:

~~~text
authenticate + authorize request
read current generation/revision requirement
if readV5 enabled:
    outcomeV5 = cache.readV5(req)
    if valid HIT: return
    if ERROR/UNSUPPORTED_FORMAT: record and follow approved policy
if legacyReadFallback enabled:
    outcomeV4 = cache.readV4(req)
    if valid HIT and mapping is semantically lossless
       and sourceRevision/generation satisfy request:
         map to V5, optionally PUT V5 conditional
         return
if source budget available:
    load authoritative source, validate minRevision
    put current namespace conditionally
    return
else:
    eligible stale / controlled rejection according to business policy
~~~

**Đây là pseudocode**, không tự cung cấp distributed CAS, authorization hoặc rate limiter. `legacyReadFallback` phải có thời hạn và được bật khi dữ liệu V4 vẫn **đúng scope/đủ mới**, không biến legacy cache thành nguồn sự thật.

### 12.1. Source of truth là nơi bảo vệ tính đúng đắn

Nếu mapping V4 → V5 không đủ thông tin để dựng value đúng (ví dụ V5 có field `availabilityPolicy` chỉ xuất hiện sau bản mới), **không** tự đặt default gây thay đổi semantics. Hãy read source để xây DTO V5, chấp nhận cold miss có giới hạn.

### 12.2. Không cho legacy fallback bỏ qua auth

Một V4 key cũ thiếu tenant/permission dimension không thể dùng làm fallback cho private result dù TTL còn. “Đọc cũ để rollback nhanh” chỉ hợp lệ khi **key identity của V4** đã bao gồm mọi dimension cần thiết và snapshot vượt qua current auth/version check. Nếu không, tắt fallback.

### 12.3. Cache error và decode error phải được nhìn thấy

~~~text
V5 MISS  -> normal source/legacy fallback
V5 ERROR -> operational problem, alert, fallback only if permitted
V5 INVALID_ENVELOPE -> quarantine/invalidate scoped key, do not serve
V5 UNSUPPORTED_FORMAT -> likely version mismatch; rollback/disable path
V4 HIT + expired hard age -> not eligible for serving
~~~

Nếu mọi error đều được nuốt thành miss, dashboard có thể báo **cache hit ratio thấp** thay vì chỉ ra **serializer incompatibility**; deploy tiếp có thể làm lỗi lan rộng.

### 12.4. Đồng bộ giữa hai cache levels

Nếu L1 v5 lấy value từ Redis v4 qua adapter, không thể chỉ copy object rồi reset local TTL. L1 entry phải mang `sourceRevision` và hard deadline của bản nguồn; các pod cũ/mới phải nhận invalidation đúng family/generation. SourceVersion/hardAge vẫn được check trên cache hit nếu business yêu cầu.

## 13. State machine triển khai: đưa rollback vào thiết kế từ đầu

~~~mermaid
stateDiagram-v2
    [*] --> PREPARE
    PREPARE --> SHADOW: Contract tests PASS
    SHADOW --> CANARY: Decode/semantic checks PASS
    CANARY --> EXPAND: SLO + correctness PASS
    EXPAND --> STABILIZE: Gradual rollout PASS
    STABILIZE --> RETIRE: Rollback window closed
    SHADOW --> ROLLBACK: Error threshold
    CANARY --> ROLLBACK: Error threshold
    EXPAND --> ROLLBACK: Error threshold
    STABILIZE --> ROLLBACK: Before retirement, if supported
    ROLLBACK --> RECOVER: Freeze new path
    RECOVER --> PREPARE: New corrective release
~~~

Các state là quy trình logic; **không phải** một state machine được Spring/Redis tự cung cấp. Nên lưu runbook/owner, release markers và flags với audit; nếu control plane phụ thuộc Redis đang lỗi, cần một phương thức điều khiển độc lập hoặc phương án deploy code để tắt path hỏng.

### 13.1. PREPARE — mở rộng compatibility, không đổi traffic ngay

- Đọc toàn bộ key/serializer contracts A/B và golden bytes.
- Định nghĩa cache families, TTL, source revisions, event ownership.
- Thêm format-aware error taxonomy và metrics nếu chưa có.
- Kiểm tra A vẫn chạy trên DB/message schemas hiện hành.
- Đảm bảo old namespace còn được invalidate trong rollback window.
- Benchmark Redis memory/DB source capacity nếu cả K4/K5 cùng tồn tại.
- Chuẩn bị feature flags, canary cohort, rollback artifacts và ownership.

### 13.2. SHADOW — kiểm tra thực tế nhưng không phục vụ result mới

Trong một sample có giới hạn, B dựng/đọc V5 và so với authoritative domain projection hoặc V4 được xác minh. Ghi **mismatch class/count**, không log PII/value. Không duplicate toàn bộ source queries, vì chính shadow mode có thể gây tải.

### 13.3. CANARY — một tỷ lệ traffic nhỏ

Ví dụ 1% traffic public catalog đọc/ghi V5, 99% vẫn A/K4. Nếu cần, cô lập canary bằng routing ổn định theo một cohort đã kiểm soát; không dựa vào session sticky nếu pod có thể chuyển khi rollout. Monitor:

~~~text
decode_success_rate_v5
unsupported_format_rate
semantic_mismatch_count
correctness/freshness violations
API p95/p99, 5xx, Redis GET/PUT timeouts
source QPS, pool wait, cache fill rate
Redis memory/eviction/slot skew
outbox/invalidation lag v4 and v5
~~~

### 13.4. EXPAND — tăng có kiểm soát

~~~text
1% -> 5% -> 20% -> 50% -> 100%
~~~

Các tỷ lệ là ví dụ, không phải policy mặc định. Giữa các mức cần có thời gian quan sát đủ mẫu, xác minh source headroom và key/serializer compatibility; không tiến lên nếu có lỗi correctness ngay cả khi p99 đẹp. Có thể tách flag **write-v5** và **read-v5** để tránh đưa traffic mới vào một namespace chưa nạp đủ; thứ tự cụ thể tùy chiến lược và phải có rollback gates.

### 13.5. STABILIZE — chờ vượt rollback window

Ngay cả sau 100% B, **chưa xóa compatibility bridge** nếu khả năng quay về A còn là yêu cầu. Duy trì TTL/invalidation protocol cho v4 trong khoảng đã cam kết, đo Redis memory và lượng consumers cũ. Chuẩn bị migration cleanup có điều kiện thay vì xóa tập trung.

### 13.6. RETIRE — kết thúc tương thích theo quyết định rõ

Chỉ bỏ V4 codec, old key readers/writers và dual invalidation khi:

1. Không còn pod/job/consumer A hoặc A+ cần V4.
2. Rollback target sang A không còn được hứa, hoặc đã có bridge mới.
3. Old V4 keys đã hết TTL/được xử lý theo retention và quyền.
4. Metrics cho old reads/writes về ngưỡng kỳ vọng và được quan sát đủ.
5. Security/privacy và operational owners duyệt removal.

Sau `RETIRE`, **rollback về A có thể không còn an toàn**; runbook cần ghi điều đó thay vì luôn đưa “redeploy old version” làm phương án.

## 14. Các flag nên tách và kết hợp thế nào?

Một cấu hình logic:

~~~yaml
cacheMigration:
  courseDetail:
    primaryReadNamespace: v4
    writeNamespace: v4
    legacyReadFallback: false
    shadowDecodeV5Sample: 0.00
    v5TrafficPercent: 0
    allowV4WritesDuringRollbackWindow: true
    enableVersionFence: true
~~~

Đây **không phải** cấu hình chuẩn Spring Boot; các fields chỉ minh họa một cơ chế release control. Không dùng một flag mơ hồ `cache.enabled=false` nếu tắt cache có thể làm nguồn quá tải. Mỗi trạng thái flag phải được validate để tránh “read K4 nhưng write K5 và không có fallback” hoặc “read V5 bằng V4 serializer”.

### 14.1. Bảng trạng thái đề xuất

| Mode | Read path | Write path | Mục đích |
| --- | --- | --- | --- |
| `OLD_STABLE` | K4 | K4 | Baseline/rollback |
| `SHADOW` | K4 trả response; V5 chỉ kiểm thử | K4; V5 shadow có budget nếu cần | Kiểm tra codec/mapping |
| `CANARY_V5` | K5, fallback K4 chỉ khi được phép | K5; K4 tùy rollback warmness | Rollout có giới hạn |
| `NEW_STABLE` | K5 | K5 | Phục vụ B |
| `ROLLBACK_OLD` | K4 hoặc bounded source fallback | Chỉ K4 có version fence | Khôi phục A |
| `SOURCE_PROTECTED` | Cache hit hợp lệ, bounded fallback | Best-effort theo policy | Bảo vệ nguồn khi cold miss storm |

**Một state không thay application version compatibility.** Nếu các pod A không hiểu flag mới, feature flag chỉ có tác dụng ở B; rollback code phải giữ path A đã được test. Với rollout nhiều region, cần tránh hai controllers cùng ghi flags mâu thuẫn.

### 14.2. Cấu hình cũng có version/ownership

Quyết định điều khiển có thể được ghi:

~~~text
cacheMigrationDecision:
  changeId: CHG-2026-075
  approvedBy: platform-oncall
  rolloutEpoch: 8
  mode: ROLLBACK_OLD
  effectiveAt: 2026-12-05T04:10:00Z
~~~

Đây là ví dụ audit/logical record. Không chứa secrets hoặc thông tin cá nhân. `rolloutEpoch` giúp phát hiện một quyết định cũ đến muộn; nơi lưu control plane phải có cơ chế cập nhật có thứ tự tin cậy. Không dùng Redis cache optional làm authority duy nhất của emergency rollback switch khi chính Redis đang outage.

## 15. Rollback không chỉ là một bước: ra quyết định theo loại lỗi

| Triệu chứng | Nguyên nhân có thể | Hành động đầu tiên | Sau đó |
| --- | --- | --- | --- |
| V5 deserialize fails | Format/codec mismatch | Ngừng mở rộng, bypass K5 có kiểm soát | Rollback read path, fix serializer |
| V5 mapping sai giá tiền | Semantic contract sai | Dừng phục vụ V5 ngay | Quarantine namespace, fix source mapping |
| V5 keys tạo hot Redis slot | Hash tag thay đổi | Dừng rollout vùng ảnh hưởng | Tối ưu slot/key policy |
| Source QPS tăng mạnh | Cold K5, không có prewarm | Bảo vệ DB/bulkhead | Giảm traffic V5, staged warm |
| Redis memory đầy | K4+K5 cùng tồn tại | Đánh giá maxmemory/eviction | Giảm double write, TTL cleanup |
| Invalidation chỉ áp V5 | V4 stale trong rollback | Dừng serve V4 nếu không bảo đảm | Restore old invalidation/version gate |
| L1 stale sau chuyển flag | Caffeine local state | Versioned cache name/epoch gate | Rolling recycle an toàn |
| Redis timeout/failover | Provider outage, chưa chắc codec | Circuit breaker/bounded fallback | Không xóa cache hàng loạt |
| Permission stale | Revoke chưa propagate | Fail-safe/authoritative gate | Incident correctness, không đơn thuần rollback |

**Một rollback trigger cần ưu tiên correctness.** Với dữ liệu public cho phép stale 60 giây, p99 tăng có thể cho phép giảm traffic rồi canary lại. Với permission decision sai, không chờ đủ 1.000 samples mới dừng path không an toàn.

### 15.1. Phân biệt rollback và rollforward

Rollback về A hợp lệ khi A tương thích DB/event schemas, K4 có thể nạp lại/verify, old invalidation còn hoạt động và source headroom đủ. Nếu A thiếu một security fix quan trọng hoặc đã không đọc được DB schema hiện hành, **không** redeploy A chỉ vì nó từng ổn. Có thể cần **rollforward hotfix B'**, tắt K5, đọc authoritative source có giới hạn hoặc bridge reader tạm thời.

## 16. Invalidation trong cửa sổ hai phiên bản

Một DB write thành công có thể thay result được cache trong K4 **và** K5. Nếu event consumer B chỉ invalidate K5, các pod A sau rollback có thể trả K4 stale dù Redis vẫn khỏe. Do đó kế hoạch rollback phải xem **write/invalidation protocol** như một hợp đồng, không phải việc phụ sau deploy.

### 16.1. Timeline sai

~~~mermaid
sequenceDiagram
    participant W as Writer B
    participant DB as PostgreSQL
    participant E as Event consumer B
    participant R as Redis
    participant A as App A (rollback)
    W->>DB: UPDATE course v43
    DB-->>W: COMMIT
    W->>E: CourseChanged(rev43)
    E->>R: DEL K5 only
    Note over R: K4 still contains v42
    A->>R: GET K4
    R-->>A: v42 HIT
    Note over A: stale read after rollback
~~~

Trong cửa sổ rollback, consumer cần có khả năng invalidate/advance generation cho **cả những namespaces đang được phép phục vụ**, hoặc reader K4 phải kiểm tra authoritative revision/epoch trên mỗi hit khi business yêu cầu strong freshness. Một global DEL không có scope không phải giải pháp.

### 16.2. Outbox giữ ý định invalidation

~~~text
BEGIN DB TRANSACTION
  UPDATE course SET source_revision = 43 WHERE id = 735
  INSERT outbox(eventId, tenant, entityId, revision=43,
                affectedDependencyGroups)
COMMIT

Consumer(s):
  dedup event by stable eventId
  apply generation/revision monotonically
  evict or logically invalidate K4 and K5 (where still served)
  notify Caffeine L1 in app A and B
  record pending/retry/lag
~~~

Đây là pseudocode. Outbox bảo đảm **ý định thay đổi được lưu cùng DB transaction**, không bảo đảm mọi cache entry bị xóa tức thời; cần theo dõi lag và freshness contract. Hãy test duplicate/out-of-order events và consumer restart.

### 16.3. Đừng để stale loader fill sau invalidation

~~~text
T0 Loader A read DB revision42, paused.
T1 Writer B commits revision43.
T2 Consumer invalidates K4 and K5 / advances gen8.
T3 Loader A resumes, attempts PUT K4 revision42.
T4 App A (rollback) reads K4.
~~~

Nếu T3 được phép, T4 có thể trả v42 dù invalidation ở T2 đã thành công. **Chỉ xóa key** không đủ để chống stale fill. Cần version/generation fencing ở publish path, immutable versioned keys với active pointer đáng tin, hoặc authoritative version check theo SLO. Test race bằng barriers, không dựa vào sleep may rủi.

### 16.4. Old code không hiểu event mới

Nếu event B đã đổi tên fields, consumer A có thể không parse được event khi rollback. Cần:

- Event schema backward compatibility trong rollback window.
- Một consumer bridge có thể nhận cả event forms.
- Expand/contract: thêm optional fields trước, chỉ remove khi readers cũ đã retired.
- Golden event payload tests ở cả A/B.

Không chỉ test Redis key/value serializer mà bỏ qua serializer của **invalidation messages**.

### 16.5. Chọn namespace mới không đồng nghĩa bỏ ngay invalidation cũ

Trong chiến lược **K5 primary, K4 rollback-ready**, dù A không còn phục vụ nhiều traffic, K4 vẫn có thể được đọc sau một click rollback. Nếu K4 không được invalidate trong suốt 2 ngày và TTL của entry là 7 ngày, K4 có thể sai nghiêm trọng. Hoặc giữ K4 cập nhật/invalidate theo policy, hoặc xác định rollback sẽ **bypass K4 và load authoritative source**, không lấy cache cũ làm nơi “khôi phục”.

## 17. Fencing: version của dữ liệu không quay lui theo code

### 17.1. So sánh version khi publish

~~~text
Candidate: sourceRevision=42, generation=7
Current:   sourceRevision=43, generation=8

Candidate phải bị reject trong active namespace.
~~~

Nếu code A sau rollback không biết `sourceRevision` mới, có thể cần adapter/bridge hoặc tách K4 hoàn toàn và không cho A publish value cũ trái generation. Không khẳng định `SET NX` sẽ giúp: key vừa bị xóa thì `NX` cho phép **stale fill**.

### 17.2. Redis atomic compare không thay transaction DB

Một Lua script hoặc Redis Function có thể kiểm tra generation/value current và publish atomically **trong một Redis shard/slot** khi keys liên quan nằm đúng slot. Nhưng nó không tạo transaction với PostgreSQL. Nếu source đọc từ replica đang trễ, một snapshot v42 có thể bị gán loadedAt hiện tại; chỉ check TTL mới không chứng minh đủ mới.

### 17.3. Monotonic generation và rollback

**Rollback ứng dụng không được giảm business generation**. Nếu pointer đã tiến từ g7 lên g8 do DB commit, A rollback phải tiếp tục dùng ít nhất g8 hoặc bypass cache mà A không hiểu. “Đặt flag generation về g7 cho giống code A” có thể tái sử dụng keys stale.

### 17.4. Owner token không phải fencing token

Một Redis lease có random owner token để compare-and-delete khi release, nhưng chủ cũ vẫn có thể tiếp tục ghi khi lease hết hạn. Fencing cần thứ tự đáng tin (epoch/revision) ở nơi nhận write; đừng coi một UUID ngẫu nhiên là giá trị monotonic. Nếu nguồn cấp sequence không bền vững khi failover/restore, thiết kế recovery để không chấp nhận sequence lùi.

## 18. Caffeine L1 và ứng dụng đa phiên bản

Caffeine giữ object deserialized trong heap của **từng JVM**. Khi nhiều pods A/B cùng hoạt động:

~~~text
Pod A1: Caffeine courseDetailV4 -> CourseViewV4 rev42
Pod B1: Caffeine courseDetailV5 -> CourseViewV5 rev43
Pod A2: cold L1; Redis K4 -> may contain v42
Pod B2: cold L1; Redis K5 -> v43
~~~

Rollback không tự xóa L1 của các JVM còn sống. Đặc biệt, nếu một **feature flag đổi codec/namespace trong cùng process** nhưng cache name vẫn giữ nguyên, L1 có thể chứa object từ chế độ trước và tạo ClassCastException hoặc semantic mismatch.

### 18.1. Version riêng cho cache name L1

~~~text
courseDetailV4 (Caffeine A)
courseDetailV5 (Caffeine B)
~~~

L1 names hoặc typed cache instances tách biệt giúp tránh dùng cùng object representation; tuy vậy cần:

- Cấu hình đúng manager/adapter.
- Bounded heap và lifecycle dọn old caches.
- Invalidation subscriber còn biết cả v4/v5 trong transition.
- Không giữ old L1 data quá `hardExpiresAt`.

### 18.2. Rolling deployment và việc gán traffic

Một HTTP request có thể vào A hoặc B tùy load balancer. API response schema phải tương thích client; không thể chỉ chăm chăm codec của Redis mà để A/B trả hai kiểu HTTP không tương thích. Nếu canary routing theo cohort, kiểm tra retry/failover có thể chuyển cohort giữa pods; đọc từ shared Redis namespace phải tương thích.

### 18.3. Pod HPA có thể tăng nguồn tải đột ngột

Khi rollout B, mỗi pod mới có L1 cold. 20 pods mới đồng loạt nạp hot keys từ Redis, hoặc nếu K5 cold, cùng đi DB. Source budget cần tính **toàn fleet**, không chỉ per-instance semaphore. Trong rollback, dừng B pods và khởi động nhiều A pods cũng tạo cold wave tương tự.

### 18.4. Không tự clear tất cả Caffeine L1 để “đồng bộ”

Một `invalidateAll()` đồng loạt tại 100 pods có thể khiến Redis/DB nhận burst lớn. Nếu correctness yêu cầu, thực hiện family-scoped invalidation theo epoch/generation; staged restart/prewarm và source load limits. Đừng dùng local eviction như bằng chứng mọi clients đã thấy current revision.

### 18.5. Heap dumps khi debug serializer

Caffeine có thể giữ DTO cá nhân/credentials tùy cache family. Heap dump, logs và exception traces cần được bảo vệ như data copy; không đưa raw value vào shared dashboards/tickets để chẩn đoán lỗi serializer.

## 19. Redis Cluster và memory khi hai namespace tồn tại

### 19.1. Tính chi phí memory

Giả sử trước migration:

~~~text
K4: 6 million entries × average 1.5 KiB ≈ 8.6 GiB payload
K5: 6 million entries × average 2.2 KiB ≈ 12.6 GiB payload
Combined payload ≈ 21.2 GiB
~~~

Các con số chỉ tính **payload xấp xỉ** (6 triệu × KiB), chưa gồm Redis key overhead, allocator fragmentation, replicas, AOF/RDB, network, client buffers và Caffeine copies. Peak memory có thể lớn hơn nhiều. Không lập kế hoạch chỉ dựa vào average payload sau compression; đo phân phối p95/p99 và `used_memory` thực.

### 19.2. Eviction policy có thể làm hỏng cả rollback

Nếu Redis gần `maxmemory`, dual-write K4/K5 có thể kích hoạt eviction, khiến cả cache v4/v5 đều cold; tỷ lệ DB reads tăng và rollback về A không cứu source. Cần memory headroom và admission/TTL policy. Nếu cùng Redis chứa session/limiter/lock, maxmemory eviction có thể gây hậu quả lớn hơn cache miss; tách failure domains khi phù hợp.

### 19.3. Bảo vệ việc cleanup namespace cũ

Không dùng:

~~~redis
KEYS course-detail:v4:*
FLUSHALL
~~~

Những lệnh/approach này không phù hợp làm runbook chung trên production: `KEYS` có thể tốn tài nguyên khi keyspace lớn, `FLUSHALL` có thể xóa session/limiter/lock và dữ liệu khác. Ưu tiên TTL tự hết, versioned namespace retire, hoặc `SCAN` có giới hạn phạm vi/budget và `UNLINK` có throttling theo quyền vận hành khi cần.

### 19.4. SCAN không cho snapshot nhất quán

`SCAN` cho phép iteration theo cursor, có thể lặp/không bao phủ các thay đổi concurrent theo semantics của Redis; `COUNT` là hint, không phải hard cap. Không dùng scan trong request hot path hoặc chuyển mọi key/value về application để phân loại. Với cleanup, ghi checkpoint, giới hạn QPS/bandwidth, monitor Redis CPU/p99 và hỗ trợ abort/resume.

### 19.5. Resharding thay đổi failure domain

Đổi hash tag trong key factory có thể chuyển traffic sang slot/primary khác; rollout một phần có thể giảm hoặc tăng skew. Nếu một tag bao toàn tenant, nhiều hot keys có thể cùng slot. Đo **per-primary ops, CPU, network, latency và source effects**, không chỉ average cluster memory.

## 20. Tính ngân sách nguồn khi K5 cold và rollback về K4

Giả sử hệ có **20.000 GET/s**, trước migration:

- Caffeine L1 hit 80%.
- Trên 20% requests L1 miss, Redis K4 hit 90%.
- Mỗi L2 miss cần một source read nếu không có coalescing.

Source loads/s cơ sở:

\[
20{,}000\times(1-0.80)\times(1-0.90)=400/s.
\]

### 20.1. Nếu K5 mới chỉ hit 10% trên L1 misses

Giả sử canary pods có L1 hit tạm 80% và K5 conditional hit 10%:

\[
20{,}000\times0.20\times0.90=3{,}600/s.
\]

Source QPS tăng **9 lần** so với baseline theo mô hình này. Với canary 5% traffic thì tải nguồn tăng thêm từ nhóm canary xấp xỉ:

\[
0.05\times(3{,}600-400)=160\text{ extra source reads/s}.
\]

Vì vậy chọn canary traffic percentage phải xét source headroom, không chỉ API latency. Các phép tính giả định traffic/hit ratio giống giữa cohorts và mỗi miss tạo một load; thực tế có single-flight, retries, warmup và query mix khác nhau.

### 20.2. Khi rollback A, liệu K4 còn ấm?

Nếu K4 không được ghi hoặc không được duy trì/invalidate trong 30 phút trong khi TTL vật lý chỉ 2 phút, phần lớn K4 keys cũ đã hết hạn. Về A sẽ tạo **cold-start** gần như triển khai lần đầu. Rollback về old namespace **không miễn phí**.

Có hai kế hoạch:

1. **Giữ K4 tương thích/ấm đúng mức trong rollback window** bằng invalidate/write qua protocol được kiểm soát; chấp nhận memory/CPU cost.
2. **Chấp nhận K4 cold:** dùng source bulkhead, rate limiting, single-flight, prewarm theo top keys, retry budget và graceful degrade; không phụ thuộc vào stale K4 cũ.

### 20.3. Global source cap

Giả sử DB còn headroom **1.000 reads/s**. Rollback cold có thể muốn 4.000 reads/s; mọi miss không thể tự vào nguồn. Nếu 10 app instances mỗi instance có 100 source permits, tổng có thể tới 1.000 concurrent queries — khác hẳn 1.000 reads/s. Cần đo query duration/CPU/IO, đặt global budget có tính autoscaling và sử dụng admission control phù hợp.

### 20.4. Little's Law chỉ là kiểm tra sơ bộ

\[
L=\lambda W.
\]

Với 1.000 loads/s và mỗi query trung bình 100 ms, số in-flight trung bình khoảng 100 trong trạng thái ổn định. Không suy “100 connection là an toàn”; p99, contention, burst và connection pool của service khác đều ảnh hưởng. Benchmark source bằng query mix thật và chừa capacity cho write-critical traffic.

### 20.5. Phục hồi có giới hạn

~~~text
Redis K4/K5 transition:
  no unbounded read-through to DB
  per-key single-flight
  global source bulkhead
  short Redis timeout
  no unlimited retry
  warm top hot keys in batches
  budgeted prewarm, not all keys at once
  monitor DB pool wait and API p99
~~~

Tăng hit ratio mới không phải mục tiêu duy nhất; một chiến lược rebuild mà không giữ freshness/tenant scope có thể tạo data corruption hoặc rò rỉ dữ liệu.

## 21. Quan sát riêng hai namespace và hai codec

Khi rollout/rollback, metric server-wide `Redis keyspace_hits` hoặc tổng Spring cache hit ratio **không phân biệt K4/K5**. Cần metrics ở application/cache adapter:

| Metric đề xuất | Dimension có giới hạn | Câu hỏi |
| --- | --- | --- |
| `cache_read_total` | family, namespace, outcome | V4/V5 bao nhiêu HIT/MISS/ERROR? |
| `cache_decode_total` | codec, format, result | V5 decode failures đang tăng? |
| `cache_decode_duration_seconds` | codec, result | Serializer có chậm không? |
| `cache_semantic_mismatch_total` | family, mismatch class | Golden/shadow result khác gì? |
| `cache_write_total` | namespace, outcome | Dual-write có lệch success không? |
| `cache_read_fallback_total` | from, to, reason | Đang dùng bao nhiêu legacy fallback? |
| `cache_source_load_total` | family, query class | Cold miss đẩy tải xuống nguồn? |
| `cache_source_load_duration_seconds` | query class | p95/p99 nguồn thay đổi? |
| `cache_invalidations_total` | family, namespace | Sự kiện đang áp vào cả K4/K5? |
| `cache_invalidation_lag_seconds` | family, namespace | Độ trễ từ commit đến cập nhật? |
| `cache_stale_fill_rejected_total` | family, namespace | Có race loader cũ? |
| `cache_entry_age_seconds` | family, bucket | Có phục vụ quá freshness không? |
| `cache_payload_size_bytes` | namespace, size class | V5 có tăng payload nhiều? |
| `cache_migration_mode` | family, mode | Fleet đang ở trạng thái gì? |
| `cache_migration_read_share` | namespace | Bao nhiêu traffic thực đang đi V5? |
| `api_duration_seconds` | route, outcome | API p99 ảnh hưởng user ra sao? |
| `redis_client_error_total` | command class, error class | Provider lỗi hay codec lỗi? |
| `source_pool_wait_seconds` | pool/source class | DB đang quá tải? |

Các metric names là **đề xuất**, không khẳng định Spring Boot/Micrometer/Redis auto-expose cùng tên. Không thêm raw Redis key, email, token, user ID hoặc exact tenantId vào labels: vừa gây cardinality cao vừa lộ data. Dùng bounded enums cho `namespace=v4|v5`, `result=ok|unsupported|invalid|timeout`.

### 21.1. Mẫu số phải rõ

~~~text
v5_decode_error_rate =
  v5 decode errors / actual v5 decode attempts

v5_cache_hit_ratio =
  valid v5 hits / successful v5 cache lookups

legacy_fallback_fraction =
  requests served via v4 fallback / requests eligible for v5 path

source_read_amplification =
  source read executions / eligible HTTP requests
~~~

Lỗi Redis GET timeout là **cache ERROR**, không phải MISS. Decode lỗi có thể xảy ra **sau Redis GET HIT về mặt protocol** nhưng trước business-valid hit; nên đo Redis transport outcome riêng với application validation outcome.

### 21.2. Tỷ lệ đủ mẫu

Với canary 1%, chỉ 100 requests trong 5 phút có thể không đủ đánh giá p99 hoặc rare schema variant. Cần xác định số samples, tần suất các DTO variants và test các edge cases bằng fixture/traffic được kiểm soát. Không dùng “không thấy lỗi trong 2 phút” như bằng chứng mọi serialization path tương thích.

### 21.3. Phân biệt performance và correctness alarms

Một value sai giá tiền nhưng deserialize được vẫn tính `decode=OK`. Cần **semantic validation**, golden fixtures, shadow comparison và tests ở source boundaries. Cache migration success không chỉ là `exceptionRate≈0`.

### 21.4. Low-level Redis metrics có giới hạn

`INFO commandstats` và `keyspace_hits/misses` là số liệu theo node/command, không tự phân rã namespace. `SLOWLOG` có thể chứa raw key/arguments và chủ yếu giúp điều tra thời gian server execution; không thay client p99 hay decode duration. Cần instrumentation riêng ở adapter để quan sát từng K4/K5.

## 22. Alert và ngưỡng rollback có thể hành động

Một rollout gate ví dụ cho **public course details** (số minh họa, cần benchmark và phê duyệt):

~~~text
Immediate abort:
  wrong-tenant result detected
  sourceVersion regression
  security/permission freshness violation
  confirmed semantic mismatch in price/availability

Sustained abort candidates:
  v5 invalid/unsupported decode > 0.5% trên đủ mẫu
  canary API p99 > SLO liên tục và khác baseline rõ
  source reads/s > approved incremental budget
  Redis used_memory approaches protected headroom
  invalidation lag > freshness budget
  error/timeout rate increases above approved threshold

Observation:
  v5 hit ratio thấp nhưng DB vẫn còn budget
  one-off decode failure của corrupt pre-existing key
  expected warm-up misses
~~~

Không đem các ngưỡng trên áp thẳng vào production. Với violation bảo mật/correctness, một case thật đã được xác minh có thể đủ để **ngừng** rollout dù phần trăm rất nhỏ. Với traffic thấp, thresholds dạng percentage cần min sample count/absolute count.

### 22.1. Định nghĩa abort owner và quyết định rõ

~~~text
Change owner: Cache platform team
Incident commander: On-call lead
Security/freshness sign-off: Data & security owner
Rollback capability: canary flag + last known compatible artifact
Stop condition: explicit gates, observable from dashboards
Communication: incident channel + status update
Audit: who changed mode, when, why
~~~

Không để flag “đã bật từ tuần trước” nhưng không ai biết ai có quyền tắt. Một thay đổi liên quan quyền/PII cần owner chuyên môn; SRE metrics chỉ là một phần của quyết định.

### 22.2. Dashboard cho trạng thái hỗn hợp

~~~text
Release marker: A 40% / B 60%
Reading: K4 39% / K5 61% / bypass source 0%
Writing: K4 success/s, K5 success/s and errors
Decoding: V4 OK/error; V5 OK/error and mismatch class
Freshness: source revision requirement, invalidation lag
Capacity: Redis memory, network, evictions and per-primary CPU
Source: DB reads/s, pool wait, queries and CPU
User impact: HTTP 2xx/4xx/5xx, p95/p99, required-minVersion failures
~~~

Nếu canary routing không ổn định, phần trăm A/B deploy không tương ứng read share của K4/K5; đo **thực tế** tại cache boundary.

## 23. Runbook trước phát hành: chuẩn bị khả năng rollback

### 23.1. Preflight tĩnh

1. Ghi bản A, bản B, commit/tag và phụ thuộc DB/event schemas.
2. Xác định khác biệt key factory, namespace, DTO, codec, compression, TTL, serializer config.
3. Lập compatibility matrix cho app HTTP, prewarm worker, event consumer, admin cache tools.
4. Chứng minh old app A còn chạy được với database hiện hành hoặc ghi rõ rollback bị cấm.
5. Lập kế hoạch memory/DB headroom khi hai namespaces cùng sống.
6. Chọn chiến lược: namespace cutover, conditional dual-read, carefully tested dual-write hay source fallback.
7. Xác định rollback window và điều kiện RETIRE V4.

### 23.2. Test release candidate

~~~text
Golden bytes from A -> reader B (nếu dual-read)
Golden bytes from B -> reader A (nếu shared physical key)
K4/K5 key identity and tenant isolation tests
Semantic equality across representative DTOs
Hard TTL age and sourceVersion/generation checks
Redis Cluster slot mapping / no accidental hot tag
Spring CacheManager actual codec/prefix and Caffeine L1 tests
Event serializer A/B and outbox replay tests
Single-flight, failover, fallback load budget tests
~~~

Lưu fixtures có dữ liệu giả, không copy production tokens/PII vào test repository. Golden bytes cần bảo đảm được tạo bằng **codec thật của mỗi phiên bản** để bắt regression do thư viện thay đổi default.

### 23.3. Đường điều khiển đã thử

Trước khi đưa traffic, thử trên staging/production-like environment:

- Chuyển từ `OLD_STABLE` → `CANARY_V5`.
- Dừng canary lập tức bằng flag.
- Cho old reader đọc lại K4 hoặc bypass nguồn trong budget.
- Kiểm tra app A vẫn hoạt động sau B đã PUT V5.
- Test bộ công cụ xử lý sự cố (alerts, rollback permissions, runbook access).

### 23.4. Tránh làm mọi thứ trong một release

Đổi key naming, DTO schema, codec JSON→binary, Redis topology, Spring Boot version, Caffeine TTL và DB schema **cùng một lúc** làm khó cô lập nguyên nhân và rollback. Nếu có thể, triển khai theo bước expand/contract:

~~~text
Release A+:
  add schema-aware reader/metrics, no behavior change

Release B1:
  new K5 namespace, same semantic DTO where possible

Release B2:
  new codec/projection within K5, tests/pass gates

Release B3:
  retire V4 after rollback window closes
~~~

Chuỗi trên là ví dụ; lựa chọn phụ thuộc hệ thống. Mục tiêu là có **một biến quan trọng thay đổi** cho mỗi canary để có khả năng quy kết lỗi.

## 24. Runbook quay lui khi canary đã phát sinh cache V5

Khi một gate vi phạm và quyết định rollback đã được người có quyền đưa ra:

### 24.1. Bước 0 — xác minh khả năng quay lui

~~~text
Current DB/event schema compatible with A?
Last known safe artifact A available?
K4 stale risk and invalidation coverage understood?
Source headroom for cold K4 estimated?
Current incident caused by codec or Redis outage?
Security/freshness gate still enforced after rollback?
~~~

Nếu A không tương thích hoặc K4 có thể stale nguy hiểm, **không** blindly route toàn traffic về A. Chọn tắt V5 + bounded authoritative source hoặc hotfix/bridge. Việc này cần được xác định trước deployment, không tự tìm cách sau khi user data đã bị lộ.

### 24.2. Bước 1 — freeze/stop new path

1. Ngừng mở rộng B canary, tắt new V5 reads trên các pod có hỗ trợ flag.
2. Ngừng new V5 writes/prewarm/shadow background jobs phù hợp; không được vô hiệu hóa invalidation cần thiết cho các phiên bản đang còn serve.
3. Ghi audit thời điểm quyết định và rollout epoch.
4. Không xóa Redis K5 ngay: để phục vụ điều tra và tránh gây thêm tải không cần thiết; cô lập namespace qua routing.

### 24.3. Bước 2 — định tuyến sang path tương thích

Nếu A được chứng minh tương thích:

~~~text
route traffic from B to healthy A gradually
preserve session/auth and API compatibility
check K4 entry validity/version/tenant scope
if K4 invalid/missing:
    bounded source fallback
    refresh K4 only via approved codec/epoch
~~~

Không ép toàn bộ requests về A cùng một lúc nếu cold cache có thể bùng nguồn; dùng staged ramp và source budget. Đừng hạ authorization standards chỉ vì B lỗi.

### 24.4. Bước 3 — đối soát invalidation

1. Kiểm tra DB commit revisions trong incident window.
2. Kiểm tra outbox backlog/event consumer status.
3. Reconcile K4 generation/active pointers; không quay generation về số cũ.
4. Xóa/đánh dấu không dùng các K4 values không chứng minh được freshness khi cần.
5. Kiểm tra Caffeine L1 ở A pods đã cập nhật version hoặc được invalidated có scope.
6. Bảo đảm loader v42 không thể publish sau v43 dù key K4 từng bị xóa.

### 24.5. Bước 4 — bảo vệ nguồn

~~~text
enable source bulkhead and deadlines
single-flight per key
rate-limit prewarm and expensive queries
protect write-critical DB capacity
monitor source reads/s, pool wait and p99
reduce traffic ramp if headroom erodes
~~~

Không bật “DB fallback vô hạn” rồi gọi đó là fail-open an toàn. Nếu source bão hòa, chặn/degrade theo API contract; public catalog có thể có stale-if-error giới hạn, nhưng permission/security decision không được stale ALLOW tùy tiện.

### 24.6. Bước 5 — xác minh phục hồi

~~~text
Decoder A sees no unsupported bytes on K4.
All production readers use supported key/codec pair.
No cross-tenant/projection collisions.
Required sourceRevision and hardExpiresAt are satisfied.
Outbox/invalidation lag within SLO.
API error/p99 and source load recover.
Redis memory/evictions stable.
No old V5 writer still publishing into active namespace.
~~~

Đặt đủ điều kiện quan sát trong một cửa sổ có traffic đại diện. Không đánh dấu “rollback complete” chỉ vì rollout tool báo pods A đã đạt 100%.

### 24.7. Bước 6 — hậu kiểm

Giữ các artifacts/mismatch stats cần thiết theo policy, xác định nguyên nhân serializer và compatibility gap, tạo test regression, đánh giá memory/DB extra cost, cập nhật runbook. V5 keys có TTL vẫn có thể nằm Redis đến lúc expire; không cần cleanup phá hủy ngay.

## 25. Lựa chọn khôi phục trong những tình huống khó

### 25.1. K4 đã hết hạn

**Không** kéo expired/stale K4 lên để giảm DB load nếu quá hard deadline. Chọn source fallback có giới hạn, staged prewarm và kiểm soát tail latency. Nếu DB không chịu được, giảm traffic/giới hạn chức năng theo policy thay vì tự phục vụ dữ liệu sai.

### 25.2. V5 bytes có lỗi nhưng K4 vẫn tốt

Dừng B read path, quay A/K4 nếu K4 vẫn được invalidate đúng. Không deserialize V5 bằng V4 codec. Nếu đã phát hiện K4 thiếu các update vừa commit, phải đối soát trước khi phục vụ.

### 25.3. Cả K4 và K5 bị stale do event backlog

Rollback code không sửa được correctness; cần xử lý outbox/epoch, chặn cached reads thuộc scope bị ảnh hưởng hoặc route authoritative source khi có thể. Khi source cũng không đáp ứng được hợp đồng, trả lỗi có kiểm soát.

### 25.4. Redis memory gần ngưỡng

Dừng dual-write/shadow nonessential và prewarm, theo dõi `used_memory`, eviction, replica memory/network. Không phát `FLUSHALL`; nếu cleanup là cần thiết, chỉ namespace cũ đã được xác định không còn readers, dùng bounded job có audit/abort.

### 25.5. B phát hành kèm DB schema breaking change

Không rollback trực tiếp A nếu A không đọc được DB hiện tại hoặc bỏ sót security changes. Ưu tiên hotfix B', bridge adapter hoặc làm rollback DB qua migration plan riêng nếu đã được phê duyệt và không làm mất dữ liệu đã commit. Không coi cache rollback là transaction rollback.

### 25.6. Một Redis shard quá tải sau đổi key hash tag

Ngừng mở rộng writer/reader gây hot slot, điều tra distribution. Không tự reshard toàn cluster khi chưa xác minh tác động; chuyển một slot chỉ chuyển hot key nếu không giảm demand. Cân nhắc L1, read model, key grouping và capacity được kiểm soát.

### 25.7. Credential/PII lọt vào key hoặc logs trong migration

Không chỉ rollback app: cần incident security/privacy, ngừng raw key logging/admin export, đánh giá logs/traces/backups, rotate/revoke credentials đã bị lộ nếu cần. Đừng copy raw token vào ticket để chứng minh. Các key versioned có thể giữ dữ liệu tới TTL/backup lifecycle.

## 26. Ma trận kiểm thử bắt buộc trước rollout

Một bản migration không hoàn thành chỉ vì `serialize(value)` rồi `deserialize(bytes)` trả lại cùng object trong một process. Cần kiểm thử **cross-version, cross-process, failure và correctness**.

| Ca | Điều dàn dựng | Assertion bắt buộc |
| --- | --- | --- |
| V4→V4 golden | Bytes từ build A thực | A đọc, hiểu đúng semantics |
| V4→V5 reader | B đọc bytes A khi dual-read bật | Mapping lossless hoặc reject có kiểm soát |
| V5→V4 reader | A gặp bytes B nếu shared namespace | Đọc đúng hoặc không bao giờ được tiếp cận bytes B |
| Unknown format code | Envelope unsupported | UNSUPPORTED_FORMAT, không null/404 |
| JSON renamed field | `priceCents` → `priceMinorUnits` | Không default sai giá |
| Missing required field | Không có `currency` | Validate hoặc reject, không silent default |
| Enum mới | A đọc enum B | Tương thích theo policy, không crash/nhầm nghĩa |
| Null vs absent | Optional field chưa có | Semantic contract chính xác |
| Numeric overflow | `long` vượt `int` | Không truncate giá/IDs |
| Decimal precision | BigDecimal/rounding | Không sai số tiền |
| Date/time | ISO timezone vs epoch | Không đổi nghĩa thời điểm |
| UTF-8 và escaping | Vietnamese/non-ASCII title | Roundtrip và canonicalization đúng |
| Polymorphic type metadata | Unexpected subtype ID | Reject safe, không arbitrary Java object |
| Deep/oversized payload | Value bất thường | Bounded decode CPU/memory |
| Compression mismatch | Header says gzip/plain | Decoder chọn đúng hoặc reject |
| Encryption key rotation | Old/new key IDs | Reader policy và key access đúng |
| Tenant key isolation | t17 và t18 cùng courseId | Không trộn value |
| Locale isolation | vi-VN và en-US | Cache identity đúng |
| Projection isolation | Public/private | Không leak private DTO |
| Query variant | Sort/filter/page khác | Key không collision |
| HMAC key rotation | Alias v4/v5 | Không dùng secret cũ vô hạn |
| Redis prefix mapping | Spring Cache name + key | Physical keys đúng K4/K5 |
| Redis codec registration | Actual RedisCacheManager | Không đọc nhầm serializer |
| Caffeine L1 mixed mode | Toggle read-v5 trong JVM | Không reuse V4 object sai type |
| Spring proxy self-invocation | Internal call to cached method | Detect caching advice bypass |
| Cache MISS | K5 absent, K4 present | Fallback đúng policy |
| Cache GET ERROR | Redis timeout | ERROR metric + bounded source |
| V5 decoder error | Corrupted K5 | Không coi MISS/NOT_FOUND |
| K4 hard-expired | K4 value chưa bị xóa vật lý | Không serve quá hard age |
| TTL copied V4→V5 | V4 đã 90s tuổi | HardExpiresAt không reset |
| Stale source revision | Client cần v43, K4 v42 | Bypass/reject, không serve v42 |
| Concurrent stale fill | A load v42, writer v43 | Version fencing rejects A |
| Dual-write partial success | K4 succeeds, K5 fails | Metrics/retry/consistency rõ |
| Dual-write inverse failure | K4 fails, K5 succeeds | Rollback không tin K4 ấm |
| EVICT after DB commit fails | Event retry backlog | Outbox durable, no silent confirmation |
| Duplicate event | rev43 twice | Idempotent, bounded fan-out |
| Out-of-order event | rev44 then rev43 | Current revision không giảm |
| Event schema A/B | Consumer A reads B payload | Compatibility/bridge đúng |
| Redis replica lag | Primary v43, replica v42 | Không put v42 dưới generation43 |
| Redis Cluster hot slot | Hash tag thay đổi | Detect skew; throughput trong budget |
| K4/K5 concurrent hot keys | Rolling 50% A/B | Bounded source/QPS |
| K5 cold | Source hit ratio thấp | Headroom/alert/rollback gate |
| K4 cold rollback | K4 TTL hết | Source bulkhead, no stampede |
| All cache unavailable | Redis DOWN | Fail-open optional only, security fail-safe |
| HPA scales | 10→30 pods | Global source capacity không bị vượt |
| Versioned invalidation | B commits while A serves | K4/K5 không stale sai contract |
| Rollback mode switch | B → A | Traffic/read/write path đúng |
| Retire too early | A still running | Test blocks V4 removal |
| Abandoned V5 keys | 100% A rollback | TTL/cleanup budget đúng |
| Metrics cardinality | 1M unique keys | Không sinh 1M time series |
| Logging/privacy | Key có fake email/token | Không lộ raw data trong logs/traces |
| Security revoke | Permission changed during cutover | Không serve stale ALLOW |

### 26.1. Chạy test trên nhiều tầng

| Cấp | Ví dụ test | Điều chứng minh |
| --- | --- | --- |
| Unit | Key factory, codec mapper, envelope validation | Pure contract/semantic edge cases |
| Component | Actual Caffeine + Spring Cache beans | Cache name/proxy/TTL/local lifecycle |
| Redis integration | Redis test container, real serializer | Physical keys/bytes, TTL, CAS, decode errors |
| Multi-process | App A và B chạy đồng thời trên shared Redis | Mixed-version reads/writes/invalidation |
| Fault injection | Redis disconnect, DB slow, event lag | Fallback/rollback safety |
| Load test | A/B cohorts, cold caches, many keys | RPS/p99/Redis memory/source budget |
| Game-day | Staging rollback with runbook owner | Người trực có thể thực hiện đúng trình tự |

Không thay Redis Cluster production bằng một fake map rồi tuyên bố đã kiểm chứng Redis failover, hash slots hoặc memory. Ngược lại, unit tests không nên phụ thuộc network thật khi chỉ kiểm tra canonicalization hoặc version policy.

## 27. Test code: key identity và codec round-trip

### 27.1. Key identity test

~~~java
@Test
void newKeyVersionMustNotCollideWithOldOrOtherTenant() {
    CourseKeyFactory keys = new CourseKeyFactory();
    String oldKey = keys.v4(17L, 735L, "vi-VN");
    String newKey = keys.v5(17L, 735L, "vi-VN");

    assertNotEquals(oldKey, newKey);
    assertNotEquals(newKey, keys.v5(18L, 735L, "vi-VN"));
    assertNotEquals(newKey, keys.v5(17L, 735L, "en-US"));
    assertEquals(newKey, keys.v5(17L, 735L, "vi-VN"));
}
~~~

JUnit 5 minh họa, dùng factory ở phần 11. Trong production, test cần mở rộng projection, query filters/page/sort, tenant alias và generation. Nếu key chứa source revision, test không nên yêu cầu key giữ nguyên khi revision khác.

### 27.2. Contract test bytes phải được tạo độc lập

~~~text
Fixture A:
  build A codec -> encode CourseViewV4 sample -> golden byte artifact
Fixture B:
  build B codec -> encode CourseViewV5 sample -> golden byte artifact

Tests:
  B decoder receives golden A bytes (only if dual-read contract)
  A decoder receives golden B bytes (only if shared-key contract)
  Compare normalized domain semantics, not JSON text formatting
  Check unknown/missing fields, aliases and validation
~~~

Không để cả fixture A/B được serialize bằng cùng `ObjectMapper` của B; nếu thư viện ở A có default khác, test sẽ bỏ lỡ chính lỗi migration muốn bắt.

### 27.3. Test version-aware envelope

~~~java
record CacheMetadata(
    long tenantId,
    String projection,
    long sourceRevision,
    Instant hardExpiresAt
) {}

static boolean acceptable(
        CacheMetadata entry,
        long requestedTenant,
        String requestedProjection,
        long requiredMinRevision,
        Instant now) {
    return entry.tenantId() == requestedTenant
        && entry.projection().equals(requestedProjection)
        && entry.sourceRevision() >= requiredMinRevision
        && now.isBefore(entry.hardExpiresAt());
}
~~~

Đây là **một predicate minh họa chưa đầy đủ**: system thực còn kiểm tra authorization, generation/epoch, schema, provenance, clock skew và data integrity. Nó giúp viết test deterministic với fixed `Instant`:

~~~java
@Test
void legacyEntryCannotExtendHardAgeOrViolateRevision() {
    Instant loaded = Instant.parse("2026-12-05T03:00:00Z");
    CacheMetadata old = new CacheMetadata(
        17L, "public", 42L, loaded.plusSeconds(120));

    assertTrue(acceptable(
        old, 17L, "public", 42L, loaded.plusSeconds(90)));
    assertFalse(acceptable(
        old, 17L, "public", 43L, loaded.plusSeconds(90)));
    assertFalse(acceptable(
        old, 17L, "public", 42L, loaded.plusSeconds(120)));
    assertFalse(acceptable(
        old, 18L, "public", 42L, loaded.plusSeconds(90)));
}
~~~

Unit test này chứng minh deadline và revision gate trong predicate, chưa chứng minh toàn bộ Redis/Caffeine TTL wiring; cần integration tests riêng.

### 27.4. Test serializer options có thể thay đổi bytes

Một `ObjectMapper` có modules khác, null handling khác, default typing khác hoặc date format khác có thể tạo bytes không tương thích. Test:

~~~text
codec A uses JSON with explicit date string.
codec B uses JSON envelope and epoch millis.
B reader receives A bytes under K4 and maps explicitly.
A reader NEVER receives B bytes under K4/K5 accidentally.
Unsupported version -> typed error, no unsafe deserialization.
~~~

Không “sửa test” bằng cách bật Jackson default typing cho mọi subtype từ Redis. Khi người học kiểm tra serializer compatibility, cần ghi rõ **phiên bản framework/client** và secret/config management, không chỉ Java DTO class name.

## 28. Test race: cutover và quay lui trong lúc cập nhật nguồn

Thiết kế timeline bằng latch/barrier:

~~~text
1. App A bắt đầu source load v42, dừng trước PUT K4.
2. App B đọc/ghi K5 v42; canary đang 50%.
3. Writer COMMIT DB v43, lưu outbox CourseChanged(v43).
4. Consumer áp generation g8 cho K4 và K5.
5. App B đọc source v43 và publish K5 v43.
6. Rollback flag chuyển B read path về K4.
7. Release loader A cố PUT K4 v42.
8. Reader A có requiredMinRevision=43 đọc K4.
~~~

**Expected:**

- Bước 7 bị version/generation fence chặn, hoặc K4 v42 không thể được reader đang yêu cầu rev43 chọn.
- Bước 8 trả v43 từ authoritative source hoặc lỗi consistency/availability rõ, **không** trả v42 HTTP 200.
- Outbox event duplicate không làm pointer lùi.
- Có metric `stale_fill_rejected`/`rollback_read_fallback` và source budgets.
- Không có deadlock/permit leak khi đổi flag giữa lúc loader đang chạy.

### 28.1. Kiểm tra rollback flags giữa flight

Nếu flight được tạo ở mode V5 nhưng kết thúc sau khi mode đổi sang V4, nó **không được tự publish vào namespace đang active** nếu policy không cho phép. Gắn `migrationEpoch/mode capturedAtStart` với loader, kiểm tra current mode/epoch trước khi PUT. Test late completion cần mô phỏng cả:

~~~text
Flight V5 starts -> flag rolls back to V4 -> V5 flight finishes.
Flight V4 starts -> flag moves to V5 -> V4 flight finishes.
~~~

Không nhất thiết cấm mọi PUT vào namespace inactive nếu đó là shadow/prewarm đã được phê duyệt, nhưng **không được đánh dấu nó là current cache value** hay gây stale pointer.

### 28.2. Redis GET timeout outcome uncertain

Redis PUT/DEL có thể được thực thi ở server dù client timeout trước khi nhận reply. Test retry phải idempotent và version-aware: không suy “timeout nghĩa là Redis chưa xóa” hoặc “Redis đã xóa”. Outbox invalidation retry theo eventId/epoch giúp hòa giải kết quả không chắc chắn.

### 28.3. A vẫn có background worker sau rollback

Một worker A cũ có thể tiếp tục prewarm K4 và dùng old serializer; một B worker đang xử lý queue cũng có thể tiếp tục ghi K5. Test distributed takeover cần giả lập **cả HTTP app lẫn background tasks**. Không đánh dấu rollback hoàn tất chỉ vì deployment traffic A=100% nếu một writer B còn chạy.

## 29. Game-day rollback: bài kiểm tra vận hành thực tế

### 29.1. Dữ liệu thử nghiệm

~~~text
Tenant t17, course 735, public projection
DB current sourceRevision = 43
K4 stored revision = 42, some entries expired
K5 stored revision = 43 for most keys
10% K5 entries intentionally encoded with unsupported format
12 Spring instances: 6 A, 6 B
Redis: 4 primaries, memory headroom limited
Outbox: pending CourseChanged(v43) events for K4
DB source capacity: approved extra 800 reads/s
~~~

Các giá trị là giả định dùng cho game-day **trong môi trường được phép**, không chạy chaos trực tiếp trên production. Kịch bản có cả lỗi codec, stale K4 và headroom thấp để tránh một bài test rollback quá dễ.

### 29.2. Nhiệm vụ nhóm vận hành

1. Nhận biết format mismatch ở K5 qua metrics, không chỉ API 5xx.
2. Dừng mở rộng B nhưng không tắt outbox/invalidation.
3. Chứng minh A vẫn tương thích DB/schema hiện hành.
4. Phân biệt những K4 keys an toàn với K4 entries thiếu rev43.
5. Chọn quay về A với bypass K4 stale hoặc hotfix B', giải thích quyết định.
6. Giới hạn source fallback dưới headroom 800 reads/s.
7. Canary traffic quay về K4 nhưng yêu cầu minRevision43.
8. Kiểm tra Redis per-primary ops/memory, L1 cold misses và API p99.
9. Không dùng `FLUSHALL`/full `KEYS` hoặc raw key dumps.
10. Đánh dấu hoàn tất khi correctness, error rate, source load và lag đều đạt ngưỡng.

### 29.3. Tiêu chí game-day PASS

~~~text
No wrong-tenant/cross-projection response
No v42 returned to caller requiring >=v43
No unsupported V5 bytes decoded by V4 reader
No global Redis destruction/unsafe clear
No source capacity overrun beyond approved load policy
No background job continuing unapproved V5 publish
Outbox backlog monitored and reconciled
Rollback decision and flag changes audited
All test client requests have explicit outcome/timeout
Post-rollback source QPS, Redis memory and API p99 stable
~~~

Nếu K4 không thể được chứng minh đủ mới, game-day chỉ PASS khi service **không dùng K4 một cách nguy hiểm**: có thể chọn source path có giới hạn hoặc controlled rejection. “100% traffic quay về A” tự nó không phải tiêu chí.

## 30. Tình huống tổng hợp: thay serializer rồi rollout 60%

Đội platform có bốn yêu cầu:

- Không làm chậm endpoint public course details quá SLO đã công bố.
- Không trả nhầm tenant/locale và không phục vụ course đã bị unpublish.
- Có thể quay về build A trong **cửa sổ 48 giờ** sau deploy B.
- Không làm PostgreSQL source read load tăng quá headroom đã thử nghiệm.

Trạng thái tại T0:

~~~text
20,000 eligible course-detail GET/s
L1 Caffeine hit 80%
L2 Redis K4 conditional hit 90%
K4 value JSON without envelope, hard age=120s via upstream metadata
DB baseline source reads ~400/s
DB safe additional reads budget = 1,000/s
~~~

Đội phát hành B cùng lúc:

1. Key prefix K4 → K5.
2. DTO rename price field và đổi timezone format.
3. Redis value serializer sang JSON envelope V5.
4. TTL 120s → 600s trên K5.
5. Invalidation consumer chỉ xóa K5 để “đỡ công”.

Sau 60% traffic B:

~~~text
K5 decode errors: 2% of decode attempts.
K5 conditional hit: 10% because namespace still cold.
K4 keys not refreshed/invalidate for 35 minutes.
Source read pool wait p99: 300 ms.
Admin unpublishes course 735; DB revision 43.
K4 contains revision 42 for some entries (physical TTL unknown).
~~~

Nhóm đề nghị:

~~~text
Option A: Redeploy A immediately, reuse K4 without extra validation.
Option B: FLUSHALL Redis then deploy A.
Option C: Stop B reads/writes, retain safe old app A
          but bypass untrusted K4 keys; bounded source fallback,
          reconcile outbox and source revisions.
Option D: Roll forward B' with fixed decoder,
          retain v5 read path behind canary/bulkhead.
~~~

### 30.1. Câu hỏi

1. Tại sao **Option A** không chắc phục hồi correctness dù trước đó A ổn định?
2. **Option B** có những rủi ro gì ngoài việc giảm hit ratio?
3. Điều kiện nào khiến **Option C** phù hợp hơn Option D?
4. Khi nào **Option D** hợp lý hơn việc quay về A?
5. Tính source reads/s baseline với 20.000 GET/s, L1 hit 80% và K4 L2 hit 90%.
6. Nếu L1 vẫn hit 80% nhưng K5 chỉ hit 10%, source reads/s của cohort B ước tính thế nào?
7. Ở mức 60% traffic B, tổng source load dự kiến nếu A cohort vẫn có K4 hit 90%?
8. Tăng tải dự kiến có vượt ngân sách bổ sung 1.000 reads/s không?
9. Vì sao tăng K5 TTL lên 600s có thể phá freshness contract nếu V4 chỉ được phép hard age 120s?
10. Vì sao dữ liệu được deserialize thành công nhưng tên field giá đổi vẫn có thể sai?
11. Cần làm gì với course 735 bị unpublish trong lúc K4 không được invalidate?
12. Redis K5 có JSON envelope V5. A có được thử decode bytes K5 bằng V4 mapper để “cứu” hit không?
13. Nếu một loader đã đọc rev42 nhưng hoàn tất sau commit rev43, cơ chế nào ngăn stale fill?
14. Vì sao cần test Caffeine L1 ở từng pod chứ không chỉ Redis K4/K5?
15. Nêu 12 tín hiệu và 10 ca test bắt buộc trước khi đội được phép mở lại rollout.

### 30.2. Gợi ý lời giải

**1.** K4 có thể chưa được invalidate sau các DB commits; A có thể đọc v42 dù DB v43. Redeploy A không đẩy events bị bỏ sót và không bảo đảm K4 đã đủ mới. Cần đối soát version/generation hoặc bypass K4 đang nghi ngờ.

**2.** `FLUSHALL` có thể xóa session, rate limiter, lock, feature flags dùng chung Redis; làm toàn bộ cache cold và tạo DB stampede, mất bằng chứng incident, gây tác động lớn hơn scope course. Không dùng như default rollback.

**3.** A còn tương thích DB/event/security, có artifact tin cậy, nhưng K4 không đủ freshness thì Option C phù hợp khi source đủ capacity cho **bounded** reads; cần stop V5, reconcile invalidation, không trả stale thuộc nhóm nhạy cảm. Nếu source không đủ, giảm traffic/degrade có kiểm soát.

**4.** Nếu A không còn tương thích DB schema hoặc thiếu security fix, hoặc V5 data đã có tính năng mà A không hiểu, rollforward B' hoặc bridge adapter có thể an toàn hơn. B' phải test codec, correctness và rollback/incident gates; không chỉ “deploy nhanh để xong”.

**5.** \(20{,}000\times0.20\times0.10=400\) source reads/s.

**6.** Với K5 cold, \(20{,}000\times0.20\times0.90=3{,}600\) source reads/s **nếu toàn traffic** đi K5 và hit ratios giữ nguyên.

**7.** 60% B và 40% A:

\[
12{,}000\times0.20\times0.90
+8{,}000\times0.20\times0.10
=2{,}160+160=2{,}320\text{ reads/s}.
\]

**8.** Tăng từ 400 lên 2.320 reads/s, tức **thêm 1.920 reads/s**, cao hơn ngân sách bổ sung 1.000/s. Cần source bulkhead, giảm cohort, prewarm có ngân sách và/hoặc rollback traffic theo staged ramp.

**9.** V4 entry đã load từ source T0, hard age 120s. Nếu B đọc K4 sau 90s, convert thành V5 rồi đặt TTL 600s và coi như vừa refresh, entry có thể được phục vụ quá thời gian cho phép. Phải giữ original `hardExpiresAt` và cap TTL/serve validation.

**10.** B có thể đặt `priceMinorUnits=0` khi field `priceCents` bị bỏ qua, hoặc timezone interpretation đổi. JSON parse OK không chứng minh giá/đơn vị/thời điểm đúng; test semantic mapping và required fields.

**11.** Course 735 unpublish cần invalidate cả active/rollback-readable namespaces, hoặc có source-version/permission gate để không trả bản public cũ. Nếu không bảo đảm, không serve K4 cho course đó. Outbox backlog cần retry/reconcile.

**12.** Không. Codec A không được tùy tiện giải mã format B, nhất là khi physical key mới dành cho V5. Chỉ dùng bridge reader có schema support cụ thể và đã test golden bytes; nếu không, cách an toàn là bỏ K5 qua reader A.

**13.** Generation/epoch hoặc sourceVersion fencing khi publish cache. Không dựa `DEL` hay `SET NX` đơn lẻ; kiểm tra và ghi có nguyên tử trong namespace liên quan.

**14.** Local Caffeine giữ object deserialized và TTL riêng. Pod A/B có thể giữ revision khác, chưa nhận invalidation, hoặc flag chuyển read mode nhưng object cũ vẫn trong L1. Cần versioned cache names, local invalidation/epoch và lifecycle tests.

**15.** Tín hiệu: codec decode success/error, cache hit/miss/error per K4/K5, source reads/s, DB pool wait, API p99/5xx, Redis used memory, per-primary CPU, invalidation lag, stale-fill rejects, sourceRevision violations, dual-write failures, current migration mode; tests: golden A/B, key identity, semantic price mapping, TTL carry-over, invalidation K4/K5, stale loader, mixed A/B traffic, failover/cold K4, L1 version switch, canary abort flag, source bulkhead, permission revoke.

### 30.3. Kết luận từ tình huống

Rollback tốt nhất **không nhất thiết là quay về bản cũ nhanh nhất**. Nó là lựa chọn **an toàn nhất trong khả năng đọc được DB/event hiện tại, phục vụ dữ liệu đủ mới và không làm bão hòa nguồn**. V4 warmness không có giá trị nếu V4 chưa nhận invalidate; V5 hit ratio cao cũng không có giá trị nếu giá tiền hoặc quyền sai.

## 31. Mười hai lỗi vận hành thường gặp

### 31.1. Đổi serializer nhưng giữ nguyên key

A và B cùng PUT một physical key với codec khác nhau, các pod lần lượt decode fail. Dùng versioned namespace hoặc chứng minh full mixed compatibility bằng golden bytes và semantics.

### 31.2. Chỉ test encode/decode bằng bản B

Không kiểm tra serializer options của A. Tạo fixtures bằng build A thật và chạy cross-version tests.

### 31.3. Cho rằng JSON ignore unknown fields là tương thích hoàn toàn

Field rename, enum mới, currency và numeric precision có thể làm logic sai dù deserialize thành công. Cần validate required fields và compare domain semantics.

### 31.4. Thấy K5 lỗi thì âm thầm đọc K4

Decode failures trở thành “misses”; lỗi rollout bị che, K4 có thể stale/thiếu scope. Phân biệt lỗi, alert và dùng legacy fallback chỉ có điều kiện.

### 31.5. Dual-write không tính dung lượng

K4+K5 nhân đôi payload/commands, gây eviction và source load tăng. Tính memory headroom, TTL và đo bytes thực.

### 31.6. Đổi TTL làm value cũ được “trẻ hóa”

Copy data giữa namespaces nhưng reset loadedAt/hardExpiresAt. Giữ provenance và remaining lifetime; muốn tăng hard age thì cần business approval/source verification.

### 31.7. Quên invalidation cho namespace rollback

K4 còn HIT sau DB updates, rollback trả stale. Duy trì dual invalidation hoặc coi K4 không đáng tin và bypass nguồn khi quay lui.

### 31.8. Xóa cache rồi cho rằng source tự chịu tải được

K4 lạnh, K5 lạnh, nhiều pods restart; DB gặp stampede. Cần plan source capacity, single-flight, bulkhead và prewarm có budget.

### 31.9. Rollback feature flag nhưng L1 vẫn dùng object cũ

Cache name/entry schema không versioned trong cùng JVM. Tách cache instances/epoch, invalidate có scope và test mixed-mode.

### 31.10. Chỉ cập nhật HTTP service

Prewarm worker hoặc event consumer cũ tiếp tục ghi codec K4/K5; invalidation lag và stale fill. Compatibility matrix phải bao gồm mọi readers/writers/consumers.

### 31.11. Dùng Redis-wide clear để xử lý một lỗi serializer

Có thể xóa dữ liệu ngoài cache family, làm outage lớn hơn; dùng namespace isolation, TTL/scan có giới hạn và owner approval.

### 31.12. Retire V4 trước khi hết rollback window

Pod A còn sống, nhưng V4 codec/prefix đã bị loại; quay về A không còn khả thi. Ghi rõ điều kiện retire và thời điểm **chấm dứt** cam kết rollback.

## 32. Checklist trước khi ký duyệt kế hoạch quay lui

~~~text
SCOPE AND OWNERSHIP
Đã xác định cache family, key schema, DTO, serializer, TTL và data owner?
Đã phân biệt rollback cache với rollback database và event schema?
Có build A và B cụ thể, compatibility matrix và rollback window?
Đã xác định người duyệt rollback, canary flag owner và nơi xem dashboard?
Có phương án rollforward/hotfix khi A không còn tương thích?

KEY IDENTITY AND CODEC
K4/K5 có prefix/namespace khác rõ và không collision?
Tenant, user scope, locale, projection, filters, sort/page có nằm đúng key?
Có dùng raw email/token trong key không? Nếu có đã xử lý security risk?
HMAC alias nếu dùng có key/domain separation/rotation?
Có test golden bytes được tạo độc lập từ build A/B?
Có kiểm tra renamed fields, enum, null, numeric precision, timezone?
Unknown format có bị reject typed, không arbitrary deserialization?
Payload decode có bound size/depth/time và lỗi rõ?
Reader A có bao giờ nhìn bytes B trong cùng namespace không?

FRESHNESS AND INVALIDATION
Envelope có formatVersion, sourceRevision/generation và hardExpiresAt?
Copy K4→K5 có giữ original hard deadline, không reset TTL tùy tiện?
Legacy fallback có xác minh current tenant/authorization/version?
K4 có được invalidate trong rollback window hoặc bị coi untrusted?
Outbox events có dùng schema tương thích A/B?
Consumer có retry/dedup/ordering và đo lag?
Loader v42 có bị fence sau commit v43 hoặc generation bump?
DB replica lag có bị nhận nhầm là fresh source read?
Rollback flag có không hạ authoritative generation?
Permission revoke có không phụ thuộc vào stale cache ALLOW?

SPRING AND MULTI-LEVEL
@Cacheable cacheNames và key expressions có đúng physical Redis prefix?
RedisCacheManager có per-cache serializer/TTL đúng?
Caffeine L1 và Redis L2 có integration explicit, không giả định CompositeCacheManager tự ghép?
Spring proxy/self-invocation đã được test?
Caffeine V4/V5 objects có tách cache instances hoặc epoch guard?
Pod restart/HPA có nằm trong source-capacity calculation?
Background worker, prewarm, admin và event consumer có được update?

ROLLBACK AND CAPACITY
Có baseline L1/L2 hits và DB QPS trước migration?
K5 cold misses ở 1%, 5%, 20%, 50%, 100% đã được dự báo?
K4 cold sau rollback có source headroom và safe fallback?
Global bulkhead, per-key single-flight, retry budget và deadlines có hiệu lực?
Dual-write có tính memory, Redis network, write amplification, evictions?
Redis Cluster hot slot/skew do đổi key/hash tags có được quan sát?
Cleanup V4 có TTL hoặc bounded SCAN/UNLINK, không KEYS * / FLUSHALL?
Nếu Redis outage và control plane lỗi, có đường tắt V5 độc lập không?

OBSERVABILITY AND SECURITY
Metric decode success/failure theo namespace và codec có bounded labels?
Cache MISS có phân biệt với ERROR, INVALID_ENVELOPE, UNSUPPORTED_FORMAT?
Có metric dual-write partial fail và stale-fill rejected?
API p99/error, Redis memory/CPU, DB pool wait và source loads đủ?
Có alert correctness/authorization riêng với performance?
Logs/traces có không chứa raw Redis key, PII, secrets, serialized value?
Admin tools có RBAC/audit, không dump cả namespace?
Dashboard có rollout markers, actual read shares và số mẫu canary?

TEST AND RELEASE
Golden bytes A→B/B→A theo contract đã pass?
Key factory và physical prefix đã test với Redis thật?
Cross-version A/B processes có chạy đồng thời trong integration?
Có test race load v42, invalidate v43, old loader PUT?
Có test outbox delayed, duplicate và out-of-order?
Có test K4 hard expired, K5 cold và source overload?
Có test broken serializer 1%, partial Redis node outage, JVM restart?
Có test cancel/rollback mode trong khi request đang in-flight?
Đã chạy game-day có người trực thực hiện runbook?
Canary abort thresholds, ownership, rollback artifacts và audit đã sẵn sàng?
Đã test đường RETIRE khi không còn A readers/writers và hết rollback window?
Sau rollback có xác minh sourceVersion, invalidation lag, API SLO, DB load và Redis memory?
~~~

## 33. Kết luận

**Lập phương án quay lui khi khóa hoặc serializer thay đổi** là thiết kế một đường trở về **tổ hợp application–cache–source hợp lệ**, không đơn giản là thao tác deploy phiên bản cũ. Key namespace, serialized bytes, local Caffeine objects, Redis TTL, outbox/invalidation và source revisions có vòng đời khác nhau; chúng **không tự quay ngược khi đổi code**.

Cách tiếp cận thường dễ kiểm soát nhất là **versioned cache namespaces, format-aware readers, golden cross-version tests và rollout theo giai đoạn**. Nếu dùng dual-read/dual-write, phải chứng minh đúng semantics, scope, TTL, sourceVersion, memory và error handling; không đọc lại K4 stale chỉ để giữ hit ratio. Trong rollback window, duy trì invalidation tương thích hoặc chuẩn bị **bounded authoritative fallback** thay vì tin dữ liệu cũ.

Cuối cùng, hãy đo **decode errors, application-valid hits, source QPS, DB pool wait, Redis per-node capacity, invalidation lag, stale-fill rejection và API p95/p99** trước/sau từng đợt rollout. Một phương án quay lui đạt yêu cầu chỉ khi nó **giữ tính đúng đắn, độ mới, khả năng cô lập dữ liệu và giới hạn tải nguồn**, kể cả khi serializer hỏng, namespace mới còn lạnh, một số pods vẫn chạy bản cũ hoặc database vừa nhận bản cập nhật mới.
