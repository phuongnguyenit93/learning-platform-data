# Những trường hợp nên dùng cache và những trường hợp nên tránh

> **Module:** DATA_CACHING · **Chương:** Định hướng
>
> Cache giúp giảm độ trễ và tải lên nguồn dữ liệu bằng cách tái sử dụng kết quả đã tính hoặc đã đọc. Đổi lại, hệ thống phải quản lý **tính đúng đắn, độ mới, dung lượng và cách làm mới dữ liệu**. Vì vậy, quyết định dùng cache cần dựa trên đặc điểm nghiệp vụ và số đo thực tế, không chỉ dựa vào mong muốn tăng tốc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện những luồng truy cập hưởng lợi từ cache và giải thích nguyên nhân.
2. Phân biệt dữ liệu *có thể cũ trong một khoảng ngắn* với dữ liệu *phải đúng ở thời điểm quyết định*.
3. Chọn chiến lược cache key, TTL, eviction, invalidation và xử lý cache stampede phù hợp với mức độ rủi ro.
4. Biết khi nào nên dùng cache cục bộ (Caffeine), cache dùng chung (Redis), hoặc tích hợp qua Spring Cache; biết khi nào không nên cache.
5. Đặt giả thuyết, đo hit rate, độ trễ, tải nguồn và chi phí bộ nhớ trước khi kết luận cache có hiệu quả.

## 1. Hiểu đúng việc cache giải quyết vấn đề gì

Giả sử nhiều yêu cầu cùng đọc phần mô tả của một sản phẩm. Nếu mỗi yêu cầu đều truy vấn cơ sở dữ liệu, hệ thống lặp lại một công việc giống nhau. Cache lưu tạm kết quả theo một khóa để những lần đọc tiếp theo lấy nhanh hơn:

```mermaid
flowchart LR
    A["Yêu cầu đọc"] --> B{"Có dữ liệu trong cache?"}
    B -->|Hit| C["Trả dữ liệu đã lưu"]
    B -->|Miss| D["Đọc hoặc tính từ nguồn"]
    D --> E["Ghi vào cache nếu phù hợp"]
    E --> F["Trả kết quả"]
```

**Cache hit** là tìm thấy dữ liệu phù hợp trong cache; **cache miss** là phải lấy hoặc tính lại từ nguồn. Cache thường cải thiện độ trễ và giảm số lần truy cập nguồn khi cùng một kết quả được dùng lại đủ nhiều lần. Tuy nhiên, dữ liệu ở cache có thể trở nên cũ sau khi nguồn thay đổi, và cache cũng cần CPU, RAM, mạng, vận hành và cơ chế phục hồi.

Nguyên tắc nền tảng: **cache là bản sao có chính sách sống và làm mới; nguồn dữ liệu có thẩm quyền vẫn quyết định giá trị đúng**. Nếu một thao tác nghiệp vụ không thể chấp nhận bản sao cũ, phải đọc hoặc xác thực lại tại nguồn có thẩm quyền trước khi ra quyết định.

## 2. Những trường hợp nên dùng cache

Một ứng viên tốt thường có nhiều lượt đọc lặp lại, chi phí đọc/tính từ nguồn đáng kể, dữ liệu thay đổi ít hơn tần suất đọc, và nghiệp vụ chấp nhận một chính sách độ mới được định nghĩa rõ.

| Trường hợp | Vì sao cache có ích? | Hướng triển khai và điều kiện |
| --- | --- | --- |
| Danh mục, mô tả, thuộc tính sản phẩm được xem nhiều | Nhiều lượt đọc cùng một mã sản phẩm; cập nhật tương đối ít | Cache theo ID và ngữ cảnh; TTL hữu hạn; xóa/làm mới khi xuất bản thay đổi |
| Danh sách cấu hình hoặc dữ liệu tham chiếu ít thay đổi | Nhiều thành phần cần tra cứu cùng một bảng nhỏ | Caffeine trên từng tiến trình nếu chấp nhận đồng bộ trễ; thêm version hoặc cơ chế thông báo khi cập nhật |
| Báo cáo tổng hợp tốn tài nguyên, cùng bộ lọc được yêu cầu nhiều lần | Tránh lặp lại truy vấn tổng hợp hoặc tính toán đắt tiền | Cache theo bộ lọc chuẩn hóa, phạm vi dữ liệu và version; TTL phù hợp với kỳ cập nhật |
| Nội dung công khai có lượng truy cập lớn | Nhiều người yêu cầu cùng nội dung; dữ liệu thường đổi theo đợt | CDN/HTTP cache hoặc Redis; cấu hình thời gian sống và purge khi xuất bản |
| Kết quả gọi API bên ngoài có hạn mức hoặc độ trễ cao | Giảm số lần gọi mạng và nguy cơ vượt quota | Chỉ cache nếu điều khoản API cho phép; TTL theo cam kết độ mới; có timeout và chính sách khi nguồn lỗi |
| Dữ liệu tra cứu theo khóa nóng (hot key) | Một số khóa chiếm phần lớn lưu lượng | Cân nhắc cache và kiểm soát đồng thời khi hết hạn để tránh stampede |
| Kết quả “không tìm thấy” cho khóa thường bị hỏi lại | Tránh truy vấn liên tục những ID không tồn tại | **Negative caching** với TTL ngắn và khóa an toàn; không nhầm “không tồn tại” với “không được phép xem” |

### Ví dụ: trang chi tiết sản phẩm

Một dịch vụ nhận 1.000 lượt đọc mỗi giây, phần lớn tập trung vào vài nghìn sản phẩm đang bán. Mỗi lần đọc trực tiếp mất khoảng 40 ms, còn tra cứu cache khoảng 2 ms. Nếu đo được 80% yêu cầu hit, độ trễ trung bình lý tưởng của đường đọc có thể xấp xỉ:

```text
L_trung_bình ≈ hit_rate × L_hit + (1 − hit_rate) × L_miss
             = 0,8 × 2 ms + 0,2 × 40 ms
             = 9,6 ms
```

Với giả định mỗi miss chỉ dẫn đến một lần đọc nguồn, lưu lượng tới nguồn giảm từ khoảng 1.000 xuống 200 lượt/giây. Đây **chỉ là mô hình minh họa**: thực tế cần tính thêm chi phí tuần tự hóa, kết nối, ghi cache, miss đồng thời và số liệu p95/p99. Vì vẫn có 20% request đi theo đường chậm, p95 có thể chưa cải thiện nhiều như trung bình.

Một quyết định khả thi là cache phần mô tả sản phẩm trong vài phút, đồng thời xóa hoặc làm mới khóa liên quan sau khi nội dung được xuất bản. Riêng **giá tại thời điểm thanh toán và số lượng tồn kho để xác nhận đơn** phải được kiểm tra bằng quy trình có tính nhất quán phù hợp, dù giao diện trước đó dùng dữ liệu cache để hiển thị.

## 3. Những trường hợp nên tránh hoặc cần giới hạn nghiêm ngặt

Cache không phải mặc định có lợi. Một số dữ liệu có chi phí sai lệch cao hơn nhiều so với lợi ích tiết kiệm vài mili giây.

| Dấu hiệu | Vì sao rủi ro hoặc ít hiệu quả? | Hướng xử lý tốt hơn |
| --- | --- | --- |
| Quyết định giao dịch cần trạng thái mới nhất: trừ tiền, ghi sổ, xác nhận số tồn cuối cùng | Bản sao cũ có thể dẫn đến quyết định sai hoặc ghi nhận sai | Dùng giao dịch, khóa/điều kiện cập nhật, kiểm tra tại nguồn có thẩm quyền; chỉ cache dữ liệu hỗ trợ hiển thị nếu chấp nhận độ trễ |
| Kiểm tra quyền truy cập, trạng thái tài khoản bị khóa, thu hồi phiên hoặc token cần có hiệu lực ngay | Quyền đã thu hồi vẫn có thể được dùng trong thời gian bản cache còn hiệu lực | Xác thực tại nguồn hoặc có cơ chế thu hồi nhất quán; nếu cache, phải chứng minh được giới hạn chậm trễ thu hồi |
| Dữ liệu cập nhật liên tục và phải phản ánh gần như tức thì | TTL dài tạo dữ liệu cũ; TTL rất ngắn tạo nhiều miss | Cân nhắc truy vấn trực tiếp, sự kiện cập nhật, luồng dữ liệu hoặc mô hình nhất quán phù hợp |
| Truy vấn gần như luôn có tham số duy nhất, ít lặp lại | Hit rate thấp trong khi cache phải giữ nhiều khóa | Tối ưu truy vấn/index, giới hạn phạm vi, cache phần chung thay vì toàn bộ kết quả |
| Đọc nguồn đã rẻ và nhanh, mức tải thấp | Chi phí triển khai và vận hành cache có thể vượt lợi ích | Đo trước, giữ kiến trúc đơn giản nếu chưa có vấn đề cần giải quyết |
| Đối tượng quá lớn, số khóa tăng không giới hạn | RAM bị chiếm, nhiều eviction, tạo áp lực lên GC hoặc hạ tầng Redis | Giới hạn kích thước và cardinality; chỉ cache phần nhỏ hay dùng |
| Nội dung cá nhân hoặc bí mật nhưng key thiếu người dùng/tenant/phạm vi quyền | Nguy cơ trả dữ liệu của người này cho người khác | Không cache khi chưa bảo đảm cách ly, kiểm soát truy cập, mã hóa và chính sách lưu giữ; thiết kế key theo ngữ cảnh bảo mật |
| Kết quả lỗi tạm thời như timeout, HTTP 500 | Cache có thể “đóng băng” lỗi và làm sự cố kéo dài | Không cache mặc định; chỉ negative-cache những kết quả nghiệp vụ đã phân loại rõ, với TTL ngắn |
| Dữ liệu có nghĩa vụ xóa ngay, khó xác định mọi bản sao | Bản sao tồn tại ở nhiều tầng và node, khó đáp ứng yêu cầu xóa | Dùng nguồn trực tiếp hoặc thiết kế purge/invalidation có thể kiểm chứng trên mọi tầng |

### Tình huống dễ nhầm: tồn kho và số dư

Không nên hiểu rằng mọi thông tin về tồn kho hoặc số dư đều “không bao giờ được cache”. **Màn hình xem nhanh** đôi khi có thể dùng số liệu gần đúng kèm thời điểm cập nhật. Nhưng **phê duyệt giao dịch**, kiểm tra đủ tiền hoặc xác nhận giữ hàng phải dựa trên dữ liệu có thẩm quyền và cơ chế chống tranh chấp đồng thời. Ranh giới cần xác định theo **hành động sử dụng dữ liệu**, không chỉ theo tên trường dữ liệu.

Tương tự, cache thông tin phiên đăng nhập có thể phù hợp nếu thiết kế xác thực và thu hồi cho phép; điều nguy hiểm là giả định một TTL bất kỳ tự động đáp ứng yêu cầu “thu hồi ngay”.

## 4. Khung quyết định: trước khi thêm cache hãy trả lời gì?

Đừng bắt đầu bằng câu hỏi “dùng Redis hay Caffeine?”. Hãy bắt đầu bằng nhu cầu thực tế:

1. **Đang đau ở đâu?** Đường đọc nào có độ trễ cao, truy vấn nào gây tải lớn, hoặc dịch vụ ngoài nào bị giới hạn? Có số liệu trước khi tối ưu không?
2. **Có tái sử dụng không?** Một giá trị có được yêu cầu lặp lại trong khoảng thời gian đủ ngắn để tận dụng cache không? Khóa có bị phân mảnh bởi filter, user, locale hoặc tham số ngẫu nhiên không?
3. **Sai lệch được phép là bao nhiêu?** Người dùng/luồng nghiệp vụ chịu được dữ liệu cũ trong bao lâu? Có sự kiện nào bắt buộc làm mới ngay không?
4. **Ai sở hữu dữ liệu đúng?** Nguồn nào là hệ thống có thẩm quyền? Sau cập nhật, làm cách nào để cache không tồn tại bản sao không hợp lệ quá lâu?
5. **Dữ liệu có thể được lưu an toàn không?** Key đã chứa tenant, phạm vi quyền, ngôn ngữ, version và mọi yếu tố làm thay đổi kết quả chưa?
6. **Dung lượng và vận hành thế nào?** Ước lượng số khóa, kích thước giá trị, TTL, eviction, chi phí mạng và kịch bản mất cache.
7. **Thành công đo bằng gì?** Đề ra mục tiêu cho độ trễ, tải nguồn, lỗi, độ mới và chi phí trước khi triển khai.

```mermaid
flowchart TD
    A["Có vấn đề độ trễ hoặc tải đã đo?"] -->|Không| B["Ưu tiên đo đạc và tối ưu nguồn"]
    A -->|Có| C{"Kết quả có được truy cập lặp lại?"}
    C -->|Không| D["Tối ưu nguồn hoặc thay đổi cách tính"]
    C -->|Có| E{"Đã xác định mức độ mới và rủi ro khi cũ?"}
    E -->|Chưa| F["Làm rõ hợp đồng dữ liệu trước"]
    E -->|Rồi| G{"Có kế hoạch key, TTL, invalidation và giới hạn bộ nhớ?"}
    G -->|Chưa| F
    G -->|Có| H["Thử cache, đo hiệu quả và kiểm tra khi cache lỗi"]
```

**Quy tắc ra quyết định:** Nếu một câu trả lời quan trọng vẫn chưa rõ, đó là việc cần làm rõ trong thiết kế; việc thêm một TTL ngẫu nhiên không giải quyết được rủi ro nghiệp vụ.

## 5. Các điều kiện kỹ thuật để cache thực sự có ích

### 5.1. Cache key phải đại diện đúng cho kết quả

Một key tốt chứa mọi biến đầu vào thực sự làm thay đổi dữ liệu, nhưng tránh thêm yếu tố không cần thiết làm giảm hit rate.

Ví dụ:

- `product:981:v3`: phù hợp khi dữ liệu công khai, độc lập người xem và `v3` đại diện cho phiên bản định dạng/dữ liệu đã định nghĩa.
- `tenant:42:product:981:lang:vi:v3`: phù hợp nếu kết quả khác nhau theo tenant và ngôn ngữ.
- `search:q=<raw-input>`: dễ tạo hàng triệu khóa khác nhau vì khác thứ tự bộ lọc, khoảng trắng và cách mã hóa; nên chuẩn hóa truy vấn và đánh giá cardinality.

Không đặt mật khẩu, token truy cập hoặc dữ liệu nhạy cảm dạng thô vào key. Cần bảo đảm phân vùng theo tenant và quyền truy cập ở nơi kết quả phụ thuộc vào chúng. Với key từ nhiều tham số, dùng quy tắc tuần tự hóa/escape ổn định để tránh hai bộ tham số khác nhau tạo cùng một key.

### 5.2. TTL, invalidation và độ mới là ba việc khác nhau

- **TTL (time to live):** giới hạn thời gian bản cache được giữ theo một quy tắc. TTL ngắn thường giảm thời gian dữ liệu cũ nhưng tăng miss; TTL dài thường tăng hit nhưng tăng rủi ro trả dữ liệu cũ.
- **Invalidation:** xóa hoặc đánh dấu không hợp lệ ngay khi nguồn thay đổi, chẳng hạn sau khi xuất bản nội dung.
- **Versioned key:** thay namespace/key version khi xuất bản một tập dữ liệu hoặc thay đổi cách biểu diễn. Cần dọn bản cũ qua TTL/eviction để tránh tăng bộ nhớ.
- **Eviction:** loại bớt mục do giới hạn dung lượng hay chính sách thay thế; khác với hết TTL và khác với invalidation sau cập nhật.

Hãy xác định **thời gian dữ liệu cũ tối đa được chấp nhận** theo tình huống. Ví dụ, nội dung giới thiệu có thể chậm cập nhật vài phút; khuyến mãi bắt đầu/kết thúc đúng giờ cần cơ chế cập nhật chính xác hơn; quyết định thanh toán không được dựa vào giá cũ chỉ vì TTL chưa hết.

Lưu ý: TTL tính từ lúc ghi cache **không chứng minh nguồn vừa đọc là mới**. Nếu chính nguồn đọc là bản sao bị trễ đồng bộ, việc nạp lại cache vẫn có thể chứa dữ liệu cũ. Với yêu cầu chặt chẽ, cần xem xét cả mô hình nhất quán của nguồn.

### 5.3. Giới hạn dung lượng và cardinality

Không cache vô hạn. Trước khi triển khai, ước lượng:

- Số khóa khác nhau và tốc độ xuất hiện khóa mới.
- Kích thước trung bình và tối đa mỗi giá trị, kể cả overhead của đối tượng và bộ tuần tự hóa.
- Chính sách maximum size/weight, TTL và eviction khi bộ nhớ đầy.
- Hành vi sau restart, cache cold start, cache mất kết nối hoặc một node Redis bị quá tải.

Nếu một API có 10 triệu tổ hợp bộ lọc nhưng mỗi tổ hợp được gọi một lần, cache toàn bộ response thường lãng phí; cache những phần dùng chung hoặc tối ưu truy vấn có thể tốt hơn.

### 5.4. Chống cache stampede

**Cache stampede** xảy ra khi nhiều request cùng miss một khóa nóng, thường ngay sau khi hết TTL, rồi đồng thời tải hoặc tính lại cùng dữ liệu từ nguồn. Một cache có hit rate cao vẫn có thể gây đột biến tải tại thời điểm hết hạn.

Các cách giảm rủi ro gồm:

- **Single-flight / request coalescing:** chỉ một luồng nạp dữ liệu cho cùng một khóa trong phạm vi điều phối; những luồng khác chờ kết quả.
- **TTL jitter:** thêm biến thiên nhỏ để nhiều khóa không hết hạn đúng cùng thời điểm.
- **Refresh ahead:** làm mới các khóa nóng trước khi hết hạn khi tải cho phép.
- **Stale-while-revalidate:** trả bản cũ tạm thời rồi làm mới nền **chỉ khi nghiệp vụ cho phép**; không áp dụng cho quyết định cần dữ liệu mới nhất.
- **Điều phối phân tán:** khi nhiều instance cùng tranh nạp một khóa Redis, có thể cần khóa phân tán/lease hoặc cơ chế coalescing ở cấp cụm. Phải xử lý timeout và lỗi của cơ chế điều phối.

`sync = true` của Spring Cache với Caffeine giúp hạn chế các lời gọi đồng thời tải cùng khóa **trong phạm vi cache cục bộ hỗ trợ cơ chế này**; không tự biến nó thành khóa đồng bộ giữa mọi instance.

## 6. Chọn Caffeine, Redis hay Spring Cache

Đây là các lựa chọn ở những lớp khác nhau; không phải ba sản phẩm thay thế trực tiếp cho nhau.

| Lựa chọn | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| **Caffeine** (in-process) | Dữ liệu nhỏ/vừa, đọc cực nhanh, mỗi instance có thể giữ bản sao riêng | Mỗi tiến trình có cache độc lập; restart làm mất cache; cập nhật ở instance A không tự invalidation bản của instance B |
| **Redis** (cache dùng chung qua mạng) | Nhiều instance cần chia sẻ bản cache, muốn kiểm soát TTL/dung lượng ở dịch vụ chung, hoặc có nhiều ứng dụng cùng đọc dữ liệu | Có chi phí mạng, tuần tự hóa, vận hành, bảo mật và tình huống Redis lỗi; chia sẻ cache không đồng nghĩa bảo đảm nhất quán giao dịch |
| **Spring Cache** (lớp tích hợp) | Ứng dụng Spring muốn định nghĩa hành vi cache tại method qua `@Cacheable`, `@CachePut`, `@CacheEvict` | Cần cấu hình provider như Caffeine hoặc Redis; chú ý proxy, lời gọi nội bộ cùng class, transaction và ngữ nghĩa key |

Ví dụ cấu hình **Spring Cache + Caffeine** cho dữ liệu mô tả sản phẩm chấp nhận cũ tối đa một khoảng ngắn:

```java
@Configuration
@EnableCaching
class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productSummaries");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats());
        return manager;
    }
}

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummaries",
        key = "#tenantId + ':' + #productId",
        sync = true
    )
    public ProductSummaryDto getSummary(String tenantId, long productId) {
        return repository.loadSummary(tenantId, productId);
    }
}
```

Đoạn mã giả định đã khai báo dependency và import phù hợp cho Spring Cache/Caffeine, cùng các kiểu `ProductRepository` và `ProductSummaryDto` của ứng dụng. Giới hạn 10.000 mục và TTL hai phút **chỉ là thông số minh họa**, cần điều chỉnh theo dữ liệu đo và yêu cầu độ mới. Trong môi trường nhiều instance, bản cache ở các instance có thể khác nhau cho đến khi hết hạn nếu chưa có cơ chế đồng bộ/invalidation.

Nếu phần mô tả được sửa, có thể xóa key tương ứng sau khi cập nhật nguồn thành công:

```java
@CacheEvict(
    cacheNames = "productSummaries",
    key = "#tenantId + ':' + #productId"
)
public void invalidateSummary(String tenantId, long productId) {
    // Chỉ minh họa thao tác evict; cần gọi ở đúng thời điểm sau commit.
}
```

Trong code thật, phải gắn invalidation với **kết quả ghi dữ liệu đã commit** và xác định cách thông báo tới các node khác nếu dùng cache cục bộ. Lệnh evict tại một method không bảo đảm những tiến trình khác đã xóa bản sao. Cũng cần chú ý proxy Spring: gọi method có annotation trực tiếp từ một method khác trong cùng bean thường không đi qua proxy để kích hoạt cache.

Với Redis, mô hình tương tự có thể dùng khóa mang tenant và version như `cache:tenant:42:product:981:v3`, thời gian sống hữu hạn và thao tác xóa/làm mới sau cập nhật. Redis giúp chia sẻ mục cache giữa instance, nhưng vẫn phải thiết kế key, TTL, cơ chế invalidation, giới hạn dung lượng, kiểm soát quyền truy cập và xử lý khi Redis không sẵn sàng. Khi nhiều tầng cache (Caffeine trước Redis trước database) được dùng cùng lúc, mỗi tầng cần một kế hoạch làm mới rõ ràng.

## 7. Đánh giá bằng số đo thay vì cảm giác

Đặt giả thuyết trước khi làm thử: *“Cache chi tiết sản phẩm sẽ giảm tải đọc database, giữ tỷ lệ dữ liệu cũ trong giới hạn nghiệp vụ và không làm tăng tỷ lệ lỗi.”* Thu thập số đo trước và sau trong lưu lượng đại diện.

| Nhóm đo | Chỉ số cần theo dõi | Cách đọc kết quả |
| --- | --- | --- |
| Hiệu năng | Độ trễ p50, p95, p99 của API; thời gian hit/miss | Trung bình giảm chưa đủ nếu người dùng vẫn bị chậm ở đuôi phân phối |
| Tính hữu ích | Hit rate, miss rate theo từng cache/key group | Hit rate cao là dấu hiệu tái sử dụng, không tự chứng minh tổng thể có lợi |
| Bảo vệ nguồn | QPS tới DB/API nguồn, CPU, connection pool, thời gian truy vấn | Xem tải có thực sự giảm hay chỉ chuyển vấn đề sang tầng khác |
| Dung lượng | RAM, số mục, kích thước mục, eviction, Redis memory pressure | Hit rate cao nhưng bộ nhớ/chi phí tăng quá mức vẫn có thể là lựa chọn kém |
| Độ mới và đúng | Tuổi dữ liệu lúc trả, số trường hợp stale vượt ngưỡng, lỗi sau cập nhật | Đo theo hợp đồng nghiệp vụ, không chỉ theo TTL đã cấu hình |
| Độ bền vận hành | Lỗi Redis, timeout, cold start, miss đồng loạt, tải lúc hồi phục | Hệ thống phải hành xử có kiểm soát khi cache bị mất hoặc không đáp ứng |

Một phép thử tốt bao gồm cả **steady state** (cache đã ấm), **cold start** (cache trống), **thời điểm nhiều key hết hạn**, và **thao tác ghi làm dữ liệu thay đổi**. Nếu cache lỗi, quyết định cho phép đọc lại nguồn, trả lỗi, hay dùng dữ liệu cũ phải theo mức độ quan trọng của dữ liệu; tránh để fallback đồng loạt làm quá tải nguồn.

Đừng chỉ báo cáo “hit rate 95%”. Hãy ghép nó với số liệu như: p95 giảm bao nhiêu, QPS nguồn giảm bao nhiêu, tăng bao nhiêu RAM/chi phí, bản cũ bị nhìn thấy trong bao lâu và hệ thống phục hồi ra sao khi cache trống.

## 8. Ba bài toán luyện quyết định

### Tình huống A — Danh mục khóa học

Trang giới thiệu khóa học được đọc 20.000 lần/ngày; nội dung chỉ sửa vài lần/tuần. Người quản trị muốn bản sửa hiển thị trong khoảng một phút sau khi xuất bản.

**Đề xuất:** Nên cache nội dung công khai. Key theo khóa học, ngôn ngữ và version nếu kết quả phụ thuộc các yếu tố này. Dùng TTL phù hợp và invalidation theo sự kiện xuất bản để hướng đến yêu cầu một phút. Kiểm thử trường hợp invalidation bị lỗi và nhiều node cùng phục vụ. Caffeine thích hợp nếu có cơ chế đồng bộ hoặc chấp nhận cũ theo TTL; Redis thích hợp nếu nhiều instance muốn dùng chung bản cache.

### Tình huống B — Xác nhận đơn hàng cuối cùng

Một sản phẩm còn đúng một đơn vị. Hai khách cùng nhấn mua. Trang xem sản phẩm có cache số tồn kho trong 30 giây.

**Đề xuất:** Cache có thể dùng để hiển thị ước lượng, nhưng bước chốt đơn phải kiểm tra và cập nhật tồn kho tại nguồn bằng thao tác nguyên tử/giao dịch phù hợp. Không được dùng giá trị “còn 1” trong cache làm bằng chứng cho phép cả hai đơn thành công. TTL ngắn không thay thế điều kiện tranh chấp.

### Tình huống C — API tìm kiếm tùy biến

Mỗi yêu cầu có tổ hợp bộ lọc khác nhau; 95% key chỉ được hỏi đúng một lần. Truy vấn database vốn chỉ mất vài mili giây, nhưng số key cache ngày càng tăng.

**Đề xuất:** Không nên cache toàn bộ kết quả tìm kiếm ở cấp response. Nên tối ưu truy vấn/index, chuẩn hóa bộ lọc và chỉ xem xét cache các phép tổng hợp hoặc dữ liệu nền thực sự được dùng lại. Đo lại chi phí và hit rate trước khi mở rộng.

## 9. Checklist trước khi triển khai

Chỉ chốt triển khai cache khi nhóm có thể trả lời rõ:

- [ ] Đã xác nhận bottleneck bằng số đo trước khi thêm cache.
- [ ] Đã ước lượng tỷ lệ tái sử dụng và phân bố hot key/cardinality.
- [ ] Đã định nghĩa mức dữ liệu cũ cho phép **theo từng luồng nghiệp vụ**.
- [ ] Đã phân biệt dữ liệu hỗ trợ hiển thị và dữ liệu dùng để ra quyết định giao dịch/quyền.
- [ ] Đã thiết kế key an toàn, tách tenant và các ngữ cảnh làm kết quả thay đổi.
- [ ] Đã có TTL, invalidation sau cập nhật, eviction và giới hạn bộ nhớ.
- [ ] Đã dự liệu cache stampede, cold start và cách xử lý khi cache hoặc nguồn lỗi.
- [ ] Đã chọn Caffeine/Redis/Spring Cache dựa trên phạm vi chia sẻ dữ liệu và yêu cầu vận hành.
- [ ] Đã có chỉ số độ trễ, tải nguồn, độ mới, chi phí và kịch bản đo sau triển khai.

**Ghi nhớ:** Dùng cache khi có công việc lặp lại đáng kể và có thể kiểm soát mức độ cũ của kết quả. Tránh để cache quyết định thay nguồn có thẩm quyền trong những thao tác yêu cầu tính đúng đắn tức thời. Một cache tốt phải chứng minh được lợi ích **và** giới hạn rủi ro bằng số đo.
