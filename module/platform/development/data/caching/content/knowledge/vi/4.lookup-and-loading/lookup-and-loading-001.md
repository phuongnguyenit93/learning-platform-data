# Luồng đọc theo chiến lược cache-aside

> **Học phần:** DATA_CACHING · **Chương:** Tra cứu và nạp

Cache-aside (còn gọi là *lazy loading* ở tầng ứng dụng) là chiến lược đọc dữ liệu trong đó **ứng dụng tự kiểm tra cache trước**. Nếu đã có giá trị hợp lệ (*cache hit*), ứng dụng trả kết quả từ cache; nếu chưa có (*cache miss*), ứng dụng đọc nguồn dữ liệu chuẩn, tạo biểu diễn cần thiết, ghi vào cache theo chính sách rồi trả kết quả. Cache được nạp theo nhu cầu thực tế thay vì nạp toàn bộ dữ liệu từ đầu.

Đây là một chiến lược phổ biến khi cần giảm độ trễ và tải database nhưng vẫn kiểm soát được phạm vi dữ liệu, tuổi dữ liệu, dung lượng và hành vi khi cache có sự cố. Trong module **DATA_CACHING**, việc hiểu chính xác đường đọc này là nền tảng cho thiết kế cache key, TTL, eviction, invalidation, xử lý cache stampede, cache phân tán và thực hành với Caffeine, Redis, Spring Cache.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải từng bước của một lần đọc cache-aside và phân biệt *hit*, *miss*, *load* và *write-back-to-cache*.
2. Thiết kế key và value phù hợp với nguồn dữ liệu và phạm vi chia sẻ kết quả.
3. Giải thích hậu quả của TTL, invalidation, lỗi cache, dữ liệu không tồn tại và các request đồng thời.
4. Nhận ra tình huống nhiều request cùng miss (*cache stampede*) hoặc dữ liệu cũ được nạp lại sau cập nhật.
5. Triển khai một ví dụ đọc bằng Spring Cache/Caffeine hoặc Redis, hiểu giới hạn của các annotation.
6. Đo hit rate, độ trễ, số lượt đọc nguồn và mức tiêu thụ tài nguyên để đánh giá hiệu quả thực tế.

## 2. Luồng đọc cơ bản: hit và miss

### 2.1. Sơ đồ

~~~mermaid
flowchart TD
    A["Request đọc dữ liệu"] --> B["Chuẩn hóa đầu vào, xác định phạm vi quyền, tạo cache key"]
    B --> C["GET key từ cache"]
    C --> D{"Có giá trị hợp lệ?"}
    D -->|"Hit"| E["Giải mã/kiểm tra value, trả kết quả"]
    D -->|"Miss"| F["Đọc nguồn dữ liệu chuẩn"]
    F --> G{"Nguồn trả kết quả?"}
    G -->|"Có"| H["Tạo value đúng hợp đồng và ghi cache với TTL"]
    H --> I["Trả kết quả"]
    G -->|"Không tìm thấy"| J["Trả 404 hoặc áp dụng negative-cache policy"]
    G -->|"Lỗi nguồn"| K["Trả lỗi hoặc fallback theo chính sách đã định"]
~~~

Đường đi của một request có thể được mô tả bằng mã giả:

~~~text
read(input):
    authorize(input)
    key = buildKey(input)

    cached = cache.get(key)
    if cached is valid:
        return decode(cached)             # cache hit

    result = source.read(input)           # cache miss
    if result exists:
        cache.put(key, encode(result), ttl)
    return result
~~~

Mã giả thể hiện ý tưởng, **chưa xử lý lỗi cache, đồng thời và tính đúng đắn khi dữ liệu thay đổi**. Các trường hợp đó sẽ được phân tích ở phần sau.

### 2.2. Ví dụ: đọc chi tiết sản phẩm

Một API `GET /products/735` cần trả thông tin công khai của sản phẩm. Đầu vào nghiệp vụ gồm `tenantId = 17`, `productId = 735`, `locale = vi`. Ứng dụng tạo key:

~~~text
catalog:product-public:v2:tenant=17:locale=vi:id=735
~~~

Giả sử Redis đang trống:

| Thời điểm | Hành động | Tác động |
| --- | --- | --- |
| Request A | `GET key` → miss | Chưa trả được kết quả |
| Request A | Đọc sản phẩm 735 từ database | Nguồn chuẩn phải làm việc |
| Request A | Ghi DTO vào cache, TTL 300 giây | Bắt đầu có dữ liệu tái sử dụng |
| Request A | Trả DTO cho client | Hoàn tất lần đọc đầu |
| Request B đến sau | `GET key` → hit | Không cần đọc lại database |
| Sau TTL hoặc eviction | `GET key` → miss | Phải đọc và nạp lại từ nguồn |

**Không phải cứ cache miss là lỗi.** Miss là tình huống bình thường khi khóa lần đầu được đọc, vừa hết hạn, vừa bị vô hiệu hóa hoặc bị eviction vì áp lực bộ nhớ.

### 2.3. Bốn nguồn tạo cache miss

1. **Cold miss:** chưa có entry vì ứng dụng mới khởi động hoặc namespace mới được triển khai.
2. **TTL expiration:** entry hết thời gian hợp lệ theo chính sách.
3. **Capacity eviction:** entry bị loại để lấy chỗ cho dữ liệu khác, dù có thể chưa hết TTL.
4. **Explicit invalidation:** ứng dụng xóa/đổi version vì nguồn dữ liệu đã thay đổi.

Mỗi loại miss có cách xử lý vận hành khác nhau. Cold miss có thể cần làm nóng cache có kiểm soát; hết TTL đồng loạt có thể gây đỉnh tải; eviction cao liên tục có thể báo hiệu working set vượt ngân sách RAM; invalidation thường là hành vi cần thiết để giữ tính mới.

## 3. Cache-aside có những thành phần nào?

| Thành phần | Trách nhiệm | Điều cần làm rõ |
| --- | --- | --- |
| Client/API | Yêu cầu một biểu diễn dữ liệu | Kết quả có thay đổi theo tenant/user/locale không? |
| Ứng dụng | Kiểm tra quyền, tạo key, quyết định đọc và nạp | Key có bao gồm mọi đầu vào ảnh hưởng kết quả? |
| Cache | Lưu bản sao có giới hạn tuổi/dung lượng | TTL, serializer, max size, chính sách lỗi |
| Nguồn dữ liệu chuẩn | Cung cấp dữ liệu đúng theo hợp đồng hệ thống | Database, hệ thống ngoài hoặc phép tính nghiệp vụ |
| Đường cập nhật | Ghi nguồn và kích hoạt làm mới cache | Invalidation sau commit, đồng bộ nhiều instance |
| Quan sát | Đo hit, miss, latency, load, stale và lỗi | Có cải thiện thực sự so với baseline không? |

Tư tưởng cốt lõi: **cache là bản sao có thể xây lại từ nguồn**, không được tự trở thành nơi duy nhất chứa dữ liệu nghiệp vụ quan trọng. Nếu nguồn không đọc được, khả năng trả một bản sao đã cache có an toàn hay không là quyết định nghiệp vụ riêng; cache-aside mặc định không giải quyết tính sẵn sàng của nguồn.

### 3.1. Chọn đơn vị value trước

Cùng một endpoint có thể cache:

- **Một DTO theo ID:** `ProductPublicView`. Dễ tái sử dụng giữa nhiều luồng, invalidation thường theo ID.
- **Một kết quả truy vấn:** tập ID hoặc DTO theo filter. Hiệu quả khi query đủ đắt và tham số lặp lại.
- **Một trang phân trang:** filter + sort + page/cursor + size. Có thể giảm latency của các trang “nóng”.
- **Một tập hợp nghiệp vụ:** danh sách ID “sản phẩm nổi bật”, “top 20 danh mục”. Phải cập nhật membership và thứ tự.

Cache-aside là **cách đọc/nạp**, không quy định value phải là loại nào. Đơn vị càng lớn thì có thể tiết kiệm được nhiều thao tác trên hit, nhưng thường khó invalidation và tốn dung lượng hơn.

### 3.2. Thiết kế key cho cùng ngữ nghĩa và cùng quyền

Key `product:735` không đủ nếu sản phẩm có thể khác nhau giữa các tenant. Một key có thể áp dụng:

~~~text
<service>:<cache-purpose>:v<contract>:tenant=<id>:locale=<lang>:id=<id>
~~~

Một cache query cần thêm filter và sort chuẩn hóa, size/page hoặc cursor. Cần tránh key chứa token truy cập, cookie, bí mật hoặc dữ liệu cá nhân thô. **Prefix phiên bản cache** giúp tránh đọc giá trị theo hợp đồng serialization cũ khi kiểu dữ liệu/ý nghĩa đã thay đổi.

Key phải deterministic: hai request có cùng ngữ nghĩa và phạm vi truy cập tạo cùng key; hai request cho ra dữ liệu khác nhau không được vô tình dùng cùng key.

## 4. Điều gì xảy ra khi cache hit?

Đường hit điển hình:

~~~text
request -> validate/authorize -> build key -> cache GET
        -> deserialize -> response
~~~

Hit được xem là tốt khi:

1. Entry đúng key và **đúng schema**.
2. Entry chưa hết hạn theo chính sách.
3. Nội dung được phép trả cho người đang yêu cầu.
4. Độ cũ còn nằm trong giới hạn nghiệp vụ.

Không nên nhầm “cache trả ra value” với “value chắc chắn đúng”. Ví dụ: sản phẩm vừa chuyển từ tenant A sang B, nhưng key cũ chưa bị invalidation; TTL chưa hết không có nghĩa việc trả dữ liệu vẫn hợp lệ.

Nếu dữ liệu phải mới ngay sau mỗi thay đổi (ví dụ quyền truy cập bị thu hồi), cache-aside thông thường với TTL và invalidation bất đồng bộ có thể không đáp ứng yêu cầu. Cần chọn cơ chế nhất quán mạnh hơn, version/validation với nguồn, hoặc không cache đường đọc nhạy cảm đó.

### 4.1. Chi phí hit không bằng 0

Hit vẫn phải trả chi phí xây key, hash, tra cứu, truyền mạng nếu Redis ở xa, deserialize, tạo response và có thể kiểm tra quyền. Caffeine in-process thường bỏ được chặng mạng nhưng mỗi instance giữ bản cache riêng; Redis chia sẻ giữa các instance nhưng phát sinh I/O mạng và chi phí vận hành.

Khi nguồn dữ liệu vốn rất nhanh hoặc hit rate thấp, chi phí tra cache có thể làm đường đọc **chậm hơn**.

## 5. Điều gì xảy ra khi cache miss?

Đường miss có thêm nguồn chuẩn và bước ghi cache:

~~~text
request -> cache GET (miss) -> source READ -> create DTO
        -> serialize -> cache SET + TTL -> response
~~~

Tùy yêu cầu, bước ghi cache có thể được tổ chức sao cho lỗi ghi không làm mất kết quả đã đọc từ nguồn. Tuy vậy, ứng dụng phải quyết định rõ: lỗi cache được phép bỏ qua hay cần trả lỗi vì cache là thành phần bắt buộc của hệ thống? Không tự nuốt mọi lỗi nếu việc đó che giấu kết quả sai hoặc phá vỡ chính sách vận hành.

### 5.1. Phân biệt “không có dữ liệu” và “lỗi khi đọc”

| Tình huống | Ý nghĩa | Hành vi nên xem xét |
| --- | --- | --- |
| Key cache không tồn tại | Chưa có bản sao | Đọc nguồn |
| Nguồn trả “không tìm thấy” | Đối tượng có thể không tồn tại | Trả 404 hoặc negative-cache có điều kiện |
| Nguồn timeout | Không xác định dữ liệu có tồn tại không | Báo lỗi/tái thử có giới hạn; không ghi “not found” |
| Cache không kết nối được | Không thể sử dụng bản sao | Có thể bypass cache để đọc nguồn nếu chính sách cho phép |
| Payload cache hỏng/không giải mã được | Không thể tin value | Ghi nhận lỗi, loại bỏ/bỏ qua entry phù hợp và đọc nguồn |

Nếu cache-aside không phân biệt timeout nguồn với “not found”, hệ thống có thể vô tình cache **kết quả âm tính sai** và khiến lỗi kéo dài sau khi nguồn phục hồi.

### 5.2. Negative caching

Khi một ID không tồn tại bị truy vấn lặp lại rất nhiều lần, việc luôn miss rồi đọc DB là tốn kém. Có thể lưu một **sentinel “NOT_FOUND”** với TTL ngắn, nếu nghiệp vụ chấp nhận.

Ví dụ:

~~~text
product-public:v2:t17:id9999 -> NOT_FOUND (TTL 15 giây)
~~~

Chỉ negative-cache một kết quả **được xác nhận không tồn tại**; không cache timeout hay lỗi server như thể là 404. Cần xử lý khi đối tượng mới được tạo ngay sau đó: invalidation sentinel hoặc giới hạn TTL đủ thấp. Key âm tính vẫn phải chứa tenant và mọi yếu tố quyền; **403/không được phép** không đồng nghĩa **không tồn tại**, đặc biệt khi chính sách bảo mật cố tình che giấu sự tồn tại của tài nguyên.

### 5.3. Không bắt buộc mọi miss đều đưa vào cache

Có thể bỏ qua việc lưu những value quá lớn, chỉ đọc một lần, dữ liệu nhạy cảm hoặc kết quả không phù hợp. Một số hệ thống áp dụng admission policy: chỉ cache sau khi quan sát khóa có khả năng được truy cập lại. Khi cache trả về null do nguồn không tồn tại, cần biết framework/provider có đang cache null hay không.

## 6. Triển khai với Spring Cache

### 6.1. Ví dụ tối giản: ứng dụng chọn key và định nghĩa loader

Trong Spring Boot, `@Cacheable` thể hiện mô hình “nếu đã có trong cache thì không gọi phương thức; nếu miss thì chạy phương thức và dùng kết quả để điền cache”, khi annotation được áp dụng qua cơ chế Spring Cache.

~~~java
public record ProductPublicView(
        long id,
        String name,
        long amountMinor,
        String currency
) {}
~~~

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productPublicViewV2",
        key = "#tenantId + ':' + #productId + ':' + #locale",
        unless = "#result == null"
    )
    public ProductPublicView findPublic(long tenantId, long productId, String locale) {
        return repository.findPublicView(tenantId, productId, locale)
                .orElse(null);
    }
}
~~~

Ví dụ giả định `repository.findPublicView` trả về DTO công khai đã được giới hạn tenant và locale. Nếu giá hiển thị theo người dùng, khu vực hay hợp đồng khách hàng, phải tách representation hoặc bổ sung các chiều dữ liệu vào key. Đoạn code không xử lý trường hợp quyền truy cập riêng: **kiểm tra quyền phải được thực hiện trên đường gọi phù hợp ngay cả khi cache hit**.

Một cấu hình có `@EnableCaching` và `CacheManager` thích hợp là cần thiết. Spring Cache là abstraction; công nghệ lưu trữ thực tế có thể là Caffeine hoặc Redis và TTL được cấu hình ở provider, không được định nghĩa bởi `@Cacheable` trong ví dụ này.

### 6.2. Đọc hai lần để nhìn rõ hành vi

Giả sử cache ban đầu rỗng:

~~~text
Call #1: findPublic(17, 735, "vi")
         -> cache miss
         -> thực thi repository.findPublicView(...)
         -> cache put
         -> trả ProductPublicView

Call #2: findPublic(17, 735, "vi")
         -> cache hit
         -> phương thức và repository không được gọi
         -> trả ProductPublicView từ cache
~~~

Giữa hai lần gọi, nếu entry hết TTL, bị eviction hoặc bị invalidation, lần #2 trở thành miss. Để chứng minh cache có hiệu lực, cần đo số lần gọi repository/DB và metrics cache thay vì chỉ quan sát thời gian đáp ứng.

### 6.3. Lưu ý quan trọng khi dùng annotation

- `@Cacheable` áp dụng qua proxy trong cấu hình Spring AOP thông thường; gọi một phương thức được gắn annotation từ chính phương thức khác trong cùng object (*self-invocation*) có thể **không đi qua cache interceptor**.
- Mặc định, **không nên giả định** lỗi Redis tự động được bỏ qua. Nếu cache provider ném exception, request có thể thất bại trừ khi hệ thống cấu hình chính sách xử lý lỗi thích hợp.
- `unless = "#result == null"` khiến kết quả null không được ghi cache trong ví dụ này, tránh vô tình negative-cache lâu.
- `@Cacheable(sync = true)` có thể phối hợp tải cho cùng key nếu cache provider hỗ trợ, nhưng **không đồng nghĩa** khóa phân tán xuyên mọi instance và mọi backend.
- Cần kiểm tra loại value và serializer khi chuyển DTO/cache schema; v2 không được đọc nhầm bytes của v1.

### 6.4. Caffeine hay Redis cho cùng chiến lược?

| Khía cạnh | Caffeine (trong JVM) | Redis (dùng chung) |
| --- | --- | --- |
| Lookup | Thường không cần round trip mạng | Cần kết nối/đọc từ Redis |
| Chia sẻ giữa instance | Mỗi JVM có cache riêng | Nhiều instance đọc cùng keyspace |
| Lúc scale-out | Instance mới thường cache lạnh | Có thể tận dụng dữ liệu Redis đã có |
| Invalidation | Cần xử lý riêng trên mọi instance | Xóa key tại Redis ảnh hưởng các reader Redis |
| Đồng thời miss cùng key | Có thể phối hợp local theo khả năng API/provider | Cần xem cơ chế phối hợp cluster; GET/SET riêng không ngăn stampede |
| Vận hành | Giới hạn heap, GC và cache size | TTL, memory, eviction, mạng, availability, serialization |

**Không có lựa chọn đúng cho mọi workload.** Đơn vị dữ liệu, độ trễ nguồn, mức lặp của key, thời hạn chấp nhận stale và mô hình triển khai quyết định lựa chọn.

## 7. Tình huống đồng thời: cache stampede

Giả sử `product:735` rất nóng. Khi TTL hết hạn đúng giờ cao điểm, 500 request cùng đến trước khi có request nào ghi giá trị mới:

~~~text
        Request 1  --miss--\
        Request 2  --miss---\
        Request 3  --miss---->  Database  (nhiều query giống nhau)
                ...         /
        Request 500 --miss--/
~~~

Đây là *cache stampede* hay *thundering herd*: cache vẫn hoạt động nhưng nhiều request cùng bỏ qua lợi ích tái sử dụng và dồn vào nguồn, có thể gây đột biến query/s, connection wait và p99.

### 7.1. Cách giảm stampede theo mức độ cần thiết

1. **Gộp request theo key trong một instance (single-flight):** một loader làm việc, các request cùng key dùng kết quả đó. Ví dụ API nạp đồng bộ theo key trong cache local; kiểm tra tính năng của provider.
2. **Phối hợp phân tán khi dùng nhiều instance:** có thể dùng lock ngắn theo key hoặc cơ chế tương đương; phải xác định timeout, lease, xử lý chủ lock chết và cách request khác đợi/fallback. Lock không được giữ vô thời hạn.
3. **TTL jitter:** phân tán thời điểm hết hạn giữa nhiều key, tránh hàng loạt key cùng expire; với **một** key siêu nóng, jitter giữa các key vẫn không ngăn mọi request cùng miss key đó.
4. **Refresh trước hết hạn:** làm mới dữ liệu nóng theo lịch/chính sách, kiểm soát số loader; đánh giá có thể trả giá trị cũ trong lúc refresh hay không.
5. **Giới hạn đồng thời, rate limit hoặc backpressure ở nguồn:** tránh cho hàng nghìn miss phá hủy database.

Không phải lúc nào cũng cần thêm distributed lock. Nếu cache hit cao, mức tải thấp và DB chịu được đợt miss, cơ chế đơn giản có thể tốt hơn. Quyết định dựa trên số liệu tải và giới hạn độ mới.

### 7.2. Cache lỗi và cache lạnh cùng lúc

Khi Redis mất kết nối, mọi request có thể đi thẳng đến DB nếu ứng dụng cho phép bypass. Đây là lựa chọn tăng tính sẵn sàng nhưng **có nguy cơ làm quá tải nguồn**. Nếu chọn bypass, cần timeout ngắn cho Redis, giới hạn kết nối/lượt đọc nguồn, circuit breaker phù hợp và metrics xác định khi nào fallback đang hoạt động.

## 8. Tình huống đồng thời: nạp lại dữ liệu cũ sau invalidation

Cache-aside đơn giản có một race ít hiển nhiên:

~~~text
Thời điểm | Request đọc R                    | Request cập nhật W
----------+---------------------------------+-------------------------
t0        | Cache miss                      |
t1        | Bắt đầu đọc giá trị A từ DB     |
t2        |                                 | Ghi giá trị B, commit DB
t3        |                                 | Evict key khỏi cache
t4        | R hoàn tất đọc A (snapshot cũ)  |
t5        | R ghi A vào cache               |
t6        | Request mới hit A, dù DB là B   |
~~~

Hành vi có thể xảy ra vì lệnh xóa cache ở t3 **không ngăn** một loader đã bắt đầu trước đó ghi lại value cũ ở t5. Ngay cả khi evict được gọi sau commit, race này vẫn cần đánh giá.

### 8.1. Các hướng xử lý

- **TTL đủ ngắn theo giới hạn stale:** đơn giản, nhưng không bảo đảm đọc mới ngay và có thể tăng tải nguồn.
- **Version bản ghi hoặc generation của nhóm:** chỉ chấp nhận/đọc value gắn với version còn hợp lệ. Cần thiết kế cách so sánh/CAS hoặc xác định version từ nguồn sao cho không ghi value cũ lên trạng thái mới.
- **Đồng bộ đọc–ghi cho key quan trọng:** phối hợp loader và writer theo key, xác định chính xác phạm vi lock, timeout và failure mode; phức tạp hơn ở hệ phân tán.
- **Read from source cho đường đòi hỏi nhất quán mạnh:** chọn không cache hoặc kiểm tra version nguồn trước khi trả, chấp nhận chi phí.
- **Invalidation bằng sự kiện sau commit:** giúp giảm nhiều lỗi thứ tự transaction, nhưng **riêng việc evict sau commit chưa xử lý hết race loader ở trên**.

Các kỹ thuật như “double delete” đôi khi được dùng để giảm rủi ro, nhưng delay tùy ý không tạo bảo đảm đúng tuyệt đối. Khi yêu cầu là “đọc sau khi ghi phải thấy ngay”, cần nêu chính thức mô hình nhất quán và kiểm chứng bằng thử nghiệm đồng thời.

### 8.2. Cache nhiều tầng làm bài toán khó hơn

~~~text
Client -> API instance -> Caffeine L1 -> Redis L2 -> Database
~~~

Nếu Redis được evict nhưng Caffeine trong instance khác vẫn chứa A, request ở instance đó vẫn hit A. Phải xác định TTL local, cơ chế publish invalidation/event, generation hoặc giới hạn stale chấp nhận. Redis shared cache **không tự invalidation mọi L1 local cache**.

## 9. Cập nhật dữ liệu phối hợp với đường đọc

Cache-aside thường đi cùng **ghi nguồn trước, invalidation cache sau**:

~~~mermaid
sequenceDiagram
    participant W as Request cập nhật
    participant DB as Nguồn chuẩn
    participant C as Cache
    W->>DB: Update dữ liệu
    DB-->>W: Commit thành công
    W->>C: Evict key liên quan
    C-->>W: Ack hoặc lỗi
    Note over W,C: Xử lý lỗi evict, race và các cache liên quan
~~~

Khi cập nhật chỉ thay một object, key theo ID có thể xác định được. Nếu sản phẩm chuyển danh mục hoặc thay đổi giá, cache query, page, collection có thể trở nên sai cả về **membership, thứ tự và số lượng** dù object cache đã được evict.

Ví dụ một bản ghi vừa bắt đầu đáp ứng filter “giá dưới 1 triệu”: cache truy vấn trước đó **không chứa** bản ghi cũng phải được xem xét invalidation. Vì vậy, không phải lúc nào cũng có thể xác định chính xác tất cả query key cần xóa bằng cách tra cứu giá trị cũ.

Nếu ứng dụng xử lý update trong transaction, không nên invalidate dựa trên một thay đổi chưa commit. Ở Spring có thể dùng sự kiện transaction phase `AFTER_COMMIT` hoặc cơ chế outbox/CDC khi cần bảo đảm truyền sự kiện qua nhiều service. Tuy nhiên event có thể chậm/mất, nên phải có giám sát, retry và chính sách TTL/vùng sai lệch phù hợp.

## 10. TTL, độ mới và eviction trên đường đọc

TTL trả lời câu hỏi **“entry này được phép tồn tại theo thời gian bao lâu?”**; eviction trả lời **“entry nào bị loại khi hết dung lượng?”**; invalidation trả lời **“khi dữ liệu thay đổi, entry nào cần vô hiệu ngay?”**. Ba khái niệm có liên hệ nhưng không thay thế nhau.

### 10.1. Chọn TTL theo nghiệp vụ

| Dữ liệu | Đặc điểm | Định hướng |
| --- | --- | --- |
| Metadata danh mục công khai | Đổi ít, chấp nhận stale ngắn | Có thể TTL dài hơn và evict theo sự kiện |
| Giá/khuyến mại | Đổi theo chiến dịch hoặc hợp đồng | Giới hạn stale rõ, invalidation đáng tin cậy |
| Số lượng tồn kho | Có thể đổi liên tục | Cẩn trọng; cân nhắc đọc nguồn hoặc chính sách đồng bộ chặt |
| Quyền truy cập | Thu hồi quyền cần hiệu lực nhanh | Không dùng TTL như cơ chế an toàn duy nhất |
| Kết quả tìm kiếm động | Nhiều tổ hợp khóa | Cân bằng hit rate, bộ nhớ và khả năng invalidation |

Ví dụ TTL 5 phút không có nghĩa một lần sửa giá được hiển thị sau **chính xác** 5 phút; nếu vừa nạp cache thì giá có thể cũ tới gần 5 phút, còn nếu có invalidation phù hợp thì có thể cập nhật sớm. Nếu dùng expire-after-access và key thường xuyên được chạm, tuổi của dữ liệu có thể kéo dài hơn mong đợi; khi cần giới hạn tuổi từ thời điểm nạp, dùng expire-after-write hoặc cơ chế tương đương.

### 10.2. Lựa chọn hạn chế dữ liệu cũ

- **Cache-aside cơ bản:** miss đọc nguồn, hit trả cache; freshness dựa vào TTL/invalidation.
- **Refresh-ahead:** làm mới giá trị nóng trước khi hết hạn; có thêm chi phí nền và cơ chế phối hợp.
- **Stale-while-revalidate:** nếu nghiệp vụ cho phép, có thể trả dữ liệu cũ trong một cửa sổ được giới hạn khi nền đang refresh. Đây là **chính sách bổ sung**, không mặc nhiên có trong mọi `@Cacheable` hoặc provider.

Không bật trả stale cho dữ liệu nhạy cảm chỉ vì mong muốn cải thiện availability. Ngưỡng cũ tối đa phải do yêu cầu nghiệp vụ quyết định.

## 11. Đo hiệu quả cache-aside bằng số liệu

### 11.1. Ba phép đo bắt buộc

**Hit ratio:**

~~~text
Hit ratio = số lượt đọc hit / (số lượt đọc hit + số lượt đọc miss)
~~~

Đếm trong cùng cửa sổ, cùng tầng cache và cùng phạm vi luồng đọc. Nếu có L1 Caffeine + L2 Redis, cần định nghĩa hit ratio riêng cho từng tầng; một request miss L1 nhưng hit L2 không phải miss toàn hệ thống.

**Giảm số lượt đọc nguồn:**

~~~text
Source reads avoided ≈ eligible reads × hit ratio
~~~

Chỉ đúng khi một hit thực sự thay thế một lần đọc nguồn và không có read bypass/refresh khác. Đo `query/s` hoặc tải thật ở database để kiểm chứng.

**Độ trễ người dùng:**

Đo p50/p95/p99 và lỗi của endpoint ở cùng phân bố traffic trước/sau. Hit nhanh không chứng minh p99 toàn endpoint giảm: nếu miss chiếm hơn 1% request, p99 có thể chịu ảnh hưởng mạnh của nguồn và contention.

### 11.2. Ví dụ tính thời gian trung bình

Giả sử đường đọc có các số liệu **minh họa**:

- Cache lookup `T_cache = 4 ms`.
- Đọc nguồn khi miss `T_source = 80 ms`.
- Cache hit ratio `h = 0,85`.
- Bỏ qua chi phí serialize/ghi cache và thay đổi do tải trong phép tính sơ bộ.

~~~text
E[T_đọc] ≈ T_cache + (1 - h) × T_source
          ≈ 4 + 0,15 × 80
          ≈ 16 ms
~~~

Trước cache, đoạn đọc mất trung bình khoảng `80 ms` theo giả định này. Kết quả `16 ms` là **giá trị kỳ vọng của đoạn đọc**, không phải p95 API hoặc bảo đảm latency dưới 16 ms. Khi thay đổi hit ratio, tải cache, mạng hoặc hành vi khi miss, cần đo lại phân bố thực tế.

### 11.3. Đo tải nguồn

Giả sử một endpoint có 200 req/s, trong đó 70% request đủ điều kiện dùng cache và đạt hit ratio 80%:

~~~text
Lượt đọc nguồn có thể tránh ≈ 200 × 0,70 × 0,80 = 112 đọc/giây
~~~

Số liệu chỉ là ước lượng nếu mỗi request đủ điều kiện vốn thực hiện một lần đọc nguồn. Nếu tải đột biến lúc expiry, refresh-ahead hoặc job nền, giảm tải thật phải được đo ở DB/downstream.

### 11.4. Dashboard tối thiểu

| Nhóm metric | Quan sát | Câu hỏi |
| --- | --- | --- |
| Hit/miss theo cache name | Cache hit/miss, load attempts | Cache có đủ tái sử dụng không? |
| Độ trễ | Cache GET, load nguồn, endpoint p95/p99 | Có giảm latency thực tế không? |
| Nguồn chuẩn | DB query/s, CPU, connection wait, timeout | Tải có thật sự giảm không? |
| Bộ nhớ cache | Entry count, bytes, eviction, expiry | Working set có vượt ngân sách không? |
| Độ đúng | Stale events, version mismatches, sai tenant/locale | Có trả dữ liệu sai không? |
| Khả năng chịu lỗi | Cache timeout, fallback, lỗi source | Sự cố cache có lan sang API/DB không? |

Không dùng full key, user ID hoặc query string động làm metric labels vì cardinality rất cao và nguy cơ lộ thông tin. Với Redis/shared cache, nên theo dõi cả traffic mạng, số connection và latency; với Caffeine, theo dõi RAM/GC và hành vi từng instance.

## 12. Thiết kế một phép thử có thể kiểm chứng

Một phép thử cache-aside đáng tin cần có baseline và tiêu chí dừng:

1. **Baseline:** ghi lại phiên bản ứng dụng, dữ liệu, mức tải, phân bố key, tỷ lệ đọc/ghi, cache đang lạnh hay nóng, p95/p99 và DB query/s.
2. **Giới hạn phạm vi:** chỉ cache một projection/endpoint có truy cập lặp, ví dụ metadata sản phẩm công khai theo tenant + ID.
3. **Định nghĩa key/value/TTL:** có schema version, ranh giới quyền, quy tắc invalidation và cách xử lý miss.
4. **Thử cold và warm:** lần đầu miss và lần sau hit; mô phỏng trường hợp miss đồng thời trên key nóng.
5. **Thử thay đổi nguồn:** cập nhật bản ghi, quan sát request sau commit; kiểm tra nhiều instance nếu dùng local cache.
6. **Thử sự cố:** Redis timeout, payload hỏng, DB lỗi, cache đạt giới hạn RAM; xem fallback và error rate.
7. **So sánh với baseline:** cùng workload, đo độ trễ, load, correctness và memory; nếu không đạt, thu hẹp phạm vi hoặc tắt cache.

Một bảng mục tiêu mẫu (ngưỡng **minh họa**, cần sửa theo SLO thực):

| Chỉ tiêu | Trước thử | Yêu cầu sau thử |
| --- | ---: | --- |
| Endpoint p95 tại 200 req/s | 280 ms | Dưới 180 ms |
| Endpoint p99 | 650 ms | Không tăng bất thường khi miss đồng thời |
| DB read/s | 140 | Giảm tương ứng hit thực tế |
| Lỗi API 5xx | 0,2% | Không vượt 1% |
| Độ cũ tối đa cho metadata | Đọc trực tiếp | Trong giới hạn nghiệp vụ đã chấp thuận |
| Cache memory | Chưa dùng | Không vượt ngân sách/không eviction liên tục |

Khi thử tải, giữ tương đương mức đồng thời, phân bố key và thời gian quan sát. So sánh cache “ấm” với hệ thống chưa warm có thể cho kết quả gây hiểu lầm. Thời gian đo phải đủ để thấy TTL expiration, invalidation và biến động lưu lượng.

## 13. Bài tập tình huống

Một nền tảng học tập có endpoint `GET /courses/{id}`, 500 req/s giờ cao điểm. 80% lượt đọc tập trung vào 10% khóa học. Metadata khóa học đổi một vài lần mỗi ngày, nhưng **quyền đăng ký** của từng học viên có thể thay đổi ngay sau thanh toán. Dịch vụ chạy 8 instance; database chịu tải cao vào giờ học trực tuyến.

Yêu cầu thiết kế:

1. Nên cache phần dữ liệu nào? Tại sao không cache nguyên response theo `courseId`?
2. Xây key đúng cho metadata đa tenant/đa ngôn ngữ.
3. Vẽ đường đi của request hit và miss.
4. Sau khi giảng viên sửa tên khóa học, cache phải thay đổi thế nào?
5. Khi 8 instance đồng thời miss một khóa học nổi bật, làm sao hạn chế stampede?
6. Redis timeout 500 ms thì endpoint nên hành xử ra sao? Có rủi ro nào với database?
7. Các metric nào cho thấy cache-aside thực sự hữu ích?

### 13.1. Gợi ý lời giải

**1. Phạm vi:** cache metadata công khai (`CoursePublicView`), tách riêng trạng thái đăng ký/quyền của từng học viên. Nếu hợp đồng truy cập học viên thay đổi ngay sau thanh toán, một cache dùng chung theo mỗi `courseId` là không đủ; kiểm tra quyền ở đường riêng theo chính sách nhất quán phù hợp.

**2. Key:** chẳng hạn `learning:course-public:v2:tenant=42:locale=vi:id=735`. Chỉ đưa những chiều ảnh hưởng nội dung vào key; namespace/version giúp tránh trộn kiểu DTO.

**3. Luồng:** cache hit → kiểm tra hợp lệ và trả DTO; miss → đọc DB theo tenant và locale → nếu có thì ghi TTL thích hợp → trả DTO. Nguồn lỗi không được ngụy tạo thành “not found”.

**4. Cập nhật:** sau khi DB commit, invalidate key metadata theo các locale bị ảnh hưởng (và các page/collection có chứa tên hoặc thứ tự phụ thuộc thay đổi). Nếu có Caffeine local, cần đồng bộ trên các instance hoặc chấp nhận TTL ngắn.

**5. Stampede:** phối hợp loader theo key, có thể dùng single-flight từng instance và một giới hạn/lock có kiểm soát ở tầng chung khi cần. Hạn chế miss burst và theo dõi truy vấn nguồn.

**6. Sự cố cache:** tránh để mọi request chịu toàn bộ timeout dài nếu có thể; đặt timeout hợp lý và chính sách bypass hoặc fail phù hợp SLO. Bypass toàn bộ 500 req/s có thể làm nguồn bị bão hòa nên cần backpressure, giới hạn đồng thời và giám sát.

**7. Đo:** hit rate (theo tầng), p95/p99, database read/s, connection wait, error rate, memory/eviction, stale và số lỗi cache. Đặc biệt so sánh cùng phân bố khóa, vì 80% lưu lượng tập trung ở nhóm nóng là giả thuyết quan trọng để kỳ vọng hit.

## 14. Checklist triển khai

~~~text
Luồng đọc và dữ liệu nguồn chuẩn:
Đơn vị cache: object / query / page / collection:
Cache key (tenant, quyền, locale, filter, version...):
Value/DTO, serializer, ngữ nghĩa null/NOT_FOUND:
Người dùng nào được chia sẻ cùng value?
TTL và độ cũ tối đa theo hợp đồng nghiệp vụ:
Giới hạn entry/bộ nhớ và chính sách eviction:
Hit -> trả kết quả nào, có cần kiểm tra quyền bổ sung?
Miss -> đọc nguồn gì, xử lý timeout/404 thế nào?
Nguồn cập nhật -> evict sau commit cho những entry nào?
Race loader-invalidation được chấp nhận hay kiểm soát bằng cơ chế gì?
Stampede: nhiều miss cùng key, giới hạn nguồn, single-flight/lock?
Cache failure: bypass/fail, timeout, backpressure:
Caffeine local / Redis shared / nhiều tầng và cách đồng bộ:
Metrics: hit/miss, load, p95/p99, DB QPS, RAM, lỗi, stale:
Đánh giá cold/warm, dữ liệu đúng và tiêu chí rollback:
~~~

**Ghi nhớ:** cache-aside là trình tự **đọc cache → miss thì đọc nguồn → nạp cache → trả kết quả**. Điểm khó của hệ thống thực không nằm ở vài lệnh GET/SET, mà ở việc giữ **key đúng ngữ cảnh, value đúng phiên bản, thời hạn hợp lệ, thay đổi nguồn được phản ánh, tránh miss đồng thời gây quá tải và đo được lợi ích tổng thể**. Khi những điều kiện này được xác nhận bằng thử nghiệm, cache-aside mới đạt mục tiêu giảm độ trễ và tải nguồn mà vẫn giữ độ đúng đắn.
