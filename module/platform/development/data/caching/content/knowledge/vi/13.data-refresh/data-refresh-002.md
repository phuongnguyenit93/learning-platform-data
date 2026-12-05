# Làm mới theo lịch và làm mới theo lượt truy cập

> **Chương:** Làm mới dữ liệu  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Lựa chọn thời điểm và cơ chế nạp lại cache để giữ độ trễ đọc thấp, hạn chế tải database/upstream, kiểm soát độ mới và không vượt ngân sách dung lượng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **làm mới theo lịch** (*scheduled/proactive refresh*) với **làm mới theo lượt truy cập** (*access-triggered/lazy refresh*).
2. Phân biệt refresh với **expire**, **cache miss load**, **prefetch**, **invalidate** và **expire-after-access**.
3. Thiết kế các timeline cho hot key, cold key và key bị cập nhật giữa hai lần refresh.
4. Chọn chính sách theo độ nóng của key, chi phí load, số lượng key, hợp đồng độ mới và topology cache.
5. Dùng Caffeine, Redis và Spring Cache theo đúng khả năng của provider; tránh giả định một cron hay một annotation tự giải quyết nhất quán phân tán.
6. Thêm jitter, giới hạn tải, chống nạp trùng, retry, version/generation và cơ chế quan sát để tránh cache avalanche, stampede và dữ liệu cũ được ghi trở lại.

## 1. Vì sao phải chủ động quyết định cách làm mới?

Cache giúp giảm độ trễ và tải nguồn nhờ tái sử dụng giá trị đã nạp. Tuy nhiên, giá trị đó có thể cũ sau khi nguồn thay đổi. Nếu chỉ để mọi key tự hết TTL rồi nạp lại khi có request, một số hot key tạo cache miss đáng kể, còn nhiều key hết hạn gần nhau có thể làm DB quá tải.

Có hai câu hỏi độc lập:

- **Khi nào cache nên thử nạp bản mới?** Đến một mốc định kỳ hay chỉ khi có request quan tâm?
- **Trong lúc nạp, người đọc nhận gì?** Giá trị cũ trong giới hạn cho phép, đợi dữ liệu mới, một fallback hợp lệ hay lỗi?

Làm mới theo lịch và theo lượt truy cập chủ yếu trả lời **câu hỏi thứ nhất**. Chúng không tự tạo một hợp đồng nhất quán, cũng không quyết định tuyệt đối việc người đọc được phục vụ stale.

**Ví dụ xuyên suốt:** dịch vụ danh mục có key `catalog:{tenantId}:{locale}`, nhiều người dùng đọc trong ngày; database là nguồn có thẩm quyền. Cập nhật danh mục có thể xảy ra bất cứ lúc nào, còn mỗi lần load mất 80–250 ms.

## 2. Định nghĩa chính xác hai chiến lược

### 2.1. Làm mới theo lịch (scheduled refresh)

Một tác nhân chạy theo chu kỳ, lịch cron hoặc một hàng đợi tác vụ và **chủ động** lấy bản mới cho các key đã chọn, không đợi người dùng truy cập đúng key ấy.

```text
Scheduler / refresh coordinator
      |
      +-- đến lịch cho key K
                |
                +-- kiểm tra điều kiện và ngân sách tải
                +-- đọc nguồn / tính lại giá trị
                +-- kiểm tra revision/generation
                +-- publish cache mới hoặc giữ bản cũ theo policy
```

Ví dụ: cứ 5 phút thử làm mới 500 danh mục được truy cập nhiều nhất, nhưng rải công việc trong 5 phút thay vì bắt đầu cùng một giây.

**Điểm mạnh:** key nóng có cơ hội chứa bản mới trước khi request kế tiếp; có thể tránh những miss đắt tiền trong giờ cao điểm.

**Chi phí:** có thể nạp những key không còn được đọc, tiêu tốn DB QPS, CPU, network và memory; nếu job chạy tại mọi replica không có điều phối, cùng key có thể bị nạp nhiều lần.

### 2.2. Làm mới theo lượt truy cập (access-triggered refresh)

Một entry được đánh dấu **đủ điều kiện refresh** khi đạt tuổi định trước, nhưng **lượt truy cập tiếp theo** mới kích hoạt việc tải lại.

```text
Request -> cache.get(K)
             |
             +-- hit, chưa đến ngưỡng refresh -> trả bản hiện tại
             |
             +-- hit, đã đến ngưỡng refresh
                      -> kích hoạt/dùng chung refresh
                      -> trả bản cũ theo provider/policy nếu được phép
                      -> khi load hoàn tất, publish bản mới hợp lệ
             |
             +-- miss/expired -> xử lý load theo đường miss
```

Cách này tập trung chi phí vào các key **được dùng trở lại**, tránh làm mới hàng loạt key lạnh. Tuy nhiên, nếu không có lượt truy cập, entry có thể không được refresh; **lượt đầu tiên sau ngưỡng** có thể vẫn thấy giá trị cũ.

### 2.3. Chúng không phải hai phương án loại trừ nhau

Một hệ thống có thể:

- Refresh theo lịch cho 1.000 hot key quan trọng.
- Refresh theo lượt truy cập cho các key ít nóng hơn.
- Để key lạnh hết TTL và nạp lại khi có nhu cầu.
- Invalidate ngay sau source update cho những nhóm dữ liệu có yêu cầu độ mới nghiêm ngặt.

Chiến lược tốt thường là **theo nhóm dữ liệu hoặc theo mức độ hotness**, chứ không áp một lựa chọn cho mọi key.

## 3. Các thuật ngữ dễ nhầm

| Cơ chế | Kích hoạt | Có thể làm gì khi không có request? | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Scheduled refresh** | Cron/fixed delay/queue | Có, nếu scheduler và worker chạy | Tạo tải nguồn ngay cả khi key không được đọc |
| **Access-triggered refresh** | Lượt truy cập sau khi đủ tuổi | Thường không | Lượt đầu sau ngưỡng có thể nhận stale |
| **Load on cache miss** | Cache không có giá trị hợp lệ | Không, trừ khi có prefetch riêng | Không phải refresh một entry còn dùng được |
| **Expire-after-write** | Tuổi kể từ lúc ghi/nạp | Không tự nạp dữ liệu mới | Quyết định entry còn hiệu lực theo TTL |
| **Expire-after-access** | Khoảng idle từ lần truy cập hợp lệ | Không tự nạp bản mới | Hot key có thể sống lâu dù nguồn đã đổi |
| **Refresh-after-write** | Đạt tuổi refresh, sau đó theo semantics provider | Có thể chỉ kích hoạt khi được đọc | Không đồng nghĩa expire |
| **Invalidate** | Ghi nguồn, event, quản trị | Có nếu có event/job | Xóa bản cũ, không mặc định populate bản mới |
| **Prefetch/warm-up** | Chuẩn bị lưu lượng/khởi động | Có | Tạo entry chưa từng được đọc |

**Phân biệt quan trọng:** `expireAfterAccess` nghĩa là *gia hạn thời gian tồn tại dựa trên truy cập*, **không** phải *refresh dữ liệu từ nguồn theo lượt truy cập*. Đọc lại một entry không làm thông tin trong payload tự thay đổi.

## 4. Timeline so sánh một key

Giả sử entry danh mục chứa revision 10, được nạp lúc `t=0`; nguồn commit revision 11 ở `t=40s`.

### 4.1. Refresh theo lịch mỗi 60 giây

```text
t=0        Refresh và cache revision 10
t=40       DB commit revision 11
t=60       Scheduler load revision 11
t=60+L     Publish bản 11 nếu hợp lệ
t=65       Request đọc có cơ hội nhận revision 11
```

Với lịch hoàn hảo, source load luôn trả bản đã commit, publish an toàn và không có sự cố, cửa sổ stale sau commit có thể gần phần thời gian **đến lần refresh kế tiếp + load latency**.

Nhưng lịch bắt đầu lúc `t=60` không có nghĩa bản mới xuất hiện ở đúng `t=60`; còn queue, DB/API, retry, network, multi-tier invalidation và sự cố job.

### 4.2. Refresh kích hoạt khi đọc

```text
t=0        Cache revision 10
t=40       DB commit revision 11
t=60       Entry đủ tuổi refresh
t=240      Lượt đọc đầu tiên sau ngưỡng -> kích hoạt refresh
t=240+L    Bản mới có thể được publish
```

Nếu cấu hình cho phép trả bản cũ trong khi refresh, **request tại t=240 có thể vẫn nhận revision 10**, dù nguồn đã thay đổi 200 giây trước. Nếu không có expiry hoặc maximum-stale guard phù hợp, access-triggered refresh không đưa ra một chặn trên cố định cho tuổi dữ liệu sau commit.

### 4.3. Nếu cold key hết hạn trước khi được đọc?

Một entry không ai đọc có thể hết hạn do TTL/eviction. Lần truy cập sau đó là **cache miss**, thường phải đợi loader hoặc xử lý fallback. Không nên gọi miss này là “đã refresh nền đúng hạn”.

## 5. Bảng so sánh để chọn chính sách

| Tiêu chí | Theo lịch | Theo lượt truy cập |
| --- | --- | --- |
| Chi phí cho key lạnh | Có thể lãng phí nếu schedule quét mọi key | Thường thấp nếu không có read |
| Khả năng chuẩn bị hot key | Cao khi chọn đúng tập hot | Phụ thuộc có lượt đọc sau ngưỡng |
| Lượt đọc đầu sau ngưỡng refresh | Có thể đã có bản mới | Có thể kích hoạt refresh và nhận bản cũ/chờ |
| Tải nguồn | Do scheduler quyết định, có thể san theo thời gian | Theo traffic; burst khi nhiều key được đọc đồng thời |
| Phạm vi kiểm soát | Có thể điều phối toàn cluster nếu có coordinator | Thường khởi phát từ mỗi instance/provider |
| Độ phức tạp | Chọn key, lịch, quyền chạy, checkpoint, retry | Xử lý refresh đồng thời, lỗi Future, stale/expiry |
| Key không có lượt đọc | Vẫn có thể được cập nhật | Không tự cập nhật |
| Tính đúng đắn | Không tự bảo đảm dữ liệu luôn fresh | Không tự bảo đảm dữ liệu luôn fresh |
| Phù hợp | Hot set dự đoán được, chi phí load cao | Long tail, hotness không đều, muốn tránh refresh vô ích |

**Không đánh giá bằng một câu như “scheduled luôn mới hơn”**. Scheduler thất bại hoặc đọc read replica đang lag có thể nạp dữ liệu cũ. On-access refresh kích hoạt rất nhanh cho key được đọc liên tục và có thể hiệu quả hơn một job quá thưa.

## 6. Tách ba thời hạn: refresh, expiry, maximum stale

Một cấu hình có thể có:

- `refreshThreshold = 5m`: sau 5 phút, entry **đủ điều kiện thử làm mới**.
- `expireAfterWrite = 15m`: khi entry đạt giới hạn tuổi theo provider, nó không còn được coi là hit hợp lệ theo chính sách expiry đó.
- `maximumSourceStaleness = 30s`: sau khi DB commit bản mới, entry cũ không được phục vụ quá 30 giây; đây là **hợp đồng nghiệp vụ** và thường không suy ra được chỉ từ hai giá trị trên.

```mermaid
flowchart TD
    A["Cache entry được ghi"] --> B{"Đã đến ngưỡng refresh?"}
    B -- "Chưa" --> C["Hit theo cache policy"]
    B -- "Rồi" --> D{"Chiến lược kích hoạt?"}
    D -- "Theo lịch" --> E["Scheduler xếp refresh"]
    D -- "Theo truy cập" --> F["Lượt read kích hoạt refresh"]
    E --> G["Load và kiểm tra version"]
    F --> G
    G --> H{"Load thành công và còn hợp lệ?"}
    H -- "Có" --> I["Publish bản mới"]
    H -- "Không" --> J["Giữ/bỏ bản cũ theo expiry và freshness"]
```

### Cạm bẫy về thuật ngữ

Refresh threshold **không phải** mốc mà mọi người dùng chắc chắn thấy bản mới. Expiry **không phải** thời gian từ DB commit. Và giới hạn stale được nghiệp vụ chấp nhận **không thể được tạo ra** chỉ bằng cách cấu hình refresh thật ngắn.

Đối với quyền truy cập, giá chốt đơn hoặc hạn mức, cần version check hay authoritative read ở điểm quyết định, không chỉ chờ lịch refresh.

## 7. Thiết kế lịch làm mới: fixed rate, fixed delay và cron

Một scheduler có thể chạy theo:

| Cơ chế | Đặc điểm | Rủi ro cần chú ý |
| --- | --- | --- |
| **Fixed delay** | Tính khoảng chờ sau khi lần chạy trước kết thúc theo scheduler tương ứng | Job chậm thì chu kỳ thực bị kéo dài |
| **Fixed rate** | Các lần chạy được lên lịch theo nhịp cố định | Có thể tồn đọng khi load lâu; overlap/queue tùy scheduler và số worker |
| **Cron** | Theo mốc lịch, ví dụ 5 phút/lần | Nhiều instance cùng kích hoạt tại một mốc |
| **Per-key due time** | Mỗi key có mốc refresh riêng, có jitter | Cần registry/queue, checkpoint, xử lý khi restart |
| **On-change event** | Khi nguồn commit một thay đổi | Không phải refresh theo thời gian, nhưng hữu ích kết hợp để giảm stale |

**Trong Spring:** scheduler chạy trong **mỗi application instance có bật scheduling**. Nếu 10 replica cùng có `@Scheduled(cron = ...)`, mặc định sẽ có 10 job trên mỗi mốc, trừ khi kiến trúc bổ sung điều phối.

Cron theo giờ địa phương có thể gặp ngày DST không có một số mốc hoặc lặp mốc; khi dùng lịch vận hành nên chỉ rõ timezone. Với chu kỳ TTL tương đối, tính theo elapsed time thường đơn giản hơn lịch địa phương.

### Chọn lịch cho từng key

Giả sử 30.000 hot key cần làm mới trung bình mỗi 5 phút. Số load lý thuyết nếu nạp tất cả theo định kỳ:

\[
Q_{\text{mean refresh}}=\frac{30.000}{300s}=100\ \text{loads/s}
\]

Nếu scheduler chạy toàn bộ 30.000 load trong **một giây**, đỉnh tức thời có thể lên tới 30.000 attempts/s dù trung bình 5 phút vẫn là 100/s. Vì vậy phải **rải lịch và giới hạn tổng lượng load**, không chỉ đặt cron mỗi 5 phút.

Nếu 10 replica cùng chạy job đó không có điều phối, có nguy cơ thực hiện công việc gần như 10 lần, tức 1.000 load/s trung bình và đỉnh còn lớn hơn. Đó là vấn đề khác với khả năng duplicate của cùng một event.

## 8. Theo lịch: chỉ refresh những key đáng làm mới

Làm mới tất cả key đã từng xuất hiện thường lãng phí. Một danh sách eligible key có thể dựa trên:

1. **Working set nóng:** key có số lần truy cập gần đây vượt ngưỡng.
2. **Chi phí load:** key mất 500 ms để dựng, có lợi ích refresh trước lớn hơn key load trong 2 ms.
3. **Tính ổn định và quy định freshness:** dữ liệu cần hiển thị nhanh sau cập nhật nguồn.
4. **Số lượt đọc dự kiến trước lần refresh kế tiếp:** tránh load cho key không bao giờ được đọc nữa.
5. **Dung lượng:** entry có payload lớn cần admission riêng.
6. **Tenant quota:** một tenant nhiều hot key không được chiếm hết ngân sách nguồn.

Một scheduler thông minh có thể cập nhật độ nóng theo cửa sổ và ưu tiên key theo lợi ích ước tính:

\[
\text{refresh benefit} \approx
P(\text{key sẽ được đọc})\times\text{chi phí một cache miss được tránh}
-\text{chi phí refresh}
\]

Đây là mô hình định tính, không phải công thức đo lường chuẩn. Cần lấy trace, số lần đọc, latency nguồn và kích thước value thực tế.

**Key lạnh:** nếu không được đọc trong nhiều giờ, thường nên để TTL/eviction loại bỏ và nạp lại khi cần thay vì đặt job làm mới vô thời hạn.

## 9. Thực hành với Caffeine refreshAfterWrite

Caffeine có `LoadingCache` hỗ trợ refresh theo ngưỡng tuổi của entry. Một ví dụ Java với repository đồng bộ:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.Executor;

public final class CategoryCacheService {
    private final LoadingCache<CategoryKey, CategoryDto> cache;

    public CategoryCacheService(
            CategoryRepository repository,
            Executor boundedRefreshExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .refreshAfterWrite(Duration.ofMinutes(5))
            .expireAfterWrite(Duration.ofMinutes(15))
            .executor(boundedRefreshExecutor)
            .recordStats()
            .build(repository::loadCategory);
    }

    public CategoryDto get(CategoryKey key) {
        return cache.get(key);
    }
}
```

`CategoryKey`, `CategoryDto` và `CategoryRepository` là kiểu giả định của ứng dụng. Đoạn này thể hiện API, không phải project độc lập có thể biên dịch ngay.

### Hành vi cần hiểu

- `refreshAfterWrite(5m)` đánh dấu entry **đủ điều kiện refresh** khi đã đủ tuổi; không có nghĩa Caffeine chạy một job tại đúng mốc 5 phút cho toàn bộ cache.
- Với loading cache, một lượt đọc entry đủ điều kiện có thể kích hoạt refresh; trong khi refresh chạy, reader có thể nhận bản **đang được giữ** theo cơ chế Caffeine.
- Khi loader refresh lỗi, Caffeine có thể giữ bản cũ và ghi nhận lỗi; việc tiếp tục dùng nó phải được xét theo `expireAfterWrite` và freshness contract, không suy ra nó hợp lệ mãi.
- `expireAfterWrite(15m)` là chính sách hết hạn riêng. Entry có thể bị eviction vì capacity trước khi tới 15 phút.
- `boundedRefreshExecutor` không biến một lời gọi JDBC blocking thành I/O non-blocking; nó chỉ phân công việc blocking sang thread khác nếu reload triển khai theo executor.
- Concurrency cùng key trong **một JVM** có thể được provider phối hợp; giữa nhiều instance, Caffeine không chia sẻ in-flight refresh.

**Lưu ý:** semantics chi tiết của loading/refresh và cách dùng executor cần được kiểm thử trên phiên bản Caffeine đang dùng. Nếu đường refresh chạy trên executor chưa giới hạn hoặc queue vô hạn, nhiều key nóng cùng đủ tuổi refresh có thể gây backlog và tải DB.

## 10. Access-triggered refresh không phải expire-after-access

Hai cấu hình trông tương tự nhưng khác hẳn mục đích:

```java
// Ví dụ A: kích hoạt nạp bản mới sau khi đã đủ tuổi.
Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofMinutes(5));

// Ví dụ B: một entry chỉ expire sau 5 phút không được truy cập.
Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5));
```

Trong ví dụ B, một hot key được đọc liên tục có thể không bao giờ idle đủ 5 phút nên tiếp tục sống, **dù DB đã thay đổi**. Không thể dùng `expireAfterAccess` làm thay thế cho refresh hoặc giới hạn độ mới sau commit.

Một thiết kế có thể dùng cả expire-after-access để giải phóng key lạnh và refresh-after-write để cập nhật hot key, nhưng vẫn phải xác định giới hạn stale riêng và xử lý source update.

## 11. Làm mới theo lịch với Spring @Scheduled

Một service Spring có thể chạy tác vụ làm mới danh sách hot key:

```java
import java.time.Duration;
import java.util.List;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class CategoryRefreshJob {
    private final HotKeyRegistry hotKeys;
    private final CategoryRepository repository;
    private final VersionedCacheWriter cacheWriter;

    public CategoryRefreshJob(
            HotKeyRegistry hotKeys,
            CategoryRepository repository,
            VersionedCacheWriter cacheWriter) {
        this.hotKeys = hotKeys;
        this.repository = repository;
        this.cacheWriter = cacheWriter;
    }

    @Scheduled(fixedDelay = 60_000)
    public void refreshSelectedKeys() {
        // Chỉ lấy một nhóm nhỏ; cần giới hạn toàn cluster bên ngoài ví dụ.
        List<CategoryKey> batch = hotKeys.nextBatch(100);

        for (CategoryKey key : batch) {
            try {
                CategorySnapshot snapshot = repository.loadCurrent(key);
                cacheWriter.publishIfCurrent(key, snapshot,
                    Duration.ofMinutes(10));
            } catch (RuntimeException error) {
                // Báo metric/log có kiểm soát và lập lịch retry phù hợp.
                recordRefreshFailure(key, error);
            }
        }
    }
}
```

Mã này là **phác họa kiến trúc**, dùng các interface/kiểu/hàm do ứng dụng cần hiện thực. Để chạy `@Scheduled` cần bật scheduling và cấu hình executor/task scheduler tương ứng.

### Những phần production phải bổ sung

1. **Cluster coordination:** job này chạy ở mọi replica nếu mọi replica bật scheduling. Cần shard key, coordinator/lease, một worker riêng hoặc cơ chế phân công để tránh nạp trùng.
2. **Nguồn tải có giới hạn:** `nextBatch(100)` chưa đặt QPS/bounded concurrency cụ thể. Nếu mỗi load mất 300 ms, job có thể kéo dài, trì hoãn lần tiếp theo.
3. **Timeout và retry:** phải có timeout trên repository/API và backoff; không retry dày với DB đang lỗi.
4. **Publish đúng revision:** `publishIfCurrent` phải kiểm tra phiên bản/generation an toàn, không ghi bản cũ hoàn tất muộn.
5. **Không kéo dài dữ liệu cũ:** nếu source trả snapshot lỗi thời từ replica lag, phải biết min revision hợp lệ.
6. **Phân vùng/ưu tiên:** không để 100 key đầu tiên của một tenant luôn được refresh trong khi các key khác bị bỏ đói.
7. **Mốc xác nhận:** ghi nhận refresh đã thành công ở cache nào, và L1/L2 khác còn có thể stale hay không.

Nếu triển khai một job duy nhất bằng lock phân tán, lock hết hạn rồi worker cũ vẫn đang chạy có thể dẫn đến **hai job cùng publish**. Version/fencing quan trọng ngay cả khi có distributed lease.

## 12. Spring Cache: @Cacheable, @CachePut và @Scheduled phối hợp thế nào?

Spring Cache giúp truy cập cache bằng các annotation, nhưng mỗi annotation có vai trò riêng:

| Annotation | Ý nghĩa thường gặp | Điều không tự làm |
| --- | --- | --- |
| `@Cacheable` | Tra cứu cache, gọi method khi miss theo cấu hình | Không chạy refresh định kỳ |
| `@CachePut` | Thực thi method và đưa kết quả vào cache theo cấu hình | Không tự phát hiện đúng key cần refresh hay xử lý source revision |
| `@CacheEvict` | Xóa cache entry/phạm vi được chỉ định | Không nạp giá trị mới từ nguồn |
| `@Scheduled` | Kích hoạt method theo lịch | Không tự làm thao tác cache, không tự điều phối replica |
| `@Transactional` | Quản lý transaction qua cơ chế Spring | Không tự làm DB+Redis thành một transaction nguyên tử |

Ví dụ sử dụng method refresh từ **bean khác**:

```java
import org.springframework.cache.annotation.CachePut;
import org.springframework.stereotype.Service;

@Service
public class CategoryRefreshWriter {
    private final CategoryRepository repository;

    public CategoryRefreshWriter(CategoryRepository repository) {
        this.repository = repository;
    }

    @CachePut(
        cacheNames = "category-details",
        key = "#key.tenantId() + ':' + #key.locale()"
    )
    public CategoryDto refresh(CategoryKey key) {
        return repository.loadCurrent(key).toDto();
    }
}
```

Job theo lịch gọi bean `CategoryRefreshWriter.refresh(key)` thông qua Spring proxy. Nếu gọi một method `@CachePut` từ **chính bean của nó** bằng `this.refresh(key)`, cấu hình proxy thông dụng có thể không kích hoạt caching advice.

**Giới hạn quan trọng:** `@CachePut` thông thường chỉ put theo key, **không tự CAS revision**. Nếu có writer/refresh/loader đồng thời, nên dùng adapter version-aware khi yêu cầu tránh stale overwrite. Với cấu hình Redis, cần xác minh serializer, TTL thực sự, cache prefix, CacheManager và thứ tự transaction.

## 13. Redis không tự refresh dữ liệu nguồn

Redis quản lý key/value, expiry và eviction; nó không biết query SQL/API nào cần gọi khi một giá trị tới ngưỡng refresh. Ví dụ:

```redis
SET catalog:t42:vi "value-revision-28" PX 600000
PTTL catalog:t42:vi
```

Lệnh `PX 600000` đặt expiry tương đối 10 phút. Khi đến hạn, Redis có thể coi key đã hết hiệu lực và lookup trả miss; **không** tự gọi repository để cập nhật từ DB.

Muốn làm mới Redis cần một tác nhân application:

- Scheduler/background worker chọn key và gọi source.
- Lượt request GET Redis dẫn đến miss hoặc ngưỡng refresh do ứng dụng quản lý.
- Event/outbox từ DB commit kích hoạt invalidate/refresh.
- Một phối hợp nhiều cơ chế trên, có version/generation để bảo vệ đúng đắn.

### Gắn metadata để quyết định refresh trên request

Một cache envelope minh họa:

```json
{
  "tenantId": "t42",
  "key": "catalog:t42:vi",
  "revision": 28,
  "valueSchema": "catalog-v3",
  "refreshedAt": "2026-12-05T02:00:00Z",
  "payload": {
    "items": ["A", "B"]
  }
}
```

`refreshedAt` giúp quan sát tuổi từ lần load, nhưng **không phải timestamp DB commit**. Nếu đồng hồ app và Redis lệch nhau, phép tính tuổi theo wall-clock có thể sai. Với giới hạn source staleness chặt, phải có source revision/generation hoặc một nguồn thời gian đáng tin, không chỉ so `Instant.now()` giữa nhiều máy.

## 14. Access-triggered refresh trên Redis: thiết kế ngoài cache

Một mẫu logic ở service:

```text
GET Redis key
   |
   +-- missing -> load source có giới hạn, rồi cache
   |
   +-- hit và chưa đạt refresh threshold -> trả value
   |
   +-- hit và đã đến refresh threshold
            -> thử đăng ký một in-flight refresh cho key
            -> nếu đã có refresh, không khởi động trùng
            -> trả value cũ chỉ nếu nằm trong freshness policy
            -> worker load source và publish nếu revision hợp lệ
```

**Điểm khác Caffeine:** Redis không tự giữ một Future loader của ứng dụng. Với nhiều replica, mỗi replica có thể nhận hit trên cùng key và đều quyết định refresh nếu không có cơ chế phối hợp.

Có thể dùng:

- **Per-key single-flight trong một JVM** để gom request cùng key.
- **Distributed refresh lease** khi lợi ích vượt chi phí và có thiết kế timeout, fencing, crash recovery.
- **Refresh coordinator** chọn key và publish kết quả theo source revision.
- **Jitter của refresh due time** để tránh nhiều key cùng kích hoạt.

Một Redis distributed lock đơn giản như `SET refresh-lock:key token NX PX 5000` chỉ hỗ trợ quyền giữ lock **trong một khoảng**. Worker có thể chậm hơn 5 giây, lock hết hạn rồi worker khác chạy. Không được coi lease đó tự ngăn kết quả cũ ghi đè; cần **fencing/version check** tại nơi publish.

## 15. Độ trễ và chi phí: tính số lần refresh

Giả sử một hệ thống có:

- 100.000 key đang có trong cache.
- 10.000 key được đọc liên tục.
- 90.000 key gần như không đọc lại trong ngày.
- Dự định refresh mỗi 5 phút.
- Mỗi refresh gọi 1 truy vấn nguồn.

Nếu scheduled refresh quét **toàn bộ** 100.000 key:

\[
Q_{\text{all}} = \frac{100.000}{300}
\approx333{,}3\ \text{loads/s}
\]

Nếu chỉ refresh 10.000 hot key:

\[
Q_{\text{hot}} = \frac{10.000}{300}
\approx33{,}3\ \text{loads/s}
\]

Tiết kiệm khoảng 300 loads/s trung bình theo giả định này. Nhưng nếu tất cả 10.000 hot key được đọc rất thường xuyên và access-triggered refresh cũng chạy mỗi 5 phút, chi phí có thể gần 33,3 loads/s, cộng phần cold miss.

**Lưu ý:** những số trên là *lượng job muốn khởi động trung bình*, không phải QPS thực. Nếu scheduler bắt đầu toàn bộ tác vụ cùng lúc, đỉnh có thể cao hơn nhiều. Nếu DB query có chi phí khác nhau, phải quy đổi bằng thời gian CPU/I/O và concurrency, không chỉ đếm câu truy vấn.

### Lợi ích thực sự cần cân đối

Một refresh có thể:

- **Tránh** một lần miss tốn kém trong request kế tiếp.
- **Tạo** một truy vấn nguồn cho key không ai dùng.
- **Làm tăng** nguy cơ stale nếu đọc replica cũ và ghi đè mù.
- **Làm thay đổi** thời gian sống và dung lượng của entry.
- **Phân tán** tải nạp thay vì tập trung khi TTL hết.

Chọn lịch bằng cách thử nhiều mức `refreshInterval` trên workload thực, đo hit/miss, p95/p99, source QPS, queue, memory và freshness.

## 16. Tránh cache avalanche do scheduler đồng bộ nhịp

Một cron chạy vào đúng phút thứ 0, 5, 10... ở mỗi instance có thể làm tất cả key **cùng được load** và **cùng nhận TTL mới**. Sau một thời gian, các key lại hết hạn gần nhau, gây cache avalanche.

Các lớp bảo vệ:

1. **Rải refresh due time per key:** dùng jitter theo phạm vi được phép.
2. **Rate-limit nguồn:** giới hạn QPS và tổng in-flight load ở cấp cluster.
3. **Bounded queue/executor:** không nhận vô hạn refresh task.
4. **Ưu tiên hot key:** không quét key lạnh không có lợi ích.
5. **Sharding theo key/tenant:** tránh mọi replica làm cùng việc.
6. **Single-flight theo key:** tránh load trùng do nhiều request/job.
7. **Timeout, backoff, circuit breaker:** tránh nhân tải nguồn khi có lỗi.
8. **Rollout/warm-up từng phần:** key namespace mới không đồng loạt cold.

Một hàng đợi refresh có kích thước hữu hạn cần chính sách khi đầy: hoãn, bỏ task ít quan trọng, xử lý theo deadline hoặc kích hoạt read fallback. Tuyệt đối không để các tác vụ hết hạn nguồn tích tụ không giới hạn trong bộ nhớ.

## 17. Refresh theo lượt đọc: single-flight và deadline

Giả sử entry K đã đến ngưỡng refresh và có 1.000 request đến trong 100 ms. Nếu mỗi request tự tạo một HTTP/DB call, đó là một dạng **cache stampede**.

Cần phối hợp:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant Cache as Refresh coordinator
    participant DB as Nguồn
    A->>Cache: get(K) đủ tuổi refresh
    Cache->>DB: load(K) một lần
    B->>Cache: get(K)
    Cache-->>B: dùng chung in-flight refresh
    DB-->>Cache: revision mới
    Cache->>Cache: publish nếu version hợp lệ
```

**Điểm khó:** request A và B có deadline khác nhau; việc một request timeout hoặc hủy chờ **không nên hủy nhầm** refresh chung mà request khác đang phụ thuộc. Tách lifetime của công việc refresh khỏi lifetime của từng caller; cũng không để orphan refresh sống vô hạn.

Với 10.000 key khác nhau cùng đến ngưỡng refresh, single-flight vẫn có thể tạo 10.000 load. Cần thêm **global concurrency/QPS budget**.

## 18. Phối hợp refresh với expire và stale fallback

Một cách tổ chức thường thấy:

| Tình huống | Hành vi đề xuất |
| --- | --- |
| Entry hợp lệ, chưa đến refresh threshold | Trả ngay |
| Entry hợp lệ, đến refresh threshold | Kích hoạt hoặc join refresh; trả cũ nếu được phép |
| Entry đã expired, không có stale policy | Cache miss; load fresh hoặc fail theo deadline |
| Có stale grace hợp lệ | Có thể trả cũ trong giới hạn đã phê duyệt, khởi tạo refresh có kiểm soát |
| Đã vượt maximum stale | Không trả bản cũ; đọc nguồn có thẩm quyền hoặc lỗi |
| Nguồn lỗi trong refresh | Retry/backoff, giữ hoặc loại bản cũ đúng policy |
| Cập nhật DB quan trọng | Invalidate/version ngay theo sự kiện, không đợi lịch |
| Cache entry bị eviction | Không có giá trị để stale-serve; thực hiện đường miss |

**Cảnh báo:** một cache entry đã bị provider expire và bị xóa không thể tự dùng làm stale fallback. Nếu cần stale grace, phải thiết kế vùng lưu/cơ chế giữ bản cũ phù hợp với provider và hạn sử dụng. Không mặc định mọi cache đều cho đọc entry expired.

**Không kéo dài stale vô hạn:** nếu refresh fail lặp lại, hệ thống không được tiếp tục “gia hạn TTL giá trị cũ” để giữ hit rate và vô tình phá hợp đồng nghiệp vụ.

## 19. Refresh có thể gây ghi lùi dữ liệu sau một update

Một race nghiêm trọng:

1. Worker refresh A bắt đầu đọc revision 15 ở DB/read replica.
2. Request ghi B commit revision 16 và invalidate hoặc publish cache mới.
3. A hoàn tất sau B rồi put revision 15.
4. Các request kế tiếp nhìn thấy bản cũ revision 15, đôi khi với TTL mới.

```mermaid
sequenceDiagram
    participant Refresh as Refresh worker A
    participant DB as DB
    participant Writer as Writer B
    participant Cache as Redis/Caffeine
    Refresh->>DB: Bắt đầu load revision 15
    Writer->>DB: Commit revision 16
    Writer->>Cache: Invalidate/publish revision 16
    DB-->>Refresh: Kết quả revision 15 đến muộn
    Refresh->>Cache: PUT revision 15
    Note over Cache: Nếu không guard, cache bị lùi phiên bản
```

Cần bảo vệ **mọi đường populate cache**, không chỉ scheduled refresh:

- Load-on-miss.
- Access-triggered refresh.
- Scheduled refresh.
- Event-driven refresh.
- Write-through publish.
- Repair/reconciliation job.

### Những hàng rào có thể sử dụng

- **Revision tăng đơn điệu do nguồn cấp**, mang theo cùng value.
- **Version-aware atomic put:** chỉ publish khi bản muốn ghi không cũ hơn bản đang hợp lệ, hoặc đúng generation.
- **Generation token/fencing:** worker bắt đầu ở generation cũ không còn được publish khi generation đã đổi.
- **Versioned key:** mỗi snapshot/version có namespace riêng và reader chọn current version đáng tin.
- **Source check tại đường quyết định:** dành cho thao tác yêu cầu nhất quán mạnh.

**Trường hợp cache trống:** chỉ so với revision đang nằm ở cache chưa đủ. Khi entry bị invalidate/evict, một refresh cũ có thể thấy slot trống và put bản cũ. Cần marker thế hệ tin cậy, hoặc xác minh nguồn/read path đủ chặt để không nhận bản cũ.

## 20. Scheduled refresh không tự đạt bounded staleness

Giả sử job được lên lịch mỗi `P=60s`, load nguồn mất tối đa `L=2s` và publish/multi-tier propagation mất tối đa `D=1s`.

Trong **mô hình lý tưởng**: job luôn chạy đúng hạn, nguồn trả bản mới nhất, mọi update được xử lý ở lần job kế tiếp, không có race, và không bị ngừng bởi lỗi, độ trễ từ DB commit đến lúc các reader ngừng thấy bản cũ có thể gần:

\[
S_{\text{ideal}}\lesssim P + L + D
=63s
\]

Đây chỉ là **chặn trên có điều kiện**. Nếu nguồn update ngay sau lần job đọc, lần job tiếp theo mới nhận được update, cho nên thời gian có thể gần P. Nhưng nếu scheduler bỏ qua một vòng, queue bị chậm, đọc từ read replica lag, publish lỗi hoặc một L1 không nhận update, thời gian stale có thể vượt 63 giây.

### Tương tự với access-triggered refresh

Không có lượt truy cập thì không có refresh; lượt đọc đầu tiên sau ngưỡng có thể nhận cũ. Vì vậy không thể dùng riêng `refreshAfterWrite(60s)` để cam kết “mọi lượt đọc sau DB commit 60 giây đều nhận bản mới”.

Nếu nghiệp vụ yêu cầu giới hạn cứng sau commit, cần **invalidation theo sự kiện, revision/read validation, deadline stale và fail-closed/bypass** khi không xác minh được. TTL hoặc cron chỉ là lớp phụ trợ.

## 21. Redis L2 và Caffeine L1: ai refresh tầng nào?

Một ứng dụng có nhiều tầng:

```text
API instance A -> Caffeine L1(A) -\
API instance B -> Caffeine L1(B) --+--> Redis L2 --> DB
API instance C -> Caffeine L1(C) -/
```

Có ít nhất ba kiểu phối hợp:

1. **Chỉ refresh Redis L2:** scheduler publish bản mới vào Redis; Caffeine L1 có thể vẫn giữ bản cũ tới khi expired/invalidate.
2. **Refresh mỗi L1 theo lượt truy cập:** L1 load từ Redis; Redis có thể còn cũ và L1 tự đặt TTL mới, kéo dài tuổi bản sao.
3. **Refresh Redis + event/generation tới các L1:** giảm cơ hội một instance tiếp tục giữ dữ liệu cũ, nhưng event có thể trễ hoặc mất.

### Cách xử lý hợp lý

- Xác định **nguồn hợp lệ của mỗi tầng**. Refresh L1 từ Redis có khác refresh L2 từ DB không?
- Khi L1 lấy value từ L2, không tự cấp lại thời hạn dài hơn **ngân sách hiệu lực còn lại của bản gốc** nếu cần giới hạn tuổi nhiều tầng.
- Dùng source revision/generation nếu có yêu cầu bounded staleness từ DB commit; `PTTL` của Redis không chứng minh DB chưa đổi.
- Nếu một L1 bỏ lỡ event hoặc bị offline, nó cần resync generation hoặc bypass cho đến khi biết dữ liệu còn hợp lệ.
- Đo stale-served tại request path, không chỉ Redis publish latency.

Với nhiều replica, scheduled refresh được chạy bởi **một coordinator được phân công** thường đơn giản hơn việc mỗi API replica đều refresh cùng L2 key. Nhưng coordinator thất bại cần có cơ chế failover và chống task hoàn tất muộn.

## 22. Xử lý lỗi refresh và trạng thái “không biết”

Phân loại trạng thái khi refresh:

| Trạng thái | Nghĩa | Cách xử lý |
| --- | --- | --- |
| **SUCCESS** | Load/publish được xác nhận theo tầng đã định | Ghi nhận revision mới, thời điểm refresh |
| **SOURCE_TIMEOUT** | Không lấy được dữ liệu nguồn trong hạn | Retry có backoff; không gán bản cũ thành fresh |
| **SOURCE_NOT_FOUND** | Nguồn xác nhận entity vắng mặt | Có policy negative cache/DELETE riêng |
| **PUBLISH_TIMEOUT_UNKNOWN** | Không biết Redis đã thực thi put chưa | Dùng idempotent/version-aware retry, đối chiếu lại |
| **VERSION_REJECTED** | Refresh cũ bị từ chối do revision/generation mới hơn | Không xem là lỗi dữ liệu; đo để điều tra race |
| **OVER_CAPACITY** | Không còn permit/executor slot | Hoãn/thả task theo ưu tiên, không queue vô hạn |
| **CONSUMER_STOPPED** | Scheduler/worker không còn chạy | Cảnh báo và kích hoạt failover/read fallback |
| **SCHEMA_MISMATCH** | Không thể deserialize hoặc projection không tương thích | Cách ly/invalidate có kiểm soát, không retry mù |

**Lỗi refresh khác lỗi cache miss:** nếu một entry còn hợp lệ theo chính sách stale, có thể trả bản đó và ghi nhận refresh thất bại. Với cold miss hoặc dữ liệu quyết định giao dịch, thường phải đợi nguồn đáng tin hoặc trả lỗi.

Một retry không có giới hạn có thể tạo **retry storm** đúng lúc DB đang khó khăn. Sử dụng exponential backoff có jitter, retry budget và circuit breaker phù hợp.

## 23. Tối ưu lịch theo mức độ nóng và ngưỡng hiệu quả

Một chính sách tổ hợp ví dụ:

| Nhóm | Đặc điểm | Phương án |
| --- | --- | --- |
| **Hot, load đắt** | Đọc nhiều, tạo kết quả 200–500 ms | Scheduled refresh có jitter + single-flight |
| **Hot, load rẻ** | Đọc nhiều, DB/API load 3–10 ms | Access-triggered refresh hoặc load on miss |
| **Long-tail** | Phần lớn key chỉ đọc một lần | TTL/eviction, không refresh định kỳ hàng loạt |
| **Biến đổi theo sự kiện** | Cập nhật nguồn không thường xuyên nhưng cần phản ánh nhanh | Event invalidation/version + refresh khi cần |
| **Snapshot bất biến** | Có datasetVersion rõ, không thay đổi payload trong version | Key theo version; refresh ít có ích, TTL quản lý dung lượng |
| **Dữ liệu nhạy cảm** | Cần xác minh quyền/quyết định theo nguồn | Authoritative read hoặc version validation; refresh chỉ tối ưu đường hiển thị |

Theo dõi **read benefit per refresh**:

\[
\text{Refresh efficiency}
= \frac{\text{số cache miss được ước tính tránh}}
{\text{số refresh load thực sự đã thực hiện}}
\]

Không nhất thiết tính được chính xác vì thiếu kịch bản phản thực. Có thể dùng thử nghiệm A/B, replay trace hoặc so sánh nguồn QPS trên traffic tương đương để ước lượng. Nếu một nhóm refresh 100.000 lần/ngày nhưng chỉ tránh 50 lần miss, scheduled refresh cho nhóm đó thường không đáng chi phí.

## 24. Quan sát hệ thống làm mới

| Metric gợi ý | Điều cần biết |
| --- | --- |
| `cache_refresh_due_total` | Có bao nhiêu entry đạt ngưỡng cần refresh? |
| `cache_refresh_attempts_total` | Có bao nhiêu công việc refresh thực sự bắt đầu? |
| `cache_refresh_success_total` | Bao nhiêu refresh publish thành công? |
| `cache_refresh_failure_total` | Lỗi theo source, timeout, Redis, schema |
| `cache_refresh_skipped_total` | Hoãn/bỏ do capacity, key lạnh hoặc generation đổi |
| `cache_refresh_duration_seconds` | Thời gian load + publish p50/p95/p99 |
| `cache_refresh_queue_wait_seconds` | Công việc đợi permit/executor bao lâu? |
| `cache_refresh_inflight` | Số refresh đang chạy trên instance/cluster |
| `cache_refresh_duplicate_avoided_total` | Hiệu quả coalescing/lease |
| `cache_last_refresh_age_seconds` | Thời gian từ refresh thành công cuối |
| `cache_revision_mismatch_total` | Bản refresh không phù hợp với source |
| `cache_stale_served_total / stale_age_seconds` | Số lần phục vụ bản cũ và tuổi so với nguồn |
| `cache_hit / miss / eviction` | Hiệu quả và chi phí capacity |
| `db_upstream_qps / latency / connections` | Tải do refresh và miss đẩy xuống nguồn |
| `api_p95/p99_latency / error_rate` | Trải nghiệm thực tế của người dùng |

Nếu có scheduler, phải có **heartbeat, số task quá hạn và tuổi công việc chờ lâu nhất**. Job không chạy vì bug cấu hình có thể khiến bảng “refresh errors = 0” trông bình thường; cần cảnh báo cả **không có refresh attempt khi lẽ ra phải có**.

**Metric freshness:** nếu hợp đồng gắn với DB commit, đo từ nguồn commit tới thời điểm request cuối còn nhận revision cũ. `refreshedAt` của cache không thay thế source commit timestamp. Đo lệch thời gian nhiều host phải tính sai số đồng hồ hoặc dùng revision/generation đáng tin.

Không gắn raw key, user ID, payload hay tenant có cardinality cao vào nhãn metric. Sử dụng cache group, outcome, loại nguồn hoặc nhóm tenant hữu hạn.

## 25. Kiểm thử refresh theo thời gian và lỗi

| Kịch bản | Phương pháp test | Điều phải chứng minh |
| --- | --- | --- |
| Không có lượt truy cập | Entry đạt refresh threshold nhưng không có GET | Access-triggered không tự làm mới nếu không có lịch khác |
| Lượt đầu sau ngưỡng | Fake ticker đưa entry qua ngưỡng | Refresh được kích hoạt theo semantics provider; phản hồi đúng stale policy |
| Refresh thất bại | Loader throw/timeout | Không đánh dấu thành công; không trả stale quá hạn |
| Scheduler chạy trên nhiều replica | Chạy 3 instance cùng cron | Không nhân ba nguồn load ngoài budget |
| Scheduler chậm hơn chu kỳ | Một job kéo dài quá lịch kế tiếp | Không tạo queue/overlap vô hạn |
| Nhiều key cùng due | 10.000 key đến ngưỡng trong thời gian ngắn | Bounded concurrency, QPS và jitter làm giảm đỉnh |
| Key lạnh | Không có GET trong nhiều giờ | Không refresh vô ích nếu nhóm chỉ on-access |
| Hot key 1.000 request đồng thời | Dùng nhiều worker test | Không chạy 1.000 refresh trùng cùng key |
| 5.000 key khác nhau cùng đến ngưỡng | Burst request nhiều key | Global load limit vẫn bảo vệ nguồn |
| DB commit giữa refresh | Loader v12 bắt đầu; writer commit v13 | Không publish/serve v12 trái hợp đồng |
| Read replica lag | Loader đọc replica còn revision cũ | Version validation/bypass phù hợp |
| Redis unavailable | Chặn Redis trong lúc publish | Retry có giới hạn, không đánh dấu synced sai |
| L1 khác phiên bản L2 | Redis cập nhật, một Caffeine instance offline | Resync/invalidate; SLO được đo ở request path |
| Cache evicted khi refresh | Xóa entry do capacity | Không hồi sinh key lạnh ngoài chính sách admission |
| Negative caching và DELETE | Create/delete khi refresh đang chạy | Không tạo lại object đã xóa hoặc giữ 404 sai |
| Rolling upgrade | Đổi keyfmt/projectionVersion | Refresh worker cũ không publish vào namespace mới |

### Kiểm thử xác định được bằng ticker/Clock

Với Caffeine, có thể truyền **ticker giả lập** để điều khiển thời gian entry trong unit test. Với scheduler, có thể trừu tượng hóa clock hoặc dùng một scheduler ảo và kiểm tra kế hoạch due time; riêng Redis và Spring scheduling cần integration test đúng phiên bản/provider.

**Không chỉ dùng Thread.sleep(...)** để chứng minh ranh giới refresh vì CI có thể bị trễ. Khi có mạng/DB, kiểm thử timeout và race bằng điều khiển latch/future hoặc fault injection, không dựa vào xác suất tình cờ.

### Ma trận so sánh hiệu quả

Để đánh giá, chạy cùng workload với:

1. Chỉ TTL và load-on-miss.
2. Access-triggered refresh với giới hạn concurrency.
3. Scheduled refresh hot key có jitter và rate limit.
4. Phương án kết hợp scheduled + access-triggered + event invalidation.

So sánh toàn diện: load QPS, refresh QPS, miss rate, p95/p99, bộ nhớ, queue, stale-served và tỷ lệ lỗi. Một phương án giảm miss rate nhưng làm DB QPS tăng 5 lần không mặc định là tốt hơn.

## 26. Tình huống triển khai: danh mục đa tenant

Giả sử hệ thống:

- 12 replica Spring Boot.
- Redis L2 dùng chung, Caffeine L1 ở mỗi replica.
- 50.000 key danh mục theo tenant/locale.
- 5.000 key nóng tạo 90% lượt đọc; 45.000 key lạnh hiếm khi truy cập.
- DB load một danh mục trung bình 120 ms.
- Tốc độ refresh nguồn an toàn còn dành ra **200 loads/s** sau khi trừ tải nghiệp vụ.
- Danh mục có thể trễ tối đa 60 giây sau source commit theo hợp đồng hiển thị; thay đổi quyền hiển thị nhạy cảm không được dùng cache cũ để cho phép truy cập.

### Một cấu hình có chủ đích

1. **Nhóm hot key:** scheduler phân phối 5.000 key trên chu kỳ 5 phút, bình quân khoảng 16,7 load/s, có jitter và tổng QPS cap dưới 200/s.
2. **Nhóm long-tail:** on-access refresh nếu còn entry, load-on-miss khi entry expired/evicted. Không làm mới đủ 45.000 key mỗi 5 phút.
3. **Nguồn thay đổi:** outbox/event invalidate hoặc đổi revision/generation khi DB commit; scheduler không thay thế giới hạn 60 giây nếu event trễ.
4. **Nhiều replica:** một coordinator/shard scheduler làm mới Redis L2; L1 xác minh version/nhận invalidation hoặc có cơ chế resync.
5. **Chặn race:** mọi publish phải mang revision; worker đọc snapshot cũ không được ghi lùi.
6. **Sự cố nguồn:** retry/backoff, không vượt 200 load/s; stale chỉ khi còn nằm trong hợp đồng, nếu không thì bypass/fail fast.
7. **Kiểm chứng:** đo từ commit tới lượt đọc cuối còn thấy revision cũ trên từng instance; monitor QPS, miss, queue, stale và p95.

**Tính nhanh:** nếu scheduled refresh toàn bộ 50.000 key mỗi 5 phút, nhu cầu bình quân là:

\[
50.000/300\approx166{,}7\ \text{loads/s}
\]

Con số này gần hết budget 200 loads/s **trước khi** tính cache miss, retry, peak hoặc source failover. Chỉ refresh hot set giúp dành headroom cho tải khác.

## 27. Bài thực hành: chọn lịch và đường đọc

Một dịch vụ gợi ý sản phẩm có các điều kiện:

- 20.000 key, trong đó 2.000 hot key chiếm 85% lượt đọc.
- Mỗi lượt dựng gợi ý từ upstream mất 300 ms.
- API cần p95 dưới 150 ms cho phần lớn lượt đọc, nhưng response có thể trả gợi ý cũ tối đa 2 phút nếu bản cũ còn hợp lệ theo hợp đồng.
- Upstream chỉ dành 80 request/giây cho refresh và cache miss.
- Người dùng thay đổi cấu hình gợi ý; revision do nguồn tăng.
- Ba replica dùng Caffeine L1, Redis L2; mỗi replica có scheduler Spring riêng.

### Câu hỏi

1. Nêu khác biệt giữa scheduled refresh và access-triggered refresh khi một key không được đọc trong 1 giờ.
2. Nếu refresh toàn bộ 20.000 key mỗi 5 phút, tải refresh bình quân bao nhiêu requests/s? Còn riêng 2.000 hot key?
3. Nếu ba replica chạy cùng cron, tải có thể nhân lên bao nhiêu nếu không điều phối?
4. Dùng `refreshAfterWrite(5m)` của Caffeine có bảo đảm 5 phút một lần upstream được gọi cho mọi key không? Vì sao?
5. Nếu một request đầu sau refresh threshold nhận giá trị cũ, điều kiện nào cho phép trả kết quả đó?
6. Nếu loader A lấy revision 41 trước khi writer commit revision 42, làm sao ngăn A publish revision 41 sau đó?
7. Bạn sẽ kết hợp TTL, scheduler, on-access và invalidation như thế nào để giảm p95 mà không vượt 80 upstream QPS?
8. Những metric và fault injection nào chứng minh thiết kế đạt yêu cầu?

### Gợi ý đối chiếu

**1. Không có lượt đọc:** scheduler có thể vẫn nạp key nếu nó được chọn; access-triggered refresh không tự chạy khi không có request. Key lạnh thường nên để expire/evict.

**2. Trung bình:**

\[
20.000/300\approx66{,}7/s,\quad
2.000/300\approx6{,}7/s
\]

66,7/s của toàn bộ tập gần hết 80/s trước khi tính miss/retry; hot-set-only tiết kiệm đáng kể.

**3. Trùng scheduler:** nếu cả ba replica cùng làm cùng việc, có thể tới khoảng 3 lần lượng refresh, trừ khi có coordinator/sharding/lease. TTL jitter một mình không bảo đảm ngăn duplicate cùng key trên nhiều replica.

**4. Caffeine:** không. `refreshAfterWrite` đặt ngưỡng đủ điều kiện; một lượt đọc sau ngưỡng thường kích hoạt reload, chứ không phải cron làm mới mọi entry vào đúng phút thứ 5.

**5. Trả stale:** chỉ khi snapshot đang giữ chưa vượt giới hạn nghiệp vụ, không vi phạm quyền hoặc min revision bắt buộc, và đã định nghĩa đường lỗi/fallback.

**6. Chống ghi lùi:** dùng revision/generation với publish có điều kiện nguyên tử hoặc versioned key và current-version source đáng tin; áp cho cả read-loader/refresh job.

**7. Kết hợp:** scheduled refresh có jitter cho 2.000 hot key, access-triggered cho phần long-tail, event invalidation cho source update, global 80 QPS budget có headroom, single-flight và timeout/backoff. L1/L2 phải phối hợp version/TTL để không cấp lại stale vô hạn.

**8. Đo:** refresh attempts/success/fail/queue, upstream QPS, cache hit/miss, p95/p99, stale-served/age, revision mismatch, scheduler lag, duplicate avoided và memory. Test nhiều key cùng due, scheduler 3 replica trùng, upstream timeout, writer commit giữa refresh, và một L1 mất event.

## 28. Checklist lựa chọn chiến lược refresh

- [ ] Đã phân biệt refresh với expiry, load-on-miss, prefetch và expire-after-access.
- [ ] Có số liệu hot/long-tail working set và chi phí load mỗi nhóm.
- [ ] Có freshness contract gắn với source commit, không chỉ tuổi cache entry.
- [ ] Biết scheduler nào thực sự chạy ở bao nhiêu replica, có shard/lease/failover không.
- [ ] Scheduled refresh có jitter, bounded QPS/concurrency, timeout và backoff.
- [ ] Access-triggered refresh có single-flight, deadline và xử lý lỗi đúng.
- [ ] Khi không có lượt đọc, hành vi refresh/expiry được định nghĩa rõ.
- [ ] Có quy tắc trả bản cũ trong khi refresh và giới hạn stale tuyệt đối.
- [ ] Mọi đường refresh/load/put đều áp version hoặc generation guard khi cần.
- [ ] Khi cache trống hoặc entry bị evict, cơ chế chống stale publish vẫn hợp lệ.
- [ ] Redis L2 và Caffeine L1 không cấp lại thời hạn làm dữ liệu quá cũ.
- [ ] Spring Cache annotation đã được kiểm chứng theo đúng CacheManager và proxy.
- [ ] Có tính đến memory/eviction, không warm-up mọi key ít được đọc lại.
- [ ] Có monitoring heartbeat, queue, refresh lag, revision mismatch và stale age.
- [ ] Đã test source lỗi, scheduler ngừng, event mất, concurrent writes, cold start.
- [ ] Có chế độ giảm tải/bypass/fail-closed cho dữ liệu cần đúng đắn cao.

## Kết luận

**Làm mới theo lịch** chủ động nạp bản mới trước khi người đọc yêu cầu; phù hợp một tập hot key có giá trị và đủ ngân sách nguồn. **Làm mới theo lượt truy cập** chỉ tiêu tốn công khi có nhu cầu đọc, phù hợp long-tail nhưng không tự cập nhật key không được truy cập và lượt đầu sau ngưỡng có thể còn thấy bản cũ.

Cả hai cơ chế chỉ quyết định **khi nào thử load**, không tự bảo đảm tính nhất quán sau khi DB commit. Một thiết kế DATA_CACHING vững cần phối hợp refresh với TTL/eviction, invalidation theo sự kiện, revision/generation chống ghi lùi, giới hạn tải/đồng thời, quy tắc stale/fallback và phép đo độ mới end-to-end. Khi đó cache có thể giữ độ trễ thấp và giảm tải nguồn mà vẫn kiểm soát tính đúng đắn, dung lượng và khả năng phục hồi.
