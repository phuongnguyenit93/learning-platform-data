# So sánh cache kết quả tính toán với cache dữ liệu truy xuất

> **Chương:** Phạm vi dữ liệu  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Chọn đúng đối tượng để cache nhằm giảm độ trễ và tải nguồn, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache dữ liệu truy xuất** (data/retrieval cache) và **cache kết quả tính toán** (computed-result cache), bao gồm trường hợp một kết quả có cả hai đặc tính.
2. Phân tích nguồn chi phí của một lời gọi: I/O từ database/API hay CPU và các phép xử lý.
3. Xác định cache key, phụ thuộc dữ liệu, yêu cầu độ mới và thời điểm invalidation cho từng cách cache.
4. Ước lượng lợi ích, dung lượng, tỷ lệ trúng cache và rủi ro cache stampede trước khi chọn Caffeine, Redis hoặc Spring Cache.
5. Chọn phạm vi cache cho một quy trình nghiệp vụ hỗn hợp thay vì cache cả response theo thói quen.

## 1. Hai kiểu cache lưu lại điều gì?

**Cache dữ liệu truy xuất** lưu dữ liệu hoặc kết quả đọc từ một nguồn khác để lần sau không phải truy cập lại nguồn đó. Nguồn thường là database, dịch vụ nội bộ, API bên thứ ba hoặc kho đối tượng. Ví dụ:

- Hồ sơ sản phẩm đọc từ database theo `tenantId` và `productId`.
- Danh mục hiển thị theo `locale`.
- Cấu hình tuyến giao hàng lấy từ một dịch vụ cấu hình.

**Cache kết quả tính toán** lưu đầu ra của một phép tính có thể lặp lại khi bộ đầu vào tương đương. Mục tiêu chính là tránh thực hiện lại công việc xử lý. Ví dụ:

- Kết quả mô phỏng chi phí cho cùng số lượng, vùng vận chuyển và phiên bản quy tắc.
- Kết quả đánh giá rủi ro bằng cùng mô hình trên cùng đầu vào.
- Bản biểu diễn được sinh từ cùng nội dung tài liệu và cùng phiên bản template.

Hai kiểu không khác nhau ở sản phẩm lưu trữ: cả hai đều có thể dùng Caffeine, Redis hoặc lớp trừu tượng Spring Cache. Khác biệt cốt lõi là **cái gì tạo ra giá trị và điều kiện nào khiến kết quả cũ không còn hợp lệ**.

```mermaid
flowchart LR
    A["Yêu cầu theo khóa"] --> B{"Có cache hit?"}
    B -- "Có" --> C["Trả giá trị đã lưu"]
    B -- "Không: dữ liệu truy xuất" --> D["Đọc DB / API nguồn"]
    B -- "Không: kết quả tính toán" --> E["Chạy thuật toán / xử lý"]
    D --> F["Ghi vào cache"]
    E --> F
    F --> G["Trả kết quả"]
```

Trong thực tế, một phép tính có thể đọc database, còn một truy vấn SQL có thể thực hiện join, aggregation và sắp xếp phức tạp. Vì vậy đây là **hai góc nhìn vào chi phí và phụ thuộc**, không phải hai loại loại trừ nhau tuyệt đối.

## 2. Bảng so sánh theo quyết định thiết kế

| Tiêu chí | Cache dữ liệu truy xuất | Cache kết quả tính toán |
| --- | --- | --- |
| Đối tượng được lưu | Bản ghi, danh sách, projection hoặc response lấy từ nguồn | Đầu ra thuật toán, kết quả chuyển đổi, mô phỏng hoặc tổng hợp |
| Công việc tránh được khi hit | Truy vấn DB, đọc disk, gọi API, giải tuần tự dữ liệu | CPU, phép tính nặng, xử lý quy tắc, rendering hoặc pipeline chuyển đổi |
| Nguồn xác định tính đúng đắn | Trạng thái hiện tại của dữ liệu nguồn và quyền truy cập | Đầu vào, phiên bản thuật toán và mọi dữ liệu phụ thuộc của phép tính |
| Cache key thường gặp | `tenant + entityId + locale + filter` | Đầu vào chuẩn hóa + tenant + phiên bản thuật toán/dataset |
| Nguyên nhân mất hiệu lực | Thêm/sửa/xóa dữ liệu, đổi quyền, đổi projection | Đầu vào thay đổi, đổi thuật toán/quy tắc, đổi dữ liệu nền |
| Chiến lược độ mới | TTL, invalidate theo cập nhật, version/key namespace | Input-key ổn định cho phép tính thuần; version hóa đầu vào/quy tắc và invalidate khi có phụ thuộc |
| Rủi ro khi miss hàng loạt | Tăng tải DB/API, cạn connection pool hoặc bị rate limit | CPU spike, queue dài, timeout; nếu có truy xuất phụ thuộc còn gây tăng tải DB |
| Thước đo lợi ích | Source requests, DB CPU/I/O, latency, hit rate | CPU time, số lần chạy thuật toán, throughput, latency, hit rate |
| Dung lượng cần xét | Số key, payload, metadata và bản sao cache | Số tổ hợp đầu vào, kích thước output và thời gian có khả năng tái sử dụng |
| Trường hợp không nên cache | Dữ liệu cần nhất quán mạnh mà không có cách bảo đảm; kết quả gắn quyền không được phân vùng | Đầu vào luôn khác, kết quả phụ thuộc thời gian/ngẫu nhiên không được mô hình hóa, đầu ra khó tái sử dụng |

Không có định luật “cache tính toán luôn tốt hơn” hay “cache dữ liệu luôn phải dùng TTL ngắn”. Kết luận phụ thuộc lượng công việc tránh được, tỷ lệ tái sử dụng và mức độ đúng đắn bắt buộc của bài toán cụ thể.

## 3. Ví dụ A: cache dữ liệu truy xuất

Xét API:

```http
GET /tenants/t-42/catalog/categories?locale=vi-VN
```

Ứng dụng cần đọc danh mục từ database, chuyển thành DTO rồi trả về. Nhiều người dùng của cùng tenant và locale có thể nhận cùng danh sách; danh mục thay đổi vài lần mỗi ngày.

Luồng khi **cache miss**:

1. Tạo khóa từ tenant, locale và những tham số thực sự ảnh hưởng kết quả.
2. Đọc nguồn dữ liệu.
3. Trả về DTO và lưu bản kết quả đủ điều kiện vào cache.
4. Lần đọc sau có khóa tương đương có thể lấy ngay từ cache.

Khóa logic minh họa:

```text
catalog:categories:{tenantId}:{locale}
```

**Điểm quyết định:** danh mục thuộc tenant nào, được hiển thị theo ngôn ngữ nào, có phân quyền xem danh mục ẩn hay không? Một khóa chỉ gồm `locale` có thể gây trả dữ liệu sai tenant. Mọi request vẫn phải được kiểm tra quyền; cache không thay thế authorization.

### Phụ thuộc và invalidation

Response có thể phụ thuộc cả bảng `category` lẫn bảng `category_translation`. Nếu cập nhật tên danh mục qua một job import, cùng kết quả phải được coi là thay đổi dù API đọc không sửa trực tiếp bảng nào.

Ví dụ hợp đồng độ mới:

> Sau khi thay đổi danh mục commit thành công, các request mới phải nhận bản mới trong tối đa 30 giây.

Nếu hệ thống có thể quan sát đầy đủ đường ghi, có thể invalidate các khóa danh sách bị ảnh hưởng sau commit. Nếu chỉ dùng TTL, phải xác minh TTL và mọi tính năng stale/refresh ở các tầng cache thực sự thỏa hạn 30 giây. Nếu không bảo đảm được, không nên mô tả cache là đáp ứng yêu cầu này.

**Khi có lỗi:** một cache miss vẫn có thể phải truy cập DB hoặc API nguồn; cần dự trù áp lực vào nguồn khi nhiều khóa hết hạn cùng lúc.

## 4. Ví dụ B: cache kết quả tính toán

Xét chức năng ước tính phí giao hàng từ số kiện, vùng giao hàng và một bộ quy tắc được phát hành theo phiên bản:

```text
Input:
  tenantId = t-42
  packages = 12
  destinationZone = zone-3
  rulesVersion = shipping-v17

Output:
  estimatedFee = 245000 VND
```

Giả sử thuật toán thực hiện nhiều bước tính toán, và bộ quy tắc `shipping-v17` là một snapshot **bất biến**. Nếu cùng đầu vào được yêu cầu lại, ứng dụng có thể tái sử dụng kết quả mà không chạy lại thuật toán.

Khóa logic minh họa:

```text
shipping-estimate:{tenantId}:{packages}:{destinationZone}:{rulesVersion}
```

Ở đây dữ liệu cũ không nhất thiết “cũ theo thời gian”. Kết quả từ `shipping-v17` vẫn đúng cho **phiên bản v17** nếu thuật toán và tất cả dữ liệu phụ thuộc giữ nguyên. Khi hệ thống chuyển sang `shipping-v18`, request dùng phiên bản mới tạo khóa khác. Các entry v17 có thể chờ TTL/eviction để giải phóng dung lượng.

**Điểm quyết định:** nếu phép tính âm thầm đọc mức giá hiện tại, thời gian hiện tại, dữ liệu người dùng, tỷ giá hoặc số ngẫu nhiên, đầu vào mô tả ở trên **chưa đủ** để bảo đảm tính lặp lại. Cần:

- Đưa yếu tố phụ thuộc vào key dưới dạng giá trị/phiên bản thích hợp;
- Hoặc đọc một snapshot cố định có version và tính trên snapshot đó;
- Hoặc dùng cơ chế invalidation khi dữ liệu nền thay đổi;
- Hoặc không cache nếu không thể đáp ứng hợp đồng đúng đắn.

Không được mặc định rằng kết quả của mọi hàm Java đều “thuần” chỉ vì tên hàm là `calculate()`.

### Đầu vào chuẩn hóa

Hai yêu cầu có thể tương đương về nghĩa nhưng khác biểu diễn: bộ lọc có thứ tự khác nhau, khoảng trắng, đơn vị đo, múi giờ hoặc định dạng chữ hoa/thường. Trước khi cache:

1. Xác định tiêu chí **tương đương về nghiệp vụ** của hai bộ đầu vào.
2. Chuẩn hóa theo đúng tiêu chí đó.
3. Tạo key ổn định, bao gồm version, tenant và thông tin quyền nếu cần.
4. Giữ kết quả bất biến hoặc sao chép khi trả ra, tránh người gọi sửa nhầm đối tượng trong cache.

Nếu key là hash của đầu vào lớn, cần băm một biểu diễn canonical bằng thuật toán phù hợp và cân nhắc xác suất va chạm, rò rỉ dữ liệu qua key và khả năng tái lập giữa các phiên bản ứng dụng.

## 5. Cùng một API có thể cần cả hai cách cache

Một API hiển thị trang sản phẩm có thể gồm:

- **Mô tả và ảnh sản phẩm:** truy xuất từ kho dữ liệu; ít thay đổi.
- **Ước tính phí giao hàng:** tính toán từ quy tắc phiên bản hóa.
- **Tồn kho khi xác nhận đơn hàng:** phải dựa vào dữ liệu có thẩm quyền tại thời điểm quyết định.
- **Giá hiển thị:** tùy chính sách giá, đòi hỏi invalidation hoặc lấy bản giá hiện hành.

```mermaid
flowchart TD
    A["GET trang sản phẩm"] --> B["Đọc mô tả / metadata"]
    A --> C["Tính phí giao hàng"]
    A --> D["Đọc giá và trạng thái tồn"]
    B --> E["Cache dữ liệu truy xuất<br/>theo tenant + productId + locale"]
    C --> F["Cache kết quả tính toán<br/>theo đầu vào + rulesVersion"]
    D --> G["Kiểm soát độ mới theo nghiệp vụ"]
    E --> H["Ghép response"]
    F --> H
    G --> H
```

Phân chia này giúp mỗi phần có key, TTL và quy tắc cập nhật riêng. Cache nguyên response sẽ dễ thực hiện hơn lúc đầu nhưng khiến phần thay đổi nhanh buộc toàn response hết hạn sớm, hoặc khiến phần nhạy cảm bị giữ lâu hơn mức cho phép.

**Lưu ý:** nếu người dùng tiến hành đặt hàng, số tồn kho/giá được dùng để quyết định phải được xác nhận bằng cơ chế nhất quán thích hợp tại nguồn có thẩm quyền. Một giá trị cache dùng để hiển thị không tự động đủ cho quyết định ghi.

## 6. So sánh bằng mô hình chi phí và tỷ lệ trúng cache

Tỷ lệ hit thực tế phụ thuộc chuỗi request theo thời gian, tập key, TTL, eviction, phiên bản dữ liệu và đặc điểm truy cập. **Read/write ratio lớn không đồng nghĩa với hit rate lớn.**

Giả sử, với mỗi request:

- `T_source`: thời gian chạy nếu không có cache.
- `T_hit`: thời gian lấy kết quả khi cache hit.
- `T_miss`: thời gian miss, bao gồm lookup, công việc gốc và ghi cache.
- `h`: tỷ lệ hit quan sát được, từ 0 đến 1.

Thời gian trung bình xấp xỉ:

\[
E[T_{\text{cache}}] = h \times T_{\text{hit}} + (1-h) \times T_{\text{miss}}
\]

Cache giảm thời gian trung bình nếu `E[T_cache] < T_source`. Công thức đơn giản này không tính đầy đủ tranh chấp tài nguyên, đồng thời, mạng, các tầng cache và tail latency; phải kiểm chứng bằng tải thật. Đặc biệt, không dùng phép lấy trung bình này để suy trực tiếp p95 hoặc p99.

### Ví dụ số giả định

| Kịch bản | Không cache | Hit | Miss | Hit rate | Thời gian TB với cache |
| --- | ---: | ---: | ---: | ---: | ---: |
| Đọc danh mục từ DB | 30 ms | 2 ms | 33 ms | 80% | 8,2 ms |
| Tính mô phỏng nặng | 250 ms | 3 ms | 258 ms | 80% | 54 ms |

Cách tính:

- Truy xuất: `0,8 × 2 + 0,2 × 33 = 8,2 ms`.
- Tính toán: `0,8 × 3 + 0,2 × 258 = 54 ms`.

Hai ví dụ có cùng hit rate nhưng mức tiết kiệm tuyệt đối khác nhau. Với danh mục, giá trị thường là giảm số lần đọc DB và giảm I/O. Với mô phỏng, giá trị có thể là giải phóng CPU để tăng throughput. Các con số chỉ để minh họa, không phải benchmark của Caffeine, Redis hay Spring Cache.

Ở mức 10.000 request có 80% hit, số lần phải chạy công việc gốc về lý thuyết còn khoảng 2.000, *trước khi* tính refresh, cache warming, race giữa request, eviction và cơ chế fallback. Hãy đo số lần truy cập nguồn và thời gian CPU thực tế, không chỉ dựa vào hit rate.

## 7. Chọn cache key theo loại phụ thuộc

Chọn key sai có thể gây **wrong result** ngay cả khi cache luôn hit.

| Tình huống | Yếu tố key cần có | Điều dễ bỏ sót |
| --- | --- | --- |
| Đọc bản ghi sản phẩm | Tenant, product ID, phiên bản projection nếu định dạng thay đổi | Locale, phạm vi quyền xem |
| Danh sách danh mục | Tenant, locale, bộ lọc ảnh hưởng kết quả | Trạng thái ẩn/hiện, quyền truy cập |
| Tính mô phỏng | Đầu vào chuẩn hóa, tenant, phiên bản thuật toán và bộ quy tắc | Dữ liệu nền, timezone, đơn vị đo, seed ngẫu nhiên |
| Chuyển đổi tài liệu | Nội dung/ID + revision, template version, lựa chọn định dạng | Asset bên ngoài, font/locale, version engine |
| Tổng hợp báo cáo | Bộ lọc, phạm vi dữ liệu, data snapshot/version | Dữ liệu mới phát sinh trong cửa sổ, quy tắc phân quyền |

Đối với truy xuất, key thường bám theo **danh tính dữ liệu nguồn**. Đối với tính toán, key thường bám theo **danh tính của toàn bộ phép tính**: đầu vào và phiên bản của mọi thứ làm thay đổi kết quả.

Đầu vào lớn không nên mặc nhiên biến thành key rất dài chứa dữ liệu nhạy cảm. Có thể dùng định danh snapshot hoặc digest của dữ liệu canonical; phải bảo đảm mọi instance tạo ra cùng key và không có khả năng nhầm hai kết quả khác nhau.

## 8. TTL, invalidation và version hóa khác nhau như thế nào?

**TTL** giới hạn thời gian entry tồn tại theo chính sách cache; **invalidation** chủ động loại bỏ entry không còn hợp lệ; **version hóa key** cho phép kết quả mới không đụng tới kết quả của phiên bản cũ.

| Cơ chế | Cache dữ liệu truy xuất | Cache kết quả tính toán |
| --- | --- | --- |
| TTL | Giới hạn thời gian giữ dữ liệu có thể thay đổi | Giới hạn dung lượng của kết quả đã tính, kể cả kết quả vẫn hợp lệ |
| Invalidate theo sự kiện | Xóa key liên quan sau khi transaction ghi nguồn thành công | Xóa kết quả nếu dữ liệu phụ thuộc/qui tắc thay đổi mà key không encode version |
| Key chứa version | Có thể theo revision dữ liệu hoặc phiên bản schema/projection | Hữu ích cho algorithm/ruleset/dataset snapshot bất biến |
| Eviction theo dung lượng | Loại các bản ghi ít dùng để dành chỗ | Loại các tổ hợp đầu vào hiếm tái sử dụng để tránh bùng nổ key |

Một công thức hoặc thuật toán bất biến có thể tạo kết quả vẫn đúng sau rất lâu. Tuy vậy, không thể cho phép mọi key tồn tại mãi: nhiều tổ hợp đầu vào có thể làm đầy heap Caffeine hoặc bộ nhớ Redis. **TTL và eviction còn là công cụ kiểm soát dung lượng**, không chỉ độ mới.

### Những tình huống tinh vi cần xét

**Đường ghi đa nguồn:** dữ liệu được cập nhật từ REST API, batch import và hệ thống khác. Invalidate ở một controller là chưa đủ. Cần bảo đảm tất cả đường thay đổi liên quan đều được quan sát.

**Đua giữa miss và invalidation:** request A đọc dữ liệu cũ khi cache miss; request B commit bản mới và xóa cache; sau đó A ghi bản cũ vào cache. Xóa cache một lần không nhất thiết ngăn được tình huống này. Với yêu cầu nghiêm ngặt, cân nhắc version/token để ngăn ghi giá trị lỗi thời, phối hợp thứ tự sự kiện hoặc cơ chế nhất quán khác và kiểm thử race thực tế.

**Hai phiên bản thuật toán:** nếu app A chạy thuật toán v17 và app B chạy v18 nhưng dùng chung key, kết quả sẽ bị trộn. Version của phép tính phải nằm trong khóa hoặc namespace cache khi sự khác biệt có thể thay đổi output.

**Thời gian hệ thống:** phép tính dùng `now()` mà không có mốc thời gian trong input sẽ cho kết quả phụ thuộc thời điểm. Chỉ cache khi chấp nhận được độ cũ hoặc đóng băng mốc thời gian trong key/snapshot.

## 9. Mô hình Spring Cache cho hai trường hợp

Spring Cache cung cấp các annotation như `@Cacheable` để áp dụng nguyên tắc lookup–compute/load–put lên một lời gọi method. Việc quyết định lưu ở heap ứng dụng hay cache chia sẻ phụ thuộc `CacheManager` và cấu hình backing store.

Ví dụ Java minh họa hai method với key bất biến:

```java
import org.springframework.cache.annotation.Cacheable;

record ProductKey(String tenantId, String productId, String locale) {}

record EstimateInput(
    String tenantId,
    int packages,
    String destinationZone,
    String rulesVersion
) {}

public class CatalogAndEstimateService {
    private final ProductRepository repository;
    private final RulesRepository rules;
    private final ShippingCalculator calculator;

    public CatalogAndEstimateService(
        ProductRepository repository,
        RulesRepository rules,
        ShippingCalculator calculator
    ) {
        this.repository = repository;
        this.rules = rules;
        this.calculator = calculator;
    }

    // Cache dữ liệu truy xuất: tránh đọc nguồn lặp lại.
    @Cacheable(cacheNames = "product-details", key = "#key")
    public ProductDto getProduct(ProductKey key) {
        return repository.fetch(key.tenantId(), key.productId(), key.locale());
    }

    // Cache kết quả tính toán: tránh chạy phép tính lặp lại.
    @Cacheable(cacheNames = "shipping-estimate", key = "#input")
    public Money estimate(EstimateInput input) {
        // rulesVersion trỏ tới một snapshot quy tắc bất biến.
        RuleSet snapshot = rules.byVersion(input.rulesVersion());
        return calculator.calculate(
            input.packages(), input.destinationZone(), snapshot
        );
    }
}
```

Đây là **đoạn code minh họa**: các kiểu `ProductRepository`, `ProductDto`, `RulesRepository`, `RuleSet`, `ShippingCalculator` và `Money` là các kiểu giả định của ứng dụng, chưa phải một ví dụ build độc lập.

Các giả định bắt buộc:

1. `ProductKey`, `EstimateInput`, kết quả và snapshot được sử dụng theo cách bất biến; nếu dữ liệu thay đổi thì phải phát sinh version mới hoặc invalidate đúng key.
2. Việc đổi giá/quy tắc không được ngầm thay đổi kết quả của `estimate()` khi `rulesVersion` giữ nguyên.
3. Cấu hình cache provider phải xử lý key và serialization ổn định. Với Redis, cần xác định biểu diễn key tương thích giữa instance và giữa các phiên bản ứng dụng; không mặc định rằng biểu diễn Java object sẽ phù hợp.
4. `@Cacheable` trong cơ chế proxy thông thường áp dụng cho lời gọi đi qua Spring proxy; tự gọi một method cùng bean có thể bỏ qua caching. Vì vậy phải thiết kế điểm gọi, test và cấu hình cache tương ứng.
5. Invalidation của `product-details` phải đi theo sự kiện cập nhật dữ liệu và ràng buộc độ mới; đoạn code trên chưa thể hiện phần đó.

Không chỉ dựa vào annotation để khẳng định cache đáp ứng được chính sách dữ liệu. Cấu hình expiry, eviction, serialization, topology và quy tắc cập nhật vẫn cần được định nghĩa và kiểm thử.

## 10. Caffeine, Redis và Spring Cache giải quyết các lớp vấn đề nào?

| Công cụ | Vai trò thường gặp | Điều cần cân nhắc |
| --- | --- | --- |
| **Caffeine** | Cache cục bộ trong JVM, truy xuất rất nhanh; dùng được cho cả data và computed result | Mỗi instance có dữ liệu riêng; bản sao tiêu tốn heap; invalidation liên instance cần giải pháp riêng |
| **Redis** | Cache dùng chung giữa nhiều instance, có TTL và cơ chế quản lý dữ liệu ở phía server | Độ trễ mạng, serialization, dung lượng, chính sách eviction, lỗi/đứt mạng và tải lên Redis |
| **Spring Cache** | Trừu tượng hóa thao tác cache trong ứng dụng Spring | Không tự bảo đảm event invalidation, độ nhất quán hay lựa chọn dữ liệu đúng để cache |

**Gợi ý chọn theo bài toán:**

- Một phép tính CPU nặng, đầu ra nhỏ, request lặp lại nhiều lần trên cùng instance có thể hợp với Caffeine nếu quản lý được heap và nhu cầu dùng chung kết quả.
- Dữ liệu truy xuất dùng chung cho nhiều replica có thể phù hợp Redis khi yêu cầu chia sẻ và invalidation được thiết kế đầy đủ.
- Nếu nhiều instance cùng tính một kết quả rất đắt, Redis giúp chia sẻ kết quả đã lưu; nhưng **chỉ dùng Redis không tự ngăn các instance đồng thời tính cùng một key lúc miss**.
- Có thể kết hợp nhiều tầng (L1 Caffeine, L2 Redis) khi đã hiểu cách đồng bộ invalidation và đo được lợi ích; thêm tầng làm tăng khả năng giữ dữ liệu cũ và độ phức tạp vận hành.

Điểm đánh giá không phải “computed thì Caffeine, retrieval thì Redis”. Cả hai loại đều có thể dùng hai công cụ; quyết định dựa vào độ trễ, lượng tái sử dụng, độ mới, tài nguyên và phạm vi chia sẻ.

## 11. Cache stampede và tình huống cache miss

Giả sử một thuật toán tốn 500 ms CPU để tính cho key `report:tenant-42:period-2026-11`. Khi entry vừa hết hạn, 200 request đồng thời đều miss. Nếu không có phối hợp, ứng dụng có thể chạy 200 phép tính giống nhau, làm nghẽn CPU. Với cache truy xuất, điều tương tự có thể gây 200 truy vấn DB hoặc lời gọi API upstream.

Giải pháp cần cân nhắc theo khả năng hỗ trợ của hệ thống:

- **Single-flight/request coalescing:** với cùng key trong một instance, chỉ một request thực hiện công việc, các request khác dùng chung kết quả. Cơ chế này thường chỉ bảo vệ nội bộ một instance.
- **Phối hợp phân tán:** nếu cần, bảo vệ việc chạy công việc nặng trên nhiều instance bằng cơ chế đồng bộ có giới hạn thời gian, xử lý lỗi và ngữ nghĩa phù hợp. Lock phân tán không tự bảo đảm kết quả đúng nếu worker mất lock hoặc chạy quá hạn.
- **TTL jitter và lệch thời điểm làm mới:** giảm nguy cơ nhiều key hết hạn cùng lúc; không loại bỏ stampede trên một hot key.
- **Refresh trước hạn hoặc stale-while-revalidate:** giảm biến động tải **chỉ khi** nghiệp vụ cho phép sử dụng kết quả cũ. Không dùng stale fallback ở thao tác đòi hỏi dữ liệu đúng tức thời.
- **Giới hạn concurrency và bảo vệ nguồn:** tránh cache miss dồn toàn tải lên DB hoặc pool CPU.

Đối với cache kết quả tính toán, phải đo CPU time và hàng đợi khi miss; đối với cache dữ liệu truy xuất, đo áp lực lên connection pool, query latency, rate limit và lỗi upstream.

## 12. Dung lượng và mẫu truy cập: cùng hit rate, chi phí có thể rất khác

Giả sử hai nhóm đều có 100.000 lượt đọc/ngày:

- **Nhóm truy xuất A:** 400 key, mỗi payload khoảng 5 KiB, các key được đọc lặp nhiều lần.
- **Nhóm tính toán B:** 80.000 tổ hợp đầu vào, mỗi output khoảng 200 KiB, đa số đọc một lần.

Dung lượng payload ước tính nếu giữ toàn bộ:

- A: `400 × 5 KiB = 2.000 KiB`, xấp xỉ 1,95 MiB.
- B: `80.000 × 200 KiB = 16.000.000 KiB`, xấp xỉ 15,26 GiB.

Chưa tính overhead, serialization, replication hay nhiều JVM. Nếu B hiếm khi được đọc lại trước lúc bị eviction, cache cả kết quả cuối có thể làm tăng chi phí mà giảm ít CPU.

Để lựa chọn phạm vi, hãy xem:

1. **Tái sử dụng theo key trong cửa sổ TTL:** bao nhiêu key có lượt đọc thứ hai trở lên?
2. **Working set:** số key thường xuyên dùng trong một khoảng đủ ngắn.
3. **Kích thước giá trị:** cần cache toàn bộ hay chỉ phần kết quả đắt tiền?
4. **Kích thước key:** tránh key chứa cả tài liệu/bộ lọc dài hoặc thông tin bí mật.
5. **Mức phụ thuộc vào dung lượng:** khi eviction nhiều, hit rate suy giảm thế nào?
6. **Chi phí khi miss:** một miss mất 2 ms và một miss mất 2 giây có thể cần chính sách ưu tiên khác nhau.

Một số kết quả tính toán có thể hữu ích hơn nếu **precompute** các nhóm đầu vào phổ biến theo lịch hoặc sau sự kiện thay đổi, thay vì cache mọi tổ hợp input. Đây là lựa chọn kiến trúc riêng cần đo và kiểm chứng.

## 13. Quy trình chọn loại cache theo một lời gọi cụ thể

Đi từ một lời gọi thực tế, ví dụ `getInvoicePreview(tenant, invoiceId, templateVersion)`:

1. **Vẽ đường xử lý:** lấy invoice từ DB, lấy template, định dạng số, render nội dung.
2. **Tìm phần tốn kém:** nếu DB lấy dữ liệu mất 80 ms còn render mất 5 ms, cân nhắc cache dữ liệu truy xuất. Nếu DB mất 5 ms còn render mất 300 ms, cân nhắc cache kết quả render.
3. **Đo khả năng tái sử dụng:** cùng invoice revision và template version được đọc lại bao nhiêu lần? Cache render sẽ kém hiệu quả nếu mỗi bản xem đều khác.
4. **Liệt kê phụ thuộc:** invoice revision, tenant, template version, locale, quyền xem, dữ liệu bên ngoài.
5. **Ghi hợp đồng độ mới:** sau khi sửa invoice, preview phải đổi ngay hay cho phép trễ? Điều này quyết định invalidation và việc dùng revision.
6. **Thiết kế key và phạm vi loại bỏ:** ví dụ cache bản render theo `tenant + invoiceId + invoiceRevision + templateVersion + locale`; kiểm soát quyền mỗi lần truy cập.
7. **Ước lượng chi phí:** hit/miss, CPU, DB calls, payload, số key và bộ nhớ.
8. **Thử tải và kiểm tra tính đúng:** đo giảm latency/tải và chủ động tạo các tình huống cập nhật, xóa, race, nhiều instance.

Kết quả có thể là:

- Cache bản invoice nguồn theo ID/revision.
- Cache preview đã render theo revision/template.
- Cache cả hai nếu mỗi tầng có lợi ích riêng rõ ràng.
- Không cache nếu không có truy cập lặp hoặc không thể đáp ứng tính đúng đắn.

## 14. Bộ chỉ số kiểm chứng sau thử nghiệm

| Nhóm chỉ số | Cần đo với retrieval cache | Cần đo với computed-result cache |
| --- | --- | --- |
| Hiệu năng | p50/p95/p99 API, thời gian DB/API, thời gian cache lookup | p50/p95/p99 API, CPU time mỗi lần tính, hàng đợi và thời gian cache lookup |
| Hiệu quả cache | Hit, miss, load, eviction, số DB/upstream call tránh được | Hit, miss, số lần chạy thuật toán tránh được, thời gian CPU giảm |
| Dung lượng | Số entry, kích thước payload, heap/Redis memory | Số tổ hợp đầu vào, kích thước output, heap/Redis memory |
| Độ đúng và độ mới | Độ trễ từ commit đến dữ liệu mới, số lần trả sai phiên bản | Kết quả cùng input+version có đồng nhất không; thay đổi version có sinh kết quả mới không |
| Khả năng chịu tải | DB connection saturation, API rate limit, lỗi upstream | CPU saturation, thời gian chờ, số phép tính trùng trong stampede |

Đừng gắn toàn bộ raw cache key hoặc thông tin nhận dạng cá nhân vào metric label: cardinality lớn gây quá tải hệ thống quan sát. Dùng nhóm dữ liệu, cache name, kết quả hit/miss và log/tracing có kiểm soát để điều tra key cụ thể.

Cần so sánh với **baseline tương đương** về traffic, dữ liệu, số instance và hành vi làm nóng cache. Khi đã có số liệu, mới quyết định TTL, eviction, invalidation và vị trí lưu phù hợp.

## 15. Bài thực hành và đáp án gợi ý

Một hệ thống báo cáo có ba bước:

- **A — Đọc cấu hình dashboard:** 50.000 lần/ngày, 100 tổ hợp tenant/locale; thay đổi vài lần/tuần, cho phép cũ tối đa 5 phút.
- **B — Tính điểm xếp hạng:** 30.000 lần/ngày; mỗi đầu vào đầy đủ gồm bộ lọc và phiên bản mô hình, nhưng có 25.000 tổ hợp khác nhau; tính một lần mất 400 ms CPU.
- **C — Xuất PDF tổng hợp:** 15.000 lần/ngày, chỉ 300 tổ hợp `reportId + revision + templateVersion`; mỗi lần render mất 800 ms; khi report đổi revision, bản mới phải hiển thị ngay sau khi ghi thành công.

**Câu hỏi:**

1. Phần nào là ứng viên cho cache dữ liệu truy xuất, phần nào cho cache kết quả tính toán?
2. Vì sao không nên lấy “400 ms CPU mỗi phép tính” làm lý do đủ để cache B?
3. Key của C cần chứa các phần nào, và phải kiểm soát vấn đề gì khi dữ liệu thay đổi?
4. Nếu C dùng Redis trên nhiều replica, làm sao tránh quá nhiều request cùng render lúc cache miss?
5. Cần đo gì để kết luận cache đã thực sự có lợi?

**Gợi ý đối chiếu:**

- **A:** phù hợp để thử cache dữ liệu truy xuất; key tối thiểu cần tenant, locale và các điều kiện ảnh hưởng nội dung. Xác nhận TTL hoặc invalidation đáp ứng giới hạn 5 phút.
- **B:** là kết quả tính toán nhưng phần lớn key có thể chỉ được truy cập một lần. Cần đo phân bố lượt đọc lại, cân nhắc cache riêng nhóm input nóng, chia nhỏ phép tính, precompute hoặc tối ưu thuật toán.
- **C:** là ứng viên mạnh cho cache kết quả render do nhiều truy cập lặp, chi phí render cao và có revision rõ ràng. Key có thể gồm tenant, reportId, revision, templateVersion, locale và các thuộc tính quyết định nội dung. Phải kiểm tra quyền xem, dữ liệu phụ thuộc ngoài report và việc lấy revision mới sau commit.
- **Chống stampede:** dùng request coalescing tại instance và, nếu cần chia sẻ giữa replica, cơ chế đồng bộ phân tán với xử lý timeout/lỗi phù hợp; verify rằng bản render theo revision không bị trộn.
- **Đo kiểm:** so sánh latency, CPU, số lần render, tải DB/upstream, hit/miss, eviction, dung lượng và độ đúng sau cập nhật trên tải tương đương.

## Kết luận

**Cache dữ liệu truy xuất** chủ yếu tiết kiệm công việc lấy dữ liệu từ nguồn; **cache kết quả tính toán** chủ yếu tiết kiệm việc thực thi lại phép xử lý. Trong cả hai trường hợp, câu hỏi thiết kế quan trọng là: *cùng key có được dùng lại đủ nhiều, phụ thuộc nào làm kết quả không còn đúng, và cache có mang lại lợi ích đo được trong giới hạn độ mới, quyền truy cập, dung lượng hay không?*

Trả lời được những câu hỏi đó giúp bạn chọn phạm vi cache trước khi đi sâu vào thiết kế cache key, TTL, eviction, invalidation, chống cache stampede và triển khai bằng Caffeine, Redis, Spring Cache.
