# Vòng đời một mục cache: nạp, đọc, cập nhật, hết hạn và loại bỏ

> **Chương:** Định hướng  
> **Module:** DATA_CACHING

Cache giúp giảm độ trễ và số lượt truy cập nguồn dữ liệu (cơ sở dữ liệu, API hoặc dịch vụ tính toán), nhưng mỗi mục cache chỉ là một **bản sao có vòng đời**. Khi bản sao được tạo, sử dụng, thay đổi và xóa không đúng thời điểm, hệ thống có thể trả dữ liệu cũ, tiêu tốn bộ nhớ hoặc gây quá tải nguồn dữ liệu. Bài này đi theo vòng đời của **một mục cache** để lý giải cách chọn TTL, chính sách loại bỏ, invalidation và cách các cơ chế đó thể hiện trong Caffeine, Redis và Spring Cache.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả các trạng thái và sự kiện của một mục cache từ lần đọc đầu tiên đến khi không còn tồn tại.
- Phân biệt **cache miss, hết hạn (expiration), chủ động vô hiệu hóa (invalidation)** và **loại bỏ vì tài nguyên (eviction)**.
- Lựa chọn thời điểm nạp, ghi lại hoặc xóa mục cache dựa trên yêu cầu về độ mới và tính đúng đắn.
- Giải thích tác động của TTL, bộ nhớ giới hạn, truy cập đồng thời và triển khai nhiều instance.
- Dùng ví dụ Caffeine, Redis và Spring Cache để liên hệ vòng đời lý thuyết với hành vi vận hành thực tế.

## 2. Một mục cache chứa những gì?

Giả sử dịch vụ bán hàng đọc chi tiết sản phẩm có ID `42`. Bản ghi gốc nằm trong cơ sở dữ liệu, còn cache lưu bản sao nhằm trả kết quả nhanh hơn.

```text
Key:       product:42:detail
Value:     {"id":42,"name":"Bàn phím","price":125000,"version":8}
Ghi lúc:   10:00:00
TTL:       300 giây (tính từ lần ghi gần nhất)
Hết hạn:   10:05:00
```

**Key** quyết định mục nào đang được truy cập; **value** là dữ liệu được tái sử dụng; **TTL** hoặc quy tắc hết hạn xác định thời gian mục được phép tồn tại theo chính sách độ mới; **kích thước/trọng số** và tần suất truy cập có thể ảnh hưởng đến việc loại bỏ khi thiếu bộ nhớ. `version` trong ví dụ là thông tin do ứng dụng tự định nghĩa để nhận biết phiên bản dữ liệu, không phải trường bắt buộc của mọi hệ thống cache.

Một key tốt phải phản ánh đủ các yếu tố làm thay đổi kết quả. Nếu nội dung phụ thuộc ngôn ngữ, tenant hoặc bộ lọc, key cần bao gồm chúng, chẳng hạn `tenant:acme:product:42:locale:vi`. Hai yêu cầu có kết quả khác nhau mà dùng chung key có thể gây trả nhầm dữ liệu dù TTL hoàn toàn đúng.

## 3. Bản đồ vòng đời

```mermaid
stateDiagram-v2
    [*] --> KhongCo: Chưa từng nạp
    KhongCo --> DangNap: Read / cache miss
    DangNap --> ConHieuLuc: Nguồn trả dữ liệu; ghi cache
    DangNap --> KhongCo: Lỗi / không lưu
    ConHieuLuc --> ConHieuLuc: Read / cache hit
    ConHieuLuc --> ConHieuLuc: Ghi đè / làm mới TTL
    ConHieuLuc --> HetHan: Đạt điều kiện expiration
    ConHieuLuc --> KhongCo: Invalidation / eviction
    HetHan --> DangNap: Read tiếp theo / miss
    HetHan --> KhongCo: Xóa vật lý
    KhongCo --> DangNap: Read tiếp theo
```

Sơ đồ thể hiện **trạng thái logic**, không khẳng định cache luôn xóa vật lý một mục ngay lúc TTL kết thúc. Một mục có thể đã hết hạn và không còn được trả về, nhưng bộ nhớ của nó chỉ được thu hồi khi có thao tác truy cập hoặc lượt dọn dẹp sau đó.

| Giai đoạn hoặc sự kiện | Điều gì xảy ra? | Hệ quả với lần đọc tiếp theo |
| --- | --- | --- |
| **Nạp (load)** | Key chưa có giá trị dùng được; lấy dữ liệu từ nguồn và đặt vào cache. | Trở thành hit nếu nạp thành công và mục còn hợp lệ. |
| **Đọc (read)** | Tra key; nếu mục còn hiệu lực thì dùng bản sao. | Hit không nhất thiết làm tăng TTL. |
| **Cập nhật (update/refresh)** | Thay giá trị cache hoặc nạp lại sau khi nguồn thay đổi. | Có thể bắt đầu một chu kỳ TTL mới tùy chính sách. |
| **Hết hạn (expiration)** | Mục vượt giới hạn thời gian được phép sử dụng. | Bị xem là miss, dù chưa thu hồi bộ nhớ ngay. |
| **Vô hiệu hóa (invalidation)** | Ứng dụng chủ động xóa/đánh dấu không hợp lệ khi biết dữ liệu đổi. | Lần đọc sau phải nạp lại. |
| **Loại bỏ (eviction)** | Cache nhường dung lượng cho mục khác theo chính sách tài nguyên. | Lần đọc sau là miss, kể cả khi TTL chưa hết. |

Điểm mấu chốt: **cache hit chỉ cho biết cache có thể trả giá trị theo chính sách của nó; không tự chứng minh giá trị giống nguồn dữ liệu tại thời điểm đó**.

## 4. Giai đoạn 1 — Nạp dữ liệu khi cache miss

Với kiểu **cache-aside** thường gặp, ứng dụng tự điều phối quá trình đọc:

1. Tạo key cho yêu cầu, ví dụ `product:42:detail`.
2. Đọc cache. Nếu có mục hợp lệ (**hit**), trả giá trị ngay.
3. Nếu không có (**miss**), đọc nguồn dữ liệu đáng tin cậy.
4. Khi đọc thành công, ghi giá trị vào cache cùng chính sách TTL/kích thước.
5. Trả dữ liệu cho người gọi; lần sau có thể dùng bản sao trong cache.

```text
GET /products/42
   |
   v
Cache GET product:42:detail
   | hit                 | miss
   v                     v
Trả dữ liệu         Đọc database
                         |
                         v
                    Cache SET + TTL
                         |
                         v
                    Trả dữ liệu
```

Một số thư viện hoặc framework cung cấp **read-through/loading cache**: mã gọi cache, còn cache tự kích hoạt hàm nạp khi miss. Dù ai điều phối, chi phí của miss vẫn gồm đọc nguồn và (nếu có) ghi cache. Nếu nguồn lỗi, cần chọn rõ cách xử lý: trả lỗi, trả dữ liệu dự phòng hoặc cho phép dùng bản cũ trong thời gian giới hạn. **Dùng dữ liệu đã hết hạn không phải hành vi mặc định của mọi cache**, và chỉ phù hợp khi nghiệp vụ cho phép.

Không phải mọi kết quả đều nên được lưu. Ví dụ, một lỗi mạng tạm thời thường không nên được cache như câu trả lời vĩnh viễn. Nếu muốn cache kết quả “không tìm thấy” (*negative caching*) để hạn chế truy cập lặp lại, cần quy định TTL ngắn và bảo đảm không biến tình trạng lỗi tạm thời thành dữ liệu sai.

### Khi nhiều yêu cầu cùng miss

Giả sử một key phổ biến vừa hết hạn, 500 request đồng thời đều không thấy giá trị hợp lệ. Nếu cả 500 cùng đọc database, cache đã tạo ra **cache stampede**: tải tăng đột biến đúng vào thời điểm cần bảo vệ nguồn.

Một số cách giảm rủi ro, tùy yêu cầu hệ thống:

- **Gộp lần nạp theo key (single-flight)**: một yêu cầu nạp dữ liệu, các yêu cầu khác chờ và dùng cùng kết quả. Khóa trong tiến trình chỉ bảo vệ một instance.
- **Làm mới trước hoặc cho phép stale có giới hạn**: chỉ áp dụng nếu độ mới cho phép; phải tách rõ thời điểm hết hạn phục vụ và thời điểm hết hạn hoàn toàn.
- **Phân tán TTL (jitter)**: tránh hàng loạt key hết hạn cùng một giây.
- **Giới hạn đồng thời và bảo vệ nguồn**: đặt timeout, hạn mức truy vấn và chiến lược khi nguồn quá tải.

Trong hệ thống nhiều instance, một khóa cục bộ không đủ để chống stampede giữa các máy. Cần cơ chế phối hợp chia sẻ hoặc chấp nhận một mức trùng lặp có kiểm soát. Nếu dùng khóa Redis, phải có thời hạn và cơ chế chỉ chủ sở hữu mới được giải phóng khóa; không nên xóa khóa vô điều kiện khi một lần nạp đã kéo dài quá hạn.

## 5. Giai đoạn 2 — Đọc khi mục còn hiệu lực

Một lần đọc **hit** giúp giảm độ trễ và tránh gọi nguồn. Tuy nhiên, đọc có tác động đến thời gian sống hay không phụ thuộc chính sách:

| Chính sách | Mốc tính hết hạn | Nếu chỉ đọc liên tục thì sao? | Ví dụ |
| --- | --- | --- | --- |
| **TTL sau ghi** (`expireAfterWrite`) | Sau lần tạo hoặc cập nhật giá trị gần nhất. | Không tự gia hạn thời hạn. | Caffeine `expireAfterWrite(5 phút)`. |
| **TTL sau truy cập** (`expireAfterAccess`) | Sau lần đọc/ghi gần nhất. | Truy cập hợp lệ có thể gia hạn thời gian sống. | Caffeine `expireAfterAccess(5 phút)`. |
| **TTL gắn với key trong Redis** | Đếm ngược từ lệnh đặt/gia hạn TTL. | `GET` thông thường **không** gia hạn TTL. | `SET ... EX 300`; cần `EXPIRE` hoặc `GETEX` nếu muốn gia hạn. |

Chẳng hạn mục được ghi lúc 10:00 với TTL sau ghi là 5 phút. Dù được đọc ở 10:04:59, nó vẫn hết hạn lúc khoảng 10:05. Ngược lại, với chính sách hết hạn sau truy cập, lần đọc lúc 10:04:59 có thể đẩy mốc hết hạn đến gần 10:09:59.

**Chọn chính sách theo ý nghĩa dữ liệu**: dữ liệu cần được kiểm tra lại định kỳ thường hợp với hết hạn sau ghi; dữ liệu có thể giữ lâu chừng nào còn được sử dụng có thể hợp với hết hạn sau truy cập. Trong cả hai trường hợp, TTL là giới hạn do cache áp dụng chứ không bảo đảm nguồn dữ liệu chưa thay đổi trước hạn.

## 6. Giai đoạn 3 — Cập nhật khi dữ liệu nguồn thay đổi

Giả sử giá sản phẩm `42` trong database đổi từ `125000` thành `119000` lúc 10:02, khi cache vẫn chứa bản cũ. Nếu không có cơ chế đồng bộ, một request 10:03 có thể nhận giá cũ cho đến khi TTL hết hoặc mục bị xóa. Đây là vấn đề **độ mới (freshness)** và **tính nhất quán (consistency)**, không phải lỗi cache miss.

Ba lựa chọn phổ biến là:

| Cách xử lý | Luồng cập nhật | Ưu điểm | Điều cần kiểm soát |
| --- | --- | --- | --- |
| **Invalidate sau ghi nguồn** | Ghi database thành công, sau đó xóa key liên quan. | Đơn giản; lần đọc tiếp theo tự nạp giá trị mới. | Thứ tự commit và xóa cache; cạnh tranh với lần nạp đang chạy. |
| **Write-through / cập nhật đồng thời** | Ghi nguồn và cập nhật cache theo cơ chế điều phối. | Có thể giữ cache sẵn sàng cho lần đọc tiếp. | Hai nơi lưu không tự động thành một giao dịch nguyên tử; cần cách xử lý khi ghi một bên lỗi. |
| **Write-behind / write-back** | Ghi cache trước rồi đẩy thay đổi xuống nguồn sau. | Có thể giảm độ trễ ghi. | Rủi ro mất ghi, đảo thứ tự và khó khôi phục; chỉ dùng khi đã thiết kế tính bền vững phù hợp. |

Trong ứng dụng CRUD thông thường, **ghi database thành công rồi invalidate các key bị ảnh hưởng** là điểm khởi đầu dễ kiểm soát. “Các key bị ảnh hưởng” có thể nhiều hơn key chi tiết: cập nhật giá sản phẩm cũng có thể làm sai danh sách sản phẩm theo mức giá hoặc dữ liệu thống kê được cache.

Đặc biệt chú ý giao dịch: nếu xóa cache **trước khi database commit**, một request khác có thể miss, đọc phiên bản cũ từ database và nạp lại cache. Cần phối hợp invalidation với thời điểm commit thành công (ví dụ cơ chế sau commit); chỉ gắn annotation xóa cache chưa mặc nhiên đảm bảo thứ tự này trong mọi cấu hình transaction.

### Cuộc đua nạp dữ liệu cũ

```text
T1: Request A miss -> bắt đầu đọc bản v8 từ database (chậm)
T2: Request B cập nhật database thành v9 -> invalidate key
T3: Request A hoàn tất và ghi bản v8 vào cache
T4: Request C hit bản v8, dù database đã ở v9
```

Đây là **race condition giữa load và invalidation**. TTL ngắn có thể giảm thời gian tồn tại của dữ liệu cũ nhưng không chặn được cuộc đua. Hệ thống cần nhất quán cao có thể dùng phiên bản dữ liệu, so sánh trước khi thay thế, cơ chế serialize thao tác theo key, hoặc thiết kế thứ tự sự kiện cập nhật. Lựa chọn cụ thể phụ thuộc nơi lưu nguồn và các bảo đảm giao dịch thực tế.

## 7. Giai đoạn 4 — Hết hạn (expiration)

**Expiration** xảy ra khi mục vi phạm điều kiện thời gian. Một mục đã hết hạn thường không còn đủ điều kiện trả về như hit. Tuy nhiên, đừng đồng nhất hai việc:

- **Hết hạn logic:** cache coi mục là không hợp lệ khi tra cứu.
- **Thu hồi vật lý:** bộ nhớ được giải phóng khi cơ chế dọn dẹp hoặc hoạt động cache xử lý mục đó.

Redis có cơ chế kiểm tra khi truy cập và dọn dẹp key hết hạn ở nền; Caffeine cũng có các hoạt động bảo trì gắn với thao tác cache và có thể được hỗ trợ bằng lịch bảo trì. Vì thế không nên dùng “đã qua TTL” như bằng chứng rằng bộ nhớ đã giảm đúng tại mili giây đó.

TTL quá **dài** làm giảm miss nhưng kéo dài thời gian có thể dùng dữ liệu cũ nếu thiếu invalidation. TTL quá **ngắn** tăng số lần đọc nguồn, chi phí serialize/network và nguy cơ stampede. Một cách bắt đầu chọn TTL là xét **độ cũ tối đa nghiệp vụ chấp nhận**, tần suất thay đổi, chi phí nạp và khả năng có sự kiện invalidation; sau đó đo đạc và điều chỉnh.

Nếu nghiệp vụ yêu cầu chính xác tức thời, chẳng hạn xác nhận số lượng tồn kho ngay trước khi trừ kho, một bản cache có TTL ngắn **không thay thế** được thao tác kiểm tra/ghi có kiểm soát đồng thời tại nguồn dữ liệu có thẩm quyền.

## 8. Giai đoạn 5 — Loại bỏ (eviction) và vô hiệu hóa (invalidation)

Hai sự kiện có thể khiến mục biến mất **trước khi TTL hết**, nhưng nguyên nhân khác nhau:

**Eviction** do áp lực tài nguyên: cache đạt giới hạn số mục, trọng số hoặc bộ nhớ; chính sách sẽ chọn mục bị nhường chỗ. Ví dụ Caffeine có `maximumSize`, còn Redis có `maxmemory` cùng `maxmemory-policy`. Redis hỗ trợ các chính sách như `allkeys-lru`, `allkeys-lfu`, `volatile-ttl` hoặc `noeviction`; hành vi phụ thuộc chính sách cấu hình. Không nên mặc định cache nào cũng loại bỏ chính xác mục được đọc ít gần đây nhất.

**Invalidation** do nghiệp vụ chủ động yêu cầu: người dùng thay giá, một sự kiện cập nhật đến, hoặc quản trị viên yêu cầu xóa key. Mục có thể còn nhiều thời gian TTL nhưng vẫn phải bị loại khỏi kết quả đọc vì giá trị không còn đáng tin cậy.

| Tình huống | Cơ chế chính | Cần làm khi lần đọc tiếp theo miss |
| --- | --- | --- |
| TTL 5 phút đã hết | Expiration | Nạp lại theo chính sách. |
| Cache đầy và phải nhường bộ nhớ | Eviction | Nạp lại; cân nhắc điều chỉnh capacity nếu miss quá nhiều. |
| Giá sản phẩm thay đổi | Invalidation | Đọc phiên bản mới từ nguồn. |
| Người quản trị xóa key thủ công | Invalidation | Nạp lại hoặc trả lỗi nếu nguồn đang không sẵn sàng. |

**Thiếu TTL không có nghĩa key luôn tồn tại**: nó vẫn có thể bị xóa bởi ứng dụng hoặc eviction (tùy chính sách). Ngược lại, **có TTL không có nghĩa eviction sẽ không xảy ra trước hạn**.

## 9. Ví dụ triển khai: Caffeine, Redis và Spring Cache

### 9.1. Caffeine: cache trong bộ nhớ của một instance

Ví dụ Java sau minh họa nạp, đọc và giới hạn vòng đời. Ở đây `loadProductFromDatabase` là hàm ứng dụng truy vấn nguồn dữ liệu, còn `ProductDto` là kiểu DTO do dự án định nghĩa.

```java
Cache<Long, ProductDto> productCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

// Nếu có mục hợp lệ: hit. Nếu không: gọi hàm nạp.
ProductDto detail = productCache.get(42L, this::loadProductFromDatabase);

// Khi sản phẩm thay đổi, chủ động loại key cũ.
productCache.invalidate(42L);

// Có thể quan sát thống kê cache như hit/miss/eviction.
System.out.println(productCache.stats());
```

`expireAfterWrite` và `maximumSize` là **hai cơ chế độc lập**: mục có thể hết TTL dù còn nhiều bộ nhớ, hoặc bị loại bỏ khi cache cần chỗ dù TTL chưa hết. Caffeine tối ưu chính sách lưu giữ theo tần suất và tính gần đây của truy cập; `maximumSize` không đồng nghĩa chính sách LRU thuần túy. Trong ứng dụng nhiều instance, cache Caffeine của từng tiến trình là **riêng biệt**; việc gọi `invalidate` ở một instance không tự động xóa key ở các instance khác.

### 9.2. Redis: cache dùng chung qua mạng

Các lệnh sau có thể chạy riêng lẻ trong Redis CLI để quan sát vòng đời của một key:

```redis
SET product:42:detail '{"id":42,"price":125000,"version":8}' EX 300
GET product:42:detail
TTL product:42:detail

# Khi database đã cập nhật: chủ động xóa bản sao cũ.
DEL product:42:detail

# Lần nạp sau, ghi phiên bản mới với TTL mới.
SET product:42:detail '{"id":42,"price":119000,"version":9}' EX 300
```

Lệnh `SET ... EX 300` đặt **giá trị và thời hạn** trong một thao tác; `GET` không gia hạn TTL; `TTL` trả số giây còn lại, `-1` nếu key tồn tại nhưng không có hạn, và `-2` nếu key không tồn tại. `DEL` xóa có chủ đích. Nếu thật sự cần TTL gia hạn theo mỗi lần đọc, ứng dụng phải dùng lệnh thích hợp như `GETEX ... EX ...` hoặc điều phối việc đặt TTL, đồng thời chấp nhận thay đổi ngữ nghĩa độ mới.

Redis có thể được chia sẻ bởi nhiều instance, giúp các node đọc cùng một key và cùng nhận lần invalidation qua `DEL`. Đổi lại có độ trễ mạng, chi phí tuần tự hóa, yêu cầu giới hạn bộ nhớ, xử lý lỗi Redis và thiết kế phân tách key giữa các môi trường/tenant. Eviction phụ thuộc cấu hình máy chủ, không phải tự động do mỗi lệnh `SET EX` kích hoạt ngay tại mốc TTL.

### 9.3. Spring Cache: gắn vòng đời với phương thức nghiệp vụ

Spring Cache là **lớp trừu tượng**; `@Cacheable`, `@CachePut`, `@CacheEvict` diễn đạt ý định, còn hành vi lưu trữ, TTL và eviction phụ thuộc `CacheManager` cùng nhà cung cấp như Caffeine hoặc Redis.

```java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto getProduct(Long id) {
        return repository.findDetail(id);
    }

    @CacheEvict(cacheNames = "productDetails", key = "#p0")
    public void updatePrice(Long id, BigDecimal newPrice) {
        repository.updatePrice(id, newPrice);
    }
}
```

Ở lần gọi `getProduct(42L)` đầu tiên, Spring tra cache rồi chạy phương thức nếu miss. Các lần sau có thể hit. `updatePrice(42L, ...)` làm key tương ứng bị evict sau khi phương thức kết thúc thành công theo hành vi mặc định của `@CacheEvict`. Nếu có transaction ở tầng dữ liệu, cần thiết kế để invalidation diễn ra đúng sau khi **commit thành công**. `@CachePut` là lựa chọn khi muốn luôn thực thi phương thức rồi ghi kết quả mới vào cache; nó không có nghĩa Spring tự cập nhật database.

Với cơ chế proxy mặc định của Spring, lời gọi một phương thức cache từ **chính đối tượng đó** có thể đi vòng qua proxy, khiến annotation không có tác dụng. Ngoài ra, giới hạn `maximumSize` và TTL trong cấu hình trên áp dụng cho cache Caffeine cục bộ, không phải một cơ chế đồng bộ giữa nhiều service instance.

## 10. Đi theo một key trong thực tế

Giả sử TTL sau ghi là 5 phút, mỗi lần đọc nguồn mất 40 ms, cache hit mất khoảng 2 ms. Cơ sở dữ liệu là nguồn có thẩm quyền và ứng dụng invalidate khi cập nhật giá.

| Mốc | Sự kiện | Trạng thái và hành vi |
| --- | --- | --- |
| 10:00:00 | Request A đọc `product:42:detail`. | Miss → nạp giá `125000`, TTL đến khoảng 10:05:00. |
| 10:01:00 | Request B đọc cùng key. | Hit → trả `125000`; TTL sau ghi **không** được gia hạn. |
| 10:02:00 | Giá trong database đổi thành `119000` và giao dịch commit. | Cơ chế invalidation xóa key cũ sau commit. |
| 10:02:01 | Request C đọc cùng key. | Miss → nạp `119000`; TTL mới đến khoảng 10:07:01. |
| 10:03:00 | Cache thiếu dung lượng, key bị eviction. | Mục biến mất dù chưa hết TTL. |
| 10:03:01 | Request D đọc cùng key. | Miss → lại nạp `119000`, đặt TTL mới. |
| 10:08:02 | Không có ghi hay nạp mới kể từ 10:03:01. | Mục đã hết hạn logic; lần đọc tiếp theo phải miss hoặc nạp lại. |

Tình huống này minh họa rằng **cả invalidation, eviction và expiration đều kết thúc khả năng tái sử dụng một bản sao**, nhưng mỗi cơ chế có mục đích và dấu hiệu vận hành khác nhau. Trong thực tế, số mili giây ở trên là giả định để minh họa, không phải cam kết hiệu năng của Redis hay Caffeine.

## 11. Quan sát, chẩn đoán và thiết kế chính sách

Khi vận hành, đừng chỉ nhìn **hit rate**. Hãy theo dõi tỷ lệ hit/miss, nguyên nhân miss nếu có thể, số eviction, thời gian nạp nguồn, mức sử dụng bộ nhớ, tỷ lệ lỗi, độ trễ p95/p99 và độ cũ dữ liệu được trả. Với cache phân tán, cần thêm độ trễ mạng, kết nối, timeout và mức dùng bộ nhớ trên Redis.

Ví dụ: dịch vụ nhận 10.000 lượt đọc/phút, 80% hit thì về mặt lý thuyết còn khoảng **2.000 lượt miss/phút** phải đi qua luồng nạp, trước khi tính việc gộp tải hoặc ngoại lệ. Tăng hit rate có thể giảm tải nguồn nhưng không nên đánh đổi bằng việc trả dữ liệu quá cũ cho tác vụ cần đúng tức thời.

Khi chọn chính sách cho một nhóm key, hãy trả lời tuần tự:

1. **Nguồn sự thật ở đâu?** Dữ liệu nào có thể được phục vụ từ bản sao, dữ liệu nào phải xác nhận tại nguồn?
2. **Độ cũ tối đa chấp nhận là bao nhiêu?** TTL sau ghi, sau truy cập hoặc refresh có phù hợp không?
3. **Ai biết dữ liệu đã đổi?** Có thể invalidate key sau commit hay phải chờ TTL?
4. **Nếu mọi request cùng miss thì sao?** Có cần gộp lần nạp, giới hạn đồng thời hoặc phân tán TTL?
5. **Nếu bộ nhớ đầy thì sao?** Eviction làm tăng miss và có làm quá tải nguồn không?
6. **Có nhiều instance không?** Cần cache dùng chung, phát sự kiện invalidation hay chấp nhận bản sao độc lập?
7. **Làm sao chứng minh chính sách hiệu quả?** So sánh độ trễ, tải nguồn, độ mới và tài nguyên trước/sau khi bật cache.

## 12. Tự kiểm tra

1. Một key có TTL 300 giây được đọc mỗi giây nhưng cấu hình `expireAfterWrite`. Khi nào nó hết hạn nếu không có thao tác ghi mới?
2. Tại sao xóa key trong cache **trước** khi transaction cập nhật database commit có thể làm xuất hiện lại dữ liệu cũ?
3. Điều gì khác nhau giữa “TTL đã hết” và “key bị eviction vì đầy bộ nhớ”?
4. Vì sao `@CacheEvict` trên một instance dùng Caffeine không xóa được cùng key ở instance khác?
5. Nếu 1.000 yêu cầu cùng truy cập một key vừa hết hạn, bạn sẽ bảo vệ database bằng những cách nào?

**Gợi ý đối chiếu:** (1) Khoảng 300 giây kể từ lần ghi cuối, đọc không kéo dài TTL; (2) request khác có thể nạp bản chưa commit; (3) một bên do thời gian, một bên do tài nguyên; (4) mỗi instance có bộ nhớ cục bộ; (5) gộp lần nạp theo key, làm mới có kiểm soát, jitter TTL và giới hạn truy cập nguồn.

## Kết luận

Thiết kế cache là thiết kế **vòng đời của bản sao**: nạp khi thiếu, đọc khi còn hợp lệ, cập nhật hoặc invalidate khi nguồn đổi, hết hạn theo chính sách độ mới và loại bỏ khi cần giải phóng tài nguyên. Nắm rõ sự khác nhau giữa các sự kiện đó giúp chọn đúng cache key, TTL, chính sách eviction và cơ chế invalidation, đồng thời tránh cache stampede, dữ liệu cũ và tải nguồn tăng bất ngờ. Caffeine, Redis và Spring Cache cung cấp các công cụ thực hiện vòng đời; chính ứng dụng vẫn phải xác định điều gì là **đúng** và **đủ mới** cho từng nghiệp vụ.
