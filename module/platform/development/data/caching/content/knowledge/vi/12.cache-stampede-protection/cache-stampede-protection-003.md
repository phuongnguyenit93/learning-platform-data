# Truy vấn liên tục các khóa không tồn tại (cache penetration)

## 1. Khi cache không thể chặn những truy vấn luôn trả về “không có”

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu bằng cách giữ những kết quả có thể tái sử dụng. Nhưng điều gì xảy ra nếu một ứng dụng liên tục nhận yêu cầu tra cứu **những khóa không tồn tại trong nguồn chuẩn**?

Giả sử API sản phẩm nhận hàng nghìn lượt gọi mỗi giây tới các ID như `product:t7:999001`, `product:t7:999002`... Không ID nào có trong database. Ở một triển khai cache-aside phổ biến:

1. Dịch vụ gọi Redis hoặc Caffeine để đọc key.
2. Cache trả **MISS** vì chưa từng có bản ghi tương ứng.
3. Dịch vụ truy vấn database.
4. Database trả **NOT_FOUND** hoặc kết quả rỗng.
5. Ứng dụng chỉ cache giá trị sản phẩm tìm thấy, nên không lưu kết quả rỗng.
6. Lượt gọi tiếp theo lại đi qua cache miss và truy vấn database.

Đây là **cache penetration**: yêu cầu vượt qua tầng cache vì đối tượng cần tìm **không tồn tại ở nguồn chuẩn**, và hệ thống không có cơ chế hiệu quả để chặn hoặc ghi nhớ kết quả “không tồn tại”. Truy vấn có thể hoàn toàn hợp lệ do người dùng nhập sai URL, link lỗi thời hoặc dữ liệu chưa được tạo; cũng có thể xuất phát từ bot thử rất nhiều ID.

> **Điểm cốt lõi:** Một cache hit rate cao với dữ liệu hiện hữu không bảo vệ nguồn chuẩn trước dòng yêu cầu hỏi **khóa vắng mặt**. Muốn chống cache penetration, cần xử lý cả **kết quả âm (negative result)**, **không gian key**, **độ mới khi bản ghi được tạo**, và **giới hạn tải từ người gọi**.

Cần tránh nhầm lẫn giữa `null` trong ứng dụng với các tình huống **“không tồn tại”**, **“không có quyền”**, **“nguồn tạm lỗi”** và **“chưa có thông tin đáng tin cậy”**. Chỉ một số tình huống trong đó mới phù hợp để cache như kết quả âm.

## 2. Dòng truy cập tạo ra cache penetration

### Cache-aside không ghi nhớ kết quả vắng mặt

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Caller
    participant S as Product API
    participant C as Cache
    participant D as Nguồn chuẩn
    U->>S: GET /products/999001
    S->>C: GET product:t7:999001
    C-->>S: MISS
    S->>D: SELECT product 999001
    D-->>S: Không tìm thấy
    S-->>U: HTTP 404
    U->>S: GET /products/999001 lần nữa
    S->>C: GET product:t7:999001
    C-->>S: MISS
    S->>D: SELECT product 999001 lần nữa
    D-->>S: Không tìm thấy
    S-->>U: HTTP 404
~~~

Trong vòng lặp này, mỗi lần gọi đều có thể tạo một truy vấn database, dù **kết quả không thay đổi**. Tải tăng còn kéo theo chi phí mở kết nối, kiểm tra quyền, parse câu truy vấn, tìm index và xử lý kết quả.

Có hai kiểu tải rất khác nhau:

- **Một nhóm key không tồn tại được hỏi lặp lại:** ví dụ 100 ID sai xuất hiện hàng chục nghìn lần. Ghi nhớ kết quả âm với TTL thường mang lại lợi ích lớn.
- **Mỗi yêu cầu dùng một key sai hoàn toàn mới:** ví dụ bot sinh hàng nghìn UUID ngẫu nhiên chưa bao giờ lặp. Negative cache có thể không tạo hit đáng kể, trong khi tiêu tốn bộ nhớ cho hàng nghìn entry mới.

Hai kiểu tải đều có thể là cache penetration nhưng **không nên dùng cùng một biện pháp đơn độc**.

### Chuỗi xử lý sau khi có biện pháp phòng vệ

~~~mermaid
flowchart TD
    A["Request đến API"] --> B["Xác thực, giới hạn lưu lượng và kiểm tra cú pháp"]
    B -->|"Không hợp lệ / vượt hạn mức"| X["Từ chối theo hợp đồng API"]
    B --> C["Chuẩn hóa key theo tenant và ngữ nghĩa truy vấn"]
    C --> D["Tra cache: FOUND / NOT_FOUND / MISS"]
    D -->|"FOUND"| E["Trả giá trị được phép"]
    D -->|"NOT_FOUND còn hạn"| F["Trả kết quả vắng mặt theo quy tắc API"]
    D -->|"MISS"| G{"Bộ lọc tồn tại đáng tin cậy?"}
    G -->|"Chắc chắn vắng mặt"| F
    G -->|"Có thể tồn tại hoặc không sử dụng filter"| H["Đọc nguồn có thẩm quyền"]
    H -->|"Có dữ liệu"| I["Cache FOUND với TTL phù hợp"]
    H -->|"Không tồn tại thực sự"| J["Cache NOT_FOUND với TTL ngắn"]
    H -->|"Lỗi / không xác định"| K["Không ghi NOT_FOUND giả"]
    I --> E
    J --> F
    K --> L["Trả lỗi hoặc xử lý fallback an toàn"]
~~~

Sơ đồ là **mô hình logic**. Các bước xác thực và kiểm tra quyền luôn phải tuân theo hợp đồng bảo mật; không được để kết quả cache vô tình tiết lộ tài nguyên của tenant hoặc người dùng khác.

## 3. Phân biệt penetration với stampede, avalanche và cache pollution

Các lỗi cache đều làm tăng miss nhưng có **nguyên nhân và cách xử lý khác nhau**:

| Hiện tượng | Đặc trưng | Vì sao nguồn bị tải? | Biện pháp ưu tiên |
| --- | --- | --- | --- |
| **Cache penetration** | Truy vấn khóa không tồn tại ở nguồn, liên tục miss | Không ghi nhớ hoặc không thể sàng lọc kết quả vắng mặt | Negative caching, validation, Bloom filter, rate limit |
| **Cache breakdown / hot-key stampede** | Một key **có thật**, rất nóng, vừa hết hạn | Nhiều request cùng miss **một key** và tải lại đồng thời | Single-flight, làm mới chủ động, khóa theo key |
| **Cache avalanche** | Nhiều key hết hạn gần nhau hoặc cả tầng cache mất khả dụng | Nhiều request đồng thời tràn xuống nguồn | TTL jitter, bảo vệ nguồn, khôi phục cache có điều phối |
| **Cache pollution do quét** | Đọc một lần qua nhiều key có thật, ít tái sử dụng | Các key mới chiếm chỗ và đẩy key nóng ra | Admission policy, tránh populate cache cho batch |
| **Cache invalidation race** | Kết quả cũ bị nạp lại sau lúc xóa | Bản sao cũ có thể tiếp tục được phục vụ | Version, invalidation đúng phạm vi, phối hợp loader |

Một key **không tồn tại** được hỏi 1.000 lần đồng thời có thể gây **cả cache penetration lẫn cache stampede tại điểm đầu tiên của negative cache**. Negative caching giải quyết việc **lặp lại sau khi kết quả âm đã được ghi**, còn single-flight giúp gom nhiều request **trong lúc kết quả âm đang được tạo**. Hai kỹ thuật bổ sung cho nhau.

**TTL jitter** hữu ích khi nhiều key hết hạn đồng thời; nó không tự ngăn luồng yêu cầu dùng hàng nghìn key sai chưa từng xuất hiện.

## 4. Định lượng tác động: số key phân biệt quyết định hiệu quả cache

Xét một ví dụ đơn giản, chỉ để luyện phân tích. Trong 60 giây, API nhận **6.000 request/giây** tới khóa không tồn tại.

**Trường hợp A: chỉ 200 khóa sai được hỏi lặp lại.**

Nếu không cache kết quả âm, nguồn có thể phải xử lý tới:

\[
6{,}000 \times 60 = 360{,}000\ \text{lượt truy vấn trong một phút}.
\]

Nếu cache lưu `NOT_FOUND` trong **30 giây**, và giả định mỗi key được nạp **một lần mỗi chu kỳ TTL**, không có eviction, không có race và các yêu cầu phân bố đủ đều, nguồn có thể chỉ cần khoảng:

\[
200 \times \frac{60}{30} = 400\ \text{lượt truy vấn trong một phút}.
\]

Đây là phép ước lượng trong điều kiện lý tưởng; tải thực tế còn phụ thuộc thời điểm key xuất hiện, cơ chế single-flight, TTL jitter, nguồn đọc, cache nhiều tầng và lỗi.

**Trường hợp B: mọi request hỏi một khóa sai mới.**

Có thể xuất hiện tới **360.000 key âm phân biệt** trong một phút, mỗi key không được dùng lại. Khi đó negative caching **không giảm số lần truy vấn đầu tiên**; nó chỉ giữ một lượng lớn bản sao không hữu ích. Nếu mỗi entry tính cả key, value và overhead ước lượng 200 byte, 360.000 entry tương ứng khoảng **72 MB** theo phép nhân thô, chưa kể overhead backend, replication và serializer.

Vì thế, hãy đo đồng thời:

- **Request rate** tới những ID không tồn tại.
- **Distinct-key rate**: số key âm mới trên một đơn vị thời gian.
- **Repeat rate** và tỷ lệ negative-cache hit.
- **Chi phí từng lượt đọc nguồn** và tác động đến người dùng hợp lệ.
- **Dung lượng/eviction** do entry âm tạo ra.

Không thể chọn TTL hay giới hạn số entry hiệu quả chỉ bằng một chỉ số “404 nhiều”.

## 5. Lớp phòng vệ đầu tiên: xác thực, kiểm tra cú pháp và giới hạn không gian key

Trước khi hỏi cache hoặc database, hãy từ chối **đầu vào sai cấu trúc** mà ứng dụng có thể xác định chắc chắn:

- ID bắt buộc là số nguyên dương nhưng được gửi dưới dạng chuỗi ký tự dài hoặc giá trị âm.
- Mã sản phẩm sai định dạng, chứa ký tự cấm hoặc dài vượt giới hạn.
- Tham số page/size vượt giới hạn, sort/filter không nằm trong danh sách cho phép.
- Đường dẫn thiếu tenant/ngữ cảnh cần thiết để xác định khóa hợp lệ.

Ví dụ:

~~~java
public long parseProductId(String rawId) {
    if (rawId == null || !rawId.matches("[1-9][0-9]{0,17}")) {
        throw new IllegalArgumentException("Invalid product id");
    }
    return Long.parseLong(rawId);
}
~~~

Đây là **kiểm tra cú pháp** minh họa, không phải quy tắc rằng mọi product ID đều tối đa 18 chữ số. Giá trị `123456789` có cú pháp hợp lệ nhưng vẫn có thể **không tồn tại** ở DB; validation không thay thế xác minh tồn tại.

### Dùng key canonical để tăng cơ hội hit

Nếu `/products/00042` và `/products/42` cùng chỉ một đối tượng theo hợp đồng API, nên chuẩn hóa về một dạng key, ví dụ `product:v2:t7:42`, để không tạo nhiều entry âm cho cùng kết quả.

Tuy nhiên, **không chuẩn hóa đến mức làm mất chiều dữ liệu quan trọng**:

- `tenantId` nếu mỗi tenant có không gian ID riêng.
- `locale`, phiên bản schema hoặc điều kiện truy vấn nếu chúng thay đổi kết quả.
- Phân vùng quyền/người dùng nếu nội dung hoặc sự tồn tại được phép nhìn thấy khác nhau.

Cache key **không phải cơ chế cấp quyền**. Ứng dụng phải xác thực và kiểm tra quyền đúng tại đường API; không để một `NOT_FOUND` được cache vì người dùng A không có quyền trở thành kết quả “không tồn tại” cho người dùng B có quyền.

## 6. Negative caching: ghi nhớ “không tồn tại” như một kết quả có chủ đích

**Negative caching** lưu một bản ghi biểu thị rằng nguồn có thẩm quyền đã xác nhận **không tìm thấy đối tượng** trong một phạm vi truy vấn cụ thể. Khi nhận lại cùng key trong TTL, ứng dụng trả kết quả âm mà không truy vấn DB.

Không nên dùng chung giá trị `null` để biểu thị cả **cache miss** và **cached not found**. Nếu `cache.get(key)` trả `null` cho cả hai trường hợp, chương trình không thể biết có cần truy vấn nguồn hay không.

Một mô hình dữ liệu rõ ràng:

~~~text
Trạng thái của cache lookup:
    MISS                   // Chưa có kết quả trong cache
    FOUND(product v7)      // Có bản sao sản phẩm
    NOT_FOUND              // Nguồn đã xác nhận vắng mặt
~~~

Trong dữ liệu lưu, có thể dùng **sentinel** hoặc một value có cấu trúc:

~~~json
{"kind":"NOT_FOUND"}
~~~

Với giá trị tìm thấy:

~~~json
{"kind":"FOUND","version":7,"data":{"id":42,"name":"Ví dụ"}}
~~~

Không dùng một chuỗi sentinel có thể trùng với giá trị nghiệp vụ hợp lệ; trường `kind` hoặc kiểu dữ liệu đóng vai trò phân biệt trạng thái. Bản ghi không tìm thấy cần có key, phạm vi tenant, TTL và phiên bản hợp đồng đủ rõ để không bị dùng nhầm.

### Chỉ cache kết quả âm khi nguồn thực sự xác nhận vắng mặt

| Kết quả nguồn | Có nên lưu `NOT_FOUND`? | Lý do |
| --- | --- | --- |
| Truy vấn hợp lệ, DB xác nhận **không có bản ghi** | **Có thể** | Kết quả có thể tái sử dụng trong TTL ngắn |
| API sở hữu trả **404 theo nghĩa thực sự không tồn tại** | **Có thể**, nếu hợp đồng rõ ràng | Phải xét quyền, eventual consistency và phạm vi |
| Kết nối DB timeout | **Không** | Không biết dữ liệu có tồn tại hay không |
| API nguồn trả HTTP 500/503 | **Không** | Đó là lỗi tạm thời, không phải sự vắng mặt |
| Người gọi không có quyền | **Không được mặc định** | 403 hoặc 404 che giấu sự tồn tại là quyết định bảo mật, không nhất thiết là dữ liệu vắng mặt |
| Replica chưa nhận bản ghi mới | **Không chắc chắn** | Replica có thể trả âm giả do replication lag |
| Truy vấn bị giới hạn hoặc dừng giữa chừng | **Không** | Không có chứng cứ nguồn hoàn tất kiểm tra |

**Negative cache phải lưu sự vắng mặt đã được xác minh, không được lưu trạng thái “không kiểm tra được”.** Nếu nguồn không khả dụng, hãy có cách trả lỗi, retry giới hạn hoặc fallback phù hợp thay vì làm hệ thống ghi nhớ sai hàng loạt trong TTL.

## 7. TTL âm: ngắn, hữu hạn và được vô hiệu hóa khi tạo mới

Giả sử `product:t7:42` chưa tồn tại và cache `NOT_FOUND` trong **15 giây**. Sau 3 giây, quản trị viên tạo sản phẩm 42 thành công. Nếu không invalidation, yêu cầu hợp lệ trong 12 giây còn lại có thể vẫn nhận 404.

Đây là đánh đổi cốt lõi: **TTL âm càng dài thì giảm tải đọc lặp càng tốt, nhưng càng có nguy cơ trả “không tồn tại” cho đối tượng vừa được tạo**.

Một chính sách tham khảo để *thử nghiệm*, không phải hằng số tối ưu cho mọi hệ thống:

| Loại entry | TTL minh họa | Nguyên tắc |
| --- | --- | --- |
| Bản ghi FOUND, thay đổi ít | 3–5 phút | Invalidation theo cập nhật, giới hạn độ cũ |
| Bản ghi NOT_FOUND có thể xuất hiện trong tương lai | 5–30 giây | TTL ngắn hơn, xóa ngay khi tạo |
| ID được bảo đảm không bao giờ hợp lệ theo cấu trúc | Không cần DB/cache | Từ chối bằng validation |
| Quyết định quyền truy cập nhạy cảm | Không dựa chỉ vào negative cache | Kiểm tra quyền có thẩm quyền |
| Lỗi nguồn 5xx, timeout | Không lưu dưới dạng NOT_FOUND | Xử lý lỗi và giới hạn tải |

### Khi tạo mới bản ghi

Khi nguồn chuẩn **commit tạo sản phẩm 42**, luồng ghi cần xóa hoặc vô hiệu hóa `NOT_FOUND` của các key liên quan. Nếu cache nhiều tầng gồm Caffeine L1 và Redis L2, phải xét nơi nào đang giữ sentinel âm. Chỉ xóa Redis không tự xóa Caffeine trên các JVM khác.

Một cách thông dụng là **commit DB → phát sự kiện/invalidate cache**; nếu sự kiện có thể mất, dùng transactional outbox hoặc cơ chế retry có quan sát. Nếu quy trình tạo mới cần read-your-writes tức thời, TTL ngắn và invalidation bất đồng bộ đơn thuần vẫn chưa đủ; cần đường đọc có thẩm quyền hoặc generation/version phù hợp.

**TTL jitter** có thể rải thời điểm hết hạn của nhiều key âm nạp cùng lúc, nhưng không phải biện pháp chính cho những request liên tục sinh ID mới, và không thay thế việc invalidation khi bản ghi xuất hiện.

## 8. Caffeine: cache cả FOUND lẫn NOT_FOUND trong một JVM

**Caffeine** là lựa chọn cache cục bộ cho Java. Để có negative caching, hãy lưu một **value không null** có trạng thái rõ ràng, và dùng API nạp theo key để giảm các lượt đọc trùng trong cùng JVM.

Ví dụ kiểu kết quả:

~~~java
public record ProductLookup(boolean found, ProductDto value) {
    public static ProductLookup missing() {
        return new ProductLookup(false, null);
    }

    public static ProductLookup present(ProductDto value) {
        return new ProductLookup(true, value);
    }
}
~~~

Với Caffeine, có thể dùng **Expiry** để đặt TTL khác nhau cho kết quả dương và âm:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

Expiry<String, ProductLookup> expiry = new Expiry<>() {
    private long ttl(ProductLookup value) {
        return TimeUnit.SECONDS.toNanos(value.found() ? 300 : 15);
    }

    @Override
    public long expireAfterCreate(
            String key, ProductLookup value, long currentTime) {
        return ttl(value);
    }

    @Override
    public long expireAfterUpdate(
            String key, ProductLookup value,
            long currentTime, long currentDuration) {
        return ttl(value);
    }

    @Override
    public long expireAfterRead(
            String key, ProductLookup value,
            long currentTime, long currentDuration) {
        return currentDuration;
    }
};

Cache<String, ProductLookup> cache = Caffeine.newBuilder()
        .maximumSize(40_000)
        .expireAfter(expiry)
        .recordStats()
        .build();
~~~

Hàm tra cứu:

~~~java
public ProductLookup lookup(String tenantId, long id) {
    String key = tenantId + ":" + id;

    return cache.get(key, k ->
            repository.findByTenantAndId(tenantId, id)
                    .map(ProductLookup::present)
                    .orElseGet(ProductLookup::missing));
}
~~~

Ở đây `cache.get(key, loader)` phối hợp lượt nạp cạnh tranh cho cùng key **trong một cache instance Caffeine**, giúp tránh nhiều thread cùng miss một ID rồi cùng gọi DB ở thời điểm đầu. Khi key âm đã được ghi, các lần truy cập tiếp theo trong **15 giây** có thể hit `ProductLookup.missing()`.

Giới hạn cần nêu rõ:

- `maximumSize(40_000)` hạn chế số entry ước lượng; một luồng hàng triệu ID ngẫu nhiên vẫn có thể gây **eviction** key âm lẫn key dương.
- Caffeine ở các JVM khác nhau **không dùng chung** sentinel âm và không tự đồng bộ loader.
- `expireAfterRead` giữ thời hạn còn lại, không gia hạn entry âm sau mỗi lượt GET; tránh việc một ID không tồn tại luôn được hỏi khiến sentinel sống vô thời hạn.
- Loader phải ném lỗi khi DB lỗi, **không** biến timeout thành `ProductLookup.missing()`.
- Mỗi lần tạo mới/cập nhật hoặc đổi quyền phải vô hiệu hóa những key liên quan theo ranh giới nghiệp vụ.

Đây là ví dụ tập trung vào caching: các kiểu repository, DTO, import và quy tắc ủy quyền cần được hoàn thiện trong ứng dụng thực.

## 9. Redis: lưu kết quả âm như một entry có TTL riêng

Khi có nhiều instance Spring Boot cùng cần chia sẻ kết quả `NOT_FOUND`, **Redis** có thể giữ sentinel âm trong một cache dùng chung. Điều quan trọng là dùng thao tác ghi có TTL, không để một entry âm tồn tại vô thời hạn do quên đặt expiration.

Ví dụ ý tưởng bằng các lệnh Redis:

~~~redis
SET product:v2:t7:999001 '{"kind":"NOT_FOUND"}' EX 15
GET product:v2:t7:999001
TTL product:v2:t7:999001
~~~

Lệnh `SET ... EX 15` đặt dữ liệu và thời hạn trong cùng thao tác. `GET` lúc đó trả về sentinel, **khác với `nil` khi key vắng mặt**; parser phía ứng dụng phải phân biệt rõ hai trường hợp. TTL âm 15 giây chỉ là ví dụ.

Một bản Java khái niệm dùng **RedisTemplate**:

~~~java
// RedisTemplate<String, ProductLookup> cần được cấu hình serializer phù hợp.
public ProductLookup lookup(String tenantId, long id) {
    String key = "product:v2:" + tenantId + ":" + id;

    ProductLookup cached = redis.opsForValue().get(key);
    if (cached != null) {
        return cached; // FOUND hoặc NOT_FOUND
    }

    ProductLookup loaded = repository.findByTenantAndId(tenantId, id)
            .map(ProductLookup::present)
            .orElseGet(ProductLookup::missing);

    Duration ttl = loaded.found()
            ? Duration.ofMinutes(5)
            : Duration.ofSeconds(15);

    redis.opsForValue().set(key, loaded, ttl);
    return loaded;
}
~~~

**Lưu ý:** `RedisTemplate` cần serializer cho key và value, và các thành phần khác trong ứng dụng phải thống nhất namespace. Dòng `set(..., ttl)` bảo đảm việc ghi value kèm expiration ở mức Redis, nhưng chuỗi `GET → đọc DB → SET` vẫn **không nguyên tử trên toàn hệ thống**. Nếu 200 instance/request cùng miss một key âm mới, chúng vẫn có thể đồng thời đọc DB trước khi sentinel xuất hiện.

Với hàng loạt ID sai khác nhau, Redis có thể đạt giới hạn bộ nhớ. Cần chính sách `maxmemory`, eviction, TTL và **ngân sách riêng cho entry âm**, hoặc hạn chế admission cho nguồn traffic đáng nghi. **Một Redis instance dùng chung không tự cách ly dung lượng giữa các cache name hoặc key prefix.**

## 10. Spring Cache: vì sao cache null mặc định có thể làm penetration kéo dài?

Với `@Cacheable`, một mẫu thường gặp là:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #id",
    unless = "#result == null"
)
public ProductDto getProduct(String tenantId, long id) {
    return repository.findByTenantAndId(tenantId, id).orElse(null);
}
~~~

Ở đây `unless = "#result == null"` **cố ý không cache kết quả null**. Điều đó phù hợp nếu nghiệp vụ không muốn cache absence, nhưng khiến mọi lần truy vấn cùng ID không tồn tại tiếp tục chạm nguồn chuẩn. Bỏ `unless` cũng **không phải giải pháp tổng quát**, vì khả năng cache null phụ thuộc backend, cấu hình và semantics khi đọc lại.

Một cách rõ hơn là **trả về value có trạng thái**:

~~~java
@Cacheable(
    cacheNames = "productLookup",
    key = "#tenantId + ':' + #id",
    sync = true
)
public ProductLookup findProduct(String tenantId, long id) {
    return repository.findByTenantAndId(tenantId, id)
            .map(ProductLookup::present)
            .orElseGet(ProductLookup::missing);
}
~~~

Nhờ luôn trả `ProductLookup` **không null**, provider có thể cache cả FOUND lẫn NOT_FOUND khi backend và serializer cho phép. `sync = true` yêu cầu provider hỗ trợ cơ chế phối hợp nạp, nhưng **không bảo đảm distributed single-flight** giữa tất cả instance chỉ nhờ một annotation.

**TTL theo từng loại kết quả không tự được cấu hình bằng annotation trên.** Nếu dùng `RedisCacheConfiguration.entryTtl(Duration)` cố định, cả hai loại entry có thể nhận cùng TTL. Muốn FOUND sống 5 phút và NOT_FOUND chỉ 15 giây, cần:

- Backend hỗ trợ TTL theo giá trị/kết quả ở phiên bản thư viện đang chạy; hoặc
- Tách đường ghi/cache name với chính sách riêng; hoặc
- Dùng `RedisTemplate` hay Caffeine `Expiry` ở một tầng kiểm soát rõ TTL khi put.

Không nên vừa dùng đường `@Cacheable` vừa ghi Redis thủ công mà **giả định** hai đường này chia sẻ cùng key, serializer và TTL. Hãy kiểm tra cache manager thực tế, proxy interception và đường `@CacheEvict` khi dữ liệu được tạo.

## 11. Bloom filter: loại bỏ những key chắc chắn không thuộc tập tồn tại

**Bloom filter** là một cấu trúc dữ liệu xác suất kiểm tra một khóa có thể thuộc tập đã biết hay không. Nó rất hữu ích khi **đại đa số yêu cầu dùng ID sai chưa từng lặp**, khiến negative caching tạo nhiều entry nhưng ít hit.

Một Bloom filter đúng và được đồng bộ với tập dữ liệu có hai kiểu trả lời:

- **Definitely absent:** key **chắc chắn không có trong tập đã đưa vào filter**, theo điều kiện filter được xây và duy trì đầy đủ. Có thể tránh truy vấn nguồn.
- **Possibly present:** key **có thể có**, hoặc chỉ là **false positive**. Cần hỏi cache/nguồn chuẩn để xác nhận.

**Bloom filter có thể có false positive**, tức trả “có thể tồn tại” cho ID không tồn tại, gây thêm một truy vấn nguồn. Với tập dữ liệu đã được đưa vào filter đầy đủ và không bị quản lý sai, Bloom filter tiêu chuẩn **không có false negative** đối với thành viên của tập đã insert.

~~~mermaid
flowchart TD
    A["Yêu cầu key K, đã kiểm tra auth và cú pháp"] --> C["Tra cache"]
    C -->|"HIT FOUND hoặc NOT_FOUND"| V["Trả kết quả đã kiểm soát quyền"]
    C -->|"MISS"| B{"Bloom filter đã đồng bộ?"}
    B -->|"Definitely absent"| N["Không cần query nguồn"]
    B -->|"Possibly present"| D["Đọc nguồn chuẩn"]
    B -->|"Không chắc độ mới"| D
    D -->|"Có dữ liệu"| P["Cache FOUND"]
    D -->|"Vắng mặt"| Q["Cache NOT_FOUND"]
~~~

### Bloom filter khác negative cache ở đâu?

| Tiêu chí | Negative cache | Bloom filter |
| --- | --- | --- |
| Lưu gì? | Kết quả vắng mặt cụ thể của **những key đã truy vấn** | Một biểu diễn gọn của **tập key có thể tồn tại** |
| Hiệu quả khi cùng ID sai lặp lại | Thường cao | Cao nếu filter loại được ID |
| Hiệu quả khi mỗi ID sai đều mới | Thấp nếu không lặp | Có thể cao nếu filter đáng tin cậy |
| Chi phí lưu | Entry theo từng key âm, kèm TTL | Bit array / cấu trúc xác suất, không chứa value của từng key |
| Vấn đề chính | Trả 404 cũ khi bản ghi vừa tạo; phình bộ nhớ | Đồng bộ membership khi thêm key; false positive |
| Có xác minh quyền và tồn tại thực tế không? | Không thay thế xác minh quyền | Không; “possibly present” không xác nhận bản ghi tồn tại |

### Ước lượng bộ nhớ Bloom filter

Với **n** phần tử được đưa vào, **m** bit và **k** hàm băm độc lập gần đúng, xác suất false positive thường được xấp xỉ:

\[
p \approx (1-e^{-kn/m})^k.
\]

Để giữ khoảng **1% false positive** cho **1 triệu ID**, cấu hình lý tưởng cần xấp xỉ **9,6 triệu bit**, khoảng **1,2 MB** cho bit array, với khoảng **7 phép băm** mỗi truy vấn. Đây là tính toán lý thuyết, chưa gồm metadata, cơ chế cập nhật, lưu trữ/replication và overhead của thư viện.

Không phải hệ thống nào cũng cần Bloom filter. Nếu số key không tồn tại tương đối ít và lặp lại, negative caching đơn giản hơn nhiều. Bloom filter đáng cân nhắc khi **keyspace lớn**, tỷ lệ key không hợp lệ cao và có cách duy trì membership đáng tin cậy.

## 12. Giới hạn nguy hiểm của Bloom filter: dữ liệu mới và bộ lọc chưa đồng bộ

Giả sử một Bloom filter được xây lúc 10:00 với các ID đã tồn tại. Lúc 10:01, nguồn chuẩn tạo sản phẩm 42, nhưng filter chưa được cập nhật. Một request lúc 10:01:01 tra filter có thể nhận kết quả **“definitely absent”**, mặc dù sản phẩm 42 **đã tồn tại trong database**.

Đây không phải false negative của thuật toán đối với tập phần tử **đã được thêm vào filter**; đó là **sai khác giữa tập filter đang biểu diễn và tập dữ liệu thực tế**. Hậu quả quan sát được vẫn là từ chối nhầm một bản ghi hợp lệ.

### Những thay đổi phải được thiết kế

1. **Create:** khi sinh key mới, cập nhật membership và trạng thái công bố trước khi yêu cầu mới được phép dùng kết luận “không có”, hoặc cho phép bypass filter tới khi filter đồng bộ.
2. **Delete:** filter chuẩn thường không hỗ trợ xóa bit tùy ý vì các key có thể chia sẻ bit. Một key đã xóa còn được filter trả “possibly present” thường chỉ tạo **truy vấn nguồn dư**, không phải cấp sai quyền.
3. **Rebuild:** nếu xây lại từ snapshot, cần xử lý các key được tạo trong khi rebuild; có thể dùng snapshot + changelog rồi đổi phiên bản filter an toàn.
4. **Multi-tenant:** phân vùng membership đủ đúng theo tenant hoặc namespace. Không suy ra ID của tenant A tồn tại ở tenant B.
5. **Sự cố cập nhật filter:** nếu không chắc filter đã bao phủ dữ liệu mới, **fail open cho tra cứu membership** (đi nguồn thay vì trả 404 dựa trên filter), có giám sát và cảnh báo.

Một Bloom filter chưa đồng bộ **không nên được phép trở thành nguồn quyết định cuối cùng** cho những dữ liệu có yêu cầu hiện hữu tức thời hoặc liên quan quyền truy cập.

Nếu dùng loại counting Bloom filter có hỗ trợ xóa, cần thiết kế và kiểm thử đúng semantics vì xóa sai hoặc lỗi đồng bộ có thể làm filter báo âm giả. Tên cấu trúc “Bloom” không thay thế kiểm chứng quá trình cập nhật.

## 13. Single-flight cho key âm nóng: tránh nạp trùng khi cache mới trống

Negative caching giúp các request **sau khi** `NOT_FOUND` đã được lưu. Nhưng ngay lúc key âm lần đầu xuất hiện, 300 request cùng hỏi một ID sai có thể cùng thấy MISS và cùng truy vấn DB.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant D as DB
    A->>C: GET invalid:42
    C-->>A: MISS
    B->>C: GET invalid:42
    C-->>B: MISS
    A->>D: load(42)
    B->>D: load(42)
    D-->>A: NOT_FOUND
    D-->>B: NOT_FOUND
    A->>C: SET NOT_FOUND
    B->>C: SET NOT_FOUND
~~~

Giải pháp là **request coalescing / single-flight theo key**, hoặc một API atomic loader nếu provider hỗ trợ.

Trong **một JVM**, Caffeine `Cache.get(key, loader)` có thể phối hợp những lượt nạp cùng key trong một cache instance. Với nhiều JVM, mỗi Caffeine vẫn có thể tạo một lần load riêng. Có thể cân nhắc cơ chế phối hợp phân tán qua Redis khi số lượt trùng gây vấn đề thực tế.

Một luồng phân tán cần các bước rõ ràng:

~~~text
1. GET cache[key] -> MISS.
2. Thử lấy lease theo key với thời hạn rõ ràng.
3. Nếu lấy được lease: kiểm tra lại cache[key].
4. Nếu vẫn MISS: truy vấn nguồn và lưu FOUND/NOT_FOUND với TTL phù hợp.
5. Giải phóng lease bằng compare-token-and-delete nguyên tử.
6. Nếu không lấy lease: chờ/backoff có giới hạn, đọc lại cache,
   hoặc có fallback được bảo vệ bằng rate limit/timeout.
~~~

**Không dùng DEL lock key vô điều kiện** sau khi lease hết hạn: worker đến muộn có thể xóa khóa của worker khác. Và lease không ngăn worker cũ **SET kết quả lỗi thời** sau khi một bản ghi vừa được tạo; trường hợp cần freshness cao phải dùng version/generation hoặc nguồn đọc có mức nhất quán phù hợp.

**Single-flight theo key cũng không giúp nhiều nếu mỗi request dùng một key sai hoàn toàn khác nhau.** Khi đó phải ưu tiên Bloom filter, validation, giới hạn truy vấn và bảo vệ nguồn dữ liệu.

## 14. Rate limiting: ngăn dòng key mới không giới hạn

Khi người gọi có thể tự tạo ID tùy ý, họ có thể phát hàng nghìn key sai mới mỗi giây. Dù mỗi key âm được cache 15 giây, lần truy vấn đầu tiên vẫn đến DB, và cache âm tiêu tốn bộ nhớ.

**Rate limiting** hoặc **admission control** giúp giới hạn tải trên đường truy cập trước khi DB quá tải:

- Giới hạn theo **API route** và mức độ đắt của truy vấn.
- Giới hạn theo **danh tính đã xác thực / tenant / API key** nếu có.
- Giới hạn theo **IP/network** như một lớp bổ sung, lưu ý NAT và proxy có thể gộp nhiều người hợp lệ.
- Giới hạn **toàn cục** hoặc theo backend để bảo vệ nguồn khi nhiều client cùng truy cập.
- Đặt hạn mức **concurrency, timeout, queue**; không chỉ yêu cầu/giây.

Không nên **chỉ rate limit theo từng key**: bot thay key ở mỗi request có thể né hạn mức. Cũng không nên biến mỗi key sai thành một counter có TTL dài, vì bộ đếm chống lạm dụng lại tạo vấn đề cardinality/bộ nhớ tương tự negative cache.

### Phân biệt từ chối vì quá tải với không tồn tại

Khi đã vượt ngưỡng, API có thể trả **429 Too Many Requests** (theo hợp đồng), không ghi `NOT_FOUND` vào cache và không coi đó là DB đã xác nhận khóa không tồn tại. Khi bảo vệ nguồn, trả phản hồi quá tải có kiểm soát thường tốt hơn làm sập dịch vụ phục vụ người dùng hợp lệ.

Với traffic hợp lệ nhưng có tỷ lệ ID sai cao, cần kiểm tra luồng UI, link chết, pagination, migration dữ liệu, client cache hoặc quá trình đồng bộ. Không mặc định mọi 404 là tấn công; mục tiêu là giảm tải đồng thời giữ trải nghiệm và tính đúng đắn.

## 15. Tác động tới độ mới, bảo mật và API semantics

### Negative 404 không phải kết quả chung cho mọi người dùng

Có hệ thống cố ý trả 404 thay vì 403 để **không tiết lộ tài nguyên có tồn tại hay không**. Trong tình huống đó, 404 có thể có nghĩa “không được phép biết”, không phải “không có trong database”. Nếu cache 404 toàn cục theo ID, người dùng có quyền có thể nhận nhầm kết quả của người không có quyền.

Yêu cầu an toàn:

1. Xác thực và áp dụng quyền tại đúng điểm, kể cả lúc cache hit.
2. Dùng key phân vùng theo tenant/phạm vi có ảnh hưởng kết quả.
3. Không cache quyết định bảo mật như “được phép hay không” theo TTL dài nếu quyền cần thu hồi ngay.
4. Tránh phản hồi hoặc metric công khai giúp suy đoán sự tồn tại của dữ liệu nhạy cảm.
5. Không ghi raw token, cookie, mật khẩu hoặc input nhạy cảm vào cache key hay log.

### Không biến sự cố nguồn thành 404 trong nhiều phút

Một anti-pattern nguy hiểm:

~~~java
try {
    return repository.findById(id).orElse(null);
} catch (Exception ex) {
    return null; // Sai: biến lỗi DB thành NOT_FOUND.
}
~~~

Nếu kết quả `null` được lưu thành negative cache, một phút lỗi DB có thể làm nhiều key hợp lệ bị ghi nhận nhầm là vắng mặt **sau khi DB đã phục hồi**. Hãy giữ lỗi tạm thời là lỗi; chỉ cache `NOT_FOUND` khi nhận được kết quả nguồn đủ tin cậy.

### Không dùng cache làm nguồn quyết định có hậu quả cao

Tồn kho cần giữ hàng, số dư, quyền đã thu hồi hoặc giá chốt giao dịch phải được xác minh qua **nguồn có thẩm quyền** cùng giao dịch/cập nhật có điều kiện phù hợp. Negative caching và Bloom filter là công cụ tối ưu đọc, không thay thế kiểm tra bất biến tại thời điểm ra quyết định.

## 16. Thiết kế nhiều tầng: Caffeine L1, Redis L2 và nguồn chuẩn

Một hệ thống Spring Boot nhiều instance có thể đi qua:

~~~mermaid
flowchart LR
    A["Caller"] --> B["API instance"]
    B --> L1["Caffeine L1"]
    L1 -->|"MISS"| L2["Redis L2"]
    L2 -->|"MISS"| G["Membership gate (nếu có)"]
    G -->|"Có thể tồn tại"| D["Database / source service"]
    G -->|"Chắc chắn vắng và filter đáng tin"| N["NOT_FOUND"]
    D -->|"Có dữ liệu"| P["FOUND + TTL"]
    D -->|"Vắng mặt"| M["NOT_FOUND + TTL ngắn"]
    P --> L2
    M --> L2
    L2 --> L1
~~~

Có ba rủi ro quan trọng:

**1. Negative cache cục bộ của từng instance.** Nếu Redis đã xóa `NOT_FOUND` sau khi tạo bản ghi nhưng Caffeine instance B vẫn còn sentinel âm, request qua B vẫn nhận 404. Cần invalidation L1 theo các instance, TTL ngắn phù hợp hoặc không lưu âm ở L1 khi yêu cầu đọc mới cao.

**2. Một Bloom filter chung chưa được đồng bộ.** Nếu filter âm sai do chưa nhận ID mới, việc xóa negative entry trong Redis cũng không giúp đường miss khi filter tiếp tục chặn trước DB.

**3. Redis miss và loader đồng thời trên nhiều instance.** Redis chia sẻ value nhưng không tự điều phối chuỗi `GET → DB → SET` của mọi client. Chống nạp trùng tùy quy mô cần được thiết kế riêng; một lock tại JVM A không điều phối JVM B.

Nếu Redis dùng để lưu cả session hoặc trạng thái có thẩm quyền, không tùy tiện chọn eviction policy có thể xóa các key đó để dành chỗ cho negative cache. Tách ngân sách cache và dữ liệu có yêu cầu độ bền khi cần.

## 17. Quan sát: đo penetration chứ không chỉ tổng hit rate

Các chỉ số cần phân biệt **kết quả âm hợp lệ**, **cache miss thực sự**, và **tỷ lệ key mới**:

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| API | 404 rate, 429 rate, latency p95/p99 theo route | Có dòng truy vấn không tìm thấy tăng đột biến không? |
| Cache | Positive hit, negative hit, miss, eviction, TTL expiration | Cache có giúp chặn lặp key âm không? |
| Không gian key | Unique key âm / phút, tỷ lệ key âm chỉ thấy một lần | Negative caching có phù hợp với workload không? |
| Nguồn chuẩn | Lookup không tìm thấy / giây, DB QPS, latency, connection pool | Lượng truy vấn âm đến DB có giảm không? |
| Bloom filter | Definitely-absent rate, false-positive sample, tuổi filter, độ trễ cập nhật | Filter có giảm tải mà không chặn nhầm key mới không? |
| Concurrency | Concurrent loads/key, follower wait, số lần load trùng | Có stampede ở lúc tạo entry âm đầu tiên không? |
| Dung lượng | Entry âm theo số lượng/byte, eviction key dương | Entry âm có đẩy working set nóng ra khỏi cache không? |
| Đúng đắn | 404 sai sau create, invalidation lag, stale negative | Người dùng có gặp lỗi vì cache âm cũ không? |
| An ninh | Rate-limit hits, tải theo tenant/consumer, input validation failures | Có client nào tạo tải bất thường không? |

Đừng để **high-cardinality metric** thành nguồn quá tải mới. Không đưa từng product ID/user ID vào label metric hoặc ghi giá trị nhạy cảm. Có thể dùng histogram, bucket, bộ đếm theo cache name/route/tenant class và ước lượng distinct key mà không lộ raw input.

### Một chỉ số hữu ích: tỷ lệ âm được tái sử dụng

\[
\text{Negative hit rate} =
\frac{\text{số lượt tra cứu được trả từ NOT\_FOUND trong cache}}
{\text{tổng lượt tra cứu cho các key được xác định là vắng mặt}}.
\]

Mẫu số cần được định nghĩa bằng telemetry đủ tin cậy, vì nhiều lượt trả từ cache không đi DB nên không thể xác minh lại ngay rằng key vẫn đang vắng mặt. Thực tế nên theo dõi **negative-hit count** và **source-negative lookup count** riêng, kết hợp sampling/audit để ước lượng độ chính xác; đừng tuyên bố chính xác tuyệt đối từ một tỷ lệ thiếu dữ liệu.

## 18. Kiểm thử thực hành: ba loại traffic âm

Một bài kiểm thử có thể dùng **Caffeine**, **Redis** và fake repository đếm số lượt gọi. Giữ nguyên dữ liệu nguồn để so sánh baseline, sau đó thử ba loại workload.

### Kịch bản A — Một ID không tồn tại bị truy vấn dồn dập

1. Cache ban đầu trống, DB không có ID `t7:999001`.
2. Cho 100 request cùng đến trong một khoảng ngắn.
3. Với `getIfPresent → DB → put` không phối hợp, quan sát số lần DB được gọi.
4. Bật atomic loader Caffeine hoặc single-flight đúng phạm vi, so sánh số lần DB load.
5. Tiếp tục gọi trong TTL âm: kỳ vọng **negative hits** tăng và nguồn không bị gọi lại cho mỗi request.
6. Chờ TTL hết hạn: kiểm tra có nạp lại hợp lệ và cơ chế bảo vệ lần miss mới.

### Kịch bản B — Mỗi request hỏi một ID ngẫu nhiên khác nhau

1. Gửi 10.000 request tới 10.000 ID sai phân biệt.
2. Đo số nguồn lookup âm và số entry âm được giữ.
3. Xác nhận negative caching đơn thuần **không thể tạo hit** nếu key không lặp.
4. Bật validation/rate limit phù hợp hoặc Bloom filter đã đồng bộ; so sánh QPS nguồn và tỷ lệ phản hồi hợp lệ.
5. Kiểm tra không làm eviction các key dương nóng và không gây false negative cho ID vừa tạo.

### Kịch bản C — Từ không tồn tại thành tồn tại

1. Tra ID 42 khi nguồn chưa có; cache `NOT_FOUND` với TTL 15 giây.
2. Tạo ID 42 và commit DB.
3. Chủ động kiểm tra phản hồi trước/sau invalidation trên từng instance Caffeine và Redis.
4. Nếu có Bloom filter, thử thời điểm filter chưa được cập nhật.
5. Xác minh đường đọc mới thấy `FOUND` đúng theo cam kết về độ mới; nếu cam kết yêu cầu tức thời, cache âm không được chặn đường đọc có thẩm quyền.

### Kịch bản D — Lỗi nguồn và phân quyền

1. Khi nguồn timeout/503, xác minh không có sentinel `NOT_FOUND` mới bị ghi.
2. Cố ý tạo 404 do che giấu quyền rồi thử người dùng có quyền: kết quả không được chia sẻ sai giữa các ngữ cảnh.
3. Kiểm tra key tenant khác nhau không trộn kết quả.
4. Gửi request vượt giới hạn và xác nhận API trả trạng thái quá tải riêng, không ghi kết quả 404 giả.

Kiểm thử phải quan sát **trạng thái cuối ở nguồn, cache value/TTL, số lượt load, invalidation và phản hồi thực tế cho người dùng**. Một test chỉ đếm status 404 không chứng minh đã chống được cache penetration.

## 19. Tình huống thiết kế: API tìm sản phẩm bị quét ID

Giả sử một dịch vụ bán hàng có **8 instance Spring Boot**, Caffeine trên mỗi JVM, Redis chia sẻ và database chứa **1 triệu sản phẩm**. API `GET /products/{id}` nhận 8.000 request/giây; sau một chiến dịch bot, **5.000 request/giây** tới ID không tồn tại, phần lớn là ID mới.

**Phân tích ban đầu:**

- Nếu chỉ cache dữ liệu `FOUND`, phần lớn 5.000 request/giây xuyên qua cache.
- Nếu chỉ thêm `NOT_FOUND` TTL 30 giây, hàng nghìn ID mới vẫn phải chạm DB lần đầu, dễ làm Redis phình to.
- Nếu chỉ thêm single-flight cho một key, số ID khác nhau quá lớn nên lợi ích thấp.
- Nếu chỉ dùng Bloom filter nhưng chưa đồng bộ với việc tạo sản phẩm mới, khách có thể bị từ chối nhầm.
- Nếu chỉ rate limit mọi người dùng như nhau, có thể ảnh hưởng traffic hợp lệ qua NAT hoặc khách đang duyệt danh mục.

**Một kế hoạch nhiều lớp có thể triển khai và đo:**

1. **Xác định traffic:** tách các request từ người dùng đã xác thực, crawler hợp lệ, link lỗi và nguồn bất thường. Đo unique key âm, source-negative QPS và p99.
2. **Validation:** chặn ID sai cú pháp, độ dài bất thường, tham số không hợp lệ; chuẩn hóa key theo tenant và schema.
3. **Bảo vệ backend:** đặt giới hạn tần suất theo caller/tenant và hạn mức toàn cục để ngăn keyspace vô hạn tiêu thụ connection pool.
4. **Negative caching:** lưu `NOT_FOUND` có TTL ngắn và bounded capacity cho những key lặp, không ghi cache lỗi DB/timeout.
5. **Single-flight:** gom yêu cầu đồng thời cùng một ID sai trong một JVM; xem xét phối hợp nhiều instance nếu miss trùng vẫn đáng kể.
6. **Bloom filter (nếu xứng đáng):** đo lợi ích tiềm năng rồi xây filter từ tập ID có thẩm quyền; chỉ dùng kết luận vắng mặt khi cách cập nhật/rebuild đủ tin cậy, còn không thì đọc nguồn.
7. **Đường tạo sản phẩm:** sau commit, invalidation negative cache ở Redis/Caffeine; cập nhật membership và phiên bản theo hợp đồng độ mới.
8. **Quan sát và hiệu chỉnh:** so sánh source QPS âm, p95/p99, positive hit rate, cache capacity, số 404 sai sau create và tỷ lệ false positive của filter.

Mục tiêu không phải “không bao giờ có 404” hoặc “không bao giờ query DB cho ID sai”. Mục tiêu là **xử lý chính xác sự vắng mặt**, ngăn các truy vấn lặp không cần thiết, chống lạm dụng keyspace và giữ nguồn chuẩn đủ năng lực phục vụ request hợp lệ.

## 20. Checklist trước khi đưa vào vận hành

Có thể mô tả chính sách ở mức thiết kế:

~~~yaml
# Ví dụ mô tả kiến trúc, không phải cấu hình Spring chạy trực tiếp
cache: product-lookup
sourceOfTruth: product-service
cacheKeyDimensions: [schemaVersion, tenantId, productId]
positiveResult:
  ttlSeconds: 300
  invalidateOn: [product-update, product-delete]
negativeResult:
  representation: explicit-not-found-value
  ttlSeconds: 15
  maxEntries: bounded
  invalidateOn: [product-create, relevant-permission-change]
  doNotCache: [timeouts, 5xx, unknown-permission-state]
loadCoordination:
  local: caffeine-atomic-get-or-load
  distributed: only-if-measured-necessary
penetrationDefense:
  inputValidation: enabled
  rateLimit: by-caller-plus-backend-budget
  bloomFilter: optional-and-freshness-aware
observability:
  - negative-cache-hit
  - source-not-found-qps
  - distinct-missing-keys
  - positive-key-evictions
  - stale-negative-after-create
  - request-p99
~~~

Trước khi triển khai, xác nhận:

1. **Đâu là “không tồn tại” thật?** Nguồn chuẩn có trả lời đáng tin cậy, hay 404 còn biểu thị không có quyền/replica trễ?
2. **Key đã đủ chiều dữ liệu chưa?** Tenant, user scope, filter và phiên bản có làm kết quả khác nhau?
3. **Kết quả âm sẽ sống bao lâu và bị xóa thế nào khi tạo mới?** TTL ngắn chỉ là lớp dự phòng.
4. **Lượng ID âm lặp lại hay luôn mới?** Điều này quyết định giá trị của negative caching so với Bloom filter và rate limit.
5. **Có phối hợp nạp cùng key trên đúng phạm vi không?** Caffeine local khác Redis nhiều instance.
6. **Có ngân sách bộ nhớ không?** Entry âm không được chiếm hết chỗ của key dương nóng.
7. **Đã thử lỗi nguồn, tạo mới, phân quyền và nhiều instance chưa?** Không được biến timeout thành 404 hay chặn nhầm tài nguyên hợp lệ.

## 21. Kết luận: bảo vệ nguồn chuẩn mà không lưu giữ sự vắng mặt sai

**Cache penetration là dòng yêu cầu đến những key không tồn tại khiến cache liên tục miss và nguồn chuẩn bị truy vấn lặp.** Negative caching hiệu quả khi các key âm **được hỏi lại**; Bloom filter có thể ngăn nhiều key âm **mới** nếu membership được duy trì đúng; validation, rate limiting và kiểm soát concurrency bảo vệ nguồn trước traffic bất thường. Mỗi giải pháp có rủi ro riêng về độ mới, quyền truy cập, dung lượng và vận hành.

Trong **DATA_CACHING**, hãy dùng **Caffeine** để phối hợp nạp và cache kết quả âm trong một JVM, **Redis** để chia sẻ sentinel có TTL qua nhiều instance, và **Spring Cache** với kiểu kết quả rõ ràng để tránh bỏ sót negative caching chỉ vì `null`. Luôn kiểm soát TTL, eviction, invalidation, bộ nhớ và đo hiệu quả thực tế. **Không được đổi một đợt truy vấn 404 tốn tài nguyên thành một hệ thống trả 404 sai cho dữ liệu vừa được tạo hoặc đang có quyền truy cập hợp lệ.**
