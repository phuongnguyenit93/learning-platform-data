# Đối chiếu dữ liệu từ cache với nguồn mà không tăng tải quá mức

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nêu rõ **mục đích, phạm vi và giới hạn** của việc đối chiếu cache với nguồn có thẩm quyền (*cache-to-source reconciliation*).
- Phân biệt **kiểm tra trực tiếp trên đường giao dịch** với **đọc đối chiếu bất đồng bộ theo mẫu** và giải thích vì sao hai cách không thay thế nhau.
- Thiết kế kết quả so sánh theo **version, trạng thái tồn tại/xóa, phạm vi tenant, serializer/schema và hợp đồng độ mới** thay vì chỉ so `Objects.equals`.
- Chọn chiến lược sampling theo request/key/nhóm dữ liệu, giảm thiên lệch hot key, tính được ngân sách QPS, số truy vấn và chi phí kiểm tra.
- Tách bộ kiểm tra khỏi request path bằng timeout, bounded queue, bulkhead, token bucket, per-key cooldown và single-flight.
- Sử dụng Caffeine/Redis/Spring Data với đường đọc **bỏ qua cache đang được kiểm**, không vô tình tự so cache với chính nó.
- Đo tỷ lệ sai lệch trên **mẫu đủ điều kiện**, phân loại mismatch, lag hợp lệ, nguồn không khả dụng và trường hợp không thể kết luận.
- Kiểm thử race, replica lag, stale refill, negative cache, multi-tenant, cân bằng tải và outage bằng fixture có thứ tự sự kiện điều khiển được.

## 1. Vì sao cần đối chiếu dữ liệu cache với nguồn?

Trong module **DATA_CACHING**, cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán giúp giảm độ trễ và tải nguồn dữ liệu. Caffeine trong JVM và Redis dùng chung có thể phục vụ hàng chục nghìn lượt đọc mỗi giây, nhưng hệ thống vẫn có những cách trả **đúng key mà sai value**:

- Writer commit rồi event invalidation bị mất hoặc đến trễ.
- Một JVM Caffeine L1 còn value cũ dù Redis L2 đã bị DEL.
- Redis replica chưa nhận `SET`/tombstone trước failover.
- Loader bắt đầu trước commit nhưng put value cũ **sau** invalidation (*stale refill*).
- Cache key thiếu tenant, locale, currency hoặc permission scope.
- Serializer/map DTO bị thay đổi, dữ liệu load lại không tương đương.
- TTL vật lý bị gia hạn khi copy value từ Redis sang Caffeine.
- Negative cache báo NOT_FOUND dù record vừa được tạo.

Một dashboard `cache_hit_ratio=99%` **không phát hiện** những lỗi này: nó chỉ cho biết cache tìm được entry theo semantics tầng đo. Đối chiếu có kiểm soát tạo một **mẫu chứng cứ độc lập** về độ đúng/độ mới của những entry được phục vụ.

### Phân biệt câu hỏi

| Câu hỏi | Công cụ phù hợp |
| --- | --- |
| Cache có trả value không? | Hit/miss counters |
| Value có còn trong hard deadline không? | Predicate eligibility ở mỗi lookup |
| Cache có khớp nguồn ở một thời điểm so sánh được không? | Shadow read/đối chiếu version và projection |
| Bản cũ có còn hợp lệ theo chính sách không? | Bounded staleness, version floor, revoke policy |
| Một giao dịch có được phép commit không? | **Nguồn có thẩm quyền** với transaction/constraint/authorization |
| Toàn bộ cache đã hoàn toàn đồng bộ chưa? | Không chứng minh chỉ bằng sampling; cần protocol/guarantee riêng |

**Đối chiếu là phương tiện phát hiện và đo sai lệch, không phải giấy phép dùng dữ liệu sai trên đường quyết định nghiệp vụ.**

## 2. Mục tiêu kiểm thử phải được định nghĩa thành bất biến

Trước khi chạy job đối chiếu, hãy viết những điều kiện cụ thể.

Ví dụ Catalog public:

```text
Scope = tenant t9, locale vi, product 42
Cache sourceVersion = 117
Source currentVersion = 118
Cache loadedAt = 10:00:00
Source commitAt = 10:00:15
Policy: public description cho phép stale tối đa 60s
Now = 10:00:35
```

Ở đây **cache có khác nguồn**, nhưng snapshot cũ có thể vẫn **được phép phục vụ** đến mốc quy định. Nên phân loại là `ALLOWED_STALE`, không lập tức gắn `CRITICAL_CORRUPTION`.

Ngược lại, nếu product đã unpublish và hợp đồng yêu cầu ngừng hiển thị ngay, bản cached còn truy cập được có thể là `POLICY_VIOLATION` dù chỉ trễ 5 ms. Đối với Checkout, cached stock hint không được dùng làm quyết định giữ hàng kể cả chỉ lệch 1 đơn vị.

### Ví dụ hợp đồng cho từng nhóm

| Domain | Source owner | Được phép stale? | Kết quả cần đối chiếu |
| --- | --- | --- | --- |
| Mô tả sản phẩm công khai | Catalog | Có, tối đa theo policy | Version, field projection, publish status |
| Giá tham khảo | Pricing | Có điều kiện | Region/currency/policy version, validUntil |
| Tồn kho hiển thị | Inventory | Có điều kiện | Hint/loadedAt, không dùng để reserve |
| Trạng thái đơn | Order | Stale hạn chế | State transition, operation ID/version |
| Kết quả cá nhân hóa | Recommendation | Có thể | User/scope/model version, privacy |
| Vai trò/quyền | AuthZ source | Nhạy cảm, thường không stale cho hành động | Current grant/revoke theo policy |
| Số dư/quota giao dịch | Ledger/Promotion | Không dùng stale để ghi | Invariant bảo vệ tại owner, đối chiếu chỉ phục vụ giám sát |

**Không có TTL mặc định đúng cho mọi domain.** Các thời hạn phải do owner phê duyệt theo hậu quả khi trả dữ liệu cũ.

## 3. Kiểm tra đọc bắt buộc khác shadow verification

```mermaid
flowchart LR
    U[GET public product] --> P[Policy / authorization]
    P --> C[Caffeine L1 / Redis L2]
    C --> R[Trả cache value hợp lệ]
    R -.mẫu bất đồng bộ.-> Q[Verifier queue]
    Q --> B[Budget + per-key cooldown]
    B --> S[(Authoritative read API)]
    S --> D[Classify compare result]
    D --> M[Metrics/alerts/audit]
    U2[POST reserve stock] --> I[Inventory owner transaction]
    I --> O[Accept/reject command]
```

Trong **đường đọc Catalog**:

1. Ứng dụng xác thực request và áp scope/permission.
2. Cache value phải qua TTL, sourceVersion floor, business validity.
3. Nếu phục vụ được, ứng dụng có thể phát ra **một verification candidate**.
4. Verifier quyết định có lấy mẫu không, còn ngân sách không và key đã kiểm tra gần đây chưa.
5. Nếu được chọn, job đọc nguồn độc lập rồi phân loại khác biệt.
6. Kết quả phục vụ request gốc **không phụ thuộc** vào thời gian job, trừ khi use case có yêu cầu khác và được thiết kế riêng.

Trong **đường ghi/reserve/charge**: kiểm tra tồn kho, quyền, quota và commit luôn phải thực hiện ở authoritative owner. Việc “99,99% mẫu cache khớp” **không được** dùng để miễn transaction guard.

### Khi nào cần kiểm tra đồng bộ?

Một API có hợp đồng phải đọc bản mới nhất, ví dụ yêu cầu `minimumVersion=118`, cần đáp ứng guarantee ở **read path**: bypass cache nếu chưa đạt version, đọc nguồn/replica đủ mới hoặc fail/defer. Shadow sampling không cho guarantee này. Vì vậy đừng lấy một tỷ lệ sample nhỏ làm lý do bỏ xác minh bắt buộc.

## 4. Nguồn nào thực sự có thẩm quyền?

Đối chiếu sai nguồn có thể cho **false confidence**.

```text
Spring @Cacheable method:
  cache GET => v117
  verifier calls same @Cacheable method => v117
  comparator: EQUAL
```

Kết quả trên không hề kiểm tra database; verifier vừa so cache với **chính cache đó**.

Đường đối chiếu phải đi qua read port không sử dụng tầng cache đang được kiểm:

- Gọi repository/source client độc lập, không qua `@Cacheable` của path production.
- Biết rõ `@Transactional(readOnly=true)` không tự bảo đảm datasource chính, isolation mạnh hoặc bỏ qua ORM first-level cache; routing/proxy và persistence context phải được kiểm chứng.
- Nếu dùng replica, phải biết replica có thể chậm replay; không coi value replica là current authoritative version nếu contract đòi current.
- Nếu owner expose API `GET /internal/products/{id}?version=...` cho debug, đảm bảo API ấy **bypass projection cache** phù hợp, có authentication/ACL/budget.
- Không so Caffeine L1 với Redis L2 rồi gọi đó là “đã đối chiếu với nguồn chuẩn”: cả hai có thể cùng chứa value sai.

### Ba loại nguồn đọc

| Đường đọc | Có thể phù hợp cho | Giới hạn |
| --- | --- | --- |
| Primary/authoritative read API | So version hiện hành theo guarantee owner | Tốn tài nguyên, vẫn có race theo thời gian |
| Read replica kèm replay/commit position | Đối chiếu eventual consistency và lag | Dễ báo sai mismatch khi replica chậm |
| CDC/event log/read model | Phát hiện pipeline sai và đối soát theo version | Projection có thể lỗi như cache; cần chứng cứ nguồn rõ |

Nguồn của **mỗi field** cũng quan trọng: product title do Catalog sở hữu, price do Pricing sở hữu, stock do Inventory sở hữu. Không so một DTO ghép nhiều nguồn với một bảng riêng rồi kết luận record sai.

## 5. So sánh đúng nghĩa, không chỉ so JSON string

Một so sánh hữu ích cần thống nhất:

1. **Identity/scope:** tenant, resource ID, locale, currency, user/policy scope.
2. **Schema/representation:** hai bên có cùng contract field hay không.
3. **Existence state:** FOUND, NOT_FOUND, TOMBSTONE, UNPUBLISHED/REVOKED.
4. **Source version:** revision/sequence/generation do owner phát.
5. **Business validity:** validUntil, hardExpiresAt, quyền.
6. **Canonical projection:** value được chuẩn hóa theo quy tắc nghiệp vụ.
7. **Read timing:** lúc snapshot cache được load, lúc nguồn được đọc và commit time nếu có.

Ví dụ:

```json
{
  "tenantId": "t9",
  "productId": 42,
  "locale": "vi",
  "sourceVersion": 117,
  "name": "Bàn gỗ",
  "published": true
}
```

Không nên so raw JSON string nếu:
- Serializer khác thứ tự field.
- Decimal `1.0` và `1.00` biểu diễn cùng một giá trị theo nghiệp vụ.
- Timestamp UTC và offset khác nhau biểu diễn cùng `Instant`.
- Một field là volatile như `viewCount` hoặc `generatedAt`.
- Một bên có field phụ chỉ dùng debug.
- Collection order không có nghĩa nghiệp vụ, nhưng JSON list order lại thay đổi.

Thay vào đó, project hai bên về **canonical DTO** và quy tắc so field có ý nghĩa. Nếu cùng sourceVersion mà canonical fields khác nhau, đó là tín hiệu mạnh của mapping/corruption; vẫn cần kiểm tra phạm vi owner và schema trước khi phán quyết.

## 6. Kết quả so sánh phải là một tập trạng thái có ý nghĩa

```text
MATCH
  Version và projection khớp trong snapshot so sánh được.

ALLOWED_STALE
  Cache cũ hơn source nhưng trong freshness contract.

OVERDUE_STALE
  Source version mới hơn, cache vượt stale budget/hard deadline.

SAME_VERSION_DIFFERENT_PAYLOAD
  Hai value cùng source version nhưng canonical fields khác nhau.

REVOKED_OR_DELETED_STILL_SERVED
  Nguồn xác nhận resource không còn được xuất bản/có quyền,
  cache vẫn phục vụ trái policy.

CACHE_AHEAD_OR_SOURCE_BEHIND
  Cache version > source read version; replica lag hoặc
  rollback/failover, cần điều tra, chưa tự kết luận corruption.

SCOPE_OR_SCHEMA_MISMATCH
  Tenant/locale/currency/policy hoặc schema không tương thích.

INCONCLUSIVE
  Source timeout, source read không đáng tin, timestamps không đủ,
  concurrent updates hoặc không có comparable projection.

SKIPPED_BUDGET
  Không thực hiện đối chiếu vì giới hạn tải/cooldown/queue.
```

Đừng đưa `INCONCLUSIVE` vào mẫu số các lần **đối chiếu có thể kết luận** rồi coi chúng là MATCH. Ngược lại, đừng ẩn số lần verifier không có nguồn dữ liệu để so, vì khi outage kéo dài tỷ lệ lỗi có thể trông tốt giả.

### Một quy ước metric

\[
\mathrm{ConfirmedMismatchRate}=
\frac{\mathrm{confirmed\ violations}}
{\mathrm{comparable\ verifications}}.
\]

Mẫu số này chỉ gồm các cặp dữ liệu **đủ điều kiện kết luận**; phải công bố thêm `eligible candidates`, `sampled`, `attempted`, `inconclusive`, `skipped` và sampling coverage. **Mismatch rate của mẫu không chứng minh không còn lỗi ngoài mẫu.**

## 7. Race khi đọc cache và nguồn ở hai thời điểm khác nhau

Một khác biệt không nhất thiết do cache pipeline hỏng:

```mermaid
sequenceDiagram
    participant C as Cache
    participant V as Verifier
    participant DB as Source
    participant W as Writer
    V->>C: Read cached snapshot v117
    C-->>V: v117
    W->>DB: COMMIT v118
    V->>DB: Read current
    DB-->>V: v118
    Note over V: Different versions; need freshness policy
```

Nếu ứng dụng phục vụ v117 trước khi v118 được commit, và verifier đọc v118 **sau** commit, việc `v117 != v118` không chứng minh user đã thấy dữ liệu lỗi. Với eventual consistency, v117 có thể còn hợp lệ trong 30 giây.

### Tránh suy luận sai thời gian

- Ghi `cacheReadAt`, `sourceReadAt` và `sourceVersion` ở mỗi bên.
- Nếu source trả `commitAt`/validity có guarantee rõ, dùng nó để đánh giá tuổi sai lệch.
- Không dùng `now - cached.loadedAt` để khẳng định lag so với **commit mới**: chỉ biết tuổi bản cache, không biết nguồn đã thay đổi khi nào.
- Nếu source snapshot bị thay giữa nhiều query, dùng consistent read/version hoặc đánh dấu INCONCLUSIVE.
- Với yêu cầu đọc không được lùi version, `minimumVersion` của request vẫn phải được bảo vệ **trên read path**, không đợi job verifier.
- Nhiều event invalidation có thể đến đảo thứ tự; cần version floor/generation thay vì tin thứ tự mạng.

## 8. Kế hoạch lấy mẫu: ba chiến lược và thiên lệch

**Sampling per-request (Bernoulli):** mỗi lượt đọc hợp lệ được chọn với xác suất `p`.

- Dễ đo theo traffic: kỳ vọng `p × readQPS` lần kiểm tra trước giới hạn tải.
- Hot keys xuất hiện nhiều sẽ được chọn nhiều; **đúng** nếu muốn đo *tỷ lệ request chịu sai*.
- **Sai lệch** nếu muốn ước lượng *tỷ lệ keys sai*, vì hot key được trọng số cao hơn.

**Sampling per-key ổn định:** chọn một tập keys theo hash/range hoặc một kỳ rotation.

- Phù hợp điều tra keyspace hoặc giảm chi phí lặp kiểm tra cùng hot key.
- Keys chưa được truy cập hoặc chưa nằm trong tập chọn có thể không được kiểm.
- Một tập hash cố định mãi mãi sẽ bỏ qua phần lớn keyspace; cần rotation/epoch hoặc chọn mẫu thay đổi có kiểm soát.

**Stratified sampling:** phân chia theo namespace, endpoint class, tenant class, payload size, source owner, hot/cold keys hoặc mức độ rủi ro.

- Tránh những nhóm ít traffic nhưng quan trọng bị nhấn chìm bởi catalog public.
- Muốn suy ra mismatch rate **toàn traffic**, cần cân theo population weights hoặc báo riêng từng stratum.
- Không đưa từng tenant/user ID thành metric label cardinality không giới hạn.

### Mục tiêu khác nhau, cách lấy mẫu khác nhau

| Câu hỏi | Sampling phù hợp |
| --- | --- |
| Bao nhiêu % read requests trải nghiệm sai lệch? | Per-request + trọng số traffic |
| Bao nhiêu % cached keys có lỗi? | Per-key, bao phủ keyspace có xác suất đã biết |
| Namespace nào sai nhất? | Stratified theo namespace/risk |
| Hot key bị sai có ảnh hưởng lớn không? | Hot-key-weighted + per-key cooldown |
| Có bao nhiêu stale quá deadline? | Kiểm tra local TTL trước, sample source khi cần |
| Quyền bị thu hồi có bị lộ? | **Mandatory authorization**, test chủ động; sample chỉ bổ sung giám sát |

Nếu không biết được frame của toàn bộ keyspace do TTL và eviction liên tục, đừng tuyên bố đã ước lượng chính xác “% tất cả keys sai” chỉ bằng những key được traffic truy cập.

## 9. Ngân sách nguồn: từ tỷ lệ sampling tới SQL QPS

Ký hiệu:

- `R`: cache-served read requests/giây có thể lấy mẫu.
- `p`: xác suất lấy mẫu mỗi request.
- `k`: số truy vấn nguồn trung bình **mỗi verification được thực hiện**.
- `B`: ngân sách QPS nguồn **dành riêng** cho verification, đã trừ tải chính và headroom.

Một ước lượng chưa tính dedup/retry là:

\[
Q_{\mathrm{attempt}}=R\,p,\qquad
Q_{\mathrm{source}}\approx R\,p\,k.
\]

Muốn không vượt ngân sách trung bình:

\[
p \lesssim \frac{B}{R\,k}.
\]

### Bài toán tính nhanh

```text
Public GET được cache phục vụ: R = 20.000 requests/s
Tỷ lệ sampling dự kiến: p = 0,1% = 0,001
Một verification dùng k = 2 SQL queries
Expected sampled candidates: 20/s
Expected shadow SQL: 40/s

Nếu source chỉ cho phép thêm 30 SQL/s:
  p tối đa theo trung bình = 30/(20.000*2)
                           = 0,00075 = 0,075%.
```

Đây chỉ là **kỳ vọng trung bình**, chưa bảo đảm giới hạn tức thời. Random sampling có burst; SQL query cost có thể thay đổi; request timeout/retry và job chạy trên nhiều pods có thể làm vượt budget. Vì vậy **sampling probability không thay token bucket, concurrency cap và global budget**.

### Định nghĩa ngân sách theo thực tế

Ngoài QPS, theo dõi `DB CPU/IO`, `active connections`, `query p99`, `replica replay lag`, network bytes và những truy vấn khác vào nguồn. Một verification rất đắt không tương đương một indexed lookup; có thể tính **weighted cost units** mỗi loại truy vấn thay vì chỉ số câu SQL.

## 10. Phân bổ ngân sách nhiều instance và giới hạn cứng

Giả sử 10 Spring instances cùng chạy verifier. Nếu mỗi instance có budget 30 checks/s, cả cụm có thể tạo **300 checks/s**, gấp mười lần mong muốn.

Một chính sách:

```text
Global verification budget: 30 source queries/s
10 instances:
  local cap: 2 queries/s/instance (20/s)
  remaining: 10/s for background audit and bursts có giám sát

Each instance:
  max in-flight source reads: 2
  bounded queue: 100 events
  request timeout: 150 ms
  no automatic unlimited retry
```

Các con số trên chỉ là **ví dụ**; phân bổ có thể điều chỉnh theo load, shard và region. Local caps dựa trên số pods cố định có thể bị vượt khi autoscaling; cần cập nhật giới hạn, dùng global coordinator/rate limiter có failure model rõ, hoặc cấp token theo workload.

### Token bucket không đủ nếu ngân sách có nhiều đơn vị

Một token = một *verification* chỉ chính xác khi mỗi verification có cùng chi phí tối đa. Nếu một batch 100 ids tốn nhiều DB resources hơn một GET đơn, dùng token/cost units theo query class và bounded batch sizes; vẫn quan sát CPU/IO thật.

### Không thử lại khi không có ngân sách

`SKIPPED_BUDGET` là một kết quả bình thường. Nếu queue đầy hoặc origin p99 cao, verifier **nên giảm sampling**, không ép task vào queue vô hạn hoặc chặn request user. Khi source có circuit breaker open, coi đó là `INCONCLUSIVE/DEFERRED`, không đổi thành MATCH.


## 11. Kiến trúc xác minh không làm nghẽn đường đọc

Một read path có thể trả cache value hợp lệ ngay rồi gửi một candidate bất đồng bộ:

```mermaid
flowchart TD
    A[HTTP GET product] --> P[Authorization / scope]
    P --> C[Read Caffeine L1 / Redis L2]
    C --> V{Valid cache value?}
    V -->|No| O[Normal source load]
    V -->|Yes| R[Respond to caller]
    V -.candidate immutable.-> S[Sampling gate]
    S --> G{Cooldown + budget?}
    G -->|No| K[Count skipped]
    G -->|Yes| Q[Bounded verifier executor]
    Q --> D[Read authoritative source bypass cache]
    D --> M[Compare version / policy / payload]
    M --> T[Metrics + controlled alerts]
```

**Mục tiêu:** request gốc không phải chờ shadow read. Ngay cả enqueue cũng cần không blocking và không tạo JSON khổng lồ trong HTTP thread.

Các điều kiện tối thiểu:

- Candidate là **immutable DTO**, không giữ JPA managed entity/lazy proxy có thể lỗi ngoài transaction.
- Candidate chứa tenant/locale/schema đã được kiểm tra, version, timestamp đã phục vụ và projection thực sự được cache dùng.
- Job đọc nguồn qua connection/budget riêng; không chiếm hết pool của lệnh giao dịch.
- Queue có giới hạn: full thì drop và tăng `skipped_queue_full`; không chờ vô hạn.
- Truy vấn chỉ đọc, không có side effects khi đối chiếu và không âm thầm sửa source/cache.
- Mismatch nên dẫn đến kiểm tra/reconciliation theo policy, không xóa hàng loạt cache chỉ dựa trên một mẫu.
- Không log full value có PII; dùng resource class, version, digest đã kiểm soát và outcome.

## 12. Candidate và canonical projection

Ví dụ Java Records cho **Catalog public**:

```java
public record ProductKey(
    String tenantId, String locale, long productId) {}

public record ProductProjection(
    long productId, String title, boolean published) {}

public record CacheSnapshot(
    String tenantId, String locale, long sourceVersion,
    Instant loadedAt, Instant hardExpiresAt,
    ProductProjection value) {}

public record VerificationCandidate(
    ProductKey key, CacheSnapshot cached,
    Instant servedAt, String endpointClass) {}
```

Không đưa raw caller token/session vào candidate. `servedAt` phải được ghi **khi response cache thực tế được chọn để phục vụ**.

### Vì sao cần servedAt?

```text
T1=10:00:10  Cached v117 được phục vụ cho user.
T2=10:00:11  Writer COMMIT v118.
T3=10:00:13  Verifier đọc source v118.
```

Sự khác biệt v117/v118 không chứng minh ở T1 đã trả value sai: commit v118 xảy ra **sau** lần phục vụ. `servedAt` giúp phân biệt trường hợp này nếu `source.committedAt` là mốc tin cậy, nhưng clock drift giữa các nodes có thể gây sai; version/commit position có guarantee rõ vẫn đáng tin hơn timestamp tự sinh.

## 13. Bernoulli sampling với random được tiêm

```java
import java.util.function.DoubleSupplier;

public final class VerificationSampler {
    private final double probability;
    private final DoubleSupplier draw;

    public VerificationSampler(
            double probability, DoubleSupplier draw) {
        if (!(probability >= 0.0 && probability <= 1.0)) {
            throw new IllegalArgumentException("Invalid p");
        }
        this.probability = probability;
        this.draw = draw;
    }

    public boolean selected() {
        return draw.getAsDouble() < probability;
    }
}
```

Production có thể dùng:

```java
VerificationSampler sampler = new VerificationSampler(
    0.001, () -> ThreadLocalRandom.current().nextDouble());
```

Unit test xác định được:

```java
@Test
void samplerUsesInjectedRandom() {
    assertTrue(new VerificationSampler(
        0.001, () -> 0.0004).selected());
    assertFalse(new VerificationSampler(
        0.001, () -> 0.004).selected());
}
```

Đây là sampling **theo request**, nên hot keys có nhiều cơ hội vào mẫu. Nếu mục tiêu thống kê “phần trăm key sai”, cần sampling khác. Khi kèm cooldown, inclusion probability không còn chỉ bằng `p`; báo cáo sampling weights/coverage thay vì coi sample luôn đại diện ngẫu nhiên.

**Sampling chưa phải budget.** Với tăng traffic đột ngột, 0,1% của hàng triệu requests có thể làm quá tải source; phải đặt rate cap sau gate.

## 14. Per-key cooldown và in-flight dedup

Giả sử product 42 có 10.000 GET/s. Ở `p=1%`, trung bình 100 candidates/s sẽ tra **cùng một key**, thường không cần thiết.

Một local cooldown:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalVerifyCooldown {
    private final Cache<ProductKey, Boolean> scheduled =
        Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .build();

    public boolean tryMark(ProductKey key) {
        return scheduled.asMap()
            .putIfAbsent(key, Boolean.TRUE) == null;
    }
}
```

**Giới hạn thực tế:**

- `putIfAbsent` tạo một winner per key trong **một JVM**, không đồng bộ 10 pods.
- Caffeine có thể eviction trước 20 giây do capacity; cooldown không bảo đảm hard global query limit.
- Nếu enqueue thất bại, có thể giữ marker cho hết cooldown và giảm coverage; muốn rollback marker an toàn phải dùng token/version **compare-and-remove**, không invalidate mù khi các tác vụ cạnh tranh.
- Cooldown bắt đầu từ schedule, không phải lúc source verify thành công.
- Để đo tỷ lệ request bị ảnh hưởng, suppression của hot keys làm mất trọng số ban đầu; ghi rõ sampling design.

Có thể bổ sung `inFlightByKey`/single-flight để cùng key trong một JVM chỉ có một source read. Redis distributed lock chỉ là biện pháp giảm duplicate; lease TTL/failover không tự đảm bảo correctness.

## 15. Bounded queue và giới hạn đồng thời

Mẫu cấu hình executor:

```java
ThreadPoolExecutor verifierPool = new ThreadPoolExecutor(
    2, 2,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
```

`threadFactory` là fixture ứng dụng cấp, cần shutdown/lifecycle và quan sát task failures. Không dùng executor tạo thread vô hạn hoặc `CallerRunsPolicy` trên HTTP thread: khi queue đầy, CallerRuns có thể buộc request user **đọc lại database**.

```java
try {
    verifierPool.execute(() -> verifier.verify(candidate));
} catch (RejectedExecutionException rejected) {
    metrics.markSkipped("queue_full");
}
```

Không gọi `Future.get()` hoặc chờ verifier trên request gốc. Nếu một endpoint yêu cầu xác minh current source **trước trả response**, phải thiết kế read path riêng, không gọi nó là shadow sampling.

### Concurrency cap khác query rate cap

Hai worker threads có thể hoàn thành 2.000 indexed reads/s, nên `maxThreads=2` không đảm bảo cap 30 SQL/s. Ngược lại, token bucket 30/s không ngăn 30 queries chậm chiếm pool đồng thời. **Kết hợp QPS limiter, concurrency/bulkhead, timeout và retry budget.**

## 16. Pipeline ngân sách trên nhiều tầng

```text
Cache valid hit event
  ↓
Eligibility / risk stratum
  ↓
Sampling probability
  ↓
Per-key cooldown and in-flight dedup
  ↓
Global/per-owner query budget
  ↓
Nonblocking bounded queue
  ↓
Concurrency semaphore, source timeout
  ↓
Read-only authoritative source
  ↓
Compare + emit controlled metrics
```

- **Global cap:** giới hạn tổng kiểm tra khi số pods tăng. Nếu cap nằm trên Redis và Redis partition, phải có failure policy rõ (thường skip verification thay vì không giới hạn).
- **Per-owner cap:** Pricing và Inventory có ngân sách khác nhau; Catalog reconciliation không được chiếm capacity của Checkout.
- **Per-shard cap:** một partition nóng không bị mọi verifier tập trung.
- **Adaptive sampling:** giảm p khi source CPU/IO/p99/connection wait vượt ngưỡng; tăng có kiểm soát sau hồi phục.
- **Cost units:** 1 indexed read không bằng 1 batch join 100 rows; token nên phản ánh chi phí tương đối nếu cần guarantee thực tế.
- **Emergency disable:** có feature flag/circuit breaker cho shadow audit để bảo vệ giao dịch chính.

Một verifier bị overload nên **bỏ mẫu có đo đếm**, không biến vấn đề observability thành outage nguồn.


## 17. Batch verification: giảm round trips nhưng không được quét vô hạn

Một job có thể gom tối đa 20 product IDs cùng tenant để gọi nguồn:

```sql
SELECT tenant_id, product_id, source_version,
       published, title, committed_at
FROM catalog_product
WHERE tenant_id = :tenantId
  AND product_id IN (:ids);
```

Đây là SQL minh họa cho data model đã được Catalog owner phê duyệt; cột `committed_at` và semantics của nó phải thực sự được hỗ trợ bởi nguồn. Batch có thể giảm số round trips nhưng **không biến 20 row lookups thành chi phí của 1 row lookup**.

- Giới hạn batch size, deadline và số batches/s.
- Chỉ batch keys cùng source owner, shard hoặc isolation scope phù hợp.
- Dùng index có chủ đích; large `IN`, joins, query planner overhead hoặc non-covering indexes có thể đắt.
- Nếu một batch đọc nhiều bảng, cần snapshot/isolation phù hợp để không so dữ liệu “bị xé” từ các commits khác nhau.
- Đo cả **số queries, rows scanned, CPU, DB latency và bytes**, không chỉ batch calls.
- Một `NOT_FOUND` trong batch có thể là deleted, wrong tenant, replica lag hoặc key typo; cần phân loại.
- Không dùng full-table hash/COUNT(*) liên tục thay cho sample: chi phí có thể tăng theo tổng keyspace.

### Không quét Redis bằng KEYS * để kiểm mọi key

`KEYS *` có thể gây tác động lớn trên Redis đang bận và làm lộ metadata. Nếu cần keyspace audit, dùng `SCAN` tăng dần theo namespace với rate limit, hiểu scan trên tập biến động **có thể trùng/bỏ qua keys mới**, và với Redis Cluster phải xét các node/shards. Caffeine `asMap().keySet()` chỉ là **keys trong một JVM**, không đại diện toàn bộ keyspace.

## 18. Source reader phải bỏ qua cache đang được kiểm

Trong Spring, source reader có thể được tách thành bean riêng:

```java
@Service
public class ProductSourceReader {
    private final ProductRepository repository;

    public ProductSourceReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Optional<ProductSourceRow> findAtSource(
            String tenantId, long productId) {
        return repository.findByTenantAndProductId(
            tenantId, productId);
    }
}
```

Các interface/domain records trong ví dụ cần dự án triển khai. **Điểm phải xác minh trên hệ thực:**

- Source reader **không gắn `@Cacheable`**, không gọi lại cached service của request path.
- `readOnly=true` không tự buộc truy vấn đi primary; nếu datasource routing dùng replica cho read-only, verifier có thể nhận bản chậm hơn cache.
- JPA first-level persistence context có thể trả entity đã load trong transaction, không thực hiện SQL mới; muốn đọc độc lập cần transaction/context riêng hoặc clear/snapshot phù hợp.
- `readOnly` không phải firewall chống mọi side effect (ví dụ stored function, trigger, interceptor), nên có read-only DB role hoặc read-only owner API theo policy.
- Nếu cần nhiều fields, đọc một projection nhất quán hoặc versioned aggregate; đừng so một hỗn hợp nhiều commits.
- Không dùng tài khoản verifier để sửa trạng thái chuẩn khi phát hiện mismatch.
- Permission/tenant của internal verification API phải được kiểm soát; không mở endpoint “đọc mọi record” công khai.

### Đối chiếu Caffeine L1 với Redis L2 giúp gì?

```text
L1 v117, Redis v118:
    Chứng minh hai tầng không đồng bộ.
L1 v117, Redis v117:
    Hai tầng cùng version, vẫn có thể cả hai đều lỗi thời.
L1 v117, source v118:
    Có bằng chứng cần đánh giá với freshness policy.
```

Không báo “source verified” khi chỉ so L1 và L2. Nếu một HTTP request đi qua cả hai tầng, tránh phát **hai verification jobs** từ cả cache wrapper lẫn read coordinator cho cùng một lượt đọc.

## 19. Comparator ưu tiên scope, trạng thái và version

Một bộ phân loại nên xử lý theo thứ tự:

1. Kiểm tra tenant, locale, resource ID, schema/representation.
2. Kiểm tra resource state: FOUND, TOMBSTONE, UNPUBLISHED hoặc REVOKED.
3. Nếu version bằng: so canonical payload.
4. Nếu source version lớn hơn: đánh giá thời điểm commit, read-time, stale budget và requiredVersion.
5. Nếu cache version lớn hơn: nghi replica lag, routing sai hoặc rollback; **không ghi đè cache bằng value nguồn cũ**.
6. Nếu dữ liệu không đủ để kết luận: INCONCLUSIVE, không tự gọi MATCH hay “chắc chắn corruption”.

Một ví dụ Java minh họa:

```java
enum VerificationOutcome {
    MATCH, ALLOWED_STALE, OVERDUE_STALE,
    SAME_VERSION_DIFFERENT_PAYLOAD,
    REVOKED_OR_DELETED_STILL_SERVED,
    CACHE_AHEAD_OR_SOURCE_BEHIND,
    SCOPE_OR_SCHEMA_MISMATCH,
    INCONCLUSIVE
}

public record SourceProduct(
    ProductKey key,
    long sourceVersion,
    Instant committedAt,
    boolean published,
    ProductProjection projection
) {}

public final class ProductComparator {
    public VerificationOutcome compare(
            VerificationCandidate sample,
            SourceProduct source,
            Duration allowedLag) {
        CacheSnapshot cache = sample.cached();
        if (!sample.key().tenantId().equals(cache.tenantId())
                || !sample.key().locale().equals(cache.locale())
                || !sample.key().equals(source.key())) {
            return VerificationOutcome.SCOPE_OR_SCHEMA_MISMATCH;
        }

        if (!source.published()) {
            // Source có thể unpublish SAU khi response cache
            // đã được phục vụ; không quy lỗi cho request trước đó.
            if (source.committedAt() == null
                    || source.committedAt().isAfter(sample.servedAt())) {
                return VerificationOutcome.INCONCLUSIVE;
            }
            return VerificationOutcome.REVOKED_OR_DELETED_STILL_SERVED;
        }

        if (cache.sourceVersion() == source.sourceVersion()) {
            return cache.value().equals(source.projection())
                ? VerificationOutcome.MATCH
                : VerificationOutcome.SAME_VERSION_DIFFERENT_PAYLOAD;
        }
        if (cache.sourceVersion() > source.sourceVersion()) {
            return VerificationOutcome.CACHE_AHEAD_OR_SOURCE_BEHIND;
        }

        // Source version mới hơn. Có thể commit SAU lúc
        // response cache đã được phục vụ.
        if (source.committedAt() == null
                || source.committedAt().isAfter(sample.servedAt())) {
            return VerificationOutcome.INCONCLUSIVE;
        }

        Instant lagDeadline = source.committedAt().plus(allowedLag);
        return sample.servedAt().isBefore(lagDeadline)
            ? VerificationOutcome.ALLOWED_STALE
            : VerificationOutcome.OVERDUE_STALE;
    }
}
```

**Giới hạn:** Đây là comparator cho Catalog public với source-issued commit time đáng tin và allowed lag đã duyệt; `ProductProjection` là record immutable so sánh theo field. Production cần xử lý source absent/tombstone, request minimumVersion, soft/hard deadlines, chính sách publish/revoke và timezone drift. Nếu `committedAt` không cùng cơ sở thời gian tin cậy với `servedAt`, kết quả theo thời điểm có thể không đáng tin; dùng source commit sequence/ordering hoặc INCONCLUSIVE.

Một dịch vụ đòi **zero stale** không thể cho `allowedLag=30s` chỉ để tăng tỷ lệ MATCH.

## 20. Canonicalization và hash payload

So raw JSON strings có thể gây false mismatch:

```json
{"title":"Bàn","price":"1.00","tags":["a","b"]}
```

và:

```json
{"tags":["b","a"],"price":"1.0","title":"Bàn"}
```

có thể tương đương nếu domain coi `tags` như tập và giá theo fixed decimal scale; **không** tương đương nếu thứ tự tags có ý nghĩa. Canonicalization phải do domain xác định:

- So đúng field thuộc ownership của nguồn, loại metadata volatile như accessAt.
- Chuẩn hóa Decimal/timestamp/Unicode/null/empty theo contract.
- Với unordered collection, sort theo key ổn định; với danh sách có thứ tự, giữ thứ tự.
- Ghi `schemaVersion` và `canonicalizationVersion`; hai codec khác nhau không được so hash trực tiếp.
- Với hai snapshots có sourceVersion khác nhau, hash khác **không đủ kết luận cache corruption**.

Để giảm network/log cost, có thể so **SHA-256 của canonical bytes** khi cả hai bên đồng ý scheme. Hash không chứng minh freshness nếu cả cache và nguồn đọc một replica cũ, cũng không tự bảo vệ dữ liệu nhạy cảm: low-entropy values có thể bị đoán từ hash, nên phải bảo vệ logs/metrics.

### Không hash toàn bộ bảng sau mỗi phút

Một query đọc hàng triệu rows để tính checksum gây CPU/IO và ảnh hưởng truy vấn người dùng. Dùng incremental versioned partitions, key sampling có giới hạn, CDC/outbox và occasional offline reconciliation nếu cần audit sâu.

## 21. Negative cache, tombstone và xóa dữ liệu

Một positive cache item `Product 42 tồn tại` được so với nguồn `NOT_FOUND` có thể mang nhiều ý nghĩa:

- Product đã bị xóa, cache chưa nhận invalidation.
- Reader/verifier dùng sai tenant hoặc partition.
- Read replica lag hoặc query filter khác nhau.
- Record vừa bị unpublish và nguồn mặc định lọc không trả.
- Khóa có version/namespace sai.

Vì vậy cần source response **có kiểu**: `FOUND(version)`, `DELETED(version)`, `UNPUBLISHED(version)`, `NO_PERMISSION`, `TRANSIENT_ERROR`. Nếu source chỉ trả HTTP 404 chung chung, không thể kết luận là deleted mà không biết routing và API semantics.

### Negative cache cũng có rủi ro

```text
T0   Product 99 không tồn tại, cache lưu NOT_FOUND TTL 30s.
T10  Product 99 được tạo tại nguồn v1.
T15  Cache vẫn trả NOT_FOUND.
```

Nếu domain cho phép negative stale 30 giây, có thể là ALLOWED_STALE; nếu yêu cầu publish phải hiện ngay, đó là violation. Verifier phải lấy mẫu **negative cache hits** riêng, không chỉ positive objects, và dùng mẫu số riêng khi tính metric byte hit.

Một cache token `DELETED`/tombstone có version cũng cần expiry/retention cẩn thận; không được “hồi sinh” positive v117 từ stale loader sau tombstone v118.

## 22. Read replica lag và failover: kết luận khi nào đủ tin?

```text
T1 Primary source COMMIT product v118.
T2 Redis/Caffeine còn v117.
T3 Replica vẫn v117 vì lag.
T4 Verifier đọc replica v117 => so bằng cache.
T5 Verifier ghi MATCH.
```

Một kết quả MATCH ở T4 **không chứng minh cache đang khớp nguồn hiện hành**. Nếu cần so với current authority, verifier phải:

- Đọc primary/owner API với guarantee đủ mạnh.
- Hoặc nhận `minimumVersion=118`/commit LSN và chờ replica catch up có timeout.
- Đo replica lag và đánh dấu `INCONCLUSIVE_SOURCE_STALE` nếu không đạt mốc.
- Không cố đọc replica mãi trong khi replication lag nặng làm tăng tải.
- Không dùng Redis lock hay `WAIT` như bằng chứng thay thế consensus/source durability.

### Cache ahead of source

Cache v119, source read v118 có thể xuất hiện do replica lag, source rollback/misrouting hoặc cache poisoning. **Không tự động PUT v118 đè v119.** Phải xác minh phiên bản nguồn tại owner và phát sự kiện sửa có kiểm soát khi có bằng chứng.

## 23. Không biến audit thành cache stampede

Một verification worker có thể vô tình làm tăng số đọc nguồn đúng lúc backend lỗi:

```text
Normal:
  User reads 20.000/s, hit ratio 95%.
  Verifier 20 reads/s.

Redis outage:
  L1 cold, user misses tăng.
  Verifier vẫn giữ 20/s hoặc retry vô hạn.
  DB đang quá tải, lỗi tiếp tục tăng.
```

Chính sách vận hành nên:

1. Ưu tiên **source traffic bắt buộc** hơn shadow verification.
2. Dùng readiness/backpressure signal: p99, DB CPU, connection waits, queue depth.
3. Tạm giảm sampling hoặc stop audit trong sự cố nghiêm trọng.
4. Phân loại skipped due overload và đo phần trăm coverage thiếu.
5. Áp timeout/backoff, **không retry tất cả** failures.
6. Không chạy full keyspace scan để “tìm chỗ sai” khi Redis vừa hồi phục.
7. Sau phục hồi, ramp sampling dần với jitter, tránh thundering herd.
8. Không xuất nhiều snapshots chứa PII tới pipeline audit không có bảo vệ.

Nếu hiện ra mismatch do cache lỗi có nguy cơ nghiệp vụ, hệ thống có thể chọn **bypass cache/fail closed** cho endpoint nhạy cảm theo policy; không đợi sampling hoàn tất.

## 24. Quy trình xử lý mismatch có bằng chứng

Một runbook tối thiểu:

```text
1. Metric cảnh báo confirmed mismatch tăng.
2. Xác minh sample scope/tenant/schema/versions/read timing.
3. Kiểm tra source primary, replica lag, outage và clock drift.
4. Xác nhận freshness contract: ALLOWED_STALE hay VIOLATION?
5. Tìm invalidate event/outbox lag, Caffeine L1 khác Redis L2?
6. Kiểm tra stale refill, TTL reset, negative tombstone, key collisions.
7. Thu hẹp phạm vi ảnh hưởng và quyết định bypass/fail closed nếu cần.
8. Chạy repair an toàn theo sourceVersion/generation, có rate cap.
9. Theo dõi recovery bằng mẫu độc lập và source QPS/p99.
10. Tổng kết root cause, cập nhật test và alert.
```

**Không tự động DELETE toàn Redis hoặc refresh mọi key** chỉ vì một mismatch: nếu đối chiếu với replica lag, thao tác “sửa” có thể khiến cache đang đúng thành sai và làm DB chịu đột biến tải. Nếu chọn repair, phải có **atomic version guard**, retry/idempotency và tenant scope đúng.

Một cảnh báo chất lượng nên lưu metadata an toàn: `namespace`, `outcome`, `cacheVersion`, `sourceVersion`, `samplingPolicyVersion`, `timeWindow`. Không lưu full customer object, mật khẩu, access tokens hay raw query payload.


## 25. Đo riêng mức bao phủ, chi phí và tính đúng

Nên có ít nhất ba nhóm metric:

**Khối lượng sampling:**

| Metric | Ý nghĩa |
| --- | --- |
| `cache_verify_eligible_total` | Bao nhiêu cache-served reads đủ điều kiện tham gia lấy mẫu |
| `cache_verify_selected_total` | Bao nhiêu candidates được chọn bởi sampler |
| `cache_verify_submitted_total` | Bao nhiêu task thực sự được đưa vào executor |
| `cache_verify_skipped_total{reason}` | Skip vì cooldown, budget, queue full, circuit open |
| `cache_verify_inflight` | Số reads đang xác minh |
| `cache_verify_queue_depth` | Queue backlog, khả năng chậm đối chiếu |
| `cache_verify_source_requests_total` | Số request tới source do audit tạo, không trộn user reads |
| `cache_verify_source_rows_total` | Số rows quét/tải khi batch |

**Chất lượng:**

| Metric | Ý nghĩa |
| --- | --- |
| `cache_verify_result_total{outcome}` | MATCH, ALLOWED_STALE, OVERDUE_STALE, INCONCLUSIVE… |
| `cache_verify_age_seconds` | Tuổi snapshot từ `loadedAt` tại thời điểm phục vụ |
| `cache_verify_version_gap` | Chênh version khi hai phía cùng source owner/sequence |
| `cache_verify_mismatch_confirmed_total` | Số violations đã đủ bằng chứng |
| `cache_verify_source_unavailable_total` | Nguồn không khả dụng; không tự đếm MATCH |
| `cache_verify_schema_mismatch_total` | Canonicalization/schema không tương thích |
| `cache_verify_negative_stale_total` | Negative cache đã lệch nguồn |
| `cache_verify_unknown_timeliness_total` | Không có commit order/timestamp đủ tin |

**Tác động vận hành:**

| Metric | Ý nghĩa |
| --- | --- |
| `cache_verify_source_latency_seconds` | Histogram p95/p99 của shadow read |
| `cache_verify_cpu_seconds_total` | CPU ước lượng hoặc nguồn đo được theo job |
| `db_query_qps` / `db_cpu` | Tổng tải thực của database, không riêng audit |
| `db_connection_pool_wait_seconds` | Audit có chiếm connection slots? |
| `cache_verify_batch_size` | Rows/keys per batch |
| `cache_valid_hit_total` | Lookup phục vụ cache hợp lệ theo TTL/version/scope |
| `cache_stale_if_error_served_total` | Đường đọc đang degraded, giúp giải thích mismatch |
| `outbox_oldest_pending_age_seconds` | Invalidation lag có tăng? |
| `api_latency_seconds` | p95/p99 end-to-end của traffic thật |

Các tên là **đề xuất instrumentation**, không phải metric sẵn có mặc định trong Micrometer/Caffeine/Redis.

### Đừng để labels lộ secrets hoặc nổ cardinality

Labels nên là tập hữu hạn: `namespace`, `domain_owner`, `verification_outcome`, `error_class`, `tier`, `region` hoặc `sample_stratum`.

Không dùng raw Redis key, email, ID người dùng, request UUID, title/product description hoặc full hash mỗi object làm label. Nếu cần điều tra từng record, lưu trace/metadata có kiểm soát truy cập, pseudonymization và retention policy rõ.

## 26. Công thức tỷ lệ và các mẫu số phải công bố

Với một cửa sổ đo:

```text
eligible cache-served reads = 1.000.000
selected by sampler        = 1.000
skipped after selection    = 300
submitted                  = 700
source failed/inconclusive = 100
comparable                 = 600

Among comparable:
  MATCH                    = 565
  ALLOWED_STALE            = 25
  confirmed violations     = 10
```

Tính đúng:

\[
\mathrm{SelectionRate}=\frac{1000}{1\,000\,000}=0.1\%.
\]

\[
\mathrm{ExecutedCoverage}=\frac{700}{1\,000\,000}=0.07\%.
\]

\[
\mathrm{ComparableRate}=\frac{600}{700}\approx85.71\%.
\]

\[
\mathrm{ConfirmedViolationRate}_{\mathrm{comparable}}
=\frac{10}{600}\approx1.67\%.
\]

Nếu định nghĩa **strict current match** chỉ tính MATCH, ratio là `565/600≈94,17%`; nếu policy chấp nhận ALLOWED_STALE, `(565+25)/600≈98,33%` là **policy-compliant sample ratio**. Hai tỷ lệ này trả lời hai câu hỏi khác.

**Không viết “1,67% mọi cache requests sai” một cách chắc chắn**: các 300 skipped có thể thiên lệch vì cooldown/overload; 100 inconclusive có thể tập trung ở nguồn đang lỗi; eligible population không nhất thiết là mẫu ngẫu nhiên sau tầng gating. Nếu sampling strata khác nhau, muốn ước lượng global traffic cần weighted aggregation theo xác suất inclusion và lưu metadata sampling.

### Đánh giá độ tin cậy thống kê

Ngay cả mẫu ngẫu nhiên đúng, `0` mismatch trên `n` comparable checks **không chứng minh** toàn bộ cache không có mismatch. Một xấp xỉ kiểm định thường dùng, khi số vi phạm quan sát bằng 0 và các mẫu Bernoulli độc lập đại diện cho population:

\[
p_{\mathrm{upper,95\%}}\approx \frac{3}{n}.
\]

Ví dụ 0/300 cho upper bound gần **1%**, không phải 0%; 0/3.000 cho gần **0,1%**. Đây là quy tắc xấp xỉ (“rule of three”), không thay thế Wilson/Clopper–Pearson intervals cho số vi phạm khác 0, dữ liệu phụ thuộc hoặc sampling lệch.

**Hot-key repeats không phải mẫu độc lập theo key.** Nếu mục tiêu tỷ lệ keys sai, cần sampling unit và variance theo key, không giả 1.000 hits cùng key bằng 1.000 chứng cứ độc lập.

## 27. Micrometer và PromQL: đo outcome theo kiểu không nhập nhằng

Ứng dụng có thể ghi một counter kết quả cho **mỗi verification hoàn tất**:

```java
public final class VerificationMetrics {
    private final MeterRegistry registry;

    public VerificationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String namespace, VerificationOutcome outcome) {
        registry.counter(
            "cache.verify.result",
            "namespace", namespace,
            "outcome", outcome.name().toLowerCase()
        ).increment();
    }

    public void skipped(String namespace, String reason) {
        registry.counter(
            "cache.verify.skipped",
            "namespace", namespace,
            "reason", reason
        ).increment();
    }
}
```

Các import `MeterRegistry` và `VerificationOutcome` theo Spring/Micrometer setup. `namespace` và `reason` phải được giới hạn bằng allowlist. Metric `cache.verify.result` không đủ một mình để tính `eligible/selected` và coverage: còn cần các counters ở phần trước.

Giả sử Prometheus export:

```text
cache_verify_result_total{outcome="match"}
cache_verify_result_total{outcome="allowed_stale"}
cache_verify_result_total{outcome="overdue_stale"}
cache_verify_result_total{outcome="same_version_different_payload"}
cache_verify_result_total{outcome="inconclusive"}
```

Một query ví dụ cho tỷ lệ các violations đã phân loại trên tập comparable:

```promql
sum(rate(cache_verify_result_total{
  outcome=~"overdue_stale|same_version_different_payload|revoked_or_deleted_still_served|scope_or_schema_mismatch"
}[15m]))
/
sum(rate(cache_verify_result_total{
  outcome=~"match|allowed_stale|overdue_stale|same_version_different_payload|revoked_or_deleted_still_served|scope_or_schema_mismatch"
}[15m]))
```

**Lưu ý:** danh sách outcome trong numerator/mẫu số phải khớp classifier thực tế; các outcome như `CACHE_AHEAD_OR_SOURCE_BEHIND` thường nên xem là INCONCLUSIVE cho đến khi xác minh replica/source, không tự đếm vi phạm. Prometheus query có thể cho no-data khi denominator = 0; không thay bằng MATCH 100%.

Thêm `namespace/domain_owner/stratum` filters vào **cả tử và mẫu**, và cộng counters trước khi chia. Đừng lấy trung bình tỷ lệ của nhiều pods có traffic không đều. Một counter reset/redeploy phải được xử lý bằng `rate()` với time window đủ samples.

## 28. Alert và runbook: đặt điều kiện có chi phí nguồn

Một cảnh báo tốt không chỉ là “mismatch > 0”:

**Nhóm correctness critical**
- Cache phục vụ bản đã bị revoke hoặc wrong tenant theo bằng chứng source.
- Cache value cùng sourceVersion nhưng canonical payload khác nhau ở dữ liệu nhạy cảm.
- Request đòi `minimumVersion` mà tầng cache vẫn trả version thấp hơn.
- Dữ liệu cache dùng làm quyết định nghiệp vụ trái authority — cần điều tra ngay, sampling không đủ để phòng ngừa.

**Nhóm consistency có ngưỡng**
- `OVERDUE_STALE` tăng trên một namespace trong nhiều cửa sổ liên tiếp.
- Invalidation outbox lag tăng, source/cached version gap tăng.
- Negative cache stale cao sau một đợt publish.
- L1–L2 divergence bất thường hoặc stale refill rejection tăng.

**Nhóm health của verifier**
- `ComparableRate` thấp do source timeout: metric mismatch có thể trở nên **không có ý nghĩa**.
- `SkippedBudget/QueueFull` tăng liên tục: coverage xuống thấp.
- Verifier source QPS hoặc DB CPU/connection wait vượt ngân sách.
- Job lỗi serializer/permission, không còn thu được source readings.
- Mức sampled traffic biến động đột ngột do autoscale/traffic mix.

### Đặt ngưỡng theo volume

Một mismatch trên 2 comparable reads có thông tin thống kê khác một mismatch trên 20.000 reads. Kết hợp **minimum sample size**, confidence interval, duration và business severity. Với security violations, có thể alert ngay một lần được xác minh mà không chờ 100 mẫu.

## 29. Kiểm thử deterministic và fault injection

Một bộ test tốt nên giả lập đồng hồ/nguồn độc lập:

```text
FakeClock/ManualClock:
  serviceAt, source committedAt, hard deadline

FakeAuthoritativeSource:
  found version / tombstone / timeout / replica lag

ManualExecutor:
  giữ verification task chưa chạy; điều khiển thứ tự

ControlledSampler:
  đưa ra giá trị dưới/trên p để chọn hoặc bỏ

BudgetLimiter:
  cấp 0, 1, N tokens; giả lập queue full

Metrics spy:
  đếm selected, attempted, comparable, skipped, outcomes
```

### Ma trận test

| Tình huống | Kỳ vọng |
| --- | --- |
| Source/cache cùng version, payload tương đương | MATCH |
| Cùng version, canonical payload khác | SAME_VERSION_DIFFERENT_PAYLOAD |
| Cache v117, source v118, còn trong stale budget | ALLOWED_STALE nếu policy cho phép |
| Cache v117 vượt stale budget | OVERDUE_STALE |
| Source commit **sau** cached servedAt | Không kết luận người dùng thấy stale trái hạn ở thời điểm trước |
| Cache v119, replica v118 | Không tự sửa cache; xác minh source/replica lag |
| Source trả NOT_FOUND có thẩm quyền | Phân loại deleted/missing theo domain policy |
| Source trả 403/revoked | Không lộ cached content trên read path cần quyền hiện hành |
| Cache tenant t9, source tenant t10 | SCOPE_OR_SCHEMA_MISMATCH; không gửi data t10 vào logs |
| Cache/nguồn canonical version khác nhau | Không so raw hashes trực tiếp |
| Source timeout | INCONCLUSIVE; không đánh là MATCH |
| Sampler không chọn | Không gọi source |
| Budget hết | SKIPPED_BUDGET; không gọi source |
| Queue full | SKIPPED_QUEUE_FULL; request gốc không block |
| 100 sampled hot-key reads | Per-key cooldown/in-flight reduces source calls |
| 10 JVM chạy song song | Global source cap không vượt, dù local caps độc lập |
| Batch 20 keys | Bounded source cost, scope đúng |
| Invalidation event trễ | SourceVersion guard và audit classify |
| Reader v117 put sau writer v118 | Cache sink guard từ chối |
| Redis L2 outage | Verifier không làm nguồn quá tải; degrade policy |
| Redis failover rollback floor | Không tin version marker lùi cho strict requests |
| Verifier source routing qua @Cacheable | Test phát hiện self-comparison |
| Source reader bị route replica ngoài ý muốn | Inconclusive/source lag, không báo MATCH current |
| Auto-repair gặp mismatch sai | Không tự xóa namespace hoặc overwrite version mới |

### Đo rằng verifier thật sự ít tốn nguồn

Dùng test 100.000 cache reads và sampler `p=0.001`, nhưng **không assert chính xác 100 source calls** khi dùng random Bernoulli thực; chỉ có kỳ vọng. Với fake RNG/sampler có dãy xác định, test số selected xác định; với rate limiter, assert **source operations không vượt hard cap**. Integration/load test đo source QPS và p99 cả khi bật/tắt verifier.

### Kiểm thử cache hit nhưng source vẫn không bị gọi đồng bộ

Gắn spy trên repository owner trong test: trên một GET valid hit, response trả ngay, số calls đến source từ request thread = 0; sau khi chạy manual executor, verifier có thể thêm 1 read **theo budget**. Đo p99 để bảo đảm audit không chặn user thread và không phá single-flight của đường đọc.

## 30. Bài tập thực hành: ngân sách kiểm tra không làm sập Inventory

Một hệ thống có **10 Spring Boot instances**, Caffeine L1 + Redis L2, Catalog source PostgreSQL; một Inventory owner riêng đảm bảo reserve hàng. Trong peak:
- `R=20.000` public Catalog cache-served reads/s.
- Mục tiêu sample ban đầu `p=0,1%`.
- Mỗi verification Catalog cần trung bình `k=2` indexed SQL queries.
- Source owner cho verifier thêm **30 SQL/s** trước khi p99 tăng mạnh.
- Hot key `product:42` chiếm 25% reads, các keys khác có Zipf distribution.
- Job chạy trên cả 10 instances; mỗi pod có queue 100, max in-flight 2.
- Redis thỉnh thoảng timeout, Caffeine L1 có thể còn snapshot trước hard deadline.
- Catalog owner publish v118 sau v117, event invalidation có lúc chậm 45 giây.
- Một read replica có thể trễ 5 giây; command Inventory phải có invariant mạnh.

**Yêu cầu:**

1. Định nghĩa precisely population của request mismatch và key mismatch.
2. Tính expected sampled verifications/giây ở `p=0,1%`.
3. Tính expected shadow SQL/s với `k=2`. Có vượt ngân sách 30 SQL/s không?
4. Tính `p` tối đa theo trung bình trước hard cap, nêu vì sao không đủ đảm bảo burst.
5. Thiết kế local/global limiter, queue và concurrency giúp bảo vệ 30 SQL/s.
6. Với hot key 25% traffic, vì sao per-request sampling có thể lãng phí nguồn? Thiết kế cooldown + stratification.
7. Lập source reader bỏ qua Caffeine/Redis/Spring `@Cacheable`, không tự đọc replica lag khi cần current authority.
8. Kết quả v117 cache vs v118 source trong 45 giây invalidation lag nên là gì nếu Catalog cho stale tối đa 60 giây?
9. Nếu product bị unpublish ngay lập tức, policy có còn cho trả v117 suốt 60 giây?
10. Cache v119 nhưng replica v118: có nên PUT v118 đè cache? Vì sao?
11. Nếu cùng version v118 nhưng title khác sau canonicalization, classifier trả gì?
12. Nếu source timeout, số request này có đi vào mẫu số `confirmed mismatch rate` không?
13. Viết kiểm thử queue full làm GET vẫn trả đúng cache value và không chặn user thread.
14. Ghi metric selection, submitted, inconclusive, comparable, confirmed mismatch và DB QPS/latency.
15. Nếu 0 confirmed mismatch trên 300 mẫu ngẫu nhiên độc lập, hiểu mức tin cậy như thế nào?
16. Giải thích vì sao verified 99,9% không cho Checkout bỏ conditional transaction Inventory.
17. Thiết kế recovery khi source overloaded: giảm sampling rồi ramp dần, không chạy scan full keys.

### Đáp án đối chiếu

\[
R p=20{,}000\times0.001=20\ \mathrm{candidates/s}.
\]

\[
R p k=20{,}000\times0.001\times2=40\ \mathrm{SQL/s}.
\]

40 SQL/s **vượt** ngân sách 30 SQL/s. Theo trung bình:

\[
p_{\mathrm{max,avg}}=\frac{30}{20{,}000\times2}
=0.00075=0.075\%.
\]

Cần chọn p thấp hơn để có headroom, rồi vẫn áp global hard cap + concurrency limit + per-key cooldown. Với nguồn 503/timeout, ghi INCONCLUSIVE và giảm sampling. Với cache v117 vs v118, chỉ đánh ALLOWED_STALE khi domain cho phép và thời điểm phục vụ/commit bảo đảm chưa qua stale deadline; nếu unpublish phải ngừng ngay, không dùng cùng window. Đối với một mẫu 0/300 đại diện độc lập, quy tắc xấp xỉ 95% cho upper rate khoảng 1%, không phải khẳng định xác suất sai bằng 0.

## 31. Checklist trước khi triển khai đối chiếu cache–nguồn

- [ ] Đã xác định source owner cho từng domain field, không nhầm read replica với current authority.
- [ ] Shadow verification tách khỏi đường quyết định transaction bắt buộc.
- [ ] Cache key/tenant/locale/currency/permission scope và schema được so cùng contract.
- [ ] Có sourceVersion/generation, trạng thái xóa/thu hồi và deadline để phân loại.
- [ ] Verifier không vô tình gọi cùng method `@Cacheable` đang được kiểm.
- [ ] Đường source read có identity/read-only policy, timeout và connection pool riêng.
- [ ] Comparator có MATCH/ALLOWED_STALE/VIOLATION/INCONCLUSIVE rõ.
- [ ] Concurrent writes sau `servedAt` không bị coi là mismatch đã xác nhận.
- [ ] Không dùng timestamp ở các nodes lệch giờ để tuyên bố vi phạm khi không có guarantee.
- [ ] Canonical projection bỏ volatile fields và so đúng schema version.
- [ ] Negative cache và tombstone có verification path riêng.
- [ ] Dữ liệu security/revoke không chỉ được bảo vệ bằng lấy mẫu.
- [ ] Sampling strategy theo request/key/strata và sampling weights được công bố.
- [ ] Có per-key cooldown/in-flight coalescing để hot keys không chiếm ngân sách.
- [ ] Có hard QPS/cost cap, concurrency/bulkhead và bounded queue.
- [ ] Autoscale không tự nhân global budget lên vô hạn.
- [ ] Verifier có thể skip/dừng khi source quá tải hoặc đang failover.
- [ ] Retry và batching đều tính vào source budget; không retry vô hạn.
- [ ] Batch query có index, max size và scope tenant phù hợp.
- [ ] Redis SCAN nếu có dùng theo rate và biết giới hạn, không KEYS * vô tội vạ.
- [ ] Không tự sửa source, xóa toàn namespace hoặc overwrite version mới từ một mismatch.
- [ ] Có version guard/tombstone ngăn stale refill khi repair.
- [ ] Có metric eligible/selected/submitted/skipped/comparable/inconclusive.
- [ ] Mismatch ratio sử dụng mẫu số comparable, không che source outage.
- [ ] Có sample coverage/confidence interval và không lạm dụng 0 mismatches.
- [ ] Metrics/logs không lộ raw PII, tokens hoặc cache keys thành high-cardinality labels.
- [ ] Test race, source routing, replica lag, Redis failover, queue full và overload đều có.
- [ ] Dashboard đặt source QPS/CPU/p99 cạnh kết quả verification và cache hit metrics.
- [ ] Có runbook phân loại, hạn chế ảnh hưởng và phục hồi có tốc độ kiểm soát.

## Kết luận

**Đối chiếu cache với nguồn giúp phát hiện lệch phiên bản, sai phạm vi và lỗi invalidation, nhưng chỉ hữu ích khi chính việc đối chiếu không trở thành nguồn gây quá tải.** Trong DATA_CACHING sử dụng Caffeine, Redis và Spring Cache, hãy lấy mẫu có chủ đích, đọc nguồn thực sự có thẩm quyền bằng đường độc lập, so **identity–version–business policy–canonical payload** thay vì raw value, và tách MATCH, stale hợp lệ, vi phạm được xác minh với INCONCLUSIVE. Sampling probability phải đi cùng **QPS budget, per-key cooldown, bounded queue, concurrency limit, source timeout và overload backoff**; các phép đo nên công bố coverage và mức tin cậy. Cuối cùng, tỷ lệ đối chiếu tốt không làm cache thành nơi quyết định giao dịch: tồn kho, thanh toán và phân quyền nhạy cảm vẫn phải được bảo vệ tại authoritative source.


