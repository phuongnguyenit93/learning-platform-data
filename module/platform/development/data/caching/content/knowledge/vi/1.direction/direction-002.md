# Luồng dữ liệu giữa bên gọi, cache và nguồn dữ liệu chuẩn

## 1. Bức tranh tổng thể

Một yêu cầu đọc dữ liệu thường bắt đầu ở **bên gọi** (trình duyệt, ứng dụng di động, dịch vụ khác hoặc tác vụ nền), đi qua **dịch vụ xử lý nghiệp vụ**, rồi mới tới nơi lưu trữ dữ liệu. Cache được đặt trên đường đi này để tái sử dụng kết quả đã tính hoặc đã đọc trước đó, qua đó giảm độ trễ và tải cho nguồn dữ liệu.

Trong module **DATA_CACHING**, mục tiêu không chỉ là làm cho yêu cầu trả về nhanh hơn: hệ thống còn phải xác định **dữ liệu nào có thể cũ, cũ trong bao lâu, ai có quyền cập nhật, khi nào phải vô hiệu hóa bản sao và cache được phép chiếm bao nhiêu tài nguyên**. Những câu hỏi đó được trả lời trước tiên bằng cách hiểu luồng dữ liệu giữa ba vai trò:

| Vai trò | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| **Bên gọi (caller)** | Gửi yêu cầu, nhận kết quả và chịu ảnh hưởng của độ trễ hoặc độ cũ | Web gọi GET /products/42; dịch vụ đặt hàng tra cứu giá |
| **Cache** | Lưu bản sao hoặc kết quả tính toán để phục vụ truy cập lặp lại | Caffeine trong bộ nhớ một JVM; Redis được nhiều instance dùng chung |
| **Nguồn dữ liệu chuẩn (source of truth)** | Giữ trạng thái có thẩm quyền để xác định dữ liệu đúng | Cơ sở dữ liệu giao dịch; dịch vụ sở hữu dữ liệu; hệ thống ghi nhận sự kiện chuẩn |

**Nguồn chuẩn không nhất thiết là một bảng SQL.** Nếu dịch vụ danh mục sở hữu thông tin sản phẩm thì API của dịch vụ đó có thể là nguồn chuẩn đối với dịch vụ khác. Cache của một dịch vụ tiêu thụ API vẫn chỉ là bản sao. Ngay cả khi Redis có cơ chế lưu bền, một Redis đang đóng vai trò cache cũng không tự động trở thành nguồn chuẩn.

~~~mermaid
flowchart LR
    A["Bên gọi"] -->|"Yêu cầu đọc / ghi"| S["Dịch vụ ứng dụng"]
    S <-->|"Đọc / lưu / xóa bản sao"| C[("Cache")]
    S <-->|"Đọc / ghi dữ liệu chuẩn"| D[("Nguồn dữ liệu chuẩn")]
    S -->|"Kết quả / lỗi"| A
~~~

**Nguyên tắc cốt lõi:** bên gọi nhận kết quả từ cache khi chính sách cho phép; khi cache không có hoặc không thể dùng dữ liệu, dịch vụ quay về nguồn chuẩn. Mọi thao tác ghi phải có quy tắc rõ ràng về thứ tự cập nhật nguồn chuẩn và xử lý bản sao.

## 2. Luồng đọc phổ biến: cache-aside

**Cache-aside** (còn gọi là lazy loading) là mô hình thường gặp với Caffeine, Redis và các ứng dụng dùng Spring Cache. Ứng dụng chủ động tìm dữ liệu trong cache; chỉ khi thiếu mới đọc nguồn chuẩn và nạp cache.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Bên gọi
    participant S as Dịch vụ
    participant C as Cache
    participant D as Nguồn chuẩn
    U->>S: GET /products/42
    S->>C: GET product:shop-7:42
    alt Cache HIT
        C-->>S: Bản sao sản phẩm
    else Cache MISS
        C-->>S: Không có mục phù hợp
        S->>D: Đọc sản phẩm 42 của shop-7
        D-->>S: Dữ liệu hiện tại (v1)
        S->>C: SET bản sao v1, TTL = 90 giây
    end
    S-->>U: Phản hồi cho bên gọi
~~~

Một lần đọc điển hình diễn ra như sau:

1. Dịch vụ xác thực yêu cầu và tạo **cache key** đại diện duy nhất cho dữ liệu cần đọc. Ví dụ: **product:shop-7:42**. Nếu mỗi cửa hàng có dữ liệu riêng, thiếu thành phần **shop-7** có thể khiến trả nhầm dữ liệu giữa các tenant.
2. Dịch vụ tra cache. **Hit** nghĩa là có mục dùng được theo chính sách của ứng dụng; **miss** nghĩa là không có mục hoặc mục đã hết hạn.
3. Nếu hit, dịch vụ trả bản sao mà không cần truy vấn nguồn chuẩn cho lần đọc đó.
4. Nếu miss, dịch vụ truy vấn nguồn chuẩn, chuyển đổi kết quả sang dạng muốn cache, đặt TTL và lưu bản sao. Sau đó trả kết quả cho bên gọi.
5. Nếu nguồn chuẩn trả về không tồn tại, dịch vụ có thể trả 404 mà không cache, hoặc cache một giá trị **không tìm thấy** trong thời gian ngắn để hạn chế các truy vấn lặp lại. Không được nhầm lỗi 500 hoặc timeout với dữ liệu thật sự không tồn tại.

Cache hoạt động theo **key → value**: cùng một key cần có cùng ngữ nghĩa dữ liệu. Bản sao có thể là DTO, tập kết quả tìm kiếm, dữ liệu đã tổng hợp hay kết quả tính toán đắt đỏ. Key nên mang các chiều ảnh hưởng tới kết quả (tenant, ID, phiên bản schema, ngôn ngữ hoặc bộ lọc khi cần); tránh đưa thông tin nhạy cảm nguyên văn vào key và tránh tạo vô hạn key từ tham số tùy ý.

### Hit nhanh không đồng nghĩa dữ liệu mới nhất

Giả sử bản ghi sản phẩm phiên bản **v1** được nạp vào cache lúc **10:00:00**, với TTL **90 giây**. Đến **10:00:20**, quản trị viên sửa giá trong nguồn chuẩn thành **v2**. Nếu không có cơ chế cập nhật hoặc vô hiệu hóa cache, yêu cầu đọc ở **10:00:30** vẫn có thể nhận **v1**. Mục cũ thường hết hạn quanh **10:01:30** tính từ lần nạp; thời gian phục vụ bản sao cũ sau thay đổi có thể xấp xỉ 70 giây trong ví dụ này.

TTL chỉ giới hạn thời gian sống của một lần nạp cache; nó **không biến cache thành dữ liệu nhất quán tức thời**. Nếu mục hết hạn, hệ thống vẫn cần đọc lại nguồn chuẩn, và việc làm mới có thể trễ hơn thời điểm hết hạn do cách dọn mục hoặc do lỗi truy cập.

## 3. Luồng ghi: cập nhật nguồn chuẩn rồi vô hiệu hóa cache

Với cache-aside, lựa chọn dễ kiểm soát cho dữ liệu có nhiều luồng đọc là **ghi thành công vào nguồn chuẩn, sau đó xóa bản sao liên quan**. Lần đọc tiếp theo sẽ miss, đọc giá trị mới và nạp lại cache.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Bên gọi
    participant S as Dịch vụ
    participant D as Nguồn chuẩn
    participant C as Cache
    U->>S: PUT /products/42 (giá mới)
    S->>D: UPDATE trong giao dịch
    D-->>S: COMMIT thành công (v2)
    S->>C: DEL product:shop-7:42
    C-->>S: Đã xử lý yêu cầu xóa
    S-->>U: Xác nhận cập nhật
    Note over C,D: Lần đọc sau sẽ miss và lấy v2
~~~

**Vì sao thường xóa thay vì ghi đè giá trị cache?** Một sản phẩm có thể được biểu diễn ở nhiều dạng: chi tiết sản phẩm, danh sách theo danh mục, kết quả tìm kiếm, đề xuất mua kèm. Thao tác xóa cho phép logic đọc tạo lại từng bản sao từ nguồn chuẩn và giảm nguy cơ ghi vào cache một biểu diễn thiếu dữ liệu. Tuy vậy, xóa key chi tiết là **chưa đủ** nếu giá cũng xuất hiện trong các key tổng hợp; phải xác định tất cả dữ liệu dẫn xuất bị ảnh hưởng.

Với tác vụ **tạo mới** hoặc **xóa bản ghi**, nguyên tắc tương tự: giao dịch nguồn chuẩn là quyết định chính, sau đó xóa những bản sao chịu ảnh hưởng, bao gồm kết quả “không tìm thấy” đã cache và danh sách chứa bản ghi.

Có hai mốc rất dễ nhầm:

- **Phương thức ghi trả về thành công** chưa chắc là **giao dịch đã commit** nếu ứng dụng dùng proxy, hook giao dịch hoặc nhiều tầng dịch vụ.
- **Đã yêu cầu xóa cache** chưa chắc mọi node hoặc vùng đã ngừng phục vụ bản sao cũ. Một sự kiện vô hiệu hóa có thể bị trễ hoặc thất bại.

Vì thế, hệ thống cần quy định rõ hậu quả khi cập nhật DB thành công nhưng xóa cache thất bại. Với dữ liệu có thể chịu cũ tạm thời, TTL và cơ chế retry là lớp bảo vệ. Khi cần bảo đảm sự kiện cập nhật được chuyển đi kể cả khi tiến trình bị dừng ngay sau commit, có thể dùng **transactional outbox**: ghi sự kiện vào cùng giao dịch với dữ liệu, rồi một worker chuyển sự kiện vô hiệu hóa có retry và xử lý trùng lặp.

## 4. Khi nào phải thay đổi tuyến đọc/ghi?

Cache-aside không phải mô hình duy nhất. Cần chọn đường dữ liệu theo đặc điểm tải và yêu cầu nhất quán.

| Mô hình | Luồng đọc | Luồng ghi | Phù hợp / lưu ý |
| --- | --- | --- | --- |
| **Cache-aside** | Ứng dụng tra cache; miss thì đọc nguồn và nạp lại | Ghi nguồn chuẩn, rồi vô hiệu hóa hoặc cập nhật cache | Dễ áp dụng, kiểm soát linh hoạt; ứng dụng chịu trách nhiệm đồng bộ |
| **Read-through** | Caller gọi một lớp cache; lớp này tự tải từ nguồn khi miss | Theo chiến lược ghi được chọn | Đơn giản hóa code đọc khi cache provider hỗ trợ loader; vẫn phải quản lý làm mới |
| **Write-through** | Đọc từ cache hoặc nguồn theo thiết kế | Đường ghi cập nhật nguồn và cache như một phần thao tác đồng bộ | Dễ làm bản sao sớm sẵn sàng nhưng tốn chi phí ghi; cần xử lý lỗi từng bên và tính nguyên tử |
| **Write-around** | Đọc tương tự cache-aside | Ghi trực tiếp nguồn và xóa các bản sao liên quan, không chủ động nạp mới | Hữu ích khi dữ liệu thường được ghi nhưng hiếm khi đọc lại |
| **Write-behind / write-back** | Thường đọc từ cache | Nhận ghi ở cache trước, chuyển xuống nguồn chuẩn sau | Giảm độ trễ ghi nhưng tăng rủi ro mất dữ liệu, sai thứ tự hoặc khó khôi phục; chỉ dùng khi có thiết kế độ bền rõ ràng |

**Write-through không mặc nhiên tạo giao dịch nguyên tử giữa Redis và cơ sở dữ liệu**: nếu hai hệ thống không cùng một giao thức giao dịch, lỗi có thể xảy ra giữa hai thao tác. Tương tự, write-behind thay đổi ý nghĩa “ghi thành công”; bên gọi có thể đã nhận xác nhận trong khi nguồn chuẩn chưa nhận dữ liệu.

Ngoài ra, hệ thống chấp nhận dữ liệu cũ có thể dùng **stale-while-revalidate**: tạm trả bản sao cũ trong một khoảng cho phép và làm mới ở nền. Quy tắc này cần một giới hạn tuổi dữ liệu rõ ràng, cơ chế tránh làm mới trùng và đường xử lý khi dữ liệu đã quá cũ.

## 5. Cache key, TTL, eviction và invalidation tác động lên luồng như thế nào?

Đây là bốn cơ chế khác nhau, dù cùng ảnh hưởng tới việc một yêu cầu có hit hay miss:

| Cơ chế | Câu hỏi mà cơ chế trả lời | Tác động lên luồng |
| --- | --- | --- |
| **Cache key** | “Bản sao này thuộc dữ liệu nào?” | Cùng key cho đúng cùng ngữ nghĩa; key sai gây nhầm bản ghi hoặc lộ dữ liệu giữa tenant |
| **TTL (time to live)** | “Một lần nạp được phép tồn tại bao lâu?” | Sau thời điểm hết hạn, lần đọc cần lấy lại hoặc làm mới dữ liệu |
| **Eviction** | “Cache thiếu dung lượng thì loại mục nào?” | Mục có thể biến mất **trước** TTL vì giới hạn bộ nhớ, số mục hoặc chính sách loại bỏ |
| **Invalidation** | “Nguồn chuẩn vừa thay đổi; bản sao nào không còn hợp lệ?” | Xóa/đánh dấu cũ các key liên quan để các lần đọc sau lấy dữ liệu mới |

Ví dụ, chính sách của cache danh mục có thể là: key **product:{tenantId}:{productId}**, TTL **90 giây**, tối đa **10.000 mục** trên mỗi instance Caffeine, và **xóa key ngay sau commit** nếu sản phẩm đổi giá. Với Redis, phải xem thêm giới hạn bộ nhớ của dịch vụ, chính sách eviction và số lượng key toàn hệ thống.

**TTL không thay thế invalidation**: nếu hệ thống cần giá được cập nhật sớm sau thao tác ghi, chỉ đợi TTL sẽ tạo một khoảng phục vụ dữ liệu cũ. **Invalidation cũng không thay thế TTL**: bỏ sót một key hoặc mất sự kiện cập nhật có thể khiến bản sao sống vô thời hạn nếu không có cơ chế hết hạn hay đối soát.

TTL tuyệt đối kể từ lần ghi (ví dụ Caffeine **expireAfterWrite**) khác với hết hạn theo lần truy cập (ví dụ **expireAfterAccess**). Chính sách theo truy cập có thể kéo dài tuổi của mục rất nóng; không phù hợp để làm giới hạn độ cũ nếu dữ liệu nguồn có thể thay đổi độc lập.

Không nên áp dụng một TTL cho mọi dữ liệu. Mô tả danh mục có thể chịu cũ trong vài phút, nhưng quyền truy cập, giá áp dụng khi thanh toán hay số lượng hàng còn lại có thể yêu cầu xác thực từ nguồn chuẩn ở thời điểm quyết định.

## 6. Đồng thời: một miss và một lần xóa cache vẫn có thể gây sai

### 6.1. Cache stampede

Khi một key nóng hết hạn, hàng trăm yêu cầu có thể đồng thời miss rồi cùng truy vấn DB. Mặc dù mỗi yêu cầu đúng về mặt chức năng, lượng truy vấn tăng đột biến có thể làm nguồn chuẩn chậm hoặc quá tải.

~~~mermaid
flowchart TD
    R["Nhiều yêu cầu cùng đọc một key đã hết hạn"] --> M["Tất cả gặp MISS"]
    M --> Q["Cùng lúc truy vấn nguồn chuẩn"]
    Q --> O["Tăng độ trễ, tải DB và nguy cơ timeout"]
    M --> L["Giới hạn một yêu cầu nạp cho mỗi key"]
    L --> F["Một lượt đọc nguồn; các yêu cầu còn lại chờ/dùng kết quả"]
~~~

Các biện pháp cần chọn theo môi trường triển khai:

- **Single-flight / request coalescing:** một yêu cầu nạp giá trị cho mỗi key, các yêu cầu cùng key dùng kết quả đó. LoadingCache của Caffeine hoặc một số cache adapter có thể hỗ trợ hành vi tương đương trong **một tiến trình**.
- **Khóa phân tán có timeout:** khi nhiều instance dùng chung Redis, phối hợp việc nạp key nóng; phải tính tới thời gian giữ khóa, chủ sở hữu khóa, lỗi tiến trình và kiểm tra lại cache sau khi lấy khóa.
- **TTL có jitter:** thêm sai lệch ngẫu nhiên có giới hạn vào TTL để nhiều key không cùng hết hạn một lúc.
- **Làm nóng/refresh chủ động, giới hạn tốc độ và bảo vệ nguồn chuẩn:** phù hợp cho các key rất nóng hoặc sau khi triển khai lại.

Khóa trong Caffeine của instance A **không khóa** tiến trình B. Ngược lại, khóa phân tán chỉ giúp giới hạn số lần nạp đồng thời; nó không tự bảo đảm dữ liệu được nạp là phiên bản mới nhất.

### 6.2. Cuộc đua giữa đọc cũ và ghi mới

Một lỗi khó thấy hơn xảy ra ngay cả khi hệ thống đã “ghi DB rồi xóa cache”:

~~~text
Thời điểm   Yêu cầu đọc R                          Yêu cầu ghi W
T1          Cache MISS
T2          DB trả phiên bản v1
T3                                                DB ghi v2 và COMMIT
T4                                                DEL key trong cache
T5          SET key = v1, TTL = 90 giây
T6          Người đọc sau có thể nhận v1 dù DB đã là v2
~~~

Thao tác **DEL** tại T4 không thể xóa một bản sao được nạp **sau** T4. Vì vậy, invalidation cộng TTL đem lại tính nhất quán cuối cùng trong nhiều thiết kế, chứ không phải bảo đảm đọc phiên bản mới ngay sau commit.

Tùy yêu cầu, có thể kết hợp **phiên bản dữ liệu/generation trong key**, kiểm tra phiên bản trước khi ghi vào cache, cơ chế compare-and-set phù hợp, theo dõi sự kiện thay đổi và đối soát, hoặc loại bỏ cache khỏi đường đọc nhạy cảm. Thiết kế phiên bản chỉ có ích khi nơi xác định **phiên bản hiện tại** cũng được duy trì nhất quán; thêm chuỗi “v2” vào key mà không có quy trình chuyển phiên bản không giải quyết được cuộc đua.

## 7. Một tầng cache hay nhiều tầng?

Với ứng dụng chạy nhiều instance, đường dữ liệu có thể có hai mức:

~~~mermaid
flowchart LR
    U["Bên gọi"] --> S["Instance A"]
    S --> L[("L1: Caffeine trong JVM A")]
    L -->|"L1 miss"| R[("L2: Redis dùng chung")]
    R -->|"L2 miss"| D[("Nguồn chuẩn")]
    D -->|"Nạp lại"| R
    R -->|"Nạp lại"| L
    L -->|"Trả kết quả"| S
~~~

| Thành phần | Lợi thế | Điều phải kiểm soát |
| --- | --- | --- |
| **Caffeine (L1)** | Truy cập trong bộ nhớ tiến trình, rất ít chi phí mạng | Mỗi instance giữ một bản sao riêng; cập nhật ở node A không tự xóa bản sao trên node B |
| **Redis (L2)** | Nhiều instance dùng chung key và giá trị; có thể giảm trùng lặp bộ nhớ giữa các node | Phụ thuộc mạng, giới hạn kết nối, dung lượng Redis, lỗi kết nối và cách serialize dữ liệu |
| **Nguồn chuẩn** | Cung cấp dữ liệu có thẩm quyền, xử lý giao dịch nghiệp vụ | Chi phí truy vấn cao hơn; cần được bảo vệ khi cache miss hàng loạt |

Luồng đọc thường là **L1 → L2 → nguồn chuẩn**. Luồng ghi thường là **commit ở nguồn chuẩn → vô hiệu hóa L2 và các bản sao L1 liên quan**. Có thể phát sự kiện tới từng instance để xóa L1; tuy nhiên việc truyền sự kiện có thể trễ hoặc mất, vì vậy TTL ngắn hơn và đối soát vẫn hữu ích. Redis Pub/Sub đơn thuần không phải hàng đợi phát sự kiện có bảo đảm nhận đủ khi consumer ngắt kết nối.

Đừng mặc định hai tầng luôn nhanh hơn. L1 thêm độ phức tạp đồng bộ; nếu L2 đã đủ nhanh và yêu cầu độ mới cao, một tầng Redis có thể dễ vận hành hơn. Đặt cache ở vị trí nào phải dựa trên độ trễ, tần suất truy cập và chi phí giữ nhất quán.

## 8. Minh họa trong Java và Spring

### 8.1. Luồng đọc bằng Spring Cache

Spring Cache cung cấp một lớp trừu tượng cho **tra key → hit/miss → gọi phương thức khi miss → lưu kết quả**. Ví dụ minh họa:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductDto getProduct(String tenantId, long productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
                .map(ProductDto::from)
                .orElse(null);
    }
}
~~~

Nếu cache có giá trị, Spring trả trực tiếp từ cache; nếu miss, phương thức truy vấn repository chạy và kết quả khác null được lưu. Ví dụ này **không cache kết quả không tồn tại**; nếu cần negative caching, phải thiết kế giá trị đại diện và TTL ngắn riêng. Cache key đã đưa tenant vào để giữ đúng phạm vi dữ liệu, nhưng kiểm tra quyền truy cập vẫn là trách nhiệm của ứng dụng.

Ví dụ cấu hình **một tầng Caffeine** với giới hạn dung lượng và TTL:

~~~java
@Bean
CacheManager cacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager("productById");
    manager.setCaffeine(
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofSeconds(90))
                    .recordStats()
    );
    return manager;
}
~~~

Khi đổi sang Redis, luồng ở phương thức **getProduct** về cơ bản giữ nguyên, nhưng cần cấu hình RedisCacheManager (TTL, serializer, tiền tố key và hành vi đối với null). Caffeine lưu giá trị trong JVM; Redis lưu giá trị qua mạng và đòi hỏi cân nhắc kích thước dữ liệu/định dạng serialize. Mỗi cache manager phải được cấu hình nhất quán với ý nghĩa của tên cache.

Lưu ý khi dùng Spring Cache:

- Bật cơ chế caching (thường qua **@EnableCaching**) và gọi phương thức qua Spring proxy; **tự gọi một phương thức @Cacheable từ chính đối tượng** có thể bỏ qua advice cache trong cấu hình proxy thường gặp.
- **@CacheEvict** mặc định thực hiện sau khi phương thức hoàn tất bình thường, nhưng thời điểm đó **không nhất thiết** đồng nghĩa giao dịch ghi DB đã commit. Nếu cần chính xác theo commit, dùng cơ chế after-commit tương ứng hoặc cache manager có hành vi theo giao dịch, đồng thời kiểm tra thứ tự transaction advice.
- **@Cacheable(sync = true)** có thể giúp phối hợp nạp cùng key nếu cache provider hỗ trợ; không nên giả định nó tạo khóa xuyên nhiều instance. Thuộc tính **sync** cũng có các giới hạn khi kết hợp với tùy chọn cache khác (ví dụ **unless**).

### 8.2. Vô hiệu hóa sau commit

Mã giả sau nhấn mạnh thứ tự nghiệp vụ, không phụ thuộc framework:

~~~text
updateProduct(tenantId, productId, newPrice):
    BEGIN TRANSACTION
    UPDATE source_of_truth SET price = newPrice, version = version + 1
    ghi sự kiện ProductChanged vào outbox trong cùng giao dịch (nếu cần tin cậy)
    COMMIT

afterCommit / worker xử lý outbox:
    DEL cache["productById", tenantId + ":" + productId]
    vô hiệu hóa các danh sách/tổng hợp liên quan
    retry hoặc cảnh báo nếu vô hiệu hóa thất bại
~~~

Nếu dùng sự kiện trong tiến trình qua **@TransactionalEventListener(phase = AFTER_COMMIT)**, handler được gọi sau commit thành công của transaction tương ứng. Tuy nhiên, sự kiện chỉ giữ trong bộ nhớ có thể mất khi tiến trình dừng; **outbox bền vững** cần thiết khi không thể chấp nhận bỏ sót invalidation. Với Redis, có thể xóa key cụ thể thay vì quét wildcard trong đường ghi để tránh chi phí khó kiểm soát.

## 9. Luồng dữ liệu khi có lỗi

Cache giúp tăng tốc nhưng đồng thời tạo ra đường lỗi mới. Cần định nghĩa hành vi cho từng loại dữ liệu trước khi đưa vào production.

| Tình huống | Rủi ro | Cách xử lý thường dùng |
| --- | --- | --- |
| Cache không kết nối được | Mọi yêu cầu chuyển xuống DB, gây đột biến tải | Timeout ngắn, circuit breaker, giới hạn truy vấn về nguồn; có thể bypass cache nếu nguồn chịu được |
| Cache miss và nguồn chuẩn timeout | Không thể nạp bản sao mới | Trả lỗi hoặc dùng dữ liệu cũ **chỉ nếu** nghiệp vụ có quy tắc stale fallback |
| Ghi DB đã commit nhưng xóa cache thất bại | Người đọc tiếp tục thấy giá trị cũ | Retry/outbox, TTL dự phòng, metric về độ trễ invalidation |
| Nhiều request cùng miss | Cache stampede làm quá tải nguồn | Single-flight, lock phù hợp, jitter TTL, giới hạn tải |
| Cache chứa bản sao của tenant khác | Sai quyền truy cập, có thể lộ dữ liệu | Thiết kế key theo tenant/phạm vi, kiểm tra quyền trước khi trả, kiểm thử cô lập dữ liệu |
| Dữ liệu serialize/phiên bản schema không tương thích | Lỗi đọc hoặc diễn giải sai | Version key/schema, quy tắc triển khai đồng thời và xóa giá trị cũ |

**Fail-open** (bỏ qua cache để truy vấn nguồn) có thể hợp lý cho nội dung catalog thông thường nếu đã giới hạn tải; **fail-closed** hoặc kiểm tra trực tiếp nguồn chuẩn có thể cần thiết với dữ liệu liên quan tới quyền, số dư hay quyết định đặt hàng. Không nên tự ý trả bản sao cũ ở những đường nghiệp vụ yêu cầu tính đúng đắn cao.

## 10. Đo hiệu quả trên toàn tuyến, không chỉ nhìn hit rate

Vì cache tác động đến cả bên gọi và nguồn chuẩn, cần đo ít nhất ba mặt: **độ trễ**, **tải nguồn** và **tính đúng đắn/độ mới**.

| Nhóm | Chỉ số cần theo dõi | Cách đọc |
| --- | --- | --- |
| Đọc cache | Hit, miss, **hit rate = hits / (hits + misses)** | Tỷ lệ dùng lại bản sao; phải theo từng cache/key group, không chỉ số tổng |
| Trải nghiệm bên gọi | p50, p95, p99 latency, timeout/error rate | Miss hoặc lỗi cache vẫn có thể làm đuôi độ trễ cao |
| Nguồn chuẩn | Số truy vấn/giây, thời gian truy vấn, CPU/connection pool | Cache có thật sự giảm tải hay chỉ thêm một tầng xử lý? |
| Bộ nhớ cache | Số mục, bytes, eviction, thời gian nạp/refresh, saturation | TTL và giới hạn dung lượng có khiến churn liên tục? |
| Nhất quán dữ liệu | Độ trễ invalidation, tuổi bản sao, số lần phát hiện stale read | Hit rate cao vẫn có thể là hệ thống trả giá trị cũ |
| Vận hành | Lỗi Redis/Caffeine loader, lock contention, số request cùng nạp key | Nhận diện stampede, phụ thuộc mạng và các chế độ lỗi |

Ví dụ: hệ thống có **1.000 yêu cầu đọc/giây**, cache hit **90%**. Trong tình huống đơn giản, mỗi miss tương ứng một lần đọc DB và không có truy vấn phát sinh thêm, nguồn chuẩn còn khoảng **100 lượt đọc/giây**, thay vì 1.000. Nhưng thực tế cần tính thêm các đợt stampede, refresh chủ động, query cho một lần miss và việc eviction khiến key nóng bị nạp lại.

Nếu hit mất **3 ms** và miss (gồm đọc nguồn) mất **40 ms**, độ trễ **trung bình lý tưởng** gần bằng **0,9 × 3 + 0,1 × 40 = 6,7 ms** (chưa tính chi phí khác). Tuy nhiên **p95** vẫn có thể gần nhóm miss chậm vì 10% yêu cầu rơi vào nhánh đó. Do vậy, quyết định TTL hay thêm L1 phải dựa trên phân phối độ trễ, chi phí DB và chỉ số dữ liệu cũ, không dựa riêng vào trung bình hoặc hit rate.

Một phép thử vận hành đơn giản:

1. Gọi đọc lần đầu với key chưa có trong cache: ghi lại **MISS → nguồn chuẩn → SET**.
2. Gọi lại khi chưa hết hạn: kỳ vọng **HIT**, không phát sinh đọc nguồn từ luồng cache-aside đó.
3. Cập nhật dữ liệu qua đường ghi chuẩn, chờ hoàn tất cơ chế invalidation; gọi đọc lại và xác minh nhận phiên bản mới.
4. Thử nhiều yêu cầu đồng thời sau khi key hết hạn, lỗi cache và lỗi nguồn chuẩn. Quan sát lượng query, thời gian đáp ứng và phản hồi thực tế.

Đối với tracing/log, nên ghi loại kết quả như **HIT/MISS/BYPASS**, tên cache và thời lượng tải; tránh đưa token, thông tin cá nhân hay toàn bộ dữ liệu nhạy cảm vào nhãn metric hoặc cache key được ghi log.

## 11. Ví dụ kết hợp: trang chi tiết sản phẩm

Giả sử trang bán hàng cần hiển thị tên, mô tả, hình ảnh và giá tham khảo; dữ liệu này được đọc nhiều hơn ghi.

**Khi đọc:** ứng dụng tạo key theo tenant và product ID, tra cache, sau đó tải nguồn chuẩn khi miss. Bản sao có TTL khoảng 90 giây làm giá trị khởi đầu để thử nghiệm; phải hiệu chỉnh dựa trên tần suất sửa sản phẩm và yêu cầu về độ mới thực tế.

**Khi người quản trị sửa sản phẩm:** dịch vụ cập nhật DB trong giao dịch, rồi phát invalidation cho key chi tiết và những kết quả danh sách có chứa sản phẩm. Yêu cầu đọc sau khi các bản sao được xóa sẽ tải lại dữ liệu. Sự kiện cập nhật có thể được đưa vào outbox nếu cần giao đáng tin cậy.

**Khi khách bấm thanh toán:** thao tác xác nhận giá bán có hiệu lực, giữ hàng và trừ tồn kho cần kiểm tra hoặc thực hiện bằng cơ chế giao dịch/đồng bộ của nguồn chuẩn. Không dùng một bản sao cache trang chi tiết làm cơ sở duy nhất để quyết định còn hàng hay giá phải thu.

**Khi lưu lượng tăng vọt:** đo số lần cùng miss một sản phẩm, bổ sung single-flight hoặc biện pháp chống stampede phù hợp, và kiểm tra liệu Redis, DB hay đường mạng mới là nút thắt.

### Bộ câu hỏi thiết kế trước khi bật cache

1. **Ai sở hữu dữ liệu đúng?** Đường ghi nào có thẩm quyền thay đổi nó?
2. **Bên gọi được phép thấy dữ liệu cũ bao lâu?** Hành động nào bắt buộc đọc mới từ nguồn chuẩn?
3. **Key biểu diễn chính xác dữ liệu nào?** Tenant, bộ lọc, phiên bản và quyền truy cập đã được tính tới chưa?
4. **Khi ghi thành công sẽ xóa những bản sao nào?** Thao tác xóa diễn ra sau commit và có retry hay không?
5. **Khi cache hỏng, miss hàng loạt hoặc đọc/ghi xảy ra đồng thời thì sao?** Nguồn chuẩn có chịu được tải tăng không?
6. **Đo gì để chứng minh hiệu quả?** Độ trễ, tải nguồn, dung lượng, tỷ lệ miss, độ trễ invalidation và lỗi nhất quán đã có số liệu chưa?

Nắm rõ ba đường **đọc**, **ghi** và **xử lý lỗi** là nền tảng để quyết định cache key, TTL, eviction, invalidation, chống stampede và lựa chọn công cụ. **Caffeine, Redis và Spring Cache** giúp triển khai từng phần của đường dữ liệu; tính đúng đắn cuối cùng phụ thuộc vào cách hệ thống xác định nguồn chuẩn, trình tự cập nhật và mức độ dữ liệu cũ mà nghiệp vụ chấp nhận.
