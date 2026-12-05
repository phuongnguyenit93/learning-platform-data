# Phân biệt không tìm thấy dữ liệu với lỗi tạm thời của nguồn

> **Học phần:** DATA_CACHING · **Chương:** Tra cứu và nạp

Trong một luồng đọc *cache-aside*, việc không tìm thấy **khóa trong cache** là điều bình thường: ứng dụng cần đọc nguồn dữ liệu rồi có thể nạp kết quả vào cache. Tuy nhiên, khi ứng dụng đọc nguồn, **nguồn trả lời rằng đối tượng không tồn tại** và **nguồn không thể đưa ra câu trả lời đáng tin cậy** là hai trạng thái hoàn toàn khác nhau. Nhầm lẫn chúng có thể khiến hệ thống trả sai HTTP 404, lưu “không tồn tại” quá lâu, che giấu sự cố database, hoặc tạo ra hàng loạt lượt đọc gây quá tải nguồn.

Bài học trong module **DATA_CACHING** tập trung vào việc giữ **tính đúng đắn** khi tăng tốc bằng Caffeine, Redis hoặc Spring Cache: định nghĩa kết quả đọc rõ ràng, chỉ negative-cache trường hợp đã xác nhận, giới hạn TTL, invalidation khi dữ liệu xuất hiện, bảo vệ nguồn lúc lỗi tạm thời và đo ảnh hưởng tới độ trễ, dung lượng, tải nguồn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache miss**, **nguồn xác nhận không tìm thấy** và **không thể xác định do lỗi nguồn**.
2. Ánh xạ chính xác những trạng thái đó thành kết quả nghiệp vụ/HTTP và chính sách ghi cache.
3. Thiết kế *negative caching* bằng sentinel và TTL ngắn, đồng thời biết khi nào không nên dùng.
4. Xử lý timeout, mất kết nối, rate limit, lỗi deserialize, dữ liệu đọc từ replica và thay đổi quyền truy cập mà không biến lỗi thành kết quả âm tính.
5. Viết đường đọc cache-aside có kiểm soát lỗi với Spring Cache hoặc một lớp cache tường minh.
6. Xây dựng các ca kiểm thử và metric để phát hiện 404 giả, dữ liệu mới bị cache âm tính che khuất, và đợt miss làm nguồn quá tải.

## 2. Ba trạng thái cốt lõi không được gộp làm một

Xét API:

~~~http
GET /api/products/735
~~~

API cần lấy sản phẩm 735 của tenant hiện tại. Có ba kết quả quan sát rất khác nhau:

| Trạng thái | Ý nghĩa | Bước tiếp theo |
| --- | --- | --- |
| **Cache miss** | Không có bản sao phù hợp trong cache, hoặc bản sao đã hết hiệu lực | Truy vấn nguồn chuẩn; **chưa kết luận sản phẩm có tồn tại hay không** |
| **Confirmed not found** | Nguồn đủ thẩm quyền đã trả lời thành công rằng không có đối tượng thỏa phạm vi đọc | Trả kết quả “không tìm thấy”; chỉ negative-cache nếu chính sách cho phép |
| **Source unavailable / unknown** | Timeout, mất kết nối, hết connection, nguồn đang lỗi hoặc không thể xác minh câu trả lời | Ghi nhận lỗi; thực hiện fallback/retry có giới hạn; **không cache thành NOT_FOUND** |

Ví dụ, một truy vấn database được thực thi thành công và trả về 0 dòng **có thể** cho phép kết luận “không tồn tại trong phạm vi truy vấn”. Trái lại, truy vấn chưa chạy vì timeout không cung cấp bằng chứng rằng ID đó không tồn tại.

Một câu dễ nhớ:

> **“Không tìm thấy dữ liệu trong cache” chỉ có nghĩa “chưa có bản sao”; “nguồn báo không tìm thấy” có thể là kết quả nghiệp vụ; “không đọc được nguồn” là trạng thái chưa biết.**

### 2.1. Không nhầm HTTP 404 với lỗi hạ tầng

Ánh xạ điển hình tại lớp HTTP:

| Điều kiện nghiệp vụ / hạ tầng | HTTP thường gặp | Có thể tạo negative-cache entry? |
| --- | --- | --- |
| Sản phẩm không tồn tại, nguồn xác nhận theo đúng tenant/phạm vi | `404 Not Found` | Có điều kiện |
| Client gửi ID/định dạng sai | `400 Bad Request` | Không; kiểm tra đầu vào trước cache |
| Người dùng không được xem tài nguyên | `403 Forbidden` hoặc `404` theo chính sách không tiết lộ sự tồn tại | **Không dùng chung sentinel NOT_FOUND** như trường hợp thực sự không tồn tại |
| Database tạm thời không kết nối, connection pool cạn, downstream 503 | `503 Service Unavailable` (hoặc mã lỗi hệ thống phù hợp) | Không |
| Nguồn đọc quá thời gian chờ | `503` hoặc `504 Gateway Timeout` tùy kiến trúc/vai trò gateway | Không |
| Nguồn từ chối vì vượt quota/rate limit | `429 Too Many Requests` hoặc mã trả về từ dependency được ánh xạ phù hợp | Không |
| Đối tượng bị xóa vĩnh viễn và API có chính sách biểu diễn trạng thái đó | Có thể `410 Gone` | Chỉ sau khi xác nhận hợp đồng và yêu cầu độ mới |

HTTP status là **đầu ra của API**, không phải định nghĩa trực tiếp của cache value. Một dịch vụ nội bộ có thể trả mã lỗi tùy hợp đồng; nhiệm vụ của tầng đọc là giữ nguyên ý nghĩa “đã xác nhận thiếu” hay “không xác định”.

### 2.2. Không phải mọi kết quả “0 dòng” đều xác nhận chắc chắn

Cần xét độ tin cậy của nguồn:

- Query đọc đúng **primary** hoặc snapshot thỏa yêu cầu nhất quán có thể xác nhận việc không tồn tại trong phạm vi đã đọc.
- **Read replica đang trễ** có thể chưa thấy bản ghi vừa được tạo; “0 dòng” phản ánh trạng thái replica, chưa chắc là chân lý hiện tại.
- Một **search index** cập nhật bất đồng bộ có thể chưa index xong sản phẩm mới.
- API downstream trả 404 có thể là kết quả phân quyền hoặc 404 từ tầng proxy, chưa chắc là “ID không tồn tại ở nguồn chuẩn”.
- Query lọc theo `active=true` trả 0 dòng có thể nghĩa là **không hiển thị trong danh sách đang hoạt động**, không phải bản ghi vật lý không tồn tại.

Vì thế, “confirmed not found” luôn có phạm vi: **không tìm thấy cái gì, trong tập dữ liệu nào, tại thời điểm/độ nhất quán nào, theo quyền nào**.

## 3. Luồng đọc cache-aside với trạng thái rõ ràng

### 3.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Request đọc"] --> B["Xác thực, kiểm tra phạm vi, tạo key"]
    B --> C["Tra cache"]
    C --> D{"Cache lookup"}
    D -->|"Positive hit"| E["Trả dữ liệu hợp lệ"]
    D -->|"Negative hit hợp lệ"| F["Trả NOT_FOUND theo phạm vi key"]
    D -->|"Miss"| G["Đọc nguồn chuẩn"]
    D -->|"Lỗi cache"| H["Chọn bypass hoặc fail theo chính sách"]
    H --> G
    G --> I{"Kết quả đọc nguồn"}
    I -->|"FOUND"| J["Cache value dương nếu phù hợp"]
    J --> K["Trả dữ liệu"]
    I -->|"NOT_FOUND được xác nhận"| L{"Cho phép negative caching?"}
    L -->|"Có"| M["Ghi NOT_FOUND sentinel với TTL ngắn"]
    L -->|"Không"| N["Không ghi cache"]
    M --> O["Trả NOT_FOUND"]
    N --> O
    I -->|"UNKNOWN / SOURCE_ERROR"| P["Không ghi NOT_FOUND"]
    P --> Q["Trả lỗi hoặc fallback theo chính sách"]
~~~

Nhánh **lỗi cache** trong sơ đồ không mặc định luôn bypass: đó là một lựa chọn có điều kiện. Nếu toàn bộ request bypass Redis sang database khi Redis mất kết nối, nguồn có thể sụp đổ do đột biến tải. Ứng dụng cần timeout, giới hạn song song, circuit breaker/backpressure phù hợp.

### 3.2. Bảng trạng thái bắt buộc giữ riêng

| Kết quả tra cache | Có đọc nguồn? | Kết quả nguồn | Ghi cache? | Kết quả API |
| --- | --- | --- | --- | --- |
| Positive hit còn hợp lệ | Không | — | Không | 200 với dữ liệu phù hợp |
| Negative hit còn hợp lệ | Không | — | Không | 404 theo chính sách |
| Miss | Có | FOUND | Ghi positive entry nếu cho phép | 200 |
| Miss | Có | NOT_FOUND xác nhận | Có thể ghi sentinel TTL ngắn | 404 |
| Miss | Có | TIMEOUT / UNAVAILABLE | **Không ghi NOT_FOUND** | Lỗi có kiểm soát hoặc fallback đã thỏa thuận |
| Lỗi cache | Tùy chính sách | FOUND | Có thể bỏ qua ghi khi cache lỗi | 200 nếu nguồn thành công |
| Lỗi cache | Tùy chính sách | Lỗi tiếp | Không | Lỗi; tránh che giấu bằng 404 |
| Cache payload hỏng | Đọc nguồn lại nếu an toàn | Tùy nguồn | Sửa/evict entry theo chính sách | Không âm thầm biến thành “không tồn tại” |

Khái niệm **negative hit** ở đây là entry được cố ý ghi nhận “đối tượng không tồn tại”; nó **không** phải cache miss. Tách hai bộ đếm giúp biết cache có thực sự ngăn các truy vấn ID không tồn tại hay không.

## 4. Negative caching là gì và giải quyết vấn đề nào?

Negative caching là lưu **một kết quả âm tính đã được xác nhận** trong thời gian giới hạn, để các request sau không phải hỏi nguồn cùng một câu hỏi.

Giả sử 600 request/giây liên tục hỏi các ID không tồn tại do một bot hoặc client bị lỗi, và 80% số request lặp lại đúng các key đó trong 10 giây. Nếu dùng sentinel phù hợp, số lần đọc nguồn có thể giảm đáng kể; tuy nhiên số liệu thực phải được đo theo phân bố key và hit rate trong TTL.

Ví dụ value:

~~~text
Key: catalog:product-public:v2:tenant=17:id=9999

Value:
  kind: NOT_FOUND
  checkedAt: 2026-01-12T08:30:00Z

TTL: 10 giây (chỉ là ví dụ)
~~~

Lần đầu: cache miss → nguồn trả “không tìm thấy” một cách tin cậy → ghi sentinel. Lần sau: cache hit sentinel → trả 404 mà không đọc nguồn.

**Không sử dụng chuỗi “null” không phân biệt được trạng thái.** Chỉ riêng `null` có thể bị hiểu là “khóa không có”, “giá trị bị thiếu”, “nguồn trả null” hoặc “lỗi decode”. Nên dùng một kiểu/envelope có phân biệt `FOUND` với `NOT_FOUND`, hoặc sử dụng một negative cache riêng có chính sách rõ ràng.

### 4.1. Positive và negative entry có vòng đời khác nhau

| Đặc tính | Positive caching | Negative caching |
| --- | --- | --- |
| Value | Dữ liệu đã tìm thấy | Sentinel có nghĩa “đã xác nhận không tìm thấy” |
| TTL | Theo tần suất cập nhật và độ cũ chấp nhận | Thường ngắn hơn vì dữ liệu **có thể xuất hiện** |
| Khi đối tượng được tạo | Cache positive được nạp từ nguồn | Phải evict sentinel liên quan hoặc chờ TTL nếu nghiệp vụ cho phép |
| Khi đối tượng bị xóa | Positive cũ cần evict | Request sau có thể ghi sentinel nếu đã xác nhận |
| Khi nguồn lỗi | Không tự có giá trị mới | **Không tạo sentinel** |
| Rủi ro lớn | Trả value đã cũ | Trả 404 dù đối tượng đã tồn tại |

Không có TTL chuẩn cho tất cả hệ thống. Sentinel 10–15 giây có thể hợp lý ở một hệ thống catalog công khai, nhưng có thể là quá dài nếu người dùng vừa tạo tài nguyên và yêu cầu đọc thấy ngay. Tùy bài toán, **không negative-cache** mới là quyết định đúng.

### 4.2. Quy tắc ghi sentinel

Chỉ ghi negative entry nếu **đồng thời** thỏa những điều kiện sau:

1. Đã xác thực và giới hạn phạm vi truy vấn/tenant phù hợp; không trộn kết quả giữa người dùng không được chia sẻ dữ liệu.
2. Nguồn trả lời thành công và ngữ nghĩa của kết quả là “không tồn tại”, không phải lỗi timeout hoặc không đủ quyền.
3. Độ trễ đồng bộ nguồn (replica, index, external synchronization) phù hợp với kết luận hoặc có cơ chế đọc lại nguồn mạnh hơn.
4. TTL và đường invalidation khi tạo/phục hồi đối tượng đã được thiết kế.
5. Value sentinel có biểu diễn riêng và không thể bị nhầm với cache miss hay response rỗng hợp lệ.

Với API có kết quả danh sách, “danh sách rỗng” có thể là **kết quả thành công** với HTTP 200, không phải “404 cho một object”. Cần giữ nghĩa cụ thể cho từng endpoint.

## 5. Lỗi tạm thời của nguồn: phải trả về trạng thái “chưa biết”

### 5.1. Những lỗi không được đổi thành NOT_FOUND

- Database mất kết nối, connection pool cạn, deadlock hoặc timeout.
- RPC/downstream trả `500`, `502`, `503`, `504`.
- Hết quota hoặc bị rate limit, trừ khi giao thức cung cấp kết quả nghiệp vụ khác.
- Request bị hủy trước khi nguồn trả câu trả lời đáng tin.
- Deserialize/parse response lỗi khiến không thể biết nguồn đã trả dữ liệu nào.
- Replica chưa đồng bộ nếu hợp đồng yêu cầu đọc tức thời sau khi ghi.

Những lỗi trên không chứng minh bản ghi không tồn tại. Việc chuyển chúng sang 404 có thể tạo chuỗi hậu quả:

~~~text
DB timeout
    -> catch(Exception) { return Optional.empty(); }
    -> 404 cho một đối tượng vẫn tồn tại
    -> negative cache lưu "NOT_FOUND"
    -> DB hồi phục nhưng API tiếp tục 404 đến khi sentinel hết hạn
~~~

Đoạn `catch(Exception) { return Optional.empty(); }` là **mẫu lỗi**, không nên dùng. Nó phá vỡ thông tin phân biệt “không có bản ghi” với “không thể xác định”.

### 5.2. Retry không phải lúc nào cũng tốt

Một số lỗi mạng là tạm thời và có thể được thử lại, nhưng retry phải có:

- **Giới hạn số lần**, timeout cho từng attempt và deadline tổng của request.
- Backoff có jitter khi phù hợp; tránh các instance retry đồng thời theo cùng nhịp.
- Chỉ retry thao tác an toàn/idempotent; việc “read” của API có thể kéo theo tác dụng phụ ở downstream, cần kiểm tra hợp đồng.
- Circuit breaker hoặc concurrency limit để tránh dồn tải lên nguồn đang quá tải.
- Một cách phân loại rõ cho lỗi **không retry**: dữ liệu không tồn tại đã xác nhận, lỗi validation, từ chối quyền.

Không lặp vô hạn chỉ để cố biến lỗi thành một câu trả lời. Nếu nguồn vẫn không phục hồi, báo trạng thái chưa thể phục vụ, kèm mã lỗi phù hợp và observability đủ để điều tra.

### 5.3. Fallback sang dữ liệu cũ có điều kiện

Một số hệ thống cho phép *stale-if-error*: nếu có **giá trị dương cũ** từng được xác nhận, có thể phục vụ nó trong một cửa sổ bổ sung khi nguồn đang lỗi.

Đây là **chính sách mở rộng riêng**, không mặc định có trong cache-aside. Cần quy định:

- Đối tượng nào được phép stale (ví dụ mô tả danh mục công khai), trường nào tuyệt đối không (ví dụ quyền truy cập hoặc dữ liệu tài chính nhạy cảm).
- Tuổi tối đa của dữ liệu cũ, cách ghi nhận và thông báo cho hệ thống giám sát.
- Nếu cache đã hết hạn, provider có thực sự giữ lại payload để phục vụ stale không; nhiều provider xóa/ẩn entry khi TTL hết.
- Khi nguồn phục hồi, request làm mới thế nào để kết thúc trạng thái stale.

**Không tự dùng negative sentinel đã hết hạn như căn cứ trả 404 trong lúc nguồn lỗi.** Việc tài nguyên từng không tồn tại không chứng minh nó vẫn chưa được tạo.

## 6. Thiết kế kết quả đọc nguồn bằng kiểu dữ liệu tường minh

Một lớp đọc tốt nên thể hiện ít nhất ba trạng thái:

~~~text
SourceLookup<T> =
    Found(T value)
  | NotFound
  | Unavailable(error)
~~~

Trong Java/Spring, cách triển khai thông thường là:

- `Optional<ProductView>` biểu diễn **nguồn truy vấn thành công** nhưng có hoặc không có bản ghi.
- Các exception được phân loại riêng biểu diễn **nguồn không thể trả lời đúng**, ví dụ `DataAccessException` cho lỗi ở tầng truy cập dữ liệu.
- Không catch mọi exception rồi trả `Optional.empty()`.

### 6.1. Ví dụ Spring Boot: cache positive, không cache lỗi

Đây là một đường đọc minh họa dùng Spring Cache; phần repository giả định trả kết quả theo đúng tenant.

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
public class ProductReadService {
    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productPublicViewV2",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductPublicView loadPublic(long tenantId, long productId) {
        // Optional.empty() chỉ khi truy vấn hoàn thành và không có bản ghi.
        // Lỗi DB phải được ném lên tầng xử lý lỗi.
        return repository.findPublicView(tenantId, productId)
                .orElse(null);
    }
}
~~~

Đường gọi bên ngoài phương thức `loadPublic` có thể ánh xạ:

~~~java
ProductPublicView view = productReadService.loadPublic(tenantId, productId);
if (view == null) {
    throw new ProductNotFoundException(productId);  // HTTP 404
}
return view;                                         // HTTP 200
~~~

Nếu repository ném exception do timeout/đứt kết nối, phương thức không trả `null`; exception được chuyển sang đường xử lý lỗi nguồn (ví dụ 503) bằng exception handler phù hợp. Spring Cache thông thường không ghi kết quả khi phương thức ném exception. `unless = "#result == null"` đảm bảo **không ghi kết quả null** trong ví dụ này.

**Giới hạn của ví dụ:**

- `ProductRepository`, mapping lỗi và kiểm tra quyền phải được định nghĩa theo ứng dụng thực tế. Ở đây chỉ minh họa cách giữ ba trạng thái tách biệt.
- Mọi đối tượng cached phải phù hợp với tenant/phân quyền và schema; nếu view khác theo locale hoặc nhóm giá, key cần có những chiều đó.
- Đường gọi phải đi qua Spring proxy để `@Cacheable` hoạt động theo cơ chế AOP mặc định; **self-invocation** trong cùng bean có thể bỏ qua interceptor.
- TTL nằm trong cấu hình provider (Redis/Caffeine), không do `@Cacheable` tự đặt ở đoạn code này.
- Ví dụ **chưa negative-cache**, vì sentinel cần TTL và invalidation riêng.

### 6.2. Nếu muốn negative caching, dùng value có kiểu rõ ràng

Mã giả sau mô tả một cache store hỗ trợ TTL theo từng lần ghi; không phụ thuộc API cụ thể của Redis hay Caffeine:

~~~text
readProduct(tenantId, productId):
    authorize(tenantId, productId)
    key = "product-public:v2:tenant=" + tenantId + ":id=" + productId

    try:
        entry = cache.get(key)
    catch CacheUnavailable:
        record(cache_lookup_error)
        entry = MISS                       # bypass theo chính sách

    if entry is FOUND(value):
        return OK(value)
    if entry is NOT_FOUND:
        return NOT_FOUND

    try:
        result = repository.findByTenantAndId(tenantId, productId)
    catch SourceTimeout or SourceUnavailable:
        record(source_error)
        return UNAVAILABLE                 # tuyệt đối không set sentinel

    if result is FOUND(value):
        cache.putBestEffort(key, FOUND(value), ttl=5_minutes)
        return OK(value)

    if result is CONFIRMED_NOT_FOUND:
        cache.putBestEffort(key, NOT_FOUND, ttl=10_seconds)
        return NOT_FOUND
~~~

**Giả định quan trọng:** `repository.findByTenantAndId` phải phân biệt kết quả đã được xác nhận với timeout, mất kết nối và các ngoại lệ khác. `putBestEffort` chỉ được bỏ qua **lỗi ghi cache đã được phân loại** khi đường API cho phép; không nuốt ngoại lệ lập trình hoặc lỗi quyền truy cập. Nếu hệ thống không cho phép bypass cache vì áp lực nguồn hoặc tính nhất quán, phải thay nhánh lỗi cache bằng hành vi fail có kiểm soát.

### 6.3. TTL khác nhau cho positive và negative

Nếu dùng `@Cacheable` với một cache name và TTL cố định, positive và negative entry thường chia sẻ chính sách hết hạn của cache name đó. Muốn áp dụng TTL khác nhau, có thể:

1. Dùng API của provider (ví dụ RedisTemplate với TTL trên từng key) sau lớp abstraction được kiểm soát.
2. Chia thành hai namespace/cache riêng với TTL và quy tắc lookup rõ ràng.
3. Dùng cache có expiry theo entry nếu provider và cách tích hợp hỗ trợ.

Mỗi phương án làm tăng độ phức tạp khi invalidation. Không cố nhét sentinel vào DTO thông thường rồi hy vọng một `@Cacheable` tự chọn TTL thích hợp.

## 7. Invalidation khi dữ liệu mới xuất hiện

Negative caching có một rủi ro đặc trưng: **bản ghi được tạo trong lúc sentinel còn sống**.

Ví dụ:

~~~text
t0: GET product 9999 -> nguồn trả NOT_FOUND -> cache sentinel TTL 30s
t1: POST tạo product 9999 -> commit DB thành công
t2: GET product 9999 -> hit sentinel cũ -> 404 (sai với kỳ vọng đọc sau ghi)
t30: Sentinel hết hạn; lần đọc kế tiếp mới thấy bản ghi
~~~

Nếu nghiệp vụ yêu cầu người tạo thấy dữ liệu ngay ở t2, phải thiết kế một trong các cơ chế:

- **Evict sentinel sau khi create commit thành công**, theo đúng keyspace/tenant/locale/phiên bản liên quan.
- Dùng key version/generation phù hợp để request mới không thấy sentinel thuộc thế hệ cũ.
- Với đường đọc cần nhất quán ngay, bypass negative cache hoặc kiểm tra nguồn có độ nhất quán đủ mạnh.
- Nếu cho phép eventual consistency, xác định **ngưỡng stale cụ thể** và TTL tương ứng.

### 7.1. Race giữa loader và lệnh tạo dữ liệu

Ngay cả khi đã evict sau commit vẫn có thể xảy ra:

~~~text
Request R                           Request W
---------------------------------   --------------------------------
MISS
Đọc nguồn thấy chưa có ID 9999
                                    Tạo ID 9999, commit
                                    Evict NOT_FOUND sentinel
Ghi NOT_FOUND sentinel mới
GET sau đó hit NOT_FOUND dù ID đã tồn tại
~~~

Vì R ghi sau thao tác evict, bản ghi âm tính có thể **tái xuất hiện**. Đây là phiên bản negative-cache của race nạp lại dữ liệu cũ trong cache-aside.

Giải pháp phụ thuộc yêu cầu nhất quán: version/generation kiểm soát thao tác put, nguồn đọc có version phù hợp, đồng bộ loader với write, hoặc không negative-cache đường đọc yêu cầu mạnh. “Evict sau commit” là bước quan trọng nhưng **không tự bảo đảm** loại trừ mọi race.

### 7.2. Tenant, quyền và “ẩn sự tồn tại”

Giả sử API cố tình trả 404 khi người dùng không được phép xem một tài nguyên, nhằm tránh tiết lộ sự tồn tại. Nếu lưu 404 đó dưới key chỉ có `productId`, người dùng **có quyền** có thể nhận lại 404 từ cache của người không có quyền.

Các phương án an toàn hơn:

- Thực hiện kiểm tra quyền ở vị trí phù hợp trước cache lookup và giữ cache value thuộc phạm vi **được phép chia sẻ**.
- Đưa tenant, scope quyền/nhóm phân quyền vào key nếu chúng thực sự quyết định kết quả, đồng thời xem xét thay đổi quyền và invalidation.
- Không negative-cache câu trả lời “không được phép” như “không tồn tại” dùng chung.
- Với thông tin nhạy cảm hoặc thay đổi quyền thường xuyên, cân nhắc không negative-cache.

**Không thể dùng cache key thay thế authorization.** Dù key có đầy đủ trường, ứng dụng vẫn cần kiểm tra quyền theo chính sách.

## 8. Nguồn có replica và dữ liệu nhất quán cuối cùng

Trong hệ thống có read replica, search index hoặc event-driven projection, “not found” có thể là **kết quả tạm thời vì chưa đồng bộ** dù truy vấn không báo lỗi.

~~~text
t0: Primary DB commit product 735
t1: Read replica chưa nhận bản ghi mới
t2: GET qua replica -> trả 0 dòng
t3: Ứng dụng negative-cache trong 60 giây
t4: Replica đã đồng bộ, nhưng request vẫn hit sentinel đến khi hết TTL
~~~

Ở đây nguồn không “lỗi” theo nghĩa trả 503, nhưng kết luận “không có sản phẩm” **không phù hợp với yêu cầu đọc sau khi ghi**. Cần lựa chọn theo SLA consistency:

| Yêu cầu | Hướng xử lý |
| --- | --- |
| Đọc ngay sau tạo phải thấy bản ghi | Dùng primary cho đường đọc liên quan, read-your-writes token/version, hoặc bypass negative cache |
| Chấp nhận trễ lan truyền vài giây | Giới hạn TTL sentinel dưới ngân sách độ cũ và đo độ trễ replica/index |
| Kết quả tìm kiếm chỉ cần gần đúng trong một khoảng | Cache query theo chính sách freshness riêng; phân biệt danh sách rỗng với lỗi tìm kiếm |
| Tài nguyên liên quan quyền truy cập hoặc thanh toán | Đòi hỏi bảo đảm phù hợp; không dùng negative caching tùy tiện |

Giải pháp “retry một lần trên primary khi replica trả not found” có thể hữu ích cho một số luồng, nhưng phải kiểm soát tải primary và được xác nhận bằng yêu cầu nhất quán; không áp dụng vô điều kiện cho mọi request.

## 9. Khi nguồn lỗi: bảo vệ hệ thống khỏi miss storm

Với cache-aside, mỗi cache miss có thể đi tới nguồn. Nếu cache vừa bị xóa, TTL hết hạn đồng loạt hoặc Redis không sẵn sàng, hàng trăm request có thể cùng hỏi nguồn:

~~~text
        Cache không có entry / Redis lỗi
                     |
           Rất nhiều request miss
                     |
       DB / downstream / search cluster
                     |
       Queue tăng, timeout, lỗi 5xx
~~~

Không được giảm lỗi 5xx trên dashboard bằng cách cố tình trả 404 và cache sentinel: khi đó tỷ lệ lỗi HTTP có thể trông “tốt” hơn nhưng **tính đúng đắn đã hỏng**.

### 9.1. Biện pháp bảo vệ thường dùng

| Biện pháp | Mục đích | Điều cần chú ý |
| --- | --- | --- |
| Single-flight theo key trong một instance | Nhiều request cùng key chia sẻ một lần load | Không tự ngăn miss đồng thời giữa các instance |
| Phối hợp nạp phân tán | Giảm loader trùng ở nhiều instance | Lock/lease, timeout, trường hợp owner chết, nguồn vẫn lỗi |
| Circuit breaker | Ngừng gọi nguồn lỗi liên tục trong một thời gian | Không được biến trạng thái open thành “not found” |
| Bulkhead/concurrency limit | Bảo vệ connection/thread/DB | Có thể phải từ chối bớt request với lỗi rõ ràng |
| Backoff + jitter khi retry | Tránh retry đồng loạt | Giữ deadline tổng và giới hạn số lần |
| TTL jitter/refresh có kiểm soát | Giảm đợt hết hạn nhiều key | Không chữa được một key nóng bị miss đồng loạt nếu không phối hợp |
| Stale-if-error có giới hạn | Giữ availability cho dữ liệu cho phép cũ | Chỉ dùng theo hợp đồng tính mới; không tự dùng negative stale |

### 9.2. Cache âm tính cũng cần chống stampede

Nếu hàng nghìn request cùng hỏi một ID chưa tồn tại và cache đang trống, trước khi sentinel đầu tiên được ghi, tất cả có thể cùng truy vấn nguồn. Có thể dùng single-flight/coordination tương tự positive cache. Khi source trả not found chắc chắn, mới phát tán sentinel đúng phạm vi key.

Nếu có nhiều tầng (Caffeine L1 → Redis L2 → DB), phải thống nhất cách biểu diễn sentinel, thời hạn và invalidation giữa các tầng. Evict Redis nhưng Caffeine vẫn giữ negative entry cũ có thể tiếp tục trả 404.

## 10. Quan sát và cảnh báo riêng cho kết quả âm tính

### 10.1. Các bộ đếm cần tách

| Metric logic | Các giá trị nên phân biệt | Mục đích |
| --- | --- | --- |
| `cache_lookup_total` | `positive_hit`, `negative_hit`, `miss`, `error` | Không gộp negative hit với miss |
| `source_lookup_total` | `found`, `confirmed_not_found`, `timeout`, `unavailable`, `other_error` | Nhận biết nguồn thiếu dữ liệu hay nguồn lỗi |
| `negative_cache_write_total` | `success`, `skipped`, `failure` | Biết sentinel được nạp theo điều kiện nào |
| `negative_cache_invalidation_total` | Theo lý do tạo/phục hồi/xóa khác | Theo dõi dữ liệu mới xuất hiện |
| `http_requests_total` | 200, 400, 403, 404, 429, 503, 504... | Nhìn đúng hành vi API và tỉ lệ thay đổi |
| Latency histogram | Cache get, source load, HTTP p95/p99 | Đánh giá hiệu năng và tail latency |
| Nguồn | DB queries/s, connection wait, CPU, timeout | Phát hiện fallback gây quá tải |

Đây là **tên metric minh họa**, phải ánh xạ vào hệ thống Micrometer/OpenTelemetry/Prometheus thực tế. Không gắn user ID, token hoặc full cache key vào metric label vì cardinality và rủi ro bảo mật.

### 10.2. Cảnh báo 404 bất thường

Không nên coi mọi 404 tăng là lỗi kỹ thuật. Một chiến dịch quét ID không tồn tại có thể làm 404 tăng mà nguồn vẫn khỏe. Nhưng các dấu hiệu sau cần điều tra:

- 404 tăng đột biến **ngay sau** khi source timeout/503 tăng.
- Negative-hit rate tăng bất thường sau triển khai cache mới.
- Người dùng vừa tạo đối tượng nhưng GET ngay lập tức trả 404 kéo dài quá mức cam kết.
- Tỷ lệ 404 khác biệt lớn giữa instance/tenant hoặc giữa primary và replica.
- Source đã hồi phục nhưng negative-hit tiếp tục cao, không có invalidation phù hợp.

### 10.3. Một phép tính lợi ích

Giả sử:

- 300 lượt đọc/giây nhắm vào ID không tồn tại đã được nguồn xác nhận.
- Trong cửa sổ TTL, 70% các lượt đó có thể negative-hit.
- Mỗi lần nguồn được hỏi là một truy vấn DB.

Số lượt truy vấn có thể tránh xấp xỉ:

~~~text
300 × 0,70 = 210 truy vấn/giây
~~~

Đây chỉ là ước lượng; cần đo DB query/s thực tế và phân bố key. Nếu negative TTL làm 404 giả khi dữ liệu mới xuất hiện, **lợi ích về tải không bù được sai lệch nghiệp vụ**.

## 11. Bộ ca kiểm thử thiết yếu

Những tình huống sau nên được chạy với cùng cấu hình TTL và phạm vi cache sẽ dùng thật:

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| 1. Cache miss, nguồn có dữ liệu | Xóa entry của ID tồn tại | 200; tạo positive entry; lượt sau hit |
| 2. Nguồn xác nhận không tồn tại | ID thiếu, DB hoạt động bình thường | 404; nếu đã bật negative caching, ghi sentinel có TTL phù hợp |
| 3. Negative hit | Gọi lại cùng ID/tenant trong TTL | 404 từ sentinel, không truy vấn DB |
| 4. Nguồn timeout | Giả lập timeout khi cache miss | Lỗi nguồn, **không ghi sentinel** |
| 5. Nguồn lỗi rồi hồi phục | Lần đầu lỗi, lần sau nguồn trả FOUND | Lần sau trả 200; không bị chặn bởi 404 giả |
| 6. Tạo tài nguyên sau negative cache | Ghi sentinel rồi commit bản ghi mới | Evict/version thích hợp; GET mới thấy tài nguyên đúng SLO |
| 7. Loader ghi chậm sau create | Cho R nhận NOT_FOUND cũ, W commit/evict, R tiếp tục ghi | Không cho phép trả 404 kéo dài quá chính sách; kiểm tra cơ chế chống race |
| 8. Replica trễ | Primary đã có, replica chưa thấy | Hành vi tuân thủ hợp đồng read-after-write; không kéo dài sai lệch vì sentinel |
| 9. Sai tenant/quyền | Cùng ID nhưng phạm vi quyền khác nhau | Không dùng chung kết quả sai quyền, kể cả khi HTTP che giấu bằng 404 |
| 10. Redis lỗi | GET/SET ném exception | Bypass hoặc fail có kiểm soát; không biến cache error thành NOT_FOUND |
| 11. Stampede cùng ID thiếu | Nhiều request đồng thời khi key trống | Load nguồn được giới hạn, không gây DB spike vượt ngưỡng |
| 12. L1 và L2 | Caffeine có sentinel cũ, Redis đã evict | Không để L1 phá vỡ freshness đã cam kết |

### 11.1. Ví dụ kiểm chứng bằng bảng thời gian

Một bài test về kết quả lỗi:

~~~text
T0: Xóa key của product 735.
T1: Cấu hình repository trả timeout.
T2: Gọi GET /products/735 -> 503 (ví dụ), cache vẫn MISS.
T3: Cho repository trả ProductView(735).
T4: Gọi GET /products/735 -> 200; cache lưu FOUND.
T5: Gọi lại -> 200 từ cache, repository không được gọi.
~~~

Nếu ở T4 vẫn trả 404, rất có thể ứng dụng đã cache kết quả âm tính từ lỗi tại T2 hoặc bị lẫn key/version/quyền. Cần kiểm tra cả payload cache, các lớp middleware và cache L1/L2, không kết luận chỉ dựa trên mã HTTP.

## 12. Bài tập tình huống

Một nền tảng học trực tuyến có API `GET /courses/{id}`:

- 120 request/giây, trong đó một phần request hỏi mã khóa học chưa tồn tại.
- PostgreSQL primary nhận thao tác tạo khóa học; một read replica phục vụ nhiều request GET.
- Redis lưu cache được chia sẻ giữa 6 instance; TTL positive 5 phút.
- Sản phẩm yêu cầu sau khi giảng viên tạo khóa học, họ phải xem được khóa học mới ngay.
- Khi PostgreSQL không sẵn sàng, API cần báo lỗi rõ ràng và không tạo dữ liệu sai.

**Câu hỏi:**

1. Replica trả 0 dòng ngay sau khi primary tạo khóa học. Có nên ghi sentinel NOT_FOUND 60 giây không?
2. Redis miss, replica timeout. API nên trả 404 hay lỗi nguồn? Có nên cache kết quả?
3. Với mã khóa học thực sự không tồn tại, khi nào negative caching có ích?
4. Giảng viên tạo khóa học trong khi negative sentinel vẫn tồn tại: cần cơ chế nào?
5. Nếu cho phép bypass Redis khi Redis mất kết nối, phải bảo vệ PostgreSQL như thế nào?
6. Nêu ít nhất năm metric/ca kiểm thử để xác minh giải pháp.

### 12.1. Gợi ý lời giải

**1.** Không nên ghi sentinel dài dựa vào replica có thể đang trễ, vì nó phá vỡ yêu cầu “tạo xong phải đọc được ngay”. Có thể đưa đường đọc của người tạo về primary, dùng read-your-writes hoặc cơ chế version đảm bảo đủ mới; nếu negative-cache đường này, cần chứng minh nó không che khuất bản ghi mới.

**2.** Timeout mang nghĩa “không biết”, nên trả lỗi nguồn thích hợp (ví dụ 503/504 theo kiến trúc) hoặc fallback đã được cho phép. **Không** tạo NOT_FOUND entry.

**3.** Khi có các key thiếu lặp lại nhiều lần trong thời gian ngắn, nguồn xác nhận thiếu đủ tin cậy và sản phẩm cho phép 404 tồn tại trong TTL đã định nghĩa. Sentinel cần khóa theo tenant/quyền phù hợp.

**4.** Invalidate sentinel sau commit; nếu cần bảo đảm mạnh, phải giải quyết cả race loader ghi NOT_FOUND sau sự kiện tạo, chẳng hạn dùng version/generation hoặc bypass negative cache trên đường đọc cần tức thời.

**5.** Timeout Redis ngắn, giới hạn đồng thời đọc DB, circuit breaker/backpressure và theo dõi query/s, connection pool, p95/p99. Bypass ồ ạt có thể làm database sụp dù code vẫn “fallback”.

**6.** Đo positive hit/negative hit/miss riêng, source found/not-found/timeout, 404 bất thường, thời gian xuất hiện sau tạo, DB query/s, lỗi 5xx, p95/p99, invalidation sau commit và các ca race/replica lag.

## 13. Checklist trước khi triển khai

~~~text
Endpoint và nguồn dữ liệu chuẩn:
Ý nghĩa chính xác của "không tìm thấy" theo tenant/quyền:
Nguồn đọc primary/replica/index; có thể trễ cập nhật?
Hợp đồng kết quả nguồn: FOUND / CONFIRMED_NOT_FOUND / UNAVAILABLE:
Đường xử lý cache hit dương / hit âm / miss / lỗi cache:
Lỗi nguồn nào retry? Timeout và giới hạn tổng:
Có negative caching không? Vì sao?
Sentinel được encode thế nào để không nhầm cache miss/null?
TTL negative và tuổi stale tối đa được nghiệp vụ chấp nhận:
Key có tenant/locale/phạm vi quyền/version phù hợp?
Create/delete/change authorization invalidate entry nào?
Race giữa miss loader và writer được xử lý ra sao?
Có Caffeine L1 + Redis L2? Cách invalidation đồng bộ?
Cache outage có bypass DB không? Backpressure/bulkhead?
Có stale-if-error cho positive data không? Đường nào cấm?
Metrics: negative hit, source timeout, 404 giả, DB QPS, p95/p99:
Test: lỗi nguồn -> phục hồi, create -> read, replica lag, concurrency:
~~~

**Ghi nhớ:** Cache miss yêu cầu **đọc nguồn để biết dữ liệu**, confirmed not found cho phép **trả 404 và có thể negative-cache**, còn timeout/unavailable chỉ cho biết **không thể xác minh trạng thái nguồn**. Một cache đúng phải bảo toàn sự khác biệt ấy khi serializing value, chọn TTL, xử lý ngoại lệ, invalidation và triển khai phân tán. Mục tiêu của DATA_CACHING là giảm độ trễ và tải nguồn **trong khi vẫn trả câu trả lời đúng**.
