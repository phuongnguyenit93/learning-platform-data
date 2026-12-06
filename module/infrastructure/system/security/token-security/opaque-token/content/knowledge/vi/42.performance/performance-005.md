# Cache hit ratio khi xác minh OAuth 2.0 opaque access token

## 1. Tình huống: 98% cache hit nhưng Resource Server vẫn chậm và có rủi ro bảo mật

Một nền tảng có `orders-api`, `billing-api` và Authorization Server (AS). Các Resource Server (RS) chấp nhận **opaque access token** qua Bearer header và gọi **token introspection RFC 7662** khi cần xác minh trạng thái token. Để giảm độ trễ và tải AS, đội kỹ thuật cache kết quả `active:true`.

Dashboard sau một tuần triển khai:

```text
orders-api, 10:00–10:05
  reported cache hit ratio:        98%
  protected API latency p99:     1.6 s
  AS introspection timeout rate:  1.8%
  revocation propagation:       12.0 s
  security budget (approved):    5.0 s
```

Tại sao **98% hit** vẫn không đủ để kết luận hệ thống tốt?

- Có thể **2% misses đúng vào các requests nhạy cảm**, chi phối p99 độ trễ.
- AS có thể đang nhận **nhiều retries** hơn số cache misses, tạo quá tải.
- Cache có thể đang dùng `expireAfterAccess`, khiến một token đã revoke được dùng lại quá lâu.
- Hit ratio tính trên **mọi lookup**, bao gồm hàng triệu lần truy vấn token sai, làm số đẹp giả tạo.
- Một pod có hit 99% nhưng pod mới scale lên hit 0%; phép trung bình không có trọng số dễ đánh lừa.
- Hit ratio không chứng minh cache key tách đúng **issuer, audience, tenant/trust context**.

Chủ đề trực tiếp của bài là **“Cache hit ratio”**, thuộc chương **“Performance”** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu rộng của module là hiểu opaque token của OAuth 2.0, phân biệt JWT, introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

**Mục tiêu thực hành:** đo cache hit ratio bằng mẫu số đúng, liên hệ nó với **AS QPS, p95/p99, chi phí hạ tầng**, và đặc biệt **không đánh đổi expiry/revocation hoặc issuer/audience validation để đổi lấy chỉ số đẹp**.

> **Thông điệp:** Cache hit ratio là **chỉ báo hiệu quả của cache**; nó không phải chỉ báo rằng **token còn active**, **request được phép**, hoặc **AS/Resource Server an toàn**.

## 2. Opaque access token: vì sao cần cache introspection?

Một **opaque token** là giá trị mà RS **không được mặc định giải mã thành claims**. Trong mô hình phổ biến, nó là một chuỗi tham chiếu ngẫu nhiên; AS giữ trạng thái token/grant và cung cấp kết quả **introspection** cho RS caller được phép.

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_T1
```

Khi RS không có kết quả xác minh phù hợp, nó gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-rs-caller-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_example_T1
```

Một response thành công:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "sub": "test-user-17",
  "scope": "orders.read",
  "exp": 1893456000
}
```

**RFC 7662 bắt buộc `active` trong response thành công**. Các trường khác (như `iss`, `aud`, `scope`, `exp`) là **tùy chọn theo RFC**, nhưng AS–RS contract có thể yêu cầu một tập con đầy đủ để bảo vệ resource cụ thể.

Không cache, một request có Bearer token thường phát sinh một network round trip tới AS; chi phí tăng theo tần suất API và số RS instances. Cache có thể giảm các round trips lặp lại **trong một cửa sổ ngắn được phê duyệt**.

**Không dùng cache như một cách thay thế AS state verification vô hạn.** Opaque token có thể bị thu hồi trước `exp`; cache `active:true` là một **snapshot**, không phải lời bảo đảm AS sẽ luôn coi token active.

## 3. Luồng cache trong Resource Server

```mermaid
flowchart TD
    C[Client Bearer token] --> F[RS Bearer authentication]
    F --> Q{Cache lookup by trusted token context}
    Q -->|Positive hit within hard limits| V[Recheck exp and policy version]
    Q -->|Miss or expired entry| I[Trusted AS RFC7662 introspection]
    I --> A{Valid result?}
    A -->|active=true| P[Check issuer, audience, exp, grant profile]
    A -->|active=false| N[Reject token, optional bounded negative cache]
    A -->|timeout/5xx/caller failure| E[Fail closed, do not invent state]
    P --> W[Store positive snapshot with bounded TTL]
    W --> V
    V --> Z[Per-request scope, tenant, object, sender-binding checks]
    Z --> R[Allow or deny resource operation]
```

**Điểm quan trọng của luồng:**

1. Cache hit chỉ hợp lệ nếu entry còn trong **hard TTL**, chưa chạm `exp` và đúng trust/policy context.
2. Trạng thái `active:true` từ AS không tự đủ để vượt **audience, issuer và quyền trên object**.
3. **AS `active:false` đi kèm HTTP 200** vẫn là phản hồi introspection đúng giao thức, nhưng RS không được cấp Authentication.
4. **AS timeout/5xx/HTTP 401 do RS caller secret** không phải `active:false`; lỗi dependency phải được phân loại riêng và **fail closed**.
5. **DPoP/mTLS sender proof** gắn với từng request không được bỏ qua chỉ vì cached introspection metadata.

## 4. Cache hit ratio là gì? Công thức và ranh giới của phép đo

Với một nhóm **eligible cache lookups** đã được định nghĩa thống nhất:

\[
\text{Hit ratio} = \frac{\text{Số lookup trả được entry hợp lệ từ cache}}{\text{Tổng số lookup eligible}}.
\]

Trong cùng cửa sổ:

\[
\text{Miss ratio}=1-\text{Hit ratio}.
\]

Ví dụ:

```text
eligible lookups:       100,000
valid positive hits:    84,000
cache misses:           16,000

positive hit ratio = 84,000 / 100,000 = 84%
miss ratio         = 16%
```

Nhưng phép tính chỉ có ý nghĩa khi xác định:

- **Lookup nào eligible?** Chỉ Bearer access token dùng cho protected API hay mọi HTTP request, kể cả health/CORS?
- **Một request gọi lookup bao nhiêu lần?** Một lần tại Bearer filter hay nhiều lần trong cùng request?
- **Negative cache hit có tính?** Nếu có, nó có làm phóng đại khả năng tiết kiệm AS cho valid tokens không?
- **Entry stale có tính hit?** Không nên tính là **valid positive hit** dù một thư viện cache báo `hit` ở mức storage.
- **Có cấp quyền từ hit không?** Cache chỉ là một bước; authentication/authorization vẫn có thể từ chối.

Vì vậy nên luôn đặt tên metric đủ cụ thể, ví dụ **`positive_valid_hit_ratio`**, **`negative_hit_ratio`**, **`lookup_hit_ratio`**. Không vẽ một đường “Cache hit %” không rõ định nghĩa.

## 5. Phân loại cache hit: valid positive, negative, stale và bypass

| Tình huống | Storage-level lookup | Security decision | Gợi ý đo |
| --- | --- | --- | --- |
| Entry `active:true`, còn hard TTL và chưa expired | Hit | Có thể tiếp tục kiểm policy | `positive_valid_hit` |
| Entry `active:false` được negative-cache hợp lệ | Hit | Từ chối token | `negative_hit` |
| Entry `active:true` nhưng `now>=exp` | Có thể storage hit | **Không chấp nhận** | `stale_rejected` + miss/revalidation theo policy |
| Entry bị invalidation do revoke | Miss | Gọi AS hoặc từ chối theo state event | `invalidated_lookup` |
| Entry của issuer/audience khác | Không được coi là usable hit | Không sử dụng nhầm | `trust_context_mismatch` |
| Header Bearer không có token | Không lookup | Challenge theo route policy | `no_credential` |
| Bearer syntax malformed | Không nên introspect | Reject request | `malformed_credential` |
| AS timeout khi cache expired | Miss, load failed | **Fail closed** | `load_failure`/`verification_unavailable` |
| CORS preflight/public không cần authentication | Bypass | Theo route/CORS policy | Không đưa vào eligible denominator |

**Không dùng raw Caffeine hit count làm duy nhất SLI bảo mật**. Caffeine có thể báo entry hit ở tầng storage trước khi application policy chặn vì expiration/binding. Một chỉ số security-safe phải được đo **sau hard validity guard**.

**Caching `active:false`** có thể giảm tải do lặp lại token không hợp lệ, nhưng không đồng nghĩa hiệu năng xác thực của legitimate users tốt hơn. Tách negative-hit để không che tỷ lệ positive hit kém.

## 6. Denominator: mỗi lookup, mỗi request hay mỗi token?

Giả sử 10.000 protected requests trong một phút:

```text
10,000 HTTP protected requests
  1,000 anonymous/malformed -> no introspection lookup
  9,000 bearer authentication attempts
  8,700 eligible cache lookups
    8,000 positive hits
    500 negative hits
    200 misses
```

Các tỷ lệ khác nhau:

| Cách tính | Công thức | Giá trị |
| --- | --- | --- |
| Positive hit trên eligible lookup | `8,000 / 8,700` | **91,95%** |
| Tổng storage hit trên eligible lookup | `(8,000+500)/8,700` | **97,70%** |
| Positive hit trên mọi protected HTTP request | `8,000 / 10,000` | **80%** |
| Cache miss trên eligible lookup | `200 / 8,700` | **2,30%** |

Các con số cùng đúng **theo định nghĩa**, nhưng phục vụ các câu hỏi khác nhau. Nếu dashboard hiển thị 97,7% và team tự hiểu “97,7% user requests được xác thực không cần AS”, đó là một kết luận sai.

Một user request có thể có **nhiều nội bộ authentication attempts** khi application gọi nested service hoặc khi retry. Vì vậy metric **HTTP requests**, **logical verification** và **physical AS calls** phải được định nghĩa riêng.

## 7. Logical verification khác physical AS introspection call

Một logical verification của RS có thể:

1. Trả về một cache hit hợp lệ, không gọi AS.
2. Cache miss → một AS HTTP call.
3. Cache miss → một AS HTTP call lỗi → retry bounded, có thể hai hoặc ba calls.
4. Cache miss → chờ một in-flight load của request khác (single-flight), không tạo call mới.

```text
1,000 logical token verifications
  850 cache positive hits
  100 cache misses satisfied by coalesced loads
   50 cache misses with separate HTTP loads

100 physical AS calls:
  50 leader calls (100 misses coalesced behind them)
  + 50 bounded retries
```

Ở ví dụ trên:

\[
H_\text{lookup}=850/1000=85\%.
\]

Nhưng **AS calls saved** phụ thuộc **coalescing và retries**, không chỉ `1-H`. Các con số trên giả định 100 waiters cùng chờ 50 in-flight leader calls: 50 HTTP calls đầu và 50 retries. Nếu mọi miss tạo nhiều retries, AS outbound QPS vẫn có thể tăng dù hit ratio không đổi.

**Cần instrument:**

```text
oauth_rs_cache_lookups_total{result=...}
oauth_rs_verifications_total{outcome=...}
oauth_rs_introspection_http_attempts_total{outcome=...}
oauth_rs_inflight_load_waits_total
```

Đây là tên metrics tự thiết kế, **không phải mặc định Spring Security xuất ra**. Bảng đối chiếu logical/physical giúp phát hiện retry storm và duplicate loads.

## 8. Tỉ lệ hit ở nhiều lớp cache: local L1 và shared L2

Một kiến trúc có hai lớp:

```mermaid
flowchart LR
    R1[RS pod 1] --> L1A[(L1 in-memory)]
    R2[RS pod 2] --> L1B[(L1 in-memory)]
    L1A --> L2[(L2 shared cache)]
    L1B --> L2
    L2 --> A[AS introspection]
```

Giả sử `H1` là **L1 hit ratio trên mọi eligible lookups**, `H2` là **L2 hit ratio chỉ trên L1 misses**. Khi các lớp độc lập về phân loại lookup, xác suất **không phải gọi AS** là:

\[
H_\text{combined}=H_1+(1-H_1)\,H_2.
\]

Ví dụ:

```text
H1 = 70% of all eligible lookups
H2 = 80% of L1 misses

combined hit = 70% + 30% × 80% = 94%
AS misses    = 6% of eligible lookups
```

**Không lấy trung bình (70%+80%)/2 = 75%.** Denominator ở hai tầng khác nhau.

### Lưu ý về mô hình

- Hai lớp phải tuân cùng **issuer/audience/policy/expiry context**.
- L2 hit không đảm bảo L1 nên cache thêm full TTL; phải giữ **hard deadline ban đầu**.
- Shared cache có thể thành bottleneck hoặc điểm rò raw token metadata; cần TLS/auth ACL và giới hạn retention.
- Negative hits, stale rejects, retries và coalescing có thể khiến phép tính đơn giản không phản ánh toàn bộ request flow.
- Nếu L1 miss không luôn truy vấn L2 (policy bypass/rate limit), mẫu số của `H2` phải là **L2 eligible lookups**, rồi tính theo luồng thực.

## 9. Weighted aggregation: 99% ở pod nhỏ không bù được 30% ở pod lớn

Giả sử ba pods:

| Pod | Lookups / phút | Hits | Hit ratio |
| --- | ---: | ---: | ---: |
| A | 100 | 99 | 99% |
| B | 100 | 95 | 95% |
| C | 9.800 | 2.940 | 30% |

Trung bình ba tỉ lệ đơn giản:

\[
(99\%+95\%+30\%)/3 \approx 74{,}67\%.
\]

Nhưng hệ thống thật:

\[
H_\text{global}=(99+95+2940)/(100+100+9800)=31{,}34\%.
\]

**Đúng:** lấy **tổng hits / tổng lookups** trong cùng scope/cửa sổ, không lấy trung bình không trọng số của phần trăm từng pod.

Đồng thời phải nhìn **per-pod distributions**. Nếu aggregate 94% nhưng một region/customer-tier có 20% hit kèm p99 rất tệ, số global có thể che outage cục bộ.

Trong multi-tenant, tránh đưa dynamic `tenant_id` vào Prometheus labels; đo theo **bounded service/region/tier** và dùng protected diagnostic tooling khi cần phân tích sâu.

## 10. Tỷ lệ hit không đủ: cần một bộ metric ba chiều

| Góc nhìn | Chỉ số | Câu hỏi trả lời |
| --- | --- | --- |
| **Cache efficiency** | Positive valid hit ratio, L1/L2 hit, eviction, load count | Cache có tránh được work không? |
| **Performance** | AS QPS, cache/AS p95/p99, CPU/DB, RS API p99 | Tiết kiệm work có thành latency/capacity không? |
| **Security & correctness** | `active:false` rejects, exp hard checks, revocation staleness, wrong aud/iss, fail-closed | Cache có dùng sai quyền hoặc quá hạn không? |

Một hệ có 90% valid hit nhưng **0 lần cache accept token sau revoke deadline** là có thể tốt hơn hệ 99,9% hit nhưng staleness vượt policy.

**Quy trình tối ưu:** đặt security invariants trước, chọn TTL và cache design đáp ứng, sau đó mới tối ưu hit ratio và độ trễ trong giới hạn đã được duyệt.

## 11. Từ hit ratio đến tải Authorization Server: công thức ước lượng

Nếu mỗi eligible lookup **độc lập** tạo đúng một AS call khi miss, không retry, không single-flight, ta có:

\[
\lambda_{\text{AS}}\approx \lambda_{\text{eligible}}\,(1-H).
\]

Giả sử `orders-api` nhận 20.000 Bearer-authenticated requests/s, mỗi request một lookup:

| Valid hit ratio | AS calls/s ước tính | Mức giảm so với không cache |
| --- | ---: | ---: |
| 0% | 20.000 | 0% |
| 50% | 10.000 | 50% |
| 80% | 4.000 | 80% |
| 90% | 2.000 | 90% |
| 95% | 1.000 | 95% |
| 99% | 200 | 99% |
| 99,5% | 100 | 99,5% |

Phép tính rất hữu ích cho **capacity planning**, nhưng cần nêu giả định. Trong thực tế:

\[
\lambda_{\text{AS physical}}
\approx \lambda_{\text{miss leader}}
\times \text{mean attempts per leader}.
\]

**Miss leader** là một load thực sự gọi AS, không phải mọi waiter cùng miss. Retries, timeouts, circuit/bulkhead control, connection pooling và AS policy đều thay đổi kết quả.

**Đừng kết luận `H=99\%` đồng nghĩa AS capacity requirement giảm 99% mọi lúc**. Một lần cache flush toàn cụm có thể đưa AS ngay về gần mức 20.000 req/s, vượt xa công suất thiết kế thường ngày.

## 12. Từ hit ratio đến độ trễ trung bình: phép tính đúng nhưng chưa đủ

Một mô hình đơn giản:

\[
E[L] \approx H\,L_{\text{hit}}+(1-H)\,L_{\text{miss}},
\]

trong đó:

- `L_hit` là độ trễ authentication khi cache hit.
- `L_miss` gồm cache lookup và AS round trip, xử lý JSON, policy.
- Đây là **mean latency gần đúng** tại auth stage, không phải full API response latency.

Ví dụ:

```text
Cache hit authentication duration:   0.4 ms
AS miss authentication duration:    80.0 ms
Positive hit ratio:                 90%

Expected auth mean:
  0.9 × 0.4 + 0.1 × 80 = 8.36 ms
```

Khi `H=99%`:

```text
Mean auth duration = 0.99×0.4 + 0.01×80
                   = 1.196 ms
```

Đây là ích lợi rõ rệt của caching. Nhưng **p99 không được tính bằng trung bình có trọng số giữa p99 hit và p99 miss**. Phân phối hỗn hợp có đuôi dài; một tỷ lệ miss nhỏ vẫn có thể thống trị p99.

## 13. Tail latency: vì sao 99% hit vẫn có p99 xấu?

Giả sử:

- 99% requests có cache-hit latency ~0,4 ms.
- 1% requests miss và chờ AS 200–2.000 ms.

Ở **p99**, ta đang đứng sát ranh giới giữa nhóm hit và nhóm miss. Chỉ cần hit ratio giảm từ 99% xuống 98%, **một phần requests tại p99 nằm trong nhóm miss**. Tail latency có thể biến động mạnh theo phân phối, network jitter và request scheduling.

```text
H=99.0%: misses are 1.0% of lookups
H=98.0%: misses are 2.0% of lookups

AS physical calls roughly double for same eligible QPS
(nếu không coalescing/retries).
```

**Không suy p99 chỉ từ H và trung bình miss latency.** Phải đo histogram/trace thực tế với cả hits, misses và timeouts, sau đó kiểm:

1. RS inbound p95/p99 latency.
2. Cache hit vs miss latency distributions.
3. RS→AS introspection p95/p99 và timeout rate.
4. DB/backend processing latency của AS.
5. Histogram có tính những requests thất bại/timeout không.

Một AS timeout có thể **không nằm trong histogram của successful introspection**, làm p99 AS nhìn tốt giả. **Error rate phải đi cùng latency.**

## 14. TTL giới hạn bởi `exp`: hiệu năng không được kéo dài token

Một access token có `exp` là mốc tuyệt đối. Trong policy không có leeway:

\[
\text{expired}\Longleftrightarrow\text{now}\geq\text{exp}.
\]

Giả sử token `T1` còn 3 giây đến `exp`, cache policy là 30 giây:

```text
12:00:00  AS active=true, exp=12:00:03
12:00:00  RS inserts T1 in cache with configured max TTL=30s
12:00:03  token expired
12:00:10  token must not be accepted
```

**Sai:** Dùng entry positive đến 12:00:30 chỉ vì cache `expireAfterWrite(30s)` chưa evict.

**Đúng:** Dù cache storage vẫn có entry, **request-specific hard guard** phải kiểm `now < exp`. Tốt hơn nữa dùng **per-entry TTL** ≤ remaining lifetime để tránh giữ entry không dùng được.

Với AS–RS contract cung cấp `exp` đáng tin:

\[
TTL_{\text{positive}}
\leq \min(TTL_{\text{configured}},\ \max(0,exp-now)).
\]

**`exp` optional theo RFC 7662**. Nếu RS bắt buộc expiry metadata thì thiếu `exp` phải bị từ chối theo contract. Nếu AS chỉ trả `active`, RS cần **policy bảo thủ riêng** (không cache/TTL cực ngắn) chứ không tự bịa `exp=now+10 years`.

**Clock skew** có thể khiến RS nghĩ token chưa hết hạn khi AS đã hết hạn hoặc ngược lại. Đồng bộ giờ, dùng UTC `Instant`/NumericDate seconds, giới hạn leeway đã phê duyệt, kiểm time units trong tests; đừng tăng TTL để “chữa” skew.

## 15. TTL giới hạn bởi revocation staleness budget

Opaque access token có thể **bị thu hồi trước `exp`**. Nếu RS giữ `active:true` snapshot, nó có thể tiếp tục chấp nhận token đã revoke cho đến khi cache hết hạn hoặc nhận invalidation.

Định nghĩa:

```text
revocation commit timestamp (authoritative AS): t_commit
last new RS authentication accepted using revoked T: t_last_accept

observed revocation staleness =
  max(0, t_last_accept - t_commit)
```

Ví dụ security team phê duyệt **≤5 giây** trong topology/failure model đã xác định:

```text
positive max TTL:          2 seconds
AS replication lag:        up to 1 second
network/queue uncertainty: up to 0.5 seconds
observed staleness target: 5 seconds
```

Một TTL 2 giây **không tự bảo đảm revocation SLO 5 giây** nếu AS replica có thể trả state stale vô hạn, hoặc một event invalidate bị mất và loader cũ reinsert positive.

**Phải đo end-to-end**: AS commit→mọi RS pods cuối cùng không còn chấp nhận **xác thực mới** dùng token T. Không chỉ đo cache eviction hoặc RFC 7009 `POST /revoke` HTTP 200.

**Không có yêu cầu RFC chung rằng mọi RS phải thu hồi tức thì**, vì đặc tính cache/replication khác nhau. Hệ thống phải ghi rõ **mức staleness chấp nhận**, kiểm thử và lựa chọn kiến trúc tương thích. Nếu yêu cầu **zero-staleness**, cache positive có thể không phù hợp cho operation đó.

## 16. Biên an toàn tổng hợp: một entry được dùng khi nào?

Một predicate tư duy:

```text
usable_positive_entry(entry, request, now) =
    entry.trusted_by_current_policy
    AND entry.source_is_trusted_AS
    AND entry.issuer_matches_trust_registry
    AND entry.audience_contains_current_RS
    AND entry.created_at + configured_hard_ttl > now
    AND entry.expires_at > now
    AND entry.revocation_policy_window_not_exceeded
    AND entry.not_invalidated_by_authoritative_event
    AND request_specific_binding/authorization_rechecked
```

Đây **không phải công thức RFC**, mà là checklist kiến trúc. Một số điều kiện đòi hỏi biết **state version, issuer, grant/tenant policy** từ AS–RS contract. Nếu không có thông tin đủ tin cậy, không tự biến missing value thành `true`.

**Điểm phân biệt:**

- Cache metadata có thể xác nhận **trạng thái đã biết trước đây**; nó không có quyền tự bỏ qua revoke/expiry.
- Scope trong cached principal cho phép **request authorization** khi route yêu cầu; không biến người dùng thành owner của mọi order.
- DPoP/mTLS sender-binding là phép kiểm **trên request hiện tại** (proof, cert), không cache một lần rồi bỏ qua.
- Nếu account/tenant membership bị hủy ngoài token, app có thể cần một **authorization version/cache policy riêng**, không mặc định opaque token cache giải quyết mọi business state.

## 17. Cache key: đúng danh tính token, issuer và resource context

**Không dùng `sub` hoặc `client_id` làm cache key** cho kết quả introspection của token. Cùng một subject/client có thể có nhiều opaque tokens:

```text
Token T1:
  sub=user-17, audience=orders, scope=orders.read, exp=12:10

Token T2:
  sub=user-17, audience=billing, scope=billing.read, exp=12:15

Token T3:
  sub=user-17, audience=orders, scope=orders.write, revoked=true
```

Nếu cache key chỉ là `user-17`, một request T3 có thể lấy nhầm principal T1/T2. Đây không còn là lỗi performance mà là **authorization bypass**.

Một key an toàn có thể được thiết kế:

```text
cache key = HMAC-SHA256(
  secret_cache_key,
  canonical_context || length_prefix(raw_opaque_token)
)

canonical_context includes:
  trusted AS alias
  resource server / expected audience alias
  authentication policy version
  tenant/trust partition when AS policy requires it
```

**HMAC giảm bề mặt lộ raw token trong key/log/metrics**, nhưng vẫn cần bảo vệ key và cache metadata; hash không tự xác minh token active. Key context phải đến từ **trusted deployment config/verified identity**, không trực tiếp từ untrusted Host/header để chọn AS hoặc chèn tenant.

Nếu dùng một RS cố định/AS duy nhất, token HMAC đơn có thể đủ **theo scope cache đó**; với shared L2 cho nhiều issuers/resources, cần tách namespace/policy partition rõ.

## 18. Negative caching: tăng hit ratio nhưng che khuất nhu cầu của user

Nếu Client liên tục gửi token invalid, một negative cache có thể giảm request tới AS. Nhưng **không đồng nghĩa tăng khả năng phục vụ valid access tokens**.

```text
Before negative cache:
  100 active token verifications -> 80 positive hits
  900 unknown token attempts     -> 0 negative hits
  total storage hit              -> 80/1000 = 8%

After negative cache:
  100 active token verifications -> 80 positive hits
  900 unknown repeated attempts  -> 890 negative hits
  total storage hit              -> 970/1000 = 97%
```

Dashboard “97% hit!” có thể che **active-user positive hit ratio vẫn 80%**, và AS/RS vẫn phải xử lý nhiều requests malicious/broken.

**Cần tách:**

- `positive_valid_hit_ratio` cho hiệu quả của verified active tokens.
- `negative_hit_ratio` cho tốc độ giảm AS load do invalid repeated attempts.
- `invalid_token_rate`, `caller_rejected`, AS dependency health để không biến malicious traffic thành healthy KPI.

**Negative caching rủi ro** khi AS dùng eventual-consistency replicas: token mới cấp có thể tạm xuất hiện `active:false`; negative cache sẽ che trạng thái mới đã có. Nếu chọn cache negative, cần **TTL rất ngắn, caller/context isolation và AS contract rõ**. Không cache **network timeout/5xx/caller 401** như `active:false`.

## 19. Thundering herd: miss đồng thời làm AS nhận bão yêu cầu

Giả sử 200 requests cùng token T1 trên một pod khi cache entry hết hạn:

```text
Without single-flight:
  200 cache misses
  200 parallel introspection HTTP calls

With correctly scoped single-flight:
  200 cache misses
  1 in-flight AS introspection load
  199 waiters reuse its verified result
```

**Single-flight** khác cache hit: 199 requests có thể là **coalesced waiters**, không phải positive hits ở thời điểm lookup. Nếu gộp vào hits, cần ghi rõ vì ratio sẽ trông đẹp hơn dù call phải chờ AS.

Đối với Caffeine cache, API `cache.get(key, mappingFunction)` có cơ chế đồng bộ việc tính mapping cho cùng key trong cache instance; behavior cross-instance không tự có. Với shared L2, cần một cơ chế coalescing/lease/distributed lock phù hợp hoặc chấp nhận bounded fan-out.

**Giới hạn:**

- Single-flight không loại bỏ AS latency cho waiters; chỉ tránh duplicate load.
- HTTP call timeout phải có **bounded deadline**; không giữ hàng nghìn waiters vô hạn.
- Retry phải bounded/jitter; nếu 200 requests đều retry riêng sau failure sẽ gây storm.
- Không áp một global lock cho mọi token: dễ biến cache thành bottleneck và DoS.
- Cache key/loader phải phân biệt issuer/audience/policy, không coalesce tokens không liên quan.

## 20. Cold start, auto-scaling và cache warm-up

Local cache của một RS pod mới bắt đầu trống:

```text
Pod A (warm): hit 97%
Pod B (warm): hit 96%
Pod C (new):  hit 0% during first seconds

Load balancer shifts 30% of traffic to Pod C
  -> AS QPS spike even if global cache dashboard lags.
```

Các nguyên nhân cache miss tăng tạm thời:

- Rolling deploy/auto-scaling làm pods mới có **empty local cache**.
- Thay HMAC key/policy version tạo **namespace mới**.
- Đổi eviction/maximum size gây mất hot entries.
- Token lifetime ngắn hoặc Client đổi access token đồng loạt.
- Mass logout/revocation/forced cache invalidation.
- AS region failover hoặc trust configuration thay đổi.

**Không warm-up bằng cách thu thập raw tokens từ logs**. Chỉ cache theo requests thực có authorization hợp lệ; nếu cần pre-warm, phải có phương án **synthetic/authorized** rõ, không phá privacy hoặc phát tán credentials.

Mitigations: rollout dần, per-pod QPS cap/bulkhead, request coalescing, capacity headroom của AS, giám sát per-pod hit ratio và AS physical QPS, kiểm trước/giữa/sau rollout. Đừng dựa vào **AS capacity tại steady state 99% hit** để bỏ qua cold-cache peak.

## 21. Spring Boot Resource Server: introspection và điểm đặt cache

Trong **Spring Boot 3.x / Spring Security 6.x Servlet API**:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-orders
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://orders.example.test
    positive-cache-max-ttl: 2s
```

**Đây là snippet cấu hình giả định**, không phải đầy đủ ứng dụng chạy ngay. Spring Boot starter có thể cung cấp `OpaqueTokenIntrospector` từ các `opaquetoken` properties; ví dụ custom bên dưới sẽ bọc delegate và tiêm bean đã được bảo vệ. Đọc `app.security.*` bằng `@ConfigurationProperties`/typed config tùy dự án.

Flow:

```text
BearerTokenAuthenticationFilter
  -> AuthenticationManager / OpaqueTokenAuthenticationProvider
  -> VerifiedCachingIntrospector (custom)
       -> getIfPresent(key): positive hit?
       -> cache miss/expiry -> trusted NimbusOpaqueTokenIntrospector
            -> POST RFC7662 to AS
       -> validate issuer/audience/exp
  -> authenticated principal
  -> route scope / object / sender-binding authorization
```

**Quan trọng:** Spring `.opaqueToken()` **không tự bật một positive cache an toàn theo `exp`/revocation SLO**. Muốn cache phải có thiết kế/bean rõ, không suy từ tên `OpaqueTokenIntrospector`.

### SecurityFilterChain dùng đúng introspector được inject

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {
  @Bean
  SecurityFilterChain ordersChain(
      HttpSecurity http,
      OpaqueTokenIntrospector cachingIntrospector) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(cachingIntrospector)))
        .build();
  }
}
```

**Ví dụ tắt CSRF chỉ dành cho stateless API xác thực bằng Bearer header**, không áp dụng vô điều kiện cho BFF/cookie sessions. `securityMatcher("/api/**")` không bảo vệ URL khác; ứng dụng phải có **fallback security chain** hoặc phạm vi bảo vệ rõ và được test.

## 22. Java/Caffeine: cache dương có hard TTL và expiry guard

Ví dụ dưới đây là **mẫu học thuật cho một RS/AS đã cố định**, bắt buộc `iss`, `aud`, `exp` trong AS–RS contract và **chỉ cache positive introspection**. Lớp `cacheKey` được inject từ một function **HMAC token + trusted namespace** (mục 23). Cache tối đa **2 giây**, đồng thời luôn kiểm `exp` ở thời điểm dùng.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.function.Function;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class VerifiedCachingIntrospector
    implements OpaqueTokenIntrospector {

  private static final Duration MAX_POSITIVE_TTL = Duration.ofSeconds(2);

  private record Entry(
      OAuth2AuthenticatedPrincipal principal,
      Instant expiry,
      Instant hardDeadline) {}

  private final OpaqueTokenIntrospector delegate;
  private final Function<String, String> cacheKey;
  private final Clock clock;
  private final String expectedIssuer;
  private final String expectedAudience;
  private final Cache<String, Entry> positive;

  public VerifiedCachingIntrospector(
      OpaqueTokenIntrospector delegate,
      Function<String, String> cacheKey,
      Clock clock,
      String expectedIssuer,
      String expectedAudience) {

    this.delegate = delegate;
    this.cacheKey = cacheKey;
    this.clock = clock;
    this.expectedIssuer = expectedIssuer;
    this.expectedAudience = expectedAudience;
    this.positive = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(MAX_POSITIVE_TTL)
        .recordStats()
        .build();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    String key = cacheKey.apply(rawToken);
    Entry hit = positive.getIfPresent(key);

    if (hit != null && stillUsable(hit)) {
      return hit.principal();
    }
    if (hit != null) {
      positive.invalidate(key);
    }

    // Caffeine coalesces computation of same key within this cache instance.
    Entry fresh = positive.get(key, ignored -> loadFromAS(rawToken));

    // Recheck after potentially long AS round trip.
    if (!stillUsable(fresh)) {
      positive.invalidate(key);
      throw new BadOpaqueTokenException("Access token is no longer usable");
    }
    return fresh.principal();
  }

  private Entry loadFromAS(String rawToken) {
    OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);

    Object issuer = principal.getAttribute("iss");
    Object audience = principal.getAttribute("aud");
    Instant exp = parseExpiry(principal.getAttribute("exp"));
    Instant now = clock.instant();

    if (!expectedIssuer.equals(issuer)
        || !expectedAudience(audience)
        || exp == null
        || !exp.isAfter(now)) {
      throw new BadOpaqueTokenException("Trusted resource token policy failed");
    }

    // Hard-deadline check remains even if Caffeine has not yet evicted.
    Instant deadline = now.plus(MAX_POSITIVE_TTL);
    return new Entry(principal, exp, deadline);
  }

  private boolean expectedAudience(Object value) {
    if (value instanceof String single) {
      return expectedAudience.equals(single);
    }
    return value instanceof Collection<?> many
        && many.contains(expectedAudience);
  }

  private static Instant parseExpiry(Object value) {
    try {
      if (value instanceof Instant instant) return instant;
      if (value instanceof Number number) {
        long epochSeconds =
            new BigDecimal(number.toString()).longValueExact();
        return Instant.ofEpochSecond(epochSeconds);
      }
    } catch (NumberFormatException
             | ArithmeticException
             | DateTimeException invalid) {
      return null;
    }
    return null;
  }

  private boolean stillUsable(Entry entry) {
    Instant now = clock.instant();
    return entry.expiry().isAfter(now)
        && entry.hardDeadline().isAfter(now);
  }
}
```

### Mẫu code bảo đảm và không bảo đảm điều gì?

**Có minh họa:**

- Cache dương; **không cache AS timeout, 5xx hoặc `active:false`** thành principal.
- Positive entry được tạo **sau khi trusted delegate introspect và profile issuer/audience/expiry đạt**.
- `expireAfterWrite` không reset TTL theo hits; hardDeadline và `exp` được kiểm **trước mọi return**.
- Các loads cùng key **được Caffeine coalesce trong cùng instance**.
- Không lưu raw token làm cache key nếu `cacheKey` là HMAC đã triển khai đúng.

**Chưa phải production-ready ở mọi topology:**

- `MAX_POSITIVE_TTL=2s` chỉ là **policy ví dụ**; không bảo đảm revocation SLO nếu AS replica lag hoặc grant state propagation dài hơn.
- Không có **event invalidation/tombstone/fencing**; một in-flight AS response cũ có thể tạo positive snapshot sau revoke, và staleness phụ thuộc TTL/AS consistency.
- Cache lookup + invalidate + load **không phải atomic transaction**; concurrent invalidate có thể gây extra misses, race và nhu cầu stronger synchronization theo yêu cầu bảo mật.
- `Clock` và Caffeine ticker cần phối hợp trong **tests dùng fake time**.
- Không cung cấp bounded total deadline, request throttling, connection pool, HTTP retries, mTLS/DPoP verifier hoặc multi-AS routing.
- `exp` NumericDate nguyên giây hoặc `Instant` là **giả định contract**; fractional seconds/special parsers phải được xử lý riêng.
- Không cache **route/object authorization decision**; mọi request vẫn phải kiểm scope, tenant, owner và sender-binding.
- `cacheKey` không được log raw token, không dùng HMAC key từ một Client-provided header.

**Đừng dùng code này để chứng minh compliance tự động.** Bắt buộc có HTTP AS contract tests, load tests, synthetic revocation tests và security review.

## 23. HMAC cache key: giảm rò token nhưng không cấp quyền

Một implementation minh họa:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TokenCacheKeys {
  private TokenCacheKeys() {}

  public static String hmacKey(
      String rawToken, String trustedNamespace, byte[] hmacSecret) {
    try {
      Mac mac = Mac.getInstance("HmacSHA256");
      mac.init(new SecretKeySpec(hmacSecret, "HmacSHA256"));

      byte[] context = trustedNamespace.getBytes(StandardCharsets.UTF_8);
      byte[] token = rawToken.getBytes(StandardCharsets.UTF_8);

      mac.update(ByteBuffer.allocate(Integer.BYTES)
          .putInt(context.length).array());
      mac.update(context);
      mac.update(ByteBuffer.allocate(Integer.BYTES)
          .putInt(token.length).array());
      mac.update(token);

      return Base64.getUrlEncoder().withoutPadding()
          .encodeToString(mac.doFinal());
    } catch (GeneralSecurityException ex) {
      throw new IllegalStateException("HMAC cache key setup failure", ex);
    }
  }
}
```

Ví dụ trusted namespace:

```text
as=primary-auth;resource=orders-api;policy=v5
```

**Namespace phải được xây từ cấu hình tin cậy** (AS registry, expected audience, policy version), không lấy trực tiếp từ query/header/Host do Client gửi rồi chọn AS tùy ý.

Với caching nhiều AS hoặc multiple resources, **mỗi cache partition** phải có key context/metadata phù hợp. HMAC key cần có entropy tốt, được lưu trong secret manager, có rotate/version plan và không xuất hiện trong traces. Một HMAC digest **không chứng minh token active** và không thay RFC 7662 introspection.

Đây là **mẫu logic**, không phải giải pháp cryptographic key lifecycle đầy đủ. `Mac` mới mỗi call có overhead; benchmark trước khi tối ưu với `ThreadLocal` (có rủi ro key rotation/thread retention) và không dùng insecure global mutable Mac.

## 24. Spring wiring: phân biệt delegate, policy và cache bean

Ví dụ explicit wiring (cần các imports tương ứng theo Spring 6.x):

```java
import java.time.Clock;
import java.util.function.Function;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueTokenCacheConfig {

  @Bean
  OpaqueTokenIntrospector verifiedCachingIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret,
      @Value("${app.security.expected-issuer}") String expectedIssuer,
      @Value("${app.security.expected-audience}") String expectedAudience) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

    // HMAC key là giả định injected từ approved secret manager:
    Function<String, String> keyFactory =
        raw -> trustedTokenCacheKeyFactory(raw); // app-defined

    return new VerifiedCachingIntrospector(
        delegate, keyFactory, Clock.systemUTC(),
        expectedIssuer, expectedAudience);
  }

  // trustedTokenCacheKeyFactory là method app-defined, không phải Spring API.
}
```

**Snippet này là wiring skeleton, không phải class chạy độc lập:** `trustedTokenCacheKeyFactory` phải được triển khai bằng HMAC secret + trusted namespace, inject từ secret manager; mã trên **cố ý không chứa bí mật thực**. `NimbusOpaqueTokenIntrospector` và constructors cần đối chiếu với Spring Security version được dùng; HTTP connect/read/pool/total deadlines phải cấu hình trên HTTP client phù hợp, không dựa vào defaults.

**Không tạo hai `OpaqueTokenIntrospector` beans cạnh tranh** rồi để `SecurityFilterChain` dùng plain delegate. Kiểm chain thực sự gọi wrapper qua test Bearer header và fake/HTTP test AS.

### Đặt cache trước hay sau custom validator?

Mô hình an toàn:

```text
Raw token
  -> trusted token namespace/HMAC
  -> caching wrapper that enforces hard deadline on every hit
     -> AS delegate and resource policy validation on every miss
  -> per-request authorization/sender-binding
```

Nếu có **policy thay đổi nhanh**, cached principal cần mang **policy version** hoặc bị invalidated, không được bỏ qua policy mới vì hit ratio. Không cache một boolean “user may refund any order” dựa trên token vì object ownership/tenant state có thể thay đổi.

## 25. Metrics bằng Micrometer: số storage hits khác valid positive hits

Với **Spring Boot 3.x + Micrometer**:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Trong wrapper, có thể ghi kết quả ở **application boundary**:

```java
// Gợi ý thêm field MeterRegistry (Micrometer) vào wrapper.
// Các counter names và bounded labels là application-specific.

void recordLookup(
    io.micrometer.core.instrument.MeterRegistry registry,
    String outcome) {
  registry.counter(
      "oauth.rs.cache.lookups",
      "resource_server", "orders-api",
      "outcome", outcome)
    .increment();
}

// Gọi đúng một lần cho mỗi eligible logical lookup:
// recordLookup(registry, "positive_valid_hit");
// recordLookup(registry, "negative_hit"); // only if implemented
// recordLookup(registry, "miss");
// recordLookup(registry, "stale_rejected");
```

**Tránh double-count** khi một stale storage hit bị invalidate rồi dẫn đến miss: chọn một `outcome` cho eligible lookup và thêm counter `cache_stale_rejected_total` riêng nếu cần.

Nếu dùng `Caffeine.recordStats()` và `cache.stats()`, Caffeine ghi **storage-level hit/miss/load/eviction**, không biết mọi RS security guard/issuer/audience/expiration policy. Đối chiếu:

| Metric | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `cache.stats().hitRate()` | Caffeine | Lookup hit tại storage-level |
| `oauth_rs_cache_lookups_total{outcome="positive_valid_hit"}` | App wrapper | Entry positive đã qua hard guard |
| `oauth_rs_introspection_http_attempts_total` | HTTP adapter | Mỗi network AS call attempt |
| `oauth_rs_verification_unavailable_total` | Auth outcome | Không xác minh được vì dependency |
| `oauth_rs_token_rejected_total{reason="expired"}` | Security policy | Chặn token expired theo policy |
| `oauth_rs_revocation_staleness_seconds` | Synthetic E2E probe | AS commit→RS last accept, không phải cache hit |

Không đưa **raw token, `sub`, email, raw cache key, session ID hoặc dynamic tenant ID** vào Micrometer tags. Với Prometheus exporter, counter name `oauth.rs.cache.lookups` thường được chuẩn hóa, nhưng **hãy xem metrics thực ở `/actuator/prometheus`**, đừng giả định spelling/`_total` suffix giữa versions.

**Một hit ratio đẹp không tạo ra quyền cho token**; metrics chỉ quan sát hành vi, security validator mới quyết định.

## 26. PromQL: tính positive valid hit ratio với denominator đúng

Giả sử ứng dụng tự instrument counter `oauth_rs_cache_lookups_total` theo một outcome duy nhất cho mỗi eligible lookup, cùng labels `resource_server` và `region`. Các outcomes: `positive_valid_hit`, `negative_hit`, `miss`, `stale_rejected`.

**Mẫu số — tổng cache lookups eligible:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_cache_lookups_total[5m])
)
```

**Tử số — positive hits đã qua hard expiry/policy guard:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_cache_lookups_total{
    outcome="positive_valid_hit"
  }[5m])
)
```

**Tỉ lệ:**

```promql
sum by (resource_server, region) (
  rate(oauth_rs_cache_lookups_total{
    outcome="positive_valid_hit"
  }[5m])
)
/
clamp_min(
  sum by (resource_server, region) (
    rate(oauth_rs_cache_lookups_total[5m])
  ),
  1e-9
)
```

**Ý nghĩa:**

- Không cộng `negative_hit` vào tử số **positive valid hit ratio**.
- `miss` và `stale_rejected` là eligible lookups, nên có trong mẫu số.
- `clamp_min` tránh chia cho zero với series hiện hữu, **không tạo ra missing series**.
- Nếu không có `positive_valid_hit` trong window, tử số có thể không có series và kết quả là **NoData**, không tự trả zero. Trong rule production, cần `or on (...) 0 * denominator` hay cách zero-fill được kiểm thử.
- Nếu numerator/denominator đo **khác instances hoặc khác window**, kết quả không có nghĩa.
- Một counter reset khi pod restart được `rate` xử lý theo mô hình counter, nhưng target mất scrape/series labels thay đổi vẫn cần telemetry health checks.

### Ratio ở L1/L2 không dùng chung denominator

Đo riêng:

```text
L1 positive hit ratio = L1 good hits / L1 eligible lookups
L2 positive hit ratio = L2 good hits / L2 eligible lookups

Combined ratio = (L1 good hits + L2 good hits)
                 / all relevant authentication lookups
```

Mẫu thứ ba chỉ đúng nếu L1/L2 hits **không trùng** và đường cache đều được bao phủ trong cùng tập request. Đừng lấy trung bình hai ratio.

## 27. SLI/SLO: vì sao không nên dùng hit ratio làm SLO duy nhất?

Có thể đặt một **performance objective** nội bộ:

```text
Orders RS, steady-state:
  positive valid hit ratio >= 90% for user API traffic
  RS auth p99 latency <= 150 ms under baseline load
  AS introspection physical calls <= approved capacity budget

Security invariants:
  no expired token accepted
  revoked token not accepted beyond approved SLO
  wrong issuer/audience/tenant/sender binding must be denied
  AS verification unavailable must fail closed
```

Nhưng **hit ratio không nên là SLO user-facing duy nhất**, vì các trường hợp:

1. 99% hit nhưng 1% misses mất 10 giây, user thấy p99 rất xấu.
2. 99% hit nhờ negative caching token giả, user hợp lệ vẫn chậm.
3. 99% hit nhưng cache stale và chấp nhận revoked token quá hạn.
4. 90% hit nhưng AS rất nhanh, p99 API tốt và revoke đúng.

**Tập SLI hữu ích**:

| SLI | Cách đo | Cần phân biệt |
| --- | --- | --- |
| Positive valid hit ratio | App-level bounded counts | Cache hits vs malformed/no-token |
| AS physical request rate | RS HTTP client attempts | Logical loads vs retries |
| Authentication p99 | Histogram của mọi auth attempts | Hits, misses, timeouts |
| Protected API p99 | HTTP server latency | Auth time vs DB/business time |
| Verification unavailable | Failed-to-verify outcomes | AS inactive legitimate khác outage |
| Revocation staleness | Synthetic AS commit→last RS accept | Window/failure model/clock |
| Memory/eviction | Cache storage stats | Size vs hot set/TTL |

**Bảo mật là điều kiện cứng**, không phải một loại “hit ratio SLO” có thể bị burn budget vượt để bù bằng latency. Một cuộc tấn công hoặc bug cho token revoked truy cập API dù đúng một lần sau deadline phải được xử lý theo security severity.

## 28. Eviction, maximum size và hot working set

Caffeine có thể evict entry khi:

- **TTL đã tới**, theo policy.
- Cache vượt **maximumSize**/weight limit.
- Memory pressure hoặc cấu hình invalidation.
- Credential/policy version thay đổi khiến old namespace không còn được truy cập.

```text
Configured cache maximumSize = 50,000 entries
Concurrent distinct active tokens = 300,000
Hot set accessed in last 2 seconds = 80,000

-> Even without revocation, many hot entries cannot fit.
-> Eviction/miss ratio may rise.
```

**Tăng maximumSize** có thể tăng hit nhưng tạo:

- Heap occupancy/GC pause dài.
- Tiềm năng giữ PII/token metadata nhiều hơn.
- Hệ nguy cơ memory exhaustion dưới token-cardinality attack.
- Thời gian warm up và invalidation lớn hơn.

**Không định size từ số users toàn hệ một cách máy móc**. Hãy đo:

```text
distinct synthetic/legitimate token references
active hot set within TTL
value size (principal authorities/metadata)
cache entry overhead
eviction count/rate and causes
GC heap pause, memory bound
throughput under skew and churn
```

Phân biệt **high miss do TTL đúng security policy** với **high miss do cache thiếu RAM**; tăng RAM chỉ giải quyết nhóm thứ hai.

## 29. Cost model: tính AS savings cùng chi phí CPU/RAM của cache

Một mô hình sơ bộ:

\[
\text{Net saving}
\approx
\text{avoided AS cost}
-
\text{cache maintenance cost}
-
\text{observability/network/secret-ops cost}.
\]

Ví dụ:

```text
Eligible API lookups:          10,000/s
Positive valid hit ratio:         95%
AS calls without cache:       10,000/s
AS calls with simple cache:      500/s
AS calls avoided:              9,500/s
```

Nhưng:

- Local cache tạo memory/GC cost trên mỗi pod.
- HMAC cache key có CPU overhead; benchmark trước khi áp global optimization.
- L2 Redis có network latency và chi phí vận hành; đôi khi **L1-only** đơn giản và đủ.
- AS introspection QPS có thể có fixed capacity cost (DB connection, TLS, rate limiting).
- Một production incident do stale revoke token có security cost lớn hơn tiết kiệm CPU bình thường.

**Không dùng cost đơn thuần để chọn `TTL=1 giờ` nếu revocation budget là 5 giây**. Cần áp điều kiện cứng, sau đó tối ưu trong feasible design space.

### Khi không cache có thể tốt hơn

Một endpoint chuyển tiền rất nhạy cảm, yêu cầu trạng thái grant gần thời gian thực, có thể **bỏ positive cache** hoặc kiểm lại authoritative state trước commit. Khi AS có đủ capacity và network nhanh, lựa chọn đó có thể cân bằng tốt hơn. Không tồn tại một hit ratio lý tưởng cho mọi operation.

## 30. Thiết kế benchmark: workload phải có tính chất token thật

Benchmarks cần **mô tả cả traffic distribution lẫn token lifecycle**:

| Workload | Tác động tới hit ratio | Tại sao phải test |
| --- | --- | --- |
| Cùng 1 token gửi 100.000 lần | Gần 100% sau warm-up | Trần hiệu năng phi thực tế |
| 10.000 active tokens lặp lại kiểu Zipf | Phụ thuộc hot set và TTL | Giống nhiều API user flows hơn |
| Token churn nhanh (refresh/rotate) | Giảm hit ratio | Mobile/BFF token manager thay token |
| Nhiều token chỉ dùng 1 lần | Gần 0% | Batch/API clients hoặc adversarial |
| 20% invalid repeated token | Negative cache có thể tăng raw hit | Kiểm mẫu số và security metrics |
| Một số token revoked trước `exp` | Buộc invalidate/recheck | Đo security staleness |
| Burst traffic sau pod scale-up | Cache cold, AS load spike | Capacity headroom |
| Cache flush trên nhiều pods | Miss storm | Sự cố cold restart |
| AS p99 tăng/timeout | Hits bảo vệ phần traffic nhưng miss chậm | Kiểm degrade mode |

**Benchmark chỉ một token lặp liên tục** tạo 99,99% hit giả tạo và bỏ qua source of misses lớn nhất: user token churn và distribution hot/cold.

### Tập biến cần ghi

```text
System parameters:
  pods, CPU/memory, cache maximum size/TTL
  AS instances, DB pool, HTTP connection pool
  RS→AS network latency + timeouts
  positive/negative cache strategy
  token issuer/audience/security policy versions

Workload parameters:
  API request RPS
  number of distinct tokens
  per-token request frequency distribution
  token expiry distribution
  refresh/rotation rate
  revoke rate and event propagation
  invalid/sender-binding failure rate

Output:
  app-level positive hit ratio, miss ratio
  physical AS calls/s and retries
  auth/API latency distributions and errors
  CPU/heap/GC, DB pool utilization
  revocation staleness and expiry guard violations
```

**Tách test hiệu năng và security conformance**, nhưng trong performance test phải giữ validators bật. Không được tắt issuer/audience/expiry/sender-binding chỉ để benchmark throughput cao hơn.

## 31. Unit test Spring cache: hit, miss và expiry boundary

Một test hữu ích phải chứng minh **một Bearer token hợp lệ lặp lại không gọi AS mỗi lần**, nhưng một token đã tới `exp` bị từ chối **dù storage cache chưa evict**.

### Fake clock thay `Thread.sleep`

Ví dụ Java 17:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
  private final AtomicReference<Instant> time;
  private final ZoneId zone;

  AdjustableClock(Instant startingAt) {
    this(new AtomicReference<>(startingAt), ZoneOffset.UTC);
  }

  private AdjustableClock(AtomicReference<Instant> time, ZoneId zone) {
    this.time = time;
    this.zone = zone;
  }

  void advance(Duration duration) {
    time.updateAndGet(now -> now.plus(duration));
  }

  @Override public ZoneId getZone() { return zone; }
  @Override public Clock withZone(ZoneId other) {
    return new AdjustableClock(time, other);
  }
  @Override public Instant instant() { return time.get(); }
}
```

### JUnit kiểm hit lần hai không load AS thêm

Mẫu unit tests sử dụng `VerifiedCachingIntrospector` ở mục 22:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class VerifiedCachingIntrospectorTest {
  private static final Instant T0 =
      Instant.parse("2030-01-01T12:00:00Z");
  private static final String ISS = "https://auth.example.test";
  private static final String AUD = "https://orders.example.test";

  @Test
  void secondLookupHitsPositiveCache() {
    AdjustableClock clock = new AdjustableClock(T0);
    AtomicInteger asCalls = new AtomicInteger();
    OpaqueTokenIntrospector fakeAS = token -> {
      asCalls.incrementAndGet();
      return principal(T0.plusSeconds(60));
    };

    var cache = new VerifiedCachingIntrospector(
        fakeAS, raw -> "synthetic-HMAC-key-" + raw,
        clock, ISS, AUD);

    assertEquals("test-user", cache.introspect("T1").getName());
    assertEquals("test-user", cache.introspect("T1").getName());
    assertEquals(1, asCalls.get());
  }

  @Test
  void localExpGuardRejectsEvenIfCaffeineEntryStillExists() {
    AdjustableClock clock = new AdjustableClock(T0);
    AtomicInteger asCalls = new AtomicInteger();
    OpaqueTokenIntrospector fakeAS = token -> {
      asCalls.incrementAndGet();
      return principal(T0.plusSeconds(1));
    };
    var cache = new VerifiedCachingIntrospector(
        fakeAS, raw -> "synthetic-HMAC-key-" + raw,
        clock, ISS, AUD);

    cache.introspect("T2");
    clock.advance(Duration.ofSeconds(1));
    assertThrows(BadOpaqueTokenException.class,
        () -> cache.introspect("T2"));
    assertTrue(asCalls.get() >= 1);
  }

  @Test
  void failuresAreNotCachedAsPositive() {
    AdjustableClock clock = new AdjustableClock(T0);
    AtomicInteger asCalls = new AtomicInteger();
    OpaqueTokenIntrospector downAS = token -> {
      asCalls.incrementAndGet();
      throw new IllegalStateException("Synthetic AS unavailable");
    };
    var cache = new VerifiedCachingIntrospector(
        downAS, raw -> "synthetic-HMAC-key-" + raw,
        clock, ISS, AUD);

    assertThrows(IllegalStateException.class,
        () -> cache.introspect("T3"));
    assertThrows(IllegalStateException.class,
        () -> cache.introspect("T3"));
    assertEquals(2, asCalls.get());
  }

  private static DefaultOAuth2AuthenticatedPrincipal principal(
      Instant expiresAt) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "test-user",
        Map.of("iss", ISS, "aud", List.of(AUD), "exp", expiresAt),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
  }
}
```

**Quan trọng:**

- Cache key lambda `"synthetic-HMAC-key-" + raw` **chỉ dành cho test**: nó **không phải HMAC**, không áp dụng production.
- `AdjustableClock` thay đổi **application time**; Caffeine mặc định dùng **ticker hệ thống**. Unit test trên vẫn chặn token expired nhờ hard `exp` guard, **không kiểm eviction timer của Caffeine**. Để kiểm eviction chính xác, inject Caffeine `Ticker` có thể điều khiển hoặc dùng fake ticker.
- Token `exp` được cố định trong fake AS, không tạo lại `now+60s` tại mỗi AS call để che expiry bug.
- Test AS outage dùng exception giả để minh họa **không cache một kết quả positive**, không phải mapping HTTP 503 production.
- `@Test` chỉ kiểm wrapper; không chứng minh Spring Bearer filter đi qua bean đúng hay AS HTTP thực.

## 32. Integration test: Bearer header, introspector và AS HTTP stub

Muốn biết caching wrapper **được Spring sử dụng thật**, cần test Servlet filter chain, không chỉ gọi `cache.introspect("T1")` trực tiếp.

```mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc integration test
    participant F as BearerTokenAuthenticationFilter
    participant C as Caching introspector
    participant A as Stub AS RFC7662
    participant S as Protected controller/service
    T->>F: GET /api/orders/42 + Bearer T1
    F->>C: introspect(T1)
    C->>A: Cache miss: POST /introspect
    A-->>C: HTTP 200 active=true + trusted metadata
    C-->>F: Validated principal
    F->>S: Route/object permission checks
    S-->>T: 200
    T->>F: GET /api/orders/42 + Bearer T1 again
    F->>C: introspect(T1)
    Note over C: Valid positive hit
    C-->>F: Cached principal, no AS call
    F->>S: Authorization checked again
    S-->>T: 200
```

**Test recipe:**

1. Chạy `@SpringBootTest + @AutoConfigureMockMvc` với **filters enabled**.
2. Cấp test-only AS URL đến `NimbusOpaqueTokenIntrospector` thật, dùng WireMock/MockWebServer.
3. Stub `POST /introspect` trả `active:true`, đúng `iss/aud/scope/exp`.
4. Gửi hai `GET` với cùng `Authorization: Bearer synthetic-T1`.
5. Assert **hai protected operations** có authentication/authorization đúng.
6. Assert **một AS HTTP call** nếu cache valid hit lần hai; API không bypass bearer filter.
7. Gửi Bearer token khác `T2` và assert **AS lookup riêng**.
8. Advance fake time hoặc ticker, assert hard expiry/revalidation.
9. AS trả `active:false` cho Trevoked, assert **401 Bearer `invalid_token`** và controller không chạy.
10. AS timeout, assert **fail closed** và đúng error mapping policy; không tự coi expired.

```java
// HTTP-level test skeleton (not a complete compilable test class).
// SpringBootTest, MockMvc, stub AS and expected controller must be set up.
mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer synthetic-T1"))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer synthetic-T1"))
    .andExpect(status().isOk());

// Verify stub AS received exactly ONE /introspect call for T1.
// Verify caching introspector app metric recorded 1 positive_valid_hit.
```

**`opaqueToken()` Spring Security Test post-processor có thể bỏ qua introspection network và cache**, nên **không dùng nó để khẳng định HTTP caching hoạt động**. Nó phù hợp riêng cho authorization test.

**Nếu có hai SecurityFilterChain**, bảo đảm route match chain đúng. Một fake principal/route `permitAll` có thể tạo 200 trong test dù Caffeine bean hoàn toàn không được dùng.

## 33. Fault injection: AS outage, invalid token và lỗi credential của RS

Cache có thể bảo vệ một phần traffic trong AS outage, nhưng **không được cấp quyền khi entry đã expired hoặc chưa được xác minh**.

| AS/RS tình huống | Cache state | Security expectation | Metric |
| --- | --- | --- | --- |
| AS khỏe, token active | Miss | AS active:true, cache theo TTL | `miss` rồi `load_success` |
| AS khỏe, token inactive | Miss | Không cấp principal | `inactive_rejected` |
| AS khỏe, token còn hạn | Valid hit | Không AS call; scope/object vẫn kiểm | `positive_valid_hit` |
| AS timeout | Miss | **Fail closed** | `load_failure_timeout` |
| AS timeout | Valid positive hit trong TTL/budget | Có thể dùng snapshot theo policy | `positive_valid_hit`, AS outage alert riêng |
| AS timeout | Expired positive entry | **Không dùng stale-if-error vô hạn** | `stale_rejected` + availability error |
| AS HTTP 401 do RS caller secret sai | Miss | Không suy token expired | `caller_rejected` |
| AS HTTP 429 | Miss | Bounded backoff/circuit/bulkhead; không fail-open | `rate_limited` |
| AS HTTP 5xx | Miss | Không tạo active hoặc negative state | `server_error` |
| AS trả HTTP 200 thiếu `active` | Miss | Contract error, không trust | `invalid_response` |
| AS trả active:true nhưng `exp` đã qua | Miss | Reject | `expired_rejected` |
| AS trả active:true, wrong `aud` | Miss | Reject | `audience_rejected` |

**Tính hit ratio cao trong AS outage có thể che số requests bắt buộc xác minh mới không phục vụ được.** Đặt **verification_unavailable rate**, **RS API 5xx/latency**, AS 429/timeout và cache hit ratio cạnh nhau.

**Không tự chuyển AS timeout thành `BadOpaqueTokenException("Expired")`** vì nó khiến Client refresh liên tục, tạo AS token endpoint storm. Nếu muốn HTTP 503 cho authentication dependency error, cần **typed error mapping và integration test**, không giả định Spring mặc định luôn map đúng status.

## 34. Đa pod, đa vùng và consistency: hit ratio là số cục bộ

Giả sử:

```text
Region A:
  orders pod 1: 99% valid hit
  orders pod 2: 97% valid hit
  AS primary state: fresh

Region B:
  orders pod 3: 94% valid hit
  AS replica state: 4 seconds behind revoke
  positive cache TTL: 2 seconds
```

Region B có thể **hit ratio tốt** nhưng nhận một token đã revoke ở AS primary quá lâu. Không thể giải quyết chỉ bằng tăng/decrease ratio target.

**Cần kiểm:**

- AS replica freshness/lag và strong consistency cho các operations cần revoke gấp.
- AS failover sang replica chưa bắt kịp.
- Cache key isolation theo trusted issuer/resource/policy.
- `active:true` snapshot từ stale AS replica được cache thêm TTL.
- Outbox/invalidation event bị trễ, mất, duplicate, out-of-order.
- Late introspection `active:true` response tới sau invalidation (revoke-vs-load race).
- Mỗi pod cold-cache sau auto-scale và capacity AS trong region failover.
- HTTP retries/bulkhead per AS region, tránh cascading failure.

```mermaid
sequenceDiagram
    autonumber
    participant R as RS pod B loader
    participant A as AS replica B
    participant P as Primary token store
    participant E as Invalidation events
    R->>A: Introspect T before revoke
    A-->>R: Delayed active:true old snapshot
    P->>P: Commit revoke T
    P->>E: Publish revoke event
    E-->>R: Invalidate T / set tombstone
    Note over R: Old response may arrive after invalidation
    R->>R: Avoid resurrecting stale positive cache entry
```

**Generation/fencing/tombstone** là kỹ thuật có thể chống late loader nếu AS–RS có version/invalidation protocol đáng tin. **Chúng không phải fields bắt buộc của RFC 7662**. Nếu hệ chỉ có TTL, chấp nhận bound staleness tương ứng và đo thực, không tuyên bố immediate revoke.

## 35. Sender-constrained tokens: cache metadata, không cache proof verification

Opaque access token có thể gắn với bên gửi:

- **DPoP (RFC 9449)**: `cnf.jkt` gắn token với public-key thumbprint; mỗi request có DPoP proof ký đúng với `htm`, `htu`, `ath`, `jti`, `iat`, nonce nếu áp dụng.
- **mTLS-bound access token (RFC 8705)**: `cnf["x5t#S256"]` gắn token với authenticated certificate trên Client→RS TLS connection.

Cache positive introspection có thể giữ **trusted metadata `cnf`**, nhưng không thể mặc định cache “proof hợp lệ” cho mọi requests.

| Token cache | Request proof | Quyết định |
| --- | --- | --- |
| Valid positive hit, token chưa expired | DPoP proof hiện tại đúng | Có thể tiếp tục scope/object authorization |
| Valid positive hit | DPoP proof thiếu/sai signature/`ath` | **Deny** |
| Valid positive hit | DPoP `jti` replay | **Deny** trong replay window |
| Valid positive hit | mTLS peer certificate không khớp | **Deny** |
| Token bị revoke, cache còn positive trong budget | Sender proof đúng | Cần tôn trọng revoke SLO và risk policy; proof không làm token active |
| Token expired hoặc AS `active:false` | Proof/cert đúng | **Deny** |

**Không đạt hit ratio cao bằng cách bỏ DPoP/mTLS verifier trên cache hit.** Cần test real proof/request path, và không dùng Spring `opaqueToken()` fake principal một mình để chứng minh sender binding.

Một `cache hit` chỉ có nghĩa **không cần introspection HTTP lại trong window được duyệt**; chữ ký DPoP, nonce/replay cache, TLS peer cert và per-request `htm/htu/ath` checks vẫn có chi phí riêng. Vì vậy **HTTP authentication total latency** có thể lớn hơn pure cache lookup latency đáng kể.

## 36. Dashboard và alert: đo hiệu năng mà không bỏ sót an ninh

Một dashboard tối thiểu nên đặt **các tín hiệu cạnh nhau**, không tách hit ratio khỏi AS:

| Panel | Metric gợi ý | Hướng đọc |
| --- | --- | --- |
| Positive valid hit % | `positive_valid_hit / eligible_lookups` | Tính hiệu quả cache theo app |
| Negative hit % | `negative_hit / eligible_lookups` | Lượng invalid repeated token được chặn |
| Miss/s, coalesced waits/s | Count/rate | AS load demand vs duplicate loads |
| AS physical calls/s, retries/s | HTTP adapter | Capacity AS thực |
| RS authentication p95/p99 | Histogram | Chi phí user chịu |
| AS introspection p95/p99, timeout | HTTP client | Tail latency và outage |
| Caffeine eviction, size, heap/GC | Cache/JVM | Memory pressure |
| Invalid/expired/audience rejects | Security policy counters | Không lẫn lỗi token với cache |
| Revocation commit→last accept | Synthetic probe | **Security staleness SLO** |
| AS replica lag/event consumer lag | AS/events | Nguy cơ stale positive |
| Missing scrape/metric series | Telemetry health | Tránh “NoData là healthy” |

### Một alert cho sụt hit ratio (tên metric tự thiết kế)

Ví dụ warning khi positive hit ratio dưới 80% **và có ít nhất 1.000 eligible lookups trong 10 phút**:

```promql
(
  sum by (resource_server, region) (
    rate(oauth_rs_cache_lookups_total{
      outcome="positive_valid_hit"
    }[10m])
  )
  /
  clamp_min(
    sum by (resource_server, region) (
      rate(oauth_rs_cache_lookups_total[10m])
    ),
    1e-9
  )
) < 0.80
and on (resource_server, region)
(
  sum by (resource_server, region) (
    increase(oauth_rs_cache_lookups_total[10m])
  ) >= 1000
)
```

**Không page trực tiếp mọi lần `H<80\%`.** Đó có thể là cold start hợp lệ, một đợt token churn hoặc một route có use pattern ít cacheable. Correlate với **AS QPS, AS errors, RS p99** để xác định user impact.

**An ninh:** Các alert **revoked-token accepted**, `exp` bypass hoặc wrong audience accepted có thể ở severity critical ngay cả khi hit ratio và latency rất tốt.

**Chú ý PromQL:** numerator `positive_valid_hit` có thể không tồn tại trong một window, khiến kết quả rỗng; cần zero-fill/test missing-series rules riêng. `for` duration, traffic threshold và page routing phải được hiệu chỉnh bằng lịch sử real workload.

### Cache thrash alert

Một cache bị thrash có thể có:

```text
positive hit falls 95% -> 42%
evictions jump 10x
AS QPS jumps 9x
JVM heap not exhausted, but hot set > maximumSize
```

Đây là vấn đề **working set/cache capacity**. Nếu miss tăng mà eviction không tăng, nguyên nhân có thể **TTL đúng security policy hoặc Client token churn**, đừng chỉ tăng maximumSize.

## 37. Case study: hit ratio 99% nhưng token revoked vẫn được dùng

### 37.1. Kiến trúc và security contract

Một hệ thống SaaS giả định:

```text
AS primary:          Region A (authoritative token state)
AS read replica:     Region B (eventually consistent)
RS:                  8 orders-api pods in two regions
L1 positive TTL:     max 3 seconds
L2 cache:            none
AS revocation SLO:   max 5 seconds commit -> final new auth acceptance
OAuth token type:    opaque bearer reference
RS admission:        Spring Security opaque introspection
```

Dashboard:

```text
global L1 positive hit: 99.1%
AS physical introspection QPS: 180/s
RS authentication p95: 2 ms
AS replica Region B lag: 7.0 s
revocation synthetic canary last-accept: 9.2 s
```

**Mọi performance indicator nhìn tốt ngoại trừ revocation SLO**. Một token T1 bị revoke ở AS primary tại `t0`, nhưng AS Region B còn trả `active:true` từ replica stale. RS Region B lấy snapshot ấy và cache thêm 3 giây. Một request sau `t0+5s` có thể vẫn được chấp nhận.

### 37.2. Vì sao tăng hit ratio làm tình hình tệ hơn?

Một đề xuất sai trong incident:

```text
Current: 3 seconds positive TTL, 99.1% hit
Proposal: increase TTL to 60 seconds to reduce AS QPS
```

Điều này có thể giảm miss và QPS, nhưng **mở rộng cửa sổ cache positive stale** vượt xa yêu cầu revoke. Nếu dùng `expireAfterAccess`, requests liên tục còn có thể gia hạn entry vô tình không giới hạn theo hoạt động.

**Không được giải quyết security incident bằng cách tăng hit ratio.**

### 37.3. Quy trình phát hiện và sửa

1. Dùng **synthetic T1 đủ audience/scope/owner**, verify RS chấp nhận trước revoke.
2. Revoke T1 tại AS primary và lấy **authoritative commit timestamp**.
3. Probe trực tiếp từng RS pod/region, không chỉ qua load balancer.
4. AS Region B introspection từ authorized caller có trả stale `active:true` không?
5. Đo AS replica lag và RS cache remaining TTL tại mỗi probe.
6. Kiểm có in-flight introspection response cũ đến **sau invalidation** không.
7. Nếu cần SLO 5s, sửa **consistency/read path/fencing/invalidation/TTL** theo security design, không chỉ giảm AS requests.
8. Thêm regression test **AS commit→last RS accept** trên multi-region.
9. Vẫn kiểm RS p99, AS capacity và token U unrelated không bị chặn sai.
10. Không ghi raw token vào traces/case ticket; dùng fixture IDs và request correlation IDs.

### 37.4. Kết quả cần báo cáo

```text
Before:
  positive hit       99.1%
  AS calls           180/s
  observed revoke lag 9.2s (SLO 5s FAIL)

After (illustrative):
  positive hit       96.5%
  AS calls           620/s
  observed revoke lag 2.8s (SLO 5s PASS)
  RS p99 within approved latency SLO
```

**Hit ratio giảm** nhưng hệ **an toàn hơn** và AS vẫn ở mức capacity được thiết kế. Đây có thể là kết quả tối ưu đúng nếu user-facing latency, cost và security SLO đều đạt.

**Kết luận case study:** Báo cáo performance của opaque introspection cache luôn phải có **AS QPS/latency, security staleness và explicit assumptions**, không chỉ `cache hit percentage`.

## 38. Ma trận 72 tình huống kiểm thử cache hit ratio và an toàn token

Ma trận bên dưới kết hợp **performance measurement**, **correctness**, **security policy** và **fault tolerance**. Có thể chia thành unit, Spring integration, AS HTTP contract, load/chaos và multi-region tests. Không phải mọi kịch bản đều áp dụng cho hệ chỉ có một AS/RS.

| ID | Tình huống | Kỳ vọng/điểm cần đo |
| --- | --- | --- |
| H01 | Một token active lần đầu | Cache miss, một AS load leader |
| H02 | Token active lặp lại trong TTL | Positive valid hit, không AS call thêm |
| H03 | Hai tokens khác nhau cùng subject | Cache key tách riêng, không nhầm scope/expiry |
| H04 | Hai tokens cùng Client khác audience | Không trộn RS resource metadata |
| H05 | Token raw khác case | Không normalize thành cùng token |
| H06 | No Bearer header | Không tăng eligible cache lookup |
| H07 | Bearer malformed | Resolver reject trước introspector theo policy |
| H08 | Protected API vs public ping | Denominator đúng phạm vi |
| H09 | L1 positive hit | Không tạo L2/AS call |
| H10 | L1 miss, L2 hit | L2 hit đo trên L1-miss denominator |
| H11 | L1 miss, L2 miss | AS call đúng một leader theo topology |
| H12 | Global hit across pods | Weighted hits/lookups, không average percentages |
| H13 | Negative cache hit | Không cộng vào positive valid hit |
| H14 | Stale storage hit bị exp guard từ chối | Không đếm là valid hit |
| H15 | Cached entry bị revoke event xóa | Invalidation và subsequent miss |
| H16 | Cache entry TTL 2s, token còn hạn 60s | Miss mới khi TTL tới |
| H17 | Cache TTL 30s, `exp` còn 3s | Không accept sau `exp` |
| H18 | `now==exp` | Token expired theo policy không leeway |
| H19 | AS trả `exp` dạng Unix seconds | Parse đúng, không nhầm milliseconds |
| H20 | AS trả `exp` kiểu unsupported | Fail closed theo AS–RS contract |
| H21 | AS thiếu `exp` khi contract bắt buộc | Không tạo positive cache |
| H22 | AS thiếu `aud`/`iss` khi contract bắt buộc | Không chấp nhận principal |
| H23 | AS `active:false` HTTP 200 | Invalid token, không cache active |
| H24 | AS `active:true` đúng claims | Có thể authenticate rồi authorize |
| H25 | AS `active:true` sai audience | Reject, không cache positive |
| H26 | AS `active:true` sai issuer | Reject, không trust wrong AS |
| H27 | Token active nhưng thiếu `orders.read` | Route 403, không gọi là cache miss |
| H28 | Token active đúng scope nhưng sai owner | Object-level deny, không cache quyết định sai |
| H29 | Tenant mismatch với token active | Deny tenant policy, vẫn đo hit đúng tầng |
| H30 | Token state revoked trước `exp` | Không accept vượt revocation budget |
| H31 | AS replica lag sau revoke | End-to-end security SLO test |
| H32 | Cache event duplicate | Idempotent, không resurrect positive |
| H33 | Cache event out-of-order | Version/tombstone không lùi |
| H34 | In-flight active response đến sau revoke invalidation | Không stale reinsert vượt contract |
| H35 | RS pod mới scale lên | Cold-cache miss spike, AS capacity không quá tải |
| H36 | Cả cụm cache flush | Bounded miss storm, AS giữ throughput policy |
| H37 | Maximum size nhỏ hơn hot set | Eviction/ratio giảm có giải thích |
| H38 | Tăng max size rất lớn | Kiểm heap/GC, không OOM |
| H39 | Hot token Zipf distribution | H và p99 phản ánh workload thật |
| H40 | One-time-use tokens | Không giả kỳ vọng hit cao |
| H41 | Refresh token rotation tăng churn | Hit có thể giảm, AS QPS tăng |
| H42 | 1.000 invalid repeated tokens | Negative hit tách khỏi positive KPI |
| H43 | AS HTTP 429 | Miss load failure, bounded retries |
| H44 | AS HTTP 5xx | Fail closed, không cache active/inactive giả |
| H45 | AS HTTP 401 do RS caller secret | Không coi user token expired |
| H46 | AS TLS handshake/certificate error | Không fallback HTTP, fail closed |
| H47 | AS read timeout | No new principal, classify unavailable |
| H48 | AS sends slow-drip response | Total deadline test, không chờ vô hạn |
| H49 | Cache expired + AS outage | Không `stale-if-error` ngoài security contract |
| H50 | Cache valid positive + AS outage | Dùng trong TTL/budget nếu policy cho phép |
| H51 | AS 200 malformed JSON | Contract error, không active |
| H52 | AS 200 thiếu `active` | Contract error, không assume true |
| H53 | AS 200 `"active":"true"` string | Reject wrong boolean type |
| H54 | 100 đồng thời miss cùng token | Coalescing, một leader AS load/pod |
| H55 | 100 đồng thời miss 100 tokens | Bounded concurrency/bulkhead, không global lock |
| H56 | AS timeout khi 199 waiters chờ | All fail closed theo deadlines |
| H57 | Retry mỗi miss quá nhiều | Detect AS physical QPS amplification |
| H58 | Cache hit service p99 < miss p99 | Histogram đo riêng hit/miss |
| H59 | 99% hit và AS miss latency 2s | p99 user-visible không được giả tốt |
| H60 | Histogram bỏ timeout samples | Error-rate chart phát hiện blind spot |
| H61 | Caffeine `hitRate()` khác app positive hit ratio | Hiển thị/giải thích cả hai |
| H62 | Traffic floor dưới ngưỡng | Không page ratio-only alert nhiễu |
| H63 | No positive hit series trong Prometheus | NoData/zero-fill test |
| H64 | Prometheus pod restart counter reset | `rate`/aggregation vẫn hợp lý |
| H65 | L1 70%, L2 80% conditional | Combined savings ≈94% theo giả định |
| H66 | Raw token/HMAC key xuất hiện trong logs | Test privacy/security FAIL |
| H67 | Cache key theo raw `sub` | Test phát hiện token-confusion |
| H68 | HMAC key rotation | New namespace không dùng old cached principal sai policy |
| H69 | DPoP token cache positive nhưng proof sai | Deny per request, không bypass |
| H70 | mTLS-bound token cached nhưng cert sai | Deny per request |
| H71 | AS token revoke, unrelated token U active | U vẫn dùng được, loại false-positive outage |
| H72 | Cache hit cao nhưng revoked T accepted quá deadline | **Critical security FAIL** bất kể KPI |

### Phân loại test theo tầng

- **Unit:** H01–H04, H13–H25, H54, H61, H65. Test `Clock`/fake ticker, key function, status counters, expiry boundary.
- **Spring HTTP filter integration:** H05–H08, H26–H29, H43–H53, H69–H70. Dùng Bearer header thật, fake/HTTP AS stub, assert `WWW-Authenticate`.
- **Load/benchmark:** H09–H12, H35–H42, H54–H60, H62–H64. Đo AS physical calls và p99 song song hit ratio.
- **Security/distributed:** H30–H34, H49–H50, H66–H72. Test revoke AS authoritative state, multi-pod/region, event race, fail closed.

**Phân loại là gợi ý, không loại trừ:** một scenario có thể cần hai tầng. Chẳng hạn H30 không được chứng minh chỉ bằng fake `BadOpaqueTokenException`; phải có AS revocation integration và RS protected API nhận T sau commit.

### Release gate tối thiểu

Đối với một Resource Server chỉ có **L1 local positive cache** và không có event bus/mTLS:

```text
Correctness: H01-H08, H13-H30
Availability: H35-H36, H43-H53, H54-H60
Metrics: H61-H64, H66-H68
Security: H30-H31, H49-H50, H67, H71-H72
Not applicable: L2, event bus, DPoP/mTLS unless deployed
```

Trong báo cáo, ghi rõ **test nào là simulated, test nào có AS thật**, version Spring/Caffeine và scope topology. Không ghi “revoke guarantee verified globally” từ một request qua đúng một pod.

## 39. Checklist production, runbook và 40 anti-pattern về cache hit ratio

### 39.1. Checklist trước khi bật cache introspection

| Câu hỏi | Bằng chứng PASS |
| --- | --- |
| Scope của eligible cache lookup rõ? | Data contract, counters mutually exclusive |
| Positive/negative/stale hits được tách? | App-level metric test |
| AS physical attempts tách logical verifications? | HTTP client instrument + load test |
| L1/L2 denominators và global ratio đúng? | Weighted aggregation test |
| `active:false` theo RFC 7662 không tạo principal? | HTTP AS contract test |
| Missing/malformed `active` không được accept? | AS stub negative tests |
| Issuer/audience/expiry checks có hiệu lực trên cache miss? | Trusted AS metadata policy tests |
| Hard `exp` guard chạy trên **mọi positive hit**? | `Clock.fixed` boundary tests |
| Positive TTL không vượt revoke staleness budget? | Security policy review |
| AS replica/region có bound freshness phù hợp? | Multi-region revoke probe |
| Cache key không theo `sub`/`client_id`? | Token-confusion test |
| HMAC key/namespace từ trust config? | Secret manager/IAM/config review |
| Raw token không xuất hiện trong storage key/logs? | Synthetic dump/log scan |
| Cached principal không tự bypass scope/tenant/object? | Per-request route/business tests |
| DPoP/mTLS per-request proof vẫn được kiểm? | Sender-bound negative tests nếu dùng |
| Caffeine TTL là expire-after-write hoặc hard cap? | Repeated hit không kéo dài deadline |
| Concurrency single-flight được kiểm? | Deterministic parallel test |
| AS total HTTP timeout/retries bounded? | Fault injection slow-drip/pool tests |
| AS 401 caller, timeout, 5xx không cache thành `active:false`? | Dependency error classification tests |
| Cache expired + AS outage fail closed? | Integration test + no side effects |
| Negative cache nếu có, TTL/consistency được review? | Newly issued token visibility tests |
| L1 eviction/maximum size có load baseline? | Hot set/heap/GC benchmark |
| Cold start/full flush có capacity headroom AS? | Rolling deploy/chaos test |
| RS p95/p99 tốt với realistic miss distribution? | Load test histograms |
| AS p99 và failures cùng xuất dashboard? | RS/AS telemetry correlation |
| Ratio PromQL không dùng average per pod %? | Prometheus rule unit tests |
| Low traffic/NoData có handling? | Missing-series alert tests |
| Cache invalidation race được kiểm nếu có events? | Barrier + stale-loader test |
| Revoke commit→last RS accept đo end-to-end? | Synthetic E2E test |
| Các SLO latency/availability/security đều có owner? | Security + SRE signoff |
| Rollback/disable cache vẫn an toàn? | Bypass prevention and AS capacity plan |

**Đừng ký duyệt cache chỉ vì `cache.stats().hitRate() > 95%`.** Bằng chứng cần bao gồm **token-state correctness**, issuer/audience/scope và revocation controls.

### 39.2. Runbook: hit ratio giảm và AS QPS tăng

**Bước 1 — xác minh phạm vi:**

1. Chọn **cùng cửa sổ và cùng scope** cho positive valid hits, eligible lookups, AS physical calls.
2. Kiểm metric taxonomy có thay đổi tên outcomes/labels sau deploy không.
3. So H theo **per-pod, per-region**, không chỉ global weighted H.
4. Kiểm RS authentication p99 và AS 5xx/timeout, xác định user impact.
5. Phân loại tăng misses: **cold start**, **token churn**, **maximumSize/eviction**, **TTL/exp**, **cache key/policy version**, **AS error**.

**Bước 2 — kiểm tải đột biến:**

6. Kiểm autoscaling/rolling deploy, số pods mới và cache warm state.
7. Kiểm `maximumSize`, eviction, heap/GC và cardinality hot token set.
8. Kiểm `single-flight`/coalescing; phân biệt loads leader và waits.
9. Kiểm retry/backoff, AS HTTP connection pool và request deadlines.
10. Kiểm có token rotation/mass revoke hoặc Client refresh storm không.

**Bước 3 — sửa an toàn:**

11. Không tăng TTL vượt `exp`/revoke budget để đẩy số hit lên.
12. Nếu cold-start AS overloaded, có thể rollout chậm hơn, throttle/bulkhead, bảo vệ AS với capacity headroom.
13. Nếu cache nhỏ hơn hot set, đo memory/GC trước khi tăng `maximumSize`; không làm JVM OOM.
14. Nếu phần lớn traffic là one-time tokens, chấp nhận H thấp và tối ưu AS capacity/latency.
15. Nếu AS outage, fail closed trên misses; không dùng stale positive vô hạn.

**Bước 4 — xác minh:**

16. H trở lại mức giải thích được theo workload, không cần đúng một con số cố định.
17. AS calls/s/retries giảm và p95/p99/API error-rate đạt SLO.
18. Synthetic expired/revoked tokens bị chặn đúng hard deadline/revocation SLO.
19. Token U active, đúng issuer/aud/scope vẫn truy cập được; tránh fake PASS do AS outage.
20. Ghi root cause, load test scenario, regression, owner, rollout guardrails.

### 39.3. Runbook: hit ratio cao nhưng revocation test FAIL

**Ưu tiên security incident**:

1. Xác nhận AS authoritative state đã revoke T, mốc commit và phạm vi grant.
2. Kiểm request mới sau commit và last acceptance trên từng RS pod/region.
3. Kiểm `expireAfterAccess`, TTL, `exp` guard, AS replica lag, event consumer lag.
4. Kiểm stale loader sau invalidation, cache generation/tombstone nếu architecture có.
5. Nếu cần, giảm TTL hoặc disable positive caching theo kế hoạch đã review và bảo đảm AS capacity; không fail-open.
6. Sửa read consistency/invalidation, không chỉ tăng hit KPI.
7. Test lại AS state, protected API 401, no side effects, unrelated token U valid.
8. Không paste raw Bearer token/RS secret vào incident tickets/alerts.

### 39.4. Những anti-pattern thường gặp

1. **“Càng gần 100% hit càng an toàn.”** Sai: security không đo bằng hit.
2. **“Hit ratio cao nghĩa AS không cần HA.”** Sai: cold misses/retries/outages vẫn tồn tại.
3. **“Caffeine hit luôn là principal usable.”** Sai: token có thể expired/policy changed.
4. **“Negative cache hit cũng là valid-user cache hit.”** Sai mẫu số/tử số.
5. **“Một token giả bị gửi lặp có thể tăng hit KPI và chứng minh healthy.”** Không.
6. **“Không cần phân biệt logical verifications và AS retries.”** Làm sai capacity.
7. **“Trung bình hit % từng pod ra global hit %.”** Sai khi workloads khác nhau.
8. **“L1 70%, L2 80% thì combined là 75%.”** Sai conditional denominator.
9. **“p99 tổng bằng trung bình p99 hit và miss.”** Sai thống kê.
10. **“Latency histogram không gồm timeout vẫn đủ.”** Không phản ánh failure tail.
11. **“TTL có thể vượt `exp` vì token từng `active:true`.”** Không.
12. **“`expireAfterAccess` vô hại khi token được request liên tục.”** Có thể prolong stale state.
13. **“Clock skew chữa bằng tăng TTL một giờ.”** Mở risk window.
14. **“Revoke 200 nghĩa mọi RS cache đã invalidate.”** Không có propagation guarantee.
15. **“AS replica stale nhưng cache TTL 2s chắc revoke dưới 2s.”** Không.
16. **“Xóa entry là đủ dù in-flight loader sắp ghi lại.”** Cần race review.
17. **“Token `sub` duy nhất nên cache theo user.”** Có thể có nhiều tokens khác policy.
18. **“Scope `orders.read` đủ truy cập mọi order.”** Object/tenant policy còn riêng.
19. **“Tenant context lấy từ Host header Client cũng tin cậy.”** Không.
20. **“HMAC cache key tự xác minh token còn active.”** HMAC chỉ nhận diện lookup.
21. **“Log raw token để đo distinct active sessions.”** Rò Bearer credential.
22. **“Thay static HMAC secret trong code là đủ cho rotation.”** Cần secret lifecycle/namespace.
23. **“AS timeout có thể cache như `active:false`.”** Sai phân loại state.
24. **“AS timeout thì trả cached principal sau TTL vô hạn.”** Fail-open.
25. **“HTTP 401 của AS là user token expired.”** Có thể RS caller secret sai.
26. **“AS `active:false` chính là outage.”** Có thể revocation/unknown token hợp lệ.
27. **“Bearer filter mất cũng không ảnh hưởng nếu Controller test vẫn 200.”** Bypass rủi ro.
28. **“`opaqueToken()` mock chứng minh AS cache hit.”** Có thể bỏ introspection hoàn toàn.
29. **“Single-flight áp một global lock cho mọi tokens là tối ưu.”** Có thể bottleneck/DoS.
30. **“Single-flight làm mọi waiter thành cache hit.”** Cần metric coalesced riêng.
31. **“L2 Redis luôn nhanh hơn không cache.”** Có network/operational cost.
32. **“CORS allowed origin là authorization policy.”** Không.
33. **“DPoP proof hợp lệ có thể bỏ introspection/revocation.”** Không.
34. **“mTLS certificate đúng tự cho phép token expired.”** Không.
35. **“Không cần test TLS/network/AS timeout vì cache hit cao.”** Có misses/outages.
36. **“Cache hết hạn và AS down nên cho qua một chút.”** Không khi ngoài approved budget.
37. **“Không có Prometheus positive-hit series nghĩa hit=100%.”** NoData không phải healthy.
38. **“Tăng max size là giải pháp cho miss do exp TTL 2s.”** Không thay security bound.
39. **“Benchmark một token lặp 100.000 lần phản ánh production.”** Không có churn/hot-set.
40. **“Cache hit ratio là mục tiêu cao hơn revocation SLO.”** Sai ưu tiên an ninh.

## 40. Câu hỏi tự kiểm tra, bài tập thiết kế và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. **Cache hit ratio** nên được định nghĩa bằng tử số/mẫu số nào cho opaque introspection cache?
2. Vì sao raw Caffeine hit rate không tự bảo đảm cached principal vẫn có thể được dùng?
3. Thế nào là `positive_valid_hit`, `negative_hit`, `stale_rejected` và `miss`?
4. Vì sao negative caching có thể làm global hit ratio tăng trong khi valid-user performance không đổi?
5. Những HTTP requests nào không nên đưa vào eligible cache lookup denominator?
6. Một protected API request có thể tạo bao nhiêu logical verifications và physical AS calls?
7. Vì sao retry làm AS physical QPS tăng dù cache hit ratio không giảm?
8. Single-flight là gì và vì sao coalesced waiters không nhất thiết là positive cache hits?
9. L1 hit 70% trên toàn bộ lookups, L2 hit 80% trên L1 misses: combined hit là bao nhiêu?
10. Tại sao không lấy trung bình phần trăm cache hit giữa các RS pods nếu traffic khác nhau?
11. Với 20.000 eligible requests/s và hit 95%, AS QPS ước tính là bao nhiêu nếu không retry/coalescing?
12. Độ trễ authentication trung bình tính gần đúng từ hit/miss latency như thế nào?
13. Vì sao p99 toàn hệ không bằng trung bình có trọng số p99 hit và miss?
14. Vì sao hit 99% vẫn có thể dẫn tới AS tail-latency xấu ở nhóm requests còn lại?
15. `exp` trong RFC 7662 có bắt buộc trong mọi success response không? Khi nào RS có thể bắt buộc?
16. Nếu token còn 2 giây đến `exp` nhưng cache max TTL 30 giây, RS được dùng đến khi nào?
17. Vì sao `expireAfterAccess` nguy hiểm cho cache xác minh token?
18. Clock skew theo hướng RS chậm/nhanh có tác động gì đến expiry enforcement?
19. Revocation staleness SLO cần được đo từ mốc nào tới mốc nào?
20. AS replica lag 7s cộng TTL 3s có thể làm vi phạm revoke budget 5s như thế nào?
21. Vì sao RFC 7009 HTTP 200 của revocation endpoint không chứng minh mọi RS đã invalidate?
22. Dùng `sub` hoặc `client_id` làm cache key tạo token-confusion ra sao?
23. HMAC key từ token và trusted namespace giúp điều gì và **không** giúp điều gì?
24. Vì sao không được lấy untrusted `Host`/`X-Tenant` làm trusted cache namespace?
25. Tại sao một access token có thể `active:true` tại AS nhưng bị RS từ chối do wrong `aud`?
26. Có nên cache AS HTTP 5xx/401 caller/timeout như `active:false` không?
27. Positive cache vẫn còn valid khi AS down có được sử dụng không? Điều kiện là gì?
28. Positive cache expired + AS outage phải quyết định như thế nào?
29. Negative caching có thể làm một token vừa phát hành bị từ chối lâu hơn không?
30. AS request coalescing có thể hoạt động trong pod nhưng thất bại cross-pod như thế nào?
31. Rolling deploy tạo cold-cache miss storm bằng cơ chế gì?
32. Vì sao tăng `maximumSize` không cải thiện misses do TTL/expiry quá ngắn?
33. Những chỉ số heap/GC nào cần xem khi tăng kích thước Caffeine cache?
34. Một benchmark chỉ dùng một token lặp liên tục có hạn chế gì?
35. Vì sao cần sinh workload có token churn, Zipf popularity và revoke events?
36. `opaqueToken()` Spring Security Test post-processor có chứng minh HTTP introspection cache không?
37. Vì sao phải assert real Bearer header, AS stub call count và Controller side effects?
38. Cached DPoP token có được bỏ kiểm DPoP `jti`/`ath` hoặc mTLS cert khi cache hit không?
39. PromQL no positive-hit series có nghĩa hit ratio 0, 100 hay chưa đủ dữ liệu?
40. Trong case study, vì sao giảm hit ratio từ 99,1% xuống 96,5% lại có thể là một quyết định kỹ thuật đúng?

### 40.2. Bài tập: thiết kế và kiểm cache cho orders-api

Hệ thống giả định:

```text
Authorization Server:
  https://auth.test.example
  OAuth 2.0 opaque access tokens, RFC 7662 /introspect
  RFC 7009 /revoke
  token lifetime 600 seconds

Resource Servers:
  orders-api, 5 pods/region, 2 regions
  Spring Boot 3.x / Spring Security 6.x Servlet
  issuer: https://auth.test.example
  audience: https://orders.test.example
  scope: orders.read / orders.write
  object + tenant authorization per request

Positive cache candidate:
  L1: Caffeine
  max TTL: 2 seconds
  maximumSize: 50,000 entries/pod
  cache key: HMAC(token, trusted AS+resource+policy context)
  no negative caching initially

Security contract:
  expired token never accepted past exp
  revoked-token staleness SLO <= 5 seconds
  fail closed on invalid/no trusted verification

Test load:
  20,000 protected requests/s
  50,000–300,000 distinct tokens in rolling hot set
  1% token invalid attempts
  refresh rotation and revoke events
  AS p99 from 80 to 600 ms under stress
```

**Yêu cầu nộp 12 thành phần:**

1. **Flow diagram** Client→Bearer filter→L1→AS introspection→scope/object decision; đánh dấu cache hit, miss và load failure.
2. **Metric contract** định nghĩa eligible lookup, positive valid hit, negative hit, stale reject, logical verification, physical AS attempts, counters có cardinality thấp.
3. **Tính số học** AS QPS ước lượng tại H=0%, 80%, 95%, 99% và tình huống có retry 1.5 attempts/miss leader.
4. **Phân tích L1/L2** (nếu đề xuất L2) với conditional denominators và weighted global ratio theo pods/regions.
5. **Threat model cache** gồm raw token leakage, cache key token-confusion, revoke staleness, wrong audience/tenant, DPoP/mTLS bypass.
6. **Java/Caffeine wrapper** minh họa `expireAfterWrite`/hard TTL, `exp` guard, positive-only caching, single-flight, AS errors fail-closed.
7. **HMAC key design** với secret manager, trusted context/version và kế hoạch rotation/invalidation; không log token.
8. **Unit tests** với `Clock`/ticker: first miss, second valid hit, boundary `now==exp`, missing claims, wrong `aud`, AS timeout.
9. **Spring MockMvc + HTTP AS stub tests** dùng real Bearer header; xác nhận caching wrapper được filter chain dùng và số AS HTTP calls đúng.
10. **Load test** có Zipf token popularity, refresh-token churn, invalid traffic, AS latency injection, cold-start pods và heap/GC metrics.
11. **Distributed revocation test** từ AS commit tới last acceptance trên tất cả pods/regions, gồm replica lag và stale loader response.
12. **Dashboard/runbook** gồm positive valid hit %, AS QPS/retries, auth/API p99, cache eviction/heap, verification unavailable và revocation lag; chỉ rõ người chịu trách nhiệm mỗi alert.

### 40.3. Tiêu chí đánh giá

Một bản thiết kế đạt nếu:

- Đo đúng **positive valid hit**, không trộn negative hits/stale storage hits để làm đẹp KPI.
- Có tính đúng **mẫu số toàn hệ**, phân biệt AS physical calls với cache misses và coalesced waiters.
- Giải thích được **p99** bằng distributions thay vì chỉ dùng hit ratio hoặc latency trung bình.
- Cache key không gây confusion giữa tokens/issuers/resources/tenants, không lộ Bearer token trong telemetry.
- **Mọi positive hit** còn trong `exp` và hard TTL; không tự gia hạn bằng `expireAfterAccess`.
- Revocation propagation được kiểm end-to-end theo AS authoritative commit và SLO, không chỉ `/revoke` 200.
- AS timeout, 5xx, caller auth failure và `active:false` được phân loại khác nhau, đều **không tạo quyền không được xác minh**.
- Spring filter chain thực sử dụng introspector wrapper, và object/tenant/sender proof vẫn chạy khi cache hit.
- Cold-cache, token churn, high distinct-token cardinality và failover được benchmark với load representative.
- Dashboard đối chiếu **hit %, QPS, p99, error rates, AS saturation, revocation staleness và security test outcomes**.
- Mọi performance optimization được giới hạn bởi **security invariants**, không có đường fail-open.

**Ghi nhớ:** **Cache hit ratio** trong hệ thống **OAuth 2.0 opaque access token** đo tần suất RS tái sử dụng **kết quả introspection đã xác minh** theo đúng mẫu số; nó **không chứng minh token còn active, còn hạn hoặc được phép đọc tài nguyên**. Phân biệt **positive valid hit, negative hit, stale entry, cache miss, coalesced waiters và AS physical retries**; tính global ratio bằng **tổng hits/tổng lookups**, còn L1/L2 theo conditional denominators. Caching có thể giảm mạnh **AS QPS và latency trung bình**, nhưng **p99, cold-cache storms và thundering herd** phải được đo riêng. **Hard TTL không vượt `exp` và ngân sách revocation**, cache key phải tách token/issuer/audience/trust context, mọi hit vẫn phải qua **scope, tenant, object và sender-binding**. **Không biến AS timeout/5xx thành token active hoặc kéo dài stale positive vô hạn**. Một thiết kế cache tốt là thiết kế cải thiện hiệu năng **trong khi vẫn từ chối đúng token expired/revoked và giữ nguyên khả năng xác minh an toàn của Resource Server**.
