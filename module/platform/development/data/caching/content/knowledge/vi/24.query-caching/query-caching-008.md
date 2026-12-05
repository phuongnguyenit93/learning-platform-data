# Cache cấp hai của ORM và phối hợp nhiều phiên làm việc

## 1. Một thực thể được đọc từ nhiều phiên: cache nào thật sự được chia sẻ?

Trong chương **Cache truy vấn** của module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu mà vẫn giữ **tính đúng đắn, độ mới và dung lượng**. Khi ứng dụng dùng JPA/Hibernate, cần phân biệt hai phạm vi lưu trữ rất khác nhau:

- **Cache cấp một (first-level cache, L1)** nằm trong `persistence context` của **một `EntityManager` / Hibernate `Session`**.
- **Cache cấp hai (second-level cache, L2)** là vùng cache **tùy chọn**, gắn với `EntityManagerFactory` / Hibernate `SessionFactory` và có thể phục vụ **nhiều phiên** tùy provider/topology.

Một tình huống thực tế:

~~~text
Request A / Transaction A
    EntityManager A
       -> find(Product, 42): SELECT DB lần đầu
       -> find(Product, 42): lấy lại managed entity trong L1

Request B / Transaction B
    EntityManager B
       -> find(Product, 42):
          Nếu chỉ có L1: thường lại SELECT DB
          Nếu L2 đã bật và entry hợp lệ: có thể lấy snapshot từ L2

Request C / JVM khác
    EntityManager C
       -> có HIT L2 hay không phụ thuộc L2 provider:
          cache local mỗi JVM hay cache phân tán có coherence
~~~

**Cache cấp hai không làm các phiên chia sẻ cùng một Java object managed.** Mỗi persistence context vẫn có identity map, change tracking, dirty checking và transaction boundary riêng. L2 giúp tái sử dụng **dữ liệu entity/association đã cache**, không chia sẻ trạng thái chưa commit của phiên khác.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt L1, L2, query cache và application cache (`@Cacheable`/Redis/Caffeine).
2. Hiểu một truy vấn `EntityManager.find`, JPQL hay collection access đi qua cache theo điều kiện nào.
3. Cấu hình và giới hạn vùng L2 cho entity phù hợp với Spring Boot + Hibernate.
4. Chọn chiến lược concurrency cache theo tính bất biến, tần suất cập nhật và yêu cầu độ mới.
5. Giải thích cách nhiều phiên/JVM cùng đọc, cập nhật và invalidate một thực thể.
6. Phát hiện native SQL, batch update, hệ thống bên ngoài và replica lag làm cache stale.
7. Đo hiệu quả L2 bằng Hibernate statistics, SQL count, DB QPS, JVM RAM và p95/p99.
8. Thiết kế kiểm thử nhiều phiên, nhiều transaction, nhiều JVM và các race có điều khiển.

## 2. Cache cấp một là gì: identity map theo từng persistence context

### 2.1. Mặc định đã có, nhưng không xuyên qua các phiên độc lập

`EntityManager` quản lý các entity đang ở trạng thái `managed` trong persistence context. Hibernate thường dùng identity map với key gồm kiểu entity và định danh theo phạm vi liên quan.

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
try {
    Product first = em.find(Product.class, 42L);
    Product second = em.find(Product.class, 42L);

    assert first == second; // Cùng managed instance trong một context.
} finally {
    em.close();
}
~~~

Khi entity đã có trong L1, một lần `find` tiếp theo trong **chính persistence context đó** thường không cần thêm SQL cho cùng identity. Câu `assert first == second` minh họa identity trong một context, không chứng minh L2 đang hoạt động.

Lưu ý: bộ nhớ persistence context, dirty checking, flush mode, lock mode và các API như `refresh` có thể khiến hành vi truy cập DB khác; đừng suy mọi câu JPQL sẽ tránh SQL chỉ vì entity đã nằm trong L1.

### 2.2. Hai EntityManager không có cùng L1

~~~java
EntityManager a = entityManagerFactory.createEntityManager();
EntityManager b = entityManagerFactory.createEntityManager();

try {
    Product pa = a.find(Product.class, 42L);
    Product pb = b.find(Product.class, 42L);

    // Không được giả định pa == pb.
    // Có thể cùng dữ liệu ban đầu nhưng là hai Java instances khác nhau.
} finally {
    a.close();
    b.close();
}
~~~

Ngay cả khi L2 HIT, Hibernate vẫn cần tạo/ghép dữ liệu vào entity managed của từng persistence context. **L2 không tạo shared mutable entity giữa các transaction.**

### 2.3. L1 có thể stale do transaction khác đã commit

~~~text
T0: Session A find Product42 rev10 -> L1 A giữ rev10
T1: Session B UPDATE Product42 -> COMMIT rev11
T2: Session A find Product42 lần nữa -> có thể trả L1 rev10
~~~

Một cơ chế invalidation L2 **không tự refresh entity đã managed trong L1 A**. Nếu Session A cần bản mới theo hợp đồng, cân nhắc:

- `entityManager.refresh(entity)` với transaction/locking hợp lệ.
- `entityManager.clear()` hoặc `detach` có kiểm soát, rồi load lại.
- Kết thúc transaction/request và dùng persistence context mới.
- Áp optimistic locking/`@Version` khi ghi để phát hiện xung đột.
- Dùng isolation/source read thích hợp nếu bắt buộc snapshot nhất quán.

Không tự `clear()` trong giữa một transaction có thay đổi chưa flush, vì có thể làm mất pending changes trong context hoặc thay đổi workflow nghiệp vụ.

### 2.4. L1 khác Spring Cache @Cacheable

Một method `@Transactional` có thể dùng JPA L1; một method `@Cacheable` có thể bỏ qua toàn bộ thân method khi cache HIT. Nếu kết hợp mà chưa thiết kế ranh giới, Spring result cache có thể trả DTO stale ngay cả khi `EntityManager`/Hibernate cache đã biết revision mới.

| Đặc điểm | JPA/Hibernate L1 | Spring `@Cacheable` |
| --- | --- | --- |
| Đơn vị | Entity managed trong persistence context | Kết quả method theo CacheManager/key |
| Mặc định | Có trong persistence context | Phải bật/config cache |
| Phạm vi | Một `EntityManager` / `Session` | Local hoặc remote tùy provider |
| Identity | Có identity map, dirty checking | Không tự quản lý entity state |
| Kết thúc | `close`/`clear`/`detach` | TTL/eviction/invalidation tùy provider |
| Thay đổi DB bên ngoài | L1 có thể stale | Method result cũng có thể stale |

## 3. Cache cấp hai là gì: shared cached state giữa các Session

### 3.1. Phạm vi SessionFactory, phụ thuộc provider

Trong Hibernate, L2 là cơ chế cache tùy chọn cho entity state, collection state và một số mapping/cache region khác. Một vùng cache được quản lý ở cấp `SessionFactory`, còn dữ liệu thật có thể nằm:

- Trong một local in-process cache provider, chia sẻ giữa các Session **cùng JVM/SessionFactory**.
- Trong một distributed/clustered cache provider, có thể hỗ trợ nhiều JVM, nếu topology và cơ chế invalidation/coherence đã được cấu hình.
- Ở một backend remote thông qua integration/provider tương ứng, nhưng **không mặc định RedisCacheManager của Spring là Hibernate L2 provider**.

~~~mermaid
flowchart TD
    A["Session A / EntityManager A"] --> L1A["L1 của Session A"]
    B["Session B / EntityManager B"] --> L1B["L1 của Session B"]
    L1A --> L2["Hibernate L2 regions qua SessionFactory"]
    L1B --> L2
    L2 --> DB[("Database / nguồn chính thức")]
    C["JVM khác"] --> L2C["L2 của JVM khác"]
    L2C <-. "Chỉ nếu provider hỗ trợ chia sẻ / invalidation" .-> L2
~~~

**L2 không phải một singleton Java `Map<Long, Product>` chứa những managed entities giống nhau.** Hibernate thường cache state/representation mà provider dùng để tái tạo entity trong từng context. Cụ thể cấu trúc bytes/object phụ thuộc provider, Hibernate version và mapping.

### 3.2. Một lần find đi qua đâu?

Đơn giản hóa luồng `find(Product, 42)`:

~~~text
Session:
    1. Nếu Product42 đã managed trong L1 -> dùng L1.
    2. Nếu chưa có, và Product được L2-cache & fetch mode cho phép:
        -> tìm entry entity region trong L2.
        -> HIT: hydrate/attach vào persistence context hiện tại.
    3. Nếu L2 MISS/bypass:
        -> đọc DB theo SQL/source.
        -> đưa entity state vào L1, và có thể populate L2.
    4. Trả managed entity thuộc Session hiện tại.
~~~

Đây là mô hình học tập. Trong thực tế còn load plans, lazy proxies, associations, locking, transaction hints và provider-specific logic; không coi flowchart là thứ tự cứng cho mọi JPQL/SQL statement.

### 3.3. Cacheable entity mới dùng vùng entity L2

Không phải mọi entity tự động được cache L2 chỉ vì `hibernate.cache.use_second_level_cache=true`. Cần xét mapping/provider và quy tắc `SharedCacheMode` của JPA. Ví dụ entity ổn định, ít cập nhật có thể phù hợp:

~~~java
@Entity
@Table(name = "countries")
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.country"
)
public class Country {

    @Id
    private String code;

    @Column(nullable = false)
    private String displayName;

    // Constructor, getters... lược bỏ.
}
~~~

Dùng `@Cacheable` của **jakarta.persistence** ở ví dụ này, **không phải** `@Cacheable` của Spring Cache. Hai annotation có tên giống nhau nhưng thuộc package và phạm vi hoàn toàn khác.

Một entity có thể nằm trong JPA L1 mà **không hề được cache ở Hibernate L2**, vì chưa cấu hình provider/region hoặc mapping không bật.

### 3.4. Những thứ L2 không tự làm

- Không biến database thành thứ yếu: DB vẫn là source of truth.
- Không đẩy mọi query SQL qua L2 rồi tự tránh SQL.
- Không tự chia sẻ L1/dirty checking/change tracking giữa Session.
- Không bảo đảm cluster-wide coherence nếu provider local.
- Không đồng bộ mọi cập nhật từ JDBC, native SQL, ETL hoặc dịch vụ khác theo cách bạn kỳ vọng.
- Không tự cấp transaction isolation/linearizability mạnh hơn cơ chế DB.
- Không bảo đảm cache entry còn đủ TTL nếu capacity eviction diễn ra.

## 4. Entity cache, collection cache, natural-id cache và query cache khác gì nhau?

L2 là một khái niệm rộng; cần chọn **vùng dữ liệu** đúng thay vì nghĩ “bật L2 thì toàn bộ truy vấn sẽ cache”.

| Vùng / cơ chế | Lưu gì về mặt logic | Dùng cho | Lưu ý |
| --- | --- | --- | --- |
| Entity cache | State của entity theo ID | `find` hoặc entity hydration | Không tự cache mọi kết quả tìm kiếm |
| Collection cache | State/association keys của collection được đánh dấu cache | Tải collection ở entity owner | Đổi quan hệ cần invalidation phù hợp |
| Natural-ID cache | Ánh xạ natural key sang entity ID | Lookup entity theo business key | Natural ID đổi phải cập nhật mapping |
| Query results cache | Kết quả query theo query+parameters, thường IDs/scalars | Lặp cùng JPQL/HQL/query shape | Phải cấu hình riêng và phụ thuộc update timestamps |
| Persistence context L1 | Managed instances & snapshots trong một Session | Identity/dirty checking trong transaction | Không share giữa các Session |
| Spring result cache | DTO/result của service method | API/service caching | Key/TTL/invalidation do ứng dụng thiết kế |

### 4.1. Entity region không nhất thiết cache query SELECT

~~~java
Product p = entityManager.find(Product.class, 42L);
~~~

đi qua entity lookup path và có thể dùng entity L2.

Nhưng:

~~~java
List<Product> list = entityManager.createQuery(
    "select p from Product p where p.active = true",
    Product.class
).getResultList();
~~~

không tự được phục vụ **toàn bộ kết quả lọc** chỉ nhờ entity region, vì ORM còn phải xác định **những product IDs nào thỏa điều kiện**. Khi query cache không được bật cho query đó, SQL query thường vẫn chạy dù entity state có thể được L2 tái sử dụng ở các bước khác.

### 4.2. Query cache không tự chứa toàn bộ entity state

Hibernate query results cache thường giữ kết quả đủ để xác định query result (như IDs/tuples/scalars tùy query/version), **không thay thế hoàn toàn entity cache**. Khi một query cache HIT trả về IDs của entity, hệ có thể còn phải load entity state từ L2 hoặc DB.

Vì vậy bật query cache mà entity cache không phù hợp có thể tạo:

~~~text
Query cache HIT -> có danh sách 100 IDs
Entity cache MISS cho nhiều IDs
    -> ORM phải đọc DB để hydrate entity
    -> không tiết kiệm được số SQL như dự đoán
~~~

Không được khẳng định cache query result mặc định tự cache mọi entity/result: mỗi query thường phải được **explicit cacheable** và provider/settings phải hỗ trợ.

### 4.3. Collection cache không phải cache toàn bộ object graph

Một cached collection có thể giúp biết danh sách `OrderItem` IDs của `Order`, nhưng khi truy cập thuộc tính của từng item, ORM vẫn phải load item state nếu entity region không có. Collection cache cần thiết kế tránh cache invalidation rộng khi quan hệ thường xuyên thay đổi.

### 4.4. Natural ID không thay entity version

`Country.code` hoặc `User.username` là natural/business key. Natural-ID cache có thể giúp map một natural ID sang primary key, nhưng không tự bảo đảm dữ liệu business bất biến. Nếu natural ID mutable, ORM/provider phải cập nhật ánh xạ khi thay đổi; cập nhật từ hệ bên ngoài có thể phá kỳ vọng.

Đặc biệt, **natural-id cache không nên lưu thông tin quyền truy cập chỉ vì username giống nhau**; read path vẫn cần authorization theo người gọi.

## 5. Tích hợp Hibernate L2 trong Spring Boot: cấu hình có chọn lọc

### 5.1. Chọn provider trước khi bật switch

`hibernate.cache.use_second_level_cache` là một công tắc của Hibernate, **không phải nhà cung cấp storage**. Để có L2 thực tế, phải cấu hình `RegionFactory` phù hợp và một cache provider được version Hibernate hỗ trợ.

Các hướng triển khai có thể gồm:

- **JCache/JSR-107 provider** như một tích hợp Ehcache tương thích Hibernate version.
- **Infinispan/Hazelcast hoặc provider chuyên dụng** khi cần semantics cluster/distributed và bộ tích hợp phù hợp.
- Provider local process khi chỉ cần cache giữa nhiều Session trên **cùng một JVM**.
- Một provider dùng backend remote nếu được Hibernate/version tương ứng hỗ trợ và có đúng region semantics; không dùng Redis `StringRedisTemplate` thay thế tùy ý.

**Không nhầm `RedisCacheManager` của Spring Cache với `RegionFactory` của Hibernate.** Hai manager có API, cache keys, concurrency/version handling và invalidation riêng. Đã có Spring Data Redis không có nghĩa entity L2 Hibernate tự nằm trong Redis.

### 5.2. Dependencies minh họa

Với Spring Boot quản lý Hibernate phiên bản tương thích (thường Hibernate 6.x trên một số phiên bản Boot 3.x), ví dụ Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.hibernate.orm:hibernate-jcache'
    implementation 'org.ehcache:ehcache'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Phần provider có thể cần thêm artifact/classifier và `javax.cache` JCache API phù hợp tùy Hibernate/Ehcache/Jakarta stack. **Không lấy ba dòng này làm bảo đảm build chạy với mọi phiên bản Boot**, không trộn version Hibernate do Boot quản lý với provider version không tương thích. Trước khi production, đối chiếu BOM, JCache implementation, Jakarta namespace, JDK và cấu hình region thật trong runtime.

### 5.3. Cấu hình Hibernate (ví dụ tham khảo)

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        cache:
          use_second_level_cache: true
          use_query_cache: false
          region:
            factory_class: jcache
        generate_statistics: true
~~~

- `use_second_level_cache=true` cho phép dùng L2 ở mappings phù hợp.
- `region.factory_class=jcache` minh họa alias RegionFactory của Hibernate có tích hợp JCache ở những phiên bản hỗ trợ; nếu cấu hình alias không được nhận, cần dùng class name chuẩn của version đang dùng.
- `use_query_cache=false` để **chưa bật query results cache** khi chỉ đang học cache entity state. Query cache là quyết định tách biệt.
- `generate_statistics=true` dùng cho đo lường; nên kiểm soát overhead/logging trên production và tính đúng scope của metric.

Một số version/property có khác biệt; cần kiểm tra startup logs/bean wiring để biết `RegionFactory` đã khởi tạo thật hay chưa. **Không coi ứng dụng khởi động thành công là bằng chứng L2 có HIT**.

### 5.4. Chỉ đánh dấu entity thích hợp

~~~java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Table(name = "products")
@Cacheable
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product"
)
public class Product {

    @Id
    private Long id;

    private String name;

    @Version
    private long version;

    protected Product() {}

    // Constructor nghiệp vụ, getters, methods... lược bỏ.
}
~~~

`@Cacheable` ở đây là **JPA entity annotation**. `@Cache` của Hibernate chọn concurrency strategy và region. `@Version` dùng optimistic versioning ở DB; nó không tự tạo distributed lock hoặc làm entity trong L1 của phiên khác refresh ngay.

Một bản ghi **Country** hiếm khi đổi có thể cân nhắc `READ_ONLY`. Một **Product** vừa đọc vừa cập nhật có thể dùng `READ_WRITE` nếu provider hỗ trợ đúng và freshness contract chấp nhận semantics. Entity ghi liên tục, bảng log hoặc biến thể cá nhân hóa rất lớn thường không phù hợp L2.

### 5.5. SharedCacheMode và annotation mặc định

JPA hỗ trợ `SharedCacheMode` như `ENABLE_SELECTIVE`/`DISABLE_SELECTIVE`/`ALL`/`NONE`/`UNSPECIFIED` để chỉ ra nguyên tắc cache entity. Các setting và cách Hibernate diễn giải khi kết hợp provider/mapping cần được kiểm tra.

Một lựa chọn dễ kiểm soát là **opt-in cho những entity được xét duyệt**, thay vì bật L2 cho mọi entity với `ALL`. Chỉ những bảng có hit potential, value size, update frequency và consistency contract phù hợp mới nên cache.

### 5.6. Vùng cache cần hạn mức riêng

`catalog.product`, `reference.country`, `order.items` có tính chất khác nhau:

| Region | Đặc điểm | Policy nên cân nhắc |
| --- | --- | --- |
| `reference.country` | Nhỏ, ít đổi | Read-only, capacity vừa đủ |
| `catalog.product` | Đọc nhiều, thỉnh thoảng update | Read-write, version kiểm thử |
| `orders.items` | Quan hệ thay thường xuyên | Cẩn trọng với collection cache |
| `user.profile` | Nhạy cảm hoặc user-specific | Tránh global L2 nếu không bảo đảm isolation |
| `audit.event` | Ghi nhiều, đọc ít | Thường không cache L2 |

TTL/TTI và capacity do **cache provider/region configuration** quản lý, không có một annotation Hibernate phổ quát bảo đảm entry tồn tại N giây. Kiểm tra caching mode của region, eviction vì thiếu memory, serialization và cluster topology.

## 6. Nhiều phiên cùng đọc một thực thể: điều gì được chia sẻ?

### 6.1. Trình tự đọc qua L2

Giả sử `Product` được cache với `READ_WRITE` và provider hoạt động:

~~~mermaid
sequenceDiagram
    participant A as Session A
    participant L2 as Hibernate L2
    participant DB as Database
    participant B as Session B
    A->>A: L1 lookup Product 42
    Note over A: L1 MISS
    A->>L2: L2 GET Product 42
    L2-->>A: MISS
    A->>DB: SELECT Product 42
    DB-->>A: rev10
    A->>L2: Cache entry rev10 (nếu cho phép)
    A-->>A: L1 A giữ managed instance A
    B->>B: L1 lookup Product 42
    Note over B: L1 MISS
    B->>L2: L2 GET Product 42
    L2-->>B: HIT rev10
    B-->>B: L1 B giữ managed instance B
~~~

Lợi ích L2 là giảm **số lần truy cập DB để đọc state của entity đã cache**, nhất là khi nhiều Session nối tiếp cùng `find` by ID. Nhưng không có bảo đảm mọi hydration đều dùng đúng một Redis/SQL request; quan hệ/proxy/filter có thể làm phát sinh truy cập thêm.

### 6.2. Identity trong Session A và Session B khác nhau

~~~java
// Pseudocode: hai EntityManager độc lập, provider L2 đã cấu hình.
Product a = emA.find(Product.class, 42L);
Product b = emB.find(Product.class, 42L);

assert a != b;
assert a.getId().equals(b.getId());
~~~

Không được chia sẻ `a` (managed entity của A) sang transaction/Session B rồi mong hai bên cùng dirty checking. Chuyển entity giữa các context cần hiểu detach/merge/optimistic locking và lifetime của proxy/lazy collections.

### 6.3. Writer commit không refresh L1 của Reader

~~~mermaid
sequenceDiagram
    participant A as Session A
    participant L2 as L2 region
    participant B as Session B
    participant DB as Database
    A->>L2: GET Product42
    L2-->>A: HIT rev10
    Note over A: Managed rev10 nằm trong L1 A
    B->>DB: UPDATE Product42 rev11
    B->>DB: COMMIT
    B->>L2: L2 invalidation/update theo strategy
    A->>A: find(Product42) lần nữa
    Note over A: L1 A có thể vẫn rev10
~~~

L2 nhất quán hơn sau commit **không tự thay đổi instance đã được load trong L1**. Đây là lý do cần hiểu transaction isolation và persistence-context scope trước khi nói “Hibernate L2 bảo đảm mọi Session thấy bản mới”.

### 6.4. Những trường hợp cần đọc bản mới

Trong một request đọc thông thường, snapshot nhất quán theo transaction có thể được phép giữ đến cuối transaction. Nhưng nếu nghiệp vụ cần biết vừa có writer commit:

- Dùng transaction/persistence context mới khi phù hợp.
- `refresh` entity để đồng bộ với DB theo isolation và locking semantics.
- So sánh revision hoặc business timestamp với nguồn đáng tin.
- Nếu update cùng entity, dùng `@Version` để phát hiện lost updates.
- Chọn locking/isolation theo DB transaction, không kỳ vọng cache nâng cấp isolation.

Không chọn `entityManager.clear()` như công cụ tối ưu hóa vô điều kiện: nó detach mọi entity trong context và có thể làm mất change tracking của các thay đổi chưa flush.

## 7. Chọn concurrency strategy cho Hibernate L2

Hibernate hỗ trợ các concurrency strategies tùy provider và loại cache. Chúng định nghĩa cách ORM sử dụng L2 khi nhiều transaction đọc/ghi cùng entity, **không phải contract transaction isolation của database**.

| Strategy | Phù hợp | Ý nghĩa khái quát | Rủi ro |
| --- | --- | --- | --- |
| `READ_ONLY` | Entity bất biến/reference data | Cache không hỗ trợ update như dữ liệu mutable | Cố update entity có thể bị lỗi hoặc phá giả định |
| `NONSTRICT_READ_WRITE` | Dữ liệu đổi ít, cho phép cửa sổ stale | Cache không bảo đảm đồng bộ chặt trong các lần update | Có thể đọc bản cũ tạm thời |
| `READ_WRITE` | Entity mutable, cần mức phối hợp cao hơn | Cơ chế cache-aware update/invalidation và soft locking theo provider | Không tạo linearizability hay tự xử lý external writes |
| `TRANSACTIONAL` | Hệ có transactional cache provider phù hợp | Tham gia semantics transaction của provider | Không khả dụng/an toàn ở mọi provider/topology |

### 7.1. READ_ONLY: đừng dùng cho bản ghi thay thường xuyên

Một mapping `Country`:

~~~java
@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_ONLY)
public class Country {
    @Id private String code;
    private String name;
}
~~~

Có thể phù hợp khi bảng quốc gia được quản trị theo một quy trình gần bất biến và có cách triển khai thay đổi có kiểm soát. **Không gắn `READ_ONLY` cho Product/Inventory chỉ vì đọc nhiều hơn ghi.** Nếu writer vẫn update, quy tắc read-only bị vi phạm.

### 7.2. NONSTRICT_READ_WRITE: được phép stale có kiểm soát

Một entry có thể bị invalidated ở khoảng quanh update nhưng không giữ đồng bộ hoàn hảo cho mọi reader đồng thời. Chỉ chọn khi:

- Dữ liệu ít đổi, có thể stale một cửa sổ nhỏ đã được nghiệp vụ chấp nhận.
- Có TTL/invalidation và nguồn đủ tin cậy nếu bản cũ kéo dài bất thường.
- Có đo stale-read SLO chứ không chỉ hit rate.

Không dùng làm nguồn quyết định cho phân quyền vừa thu hồi, giá chốt thanh toán hoặc tồn kho giao dịch.

### 7.3. READ_WRITE: cần kiểm tra provider và transaction boundaries

Với `READ_WRITE`, Hibernate/provider có thể dùng cấu trúc như **soft lock** và phiên bản entry để tránh phục vụ dữ liệu không đúng trong một số race update. Nhưng điều đó:

- Không biến transaction của DB và cache backend thành một giao dịch ACID phân tán.
- Không tự cập nhật L1 của Session đã load entity trước đó.
- Không bắt được mọi thay đổi do ứng dụng ngoài Hibernate thực hiện.
- Không thay cho `@Version`, lock, isolation và nguồn đọc đúng.
- Không bảo đảm hiệu lực giữa nhiều JVM nếu L2 local không có cluster invalidation.

Thực tế phải test concurrent update, rollback, failure/retry, multi-node và cache provider bị chậm/mất kết nối.

### 7.4. TRANSACTIONAL không nên được bật chỉ vì tên nghe an toàn

`TRANSACTIONAL` yêu cầu provider/integration thực sự hỗ trợ transaction-aware cache semantics cần thiết. Không mặc định `JCache`, Caffeine local, Redis Spring Cache hoặc bất kỳ provider nào cũng thực hiện đầy đủ.

Nếu provider không hỗ trợ, ứng dụng có thể lỗi cấu hình hoặc có behavior khác kỳ vọng. Hãy kiểm tra compatibility matrix và integration tests theo Hibernate/provider version trước khi chọn.

### 7.5. DB optimistic locking và L2 strategy có vai trò khác

~~~java
@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {
    @Id private Long id;

    @Version
    private long version;

    private String name;
}
~~~

Trong DB, `@Version` giúp phát hiện cập nhật lost update khi hai transaction sửa cùng revision. Trong cache, concurrency strategy xác định cách Hibernate đọc/ghi/invalidate cached entity state. **Chỉ có version ở entity không khiến mọi replica/cache tự đồng bộ**, và chỉ có L2 soft lock không thay khóa/transaction DB.

### 7.6. Chọn theo dữ liệu, không bật đồng loạt

Trước khi đánh dấu một entity cacheable, hỏi:

1. Có nhiều phiên đọc lặp lại cùng entity ID không?
2. Mức biến động và write QPS là bao nhiêu?
3. Cửa sổ stale tối đa được phép?
4. Entity size và collection graph lớn đến đâu?
5. Cập nhật có đi **đều** qua Hibernate hay còn JDBC/ETL/microservices?
6. Provider là local hay cluster, invalidation có đáng tin?
7. Cần đảm bảo authorization/tenant separation bằng gì?
8. Khi cache fail, DB có đủ capacity để phục vụ miss burst không?

## 8. Dirty checking, commit, bulk update và những đường ghi không đi qua L2 như mong đợi

### 8.1. Update qua managed entity: Hibernate có cơ hội phối hợp L2

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(long productId, String newName) {
        Product product = repository.findById(productId)
            .orElseThrow();

        product.rename(newName); // Giả định entity có domain method.
        // Hibernate dirty checking / flush / commit.
    }
}
~~~

Khi entity `Product` được load và thay đổi qua persistence context, Hibernate biết entity nào được ghi và có thể phối hợp L2 theo concurrency strategy. Nhưng **chính xác lúc nào L2 put/evict/soft-lock xảy ra** phụ thuộc flush, transaction, cache provider và mapping.

Không đánh đồng việc gọi `repository.save` với “data đã commit”. Nếu transaction rollback sau flush, DB chưa xác nhận thay đổi; các thao tác L2 cần tránh làm độc giả khác nhìn dữ liệu chưa commit hoặc giữ bản sai.

### 8.2. JPQL bulk update không giống dirty checking từng entity

~~~java
@Modifying
@Query("""
    update Product p
       set p.active = false
     where p.categoryId = :categoryId
""")
int deactivateCategory(long categoryId);
~~~

Đây là một **bulk update**. Nó không duyệt từng entity managed rồi gọi setter/dirty checking theo cách update thông thường; entity đã nằm trong L1 có thể vẫn giữ giá trị cũ. Hibernate có cơ chế đồng bộ/invalidation cho một số bulk HQL/JPQL operations và các query spaces mà nó nhận biết, nhưng **không được giả định nó sẽ refresh mọi L1 managed entity, mọi cache query/collection hoặc mọi JVM bên ngoài**.

Sau bulk update, cần thiết kế:

- Xử lý persistence context hiện tại, chẳng hạn `clearAutomatically`/`flushAutomatically` của Spring Data JPA khi phù hợp, hoặc `flush` rồi `clear` có kiểm soát.
- Xác định entity regions/query regions/collections bị ảnh hưởng và bảo đảm chiến lược invalidation đáng tin theo version/provider.
- Nếu các API khác dùng Spring `@Cacheable`/Redis, invalidation ORM **không tự xóa DTO cache**.
- Test transaction/rollback và đọc ở persistence context mới, tránh chỉ kiểm tra object có sẵn.

**Không chạy `clear` trong transaction có pending changes chưa flush**; phải hiểu lifecycle để tránh đánh rơi thay đổi chưa được đồng bộ.

### 8.3. Native SQL, JDBC, migration và dịch vụ ngoài ORM

~~~sql
UPDATE products
   SET name = 'Tên mới',
       version = version + 1
 WHERE id = 42;
~~~

Nếu câu SQL chạy qua JDBC/ETL/service khác không báo cho Hibernate, L2 vẫn có thể giữ state cũ. Với native SQL do Hibernate chạy, hành vi cache invalidation có thể phụ thuộc cách ORM biết các synchronized query spaces, APIs và Hibernate version; một số đường có thể invalidation rộng. **Không mặc định mọi native query được Hibernate hoặc mọi JDBC UPDATE đều tự refresh đúng vùng L2**.

Những đường viết thường cần kiểm tra riêng:

- Spring Data JPA `@Modifying(nativeQuery=true)`.
- JDBC Template, batch import, stored procedures.
- Migration/seed ngoài ứng dụng, chạy `sqlcmd`/script DB.
- Service khác cập nhật cùng bảng, CDC/reconciliation.
- Mass update/delete không có entity event callbacks.
- Thay đổi association tables ảnh hưởng collection cache.

Khi có nhiều writers khác nhau, hoặc phải **thống nhất đường cập nhật/invalidation**, hoặc dùng một cơ chế outbox/CDC/region eviction/version check đáp ứng đúng consistency contract.

### 8.4. Invalidation sau commit và khoảng trống khi process chết

~~~text
T0: DB Product42 rev10, L2 rev10
T1: writer UPDATE Product42 rev11
T2: DB COMMIT thành công
T3: JVM chết trước khi thông báo invalidation tới node khác
T4: node B còn L2 rev10
~~~

Nếu provider distributed có giao thức transaction/coherence phù hợp, một phần rủi ro có thể được giảm; nhưng hệ có cache local nhiều JVM hoặc external event invalidation phải thiết kế rõ **delivery guarantee**. Không suy “đã gửi Redis Pub/Sub” nghĩa toàn bộ node chắc chắn nhận được; subscriber offline không được replay message.

Một phương án có durability:

~~~text
DB transaction:
    UPDATE products SET version = 11
    INSERT outbox(ProductChanged, productId=42, version=11)
    COMMIT

Outbox relay/consumer:
    đọc event đã commit
    invalidate/version affected L2 regions và application caches
    retry với idempotency, checkpoint, lag metrics
~~~

Outbox giảm khả năng mất event nhưng **không loại bỏ hoàn toàn lag** giữa DB commit và cache invalidation. Đối với read-after-write chặt, read path vẫn có thể cần source revision validation hoặc bypass L2 trong một khoảng.
Đây là mẫu **transactional outbox**: sự kiện và dữ liệu nghiệp vụ được commit cùng DB transaction, sau đó relay/consumer xử lý có retry. Nó giúp tránh mất event nhưng không tự làm nhiều cache tầng nhất quán tức thời.

### 8.5. Tính nhất quán không chỉ là “evict đúng một key”

Update `Product.categoryId` có thể ảnh hưởng:

- Entity cache entry `Product#42`.
- Collection cache `Category#oldId.products` và `Category#newId.products`.
- Query cache với điều kiện `categoryId=:oldId` hoặc `:newId`.
- DTO cache `categoryProductIds:tenant:sort`.
- HTTP/CDN cache các endpoint danh sách và trang chi tiết.

Một invalidation chỉ xóa `Product#42` có thể để một response danh sách vẫn chứa ID 42 ở category cũ. **Vẽ dependency graph trước khi chọn nơi evict.**

## 9. Query cache và L2 entity cache phối hợp thế nào?

### 9.1. Một query cache HIT không phải một lần lấy toàn bộ entity state miễn phí

~~~java
List<Product> products = entityManager
    .createQuery("""
        select p
        from Product p
        where p.categoryId = :categoryId
        order by p.id
    """, Product.class)
    .setParameter("categoryId", 7L)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
~~~

`org.hibernate.cacheable` là query hint được Hibernate sử dụng ở những phiên bản tương ứng; không phải JPQL chuẩn cho mọi JPA provider. Để query cache hoạt động, Hibernate phải bật `hibernate.cache.use_query_cache` và cấu hình provider phù hợp.

Query cache key có thể xét **query plan/SQL shape, parameter values, paging và các metadata liên quan** theo implementation. Khi một query cache HIT trả danh sách ID, Hibernate vẫn cần các entity states; chúng có thể đến từ L1, entity L2 hoặc DB.

~~~mermaid
flowchart TD
    Q[JPQL query có cacheable=true] --> QC{Query results cache}
    QC -- MISS --> SQL[SQL trả result rows/IDs]
    SQL --> QC2[Lưu query result khi hợp lệ]
    QC -- HIT --> IDS[Danh sách IDs/tuples]
    QC2 --> IDS
    IDS --> E{Entities đã có trong L1/L2?}
    E -- Có --> OBJ[Tạo/ghép managed entities]
    E -- Không --> LOAD[DB load entity states]
    LOAD --> OBJ
~~~

Sơ đồ thể hiện khái niệm; hydration cụ thể phụ thuộc query shape, projection/scalars, provider/version và fetch strategy. Không suy mọi query cache entry đều đúng dạng `List<Long>`.

### 9.2. Update timestamps/query spaces giúp invalidation

Hibernate dùng metadata về việc các bảng/`query spaces` được cập nhật để quyết định query result cache còn hợp lệ hay không. Cách cập nhật, tên vùng và TTL của metadata thay đổi theo Hibernate version/provider.

**Không áp một TTL rất ngắn hoặc eviction mạnh cho vùng timestamps mà không hiểu hậu quả.** Nếu metadata cần thiết bị mất/thời hạn không phù hợp, query cache có thể miss liên tục hoặc tạo rủi ro tái sử dụng sai trong cấu hình/provider không được kiểm chứng. Với Hibernate version mới, tên region và cơ chế timestamps khác các bài hướng dẫn cũ; kiểm tra runtime thực tế.

### 9.3. Query cache có thể là lựa chọn tệ cho query biến thể vô hạn

Một endpoint list có thể nhận:

~~~text
GET /products?category=7&sort=price&page=0&size=20
GET /products?category=7&sort=price&page=1&size=20
GET /products?category=7&sort=name&page=0&size=20
GET /products?category=8&sort=price&page=0&size=20
~~~

Mỗi tổ hợp tham số/paging có thể tạo result entry khác nhau. Với hàng trăm ngàn tổ hợp và write frequency cao, query cache có thể **low hit rate + nhiều invalidation + memory churn** dù entity cache by ID lại rất hữu ích.

Đo:

- Hit probability của query với **cùng params/filters/sort/page**.
- Query execution cost thực khi MISS.
- Số IDs/result row, memory/codec overhead và pagination skew.
- Write rate của các bảng ảnh hưởng query spaces.
- Invalidation/update timestamps cost.
- Thời gian source DB query và API latency tail.

### 9.4. Query cache không thay SQL index và query planning

Nếu query có execution plan tệ, cache chỉ che vấn đề khi hit. Khi TTL/eviction/deploy làm MISS tăng, DB vẫn bị full scan/sort. Trước khi bật query cache, tối ưu SQL indexes, projection và pagination. **DB query đúng và đủ nhanh là nền tảng; cache là tầng bổ sung.**

### 9.5. Kết hợp entity L2 và query cache có chọn lọc

| Dạng truy cập | Candidate | Lý do |
| --- | --- | --- |
| `findById` nhiều Session lặp | Entity L2 | ID ổn định, tận dụng HIT theo entity |
| Danh sách reference table ít đổi | Query results cache + entity L2 nếu phù hợp | Query parameters ít, result ổn định |
| Search hàng trăm filter combinations | Không bật query cache mặc định | Cardinality rất cao |
| Pageable feed cập nhật từng giây | Thận trọng, TTL/bypass/projection khác | Invalidation thường xuyên |
| Aggregation trả scalar | Query cache/DTO cache nếu được đo | Không cần entity hydration |
| Dashboard per-user/tenant | Scope đúng hoặc không cache shared | Quyền và biến thể nhiều chiều |

Không bật `hibernate.cache.use_query_cache=true` rồi tự động gắn cacheable cho mọi query. Chỉ chọn query có **reuse thật**, ổn định và invalidation kiểm soát được.

## 10. Multi-tenant, authorization và cache key của ORM

### 10.1. Entity ID có đủ để phân biệt tenant không?

Trong một ứng dụng multi-tenant, có thể tồn tại:

~~~text
Tenant t17: Product id=42 -> "Bàn phím"
Tenant t18: Product id=42 -> "Chuột"
~~~

Nếu shared L2 cache key thực tế không phân biệt tenant, đây là **rò dữ liệu nghiêm trọng**. Hibernate multi-tenancy integration thường có thông tin tenant identifier trong cache key theo cơ chế tương ứng, nhưng phải kiểm tra khi dùng custom RegionFactory/cache key factory hoặc tự ghép tenant key.

Đặc biệt, nếu ứng dụng chỉ lọc tenant bằng repository predicate còn ORM entity ID là global và cache được dùng chung, cần xác định key/authorization thật. **Không coi một filter ở method body là bảo vệ khi L2 hoặc Spring result cache HIT.**

### 10.2. Phân biệt tenant isolation với row-level authorization

Một entity có thể thuộc tenant t17 nhưng không phải mọi người dùng t17 đều được phép đọc. L2 có thể lưu state chung theo entity ID/tenant, nhưng **controller/service vẫn cần kiểm tra quyền** của người gọi trước khi trả thông tin.

Không đưa token/JWT hoặc email vào cache key một cách mặc định. Thay vào đó:

- Định nghĩa trusted tenant ID từ security context.
- Phân biệt public/common entity state và user-specific projection.
- Cache DTO riêng hoặc bỏ cache shared nếu output phụ thuộc entitlements thay đổi nhanh.
- Đảm bảo không có path bypass authorization vì kết quả được đọc từ L2.

### 10.3. Hibernate filter và collection cache cần cẩn trọng

Một collection/association bị ảnh hưởng bởi tenant/filter/soft-delete có thể tạo tập phần tử khác nhau theo điều kiện truy cập. Nếu cache collection state không nhận diện đầy đủ filter hoặc Hibernate không cho cache tương tác đó, cần tôn trọng giới hạn provider.

**Không tự áp một collection cache key chỉ theo owner ID** khi collection membership còn phụ thuộc request-scoped filter, entitlement hoặc tenant. Tốt hơn là tách projections có key rõ hoặc query nguồn với kiểm tra quyền.

### 10.4. Schema migration và rolling deployment

Nếu hai phiên bản ứng dụng cùng đọc cache L2 nhưng mapping/schema/serialized format khác nhau, có thể gặp deserialize failure hoặc hydration sai. Một số provider có serialization format phụ thuộc Hibernate version/entity metadata. Phải kiểm tra rolling deployment compatibility; nếu cần, tách cache regions/namespace theo version, coordinated clear có budget hoặc gradual warmup.

Không coi việc cache provider hỗ trợ serialization là đảm bảo hai Hibernate versions bất kỳ có thể chia sẻ byte stream an toàn.

## 11. Phối hợp cache L2 trên nhiều JVM và nhiều SessionFactory

### 11.1. Local L2 và distributed L2 là hai kiến trúc khác nhau

Giả sử ba JVM cùng truy cập DB:

~~~text
                      Load balancer
                        /    |    \
                     JVM A JVM B JVM C
                       |     |     |
                    Session Session Session
                       |     |     |
                      L2 A  L2 B  L2 C
                         \   |   /
                            DB
~~~

Nếu `L2 A`, `L2 B`, `L2 C` đều là **local cache provider không có cluster coherence**, một writer trên JVM A chỉ làm thay đổi hoặc evict entry ở A; B/C có thể giữ bản cũ. L2 local chia sẻ state giữa nhiều Session **cùng JVM/SessionFactory**, chứ không tự chia sẻ giữa các JVM.

Với distributed cache provider có coherence:

~~~text
JVM A SessionFactory ---\
JVM B SessionFactory ---- Cache cluster / shared regions
JVM C SessionFactory ---/
                              |
                         Database
~~~

Mô hình thứ hai yêu cầu provider hỗ trợ Hibernate region semantics, concurrency/locking và invalidation phù hợp. **Chỉ kết nối mọi JVM tới cùng Redis bằng Spring RedisCacheManager không tạo ra distributed Hibernate L2.**

### 11.2. Các phương án coherence

| Mô hình | Cách hoạt động | Rủi ro / trade-off |
| --- | --- | --- |
| Local-only + TTL | Mỗi JVM giữ L2 riêng và hết hạn theo tuổi | Cửa sổ stale giữa nodes |
| Broadcast invalidation | Writer phát thông báo evict tới các nodes | Event mất/trễ khi offline |
| Distributed region | Nodes dùng shared/clustered cache provider | Network RTT, availability, provider consistency |
| Revision watermark | Reader so loaded version với required version | Thêm metadata/read latency |
| Bypass cache | Đọc DB authoritative ở đường quan trọng | DB QPS tăng |

Đừng chọn dựa trên tên thư viện mà chưa thử **network partition, reconnect, node restart, transaction rollback và concurrent writers**.

### 11.3. Redis Pub/Sub không phải log invalidation bền vững

Redis Pub/Sub chỉ phát cho subscriber đang online; một JVM B mất kết nối khi writer A commit rev11 có thể bỏ lỡ event evict. Sau reconnect, B cần chính sách:

- Clear những regions đáng ngờ trước khi tin lại L2.
- Replay qua stream/broker có retention và checkpoint.
- So revision watermark với nguồn đủ mới.
- Bypass cache tạm thời khi không xác minh coherence.

Redis Streams có thể replay trong retention, nhưng consumer group phân phối work giữa các consumers **cùng group**, không tự broadcast tới mọi JVM. Thiết kế fan-out/checkpoint riêng nếu cần mỗi node đều nhận invalidation.

### 11.4. Provider có thể xử lý network partition khác nhau

Một distributed provider có thể block, trả lỗi, fallback hoặc phục vụ local data khi mất kết nối; tùy cấu hình consistency. Không khẳng định chiến lược `READ_WRITE` tự bảo đảm strong consistency toàn cụm. Đối với dữ liệu không được stale, hãy test fail-closed hoặc authoritative fallback trong tình huống partition.

### 11.5. Invalidation Hibernate L2 không tự xóa Spring/HTTP caches

~~~text
DB COMMIT Product rev11
    -> Hibernate entity/collection/query regions
    -> Spring @Cacheable DTO keys
    -> HTTP/CDN representations, nếu có
~~~

Mỗi tầng có namespace, data format và owner của invalidation khác nhau. Việc cùng backend Redis không tự tạo cùng key/event logic. Cần dependency map, idempotent invalidation, retry và commit-to-invalidation lag SLO.

## 12. Capacity, TTL và eviction của L2: giảm DB QPS nhưng không làm JVM hết RAM

### 12.1. L2 entry có thể bị loại trước TTL

~~~text
T0: Product42 rev10 được lưu L2 với TTL dài
T1: preload nhiều product lạnh
T2: provider evict Product42 do capacity
T3: Session mới find Product42 -> L2 MISS -> SELECT DB
~~~

Đây là **eviction** vì dung lượng, khác **expiration** do TTL và khác **invalidation** do writer cập nhật. Với cache có thể tái tạo, MISS mới có thể chấp nhận nếu DB còn đủ capacity.

### 12.2. TTL không chứng minh data còn mới

~~~text
Database: Product42 rev11 đã commit
L2: Product42 rev10, TTL còn 8 phút
~~~

Entry L2 có thể HIT nhưng stale nếu invalidation/update không đến đúng. TTL có thể giới hạn tuổi một entry theo provider, nhưng không thay thế transaction-aware invalidation, external event hoặc revision check.

### 12.3. L1 và L2 có ngân sách bộ nhớ riêng

| Loại memory | Đo bằng | Rủi ro |
| --- | --- | --- |
| L1 persistence context | Managed instances/snapshots | Transaction dài giữ nhiều entities và tăng dirty-check cost |
| Local L2 | Entries, heap, GC, cache stats | Object state giữ lâu làm live heap lớn |
| Distributed L2 | Cache cluster used memory, RTT, eviction | Network/replication overhead |
| Query cache | Query combinations, result row IDs/scalars | Cardinality và invalidation churn |
| DB fallback | Query QPS, pool concurrency, p99 | Miss burst gây nguồn quá tải |

Giới hạn L2 **không giới hạn L1**. Một batch transaction tải 100.000 entity có thể làm persistence context phình to dù L2 có maximumSize. Với batch import, cân nhắc flush/clear định kỳ đúng thứ tự, không clear bỏ pending changes chưa flush.

### 12.4. Query result cardinality là một loại capacity khác

Nếu có 100.000 filter/page/sort combinations, query cache có thể chứa rất nhiều result keys ít được tái sử dụng. Dù entity cache by ID hit tốt, query cache có thể làm tăng memory và invalidation cost. Chọn query cache trên **mẫu traffic thật** thay vì bật cho mọi repository method.

### 12.5. Prewarm cần source budget và admission

Nạp trước hàng trăm nghìn entities vào cache có thể:

- Evict hot entries do RAM hạn chế.
- Dồn DB QPS, heap allocation và network khi deploy nhiều JVM.
- Tạo cold-start thác request nếu nhiều nodes cùng preload.
- Không cải thiện hit rate nếu entry nạp trước chưa bao giờ được đọc.

Ưu tiên hot set đã đo, rate/concurrency limit và gradual rollout. Không coi “cache càng đầy càng tốt” là mục tiêu.

### 12.6. Schema migration và region lifecycle

Khi mapping/serializer đổi giữa Hibernate versions, một vùng L2 dùng chung có thể chứa representation không tương thích. Cần kế hoạch rolling deployment, region naming/versioning, data migration/bypass và bounded rewarm. Không xóa toàn bộ Redis/cluster namespace chứa dữ liệu khác chỉ để giải quyết migration một entity region.

## 13. Hibernate L2, Spring @Cacheable và Redis/Caffeine: phối hợp hay chọn một?

### 13.1. Mỗi tầng lưu một loại dữ liệu

~~~mermaid
flowchart TD
    HTTP["GET /products/42/card"] --> SC{"Spring @Cacheable DTO"}
    SC -- HIT --> RESPONSE["Trả ProductCard"]
    SC -- MISS --> SERVICE["ProductService.getCard"]
    SERVICE --> L1{"JPA EntityManager L1"}
    L1 -- MISS --> L2{"Hibernate entity L2"}
    L2 -- MISS --> DB[("Database")]
    L2 -- HIT --> SERVICE
    DB --> SERVICE
    SERVICE --> SC
    SC --> RESPONSE
~~~

- **L1:** identity và dirty checking của entity managed trong một Session.
- **Hibernate L2:** cached entity state/association state qua nhiều Session.
- **Spring `@Cacheable`:** method result/DTO; khi HIT có thể không chạy method body.
- **Caffeine/Redis:** provider/backends dùng theo tích hợp cụ thể, không tự đồng nhất region/key giữa Spring và Hibernate.
- **HTTP/CDN:** response representation theo URL, headers, Cache-Control/Vary.

### 13.2. Khi nào Hibernate L2 hữu ích?

Ưu tiên thử L2 nếu nhiều transaction đọc lặp **cùng entity ID**, entity nhỏ/ổn định, phần lớn writes đi qua Hibernate và provider hỗ trợ chiến lược concurrency phù hợp. Statistics phải cho thấy giảm SQL/DB QPS và API latency; đừng bật L2 để che N+1 query mà chưa cải thiện fetch plan/query indexing.

### 13.3. Khi nào Spring/Redis DTO cache hợp hơn?

Service result cache phù hợp với immutable DTO, aggregation hay projection từ nhiều nguồn. Có thể đặt key theo tenant, locale, currency, filter, schema version; thiết kế TTL và invalidation theo business dependency.

Lưu ý `@Cacheable` HIT có thể bỏ qua toàn bộ method body. Nếu chỉ kiểm tra **authorization bên trong method cacheable**, hit path có thể bỏ qua kiểm tra quyền. Cần authorization trước khi vào cache và trusted key scope.

### 13.4. Hai annotation @Cacheable có tên giống nhưng không cùng semantics

~~~java
@jakarta.persistence.Cacheable        // Entity eligibility của JPA.
@Entity
public class Country {
    @Id private String code;
}
~~~

~~~java
@org.springframework.cache.annotation.Cacheable("countryDto")
public CountryDto getCountry(String code) {
    return countryRepository.fetchDto(code);
}
~~~

JPA `@Cacheable` không tạo Spring RedisCacheManager và Spring `@Cacheable` không tự bật Hibernate L2 entity region. Hãy dùng import rõ ràng và integration tests riêng nếu hai cơ chế cùng tồn tại.

### 13.5. Bật hai tầng không tự tốt hơn

Nếu Redis DTO cache đã HIT 99% traffic, Hibernate L2 chỉ phục vụ phần ít còn lại; thêm tầng có thể tăng RAM, GC và invalidation complexity hơn lợi ích SQL tiết kiệm.

| Workload | L1 | Hibernate L2 | Spring/Redis result cache |
| --- | --- | --- | --- |
| Entity managed trong cùng transaction | Có sẵn | Không thay L1 | Thường không cần |
| Nhiều Session `findById` cùng entity | Riêng từng Session | Có thể hữu ích | Tùy endpoint |
| Query aggregation/search projection | Không cache toàn result mặc định | Query cache phải bật riêng | Có thể hữu ích |
| Public endpoint cực hot | Không đủ | Giảm source reads khi MISS | Redis/CDN gần use case |
| Entity cập nhật liên tục | Snapshot theo transaction | Cần cân nhắc churn/stale | TTL/invalidation chặt |
| Multi-JVM | Mỗi context riêng | Phụ thuộc provider | Redis shared khi được cấu hình |

Một writer đổi category có thể cần invalidate entity region, collection region, query results cache, Spring DTO list cache và HTTP/CDN representations. **Không có một annotation tự xóa tất cả**; owner của từng tầng phải được xác định rõ.

## 14. Đo Hibernate L2 bằng statistics và kết quả vận hành

### 14.1. Lấy thống kê đúng phạm vi

Với Hibernate và statistics enabled:

~~~java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long l2Hit = stats.getSecondLevelCacheHitCount();
long l2Miss = stats.getSecondLevelCacheMissCount();
long l2Put = stats.getSecondLevelCachePutCount();

long queryHit = stats.getQueryCacheHitCount();
long queryMiss = stats.getQueryCacheMissCount();
long prepared = stats.getPrepareStatementCount();
~~~

Đoạn mã lược imports `SessionFactory`/`Statistics`, bean và configuration. Các API/stats tùy Hibernate version. Counters của `SessionFactory` ở **một process**, không tự là số liệu của toàn cụm; nếu provider có metrics riêng cần phân biệt phạm vi của chúng.

### 14.2. L1 HIT không phải L2 HIT

Gọi `em.find(Product.class,42L)` hai lần trong **cùng EntityManager** có thể tránh SQL nhờ L1. Nó **không chứng minh** L2 được tra cứu, nên `getSecondLevelCacheHitCount()` có thể không tăng.

Muốn kiểm tra L2, cần hai persistence contexts độc lập, không chỉ hai lời gọi trên cùng object. Khi Spring DTO `@Cacheable` HIT, service method không chạy nên Hibernate L1/L2 cũng có thể không được hỏi.

### 14.3. Những metric cần theo dõi

| Nhóm | Chỉ số | Để trả lời |
| --- | --- | --- |
| Hibernate entity L2 | hit, miss, put theo SessionFactory/region | Entity state có được tái sử dụng? |
| Hibernate query cache | query hit/miss/put | Query cache có lợi thực? |
| Database/JDBC | SQL count, DB QPS, query p99, pool wait | Có giảm tải nguồn? |
| API | p50/p95/p99, timeout/5xx | Người dùng có nhanh hơn? |
| Local cache | entries, heap, GC pause, evictions | Có giữ quá nhiều object? |
| Distributed provider | RTT, error/retries, node skew | Cache cluster có ổn? |
| Consistency | stale reads, revision mismatch, invalidation lag | Có đúng và đủ mới? |
| Loader | in-flight loads, duplicate loads, fallback QPS | Có stampede khi MISS? |

Đừng lấy `SessionFactory` stats từ một JVM rồi tuyên bố hit rate toàn cụm, hoặc dùng raw product IDs làm metrics labels có cardinality cao. Có thể dùng Micrometer instrumentation phù hợp nhưng phải xác minh metric type/labels theo framework version.

### 14.4. Bài toán minh họa

~~~text
1.500 L2 lookups/s (giả định)
80% HIT -> 1.200 L2 HIT/s
20% MISS -> 300 L2 MISS/s

Nếu một HIT thay một SQL entity read,
    DB reads tránh được xấp xỉ 1.200/s.
~~~

Đây **không phải benchmark thực**. Query batch, L1 hits, JDBC joins, source retries hoặc Spring result cache có thể làm số DB queries khác. So SQL/prepared statement count, DB QPS và API p99 trên cùng workload thực.

### 14.5. Percentile cần đo trên API end-to-end

Một L2 cluster có HIT cao nhưng network/locking/deserialize chậm có thể làm p99 cao hơn DB query với index tốt. Đo histogram của **request path**, phân biệt warm/cold/failover; không cộng hay lấy trung bình p99 của từng JVM để thành p99 toàn cụm.

### 14.6. Freshness metrics phải độc lập hit rate

~~~text
Minh họa Product catalog:
    sau DB COMMIT rev11, không phục vụ rev10
    quá 30 giây trừ khi transaction snapshot được cho phép

Minh họa quyền truy cập:
    không được trả quyền đã bị thu hồi sau mốc xác nhận
~~~

Giới hạn là ví dụ, cần theo hợp đồng nghiệp vụ thật. Dùng commit-to-invalidation lag, revision mismatch và stale-read SLO; 99% HIT mà state stale vẫn là cache sai.

### 14.7. Khi nào nên tắt L2 hoặc query cache?

- Entry churn/eviction cao, hit thấp.
- Entity update nhiều hơn reuse.
- Provider lock contention/serialization tăng latency.
- Query cache quá nhiều parameter combinations hoặc invalidation liên tục.
- Heap/GC vượt budget.
- Không bảo đảm cross-node/external-writer correctness.
- Lợi ích DB QPS quá nhỏ so với complexity.

Có thể tắt theo region/query thay vì bỏ toàn bộ. Luôn thử trước/sau trên workload có độ mới tương đương và có rollback plan.

## 15. Kiểm thử đúng L2: ít nhất hai EntityManager và các transaction thật

### 15.1. Không dùng một EntityManager để “chứng minh” L2

Một bài test đơn giản:

~~~java
Product first = entityManager.find(Product.class, 42L);
Product again = entityManager.find(Product.class, 42L);
assertSame(first, again);
~~~

chủ yếu kiểm **identity map L1**, không chứng minh entity L2 provider chạy. Để đo L2, cần tạo **persistence contexts riêng** và so trước/sau SQL/stats, trong một Redis/cache region test được cô lập.

### 15.2. Khung integration test với hai persistence contexts

~~~java
@SpringBootTest
class HibernateL2IntegrationTest {
    @Autowired EntityManagerFactory emf;

    @Test
    void cachedProductIsReusableAcrossTwoEntityManagers() {
        long productId = 42L; // Fixture được tạo trước test.
        emf.getCache().evict(Product.class, productId);

        SessionFactory sf = emf.unwrap(SessionFactory.class);
        Statistics stats = sf.getStatistics();
        stats.clear(); // Chỉ reset stats trong test cô lập.

        EntityManager a = emf.createEntityManager();
        try {
            a.getTransaction().begin();
            Product first = a.find(Product.class, productId);
            assertNotNull(first);
            a.getTransaction().commit();
        } finally {
            if (a.getTransaction().isActive()) a.getTransaction().rollback();
            a.close();
        }

        EntityManager b = emf.createEntityManager();
        try {
            b.getTransaction().begin();
            Product second = b.find(Product.class, productId);
            assertNotNull(second);
            b.getTransaction().commit();
        } finally {
            if (b.getTransaction().isActive()) b.getTransaction().rollback();
            b.close();
        }

        assertTrue(stats.getSecondLevelCacheHitCount() >= 1L);
    }
}
~~~

Đây là **khung test**, cần imports, test fixture, provider L2 và `hibernate.generate_statistics`. Cách xử lý/khởi tạo transaction thực tế phụ thuộc JTA/resource-local/Spring test management. Không copy mà không điều chỉnh nếu ứng dụng dùng JTA-managed EntityManager. Khi provider cache entry chỉ sau transaction hoàn tất, hai transaction riêng như ví dụ giúp kiểm sự chia sẻ rõ hơn.

Đừng đặt `@Transactional` trực tiếp trên test method rồi cho rằng đã commit; Spring test thường rollback cuối test. Với event after-commit hoặc transaction-aware L2, cần một commit thực.

### 15.3. Test có thể thất bại dù mapping @Cacheable đúng

Các nguyên nhân thường gặp:

- `RegionFactory` chưa bật đúng; chỉ có L1.
- Provider không có vùng `catalog.product` hoặc cache region không được cấu hình.
- Entity mapping không cacheable theo `SharedCacheMode`/`@Cache`.
- Cache entry bị evict/expired giữa hai sessions.
- Test khác clear cùng region khi chạy song song.
- Transaction/read mode yêu cầu bypass cache.
- Hibernate statistics disabled nên counters không đáng tin.
- Query path dùng JPQL chưa bật query cache, không giống `findById`.
- L2 service chỉ local, còn test chạy trên hai JVM khác nhau.

Điều tra bằng statistics, SQL logs, provider region metrics và bean configuration; **không thay test thành một EntityManager dùng hai lần** để “làm cho HIT”.

### 15.4. Test Session A giữ dữ liệu cũ sau writer commit

~~~text
1. Session A bắt đầu và find Product42 rev10.
2. Session B bắt đầu, đổi Product42 -> rev11, COMMIT.
3. Session A find Product42 lần nữa.
4. Kiểm tra Session A có thể vẫn giữ managed rev10.
5. Tạo Session C mới, đọc theo consistency policy hiện hành.
6. Nếu A cần bản mới, thử refresh/clear trong transaction phù hợp.
~~~

Kỳ vọng không phải mọi Session lập tức thấy rev11, vì L1 và transaction isolation có semantics riêng. Hãy ghi rõ **read-your-writes, snapshot isolation, repeatable read hay freshness bound** của từng use case; đừng dùng một assertion vô điều kiện cho mọi isolation level.

### 15.5. Optimistic locking giữa hai writers

~~~text
T0: Session A đọc Product42 version=10
T1: Session B đọc Product42 version=10
T2: B sửa và COMMIT -> version=11
T3: A sửa trên version=10 rồi COMMIT
T4: A phải xử lý optimistic lock conflict theo DB/Hibernate,
    không ghi đè value rev11 tùy tiện
~~~

Với mapping `@Version` và write path phù hợp, Hibernate thường phát hiện conflict và phát sinh optimistic lock exception. Test commit/rollback, cache region sau conflict, và API retry policy có giới hạn; tránh retry vô hạn cho một transaction không idempotent.

### 15.6. Bulk update/native JDBC phải có test riêng

~~~text
1. Đọc Product42 để populate L2.
2. Thực hiện JDBC UPDATE ngoài Hibernate lên rev11.
3. Mở Session mới đọc Product42.
4. Xem L2 có còn rev10 do provider không biết external write.
5. Áp invalidation/revision check theo thiết kế.
6. Mở Session khác, xác minh rev11 và metrics.
~~~

Nếu ứng dụng update qua Hibernate HQL bulk operation, đừng giả định cùng kết quả với **JDBC ngoài ORM**: Hibernate có thể nhận biết query spaces và invalidation khác nhau. Mỗi đường ghi phải được thử đúng cơ chế.

### 15.7. Test multi-JVM và invalidation delivery

| Kịch bản | Thiết lập | Cần xác minh |
| --- | --- | --- |
| L2 local hai JVM | Mỗi node có provider local | Không nhầm local HIT thành shared HIT |
| Distributed provider | Node A populate, node B find | Có shared/coherent hit theo contract |
| Writer B commit | Node A giữ L2 entry cũ | Provider/event làm reader mới hợp lệ |
| Node C mất event | C offline khi B commit | Reconnect clear/replay/check revision |
| Duplicate event | Deliver event hai lần | Invalidation idempotent |
| Out-of-order events | rev12 đến trước rev11 | Không reintroduce rev11 sau rev12 |
| Cache failover | Provider restart/partition | Fallback bounded, không mất nghiệp vụ |
| External writer | SQL từ dịch vụ khác | L2 không stale ngoài bound |
| Query cache after update | Query result đã cache | Timestamp/invalidation không trả membership cũ |
| Collection membership update | Product chuyển category | Old/new owner collections nhất quán |

Một integration test trong một `@SpringBootTest` với hai threads chưa chứng minh multi-process sharing; cần hai process/context/containers riêng tùy mục tiêu.

### 15.8. Race test bằng barrier để ép thứ tự

Một ví dụ khung test với `CountDownLatch`:

~~~java
CountDownLatch oldReadComplete = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Loader hoặc cache adapter test:
long observedGeneration =
    cacheCoordinator.currentGeneration(42L);

ProductSnapshot old = source.loadProductSnapshot(42L);
oldReadComplete.countDown();

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}

boolean accepted =
    cacheCoordinator.putIfGenerationMatches(
        42L, observedGeneration, old);
~~~

Thread điều phối:

~~~text
1. Chờ oldReadComplete.
2. Writer COMMIT Product42 rev11 và advance generation/invalidate.
3. Cho allowPublish.countDown().
4. Kỳ vọng accepted=false theo guarded-put contract.
5. Reader tiếp theo không lấy rev10 ngoài freshness bound.
~~~

`cacheCoordinator` không phải API mặc định của Hibernate; đó là **adapter kiểm thử** nếu hệ bạn triển khai version-aware cache. Khi chỉ dùng ORM L2 provider, thay bài test bằng transaction/concurrency tests đúng provider API để xem cơ chế `READ_WRITE` có đáp ứng contract thực hay không; không giả định Hibernate exposed một `putIfGenerationMatches` public API.

### 15.9. Cách dùng Cache API để evict entity trong test/operation

~~~java
Cache jpaCache = entityManagerFactory.getCache();
jpaCache.evict(Product.class, 42L);
~~~

`jakarta.persistence.Cache` dùng để evict entity cache entry tương ứng theo provider. Đó **không phải `org.springframework.cache.Cache`**. Nếu L2 provider phân tán, phải xác minh hiệu lực giữa nodes. Đừng gọi `evictAll()` cho toàn bộ entity cache production chỉ để cập nhật một product; nhiều cache MISS đồng thời có thể làm DB bị flood.

### 15.10. Test result cache và entity cache riêng

1. Gọi `find(Product,42)` bằng hai Session → kiểm **entity L2**.
2. Gọi một JPQL query cacheable hai lần bằng sessions khác nhau → kiểm **query cache**.
3. Thay `categoryId` của Product trong transaction commit → kiểm query result membership và collection cache.
4. Gọi service có Spring `@Cacheable` → kiểm **DTO cache** và security.
5. Tắt từng tầng để xem số SQL/HIT ở tầng khác thay đổi thế nào.

Bằng cách tách phép đo, bạn tránh kết luận sai “bật Hibernate L2 giảm 90% SQL” trong khi phần lớn hiệu quả đến từ Redis DTO cache hoặc chính L1 của một transaction dài.

## 16. Runbook, bài thực hành tổng hợp và câu hỏi tự đánh giá

### 16.1. Runbook: gặp API stale hoặc Hibernate L2 HIT thấp

Khi production có độ trễ tăng hoặc entity state bị stale, phân loại theo thứ tự:

~~~mermaid
flowchart TD
    A["API chậm / dữ liệu cũ"] --> B{"Là HIT của cache tầng nào?"}
    B -- "Spring DTO / CDN" --> C["Kiểm key, TTL, event invalidation của tầng đó"]
    B -- "Hibernate L1" --> D["Kiểm transaction scope, refresh/clear, isolation"]
    B -- "Hibernate L2" --> E{"L2 HIT/MISS và revision?"}
    E -- "HIT nhưng stale" --> F["Xem external writers, multi-node coherence, cache strategy"]
    E -- "MISS nhiều" --> G["Xem region config, TTL, eviction, query access pattern"]
    F --> H["Kiểm version, after-commit, event lag, source consistency"]
    G --> I["Kiểm capacity, hot set, SQL count và source limit"]
~~~

**Bước 1 — Phân biệt các tầng:** xem request có qua Spring `@Cacheable`/Redis DTO không, có Hibernate Session nào được mở không, L1 có sẵn entity hay không. Nếu method không chạy do Spring HIT, Hibernate statistics không thể giải thích response đó.

**Bước 2 — Kiểm cấu hình:** provider/RegionFactory, entity annotations, `SharedCacheMode`, region name, query cache flag, JPA cache hints, statistics và TTL. Trên multi-node, kiểm topology, node đang lỗi và serialization compatibility.

**Bước 3 — Kiểm freshness:** DB revision, thời điểm commit, writer path (ORM, JDBC, ETL, service khác), invalidation lag, L1 lifetime và query/collection dependency. Phải biết dữ liệu cũ ở L1, L2 hay một DTO cache khác.

**Bước 4 — Bảo vệ nguồn:** nếu cache purge/eviction tạo MISS burst, áp concurrency/rate limit, single-flight khi phù hợp, timeout/retry budget và bounded preload. Không `evictAll()` toàn hệ trong lúc DB đã quá tải.

**Bước 5 — Khắc phục và đo lại:** sửa owner invalidation, region concurrency strategy, mapping/cache key hoặc source read; đo p95/p99, DB QPS, stale-read rate và memory/GC trước khi tuyên bố khắc phục.

### 16.2. Bài thực hành: ứng dụng quản lý sản phẩm nhiều phiên

Xây một Spring Boot service với JPA/Hibernate và nguồn DB:

~~~text
Product(id, tenantId, name, categoryId, version)
Category(id, name)
Category.products (association)

GET   /products/{id}
GET   /categories/{id}/products
PATCH /products/{id}/name
PATCH /products/{id}/category
POST  /products/bulk-deactivate
~~~

Ứng dụng có hai JVM để kiểm thử. Database là source of truth. Các dịch vụ có thể truy cập entity bằng `findById`, JPQL list queries và DTO endpoints. Đặt ra business freshness contract trước khi bật caching.

### 16.3. Các nhiệm vụ thực hành

1. **Baseline:** tắt Hibernate L2 và Spring result cache; đo số `SELECT`, DB QPS, API p95/p99 với hot key và cold key.
2. **L1:** trong một `EntityManager`, đọc Product42 hai lần; chứng minh cùng managed instance. Mở `EntityManager` khác và giải thích vì sao không có L1 chung.
3. **Bật L2:** dùng RegionFactory/provider tương thích, opt-in `Product` và `Country`, đặt region/strategy phù hợp. Không mặc định bật query cache.
4. **Đo hai phiên:** Session A đọc Product42 để populate, đóng/commit; Session B đọc cùng ID và đo L2 HIT/statements.
5. **READ_ONLY:** dùng reference Country ít đổi; kiểm điều gì xảy ra khi cố thay đổi nó.
6. **READ_WRITE + @Version:** chạy hai writers đồng thời trên Product42, kiểm optimistic-lock conflict và vùng L2 sau rollback/commit.
7. **Long Session:** A giữ Product rev10 trong L1, B commit rev11, A đọc lại; kiểm vì sao L1 vẫn có thể stale và cách refresh hợp lệ.
8. **Query cache:** bật có chọn lọc cho category query với cùng parameters; đo query cache hit và entity L2 hydration, thay category rồi kiểm membership.
9. **Collection cache:** cache association phù hợp, thay product từ category cũ sang mới, kiểm hai owner collections sau commit.
10. **Bulk update:** dùng JPQL bulk và JDBC external writer trong các test riêng; xác minh cái nào được Hibernate invalidate và cái nào cần event/evict thủ công.
11. **Multi-node:** so local L2 độc lập với distributed L2 provider nếu có; chạy writer trên A và reader trên B.
12. **Event loss:** ngắt invalidation subscriber B lúc A commit; xác định reconnect clear/replay/version watermark để không stale ngoài SLO.
13. **Cache stampede:** 100 request đồng thời đến hot entity vừa evicted, đo DB pool wait/duplicate loads; thêm source budget và giải thích phạm vi local/distributed single-flight.
14. **Capacity:** thay số entry, TTL, value size; đo L1 heap, L2 memory, GC, evictions và p99.
15. **Spring DTO layer:** thêm `@Cacheable` cho ProductCard, chứng minh Spring HIT có thể bỏ qua Hibernate L2; thiết kế invalidation khi Product đổi.
16. **Báo cáo quyết định:** chọn entity/query/collection cache regions nào giữ, regions nào tắt và tại sao, dựa trên số đo lẫn correctness.

### 16.4. Bảng kết quả nên điền bằng dữ liệu thực

| Metric | L1 only | L1 + Hibernate L2 | L1 + L2 + query cache | Spring DTO cache bổ sung |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Đo | Đo | Đo | Đo |
| SQL prepared statements/s | Đo | Đo | Đo | Đo |
| DB read QPS/query p99 | Đo | Đo | Đo | Đo |
| Hibernate L2 HIT/MISS/PUT | Không áp dụng | Đo | Đo | Đo |
| Query cache HIT/MISS | Không áp dụng | Không áp dụng | Đo | Đo |
| Spring DTO HIT/MISS | Không áp dụng | Không áp dụng | Không áp dụng | Đo |
| Cache memory/evictions | Đo L1 | Đo | Đo | Đo |
| JVM heap/GC pause | Đo | Đo | Đo | Đo |
| Commit→invalidation lag | Không áp dụng | Đo | Đo | Đo |
| Stale-read violations | Đo | Đo | Đo | Đo |
| Timeout/5xx/fallback QPS | Đo | Đo | Đo | Đo |
| Estimated infrastructure cost | Đo | Đo | Đo | Đo |

Không điền các con số giả định trong bài như kết quả benchmark. Giữ cùng workload/hot-key distribution, transaction isolation, source DB, số JVM, TTL và error policy; đo riêng cold start, warm steady-state, update burst và cache outage.

### 16.5. Những câu hỏi tự kiểm tra

- L1 nằm ở `EntityManager` hay `SessionFactory`?
- Hai Session cùng JVM có tự dùng chung L1 không?
- L2 có chia sẻ cùng một managed Java object giữa hai Session không?
- Bật `hibernate.cache.use_second_level_cache=true` có tự tạo provider đúng không?
- `@Cacheable` của JPA khác Spring Cache như thế nào?
- Entity L2 cache và query results cache giữ những loại dữ liệu gì?
- Vì sao query cache HIT vẫn có thể phải load entities từ DB?
- JPQL SELECT có mặc định dùng query cache chỉ vì entity cache bật không?
- Entity `@Version` bảo vệ lost update và L2 strategy bảo vệ chuyện gì khác nhau?
- Khi Session B commit rev11, Session A đã có rev10 trong L1 có tự refresh không?
- `READ_ONLY` có phù hợp Product được cập nhật hằng giờ không?
- `READ_WRITE` có tạo distributed ACID transaction giữa DB và cache không?
- `NONSTRICT_READ_WRITE` nên dùng khi freshness contract như thế nào?
- Vì sao `TRANSACTIONAL` cần provider phù hợp thay vì bật bằng tên?
- Bulk JPQL update, native SQL và JDBC external write khác đường ORM dirty checking ra sao?
- Khi Product chuyển category, xóa `Product#42` có đủ invalidation mọi query/collection cache không?
- Tại sao cache provider local không tự coherent giữa ba JVM?
- Redis Pub/Sub có replay event cho subscriber offline không?
- RedisCacheManager của Spring có tự làm Hibernate L2 provider không?
- Đo hai `em.find` trong cùng EntityManager có đủ chứng minh L2 hit không?
- Vì sao Spring DTO cache HIT có thể khiến Hibernate L2 stats gần như không đổi?
- TTL và max size có thay thế consistency/invalidation sau commit không?
- Query cache với hàng nghìn combinations filter/page/sort có chắc tiết kiệm DB không?
- Cơ chế nào bảo vệ read-after-write và dữ liệu quyền truy cập vừa bị thu hồi?
- Những chỉ số nào chứng minh L2 thực sự giảm SQL/DB QPS và API p99 mà không tăng stale reads?

**Kết luận:** Trong **Cache truy vấn**, **L1** thuộc từng persistence context, còn **L2 của Hibernate** giúp chia sẻ cached entity/collection state giữa nhiều Session theo `SessionFactory` và provider được chọn; **query cache** là cơ chế khác, không tự thay thế entity cache. Phối hợp nhiều phiên đúng nghĩa đòi hỏi hiểu identity và transaction boundaries, lựa chọn concurrency strategy, `@Version`, tác động của bulk/native/external writes, multi-JVM coherence và sự khác nhau giữa Hibernate L2 với Spring `@Cacheable`/Redis/Caffeine. Chỉ khi đo **entity L2 HIT/MISS, SQL/DB QPS, API p95/p99, memory và freshness** trên workload thật, DATA_CACHING mới giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**.
