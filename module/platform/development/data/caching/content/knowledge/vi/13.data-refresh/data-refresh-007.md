# Ngăn nhiều tiến trình cùng làm nóng một tập dữ liệu

## 1. Vì sao warm-up cache trở thành bài toán đồng thời?

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu, nhưng vẫn phải kiểm soát tính đúng đắn, độ mới và dung lượng. **Cache warming** là quá trình chủ động nạp những dữ liệu dự kiến sẽ được đọc nhiều vào cache trước khi lưu lượng thật xuất hiện. Tình huống phổ biến là sau khi triển khai phiên bản mới, một lần restart cụm hoặc trước một chiến dịch lớn, ứng dụng muốn nạp sẵn danh mục, cấu hình, sản phẩm phổ biến hay kết quả tổng hợp.

Giả sử dịch vụ có **8 instance Spring Boot**, mỗi JVM có Caffeine L1 và cả cụm dùng chung Redis L2. Khi khởi động, mỗi instance chạy một tác vụ “nạp 50.000 sản phẩm phổ biến”. Nếu không có điều phối, tám tiến trình có thể cùng lấy danh sách, cùng đọc database và cùng ghi Redis. Redis cuối cùng có một bản sao cho từng key nhưng nguồn chuẩn đã gánh nhiều lượt đọc trùng.

Đó là **concurrent warm-up**: nhiều tiến trình độc lập làm nóng **cùng một tập dữ liệu** hoặc cùng một thế hệ dữ liệu. Tác hại gồm khuếch đại DB QPS, áp lực connection pool, tăng độ trễ khởi động, tranh chấp ghi cache và nguy cơ tiến trình chậm ghi đè giá trị mới bằng bản cũ.

Không nên kết luận “cache đã nóng” chỉ vì các key đã xuất hiện. Một warm-up đúng phải trả lời:

- **Nạp tập nào?** Dataset, tenant, locale, phiên bản schema và phiên bản nguồn cần có định danh rõ.
- **Ai được nạp?** Có một owner hoặc các shard có ownership rõ ràng; những tiến trình thừa không lặp việc.
- **Nạp thế nào?** Giới hạn concurrency, batch, QPS và bộ nhớ; chịu được lỗi giữa chừng.
- **Khi nào được sử dụng?** Bộ dữ liệu có đủ và còn đúng theo hợp đồng trước khi công bố READY?
- **Nếu dữ liệu đổi trong lúc nạp thì sao?** Không cho worker cũ công bố đè phiên bản mới.

Điểm mấu chốt: **khóa tiến trình chỉ hạn chế công việc trùng; bảo vệ phiên bản và cách công bố là những bài toán riêng**.

## 2. Định lượng việc nạp trùng và phân biệt các nguyên nhân gây miss

Giả sử có **N = 50.000 key** cần warm; **P = 8 process** khởi động cùng lúc. Nếu mỗi process tự nạp hết, không có cache hit, mỗi key cần một lượt đọc nguồn, tải nguồn gần:

\[
Q_{\mathrm{duplicate}} = P \times N = 8 \times 50{,}000 = 400{,}000.
\]

Nếu chỉ một worker thực hiện một lần, tải lý tưởng là **50.000 lượt đọc**, giảm hệ số khuếch đại từ 8 về gần 1. Đây là phép tính minh họa, không phải benchmark: batch queries, retry, cache hit và việc nguồn thay đổi sẽ làm kết quả thực tế khác.

| Hiện tượng | Nguyên nhân chính | Biện pháp cần ưu tiên |
| --- | --- | --- |
| **Concurrent warm-up** | Nhiều tiến trình tự nạp **cùng dataset** | Task deduplication, leader/lease, chia shard có ownership |
| **Hot-key cache stampede** | Nhiều request cùng miss **một key** | Single-flight theo key, atomic loader hoặc lock phù hợp |
| **Expiration avalanche** | Nhiều key hết TTL gần nhau | TTL jitter, refresh có lịch và giới hạn tải nguồn |
| **Scan pollution** | Nạp hàng loạt key ít khả năng đọc lại | Chọn hot set, bypass batch hoặc admission phù hợp |
| **Stale resurrection** | Loader cũ SET sau invalidation/công bố phiên bản mới | Generation, version và conditional publish |
| **Cache penetration** | Liên tục hỏi key không tồn tại | Negative cache, kiểm tra đầu vào, rate limiting |

**Single-flight** của Caffeine giúp gom nhiều request cùng key trong một JVM, nhưng không tự giải quyết bài toán “tám tiến trình cùng nạp 50.000 key”. Ngược lại, một lock cho toàn bộ batch không ngăn các request người dùng cùng miss những key chưa nạp xong.

Ngoài tổng lượt đọc nguồn, phải quan sát **đỉnh QPS**. Một worker duy nhất nhưng nạp dữ liệu quá nhanh vẫn có thể làm database nghẽn; chống nạp trùng phải đi cùng giới hạn tốc độ.

## 3. Timeline: vì sao một thao tác SET nguyên tử vẫn không đủ?

Một cách triển khai sai là chạy cùng một hàm ở mỗi instance:

~~~java
// Phản ví dụ: toàn bộ instance đều thực hiện.
void warmOnStartup() {
    for (String key : repository.listPopularKeys()) {
        ProductDto product = repository.load(key);
        redisTemplate.opsForValue().set(key, product);
    }
}
~~~

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant B as Instance B
    participant C as Redis
    participant D as Nguồn chuẩn
    A->>D: Lấy danh sách hot keys
    B->>D: Lấy cùng danh sách
    A->>C: GET K1
    B->>C: GET K1
    C-->>A: MISS
    C-->>B: MISS
    A->>D: LOAD K1
    B->>D: LOAD K1
    D-->>A: v1
    D-->>B: v1
    A->>C: SET K1 = v1
    B->>C: SET K1 = v1
    Note over C,D: Hai lượt đọc nguồn dù SET nguyên tử
~~~

Có thể còn một race nguy hiểm hơn:

~~~text
T1: A đọc product 42 = v1, dừng trước lệnh SET.
T2: Nguồn chuẩn commit product 42 = v2.
T3: B đọc v2 và SET v2.
T4: A tỉnh lại và SET v1.
T5: Cache đang chứa v1 dù nguồn chuẩn là v2.
~~~

Redis thực thi mỗi lệnh SET theo semantics nguyên tử ở server **không khiến chuỗi GET → DB → SET thành giao dịch xuyên hệ thống**. Hai process đều có thể đọc nguồn và ghi theo thứ tự ngoài dự kiến.

## 4. Định nghĩa một warm-up task đủ chính xác

Nếu không xác định **đơn vị công việc**, khóa có thể quá rộng hoặc quá hẹp.

~~~text
dataset      = popular-products
tenant       = t7
locale       = vi-VN
schema       = v3
sourceVersion= 1842
taskId       = warmup:popular-products:t7:vi-VN:v3:1842
~~~

Hai worker xử lý **cùng taskId** là trùng công việc nếu cùng nguồn snapshot và mục tiêu. Nhưng hai worker nạp **version 1842 và 1843** không nhất thiết trùng: phiên bản mới cần được công bố thay phiên bản cũ.

Định danh nên gồm các chiều làm thay đổi kết quả thực sự: dataset, tenant, locale, filter/scope, schema, source snapshot/version và shard nếu chia lô. Không đưa credential hoặc raw token nhạy cảm vào key.

Các bất biến vận hành:

1. **Ownership:** mỗi task hoặc shard có tối đa một owner được công nhận khi lease còn hiệu lực trong điều kiện hệ thống điều phối hoạt động đúng.
2. **Completeness:** không công bố READY nếu chưa vượt điều kiện kiểm tra dữ liệu bắt buộc.
3. **Monotonic publication:** worker cũ không chuyển active pointer về phiên bản thấp hơn.
4. **Recoverability:** worker chết không tạo khóa tồn tại vĩnh viễn hoặc báo READY giả.
5. **Bounded load:** số shard, QPS nguồn, số entry và dung lượng nằm trong ngân sách.
6. **Correctness:** warm-up không làm sai phiên bản, tenant hoặc ngữ nghĩa invalidation.

Không thể chứng minh các bất biến này chỉ bằng việc cuối job đếm được nhiều key trong Redis.

## 5. So sánh ba chiến lược điều phối

| Chiến lược | Cách vận hành | Hợp khi nào | Rủi ro cần xử lý |
| --- | --- | --- | --- |
| **Một leader/owner** | Chỉ một tiến trình warm toàn bộ dataset/version | Tập vừa phải, đơn giản hóa vận hành | Job dài; mất lease; single bottleneck |
| **Chia shard có quyền sở hữu** | Hash hoặc chia khoảng key, mỗi shard có owner riêng | Tập lớn, cần nạp song song có giới hạn | Trùng/thiếu shard, aggregate READY, tổng QPS |
| **Job queue có deduplication** | Một job ID cho dataset/version, worker claim và retry | Công việc dài, có checkpoint, nhiều nguồn kích hoạt | At-least-once, ack/retry, idempotency và fencing |

Có thể dùng **pipeline dữ liệu chuyên trách** tạo cache snapshot thay vì mọi application instance tự chạy warm-up lúc startup. Khi đó ứng dụng chỉ sử dụng bản đã công bố, hoặc nạp một phần hot set cục bộ từ Redis.

Đừng hứa “exactly once” khi có crash, network partition hoặc retry: thường cần mục tiêu thực tế hơn là **ngăn nạp trùng bình thường, chấp nhận retry idempotent, và không công bố kết quả lỗi thời**.

## 6. Trạng thái job và ranh giới READY

Một job nên có trạng thái có thể quan sát:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> WARMING: Nhận quyền thực thi
    WARMING --> VERIFYING: Đã ghi xong các batch
    VERIFYING --> READY: Đủ dữ liệu, xác minh phiên bản
    WARMING --> FAILED: Lỗi hoặc mất quyền
    VERIFYING --> FAILED: Kiểm tra không đạt
    FAILED --> WARMING: Retry/tiếp quản
    READY --> RETIRED: Thế hệ mới hơn đã công bố
    RETIRED --> [*]
~~~

**WARMING không đồng nghĩa READY**. Ví dụ 12.000/50.000 entry đã được SET không có nghĩa reader có thể coi toàn bộ snapshot là hoàn chỉnh.

Reader có thể: giữ **generation đã công bố trước**, fallback về nguồn cho key chưa sẵn sàng theo rate limit, hoặc trả trạng thái chưa sẵn sàng nếu hợp đồng dữ liệu đòi snapshot hoàn chỉnh. Hãy ghi rõ chính sách partial-read thay vì vô tình công bố trạng thái thành công ngay sau khi job bắt đầu.

Một `READY` nên gắn với **dataset, sourceVersion, generation ID, số shard và kết quả verify**; đừng dùng một boolean chung cho tất cả tenant hoặc phiên bản.

## 7. Redis lease: giành quyền nạp theo task ID

Một cách điều phối là dùng Redis **SET NX PX** để tranh lease:

~~~redis
SET warmup:lock:popular-products:t7:vi-VN:v1842 "unique-owner-token" NX PX 30000
~~~

**NX** chỉ ghi nếu lock key chưa tồn tại; **PX 30000** đặt thời hạn 30 giây. Token chủ sở hữu phải duy nhất cho mỗi lần giành quyền, không nên là cùng một chuỗi cố định cho mọi worker.

Luồng logic:

~~~text
if activeVersion >= requestedVersion:
    return ALREADY_READY

if not tryAcquireLease(taskKey, token, leaseTtl):
    return ALREADY_RUNNING

try:
    if activeVersion >= requestedVersion:  # kiểm tra LẠI sau khi lấy lease
        return ALREADY_READY
    loadAndVerify(targetVersion)
    publishIfNewer(targetVersion)
finally:
    releaseOnlyIfTokenMatches(token)
~~~

**Tại sao phải kiểm tra lại READY?** A và B có thể cùng thấy chưa hoàn thành; A lấy lease trước, hoàn tất rồi thả; B lấy được lease sau đó. Nếu B không kiểm tra lại trạng thái, nó lặp toàn bộ công việc của A.

### Không bao giờ DEL khóa của owner khác

Khi lease A hết hạn, B có thể lấy lại cùng lock key. Nếu A chạy `DEL lockKey` vô điều kiện, A xóa nhầm lock của B. Thao tác giải phóng phải **so sánh token và xóa nguyên tử**:

~~~lua
-- KEYS[1] = lock key; ARGV[1] = token của owner
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Ví dụ ý tưởng dùng Spring Data Redis:

~~~java
String token = UUID.randomUUID().toString();
Boolean acquired = redisTemplate.opsForValue().setIfAbsent(
        lockKey, token, Duration.ofSeconds(30));

if (!Boolean.TRUE.equals(acquired)) {
    return; // Process khác đang sở hữu task.
}
try {
    // Re-check READY; warm có giới hạn tải; verify trước publish.
} finally {
    // Chạy Lua compare-token-and-delete, KHÔNG DEL vô điều kiện.
}
~~~

Đây **chưa phải implementation production đầy đủ**: còn thiếu gia hạn lease, theo dõi ownership, quản lý trạng thái job bền vững, version/fencing và retry. Nếu Redis có replica/failover bất đồng bộ, việc chuyển chủ có thể làm mất trạng thái lock; không mặc định một Redis lease là consensus lock bảo đảm tuyệt đối.

## 8. Lease hết hạn không có nghĩa worker cũ ngừng chạy

~~~text
T0: A lấy lease 30 giây, warm snapshot v1842.
T1: A đã nạp 15.000 key rồi bị GC pause 40 giây.
T2: Lease A hết hạn; B nhận cùng task và bắt đầu warm.
T3: B hoàn tất, công bố version v1842 hoặc v1843.
T4: A tiếp tục và cố ghi/công bố kết quả còn dang dở.
~~~

Hai worker có thể **cùng chạy thực tế** dù hệ thống lock chỉ ghi nhận một owner tại một thời điểm. Vì thế:

- Job dài nên chia thành batch nhỏ, có timeout và checkpoint.
- Nếu cần **renew lease**, gia hạn chỉ khi token vẫn thuộc owner; nếu mất quyền, worker ngừng công bố và kết thúc an toàn.
- **Không chỉ tin worker tự dừng**: pause/mất mạng khiến nó không biết lease đã mất.
- Dùng **fencing/version** ở chỗ nhận kết quả ghi, nhất là lúc công bố active generation.
- Lease TTL nên đủ để xử lý một unit công việc và có hạn trên; chọn TTL bằng p99 latency chỉ giảm xác suất, không ngăn mọi outlier.
- Đo số lần `lease_expired`, `renew_failed` và số job chạy chồng sau mất lease.

So sánh token để release an toàn **không ngăn A SET dữ liệu cũ**. Nó chỉ bảo vệ lock key khỏi bị xóa bởi owner đã mất quyền.

## 9. Fencing token, source version và quy tắc không được lùi

Giả sử W1 đang tải version **1842**; W2 đã tải/công bố **1843**. Nếu W1 kết thúc muộn rồi ghi `active=1842`, reader sẽ quay về dữ liệu cũ.

**Fencing** nghĩa là bên nhận dữ liệu từ worker kiểm tra một thứ tự/generation đáng tin trước khi chấp nhận hiệu lực. Chỉ kiểm tra lease lúc bắt đầu job không đủ.

~~~text
candidateVersion = 1843
candidateGeneration = gen-1843-run-b

publish:
    require candidateGeneration is VERIFIED_READY
    require candidateVersion > currentActiveVersion
    atomically update currentActiveVersion and activeGeneration
~~~

Một script Redis ý tưởng để cập nhật **hai metadata key trên cùng Redis server/slot**:

~~~lua
-- KEYS[1] = active version, KEYS[2] = active generation pointer
-- ARGV[1] = candidate version dạng số, ARGV[2] = generation ID
-- Caller đã phải kiểm tra readiness của candidate.
local current = redis.call("GET", KEYS[1])
if current and tonumber(current) >= tonumber(ARGV[1]) then
    return 0
end
redis.call("SET", KEYS[1], ARGV[1])
redis.call("SET", KEYS[2], ARGV[2])
return 1
~~~

Script cập nhật metadata nguyên tử trong Redis, nhưng không hợp nhất DB với Redis thành một transaction. Trong Redis Cluster, các key mà script dùng phải ở **cùng hash slot**. Và version cần **tăng đơn điệu theo nguồn có thẩm quyền hoặc cơ chế cấp generation đáng tin**; timestamp cục bộ của từng JVM không đủ khi đồng hồ lệch, còn một generation mang số cao không tự chứng minh dữ liệu bên trong mới hơn.

Nếu source snapshot không có version nhất quán hoặc publisher dùng giá trị version tùy ý, fencing có thể vẫn chấp nhận một dataset lỗi thời.

## 10. Ghi vào generation staging rồi mới chuyển con trỏ active

Nếu warm-up ghi trực tiếp vào các key đang phục vụ, reader có thể thấy một tập lẫn phiên bản cũ/mới giữa chừng. Khi cần snapshot nhất quán, dùng **namespace theo generation**:

~~~text
# Đang phục vụ
catalog:{t7:vi-VN}:gen:1842:product:42
catalog:{t7:vi-VN}:gen:1842:product:43
catalog:{t7:vi-VN}:active-version      -> 1842
catalog:{t7:vi-VN}:active-generation   -> gen:1842

# Warm-up vào staging chưa được công bố
catalog:{t7:vi-VN}:gen:1843:product:42
catalog:{t7:vi-VN}:gen:1843:product:43
catalog:{t7:vi-VN}:gen:1843:product:44
~~~

~~~mermaid
flowchart LR
    A["Reader"] --> P["active-generation = 1842"]
    P --> O["Dataset v1842 đang phục vụ"]
    W["Warm-up worker"] --> N["Ghi dataset v1843 vào staging"]
    N --> V["Verify số key, checksum, source version"]
    V -->|"READY, version mới hơn"| S["Atomic pointer swap"]
    S --> P2["active-generation = 1843"]
    P2 --> N
~~~

Các điểm cần chú ý:

1. **Đủ dữ liệu:** kiểm tra số key/chunk và checksum theo hợp đồng, không chỉ kiểm tra vòng lặp không ném lỗi.
2. **Thời hạn entry:** nếu batch mất 10 phút nhưng key đầu TTL chỉ 5 phút thì key có thể hết hạn **trước khi READY**.
3. **Grace period:** request đã đọc pointer cũ vẫn có thể tiếp tục; không xóa v1842 ngay tại thời điểm swap.
4. **Orphan staging:** worker chết để lại key chưa publish; dọn bằng TTL/GC và không xóa nhầm generation active.
5. **Pointer tại L1:** Caffeine có thể cache active pointer cũ; phải kiểm soát TTL/invalidation của pointer.
6. **Tính đầy đủ:** dataset có thể chấp nhận partial + fallback theo key, nhưng phải ghi rõ ngữ nghĩa; không báo hoàn chỉnh giả.
7. **Thao tác publish:** chỉ một nơi được quyết định generation đang active, so sánh version trước khi cập nhật con trỏ.

Generation staging hạn chế worker cũ sửa key của generation mới, nhưng **không tự bảo đảm snapshot từ nguồn là nhất quán**.

## 11. Nguồn thay đổi giữa lúc quét: snapshot, CDC hoặc best effort

Một warm-up có thể chạy nhiều phút trong khi nguồn vẫn cập nhật:

~~~text
T0: Worker đọc product A = v1.
T1: Người quản trị sửa A thành v2.
T2: Worker đọc product B tại thời điểm mới.
T3: Worker công bố một tập chứa A cũ và B mới.
~~~

Nếu hệ thống cần một dataset **nhất quán tại cùng mốc**, các key được đọc lẻ tẻ không đủ chứng minh một snapshot. Cần lựa chọn phù hợp:

- **Snapshot theo database**: sử dụng cơ chế snapshot/export của nguồn với bảo đảm nhất quán rõ ràng; tránh tự giữ transaction khổng lồ nếu gây áp lực hệ thống.
- **Snapshot + changelog/CDC**: nạp dữ liệu tại mốc S, sau đó áp các thay đổi sau S tới watermark được kiểm soát trước khi công bố.
- **Best-effort warm-up**: chấp nhận mỗi entry có độ mới khác nhau, có TTL/invalidation và fallback; không gọi đó là atomic snapshot.
- **Authority read trên đường quyết định**: giá chốt đơn, tồn kho giữ hàng hoặc quyền cần đọc/ghi theo cơ chế nhất quán tại nguồn có thẩm quyền.

**Một mã generation được tạo lúc bắt đầu job không tự là source snapshot version.** Muốn chống publish dữ liệu lỗi thời, nguồn phiên bản phải có semantics được định nghĩa.

## 12. Chia shard thay vì khóa toàn bộ dataset dài hàng giờ

Với dataset rất lớn, một owner toàn bộ có thể nạp chậm. Chia shard bằng một hàm ổn định:

~~~text
dataset = popular-products
version = 1843
shardCount = 32
shardOf(key) = stableHash(canonicalKey) mod 32
taskId = warmup:popular-products:1843:shard:07
~~~

~~~mermaid
flowchart TD
    J["Generation 1843"] --> Q["32 shard tasks"]
    Q --> W1["Worker A: một số shard"]
    Q --> W2["Worker B: một số shard"]
    Q --> W3["Worker C: một số shard"]
    W1 --> R["Redis staging v1843"]
    W2 --> R
    W3 --> R
    R --> V["Verify các shard bắt buộc"]
    V -->|"READY"| P["Publish generation"]
~~~

Mỗi shard có trạng thái `PENDING`, `LEASED`, `COMPLETED`, `FAILED`; lưu attempt, owner, checkpoint, số entry và checksum. Job retry phải idempotent. Hàm hash phải ổn định qua phiên bản ứng dụng/ngôn ngữ, không dựa trên hash mặc định thay đổi tùy runtime.

**Phải có ngân sách concurrency toàn cụm**: 32 shard chạy cùng lúc có thể gây tải cao hơn một worker. Một cấu hình ví dụ là 32 shard logic nhưng chỉ **2–4 shard active** cùng lúc, tùy số liệu nguồn.

Publisher phải biết **tập shard bắt buộc** đã hoàn tất; không được chỉ nhìn “một shard cuối cùng vừa chạy xong” để đánh dấu toàn bộ generation READY.

## 13. Spring Boot: đừng để mỗi instance tự chạy một lịch warm-up

Một lỗi vận hành phổ biến là đặt logic làm nóng trong `@PostConstruct` hoặc một phương thức `@Scheduled` trên mọi instance. Khi triển khai nhiều JVM, mỗi JVM có vòng đời và scheduler riêng.

~~~java
@Component
public class NaiveWarmup {
    @Scheduled(cron = "0 0 * * * *")
    public void everyHour() {
        // Sai nếu mục tiêu là chỉ một job cho toàn cụm:
        repository.findAllPopular().forEach(this::putToCache);
    }
}
~~~

Ở ví dụ này, **8 instance có thể chạy 8 job cùng phút/giây**. Không có annotation nào ở đây tự cấp quyền sở hữu công việc trên toàn cụm.

Một kiến trúc thay thế tách **scheduler → job store → workers → publisher**:

~~~text
Scheduler:
    sourceVersion = authority.latestCommittedSnapshotVersion()
    createJobIfAbsent(dataset, tenant, locale, sourceVersion)
    createMissingShardTasksIfAbsent(job)

Worker:
    claim one shard with lease
    recheck shard state
    load batches from source at bounded rate
    write to generation staging
    persist checkpoint and verified result
    mark shard COMPLETE

Publisher:
    verify all required shards COMPLETE and source version is eligible
    reject stale / partial generations
    atomically advance active generation pointer
~~~

Job store có thể là database, queue hoặc hệ thống điều phối có khả năng lưu bền và **deduplicate theo task ID**. Việc nhận job qua queue thường có thể được giao lại sau crash, nên worker cần **idempotent**, không được giả định sự kiện chỉ được xử lý đúng một lần.

Nếu chọn Redis lease trực tiếp thay vì job store, cần bổ sung kiểm soát TTL, gia hạn lease, phát hiện mất ownership và fencing. Việc đặt `synchronized` trong một phương thức Java chỉ đồng bộ các thread dùng **cùng monitor ở một JVM**, không chặn instance khác.

### Ví dụ về mặt tổ chức mã

~~~java
@Scheduled(fixedDelay = 60_000)
public void pollWarmup() {
    WarmupTask task = planner.findEligibleTask();
    if (task == null) return;

    // coordinator.claim(task) phải có tính nguyên tử trên toàn cụm.
    Optional<Lease> claim = coordinator.claim(task);
    if (claim.isEmpty()) return;

    try {
        // Đảm bảo task chưa READY khi đã có claim.
        if (planner.isReady(task)) return;
        warmer.loadBatchesWithRateLimit(task, claim.get());
        verifier.assertReady(task);
        publisher.publishIfNewer(task, claim.get());
    } finally {
        coordinator.releaseIfOwned(claim.get());
    }
}
~~~

Đây là **pseudocode Java kiến trúc**, không phải snippet có thể biên dịch độc lập. Các interface `planner`, `coordinator`, `warmer`, `verifier` và `publisher` cần hợp đồng chi tiết. Chẳng hạn, `publishIfNewer` phải dùng kiểm tra version nguyên tử ở nơi nhận, không chỉ tin kết quả `isReady` trước đó.

Trong Kubernetes, `CronJob.concurrencyPolicy: Forbid` có thể giúp tránh chồng **các Job do cùng CronJob quản lý**, nhưng không phải khóa chung cho mọi CronJob, cluster, tiến trình ứng dụng hoặc thao tác kích hoạt thủ công. Nếu nhiều nguồn có quyền phát động warm-up, vẫn cần một lớp deduplication đáng tin cậy.

## 14. Caffeine L1 và Redis L2: tầng nào cần warm toàn cụm?

**Caffeine** là cache local trong từng JVM. Dù Caffeine hỗ trợ atomic get-or-load theo key trong một cache instance, các JVM vẫn sở hữu cache độc lập. **Redis** là tầng chia sẻ, nên đặc biệt cần tránh mỗi instance tự truy vấn nguồn để tạo cùng bộ dữ liệu cho Redis.

~~~mermaid
flowchart LR
    J["Scheduler / job owner"] --> W["Warm-up workers"]
    W --> D[("Nguồn chuẩn")]
    W --> R[("Redis L2 đã publish")]
    A1["Ứng dụng A"] --> C1["Caffeine L1 A"]
    A2["Ứng dụng B"] --> C2["Caffeine L1 B"]
    C1 -->|"MISS"| R
    C2 -->|"MISS"| R
    R -->|"MISS có giới hạn"| D
~~~

Phân biệt:

- **Warm Redis L2:** một lần cho dataset/version, hoặc theo shard có ownership, bởi một nhóm worker được điều phối.
- **Warm Caffeine L1:** từng JVM có thể nạp **một phần nhỏ hot set** từ Redis đã sẵn sàng, nếu dự kiến có lợi cho request cục bộ. Không nhất thiết 8 JVM đều nạp toàn bộ 50.000 key.
- **On-demand L1 miss:** có thể dùng `Caffeine Cache.get(key, loader)` để gom miss đồng thời ở cùng JVM. Nếu loader truy vấn Redis L2, các instance khác vẫn có thể cùng miss Redis khi generation chưa sẵn.
- **Spring Cache:** `@Cacheable(sync = true)` phụ thuộc cache provider và chỉ điều phối nạp trong phạm vi provider hỗ trợ; nó không tự tạo lock warm-up cluster-wide.

Nếu warm trực tiếp bằng `RedisTemplate` mà đường đọc dùng `RedisCacheManager` của Spring Cache, cần **khớp namespace, serializer, key prefix, TTL và kiểu value**. Không thể giả định cùng là Redis thì lệnh SET thủ công sẽ tạo entry mà `@Cacheable` đọc được.

## 15. TTL, eviction và invalidation trong một đợt làm nóng

Ngay cả khi chỉ một worker warm dataset, cache có thể hoạt động sai về vòng đời:

**1. Hết hạn đồng loạt.** Nếu 50.000 entry được SET gần như cùng lúc với TTL đúng 300 giây, một làn sóng miss có thể tái xuất hiện sau khoảng năm phút. **TTL jitter** làm phân tán thời điểm hết hạn, nhưng phải giữ TTL trong ngân sách độ mới được chấp nhận.

**2. Entry staging hết hạn trước lúc công bố.** Batch mất 10 phút nhưng entry nạp sớm có TTL 5 phút: kiểm tra “đã ghi đủ 50.000” không đồng nghĩa 50.000 entry còn tồn tại khi READY. Cần tính TTL theo thời gian xây dựng và thời gian sử dụng, kiểm tra lại khi publish hoặc thiết kế làm mới sau publish.

**3. Eviction do thiếu dung lượng.** Redis maxmemory hoặc Caffeine maximumSize/maximumWeight có thể loại entry trước TTL. Không nên làm nóng nhiều dữ liệu ít được tái sử dụng đến mức đẩy working set người dùng ra khỏi cache.

**4. Nguồn chuẩn đổi trong khi warm.** Worker có thể nạp giá trị cũ sau khi sự kiện invalidation đã đến. Generation theo nguồn, check version, CDC hoặc kiểm tra đọc trực tiếp ở đường quyết định có thể cần thiết; xóa key hai lần có trì hoãn chỉ giảm một số race, không tạo bảo đảm tuyệt đối.

**5. Active pointer tại nhiều tầng.** Sau khi Redis chuyển `active-generation`, Caffeine hoặc CDN còn có thể giữ con trỏ cũ. Phải quyết định grace period, TTL pointer, thông điệp invalidation và giới hạn độ cũ cho phép.

**6. Không được coi cache là nguồn ra quyết định.** Với giá thanh toán, tồn kho giữ hàng hay quyền đã bị thu hồi, hãy xác minh qua nguồn có thẩm quyền cùng giao dịch/cập nhật có điều kiện phù hợp; warm-up tốt không thay thế tính đúng đắn nghiệp vụ.

## 16. Kiểm soát tải: một worker cũng có thể làm nghẽn nguồn

Khóa hoặc job deduplication chỉ giảm **số worker trùng công việc**, không tự giới hạn **tốc độ nạp**.

| Tài nguyên | Biện pháp | Metric |
| --- | --- | --- |
| Database | Truy vấn batch có index, giới hạn source QPS và concurrency | DB QPS, CPU, connection pool, query p99 |
| API nguồn | Semaphore, quota, timeout, retry backoff có jitter | 429/503, latency và retry count |
| Redis | Pipelining và kích thước lô có kiểm soát | Command QPS, latency, bandwidth, evicted_keys |
| JVM | Stream/phân trang, tránh `findAll()` toàn bộ dataset lớn | Heap, GC pause, OOM, queue depth |
| Worker pool | Giới hạn shard active toàn cụm | Active workers, job queue length |
| Đường đọc fallback | Single-flight, circuit breaker, hạn mức request | Miss QPS, source fallback QPS, API p99 |

Ví dụ với 32 shard logic nhưng chỉ cho **2 shard chạy đồng thời**. Mỗi shard dùng batch 200 key và giới hạn tốc độ đọc nguồn. Con số chỉ để mô tả cấu hình, không phải mặc định tối ưu.

Nếu dữ liệu nguồn thay đổi trong lúc duyệt, phân trang theo **offset** có thể gặp trùng hoặc thiếu phần tử. Cần thứ tự ổn định, keyset pagination, snapshot/watermark hoặc chiến lược quét được nguồn hỗ trợ để xác minh đầy đủ.

Retry nhiều worker cùng lúc sau lỗi nguồn có thể tạo **retry storm**. Đặt giới hạn retry, backoff/jitter, checkpoint và trạng thái FAILED có thể quan sát; không tự động khởi động lại toàn bộ 50.000 key cho mỗi lỗi tạm thời.

## 17. Worker chết, mất lease và các tình huống phục hồi

| Lỗi | Rủi ro | Cách xử lý cần cân nhắc |
| --- | --- | --- |
| Worker chết sau 10.000/50.000 key | Staging chưa đủ; task bị bỏ dở | Checkpoint bền, lease hết hạn, retry shard; chưa READY |
| Owner pause vượt TTL lock | Hai worker có thể cùng tải | Gia hạn có token, fencing ở publish, job idempotent |
| Redis failover làm mất lock | Nhiều worker có thể tự nhận ownership | Bảo đảm coordination phù hợp SLA; không chỉ tin lock để bảo vệ phiên bản |
| Redis SET lỗi một số key | Staging có khoảng trống | Kiểm tra từng batch, completeness, retry có giới hạn |
| Source timeout hoặc trả lỗi | Đọc thiếu/trễ | Giữ active cũ, báo FAILED/PARTIAL; không phát READY giả |
| Version 1843 xuất hiện khi 1842 đang warm | Worker cũ có thể công bố muộn | So sánh version tăng đơn điệu ở nơi nhận publish |
| Shard hoàn thành nhưng checksum sai | Reader có thể thấy dữ liệu bị thiếu/hỏng | Verify từ nguồn, không đưa shard vào tập hoàn tất |
| Key staging hết hạn hoặc bị eviction | READY trỏ tới key đã mất | TTL đủ dài, đo capacity, kiểm tra tồn tại khi cần |
| Caffeine còn pointer cũ | Một số JVM đọc generation trước | Invalidations hoặc TTL pointer; giữ grace period |
| Worker mất kết nối trong khi ghi | Không rõ SET đã thành công chưa | Retry idempotent theo namespace/version, kiểm tra trạng thái thực tế |
| Generation orphan sau nhiều lần thử | Phình Redis và làm eviction key nóng | Cleanup/TTL theo generation, không xóa active hoặc phiên bản có reader đang dùng |

**Không nhận ACK của một thao tác không nhất thiết có nghĩa thao tác đã thất bại.** Trong network timeout, worker có thể không biết Redis đã nhận SET hay chưa. Vì vậy các lần ghi staging cần có key/phiên bản ổn định và idempotent, không dựa vào giả định “chưa nhận response nên chắc chắn chưa ghi”.

Nếu job có hậu quả lớn, trạng thái job và retry cần được quản lý bởi một nơi **bền vững qua restart**; timer trong bộ nhớ mỗi JVM không đủ để cam kết luôn phục hồi.

## 18. Các chỉ số chứng minh chống nạp trùng có hiệu quả

| Metric | Điều phải giải thích |
| --- | --- |
| Warm-up jobs started theo dataset/version | Có bao nhiêu lần cùng task được kích hoạt? |
| Lease acquired/rejected | Process thừa đã bỏ qua job đúng lúc không? |
| Active workers/shards | Tổng mức song song có vượt ngân sách không? |
| Source requests / batch | Một đợt warm tạo bao nhiêu lượt đọc DB/API nguồn? |
| **Duplicate load factor** | Bao nhiêu lần đọc nguồn vượt lượng cần thiết về logic? |
| Warm-up duration p95/p99 | Batch có hoàn tất trước thời điểm cần phục vụ không? |
| Expected vs verified keys / bytes | Dữ liệu READY có đầy đủ đúng hợp đồng? |
| Rejected stale publish | Có worker cũ cố đưa active về version thấp hơn? |
| Lease expiry / renewal failure / retries | Ownership có ổn định không, mất bao nhiêu công việc? |
| Redis eviction / used memory / capacity | Warm-up có làm đầy cache và mất hot set không? |
| Caffeine/Redis hit, API p95/p99 | Người dùng thực sự nhận được lợi ích gì? |
| Stale-read count, invalidation lag | Các bản sao đã công bố có đủ mới không? |

Một tỷ số chẩn đoán:

\[
\mathrm{Duplicate\ load\ factor}
= \frac{\text{lượt load nguồn thực tế trong warm-up}}
{\text{lượt load tối thiểu theo kế hoạch để tạo dataset}}.
\]

Ví dụ, tám instance cùng nạp 50.000 entry thì factor gần **8** trong giả định mỗi lượt đọc tương ứng một entry; với job deduplication hoàn hảo, không retry, factor gần **1**. Nếu loader sử dụng truy vấn theo batch, cần định nghĩa mẫu số theo số bản ghi hoặc số batch một cách nhất quán.

Đừng đưa từng product ID, request ID hoặc task ID có cardinality cao vào metric label. Dùng dataset type, status, shard class, vùng hoặc nhóm tenant; ID cụ thể có thể ở log/trace có kiểm soát.

## 19. Kiểm thử đồng thời có chủ đích

### A. Hai instance cùng nhận lệnh warm

1. Không có generation mới READY.
2. Cho A và B đều đọc trạng thái chưa READY.
3. Dùng barrier để cả hai cùng thử nhận lease cho taskId.
4. Xác minh trong điều kiện Redis bình thường chỉ một instance nhận quyền; B không bắt đầu tải cùng dataset.
5. Sau khi A công bố và thả lease, cho B kiểm tra lại: B phải thấy READY và **không nạp lại**.

### B. A mất lease, B nhận quyền rồi A trở lại

1. A nạp nửa bộ dữ liệu rồi bị pause vượt TTL lease.
2. B nhận lease mới, nạp và công bố version mới.
3. Thả A để nó cố ghi metadata hoặc publish version cũ.
4. Xác minh **active không lùi phiên bản**, và A không xóa lock của B.
5. Đo phần nguồn bị nạp lại để biết còn bao nhiêu duplicate work trong failure mode.

### C. Hai generation chạy chồng

1. W1 warm source version 1842.
2. Source commit 1843, W2 nạp và công bố 1843 trước.
3. W1 hoàn tất muộn và thử publish 1842.
4. Xác minh publish cũ bị từ chối; reader vẫn chọn generation 1843.
5. Kiểm tra generation 1842 còn grace period cho request đã lấy pointer cũ.

### D. Thiếu entry hoặc TTL staging hết sớm

1. Cấu hình job cần 10.000 entry; giả lập một SET thất bại.
2. Xác minh verifier không cho công bố như bộ dữ liệu hoàn chỉnh.
3. Retry đúng shard với checkpoint, không nạp lại hết nếu không cần.
4. Cho batch chạy dài hơn TTL vài key đầu; xác minh readiness check phát hiện thiếu.

### E. Nguồn cập nhật giữa warm-up

1. Bắt đầu nạp A=v1 rồi dừng worker.
2. Source sửa A=v2, thêm B.
3. Tiếp tục worker; so sánh với hợp đồng snapshot/CDC hoặc best-effort.
4. Đường quyết định quan trọng vẫn phải xác nhận ở nguồn có thẩm quyền.

### F. Redis L2 và Caffeine L1

1. Warm Redis L2 một lần.
2. Khởi động hai JVM, chỉ nạp hot subset từ Redis vào Caffeine local.
3. Publish generation mới; kiểm tra từng JVM không giữ pointer cũ vượt ngân sách.
4. So sánh source QPS, Redis QPS, cache hit, eviction và API p99 trước/sau.

Dùng barrier/latch và fake source đếm invocation hoặc hooks tại các bước SET/publish; **không chỉ ngủ ngẫu nhiên chờ race xuất hiện**. Kiểm tra cả trạng thái cuối, thứ tự version, số lượt load và kết quả thấy bởi reader.

## 20. Tình huống thiết kế: rollout tám instance và warm 20.000 hot keys

Một hệ thống bán hàng có 8 instance Spring Boot, Caffeine L1 từng JVM, Redis L2 chung và DB sản phẩm. Trong 200.000 sản phẩm, chỉ 20.000 key được truy cập thường xuyên cần pre-warm.

**Trạng thái ban đầu:** mọi instance tự chạy `warmPopularProducts()` khi khởi động, gây đỉnh DB QPS. Đôi khi một worker chậm ghi bản cũ sau khi hệ thống cập nhật giá, làm giảm độ mới.

Phương án triển khai:

1. Scheduler tạo một task duy nhất cho **dataset + tenant + locale + sourceVersion**.
2. Chia thành **8 shard** theo hàm hash ổn định; chỉ **2 shard chạy đồng thời** theo ngân sách DB.
3. Worker nhận shard bằng lease, có retry/checkpoint, nạp theo batch và giới hạn tốc độ.
4. Ghi kết quả vào **Redis staging theo generation**; không ghi đè active generation trong quá trình nạp.
5. Dùng snapshot/version của nguồn hoặc policy best-effort được công bố rõ, xử lý thay đổi trong lúc nạp.
6. Verify key count/checksum và TTL của entry; READY chỉ sau khi shard bắt buộc hoàn tất.
7. Publisher dùng conditional swap, chỉ chuyển pointer sang version mới hơn.
8. Caffeine tại mỗi JVM chỉ lấy một hot subset từ Redis đã READY, không truy vấn lại toàn bộ dataset từ DB.
9. Giữ generation cũ qua grace period, dọn staging orphan; tiếp tục invalidation theo hợp đồng dữ liệu.
10. Đo duplicate load factor, DB QPS, Redis eviction, thời gian READY, hit rate, stale-read và API p95/p99.

Kết quả kỳ vọng là giảm công việc trùng và tránh việc worker cũ công bố đè thế hệ mới. **Không hứa phần trăm giảm QPS/latency** trước khi chạy thực nghiệm với tải thật.

## 21. Hợp đồng kiến trúc để rà soát trước triển khai

~~~yaml
# Ví dụ tài liệu thiết kế, KHÔNG phải cấu hình Spring trực tiếp
dataset: popular-products
sourceOfTruth: product-service
identity: [tenantId, locale, schemaVersion, sourceVersion]
targetCache: redis-L2
localCache: caffeine-L1-hot-subset-only
warmup:
  trigger: deployment-or-new-source-version
  jobId: dataset-plus-identity
  execution: sharded-workers-with-leases
  shardCount: 8
  maxConcurrentShards: 2
  ownerCheck: unique-lease-token
  recovery: durable-checkpoint-and-idempotent-retry
  lostLease: do-not-publish-stale-results
publication:
  target: versioned-staging-namespace
  require: verified-ready
  versionRule: monotonic-authoritative-sourceVersion
  atomicPointerSwap: true
  oldGeneration: reader-grace-period
consistency:
  snapshotPolicy: explicit
  invalidation: after-source-commit
  criticalDecisionReads: authority
capacity:
  entryTtl: sufficient-for-warm-and-serving
  sourceRateLimit: enabled
observe:
  - duplicate-load-factor
  - source-qps
  - warmup-completeness
  - stale-publish-rejected
  - cache-evictions
  - request-p99
~~~

Checklist ra quyết định:

1. **Hai worker có thực sự cùng làm một task không?** Định danh dataset/version/shard có đầy đủ?
2. **Ai là owner và quyền hết hạn thế nào?** Có token, timeout, renewal và retry an toàn?
3. **Worker cũ còn chạy sau mất lease không?** Có fencing khi công bố?
4. **Bộ dữ liệu READY được kiểm chứng bằng gì?** Có tránh publish batch thiếu?
5. **Version đến từ nguồn nào?** Dữ liệu trong generation có nhất quán với version đó?
6. **Có rate limit toàn cụm không?** Tổng concurrency của worker và request fallback bao nhiêu?
7. **TTL và bộ nhớ có đủ không?** Key staging đầu tiên có còn hiệu lực lúc READY?
8. **L1/L2 khác nhau ở đâu?** Có vô tình nhân số DB load theo số JVM?
9. **Có phục hồi sau crash và failover không?** Job state, checkpoint và orphan cleanup đã rõ?
10. **Có số liệu chứng minh lợi ích không?** Source QPS, stale-read count và API p99 đã được theo dõi?

## 22. Câu hỏi tự kiểm tra

1. Tại sao một `@Scheduled` đặt trong tám Spring Boot instance có thể tạo tám lần nạp cùng dataset?
2. Redis `SET ... NX PX` giải quyết được phần nào và không giải quyết được race nào khi owner bị pause quá lease?
3. Vì sao cần kiểm tra lại READY **sau khi** lấy lease?
4. Giải phóng lock bằng `DEL` vô điều kiện có thể xóa nhầm lock của ai?
5. Một timestamp cục bộ có thể là fencing token đáng tin giữa nhiều JVM không? Vì sao?
6. W2 publish v1843 trước W1 v1842: nơi nhận phải kiểm tra điều kiện nào?
7. Với 50.000 key yêu cầu, 49.999 key có đủ để READY không? Câu trả lời phụ thuộc hợp đồng gì?
8. Warm-up mất 10 phút, TTL entry 5 phút: chuyện gì xảy ra với các key nạp sớm?
9. Vì sao nên warm Redis L2 một lần nhưng Caffeine L1 có thể nạp hot subset riêng ở từng JVM?
10. 64 shard luôn nhanh hơn 8 shard không? Cần xem giới hạn nào của DB và Redis?
11. Một nguồn read replica có thể làm snapshot stale dù chỉ một worker nạp không?
12. Hãy thiết kế kiểm thử A mất lease, B công bố version mới, A thử công bố version cũ.
13. Tại sao có một leader bình thường không đồng nghĩa toàn workflow thực hiện exactly once?
14. Metric nào đo hiệu quả giảm công việc trùng tốt hơn việc chỉ nhìn cache hit rate?

## 23. Kết luận: phối hợp nạp và kiểm soát kết quả được công bố

**Ngăn nhiều tiến trình cùng làm nóng một tập dữ liệu đòi hỏi cả điều phối công việc và bảo vệ phiên bản kết quả.** Lease hoặc job queue giúp tránh nạp trùng trong điều kiện bình thường. Checkpoint, retry idempotent và trạng thái job bền vững giúp phục hồi sau lỗi. Fencing/generation ngăn worker cũ công bố đè dữ liệu mới. Rate limiting, TTL, eviction và observability bảo vệ nguồn chuẩn và bộ nhớ.

Trong **DATA_CACHING**, Redis phù hợp làm tầng chia sẻ dataset đã công bố; Caffeine phù hợp với hot set cục bộ và atomic loading theo key trong JVM; Spring Cache cần được kiểm tra provider/đường ghi thực tế, không nên coi annotation là cơ chế điều phối warm-up giữa các instance.

**Warm-up thành công không chỉ là cache có nhiều key, mà là đúng tập dữ liệu, đúng phiên bản, chi phí nguồn có kiểm soát, có khả năng phục hồi và thực sự cải thiện độ trễ cũng như tải vận hành.**
