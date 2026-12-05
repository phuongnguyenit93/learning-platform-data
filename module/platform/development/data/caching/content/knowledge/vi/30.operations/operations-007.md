# Xóa theo nhóm khóa thay vì xóa toàn bộ theo thói quen

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao `FLUSHALL`, `FLUSHDB`, xóa wildcard quá rộng hoặc `@CacheEvict(allEntries = true)` không nên là phản xạ mặc định khi dữ liệu thay đổi.
- Xác định **phạm vi ảnh hưởng** (*blast radius*) theo môi trường, service, tenant, loại dữ liệu, namespace, thế hệ và nhóm khóa cần xóa.
- Thiết kế key/prefix có chủ sở hữu, dùng được cho selective invalidation và tránh key collision hoặc lộ dữ liệu giữa tenant.
- So sánh **xóa khóa chính xác**, **xóa theo prefix bằng SCAN + UNLINK/DEL**, **reverse index/tag**, **namespace generation** và **TTL** theo chi phí, độ chính xác và khả năng rollback.
- Nêu đúng semantics Redis `SCAN`, khác với `KEYS`; kiểm soát batch, rate, bộ nhớ, cursor, giới hạn số khóa và Redis Cluster.
- Phối hợp xóa Redis L2 với Caffeine L1 ở nhiều JVM và Spring Cache mà không giả định một lệnh Redis tự vô hiệu hóa toàn bộ tầng đọc.
- Chống stale refill, cache stampede và replica lag khi nhóm khóa vừa bị invalidate; xác định khi nào cần sourceVersion, generation, tombstone hoặc conditional update.
- Thiết lập runbook **dry run → phê duyệt phạm vi → thực thi có throttle → quan sát → xác minh → rollback/cứu hộ** cho việc xóa cache ở production.
- Kiểm thử quyền hạn, concurrency, TTL, lỗi một phần, outage, hiệu năng và giám sát trước khi cho phép thao tác hàng loạt.

## 1. “Xóa toàn bộ để chắc ăn” là một rủi ro vận hành

Trong module **DATA_CACHING**, Caffeine, Redis và Spring Cache được đưa vào hệ thống để giảm latency, giảm tải nguồn và có thể phục vụ data được phép stale khi nguồn gặp lỗi. Khi giá, danh mục hoặc projection thay đổi, nhóm vận hành đôi khi chọn:

```text
"Không chắc key nào sai, cứ xóa hết cache rồi nạp lại."
```

Cách này có thể làm biến mất một lỗi hiển thị nhất thời nhưng đồng thời:

- Biến hàng triệu **cache hits** thành **misses** trong cùng vài giây.
- Tăng QPS vào database, API downstream hoặc hệ thống thanh toán/đơn hàng.
- Gây thundering herd/cache stampede, hết connection pool, tăng p99 và 5xx.
- Làm mất metadata phục vụ idempotency, throttling, session hoặc version floor nếu Redis bị dùng chung.
- Xóa dữ liệu giữa các tenant/service không liên quan, dẫn đến mất ổn định diện rộng.
- Khiến hệ thống **khó điều tra nguyên nhân**, vì bằng chứng cached value và TTL đã bị loại bỏ.
- Có thể làm lộ một trạng thái sai khác: loader cũ ghi lại value lỗi thời sau khi nhóm khóa đã bị xóa.

**Nguyên tắc:** chỉ xóa **tập khóa nhỏ nhất đã chứng minh cần vô hiệu hóa**, với chi phí truy vấn nguồn và phạm vi ảnh hưởng đã được dự tính. Một thao tác “an toàn về xóa bytes” chưa chắc an toàn về nghiệp vụ hoặc availability.

## 2. Xác định blast radius trước khi chọn câu lệnh

Nhóm khóa là một tập mục cache cùng **quy tắc sở hữu và hiệu lực**; nó không đơn thuần là một chuỗi wildcard.

| Chiều phạm vi | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Environment | `dev`, `staging`, `prod` | Có đúng cluster và môi trường? |
| Service/owner | `catalog`, `pricing`, `order-view` | Ai được quyết định invalidation? |
| Tenant | `t9` | Có quyền thao tác tenant này? |
| Cache namespace | `product-detail`, `query-result` | Cần xóa projection nào? |
| Schema/key version | `v3` | Khóa mới/cũ đang cùng tồn tại? |
| Resource group | `category:desk`, `product:42` | Tập record bị thay đổi là gì? |
| Data criticality | public catalog vs session/idempotency | Xóa có phá workflow đang chạy không? |
| Cache tier | CDN, Caffeine, Redis | Xóa tại tầng nào, những tầng còn lại ra sao? |
| Operation epoch | version/generation `g18` | Có loader cũ ghi lại key sau xóa? |

Một thay đổi mô tả sản phẩm `42` của tenant `t9` có thể chỉ yêu cầu invalidation:
- Chi tiết sản phẩm đó theo các locale liên quan.
- Một số danh sách/tổng hợp chứa sản phẩm đó.
- Các response HTTP/CDN nếu hợp đồng freshness yêu cầu.

Nó **không** đồng nghĩa cần xóa Redis `prod:*` hoặc mọi session người dùng.

### Phạm vi theo domain owner

Nên có bảng ownership đã được cập nhật:

| Data | Nguồn chuẩn | Ai phát sự kiện | Cache cần xét | Hành động được phép |
| --- | --- | --- | --- | --- |
| Product title/detail | Catalog | Catalog writer | product detail/list/search projection | Invalidate đúng dependency |
| Final price quote | Pricing | Pricing owner | price hint, quote view | Version/validUntil; không dùng cache để commit giá |
| Stock hint | Inventory | Inventory owner | stock read model | Evict/hạ TTL; reserve tại Inventory source |
| Order summary | Order | Order owner | order-view theo tenant | Invalidate chính xác order/version |
| Authorization | AuthZ owner | Policy/revoke event | entitlement/read projection | Không để stale grant cấp quyền nhạy cảm |
| Idempotency result | Command owner | Operation state machine | operation IDs | **Không xóa bừa** khi lệnh đang xử lý |

Một cache shared cluster không đồng nghĩa mọi service có quyền flush nó.

## 3. Chọn mức xóa nhỏ nhất có thể

Thứ tự ưu tiên thường là:

1. **Một key chính xác** nếu biết resource và representation bị thay đổi.
2. **Một tập key đã tính rõ** từ dependency mapping, có giới hạn cardinality.
3. **Nhóm có key prefix riêng** với ownership/tenant/schema đúng.
4. **Namespace generation bump** nếu cần vô hiệu hóa logic một nhóm lớn với protocol hỗ trợ.
5. **Scheduled cleanup có throttle** nếu key cũ không còn sử dụng nhưng vẫn chiếm RAM.
6. **Full namespace/DB flush** chỉ khi có bằng chứng phạm vi, owner authorization và runbook khẩn cấp rõ; không dùng như mặc định.

| Cơ chế | Chi phí chính | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| `DEL exactKey` | O(số keys) và công dọn dữ liệu | Chính xác, dễ audit | Phải biết đủ dependency |
| `UNLINK exactKey` | Dọn memory bất đồng bộ ở Redis hỗ trợ | Giảm blocking khi value lớn | Memory reclaim không tức thời |
| `SCAN MATCH prefix` + batch `UNLINK` | Scan keyspace + xóa từng nhóm | Không khóa server lâu như `KEYS` | Scan duplicates/changes; rate và scope phải chặt |
| Reverse index/tag | Duy trì membership index | Xóa nhóm nghiệp vụ chính xác | Membership bị thiếu/stale, thêm memory/transaction |
| Generation/keyspace version | Tạo key mới; old không còn được lookup | Cutover logic nhanh | Old keys còn chiếm memory; generation rollout nhất quán |
| TTL/expiry | Không cần quét tức thời | Giới hạn lifetime | Không đạt yêu cầu revoke ngay |
| `FLUSHDB/FLUSHALL` | Toàn DB/toàn instance/cluster theo phạm vi lệnh | Chỉ phù hợp sự cố phạm vi cực lớn đã kiểm soát | Mất dữ liệu ngoài phạm vi, stampede/availability |

Không có phương án nào “luôn tốt nhất”. Phải bắt đầu từ **hợp đồng dữ liệu và cost of invalidation**, không bắt đầu từ cú pháp Redis.

## 4. Thiết kế cache key để có thể xóa đúng nhóm

Một quy ước minh họa:

```text
prod:catalog:v3:tenant:t9:product:42:locale:vi
prod:catalog:v3:tenant:t9:product:42:locale:en
prod:catalog:v3:tenant:t9:list:category:desk:page:1:sort:popular
prod:catalog:v3:tenant:t9:search:qhash:abc123
prod:pricing:v2:tenant:t9:quote:operation-789
prod:order-view:v4:tenant:t9:order:1001
```

Tập khóa có tiền tố rõ giúp một thao tác được giới hạn:

```text
prod:catalog:v3:tenant:t9:product:42:
```

Tuy nhiên, prefix này không tự bao gồm `list/search` có chứa product 42. **Xóa theo prefix chỉ tìm key cùng cú pháp**, không biết các dependency ở cấp nghiệp vụ.

### Key design checklist

- Environment và owner ở đầu, không dùng một prefix `cache:` chung cho mọi hệ.
- Đặt tenant scope đã xác thực vào key nếu value phụ thuộc tenant.
- Có schema/generation khi representation có thể thay đổi.
- Thứ tự thành phần nhất quán để dễ xác định nhóm.
- Không đặt raw token/password/email/PII vào key; hash/canonical ID phù hợp khi cần.
- Các field ảnh hưởng value như locale, currency, policy scope phải có trong key hoặc projection.
- Ghi tài liệu ai phát sự kiện invalidation và group nào bị ảnh hưởng.
- Dùng delimiter/encoding nhất quán để tránh `tenant:t9` match nhầm `tenant:t90`.
- Không nhận wildcard/prefix raw từ một HTTP client không được authorize.

Một keyspace có thể **không cần quét** nếu app giữ mapping từ entity → cache entries hoặc dùng key generation.

## 5. “Theo nhóm” phải có ranh giới kết thúc rõ

Hai pattern này **không tương đương**:

```text
prod:catalog:v3:tenant:t9:
prod:catalog:v3:tenant:t9:product:42:
```

Pattern đầu có thể gồm **toàn catalog của tenant**; pattern sau chỉ key detail bắt đầu bằng product 42. Dù cùng tenant, blast radius khác nhiều bậc độ lớn.

Ví dụ độ lớn minh họa:

| Scope | Entries ước tính | Read QPS bị ảnh hưởng khi cold | Đánh giá |
| --- | ---: | ---: | --- |
| Một locale của product 42 | 1 | 15/s | Có thể evict trực tiếp |
| Tất cả locale của product 42 | 5 | 60/s | Nhóm hẹp |
| Mọi list của category desk | 3.000 | 900/s | Cần batch/throttle |
| Toàn Catalog tenant t9 | 400.000 | 12.000/s | Rủi ro source surge |
| Toàn Redis shared | 5.000.000+ | 100.000/s | Không chấp nhận như routine |

Những con số chỉ để học cách đánh giá phạm vi, không là số đo môi trường thật. Trước khi xóa, dùng analytics/estimate được phép để xác định *bao nhiêu keys*, *bao nhiêu bytes*, *bao nhiêu hot traffic*, *tối đa bao nhiêu downstream loads*.

## 6. Phân biệt xóa key với xóa dữ liệu nguồn

```mermaid
flowchart LR
    W[Writer] -->|Commit| DB[(Authoritative database)]
    DB -.event sau commit.-> I[Invalidation handler]
    I -->|DEL/UNLINK/generation| RC[Redis L2]
    I -.fan-out/TTL.-> L1[Caffeine L1 nhiều JVM]
    U[Reader] --> L1
    L1 --> RC
    RC -->|MISS| DB
```

Xóa một key Redis:

- **Không xóa** record database.
- **Không tự xóa** Caffeine L1 ở những JVM khác.
- **Không bảo đảm** browser/CDN HTTP cache đã purge.
- **Không ngăn** loader cũ đã đọc nguồn trước commit ghi lại value cũ.
- **Không tự đồng bộ** query-result caches chứa dependency gián tiếp.
- **Không biến** thao tác xóa cache thành transaction nguyên tử với DB commit.

Ngược lại, một command ghi transaction phải được nguồn có thẩm quyền kiểm tra invariant, dù cache bị xóa/không xóa.

## 7. Cẩn trọng với FLUSHDB và FLUSHALL

Hai lệnh thường bị dùng sai trong vận hành:

- `FLUSHDB`: loại các keys trong Redis logical database hiện tại theo phạm vi server/lệnh; không phải “chỉ namespace service của tôi”.
- `FLUSHALL`: loại các keys thuộc mọi logical databases của Redis server/instance theo semantics triển khai; trên Cluster, không nên suy một lệnh ở một node tự động xử lý toàn bộ các nodes.
- Tùy Redis/version/config, các lệnh có thể có chế độ `ASYNC`, nhưng **không giảm blast radius**: nonblocking memory reclaim không có nghĩa an toàn cho nghiệp vụ.
- Với managed Redis/proxy/Redis-compatible offerings, phạm vi và quyền lệnh có thể bị giới hạn; cần kiểm tra tài liệu phiên bản/provider.

```text
ANTI-PATTERN:
  Writer commit đổi category product.
  Operator: "FLUSHALL để bảo đảm sạch".
  Hậu quả: product, session, idempotency, rate-limit,
           all other services cold-cache cùng lúc.
```

**Không đưa `FLUSHALL` vào script định kỳ hoặc hook deploy** nếu không có thiết kế ownership hoàn toàn độc lập, quy trình phê duyệt và mục tiêu vận hành rõ. Trong môi trường production shared, biện pháp mặc định phải là **selective, authorized and rate-limited**.

## 8. Redis KEYS không phải cách duyệt key production

`KEYS pattern` trả danh sách matching keys bằng một phép duyệt keyspace có thể gây tắc server khi số keys lớn. Mặc dù tiện dùng ở Redis test nhỏ, chạy `KEYS *` hoặc pattern rộng trong production có thể tạo latency spike và tiêu hao băng thông/memory cho kết quả lớn.

Dùng **`SCAN` incremental** khi thật sự cần tìm keys theo prefix:

```redis
SCAN 0 MATCH prod:catalog:v3:tenant:t9:product:42:* COUNT 200
```

Một `SCAN` trả **cursor mới + một batch keys**; lặp đến cursor `0` mới kết thúc vòng quét. Tuy nhiên:

- `COUNT` là **hint** về lượng công việc, không đảm bảo đúng 200 keys.
- `MATCH` là filter; server vẫn có thể phải duyệt nhiều keys không thuộc prefix.
- Một batch có thể rỗng nhưng cursor **chưa về 0**.
- `SCAN` có thể trả **một key nhiều lần**; xóa phải idempotent.
- Khi keyspace thay đổi trong lúc quét, tập keys **mới được thêm/xóa** có thể không được thấy theo cách người dùng mong muốn.
- SCAN **không tạo snapshot nhất quán**; không chứng minh mọi matching key đã bị xóa nếu writer vẫn ghi.
- Toàn Redis Cluster phải xét node/shard routing; `SCAN` trên một node thường không duyệt mọi master.

### SCAN còn chi phí vận hành

Một SCAN lọc prefix rất hẹp trên một Redis instance có hàng chục triệu keys vẫn có thể cần nhiều vòng lặp. Không “không ảnh hưởng nguồn” chỉ vì sử dụng SCAN; đo elapsed, CPU, traffic, số keys và giới hạn job.

## 9. UNLINK và DEL: khác nhau ở cách thu hồi bộ nhớ

`DEL key` loại bỏ key và xử lý việc xóa giá trị theo semantics Redis, có thể tốn nhiều thời gian cho value lớn/collection phức tạp.

`UNLINK key` loại khỏi keyspace để lookup tiếp theo không thấy, còn memory được thu hồi **bất đồng bộ** trên thread xử lý giải phóng (theo implementation Redis hỗ trợ).

| Thuộc tính | DEL | UNLINK |
| --- | --- | --- |
| Key ngừng được lookup sau lệnh thành công | Có | Có |
| Memory reclaimed ngay trong operation | Thường phần công việc xử lý nằm trong lệnh | Phần lớn việc reclaim có thể chạy nền |
| Phù hợp với large collections | Cần cân nhắc latency | Thường giảm blocking |
| Có nghĩa xóa xuyên DB transaction | Không | Không |
| Xóa Caffeine/browser copies | Không | Không |
| Tự ngăn loader put lại | Không | Không |

**Caveat:** UNLINK không làm bytes biến mất tức thì khỏi physical memory; sau khi xóa số lượng lớn, `used_memory`/allocator/replica có thể thay đổi trễ. Monitor memory reclaim backlog và peak RAM khi batch deletion; không giả sau UNLINK lập tức có capacity để nạp lại toàn bộ namespace.

## 10. Khi nào nên tránh scan-and-delete?

`SCAN MATCH` + `UNLINK` là một công cụ vận hành, **không phải invalidation protocol duy nhất**.

Không nên scan-and-delete khi:

- Tập khóa có thể xác định chính xác từ entity IDs.
- Business requirement yêu cầu không được phục vụ bản cũ sau commit; scan có thể kéo dài và bỏ sót keys mới trong lúc quét.
- Namespace có thể được chuyển generation nguyên tử ở logical routing layer với protocol tin cậy.
- Redis đang quá tải, quét toàn keyspace làm source/network thêm áp lực.
- Không có quyền xóa keys tenant khác nhưng pattern nhập vào quá rộng.
- Có concurrent writers/loaders tiếp tục ghi key cũ trong lúc scan.
- Một scan trên một cluster node bị nhầm là đã xóa sạch cả Cluster.

Một thao tác xóa theo nhóm dùng trong **operational cleanup** nên đi sau một invalidation correctness protocol được thiết kế riêng. Đừng dùng SCAN để hứa atomic cutover.


## 11. Thiết kế hai pha: xác định phạm vi trước, xóa có kiểm soát sau

Một runbook tốt không thực hiện lệnh xóa ngay khi operator nhập prefix. Nó chia hai pha:

```text
PLAN (read-only)
  - Nhận yêu cầu namespace/scope có chủ sở hữu.
  - Chuẩn hóa tenant, environment, prefix, key version.
  - Kiểm tra phê duyệt và rule tối đa số keys/bytes.
  - Ước tính keys, dung lượng, hot traffic, nguồn sẽ bị miss.
  - Trả operationId + kế hoạch có thời hạn.

EXECUTE (authorized)
  - Xác minh lại đúng target/cluster/approval.
  - Ghi audit event và bắt đầu batch có giới hạn.
  - SCAN incremental / exact-key deletes / generation switch.
  - Rate limit, retry hữu hạn, phát hiện kết quả một phần.
  - Giám sát Redis/source QPS/p99, stop khi chạm guardrail.
  - Verify theo phương pháp thích hợp, không tuyên bố atomic.
```

### Những trường không thể thiếu trong kế hoạch

| Trường | Ví dụ |
| --- | --- |
| `operationId` | `evict-2026-042` |
| `environment / cluster` | `prod / catalog-redis` |
| `owner / namespace` | `Catalog / product-detail:v3` |
| `tenantScope` | `t9` đã phê duyệt |
| `keyPrefix` | `prod:catalog:v3:tenant:t9:product:42:` |
| `reason` | `Product42TitleChanged` |
| `sourceCommitVersion` | `118` |
| `estimatedKeys / estimatedBytes` | `5 / 20 KiB` |
| `maxCandidates / maxDeletes` | `100 / 100` |
| `maxDeleteOpsPerSecond` | `20` |
| `expectedMissQps / sourceBudget` | `60/s / 200/s` |
| `dryRun / approvals` | `true / approved by Catalog owner` |
| `stopConditions` | `DB p99, Redis CPU, error rate` |
| `createdAt / expiresAt` | Mốc hết hiệu lực của plan |

Không để một plan cũ được dùng lại sau khi topology/ownership/key version đã thay đổi. Đặc biệt không trộn **input prefix tự do** từ user với danh sách cache namespaces đã được phê duyệt.

## 12. Ví dụ thuật toán Redis SCAN + UNLINK có giới hạn

Nếu nhóm không có reverse index và bắt buộc quét Redis, code cần **giới hạn scope, số candidate, batch và QPS**, chứ không chỉ gọi `SCAN` rồi xóa tất cả.

Pseudocode:

```text
function scopedPurge(approvedScope, dryRun, maxCandidates, batchSize):
    assert approvedScope.owner == "catalog"
    assert approvedScope.environment == expectedEnvironment
    assert approvedScope.tenant is authorized
    assert approvedScope.prefix ends with delimiter ":"
    assert maxCandidates <= safetyPolicy.maxCandidates
    assert 0 < batchSize <= safetyPolicy.maxBatch
    assert target is exact approved Redis endpoint

    cursor = 0
    seen = 0
    deleted = 0
    complete = false

    do:
        (cursor, keys) = SCAN(cursor, MATCH approvedPrefix + "*", COUNT hint)
        for key in keys:
            if not keyStartsWithExactApprovedPrefix(key):
                abort("unexpected key")
            seen += 1
            if seen > maxCandidates:
                abortWithPartialReport("limit reached")
            if not dryRun:
                add key to bounded batch
                if batch is full:
                    acquire tokens for delete cost
                    UNLINK(batch)
                    record attempted/removed/error
                    clear batch
    while cursor != 0 and not aborted

    if not dryRun and not aborted and batch not empty:
        acquire tokens
        UNLINK(batch)

    complete = (cursor == 0 and not aborted)
    return {seen, deleted, complete, errors, operationId}
```

**Đây là thuật toán minh họa, chưa phải tool production hoàn chỉnh.** Còn cần TTL của plan, cancellation, retry idempotent, node/cluster traversal, bytes budget, audit, concurrent writers, key encoding, escaping glob metacharacters, nguồn bảo vệ và chính sách xác minh sau khi job chạy.

### Vì sao kiểm tra lại prefix sau SCAN?

`MATCH` có cú pháp glob, không phải prefix string thuần. Nếu người gọi có thể đưa `*`, `?` hoặc character classes `[...]` vào “prefix”, phạm vi match có thể lớn hơn họ tưởng. Dùng **tập namespace đã định nghĩa** và canonicalize/escape đầu vào, rồi kiểm tra raw key thực tế bắt đầu bằng prefix đã được phê duyệt. Trong các key names có encoding tùy ý, phải so bytes theo encoding đã thiết kế, không tùy tiện đổi chúng sang Unicode không xác định.

### Dừng giữa chừng không đồng nghĩa thất bại cần rollback toàn bộ

Nếu đã UNLINK 60/100 keys rồi job bị dừng vì DB p99, báo:
- **60 keys removed** theo kết quả lệnh đã xác nhận.
- **partial execution**; những keys còn lại chưa được xử lý.
- Những keys có thể vừa được loader tái tạo trong lúc chạy.
- Khả năng re-run idempotent với guard và sau khi nguồn ổn định.

Không gọi `complete=true` chỉ vì vòng SCAN của **một node** kết thúc khi thực tế có nhiều cluster masters.

## 13. Redis Java/Spring Data: ví dụ quét trên một node đã được cho phép

Trong trường hợp deployment đã xác minh đúng **single Redis node** và prefix có thể bị xóa theo nghiệp vụ, một wrapper minh họa:

```java
public record PurgeResult(
    long candidates,
    long removed,
    boolean scanCompleted
) {}

public final class ScopedKeyPurger {
    private final RedisConnectionFactory connections;
    private final String approvedPrefix;

    public ScopedKeyPurger(
            RedisConnectionFactory connections,
            String approvedPrefix) {
        // Chỉ một group đã được cố định/ủy quyền trong ví dụ.
        // Production: resolve từ scope allowlist và signed plan.
        if (!approvedPrefix.equals(
                "prod:catalog:v3:tenant:t9:product:42:")) {
            throw new IllegalArgumentException("Unapproved key scope");
        }
        this.connections = connections;
        this.approvedPrefix = approvedPrefix;
    }

    public PurgeResult purge(
            int maxCandidates, boolean dryRun) {
        if (maxCandidates <= 0 || maxCandidates > 1000) {
            throw new IllegalArgumentException("Unsafe limit");
        }
        ScanOptions options = ScanOptions.scanOptions()
            .match(approvedPrefix + "*")
            .count(100)
            .build();

        long observed = 0;
        long removed = 0;
        boolean completed = true;

        try (RedisConnection connection = connections.getConnection();
             Cursor<byte[]> cursor = connection.scan(options)) {
            while (cursor.hasNext()) {
                byte[] key = cursor.next();
                // Production: compare exact bytes/prefix encoding.
                String decoded = new String(
                    key, StandardCharsets.UTF_8);
                if (!decoded.startsWith(approvedPrefix)) {
                    throw new IllegalStateException("Scope mismatch");
                }
                if (observed >= maxCandidates) {
                    completed = false;
                    break;
                }
                observed++;
                if (!dryRun) {
                    Long count = connection.unlink(key);
                    removed += count == null ? 0 : count;
                    // Production: rate limit and bounded batched UNLINK.
                }
            }
        }
        return new PurgeResult(observed, removed, completed);
    }
}
```

Mẫu trên cố ý **giới hạn 1.000 candidates** và đơn giản hóa xóa từng key để nhấn mạnh correctness. Đây **không phải công cụ sẵn sàng chạy production**: không có rate limiter, batch pipeline, approvals, resume cursor, cluster traversal hoặc xử lý network timeout (UNLINK có thể đã thành công dù client không nhận ACK). Trong Redis Cluster, `RedisConnection.scan` trên một connection không đảm bảo quét toàn bộ masters; cần cơ chế node-by-node/cluster-aware phù hợp Redis driver và provider đang dùng.

Ngoài ra:
- **Không lấy `approvedPrefix` từ raw request** hoặc để người dùng tùy ý đặt `prod:`.
- Đặt Redis ACL identity cho phép UNLINK đúng namespace; không dùng admin user.
- Nếu key names có byte sequences không phải UTF-8, kiểm tra prefix trên bytes.
- Thao tác retry nên theo `operationId` và key đã xác minh; `UNLINK` với key không tồn tại trả số removed có thể bằng 0, không phải lỗi bắt buộc.
- Rate limiting phải bao phủ cả SCAN lẫn UNLINK, không chỉ phần xóa.
- Nếu chưa có proof toàn bộ candidate keys nằm trong scope, **không chạy** thao tác.

## 14. Đừng nhầm “nhóm theo prefix” với “nhóm theo dependency”

Một `list:category:desk` chứa product 42, nhưng key không chứa `product:42`. Khi Product 42 đổi tên, chỉ xóa detail key không làm list/search projection mất hiệu lực.

Ba cách quản lý dependency:

1. **Deterministic keys:** biết sẵn các list variant liên quan (ví dụ category + locale + sort key), tính keys rồi DEL chính xác.
2. **Reverse index/tag membership:** khi ghi projection, ghi quan hệ `product42 → cacheKeys[]`; khi nguồn đổi product, lấy member keys rồi invalidate.
3. **Generation theo nhóm dữ liệu:** mỗi list/search namespace dùng generation được bump khi có thay đổi ảnh hưởng nhiều query keys; reader chỉ lookup generation mới.

### Reverse index minh họa

```text
Key: prod:catalog:v3:tenant:t9:idx:product:42
Value: SET of members:
  prod:catalog:v3:tenant:t9:list:category:desk:page:1
  prod:catalog:v3:tenant:t9:search:qhash:abc123
  prod:catalog:v3:tenant:t9:list:featured:vi
```

Một thay đổi Product42:

```text
1. Catalog COMMIT product v118.
2. Invalidation event (tenant t9, product 42, version 118).
3. Consumer đọc index trong phạm vi có quyền.
4. Batch UNLINK members sau khi kiểm tra prefix/tenant.
5. Invalidate detail keys và Caffeine copies.
6. Dọn membership/đối soát nếu cần.
```

**Rủi ro:** index có thể bị thiếu member nếu app crash giữa cache put và SADD, hoặc chứa member cũ sau eviction. Nếu cần correctness mạnh, phải thiết kế membership update atomic trong Redis cùng slot/giao thức version hoặc dùng generation thay vì cho rằng reverse index luôn đầy đủ. Reverse index còn tốn RAM/CPU và có thể bị hot key.

Đừng coi một entry trong index do app khác thêm là đã được ủy quyền xóa: validate target key nằm trong namespace của owner.

## 15. Keyspace generation: vô hiệu hóa logic trước, dọn vật lý sau

Khi một nhóm query keys quá lớn để xóa nhanh, có thể đổi **generation**:

```text
Before:
  prod:catalog:v3:tenant:t9:list:g17:category:desk:page:1
  prod:catalog:v3:tenant:t9:list:g17:category:desk:page:2
  ...

After source update and generation advance:
  Active generation = g18
  Future readers compute list:g18:...
  Old g17 keys are no longer selected by correct readers.
```

Lợi ích:
- Không phải SCAN hàng trăm nghìn keys trong critical path.
- In-flight loader cố ghi g17 cũng không làm mới namespace g18.
- Có thể expire/delete `g17` theo lịch ngoài giờ với quota.
- Phạm vi bump theo tenant/list domain rõ ràng.

Nhưng generation chỉ an toàn nếu:
- **Nguồn tạo thế hệ có tính đơn điệu** và cập nhật sau commit tương ứng.
- Tất cả readers (kể cả Caffeine L1, scheduled workers) nhất quán về cách chọn generation hoặc kiểm tra nguồn đủ mới khi cần.
- Redis failover không làm marker generation lùi mà silent re-activate g17.
- API yêu cầu read-your-writes/current version không bị giữ trong g17 bởi một JVM chưa nhận event.
- Generation key không hết TTL trước old writer/reader windows theo protocol.
- Old generations không tích tụ RAM mãi; có retention/cleanup.
- Không bump toàn tenant cho một thay đổi nhỏ nếu rủi ro cold cache quá lớn.

**Generation không làm Redis tự xóa bytes cũ.** Nó là **logical namespace cutover**, còn physical cleanup là một công việc riêng.

### Chống write quay lại generation cũ

Reader bắt đầu trước bump có thể vẫn trả dữ liệu theo chính sách stale được phép; nếu nghiệp vụ đòi current-version guarantee, phải kiểm tra `minimumGeneration`/`minimumSourceVersion` ở read boundary. Không dùng generation được cache vô hạn trong mỗi JVM để tuyên bố “đã invalidate toàn cụm”.

## 16. Spring Cache: @CacheEvict key chính xác và allEntries

Một phương thức có thể xóa một key theo logic Spring Cache:

```java
@Service
public class CatalogCacheInvalidator {
    private final CacheManager cacheManager;

    public CatalogCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    public void invalidateDetail(String tenantId, long productId) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache != null) {
            cache.evict(tenantId + ":" + productId);
        }
    }
}
```

Nếu cache key thật còn locale/currency/schema, method trên **chưa đủ**: phải enumerate các biến thể hợp lệ hoặc chọn generation/reverse index. Tên cache `productDetails` **không** có nghĩa nó chỉ giữ một key cho mỗi product.

Annotation:

```java
@CacheEvict(
    cacheNames = "productDetails",
    key = "#tenantId + ':' + #productId",
    beforeInvocation = false
)
public void evictOne(String tenantId, long productId) {
    // Spring cache advice chạy theo proxy/operation contract.
}
```

`beforeInvocation=false` có nghĩa eviction chạy sau lời gọi method thành công theo semantics của cache interceptor, **không tự bảo đảm sau database COMMIT**. Đặc biệt nếu method nằm trong `@Transactional`, cần kiểm thử advice ordering/transaction-aware cache và trường hợp rollback.

So sánh:

```java
@CacheEvict(cacheNames = "productDetails", allEntries = true)
public void clearNamedCache() {}
```

`allEntries=true` thường xóa **toàn bộ nội dung cache có tên đó** theo CacheManager implementation, không phải “chỉ các sản phẩm vừa thay đổi”. Với RedisCacheManager, clear có thể dùng key prefix scanning/deletion theo RedisCacheWriter/configuration và version; một số cấu hình dùng chiến lược `KEYS` có rủi ro trên keyspace lớn, còn `SCAN` hỗ trợ/tương thích provider khác nhau. **Đừng giả annotation an toàn về phạm vi hoặc tải; kiểm tra implementation và lệnh Redis thật trên môi trường test.**

### Spring proxy và nhiều tầng cache

- `this.evictOne(...)` self-invocation trong Spring AOP proxy mode thông thường có thể bypass annotation.
- Một cache manager có thể là Redis-only hoặc Caffeine-only; `@CacheEvict` trên Redis manager **không tự evict** Caffeine managers ở các JVM khác.
- Nếu có composite/multi-level cache wrapper, phải hiểu chính xác mỗi `evict` được fan-out như thế nào.
- Cache namespace dùng chung giữa services có thể bị xóa rộng hơn team nghĩ nếu key prefix bị tắt hoặc trùng.
- Không đặt thao tác xóa cả named cache trong endpoint public; giới hạn quyền operator và scope.

## 17. Invalidation phải gắn với giao dịch nguồn

Với cache-aside update, một luồng tối thiểu:

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Source DB
    participant O as Outbox
    participant E as Event consumer
    participant R as Redis
    participant L as Caffeine L1
    W->>DB: BEGIN; update product v118
    W->>O: Insert ProductChanged(v118) cùng transaction
    DB-->>W: COMMIT
    O-->>E: Deliver event at least once
    E->>R: Invalidate/generation/version guard
    E->>L: Fan-out local invalidations
```

- **Trước commit:** nếu xóa cache sớm, reader có thể miss, load dữ liệu chưa cập nhật hoặc từ replica cũ rồi cache nó.
- **Sau commit:** invalidation có thể thất bại dù DB đã commit. Bắt buộc có retry/repair/outbox nếu yêu cầu giữ bền ý định thay đổi.
- `@TransactionalEventListener(phase=AFTER_COMMIT)` phù hợp một số luồng trong process, nhưng crash giữa DB commit và listener có thể mất event; outbox bền hơn cho yêu cầu reliability.
- Event có thể lặp hoặc đảo thứ tự; consumer cần idempotency/version monotonic guard.
- Outbox **không** tạo atomic transaction DB–Redis–Caffeine–CDN; vẫn có khoảng propagation lag.
- Khi cần revoke tức thì, đừng chờ batch SCAN kéo dài mới quyết định user có quyền hay không.

### Nhóm khóa phụ thuộc query

Một thay đổi Catalog có thể phát event chứa `tenantId, productId, sourceVersion, categoryId, affectedFields`. Invalidation policy dùng metadata này để tính **nhóm có giới hạn**, không bắt mọi consumer xóa toàn named cache vì thiếu context.

## 18. Stale refill: xóa rồi nhưng value cũ quay lại

```mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as Source
    participant W as Writer
    participant R as Redis
    A->>R: GET product42 -> MISS
    A->>DB: SELECT product42
    DB-->>A: v117
    Note over A: Pause/slow response
    W->>DB: COMMIT v118
    W->>R: DEL product42
    A->>R: SET product42 v117
    Note over R: Old value reappears
```

**DEL không chống được PUT muộn.** Với nhóm keys có invariant freshness quan trọng, xem xét:
- Source-issued monotonically increasing `sourceVersion`.
- Version floor/tombstone hoặc generation tại cache sink.
- Atomic compare-and-put tại Redis trên key/slot phù hợp, không tin một cặp GET–SET rời nhau.
- Invalidation event mang version nguồn, không tự tăng counter theo thứ tự nhận.
- Caffeine L1 cũng cần invalidate/version check theo từng JVM.
- Redis failover có thể làm marker/entry lùi theo replication; reconcile hoặc fail closed nếu contract cần guarantee mạnh.

Không biến Redis distributed lock thành lời hứa correctness: lock có TTL/lease, worker bị pause có thể tiếp tục ghi sau khi lock hết hạn. Lock có thể giảm stampede, nhưng version guard ở nơi nhận ghi mới ngăn stale refill.

## 19. Redis Cluster: prefix không tạo một scan toàn cụm

Redis Cluster phân phối keys trên các hash slots và các primary nodes. Cần lưu ý:

- `SCAN` đi tới **node cụ thể** thường chỉ quét keyspace của node đó.
- Một cluster-aware client/proxy có thể trừu tượng hóa một số traversal, nhưng không giả `SCAN 0` trên seed node sẽ bao phủ mọi shards.
- `UNLINK k1 k2 ...` đa key trong Cluster có thể gặp `CROSSSLOT` nếu keys thuộc nhiều slots và driver không split commands; cần partition theo slot/node hoặc dùng single-key commands có rate limit.
- Hash tags `{...}` điều khiển slot grouping của keys trong Redis Cluster; có ích cho một atomic script cùng slot, nhưng ép mọi keys của một tenant vào một slot có thể tạo hot shard.
- Khi reshard/failover diễn ra trong lúc scan, tập keys có thể thay đổi; cần reconciliation/verification, không tuyên bố atomic.
- ACL/namespace của operator phải phù hợp nodes và provider. Không dùng admin identity chỉ để scan nhanh hơn.

### Ví dụ hash-tag có giới hạn

```text
prod:catalog:{t9:product:42}:detail:vi
prod:catalog:{t9:product:42}:detail:en
prod:catalog:{t9:product:42}:version-floor
```

Những keys này có thể cùng hash slot, thuận tiện cho một số thao tác nguyên tử theo product 42 nếu không quá nóng. Nhưng reverse index cho hàng triệu products hoặc một generation key toàn tenant có thể cần topology khác; không chọn hash tag chỉ vì muốn tiện quét. Nhớ rằng **pattern string không phải partition key guarantee**, hash slot được tính theo quy tắc Redis Cluster.

## 20. L1 Caffeine và L2 Redis phải có runbook riêng

Một ứng dụng gồm 12 Spring instances:

```text
App A: Caffeine L1 v117
App B: Caffeine L1 v117
App C: Caffeine L1 v118
      |  |  |
      v  v  v
    Redis L2 v118
       |
    Database v118
```

Nếu operator `UNLINK` key trên Redis, A/B vẫn có thể trả v117 nếu valid theo TTL/requiredVersion policy. Một thao tác xóa Redis L2 không tự phát thông báo Caffeine L1:

- Dùng event/broadcast invalidation có version rõ; Pub/Sub có thể mất message nếu subscriber offline.
- Dùng outbox/stream bền hơn khi cần replay, và reconciliation khi instance reconnect.
- Thiết kế L1 TTL ngắn hơn contract hoặc kiểm tra version floor khi request đòi độ mới.
- Có metric `l1_l2_version_gap` và `invalidation_lag`.
- Trong trường hợp nghiêm trọng, route request nhạy cảm **bypass cache**/về authority thay vì xóa rộng mọi L1 và hy vọng đồng bộ.

**Điều kiện vận hành:** Nếu runbook gọi “cache purge thành công”, phải nói rõ **tier nào đã purge** và nguồn nào xác minh rằng những tiers khác không còn phục vụ dữ liệu quá hạn.


## 21. Dự tính cold-cache surge trước khi xóa nhóm lớn

Một cache có **20.000 reads/giây**, valid hit rate **95%** trước khi xóa:

\[
R_{\mathrm{origin,before}}
=20{,}000(1-0.95)=1{,}000\ \mathrm{reads/s}.
\]

Nếu xóa toàn bộ keys mà các yêu cầu đều miss đến nguồn trong một khoảng ngắn, số nỗ lực đọc nguồn **có thể lên tới 20.000 reads/s** (chưa kể retries, refresh và multi-query reads), gấp **20 lần** mức 1.000 trước đó.

Nếu chỉ vô hiệu hóa nhóm chiếm **3% traffic** và các nhóm khác vẫn có hit rate cũ, mô hình đơn giản cho biết số reads thêm tối đa ban đầu khoảng:

\[
R_{\mathrm{extra}}
=20{,}000 \times 0.03 \times 0.95
=570\ \mathrm{reads/s}.
\]

Tổng origin attempts ban đầu khoảng **1.570/s** thay vì 20.000/s, với điều kiện nhóm khác giữ hit rate 95%, mỗi request chỉ có một source read, không xét refresh/retry và không có hiệu ứng lan sang query dependencies.

| Chỉ số | Trước xóa | Xóa 3% hot traffic (ước lượng) | Xóa 100% |
| --- | ---: | ---: | ---: |
| API read QPS | 20.000 | 20.000 | 20.000 |
| Cache hit hiệu dụng | 95% | khoảng 92,15% | gần 0% lúc cold |
| Source read attempts/s | 1.000 | khoảng 1.570 | tới 20.000 |
| So với trước | 1x | 1,57x | 20x |

### Cache warm-up không mặc nhiên xảy ra tức thời

Không phải mọi key vừa bị xóa đều có người đọc ngay, nên thực tế phụ thuộc hot-key distribution và thời gian refill. Với load coalescing, nhiều misses có thể gộp thành ít origin queries hơn; với retries, số origin attempts có thể còn cao hơn dự kiến. Vì vậy khi sizing, đo:
- `cache_valid_hit_rate` theo namespace, tier và time window.
- `misses_per_second`, `origin_load_started` và `origin_load_coalesced`.
- DB/owner QPS, p95/p99, CPU/IO, connection pool wait.
- Size distribution và Redis used_memory/eviction sau refill.

Không suy “xóa 3% số **keys**” nghĩa “xóa 3% số **requests**”. Một hot key có thể nhận phần lớn traffic. Ngân sách phải dựa trên **traffic-weighted impact**, không chỉ count keys.

## 22. Giảm stampede và giới hạn tải nguồn trong lúc purge

Một kế hoạch xóa theo nhóm an toàn có thể phối hợp:

1. **Rolling invalidation:** xóa từng nhóm nhỏ theo rate/tenant/partition đã duyệt, không xóa mọi hot key cùng lúc.
2. **Per-key single-flight:** một cache miss nóng chỉ có một loader hoạt động trong phạm vi kiểm soát; với 12 JVM vẫn cần bảo vệ nguồn tập trung.
3. **Bulkhead/concurrency cap:** giới hạn số kết nối/truy vấn đến authoritative source.
4. **Timeout + bounded retries:** không cho failure storm làm bộ đếm origin calls tăng không giới hạn.
5. **Jitter cho refresh/expiry:** giảm cùng lúc hết hạn của nhiều key.
6. **Rate-limited prewarming:** chỉ prewarm keys thực sự hot, tránh full-keyspace prewarm.
7. **Cache admission/capacity:** tránh nạp các query keys one-hit-wonder rồi đẩy hot keys ra.
8. **Circuit breaker/backpressure:** khi nguồn vượt giới hạn, dừng purge hoặc giảm tốc; endpoint có thể fail/defer nếu không có stale hợp lệ.

### Prewarm đúng thứ tự

```text
Before purge:
    Top 100 hot product detail keys identified.
    Source capacity = 2.000 reads/s, user traffic = 1.200 reads/s.
    Safe reserve for prewarm ≈ 200 reads/s after headroom.

Plan:
    Invalidate group A, prewarm top hot keys of A at ≤200/s.
    Verify source error/p99; if stable, proceed group B.
    Stop if owner p99 or DB CPU exceeds predefined threshold.
```

Đây là ví dụ capacity planning, không phải một rate mặc định. Đừng prewarm các khóa **đã bị revoke** hoặc không còn dữ liệu hợp lệ; mỗi prewarm phải hỏi source đúng scope, kiểm tra version và tôn trọng TTL.

### Khi nguồn thật không khả dụng

Nếu xóa một tập cache đang đóng vai trò **stale fallback hợp lệ** trong outage, ta có thể làm mất khả năng phục vụ degraded của cả API. Trong sự cố nguồn, đừng purge theo phản xạ; đánh giá:
- Có tín hiệu nguồn phủ định/revoke bắt buộc phải loại entry ngay không?
- Những entry nào vẫn **được phép stale trong hard deadline**?
- Có source readiness để refill không?
- Với dữ liệu quan trọng, fail closed có phải là lựa chọn đúng hơn giữ stale?

Vận hành cache không được đánh đổi correctness lấy availability; nhưng cũng không nên xóa các bản sao còn hợp lệ chỉ để “làm sạch” khi nguồn đang down.

## 23. Tài khoản, xác thực và phạm vi quyền xóa

Trên Redis, quyền chỉ đọc khác quyền xóa. Một service dùng `GET` không tự cần `DEL`/`UNLINK`, càng không cần `FLUSHDB`, `FLUSHALL` hoặc `+@all`.

| Identity | Mục đích | Quyền tối thiểu gợi ý |
| --- | --- | --- |
| Catalog reader | Đọc product/detail | GET/MGET trên namespace Catalog |
| Catalog loader | Fill cache khi miss | Read/write/TTL trong prefix được giao |
| Catalog invalidator | Xóa keys do Catalog sở hữu | DEL/UNLINK và metadata liên quan theo scope |
| Cache maintenance job | Thao tác batch đã phê duyệt | Read scan + bounded unlink trên namespace |
| Redis administrator | Bảo trì cấu hình/server | Quyền admin riêng, audit/chế độ kiểm soát |

**Redis ACL key patterns** có thể giới hạn namespace, nhưng không tự hiểu “tenant t9 được người vận hành này phê duyệt”. App tool phải validate tenant/owner/approval trước khi dùng Redis identity. Nếu một account có quyền ghi toàn Catalog, phải tách operation plan, approval, audit và network policy.

### Kiểm soát nguồn yêu cầu thao tác

- Xác thực operator/workload bằng kênh an toàn; không dùng HTTP endpoint public cho purge.
- AuthZ theo tenant, namespace và operation type, có audit trail.
- Ưu tiên explicit allowlist thay vì cho người gọi nhập raw glob.
- Không log Redis password, token, private keys hoặc toàn bộ key chứa PII.
- TLS với xác minh server certificate/hostname cho Redis production.
- Có thể áp two-person review cho thao tác dự kiến xóa hàng trăm nghìn hot keys.
- Mỗi operation phải có idempotency/audit ID và kill switch.
- Thử hành vi denied ACL và wrong-prefix trong test environment.

Không “khắc phục NOPERM” bằng shared admin password trong script purge. Sửa quyền theo ownership và lệnh thật sự cần.

## 24. Runbook trước khi thực thi: preflight bắt buộc

Một operator không nên bắt đầu bằng `SCAN` hoặc `UNLINK`. Checklist preflight:

| Bước | Thao tác | Bằng chứng cần có |
| --- | --- | --- |
| 1 | Xác minh environment, cluster, endpoint và certificate | Target đúng prod/staging |
| 2 | Xác nhận data owner và reason | Commit/event/ticket có thể truy vết |
| 3 | Phê duyệt tenant, namespace, key version, prefix | Phạm vi chính xác, không chứa wildcard nhập tay |
| 4 | Xác định tier và loại keys | Caffeine/Redis/CDN, không nhầm ownership |
| 5 | Kiểm tra dependency mapping | Detail/list/search/derived views |
| 6 | Chọn exact keys/index/generation/scan | Lý do không chọn phương án ít rủi ro hơn |
| 7 | Dry-run với maxCandidates/bytes/time | Ước tính có hạn và giới hạn độ tin cậy |
| 8 | Đo baseline tải nguồn/Redis | DB p99, QPS, CPU, pool waits, memory |
| 9 | Định nghĩa stop conditions | Ngưỡng error/latency/memory/source QPS |
| 10 | Xác định cách xác minh và recovery | Owner, read-only evidence, rate-limited repair |

### Dry-run không phải lời hứa “chính xác toàn bộ keys”

Vì SCAN không chụp snapshot và tập keys có thể thay đổi, dry-run chỉ là **ước tính tại thời điểm quan sát**. Report:

```text
Operation ID: purge-prod-catalog-t9-product42-001
Namespace: prod:catalog:v3:tenant:t9:product:42:
Dry run: true
Scanned keys observed: 5 (duplicates possible)
Estimated bytes: 20 KiB (sampled)
Expected incremental origin QPS: +60
Unknown: concurrent new keys, other tiers, dependent query caches
Approved max candidates: 100
Approved max wall time: 30s
Decision: eligible for staged operation
```

Nếu phạm vi không thể dự tính vì key cardinality cao/SCANNING tốn tải, hãy dùng **generation cutover có protocol** hoặc một phương án an toàn hơn, không xóa mù.

## 25. Runbook khi thực thi: throttle, quan sát, dừng có kiểm soát

```mermaid
flowchart TD
    A[Approved purge plan] --> B[Canary / small first batch]
    B --> C{Guardrails healthy?}
    C -->|No| X[Pause / stop / incident review]
    C -->|Yes| D[Delete scoped next batch]
    D --> E[Collect metrics + audit]
    E --> F{More scope?}
    F -->|Yes| C
    F -->|No| G[Verify domain and tier state]
    G --> H[Close with partial/full report]
```

Quy trình vận hành gợi ý:

1. Mở audit record, ghi người/chương trình được quyền và plan version.
2. Chạy canary nhỏ: ví dụ xóa 5 keys trong nhóm đã phê duyệt; không dùng test key cùng tên production thật để thử.
3. Kiểm tra source valid responses, Redis latency, p99 API, error rate, pool utilization.
4. Mỗi batch lấy thêm token ngân sách trước khi SCAN/UNLINK, giới hạn in-flight/pipeline size.
5. Nếu lệnh timeout sau khi gửi, **không giả chắc chắn chưa xóa**; ghi unknown outcome và kiểm lại key hoặc retry idempotent.
6. Nếu Redis đang failover/reshard, pause theo runbook; không giả cursor vẫn có cùng semantics.
7. Sau mỗi batch kiểm tra cold-cache QPS, memory eviction và heap pressure.
8. Khi stop condition bị chạm, ngừng **batch kế tiếp**, không reset toàn bộ progress hay phát đợt xóa lớn hơn.
9. Bản tóm tắt cuối ghi attempted/candidate/matched/removed/skipped/errors, tier, remaining risks và recovery owner.

### Dừng không đồng nghĩa undo

`UNLINK` không có nút rollback tức thời. Muốn phục hồi, hệ thống phải **nạp lại từ nguồn chuẩn** theo version/business policy, có rate limit. Không cố khôi phục bytes cache cũ thiếu kiểm chứng vì chúng có thể không còn hợp lệ sau commit.

Nếu generation đã bump, “rollback generation” về g17 thường **không an toàn**: g17 có thể chứa value lỗi thời, đã bị revoke hoặc bị loader cũ ghi. Recovery ưu tiên chuyển sang **generation mới** hoặc nguồn authoritative theo plan được owner phê duyệt.

## 26. Xác minh sau xóa: “không thấy key” chưa đủ

Một key Redis biến mất là bằng chứng **tại một thời điểm trên một node/tầng**, không chứng minh toàn bộ hệ thống đã đúng.

Kiểm tra theo ba lớp:

**Lớp 1 — thao tác vật lý**

- `UNLINK/DEL` trả result; test GET/PTTL của một tập keys đã xóa.
- Với Cluster, xác minh trên các primary nodes liên quan; không chỉ seed node.
- Với scan, ghi rõ round hoàn tất/truncated và có concurrent writers không.
- Nếu memory chưa giảm sau UNLINK, cân nhắc async reclaim/allocator behavior thay vì xóa thêm.
- Kiểm tra ACL/scope để chắc không có key ngoài phạm vi bị xóa.

**Lớp 2 — đường đọc thực**

- Request thử nghiệm qua Spring service và Caffeine L1 ở nhiều instances.
- Kiểm tra result có `sourceVersion`/business freshness đáp ứng yêu cầu.
- Nếu có CDN/browser, kiểm tra HTTP Cache-Control, purge/revalidation tương ứng.
- Đo source QPS, errors và p99 trong thời gian refill.
- Với key nóng, xác minh không có stale refill sau commit.

**Lớp 3 — nghiệp vụ**

- Product đã unpublish không còn được hiển thị trên endpoint có hợp đồng revoke ngay.
- Đơn hàng/giá/quota phải được source owner xác nhận, không dùng cached hint.
- Không có tenant data leak.
- Event backlog và reconciliation lag dần về bình thường.
- So sánh cache/source theo sampling **có giới hạn ngân sách**, tránh làm DB quá tải trong lúc xác minh.

### Khi nào coi thao tác hoàn thành?

Báo trạng thái phân biệt:

```text
COMPLETED_PHYSICAL_SCOPE
    Scan đầy đủ theo phạm vi đã định; các lệnh xóa đã ACK.

PARTIAL_EXECUTION
    Một phần keys đã xóa, còn phần chưa chạy/không xác định.

LOGICALLY_INVALIDATED
    Readers đã chuyển generation/version theo contract.

VERIFIED_READ_BEHAVIOR
    Các đường đọc được thử đã đáp ứng freshness/version/scope.

NOT_GUARANTEED
    Caffeine L1 offline, client browser cache,
    concurrent writers, cluster scan không toàn bộ...
```

Một báo cáo kỹ thuật nên nêu **bằng chứng và giới hạn** thay vì chỉ ghi “cache cleared 100%”.

## 27. Metric và alert cần theo dõi trước, trong và sau purge

| Metric/trace field | Câu hỏi |
| --- | --- |
| `cache_purge_operations_total{status}` | Có bao nhiêu job started/completed/partial/failed? |
| `cache_purge_candidate_keys_total` | Bao nhiêu keys được SCAN trả? |
| `cache_purge_removed_keys_total` | Bao nhiêu keys được Redis xác nhận xóa? |
| `cache_purge_rejected_scope_total` | Tool từ chối bao nhiêu yêu cầu sai namespace? |
| `cache_purge_scan_duration_seconds` | Scan có kéo dài bất thường? |
| `cache_purge_batch_duration_seconds` | Batch deletion có chậm? |
| `cache_purge_limited_total{reason}` | Throttle bởi QPS/CPU/error budget nào? |
| `cache_purge_paused_total` | Có phải dừng vì guardrails? |
| `redis_used_memory_bytes` | RAM có thay đổi; eviction có tăng? |
| `redis_command_latency_p99` | Redis có bị tăng tail latency? |
| `redis_lazyfree_pending_objects` | UNLINK đang còn nhiều object chờ reclaim? |
| `cache_valid_hit_ratio` | Hit hợp lệ theo namespace/tier có giảm? |
| `cache_origin_loads_total` | Bao nhiêu load nguồn sau purge? |
| `cache_origin_load_coalesced_total` | Single-flight có giảm stampede? |
| `source_read_qps` / `db_cpu` | Tải nguồn có vượt budget? |
| `source_connection_wait_p99` | DB pool đang bị nghẽn? |
| `api_response_latency_p99` / `5xx_rate` | Người dùng có bị ảnh hưởng? |
| `cache_stale_refill_rejected_total` | Có loader cũ bị version gate chặn? |
| `cache_invalidation_lag_seconds` | Sau commit bao lâu các tiers biết version? |
| `cache_l1_l2_version_gap` | Caffeine còn khác Redis không? |
| `outbox_oldest_pending_age_seconds` | Event backlog có tăng? |

Tên là **gợi ý thiết kế**, không phải metric nào cũng có sẵn trong Redis/Caffeine/Micrometer. Với Redis và Caffeine, cần phân biệt **physical hit** với **valid hit** theo TTL, version và quyền nghiệp vụ.

### Không dùng một tỷ lệ hit tổng để giấu ảnh hưởng theo nhóm

Toàn hệ có thể vẫn hit 97% nhưng một namespace Catalog mới purge đang có miss 90% và DB p99 3 giây. Phải drill-down theo namespace, environment, tier, endpoint class và resource-group class (không để cardinality nổ vì raw key).

Metric labels không được chứa secrets, email, raw tenant/user IDs nếu không được phép hoặc mỗi key/operation ID thành label riêng. Chi tiết điều tra lưu vào audit/log có quyền truy cập, retention và redaction phù hợp.


## 28. Test pyramid: đơn vị, tích hợp, tải và tình huống sự cố

Một chiến lược kiểm thử xóa theo nhóm nên kiểm tra **đúng scope** trước khi kiểm tra tốc độ.

| Mức kiểm thử | Mục tiêu | Cách làm |
| --- | --- | --- |
| Unit key policy | Prefix exact, tenant/schema, delimiter | Fixture nhiều namespaces rất giống nhau |
| Unit plan validator | Allowlist, max keys, approval, environment | Fake plan, từ chối wildcard/phạm vi rộng |
| Unit scan cursor | Empty batches, duplicates, cursor continuation | Fake SCAN trả danh sách theo vòng |
| Unit version guard | Loader v117 put sau writer v118 | Điều khiển thứ tự event |
| Spring component | `@CacheEvict` và CacheManager thực | AOP proxy, nhiều cache names/key variants |
| Redis integration | `SCAN`/`UNLINK` và TTL semantics | Redis test riêng, keys thuộc nhiều prefixes |
| Redis Cluster integration | Routing, hash slot, node-by-node scan | Cluster test có nhiều primary nodes |
| DB/outbox integration | Invalidation chỉ sau COMMIT | Rollback/commit/crash recovery |
| Multi-JVM test | L1 invalidation, offline instance | Hai Spring instances/Caffeine caches |
| Load/chaos | Cache purge dưới traffic nóng | QPS cap, DB p99, failover, queue backpressure |

### Test 1 — Không xóa nhầm tenant có prefix gần giống

```text
Initial:
  prod:catalog:v3:tenant:t9:product:42:locale:vi
  prod:catalog:v3:tenant:t9:product:420:locale:vi
  prod:catalog:v3:tenant:t90:product:42:locale:vi
  prod:catalog:v3:tenant:t9:list:category:desk:page:1
  prod:pricing:v2:tenant:t9:quote:q1

Approved prefix:
  prod:catalog:v3:tenant:t9:product:42:

After scoped purge:
  product:42:locale:vi => absent
  product:420:*       => unchanged
  tenant:t90:*        => unchanged
  tenant:t9:list:*    => unchanged
  pricing:*           => unchanged
```

Đây là test bắt buộc với bất kỳ dynamic prefix builder nào. Không chỉ assert “đã xóa ít nhất một key”; cần khẳng định **tất cả keys ngoài phạm vi còn nguyên**.

### Test 2 — SCAN trả lặp hoặc batch rỗng

Fake SCAN:

```text
cursor=0  => next=12, keys=[A, B, B]
cursor=12 => next=25, keys=[]
cursor=25 => next=0,  keys=[C]
```

Kỳ vọng:
- Không dừng khi batch rỗng mà cursor chưa về `0`.
- Xóa A/B/C đúng scope; xử lý B lặp idempotent.
- `candidateKeysObserved` có thể khác `distinctKeysRemoved`.
- Nếu hết maxCandidates trước khi cursor về 0, báo `PARTIAL_EXECUTION`.
- Cơ chế đo không bị chia cho zero khi không match key nào.

### Test 3 — Rollback nguồn không được phát invalidation sai

```text
BEGIN UPDATE product v118
  write pending...
ROLLBACK

Expected:
  Source vẫn v117.
  Không có outbox event đã commit cho v118.
  Redis/Caffeine không bị purge chỉ vì transaction đã bắt đầu.
```

Dùng test transaction thật hoặc fake transaction boundary có thể điều khiển. Nếu application cố invalidation trước commit, test phải phát hiện cold miss có thể nạp v117 rồi gây sai khi commit sau đó.

### Test 4 — Xóa xong nhưng reader put muộn

```text
Reader A GET miss → source load v117.
Pause reader A trước SET.
Writer COMMIT v118 + invalidate/bump floor.
Resume reader A → try SET v117.
Expected: version sink reject v117.
```

Dùng `CountDownLatch`/manual executor thay vì `Thread.sleep` để kiểm soát thứ tự. Với Redis, cần test atomic guard trên sink phù hợp khi Cluster/hash slots và failover có thể xảy ra. Một unit test local map **không chứng minh** toàn cụm an toàn.

## 29. Ma trận tình huống lỗi khi xóa theo nhóm

| Tình huống | Lỗi dễ mắc | Hành vi PASS |
| --- | --- | --- |
| Raw prefix nhập `prod:*` | Xóa quá rộng | Reject trước khi scan |
| Wrong tenant `t90` | Pattern match nhầm t9/t90 | Không xóa key tenant ngoài scope |
| Redis ACL chỉ cho GET | Tool cố UNLINK bằng reader | `NOPERM` được ghi, không nâng admin |
| Scan trả key lặp | Đếm số delete sai | Idempotent, report attempts vs removed |
| Scan batch rỗng, cursor chưa 0 | Dừng sớm | Tiếp tục scan |
| Scan gặp key mới | Tuyên bố “100% sạch” | Báo giới hạn concurrent mutation |
| SCAN maxCandidates bị chạm | Tự tăng quota vô hạn | Dừng và trả partial status |
| UNLINK timeout mất ACK | Retry coi như chưa xóa | Recheck/retry idempotent, ghi unknown |
| Redis Cluster 3 masters | Chỉ scan một node | Node-aware traversal, partial report |
| Multi-key UNLINK CROSSSLOT | Batch lẫn slots | Split by slot/node hoặc single-key |
| Redis failover lúc purge | Mất cursor/state | Stop/reconcile theo runbook |
| Redis UNLINK large collection | Mong RAM giảm ngay | Quan sát lazyfree pending và memory |
| Caffeine L1 không nhận invalidation | Redis key đã xóa nhưng GET trả cũ | L1 fan-out/reconcile/version guard |
| CDN còn response | Chỉ xóa Redis | HTTP caching xử lý riêng theo contract |
| Source rollback | Xóa cache trước commit | No invalidation vì không có committed event |
| Outbox event lặp | Xóa nhiều lần, duplicate reload | Handler idempotent với sourceVersion |
| Loader v117 put sau v118 | Stale refill | CAS/generation reject |
| SCAN 1M keys giữa peak | Redis/source p99 tăng | Stop condition, giảm batch/đổi chiến lược |
| Cache purged khi source outage | Mất stale fallback | Chỉ xóa khi có policy/bằng chứng, fail/defer |
| Key chứa PII | Logs ghi raw key trong runbook | Redaction và audit access |
| Prefix group quá lớn | Cold-cache surge | Plan quota, staged rollout/prewarm |
| Reverse index thiếu member | Một số projection còn stale | Reconciliation và generation/TTL fallback |
| Generation bị rollback sau Redis failover | Active g17 trở lại | Marker tin cậy, reconciliation/fail closed |
| Plan dùng lại sau deploy key v4 | Xóa nhầm hoặc bỏ sót | Plan expires, owner/schema revalidation |
| Batch executor dừng nửa chừng | Báo COMPLETED | Report partial + resume/recovery |

Không phải mọi tình huống trên có thể kiểm thử ở unit level. Với Redis Cluster failover, multi-service outbox và CDN, cần integration/chaos test trên môi trường cô lập có đúng topology, quy tắc quyền và data classification.

## 30. Bài tập thực hành: xóa một nhóm Catalog, không làm lạnh toàn hệ

Một nền tảng thương mại gồm:

- **12 Spring instances**, mỗi JVM có Caffeine L1.
- Redis L2 dùng chung cho **Catalog**, **Pricing**, **Order Projection** và một số operation metadata.
- PostgreSQL Catalog source, Pricing source và Inventory source có quyền sở hữu riêng.
- Một CDN cache public product pages.
- Read traffic = **20.000 requests/s**, valid cache hit toàn đường đọc = **95%**.
- Source Catalog chỉ có headroom **800 reads/s** để xử lý phần tải tăng thêm; sau đó p99 vượt SLO.
- Product 42 của tenant `t9` thay title; event `ProductChanged(version=118)` đã ghi outbox cùng transaction.
- Group `product:42` chiếm 3% traffic; chi tiết có 5 locale variants.
- 3.000 list/search keys có thể phụ thuộc product 42; một số dùng reverse index chưa được bảo đảm atomic.
- Một operator đề xuất `FLUSHALL` hoặc `@CacheEvict(allEntries=true)` vì “nhanh”.
- Một loader v117 đã đọc database từ trước commit nhưng chưa ghi Redis.
- Redis Cluster có **3 primary shards**, và một JVM đang offline không nhận Pub/Sub.
- Nguồn tạm tăng latency khi một đợt sale diễn ra.

**Yêu cầu:**

1. Giải thích vì sao `FLUSHALL` là phương án sai khi cluster chứa Pricing/Order/operation metadata.
2. Nêu tên **ba loại keys** có thể bị ảnh hưởng: detail, list/search dependencies, các tầng HTTP nếu dùng.
3. Thiết kế cache key prefix có tenant/schema/delimiter để product 42 không match product 420.
4. Với 5 locale keys đã biết, chọn exact-key UNLINK hay SCAN? Vì sao?
5. Với 3.000 query keys chưa biết đầy đủ, so sánh reverse index, SCAN có quota và generation bump.
6. Vì sao reverse index thiếu member có thể để sót stale projection?
7. Tính origin reads/s trước purge theo valid hit 95%.
8. Tính origin attempts/s cực đại trong mô hình cold-cache toàn bộ; so với baseline.
9. Với nhóm 3% traffic, ước lượng incremental origin QPS ban đầu nếu các groups khác không đổi.
10. Kiểm tra con số vừa tính có nằm trong headroom 800 reads/s không; cần điều kiện nào để kết luận thực tế?
11. Thiết kế preflight/dry-run report gồm operationId, owner, prefix, maxCandidates, maxDuration, expected origin impact và stop conditions.
12. Nếu dùng SCAN, giải thích vì sao COUNT 200 không đảm bảo một batch có đúng 200 keys.
13. Một SCAN trên primary shard thứ nhất đã kết thúc. Điều đó chứng minh gì, chưa chứng minh gì?
14. Với UNLINK batch nhiều keys, giải thích CROSSSLOT và phương án split.
15. Khi source commit v118 nhưng loader v117 put muộn, đề xuất version floor/generation/CAS và test cụ thể.
16. Khi Redis key đã mất nhưng Caffeine L1 trên JVM offline còn v117, đường GET có thể sai như thế nào?
17. Nếu operation bị dừng sau 40% keys, trạng thái phải báo gì và có thể “rollback” trực tiếp không?
18. Nếu nguồn outage và cache đang phục vụ public stale hợp lệ, tại sao không purge hàng loạt ngay?
19. Nếu product bị unpublish với yêu cầu revoke ngay, điều kiện nào phải được enforce tại authoritative owner hoặc read boundary?
20. Thiết kế metrics trước/sau purge: hit ratio theo namespace, origin QPS, source p99, Redis latency, lazyfree pending, invalidation lag và stale refill rejects.
21. Phân loại thứ nào cần unit/component/integration/chaos test.
22. Lập runbook canary 5 keys → staged batches → verification → partial/complete report.

### Gợi ý lời giải định lượng

\[
R_{\mathrm{before}}=20{,}000(1-0.95)
=1{,}000\ \mathrm{reads/s}.
\]

Trong mô hình tất cả requests tạm miss:

\[
R_{\mathrm{full\ cold}}\approx20{,}000\ \mathrm{reads/s},
\]

tức 20 lần baseline, **trước khi tính retry hay nhiều SQL cho một request**.

Với nhóm 3% traffic (giả định hit rate của nhóm là 95%):

\[
R_{\mathrm{incremental}}
=20{,}000 \times0.03\times0.95
=570\ \mathrm{reads/s}.
\]

Con số 570/s **nhỏ hơn** headroom 800/s ở mô hình đơn giản, nhưng **không phải chứng nhận an toàn**: nhóm query dependencies có thể ảnh hưởng traffic lớn hơn; misses có thể bị refresh đồng thời; prewarm và các JVM/caching tiers có thể tạo tải dư; nếu một miss gọi nhiều SQL, thực tế vượt headroom. Cần canary, source concurrency cap, timeout và stop conditions.

**Gợi ý correctness:** exact-key eviction cho 5 detail variants; xử lý list/search dependencies bằng mapping có proof hoặc generation phù hợp; event after commit/outbox; per-key version guard; fan-out/reconciliation Caffeine; không xóa Pricing/Order/operation metadata không liên quan.

## 31. Checklist trước khi chạy thao tác xóa cache production

- [ ] Có business reason, source owner và change/incident ticket rõ ràng.
- [ ] Xác định đúng environment, Redis Cluster, node/proxy, namespace và schema.
- [ ] Không dùng `FLUSHALL`/`FLUSHDB` như thao tác xóa cache thông thường.
- [ ] Prefix/group được allowlist và có tenant scope đã xác thực; không cho raw wildcard từ caller.
- [ ] Đã kiểm tra key delimiter để không match nhầm product42/product420, t9/t90.
- [ ] Những keys biết chính xác được xóa chính xác trước khi cân nhắc scan.
- [ ] Đã xét list/search/query dependencies ngoài product-detail prefix.
- [ ] Đã chọn rõ exact keys, reverse index, generation hoặc SCAN với lý do.
- [ ] Nếu dùng reverse index, có reconciliation cho membership thiếu/stale.
- [ ] Nếu dùng generation, mọi readers biết mốc thế hệ đủ mới và old keys có TTL cleanup.
- [ ] Đã tính blast radius theo **traffic QPS/bytes**, không chỉ số keys.
- [ ] Có dry-run report, maxKeys, batch size, max duration, estimated source surge.
- [ ] Operator được authn/authz và quyền Redis ACL chỉ trong namespace được giao.
- [ ] Redis TLS/host verification và secrets policy đúng; không dùng shared admin credential.
- [ ] Không gọi `KEYS *` trên keyspace lớn; `SCAN` được hiểu là cursor không nhất quán.
- [ ] Batch rỗng nhưng cursor chưa 0 không làm job dừng sớm.
- [ ] Tính đến key trùng, concurrent writers, scan partial và keyspace changes.
- [ ] Redis Cluster node traversal/hash slots được triển khai và kiểm thử.
- [ ] UNLINK không bị hiểu nhầm là memory đã reclaimed ngay.
- [ ] Mỗi batch có QPS cap, concurrency cap, timeout và retry budget.
- [ ] Có canary, stop conditions và kill switch nếu source p99/5xx tăng.
- [ ] Đã cân nhắc khi xóa mất stale fallback trong source outage.
- [ ] Xóa Redis L2 không được coi là đã xóa Caffeine L1/CDN.
- [ ] Caffeine fan-out/reconnect/reconciliation có version guard/TTL.
- [ ] Invalidation phát sau commit hoặc qua outbox đáng tin khi cần.
- [ ] Có tombstone/sourceVersion/generation/CAS chống stale refill sau DEL.
- [ ] Redis failover/replica lag không được hạ minimumVersion đối với strict reads.
- [ ] Không dùng cached stock/price/role để chấp nhận command quan trọng.
- [ ] Job dừng nửa chừng được báo PARTIAL; có recovery/retry idempotent.
- [ ] Báo cáo cuối nêu tier/scope/removed/remaining/unknown và verification limits.
- [ ] Dashboards gồm valid hit, origin loads, QPS/p99, Redis memory, outbox/invalidation lag.
- [ ] Log/metrics không chứa token, raw PII hoặc mỗi key thành high-cardinality label.
- [ ] Test wrong prefix/tenant, SCAN duplicates, Cluster, permission denied, concurrency và recovery PASS.
- [ ] Có người chịu trách nhiệm theo dõi sau purge và phương án dừng/refill có kiểm soát.

## Kết luận

**Xóa theo nhóm khóa không chỉ là thay `FLUSHALL` bằng một câu `SCAN`; đó là thiết kế phạm vi, quyền sở hữu và an toàn vận hành ngay từ cache key.** Trong DATA_CACHING với Caffeine, Redis và Spring Cache, hãy ưu tiên xóa key chính xác hoặc nhóm dependency đã biết, dùng generation khi cutover logic một namespace lớn phù hợp, và chỉ dùng SCAN + UNLINK theo batch có quota/guardrail khi thật sự cần. Redis DEL không xóa Caffeine/CDN và không tự ngăn loader cũ ghi lại value; cần phối hợp after-commit events, outbox, sourceVersion/generation và reconciliation. Trước khi chạy production, phải có preflight, dry-run, kiểm tra blast radius theo traffic, canary, throttle và stop conditions; sau khi chạy, xác minh từng tầng cùng business freshness thay vì chỉ nhìn số key đã bị xóa. **Mục tiêu cuối cùng là vô hiệu hóa đúng dữ liệu cần thay đổi với chi phí nhỏ nhất mà không gây outage hoặc vi phạm tính đúng đắn.**



