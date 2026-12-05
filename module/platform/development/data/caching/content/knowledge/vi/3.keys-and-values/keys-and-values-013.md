# Thiết kế tương thích khi thay đổi cấu trúc giá trị cache

Cache thường chứa bản sao dữ liệu hoặc kết quả tính toán có thể tạo lại từ nguồn có thẩm quyền. Tuy nhiên, **giá trị trong cache vẫn là một hợp đồng dữ liệu** giữa bên ghi và bên đọc. Khi ứng dụng đổi tên trường, kiểu dữ liệu, cấu trúc JSON hay cách diễn giải một con số, các instance đang chạy phiên bản cũ có thể không còn đọc đúng dữ liệu do phiên bản mới ghi vào. Trong giai đoạn triển khai cuốn chiếu (*rolling deployment*), cả hai phiên bản thường tồn tại cùng lúc nên rủi ro này đặc biệt dễ xảy ra.

Bài học thuộc chương **Khóa và giá trị** của module **DATA_CACHING**. Ta sẽ học cách phân loại thay đổi tương thích, chọn phiên bản cho khóa và giá trị, thiết kế đường đọc an toàn, triển khai và rollback khi dùng **Caffeine, Redis, Spring Cache**. Mục tiêu của module vẫn là giảm độ trễ và tải nguồn dữ liệu trong khi giữ được **tính đúng đắn, độ mới và dung lượng**. Các kỹ thuật TTL, eviction, invalidation và chống cache stampede đều phải được xem xét khi chuyển đổi định dạng.

## 1. Vấn đề cốt lõi: cùng một khóa, hai cách hiểu dữ liệu

Giả sử bản đầu của ứng dụng bán hàng cache giá sản phẩm:

```json
{
  "productId": "p-42",
  "name": "Balo",
  "priceVnd": 250000
}
```

Phiên bản tiếp theo hỗ trợ đa tiền tệ, biểu diễn giá thành một object và thêm thông tin cho phép bán:

```json
{
  "productId": "p-42",
  "name": "Balo",
  "price": {
    "amountMinor": 250000,
    "currency": "VND"
  },
  "purchasable": true
}
```

Nếu cả hai phiên bản cùng dùng khóa `product:p-42`, sự cố có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant O as App v1
    participant N as App v2
    participant C as Redis cache
    N->>C: SET product:p-42 (JSON v2)
    O->>C: GET product:p-42
    C-->>O: JSON v2
    Note over O: Không có priceVnd; có thể lỗi decode hoặc dùng giá mặc định sai
```

Một lần thay đổi định dạng có thể gây **lỗi deserialize**, `null` ngoài dự kiến, hoặc nguy hiểm hơn: chương trình vẫn chạy nhưng **đọc sai ý nghĩa nghiệp vụ**. Ví dụ, nếu `250000` từng được hiểu là đồng Việt Nam, nhưng ở định dạng mới một trường `amount` lại được hiểu là đơn vị nhỏ nhất của một tiền tệ khác, số học có thể hợp lệ nhưng số tiền hiển thị sẽ sai.

**Nguyên tắc đầu tiên:** khi có nhiều phiên bản ứng dụng, đừng để bên đọc cũ vô tình nhận một định dạng mà nó không hiểu. Khi không bảo đảm được tính tương thích hai chiều, cần **tách namespace/cache name/key theo phiên bản cấu trúc giá trị** hoặc dùng một giao thức đọc nhiều phiên bản được thiết kế và kiểm thử rõ ràng.

## 2. Ba loại thay đổi phải được xét riêng

Không phải thay đổi nào của giá trị cache cũng là thay đổi schema. Phân biệt ba khái niệm:

| Loại thay đổi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Thay đổi cấu trúc (schema/representation)** | `priceVnd` chuyển thành `price.amountMinor` và `price.currency` | Xem xét tương thích reader, serializer, cache name/key và chuyển đổi dữ liệu |
| **Thay đổi nội dung nghiệp vụ** | Giá sản phẩm từ 250.000đ thành 240.000đ | Invalidation, cập nhật hoặc hết hạn theo TTL; không nhất thiết đổi schema version |
| **Thay đổi cách tạo hoặc phạm vi khóa** | Từ `productId` sang `tenantId + productId + locale` | Đổi key contract, giữ cách tra cứu và invalidation nhất quán; ngăn lẫn dữ liệu |

Ví dụ `productView:v2:t:tenant-A:id:p-42` mang hai thông tin độc lập: `v2` mô tả **cách biểu diễn giá trị**, còn `tenant-A:id:p-42` mô tả **phạm vi đối tượng được cache**. Khi giá sản phẩm đổi, không tăng `v2` thành `v3`; hãy làm mất hiệu lực hoặc nạp lại bản ghi. Chỉ tăng phiên bản cấu trúc khi hợp đồng dữ liệu cần thay đổi.

Một dữ liệu mới có đúng schema chưa chắc đã **đủ mới**. Ngược lại, bản ghi cache có nội dung mới nhất từ nguồn vẫn có thể **không giải mã được** nếu bên đọc không hiểu schema. Hai thuộc tính này phải được bảo vệ độc lập.

## 3. Ma trận tương thích: ai ghi, ai đọc?

Ký hiệu `R1`, `R2` là bộ đọc của ứng dụng v1/v2; `W1`, `W2` là bộ ghi. Với cùng một key/namespace, ít nhất phải xét các cặp sau:

| Bộ đọc | Giá trị do W1 ghi | Giá trị do W2 ghi |
| --- | --- | --- |
| **R1 (ứng dụng cũ)** | Thường tương thích | **Rủi ro cao** nếu W2 đổi tên trường, kiểu hoặc cách diễn giải |
| **R2 (ứng dụng mới)** | Chỉ tương thích nếu R2 còn hiểu V1 hoặc tự nạp lại từ nguồn | Thường tương thích |

**Tương thích ngược khi đọc** (*backward read compatibility*) nghĩa là R2 vẫn hiểu giá trị từ W1. **Tương thích với reader cũ** (*forward read compatibility* trong ngữ cảnh này) nghĩa là R1 vẫn hiểu được giá trị do W2 ghi. Hai chiều khác nhau và cùng quan trọng trong triển khai cuốn chiếu.

| Thay đổi | Khả năng tương thích | Điều kiện cần xem xét |
| --- | --- | --- |
| Thêm trường tùy chọn | Có thể tương thích | Reader cũ phải bỏ qua trường lạ; reader mới phải xử lý giá trị thiếu |
| Thêm trường bắt buộc | Thường phá tương thích với dữ liệu cũ | Reader mới cần default hợp lệ hoặc phải nạp lại từ nguồn |
| Đổi tên/xóa trường | Thường phá tương thích | Reader đang chờ tên cũ có thể đọc `null` hoặc báo lỗi |
| Đổi kiểu `String` thành object hoặc `int` thành mảng | Thường phá tương thích | Serializer/deserializer và logic nghiệp vụ có thể không hiểu |
| Đổi đơn vị tiền, timezone, cách làm tròn | **Có thể phá tương thích ngữ nghĩa** dù JSON vẫn hợp lệ | Cần version và định nghĩa đơn vị rõ ràng |
| Thêm giá trị mới vào enum | Có thể phá tương thích với reader cũ | Reader cũ có nhánh xử lý `UNKNOWN` hay sẽ lỗi? |
| Đổi class/package Java khi dùng native object serialization | Có thể phá deserialize | Phụ thuộc định dạng, class metadata, `serialVersionUID` và cấu hình serializer |
| Đổi cấu trúc lồng nhau nhưng giữ tên trường ngoài | Vẫn có rủi ro | Kiểm tra toàn bộ object graph, kể cả collection và subtype |

Đừng suy rằng JSON “linh hoạt” thì mọi thay đổi đều an toàn. Một số thư viện bỏ qua trường lạ theo cấu hình, nhưng một số khác báo lỗi; `null` hoặc giá trị mặc định được chấp nhận ở tầng parse có thể lại sai ở tầng nghiệp vụ. Tương thích phải được xác định theo **cấu hình serializer thực tế và hành vi ứng dụng**, không chỉ theo cú pháp JSON.

## 4. Chiến lược đơn giản và an toàn: version namespace của cache

Nếu có thể tạo lại dữ liệu từ nguồn, chiến lược dễ vận hành nhất cho thay đổi không tương thích thường là **tạo vùng khóa mới cho schema mới**.

```text
App v1 đọc/ghi: catalog:prod:productView:v1:t:tenant-A:id:p-42
App v2 đọc/ghi: catalog:prod:productView:v2:t:tenant-A:id:p-42
```

Hoặc sử dụng **cache name riêng** khi tích hợp Spring Cache:

```text
productViewV1::<logical-key>   # phiên bản cũ
productViewV2::<logical-key>   # phiên bản mới
```

Ký pháp trên là minh họa; tiền tố và định dạng key vật lý trong Redis phụ thuộc `CacheManager`, `KeyGenerator` và serializer được cấu hình.

### Vì sao việc tách phiên bản hiệu quả?

1. **Không có va chạm định dạng:** R1 đọc V1, R2 đọc V2; hai phiên bản không ghi đè lên cùng một vị trí.
2. **Cache miss của V2 có thể nạp lại từ nguồn:** tránh viết bộ chuyển đổi phức tạp nếu dữ liệu rẻ để tái tạo.
3. **Rollback dễ hơn:** ứng dụng v1 quay lại vùng V1; nếu mục cũ hết hạn, nó tự nạp lại từ nguồn theo cơ chế bình thường.
4. **Có thời gian theo dõi bản mới:** hit rate, decode error và dung lượng từng vùng được đo riêng.

Nhược điểm là **tăng tạm thời số mục và số lần cache miss**. Trong thời gian cả v1 và v2 cùng phục vụ, cùng một sản phẩm có thể tồn tại ở hai vùng. Cần dự phòng bộ nhớ và tải nguồn, đặc biệt nếu nhiều instance nâng cấp đồng loạt.

**Quy tắc đặt version:** đặt theo **phiên bản hợp đồng dữ liệu cache**, không phải số build hoặc ngày triển khai. Nếu mỗi lần deploy đều đổi `v1` → `v2` → `v3` dù DTO không thay đổi, cache sẽ bị làm lạnh không cần thiết và dung lượng phình ra. Ngược lại, một thay đổi không tương thích phải có phiên bản mới ngay cả khi chỉ là một hotfix.

### Version trong cache name hay trong key?

| Cách đặt version | Khi phù hợp | Điều cần nhớ |
| --- | --- | --- |
| `productViewV2` là **cache name** | Spring Cache quản lý từng vùng, TTL và serializer theo loại giá trị | Mọi lời gọi `@Cacheable`, `@CachePut`, `@CacheEvict` phải dùng đúng vùng |
| `productView:v2:<id>` trong **key** | Nhiều loại giá trị dùng một store, cần quản lý namespace logic | Nếu vẫn giữ cache name cố định, kiểm tra mọi đường tạo key, đọc và evict đều có `v2` |
| **Cả hai** | Khi cần ranh giới quan sát/triển khai rõ | Tránh đặt phiên bản hai nơi theo hai quy tắc khác nhau; không tạo thêm độ phức tạp nếu không cần |

Version không thay thế `tenantId`, `userId`, `locale`, tham số filter hoặc các chiều khác ảnh hưởng kết quả. Một key có schema đúng nhưng thiếu phạm vi tenant vẫn có thể làm lộ dữ liệu giữa khách hàng.

## 5. Chiến lược khác: envelope mang `schemaVersion` trong giá trị

Khi nhiều phiên bản cần chia sẻ một kho đối tượng hoặc muốn chuyển đổi dữ liệu có kiểm soát, có thể bọc payload trong **envelope**:

```json
{
  "schemaVersion": 2,
  "sourceRevision": 187,
  "cachedAt": "2026-11-20T08:45:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Balo",
    "price": {"amountMinor": 250000, "currency": "VND"},
    "purchasable": true
  }
}
```

Mỗi trường có trách nhiệm khác nhau:

- **`schemaVersion`:** cho biết cách parse và ý nghĩa các trường của `payload`.
- **`sourceRevision`:** phiên bản nghiệp vụ của bản ghi tại nguồn; giúp phát hiện thông báo cập nhật sai thứ tự hoặc dữ liệu cũ. Không được dùng như một sự bảo đảm rằng mọi reader đều biết phiên bản mới nhất.
- **`cachedAt`:** thời điểm cache được ghi. Không đồng nghĩa với `sourceUpdatedAt` và không chứng minh dữ liệu còn đúng; nếu dùng qua nhiều máy phải cân nhắc lệch đồng hồ.
- **`payload`:** giá trị thực tế; phải validate trước khi trả cho người gọi.

**Envelope chỉ hữu ích khi phía đọc biết xử lý version.** Nếu R1 chưa từng được triển khai hỗ trợ `schemaVersion=2`, việc gắn `schemaVersion:2` vào cùng key không tự làm R1 hiểu giá trị mới. Có thể cần giai đoạn nâng cấp reader trước khi nâng cấp writer, hoặc kết hợp envelope với version namespace.

### Quy tắc đọc có kiểm soát

Một reader mới nên phân biệt:

```text
schemaVersion = 2  -> giải mã V2, kiểm tra dữ liệu bắt buộc
schemaVersion = 1  -> chuyển V1 -> V2 NẾU biết chắc đủ thông tin
version lạ         -> coi là cache miss, ghi metric, nạp lại nguồn
payload lỗi        -> coi là cache miss, ghi metric, nạp lại nguồn
```

Với ví dụ giá, **không thể luôn chuyển đổi V1 thành V2 an toàn**: `priceVnd` có thể ánh xạ sang `{amountMinor, currency: "VND"}` nếu hợp đồng V1 chắc chắn dùng đơn vị đồng; nhưng trường `purchasable` mới có thể phụ thuộc tồn kho hoặc trạng thái bán hiện tại mà V1 không lưu. Không được tự suy `purchasable=true`; phải đọc nguồn khi thiếu thông tin.

Một phác thảo thuật toán đọc:

```text
function getProduct(tenantId, productId):
    assertAuthorized(tenantId, productId)
    key = keyForSchemaV2(tenantId, productId)
    bytes = cache.get(key)

    if bytes != null:
        try:
            envelope = parseKnownEnvelope(bytes)
            if envelope.schemaVersion == 2:
                value = parseAndValidateV2(envelope.payload)
                if freshnessPolicyAllows(envelope, value):
                    return value
            # Không biết phiên bản, parse lỗi, hoặc vượt giới hạn độ mới:
            recordCacheMissReason()
        catch CacheDecodeException:
            recordCacheDecodeError()

    value = authoritativeSource.readWithinTenant(tenantId, productId)
    cache.set(key, encodeEnvelopeV2(value), ttlForProduct)
    return value
```

Đây là **mã giả về hợp đồng dữ liệu**. Triển khai thật cần timeout, fallback, single-flight để tránh stampede, kiểm tra phiên bản nguồn, hạn chế retry và quan sát lỗi. Lỗi parse cache không được âm thầm chuyển thành một giá trị nghiệp vụ tùy tiện như `price=0`, `purchasable=true` hay `role=ADMIN`. Nếu nguồn không truy cập được, phải tuân thủ chính sách stale/fail-closed đã được nghiệp vụ thống nhất.

## 6. Chuyển đổi có kiểm soát: dual-read, dual-write và backfill

Khi cache rất lớn hoặc cache miss gây tải nguồn cao, việc làm lạnh toàn bộ cache sau khi đổi schema có thể không khả thi. Có ba kỹ thuật bổ sung, nhưng mỗi kỹ thuật đi kèm điều kiện nghiêm ngặt:

| Kỹ thuật | Cách làm | Điều kiện an toàn |
| --- | --- | --- |
| **Dual-read** | Reader V2 thử V2 trước; nếu miss, đọc V1 và chuyển sang V2 nếu đủ thông tin | Converter xác định rõ ngữ nghĩa; không dùng bản V1 cũ vượt freshness deadline |
| **Dual-write** | Sau khi lấy dữ liệu nguồn, writer có thể ghi cả biểu diễn V1 và V2 vào **hai key/namespace riêng** | Cùng nguồn/revision; không ghi V2 vào key V1; giữ invalidation cho cả hai |
| **Backfill / warmup** | Tạo trước mục V2 từ nguồn hoặc nguồn dữ liệu trung gian tin cậy | Có giới hạn tốc độ, chi phí, version và khả năng kiểm soát cập nhật đồng thời |

### Ví dụ chuyển tiếp với hai namespace

```mermaid
flowchart TD
    A[Reader v2 cần sản phẩm] --> B{Key v2 tồn tại và hợp lệ?}
    B -->|Có| C[Trả DTO v2]
    B -->|Không| D{Có thể chuyển an toàn từ v1?}
    D -->|Có, còn đủ mới| E[Chuyển v1 -> v2, ghi key v2]
    E --> C
    D -->|Không| F[Đọc nguồn có thẩm quyền]
    F --> G[Tạo DTO v2 và ghi key v2]
    G --> C
```

**Điểm dễ sai:** trong lúc chuyển đổi, một yêu cầu có thể đang đọc V1 thì một giao dịch khác cập nhật sản phẩm và invalidation V2. Nếu converter ghi V1 cũ vào V2 sau invalidation, mục cũ sẽ **sống lại**. Khi cần bảo đảm độ mới, phải dùng `sourceRevision`/version có kiểm tra, CAS hoặc cách đồng bộ phù hợp, hoặc đơn giản **bỏ dual-read và nạp lại từ nguồn**. Cùng kiểu đua có thể xảy ra với warmup hay các job backfill.

Dual-write làm tăng độ phức tạp vận hành: nếu ghi thành công V1 nhưng thất bại V2, các phiên bản có thể nhận giá trị khác nhau; nếu đây là dữ liệu cache tái tạo được, có thể chấp nhận miss và nạp lại. Không được dùng dual-write cache như một cơ chế ghi dữ liệu có thẩm quyền khi chưa thiết kế độ bền và giao dịch tương ứng.

**Chọn chiến lược đơn giản nhất đủ đáp ứng mục tiêu:** phần lớn cache-aside có thể dùng namespace V2 và cache miss có kiểm soát, không cần chuyển đổi V1. Chỉ thêm dual-read/dual-write/backfill khi đã đo được chi phí cold cache và chứng minh lợi ích của chúng.

## 7. Triển khai cuốn chiếu và rollback từng giai đoạn

Giả sử dịch vụ chạy 10 instance; chỉ 3 instance đã cập nhật V2. Những instance còn lại vẫn cần đọc cache V1. Một quy trình mẫu:

| Giai đoạn | Phiên bản đang chạy | Trạng thái cache và hành động |
| --- | --- | --- |
| **0. Trước thay đổi** | 100% v1 | V1 hoạt động; biết TTL, serializer, nguồn và tập khóa phụ thuộc |
| **1. Chuẩn bị V2** | Chủ yếu v1 | Thiết kế DTO/serializer/key V2, converter nếu thực sự cần; không ghi V2 đè lên vùng V1 |
| **2. Canary** | Một ít v2, phần lớn v1 | V2 đọc/ghi V2; v1 tiếp tục đọc/ghi V1; kiểm tra decode error, miss và tải nguồn |
| **3. Rolling rollout** | v1 và v2 cùng tồn tại | Invalidation theo thay đổi nghiệp vụ áp dụng cho cả V1 và V2; theo dõi độ cũ và dung lượng |
| **4. Hoàn tất chuyển đổi** | 100% v2 | Tiếp tục giữ cách dọn V1 trong khoảng TTL/rollback đã xác định |
| **5. Thu hồi V1** | Chỉ v2 và không còn kế hoạch rollback v1 | Dọn khóa V1 có kiểm soát và bỏ nhánh đọc/ghi/invalidation V1 khi không còn reader v1 |

Nếu phải rollback trong giai đoạn 2–4, v1 có thể tiếp tục dùng namespace V1. Tuy nhiên, **đừng coi mục V1 còn tồn tại là bằng chứng còn mới**: nghiệp vụ có thể đã thay đổi khi chỉ có V2 xử lý yêu cầu. Duy trì invalidation của V1 trong suốt giai đoạn hỗn hợp và cửa sổ rollback, hoặc cấu hình v1 tự đọc lại nguồn khi cache miss/TTL đã hết.

### Kịch bản lỗi thực tế khi rollout

```text
T0  v1 cache: productViewV1 / p-42 = giá 250.000đ
T1  v2 được triển khai, tạo productViewV2 / p-42 từ nguồn
T2  Sản phẩm đổi giá thành 240.000đ ở cơ sở dữ liệu
T3  Sự kiện thay đổi làm invalidation V2 nhưng bỏ sót V1
T4  Một instance v1 vẫn trả giá 250.000đ cho đến khi TTL hết
```

Để tránh lỗi này, bản thiết kế thay đổi giá cần xác định **mọi biểu diễn đang được phục vụ**: V1, V2, bản tóm tắt ở trang danh sách, cache theo tenant và biến thể locale. Có thể phát sự kiện sau commit rồi để mỗi consumer xóa vùng của mình; cũng có thể dùng cơ chế invalidation tập trung. Trong cả hai trường hợp, phải xử lý sự kiện thất lạc, trùng và không đúng thứ tự.

## 8. Spring Cache: tách cache name theo DTO version

Ví dụ Java sau minh họa cách tách cache name. Giả sử `tenantId` và `productId` là UUID, dịch vụ đã kiểm tra quyền của actor **trước khi gọi** phương thức cache, và truy vấn nguồn lọc theo tenant:

```java
// Ví dụ khung Spring: constructor, import và các kiểu miền đã lược bỏ.
@Service
public class ProductViewV2Reader {

    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productViewV2",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductViewV2 read(UUID tenantId, UUID productId) {
        Product product = repository.findByTenantIdAndId(tenantId, productId)
            .orElse(null);
        return product == null ? null : ProductViewV2.from(product);
    }
}
```

Ứng dụng v1 có thể tiếp tục dùng `productViewV1` với DTO V1 trong giai đoạn rollout. Cache name là ranh giới version; key chứa hai UUID chuẩn hóa nên tránh va chạm tenant và product. Tên cache, key và TTL phải thống nhất giữa các phương thức đọc, ghi và invalidation.

**Lưu ý quan trọng về Spring:** `@Cacheable` có thể phục vụ cache hit mà **không chạy phần thân** của `read`. Vì thế, nếu phải kiểm tra phân quyền trong mỗi yêu cầu, không được đặt kiểm tra đó chỉ bên trong phần thân của phương thức cache. Có thể đặt tại lớp API/service đi trước reader và kiểm soát mọi đường gọi. Khi gọi `@Cacheable` từ chính bean đó (*self-invocation*), Spring proxy thông thường không chặn lời gọi; cần thiết kế ranh giới bean cho phù hợp.

### Invalidation nhiều phiên bản

Với một sự kiện `ProductChanged(tenantId, productId, sourceRevision)`, luồng xử lý sau commit có thể là:

```text
on ProductChanged(tenantId, productId):
    key = canonicalKey(tenantId, productId)
    evict(cacheName="productViewV1", key)
    evict(cacheName="productViewV2", key)
    evict(relatedListCachesForTenant(tenantId, productId))
```

Ở đây `canonicalKey` phải khớp chính xác với key do `@Cacheable` của mỗi phiên bản tạo; nếu hai phiên bản có cách tạo key khác nhau, phải có **hàm key riêng** cho từng version. Đừng xóa nhầm tất cả tenant bằng `allEntries=true` khi chỉ một sản phẩm đổi giá. Việc phát invalidation cần tôn trọng ranh giới giao dịch: xóa trước commit có thể khiến lượt đọc khác nạp dữ liệu cũ trở lại cache. Khi cần giao sự kiện tin cậy, cân nhắc transactional outbox hoặc cơ chế tương đương.

Không có annotation đơn lẻ nào tự bảo đảm cả **khả năng tương thích schema, phân quyền, độ mới và invalidation xuyên instance**. `CacheManager` phải được cấu hình cụ thể cho từng vùng và dùng nhất quán trong toàn hệ thống.

## 9. Serializer cũng là một phần của hợp đồng

Cùng một DTO có thể có biểu diễn trên Redis khác nhau tùy serializer:

| Cách lưu giá trị | Điểm thuận lợi | Rủi ro khi nâng cấp |
| --- | --- | --- |
| JSON với schema rõ ràng | Dễ quan sát; có thể hỗ trợ trường tùy chọn | Đổi tên/kiểu trường, xử lý `null`, enum và cấu hình ignore-unknown khác nhau |
| JSON kèm metadata kiểu Java | Có thể tái tạo kiểu động tiện lợi | Thay class/package, subtype, cấu hình type metadata; cần hạn chế kiểu được phép deserialize |
| Java native serialization | Tích hợp thuận tiện trong một số ứng dụng | Phụ thuộc cấu trúc/class metadata, tính tương thích và rủi ro bảo mật của dữ liệu không tin cậy |
| Protobuf/Avro hoặc định dạng có schema | Hỗ trợ quy tắc tiến hóa schema khi dùng đúng | Vẫn phải tuân thủ quy tắc field number, kiểu, default và logic nghiệp vụ; không tự tránh thay đổi ngữ nghĩa |

Trong Spring Data Redis, cần xác định rõ `RedisCacheManager` dùng serializer nào, có thêm prefix cache name hay không, có tự động đưa type metadata vào payload hay không. Không suy luận từ việc dữ liệu có thể đọc bằng `redis-cli` rằng reader Java nào cũng deserialize được nó.

**Không deserialize kiểu Java tùy ý từ dữ liệu không đáng tin cậy.** Nếu dùng JSON polymorphic/type metadata, chỉ cho phép các kiểu DTO dự kiến và cấu hình cơ chế giới hạn kiểu rõ ràng. Tránh thay đổi global `ObjectMapper` có thể làm hàng loạt cache đổi wire format ngoài kế hoạch.

### Tránh lỗi tương thích ngữ nghĩa

Ngay cả khi schema lẫn serializer không đổi, dữ liệu có thể bị hiểu sai sau nâng cấp:

```text
V1: ttlSeconds = 60       # đơn vị giây
V2: ttlSeconds = 60       # vẫn tên/kiểu int, nhưng code mới hiểu là mili giây
```

Không có lỗi parse, nhưng hành vi sai hoàn toàn. Tương tự với giá tiền, timezone, precision của số thập phân, cách làm tròn, mã trạng thái và enum. Hãy ghi **đơn vị và định nghĩa trường** vào hợp đồng; khi chúng thay đổi, versioning vẫn có thể cần thiết dù cấu trúc JSON trông giống hệt.

## 10. Mất cache hay không giải mã được cache phải có đường khôi phục

Cache-aside đúng nghĩa có thể nạp lại dữ liệu. Khi gặp giá trị V1 ở reader V2, version lạ hoặc payload lỗi, đường xử lý mặc định thường là **coi như cache miss** và đọc nguồn có thẩm quyền theo chính sách lỗi đã thống nhất.

```mermaid
flowchart TD
    A[Đọc cache bằng key v2] --> B{Có dữ liệu?}
    B -->|Không| F[Đọc nguồn có thẩm quyền]
    B -->|Có| C{Đọc và validate được schema v2?}
    C -->|Có| D{Đáp ứng giới hạn độ mới?}
    D -->|Có| E[Trả kết quả]
    C -->|Không| G[Ghi metric lỗi định dạng, bỏ qua giá trị]
    D -->|Không| G
    G --> F
    F --> H[Tạo giá trị v2, cache với TTL phù hợp]
    H --> E
```

Cần xác định **giá trị lỗi** có bị xóa không. Xóa chính xác mục lỗi giúp giảm lỗi lặp, nhưng nếu nhiều writer khác phiên bản vẫn ghi vào cùng key thì xóa sẽ không giải quyết nguyên nhân. Khi dùng version namespace, một giá trị không đọc được ở `v2` nên được điều tra theo serializer/version; tránh dùng `clear()` toàn Redis trừ khi đã chủ động quyết định ảnh hưởng tới các ứng dụng khác.

**Cache miss hàng loạt là rủi ro tải nguồn.** Sau khi đổi `v1` sang `v2`, hit rate có thể giảm mạnh. Khi đó cân nhắc canary, rollout theo phần trăm, prewarm dữ liệu phổ biến, rate limit, single-flight/coalescing, TTL jitter và giới hạn số request đồng thời tới cơ sở dữ liệu. Không tự tăng TTL quá dài để bù miss nếu điều đó vi phạm cam kết độ mới.

## 11. TTL, eviction, phiên bản cũ và dung lượng

Version namespace không tự dọn mục cũ. Ví dụ 2 triệu mục V1 và 2 triệu mục V2 cùng tồn tại trong khoảng rollout có thể làm tăng đáng kể bộ nhớ Redis. Nếu bộ nhớ đạt ngưỡng, **eviction sẽ xảy ra ở các mục còn hợp lệ**, ảnh hưởng hit rate và tải nguồn.

| Vấn đề | Quyết định thiết kế |
| --- | --- |
| **Thời gian tồn tại V1** | Có TTL hoặc kế hoạch xóa sau khi chắc chắn không còn reader/writer V1 và đã hết cửa sổ rollback |
| **Dung lượng gấp đôi tạm thời** | Dự báo kích thước payload, metadata, key, replication; đặt ngưỡng bộ nhớ và cảnh báo |
| **Cold cache của V2** | Canary và warmup có giới hạn; không làm nóng toàn bộ dữ liệu nếu phần lớn khóa ít được đọc |
| **Độ mới sau rollback** | V1 phải chịu cùng sự kiện invalidation hoặc tự đọc lại nguồn; không phục vụ dữ liệu cũ vượt giới hạn |
| **Cache phân tán và cache cục bộ** | Redis chia sẻ giá trị giữa nhiều instance; Caffeine L1 có thể còn giữ object V1/V2 theo phiên bản ứng dụng và cần invalidation phù hợp |

Trong **Caffeine**, các giá trị là object trong tiến trình, thường không có wire format Redis; sau khi restart instance, cache cục bộ sẽ lạnh. Tuy vậy, nâng cấp code chạy song song trên các instance vẫn yêu cầu khóa, cấu trúc DTO và invalidation nhất quán. Nếu một instance dùng **Caffeine L1 + Redis L2**, việc đổi tên vùng cache ở Redis nhưng tiếp tục dùng vùng L1 cũ có thể khiến ứng dụng nhận bản cũ qua L1. Xem toàn bộ chuỗi cache khi lập kế hoạch.

Nếu cần xóa namespace V1 trong Redis lớn, tránh dùng `KEYS pattern*` ở đường nóng vì có thể chặn server. Có thể dùng TTL để tự hết hạn, quản lý danh sách khóa, `SCAN` với giới hạn tốc độ và thao tác xóa phù hợp hoặc tách hạ tầng/vùng cache theo thiết kế. `SCAN` không phải thao tác xóa nguyên tử; xác nhận điều kiện **không còn writer V1** trước khi dọn nếu không muốn key cũ tiếp tục xuất hiện.

## 12. Đo lường trong giai đoạn chuyển schema

Đừng chỉ kiểm tra rằng “deploy xong và API trả 200”. Hãy đo cả tính đúng đắn và tác động vận hành theo từng phiên bản:

| Chỉ số | Câu hỏi nó trả lời |
| --- | --- |
| `cache_hit_rate{cache="productViewV1/V2"}` | V2 đang ấm dần chưa; V1 có còn được dùng không? |
| `cache_deserialize_error_total{schema="v2"}` | Có payload không đọc được do schema, serializer hoặc corruption không? |
| `cache_unknown_schema_total` | Có writer/reader nào tạo version ngoài dự kiến không? |
| `cache_migration_fallback_total{reason="..."}` | Bao nhiêu yêu cầu phải quay về nguồn hoặc chuyển từ V1 sang V2? |
| P95/P99 latency theo phiên bản ứng dụng | Cold cache có ảnh hưởng trải nghiệm không? |
| QPS và lỗi tại nguồn dữ liệu | Cache miss hàng loạt có gây quá tải kho chính không? |
| Memory, eviction, key count theo cache | Hai namespace có gây áp lực dung lượng không? |
| Invalidation lag, stale read rate | Hai vùng đang phản ánh thay đổi nghiệp vụ đủ nhanh không? |

Ví dụ nhãn metric nên có **cache name, schema version và lớp lỗi**, nhưng tránh đưa `tenantId`, `userId`, `productId` với độ phân biệt rất cao vào Prometheus label. Khi cần điều tra từng thực thể, dùng log/tracing có giới hạn quyền truy cập, không ghi payload nhạy cảm hoặc token vào log.

Chỉ số lỗi deserialize bằng 0 không chứng minh dữ liệu đúng: một mapping ngầm từ trường thiếu thành giá trị mặc định có thể không gây exception. Cần kiểm tra hành vi nghiệp vụ với các trường mới, ví dụ giá tiền, số lượng, quyền truy cập hoặc tùy chọn hiển thị.

## 13. Ma trận tình huống cần kiểm chứng trước khi triển khai

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Chỉ có app v1, giá trị V1 | Đọc đúng, ghi đúng, TTL/invalidation hoạt động |
| Chỉ có app v2, cache V2 trống | Đọc nguồn rồi nạp V2, trả đúng DTO |
| App v1 và v2 cùng chạy | Không đọc nhầm giá trị khác schema, không ghi đè namespace nhau |
| Reader V2 thấy schema không biết | Cache miss có metric, không sử dụng default sai hoặc ghi đè nguồn |
| Reader V2 thấy payload bị hỏng | Fallback theo chính sách và có cảnh báo |
| Bản ghi nguồn đổi trong rollout | Cả đường đọc V1 và V2 được invalidation/làm mới đúng mức stale |
| Một event invalidation bị chậm hoặc mất | TTL, version check hay cơ chế đối soát giới hạn thời gian stale theo hợp đồng |
| Rollback sau khi V2 đã ghi cache | V1 vẫn đọc đúng V1 và có thể nạp lại từ nguồn |
| Cache V2 lạnh trên nhiều instance | Không làm nguồn quá tải; latency vẫn trong mục tiêu vận hành hoặc suy giảm có kiểm soát |
| V1 có dữ liệu thiếu trường bắt buộc của V2 | Không tự suy một giá trị nghiệp vụ không xác minh được |
| Một tenant có cùng `productId` với tenant khác | Key gồm tenant, cả V1/V2 không lẫn dữ liệu giữa hai tenant |
| Đã ngừng mọi reader V1 | Có thể dọn V1 trong thời điểm an toàn, theo dõi số khóa còn lại và bộ nhớ giải phóng |

Nếu có điều kiện, có thể chạy thử hai phiên bản ứng dụng cùng kết nối một Redis kiểm thử để phát hiện va chạm khóa và sai định dạng. Đồng thời, nên kiểm tra dữ liệu cache được tạo bởi bản phát hành trước bằng serializer của bản mới, đặc biệt khi đổi cấu hình Jackson hoặc đổi class DTO. Đây là kiểm chứng hành vi *đọc giá trị thật*, khác với chỉ so sánh mã nguồn của hai DTO.

## 14. Cách chọn chiến lược trong một phút

| Câu hỏi | Nếu câu trả lời là... | Hướng xử lý |
| --- | --- | --- |
| Dữ liệu có thể tái tạo rẻ từ nguồn? | Có | **Version cache name/key và nạp lại khi miss** thường đơn giản nhất |
| Writer mới có thể ghi format không tương thích khi reader cũ còn chạy? | Có | **Không dùng chung key** trừ khi reader cũ đã được nâng cấp hỗ trợ format đó |
| Đổi chỉ thêm một trường không bắt buộc? | Có | Có thể giữ chung schema **nếu** cả hai reader đã được kiểm chứng tolerant và logic đúng |
| Làm lạnh cache khiến nguồn quá tải? | Có | Canary, warmup, giới hạn tải; chỉ dual-read/backfill khi chuyển đổi đủ an toàn |
| Có nhu cầu rollback nhanh? | Có | Giữ V1 hoạt động trong cửa sổ rollback và invalidation cả V1/V2 |
| Schema giống nhau nhưng ý nghĩa trường thay đổi? | Có | Coi là thay đổi **không tương thích ngữ nghĩa**, version hóa và xác định converter |
| Nhiều tầng Caffeine + Redis? | Có | Kiểm tra version và invalidation ở **toàn bộ** các tầng |

### Bài tập áp dụng

Bạn đang cache `OrderSummary` với V1:

```json
{"orderId":"o-9","total":125000,"status":"NEW"}
```

V2 dự định thêm tiền tệ, tách phần giảm giá và thay trạng thái:

```json
{
  "orderId": "o-9",
  "money": {"subtotalMinor": 150000, "discountMinor": 25000, "totalMinor": 125000, "currency": "VND"},
  "status": "PENDING_CONFIRMATION"
}
```

Hãy tự xác định: (1) trường nào thay đổi schema và ý nghĩa; (2) có chuyển từ V1 sang V2 mà **biết chắc** `subtotalMinor`, `discountMinor` được không; (3) khi một đơn hàng đổi trạng thái trong lúc v1/v2 chạy song song, cần invalidation những key nào; (4) TTL, rollback và thời gian stale nào được chấp nhận cho **trang xem đơn hàng** so với **quyết định chốt thanh toán**?

Gợi ý: V1 chỉ có `total`; không có đủ dữ liệu để tách ra subtotal và discount. Việc tự đặt `discountMinor=0` có thể tạo kết quả sai dù tổng vẫn đúng. Với một V2 như vậy, namespace V2 và nạp dữ liệu có thẩm quyền thường an toàn, dễ giải thích hơn chuyển đổi giả định từ V1.

## Kết luận

Khi thay đổi cấu trúc giá trị cache, hãy xác định rõ **phiên bản nào ghi, phiên bản nào đọc, định dạng nào được hỗ trợ và điều gì xảy ra khi gặp giá trị không hiểu được**. Tách namespace/cache name theo schema là lựa chọn thực dụng khi dữ liệu có thể tái tạo; envelope và converter chỉ nên thêm khi có nhu cầu cụ thể. Trong toàn bộ vòng đời triển khai, tiếp tục bảo vệ phạm vi khóa theo tenant/người dùng, chính sách TTL và độ mới, invalidation nhiều phiên bản, khả năng rollback, giới hạn dung lượng và tải nguồn lúc cache lạnh. Khi đó cache mới thực sự giảm chi phí đọc mà không làm các phiên bản ứng dụng hiểu sai dữ liệu của nhau.
