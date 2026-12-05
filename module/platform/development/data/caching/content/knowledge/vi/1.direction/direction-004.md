# Các thuật ngữ: khóa, giá trị, mục cache, trúng và trượt cache

## 1. Vì sao cần thống nhất các thuật ngữ?

Cache là nơi lưu tạm dữ liệu hoặc kết quả tính toán để lần sử dụng tiếp theo không phải lặp lại toàn bộ công việc tốn thời gian. Trong ứng dụng, công việc đó có thể là truy vấn cơ sở dữ liệu, gọi API, đọc tệp hoặc tính toán một kết quả. Mục tiêu thường là **giảm độ trễ** và **giảm tải nguồn dữ liệu**, nhưng cache chỉ có ích khi ứng dụng còn kiểm soát được **tính đúng đắn, độ mới và dung lượng**.

Hãy xét API xem chi tiết sản phẩm. Lần đầu người dùng yêu cầu sản phẩm `SKU-42` bằng tiếng Việt, ứng dụng truy vấn cơ sở dữ liệu rồi lưu kết quả vào cache. Lần tiếp theo, ứng dụng thử lấy kết quả đã lưu trước khi truy vấn lại. Để diễn đạt chính xác hai lần xử lý này, cần phân biệt năm khái niệm:

| Thuật ngữ | Tên tiếng Anh | Câu hỏi mà thuật ngữ trả lời |
| --- | --- | --- |
| **Khóa cache** | Cache key | Dùng định danh nào để tìm đúng dữ liệu đã lưu? |
| **Giá trị cache** | Cached value | Dữ liệu hoặc kết quả nào được lưu lại? |
| **Mục cache** | Cache entry | Một đơn vị lưu trữ trong cache bao gồm những gì? |
| **Trúng cache** | Cache hit | Lần đọc này có lấy được kết quả có thể sử dụng từ cache không? |
| **Trượt cache** | Cache miss | Lần đọc này không lấy được kết quả có thể sử dụng từ cache và phải xử lý tiếp thế nào? |

Một cách hình dung ban đầu là ánh xạ `K → V`: ứng dụng đưa **khóa** `K` vào cache để tìm **giá trị** `V`. Cặp dữ liệu được cache quản lý là một **mục cache**. Khi tra cứu, ứng dụng có thể gặp **hit** hoặc **miss**.

## 2. Khóa cache (cache key)

**Khóa cache là định danh dùng để lưu và tra cứu một kết quả cụ thể.** Với cùng một cache, những yêu cầu tương đương về mặt dữ liệu cần tạo ra cùng khóa; những yêu cầu có thể trả về kết quả khác nhau cần được phân biệt bằng khóa.

Ví dụ, API nhận yêu cầu:

```http
GET /products/SKU-42?locale=vi&currency=VND
```

Ứng dụng có thể chọn khóa:

```text
catalog:product-detail:SKU-42:locale=vi:currency=VND:v1
```

Các phần của khóa có ý nghĩa riêng: `catalog:product-detail` xác định loại dữ liệu, `SKU-42` xác định sản phẩm, `locale=vi` và `currency=VND` phân biệt biến thể kết quả, còn `v1` là phiên bản quy ước đặt khóa của ứng dụng.

Một khóa tốt thường đáp ứng những yêu cầu sau:

- **Ổn định:** cùng dữ liệu đầu vào cần cho cùng một khóa, kể cả sau khi ứng dụng khởi động lại hoặc chạy trên máy khác.
- **Đủ ngữ cảnh:** khóa bao gồm các tham số thực sự ảnh hưởng đến kết quả, chẳng hạn mã sản phẩm, ngôn ngữ, tiền tệ hoặc phạm vi người dùng/đơn vị thuê (tenant) khi dữ liệu khác nhau theo phạm vi đó.
- **Không nhập nhằng:** không ghép các trường theo cách khiến hai bộ tham số khác nhau tạo ra cùng chuỗi. Chẳng hạn, ghép `("ab", "c")` và `("a", "bc")` mà không có ranh giới sẽ đều ra `abc`.
- **Có thể quản lý:** quy ước tiền tố, phân cách và phiên bản nhất quán giúp quan sát, xóa hoặc đổi cách lưu theo nhóm.
- **An toàn về thông tin:** không đưa mật khẩu, token hoặc thông tin nhạy cảm dạng thô vào khóa chỉ để tiện phân biệt dữ liệu.

**Lỗi hay gặp:** dùng khóa `product:SKU-42` cho cả kết quả tiếng Việt và tiếng Anh. Nếu giá trị khác nhau theo `locale`, hai yêu cầu sẽ dùng chung một mục cache; người dùng có thể nhận sai ngôn ngữ dù cache vẫn báo *hit*. Đây là lỗi **trùng khóa về mặt logic**, không nhất thiết là va chạm của thuật toán băm.

Khóa không bắt buộc là chuỗi trong mọi thư viện: Caffeine cho phép khóa là đối tượng Java; Redis sử dụng khóa dạng chuỗi nhị phân. Dù biểu diễn ra sao, nguyên tắc phân biệt đúng kết quả vẫn giữ nguyên.

## 3. Giá trị cache (cached value)

**Giá trị cache là dữ liệu hoặc kết quả được lưu dưới một khóa.** Đó có thể là một chuỗi, đối tượng, danh sách, kết quả tổng hợp hoặc biểu diễn đã tuần tự hóa (ví dụ JSON). Giá trị không nhất thiết trùng một hàng trong cơ sở dữ liệu; một giá trị có thể là kết quả kết hợp từ nhiều nguồn.

Với khóa ví dụ ở trên, giá trị có thể là:

```json
{
  "sku": "SKU-42",
  "name": "Bàn phím cơ",
  "price": 1590000,
  "currency": "VND",
  "locale": "vi"
}
```

Khi chọn giá trị để cache, cần trả lời ba câu hỏi:

1. **Giá trị có đủ để phục vụ yêu cầu tiếp theo không?** Nếu mỗi lần hit vẫn phải gọi cơ sở dữ liệu để lấy phần quan trọng còn thiếu, lợi ích cache có thể thấp.
2. **Giá trị lớn và đắt đến mức nào?** Giá trị càng lớn thì càng tiêu tốn bộ nhớ, băng thông mạng và chi phí (giải) tuần tự hóa. Điều này đặc biệt rõ với cache dùng chung qua mạng như Redis.
3. **Giá trị được phép cũ trong bao lâu?** Giá niêm yết, số lượng hàng tồn và quyền truy cập có yêu cầu độ mới khác nhau. TTL và cơ chế cập nhật/xóa cache cần phù hợp với yêu cầu nghiệp vụ.

Trong cache nội bộ tiến trình như Caffeine, ứng dụng có thể giữ tham chiếu đến đối tượng; nếu đối tượng đó bị sửa sau khi đưa vào cache, dữ liệu quan sát được có thể đổi ngoài ý muốn. Vì vậy, nên ưu tiên giá trị bất biến hoặc áp dụng cách sao chép/đồng bộ phù hợp. Với cache phân tán, giá trị thường được tuần tự hóa và đọc lại thành đối tượng mới.

### Giá trị không có dữ liệu và cache miss có giống nhau không?

Không nhất thiết. Ví dụ, cơ sở dữ liệu xác nhận `SKU-99` không tồn tại. Ứng dụng có thể chủ động lưu một **dấu hiệu "không tìm thấy"** trong thời gian ngắn, gọi là *negative caching*. Khi đó, lần đọc tiếp theo tìm được dấu hiệu đã lưu vẫn có thể được tính là **hit**, dù kết quả nghiệp vụ là "không tồn tại".

Ngược lại, nếu cache không lưu `null` và thao tác đọc trả về `null` để biểu thị vắng mặt, ứng dụng sẽ coi đó là **miss**. Cần hiểu quy ước của thư viện, cách tuần tự hóa và chính sách cho phép cache giá trị rỗng; không tự đồng nhất "không tìm thấy bản ghi" với "cache miss".

## 4. Mục cache (cache entry)

**Mục cache là một đơn vị dữ liệu được cache quản lý, gắn một khóa với một giá trị.** Tùy công nghệ, mục cache còn gắn hoặc chịu sự quản lý của thông tin như thời điểm ghi, thời hạn hết hiệu lực, thời điểm truy cập, kích thước hoặc trọng số.

Ví dụ minh họa về mặt **khái niệm** (không phải định dạng nội bộ bắt buộc của Caffeine hay Redis):

```yaml
key: "catalog:product-detail:SKU-42:locale=vi:currency=VND:v1"
value:
  sku: "SKU-42"
  name: "Bàn phím cơ"
  price: 1590000
  currency: "VND"
  locale: "vi"
ttl: "60 giây kể từ lúc ghi"
```

Trong ví dụ này, **key** giúp định vị, **value** là dữ liệu trả về, và **TTL** (*time to live*) là một chính sách cho biết mục được sử dụng trong bao lâu. Không phải cache nào cũng bắt buộc có TTL; một số mục có thể được giữ tới khi bị chủ động xóa hoặc bị cơ chế giải phóng dung lượng (*eviction*) loại bỏ.

Ba trạng thái cần phân biệt:

| Trạng thái mục cache | Lần đọc thông thường sẽ ra sao? |
| --- | --- |
| Có mục, chưa hết hiệu lực, có thể dùng | **Hit** và trả về giá trị |
| Chưa từng có mục, đã bị xóa hoặc bị eviction | **Miss** |
| Mục đã hết hạn theo chính sách TTL | **Miss** theo cách đọc cache thông thường |

Việc một mục còn tồn tại về mặt vật lý trong bộ nhớ hoặc trên máy chủ cache không bảo đảm ứng dụng còn được phép đọc nó: mục hết hạn có thể được loại bỏ theo cơ chế riêng của từng hệ thống. Tương tự, một mục chưa hết TTL vẫn có thể chứa dữ liệu **cũ so với nguồn gốc** nếu dữ liệu nguồn đã thay đổi. Do đó, **hit không đồng nghĩa kết quả chắc chắn mới hoặc đúng**.

## 5. Trúng cache (cache hit) và trượt cache (cache miss)

**Cache hit** là lần tra cứu mà cache tìm được giá trị hợp lệ theo quy tắc đọc của nó và có thể trả về cho bên gọi. **Cache miss** là lần tra cứu không nhận được giá trị dùng được cho khóa được yêu cầu.

Sơ đồ luồng đọc phổ biến (*cache-aside*) như sau:

```mermaid
flowchart TD
    A["Ứng dụng cần dữ liệu, tạo khóa K"] --> B["Đọc cache theo K"]
    B --> C{"Có mục dùng được?"}
    C -->|Có: HIT| D["Lấy V từ cache"]
    D --> E["Trả kết quả"]
    C -->|Không: MISS| F["Đọc hoặc tính từ nguồn gốc"]
    F --> G{"Kết quả có nên cache?"}
    G -->|Có| H["Ghi mục K → V với chính sách phù hợp"]
    G -->|Không| I["Không ghi cache"]
    H --> E
    I --> E
```

Trong luồng trên, cache **không tự động** truy vấn cơ sở dữ liệu khi miss: chính ứng dụng chịu trách nhiệm thực hiện bước dự phòng (*fallback*). Các mô hình và thư viện khác có thể đóng gói việc tải dữ liệu vào bộ nạp (*cache loader*), nhưng ý nghĩa hit/miss không thay đổi.

### Dòng thời gian của một khóa

Giả sử hệ thống có chính sách hết hạn sau 60 giây tính từ lúc ghi:

| Thời điểm | Thao tác | Kết quả | Tác động lên nguồn dữ liệu |
| --- | --- | --- | --- |
| `t = 0s` | Đọc `K` lần đầu | **Miss** vì chưa có mục | Truy vấn nguồn, sau đó lưu `K → V` |
| `t = 10s` | Đọc lại cùng `K` | **Hit** | Không cần truy vấn nguồn trong luồng này |
| `t = 61s` | Đọc lại cùng `K` | **Miss** vì mục đã hết hạn | Truy vấn nguồn và có thể ghi lại |
| `t = 62s` | Đọc lại `K` sau khi cập nhật cache thành công | **Hit** | Trả giá trị vừa lưu |

Mốc thời gian minh họa giả định không có xóa chủ động, eviction hoặc thao tác đồng thời khác. Nếu một khóa chưa được cache, khóa bị loại vì thiếu bộ nhớ, hoặc hai yêu cầu tạo ra **khóa khác nhau**, các tình huống đó đều có thể dẫn đến miss. Chỉ từ kết quả miss không thể kết luận nguyên nhân là hết TTL.

Ngược lại, nếu nguồn dữ liệu thay đổi tại `t = 20s` nhưng cache chưa được cập nhật, lần đọc ở `t = 30s` có thể vẫn **hit** và trả dữ liệu cũ. Việc lựa chọn TTL, vô hiệu hóa (*invalidation*) hoặc làm mới (*refresh*) là các quyết định riêng để cân bằng độ mới với hiệu năng.

## 6. Nhận diện các thuật ngữ trong công nghệ thực tế

### 6.1. Caffeine: cache trong tiến trình Java

Ví dụ sau minh họa một cache đã bật thống kê, chạy bên trong một tiến trình Java có thư viện Caffeine:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(100)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

String key = "catalog:product:SKU-42:vi";

String first = cache.getIfPresent(key);  // null: cache miss
cache.put(key, "Bàn phím cơ");           // tạo mục cache: key -> value
String second = cache.getIfPresent(key); // "Bàn phím cơ": cache hit

System.out.println(cache.stats());     // ví dụ: hitCount=1, missCount=1
```

Trong đoạn mã này, `key` là khóa, chuỗi `"Bàn phím cơ"` là giá trị, lệnh `put` tạo mục cache. Lần `getIfPresent` đầu trả `null` do chưa có mục, lần thứ hai là hit. Các giới hạn `maximumSize` và `expireAfterWrite` quyết định khả năng một mục còn được sử dụng về sau; `recordStats()` cho phép thu thập thống kê hit/miss.

Caffeine giữ cache trong tiến trình ứng dụng. Nếu có hai phiên bản ứng dụng chạy ở hai tiến trình riêng, mỗi tiến trình có cache và thống kê riêng; hit ở tiến trình A không bảo đảm tiến trình B đã có cùng mục.

### 6.2. Redis: cache truy cập qua mạng

Với Redis, ứng dụng có thể chọn key dạng chuỗi và value là JSON đã tuần tự hóa:

```redis
SET catalog:product:SKU-42:vi "{\"sku\":\"SKU-42\",\"name\":\"Bàn phím cơ\"}" EX 60
GET catalog:product:SKU-42:vi
GET catalog:product:SKU-99:vi
```

Lệnh `SET ... EX 60` ghi giá trị kèm thời gian sống 60 giây. Lệnh `GET` thứ nhất có thể trả lại JSON vừa ghi (**hit**) nếu mục chưa hết hạn hoặc bị xóa. Lệnh `GET` thứ hai trả kết quả rỗng kiểu *nil* (**miss**) nếu khóa `SKU-99` không tồn tại. Sau khi khóa thứ nhất hết hạn, đọc lại cũng sẽ miss.

Redis có thể được nhiều tiến trình hoặc máy chủ ứng dụng dùng chung. Đổi lại, ngay cả hit cũng có chi phí mạng và (giải) tuần tự hóa; cần đo độ trễ thực tế thay vì chỉ nhìn tỉ lệ hit.

### 6.3. Spring Cache: khai báo điểm tra cứu

Spring Cache cung cấp lớp trừu tượng để ứng dụng khai báo chỗ cần cache; dữ liệu thực tế được lưu bởi `CacheManager` và nhà cung cấp cache đã cấu hình (ví dụ Caffeine hoặc Redis).

```java
@Cacheable(
    cacheNames = "productDetails",
    key = "#p0 + ':' + #p1"
)
public ProductDto getProductDetail(String sku, String locale) {
    return repository.loadProductDetail(sku, locale);
}
```

Ở đây, biểu thức khóa ghép tham số đầu tiên `sku` và tham số thứ hai `locale`. Khi lời gọi được Spring Cache xử lý, lần đầu chưa có mục sẽ là **miss** và phương thức có thể được thực thi để tải dữ liệu; lần sau với cùng tham số có thể là **hit**, trả giá trị cache mà không thực thi thân phương thức. Ví dụ giả định ứng dụng đã cấu hình cache, lời gọi đi qua cơ chế Spring Cache và kiểu `ProductDto`/`repository` đã có trong dự án.

Tên cache `productDetails` là **vùng tên** (cache name); còn khóa của một mục cụ thể được tạo từ các tham số. Quy tắc lưu `null`, TTL, giới hạn dung lượng và chia sẻ dữ liệu giữa các tiến trình phụ thuộc vào cache provider và cấu hình, không thể suy ra chỉ từ chú thích `@Cacheable`.

## 7. Đọc chỉ số hit/miss đúng cách

Nếu trong cùng một khoảng đo có `H` lần hit và `M` lần miss, ta thường tính:

```text
hit rate  = H / (H + M) × 100%
miss rate = M / (H + M) × 100%
```

Ví dụ 1.000 lượt tra cứu gồm 800 hit và 200 miss thì **hit rate = 80%**, **miss rate = 20%**. Công thức chỉ có nghĩa với các lần tra cứu được đo trong cùng phạm vi. Cần kiểm tra thư viện có bật thu thập thống kê hay không và phạm vi thống kê là theo cache, theo tiến trình hay toàn máy chủ.

Hit rate cao thường cho thấy nhiều yêu cầu tái sử dụng được dữ liệu đã lưu, nhưng **không tự chứng minh hệ thống nhanh, tiết kiệm hoặc đúng**. Một cache có thể đạt hit rate cao mà dữ liệu cũ, giá trị quá lớn hoặc chi phí mạng cao. Khi đánh giá hiệu quả, hãy đọc cùng các chỉ số như độ trễ (đặc biệt p95/p99), số truy vấn tới nguồn dữ liệu, dung lượng cache, tỷ lệ bị eviction và sai lệch độ mới nếu có.

### Những nhầm lẫn cần tránh

| Nhận định | Cách hiểu đúng |
| --- | --- |
| "Miss nghĩa là bản ghi không tồn tại trong database." | Miss chỉ nói rằng **cache** không cung cấp được kết quả; dữ liệu nguồn vẫn có thể tồn tại. |
| "Hit nghĩa là dữ liệu mới nhất." | Hit chỉ xác nhận kết quả dùng được theo quy tắc đọc cache; nguồn dữ liệu có thể đã thay đổi. |
| "Khóa giống nhau thì câu trả lời luôn đúng." | Nếu bỏ sót tham số ảnh hưởng kết quả, hai yêu cầu khác nhau có thể vô tình chia sẻ khóa. |
| "Một mục cache chỉ gồm dữ liệu value." | Về khái niệm, mục gắn **key với value** và có thể chịu chính sách hết hạn, dung lượng hoặc eviction. |
| "Bất cứ giá trị null nào cũng là miss." | Tùy thư viện và quy ước negative caching, ứng dụng có thể lưu kết quả vắng mặt bằng biểu diễn riêng. |
| "80% hit tức là 80% yêu cầu HTTP không vào database." | Hit rate được tính trên **lượt tra cache**, không nhất thiết tương ứng một-một với yêu cầu HTTP hoặc truy vấn database. |

## 8. Tự kiểm tra

Giả sử một hệ thống cache giá sản phẩm theo mã sản phẩm và đơn vị tiền tệ:

1. Khách A yêu cầu giá `SKU-42` bằng VND, khách B yêu cầu cùng sản phẩm bằng USD. Có nên dùng chung khóa `price:SKU-42` không?
2. Ứng dụng đọc `price:SKU-42:VND` và nhận miss. Có thể kết luận sản phẩm không tồn tại không?
3. Sau khi đọc nguồn và lưu `price:SKU-42:VND → 1590000`, ứng dụng đọc lại ngay và có hit. Hit có bảo đảm giá vừa lưu chưa thay đổi ở nguồn không?
4. Nếu một cache có 90 hit và 10 miss thì hit rate là bao nhiêu?

**Đáp án gợi ý:** (1) Không, nếu giá trị trả về phụ thuộc tiền tệ thì khóa phải phân biệt VND và USD. (2) Không, miss chỉ là trạng thái tra cứu cache. (3) Không, tính mới cần chính sách TTL/cập nhật hoặc vô hiệu hóa phù hợp. (4) `90 / (90 + 10) = 90%`.

Khi đọc tài liệu hoặc log của Caffeine, Redis và Spring Cache, hãy luôn xác định đủ bốn điểm: **khóa được tạo thế nào**, **giá trị đang lưu là gì**, **mục còn hợp lệ theo quy tắc nào**, và **hệ thống xử lý hit/miss ra sao**. Đây là nền tảng để học tiếp về TTL, eviction, invalidation, cache stampede và đo hiệu quả vận hành.
