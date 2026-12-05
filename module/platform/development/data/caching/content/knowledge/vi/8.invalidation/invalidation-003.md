# Vô hiệu hóa toàn vùng cache và phạm vi ảnh hưởng

## 1. Khi nào cần vô hiệu hóa toàn vùng cache?

Trong một hệ thống có cache, **vô hiệu hóa** (*invalidation*) là làm cho dữ liệu đã lưu không còn được sử dụng như một kết quả cache hợp lệ. Nếu một sản phẩm đổi giá, ứng dụng có thể chỉ cần xóa mục ứng với sản phẩm đó. Nhưng nếu **quy tắc tính giá của toàn bộ danh mục thay đổi**, việc xác định từng khóa liên quan có thể khó khăn hoặc dễ bỏ sót. Khi ấy, một lựa chọn là **vô hiệu hóa toàn vùng cache** (*region-wide invalidation* hoặc *clear cache*).

Một **vùng cache** (*cache region*, *named cache*) là tập hợp mục dữ liệu được quản lý dưới một phạm vi logic, chẳng hạn `productDetails`, `pricingRules` hoặc `searchResults`. **Xóa toàn vùng** nghĩa là mọi mục thuộc vùng đó cần được xem là không còn sử dụng được. Cách hiện thực có thể là xóa vật lý các mục, đánh dấu chúng vô hiệu, hoặc đổi phiên bản không gian khóa để các mục cũ không còn được tra cứu.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu trong khi kiểm soát tính đúng đắn, độ mới và dung lượng. Vì vậy, xóa toàn vùng không đơn thuần là "dọn bộ nhớ": thao tác này có thể giúp ngăn trả dữ liệu cũ nhưng cũng làm tăng cache miss, độ trễ và tải lên database ngay sau đó.

Sau bài này, bạn cần:

1. Phân biệt xóa **một khóa**, **một vùng cache**, **một nhóm vùng** và **toàn bộ hệ thống lưu cache**.
2. Xác định phạm vi thật sự của lệnh xóa khi dùng Caffeine, Redis, Spring Cache và hệ thống nhiều tầng.
3. Nhận ra các rủi ro: xóa nhầm dữ liệu khác, dồn tải vào nguồn, đọc/ghi cạnh tranh khiến dữ liệu cũ quay lại.
4. Biết khi nào nên xóa toàn vùng, khi nào nên dùng invalidation có chọn lọc, TTL hoặc đổi phiên bản khóa.
5. Thiết kế quy trình thực hiện, quan sát và phục hồi phù hợp với yêu cầu vận hành.

## 2. Phân biệt cấp độ vô hiệu hóa

Giả sử ứng dụng thương mại điện tử có các vùng cache:

```text
productDetails
  SKU-42 -> dữ liệu sản phẩm 42
  SKU-99 -> dữ liệu sản phẩm 99

productPrices
  SKU-42:VND -> giá sản phẩm 42 bằng VND
  SKU-99:VND -> giá sản phẩm 99 bằng VND

searchResults
  keyword=keyboard&page=1 -> danh sách kết quả
```

| Thao tác | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| **Xóa một khóa** | Chỉ mục `productPrices["SKU-42:VND"]` không còn hợp lệ | Giá một sản phẩm đổi |
| **Xóa theo nhóm khóa** | Xóa các khóa có quan hệ với một đối tượng, tenant hoặc phiên bản | Cập nhật cả giá và các biến thể tiền tệ của một sản phẩm |
| **Xóa toàn vùng** | Mọi mục của `productPrices` không còn hợp lệ | Thay toàn bộ thuật toán hoặc bảng quy tắc giá |
| **Xóa nhiều vùng** | Đồng thời vô hiệu hóa `productPrices` và `searchResults`, v.v. | Cập nhật ảnh hưởng nhiều dạng dữ liệu dẫn xuất |
| **Xóa toàn bộ kho cache** | Có thể ảnh hưởng cả dữ liệu không liên quan | Chỉ dùng khi thật sự có chủ đích và kiểm soát phạm vi |

**Tên vùng cache không nhất thiết trùng tên database, Redis database, JVM hay ứng dụng.** Chẳng hạn, Spring Cache dùng tên `productPrices` để lựa chọn vùng logic thông qua `CacheManager`; Redis có thể lưu các mục của vùng ấy thành nhiều khóa có tiền tố. Một lệnh xóa vùng trong Spring Cache **không có nghĩa** là phải xóa mọi khóa Redis trên instance.

### 2.1. Từ "clear" có thể chỉ hai thao tác khác nhau

Ở mức hợp đồng API, `clear()` thường yêu cầu vùng cache trở về trạng thái không có mục khả dụng. Nhưng cách nhà cung cấp hiện thực rất khác nhau:

- **Xóa vật lý:** duyệt hoặc xóa các mục trong cấu trúc lưu trữ.
- **Đổi thế hệ khóa:** tăng một phiên bản để các lần đọc mới không còn truy cập được những mục của phiên bản cũ; các khóa cũ có thể vẫn chiếm bộ nhớ tới khi TTL/cleanup loại bỏ.

Với cache phân tán, việc "mục không còn được dùng" cũng cần xét các yêu cầu đang xử lý, bản sao trên các máy và tầng cache cục bộ. Một lời gọi API trả thành công chỉ có ý nghĩa theo bảo đảm của provider và thời điểm hoàn tất mà provider định nghĩa.

## 3. Phạm vi ảnh hưởng: quan trọng hơn tên lệnh

Một lỗi vận hành thường gặp là nghĩ rằng gọi `clear()` tại một tiến trình sẽ tự xóa cache ở mọi nơi. Để biết tác động thực tế, cần xác định **nơi lưu dữ liệu** và **ai sử dụng vùng đó**.

| Kiến trúc / nơi lưu | Lệnh xóa có thể tác động đến đâu? | Điều không tự được bảo đảm |
| --- | --- | --- |
| Caffeine trong JVM A | Vùng cache nằm trong JVM A | Các JVM B, C vẫn có bản sao riêng |
| Redis được nhiều ứng dụng dùng chung | Các khóa phù hợp với vùng/namespace mà thao tác nhắm tới | Cache cục bộ L1 trên từng ứng dụng không tự được làm sạch |
| Spring Cache với một `CacheManager` | Cache có tên được chọn trong manager/provider đó | Cache cùng tên thuộc manager hoặc ứng dụng khác không nhất thiết bị xóa |
| Nhiều vùng logic chia chung Redis | Tập khóa thuộc vùng theo quy ước tiền tố/cấu hình | Dữ liệu ngoài vùng phải được giữ nguyên nếu xác định đúng phạm vi |
| Cache hai tầng L1 (local) + L2 (Redis) | Tùy tầng nhận được tín hiệu invalidation | Xóa L2 không tự hủy giá trị cũ còn trong L1 |
| Nhiều vùng địa lý / cluster | Phụ thuộc cơ chế replication, partition và propagation | Không mặc định có thời điểm xóa đồng thời toàn hệ thống |

Ví dụ có hai instance của ứng dụng:

```mermaid
flowchart LR
    Client["Client"] --> LB["Load balancer"]
    LB --> A["App A"]
    LB --> B["App B"]
    A --> L1A["L1 Cache A (Caffeine)"]
    B --> L1B["L1 Cache B (Caffeine)"]
    A --> R["Redis L2 dùng chung"]
    B --> R
    R -. "Miss" .-> DB["Database"]
```

Nếu App A gọi `L1A.invalidateAll()`, L1A bị xóa nhưng L1B và Redis vẫn có thể giữ dữ liệu. Nếu xóa các khóa liên quan trong Redis, hai L1 vẫn có thể trả dữ liệu cũ. Để đạt một mục tiêu nhất quán chung, cần quy trình invalidation bao phủ **tất cả các tầng có thể phục vụ dữ liệu**, hoặc một cơ chế phiên bản kiểm soát việc đọc từ những tầng đó.

### 3.1. Câu hỏi kiểm tra phạm vi trước khi xóa

Trước khi triển khai một lệnh xóa toàn vùng, hãy trả lời:

- **Vùng logic là gì?** Tên cache, quy ước tiền tố khóa, kiểu dữ liệu và nguồn gốc của giá trị.
- **Ai dùng chung?** Một phương thức, cả ứng dụng, nhiều service, tenant khác hay môi trường khác?
- **Nơi nào có bản sao?** JVM, Redis, cache trình duyệt, CDN, gateway hay cache của dịch vụ khác?
- **Có giới hạn tenant không?** Xóa theo mọi tenant có phải là chủ đích nghiệp vụ?
- **Khi nào vùng mới có hiệu lực?** Ngay khi trả ACK, sau khi mọi bản sao nhận tín hiệu, hay sau khi đọc phiên bản mới?
- **Có thể nạp lại an toàn không?** Nguồn dữ liệu có đủ công suất khi phần lớn request cùng miss?

Nếu chưa biết câu trả lời, chưa nên suy rằng một lệnh `clear` là "toàn cục" hay "an toàn".

## 4. Xóa toàn vùng có thể tạo ra một đợt cache miss lớn

Giả sử API có tải ổn định **1.000 lượt tra cache/giây**, hit rate 95% và mỗi miss cần một lượt đọc database (đơn giản hóa để minh họa):

```text
Trước clear:
  1.000 lượt/giây x (1 - 0,95) = 50 lượt đọc DB/giây

Ngay sau clear, giả sử hit rate tạm còn 20%:
  1.000 lượt/giây x (1 - 0,20) = 800 lượt đọc DB/giây

Tăng tải đọc DB theo giả định:
  800 / 50 = 16 lần
```

Con số 16 lần **không phải dự báo mặc định**. Tải thực tế phụ thuộc phân bố khóa, tốc độ cache ấm trở lại, single-flight, cơ chế nạp và số truy vấn mỗi miss. Tuy vậy, ví dụ cho thấy tại sao một thao tác xóa toàn vùng có thể làm tăng độ trễ p95/p99, gây nghẽn database hoặc kích hoạt **cache stampede**.

### 4.1. Thundering herd sau khi xóa

```mermaid
sequenceDiagram
    participant O as Operator
    participant C as Cache
    participant A as Nhiều request
    participant DB as Database
    O->>C: Clear vùng productDetails
    Note over C: Mọi mục cũ không còn hợp lệ
    A->>C: GET cùng khóa hot K
    C-->>A: MISS
    A->>DB: Nhiều request cùng SELECT K
    DB-->>A: Trả dữ liệu, có thể bị quá tải
    A->>C: Nạp lại K
```

Nếu nhiều request đồng thời đọc cùng một khóa hot ngay sau clear, chúng có thể cùng đi tới database. Các biện pháp cần cân nhắc:

1. **Single-flight/loading coalescing:** tại cùng một phạm vi nhất quán, chỉ một yêu cầu nạp một khóa rồi chia sẻ kết quả cho các yêu cầu còn lại.
2. **Warm-up có giới hạn tốc độ:** nạp trước nhóm khóa phổ biến khi đã chắc dữ liệu nguồn là phiên bản đúng; không phải nạp toàn bộ bất chấp chi phí.
3. **Xóa theo đợt hoặc theo nhóm khóa:** giảm đỉnh miss nếu nghiệp vụ cho phép cập nhật từng phần.
4. **Rate limiting và backpressure:** bảo vệ nguồn khi cache vừa mất nhiều hit.
5. **TTL jitter hoặc lịch refresh phù hợp:** tránh nhiều khóa hết hạn cùng thời điểm trong những tình huống dùng TTL làm cơ chế bổ trợ.

Các biện pháp giảm tải **không được làm thay đổi yêu cầu tính đúng đắn**. Ví dụ, sau thay đổi quyền truy cập cần hiệu lực ngay, không nên tiếp tục phục vụ cache chứa quyền cũ chỉ để giữ hit rate cao.

## 5. Khi nào nên xóa toàn vùng?

Xóa toàn vùng có giá trị khi tập khóa bị ảnh hưởng lớn, khó liệt kê chính xác hoặc rủi ro bỏ sót cao.

| Tình huống | Phương án đáng cân nhắc | Lý do |
| --- | --- | --- |
| Một sản phẩm đổi tên | Invalidate đúng khóa sản phẩm và các kết quả dẫn xuất có liên quan | Giữ các mục không liên quan để tránh miss hàng loạt |
| Quy tắc định giá chung thay đổi | Xóa vùng giá hoặc đổi phiên bản namespace của vùng | Nhiều kết quả cũ đều không còn đáng tin |
| Schema của giá trị cache thay đổi không tương thích | Phiên bản hóa khóa/namespace, kèm kế hoạch dọn mục cũ | Bản deploy mới không nên đọc biểu diễn cũ |
| Một tenant thay đổi dữ liệu hàng loạt | Xóa namespace của **tenant đó** nếu có thể tách được | Tránh làm mất cache của tenant khác |
| Thu hồi quyền truy cập | Invalidate có phạm vi đủ rộng, kết hợp kiểm tra quyền tại nguồn có thẩm quyền | Không thể chỉ dựa vào TTL dài để xử lý an toàn |
| Sửa lỗi dữ liệu dẫn xuất | Xóa vùng đầu ra bị ảnh hưởng sau khi đã sửa nguồn hoặc loader | Buộc lần nạp tiếp theo tính theo logic đúng |
| Chỉ muốn "giải phóng RAM" | Dùng giới hạn sức chứa và eviction phù hợp | Clear toàn vùng có thể chỉ tạo tải nạp lại vô ích |

Vấn đề không chỉ là **bao nhiêu khóa bị xóa** mà còn là **giá trị nào có thể được tái tạo đúng**, **thời điểm nào dữ liệu mới sẵn sàng**, và **ai sẽ chịu hậu quả của đợt cache miss**.

## 6. Caffeine: xóa toàn bộ vùng cache cục bộ

Caffeine là cache trong tiến trình Java. Với một cache chứa dữ liệu sản phẩm:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

products.put("SKU-42", new ProductDto("SKU-42", "Bàn phím cơ"));
products.put("SKU-99", new ProductDto("SKU-99", "Chuột không dây"));

// Xóa riêng một mục:
products.invalidate("SKU-42");

// Vô hiệu hóa toàn bộ mục trong đối tượng cache này:
products.invalidateAll();
```

Đoạn mã giả định `ProductDto` là kiểu dữ liệu đã định nghĩa trong dự án. Lệnh `invalidateAll()` tác động đến **đối tượng cache `products` hiện tại**. Nếu ứng dụng có nhiều đối tượng cache, lệnh này không tự xóa chúng. Nếu service có ba replica với ba cache Caffeine riêng, gọi ở một replica không tự lan sang hai replica còn lại.

Caffeine còn cho phép thao tác với `asMap()`, nhưng khi có mục tiêu clear nên dùng API phù hợp và hiểu rõ cách tương tác với các tác vụ nạp dữ liệu đang chạy. **Invalidation không tự hủy công việc bên ngoài đang truy vấn database**, cũng không bảo đảm mọi request đang chạy đều đọc cùng một snapshot.

### 6.1. Vùng cache trong từng instance

Ví dụ:

```text
App A / JVM A: productDetails -> [SKU-42, SKU-99]
App B / JVM B: productDetails -> [SKU-42, SKU-77]

App A: invalidateAll()

Kết quả kỳ vọng của thao tác cục bộ:
App A / JVM A: productDetails -> []
App B / JVM B: productDetails -> [SKU-42, SKU-77]  (chưa nhận invalidation)
```

Để các instance cùng vô hiệu hóa, có thể phát **sự kiện invalidation** kèm tên vùng và phiên bản, cho từng instance nhận rồi xóa cache cục bộ. Cần tính đến instance bị ngắt kết nối, sự kiện đến muộn, duplicate hoặc restart; nếu không có cơ chế bắt kịp phiên bản mới, một instance có thể tiếp tục phục vụ dữ liệu cũ.

## 7. Spring Cache: `@CacheEvict(allEntries = true)`

Spring Cache cung cấp một giao diện trừu tượng trên các nhà cung cấp cache. Với `@CacheEvict`, có thể yêu cầu xóa một mục hoặc toàn bộ mục thuộc vùng có tên:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;

public class ProductCacheAdministration {

    // Xóa vùng cache có tên productDetails:
    @CacheEvict(cacheNames = "productDetails", allEntries = true)
    public void invalidateProductDetails() {
        // Điểm kích hoạt invalidation theo nghiệp vụ.
    }

    // Xóa nhiều vùng được chỉ định:
    @Caching(evict = {
        @CacheEvict(cacheNames = "productDetails", allEntries = true),
        @CacheEvict(cacheNames = "productPrices", allEntries = true)
    })
    public void invalidateCatalogDerivedData() {
        // Điểm kích hoạt invalidation theo nghiệp vụ.
    }
}
```

Khi caching đã được bật và lời gọi đi qua interceptor Spring:

- `allEntries = true` yêu cầu xóa **toàn bộ vùng có tên** trong `CacheManager` liên quan; không có nghĩa là xóa mọi vùng của ứng dụng.
- Nếu không chỉ định `beforeInvocation = true`, eviction thường diễn ra **sau khi phương thức hoàn thành thành công**. Nếu phương thức thất bại, eviction sau lời gọi có thể không diễn ra.
- `beforeInvocation = true` thực hiện yêu cầu eviction **trước khi gọi phương thức**, kể cả sau đó phương thức gặp lỗi. Lựa chọn này có ngữ nghĩa khác và cần xem xét.
- Tên cache trùng nhau không có nghĩa chúng dùng chung dữ liệu trên hai `CacheManager` khác nhau. Nếu cấu hình nhiều manager, cần xác định chính xác manager và provider đích.
- Chú thích dựa vào cơ chế interceptor/proxy; lời gọi nội bộ trong cùng đối tượng có thể không đi qua interceptor trong cấu hình proxy thông thường.

**Vấn đề transaction:** nếu database chưa commit mà cache đã bị xóa, một reader khác có thể miss và nạp lại dữ liệu cũ trước khi transaction commit. Ngược lại, nếu transaction commit rồi xóa cache thất bại, dữ liệu cũ còn tồn tại. Đừng suy rằng đặt `@Transactional` cạnh `@CacheEvict` tự động tạo một giao dịch nguyên tử giữa database và mọi cache. Khi cần, thiết kế invalidation sau commit, outbox hoặc cơ chế sự kiện bền vững có thể thử lại, kết hợp phiên bản dữ liệu.

Hành vi `clear()` cuối cùng phụ thuộc backend của Spring Cache. Với Caffeine, nó thường là thao tác trong JVM. Với Redis, nó liên quan đến xóa những khóa mà Redis Cache nhận là thuộc vùng; chi phí, tính nguyên tử và phạm vi phải được kiểm tra trên phiên bản Spring Data Redis và cấu hình `CacheWriter` thực tế.

## 8. Redis: xóa đúng namespace thay vì xóa nhầm cả instance

Trong Redis, các vùng cache logic thường được biểu diễn bằng **tiền tố khóa**, ví dụ:

```text
productDetails::SKU-42
productDetails::SKU-99
productPrices::SKU-42:VND
session::user-17
```

Nếu cần vô hiệu hóa vùng `productDetails`, mục tiêu là **các khóa thuộc vùng đó**; những khóa `productPrices` và `session` không nằm trong phạm vi yêu cầu.

### 8.1. Các lệnh có phạm vi khác nhau

| Lệnh / cách tiếp cận | Tác động | Nhận xét |
| --- | --- | --- |
| `DEL productDetails::SKU-42` | Một khóa đã biết | Có thể chặn khi giá trị lớn, tùy kích thước và loại dữ liệu |
| `UNLINK productDetails::SKU-42` | Bỏ liên kết khóa để trả bộ nhớ theo cơ chế bất đồng bộ phù hợp | Hữu ích khi giá trị lớn; vẫn là thao tác theo khóa |
| `SCAN ... MATCH productDetails::*` và xóa khóa tìm được | Các khóa được tìm thấy theo mẫu | Cần duyệt đủ cursor; không phải snapshot nguyên tử |
| Provider API `Cache.clear()` | Vùng được provider nhận diện | Kiểm tra prefix, chiến lược clear, phiên bản và chi phí |
| `FLUSHDB` | Các khóa thuộc Redis database hiện tại, theo phạm vi lệnh | **Rộng hơn rất nhiều** một vùng cache logic |
| `FLUSHALL` | Các khóa của mọi database trên Redis instance/phạm vi đích | **Không dùng thay cho việc xóa một vùng ứng dụng** |

Trong Redis Cluster, số database khả dụng và cách định tuyến khóa khác Redis standalone; thao tác duyệt/xóa phải tính đến các node/shard. Không được giả định chạy một `SCAN` trên một node là đã quan sát toàn bộ cluster.

### 8.2. Ví dụ nhận diện khóa bằng SCAN

```redis
# Ví dụ minh họa: lấy một lượt khóa khớp với vùng logic
SCAN 0 MATCH productDetails::* COUNT 100

# Với các khóa đã xác minh thực sự thuộc vùng:
UNLINK productDetails::SKU-42 productDetails::SKU-99
```

**Đây không phải quy trình xóa đầy đủ chỉ bằng hai lệnh.** `SCAN` trả cursor cho lần duyệt tiếp theo; phải lặp tới khi cursor trở về 0. `COUNT` là gợi ý lượng công việc, không cam kết đúng 100 khóa. Trong lúc scan, khóa mới có thể xuất hiện hoặc khóa cũ bị thay đổi; vì thế **SCAN rồi UNLINK không tạo một điểm cắt nguyên tử** nơi mọi mục của vùng biến mất cùng thời điểm. Cần thiết kế rõ cách xử lý ghi đồng thời, các shard, tốc độ xóa và retry.

Trước khi thao tác trên dữ liệu thật, xác minh prefix không đụng sang vùng/tenant khác; có thể dùng một bước thống kê/đếm ước lượng số khóa, chạy theo batch nhỏ và theo dõi độ trễ Redis. Không nên dùng `KEYS` quét toàn keyspace trên hệ thống đang chịu tải lớn chỉ để thực hiện clear; một lần quét đồng bộ có thể gây gián đoạn.

### 8.3. Redis Cache của Spring dùng prefix nào?

Spring Data Redis có thể thêm tiền tố vùng vào khóa hoặc cấu hình lại cách đặt tên. Một ứng dụng có thể dùng `productDetails::SKU-42`, ứng dụng khác dùng prefix theo tenant hoặc theo version. **Không đoán chuỗi tiền tố từ tên `cacheNames` khi chưa kiểm tra cấu hình thật.**

Nếu vô hiệu hóa toàn vùng qua Spring Cache, ưu tiên giao diện cache đã cấu hình để không lặp lại logic sinh khóa ở nhiều nơi. Khi thiết kế cho quy mô lớn, cần kiểm tra cách Redis cache writer xóa theo vùng: có cách dùng quét mẫu, có cách cấu hình chiến lược batch SCAN tùy phiên bản/driver; không mặc định thao tác clear sẽ rẻ hoặc nguyên tử.

## 9. Đổi phiên bản namespace: vô hiệu hóa logic thay vì xóa ngay

Khi vùng có hàng triệu khóa, xóa vật lý từng mục có thể tốn thời gian, gây tăng tải Redis và khó đảm bảo đọc/ghi đồng thời. Một phương án khác là **versioned namespace** hoặc **generation-based invalidation**.

Ví dụ:

```text
Thế hệ hiện tại của productDetails: v7

Khóa cũ:
  productDetails:v7:SKU-42
  productDetails:v7:SKU-99

Thay đổi quy tắc dữ liệu:
  activeGeneration(productDetails) = v8

Mọi truy cập mới dùng:
  productDetails:v8:SKU-42
  productDetails:v8:SKU-99
```

Thay vì xóa ngay từng khóa `v7`, ứng dụng chuyển sang không gian khóa `v8`. Những mục `v7` không còn được đọc **nếu tất cả reader đều dùng thế hệ hiện hành**. Chúng có thể được dọn sau bằng TTL hoặc tác vụ cleanup có kiểm soát.

```mermaid
flowchart LR
    A["Reader"] --> B["Lấy activeGeneration = v8"]
    B --> C["Tạo khóa productDetails:v8:SKU"]
    C --> D{"Cache có khóa v8?"}
    D -->|Hit| E["Trả dữ liệu v8"]
    D -->|Miss| F["Nạp từ nguồn mới"]
    F --> G["Ghi vào vùng v8 rồi trả"]
    H["Các khóa v7"] -. "Không còn được reader v8 dùng" .-> C
```

**Ưu điểm:** chuyển vùng logic bằng một thay đổi version có thể nhanh hơn quét toàn bộ keyspace; các write cũ ghi vào namespace `v7` không trực tiếp làm bẩn `v8`.

**Đánh đổi và điều kiện:**

- **Mọi reader và writer** cần thống nhất cách lấy version. Nếu mỗi instance giữ version cũ trong bộ nhớ quá lâu, hệ thống vẫn có thể trả dữ liệu cũ.
- Việc đổi version phải có **điểm phát hành đáng tin cậy** (một giá trị thế hệ được quản lý nhất quán, có cơ chế lan truyền/kiểm tra) và một chính sách đối với yêu cầu đang chạy dở.
- Thao tác chuyển version không xóa vật lý dữ liệu cũ; trong giai đoạn chồng lấn, **dung lượng lưu trữ tăng** cho đến khi các thế hệ cũ được dọn.
- Cần đặt TTL/cơ chế cleanup cho các thế hệ cũ và bảo đảm không tái sử dụng tên generation một cách gây nhầm lẫn.
- Nếu mục mới `v8` vẫn được tạo bằng loader cũ hoặc dữ liệu nguồn chưa cập nhật, **đổi tên khóa không làm dữ liệu đúng hơn**.

Chiến lược này hữu ích khi đổi schema cache, thay công thức tính toán hoặc cần thay toàn bộ bộ kết quả dẫn xuất. Nhưng nó không thay thế việc giải quyết độ mới của database, quyền truy cập, hoặc việc phát tán version giữa các tầng cache.

## 10. Xóa toàn vùng trong lúc có request đang chạy: race condition

Xem tình huống cache-aside với nguồn dữ liệu từ `V1` chuyển thành `V2`:

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant DB as Database
    participant W as Writer
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V1
    W->>DB: UPDATE K = V2
    DB-->>W: COMMIT
    W->>C: CLEAR toàn vùng
    C-->>W: ACK
    R->>C: PUT K = V1
    Note over C: Mục cũ V1 được nạp lại sau khi clear
```

Đây là **stale fill**: lệnh clear chạy đúng nhưng không thể ngăn một yêu cầu đã đọc `V1` từ trước ghi lại `V1` về sau. Nếu mục có TTL dài, lỗi có thể kéo dài ngay cả khi invalidation đã trả thành công.

Các cách giảm rủi ro tùy mức nhất quán:

1. **Version/generation barrier:** mỗi lần clear chuyển thế hệ; yêu cầu cũ chỉ có thể ghi vào thế hệ cũ, trong khi yêu cầu mới chỉ đọc thế hệ mới. Cần bảo đảm reader không dùng version cũ quá thời hạn chấp nhận.
2. **Version theo dữ liệu:** gắn số phiên bản với dữ liệu; chỉ cho phép put nếu phiên bản không cũ hơn trạng thái đã biết, bằng thao tác kiểm tra và ghi đúng ranh giới đồng thời.
3. **Điều phối in-flight load:** single-flight theo khóa, cơ chế từ chối kết quả nạp trước invalidation hoặc kiểm tra generation trước khi lưu.
4. **Phát sự kiện sau commit có retry:** giảm nguy cơ bỏ sót invalidation khi nguồn đã đổi; riêng điều này chưa xử lý hết stale fill nếu không có bảo vệ phiên bản.
5. **TTL giới hạn độ cũ:** tạo ranh giới phục hồi cuối cùng khi sự kiện invalidation bị bỏ sót; không bảo đảm độ mới tức thì.

Một biến thể khác là nhiều instance nhận sự kiện clear **không cùng lúc**: instance A có thể thấy version mới trong khi B vẫn phục vụ dữ liệu thuộc version cũ. Nếu nghiệp vụ yêu cầu cutover đồng bộ, cần một giao thức rõ về lúc nào được phép trả giá trị, xác nhận các thành viên tham gia và xử lý node mất kết nối. Trong hệ thống thông thường, **eventual consistency** của cache có thể được chấp nhận nếu giới hạn độ cũ được định nghĩa.

## 11. Giới hạn tenant, môi trường và quyền hạn

Phạm vi xóa cần được thiết kế giống phạm vi truy cập dữ liệu:

```text
products:prod:tenant-A:v8:SKU-42
products:prod:tenant-B:v8:SKU-42
products:staging:tenant-A:v8:SKU-42
```

Trong ví dụ, xóa `products:prod:tenant-A:*` chỉ hợp lý nếu yêu cầu đúng là cập nhật dữ liệu của tenant A trên production. Xóa toàn `products:*` có thể ảnh hưởng tenant B và cả staging nếu chúng chia sẻ cùng kho Redis, dù lệnh được khởi tạo từ một chức năng quản trị tenant A.

Nên làm rõ:

- **Namespace của key:** có tách môi trường, dịch vụ, vùng logic, tenant và phiên bản không?
- **Quyền thực hiện:** ai được phép clear toàn vùng; thao tác có cần log kiểm toán và hạn chế tần suất không?
- **Phạm vi truy cập trên hạ tầng:** tài khoản Redis hoặc ứng dụng có thể xóa những khóa nào theo quyền đã cấp?
- **Hiệu lực nghiệp vụ:** nếu một thay đổi quyền cần hiệu lực ngay, phải kiểm tra quyền ở nguồn có thẩm quyền và thiết kế invalidation phù hợp, không dựa vào cache làm nơi quyết định duy nhất.

Việc dùng tiền tố khóa giúp giảm nhầm lẫn, nhưng **prefix tự nó không tạo phân quyền**. Cần giới hạn quyền thực thi và xác minh đầu vào nếu có API quản trị nhận tên vùng, tenant hoặc pattern cần xóa.

## 12. Quy trình vận hành để xóa toàn vùng có kiểm soát

Đối với một sự kiện có ảnh hưởng rộng nhưng không yêu cầu khẩn cấp tuyệt đối, quy trình tham khảo:

| Bước | Hành động | Kỳ vọng cần xác minh |
| --- | --- | --- |
| 1. Xác định nguyên nhân | Nguồn hoặc logic tính toán nào thay đổi? | Chỉ đúng các vùng phụ thuộc cần bị vô hiệu hóa |
| 2. Chốt phạm vi | Liệt kê cache name, provider, tenant, instance, tier, môi trường | Không lẫn sang vùng hoặc tenant khác |
| 3. Xác nhận nguồn sẵn sàng | Dữ liệu mới đã commit hoặc loader mới đã được triển khai đúng | Miss không tạo lại kết quả cũ |
| 4. Ước lượng tải | Hit rate hiện tại, lượng khóa hot, DB headroom, cache size | Có giới hạn và phương án bảo vệ nguồn |
| 5. Thực hiện invalidation | Gọi API toàn vùng, phát sự kiện hoặc đổi generation | Theo dõi lỗi, timeout và kết quả từng phạm vi |
| 6. Kiểm tra hội tụ | Đọc thử khóa bị ảnh hưởng ở các tầng/instance | Không còn phục vụ giá trị trước thay đổi trong phạm vi cam kết |
| 7. Quan sát hồi phục | Miss rate, DB QPS, latency, backlog nạp lại | Không tạo thundering herd quá ngưỡng |
| 8. Dọn và ghi nhận | Cleanup thế hệ cũ, audit event, thống kê tác động | Không sót dữ liệu cũ gây tràn bộ nhớ |

### Phân biệt "xóa xong" và "vùng đã phục vụ dữ liệu mới"

Sau `clear()`, nếu chạy thử `get(K)` thường nhận miss. Nhưng nếu ngay sau đó loader vẫn tạo `V1` vì database chưa commit hoặc một instance còn chạy logic cũ, kết quả cuối chưa đúng. Tiêu chí thành công nên bao gồm **dữ liệu trả sau lần nạp lại**, không chỉ kết quả lệnh xóa.

Một số triển khai cần có thao tác clear **lặp lại an toàn** khi timeout. Nếu không biết yêu cầu trước đã được xử lý hay chưa, chạy lại invalidation có thể vô tình xóa cả các mục vừa được nạp đúng. Cần đánh đổi giữa khả năng retry và tốn tài nguyên; với generation, có thể dùng ID thay đổi/phiên bản xác định thay vì tăng generation mỗi lần retry một cách mù quáng.

## 13. Đo tác động thay vì chỉ nhìn số khóa đã xóa

Khi thực hiện clear, nên ghi nhận **trước**, **trong** và **sau** sự kiện:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `invalidation_requests` / `failures` | Số lần yêu cầu clear, lỗi và retry |
| `invalidation_duration_ms` | Thời gian clear theo provider, p95/p99 nếu nhiều lần |
| `affected_regions` / `estimated_keys` | Phạm vi đã chủ định thay đổi và số khóa ước tính |
| `cache_hit_rate` / `cache_miss_rate` | Đợt miss có lớn hơn dự kiến không? |
| `source_qps`, `source_errors` | Nguồn dữ liệu có quá tải không? |
| `api_latency_p95_p99` | Người dùng có chịu độ trễ tăng mạnh không? |
| `refill_inflight` / `load_failures` | Bao nhiêu yêu cầu đang cùng nạp lại? |
| `served_stale_values` / `version_mismatch` | Có trả dữ liệu cũ sau invalidation không? |
| `cache_memory_bytes` | Có còn thế hệ cũ chiếm dung lượng sau cutover không? |
| `propagation_lag_ms` | Nếu có event nhiều instance, mất bao lâu để các bản sao nhận thay đổi? |

Trong thiết kế đo lường, hãy gắn một `invalidationId` hoặc `generation` với log của thao tác, tên vùng, phạm vi và thời điểm sự kiện. Tránh đưa toàn bộ danh sách khóa hoặc dữ liệu nhạy cảm vào log. Với hệ thống đa tầng, nên quan sát riêng L1 và L2; nhìn một hit rate tổng có thể che việc L1 còn phục vụ dữ liệu cũ.

### Thử nghiệm nên có

1. **Đúng phạm vi:** ghi dữ liệu vào hai vùng/tenant, clear một vùng, kiểm tra vùng còn lại vẫn dùng được.
2. **Nhiều instance:** clear ở A, kiểm tra A/B/C có cùng hành vi theo cam kết lan truyền hay không.
3. **Stale fill:** cho reader lấy dữ liệu cũ trước khi writer commit và clear, sau đó cho reader ghi cache muộn; xác nhận giá trị cũ không tái xuất hiện ngoài giới hạn cam kết.
4. **Tải đồng thời:** clear khi nhiều request cùng tra khóa hot; đo QPS/latency nguồn và mức độ gộp nạp.
5. **Lỗi và retry:** mất kết nối khi xóa, event trễ hoặc node khởi động lại; kiểm tra hệ thống có thể nhận đúng generation và hồi phục.
6. **Dọn thế hệ cũ:** nếu dùng versioned namespace, đo lượng RAM chiếm bởi các generation không còn được đọc.

## 14. Bài tập tình huống

**Tình huống A — Đổi thuật toán giá.** Sau khi một quy tắc thuế mới được áp dụng cho mọi sản phẩm, cache `productPrices` chứa giá tính theo luật cũ. Nếu toàn bộ giá đều bị ảnh hưởng, có thể xóa vùng `productPrices` hoặc phát hành một namespace version mới. Phải bảo đảm database hoặc loader đã dùng quy tắc mới, đồng thời chuẩn bị cho đợt miss.

**Tình huống B — Nhiều replica dùng Caffeine.** Ứng dụng có bốn JVM, mỗi JVM giữ `productDetails` riêng. Quản trị viên gọi `invalidateAll()` ở JVM A. Không thể khẳng định ba JVM còn lại đã bị xóa. Cần sự kiện invalidation, version hoặc cơ chế điều phối tới đủ thành viên.

**Tình huống C — Redis dùng chung nhiều vùng.** Redis chứa `productDetails::*`, `productPrices::*` và `session::*`. Xóa toàn vùng `productDetails` không được dùng `FLUSHALL` vì sẽ mất cả dữ liệu phiên và giá. Phải lựa chọn API có phạm vi đúng, kiểm tra prefix và quyền truy cập.

**Tình huống D — Cache hai tầng.** Xóa vùng sản phẩm trong Redis L2, nhưng L1 Caffeine ở một replica chưa nhận sự kiện. Replica đó vẫn có thể trả bản cũ. Cần làm rõ cơ chế lan truyền hoặc yêu cầu reader kiểm tra version chung trước khi dùng L1.

### Câu hỏi tự kiểm tra

1. **Khái niệm:** khác biệt giữa xóa một khóa và xóa toàn một vùng cache là gì? Tại sao xóa toàn vùng thường tốn chi phí hơn?
2. **Phạm vi:** `@CacheEvict(cacheNames = "products", allEntries = true)` có tự xóa tất cả cache name trong ứng dụng hoặc toàn bộ Redis instance không?
3. **Nhiều instance:** tại sao `Caffeine.invalidateAll()` ở App A không tự xóa cache ở App B?
4. **Redis:** sự khác nhau về ranh giới xóa của `SCAN ... MATCH prefix*` và `FLUSHDB` là gì? Tại sao SCAN + UNLINK không tự bảo đảm một cutover nguyên tử?
5. **Đúng đắn:** vì sao reader lấy `V1` trước khi clear có thể ghi `V1` trở lại sau khi writer đã commit `V2`?
6. **Hiệu năng:** từ 1.000 lookup/s với 95% hit sang 20% hit (giả sử mỗi miss một DB read), tải DB thay đổi ra sao?
7. **Phiên bản hóa:** lợi ích và rủi ro của việc chuyển từ `productDetails:v7` sang `productDetails:v8` là gì?

**Đáp án gợi ý:**

1. Xóa một khóa chỉ làm mất một mục; xóa vùng tác động tới mọi mục thuộc vùng và có thể khiến nhiều yêu cầu cùng miss.
2. **Không.** Chỉ vùng `products` được chọn trong `CacheManager`/provider liên quan theo cấu hình.
3. Caffeine là cache trong tiến trình; cần kênh lan truyền hoặc hợp đồng phiên bản để các JVM khác tự vô hiệu hóa.
4. SCAN tìm khóa thuộc mẫu để xóa có chọn lọc nhưng không phải snapshot nguyên tử; FLUSHDB có phạm vi toàn database Redis hiện tại.
5. Do thao tác đọc nguồn và ghi cache diễn ra bất đồng bộ so với commit và clear; cần version/generation hoặc kiểm soát stale fill phù hợp.
6. Theo giả định, từ 50 DB read/s lên 800 DB read/s, tăng **16 lần**.
7. Version mới cho phép ngừng đọc mục cũ mà không quét xóa hàng loạt; đổi lại có chi phí lưu thế hệ cũ, lan truyền version và kiểm soát request đang chạy.

Khi thiết kế invalidation cho **DATA_CACHING**, hãy xác định chính xác **vùng logic nào phải không còn hợp lệ**, **những tiến trình/tầng cache nào có thể trả kết quả**, và **mốc nào hệ thống cam kết đã chuyển sang dữ liệu đúng**. Một lệnh xóa toàn vùng có thể đơn giản ở mức API, nhưng tính đúng đắn và hiệu năng sau lệnh phụ thuộc vào cách nạp lại, các thao tác đồng thời và phạm vi triển khai thực tế.
