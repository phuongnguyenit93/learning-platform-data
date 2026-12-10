# Phân biệt tăng tốc truy cập với yêu cầu nghiệp vụ về độ mới dữ liệu

## 1. Cache giảm độ trễ, nhưng có thể làm dữ liệu cũ đi

Cache giữ một bản sao dữ liệu gần nơi đọc để giảm truy vấn database hoặc gọi dịch vụ từ xa. Nó cải thiện latency và throughput, nhưng mỗi bản sao có thể khác dữ liệu nguồn sau một lần cập nhật.

Vì vậy, câu hỏi thiết kế không chỉ là “dữ liệu này có đọc nhiều không?” mà còn là:

- Người dùng hoặc use case chấp nhận dữ liệu cũ tối đa bao lâu?
- Có cần đọc thấy ngay thay đổi vừa ghi không?
- Dữ liệu có quyết định quyền truy cập, tiền, tồn kho hoặc sức chứa không?
- Nếu cache không sẵn sàng, hệ thống có thể đọc nguồn trực tiếp không?
- Ai chịu trách nhiệm invalidation khi dữ liệu thay đổi?

**Độ mới dữ liệu là một yêu cầu nghiệp vụ; cache là một kỹ thuật tối ưu.** Không chọn TTL chỉ vì một con số tiện dụng. Hãy xác định freshness contract cho từng loại dữ liệu và từng thao tác.

Bài thuộc chương **Cache và hiệu năng** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Sau bài này, bạn có thể phân biệt cacheable read với quyết định cần dữ liệu mới; đặt cache ở adapter; chọn TTL và invalidation theo freshness contract; tránh lẫn dữ liệu giữa tenant/locale; và kiểm thử hit, miss, expiry cùng invalidation.

## 2. Xác định freshness contract trước khi cache

Một TTL chỉ có ý nghĩa khi gắn với yêu cầu cụ thể. Ví dụ:

| Dữ liệu / thao tác | Độ mới phù hợp | Cách xử lý |
| --- | --- | --- |
| Tên, mô tả khóa học trong trang catalog | Có thể chấp nhận trễ vài phút | Cache-aside với TTL và invalidation |
| Ảnh đại diện hoặc taxonomy ít đổi | Có thể chấp nhận trễ lâu hơn | Cache CDN hoặc cache ứng dụng |
| Số chỗ còn lại hiển thị trên trang | Có thể là dữ liệu gợi ý hơi cũ nếu UI nói rõ | Cache ngắn; xác nhận lại khi đăng ký |
| Quyết định giữ chỗ/đăng ký | Phải dựa trên trạng thái có thẩm quyền tại thời điểm ghi | Không dùng cached count làm quyết định cuối; transaction/atomic update |
| Quyền truy cập vừa bị thu hồi | Phải tuân theo yêu cầu bảo mật | Đọc nguồn có thẩm quyền hoặc dùng cơ chế version/revocation phù hợp |
| Trạng thái thanh toán cuối cùng | Cần đối soát đáng tin cậy | Dùng trạng thái payment có thẩm quyền; cache chỉ phục vụ hiển thị nếu cho phép |

Có ba mức yêu cầu thường gặp:

- **Strong/current read:** thao tác phải thấy trạng thái có thẩm quyền mới nhất theo consistency model của hệ thống. Bypass cache hoặc xác nhận trong transaction.
- **Bounded staleness:** chấp nhận bản sao cũ tối đa một khoảng thời gian xác định; TTL là một phần của hợp đồng.
- **Eventual consistency:** chấp nhận cập nhật lan truyền bất đồng bộ; cần có cơ chế invalidation/refresh và cách xử lý khi event bị trễ.

Ngoài độ cũ tối đa, hãy xác định **read-your-writes**: sau khi người dùng đổi tên khóa học, request tiếp theo của chính họ có phải thấy tên mới ngay không? Nếu có, có thể trả dữ liệu vừa ghi, cập nhật/invalidate cache sau commit hoặc đọc từ nguồn chính cho luồng đó.

## 3. Cache nằm ngoài policy nghiệp vụ

Application định nghĩa port đọc catalog bằng kiểu nội bộ:

```java
package com.acme.learning.catalog.application.port.out;

import java.util.Objects;

public record CourseKey(
    String tenantId,
    String courseId,
    String locale
) {
    public CourseKey {
        if (tenantId == null || tenantId.isBlank()
                || courseId == null || courseId.isBlank()
                || locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("INVALID_COURSE_KEY");
        }
    }
}
```

```java
package com.acme.learning.catalog.application.port.out;

public record CourseSummary(
    String courseId,
    String title,
    long version
) {}
```

```java
package com.acme.learning.catalog.application.port.out;

import java.util.Optional;

public interface CourseCatalogReader {
    Optional<CourseSummary> findSummary(CourseKey key);
}
```

Use case chỉ biết `CourseCatalogReader`. Nó không import Caffeine, Redis, Spring Cache hoặc annotation của framework.

Ở outer layer, có thể bọc adapter đọc database bằng một decorator cache-aside:

```java
package com.acme.learning.catalog.adapter.out.cache;

import com.acme.learning.catalog.application.port.out.*;
import com.github.benmanes.caffeine.cache.Cache;
import java.util.Optional;

public final class CachingCourseCatalog implements CourseCatalogReader {
    private final CourseCatalogReader source;
    private final Cache<CourseKey, CourseSummary> cache;

    public CachingCourseCatalog(
            CourseCatalogReader source,
            Cache<CourseKey, CourseSummary> cache) {
        this.source = source;
        this.cache = cache;
    }

    @Override
    public Optional<CourseSummary> findSummary(CourseKey key) {
        // Caffeine không lưu mapping nếu loader trả null.
        var value = cache.get(
            key,
            missingKey -> source.findSummary(missingKey).orElse(null)
        );
        return Optional.ofNullable(value);
    }

    public void invalidate(CourseKey key) {
        cache.invalidate(key);
    }
}
```

`CourseKey`, `CourseSummary` và `CourseCatalogReader` là contract application-owned. `CachingCourseCatalog` là adapter/decorator: cache miss thì đọc source, cache hit thì trả bản sao đã lưu. Cache không thay đổi ý nghĩa của use case và có thể bỏ đi mà application vẫn hoạt động.

Ví dụ cấu hình Caffeine ở composition root:

```java
import com.acme.learning.catalog.application.port.out.*;
import com.acme.learning.catalog.adapter.out.cache.CachingCourseCatalog;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<CourseKey, CourseSummary> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

CourseCatalogReader catalogReader =
    new CachingCourseCatalog(jdbcCourseCatalog, cache);
```

`jdbcCourseCatalog` là adapter nguồn dữ liệu triển khai cùng port. Caffeine chỉ xuất hiện ở composition root và adapter cache; use case không biết thư viện này.

## 4. TTL không thay thế invalidation

`expireAfterWrite(5 phút)` giới hạn thời gian một entry tồn tại kể từ lần ghi vào cache. Nó không đảm bảo mọi lần đọc đều thấy dữ liệu mới:

- Source có thể là read replica đang lag.
- Một node khác có thể vừa cập nhật dữ liệu.
- Event invalidation có thể đến chậm hoặc thất lạc.
- Một request có thể đọc bản cũ trong lúc cập nhật đang diễn ra.

Phân biệt hai chính sách Caffeine thường gặp:

| Chính sách | Ý nghĩa | Có bảo đảm tuổi dữ liệu tối đa? |
| --- | --- | --- |
| `expireAfterWrite` | Hết hạn sau khoảng thời gian từ lần ghi cache | Có, đối với tuổi entry trong cache đó |
| `expireAfterAccess` | Hết hạn sau khoảng thời gian không được truy cập | Không; entry nóng có thể tồn tại lâu nếu liên tục được đọc |

Nếu freshness contract nói “bản cache không cũ hơn 5 phút”, `expireAfterWrite` phù hợp hơn `expireAfterAccess`. TTL vẫn không thay thế việc chọn nguồn đọc có consistency đúng.

### 4.1. Invalidate sau khi commit

Khi cập nhật catalog:

1. Ghi dữ liệu vào database.
2. Chờ transaction commit thành công.
3. Invalidate key tương ứng.
4. Lần đọc kế tiếp lấy dữ liệu mới từ source.

Không invalidate trước commit: một request đồng thời có thể miss cache, đọc row cũ trước commit và nạp row cũ trở lại cache.

Với một process, có thể gọi `invalidate(key)` sau khi transaction thành công. Với nhiều instance, cache Caffeine là local cho từng process; cần phát sự kiện invalidation tới mọi node. Transactional outbox giúp ghi event cùng transaction dữ liệu, sau đó worker phát event để các node invalidate. TTL là lớp giới hạn tuổi dự phòng nếu event đến trễ.

Có thể có race giữa một cache miss đang đọc source và một invalidation vừa chạy. Nếu freshness nghiêm ngặt, cần version/generation trong key hoặc kiểm tra version khi nạp; không chỉ dựa vào một lệnh invalidate. Với dữ liệu cho phép bounded staleness, TTL ngắn cộng invalidation thường là lựa chọn đơn giản hơn.

### 4.2. Negative caching

Ví dụ trên không cache kết quả `Optional.empty()`: loader trả `null`, Caffeine không lưu entry. Điều này tránh việc một khóa học vừa được tạo vẫn bị ẩn đến hết TTL của cache miss.

Nếu truy vấn không tồn tại rất tốn kém và muốn negative-cache, hãy dùng entry biểu diễn rõ `Found`/`NotFound` với TTL ngắn hơn, rồi invalidate khi tạo mới. Không dùng cùng TTL dài cho dữ liệu không tồn tại nếu nó có thể xuất hiện ngay sau đó.

## 5. Cache key phải chứa mọi chiều ảnh hưởng đến kết quả

Key chỉ gồm `courseId` có thể gây rò dữ liệu hoặc trả nhầm nội dung nếu kết quả còn phụ thuộc tenant, locale, phiên bản nội dung hoặc quyền truy cập.

Ví dụ `CourseKey` đã bao gồm `tenantId`, `courseId`, `locale`. Nếu kết quả phụ thuộc role/entitlement, có hai hướng:

- Cache dữ liệu catalog không nhạy cảm trước, rồi áp dụng authorization ở application cho từng request.
- Nếu thật sự cache kết quả đã lọc quyền, key phải bao gồm authorization scope/version thích hợp và invalidation khi quyền đổi.

Không đưa access token hoặc secret vào cache key. Tránh cache response cá nhân hóa trong shared cache nếu không có partitioning và policy rõ ràng.

## 6. Không dùng cache làm nguồn quyết định cho dữ liệu nhạy freshness

Ví dụ số chỗ còn lại có thể được cache để hiển thị một con số gần đúng. Nhưng lệnh đăng ký phải xác nhận sức chứa trong thao tác ghi có tính nguyên tử.

Một mẫu SQL minh họa:

```sql
BEGIN;

UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE tenant_id = :tenant_id
  AND id = :course_id
  AND enrolled_count < capacity;

-- Chỉ khi UPDATE ảnh hưởng đúng một row:
-- INSERT enrollment trong cùng transaction.
-- Nếu không có row nào được cập nhật: trả kết quả COURSE_FULL.

COMMIT;
```

Cần xử lý rollback nếu insert enrollment thất bại và có unique/idempotency constraint để request lặp không tăng bộ đếm hai lần. Đây là trách nhiệm của persistence adapter/transaction boundary. Cached count có thể phục vụ giao diện, nhưng không quyết định quyền giữ chỗ.

Tương tự, quyết định cấp quyền hoặc xác nhận thanh toán phải dựa trên nguồn có thẩm quyền. Nếu nghiệp vụ cho phép cache ngắn, phải nói rõ cache chỉ phục vụ hiển thị; bước command cuối cùng vẫn xác minh lại.

## 7. Kiểm thử cache: hit, expiry, tenant isolation và invalidation

Dùng `Ticker` giả để kiểm thử thời gian mà không `sleep`. Ví dụ dùng JUnit 5 và Caffeine.

```java
package com.acme.learning.catalog.adapter.out.cache;

import com.acme.learning.catalog.application.port.out.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CachingCourseCatalogTest {
    private Cache<CourseKey, CourseSummary> newCache(AtomicLong nanos) {
        return Caffeine.newBuilder()
            .expireAfterWrite(Duration.ofMinutes(5))
            .ticker(nanos::get)
            .build();
    }

    @Test
    void cacheHitAvoidsSecondSourceReadAndEntryExpires() {
        var nanos = new AtomicLong();
        var sourceReads = new AtomicInteger();

        CourseCatalogReader source = key -> {
            sourceReads.incrementAndGet();
            return Optional.of(
                new CourseSummary(key.courseId(), "Clean Architecture", 1)
            );
        };

        var reader = new CachingCourseCatalog(source, newCache(nanos));
        var key = new CourseKey("tenant-a", "course-1", "vi");

        reader.findSummary(key);
        reader.findSummary(key);
        assertEquals(1, sourceReads.get());

        nanos.addAndGet(Duration.ofMinutes(6).toNanos());
        reader.findSummary(key);
        assertEquals(2, sourceReads.get());
    }

    @Test
    void cacheKeySeparatesTenants() {
        var nanos = new AtomicLong();
        var sourceReads = new AtomicInteger();

        CourseCatalogReader source = key -> {
            sourceReads.incrementAndGet();
            return Optional.of(
                new CourseSummary(
                    key.courseId(),
                    "Title for " + key.tenantId(),
                    1
                )
            );
        };

        var reader = new CachingCourseCatalog(source, newCache(nanos));
        var tenantA = new CourseKey("tenant-a", "course-1", "vi");
        var tenantB = new CourseKey("tenant-b", "course-1", "vi");

        assertEquals(
            "Title for tenant-a",
            reader.findSummary(tenantA).orElseThrow().title()
        );
        assertEquals(
            "Title for tenant-b",
            reader.findSummary(tenantB).orElseThrow().title()
        );
        assertEquals(2, sourceReads.get());
    }

    @Test
    void invalidationMakesNextReadLoadUpdatedValue() {
        var nanos = new AtomicLong();
        var title = new java.util.concurrent.atomic.AtomicReference<>("Old title");

        CourseCatalogReader source = key -> Optional.of(
            new CourseSummary(key.courseId(), title.get(), 2)
        );

        var cache = newCache(nanos);
        var reader = new CachingCourseCatalog(source, cache);
        var key = new CourseKey("tenant-a", "course-1", "vi");

        assertEquals("Old title", reader.findSummary(key).orElseThrow().title());

        title.set("New title");
        reader.invalidate(key);

        assertEquals("New title", reader.findSummary(key).orElseThrow().title());
    }

    @Test
    void missingEntryIsNotCached() {
        var nanos = new AtomicLong();
        var sourceReads = new AtomicInteger();

        CourseCatalogReader source = key -> {
            if (sourceReads.incrementAndGet() == 1) return Optional.empty();
            return Optional.of(new CourseSummary(key.courseId(), "Created", 1));
        };

        var reader = new CachingCourseCatalog(source, newCache(nanos));
        var key = new CourseKey("tenant-a", "new-course", "vi");

        assertTrue(reader.findSummary(key).isEmpty());
        assertEquals(
            "Created",
            reader.findSummary(key).orElseThrow().title()
        );
        assertEquals(2, sourceReads.get());
    }
}
```

Các test xác minh cache hit, hết hạn theo `expireAfterWrite`, cách ly tenant, invalidation và hành vi không cache miss. Chúng không chứng minh transaction/outbox phân phối invalidation giữa nhiều node; phần đó cần integration test với database và message broker thực tế.

## 8. Đo hiệu năng cùng độ mới

Theo dõi cả hai nhóm chỉ số:

| Hiệu năng | Độ mới / độ tin cậy |
| --- | --- |
| Hit rate, miss rate | Tuổi entry khi được đọc |
| Latency p50/p95/p99 | Số lần đọc stale sau update |
| Số lần gọi database/provider | Độ trễ phát và xử lý invalidation |
| Cache size, eviction | Tỷ lệ lỗi refresh/load |
| CPU và memory | Số request phải bypass cache |

Hit rate cao không chứng minh cache đúng. Một cache có thể rất nhanh nhưng liên tục trả dữ liệu cũ. Ngược lại, TTL quá ngắn có thể giữ freshness nhưng tạo tải nguồn lớn và không đem lại lợi ích hiệu năng.

Đo ở workload thực tế, đặt giới hạn memory, quan sát eviction và có fallback khi cache lỗi. Với cache chỉ là tối ưu, lỗi cache thường nên chuyển sang đọc source nếu source còn khả dụng; không biến cache outage thành kết quả nghiệp vụ sai.

## 9. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chọn TTL theo cảm tính | Dữ liệu cũ vượt mức nghiệp vụ chấp nhận | Định nghĩa freshness contract trước |
| Dùng `expireAfterAccess` để giới hạn tuổi | Entry nóng có thể cũ rất lâu | Dùng `expireAfterWrite` khi cần max age |
| Chỉ TTL, không invalidation | Người dùng vừa ghi vẫn thấy bản cũ | Invalidate sau commit |
| Invalidate trước commit | Cache miss có thể nạp lại row cũ | Invalidate sau commit |
| Cache cả quyết định authorization | Quyền vừa thu hồi vẫn được cấp | Đọc nguồn có thẩm quyền/version hóa |
| Key thiếu tenant/locale | Trả nhầm dữ liệu giữa phạm vi | Bao gồm mọi chiều ảnh hưởng kết quả |
| Cache miss lâu như cache hit | Bản ghi vừa tạo vẫn bị ẩn | Không cache miss hoặc dùng negative TTL ngắn |
| Dùng cached count để giữ chỗ | Vượt capacity khi request đồng thời | Atomic update/transaction |
| Cho rằng local invalidation cập nhật mọi node | Node khác tiếp tục trả bản cũ | Outbox/event fanout hoặc cache phân tán |
| Chỉ đo hit rate | Không thấy freshness bị vi phạm | Đo tuổi dữ liệu và stale-read sau update |

## 10. Quy trình áp dụng

1. Ghi rõ dữ liệu nào được cache và use case nào cần đọc.
2. Xác định max staleness, read-your-writes và source of truth.
3. Đặt port đọc ở application; triển khai cache decorator ở adapter.
4. Thiết kế key gồm tenant, locale và mọi dimension ảnh hưởng kết quả.
5. Chọn `expireAfterWrite`, giới hạn size và policy negative caching.
6. Invalidate sau commit; dùng outbox/event khi có nhiều instance.
7. Bypass cache hoặc xác minh lại trong transaction với quyết định quan trọng.
8. Test hit/miss/expiry/invalidation/tenant isolation.
9. Theo dõi latency cùng stale-read và invalidation lag.

**Kết luận:** Cache tối ưu đường đọc; freshness contract xác định dữ liệu cũ đến mức nào vẫn có thể chấp nhận. Đặt cache trong adapter giúp application giữ nguyên policy và không phụ thuộc thư viện. Dùng TTL cùng invalidation cho dữ liệu bounded-staleness; dùng nguồn có thẩm quyền và transaction cho quyết định cần dữ liệu mới. Đừng đánh đổi tính đúng đắn nghiệp vụ để lấy hit rate cao.
