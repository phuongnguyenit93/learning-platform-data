# Tránh lộ tham chiếu đối tượng có thể thay đổi

## 1. Một cache hit có thể trả đúng object nhưng sai dữ liệu

Trong cache đặt **trong JVM**, như Caffeine, giá trị cache thường là **một tham chiếu tới object Java** đang nằm trong heap, không phải một bản sao được tạo mỗi khi gọi `get`. Điều này giúp truy cập nhanh và ít tốn chi phí tuần tự hóa, nhưng cũng tạo ra nguy cơ: một bên giữ được tham chiếu ấy có thể **sửa trực tiếp dữ liệu đang được cache dùng chung**.

Ví dụ, phương thức tải sản phẩm trả một object chứa danh sách nhãn. Ứng dụng đặt object đó vào Caffeine. Sau đó, một service khác lấy object từ cache rồi thêm nhãn phục vụ riêng cho request. Nếu danh sách vẫn sửa được, **mọi request khác đọc cùng mục cache có thể nhìn thấy nhãn vừa bị thêm**, dù không có cập nhật database, không có `cache.put` và không có lệnh invalidation.

Đây là lỗi **lộ tham chiếu đối tượng có thể thay đổi** (*mutable reference escape*, *reference aliasing*). Nó thường bị nhầm với vấn đề TTL hay nhất quán phân tán, nhưng gốc rễ là **quyền sở hữu bộ nhớ và khả năng sửa trạng thái qua một tham chiếu dùng chung**.

Bài này thuộc chương **Cache trong JVM** của module **DATA_CACHING**. Mục tiêu của module là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; vì vậy một cache nhanh nhưng cho phép caller vô tình sửa dữ liệu chung vẫn chưa đạt yêu cầu.

Sau bài học, bạn cần:

1. Hiểu vì sao `getIfPresent`, `get` và `put` của cache cục bộ **không tự bảo vệ nội dung object**.
2. Nhận ra các đường lộ tham chiếu: đầu vào `put`, kết quả `get`, thuộc tính collection/array lồng nhau và cache key.
3. Thiết kế **immutable snapshot**, **defensive copy** và **copy-on-write** phù hợp.
4. Phân biệt **an toàn của cấu trúc cache** với **an toàn đồng thời của object được lưu**.
5. Áp dụng với Caffeine, Spring Cache, JPA entity và mô hình Caffeine L1 + Redis L2.
6. Kiểm thử và đo chi phí để tránh sửa lỗi bằng cách sao chép mọi thứ một cách mù quáng.

## 2. Cơ chế: cùng một tham chiếu, nhiều người sở hữu

Giả sử một instance cache lưu `K → Product`. Các biến trong ứng dụng có thể cùng trỏ tới một object:

```mermaid
flowchart TD
    A["Loader tạo Product P"] --> C["Caffeine giữ tham chiếu tới P"]
    A --> L["Biến cục bộ loader cũng giữ P"]
    C --> B["Request B nhận tham chiếu P"]
    C --> D["Request C nhận tham chiếu P"]
    B --> M["B sửa P.tags"]
    M --> N["Nội dung P đổi cho cả loader, B, C và cache"]
```

Các mũi tên ở đây thể hiện **alias cùng object trong heap**. Việc gọi `cache.getIfPresent(K)` không tạo một object mới và không kiểm tra xem caller sẽ sửa giá trị hay không.

### 2.1. Ví dụ tối thiểu tái hiện lỗi

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.ArrayList;
import java.util.List;

record UnsafeProduct(String sku, List<String> tags) {}

Cache<String, UnsafeProduct> cache = Caffeine.newBuilder()
    .maximumSize(1_000)
    .build();

List<String> originalTags = new ArrayList<>(List.of("new"));
UnsafeProduct product = new UnsafeProduct("SKU-42", originalTags);
cache.put("SKU-42", product);

// Lỗi từ phía loader: vẫn còn alias tới collection đã cache.
originalTags.add("request-only");

// Lỗi từ phía reader: get trả cùng object có collection sửa được.
UnsafeProduct fromCache = cache.getIfPresent("SKU-42");
fromCache.tags().add("temporary");

System.out.println(cache.getIfPresent("SKU-42").tags());
// [new, request-only, temporary]
```

**Điều đáng chú ý:**

- `UnsafeProduct` là **record**, nhưng `List<String> tags` vẫn là một tham chiếu tới `ArrayList` sửa được. Record chỉ cố định **tham chiếu trong field**, không tự làm bất biến object được field trỏ đến.
- `originalTags.add` sửa dữ liệu qua đường **đầu vào** của cache.
- `fromCache.tags().add` sửa dữ liệu qua đường **đầu ra** của cache.
- Không có lệnh `cache.put` thứ hai. Cache vẫn chứa tham chiếu tới object đã bị sửa.
- TTL, thống kê cache và chính sách eviction không tự nhận biết ý nghĩa nghiệp vụ của lần sửa danh sách này.

**Không nên coi ví dụ này là pattern triển khai**. Nó được viết để cho thấy lỗi và sẽ không an toàn khi nhiều thread cùng đọc/ghi `ArrayList`.

## 3. Bốn đường lộ tham chiếu thường gặp

| Đường lộ | Tình huống | Hậu quả |
| --- | --- | --- |
| **Mutate sau `put`** | Loader giữ `List`/`Map` rồi sửa tiếp | Cache thay đổi ngoài ý muốn, không qua API update |
| **Mutate sau `get`** | Reader thêm field, sort list, gắn trạng thái request | Các request khác thấy kết quả đã bị sửa |
| **Nested mutable reference** | Object ngoài là `record` nhưng chứa `List<MutableLine>` hoặc `byte[]` | Chỉ cần lấy phần tử/array từ getter là có đường sửa |
| **Mutable cache key** | Key có `equals/hashCode` phụ thuộc field có thể sửa | Lookup/invalidation thất thường; mục có thể khó tìm hoặc giữ RAM |

Một số kiểu dữ liệu cần đặc biệt lưu ý: `ArrayList`, `HashMap`, `HashSet`, array (`byte[]`, `int[]`), `StringBuilder`, `java.util.Date`, các mutable DTO, `AtomicReference`, Jackson `ObjectNode`/`ArrayNode`, Hibernate/JPA entity và graph có liên kết nhiều object.

**Không phải object tham chiếu nào cũng nguy hiểm.** `String`, `BigDecimal`, `LocalDate`, nhiều enum và các kiểu value bất biến là thành phần tốt cho snapshot. Điều cần xem xét là **toàn bộ object graph mà caller có thể đi tới**, không chỉ class ngoài cùng.

## 4. Vì sao lỗi này nguy hiểm hơn một giá trị hết TTL?

### 4.1. Dữ liệu cache đổi mà không có sự kiện nghiệp vụ

Giả sử giá sản phẩm chính thức là 1.590.000đ. Một request nhận DTO từ L1 rồi chạy:

```text
request A:
    cachedProduct.price = 1_490_000  // tính giá tạm cho cá nhân A

request B:
    đọc cùng cachedProduct
    nhận 1_490_000 dù database vẫn lưu 1_590_000
```

Đây là mã giả. Giá dành riêng cho A đã **rò sang B**. Nếu object còn chứa thông tin gắn với tenant, người dùng hoặc quyền truy cập, tác động có thể là lỗi bảo mật chứ không chỉ lỗi hiển thị.

### 4.2. TTL không được làm mới một cách có kiểm soát

Với `expireAfterWrite(5 phút)`, hành vi sửa sâu vào `product.tags` không phải một lần `cache.put` mới; không nên trông đợi TTL được reset theo chính sách ghi. Một giá trị đã đổi sai có thể được phục vụ **đến khi mục hết hạn/evict/invalidate**.

Nếu ứng dụng dùng `expireAfterAccess`, các hit còn có thể giữ mục sống lâu hơn. Điều này không làm giá trị đúng hơn; nó chỉ khiến một object đang được đọc liên tục có thể tồn tại lâu.

### 4.3. Vi phạm tính nguyên tử của trạng thái nghiệp vụ

Một updater sửa tuần tự:

```text
P.price = 1_690_000
P.currency = "VND"
P.discountPercent = 15
```

Thread đọc có thể thấy một tổ hợp **chưa từng được coi là phiên bản hoàn chỉnh**. Một `ConcurrentHashMap` ở lớp cache vẫn không làm ba lệnh sửa field trở thành một giao dịch nguyên tử.

### 4.4. Dung lượng và eviction có thể bị tính sai

Một cache có `maximumWeight` thường tính trọng số **khi entry được thêm hoặc cập nhật theo API**. Nếu `List` nằm trong value âm thầm tăng từ 100 lên 100.000 phần tử, cache có thể không được thông báo để cân lại trọng số theo kích thước mới. Heap dùng thực có thể tăng ngoài dự kiến.

**Khả năng thread-safe của container cache không có nghĩa object graph nằm bên trong cũng thread-safe, immutable hoặc được đo lại kích thước khi tự thay đổi.**

## 5. Phân biệt an toàn của cache với an toàn của dữ liệu

| Tính chất | Caffeine/`ConcurrentHashMap` giúp gì? | Không giúp gì? |
| --- | --- | --- |
| Tra/tạo/xóa entry đồng thời | Cung cấp các phép thao tác container có đặc tính đồng thời xác định | Không ngăn caller sửa field của value |
| `cache.get(K, loader)` | Có thể phối hợp nạp theo khóa để giảm trùng | Không biến object mutable của loader thành immutable |
| `asMap().compute` | Có thể thay **tham chiếu entry** nguyên tử theo khóa | Không khóa mọi mutation được thực hiện qua alias đã phát ra |
| Xuất bản object mới xây xong | Cơ chế concurrent map hỗ trợ công bố tham chiếu giữa thread | Không chữa việc **tiếp tục sửa** object sau khi publish |
| Eviction/expiration | Loại mục theo chính sách đã cấu hình | Không kiểm soát thay đổi sâu trong value qua setter/collection |

### Java Memory Model: safe publication chưa bằng immutable

Nếu thread A xây dựng object đầy đủ rồi `put` vào một cấu trúc concurrent và thread B lấy nó qua `get` tương ứng, cơ chế đồng bộ của cấu trúc giúp **công bố trạng thái đã xây dựng** an toàn trong phạm vi bảo đảm của nó. Nhưng:

- A tiếp tục sửa `List` sau `put` thì B và A có thể bị **data race** nếu không có đồng bộ bổ sung.
- Đánh dấu một reference `volatile` chỉ hỗ trợ quy tắc hiển thị đối với reference và thao tác liên quan; nó **không tự khóa** các field mutable bên trong.
- Dùng `Collections.synchronizedList` có thể đồng bộ một số thao tác danh sách, nhưng không tạo snapshot nhất quán cho nhiều field hoặc toàn bộ object graph.
- Một class thread-safe vẫn có thể **cho phép mutation có chủ đích**; nếu những mutation ấy làm dữ liệu của request này hiện ra cho request khác, hệ thống vẫn sai về **ownership**.

Do đó, khi cache giá trị dùng chung, phương án thường dễ chứng minh nhất là **đưa vào cache một snapshot bất biến**, rồi thay cả snapshot khi dữ liệu nguồn thay đổi.

## 6. Bất biến sâu khác với "không có setter"

Giả sử:

```java
record ProductView(String sku, List<String> tags) {}

List<String> mutable = new ArrayList<>(List.of("featured"));
ProductView view = new ProductView("SKU-42", mutable);
mutable.add("vip-only");       // view.tags() thay đổi theo
view.tags().clear();           // caller vẫn sửa được dữ liệu bên trong
```

Record không cho gán lại `view.tags`, nhưng record này **không bất biến sâu**.

### 6.1. Những cách tưởng an toàn nhưng vẫn lộ alias

```java
List<String> src = new ArrayList<>(List.of("new"));

List<String> a = java.util.Collections.unmodifiableList(src);
src.add("changed");             // a cũng nhìn thấy "changed"

List<String> b = new ArrayList<>(src);
// b là bản sao collection nhưng vẫn có thể b.add("request-only").

List<String> c = List.copyOf(src);
// Không cho thêm/xóa qua c; phần tử là String bất biến nên phù hợp.
```

**Phân biệt:**

- `Collections.unmodifiableList(src)` là **view chỉ đọc** bọc quanh `src`, không mặc nhiên sao chép. Nếu còn ai có `src` và sửa nó, view phản ánh thay đổi.
- `new ArrayList<>(src)` là **shallow copy**: tách cấu trúc danh sách, nhưng phần tử có thể vẫn là object mutable được chia sẻ.
- `List.copyOf(src)` tạo một collection **không sửa được qua API** và giữ nội dung collection ổn định với nguồn mutable ở thời điểm tạo. Nhưng nó **không deep-copy các phần tử**.
- `List.copyOf` và `Map.copyOf` không chấp nhận null theo hợp đồng thông thường; cần xử lý dữ liệu nguồn phù hợp.

### 6.2. Shallow copy không đủ nếu phần tử còn sửa được

```java
class MutableLine {
    String sku;
    int quantity;
}

List<MutableLine> sourceLines = /* lấy từ nguồn */;
List<MutableLine> copy = List.copyOf(sourceLines);

// Không thể copy.add(...), nhưng vẫn có thể:
copy.get(0).quantity = 999;
```

Nếu `sourceLines` và `copy` cùng trỏ tới những `MutableLine`, một lần sửa phần tử sẽ xuất hiện ở cả hai. Muốn bất biến theo nội dung, cần chuyển từng phần tử thành một **value object bất biến** hoặc deep-copy toàn bộ phần dữ liệu mà caller có thể sửa.

## 7. Hướng ưu tiên: immutable snapshot cho cache

Thiết kế cache value thành **ảnh chụp bất biến** thường giảm nhu cầu sao chép mỗi lần cache hit và khiến quyền sở hữu rõ ràng.

Ví dụ Java:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record PriceTier(String code, BigDecimal amountVnd) {}

record ProductSnapshot(
    String sku,
    BigDecimal priceVnd,
    long dataRevision,
    List<PriceTier> tiers,
    Map<String, String> labels
) {
    ProductSnapshot {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(priceVnd);
        tiers = List.copyOf(tiers);
        labels = Map.copyOf(labels);
    }
}
```

**Tại sao mẫu này hữu ích?**

- Field của record không thể gán lại qua setter.
- `String` và `BigDecimal` là immutable theo API thông thường.
- `PriceTier` cũng chỉ gồm `String` và `BigDecimal`.
- `List.copyOf` và `Map.copyOf` chặn sửa **cấu trúc** collection từ caller và ngăn các thay đổi cấu trúc của collection nguồn sau thời điểm tạo.
- Mọi phần tử/giá trị trong hai collection đã được giới hạn ở các kiểu immutable nên **không còn đường sửa sâu qua chúng**.
- `dataRevision` giúp gắn snapshot với phiên bản nguồn; **không thay thế** logic invalidation hoặc chống stale fill.

**Điều kiện:** kiểu `PriceTier` và các nested value phải thực sự bất biến. Nếu sau này một field của `PriceTier` đổi thành `List<MutableRule>`, cần kiểm tra lại cả object graph. Mẫu này không chỉ dựa vào từ khóa `record`.

### 7.1. Ánh xạ entity thành snapshot, không cache entity sống

Giả sử repository trả entity có collection mutable:

```java
ProductSnapshot toSnapshot(ProductEntity entity) {
    List<PriceTier> tiers = entity.getTiers().stream()
        .map(t -> new PriceTier(t.getCode(), t.getAmountVnd()))
        .toList();

    return new ProductSnapshot(
        entity.getSku(),
        entity.getPriceVnd(),
        entity.getRevision(),
        tiers,
        Map.copyOf(entity.getLabels())
    );
}
```

Ở đây `ProductEntity`, `getTiers()` và các getter là API giả định của domain. Danh sách `tiers` chứa **record được tạo mới**, không giữ `PriceTierEntity` mutable từ persistence context. `labels` có key/value `String` nên phù hợp với shallow copy của map.

**Lưu ý thời điểm:** ánh xạ khi entity còn trong transaction/persistence context hợp lệ nếu cần đọc lazy associations. Sau khi đã tạo snapshot, cache không còn phụ thuộc vòng đời Hibernate session.

## 8. Trường hợp khó: array, byte buffer, Date và object có trạng thái

Các kiểu sau cần phương án đặc biệt:

| Kiểu | Rủi ro | Cách bảo vệ tham khảo |
| --- | --- | --- |
| `byte[]`, `int[]` | Getter trả array có thể bị sửa; array nguồn cũng là alias | `clone()` hoặc `Arrays.copyOf` ở cả lúc nhận và lúc trả |
| `java.util.Date` | `setTime` sửa trạng thái | Dùng `Instant` nếu phù hợp, hoặc `new Date(date.getTime())` ở hai chiều |
| `ByteBuffer` | Read-only view có thể chia sẻ vùng nhớ backing | Sao chép bytes khi cần ownership độc lập; chỉ expose read-only view từ dữ liệu thật sự không còn writer |
| `Map<String, Object>` | Value có thể là map, list, array hoặc DTO mutable | Thiết kế schema value cụ thể, deep-copy có kiểm tra |
| `JsonNode` kiểu `ObjectNode/ArrayNode` | Có API thêm/xóa field/element | Chuyển thành DTO immutable hoặc thực hiện snapshot/deep copy |
| Entity/ORM proxy | Có lazy loading, dirty checking, vòng đời session | Map sang DTO immutable sau khi đọc nguồn |
| `AtomicReference<T>` | Có thể thay con trỏ đến value khác | Không đưa mutable holder ra API chỉ đọc nếu không có hợp đồng cập nhật |

### 8.1. Record chứa array phải sao chép cả hai chiều

```java
import java.util.Objects;

record BinarySnapshot(String id, byte[] content) {
    BinarySnapshot {
        Objects.requireNonNull(id);
        content = content == null ? null : content.clone();
    }

    @Override
    public byte[] content() {
        return content == null ? null : content.clone();
    }
}
```

Giải thích:

1. Trong compact constructor, `content.clone()` tạo bản sao lúc object nhận đầu vào; caller sửa array gốc sau đó không ảnh hưởng snapshot.
2. Getter `content()` trả bản sao mới; caller sửa array nhận được không ảnh hưởng field bên trong record.
3. Nếu chỉ sao chép **lúc tạo** mà accessor trả array gốc, vẫn lộ tham chiếu ra ngoài.
4. Nếu chỉ sao chép **lúc trả** mà constructor giữ array đầu vào, writer cũ vẫn có thể sửa snapshot từ bên ngoài.

Chi phí là cấp phát và sao chép `O(n)` theo số byte mỗi lần gọi accessor. Với payload lớn hoặc hit rate rất cao, hãy cân nhắc kiểu biểu diễn khác, lưu dạng bytes đã sở hữu độc quyền, trả streaming/read-only có ranh giới hoặc thiết kế cache API phù hợp; **không vì tối ưu hiệu năng mà vô tình trả mutable backing array**.

## 9. Khi không thể dùng immutable value: defensive copy hai chiều

Một số thư viện yêu cầu DTO mutable hoặc consumer cần tự chỉnh sửa dữ liệu. Khi đó có thể dùng quy tắc:

**Copy-on-write vào cache:** mỗi lần nạp/put, tạo một bản sao **tách biệt** khỏi object mà loader còn giữ.

**Copy-on-read từ cache:** mỗi lần get, trả một bản sao **tách biệt** để caller được phép sửa mà không ảnh hưởng entry.

```mermaid
flowchart LR
    A["Mutable DTO từ repository"] --> B["Deep-copy tại biên put"]
    B --> C["Bản nội bộ thuộc quyền sở hữu của cache"]
    C --> D["Deep-copy tại biên get"]
    D --> E["Mutable DTO riêng của caller"]
    E --> F["Caller sửa tự do"]
    F -. "Không ảnh hưởng" .-> C
```

### 9.1. Mã giả về ownership

```text
writeCache(key, sourceDto):
    ownedSnapshot = deepCopyByKnownSchema(sourceDto)
    cache.put(key, ownedSnapshot)

readCache(key):
    cached = cache.getIfPresent(key)
    if cached == null:
        return MISS
    return deepCopyByKnownSchema(cached)
```

**Không tự giả định** một method tên `clone()` luôn deep-copy đúng toàn bộ graph. Trong Java, `Object.clone()` hoặc copy constructor đơn giản có thể chỉ sao chép nông; object chứa tham chiếu lồng nhau vẫn alias.

Nên viết copy có ý thức theo schema hoặc dùng serializer/deserializer được kiểm thử về correctness. Serialization-copy có thể hữu ích ở một số môi trường, nhưng thêm chi phí CPU, allocation, tương thích schema và các rủi ro dữ liệu không tuần tự hóa được. Không nên coi serialization tự động là một cơ chế bảo mật toàn diện.

### 9.2. Khi nào nên dùng immutable snapshot, khi nào dùng copy?

| Nhu cầu | Phương án thường hợp lý | Đánh đổi |
| --- | --- | --- |
| Hàng nghìn cache hit/giây, phần lớn chỉ đọc | **Immutable snapshot** | Cần thiết kế object graph bất biến |
| API bên ngoài yêu cầu mutable object | **Copy-on-read** tại biên API | Tốn allocation và CPU mỗi hit |
| Loader còn giữ mutable source/entity | **Copy-on-write** hoặc ánh xạ snapshot | Tốn chi phí khi nạp, thường ít hơn mỗi hit |
| Object có đồ thị lồng sâu, vòng tham chiếu | Mapper/deep-copy có schema rõ | Khó kiểm chứng, cần test alias |
| Payload rất lớn | API đọc một phần hoặc cấu trúc sở hữu bytes rõ ràng | Phức tạp, cần đo memory/latency |
| Caller thực sự cần cập nhật giá trị chung | Cơ chế đồng bộ/ownership riêng hoặc atomic replacement | Không còn là cache read-only thông thường |

Một thiết kế hiệu quả thường là **copy một lần lúc nạp thành snapshot bất biến rồi chia sẻ an toàn nhiều lần khi đọc**. Chỉ tạo DTO mutable mới ở vị trí thực sự cần mutation.

## 10. Cache key cũng phải ổn định: đừng lưu mutable key

Không chỉ value gây lỗi. Một object làm **cache key** mà `equals`/`hashCode` phụ thuộc vào field sửa được có thể phá khả năng lookup.

```java
import java.util.Objects;

class MutableProductKey {
    String tenant;
    String sku;

    MutableProductKey(String tenant, String sku) {
        this.tenant = tenant;
        this.sku = sku;
    }

    @Override public boolean equals(Object other) {
        if (!(other instanceof MutableProductKey k)) return false;
        return Objects.equals(tenant, k.tenant)
            && Objects.equals(sku, k.sku);
    }

    @Override public int hashCode() {
        return Objects.hash(tenant, sku);
    }
}
```

Nếu `MutableProductKey` đã được đưa vào hash-based cache rồi sửa `tenant` hoặc `sku`, vị trí và ý nghĩa hash của key không còn tương thích với lúc lưu; lookup, invalidation và thống kê có thể không đúng kỳ vọng. Trong hệ multi-tenant, sai key còn có thể dẫn đến **pha trộn bối cảnh dữ liệu**.

Ưu tiên key bất biến:

```java
record ProductKey(String tenantId, String sku, String locale) {}

ProductKey key = new ProductKey("tenant-A", "SKU-42", "vi-VN");
```

Các thành phần `String` là immutable nên hash/equality theo giá trị ổn định. Nếu key record chứa `List`, array hoặc mutable DTO, phải thiết kế defensive copy và equality phù hợp; bản thân record không làm array có value equality hoặc bất biến.

**Quy tắc:** key phải chứa đủ các tham số làm thay đổi nội dung cache (tenant, quyền truy cập khi cần, locale, currency, version), đồng thời không được đổi nội dung sau khi đã dùng làm key.

## 11. Cập nhật cache bằng copy-on-write thay vì sửa in-place

Nếu giá sản phẩm đổi từ revision 41 sang 42, tránh:

```text
cached.price = newPrice
cached.revision = 42
cached.tags.add("updated")
```

Những dòng này có thể tạo trạng thái trung gian hoặc vi phạm hợp đồng ownership. Hãy tạo **snapshot mới hoàn chỉnh** rồi thay tham chiếu entry theo một thao tác cache.

```java
record OfferSnapshot(long revision, java.math.BigDecimal priceVnd) {}

Cache<String, OfferSnapshot> offers = Caffeine.newBuilder()
    .maximumSize(5_000)
    .build();

OfferSnapshot incoming =
    new OfferSnapshot(42L, new java.math.BigDecimal("1690000"));

offers.asMap().compute("SKU-42", (key, current) -> {
    if (current != null && current.revision() > incoming.revision()) {
        return current;  // Không thay bản mới bằng revision thấp.
    }
    return incoming;      // Thay cả object bất biến.
});
```

Một reader đã nhận snapshot revision 41 có thể tiếp tục sử dụng object đó **như một snapshot độc lập**, trong khi reader mới nhận revision 42. Không thread nào nhìn thấy "price mới + revision cũ" do sửa tuần tự field trên cùng object.

**Giới hạn của `compute` trong ví dụ:**

- Nó điều phối thay entry **theo khóa trong JVM**, không làm thao tác database + cache thành một transaction.
- Nếu `current == null` sau invalidation, loader cũ vẫn có thể đưa revision 41 vào cache. Cần generation/floorRevision/fencing nếu hợp đồng yêu cầu chống **stale fill**.
- `compute` không bảo vệ các object mutable đã bị lộ ra ngoài trước đó.
- Không thực hiện I/O dài hoặc logic nặng trong callback `compute` mà không phân tích tác động lên contention của cache.

### Thay vì mutation tại chỗ, còn có invalidation sau commit

Với cache-aside:

```text
1. Database transaction UPDATE Product, COMMIT revision 42.
2. Phát invalidation/version có kiểm soát sau commit.
3. Lần đọc sau tạo ProductSnapshot mới.
4. Chỉ publish nếu version/generation còn hợp lệ.
```

Việc dùng immutable value **không thay thế** TTL, invalidation hay nhất quán giữa nhiều replica. Nó giải quyết **đường mutation qua alias**; các cơ chế version và commit giải quyết **độ mới từ nguồn**.

## 12. Caffeine: đặc điểm cache-by-reference cần nhớ

Với Caffeine trong JVM:

```java
Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(java.time.Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductSnapshot snapshot = loadDetachedSnapshot("SKU-42");
products.put("SKU-42", snapshot);

ProductSnapshot first = products.getIfPresent("SKU-42");
ProductSnapshot second = products.getIfPresent("SKU-42");

// Trong cache cục bộ khi entry chưa thay đổi, thường là cùng object:
System.out.println(first == second); // true
```

`loadDetachedSnapshot` là phương thức giả định trả snapshot bất biến đã ánh xạ và xác minh. Ví dụ `first == second` minh họa **identity của value** được giữ trong cache cục bộ khi entry không bị thay/evict, không phải một cam kết cho mọi backend/cache adapter.

### 12.1. `maximumSize` và `maximumWeight` không chữa aliasing

- `maximumSize` giới hạn số entry.
- `maximumWeight` kết hợp `weigher` để ước lượng trọng số mục tại các thao tác mà cache quản lý.
- TTL/expire giới hạn thời gian sống theo policy.
- `recordStats` cho số hit/miss/load/eviction hữu ích.

**Không có cơ chế nào tự phát hiện** caller đã sửa một `ArrayList` nằm bên trong value. Nếu giá trị mutable tăng kích thước mà không qua thao tác cập nhật entry, các giả định về kích thước/weight có thể không còn đúng.

### 12.2. `LoadingCache` không tự làm kết quả bất biến

```java
import com.github.benmanes.caffeine.cache.LoadingCache;

// Minh họa bên trong một class có phương thức loadDetachedSnapshot:
// Loader phải trả snapshot đã tách khỏi entity sống.
LoadingCache<String, ProductSnapshot> products =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .build(this::loadDetachedSnapshot);

ProductSnapshot view = products.get("SKU-42");
```

Caffeine có thể đồng bộ việc nạp cùng khóa theo hợp đồng API, nhưng loader trả object mutable thì caller vẫn có thể giữ và sửa object ấy. **Single-flight xử lý nạp trùng, không xử lý aliasing.**

## 13. Spring Cache: chú ý `@Cacheable` và kiểu trả về

Một service Spring trả entity trực tiếp:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductEntity findProduct(String sku) {
    return repository.findBySku(sku);
}
```

Nếu backend cache là Caffeine, `ProductEntity` mutable có thể được chia sẻ qua cùng reference giữa các lời gọi. Một service khác thực hiện `findProduct(sku).setPrice(...)` có thể sửa object đang nằm trong cache **mà không hề gọi lệnh database**. Nó cũng có thể làm hiểu nhầm trạng thái giữa transaction và cache.

Ưu tiên tách entity và cache DTO:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class ProductReadService {
    private final ProductRepository repository;
    private final ProductMapper mapper;

    ProductReadService(ProductRepository repository, ProductMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Cacheable(cacheNames = "productSnapshots", key = "#sku")
    public ProductSnapshot findSnapshot(String sku) {
        ProductEntity entity = repository.findBySku(sku);
        return mapper.toImmutableSnapshot(entity);
    }
}
```

Các kiểu `ProductRepository`, `ProductMapper`, `ProductEntity` và `ProductSnapshot` giả định đã được định nghĩa trong ứng dụng; việc đọc và ánh xạ lazy associations phải nằm trong ranh giới persistence phù hợp.

### 13.1. Những nhầm lẫn về annotation

1. `@Cacheable` tạo đường đọc/ghi cache theo provider; **không tự clone value trên mỗi hit**.
2. `@CachePut` có thể đưa chính object được trả về vào cache. Nếu nó mutable, có rủi ro alias sau lời gọi.
3. `@CacheEvict` xóa theo key/vùng; **không ngăn caller sửa object đã nhận** trước đó.
4. `@Cacheable(sync = true)` có thể đồng bộ load cùng khóa khi backend hỗ trợ; không làm object chứa `ArrayList` thành thread-safe hay immutable.
5. Gọi `this.findSnapshot(sku)` trong cùng bean ở chế độ Spring proxy thông thường có thể bỏ qua interceptor cache.
6. Nếu cache dùng Redis và serializer tạo bản sao sau deserialize, hành vi tham chiếu khác Caffeine. **Không được dựa vào một hành vi provider duy nhất** nếu ứng dụng có thể đổi cache manager hoặc ghép thêm L1.

Nếu API cần trả mutable DTO cho phần trình bày, có thể ánh xạ **từ snapshot immutable sang response DTO riêng** sau khi lấy cache. Điều đó bảo toàn nội dung snapshot gốc dù response được chỉnh sửa tiếp.

## 14. Tại sao không nên cache JPA/Hibernate entity sống?

Một entity không chỉ là object dữ liệu. Nó có thể:

- Có setter mutable và liên kết collection có thể thay đổi;
- Gắn với persistence context và dirty checking;
- Có proxy hoặc lazy association cần session/transaction còn sống;
- Chứa trạng thái được framework quản lý không phù hợp chia sẻ giữa thread;
- Có ngữ nghĩa `equals/hashCode` thay đổi theo vòng đời tạo ID;
- Chứa reference tới đối tượng liên quan có thể bị sửa sâu.

Ví dụ:

```text
Transaction A:
    entity = repository.findById(42)
    cache.put(42, entity)       // object còn thuộc domain/persistence lifecycle
    entity.setStatus("PENDING")

Request B:
    cached = cache.getIfPresent(42)
    thấy status PENDING dù chưa có commit rõ ràng.
```

Đó là đường rò trực tiếp của trạng thái chưa commit qua shared heap. Nếu entity còn quản lý bởi persistence context, mutation có thể có thêm tác động tới dirty checking hoặc bị lỗi khi đọc lazy association ngoài session.

**Cách chọn:** đọc entity trong ranh giới transaction đúng, ánh xạ thành DTO/value object bất biến rồi chỉ cache snapshot. Khi nguồn commit update, dùng invalidation hoặc cơ chế cập nhật snapshot có version.

**Không nhầm:** Hibernate first-level cache (persistence context) và second-level cache của ORM có hợp đồng riêng; chúng không đồng nghĩa việc ứng dụng tự cho entity Java vào Caffeine là an toàn.

## 15. L1 Caffeine và L2 Redis: ngữ nghĩa tham chiếu khác nhau

Trong hệ đa tầng:

```mermaid
flowchart LR
    A["App A"] --> L1A["Caffeine L1 A: Java reference"]
    B["App B"] --> L1B["Caffeine L1 B: Java reference"]
    L1A --> R["Redis L2: dữ liệu serialized"]
    L1B --> R
    R --> DB["Database"]
```

**Redis thường lưu biểu diễn đã được tuần tự hóa** của dữ liệu, không giữ cùng một Java object trên heap của App A. Khi App A đọc Redis rồi deserialize, nó nhận object Java riêng. Vì vậy, mutation một DTO ở App A **thường không trực tiếp đổi bytes Redis**.

Tuy nhiên:

- Nếu App A giữ object vừa deserialize ở Caffeine L1 và trả chính reference đó cho caller, **lỗi aliasing ở L1 vẫn tồn tại**.
- Nếu ứng dụng sau đó cố ý ghi object mutated trở lại Redis, lỗi có thể lan xuống L2.
- Một serializer **không mặc nhiên tạo immutable graph**; deserialized `ArrayList` vẫn mutable.
- Nếu App B đọc Redis, nó có object khác với App A, nên một mutation cục bộ có thể làm **hai replica trả dữ liệu khác nhau** dù chúng từng đọc cùng version.
- Sự khác biệt cache-by-reference/copy-by-value khiến cùng một test `@Cacheable` có thể pass với Redis nhưng fail với Caffeine.

### 15.1. Hợp đồng nên độc lập với provider

Đừng dựa vào việc "Redis deserialize nên trả một bản khác" để cho phép mutation. Nếu hệ thống thêm Caffeine L1 để giảm độ trễ, assumption ấy không còn đúng. **Thiết kế API trả immutable snapshot hoặc copy tại biên caller**, bất kể hiện tại backend là gì.

### 15.2. Invalidation không thu hồi object đã bị phát ra

Ngay cả khi gọi `cache.invalidate(K)`, các request đang giữ reference `P` từ trước vẫn có thể sửa `P` trong bộ nhớ của chúng. Invalidation loại **mapping trong cache**, không "thu hồi" mọi reference Java đã được trả. Vì vậy, bảo vệ từ đầu bằng snapshot/ownership vẫn quan trọng.

## 16. Race condition: mutation và cập nhật phiên bản là hai vấn đề khác nhau

Giả sử cache đang giữ `revision=41` và writer commit `revision=42`.

```mermaid
sequenceDiagram
    participant A as Request A
    participant C as Caffeine L1
    participant W as Writer
    participant DB as Database
    participant B as Request B
    A->>C: GET K => reference P (revision 41)
    A->>A: P.tags.add("temporary")
    B->>C: GET K
    C-->>B: P đã bị A sửa dù revision vẫn là 41
    W->>DB: COMMIT revision 42
    W->>C: INVALIDATE K
    Note over C: Entry cũ bị loại, nhưng A/B vẫn có P
```

Có **hai lớp vấn đề**:

1. **Aliasing/mutation:** giá trị revision 41 có thể bị sửa trái phép mà revision vẫn là 41.
2. **Freshness/invalidation:** revision 41 có thể đã hết hiệu lực sau commit 42; một loader cũ còn có thể ghi lại revision 41 sau invalidate.

Snapshot bất biến giải quyết (1). Version/generation fence, invalidation sau commit và quy tắc nạp lại giải quyết (2). Nếu chỉ giữ DTO mutable nhưng tăng revision khi sửa, caller bất kỳ vẫn có thể thay version trong cache và giả mạo trạng thái; **dữ liệu cache không nên tự cho phép sửa revision**.

### 16.1. Không đủ nếu chỉ có `volatile` hoặc `synchronized`

Giả sử một value có các field volatile và mọi mutation đều được đồng bộ đúng cách. Bạn có thể ngăn **data race** ở mức JVM, nhưng vẫn chưa ngăn một request sửa thuộc tính chỉ dành cho nó rồi làm thay đổi dữ liệu được request khác chia sẻ.

**Thread safety** và **logical ownership** khác nhau. Khi mục tiêu là snapshot đọc chung, việc **không cho mutation** thường đơn giản hơn việc cho mutation rồi khóa mọi truy cập.

## 17. Kiểm thử để bắt lỗi alias trước production

Các test dưới đây giả định có `ProductSnapshot` và `BinarySnapshot` từ mục 7–8, dùng JUnit 5 và AssertJ/JUnit assertion phù hợp.

### 17.1. Sửa danh sách nguồn không làm cache đổi

```java
@Test
void sourceListMutationDoesNotEscapeIntoSnapshot() {
    List<PriceTier> tiers = new ArrayList<>();
    tiers.add(new PriceTier("base", new BigDecimal("1590000")));

    ProductSnapshot snapshot = new ProductSnapshot(
        "SKU-42",
        new BigDecimal("1590000"),
        41,
        tiers,
        Map.of("locale", "vi-VN")
    );

    tiers.clear();  // Sửa collection nguồn sau khi tạo snapshot.

    assertEquals(1, snapshot.tiers().size());
    assertThrows(UnsupportedOperationException.class,
        () -> snapshot.tiers().clear());
}
```

### 17.2. Array phải được copy ở đầu vào và đầu ra

```java
@Test
void binaryArrayIsDefensivelyCopiedBothWays() {
    byte[] source = {1, 2, 3};
    BinarySnapshot snapshot = new BinarySnapshot("img-42", source);

    source[0] = 99;                // Sửa array đầu vào.
    byte[] exposed = snapshot.content();
    exposed[1] = 88;               // Sửa array được getter trả về.

    assertEquals(1, snapshot.content()[0]);
    assertEquals(2, snapshot.content()[1]);
}
```

### 17.3. Cache value không có đường mutation qua getter

```text
1. Đưa ProductSnapshot vào Caffeine.
2. Hai request đồng thời lấy cùng entry.
3. Thử gọi các API sửa collection / nested value từ request A.
4. Assert không sửa được nội dung snapshot.
5. Assert request B luôn nhận dữ liệu theo cùng revision và schema.
```

Không nhất thiết phải so `== false` giữa hai lượt đọc; **chia sẻ cùng reference của object immutable là điều mong muốn**. Test đúng là **không thể sửa nội dung qua reference đã trả**, kể cả các lớp lồng nhau.

### 17.4. Concurrent load, invalidation và replacement

```text
Cache đang giữ snapshot revision 41.
R1 lấy snapshot 41 và giữ reference.
Writer commit revision 42, invalidate.
R2 tải và put snapshot 42 theo version guard.

Assert:
  R1 còn giữ một snapshot 41 hoàn chỉnh, không bị sửa in-place;
  R2 có thể nhận snapshot 42;
  Không có entry bị ghép field 41/42;
  Loader revision 41 đến muộn không ghi đè 42 nếu có fence.
```

### 17.5. Thay backend cache

Chạy một bộ test hành vi với **Caffeine** và, nếu có trong kiến trúc, một backend **Redis**:

- Phương thức `@Cacheable` trả cùng nội dung bất biến theo key;
- Caller không thể sửa collection lồng nhau;
- Không có leak dữ liệu giữa tenant/locale;
- Serializer đọc/ghi đúng schema/version;
- Đường refresh/invalidation tạo snapshot mới;
- Lỗi cache không bị nuốt rồi trả giá trị mutation như dữ liệu nguồn.

Mục tiêu không phải bắt hai backend có cùng object identity, mà là **cùng hợp đồng dữ liệu đúng đắn từ góc nhìn caller**.

## 18. Đánh đổi hiệu năng, cấp phát và bộ nhớ

Bài toán này thuộc DATA_CACHING nên giải pháp phải cân bằng giữa **an toàn tham chiếu** và mục tiêu **giảm tải/độ trễ**.

| Phương án | CPU mỗi miss/put | CPU mỗi hit/get | Allocation/GC | Rủi ro mutation |
| --- | --- | --- | --- | --- |
| Cache mutable object và trả alias | Thấp | Thấp | Thấp lúc đầu | **Cao**, khó kiểm soát |
| Deep-copy ở `put` nhưng trả alias ở `get` | Trung bình–cao | Thấp | Thêm khi nạp | Còn đường reader sửa |
| Giữ mutable trong cache, deep-copy ở `get` | Thấp khi nạp | **Có thể cao** | Thêm mỗi hit | Loader vẫn có alias vào cache nếu không copy khi put |
| Deep-copy ở cả `put` và `get` | Cao hơn | Cao hơn | Nhiều allocation | Tốt nếu implementation copy đúng toàn graph |
| Immutable snapshot, copy khi tạo | Vừa phải | **Thấp** | Thêm chủ yếu khi nạp/thay | **Thấp** với graph thực sự immutable |
| Immutable snapshot + copy thành DTO mutable tại biên cần thiết | Vừa phải | Chỉ cao ở biên cần copy | Có thể tối ưu theo endpoint | Rõ ownership và ít copy thừa |

**Không có con số hiệu năng cố định**: chi phí phụ thuộc kích thước graph, serializer, số lần hit, tỉ lệ miss, contention và GC của JVM. Một snapshot gồm 5 field bất biến rất rẻ; sao chép một biểu đồ dữ liệu 20 MB trên mỗi hit có thể làm mất phần lớn lợi ích của cache.

### 18.1. Mô hình chi phí đơn giản

Giả sử một entry được nạp một lần và đọc 1.000 lần trong vòng đời:

```text
Copy-on-put, immutable snapshot:
  ~ 1 lần ánh xạ/sao chép khi load, sau đó chia sẻ object đọc

Copy-on-get:
  ~ 1.000 lần sao chép khi hit (và có thể thêm lần copy khi put)
```

Đây chỉ là **đếm số lần copy theo giả định**, không phải benchmark CPU. Trong workload ít hit hoặc object rất nhỏ, chênh lệch có thể không quan trọng. Với cache hit cao, thiết kế immutable snapshot thường có lợi rõ về allocation.

### 18.2. Đo bằng JMH và quan sát heap/GC

Nếu tối ưu ở mức chi phí micro:

- Dùng **JMH** để đo throughput/latency của phương pháp ánh xạ snapshot, deep-copy và read-path; tránh vòng lặp benchmark thủ công bị JIT tối ưu sai.
- Dùng profiler để đo allocation rate, retained heap, tỷ lệ GC, số object được tạo mỗi hit.
- Test cả p95/p99 dưới concurrency thật và kích thước payload đại diện, không chỉ `System.nanoTime` một lần.
- Kiểm tra `maximumSize/maximumWeight`, payload size, evictions và memory pressure sau khi nạp dữ liệu.
- Quan sát chi phí deserialize của Redis nếu có L2; cache-by-value qua network khác hoàn toàn đường L1.

**Đừng bỏ defensive copy quan trọng chỉ vì benchmark nhanh hơn vài microsecond** khi hậu quả có thể là trả dữ liệu giá/quyền sai hoặc lộ thông tin request khác.

## 19. Quan sát lỗi mutation trong vận hành

Các thống kê hit/miss/load/eviction thường **không phát hiện được object bị sửa in-place**. Nên bổ sung kiểm chứng phù hợp:

| Dấu hiệu / metric gợi ý | Điều cần phát hiện |
| --- | --- |
| `cache_value_revision_mismatch_total` | Giá trị cache khác revision nguồn hoặc revision kỳ vọng |
| `cache_value_checksum_mismatch_total` | Snapshot lẽ ra bất biến nhưng checksum trong mẫu kiểm chứng thay đổi |
| `cache_cross_tenant_mismatch_total` | Cache key/value sai tenant hoặc phạm vi dữ liệu |
| `cache_entry_estimated_bytes` / heap retained | Payload/memory tăng bất thường ngoài chính sách weight |
| `cache_hit_rate`, `load_duration_ms`, `evictions` | Hiệu quả và tác động của cách copy/snapshot |
| `jvm_allocation_rate` / `gc_pause_p99` | Deep-copy trên đường hit có tăng allocation hay không |
| `cache_stale_fill_rejected_total` | Số loader revision cũ bị version fence từ chối |
| `cache_snapshot_build_failures_total` | Lỗi ánh xạ entity/serialization/nested null khi tạo snapshot |

Các tên metric là **gợi ý triển khai**, không phải các metric có sẵn của Caffeine/Spring Cache. Không gắn cache key cụ thể, ID người dùng hoặc payload nhạy cảm thành label metric gây cardinality và rủi ro bảo mật.

Một cách phát hiện lỗi trong test/staging là lưu checksum của một snapshot đã được tạo, sau đó định kỳ kiểm tra **cùng object** chưa từng bị thay mà checksum thay đổi. Trong production, cách này có overhead và có thể che giấu nguyên nhân nếu được dùng thay cho thiết kế bất biến; dùng nó như một **cơ chế chẩn đoán**, không phải bảo đảm chính.

## 20. Quy tắc chọn giải pháp

| Nếu... | Thì nên... | Tránh... |
| --- | --- | --- |
| Cache phục vụ nhiều request/thread cùng key | Lưu snapshot bất biến và chia sẻ an toàn | Trả object có setter để caller tùy ý sửa |
| Loader nhận JPA entity | Map thành DTO immutable/detached | Đưa trực tiếp entity sống vào cache |
| Value có collection lồng nhau | Copy collection và chuyển từng phần tử thành value immutable | Chỉ bọc `unmodifiableList` quanh source còn mutable |
| Value có `byte[]` / `Date` | Defensive copy ở mọi biên ownership hoặc đổi sang kiểu immutable | Cho caller nhận trực tiếp mutable backing data |
| Cần sửa response theo request | Copy hoặc map từ snapshot sang response DTO riêng | Thêm field request vào object cache chung |
| Một giá trị nguồn thay đổi | Tạo snapshot revision mới, replace/invalidate theo hợp đồng | Sửa nhiều field in-place mà không có version |
| Key phụ thuộc tenant/locale | Dùng immutable key có đủ chiều dữ liệu | Mutable key hoặc bỏ bối cảnh khỏi key |
| Có Caffeine L1 + Redis L2 | Duy trì hợp đồng immutable ở tầng ứng dụng | Phụ thuộc Redis deserialize để che lỗi L1 |
| Cần tối ưu chi phí copy | Đo JMH/GC và giảm số lần copy không cần thiết | Bỏ kiểm soát ownership để có hit nhanh hơn |

## 21. Những nhầm lẫn phổ biến

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Caffeine thread-safe nên mọi value cũng thread-safe.” | Caffeine bảo vệ cấu trúc cache; value bên trong cần thiết kế riêng. |
| “Dùng `record` thì không sửa được dữ liệu.” | Record chỉ chặn gán lại field; nested `List/Map/array` vẫn có thể mutable. |
| “`Collections.unmodifiableList` là snapshot.” | Nó có thể là view lên list nguồn còn sửa được. |
| “`List.copyOf` đã deep-copy mọi phần tử.” | Nó không nhân bản object mutable bên trong collection. |
| “Chỉ copy ở `put` là đủ.” | Caller có thể sửa object khi đọc qua `get` nếu cache giữ mutable value. |
| “Chỉ copy ở `get` là đủ.” | Loader vẫn có thể sửa object nguồn sau `put` nếu alias được giữ. |
| “TTL/invalidation bảo vệ khỏi mutation qua reference.” | Nội dung object có thể đổi mà không có lệnh cập nhật cache. |
| “`volatile` bảo vệ toàn bộ logic sửa object.” | Không tự tạo atomic snapshot cho nhiều field hoặc bảo vệ ownership. |
| “Redis trả bản khác nên code `@Cacheable` luôn an toàn.” | Caffeine L1 có thể giữ cùng Java reference; deserialized DTO vẫn có thể mutable. |
| “`asMap().compute` làm mọi thứ trong object thành nguyên tử.” | Compute bảo vệ thao tác thay mapping, không mọi mutation qua alias khác. |
| “JPA entity đọc từ repository là một DTO thuần.” | Entity có vòng đời persistence, dirty tracking và proxy/association. |
| “Hit rate cao nghĩa là giá trị đúng.” | Cache có thể hit một object đã bị caller sửa sai. |

## 22. Tự kiểm tra

**Câu 1.** Một `record Product(List<String> tags)` được tạo từ `ArrayList` rồi đưa vào Caffeine. Record có thật sự bất biến sâu không? Đường mutation nào còn tồn tại?

**Câu 2.** Tại sao `Collections.unmodifiableList(source)` chưa đủ nếu loader vẫn giữ `source`?

**Câu 3.** `List.copyOf(List<MutableLine>)` có làm các `MutableLine` bất biến không? Cần thay đổi thiết kế thế nào?

**Câu 4.** Record chứa `byte[] content` chỉ gọi `clone()` trong constructor nhưng trả field gốc từ accessor. Caller có thể làm gì?

**Câu 5.** Một caller gọi `cache.getIfPresent(K)` rồi sửa field `price` của object mutable. Tại sao không có `cache.put` mà request khác vẫn thấy giá mới?

**Câu 6.** Vì sao cache key chứa một field mutable được dùng trong `hashCode` có thể gây lỗi lookup và invalidation?

**Câu 7.** Có thể giải quyết data race bằng `synchronized` rồi cho request A tự sửa nhãn request-specific trên object cache dùng chung không? Tại sao?

**Câu 8.** Khi sửa sản phẩm từ revision 41 sang 42, vì sao tạo snapshot mới và thay entry thường dễ kiểm soát hơn sửa ba field của object cũ?

**Câu 9.** Redis L2 trả một DTO mới sau deserialize, nhưng App A cất DTO đó vào Caffeine L1. Caller của App A sửa một danh sách trong DTO. Caffeine có an toàn không?

**Câu 10.** Nếu `maximumWeight` được tính lúc put nhưng danh sách mutable trong value tăng lên gấp 100 lần sau đó, giả định quản lý bộ nhớ có thể gặp vấn đề gì?

**Câu 11.** Khi dùng Spring `@Cacheable` trên một phương thức trả JPA entity, những rủi ro nào xuất hiện nếu backend là Caffeine?

**Câu 12.** Một hệ thống đã chuyển sang immutable snapshot nhưng loader cũ vẫn có thể publish revision 41 sau invalidation revision 42. Immutable snapshot có giải quyết hết lỗi độ mới không?

### Đáp án gợi ý

1. **Không.** Caller có thể sửa `tags` qua getter hoặc qua `ArrayList` gốc nếu vẫn giữ tham chiếu.
2. View chỉ chặn sửa qua view; sửa `source` vẫn làm nội dung view thay đổi.
3. **Không.** Copy cấu trúc list là shallow đối với phần tử; nên ánh xạ mỗi phần tử sang value immutable hoặc deep-copy đúng graph.
4. Caller sửa array được trả từ getter, trực tiếp làm thay đổi nội dung cache. Cần copy lúc trả.
5. Cache giữ tham chiếu tới cùng object; thay đổi trạng thái object có hiệu lực với mọi alias.
6. Hash/equality đổi sau khi lưu khiến key có thể không được tìm thấy đúng theo cấu trúc hash; một số mục khó invalidation.
7. **Không đủ.** Đồng bộ có thể giảm data race, nhưng nhãn của A vẫn bị chia sẻ cho B; đó là lỗi ownership.
8. Replacement giúp reader thấy một snapshot hoàn chỉnh, không tổ hợp field cũ/mới; có thể gắn revision để kiểm soát ghi lùi.
9. **Không.** Khi ở L1, DTO là Java reference dùng chung cho request cùng instance; phải immutable/copy ở biên.
10. Trọng số cache đã ghi nhận có thể không phản ánh heap thực, làm memory vượt kỳ vọng mà eviction không phản ánh thay đổi sâu.
11. Mutable entity, lazy proxy, dirty checking, session lifecycle và lộ state chưa commit; nên map entity thành DTO immutable.
12. **Không.** Snapshot bảo vệ khỏi mutation qua alias; vẫn cần invalidation/version/generation fence để ngăn stale fill.

## 23. Checklist trước khi đưa vào production

- [ ] Cache key được xây từ các thành phần **bất biến và đủ phạm vi** tenant/locale/quyền/version cần thiết.
- [ ] Cache value có hợp đồng ownership rõ: **immutable snapshot** hoặc **copy hai chiều** được kiểm chứng.
- [ ] Không cache trực tiếp JPA entity/ORM proxy đang gắn với persistence context.
- [ ] Các collection lồng nhau có phần tử immutable; không coi shallow copy là deep copy.
- [ ] Các `byte[]`, `Date` và mutable buffer có defensive copy ở biên cần thiết.
- [ ] Response/request-specific DTO không được sửa trực tiếp object trả từ cache.
- [ ] Các update tạo snapshot mới, không sửa in-place nhiều field của entry chung.
- [ ] Đã kiểm thử mutation sau `put`, mutation qua `get`, nested collection và array.
- [ ] Đã kiểm thử concurrency, invalidation/revision và late loader riêng với aliasing.
- [ ] Hợp đồng không phụ thuộc việc backend hiện tại là Redis hay Caffeine.
- [ ] Đã đo allocation/GC và bộ nhớ sau khi áp dụng copy/snapshot.
- [ ] TTL, eviction, invalidation và version vẫn có chính sách độc lập để bảo vệ độ mới.

**Kết luận:** Trong **DATA_CACHING**, cache trong JVM hiệu quả vì có thể trả ngay một **tham chiếu tới object đã lưu**. Nhưng chính lợi thế này trở thành lỗi nếu object hoặc bất kỳ thành phần lồng nào còn bị sửa qua một alias khác. **Chuyển dữ liệu sang snapshot bất biến khi nạp, không phát mutable backing reference, dùng key ổn định và thay cả snapshot khi cập nhật** là cách thường đơn giản nhất để giữ giá trị cache đúng mà vẫn hạn chế allocation trên mỗi hit. Chỉ khi quyền sở hữu bộ nhớ và tính nhất quán phiên bản được kiểm soát riêng rẽ, Caffeine/Spring Cache mới thực sự giảm độ trễ và tải nguồn mà không hy sinh tính đúng đắn.
