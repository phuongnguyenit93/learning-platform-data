# Chính sách loại bỏ mục ít được dùng gần đây (LRU)

## 1. Vì sao cache cần chính sách LRU?

Trong chương **Dung lượng và loại bỏ** của module **DATA_CACHING**, mục tiêu là thiết kế cache giúp giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Ta đã có thể lưu kết quả đọc vào Caffeine hoặc Redis; vấn đề tiếp theo là: **khi không đủ chỗ cho dữ liệu mới, cache phải giữ mục nào và loại bỏ mục nào?**

Giả sử API `GET /products/{id}/summary` được gọi 2.000 lần mỗi giây. Có hàng triệu sản phẩm, nhưng phần lớn request tập trung vào một tập sản phẩm vừa được người dùng xem. Không thể giữ mọi sản phẩm trong RAM của từng JVM. Nếu loại bỏ ngẫu nhiên, có thể vô tình xóa sản phẩm đang được truy cập liên tục. **Least Recently Used (LRU)** là chính sách dùng độ gần đây của lần truy cập để quyết định mục nên loại bỏ: khi cache cần chỗ, ưu tiên đẩy ra **mục lâu nhất chưa được sử dụng**.

LRU dựa trên một giả định hữu ích: *mục vừa được truy cập có xu hướng được truy cập lại trong tương lai gần* (tính cục bộ theo thời gian, temporal locality). Đây là giả định về workload, không phải định luật. Một ứng dụng quét tuần tự hàng triệu key chỉ một lần có thể khiến LRU hoạt động kém.

Sau bài học, người học cần:

- Diễn giải chính xác hit, miss và thứ tự sử dụng trong LRU; tự mô phỏng mục nào bị loại.
- Hiểu cách hiện thực LRU với hash map và danh sách liên kết hai chiều, cùng chi phí thời gian/bộ nhớ.
- Phân biệt **eviction theo dung lượng** với **TTL/expiration** và **invalidation** do dữ liệu đổi.
- Biết rằng LRU lý thuyết không đồng nghĩa với mọi chính sách loại bỏ của Caffeine và Redis.
- Chọn giới hạn cache, đo hiệu quả bằng hit rate, p95/p99, DB QPS, memory và thử với tải thực tế.

## 2. LRU hoạt động như thế nào?

Cache LRU có một **sức chứa** đã quy định, ví dụ tối đa ba key. Mỗi khi:

1. **Đọc trúng key (hit):** trả về value và đánh dấu key là *vừa được sử dụng*.
2. **Đọc trượt key (miss):** cần tải dữ liệu từ nguồn; nếu quyết định lưu vào cache, mục mới trở thành *vừa được sử dụng*.
3. **Ghi/cập nhật key có sẵn:** trong một hiện thực LRU thông dụng, key được đưa về vị trí *vừa được sử dụng*.
4. **Ghi key mới khi cache đầy:** loại bỏ key **ít được sử dụng gần đây nhất**, rồi thêm key mới.

Hình dung thứ tự từ **LRU** (trái, lâu nhất chưa được dùng) đến **MRU** (phải, vừa được dùng gần đây):

~~~text
Capacity = 3
Ban đầu:             [ ]
put(A):              [ A ]
put(B):              [ A, B ]
put(C):              [ A, B, C ]
get(A) => hit:       [ B, C, A ]
put(D) => evict B:   [ C, A, D ]
get(C) => hit:       [ A, D, C ]
put(E) => evict A:   [ D, C, E ]
~~~

| Thao tác | Hit/miss | Thứ tự LRU → MRU sau thao tác | Mục bị đẩy ra |
| --- | --- | --- | --- |
| `put(A)` | Ghi mới | A | Không |
| `put(B)` | Ghi mới | A, B | Không |
| `put(C)` | Ghi mới | A, B, C | Không |
| `get(A)` | Hit | B, C, A | Không |
| `put(D)` | Ghi mới, cache đầy | C, A, D | B |
| `get(C)` | Hit | A, D, C | Không |
| `put(E)` | Ghi mới, cache đầy | D, C, E | A |

Điểm thường nhầm: LRU **không chọn phần tử được thêm sớm nhất**; nó chọn phần tử *lâu nhất không được sử dụng*. Ví dụ trên, A được thêm trước B nhưng đã được đọc lại, vì vậy B mới bị loại khi D xuất hiện. Chính sách chỉ dựa vào thứ tự chèn ban đầu gọi là FIFO (First In, First Out).

Một **miss** không nhất thiết luôn dẫn đến ghi vào cache. Ứng dụng có thể không cache kết quả lỗi, dữ liệu quá lớn, dữ liệu nhạy cảm, kết quả hiếm dùng hoặc `null`. Quy tắc admission (có cho value vào cache hay không) là quyết định khác với eviction (phải loại mục nào).

### LRU đo độ gần đây, không đo số lần truy cập

Một key được đọc 1.000 lần trong quá khứ nhưng đã lâu chưa dùng có thể bị loại trước key chỉ vừa được đọc một lần. Chính sách **LFU (Least Frequently Used)** coi trọng tần suất; các biến thể kết hợp recency và frequency thường hợp lý hơn với workload có hot key lâu dài.

Nếu không biết dữ liệu nào sẽ được gọi tiếp, LRU là baseline đơn giản, dễ giải thích, nhưng cần kiểm chứng bằng request trace và số liệu thực tế.

## 3. Cấu trúc dữ liệu tạo LRU O(1)

Một LRU “chuẩn” thường ghép hai cấu trúc:

- **Hash map**: tra cứu từ key đến node trong thời gian kỳ vọng `O(1)`.
- **Danh sách liên kết hai chiều (doubly linked list)**: đặt node mới dùng ở đầu MRU; node ở đuôi là LRU. Khi có con trỏ node, việc tháo và đưa lên đầu mất `O(1)`.

~~~mermaid
flowchart LR
    H[Hash map: key → node] --> N2[Node B]
    L[Đầu LRU] <--> N1[Node A]
    N1 <--> N2
    N2 <--> N3[Node C]
    N3 <--> M[Đuôi MRU]
~~~

Sơ đồ diễn tả **thứ tự logic**, không phải layout bắt buộc. Hiện thực có thể đặt MRU ở đầu danh sách và LRU ở đuôi; điều quan trọng là cập nhật nhất quán.

Khi `get(B)`, thuật toán dùng hash map tìm node B, tháo B khỏi vị trí hiện tại rồi chuyển đến đầu MRU. Khi thêm D lúc đầy, chỉ cần lấy node LRU ở đầu/đuôi đã quy ước, xóa node khỏi danh sách và xóa key tương ứng khỏi hash map.

| Thao tác | Thời gian kỳ vọng | Ghi chú |
| --- | --- | --- |
| Tra cứu `get(key)` | `O(1)` | Hash map, sau đó cập nhật thứ tự |
| `put(key, value)` | `O(1)` | Có thể cần đẩy node LRU |
| Xóa một key | `O(1)` | Với node tra từ hash map |
| Tìm key cần loại | `O(1)` | Từ đầu/đuôi danh sách LRU |
| Bộ nhớ | `O(C)` | C là số entry tối đa; còn overhead map và các node |

Đây là **độ phức tạp kỳ vọng** của một hiện thực lý tưởng. Hash collision, tranh chấp luồng, cấp phát object và GC có thể làm độ trễ thực khác với `O(1)` trên giấy. LRU chính xác còn cần cập nhật metadata mỗi lần đọc, có thể tạo contention khi lượng request đồng thời rất lớn.

### Tự hiện thực LRU nhỏ bằng `LinkedHashMap`

Java cung cấp `LinkedHashMap` với chế độ `accessOrder = true`. Nó quản lý thứ tự theo lần truy cập và cho phép loại phần tử cũ nhất qua `removeEldestEntry`. Đây là ví dụ học thuật dễ kiểm tra hành vi LRU:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class LruMap<K, V> {
    private final Map<K, V> entries;

    public LruMap(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        entries = new LinkedHashMap<K, V>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
                return size() > capacity;
            }
        };
    }

    public synchronized V get(K key) {
        return entries.get(key);
    }

    public synchronized void put(K key, V value) {
        entries.put(key, value);
    }

    public synchronized int size() {
        return entries.size();
    }
}
~~~

~~~java
LruMap<String, Integer> cache = new LruMap<>(3);

cache.put("A", 10);
cache.put("B", 20);
cache.put("C", 30);
cache.get("A");          // A trở thành MRU
cache.put("D", 40);      // B bị loại

System.out.println(cache.get("B")); // null (miss)
System.out.println(cache.get("A")); // 10 (hit)
~~~

Giới hạn của ví dụ:

- `synchronized` giúp thao tác trên một `LruMap` không bị truy cập đồng thời không an toàn, nhưng toàn bộ đọc/ghi phải chờ chung một lock; dưới tải lớn có thể nghẽn. Chưa hỗ trợ tải từ nguồn một lần cho nhiều request miss.
- `LinkedHashMap` không có sẵn TTL, weight, thống kê, cơ chế chống stampede hay phân tán giữa các JVM. `get` trả `null` không phân biệt “key vắng mặt” với “key lưu value null”; ví dụ tránh lưu null.
- `capacity` giới hạn **số entry**, không giới hạn byte RAM. Một entry chứa payload 10 MB và một entry 100 byte vẫn được tính bằng nhau.
- Đây là mô hình để hiểu thuật toán, không phải lời khuyên tự xây cache production. Với ứng dụng Spring/Java, nên đánh giá thư viện cache đã xử lý concurrency và giới hạn tài nguyên như Caffeine.

## 4. Eviction khác expiration và invalidation

Ba cơ chế đều có thể khiến lần đọc tiếp theo bị cache miss, nhưng **nguyên nhân và mục đích khác nhau**.

| Cơ chế | Khi nào xảy ra? | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| **Eviction (LRU)** | Cache cần giải phóng sức chứa | Kiểm soát tài nguyên, giữ mục gần đây | Thêm D vào cache 3 mục thì B bị loại |
| **Expiration (TTL)** | Mục hết thời gian sống theo chính sách | Giới hạn tuổi dữ liệu hoặc thời gian giữ bản sao | Tên sản phẩm quá 5 phút từ khi ghi |
| **Invalidation** | Ứng dụng biết dữ liệu đã thay đổi | Không dùng value cũ sau cập nhật | Commit chỉnh sửa sản phẩm rồi xóa key |

**LRU không xác định dữ liệu đúng hay sai.** Một mục vừa được đọc nhưng chứa giá trị cũ vẫn có thể là MRU và tồn tại trong cache. Vì vậy hệ thống thường kết hợp giới hạn dung lượng với TTL và invalidation.

Một điểm dễ nhầm trong Caffeine:

- `expireAfterWrite` tính tuổi từ lúc ghi/thay thế value. Đọc hit **không kéo dài thời gian sống** của bản ghi.
- `expireAfterAccess` tính tuổi từ lần đọc/ghi gần nhất. Key được đọc liên tục có thể sống rất lâu nếu không có cơ chế giới hạn tuổi khác.
- LRU theo recency quyết định **nên đẩy ra mục nào khi cần chỗ**; không đồng nghĩa với tự hết hạn sau một khoảng thời gian cố định.

Với dữ liệu có yêu cầu độ mới, chỉ dùng `expireAfterAccess` cùng chính sách LRU có thể khiến hot key lưu bản cũ quá lâu. Hãy định nghĩa cửa sổ stale, chọn TTL thích hợp và phát invalidation sau khi dữ liệu nguồn được cập nhật thành công.

Trong Redis, một lệnh `GET` thông thường có thể ảnh hưởng metadata độ gần đây cho chính sách LRU nhưng **không tự gia hạn TTL** của key. Đây là sự khác biệt đáng chú ý so với cách cấu hình expiration theo access ở cache trong JVM.

## 5. LRU trong thực hành với Caffeine và Spring Cache

### 5.1. Không đồng nhất Caffeine với LRU thuần

Caffeine là cache hiệu năng cao trong bộ nhớ JVM. Khi cấu hình `maximumSize`, **chính sách loại bỏ theo dung lượng của Caffeine không phải một hàng đợi LRU chính xác**. Caffeine sử dụng chính sách lựa chọn thông minh dựa trên cả lịch sử gần đây và tần suất sử dụng (thường được mô tả là Window TinyLFU) để bảo vệ những mục có khả năng được dùng lại.

Điều đó có nghĩa là:

- `maximumSize(10_000)` quy định ngân sách số entry, **không bảo đảm “key lâu nhất chưa dùng chắc chắn bị đẩy ra tiếp theo”**.
- Đừng viết test khẳng định Caffeine phải loại đúng B trong ví dụ LRU A–B–C; hãy dùng `LruMap` ở phần trên cho test thuật toán LRU chuẩn.
- Với Caffeine, kiểm tra giới hạn, hit/miss, eviction, hành vi TTL và hiệu quả dưới workload thật. Một chính sách hiện đại có thể đạt hit rate tốt hơn LRU cơ bản.

### 5.2. Cấu hình giới hạn dung lượng

Ví dụ cấu hình Spring Boot cho cache dữ liệu tóm tắt sản phẩm:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.ben-manes.caffeine:caffeine")
}
~~~

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class ProductCacheConfig {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummary");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats());

        return manager;
    }
}
~~~

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSummary getSummary(String tenantId, long productId) {
        return repository.findSummary(tenantId, productId);
    }
}
~~~

Cần bổ sung các import cho service, interface repository và kiểu `ProductSummary` trong dự án thực. `key` bao gồm tenant lấy từ ngữ cảnh đã xác thực và ID để tránh trộn dữ liệu giữa tenant. Hành vi cache của `@Cacheable` yêu cầu gọi qua bean/proxy của Spring; gọi nội bộ cùng object có thể bỏ qua interceptor.

Thử nghiệm: gọi nhiều lần các key phổ biến xen với nhiều key ít dùng, đo `hitRate`, `missCount`, `evictionCount`; quan sát tác động khi thay `maximumSize` từ 1.000 lên 10.000 rồi 50.000. Đừng kết luận cấu hình lớn nhất là tốt nhất trước khi đo heap, GC và tải DB.

### 5.3. Khi entry có kích thước chênh lệch lớn

`maximumSize` giới hạn **số lượng**, không phản ánh kích thước bộ nhớ. Nếu cache chứa cả summary vài trăm byte lẫn báo cáo vài MB, ngân sách theo số entry dễ bị sai lệch.

Caffeine còn hỗ trợ `maximumWeight` với `Weigher` để đặt trọng số của từng entry và giới hạn tổng trọng số. Trọng số có thể là ước lượng byte hoặc chi phí nghiệp vụ. Tuy nhiên:

- `maximumSize` và `maximumWeight` là hai cách giới hạn thay thế nhau trong một builder; không dùng đồng thời.
- Trọng số được tính tại thời điểm entry được tạo/cập nhật; đừng mutate payload trong cache rồi giả định trọng số tự thay đổi.
- Trọng số và byte Java thực tế không giống nhau: overhead object, tham chiếu, hash table và GC vẫn phải được đo.

Hãy bắt đầu với ngân sách entry nếu value có kích thước gần nhau; chọn weight khi mức chênh lệch đủ lớn để ảnh hưởng tài nguyên.

## 6. LRU trong Redis: thuật toán xấp xỉ và phạm vi ảnh hưởng

Redis có thể làm cache dùng chung cho nhiều instance Spring. Khi bộ nhớ bị giới hạn bởi `maxmemory`, Redis có các chính sách loại bỏ key. Hai cấu hình liên quan đến LRU:

| Policy | Những key có thể bị loại | Khi nào cân nhắc |
| --- | --- | --- |
| `allkeys-lru` | Mọi key | Redis được dành riêng cho cache có thể bị eviction |
| `volatile-lru` | Chỉ các key có expiration/TTL | Chỉ muốn eviction trong tập key có TTL, cần hiểu rõ rủi ro thiếu key đủ điều kiện |
| `allkeys-lfu` | Mọi key, dựa trên tần suất truy cập ước lượng | Workload có key hot bền vững |
| `noeviction` | Không chủ động đẩy key để giải phóng memory | Dữ liệu không được mất do eviction; lệnh ghi cần bộ nhớ có thể lỗi khi chạm giới hạn |

Ví dụ trong `redis.conf` của **môi trường thử nghiệm**:

~~~conf
maxmemory 256mb
maxmemory-policy allkeys-lru
maxmemory-samples 10
~~~

`maxmemory` là ngân sách bộ nhớ Redis dùng để quyết định eviction; trong vận hành cần để **headroom** cho overhead, buffer, replication/AOF và tình huống tăng đột biến. `maxmemory-samples` điều chỉnh số key được lấy mẫu để lựa chọn ứng viên; tăng mẫu có thể giúp lựa chọn gần LRU hơn nhưng làm tăng chi phí xử lý.

**Redis không hiện thực LRU chính xác bằng danh sách đầy đủ của tất cả key.** Chính sách `allkeys-lru` và `volatile-lru` dùng cơ chế **LRU xấp xỉ dựa trên lấy mẫu**, nhằm giảm chi phí theo dõi mọi lần truy cập. Vì thế không được dự đoán chắc chắn Redis sẽ đẩy key lâu nhất chưa dùng trong toàn bộ tập key.

Ba lưu ý quan trọng:

1. Chính sách eviction hoạt động ở **phạm vi Redis instance**, không riêng từng namespace như `productSummary::` hay từng ứng dụng. Nếu nhiều nhóm dữ liệu chia sẻ Redis, `allkeys-lru` có thể loại key của nhóm khác. Nên tách workload cache khỏi dữ liệu cần lưu bền vững hoặc thiết kế ranh giới rõ ràng.
2. `volatile-lru` chỉ xét key có TTL. Nếu các key không TTL chiếm gần hết RAM, Redis có thể không tìm được đủ đối tượng phù hợp để evict và lệnh ghi cần bộ nhớ có thể thất bại.
3. TTL/expiration vẫn độc lập với eviction: key vừa được đọc có thể hết TTL; key chưa hết TTL vẫn có thể bị eviction khi thiếu bộ nhớ. Nếu Redis bị lỗi hoặc mất key, ứng dụng cần có đường tải lại dữ liệu nguồn với giới hạn tải phù hợp.

Quan sát trạng thái bằng Redis CLI:

~~~text
INFO stats
INFO memory
CONFIG GET maxmemory maxmemory-policy maxmemory-samples
~~~

Các chỉ số cần xem gồm `keyspace_hits`, `keyspace_misses`, `evicted_keys`, `expired_keys` và `used_memory`. Các bộ đếm này thường là thống kê **cộng dồn ở cấp Redis instance**; đo chênh lệch theo khoảng thời gian, không diễn giải trực tiếp thành metric riêng của một cache ứng dụng.

Trong Spring Cache, `RedisCacheManager` giải quyết việc lưu/đọc Redis và TTL; lựa chọn policy `allkeys-lru` nằm ở **cấu hình Redis**, không phải một thuộc tính của annotation `@Cacheable`. Nếu dùng Caffeine L1 + Redis L2, mỗi tầng có ngân sách và chính sách loại bỏ riêng.

## 7. Chọn sức chứa dựa trên working set và ngân sách bộ nhớ

**Working set** là tập key thực sự cần được truy cập lặp lại trong một khoảng thời gian có ý nghĩa, chẳng hạn 15 phút gần đây. Một cache phù hợp cần giữ được phần key thường được dùng lại, nhưng không nhất thiết giữ cả tổng số key của dữ liệu nguồn.

Giả sử ứng dụng có 200.000 sản phẩm, nhưng trong khoảng 15 phút chỉ có 12.000 ID được đọc lặp lại. Giới hạn 10.000 entry có thể giữ được phần lớn truy cập nếu phân bố hot key đủ lệch. Tuy vậy, không thể dự đoán hit rate chính xác chỉ từ số 12.000: cần xem **phân bố tần suất, thứ tự truy cập, kích thước value và biến thể key**.

### 7.1. Ước lượng bộ nhớ khởi đầu

Ví dụ 15.000 entry, giả sử key + value đã lưu trung bình 1,5 KiB:

~~~text
15.000 × 1,5 KiB = 22.500 KiB ≈ 22 MiB dữ liệu thô
~~~

Đây chỉ là phần payload ước lượng. Bộ nhớ thực có thể nhiều hơn do metadata cache, object header, reference, allocator, cấu trúc hash, fragmentation và GC. Nếu có ba instance, mỗi instance có Caffeine riêng: tổng RAM dành cho các bản sao có thể gần ba lần ngân sách mỗi instance; dữ liệu được phân bố giữa instance nên không nhất thiết trùng hoàn toàn.

Đối với Redis, cần xét chi phí key/value, cấu trúc dữ liệu, expiration metadata, fragmentation và buffer. Đừng đặt `maxmemory` bằng đúng lượng RAM vật lý khả dụng mà không dành headroom cho tiến trình và hạ tầng.

### 7.2. Điểm cân bằng giữa hit rate và chi phí

| Dung lượng cache | Tác động có thể xảy ra | Điều cần đo |
| --- | --- | --- |
| Quá nhỏ | Key hot bị loại liên tục, miss tăng, DB chịu tải | Miss, eviction, DB QPS, p95/p99 |
| Vừa với working set | Hit rate tăng, chi phí bộ nhớ hợp lý | Latency và memory theo tải ổn định |
| Rất lớn | Hit rate tăng ít, nhưng heap/GC hoặc RAM Redis cao hơn | Lợi ích biên của từng mức dung lượng |
| Không giới hạn | Nguy cơ OOM, swap hoặc áp lực hệ thống | Không chọn làm cấu hình production |

Cách chọn thực tế: đo trên cùng workload với nhiều mức capacity, vẽ **đường hit rate / DB QPS / p95 theo memory** rồi tìm điểm mà tăng thêm dung lượng không còn đem lại lợi ích đáng kể. Một hit rate 95% chưa chắc tốt nếu 5% miss rơi đúng vào các request đắt nhất và khiến p99 tăng.

Khi dùng nhiều tenant, một tenant có lưu lượng cao có thể đẩy gần hết dữ liệu tenant nhỏ ra khỏi cache. Nếu yêu cầu công bằng, cân nhắc tách namespace/cache với giới hạn riêng, quota theo tenant hoặc chính sách admission; LRU dùng chung không tự bảo đảm công bằng.

## 8. Các tình huống LRU dễ thất bại

### 8.1. Quét một lần làm ô nhiễm cache (scan pollution)

Một tập hot gồm `A, B, C` được đọc liên tục trong cache sức chứa 3. Bây giờ hệ thống quét `X1, X2, X3, X4` và mỗi key chỉ dùng đúng một lần. LRU chuẩn sẽ nhận các key mới và liên tục đẩy A, B, C ra ngoài. Khi request quay về hot set, tất cả đều miss.

~~~text
Hot set ban đầu:     [ A, B, C ]
Quét X1, X2, X3:     [ X1, X2, X3 ]
Quay lại A, B, C:    phải nạp lại từ nguồn
~~~

Giải pháp có thể là **không cache dữ liệu quét một lần**, dùng chính sách admission ưu tiên key có khả năng được truy cập lại, hoặc dùng eviction kết hợp tần suất như Window TinyLFU/LFU. Caffeine thường phù hợp hơn tự viết LRU cứng trong các workload như vậy.

### 8.2. Cache thrashing khi working set lớn hơn capacity

Nếu request liên tục quay vòng qua 1.001 key với cache LRU capacity 1.000, theo thứ tự tuần tự bất lợi, gần như mọi request có thể miss: key vừa bị loại lại được gọi tiếp. Đây là tình huống thrashing.

Cách xử lý không chỉ là “tăng thêm một entry”: cần kiểm tra phân bố key, phân đoạn cache, mức độ cạnh tranh giữa tenant, giá trị thực của việc cache và giới hạn tài nguyên hợp lý.

### 8.3. Một key rất lớn làm mất nhiều entry nhỏ

Nếu giới hạn chỉ theo số entry, một value 20 MB được đối xử ngang value 200 byte. Cache có thể chạm giới hạn heap dù số entry chưa lớn. Dùng kích thước tối đa cho payload, cân nhắc weight và không cache phản hồi quá lớn hoặc ít có khả năng tái sử dụng.

### 8.4. Eviction làm tăng stampede

Khi một hot key vừa bị loại hoặc hết TTL, hàng trăm request đồng thời có thể cùng miss và cùng gọi DB (**cache stampede**). LRU không giải quyết được vấn đề này.

Hãy đo số lần nạp nguồn theo key và cân nhắc single-flight trong một JVM, giới hạn đồng thời, TTL jitter hoặc phối hợp phân tán khi thật cần. `@Cacheable(sync = true)` hỗ trợ đồng bộ hóa nạp value tùy cache provider, **không tự đồng bộ giữa nhiều JVM** và không kết hợp với `unless` trong cùng annotation.

### 8.5. Dùng LRU để che lỗi dữ liệu cũ

LRU giữ value vừa đọc, **kể cả khi nguồn dữ liệu đã đổi**. Invalidation phải đi theo sự kiện cập nhật nghiệp vụ và TTL theo yêu cầu độ mới. Khi có nhiều instance, xóa Redis L2 không tự xóa mọi Caffeine L1. Hãy dùng chiến lược invalidation nhiều instance, TTL dự phòng hoặc revision, theo mức stale cho phép.

## 9. Phân biệt LRU với các chính sách khác

| Chính sách | Cơ sở lựa chọn | Điểm mạnh | Hạn chế đáng chú ý |
| --- | --- | --- | --- |
| **LRU** | Lần truy cập gần đây | Dễ hiểu, hợp tính cục bộ theo thời gian | Dễ bị scan pollution và thrashing |
| **FIFO** | Thời điểm đưa vào cache | Đơn giản | Không bảo vệ mục vừa được dùng lại |
| **LFU** | Số lần truy cập, thường có cơ chế già hóa | Giữ key hot lâu dài | Có thể chậm thích nghi khi hot set thay đổi |
| **Random** | Chọn ngẫu nhiên trong tập đủ điều kiện | Metadata ít, triển khai đơn giản | Không khai thác recency/frequency |
| **Window TinyLFU** | Kết hợp cửa sổ gần đây và thống kê tần suất để quyết định admission/eviction | Thường chống quét tốt, phù hợp workload đa dạng | Khó dự đoán chính xác key nào sẽ bị đẩy ra |

**Không có chính sách tốt nhất cho mọi workload.** Nếu dữ liệu đọc theo chuỗi thời gian có tính cục bộ mạnh, LRU có thể đủ. Với luồng request có các hot key bền vững xen một lượng lớn key đọc một lần, chính sách admission có tính đến tần suất có thể hữu ích. Đặt giả thuyết rồi đo.

## 10. Đo LRU và tác động lên hiệu quả vận hành

### 10.1. Chỉ số bắt buộc

| Nhóm | Metric | Cách diễn giải |
| --- | --- | --- |
| Khả năng phục vụ từ cache | `hits`, `misses`, hit rate | Cache có tránh được đọc nguồn không? |
| Eviction | Số lần eviction và tốc độ tăng | Có đang phải liên tục đẩy key khi tải ổn định? |
| Expiration | Số key hết TTL | Phân biệt miss do hết hạn và miss do thiếu capacity |
| Sức chứa | Entry count/weight, heap, Redis used memory | Đã gần ngân sách chưa, giá trị có quá lớn không? |
| Độ trễ | API p50/p95/p99; cache hit/miss latency | Người dùng có thực sự được lợi? |
| Tải nguồn | DB reads/giây, query p95, pool connection | Eviction có đẩy áp lực về DB không? |
| Đúng đắn | Stale reads, lỗi chia sẻ key, kết quả sau cập nhật | Cache có giữ đúng hợp đồng dữ liệu? |

Công thức đơn giản:

~~~text
hit_rate = hits / (hits + misses)

miss_rate = misses / (hits + misses)

database_reads_from_misses ≈ requests × miss_rate
~~~

Phép xấp xỉ cuối **chỉ đúng** nếu mỗi miss gây đúng một lần đọc nguồn; trong thực tế có cache nhiều tầng, negative caching, batch loading, single-flight, background refresh và các request không được cache. Cần đo DB QPS thực thay vì dùng công thức như kết quả chính thức.

Ở Redis, tính hit rate theo **chênh lệch bộ đếm** trong một khoảng đo:

~~~text
interval_hit_rate =
    Δkeyspace_hits / (Δkeyspace_hits + Δkeyspace_misses)
~~~

Nếu Redis phục vụ nhiều ứng dụng, đây là hit rate **toàn instance**; muốn phân tích riêng một nghiệp vụ, đo thêm ở tầng ứng dụng. Với Caffeine `recordStats()`, có thể đọc số lần hit/miss/eviction của cache, hoặc đưa metric vào Micrometer/Actuator trong ứng dụng Spring nếu đã cấu hình giám sát.

### 10.2. Kịch bản thí nghiệm kiểm chứng

Giữ một workload cố định: 100.000 key khả dĩ, 80% request tập trung vào 10% key phổ biến, 20% trải đều phần còn lại; đọc nhiều hơn ghi; số request và concurrency cố định. Đây là tải **giả định để thực hành**, không đại diện cho mọi hệ thống.

Chạy các trường hợp sau:

1. **Không cache:** đo baseline p50/p95/p99 và DB QPS.
2. **LRU tham chiếu:** dùng `LruMap` hoặc mô phỏng đơn luồng với capacity 100, 1.000, 10.000; kiểm tra hit/miss và thứ tự eviction.
3. **Caffeine:** giữ cùng tập key và capacity tương ứng, đo hiệu năng và tỉ lệ hit của policy thực tế. Không kỳ vọng Caffeine loại đúng cùng key như LRU tham chiếu.
4. **Redis:** chạy với cấu hình `allkeys-lru` trong môi trường Redis dành riêng cho bài thử; đặt giới hạn memory có headroom và đo keyspace hit/miss, evicted keys, used memory, latency mạng.
5. **Thay đổi workload:** thêm một đợt quét 30.000 key chỉ đọc một lần; đo mức độ scan pollution và thời gian phục hồi hit rate.
6. **Thử lỗi:** làm một hot key bị eviction rồi gửi nhiều request đồng thời; kiểm tra DB QPS và việc nạp trùng. Sau đó chỉnh sửa dữ liệu nguồn để xác minh invalidation/TTL vẫn đúng.

Bảng ghi kết quả gợi ý:

| Cấu hình | Capacity/Memory | Hit rate | Eviction/s | API p95 | DB reads/s | Memory dùng |
| --- | --- | --- | --- | --- | --- | --- |
| Không cache | Không áp dụng | 0% | 0 | Đo | Đo | Đo |
| Caffeine nhỏ | 1.000 entry | Đo | Đo | Đo | Đo | Đo |
| Caffeine vừa | 10.000 entry | Đo | Đo | Đo | Đo | Đo |
| Redis LRU | 256 MiB (ví dụ) | Đo | Đo | Đo | Đo | Đo |

**Tiêu chí:** đánh giá trên cùng khoảng chạy và tập request; quan sát lúc cold và sau khi warm cache. Lấy p95/p99 và DB QPS để đảm bảo việc tăng hit rate không đi kèm tăng bất thường về bộ nhớ, GC hoặc lỗi nguồn.

## 11. Bài tập tự kiểm tra và bài thực hành cuối

### Bài tập 1 — Tính tay LRU

Cache có capacity 4. Thực hiện lần lượt:

~~~text
put(A), put(B), put(C), put(D),
get(B), get(A), put(E), get(C), put(F)
~~~

Trước khi xem đáp án, ghi lại thứ tự LRU → MRU sau mỗi thao tác và dự đoán hai mục bị loại.

**Đáp án giải thích:**

~~~text
Sau put A, B, C, D: [A, B, C, D]
Sau get(B):         [A, C, D, B]
Sau get(A):         [C, D, B, A]
Sau put(E):         [D, B, A, E]    evict C
Sau get(C):         [D, B, A, E]    miss, chưa nạp lại
Sau put(F):         [B, A, E, F]    evict D
~~~

Chú ý: `get(C)` trong bài này chỉ là một lần tìm không trúng, **không tự nạp lại C**. Nếu ứng dụng dùng cache-aside và tải lại C từ DB rồi cache C, thứ tự và mục bị evict ở các bước tiếp theo sẽ khác. Khi mô phỏng LRU, cần ghi rõ hành vi miss.

### Bài tập 2 — Phân tích thuật toán

Viết phép thử cho `LruMap` với capacity 3:

- Đọc lại A để bảo vệ nó trước khi thêm D; xác minh B bị loại.
- Cập nhật B đang có trong cache và quan sát B thành MRU.
- Tăng số key lên 10 nhưng đảm bảo `size() <= 3` sau từng thao tác.
- Chạy nhiều luồng để thấy `synchronized` bảo vệ cấu trúc dữ liệu nhưng tạo điểm chờ; không dùng kết quả này như benchmark của Caffeine.

### Bài tập 3 — Chọn chính sách cho dịch vụ thực

Giả sử một API sản phẩm chạy trên ba JVM, mỗi JVM được phép dùng tối đa 128 MiB cho cache; dữ liệu thay đổi hằng ngày nhưng một vài sản phẩm có thể được cập nhật nhiều lần trong một giờ. Hãy thiết kế:

1. Key gồm định danh sản phẩm và tenant nếu dữ liệu phân vùng theo tenant; không đưa toàn bộ request vào key.
2. Giới hạn entry hoặc weight theo kích thước value thực tế; dành headroom cho heap và GC.
3. TTL hoặc invalidation theo yêu cầu độ mới của tên/danh mục; nêu ranh giới đối với giá/tồn kho.
4. Chính sách đo hit/miss/eviction, DB QPS, p95/p99; giả thuyết LRU đủ tốt hay nên dùng policy có admission theo tần suất.
5. Kịch bản quét nhiều key một lần, hot-key stampede và restart một JVM.

Không bắt buộc dùng cache nhiều tầng. Chỉ thêm Redis khi nhu cầu chia sẻ giữa instance, độ trễ đo được và chi phí vận hành cho thấy lợi ích. Nếu kết hợp Caffeine L1 và Redis L2, phải quản lý eviction, TTL và invalidation của **từng tầng**, không suy ra rằng xóa ở một tầng sẽ tự động xóa ở tầng kia.

## 12. Tổng kết kiến thức cần nắm

- **LRU loại mục lâu nhất chưa được sử dụng**, không nhất thiết là mục được thêm sớm nhất hoặc mục ít truy cập nhất từ trước đến nay.
- Một LRU chuẩn có thể hiện thực bằng **hash map + doubly linked list** để đạt `O(1)` kỳ vọng cho `get/put/evict`; `LinkedHashMap(accessOrder=true)` giúp minh họa trong Java.
- **Eviction để kiểm soát dung lượng**; **TTL kiểm soát tuổi dữ liệu**; **invalidation phản ứng khi dữ liệu nguồn đổi**. Chúng bổ sung cho nhau.
- **Caffeine không cam kết LRU chính xác** khi dùng `maximumSize`; Redis `allkeys-lru` là **LRU xấp xỉ**. Hãy kiểm thử hành vi đúng theo provider.
- Giới hạn dung lượng phải được chọn theo working set, kích thước entry và mục tiêu latency/DB QPS; LRU có thể thất bại trước scan pollution, thrashing hoặc stampede.
- Mục tiêu cuối cùng của module **DATA_CACHING** vẫn là **giảm độ trễ và tải nguồn dữ liệu mà bảo toàn mức độ đúng, mới và ngân sách bộ nhớ đã cam kết**. Chọn chính sách eviction bằng workload và số liệu, không chỉ từ tên thuật toán.
