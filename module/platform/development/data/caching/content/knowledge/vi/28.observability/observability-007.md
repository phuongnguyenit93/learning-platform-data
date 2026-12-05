# Quan sát điểm nóng theo vùng cache hoặc nhóm khóa

> **Học phần:** DATA_CACHING · **Chương:** Quan sát hệ thống

Một nền tảng học trực tuyến có 12 Spring Boot instances, mỗi instance dùng Caffeine L1, Redis Cluster là L2, PostgreSQL là nguồn dữ liệu. Dashboard chung báo **cache hit ratio 96%**, nên nhóm nghĩ tầng cache đang hoạt động tốt. Tuy vậy, API `GET /api/public/courses?category=42` có p99 tăng từ 45 ms lên 1.800 ms, Redis primary ở một shard đạt CPU cao, còn database phải chạy nhiều truy vấn bảng `courses`. Các vùng cache khác vẫn ổn. Khi nhìn kỹ, 10 khóa kết quả truy vấn theo cùng danh mục liên tục hết hạn hoặc bị invalidate theo mỗi lần cập nhật `popularity_score`; một số giá trị JSON cũng quá lớn, làm mạng và serializer trở thành nút thắt.

Vấn đề không thể giải bằng một con số hit ratio toàn hệ. Phải biết **vùng cache nào**, **nhóm khóa nào**, **operation nào**, **instance/tier/shard nào**, **đường invalidation hay refresh nào** đang tạo tải và gây chậm. Đây là mục đích của quan sát điểm nóng (*hotspot observability*).

Trong module **DATA_CACHING**, chúng ta học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng: cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với Caffeine, Redis và Spring Cache. Bài học này tập trung vào việc **xác định, phân loại, đo và xử lý điểm nóng theo cache region hoặc key group**, gắn tín hiệu cache với Redis Cluster, database, request latency, consistency và chi phí vận hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache region/cache name**, **namespace**, **key group**, **hot key**, **hot shard/slot** và **hot query family**.
2. Nhận ra nhiều loại điểm nóng: read QPS, miss storm, key/value lớn, eviction churn, TTL synchronization, write/invalidation fan-out và skew theo tenant.
3. Tính hit ratio **riêng L1, L2, end-to-end**, source load amplification, load cost và các tỷ lệ theo đúng mẫu số.
4. Thiết kế metric có nhãn giới hạn cardinality theo cache family/operation/tier/group class, không log raw key hoặc dữ liệu nhạy cảm.
5. Sử dụng Caffeine stats, Spring Cache/Micrometer, Redis INFO/commandstats/latency/SLOWLOG và các tín hiệu cluster một cách đúng giới hạn của từng nguồn.
6. Xây group classifier, top-K estimation/sampling, dashboards, alert và drill-down có bảo vệ riêng tư.
7. Điều tra một điểm nóng từ API p99 → JVM L1 → Redis L2/shard → nguồn → invalidation pipeline.
8. Thiết kế biện pháp giảm tải phù hợp: cache key normalization, TTL jitter, single-flight, key splitting/replication có kiểm soát, batching và hạn chế invalidation.
9. Kiểm thử observability và fault/load scenarios, phân biệt correlation với nguyên nhân.
10. Xây runbook triage và chứng minh hiệu quả bằng số liệu trước/sau, không chỉ nhìn Redis hit count.

## 2. Thuật ngữ: vùng cache, namespace và nhóm khóa

| Khái niệm | Ý nghĩa | Ví dụ | Cần quan sát |
| --- | --- | --- | --- |
| **Cache region/cache name** | Tập logical entries ứng dụng quản lý cùng policy | `courseDetailsV4`, `categoryPagesV3` | Hit/miss/evict/latency theo family |
| **Namespace/prefix** | Quy ước đặt tên key trong provider | `course-page:v3:...` | Bytes/QPS theo prefix nếu có instrumentation |
| **Key group** | Tập khóa chia sẻ dependency/pattern nghiệp vụ | `category=42`, `sort=popular`, `tenantTier=premium` | Skew, churn, invalidation fan-out |
| **Hot key** | Một khóa nhận lượng requests hoặc bytes lớn bất thường | Trang đầu của category phổ biến | QPS, p99, payload bytes |
| **Hot query family** | Nhiều biến thể key phục vụ cùng query domain | Course search pages | Miss/source QPS, cost |
| **Hot shard/slot** | Tải tập trung vào partition của Redis Cluster | Một primary có command latency cao | CPU, network, ops/s, slot mapping |
| **Cold key/group** | Ít truy cập, lưu nhiều hoặc churn | Trang 100 của filter hiếm | Memory hiệu quả, admission |
| **Invalidation hotspot** | Nhóm liên tục bị xóa/version bump | Category đổi popularity mỗi giây | Evictions/s, generation churn |

**Cache region** là đơn vị logic ở application framework; **Redis Cluster shard** là đơn vị vật lý. Một region có thể trải đều trên nhiều shards; nhiều regions cũng có thể dồn vào một shard. Không suy “region nóng” = “một Redis node nóng” mà không nhìn phân phối key→slot.

### 2.1. Ví dụ phân cấp một key

~~~text
service: DATA_CACHING
cache region: courseSearchPagesV4
namespace: course-search:v4
tenant class: large
query family: public-course-search
group class: category-page
group id (internal, không metric label): tenant17/category42
specific key: course-search:v4:t17:category42:popular:p0:s20:g31
Redis Cluster slot: derived from key/hash tag
Redis primary: node phụ trách slot tại thời điểm đo
~~~

Trong metrics, có thể chỉ dùng **region + group class + operation + tier + outcome**. Nếu muốn biết nhóm category cụ thể, dùng **top-K bounded diagnostics** có quyền/retention, không đưa hàng triệu category IDs vào Prometheus labels.

### 2.2. Không phải namespace nào cũng ứng với một region

Một `RedisCacheManager` có thể tạo key theo cache name/prefix; một `StringRedisTemplate` custom có thể dùng cấu trúc khác. Caffeine L1 không có Redis prefix nếu key object của nó là `CatalogKey`. Thiết kế một **taxonomy chung** tại application boundary thay vì chỉ parse raw Redis string để suy cache family.

### 2.3. Cùng key name, nhiều workload khác nhau

Một value có thể được load bởi request người dùng, scheduler warm-up, retry worker và invalidation listener. Khi đo, phân biệt `cause=USER_READ / PREWARM / REFRESH / RECONCILE` qua tập enum nhỏ; nếu không, dashboard có thể coi warm-up cố ý là tải user.

## 3. “Điểm nóng” không chỉ có nghĩa nhiều lượt GET

Một key có 10.000 GET/s nhưng 99,99% hit Caffeine với value 200 bytes có thể rất rẻ. Một group chỉ 100 GET/s nhưng liên tục miss và query database 500 ms có thể là điểm nóng ảnh hưởng p99 và chi phí. Cần tối thiểu năm chiều:

1. **Tần suất:** operations/s và request share theo region/group.
2. **Độ trễ:** p50, p95, p99 của L1, L2, load nguồn, serialization và toàn endpoint.
3. **Dung lượng:** bytes/value, tổng retained bytes, số keys, network bandwidth.
4. **Churn:** expiry, eviction, invalidation, generation bumps, refreshes và writes.
5. **Tác động:** DB QPS/CPU, rate limits, timeout/error, người dùng/tenant, correctness/freshness.

### 3.1. Các loại hotspot và tín hiệu

| Loại | Dấu hiệu đặc trưng | Nguyên nhân có thể | Tín hiệu đối chiếu |
| --- | --- | --- | --- |
| **Read-hot key** | Một key nhận phần lớn GET | Homepage/top category | GET/s, L1 share, Redis network |
| **Miss-hot group** | Miss/s cao, hit ratio thấp | TTL ngắn, key không canonical | Source QPS, miss entropy |
| **Big-value hotspot** | Ít GET nhưng nhiều bytes/s | Snapshot/page JSON lớn | Serialization p99, network |
| **Memory-hot cold group** | Nhiều bytes nhưng ít hits | Too many variants, long TTL | Bytes/key, evictions, admission |
| **Invalidation-hot group** | Evict/bump liên tục | Update nóng, group quá rộng | Event QPS, invalidation lag |
| **Expiry hotspot** | Miss burst theo chu kỳ | Đồng bộ TTL hoặc batch preload | Time series expiry/miss spike |
| **Hot shard/slot** | Một node CPU/network cao | Hash-slot skew hoặc hash tags thô | Per-node ops/s, slot distribution |
| **Stampede hotspot** | Miss tăng đột biến, nhiều loads cùng key | Chưa single-flight, timeout, deploy | Concurrent loaders, DB pool wait |
| **Error hotspot** | Timeout chỉ ở một group/tier | Big key, network, dependency | Error class, p99, commandstats |
| **Consistency hotspot** | Stale reads sau updates | Event lag, L1 pointer cũ, replica lag | Source revision, lag, stale fills |

**Có thể đồng thời nhiều loại.** Một hot category bị invalidate sau mỗi bài được publish có thể vừa là read hotspot, vừa là miss hotspot, vừa làm DB và Redis network bùng tải.

## 4. Đặt câu hỏi đúng trước khi vẽ dashboard

~~~text
T1. Endpoint nào/tenant class nào thật sự chậm hoặc tốn tiền?
T2. Region/cache family nào nằm trên đường request đó?
T3. Hotspot là nhiều GET, nhiều miss, big values hay invalidation?
T4. L1 còn hấp thụ bao nhiêu traffic trước khi tới Redis?
T5. Redis L2 hot ở namespace hay node/slot nào?
T6. Source đang load các query nào, bao nhiêu concurrent loaders?
T7. Hệ có phải đang trả stale/khác version hoặc có errors không?
T8. Sau một biện pháp, p99/cost/freshness có cải thiện mà không chuyển tải?
~~~

Một chart có nhãn “Redis hits: 1 tỷ” không trả lời được các câu hỏi này. Dashboard phải nối **business route → cache region → key group → tier → physical resource → source**.

### 4.1. Ưu tiên ảnh hưởng tới người dùng

Ví dụ một region chiếm 60% Redis operations nhưng p99 2 ms và không ảnh hưởng endpoint quan trọng; region khác chỉ 5% commands nhưng mỗi miss chạy query 1 giây. Đừng tối ưu region lớn nhất theo command count nếu mục tiêu là giảm p99/cost cho workload trọng yếu.

### 4.2. Quan sát trước khi can thiệp

Các thay đổi như tăng TTL, tách keys, invalidate toàn group hoặc di chuyển slot có thể tăng độ stale, memory hoặc biến hot load sang nơi khác. Thu baseline trước, đặt giả thuyết, canary, đo hiệu quả và rollback nếu correctness hoặc source budget xấu đi.

## 5. Hit ratio phải có mẫu số rõ ràng

Giả sử có \(R\) requests đủ điều kiện dùng cache; trong L1, \(H_1\) hit và \(M_1\) miss. Trong số L1 misses, Redis L2 có \(H_2\) hit và \(M_2\) miss. Bỏ qua errors/bypass để đơn giản:

\[
R = H_1+M_1,\quad M_1=H_2+M_2.
\]

L1 hit ratio:

\[
h_1 = \frac{H_1}{H_1+M_1}.
\]

L2 **conditional hit ratio**:

\[
h_2 = \frac{H_2}{H_2+M_2}.
\]

End-to-end cache hit ratio:

\[
h_{\mathrm{end}}=\frac{H_1+H_2}{R}
 = h_1+(1-h_1)h_2.
\]

Nếu \(h_1=0.80\) và \(h_2=0.90\):

\[
h_{\mathrm{end}}=0.80+0.20\times 0.90=0.98.
\]

Hệ có **98% end-to-end cache hits**, nhưng **10% của những request tới Redis L2 vẫn miss**. Khi Redis sự cố, traffic fallback không tăng bằng 100% R nếu L1 còn hoạt động, nhưng có thể tăng rất mạnh.

### 5.1. Một ví dụ tính từ counters

| Biến | Trong một phút | Giải nghĩa |
| --- | ---: | --- |
| Requests đủ điều kiện | 600.000 | Không gồm bypass/không đủ quyền |
| L1 hits | 480.000 | 80% request |
| L1 misses | 120.000 | Đi tới L2 |
| L2 hits | 108.000 | 90% của L1 misses |
| L2 misses | 12.000 | Có thể đi source |
| End-to-end hits | 588.000 | 98% request |
| Source reads do cache misses | Tối đa 12.000 nếu 1 miss/1 read | Coalescing có thể giảm |

Các con số trên là **mô hình một lookup đơn giản**. Một request có thể dùng nhiều key, có thể bypass, load nguồn nhiều lần hoặc fail; khi đó cần phân biệt **request-level outcome** với **cache-operation-level counters**.

### 5.2. Không tính GET error là miss bình thường

Một Redis timeout **không chứng minh key vắng mặt**. Cần `outcome=ERROR` riêng, `BYPASS` khi circuit breaker mở và `EXPIRED` khi value không đáp ứng deadline. Gộp lỗi vào miss làm chart “hit ratio thấp” che khuất outage.

### 5.3. Một request có thể có nhiều cache operations

Trang chi tiết có thể đọc category, permission và course object; trong request xuất hiện 3 L1 lookups, 2 L2 lookups. Không chia tổng cache hits của cả ba regions cho số HTTP requests để gọi là hit ratio; mẫu số/đơn vị thống kê phải được ghi rõ.

### 5.4. Simpson's paradox: trung bình che vùng nóng

~~~text
Region A (public catalog): 990.000 hits / 1.000.000 lookups = 99%
Region B (course search):   10.000 hits /   100.000 lookups = 10%

Toàn hệ: 1.000.000 / 1.100.000 ~ 90,9% hits.
~~~

Một dashboard báo “~91% hit ratio” không thể hiện region B đang miss 90%, có thể là điểm nóng DB. Cần phân rã theo cache family và nhóm có ý nghĩa.

## 6. Dùng khối lượng thực: QPS, bytes/s, duration và cost

Một key GET 5.000 lần/giây, mỗi value 2 KiB, sẽ tạo ước tính **~9,8 MiB/s** payload nếu tất cả đi qua Redis. Nếu Caffeine L1 hấp thụ 95%, Redis chỉ thấy ~250 GET/s, ~0,49 MiB/s payload theo các giả định đơn giản.

Với một key 512 KiB được đọc 200 lần/s từ Redis, payload ước tính **100 MiB/s** trước overhead/protocol/compression. Key này có QPS thấp hơn nhưng **network-hot** hơn.

### 6.1. Các đại lượng cần ghi riêng

~~~text
lookupCount        = number of attempted cache lookups
hitCount           = valid cache hits
missCount          = successful lookups without usable value
errorCount         = provider failures
sourceLoadCount    = actual source fetch executions
payloadBytes       = serialized bytes actually moved/retained
duration           = operation duration
evictionCount      = entries removed under capacity/expiry policy
invalidationCount  = explicit business-driven removes/version bumps
~~~

Một số provider gộp những dạng eviction/expiration trong statistics hoặc không expose đầy đủ; không ép nghĩa sai cho metrics. **Số bytes của Java object trong Caffeine khác serialized bytes trong Redis**; nếu dùng approximate size, công bố cách tính.

### 6.2. Tỷ lệ chi phí nguồn

Nếu query nguồn cho một group có trung bình 120 ms CPU/IO wait và region khác 2 ms, **cùng 100 misses/s** không có chi phí tương đương. Có thể tính chỉ số gần đúng:

\[
\text{estimated source work}=\sum_g \text{sourceLoads}_g \times \text{meanCost}_g.
\]

Đơn vị phải nhất quán; phép nhân với mean latency không trực tiếp cho DB CPU nếu query có wait/parallelism. Để quyết định capacity, đo **DB CPU, IO, pool wait, query duration** thực.

### 6.3. Phần trăm traffic của nhóm

\[
\text{share}_g = \frac{\text{GET/s của nhóm }g}{\text{tổng GET/s của region}}.
\]

Group chiếm 45% operations có thể đáng điều tra; nhưng xác định hot chỉ khi so với p99, bytes, hit/miss và rủi ro nghiệp vụ. Không áp một ngưỡng 45% mặc định.

## 7. Thiết kế observability taxonomy trước khi instrument

Một event hoặc metric phải trả lời rõ **đơn vị đo**. Ví dụ:

~~~text
cache.family       = courseSearchPagesV4
cache.tier         = l1 | l2
cache.operation    = get | put | evict | invalidate
cache.outcome      = hit | miss | expired | error | bypass
cache.group_class  = category_page | fulltext | tag_filter | other
cache.cause        = user_read | preload | refresh | invalidation
service.route      = courses_search | course_detail | admin_catalog
error.class        = timeout | connection | decode | rejected | none
~~~

Các field là **schema ứng dụng đề xuất**, không tự động là toàn bộ semantic conventions chuẩn của OpenTelemetry. Tên có thể đổi theo chuẩn tổ chức, nhưng ý nghĩa/tập giá trị phải ổn định và được version hóa khi cần.

### 7.1. Những chiều thường an toàn ở metrics

| Dimension | Ví dụ | Điều kiện |
| --- | --- | --- |
| `cache_family` | `courseSearchPagesV4` | Registry/tập hữu hạn |
| `tier` | `l1`, `l2` | Enum |
| `operation` | `get`, `put`, `evict` | Enum |
| `outcome` | `hit`, `miss`, `error` | Enum |
| `group_class` | `public_category`, `search` | Enum, không lấy raw filter |
| `cause` | `user_read`, `refresh` | Enum |
| `source_role` | `primary`, `replica` | Enum |
| `payload_bucket` | `lt1k`, `1k_64k`, `gt64k` | Bucket |
| `tenant_tier` | `small`, `large` | Tập ít giá trị, không tenant ID |
| `region_class` | `apac`, `eu`, `us` | Chỉ nếu không lộ residency/secret |

Không đưa **userId, email, token, raw cache key, tenantId mỗi khách hàng, full URL, query text, filter JSON, exact source revision** thành labels của một metric time series. Dù HMAC chúng, cardinality vẫn tăng theo số định danh; chúng cũng có thể là dữ liệu liên kết nhạy cảm.

### 7.2. Tính cardinality trước khi deploy

Nếu chọn:

~~~text
20 cache families
2 tiers
4 operations
6 outcomes
5 group classes
4 error classes
~~~

tích Descartes tối đa có thể đạt:

\[
20 \times 2 \times 4 \times 6 \times 5 \times 4 = 19\,200
\]

chuỗi nhãn **nếu mọi tổ hợp đều được sinh**. Đây chỉ là upper bound đơn giản cho một metric, chưa tính histogram buckets, service instances, vùng triển khai, job labels và churn. Không nhất thiết mọi phép kết hợp hợp lệ, nhưng phải định budget rõ. Với histogram có nhiều buckets, số chuỗi có thể nhân thêm.

### 7.3. Không gắn quá nhiều dimensions lên mọi metric

Có thể dùng:

~~~text
cache_lookup_total{family,tier,outcome}
cache_lookup_duration_seconds{family,tier,operation}
cache_invalidation_total{family,scope_class,reason}
cache_source_load_total{family,query_class}
~~~

Không cần ép tất cả `tenant_tier`, `route`, `cause`, `error.class` vào từng metric. Khi cần chi tiết một incident, dùng trace/sampled diagnostics với kiểm soát truy cập.

### 7.4. Group “other” là một lựa chọn chủ động

Với bộ lọc truy vấn động, có thể chia:

~~~text
group_class=category_page
group_class=public_fulltext
group_class=tag_filter
group_class=personalized
group_class=other
~~~

Tập nhãn hữu hạn, tránh tạo một label cho mỗi tổ hợp filter. Nhóm `other` lớn bất thường là tín hiệu cần đánh giá taxonomy, **không phải lý do tự động in raw filters**.

## 8. Group classifier: phân loại từ typed query, không parse PII trong Redis key

Khi application có `CourseSearchRequest`, key group nên được xác định **trước khi encode key**. Ví dụ:

~~~java
public enum CacheFamily {
    COURSE_DETAIL_V4, COURSE_SEARCH_PAGES_V4, CATEGORY_TREE_V3
}

public enum KeyGroupClass {
    CATEGORY_PAGE, FULLTEXT_SEARCH, TAG_FILTER,
    COURSE_DETAIL, CATEGORY_TREE, OTHER
}

public record CourseSearchRequest(
    long tenantId,
    Long categoryId,
    String searchText,
    Set<Long> tags,
    int page,
    int size,
    String sort
) {}

public final class CacheGroupClassifier {
    public KeyGroupClass classify(CourseSearchRequest request) {
        if (request.searchText() != null
                && !request.searchText().isBlank()) {
            return KeyGroupClass.FULLTEXT_SEARCH;
        }
        if (request.tags() != null && !request.tags().isEmpty()) {
            return KeyGroupClass.TAG_FILTER;
        }
        if (request.categoryId() != null) {
            return KeyGroupClass.CATEGORY_PAGE;
        }
        return KeyGroupClass.OTHER;
    }
}
~~~

Đây là **một classifier minh họa có thứ tự ưu tiên**. Query `category AND text` được xếp `FULLTEXT_SEARCH`. Nếu cần đo riêng tổ hợp, mở rộng enum hữu hạn với contract rõ, không ghép raw giá trị category/text vào label.

### 8.1. Tách group class và group identity

~~~text
groupClass  = CATEGORY_PAGE                -> metric label hợp lệ
groupScope  = (tenantId=17, categoryId=42)  -> identity nội bộ
keyIdentity = canonical(query params, gen)  -> cache lookup key
~~~

`groupScope` có thể dùng trong invalidation và top-K tracker có bảo vệ, nhưng không phải label luôn xuất hiện ở Prometheus. `keyIdentity` cần đủ filter/sort/page/schema/tenant để đúng; **groupClass không nhất thiết đủ để tạo cache key**.

### 8.2. Không phân loại bằng substring ngẫu nhiên

~~~text
if (redisKey.contains("42")) group = "category42";
~~~

Không đáng tin: “42” có thể là page, schema, tenant, course ID hoặc một phần HMAC. Classifier nên làm việc trên **typed domain request**, registry hoặc key metadata đã cấu trúc, không quét key tùy ý rồi parse.

### 8.3. Classifier là hợp đồng giám sát

Nếu team thay đổi cách xác định `groupClass`, chart trước/sau không còn so sánh trực tiếp. Version hóa taxonomy hoặc annotate deployment; giữ mapping backward compatible trong một giai đoạn nếu cần.

### 8.4. Phân nhóm không được gây lộ quyền

Các nhóm như `permissionDeniedUsers` hoặc `tenantInternalName` có thể tiết lộ hoạt động. Chỉ xuất những classes được security review, tránh tạo cohort quá nhỏ có thể tái định danh. Dữ liệu drill-down riêng cho sự cố cần permission và retention riêng.

## 9. Quan sát hot keys mà không nổ cardinality

Khó khăn: một hệ có hàng chục triệu keys, nhưng nhóm vận hành muốn biết “khóa nào đang nóng nhất?”. Không thể tạo time series `redis_get_total{key="rawKey"}` cho từng key.

### 9.1. Cách tiếp cận nhiều tầng

1. **Luôn bật:** counters/timers theo cache family + group class + tier.
2. **Khi phát hiện bất thường:** bounded sampling của key lookups tại application adapter.
3. **Trong sampler:** tạo opaque alias phù hợp, ghi nhận count/bytes/error bằng top-K sketch.
4. **Chỉ cho người được phép:** hiển thị top-K aliases và family/scope class, time window, ước lượng.
5. **Điều tra mục tiêu:** map alias về domain scope trong backend có authorization, không export raw Redis keys.

### 9.2. Bounded top-K, Space-Saving, Count-Min Sketch

| Phương pháp | Ý tưởng | Điểm mạnh | Cẩn trọng |
| --- | --- | --- | --- |
| **Bounded exact map** | Đếm tối đa N candidates theo policy | Dễ hiểu | Có thể bỏ lọt hot key mới khi đầy |
| **Space-Saving top-K** | Thay candidate có count thấp | Phát hiện heavy hitters với memory hữu hạn | Ước lượng, có sai số |
| **Count-Min Sketch** | Hash nhiều rows counters | Memory nhỏ, ước lượng frequency | Hash collisions/overestimation; cần cách lấy candidates |
| **Sampled event stream** | Chỉ quan sát một phần requests | Giảm CPU/memory/telemetry | Phải ghi sampling rate, variance |
| **Per-tenant tier aggregates** | Nhóm khách hàng theo bucket | Tốt cho capacity planning | Không chỉ ra một hot key cụ thể |

**Count-Min Sketch đơn thuần không tự xuất top-K keys** nếu không có một tập ứng viên. Và bounded exact map bị giới hạn capacity có thể không thấy key hiếm ban đầu nhưng sau đó bùng tải. Chọn thuật toán theo lượng key, accuracy, window và operational overhead.

### 9.3. Tại sao không dùng raw Redis key trong sampler?

Redis key có thể chứa email, user ID, query string hoặc schema nội bộ. Một danh sách top-K raw keys hiển thị trên dashboard là một **data exposure**. Dùng alias có HMAC domain riêng/opaque handle, bảo vệ bí mật và phân quyền drill-down. Không dùng plain SHA256 cho email/phone dễ đoán rồi coi an toàn tuyệt đối.

### 9.4. Bảo toàn cửa sổ quan sát

~~~text
window = 60 seconds
sample_probability = 0.02
topK_capacity = 100
output = {alias, family, sampledCount, estimatedRate, bytesBucket}
~~~

Ước lượng `estimatedRate = sampledCount/(windowSeconds * sampleProbability)` chỉ hợp lý nếu sampling ngẫu nhiên độc lập và phân phối tương đối ổn định; nó có **sai số**. Không so một sampled top-K estimate với Redis INFO command count rồi khẳng định chính xác đến từng request.

### 9.5. Hot key alias có thể là dữ liệu nhạy cảm

Một alias ổn định cho một student có thể liên kết hành vi qua nhiều incidents. Giới hạn purpose, retention và correlation scope. Với group đặc biệt nhạy cảm, chỉ cho phép thống kê theo nhóm đủ lớn và không lưu top-K theo cá nhân.

### 9.6. Lựa chọn đơn giản cho hệ vừa

Nhiều hệ chỉ cần:

~~~text
top 5 cache families by misses/s
top 5 group classes by source load ms
top 5 Redis primaries by CPU/latency
top 5 query templates by DB total time
~~~

Chưa cần dựng hạ tầng tracking hàng triệu per-key identities. Chỉ bật top-K per-key khi có mục tiêu điều tra rõ và cách bảo vệ privacy/cost.

## 10. Metric names và mẫu số đề xuất

| Metric gợi ý | Kiểu | Labels có giới hạn | Đơn vị |
| --- | --- | --- | --- |
| `cache_operation_total` | Counter | family, tier, op, outcome | operations |
| `cache_operation_duration_seconds` | Histogram/Timer | family, tier, op | seconds |
| `cache_payload_size_bytes` | Distribution | family, tier, size class | bytes |
| `cache_source_load_total` | Counter | family, query class, result | actual loads |
| `cache_source_load_duration_seconds` | Histogram | family, query class | seconds |
| `cache_fallback_total` | Counter | family, reason, outcome | attempts |
| `cache_invalidation_total` | Counter | family, scope class, reason | events/scopes; define |
| `cache_invalidation_keys_affected` | Histogram | family, scope class | key count estimate |
| `cache_invalidation_lag_seconds` | Histogram | family, event type | seconds |
| `cache_generation_bump_total` | Counter | family, scope class | bumps |
| `cache_stale_read_detected_total` | Counter | family, reason | detected cases |
| `cache_stale_fill_rejected_total` | Counter | family, source role | attempts |
| `cache_refresh_inflight` | Gauge | family | active loaders |
| `cache_loader_coalesced_total` | Counter | family | requests collapsed |
| `cache_warmup_load_total` | Counter | family, result | prewarm loads |
| `cache_admission_rejected_total` | Counter | family, tier, reason | rejected cache admissions |
| `redis_client_errors_total` | Counter | cmd class, error class | errors |
| `redis_client_duration_seconds` | Histogram | command class, node role | seconds |
| `source_pool_wait_seconds` | Histogram | source role | seconds |
| `api_request_duration_seconds` | Histogram | route template, outcome | seconds |

Các tên trong bảng là **đề xuất nghiệp vụ**, không đảm bảo các libraries tự phát metric cùng tên. Tránh phát **hai bộ metrics trùng ý nghĩa** (ví dụ auto binder của Micrometer và manual Counter) mà dashboard cộng cả hai.

### 10.1. Cần phân biệt các phương pháp đếm

~~~text
Cache operations = số get/put/evict thực tế tới từng tier.
HTTP requests    = số người dùng gọi endpoint.
Source loads     = số lần nguồn thực sự query.
Cache fills      = số lần cache put thành công sau source load.
Invalidation events = số sự kiện nhận, không nhất thiết bằng số keys xóa.
~~~

Nếu một invalidation event xóa 500 keys thì `events=1`, `keysAffected≈500`, không được dùng chung một counter và gọi nó là `evictions=1` hay `evictions=500` tùy tiện.

### 10.2. Histogram buckets cho cache và nguồn khác nhau

L1 Caffeine thường cần độ phân giải ở micro/milliseconds; Redis L2 ở milliseconds; query nguồn có thể hàng chục đến hàng trăm ms. Chọn histogram buckets theo **SLO và latency distribution**, không ép tất cả vào cùng bucket khiến p99 không có độ phân giải hoặc chi phí lưu trữ tăng quá mức.

### 10.3. Gauge cần định nghĩa “hiện tại”

`cache_entries` hoặc `cache_weight_bytes` là giá trị thời điểm, không phải Counter. Trong Caffeine, size có thể là **estimatedSize**, eviction/expiration maintenance bất đồng bộ; không suy từ gauge rằng đó là số entries đúng từng nano giây. Redis `DBSIZE` là số keys trong DB, không phải số của từng cache family.

### 10.4. Không phải mọi metric đều nên có dimension tenant

Nếu cần SLO cho khách hàng enterprise, cân nhắc **bounded customer class/cohort** và dashboard được ủy quyền theo tenant, không gắn `tenantId` vào mọi time series công khai. Cần kiểm soát privacy, cardinality và access cùng lúc.

## 11. Thiết kế sự kiện quan sát nhẹ và an toàn

Một application event sau cache lookup:

~~~json
{
  "event": "cache_operation",
  "family": "courseSearchPagesV4",
  "tier": "l2",
  "operation": "get",
  "outcome": "miss",
  "groupClass": "category_page",
  "durationMicros": 5200,
  "payloadSizeBucket": "none",
  "cause": "user_read"
}
~~~

Không có raw query, tenant ID, user ID, key/value hoặc request body. **Không nhất thiết log mỗi event**: counters/timers có thể được cập nhật trong process và xuất aggregate; per-event logs nên lấy mẫu/rate-limit khi cần diagnostic.

### 11.1. Typed outcome tránh tự do truyền string

~~~java
public enum CacheTier { L1, L2 }
public enum CacheOperation { GET, PUT, EVICT, INVALIDATE }
public enum CacheOutcome { HIT, MISS, EXPIRED, ERROR, BYPASS }
public enum CacheCause { USER_READ, PREWARM, REFRESH, INVALIDATION }
public enum CacheGroupClass {
    CATEGORY_PAGE, FULLTEXT_SEARCH, TAG_FILTER, COURSE_DETAIL, OTHER
}
~~~

Enums hữu hạn giúp kiểm soát cardinality. Nếu cần thông tin chi tiết hơn cho investigation, dùng bounded event pipeline có quyền, không mở một label `group="whatever customer passed"`.

### 11.2. Exception classification thay raw message

~~~text
TIMEOUT
CONNECTION_FAILURE
SERIALIZATION_ERROR
PERMISSION_DENIED
LOAD_REJECTED
SOURCE_UNAVAILABLE
UNKNOWN
~~~

Redis error message đôi khi chứa key/command/endpoint; không đưa nguyên message hoặc stacktrace vào metric tag. Trace có thể dùng sanitized class/fingerprint, truy cập được phân quyền.

### 11.3. Event tracing khác metric

Metrics trả lời “nhóm nào có p99 cao trong 15 phút?”. Trace trả lời “request cụ thể đã qua những spans nào?”. Top-K/sketch trả lời “tập khóa nào là heavy hitters?”. Không buộc một công cụ làm cả ba, vì sẽ dẫn tới high cardinality hoặc thiếu độ sâu.

## 12. Caffeine L1: metrics tại mỗi JVM và cache name

Caffeine cung cấp các thống kê như hit/miss, load success/failure, thời gian load và eviction khi bật `recordStats()`.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

Cache<String, CoursePage> local = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();

CacheStats snapshot = local.stats();
long hits = snapshot.hitCount();
long misses = snapshot.missCount();
double hitRatio = snapshot.hitRate();
long evictions = snapshot.evictionCount();
~~~

`CoursePage` là DTO giả định. Đoạn này cho biết **thống kê của đúng Cache instance**, không thống kê Redis L2 hay tất cả JVM. Với 12 replicas, cần thu metrics từ từng instance rồi aggregate bằng hệ giám sát đúng labels/time windows.

### 12.1. Những câu hỏi L1 stats trả lời được

- Caffeine đang hấp thụ bao nhiêu read attempts?
- Có nhiều load failures hoặc evictions do capacity không?
- Hit ratio có giảm sau deploy/TTL change không?
- Một JVM mới có cold misses hơn các instances khác không?
- Heap/GC có tăng khi maximumSize hoặc object footprint lớn hơn không?

### 12.2. Những gì L1 stats không tự trả lời

`Cache.stats()` không tự phân loại `category=42`, source query template hoặc group generation. Nó cũng không bảo đảm mọi lần truy cập bằng `asMap()`/custom wrappers được đếm như một lookup method tiêu chuẩn. Muốn group classification, instrumentation cần đặt tại **cache access boundary** có typed request.

### 12.3. Estimated size không phải retained heap

`cache.estimatedSize()` là ước lượng số entries, không phải bytes Java heap; `maximumSize(50_000)` không phải giới hạn bộ nhớ 50.000 KiB. Với DTO lớn, kết hợp object-size estimate, JVM heap/GC và cân nhắc `maximumWeight`/`weigher` phù hợp. Không gọi expensive serializer cho mọi hit chỉ để đo bytes.

### 12.4. Source load metrics khác cache hit metrics

Nếu code dùng `cache.get(key, mappingFunction)`, Caffeine có thể coalesce nhiều requests cùng key **trong một JVM**; `missCount` không nhất thiết bằng số lần loader chạy. Muốn biết PostgreSQL có được bảo vệ hay không, đo **actual source load executions** và concurrency riêng.

### 12.5. L1 TTL expiry và explicit invalidate

Một entry bị expire vì `expireAfterWrite` khác business invalidate do `CoursePublished`. Caffeine stats không tự cho bạn một taxonomy đầy đủ về nguyên nhân business. Instrument event/adapter ở nơi gọi `invalidate`/`invalidateAll` và nơi điều khiển generation để phân biệt.

## 13. Spring Cache: một cache name không nói hết đường đi

Spring Cache abstraction dùng cache names/CacheManager để đặt policy như:

~~~java
@Cacheable(
    cacheNames = "courseSearchPagesV4",
    key = "@courseQueryKeyFactory.key(#request)"
)
public CoursePage search(CourseSearchRequest request) {
    return source.searchCourses(request);
}
~~~

`courseSearchPagesV4` là **logical cache name** tốt để dùng làm label, nhưng không tự chứng minh cache nằm ở Caffeine hay Redis. Điều đó phụ thuộc CacheManager/CacheResolver và adapter được cài. Một `CompositeCacheManager` thông thường lựa chọn cache theo tên, **không tự tạo** read-through Caffeine L1 → Redis L2.

### 13.1. Instrument ở đâu để không đếm sai?

~~~text
HTTP request
    |
    v
Spring Cache interceptor (có thể không chạy method khi hit)
    |
    v
Cache adapter GET <- nơi biết HIT/MISS/ERROR thật
    |
    v
Source loader (chỉ khi source thực sự chạy)
~~~

Nếu chỉ đặt timer ở method `search(...)` có `@Cacheable`, một cache hit **không gọi method**, vì vậy timer method chỉ thấy những request đi nguồn; nó không phản ánh cả cache lookup latency. Cần instrument `Cache` implementation/decorator hoặc outer facade để thấy read path, và đo source loader riêng.

### 13.2. Micrometer và Spring Boot

Trong các cấu hình phù hợp, Spring Boot Actuator/Micrometer có thể xuất cache metrics cho cache providers được hỗ trợ; cần xác minh cache được bind/đăng ký, tên cache, version và tags. Không giả định tất cả dynamically created caches, every Redis connection hoặc custom cache đều tự được quan sát.

Một Spring configuration minh họa:

~~~java
@Configuration
@EnableCaching
public class SearchCacheConfig {
    @Bean
    public CaffeineCacheManager courseCacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("courseSearchPagesV4");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());
        return manager;
    }
}
~~~

Code này tạo một **Caffeine CacheManager**, không phải Redis L2. Khi service có nhiều CacheManagers, phải chọn manager phù hợp và hiểu instrumentation ở từng tầng. Đo Redis từ client/Redis nodes riêng nếu ứng dụng có L2.

### 13.3. Lưu ý cache key SpEL

Một key factory có thể bao gồm tenant, filter, sort, page, schema và generation để đúng. Khi ghi metrics, **không lấy `#request.toString()` hoặc kết quả `key(...)` thành label**. Key đúng về correctness vẫn có thể chứa identifier nhạy cảm hoặc độ phân biệt quá cao.

### 13.4. Không nhầm @CacheEvict với cache eviction stats

`@CacheEvict` là explicit business invalidation; provider `evictionCount` có thể nói về loại bỏ entry do eviction policy, tùy implementation. Đo riêng số `Cache.evict` requests/success/errors, invalidation event fan-out và redis generation bumps, thay vì gom mọi thứ thành `evictions` không rõ semantics.

### 13.5. Spring CacheErrorHandler khi lỗi

Nếu một `CacheErrorHandler` nuốt lỗi GET và cho method đi nguồn, dashboard phải ghi **cache outcome=ERROR và source fallback** chứ không chỉ MISS. Khi EVICT/clear thất bại, cần đo correctness/invalidation lag; không bỏ lỗi trong metric rồi coi sự kiện xử lý xong.

## 14. Ví dụ instrument Micrometer theo region và group class

Thay vì tạo Counter theo mỗi key, dùng registry với nhãn hữu hạn:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class CacheMetricRecorder {
    private final MeterRegistry registry;

    public CacheMetricRecorder(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordGet(
            CacheFamily family,
            CacheTier tier,
            CacheGroupClass group,
            CacheOutcome outcome,
            long durationNanos) {
        String familyLabel = family.name().toLowerCase();
        String tierLabel = tier.name().toLowerCase();
        String groupLabel = group.name().toLowerCase();
        String outcomeLabel = outcome.name().toLowerCase();

        registry.counter("cache.operation.total",
            "family", familyLabel,
            "tier", tierLabel,
            "group_class", groupLabel,
            "operation", "get",
            "outcome", outcomeLabel
        ).increment();

        Timer.builder("cache.operation.duration")
            .tag("family", familyLabel)
            .tag("tier", tierLabel)
            .tag("group_class", groupLabel)
            .tag("operation", "get")
            .register(registry)
            .record(Math.max(0L, durationNanos), TimeUnit.NANOSECONDS);
    }
}
~~~

`CacheFamily`, `CacheTier`, `CacheOutcome` và `CacheGroupClass` là enums từ taxonomy của bài. Việc đăng ký Timer cùng tổ hợp label nhiều lần thường được registry tái sử dụng theo identity; vẫn phải kiểm soát **cardinality và chi phí**. Với p99 có ý nghĩa, cần cấu hình histogram/SLO buckets/percentile strategy phù hợp với monitoring backend, không mặc định một timer luôn tự cho histogram mong muốn.

### 14.1. Không gọi timer cho mọi nested operation với tên mơ hồ

~~~text
app cache facade GET timer  = L1 + L2 + source fallback
Redis client GET timer       = chỉ L2 Redis request
DB loader timer              = chỉ source call
HTTP request timer           = toàn endpoint
~~~

Các timers này **được phép chồng lấp**, nhưng không cộng chúng để tính tổng latency: một parent duration đã bao gồm child. Tên và span hierarchy phải chỉ ra phạm vi.

### 14.2. Thiết kế boundary để phân loại thật

~~~text
getPage(request):
    groupClass = classifier.classify(request)  # enum
    start = monotonicClock()
    outcome = L1.get(...)
    record(family, L1, groupClass, outcome, duration)

    if L1 MISS:
        start = monotonicClock()
        outcome = L2.get(...)
        record(family, L2, groupClass, outcome, duration)

    if L2 MISS:
        start = monotonicClock()
        result = source.load(...)
        recordSource(family, queryClass, duration)

    return result
~~~

Đây là pseudocode. Production phải xử lý ERROR/BYPASS, timeouts, single-flight, fresh/expired, permissions và source revisions. **Không trả nhầm cache hit nếu result đã quá hard freshness deadline**.

### 14.3. Rate và histogram so sánh đúng thời gian

Counters tăng tích lũy nên dashboard thường xem **rate/increase theo cửa sổ**. Gauges là trạng thái hiện tại; histogram cần số lượng mẫu đủ để p99 đáng tin. Không so một p99 tính từ 20 samples với p99 của 1 triệu samples mà không hiển thị count.

### 14.4. Kiểm chứng bindings

Sau deploy, kiểm tra tên metric/labels thực trong monitoring backend, đảm bảo giá trị labels đúng set và không trùng với binder tự động; test counter chỉ tăng **một lần** trên mỗi operation. Đặc biệt khi decorator vừa ghi manual metrics vừa có auto Micrometer binder, tránh double counting.

## 15. Redis: INFO và metrics theo node, không theo prefix

Redis Server cung cấp các số liệu nền:

| Nhóm tín hiệu | Ví dụ Redis | Cách dùng |
| --- | --- | --- |
| `INFO stats` | `keyspace_hits`, `keyspace_misses`, commands/ops | Hit/miss tổng trên node |
| `INFO commandstats` | `cmdstat_get`, `cmdstat_mget`, `cmdstat_set` | Số calls/CPU time theo command type trên node |
| `INFO memory` | Used memory, peak memory, fragmentation indicators | Dung lượng/pressure |
| `INFO cpu` | User/system CPU time | Tải xử lý |
| `INFO keyspace` | Key counts/expiry info theo DB | Keyspace tổng DB, không prefix |
| `INFO clients` | Connected clients, blocked clients | Connection pressure |
| `SLOWLOG` | Slow command events | Điều tra lệnh chậm với quyền hạn |
| `LATENCY` subsystem | Các latency events theo cấu hình/version | Tìm pause/fork/event loop spikes |
| Cluster/node monitoring | Per-primary ops, bandwidth, shard health | So sánh skew giữa shards |

**Giới hạn mấu chốt:** `INFO stats keyspace_hits` **không cho hit ratio theo `courseSearchPagesV4`**; `INFO keyspace` **không cho số keys theo `tenant17/category42`**; `INFO commandstats` **không cho per-key GET count**. Muốn phân rã theo cache region/group, cần **instrument tại application/cache adapter** hoặc hệ thống telemetry phù hợp — không bịa ra capability có sẵn của Redis.

### 15.1. Commandstats không đồng nghĩa client request count

`MGET` lấy nhiều keys trong một command; lệnh pipeline có nhiều commands trong một network round trip. Source API có thể thực hiện GET, MGET, Lua/Function, DEL/UNLINK, TTL, PTTL; đếm command không bằng số HTTP requests hay logical cache lookups. Khi tính tải, biết đơn vị của từng counter.

### 15.2. Keyspace hits/misses là tín hiệu cấp server

Redis node `keyspace_hits` và `keyspace_misses` có thể bao gồm những workloads khác chia sẻ cùng Redis, không phân biệt Caffeine L1 và không tự nói tại sao cache miss. Khi Redis dùng chung cho session, limiter và query caching, server-wide hit ratio có thể che lỗi riêng của region.

### 15.3. SLOWLOG và LATENCY không thay p99 client

`SLOWLOG` đo execution time của lệnh Redis theo cơ chế server, không nhất thiết bao gồm queueing/network/client serialization. Một GET có thể nhanh trên server nhưng HTTP p99 cao vì payload lớn, JVM GC, pool wait hoặc network. Cần so **client-side duration** với Redis server latency/CPU và request tracing.

### 15.4. Redis diagnostics có thể làm lộ keys

Slowlog, command tracing, `MONITOR` và admin scripts có thể chứa raw key/arguments. Không bật/debug tùy tiện trên production; dùng quyền hạn, retention, sampling và redaction theo chính sách bảo mật. Không đưa raw key hoặc bearer tokens vào incident ticket/dashboard để minh họa hot key.

### 15.5. Không đo bằng quét toàn bộ Redis mỗi phút

~~~text
BAD:
  mỗi 60 giây chạy KEYS *
  rồi GET từng value để tính bytes và group counts
~~~

Mô hình này có thể gây blocking/CPU/network và lộ keys. `SCAN` có thể hỗ trợ iteration có giới hạn nhưng không miễn chi phí; COUNT là hint, không phải giới hạn cứng số keys trả về; một vòng scan không là snapshot nhất quán khi keyspace thay đổi. Chỉ dùng scoped sampling/SCAN có budget, permission và deadline khi cần điều tra; **không xây dashboard chính bằng full scans**.

## 16. Redis Cluster: hot shard, hot slot và hash tags

Một Redis Cluster có nhiều primaries. Với key distribution dựa hash slot, mỗi primary phục vụ một nhóm slots. Nếu workload tập trung vào một vài keys hoặc một hash tag làm nhiều keys cùng slot, một primary có thể có CPU/network cao dù **cluster-wide average thấp**.

~~~mermaid
flowchart LR
    Apps["12 Spring instances"] --> S1["Primary A: low load"]
    Apps --> S2["Primary B: HOT"]
    Apps --> S3["Primary C: low load"]
    Apps --> S4["Primary D: low load"]
    S2 --> Hot["Hot slot/key group"]
    Hot --> API["Redis timeouts -> API p99"]
~~~

### 16.1. Nhìn tất cả primaries, không chỉ average

| Primary | Ops/s minh họa | CPU minh họa | Command p99/client symptom |
| --- | ---: | ---: | --- |
| A | 7.000 | 25% | 2 ms |
| B | 42.000 | 92% | 40 ms |
| C | 6.500 | 23% | 2 ms |
| D | 8.000 | 27% | 3 ms |

Các số là **ví dụ giả định**. Average Redis CPU có thể che primary B đang nghẽn. Dashboard cần per-node/per-role và phân biệt primary/replica/failover state.

### 16.2. Hash tags có thể gây skew

~~~text
course-page:{tenant17}:category42:p0
course-page:{tenant17}:category42:p1
course-detail:{tenant17}:735
~~~

Những key cùng hash tag `{tenant17}` sẽ map tới **cùng hash slot** trong Redis Cluster. Điều này có thể hữu ích cho atomic multi-key operation, nhưng nếu tenant 17 có traffic lớn, nó tạo hot slot. Không dùng một hash tag chung cho toàn cluster chỉ để “gom theo tenant” khi không có yêu cầu multi-key rõ.

### 16.3. Resharding không tự giải quyết một hot key

Nếu một key chiếm 40% GETs, **một Redis key** vẫn ở một slot/primary; chuyển slot sang primary khác chỉ chuyển điểm nóng, không phân tán một key lên nhiều primaries. Cần giảm GETs qua L1, thay mô hình dữ liệu, replicate read-only value có kiểm soát, hoặc giải pháp kiến trúc khác theo consistency contract.

### 16.4. Replica đọc không miễn consistency risk

Đọc Redis replica có thể giảm tải primary trong một số mô hình, nhưng data có thể trễ và failover thay đổi tuyến. Với permission/config/sourceVersion cần strong freshness, không chọn replica chỉ vì nó đang rảnh. Phải biết client routing và tính nhất quán được hứa.

### 16.5. Per-slot hotness không phải Redis INFO có sẵn

Không kỳ vọng một lệnh `INFO` tự trả “GET/s theo mọi slot và mọi prefix”. Có thể kết hợp **application-side key hashing/group metadata**, client routing metrics, per-node signals và bounded diagnostics. Nếu sử dụng công cụ per-key sampling tùy phiên bản/provider, cần xác nhận overhead, privacy và những tính năng thật sự hỗ trợ.

## 17. Theo dõi TTL, expiry, eviction và memory theo nhóm

Một group có long TTL nhưng rất nhiều query variations có thể chiếm phần lớn Redis memory. Ngược lại, group TTL quá ngắn có thể gây source miss storm. Tách ba chuyện:

1. **TTL freshness:** value còn được phép phục vụ theo business deadline không?
2. **Physical retention:** Redis/Caffeine giữ bytes đến bao giờ?
3. **Working-set value:** một entry thực sự được đọc bao nhiêu lần trước khi expire/evict?

### 17.1. Buckets thay vì per-key metrics

~~~text
ttl_bucket    = expired | 0_10s | 10_60s | 60_300s | gt300s
size_bucket   = lt1KiB | 1_16KiB | 16_256KiB | gt256KiB
age_bucket    = lt10s | 10_60s | 1_5m | gt5m
group_class   = category_page | fulltext_search | other
~~~

Những bucket là ví dụ; nên chọn theo SLO và workload thực. Không nhất thiết đo exact TTL với `PTTL` cho **mọi GET**: đó là lệnh Redis bổ sung, có thể tăng QPS và latency. Ưu tiên lưu `loadedAt`/`hardExpiresAt` trong envelope, sampling hoặc metric tại load/write.

### 17.2. Eviction do dung lượng khác invalidation nghiệp vụ

~~~text
capacity eviction: maxSize/maxWeight/maxmemory
time expiration:  physical TTL hoặc expireAfterWrite
explicit invalidation: CoursePublished / CategoryChanged
generation bump: phiên bản key đổi, old keys còn tới TTL
~~~

Nếu dashboard gộp tất cả vào `cache_evictions_total`, team có thể tăng Redis memory để sửa một vấn đề thật ra là **invalidation quá rộng**. Instrument reason ở application, đối chiếu provider counters.

### 17.3. Generation churn và orphaned keys

Khi group generation tăng liên tục, keys phiên bản cũ vẫn còn Redis đến TTL. Cần quan sát `generation bumps/s`, miss rate sau bump, old-generation bytes **ước lượng**, expired memory và Redis headroom. Không cố xóa keys của tất cả generations bằng `KEYS *`; nếu cần cleanup, dùng namespace + TTL hoặc bounded safe scan/runbook.

### 17.4. Dung lượng và network bytes khác nhau

`StringRedisTemplate` có thể serialize JSON 64 KiB, Caffeine giữ DTO deserialized lớn hơn, Redis dùng memory overhead/key metadata và network truyền serialized bytes. So payload p99, serialization/deserialization timers, bytes per response, Redis network egress và JVM allocation/GC trước khi tối ưu.

### 17.5. Big key không nhất thiết là hot key

Một key 10 MiB được đọc một lần/ngày là **memory-heavy**, chưa chắc gây request p99. Một key 1 KiB đọc 100.000 lần/s là **read-hot**, có thể gây CPU/network overhead. Phải đo **tần suất × kích thước × chi phí** theo hành vi thực.

## 18. Invalidation hotspot và sự cố cache stampede

Giả sử một category có 20.000 cached query variants và nhiều requests đọc trang đầu. Mỗi lần course mới được publish, hệ bump generation toàn category; keys cũ không còn được dùng cho GET mới. Nếu 30 updates/s:

~~~text
30 generation bumps/s
× nhiều page/sort/filter variants
→ số lần cold-miss lớn
→ nhiều source queries đồng thời
→ database pool wait và p99 tăng
~~~

**Hit ratio sau invalidation** quan trọng không kém hit ratio lúc hệ ổn định. Nếu chỉ nhìn trung bình 24 giờ, 1–2 phút miss storm có thể bị che dù user đã gặp timeout.

### 18.1. Các câu hỏi khi invalidation tăng

- Event nào gây bump và được publish ở tốc độ bao nhiêu?
- Scope quá rộng không (toàn tenant thay vì category)?
- Có xóa cả những query không phụ thuộc field vừa thay không?
- Old group và new group đã được tính đúng khi membership thay đổi?
- Bao nhiêu unique keys bị invalidated, bao nhiêu source reads theo sau?
- Có duplicate events, retry hoặc event consumer phát lặp không?
- Caffeine L1 có cập nhật generation đúng lúc không?
- Source replica có kịp version mới hay đang stale fill?

### 18.2. Metric theo causal chain

~~~text
course_published events/s          = 2
cache_generation_bump/s            = 60    (bất thường?)
cache_l2_miss/s                    = 4.000
source_search_load/s               = 3.200
db_pool_wait p99                   = 400 ms
api_search p99                     = 1.200 ms
~~~

Các số minh họa. Có thể nghi duplicate events hoặc quá nhiều scope per event, nhưng chưa thể kết luận nếu không xét fan-out hợp lệ, query traffic và distribution. **Correlation không tự chứng minh causality**; kiểm tra event IDs/trace, query group và một canary intervention có giới hạn.

### 18.3. Đo số lần coalescing

Trong cùng JVM, `Caffeine Cache.get(key, mappingFunction)` có thể gộp concurrent loads của cùng key. Với nhiều JVM, vẫn có nhiều loaders. Instrument:

~~~text
cache_miss_requests_per_hot_group
source_loader_started
source_loader_coalesced_or_shared
source_loader_inflight
source_loader_errors
~~~

Đơn vị của `coalesced` phải được định nghĩa: số requests đã không mở một load mới, không phải số loader tasks. Nếu không có instrumentation, không thể suy coalescing chỉ từ hit ratio.

### 18.4. Cẩn thận với việc kéo TTL để che churn

Tăng TTL từ 30s lên 10 phút có thể nâng hit ratio nhưng tạo stale results nếu course membership/permission đã đổi. Tối ưu phải giữ business freshness contract; có thể cần **targeted invalidation, schema/generation, refresh-ahead, source capacity** thay vì TTL dài vô điều kiện.

## 19. Quan sát hit rate trong một outage hoặc deploy

Mất Redis có thể khiến L1 tiếp tục hit trong vài giây rồi dần expire. Dashboard chỉ có Redis availability sẽ bỏ sót **sự suy giảm nguồn theo thời gian**.

### 19.1. Một kịch bản

~~~text
T0: Redis timeout; L1 hit 90%, source fallback 1.000/s.
T0+20s: L1 hit 70%, source fallback 3.000/s.
T0+40s: L1 hit 20%, source fallback 8.000/s.
T0+60s: PostgreSQL pool wait tăng, 503 bắt đầu xuất hiện.
~~~

Đây là ví dụ giả định, không phải dự đoán TTL chính xác. Trong thực tế có nhiều keys hết hạn lệch nhau, cache fills, stale-if-error và circuit breakers; phải đo theo thời gian ngắn trong incident.

### 19.2. Nên nhìn những gì?

~~~text
L1 hit ratio by JVM/cache family
L2 operations/error rate
source fallback attempts/actual loads/rejections
source load duration and DB pool wait
API p95/p99 by route
stale-served age and hard deadline violations
~~~

Nếu chỉ monitor `Redis keyspace_hits`, khi circuit breaker OPEN ứng dụng **ngừng gọi Redis**, số hit/miss ở server có thể giảm về gần 0 và dashboard có vẻ “ổn hơn” dù database đang sập.

### 19.3. Mất cache optional khác mất state authority

Nếu cùng Redis chứa sessions, limiter hoặc permission epochs, outage không chỉ là performance. Những region cần khác nhau về SLO và fail-safe. Biểu đồ hotspot của cache không thay thế monitoring security/authorization consistency; đừng bật global fallback sang DB nếu không có bounded source budget.

## 20. Dashboard theo tầng, không tạo “màn hình mọi metric”

Thiết kế dashboard theo câu hỏi, không phải gom hàng trăm đường biểu diễn không có ưu tiên.

### 20.1. Dashboard 1 — dịch vụ và trải nghiệm

| Panel | Phân nhóm | Điều muốn thấy |
| --- | --- | --- |
| Request rate & status | route, status class | Nơi phát sinh tải |
| HTTP p50/p95/p99 | route | Tác động user |
| Cache end-to-end hit | route/cache family | Cache giúp bao nhiêu |
| Source reads/s, p99 | query class | Lợi ích/chi phí nguồn |
| Freshness violations | cache family | Có đánh đổi đúng đắn không |
| Errors/bypass/fallback | family, reason | Cache đang lỗi hay chỉ miss |

### 20.2. Dashboard 2 — region/key group

| Panel | Phân nhóm | Điều muốn thấy |
| --- | --- | --- |
| L1/L2 hits, misses, errors | family + group class | Vùng nào bất thường |
| Cache GET/PUT duration | family + tier | Mất thời gian ở đâu |
| Load time/payload buckets | family + group class | Giá trị lớn/query đắt |
| Explicit invalidations | family + scope class | Churn do writes |
| Generation bumps/s | family + scope class | Query keys đổi liên tục |
| Evictions/expiries | family + tier | Memory/TTL pressure |
| Top-K sampled aliases | protected diagnostic | Heavy hitters có thời hạn |

### 20.3. Dashboard 3 — Redis Cluster và nguồn

| Panel | Phân nhóm | Điều muốn thấy |
| --- | --- | --- |
| Per-primary ops/s, CPU, memory | node role | Một shard nóng |
| Commandstats/latency | node + command class | GET/MGET/SET/DEL/UNLINK impact |
| Network ingress/egress | node | Big-value hotspot |
| Connections/timeouts | node/client pool | Network/pool saturation |
| Redis errors/redirects | client/node | Cluster failover/reshard issue |
| PostgreSQL total query time | query template | Nguồn chịu chi phí gì |
| DB pool active/wait/timeout | service/pool | Cache misses gây quá tải? |

### 20.4. Dashboard 4 — freshness và invalidation

~~~text
DB commit → outbox published lag
outbox → consumer applied lag
consumer → Redis generation visible lag
Redis generation → Caffeine L1 acknowledged lag
source revision expected vs actually served
stale fill rejected, stale read detected
TTL hard-age violations
~~~

Các đoạn lag khác nhau có thể được đo tùy kiến trúc; **đừng cộng các khoảng bị overlap**. Nếu không có authoritative epoch/ack từ từng JVM, hãy ghi rõ metric chỉ đo event delivery, **không tự suy rằng mọi reader đã nhìn version mới**.

## 21. PromQL minh họa: tìm region có miss rate cao

Giả sử Micrometer exporter ánh xạ counter sang `cache_operation_total` và histogram sang `cache_operation_duration_seconds_bucket` trong Prometheus. **Tên thật phụ thuộc cấu hình/exporter; cần kiểm tra series đang có**, không sao chép câu lệnh mà bỏ qua mapping.

### 21.1. L2 miss rate theo region

~~~promql
sum by (family) (
  rate(cache_operation_total{
    tier="l2",operation="get",outcome="miss"
  }[5m])
)
~~~

Đây là misses/second, không phải percentage. Không gắn `groupId` per category/user vào query nếu metric không có label đó.

### 21.2. Conditional hit ratio L2

~~~promql
sum by (family) (
  rate(cache_operation_total{
    tier="l2",operation="get",outcome="hit"
  }[5m])
)
/
clamp_min(
  sum by (family) (
    rate(cache_operation_total{
      tier="l2",operation="get",outcome=~"hit|miss"
    }[5m])
  ),
  1e-9
)
~~~

Tỷ số này **loại lỗi/bypass khỏi mẫu số**. Tùy policy, `expired` có thể được tính như miss hoặc một outcome riêng; phải định nghĩa rõ. Với rất ít samples, hiển thị `NO_DATA` thay vì coi một tỷ lệ 100% từ một hit là tốt.

### 21.3. Cache GET p99 theo family/tier

~~~promql
histogram_quantile(
  0.99,
  sum by (le, family, tier) (
    rate(cache_operation_duration_seconds_bucket{
      operation="get"
    }[5m])
  )
)
~~~

Ví dụ giả định metric có **classic histogram buckets** với `le`. Nếu exporter dùng native histogram hoặc chỉ client-side percentiles, truy vấn cần khác. **Không lấy trung bình p99 của từng JVM**; tổng hợp histogram distributions khi buckets và labels tương thích.

### 21.4. Invalidation rate

~~~promql
sum by (family, scope_class) (
  rate(cache_invalidation_total[5m])
)
~~~

Metric này phải rõ nó đếm **số events, scopes hay keys affected**. Nếu đếm events, không dùng như số Redis `DEL` thực tế.

### 21.5. Source read amplification

~~~text
sourceReadAmplification =
  actualSourceLoadsPerSecond / eligibleHttpRequestsPerSecond
~~~

Đây không phải một PromQL expression duy nhất vì tên metrics của mỗi ứng dụng khác nhau. Tỷ lệ có thể vượt 1 nếu một request chạy nhiều queries; cần xác định workload/route và giá trị baseline. Không chia cho số cache lookups rồi đặt nhãn HTTP amplification.

### 21.6. Khi nào chọn time window?

- 1 phút: phát hiện miss storm ngắn, nhưng noise cao nếu traffic thấp.
- 5 phút: cân bằng triage và độ ổn định.
- 15–60 phút: xu hướng capacity, cost, hot groups.
- Theo canary deployment/release window: đánh giá tác động thay đổi.

Luôn hiển thị request/sample counts và deployment markers, nhất là khi thay đổi TTL, cache key schema hay traffic routing.

## 22. Distributed tracing: lần theo đường request chậm

Một trace mẫu khi `course-search category=42` p99 cao:

~~~text
HTTP GET /api/public/courses (1.250 ms)
  auth/public policy check            3 ms
  Caffeine L1 lookup                  0.3 ms  MISS
  Redis L2 GET                       22 ms    MISS
  query generation lookup             6 ms
  PostgreSQL SELECT                1.150 ms
  serializer                          43 ms
  response write                      18 ms
~~~

Các thời gian minh họa; parent/child durations có thể overlap, nên không cộng máy móc để tái tạo tổng request time. Span attributes nên gồm:

~~~text
cache.family    = courseSearchPagesV4
cache.tier      = l2
cache.operation = get
cache.outcome   = miss
cache.group_class = category_page
source.query_class = public_course_search
invalidation.cause = none | group_generation_change
~~~

**Không đặt raw Redis key, email, tenant ID, query text, token hoặc full SQL binds vào span**. TraceId có thể liên kết logs/metrics với incident, nhưng truy cập vào trace backend phải được phân quyền.

### 22.1. Trace sampling có thiên lệch

Nếu chỉ sample 1% requests đều nhau, một hotspot hiếm nhưng cực chậm có thể ít mẫu. Có thể dùng **tail sampling theo duration/error** trong hệ hỗ trợ, nhưng phải xác định overhead và retention; không biến sampling thành excuse ghi raw key/PII. Khi báo p99 tổng thể, lấy histogram/counter có mẫu số đủ, không chỉ đếm traces đã tail-sampled.

### 22.2. Chỉ ghi kết quả phân loại

~~~java
Span span = Span.current();
span.setAttribute("cache.family", "courseSearchPagesV4");
span.setAttribute("cache.group_class", "category_page");
span.setAttribute("cache.outcome", "miss");
span.setAttribute("cache.tier", "l2");
~~~

Code giả định OpenTelemetry API có active span. Những attributes là **custom conventions của ứng dụng**, cần được thống nhất với monitoring schema. Không ghi exact key hash per user thành span field nếu không có privacy review và retention.

### 22.3. Tracing và clock

Duration của một span thường nên đo bằng monotonic timer ở process; tính event propagation lag liên hệ các hosts phải xét clock sync, commit timestamps và semantics của message timestamps. Một âm lag do skew không chứng minh event tới trước DB commit.

### 22.4. Trace kết nối tới source/version correctness

Khi source load kết quả có `sourceRevision`, có thể ghi outcome `freshness=acceptable|stale_rejected` và age bucket, không cần luôn ghi numeric version. Với security-sensitive data, tránh xuất user/resource scopes ra APM, kể cả dạng partial.

## 23. Hệ thống quan sát cũng có overhead và điểm nóng

Nếu mỗi GET Caffeine mất microseconds mà instrumentation serialize một JSON log, tính HMAC, gọi `PTTL` Redis và gửi span event, công cụ quan sát có thể tốn CPU/network nhiều hơn chính cache hit.

### 23.1. Nguyên tắc instrument theo chi phí

- **Counters/timers aggregate:** chi phí thấp, dùng với labels hữu hạn.
- **Per-event logs:** có sampling/rate limit, không log mỗi cache hit mặc định.
- **Top-K sketches:** bounded memory và batched emission.
- **Deep diagnostics:** bật có thời hạn, theo family/group, qua feature flag được kiểm soát.
- **Redis scans/slowlog/monitor:** chỉ khi cần, hạn chế quyền và budget.

### 23.2. Tự đo chi phí instrumentation

~~~text
request p99 before vs after instrumentation
CPU allocation rate / GC pause
cache throughput / source throughput
telemetry bytes/s and queue backlog
metrics active time series
collector/exporter timeouts
~~~

Không để telemetry exporter block hot path khi backend monitoring outage. Dùng bounded queues, sampling và drop policy được định nghĩa; **không** để drop telemetry trở thành cache miss hoặc làm source DB bị gọi lại.

### 23.3. Cẩn thận với nested metrics

Một logical cache GET có thể tạo L1 miss, L2 miss, source load và L1/L2 PUT. Tất cả là events hợp lệ nhưng không được xem chúng là “5 user requests”. Hãy phân loại operation scope, trace parent/child và metric units để tránh double counting.

## 24. Quy trình điều tra từ triệu chứng đến nhóm khóa

Khi API p99 tăng, dùng một quy trình có giả thuyết rõ:

~~~mermaid
flowchart TD
    A["API route p99 tăng"] --> B{"Cache errors tăng?"}
    B -->|"Có"| Err["Kiểm tra Redis/client/network + fallback"]
    B -->|"Không"| C{"L1/L2 miss rate tăng?"}
    C -->|"Có"| D["Phân rã theo family/group class"]
    C -->|"Không"| E{"Redis GET latency/bytes tăng?"}
    D --> F{"Invalidation/TTL/generation churn?"}
    F -->|"Có"| Inv["Inspect events, TTL, stale fill, scope"]
    F -->|"Không"| Src["Inspect source cost, key fragmentation"]
    E -->|"Có"| Node["Per-node CPU/network/slots, payload size"]
    E -->|"Không"| App["App serialization, GC, thread pool, downstream"]
    Err --> Fix["Canary mitigation & verify correctness"]
    Inv --> Fix
    Src --> Fix
    Node --> Fix
    App --> Fix
~~~

### 24.1. Bước 1 — khoanh đúng route và cửa sổ

~~~text
Route: GET /api/public/courses
Incident window: 10:00–10:15
Affected: p99 40ms → 1.500ms; 503 0.1% → 4%
Deployment: no/new version? scheduled job? Redis failover?
Traffic: request QPS, tenant tiers, pagination distribution
~~~

Các con số là giả định. Không dùng average p99 của 24 giờ để điều tra một spike 3 phút. Đặt time range chứa **baseline trước sự cố, sự cố và sau phục hồi**.

### 24.2. Bước 2 — tách L1, L2, source

| Tín hiệu | Điều cần hỏi |
| --- | --- |
| Caffeine hit/miss | Có cold deploy, TTL expiry, memory eviction? |
| Redis client GET errors | Có timeout, connection, cluster redirection? |
| Redis GET p99 | Nút thắt client/network/server ở đâu? |
| Source load/s | Cache misses có thật sự đổ vào DB? |
| Source query duration/pool wait | Một query đắt hay quá nhiều queries? |
| Invalidation/generation rate | Có update/event storm? |
| Payload size/serialization | Có big value hoặc DTO mới lớn? |

### 24.3. Bước 3 — phân rã region/group class

Ví dụ:

~~~text
courseDetailsV4        L2 miss  100/s  GET p99  4 ms
categoryTreeV3         L2 miss   10/s  GET p99  5 ms
courseSearchPagesV4    L2 miss 3.000/s GET p99 30 ms

Within courseSearchPagesV4:
  category_page         miss 2.400/s
  fulltext_search       miss   500/s
  tag_filter            miss   100/s
~~~

Ở đây category pages là mục tiêu điều tra. Không nhất thiết cần biết categoryId ngay; trước tiên xác định **family và group class** để loại bỏ các hướng sai.

### 24.4. Bước 4 — xác minh nhóm cụ thể có quyền

Nếu category pages có hàng nghìn IDs, bật bounded top-K sampling trong vài phút, chỉ lưu opaque aliases và số liệu để xác định một/few heavy hitters. Một backend diagnostic có quyền có thể truy vấn nguồn/registry để ánh xạ alias về **scope nghiệp vụ đã phê duyệt**, không để frontend nhận raw Redis keys. Với group public category, có thể chọn báo danh mục public theo business ID nếu security policy cho phép; không mặc định dữ liệu cá nhân cũng được như vậy.

### 24.5. Bước 5 — kiểm tra hypothesis cùng thời điểm

~~~text
10:02 admin bulk publish 500 courses
10:02 category generation bumps/s tăng
10:02 L2 MISS courseSearchPagesV4 tăng
10:02 DB source reads/s tăng
10:03 Redis CPU primary B tăng
10:03 route p99 tăng
~~~

Sự trùng thời điểm gợi giả thuyết, chưa chứng minh. Phải đối chiếu **event IDs, query grouping, cache key generations, source queries và per-shard traffic**. Đừng áp global TTL tăng lên như “chữa triệu chứng” trước khi kiểm tra correctness.

### 24.6. Bước 6 — canary mitigation và bằng chứng

Ví dụ thử thay **generation toàn tenant** bằng **generation per category** trên một tenant canary. Đo:

- Invalidation scopes/event.
- Miss/s và source reads/s cho canary.
- API p95/p99 và DB pool wait.
- Stale membership, count/page correctness.
- Redis memory/old-generation bytes.
- Tác động tới categories khác.

Nếu hit ratio tăng nhưng stale result violations cũng tăng, thay đổi **không đạt mục tiêu**.

## 25. Từ chẩn đoán đến giải pháp: đúng loại hotspot

| Hotspot | Kiểm tra trước | Biện pháp có thể phù hợp | Rủi ro khi làm sai |
| --- | --- | --- | --- |
| Một public hot key, L2 GET/s cao | L1 hit, value size, freshness | Caffeine L1, prewarm, coalescing | L1 stale, lệch phiên bản |
| Big cached page | Payload p99, serialization/network | Tối ưu projection, pagination, compression có benchmark | CPU nén/giải nén tăng |
| Query variants quá nhiều | Canonicalization, uniqueness | Key normalization, admission, size cap | Key collision làm trả sai filter |
| Expiry đồng bộ | TTL distribution và spikes | TTL jitter, refresh-ahead, staged warmup | Jitter vượt hard age |
| Invalidation quá rộng | Event→group map | Targeted invalidation/group generation | Bỏ sót dependency tạo stale |
| High generation churn | Bumps/s, writes/s | Granularity, bounded coalescing trong stale budget | Coalesce quá lâu làm dữ liệu cũ |
| Hot Redis shard | Per-node ops/CPU/slots | Cải thiện hash tag, distribution, scale topology | CROSSSLOT, loss of atomic ops |
| Hot key không thể chia slot | Key GET share, value small | L1, read-only replica strategy tùy consistency, redesign | Replica stale, invalidation fan-out |
| Cold data chiếm memory | Bytes vs hits | TTL/size cap, admission, eviction | Cache miss tăng ở nhóm quan trọng |
| Source DB bị stampede | Concurrent loads/s | Single-flight, bulkhead, prewarm | Deadlock/fencing nếu lock sai |
| L1 heap/GC hotspot | Object size, GC pause | MaximumWeight, smaller DTO, fewer variants | Evict quá mạnh tăng L2 load |
| Redis timeout khi outage | Error rate, client pool | Circuit breaker, bounded fallback | DB overload hoặc fail-open bảo mật |

Không có giải pháp nào chỉ được đánh giá qua `cache hit ratio`. Chúng phải giữ **freshness, permission, tenant isolation, query correctness** và có đường rollback.

### 25.1. Chống hot key bằng L1: thuận lợi nhưng cần invalidation

Một immutable public category tree phù hợp Caffeine L1. Tuy nhiên 12 JVM có 12 copies; update danh mục phải fan-out revision/epoch hoặc bị giới hạn stale theo TTL contract. Nếu permission/secret data cần thu hồi ngay, thêm L1 dài hạn có thể làm tăng rủi ro.

### 25.2. Key splitting: không tự biến một result thành nhiều keys

Chia một snapshot lớn thành nhiều fragments có thể giảm payload GET, nhưng tăng round trips, inconsistency khi các fragments khác revision và invalidation fan-out. Cần split theo **đơn vị đọc thật** và bảo đảm snapshot/version contract.

### 25.3. Key replication có điều kiện

Một hot public immutable value có thể được replicate thành N read-only aliases để phân phối GET trên shards nếu routing và invalidation được thiết kế đúng. Nhưng:

- Mỗi alias cần TTL/version nhất quán.
- Fan-out PUT/evict tăng.
- Client phải chọn alias ổn định/phân phối đều.
- Redis Cluster consistency/atomicity theo các slots không tự được giải quyết.

Không replicate permission/strong-consistency state chỉ để giảm CPU một shard nếu chưa chứng minh correctness.

### 25.4. Query cache và hot group

Nếu category=42 có hàng nghìn sort/page/filter variations, cache key phải canonicalize chính xác; **không** bỏ sort/filter khỏi key để giảm variants rồi làm các request khác nhau dùng chung result. Có thể giới hạn cache cho hot pages (page 0–2) và bypass cache cho deep pages nếu hiệu quả kém, với source capacity budget.

### 25.5. Bảo vệ source khi miss storm

Single-flight local chống duplicate load trong JVM. Với nhiều JVM, cần bounded concurrent source calls, optional distributed coordination có owner/fencing, jitter/warmup và load shedding. Một Redis circuit breaker mở chỉ ngăn Redis calls, không giới hạn DB fallback.

### 25.6. Không tăng Redis capacity để sửa key collision

Nếu `@Cacheable(key="#courseId")` thiếu tenant/locale, key collision gây trả dữ liệu sai. Redis CPU/size không giải quyết được lỗi này. Observability cần phân biệt hiệu năng và correctness; việc ưu tiên bảo mật/khắc phục key identity có thể quan trọng hơn tăng hit ratio.

## 26. Cảnh báo theo SLO và dấu hiệu bất thường

Một alert “L2 hit ratio dưới 90%” dễ tạo nhiễu ở cold/deep-page regions. Tốt hơn là kết hợp **tác động tới user, nguồn và số mẫu**.

### 26.1. Các alert mang ý nghĩa

~~~text
ALERT: Cache-dependent route p99 exceeds SLO
AND source loads/s exceeds expected budget
AND cache L2 miss rate rises abnormally

ALERT: Redis primary CPU/p99 skew
AND one primary sustained saturation
AND client timeout/error rises

ALERT: Query generation churn
AND bumps/s > baseline
AND hit ratio deteriorates / old-key bytes grow

ALERT: Invalidation lag exceeds data freshness budget
OR stale read detected in correctness canary
~~~

Đây là **điều kiện minh họa**, không phải biểu thức alert chuẩn để copy vào production. Ngưỡng và cửa sổ phải dựa trên baseline, time of day, sampling volume, route importance và source headroom.

### 26.2. Tách cảnh báo độ mới khỏi cảnh báo hiệu năng

Một service có hit ratio 99% và p99 10 ms vẫn có thể phục vụ permission cũ sau revoke. **Freshness/authorization violation** có mức độ nghiêm trọng riêng; không đợi Redis CPU cao mới cảnh báo.

### 26.3. Alert trên skew

Một ví dụ:

~~~text
max(redis_primary_ops_per_second)
---------------------------------
median(redis_primary_ops_per_second)
~~~

Tỷ số skew cao liên tục có thể là tín hiệu phân phối workload lệch; nhưng số node ít, failover, maintenance, slot assignments khác nhau và scaling asymmetry có thể ảnh hưởng. So CPU, network, ops/s cùng với topology tại thời điểm đó.

### 26.4. Khác nhau giữa baseline và anomaly

Một trang chủ có traffic tăng 5 lần vào ngày khai giảng có thể là **traffic hợp lệ**, không phải code bug. Dùng baseline theo chu kỳ, campaigns, traffic shape và release markers. Dẫu vậy, source SLO vẫn cần bảo vệ khi traffic vượt dự kiến.

### 26.5. Một metric thấp không phải lúc nào tốt

Redis commands/s giảm có thể do Caffeine hit tăng **hoặc** Redis circuit breaker OPEN và application đang đẩy tải sang PostgreSQL. Hãy nối metrics ở từng tier và outcome.

## 27. Công bằng giữa tenant và tài nguyên chung

Trong hệ đa tenant, một tenant có workload nóng có thể làm Redis Cluster/DB chậm cho tenants khác (*noisy neighbor*). Cần quan sát vừa đủ để bảo vệ fairness mà không làm lộ tenant IDs.

### 27.1. Nhóm tenant theo profile

~~~text
tenant_tier = small | medium | large
traffic_class = normal | burst
cache_family = courseSearchPagesV4
source_load_class = cheap | medium | expensive
~~~

Các lớp nên được định nghĩa rõ, không phân loại bằng thông tin nhạy cảm và không tùy ý gắn tên khách hàng vào label. Trong incident cần ánh xạ một tenant cụ thể, dùng diagnostic hệ thống có authorization, retention/approval riêng.

### 27.2. Fairness không chỉ là per-tenant rate limit

Một tenant có nhiều keys lớn, frequency thấp vẫn có thể chiếm memory của Redis; một tenant có một hot key có thể chiếm CPU. Có thể cần **quota memory/query count**, max result size, request admission và priority policies theo workload.

### 27.3. Không để telemetry trở thành công cụ enumeration

Một dashboard hiển thị “tenant X có 3 kết quả truy vấn điều trị bệnh” có thể lộ hoạt động nhạy cảm. Dùng minimum aggregation threshold, masked cohort, quyền phân lớp, và tránh labels/tooltip hiển thị raw values. Với personal/permission caches, ưu tiên thống kê family-level thay vì top-K người dùng.

### 27.4. Đo tác động chéo tenant

Sau khi một group được tối ưu, kiểm tra p99/hit/source reads của **những tenant không tham gia canary**, vì một Redis shard thay routing hoặc bulkhead policy có thể chuyển tác động sang nhóm khác.

## 28. Ma trận kiểm thử cho khả năng quan sát điểm nóng

| Kịch bản | Dàn dựng | Kỳ vọng từ telemetry |
| --- | --- | --- |
| L1 hit | Caffeine đã có entry đúng | L1 HIT +1, không có Redis GET/source load |
| L1 miss, L2 hit | Redis có result | L1 MISS, L2 HIT; không load DB |
| L1 miss, L2 miss | Cả hai không có entry | L1 MISS, L2 MISS, source load thật được đếm |
| Redis GET timeout | Network/proxy fault | L2 ERROR, không tính MISS; fallback riêng |
| Circuit OPEN | Redis client bypass | BYPASS/REJECT riêng, Redis ops không tăng |
| Source load coalesced | 100 readers cùng hot key | Source executions ít hơn request misses |
| Concurrent multi-JVM | 12 JVM cold same key | Phát hiện nguồn bị nhân tải xuyên instances |
| Caffeine capacity eviction | maximumSize/Weight rất nhỏ | Region eviction/estimated size pressure |
| Caffeine expire | Entry quá TTL | Expiration và miss khác explicit invalidation |
| Redis big value | Một result lớn 1 MiB | Payload bytes/network latency tăng |
| High key cardinality | Hàng triệu filters/page keys | Metrics label series **không** tăng theo key |
| Group classifier | category/text/tags phối hợp | Enum class đúng, stable, no raw values |
| Hot key sampling | 1 key chiếm 40% requests | Top-K estimate xác định heavy hitter trong window |
| Top-K estimator error | Two near-equal hot keys | Báo uncertainty/sampling, không đòi exact count |
| Group skew | Category42 nhiều hơn others | Group-class metrics + protected drill-down |
| Hash-tag hot slot | Nhiều keys cùng Redis slot | Per-primary skew visible, không suy INFO per prefix |
| Redis partial shard failure | Một primary timeout | Per-node/client errors, cluster avg không che |
| Redis failover | Node roles đổi | Dashboard giữ đúng mapping theo thời gian |
| Redis reshard | Slot reassign | Topology markers, không nhầm với key disappearance |
| Redis INFO stats | Mixed cache/session workloads | Không tuyên bố metrics theo business region |
| MGET versus GET | Batch 20 keys | Command count và logical lookups được phân biệt |
| Keys count by namespace | 1 triệu keys dynamic | Không chạy full KEYS scan trong hot path |
| TTL synchronization | 10.000 entries cùng expiry | Miss spike và source QPS spike cùng window |
| TTL jitter | Randomized expiry | Miss spike giảm, hard freshness vẫn đúng |
| Group generation churn | Invalidate every second | Bumps/s, miss/s, old-key bytes thay đổi |
| Duplicate events | Một outbox event phát hai lần | Count events/duplicate riêng, không double-cause source churn |
| Stale fill | Loader cũ hoàn tất sau bump | Metric rejected stale fill và correctness |
| Replica lag | New generation đọc old source snapshot | Source watermark/lag, không tuyên bố fresh |
| Authorization on hit | Permission revoked, L1 còn entry | Không serve trái quyền; security signal |
| Query cache collision | Sort/tenant thiếu trong key | Correctness test fail dù hit ratio cao |
| Histogram p99 | Latency mix bimodal | p99 phản ánh tail, có sample count |
| Metrics duplicate binder | Manual + auto cùng scope | Không double count |
| Trace sanitization | Synthetic email trong request | Không raw PII trong spans/logs/labels |
| Metrics exporter outage | Collector timeout | Cache hot path không block vô hạn |
| Autoscale | Replicas 12 → 24 | Per-instance và aggregate metrics đúng |
| Prewarm scheduled | Worker nạp 1.000 keys | cause=PREWARM không nhầm user traffic |
| Cold deployment | Nhiều fresh JVMs | L1 hit giảm tạm, source budget được bảo vệ |
| Scaled-down cache tier | Giảm Redis nodes | Detect per-primary skew/memory pressure |

### 28.1. Unit test của group classifier

~~~java
@Test
void queryWithCategoryOnlyIsCategoryPage() {
    CourseSearchRequest q = new CourseSearchRequest(
        17, 42L, null, Set.of(), 0, 20, "popular");

    assertEquals(KeyGroupClass.CATEGORY_PAGE,
        new CacheGroupClassifier().classify(q));
}

@Test
void fullTextTakesPriorityOverCategory() {
    CourseSearchRequest q = new CourseSearchRequest(
        17, 42L, "redis caching", Set.of(), 0, 20, "relevance");

    assertEquals(KeyGroupClass.FULLTEXT_SEARCH,
        new CacheGroupClassifier().classify(q));
}
~~~

Ví dụ giả định JUnit 5 và record/classifier đã khai báo ở phần trước. Cần bổ sung test tag filter, empty text, null tags và query đặc biệt để đảm bảo taxonomy không trượt khi code đổi.

### 28.2. Test metrics đúng mẫu số

~~~text
Given: 10 HTTP requests
  7 L1 hits
  3 L1 misses
  2 L2 hits trong 3 L1 misses
  1 L2 miss, 1 source load

Expected:
  L1 hit ratio = 7/10 = 70%
  L2 conditional hit ratio = 2/3 ~ 66,7%
  End-to-end hit ratio = 9/10 = 90%
  Source loads = 1
~~~

Đặt counter values thử nghiệm rồi đối chiếu dashboard/formulas, không chỉ xem “metric tồn tại”. Test với Redis ERROR/BYPASS riêng để tránh mẫu số bị hiểu sai.

### 28.3. Load test và fault injection có kiểm soát

1. Dàn dựng 12 JVM, có Caffeine/Redis/DB test environment.
2. Tạo traffic theo Zipf-like hoặc heavy-hitter distribution, có một hot category rõ.
3. Ghi baseline per-family/group/tier và per-node Redis.
4. Thử TTL synchronized, generation bump storm, large value và Redis partial failure.
5. Ghi source loads/s, pool wait, Redis p99, API p99, heap/GC, correctness.
6. Bật mitigation canary; so với control group cùng traffic shape.
7. Kiểm tra metrics labels count không bùng theo unique keys/tenants.
8. Kết thúc: phục hồi cluster, reconcile data, xác minh freshness.

Không inject fault bằng `FLUSHALL` hoặc `KEYS *` trên production. Thao tác test phải có phạm vi, ngân sách và rollback trong môi trường kiểm soát.

### 28.4. Test observation overhead

Benchmark cache hot path với instrumentation **bật/tắt**:

~~~text
Caffeine p50/p99 lookup duration
CPU allocation & GC pauses
requests/s sustained
Redis operations/s
telemetry queue bytes/s
active metric series
~~~

Nếu log mỗi hit làm cache GET chậm thêm 2 ms, đó không còn là quan sát chi phí thấp. Giảm event volume, dùng counters aggregate và sampling/differential capture.

## 29. Tình huống tổng hợp: một danh mục làm Redis và PostgreSQL nóng

Giả sử nền tảng có:

- 12 Spring Boot instances với Caffeine L1, Redis Cluster 4 primaries L2, PostgreSQL.
- 12.000 search GET/s, trong đó 25% thuộc một category 42, còn lại trải đều.
- Category 42 có nhiều hot pages và frequent `popularity_score` updates.
- Các nhóm khác dùng cached query khá hiệu quả.
- Query nguồn category 42 tốn trung bình 250 ms trong thời điểm tải cao.
- Dashboard tổng có end-to-end cache hit ratio khoảng 85–86%, nhưng p99 của search route vượt 1.500 ms.

Quan sát giả định:

| Nhóm | GET/s | L1 hit ratio | L2 conditional hit ratio |
| --- | ---: | ---: | ---: |
| Category 42 | 3.000 | 30% | 20% |
| Các nhóm khác | 9.000 | 90% | 95% |

### 29.1. Tính source reads/s theo nhóm

Category 42:

\[
3\,000\times(1-0.30)\times(1-0.20)=1\,680\text{ reads/s}.
\]

Các nhóm khác:

\[
9\,000\times(1-0.90)\times(1-0.95)=45\text{ reads/s}.
\]

Tổng:

\[
1\,680+45=1\,725\text{ source reads/s}.
\]

Category 42 chiếm khoảng **97,4% tổng source reads** theo mô hình này, dù chỉ chiếm **25% HTTP search traffic**. Đây là nhóm nóng đúng nghĩa từ góc nhìn DB cost, không phải chỉ Redis GET/s.

### 29.2. Hit ratio tổng che nguyên nhân

Hit ratio end-to-end category 42:

\[
0.30+0.70\times0.20=0.44=44\%.
\]

Các nhóm khác:

\[
0.90+0.10\times0.95=0.995=99.5\%.
\]

Toàn route:

\[
\frac{3\,000\times0.44+9\,000\times0.995}{12\,000}
=0.85625=85.625\%.
\]

Một chỉ số tổng **85,6%** không nói được rằng category 42 chỉ hit **44%**, và chịu gần như toàn bộ source QPS. Không chọn giải pháp chỉ vì muốn đẩy tổng hit ratio qua một ngưỡng đẹp.

### 29.3. Giả thuyết và tín hiệu

~~~text
H1: frequent popularity updates bump generation toàn category
  -> đo generation bumps/s + old-key memory + miss after bump

H2: cache keys không canonical, duplicate query variants
  -> đo unique key estimates, filter normalization, schema versions

H3: một Redis primary giữ hot slot từ hash tag {tenant17}
  -> đo per-primary CPU/ops/network + slot placement

H4: DB source query quá đắt ngay cả khi QPS vừa phải
  -> đo query template p99, execution plan, pool wait, index usage

H5: L1 bị evict vì big values/heap pressure
  -> Caffeine stats, JVM GC, payload distribution
~~~

Những giả thuyết không loại trừ nhau. Không đọc bừa raw keys bằng `MONITOR`; ưu tiên instrumentation theo group class và top-K sample có scope.

### 29.4. Tại sao DB có thể nghẽn?

Theo Little's Law, với 1.680 source loads/s × 0,25 giây trung bình, ta có **~420 concurrent requests in-flight** trong điều kiện ổn định nếu nguồn có thể duy trì throughput đó. Nếu connection pool/DB chỉ chịu một phần mức này, query durations và queue wait có thể tăng mạnh, khiến p99 xấu thêm. Đây là kiểm tra sơ bộ, không phải sizing DB chính thức.

### 29.5. Một thử nghiệm cải tiến

Canary một nhóm query category 42:

- Xác định field nào ảnh hưởng membership/sort/projection thật.
- Giảm invalidation thừa bằng group dependency chính xác.
- Bảo đảm key canonical theo filter/sort/page/tenant/generation.
- Bật local single-flight và source bulkhead.
- Prewarm trang đầu có ngân sách nếu source revision đã cập nhật.
- Giới hạn cache ở những pages có lợi ích đọc nhiều.
- Không tăng stale budget nếu business không phê duyệt.

Giả định hiệu quả canary: L1 hit category 42 tăng từ 30% lên 70%, L2 conditional hit tăng từ 20% lên 80%. Khi đó source reads ước tính:

\[
3\,000\times(1-0.70)\times(1-0.80)=180\text{ reads/s}.
\]

Giảm từ **1.680 → 180 reads/s**, tức ít hơn **1.500 source reads/s**, nếu workload và hit ratios thực sự đạt giả định. Phải đo DB QPS thực, query correctness, stale-age, Redis memory và API p99; không báo cải thiện chắc chắn chỉ từ một phép tính.

### 29.6. Không bỏ qua chuyện primary B nóng

Ngay cả khi source QPS giảm, nếu Redis primary B vẫn nhận đa phần GETs từ một hash tag, Redis p99 có thể vẫn cao. Tiếp tục so per-primary skew, payload size và client requests. Nếu một hot key không thể phân phối, L1 hoặc read model khác có thể hiệu quả hơn resharding.

### 29.7. Dữ liệu quan sát an toàn

Dashboard phổ thông có thể hiển thị:

~~~text
family=courseSearchPagesV4
groupClass=category_page
L2 misses/s=...
sourceLoadTotalTime/s=...
Redis primary p99=...
~~~

Chẩn đoán category 42 cụ thể chỉ được thực hiện trong công cụ đã phân quyền, tránh tạo metric label `tenantId` hoặc `searchText`. Nếu group có dữ liệu học viên cá nhân, drill-down còn cần giới hạn chặt hơn.

## 30. Runbook: 15 phút đầu khi phát hiện cache hotspot

Runbook dưới đây là **thứ tự ưu tiên**, không là cam kết thời gian xử lý.

### 30.1. Phát hiện và khoanh vùng

1. Ghi lại route SLO ảnh hưởng, p95/p99, error rate và time window.
2. Xác định các cache families trên đường route.
3. Tách L1 hits, L2 hits/misses/errors/bypass; kiểm tra số lượng mẫu.
4. So Redis per-primary CPU, commands, RTT, network, memory và failover.
5. So source query loads/s, total time, DB pool wait và app GC.

### 30.2. Phân loại hotspot

~~~text
READ-HOT?        GET/s tập trung ở vài keys?
MISS-HOT?        Miss rate và source loads tăng?
BIG-VALUE?       Payload bytes / serialization tăng?
INVALIDATION?    Bumps/s hoặc evictions theo event tăng?
MEMORY?          Many cold variants / evictions?
HOT-SHARD?       Redis primary/slot skew?
ERROR?           Redis/network/serializer timeouts?
CORRECTNESS?     Stale reads/version drift?
~~~

### 30.3. Bảo vệ nguồn ngay nếu vượt budget

1. Bật/kiểm tra source fallback bulkhead và circuit breakers phù hợp.
2. Giảm retries không có lợi, kiểm soát Redis failure mode.
3. Ưu tiên nguồn cho business writes/critical routes.
4. Nếu cần, shed expensive deep-page searches theo API contract.
5. **Không** mở stale permission/authorization chỉ để cứu hit ratio.

### 30.4. Drill-down có giới hạn

1. Chọn cache family/group class bằng aggregate metrics.
2. Bật bounded top-K sampling có thời hạn khi cần.
3. Chỉ xem aliases/metadata đã sanitize, theo RBAC và purpose.
4. Không chạy `KEYS *`, `FLUSHALL` hoặc `MONITOR` tùy tiện.
5. Đối chiếu query family, generation, write events và physical slots.

### 30.5. Canary, kiểm chứng và khôi phục

1. Viết giả thuyết có thể bác bỏ bằng metric.
2. Thực hiện một thay đổi có phạm vi nhỏ, có rollback.
3. Đo API p99, source QPS, Redis CPU, Caffeine heap và freshness.
4. Đảm bảo query key/filter/tenant/permission correctness.
5. Tăng rollout dần theo headroom thực.
6. Ghi incident timeline, nguyên nhân, alert cần cải thiện và cost before/after.

### 30.6. Điều gì không nên làm khi nóng ruột?

Không tăng TTL cho mọi cache family, bật global cache clear, ép mọi key vào một hash tag, log raw Redis keys/values, ghi per-user metrics labels, hoặc mở toàn bộ Redis traffic sau failover mà không quan sát source capacity. Những thao tác đó thường chuyển sự cố hoặc tạo rủi ro privacy/consistency mới.

## 31. Câu hỏi và bài tập tự đánh giá

### 31.1. Câu hỏi

1. Vì sao dashboard Redis `keyspace_hits` không đủ để tìm cache region có tỷ lệ miss cao?
2. Phân biệt cache region, Redis namespace, key group, hot key, hot slot và hot shard. Nêu ví dụ một namespace trải trên bốn primaries.
3. Với L1 hit 75% và L2 conditional hit 80%, end-to-end hit ratio bằng bao nhiêu? Nếu có 20.000 GET/s đơn giản, ước tính source reads/s thế nào?
4. Vì sao một key 512 KiB với 200 GET/s có thể nóng hơn key 2 KiB với 2.000 GET/s xét network?
5. Nêu hai cách một query key bị duplicate dù query semantics tương đương. Cách nào là sửa đúng, cách nào có nguy cơ collision?
6. Tại sao không dùng `metric{key=rawRedisKey}` dù phần lớn keys không chứa PII?
7. Count-Min Sketch có tự trả top-100 keys hay cần tập candidates?
8. Khi một Redis primary CPU 95% nhưng các primary khác 20%, nên kiểm tra gì trước khi reshard?
9. Vì sao di chuyển slot không chia được một hot key trên nhiều primaries?
10. Vì sao một `@Cacheable` method timer không đo đủ cache hit latency?
11. Caffeine `recordStats()` có đo toàn Redis Cluster và từng category group không?
12. Vì sao số source loader executions có thể khác số cache misses?
13. Hãy phân biệt Redis `commandstats` counts với số HTTP requests.
14. Khi invalidation generation tăng từ 10 lên 11, keys generation 10 biến mất ngay không? Cần metric gì cho memory?
15. Một dashboard p99 lấy `avg(p99 per JVM)` có đúng không? Nên aggregate như thế nào?
16. Khi Redis circuit breaker OPEN, server GET/s giảm mạnh. Vì sao đây không chắc là tín hiệu tốt?
17. Nếu Caffeine L1 hit ratio tăng nhờ TTL dài nhưng user thấy status cũ, đánh giá thay đổi là thành công hay thất bại?
18. Làm sao điều tra một key group cụ thể mà không đưa raw userId/email vào Prometheus?
19. Đề xuất hai alerts cho miss storm và hai alerts cho freshness correctness.
20. Những phép thử nào chứng minh instrumentation không tạo high-cardinality metrics hoặc làm chậm L1 hot path?

### 31.2. Gợi ý đáp án

**1.** `INFO stats` là counter cấp Redis server/node, không phân biệt cache name, key prefix hoặc Caffeine L1. Cần instrument application/Cache adapter theo family/group class và so với source loads.

**2.** Region là logical family ở ứng dụng; namespace là prefix/key convention; group là tập query keys có dependency tương đồng; hot key là một key có tải lớn; slot là partition theo hash và shard/primary quản lý tập slots. Một namespace không có hash tag bó hẹp có thể phân tán trên bốn primaries.

**3.** \(h_{\mathrm{end}}=0.75+0.25\times0.80=0.95=95\%\). Source reads ước tính \(20\,000\times0.25\times0.20=1\,000/s\) nếu mỗi L2 miss gọi source một lần và không có bypass/errors/coalescing.

**4.** Key 512 KiB × 200/s ≈ 100 MiB/s, còn 2 KiB × 2.000/s ≈ 3,9 MiB/s payload. Network throughput khác command QPS; cần xét L1 absorption, serializer và overhead thực.

**5.** Filter tags là một tập nhưng thứ tự input khác nhau, hoặc cùng default sort được biểu diễn bằng explicit/implicit params. Sửa bằng canonicalization giữ semantics; bỏ filter/sort/tenant khỏi key để “giảm variants” là collision có thể trả sai result.

**6.** Mỗi key tạo một time series, gây cardinality/cost cao, raw keys có thể chứa PII/secrets hoặc thông tin nghiệp vụ. Hãy dùng allowlisted group class và protected bounded diagnostic sampler.

**7.** Count-Min Sketch ước lượng count của item được hỏi, không tự liệt kê heavy hitters. Cần tập ứng viên hoặc kết hợp thuật toán top-K, với tradeoff/ước lượng sai số.

**8.** Xem per-node ops/network, command mix, payload, client pool, slot distribution/hash tags, failover/reshard state, latency và source impact. Không reshard chỉ vì CPU trung bình không đều.

**9.** Một key thuộc một slot tại một thời điểm; chuyển slot chỉ đổi primary phụ trách. L1, read model, replication có versioning hoặc đổi cách sử dụng dữ liệu có thể cần, tùy consistency.

**10.** Cache hit thường bypass phương thức có `@Cacheable`; timer trong method chỉ thấy loads/misses, không thấy time của interceptor/cache GET. Instrument tại outer facade/cache adapter và source loader riêng.

**11.** Không. Stats là của Cache instance/JVM, không có Redis Cluster hoặc domain group metadata. Cần aggregate theo instance và phân nhóm qua adapter/typed request.

**12.** Single-flight/coalescing khiến nhiều misses chia sẻ một loader; một source load có thể fill nhiều keys hoặc retry cũng có thể tạo nhiều source executions. Đo riêng.

**13.** Một HTTP request có thể gây nhiều Redis commands; một `MGET` có thể đọc nhiều keys; pipelines/functions có semantics khác. Commandstats cấp node không map một-một tới user requests.

**14.** Versioned lookup có thể bỏ chọn keys g10 nhưng chúng vẫn chiếm Redis memory tới TTL/eviction/cleanup. Đo bumps/s, old-key bytes estimate, TTL buckets, Redis used memory và evictions.

**15.** Không. Mean của p99 các JVM không phải p99 toàn traffic khi phân phối/mẫu số khác nhau. Aggregate histogram buckets/observations tương thích hoặc dùng hệ tracing/distribution được thiết kế; hiển thị sample count.

**16.** Circuit OPEN làm client ngừng gọi Redis, nên Redis counters giảm nhưng cache fallback có thể đổ sang DB. Xem L1 expiration, source load, bulkhead rejects, API p99/503 và breaker state cùng nhau.

**17.** Thất bại nếu vi phạm freshness/correctness contract. Hit ratio là phương tiện giảm tải, không được đánh đổi tính đúng đắn hoặc security.

**18.** Trước tiên dùng metrics family/group class; khi cần, top-K sampling alias/opaque handles trong công cụ có RBAC, TTL và mục đích rõ. Không gắn per-user aliases vào labels phổ thông.

**19.** Miss storm: L2 misses/s tăng cùng source loads/s và route p99; generation bumps/s tăng cùng DB pool wait. Freshness: invalidation lag vượt SLO; sampled stale-read/required source-version violations phát hiện.

**20.** Test nhiều unique keys/tenants rồi assert active series vẫn bounded, labels là enum; benchmark instrumentation bật/tắt đo CPU/allocations/L1 p99; test exporter outage không block cache path; dùng synthetic PII để kiểm tra log/trace/metric output.

## 32. Checklist production cho hotspot observability

~~~text
BUSINESS GOALS
Đã biết route/operation nào cần giảm p95/p99 và source cost chưa?
Cache được đánh giá bằng freshness/correctness cùng hit ratio không?
Mỗi family có source of truth, owner, TTL, invalidation policy rõ không?
Khi thay đổi cache, có baseline và canary/control group không?

GROUP TAXONOMY
Đã phân biệt cache region, namespace, group class và key identity chưa?
Cache group classifier có dựa trên typed request thay raw Redis substring không?
Các group classes có bounded enums và stable semantics không?
Query filters/sort/page/tenant có canonical hóa đúng không?
Hot key, hot group, hot Redis slot và hot source query có được tách không?
Multi-tenant scope có tránh bỏ sót hoặc trộn dữ liệu không?

HIT, MISS AND SOURCE
L1 hit ratio có mẫu số là lookups thật tới L1 không?
L2 conditional hit ratio có chỉ tính những requests tới L2 không?
End-to-end hit ratio có tránh double count nhiều operations/request không?
Cache ERROR, BYPASS, EXPIRED có khác MISS bình thường không?
Caffeine stats có bật recordStats và thu từ đúng instances không?
Source actual loads có được đếm riêng cache misses không?
Coalescing/single-flight có được đo theo số loaders thật không?
Source query duration, DB pool wait, CPU/IO có được theo dõi không?

METRICS AND CARDINALITY
Metrics có cache family/tier/op/outcome/group class phù hợp không?
Không có raw cache key, email, token, userId, dynamic tenantId làm labels chứ?
Đã tính cardinality budget của label combinations và histogram buckets chưa?
Đã test 1 triệu unique IDs không làm số series tăng theo IDs chưa?
Không phát manual và auto metrics trùng mà dashboard cộng hai lần chứ?
Histogram p99 có sample counts và aggregate bằng buckets đúng không?
Timer scopes có tách cache, Redis client, source và HTTP không?
Trong Redis GET error có metric error chứ không bị tính nhầm miss không?

REDIS AND CLUSTER
Có dashboard Redis INFO stats/commandstats/memory/cpu per node không?
Đã ghi rõ INFO không tự trả metrics theo cache prefix/key group chưa?
Có đo per-primary ops/s/CPU/network/latency và node roles không?
Hash tags có thể làm keys nóng chung slot không?
Đã kiểm tra resharding không giải quyết một hot key đơn lẻ chưa?
GET/MGET/pipelines có được đếm theo đúng đơn vị command/lookup không?
Có tránh KEYS *, FLUSHALL, MONITOR tùy tiện trong production không?
Nếu cần SCAN có scope/budget/permission và không coi là snapshot không?
Big values, payload size, network egress, serializer có được đo không?

TTL, INVALIDATION AND FRESHNESS
Có đo TTL buckets/age buckets và hard freshness deadline không?
Expiry/eviction và business invalidation/generation bump có được tách không?
Duplicate events và fan-out rộng có được theo dõi không?
Old generation keys có TTL/budget memory và estimate tồn dư không?
Invalidation lag từ commit tới readers có được đo đúng phạm vi không?
Caffeine L1 có revision/epoch invalidation phù hợp freshness SLO không?
Stale fill/replica lag có được detect qua sourceRevision/watermark không?
Không tăng TTL chỉ để đẹp hit ratio khi stale budget không cho phép chứ?
Security/permission stale violations có alert độc lập performance không?

TOP-K AND DIAGNOSTIC PRIVACY
Top-K sampling có bounded memory, window, sampling rate rõ không?
Không có raw Redis keys/PII/credentials trong top-K output không?
Nếu dùng HMAC alias có secret management/domain separation/rotation không?
Drill-down từ alias tới domain scope có RBAC, audit, retention không?
Không nhầm sampled estimate thành exact count không?
Hệ metrics có không cho enumerate cá nhân hoặc tenant nhạy cảm không?

INCIDENT AND OPERATIONS
Alerts có dựa trên route SLO, source headroom và số mẫu không?
Đã quan sát L1 khi Redis outage kéo dài chưa?
Có đo fallback attempts/s, bulkhead rejects và DB overload không?
Redis recovery có gradual ramp, không mở traffic đồng loạt không?
Runbook có phân loại read-hot, miss-hot, memory-hot, invalidation-hot không?
Mỗi canary có abort thresholds và rollback được xác định không?
Đã xác minh fixes không chuyển hotspot sang tenant hoặc shard khác chưa?
Telemetry exporter failure có không block hot cache path không?
Logs/traces có không chứa raw key/value/token, kể cả exception paths không?
Đã test load, TTL expiry storm, cluster failover và source saturation chưa?
Sau incident có ghi root cause/điều kiện phát hiện và prevention không?
~~~

## 33. Kết luận

**Quan sát điểm nóng theo vùng cache hoặc nhóm khóa** là việc nối nhiều bức tranh: **route người dùng**, **logical cache family và group class**, **Caffeine L1**, **Redis L2 và từng shard**, **source query**, **TTL/invalidation** và **freshness/correctness**. Chỉ nhìn hit ratio hoặc Redis CPU trung bình sẽ bỏ sót một nhóm query nhỏ có thể gây phần lớn DB load, hoặc một hash tag làm nóng một primary.

Để có hệ quan sát đáng tin, cần xây **metric schema rõ đơn vị và mẫu số**, group classifier từ typed query, **bounded low-cardinality labels**, top-K sampling được kiểm soát, histograms cho tail latency, per-node Redis signals và tracing đã loại dữ liệu nhạy cảm. Hiểu giới hạn của từng công cụ: Caffeine stats là local, Redis INFO không tự phân tách theo cache namespace, server-side SLOWLOG khác client p99, và nhiều cache misses không nhất thiết bằng nhiều source executions.

Cuối cùng, xử lý đúng **loại hotspot**: hot key có thể hợp Caffeine L1, big value cần tối ưu payload, synchronized expiry cần jitter/refresh, invalidation churn cần dependency chính xác, hot shard cần xem slot distribution, và miss storm cần single-flight/bulkhead. Đo **p95/p99, source reads/s, Redis CPU/network, memory, invalidation lag và correctness** trước/sau canary. Một thay đổi cache chỉ thực sự tốt khi **giảm độ trễ/tải nguồn mà không làm mất độ mới, tính đúng đắn hoặc khả năng cô lập dữ liệu**.
