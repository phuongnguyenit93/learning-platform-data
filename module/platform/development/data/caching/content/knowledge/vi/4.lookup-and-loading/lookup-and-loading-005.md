# Nạp theo từng khóa và nạp hàng loạt

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả luồng **đọc từng khóa** (*single-key lookup/loading*) và **đọc, nạp nhiều khóa** (*multi-key/bulk loading*) khi sử dụng cache-aside.
- Phân biệt cache hit toàn phần, miss toàn phần và **partial hit** trong một yêu cầu gồm nhiều khóa.
- Viết thuật toán chỉ truy vấn nguồn cho **những khóa còn thiếu**, gộp truy vấn theo lô và trả kết quả đúng theo thứ tự đầu vào.
- Phân biệt **bulk loading**, **pipelining**, **prefetch** và việc cache cả một danh sách dưới một khóa.
- Vận dụng Caffeine, Redis và Spring Cache, đồng thời kiểm soát giới hạn lô, TTL, eviction, lỗi, tính nhất quán và cache stampede.
- Đo lường khi nào nạp hàng loạt thực sự giảm độ trễ và tải nguồn dữ liệu.

## 1. Nạp cache là làm gì?

Trong module **DATA_CACHING**, mục đích của cache là giảm độ trễ và tải lên cơ sở dữ liệu hoặc dịch vụ nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Dữ liệu cache thường được lấy theo cơ chế *lazy loading*: chỉ tải từ nguồn khi có request cần và key chưa tồn tại hoặc đã hết hiệu lực.

Một lần tra cứu có ba trường hợp chính:

| Trạng thái | Kết quả trong cache | Hành động điển hình |
| --- | --- | --- |
| **Hit** | Có giá trị còn hiệu lực theo chính sách cache | Trả bản sao; không cần gọi nguồn |
| **Miss** | Chưa có key, đã hết hạn hoặc đã bị eviction | Đọc nguồn; nếu hợp lệ thì đưa kết quả vào cache |
| **Dữ liệu có nhưng stale** | Entry chưa hết TTL nhưng nguồn đã thay đổi | Phải áp dụng hợp đồng độ mới/invalidation; hit không chứng minh giá trị đúng |

Với một khóa, ta có thể áp dụng thuật toán đơn giản:

```text
readOne(key):
    cached = cache.get(key)
    if cached tồn tại:
        return cached
    value = source.loadOne(key)
    if value đủ điều kiện cache:
        cache.put(key, value, ttl)
    return value
```

Đối với danh sách 100 khóa, nếu lặp lại `readOne` 100 lần mà bỏ qua khả năng gom truy vấn, một request có thể phát sinh hàng chục lệnh gọi cache và nguồn. Đó là lý do cần học **nạp theo từng khóa** và **nạp hàng loạt** như hai cách thiết kế đường đọc.

## 2. Hai chiến lược tra cứu: từng khóa và hàng loạt

### 2.1. Nạp theo từng khóa

Một request cần một đối tượng, ví dụ `GET /products/42`:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Product API
    participant K as Cache
    participant D as Database
    C->>A: GET product 42
    A->>K: GET product:42
    alt Cache hit
        K-->>A: Product 42
    else Cache miss
        K-->>A: Không có
        A->>D: SELECT ... WHERE id = 42
        D-->>A: Product 42
        A->>K: PUT product:42
    end
    A-->>C: Product 42
```

**Ưu điểm:** dễ hiểu, đơn giản hóa xử lý lỗi theo khóa, phù hợp với truy cập độc lập hoặc không nhiều khóa trong một yêu cầu. Với cache local, chi phí lookup từng key thường nhỏ.

**Giới hạn:** khi một request cần nhiều đối tượng, từng miss có thể dẫn tới một truy vấn cơ sở dữ liệu riêng. Đây là biến thể của vấn đề **N+1 queries**. Ví dụ 40 sản phẩm đều miss có thể tạo 40 câu truy vấn `SELECT ... WHERE id = ?` dù nguồn hỗ trợ `WHERE id IN (...)`.

### 2.2. Nạp hàng loạt

Một request cần nhiều sản phẩm, ví dụ `GET /products?ids=11,12,13,14,15`. Thay vì tải tất cả ở nguồn, ứng dụng tra cứu nhiều key rồi **chỉ tải phần chưa có**:

```mermaid
flowchart TD
    A[Danh sách ID đầu vào] --> B[Chuẩn hóa, giới hạn, loại trùng để lookup]
    B --> C[Đọc nhiều key từ cache]
    C --> D{Còn key miss?}
    D -->|Không| H[Ghép và trả kết quả theo thứ tự đầu vào]
    D -->|Có| E[Đọc nguồn theo lô cho những key miss]
    E --> F[Kiểm tra kết quả, nạp các value hợp lệ]
    F --> H
```

Giả sử request cần `[11, 12, 13, 14, 15]` nhưng cache đã có `[11, 13, 15]`:

| Tập key | Giá trị | Hành động |
| --- | --- | --- |
| Request đầu vào | 11, 12, 13, 14, 15 | Giữ thứ tự gốc để tạo response |
| Cache hit | 11, 13, 15 | Dùng giá trị đang có |
| Cache miss | 12, 14 | Gộp thành một lần đọc nguồn |
| Kết quả nguồn | 12, 14 (nếu có thật) | Nạp cache riêng từng key |
| Response | 11, 12, 13, 14, 15 | Ghép lại theo hợp đồng đầu ra |

**Bulk loading không có nghĩa luôn nạp toàn bộ danh sách.** Nếu đã có 80% key, truy vấn nguồn cho đủ 100% có thể lãng phí tài nguyên và làm tăng nguy cơ ghi đè bản sao mới hơn.

### 2.3. So sánh nhanh

| Tiêu chí | Nạp từng khóa | Nạp hàng loạt |
| --- | --- | --- |
| Đơn vị yêu cầu | Một key | Nhiều key |
| Cache hit/miss | Theo một key | Theo từng key, có partial hit |
| Đọc nguồn khi miss | Một lệnh cho mỗi key nếu dùng vòng lặp đơn giản | Có thể một truy vấn cho nhiều key miss |
| Thứ tự đầu vào | Ít liên quan | Cần khôi phục thứ tự và cả key trùng |
| Lỗi/không tồn tại | Xử lý theo key | Có thể một phần thành công, một phần không tìm thấy |
| Rủi ro | N+1 khi gọi nhiều lần | Lô quá lớn, chờ phần tử chậm nhất, quá tải bộ nhớ hoặc nguồn |
| Phù hợp | Chi tiết một đối tượng, lookup riêng lẻ | Danh sách sản phẩm, hồ sơ theo nhiều ID, tra cứu tham chiếu |

## 3. Những khái niệm gần nhau nhưng khác nhau

| Khái niệm | Ý nghĩa thực tế |
| --- | --- |
| **Bulk lookup** | Đọc nhiều key từ cache trong cùng một thao tác logic, ví dụ Redis `MGET` hoặc Caffeine `getAllPresent`. |
| **Bulk source loading** | Nguồn có API/câu truy vấn lấy nhiều đối tượng, ví dụ `SELECT ... WHERE id IN (...)`. |
| **Batching** | Gom nhiều yêu cầu nhỏ thành một lô; lô có thể được hình thành từ một request hoặc một cửa sổ thời gian. |
| **Pipelining** | Gửi nhiều lệnh tới cache mà không chờ phản hồi từng lệnh, giảm số vòng trao đổi mạng; mỗi lệnh vẫn là lệnh riêng. |
| **Prefetch/warm-up** | Chủ động nạp dữ liệu trước khi request cần, dựa trên dự đoán hoặc danh sách key đã biết. |
| **Cache một danh sách** | Lưu toàn bộ kết quả `[11,12,13]` dưới một key như `list:11,12,13`; khác với nạp từng sản phẩm vào các key riêng. |

Đặc biệt, **Redis MGET** có thể giảm lượt trao đổi với Redis nhưng không tự động làm giảm số truy vấn database: phần miss vẫn phải được gom thành một truy vấn nguồn. Ngược lại, ứng dụng có thể dùng nhiều lệnh `GET` qua pipeline rồi thực hiện một truy vấn nguồn duy nhất. Hãy đo cả số lượt gọi cache lẫn số lượt gọi database.

Việc cache nguyên một danh sách dưới một key chỉ hợp lý khi danh sách được yêu cầu lặp lại gần như nguyên vẹn. Với tập ID tùy ý, thứ tự hoặc tổ hợp khác nhau có thể tạo vô số key và làm invalidation phức tạp. Cache từng thực thể thường tăng khả năng tái sử dụng giữa các request, nhưng cần ghép kết quả và xử lý partial hit.

## 4. Thiết kế thuật toán nạp hàng loạt đúng

Một quy trình vững chắc cần xử lý **trùng key, thứ tự, không tìm thấy, lỗi và giới hạn lô**. Đề xuất:

1. **Kiểm tra input:** xác thực tenant/quyền đọc, loại ID không hợp lệ, đặt số lượng ID tối đa cho request (ví dụ 200 ID, tùy SLA).
2. **Giữ danh sách gốc:** response có thể cần giữ đúng thứ tự và cả ID xuất hiện nhiều lần.
3. **Loại trùng chỉ để lookup:** `[2, 2, 5, 7]` cần đọc cache/nguồn cho 3 key, nhưng output vẫn có 4 vị trí nếu API đã cam kết như vậy.
4. **Đọc cache hàng loạt:** kết quả là map từ key sang value, không được giả định mọi key đều có mặt.
5. **Tìm miss:** lấy hiệu giữa các key yêu cầu và key thực sự hit.
6. **Gom truy vấn nguồn:** gửi **chỉ những key miss**, chia nhỏ nếu vượt ngưỡng của driver, database hoặc service nguồn.
7. **Phân loại kết quả:** có record thì có thể put vào cache; key không tồn tại phải được xử lý rõ ràng, không tự tạo value giả.
8. **Ghép response:** khôi phục thứ tự theo danh sách đầu vào; phân biệt ID không tồn tại với lỗi mạng/nguồn.
9. **Đo và giới hạn cạnh tranh:** quan sát hit ratio, số miss, kích thước lô và số lần đọc nguồn.

### Ví dụ Java với Caffeine: gom miss thành một lần đọc nguồn

Đoạn code sau minh họa **cache-aside** cho một request nhiều sản phẩm cùng tenant. Giả sử `ProductRepository.findByTenantAndIds` trả về danh sách `ProductView` được phép đọc của tenant và không cam kết thứ tự. Phần xác thực người gọi được thực hiện ở lớp API trước khi gọi service.

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.util.*;

record ProductKey(String tenantId, long productId) {}
record ProductView(long id, String name) {}

interface ProductRepository {
    List<ProductView> findByTenantAndIds(
        String tenantId, Collection<Long> ids
    );
}

final class ProductLookupService {
    private final Cache<ProductKey, ProductView> cache;
    private final ProductRepository repository;

    ProductLookupService(
            Cache<ProductKey, ProductView> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    // Mỗi phần tử đầu ra tương ứng một ID đầu vào;
    // Optional.empty() có nghĩa là không tìm thấy tại nguồn.
    List<Optional<ProductView>> findMany(
            String tenantId, List<Long> ids) {
        if (tenantId == null || tenantId.isBlank()
                || ids == null || ids.size() > 200
                || ids.contains(null)) {
            throw new IllegalArgumentException("Invalid lookup request");
        }
        if (ids.isEmpty()) {
            return List.of();
        }

        List<ProductKey> requested = ids.stream()
            .map(id -> new ProductKey(tenantId, id))
            .toList();
        Set<ProductKey> unique = new LinkedHashSet<>(requested);

        // Hit: chỉ những key đang có trong cache.
        Map<ProductKey, ProductView> found =
            new HashMap<>(cache.getAllPresent(unique));

        List<Long> missingIds = unique.stream()
            .filter(key -> !found.containsKey(key))
            .map(ProductKey::productId)
            .toList();

        if (!missingIds.isEmpty()) {
            // Một truy vấn nguồn cho phần miss của request.
            List<ProductView> rows =
                repository.findByTenantAndIds(tenantId, missingIds);

            Map<ProductKey, ProductView> loaded = new HashMap<>();
            Set<Long> requestedMissing = new HashSet<>(missingIds);
            for (ProductView row : rows) {
                if (!requestedMissing.contains(row.id())) {
                    throw new IllegalStateException("Unexpected source row");
                }
                loaded.put(new ProductKey(tenantId, row.id()), row);
            }

            cache.putAll(loaded);
            found.putAll(loaded);
        }

        // Khôi phục thứ tự và các ID lặp trong đầu vào.
        return requested.stream()
            .map(key -> Optional.ofNullable(found.get(key)))
            .toList();
    }
}
```

Trong ví dụ:

- `getAllPresent` **chỉ đọc các entry đang có**, không tự gọi database.
- Chỉ những ID còn thiếu mới được gửi tới `findByTenantAndIds`.
- Kết quả nguồn được ánh xạ theo ID, vì `SELECT ... IN (...)` **không đảm bảo thứ tự** giống input.
- `Optional.empty()` thể hiện “không tìm thấy”, nhưng **không dùng để nuốt lỗi nguồn**. Nếu repository timeout hoặc bị lỗi, lỗi phải được xử lý theo hợp đồng API.
- `cache.putAll` chỉ nạp entry tìm thấy, nên ID không có trong database có thể bị lookup lại ở request kế tiếp.
- Cách này dành cho **lô nhỏ được giới hạn**. Một yêu cầu vài nghìn ID cần chia lô hoặc một giao thức truy xuất khác.

**Giới hạn cạnh tranh:** chuỗi thao tác `getAllPresent → loadMany → putAll` ở trên **không nguyên tử với các request khác**. Hai request đồng thời có thể cùng truy vấn một ID miss; một request đang đọc giá trị cũ cũng có thể ghi cache sau khi luồng cập nhật đã invalidation. Với key cần bảo đảm mạnh hơn, phải bổ sung điều phối single-flight/khóa, kiểm tra version và thao tác ghi có điều kiện, hoặc xác minh trực tiếp ở nguồn cho quyết định nghiệp vụ.

## 5. Caffeine: chọn API nạp một key và nhiều key

Caffeine là cache trong bộ nhớ của JVM; phù hợp khi lookup nhanh và độ trễ mạng tới cache cần gần bằng không. Những API quan trọng:

| API Caffeine | Hành vi |
| --- | --- |
| `Cache.getIfPresent(key)` | Chỉ đọc key nếu có; không tự nạp |
| `Cache.get(key, mappingFunction)` | Lấy key hoặc thực hiện tính toán để nạp khi miss; cơ chế của Caffeine giúp tránh nhiều tính toán đồng thời cho **cùng key** trong trường hợp thông thường |
| `Cache.getAllPresent(keys)` | Trả map các key đang có, **không truy cập nguồn** |
| `Cache.putAll(map)` | Đưa nhiều entry đã tải vào cache |
| `LoadingCache.get(key)` | Nạp một key theo `CacheLoader.load` khi miss |
| `LoadingCache.getAll(keys)` | Nếu loader hỗ trợ `loadAll`, có thể nạp các key miss theo một lô |

### Dùng CacheLoader hỗ trợ nạp lô

Khi mọi key thuộc **một tenant được cố định ở phạm vi cache này**, có thể minh họa loader như sau:

```java
LoadingCache<Long, ProductView> productCache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .build(new CacheLoader<Long, ProductView>() {
            @Override
            public ProductView load(Long id) {
                return repository.findOne(id).orElse(null);
            }

            @Override
            public Map<? extends Long, ? extends ProductView> loadAll(
                    Set<? extends Long> ids) {
                return repository.findAll(ids).stream()
                    .collect(Collectors.toMap(
                        ProductView::id,
                        Function.identity()));
            }
        });

Map<Long, ProductView> result = productCache.getAll(List.of(11L, 12L, 13L));
```

Đoạn code giả định đã có các import Caffeine, `CacheLoader`, `LoadingCache`, `Duration`, `List`, `Map`, `Set`, `Collectors`, `Function` và repository với API tương ứng. Nó **chỉ minh họa logic loader**; trong hệ thống nhiều tenant, **không dùng ID đơn lẻ làm key** nếu cùng ID có thể khác dữ liệu theo tenant. Khi đó phải dùng key gồm tenant và xử lý gom lô theo tenant ở lớp nguồn.

Những điều cần kiểm tra khi thiết kế loader:

- Nếu chỉ định nghĩa `load(key)` mà **không override `loadAll(keys)`**, đừng mặc định `getAll` tương đương một câu SQL duy nhất. Caffeine có thể phải nạp các key còn thiếu qua cơ chế từng key.
- `loadAll` có thể trả map **thiếu các key không tồn tại**; application cần xác định cách biểu diễn kết quả thiếu.
- Loader có thể ném ngoại lệ nếu nguồn lỗi; **ngoại lệ không tương đương “ID không tồn tại”**.
- Giới hạn kích thước danh sách truyền vào `getAll`; vẫn phải cấu hình `maximumSize` hoặc `maximumWeight`, TTL và theo dõi thống kê.
- Với request đồng thời, bulk loader không tạo một transaction chung cho toàn bộ key, không tự bảo đảm mọi value đến từ cùng một snapshot database.

Nếu nhu cầu nạp lô phức tạp, mô hình `Cache.getAllPresent + repository.findMany + Cache.putAll` có ưu thế là tách rõ từng bước. Ngược lại, `LoadingCache.getAll` thuận tiện nếu logic nạp hàng loạt có thể nằm gọn trong `CacheLoader`.

## 6. Redis: MGET, pipeline và ghi TTL theo từng key

Khi nhiều instance cùng cần chia sẻ cache, Redis có thể giảm số bản sao local và đơn giản hóa phạm vi invalidation. Với value kiểu string, Redis cung cấp `MGET`:

```redis
MGET product:v2:t9:11 product:v2:t9:12 product:v2:t9:13
```

Kết quả gồm một phần tử cho **mỗi key theo thứ tự yêu cầu**; key thiếu được biểu diễn bằng `nil`. Ứng dụng phải ghép các phần tử trả về với key gốc rồi xác định phần miss.

Ví dụ:

```text
MGET [key11, key12, key13]
  -> [value11, nil, value13]
missing = [key12]
source.findMany([12]) -> value12
SET key12 value12 EX 120
response = [value11, value12, value13]
```

**Một số điểm cần phân biệt:**

1. `MGET` đọc được nhiều key kiểu string trong **một lệnh Redis**, nhưng không gom truy vấn database cho phần miss nếu ứng dụng vẫn lặp gọi nguồn từng key.
2. `MSET` ghi nhiều key nhưng **không cấu hình TTL riêng cho từng entry**. Muốn mỗi entry có TTL, có thể gửi nhiều lệnh `SET key value EX seconds` qua pipeline, hoặc dùng cách ghi có TTL phù hợp với client.
3. **Pipelining** giảm thời gian round trip khi gửi nhiều lệnh. Nó **không khiến các lệnh trở thành một transaction nguyên tử**, và không tự giải quyết race với writer khác.
4. Trong **Redis Cluster**, multi-key command như `MGET` yêu cầu các key thuộc cùng hash slot. Key ở các slot khác nhau có thể gây lỗi `CROSSSLOT`; thư viện client có thể tự chia yêu cầu theo node/slot nếu hỗ trợ. Không tự giả định mọi `MGET` sẽ chạy trong một lệnh trên toàn cluster.
5. Dùng hash tag để đưa tất cả key cùng slot có thể giải quyết yêu cầu multi-key của một số command nhưng **dễ tạo hot shard** nếu gom quá nhiều key. Cần quyết định theo phân bố traffic thực tế.
6. Đừng gửi một danh sách không giới hạn vào `MGET`: kích thước request/response, CPU và chi phí serialization có thể làm tăng độ trễ cho các client khác.

Với Redis, nhiều batch có thể cần phân theo shard hoặc chia nhỏ theo ngưỡng số key/byte. Những ngưỡng như 100–500 key/lô chỉ nên được xem là **điểm khởi đầu thử nghiệm**, không phải quy tắc cố định. Đo payload p95/p99 và thời gian xử lý trước khi chốt hạn mức.

## 7. Spring Cache: một method nhận List không tự động là bulk loader

Trong Spring, `@Cacheable` mặc định cache **kết quả của một lời gọi method** theo key xác định bởi method và đối số. Ví dụ:

```java
@Cacheable(cacheNames = "productById",
           key = "#tenantId + ':' + #id")
public ProductView getOne(String tenantId, Long id) {
    return productRepository.findOne(tenantId, id);
}
```

Method này phục vụ lookup một đối tượng. Nếu tạo method `getMany(List<Long> ids)` và đặt `@Cacheable` lên method ấy, Spring có thể cache **toàn bộ list trả về dưới một key của lời gọi**, thay vì tự phân tách thành các entry `productById` riêng:

```java
// Minh họa kiểu cache theo cả tập đầu vào:
@Cacheable(cacheNames = "productList", key = "#tenantId + ':' + #ids")
public List<ProductView> getMany(String tenantId, List<Long> ids) {
    return repository.findMany(tenantId, ids);
}
```

Với cách trên, `[11,12]` và `[12,11]` có thể thành hai key khác nhau; một thay đổi của sản phẩm 11 có thể ảnh hưởng nhiều danh sách. Nếu ý định là **một entry cho mỗi sản phẩm**, hãy xây dựng đường batch riêng dùng provider API (Caffeine `getAllPresent/putAll`, Redis `MGET`/pipeline) hoặc một abstraction hỗ trợ multi-key, rồi gom phần miss ở repository.

Gọi `getOne` lặp qua danh sách không tự biến thành một câu truy vấn nguồn. Hơn nữa, các annotation cache dựa trên Spring proxy có giới hạn **self-invocation**: lời gọi nội bộ giữa các method cùng bean có thể không đi qua cache advice. Do đó cần xem đúng đường gọi thực tế thay vì dựa vào tên annotation.

Spring Cache không tự quyết định tất cả chính sách TTL, eviction và max entries; những việc này phụ thuộc `CacheManager` và provider. Cần đảm bảo key sinh ở đường batch và đường single-key có **cùng namespace, schema, ngữ cảnh tenant và serialization** nếu chúng cùng chia sẻ một nhóm entry.

## 8. Thiết kế batch ở nguồn: không chỉ gom network request

Một cache miss theo lô chỉ phát huy lợi ích khi hệ thống nguồn có API tải lô thực sự, chẳng hạn:

```sql
SELECT id, name, price
FROM product
WHERE tenant_id = :tenantId
  AND id IN (:missingIds);
```

Đây là cú pháp minh họa cho tham số binding của repository; phải truyền danh sách tham số đúng cách thay vì nối chuỗi SQL từ input. Nguồn có thể có giới hạn số tham số, kích thước câu truy vấn hoặc băng thông kết quả. Với input lớn, hãy chia lô và giới hạn số truy vấn đồng thời. Việc chia lô nên ưu tiên một thứ tự ổn định để dễ truy vết.

Ví dụ request cần 1.200 ID nhưng giới hạn thực nghiệm là 200 ID/lần:

```text
input: 1.200 ID
unique: 1.050 ID
cache hits: 650 ID
misses: 400 ID
source query batches: [200, 200]
```

Ứng dụng thực hiện **2 truy vấn nguồn**, không phải 1.200; đồng thời vẫn phải xử lý một phần ID không tồn tại. Tuy nhiên 2 lô có thể cần chạy tuần tự hoặc đồng thời có giới hạn theo năng lực nguồn; mở hàng nghìn truy vấn song song có thể khiến database mất ổn định.

Khi một truy vấn lô có một ID chậm bất thường, cả batch có thể đợi đến hạn timeout. Độ trễ của **request tổng hợp** thường chịu ảnh hưởng của phần chậm nhất. Vì vậy một lô lớn hơn chưa chắc nhanh hơn: hãy tìm điểm cân bằng giữa số round trip, kích thước payload, số connection và tail latency.

### Phải định nghĩa kết quả thiếu và lỗi từng phần

| Trường hợp | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Key không có trong cache | Cache miss | Thử nguồn |
| Nguồn xác nhận ID không tồn tại | Không tìm thấy dữ liệu | Theo API: `404`, `Optional.empty` hoặc vị trí `null` được quy định |
| Nguồn tạm lỗi/timeout | Không thể xác nhận giá trị | Trả lỗi phù hợp, fallback có điều kiện; **không giả vờ “không tồn tại”** |
| Một số ID không được phép truy cập | Vấn đề phân quyền | Chặn hoặc lọc theo hợp đồng; không lộ dữ liệu từ tenant khác |
| Batch lấy được một phần trước khi lỗi | Kết quả không hoàn chỉnh | Chọn chính sách all-or-nothing hoặc partial response được khai báo rõ |

**Negative caching:** nếu một ID không tồn tại được hỏi nhiều lần, có thể lưu sentinel “NOT_FOUND” với TTL ngắn hơn entry bình thường, nhưng cần phân biệt với lỗi nguồn. Giới hạn số negative entry để tránh bot tạo vô số ID ngẫu nhiên, gây tăng cardinality và eviction dữ liệu hữu ích.

## 9. Tính nhất quán khi nạp nhiều khóa

Ngay cả khi batch lookup giảm số truy vấn, dữ liệu được đọc tại các thời điểm khác nhau có thể **không thuộc cùng một snapshot nghiệp vụ**.

Ví dụ request cần giá 11 và 12:

1. Giá 11 đã nằm trong Redis từ T0.
2. Pricing cập nhật cả giá 11 và 12 trong transaction tại T1.
3. Request đọc Redis ở T2: giá 11 vẫn hit bản cũ, giá 12 miss và được tải giá mới.
4. Response trả một tập **trộn phiên bản**.

Nếu đây chỉ là màn hình tham khảo và hợp đồng cho phép dữ liệu cũ ngắn hạn, cách làm có thể chấp nhận được. Nếu response dùng để **chốt đơn**, phải xác minh ở nguồn có bảo đảm giao dịch phù hợp. Bulk loading tự nó không tạo ra tính nhất quán theo snapshot.

Một race khác:

| Thời điểm | Request nạp R | Writer W |
| --- | --- | --- |
| T1 | Cache miss, đọc nguồn lấy `version=3` | — |
| T2 | R chưa put cache | Commit `version=4` |
| T3 | — | Invalidate key thành công |
| T4 | R put `version=3` vào cache | — |

Đường nạp bulk cũng có thể ghi lại giá trị cũ sau invalidation. Một số lựa chọn kiểm soát:

- Dùng **version của nguồn** và thao tác ghi cache có điều kiện an toàn dưới cạnh tranh.
- Dùng TTL như lưới an toàn, cùng với invalidation sau commit; chấp nhận rằng đây vẫn là mô hình có cửa sổ stale.
- Khi quyết định nghiệp vụ không chấp nhận stale, bỏ qua cache hoặc kiểm tra phiên bản/giá trị ở nguồn.
- Cân nhắc việc đọc nguồn từ **replica có độ trễ**: cache có thể nạp lại một bản cũ dù source primary đã commit.

Trong mô hình nhiều instance có cache **Caffeine local + Redis**, nạp vào từng tầng phải tuân theo cùng định nghĩa key và chính sách độ mới; xóa ở Redis không tự xóa Caffeine ở mọi process.

## 10. Nạp hàng loạt và cache stampede

Cache stampede xảy ra khi nhiều request cùng thấy cache miss và cùng đổ vào nguồn để tải một tập key nóng. Bulk loading có thể giảm **số truy vấn trong mỗi request** nhưng chưa chắc giảm **số request đồng thời** đang tải cùng một key.

Ví dụ 500 request cùng cần 20 sản phẩm vừa hết TTL. Nếu mỗi request phát một SQL `IN (...)`, database vẫn nhận **500 truy vấn lô đồng thời**, dù tốt hơn tối đa 10.000 truy vấn từng key. Cần thêm cơ chế điều phối:

- **Single-flight theo key hoặc nhóm key:** nhiều request cùng chờ một tác vụ tải đang chạy; khi dùng batch, xử lý các tập key chồng lấn sao cho không tải trùng quá mức.
- **Giới hạn concurrency/queue:** dùng semaphore, connection pool và timeout để chặn số batch đang truy vấn nguồn.
- **TTL jitter:** làm lệch thời điểm hết hạn của nhiều entry nóng, giảm hiện tượng đồng loạt miss.
- **Refresh-ahead/prefetch có chọn lọc:** làm mới các key nóng trước khi hết TTL nếu nguồn chịu được tải và hợp đồng cho phép.
- **Stale-while-revalidate có kiểm soát:** có thể trả bản cũ trong lúc làm mới, nhưng chỉ dùng khi nghiệp vụ chấp nhận stale.
- **Circuit breaker/fallback:** tránh retry dồn dập khi nguồn đã quá tải; lỗi nguồn không nên bị cache thành “not found”.

**Caffeine `Cache.get(key, mappingFunction)`** có cơ chế phối hợp tính toán cho cùng một key trong nhiều tình huống; nhưng đoạn triển khai thủ công `getAllPresent → repository → putAll` không tự mang bảo đảm ấy cho các request song song. Với Redis phân tán, single-flight chỉ trên một process cũng chưa ngăn các instance khác cùng tải; tùy yêu cầu có thể dùng điều phối phân tán, timeout và cơ chế fencing/version.

## 11. Khi nào nên ưu tiên từng khóa, khi nào nên nạp lô?

| Bối cảnh | Thiết kế khởi đầu đáng thử | Lý do |
| --- | --- | --- |
| Endpoint chi tiết một sản phẩm | Lookup một key | Ít thành phần, dễ giảm latency |
| Endpoint liệt kê 20–100 ID | Multi-key cache lookup rồi bulk load miss | Tận dụng cache hit lẻ, tránh N+1 ở nguồn |
| Query tìm kiếm theo điều kiện phức tạp | Cache kết quả tìm kiếm theo canonical query hoặc cache các thực thể được tham chiếu | Cần đánh đổi giữa cardinality và chi phí ghép response |
| Đọc nhiều reference data ít thay đổi | Prefetch hoặc bulk warm-up có giới hạn | Tránh nhiều miss đầu tiên nếu tập dữ liệu vừa bộ nhớ |
| Một batch gồm hàng chục nghìn ID | Chia lô, phân trang/stream và backpressure | Tránh timeout, payload lớn và truy vấn nguồn quá tải |
| Giá dùng khi thanh toán | Đọc/xác minh nguồn có thẩm quyền tại thời điểm quyết định | Không thể suy ra tính nhất quán giao dịch từ cache hit hay bulk load |

Không có một kích thước lô luôn tối ưu. Chọn theo độ trễ mạng tới cache/nguồn, kích thước value, giới hạn SQL, hit ratio, mức cạnh tranh, tải CPU, RAM và yêu cầu độ mới. Cần thử nghiệm với tập dữ liệu giống production thay vì chỉ so sánh code.

## 12. Đo hiệu quả nạp lô bằng con số

Giả sử endpoint yêu cầu 40 sản phẩm, tỷ lệ hit theo key trung bình 75%, và một request điển hình có 10 key miss:

| Cách triển khai | Lookup cache | Truy vấn nguồn trong request ví dụ |
| --- | --- | --- |
| Lặp 40 lần `cache.get` và tải từng miss | 40 lookup logic (có thể là 40 round trip nếu là Redis và không pipeline) | 10 lần `SELECT id = ?` |
| `MGET` hoặc pipeline + đọc source theo từng ID miss | Có thể giảm lượt trao đổi mạng với Redis | Vẫn 10 lần `SELECT id = ?` |
| `MGET` hoặc `getAllPresent` + `SELECT ... IN (10 ID)` | Lookup nhiều key trong một thao tác logic | 1 truy vấn nguồn theo lô |

Nếu cache local Caffeine, 40 lookup bộ nhớ vốn đã rẻ; **lợi ích lớn có thể nằm ở việc giảm truy vấn nguồn**. Nếu cache Redis ở xa, giảm round trip Redis cũng có giá trị. Tuy vậy 1 truy vấn SQL có 10 ID có thể đọc nhiều bản ghi và tốn thời gian hơn 1 truy vấn theo một ID; điều cần so là **tổng thời gian, tổng tải và p95/p99**, không chỉ đếm câu SQL.

### Bộ metric tối thiểu

| Chỉ số | Tại sao cần |
| --- | --- |
| `requested_keys_per_request` / `unique_keys_per_request` | Nhận ra input trùng hoặc batch quá lớn |
| `cache_hits_per_batch` / `cache_misses_per_batch` | Đo partial hit, không chỉ hit ratio tổng |
| `source_batch_size` / `source_queries_per_request` | Xác nhận đã giảm N+1 |
| `cache_lookup_latency` / `source_load_latency` / API p95-p99 | Tách chi phí tra cứu khỏi tải nguồn |
| `bulk_load_errors` / `source_timeouts` | Phát hiện batch lỗi và áp lực lên nguồn |
| `cache_evictions` / `value_bytes` / `memory_used` | Batch có đang nạp quá nhiều dữ liệu hay gây eviction? |
| `stale_response_rate` / `invalidation_lag` | Tối ưu tốc độ không được làm mất tính đúng đắn và độ mới |

Một batch có 100 key nhưng chỉ có 2 miss cho thấy cache đang hoạt động tốt. Ngược lại, nếu hầu hết batch có 100 miss duy nhất và không được truy cập lại, việc nạp đủ 100 entry vào cache có thể chiếm dung lượng nhưng ít mang lại hit. Khi đó cân nhắc **admission policy** hoặc không cache những truy vấn ít tái sử dụng.

## 13. Kiểm thử các tình huống dễ sai

1. **Toàn hit:** 20/20 key có trong cache → không gọi nguồn; kết quả đầy đủ theo thứ tự.
2. **Toàn miss:** 20/20 key thiếu → nguồn được gọi theo lô được giới hạn; chỉ put các bản ghi hợp lệ.
3. **Partial hit:** 12 hit, 8 miss → nguồn chỉ nhận 8 key, không đọc lại 12 key hit.
4. **Key trùng:** request `[7, 7, 9]` → lookup 2 key nhưng response vẫn theo hợp đồng 3 vị trí.
5. **ID không tồn tại:** nguồn không có 9 → không làm lệch kết quả của 7; xử lý thiếu khác lỗi nguồn.
6. **Tenant khác nhau:** cùng productId nhưng khác tenant → key và truy vấn nguồn không trộn dữ liệu.
7. **Input quá lớn:** 10.000 ID → từ chối hoặc chia lô/phân trang có giới hạn, không đẩy toàn bộ thẳng vào Redis và SQL.
8. **Lỗi nguồn giữa chừng:** không lưu response chưa đầy đủ như kết quả thành công; tránh cache nhầm lỗi thành không tìm thấy.
9. **Cập nhật đồng thời:** nguồn commit version mới khi batch cũ đang tải → xác minh hành vi stale, invalidation và version.
10. **Nhiều request cùng miss:** đo số truy vấn thực vào nguồn và tác dụng của single-flight, concurrency limit.
11. **Redis Cluster:** key thuộc nhiều hash slot → kiểm tra client xử lý multi-key thế nào, không giả định một `MGET` xuyên shard.
12. **Value quá lớn / TTL đồng loạt:** bảo đảm batch không làm bùng bộ nhớ, eviction hoặc timeout.

## 14. Bài tập thực hành

Một API trả thông tin 60 sản phẩm theo danh sách ID. Cache Redis hiện có 36 key; nguồn database có 21 trong số 24 key còn thiếu, và 3 ID thật sự không tồn tại. Mỗi lần gọi database đơn lẻ tốn khoảng 4 ms chi phí cố định cộng với phần xử lý dữ liệu; một câu query theo lô có cùng chi phí cố định nhưng cần thêm thời gian duyệt tập kết quả.

**Yêu cầu:**

1. Vẽ luồng lookup theo từng key và lookup theo lô; chỉ ra số key hit, miss, tìm thấy tại nguồn và không tìm thấy.
2. Tính số truy vấn nguồn nếu tải từng miss riêng lẻ so với một `SELECT ... IN (...)` cho 24 key. Giải thích tại sao không thể lấy số truy vấn ít hơn để kết luận p99 chắc chắn nhanh hơn.
3. Viết pseudo code giữ nguyên thứ tự ID đầu vào, bao gồm trường hợp ID trùng.
4. Đề xuất xử lý 3 ID không tồn tại: không cache hay negative cache có TTL ngắn? Nêu cách tránh quá nhiều key negative do request ngẫu nhiên.
5. Thêm tình huống 200 request cùng gọi lúc các key vừa hết TTL; đề xuất cách giới hạn truy vấn đồng thời và một metric để kiểm chứng.
6. Giả sử yêu cầu thay đổi thành 5.000 ID, mỗi value trung bình 3 KiB; đề xuất chính sách chia lô và giới hạn payload. Không coi một con số batch size là đúng sẵn nếu chưa đo.

**Gợi ý đáp án cho phần định lượng:** 36 hit, 24 miss, 21 bản ghi được tải từ nguồn, 3 ID không tồn tại. Nạp từng miss dẫn tới tối đa 24 truy vấn nguồn nếu mỗi miss gọi một truy vấn riêng; nạp theo lô có thể giảm còn 1 truy vấn nếu nguồn và giới hạn tham số cho phép. Số round trip giảm nhưng độ trễ thực tế còn phụ thuộc kích thước kết quả và năng lực database.

## 15. Checklist áp dụng vào dự án

- [ ] Đã phân biệt một key, nhiều key, cache cả danh sách và prefetch.
- [ ] Khóa có đầy đủ tenant/ngữ cảnh; key của bulk path và single-key path thống nhất.
- [ ] Đã giới hạn số key, số byte và số truy vấn nguồn đồng thời.
- [ ] Đã loại trùng để lookup nhưng trả về đúng thứ tự, số phần tử hoặc quy tắc loại trùng của API.
- [ ] Chỉ những key miss mới được tải từ nguồn; source thực sự hỗ trợ batch query.
- [ ] Phân biệt key không tồn tại, lỗi nguồn và dữ liệu người gọi không được phép xem.
- [ ] Có chính sách negative caching, TTL, eviction và admission phù hợp.
- [ ] Không giả định Spring `@Cacheable` cho `List` tự nạp cache từng entry.
- [ ] Khi dùng Redis đã tính tới MGET, pipeline, TTL mỗi key và hash slot của Cluster.
- [ ] Khi dùng Caffeine đã hiểu khác biệt giữa `getAllPresent` và `LoadingCache.getAll`.
- [ ] Đã xử lý cạnh tranh khi cùng miss, race với invalidation, nguồn đọc bị trễ.
- [ ] Đã đo số query nguồn/request, kích thước batch, p95/p99, tỷ lệ miss, memory và stale.

## Kết luận

Nạp từng khóa đơn giản và phù hợp cho các lượt đọc độc lập; nạp hàng loạt phát huy hiệu quả khi một request cần nhiều khóa và nguồn có khả năng tải nhiều bản ghi cùng lúc. Thiết kế batch tốt **đọc cache trước, chỉ tải các key thiếu, bảo toàn ngữ nghĩa kết quả và giới hạn tải**, đồng thời kiểm soát TTL, dung lượng, cache stampede và tính nhất quán. Caffeine, Redis và Spring Cache cung cấp những khả năng khác nhau cho đường tra cứu, nhưng hiệu quả phải được xác nhận qua độ trễ, số truy vấn nguồn và độ đúng của dữ liệu trả về.
