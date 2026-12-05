# Thiết kế không gian khóa và định dạng tuần tự hóa

## Mục tiêu học tập

Trong chương **Redis cho cache** thuộc module **DATA_CACHING**, bài học này tập trung vào hai quyết định ảnh hưởng trực tiếp tới hiệu năng và tính đúng đắn của cache phân tán: **đặt tên khóa Redis sao cho định danh đúng dữ liệu** và **chọn định dạng byte/value để các phiên bản ứng dụng đọc ghi tương thích, an toàn và có thể vận hành**.

Sau bài học, bạn có thể:

- Thiết kế Redis key có **application, environment, domain, loại dữ liệu, tenant, tham số nghiệp vụ và phiên bản key schema** mà không nhầm lẫn giữa các phạm vi.
- Chuẩn hóa thành phần khóa, tránh **va chạm key**, key quá dài, thông tin nhạy cảm và cardinality mất kiểm soát.
- Chọn cách tổ chức **String, Hash, Set, Sorted Set** phù hợp với nhu cầu đọc, cập nhật và expiration; hiểu giới hạn nguyên tử khi thao tác nhiều key.
- Sử dụng **hash tag trong Redis Cluster** đúng chỗ và tránh dồn toàn bộ tải vào một hash slot.
- So sánh **JSON, binary codec (Protocol Buffers/MessagePack/CBOR), chuỗi nguyên thủy** về kích thước, độ trễ, tương thích và khả năng debug.
- Thiết kế payload envelope chứa **schemaVersion, sourceVersion, metadata độ mới và trạng thái dữ liệu**; xây quy tắc migration khi rolling deploy.
- Triển khai ví dụ **Java, Spring Data Redis, StringRedisTemplate, Spring Cache và Caffeine L1** theo key/serializer có kiểm soát.
- Xây kiểm thử về tính ổn định của key, serializer round-trip, TTL, lỗi giải mã, tenant isolation, invalidation và đa phiên bản.
- Đo **key length, payload bytes, memory/eviction, serialization latency, origin QPS, Redis p95/p99** và tính đúng đắn để tối ưu.

## 1. Vì sao key schema và serialization là một hợp đồng?

Redis lưu các **key là chuỗi byte**, giá trị phụ thuộc kiểu dữ liệu Redis. Redis không tự hiểu rằng hai key sau cùng nói về một sản phẩm:

```text
product:123
catalog:prod:tenant-42:product:123
```

Redis cũng không tự hiểu rằng hai byte sequence JSON sau chứa các phiên bản khác nhau của cùng DTO:

```json
{"price": 1090000}
{"priceMinor": 1090000, "currency": "VND", "schemaVersion": 3}
```

Nếu nhiều pod, service hoặc phiên bản ứng dụng cùng truy cập Redis:

- Hai nhóm code có thể **ghi đè cùng key** nhưng dùng kiểu value khác nhau.
- Một cache key thiếu tenant/locale có thể **trả nhầm dữ liệu** giữa người dùng.
- Serializer mới có thể không đọc được payload của deployment cũ.
- Tên key chứa email hoặc token có thể **rò thông tin nhạy cảm** qua log/monitoring.
- Một filter/search key bị xây từ thứ tự tham số tùy ý có thể tạo nhiều bản cache cho cùng truy vấn.
- Key quá dài và payload lớn làm tăng RAM, network, latency và chi phí.
- Invalidation dùng sai prefix hoặc sai version có thể để lại bản stale.

Vì thế, hai hợp đồng phải được thiết kế đồng thời:

1. **Key contract:** chính xác *thứ gì* được định danh, trong phạm vi nào và bởi phiên bản schema nào?
2. **Value contract:** các bytes tại key đó biểu diễn *dữ liệu gì*, thuộc phiên bản nguồn nào, mã hóa bằng codec gì và còn được dùng tới khi nào?

```mermaid
flowchart LR
    A[Request đã chuẩn hóa] --> B[Key builder có version]
    B --> C[Redis key bytes]
    D[Snapshot nguồn và metadata] --> E[Serializer/codec có version]
    E --> F[Redis value bytes]
    C --> G[(Redis cache)]
    F --> G
    G --> H[Deserialization và validation]
    H --> I[Đáp ứng hoặc xử lý miss/error]
```

**Không có một quy ước tên khóa hay serializer duy nhất đúng cho mọi hệ thống.** Thiết kế phải bám vào độ nhạy dữ liệu, phạm vi tenant, yêu cầu truy vấn, thời hạn, Redis Cluster, cache capacity và khả năng deploy độc lập.

## 2. Từ logical identity tới Redis key vật lý

Một logical identity có thể là:

```text
Ứng dụng: catalog
Môi trường: prod
Loại dữ liệu: product-detail
Tenant: tenant-42
Mã sản phẩm: SKU-123
Phiên bản key schema: k3
```

Key Redis minh họa:

```text
catalog:prod:product:detail:k3:tenant-42:SKU-123
```

Một quy ước thường hữu ích:

```text
<application>:<environment>:<domain>:<resource>:<keySchemaVersion>:<scope>:<identity>
```

Dấu `:` chỉ là **delimiter do đội ngũ chọn**; Redis không chia key thành các phần có ý nghĩa riêng. Có thể dùng dấu khác, nhưng quan trọng là phải **ổn định, không mơ hồ và nhất quán giữa writer, reader, invalidator**.

### 2.1. Vai trò của từng thành phần

| Thành phần | Ví dụ | Vì sao cần? |
| --- | --- | --- |
| Application/service | `catalog` | Tránh va chạm giữa các hệ thống dùng chung Redis |
| Environment | `prod` / `staging` | Không đọc nhầm cache thử nghiệm và production |
| Domain | `product` / `price` | Phân biệt vòng đời và loại value |
| Resource/view | `detail` / `search` | Cache bản ghi khác với cache query result |
| Key schema version | `k3` | Cho phép thay cấu trúc key khi thay hợp đồng |
| Tenant/scope | `tenant-42` | Cách ly dữ liệu và quyền theo phạm vi |
| Logical identity | `SKU-123` | Định danh cụ thể, đã chuẩn hóa theo domain |

**Không được coi prefix là cơ chế phân quyền.** Redis ACL, network access, xác thực/ủy quyền ở ứng dụng và key isolation vẫn cần cấu hình riêng. Prefix chỉ giảm va chạm và làm quản trị dễ hơn.

### 2.2. Một bộ key theo domain

```text
catalog:prod:product:detail:k3:tenant-42:SKU-123
catalog:prod:product:stock:k2:tenant-42:SKU-123
catalog:prod:price:by-sku:k4:tenant-42:SKU-123:VND
catalog:prod:search:result:k5:tenant-42:6e2f...digest
catalog:prod:category:list:k3:tenant-42:electronics:page-1
```

Những key này có thể cần TTL, invalidation và serializer khác nhau. Không dùng chung một cache name/value type chỉ vì tất cả đều liên quan đến sản phẩm.

### 2.3. Key là byte sequence chứ không phải thư mục

Redis không có cây thư mục thực sự ở `catalog:prod:product`. Một thao tác `DEL catalog:prod:product` **không xóa các key con**. Redis chỉ xóa chính key byte tương ứng nếu tồn tại.

Tác vụ tìm key theo prefix dùng `SCAN MATCH` trong phạm vi thích hợp, nhưng đó là **công cụ liệt kê**, không phải thao tác transaction để invalidation hàng loạt.

## 3. Thiết kế khóa không va chạm: canonicalization

Nếu ghép trực tiếp những phần người dùng nhập:

```text
key = tenantId + ":" + productId
```

thì hai cặp sau có thể bị nhập nhằng khi dấu `:` xuất hiện trong thành phần:

```text
tenantId="a:b", productId="c"  -> a:b:c
tenantId="a",   productId="b:c" -> a:b:c
```

Nếu các thành phần không được quy định rõ, **hai identity khác nhau có thể ra cùng key**.

Một key builder cần định nghĩa:

1. **Unicode/case policy:** SKU có phân biệt chữ hoa và chữ thường không? Tenant ID có phải UUID chuẩn hóa không?
2. **Delimiter/escaping:** cho phép dấu `:` trong thành phần hay mã hóa thành phần theo quy tắc có thể đảo ngược?
3. **Null/empty:** `null` có khác chuỗi rỗng hay không?
4. **Độ dài:** giới hạn độ dài input và key; không để request tạo key nhiều MiB.
5. **Ordering:** với filters/search, cùng tập tham số phải cho cùng key dù thứ tự nhập khác.
6. **Versioning:** logic canonicalization thay đổi có cần nâng key schema version không?

### 3.1. Hai chiến lược mã hóa thành phần

**Chiến lược A: validate theo tập ký tự giới hạn**

Nếu tenant/SKU chỉ được chứa `[A-Za-z0-9_-]`:

```text
tenant-42
SKU_123
```

hãy reject thành phần chứa ký tự ngoài hợp đồng. Cách này dễ đọc và tối ưu khi ID thật sự có định dạng như vậy.

**Chiến lược B: mã hóa có tiền tố độ dài**

Nếu ID là chuỗi UTF-8 bất kỳ, một biểu diễn an toàn delimiter là:

```text
len_utf8 + "_" + base64url(utf8_bytes)
```

Ví dụ mã hóa mỗi thành phần riêng, không bao giờ tách bằng `:` bên trong raw input. **Base64 không bảo mật dữ liệu**, chỉ giúp biểu diễn bytes ổn định.

### 3.2. Mã Java cho key builder có validation

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class RedisKey {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");

    private RedisKey() {}

    private static String segment(String input) {
        Objects.requireNonNull(input, "segment");
        if (!ID.matcher(input).matches()) {
            throw new IllegalArgumentException("invalid key segment");
        }
        return input;
    }

    public static String productDetail(
            String environment, String tenantId, String sku) {
        return "catalog:" + segment(environment)
                + ":product:detail:k3:"
                + segment(tenantId) + ":"
                + segment(sku);
    }
}
```

Ví dụ:

```java
String redisKey = RedisKey.productDetail(
        "prod", "tenant-42", "SKU-123");
// catalog:prod:product:detail:k3:tenant-42:SKU-123
```

Đây là code cho **ID có định dạng hạn chế**. Nếu SKU thật có `:`, khoảng trắng hoặc Unicode, đừng âm thầm bỏ ký tự vì như vậy có thể làm hai ID khác nhau thành cùng ID. Phải đổi hợp đồng hoặc dùng encoding rõ ràng.

### 3.3. Chuẩn hóa không đồng nghĩa luôn viết thường

Nếu nguồn phân biệt `SKU-A` và `sku-a`, ép mọi SKU sang lowercase gây **va chạm key** và trả nhầm dữ liệu. Chỉ normalize case khi domain xác nhận identity là case-insensitive.

Tương tự, Unicode NFC/NFKC, trim khoảng trắng hoặc chuẩn hóa URL có thể thay đổi ý nghĩa ID. Canonicalization phải được thống nhất với **hợp đồng định danh của nguồn**, không áp dụng một bộ quy tắc tùy tiện.

## 4. Phạm vi tenant, locale, quyền và phiên bản hiển thị

Một cache key không chỉ chứa ID của bản ghi. Nó phải phản ánh tất cả đầu vào có ảnh hưởng đến **kết quả trả về**.

Ví dụ response chi tiết sản phẩm phụ thuộc:

- Tenant và kho dữ liệu của tenant.
- Locale/ngôn ngữ của nội dung.
- Currency và chính sách làm tròn giá.
- Nhóm quyền/role hoặc scope visibility.
- Bản API/transform nếu schema response khác nhau.
- Chế độ thử nghiệm/feature flag nếu tạo khác biệt trong kết quả.

Một key có thể là:

```text
catalog:prod:product:view:k5:tenant-42:SKU-123:vi-VN:VND:public
```

Nếu response là cá nhân hóa hoặc có quyền riêng từng người, **không** thay `public` bằng giá trị chung khi nội dung phụ thuộc user. Có thể:

1. Đưa **scope quyền đã được chuẩn hóa** vào key nếu có thể kiểm soát cardinality.
2. Cache **phần dữ liệu công khai** và áp quyền riêng sau khi lấy cache.
3. Không cache kết quả nhạy cảm ở tầng dùng chung nếu khó đảm bảo cách ly.

### 4.1. Nguy cơ tenant leakage

```text
product:SKU-123
```

có thể gây sai nếu tenant A và tenant B có cùng SKU nhưng giá/chính sách khác nhau. Redis không biết `tenantId` từ request; reader phải xây key đúng và validation dữ liệu cần kiểm tra phạm vi khi parse.

**Không đưa raw access token, session cookie, email, số điện thoại hoặc dữ liệu nhạy cảm vào key.** Key có thể xuất hiện trong log, trace, memory diagnostics, SCAN, monitor và backup theo quyền truy cập hệ thống.

### 4.2. Hash không tự ẩn PII

Với một tập input nhỏ/dễ đoán, `SHA-256(email)` hoặc `SHA-256(phone)` vẫn có thể bị dò từ từ điển. Nếu thật sự cần ánh xạ một identity nhạy cảm sang key, cân nhắc **HMAC với secret được quản lý**, rotation key và chính sách audit; tốt hơn nữa là dùng **opaque ID** do nguồn cấp.

Không nhầm một digest dùng để làm ngắn query key với một cơ chế ẩn danh dữ liệu.

## 5. Key cho query, filters, search và phân trang

Nếu một query result phụ thuộc nhiều tham số, ghép raw query string dễ tạo khóa không ổn định.

Hai yêu cầu sau có thể tương đương:

```text
?category=phone&sort=price_asc&page=1&brand=A&brand=B
?brand=B&brand=A&page=1&sort=price_asc&category=phone
```

Nếu thứ tự brand **không mang ý nghĩa nghiệp vụ**, canonicalization nên đưa chúng về cùng biểu diễn. Nhưng nếu thứ tự filter là quan trọng, không được tự sắp xếp.

Một logical query identity nên bao gồm:

```json
{
  "tenantId": "tenant-42",
  "categoryId": "phone",
  "brandIds": ["A", "B"],
  "sort": ["price", "asc"],
  "page": 1,
  "pageSize": 20,
  "locale": "vi-VN",
  "currency": "VND",
  "visibility": "public",
  "searchIndexVersion": 17
}
```

Trước khi hash:

1. Chọn field có ảnh hưởng kết quả; đưa vào đầy đủ.
2. Chuẩn hóa loại dữ liệu: number, boolean, null, string và timezone.
3. Sắp xếp **field name** nhất quán.
4. Sắp xếp các tập hợp **chỉ khi thứ tự không có ý nghĩa**.
5. Chuẩn hóa default values, phân trang và cursor.
6. Serialize bản canonical bằng encoder ổn định sang UTF-8.
7. Tính digest và gắn với key schema version.

Key vật lý ví dụ:

```text
catalog:prod:search:result:k5:tenant-42:sha256-9f3a...
```

Digest của query canonical dùng để **rút ngắn key và tránh ký tự đặc biệt**, không thay kiểm tra collision policy và security. Với SHA-256 đầy đủ, khả năng va chạm ngẫu nhiên rất nhỏ; nếu cắt ngắn digest cần tính độ dài đủ cho số lượng key kỳ vọng và mức rủi ro chấp nhận.

### 5.1. Ví dụ Java tính digest từ canonical bytes

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class QueryKeyDigest {
    public static String sha256Hex(String canonicalJson) {
        try {
            byte[] input = canonicalJson.getBytes(StandardCharsets.UTF_8);
            byte[] digest = MessageDigest
                    .getInstance("SHA-256")
                    .digest(input);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
```

`HexFormat` yêu cầu Java phiên bản hỗ trợ (chẳng hạn Java 17). Hàm này **không tự tạo canonical JSON**; nếu input JSON có field order hoặc encoding khác nhau, digest vẫn khác. Phải chuẩn hóa từ dữ liệu cấu trúc trước khi gọi.

### 5.2. Key cardinality và “cache những gì?”

Search query với từ khóa tự do, hàng trăm filter, page/cursor bất tận có thể tạo hàng triệu key chỉ được đọc một lần. Dù serialization tốt, hit rate thấp khiến cache chiếm RAM và đẩy hot keys ra.

Cần:

- Giới hạn số trang, page size, thời gian sống và kích thước kết quả.
- Không cache truy vấn quá hiếm/giá trị quá lớn nếu không có lợi.
- Dùng `maximumSize` ở Caffeine L1 và eviction policy phù hợp ở Redis L2.
- Đo distinct keys, hit rate theo query class và memory/eviction.
- Invalidation theo group/generation khi query membership/rank đổi, không dựa vào xóa từng key theo pattern.

## 6. Redis Cluster: hash tags và ranh giới nguyên tử

Redis Cluster chia các key vào hash slot. Với nhiều lệnh đa key hoặc script Lua cần thao tác nguyên tử trên **nhiều key**, các key liên quan thường phải thuộc **cùng hash slot**.

Redis dùng phần nằm giữa cặp dấu ngoặc nhọn hợp lệ `{...}` làm **hash tag** khi tính slot. Ví dụ cho một aggregate sản phẩm:

```text
catalog:prod:product:{tenant-42:SKU-123}:data
catalog:prod:product:{tenant-42:SKU-123}:meta
catalog:prod:product:{tenant-42:SKU-123}:lock
```

Các key trên cùng dùng tag `tenant-42:SKU-123`, nên cùng slot theo quy tắc Redis Cluster. Điều này có thể hỗ trợ script so `sourceVersion` trong metadata rồi cập nhật data trong cùng slot.

### 6.1. Khi nào nên dùng hash tag?

- Một nhóm key thật sự có nhu cầu cập nhật/đọc nguyên tử theo **một aggregate**.
- Một script Redis cần kiểm tra generation và payload theo key cùng đối tượng.
- Các thao tác multi-key có hợp đồng hỗ trợ trong cùng slot.
- Muốn định vị rõ phạm vi tài nguyên được phối hợp.

### 6.2. Không gom toàn bộ key vào một hash tag toàn cục

```text
catalog:prod:{all}:product:SKU-1
catalog:prod:{all}:product:SKU-2
catalog:prod:{all}:product:SKU-999999
```

Tất cả có thể bị dồn vào **một slot**, tạo hot shard và giảm khả năng phân tải cluster. Chỉ co-locate **nhóm nhỏ thật sự cần thao tác chung**, không gom toàn bộ namespace vì “tiện viết Lua”.

### 6.3. Key schema thay đổi có thể ảnh hưởng topology

Đổi:

```text
product:{tenant-42:SKU-123}:data
```

thành:

```text
product:{tenant-42}:SKU-123:data
```

là thay đổi lớn: mọi product của một tenant cùng slot, có thể tạo hotspot. Key naming không chỉ là kiểu chữ; nó ảnh hưởng **định tuyến, độ cân bằng, latency và khả năng thực hiện multi-key atomic operations**.

### 6.4. Lua và nhiều key

Script cần khai báo các key thao tác qua `KEYS` theo hợp đồng Redis; không tự xây tên Redis key động từ `ARGV` để lén thao tác cross-slot. Trong Redis Cluster, hãy thử nghiệm key-slot và lỗi `CROSSSLOT` của chính topology đang dùng.

Ngay cả khi Redis thực thi atomic trong một slot, đó **không phải transaction xuyên database, broker, JVM Caffeine và Redis**.

## 7. Chọn kiểu dữ liệu Redis theo nhu cầu cập nhật

Redis hỗ trợ nhiều cấu trúc. Serializer và key schema phải xét **loại Redis value** đang được lưu.

| Redis type | Ví dụ cache | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **String** | Một DTO JSON/Protobuf hoàn chỉnh | `GET`/`SET` đơn giản, thay snapshot nguyên khối | Muốn đổi một trường thường phải serialize lại toàn payload |
| **Hash** | Metadata hoặc trường của một aggregate | `HGET`/`HMGET`/`HSET` theo field, dễ so version riêng | Nhiều field/call có thể tạo snapshot không nhất quán nếu cập nhật rời rạc |
| **Set** | Tập ID thuộc nhóm hoặc reverse dependency | Membership `SISMEMBER`, union/intersection | Không có thứ tự; phải kiểm soát cardinality/TTL |
| **Sorted Set** | Ranking/top-N hoặc điểm ưu tiên | Range theo score/rank, cập nhật score | Score ordering và freshness thay đổi cần invalidation hợp lý |
| **List/Stream** | Hàng đợi hoặc sự kiện liên quan | Cơ chế thao tác theo cấu trúc | Không mặc định là nơi lưu snapshot cache đơn giản |

### 7.1. Một String JSON hay nhiều field Hash?

**String snapshot**:

```text
SET catalog:prod:product:detail:k3:tenant-42:SKU-123
    <serialized ProductEnvelope>
    EX 300
```

Ưu điểm: một `GET` đọc **một snapshot payload**; một `SET` thay toàn value. Thích hợp khi reader thường cần toàn DTO.

**Hash**:

```text
HSET catalog:prod:price:{tenant-42:SKU-123}:data
     sourceVersion 42
     priceMinor 1090000
     currency VND
PEXPIRE catalog:prod:price:{tenant-42:SKU-123}:data 300000
```

Ưu điểm: có thể đọc trường riêng, dùng Lua so version trong Hash. Nhưng nếu `HSET` và `PEXPIRE` là hai command riêng, có **khoảng trung gian** khi client crash. Nếu atomicity của payload + version + TTL là yêu cầu bắt buộc, dùng script/transaction phù hợp.

**Lưu ý TTL:** một Hash vẫn là một Redis key. TTL ở cấp key là mô hình đơn giản, phổ biến và dễ quản lý; tính năng expiration cấp field phụ thuộc phiên bản Redis, vì vậy không giả định mọi môi trường hỗ trợ hoặc nên dùng field TTL.

### 7.2. Không suy Redis Hash luôn rẻ bộ nhớ hơn JSON String

Một Hash nhỏ có thể có cách mã hóa tiết kiệm trong Redis tùy ngưỡng/cấu hình, nhưng field name, kiểu dữ liệu, overhead và access pattern quyết định chi phí. Hãy benchmark **bytes/value, memory usage, CPU serialize, số lệnh và network round-trip**.

Chọn kiểu Redis theo **đường đọc/ghi thực**, không chỉ độ tiện khi debug bằng `redis-cli`.

## 8. TTL, eviction và key lifecycle là phần của key contract

Một key schema hoàn chỉnh nên ghi rõ:

- **Chủ sở hữu và người đọc:** service nào được phép ghi, service nào chỉ đọc?
- **Key builder:** cách tạo identity và cách xử lý input không hợp lệ.
- **Redis type/serializer:** String JSON, Hash fields hay binary.
- **TTL:** thời điểm bắt đầu, hard freshness deadline và xử lý negative result.
- **Max size/value budget:** kết quả lớn có được cache không?
- **Invalidation:** sự kiện nào làm key không còn hợp lệ?
- **Version:** keySchemaVersion và payload schemaVersion thay đổi thế nào?
- **Observability:** hit/miss, size, stale, codec errors.
- **Migration:** lúc deploy phiên bản mới, entry cũ được xử lý ra sao?

### 8.1. Ghi value kèm TTL trong một thao tác

Với Redis String:

```redis
SET catalog:prod:product:detail:k3:tenant-42:SKU-123 "{\"schemaVersion\":3,\"sourceVersion\":42}" EX 300
```

Đây là ví dụ lệnh Redis String có **TTL 300 giây gắn với cùng thao tác SET**. Trong ứng dụng thật, payload nên được serializer tạo và truyền như parameter, không tự ghép JSON/quote trong string lệnh.

Nếu client dùng `SET key value` rồi `EXPIRE key 300` ở lệnh riêng và crash giữa chừng, key có thể được tạo **không có TTL**, tồn tại lâu ngoài dự kiến. Ưu tiên lệnh/set API có TTL nguyên tử hoặc transaction/Lua phù hợp.

### 8.2. Đọc không nên vô tình gia hạn tuổi nguồn

Lệnh `GET` thông thường không tự reset TTL. Nếu ứng dụng dùng `GETEX` để lấy kèm cập nhật expiry, đó là **một quyết định gia hạn TTL** cần có hợp đồng rõ. Không biến mỗi cache hit thành việc đặt lại full TTL nếu data phải hết hạn theo hard freshness từ source commit.

Tương tự, copy value Redis L2 lên Caffeine L1 bằng TTL đầy đủ có thể kéo dài tuổi dữ liệu nếu không mang theo deadline/version nguồn.

### 8.3. Capacity eviction độc lập với TTL

Redis có thể evict entry khi chính sách `maxmemory` gây áp lực, dù TTL còn dài. Chọn policy như các biến thể `allkeys-*` hoặc `volatile-*` ảnh hưởng tập key có thể bị evict theo cấu hình; không suy rằng Redis luôn giữ entry tới đúng expiry.

Khi Redis đang dùng chung nhiều workload, một cache namespace có thể chịu ảnh hưởng của entry từ namespace khác nếu chia cùng memory pool.

### 8.4. TTL không phải bảo đảm đúng đắn ngay sau cập nhật

Giá v41 còn TTL 5 phút có thể sai từ lúc DB commit v42. Cần event invalidation, sourceVersion/generation hoặc revalidation theo hợp đồng. TTL là **giới hạn thời gian dự kiến**, không phải giao thức consistency đa hệ thống.

## 9. Invalidation theo namespace, group và version

Giả sử Product `SKU-123` đổi giá. Ngoài detail key có thể cần làm mất hiệu lực:

```text
catalog:prod:product:detail:k3:tenant-42:SKU-123
catalog:prod:price:by-sku:k4:tenant-42:SKU-123:VND
catalog:prod:search:result:k5:tenant-42:<digest>
catalog:prod:category:list:k3:tenant-42:electronics:page-1
```

Đường invalidation phải biết **những cache key phụ thuộc dữ liệu nguồn**, không chỉ xóa detail key.

### 9.1. Không dùng `KEYS prefix*` như giải pháp invalidation mặc định

`KEYS` tìm toàn keyspace một cách có thể gây ảnh hưởng mạnh trên Redis bận. `SCAN` phù hợp hơn để **liệt kê dần với cursor**, nhưng:

- `SCAN` không đảm bảo một “snapshot cố định” của keyspace khi có writer đồng thời.
- Có thể trả trùng; code cần chấp nhận duplicate.
- `COUNT` là gợi ý, không phải số item bảo đảm mỗi lần.
- Lặp quét trên nhiều shard/cluster cần xử lý topology.
- Liệt kê rồi xóa không phải một transaction, không giải quyết stale refill nếu writer cũ ghi lại.

Không nên thiết kế cơ chế correctness bắt buộc phải hoàn thành xóa hàng triệu key qua pattern scan trong một tích tắc.

### 9.2. Generation/group namespace

Với query result rất nhiều biến thể:

```text
Control: catalog:prod:search:tenant-42:category-electronics:generation = 18
Data:    catalog:prod:search:k5:tenant-42:category-electronics:g18:<digest>
```

Sau invalidation, tăng generation theo giao thức idempotent, reader chỉ tìm thế hệ mới. Key thế hệ cũ sẽ hết TTL hoặc được dọn an toàn.

**Giới hạn:** generation phải được đọc nhất quán theo freshness SLA; reset hoặc mất control key có thể làm reader trỏ lại thế hệ cũ. Mọi event cập nhật trùng không nên `INCR` vô hạn và cần chống race giữa loader với invalidation.

### 9.3. Key version khác sourceVersion

Cần phân biệt ít nhất ba số:

| Field | Ví dụ | Định nghĩa |
| --- | --- | --- |
| `keySchemaVersion` | `k3` trong tên key | Phiên bản **cách đặt tên/phạm vi key** |
| `payload.schemaVersion` | `3` | Phiên bản **định dạng payload/DTO** |
| `sourceVersion` | `42` | Thứ tự cập nhật được **nguồn dữ liệu** bảo đảm |
| `generation` | `18` | Thế hệ cache/group phục vụ invalidation |

Không dùng `schemaVersion=3` để khẳng định dữ liệu mới hơn `sourceVersion=42`. Một payload v3 có thể chứa data nguồn rất cũ.

## 10. Serialization: Redis lưu bytes, ứng dụng sở hữu schema

**Serialization** biến dữ liệu có kiểu trong ứng dụng thành chuỗi bytes để lưu Redis. **Deserialization** phải xác nhận bytes là đúng type/schema trước khi đưa vào business logic.

```text
ProductSnapshot (Java)
       |
       v
serialize(codec, schema)
       |
       v
Redis bytes (key-value)
       |
       v
deserialize + validate
       |
       v
ProductSnapshot (Java ở pod khác hoặc phiên bản mới)
```

Các câu hỏi cần trả lời:

1. Payload có được đọc từ **Java và các ngôn ngữ khác** không?
2. Có cần debug trực tiếp trong Redis không?
3. Value trung bình và p95/p99 lớn bao nhiêu?
4. Schema có thay đổi khi rolling deployment không?
5. Khi trường bị thêm, đổi tên, đổi kiểu, parser cũ phải làm gì?
6. Có dữ liệu nhạy cảm/đối tượng không đáng tin trong payload không?
7. Serializer có tạo object kiểu tùy ý từ input không? Có giới hạn kích thước/depth không?
8. Khi giải mã lỗi, ứng dụng **bỏ cache rồi fallback có kiểm soát** hay fail closed?

Không chọn serializer chỉ vì một lệnh code cấu hình ngắn. Serializer là **hợp đồng giao tiếp giữa các phiên bản ứng dụng**.

## 11. So sánh các định dạng thường gặp

| Định dạng | Ưu điểm | Hạn chế/cảnh báo | Phù hợp |
| --- | --- | --- | --- |
| **Chuỗi UTF-8** | Rất đơn giản; `GET`/`SET` | Không đủ cho aggregate nhiều trường nếu không có quy ước | Counter, flag, opaque ID |
| **JSON UTF-8** | Dễ đọc/debug, đa ngôn ngữ, schema linh hoạt | Kích thước lớn hơn một số binary codec; cần hợp đồng kiểu/precision | DTO cache phổ thông |
| **Protocol Buffers** | Schema định nghĩa rõ, compact, đa ngôn ngữ | Cần quản lý `.proto`, version và khả năng debug thấp hơn | Value lớn/high QPS, multi-language |
| **MessagePack/CBOR** | Biểu diễn nhị phân gọn, hỗ trợ dữ liệu cấu trúc | Cần chọn codec và quy tắc tương thích giữa thư viện | Payload nhiều, ưu tiên giảm bytes |
| **Redis Hash fields** | Đọc/sửa field riêng, dễ xem trực tiếp | Không phải serializer object tự do; phải quản lý field schema/atomicity | Aggregate nhỏ, version metadata |
| **Native Java serialization** | Có vẻ tiện cho object Java | Ràng buộc vào Java/class/serialVersionUID, có rủi ro an toàn khi deserialize dữ liệu không tin cậy | Thường nên tránh cho shared Redis cache |

### 11.1. JSON không tự bảo đảm tương thích

Ví dụ payload cũ:

```json
{"id":"SKU-123","price":1090000}
```

Payload mới:

```json
{"id":"SKU-123","priceMinor":1090000,"currency":"VND","schemaVersion":3}
```

Nếu reader mới chỉ tìm `priceMinor` mà không có bước migration/default, nó có thể đọc sai payload cũ. Nếu reader cũ không chấp nhận field mới hoặc không hiểu đổi đơn vị, nó cũng có thể lỗi.

**Có thể đọc được JSON không đồng nghĩa hiểu đúng ý nghĩa nghiệp vụ.** Những thay đổi về unit/currency/nullable/default có thể nguy hiểm hơn thay đổi field name.

### 11.2. Binary codec không tự có versioning an toàn

Protocol Buffers hỗ trợ tiến hóa schema khi tuân thủ quy tắc field number và compatibility, nhưng nếu đổi ý nghĩa field hoặc tái sử dụng field number sai, reader vẫn có thể hiểu nhầm.

Với mọi codec, cần **contract tests** giữa phiên bản cũ/mới và một kế hoạch rollout.

### 11.3. JSON vs binary: chọn bằng workload

Nếu payload 500 bytes và Redis network latency 2 ms, việc tiết kiệm 100 bytes có thể không mang lại tác động đáng kể cho một request. Nếu 100.000 calls/giây với value 100 KiB, binary codec/compression có thể giảm network đáng kể.

Đo **end-to-end serialization CPU, heap allocations, network bytes, Redis memory, p95/p99** và độ khó vận hành. Không suy binary luôn nhanh trong mọi tình huống.

## 12. Payload envelope có version, freshness và metadata

Một cách thiết kế là tách **envelope chung** và **payload nghiệp vụ**:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:05:00Z",
  "status": "FOUND",
  "payload": {
    "sku": "SKU-123",
    "priceMinor": 1090000,
    "currency": "VND",
    "name": "Bàn phím cơ"
  }
}
```

Các field nên có hợp đồng rõ:

- `schemaVersion`: reader biết cách parse payload.
- `sourceVersion`: thứ tự cập nhật **theo cùng entity và nguồn**.
- `sourceUpdatedAt`: timestamp do nguồn phát (nếu đáng tin), không phải giờ Redis ghi.
- `validUntil`: giới hạn độ mới/hard deadline theo nghiệp vụ nếu có.
- `status`: FOUND, NOT_FOUND hoặc một trạng thái giá trị rõ ràng.
- `payload`: value đúng schema cho type này.

### 12.1. NOT_FOUND không phải null và không phải timeout

Ví dụ negative cache:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 55,
  "status": "NOT_FOUND",
  "validUntil": "2026-12-05T03:00:20Z",
  "payload": null
}
```

`NOT_FOUND` chỉ hợp lệ nếu nguồn xác nhận item không tồn tại. `SOURCE_TIMEOUT`, `RATE_LIMITED`, `PERMISSION_DENIED` không thể âm thầm coi là NOT_FOUND; nếu làm vậy cache có thể trả kết quả sai và che sự cố nguồn.

### 12.2. Kiểu tiền, thời gian và số nguyên

- **Tiền:** ưu tiên `priceMinor` bằng integer theo đơn vị tiền tệ hoặc decimal string có scale rõ, không dùng số thực nhị phân không kiểm soát cho tính toán giao dịch.
- **Timestamp:** ISO 8601 có timezone hoặc epoch millis/nanos với đơn vị và UTC rõ ràng.
- **Source version:** nếu dùng số nguyên 64-bit, reader JavaScript có thể không biểu diễn chính xác mọi giá trị trên `2^53-1`; xác định contract trước khi serialize.
- **Nullable:** phân biệt trường vắng mặt, field null, zero và “không biết” khi cần.
- **Enum:** khi reader gặp giá trị enum mới phải có fallback hoặc fail-safe hợp đồng.
- **Collections:** phân biệt ordered list và unordered set; không tự sort danh sách có thứ tự nghiệp vụ.

### 12.3. Không dùng tên class Java làm hợp đồng public

Payload chứa tên class đầy đủ như `com.company.internal.ProductPrice$V3` sẽ gắn cache vào package/refactor Java và có thể nguy hiểm nếu parser dùng polymorphic type resolution quá rộng. Ưu tiên **schema/type ID được allowlist**, hoặc serializer được định kiểu sẵn cho từng cache.

## 13. Java: serialize JSON với DTO xác định và StringRedisTemplate

Ví dụ Java dưới đây dùng Spring Data Redis `StringRedisTemplate` và Jackson `ObjectMapper` cho **một kiểu value cố định**. Tên key được tạo từ một hàm canonical; serializer lưu JSON text UTF-8. Đây là code minh họa, cần bổ sung imports/dependencies, exception mapping, timeout, metrics và kiểm tra cấu hình dự án.

### 13.1. DTO bất biến cho cache

```java
public record ProductCacheValue(
        int schemaVersion,
        long sourceVersion,
        String tenantId,
        String sku,
        long priceMinor,
        String currency,
        long validUntilEpochMillis
) {}
```

Thiết kế này tránh lưu object graph tùy ý của ORM. `priceMinor` và `validUntilEpochMillis` có kiểu/đơn vị rõ; trước khi cache phải xác minh DTO được tạo từ **payload + version của cùng snapshot nguồn**.

### 13.2. Adapter đọc/ghi

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductRedisCache {
    private static final int SCHEMA = 3;

    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final Clock clock;

    public ProductRedisCache(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            Clock clock) {
        this.redis = redis;
        this.mapper = mapper;
        this.clock = clock;
    }

    public Optional<ProductCacheValue> read(
            String environment, String tenantId, String sku) {
        String key = RedisKey.productDetail(
                environment, tenantId, sku);
        String json = redis.opsForValue().get(key);

        if (json == null) {
            return Optional.empty();
        }

        try {
            ProductCacheValue value = mapper.readValue(
                    json, ProductCacheValue.class);

            if (value.schemaVersion() != SCHEMA
                    || !tenantId.equals(value.tenantId())
                    || !sku.equals(value.sku())
                    || value.validUntilEpochMillis() <= clock.millis()) {
                return Optional.empty();
            }
            return Optional.of(value);
        } catch (JsonProcessingException | IllegalArgumentException error) {
            // Metric decode_error; fallback nguồn theo chính sách.
            // Không DEL bừa vì key có thể vừa được writer mới thay.
            return Optional.empty();
        }
    }

    public boolean write(
            String environment, ProductCacheValue value)
            throws JsonProcessingException {

        if (value.schemaVersion() != SCHEMA) {
            throw new IllegalArgumentException("unsupported schema");
        }

        long remainingMs = value.validUntilEpochMillis() - clock.millis();
        if (remainingMs <= 0) {
            return false;
        }

        long ttlMs = Math.min(300_000L, remainingMs);
        String key = RedisKey.productDetail(
                environment, value.tenantId(), value.sku());

        String json = mapper.writeValueAsString(value);
        redis.opsForValue().set(key, json, Duration.ofMillis(ttlMs));
        return true;
    }
}
```

**Điều ví dụ bảo vệ:**

- Key có schema version, tenant và SKU.
- Reader parse một DTO cụ thể, kiểm tra schema, identity và hard deadline.
- TTL Redis không vượt remaining hard deadline (tối đa 5 phút trong ví dụ).
- Lỗi giải mã không được tự xem là NOT_FOUND; adapter báo miss/fallback để tầng trên quyết định.
- Không xóa entry mù quáng khi parse lỗi vì một writer khác có thể vừa ghi bản mới.

**Điều ví dụ chưa bảo vệ:**

- `write` hiện là **SET không so sourceVersion**. Một loader v41 hoàn tất sau v42 vẫn có thể ghi lùi nếu có nhiều writer. Cần conditional publish/Lua/versioned keys nếu yêu cầu chống stale refill.
- `read` coi JSON decode failure như empty để minh họa fallback, nhưng production cần metric/alert và có thể chọn fail closed cho dữ liệu nhạy cảm.
- Không giới hạn kích thước JSON, độ sâu hoặc số lượng cache key; phải thêm admission limits.
- Redis timeout/connection failure không thuộc `JsonProcessingException`, cần phân loại và xử lý riêng trong tầng gọi.
- Nếu dữ liệu cá nhân hóa theo role/locale/currency, các scope này phải có trong key và/hoặc được xác minh khi đọc.
- Đoạn mã dựa trên Java có hỗ trợ records và Jackson hỗ trợ deserialize records; xác minh phiên bản thực tế. `ObjectMapper` cần cấu hình nhất quán và không đổi cấu hình giữa các thread trong lúc chạy.

### 13.3. Khi nào phải so version nguyên tử?

Nếu các writer cùng key có thể nạp snapshot nguồn ngoài thứ tự:

```text
T1 Loader A đọc v41, xử lý chậm
T2 Source commit v42
T3 Loader B đọc và SET v42
T4 Loader A SET v41
```

Dùng `SET` không điều kiện sẽ cho v41 thay v42. Với Redis Hash chứa `sourceVersion` và `payload`, có thể dùng Lua **so phiên bản rồi ghi** nguyên tử. Nhưng khi key đã bị DEL/evict, sourceVersion trong data key mất; nếu yêu cầu ngăn stale refill sau invalidation cần generation/tombstone/watermark đáng tin riêng.

Serialization và key contract **không thay cho giao thức consistency**.

## 14. Spring Cache và RedisCacheManager: kiểm soát serializer tường minh

`@Cacheable` có thể được dùng với Redis, nhưng key prefix/value serializer thực sự do `CacheManager` quyết định.

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductCacheValue find(String tenantId, String sku) {
    return repository.loadProductCacheValue(tenantId, sku);
}
```

Nếu cùng cache name có key generator khác nhau giữa các service, nhiều phiên bản code có thể ghi/đọc lệch namespace. Cần **test key vật lý thực được sinh ra** thay vì suy đoán từ annotation.

### 14.1. Ví dụ config một cache value type

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Bean
RedisCacheManager redisCacheManager(
        RedisConnectionFactory connectionFactory) {

    RedisCacheConfiguration productConfig =
            RedisCacheConfiguration.defaultCacheConfig()
            .computePrefixWith(name -> "catalog:prod:"
                    + name + ":k3:")
            .serializeKeysWith(
                    RedisSerializationContext.SerializationPair
                    .fromSerializer(new StringRedisSerializer()))
            .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                    .fromSerializer(
                        new Jackson2JsonRedisSerializer<>(
                            ProductCacheValue.class)))
            .entryTtl(Duration.ofMinutes(5));

    return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                    Map.of("product-detail", productConfig))
            .build();
}
```

Đây là **một ví dụ định hướng cấu hình**, phụ thuộc API của phiên bản Spring Data Redis/Jackson đang dùng. Code thực cần bổ sung `@Configuration` phù hợp, cấu hình Redis connection, key conversion và kiểm tra generated key đúng như mong muốn.

**Các điểm phải xác minh:**

- Prefix tùy chỉnh sẽ được ghép với **cache name** và key do Spring tạo; không đồng nhất với hàm `RedisKey.productDetail` ở mục trước nếu bạn không thiết kế chúng tương ứng.
- Serializer `ProductCacheValue` được định kiểu cụ thể; **không dùng global serializer đó cho mọi cache type**. Cache query/list có thể cần serializer riêng.
- Cấu hình `entryTtl(5m)` là TTL **từ lúc Redis cache entry được ghi**, không tự bảo đảm remaining hard freshness khi value từ nguồn đã cũ. Nếu cần TTL per-entry, cân nhắc đường ghi tùy biến hoặc cơ chế hỗ trợ phù hợp.
- Khi rolling deploy, reader cũ có thể không hiểu payload mới; prefix/key schema version và migration phải phối hợp với serializer.
- Không mặc định cấu hình nhiều cache name là **L1 Caffeine → L2 Redis**. Spring Cache abstraction cần adapter/đường điều phối cụ thể nếu muốn cache đa tầng.
- Với proxy Spring, self-invocation có thể bỏ qua interceptor, khiến cache hit/miss không như dự kiến.

### 14.2. Vì sao tránh native Java deserialization cho shared cache?

Các serializer dựa trên Java object serialization có thể:

- Gắn bytes với tên class, version/`serialVersionUID` và cấu trúc nội bộ Java.
- Khó đọc từ ngôn ngữ khác, khó debug khi deploy nhiều version.
- Mang rủi ro bảo mật khi deserialize dữ liệu không đáng tin, nhất là cho phép object type tùy ý.

Ưu tiên DTO/value schema rõ, serializer có allowlist type và hạn chế polymorphic unsafe. **Không bật Jackson default typing diện rộng** chỉ để parse một cache chứa nhiều class mà không đánh giá rủi ro.

### 14.3. Khi một cache có nhiều value type

Một số đội lưu product detail, price, list và error marker cùng một cache name. Điều này dễ gây lỗi kiểu và schema. Nên:

- Tách cache name theo domain/type và chính sách TTL.
- Dùng envelope chứa `typeId` thuộc allowlist và `schemaVersion` nếu thật sự cần nhiều kiểu.
- Không deserialize vào `Object.class` rồi tin một trường `@class` do Redis bytes cung cấp.
- Nếu codec cho nhiều ngôn ngữ, chọn schema registry/contract tests rõ ràng.

## 15. Quản lý schema evolution và triển khai cuốn chiếu

Giả sử đang chạy `k2` với JSON schema v2, rồi muốn chuyển sang `k3` và schema v3. Trong rolling deploy, pod cũ và mới có thể cùng tồn tại.

### 15.1. Các loại thay đổi

| Thay đổi | Có thể tương thích? | Chiến lược |
| --- | --- | --- |
| Thêm field JSON không bắt buộc | Có thể, nếu reader cũ bỏ qua unknown fields | Test reader cũ/new và default behavior |
| Đổi tên field `price` thành `priceMinor` | Không mặc định | Version mới, migration/dual-read rõ |
| Đổi unit từ đồng sang xu | Nguy hiểm nếu không có version/đơn vị | Đổi schema, contract mới |
| Đổi type String sang Hash | Không | Key namespace version mới |
| Đổi key delimiter/canonicalization | Không | `keySchemaVersion` mới |
| Đổi TTL của view/query | Có thể nhưng entry cũ vẫn theo TTL trước | Kế hoạch invalidation/transition |
| Nâng Protobuf schema | Có thể theo quy tắc tương thích | Golden samples và compatibility test |
| Đổi tenant scope | Có rủi ro cách ly | Namespace mới, không tiếp tục dùng key cũ mù quáng |

### 15.2. Phương án thay namespace có kiểm soát

```text
Giai đoạn A: pod cũ -> đọc/ghi k2
Giai đoạn B: pod mới -> đọc/ghi k3 (cold cache ban đầu)
Giai đoạn C: rolling deploy hoàn tất
Giai đoạn D: k2 tự hết TTL hoặc được dọn an toàn
```

Ưu điểm: pod cũ không đọc nhầm value type mới. Nhược điểm: k3 bị lạnh ban đầu và có thể tăng origin QPS; cần single-flight, rate limiter, prewarm có kiểm soát và Redis capacity headroom.

### 15.3. Dual-read có điều kiện

Một ứng dụng mới có thể thử k3 rồi đọc k2 để giảm cold start **chỉ khi** reader k2 tương thích và dữ liệu đáp ứng độ mới/tenant/permission. Khi nâng k2 lên k3:

1. Decode old payload bằng **codec cũ được định nghĩa rõ**.
2. Kiểm tra schema/sourceVersion và hard deadline.
3. Chuyển sang DTO mới bằng transform có kiểm soát.
4. Ghi k3 với remaining TTL, không cấp mới tuổi nguồn.
5. Không ghi lùi so với một value k3 mới hơn có thể đã xuất hiện song song.

Không dual-read mù quáng khi đổi đơn vị giá, quyền truy cập hoặc key scope; trong trường hợp không chứng minh được compatibility, chấp nhận cold miss có giới hạn.

### 15.4. Không để old key sống vô hạn

Sau migration, các namespace cũ cần TTL và kế hoạch cleanup. Không dùng `KEYS k2:*` trên production lớn để xóa đồng loạt không kiểm soát. Nếu muốn cleanup nền, dùng SCAN theo batch/rate và chính sách an toàn, hoặc chờ key cũ hết TTL.

Theo dõi memory/old-key count để migration không làm Redis vượt `maxmemory`.

## 16. Serialization payload lớn: compression và allocation

Một số cache chứa search result dài. Khi value lớn, codec và compression ảnh hưởng:

- **Redis used memory:** value bytes + overhead key/data structure.
- **Network bytes:** truyền giữa pod và Redis.
- **CPU:** serialize, deserialize, compress, decompress.
- **Heap allocations:** byte arrays, JSON strings, DTO objects.
- **p95/p99:** latency tail khi GC, network hoặc CPU bão hòa.

### 16.1. Chiến lược compression

Có thể nén payload vượt một ngưỡng (ví dụ nhiều KiB) khi đo được lợi ích. Nhưng phải có **format marker/codec version** rõ để decoder biết cách giải nén.

```text
value bytes:
  magic + codecVersion + compressionFlag + compressedPayload
```

Không dựa vào việc “bytes trông giống gzip” để suy toàn bộ hợp đồng. Khi codec thay đổi, reader cũ phải có đường xử lý; nếu không, đổi namespace.

### 16.2. Bẫy size và zip bomb

Đừng decompress bytes không tin cậy mà không giới hạn output size/depth. Một payload nhỏ được nén có thể mở rộng rất lớn, gây OOM. Cần:

- Giới hạn raw value bytes trước deserialize.
- Giới hạn số bytes sau decompress.
- Giới hạn JSON depth, collection length và kích thước string.
- Timeout/CPU budget cho decoder.
- Báo metric `decode_error` và circuit breaker phù hợp.

### 16.3. Một ước tính kích thước thô

Giả sử có 500.000 entries; key trung bình 75 bytes:

```text
JSON payload trung bình = 350 bytes
Raw key+value/entry     = 75 + 350 = 425 bytes
500.000 × 425           = 212.500.000 bytes ≈ 212,5 MB
```

Nếu binary payload giảm còn 160 bytes:

```text
Raw key+value/entry     = 75 + 160 = 235 bytes
500.000 × 235           = 117.500.000 bytes ≈ 117,5 MB

Chênh lệch raw bytes      = 95 MB, giảm khoảng 44,7%
```

**Đây chỉ là tính raw key/value bytes**, chưa gồm Redis object overhead, allocator fragmentation, expiry metadata, replication buffers, persistence, TCP và các cấu trúc phụ. Không dùng con số 117,5 MB làm dự báo chính xác `used_memory`. Cần đo bằng workload thực.

## 17. An toàn dữ liệu và quyền truy cập

Thiết kế key/value không thể tách khỏi security.

### 17.1. Không chứa bí mật trong tên key

Tránh:

```text
catalog:prod:user:alice@example.com:token:eyJhbGci...
```

Key dễ lộ trong:

- Debug/log/error message và trace.
- `SCAN`, monitor hoặc công cụ hỗ trợ vận hành.
- Backup, snapshot và quyền truy cập Redis.
- Metrics cardinality cao nếu logging sai.

Dùng opaque resource ID và scope chuẩn. Ngay cả khi Redis nằm trong private network, vẫn phải xét quyền/ACL và chính sách retention.

### 17.2. Value cũng là dữ liệu phải bảo vệ

Nếu payload chứa PII, session hoặc entitlement, phải kiểm soát:

- Redis ACL/TLS/network isolation phù hợp.
- Quyền đọc/ghi theo service/tenant, data minimization.
- TTL và chính sách purge khi xóa dữ liệu cá nhân.
- Mã hóa dữ liệu nhạy cảm nếu threat model yêu cầu; key encryption/rotation hợp đồng.
- Không log toàn payload khi deserialization lỗi.
- Không đưa thông tin nhạy cảm vào exception message hoặc metric label.

Serialization binary hoặc base64 **không phải encryption**.

### 17.3. Decoder chỉ chấp nhận schema đã biết

Một cache payload không được tự chọn class Java tùy ý để instantiate dựa trên field do người dùng điều khiển. Dùng fixed DTO serializer, type allowlist và validation. Nếu phiên bản/schema không được hỗ trợ, xử lý cache entry như lỗi hợp đồng hoặc miss có kiểm soát, không suy đoán hoặc silently convert giá trị nhạy cảm.

## 18. Redis observability cho namespace và serializer

Bảng chỉ số nên thiết kế ngay cùng key schema:

| Metric | Câu hỏi |
| --- | --- |
| **Cache hit/miss theo domain/key schema** | Key mới có tạo hit rate như mong muốn? |
| **Redis keyspace_hits/misses** | Server đang phục vụ key lookup ra sao (toàn Redis)? |
| **Value serialized bytes p50/p95/p99** | Payload nào quá lớn? |
| **Key length bytes p95/max** | Canonicalization có tạo key quá dài? |
| **Serialize/deserialize duration** | Codec có đang tốn CPU/p99? |
| **Decode/schema mismatch errors** | Có reader mới/cũ không tương thích? |
| **Unknown-version errors** | Có payload cũ hoặc deployment mismatch? |
| **Redis GET/SET latency** | Network/Redis có gây tăng response time? |
| **Redis used_memory / evicted_keys** | Key/value size có vượt budget? |
| **Expired keys / TTL distribution** | Value có sống đúng thời hạn? |
| **Origin calls/s và single-flight duplicate loads** | Migration/eviction có đẩy tải nguồn không? |
| **Invalidation lag và stale served** | Namespace mới có giữ consistency không? |
| **Per-shard/slot load và hot key** | Hash tag có tạo hotspot cluster? |
| **Old-key namespace bytes** | Migration có khiến memory tăng kéo dài? |

### 18.1. Redis INFO chỉ phản ánh server, không tự là hit rate riêng của app

`INFO stats` có `keyspace_hits`/`keyspace_misses` của Redis. Các chỉ số này có thể tính nhiều dịch vụ, nhiều loại Redis command và cả metadata lookups.

Để đo `L2 conditional hit rate` của **catalog cache**, instrument ở Redis adapter theo logical lookup:

```text
l2_attempts = l2_hits + l2_misses + l2_errors
l2_hit_rate_among_successful = l2_hits / (l2_hits + l2_misses)
l2_error_rate = l2_errors / l2_attempts
```

Nếu không có L2 attempts trong cửa sổ, tỷ lệ là **N/A**, không tự gán 100%. Không lấy Redis server INFO làm số đo hit riêng của một cache name khi Redis dùng chung.

### 18.2. Low-cardinality labels

Nên gắn:

```text
cache_name, domain, environment, tier, codec, schema_version, outcome
```

theo số giá trị được kiểm soát. **Không** gắn từng `cacheKey`, `tenantId`, `userId`, query digest hoặc email vào metric label có cardinality lớn. Khi cần debug một key, dùng log/trace lấy mẫu với redaction và quyền phù hợp.

### 18.3. Kiểm tra key trực tiếp khi sự cố

```redis
TYPE catalog:prod:product:detail:k3:tenant-42:SKU-123
TTL catalog:prod:product:detail:k3:tenant-42:SKU-123
MEMORY USAGE catalog:prod:product:detail:k3:tenant-42:SKU-123
```

Đây là các lệnh khảo sát một key trong ví dụ, có quyền truy cập phù hợp. `MEMORY USAGE` là ước lượng Redis memory cho key theo semantics lệnh/cấu hình, không phải số bytes payload đơn thuần. Không chạy `KEYS *` trên production lớn chỉ để đếm key.

Có thể dùng `SCAN` theo prefix với điều phối/rate limit để phân tích mẫu, nhưng tránh quét toàn keyspace quá thường xuyên khi Redis tải cao.

## 19. Kiểm thử key builder và serializer bằng golden samples

Một hợp đồng key/value được coi là ổn định khi **nhiều phiên bản ứng dụng cùng tạo được key giống nhau và đọc được payload theo chính sách đã thỏa thuận**.

### 19.1. Golden test cho key

```text
Input:
  environment = prod
  tenantId    = tenant-42
  sku         = SKU-123

Expected key:
  catalog:prod:product:detail:k3:tenant-42:SKU-123
```

Các trường hợp phải thử:

- SKU có ký tự ngoài allowed set: **reject có chủ đích**, không silently normalize.
- `tenantId` rỗng/null: reject.
- Hai ID khác nhau không được tạo cùng key.
- Key builder giữa Java service A và service B cùng output.
- Key khác environment phải khác.
- Key khác tenant phải khác.
- Key khác locale/currency/visibility khi ảnh hưởng response phải khác.
- Key schema version k2/k3 phải khác nhau.
- Input rất dài không được tạo key không kiểm soát.

### 19.2. Round-trip của serializer

```text
DTO v3 -> serialize -> bytes -> deserialize -> DTO v3
```

Kiểm tra:

- Money integer/decimal không mất precision.
- Timezone/epoch unit được bảo toàn.
- String Unicode tiếng Việt không lỗi encoding.
- null/absent/default tách đúng theo hợp đồng.
- Collections giữ đúng ordered/unordered semantics.
- Unknown schemaVersion được xử lý fail-safe.
- Corrupt bytes và payload vượt size limit không làm OOM.
- Negative NOT_FOUND không bị hiểu thành source timeout.
- Không có Java polymorphic typing unsafe.

### 19.3. Compatibility matrix

| Writer | Reader | Expected |
| --- | --- | --- |
| v2 JSON | v2 app | Đọc đúng |
| v2 JSON | v3 app | Đọc đúng bằng migration/adapter hoặc cố ý miss |
| v3 JSON | v2 app | Chỉ đọc nếu compatibility contract cho phép; nếu không dùng k3 namespace |
| k2 physical key | k3 app | Chỉ dual-read nếu kiểm chứng schema, freshness, tenant |
| Binary codec mới | Reader JSON cũ | Không ghi bytes mới vào key cũ khi reader cũ không giải mã được |
| Corrupt Redis value | Reader bất kỳ | Decode error được đếm; fallback/fail-safe, không lấy làm NOT_FOUND |

### 19.4. Test Redis thật và Redis Cluster

Unit test Java không thay được integration test:

- Lệnh `SET` có TTL; key không vô tình giữ vĩnh viễn.
- Key generated đúng prefix và `StringRedisSerializer` không gây khác byte.
- Redis Hash/JSON serializer round-trip đúng.
- Hash tag các key cần multi-key atomic thật sự cùng slot.
- Một thao tác cross-slot bị từ chối hoặc có fallback đã thiết kế.
- Redis timeout: ứng dụng phân biệt ERROR và MISS.
- Eviction/expiration: source load có kiểm soát.
- Rolling deploy: pod cũ và mới không ghi đè serializer không tương thích.

## 20. Lỗi thường gặp và cách tránh

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| `product:123` dùng chung mọi service | Key collision giữa ứng dụng/môi trường | Namespace app/env/domain |
| Thiếu tenant/locale trong key | Rò/sai dữ liệu hoặc trả sai ngôn ngữ/giá | Scope toàn bộ input ảnh hưởng response |
| Ghép raw component có delimiter | Hai identity có thể cùng key | Validation/encoding không mơ hồ |
| Tự lowercase mọi ID | Va chạm nếu nguồn phân biệt chữ hoa/thường | Theo identity contract |
| Đưa email/token vào key | Rò thông tin qua logs/SCAN/backup | Opaque ID, data minimization |
| Hash query mà không canonicalize | Miss nhiều cho cùng truy vấn | Canonical JSON ổn định rồi digest |
| Cache mọi query tự do | Cardinality, RAM/eviction tăng | Admission, TTL, size limits |
| Hash tag `{all}` cho mọi key | Hot slot Redis Cluster | Tag theo aggregate cần atomicity |
| Dùng `KEYS prefix*` để invalidation online | Nguy cơ block/tải lớn | Event/group generation, SCAN batch khi phù hợp |
| Dùng String/Hash khác nhau trên cùng key | WRONGTYPE hoặc decode failure | Redis type và schema version rõ |
| `SET` rồi `EXPIRE` tách rời | Crash giữa hai lệnh để key không TTL | SET có EX/PX hoặc atomic script |
| Reader cấp full TTL mỗi lần L2 hit | Dữ liệu nguồn bị kéo dài tuổi | Remaining hard TTL/validUntil |
| Chỉ version hóa key nhưng không payload | Reader parse sai khi DTO thay | Payload schemaVersion và tests |
| Chỉ version hóa payload nhưng không key | Pod cũ đọc nhầm bytes mới | Namespace k2/k3 khi bất tương thích |
| Lưu Java native serialized object | Ràng buộc class và rủi ro deserialize | DTO có codec rõ, hạn chế type |
| Dùng Jackson polymorphic typing bừa | Deserialization không an toàn | Fixed type/allowlist |
| Không giới hạn compressed output | Có nguy cơ OOM | Size/depth limits |
| JSON số tiền bằng double không quy ước | Sai số/đơn vị | Minor units integer hoặc decimal schema |
| So sourceVersion trong data đã evict | Refresh cũ có thể hồi sinh | Generation/watermark/tombstone |
| Kết luận JSON nhanh/chậm bằng cảm tính | Tối ưu sai bottleneck | Benchmark bytes/CPU/latency thực |
| Dùng raw cache key làm metric label | Cardinality tăng rất lớn | Nhãn thấp cardinality |
| Bỏ qua Redis errors trong hit rate | Dashboard đẹp giả | Error rate và fallback riêng |

## 21. Checklist thiết kế namespace và codec trước khi triển khai

1. **Định nghĩa cache contract:** giá trị logic, người sở hữu, nơi đọc, độ nhạy và SLA freshness.
2. **Chọn namespace:** app, environment, domain, view và key schema version ổn định.
3. **Bao đủ scope:** tenant/locale/currency/permission hoặc tách dữ liệu công khai và riêng tư.
4. **Chuẩn hóa identity:** validation, escaping, canonicalization, xử lý null, giới hạn length.
5. **Chọn Redis type:** String snapshot, Hash fields, Set/Sorted Set cho dependency hoặc ranking.
6. **Xét Cluster:** key hash slot và hash tag **chỉ khi cần** multi-key atomicity.
7. **Chọn serializer:** JSON/Protobuf/MessagePack/CBOR theo multi-language, throughput, debug và memory.
8. **Định nghĩa payload schema:** schemaVersion, value type, sourceVersion, timestamp, status, unit.
9. **Chọn TTL:** SET kèm expiry, hard deadline, positive/negative TTL và maxmemory policy.
10. **Thiết kế consistency:** event invalidation, stale refill, sourceVersion/generation, reader L1/L2.
11. **Lập kế hoạch migration:** k2→k3, rolling deploy, dual-read an toàn, old-key retention.
12. **Cứng hóa security:** no PII trong key, safe deserializer, ACL/TLS, limits.
13. **Thêm observability:** key bytes, value bytes, encode/decode time, hit/miss/error, Redis memory.
14. **Viết golden/compat tests:** cùng identity→cùng key và payload cross-version.
15. **Thử tải:** cold cache, hot key, scan/query churn, Redis failover, eviction, source slow.
16. **Kiểm tra kết quả:** latency p95/p99, origin QPS, stale violations và cost trước khi release.

## 22. Bài tập tình huống

Một nền tảng thương mại điện tử chạy **6 pod Java**, Caffeine L1 ở mỗi pod và Redis L2 dùng chung, Redis có thể chuyển sang **Redis Cluster**. Dịch vụ catalog phục vụ nhiều tenant; một API tìm kiếm cho phép lọc theo thương hiệu, giá, trạng thái tồn kho, phân trang và sort.

Nhóm đang dùng:

```text
Key:
  product:<sku>
  search:<raw-query-string>

Value:
  Java native serialized object

Write:
  SET key serializedValue
  EXPIRE key 600

Invalidation:
  KEYS search:* rồi DEL tất cả khi thay đổi product
```

Một đợt triển khai mới đổi tên trường giá từ `price` sang `priceMinor` và chuyển giá từ kiểu `double` sang integer minor units. Trong lúc rolling deploy, một số pod cũ vẫn còn chạy. Redis đồng thời chịu eviction vì thiếu RAM.

**Câu hỏi:**

1. Liệt kê ít nhất bốn nguy cơ của `product:<sku>` khi chạy nhiều tenant, nhiều environment và nhiều service.
2. Đề xuất một key schema cho product detail có app/env/domain/tenant/key version.
3. Vì sao `search:<raw-query-string>` làm hit rate thấp ngay cả khi hai query logic tương đương?
4. Những tham số search nào bắt buộc phải vào canonical identity?
5. Khi nào cần hash toàn bộ canonical query? SHA-256 của một email có tự che PII không?
6. Tại sao nên chọn Hash tag Redis Cluster theo aggregate, không dùng `{all}`?
7. Với việc đổi `price` sang `priceMinor`, chỉ thêm `schemaVersion` trong JSON đã đủ tương thích với pod cũ chưa?
8. Nêu hai phương án migration an toàn khi pod cũ và mới chạy cùng lúc.
9. Vì sao native Java serialization không phù hợp với cache đa phiên bản/đa ngôn ngữ và dữ liệu không tin cậy?
10. So sánh Redis String JSON envelope và Hash fields cho product detail; chọn theo loại thao tác nào?
11. Redis crash sau `SET` nhưng trước `EXPIRE` gây rủi ro gì? Cách khắc phục?
12. Nếu source trả Product v42 rồi Redis SET v42, sau đó loader cũ v41 SET chậm hơn, key schema/serializer có tự chặn được không?
13. Vì sao `KEYS search:*` không phải chiến lược invalidation tốt trên production lớn?
14. Nếu có 500.000 key, mỗi key 75 bytes, JSON value 350 bytes và binary value 160 bytes, hãy tính raw bytes và mức tiết kiệm ước lượng (không tính Redis overhead).
15. Nếu chỉ có `@Cacheable(cacheNames="product-detail")`, có tự chứng minh ứng dụng có L1 Caffeine → L2 Redis không?
16. Nêu 8 metric cần đo để quyết định dùng JSON hay binary codec và xác nhận migration thành công.

**Gợi ý đối chiếu:**

- Key thiếu tenant có thể lẫn giá, thiếu env gây đụng prod/staging, thiếu domain/service gây va chạm, thiếu version khiến pod cũ đọc dữ liệu mới không tương thích.
- Ví dụ `catalog:prod:product:detail:k3:tenant-42:SKU-123`; canonicalization phải theo nguồn.
- Thứ tự query params/filter không ổn định, default values và encoding khác nhau khiến cùng query có nhiều key.
- Cần tenant, quyền/visibility, filter (category/brand/stock/price), sort/ranking, page/cursor, pageSize, locale/currency, index version nếu ảnh hưởng kết quả.
- Digest giúp key ngắn/ổn định nếu canonical input; SHA-256 trên PII đoán được không tạo bảo mật thực sự, cân nhắc opaque ID/HMAC nếu cần.
- Hash tag theo aggregate giữ những key thật sự liên quan trong một slot; `{all}` dồn toàn bộ key vào hot slot.
- Không. Reader cũ có thể không hiểu field mới hoặc đơn vị giá; cần contract test và key namespace version nếu không tương thích.
- Phương án A: k3 riêng, cold start có giới hạn và k2 hết TTL. Phương án B: dual-read k2 có validation/transform/remaining TTL, không đọc mù quáng.
- Native Java serialization gắn với tên class/Java version, khó debug, nguy cơ an toàn khi deserialize input không tin cậy.
- String JSON hợp nếu luôn lấy cả snapshot, Hash hợp nếu cần field/atomic version metadata; cần kiểm thử CPU/round-trip và nhất quán.
- Key có thể tồn tại **không TTL**, làm dữ liệu cũ giữ vô hạn; dùng `SET ... EX/PX` cùng thao tác.
- Không. Cần compare-and-publish theo sourceVersion, generation/fencing khi có invalidation/eviction.
- `KEYS` có thể làm Redis bận/block, xóa không atomic và bỏ qua stale refill; nên dùng event/group generation hoặc SCAN có giới hạn cho vận hành.
- JSON: `500.000×(75+350)=212,5 MB` raw. Binary: `500.000×(75+160)=117,5 MB`. Tiết kiệm khoảng `95 MB`, tức `44,7%` raw bytes, chưa gồm overhead.
- Không. Spring Cache annotation phụ thuộc `CacheManager` thực tế, cần adapter đa tầng nếu muốn tuyến L1→L2.
- Theo dõi key/payload bytes, serialize/deserialize p95, Redis GET/SET p95, schema/decode errors, Redis used_memory/evictions, L1/L2 hit rates, origin QPS, old namespace bytes, stale served và p99 API.

## Ghi nhớ

**Key Redis là hợp đồng định danh, serializer là hợp đồng diễn giải bytes.** Tên key phải ổn định, không mơ hồ và chứa đúng scope ứng dụng, môi trường, domain, tenant, tham số ảnh hưởng kết quả và phiên bản key schema. Với query phức tạp, hãy **canonicalize trước khi hash**; tránh raw PII, key quá dài và cardinality vô hạn. Trong Redis Cluster, **hash tag chỉ nên gắn các key cùng aggregate thật sự cần thao tác cùng slot**, không dồn tất cả vào `{all}`. Chọn **String JSON, binary codec hay Hash fields** theo đường đọc/ghi, compatibility, kích thước và chi phí thực tế; payload cần schemaVersion, sourceVersion, trạng thái và freshness metadata rõ ràng. Khi deploy nhiều phiên bản, hãy dùng **contract tests, migration/namespace mới và remaining TTL** thay vì mặc định mọi reader đọc được bytes mới. `SET` kèm TTL, kiểm soát invalidation/generation, safe deserializer và observability giúp cache giảm tải nguồn **mà không đánh đổi tính đúng đắn, độ mới và dung lượng**.
