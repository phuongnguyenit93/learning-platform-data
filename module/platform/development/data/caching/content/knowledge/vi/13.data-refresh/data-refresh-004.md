# Nạp trước tập khóa phổ biến khi khởi động

## 1. Vì sao phải làm nóng cache trước khi nhận lưu lượng?

Trong mô hình **cache-aside**, ứng dụng thường chỉ đưa dữ liệu vào cache khi có yêu cầu đọc và phát hiện **cache miss**. Cách này đơn giản nhưng có nhược điểm khi ứng dụng vừa khởi động, vừa triển khai phiên bản mới hoặc vừa mất cache: nhiều khóa phổ biến chưa có trong bộ nhớ nên những yêu cầu đầu tiên phải đồng loạt truy vấn database, API hoặc hệ thống tính toán phía sau.

**Nạp trước cache** (*cache preloading*, *pre-warming* hoặc *cache warm-up*) là chủ động tải một **tập khóa dự đoán sẽ được đọc nhiều** trước hoặc ngay khi ứng dụng bắt đầu nhận lưu lượng. Mục tiêu không phải lưu mọi bản ghi, mà là tăng khả năng những yêu cầu quan trọng đầu tiên gặp **cache hit**, tránh tăng đột biến độ trễ và tải nguồn.

Ví dụ: một trang thương mại điện tử thường có 200 sản phẩm nổi bật. Khi mỗi replica ứng dụng dùng Caffeine trong JVM khởi động, cache của replica đó ban đầu trống. Nếu 200 sản phẩm được nạp có kiểm soát trước thời điểm nhận nhiều request, trang chủ có thể phục vụ nhanh hơn ngay từ đầu. Tuy nhiên, nếu hàng chục replica cùng nạp một lúc không giới hạn, chính tác vụ warm-up có thể trở thành **cache stampede**.

Bài học thuộc chương **Làm mới dữ liệu** của module **DATA_CACHING**. Mục tiêu chung của module là giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng; vì vậy warm-up phải đi cùng lựa chọn khóa, TTL, eviction, invalidation, giới hạn tải và đo lường.

Sau bài, bạn cần:

1. Phân biệt nạp trước khi khởi động với nạp theo yêu cầu và làm mới dữ liệu đã có.
2. Chọn một tập khóa phổ biến đủ nhỏ, đúng phạm vi và còn hợp lệ.
3. Quyết định **readiness** có cần chờ warm-up hay chỉ nên chạy nền.
4. Thiết kế warm-up có **giới hạn đồng thời, tốc độ và thời gian**, tránh dồn tải nhiều replica.
5. Áp dụng cho Caffeine, Redis và Spring Cache; nhận diện tác động trong hệ thống cache L1/L2.
6. Đánh giá hiệu quả thực tế, kể cả chi phí tải, mức sử dụng của các mục được nạp và rủi ro dữ liệu cũ.

## 2. Hiểu đúng ba cách đưa dữ liệu vào cache

| Cơ chế | Khi nào kích hoạt? | Điểm mạnh | Rủi ro chính |
| --- | --- | --- | --- |
| **Lazy loading / cache-aside** | Request đọc bị cache miss | Chỉ lưu dữ liệu thực sự được hỏi | Độ trễ cao và dồn tải khi cache lạnh |
| **Preloading / warm-up** | Chủ động tại startup, trước chiến dịch hoặc sau sự kiện đã lên kế hoạch | Giảm miss của tập khóa dự đoán hot | Nạp nhầm khóa, chiếm dung lượng, quá tải nguồn |
| **Refresh** | Mục đã có cần lấy dữ liệu mới theo chính sách | Cải thiện độ mới, có thể giữ đường đọc ổn định | Refresh đồng loạt, kết quả mới đến muộn, lỗi nguồn |

**Nạp trước không đồng nghĩa refresh.** Warm-up thường xử lý cache chưa có dữ liệu hữu ích trong tiến trình hoặc thế hệ mới. Refresh xử lý một mục đã được lưu và cần nạp phiên bản mới. Một thao tác warm-up có thể kết hợp refresh, nhưng cần chỉ rõ mục tiêu: **làm ấm**, **làm mới**, hay **loại bỏ bản không còn hợp lệ**.

### "Cache lạnh" có nhiều cấp độ

```text
Trường hợp 1: Khởi động App A, Caffeine L1 mới => L1 lạnh.
Trường hợp 2: Redis L2 dùng chung vẫn còn dữ liệu hợp lệ => L2 ấm.
Trường hợp 3: Redis vừa restart không có dữ liệu => L2 lạnh.
Trường hợp 4: Deploy đổi schema/namespace từ v7 sang v8 => thế hệ v8 lạnh.
```

Trong trường hợp 1, warm-up L1 có thể lấy dữ liệu từ Redis L2 thay vì query database. Trong trường hợp 3, nếu mọi replica cùng đi thẳng tới database, tải nguồn có thể tăng mạnh. Trong trường hợp 4, việc giữ lại dữ liệu của v7 không giúp ích nếu ứng dụng mới chỉ đọc khóa của v8.

Vì vậy, trước khi viết code warm-up, phải biết **tầng nào đang lạnh** và **nguồn nào sẽ chịu chi phí nạp**.

## 3. Cái giá của cold start và ích lợi của hot-set

Giả sử mỗi giây API nhận 1.000 lượt đọc. Khi cache đã ấm, hit rate là 95%; trong thời gian đầu sau startup chỉ đạt 20%. Để dễ minh họa, giả sử mỗi miss tạo đúng một lượt đọc database:

```text
Cache đã ấm:
  1.000 x (1 - 0,95) = 50 DB read/giây

Cache lạnh:
  1.000 x (1 - 0,20) = 800 DB read/giây

Tăng tải theo giả định:
  800 / 50 = 16 lần
```

Số liệu **minh họa**, không phải benchmark của Caffeine hay Redis. Nếu lưu lượng tập trung vào một vài khóa hot và có single-flight, số lượt tải thực có thể thấp hơn số miss. Ngược lại, nếu nhiều replica không phối hợp, một khóa có thể được tải lặp lại ở từng replica.

Nạp trước đúng **tập khóa hot** có thể cải thiện giai đoạn này với chi phí thấp hơn nhiều so với việc nạp toàn bộ database. Tuy nhiên, nếu 200 khóa được chọn sai, warm-up chỉ chiếm bộ nhớ và tiêu tốn I/O mà không cải thiện hit rate của request thật.

### Mục tiêu không phải "đạt 100% cache đầy"

Định nghĩa thành công nên là:

- Các đường đọc quan trọng gặp ít miss hơn trong **cửa sổ khởi động**.
- Database/API nguồn **không vượt ngân sách tải** lúc nhiều instance cùng deploy.
- Mục được nạp **đúng phiên bản và đúng quyền truy cập**.
- Bộ nhớ dành cho warm-up không làm eviction các mục hữu ích hơn.
- Khi warm-up lỗi, ứng dụng có chính sách sẵn sàng, retry và fallback rõ ràng.

## 4. Chọn tập khóa phổ biến từ dữ liệu nào?

Một cache hữu ích thường có phân bố truy cập không đều: một nhóm nhỏ khóa nhận nhiều hit. Tập khóa cần pre-load có thể đến từ:

1. **Thống kê truy cập trong cửa sổ gần đây:** top-N theo số lượt đọc trong 15 phút, 1 giờ hoặc nhiều ngày tùy tính ổn định của sản phẩm.
2. **Dữ liệu nghiệp vụ được biết trước:** sản phẩm nổi bật, cấu hình phổ biến, menu chính, trang đích của chiến dịch sắp mở.
3. **Dữ liệu từ đợt vận hành trước:** tập hot keys được ghi nhận gần nhất và được lưu bền vững ở vị trí dành cho metadata.
4. **Độ đắt của lần miss:** một khóa được đọc ít hơn nhưng phải tính 500 ms có thể đáng warm hơn khóa có loader chỉ tốn 2 ms.
5. **Giá trị phục vụ ở thời điểm startup:** những khóa sẽ được yêu cầu ngay sau deploy khác với khóa phổ biến cả tuần nhưng không còn cần thiết.

**Không dùng danh sách toàn bộ khóa Redis như một cách đo độ phổ biến.** Sự tồn tại của khóa không cho biết tần suất truy cập thực; một số khóa có thể đã stale, gần hết hạn hoặc thuộc phiên bản cũ.

### 4.1. Top-N theo hit không phải lúc nào cũng tối ưu

Xét hai nhóm:

| Nhóm | Lượt đọc/phút | Chi phí tải từ nguồn | Kích thước lưu | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| A: cấu hình sản phẩm | 6.000 | 2 ms | 2 KiB | Hot nhưng miss khá rẻ |
| B: gợi ý danh mục | 500 | 180 ms | 30 KiB | Ít lượt hơn nhưng miss đắt |
| C: báo cáo hiếm | 10 | 2 s | 5 MiB | Miss đắt nhưng rất ít dùng |

Không có một thứ tự duy nhất luôn đúng. Một phương pháp xếp hạng minh họa:

```text
estimatedBenefit(K) =
    predictedRequestsDuringWarmupWindow(K)
    x probabilityOfMissWithoutWarmup(K)
    x expectedCostPerMiss(K)

priority(K) ≈ estimatedBenefit(K) / estimatedCacheBytes(K)
```

Công thức chỉ là **khung đánh giá**, không phải thuật toán eviction mặc định của Redis/Caffeine. Cần cân nhắc mức độ mới, thời gian nạp, phạm vi tenant, quota nguồn và khả năng một mục bị eviction ngay sau khi warm.

### 4.2. Hot set phải có nguồn cập nhật được

Ví dụ metadata:

```json
{
  "cacheRegion": "productDetails",
  "schemaGeneration": "v8",
  "generatedAt": "2026-12-05T00:00:00Z",
  "keys": ["SKU-42", "SKU-99", "SKU-120"],
  "sourceWindowMinutes": 60,
  "maxKeys": 200
}
```

Đây là cấu trúc **giả định** cho một manifest, không phải định dạng bắt buộc. Khi dùng manifest ở production cần xác thực nguồn, kiểm tra tuổi danh sách, giới hạn số khóa và version schema. Không sử dụng danh sách đã quá cũ mà không xem xét chiến dịch, phân bố người dùng hoặc cách tạo cache key đã thay đổi.

**Cảnh báo quyền truy cập:** Nếu kết quả còn phụ thuộc tenant, locale, currency hoặc quyền người dùng, khóa và danh sách warm phải biểu diễn đầy đủ bối cảnh. Không warm dữ liệu riêng tư của người dùng vào cache chia sẻ không đúng phân vùng chỉ để tăng hit rate.

## 5. Kích thước hot set: giới hạn bởi dung lượng và thời gian

Một chính sách warm-up thực tế thường có nhiều ngân sách:

| Ngân sách | Câu hỏi cần trả lời |
| --- | --- |
| **Số khóa tối đa** | Warm tối đa bao nhiêu khóa trong một instance/vùng? |
| **Dung lượng** | Tổng trọng số các mục warm có vừa RAM và giới hạn eviction? |
| **Thời gian** | Có bao nhiêu giây trước khi cần sẵn sàng phục vụ? |
| **Tải nguồn** | Database/API chịu được thêm bao nhiêu QPS? |
| **Concurrency** | Có bao nhiêu loader đồng thời trong một pod và toàn cụm? |
| **Tính mới** | Nếu danh sách/giá trị đổi, có cơ chế invalidation hay version nào? |
| **Tỷ lệ lỗi** | Có thể chấp nhận bao nhiêu mục nạp lỗi trước khi đánh dấu degraded? |

### Một phép tính kế hoạch

Giả sử warm **400 khóa**, mỗi lần tải trung bình **50 ms**, cho phép tối đa **8 loader đồng thời**:

```text
Thời gian tải lý tưởng nếu luôn dùng đủ 8 slot:
  400 x 0,05 giây / 8 = 2,5 giây

Công suất tải lý tưởng của một pod ở thời gian 50 ms:
  8 / 0,05 = 160 lần tải/giây
```

Đây chỉ là **ước lượng dưới giả định**: không tính queue, kết nối, khởi tạo JVM, dữ liệu có kích thước khác nhau, retry hay việc thời gian nguồn tăng khi quá tải. Nếu 6 pod khởi động đồng thời, đỉnh có thể lên tới khoảng `6 x 160 = 960` lượt tải/giây nếu chúng không chia sẻ kết quả/không có hạn mức cụm. Database chỉ chịu được 100 QPS warm-up thì **phải có rate limit hoặc quota toàn cụm**, dù 8 loader mỗi pod có vẻ ít.

**Concurrency limit khác rate limit:** giới hạn 8 tác vụ đang chạy không bảo đảm tốc độ khởi chạy dưới 100 request/giây nếu mỗi tác vụ hoàn tất rất nhanh. Cũng không nên để queue không giới hạn chỉ để mọi khóa được nạp bằng mọi giá.

## 6. Warm-up nằm ở đâu trong vòng đời khởi động?

Có ba cách:

| Cách | Readiness | Điểm mạnh | Đánh đổi |
| --- | --- | --- | --- |
| **Synchronous critical warm-up** | Chỉ ready sau khi nhóm tối quan trọng nạp xong hoặc đạt ngưỡng | Giảm miss ngay lúc nhận traffic | Startup lâu; nếu nguồn lỗi có thể không ready |
| **Asynchronous/background warm-up** | Ứng dụng có thể ready sớm; warm tiếp có giới hạn | Khả dụng nhanh hơn, không khóa deploy | Một phần request đầu vẫn miss |
| **Phân tầng critical + background** | Nhóm nhỏ quan trọng chặn readiness, phần còn lại chạy nền | Cân bằng độ trễ khởi động và độ phủ cache | Cần metric, deadline và điều phối hai pha |

Một quy trình ưu tiên:

```mermaid
flowchart TD
    A["Ứng dụng bắt đầu"] --> B["Kiểm tra cấu hình và nguồn metadata hot keys"]
    B --> C["Xác định critical hot set, giới hạn số lượng"]
    C --> D["Nạp nhóm critical với deadline và concurrency limit"]
    D --> E{"Đạt ngưỡng sẵn sàng?"}
    E -->|Có| F["Bật readiness nhận traffic"]
    E -->|Không| G["Theo chính sách: chưa ready hoặc degraded"]
    F --> H["Nạp nhóm background theo quota còn lại"]
    H --> I["Theo dõi hit rate, DB QPS, độ cũ và lỗi nạp"]
    G --> I
```

### 6.1. Liveness không phải readiness

- **Liveness** giúp xác định tiến trình còn sống hay đã kẹt; không nên lặp khởi động vô hạn chỉ vì một vài khóa warm bị lỗi.
- **Readiness** báo tiến trình có thể nhận traffic theo hợp đồng dịch vụ. Nếu dịch vụ chỉ hoạt động đúng khi một tập dữ liệu critical đã có và nguồn không đủ sức xử lý miss, readiness có thể phụ thuộc vào ngưỡng warm-up.
- **Startup probe** (nếu có trong hạ tầng) giúp tránh đánh giá sai một tiến trình cần thời gian khởi động dự kiến, nhưng không tự quyết định cache đã ấm.

Không có nguyên tắc rằng **mọi khóa trong hot set phải nạp xong thì mới ready**. Một ứng dụng có đường đọc lazy fallback an toàn có thể sẵn sàng dù 20% mục chưa warm. Chính sách phụ thuộc SLO, chi phí miss và khả năng nguồn dữ liệu.

### 6.2. Đặt deadline cho từng pha

```text
Startup tổng: tối đa 30 giây theo ngân sách triển khai
Critical warm: ngân sách tối đa 5 giây
Background warm: chạy sau ready, không quá 2 phút
Mỗi lần nạp nguồn: timeout theo client/driver, ví dụ 500 ms
Queue wait: không vượt phần deadline còn lại
```

Các số là minh họa; không dùng như cấu hình chuẩn chung. Nếu warm chậm hơn dự kiến, phải có đường dừng hoặc degraded hợp lệ, không để một future treo khiến pod mãi không nhận traffic.

## 7. Thuật toán warm-up có kiểm soát

Một thiết kế thường gồm hai nguồn vào: danh sách khóa được ưu tiên và một loader có khả năng kiểm soát thời gian.

```text
warmUp(region, manifest, startupBudget):
    validateRegionAndGeneration(manifest)
    keys = deduplicateAndRank(manifest.keys)
    keys = takeAtMost(keys, maxWarmKeys)
    keys = filterByTenantScopeAndCurrentRules(keys)

    for each key while within budget:
        if cache has valid entry:
            markAlreadyWarm(key)
            continue

        // Single-flight để gộp với request thật nếu cùng khóa
        flight = getOrCreateFlight(key)
        if new flight:
            admitWithBoundedQueueAndSourceQuota(flight)
        waitOrObserveWithinDeadline(flight)

    recordLoadedSkippedFailedAndLatency()
    cancelQueuedWorkPastDeadline()
    doNotPublishResultsFromOldGeneration()
```

**Các điểm không thể bỏ qua:**

1. **Kiểm tra cache trước khi nạp:** tránh đọc lại các khóa Redis/Caffeine đã có giá trị hợp lệ.
2. **Giới hạn số khóa và deduplicate:** danh sách có 10.000 bản lặp cùng SKU không được biến thành 10.000 request.
3. **Giới hạn tải nguồn:** warm-up phải dùng chung hoặc được phân bổ từ hạn mức truy vấn, tránh cạnh tranh quá mức với traffic thực.
4. **Timeout ở nguồn:** timeout của future không nhất thiết dừng JDBC/HTTP call; cần timeout driver và cleanup thật.
5. **Ngăn stale fill:** nếu nguồn thay đổi/invalidate trong lúc warm, kết quả nạp cũ không được ghi đè giá trị mới.
6. **Phân biệt lỗi:** không tìm thấy bản ghi đã được xác minh khác với timeout/lỗi mạng; không cache lỗi tạm như “not found”.

### Tránh warm-up làm tắc các request thật

Nếu warm-up dùng hết mọi slot truy vấn, request người dùng có thể chờ trong hàng đợi sau các việc nạp không khẩn cấp. Có thể dành ngân sách cho traffic thật, ưu tiên các flight mà request thật đã tham gia, hoặc giảm concurrency warm-up khi `source_qps`/p95 của nguồn vượt ngưỡng.

## 8. Caffeine: nạp trước cache cục bộ trong Java

Caffeine là cache **trong JVM**. Sau mỗi lần tạo cache mới khi khởi động một process, dữ liệu trong cache đó bắt đầu ở trạng thái chưa có mục; nó không tự nhận bộ nhớ RAM của JVM trước hay của pod khác.

Một ví dụ có thể đặt trong lớp Java với bean và repository tương ứng:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class ProductCacheConfiguration {
    @Bean
    Cache<String, ProductDto> productLocalCache() {
        return Caffeine.newBuilder()
            .maximumSize(5_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();
    }
}
```

Sử dụng `ApplicationRunner` để warm một nhóm khóa **nhỏ, được quản lý và có giới hạn**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;
import java.util.List;

@Component
class ProductHotKeyWarmup implements ApplicationRunner {
    private final Cache<String, ProductDto> productLocalCache;
    private final ProductRepository repository;

    ProductHotKeyWarmup(Cache<String, ProductDto> productLocalCache,
                        ProductRepository repository) {
        this.productLocalCache = productLocalCache;
        this.repository = repository;
    }

    @Override
    public void run(ApplicationArguments args) {
        // Ví dụ: chỉ nhóm critical nhỏ, danh sách cần lấy từ nguồn tin cậy.
        List<String> hotSkus = List.of("SKU-42", "SKU-99", "SKU-120");

        for (String sku : hotSkus) {
            try {
                // get(key, loader) tránh tính toán trùng cùng khóa
                // trong phạm vi cache này theo hợp đồng của Caffeine.
                productLocalCache.get(sku, repository::findBySku);
            } catch (RuntimeException loadFailure) {
                // Không giấu lỗi: ghi metric/log và áp chính sách readiness.
                // Ví dụ không throw để các khóa khác tiếp tục được thử.
            }
        }
    }
}
```

**Đây là đoạn minh họa nhỏ**, không phải quy trình warm-up production đã giải quyết mọi lỗi: `ProductDto`, `ProductRepository`, các timeout truy vấn, ghi log, bộ đếm lỗi và chính sách readiness cần được bổ sung theo dự án.

Lưu ý:

- `ApplicationRunner` có thể chạy trong giai đoạn khởi động Spring Boot và việc làm đồng bộ ở `run` có thể kéo dài startup. Chỉ dùng cách trực tiếp này cho tập nhỏ và nguồn có timeout; với tập lớn, dùng worker background bounded và tín hiệu readiness được quản lý tường minh.
- `get(key, mappingFunction)` trên Caffeine giúp tính toán/nạp theo khóa trong phạm vi cache; **không phải khóa phân tán** cho nhiều pod.
- `maximumSize(5_000)` giới hạn số mục, nhưng không bảo đảm giữ mọi mục đã warm khi workload về sau thay đổi. Eviction vẫn xảy ra.
- `expireAfterWrite(10 phút)` tính tuổi từ lần ghi. **Warm trước quá lâu** có thể làm mục gần hết TTL ngay lúc bắt đầu nhận request. Cần quan sát khoảng cách giữa nạp và phục vụ.
- Nếu loader trả `null` cho khóa không tồn tại, Caffeine không lưu một giá trị null như mục cache thông thường; thiết kế negative caching riêng nếu nghiệp vụ cần.

### Tại sao không nạp toàn bộ bằng vòng lặp không giới hạn?

Khi danh sách có hàng chục nghìn khóa, vòng lặp đồng bộ sẽ kéo dài startup và có thể chạm timeout triển khai. Chuyển sang `ExecutorService` **không có giới hạn queue** cũng nguy hiểm: chỉ đổi thời gian chờ thành đống future đang giữ RAM. Hãy dùng semaphore/bounded executor, giới hạn số mục, deadline và chính sách từ chối công việc background.

## 9. Spring Cache: warm đúng provider và không lệ thuộc self-invocation

Spring Cache cung cấp lớp trừu tượng với `@Cacheable`, `CacheManager` và tên vùng cache. Nếu ứng dụng có phương thức:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto getProduct(String sku) {
    return repository.findBySku(sku);
}
```

có hai cách nạp trước:

**Cách A — gọi phương thức qua Spring proxy hợp lệ:** Từ một bean khác, gọi bean service có `@Cacheable` để hệ thống đi qua interceptor. Khi miss, phương thức được chạy và provider cập nhật cache. **Tự gọi `this.getProduct(sku)` trong cùng bean** thường không qua proxy ở chế độ Spring proxy mặc định, nên có thể không cache.

**Cách B — ghi qua cache API tường minh** nếu muốn kiểm soát:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

Cache products = cacheManager.getCache("products");
if (products != null) {
    String sku = "SKU-42";
    if (products.get(sku) == null) {
        ProductDto value = repository.findBySku(sku);
        if (value != null) {
            products.put(sku, value);
        }
    }
}
```

Đây là ví dụ logic; thực tế cần đặt trong bean/method phù hợp. **Check-then-put không nguyên tử**, nên với nhiều loader/reader cạnh tranh cần single-flight, version/fence hoặc cơ chế kiểm soát phù hợp. Nếu dùng `TransactionAwareCacheManagerProxy`, thao tác `put` có thể được hoãn khi có transaction đang hoạt động; cần kiểm tra ranh giới commit, không dùng warm-up để publish dữ liệu chưa commit.

### Bẫy trong vòng đời Spring

Không nên thực hiện số lượng lớn truy vấn mạng tại `@PostConstruct`: lúc này các bean, proxy, transaction, kết nối và readiness có thể chưa ở trạng thái thích hợp cho quy trình warm-up dài. `ApplicationRunner`, `ApplicationReadyEvent` hoặc một coordinator chuyên trách có thể phù hợp hơn tùy điều kiện; **event startup không tự bảo đảm ứng dụng chưa có request** và listener chạy async không mặc nhiên chặn readiness. Nếu readiness phải phụ thuộc warm-up, hãy thiết kế tín hiệu readiness rõ ràng và kiểm thử trong môi trường triển khai.

**Backend quyết định phạm vi:** với Spring Cache dùng Caffeine, một lời gọi warm thường làm ấm cache trong JVM đó. Với Spring Cache dùng Redis, dữ liệu được đưa vào Redis dùng chung, nên một pod có thể đã warm thay nhiều pod nếu chúng dùng cùng namespace và version.

## 10. Redis: kiểm tra vùng chung trước khi nạp

Trong Redis, các khóa có thể tồn tại trước khi một instance ứng dụng mới khởi động. Khác với Caffeine trong RAM, **Redis dùng chung có thể đã ấm**; không nên cứ startup lại xóa Redis rồi nạp từ database.

Ví dụ cấu trúc namespace:

```text
productDetails:v8:SKU-42
productDetails:v8:SKU-99
productDetails:v8:SKU-120
```

Một số lệnh Redis minh họa:

```redis
# Kiểm tra nhanh một số khóa đã biết trong manifest.
MGET productDetails:v8:SKU-42 productDetails:v8:SKU-99

# Chỉ ví dụ đặt giá trị có TTL sau khi đã nạp/kiểm tra nguồn.
SET productDetails:v8:SKU-120 "{\"sku\":\"SKU-120\",\"version\":11}" EX 300

# Quan sát TTL của một khóa.
TTL productDetails:v8:SKU-120
```

Những lệnh này **không tạo một thuật toán warm-up nguyên tử**: có thể có writer đổi dữ liệu sau lúc đọc nguồn nhưng trước `SET`. Nếu nghiệp vụ yêu cầu không ghi dữ liệu cũ lên cache, cần bảo vệ bằng version/generation và so sánh-ghi nguyên tử hoặc cơ chế thiết kế tương đương. Khi dùng TTL, hãy đảm bảo giá trị và thời gian sống được đặt theo cùng chính sách.

### 10.1. Pipeline và bulk loading

Nếu tập khóa có kích thước lớn, có thể **pipeline** các thao tác kiểm tra/ghi Redis để giảm round trip, đồng thời tải dữ liệu nguồn theo lô khi repository hỗ trợ. Nhưng:

- Pipelining chỉ thay đổi cách truyền nhiều lệnh Redis, **không tự gộp truy vấn SQL** hoặc bảo đảm kết quả của cả lô được commit nguyên tử.
- Không gửi batch không giới hạn; kích thước lô và số lệnh đang chờ phải nằm trong ngân sách CPU/memory/network.
- `MGET` phù hợp với các khóa dạng string và danh sách khóa đã biết; Redis Cluster cần xét quy tắc hash slot cho các thao tác nhiều khóa.
- Không dùng `KEYS productDetails:*` trên Redis chịu tải cao để đoán hot set; `SCAN` nếu cần duyệt dữ liệu cho tác vụ quản trị cũng **không cung cấp thứ hạng độ phổ biến** và có thể tốn I/O.
- Tránh ghi đè một giá trị mới hợp lệ bằng kết quả nạp cũ chỉ vì vòng warm-up chạy sau; chọn chiến lược kiểm tra phiên bản phù hợp.

### 10.2. Một pod warm Redis, nhiều pod dùng chung

Nếu 10 pod cùng một Redis namespace, việc mỗi pod tải lại 500 khóa từ database là có thể tạo **5.000 lượt đọc** thay vì 500, ngay cả khi dữ liệu đích giống nhau. Một số hướng giải quyết:

1. Chỉ một coordinator hoặc job riêng warm tầng Redis L2, các pod khác kiểm tra/read L2.
2. Dùng single-flight/lock phân tán theo khóa với deadline và kiểm tra token khi unlock; không nhầm lock với phiên bản dữ liệu.
3. Dùng hạn mức warm-up toàn cụm (QPS/concurrency), kể cả khi mỗi pod có limit cục bộ.
4. Nạp L1 riêng từng pod từ **Redis đã ấm** thay vì dồn toàn bộ tới database.

Một **distributed lock có TTL** không tự dừng công việc của owner khi lease hết hạn. Owner cũ có thể trả dữ liệu muộn rồi ghi đè bản mới; cần version/fencing nếu hợp đồng nhất quán yêu cầu.

## 11. Cache hai tầng: trình tự warm L2 rồi L1

Với mô hình:

```mermaid
flowchart LR
    A["App A: Caffeine L1"] --> R["Redis L2"]
    B["App B: Caffeine L1"] --> R
    R --> D["Database"]
    W["Warm-up coordinator"] --> R
```

Một thứ tự hợp lý trong nhiều trường hợp:

1. **Xác nhận Redis L2 có đúng namespace/schema version.**
2. Coordinator nạp những khóa critical còn thiếu vào L2, có giới hạn tải.
3. Mỗi pod dùng L2 để warm một tập nhỏ L1, tránh mỗi pod trực tiếp truy vấn database.
4. Chỉ mở readiness theo hợp đồng của từng pod; nhóm background có thể nạp sau.
5. Khi nguồn cập nhật, phát invalidation/version tới **cả L1 và L2** theo cách hệ thống cam kết.

**Không bắt buộc L2 phải được nạp hết** mới được warm L1. Nếu Redis không truy cập được, có thể lựa chọn fail readiness, degrade sang đọc DB với giới hạn hoặc bỏ warm tùy yêu cầu. Điều không nên làm là âm thầm bypass giới hạn rồi để 10 pod đồng loạt đọc nguồn.

### Rolling deploy khác restart toàn cụm

- **Rolling deploy:** có thể giữ một số pod cũ đang phục vụ và Redis L2 vẫn ấm; pod mới warm từ nguồn chung có kiểm soát, rollout từng đợt.
- **Restart toàn cụm hoặc đổi namespace:** nhiều cache cùng lạnh; nguy cơ dồn tải lớn hơn, nên dùng job warm riêng, canary và hạn mức toàn cụm.
- **Scale-out đột biến:** nhiều pod mới có L1 lạnh cùng lúc; nếu mỗi pod warm 1.000 khóa, số lượt đọc L2 tăng theo pod. Ngay cả Redis không cần DB read, vẫn có thể chịu quá tải mạng/CPU.

Không suy rằng "startup warm hoàn tất trên App A" đồng nghĩa mọi pod hoặc mọi vùng cache đã sẵn sàng.

## 12. TTL, eviction và invalidation trong thời gian warm

Nạp một giá trị vào cache chỉ hữu ích nếu nó **còn hợp lệ** khi được dùng.

### 12.1. TTL bắt đầu trước thời điểm traffic

Nếu `expireAfterWrite = 60s` và warm một khóa tại `t = 0s`, nhưng vì startup kéo dài nên ứng dụng chỉ nhận traffic tại `t = 70s`, mục ấy đã hết hạn. Mục tiêu warm-up mất tác dụng.

Giải pháp có thể là nạp nhóm critical gần thời điểm ready hơn, đặt TTL phù hợp yêu cầu độ mới hoặc dùng refresh đúng cách. **Không tăng TTL chỉ để giữ cache ấm nếu dữ liệu không được phép cũ như vậy.**

### 12.2. Eviction có thể loại mục vừa nạp

Nếu Caffeine giới hạn 5.000 mục mà warm-up cố đưa 20.000 mục vào, các mục bị loại theo chính sách sức chứa. Việc nạp quá nhiều làm tăng CPU/DB QPS nhưng không bảo đảm hit rate cao hơn. Hãy chọn hot set phù hợp giới hạn **số mục hoặc trọng số**; nếu giá trị kích thước khác nhau, cần ước lượng bộ nhớ theo miền dữ liệu.

### 12.3. Invalidation có thể xảy ra trong khi đang nạp

```mermaid
sequenceDiagram
    participant P as Preloader
    participant DB as Database
    participant W as Writer
    participant C as Cache
    P->>DB: SELECT K
    DB-->>P: V10
    Note over P: Tạm dừng trước PUT
    W->>DB: UPDATE K = V11, COMMIT
    W->>C: INVALIDATE K
    C-->>W: ACK
    P->>C: PUT K = V10
    Note over C: Warm-up ghi trở lại giá trị cũ
```

Đây là **stale fill**: preloader cũng là một loader và có thể tham gia cuộc đua với update/invalidation. Không ngoại lệ chỉ vì preloader chạy tại startup. Các cách bảo vệ:

- Gắn phiên bản nguồn với giá trị và chỉ cho publish khi version đáp ứng ngưỡng đã biết.
- Dùng generation/epoch cho namespace; preloader ghi vào thế hệ đã ghi nhớ, không ghi vào thế hệ mới sau invalidate.
- Thực hiện kiểm tra version/generation **nguyên tử với thao tác ghi** trong phạm vi cache cần bảo vệ; nếu kiểm tra rồi PUT ở hai bước rời rạc, invalidate có thể chen vào giữa.
- Có chiến lược nạp lại hoặc bỏ kết quả nếu phát hiện phiên bản đã thay đổi.

Nếu cache không có fence/version, hãy thừa nhận hệ thống chỉ có mức nhất quán cuối cùng theo TTL/retry phù hợp nghiệp vụ, thay vì khẳng định warm-up cho ra dữ liệu mới nhất.

## 13. Warm-up có làm tăng tải thay vì giảm tải không?

Có, nếu:

- Nạp quá nhiều khóa mà ít request thật dùng đến.
- Mỗi pod làm cùng một đợt tải nguồn, không kiểm tra cache chia sẻ.
- Không có giới hạn đồng thời/rate limit, hoặc job warm có ưu tiên cao hơn traffic đang phục vụ.
- Manifest đã lỗi thời, chứa key sai bối cảnh hoặc phiên bản cache.
- Warm-up tự động retry lỗi với tần suất cao và tạo retry storm.
- Vừa warm xong thì TTL hết hạn, eviction loại mục, hoặc deploy đổi generation một lần nữa.

### Phân biệt các đường đọc dữ liệu

```text
Request thật ─┐
               ├─> shared source loader budget ─> Database/API
Warm-up job ──┤
Refresh job ──┘
```

Nếu warm và refresh dùng một executor không giới hạn còn request thật bị giới hạn ở đường khác, nguồn vẫn có thể quá tải. Nên giám sát **tất cả** đường tải dữ liệu, không chỉ cache miss trên HTTP endpoint.

### Retry khi warm lỗi

Các lỗi có thể được phân loại:

| Kết quả | Cách xử lý tham khảo |
| --- | --- |
| **Khóa không tồn tại đã xác nhận** | Bỏ qua hoặc negative-cache với TTL riêng nếu cần |
| **Timeout/lỗi mạng tạm** | Retry hữu hạn, exponential backoff + jitter, giữ deadline tổng |
| **DB quá tải hoặc circuit open** | Dừng/giảm warm; không ép nguồn chạy thêm |
| **Dữ liệu sai schema/version** | Không publish, báo lỗi cấu hình và sửa manifest |
| **Không đủ dung lượng cache** | Giảm hot set, ưu tiên critical, kiểm tra eviction |
| **Preloader bị dừng do deploy/scale-down** | Dọn tác vụ/connection; không để owner cũ ghi muộn vào thế hệ mới |

**Không coi timeout là “khóa không tồn tại”.** Lưu kết quả lỗi tạm dưới dạng dữ liệu negative cache có thể khiến người dùng không thấy sản phẩm thật trong suốt TTL.

## 14. Đo hiệu quả sau startup

Đánh giá warm-up cần cả **chất lượng chọn khóa** lẫn **giá thành nạp**:

| Chỉ số | Câu hỏi |
| --- | --- |
| `warmup_candidates_total` | Có bao nhiêu khóa nằm trong danh sách ứng viên? |
| `warmup_loaded_total` / `already_present_total` | Bao nhiêu mục thực sự được tải, bao nhiêu đã có cache? |
| `warmup_failed_total` / `skipped_total` | Bao nhiêu khóa lỗi, bị giới hạn hoặc không phù hợp? |
| `warmup_duration_ms` | Startup bị kéo dài bao lâu? |
| `warmup_source_qps` / `db_active_connections` | Warm-up gây tải nguồn đến mức nào? |
| `warmup_inflight_loads` / `queue_depth` | Có vượt limit hay tích tụ queue? |
| `warmup_key_used_total` | Bao nhiêu mục preloaded thực sự được request đọc sau ready? |
| `cold_start_cache_hit_rate` | Hit rate của 1, 5, 15 phút đầu thay đổi thế nào? |
| `api_latency_p95_p99` | Người dùng có giảm độ trễ đuôi không? |
| `cache_evictions_after_warmup` | Có mục warm bị đẩy ra nhanh vì thiếu bộ nhớ? |
| `stale_values_served` / `version_mismatch` | Có nạp hoặc trả dữ liệu cũ vượt giới hạn không? |
| `readiness_delay_ms` | Warm-up có làm trì hoãn phục vụ hoặc rollout không? |

Các tên metric là **gợi ý thiết kế**, không phải metric mặc định có sẵn trong Caffeine, Redis hoặc Spring Cache. Đừng dùng từng `cacheKey` làm label time series; số lượng khóa có thể gây cardinality cực cao.

### Tỷ lệ mục được warm thật sự có ích

Giả sử nạp trước 250 khóa, nhưng trong 5 phút đầu sau ready chỉ có 75 khóa trong số đó được đọc:

```text
warmup_useful_key_ratio = 75 / 250 = 30%
```

30% không tự kết luận tốt hay xấu: 75 khóa đó có thể chiếm 95% traffic. Phải kết hợp **lượt request được phục vụ nhanh hơn**, **lần đọc nguồn tránh được**, **chi phí preload** và **dung lượng**. Một tập khóa ít nhưng rất hot thường tốt hơn một tập lớn mà hầu như không ai truy cập.

### So sánh trước/sau một cách công bằng

Khi đánh giá, giữ tương đương các điều kiện như số pod, lưu lượng, data set, thời gian nguồn và cấu hình cache. So sánh:

1. Cold start **không warm-up**.
2. Chỉ warm **critical hot set**.
3. Warm critical + background có hạn mức.

Quan sát hit rate và p95/p99 trong **cửa sổ startup**, không chỉ số trung bình cả ngày vì dữ liệu cache lạnh có thể chỉ ảnh hưởng vài phút.

## 15. Kiểm thử warm-up

### 15.1. Đúng danh sách và phạm vi

```text
Manifest:
  [SKU-42, SKU-42, SKU-99, key bị sai tenant]

Assert:
  Khóa SKU-42 được deduplicate.
  Khóa sai tenant không được nạp vào cache chia sẻ.
  Tổng khóa không vượt maxWarmKeys.
  Khóa/namespace đúng schema generation.
```

### 15.2. Không dồn tải khi nhiều pod khởi động

```text
Khởi động giả lập 8 instance cùng lúc.
Nguồn dữ liệu được giữ chậm bằng test latch.

Assert:
  Mỗi instance không vượt local concurrency.
  Toàn cụm không vượt quota nguồn đã công bố.
  Các pod dùng chung Redis không truy vấn DB trùng vô hạn.
  Queue và thời gian chờ có giới hạn.
```

### 15.3. Readiness và lỗi nạp

```text
Nhóm critical có 10 khóa; 1 khóa lỗi timeout.

Assert:
  Warm-up kết thúc hoặc chuyển trạng thái theo deadline.
  Readiness theo đúng ngưỡng: chưa ready hoặc degraded.
  Không treo startup vô hạn.
  Các request thật vẫn có đường lỗi/fallback đã định nghĩa.
```

### 15.4. Invalidation trong lúc preloading

```text
Preloader đọc DB được V10, dừng trước khi ghi cache.
Writer COMMIT V11, INVALIDATE K và tăng generation.
Preloader tiếp tục cố publish V10.

Assert:
  Cache không lùi về V10 nếu hệ thống cam kết chặn stale fill.
  Kết quả nạp cũ bị bỏ hoặc ghi vào namespace không còn đọc.
```

### 15.5. Caffeine L1 và Redis L2

```text
App A và App B dùng Caffeine L1 riêng, Redis L2 chung.
Warm L2 rồi warm L1 của App A.

Assert:
  L2 có mục đúng và App A hit L1.
  App B không tự hit L1 nếu chưa warm trong JVM của B.
  App B có thể lấy từ L2 (nếu kiến trúc cấu hình như vậy).
  Invalidation nguồn được phản ánh ở cả hai tầng theo hợp đồng.
```

### 15.6. Eviction và TTL

- Nạp số khóa gần bằng/sát giới hạn cache; xác minh mục hot không bị loại hàng loạt do tập warm quá rộng.
- Dùng đồng hồ giả để kiểm tra mục hết TTL sau thời điểm ghi, không phải sau thời điểm readiness.
- Thử deploy rolling, scale-out đồng thời và tình huống Redis/DB tạm không khả dụng.
- Thử job warm bị cancel/timeout: không còn future, queue item, connection hoặc lock bị treo vượt hạn mức.

## 16. Checklist triển khai

- [ ] Đã xác định **vùng/tầng cache cần làm ấm**: Caffeine L1, Redis L2 hay cả hai.
- [ ] Tập khóa được lấy từ **nguồn metadata đáng tin**, có tuổi, generation và giới hạn số mục.
- [ ] Khóa đúng tenant/locale/currency/quyền truy cập; không làm lẫn dữ liệu người dùng.
- [ ] Có **critical set** nhỏ và chính sách readiness theo SLO, không chờ mọi khóa vô hạn.
- [ ] Warm-up/background và request thật cùng tuân thủ **ngân sách tải nguồn**.
- [ ] Có timeout thực ở JDBC/HTTP client, bounded queue, giới hạn đồng thời và rate limit cần thiết.
- [ ] Các pod không vô tình cùng nạp trùng mọi khóa xuống database.
- [ ] Có TTL, eviction, invalidation và version/fence phù hợp để ngăn nạp giá trị cũ.
- [ ] Có chỉ số warm loaded/failed/skipped/used và cold-start p95/p99.
- [ ] Có thử nghiệm cold start, restart Redis, rolling deploy, scale-out và nguồn lỗi.

## 17. Tự kiểm tra

**Câu 1.** Vì sao cache-aside có thể tạo đợt truy vấn database đột biến khi Caffeine của nhiều pod vừa khởi động?

**Câu 2.** Một cache Redis L2 vẫn có đầy đủ khóa hợp lệ nhưng Caffeine L1 vừa restart. Có nhất thiết phải query lại database để warm L1 không?

**Câu 3.** Một app warm 400 khóa, mỗi lần tải trung bình 50 ms, 8 loader đồng thời. Thời gian tải lý tưởng xấp xỉ là bao nhiêu? Vì sao con số này chưa phải cam kết thời gian startup?

**Câu 4.** Nếu 6 pod cùng có concurrency limit 8, tại sao giới hạn cục bộ chưa đủ khi database chỉ cho 100 lượt warm/giây?

**Câu 5.** Vì sao gọi `this.getProduct(sku)` bên trong cùng bean chứa `@Cacheable` có thể không warm đúng cache trong Spring?

**Câu 6.** Preloader tải `V10`, writer commit `V11` và invalidate, sau đó preloader mới PUT `V10`. Lỗi gì đã xảy ra và giải pháp theo nguyên tắc là gì?

**Câu 7.** Warm 250 khóa nhưng chỉ 75 khóa được dùng trong 5 phút đầu. Tỷ lệ mục có ích là bao nhiêu? Vì sao không thể dựa vào tỷ lệ ấy một mình để đánh giá?

**Câu 8.** Vì sao `expireAfterWrite` có thể làm một mục warm sớm hết hạn trước lúc ứng dụng bắt đầu nhận traffic?

**Đáp án gợi ý:**

1. Vì L1 của từng JVM lạnh; nhiều miss đồng thời và loader riêng giữa các pod có thể cùng đọc nguồn.
2. Không. Có thể nạp từ Redis L2 đã ấm, nếu giá trị/namespace/version phù hợp.
3. Khoảng `400 x 0,05 / 8 = 2,5 giây` trong giả định lý tưởng; thực tế còn queue, độ biến động I/O, retry và cạnh tranh.
4. Tối đa 48 loader cùng chạy và tốc độ khởi chạy có thể cao hơn ngân sách; cần thêm rate/cluster quota.
5. Self-invocation có thể bypass Spring proxy, khiến interceptor `@Cacheable` không chạy. Gọi qua bean proxy khác hoặc CacheManager đúng vùng.
6. **Stale fill**; dùng version/generation và kiểm tra nguyên tử tại điểm publish, hoặc loại kết quả cũ.
7. **30%**; cần tính cả lượt hit được cải thiện, chi phí tải, độ trễ và kích thước dữ liệu.
8. TTL bắt đầu theo mốc ghi vào cache; nếu startup/queue kéo dài, deadline có thể đến trước khi traffic bắt đầu.

**Kết luận:** Trong **DATA_CACHING**, nạp trước tập khóa phổ biến khi khởi động là cách làm giảm **cold-start misses**, chứ không phải mục tiêu nạp đầy cache bằng mọi giá. Một quy trình hiệu quả phải chọn đúng hot set, phân biệt L1/L2, gắn với readiness hợp lý, giới hạn tải nguồn trên từng pod và toàn cụm, và bảo vệ tính mới khi nguồn thay đổi. Thành công được đo bằng **độ trễ người dùng và tải database thực sự giảm**, không chỉ số mục đã đưa vào cache.
