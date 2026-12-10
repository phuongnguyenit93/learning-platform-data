# Thiết kế khóa cache, thời hạn sống và invalidation theo hợp đồng ứng dụng

## Mục tiêu

Sau bài học, người học có thể:

- Xác định dữ liệu nào phù hợp để cache và dữ liệu nào không nên cache.
- Thiết kế cache key đủ phân biệt tenant, tài nguyên và biến thể kết quả.
- Chọn TTL theo yêu cầu freshness, tải hệ thống và chi phí truy vấn.
- Invalidate sau khi dữ liệu nguồn commit, có xét đến race condition và nhiều instance.
- Đặt cache ở adapter để use case không phụ thuộc Redis, Caffeine hay annotation framework.

## 1. Cache là tối ưu hóa, không phải nguồn dữ liệu chuẩn

Cache giữ bản sao dữ liệu để giảm latency hoặc tải lên hệ thống nguồn. Dữ liệu chuẩn vẫn thuộc database hoặc dịch vụ sở hữu nó. Cache có thể mất, hết hạn hoặc chứa giá trị cũ; use case không được dựa vào cache như nơi lưu trạng thái duy nhất.

Trước khi cache, xác định:

1. **Tần suất đọc và chi phí đọc:** truy vấn có đắt hoặc lặp lại đủ nhiều không?
2. **Độ tươi dữ liệu:** người dùng có chấp nhận dữ liệu cũ trong vài giây/phút không?
3. **Phạm vi người dùng:** kết quả có khác theo tenant, actor, role, locale hoặc quyền không?
4. **Tính nhạy cảm:** dữ liệu có chứa secret, thông tin cá nhân hoặc quyết định phân quyền không?
5. **Hành vi khi cache lỗi:** có thể fallback về nguồn, hay phải từ chối vì chi phí/quy định?

Không nên cache access token, credential hoặc kết quả authorization lâu dài chỉ vì truy vấn quyền tốn thời gian. Nếu cache dữ liệu nhạy cảm, cần quy định encryption, TTL, eviction và quyền truy cập cache.

## 2. Application định nghĩa truy vấn; adapter định nghĩa cache

Ví dụ use case đọc tóm tắt tài liệu. Application sở hữu contract và DTO; cache implementation nằm ở adapter.

~~~java
// application/DocumentSummary.java
package example.application;

public record DocumentSummary(
    String documentId, String title, long revision
) {}
~~~

~~~java
// application/DocumentSummaryQuery.java
package example.application;

public record DocumentSummaryQuery(
    String tenantId, String documentId, String locale
) {
    public DocumentSummaryQuery {
        if (tenantId == null || tenantId.isBlank()
                || documentId == null || documentId.isBlank()
                || locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("INVALID_SUMMARY_QUERY");
        }
        locale = java.util.Locale.forLanguageTag(locale).toLanguageTag();
    }
}
~~~

~~~java
// application/DocumentSummaryReader.java
package example.application;

import java.util.Optional;

public interface DocumentSummaryReader {
    Optional<DocumentSummary> find(DocumentSummaryQuery query);
}
~~~

Use case chỉ phụ thuộc `DocumentSummaryReader`. Nó không biết key, TTL, Redis, Caffeine hoặc cách cache bị invalidated. Nếu truy vấn cần authorization, use case/policy kiểm tra quyền **trước khi trả dữ liệu**; cache không thay thế bước đó.

## 3. Thiết kế cache key theo mọi chiều làm thay đổi kết quả

Key phải chứa mọi đầu vào có ảnh hưởng đến dữ liệu trả về. Với ví dụ trên, tối thiểu gồm:

- tenantId: ngăn dữ liệu tenant A được dùng cho tenant B;
- documentId: xác định tài nguyên;
- locale: nếu title/summary được dịch;
- representation/schema version: khi cấu trúc hoặc cách tính summary thay đổi.

~~~java
// adapter/cache/DocumentSummaryKey.java
package example.adapter.cache;

public record DocumentSummaryKey(
    int schemaVersion, String tenantId,
    String documentId, String locale
) {}
~~~

Với cache in-process, record có equality/hashCode ổn định trong runtime. Với Redis hoặc cache phân tán, adapter phải serialize key theo format có namespace và version rõ ràng, ví dụ `doc-summary:v2:{tenant}:{document}:{locale}`; encode hoặc hash thành phần để dấu phân cách trong ID không gây nhập nhằng. Không dùng `toString()` mặc định của object làm định dạng key bền vững.

**Thiếu một chiều trong key là lỗi correctness hoặc bảo mật.** Nếu kết quả phụ thuộc role/permission scope, hãy cache dữ liệu không cá nhân hóa rồi kiểm tra quyền riêng; hoặc thêm một permission fingerprint/version phù hợp. Không dùng role name đơn giản nếu hai người cùng role nhưng grants khác nhau.

## 4. Cache decorator ở adapter

Decorator triển khai cùng application port và bọc reader thật. Ví dụ dùng Caffeine cho cache trong một tiến trình:

~~~java
// adapter/cache/CachedDocumentSummaryReader.java
package example.adapter.cache;

import com.github.benmanes.caffeine.cache.Cache;
import example.application.*;
import java.util.Optional;

public final class CachedDocumentSummaryReader
        implements DocumentSummaryReader {
    private final DocumentSummaryReader source;
    private final Cache<DocumentSummaryKey,
                       Optional<DocumentSummary>> cache;

    public CachedDocumentSummaryReader(
            DocumentSummaryReader source,
            Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache
    ) {
        this.source = source;
        this.cache = cache;
    }

    @Override
    public Optional<DocumentSummary> find(DocumentSummaryQuery query) {
        var key = new DocumentSummaryKey(
            2, query.tenantId(), query.documentId(), query.locale()
        );
        return cache.get(key, ignored -> source.find(query));
    }
}
~~~

`cache.get(key, loader)` của Caffeine giúp phối hợp việc load cùng key trong một cache instance, giảm cache stampede cục bộ. Nó không đảm bảo chỉ có một lần đọc trên nhiều process. `Optional.empty()` cũng được cache, vì vậy phải đặt TTL cho negative result ngắn và cân nhắc việc tài nguyên mới được tạo ngay sau một lần “không tìm thấy”.

Composition root chọn dùng decorator hay reader trực tiếp:

~~~java
@Bean
DocumentSummaryReader documentSummaryReader(
        SqlDocumentSummaryReader sql,
        Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache
) {
    return new CachedDocumentSummaryReader(sql, cache);
}
~~~

Đây là fragment cấu hình ở bootstrap. Nếu cần tắt cache để kiểm thử hoặc xử lý sự cố, composition root có thể đăng ký reader trực tiếp mà không sửa use case.

Cache có giới hạn kích thước và TTL rõ ràng:

~~~java
@Bean
Cache<DocumentSummaryKey, Optional<DocumentSummary>> summaryCache() {
    return Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build();
}
~~~

Đoạn cấu hình trên dùng TTL cố định 30 giây. Nếu negative result cần TTL ngắn hơn, dùng cache riêng cho miss hoặc Caffeine `Expiry` để đặt thời hạn theo giá trị; không giả định mọi entry trong một cache đều cần cùng freshness.

## 5. Chọn TTL theo freshness và chi phí

TTL (time to live) là thời gian một entry được phép tồn tại trước khi hết hạn. Không chọn một con số chung cho mọi dữ liệu.

| Loại dữ liệu | TTL khởi điểm minh họa | Lý do |
| --- | --- | --- |
| Danh mục ít thay đổi | 5–30 phút | Có thể chấp nhận stale ngắn |
| Tóm tắt tài liệu thường cập nhật | 15–60 giây | Giảm tải nhưng freshness vẫn quan trọng |
| Kết quả không tìm thấy | 2–10 giây | Tránh giữ lâu kết quả âm khi tài nguyên vừa được tạo |
| Quyền truy cập/grant | Rất ngắn hoặc không cache | Thu hồi quyền cần có hiệu lực nhanh |
| Số dư, trạng thái thanh toán | Không cache tùy tiện | Stale có thể gây quyết định tài chính sai |

Các khoảng thời gian chỉ là điểm bắt đầu; đo hit rate, latency, độ trễ invalidation và yêu cầu nghiệp vụ trước khi chốt.

TTL ngắn giảm cửa sổ stale nhưng tăng lượt đọc nguồn. TTL dài giảm tải nhưng tăng nguy cơ dữ liệu cũ. Có thể thêm **jitter** để tránh hàng loạt entry hết hạn cùng lúc:

~~~java
Duration ttlWithJitter(Duration base, RandomGenerator random) {
    double factor = 0.8 + random.nextDouble() * 0.4; // 0.8–1.2
    return Duration.ofMillis((long) (base.toMillis() * factor));
}
~~~

Jitter không thay thế invalidation. Nó chỉ phân tán thời điểm hết hạn. Cũng cần giới hạn kích thước cache và eviction policy; TTL không tự ngăn memory growth nếu entry không được truy cập lại hoặc cache không có capacity bound.

Với Caffeine `expireAfterWrite` đơn giản, mọi entry dùng cùng TTL. Jitter theo từng entry cần `Expiry`/cache abstraction hỗ trợ expiry động; không thể đạt jitter per-entry chỉ bằng cách gọi hàm random rồi giữ nguyên cấu hình `expireAfterWrite`.

## 6. Invalidation sau khi dữ liệu nguồn commit

Cache-aside phổ biến có luồng:

1. Đọc: cache hit trả kết quả; cache miss đọc database rồi điền cache.
2. Ghi: commit database trước.
3. Sau commit, invalidation adapter xóa các biến thể cache liên quan.

Không xóa cache trước khi transaction commit: nếu transaction rollback, cache bị xóa không cần thiết; tệ hơn, một request có thể đọc trạng thái cũ từ database rồi điền lại cache trong lúc transaction chưa commit.

Với dữ liệu quan trọng, ghi domain event/outbox cùng transaction:

~~~java
// Domain event thuần, phát sinh sau khi tài liệu đổi revision.
public record DocumentUpdated(
    String tenantId, String documentId, long revision
) {}
~~~

Outbox relay chuyển event thành message; cache invalidation consumer xóa các key của document. Như vậy nếu process chết sau commit, outbox vẫn giữ yêu cầu invalidation để worker xử lý lại.

~~~java
// adapter/cache/DocumentCacheInvalidator.java
package example.adapter.cache;

import com.github.benmanes.caffeine.cache.Cache;

public final class DocumentCacheInvalidator {
    private final Cache<DocumentSummaryKey, ?> cache;

    public DocumentCacheInvalidator(Cache<DocumentSummaryKey, ?> cache) {
        this.cache = cache;
    }

    public void invalidateDocument(String tenantId, String documentId) {
        cache.asMap().keySet().removeIf(key ->
            key.tenantId().equals(tenantId)
                && key.documentId().equals(documentId)
        );
    }
}
~~~

Nếu invalidation message được giao lặp, thao tác xóa key phải idempotent. Nếu có nhiều locale hoặc schema version, invalidator phải xóa **mọi biến thể** của tài nguyên, không chỉ một key mặc định.

Với cache local trên nhiều application instance, một message consumer group chia tải có thể chỉ xóa cache của **một** instance. Phải broadcast invalidation tới mọi instance (pub/sub hoặc consumer group riêng cho từng node), hoặc dùng distributed cache dùng chung. Nếu không, node còn lại giữ entry cũ đến khi TTL hết hạn.

### Invalidation có thể bị race với cache fill

Một race thường gặp:

1. Request A cache miss và đọc revision 4 từ database.
2. Request B cập nhật revision 5, commit và xóa cache.
3. Request A hoàn tất chậm rồi ghi revision 4 vào cache sau lần xóa.

TTL chỉ giới hạn thời gian tồn tại của giá trị cũ; nó không ngăn race này. Với dữ liệu cần freshness chặt hơn, dùng version/generation fence: cache fill chỉ được ghi nếu generation hiện tại vẫn bằng generation lúc bắt đầu đọc; hoặc dùng key có revision và đọc revision hiện hành từ nguồn chuẩn. Với dữ liệu chấp nhận eventual consistency, nêu rõ stale window trong hợp đồng.

## 7. Không cache nhầm quyền và dữ liệu theo người dùng

Cache key cần phản ánh phạm vi dữ liệu. Ví dụ documentId có thể duy nhất toàn hệ thống nhưng điều đó không chứng minh người gọi có quyền đọc. Luồng an toàn:

1. Xác thực actor ở inbound adapter.
2. Use case kiểm tra tenant và quyền tài nguyên.
3. Sau khi được phép, đọc dữ liệu qua query port/cache decorator.

Nếu summary chứa trường chỉ một nhóm người dùng được xem, cache kết quả chung có thể làm lộ dữ liệu giữa các nhóm. Hãy tách phần dữ liệu chung và phần cá nhân hóa, hoặc key theo scope quyền đã xác minh. Không cache quyết định allow/deny mà không có chiến lược thu hồi và version quyền rõ ràng.

## 8. Kiểm thử cache key, TTL và invalidation

### Unit test decorator

~~~java
package example.adapter.cache;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import example.application.DocumentSummary;
import example.application.DocumentSummaryQuery;
import example.application.DocumentSummaryReader;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CachedDocumentSummaryReaderTest {
    static final class CountingDocumentSummaryReader
            implements DocumentSummaryReader {
        private int calls;

        @Override
        public Optional<DocumentSummary> find(DocumentSummaryQuery query) {
            calls++;
            return Optional.of(new DocumentSummary(
                query.documentId(), "Tiêu đề", 1L
            ));
        }

        int calls() { return calls; }
    }

@Test
void sameQueryUsesCachedValue() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder()
        .maximumSize(100)
        .build();
    var reader = new CachedDocumentSummaryReader(source, cache);
    var query = new DocumentSummaryQuery("t-1", "d-1", "vi");

    reader.find(query);
    reader.find(query);

    assertEquals(1, source.calls());
}

@Test
void differentTenantDoesNotShareCacheEntry() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    var reader = new CachedDocumentSummaryReader(source, cache);

    reader.find(new DocumentSummaryQuery("t-1", "d-1", "vi"));
    reader.find(new DocumentSummaryQuery("t-2", "d-1", "vi"));

    assertEquals(2, source.calls());
}

@Test
void invalidationForcesReload() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    var reader = new CachedDocumentSummaryReader(source, cache);
    var query = new DocumentSummaryQuery("t-1", "d-1", "vi");

    reader.find(query);
    cache.invalidate(new DocumentSummaryKey(2, "t-1", "d-1", "vi"));
    reader.find(query);

    assertEquals(2, source.calls());
}

@Test
void documentInvalidationRemovesAllLocalesButKeepsOtherTenant() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    var reader = new CachedDocumentSummaryReader(source, cache);
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "vi"));
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "en"));
    reader.find(new DocumentSummaryQuery("t-2", "d-1", "vi"));

    new DocumentCacheInvalidator(cache).invalidateDocument("t-1", "d-1");
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "vi"));
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "en"));
    reader.find(new DocumentSummaryQuery("t-2", "d-1", "vi"));

    assertEquals(5, source.calls());
}
}
~~~

### Test invalidation và vận hành

| Ca kiểm thử | Điều cần chứng minh |
| --- | --- |
| TTL hết hạn | Lần đọc sau gọi lại nguồn |
| Negative cache | Kết quả empty hết hạn nhanh và không che tài nguyên mới |
| DocumentUpdated | Mọi locale/version key của đúng tenant/document bị xóa |
| Tenant khác | Invalidation không xóa nhầm hoặc trả nhầm dữ liệu |
| Invalidation message giao lặp | Xử lý lặp an toàn |
| DB rollback | Không phát invalidation/event cho thay đổi chưa commit |
| Process chết sau commit | Outbox vẫn được relay để invalidation cuối cùng xảy ra |
| Cache unavailable | Fallback về nguồn hoặc trả lỗi theo policy; không trả dữ liệu sai scope |
| Cache fill race | Giá trị revision cũ không ghi đè generation mới nếu yêu cầu freshness cần bảo đảm |

Với Redis/distributed cache, cần integration test serialization, namespace, TTL thật và invalidation giữa nhiều instance. Unit test Caffeine không chứng minh Redis cluster hoặc broker hoạt động đúng.

## 9. Checklist thiết kế

- [ ] Cache có lợi ích đo được và dữ liệu có freshness policy rõ.
- [ ] Key chứa tenant, resource, locale/filter/projection và schema version khi cần.
- [ ] Không đưa secret hoặc dữ liệu cá nhân trực tiếp vào key/log.
- [ ] TTL phù hợp; negative cache ngắn; có capacity bound và jitter khi cần.
- [ ] Use case không phụ thuộc thư viện cache.
- [ ] Ghi dữ liệu commit trước khi invalidate.
- [ ] Outbox bảo vệ invalidation quan trọng khỏi mất khi process chết.
- [ ] Có cách xử lý nhiều biến thể key và race giữa cache fill/invalidation.
- [ ] Không dùng cache để thay thế authorization hoặc nguồn dữ liệu chuẩn.
- [ ] Có metric hit/miss, eviction, stale age, invalidation lag và fallback rate.

## Ghi nhớ

**Application định nghĩa dữ liệu cần đọc; adapter quyết định cache key, TTL, eviction và invalidation.** Khóa cache phải phân biệt mọi chiều làm thay đổi kết quả, đặc biệt tenant và phạm vi quyền. TTL xác định cửa sổ stale có thể chấp nhận; invalidation sau commit giúp cập nhật nhanh, còn outbox làm yêu cầu invalidation bền vững.

Cache luôn có thể miss hoặc mất. Use case phải hoạt động đúng khi cache tắt; kiểm thử phải chứng minh key isolation, expiry, invalidation và hành vi khi cache/nguồn gặp lỗi.
