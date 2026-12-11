# Fallback, dữ liệu cũ và điều kiện chấp nhận kết quả suy giảm

Khi một dịch vụ phụ thuộc bị chậm hoặc ngừng hoạt động, HTTP client không nhất thiết phải làm toàn bộ chức năng của ứng dụng thất bại theo. Một trang danh mục vẫn có thể hiển thị dữ liệu đã cache; một trang tổng hợp có thể trả phần thông tin còn sẵn; một tính năng gợi ý không thiết yếu có thể ẩn tạm thời. Những lựa chọn đó là **fallback** và **degraded response**.

Tuy nhiên, trả dữ liệu cũ có thể nguy hiểm hơn trả lỗi rõ ràng. Giá tồn kho cũ có thể khiến hệ thống bán vượt số lượng; quyền truy cập cũ có thể cấp nhầm quyền sau khi bị thu hồi; số dư cũ có thể làm người dùng ra quyết định tài chính sai. Vì vậy, fallback chỉ đúng khi ứng dụng biết **dữ liệu nào được phép cũ, cũ tối đa bao lâu, ai được nhận và phải thông báo trạng thái suy giảm như thế nào**.

Bài thuộc chương **Ngắt mạch và cô lập** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nội dung đặt fallback trong thiết kế HTTP client tin cậy: circuit breaker, timeout, cache, nguồn dữ liệu thay thế, điều kiện nghiệp vụ, bảo mật, quan sát và kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt fallback, stale cache, default value, partial response và dữ liệu từ nguồn dự phòng.
2. Giải thích circuit breaker giúp ngăn lời gọi tới upstream đang lỗi nhưng không tự quyết định fallback.
3. Định nghĩa freshness budget và maximum staleness cho từng loại dữ liệu.
4. Thiết kế hợp đồng kết quả suy giảm có metadata về nguồn, tuổi dữ liệu và lý do.
5. Xác định lỗi nào cho phép fallback và lỗi nào phải fail fast.
6. Ngăn fallback vượt qua ranh giới tenant, xác thực, phân quyền hoặc tính nhất quán nghiệp vụ.
7. Kết hợp cache, timeout, retry và circuit breaker theo đúng thứ tự.
8. Kiểm thử dữ liệu cũ, cache miss, cache lỗi, circuit open, cancellation và phục hồi upstream.

## 2. Fallback là gì và không phải là gì?

**Fallback** là hành vi thay thế kết quả của một lời gọi phụ thuộc khi kết quả chính không thể cung cấp theo yêu cầu. Fallback có thể lấy từ cache, nguồn dự phòng, dữ liệu mặc định hoặc kết quả một phần đã được xác định rõ.

~~~text
                         Caller
                            |
                            v
                     Integration service
                            |
                            v
                     Circuit breaker
                            |
                 +----------+----------+
                 |                     |
              CLOSED                OPEN
                 |                     |
                 v                     v
          Gọi upstream            Không gọi upstream
                 |                     |
           +-----+------+              |
           |            |              |
        Thành công     Lỗi/timeout     |
           |            |              |
           v            v              |
       Fresh data    Fallback policy <-+
                        |
                +-------+-------+
                |       |       |
              Cache  Secondary  Default/
              stale   source    partial
                |       |       |
                +-------+-------+
                        |
                        v
              Kiểm tra điều kiện chấp nhận
                        |
                 +------+------+
                 |             |
               Accept        Reject
                 |             |
                 v             v
          Degraded result   Fail explicitly
~~~

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Fallback** | Chiến lược thay thế khi kết quả chính không sẵn sàng | Đọc cache khi API catalog timeout |
| **Stale data** | Dữ liệu có nguồn gốc hợp lệ nhưng đã cũ hơn thời điểm hiện tại | Snapshot catalog lấy từ upstream 90 giây trước |
| **Default value** | Giá trị mặc định theo hợp đồng nghiệp vụ | Ẩn khu vực gợi ý khi recommendation API lỗi |
| **Partial response** | Chỉ trả các phần dữ liệu thực sự lấy được | Trang dashboard hiển thị catalog nhưng thiếu thống kê |
| **Secondary source** | Nguồn dữ liệu độc lập hoặc bản sao dự phòng | Đọc replica chỉ đọc khi primary bị lỗi |
| **Degraded result** | Kết quả được đánh dấu là suy giảm, kèm metadata | Dữ liệu cũ, nguồn cache, tuổi dữ liệu 90 giây |

**Fallback không đồng nghĩa với “nuốt exception rồi trả HTTP 200”.** Caller cần biết kết quả có đầy đủ và mới hay không. Nếu hợp đồng chỉ trả một DTO bình thường, người tiêu thụ có thể tưởng dữ liệu cache là dữ liệu trực tiếp vừa được xác nhận.

## 3. Circuit breaker và fallback có hai trách nhiệm khác nhau

Circuit breaker theo dõi kết quả lời gọi phụ thuộc và điều chỉnh trạng thái:

- **CLOSED:** cho phép lời gọi đi tới upstream và ghi nhận kết quả.
- **OPEN:** từ chối nhanh lời gọi mới trong thời gian chờ; không tiếp tục gây tải lên upstream đang lỗi.
- **HALF_OPEN:** cho một số lời gọi thăm dò để kiểm tra upstream đã phục hồi hay chưa.

Circuit breaker **không tự biết** cache nào phù hợp, dữ liệu nào được phép cũ hoặc default nào an toàn. Đó là quyết định của tầng fallback và nghiệp vụ.

~~~text
Caller
  |
  v
Fallback policy
  |
  v
Circuit breaker
  |
  v
Upstream API

Nếu circuit OPEN hoặc upstream lỗi:
Fallback policy -> Cache / secondary / partial / explicit error
~~~

Thứ tự có ý nghĩa:

1. Request đi qua circuit breaker.
2. Nếu circuit cho phép, HTTP client gọi upstream.
3. Circuit breaker ghi nhận thành công hoặc thất bại theo cấu hình.
4. Tầng ngoài quyết định dùng fallback khi gặp lỗi phù hợp.

Nếu đặt fallback **bên trong** phần mà circuit breaker đo, một lỗi upstream có thể bị biến thành kết quả thành công trước khi circuit breaker nhìn thấy. Khi đó circuit breaker không mở dù upstream liên tục lỗi. Thông thường cần để circuit breaker quan sát lỗi gốc rồi mới fallback ở phía ngoài.

## 4. Các kiểu fallback và điều kiện sử dụng

| Kiểu | Khi phù hợp | Điều kiện cần |
| --- | --- | --- |
| **Stale cache** | Dữ liệu tham chiếu ít thay đổi, chấp nhận độ cũ hữu hạn | Có timestamp/version, max staleness và key cache đúng phạm vi |
| **Secondary read source** | Có replica hoặc nguồn thay thế độc lập | Đã biết độ trễ replication, tính nhất quán và quyền truy cập |
| **Static/default value** | Phần chức năng không thiết yếu có giá trị mặc định an toàn | Default phải có nghĩa nghiệp vụ rõ ràng, không giả làm dữ liệu thật |
| **Partial result** | Chức năng tổng hợp từ nhiều dịch vụ độc lập | Mỗi phần có trạng thái, completeness và lỗi riêng |
| **Graceful rejection** | Không có kết quả thay thế an toàn | Trả lỗi có thể hiểu và cho phép caller thử lại sau |

### Ví dụ phù hợp

- Trang thông tin sản phẩm có thể hiển thị mô tả và hình ảnh từ cache trong một khoảng ngắn.
- Bảng dashboard nội bộ có thể hiển thị số liệu gần nhất, kèm nhãn “cập nhật lúc…”.
- Khu vực đề xuất nội dung có thể ẩn khi dịch vụ gợi ý không sẵn sàng.
- Một tác vụ báo cáo có thể trả partial result, đánh dấu rõ nguồn dữ liệu nào chưa hoàn tất.

### Ví dụ thường không phù hợp

- Dùng tồn kho cũ để xác nhận chắc chắn đơn hàng còn hàng.
- Dùng quyền truy cập cache để bỏ qua kiểm tra authorization hiện tại.
- Dùng số dư cũ để xác nhận thanh toán hoặc chuyển tiền.
- Dùng địa chỉ giao hàng cũ sau khi người dùng vừa cập nhật thông tin.
- Trả default “thành công” khi một thao tác ghi chưa biết đã được server xử lý hay chưa.

**Quy tắc:** nếu dữ liệu cũ có thể làm thay đổi quyết định không thể đảo ngược, quyền truy cập, tiền, tồn kho hoặc trạng thái giao dịch, phải ưu tiên xác minh trực tiếp hoặc fail explicitly.

## 5. Freshness budget và maximum staleness

Không nên dùng một TTL chung cho mọi cache. Mỗi loại dữ liệu cần có **freshness budget** (khoảng thời gian mong muốn dữ liệu còn mới) và **maximum staleness** (tuổi tối đa vẫn được phép sử dụng trong fallback).

Ví dụ minh họa:

| Dữ liệu | Freshness mong muốn | Maximum staleness fallback | Lý do |
| --- | ---: | ---: | --- |
| Mô tả sản phẩm | 5 phút | 24 giờ | Ít thay đổi, ít rủi ro |
| Danh mục/nhãn | 1 phút | 1 giờ | Có thể hiển thị tạm |
| Tỷ giá hiển thị tham khảo | 10 giây | 60 giây | Cần cảnh báo dữ liệu tham khảo |
| Tồn kho dùng để hiển thị | 5 giây | 30 giây | Chỉ dùng tham khảo, không xác nhận đặt hàng |
| Quyền truy cập | Theo chính sách auth | **Không dùng stale để cấp quyền** | Quyền có thể bị thu hồi |
| Số dư/đã thanh toán | Theo giao dịch | **Không dùng stale để quyết định ghi** | Tính đúng đắn tài chính |

Các con số là ví dụ để thảo luận, không phải chuẩn áp dụng. Owner nghiệp vụ và owner dữ liệu phải xác nhận theo tác động của dữ liệu cũ.

### Tính tuổi dữ liệu

Với một snapshot có thời điểm nhận từ nguồn là fetchedAt, tuổi dữ liệu có thể được tính:

\[
\text{age} = \text{now} - \text{fetchedAt}
\]

Điều kiện cơ bản để dùng stale cache:

\[
0 \leq \text{age} \leq \text{maximumStaleness}
\]

Nếu fetchedAt nằm trong tương lai do clock skew, dữ liệu thiếu timestamp hoặc metadata bị hỏng, không tự coi nó là dữ liệu mới. Cần đánh dấu không đáng tin hoặc từ chối fallback theo chính sách.

**Độ tuổi không đồng nghĩa với độ trễ replication.** Một replica có thể vừa được đọc nhưng dữ liệu bên trong đã cũ từ lâu. Với nguồn secondary, cần metadata/version của dữ liệu hoặc replication lag, không chỉ thời điểm kết nối replica.

### Cache TTL và stale fallback không nhất thiết bằng nhau

Một cache có thể có:

- **Fresh TTL:** thời gian được xem là mới để trả bình thường.
- **Stale retention:** thời gian giữ snapshot cũ để có thể fallback khi upstream lỗi.
- **Maximum staleness:** giới hạn nghiệp vụ cuối cùng; dữ liệu quá cũ phải bị từ chối.

Ví dụ: cache fresh 5 phút, giữ snapshot tối đa 24 giờ, nhưng chỉ cho fallback đến 1 giờ. Sau 1 giờ, cache có thể còn tồn tại để phục vụ điều tra hoặc refresh, nhưng không được dùng làm kết quả nghiệp vụ.

## 6. Hợp đồng kết quả suy giảm phải nói thật về nguồn dữ liệu

Một DTO thuần như ProductCatalog không đủ để biểu đạt dữ liệu đến từ upstream hay cache cũ. Có thể bọc kết quả bằng envelope:

~~~java
import java.time.Duration;
import java.time.Instant;

public record DataResult<T>(
        T data,
        boolean degraded,
        String source,
        String origin,
        Instant observedAt,
        Duration age,
        String degradationReason) {
}
~~~

Ví dụ hai kết quả:

~~~json
{
  "data": {"productId": "P-42", "name": "USB-C adapter"},
  "degraded": false,
  "source": "catalog-api",
  "origin": null,
  "observedAt": "2026-12-11T09:00:00Z",
  "age": "PT0.2S",
  "degradationReason": null
}
~~~

~~~json
{
  "data": {"productId": "P-42", "name": "USB-C adapter"},
  "degraded": true,
  "source": "cache",
  "origin": "catalog-api",
  "observedAt": "2026-12-11T08:58:00Z",
  "age": "PT2M",
  "degradationReason": "UPSTREAM_UNAVAILABLE"
}
~~~

Tên field và định dạng JSON phải theo API contract thực tế. observedAt trong ví dụ là thời điểm snapshot được lấy từ nguồn; không phải thời điểm fallback vừa đọc cache. Có thể bổ sung fetchedAt, version, completeness hoặc correlationId nếu consumer cần.

### Metadata tối thiểu nên có

- **source:** upstream, cache, secondary replica hoặc default.
- **degraded:** kết quả có suy giảm hay không.
- **age/fetchedAt:** dữ liệu được cập nhật khi nào và cũ bao lâu.
- **reason:** timeout, circuit open, rate limited, secondary source lag…
- **completeness:** đầy đủ hay chỉ có một phần.
- **version/ETag:** nếu cần đối chiếu phiên bản dữ liệu.

Không đưa thông tin nội bộ nhạy cảm như hostname, stack trace, token, cache key chứa PII hoặc exception nguyên bản vào response công khai. Consumer cần một reason code ổn định, không cần toàn bộ chi tiết hạ tầng.

## 7. Điều kiện chấp nhận stale data

Trước khi trả dữ liệu cũ, kiểm tra tất cả điều kiện có liên quan:

1. **Loại thao tác:** chỉ read path đã được phê duyệt; không dùng stale để xác nhận mutation.
2. **Độ tuổi:** age không âm và không vượt maximum staleness của loại dữ liệu.
3. **Phạm vi:** cache key bao gồm tenant, user/permission scope, locale, version và các filter ảnh hưởng kết quả.
4. **Quyền truy cập:** authorization được xác minh theo trạng thái hiện tại; stale business data không thay thế kiểm tra quyền.
5. **Tính nhất quán:** không có version mới hơn hoặc trạng thái giao dịch vừa thay đổi mà cache chưa phản ánh.
6. **Độ đầy đủ:** dữ liệu có đủ field cần thiết cho hành động hiện tại.
7. **Nguồn:** nguồn cache/replica có nguồn gốc đáng tin, không phải dữ liệu lỗi hoặc đã bị đánh dấu invalid.
8. **Hạn sử dụng:** dữ liệu chưa vượt hạn sử dụng, thời hạn pháp lý hoặc retention policy.
9. **Hợp đồng:** consumer biết kết quả đang degraded và có thể xử lý đúng.
10. **Deadline:** thời gian đọc fallback và trả kết quả vẫn nằm trong deadline của caller.

### Ma trận quyết định

| Tình huống | Fallback? | Hành vi |
| --- | --- | --- |
| GET catalog, cache 30 giây, max stale 5 phút | Có thể | Trả degraded result, ghi age/source |
| GET catalog, cache 2 giờ, max stale 5 phút | Không | Trả lỗi upstream/degraded unavailable |
| GET catalog, user vừa bị thu hồi quyền | Không | Authorization hiện tại quyết định; không dùng stale để cấp quyền |
| POST tạo đơn, upstream timeout | Không dùng dữ liệu cũ để giả kết quả | Đối soát theo idempotency key |
| GET tồn kho chỉ để hiển thị, cache 10 giây | Có thể theo hợp đồng | Gắn nhãn “tham khảo”; không xác nhận đặt hàng |
| GET số dư dùng để quyết định chuyển tiền | Không | Cần dữ liệu authoritative mới |
| API gợi ý nội dung lỗi, default là ẩn khu vực gợi ý | Có thể | Trả default có trạng thái suy giảm nếu cần |
| Cache thiếu hoặc corrupt | Không | Fail rõ ràng hoặc nguồn thay thế đã được xác minh |

## 8. Lỗi nào được phép kích hoạt fallback?

Fallback cần dựa trên **phân loại lỗi**, không phải catch Exception chung.

| Nhóm lỗi | Ví dụ | Fallback stale thường phù hợp? |
| --- | --- | --- |
| Upstream timeout | Read/response timeout đã xác định | Có thể, nếu dữ liệu được phép cũ |
| Circuit open | Circuit breaker từ chối request mới | Có thể, nếu cache đủ mới và đúng scope |
| Connection refused/reset | Upstream tạm không kết nối được | Có thể theo policy |
| HTTP 503 | Service unavailable | Có thể; xét Retry-After và retry policy |
| HTTP 429 | Rate limit | Có thể cho read path; tôn trọng Retry-After, không retry ngay |
| HTTP 502/504 | Gateway/upstream failure | Có thể cho dữ liệu tham chiếu, kiểm tra nguồn |
| HTTP 400/422 | Request sai hoặc validation | Không nên che bằng stale; sửa request |
| HTTP 401/403 | Xác thực/ủy quyền thất bại | Không; phải xử lý security |
| HTTP 404 | Không tìm thấy | Thường không; cache cũ có thể che việc tài nguyên đã bị xóa |
| Decode/schema error | JSON không đúng contract | Mặc định không; cần cảnh báo dữ liệu upstream sai |
| Cancellation của caller | Người dùng rời trang/deadline bị hủy | Không khởi động fallback mới |
| Bug lập trình | NullPointerException, IllegalStateException không mong đợi | Không |

**Lưu ý về 404:** một số API có semantics 404 tạm thời hoặc resource eventually consistent; nếu cần fallback thì phải định nghĩa riêng theo contract. Không biến mọi 404 thành “lấy cache cũ” vì có thể trả lại tài nguyên đã bị xóa hoặc không còn quyền xem.

**Lưu ý về cancellation:** fallback không được tiếp tục tạo công việc nền khi caller đã hủy, trừ khi đó là tác vụ refresh độc lập đã được thiết kế và quản lý vòng đời riêng.

## 9. Stale-if-error và stale-while-revalidate

Hai chiến lược thường được nhắc cùng nhau nhưng khác mục tiêu:

### Stale-if-error

Khi lấy dữ liệu mới thất bại, trả snapshot cũ nếu nó vẫn nằm trong giới hạn cho phép.

~~~text
Caller -> API mới
             |
          Timeout
             |
             v
       Đọc cache cũ
             |
       Age <= maxStale?
          /       \
        Có         Không
        |            |
        v            v
   Trả stale      Trả lỗi
   + metadata
~~~

Đây là fallback khi upstream không sẵn sàng. Việc trả stale phải được quyết định tại tầng nghiệp vụ, có giới hạn và observability.

### Stale-while-revalidate

Trả cache ngay để giảm latency, đồng thời khởi chạy refresh ở nền để cập nhật cache. Đây là một chiến lược khác: **upstream có thể vẫn khỏe**, chỉ là ứng dụng ưu tiên phản hồi nhanh.

~~~text
Caller -> Freshness check
             |
          Cache stale
             |
       +-----+-----+
       |           |
       v           v
   Trả cache    Refresh nền có giới hạn
   ngay         -> Upstream -> update cache
~~~

Refresh nền cần có:

- Giới hạn concurrency và số refresh đang chạy theo key.
- Single-flight/coalescing để 100 caller không tạo 100 refresh giống nhau.
- Deadline và timeout riêng.
- Retry budget, rate limit và circuit breaker.
- Cancellation/lifecycle độc lập với request đã trả kết quả.
- Kiểm soát thứ tự version để refresh cũ không ghi đè snapshot mới hơn.

**Không đồng nhất hai chiến lược:** stale-if-error chỉ dùng stale khi đường lấy dữ liệu mới lỗi; stale-while-revalidate chủ động chấp nhận stale trong lúc refresh.

### HTTP cache directives không thay thế business policy

HTTP caching có các directive như Cache-Control: max-age, must-revalidate và những extension như stale-while-revalidate/stale-if-error được mô tả trong RFC 5861. Chúng điều khiển cache HTTP theo ngữ nghĩa giao thức. Cache ứng dụng (Redis/Caffeine/DB snapshot) vẫn cần policy riêng về tenant, authorization, version, dữ liệu nhạy cảm và hành động nghiệp vụ. Không suy ra “HTTP cache cho phép stale” nghĩa là mọi business operation đều được phép dùng dữ liệu cũ.

## 10. Fallback phải giữ đúng ranh giới bảo mật

Một trong những lỗi nguy hiểm nhất là cache key không bao gồm thông tin phân vùng. Ví dụ cache catalog theo productId nhưng response còn phụ thuộc tenant hoặc quyền xem giá nội bộ. Khi upstream lỗi, fallback có thể trả dữ liệu của tenant A cho tenant B.

Cache key cần bao gồm mọi chiều có thể thay đổi kết quả:

~~~text
catalog:
  tenant={tenantId}
  permissionScope={scopeVersion}
  locale={locale}
  catalogVersion={version}
  product={productId}
~~~

Không phải mọi ứng dụng đều cần tất cả field trên; nguyên tắc là **key phải đại diện đầy đủ cho ngữ cảnh dữ liệu**. Nếu quyền bị thu hồi, tăng scope version hoặc invalidation phải làm cache cũ không còn được truy cập.

### Không cache credential cùng dữ liệu nghiệp vụ

- Không lưu access token, refresh token hoặc Authorization header trong snapshot.
- Không đưa PII/secret vào cache key theo dạng raw string dễ lộ qua metrics/log.
- Mã hóa và giới hạn quyền truy cập cache nếu dữ liệu nhạy cảm.
- Không dùng stale cache để bỏ qua xác thực người gọi.
- Phân biệt cache dữ liệu public với cache dữ liệu theo user/tenant.

## 11. Ví dụ Java: snapshot cache có maximum staleness

Ví dụ dưới đây mô tả cache local đồng bộ để làm rõ quyết định tuổi dữ liệu. Trong ứng dụng reactive hoặc cache Redis/network, thay interface bằng API bất đồng bộ phù hợp; không block event loop khi đọc cache từ xa.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

public record Snapshot<T>(
        T data,
        Instant fetchedAt,
        String source,
        String version) {
}

public record DegradedResult<T>(
        T data,
        boolean degraded,
        String source,
        String origin,
        Instant observedAt,
        Duration age,
        String reason) {
}

public interface SnapshotCache<T> {
    Optional<Snapshot<T>> find(String key);
    void put(String key, Snapshot<T> snapshot);
}

public final class StalePolicy {
    private final Clock clock;

    public StalePolicy(Clock clock) {
        this.clock = clock;
    }

    public <T> Optional<DegradedResult<T>> fallback(
            Snapshot<T> snapshot,
            Duration maxStaleness,
            String reason) {

        Instant now = clock.instant();
        Duration age = Duration.between(snapshot.fetchedAt(), now);

        if (age.isNegative() || age.compareTo(maxStaleness) > 0) {
            return Optional.empty();
        }

        return Optional.of(new DegradedResult<>(
                snapshot.data(),
                true,
                "cache",
                snapshot.source(),
                snapshot.fetchedAt(),
                age,
                reason));
    }
}
~~~

Điểm quan trọng:

- fetchedAt là thời điểm snapshot lấy được dữ liệu từ nguồn, không phải lúc ghi cache.
- Tuổi âm bị từ chối vì timestamp tương lai có thể là clock skew hoặc metadata lỗi.
- maxStaleness là policy của loại dữ liệu, không phải TTL lưu trữ của cache.
- reason là mã ổn định do ứng dụng định nghĩa; không đưa exception thô vào API response.
- Với cache phân tán, cần xem xét timestamp từ nguồn và sai lệch đồng hồ giữa node.

### Không làm mới cache bằng dữ liệu cũ hơn

Nếu hai refresh chạy đồng thời, request A bắt đầu trước nhưng kết thúc sau request B. Nếu A ghi snapshot cũ sau B, cache có thể bị lùi version. Cần kiểm tra version/ETag/sequence hoặc compare-and-set:

~~~text
Refresh A: version 10 ----------- hoàn tất muộn
Refresh B:       version 11 -- hoàn tất sớm, ghi cache

Nếu A ghi đè vô điều kiện:
cache version 11 -> version 10 (regression)

Đúng:
chỉ ghi snapshot mới nếu version/sequence mới hơn
~~~

Timestamp đơn thuần không luôn đủ để so sánh nếu clock không đồng bộ. Nếu nguồn cung cấp version đơn điệu, ETag hoặc sequence, ưu tiên dùng metadata đó.

## 12. Spring WebClient: circuit breaker ở trong, fallback ở ngoài

Với Spring WebClient và Resilience4j Reactor module, có thể đặt circuit breaker lên publisher HTTP, sau đó mới dùng onErrorResume để quyết định fallback:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.core.Exceptions;
import java.util.concurrent.CancellationException;

public final class CatalogService {
    private final WebClient webClient;
    private final io.github.resilience4j.circuitbreaker.CircuitBreaker breaker;
    private final SnapshotCache<Catalog> cache;
    private final StalePolicy stalePolicy;
    private final Duration maxStaleness = Duration.ofMinutes(5);
    private final Clock clock;

    public CatalogService(
            WebClient webClient,
            io.github.resilience4j.circuitbreaker.CircuitBreaker breaker,
            SnapshotCache<Catalog> cache,
            Clock clock) {
        this.webClient = webClient;
        this.breaker = breaker;
        this.cache = cache;
        this.clock = clock;
        this.stalePolicy = new StalePolicy(clock);
    }

    public Mono<DegradedResult<Catalog>> getCatalog(
            String tenantId, String catalogId) {

        String cacheKey = tenantId + ":" + catalogId;

        Mono<Catalog> remote = webClient.get()
                .uri("/v1/catalogs/{id}", catalogId)
                .header("X-Tenant-ID", tenantId)
                .retrieve()
                .bodyToMono(Catalog.class)
                .timeout(Duration.ofSeconds(2))
                .transformDeferred(CircuitBreakerOperator.of(breaker));

        return remote
                .map(catalog -> {
                    Snapshot<Catalog> snapshot = new Snapshot<>(
                            catalog, clock.instant(), "catalog-api", null);
                    cache.put(cacheKey, snapshot);
                    return new DegradedResult<>(
                            catalog, false, "catalog-api", null,
                            snapshot.fetchedAt(),
                            Duration.between(snapshot.fetchedAt(), clock.instant()),
                            null);
                })
                .onErrorResume(this::isAvailabilityFailure,
                        error -> staleCatalog(cacheKey, error));
    }

    private boolean isAvailabilityFailure(Throwable error) {
        Throwable unwrapped = Exceptions.unwrap(error);
        if (Exceptions.isCancel(unwrapped)
                || unwrapped instanceof CancellationException) {
            return false;
        }
        if (unwrapped instanceof CallNotPermittedException) {
            return true;
        }
        if (unwrapped instanceof java.util.concurrent.TimeoutException) {
            return true;
        }
        if (unwrapped instanceof WebClientRequestException requestError) {
            Throwable cause = requestError.getCause();
            // Chỉ nhận các lỗi kết nối/I-O đã xác định; không fallback TLS/config sai.
            return cause instanceof ConnectException
                    || cause instanceof SocketException
                    || cause instanceof SocketTimeoutException
                    || cause instanceof UnknownHostException;
        }
        if (unwrapped instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 429 || status == 502
                    || status == 503 || status == 504;
        }
        return false;
    }

    private Mono<DegradedResult<Catalog>> staleCatalog(
            String cacheKey, Throwable originalError) {
        return Mono.defer(() -> {
            Optional<Snapshot<Catalog>> cached = cache.find(cacheKey);
            if (cached.isEmpty()) {
                return Mono.error(originalError);
            }
            Optional<DegradedResult<Catalog>> stale =
                    stalePolicy.fallback(
                            cached.get(), maxStaleness,
                            "CATALOG_UPSTREAM_UNAVAILABLE");
            return stale.<Mono<DegradedResult<Catalog>>>map(Mono::just)
                    .orElseGet(() -> Mono.error(originalError));
        });
    }

    public record Catalog(String id, String displayName) {}
}
~~~

**Đây là ví dụ cấu trúc, cần hoàn thiện theo ứng dụng thực tế:**

- SnapshotCache ở ví dụ được giả định là cache local non-blocking; không dùng implementation Redis blocking trực tiếp trên event loop.
- tenantId phải được lấy từ security context đã xác minh, không tin header do caller tùy ý cung cấp.
- Cache key minh họa gồm tenant và catalog ID; bổ sung locale, permission/version nếu dữ liệu phụ thuộc chúng.
- clock được inject để test. Snapshot thực tế nên dùng timestamp/version của nguồn khi phù hợp.
- WebClientRequestException không phải lúc nào cũng lỗi tạm thời; ví dụ chỉ nhận một số lỗi connect/socket/DNS và loại trừ TLS certificate, hostname, URI hoặc cấu hình sai.
- Cancellation được loại khỏi classifier nên không kích hoạt fallback mới.
- Circuit breaker bao quanh publisher upstream; fallback nằm **sau** nó nên breaker vẫn ghi nhận lỗi gốc.
- HTTP 429 có thể có Retry-After; nếu quyết định dùng stale thay vì chờ, vẫn phải tuân thủ rate policy cho các request mới/refresh nền.

### Phân biệt lỗi upstream và lỗi do cache

Nếu cache read ném exception, không được báo rằng stale data đã được trả. Có thể log/cache metric riêng và trả lỗi gốc hoặc một lỗi fallback unavailable theo contract. Không để lỗi cache che nguyên nhân gốc của circuit breaker.

## 13. Fallback không được làm circuit breaker ghi nhận thành công giả

Hai thứ tự sau khác nhau:

~~~java
// Ý tưởng đúng: breaker nhìn thấy lỗi upstream trước fallback.
remoteCall
    .transformDeferred(CircuitBreakerOperator.of(circuitBreaker))
    .onErrorResume(error -> useFallback(error));
~~~

~~~java
// Cần thận trọng: fallback nằm bên trong phần breaker đo.
remoteCall
    .onErrorResume(error -> useFallback(error))
    .transformDeferred(CircuitBreakerOperator.of(circuitBreaker));
~~~

Ở mẫu thứ hai, nếu fallback phát dữ liệu thành công, circuit breaker có thể thấy một kết quả thành công và không ghi nhận lỗi upstream. Nếu mục tiêu là circuit breaker bảo vệ **dịch vụ phụ thuộc**, đó thường là sai vị trí. Nếu mục tiêu breaker bảo vệ cả workflow bao gồm cache, semantics lại khác; phải cấu hình và đặt tên metric rõ ràng.

**Không tạo vòng gọi:** fallback không được gọi ngược chính service đang bị circuit open qua cùng route. Nếu secondary source cũng phụ thuộc vào cùng hạ tầng lỗi, nó không phải fallback độc lập.

## 14. Fallback với retry và Retry-After

Retry và fallback không phải hai lựa chọn loại trừ nhau. Có thể có quy trình:

1. Thử request chính.
2. Nếu 429/503 và request replay-safe, đọc Retry-After.
3. Nếu còn deadline, còn retry budget và wait + minimum margin nằm trong ngân sách, chờ rồi thử lại.
4. Nếu circuit mở, deadline hết hoặc hết attempts, kiểm tra stale cache.
5. Nếu stale cache không đạt điều kiện, trả lỗi rõ ràng.

~~~text
Upstream call
    |
    +-- 2xx --> Cập nhật cache --> Fresh result
    |
    +-- 429/503 --> Retry-After / retry budget
                       |
                  Có thể retry?
                    /       \
                  Có         Không
                  |            |
             Thử lại       Fallback policy
                              |
                        Stale có hợp lệ?
                           /      \
                         Có        Không
                         |           |
                      Degraded    Fail explicitly
~~~

Nếu server yêu cầu chờ 60 giây nhưng deadline caller còn 3 giây, không chờ 3 giây rồi gửi lại. Có thể **trả stale** nếu dữ liệu được phép cũ và đủ tuổi; nếu không, trả lỗi. Retry-After vẫn được tôn trọng cho những request mới hoặc refresh nền.

## 15. Fallback dữ liệu một phần trong hệ thống tổng hợp

Giả sử một trang hồ sơ tổng hợp dữ liệu từ ba dịch vụ:

- **Profile API:** tên và ảnh đại diện.
- **Order API:** đơn hàng gần đây.
- **Recommendation API:** nội dung gợi ý.

Không phải mọi dependency đều có mức độ quan trọng như nhau:

| Thành phần | Mức quan trọng | Fallback hợp lý |
| --- | --- | --- |
| Profile | Cao | Stale rất ngắn nếu quyền truy cập còn hợp lệ |
| Orders | Cao đối với lịch sử giao dịch | Cache có giới hạn và gắn thời điểm; thao tác ghi phải đọc authoritative |
| Recommendations | Thấp | Ẩn khu vực hoặc trả danh sách rỗng với trạng thái suy giảm |

Một envelope tổng hợp:

~~~json
{
  "profile": {
    "status": "FRESH",
    "data": {"displayName": "An"}
  },
  "orders": {
    "status": "STALE",
    "data": [],
    "ageSeconds": 45
  },
  "recommendations": {
    "status": "UNAVAILABLE",
    "data": null
  }
}
~~~

Đây chỉ là một hợp đồng minh họa. Nếu caller cần phân biệt partial result, mỗi section phải có trạng thái rõ ràng. Không thay recommendation lỗi bằng [] nếu [] vốn có nghĩa “không có gợi ý nào”; hai tình huống có ngữ nghĩa khác nhau.

### Completeness và dữ liệu phụ thuộc lẫn nhau

Một dashboard có thể chấp nhận thiếu biểu đồ phụ, nhưng không thể ghép số liệu doanh thu mới với số lượng đơn cũ rồi trình bày như cùng một snapshot. Nếu dữ liệu có quan hệ tính toán, cần:

- Timestamp hoặc version cho từng phần.
- Quy tắc độ lệch thời gian tối đa giữa các nguồn.
- Đánh dấu PARTIAL/INCONSISTENT nếu không thể ghép đáng tin.
- Tránh tính tổng từ những phần có snapshot khác thời điểm mà không công bố điều đó.

## 16. Điều kiện fail-closed và fail-open

**Fail-open** nghĩa là tiếp tục cung cấp một kết quả thay thế khi dependency lỗi. **Fail-closed** nghĩa là từ chối hành động khi không thể xác minh điều kiện cần thiết.

| Lĩnh vực | Hướng ưu tiên | Lý do |
| --- | --- | --- |
| Gợi ý nội dung, ảnh phụ | Fail-open | Chức năng không cốt lõi, có default an toàn |
| Catalog description | Có thể fail-open có giới hạn | Dữ liệu cũ thường ít tác động, nhưng vẫn cần age |
| Giá hiển thị tham khảo | Tùy contract, có nhãn stale | Không được dùng làm giá chốt giao dịch |
| Tồn kho đặt hàng | Fail-closed cho quyết định ghi | Phải xác nhận số lượng authoritative |
| Authorization/entitlement | Fail-closed | Không được cấp quyền từ dữ liệu stale |
| Thanh toán/số dư | Fail-closed | Rủi ro tài chính và tính nhất quán |
| Chống gian lận/risk score | Theo policy an toàn được phê duyệt | Bỏ qua kiểm tra có thể tạo rủi ro lớn |
| Audit/compliance | Không bỏ qua ghi nhận bắt buộc | Mất audit có thể vi phạm nghĩa vụ |

Fail-open không phải lúc nào cũng “trả 200”. Ứng dụng có thể trả một degraded status, một phần dữ liệu hoặc trạng thái “tạm thời không có”. Hợp đồng HTTP và nghiệp vụ cần thể hiện điều đó.

## 17. Cache miss, cache lỗi và fallback lồng nhau

Ba trường hợp khác nhau:

1. **Cache miss:** chưa có snapshot; không thể dùng stale.
2. **Cache hit nhưng quá cũ:** có dữ liệu nhưng không được chấp nhận theo max staleness.
3. **Cache backend lỗi:** không xác định được snapshot; không giả định cache rỗng hay vẫn dùng được.

Nếu có nhiều tầng fallback (primary -> replica -> cache -> default), giới hạn độ sâu và deadline:

~~~text
Primary API
    |
    v
Read replica (deadline 150 ms)
    |
    v
Local/remote cache (deadline 30 ms)
    |
    v
Approved default/partial
    |
    v
Explicit unavailable
~~~

Mỗi tầng cần độc lập hoặc có failure mode được hiểu rõ. Nếu cache Redis dùng chung cluster với upstream đang lỗi do network partition, gọi Redis có thể không giúp gì mà còn kéo dài deadline. Một local snapshot bounded có thể phù hợp hơn cho một số dữ liệu; đổi lại phải xử lý version, dung lượng và phân vùng.

**Tránh fallback recursion:** cache error không được kích hoạt cùng fallback handler lặp lại chính nó; secondary source không được route qua cùng circuit đang open; default không được dùng để che bug mapping.

## 18. Observability: phải nhìn thấy khi hệ thống đang suy giảm

Fallback thành công về mặt HTTP có thể che giấu sự cố upstream nếu chỉ đo status 200. Cần metric riêng:

- **Fallback rate** theo dependency, endpoint và reason.
- **Stale result rate**, age P50/P95/P99 và tỷ lệ vượt freshness budget.
- **Cache hit/miss**, cache read/write error, eviction và snapshot version.
- **Circuit breaker state** và số lời gọi bị từ chối do OPEN.
- **Primary upstream success/error/timeout** độc lập với kết quả cuối cùng trả caller.
- **Degraded response count**, partial completeness và default usage.
- **Retry attempts**, Retry-After wait, remaining deadline và retry budget exhausted.
- **Fallback latency** và tổng latency caller.

Log nên chứa correlation ID, dependency name, reason code, source và age. Không log body nhạy cảm hoặc raw cache key có PII. Metrics tag phải có cardinality thấp; không dùng productId/userId làm tag mặc định.

Ví dụ log cấu trúc:

~~~json
{
  "event": "http_fallback_used",
  "dependency": "catalog-api",
  "reason": "CIRCUIT_OPEN",
  "source": "cache",
  "ageSeconds": 82,
  "maxStalenessSeconds": 300,
  "degraded": true,
  "requestId": "req-42"
}
~~~

**Không chỉ đo số lần fallback.** Nếu fallback rate tăng từ 0,1% lên 20% nhưng API response vẫn 200, người vận hành cần cảnh báo ngay; nếu không, hệ thống có thể trả dữ liệu cũ hàng giờ mà dashboard tổng hợp vẫn xanh.

## 19. Kiểm thử fallback và circuit breaker

Một test tốt phải xác minh cả **kết quả**, **metadata**, **tác động upstream** và **tài nguyên**.

| Tình huống | Mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Upstream thành công | Trả 200 và dữ liệu mới | Fresh result, cache được cập nhật |
| Upstream timeout | Delay vượt response timeout | Stale được trả nếu trong max age |
| Circuit OPEN | Circuit breaker từ chối lời gọi | Không gửi HTTP request tới upstream |
| Half-open thành công | Probe trả 200 | Circuit chuyển CLOSED theo policy |
| Half-open thất bại | Probe timeout/5xx | Circuit trở lại OPEN |
| Cache miss + upstream lỗi | Không có snapshot | Fail rõ ràng, không tạo default giả |
| Cache quá cũ | Age > max staleness | Từ chối stale |
| Timestamp tương lai | Clock skew hoặc metadata lỗi | Không coi là fresh |
| Cache backend lỗi | Read cache throw | Phân loại cache failure, không báo đã fallback |
| 401/403 | Auth upstream trả lỗi | Không dùng stale để vượt kiểm soát quyền |
| 404 tài nguyên đã xóa | Upstream trả 404 | Không trả resource cũ nếu contract không cho phép |
| Caller cancel | Hủy trước khi fallback | Không tạo fallback request mới |
| Tenant isolation | Hai tenant cùng product ID | Không trả chéo cache |
| Permission revoked | Quyền vừa bị thu hồi | Authorization hiện tại vẫn chặn |
| Partial response | Một dependency lỗi | Section status/completeness chính xác |
| Version regression | Refresh cũ hoàn tất muộn | Không ghi đè snapshot mới hơn |
| Upstream 429 + Retry-After | Header yêu cầu chờ dài | Không retry sớm; stale chỉ dùng nếu policy cho phép |
| Fallback rate tăng | Tạo lỗi hàng loạt | Metrics/alert nhận diện upstream failure |

### Test điều kiện age bằng Clock cố định

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class StalePolicyTest {
    @Test
    void acceptsSnapshotWithinMaximumStaleness() {
        Instant now = Instant.parse("2026-12-11T09:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        StalePolicy policy = new StalePolicy(clock);
        Snapshot<String> snapshot = new Snapshot<>(
                "catalog-v1",
                now.minusSeconds(60),
                "cache",
                "v1");

        var result = policy.fallback(
                snapshot, Duration.ofMinutes(5), "UPSTREAM_TIMEOUT");

        assertTrue(result.isPresent());
        assertTrue(result.get().degraded());
        assertEquals(Duration.ofSeconds(60), result.get().age());
    }

    @Test
    void rejectsSnapshotOlderThanMaximumStaleness() {
        Instant now = Instant.parse("2026-12-11T09:00:00Z");
        StalePolicy policy = new StalePolicy(
                Clock.fixed(now, ZoneOffset.UTC));
        Snapshot<String> snapshot = new Snapshot<>(
                "catalog-v1", now.minusSeconds(600), "cache", "v1");

        assertTrue(policy.fallback(
                snapshot, Duration.ofMinutes(5), "UPSTREAM_TIMEOUT")
                .isEmpty());
    }
}
~~~

Các test trên kiểm tra policy tuổi dữ liệu, không kiểm thử HTTP transport hoặc circuit breaker. Những thành phần đó cần test riêng với fake ExchangeFunction/mock server và Resilience4j state transition phù hợp.

## 20. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Fallback mọi exception | Che bug, validation và auth failure | Classify lỗi availability rõ ràng |
| Trả cache cũ không có metadata | Caller tưởng dữ liệu mới | Degraded envelope, source và age |
| Dùng stale cho payment/authorization | Giao dịch sai hoặc cấp quyền sai | Fail-closed/đọc authoritative |
| Không giới hạn maximum staleness | Dữ liệu cũ không xác định thời gian | Policy riêng cho từng loại dữ liệu |
| Dùng cache key chỉ theo ID | Rò dữ liệu giữa tenant/permission | Phân vùng key đầy đủ |
| Fallback nằm trong breaker | Breaker có thể đếm fallback là success | Đặt breaker quanh upstream, fallback ở ngoài |
| Fallback gọi cùng upstream lần nữa | Đệ quy hoặc tiếp tục gây tải | Chọn nguồn độc lập và bounded |
| Cache read lỗi nhưng báo stale thành công | Che sự cố cache | Quan sát cache failure và trả lỗi phù hợp |
| Dùng timestamp tương lai như dữ liệu mới | Clock skew làm vượt freshness | Từ chối hoặc xử lý clock uncertainty |
| Cache refresh ghi đè version mới | Snapshot bị lùi | Compare-and-set/version check |
| Trả empty list cho dependency lỗi | Nhầm “không có dữ liệu” với “không lấy được” | Phân biệt EMPTY và UNAVAILABLE |
| Fallback sau cancellation | Làm việc thừa, giữ tài nguyên | Propagate cancellation |
| Không đo fallback rate | Upstream hỏng bị che bởi HTTP 200 | Metric/alert riêng |
| Dùng stale cho quyết định ghi | Tạo trạng thái không nhất quán | Xác minh authoritative trước mutation |

## 21. Checklist trước khi đưa fallback vào production

- [ ] Xác định dependency nào được phép fallback và owner nghiệp vụ đã chấp nhận.
- [ ] Phân loại lỗi availability riêng với 4xx, auth, validation, decode và bug.
- [ ] Có freshness budget, maximum staleness và timestamp/version đáng tin.
- [ ] Cache key bảo đảm tenant, locale, permission và filter isolation.
- [ ] Authorization hiện tại luôn được kiểm tra; cache không cấp quyền thay security system.
- [ ] Kết quả degraded có source, age, reason và completeness.
- [ ] Circuit breaker nhìn thấy lỗi upstream gốc trước khi fallback.
- [ ] Retry/Retry-After và deadline không bị fallback làm mất kiểm soát.
- [ ] Cache miss, cache quá cũ và cache backend lỗi có hành vi riêng.
- [ ] Secondary source thực sự độc lập và có replication lag policy.
- [ ] Fallback không thực hiện mutation hoặc tạo side effect ngoài ý muốn.
- [ ] Cancellation được truyền; body và connection được giải phóng.
- [ ] Refresh nền có single-flight, concurrency limit, deadline và version guard.
- [ ] Có metric primary failure, circuit state, fallback rate, stale age và partial result.
- [ ] Có test 401/403, 404, cache miss, stale expiry, tenant isolation, cancel và recovery.

## 22. Câu hỏi tự kiểm tra

1. Circuit breaker OPEN có tự chọn cache fallback không? Thành phần nào quyết định?
2. Vì sao phải đặt fallback bên ngoài publisher mà circuit breaker quan sát?
3. Fresh TTL và maximum staleness khác nhau như thế nào?
4. Một snapshot có age 10 phút nhưng max staleness là 5 phút: có được trả không?
5. Vì sao timestamp tương lai cần bị từ chối hoặc xử lý riêng?
6. Tại sao cache key theo product ID có thể gây rò dữ liệu tenant?
7. Một request 401 có nên kích hoạt stale fallback không?
8. Vì sao không dùng stale inventory để xác nhận đơn hàng?
9. Stale-if-error khác stale-while-revalidate ở điểm nào?
10. Một partial response cần metadata gì để consumer không nhầm là đầy đủ?
11. Nếu caller cancel, có nên bắt cancellation rồi đọc cache không?
12. Vì sao metric HTTP 200 không đủ để kết luận dependency đang khỏe?
13. Nếu hai refresh hoàn tất sai thứ tự, cache cần cơ chế nào để tránh lùi version?
14. Retry-After 60 giây nhưng deadline còn 3 giây: stale fallback có tự động hợp lệ không?
15. Khi cache backend cũng lỗi, ứng dụng nên ghi nhận tình huống đó như thế nào?

**Đáp án gợi ý:** (1) Không; tầng fallback policy quyết định. (2) Để breaker ghi nhận lỗi upstream thay vì kết quả thay thế. (3) Fresh TTL là khoảng dữ liệu được xem mới; max stale là giới hạn cuối được phép dùng khi fallback. (4) Không. (5) Có thể là clock skew hoặc metadata hỏng. (6) Dữ liệu có thể phụ thuộc tenant/permission/locale. (7) Không; cần sửa authentication/authorization. (8) Có thể xác nhận số lượng không còn đúng và bán vượt tồn. (9) Một cái dùng stale khi lấy mới lỗi; cái kia trả stale ngay trong khi refresh nền. (10) Status từng section, source, age và completeness. (11) Không; phải propagate cancellation. (12) Fallback có thể che lỗi upstream bằng response thành công. (13) Version/sequence guard hoặc compare-and-set. (14) Không; phải đánh giá tuổi, quyền và điều kiện nghiệp vụ. (15) Metric/log riêng, không tuyên bố stale đã được trả.

## Tài liệu tham khảo

- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): state machine, sliding window và các cấu hình circuit breaker.
- [Resilience4j — Reactor](https://resilience4j.readme.io/docs/examples-1): cách kết hợp circuit breaker và reactive publisher.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): vòng đời request/response và xử lý body reactive.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache freshness, validation và directive của HTTP cache.
- [RFC 5861 — HTTP Cache-Control Extensions](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate và stale-if-error.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics, status code và Retry-After.

**Ghi nhớ:** Fallback là một **quyết định nghiệp vụ có giới hạn**, không phải cách biến mọi lỗi thành thành công. Chỉ chấp nhận stale data khi biết nguồn, tuổi, phạm vi tenant/quyền, mức đầy đủ và tác động của dữ liệu cũ; kết quả phải được đánh dấu suy giảm. Circuit breaker bảo vệ upstream, cache cung cấp một nguồn thay thế, còn policy nghiệp vụ quyết định có được trả kết quả đó hay phải fail explicitly.
