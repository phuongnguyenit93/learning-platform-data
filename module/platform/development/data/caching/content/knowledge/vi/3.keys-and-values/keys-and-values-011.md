# Tránh đối tượng có thể bị thay đổi sau khi đưa vào cache

## 1. Mục tiêu và vấn đề thực tế

Trong chương **Khóa và giá trị** của module **DATA_CACHING**, thiết kế cache không dừng ở việc tìm đúng key. **Value** được đặt vào cache cũng phải giữ ý nghĩa ổn định trong suốt thời gian được tái sử dụng. Nếu một đối tượng bị sửa sau khi đã cache, request khác có thể nhận dữ liệu mà nguồn chân lý chưa từng xác nhận.

Xét API trả về danh sách nhãn của sản phẩm. Một luồng nạp danh sách từ database, đưa vào Caffeine rồi trả cho client. Để tùy biến response, đoạn code khác thêm nhãn `"Gợi ý"` vào danh sách lấy từ cache. Nếu danh sách đó là cùng một đối tượng đang nằm trong cache, mọi request về sau đều nhìn thấy nhãn mới, kể cả khi database chưa thay đổi. Đây là **lỗi chia sẻ tham chiếu và thay đổi ngoài ý muốn**, không phải cơ chế cập nhật cache hợp lệ.

Kết thúc bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **value bằng tham chiếu** và **value được serialize thành bản sao**.
2. Nhận diện các đường làm thay đổi đối tượng cache: sửa trước/sau `put`, sửa kết quả `get`, sửa phần tử lồng nhau và sửa **key** có cấu trúc mutable.
3. Thiết kế **immutable snapshot**, dùng defensive copy đúng chỗ và tránh hiểu nhầm về record, `final`, `List.copyOf` hay unmodifiable view.
4. Áp dụng đúng nguyên tắc với **Caffeine**, **Redis**, **Spring Cache** và đối tượng từ ORM.
5. Kiểm chứng tính đúng đắn bằng thử nghiệm đồng thời, kiểm tra aliasing, cập nhật nguồn chân lý và các chỉ số vận hành.

Mục tiêu chung của DATA_CACHING là giảm độ trễ và tải nguồn dữ liệu **mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Một cache hit nhanh nhưng trả dữ liệu bị một request khác tự ý sửa là thất bại về tính đúng đắn.

## 2. Gốc rễ: cache có thể giữ cùng tham chiếu mà code đang sử dụng

Với một cache trong tiến trình như Caffeine, thông thường giá trị đưa vào cache là **tham chiếu đến cùng đối tượng Java**, chứ cache không tự deep-copy object graph.

~~~mermaid
flowchart LR
    W["Luồng nạp dữ liệu"] -->|"put(key, value)"| E["Entry trong Caffeine"]
    E -->|"giữ tham chiếu"| O["Một MutableProductDto trong heap"]
    A["Request A"] -->|"get(key): cùng tham chiếu"| O
    B["Request B"] -->|"get(key): cùng tham chiếu"| O
    T["Tác vụ nền còn giữ value"] -->|"sửa thuộc tính"| O
~~~

Ví dụ Java minh họa trực tiếp:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.ArrayList;
import java.util.List;

Cache<String, List<String>> cache = Caffeine.newBuilder()
    .maximumSize(100)
    .build();

List<String> source = new ArrayList<>(List.of("new", "sale"));
cache.put("product:123:tags", source);

source.add("internal"); // Sửa chính đối tượng cache đang giữ.

List<String> firstHit = cache.getIfPresent("product:123:tags");
// firstHit chứa ["new", "sale", "internal"].
firstHit.clear();        // Request nhận dữ liệu cũng có thể sửa cache.

List<String> secondHit = cache.getIfPresent("product:123:tags");
// secondHit là danh sách rỗng.
~~~

**Không có lệnh `cache.put` mới** sau các lần sửa trên. Đó là điểm nguy hiểm: giá trị cache đã thay đổi do **aliasing** (nhiều biến trỏ tới cùng vùng dữ liệu), khiến log ghi cache, TTL và sự kiện invalidation không phản ánh được việc dữ liệu bị biến đổi.

Một đối tượng mutable có thể thay đổi bằng setter, `add/remove/clear` trên collection, sửa phần tử array, thay field lồng nhau, hoặc gián tiếp qua thư viện nhận tham chiếu. Không cần người lập trình chủ động viết “update cache” thì sự cố vẫn xảy ra.

### Những hậu quả thường gặp

| Biểu hiện | Nguyên nhân | Tác động |
| --- | --- | --- |
| Request B nhìn thấy thay đổi do request A thêm vào response | Hai request dùng chung một object mutable | Rò rỉ trạng thái giữa request; có thể lộ dữ liệu nếu response cá nhân hóa |
| Value đổi trong khi TTL chưa hết | Code khác sửa tham chiếu | Không thể lý giải freshness chỉ qua thời điểm `put` |
| Cache chứa object ở trạng thái cập nhật dở | Nhiều thread sửa các trường rời rạc | Có thể trả tổ hợp dữ liệu không nhất quán hoặc gây lỗi runtime |
| L1 Caffeine khác nội dung L2 Redis | L1 object bị sửa tại chỗ | Hai tầng cùng key nhưng khác dữ liệu |
| Cache hit hợp lệ nhưng dữ liệu khác database | Mutable object bị chỉnh ngoài luồng nghiệp vụ | Số liệu hit ratio tốt vẫn che giấu lỗi correctness |

**Phân biệt hai khái niệm:** *dữ liệu cũ* là một snapshot từng đúng nhưng chưa cập nhật theo nguồn chân lý; *dữ liệu bị đột biến ngoài ý muốn* có thể chưa từng là trạng thái hợp lệ ở nguồn. TTL ngắn có thể giới hạn thời gian tồn tại của bản cũ, nhưng không làm hành vi sửa tham chiếu trở nên đúng.

## 3. Các đường làm thay đổi value sau khi cache

### 3.1. Giữ tham chiếu từ trước khi `put`

~~~java
List<String> tags = new ArrayList<>(List.of("public"));
cache.put("tags:123", tags);

// Một tác vụ khác vẫn giữ biến tags:
tags.add("temporary");
~~~

Object trong cache bị thay đổi dù đoạn code thực hiện thao tác sửa không có quyền truy cập cache. Vì vậy, “chỉ không cho caller sửa kết quả get” là chưa đủ: phải **ngắt luôn liên kết với dữ liệu gốc khi đưa vào cache**.

### 3.2. Sửa kết quả `get` hoặc `@Cacheable`

~~~java
List<String> cachedTags = cache.getIfPresent("tags:123");
cachedTags.add("selected-for-this-request");
~~~

Nếu một controller bổ sung trường chỉ dành cho người dùng hiện tại vào object lấy từ cache, request tiếp theo có thể nhìn thấy thông tin của người trước. Nguy cơ lớn hơn khi key không phân biệt tenant, user, quyền truy cập hoặc các điều kiện ảnh hưởng response.

Nguyên tắc ở biên API: **cache value là dữ liệu chỉ đọc**. Nếu response cần bổ sung thuộc tính đặc thù request, tạo **response object mới** từ snapshot thay vì sửa snapshot.

### 3.3. Sửa object lồng nhau khi collection bên ngoài đã khóa

~~~java
class MutableTag {
    String label;
    MutableTag(String label) { this.label = label; }
    void rename(String newLabel) { this.label = newLabel; }
}

List<MutableTag> raw = new ArrayList<>();
raw.add(new MutableTag("public"));

List<MutableTag> snapshot = List.copyOf(raw);
snapshot.add(new MutableTag("other")); // UnsupportedOperationException

snapshot.get(0).rename("private");     // VẪN thay đổi được phần tử!
~~~

`List.copyOf` tạo list không thể thay đổi cấu trúc và lấy snapshot các tham chiếu phần tử; nó **không tự deep-copy phần tử**. Nếu phần tử vẫn mutable, đường sửa lồng nhau vẫn tồn tại. Ví dụ trên cố ý minh họa hai thao tác độc lập: lệnh `add` ném exception và sẽ dừng luồng thực thi tại đó nếu không được bắt; lệnh `rename` mô tả một thao tác khác vẫn có thể thành công.

### 3.4. “Sửa tại chỗ để cập nhật cache” nhưng không kiểm soát phiên bản

~~~java
MutableProduct p = cache.getIfPresent("product:123");
p.setPrice(newPrice);
p.setStock(newStock);
~~~

Đây không phải một transaction. Thread khác có thể đọc được **giá mới và tồn kho cũ**. Trong hệ nhiều instance, chỉ cache của instance đang sửa thay đổi; Redis hoặc Caffeine ở instance khác không tự đồng bộ. Nếu ghi database thất bại, cache có thể đã chứa trạng thái chưa commit.

Đúng hơn là cập nhật ở **nguồn chân lý**, sau đó **evict** hoặc **thay thế bằng một snapshot mới** theo chiến lược nhất quán đã thiết kế.

## 4. Phân biệt các mức “bất biến” trong Java

Một lớp khai báo `final` hoặc dùng Java `record` chưa chắc đã có dữ liệu bất biến từ bên trong.

| Kỹ thuật | Ngăn được gì? | Điều không được đảm bảo |
| --- | --- | --- |
| `final` trên field tham chiếu | Không thể gán lại field sau khi khởi tạo | Object được trỏ tới vẫn có thể bị sửa |
| `record Product(String id, List<Tag> tags)` | Không có setter thông thường, field tham chiếu là final | Caller có thể giữ và sửa list truyền vào; record accessor trả lại cùng list |
| `Collections.unmodifiableList(source)` | Không thể sửa thông qua wrapper | Nếu `source` còn bị sửa, wrapper vẫn phản ánh thay đổi |
| `List.copyOf(source)` | Không cho sửa list, tách list khỏi thay đổi cấu trúc ở nguồn | Không deep-copy object mutable nằm trong list |
| `new ArrayList<>(source)` | Tách cấu trúc list ở một thời điểm | List mới vẫn sửa được; phần tử vẫn là các tham chiếu cũ |
| Immutable DTO + field lồng nhau immutable + defensive copy | Ngắt đường sửa value sau khi tạo snapshot | Không tự đồng bộ khi database thay đổi |
| Redis serialize/deserialize | Thường tách object trong JVM khỏi bản bytes lưu ở Redis | Không thay thế schema, TTL/invalidation và kiểm soát đồng thời |

Java có những kiểu phù hợp để xây snapshot: `String`, `BigDecimal`, `Instant`, `LocalDate`, enum, primitive và record chỉ chứa các kiểu đó. Các kiểu cần cẩn trọng gồm `Date` cũ, `Calendar`, `StringBuilder`, `byte[]`, `ByteBuffer`, `ArrayList`, `HashMap`, JPA entity, object JSON có thể sửa như Jackson `ObjectNode`.

Lưu ý: “immutable” nói về cấu trúc object ở phía ứng dụng, không có nghĩa dữ liệu được hệ thống nguồn xác nhận là vĩnh viễn. Một `ProductSnapshot` bất biến vẫn có thể bị stale sau khi giá sản phẩm đổi trong database.

## 5. Cách tiếp cận ưu tiên: tạo snapshot bất biến trước khi đưa vào cache

### 5.1. Thiết kế DTO chỉ chứa giá trị ổn định

Mẫu dưới đây dùng Java 17 trở lên:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record TagSnapshot(String code, String displayName) {
    TagSnapshot {
        Objects.requireNonNull(code, "code");
        Objects.requireNonNull(displayName, "displayName");
    }
}

record ProductSnapshot(
    String id,
    BigDecimal price,
    List<TagSnapshot> tags,
    Instant updatedAt
) {
    ProductSnapshot {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(price, "price");
        Objects.requireNonNull(updatedAt, "updatedAt");
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

Trong hợp đồng này:

- `String`, `BigDecimal` và `Instant` đều là kiểu bất biến.
- `TagSnapshot` chỉ gồm hai `String` nên bản thân phần tử bất biến.
- `List.copyOf(tags)` tách phần container khỏi list gốc và trả list không thể sửa. Vì từng phần tử cũng bất biến, **toàn bộ đường truy cập public trong object graph này là chỉ đọc**.
- Constructor từ chối `null` cho các trường bắt buộc. Nếu nghiệp vụ thực sự cho phép giá trị null, phải mã hóa rõ và xử lý chủ động; không bỏ qua chỉ để làm `List.copyOf` chạy được.

Trong ví dụ này, danh sách nhãn có thứ tự hiển thị. Nếu nghiệp vụ định nghĩa nhãn là tập hợp, có thể sort/deduplicate từ lúc dựng snapshot, nhưng đó là quyết định về ngữ nghĩa dữ liệu chứ không phải yêu cầu của tính bất biến.

### 5.2. Tách từ entity/DTO mutable tại biên nạp dữ liệu

Giả sử repository trả một entity có list tag có thể sửa. Thay vì đưa nguyên entity vào cache, ánh xạ từng trường sang snapshot:

~~~java
ProductEntity product = repository.findById(productId).orElseThrow();

ProductSnapshot snapshot = new ProductSnapshot(
    product.getId(),
    product.getPrice(),
    product.getTags().stream()
        .map(t -> new TagSnapshot(t.getCode(), t.getDisplayName()))
        .toList(),
    product.getUpdatedAt()
);

cache.put(cacheKey, snapshot);
~~~

Đây là đoạn mã minh họa bên trong một service đã khai báo `repository`, `cache`, `productId` và `cacheKey`. Điểm quan trọng là **không giữ tham chiếu tới `ProductEntity` hay `MutableTag`**. Nếu repository trả entity nằm trong persistence context, nên xây snapshot khi các trường cần thiết còn truy cập được và có cơ chế transaction/phiên bản dữ liệu phù hợp.

Một cách khác là truy vấn trực tiếp vào projection DTO bất biến; có thể giảm chi phí hydrate entity và hạn chế quan hệ lazy. Chỉ cache các trường thực sự cần dùng, tránh sao chép cả graph lớn với những quan hệ không được kiểm soát.

### 5.3. Dùng snapshot trong Caffeine

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();

// Nhận một snapshot bất biến đã tạo từ nguồn chân lý:
cache.put("product:v2:tenant:42:id:123", snapshot);

ProductSnapshot hit =
    cache.getIfPresent("product:v2:tenant:42:id:123");

// hit.tags().add(new TagSnapshot("x", "X")); // Bị từ chối.
~~~

Key trên là **minh họa**: phải đưa thêm locale, mức giá, quyền hoặc biến thể ảnh hưởng kết quả nếu nghiệp vụ yêu cầu. TTL và maximumSize là giá trị ví dụ, cần xác định bằng khả năng chấp nhận stale, footprint bộ nhớ và số liệu thực tế.

Vì object graph bất biến, việc Caffeine trả lại **chính tham chiếu đó** là an toàn đối với đường sửa được kiểm soát trong Java: không cần deep-copy toàn bộ value trên mỗi cache hit. Điều này vừa bảo vệ correctness vừa giữ lợi ích latency của cache local.

### 5.4. Response riêng cho từng request: tạo một object mới

Nếu API muốn bổ sung trạng thái “đã thích” theo user, đừng ghi `likedByCurrentUser` vào `ProductSnapshot` dùng chung:

~~~java
record ProductResponse(
    String id, BigDecimal price, List<TagSnapshot> tags, boolean liked
) {}

ProductResponse response = new ProductResponse(
    snapshot.id(),
    snapshot.price(),
    snapshot.tags(),
    userLikeService.hasLiked(userId, snapshot.id())
);
~~~

`ProductResponse` trong ví dụ cũng an toàn về tính bất biến khi được tạo từ `ProductSnapshot` và các kiểu đã nêu. Giá trị `liked` của từng người dùng nằm ở **response mới**, không làm thay đổi snapshot của sản phẩm. Nếu response cần collection mutable để xử lý thêm, có thể tạo bản sao vào vùng dữ liệu riêng của request và đảm bảo không còn tham chiếu mutable dùng chung.

## 6. Defensive copy: sao chép ở đầu vào, đầu ra và mọi tầng lồng nhau

Không phải mọi dữ liệu có thể dùng thẳng `String` hoặc record bất biến. Khi thiết kế một object nhận và trả dữ liệu mutable, hãy xem xét **cả hai chiều**.

### 6.1. Chỉ copy ở constructor có thể chưa đủ

~~~java
record BinarySnapshot(byte[] payload) {
    public BinarySnapshot {
        payload = payload.clone(); // Ngắt alias từ caller khi khởi tạo.
    }

    public byte[] payload() {
        return payload.clone();    // Không để caller sửa array nội bộ.
    }
}
~~~

Nếu bỏ bước copy trong constructor, người tạo object còn giữ array có thể thay đổi byte sau khi cache. Nếu bỏ bước copy trong accessor, người nhận `payload()` có thể thay đổi byte bên trong snapshot. Mẫu trên bảo vệ các byte khỏi thay đổi qua hai đường ấy, dù việc dùng `byte[]` trong record còn đòi hỏi cân nhắc riêng về `equals`/`hashCode` (array so sánh theo tham chiếu mặc định).

Tùy yêu cầu, giải pháp còn đơn giản hơn là chuyển dữ liệu nhỏ sang dạng giá trị bất biến, hoặc cung cấp API đọc không cho sửa và không để lộ backing storage.

### 6.2. Unmodifiable view không phải defensive snapshot

~~~java
List<String> original = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(original);
List<String> copy = List.copyOf(original);

original.add("B");

// view giờ chứa "A", "B"; copy vẫn chỉ chứa "A".
~~~

`Collections.unmodifiableList(original)` chỉ cấm thao tác thay đổi **thông qua view**. Trong khi đó, `List.copyOf(original)` lấy một snapshot cấu trúc và giữ nó không sửa được. Nhưng cả hai đều không deep-copy phần tử mutable.

### 6.3. Đối với object graph nhiều lớp

Giả sử value có dạng:

~~~text
CatalogSnapshot
└── categories: List<Category>
    ├── Category(id, labels: Map<Locale, String>)
    └── Category(id, images: List<Image>)
                                └── Image(width, content: byte[])
~~~

Để snapshot thực sự bất biến:

- Tạo `CategorySnapshot`, `ImageSnapshot` với các field bất biến.
- Copy container cho từng list/map lồng nhau; không chỉ copy list ngoài cùng.
- Tạo bản sao của `byte[]` ở cả đầu vào và điểm trả dữ liệu, hoặc đổi mô hình lưu byte để không lộ tham chiếu có thể sửa.
- Kiểm tra các reference chia sẻ qua graph, callback/getter, builder hoặc object do framework cung cấp.
- Quy định rõ quy tắc với `null`, đối tượng đệ quy, graph có vòng, kích thước payload và thứ tự collection.

Deep-copy tùy tiện bằng JSON serialize/deserialize cũng có chi phí CPU, cấp phát và có thể làm mất type/metadata hoặc dẫn đến lỗi nếu object chứa lazy proxy. Nên ưu tiên **mapping chủ động sang DTO snapshot nhỏ**, có schema và field rõ ràng.

## 7. Cả cache key cũng không được phụ thuộc đối tượng mutable

Trong phần này, trọng tâm là value, nhưng việc sửa **key** còn khiến cache hành xử khó lường hơn. Nhiều cấu trúc hash sử dụng `equals` và `hashCode` của key tại thời điểm chèn và tra cứu. Khi trường tham gia tính hash bị đổi, truy cập mục đã lưu có thể thất bại hoặc cho hành vi không mong muốn.

~~~java
record SearchKey(String tenant, List<String> brands) {}

List<String> brands = new ArrayList<>(List.of("A"));
SearchKey key = new SearchKey("42", brands);
cache.put(key, result);

brands.add("B"); // key.hashCode() đã có thể đổi do nội dung list thay đổi.

// Không thể giả định cache.getIfPresent(key) còn định vị đúng entry cũ.
~~~

Đoạn trên là ví dụ với cache được khai báo cho kiểu `SearchKey` và value `result` phù hợp. Bản thân record không bảo vệ list. Kỹ thuật an toàn hơn là dựng key từ các tham số **đã parse/normalize**, sau đó dùng `String` bất biến, hoặc:

~~~java
record StableSearchKey(String tenant, List<String> brands) {
    StableSearchKey {
        brands = List.copyOf(brands);
    }
}
~~~

Đoạn này an toàn khi `tenant` và từng phần tử `brands` là `String` bất biến, và thứ tự list mang đúng ngữ nghĩa. Nếu `brands` là **tập hợp**, hãy sort và loại trùng theo hợp đồng nghiệp vụ trước khi tạo key. Với tham số có thứ tự, giữ nguyên thứ tự. Nếu nhiều instance/ ngôn ngữ cùng sinh key Redis, cần thêm quy tắc serialization canonical nhất quán.

**Đừng khắc phục bằng cách chỉ tạo giá trị `hashCode` một lần cho một key còn mutable.** Khi nội dung đổi mà hash cố định, `equals` và quan hệ nhận dạng có thể mâu thuẫn; ý nghĩa key vẫn thay đổi sau khi cache. Đúng là không để key thay đổi.

## 8. So sánh cụ thể Caffeine, Redis và Spring Cache

Ba công cụ này không tạo ra cùng một hành vi chia sẻ object:

| Trường hợp | Caffeine cache trong JVM | Redis cache qua serializer | Spring Cache abstraction |
| --- | --- | --- | --- |
| `put(value)` với Java object mutable | Thường giữ **cùng tham chiếu** object | Thường serialize thành dữ liệu bytes khi ghi | Phụ thuộc provider được `CacheManager` chọn |
| Sửa object gốc sau `put` | Có thể làm value đã cache đổi ngay | Thường **không** đổi bytes đã ghi; phải `SET`/ghi lại để cập nhật | Với Caffeine tương tự local, với Redis tương tự Redis |
| `get` rồi sửa kết quả | Có thể sửa chính value mà request khác thấy | Thường chỉ sửa object vừa deserialize ở JVM hiện tại | Phụ thuộc provider và cấu hình |
| Nhiều instance ứng dụng | Mỗi instance có object riêng | Có thể dùng chung bytes/value đã lưu trên Redis | Chỉ là lớp API; không tự đồng bộ các instance |
| Invalidation/freshness | TTL/evict tại từng instance | TTL/DEL/update trên Redis | Annotation và provider quyết định thao tác; phải phối hợp với transaction và các tầng khác |

**“Thường” là chủ ý:** hành vi thực tế còn tùy serializer, cache adapter, cách code giữ reference và việc có thêm L1 local hay không. Một giải pháp có thể cache object Java ở L1 và bytes ở L2 cùng lúc; kiểm thử phải đi qua **đúng đường gọi** của hệ thống thực.

### 8.1. Caffeine: bảo vệ value trước khi `put` và sau khi `get`

Với Caffeine, nếu caller nhận trực tiếp một `List`, `Map` hoặc entity mutable, đừng coi “cache có TTL” là lớp bảo vệ. Kiểm soát từ API kiểu dữ liệu: cache `ProductSnapshot` bất biến, hoặc mỗi lần trả kết quả tạo bản sao độc lập.

Khi cache theo hàm nạp:

~~~java
ProductSnapshot product = productCache.get(
    "product:v2:tenant:42:id:123",
    key -> loadImmutableProductSnapshotFromDb(key)
);
~~~

Loader phải xây snapshot an toàn **trước khi** publish. `Cache.get(key, mappingFunction)` hỗ trợ phối hợp tính toán cho cùng key trong một instance theo hợp đồng Caffeine, nhưng điều đó **không biến value mutable thành thread-safe** và cũng không phối hợp giữa nhiều JVM.

### 8.2. Redis: serialize value giúp tách tham chiếu, nhưng vẫn cần snapshot

Ví dụ quy trình thông dụng:

~~~text
Service A:
  productMutable -> serialize -> Redis SET "product:123" (bytes) EX 120

Service B:
  Redis GET -> deserialize -> productCopyInServiceB
~~~

Khi Service A sửa `productMutable` **sau khi serialization hoàn tất**, bytes ở Redis thường vẫn giữ giá trị đã ghi. Sửa `productCopyInServiceB` cũng thường không làm Redis thay đổi nếu không có một lần ghi lại.

Tuy nhiên, vẫn phải tránh:

- **Sửa object cùng lúc serializer đang đọc**: có thể tạo payload không nhất quán hoặc exception.
- Caching thêm một bản L1 mutable: dù Redis an toàn theo bytes, L1 vẫn bị aliasing.
- Dùng serializer cho phép chia sẻ tham chiếu trong một adapter hoặc object cache bổ sung mà không được kiểm chứng.
- Serialize entity/proxy chưa ổn định, object graph quá lớn, field nhạy cảm hoặc type không có hợp đồng schema rõ ràng.
- Giả định cache bytes là nguồn chân lý: khi database thay đổi, value Redis vẫn phải được invalidation/refresh.

Đặt TTL và eviction riêng để giới hạn độ mới/dung lượng; giữ schema value tương thích khi triển khai code mới. Sự tách tham chiếu do serialization không thay thế quy tắc nhất quán nghiệp vụ.

### 8.3. Spring Cache: `@Cacheable` không tạo object bất biến

Ví dụ một service có thể trả snapshot:

~~~java
@Service
class ProductQueryService {
    @Cacheable(
        cacheNames = "productSnapshots",
        key = "'v2:tenant:' + #tenantId + ':product:' + #productId"
    )
    public ProductSnapshot getProduct(
        String tenantId, String productId
    ) {
        return productRepository.loadSnapshot(tenantId, productId);
    }
}
~~~

Đây là ví dụ rút gọn; `productRepository.loadSnapshot` phải trả một object graph thực sự bất biến, và ứng dụng phải có `@EnableCaching` cùng `CacheManager` phù hợp. Nếu trả `MutableProductDto` thay `ProductSnapshot` thì:

- Với provider local như Caffeine, `@Cacheable` có thể trả **cùng object** cho các request. Method body không chạy trên cache hit, nên việc copy *chỉ trong method* không bảo vệ khỏi caller sửa kết quả sau đó.
- Với provider Redis thông thường, giá trị được serialize/deserialize; sửa giá trị trả về không nhất thiết sửa Redis, nhưng có thể ảnh hưởng object giữ ở các tầng local khác.
- `@CachePut` ghi kết quả gọi method vào cache nhưng không tự deep-copy value local. Nếu caller tiếp tục sửa object trả về, có thể lại sửa bản cache.
- `@CacheEvict` chỉ yêu cầu provider evict entry theo key; không bảo đảm tự động xóa các bản local ở nơi khác hoặc giải quyết race với transaction.
- Self-invocation trong cùng bean có thể bỏ qua proxy nên không kích hoạt hành vi annotation như kỳ vọng.

**Quy tắc triển khai:** ưu tiên định nghĩa contract cho method cache trả **immutable DTO**, thay vì để mọi consumer phải “nhớ đừng sửa”. Trên đường cập nhật, thao tác ở nguồn chân lý trước; sau commit mới phát invalidation hoặc cập nhật snapshot theo cơ chế đã thiết kế.

## 9. Dữ liệu có thể sửa từ ORM: đừng cache trực tiếp entity đang được quản lý

Đối tượng JPA/Hibernate thường có setter, quan hệ mutable, lazy collection và trạng thái gắn với persistence context. Đưa trực tiếp một entity vào cache ứng dụng tạo thêm rủi ro:

- Entity có thể bị business logic sửa trong transaction hiện tại; cache local giữ cùng tham chiếu và thấy thay đổi **trước khi commit**, kể cả transaction về sau rollback.
- Lazy collection hoặc proxy có thể không truy cập được khi session đóng, hoặc kích hoạt truy vấn ngầm khi serialize.
- Quan hệ hai chiều có thể tạo vòng object graph, khó copy hoặc serialize an toàn.
- Field chứa thông tin nội bộ hoặc dữ liệu cá nhân có thể đi vào shared cache ngoài ý muốn.
- Hibernate first-level/second-level cache có cơ chế và scope riêng; **không đánh đồng** chúng với việc tự cache reference entity bằng Caffeine/Spring Cache.

Thay thế hợp lý là query/projection sang **DTO snapshot bất biến** ở biên repository/service, chỉ lấy các field phù hợp. Nếu snapshot gồm nhiều field phải nhất quán với nhau, cần hiểu transaction isolation, version của record và thời điểm đọc; copy một object đang bị sửa dở **không tự biến nó thành một snapshot nhất quán**.

Đối với cache value chứa giá, tồn kho, số dư hoặc quyền truy cập: không dựa vào object cache để quyết định giao dịch yêu cầu đúng đắn tuyệt đối. Dùng transaction, khóa optimistic/pessimistic, constraint hoặc nguồn chân lý phù hợp tại điểm ra quyết định.

## 10. Cập nhật dữ liệu: copy-on-write, evict và vấn đề đồng thời

### 10.1. Thay thế toàn bộ snapshot thay vì sửa từng field

Không nên:

~~~java
MutableProduct p = localCache.getIfPresent(key);
p.setPrice(newPrice);
p.getTags().clear();
p.getTags().addAll(newTags);
~~~

Các thao tác trên có thể làm thread đọc thấy trạng thái trung gian. Thay vào đó, tạo **một snapshot mới** và thay thế giá trị cache bằng một thao tác `put`:

~~~java
ProductSnapshot next = new ProductSnapshot(
    productId, newPrice, newTagSnapshots, committedUpdatedAt
);
localCache.put(key, next);
~~~

Đường đọc sẽ lấy **tham chiếu tới một snapshot hoàn chỉnh** nếu việc thay thế entry được provider thực hiện nguyên tử theo key. Những request đã lấy snapshot cũ vẫn có object cũ bất biến và dùng được. Tuy nhiên, thay thế local entry **không** tự bảo đảm đúng thứ tự khi nhiều writer, nhiều node hoặc nhiều nguồn sự kiện cùng cập nhật.

### 10.2. Thời điểm commit và thứ tự event quan trọng

Một quy trình điển hình:

~~~mermaid
sequenceDiagram
    participant W as Write service
    participant D as Database
    participant E as Event / invalidation
    participant C as Cache
    participant R as Read service
    W->>D: Cập nhật sản phẩm trong transaction
    D-->>W: Commit thành công
    W->>E: Phát invalidation sau commit
    E->>C: Evict key liên quan
    R->>C: Read
    alt Cache hit
        C-->>R: Snapshot bất biến còn hợp lệ theo chính sách
    else Cache miss
        R->>D: Đọc bản đã commit
        D-->>R: Dữ liệu
        R->>C: Put snapshot mới
    end
~~~

Đây là **luồng khái niệm**, không phải bảo đảm tuyệt đối về tính nhất quán. Vẫn có race: request đang đọc database trước commit có thể điền lại giá trị cũ sau khi event evict; event có thể đến trễ, lặp hoặc sai thứ tự. Với nhu cầu mạnh hơn, cân nhắc revision/version trong value và key, kiểm tra version khi cập nhật, event outbox, hoặc chặn các đường đọc không thể chấp nhận stale.

### 10.3. Immutability không thay thế thread safety toàn hệ thống

Snapshot bất biến giúp nhiều thread **đọc cùng một value** mà không cần khóa để ngăn sửa nội dung. Nhưng:

- Việc nạp snapshot phải dựa trên nguồn dữ liệu hợp lệ và được công bố an toàn qua cơ chế cache phù hợp.
- Một loạt cache miss đồng thời vẫn có thể gây **cache stampede**; cần single-flight, giới hạn tải, TTL jitter hoặc cách xử lý phù hợp.
- Nếu dùng multi-layer Caffeine + Redis, các tầng có thể khác TTL và invalidation, nên cùng key chưa chắc cùng revision.
- Eviction vì thiếu bộ nhớ có thể xảy ra trước TTL; cập nhật từng cache entry không thay thế thiết kế giới hạn dung lượng.

Các đặc tính cần được đo/kiểm tra riêng: **immutability của value, freshness, consistency, thread safety, khả năng chịu lỗi và hiệu năng**.

## 11. Những phương án sửa nhanh thường không đủ

| Phương án | Vì sao chưa giải quyết hết? | Khi nào có thể dùng |
| --- | --- | --- |
| “Thêm `final` vào field” | Chỉ cố định tham chiếu; list/map/DTO lồng nhau vẫn mutable | Khi bản thân kiểu được trỏ tới cũng bất biến |
| “Đổi sang `record`” | Record có thể chứa list, array hoặc entity mutable | Khi constructor/accessor và toàn bộ field đã bảo đảm bất biến |
| “Bọc `Collections.unmodifiableList`” | Source list vẫn có thể bị sửa qua alias khác | Khi biết chắc không còn đường sửa backing list; vẫn nên chọn snapshot copy khi cache |
| “Copy list ngoài cùng” | Phần tử hoặc collection lồng nhau vẫn chia sẻ | Khi phần tử bất biến; ví dụ `List<String>` |
| “Khóa bằng `synchronized`” | Chỉ bảo vệ khi **mọi** đường đọc/ghi dùng cùng cơ chế khóa; không giải quyết đa instance và stale | Với state mutable nội bộ có protocol đồng bộ rất rõ, hiếm khi cần cho cache snapshot |
| “Đặt TTL 1 giây” | Trong 1 giây vẫn có thể sửa/đọc sai; tạo thêm miss và tải nguồn | Khi nghiệp vụ cho phép stale rất ngắn và đã giải quyết aliasing |
| “Bật Redis là xong” | Serialization có thể tách tham chiếu, nhưng L1/caller còn mutable và refresh/invalidation vẫn cần | Khi Redis phù hợp với nhu cầu chia sẻ, độ trễ và vận hành |
| “Serialize/deserialize trên mọi get để copy sâu” | Tốn CPU/GC, có thể lỗi type/schema/proxy; không thay thế mô hình dữ liệu | Khi thực sự cần dữ liệu mutable riêng cho caller và đã đo được chi phí |
| “Không trả object ra ngoài service” | Chỉ hiệu quả nếu API không làm rò mutable reference ở bất kỳ getter/callback nào | Khi có ranh giới sở hữu và API đọc được thiết kế, kiểm chứng rõ |

**Ưu tiên thực tế:** ít object mutable hơn, quyền sở hữu rõ ràng hơn và API chỉ đọc ở biên cache thường rẻ hơn việc bổ sung đồng bộ, deep-copy trên mọi hit hoặc nhiều cơ chế chữa cháy.

## 12. Kiểm thử tính bất biến và hành vi cache

Trước khi đưa một kiểu value vào cache, ít nhất phải kiểm tra ba đường sửa:

1. **Sau khi cache:** sửa input mutable gốc; snapshot cache không được thay đổi.
2. **Sau khi get:** caller cố sửa kết quả; cache phải không bị thay đổi, bằng API immutable hoặc copy độc lập.
3. **Sửa lồng nhau:** cố sửa từng list, map, phần tử, array và các accessor sâu; không được thay đổi snapshot.

### Unit test mẫu với JUnit 5

Đoạn test sau dùng `ProductSnapshot`, `TagSnapshot` đã định nghĩa ở trên và một cache Caffeine đã khai báo trong môi trường test:

~~~java
@Test
void snapshotIsDetachedFromInputAndCannotBeMutatedByReader() {
    List<TagSnapshot> original = new ArrayList<>(
        List.of(new TagSnapshot("new", "Hàng mới"))
    );
    ProductSnapshot snapshot = new ProductSnapshot(
        "123", new BigDecimal("199000"), original, Instant.now()
    );
    cache.put("product:123", snapshot);

    original.clear(); // Không được tác động list trong snapshot.
    ProductSnapshot hit = cache.getIfPresent("product:123");

    assertEquals(1, hit.tags().size());
    assertThrows(
        UnsupportedOperationException.class,
        () -> hit.tags().add(new TagSnapshot("x", "X"))
    );
    assertEquals("new", cache.getIfPresent("product:123").tags().get(0).code());
}
~~~

Đây là minh họa phương pháp kiểm thử; cần import `@Test`, các assertion, kiểu Java và cache setup tương ứng. Do `TagSnapshot` chỉ gồm immutable `String`, thử sửa nội dung phần tử qua API của nó cũng không thể thực hiện. Với kiểu value phức tạp hơn, phải viết test riêng cho nested map, array và custom class.

### Kiểm thử tích hợp theo provider

| Bài kiểm tra | Kỳ vọng cần xác minh |
| --- | --- |
| Caffeine: mutate object gốc sau khi put | Nếu dùng immutable snapshot, cache hit không đổi |
| Caffeine: hai request cùng đọc một key | Không request nào sửa được dữ liệu ảnh hưởng request kia |
| Redis: sửa DTO vừa deserialize mà không ghi lại | Lần GET mới thông thường vẫn đọc bytes cũ; kiểm chứng serializer thực tế |
| Spring Cache: gọi qua proxy và cache hit | Kết quả đúng kiểu immutable; body method không cần chạy lại khi hit |
| Spring Cache: `@CachePut` với mutable DTO | Phát hiện nguy cơ sửa value sau put nếu provider local |
| Đổi database, phát invalidation | Các lớp cache cần phản ánh chính sách độ mới; không cache nhầm bản chưa commit |
| Nhiều thread cập nhật/cùng đọc | Không trả trạng thái trung gian, không phát sinh collection modification lỗi |
| Đọc và ghi trong rolling deployment | Key schema/value schema version và event xử lý không dùng nhầm data |

Không chỉ dựa vào test “không có exception”: một object bị sửa âm thầm rất có thể vẫn serialize và trả HTTP 200. So sánh nội dung theo revision/điều kiện nghiệp vụ, đặc biệt với giá, quyền và tenant.

### Property-based và contract test

Nếu model chứa nhiều collection, có thể tạo dữ liệu ngẫu nhiên và thực hiện các phép sửa lên **toàn bộ nguồn gốc mutable** sau lúc dựng snapshot; nội dung snapshot phải giữ nguyên. Cũng nên đo hash/key của các value nếu chúng được dùng làm key khác, và kiểm tra serialization round-trip qua Redis. Với DTO phức tạp, hợp đồng “không có mutable reference thoát ra” nên được kiểm tra trong code review và test.

## 13. Hiệu năng và vận hành: bất biến phải đi cùng tối ưu có số liệu

Immutable snapshot có chi phí tạo object và copy container **một lần khi nạp hoặc làm mới**, nhưng có thể tránh deep-copy trên mọi cache hit. Để chọn thiết kế cân bằng, so sánh:

| Chỉ số | Câu hỏi |
| --- | --- |
| Cache hit ratio theo tầng | Snapshot có được tái sử dụng đủ nhiều để bù chi phí tạo không? |
| p50/p95/p99 của API và từng cache lookup | Có cải thiện tail latency khi tải cao không? |
| Thời gian dựng snapshot và thời gian serialize | Mapping nhiều tầng hoặc deep-copy có tốn quá nhiều CPU? |
| Heap/GC của JVM, Caffeine estimated size, eviction count | Object graph có quá lớn hoặc bị nhân lên ở nhiều instance không? |
| Redis value size, memory và network throughput | Việc serialize một graph lớn có gây băng thông/bộ nhớ dư thừa? |
| Database QPS/CPU, thời gian miss | Cache có thật sự giảm tải nguồn dữ liệu không? |
| Số lần value đổi không qua đường ghi hợp lệ | Có phát hiện mutation leak hoặc payload lệch revision không? |
| Stale read sau update/invalidation | Độ mới có đúng mức nghiệp vụ cho phép không? |

**Giới hạn dung lượng vẫn bắt buộc.** Dù snapshot bất biến, một cache giữ hàng triệu object vẫn có thể cạn heap hoặc gây GC kéo dài. Caffeine cần `maximumSize` hoặc `maximumWeight` phù hợp; Redis cần quan sát `maxmemory` và eviction policy. TTL quản lý độ mới còn eviction quản lý sức chứa, hai cơ chế khác nhau.

Một số gợi ý tối ưu trước khi quyết định copy sâu:

- Cache DTO nhỏ theo đúng trường hợp đọc phổ biến, tránh giữ entity graph quá lớn.
- Tạo snapshot bất biến khi miss/refresh; trên hit chỉ trả reference tới snapshot an toàn.
- Nếu consumer cần chỉnh sửa, sao chép **phần cần sửa** thành object mới cho request, không deep-copy mọi trường vô điều kiện.
- Đo chi phí ở workload có đọc/ghi và kích thước value thực tế, cả khi cache lạnh, eviction xảy ra và nhiều instance cùng truy cập.
- Theo dõi correctness bằng revision/version và kiểm tra dữ liệu sau update; hit ratio cao một mình không chứng minh giải pháp thành công.

## 14. Bài thực hành: sửa một cache sản phẩm đang bị rò trạng thái

Một service Spring Boot triển khai Caffeine L1 và Redis L2. Method tìm sản phẩm trả một `ProductDto` chứa:

~~~text
ProductDto
├── id: String
├── price: BigDecimal
├── tags: ArrayList<MutableTag>
├── photos: ArrayList<byte[]>
└── updatedAt: Date
~~~

Controller gọi `getProduct(tenantId, id)` rồi:

1. Thêm nhãn `"Đang quan tâm"` vào `tags` khi người dùng đã lưu sản phẩm.
2. Đánh dấu ảnh đầu tiên cho request hiện tại bằng cách sửa phần tử của `photos`.
3. Trả DTO và sau đó, một worker cập nhật giá trực tiếp trên DTO nhận từ cache.

**Yêu cầu thực hành:**

1. Chỉ ra từng đường aliasing có thể làm thay đổi cache: list ngoài, `MutableTag` bên trong, byte array, `Date` và object gốc từ repository.
2. Thiết kế `ProductSnapshot` có kiểu trường bất biến, xử lý đầy đủ collection lồng nhau; giải thích nơi cần defensive copy ở constructor và accessor.
3. Đổi controller để tạo `ProductResponse` mới cho từng request; thông tin “đang quan tâm” phải được tách khỏi snapshot dùng chung.
4. Thay việc sửa giá trực tiếp bằng update database rồi evict/thay snapshot theo cơ chế sau commit; mô tả race và điều kiện chấp nhận stale.
5. Kiểm thử với hai request của hai user, hai thread đồng thời, cập nhật giá và Redis/Caffeine khác revision; đo hit ratio, p95, DB QPS và chi phí heap/serialization.

**Gợi ý thiết kế:** thay `Date` bằng `Instant`; chuyển nhãn thành record chỉ chứa immutable field; với ảnh có `byte[]`, hoặc lưu immutable asset URL/version để cache, hoặc clone byte đúng ở mọi đường vào/ra. Phải phân biệt snapshot nghiệp vụ dùng chung với response mang trạng thái cá nhân. Nếu giá hay quyền truy cập ảnh hưởng kết quả theo tenant, key và kiểm tra authorization cần phản ánh đúng ngữ cảnh.

### Câu hỏi tự kiểm tra

1. Tại sao `record Product(List<MutableTag> tags)` chưa phải object bất biến?
2. Tại sao `Collections.unmodifiableList(original)` chưa đủ nếu tác vụ nền còn giữ `original`?
3. Với cache Caffeine, sửa object nhận từ `@Cacheable` có thể ảnh hưởng request khác theo cơ chế nào?
4. Vì sao một thao tác sửa DTO vừa deserialize từ Redis thường không đổi dữ liệu đã lưu, nhưng ứng dụng vẫn nên dùng immutable snapshot?
5. Nếu snapshot hoàn toàn bất biến, nó có bảo đảm giá sản phẩm luôn mới sau khi database commit không?

**Tiêu chí hoàn thành:** mọi đường đọc value cache chỉ thấy **một trạng thái hoàn chỉnh, không thể bị sửa ngoài ý muốn**, mọi cập nhật hợp lệ đi qua nguồn chân lý và cơ chế thay thế/invalidation rõ ràng. Khi đạt điều này, cache có thể giảm độ trễ và tải database nhờ Caffeine, Redis và Spring Cache mà vẫn giữ được tính đúng đắn, độ mới và dung lượng theo thiết kế của **DATA_CACHING**.
