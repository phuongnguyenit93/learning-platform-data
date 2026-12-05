# Tách không gian khóa theo ứng dụng, môi trường và miền dữ liệu

## Mục tiêu học tập

Trong chương **Khóa và giá trị** của module **DATA_CACHING**, bài này giúp bạn:

- Giải thích **không gian khóa** (*key namespace*) và lý do phải phân biệt đúng ứng dụng, môi trường và miền dữ liệu.
- Xây dựng quy ước cache key ổn định, có phiên bản, không mơ hồ và không làm lộ thông tin nhạy cảm.
- Phân biệt **tách namespace bằng tên** với **cô lập hạ tầng và quyền truy cập**.
- Bổ sung các chiều nghiệp vụ (tenant, locale, region, currency, quyền, bộ lọc) khi chúng ảnh hưởng kết quả.
- Kết nối thiết kế key với TTL, eviction, invalidation, cache stampede, Caffeine, Redis và Spring Cache.
- Đặt tiêu chí kiểm chứng tính đúng đắn, độ mới, dung lượng và hiệu quả vận hành.

## 1. Không gian khóa là gì và vì sao cần tách?

Một cache lưu các cặp **key → value**. Nếu nhiều nguồn dữ liệu hoặc nhiều dịch vụ cùng sử dụng một kho cache, các key có thể va chạm nếu không định danh rõ phạm vi của chúng.

Xét key:

```text
product:123
```

Nó chưa cho biết dữ liệu thuộc dịch vụ **catalog** hay **pricing**; từ **production** hay **staging**; đại diện cho **thông tin sản phẩm**, **giá**, hay **tồn kho**; và value đang theo phiên bản dữ liệu nào. Khi hai tác vụ ghi cùng key, một bên có thể ghi đè bản sao của bên còn lại. Ngay cả khi không va chạm, một lệnh xóa quá rộng có thể làm mất nhiều dữ liệu không liên quan.

**Không gian khóa (namespace)** là cấu trúc định danh dùng để phân nhóm key theo phạm vi sở hữu và ý nghĩa. Trong hệ thống Redis, namespace thường được biểu diễn bằng tiền tố phân tách bằng dấu hai chấm:

```text
catalog:prod:product-detail:v3:tenant-42:sku-123:vi
```

Key này cho thấy:

- **Ứng dụng sở hữu:** `catalog`.
- **Môi trường:** `prod`.
- **Miền dữ liệu:** `product-detail`.
- **Phiên bản hợp đồng cache:** `v3`.
- **Phạm vi và identity:** `tenant-42`, `sku-123`, locale `vi`.

Giá trị của cache không phải nguồn dữ liệu có thẩm quyền. Namespace giúp cache dễ quản lý, giảm nhầm lẫn và hỗ trợ invalidation, nhưng **tiền tố key không tự đảm bảo tính đúng đắn, bảo mật hay cô lập tài nguyên**.

## 2. Ba chiều phân tách cốt lõi

| Chiều | Câu hỏi cần trả lời | Ví dụ | Rủi ro nếu thiếu |
| --- | --- | --- | --- |
| **Ứng dụng/dịch vụ** | Ai sở hữu, ghi và xóa cache? | `catalog`, `pricing`, `recommendation` | Trùng key, khác kiểu value, xóa nhầm dữ liệu dịch vụ khác |
| **Môi trường** | Dữ liệu thuộc deployment nào? | `dev`, `staging`, `prod` | Dữ liệu thử nghiệm xuất hiện ở production hoặc thao tác nhầm môi trường |
| **Miền dữ liệu** | Kết quả lưu là loại gì? | `product-detail`, `price-quote`, `availability` | Cùng ID nhưng value và chính sách độ mới khác nhau |

### 2.1. Phân tách theo ứng dụng và chủ sở hữu

Hai dịch vụ cùng dùng product ID `SKU-123` nhưng có hợp đồng dữ liệu khác nhau:

```text
catalog:prod:product-detail:v3:sku-SKU-123:locale-vi
pricing:prod:price-quote:v2:tenant-42:sku-SKU-123:VND
```

Nên gán **một chủ sở hữu** cho từng nhóm cache: ai được phép ghi, ai đọc, ai invalidation, và cách thay đổi value khi nâng phiên bản. Nếu dịch vụ khác cần đọc một cache do `catalog` sở hữu, phải thống nhất schema, TTL, quyền truy cập và vòng đời. Không nên coi key nội bộ của một dịch vụ là API công khai không có hợp đồng.

### 2.2. Phân tách theo môi trường

Ví dụ:

```text
catalog:dev:product-detail:v3:sku-SKU-123:locale-vi
catalog:staging:product-detail:v3:sku-SKU-123:locale-vi
catalog:prod:product-detail:v3:sku-SKU-123:locale-vi
```

Dù tên khác nhau, nếu staging và production dùng **chung một Redis instance**, chúng vẫn có thể tranh chấp bộ nhớ, CPU, kết nối, giới hạn eviction hoặc chịu ảnh hưởng của lệnh xóa toàn cục. Vì vậy, với production có yêu cầu quan trọng, nên **cô lập Redis instance/cluster, mạng và thông tin xác thực/quyền quản trị** theo mức rủi ro. Prefix môi trường là lớp phân biệt bổ sung.

Redis logical database (số DB) không tạo ra ranh giới bảo mật hoặc tài nguyên độc lập. Redis Cluster chỉ hỗ trợ logical database `0`. Không dựa vào việc dùng DB 0 và DB 1 như một giải pháp cô lập production.

`environment` nên lấy từ cấu hình triển khai tin cậy, không nhận trực tiếp từ tham số client.

### 2.3. Phân tách theo miền dữ liệu

Một entity có thể tạo ra nhiều loại value với vòng đời khác nhau:

```text
catalog:prod:product-detail:v3:sku-SKU-123:locale-vi
catalog:prod:category-tree:v1:locale-vi
pricing:prod:price-quote:v2:tenant-42:sku-SKU-123:VND
inventory:prod:availability:v1:warehouse-7:sku-SKU-123
```

Thông tin mô tả có thể ít thay đổi, trong khi giá khuyến mãi và tồn kho có yêu cầu độ mới khác hẳn. Tách theo **domain có nghĩa nghiệp vụ** giúp:

- Quy định TTL và chính sách làm mới riêng.
- Định nghĩa những sự kiện khiến các key cần bị invalidation.
- Thống kê hit ratio, miss ratio, số key, dung lượng và eviction theo nhóm.
- Thay đổi serialization/schema của một loại value mà ít ảnh hưởng loại khác.

Tên domain phải đủ cụ thể để người vận hành không phải suy đoán. `product` thường mơ hồ hơn `product-detail` hoặc `product-search-result`.

## 3. Quy ước cấu trúc key đề xuất

Một mẫu có thể áp dụng cho nhiều hệ thống:

```text
<application>:<environment>:<domain>:<version>:<scope>:<identity>[:<variant>...]
```

| Thành phần | Vai trò | Lưu ý |
| --- | --- | --- |
| `application` | Dịch vụ chủ sở hữu | Ổn định qua các request |
| `environment` | Dev/staging/prod | Cấu hình deploy tin cậy |
| `domain` | Loại kết quả được cache | Quy định TTL/invalidation theo miền |
| `version` | Phiên bản key/value cache | Đổi khi có thay đổi không tương thích |
| `scope` | Tenant, region hoặc quyền khi cần | Không gộp hai phạm vi có kết quả/ủy quyền khác nhau |
| `identity` | ID bản ghi hoặc truy vấn | Dạng chuẩn hóa, ổn định, không mơ hồ |
| `variant` | Locale, currency, sort, page... | Giữ mọi đầu vào làm thay đổi kết quả |

Mẫu chỉ là **quy ước gợi ý**, không bắt buộc mọi ứng dụng dùng đúng số trường. Nếu một trường không ảnh hưởng kết quả thì có thể bỏ; nếu kết quả phụ thuộc trường khác, phải bổ sung.

### 3.1. Phiên bản cache khác với phiên bản API

Trong `product-detail:v3`, `v3` nên được hiểu là **phiên bản hợp đồng cache**, không mặc định là phiên bản API công khai hay số release. Khi giá trị hoặc cách tạo identity thay đổi không tương thích, đổi version giúp tiến trình cũ và mới hoạt động song song mà không ghi đè value của nhau.

Không nên tăng version sau mọi deployment nếu schema/ý nghĩa vẫn tương thích, vì tạo thêm namespace mới khiến cache lạnh và tăng tải cơ sở dữ liệu khi làm ấm.

### 3.2. Chuẩn hóa các thành phần

**Cùng một yêu cầu logic phải tạo cùng một key.** Quy định rõ:

1. ID có phân biệt hoa/thường không; **không tự hạ chữ hoa** nếu hệ thống phân biệt `sku-A` và `sku-a`.
2. Dấu phân cách `:`, khoảng trắng, Unicode và ký tự đặc biệt được mã hóa ra sao; không nối input tự do khiến hai tổ hợp trường khác nhau có cùng key.
3. Thứ tự và giá trị mặc định của filter, sort và page: hai bộ tham số tương đương nên tạo cùng key.
4. Giới hạn chiều dài key và quy tắc xử lý ID quá dài hoặc trường truy vấn tự do.
5. Thông tin nào **không được xuất hiện dạng rõ** trong key: token, email, số điện thoại, bí mật, mã phiên đăng nhập.

Với payload đầu vào dài, có thể tạo hash từ **biểu diễn chuẩn hóa**. Tuy nhiên, hash không làm dữ liệu có miền giá trị dễ đoán trở nên bí mật; nếu cần bảo vệ định danh nhạy cảm, cân nhắc HMAC có khóa bí mật hoặc định danh nội bộ không nhạy cảm.

### 3.3. Đừng bỏ sót phạm vi tenant, locale và phân quyền

Một API báo giá như:

```http
GET /price?product=SKU-123&currency=VND
X-Tenant-ID: 42
Accept-Language: vi
```

có thể còn phụ thuộc **price list**, hợp đồng của người mua hay trạng thái ưu đãi. Nếu kết quả giá của tenant 42 và 99 khác nhau, key `pricing:prod:price:SKU-123` là **sai** dù được phân tách đủ ba tầng cốt lõi.

Một cách biểu diễn có thể là:

```text
pricing:prod:price-quote:v2:tenant-42:sku-SKU-123:VND:price-list-B
```

Nếu giá thay đổi theo từng người dùng hoặc phiên truy cập, cần xem lại liệu **cache chia sẻ** có phù hợp. Không đặt dữ liệu nhận dạng hoặc chứng thực nhạy cảm vào key.

**Quy tắc kiểm tra:** nếu hai request hợp lệ có thể trả về kết quả khác nhau, chúng không được dùng chung cache entry trừ khi một cơ chế khác chứng minh việc chia sẻ là an toàn.

## 4. Cách tạo key nhất quán trong Java

Một ví dụ helper thu gọn:

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class ProductCacheKeys {
    private static final Pattern SEGMENT =
            Pattern.compile("[A-Za-z0-9._-]{1,128}");

    private final String environment;

    public ProductCacheKeys(String environment) {
        this.environment = checked(environment);
    }

    public String detail(String tenantId, String sku, String locale) {
        return String.join(":",
                "catalog",
                environment,
                "product-detail",
                "v3",
                "tenant-" + checked(tenantId),
                "sku-" + checked(sku),
                "locale-" + checked(locale));
    }

    private static String checked(String value) {
        Objects.requireNonNull(value, "cache key segment");
        if (!SEGMENT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid key segment");
        }
        return value;
    }
}
```

Cách gọi:

```java
var keys = new ProductCacheKeys("prod");
String key = keys.detail("42", "SKU-123", "vi");

// catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:locale-vi
```

Ví dụ sử dụng ID tenant dạng `"42"` và prefix `tenant-` được helper tự thêm. Nếu truyền `"tenant-42"` sẽ xuất hiện `tenant-tenant-42`; vì vậy hợp đồng helper phải quy định đầu vào là **ID gốc**, không phải đoạn key đã có prefix.

Regex trên phục vụ ID đơn giản theo ASCII. Với Unicode, đường dẫn hay truy vấn tự do, nên dùng một cơ chế mã hóa thành phần hoặc hash đã chuẩn hóa thay vì chỉ bỏ ký tự không hợp lệ. Đọc, ghi và invalidation phải **dùng chung hàm tạo key**, tránh triển khai quy tắc ở nhiều nơi rồi lệch nhau.

## 5. Namespace và các chính sách vòng đời cache

Tách prefix giúp xác định phạm vi nhưng **không tự cấp TTL, dung lượng hoặc khả năng invalidation riêng cho mỗi prefix**. Những hành vi đó tùy vào provider và cấu hình.

### 5.1. TTL theo miền và yêu cầu độ mới

| Miền | Đặc tính ví dụ | Hướng thiết kế |
| --- | --- | --- |
| `product-detail` | Thông tin mô tả ít thay đổi | TTL theo độ cũ cho phép, invalidation khi sửa |
| `category-tree` | Ít cập nhật, nhiều lượt đọc | TTL và cơ chế làm mới khi xuất bản cấu hình |
| `price-quote` | Thay đổi theo sự kiện, hợp đồng | TTL ngắn hoặc invalidation theo sự kiện; tránh trả giá không hợp lệ |
| `availability` | Tồn kho có thể thay đổi nhanh | Chỉ cache khi đáp ứng tính đúng đắn; kiểm tra nguồn thẩm quyền lúc xác nhận giao dịch |

TTL quá dài có thể làm trả dữ liệu cũ; TTL quá ngắn giảm hit ratio và tăng áp lực lên nguồn gốc. **Tên namespace không làm dữ liệu cũ tự biến mất** khi database thay đổi.

### 5.2. Eviction và giới hạn bộ nhớ

Trong Redis, các key cùng dùng một instance có thể tranh chấp ngân sách bộ nhớ và chịu chính sách eviction của instance. Thêm tiền tố `pricing:` không có nghĩa pricing sở hữu một hạn mức RAM riêng. Một domain có lượng key bùng nổ có thể khiến domain khác bị eviction.

Khi cần cô lập mạnh về tài nguyên, hãy cân nhắc cache instance/cluster riêng hoặc giới hạn cấp ứng dụng. Trong Caffeine, tạo **các đối tượng cache riêng** cho từng miền giúp cấu hình `maximumSize`, `maximumWeight`, TTL và chính sách độc lập theo cấu trúc ứng dụng.

### 5.3. Invalidation có phạm vi rõ ràng

Khi sản phẩm `SKU-123` đổi mô tả, cần xóa/làm mới các biến thể của `product-detail` có liên quan theo locale và tenant, không xóa dữ liệu tồn kho hay giá chỉ vì cùng product ID.

Có ba hướng thường gặp:

- **Xóa key chính xác** khi biết được các biến thể cần làm mất hiệu lực.
- **Phát sự kiện invalidation** cho các consumer giữ cache, có cơ chế xử lý sự kiện trễ/lặp và quy tắc nhất quán.
- **Chuyển namespace version** nếu thay đổi đồng loạt schema hoặc thế hệ kết quả, đồng thời bảo đảm key cũ được thu hồi.

Tránh `FLUSHALL` hoặc `FLUSHDB` để xóa cache một domain trong kho dùng chung. `KEYS` trên keyspace lớn có thể gây ảnh hưởng đáng kể. `SCAN` cho phép duyệt tăng dần nhưng không biến thao tác xóa theo prefix thành **nguyên tử** hoặc một ảnh chụp nhất quán khi key thay đổi liên tục. Quy mô lớn nên thiết kế invalidation trước, thay vì dựa vào quét toàn bộ cache.

### 5.4. Stampede không biến mất nhờ prefix

Một hot key hết hạn đúng lúc có nghìn request đồng thời vẫn có thể tạo **cache stampede**. Cân nhắc gộp các yêu cầu nạp cùng key (*single-flight*), làm mới sớm, phân tán TTL (*TTL jitter*) hoặc phục vụ giá trị cũ có kiểm soát khi nghiệp vụ cho phép. Nếu có nhiều instance, khóa chỉ trong một tiến trình không tự ngăn stampede trên toàn hệ thống.

## 6. Áp dụng theo công nghệ cache

### 6.1. Caffeine: tên cache và đối tượng cache trong JVM

Caffeine là cache bộ nhớ trong tiến trình Java. Hai đối tượng cache tách biệt có thể dùng cùng ID mà không va chạm key vì chúng thuộc **hai cấu trúc lưu trữ** khác nhau:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSummary> productCache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .build();

Cache<String, CategoryTree> categoryCache = Caffeine.newBuilder()
        .maximumSize(2_000)
        .expireAfterWrite(Duration.ofMinutes(30))
        .build();
```

Với một cache dùng chung giữa nhiều domain, vẫn cần prefix hoặc key có kiểu/phạm vi rõ ràng. Nếu chạy bốn instance, **mỗi instance có bản cache riêng**, vì vậy phải xem xét invalidation nhiều instance và tỷ lệ hit tại từng instance.

`maximumSize` giới hạn **số entry**, không phải số byte; nếu kích thước value rất khác nhau, cân nhắc `maximumWeight` và `weigher`.

### 6.2. Redis: keyspace dùng chung qua mạng

Redis cho phép nhiều instance cùng đọc và ghi key. Ví dụ:

```text
SET catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:locale-vi "<serialized-value>" EX 300
GET catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:locale-vi
```

`EX 300` đặt thời gian hết hạn 300 giây. `<serialized-value>` là biểu diễn minh họa; hệ thống thực tế phải thống nhất serialization và xử lý lỗi/timeout.

**Redis Cluster:** các key được phân bố theo hash slot. Cú pháp *hash tag* `{...}` có thể đặt nhiều key vào cùng slot khi thao tác đa key thực sự cần điều đó. Không tùy ý thêm `{tenant-42}` cho mọi key của một tenant lớn, vì có thể dồn tải vào một slot và tạo điểm nóng. Prefix thông thường không đòi hỏi hash tag.

Redis namespace là quy ước; muốn kiểm soát ai được đọc/ghi/xóa thì cần **quyền truy cập, ACL, mạng và thông tin xác thực** phù hợp và được kiểm thử. Nếu các môi trường chia sẻ hạ tầng, prefix không thể ngăn lệnh quản trị toàn cục hoặc tranh chấp tài nguyên.

### 6.3. Spring Cache: phân biệt cache name với entry key

Spring Cache cung cấp lớp trừu tượng để cache kết quả phương thức, ví dụ:

```java
@Cacheable(
    cacheNames = "product-detail-v3",
    key = "#p0 + ':' + #p1 + ':' + #p2"
)
public ProductDetail loadProduct(
        String tenantId, String sku, String locale) {
    return repository.loadProduct(tenantId, sku, locale);
}
```

Với `loadProduct("42", "SKU-123", "vi")`, biểu thức key tạo ra `42:SKU-123:vi`. **Key lưu vật lý** tùy provider và cấu hình. `cacheNames` phân biệt các cache trong Spring nhưng **không mặc định đã chứa application/environment**.

Nếu dùng Spring Data Redis, có thể cấu hình prefix cho cache name:

```java
RedisCacheConfiguration config =
        RedisCacheConfiguration.defaultCacheConfig()
            .computePrefixWith(
                cacheName -> "catalog:prod:" + cacheName + ":"
            )
            .entryTtl(Duration.ofMinutes(5));
```

Đây là **đoạn cấu hình minh họa**, cần gắn `config` vào `RedisCacheManager` và thay `prod` bằng cấu hình deploy tin cậy. Với cache name `product-detail-v3`, prefix tạo dạng `catalog:prod:product-detail-v3:...`. Chỉ có annotation `@Cacheable` không chứng minh TTL, prefix hoặc eviction đã hoạt động đúng: phải xác nhận cache manager thực dùng, cấu hình áp dụng và key thực tế trong môi trường kiểm thử.

Với `@CacheEvict`, phải xóa đúng cache name, entry key và các tầng cache có liên quan. Nếu chuyển sang Caffeine provider, các cache có thể đã tách theo tên trong tiến trình; cơ chế namespace vật lý khác Redis.

## 7. Thay đổi namespace không làm gián đoạn hệ thống

Khi schema value hoặc cách tạo identity thay đổi, triển khai nhiều phiên bản cùng lúc có thể dẫn đến ghi đè hoặc lỗi deserialize nếu vẫn dùng key cũ.

Quy trình tham khảo:

1. Xác định thay đổi **không tương thích** và đặt namespace mới, ví dụ `product-detail:v4`.
2. Đảm bảo tiến trình cũ đọc/ghi `v3` và tiến trình mới đọc/ghi `v4` theo hợp đồng riêng trong giai đoạn triển khai chồng lấp.
3. Theo dõi **cold cache**: hit ratio giảm, origin QPS và p95/p99 có thể tăng. Cân nhắc preload hot key khi có bằng chứng cần thiết.
4. Đảm bảo key `v3` có TTL hoặc kế hoạch dọn dẹp có giới hạn phạm vi; không để dữ liệu cũ chiếm bộ nhớ vô thời hạn.
5. Chỉ thu hồi namespace cũ khi chắc chắn không còn consumer phụ thuộc.

Lưu ý cache nhiều tầng: đổi prefix ở Redis không tự invalidation dữ liệu `L1` trong Caffeine. Tầng ứng dụng và tầng phân tán cần quy tắc phiên bản/invalidation nhất quán.

## 8. Namespace như một hợp đồng vận hành

Một nhóm cache nên có thông tin được ghi lại đủ cụ thể:

| Mục | Ví dụ |
| --- | --- |
| Chủ sở hữu | Nhóm `catalog` |
| Nguồn dữ liệu có thẩm quyền | Database catalog |
| Mẫu key | `catalog:prod:product-detail:v3:tenant-{id}:sku-{id}:locale-{code}` |
| Kiểu value | `ProductDetailV3`, định dạng serialize được thống nhất |
| TTL | Dựa trên mức độ cũ được phép; không gán tùy tiện |
| Invalidation | Xóa đúng biến thể theo tenant và locale khi sửa mô tả |
| Dung lượng và eviction | Ngân sách RAM/entry, quan sát eviction và tần suất truy cập |
| Phân quyền | Consumer được phép đọc/ghi/xóa rõ ràng |
| Khi cache lỗi | Timeout, fallback tới nguồn gốc có giới hạn tải |
| Chỉ số | Hit/miss theo domain, origin QPS, p95/p99, bộ nhớ, dữ liệu quá cũ |

Khi đo, không nên dùng từng cache key làm **nhãn metrics** nếu số key lớn; việc tăng cardinality có thể khiến hệ thống quan sát quá tải. Nên thống kê theo app, môi trường, domain và các nhóm có cardinality thấp, kết hợp công cụ tìm hot key riêng.

### Bộ kiểm tra trước khi đưa vào vận hành

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Cùng SKU, khác môi trường | Không trùng hoặc trộn dữ liệu staging/production |
| Cùng ID, khác ứng dụng | Key thuộc đúng chủ sở hữu và kiểu value |
| Cùng SKU, khác tenant | Không trả nhầm dữ liệu giữa tổ chức |
| Cùng SKU, khác locale | Không trả nhầm ngôn ngữ |
| Schema `v3` và `v4` chạy song song | Không ghi đè/deserialize nhầm |
| Cập nhật sản phẩm | Chỉ invalidation biến thể liên quan, không xóa giá/tồn kho không liên quan |
| Cache bị đầy | Chính sách eviction và hạn mức đúng như đã thiết kế |
| Hot key hết hạn | Nguồn gốc không bị tải đồng thời vượt ngưỡng |
| Cache không khả dụng | Ứng dụng có timeout/fallback và giới hạn tải phù hợp |

## 9. Bài tập tình huống

Ba dịch vụ cùng dùng Redis: `catalog` lưu mô tả sản phẩm, `pricing` lưu giá theo tenant và currency, `inventory` lưu tồn kho theo kho. Nhóm dùng các key:

```text
product:123
price:123
stock:123
```

Ngoài production, nhóm triển khai staging để thử tính năng giá mới. Họ muốn thêm prefix `prod:` hoặc `staging:` và dùng chung TTL 10 phút.

**Câu hỏi:**

1. Viết lại ba key có **application:environment:domain:version** và các chiều nghiệp vụ cần thiết.
2. Vì sao `pricing:prod:price:123` vẫn chưa đủ nếu giá phụ thuộc tenant và currency?
3. Prefix `staging:` đã đủ bảo vệ production khỏi việc staging dùng nhiều RAM hoặc lệnh xóa rộng chưa?
4. Khi mô tả sản phẩm đổi nhưng giá và tồn kho không đổi, cần invalidation những key nào?
5. Có nên gán cùng TTL 10 phút cho thông tin mô tả và tồn kho? Tiêu chí nào cần xem xét?
6. Với Spring Cache + Redis, phải xác minh gì để biết prefix, cache name và TTL đã được áp dụng?

**Gợi ý đối chiếu:**

- Các mẫu có thể là `catalog:prod:product-detail:v1:sku-123:locale-vi`, `pricing:prod:price-quote:v1:tenant-42:sku-123:VND` và `inventory:prod:availability:v1:warehouse-7:sku-123`.
- Giá phụ thuộc tenant/currency phải có các chiều đó trong key; nếu không có thể trả nhầm giá.
- Prefix chỉ tách tên. Muốn cô lập mạnh phải tách hạ tầng hoặc giới hạn và phân quyền đủ chặt.
- Chỉ xóa/làm mới các biến thể của domain mô tả sản phẩm liên quan.
- TTL phải dựa trên độ mới cho phép và tần suất cập nhật. Với tồn kho, quyết định giao dịch có thể phải xác minh tại nguồn thẩm quyền.
- Kiểm tra `CacheManager`/provider, quy tắc prefix, key generator, cấu hình TTL và key thực sự được lưu trong Redis.

## Ghi nhớ

Tách cache key theo **ứng dụng, môi trường và miền dữ liệu** tạo phạm vi sở hữu rõ ràng, giảm va chạm và giúp invalidation có mục tiêu. Key còn phải phân biệt đủ **tenant, locale, currency, quyền và các tham số làm đổi kết quả** để giữ tính đúng đắn. Để kiểm soát độ mới và dung lượng, hãy kết hợp namespace với TTL, eviction, schema version và cơ chế chống stampede. Để bảo vệ production, cần phân quyền và cô lập hạ tầng thích hợp; prefix không phải cơ chế bảo mật. Cuối cùng, hãy đo hit ratio, độ trễ, tải nguồn gốc và sự cố theo từng domain để xác minh lợi ích vận hành.
