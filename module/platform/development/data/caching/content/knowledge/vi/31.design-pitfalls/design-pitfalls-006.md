# Cache trực tiếp đối tượng có thể thay đổi hoặc thực thể ORM

> **Học phần:** DATA_CACHING · **Chương:** Lỗi thiết kế

Một service Spring Boot dùng Caffeine để cache `CourseView`. Controller nhận object từ cache, thêm nhãn “đã xem” vào một danh sách trong object rồi trả response. Request tiếp theo đọc cùng cache key và thấy nhãn của người dùng trước. Một nhánh code khác cache thẳng JPA `Course` entity; khi Redis serializer duyệt object graph, Hibernate lazy proxy khởi tạo quan hệ, tạo thêm hàng chục SQL queries. Một request đã đóng transaction nhưng vẫn giữ entity proxy nên gặp `LazyInitializationException`. Khi writer cập nhật course, cache còn một object đã bị mutate trong memory và không còn phản ánh snapshot database.

Các lỗi này có chung một nguyên nhân: **cache đang giữ một object graph có vòng đời và trạng thái thay đổi**, trong khi ứng dụng coi nó như một value bất biến. Cache không tự copy object, không tự tách entity khỏi persistence context, không tự bảo vệ nested collections và không tự biết một mutation nào cần invalidation.

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và áp dụng Caffeine, Redis, Spring Cache. Bài này tập trung vào lỗi **cache trực tiếp mutable objects hoặc ORM entities**, cách chúng làm sai dữ liệu, tạo truy vấn ngoài dự kiến, gây race conditions và làm hỏng consistency; đồng thời hướng dẫn thay bằng immutable snapshots/DTO projections có contract rõ ràng.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích aliasing: nhiều callers cùng giữ một reference đến object được cache.
2. Phân biệt mutable object, shallow immutable, deep immutable và immutable snapshot.
3. Nhận diện rủi ro khi cache entity ở trạng thái transient, managed, detached hoặc removed.
4. Hiểu persistence context, dirty checking, lazy proxy, lazy collection và vòng đời transaction của JPA/Hibernate.
5. Giải thích vì sao serialization có thể kích hoạt lazy loading, N+1 queries hoặc vòng tham chiếu.
6. Thiết kế DTO projection có scope tenant, locale, projection và source revision.
7. Dùng Caffeine L1 và Redis L2 mà không chia sẻ mutable state ngoài ý muốn.
8. Sắp xếp cache put/evict theo transaction commit, rollback và outbox event.
9. Viết test phát hiện mutation leakage, stale snapshots, lazy-loading và query-count regressions.
10. Xây checklist review và phương án migration khỏi entity/mutable object cache.

## 2. Vấn đề cốt lõi: cache thường lưu reference, không tự tạo bản sao

Với cache in-memory như Caffeine, value được lưu là **reference tới object**. Khi một caller lấy value, cache thường trả cùng reference đó; nếu caller sửa object, các callers khác có thể nhìn thấy thay đổi.

~~~java
Cache<Long, CourseView> cache = Caffeine.newBuilder().build();

CourseView cached = new CourseView(
    735L, "Redis cơ bản", new ArrayList<>());
cache.put(735L, cached);

CourseView fromCache = cache.getIfPresent(735L);
fromCache.tags().add("seen-by-user-17");

CourseView nextRequest = cache.getIfPresent(735L);
// nextRequest có thể nhìn thấy tag vừa được thêm.
~~~

Đoạn code minh họa; giả sử `CourseView.tags()` trả về một mutable list. Cache map có thể thread-safe, nhưng **object nằm trong map không tự trở thành thread-safe**.

### 2.1. Aliasing

~~~mermaid
flowchart TD
    C["Caffeine cache entry K"] --> O["CourseView object"]
    R1["Request A"] --> O
    R2["Request B"] --> O
    R3["Background task"] --> O
    R1 --> M["Mutate tags / status / price"]
    M --> O
    O --> R2
    O --> R3
~~~

Ba callers có thể đang đọc/ghi cùng object. Request A thêm tag, request B đọc tag đó; background task thay status trong lúc response C đang serialize. Dữ liệu được chia sẻ ngoài ý muốn và không có transaction boundary bảo vệ.

### 2.2. Map thread-safe không làm value thread-safe

`ConcurrentHashMap` bảo vệ các thao tác trên map; Caffeine cũng bảo vệ cấu trúc cache của nó. Điều đó không tự khóa `ArrayList`, `HashMap`, `Date`, mutable nested DTO hoặc Hibernate proxy bên trong value. Một object có thể bị sửa đồng thời, tạo:

- Lost updates: hai writers ghi đè thay đổi của nhau.
- Inconsistent snapshot: response đọc một số fields trước và một số fields sau mutation.
- `ConcurrentModificationException` khi duyệt collection bị sửa.
- Memory visibility/race bugs nếu object được publish hoặc mutate không có synchronization phù hợp.
- Cross-request data leakage khi một caller thêm dữ liệu riêng vào cached value.

### 2.3. Cache eviction không thu hồi reference đã phát ra

Nếu cache entry bị evict, callers đã lấy object vẫn giữ reference. Một background task có thể tiếp tục mutate object đó; một request khác có thể còn giữ reference sau invalidation. Vì vậy **evict key không đồng nghĩa mọi bản sao object trong ứng dụng đã biến mất**.

## 3. Mutable object gây lỗi gì?

| Loại mutation | Hậu quả có thể xảy ra | Ví dụ |
| --- | --- | --- |
| Sửa scalar field | Caller sau thấy giá trị không có trong DB | `course.setTitle("draft")` |
| Thêm/xóa list item | Cache value thay đổi ngoài business transaction | `tags.add(...)` |
| Sửa nested map | Hai request thay đổi cùng metadata | `settings.put(...)` |
| Sửa date object | Hard-to-debug stale time | `Date.setTime(...)` |
| Thay collection sau khi cache | Snapshot không còn snapshot | `setTags(new ArrayList<>())` |
| Sửa entity association | ORM relationship khác persistence context | `course.getLessons().clear()` |
| Sửa DTO trong response mapper | Response tiếp theo bị ảnh hưởng | `view.setViewed(true)` |

### 3.1. Ví dụ lỗi cross-request

~~~java
@Cacheable(cacheNames = "courseDetails", key = "#courseId")
public CourseView getCourse(long courseId) {
    return repository.loadView(courseId);
}

public CourseView forCurrentUser(long courseId) {
    CourseView view = getCourse(courseId);
    view.setLastViewedBy(currentUserId());
    return view;
}
~~~

Nếu `getCourse` trả cùng mutable object reference từ Caffeine, `lastViewedBy` của user hiện tại có thể bị ghi vào cache dùng chung. Thậm chí key chỉ theo `courseId` còn thiếu tenant/user scope nếu representation là private.

**Sửa đúng:** cached value chỉ chứa dữ liệu dùng chung và bất biến; thông tin theo request/user được tạo trong response object riêng, không sửa cached snapshot.

### 3.2. Không mutate để “làm giàu response”

Một anti-pattern thường gặp:

~~~java
CourseView view = cache.getIfPresent(key);
view.setCanEdit(permissionService.canEdit(currentUser, view));
view.setHighlighted(true);
return view;
~~~

`canEdit` và `highlighted` phụ thuộc request/user/UI context, không nên nằm trong shared cached value. Hãy tạo response mới:

~~~java
CourseResponse response = new CourseResponse(
    view.id(),
    view.title(),
    permissionService.canEdit(currentUser, view),
    true
);
return response;
~~~

### 3.3. Collection unmodifiable không nhất thiết deep immutable

`Collections.unmodifiableList(list)` tạo wrapper ngăn sửa qua wrapper, nhưng code khác vẫn có thể giữ reference tới `list` gốc và mutate nó. `List.copyOf(list)` tạo list snapshot không thể sửa qua API list, nhưng **chỉ copy cấu trúc list**, không tự copy/đóng băng các elements mutable bên trong.

~~~java
List<TagView> tags = List.copyOf(sourceTags);
~~~

Nếu `TagView` mutable, caller vẫn có thể sửa từng tag. Deep immutability cần mọi object reachable từ cached root đều immutable hoặc được copy/encapsulate phù hợp.

## 4. Shallow immutability và deep immutability

Một Java `record` không cho gán lại component reference sau constructor, nhưng nested list/map/object vẫn có thể mutable.

~~~java
public record CourseSnapshot(
    long id,
    String title,
    List<TagView> tags
) {}

public class TagView {
    private String name;
    public void setName(String name) { this.name = name; }
}
~~~

`CourseSnapshot` là shallowly immutable: `title` và `id` không đổi, nhưng list hoặc `TagView` có thể thay đổi.

### 4.1. Immutable nested DTO

~~~java
public record TagView(String name, String color) {}

public record CourseSnapshot(
    long id,
    String title,
    List<TagView> tags,
    long sourceRevision
) {
    public CourseSnapshot {
        tags = List.copyOf(tags);
    }
}
~~~

Ở đây:

- `TagView` chỉ có immutable `String` components.
- Constructor copy list structure để không giữ list mutable từ caller.
- `CourseSnapshot` chỉ tham chiếu các values immutable.

Đây là ví dụ deep-immutable **cho object graph đơn giản này**. Nếu sau đó thêm `Map<String,Object>` hoặc một mutable nested class, cần đánh giá lại.

### 4.2. Defensive copy khi input/output

~~~java
public final class CourseSnapshot {
    private final long id;
    private final List<TagSnapshot> tags;

    public CourseSnapshot(long id, List<TagSnapshot> tags) {
        this.id = id;
        this.tags = List.copyOf(tags);
    }

    public List<TagSnapshot> tags() {
        return tags;
    }
}
~~~

Defensive copy ở constructor ngăn caller sửa list gốc sau khi tạo snapshot. Getter trả immutable list; elements cũng cần immutable. Không trả một mutable collection nội bộ rồi hy vọng callers sẽ không sửa.

### 4.3. Không dùng “copy constructor” nông cho nested graph

~~~java
CourseView copy = new CourseView(
    original.id(),
    original.title(),
    original.tags()  // cùng reference!
);
~~~

Đây chỉ là copy root object. Nếu `tags` mutable, hai object vẫn chia sẻ list. Deep copy cần copy từng nested mutable object hoặc chuyển chúng sang immutable value types.

### 4.4. Serialization không phải cơ chế deep-copy mặc định

Serialize rồi deserialize để tạo copy có thể:

- Gọi lazy getters và trigger database queries.
- Bỏ transient/computed fields hoặc thay đổi defaults.
- Không bảo toàn identity, comparator hoặc custom collection semantics.
- Gây lỗi với proxy, cycle, unsupported type hoặc schema mismatch.
- Tốn CPU/allocations trên hot path.

Hãy thiết kế immutable DTO rõ ràng; không dùng serialization round-trip như một cách chữa mutable object cache.

## 5. Vì sao JPA/Hibernate entity đặc biệt nguy hiểm khi cache trực tiếp?

JPA entity không chỉ là một object Java chứa fields. Nó tham gia vào **vòng đời persistence context**, dirty checking, lazy loading, relationship management, optimistic locking và transaction semantics.

### 5.1. Vòng đời entity

| State | Ý nghĩa | Rủi ro khi cache trực tiếp |
| --- | --- | --- |
| **Transient** | Chưa được persist/attach | ID có thể chưa có; object có thể tiếp tục mutate |
| **Managed** | Được một persistence context quản lý | Dirty checking/flush có thể ghi mutation không dự kiến |
| **Detached** | Đã rời persistence context | Thay đổi không tự được flush; lazy proxy có thể không load được |
| **Removed** | Đã đánh dấu xóa trong context | Cache có thể vẫn trả entity đã bị xóa |

Persistence context thường có identity map: trong một context, một row/entity identity tương ứng với một managed instance. Instance đó thuộc về **một unit of work/transaction boundary**; không phải value object bất biến để chia sẻ giữa request threads.

### 5.2. Cache managed entity có thể làm dirty checking ngoài ý muốn

~~~java
@Transactional
public Course loadAndCache(long id) {
    Course course = entityManager.find(Course.class, id);
    localCache.put(id, course); // anti-pattern
    return course;
}
~~~

Nếu caller hoặc một component khác sửa `course.setTitle(...)` khi entity còn managed trong cùng persistence context, Hibernate có thể ghi thay đổi khi flush/commit dù người gọi chỉ định “thêm dữ liệu vào response”. Nếu entity đã detached, mutation lại không được persist và có thể tạo cảm giác state đã đổi nhưng DB không đổi.

Không để object do cache trả về trở thành một phần của write workflow. Read model cache và aggregate dùng cho command/update cần tách rõ.

### 5.3. Transaction rollback có thể để lại cache value không hợp lệ

~~~text
T0 transaction begins
T1 load managed Course v42
T2 mutate title to "New title"
T3 put entity into Caffeine/Redis
T4 transaction rolls back
T5 another request reads cached "New title"
~~~

Cache đã công bố state **chưa commit**. DB quay về v42 nhưng cache vẫn có nội dung mới. Nguyên tắc: chỉ publish derived cache value từ trạng thái đã commit hoặc có protocol đảm bảo visibility/compensation phù hợp.

### 5.4. Transaction commit thành công nhưng invalidation thất bại

~~~text
T0 DB commit course revision43
T1 cache eviction attempted
T2 Redis timeout / event lost
T3 cache still serves revision42
~~~

Đây là một failure mode khác. `@CacheEvict` hoặc gọi `cache.evict()` không tự tạo transaction atomic giữa PostgreSQL và Redis. Với writes quan trọng, dùng transactional outbox hoặc cơ chế durable invalidation; đo lag và có source revision guard.

## 6. Lazy proxy và lazy collections

Hibernate có thể trả proxy cho `@ManyToOne(fetch = LAZY)` hoặc persistent collection cho `@OneToMany`. Object graph nhìn như đã có đầy đủ fields, nhưng một phần dữ liệu chỉ được load khi getter được gọi.

~~~java
@Entity
public class Course {
    @Id
    private Long id;

    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private Instructor instructor;

    @OneToMany(mappedBy = "course", fetch = FetchType.LAZY)
    private List<Lesson> lessons;
}
~~~

Đây là entity minh họa. Trạng thái fetch phụ thuộc mapping/query/provider; không giả định mọi association đều lazy hoặc eager.

### 6.1. LazyInitializationException

~~~text
1. Repository loads Course inside transaction.
2. Entity/proxy is stored in cache.
3. Transaction and EntityManager close.
4. Later request reads cached entity.
5. Serializer or mapper calls course.getLessons().
6. Proxy needs a closed persistence context -> failure.
~~~

`LazyInitializationException` thường xuất hiện khi proxy/collection cần initialize nhưng không còn session mở. Giữ EntityManager mở lâu hơn để “chữa” lỗi có thể kéo dài transaction, giữ connection và tạo thêm tải; đó không phải giải pháp cache tốt.

### 6.2. Serialization có thể kích hoạt N+1 queries

Giả sử một API trả danh sách 100 courses và serializer đọc `course.getInstructor().getName()` hoặc `course.getLessons().size()`. Nếu mỗi entity có lazy relationship, việc serialize có thể tạo một query phụ cho từng entity/association. Khi caching, quá trình serialize để ghi Redis có thể kích hoạt chính những queries này.

~~~text
GET courses -> 1 query
serialize 100 entities:
  instructor lazy load -> up to 100 queries
  lessons lazy load -> additional queries
~~~

Số query thực tế phụ thuộc fetch strategy, batching và persistence context; ví dụ cho thấy khả năng N+1. Hãy đo SQL statement count trong test, không chỉ đo thời gian method repository.

### 6.3. Eager loading không tự giải quyết object cache

Đổi mọi relationships sang `FetchType.EAGER` có thể tạo graph rất lớn, join nặng, Cartesian multiplication hoặc tải dữ liệu không cần thiết. Chọn fetch plan theo use case, map sang DTO projection rồi cache snapshot; đừng biến entity graph thành một object khổng lồ.

### 6.4. Bidirectional relationships và vòng tham chiếu

~~~text
Course -> lessons[]
Lesson -> course
Course -> lessons[]
...
~~~

Serializer có thể gặp cycle, stack overflow, duplicate traversal hoặc phải cấu hình object identity annotations. Việc thêm `@JsonIgnore` chỉ để serializer chạy không giải quyết vấn đề cache đang chứa persistence entity graph. DTO nên biểu diễn đúng projection cần thiết và tránh reference cycle.

### 6.5. `Hibernate.initialize()` không phải default fix

Có thể initialize một association trong transaction, nhưng nếu gọi cho từng entity trong list sẽ dễ tạo N+1 và tải dư dữ liệu. Dùng DTO query, `JOIN FETCH` có kiểm soát hoặc `@EntityGraph` phù hợp; với collection + pagination cần đặc biệt chú ý join duplication và cách provider thực thi.

## 7. Entity identity, equals/hashCode và cache keys

Entity thường có generated ID và các fields mutable. Nếu `equals()`/`hashCode()` dựa trên field có thể đổi, dùng entity làm key trong `HashMap`, Caffeine hoặc `Set` có thể làm object không tìm lại được sau mutation.

~~~java
@Entity
public class Course {
    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @Override
    public int hashCode() {
        return Objects.hash(title); // risky: title is mutable
    }
}
~~~

Đây là anti-pattern. Sau khi title đổi, hash code có thể đổi; collection/cache map có thể không tìm được entry ở bucket ban đầu. Dùng một **immutable key value** được tạo từ các dimensions cần thiết; không dùng entity object làm cache key.

### 7.1. Generated ID trước khi persist

Nếu equality dựa trên generated ID, hai transient entities có `id=null` có thể bị coi là bằng nhau nếu implementation sai. Khi persist, ID được gán làm equality/hash semantics đổi. Cần test entity equality theo contract của dự án; cache key nên độc lập với mutable entity lifecycle.

### 7.2. Composite identity

Một course ID có thể chỉ unique trong tenant. Key phải chứa tenant:

~~~text
course-detail:v5:tenant17:course735:projection-public
~~~

Không cache theo `courseId` đơn lẻ nếu nhiều tenants có thể có cùng ID hoặc cùng source result nhưng quyền/locale khác nhau.

### 7.3. Không dùng `toString()` làm key

Entity `toString()` có thể chứa fields mutable, lazy associations, PII hoặc recursive relationship; format cũng có thể thay đổi giữa builds. Dùng typed immutable key factory, canonicalization và schema version.

## 8. Không nhầm application cache với Hibernate second-level cache

Hibernate có các tầng cache khác nhau:

| Tầng | Nội dung | Vòng đời |
| --- | --- | --- |
| First-level cache | Managed entity identity trong persistence context | Theo `EntityManager`/Session |
| Second-level cache | Entity/collection state theo provider và cache region | Chia sẻ qua sessions theo cấu hình |
| Query cache | Kết quả/metadata của query theo provider | Phụ thuộc invalidation và query spaces |
| Application cache | DTO/projection hoặc value do ứng dụng định nghĩa | Theo Caffeine/Redis/Spring Cache policy |

Hibernate second-level cache không đơn giản là lưu cùng một Java entity instance rồi trả reference đó cho mọi thread. Provider có cơ chế lưu/khôi phục state và concurrency strategy riêng. Không đồng nhất nó với việc tự tay `cache.put(id, entity)` vào Caffeine.

### 8.1. Khi nào cân nhắc Hibernate L2?

Nếu mục tiêu là cache entity state theo Hibernate mapping và provider hỗ trợ, hãy cấu hình cache region, concurrency strategy, invalidation và version semantics theo tài liệu provider đang dùng. Kiểm thử multi-node và transaction behavior. Không bật cache cho mutable/high-write entities chỉ vì annotation `@Cache` có sẵn.

### 8.2. Khi nào application DTO cache phù hợp hơn?

- API cần một projection ổn định, nhỏ.
- Response có shape khác entity.
- Cần key theo locale/tenant/audience/query parameters.
- Cần cache public read models hoặc aggregate summaries.
- Muốn kiểm soát serializer, TTL, source revision và invalidation độc lập.

Hai loại cache có thể cùng tồn tại nhưng cần owner/region/metrics rõ; tránh hai tầng đều cache cùng entity state mà không biết invalidation path nào authoritative.

## 9. Thiết kế DTO projection trước khi cache

Thay vì cache `Course` entity, hãy query và tạo một **snapshot phục vụ use case**:

~~~java
public record CourseTagSnapshot(String name, String color) {}

public record CourseSnapshot(
    long tenantId,
    long id,
    String title,
    String status,
    List<CourseTagSnapshot> tags,
    long sourceRevision
) {
    public CourseSnapshot {
        tags = List.copyOf(tags);
    }
}
~~~

Các component và nested elements đều immutable; constructor sao chép cấu trúc list. Snapshot không chứa `EntityManager`, Hibernate proxy hoặc association ngược trở lại entity.

### 9.1. DTO constructor projection

Với projection scalar đơn giản:

~~~java
public record CourseSummary(
    long tenantId,
    long id,
    String title,
    String status,
    long sourceRevision
) {}

public interface CourseRepository extends JpaRepository<Course, Long> {
    @Query("""
        select new com.example.cache.CourseSummary(
            c.tenantId,
            c.id,
            c.title,
            c.status,
            c.sourceRevision
        )
        from Course c
        where c.tenantId = :tenantId
          and c.id = :courseId
        """)
    Optional<CourseSummary> findSummary(
        long tenantId, long courseId);
}
~~~

Package/class name trong constructor expression phải khớp ứng dụng thật; đây là ví dụ Spring Data JPA. Query chỉ lấy các fields cần cho projection, không tạo full entity graph rồi serialize.

### 9.2. Projection có nested collection

Nếu response cần tags/lessons:

1. Query course summary theo tenant/course.
2. Query collection liên quan theo batch `IN (:courseIds)` hoặc fetch plan phù hợp.
3. Map thành immutable nested snapshots trong transaction/read boundary.
4. Cache snapshot đã hoàn chỉnh.

Không chạy một query cho từng course trong loop nếu có thể batch. Với `JOIN FETCH` collection và pagination, kiểm tra duplicate rows, page semantics và query plan; một query “ít hơn” không phải lúc nào cũng rẻ hơn.

### 9.3. Dùng EntityGraph khi cần map entity trong transaction

~~~java
public interface CourseRepository extends JpaRepository<Course, Long> {
    @EntityGraph(attributePaths = {"instructor"})
    Optional<Course> findByTenantIdAndId(
        long tenantId, long id);
}

@Service
public class CourseSnapshotLoader {
    private final CourseRepository repository;

    @Transactional(readOnly = true)
    public CourseSnapshot load(long tenantId, long id) {
        Course entity = repository
            .findByTenantIdAndId(tenantId, id)
            .orElseThrow();

        List<CourseTagSnapshot> tags = entity.getTags().stream()
            .map(tag -> new CourseTagSnapshot(
                tag.getName(), tag.getColor()))
            .toList();

        return new CourseSnapshot(
            tenantId,
            entity.getId(),
            entity.getTitle(),
            entity.getStatus(),
            tags,
            entity.getSourceRevision()
        );
    }
}
~~~

Đây là ví dụ map entity sang DTO **bên trong transaction**. `@EntityGraph` chỉ khai báo fetch plan cho `instructor`; nếu `tags` chưa được fetch thì việc duyệt có thể chạy thêm query trong transaction. Hãy kiểm tra SQL count và cân nhắc DTO query/batch fetch thay vì mở rộng graph vô hạn.

### 9.4. Ranh giới transaction là nơi kết thúc entity lifecycle

Cache value nên được tạo từ một snapshot đã đọc đầy đủ và validate trong transaction/read boundary; sau đó cache **DTO**, không giữ managed entity. Nếu mapping cần lazy data, tải đúng projection trong transaction, không mang proxy ra ngoài rồi để serializer tự quyết định.

### 9.5. DTO cũng cần scope/version

`CourseSnapshot` có `tenantId`, `sourceRevision`, projection và locale nếu representation phụ thuộc chúng. Nếu locale không nằm trong record hoặc key mà title đã localized, cache có thể trả sai ngôn ngữ. Nếu snapshot là public projection, không đưa private fields vào rồi chỉ trông chờ UI ẩn chúng.

## 10. Caffeine L1: cache immutable snapshot

~~~java
Cache<CourseCacheKey, CourseSnapshot> l1 =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build();
~~~

Vì Caffeine trả cùng object reference cho nhiều callers, immutable snapshot giúp callers đọc an toàn mà không mutate shared state. `recordStats()` chỉ đo cache statistics; nó không làm object immutable hoặc thread-safe.

### 10.1. Nếu bắt buộc phải trả mutable response

Giữ cache snapshot immutable rồi tạo response object riêng:

~~~java
public CourseResponse toResponse(
        CourseSnapshot snapshot,
        UserContext user) {
    return new CourseResponse(
        snapshot.id(),
        snapshot.title(),
        permissionService.canEdit(user, snapshot),
        new ArrayList<>(snapshot.tags())
    );
}
~~~

`CourseResponse` có thể mutable nếu framework cần, nhưng nó thuộc request và không được ghi ngược vào cache. Nếu elements bên trong response cũng mutable, copy/construct chúng theo yêu cầu isolation.

### 10.2. Không cache collection rồi trả mutable view

~~~java
List<CourseSnapshot> cached = cache.getIfPresent(key);
return cached; // risky if the list itself can be modified
~~~

Cache `List.copyOf(...)` hoặc immutable wrapper với elements immutable. Đừng chỉ bọc `Collections.unmodifiableList` quanh một list mutable vẫn còn reference ở nơi khác.

### 10.3. Immutable object vẫn có thể quá lớn

Immutable không có nghĩa là miễn phí. Một snapshot chứa 10.000 lessons và full instructor metadata có thể tăng heap, serialization time và Redis bandwidth. Chọn projection nhỏ theo API, giới hạn collection/pagination, dùng `maximumWeight` khi cần và đo payload distribution.

## 11. Redis L2: serialize DTO, không serialize entity graph

Redis lưu bytes, không lưu Java object reference giữa JVMs. Điều này giảm aliasing trực tiếp giữa processes, nhưng **không tự làm dữ liệu immutable**: mỗi lần deserialize có thể tạo một mutable object mới; một request vẫn có thể mutate object trong Caffeine L1 hoặc trong response path.

~~~java
RedisCacheConfiguration courseConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .computePrefixWith(name -> "app:" + name + "::")
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(courseSnapshotSerializer));
~~~

Đây là cấu hình minh họa Spring Data Redis; `courseSnapshotSerializer` phải được khai báo với schema/version rõ. Cache name/prefix phải được kiểm tra trên physical Redis key.

### 11.1. Vì sao serialize entity nguy hiểm?

- Serializer gọi getters để duyệt fields, có thể initialize lazy proxy.
- Bidirectional associations tạo cycle hoặc payload phình to.
- Hibernate proxy/interceptor chứa trạng thái phụ thuộc session/provider.
- Entity chứa fields không dành cho API (internal flags, audit data, private attributes).
- Class/package/field changes giữa builds làm deserialization fail hoặc đổi semantics.
- Một object có thể có state dirty chưa commit.

### 11.2. Value envelope

~~~json
{
  "formatVersion": 1,
  "projectionSchema": "CoursePublicV5",
  "sourceRevision": 43,
  "generation": 8,
  "loadedAt": "2026-12-05T04:00:00Z",
  "hardExpiresAt": "2026-12-05T04:02:00Z",
  "value": {
    "tenantId": 17,
    "id": 735,
    "title": "Redis cơ bản",
    "status": "PUBLISHED"
  }
}
~~~

Payload minh họa. `formatVersion` khác `projectionSchema` và `sourceRevision`; reader cần validate tenant/projection/revision/hard age trước khi phục vụ. Không reset `loadedAt`/`hardExpiresAt` khi copy Redis value sang Caffeine.

### 11.3. Mỗi GET Redis không phải một deep-copy policy

Redis GET + deserialize thường tạo một object mới ở client; tuy nhiên nếu adapter memoize hoặc trả lại một reference từ local near-cache, aliasing vẫn có thể xuất hiện. Thiết kế contract dựa trên immutable value thay vì giả định serializer luôn copy theo một cách.

## 12. Spring Cache: cache DTO method, không cache repository entity

Anti-pattern:

~~~java
@Cacheable(cacheNames = "courseEntities", key = "#id")
public Course findCourse(long id) {
    return repository.findById(id).orElseThrow();
}
~~~

Thiết kế phù hợp hơn:

~~~java
@Cacheable(
    cacheNames = "coursePublicSnapshotsV5",
    key = "@courseKeyFactory.key(#tenantId, #courseId, #locale)"
)
public CourseSnapshot getPublicSnapshot(
        long tenantId, long courseId, String locale) {
    return snapshotLoader.load(tenantId, courseId, locale);
}
~~~

`CourseSnapshot` là immutable projection; key factory chứa đủ tenant/course/locale/projection/generation. Trong ví dụ, `publicKey(...)` đại diện cho key factory tự lấy current generation hoặc nhận generation từ caller. Service phải gọi qua Spring proxy để caching advice chạy. Không đưa authorization check chỉ chạy bên trong cached method nếu cache hit có thể bỏ qua method; authorization cần ở boundary luôn thực thi.

### 12.1. `sync=true` không sửa được mutable value

`@Cacheable(sync=true)` có thể yêu cầu provider đồng bộ loader cho cùng key, tùy provider. Nó không copy value, không deep-freeze DTO và không giải quyết dirty checking. Single-flight giảm duplicate loads; immutable snapshot giải quyết shared-state mutation. Hai vấn đề khác nhau.

### 12.2. `@CachePut` với entity vẫn có rủi ro

`@CachePut` luôn chạy method rồi đưa result vào cache; nếu result là managed entity, cache vẫn nhận object graph gắn với transaction lifecycle. Đổi annotation không giải quyết vấn đề. Map sang immutable DTO sau khi có dữ liệu đúng semantics và publish theo transaction-safe policy.

## 13. Transaction, cache put và invalidation

Cache update/eviction và DB commit không tự atomic với nhau. Thứ tự advice/interceptor của `@Transactional` và Spring Cache có thể ảnh hưởng thời điểm cache operation; đừng giả định `@CacheEvict` luôn chạy sau DB commit nếu chưa kiểm tra cấu hình thực tế.

### 13.1. Không publish uncommitted snapshot

~~~text
DB transaction begins
  load entity
  mutate entity
  cache PUT DTO before commit   <- unsafe
DB transaction rolls back
cache still contains candidate
~~~

Nếu cần cache write từ một mutation, hãy xác định dữ liệu đã commit và version hiện hành. Một cách phổ biến là phát event sau commit; với yêu cầu bền vững khi process crash, dùng transactional outbox.

### 13.2. Outbox pattern

~~~sql
BEGIN;

UPDATE course
SET title = :title,
    source_revision = source_revision + 1
WHERE tenant_id = :tenant_id
  AND id = :course_id;

INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'CourseChanged', :course_id, :payload);

COMMIT;
~~~

Consumer sau đó advance generation/evict đúng cache family và thông báo các L1 instances. Outbox bảo đảm ý định invalidation được commit cùng domain update; nó không đảm bảo mọi cache được cập nhật tức thời. Theo dõi lag và dùng revision fence khi đọc/publish.

### 13.3. Evict hay update value?

| Cách | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Evict key | Value dễ rebuild, write rate thấp | Cold miss/stampede |
| Bump generation | Nhiều variants phụ thuộc cùng group | Old keys còn chiếm memory |
| Put new immutable snapshot | Có snapshot/version mới tin cậy | Write ordering và partial failure |
| TTL only | Staleness được phép trong hard budget | Không phản ánh update ngay |

Nếu update snapshot, tạo value mới thay vì mutate object đang nằm trong cache. Publish theo source revision/generation để loader cũ không ghi đè.

### 13.4. Không sửa object tại chỗ sau khi cache

~~~java
CourseSnapshot current = cache.getIfPresent(key);
current.tags().add(newTag); // impossible for a well-designed immutable DTO
~~~

Nếu cần thay đổi, tạo snapshot mới từ nguồn authoritative hoặc từ state đã validate, tăng revision/generation và publish có điều kiện. Không biến cache thành nơi chỉnh sửa domain state.

## 14. Kiểm thử mutation leakage với Caffeine

### 14.1. Test phơi bày shared reference

~~~java
@Test
void mutableValueIsSharedAcrossCacheReaders() {
    Cache<Long, MutableCourseView> cache =
        Caffeine.newBuilder().build();
    MutableCourseView original =
        new MutableCourseView(735L, new ArrayList<>());
    cache.put(735L, original);

    MutableCourseView first = cache.getIfPresent(735L);
    MutableCourseView second = cache.getIfPresent(735L);

    assertSame(first, second);
    first.tags().add("added-by-request-a");

    assertTrue(second.tags().contains("added-by-request-a"));
}
~~~

Đây là **regression demonstration** cho cache in-memory trả cùng reference. `MutableCourseView` là class giả định có `List<String> tags`. Test này không phải behavior mong muốn; nó chứng minh vì sao không được để callers mutate cached value.

### 14.2. Test immutable snapshot

~~~java
@Test
void immutableSnapshotCannotBeChangedThroughCaller() {
    List<TagView> sourceTags =
        new ArrayList<>(List.of(new TagView("java", "blue")));
    CourseSnapshot snapshot =
        new CourseSnapshot(17, 735, "Redis cơ bản",
            "PUBLISHED", sourceTags, 43);

    sourceTags.add(new TagView("injected", "red"));

    assertEquals(1, snapshot.tags().size());
    assertThrows(
        UnsupportedOperationException.class,
        () -> snapshot.tags().add(new TagView("bad", "red"))
    );
}
~~~

Giả định `CourseSnapshot` và immutable `TagView` từ phần trước. Test này xác minh list structure được copy và không sửa được qua accessor. Nếu `TagView` mutable, test cần thêm case sửa element; `List.copyOf` không tự deep-copy elements.

### 14.3. Test nested object

~~~java
@Test
void cachedNestedElementsMustAlsoBeImmutable() {
    TagView tag = new TagView("java", "blue");
    CourseSnapshot snapshot = snapshotWith(tag);

    // TagView là record với String components, không có setter.
    assertEquals("blue", snapshot.tags().getFirst().color());
}
~~~

Ví dụ dùng `List.getFirst()` trong Java 21; với Java thấp hơn dùng `get(0)`. Mục tiêu là kiểm tra mọi nested component đều immutable, không chỉ root record.

### 14.4. Test response isolation

Tạo response riêng từ snapshot cho hai users có permission khác nhau. Assert:

- Cached snapshot không có field `canEdit` phụ thuộc user.
- Response A có `canEdit=true`, response B có `false`.
- Mutation trong response A không thay đổi snapshot hoặc response B.

Không dùng cache key theo course ID để chia sẻ một object chứa per-user flags.

## 15. Kiểm thử JPA/Hibernate lifecycle

### 15.1. Test detached lazy proxy

Một integration test với Hibernate có thể dàn dựng:

~~~java
Course detached;
try (EntityManager em = entityManagerFactory.createEntityManager()) {
    em.getTransaction().begin();
    detached = em.find(Course.class, 735L);
    em.getTransaction().commit();
}

assertThrows(
    LazyInitializationException.class,
    () -> detached.getLessons().size()
);
~~~

Đây là pseudocode integration test; behavior phụ thuộc association có thật sự lazy, chưa được initialize và persistence context đã đóng. Không dựa vào test này để kết luận mọi entity luôn ném exception; mục tiêu là chứng minh **không được phụ thuộc lazy proxy khi object đã rời session**.

### 15.2. Test DTO projection không lazy-load ngoài ý muốn

Với query projection:

~~~text
1. Enable SQL statement counter/statistics trong test.
2. Call repository.findSummary(tenant, course).
3. Map/serialize CourseSummary.
4. Assert query count đúng dự kiến.
5. Assert không phát thêm SELECT khi serialize DTO.
~~~

Nếu projection có collection, ghi rõ số query mong muốn (ví dụ một summary query + một batched tags query). Đừng assert cứng một query nếu fetch plan thực tế cần hai; hãy assert **không có N+1 tăng theo số entities**.

### 15.3. Test serialization không initialize entity associations

Trong integration test:

- Ghi nhận SQL count trước serialization.
- Serialize DTO projection.
- Ghi nhận SQL count sau serialization.
- Assert serialization không trigger thêm queries.

Không serialize entity làm tiêu chuẩn cho API cache; test DTO path mà ứng dụng định dùng.

### 15.4. Test dirty checking không bị cache mutation điều khiển

~~~text
1. Load managed entity in transaction.
2. Map to immutable CourseSnapshot.
3. Cache snapshot.
4. Caller builds a separate response and mutates response fields.
5. Commit read transaction.
6. Reload entity from a new persistence context.
7. Assert DB title/status/sourceRevision unchanged.
~~~

Test này chứng minh response mapping không làm mutate managed entity. Nếu command/update flow hợp lệ cần đổi entity, hãy kiểm tra thay đổi được thực hiện qua domain service/transaction riêng.

## 16. Kiểm thử transaction và invalidation

### 16.1. Rollback không được để lại uncommitted cache value

~~~text
Arrange: current DB/cache revision=42.
Act:
  transaction loads entity
  candidate DTO revision43 is built
  transaction is forced to rollback
Assert:
  cache does not serve revision43
  source remains revision42
  no invalidation event is reported as committed
~~~

Nếu cache PUT diễn ra trước commit, test này sẽ phát hiện value không tồn tại trong DB nhưng đã được publish.

### 16.2. Commit rồi invalidation event bị chậm

~~~text
1. Cache holds immutable snapshot v42.
2. DB transaction commits v43 + outbox event.
3. Pause outbox consumer.
4. Reader requests minRevision43.
5. Reader must not serve v42 as a valid v43 response.
6. Resume consumer; generation advances and cache refreshes.
~~~

Nếu business cho phép stale-while-revalidate, test phải dùng một hard-age/freshness policy được phê duyệt; không tự coi v42 là fresh chỉ vì TTL vật lý chưa hết.

### 16.3. Stale loader publish race

~~~text
Loader A reads entity revision42 and maps immutable DTO.
Writer commits revision43 and advances generation.
Loader A resumes and attempts cache PUT.
Expected: conditional publish rejects A's stale candidate.
~~~

Immutable snapshot ngăn mutation sau khi map, nhưng **không tự bảo đảm snapshot mới nhất**. Version fencing vẫn cần thiết.

### 16.4. Test outbox duplicate/out-of-order

Event rev44 có thể đến trước rev43; consumer phải không làm generation lùi. Event duplicate không được tạo invalidation storm vô hạn. Đo `sourceRevision`, `generation`, `invalidationLag` và `stalePublishRejected`.

## 17. Kiểm thử Redis serializer và cache value

| Test | Mục tiêu |
| --- | --- |
| DTO round-trip | Decode đúng semantic fields/version |
| Unknown format | Reject typed, không default thành empty object |
| Missing required field | Validation fail có kiểm soát |
| Null vs absent | Giữ đúng semantics |
| Nested collections | Immutable sau deserialize/mapping |
| Payload too large | Bounded decode/size policy |
| Non-ASCII text | UTF-8/escaping đúng |
| Entity proxy accidentally supplied | Test fail sớm hoặc adapter reject |
| Serializer upgrade | Golden bytes compatibility |
| TTL envelope | Redis TTL không vượt hard deadline |

Redis GET/deserialization thường tạo object mới, nhưng DTO sau deserialize vẫn có thể mutable. Sau khi đặt vào Caffeine, object reference có thể được chia sẻ trong JVM. Vì vậy contract immutable phải áp dụng ở **cả hai tiers**.

### 17.1. Không chỉ test JSON parse

Giá trị `"priceMinorUnits": 199000` có thể parse thành công nhưng business mapping sai đơn vị. Test semantic fields, currency, status, locale, revision và tenant scope; parse success chỉ là điều kiện cú pháp.

### 17.2. Serializer không được tự duyệt entity graph

Ở boundary của cache adapter, ưu tiên type allowlist/typed DTO serializer. Có thể thêm guard trong code review/test để cấm truyền `@Entity` type vào application cache API. Không dùng reflection toàn package để serialize mọi object tùy ý.

## 18. Observability cho mutable-state và ORM cache bugs

Các signals gợi ý:

| Metric/log signal | Điều cần phát hiện |
| --- | --- |
| `cache_value_type` (bounded class/family) | Cache adapter có nhận nhầm entity type |
| `cache_mutation_attempt_total` | Có code path cố mutate cached snapshot nếu instrument được |
| `cache_decode_error_total` | Serializer/proxy/schema mismatch |
| `hibernate_sql_statement_total` | Serialization/mapping tạo thêm SQL |
| `hibernate_lazy_load_total` (nếu instrumentation hỗ trợ) | Lazy loads ngoài dự kiến |
| `db_query_count_per_request` | N+1 regressions |
| `cache_source_revision`/stale reject | Snapshot stale |
| `cache_payload_size_bytes` | Entity graph/payload phình to |
| `cache_invalidation_lag_seconds` | DB commit đến cache update |
| `jvm_allocation_rate`/GC pause | Copy/mapping cost |

Tên metrics là đề xuất, không phải tất cả tự có trong Spring/Hibernate. Không gắn raw entity ID, user ID hoặc PII làm metric labels; dùng cache family, query class và bounded outcome.

### 18.1. Không log entity.toString()

`toString()` của entity có thể gọi getter, kích hoạt lazy loading, traverse relationship hoặc in fields nhạy cảm. Log metadata an toàn như entity type, cache family, operation, error class, source revision đã được cho phép và trace ID; không log toàn entity graph.

### 18.2. Đo chi phí mapping

DTO projection có thể tốn CPU/allocations hơn việc trả entity reference, nhưng đổi lại tránh shared mutable state và ORM lifecycle leakage. Đo:

- Projection query duration.
- DTO mapping duration.
- Serialized bytes và Redis network.
- Caffeine heap/evictions.
- API p95/p99.

Chọn projection vừa đủ; không cache toàn bộ graph chỉ vì mapping có chi phí.

## 19. Một đường đọc hoàn chỉnh với immutable snapshot

Mẫu thiết kế:

~~~java
@Service
public class CourseReadService {
    private final CourseCacheFacade cache;
    private final CourseCacheKeyFactory keyFactory;
    private final CourseGenerationProvider generations;
    private final AuthorizationService authorization;

    public CourseResponse getCourse(
            UserContext user,
            long tenantId,
            long courseId,
            String locale) {
        authorization.requireCanViewCourse(
            user, tenantId, courseId);

        long generation = generations.currentCourseGeneration(
            tenantId, courseId);
        CourseCacheKey key = keyFactory.create(
            tenantId, courseId, locale, "public", generation);

        CourseSnapshot snapshot = cache.get(key);
        return toResponse(snapshot, user);
    }

    private CourseResponse toResponse(
            CourseSnapshot snapshot, UserContext user) {
        return new CourseResponse(
            snapshot.id(),
            snapshot.title(),
            authorization.canEdit(user, snapshot),
            new ArrayList<>(snapshot.tags())
        );
    }
}
~~~

Đây là code minh họa; `CourseGenerationProvider` đại diện cho cơ chế đọc generation hiện hành, không nên hardcode một con số trong ứng dụng. `CourseCacheFacade` dùng Caffeine/Redis và snapshot loader. Authorization chạy ở boundary trước cache; response chứa các field theo user được tạo riêng. Constructor/dependency injection được lược bớt để tập trung vào luồng đọc.

### 19.1. Snapshot loader map trong transaction

~~~java
@Service
public class CourseSnapshotLoader {
    private final CourseRepository repository;

    @Transactional(readOnly = true)
    public CourseSnapshot load(
            long tenantId, long courseId, String locale) {
        CourseSummary summary = repository
            .findSummary(tenantId, courseId)
            .orElseThrow(CourseNotFoundException::new);

        List<CourseTagSnapshot> tags =
            repository.findTagSnapshots(tenantId, courseId)
                .stream()
                .map(row -> new CourseTagSnapshot(
                    row.name(), row.color()))
                .toList();

        return new CourseSnapshot(
            tenantId,
            summary.id(),
            localize(summary.title(), locale),
            summary.status(),
            tags,
            summary.sourceRevision()
        );
    }
}
~~~

Các repository methods là projection queries minh họa. Nếu title đã localized trong database, locale phải là query parameter; nếu localization diễn ra ở service, locale phải có trong cache key. `@Transactional(readOnly=true)` bao quanh quá trình đọc và mapping, không đưa entity/proxy ra khỏi method.

### 19.2. Không đưa user context vào shared snapshot

`CourseSnapshot` không nên có `currentUserCanEdit`, `lastViewedBy`, `isBookmarkedByCurrentUser` nếu các fields đó thay đổi theo người gọi. Tạo response-specific fields sau khi lấy snapshot; nếu một feature yêu cầu cache per-user state, thiết kế family/key riêng và security scope rõ.

### 19.3. Không mutate cached snapshot trong mapper

Mapper nên là pure transformation:

~~~text
CourseSnapshot + UserContext -> new CourseResponse
~~~

Không có side effect lên snapshot. Unit test có thể giữ snapshot trước/sau mapping và assert equality/hash/fields không đổi.

## 20. Migration khỏi cache entity/mutable object

Nếu hệ thống đang cache entity trực tiếp, không chỉ thay return type rồi dùng lại namespace cũ. Cache cũ có thể chứa serialized entity graph/proxy metadata hoặc object shape không tương thích.

### 20.1. Bước 1 — inventory

- Tìm mọi cache writers/readers của entity family.
- Xác định callers có mutate object sau khi lấy cache không.
- Kiểm tra key có tenant/locale/projection/version không.
- Kiểm tra serializer có trigger lazy loading hoặc chứa private fields không.
- Đo payload size, query count và cache hit/miss.
- Xác định TTL, invalidation, background jobs và old application versions.

### 20.2. Bước 2 — tạo namespace DTO mới

~~~text
Old: course-entity:v2:{tenant}:{id}
New: course-snapshot:v5:{tenant}:{id}:{locale}:{projection}:{generation}
~~~

Namespace mới giúp reader không giải mã nhầm old entity bytes thành DTO. Cache value mới có format/schema version, sourceRevision, generation và hardExpiresAt.

### 20.3. Bước 3 — rebuild từ source

Đối với old entity cache, ưu tiên query lại nguồn và map sang DTO. Không deserialize entity cũ rồi copy field một cách mù quáng; value có thể detached, thiếu lazy fields, stale hoặc chứa private data. Nếu cần migrate old cache, chỉ dùng mapper có schema/provenance được kiểm chứng.

### 20.4. Bước 4 — canary và so sánh semantics

Trong canary:

- So projection DTO với authoritative query.
- Đếm lazy loads/SQL statements trong loader.
- Kiểm tra tenant/locale/projection isolation.
- Kiểm tra response mutation không ảnh hưởng cache.
- Đo payload/serialization/heap và p95/p99.
- Theo dõi invalidation của namespace mới.

Shadow comparison không nên log raw entity/DTO payload; ghi mismatch class và identifiers đã được kiểm soát.

### 20.5. Bước 5 — ngừng old writers/readers

Sau khi traffic đã chuyển và rollback window được xử lý:

1. Dừng old entity cache writers.
2. Dừng old readers sau khi chắc chắn không còn consumers.
3. Duy trì invalidation cho các namespaces còn được phục vụ.
4. Để old keys hết TTL hoặc cleanup theo namespace có scope/budget.
5. Không dùng `KEYS *` hoặc `FLUSHALL` để dọn một cache family.

### 20.6. Rollback

Nếu DTO migration có lỗi, chỉ quay về entity cache khi old data còn đúng scope, fresh, decode được và code cũ còn tương thích. Nếu old entity values chứa lazy proxies/detached state hoặc đã không được invalidate, bỏ qua chúng và dùng bounded source rebuild; không đưa entity graph hỏng trở lại hot path.

## 21. Các anti-pattern cần nhận diện

| Anti-pattern | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| Cache JPA entity instance trong Caffeine | Shared mutable state và lifecycle session | Immutable DTO snapshot |
| Cache entity trong Redis bằng generic Java serializer | Proxy/graph/compatibility/security issues | Typed versioned DTO codec |
| Trả mutable list/map từ cache | Caller thay đổi shared value | Immutable collection/deep immutable elements |
| Dùng entity làm cache key | Mutable equality/hashCode/ID lifecycle | Immutable typed key |
| Serialize entity để “deep copy” | Lazy queries/cycles/CPU | Explicit projection/mapping |
| Bật EAGER mọi association | Graph lớn, overfetch/N+1 variants | Use-case fetch plan |
| Dùng `Hibernate.initialize` trong loop | N+1 queries | DTO projection/batch fetch |
| Log `entity.toString()` | Lazy loading/PII/cycle | Structured safe metadata |
| `@Cacheable` quanh method trả entity | Cache hit bypasses lifecycle/auth code | Cache immutable read model |
| `@CachePut` entity trước commit | Uncommitted state xuất hiện trong cache | After-commit/outbox publish |
| Evict chỉ local Caffeine | Pod khác vẫn stale | Shared generation/invalidation |
| `List.copyOf` rồi giả định deep immutable | Nested elements vẫn mutable | Immutable nested DTOs |
| Clear all Redis khi có schema lỗi | Xóa namespaces khác, stampede | Versioned namespace/quarantine |

### 21.1. Một số hiểu lầm thường gặp

**“Entity chỉ là POJO.”** Entity có lifecycle, persistence context và proxy behavior; không nên dùng như DTO cache.

**“Redis serialize rồi nên object đã immutable.”** Redis tạo bytes; sau deserialize, object vẫn có thể mutable.

**“ConcurrentHashMap bảo vệ object.”** Nó bảo vệ map operations, không khóa nested fields/collections.

**“Read-only transaction làm entity immutable.”** `readOnly=true` là hint/transaction configuration; không biến Java object thành immutable và không bảo vệ mọi callers khỏi mutation.

**“Evict là đủ.”** Caller khác có thể giữ reference; stale loader có thể fill lại; L1 pods khác có thể chưa nhận invalidation.

## 22. Tình huống tổng hợp: một entity bị mutate sau cache hit

Một service có:

- `Course` entity với `@ManyToOne(fetch=LAZY)` instructor và `@OneToMany(fetch=LAZY)` lessons.
- Caffeine L1 cache theo `courseId`.
- Redis L2 generic JSON serializer.
- Controller thêm `viewedByUserId` vào object trước khi serialize response.
- Một admin update course title trong transaction.
- Invalidation chỉ xóa Caffeine ở pod nhận request.

Khi traffic tăng:

1. User A lấy entity từ L1 và mutate `viewedByUserId`.
2. User B đọc cùng reference, thấy user A's marker.
3. Một pod khác đọc Redis, serializer kích hoạt lazy lessons/instructor.
4. SQL count tăng; một proxy đã detached gây `LazyInitializationException`.
5. Admin commit title mới nhưng pod khác vẫn giữ old L1/L2 snapshot.
6. Một loader cũ hoàn tất sau invalidation và put entity revision cũ.

### 22.1. Phân tích nguyên nhân

| Triệu chứng | Nguyên nhân trực tiếp | Thiếu cơ chế |
| --- | --- | --- |
| User B thấy marker của A | Shared mutable reference | Immutable shared snapshot |
| LazyInitializationException | Detached proxy được sử dụng sau session | DTO projection trong transaction |
| SQL queries tăng | Serializer kích hoạt lazy relationships | Fetch plan/projection và query-count tests |
| Pod khác trả title cũ | Invalidation local-only | Shared invalidation/generation |
| Old value được fill lại | Loader không version-fenced | Source revision/generation conditional publish |
| Redis payload quá lớn | Entity graph nhiều relationships | Projection chỉ lấy fields cần |

### 22.2. Phương án sửa

1. Tạo `CourseSnapshotV5` immutable với fields cần cho public response.
2. Query summary và tags theo projection/batch trong read transaction.
3. Cache snapshot theo tenant/course/locale/projection/generation.
4. Response-specific fields tạo ở controller/service riêng, không sửa snapshot.
5. Redis dùng typed serializer/schema version cho DTO.
6. Writer commit DB và outbox event; consumer advance generation cho L1/L2.
7. Loader cũ chỉ được publish nếu generation/sourceRevision còn current.
8. Test mutation isolation, query count, cross-pod invalidation và stale fill.

## 23. Câu hỏi tự đánh giá

1. Vì sao Caffeine có thể trả cùng object reference cho nhiều callers?
2. Thread-safe cache map có làm nested `ArrayList` thread-safe không?
3. `List.copyOf()` bảo vệ được điều gì và không bảo vệ điều gì?
4. Java record có tự bảo đảm deep immutability không?
5. Vì sao cache entity đang managed có thể gây dirty checking/flush ngoài ý muốn?
6. Điều gì xảy ra khi lazy proxy được dùng sau khi EntityManager đóng?
7. Serialization entity có thể gây N+1 queries bằng cách nào?
8. Vì sao `FetchType.EAGER` cho mọi relationships không phải cách chữa tổng quát?
9. Hibernate second-level cache khác application cache của Caffeine/Redis thế nào?
10. Vì sao entity có mutable `equals/hashCode` không phù hợp làm cache key?
11. Khi nào DTO projection phù hợp hơn việc cache entity?
12. Vì sao Redis deserialize ra object mới nhưng vẫn cần immutable DTO?
13. `@Cacheable(sync=true)` có giải quyết mutation leakage không?
14. Vì sao cache put trước transaction commit có thể để lại uncommitted value?
15. Vì sao `@CacheEvict` không tự atomic với DB commit?
16. Vì sao `DEL` không ngăn loader cũ put lại snapshot stale?
17. Làm sao test serialization không kích hoạt lazy loads?
18. Cần test gì để phát hiện response mapper mutate cached snapshot?
19. Vì sao cache entity cũ không nên được deserialize/copy mù sang DTO namespace mới?
20. Những metrics nào giúp phát hiện ORM graph/payload regression?

### 23.1. Gợi ý trả lời

**1.** Cache in-memory giữ reference; `getIfPresent` có thể trả đúng object instance đã được put.

**2.** Không. Map safety không đồng nghĩa value object graph an toàn khi concurrent mutation.

**3.** Nó tạo immutable list structure và copy references; không deep-copy hoặc đóng băng nested mutable elements.

**4.** Không. Record components không reassign được nhưng nested objects có thể mutable.

**5.** Caller sửa managed entity có thể được Hibernate phát hiện và flush khi transaction commit, dù mutation chỉ để làm response.

**6.** Proxy cần initialize nhưng không còn persistence context; có thể ném `LazyInitializationException`.

**7.** Serializer gọi getters/duyệt relationships, kích hoạt lazy loading cho từng entity/association.

**8.** EAGER có thể overfetch, graph lớn, duplicate rows và tốn memory/network; fetch plan phải theo use case.

**9.** Hibernate L2 cache lưu entity/collection state theo provider strategy; application cache thường lưu values/projections do app quản lý. Không đồng nhất với shared Java entity instance.

**10.** Mutation làm hashCode/equality thay đổi, khiến key/entry khó tìm lại trong hash-based structures.

**11.** Khi API cần projection ổn định, nhỏ, versioned, độc lập persistence lifecycle và có cache key riêng.

**12.** Deserialization tạo object mới nhưng object đó vẫn có setter/mutable collections; khi đặt vào Caffeine, reference lại có thể được chia sẻ trong JVM.

**13.** Không. `sync=true` có thể gộp loader cùng key theo provider; nó không deep-copy/freeze value.

**14.** Transaction có thể rollback sau khi cache đã publish candidate; cache chứa state chưa commit.

**15.** DB và Redis không chung transaction; ordering của interceptors có thể khác, event có thể thất bại.

**16.** Loader đã đọc trước invalidation có thể hoàn tất sau `DEL`; cần generation/sourceRevision fencing tại publish.

**17.** Đếm SQL statements trước/sau serialize DTO, assert không có lazy loads ngoài dự kiến; test với session đã đóng khi DTO không phụ thuộc session.

**18.** Lấy snapshot, map nhiều responses, mutate một response, assert snapshot và response khác không đổi.

**19.** Old bytes có thể stale, thiếu fields, detached proxy hoặc chứa fields không thuộc projection mới; mapper phải có contract/provenance.

**20.** SQL count per request, lazy-load count nếu có, payload bytes, serializer duration/errors, cache value family/type, source revision, invalidation lag, heap/GC.

## 24. Checklist review trước khi cache một object

~~~text
OBJECT MODEL
Đối tượng là DTO/value snapshot hay JPA/Hibernate entity?
Root object có setter hoặc mutable fields không?
Nested collections/maps có mutable không?
Các elements bên trong collection có mutable không?
Record có chứa references tới mutable objects không?
Có defensive copy ở constructor/accessor khi cần không?
Caller có thể mutate object sau cache hit không?
Cache eviction có để lại reference ngoài cache không?

ORM LIFECYCLE
Entity đang transient, managed, detached hay removed?
Object có Hibernate proxy/PersistentCollection không?
Lazy relationships nào có thể được getter/serializer truy cập?
Mapping có thể gây N+1 hoặc vòng tham chiếu không?
Dirty checking có thể flush mutation do response mapper tạo không?
Object có được publish trước transaction commit không?
Rollback có thể để lại cache value không tồn tại trong DB không?
Entity equals/hashCode có phụ thuộc mutable/generated fields không?
Hibernate L2 cache có bị nhầm với application cache không?

PROJECTION AND CACHE KEY
DTO chỉ chứa fields cần cho use case không?
Tenant/user/locale/projection/filter có được phản ánh trong key?
SourceRevision/generation và hardExpiresAt có được giữ không?
DTO có chứa per-user flags trong shared cache không?
Key dùng immutable value object, không dùng entity/toString?
Serializer/format version có explicit contract không?

L1/L2 AND SERIALIZATION
Caffeine value có deep immutable không?
Redis serializer có nhận DTO typed thay entity graph không?
Deserialize xong value có thể bị mutate không?
Physical TTL có tôn trọng hard freshness deadline không?
Payload size và serialization duration có được đo không?
Không log raw entity/toString/serialized payload chứ?

TRANSACTION AND INVALIDATION
Cache put chỉ xảy ra từ committed/validated snapshot?
DB write và invalidation có durable outbox khi cần?
Cache eviction/update có phân biệt local L1 và shared L2?
Old loader có bị chặn publish sau generation/sourceRevision change?
Duplicate/out-of-order invalidation events có idempotent không?
Permission revoke có freshness policy riêng?

TESTS
Test mutation leakage qua hai lần cache get?
Test nested collection và nested element immutability?
Test response mapping không sửa snapshot?
Test lazy proxy sau khi session đóng?
Test SQL count/serialization không gây N+1?
Test transaction rollback không publish uncommitted value?
Test commit + invalidation delay + stale fill?
Test tenant/locale/projection key isolation?
Test Redis round-trip và unknown serializer version?
Test payload size, query count và latency regression?
~~~

## 25. Kết luận

**Cache trực tiếp đối tượng có thể thay đổi hoặc thực thể ORM** khiến cache trở thành một nơi chia sẻ trạng thái ngoài ý muốn. Caffeine thường giữ reference tới object trong heap; một caller mutate list, field hoặc entity có thể ảnh hưởng request khác. JPA/Hibernate entity còn gắn với persistence context, dirty checking, lazy proxies và transaction lifecycle; serialization có thể trigger truy vấn, tạo N+1, lỗi detached proxy hoặc phát tán một graph lớn hơn dự kiến.

Thiết kế an toàn là **cache immutable snapshots/DTO projections** được tạo từ source trong transaction/read boundary phù hợp. Copy/đóng băng cả nested collections và elements, dùng key identity có tenant/locale/projection/version, serialize DTO theo schema version, và tạo response-specific state riêng cho từng caller. `@Cacheable(sync=true)`, Redis serialization hoặc `List.copyOf()` từng phần không tự giải quyết toàn bộ object graph/lifecycle.

Cuối cùng, gắn cache với transaction commit, outbox/invalidation và source revision fencing; test mutation isolation, query count, lazy loading, rollback và stale-fill races. Cache chỉ giúp giảm tải khi value **đúng scope, đúng version và không bị callers sửa ngoài contract**; nếu không, hit ratio cao chỉ làm lỗi dữ liệu lan nhanh hơn.
