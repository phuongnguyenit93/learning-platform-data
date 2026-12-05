# Thiết kế khóa ổn định từ danh tính và tham số truy vấn

> **Module:** DATA_CACHING · **Chương:** Khóa và giá trị
>
> Cache chỉ an toàn khi mỗi khóa (*cache key*) xác định đúng kết quả được phép tái sử dụng. Trong module DATA_CACHING, thiết kế khóa là điểm xuất phát để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. TTL, eviction, invalidation, chống cache stampede hay lựa chọn Caffeine/Redis/Spring Cache sẽ không sửa được lỗi **hai kết quả khác nhau bị gán cùng một khóa**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **danh tính đối tượng**, **tham số truy vấn**, **ngữ cảnh truy cập** và **phiên bản dữ liệu/biểu diễn** trong khóa cache.
2. Định nghĩa tính **ổn định**, **duy nhất theo ngữ nghĩa** và **có thể tái lập** của khóa; giải thích hai loại lỗi: dư khóa và trùng khóa.
3. Chuẩn hóa tham số truy vấn theo đúng ngữ nghĩa nghiệp vụ: giá trị mặc định, tập lọc, thứ tự sắp xếp, phân trang, ngày giờ, ngôn ngữ, múi giờ và phạm vi tenant.
4. Xây dựng khóa có cấu trúc, tránh nhập nhằng khi ghép chuỗi; biết khi nào dùng mã hóa, hàm băm và version.
5. Áp dụng key trong Caffeine, Redis và Spring Cache; kiểm thử tính đúng đắn, tính cô lập dữ liệu và hiệu quả hit rate.

## 1. Cache key thực sự định danh điều gì?

Giả sử một API đọc mô tả sản phẩm:

```http
GET /api/products/982?lang=vi
X-Tenant-Id: tenant-42
```

Không thể chỉ dùng khóa `product:982` nếu sản phẩm `982` của tenant khác hoặc ngôn ngữ khác trả về nội dung khác nhau. Với kết quả có ngữ cảnh như ví dụ này, một khóa dễ đọc là:

```text
catalog:product:v2:tenant:tenant-42:id:982:lang:vi
```

Khóa có bốn phần: namespace của loại dữ liệu (`catalog:product`), phiên bản quy ước khóa (`v2`), danh tính thực (`tenant-42`, `982`) và tham số ảnh hưởng đến nội dung (`vi`). Chỉ đưa `lang` vào khóa khi nội dung thực sự thay đổi theo ngôn ngữ.

Về mặt logic, hãy nghĩ:

```text
result = F(nguồn dữ liệu, danh tính, tham số, ngữ cảnh, quyền truy cập)
key    = K(phiên bản, danh tính, tham số chuẩn hóa, ngữ cảnh liên quan)
```

**Bất biến quan trọng:** Trong thời gian một mục cache còn được xem là hợp lệ, **hai yêu cầu có cùng khóa phải được phép nhận cùng một kết quả**. Nếu một thành phần đầu vào làm kết quả có thể khác đi, thành phần đó phải được phản ánh trong khóa, hoặc việc tái sử dụng phải được bảo vệ bằng một cơ chế khác đủ chặt chẽ (ví dụ xác thực quyền lại ở thời điểm trả dữ liệu).

Ngược lại, hai yêu cầu tương đương về ngữ nghĩa nên tạo **cùng khóa** để tận dụng cache:

```text
?tags=redis&tags=spring&page=0
?page=0&tags=spring&tags=redis
```

Hai yêu cầu trên có thể tương đương **nếu** API định nghĩa `tags` là một tập không có thứ tự, được phép bỏ trùng và mặc định `page=0`. Nếu API xem thứ tự tag là thứ tự ưu tiên thì chúng **không** tương đương. Quy tắc chuẩn hóa phải bắt nguồn từ hành vi truy vấn thực tế, không được tự suy đoán.

### Hai lỗi đối xứng

| Lỗi | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Thiếu thành phần phân biệt** (*collision theo ngữ nghĩa*) | Chỉ dùng `product:982` cho nhiều tenant; bỏ `currency` khi giá quy đổi khác nhau | Trả sai dữ liệu, thậm chí lộ dữ liệu chéo tenant |
| **Thừa thành phần hoặc thiếu chuẩn hóa** (*fragmentation*) | Thêm request ID ngẫu nhiên; giữ nguyên thứ tự filter vốn không có ý nghĩa | Một kết quả bị phân tán thành nhiều khóa, hit rate thấp, tăng tiêu thụ RAM |

Đây là lỗi ở **cách ánh xạ yêu cầu thành key**. Chúng khác với va chạm của thuật toán băm: hàm băm mạnh có xác suất va chạm rất thấp nhưng không thể cứu một thiết kế đã bỏ quên tenant hoặc quyền truy cập.

## 2. Bốn nhóm thông tin cần xem xét

| Nhóm | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Danh tính** | ID sản phẩm, ID bài viết, ID tài liệu, tenant ID | ID có duy nhất toàn hệ thống hay chỉ trong phạm vi tenant? Có đổi khi tên hiển thị thay đổi không? |
| **Tham số truy vấn** | Bộ lọc, từ khóa, trường sắp xếp, chiều sắp xếp, page/size, cursor | Tham số nào làm thay đổi thành viên, thứ tự hoặc biểu diễn của kết quả? |
| **Ngữ cảnh** | Locale, currency, time zone, tính năng đang bật, phiên bản quyền, người dùng/nhóm quyền | Với cùng ID và filter, các ngữ cảnh khác nhau có thể nhìn thấy kết quả khác không? |
| **Phiên bản** | `v3` của cấu trúc key, data revision, schema/serializer version | Khi dữ liệu hoặc quy tắc trình bày thay đổi, bản cũ còn được đọc an toàn không? |

**Danh tính ổn định** nên ưu tiên ID do hệ thống quản lý thay vì tên hiển thị hoặc dữ liệu có thể sửa. Ví dụ dùng `user:6f2...` thay vì `user:nguyen-van-a`, vì người dùng có thể đổi tên. Tuy nhiên, ID toàn cục vẫn không thay thế kiểm tra quyền truy cập.

**Ngữ cảnh chỉ đưa vào khi có ảnh hưởng đến kết quả.** Nếu mô tả sản phẩm là công khai và giống nhau cho mọi người, đưa user ID vào khóa chỉ tạo hàng nghìn bản sao vô ích. Nếu bảng giá phụ thuộc nhóm khách hàng, bỏ nhóm giá lại gây sai kết quả.

### Ma trận phụ thuộc trước khi viết code

Xét API `GET /catalog/search` trả danh sách sản phẩm:

| Đầu vào | Kết quả có thể thay đổi? | Đưa vào key? |
| --- | --- | --- |
| `tenantId` lấy từ ngữ cảnh xác thực | Có, tenant khác có dữ liệu khác | **Có**, nếu dùng cache chia sẻ nhiều tenant |
| `q` sau khi áp dụng đúng logic tìm kiếm | Có | **Có** |
| `tags` được API định nghĩa là một tập | Có, nhưng thứ tự tag không làm đổi kết quả | **Có**, dưới dạng tập chuẩn hóa |
| `page` và `size` | Có, thay đổi đoạn dữ liệu trả về | **Có** |
| `sort=price,asc` | Có, thay đổi thứ tự và các phần tử theo trang | **Có**, đủ tên trường và chiều |
| `locale` | Có nếu tên/mô tả đã bản địa hóa | **Có** trong trường hợp này |
| `X-Request-Id` chỉ dùng tracing | Không | **Không** |
| Thời điểm hiện tại | Chỉ có nếu truy vấn dùng khái niệm phụ thuộc thời gian | Cần **định nghĩa thời gian snapshot/bucket**, không dùng `now()` tùy ý |

Ma trận này nên được kiểm tra dựa trên truy vấn thật, serializer, logic phân quyền và những biến môi trường mà code sử dụng.

## 3. Tính ổn định: cùng ý nghĩa, cùng khóa

Một hàm tạo khóa tốt thỏa ba tính chất:

1. **Deterministic:** Cùng dữ liệu đầu vào đã chuẩn hóa tạo cùng key ở mọi lần gọi, mọi instance và sau restart.
2. **Complete:** Mọi khác biệt có thể làm thay đổi kết quả đều được xét đến, hoặc có chính sách ngăn tái sử dụng sai.
3. **Canonical:** Những cách biểu diễn khác nhau nhưng tương đương về nghiệp vụ được đưa về cùng một biểu diễn chuẩn.

Ví dụ về chuẩn hóa:

| Đầu vào ban đầu | Biểu diễn chuẩn dự kiến | Điều kiện để hợp lệ |
| --- | --- | --- |
| `tags=[spring,redis]` và `tags=[redis,spring]` | `[redis,spring]` | Tag là **tập**, thứ tự không có ý nghĩa |
| `page` bị bỏ trống và `page=0` | `page=0` | API thực sự dùng default 0 |
| `size` bị bỏ trống và `size=20` | `size=20` | API thực sự dùng default 20 |
| `q=%20Redis%20` và `q=Redis` | `q=Redis` | Query engine cũng bỏ khoảng trắng đầu/cuối |
| `locale=vi-vn` và `locale=vi-VN` | `vi-VN` | Bộ phân giải locale coi chúng tương đương |
| `sort=name,asc` và không truyền sort | Cùng biểu diễn | Chỉ khi mặc định chính thức là `name,asc` |

Đừng tự động đưa mọi từ khóa về lowercase, xóa mọi dấu tiếng Việt, bỏ trùng mọi danh sách hoặc làm tròn mọi con số. Ví dụ một truy vấn tìm kiếm phân biệt chữ hoa/chữ thường, phép tìm kiếm mã sản phẩm chính xác hoặc bộ lọc có thứ tự ưu tiên sẽ đổi ý nghĩa nếu chuẩn hóa quá mức.

### Chuẩn hóa ở cùng một ranh giới

Luồng nên là:

```mermaid
flowchart LR
    A["HTTP request"] --> B["Parse + validate"]
    B --> C["Áp dụng default và chuẩn hóa đúng ngữ nghĩa"]
    C --> D["SearchSpec bất biến"]
    D --> E["Tạo key"]
    D --> F["Chạy truy vấn nguồn"]
    E --> G["Cache lookup"]
    G -->|Miss| F
    F --> H["Ghi cache và trả kết quả"]
    G -->|Hit| I["Trả kết quả cache"]
```

Điểm cốt lõi là **key generator và truy vấn nguồn phải nhận cùng một cấu trúc đầu vào đã chuẩn hóa**. Nếu key đã sắp xếp bộ lọc nhưng code truy vấn vẫn diễn giải thứ tự bộ lọc là quan trọng, sẽ xảy ra trùng khóa sai nghĩa. Nếu tầng key loại khoảng trắng nhưng tìm kiếm không loại, hai kết quả khác nhau có thể dùng chung key.

## 4. Thiết kế khóa có cấu trúc và tránh nhập nhằng

Một quy ước dễ vận hành:

```text
<domain>:<resource>:<key-version>:<scope>:<identity>:<variant>

catalog:product:v2:tenant:42:id:982:lang:vi
catalog:search:v3:tenant:42:sha256:<digest>
```

Quy ước cụ thể có thể khác, nhưng nên:

- Có **namespace** để tránh module này đè khóa của module khác.
- Có **version** khi thay đổi cấu trúc key hoặc ý nghĩa kết quả.
- Có **phạm vi truy cập** đủ để tránh trả nhầm giữa tenant/user/role.
- Có cách encode rõ ràng và giới hạn độ dài; không cho dữ liệu người dùng tùy ý phá vỡ cấu trúc.
- Có tên nhất quán giữa code, metrics, tài liệu vận hành và cơ chế invalidation.

### Đừng chỉ nối chuỗi bằng dấu hai chấm

Ví dụ sơ suất:

```text
key = tenantId + ":" + productId
```

Hai bộ đầu vào `("a:b", "c")` và `("a", "b:c")` cùng tạo `a:b:c`. Nếu ký tự phân cách có thể nằm trong đầu vào, đây là va chạm ngay trước khi dùng Redis/Caffeine.

Giải pháp gồm **mã hóa thành phần** theo quy tắc ổn định (percent-encoding phù hợp), **chuỗi có tiền tố độ dài**, hoặc **serializer canonical** cho cấu trúc được định nghĩa trước. Với mã hóa tiền tố độ dài:

```text
part("a:b") + part("c") = "3:a:b1:c"
part("a") + part("b:c") = "1:a3:b:c"

part(x) = length(x) + ":" + x
```

Khi dùng tiền tố độ dài, phải thống nhất đang đếm ký tự hay byte và định dạng byte (ví dụ UTF-8) giữa các ngôn ngữ/ứng dụng. Trong Java, `String.length()` đếm đơn vị UTF-16, không phải độ dài byte UTF-8. Nếu khóa cần tái tạo xuyên ngôn ngữ, nên đặc tả cách mã hóa theo byte rõ ràng.

### Hash phần truy vấn dài

Với bộ lọc lớn, có thể băm **biểu diễn chuẩn hóa**:

```text
canonical = "tenant=42;query=redis;tags=[backend,spring];page=0;size=20;sort=price:asc;locale=vi"
key       = "catalog:search:v3:" + SHA256(canonical)
```

Ví dụ trên chỉ minh họa nội dung canonical, không phải định dạng nối chuỗi an toàn trong sản phẩm. Bản triển khai phải dùng serializer và quy tắc escape/độ dài không nhập nhằng.

SHA-256 giúp tạo khóa gọn, kích thước cố định và có xác suất va chạm kỹ thuật rất thấp. **SHA-256 không phải mã hóa bảo mật**: giá trị đầu vào ít khả năng (ví dụ email hoặc số điện thoại) có thể bị dò từ hash. Tránh đặt PII, token, mật khẩu hoặc dữ liệu bí mật vào key; khi bắt buộc cần định danh từ thông tin nhạy cảm, cần đánh giá kỹ thiết kế riêng, có thể dùng HMAC với khóa bí mật và cơ chế xoay khóa phù hợp. HMAC cũng không thay thế kiểm soát truy cập.

## 5. Ví dụ Java: từ truy vấn chuẩn hóa đến key có thể tái lập

Xây dựng mô hình truy vấn đã được controller/service **xác thực và chuẩn hóa**. Giả sử nghiệp vụ xác nhận:

- `tagIds` là tập, nên thứ tự không quan trọng.
- `sortFields` là danh sách *có thứ tự*, vì thứ tự ưu tiên sắp xếp có ý nghĩa.
- `queryText` đã được làm sạch theo đúng logic của search engine.
- `locale` là chuỗi chuẩn theo quy ước của API.
- `tenantId` lấy từ danh tính đã xác thực; khách hàng không được tùy ý tự nhận tenant khác.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

// Các field đều là giá trị đã được validate/canonicalize tại đầu vào.
public record SearchSpec(
        String tenantId,
        String queryText,
        Set<String> tagIds,
        List<String> sortFields,
        int page,
        int size,
        String locale
) {}

public final class CatalogCacheKeys {
    private CatalogCacheKeys() {}

    // Đếm byte UTF-8 để tránh nhập nhằng giữa các hệ thống.
    private static String part(String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        return bytes.length + ":" + value;
    }

    private static String sha256(String text) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(text.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    public static String searchKey(SearchSpec spec) {
        // Tag là tập => sắp xếp; thứ tự sortFields phải được giữ nguyên.
        String tags = spec.tagIds().stream()
                .sorted()
                .map(CatalogCacheKeys::part)
                .collect(Collectors.joining());

        String sort = spec.sortFields().stream()
                .map(CatalogCacheKeys::part)
                .collect(Collectors.joining());

        String canonical = part(spec.tenantId())
                + part(spec.queryText())
                + part(tags)
                + part(sort)
                + part(Integer.toString(spec.page()))
                + part(Integer.toString(spec.size()))
                + part(spec.locale());

        return "catalog:search:v3:" + sha256(canonical);
    }
}
```

Đoạn ví dụ dùng Java 17+ (vì `record` và `HexFormat`); hai kiểu `public` là `SearchSpec` và `CatalogCacheKeys` cần đặt trong hai file Java tương ứng. Ví dụ giả định mọi trường đều khác `null`, `tagIds` và `sortFields` đã hợp lệ, không chứa giá trị trùng theo ngữ nghĩa. Một triển khai thực tế cần kiểm tra `page >= 0`, kích thước trang nằm trong giới hạn, chỉ cho phép trường sort hợp lệ, kiểm tra locale, và đảm bảo `queryText` đã được chuẩn hóa **bằng cùng logic truy vấn**. Mỗi trường của `SearchSpec` nằm theo thứ tự cố định trong `canonical` và có tiền tố độ dài UTF-8; `tags` và `sort` cũng tự biểu diễn không nhập nhằng.

Nếu thêm một trường thay đổi kết quả, chẳng hạn `currency` hoặc `priceGroup`, phải cập nhật cả `SearchSpec`, hàm tạo key và quy ước version. Không được âm thầm thêm điều kiện lọc trong truy vấn nguồn mà quên mở rộng key.

### Trường hợp dễ sai: thứ tự sắp xếp

```text
sort = ["price:asc", "rating:desc"]
sort = ["rating:desc", "price:asc"]
```

Hai danh sách này **không** tương đương. Nếu sắp xếp lại danh sách sort theo alphabet để “ổn định”, sẽ tạo chung key cho hai cách ưu tiên khác nhau. Chỉ sắp xếp tập `tagIds` khi chúng thực sự có ngữ nghĩa tập hợp.

### Trường hợp dễ sai: ngày giờ và “hôm nay”

API `/orders?from=...&to=...` nên chuẩn hóa theo kiểu thời gian mà nghiệp vụ định nghĩa. Ví dụ cùng một thời điểm có thể được gửi dưới dạng `2026-12-05T00:00:00Z` và `2026-12-05T07:00:00+07:00`; nếu truy vấn làm việc trên mốc thời gian UTC, có thể đưa cả hai về cùng `Instant`. Nhưng yêu cầu “đơn trong ngày theo múi giờ người dùng” cần giữ **múi giờ** hoặc khoảng thời gian UTC đã tính từ múi giờ đó; không được bỏ múi giờ trước khi xác định ranh giới ngày.

Với truy vấn phụ thuộc `now()`, nếu đưa toàn bộ thời điểm hiện tại vào key thì gần như mỗi request tạo một key mới. Có thể cân nhắc **time bucket** (ví dụ cửa sổ một phút) chỉ khi nghiệp vụ chấp nhận dữ liệu trong cùng cửa sổ, và phải tính đến dữ liệu đổi trong cửa sổ. Với nghiệp vụ cần độ mới tức thì, đọc trực tiếp hoặc thiết kế cập nhật chuyên biệt có thể phù hợp hơn.

## 6. Dùng key trong Spring Cache, Caffeine và Redis

**Spring Cache** cung cấp cơ chế annotation và lớp trừu tượng; **Caffeine** thường lưu cache trong tiến trình Java; **Redis** lưu cache dùng chung qua mạng. Hàm tạo key là hợp đồng dữ liệu cần giữ nhất quán bất kể nhà cung cấp cache.

Một cách tích hợp vào Spring Cache là đặt hàm tạo key ở bean rồi dùng Spring Expression Language:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Component("catalogKeyFactory")
class CatalogKeyFactory {
    public String search(SearchSpec spec) {
        return CatalogCacheKeys.searchKey(spec);
    }
}

@Service
class CatalogQueryService {
    private final CatalogRepository repository;

    CatalogQueryService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogSearch",
        key = "@catalogKeyFactory.search(#p0)"
    )
    public SearchPage search(SearchSpec spec) {
        return repository.search(spec);
    }
}
```

`CatalogRepository` và `SearchPage` ở đây là kiểu minh họa của ứng dụng. Cần bật caching qua `@EnableCaching`, khai báo dependency/cache manager phù hợp và bảo đảm method được gọi qua proxy Spring. Lời gọi nội bộ tới method `@Cacheable` từ chính bean thường không đi qua proxy, nên annotation có thể không được áp dụng.

Với **Caffeine**, những instance riêng biệt có thể tạo cùng key nhưng cache vẫn là các bản sao độc lập. Một lần evict trong instance A không tự làm mất mục tương ứng ở B; phải thiết kế invalidation đa node hoặc chấp nhận độ trễ đến TTL. Có thể cấu hình `maximumSize`, `expireAfterWrite` và thống kê hit/miss, rồi chỉnh thông số bằng đo đạc.

Với **Redis**, các instance có thể dùng chung key và dữ liệu được cache, nhưng cần thống nhất tên cache/namespace, format serializer, TTL, nguyên tắc tương thích dữ liệu giữa các phiên bản ứng dụng, phân quyền Redis và chính sách eviction. Redis không tự hiểu `tenantId`, `locale` hay quyền của người gọi: nếu key sai, kết quả sai sẽ được chia sẻ nhanh hơn.

Lưu ý hai tầng của key trong Spring:

```text
Tên cache (cacheNames) : khóa logic do KeyGenerator hoặc biểu thức SpEL tạo
       catalogSearch   : catalog:search:v3:<sha256>
```

Tùy `CacheManager`, Redis có thể bổ sung prefix dựa trên tên cache trước khóa logic. Vì thế khóa vật lý trong Redis có thể khác giá trị trả về từ `searchKey`. Đừng tự giả định cấu trúc key vật lý để xóa khóa bằng tay; hãy kiểm tra cấu hình thực tế và thiết kế invalidation đồng bộ với cấu hình đó.

### Key đúng vẫn cần TTL, eviction và invalidation

Ví dụ key `catalog:product:v2:tenant:42:id:982:lang:vi` dễ xác định và xóa sau khi sửa sản phẩm. Ngược lại, một sản phẩm xuất hiện trong hàng nghìn trang tìm kiếm với các bộ lọc khác nhau; cập nhật nó không dễ biết cần evict những key tìm kiếm nào.

Có ba hướng thường kết hợp:

- **TTL hữu hạn** cho truy vấn tổng hợp ít yêu cầu tính nhất quán tức thời.
- **Invalidation theo danh tính hoặc nhóm dữ liệu** đối với đối tượng có thể xác định khóa liên quan, sau khi ghi nguồn thành công.
- **Version/epoch của tập dữ liệu** để tạo namespace mới khi có thay đổi cần làm mới hàng loạt; dữ liệu cũ phải được dọn qua TTL/eviction hoặc công cụ quản trị phù hợp.

Version là công cụ kiểm soát vòng đời, không phải lý do để lưu mãi các key cũ. Khi thay đổi version thường xuyên, số lượng khóa và mức tiêu thụ RAM có thể tăng rất nhanh.

Khi một key nóng hết TTL, nhiều request có thể cùng miss và gây **cache stampede**. Key chuẩn xác giúp coalesce đúng nhóm yêu cầu, nhưng vẫn cần giải pháp như single-flight, refresh ahead, TTL jitter hoặc điều phối phân tán nếu có nhiều instance. Phạm vi coalescing trong một tiến trình khác với phạm vi toàn cụm Redis.

## 7. Bảo mật và ranh giới dữ liệu

Một key có cấu trúc đúng kỹ thuật vẫn có thể **sai về quyền truy cập**:

```text
Sai:  account:balance:account-982
Đúng trong một số ngữ cảnh: account:balance:tenant:42:account:982
```

Ví dụ “đúng” ở trên chỉ giúp phân tách tenant; nó chưa chứng minh người gọi có quyền xem số dư. Với dữ liệu cá nhân hoặc kết quả phụ thuộc quyền đọc, cần xác định rõ:

1. Dữ liệu được cache ở mức **public, tenant, nhóm quyền hay từng user**?
2. Khi quyền bị thu hồi, **bao lâu** quyền mới hết hiệu lực ở cache?
3. Có kiểm tra quyền trên mỗi lượt trả dữ liệu, hoặc sử dụng phiên bản quyền/invalidation đáng tin cậy không?
4. Cơ chế quan sát/log/metrics có làm lộ định danh, tham số nhạy cảm hay nội dung truy vấn không?

**Không tin tenant ID lấy từ query param tùy ý.** Tenant hoặc phạm vi truy cập dùng cho key phải được đối chiếu với ngữ cảnh xác thực và kiểm soát quyền của yêu cầu. Key riêng theo user cũng không tự động bảo đảm user đó được phép đọc.

Không đưa access token, mật khẩu, session secret hoặc thông tin cá nhân dạng rõ vào Redis key. Key có thể xuất hiện trong hệ thống giám sát, log, công cụ quản trị hoặc bản sao lưu. Với kết quả nhạy cảm và chính sách xóa/thu hồi nghiêm ngặt, cần đánh giá xem cache có phù hợp hay không trước khi triển khai.

### Cẩn trọng với negative cache

Cache giá trị “không tìm thấy” có thể giảm truy vấn lặp lại cho ID không tồn tại, nhưng không được dùng chung trạng thái **“không có dữ liệu”** với **“không có quyền”**. Một response 403 không nên được cache thành “không tồn tại” trong một namespace công khai. Nếu dùng negative caching, phân biệt loại kết quả, phạm vi quyền và TTL ngắn để tránh che khuất dữ liệu vừa được tạo.

## 8. Tính dung lượng và theo dõi độ hiệu quả của key

Thiết kế key ảnh hưởng trực tiếp tới số mục phải giữ. Một ước lượng:

```text
Số key khả dĩ ≈ số tenant × số locale × số bộ lọc × số trang × số kiểu sort
```

Ví dụ 100 tenant × 2 locale × 50 tổ hợp lọc × 10 trang × 2 kiểu sort = **200.000 key khả dĩ**. Nếu trung bình mỗi giá trị ~8 KiB thì chỉ payload đã có thể chiếm khoảng **1,53 GiB** khi toàn bộ key đều hiện diện, chưa kể key, cấu trúc quản lý, serializer, allocator và nhân bản. Đây là biên trên minh họa; số thực tế còn phụ thuộc lượt truy cập, TTL và chính sách eviction.

Khi số tổ hợp quá lớn mà ít truy vấn lặp lại, cache toàn bộ kết quả tìm kiếm có thể lãng phí. Cân nhắc cache dữ liệu tham chiếu hoặc phép tính phụ được dùng chung, tối ưu truy vấn/index, giới hạn filter/size hoặc chỉ cache truy vấn phổ biến.

| Chỉ số | Cho biết điều gì? | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Hit rate theo tên cache/nhóm truy vấn | Khả năng tái sử dụng dữ liệu | Rất thấp dù lưu nhiều key: khả năng key bị phân mảnh |
| Số lượng key và tốc độ sinh key | Độ đa dạng đầu vào và mức tăng cache | Tăng theo từng request: có thể đang đưa timestamp/request ID vào key |
| Eviction, bộ nhớ và kích thước value | Dung lượng có đáp ứng được không | Eviction dày, GC hoặc memory pressure tăng |
| Độ trễ p50/p95/p99 của hit và miss | Lợi ích thực tế | Hash/serialize quá tốn, Redis network chậm, miss đuôi cao |
| QPS nguồn dữ liệu và truy vấn nóng | Cache có giảm tải nguồn không | Hit rate tăng nhưng tải DB không giảm tương ứng |
| Tỷ lệ trả dữ liệu cũ vượt ngưỡng | Tính đúng đắn và độ mới | TTL/invalidation không đáp ứng hợp đồng nghiệp vụ |
| Lỗi chéo tenant/quyền và số lần invalidation | Tính cô lập và vận hành | Key thiếu ngữ cảnh hoặc cơ chế thu hồi không đủ |

Tránh đặt **toàn bộ giá trị key có cardinality cao** thành nhãn metrics. Chỉ nên gắn nhãn dạng namespace, cache name, kiểu truy vấn hoặc nhóm nguyên nhân; nếu cần điều tra key cụ thể hãy dùng log có kiểm soát và hạn chế dữ liệu nhạy cảm.

## 9. Kiểm thử các bất biến của cache key

Trước khi triển khai, tạo bảng kiểm thử cho mỗi loại key. Bảng dưới đây giả định truy vấn đã chuẩn hóa và `tags` có ngữ nghĩa tập:

| Thay đổi so với yêu cầu gốc | Kết quả mong đợi | Vì sao? |
| --- | --- | --- |
| Đổi thứ tự `tags=[redis,spring]` thành `[spring,redis]` | **Cùng key** | Thứ tự tag không ảnh hưởng kết quả |
| Không truyền `page` so với `page=0` | **Cùng key** | Cả hai đều thành page mặc định 0 |
| Đổi `page=0` thành `page=1` | **Khác key** | Kết quả phân trang thay đổi |
| Đổi `size=20` thành `size=50` | **Khác key** | Số mục và ranh giới trang thay đổi |
| Đổi thứ tự ưu tiên `sort` | **Khác key** | Thứ tự kết quả thay đổi |
| Đổi `tenantId=42` thành `tenantId=43` | **Khác key** | Phải cô lập hai tenant |
| Đổi `locale=vi` thành `locale=en` khi bản dịch khác nhau | **Khác key** | Nội dung được địa phương hóa |
| Đổi request ID dùng tracing | **Cùng key** | Không ảnh hưởng dữ liệu |
| Gọi cùng yêu cầu trên hai instance khác nhau | **Cùng key** | Hàm tạo key deterministic |
| Dữ liệu nguồn được cập nhật | **Key có thể vẫn cùng** | Cần TTL/invalidation/revision để kiểm soát độ mới |

Ngoài thử nghiệm từng cặp, nên kiểm tra property-based khi có thể:

- **Tính ổn định:** Cùng `SearchSpec` sinh cùng key qua nhiều lần gọi.
- **Tương đương:** Mọi cách nhập liệu được API định nghĩa là tương đương đều sinh cùng key.
- **Phân biệt:** Mọi biến được xác định làm khác kết quả tạo key khác (trừ xác suất va chạm hash cực thấp).
- **Đa ngôn ngữ/đa tiến trình:** Cùng đặc tả canonical, cùng encoding, cùng version cho cùng chuỗi byte.
- **Cập nhật:** Sau khi sửa dữ liệu, đọc lại không nhận bản cũ vượt thời gian cho phép; kiểm tra cụ thể các sự kiện evict và điều kiện race.

**Lưu ý:** Một test “hai khóa khác nhau” không đủ chứng minh phân tách quyền. Phải bổ sung test tích hợp về quyền truy cập và không lộ dữ liệu, đặc biệt khi tái sử dụng cache giữa nhiều tenant.

## 10. Bài tập thiết kế

### Bài tập 1 — Khóa danh sách đơn hàng

API:

```http
GET /orders?status=PAID&from=2026-12-01&to=2026-12-06&page=0&size=25&sort=createdAt,desc
```

Người dùng thuộc tenant `T17`. Giả sử kết quả chỉ chứa đơn người đó có quyền xem. Hãy đề xuất đầu vào của key, rồi giải thích có nên cache không.

**Gợi ý đáp án:** Ít nhất cần phạm vi tenant, phạm vi quyền/user phù hợp, trạng thái, khoảng ngày theo múi giờ/quy ước ranh giới, page, size, sort và version. Nếu kết quả phải cập nhật gần tức thời hoặc quyền thay đổi liên tục, một key đầy đủ vẫn chưa đủ: cần ràng buộc độ mới, invalidation và kiểm tra quyền lại. Có thể quyết định không cache nếu hit rate thấp hoặc rủi ro quyền quá cao.

### Bài tập 2 — Tìm lỗi trong key

```java
String key = "search:" + request.query()
        + ":" + request.filters().toString()
        + ":" + System.currentTimeMillis();
```

**Gợi ý đáp án:** Timestamp làm gần như mỗi request tạo key mới; `toString()` của bộ lọc không phải hợp đồng serialize ổn định, đặc biệt nếu duyệt map/set không xác định thứ tự; có thể thiếu tenant, locale, sort, page/size và các ngữ cảnh khác. Cần chuyển sang `SearchSpec` đã validate, canonicalize và tạo key từ serializer xác định trước.

### Bài tập 3 — Sửa lỗi cache nhầm tenant

Hai tenant cùng có `productId=982`, nhưng API dùng `product:982` và chia sẻ Redis. Tenant B nhận mô tả của tenant A.

**Gợi ý đáp án:** Tách phạm vi tenant trong key bằng danh tính đã xác thực; kiểm tra authorization tại API; vô hiệu hóa/bỏ namespace cache lỗi và đánh giá phạm vi dữ liệu đã bị hiển thị. Việc chỉ đặt TTL ngắn không khắc phục lỗi logic. Bổ sung test hai tenant có ID trùng nhau và giám sát truy cập bất thường.

## 11. Checklist khi thiết kế key mới

- [ ] Đã xác định **đầu ra nào có thể được tái sử dụng an toàn**.
- [ ] Đã liệt kê mọi thành phần làm thay đổi dữ liệu, phạm vi truy cập hoặc cách biểu diễn.
- [ ] Đã định nghĩa ngữ nghĩa của giá trị mặc định, bộ lọc có thứ tự/vô thứ tự, phân trang và sắp xếp.
- [ ] Đã thống nhất quy tắc chuẩn hóa với logic thực thi truy vấn nguồn.
- [ ] Đã dùng ID ổn định, namespace, version và mã hóa không nhập nhằng.
- [ ] Đã xác định khi nào không đưa user ID, request ID hay timestamp vào key.
- [ ] Đã phân tách tenant/quyền hợp lý và tránh đưa bí mật/PII dạng rõ vào key.
- [ ] Đã có TTL, eviction, invalidation và kế hoạch chuyển version.
- [ ] Đã kiểm thử yêu cầu tương đương tạo cùng key và yêu cầu khác nghĩa tạo key khác.
- [ ] Đã đo hit rate, cardinality, bộ nhớ, tải nguồn, độ trễ và độ mới của kết quả.

**Ghi nhớ:** Key ổn định không chỉ là một chuỗi “không đổi”. Đó là **hợp đồng ánh xạ từ ngữ nghĩa yêu cầu sang dữ liệu được phép tái sử dụng**. Khóa đầy đủ bảo vệ tính đúng đắn; chuẩn hóa hợp lý cải thiện hit rate; namespace, version và thiết kế vòng đời giúp cache vận hành bền vững.
