# Kiểm thử hiệu năng cùng tính đúng đắn khi cache lỗi hoặc dữ liệu bị cũ

## 1. Cache nhanh hơn nhưng có thể làm sai kết quả

Một nền tảng học tập hiển thị danh mục khóa học. Đọc danh mục hàng nghìn lần mỗi phút từ database có thể tốn tài nguyên; cache giúp giảm latency và tải database. Tuy nhiên cache có thể mất kết nối, trả dữ liệu cũ, bị xóa giữa lúc đọc hoặc lưu nhầm dữ liệu của tenant khác.

Một cache chỉ được coi là thành công khi vừa cải thiện hiệu năng, vừa giữ đúng hợp đồng dữ liệu mà use case yêu cầu. Hit ratio cao không chứng minh tính đúng đắn.

Bài thuộc chương **Cache và hiệu năng** của Clean Architecture. Sau bài, người học có thể:

- Đặt cache ở adapter phù hợp với Dependency Rule.
- Xác định dữ liệu nào được phép stale và stale tối đa bao lâu.
- Xử lý cache miss, cache outage, invalidation failure và stale-fill race.
- Chống cache stampede và cache-key collision.
- Kiểm thử correctness khi cache lỗi và đo hiệu năng cold/warm.
- Chọn fallback phù hợp với mức độ quan trọng của dữ liệu.

## 2. Xác định source of truth và freshness contract

Cache là bản sao có thể tái tạo; database hoặc service sở hữu dữ liệu mới là **source of truth**. Trước khi chọn TTL, cần định nghĩa mức nhất quán theo từng loại dữ liệu:

| Dữ liệu | Stale có thể chấp nhận? | Chính sách gợi ý |
| --- | --- | --- |
| Mô tả khóa học, ảnh đại diện | Thường có trong thời gian ngắn | TTL vài phút, stale-while-revalidate |
| Danh sách bài viết/tài liệu | Tùy trải nghiệm | TTL ngắn, invalidate khi publish |
| Học phí/giá thanh toán | Rất hạn chế | Xác nhận lại từ source of truth khi checkout |
| Số chỗ còn lại | Có thể gây overbooking | Kiểm tra/giữ chỗ nguyên tử tại command |
| Quyền truy cập khóa học | Không được stale theo hướng cấp nhầm quyền | Đọc policy/entitlement authoritative |
| Kết quả tìm kiếm | Có thể stale có giới hạn | Cache theo query/filter và TTL |

Hãy ghi rõ:
- **Freshness bound:** dữ liệu được phép cũ tối đa bao lâu.
- **Read-after-write:** người vừa cập nhật có phải thấy thay đổi ngay không?
- **Stale fallback:** khi source of truth lỗi, có được trả dữ liệu cũ không?
- **Failure mode:** fail open với dữ liệu không nhạy cảm hay fail closed với dữ liệu ảnh hưởng quyền/tiền/chỗ?

Không có một TTL đúng cho mọi loại dữ liệu. TTL là một phần của business/consistency contract, không chỉ là tuning kỹ thuật.

## 3. Đặt cache ở adapter, giữ use case độc lập

Use case phụ thuộc query port theo ngôn ngữ ứng dụng:

~~~java
// application/CourseCatalogQuery.java
package com.acme.catalog.application;

import java.util.Optional;
import java.util.UUID;

public interface CourseCatalogQuery {
    Optional<CourseSummary> findById(UUID courseId);
}

public record CourseSummary(
    UUID id,
    String title,
    String description,
    long version
) {}
~~~

Adapter cache bọc adapter đọc dữ liệu gốc:

~~~text
GetCourseDetails use case
  -> CourseCatalogQuery port
      -> CachedCourseCatalogAdapter
          -> CacheStore
          -> SqlCourseCatalogAdapter (source of truth)
~~~

Application không cần biết Redis, Caffeine, TTL hay cache eviction. Composition root chọn decorator và cấu hình cache. Domain không nên phụ thuộc annotation hoặc API của cache provider.

Cache có thể nằm trong decorator quanh output port, query adapter hoặc read-model adapter. Chọn một boundary nhất quán, tránh rải cache logic trong controller và entity.

## 4. Cache-aside: hit, miss và lỗi cache

Cache-aside thường hoạt động như sau:

1. Đọc cache theo key.
2. Nếu có entry hợp lệ, trả kết quả.
3. Nếu miss, đọc source of truth.
4. Lưu kết quả vào cache với TTL.
5. Trả kết quả.

Ví dụ adapter tối giản:

~~~java
package com.acme.catalog.infrastructure;

import com.acme.catalog.application.*;
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;

public final class CachedCourseCatalogAdapter
    implements CourseCatalogQuery {

    private final CacheStore cache;
    private final CourseCatalogQuery source;
    private final Duration ttl;

    public CachedCourseCatalogAdapter(
        CacheStore cache,
        CourseCatalogQuery source,
        Duration ttl
    ) {
        this.cache = cache;
        this.source = source;
        this.ttl = ttl;
    }

    @Override
    public Optional<CourseSummary> findById(UUID id) {
        String key = "course:v1:" + id;

        try {
            Optional<CourseSummary> hit = cache.get(key);
            if (hit.isPresent()) return hit;
        } catch (CacheUnavailableException | InvalidCacheEntryException ignored) {
            // Cache lỗi hoặc entry không đọc được: bypass cache, đọc source.
        }

        Optional<CourseSummary> result = source.findById(id);

        if (result.isPresent()) {
            try {
                cache.put(key, result.get(), ttl);
            } catch (CacheUnavailableException ignored) {
                // Không làm hỏng kết quả đọc authoritative.
            }
        }
        return result;
    }
}
~~~

Contract hỗ trợ:

~~~java
public interface CacheStore {
    Optional<CourseSummary> get(String key);
    void put(String key, CourseSummary value, Duration ttl);
    void evict(String key);
}

public final class CacheUnavailableException extends RuntimeException {
    public CacheUnavailableException(Throwable cause) {
        super(cause);
    }
}
~~~

`InvalidCacheEntryException` là lỗi adapter dành cho entry hỏng/không deserialize được. Các public top-level type trong ví dụ Java được đặt ở file riêng. Chỉ chuyển lỗi thuộc cache thành cache miss; không bắt exception chung từ source repository.

Ví dụ minh họa cache fail-open cho danh mục không nhạy cảm: cache lỗi thì bypass, nhưng lỗi từ `source.findById` vẫn phải được xử lý theo error contract của source. Không bắt mọi exception rồi giả cache miss; làm vậy có thể che bug mapping hoặc lỗi database.

Với dữ liệu cần freshness mạnh, không cho cache outage tự động biến thành stale success. Nếu authoritative source cũng không truy cập được, trả lỗi phù hợp.

## 5. Cache key phải bao gồm mọi chiều ảnh hưởng kết quả

Một key chỉ dùng course ID có thể không đủ nếu response thay đổi theo tenant, locale, role hoặc visibility.

Ví dụ:

~~~text
course:v2:{tenantId}:{locale}:{visibilityScope}:{courseId}
~~~

Key phải phản ánh các input làm thay đổi representation hoặc quyền truy cập. Nếu bỏ tenant/authorization scope, cache có thể trả dữ liệu của người dùng khác.

Quy tắc:
- Chuẩn hóa key và version schema khi DTO thay đổi.
- Không đưa token, secret hoặc PII vào key.
- Query list phải bao gồm filter, sort, pagination và tenant.
- Negative caching (cache “không tồn tại”) cần TTL ngắn; nếu resource vừa được tạo, negative entry cũ có thể che dữ liệu mới.
- Không cache response chứa dữ liệu cá nhân theo key dùng chung.

## 6. Invalidation, TTL và stale-fill race

Cache-aside thường invalidation khi dữ liệu thay đổi:

~~~text
BEGIN
  UPDATE courses SET title = ... , version = version + 1
  INSERT outbox CourseChanged(courseId, newVersion)
COMMIT

outbox relay -> evict/update course cache
~~~

Ghi database trước, phát invalidation sau commit. Nếu xóa cache trước commit rồi transaction rollback, cache miss có thể đọc lại giá trị cũ; nếu phát event trước commit, consumer có thể xử lý thay đổi chưa tồn tại.

Nhưng invalidation sau commit vẫn có cửa sổ stale: process có thể crash trước khi xóa cache. Outbox giúp việc invalidation được retry bền vững. TTL là lớp giới hạn thời gian stale còn sót lại.

### Race khi cache miss đồng thời với update

1. Reader A cache miss, đọc DB version 4.
2. Writer B commit version 5 và invalidate cache.
3. Reader A ghi version 4 vào cache sau invalidation.
4. Các reader sau nhận version 4 cho tới khi TTL hết.

Giải pháp khi freshness quan trọng:
- Cache entry có source version; chỉ chấp nhận ghi nếu version không thấp hơn generation/version hiện tại.
- Dùng generation token/fencing: reader ghi cache chỉ khi generation không đổi kể từ lúc bắt đầu đọc; writer tăng generation sau commit.
- Dùng versioned key và cập nhật con trỏ version hiện hành.
- Với dữ liệu cần read-after-write nghiêm ngặt, bypass cache hoặc đọc theo version authoritative.

Chỉ gọi `evict(key)` sau commit chưa đủ để ngăn stale-fill race.

## 7. Stale-while-revalidate và stale-if-error

Với nội dung ít nhạy cảm, có thể giữ hai mốc:
- Fresh TTL: thời gian entry được xem là mới.
- Stale window: khoảng tối đa cho phép trả entry cũ trong khi refresh hoặc source lỗi.

~~~text
t0              t1                 t2
|---------------|------------------|
fresh           stale-while-        stale window ends
                revalidate
serve cache     serve stale +       do not serve stale
                refresh async       beyond policy
~~~

Stale-while-revalidate giảm latency khi entry vừa hết fresh TTL: trả stale trong giới hạn rồi refresh nền. Stale-if-error cho phép trả bản cũ khi source lỗi, nhưng chỉ khi domain chấp nhận.

Không dùng stale fallback cho:
- quyền truy cập hoặc trạng thái khóa tài khoản,
- giá/điều kiện thanh toán cần xác nhận hiện thời,
- tồn kho/số chỗ được cấp,
- quyết định authorization hoặc quota.

Nếu trả stale, nên đưa freshness metadata vào telemetry hoặc response metadata để vận hành biết đang phục vụ dữ liệu cũ. Không để stale vô thời hạn.

## 8. Cache stampede và bảo vệ source of truth

Khi một key phổ biến hết TTL, hàng nghìn request có thể đồng thời đọc DB để refill. Đây là cache stampede.

Biện pháp:
- **Single-flight/request coalescing:** một request tải dữ liệu, các request khác chờ cùng kết quả.
- **Distributed lock/lease:** hữu ích khi có nhiều application replicas; cần lease timeout và fencing để lock hết hạn không cho worker cũ ghi đè.
- **TTL jitter:** cộng/trừ ngẫu nhiên nhỏ để nhiều key không hết hạn cùng lúc.
- **Stale-while-revalidate:** tiếp tục phục vụ stale trong cửa sổ cho phép.
- **Rate limit/bulkhead cho cache refill:** giới hạn tải lên DB.

Negative caching có thể giảm truy vấn lặp cho ID không tồn tại, nhưng TTL phải ngắn và invalidation khi tạo resource phải đúng.

## 9. Cache failure policy: fail open hay fail closed?

Không nên có một chính sách chung cho mọi cache:

| Tình huống | Hành vi phù hợp |
| --- | --- |
| Cache timeout, DB khỏe, dữ liệu catalog | Bypass cache, đọc DB; ghi cache best-effort |
| Cache timeout, DB khỏe, dữ liệu nhạy cảm | Bypass cache và đọc authoritative source |
| Cache và DB đều lỗi, stale catalog còn trong window | Có thể trả stale kèm freshness signal |
| Cache và DB đều lỗi, quyền truy cập | Fail closed; không cấp quyền dựa trên cache cũ |
| Cache trả entry hỏng/không deserialize được | Treat as miss, metric/log; đọc source |
| Cache eviction thất bại sau update | Outbox retry, TTL bound và alert |

Fail open ở đây nghĩa là bỏ qua cache và đi tới source of truth, không phải trả kết quả mặc định. Fail closed nghĩa là từ chối quyết định nhạy cảm khi không thể xác minh trạng thái authoritative.

Bảo vệ DB khi cache outage bằng bulkhead, connection pool, rate limit và load shedding. Nếu cache là lớp giảm tải quan trọng, bypass toàn bộ có thể làm DB quá tải; cần capacity plan và degraded mode có kiểm soát.

## 10. Kiểm thử tính đúng đắn khi cache lỗi hoặc dữ liệu cũ

### Cache hit không gọi source

~~~java
@Test
void returnsCachedValueWithoutReadingSource() {
    CourseSummary cached = course("v1");
    when(cache.get("course:v1:" + id)).thenReturn(Optional.of(cached));

    var result = adapter.findById(id);

    assertEquals(Optional.of(cached), result);
    verifyNoInteractions(source);
}
~~~

### Cache outage bypass cache nhưng không che lỗi source

~~~java
@Test
void bypassesUnavailableCacheAndReadsSource() {
    when(cache.get(anyString()))
        .thenThrow(new CacheUnavailableException(new IOException()));
    when(source.findById(id)).thenReturn(Optional.of(course("v2")));

    var result = adapter.findById(id);

    assertEquals("v2", result.orElseThrow().title());
    verify(source).findById(id);
}
~~~

Test thêm trường hợp `cache.put` lỗi: kết quả source vẫn được trả. Nhưng nếu `source.findById` lỗi, adapter phải truyền lỗi đó ra ngoài thay vì trả empty/default.

### Kiểm thử invalidation và stale-fill race

Dùng fake cache có generation/version:
1. Reader bắt đầu load version 4 và ghi nhận generation 8.
2. Writer commit version 5, tăng generation lên 9 và phát invalidation.
3. Reader version 4 hoàn tất; cache từ chối ghi vì generation đã đổi.
4. Lần đọc sau không nhận version 4.

Kiểm thử update bình thường: sau commit version 5, cache bị invalidate; lần đọc kế tiếp nhận version 5. Nếu invalidation event thất bại, outbox vẫn pending và relay retry.

### Kiểm thử stale policy

- Entry fresh: trả cache.
- Entry stale trong allowed window: trả stale và trigger refresh theo policy.
- Entry quá stale: không trả.
- Quyền truy cập/seat availability: không sử dụng stale fallback.
- Cache payload corrupt: cache miss, source được gọi và metric tăng.

## 11. Kiểm thử hiệu năng: đo cả latency lẫn tải hệ thống

So sánh ít nhất các kịch bản:

| Kịch bản | Mục đích |
| --- | --- |
| Cold cache | Đo chi phí miss và refill |
| Warm cache | Đo hit latency |
| Cache disabled | Baseline không cache |
| Cache outage | Đo fallback và tải DB |
| Expiry/stampede | Đo burst khi key hết hạn |
| Invalidation sau write | Đo freshness và read-after-write |
| Mixed read/write | Đo hiệu năng dưới workload thực tế |

Đo:
- p50/p95/p99 latency và throughput.
- Cache hit/miss/error ratio.
- Database query rate, CPU, connection pool saturation.
- Cache memory, eviction rate và serialization cost.
- Stale response count/age.
- Refill concurrency, lock wait và timeout.
- Correctness assertions trong lúc benchmark: version không lùi, tenant không rò dữ liệu, không trả quyền/seat sai.

Không chỉ chạy benchmark warm-cache rồi kết luận hệ thống nhanh. Cache outage hoặc expiry đồng loạt có thể khiến DB chịu tải lớn hơn cả khi không cache.

Dùng workload đại diện, warm-up có kiểm soát, đủ thời gian quan sát tail latency, và chạy nhiều lần. Không đặt ngưỡng p99 tùy tiện; xác định SLO trước rồi so sánh với baseline.

## 12. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Cache mọi dữ liệu cùng TTL | Freshness sai theo nghiệp vụ | Contract theo loại dữ liệu |
| Chỉ kiểm hit ratio | Cache nhanh nhưng trả dữ liệu sai | Correctness + performance tests |
| Key chỉ gồm entity ID | Rò tenant/locale/permission | Key gồm mọi chiều ảnh hưởng |
| Evict trước commit | Rollback làm cache miss/refill sai | Invalidate sau commit |
| Chỉ evict sau commit, không xử lý crash | Stale kéo dài | Outbox retry + TTL |
| Không chống stale-fill race | Reader cũ ghi đè sau invalidation | Generation/version fencing |
| Cache outage bypass không giới hạn | DB quá tải | Bulkhead, load shedding, capacity plan |
| Stale fallback cho authorization | Cấp quyền sai | Fail closed/authoritative check |
| TTL tất cả key giống nhau | Expiry stampede | Jitter, single-flight |
| Cache exception bị nuốt mọi loại | Che bug/serialization error | Catch lỗi cache cụ thể, phân loại |

Checklist review:
- Source of truth và freshness bound đã rõ?
- Loại dữ liệu nào được phép stale, stale tối đa bao lâu?
- Read-after-write có yêu cầu nghiêm ngặt không?
- Cache key có tenant, locale, filter và visibility scope cần thiết?
- Cache outage bypass/fallback theo policy nào?
- Invalidation có sau commit và durable qua outbox không?
- Có bảo vệ stale-fill race bằng version/generation?
- Có single-flight, TTL jitter và refill limit?
- Cache miss có làm DB quá tải khi cache down?
- Metrics có hit/miss/error, stale age, DB load và tail latency?
- Tests có rollback, cache outage, corrupt entry, invalidation race và concurrent refill?
- Benchmark có cold/warm/outage/mixed workload và correctness assertions?

## 13. Tổng kết

Cache là bản sao để tăng hiệu năng; source of truth vẫn quyết định trạng thái nghiệp vụ. Muốn cache an toàn, cần freshness contract theo loại dữ liệu, key đúng scope, invalidation sau commit, xử lý crash qua outbox và chống stale-fill race.

Trong Clean Architecture, cache nằm ở adapter/decorator quanh port; use case và domain không phụ thuộc cache provider. Khi cache lỗi, bypass sang source nếu có thể; chỉ phục vụ stale khi policy cho phép và có giới hạn. Kiểm thử phải chứng minh cả kết quả đúng lẫn hành vi khi cache miss, outage, invalidation race và stampede.

**Cache tốt không chỉ làm hit nhanh. Nó phải giữ đúng dữ liệu trong điều kiện lỗi, đồng thời chứng minh được lợi ích hiệu năng bằng phép đo cold, warm và degraded mode.**
