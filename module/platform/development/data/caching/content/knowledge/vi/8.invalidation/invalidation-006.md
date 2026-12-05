# Dùng phiên bản không gian khóa để thay thế một thế hệ dữ liệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **phiên bản không gian khóa** (*namespace generation/version*) và cách nó làm một tập lớn cache key cũ không còn được đường đọc mới tham chiếu.
- Phân biệt **generation của dữ liệu**, **version của schema cache key/value**, **version của bản ghi nguồn** và **TTL**.
- Thiết kế con trỏ thế hệ hiện hành, thứ tự commit–chuyển thế hệ, quy tắc không quay lùi và cách định danh key theo tenant, miền dữ liệu.
- Phân tích race condition, request đang chạy, event đến sai thứ tự, read replica trễ và vấn đề khôi phục khi nơi lưu generation bị mất.
- Áp dụng cách tiếp cận này với Redis, Caffeine và Spring Cache mà không nhầm chuyển generation với transaction nguyên tử xuyên hệ thống.
- Tính chi phí giữ nhiều thế hệ, giảm cache stampede sau khi chuyển và xây dựng bộ metric/test kiểm chứng tính đúng, độ mới, latency và dung lượng.

## 1. Vì sao xóa từng key đôi khi không khả thi?

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn nhưng phải kiểm soát tính đúng đắn, độ mới, dung lượng và invalidation. Với một key chi tiết sản phẩm, có thể gọi `DEL product:42` khi Catalog cập nhật sản phẩm 42. Nhưng một thay đổi diện rộng đôi khi ảnh hưởng **hàng trăm nghìn hoặc hàng triệu key**:

- Thay đổi công thức xếp hạng kết quả tìm kiếm có thể làm cũ mọi trang `search:{filter}:{sort}:{page}`.
- Thay đổi cấu hình quy đổi giá hoặc bảng thuế có thể ảnh hưởng rất nhiều product/market/currency.
- Cập nhật quy tắc phân nhóm khách hàng làm các kết quả gợi ý theo phân khúc không còn hợp lệ.
- Triển khai một phép tính mới khiến các cache value đã tính bằng công thức cũ không còn được phép dùng.

Nếu không biết đầy đủ các key bị ảnh hưởng, cách “quét Redis rồi xóa theo mẫu” vừa khó bảo đảm bao phủ, vừa tạo tải quét và xóa lớn. Nếu một lúc xóa hàng triệu key, quá trình refill cũng có thể gây **cache stampede**.

Một lựa chọn là **đưa số thế hệ vào mọi key thuộc cùng nhóm dữ liệu** và chuyển sang thế hệ mới khi có thay đổi diện rộng:

```text
Trước thay đổi:
  search:g41:tenant-9:vi:<queryHash>  -> kết quả theo quy tắc cũ

Sau thay đổi:
  search:g42:tenant-9:vi:<queryHash>  -> kết quả theo quy tắc mới

Con trỏ thế hệ hiện hành:
  search:generation:tenant-9 = 42
```

Các key `g41` **vẫn có thể tồn tại trong bộ nhớ** cho đến khi TTL hết hoặc được dọn, nhưng request tra cứu theo con trỏ `g42` sẽ không còn đọc chúng. Đây là **vô hiệu hóa logic** (*logical invalidation*), không phải xóa vật lý ngay lập tức.

**Ý tưởng cốt lõi:** thay vì tìm và xóa mọi key thuộc một thế hệ, cập nhật **một định danh thế hệ đang hoạt động** rồi để các key mới nằm trong một không gian khác. Lợi ích nổi bật là công việc chuyển thế hệ không phụ thuộc trực tiếp vào số key cũ; chi phí của việc nạp lại và dọn dẹp vẫn phải tính riêng.

## 2. Phân biệt ba loại phiên bản thường bị nhầm

| Loại phiên bản | Ví dụ | Nó biểu thị điều gì? | Khi nào tăng? |
| --- | --- | --- | --- |
| **Schema/key-format version** | `search:v3:...` | Cách biểu diễn key hoặc cấu trúc value | Khi triển khai mã hóa/serialization hoặc schema không tương thích |
| **Namespace generation** | `search:v3:g42:...` | Thế hệ bản sao nào đang được phép đọc | Khi cần bỏ toàn bộ một tập cache tính theo quy tắc/nguồn cũ |
| **Source record version** | `productId=42, sourceVersion=108` | Thứ tự thay đổi đã commit của một record hoặc aggregate tại nguồn | Mỗi lần record/aggregate có thay đổi có hiệu lực theo quy tắc nguồn |

**TTL** không phải một loại phiên bản: nó là giới hạn thời gian sử dụng/lưu một entry. Một bản sao `g42` vẫn có thể hết TTL và phải nạp lại; một entry `g41` còn TTL vẫn không nên được dùng khi generation hiện hành đã là `g42`.

Để tránh nhầm lẫn, nên dùng key có cấu trúc mô tả rõ từng trường:

```text
catalogSearch:v3:t9:g42:locale-vi:sort-price:q-b8a4...
               ^^    ^^  ^^^
           key schema  tenant generation
```

Các trường bổ sung như locale, vùng, currency, phân khúc hoặc tenant cần phản ánh đúng sự phụ thuộc của giá trị. Không được bỏ tenant hoặc quyền chỉ để rút ngắn key. Tên generation cũng cần phạm vi rõ ràng: `g42` của tenant-9 không nhất thiết có cùng ý nghĩa với `g42` của tenant-10.

## 3. Mô hình một con trỏ thế hệ và nhiều entry dữ liệu

Giả sử Catalog Search có cơ chế sau:

```mermaid
flowchart TD
    U[Request tìm kiếm] --> G[Đọc generation hiện hành của tenant]
    G --> K[Tạo key: search:v3:tenant:generation:queryHash]
    K --> C{Cache hit?}
    C -->|Có| R[Trả kết quả]
    C -->|Không| S[Đọc nguồn / search service]
    S --> P[Cache kết quả dưới key của generation đã chọn]
    P --> R
    W[Cập nhật quy tắc Catalog Search] --> D[Commit nguồn dữ liệu]
    D --> E[Phát thông tin chuyển thế hệ]
    E --> G
```

Hai thực thể khác nhau cần quản lý:

1. **Generation pointer:** nơi xác định generation hiện hành của một nhóm dữ liệu, ví dụ `catalogSearchGeneration(tenant-9)=42`.
2. **Data entries:** các key thực tế có generation trong tên và value tìm kiếm bên trong.

Thuật toán tra cứu cơ bản:

```text
readSearch(tenant, query):
    current = generationStore.current("catalogSearch", tenant)
    key = cacheKey(schemaVersion=3, tenant, current, canonical(query))
    value = cache.get(key)
    if value tồn tại và còn hợp lệ:
        return value

    loaded = source.search(tenant, query)
    cache.put(key, loaded, ttl)
    return loaded
```

Khi cần thay thế thế hệ:

```text
switchGeneration(tenant):
    ghi nhận thay đổi nguồn đã commit
    cập nhật generation hiện hành từ 41 lên 42 theo quy tắc tăng đơn điệu
    không phải DEL toàn bộ key search:g41:...
    các lượt tra cứu mới chọn search:g42:...
```

**Phải phân biệt hiệu lực với một request đang chạy.** Request đã đọc con trỏ 41 trước lúc switch vẫn có thể trả bản thuộc g41 sau khi con trỏ là 42. Vì vậy chuyển thế hệ tạo **điểm cắt cho lượt tra cứu bắt đầu thấy con trỏ mới**, không mặc nhiên bảo đảm rằng mọi response đang bay đều là g42 kể từ thời điểm chuyển. Nếu nghiệp vụ cấm điều đó, cần cơ chế kiểm tra lại con trỏ/phiên bản trước khi trả hoặc đọc nguồn có bảo đảm mạnh hơn.

## 4. Chuyển generation thực sự vô hiệu hóa được điều gì?

| Thao tác | Tác dụng | Điều chưa giải quyết |
| --- | --- | --- |
| Tăng con trỏ `g41 → g42` | Các reader dùng generation hiện hành chuyển sang key mới | Request giữ g41 từ trước vẫn có thể tiếp tục |
| Không xóa key cũ | Tránh xóa hàng loạt ngay trong đường ghi | RAM của g41 vẫn bị chiếm cho đến khi cleanup/TTL/eviction |
| Cache miss ở g42 | Reader lấy kết quả theo đường nguồn mới | Nếu nguồn đọc bị trễ, có thể nạp value cũ **vào key g42** |
| TTL cho mọi generation | Key cũ dần được thu hồi | Không giới hạn tức thời memory lúc g41 và g42 cùng tồn tại |
| Đồng bộ con trỏ tới mọi instance | Hạn chế reader chọn generation cũ | Có cửa sổ trễ nếu con trỏ được cache local hoặc truyền qua event bất đồng bộ |

Đây là phương pháp hữu ích khi **invalidation chính xác theo từng key rất khó** hoặc khi **một thay đổi ảnh hưởng toàn bộ namespace**. Nếu chỉ một sản phẩm đổi tên, tăng generation của toàn bộ 2 triệu key tìm kiếm có thể tốn kém hơn dùng invalidation theo phụ thuộc, TTL hợp lý hoặc cấu trúc cache nhỏ hơn.

## 5. Chọn phạm vi generation: đừng làm mới quá rộng

Generation nên tương ứng với **một miền dữ liệu có cùng lý do mất hiệu lực**. Các lựa chọn thường gặp:

| Phạm vi | Ví dụ con trỏ | Ưu điểm | Nhược điểm |
| --- | --- | --- | --- |
| Toàn ứng dụng | `app:generation` | Triển khai đơn giản | Một thay đổi nhỏ có thể làm miss gần như mọi cache |
| Theo domain | `catalogSearch:generation` | Tách tìm kiếm khỏi giá, tồn kho | Vẫn tác động nhiều tenant nếu không cần thiết |
| Theo tenant/domain | `catalogSearch:generation:t9` | Khoanh vùng theo khách hàng | Cần quản lý nhiều con trỏ |
| Theo vùng/ngôn ngữ | `catalogSearch:generation:t9:vi` | Không ảnh hưởng locale khác khi chỉ một locale đổi | Cardinality con trỏ cao hơn, mapping phải chính xác |
| Theo tập index/quy tắc | `searchRules:generation:campaign-17` | Cắt đúng nhóm liên quan | Tăng phức tạp xác định phụ thuộc và di trú schema |

Hãy chọn dựa trên **blast radius**: bao nhiêu key sẽ biến thành miss sau mỗi lần tăng con trỏ? Nếu điều kiện cập nhật ảnh hưởng hàng nghìn key cùng một miền, generation phù hợp; nếu chỉ ảnh hưởng một key chi tiết, evict trực tiếp thường rẻ hơn.

**Không đưa requestId hoặc timestamp ngẫu nhiên vào generation cho mỗi request.** Làm vậy tương đương biến mọi lượt đọc thành một namespace mới, phá hoàn toàn khả năng cache hit.

## 6. Cập nhật con trỏ sau commit: quan hệ với nguồn chuẩn

Nếu generation thể hiện hiệu lực của **một thay đổi nghiệp vụ**, phải xác định ai sở hữu nó và lúc nào được tăng:

- Thay đổi dữ liệu/rule chưa commit: generation cũ vẫn được xem là hiện hành.
- Thay đổi được commit: có cơ sở để chuyển generation.
- Có lỗi khi phát tín hiệu sau commit: cần cách tiếp tục hoặc phục hồi chuyển generation, thay vì bỏ sót mãi.

### Mẫu cơ bản: commit nguồn rồi cập nhật generation

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database nguồn
    participant GS as Generation store
    participant R as Reader
    participant C as Cache
    W->>DB: Cập nhật quy tắc và COMMIT
    DB-->>W: Commit thành công
    W->>GS: Chuyển generation 41 → 42
    GS-->>W: Xác nhận
    R->>GS: Đọc generation hiện hành
    GS-->>R: 42
    R->>C: GET search:g42:...
    C-->>R: Miss, nạp theo nguồn mới
```

**Cửa sổ rủi ro:** giữa commit database và cập nhật con trỏ, request có thể đọc g41. Nếu cập nhật con trỏ thất bại, key cũ vẫn được phục vụ đến khi có phục hồi. Đây là **eventual consistency** trừ khi kiến trúc có bảo đảm mạnh hơn; không được gọi đó là transaction nguyên tử xuyên database và Redis.

### Mẫu bền vững hơn: lưu thế hệ và thay đổi dữ liệu trong transaction nguồn

Khi có điều kiện, có thể lưu `catalog_generation` trong **cùng database và transaction** với quy tắc tìm kiếm:

```sql
BEGIN;

UPDATE search_rules
SET ranking_algorithm = :newAlgorithm
WHERE tenant_id = :tenantId;

UPDATE catalog_generation
SET generation = generation + 1
WHERE tenant_id = :tenantId
RETURNING generation;

INSERT INTO outbox(event_id, tenant_id, event_type, payload)
VALUES (:eventId, :tenantId, 'CatalogGenerationChanged', :payload);

COMMIT;
```

Đây là **pseudocode SQL** với cú pháp `RETURNING` tương thích những database hỗ trợ; triển khai thực tế phải kiểm tra số dòng, transaction isolation, schema, điều kiện tenant và tính hợp lệ của sự kiện. Khi có nhiều writer, cần cơ chế điều phối/version ở nguồn để không mất lần tăng generation hoặc cập nhật rule theo thứ tự không đúng.

Với mẫu này:

1. Database có **generation chuẩn đã commit**.
2. Transactional outbox giữ lại sự kiện thông báo để consumer cập nhật con trỏ tại Redis hoặc các instance.
3. Consumer phải cập nhật con trỏ theo chiều **không giảm**, xử lý event lặp hoặc đảo thứ tự và có thể đối soát với database.
4. Vì con trỏ Redis được cập nhật bất đồng bộ, **reader dùng Redis vẫn có độ trễ** so với con trỏ chuẩn. Nếu yêu cầu mạnh hơn, reader cần một đường kiểm tra thế hệ tại nơi có thẩm quyền hoặc một cơ chế session/version phù hợp.

Outbox giúp không mất ý định thông báo sau commit; nó **không khiến reader mới thấy generation đúng ngay tức thì**. SLO phải bao gồm độ trễ `commit → pointer update`.

## 7. Đảm bảo con trỏ không quay lùi và không bị tái sử dụng

Đây là một yêu cầu thường bị bỏ qua: **generation là định danh thứ tự, không phải biến đếm chỉ dùng trong RAM rồi reset**.

Ví dụ:

1. Redis có các key `search:g41:...` và `search:g42:...`; con trỏ là 42.
2. Con trỏ bị xóa hoặc Redis failover sang một bản sao cũ.
3. Ứng dụng “không thấy con trỏ” nên mặc định lại g41.
4. Những key g41 vẫn tồn tại và đột nhiên **trở lại hợp lệ trong đường đọc**.

Đây là kiểu lỗi **ABA/reuse generation**. Không được tự mặc định con trỏ về một giá trị cũ khi không đọc được con trỏ hiện hành.

Biện pháp:

- **Nguồn chuẩn bền vững** cho generation, chẳng hạn một record có transaction trong database; khi cache con trỏ trống thì phục hồi từ nguồn chuẩn hoặc tạm **bypass cache**.
- **Tăng đơn điệu**: worker không được áp dụng sự kiện generation 42 sau khi đã ghi nhận 43. Với Redis, thao tác kiểm tra và cập nhật có điều kiện cần nguyên tử trên key con trỏ (ví dụ Lua script hoặc giao thức CAS thích hợp).
- **Không tái sử dụng định danh cũ** sau restart, rollback, restore hoặc đổi phiên bản mã. Nếu không có khả năng bảo đảm bộ đếm tăng đơn điệu trong mọi kịch bản, cân nhắc **generation ID không lặp** do nguồn chuẩn cấp, kèm version thứ tự khi cần so sánh.
- **Quản lý TTL con trỏ khác TTL entry:** không để metadata thế hệ tự hết hạn và bị tạo lại bằng default cũ. Nếu pointer nằm trong cache có eviction, phải có đường phục hồi tin cậy.
- **Phát hiện hồi quy:** metric `generation_regression_attempt`, log eventId/sourceVersion và cảnh báo khi consumer nhận sự kiện cũ.

Trong Redis, `INCR` trên một key thực hiện tăng nguyên tử **trong Redis instance đó**, nhưng bản thân nó **không chứng minh độ bền xuyên restart/failover hoặc đồng bộ transaction với database nghiệp vụ**. Nếu pointer Redis là bản sao của generation trong database, cập nhật bằng `SET` mù từ event là rủi ro khi event đến ngược thứ tự; phải kiểm tra điều kiện.

## 8. Hướng dẫn triển khai đường đọc với Spring Cache

Ví dụ sau dùng Spring Cache abstraction để cache một kết quả tìm kiếm theo **generation đọc được tại thời điểm bắt đầu tra cứu**. Giả định `GenerationProvider` lấy generation từ nguồn đáng tin cậy theo hợp đồng và ném lỗi (hoặc buộc bypass) nếu chưa thể xác định thế hệ; không trả một thế hệ mặc định đã từng được dùng.

```java
interface GenerationProvider {
    long currentSearchGeneration(String tenantId);
}

record SearchQuery(String canonicalHash, String locale) {}

@Service
public class CatalogSearchService {
    private final GenerationProvider generations;
    private final CacheManager cacheManager;
    private final CatalogSearchRepository repository;

    public CatalogSearchService(
            GenerationProvider generations,
            CacheManager cacheManager,
            CatalogSearchRepository repository) {
        this.generations = generations;
        this.cacheManager = cacheManager;
        this.repository = repository;
    }

    public SearchPage find(String tenantId, SearchQuery query) {
        // Người gọi đã được xác thực và cấp quyền truy cập tenant.
        long g = generations.currentSearchGeneration(tenantId);
        String key = "v3:t:" + tenantId + ":g:" + g
            + ":l:" + query.locale()
            + ":q:" + query.canonicalHash();

        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("catalogSearch"));
        SearchPage hit = cache.get(key, SearchPage.class);
        if (hit != null) {
            return hit;
        }

        SearchPage value = repository.search(tenantId, query);

        // Tùy policy, tránh ghi cache khi pointer đã thay đổi.
        // Chỉ là tối ưu/giảm rác, KHÔNG tạo nhất quán nguyên tử.
        if (generations.currentSearchGeneration(tenantId) == g) {
            cache.put(key, value);
        }
        return value;
    }
}
```

Các tên `SearchPage`, `CatalogSearchRepository`, `GenerationProvider` và import là thành phần giả định của ứng dụng; đoạn code minh họa **cách gắn generation vào key**, không phải một mẫu bảo đảm tuyến tính hay production-ready. Cần lưu ý:

- **Phải chuẩn hóa truy vấn**: hash chỉ có ý nghĩa nếu bao gồm mọi filter/sort/page làm thay đổi kết quả. Nếu quyền hoặc currency làm kết quả khác nhau, key cũng phải phân biệt.
- **Không nhầm key của Spring Cache với Redis key vật lý**: `CacheManager` có thể thêm prefix cache name và serializer riêng. Reader và công cụ quan sát phải dùng chung quy ước.
- **Không có transaction xuyên pointer/cache/source**: dù kiểm tra lại generation trước `cache.put`, pointer có thể tăng ngay sau check. Khi ấy một bản g41 bị ghi nhưng không được các reader g42 mới tham chiếu; việc trả response g41 cho request đã bắt đầu trước switch vẫn cần quy định.
- **Nguồn đọc stale:** nếu `repository.search` đọc index chưa được cập nhật sau commit, value cũ vẫn có thể được put **dưới key generation mới**. Cần readiness barrier hoặc sourceVersion phù hợp, không chỉ dựa vào đổi key.
- **TTL và capacity** được cấu hình tại Caffeine/Redis provider, không phát sinh từ mã tạo key.

### Tại sao không chỉ đổi `@Cacheable`?

Một cách khác là dùng Spring SpEL để thêm generation vào key của `@Cacheable`. Tuy nhiên cách đó thường chỉ giải quyết **naming**. Khi cần retry, nạp theo phiên bản nguồn, kiểm tra readiness của index, fallback khi metadata lỗi hoặc phối hợp nhiều tầng cache, một lớp orchestration tường minh như ví dụ giúp đặt giới hạn nhất quán dễ kiểm tra hơn. Dù cách nào, đừng để một method tự gọi chính nó và kỳ vọng Spring proxy chắc chắn áp dụng `@Cacheable`.

## 9. Redis: con trỏ thế hệ và key dữ liệu

Ví dụ cấu trúc key trên Redis:

```text
catalogSearch:currentGeneration:t9             -> "42"
catalogSearch:v3:t9:g42:vi:q-b8a4               -> "<value>"
catalogSearch:v3:t9:g41:vi:q-b8a4               -> "<old value>"
```

Với Redis Cache-aside:

1. Reader đọc con trỏ thế hệ hiện hành theo hợp đồng.
2. Tạo key chứa generation và các tham số kết quả.
3. `GET` key dữ liệu; nếu miss thì đọc nguồn, nạp cache với TTL và điều kiện version cần thiết.
4. Khi sự kiện chuyển thế hệ được áp dụng, **chỉ con trỏ thay đổi**; các key cũ không phải xóa đồng bộ.

Lệnh Redis sau là ví dụ cho trường hợp **chỉ một bên được quyền cấp thế hệ và Redis là nơi lưu được thiết kế cho việc này**:

```redis
INCR catalogSearch:currentGeneration:t9
GET catalogSearch:currentGeneration:t9
```

**Không tự áp dụng mẫu `INCR` này như lời giải bảo đảm độ bền:** nếu nguồn chuẩn của generation nằm ở database, consumer phải công bố giá trị generation đã commit, không tự tăng theo số lần event đến (event có thể lặp). Thao tác `INCR` lặp cùng một event sẽ tăng sai thêm một thế hệ. Nếu Redis mất pointer hoặc failover, phải phục hồi đúng giá trị chuẩn trước khi dùng lại.

### Redis Cluster và phân bố tải

Khi dùng Redis Cluster, multi-key transaction/command có thể bị ràng buộc hash slot. Không nên thêm cùng một hash tag toàn cục cho mọi key chỉ để thao tác trên pointer và value trong một lệnh; việc này có thể dồn lưu lượng vào một shard nóng. Vì luồng thiết kế thường đọc pointer rồi đọc key ở hai bước logic, hãy xem việc có cần chúng nằm cùng slot không và cân bằng với phân bố tải. Ghi pointer ở một shard cũng khiến shard ấy có thể trở thành hotspot khi mọi request đều đọc pointer; xem cách cache pointer ngắn hạn hoặc giảm tần suất đọc **chỉ khi nghiệp vụ chấp nhận cửa sổ stale của pointer**.

## 10. Caffeine local, nhiều instance và cache hai tầng

Giả sử Product API chạy ba instance A, B, C:

| Kiến trúc | Vấn đề generation | Hướng kiểm soát |
| --- | --- | --- |
| Caffeine local độc lập | A biết g42 nhưng B vẫn dùng g41 nếu metadata lưu local | Phát cập nhật thế hệ tới mọi instance hoặc tra cứu pointer đủ mới |
| Redis cache dùng chung | Reader có thể lấy chung pointer, nhưng pointer của Redis có thể trễ so với nguồn | Đặt SLO truyền cập nhật và cơ chế đối soát nguồn |
| Caffeine L1 + Redis L2 | L1 còn g41; L2 đã chuyển sang g42 | Đường đọc **phải chọn thế hệ trước** rồi mới tra key ở L1, hoặc invalidation L1 khi pointer thay đổi |
| Redis Cluster | Pointer có thể nằm trên shard nóng; key dữ liệu phân tán | Đo QPS pointer, cache metadata theo chính sách và chú ý hash slot |

Một nguyên tắc quan trọng: **đường đọc không được lấy cache hit ở L1 trước khi biết generation cần dùng**, nếu L1 giữ key không gắn generation hoặc metadata pointer đã quá cũ.

Nếu dùng pub/sub để chuyển generation, instance bị offline có thể bỏ lỡ thông báo. Khi khởi động hoặc sau reconnect, nó phải đối soát với thế hệ có thẩm quyền. Local pointer cache có TTL nhỏ có thể cải thiện latency nhưng tạo **trễ phát hiện switch**, cần đưa vào chỉ tiêu độ mới. Không được coi thông báo pub/sub thoáng qua là một sự kiện bền chắc chắn tới mọi instance.

## 11. Các race condition thường gặp

### 11.1. Reader nạp vào thế hệ cũ sau khi đã chuyển

| Thời điểm | Reader R | Writer W |
| --- | --- | --- |
| T1 | Đọc pointer g41, cache miss | — |
| T2 | Bắt đầu đọc kết quả tìm kiếm | Commit quy tắc tìm kiếm mới |
| T3 | Đang đợi nguồn | Chuyển pointer sang g42 |
| T4 | Ghi kết quả vào key `search:g41:...` | — |
| T5 | Reader mới đọc pointer g42 | — |

Với key có generation, entry R ghi ở T4 **không được tra cứu bởi reader mới chọn g42**. Đây là lợi thế so với việc xóa một key cũ nhưng bị reader ghi lại vào chính key đó. Tuy nhiên R có thể **trả response cũ** tại T4; nếu hợp đồng không chấp nhận việc này thì cần kiểm tra pointer lại trước khi trả hoặc đọc nguồn một lần nữa, kèm giới hạn retry khi pointer đổi liên tục.

### 11.2. Nạp bản cũ vào **thế hệ mới**

Nguy hiểm hơn:

1. Writer commit quy tắc mới, phát tăng generation lên g42.
2. Search index hoặc read replica vẫn chứa kết quả theo quy tắc cũ.
3. Reader thấy g42, miss, đọc nguồn phụ đang trễ rồi lưu kết quả cũ dưới key **g42**.
4. Kết quả cũ được trả nhiều lần dù generation đã mới.

Đổi generation **không chứng minh nguồn nạp đã sẵn sàng**. Nếu nguồn là một index xây dựng bất đồng bộ, có thể cần:

- Chỉ công bố g42 khi index generation 42 đã hoàn tất và sẵn sàng phục vụ.
- Dùng `indexVersion` hoặc `sourceVersion` trong response; chỉ nhận vào cache khi đủ ngưỡng.
- Chuyển reader sang một snapshot/index mới đã xây dựng sẵn (*blue-green index*) rồi mới tăng pointer.
- Từ chối cache hoặc đọc nguồn khác khi version chưa đạt, thay vì cố ghi bản cũ vào g42.

### 11.3. Event trùng hoặc đến sai thứ tự

Giả sử consumer nhận `GenerationChanged(43)` rồi lại nhận `GenerationChanged(42)` do retry hoặc network:

```text
ĐÚNG:  current = max(current, incoming)
SAI:   current = incoming  // có thể quay lùi 43 → 42
```

Phép `max` ở đây chỉ mô tả logic; khi nhiều worker ghi cùng pointer, cần thực hiện kiểm tra và cập nhật **nguyên tử**. Nếu generation không phải số tăng đơn điệu mà là UUID, dùng số thứ tự sự kiện/commit hoặc cơ chế compare-and-swap từ nguồn chuẩn để xác định bản mới.

### 11.4. Rollback nghiệp vụ và rollback triển khai

Nếu một quy tắc mới không tốt và cần quay về **nội dung quy tắc cũ**, hãy coi đó là một **thay đổi nghiệp vụ mới** với generation mới (g43), không đặt pointer quay lại g41 chỉ để tận dụng cache cũ. Các key g41 có thể đã được nạp từ môi trường khác, đã hết hiệu lực hoặc bị ô nhiễm bởi thông tin không còn phù hợp. Rollback code schema cũng cần kế hoạch tương thích và tăng generation phù hợp để không bất ngờ làm sống lại dữ liệu cũ.

## 12. Dung lượng: thế hệ cũ không biến mất ngay

Vô hiệu hóa logic giải quyết **độ phức tạp xóa đồng bộ**, nhưng **không giải phóng RAM tức thì**. Nếu một cache có 800.000 entry, chi phí trung bình đo được là 1,25 KiB/entry:

\[
800{,}000 \times 1.25\ \text{KiB}
= 1{,}000{,}000\ \text{KiB}
\approx 976.6\ \text{MiB}
\]

Nếu một generation mới được nạp đến cùng quy mô trước khi generation cũ hết TTL, dữ liệu hai thế hệ có thể cần **khoảng 1,91 GiB**, chưa tính các overhead khác ngoài giả định. Đây là phép sizing minh họa, không phải dự báo chính xác của Redis hoặc JVM.

| Chi phí | Vì sao xuất hiện | Biện pháp |
| --- | --- | --- |
| Giữ đồng thời g41 và g42 | Key cũ còn TTL, key mới được nạp | Headroom; TTL hữu hạn, dọn theo đợt |
| Cold-start miss của g42 | Chưa có kết quả cho các key hot ở generation mới | Warm-up có chọn lọc, giới hạn refill concurrency |
| Cache stampede | Nhiều request cùng miss sau switch | Single-flight, backpressure, bounded batch, TTL jitter nếu phù hợp |
| Băng thông / CPU tăng | Nạp lại kết quả tìm kiếm hoặc projection lớn | Chia nhóm, chỉ nạp key có nhu cầu, admission cho query hiếm |
| Giám sát khó | Có nhiều generation cùng tồn tại | Metric theo generation, TTL cũ và namespace; tránh label mỗi key |

Trong Redis, cấu hình `maxmemory` và eviction policy vẫn áp dụng. Nếu g41 chiếm RAM đến mức g42 bị eviction liên tục, hệ thống có thể rơi vào trạng thái **churn**: vừa nạp key g42 lại bị đuổi, dẫn tới miss liên tục. Có thể giảm TTL thế hệ cũ khi xác định được key của nó bằng cơ chế có kiểm soát, hoặc dọn dần sau khi switch.

**Không dùng `KEYS search:g41:*` trên Redis production lớn** để xóa đồng loạt. Khi cần cleanup, có thể dùng `SCAN` với giới hạn và tốc độ phù hợp, gom `UNLINK` hoặc cách xóa ít chặn mà provider hỗ trợ. `SCAN` không phải snapshot nhất quán toàn cục; trong lúc scan key có thể bị thêm/xóa, nên cleanup phải idempotent và cho phép chạy lại. Trên Redis Cluster, thực hiện theo từng node/shard liên quan.

Nếu key thế hệ cũ đều có TTL hữu hạn, **có thể không cần cleanup thủ công** và để expiration/eviction thu hồi dần. Tuy nhiên phải đo bộ nhớ cao điểm và tránh để version cũ tồn tại vô hạn.

## 13. Khi nào dùng generation thay vì xóa theo key?

| Tình huống | Lựa chọn khởi đầu đáng cân nhắc | Lý do |
| --- | --- | --- |
| Đổi mô tả duy nhất một sản phẩm | Evict key chi tiết, invalidation projection đã biết | Tác động nhỏ, không cần làm lạnh cả namespace |
| Thay đổi toàn bộ thuật toán ranking | **Bump search generation** | Rất nhiều kết quả tìm kiếm có thể cũ đồng thời |
| Đổi serialization/schema value | **Bump schema key version**; có thể bump generation nếu thay đổi logic | Tránh đọc value cũ không tương thích |
| Điều chỉnh chính sách giá cho một thị trường | Generation theo market/tenant hoặc invalidation theo nhóm | Khoanh vùng thay đổi, giảm blast radius |
| Thêm một record mới | Invalidate đúng danh sách/index liên quan hoặc dùng generation phù hợp | Thêm record có thể ảnh hưởng tập query mà không tra ra mọi key |
| Thu hồi quyền truy cập | Quyết định quyền ở nơi có thẩm quyền; invalidate/bypass theo chính sách | Generation eventual-consistency không tự bảo đảm thu hồi tức thời |
| Hệ thống nhỏ, key ít | Xóa trực tiếp các key liên quan | Đơn giản hơn giữ pointer và theo dõi thế hệ |

Nếu generation thường xuyên thay đổi hơn thời gian cần thiết để làm ấm cache, phần lớn request sẽ miss. Điều đó có thể khiến cache **không còn mang lại lợi ích** dù mỗi lần bump rất nhanh. Hãy dự đoán số lần bump, working set và QPS refill trước khi chọn.

## 14. Vận hành: thiết kế trạng thái chuyển thế hệ rõ ràng

Với thay đổi lớn, có thể chia quy trình:

1. **Prepare:** xác nhận dữ liệu/quy tắc/index của generation mới đã được xây dựng và sẵn sàng. Chưa chuyển pointer nếu nguồn mới chưa thể phục vụ đúng.
2. **Commit/publish:** ghi nhận generation chuẩn, commit thay đổi có liên quan; công bố thế hệ mới theo hợp đồng.
3. **Switch:** cập nhật pointer hiện hành bằng thao tác không quay lùi; reader chọn key của generation mới.
4. **Warm-up:** nạp một nhóm key hot có giới hạn, tránh làm quá tải nguồn. Nếu cần dự tải, có thể warm-up generation mới trước switch theo một namespace chưa được phục vụ rộng rãi.
5. **Observe:** theo dõi pointer lag, cache hit, source QPS, latency, memory, version mismatch và lỗi.
6. **Retire:** dọn dần thế hệ cũ hoặc chờ TTL; lưu lại dữ liệu vận hành tối thiểu để truy vết và phục hồi.

Đối với **blue-green search index**, thời điểm index mới sẵn sàng rất quan trọng. Nếu index mới chưa hoàn tất nhưng pointer cache đã đổi, quá trình refill g42 có thể nạp kết quả không đầy đủ; việc gắn nhãn g42 không khiến dữ liệu trở nên đúng. Có thể tách trạng thái `PREPARING`, `READY` và `ACTIVE`, trong đó chỉ `READY` mới được chuyển sang `ACTIVE`.

Khi cần phục hồi sau khi chuyển nhầm generation, hãy tạo **một generation mới có dữ liệu/quy tắc đã xác minh**, không mặc định quay lui pointer. Quy trình cần có người chịu trách nhiệm, tiêu chí rollback nghiệp vụ, headroom và khả năng chặn cache refill nếu nguồn không sẵn sàng.

## 15. Metric và cảnh báo quan trọng

| Metric | Ý nghĩa | Hướng kiểm tra khi bất thường |
| --- | --- | --- |
| `generation_current` theo domain/tenant ở phạm vi có kiểm soát | Thế hệ đang được dùng | Có instance nào chọn generation cũ? |
| `generation_pointer_lag_ms` | Commit chuẩn đến lúc reader thấy pointer mới | Consumer/outbox đang trễ hoặc pointer local cache quá lâu? |
| `generation_regression_attempts` | Sự kiện cũ cố ghi lùi con trỏ | Thứ tự event, CAS/max có hoạt động? |
| `cache_hits/misses_by_generation` | Hit ratio và cold start của thế hệ mới | Key hot có được làm ấm và giữ đủ lâu? |
| `source_load_qps`, `source_latency_p95/p99` | Tải sau switch | Có stampede hoặc nạp lại quá rộng? |
| `cache_memory_used`, `eviction_rate` | Chi phí giữ song song nhiều thế hệ | Thế hệ cũ có chiếm quá nhiều RAM? |
| `old_generation_key_estimate` | Số key cũ chưa thu hồi | TTL/cleanup có thực thi đúng kế hoạch? |
| `refill_version_mismatch` | Nguồn nạp không đáp ứng generation hiện hành | Replica/index còn trễ hoặc mapping generation sai? |
| `active_generation_conflicts` | Request thấy nhiều generation không mong muốn | Cache metadata trên các instance bị lệch? |

Không nên đưa **mỗi cache key đầy đủ, productId hoặc query hash** thành nhãn metric: số series có thể bùng nổ. Khi cần điều tra key cụ thể, dùng log hoặc trace có lấy mẫu, tránh lộ dữ liệu nhạy cảm. Nếu con trỏ lưu trong nhiều hệ thống, có thể đo lệch pointer so với **generation có thẩm quyền** theo mẫu; không tuyên bố “mọi instance luôn mới” nếu chỉ đo số event đã gửi.

### Quan sát theo từng giai đoạn

Để đánh giá một lần switch, vẽ theo thời gian:

- Tốc độ tăng generation đã được công bố và tốc độ consumer tiếp nhận.
- Hit ratio trên g41 giảm dần, miss/hit trên g42 thay đổi khi warm-up.
- Database/search index QPS và p95/p99 latency trong 5–30 phút sau switch, tùy workload.
- RAM/eviction rate khi hai thế hệ cùng tồn tại.
- Tỷ lệ response trả phiên bản nguồn thấp hơn mức g42 yêu cầu.

Một lần bump trả về rất nhanh không có nghĩa **tổng thời gian hệ thống phục hồi hiệu năng sau chuyển thế hệ** cũng nhanh.

## 16. Kiểm thử các tình huống cạnh tranh và mất dữ liệu

1. **Bump bình thường:** g41 có hàng nghìn key; chuyển g42 và xác nhận reader mới không tra key g41.
2. **Đang đọc khi switch:** reader giữ g41 trước bump, writer chuyển g42; xác định hành vi response đã được hợp đồng cho phép.
3. **Reader put chậm:** reader lấy g41 trước bump rồi put g41 sau bump; key mới g42 có bị nhiễm không?
4. **Nguồn đọc trễ:** reader thấy g42 nhưng search index còn trạng thái g41; kiểm tra readiness/version gate.
5. **Event đảo thứ tự:** consumer nhận 43 rồi 42; pointer không được giảm xuống 42.
6. **Event trùng:** cùng event g42 được gửi lại; không được tăng thành 43 chỉ vì đếm lần nhận.
7. **Mất pointer:** xóa pointer Redis hoặc tạo failover; hệ thống khôi phục đúng từ nguồn chuẩn hoặc bypass, **không mặc định g41**.
8. **Worker chết sau commit:** outbox đã có record; sau restart hệ thống tiếp tục công bố generation.
9. **Multi-instance Caffeine:** A biết g42, B còn pointer g41; xác định thời gian hội tụ và SLO.
10. **Chuyển hai lần nhanh:** g41 → g42 → g43; không dùng nhầm g42 sau khi g43 đã có hiệu lực.
11. **Chuyển khi bộ nhớ gần đầy:** g41 còn RAM, g42 miss hàng loạt; đo eviction, source QPS và headroom.
12. **Rollback nghiệp vụ:** quay lại quy tắc cũ bằng generation mới, không tái sử dụng key cũ.
13. **Thay schema và generation đồng thời:** key `v2:g41` và `v3:g42` không bị decode nhầm trong triển khai cuốn chiếu.
14. **Tenant isolation:** thay generation tenant-9 không làm tenant-10 miss không cần thiết; key không trộn dữ liệu.
15. **TTL/cleanup:** sau thời hạn dọn dự kiến, key thế hệ cũ được thu hồi và không có scan gây tải quá lớn.

## 17. Bài tập thực hành: đổi thuật toán tìm kiếm

Một trang thương mại điện tử có 50 tenant. Mỗi tenant có khoảng 20.000 tổ hợp kết quả tìm kiếm thường được cache với Redis và Caffeine L1 ở bốn instance API. Giá trị trung bình chiếm **1 KiB payload**, cộng **0,25 KiB metadata và key overhead** theo giả định sizing. TTL của entry tìm kiếm là 15 phút; hệ thống cập nhật thuật toán ranking một vài lần mỗi ngày.

**Yêu cầu:**

1. Thiết kế key có `schemaVersion`, `tenantId`, `generation`, locale và query hash, đồng thời giải thích cách chuẩn hóa query.
2. Tính số entry nếu mọi tổ hợp của 50 tenant cùng được cache: **1.000.000 entry**. Tính ngân sách một thế hệ với **1,25 KiB/entry**: khoảng **1.220,7 MiB** (chưa tính headroom ngoài giả định).
3. Nếu hai thế hệ cùng đầy trước khi TTL cũ hết, ước lượng nhu cầu gần **2.441,4 MiB** trước headroom, replication và bản sao Caffeine local. Nêu vì sao phải tính từng node/tầng cache.
4. Đề xuất vị trí của generation chuẩn và con trỏ Redis, luồng outbox/consumer, quy tắc không giảm và cơ chế phục hồi nếu Redis mất pointer.
5. Khi algorithm mới đã commit nhưng index đang build chưa xong, có nên bump ngay không? Nêu cách dùng trạng thái ready/switch hoặc index version.
6. Lập timeline R/W để chứng minh một reader cũ có thể ghi **g41** sau khi pointer thành **g42**, và giải thích tại sao nó không tự ghi đè **g42**.
7. Thiết kế warm-up chỉ cho 5% tổ hợp hot và giới hạn số batch đồng thời để không tạo cache stampede.
8. Đặt metric cho pointer lag, miss rate g42, source QPS, bộ nhớ hai thế hệ, event đảo thứ tự và version mismatch.
9. Khi phát hiện ranking g42 sai và muốn quay về logic cũ, vì sao nên triển khai logic đã xác minh dưới **generation g43**, thay vì trỏ ngược sang g41?

**Gợi ý:** Trong phạm vi thay đổi toàn bộ ranking, bump namespace là một cách tránh phải tìm hàng triệu key; đổi lại Redis và Caffeine vẫn giữ bản cũ đến TTL/cleanup. Kết quả đúng phụ thuộc vào **nguồn trả kết quả theo thế hệ g42**, con trỏ không quay lùi và việc người đọc có thực sự dùng con trỏ mới hay không.

## 18. Checklist thiết kế

- [ ] Có lý do thay **một nhóm key lớn** thay vì chỉ evict vài key bị ảnh hưởng.
- [ ] Đã phân biệt namespace generation, schema version, source version và TTL.
- [ ] Key bao gồm tenant/ngữ cảnh cần thiết và định danh generation đúng phạm vi.
- [ ] Có **nguồn chuẩn cho generation**, không dùng giá trị mặc định cũ khi metadata thất lạc.
- [ ] Chỉ chuyển generation theo thay đổi đã commit; nếu cần, dùng outbox/CDC và retry.
- [ ] Consumer áp dụng event trùng/đảo thứ tự **không làm pointer giảm**.
- [ ] Nguồn/index mới thực sự sẵn sàng trước khi reader g mới được phép nạp dữ liệu.
- [ ] Đã mô tả request đang chạy, race khi put vào generation cũ và khi nạp dữ liệu cũ vào generation mới.
- [ ] Multi-instance Caffeine, Redis chung và các tầng cache chọn cùng generation theo SLA.
- [ ] Có TTL/cleanup cho entry cũ, headroom nhiều thế hệ, admission và warm-up có giới hạn.
- [ ] Rollback nghiệp vụ không tái sử dụng generation cũ một cách thiếu kiểm soát.
- [ ] Đã đo pointer lag, generation regression, miss rate, source load, memory và stale/version mismatch.
- [ ] Đã kiểm thử failover, mất pointer, event trùng, nhanh hai lần bump, TTL và tenant isolation.

## Kết luận

**Phiên bản không gian khóa** giúp thay thế logic cả một thế hệ dữ liệu cache bằng cách đổi **con trỏ generation hiện hành**, thay vì tìm rồi xóa từng key thuộc thế hệ cũ. Nó đặc biệt có giá trị với kết quả tìm kiếm, projection tổng hợp hoặc thay đổi quy tắc trên diện rộng, nhưng không tự giải quyết nguồn đọc trễ, request đã giữ generation cũ, event đảo thứ tự hay chi phí lưu đồng thời nhiều thế hệ. Để áp dụng an toàn với Redis, Caffeine và Spring Cache, cần nguồn generation có thẩm quyền, quy tắc tăng không quay lùi, readiness/version của nguồn nạp, TTL và kế hoạch cleanup, cùng kiểm thử lỗi và đo độ mới, latency, tải nguồn và dung lượng.
