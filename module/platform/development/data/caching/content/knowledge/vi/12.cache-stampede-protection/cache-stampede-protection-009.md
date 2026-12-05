# Cache kết quả âm và lọc khóa không hợp lệ

> **Module:** DATA_CACHING · **Chương:** Chống dồn tải
>
> Cache thường giữ các kết quả **có dữ liệu** để giảm độ trễ và tải database. Tuy nhiên, một lượng lớn yêu cầu tìm các khóa **không tồn tại** cũng có thể làm nguồn bị quá tải: mỗi lần đọc cache đều miss và tiếp tục truy vấn nguồn. Hai kỹ thuật bổ sung là **negative caching** (cache kết quả âm đã được xác nhận) và **lọc khóa không hợp lệ** (input validation, kiểm tra miền khóa, đôi khi có Bloom filter). Bài học phân tích cách sử dụng chúng với Caffeine, Redis và Spring Cache, đồng thời bảo vệ tính đúng đắn, quyền truy cập, TTL, dung lượng và khả năng chịu tải.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **cache penetration**: nhiều request liên tục đi xuyên qua cache đến nguồn vì khóa không có dữ liệu, và phân biệt nó với cache stampede thông thường.
2. Phân biệt **khóa sai định dạng**, **khóa hợp lệ nhưng chưa tồn tại**, **không đủ quyền**, **đã xóa**, **nguồn lỗi** và **không thể xác định**.
3. Thiết kế negative cache có sentinel/kiểu kết quả rõ ràng, TTL ngắn, key đúng scope và invalidation khi đối tượng được tạo.
4. Tổ chức lọc đầu vào, kiểm tra miền giá trị, Bloom filter và giới hạn tải mà không tạo lỗi phủ định giả nguy hiểm.
5. Cài đặt mô hình bằng Java, Caffeine, Redis và Spring Cache; biết khi nào cần single-flight cho các miss đồng thời.
6. Đo tỷ lệ request không tồn tại, negative cache hit, source QPS, false positive/filter staleness, memory và độ trễ, rồi kiểm thử các tình huống lỗi.

## 2. Vì sao khóa không tồn tại lại gây quá tải?

Một API đọc sản phẩm theo ID với cache-aside thường làm:

~~~text
GET /products/982
    -> cache GET product:982
    -> hit: trả DTO
    -> miss: DB SELECT product WHERE id = 982
    -> nếu tồn tại: SET value vào cache với TTL
    -> nếu không tồn tại: trả 404
~~~

Nếu service **không cache kết quả không tồn tại**, yêu cầu đến `/products/999999999` sẽ luôn miss. Một bot có thể gửi hàng triệu ID giả; hoặc client có lỗi liên tục hỏi một ID không có. Mỗi request có thể tạo một truy vấn DB dù không có dữ liệu nào để cache.

~~~mermaid
sequenceDiagram
    participant U as 4 requests cùng ID không tồn tại
    participant C as Cache
    participant D as Database
    U->>C: GET product:9999
    C-->>U: Miss
    U->>D: SELECT id=9999
    D-->>U: Không tìm thấy
    U->>C: GET product:9999
    C-->>U: Miss
    U->>D: SELECT id=9999
    D-->>U: Không tìm thấy
    Note over D: Lặp lại truy vấn nguồn
~~~

Đây là hiện tượng thường gọi là **cache penetration**: truy vấn nhắm đến đối tượng không được cache vì không tồn tại, liên tục đi tới nguồn. Nó khác với:

| Hiện tượng | Nguyên nhân | Biện pháp phù hợp |
| --- | --- | --- |
| **Cache penetration** | Khóa không tồn tại/không thể cache dẫn tới miss lặp | Validate input, negative cache, Bloom filter phù hợp, rate limit |
| **Cache stampede / thundering herd** | Nhiều request cùng miss một key đang nạp hoặc vừa hết TTL | Single-flight, coalescing, TTL jitter, refresh/giới hạn nạp |
| **Cache cold start** | Cache vừa restart, đa số key chưa có | Warmup chọn lọc, giới hạn source concurrency và fallback |
| **Capacity churn** | Working set vượt RAM, key hữu ích bị eviction trước TTL | Sizing, admission/eviction policy, giảm payload/cardinality |
| **Invalidation burst** | Nhiều key bị xóa sau thay đổi nguồn | Coalescing, invalidation scope, warmup, nguồn đủ năng lực |

Negative cache **không giải quyết toàn bộ** cache penetration: nếu bot luôn tạo ID mới khác nhau, mỗi ID chỉ được tra một lần thì negative cache ít hit mà vẫn chiếm bộ nhớ. Khi đó kiểm tra định dạng/miền khóa, giới hạn tốc độ, quota và bảo vệ DB là quan trọng hơn.

### Bài toán số học

Giả sử nguồn nhận 2.000 lookup/giây, trong đó 1.200 lookup là yêu cầu lặp tới **cùng một nhóm ID không tồn tại**, 800 lookup là dữ liệu thực.

Nếu cache kết quả âm có hit rate 95% trong nhóm ID không tồn tại, số lần phải hỏi nguồn của nhóm đó có thể giảm xấp xỉ:

~~~text
Trước: 1.200 lookups/giây đến nguồn
Sau:   1.200 × (1 - 0,95) = 60 lookups/giây đến nguồn
Giảm:  1.140 lookups/giây của nhóm không tồn tại
~~~

Đây là ví dụ **giả định**, chưa tính concurrent miss, invalidation, TTL, lỗi và key mới. Nếu 1.200 yêu cầu nhắm tới **1.200 key không trùng**, hit rate negative cache có thể gần 0%; không được coi 95% là một đặc tính tự nhiên của kỹ thuật.

## 3. Phân loại yêu cầu trước khi quyết định cache

Các trạng thái sau dễ bị trộn thành “không có dữ liệu”, nhưng phải xử lý khác nhau:

| Trạng thái | Ví dụ | Hành vi đúng |
| --- | --- | --- |
| **Sai cú pháp** | `productId=abc` khi API yêu cầu số nguyên dương | Trả 400/422 theo hợp đồng; **không gọi DB** và không tạo negative cache theo chuỗi tùy ý |
| **Ngoài miền hợp lệ** | ID âm, ID quá giới hạn, page size vượt tối đa | Từ chối ở validation, không nạp nguồn |
| **Hợp lệ nhưng chưa tồn tại** | ID 982 được phép tra cứu, DB xác nhận không có hàng | Có thể cache **NotFound** với TTL ngắn và scope đúng |
| **Đã xóa** | ID từng tồn tại nhưng đã delete | Có thể biểu diễn 404/410 theo hợp đồng; invalidation bản dương và negative cache khi phù hợp |
| **Không có quyền truy cập** | Tenant A yêu cầu dữ liệu tenant B | Trả 403 hoặc 404 được làm mờ theo chính sách bảo mật; **không dùng NotFound chung làm bằng chứng** |
| **Nguồn timeout/500/503** | DB hoặc upstream không phản hồi | Lỗi tạm thời; không cache là “không tồn tại” |
| **Nguồn chưa nhất quán** | Read replica chưa thấy đối tượng vừa tạo | Trạng thái chưa đủ chắc chắn; không mở negative TTL dài từ kết quả replica trễ |
| **Giới hạn tốc độ** | Caller vượt quota | Trả 429/biện pháp hạn chế; không cache phản hồi như thiếu tài nguyên |

**Quy tắc:** Negative cache chỉ nên lưu một trạng thái âm **được xác nhận có thẩm quyền trong phạm vi request** và có thời hạn sử dụng rõ ràng. Đừng thay `null`, lỗi 500, sai quyền và không tồn tại bằng cùng một sentinel không có kiểu.

### Từ “không tồn tại” đến “không nhìn thấy”

Một API bảo mật có thể cố ý trả 404 cho người không có quyền để tránh tiết lộ sự tồn tại của đối tượng. Điều đó **không cho phép** lưu kết quả ấy trong key chỉ theo `productId` dùng chung: một người có quyền truy cập sau đó có thể bị chặn vì negative cache của người khác.

Kiểm tra quyền phải có hiệu lực trên mỗi request, hoặc key negative cache phải chứa **đầy đủ ngữ cảnh quyền đáng tin** nếu nghiệp vụ có lý do cache quyết định này. Đối với thông tin nhạy cảm/quyền có thể bị thu hồi, thường an toàn hơn khi **không cache phản hồi 403 theo cách dùng chung**.

## 4. Luồng xử lý: lọc trước, tra cache sau

~~~mermaid
flowchart TD
    A["Request với tham số đầu vào"] --> B{"Cú pháp và miền giá trị hợp lệ?"}
    B -->|Không| C["400/422; không truy vấn nguồn"]
    B -->|Có| D["Xác thực, phân quyền, chuẩn hóa key"]
    D --> E{"Có được phép tra dữ liệu này?"}
    E -->|Không| F["Deny theo chính sách bảo mật"]
    E -->|Có| G["GET cache: Found / NotFound"]
    G --> H{"Kết quả cache hợp lệ?"}
    H -->|Found| I["Trả giá trị trong quyền và freshness policy"]
    H -->|NotFound| J["Trả trạng thái âm đã xác nhận, chưa hết TTL"]
    H -->|Miss| K["Giới hạn source load + single-flight theo key"]
    K --> L["Đọc nguồn có timeout"]
    L --> M{"Kết quả nguồn?"}
    M -->|Found| N["Cache Found; trả value"]
    M -->|NotFound xác nhận| O["Cache NotFound TTL ngắn; trả 404"]
    M -->|Lỗi/không chắc chắn| P["Trả lỗi hoặc fallback đúng hợp đồng; không negative-cache"]
~~~

Đây là sơ đồ khái niệm. **Validation** phải đến trước thao tác tạo key vô hạn hoặc lookup DB; xác thực/quyền phải được kiểm tra trước khi trả dữ liệu hoặc khi dùng cache. Thứ tự chi tiết giữa kiểm tra quyền và các bộ lọc phụ thuộc API nhưng **không được tạo oracle tiết lộ ID tồn tại**.

Các đường quan trọng cần ghi metric riêng: `invalid_request`, `negative_cache_hit`, `negative_cache_miss`, `authoritative_not_found`, `source_error` và `source_read`. Chỉ nhìn cache hit rate chung không giải thích được liệu hệ thống đang loại bỏ request xấu đúng cách.

## 5. Lọc khóa không hợp lệ trước khi chạm tới cache

Một bộ lọc tốt giúp từ chối những yêu cầu **không bao giờ có thể tương ứng với tài nguyên hợp lệ**, tránh tạo cache key vô nghĩa và tránh làm nguồn phải kiểm tra dữ liệu không cần thiết.

### 5.1. Validate kiểu, miền và kích thước tham số

Ví dụ API có ID sản phẩm là số nguyên dương tối đa 18 chữ số; tenant được lấy từ token đã xác thực, locale thuộc danh sách hỗ trợ:

~~~text
GET /products/abc              -> ID sai định dạng; 400
GET /products/-12              -> ID âm; 400
GET /products/99999999999999999999999999999 -> quá giới hạn; 400
GET /products/982?locale=vi    -> tham số hợp lệ, tiếp tục
GET /products/982?locale=xx-unknown -> locale không hỗ trợ; 400/422
~~~

Cần xác định những trường hợp này dựa trên **hợp đồng API thật**, không tùy tiện từ chối một ID lớn nếu nguồn dữ liệu vẫn cho phép nó. Một ID hợp lệ về định dạng nhưng chưa được cấp phát **không phải khóa sai định dạng**: chỉ khi nguồn hoặc chỉ mục có thẩm quyền xác nhận mới có thể kết luận không tồn tại.

### 5.2. Chuẩn hóa trước khi tạo cache key

Các chuỗi tương đương về mặt truy vấn nên tạo cùng một key (khi hợp đồng cho phép). Ví dụ `locale=vi` và `locale=vi-VN` **không tự động tương đương** nếu nội dung bản địa hóa khác nhau; hãy chuẩn hóa theo ngữ nghĩa thực tế.

~~~text
product-card:v3:tenant:42:id:982:locale:vi:currency:VND
negative:v3:tenant:42:id:982:locale:vi:currency:VND
~~~

Với một lookup chỉ phụ thuộc tenant và ID, key negative có thể đơn giản hơn; với lookup theo quyền, locale, trạng thái publish hoặc version, phải đưa những chiều **thật sự thay đổi kết quả tồn tại** vào key hoặc tránh cache trạng thái âm dùng chung.

Hạn chế các trường có cardinality không giới hạn như request ID, trace ID, timestamp hiện tại hoặc token nguyên văn trong key. Nếu mỗi request tạo key mới, negative cache không giúp giảm source QPS, còn gây áp lực RAM, eviction và log/metric cardinality.

### 5.3. Lọc bằng thông tin danh tính đã được xác thực

Nếu tenant trong URL có thể tùy ý, không được lấy nó làm bằng chứng rằng người gọi có quyền. Phải xác thực principal, xác định tenant được phép và kiểm tra quyền tại đường đọc. Với dữ liệu đa tenant, cache value và negative sentinel đều cần tránh dùng chung sai phạm vi.

Đối với endpoint dễ bị dò ID, validation phải có giới hạn kích thước/độ sâu của đường dẫn, giới hạn số ID trong batch, giới hạn số tổ hợp filter, rate limit theo client và giám sát các mẫu truy vấn bất thường. Không trả thông điệp hoặc độ trễ khác nhau một cách vô ý khiến người gọi suy ra dữ liệu nhạy cảm có tồn tại không.

## 6. Thiết kế negative cache: sentinel, TTL và lúc làm mất hiệu lực

### 6.1. Lưu rõ trạng thái chứ không trộn với null

Một entry âm nên có nghĩa chính xác:

~~~text
CacheLookupResult =
    Found(value, sourceRevision, fetchedAt)
  | NotFound(checkedAt, scope)
~~~

Nhờ phân biệt kiểu, ứng dụng biết `NotFound` là **nguồn đã xác nhận không có**, chứ không phải “cache GET trả null”. Một `null` từ Redis `GET` có thể chỉ nghĩa key cache chưa tồn tại; nó **không phải kết quả truy vấn DB không có tài nguyên**.

Nên có quy tắc cho:

- **Positive TTL:** theo ngân sách độ mới của giá trị thật, ví dụ 3 phút đối với mô tả ít đổi.
- **Negative TTL:** thường ngắn hơn positive TTL, ví dụ 10–30 giây, vì một ID chưa tồn tại có thể sớm được tạo. Mức thời gian này là **ví dụ**, không phải công thức mặc định.
- **Invalidation:** sau khi tạo đối tượng, chuyển trạng thái publish hoặc thay đổi phạm vi quyền, phải loại bỏ hoặc làm lỗi thời negative entry liên quan theo mức nhất quán yêu cầu.
- **Dung lượng:** cả positive lẫn negative đều tiêu thụ bộ nhớ, metadata và Redis commands. Phải có giới hạn số entry/bytes, không chỉ TTL.
- **Nguồn lỗi:** exception/timeout được trả như lỗi, không lưu thành NotFound; 403 không được gộp thành một negative entry dùng chung.

### 6.2. Tại sao TTL âm quá dài có thể gây lỗi?

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Negative cache
    participant D as Primary database
    R->>C: GET product:982
    C-->>R: Miss
    R->>D: SELECT id=982
    D-->>R: NotFound
    R->>C: SET NOT_FOUND, TTL 300s
    Note over D: Product 982 được CREATE và COMMIT
    R->>C: GET product:982
    C-->>R: NOT_FOUND (vẫn còn hạn)
    Note over R: Trả 404 dù đối tượng đã tồn tại
~~~

Trong ví dụ, âm tính cũ **che giấu đối tượng vừa tạo**. Nếu nghiệp vụ cho phép trạng thái “không tìm thấy” cũ tối đa 10 giây, cache NotFound 300 giây không phù hợp ngay cả khi nó làm hit rate tăng.

Không được tính TTL âm từ lúc bot gửi request rồi cho rằng bảo đảm độ mới chắc chắn đạt. Nếu nguồn là replica lag, lần kiểm tra NotFound đã **không phải sự thật hiện hành** tại primary; TTL âm sẽ kéo dài sai lệch. Đối với đường cần read-after-create hoặc read-your-writes, có thể phải đọc primary, dùng version/commit token hoặc bypass negative cache.

### 6.3. Bản âm cũng cần invalidation sau CREATE

Ở luồng cache-aside:

~~~text
CREATE product 982 ở DB -> COMMIT
    -> invalidate negative:tenant:42:id:982
    -> (nếu có) invalidate các projection/query liên quan
~~~

Nếu quá trình phát invalidation lỗi sau DB commit, có thể dùng **TTL âm ngắn** làm giới hạn suy giảm, hoặc một outbox event được commit cùng giao dịch nguồn để phục hồi ý định xử lý. Nhưng ngay cả `DEL` sau commit cũng có race: một reader đã SELECT NotFound trước khi CREATE có thể ghi NotFound **sau** lần xóa. Muốn ngăn hoàn toàn cần version/fence hoặc cơ chế phối hợp đọc-ghi phù hợp.

Nếu API có thể trả NotFound từ nhiều nguồn như DB primary, read replica, search index, hãy định nghĩa **nguồn nào được phép xác nhận sự vắng mặt**. Một search index chưa hoàn tất indexing không nên được xem là bằng chứng bất biến rằng entity không tồn tại.

### 6.4. Không dùng negative caching làm cơ sở phân quyền

Một trạng thái “không thấy đơn hàng” có thể có nghĩa không tồn tại, không thuộc tenant hoặc người gọi không có quyền. **Đừng ghi NotFound chung cho mọi người** vì một người không có quyền vừa tìm sai có thể khiến người có quyền nhìn thấy 404. Ngược lại, một cached Found dùng sai scope có thể làm lộ dữ liệu.

Áp dụng kiểm tra ủy quyền trước khi trả value hoặc trạng thái âm có thể tiết lộ điều nhạy cảm. Tùy threat model, có thể không cache kết quả âm của các tài nguyên bảo vệ hoặc cache theo scope đã được chứng minh an toàn.

## 7. Ví dụ Java/Caffeine: phân biệt Found và Missing

Một cách tránh phụ thuộc vào semantics cache null là tạo một kiểu kết quả rõ ràng:

~~~java
// LookupResult.java (Java 17+)
public sealed interface LookupResult
        permits LookupResult.Found, LookupResult.Missing {

    record Found(ProductCard value) implements LookupResult {}
    record Missing() implements LookupResult {}
}
~~~

Ví dụ sử dụng Caffeine `LoadingCache` để gộp nạp **cùng key trong một JVM**, với TTL ngắn áp dụng cho cả hai trạng thái ở ví dụ:

~~~java
// CatalogLookup.java - minh họa
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.Optional;

public final class CatalogLookup {
    public record Key(long tenantId, long productId) {}

    private final ProductRepository repository;
    private final LoadingCache<Key, LookupResult> cache;

    public CatalogLookup(ProductRepository repository) {
        this.repository = repository;
        this.cache = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(15))
                .recordStats()
                .build(key -> loadFromPrimary(key));
    }

    private LookupResult loadFromPrimary(Key key) {
        // Repository: Optional.empty chỉ khi nguồn xác nhận thật sự NotFound.
        Optional<ProductCard> found = repository.findFromPrimary(
                key.tenantId(), key.productId());
        return found.<LookupResult>map(LookupResult.Found::new)
                .orElseGet(LookupResult.Missing::new);
    }

    public LookupResult read(long tenantId, long productId) {
        if (tenantId <= 0 || productId <= 0) {
            throw new IllegalArgumentException("Invalid identifier");
        }
        // Ở production, tenant phải lấy từ ngữ cảnh đã xác thực;
        // quyền truy cập vẫn phải kiểm tra trên mọi lượt đọc.
        return cache.get(new Key(tenantId, productId));
    }

    public void invalidateAfterCommit(long tenantId, long productId) {
        cache.invalidate(new Key(tenantId, productId));
    }
}
~~~

Mã minh họa cần DTO `ProductCard`, repository thật và dependency Caffeine. `ProductRepository.findFromPrimary` phải phân biệt **NotFound xác nhận** với lỗi nguồn bằng cách ném exception hoặc trả result kiểu khác; không được bắt mọi exception rồi đổi thành `Optional.empty()`. `LoadingCache.get` giúp phối hợp nạp cùng key trong phạm vi instance, nhưng khi có nhiều JVM, các loader vẫn có thể đồng thời gọi nguồn.

**Giới hạn cố ý của ví dụ:** positive và negative đang cùng TTL 15 giây để minh họa sentinel đơn giản. Trong hệ thống thật, positive thường có TTL khác; có thể dùng chính sách expiry theo kết quả, hai cache riêng hoặc wrapper quản lý TTL từng loại. Phải kiểm tra khả năng của provider, tránh một default TTL dài làm giữ Missing quá lâu.

Nếu repository trả result mutable chứa thông tin cá nhân, không được chia cùng instance cho scope khác nhau. Khi một đối tượng được tạo, xử lý invalidation trên **mọi instance Caffeine** hoặc dùng cơ chế version/TTL tương ứng; phương thức `invalidateAfterCommit` ở ví dụ chỉ xóa trong JVM đó.

## 8. Redis: lưu sentinel âm một cách rõ ràng

Trong Redis, `GET` một key chưa tồn tại trả nil/null ở phía client. **Nil của Redis không đồng nghĩa NotFound ở nguồn**. Muốn cache kết quả âm, phải lưu một value có ngữ nghĩa riêng:

~~~redis
# Ví dụ sentinel có TTL 15 giây cho một lookup hợp lệ, đã xác nhận.
SET negative:product:v3:tenant:42:id:982 "NOT_FOUND:v1" EX 15

# Lượt sau kiểm tra sentinel:
GET negative:product:v3:tenant:42:id:982

# Khi CREATE thành công ở DB:
DEL negative:product:v3:tenant:42:id:982
~~~

Đây chỉ là ví dụ tương tác. Mã thật cần kiểm tra quyền, xác định trạng thái nguồn chính xác và quản lý key theo schema version. Nếu value là JSON, dùng trường kiểu `{"kind":"NOT_FOUND","schemaVersion":1}` và serializer an toàn; không coi chuỗi rỗng, lỗi decode hay Redis nil là trạng thái NotFound.

### 8.1. Ghi TTL trong cùng lệnh SET

~~~redis
SET negative:product:v3:tenant:42:id:982 "NOT_FOUND:v1" EX 15
TTL negative:product:v3:tenant:42:id:982
~~~

`EX 15` bảo đảm đặt expiration cùng thao tác ghi của Redis, tránh khoảng lỗi giữa `SET` rồi `EXPIRE` khiến sentinel vô tình không có TTL. Trong Redis, `SET` mới không kèm expiration thông thường có thể xóa TTL cũ; dùng `KEEPTTL` chỉ khi hợp đồng thực sự yêu cầu giữ hạn trước đó.

Nếu dữ liệu có phiên bản và writer đồng thời, cách `SET` mù quáng vẫn có thể đưa NotFound cũ quay lại sau khi writer đã tạo đối tượng và `DEL` sentinel. Với SLA độ mới nghiêm ngặt, cần thêm revision fence/epoch hoặc current-version check đáng tin.

### 8.2. Cấu trúc hai namespace và thứ tự tra cứu

Có thể dùng hai key:

~~~text
positive:product:v3:tenant:42:id:982 -> serialized ProductCard
negative:product:v3:tenant:42:id:982 -> NOT_FOUND:v1
~~~

Ưu điểm: TTL dương/âm riêng và metrics trực quan. Đổi lại cần xử lý **tính nhất quán hai key**: nếu cả positive và negative cùng tồn tại do race, không được trả tùy tiện theo thứ tự GET. Một thiết kế tốt cần quy định nguồn nào có ưu tiên, version guard và thứ tự invalidation/refresh; không mặc định việc gọi DEL hai lần là một transaction với DB.

Một lựa chọn khác là lưu **một envelope typed** trong cùng key, ví dụ:

~~~json
{
  "kind": "NOT_FOUND",
  "schemaVersion": 1,
  "checkedAt": "2026-12-05T02:00:00Z"
}
~~~

Envelope tránh xung đột giữa hai key cho cùng danh tính nhưng có thể khó dùng TTL khác nhau nếu provider cấu hình TTL theo cache name. Cân nhắc schema, serialization, memory overhead và số lượng entry, thay vì coi sentinel là dữ liệu “miễn phí”.

### 8.3. Redis hết bộ nhớ hoặc không sẵn sàng

Redis `maxmemory-policy` có thể evict sentinel **trước TTL**; khi đó request tiếp theo lại phải hỏi nguồn. Với `noeviction`, thao tác ghi cần thêm bộ nhớ có thể thất bại. Negative cache là **tối ưu hóa**: không được giả định mọi `SET` sẽ thành công hay mọi sentinel giữ đủ thời gian.

Khi Redis outage, tất cả request sai khóa có thể xuyên thẳng tới DB nếu không có validation và giới hạn tải. Vì vậy phải có rate limiter, bulkhead/source concurrency limit và lỗi/fallback có chủ đích; không cho một Redis cache mất kết nối đánh sập nguồn dữ liệu.

### 8.4. TTL ngắn không đủ nếu key giả không giới hạn

Giả sử kẻ gửi 50.000 ID khác nhau mỗi giây, negative TTL 15 giây. Nếu mọi ID giả đều được cache, ở trạng thái ổn định có thể có khoảng:

~~~text
50.000 unique IDs/giây × 15 giây = 750.000 negative entries
~~~

Số này chỉ là ước lượng với mỗi ID được tạo một lần và chưa tính eviction, overhead hay retry. Trong thực tế, số key và bộ nhớ còn chịu ảnh hưởng metadata Redis, key length và admission policy. Một cache âm bị spam có thể **đẩy các positive hot key ra khỏi RAM**, làm hit rate dương giảm và tăng tải nguồn.

Giải pháp là **không cache vô điều kiện mọi khóa lạ**: validate format, giới hạn cardinality/rate theo tenant, cân nhắc chỉ nhận vào negative cache những pattern có khả năng lặp lại, cấu hình capacity phù hợp và đo khả năng tái sử dụng. Với ID hoàn toàn tùy ý của attacker, ngay cả việc cache âm ngắn cũng cần được cân nhắc theo threat model.

## 9. Spring Cache: biểu diễn NotFound bằng kiểu kết quả

Spring Cache có `@Cacheable` để tra/nạp kết quả theo cache name. Một lỗi phổ biến là trả `Optional.empty()` hoặc `null` rồi tưởng rằng mọi provider đều lưu “không tồn tại” giống nhau. Cơ chế unwrap Optional, cách provider xử lý `null` và chính sách `disableCachingNullValues` khác nhau, nên hãy biểu diễn trạng thái âm có kiểu rõ.

~~~java
// ProductLookupService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductLookupService {
    private final ProductRepository repository;

    public ProductLookupService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogLookupResults",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public LookupResult find(long tenantId, long productId) {
        // Caller phải xác thực tenant/quyền trước khi vào method.
        if (tenantId <= 0 || productId <= 0) {
            throw new IllegalArgumentException("Invalid identifier");
        }

        return repository.findFromPrimary(tenantId, productId)
                .<LookupResult>map(LookupResult.Found::new)
                .orElseGet(LookupResult.Missing::new);
    }
}
~~~

`LookupResult` là kiểu sealed interface ở phần Java trước. Mã trên giả định repository ném exception khi nguồn lỗi, chỉ trả Optional.empty khi nguồn xác nhận NotFound. Với proxy-based caching, gọi method này thông qua Spring proxy; self-invocation từ cùng bean thường bỏ qua advice.

### 9.1. Cấu hình TTL ngắn cho cả lookup result

Ví dụ cấu hình RedisCacheManager:

~~~java
// LookupCacheConfig.java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
@EnableCaching
public class LookupCacheConfig {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration lookup =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(15))
                        .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
                .withInitialCacheConfigurations(
                        Map.of("catalogLookupResults", lookup))
                .build();
    }
}
~~~

Trong ví dụ, positive và negative đều có TTL 15 giây. **Đây là giới hạn minh họa, không phải cấu hình khuyến nghị chung.** Spring Redis Cache cần serializer value/key tương thích với `LookupResult`/DTO, key namespace an toàn, schema version và cấu hình bảo mật kết nối. Kiểu sealed polymorphic có thể đòi hỏi cấu hình serializer cụ thể; **không bật giải mã kiểu đa hình không giới hạn từ input không tin cậy**.

Nếu muốn positive 5 phút, negative 15 giây, có thể:

- Sử dụng **hai cache names** với TTL riêng và viết luồng tra cứu/gán kết quả bằng service/cache API tường minh.
- Dùng provider có chính sách expiry dựa trên value/kết quả khi hỗ trợ và được kiểm chứng.
- Dùng envelope/metadata cùng hard expiry trong value và bảo đảm đường GET kiểm tra hiệu lực trước khi trả, tránh tồn tại lâu ở Redis do cấu hình TTL sai.

Không nên trông đợi `@Cacheable` tự phân loại positive/negative thành hai TTL khác nhau chỉ dựa vào kiểu return. Khi cần logic đặc biệt, tách service hoặc dùng `CacheManager` trực tiếp sẽ dễ kiểm soát hơn.

### 9.2. Gộp cache miss với sync=true không mặc định là khóa phân tán

`@Cacheable(sync=true)` yêu cầu cache provider hỗ trợ phối hợp cùng key, có thể giúp giảm duplicate loads **trong phạm vi provider hỗ trợ**. Với Caffeine trong JVM, việc nạp cùng key có thể được coalescing. Với RedisCacheManager, **không tự suy** nhiều pod sẽ chia sẻ một distributed lock: các pod có thể cùng miss rồi nạp DB.

Đối với lưu lượng hot key không tồn tại, dùng local single-flight hay `Cache.get(key, loader)` có thể tránh 100 lượt nguồn đồng thời ở một pod. Nếu cần điều phối toàn cụm, phải thiết kế/đánh giá riêng Redis lease, thời hạn, ownership token, stale write và fallback khi Redis lỗi.

## 10. Bloom filter: giảm lượt truy vấn đến các ID chắc chắn không có

Negative cache có tác dụng tốt khi **cùng một key không tồn tại được hỏi lặp lại**. Nhưng nếu lưu lượng gồm hàng triệu ID ngẫu nhiên chỉ xuất hiện một lần, một cơ chế lọc trước DB như **Bloom filter** có thể có ích khi tập ID hợp lệ có thể xây dựng và duy trì đáng tin.

Bloom filter là cấu trúc dữ liệu xác suất để trả lời “phần tử có thể thuộc tập không?”:

- Nếu một phần tử **không thuộc tập theo Bloom filter hoàn chỉnh và nhất quán**, có thể kết luận nó **không thuộc tập đã đưa vào filter**.
- Nếu Bloom filter nói **có thể thuộc tập**, phần tử **có thể tồn tại hoặc là false positive**; vẫn cần lookup cache/nguồn để xác nhận.
- Với thuật toán Bloom filter chuẩn, **không có false negative đối với các phần tử đã được thêm và được lưu đầy đủ**, nếu không có xóa sai/corruption và hashing nhất quán.
- Tuy nhiên, một filter **chưa cập nhật sau CREATE**, thiếu phần tử khi rebuild hoặc đang dùng phiên bản cũ có thể trả “không có” cho một ID **đã có ở DB**. Đây là **false negative ở cấp hệ thống** do đồng bộ, không mâu thuẫn tính chất lý thuyết của Bloom filter.

### Luồng dùng Bloom filter như prefilter

~~~mermaid
flowchart TD
    A["ID đúng định dạng; đã kiểm tra phạm vi quyền"] --> B{"Bloom filter đúng phiên bản, có thể tin?"}
    B -->|Không| C["Bỏ qua filter; tiếp tục cache/nguồn"]
    B -->|Có| D{"Filter trả gì?"}
    D -->|"Definitely absent"| E["Trả NotFound nếu hợp đồng cho phép"]
    D -->|"Possibly present"| F["Tra positive/negative cache"]
    F --> G{"Cache hit hợp lệ?"}
    G -->|Có| H["Trả typed result"]
    G -->|Không| I["Tra nguồn; có thể coalescing"]
    I --> J["Cập nhật cache theo kết quả có thẩm quyền"]
    C --> F
~~~

**Cảnh báo:** Nhánh “Definitely absent → NotFound” chỉ an toàn khi tập filter đại diện cho toàn bộ tập đối tượng mà caller được phép tra, filter đã được đồng bộ theo nguồn và không bỏ sót bản mới. Nếu không chứng minh các điều kiện đó, hãy coi Bloom filter là **optimization hint**, không là nguồn chân lý.

### 10.1. Bloom filter không thay thế việc kiểm tra quyền

Không cho caller chưa xác thực gửi ID rồi nhận thông báo khác nhau theo kết quả Bloom filter nếu điều này tiết lộ sự tồn tại của tài nguyên. Bloom filter có thể được xây riêng theo tenant hoặc namespace, nhưng vẫn phải kiểm soát quyền đọc và khóa trên mỗi request; một filter theo tenant cũng không chứng minh người dùng có quyền với mọi đối tượng của tenant.

Không cho Bloom filter tạo ra **false negative nghiệp vụ** trong hoạt động cần read-after-create hoặc vừa phục hồi dữ liệu. Với yêu cầu chặt, route đến primary hoặc kiểm tra revision/tombstone phù hợp thay vì từ chối dựa trên filter cũ.

### 10.2. Độ lớn và false-positive rate là trade-off

Bloom filter dùng một mảng bit và nhiều hàm hash để biểu diễn tập ID. Với số phần tử dự kiến `n`, số bit `m`, số hash `k`, tỷ lệ false positive gần đúng theo mô hình lý tưởng:

\[
p \approx (1-e^{-kn/m})^k
\]

Số hash gần tối ưu:

\[
k \approx \frac{m}{n}\ln 2
\]

Ví dụ với **1 triệu ID** và mục tiêu false positive lý thuyết khoảng **1%**, kích thước bit array gần **9,6 triệu bit**, tương đương khoảng **1,2 MB theo đơn vị thập phân** (chưa gồm metadata, replication, implementation overhead), với khoảng **7 hàm hash**. Đây là ví dụ tính lý thuyết, không phải số đo Redis RAM hay cam kết false-positive của hệ thống thực.

Nếu tiếp tục thêm ID vượt xa `n` dự kiến mà không mở rộng/rebuild, tỷ lệ false positive tăng. False positive không gây phủ định nhầm, nhưng làm nhiều request lọt qua filter rồi vẫn tra cache/DB. Chi phí duy trì/filter lookup, băng thông và CPU cũng phải được đo.

### 10.3. Deletion, cập nhật và rebuild

Bloom filter chuẩn **không hỗ trợ xóa an toàn từng phần tử** bằng cách đơn giản đặt các bit về 0, vì nhiều ID có thể chia sẻ bit. Xóa sai có thể làm ID khác bị phủ định giả. Một cấu trúc như counting Bloom filter có cơ chế xóa riêng nhưng phải xét độ chính xác đếm, concurrency và vận hành.

Với DB có CREATE/DELETE thường xuyên:

1. **CREATE:** đảm bảo ID mới được đưa vào filter **trước khi filter được dùng để phủ định**, hoặc dùng cơ chế versioned rebuild/overlay tạm thời phù hợp.
2. **DELETE:** filter còn trả “possibly present” cho ID đã xóa là **false positive chấp nhận được** về mặt lọc; nguồn/negative cache sẽ xác nhận vắng mặt.
3. **Rebuild:** xây bản filter mới từ snapshot có mốc phiên bản; theo dõi thay đổi xảy ra trong lúc xây để không bỏ sót ID tạo sau snapshot, rồi chuyển phiên bản một cách an toàn.
4. **Filter không đồng bộ/không xác thực được:** bỏ qua nhánh phủ định tuyệt đối và kiểm tra cache/nguồn theo chính sách, kết hợp rate limit.

Mức độ phức tạp này chỉ đáng khi traffic ID giả và chi phí DB lookup đủ lớn. Với danh sách ID nhỏ có thể lưu chính xác bằng cấu trúc set/bitset, một bộ lọc chính xác dễ kiểm soát hơn Bloom filter xác suất.

## 11. So sánh ba lớp phòng vệ với khóa không tồn tại

| Kỹ thuật | Dựa trên thông tin gì? | Phát hiện gì? | Không làm được |
| --- | --- | --- | --- |
| **Input validation** | Hợp đồng API: kiểu, miền, độ dài, bộ lọc | Tham số chắc chắn sai/không chấp nhận | Biết ID hợp lệ về cú pháp có tồn tại ở DB hay không |
| **Bộ lọc tập ID chính xác** | Set/bitset của tập ID đầy đủ và được đồng bộ | Thành viên thuộc một tập đã biết | Tự đúng nếu tập chậm cập nhật hoặc thiếu namespace |
| **Bloom filter** | Cấu trúc xác suất từ tập ID | Loại nhiều ID không thuộc tập đã đưa vào; “có thể có” vẫn cần xác minh | Bảo đảm tồn tại, xử lý CREATE trễ tự động, kiểm tra quyền |
| **Negative cache** | NotFound từng được nguồn xác nhận cho key/scope | Tránh truy vấn nguồn lặp lại với **cùng key âm** | Giúp nhiều khi toàn ID mới chỉ được hỏi một lần, tự làm mới khi CREATE |
| **Single-flight** | Các yêu cầu đang cùng nạp một key | Gộp miss đồng thời thành một loader trong phạm vi phối hợp | Chặn lượt tra cứu key khác nhau hoặc cache kết quả lâu dài |
| **Rate limit/quota/bulkhead** | Tốc độ và concurrency theo caller/source | Giới hạn nguồn không bị dội tải | Xác nhận tài nguyên tồn tại |

Các lớp này nên bổ sung nhau. Một hệ thống thường ưu tiên **validation và quyền**, sau đó **cache kết quả dương/âm theo ngữ nghĩa**, kết hợp **single-flight** cho hot keys và **rate limit/bulkhead** chống flood. Chỉ thêm Bloom filter khi có bằng chứng lượng truy vấn ID không tồn tại đủ lớn và tập ID có thể duy trì an toàn.

## 12. Tính nhất quán khi CREATE, DELETE và đọc đồng thời

### 12.1. CREATE có thể biến NotFound thành stale

Giả sử:

~~~text
t0   Reader A SELECT id=982 → NotFound
t1   Writer B INSERT id=982 → DB COMMIT
t2   Writer B DEL negative:982 → OK
t3   Reader A SET negative:982 = NotFound, TTL 30 giây
t4   Reader C GET negative:982 → NotFound dù đối tượng đã có
~~~

Ngay cả khi **invalidation sau commit** chạy thành công, reader A có thể ghi lại kết quả âm cũ sau `DEL`. Đây là một dạng **stale-write race**, tương tự trường hợp cache value dương bị loader cũ ghi ngược. Single-flight chỉ làm số reader A ít hơn, không tự ngăn A công bố bản cũ.

Tùy hợp đồng:

- Nếu ứng dụng chấp nhận 404 cũ tối đa 15 giây, negative TTL ngắn và giám sát có thể đủ **khi nguồn đọc cũng bảo đảm phù hợp**.
- Nếu sau CREATE, chính caller phải thấy object ngay (**read-your-writes**), cần bypass negative cache/đọc nguồn có thẩm quyền hoặc dùng revision token.
- Nếu phải tuyệt đối không trả 404 cũ sau commit cho mọi request, cần thiết kế **revision fence/epoch**, protocol kiểm tra current revision hoặc cơ chế nhất quán ở nguồn; chỉ `DEL` không đủ.
- Nếu có Bloom filter, CREATE phải cập nhật filter/overlay hoặc không cho nhánh “definitely absent” từ phiên bản cũ từ chối ID mới.

### 12.2. DELETE có thể biến Found thành stale

Ngược lại, nếu đối tượng đã bị xóa nhưng positive cache còn value, API có thể tiếp tục trả `Found`. Do đó invalidation phải áp dụng cho **cả positive và negative**, tùy trạng thái chuyển tiếp. TTL dương, event sau commit và key schema version cần được thiết kế độc lập với negative TTL.

Đối với trạng thái quyền/quy định bảo mật, không chấp nhận một bản dương còn TTL làm căn cứ tiếp tục cấp quyền đã bị thu hồi. Cần kiểm tra tại nguồn hoặc phiên bản quyền đáng tin trên đường quyết định.

### 12.3. Replica lag và indexing chậm

~~~text
10:00:00  DB primary COMMIT sản phẩm mới id=982
10:00:01  Read replica vẫn chưa có id=982
10:00:01  Lookup replica → NotFound
10:00:01  Redis SET NOT_FOUND TTL 60 giây
10:00:03  Replica bắt kịp và có id=982
~~~

Nếu loader coi NotFound của replica trễ là có thẩm quyền, negative cache kéo dài sự không nhất quán **thêm gần một phút sau khi replica đã theo kịp**. Đường read-after-create nên đọc primary hoặc sử dụng cơ chế kiểm tra mốc commit; còn đường hiển thị eventual có thể cho phép stale trong ngân sách rõ.

## 13. Chống cache stampede cả với kết quả âm

Hot key không tồn tại cũng có thể gây stampede: 500 request cùng hỏi một ID chưa được cache, tất cả nhận miss trước khi lượt đầu tiên kịp ghi sentinel. Vì vậy **negative caching** và **single-flight** bổ sung nhau.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant F as SingleFlight K
    participant D as Source
    participant C as Negative cache
    A->>C: GET K
    C-->>A: Miss
    B->>C: GET K
    C-->>B: Miss
    A->>F: Join K
    F-->>A: Leader
    B->>F: Join K
    F-->>B: Follower
    A->>D: SELECT K
    D-->>A: NotFound có thẩm quyền
    A->>C: SET NOT_FOUND TTL 15s
    A->>F: Complete K
    F-->>B: Cùng kết quả NotFound
    Note over A,B: Một lần đọc nguồn trong flight này
~~~

**Single-flight theo key** có phạm vi: Caffeine loading API thường điều phối trong một JVM; nhiều instance dùng Redis chung không mặc nhiên có một in-flight Future toàn cụm. Distributed lease giảm duplicate loaders trong một số trường hợp nhưng cần timeout, token-safe unlock, fencing và xử lý leader chết.

Nếu tất cả request hỏi **key khác nhau**, single-flight không gộp được; lúc đó dùng input validation, Bloom filter phù hợp, giới hạn key cardinality, per-tenant rate limit, concurrency cap và circuit breaker để bảo vệ nguồn.

Negative cache có thể expire đồng loạt nếu cả nhóm sentinel được ghi cùng thời điểm. **TTL jitter** có thể giảm đợt hết hạn cùng nhịp của *nhiều key*, nhưng không thay thế single-flight khi cùng key có nhiều follower.

## 14. Đo hiệu quả negative caching và lọc khóa

Mục tiêu không chỉ là tăng cache hit rate; cần chứng minh **giảm truy vấn nguồn cho các yêu cầu không thể có giá trị**, không đánh đổi bằng việc trả NotFound sai, khóa nhầm tài nguyên mới, tràn RAM hay lộ dữ liệu.

| Nhóm đo | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Input | Invalid format count, out-of-range count, rejected batch/filter count | Lượng tải được loại trước cache/DB |
| Quyền | Denied requests theo endpoint/loại quyền (không lộ ID) | Phân biệt deny bảo mật với NotFound nguồn |
| Cache | Positive hit, negative hit, positive miss, negative miss theo nhóm | Đánh giá khả năng tái sử dụng của từng loại kết quả |
| Nguồn | Authoritative NotFound rate, found rate, source reads, DB QPS/CPU/pool | Nguồn còn bị yêu cầu âm lặp lại bao nhiêu? |
| Lỗi | Timeout, 5xx, cache decode error, Redis failure, fallback | Tránh ngầm biến lỗi thành NotFound |
| Dung lượng | Negative entry count, TTL distribution, eviction, used bytes, key cardinality | Negative cache có đẩy positive hot key khỏi RAM không? |
| Tính đúng đắn | Stale NotFound after CREATE, false deny, negative invalidation lag | Negative cache có giấu đối tượng mới quá hạn không? |
| Bloom filter | Query count, definite-absent count, maybe-present count, measured false-positive, update lag, filter version | Filter có giá trị và đầy đủ/đồng bộ không? |
| Đồng thời | Duplicate source loads/key, follower wait, in-flight count, rate-limit rejects | Gộp miss và giới hạn tải có hiệu quả không? |
| Người dùng | p50/p95/p99 latency, 404 rate phân theo nguyên nhân, lỗi vượt SLA | Không cải thiện backend bằng cách gây lỗi UX |

### 14.1. Các tỷ lệ với mẫu số rõ ràng

~~~text
negative_reuse_ratio =
    negative_cache_hits /
    (negative_cache_hits + authoritative_not_found_loads)

fraction_rejected_before_source =
    requests_rejected_by_validation_or_safe_filter /
    all_lookup_requests

source_qps_reduction =
    1 - source_reads_after / source_reads_before
    # Chỉ so sánh với workload tương đương.
~~~

Đây là **chỉ số xấp xỉ**: một request có thể đi qua Caffeine L1, Redis L2, Bloom filter hoặc single-flight. Chỉ tính các mẫu số thuộc cùng nhóm và tránh đếm trùng. Một Bloom “definitely absent” chỉ được coi là từ chối an toàn khi filter thỏa điều kiện đầy đủ và cập nhật.

### 14.2. HTTP 404 rate không đủ để giải thích nguyên nhân

HTTP 404 có thể đến từ định tuyến sai, policy ẩn sự tồn tại của tài nguyên, nguồn xác nhận không có hoặc negative cache hit. Một đợt 404 tăng không tự chứng minh DB đã được bảo vệ hoặc API đang trả đúng.

Dashboard nên cho thấy số request bị từ chối trước nguồn, số source reads cho ID không tồn tại, tỷ lệ tái sử dụng key âm, RAM bị chiếm, các lần **nguồn đã có đối tượng nhưng API trả NotFound** (qua probe/trace có kiểm soát), và p99/DB QPS khi cache lạnh hoặc bị flood.

Nếu negative entry count tăng nhưng source QPS không giảm, rất có thể bot dùng **khóa không trùng** đang làm cache ô nhiễm. Khi đó giảm admission, giới hạn tốc độ hoặc lọc đầu vào có thể hữu ích hơn tăng TTL.

### 14.3. Bảo mật metrics và log

Không đưa toàn bộ ID, token, email, số điện thoại, query string nhạy cảm hoặc tenant ID có cardinality lớn vào nhãn metric. Ưu tiên cache name, loại outcome, endpoint và nhóm độ dài khóa; điều tra một ID cụ thể qua tracing có sampling và phân quyền. Sentinel âm không cần chứa dữ liệu cá nhân hay nguyên nhân bảo mật chi tiết.

## 15. Kiểm thử bảo vệ nguồn và tính đúng đắn

| Bài test | Cách tạo | Kỳ vọng |
| --- | --- | --- |
| Sai định dạng/quá dài | Gửi ký tự, số âm, chuỗi cực dài | Từ chối trước DB và không tạo key âm |
| NotFound có thẩm quyền | Lặp một ID hợp lệ không có ở primary | Lần đầu tải nguồn; sau đó hit sentinel trong TTL |
| Flood ID không trùng | Burst nhiều ID ngẫu nhiên | Có rate limit, giới hạn source QPS và negative entry |
| CREATE sau NotFound | Cache âm, COMMIT CREATE rồi GET | Không trả 404 cũ quá ngân sách độ mới |
| Concurrent CREATE/lookup | Reader SELECT NotFound; writer COMMIT + DEL; reader SET | Phát hiện và xử lý stale-write race |
| DELETE khi positive còn | Cache Found rồi DELETE | Không trả Found trái hợp đồng |
| Lỗi DB hoặc timeout | Tiêm lỗi vào repository | Không ghi NotFound cho lỗi tạm thời |
| Read replica lag | Primary đã CREATE, replica chưa có | Không negative-cache từ replica trái freshness SLO |
| Sai quyền hoặc tenant | Caller A deny, B được phép | Không dùng NotFound chung làm chặn B |
| 100 lượt cùng một key | Dùng barrier để giữ loader | Coalescing đúng và follower đều được giải phóng |
| Bloom false positive | Filter có thể chứa nhưng DB không có ID | Vẫn đọc nguồn, không coi Bloom là Found |
| Bloom cũ sau CREATE | Dùng filter chưa chứa ID vừa commit | Không trả phủ định giả; có fallback/đồng bộ |
| Eviction trước TTL | Ép Redis thiếu memory trong test | Miss nhưng không sai nghĩa, nguồn vẫn được bảo vệ |
| Event invalidation lỗi | Dừng consumer, CREATE rồi GET | TTL/retry giới hạn stale theo hợp đồng |
| Redis/Caffeine restart | Cache lạnh, tải tăng | Không retry storm hoặc cạn DB pool |

### Tái tạo race bằng barrier thay vì sleep

~~~text
Reader A: GET cache -> miss
Reader A: DB SELECT -> NotFound
            [đợi tại barrier trước khi SET]
Writer B: INSERT -> COMMIT ở DB
Writer B: DEL negative key -> OK
            [cho Reader A tiếp tục]
Reader A: SET NotFound với TTL
Reader C: GET -> quan sát kết quả
~~~

Nếu chỉ test các yêu cầu tuần tự, lỗi có thể không xuất hiện. Với hợp đồng không được trả NotFound sau commit, hệ thống phải ngăn reader C nhìn thấy bản phủ định cũ. Với hợp đồng stale hữu hạn, đo khoảng sai lệch ngay cả khi event/replica gặp lỗi.

Thử ba mẫu traffic độc lập: **ID âm lặp lại nhiều**, **ID âm không trùng** và **ID dương hot xen kẽ CREATE/DELETE**. So sánh baseline với validation, negative cache, single-flight và Bloom filter khi phù hợp. Đo QPS nguồn, p95/p99, false deny, bộ nhớ, eviction dương và thời gian hội tụ. Thử nghiệm trong môi trường kiểm soát, không flood dữ liệu khách hàng trên production.

## 16. Tình huống thực hành

### A. API bị quét ID ngẫu nhiên

Một bot gửi 30.000 ID khác nhau mỗi giây. Các ID đúng định dạng nhưng hầu như không tồn tại.

**Phân tích:** Negative cache ít có lợi vì các khóa không lặp và còn chiếm RAM. Cần quota/rate limit, giới hạn batch và concurrency. Nếu duy trì tập ID đáng tin, Bloom filter có thể loại nhiều lookup vô ích, nhưng không cho filter cũ từ chối đối tượng mới. Áp dụng bảo vệ ở gateway **và** tại service/nguồn, không thay thế kiểm tra quyền.

### B. Hàng nghìn request hỏi sản phẩm chưa publish

URL sản phẩm được chia sẻ trước thời điểm publish. Hàng nghìn request/giây cùng hỏi một key không có trong danh mục công khai.

**Phân tích:** Negative cache TTL ngắn và single-flight có thể giảm load rất tốt. Tuy nhiên “có trong DB nhưng chưa publish” phải được xử lý theo policy visibility, không tự coi là DB NotFound. Khi publish commit, invalidation negative entry và các projection liên quan; nếu cần thấy ngay, dùng revision/primary read phù hợp.

### C. Khóa sai định dạng được cache vô hạn

Developer lưu NotFound cho mọi chuỗi `/products/abc-<random>`. Bot tạo hàng triệu chuỗi; Redis evict các product card nóng.

**Phân tích:** Input sai định dạng phải được từ chối **trước** khi tạo cache key hay gọi DB. Giới hạn độ dài, miền tham số, cardinality, TTL và budget RAM; quan sát `evicted_keys`, key length, hit rate dương và source QPS.

### D. Đơn hàng vừa tạo nhưng GET vẫn trả 404

Client tạo đơn thành công rồi lập tức GET bằng ID; Redis giữ NotFound TTL 60 giây từ lượt tra trước CREATE.

**Phân tích:** Nếu API hứa read-your-writes thì đây là lỗi hợp đồng. Trả DTO vừa commit, route read tới primary/bypass negative cache theo operation token, hoặc dùng invalidation/version fence. Chỉ giảm TTL không bảo đảm tức thời trước race hoặc replica lag.

### E. Bloom filter được rebuild mỗi giờ

Filter được tạo từ snapshot DB lúc 10:00. Một sản phẩm được CREATE lúc 10:01 nhưng mọi request đến 11:00 bị nhánh “definitely absent” chặn.

**Phân tích:** Filter không hỏng cấu trúc nhưng thiếu phần tử mới. Không dùng nó như bằng chứng phủ định khi nguồn thay đổi liên tục mà thiếu đồng bộ. Cần update-on-create/overlay, versioned rebuild có delta hoặc fallback sang nguồn khi filter chưa đáng tin.

### F. Cache 403 thành NotFound theo userId

Một tài khoản không được phép tra ID 982 và nhận 404 theo policy ẩn tài nguyên. Service lưu NotFound theo `userId`. Người có quyền sau đó cũng bị trả 404.

**Phân tích:** Sai ngữ nghĩa và sai scope. Không cache phản hồi deny như NotFound dùng chung; tách quyết định quyền khỏi sự tồn tại, tránh ID enumeration và kiểm tra quyền của mọi caller.

## 17. Checklist triển khai

- [ ] Phân biệt **invalid input**, **authoritative NotFound**, **unauthorized**, **source error** và **replica chưa bắt kịp**.
- [ ] Validate kiểu, miền, độ dài, giới hạn batch/filter **trước khi tạo cache key hoặc gọi DB**.
- [ ] Authentication và authorization có hiệu lực trên mọi request; negative cache không gây lộ ID hoặc trả sai tenant.
- [ ] Cache value dùng `Found/NotFound` hoặc sentinel typed; không nhầm Redis nil với kết quả nguồn không tồn tại.
- [ ] Negative TTL được chọn theo mức chấp nhận **404 cũ sau CREATE**, không chỉ theo hit rate.
- [ ] Invalidate negative entry sau CREATE/publish và positive entry sau DELETE; đã xét race reader ghi NotFound sau invalidation.
- [ ] Read-after-create/read-your-writes không dùng negative value hoặc replica lag trái hợp đồng.
- [ ] Đã giới hạn số entry/bytes và admission; không lưu mọi key giả khi chúng không tái sử dụng.
- [ ] Nếu dùng Bloom filter, đã xác định tập được đại diện, false-positive rate, cập nhật CREATE và rebuild/version an toàn.
- [ ] Bloom filter không thay kiểm tra quyền và không phủ định đối tượng mới vì filter chậm đồng bộ.
- [ ] Có single-flight/coalescing cho miss đồng thời cùng key; hiểu phạm vi một JVM và toàn cụm.
- [ ] Có quota, rate limit, bulkhead và lỗi/fallback có kiểm soát khi Redis hoặc DB gặp sự cố.
- [ ] Metrics tách positive/negative hit, authoritative NotFound, invalid input, source QPS, RAM/eviction và stale NotFound.
- [ ] Đã kiểm thử DB 500, Bloom false positive, lost invalidation, hai tenant, concurrent CREATE và cold start.
- [ ] Có kế hoạch điều chỉnh TTL, capacity, policy và rollback nếu miss/lỗi hoặc stale vượt ngân sách.

**Ghi nhớ:** **Lọc khóa không hợp lệ** ngăn các yêu cầu chắc chắn sai tới nguồn; **negative caching** tránh lặp lại truy vấn đã được nguồn xác nhận không tồn tại; **Bloom filter** có thể loại nhiều ID ngoài tập nếu filter đầy đủ và đồng bộ đáng tin. Chúng phải hoạt động cùng kiểm tra quyền, TTL/invalidation, single-flight và giới hạn tải. Một hệ thống chống dồn tải tốt không chỉ làm giảm DB QPS mà còn **không biến lỗi nguồn, thiếu quyền hoặc đối tượng vừa tạo thành kết quả “không tồn tại” sai**.
