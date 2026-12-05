# Chọn phạm vi theo yêu cầu, phiên, tiến trình hay toàn hệ thống

## 1. Phạm vi cache là quyết định về quyền chia sẻ dữ liệu

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và số lần truy cập nguồn dữ liệu, nhưng mọi bản sao đều đặt ra ba câu hỏi: **ai được dùng chung**, **bản sao sống bao lâu**, và **ai chịu trách nhiệm làm mới hoặc xóa nó**. Chọn sai phạm vi có thể gây ra lỗi nghiêm trọng hơn cả việc cache chậm: trả dữ liệu của người dùng khác, giữ thông tin cũ sau khi quyền thay đổi, hoặc khiến mỗi instance có một kết quả khác nhau.

Giả sử dịch vụ bán hàng nhận yêu cầu xem sản phẩm. Mỗi lần dựng trang cần tra thông tin sản phẩm, cấu hình tiền tệ, khuyến mãi cá nhân và giỏ hàng. Bốn loại dữ liệu này không nhất thiết dùng chung cùng một cache:

- Dữ liệu trung gian được tính lặp nhiều lần **trong đúng một request** có thể ghi nhớ trong request đó.
- Bước đang thực hiện của một quy trình nhiều trang có thể gắn với **phiên** của người dùng.
- Bảng cấu hình tham chiếu gần như không đổi có thể nằm trong bộ nhớ **mỗi tiến trình** ứng dụng.
- Danh mục sản phẩm được nhiều instance cùng phục vụ có thể lưu ở cache **chia sẻ trên toàn hệ thống**.

**Phạm vi (scope)** mô tả ranh giới mà một bản sao được phép tái sử dụng; nó không phải tên một công nghệ. Caffeine thường là cache trong một JVM, Redis thường làm kho cache chia sẻ, còn **Spring Cache** là lớp trừu tượng cho nhiều kiểu backend. Cùng một công cụ có thể tham gia các thiết kế khác nhau, và cùng một ứng dụng có thể dùng nhiều phạm vi.

### Bốn câu hỏi cần trả lời

1. **Đồng nhất theo ai?** Kết quả có giống nhau với mọi người dùng, mọi tenant, mọi phiên và mọi lần gọi không?
2. **Đồng nhất trong bao lâu?** Sau khi nguồn chuẩn thay đổi, bản sao cũ còn được chấp nhận bao lâu?
3. **Chia sẻ tới đâu thì có lợi?** Bao nhiêu yêu cầu hoặc instance thực sự sử dụng lại kết quả?
4. **Làm sao xóa bản sao?** Có thể xác định mọi nơi giữ bản sao liên quan sau một lần ghi, đăng xuất hoặc thay đổi quyền không?

Một bản sao chỉ được mở rộng phạm vi khi dữ liệu thật sự có thể chia sẻ trong phạm vi đó **và** có cách quản lý độ mới, dung lượng, quyền truy cập tương ứng.

## 2. So sánh bốn phạm vi

| Phạm vi | Ai được tái sử dụng? | Vòng đời điển hình | Vị trí lưu | Tình huống phù hợp |
| --- | --- | --- | --- | --- |
| **Yêu cầu (request)** | Các bước xử lý của cùng một yêu cầu logic | Kết thúc cùng yêu cầu | Context hoặc đối tượng trong request | Tránh đọc lặp một bản ghi khi dựng một response |
| **Phiên (session)** | Những yêu cầu thuộc cùng một phiên đã được xác định | Đến khi phiên hết hạn/đăng xuất/xóa dữ liệu | Session store hoặc bộ nhớ gắn với phiên | Bước tạm thời trong quy trình thao tác, tùy chọn của phiên |
| **Tiến trình (process)** | Mọi yêu cầu đi qua cùng một instance ứng dụng | Đến khi bị eviction, hết TTL hoặc tiến trình dừng | Heap của JVM, ví dụ Caffeine | Dữ liệu tham chiếu nóng, cấu hình ít đổi, kết quả tốn chi phí tải |
| **Toàn hệ thống (system-wide)** | Các instance hoặc dịch vụ có quyền dùng cùng tập key | Theo TTL/eviction/invalidation của kho chia sẻ | Redis hay tầng cache phân tán | Danh mục dùng chung, kết quả truy vấn giống nhau trên nhiều node |

**“Toàn hệ thống” là phạm vi chia sẻ của một miền dữ liệu, không có nghĩa mọi người dùng được đọc mọi giá trị.** Redis có thể được các instance dùng chung nhưng key vẫn phải phân biệt tenant, quyền truy cập, phiên bản, ngôn ngữ hoặc những yếu tố thay đổi kết quả.

### Trục phân biệt: phạm vi truy cập và nơi triển khai

~~~mermaid
flowchart TD
    U["Bên gọi"] --> R["Request context<br/>Chỉ dùng trong một yêu cầu"]
    R --> S["Session context<br/>Dùng qua nhiều yêu cầu của cùng phiên"]
    R --> P["Cache tại instance A<br/>Dùng chung giữa các request trên A"]
    R --> G["Cache chia sẻ<br/>Redis / các instance cùng truy cập"]
    P --> D["Nguồn dữ liệu chuẩn"]
    G --> D
    S -.->|"Có thể lưu trên session store chia sẻ"| G
~~~

Sơ đồ cho thấy các phạm vi là **những lựa chọn logic**, không phải bắt buộc phải đi qua theo thứ tự request → session → process → global. Một phương thức đọc có thể tra request memoization rồi Caffeine rồi Redis rồi nguồn chuẩn; một phương thức khác có thể đi thẳng Redis. Session store chia sẻ cũng không tự biến dữ liệu phiên thành dữ liệu dùng chung giữa các phiên.

## 3. Phạm vi yêu cầu: ghi nhớ trong một lần xử lý

Một HTTP request có thể gọi cùng một repository hoặc cùng một API bên ngoài nhiều lần. Ví dụ, ba thành phần trong trang chi tiết sản phẩm đều cần dữ liệu kho của sản phẩm 42. Nếu các thành phần được gọi tuần tự, một **request-scoped memo** cho phép chỉ tải dữ liệu một lần và dùng lại trong phần còn lại của request.

~~~mermaid
sequenceDiagram
    participant B as Bên gọi
    participant S as Dịch vụ xử lý request
    participant M as Memo trong request
    participant D as Nguồn chuẩn
    B->>S: GET /products/42
    S->>M: get(product:42)
    M-->>S: MISS
    S->>D: load(product:42)
    D-->>S: Product v5
    S->>M: put(product:42, v5)
    S->>M: get(product:42) lần thứ hai
    M-->>S: HIT v5
    S-->>B: Response đã tổng hợp
    Note over M: Kết thúc request thì memo hết vòng đời
~~~

### Đặc điểm vận hành

- **Ít rủi ro giữ dữ liệu quá lâu:** bản sao được giải phóng khi request hoàn tất. Thường không cần TTL riêng nếu vòng đời request được quản lý đúng.
- **Không chia sẻ giữa request:** yêu cầu kế tiếp có thể đọc nguồn chuẩn lại. Vì vậy request memoization giảm tải *lặp trong một request* nhưng không tăng hit rate xuyên nhiều request.
- **Ranh giới phải theo yêu cầu logic:** đặt Map trong singleton hoặc biến static sẽ biến dữ liệu request thành cache tiến trình, có thể gây lộ dữ liệu. Với các luồng bất đồng bộ, không thể mặc định ThreadLocal luôn theo request qua mọi thread; cần truyền context hoặc quản lý scope tương ứng.
- **Nhất quán trong request:** các lần đọc sau có thể cố ý dùng cùng snapshot ban đầu. Nếu chính request đó vừa ghi dữ liệu, phải quyết định xóa/cập nhật memo để không tiếp tục dùng bản sao cũ.

### Minh họa với Spring

~~~java
@Component
@RequestScope
public class RequestProductMemo {
    private final Map<String, ProductDto> values = new HashMap<>();

    public ProductDto getOrLoad(String key, Supplier<ProductDto> loader) {
        if (values.containsKey(key)) {
            return values.get(key);
        }
        ProductDto value = loader.get();
        values.put(key, value);
        return value;
    }

    public void invalidate(String key) {
        values.remove(key);
    }
}
~~~

Trong ví dụ, **mỗi HTTP request có một đối tượng RequestProductMemo** khi bean được sử dụng đúng trong request scope. Các component của request đó có thể dùng chung đối tượng này. Map thường phù hợp nếu xử lý tuần tự; khi một request có nhiều tác vụ đồng thời, phải thiết kế đồng bộ và đảm bảo context được chuyển tới đúng tác vụ. **@RequestScope** không tự động tạo bộ nhớ cache xuyên các request và không thay cho cơ chế tránh stampede trên toàn hệ thống.

Giới hạn một cache theo request còn có lợi ích khó thấy: mọi giá trị được chốt trong một lần dựng response có thể đồng nhất hơn về thời điểm đọc, nhưng không thay thế snapshot giao dịch của DB khi nghiệp vụ yêu cầu tính nhất quán giao dịch.

## 4. Phạm vi phiên: lưu trạng thái qua nhiều yêu cầu có cùng phiên

**Phiên (session)** là tập yêu cầu được hệ thống xem là có cùng ngữ cảnh truy cập trong một khoảng thời gian. Một người dùng có thể có nhiều phiên trên các thiết bị khác nhau; một phiên có thể hết hạn trong lúc người dùng vẫn có tài khoản hoạt động. **Phạm vi phiên khác phạm vi người dùng**.

Ví dụ: người dùng đi qua ba bước của biểu mẫu báo giá. Hệ thống cần giữ bản nháp tạm trong phiên để chuyển giữa các trang. Cache/session data của phiên A phải không thể được trả cho phiên B, kể cả khi hai phiên thuộc cùng một tenant.

| Dữ liệu | Có nên gắn với phiên? | Lý do |
| --- | --- | --- |
| Bước hiện tại của biểu mẫu, tùy chọn hiển thị tạm | **Có thể** | Trạng thái tạm có vòng đời tương ứng phiên |
| Kết quả tính tốn kém nhưng riêng cho phiên | **Có thể**, nếu giới hạn dung lượng | Có giá trị tái sử dụng qua nhiều request cùng phiên |
| Giỏ hàng cần phục hồi đa thiết bị, đa phiên | **Thường không chỉ dùng session** | Có thể cần bản ghi chuẩn theo tài khoản và xử lý xung đột |
| Giá cuối cùng, tồn kho dành để xác nhận đơn | **Không nên lấy session làm nguồn duy nhất** | Cần xác thực và giao dịch tại nguồn chuẩn |
| Quyền truy cập có thể bị thu hồi bất kỳ lúc nào | **Không nên tin cache phiên vô thời hạn** | Cần kiểm tra hiệu lực quyền theo yêu cầu an ninh |

### Những ranh giới dễ nhầm

**Session state không đương nhiên là cache.** Nếu dữ liệu chỉ tồn tại trong session và không thể khôi phục từ nguồn chuẩn, đó là **trạng thái có thẩm quyền trong phạm vi phiên**, chứ không đơn thuần là bản sao. Phải định nghĩa rõ việc mất session data có thể chấp nhận hay không.

**Session không nhất thiết nằm trong một tiến trình.** Với một instance, session có thể lưu trong bộ nhớ JVM; khi scale nhiều instance, có thể dùng session store chia sẻ hoặc cơ chế phân phối phiên. Nếu session chỉ nằm ở instance A mà request tiếp theo đến B, dữ liệu có thể không còn, trừ khi routing hoặc replication đảm bảo.

**Không trộn session ID với dữ liệu công khai.** Giá trị cache như sản phẩm công khai có thể dùng chung trên nhiều phiên; ngược lại thông tin riêng phải có phạm vi và kiểm soát truy cập phù hợp. Dùng identifier ngẫu nhiên, khó đoán cho phiên; không ghi token phiên nguyên văn vào metric/log hay key dễ lộ, và xóa dữ liệu gắn với phiên khi đăng xuất nếu chính sách yêu cầu.

**Không dùng session để “lách” kiểm tra quyền.** Khi vai trò tài khoản đổi, phiên chưa hết hạn vẫn có thể giữ kết quả cũ. Nếu cache dữ liệu theo quyền, cần invalidation, ràng buộc phiên bản quyền hoặc xác minh lại trước thao tác nhạy cảm.

## 5. Phạm vi tiến trình: cache của một instance

Với ứng dụng Java, cache tiến trình thường nằm trong heap của JVM. Nhiều request đi vào instance A tái sử dụng chung bản sao ở A. **Instance B có cache riêng** dù cùng chạy một phiên bản ứng dụng.

~~~text
Caller 1 ─┐
          ├──> Instance A ──> Caffeine A ──> nguồn chuẩn nếu miss
Caller 2 ─┘

Caller 3 ────> Instance B ──> Caffeine B ──> nguồn chuẩn nếu miss

Key "catalog:42" trên A và B có thể chứa hai phiên bản khác nhau.
~~~

### Khi phù hợp

Cache tiến trình hiệu quả với tập dữ liệu được đọc nhiều, kích thước vừa, chi phí truy vấn đáng kể và **chấp nhận độ cũ theo TTL hoặc có kênh invalidation giữa các node**. Ưu điểm là truy cập bộ nhớ không cần đi qua mạng; nhược điểm là mỗi JVM giữ bản sao, cần cấp dung lượng cho từng instance và xử lý việc khởi động lại hoặc mở rộng số node.

Ví dụ cấu hình Caffeine cho một ứng dụng sử dụng Spring Cache:

~~~java
@Configuration
@EnableCaching
class LocalCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productSummary");
        manager.setCaffeine(
                Caffeine.newBuilder()
                        .maximumSize(20_000)
                        .expireAfterWrite(Duration.ofSeconds(60))
                        .recordStats()
        );
        return manager;
    }
}
~~~

~~~java
@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#tenantId + ':' + #productId + ':' + #locale",
        unless = "#result == null"
    )
    public ProductSummary getSummary(
            String tenantId, long productId, String locale) {
        return repository.findSummary(tenantId, productId, locale);
    }
}
~~~

Ví dụ trên là **một cấu hình minh họa**; cần có các import, bean repository và kiểu dữ liệu thực tế để biên dịch trong ứng dụng. **@Cacheable** hoạt động qua Spring proxy khi caching được bật, nên gọi nội bộ một phương thức từ chính đối tượng trong cơ chế proxy thường gặp có thể bỏ qua cache advice. **@Cacheable** không tự biến Caffeine thành cache phân tán.

Nếu sản phẩm thay đổi ở DB qua instance A, thao tác **@CacheEvict** trong A có thể chỉ xóa key trên A. B vẫn có thể trả giá trị cũ tới khi TTL hết hạn. Để đáp ứng yêu cầu độ mới cao hơn, phải có cơ chế vô hiệu hóa tới các instance, thay đổi key version hoặc chọn phạm vi cache chia sẻ. Spring Cache abstraction không tự giải quyết việc đồng bộ mọi Caffeine JVM.

### TTL và eviction trong tiến trình

Hai chính sách này trả lời hai câu hỏi khác nhau:

- **TTL:** một mục có còn hợp lệ về *thời gian* hay không. Ví dụ **expireAfterWrite(60 giây)** giới hạn tuổi tính từ lần ghi/nạp.
- **Eviction:** khi đạt giới hạn dung lượng, mục nào bị loại để giải phóng chỗ. Ví dụ **maximumSize(20_000)** giới hạn số lượng mục ước lượng mà Caffeine duy trì.

Một key có thể bị eviction trước thời điểm TTL; hit rate giảm và số lượt truy cập DB tăng. Dùng TTL theo truy cập như **expireAfterAccess** có thể giữ mục nóng rất lâu nếu luôn được đọc, nên không nên xem đó là giới hạn tối đa cho độ cũ của dữ liệu độc lập với lượt đọc.

## 6. Phạm vi toàn hệ thống: cache chia sẻ qua nhiều instance

Khi nhiều instance cần nhìn cùng một tập dữ liệu cache, kho dùng chung như **Redis** giúp giảm việc mỗi node tự nạp bản sao từ nguồn chuẩn. Caller có thể đi qua instance A hôm nay và B trong lần gọi sau nhưng cả hai sử dụng cùng key trên Redis.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Bên gọi
    participant A as Instance A
    participant B as Instance B
    participant R as Redis dùng chung
    participant D as Nguồn chuẩn
    U->>A: Đọc product:tenant7:42
    A->>R: GET key
    R-->>A: MISS
    A->>D: Đọc sản phẩm
    D-->>A: Product v6
    A->>R: SET v6 + TTL
    A-->>U: Product v6
    U->>B: Đọc product:tenant7:42
    B->>R: GET key
    R-->>B: HIT v6
    B-->>U: Product v6
~~~

### Lợi ích và chi phí

Tầng chia sẻ giảm trùng lặp bản sao và cho phép một lần nạp phục vụ nhiều instance. Nhưng mỗi thao tác Redis thêm độ trễ mạng, chi phí serialize/deserialize, kết nối và rủi ro Redis gặp sự cố. Một key nóng cũng có thể trở thành điểm nghẽn hoặc stampede khi hết hạn.

Với Redis là **cache**, database hoặc dịch vụ nguồn vẫn là nơi giữ dữ liệu chuẩn. Redis có thể mất key do TTL, eviction, reset hoặc thay đổi topology; thiết kế cần có đường tải lại hợp lệ.

Ví dụ cấu hình Spring Cache với Redis (dùng riêng hoặc đặt tên rõ cho cache manager khi ứng dụng có nhiều manager):

~~~java
@Configuration
@EnableCaching
class SharedCacheConfiguration {
    @Bean("redisCacheManager")
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofMinutes(2))
                        .disableCachingNullValues();
        return RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(defaults)
                .build();
    }
}
~~~

~~~java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "publicCatalog",
    key = "#tenantId + ':' + #locale + ':' + #page"
)
public CatalogPage listCatalog(String tenantId, String locale, int page) {
    return catalogRepository.loadPage(tenantId, locale, page);
}
~~~

Key trên là **minh họa**. Khi query còn có sort, filter, currency hoặc phiên bản bảng giá, phải đưa các chiều đó vào key, hoặc chuẩn hóa kết quả theo một hợp đồng cố định. RedisCacheManager cần cấu hình serialization tương thích với loại giá trị thực tế, chính sách tiền tố key và các TTL khác nhau cho từng loại dữ liệu trong hệ thống.

“Dùng chung” không có nghĩa mọi phương thức đọc trả cùng giá trị mãi mãi: cache-aside vẫn có khoảng thời gian giữa việc nguồn chuẩn được ghi và cache được vô hiệu hóa. Nếu dữ liệu phân tách tenant, một kho Redis chung vẫn cần key namespace hoặc tách cache phù hợp cùng kiểm soát quyền trên đường ứng dụng.

## 7. Chọn phạm vi dựa trên tính chia sẻ, vòng đời và độ mới

Có thể đi từ yêu cầu nghiệp vụ xuống phạm vi nhỏ nhất đủ tái sử dụng. Không cần đưa mọi dữ liệu lên Redis chỉ vì hệ thống có nhiều instance.

~~~mermaid
flowchart TD
    A["Có dữ liệu / kết quả đang được đọc lặp?"] -->|Không| Z["Chưa cần cache; đo trước"]
    A -->|Có| B{"Chỉ trùng trong một request?"}
    B -->|Có| C["Request memoization"]
    B -->|Không| D{"Chỉ có ý nghĩa trong một phiên?"}
    D -->|Có| E["Session scope + kiểm soát hết hạn"]
    D -->|Không| F{"Một instance đủ tái sử dụng và có thể chấp nhận bản sao lệch node?"}
    F -->|Có| G["Process cache: Caffeine"]
    F -->|Không| H["Cache chia sẻ: Redis hoặc giải pháp phân tán"]
    C --> I["Thiết kế key, TTL / vòng đời, invalidation và kiểm tra độ mới"]
    E --> I
    G --> I
    H --> I
~~~

Sơ đồ là **cách đặt câu hỏi khởi đầu**, không phải quyết định tự động. Dữ liệu liên quan quyền truy cập, tiền, tồn kho, hạn mức hoặc an toàn giao dịch có thể yêu cầu truy vấn nguồn chuẩn ở bước quyết định, bất kể cache nằm ở phạm vi nào.

### Ma trận quyết định

| Điều kiện quan trọng nhất | Phạm vi nên cân nhắc | Điều kiện cần kiểm tra thêm |
| --- | --- | --- |
| Trùng tính toán trong một request, không cần tái sử dụng ngoài request | Yêu cầu | Nếu cùng request có cập nhật, memo có cần invalidation? |
| Trạng thái tạm theo hành trình của một phiên | Phiên | Có cần duy trì qua nhiều instance, thiết bị hay đăng nhập lại? |
| Dữ liệu đọc rất nóng, gần như bất biến, cùng một node nhận nhiều lượt gọi | Tiến trình | Số node và bộ nhớ nhân bản có chấp nhận được? |
| Nhiều node dùng chung kết quả, tỷ lệ tái sử dụng cao | Toàn hệ thống | Chi phí mạng, serializer, cô lập tenant và sự cố Redis? |
| Dữ liệu có yêu cầu nhất quán mạnh khi ghi | Có thể **không cache** ở bước quyết định | Nguồn chuẩn và giao dịch là gì? |
| Chỉ có rất ít lần đọc lặp hoặc dữ liệu quá lớn | Không cache, hoặc cache hẹp | Cache có tăng tải bộ nhớ và chi phí vận hành nhiều hơn lợi ích? |

**Chọn theo dữ liệu, không theo endpoint.** Một endpoint có thể cần đồng thời sản phẩm dùng chung toàn hệ thống, cấu hình tính thuế ở cache tiến trình, dữ liệu tổng hợp được memo trong request và lựa chọn tạm của phiên.

## 8. Ranh giới bảo mật: key, tenant, phiên và quyền truy cập

Một cache sai phạm vi có thể gây lộ dữ liệu mà kiểm thử chức năng thông thường khó phát hiện. Xem API trả danh sách đơn hàng của một khách trong tenant:

~~~text
Sai:  cacheKey = "orders:recent"
      Người B có thể nhận kết quả đã cache cho người A.

Đúng về phân vùng dữ liệu:
      cacheKey = "orders:v2:tenant-7:user-93:page-1"

Nhưng vẫn phải xác thực/ủy quyền mỗi lần truy cập phù hợp.
~~~

Key chứa user ID giúp phân vùng kết quả nhưng **không phải cơ chế cấp quyền**. Dịch vụ vẫn phải xác minh người gọi được xem user ID đó. Nếu danh sách đơn hàng phụ thuộc trạng thái quyền, chi nhánh hoặc filter, key cần biểu diễn các yếu tố tương ứng hoặc dữ liệu phải được kiểm tra lại trước khi trả.

### Các kiểu nhầm lẫn thường gặp

- **User scope và session scope:** một người dùng có thể đăng nhập nhiều thiết bị, nên bản sao theo phiên không tự đồng bộ giữa các phiên.
- **Process scope và global scope:** singleton, static Map hoặc Caffeine được chia sẻ giữa thread trong **một** tiến trình, không chia sẻ giữa mọi JVM.
- **Global cache và dữ liệu công khai:** Redis dùng chung chỉ là nơi lưu; namespace và quyền đọc vẫn xác định ai được dùng dữ liệu.
- **Cache key và token bảo mật:** không dùng mật khẩu, access token hoặc cookie session thô làm key/log. Chọn identifier tối thiểu, không nhạy cảm; khóa phân vùng dựa trên danh tính đã xác thực.
- **TTL và thời hạn quyền:** TTL dài không thể bảo đảm chặn quyền đã bị thu hồi. Khi yêu cầu bắt buộc có hiệu lực ngay, cần kiểm tra từ nguồn có thẩm quyền hoặc cơ chế version/invalidation đáng tin cậy.

Ngoài key, phải cân nhắc nội dung cache: không nên giữ bản ghi cá nhân lớn hoặc bí mật lâu hơn mục đích sử dụng; áp dụng chính sách retention và quyền truy cập hạ tầng phù hợp. Redis có thể có dữ liệu trong bản sao lưu/replica tùy cấu hình, vì thế “xóa key trên đường đọc” không luôn có nghĩa dữ liệu đã biến mất khỏi mọi bản lưu.

## 9. TTL, eviction và invalidation thay đổi theo phạm vi

TTL, eviction và invalidation có ý nghĩa khác nhau tùy ai sở hữu cache:

| Phạm vi | Hết hạn / giải phóng | Cách xử lý khi nguồn chuẩn thay đổi | Rủi ro chính |
| --- | --- | --- | --- |
| Request | Kết thúc request, hủy context | Xóa memo nếu trong request có ghi liên quan | Vô tình tái sử dụng qua request; context async sai |
| Session | Session timeout, đăng xuất, hết hạn mục riêng | Xóa mục của phiên hoặc cập nhật phiên bản trạng thái | Dữ liệu cũ sau đổi quyền, rò rỉ, session phình to |
| Process | TTL và eviction theo bộ nhớ từng JVM | Xóa ở node hiện tại; phát sự kiện cho node khác nếu cần | Mỗi node giữ bản sao khác nhau |
| Global | TTL/eviction trên kho phân tán | Xóa key chia sẻ hoặc đổi version; truyền tiếp tới L1 nếu có | Redis hỏng, hot key, invalidation bị trễ |

### Hiểu đúng giới hạn TTL

Giả sử một mục được nạp ở **T0** với TTL **120 giây**. Nguồn chuẩn thay đổi ở **T0 + 20 giây**. Nếu không có invalidation, cache có thể phục vụ bản sao cũ cho tới gần **T0 + 120 giây**; yêu cầu ngay sau đó cần tải lại. TTL *không* đảm bảo một lần đọc luôn lấy phiên bản DB mới nhất.

Với session, ngoài session timeout còn có thể cần TTL **từng mục**, vì một phiên hoạt động liên tục không có nghĩa mọi kết quả đã tính cho phiên luôn còn hợp lệ. Với Caffeine, số mục bị eviction khi vượt ngân sách có thể làm cache miss trước TTL. Với Redis, cần cấu hình giới hạn bộ nhớ và chính sách eviction phù hợp, đồng thời phân biệt key mất vì TTL và key mất vì áp lực dung lượng.

**Đừng chọn TTL chỉ bằng cảm giác.** Hãy suy ra từ mức cũ được phép và đo xác suất thay đổi, tải DB, hit rate, tốc độ xóa sau ghi và lỗi. Giá tham khảo và mô tả sản phẩm có thể chịu cũ trong một khoảng; quyền truy cập, giá xác nhận mua hàng và số lượng giữ chỗ phải có ràng buộc chặt hơn.

### Đường ghi đúng theo từng phạm vi

Một mô hình cache-aside phổ biến là **commit nguồn chuẩn rồi invalidation cache**. Trường hợp cache tiến trình nhiều node và cache toàn hệ thống, cần hiểu rõ bản sao nào bị ảnh hưởng. Việc xóa Redis không tự xóa cache Caffeine trên tất cả JVM.

~~~mermaid
sequenceDiagram
    participant W as Yêu cầu ghi
    participant D as Nguồn chuẩn
    participant R as Redis
    participant A as Caffeine A
    participant B as Caffeine B
    W->>D: Cập nhật product 42
    D-->>W: COMMIT thành công
    W->>R: DEL product:tenant7:42
    W->>A: Invalidate L1
    W->>B: Phát sự kiện xóa L1
    Note over A,B: Sự kiện có thể trễ hoặc thất bại
~~~

Để tránh mất sự kiện sau commit, hệ thống có thể dùng **transactional outbox** cùng cơ chế phát, retry và xử lý trùng lặp. Redis Pub/Sub thuần túy không cung cấp khả năng phát lại tin nhắn cho subscriber đã ngắt kết nối. Ngay cả khi xóa cache thành công, vẫn có thể xảy ra cuộc đua **đọc bản cũ → ghi DB mới → DEL cache → lượt đọc cũ SET lại bản cũ**. Với dữ liệu yêu cầu đúng ngay sau ghi, cần cơ chế chặn ghi lại bản cũ, key có version, đối soát hoặc đọc trực tiếp nguồn chuẩn theo thiết kế.

## 10. Chống cache stampede và kiểm soát bộ nhớ theo phạm vi

Khi một key nóng hết hạn, nhiều request cùng cache miss có thể đổ vào nguồn chuẩn. Khả năng phối hợp phụ thuộc phạm vi:

- **Trong request:** memoization loại bỏ đọc trùng giữa các bước xử lý của *cùng request*, nhưng không phối hợp nhiều request độc lập.
- **Trong tiến trình:** Caffeine LoadingCache hoặc cơ chế single-flight có thể gom những lượt nạp cùng key ở **một JVM**; không tự gom yêu cầu từ JVM khác.
- **Trên toàn hệ thống:** cần cơ chế điều phối nhiều instance nếu lượng miss cùng lúc là vấn đề: single-flight ở tầng chung, khóa phân tán thiết kế cẩn thận, làm mới chủ động hoặc TTL có jitter. Khóa phân tán cần thời hạn, xử lý tiến trình lỗi và tránh nạp đè giá trị mới.
- **Trong phiên:** nhiều tab của cùng một phiên cũng có thể cùng tạo bản sao; phải xét đồng thời nếu trạng thái session bị sửa từ nhiều request.

### Tính sơ bộ ngân sách dung lượng

Giả sử một kết quả có kích thước trung bình **5 KiB**, mỗi instance giữ **10.000 mục**, và cụm có **8 instance**:

\[
\text{Dung lượng dữ liệu thô ước tính} = 5 \times 10{,}000 \times 8 = 400{,}000\ \text{KiB} \approx 390{,}6\ \text{MiB}
\]

Đây mới là kích thước **payload lý tưởng**, chưa gồm object overhead, key, cấu trúc Caffeine, serializer, metadata, GC và những bản sao khác. Với cache global, dung lượng payload có thể được dùng chung thay vì nhân theo node, nhưng phải cộng phần overhead, replication hoặc bản sao lưu tùy topology. So sánh bằng **đo bộ nhớ thực** chứ không chỉ nhân số key.

Session cũng có thể là nguồn tăng dung lượng khó dự đoán: số người dùng hoạt động nhân kích thước dữ liệu mỗi phiên. Một trạng thái tạm chỉ vài KB thường hợp lý hơn việc nhét toàn bộ lịch sử thao tác hoặc nhiều trang kết quả vào session.

## 11. Khi kết hợp nhiều phạm vi trong một hệ thống

Một hệ thống lớn có thể dùng nhiều tầng, ví dụ **request memo → Caffeine L1 → Redis L2 → nguồn chuẩn**. Đây không phải cấu hình mặc định tốt cho mọi yêu cầu; mỗi tầng được thêm vào để giải quyết một chi phí đã đo được.

~~~mermaid
flowchart LR
    Q["Request"] --> M["Memo của request"]
    M -->|"miss"| L1["Caffeine ở instance"]
    L1 -->|"miss"| L2["Redis dùng chung"]
    L2 -->|"miss"| DB["Nguồn chuẩn"]
    DB -->|"Nạp"| L2
    L2 -->|"Nạp"| L1
    L1 -->|"Nạp"| M
~~~

**Đường đọc:** nếu một tầng miss, truy vấn tầng tiếp theo; khi tìm được dữ liệu, có thể điền lại các tầng gần bên gọi theo chính sách. **Đường ghi:** sau khi cập nhật nguồn chuẩn, invalidation phải bao phủ mọi bản sao có thể phục vụ dữ liệu cũ, bao gồm L1 của các node và các giá trị được tạo trong request/phiên liên quan nếu chúng còn có thể được tái sử dụng.

Chú ý: cache nhiều tầng **không tự bảo đảm read-your-writes**. Nếu request cập nhật v7 nhưng L1 ở node B vẫn chứa v6, lần gọi kế tiếp của cùng người dùng đi sang B vẫn có thể thấy v6. Nếu nghiệp vụ yêu cầu người ghi luôn thấy kết quả mới, cần thiết kế riêng, chẳng hạn đọc qua nguồn chuẩn trong một khoảng, ràng buộc phiên bản hoặc bảo đảm invalidation đã có hiệu lực trước khi trả thành công.

**Không nên lẫn dữ liệu cá nhân vào tầng chia sẻ chỉ vì đã có L2.** Nếu nội dung khác nhau theo người dùng hoặc quyền, key phải có đủ chiều phân tách và đường cấp quyền phải an toàn. Một số kết quả chỉ đáng giữ ở request hoặc session; nhiều tầng hơn có thể làm sai và khó vận hành hơn.

## 12. Thực hành chọn phạm vi với bốn loại dữ liệu

Xét một hệ thống thương mại điện tử gồm nhiều instance Spring Boot, dùng Caffeine tại JVM và Redis khi cần chia sẻ qua nhiều node. Các con số dưới đây **chỉ là giả định để luyện thiết kế**.

| Dữ liệu | Đặc điểm truy cập | Phạm vi đề xuất ban đầu | Chính sách quan trọng |
| --- | --- | --- | --- |
| Thông tin sản phẩm công khai theo tenant, locale | Đọc rất nhiều, ghi ít, nhiều node dùng chung | Global Redis; cân nhắc thêm Caffeine L1 nếu đo thấy có lợi | Key phân theo tenant/locale; TTL và invalidation khi đổi sản phẩm |
| Cấu hình hiển thị cố định của phiên bản triển khai | Rất ít thay đổi, được nhiều request trong cùng node dùng | Process Caffeine hoặc cấu hình đã nạp vào bộ nhớ | Version rõ ràng và làm mới khi cấu hình đổi |
| Bản nháp chọn địa chỉ giao hàng trước khi xác nhận | Riêng mỗi phiên, sống qua vài request | Session hoặc kho nháp theo tài khoản nếu cần khôi phục đa thiết bị | Hết hạn, xóa khi hoàn tất, bảo vệ truy cập, tránh lưu quá nhiều |
| Kết quả tính phí giao hàng được gọi lại trong lúc dựng một response | Trùng nhiều lần trong một request; có thể phụ thuộc đầu vào riêng | Request memo trước; chỉ mở rộng nếu chứng minh được tính chia sẻ | Key gồm địa chỉ/đơn hàng/phiên bản chính sách; không lộ thông tin riêng |

### Tình huống A: xem sản phẩm

1. Caller gọi **GET /products/42?locale=vi-VN** trong tenant **t7**.
2. Dịch vụ tạo key như **product:v3:t7:42:vi-VN** và tra Redis. Nếu có L1, có thể tra L1 trước.
3. Khi miss, dịch vụ đọc nguồn chuẩn và nạp bản sao với TTL phù hợp.
4. Khi quản trị viên sửa sản phẩm, dịch vụ commit nguồn chuẩn rồi vô hiệu hóa các key sản phẩm và danh sách liên quan.
5. Đo hit rate, p95/p99, số truy vấn nguồn và độ trễ invalidation để quyết định có cần thêm L1 hay không.

### Tình huống B: người dùng thay đổi quyền truy cập

Một người dùng vừa bị thu hồi quyền xem báo cáo. Nếu báo cáo được cache theo user trong session hoặc Redis với TTL dài, bản sao còn tồn tại không đồng nghĩa người đó còn quyền xem. **Kiểm tra quyền trước khi trả** và có cơ chế làm mới/invalidation theo sự kiện thay đổi quyền; ở các điểm nhạy cảm, truy vấn nguồn quyền có thẩm quyền. Không thể suy ra tính an toàn chỉ từ cách đặt key theo user.

### Tình huống C: lưu nháp đơn hàng

Nếu nháp chỉ dùng khi người dùng đi qua một wizard, session là ứng viên hợp lý. Nếu người dùng yêu cầu tiếp tục nháp từ điện thoại sang máy tính hoặc khôi phục sau khi session hết hạn, cần một nguồn chuẩn cho nháp theo tài khoản. Session lúc đó có thể cache một phần dữ liệu nháp nhưng không nên là nơi lưu duy nhất.

### Tình huống D: scale từ 1 lên 8 instance

Tại một instance, Caffeine có thể cho hit rate rất cao. Khi traffic được cân bằng qua 8 instance, cùng key được nạp ở nhiều nơi; sau cập nhật, các node có nguy cơ trả phiên bản khác nhau. Có thể bổ sung Redis L2, sự kiện invalidation L1 hoặc chuyển toàn bộ sang Redis. Lựa chọn phải dựa trên số lượt đọc lặp, chi phí mạng, dung lượng và mức độ mới cho phép, thay vì tự động thay Caffeine bằng Redis.

## 13. Đo lường theo từng phạm vi và kiểm nghiệm quyết định

Phạm vi rộng hơn thường tăng cơ hội tái sử dụng, nhưng cũng tăng số bên phụ thuộc bản sao và độ phức tạp vô hiệu hóa. Cần theo dõi cả hiệu quả **và** tính đúng đắn.

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| **Hit / miss theo tầng** | Request memo, Caffeine và Redis thực sự tiết kiệm bao nhiêu lượt tải? |
| **p50, p95, p99 độ trễ** | Giảm truy vấn nguồn có giúp người dùng, đặc biệt ở đuôi độ trễ? |
| **Queries/second và tải nguồn chuẩn** | Việc thêm cache giảm DB/API load bao nhiêu, có đợt spike khi key hết hạn không? |
| **Bộ nhớ và eviction theo instance** | Cache tiến trình có nhân bản dữ liệu quá nhiều? Session store có tăng nhanh theo số phiên? |
| **Số key, bytes, Redis latency, timeout** | Tầng global có đang thành điểm nghẽn hoặc phụ thuộc lỗi mới? |
| **Tuổi bản sao, độ trễ invalidation, stale reads** | Bản sao còn đúng trong ngân sách độ cũ mà nghiệp vụ cho phép? |
| **Dữ liệu sai phạm vi / nhầm tenant** | Có testcase cô lập user, tenant, phiên và kiểm tra quyền chưa? |

Ví dụ, cùng một endpoint có tỷ lệ hit **90%** ở Caffeine trên một instance, nhưng chỉ **45%** sau khi mở rộng cụm. Điều này có thể do traffic phân tán và bộ nhớ của từng node không đủ, song cũng có thể do key sai, TTL quá ngắn hoặc ít tái sử dụng. Hãy tách metric theo tầng và đo tải nguồn trước khi đổi phạm vi.

### Kịch bản kiểm tra tối thiểu

1. **Cùng request:** đọc hai lần một key và xác minh chỉ có một lần tải nguồn trong request; request mới phải có memo riêng.
2. **Hai phiên khác nhau:** cùng tenant nhưng dữ liệu phiên A không xuất hiện trong phiên B; thử nhiều tab và đăng xuất.
3. **Hai instance:** đọc và thay đổi dữ liệu qua A rồi đọc qua B; xác minh hành vi nhất quán đúng với cam kết, kể cả khi sự kiện invalidation bị trễ.
4. **TTL/eviction:** chủ động chờ hết hạn hoặc tạo áp lực dung lượng và quan sát việc nạp lại, thay vì coi hit là mặc định.
5. **Lỗi Redis/DB:** xác định dịch vụ có fallback an toàn không, có giới hạn tải nguồn và có phục vụ dữ liệu cũ trái quy định không.
6. **Quyền/tenant:** chạy thử chéo user, tenant, phiên bản và locale; kiểm tra cả kết quả cache hit lẫn miss.

Không nên đưa user ID có cardinality lớn hoặc thông tin nhạy cảm thành nhãn metric trực tiếp. Có thể ghi các nhãn tổng hợp như **cache name, tầng, kết quả HIT/MISS, loại lỗi và mã nghiệp vụ** để tránh chi phí metric và lộ thông tin.

## 14. Nguyên tắc ra quyết định

Trước khi triển khai, mô tả một cache bằng một hợp đồng ngắn:

~~~yaml
# Ví dụ minh họa kiến trúc, không phải file cấu hình Spring trực tiếp
data: product-summary
sourceOfTruth: product-service
scope: system-wide
consumers: all-product-api-instances
keyDimensions: [schemaVersion, tenantId, productId, locale]
maxStalenessGoal: 120s
ttl: 120s
invalidation: after-source-commit
capacityPolicy: bounded-memory-with-eviction
failurePolicy: bounded-fallback-to-source
observability: [hitRate, p95, sourceQps, invalidationLag]
~~~

Giá trị **maxStalenessGoal** ở đây là mục tiêu thiết kế giả định, **không phải bảo đảm do TTL tự tạo ra**. Nếu bắt buộc đáp ứng giới hạn độ cũ ngay sau ghi, phải kiểm tra cả độ trễ cập nhật, race giữa loader và invalidation, cache nhiều tầng, đồng hồ và xử lý lỗi.

Với cùng loại dữ liệu, có thể triển khai cấu hình tương tự ở **process** nếu một instance đủ dùng và không cần chia sẻ, hoặc chỉ trong **request** nếu chỉ có yêu cầu hiện tại tái sử dụng. Điều quan trọng là mô tả rõ vì sao phạm vi đó đúng với **đối tượng được chia sẻ, vòng đời, độ mới, dung lượng và cách xóa bản sao**.

Chọn scope nhỏ nhất đáp ứng được nhu cầu tái sử dụng và mở rộng khi số liệu cho thấy có lợi. **Caffeine** thường giải quyết nhanh việc tái sử dụng trong một tiến trình; **Redis** hỗ trợ chia sẻ giữa nhiều instance; **Spring Cache** giúp diễn đạt cơ chế đọc/ghi cache ở tầng ứng dụng. Công cụ chỉ có ý nghĩa khi ranh giới dữ liệu được chọn đúng, nguồn chuẩn được xác định và đường đọc, ghi, invalidation được kiểm soát.
