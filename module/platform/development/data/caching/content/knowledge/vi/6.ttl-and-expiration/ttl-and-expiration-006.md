# Tác động của việc gia hạn TTL khi đọc hoặc cập nhật

## 1. Vì sao hành vi gia hạn TTL quan trọng?

Trong cache, **TTL** (*time to live*, thời gian sống) quy định khoảng thời gian một mục dữ liệu được phép tồn tại trước khi được xem là hết hạn theo chính sách cache. Khi mục hết hạn, thao tác đọc thông thường không còn trả giá trị đó như một cache hit hợp lệ; ứng dụng có thể phải tải lại từ cơ sở dữ liệu, gọi API hoặc tính toán lại kết quả.

Một câu hỏi thiết kế dễ bị bỏ qua là: **đồng hồ TTL bắt đầu lại khi nào?** Có hệ thống chỉ tính từ lần ghi; có hệ thống gia hạn mỗi khi đọc thành công; có hệ thống gia hạn khi ghi lại cùng khóa; và có hệ thống dùng thời hạn tuyệt đối, dù mục được truy cập liên tục.

Sự khác biệt này ảnh hưởng trực tiếp đến:

- **Độ trễ và tải nguồn dữ liệu:** mục sống lâu hơn có thể tạo nhiều cache hit hơn và giảm lượt truy vấn nguồn.
- **Tính đúng đắn và độ mới:** một mục chứa giá hoặc trạng thái cũ có thể tiếp tục được trả về dù dữ liệu nguồn đã thay đổi.
- **Dung lượng:** nếu nhiều mục được truy cập thường xuyên và liên tục gia hạn, bộ nhớ có thể bị chiếm lâu hơn; eviction theo sức chứa vẫn có thể loại mục trước TTL.
- **Khả năng vận hành:** thời điểm miss, cơ hội xảy ra cache stampede, số thao tác ghi metadata và khả năng quan sát tuổi dữ liệu đều thay đổi.

Bài học thuộc chương **TTL và hết hạn** của module **DATA_CACHING**, với mục tiêu thiết kế cache để giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Ta sẽ kết nối quy tắc gia hạn TTL với Caffeine, Redis, Spring Cache và cách đo kết quả.

## 2. Phân biệt ba mốc thời gian

Xét một mục cache có khóa `product:SKU-42` và giá trị là thông tin sản phẩm. Đặt:

- `t_write`: thời điểm giá trị được ghi/cập nhật vào cache lần gần nhất.
- `t_access`: thời điểm mục được đọc thành công lần gần nhất.
- `T`: khoảng TTL được cấu hình, ví dụ 60 giây.

Ba chính sách thường gặp là:

| Chính sách | Khi nào mục hết hạn? | Đọc hit có gia hạn không? | Cập nhật giá trị có gia hạn không? |
| --- | --- | --- | --- |
| **Hết hạn sau khi ghi** (*expire after write*) | `t_write + T` | Không | Thường có, vì mốc ghi mới thay đổi |
| **Hết hạn sau lần truy cập gần nhất** (*expire after access*, *sliding/idle expiration*) | `t_access + T` | Có nếu lần đọc được tính là truy cập hợp lệ | Thường có nếu thao tác ghi được tính là truy cập |
| **Hết hạn tuyệt đối** (*absolute deadline / hard TTL*) | Một thời điểm giới hạn đã xác định, ví dụ `t_created + H` | Không vượt quá giới hạn | Tùy hợp đồng: ghi mới có thể không được phép kéo dài giới hạn |

Đây là các **chính sách logic**, không phải tên API giống nhau ở mọi sản phẩm. Một thư viện có thể hỗ trợ kết hợp nhiều điều kiện; một cache khác chỉ hỗ trợ TTL theo khóa và ứng dụng phải tự xây dựng hành vi trượt.

### Cách đọc công thức

```text
Expire-after-write:
  deadline = lastWriteAt + T

Sliding / expire-after-access:
  deadline = lastSuccessfulAccessAt + T

Sliding với giới hạn tuổi tuyệt đối:
  deadline = min(lastSuccessfulAccessAt + T, createdAt + H)
```

**Gia hạn thời gian sống không đồng nghĩa làm mới giá trị.** Nếu mục đang chứa `price = 1.590.000` nhưng nguồn đã đổi thành `1.690.000`, việc dời deadline chỉ làm giá cũ có thể tiếp tục được trả về trong thời gian dài hơn.

## 3. Dòng thời gian: cùng TTL 60 giây, kết quả khác nhau

Giả sử mục `K → V1` được ghi vào cache tại `t = 0`, TTL là 60 giây; không có eviction, xóa chủ động hay cập nhật nguồn. Để thấy rõ khác biệt, bảng sau **chỉ xét mục ban đầu, không tự nạp lại giá trị khi miss**.

| Thời điểm | Hoạt động | Hết hạn sau ghi (*fixed*) | Hết hạn sau truy cập (*sliding*) |
| --- | --- | --- | --- |
| `t = 0s` | Ghi `K → V1` | Deadline `60s` | Deadline `60s` |
| `t = 40s` | Đọc `K` | **Hit**, deadline vẫn `60s` | **Hit**, dời deadline sang `100s` |
| `t = 80s` | Đọc `K` | **Miss**, mục gốc đã hết hạn | **Hit**, dời deadline sang `140s` |
| `t = 130s` | Đọc `K` | **Miss**, vẫn không có mục gốc | **Hit**, dời deadline sang `190s` |
| `t = 200s` | Đọc `K` | **Miss** | **Miss**, quá 190 giây vì không có truy cập thêm |

Biểu diễn ngắn gọn:

```text
TTL = 60s
Ghi t=0          Đọc t=40        Đọc t=80        Đọc t=130       Đọc t=200
   |----------------|---------------|---------------|----------------|
Fixed deadline:
   t=60 ── mục gốc hết hạn; các lần đọc sau đều miss nếu không nạp lại

Sliding deadline:
   t=60 → t=100 → t=140 → t=190 ── hết hạn trước lần đọc t=200
```

Nếu ứng dụng có cơ chế *cache-aside*, một lần **miss** tại `t = 80s` của fixed TTL có thể khiến nó nạp `V2` từ nguồn và ghi một mục mới với deadline mới. Kể từ đó, các lần đọc tiếp theo phải được phân tích theo mục vừa nạp, không phải theo mục `V1` trong bảng trên.

### Trường hợp cập nhật giá trị

Giả sử cache có `K → V1` tại `t = 0`, TTL 60 giây. Tại `t = 30s`, ứng dụng cập nhật đúng giá trị `K → V2`:

| Cách xử lý cập nhật | Deadline sau thao tác `t = 30s` | Ý nghĩa |
| --- | --- | --- |
| Ghi mới và **đặt lại TTL 60 giây** | `t = 90s` | `V2` có một khoảng sống mới |
| Ghi mới nhưng **giữ deadline cũ** | `t = 60s` | `V2` chỉ còn 30 giây để được dùng |
| Chỉ **gia hạn TTL**, không đổi value | `t = 90s` nhưng value vẫn `V1` | **Không phản ánh cập nhật dữ liệu**; có thể kéo dài dữ liệu sai |
| Xóa cache và để lần đọc sau tải lại | Không còn mục cho đến khi nạp lại | Miss tiếp theo có thể đọc dữ liệu mới nếu nguồn đã commit |

Vì vậy, hỏi “cập nhật có reset TTL không?” luôn cần hai phần: **cập nhật dữ liệu nào** và **có quy định lại mốc hết hạn không**.

## 4. Gia hạn TTL khi đọc: lợi ích và cái giá phải trả

### 4.1. Khi nào sliding TTL có ích?

Sliding TTL là chính sách giữ một mục cho tới khi nó **không được truy cập trong một khoảng thời gian**. Những mục được dùng liên tục được giữ lại, còn mục không còn nhu cầu có thể hết hạn.

Một số ví dụ phù hợp:

- **Phiên làm việc với thời gian chờ do không hoạt động** (*idle session timeout*): người dùng thao tác hợp lệ giúp phiên tiếp tục tồn tại.
- **Bộ nhớ đệm tính toán đắt và có thể tái sử dụng lâu**: mục hot có thể được giữ nếu nghiệp vụ cho phép.
- **Cache dữ liệu tham chiếu ít biến động**: có thể giảm nạp lại, miễn là vẫn có cách cập nhật khi nguồn thay đổi.

Trong những trường hợp này, việc gia hạn khi đọc có thể tăng hit rate, giảm số lần tải nguồn và giảm độ trễ của đường đọc.

### 4.2. Khi nào gia hạn khi đọc trở thành vấn đề?

Giả sử TTL 60 giây và một sản phẩm được đọc mỗi 5 giây. Với sliding TTL, nếu không có giới hạn khác, **deadline liên tục lùi về phía trước**. Nếu giá sản phẩm thay đổi tại nguồn mà cache không được vô hiệu hóa hoặc làm mới, giá cũ có thể được trả về gần như vô hạn.

Đây là khác biệt trọng yếu giữa:

- **Tuổi của mục** (*age since loaded/created*): đã bao lâu kể từ khi dữ liệu được lấy từ nguồn.
- **Khoảng nhàn rỗi** (*idle time*): đã bao lâu kể từ lần truy cập gần nhất.

Sliding TTL kiểm soát **idle time**; bản thân nó **không giới hạn tuổi dữ liệu**. Nếu nghiệp vụ giới hạn độ cũ của kết quả, cần thêm hard TTL/maximum age hoặc invalidation/refresh có kiểm chứng.

Một số tác động khác:

1. **Nhiều mục được giữ lâu hơn:** mục được đọc đều đặn sẽ ít hết hạn theo idle timeout. Nếu cache bị giới hạn dung lượng, chính sách eviction vẫn hoạt động, nhưng hành vi thay thế mục có thể khác fixed TTL.
2. **Chi phí thao tác đọc:** một số cơ chế time-to-idle phải cập nhật deadline/metadata mỗi lần đọc; với cache phân tán, có thể phát sinh lệnh hoặc ghi metadata bổ sung. Cần đo chi phí thực tế.
3. **Bỏ sót cập nhật nguồn:** các mục ít truy cập hết hạn tự nhiên, trong khi mục hot lại có nguy cơ lưu dữ liệu cũ lâu nhất.
4. **Kết quả negative caching:** nếu cache lưu “không tìm thấy” cho một mã chưa tồn tại, liên tục gia hạn khi đọc có thể khiến hệ thống tiếp tục báo không tồn tại sau khi bản ghi đã được tạo.
5. **Không bảo đảm an toàn trước sự cố:** một lượt đọc chỉ gia hạn hạn sử dụng; nó không nhất thiết tăng tính bền vững hay đồng bộ với database.

### 4.3. Chỉ gia hạn khi **đọc có kết quả hợp lệ**

Nếu cache trả **miss**, ứng dụng không thể đơn giản giả định đã có giá trị cần gia hạn. Cần xác định rõ:

- Miss do **khóa chưa có** hay mục **đã hết hạn**?
- Việc đọc có tạo mục mới qua loader không?
- Có lưu dấu “không tìm thấy” không, và dấu đó có TTL riêng không?
- Nếu giá trị được tải lại từ nguồn, mốc “ghi mới” bắt đầu từ lúc nào?

Đừng biến việc “gia hạn khi có truy cập” thành chính sách tự động tạo lại các mục đã hết hạn mà không kiểm tra dữ liệu nguồn.

## 5. Gia hạn TTL khi cập nhật: chính xác về giá trị chưa đủ

Gia hạn sau khi **ghi một giá trị mới** thường hợp lý: dữ liệu vừa được nạp hoặc cập nhật có thể được cho một khoảng sống mới. Tuy nhiên, có nhiều loại cập nhật:

| Kiểu cập nhật | Ví dụ | Chính sách cần cân nhắc |
| --- | --- | --- |
| **Nạp mới từ nguồn** | Sau miss, đọc giá hiện tại từ database | Có thể bắt đầu TTL mới từ lúc nạp thành công |
| **Ghi một giá trị đã thay đổi** | `price=1590000 → 1690000` | Phải bảo đảm giá mới có nguồn đáng tin, và quyết định reset hay giữ deadline |
| **Ghi lại cùng giá trị** | Retry `put(K, V)` | Reset TTL có thể kéo dài tuổi giá trị mà không kiểm tra độ mới |
| **Chạm TTL mà không thay giá trị** | `EXPIRE K 60` | Mục cũ tồn tại lâu hơn; không giải quyết staleness |
| **Chỉ cập nhật một phần dữ liệu** | Giá đổi nhưng cache chứa cả giá + tồn kho | Cần giữ tính nhất quán của toàn value; tránh ghi đè trường mới bằng snapshot cũ |
| **Nguồn dữ liệu vừa commit** | Cập nhật giá trong database | Cần cập nhật/invalidate cache phù hợp, có xử lý cạnh tranh |

**TTL không phải cơ chế đồng bộ dữ liệu.** Nếu cập nhật nguồn thành công nhưng cache vẫn chứa value cũ, thêm 60 giây TTL cho value đó khiến tình trạng không nhất quán kéo dài hơn. Trước hết phải quyết định cách thay value hoặc xóa mục, sau đó mới chọn thời gian sống.

### Cạnh tranh cập nhật: cache có thể bị ghi đè ngược

```mermaid
sequenceDiagram
    participant R as Luồng đọc R
    participant DB as Database
    participant W as Luồng cập nhật W
    participant C as Cache
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V1
    W->>DB: UPDATE K = V2
    DB-->>W: COMMIT
    W->>C: PUT K = V2, TTL 60s
    R->>C: PUT K = V1, TTL 60s
    Note over C: V1 cũ ghi đè V2 và được reset TTL
```

Đây là ví dụ về **stale cache fill**: luồng đọc lấy `V1` trước khi nguồn đổi, nhưng ghi vào cache sau khi luồng cập nhật đã ghi `V2`. Việc reset TTL ở lần ghi cuối làm `V1` tiếp tục tồn tại thêm một chu kỳ.

Các giải pháp tùy yêu cầu nhất quán gồm kiểm soát phiên bản khi ghi cache, chỉ cho phép giá trị có phiên bản mới hơn thay thế, điều phối các lần nạp cùng khóa và thiết kế invalidation quanh thời điểm commit nguồn. Chỉ thay TTL, hoặc chỉ thêm khóa phân tán, không tự giải quyết mọi tình huống cạnh tranh.

## 6. Hết hạn, làm mới và loại bỏ vì dung lượng là ba việc khác nhau

Một mục cache có thể biến mất hoặc đổi giá trị vì nhiều nguyên nhân:

| Cơ chế | Tác động chính | Có nhất thiết lấy dữ liệu mới từ nguồn? |
| --- | --- | --- |
| **Expiration / TTL** | Mục vượt thời hạn, lần đọc sau không dùng giá trị đã hết hạn | Không; ứng dụng/loader phải thực hiện nạp lại nếu cần |
| **Refresh** | Cố gắng nạp giá trị mới cho một mục để thay dữ liệu cũ | Có nếu thao tác refresh thành công và có loader |
| **Invalidation** | Chủ động loại bỏ mục khi biết dữ liệu đã thay đổi | Không; lần đọc sau có thể phải nạp lại |
| **Eviction** | Loại mục vì sức chứa, áp lực bộ nhớ hoặc chính sách thay thế | Không; mục bị loại có thể miss ngay cả khi chưa hết TTL |

Một tùy chọn như `refreshAfterWrite` trong Caffeine **không phải** là `expireAfterAccess`. Refresh nhằm **tải lại giá trị** (theo cơ chế loader) khi đủ điều kiện; expire-after-access nhằm **dời thời điểm hết hạn** dựa trên truy cập. Nhiều công nghệ có thể kết hợp refresh với expiration nhưng phải hiểu rõ liệu lần đọc đang trả dữ liệu cũ hay mới trong lúc refresh.

## 7. Thực hành với Caffeine

Caffeine là cache trong tiến trình Java. Hai cấu hình sau nêu rõ khác biệt; đây là các đoạn minh họa cần đặt trong lớp/phương thức Java có các import tương ứng:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, String> fixedTtl = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();

Cache<String, String> idleTtl = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterAccess(Duration.ofSeconds(60))
    .recordStats()
    .build();

fixedTtl.put("product:SKU-42", "V1");
idleTtl.put("product:SKU-42", "V1");

String fromFixed = fixedTtl.getIfPresent("product:SKU-42");
String fromIdle = idleTtl.getIfPresent("product:SKU-42");
```

- Với `fixedTtl`, một lần `getIfPresent` trả kết quả **không đặt lại** khoảng `expireAfterWrite`. Ghi lại `put` làm đổi mốc ghi và thường bắt đầu khoảng sống mới.
- Với `idleTtl`, truy cập hợp lệ qua thao tác đọc cache sẽ làm mới mốc hoạt động để xét `expireAfterAccess`; ghi cũng được tính khi xác định trạng thái hoạt động theo cơ chế cache.
- `recordStats()` giúp theo dõi hit/miss, **không cho biết giá trị còn đúng với nguồn hay không**.
- Expiration có thể được dọn dẹp theo cơ chế bảo trì của thư viện, nhưng một thao tác đọc phù hợp không được trả mục đã hết hạn như một hit hợp lệ chỉ vì bộ nhớ chưa được thu hồi.

Nếu muốn giới hạn **cả thời gian nhàn rỗi lẫn tuổi kể từ lần ghi**, có thể khai báo hai điều kiện:

```java
Cache<String, String> bounded = Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5))
    .expireAfterWrite(Duration.ofMinutes(30))
    .maximumSize(10_000)
    .build();
```

Trong cấu hình này, đọc liên tục có thể giữ một mục tránh hết hạn vì nhàn rỗi, nhưng **không thể kéo dài quá 30 phút kể từ lần ghi gần nhất** chỉ bằng cách đọc. Lưu ý: một thao tác `put` hoặc một lần nạp lại tạo ra mốc ghi mới. Vì thế, `expireAfterWrite` **không phải hard deadline tính từ lần tạo ban đầu** nếu mục liên tục bị ghi lại.

Caffeine không đồng bộ dữ liệu với database tự động. Nếu nguồn đổi nhưng cache chỉ được đọc và gia hạn theo `expireAfterAccess`, giá trị có thể cũ. Cần invalidation, loader/refresh có chủ đích hoặc kiểm tra phiên bản, tùy yêu cầu.

## 8. Thực hành với Redis

Redis lưu TTL theo khóa. Một số lệnh quan trọng:

```redis
# Tạo mục với TTL 60 giây
SET product:SKU-42 "{\"price\":1590000}" EX 60

# GET thông thường không gia hạn TTL
GET product:SKU-42
TTL product:SKU-42

# GETEX trả giá trị và đặt lại TTL 60 giây trong cùng thao tác
GETEX product:SKU-42 EX 60
TTL product:SKU-42

# Thay value và đặt lại TTL 60 giây
SET product:SKU-42 "{\"price\":1690000}" EX 60

# Thay value nhưng cố ý giữ TTL đang có (khi khóa còn tồn tại)
SET product:SKU-42 "{\"price\":1690000}" KEEPTTL

# Chỉ đặt lại TTL, không thay giá trị
EXPIRE product:SKU-42 60
```

Đoạn lệnh là **các ví dụ độc lập về hành vi**, không phải một bài thực hành buộc chạy tuần tự: thực hiện hai lệnh `SET` liên tiếp sẽ làm thay đổi trạng thái của cùng khóa và khiến kết quả `TTL` phụ thuộc thời điểm chạy.

Các điểm phải nhớ:

1. **`GET` không làm gia hạn TTL** của khóa Redis theo mặc định.
2. **`GETEX key EX 60`** lấy giá trị và đặt lại expiry khi khóa tồn tại. Đây là thao tác đơn lẻ trên Redis, tránh khoảng trống giữa `GET` rồi `EXPIRE` ở hai lệnh riêng. Lệnh `GETEX` có từ Redis 6.2.
3. **`SET key value EX 60`** ghi value mới và bắt đầu thời hạn mới. Một lệnh `SET key value` thông thường **xóa TTL hiện có**, khiến khóa không còn tự hết hạn, trừ khi dùng tùy chọn giữ/đặt expiry phù hợp.
4. **`SET ... KEEPTTL`** bảo tồn TTL hiện có khi thay value. Nếu khóa vốn không có hạn thì lệnh này không tự tạo TTL mới.
5. **`EXPIRE` chỉ dời deadline**. Nó không kiểm tra giá trị có mới hơn nguồn hay không. `TTL` trả `-1` nếu khóa tồn tại mà không có expiry, và `-2` nếu khóa không tồn tại.

Nếu muốn time-to-idle, ứng dụng có thể dùng `GETEX` cho mỗi lần truy cập hợp lệ. Với lượng đọc rất lớn, phải tính cả chi phí thực thi lệnh và cập nhật expiry metadata, thay vì mặc định cho rằng “đọc cache luôn miễn phí”. Nếu còn yêu cầu **hard deadline** không vượt quá tuổi dữ liệu, cần lưu và kiểm tra mốc giới hạn hoặc triển khai thao tác nguyên tử phù hợp để không gia hạn vượt giới hạn; chỉ dùng `GETEX ... EX 60` lặp lại sẽ không tự tạo giới hạn tuyệt đối.

## 9. Spring Cache: chính sách TTL nằm ở provider

Spring Cache là cơ chế trừu tượng khai báo đọc/ghi cache, thường qua `@Cacheable`, `@CachePut` và `@CacheEvict`. Chú thích `@Cacheable` **không tự có quy tắc chung rằng mỗi lần hit phải reset TTL**: hành vi phụ thuộc `CacheManager`, nhà cung cấp cache và cấu hình.

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto getProduct(String sku) {
    return repository.findProduct(sku);
}

@CachePut(cacheNames = "products", key = "#result.sku")
public ProductDto updateProduct(ProductUpdate update) {
    return repository.save(update);
}
```

Trong ví dụ minh họa:

- Với `getProduct`, khi có hit, phương thức nghiệp vụ có thể không chạy. **TTL có gia hạn hay không** phải xét cách cache provider xử lý `get`.
- Với `updateProduct`, Spring Cache thực thi phương thức rồi cập nhật cache bằng kết quả trả về. **Việc ghi lại có reset TTL hay không** phụ thuộc chính sách backend.
- Ví dụ giả định các kiểu dữ liệu và repository đã có, Spring caching được bật và lời gọi đi qua interceptor/proxy của Spring. Thực tế cần thiết kế ranh giới transaction, commit database và thời điểm công bố thay đổi cache.

Ví dụ, khi backend là Caffeine, `expireAfterWrite` và `expireAfterAccess` tạo hai hành vi khác nhau. Khi backend là Redis, TTL thông thường được áp ở thao tác ghi và đọc `GET` có thể không gia hạn; một số phiên bản/cấu hình Spring Data Redis có hỗ trợ **time-to-idle** bằng `GETEX` nếu bật rõ ràng. Không nên suy từ chú thích rằng tất cả phiên bản của Redis Cache hoặc Spring Data Redis đều hỗ trợ sliding TTL giống nhau.

Nếu cần hành vi nhất quán giữa các môi trường, hãy ghi rõ **hợp đồng TTL** trong cấu hình và kiểm thử trên provider thực tế: mốc hết hạn sau ghi, đọc hit có đẩy deadline không, cập nhật có thay TTL không, và điều gì xảy ra khi hit một mục có dữ liệu cũ.

## 10. Chọn chính sách cho từng loại dữ liệu

Không có một quy tắc gia hạn TTL phù hợp mọi loại cache. Bảng dưới đây là điểm khởi đầu để thảo luận theo nghiệp vụ:

| Loại dữ liệu | Chính sách thường đáng cân nhắc | Lý do |
| --- | --- | --- |
| Giá bán, trạng thái đơn hàng | Fixed TTL tương đối ngắn, invalidation theo sự kiện hoặc refresh có kiểm soát | Đọc nhiều không nên kéo dài thông tin cũ |
| Danh mục ít thay đổi | Fixed TTL dài hơn, có cơ chế xóa khi sửa | Giảm tải đọc nhưng vẫn chủ động phản ánh thay đổi |
| Kết quả tính toán đắt, nguồn ít đổi | Có thể kết hợp idle TTL và giới hạn tuổi tối đa | Giữ mục hot, vẫn giới hạn độ cũ |
| Phiên làm việc theo hoạt động | Idle timeout **kèm thời hạn tuyệt đối** nếu yêu cầu bảo mật | Hoạt động hợp lệ kéo dài phiên, nhưng không vượt giới hạn tổng |
| Negative cache (“không tìm thấy”) | TTL ngắn từ lúc xác minh ở nguồn | Tránh giữ kết luận không tồn tại sau khi dữ liệu mới xuất hiện |
| Khóa idempotency, giới hạn an toàn, token | Thời hạn theo hợp đồng bảo mật/nghiệp vụ; không gia hạn tùy tiện | Gia hạn theo mỗi lần đọc có thể thay đổi ý nghĩa chống trùng hoặc thời hạn sử dụng |

Ví dụ phiên làm việc có **idle timeout 20 phút** và **thời hạn tuyệt đối 8 giờ**: mỗi hoạt động hợp lệ có thể dời thời hạn nhàn rỗi thêm 20 phút, nhưng phiên vẫn phải kết thúc sau 8 giờ tính từ lúc bắt đầu, kể cả nếu người dùng hoạt động liên tục. Đây là hai giới hạn khác nhau. Các hệ thống xác thực còn cần xác minh quyền truy cập, thu hồi phiên và cơ chế an toàn khác; TTL đơn lẻ không thay thế chúng.

### Quyết định thiết kế theo ba câu hỏi

1. **Dữ liệu được phép cũ bao lâu?** Nếu tối đa 2 phút kể từ khi nạp, chỉ sliding TTL không đủ.
2. **Yêu cầu nào thật sự được phép gia hạn?** Chỉ hit hợp lệ, chỉ thao tác ghi thành công, hay mọi yêu cầu truy cập? Cần định nghĩa và kiểm tra.
3. **Khi nguồn thay đổi, cache biết bằng cách nào?** Invalidation, cập nhật cache sau commit, refresh, kiểm tra phiên bản, hoặc chỉ chờ TTL?

Nếu không trả lời được câu thứ ba, gia hạn TTL thường chỉ làm tăng khả năng giữ dữ liệu cũ.

## 11. Đo lường tác động trong vận hành

Đừng chỉ đo số hit. Hãy so sánh hai cấu hình bằng cùng tập yêu cầu:

| Chỉ số | Câu hỏi muốn trả lời |
| --- | --- |
| **Hit rate / miss rate** | Gia hạn TTL có giảm lượt miss không? |
| **p50/p95/p99 latency** | Độ trễ người dùng có thật sự giảm không? |
| **Source QPS / DB reads** | Số truy vấn nguồn giảm bao nhiêu? |
| **Stale read count / age of served data** | Có trả giá trị cũ hơn giới hạn nghiệp vụ không? |
| **Cache size / eviction count** | Giữ mục lâu hơn có làm tăng áp lực bộ nhớ hay eviction không? |
| **Expiration count / refresh failures** | Có phát sinh churn hoặc lỗi nạp lại nhiều không? |
| **TTL extension operations** | Mỗi lần đọc có làm tăng chi phí mạng/metadata không? |

Ví dụ giả định trong cùng 10 phút đo:

| Cấu hình | Hit rate | Đọc DB | p95 đọc API | Số lượt trả dữ liệu cũ vượt ngưỡng |
| --- | ---: | ---: | ---: | ---: |
| Fixed TTL 60s | 82% | 1.800 | 42 ms | 5 |
| Sliding TTL 60s | 95% | 500 | 24 ms | 270 |

Số liệu **minh họa**, không phải benchmark của công nghệ cụ thể. Sliding TTL có thể cải thiện hit rate và p95 nhưng lại làm vượt giới hạn độ mới nhiều hơn. Nếu nghiệp vụ yêu cầu độ mới, cấu hình 95% hit chưa chắc tốt hơn 82% hit.

Để thử nghiệm có ý nghĩa, hãy sử dụng cùng tải đọc, tần suất cập nhật nguồn và dung lượng cache. Thử cả **khóa hot**, **khóa ít truy cập** và **thay đổi nguồn ngay sau khi một mục được nạp**. Với Redis, kiểm tra thực tế `TTL` sau `GET` so với `GETEX`; với Caffeine, kiểm tra mốc miss của `expireAfterWrite` so với `expireAfterAccess`. Khi có nhiều yêu cầu cùng miss, cân nhắc *single-flight/request coalescing*, TTL jitter hoặc các chiến lược chống cache stampede; chỉ gia hạn TTL không giải quyết hoàn toàn vấn đề này.

## 12. Tự kiểm tra

**Câu 1.** Một mục được ghi lúc `t = 0s` với TTL 60 giây. Nếu hit tại `t = 40s`, thời điểm hết hạn của mục theo `expireAfterWrite` và `expireAfterAccess` lần lượt là bao nhiêu?

**Câu 2.** Redis có `SET K V EX 120`. Sau 90 giây, ứng dụng gọi `GET K`. Thời hạn còn lại có tự quay về 120 giây không? Điều gì thay đổi nếu dùng `GETEX K EX 120`?

**Câu 3.** Một giá sản phẩm được đọc mỗi 10 giây, sliding TTL 30 giây. Nếu nguồn đổi giá nhưng không invalidation hoặc refresh, cơ chế này có đảm bảo thấy giá mới trong 30 giây không?

**Câu 4.** Ở Redis, điều gì có thể xảy ra với TTL khi ứng dụng dùng `SET K newValue` mà không khai báo `EX` hoặc `KEEPTTL`?

**Câu 5.** Tại sao `@Cacheable` không đủ để kết luận rằng mỗi cache hit sẽ gia hạn TTL?

**Câu 6.** Một phiên có idle timeout 20 phút và absolute limit 8 giờ. Người dùng thao tác mỗi 5 phút suốt 9 giờ. Phiên có nên còn hiệu lực sau giờ thứ tám không?

**Đáp án gợi ý:**

1. `expireAfterWrite`: `t = 60s`; `expireAfterAccess`: `t = 100s`.
2. `GET` không gia hạn TTL theo mặc định; `GETEX K EX 120` vừa đọc vừa đặt lại TTL 120 giây nếu khóa tồn tại.
3. Không. Mỗi lần hit có thể tiếp tục đẩy deadline, khiến giá cũ tồn tại lâu nếu thiếu cơ chế làm mới.
4. Lệnh `SET` thông thường xóa expiry hiện có; khóa có thể chuyển thành không có thời hạn hết hạn.
5. Spring Cache trừu tượng hóa thao tác cache; hành vi gia hạn phụ thuộc provider và cấu hình TTL/time-to-idle.
6. Không. Idle timeout được gia hạn khi hoạt động, nhưng hard deadline 8 giờ vẫn phải được thực thi.

Điểm cần ghi nhớ khi triển khai **DATA_CACHING** là phải xác định **thời điểm bắt đầu TTL**, **thao tác nào đặt lại đồng hồ** và **giới hạn độ cũ mà nghiệp vụ chấp nhận**. Gia hạn khi đọc chủ yếu giữ những mục còn được sử dụng; gia hạn khi cập nhật có thể dành thêm thời gian cho giá trị mới. Cả hai đều tác động đến hit rate, tải nguồn và bộ nhớ, nhưng **không tự xác nhận giá trị vẫn đúng hoặc mới nhất**.
