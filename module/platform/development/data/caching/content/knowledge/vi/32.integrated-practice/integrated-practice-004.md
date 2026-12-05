# Thử nghiệm TTL, làm mới và dữ liệu cũ được phép phục vụ

> **Module:** DATA_CACHING · **Chương:** Thực hành tổng hợp
>
> Trong hệ thống cache, TTL ngắn giúp dữ liệu nhanh hết hạn nhưng làm tăng cache miss và tải database; TTL dài cải thiện hit ratio nhưng có thể phục vụ dữ liệu cũ quá lâu. Làm mới nền (*refresh-ahead*) giảm latency khi entry sắp hết hạn, nhưng một refresh chậm có thể ghi đè bản mới hơn. Trong một số luồng, phục vụ dữ liệu cũ trong giới hạn được business chấp nhận (*stale-while-revalidate*, *stale-if-error*) giúp hệ thống tiếp tục phản hồi khi nguồn chậm; ở luồng khác như quyền truy cập, giá chốt hoặc giữ hàng, stale có thể gây hậu quả nghiêm trọng.
>
> Bài thực hành này xây dựng một thử nghiệm có thể lặp lại để so sánh **TTL**, **refresh**, **stale policy** và **tải nguồn**. Ta dùng một catalog sản phẩm làm ví dụ, mô phỏng dữ liệu thay đổi theo revision, đo tuổi dữ liệu thật thay vì chỉ nhìn tuổi cache entry, rồi áp dụng kết quả vào Caffeine, Redis và Spring Cache. Các con số trong bài là dữ liệu minh họa; hãy thay bằng SLO, workload và chính sách freshness đã được chủ hệ thống phê duyệt.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt cache entry age, source data age, TTL còn lại, source revision và thời gian từ commit đến lúc reader nhìn thấy thay đổi.
2. Thiết kế một freshness contract có soft TTL, hard TTL/hard age và chính sách stale rõ ràng theo từng loại dữ liệu.
3. So sánh expire-after-write, expire-after-access, refresh-ahead và cache-aside lazy loading; nhận biết mỗi cơ chế giới hạn điều gì.
4. Thực hiện thí nghiệm với workload có hot keys, cold keys, burst traffic, source latency và dữ liệu cập nhật đồng thời.
5. Đo hit/miss, source QPS, refresh latency, stale response ratio, stale age, p95/p99, lỗi và memory/eviction.
6. Xây dựng hành vi stale-while-revalidate và stale-if-error có giới hạn; không biến stale thành fallback vô hạn.
7. Ngăn refresh cũ ghi đè revision mới bằng version/epoch gate hoặc conditional cache fill.
8. Áp dụng chính sách phù hợp cho Caffeine L1, Redis L2 và Spring Cache; hiểu nơi cần custom loader/cache writer.
9. Thiết kế test thời gian bằng fake clock/ticker và test race bằng latch thay vì dựa vào sleep ngẫu nhiên.
10. Viết quyết định vận hành dựa trên freshness SLO, tải nguồn, chi phí bộ nhớ và mức rủi ro business.

**Bài toán thực hành:** Một trang catalog được phép hiển thị mô tả cũ tối đa 90 giây, muốn bắt đầu refresh sau 45 giây và không gọi database quá 120 lần/giây cho workload này. Khi DB chậm, hệ thống có thể phục vụ bản cũ trong giới hạn đã duyệt. Ta sẽ kiểm tra liệu cấu hình đạt các mục tiêu đó mà không che giấu lỗi freshness.

## 2. Mô hình dữ liệu và thuật ngữ

### 2.1. Dữ liệu mẫu

~~~json
{
  "tenantId": 42,
  "productId": 982,
  "locale": "vi",
  "title": "Bàn làm việc gỗ",
  "status": "ACTIVE",
  "revision": 41,
  "sourceAsOf": "2026-12-05T03:00:00Z"
}
~~~

Writer có thể cập nhật title hoặc status, commit revision 42. Cache lưu một bản chiếu (*projection*) để API đọc nhanh. Với ví dụ catalog, stale ngắn có thể được phép; một quyết định checkout hoặc authorization phải kiểm tra nguồn có thẩm quyền theo hợp đồng riêng.

### 2.2. Không đồng nhất tuổi cache với tuổi dữ liệu

Giả sử loader đọc một replica chậm, nhận snapshot đã cũ 70 giây, sau đó ghi cache ngay lúc hiện tại với TTL 60 giây:

~~~text
sourceAsOf = 10:00:00
cachePutAt = 10:01:10
TTL        = 60s
~~~

Tại thời điểm cache put, entry age bằng 0 nhưng source data age đã là 70 giây. Nếu API chỉ đo `now - cachedAt`, nó có thể báo dữ liệu mới trong khi snapshot thực tế đã vượt hard age. Vì vậy, lưu provenance như `sourceAsOf` hoặc revision/watermark do nguồn cấp; `cachedAt` chỉ dùng để đo tuổi entry và vận hành cache.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Entry age | Thời gian từ khi cache ghi value | 12 giây |
| Source data age | Thời gian từ snapshot nguồn tới hiện tại | 52 giây |
| TTL remaining | Thời gian entry còn được cache provider giữ | 33 giây |
| Soft TTL | Mốc bắt đầu refresh hoặc đánh dấu cần cập nhật | 45 giây |
| Hard age | Tuổi nguồn tối đa được phép phục vụ | 90 giây |
| Revision | Thứ tự thay đổi theo nguồn/scope | 41, 42, 43 |
| Commit-to-visible lag | Từ source commit tới khi reader thấy revision mới | 8 giây |
| Refresh duration | Thời gian một lần refresh hoàn thành | 120 ms |

### 2.3. TTL không phải freshness guarantee hoàn chỉnh

TTL thường giới hạn thời gian một cache entry tồn tại tính từ lúc put. Nó không bảo đảm:

- Loader đã đọc phiên bản mới nhất từ primary.
- Một refresh cũ không hoàn tất muộn và ghi đè bản mới.
- Invalidation đã tới tất cả pod và CDN.
- Một entry được trả cho request nhạy cảm vẫn thỏa minimum revision.
- Source age luôn nhỏ hơn TTL.

Một hard freshness policy phải kiểm tra tuổi nguồn hoặc revision tại thời điểm **đọc và trả response**, không chỉ tin TTL ở storage.

### 2.4. Phân biệt soft TTL và hard TTL

- **Soft TTL:** mốc entry được xem là cần refresh. Entry có thể vẫn được phục vụ trong lúc refresh, nếu policy cho phép.
- **Hard TTL/hard age:** mốc entry không còn được phục vụ. Request phải lấy dữ liệu mới, dùng nguồn authoritative hoặc trả lỗi/degraded response theo contract.

Soft TTL là tín hiệu làm mới; hard TTL là ranh giới stale. Nếu chỉ có một TTL, thường khó phân biệt “nên refresh” với “không được phục vụ nữa”.

## 3. Freshness contract trước khi chạy thí nghiệm

Không có một con số TTL đúng cho toàn bộ cache. Hãy viết contract cho data class trước khi điều chỉnh cấu hình.

### 3.1. Contract mẫu cho catalog

~~~yaml
dataClass: public-product-card
softAge: 45s
hardAge: 90s
staleWhileRevalidate: true
staleIfError: true
minimumRevision:
  requiredForReadYourWrites: true
  source: authoritative-product-revision
refresh:
  maxConcurrentPerKey: 1
  sourceQpsBudget: 120
  timeout: 2s
failure:
  afterHardAge: fail-or-degraded
  neverServeStaleFor:
    - authorization-decision
    - inventory-reservation
~~~

Đây là một contract minh họa để tổ chức thử nghiệm, không phải file cấu hình framework. `softAge=45s` không có nghĩa mọi entry phải refresh đúng giây thứ 45; refresh phải chịu source budget và có jitter. `hardAge=90s` tính từ source snapshot, không phải từ lần cache put.

### 3.2. So sánh contract theo dữ liệu

| Data class | Soft refresh | Hard freshness | Có stale-if-error? |
| --- | --- | --- | --- |
| Public catalog description | Có thể refresh khi gần soft age | Theo stale budget của sản phẩm | Có thể, nếu còn hard age |
| Search/list projection | Refresh theo dataset generation | Theo query freshness và pagination contract | Có thể với UI nếu được duyệt |
| User preference | Sau update hoặc khi gần soft age | Read-your-writes/min revision | Thường không cho request vừa ghi đọc lùi |
| Price quote | Refresh theo quote lifecycle | Quote expiry/revision | Không tự dùng stale quote để chốt giao dịch |
| Inventory hint | Refresh thường xuyên | Hard age ngắn theo business | Chỉ làm hint; reserve phải authoritative |
| Permission/authorization | Theo policy event/version | Không dùng stale allow sau revoke nếu contract yêu cầu ngay | Fail closed khi không xác minh được |

### 3.3. Viết oracle PASS/FAIL

Ví dụ contract catalog:

- Source age ≤ 45 giây: response phải là current-enough; refresh có thể chạy nền.
- 45 giây < source age ≤ 90 giây: response stale được phép trong lúc refresh hoặc source error; phải gắn metadata/telemetry phù hợp.
- Source age > 90 giây: không trả response như thành công bình thường; phải đọc nguồn authoritative, chờ refresh hoặc trả degraded/error.
- Caller có `minimumRevision=42`: không trả revision 41 dù source age còn trong hard age.
- Refresh revision 41 hoàn tất sau khi revision 42 đã được áp: revision 41 không được ghi vào current namespace.

Một response có thể thỏa age nhưng không thỏa minimum revision. Hai điều kiện này cần được kiểm tra độc lập.

## 4. Các chiến lược cần so sánh

### 4.1. Cache-aside với expire-after-write

Cache hit thì trả ngay. Khi entry hết hạn, request đầu tiên load nguồn và put entry mới. Ưu điểm là đơn giản, chỉ nạp keys có người đọc. Nhược điểm là request đầu tiên sau expiry chịu latency nguồn và nhiều keys hết hạn cùng lúc có thể tạo miss storm.

### 4.2. Expire-after-access

TTL được tính lại theo lần truy cập. Hot key có thể tồn tại lâu vì liên tục được đọc; điều này có thể làm dữ liệu cũ tồn tại vượt hard freshness age nếu không có kiểm tra source age riêng. Expire-after-access hữu ích cho eviction theo idle time, không phải bằng chứng dữ liệu còn mới.

### 4.3. Refresh-ahead / refresh-after-write

Khi entry tới soft age, cache bắt đầu reload. Tùy provider, request có thể tiếp tục nhận old value trong khi refresh chạy. Điều này giảm latency nhưng cần kiểm soát:

- Số refresh đang chạy trên mỗi key và toàn hệ thống.
- Source QPS/concurrency budget.
- Exception/timeout behavior.
- Refresh completion order và revision gate.
- Hard age khi refresh không thành công.

### 4.4. Stale-while-revalidate

Nếu source age vượt soft age nhưng chưa vượt hard age, trả stale value và khởi động refresh nền. Request không phải chờ DB. Khi refresh thành công, current revision thay thế bản cũ. Khi vượt hard age, không tiếp tục stale-while-revalidate vô hạn.

### 4.5. Stale-if-error

Khi source lỗi, có thể phục vụ last-known-good nếu value vẫn nằm trong hard stale budget và data class cho phép. Cần phân biệt:

- Source timeout/5xx: có thể áp stale-if-error.
- Authoritative NotFound: không biến thành stale success một cách âm thầm.
- Authorization denied/revoked: không dùng stale allow.
- Serialization/schema mismatch: không phục vụ value không đọc/kiểm tra được.
- Replica lag: có thể chờ/route primary hoặc trả retryable response; không tự coi snapshot cũ là mới.

### 4.6. So sánh

| Chiến lược | Latency request | Tải nguồn | Rủi ro freshness |
| --- | --- | --- | --- |
| Lazy expire | Miss request chờ nguồn | Dồn vào lúc expiry | Loader đọc stale hoặc miss storm |
| Expire-after-access | Hit nhanh | Có thể giữ key hot lâu | Stale vượt hard age |
| Refresh-ahead | Hit thường không chờ refresh | Có tải nền định kỳ | Refresh cũ/failed refresh |
| Stale-while-revalidate | Phản hồi nhanh trong soft-hard window | Có thể dàn đều refresh | Chỉ an toàn nếu stale budget rõ |
| Stale-if-error | Tăng availability khi source lỗi | Giảm retry/read storm | Dùng nhầm cho dữ liệu nhạy |

## 5. Thiết kế thí nghiệm có thể lặp lại

### 5.1. Cố định workload và môi trường

Một lần đo chỉ có ý nghĩa khi ghi rõ:

- Phiên bản ứng dụng, Caffeine/Redis/Spring và cấu hình cache.
- Số pod, CPU/memory, Redis topology và DB connection pool.
- Số keys, phân bố hot/cold, payload size và tần suất cập nhật nguồn.
- Request rate, concurrency, burst profile, thời gian chạy và warmup period.
- Source latency/error profile, replica lag và event invalidation lag.
- Cache state đầu vào: cold, warm hay partially warm.

Không so sánh TTL 30 giây ở cache cold với TTL 90 giây ở cache warm rồi kết luận chênh lệch hoàn toàn do TTL.

### 5.2. Workload minh họa

~~~text
Entities:                         100.000
Hot key cohort:                     1.000
Requests:                         2.000/s
Hot cohort share:                    80%
Cold/long-tail share:                20%
Source baseline p95:                80ms
Source baseline p99:               180ms
Payload average:                    2KiB
Source read safe budget:           120/s
Experiment duration:               15min
Warmup period:                       2min
~~~

Đây là workload tổng hợp. Trước khi chạy load test thật, cần bảo đảm nguồn thử nghiệm được cô lập và quota đã được cấp; không tạo burst lên production database chỉ để kiểm chứng TTL.

### 5.3. Giữ cùng một workload cho mọi biến thể

| Biến thể | Soft age | Hard age | Refresh | Stale policy |
| --- | ---: | ---: | --- | --- |
| A — lazy baseline | — | 60s TTL | Không | Không |
| B — longer TTL | — | 90s TTL | Không | Không |
| C — refresh-ahead | 45s | 90s | Nền, 1/key | Không stale sau hard age |
| D — SWR | 45s | 90s | Nền | Stale trong soft-hard window |
| E — SWR + SIE | 45s | 90s | Nền | Stale khi refresh hoặc source lỗi trong budget |

Các biến thể phải dùng cùng seed/key distribution, source update schedule và request arrival pattern. Chạy đủ số lần để quan sát variance; báo median và percentile, không chỉ chọn run đẹp nhất.

### 5.4. Đặt giả thuyết trước khi chạy

- B có thể giảm source reads so với A nhưng có thể làm source age lớn hơn.
- C có thể giảm miss latency nhưng tăng background source load.
- D có thể giữ request p99 thấp khi refresh chạy, nhưng stale response ratio tăng.
- E có thể giảm lỗi khi source outage ngắn, nhưng phải chứng minh hard age vẫn được tôn trọng.
- Nếu refresh không có per-key coalescing hoặc global quota, C/D/E có thể tạo stampede nền.

Không đổi giả thuyết sau khi nhìn số liệu để hợp thức hóa kết quả.

## 6. Thiết kế các chỉ số đo

### 6.1. Nhóm chỉ số cache

| Metric | Công thức/định nghĩa | Câu hỏi trả lời |
| --- | --- | --- |
| Hit ratio | Hits / (hits + misses) | Cache đang phục vụ bao nhiêu lượt đọc? |
| Miss rate | Misses / requests | Bao nhiêu request cần load? |
| Eviction rate | Entries evicted / time | Working set có vượt capacity không? |
| Refresh attempts | Số lần bắt đầu refresh | Refresh có chạy quá dày không? |
| Refresh success ratio | Refresh success / attempts | Nguồn và loader có ổn không? |
| Refresh in-flight | Số refresh đồng thời | Có vượt source concurrency budget không? |
| Refresh coalesced | Số requests dùng chung một refresh | Single-flight có giảm duplicate work không? |
| Stale served ratio | Stale responses / eligible responses | Hệ thống thường xuyên phục vụ stale đến mức nào? |
| Hard-age violation | Responses source age > hard age | Có vi phạm freshness contract không? |

### 6.2. Nhóm chỉ số nguồn và request

- Source reads/s, weighted query units/s và số requests bị từ chối bởi source admission.
- DB p50/p95/p99, connection pool active/pending, CPU, IOPS, lock wait và replica lag.
- Request p50/p95/p99 theo endpoint và cache outcome (fresh hit, stale hit, miss, refresh wait, source fallback).
- Timeout, 5xx, 429, retry attempts và retry amplification.
- Bytes đọc/ghi Redis, Redis command p99, memory/RSS, eviction và rejected writes.
- Caffeine estimated size, hit/miss/eviction stats, JVM heap, allocation rate và GC pause.

### 6.3. Đo tuổi dữ liệu theo source snapshot

\[
\text{sourceAge} = \text{now} - \text{sourceAsOf}
\]

Nếu nguồn cung cấp revision nhưng không có timestamp đáng tin, dùng revision/minimum-revision gate để kiểm tra ordering; không giả tạo source age từ `cachedAt`. Nếu dùng timestamp, cần quy định timezone/clock skew, độ chính xác và ý nghĩa của timestamp (commit time, snapshot time hay ETL watermark).

Một số percentile hữu ích:

- p50/p95/p99 của source age ở các response thành công.
- Max source age trong một cửa sổ quan sát.
- p95 commit-to-visible lag cho các updates có trace/version.
- Tỷ lệ request vượt soft age và hard age.
- Số request yêu cầu minimum revision nhưng cache/source không đáp ứng.

### 6.4. Đừng gộp stale được phép với stale vi phạm

~~~text
responses_total{freshness="fresh"}
responses_total{freshness="stale_allowed"}
responses_total{freshness="stale_rejected"}
responses_total{freshness="hard_age_violation"}
~~~

Tên metric/label là gợi ý instrumentation. `stale_allowed` không phải lỗi nếu contract cho phép; `hard_age_violation` phải là zero hoặc nằm trong một exception policy được business phê duyệt rõ ràng. Không gắn product ID, tenant ID tùy ý hoặc raw cache key làm label vì cardinality có thể bùng nổ.

### 6.5. Hit ratio không phải kết quả cuối cùng

Hai cấu hình:

| Cấu hình | Hit ratio | Source age p99 | Request p99 | Hard-age violations |
| --- | ---: | ---: | ---: | ---: |
| TTL dài | 99% | 115s | 12ms | 4,2% |
| TTL + refresh có gate | 95% | 48s | 22ms | 0 |

Ví dụ này cho thấy hit ratio thấp hơn vẫn có thể tốt hơn nếu đáp ứng freshness contract và latency SLO. Không tối ưu hit ratio một mình.

## 7. Xây freshness policy trong Java

### 7.1. Lưu metadata cùng value

~~~java
import java.time.Instant;

public record CacheEntry<T>(
        T value,
        long revision,
        Instant sourceAsOf,
        Instant cachedAt
) {}
~~~

`sourceAsOf` phải là metadata do source/loader đáng tin cấp. `cachedAt` do ứng dụng đặt sau khi nhận value, dùng để đo tuổi entry và debug. Hai trường không thay thế lẫn nhau.

### 7.2. Phân loại trạng thái theo source age

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum FreshnessState {
    FRESH,
    SOFT_STALE,
    HARD_EXPIRED,
    INVALID
}

final class FreshnessPolicy {
    private final Duration softAge;
    private final Duration hardAge;
    private final Clock clock;

    FreshnessPolicy(
            Duration softAge,
            Duration hardAge,
            Clock clock) {
        if (softAge.isNegative() || softAge.isZero()
                || hardAge.compareTo(softAge) <= 0) {
            throw new IllegalArgumentException("Invalid freshness bounds");
        }
        this.softAge = softAge;
        this.hardAge = hardAge;
        this.clock = Objects.requireNonNull(clock);
    }

    FreshnessState classify(Instant sourceAsOf) {
        if (sourceAsOf == null) return FreshnessState.INVALID;
        Duration age = Duration.between(sourceAsOf, clock.instant());
        if (age.isNegative()) return FreshnessState.INVALID;
        if (age.compareTo(hardAge) > 0) {
            return FreshnessState.HARD_EXPIRED;
        }
        if (age.compareTo(softAge) > 0) {
            return FreshnessState.SOFT_STALE;
        }
        return FreshnessState.FRESH;
    }
}
~~~

Đây là policy đơn giản cho một data class. Production còn phải kiểm tra minimumRevision, tenant/permission scope, schema version, source incarnation và lỗi metadata. Timestamp tương lai không được xem là fresh; cần báo metric/diagnostic thay vì im lặng nhận.

### 7.3. Quyết định phục vụ request

~~~java
enum ReadAction {
    SERVE_FRESH,
    SERVE_STALE_AND_REFRESH,
    SERVE_STALE_ON_ERROR,
    WAIT_FOR_REFRESH_OR_SOURCE,
    REJECT_STALE
}

final class ReadDecision {
    static ReadAction decide(
            FreshnessState state,
            boolean sourceAvailable,
            boolean staleWhileRevalidateAllowed,
            boolean staleIfErrorAllowed) {
        return switch (state) {
            case FRESH -> ReadAction.SERVE_FRESH;
            case SOFT_STALE -> {
                if (sourceAvailable && staleWhileRevalidateAllowed) {
                    yield ReadAction.SERVE_STALE_AND_REFRESH;
                }
                if (!sourceAvailable && staleIfErrorAllowed) {
                    yield ReadAction.SERVE_STALE_ON_ERROR;
                }
                if (!sourceAvailable) {
                    yield ReadAction.REJECT_STALE;
                }
                yield ReadAction.WAIT_FOR_REFRESH_OR_SOURCE;
            }
            case HARD_EXPIRED -> sourceAvailable
                    ? ReadAction.WAIT_FOR_REFRESH_OR_SOURCE
                    : ReadAction.REJECT_STALE;
            case INVALID -> ReadAction.REJECT_STALE;
        };
    }
}
~~~

`ReadAction` là mô hình quyết định để minh họa. Stale-if-error chỉ cho phép phục vụ entry `SOFT_STALE` còn trong hard age khi source lỗi transient và data class bật policy. Với `HARD_EXPIRED`, entry đã quá hard bound **không được trả**; nếu business muốn grace window riêng thì phải khai báo đó là một ngưỡng khác, không nới hard age ngầm.

### 7.4. Minimum revision là một gate độc lập

~~~java
boolean satisfiesMinimumRevision(
        CacheEntry<?> entry,
        long minimumRevision) {
    return entry != null && entry.revision() >= minimumRevision;
}
~~~

Một entry FRESH theo timestamp vẫn có thể không đáp ứng revision mà caller vừa commit. Reader phải kiểm tra cả freshness state **và** revision gate trước khi trả. Nếu không đáp ứng, cache hit phải bị bỏ qua; lấy source phù hợp hoặc trả retryable error theo contract.

### 7.5. Stale-while-revalidate không phải “return old value rồi thôi”

Luồng đúng cần:

1. Đọc cache entry và xác định source age/revision.
2. Nếu fresh, trả ngay.
3. Nếu soft-stale nhưng trong hard age, trả stale nếu được phép và kích hoạt một refresh có coalescing.
4. Nếu refresh đang chạy, không tạo một loader mới cho mỗi request.
5. Khi refresh hoàn tất, validate source revision/epoch và chỉ put nếu candidate không cũ hơn current floor.
6. Nếu refresh lỗi, giữ last-known-good chỉ tới hard age; ghi metric và retry có backoff/jitter.
7. Khi hard age vượt, không phục vụ stale như thành công bình thường.

### 7.6. Stale-if-error phải gắn với loại lỗi

Chỉ bật stale-if-error cho lỗi transient phù hợp, ví dụ timeout hoặc 5xx của source. Không áp dụng mù cho lỗi authorization, schema incompatibility, corrupted payload, authoritative deletion hoặc policy revoke. Nếu nguồn trả NotFound thật, đó là một kết quả nghiệp vụ cần xử lý theo negative-cache contract, không phải lý do tự động trả positive value cũ.

## 8. Thử nghiệm TTL bằng Caffeine

### 8.1. Cấu hình baseline

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(100_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats()
                .build();
~~~

Với expire-after-write 60 giây, một lần write/replace thành công đặt lại thời điểm hết hạn. Cache không tự biết source snapshot đã cũ từ trước khi put. Nếu loader đọc replica lag 50 giây rồi put, entry vẫn có thể tồn tại thêm 60 giây; source age khi hết hạn có thể gần 110 giây.

### 8.2. Thử expire-after-access

~~~java
Cache<String, ProductSnapshot> accessCache =
        Caffeine.newBuilder()
                .maximumSize(100_000)
                .expireAfterAccess(Duration.ofSeconds(60))
                .recordStats()
                .build();
~~~

Một key được đọc mỗi 30 giây có thể không bao giờ idle đủ 60 giây để expire. Điều này phù hợp với policy giữ working set đang được dùng, nhưng **không** phù hợp để diễn giải “dữ liệu không quá 60 giây”. Đo source age và áp hard gate riêng.

### 8.3. Thử refresh-after-write

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> refreshing =
        Caffeine.newBuilder()
                .maximumSize(100_000)
                .refreshAfterWrite(Duration.ofSeconds(45))
                .expireAfterWrite(Duration.ofSeconds(90))
                .recordStats()
                .build(productKey -> repository.loadSnapshot(productKey));
~~~

Với Caffeine, `refreshAfterWrite` đánh dấu entry đủ điều kiện refresh sau khoảng thời gian cấu hình; **lần truy cập tiếp theo** thường kích hoạt refresh. Đây không phải scheduler tự quét tất cả keys ở giây thứ 45. Khi refresh chạy, caller có thể nhận old value trong khi refresh đang diễn ra; nếu refresh thất bại, Caffeine có thể tiếp tục giữ old value tới khi hết hạn theo cấu hình. Kiểm tra semantics theo version/provider đang dùng.

Kết hợp `refreshAfterWrite(45s)` và `expireAfterWrite(90s)` chưa tự chứng minh source age tối đa 90 giây. Nếu snapshot đã cũ 40 giây trước cache put, refresh trigger và expiry vẫn tính theo cache write time. Dùng `sourceAsOf`/revision gate trong loader và reader.

### 8.4. Refresh chỉ xảy ra khi có access

Nếu một key không được đọc sau soft threshold, refresh-after-write có thể chưa chạy. Khi user quay lại sau hard expiry, request sẽ gặp load path. Với keys cần refresh dù ít traffic, dùng scheduler/refresh job có manifest và source quota; đừng kỳ vọng `refreshAfterWrite` tự làm mới toàn bộ cache.

### 8.5. Refresh loader phải kiểm tra revision

Loader không nên trả snapshot từ replica chỉ vì truy vấn thành công. Tối thiểu:

~~~java
ProductSnapshot loadSnapshot(
        ProductKey key,
        long minimumRevision) {
    ProductSnapshot candidate = repository.load(key);

    if (candidate.revision() < minimumRevision) {
        throw new StaleSourceSnapshotException(
                "Source has not reached requested revision");
    }
    if (candidate.sourceAsOf() == null
            || candidate.sourceAsOf().isAfter(clock.instant())) {
        throw new InvalidSourceMetadataException();
    }
    return candidate;
}
~~~

Trong thực tế, minimum revision phải đến từ nguồn/caller đáng tin và có cùng ordering domain. Nếu refresh cũ hoàn tất sau một writer mới, cần compare-and-set/epoch gate ở cache writer; chỉ kiểm tra source lúc bắt đầu refresh chưa đủ.

### 8.6. Caffeine không cung cấp stale-if-error policy theo business

Caffeine giữ/refresh entry theo provider semantics. Ứng dụng phải quyết định entry đó có còn được phục vụ không dựa trên source age, revision, error type và data class. Đừng chỉ bắt exception rồi trả `cache.getIfPresent(key)` vô thời hạn; stale có thể đã vượt hard age.

## 9. Redis: tách soft age, hard age và TTL storage

### 9.1. Lưu envelope có metadata

Ví dụ payload JSON:

~~~json
{
  "schemaVersion": 4,
  "tenantId": 42,
  "productId": 982,
  "revision": 41,
  "sourceAsOf": "2026-12-05T03:00:00Z",
  "cachedAt": "2026-12-05T03:00:10Z",
  "title": "Bàn làm việc gỗ"
}
~~~

Redis TTL có thể đặt ở hard retention hoặc storage bound. Ứng dụng vẫn phải kiểm tra `sourceAsOf`/revision khi đọc; không nên để Redis TTL dài hơn business policy mà không có hard gate. Nếu Redis key hết hạn trước hard age, điều đó chỉ gây miss sớm, thường là vấn đề hiệu năng; nếu key còn tồn tại quá hard age mà reader vẫn phục vụ, đó là lỗi correctness theo contract.

### 9.2. Redis EXPIRE/PEXPIRE

~~~redis
SET catalog:card:v4:t42:vi:p982 "{...serialized envelope...}" PX 90000
PTTL catalog:card:v4:t42:vi:p982
~~~

Trong production, dùng một thao tác write có TTL ngay từ đầu (ví dụ SET với PX) hoặc transaction/script phù hợp để tránh key tồn tại mà chưa có expiry nếu client crash giữa SET và PEXPIRE. Các lệnh ở trên minh họa semantics; payload phải được serialize an toàn và không đưa PII vào key.

### 9.3. Redis không tự có refresh-after-write

Redis giữ key tới TTL/eviction; refresh là trách nhiệm ứng dụng, scheduler, stream consumer hoặc request path. Có thể dùng:

- Refresh-on-read khi source age vượt soft threshold.
- Scheduler theo manifest cho hot keys.
- Background worker đọc source theo quota.
- Event-driven refresh/invalidation sau update.

Không dùng keyspace notification như bảo đảm delivery bền vững nếu hệ thống cần replay; notification có thể không thay thế durable event log.

### 9.4. Jitter TTL nhưng không vượt hard age

Nếu nhiều keys được warm cùng lúc với TTL 90 giây, chúng có thể hết hạn cùng lúc. Có thể rút ngắn TTL ngẫu nhiên trong một khoảng, ví dụ 72–90 giây, nhưng cần tính source snapshot age:

~~~text
remainingHardAge = hardAge - sourceAgeAtPut
effectiveTTL = min(randomizedTTL, remainingHardAge)

if effectiveTTL <= 0:
    do not cache this candidate
~~~

Jitter chỉ dàn thời điểm hết hạn; không biến stale snapshot thành dữ liệu mới. Nếu key cần TTL dài hơn để tối ưu hit, hard gate vẫn phải từ chối stale response.

### 9.5. Hard age trong reader

~~~java
Optional<ProductSnapshot> readUsable(
        ProductSnapshot cached,
        long minimumRevision,
        FreshnessPolicy policy) {
    if (cached == null) return Optional.empty();
    if (cached.revision() < minimumRevision) {
        return Optional.empty();
    }
    FreshnessState state = policy.classify(cached.sourceAsOf());
    if (state == FreshnessState.FRESH
            || state == FreshnessState.SOFT_STALE) {
        return Optional.of(cached);
    }
    return Optional.empty();
}
~~~

Đây là gate tối giản; cần thêm data class policy và phân biệt soft-stale chỉ được trả khi SWR được bật. Với cache hit, kiểm tra gate trước khi response được gửi. Nếu bỏ gate ở read path và chỉ kiểm tra khi cache fill, một entry stale đã nằm trong Redis vẫn có thể được phục vụ.

### 9.6. Redis eviction không phải TTL

TTL là chính sách hết hạn theo thời gian. Eviction xảy ra khi Redis cần giải phóng memory theo maxmemory policy. Một key có TTL 90 giây có thể bị evict sớm khi memory pressure; một key không TTL có thể bị giữ đến khi policy eviction hoặc xóa thủ công. Đo TTL expiry và eviction riêng, không coi cả hai là cùng một cơ chế freshness.

### 9.7. Revision fence khi refresh cạnh tranh

Nếu refresh rev41 bắt đầu trước commit rev42 nhưng hoàn tất sau event, cache writer cần từ chối rev41. Redis Lua/CAS có thể so candidate revision với floor và current revision trong cùng thao tác ghi. TTL của payload và retention của floor có thể khác nhau; không xóa fence cùng payload nếu old refresh vẫn có quyền hoàn tất.

## 10. Spring Cache: abstraction không chuẩn hóa mọi TTL và refresh behavior

### 10.1. TTL phụ thuộc provider/configuration

Spring Cache cung cấp annotation/API chung như `@Cacheable`, `@CachePut`, `@CacheEvict`, nhưng TTL, refresh-ahead, stale-if-error, per-entry expiry và async loader semantics phụ thuộc cache provider. Caffeine và Redis không tự có cùng behavior chỉ vì đều được truy cập qua `CacheManager`.

### 10.2. RedisCacheManager với TTL theo cache region

~~~java
import java.time.Duration;
import org.springframework.boot.autoconfigure.cache.RedisCacheManagerBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;

@Configuration
class RedisCacheTtlConfig {
    @Bean
    RedisCacheManagerBuilderCustomizer cacheTtlCustomizer() {
        return builder -> builder
                .withCacheConfiguration(
                        "publicProductCards",
                        RedisCacheConfiguration.defaultCacheConfig()
                                .entryTtl(Duration.ofSeconds(90)));
    }
}
~~~

Đoạn mã minh họa TTL cố định cho region `publicProductCards`. Nó không tự triển khai soft TTL 45 giây, background refresh hoặc stale-if-error. Muốn TTL theo từng entry, cần custom writer/configuration hoặc lưu envelope với metadata và áp policy ở application read path. Xác minh package/API theo Spring Boot và Spring Data Redis version của dự án.

### 10.3. @Cacheable không biết sourceAsOf

~~~java
@Cacheable(cacheNames = "publicProductCards", key = "#tenantId + ':' + #id")
public ProductSnapshot getCard(long tenantId, long id) {
    return repository.loadCard(tenantId, id);
}
~~~

Annotation có thể xử lý cache lookup/put cơ bản, nhưng không tự:

- Kiểm tra source age trước khi trả cache hit.
- Kiểm tra caller minimum revision.
- Phân biệt stale-while-revalidate với stale-if-error.
- Giới hạn global refresh QPS.
- Chặn old refresh fill bằng revision fence.

Nếu các yêu cầu đó quan trọng, xây một cache facade/service rõ ràng thay vì đặt tất cả policy vào một annotation.

### 10.4. @CachePut và @CacheEvict không phải refresh policy

`@CachePut` cập nhật cache theo method invocation; `@CacheEvict` xóa entry theo key/region. Chúng không cung cấp một protocol chung để kiểm tra candidate revision so với floor. Nếu hai request đồng thời gọi `@CachePut`, completion order có thể làm dữ liệu cũ ghi sau dữ liệu mới nếu provider không có conditional version write.

### 10.5. Phân biệt cache hit và method invocation

Với `@Cacheable`, method body không chạy khi cache hit. Đặt source-age gate chỉ trong method body sẽ không kiểm tra được cached value cũ. Có thể dùng cache facade, interceptor phù hợp hoặc lưu envelope và validate ngay sau cache lookup. Integration test phải gọi qua Spring proxy thật.

## 11. Kiểm thử thời gian mà không dùng Thread.sleep

### 11.1. Fake ticker cho Caffeine expiry

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineExpiryTest {
    @Test
    void expiresAfterWriteAtConfiguredBoundary() {
        AtomicLong tickerNanos = new AtomicLong();
        var cache = Caffeine.newBuilder()
                .ticker(tickerNanos::get)
                .expireAfterWrite(Duration.ofSeconds(60))
                .<String, String>build();

        cache.put("product:982", "revision-41");
        assertEquals("revision-41",
                cache.getIfPresent("product:982"));

        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(59));
        assertEquals("revision-41",
                cache.getIfPresent("product:982"));

        tickerNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
        assertNull(cache.getIfPresent("product:982"));
    }
}
~~~

Fake ticker làm cho thời gian hết hạn có thể điều khiển được, test nhanh và ổn định hơn sleep. Caffeine maintenance/expiration có thể lazy hoặc được thực thi theo các thao tác cache; test nên truy cập/clean up phù hợp với API/version. Không dùng fake ticker để kết luận Redis server TTL hoặc clock của nhiều pod.

### 11.2. Clock cố định cho source age

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.*;
import org.junit.jupiter.api.Test;

class FreshnessPolicyTest {
    @Test
    void separatesSoftAndHardAge() {
        Instant now = Instant.parse("2026-12-05T10:00:00Z");
        var policy = new FreshnessPolicy(
                Duration.ofSeconds(45),
                Duration.ofSeconds(90),
                Clock.fixed(now, ZoneOffset.UTC));

        assertEquals(FreshnessState.FRESH,
                policy.classify(now.minusSeconds(30)));
        assertEquals(FreshnessState.SOFT_STALE,
                policy.classify(now.minusSeconds(60)));
        assertEquals(FreshnessState.HARD_EXPIRED,
                policy.classify(now.minusSeconds(91)));
        assertEquals(FreshnessState.INVALID,
                policy.classify(now.plusSeconds(1)));
    }
}
~~~

Test này chứng minh phân loại source age theo policy. Nó không chứng minh source timestamp là trung thực; cần test DB/replica adapter để bảo đảm metadata có nguồn gốc rõ.

### 11.3. Kiểm thử refresh hoàn tất sai thứ tự

Ép hai refresh:

~~~text
Refresh A bắt đầu, source snapshot revision41, bị pause.
Writer commit revision42 và advance floor42.
Refresh B lấy revision42, hoàn tất và fill.
Refresh A tiếp tục, cố fill revision41.
Expected: A bị reject, current value vẫn revision42.
~~~

Dùng latch ở điểm sau source read và trước cache write. Assertion phải kiểm tra **current value/revision**, không chỉ số lần gọi loader. Nếu cache writer là Redis Lua, integration test chạy script thật; nếu là local Caffeine wrapper, test cả synchronization/version gate ở instance đó.

### 11.4. Không dùng sleep làm bằng chứng thứ tự

`Thread.sleep(100)` không bảo đảm writer đã commit, event đã được consume hoặc refresh đã bắt đầu. Dùng `CountDownLatch`, `CyclicBarrier`, `CompletableFuture` hoặc test hooks để đặt mốc. Mọi wait phải có timeout; `finally` giải phóng latch và shutdown executor để test không treo suite.

## 12. Quy trình chạy thí nghiệm từng bước

### 12.1. Chuẩn bị dữ liệu và môi trường

1. Tạo dataset có revision rõ ràng và nguồn cập nhật độc lập với cache.
2. Chuẩn hóa cache key theo tenant, locale, projection và schema version.
3. Chọn hot cohort/cold cohort từ workload đại diện; giữ cùng seed cho các run.
4. Bật metrics cache, source, request, refresh, source age và error outcomes.
5. Xác định source QPS/concurrency budget, DB pool headroom và Redis/JVM memory budget.
6. Đồng bộ cách reset cache và trạng thái nguồn giữa các biến thể.
7. Đặt thời lượng warmup, measurement window và cooldown; bỏ warmup period khỏi thống kê chính.

### 12.2. Chạy baseline lazy TTL

- Xóa hoặc tạo namespace test mới để bắt đầu cold.
- Chạy workload cố định và đo miss burst khi keys lần đầu được đọc.
- Chạy qua ít nhất một chu kỳ TTL để quan sát expiry wave.
- Ghi request latency, source reads, hit ratio, source age và hard-age violations.
- Không thêm refresh hoặc stale policy trong run này.

### 12.3. Chạy TTL ngắn, vừa và dài

Thử TTL 30, 60 và 90 giây trong cùng workload. Mỗi lần chỉ đổi TTL; giữ source update rate, payload, request pattern và cache capacity không đổi. Nếu TTL 30 giây tạo DB QPS vượt budget, ghi rõ; không tăng DB pool để làm cho cấu hình có vẻ đạt.

### 12.4. Chạy refresh-ahead

1. Đặt soft refresh ở 45 giây và hard age 90 giây.
2. Bật coalescing per key và global source rate limiter.
3. Chạy workload có hot keys và một số keys không được truy cập sau warmup.
4. Quan sát refresh có thực sự được kích hoạt theo semantics provider hay không.
5. Tiêm source latency/timeout và đo refresh in-flight, retries, stale response age.
6. Tiêm một update revision trong lúc refresh đang chạy; xác nhận old refresh không ghi lùi.

### 12.5. Chạy stale-while-revalidate

Khi source age vượt 45 giây nhưng chưa vượt 90 giây, request được phép nhận stale và kích hoạt refresh nền. Đo:

- Request p99 khi refresh đang chạy.
- Tỷ lệ response stale được phép.
- Source reads/s và refresh duplicate/coalesced.
- Thời gian từ soft threshold tới khi revision mới được nhìn thấy.
- Số entry vượt hard age do refresh chậm hoặc lỗi.

### 12.6. Chạy stale-if-error

Tạo source timeout/5xx trong một khoảng đã định, ví dụ 20 giây. Xác nhận:

- Entry còn trong hard age có thể được phục vụ nếu contract cho phép.
- Metadata/telemetry đánh dấu stale-if-error, không ghi là fresh.
- Khi source phục hồi, refresh có backoff và không tạo retry storm.
- Entry đã vượt hard age bị từ chối.
- Auth revoke/NotFound/schema error không bị phân loại nhầm thành transient source outage.

### 12.7. Chạy cache cold và HPA-like burst

Khởi động nhiều cache instances/pods mới hoặc tạo namespace rỗng; tăng traffic theo nấc. So sánh tổng source reads với số pods. Kiểm tra local limiter có bị nhân theo replicas hay không và Redis L2 có được warm một lần có điều phối không. Không chạy burst lên nguồn production.

### 12.8. Lặp lại và lưu artifact kết quả

~~~text
runId
applicationVersion
cacheProviderAndVersion
ttlPolicy
refreshPolicy
stalePolicy
datasetSeed
sourceUpdateSchedule
requestRateAndConcurrency
cacheStateAtStart
podCount
sourceBudget
measurementWindow
metricsSnapshot
knownFaults
operatorNotes
~~~

Không ghi raw user data hoặc secrets vào artifact thử nghiệm. Dùng IDs tổng hợp/fingerprint đã kiểm soát.

## 13. Bảng kết quả và cách diễn giải

### 13.1. Mẫu bảng kết quả

| Biến thể | Hit ratio | Source reads/s | Request p99 | Source age p99 | Stale served | Hard violations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A — lazy 60s | 94% | 115 | 180ms | 58s | 0% | 0 |
| B — lazy 90s | 97% | 82 | 95ms | 86s | 0% | 0 |
| C — refresh 45/90 | 95% | 105 | 32ms | 49s | 4% | 0 |
| D — SWR 45/90 | 95% | 103 | 24ms | 51s | 7% | 0 |
| E — SWR+SIE | 95% | 101 | 25ms | 54s | 8% | 0 |

Đây là **số liệu giả lập để minh họa cách đọc bảng**, không phải benchmark của Caffeine/Redis hay kết quả đo trên hệ thống thật. Trong báo cáo thật cần thêm confidence/variance giữa runs, error rate, DB p99, refresh failures, memory/eviction và source update-to-visible lag.

### 13.2. Không so sánh p99 khi request mix khác nhau

Nếu một run có 80% hot keys, run khác có 40% hot keys, request p99 thay đổi có thể do workload chứ không phải TTL. Giữ request distribution cố định và báo riêng latency theo hit/miss/stale/refresh path.

### 13.3. Tính source QPS từ workload

Với request rate `R` và hit ratio `H`, ước lượng source reads/s đơn giản:

\[
\text{sourceReads/s} \approx R(1-H)
\]

Nhưng đây chỉ là ước lượng cho một request một key và không có refresh/retry/read amplification. Trong hệ thống thật:

\[
\text{sourceReads/s} =
\text{missLoads} + \text{refreshLoads} + \text{retries} + \text{otherSourceReads}
\]

Đo ở source adapter/DB metrics để xác nhận, không suy ra chỉ từ cache hit ratio.

### 13.4. Tính stale budget

Nếu hard age là 90 giây và source age p99 là 54 giây, p99 còn cách hard boundary 36 giây. Nhưng cần xem **max age**, tail distribution và outage duration; p99 đạt không có nghĩa 1% còn lại không vi phạm. Đếm hard-age violations trực tiếp và phân tích theo data class.

### 13.5. Khi refresh giảm latency nhưng tăng source load

Điều này có thể là trade-off hợp lý nếu source còn headroom và freshness SLO quan trọng. Nếu source QPS đã sát budget, giảm soft threshold từ 45 xuống 20 giây có thể refresh quá thường xuyên. Hãy thử soft threshold theo nhiều nấc, quan sát số lần refresh/value update và chọn điểm cân bằng.

### 13.6. Khi stale served ratio tăng

Stale ratio cao có thể phản ánh:

- Soft TTL quá ngắn so với refresh capacity.
- Source latency/outage kéo dài.
- Refresh worker backlog hoặc global quota quá thấp.
- Replica lag làm candidate không đạt minimum revision.
- Một tập keys hot hơn nhiều so với dự báo.

Không giảm hard age hoặc tắt gate chỉ để giảm stale metric. Xác định nguyên nhân và sửa nguồn/worker/admission hoặc thay contract cùng business owner.

## 14. Refresh orchestration: tránh stampede khi nhiều keys cùng tới soft TTL

### 14.1. Per-key single-flight

Nếu 300 requests cùng đọc một product đã soft-stale, chúng không nên tạo 300 source refreshes. Một future dùng chung theo canonical key có thể gộp công việc:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Supplier;

final class RefreshCoalescer<K, V> {
    private final ConcurrentMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();

    synchronized CompletableFuture<V> refresh(
            K key,
            Supplier<CompletableFuture<V>> loader) {
        CompletableFuture<V> existing = inFlight.get(key);
        if (existing != null) return existing;

        CompletableFuture<V> future;
        try {
            future = loader.get();
        } catch (RuntimeException error) {
            future = CompletableFuture.failedFuture(error);
        }
        inFlight.put(key, future);
        future.whenComplete(
                (value, error) -> inFlight.remove(key, future));
        return future;
    }
}
~~~

Đây là ví dụ đơn giản cho một JVM. `loader.get()` phải trả về future nhanh, không thực hiện source call đồng bộ lâu trong vùng `synchronized`. Dùng `remove(key, future)` để callback của future cũ không xóa entry mới. Quan trọng hơn, coalescer local không gộp refresh giữa các pods; Redis lock/lease hoặc coordinator có thể giảm duplicate work nhưng vẫn cần fencing/version gate.

### 14.2. Coalescing không giới hạn tổng số keys

Single-flight theo key ngăn nhiều requests refresh cùng một key, nhưng 50.000 keys khác nhau có thể đồng thời soft-stale. Cần thêm:

- Global source QPS/token budget.
- Giới hạn refresh concurrency.
- Bounded queue và deadline/priority.
- Jitter để tránh cùng soft threshold.
- Per-tenant fairness hoặc query-class quotas.
- Pause/backoff khi source p99, Hikari pending hoặc error rate tăng.

### 14.3. Refresh scheduler theo hot cohort

Đối với keys cần refresh kể cả khi không có access, scheduler có thể dùng manifest đã đo:

~~~text
for each candidate in priority order:
    if deadline passed:
        mark SKIPPED
    if source budget unavailable:
        defer with jitter
    if source age is still below soft threshold:
        skip
    if another refresh is in flight:
        coalesce
    else:
        load with timeout
        validate scope + source revision + hard age
        conditional fill
        record outcome
~~~

Không quét toàn bộ Redis keyspace để tìm entries cần refresh. Lập manifest từ workload/cache metadata có kiểm soát và đặt giới hạn số candidates.

### 14.4. Retry không được biến thành nguồn tải vô hạn

Một source timeout không có nghĩa thử lại ngay lập tức. Retry cần:

- Phân loại lỗi transient/permanent.
- Số attempts tối đa và cumulative deadline.
- Exponential backoff có jitter.
- Global retry budget.
- Circuit breaker hoặc pause khi nguồn không khỏe.
- Giữ last-known-good trong hard age nếu contract cho phép.

Schema mismatch, auth failure, invalid revision hoặc corrupted payload không nên retry như một timeout thông thường.

### 14.5. Refresh completion phải qua cùng version gate như foreground fill

~~~text
Refresh A reads revision41 and pauses.
Writer commits revision42 and advances floor42.
Refresh B reads revision42 and fills current value.
Refresh A completes late.
Conditional fill(revision41) -> REJECTED_STALE.
~~~

Không tạo một code path refresh riêng có thể gọi plain `put` trong khi foreground loader dùng CAS. Mọi source fills, refresh callbacks, warmup tasks và retry đều phải tuân cùng cache write invariant.

## 15. Ma trận thí nghiệm và fault injection

### 15.1. Ma trận TTL/refresh/stale

| ID | TTL/soft/hard | Refresh | Fault | Oracle |
| --- | --- | --- | --- | --- |
| T01 | 30s | Không | Không | Source QPS và expiry wave được đo |
| T02 | 60s | Không | Không | Source age p99/hard violations |
| T03 | 90s | Không | Không | So hit ratio với stale budget |
| T04 | Soft 45s, hard 90s | Refresh-on-access | Không | Hot keys refresh; cold keys không bị scan |
| T05 | Soft 45s, hard 90s | Scheduler | Không | Source budget toàn cụm được giữ |
| T06 | Soft 45s, hard 90s | Refresh async | Source chậm 500ms | Request latency và in-flight bounded |
| T07 | Soft 45s, hard 90s | Refresh async | Timeout/5xx | Stale-if-error chỉ trong hard age |
| T08 | Soft 45s, hard 90s | Refresh async | Replica lag 60s | Candidate dưới minimum revision bị reject |
| T09 | Soft 45s, hard 90s | Refresh async | Writer commit trong refresh | Old completion không ghi lùi |
| T10 | TTL có jitter | Refresh | Nhiều keys warm đồng thời | Expiry burst giảm, hard age không tăng |
| T11 | Expire-after-access | Không | Hot key liên tục được đọc | Source age gate vẫn giới hạn stale |
| T12 | Redis TTL 90s | App refresh | Redis failover/cold | Miss storm không vượt source budget |
| T13 | Caffeine L1 + Redis L2 | L1 warm | Pod restart burst | DB loads không nhân theo số pods |
| T14 | Negative TTL riêng | Refresh/invalidate | Entity CREATE | Old Missing không được phục vụ |
| T15 | Query generation | Refresh | INSERT làm đổi membership | Count/page/list cùng generation |

### 15.2. Kiểm tra hard-age boundary

Với hard age 90 giây, test các điểm:

| Source age | Kết quả mong đợi |
| ---: | --- |
| 0s | Fresh |
| 44s | Fresh |
| 45s | Theo định nghĩa boundary của policy; phải thống nhất dùng `>` hay `>=` |
| 46s | Soft-stale, chỉ serve nếu SWR được bật |
| 89s | Stale được phép nếu policy còn cho |
| 90s | Theo boundary đã định nghĩa; không mơ hồ |
| 91s | Hard-expired, không trả stale success |

Chọn rõ semantics tại đúng biên 45/90 giây. Một implementation dùng `>` và một implementation dùng `>=` có thể lệch một tick; test phải phản ánh contract đã công bố.

### 15.3. Kiểm tra source outage

Tiêm outage ngắn hơn và dài hơn hard age:

- Outage 10 giây trong soft-hard window: SWR/SIE có thể phục vụ stale và ghi nhận outcome.
- Outage 30 giây khi source age tăng từ 70 lên 100 giây: entry vượt hard age và phải bị từ chối.
- Source phục hồi: refresh có pacing, không để tất cả expired keys cùng retry.
- Source trả permission denied hoặc schema error: không coi là transient outage.

### 15.4. Kiểm tra refresh race

Chặn refresh A sau source read, cho writer commit revision mới, chạy refresh B và cho A hoàn tất cuối. Kiểm tra:

- Current cache revision không giảm.
- Reader có minimum revision nhận đúng version hoặc lỗi phù hợp.
- `refresh_stale_rejected` tăng đúng một lần.
- Không có stale value được trả sau khi cache writer đã reject.
- Retry của refresh A cũng không thể ghi lùi.

### 15.5. Kiểm tra multi-layer

| Tình huống | Điều phải quan sát |
| --- | --- |
| Redis L2 mới, Caffeine L1 cũ | L1 event/epoch gate chặn stale |
| Pod offline khi invalidation | Reconnect replay/reconcile hoặc hard-age expiry |
| Browser/CDN còn response cũ | Edge cache age/ETag/purge contract |
| Redis cold nhưng L1 còn hot | L1 chỉ phục vụ trong hard age và revision gate |
| Cả L1/L2 cold | Source admission bảo vệ database |

### 15.6. Test không được chỉ đo một lần

Chạy nhiều vòng với cùng seed, ghi p50/p95/p99 và max; so sánh cả run variance. Đổi một tham số mỗi lần (TTL, soft age, concurrency, stale policy) để có thể quy nguyên nhân. Nếu thay đồng thời TTL, payload, số pod và source latency, không thể kết luận tham số nào tạo khác biệt.

## 16. Bài thực hành tích hợp: catalog card với Caffeine L1 và Redis L2

### 16.1. Bối cảnh

API đọc product card theo tenant và locale. Mỗi pod có Caffeine L1, Redis là L2 dùng chung, PostgreSQL primary là nguồn có thẩm quyền; một read replica có thể được dùng cho truy vấn catalog nếu watermark đủ mới.

~~~text
HTTP request
   |
   v
Freshness-aware cache facade
   |
   +--> Caffeine L1
   |       |
   |       +--> Fresh / soft-stale decision
   |
   +--> Redis L2
   |       |
   |       +--> Envelope + source revision + sourceAsOf
   |
   +--> Source loader (bounded admission)
           |
           +--> Read replica if watermark >= minRevision
           +--> Primary for stronger read requirement

Writer transaction
   |
   +--> Product row + revision + outbox row (same DB commit)
                    |
                    v
             Invalidation consumer
                    |
                    +--> Advance Redis floor/epoch (monotonic)
                    +--> Notify/reconcile Caffeine L1 pods
~~~

Đây là kiến trúc minh họa. Một ứng dụng không nhất thiết phải có tất cả thành phần; chọn theo yêu cầu read-your-writes, stale budget, số pods, event durability và chi phí vận hành.

### 16.2. Chính sách ban đầu

| Thành phần | Giá trị thử nghiệm |
| --- | --- |
| Soft age | 45 giây |
| Hard age | 90 giây từ sourceAsOf |
| Caffeine expire-after-write | 90 giây hoặc ngắn hơn theo capacity policy |
| Caffeine refresh-after-write | 45 giây cho hot entries có access |
| Redis TTL | Tối đa remaining hard age, có thể jitter rút ngắn |
| Refresh concurrency | Tối đa 1/key/pod; có global source admission |
| Source budget | 120 reads/s toàn workload minh họa |
| Read-your-writes | Minimum revision do writer trả về |
| Stale-if-error | Chỉ catalog, còn trong hard age |
| Authorization/inventory action | Không dùng stale catalog cache làm authority |

Lưu ý: cấu hình Caffeine refresh-after-write 45 giây là access-triggered. Redis TTL là storage expiry. Soft age được tính từ sourceAsOf trong facade; không giả hai provider timer tự đồng nhất.

### 16.3. Quy trình thực hiện

1. **Tạo dataset:** ít nhất 1.000 product cards, revision bắt đầu từ 1, sourceAsOf có thể kiểm soát; tạo hot cohort 100 keys.
2. **Tạo source adapter:** hỗ trợ primary/replica mode, injected latency, timeout, replica watermark và source-read counter.
3. **Tạo envelope:** value, schemaVersion, tenant, locale, revision, sourceAsOf, cachedAt.
4. **Tạo cache facade:** lookup L1 → L2 → source; kiểm tra freshness và minimum revision trước khi trả.
5. **Tạo refresh coordinator:** per-key coalescing, bounded queue, global QPS/concurrency, timeout và retry budget.
6. **Tạo conditional writer:** không cho revision thấp hơn current floor; dùng Redis Lua hoặc versioned namespace cho L2.
7. **Tạo invalidation path:** DB commit/outbox → consumer advance epoch/floor → L1 event/reconciliation.
8. **Tạo instrumentation:** cache outcomes, source age, refresh results, source QPS, p99, hard-age violations và stale responses.
9. **Chạy A–E:** lazy 60s, lazy 90s, refresh 45/90, SWR 45/90 và SWR+SIE.
10. **Fault inject:** DB chậm, replica lag, Redis timeout, writer commit trong refresh, pod L1 offline và TTL wave.
11. **So kết quả:** chỉ giữ biến thể thỏa freshness contract, source budget, request SLO và memory budget.
12. **Ghi quyết định:** nêu cấu hình, giả định, giới hạn, runbook và lý do không chọn các phương án còn lại.

### 16.4. Contract cho cache facade

~~~java
public interface ProductCardCache {
    ProductSnapshot get(
            ProductKey key,
            long minimumRevision,
            ReadPolicy policy);

    void invalidate(
            ProductKey key,
            long committedRevision);
}
~~~

Facade là điểm tập trung để kiểm tra age/revision và phân biệt stale policy. Implementation cần:

- Không trả cache hit trước khi kiểm tra minimum revision.
- Lấy L2 trước source khi L1 miss, nhưng phân biệt Redis miss với Redis failure.
- Không fallback vô hạn vào DB khi L2 lỗi.
- Không trả stale vượt hard age.
- Coalesce refresh theo canonical key.
- Conditional fill ở mỗi layer có thể bị old loader ghi muộn.
- Phát metric về outcome và source revision, không log raw payload nhạy cảm.

### 16.5. Các kết quả tối thiểu cần nộp trong báo cáo thí nghiệm

- Bảng cấu hình A–E và source budget.
- Biểu đồ request p50/p95/p99 theo cache outcome.
- Biểu đồ source QPS và DB p99 trong warmup/measurement/TTL wave.
- Phân bố source age p50/p95/p99/max và số hard-age violations.
- Refresh attempts/success/failure/in-flight/coalesced/stale-rejected.
- Redis memory/eviction/command latency và Caffeine heap/GC.
- Kết quả deterministic test khi writer commit trong refresh.
- Quyết định chọn cấu hình cùng freshness contract và giới hạn đã biết.

## 17. Chọn TTL và refresh policy từ dữ liệu

### 17.1. Bắt đầu từ hard freshness, không bắt đầu từ hit ratio

Nếu business nói mô tả catalog không được cũ quá 90 giây, đặt hard age 90 giây là ràng buộc. Sau đó chọn soft age sao cho refresh có đủ thời gian hoàn tất trước hard boundary với source p99 và queue delay thực tế. Nếu refresh p99 là 8 giây, queue wait p99 là 12 giây và source snapshot lag p99 là 10 giây, soft age 45 giây chỉ còn khoảng 25 giây buffer; nếu các tail tăng, cần điều chỉnh.

### 17.2. Soft age nên phản ánh refresh lead time

Một ước lượng:

\[
\text{refreshLeadTime} =
\text{queueWait}_{p99} +
\text{sourceLoad}_{p99} +
\text{cacheWrite}_{p99} +
\text{eventualRetryMargin}
\]

Chọn soft age đủ sớm để còn khoảng trống trước hard age. Đây là cách lập ngân sách, không phải công thức bảo đảm; tail latency tương quan và outage dài có thể vượt estimate. Đo commit-to-visible và source age thực.

### 17.3. TTL dài có thể hợp lý nếu hard gate tồn tại

Một cache entry có thể được giữ trong storage 10 phút để giảm DB load, trong khi reader chỉ phục vụ nó khi source age ≤ 90 giây và revision đáp ứng minimum. Sau 90 giây, entry vẫn tồn tại để hỗ trợ diagnostics/refresh nhưng không được trả như fresh. Cách này chỉ hợp lý khi cache facade thực sự enforce hard gate trên mọi read path; TTL dài mà có path bypass gate sẽ tạo rủi ro.

### 17.4. TTL ngắn không luôn làm dữ liệu mới hơn

Nếu source replica lag 2 phút, TTL 10 giây chỉ khiến ứng dụng load replica thường xuyên hơn; mỗi lần vẫn nhận snapshot cũ. Nguồn mới hơn, watermark, primary routing hoặc event propagation mới giải quyết được freshness. TTL ngắn có thể làm tăng source load mà không cải thiện source age.

### 17.5. Refresh-ahead cần cân nhắc read frequency

Với Caffeine refresh-after-write, key không được truy cập sau soft threshold có thể không refresh. Với scheduler, key ít được dùng vẫn tiêu thụ source quota. Chọn refresh-on-access cho hot entries; scheduler chỉ dành cho cohort quan trọng đã được đo, có quota và deadline.

### 17.6. Có thể chia tier theo giá trị và tần suất

| Tier | Ví dụ | Chính sách thử |
| --- | --- | --- |
| Tier 0 — critical display | Homepage/category top keys | Refresh sớm, source quota riêng |
| Tier 1 — normal hot | Product cards phổ biến | Refresh-on-access, SWR trong hard age |
| Tier 2 — long tail | Product ít đọc | Lazy load, TTL phù hợp |
| Tier 3 — one-off/large | Query hiếm, payload lớn | Có thể không cache hoặc admission nghiêm |
| Sensitive authority | Permission, reservation, final price | Không dùng stale display cache làm quyết định |

Tier phải dựa trên workload, chi phí source và business value; không đưa user-specific data vào shared hot cohort chỉ vì nó có nhiều hits.

## 18. Vận hành và cảnh báo

### 18.1. Các metric custom cần theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| `cache_source_age_seconds` | Source age của value đang được serve (histogram) |
| `cache_freshness_state_total` | Response theo fresh/soft-stale/hard-rejected |
| `cache_refresh_attempts_total` | Refresh được bắt đầu |
| `cache_refresh_failures_total` | Refresh lỗi theo nhóm lỗi |
| `cache_refresh_inflight` | Số refresh đang chạy |
| `cache_refresh_rejected_stale_total` | Candidate cũ bị từ chối |
| `cache_min_revision_rejected_total` | Cache value không đạt caller revision |
| `cache_source_load_duration_seconds` | Source load latency |
| `cache_source_loads_total` | Source loads thực tế |
| `cache_commit_to_visible_seconds` | Lag commit tới reader thấy revision mới |

Đây là metric gợi ý do ứng dụng instrument, không phải mặc định của Caffeine/Spring Cache. Dùng labels có cardinality hữu hạn như cache region, layer, data class, outcome và error category.

### 18.2. Cảnh báo freshness

- Source age p99 tiến sát hard age qua nhiều cửa sổ.
- Có response vượt hard age hoặc minimum revision gate bị bypass.
- Commit-to-visible lag vượt freshness SLO.
- Refresh failures/in-flight/backlog tăng đồng thời với stale served ratio.
- Replica watermark tụt sau minimum revision.
- Stale fill rejection tăng bất thường, thường cùng source latency hoặc replica lag.

### 18.3. Cảnh báo nguồn và cache

- Source QPS hoặc weighted query units vượt budget.
- DB p99, Hikari pending, CPU/IOPS/lock wait tăng.
- Redis GET/PUT timeout, memory/RSS hoặc eviction churn tăng.
- Caffeine heap/GC pause tăng sau refresh burst.
- Retry amplification hoặc refresh queue oldest age vượt deadline.

### 18.4. Phân biệt refresh failure với hard-age violation

Một refresh có thể fail nhưng entry vẫn nằm trong soft-hard window; stale-if-error có thể cho phép phục vụ. Đó là refresh failure nhưng chưa phải hard-age violation. Khi entry vượt hard age, không được ghi outcome thành stale-allowed. Tách metric để on-call không đánh giá sai mức độ sự cố.

### 18.5. Runbook khi source chậm

1. Kiểm tra source p99, DB pool, replica lag và query class.
2. Giảm/pause refresh jobs và retries; giữ foreground source admission.
3. Chỉ phục vụ stale trong hard age và data class được phép.
4. Kiểm tra refresh backlog, per-key coalescing và global budget.
5. Khi source hồi phục, tăng refresh rate từ từ, không cho toàn bộ expired keys cùng retry đồng thời.
6. Xác minh source age/revision hội tụ trước khi đóng incident.

### 18.6. Runbook khi refresh cũ ghi đè dữ liệu mới

1. Thu source revision của refresh cũ, revision current và event/floor đã áp.
2. Xác định cache writer có atomic conditional fill hay chỉ plain PUT.
3. Tạm dừng refresh path có thể ghi lùi; giữ reader minimum-revision gate.
4. Advance canonical epoch/floor theo nguồn có thẩm quyền nếu protocol hỗ trợ.
5. Reconcile L1/L2 và xác minh response revision qua nhiều pods.
6. Tái hiện bằng latch; thêm regression test cho completion order đảo.

### 18.7. Runbook khi stale-if-error kéo dài

Không kéo dài hard age chỉ để giữ availability. Xác định data class, source outage duration, source snapshot age và policy đã duyệt. Với catalog có thể hiển thị degraded state nếu còn trong hard bound; với permission, stock reservation hoặc final price, route authority/fail closed theo contract.

## 19. Tình huống thực hành và cách diễn giải

### A. TTL 30 giây làm hit ratio giảm nhưng source age tốt

Một run có hit ratio 88%, source age p99 20 giây, DB p99 vẫn trong budget. Một run TTL 90 giây có hit ratio 98% nhưng source age p99 100 giây và có hard-age violations.

**Diễn giải:** Cấu hình hit cao hơn không đạt contract. Có thể thử refresh-ahead để giảm latency mà vẫn giữ hard age, nhưng phải đo thêm background source load.

### B. Expire-after-access giữ hot key mãi

Một product được đọc liên tục mỗi 20 giây. TTL expire-after-access là 60 giây nên entry không expire; source update mỗi phút nhưng cache vẫn giữ revision cũ.

**Diễn giải:** Idle eviction không thay source freshness. Thêm source-age/revision gate hoặc refresh policy; không giảm TTL access rồi tuyên bố freshness đã được đảm bảo.

### C. Caffeine refresh-after-write không chạy cho key ít đọc

Một key được warm lúc startup nhưng không ai truy cập trong 3 phút. Team kỳ vọng refresh-after-write chạy đúng mốc 45 giây, nhưng lần đọc tiếp theo mới phát hiện key đã hết hạn.

**Diễn giải:** Refresh-after-write của Caffeine được kích hoạt theo access; key không được đọc có thể không refresh. Dùng scheduler có manifest nếu key đó cần fresh dù không có request.

### D. Refresh chậm khiến request vẫn nhận bản cũ

Entry soft-stale 50 giây, refresh đang chạy 4 giây; API trả revision41 nhanh, sau đó refresh lấy revision42.

**Diễn giải:** Có thể đúng với SWR nếu source age vẫn dưới hard age và data class cho phép. Ghi outcome stale-allowed, không ghi fresh; kiểm tra request có minimum revision hay không.

### E. Refresh lỗi nhưng stale vẫn được trả

DB timeout 10 giây, source age hiện tại 62 giây, hard age 90 giây. Catalog vẫn được phục vụ revision41.

**Diễn giải:** Có thể hợp lệ theo stale-if-error; ghi refresh failure và stale response riêng. Nếu outage kéo dài làm source age vượt 90 giây, response phải chuyển sang degraded/error theo contract.

### F. Source age mới nhưng revision thấp hơn caller yêu cầu

Caller vừa commit revision42, cache entry revision41 có sourceAsOf mới do một replica metadata sai lệch.

**Diễn giải:** Timestamp age không thay minimum revision. Bỏ cache hit, route primary/đợi watermark hoặc trả retryable error; không trả revision41 cho read-your-writes.

### G. Refresh revision41 hoàn tất sau revision42

Refresh A đọc rev41 và pause; writer commit42; refresh B put42; A hoàn tất cuối.

**Diễn giải:** Nếu current value thành rev41, thiếu version gate ở cache writer. Áp CAS/epoch fence và test bằng latch. Caffeine single-flight không thay thế source ordering.

### H. TTL 90 giây nhưng source replica lag 2 phút

Mỗi cache miss đều đọc replica cũ. Cache entry chỉ vừa put nhưng source snapshot đã stale.

**Diễn giải:** TTL ngắn hay dài không sửa replica lag. Dùng watermark/minimum revision, primary fallback có quota hoặc defer response theo freshness contract.

### I. Redis TTL còn 50 giây nhưng source age đã 100 giây

Payload được warm từ snapshot cũ và Redis expiry chưa đến. Reader chỉ nhìn PTTL rồi trả value.

**Diễn giải:** PTTL nói về storage lifetime, không phải source age. Kiểm tra envelope và hard gate trên read path; không dùng TTL remaining làm freshness.

### J. Caffeine L1 fresh theo local clock nhưng Redis L2 đã advance epoch

Pod B không nhận event, local L1 có revision cũ nhưng expire-after-access liên tục được kéo dài.

**Diễn giải:** Cần epoch/minRevision check hoặc hard source age; Pub/Sub không replay cho subscriber offline. Theo dõi L1 revision gap theo pod.

### K. Stale-if-error vô tình áp cho authorization

Một shared cache facade bắt mọi exception và trả last-known-good, bao gồm lỗi permission provider.

**Diễn giải:** Sai phân loại lỗi. Stale policy phải theo data class/error category; authorization revoke hoặc policy lookup không được dùng stale allow nếu contract yêu cầu hiệu lực ngay.

### L. TTL jitter giảm expiry burst nhưng kéo dài hard age

Team chọn TTL ngẫu nhiên 80–110 giây cho hard age 90 giây; một số entries tồn tại 110 giây.

**Diễn giải:** Jitter không được kéo dài vượt hard age. Rút ngắn trong bound hoặc tính remaining freshness từ sourceAsOf rồi cap TTL.

### M. Refresh worker tạo 500 requests cho một hot key

Một burst 500 requests cùng soft-stale, mỗi request khởi chạy source loader.

**Diễn giải:** Thiếu per-key coalescing. Gộp thành một in-flight refresh trong phạm vi instance; nếu nhiều pods, thêm global coordination/admission và revision gate.

### N. 50.000 keys đồng loạt soft-stale

Per-key coalescing hoạt động nhưng mỗi key có một refresh; tổng source concurrency tăng đột biến.

**Diễn giải:** Single-flight không giới hạn tổng keys. Cần bounded queue, global source QPS/concurrency, priority, jitter và pause khi source p99 vượt budget.

### O. Cache miss rate thấp nhưng Redis eviction tăng

Warmup/refresh nạp nhiều payload lớn; Redis memory tăng, eviction đẩy hot keys khác ra ngoài. Miss rate tăng sau đó và DB QPS cũng tăng.

**Diễn giải:** Refresh/prewarm làm working set pollution. Đo bytes/value, Redis RSS, eviction, cache reuse và memory headroom; giảm admission hoặc bỏ cache các values ít reuse.

### P. Hard-age violations bằng zero vì metric chỉ đo cachedAt

Dashboard tính age từ lúc Redis put, không dùng sourceAsOf. Replica lag 70 giây bị che khuất.

**Diễn giải:** Metric sai oracle. Instrument source snapshot age và revision; kiểm thử source adapter cung cấp provenance đúng.

### Q. Test dùng sleep pass trên laptop, flaky trên CI

Test sleep 100ms rồi kỳ vọng refresh đã xong; CI chạy chậm nên assertion xảy ra trước completion.

**Diễn giải:** Dùng fake ticker/clock cho expiry và latch/future timeout cho concurrency. Sleep không tạo happens-before relation.

### R. TTL tăng từ 60 lên 120 giây làm source QPS giảm một nửa

Hit ratio tốt lên nhưng source age max tăng và một số updates không hiện trong SLA.

**Diễn giải:** Cần cân bằng với hard freshness; thử soft refresh trước hard age, không kéo dài TTL vượt contract chỉ vì DB QPS giảm.

## 20. Checklist trước khi chấp nhận TTL/refresh/stale policy

### 20.1. Freshness contract

- [ ] Data class và business owner đã được xác định.
- [ ] Có soft age, hard age và semantics rõ tại đúng boundary (dùng `>` hay `>=`).
- [ ] Hard age tính từ sourceAsOf hoặc revision/watermark có thẩm quyền, không chỉ từ cachedAt.
- [ ] Minimum revision/read-your-writes được kiểm tra độc lập với source age.
- [ ] Stale-while-revalidate và stale-if-error được bật riêng theo data class.
- [ ] Authorization, reservation, final price và quyết định nhạy có policy authority riêng.
- [ ] Source error, NotFound, permission denied, schema error và replica lag được phân loại khác nhau.

### 20.2. TTL, refresh và cache provider

- [ ] Đã phân biệt expire-after-write với expire-after-access.
- [ ] Đã xác minh refresh-after-write của Caffeine là access-triggered theo version đang dùng.
- [ ] Key không được access có scheduler/expiry behavior phù hợp với contract.
- [ ] Redis TTL được xem là storage bound; application reader vẫn kiểm tra source age/revision.
- [ ] Spring Cache TTL/refresh semantics đã được xác minh theo provider, không suy từ abstraction.
- [ ] TTL jitter không kéo dài quá remaining hard age.
- [ ] Refresh failures không giữ stale vô hạn.
- [ ] Cache eviction và TTL expiry được đo riêng.

### 20.3. Đồng thời và tải nguồn

- [ ] Có per-key single-flight/coalescing.
- [ ] Có global source QPS/concurrency budget và bounded queue.
- [ ] Retry có backoff/jitter, max attempts, deadline và retry budget.
- [ ] Refresh completion dùng cùng conditional fill/version gate với foreground loader.
- [ ] Out-of-order completion không làm revision giảm.
- [ ] Source p99/Hikari pending/replica lag có stop hoặc throttle condition.
- [ ] Cold cache, TTL wave và nhiều pod scale-out không tạo miss storm vượt budget.

### 20.4. Đo lường và thử nghiệm

- [ ] Cùng workload, seed, request distribution và source update schedule cho các biến thể.
- [ ] Có warmup/measurement window/cooldown được ghi rõ.
- [ ] Đo hit/miss, source QPS, request p95/p99, source age percentiles/max và hard-age violations.
- [ ] Đo refresh attempts/success/failure/in-flight/coalesced/stale-rejected.
- [ ] Đo Redis memory/eviction/latency và Caffeine heap/GC.
- [ ] Fake ticker/clock được dùng cho time-based unit tests.
- [ ] Latch/barrier được dùng để ép refresh race; mọi wait có timeout và cleanup.
- [ ] Test provider thật và source integration cho các semantics cần thiết.
- [ ] Kết quả benchmark minh họa được gắn nhãn; không nhầm với số liệu production.

### 20.5. Vận hành và an toàn

- [ ] Metrics có cardinality hữu hạn, không gắn raw keys/PII tùy ý.
- [ ] Dashboard phân biệt stale-allowed, stale-rejected và hard-age violation.
- [ ] Runbook có bước pause refresh, giữ source admission và xác minh revision.
- [ ] Stale-if-error không áp dụng cho mọi exception.
- [ ] Reader gate chạy cả trên cache hits, không chỉ loader.
- [ ] Có cách reconcile L1 khi pod offline hoặc event invalidation bị mất.
- [ ] Không dùng cache warmup/refresh để bypass tenant/permission scope.
- [ ] Có rollback policy nếu cấu hình mới làm DB/Redis/JVM vượt capacity.

### 20.6. Bốn câu hỏi trước khi đưa vào production

1. **Dữ liệu cũ được phép tới đâu?** Hard age và minimum revision có rõ cho từng data class không?
2. **Ai làm mới và với ngân sách nào?** Caffeine access refresh, Redis scheduler hay event-driven worker; QPS/concurrency có bounded không?
3. **Nếu refresh thất bại thì sao?** Stale-if-error còn trong hard age, degraded/error sau hard age, và sensitive actions có authority riêng không?
4. **Làm sao biết kết quả đúng?** Source age/revision, request SLO, source QPS, refresh race và multi-layer behavior đã được test/đo chưa?

**Ghi nhớ:** TTL kiểm soát vòng đời entry; refresh kiểm soát thời điểm nạp lại; stale policy quyết định liệu response cũ có được phép phục vụ. Ba cơ chế này chỉ tạo thành một thiết kế an toàn khi gắn với **source age/revision có thẩm quyền, hard freshness contract, conditional fill, source budget và phép đo thực tế**. Đừng chọn cấu hình chỉ vì hit ratio cao hoặc request nhanh: cache tốt phải đáp ứng freshness đã cam kết, giữ tải nguồn trong giới hạn và có hành vi rõ khi nguồn chậm, refresh thất bại hoặc dữ liệu mới xuất hiện trong lúc refresh cũ còn chạy.
