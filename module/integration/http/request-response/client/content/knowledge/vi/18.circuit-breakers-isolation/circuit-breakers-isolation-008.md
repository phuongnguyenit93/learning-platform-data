# Phục hồi có kiểm soát để tránh dồn tải khi dịch vụ hoạt động trở lại

## 1. Tình huống: dịch vụ đã khỏe nhưng lại sập ngay sau khi hồi phục

Giả sử ứng dụng Đặt hàng có 20 replica của Order API, mỗi replica gọi Inventory API để kiểm tra tồn kho. Trong một sự cố, Inventory không truy cập được trong 40 giây. Circuit breaker ở phía Order chuyển sang `OPEN`, từ chối những cuộc gọi mới để giảm áp lực. Sau đó Inventory được khởi động lại và bắt đầu trả HTTP 200. Breaker trên các replica lần lượt chuyển `HALF_OPEN`, nhận một số probe thành công rồi trở lại `CLOSED`.

Tình huống xấu có thể xảy ra **ngay sau tín hiệu phục hồi**:

- Nhiều replica cùng mở circuit, cho lượng request lớn quay lại quá sớm.
- Hàng đợi tác vụ cũ được xả ra đồng loạt; không ít tác vụ đã hết deadline nhưng vẫn cố gửi HTTP.
- Client, gateway và service mesh cùng retry những request thất bại trước đó.
- DNS cache, TCP/TLS connections, thread pool và cache ứng dụng phải warm up cùng lúc.
- Inventory vừa khởi động, database pool hoặc cache chưa sẵn sàng, lại chịu đột biến tải và bắt đầu trả 503.
- Breaker lại `OPEN`, toàn hệ thống lặp vòng **mở → thử → đóng → quá tải → mở**.

Hiện tượng nhiều caller cùng đổ vào một tài nguyên vừa sẵn sàng được gọi là **thundering herd**. Trong tích hợp HTTP, vấn đề không chỉ là biết server trả 200 hay chưa; vấn đề là **đưa traffic trở lại với tốc độ mà server chịu được**.

Bài này thuộc chương **Ngắt mạch và cô lập** trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. Phạm vi module là thiết kế HTTP client tin cậy, từ URI, header, phương thức và response đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử mạng bất thường với JDK HttpClient, Spring RestClient/WebClient cùng các transport phù hợp. Chủ đề trực tiếp là **phục hồi có kiểm soát để tránh dồn tải khi dịch vụ hoạt động trở lại**.

Sau khi học, bạn sẽ:

1. Giải thích tại sao `HALF_OPEN → CLOSED` **không tự đồng nghĩa** có cơ chế tăng tải dần.
2. Phân biệt các giới hạn **request rate**, **concurrency**, **connection pool**, **queue** và **overall deadline**.
3. Thiết kế chính sách phục hồi theo giai đoạn: probe, mở traffic một phần, quan sát rồi tăng dần.
4. Phối hợp circuit breaker với bulkhead, rate limiter, exponential backoff, jitter và `Retry-After`.
5. Xử lý hàng đợi cũ, cache stampede, nhiều replica và các thao tác ghi có side effect.
6. Sử dụng Resilience4j, Spring RestClient/WebClient trong ví dụ triển khai có giới hạn rõ.
7. Kiểm thử được **số HTTP attempt thực đến upstream**, không chỉ trạng thái breaker hoặc HTTP status phía ứng dụng.

> **Phạm vi kỹ thuật:** Các đoạn Java dùng Java 17+, Spring Framework 6.x, Reactor và Resilience4j 2.x theo các API thường gặp. Tên property/dependency/metric và khả năng tích hợp tự động thay đổi theo phiên bản; dự án phải khóa BOM Spring Boot/Spring Cloud tương thích và kiểm chứng implementation. Các ngưỡng trong bài chỉ là **số minh họa**, không phải giá trị production mặc định.

## 2. Thundering herd xuất hiện theo những con đường nào?

```mermaid
flowchart LR
    A["Nhiều client/replica\ncùng phát hiện hồi phục"] --> D["Làn sóng request"]
    B["Retry/backoff\nkhông jitter"] --> D
    C["Queue tồn đọng\nvà cache hết TTL"] --> D
    D --> E["Gateway / sidecar / pool"]
    E --> F["Inventory API vừa phục hồi"]
    F --> G{"Quá capacity?"}
    G -->|Có| H["Latency tăng, 429/503/timeout"]
    H --> I["Retry và breaker lại OPEN"]
    I --> D
    G -->|Không| J["Ổn định, tăng dần traffic"]
```

Một đợt hồi phục thường có **nhiều nguồn traffic trùng thời điểm**:

| Nguồn dồn tải | Ví dụ | Cách giảm |
| --- | --- | --- |
| Circuit breaker đóng cùng lúc | Nhiều JVM hết `waitDurationInOpenState` gần nhau | Giới hạn traffic sau probe; tránh đồng bộ retry |
| Retry đồng pha | 5.000 client cùng backoff chính xác 1 s | Jitter và total retry budget |
| Queue backlog | Job hết hạn vẫn đợi trong executor | Kiểm tra deadline và loại bỏ tác vụ quá hạn |
| Cache stampede | Một cache key vừa hết TTL, 1.000 request cùng fetch | Request coalescing/singleflight, TTL jitter, stale-if-allowed |
| Scale-out | 20 pod mới cùng warm up HTTP connections | Warm-up giới hạn, kiểm soát readiness và aggregate quota |
| Polling đồng bộ | Mọi client poll đúng đầu phút | Jitter thời điểm poll và `Retry-After` |
| Nhiều hop cùng retry | App x3, gateway x2, mesh x2 | Một retry budget phối hợp giữa các tầng |
| HTTP/2 multiplex | Một connection có thể mang nhiều stream | Giới hạn stream/in-flight, không chỉ số socket |

**Tăng kích thước pool không phải biện pháp chống herd.** Nếu upstream chịu tối đa vài trăm request/giây, tăng connection pool từ 50 lên 500 có thể chỉ đưa lỗi đến nhanh hơn.

## 3. Breaker phục hồi là cần nhưng chưa đủ

Circuit breaker thường có ba trạng thái:

| Trạng thái | Mục tiêu | Hành vi với call mới |
| --- | --- | --- |
| `CLOSED` | Cho phép call, đo lỗi/chậm trên sliding window | Đi qua nếu không bị lớp bảo vệ khác chặn |
| `OPEN` | Cắt tải tới dependency đang lỗi | Thường từ chối trước HTTP transport |
| `HALF_OPEN` | Thăm dò khả năng phục hồi | Chỉ một số call có permission |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi/chậm đủ mẫu và vượt ngưỡng
    OPEN --> HALF_OPEN: Hết wait + có điều kiện probe
    HALF_OPEN --> CLOSED: Probe đạt health policy
    HALF_OPEN --> OPEN: Probe không đạt health policy
```

**Điểm quan trọng:** trong thiết kế thông thường, khi các probe `HALF_OPEN` đủ tốt và breaker chuyển `CLOSED`, breaker **có thể cho phép toàn bộ traffic theo quy tắc CLOSED**. Nó không tự đặt hạn mức 10%, 25%, 50% traffic rồi tăng dần. Nếu cần **ramp-up**, phải thiết kế một lớp admission/rate/concurrency control bổ sung.

Ngoài ra:

- Chuyển `OPEN → HALF_OPEN` có thể là **lazy** khi request tiếp theo tới, không phải một health probe tự được gửi sau đúng N giây.
- `permittedNumberOfCallsInHalfOpenState` là **số probe được phép** theo policy, không phải giới hạn tổng request/giây sau khi `CLOSED`.
- Những request được phép khi `CLOSED` **trước đó** vẫn có thể đang chạy sau khi breaker `OPEN`.
- Một request bị breaker chặn thường không có HTTP response mới từ upstream; `CallNotPermittedException` không phải HTTP `503` của server.
- Breaker của nhiều replica thường có **state riêng**, không tự đồng bộ trên toàn cụm.

## 4. Tách hai vòng điều khiển: bảo vệ sức khỏe và điều tiết tải

Nên mô hình hóa thành **hai câu hỏi độc lập**:

1. **Có nên thử upstream không?** Circuit breaker dựa trên health/outcome quyết định.
2. **Nếu được phép thử, được gửi bao nhiêu?** Rate limiter/bulkhead/queue admission quyết định.

```mermaid
flowchart TD
    A["Order request, deadline còn hiệu lực"] --> B["Admission controller"]
    B --> C{"RPS / concurrency / queue budget?"}
    C -->|Không| D["Load shed hoặc degraded"]
    C -->|Có| E["Circuit breaker"]
    E --> F{"Breaker permission?"}
    F -->|OPEN hoặc hết HALF_OPEN probe| G["DependencyUnavailable"]
    F -->|Cho phép| H["HTTP client timeout + pool"]
    H --> I["Inventory API"]
    I --> J["Ghi latency/outcome"]
    J --> K["Điều chỉnh ngưỡng phục hồi"]
```

Thứ tự cụ thể của các decorator có thể khác nhau, ảnh hưởng việc limiter có tiêu quota cho một call bị breaker chặn hay không. Vì vậy code/test phải **nói rõ thứ tự đã chọn**, đo quota và không dựa vào mặc định của các framework.

### 4.1. Sơ đồ trạng thái điều tiết phục hồi riêng

Có thể xây một controller **ngoài circuit breaker**:

```mermaid
stateDiagram-v2
    [*] --> DEGRADED
    DEGRADED --> PROBING: Breaker đủ điều kiện HALF_OPEN
    PROBING --> RAMPING: Probe thành công, circuit CLOSED
    PROBING --> DEGRADED: Probe thất bại, circuit OPEN
    RAMPING --> NORMAL: Latency + error + saturation đạt chuẩn
    RAMPING --> DEGRADED: Error/saturation vượt ngưỡng
    NORMAL --> DEGRADED: Sự cố mới
```

**`DEGRADED/PROBING/RAMPING/NORMAL` ở đây là trạng thái thiết kế ở cấp ứng dụng/vận hành, không phải các state mặc định của Resilience4j.** Không tự khai báo “Resilience4j có trạng thái RAMPING”. Controller này có thể là cấu hình vận hành, API gateway policy, service mesh hoặc một thành phần quản lý mức concurrency trong app.

## 5. Nói rõ công suất và đơn vị giới hạn

Một upstream thường có nhiều ngưỡng:

| Đại lượng | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Request rate | requests/giây | Số request bắt đầu hoặc tới backend theo cửa sổ thời gian |
| Concurrent operations | số call cùng chạy | Số request đang sử dụng tài nguyên cùng thời điểm |
| Connection pool | số connection/route | Khả năng giữ và tái sử dụng TCP/TLS connections |
| HTTP/2 concurrent streams | số stream/connection | Nhiều request có thể chia sẻ cùng connection |
| Pending queue | số tác vụ | Request đang đợi quyền đi tiếp |
| Queue wait time | ms | Thời gian request mất trước khi được gửi |
| Deadline | ms/giây | Tổng thời gian còn lại của logical operation |
| Retry attempts | lần/operation | Số request/attempt phát sinh từ một ý định nghiệp vụ |

**Không dùng một số để đại diện cho tất cả.** `maxConnections=20` không bảo đảm `20 RPS`, và một breaker đang CLOSED không giới hạn concurrency của 200 người dùng.

### 5.1. Ước lượng in-flight từ tốc độ và độ trễ

Với một hệ thống ổn định trong điều kiện phù hợp, định luật Little cho ước lượng:

\[
L \approx \lambda W
\]

Trong đó `L` là số operation đang chạy trung bình, `λ` là throughput (operation/giây), `W` là latency trung bình (giây). Ví dụ Inventory phục vụ 100 req/s với trung bình 0,2 s thì khoảng **20 request đang xử lý**. Nếu latency tăng tới 1,2 s ở cùng tốc độ, có thể cần khoảng **120 in-flight**, làm tăng sức ép lên thread/connection/DB pool.

Đây là ước lượng của **hệ thống ổn định**, không phải công thức cấp số chính xác khi có queue saturation, retries hay fan-out. Nó minh họa vì sao chỉ giới hạn RPS mà bỏ qua concurrency/latency có thể vẫn gây quá tải.

## 6. Định nghĩa tiêu chuẩn “đã hồi phục”

Một phản hồi `200 OK` sau outage là tín hiệu tốt, nhưng không đủ cho kết luận “có thể nhận toàn bộ traffic”. Health policy nên xem:

- **Availability:** tỷ lệ lỗi dependency theo nhóm 5xx, timeout, reset, lỗi decode.
- **Latency:** p50/p95/p99, slow-call rate và thời gian chờ pool.
- **Saturation:** CPU, heap, thread, DB connection, pending queue, outbound pool.
- **Capacity:** throughput thực và giới hạn quota được upstream công bố.
- **Độ tin cậy dữ liệu:** response body hợp lệ, không phải chỉ HTTP headers.
- **Thời gian ổn định:** thành công trong đủ mẫu/đủ khoảng quan sát, không chỉ một probe.
- **Downstream dependencies:** DB/cache/queue bên dưới Inventory đã sẵn sàng, không chỉ process HTTP đã listen.

Một lộ trình minh họa:

| Giai đoạn | Điều kiện vào | Cách phát traffic | Điều kiện chuyển |
| --- | --- | --- | --- |
| **PROBING** | Breaker `HALF_OPEN` | Rất ít request thật, có deadline | Đủ probe đúng và không quá chậm |
| **RAMP 1** | Breaker `CLOSED` | 5–10% hạn mức mục tiêu hoặc cap nhỏ | Error/latency/saturation ổn định |
| **RAMP 2** | RAMP 1 đạt chuẩn | Tăng theo bước có giới hạn | Quan sát đủ mẫu, không overload |
| **RAMP 3** | RAMP 2 đạt chuẩn | Gần công suất mục tiêu | SLO và quota tiếp tục ổn định |
| **NORMAL** | Sẵn sàng hoạt động | Policy rate/concurrency bình thường | Khi lỗi mới xảy ra, giảm tải lại |

**Các tỷ lệ chỉ là ví dụ**, không phải khuyến nghị cố định. Với 20 replica, “10% mỗi pod” có thể thành **tổng RPS lớn** nếu không tính quota chung; luôn xuất phát từ công suất upstream và số caller.

## 7. HALF_OPEN probe phải đại diện cho request thực

Một probe có ích nên kiểm chứng được **operation đang được bảo vệ**. `GET /health` trả 200 khi database đã chết không chứng minh `GET /v1/stocks/{sku}` sẽ nhanh hoặc đúng. Một probe giả lập vào endpoint `POST /reservations` còn có thể tạo side effect thật.

Các nguyên tắc:

1. Đặt timeout và overall deadline cho từng probe; không giữ slot `HALF_OPEN` vô hạn.
2. Giới hạn số probe đồng thời và số connection thật tạo ra.
3. Dùng response body/schema thực tế để đánh giá khi API contract yêu cầu.
4. Không gửi **POST chỉ để làm health probe** trừ khi API có chế độ kiểm thử/đối soát được thiết kế riêng.
5. Nếu một probe `404` là kết quả nghiệp vụ hợp lệ, phân loại đúng; không tính nó là lỗi availability chỉ vì status không phải 200.
6. Không để retry nằm ẩn trong probe làm một “probe” tạo năm network attempts.
7. Nếu có nhiều zone/replica, cần xác định probe từ đâu và tới upstream nào.

### 7.1. Tại sao ba probe thành công chưa đủ mở công suất tối đa?

Giả sử backend xử lý được 100 req/s nhưng ba probe lần lượt dùng 1 req/s. Chúng chứng minh **khả năng phục vụ mức tải thấp**, chưa chứng minh backend ổn ở 100 req/s. Vì vậy kết quả HALF_OPEN nên kích hoạt **RAMPING**, không kích hoạt bỏ toàn bộ giới hạn lưu lượng.

## 8. Ramp-up dùng rate limit và concurrency limit cùng lúc

Hai giới hạn phổ biến:

- **Rate limit:** hạn mức request được phép bắt đầu trong một khoảng thời gian.
- **Concurrency limit/bulkhead:** hạn mức số request đang chạy và sử dụng tài nguyên.

Chỉ rate limit có thể thất bại nếu latency tăng lớn, khiến in-flight tích tụ. Chỉ concurrency limit có thể tạo request rate rất cao khi mỗi request trả nhanh, vượt quota upstream.

Ví dụ chính sách minh họa:

| Giai đoạn | Max new requests/s (toàn cụm) | Max concurrent HTTP operations (toàn cụm) |
| --- | ---: | ---: |
| PROBING | 3 | 3 |
| RAMP 1 | 20 | 6 |
| RAMP 2 | 40 | 12 |
| RAMP 3 | 70 | 18 |
| NORMAL | 100 | 25 |

Những con số ở trên giả định **quota toàn cụm** và cần một cách phân bổ giữa các replica, không phải `resilience4j RateLimiter` trên mỗi JVM tự chia sẻ cùng hạn mức. Nếu dùng limiter cục bộ, tính `effective cluster limit ≈ sum(local limits)` khi không có hệ thống phân phối quota chung.

### 8.1. Nguyên tắc AIMD khi cần điều chỉnh theo tín hiệu

Một chiến lược thích nghi là **additive increase, multiplicative decrease** (AIMD):

1. Nếu ổn định sau cửa sổ quan sát đủ dài, **tăng quota từng bước nhỏ**.
2. Nếu tỷ lệ timeout/503 hoặc latency/saturation tăng mạnh, **giảm quota theo một tỷ lệ lớn hơn**.
3. Chờ hệ thống ổn định trước khi tăng tiếp; tránh thay ngưỡng ở mọi request.

Ví dụ 20 → 25 → 30 RPS khi khỏe; gặp overload thì 30 → 15 RPS. Đây chỉ là nguyên tắc điều khiển, không có bảo đảm những số trên phù hợp với mọi Inventory API.

**Controller phải có giới hạn dưới/trên, hysteresis, thời gian quan sát và cơ chế fail-safe.** Một metric nhiễu ở lưu lượng thấp không nên làm quota dao động liên tục.

## 9. Tránh hàng đợi cũ biến thành “cú đấm thứ hai”

Sau 40 giây outage, một executor có thể giữ hàng nghìn task bị xếp hàng. Nếu mở breaker và gửi tất cả task theo thứ tự FIFO, nhiều task đã hết deadline nhưng vẫn chiếm connection; request mới có nhu cầu thật lại phải chờ.

```mermaid
flowchart TD
    A["Queue tồn đọng"] --> B{"Deadline còn hiệu lực?"}
    B -->|Không| C["Drop / timeout; không gọi upstream"]
    B -->|Có| D{"Operation còn cần thiết và an toàn retry?"}
    D -->|Không| E["Hủy / đối soát trạng thái"]
    D -->|Có| F{"Còn quota rate/concurrency?"}
    F -->|Không| G["Fail fast hoặc bounded wait"]
    F -->|Có| H["Circuit breaker + HTTP"]
```

**Không giữ queue vô hạn để “chờ server khỏe lại”**. Queue chỉ làm dồn nợ, tăng latency và che tình trạng quá tải. Mỗi entry nên có:

- Deadline/TTL của logical operation.
- Loại thao tác: GET, POST có idempotency, hoặc background job.
- Mức ưu tiên và quota phù hợp, tránh starvation.
- Khả năng hủy nếu caller không còn chờ.
- Số attempt đã thực hiện và kế hoạch retry/budget.
- Thông tin đối soát cho thao tác ghi có kết quả chưa xác định.

### 9.1. Queue draining theo deadline, không chỉ theo thời điểm enqueue

Ví dụ request A đã đợi 10 giây nhưng deadline 2 giây, request B vừa đến còn 1,5 giây. Gửi A trước B vì FIFO không giúp ích gì; A **đã hết hạn** và nên bị loại khỏi đường gửi HTTP. B có thể được nhận nếu quota còn và mức ưu tiên phù hợp.

Không có một chiến lược xếp hàng duy nhất cho mọi hệ thống: với job batch hoặc tác vụ có nghĩa vụ xử lý, cần retry bền vững, idempotency và state machine; **không được âm thầm drop một giao dịch phải thực hiện** chỉ vì caller HTTP đã ngừng chờ.

## 10. Load shedding: thà từ chối sớm còn hơn giữ socket vô ích

Khi traffic vượt ngưỡng phục hồi, có thể:

1. **Fail fast** với kết quả `DependencyUnavailable` có cấu trúc.
2. Trả HTTP `503` từ ứng dụng/gateway của bạn khi phù hợp, kèm `Retry-After` có cơ sở.
3. Trả HTTP `429` nếu đây thực sự là giới hạn tốc độ/quota của caller theo API contract.
4. Dùng kết quả giảm cấp cho dữ liệu **không quan trọng**, có nhãn freshness/source.
5. Đưa tác vụ batch vào queue **có giới hạn** nếu có consumer, deadline và bền vững theo contract.

**Trả `503` từ Order API là response do Order phát sinh**, không phải chứng cứ Inventory đã trả `503`. Khi quan sát, lưu nguồn phát sinh và trạng thái circuit/limiter. Không tự gán upstream status cho một request bị admission controller từ chối trước transport.

### 10.1. Khi nào cần Retry-After?

`Retry-After` mô tả khoảng chờ được server gợi ý trước khi thử lại. Nó có thể đi cùng `429` và `503`. **Đây là gợi ý policy**, không phải bảo đảm rằng dịch vụ sẽ khỏe sau đúng số giây. Client phải đặt giới hạn tối đa, jitter hợp lý và **không vượt deadline** chỉ để chờ hết header.

## 11. Multi-replica: limit 10 RPS ở mỗi pod có thể thành 200 RPS

Giả sử Inventory công bố **quota toàn khách hàng 100 req/s**, còn Order có 20 pod. Nếu đặt local rate limiter `10 req/s` trên **mỗi** pod, tổng có thể đạt:

\[
20 \times 10 = 200\ \text{req/s}
\]

Tức gấp **hai lần** quota upstream. Nếu cả 20 pod cùng chuyển CLOSED sau HALF_OPEN, burst vẫn có thể xảy ra dù mỗi pod có limiter.

Ba phương án điều phối:

| Cách làm | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Phân bổ tĩnh theo số replica | Dễ cài đặt, không cần hệ thống điều phối | Phải cập nhật khi scale; phân bổ không đều |
| Distributed rate limiter/quota service | Quản lý gần sát hạn mức toàn cụm | Chi phí, latency và failure mode của chính limiter |
| Gateway/service mesh áp quota chung | Gần điểm tập trung traffic | Phụ thuộc gateway/mesh, cần đúng retry/hop semantics |

**Bất kể cách nào, tổng quota phải tính cả các caller khác** có thể gọi cùng Inventory, không riêng Order API. Một limiter toàn cụm cũng cần chính sách khi mất liên lạc với hệ thống quota: fail open hay fail closed tùy loại operation và rủi ro.

### 11.1. Jitter giữa các replica

Nếu tất cả replica dùng cùng `waitDurationInOpenState=10s` và gửi probe/retry ở cùng mốc, tải có thể tạo sóng. Phân tán **thời điểm retry/poll/warm-up** bằng jitter và giới hạn probe per upstream giúp giảm đồng bộ. Không sửa ngẫu nhiên threshold per replica đến mức khó quan sát; ưu tiên jitter ở **thời điểm thử lại hoặc lịch công việc**, cùng policy có kiểm soát.

## 12. Resilience4j: kết hợp circuit breaker, rate limiter và bulkhead

Resilience4j có các thành phần riêng: `CircuitBreaker` bảo vệ theo outcome, `RateLimiter` cấp permission theo thời gian và `Bulkhead` giới hạn số call đang chạy. Ví dụ tạo ba policy cho một client **đọc** Inventory:

```java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

CircuitBreakerConfig breakerConfig =
        CircuitBreakerConfig.custom()
                .slidingWindowType(
                        CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
                .slidingWindowSize(20)
                .minimumNumberOfCalls(10)
                .failureRateThreshold(50.0f)
                .slowCallRateThreshold(60.0f)
                .slowCallDurationThreshold(Duration.ofMillis(800))
                .waitDurationInOpenState(Duration.ofSeconds(10))
                .permittedNumberOfCallsInHalfOpenState(3)
                .build();

CircuitBreaker breaker =
        CircuitBreaker.of("inventory-read", breakerConfig);

RateLimiterConfig rateConfig = RateLimiterConfig.custom()
        .limitForPeriod(10)
        .limitRefreshPeriod(Duration.ofSeconds(1))
        .timeoutDuration(Duration.ZERO)
        .build();
RateLimiter limiter =
        RateLimiter.of("inventory-recovery-rate", rateConfig);

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
        .maxConcurrentCalls(6)
        .maxWaitDuration(Duration.ZERO)
        .build();
Bulkhead bulkhead =
        Bulkhead.of("inventory-recovery-concurrency", bulkheadConfig);
```

Trong ví dụ:

- Breaker đòi đủ 10 mẫu rồi mới xét ngưỡng lỗi/chậm.
- Rate limiter cấp tối đa 10 permission trong một chu kỳ một giây **cho instance limiter đó**; đây không phải quota toàn cụm nếu mỗi JVM tạo một instance riêng.
- Bulkhead cho phép tối đa 6 call đang chạy qua cùng instance.
- `timeoutDuration(Duration.ZERO)` và `maxWaitDuration(Duration.ZERO)` dùng cách **không chờ** permission để tránh giữ thread trong lúc dịch vụ hồi phục. Chính sách có thể khác nếu API chấp nhận queue ngắn và deadline còn đủ.

**Không cộng ba ngưỡng thành một giới hạn “10 connection”.** Chúng bảo vệ ba loại rủi ro khác nhau.

### 12.1. Ghép decorator với thứ tự có chủ đích

Với một `Supplier<Stock>` gọi HTTP:

```java
import java.util.function.Supplier;

Supplier<Stock> rawHttp = () -> inventoryClient.getStock("SKU-42");

Supplier<Stock> withBreaker =
        CircuitBreaker.decorateSupplier(breaker, rawHttp);
Supplier<Stock> withRate =
        RateLimiter.decorateSupplier(limiter, withBreaker);
Supplier<Stock> controlled =
        Bulkhead.decorateSupplier(bulkhead, withRate);

Stock result = controlled.get();
```

`Stock` và `inventoryClient` là kiểu/dependency ứng dụng minh họa, được định nghĩa trong những phần sau. Luồng của mẫu trên: **bulkhead → rate limiter → breaker → HTTP**.

Điều cần hiểu về thứ tự:

1. Một call có thể chiếm **permission rate** dù breaker bên trong sau đó từ chối nó. Đó là lựa chọn chính sách ở ví dụ này, không phải bug mặc nhiên.
2. Vì rate limiter và bulkhead được cấu hình **fail fast**, chúng không giữ thread lâu để chờ permission; nếu đổi sang chờ thì phải tính thời gian chờ vào deadline.
3. Nếu đưa breaker ra ngoài bulkhead, lỗi `BulkheadFullException` có thể được breaker ghi nhận như upstream failure **trừ khi policy phân loại lại**. Không nên đếm tình trạng nghẽn tài nguyên của client thành lỗi của Inventory một cách máy móc.
4. Nếu dùng retry decorator, vị trí retry **trong hay ngoài breaker** thay đổi số mẫu mà breaker nhìn thấy.

**Không sao chép thứ tự decorator rồi bỏ qua test.** Hãy viết integration test để xác minh nguồn lỗi, số attempt thực, permission consumption và metrics theo đúng cấu hình của dự án.

## 13. Spring RestClient: minh họa một HTTP operation được bảo vệ

Với service đồng bộ, `RestClient` có thể là transport. Cấu hình timeout phải đặt trên request factory; breaker/rate limiter không tạo connect/read timeout cho socket.

```java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.function.Supplier;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public record Stock(String sku, int available) {}

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkClient);
factory.setReadTimeout(Duration.ofSeconds(3));

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();

Supplier<Stock> httpCall = () ->
        restClient.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .retrieve()
                .body(Stock.class);

Supplier<Stock> guarded =
        CircuitBreaker.decorateSupplier(breaker, httpCall);
Supplier<Stock> rateControlled =
        RateLimiter.decorateSupplier(limiter, guarded);
Supplier<Stock> isolated =
        Bulkhead.decorateSupplier(bulkhead, rateControlled);

Stock stock = isolated.get();
```

Đoạn ví dụ dùng các bean `breaker`, `limiter` và `bulkhead` đã tạo ở mục 12; các khai báo là **mẫu kết hợp**, không phải một Java file với tất cả import/package sẵn có. URL `example.com` chỉ minh họa.

Khi limiter từ chối, caller có thể nhận `RequestNotPermitted`; khi bulkhead hết slot, nhận `BulkheadFullException`; khi breaker OPEN, nhận `CallNotPermittedException`. Các lỗi này **không phải HTTP response** của Inventory. Tầng adapter nên chuyển chúng thành lỗi application như `DependencyTemporarilyUnavailable` hoặc `CapacityExceeded`, giữ nguyên loại nguyên nhân cho observability.

### 13.1. Những giới hạn của ví dụ

- `limitForPeriod(10)` không phải token bucket phân phối toàn cụm. Đặc điểm phân phối permission/burst theo cửa sổ và scheduler phụ thuộc implementation.
- HTTP call đang chạy có thể giữ thread cho tới transport timeout. Bulkhead giới hạn số thread bị ảnh hưởng, **không tự hủy I/O**.
- Response `200` vẫn cần kiểm tra JSON body, SKU khớp và `available >= 0`. Một response sai schema không được xem là thành công nghiệp vụ.
- `JdkClientHttpRequestFactory` không cung cấp tất cả knob pooling/TLS giống Apache 5; kiểm tra request factory thực tế trước khi đo pool.
- Production cần lifecycle bean và metric, không tạo breaker/client mới trong mỗi request.

## 14. WebClient: bảo vệ theo subscription, không block event loop

Với `WebClient`, HTTP operation thường bắt đầu khi publisher có subscription. Dùng `resilience4j-reactor` để bảo vệ **từng subscription**:

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import io.github.resilience4j.reactor.ratelimiter.operator.RateLimiterOperator;

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

Mono<Stock> stockMono = Mono.defer(() ->
        webClient.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .retrieve()
                .bodyToMono(Stock.class)
                .timeout(Duration.ofSeconds(2)))
        .transformDeferred(CircuitBreakerOperator.of(breaker))
        .transformDeferred(RateLimiterOperator.of(limiter));
```

`Stock` là record ở mục 13; `breaker` và `limiter` là các instance được quản lý/tái sử dụng. Ví dụ cần dependency `resilience4j-reactor` tương thích. `RateLimiterOperator` không tự biến limiter cục bộ thành quota toàn cụm.

**Thứ tự operator có ý nghĩa:**

- Timeout đặt **trước `CircuitBreakerOperator`** để breaker nhìn thấy timeout error của publisher khi nó xảy ra.
- `RateLimiterOperator` phía ngoài quyết định permission trước khi subscription đi vào breaker. Nếu breakpoint OPEN, permission rate có thể vẫn bị tiêu theo policy.
- Một `Mono` tạo ra nhưng **chưa subscribe** không chứng minh đã tạo network request hoặc đã chiếm pool.
- Không gọi `block()` trên WebFlux event loop để chờ recovered response; điều đó có thể làm nghẽn chính các event loop phục vụ network và timer.

Nếu cần giới hạn **concurrency reactive**, kết hợp bulkhead operator phù hợp dependency hoặc giới hạn số source subscriptions/fan-out trong adapter (`flatMap(fn, concurrency)`, pool/connector limit). Backpressure của Reactor **không tự biến thành quota RPS của API**.

### 14.1. Không tự subscribe để “xả queue nhanh”

Anti-pattern:

```java
// SAI: phát nhiều request độc lập, mất cancellation từ caller.
pendingSkus.forEach(sku ->
        webClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class)
                .subscribe(this::saveToCache));
```

Đoạn này minh họa một lỗi: mỗi `subscribe()` tự quản lý một request, caller không sở hữu cancellation/deadline và số request có thể tăng cùng số SKU. Thay bằng pipeline có bounded concurrency, retry/deadline và xử lý error rõ. Không gọi `subscribe()` trong domain service nếu cần nối lifecycle với HTTP caller.

## 15. Exponential backoff với full jitter

Ngay cả khi breaker chưa cho phép hoặc Inventory trả `503`, **thử lại đồng thời theo khoảng cố định** là nguồn gây herd.

Giả sử 1.000 caller gặp lỗi lúc 10:00:00.000. Nếu tất cả retry tại 1 s, 2 s, 4 s **không jitter**, các đợt request vẫn tập trung thành sóng. Với **full jitter**, thời điểm retry được phân tán trong giới hạn backoff.

```text
Attempt 1 thất bại tại T0
  Base backoff: 200 ms
  Max backoff:  4.000 ms

Với retryIndex = 0: cap=200 ms, chờ ngẫu nhiên [0, 200] ms
Với retryIndex = 1: cap=400 ms, chờ ngẫu nhiên [0, 400] ms
Với retryIndex = 2: cap=800 ms, chờ ngẫu nhiên [0, 800] ms
Với retryIndex = 3: cap=1.600 ms, chờ ngẫu nhiên [0, 1.600] ms
Với retryIndex >= 5: cap <= 4.000 ms
```

Code Java minh họa phép tính, có giới hạn để tránh tràn khi nhân:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BackoffPolicy {
    private BackoffPolicy() {}

    public static Duration fullJitter(
            int retryIndex, long baseMs, long maxMs) {
        if (retryIndex < 0 || baseMs <= 0
                || maxMs < baseMs || maxMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Backoff config sai");
        }

        long cap = baseMs;
        for (int i = 0; i < retryIndex && cap < maxMs; i++) {
            cap = cap > maxMs / 2
                    ? maxMs
                    : Math.min(maxMs, cap * 2);
        }
        long waitMs = ThreadLocalRandom.current()
                .nextLong(cap + 1);
        return Duration.ofMillis(waitMs);
    }
}
```

**Full jitter có thể cho chờ 0 ms.** Đó là tính chất phân phối; nếu yêu cầu tối thiểu 50 ms để bảo vệ backend, đặt một minimum có chủ đích và test lại. Đây cũng là code tính **delay**, không phải vòng retry tự động. Không gọi `Thread.sleep(...)` trên Reactor event loop; với reactive dùng `Retry.backoff(...)` và cấu hình jitter phù hợp.

### 15.1. Backoff cần thêm những giới hạn nào?

Jitter không làm một request trở nên idempotent và không thay giới hạn:

- Maximum attempts, ví dụ 2 hoặc 3 tùy contract.
- Maximum total elapsed của logical operation.
- Total retry budget/circuit permission.
- Tôn trọng `Retry-After`, quota và tín hiệu overload upstream.
- Không retry lỗi 400/401/403/404 nghiệp vụ.
- Không retry ngay một `CallNotPermittedException` lặp lại trong circuit OPEN.
- Không retry POST có side effect nếu server không hỗ trợ idempotency/reconciliation phù hợp.

## 16. Retry-After: đọc đúng đơn vị, ngày và deadline

Một HTTP response có thể chứa:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json

{"code":"TEMPORARY_OVERLOAD"}
```

`Retry-After: 3` là **3 giây**, không phải 3 mili giây. Giá trị cũng có thể ở dạng **HTTP-date**; khi parsing cần kiểm tra định dạng và tính thời gian còn lại.

Một helper minh họa đọc giá trị và giới hạn chờ:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String header, Clock clock, Duration maxDelay) {
        if (header == null || header.isBlank()
                || maxDelay.isNegative()) {
            return Optional.empty();
        }
        String raw = header.trim();
        try {
            if (raw.matches("[0-9]+")) {
                long seconds = Long.parseLong(raw);
                Duration value = Duration.ofSeconds(seconds);
                return Optional.of(value.compareTo(maxDelay) > 0
                        ? maxDelay : value);
            }
            var when = ZonedDateTime.parse(
                    raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration until = Duration.between(
                    clock.instant(), when);
            if (until.isNegative()) {
                until = Duration.ZERO;
            }
            return Optional.of(until.compareTo(maxDelay) > 0
                    ? maxDelay : until);
        } catch (RuntimeException invalidHeader) {
            return Optional.empty();
        }
    }
}
```

Ví dụ xử lý thời gian được rút gọn; production cần giới hạn kích thước header/định dạng, sử dụng server/clock phù hợp và chính sách khi upstream gửi delay vượt SLA. **Không tin một Retry-After tùy ý để giữ hàng chờ vô hạn.** Nếu delay đề xuất vượt deadline tổng thì kết thúc operation bằng kết quả phù hợp, không phát một request đã hết hạn.

### 16.1. Có được thêm jitter sau Retry-After?

Có thể thêm **một lượng jitter không âm** để tránh hàng nghìn client thức dậy đúng mốc server gợi ý, nhưng phải:

1. Không retry **trước** thời gian tối thiểu mà contract/server yêu cầu.
2. Không vượt max wait và deadline của caller.
3. Không tự kéo dài request đồng bộ để chờ nhiều phút nếu API yêu cầu trả nhanh.
4. Đếm toàn bộ attempts ở cả gateway/mesh.

Nếu server trả `429` do quota đã cạn, limiter/phân bổ quota thường cần được sửa trước khi cố retry theo cùng tốc độ cũ.

## 17. Cache stampede và singleflight

Ngay khi Inventory phục hồi, một cache entry `stock:SKU-42` có thể hết TTL. Nếu 500 request cùng cache miss và đồng loạt gọi HTTP cho **cùng một giá trị**, hệ thống tạo 500 calls dù chỉ cần một fetch.

**Request coalescing** (còn gọi là singleflight) gộp các request cùng khóa đang diễn ra thành một fetch dùng chung, trong phạm vi ứng dụng.

Ví dụ cho cache-read với `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

public final class StockSingleflight {
    private final ConcurrentHashMap<String,
            CompletableFuture<Stock>> inFlight =
            new ConcurrentHashMap<>();

    private final Function<String,
            CompletableFuture<Stock>> fetcher;

    public StockSingleflight(
            Function<String, CompletableFuture<Stock>> fetcher) {
        this.fetcher = fetcher;
    }

    public CompletableFuture<Stock> fetch(String sku) {
        CompletableFuture<Stock> shared =
                inFlight.computeIfAbsent(
                        sku, key -> fetcher.apply(key));

        // remove(key, sameFuture) tránh xóa một fetch mới.
        shared.whenComplete((value, error) ->
                inFlight.remove(sku, shared));

        // Dependent future: một waiter cancel không cancel
        // future đang được các caller khác dùng chung.
        return shared.thenApply(Function.identity());
    }
}
```

Code được thiết kế để không xóa nhầm fetch mới: `remove(key, shared)` chỉ xóa khi mapping vẫn trỏ đến chính future đó. Callback được đăng ký **sau `computeIfAbsent`**, nên ngay cả khi fetch trả future đã hoàn tất, remove vẫn hoạt động sau khi mapping đã được đặt.

**Những giới hạn bắt buộc:**

- Đây là **singleflight trong một JVM**, không khử trùng lặp qua 20 replica.
- Mỗi underlying fetch phải có timeout/cancellation và maximum in-flight map size; future không bao giờ hoàn thành có thể giữ key mãi.
- **Không dùng chung kết quả qua user/tenant/permission** nếu cache key không chứa đầy đủ scope bảo mật.
- Trả future phụ giúp waiter có thể từ bỏ việc chờ mà không cancel fetch dùng chung; underlying fetch vẫn cần **deadline độc lập**.
- Không dùng pattern này cho **POST đặt hàng/thanh toán** chỉ vì request body giống nhau; cần idempotency key và state machine, không phải cache request.

### 17.1. Singleflight không thay cache

Singleflight chỉ gộp calls **đồng thời** cho cùng key. Khi source future hoàn tất và bị xóa khỏi `inFlight`, request mới lại có thể fetch. Muốn giảm tải lâu dài cần cache có TTL/freshness và giới hạn dữ liệu. Không tự đánh dấu một fetch thất bại là cache success.

## 18. Stale-while-revalidate: giảm tải mà không nói sai sự thật

Với một số dữ liệu **chỉ để hiển thị**, có thể trả bản cache cũ có dấu nguồn trong lúc một tác vụ kiểm tra lại được rate-limited. Đây là cách giảm đột biến khi cache đồng loạt hết hạn.

```mermaid
flowchart TD
    A["GET product summary"] --> B{"Cache fresh?"}
    B -->|Có| C["Trả dữ liệu đã xác minh còn hạn"]
    B -->|Không| D{"Cache stale trong khoảng cho phép?"}
    D -->|Có| E["Trả DEGRADED/STALE với timestamp"]
    E --> F["Đồng bộ revalidate tối đa 1 fetch/key"]
    D -->|Không| G["Đi qua admission + circuit + HTTP"]
    F --> G
```

Điều kiện an toàn:

| Dữ liệu | Có thể trả stale không? | Lý do |
| --- | --- | --- |
| Tên/mô tả sản phẩm phụ trợ | Có, nếu hợp đồng cho phép | Không quyết định commit |
| Gợi ý sản phẩm | Có, với `degraded/source` | Có thể bỏ widget hoặc cập nhật sau |
| Giá hiển thị tham khảo | Chỉ có điều kiện rõ | Không dùng giá cũ ở checkout |
| Số lượng tồn kho để xác nhận đặt hàng | Thường không | Sai trạng thái tồn kho |
| Thanh toán/quyền truy cập | Không trả success giả | Yêu cầu dữ liệu xác minh đáng tin |
| Audit/compliance data | Tùy quy định nghiêm ngặt | Không được đánh dấu đã kiểm chứng khi chưa có |

**Không làm mới `cachedAt` khi đọc lại bản ghi cũ.** Cần giữ timestamp nguồn, TTL/stale window và scope tenant. Chỉ ghi cache từ response đã được validate; không cache `401/503` thành “không có dữ liệu”.

## 19. Warm-up: khởi động kết nối, cache và backend có giới hạn

Sau outage, nhiều thứ có thể lạnh:

- DNS caches hoặc service-discovery caches cần làm mới.
- TCP/TLS connections cần mở lại.
- HTTP/2 session và connection pool cần ổn định.
- JVM JIT/serializer/codec có thể chưa warm.
- Inventory có thể phải thiết lập DB pool, đọc schema, làm ấm cache/hot indices.

**Warm-up có kiểm soát** nghĩa là:

1. Chỉ gửi một lượng nhỏ request đại diện, an toàn và có deadline.
2. Phân tán khởi động giữa replica bằng jitter/rolling rollout.
3. Không tạo hàng nghìn kết nối chỉ để “làm nóng pool”.
4. Không dùng endpoint POST ghi dữ liệu thật làm health probe.
5. Kiểm tra readiness **của các dependency quan trọng**, không chỉ HTTP listener.
6. Không coi warm-up GET 200 là bằng chứng backend chịu được peak load.
7. Khi warm-up thất bại, giữ limit thấp và tiếp tục quan sát thay vì cố retry mạnh hơn.

### 19.1. Connection reuse không phải mục tiêu duy nhất

Một warm-up tạo nhiều TCP/TLS connections có thể làm tăng số handshake và CPU ngay lúc hệ thống yếu. Với HTTP/2, một connection có thể dùng nhiều streams; số socket không bằng concurrency. Cần nhìn metric thật của transport, không chạy vòng lặp tạo `HttpClient` mới cho mỗi request để ép “làm nóng”.

### 19.2. Readiness và traffic ramp khác nhau

Một pod báo **Ready** là điều kiện để load balancer có thể đưa traffic tới nó, không phải cam kết có thể nhận full peak traffic. Có thể phối hợp deployment strategy (rolling canary, startup/readiness probe) với rate/concurrency ramp; không dùng một readiness bit duy nhất để điều tiết toàn bộ thundering herd.

## 20. Chọn tín hiệu tăng hoặc giảm traffic

Một controller phục hồi nên đánh giá theo **cửa sổ có đủ mẫu**, thay vì phản ứng với từng response:

| Tín hiệu | Tốt khi | Phản ứng nếu xấu |
| --- | --- | --- |
| HTTP 5xx/transport error rate | Dưới ngưỡng SLO định nghĩa | Giảm quota, xem lỗi upstream/gateway |
| p95/p99 latency | Trong mục tiêu SLA | Giảm concurrency/rate, kiểm tra saturation |
| Pool pending/lease wait | Không tích tụ | Giảm admissions, tìm leak/body chậm |
| Retry attempts per logical call | Không tăng nhanh | Giảm retry, thêm jitter |
| Rate-limited `429` | Hiếm và được xử lý đúng | Hạ outbound RPS, tôn trọng Retry-After |
| Upstream CPU/DB queue | Còn headroom nếu có telemetry | Ngừng ramp, có thể rollback mức tải |
| HALF_OPEN probe outcomes | Đủ mẫu đúng và không chậm | Trở lại OPEN/degraded theo policy |
| Business correctness | JSON/contract có thể tin | Không coi response “200 nhưng sai” là recovered |

Một chính sách ví dụ: tăng từ 20 lên 30 RPS **chỉ sau hai cửa sổ liên tiếp** đủ số mẫu, p95 dưới 400 ms, failure rate dưới 1%, pending ổn định; nếu 5xx vượt 5% hoặc p95 tăng gấp đôi, giảm quota xuống 15 RPS. Các ngưỡng này chỉ minh họa; **dự án phải định nghĩa SLO và capacity thật**.

### 20.1. Hysteresis giúp tránh dao động

Nếu dùng cùng một ngưỡng 2% để tăng và giảm quota, tỷ lệ lỗi dao động 1,9% ↔ 2,1% có thể khiến controller tăng/giảm liên tục. Chọn **ngưỡng giảm nhanh hơn ngưỡng tăng**, yêu cầu nhiều cửa sổ khỏe trước khi nâng và thời gian ổn định tối thiểu sau mỗi thay đổi.

Không tự động tăng dựa trên p95 của chỉ ba request; phải có minimum sample count. Nếu không đủ dữ liệu, giữ trạng thái thận trọng và quan sát thêm.

## 21. Phân biệt HTTP 429, 503, 504 và từ chối nội bộ

| Sự kiện | Ai phát sinh? | Ngụ ý đối với recovery |
| --- | --- | --- |
| `429 Too Many Requests` từ upstream | Upstream hoặc gateway quota | Giảm request rate, xem Retry-After |
| `503 Service Unavailable` từ upstream | Service/gateway | Có thể lỗi hoặc overload, tăng backoff |
| `504 Gateway Timeout` | Gateway đang chờ upstream | Có HTTP response, không phải client socket timeout |
| `CallNotPermittedException` | Circuit breaker phía client | Không có HTTP attempt mới qua protected call |
| `RequestNotPermitted` | Rate limiter phía client | Không có attempt mới qua limiter, không chứng minh upstream lỗi |
| `BulkheadFullException` | Bulkhead phía client | Client đang hết concurrency budget |
| DNS/TCP/TLS/read timeout | HTTP transport/hop tương ứng | Không có HTTP response hoàn chỉnh nếu lỗi trước headers |

Chỉ vì Order API trả `503` cho người dùng khi limiter từ chối không có nghĩa Inventory API đã trả `503`. Hãy ghi `error.origin=CLIENT_LIMITER` hoặc `UPSTREAM_HTTP` tùy thực tế, để vận hành không tăng capacity sai nơi.

**Đừng mở breaker do `429` một cách máy móc.** Quota không nhất thiết nghĩa Inventory “hỏng”. Một policy tách rate limiter/retry có thể tốt hơn. Ngược lại, nếu upstream 429 là dấu hiệu bảo vệ saturation thực, vẫn cần giảm tải; quyết định dựa trên hợp đồng và tín hiệu.

## 22. Overall deadline: không xả request đã hết hạn

Giả sử Order API có ngân sách **2 giây**. Request đã chờ limiter 900 ms, tiếp tục đợi bulkhead 400 ms, rồi phải chờ 500 ms cho network: gần hết 1.800 ms. Nếu retry thêm 2 giây mới, hệ thống vượt SLA và giữ socket vô ích.

Một `Deadline` dùng clock đơn điệu trong cùng tiến trình:

```java
import java.time.Duration;

public final class Deadline {
    private final long startNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget phải dương");
        }
        this.startNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = Math.max(
                0L, System.nanoTime() - startNanos);
        return Duration.ofNanos(
                Math.max(0L, budgetNanos - elapsed));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

Ví dụ trên dành cho **deadline tương đối ngắn** trong cùng JVM; không đem `System.nanoTime()` qua HTTP vì đồng hồ đơn điệu không dùng để so thời gian giữa hai máy.

Trước mỗi attempt:

```java
Duration remaining = deadline.remaining();
if (remaining.compareTo(Duration.ofMillis(150)) < 0) {
    throw new IllegalStateException(
            "Không đủ ngân sách cho HTTP attempt mới");
}

// Giới hạn request/transport theo remaining budget.
Duration attemptBudget = remaining.compareTo(
        Duration.ofMillis(600)) < 0
        ? remaining
        : Duration.ofMillis(600);
```

Một operation-level deadline phải bao gồm thời gian **queue, admission, retry backoff, network, body parse và xử lý downstream**. HTTP request timeout chỉ là một phần; nếu dùng `WebClient.timeout(...)`, cần bảo đảm nó bao đúng pipeline bắt đầu từ nơi operation thực sự khởi động.

## 23. Retry ba tầng và giới hạn theo operation

```mermaid
flowchart LR
    A["1 logical Order operation"] --> B["Application retry x3"]
    B --> C["Gateway retry x2"]
    C --> D["Service mesh retry x2"]
    D --> E["Tối đa 12 upstream attempts"]
```

Trong tình huống xấu khi retry nhân lên nhau, **một thao tác** có thể tạo 12 attempt thực tới backend. Sau khi breaker CLOSED, nếu tất cả tầng xả retry, chính retry có thể vượt quota phục hồi.

Các quy tắc:

- Một logic operation có **attempt budget và deadline tổng**.
- Retry chỉ cho lỗi có khả năng phục hồi và **method/contract an toàn**.
- `GET` thường dễ retry hơn `POST` tạo giao dịch, nhưng vẫn xét quota, cache, side effect không chuẩn và overall deadline.
- `POST` có idempotency key chỉ an toàn khi upstream thực thi semantics của key.
- Không dùng một idempotency key mới cho **mỗi attempt** của cùng giao dịch.
- Khi request bị breaker `OPEN` chặn, đừng busy-loop retry sát nhau.
- Ghi số attempt ở client, gateway và mesh, không chỉ số lần gọi Java method.
- Trong Spring Cloud OpenFeign, mặc định retryer có thể khác Feign core; kiểm tra `Retryer` và integration thực tế.

### 23.1. Recovery có thể phải tắt retry tạm thời

Khi Inventory mới phục hồi, giữ **một attempt cho mỗi logical GET** có thể an toàn hơn cho tải tổng so với ba attempts. Sau khi backend ổn định và quota cho phép, có thể bật lại retry có giới hạn. Đây là quyết định kiến trúc/operational policy, không phải chức năng circuit breaker tự thực hiện.

## 24. Ví dụ định lượng: đưa 20 replica trở lại từ một đợt outage

Giả sử (chỉ là mô hình tính toán):

| Thông số | Giá trị |
| --- | ---: |
| Số Order API replicas | 20 |
| Công suất Inventory đã xác minh ở steady state | 100 req/s |
| Số request cũ trong queue sau outage | 2.000 |
| Deadline của HTTP checkout request | 2 giây |
| Breaker `HALF_OPEN` trên mỗi replica | Cho tối đa 2 probe |
| Latency trung bình khi ổn định | 200 ms |
| Giới hạn recovery mới | Toàn cụm 20 RPS ban đầu |

Ngay cả khi mỗi replica chỉ gửi **2 probe**, nếu 20 replica cùng mở HALF_OPEN thì có thể có tới **40 probe** gần đồng thời. Đây chưa phải request rate steady state, nhưng đủ gây burst vào một backend vừa phục hồi nếu các probe đồng bộ.

Một kế hoạch minh họa:

| Mốc | Mục đích | RPS cho toàn cụm | Max in-flight toàn cụm | Điều kiện giữ/tăng |
| --- | --- | ---: | ---: | --- |
| T0: sự cố | Bảo vệ Inventory | 0 qua breaker OPEN | Chỉ in-flight cũ | Dọn task/cancel an toàn |
| T1: probe | Kiểm tra phục hồi | Rất nhỏ, giới hạn probe | 3–6 | HTTP + body/schema đúng |
| T2: ramp 1 | Nhận tải thấp | 20 | 6 | Error/latency/pool ổn định |
| T3: ramp 2 | Tăng sau đủ mẫu | 40 | 12 | Không có saturation |
| T4: ramp 3 | Tăng tiếp | 70 | 18 | SLO tiếp tục đạt |
| T5: normal | Công suất xác minh | 100 | 25 | Giới hạn thường trực vẫn bật |

Các mức 20, 40, 70, 100 RPS và concurrency chỉ để minh họa điều tiết, không bảo đảm latency/capacity của upstream thật.

**Một phép tính quan trọng:** 2.000 request tồn đọng với deadline 2 giây **không thể đơn giản xả ra trong 100 giây ở 20 RPS** rồi nói “đã xử lý backlog”. Phần lớn yêu cầu checkout đồng bộ đó đã hết hạn và nên bị từ chối/cleanup theo contract; các tác vụ bền vững có nghĩa vụ xử lý phải đi vào queue/outbox riêng với idempotency/reconciliation.

### 24.1. Nếu mọi pod tự áp 20 RPS thì sao?

`20 pods × 20 RPS/pod = 400 RPS`, gấp bốn công suất 100 RPS. Vì vậy bảng trên nói về **toàn cụm**. Một phân bổ đều ban đầu có thể chỉ là `1 RPS/pod`, nhưng một số pod có nhiều traffic hơn; gateway quota hoặc distributed limiter thường linh hoạt hơn nếu workload không đều.

### 24.2. Khi đang ramp mà p95 tăng?

Giả sử tại 40 RPS, p95 latency vượt ngưỡng và backend báo pool pending tăng. Không nên tiếp tục tăng lên 70 chỉ vì không thấy HTTP 500. Giảm rate/concurrency, giữ một khoảng ổn định, quan sát error/latency và xác minh bottleneck. Nếu nhiều call vẫn ở trạng thái in-flight lâu sau deadline, ưu tiên sửa cancellation/body release trước khi mở thêm traffic.

## 25. Phục hồi đa vùng, nhiều tenant và từng phần

Trong thực tế Inventory không luôn “khỏe hoặc hỏng” toàn bộ. Có thể:

- Một availability zone đang mất kết nối, vùng khác hoạt động.
- Endpoint GET được phục vụ từ cache, nhưng POST ghi chờ database.
- Một tenant có quota thấp hơn tenant khác.
- Một shard chứa SKU cụ thể đang lỗi.
- Một HTTP client đi qua proxy khác với các client còn lại.

Các tín hiệu phục hồi nên được gắn với **failure domain và route được bảo vệ**. Một breaker chung cho tất cả AZ/endpoint có thể chặn quá rộng; một breaker cho **mỗi SKU** lại tạo state/metrics không kiểm soát được.

| Thiết kế | Lợi ích | Rủi ro |
| --- | --- | --- |
| Breaker per dependency | Đơn giản, dễ quan sát | Một endpoint lỗi làm chặn endpoint khỏe |
| Breaker per read/write operation | Phù hợp semantics và fallback khác nhau | Thêm instance/config |
| Breaker per vùng có ranh giới rõ | Cô lập sự cố theo zone | Phải kiểm soát fallback routing và failover |
| Breaker per tenant | Có thể cô lập quota tenant | Bùng nổ ID/metric nếu có tenant động |
| Rate limit tập trung ở gateway | Giới hạn tổng toàn cụm | Gateway cũng là thành phần cần HA/observability |

**Đừng tự động chuyển mọi request từ vùng A sang vùng B** khi A gặp lỗi. Traffic shifting cũng có thể tạo herd tại vùng B; cần biết capacity dự phòng, data residency, token scope và consistency của kết quả.

### 25.1. Admission fairness và mức ưu tiên

Nếu Order API dùng cùng quota cho checkout, báo cáo tồn kho và công việc prefetch, các tác vụ nền có thể chiếm hết capacity ngay lúc hồi phục. Một phương án là **quota phân lớp**:

1. Trước hết phục vụ request hợp lệ, còn deadline, quan trọng với người dùng.
2. Hạn chế job batch, prefetch hoặc scheduled refresh bằng limiter riêng.
3. Dành quota tối thiểu cho operation quan trọng nhưng không bỏ qua auth/quyền.
4. Dùng fairness/anti-starvation để tác vụ ưu tiên thấp không bị treo vĩnh viễn.
5. Không lấy quota của một tenant để gửi thông tin khác tenant nếu policy không cho phép.

## 26. Xây một recovery controller: trách nhiệm và pseudo-code

Lớp điều khiển phục hồi có thể điều chỉnh rate/quota dựa trên dữ liệu đã tổng hợp. **Không nên cập nhật limiter theo từng HTTP response**; điều đó gây dao động và cạnh tranh giữa nhiều instance.

Một thuật toán khái niệm:

```text
State = PROBING
AllowedRate = MIN_RATE
AllowedConcurrency = MIN_CONCURRENCY

Mỗi cửa sổ đánh giá W có đủ mẫu:
    Nếu breaker vẫn OPEN:
        giữ MIN_RATE; không bypass breaker
    Nếu breaker HALF_OPEN:
        chỉ phép thử được phép; không xả backlog
    Nếu breaker CLOSED và dữ liệu healthy đủ K cửa sổ:
        AllowedRate = min(MAX_RATE, AllowedRate + STEP_RPS)
        AllowedConcurrency = min(MAX_INFLIGHT, AllowedConcurrency + STEP)
        State = RAMPING hoặc NORMAL
    Nếu timeout/5xx/p95/pool pending vượt ngưỡng:
        AllowedRate = max(MIN_RATE, floor(AllowedRate * 0.5))
        AllowedConcurrency = max(MIN_INFLIGHT,
                                 floor(AllowedConcurrency * 0.5))
        State = RAMPING hoặc DEGRADED
    Nếu chưa đủ mẫu:
        giữ giới hạn hiện tại, không tự suy ra khỏe

Mọi admission:
    Chỉ nhận call còn deadline và permission
    Sau đó circuit-breaker có quyền từ chối
    Không tạo retry ngoài tổng budget
```

Đây là **pseudo-code chính sách**, không phải API mặc định Resilience4j. Để hiện thực:

- Lựa chọn nơi giữ `AllowedRate`: gateway, limiter phân tán hoặc cấu hình cục bộ phối hợp.
- Có lock/version/lease hoặc một controller owner để tránh nhiều replica cùng tăng quota toàn cụm.
- Thu metric đủ lâu, tránh điều khiển dựa trên sample size quá nhỏ.
- Có minimum/maximum caps, cooldown, step size và hysteresis.
- Xử lý khi controller/metrics không khả dụng: giữ mức an toàn thay vì mặc định “full traffic”.
- Ghi audit mỗi lần thay đổi quota, lý do và người/automation thực hiện.
- Có manual override/rollback được phân quyền, tránh thao tác ngẫu nhiên trong incident.

### 26.1. Tăng theo phần trăm hay theo mức tuyệt đối?

Tăng 20 → 40 → 80 → 160 RPS theo cấp số nhân có thể quá gấp khi gần capacity. Tăng 20 → 30 → 40 RPS giúp ổn định hơn nhưng hồi phục chậm. Có thể chọn **nhanh khi tải rất thấp, chậm khi gần quota**, hoặc AIMD có giới hạn. Sự lựa chọn phải dựa trên tải/latency/độ ưu tiên, không có phép tăng duy nhất đúng cho mọi hệ thống.

### 26.2. Phản hồi bị chặn có đưa vào health metric của upstream không?

Một call bị rate limiter/bulkhead/breaker từ chối **không đến Inventory**, nên không được tính như HTTP 503 do Inventory phát. Nếu cộng các rejection này vào failure rate upstream, policy có thể tạo vòng lặp tự duy trì OPEN dù server đã khỏe. Hãy đo **admission rejection**, **breaker rejection**, **transport/HTTP failures** và **business outcomes** riêng.

## 27. Fallback phải giữ nguyên sự thật nghiệp vụ

Một cơ chế phục hồi có thể phải phục vụ trải nghiệm giảm cấp. Nhưng trả dữ liệu giả để “giữ tỷ lệ thành công” là nguy hiểm.

```java
// Domain result mô tả được ba trạng thái khác nhau.
public sealed interface StockStatus
        permits StockStatus.Available,
                StockStatus.OutOfStock,
                StockStatus.Unavailable {

    record Available(int quantity) implements StockStatus {}
    record OutOfStock() implements StockStatus {}
    record Unavailable(String reason) implements StockStatus {}
}
```

Nếu Inventory `OPEN` hoặc rate limiter từ chối:

- **Không** trả `OutOfStock` chỉ vì không nhận response.
- **Không** trả `Available(999)` để OrderService tiếp tục checkout.
- Trả `Unavailable("recovery in progress")` hoặc lỗi có cấu trúc, tùy contract.
- Nếu có cache, chỉ dùng dữ liệu được phép stale và đánh dấu `source`/`age` rõ ràng.
- Không che `401/403` thành fallback success; lỗi credential có thể cần sửa config.

### 27.1. Fallback không nên bỏ qua limiter

Một fallback gọi API dự phòng khác cũng cần **quota, deadline, retry budget và bulkhead** riêng. Nếu fallback gọi thẳng lại cùng Inventory (bypass breaker), nó phá chính sách phục hồi. Nếu fallback thực hiện I/O blocking hoặc truy cập cache phân tán đang nghẽn, nó cũng có thể tạo cascading failure mới.

## 28. Giao dịch ghi cần idempotency và đối soát

Giả sử `POST /v1/reservations` được gửi trước khi Inventory lỗi. Server đã ghi reservation nhưng response bị mất. 40 giây sau service hồi phục và các retry cũ đang chờ:

```mermaid
sequenceDiagram
    participant O as Order API
    participant G as HTTP gateway
    participant I as Inventory
    O->>G: POST reservation + Idempotency-Key
    G->>I: POST /v1/reservations
    I->>I: Commit reservation
    Note over G,I: Response thất lạc
    G-->>O: Timeout / uncertain outcome
    Note over O: Sau hồi phục: KHÔNG tạo key mới để retry mù
    O->>I: Tra cứu trạng thái bằng operation ID/key
    I-->>O: Đã tạo / chưa có / pending
```

Một client bị timeout **không chứng minh server chưa commit**. Phải thiết kế:

1. Idempotency key cho **logical operation** khi upstream thực thi hợp đồng.
2. Kết quả `UNKNOWN/PENDING_RECONCILIATION` khác với `FAILED_NOT_COMMITTED`.
3. API status lookup, event/webhook hoặc outbox để đối soát.
4. Thứ tự phục hồi jobs ghi theo nghĩa vụ nghiệp vụ và bền vững, không chỉ FIFO.
5. Giới hạn retry/queue draining; không gửi đồng loạt hàng nghìn POST cũ.
6. Không gửi **probe ghi dữ liệu giả** vào endpoint production để đánh giá HALF_OPEN.

Một circuit breaker chỉ quản lý **health của cuộc gọi được quan sát ở client**. Nó không biết chính xác business transaction đã commit hay chưa.

## 29. Observability: phân biệt recovered thật và chỉ có fallback

Trong đợt phục hồi, Order API vẫn có thể trả HTTP 200 từ cache/fallback trong khi Inventory không nhận request. Vì vậy dashboard cần thấy **cả ba lớp**:

1. **Demand:** số logical operations từ người dùng/queue, deadline, retry request.
2. **Admission:** số permission, rejection, queue time, limiter/bulkhead/circuit state.
3. **Upstream execution:** số HTTP requests thực tới Inventory, status/body/error, latency, saturation.

| Tín hiệu | Câu hỏi cần trả lời |
| --- | --- |
| Circuit state transitions | Có vòng CLOSED → OPEN → HALF_OPEN lặp lại không? |
| HALF_OPEN permitted/rejected calls | Probe có vượt quota không? |
| Recovery stage/quota | Hiện đang ramp 20/40/70/100 RPS? |
| Rate limiter denied total | Client đang chặn bao nhiêu request trước transport? |
| Bulkhead available/rejected | Đã bão hòa concurrent operations chưa? |
| Queue depth và oldest age | Có backlog già/đã hết hạn không? |
| Dropped-expired count | Bao nhiêu request được chặn vì không còn deadline? |
| HTTP 429/503/504 per upstream | Upstream/gateway còn overload không? |
| Timeout/DNS/TLS/connect errors | Lỗi network chưa có HTTP response? |
| p95/p99 latency, body duration | Throughput tăng nhưng phản hồi có chậm? |
| Connection pool pending/leased | Có congestion/leak tài nguyên? |
| Retry amplification ratio | Một logical operation tạo bao nhiêu attempts? |
| Cache hit/stale/singleflight count | Có giảm cache stampede thực tế không? |
| Fallback type/outcome | Caller có đang nhận degraded data? |

**Tên metric ở bảng là tên logic cần đo**, không phải khẳng định mọi framework tự xuất metric cùng tên. Micrometer/Observation, Resilience4j, Reactor Netty, API gateway và metrics của Inventory có naming khác nhau. Kiểm tra nguồn dữ liệu, version và nhãn khi xây dashboard.

### 29.1. Metric labels an toàn

Nên dùng tên dependency, route template, operation class, result type và phase chuẩn hóa. **Không dùng SKU, user ID, idempotency key, request ID hoặc raw URL chứa query nhạy cảm làm metric label**; cardinality cao dễ làm hệ thống giám sát quá tải đúng lúc incident.

### 29.2. Cảnh báo “đã CLOSED nhưng vẫn quá tải”

Breaker state `CLOSED` không đủ để đóng incident. Có thể đặt điều kiện đóng sự cố khi **latency, error rate, saturation, backlog và fallback rate** cùng ổn định trong một khoảng thời gian đủ dài, với tổng outbound throughput phù hợp quota. Cần tránh cảnh báo lặp quá dày khi nhiều pod chuyển state khác thời điểm.

## 30. Kiểm thử state machine và giới hạn HALF_OPEN

Test unit không cần HTTP server để xác minh một breaker có permission theo trạng thái. Ví dụ Resilience4j 2.x, JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

class RecoveryBreakerTest {

    @Test
    void healthyProbesCloseCircuit() {
        CircuitBreakerConfig config =
                CircuitBreakerConfig.custom()
                        .permittedNumberOfCallsInHalfOpenState(2)
                        .failureRateThreshold(50.0f)
                        .build();

        CircuitBreaker cb =
                CircuitBreaker.of("recovery-unit", config);
        cb.transitionToOpenState();
        cb.transitionToHalfOpenState(); // Kiểm soát state trong test.

        AtomicInteger calls = new AtomicInteger();
        Supplier<String> probe =
                CircuitBreaker.decorateSupplier(cb, () -> {
                    calls.incrementAndGet();
                    return "ok";
                });

        assertEquals("ok", probe.get());
        assertEquals("ok", probe.get());
        assertEquals(2, calls.get());
        assertEquals(CircuitBreaker.State.CLOSED,
                cb.getState());
    }
}
```

**Test này chỉ kiểm tra state machine**, chưa chứng minh 20 pod không dồn tải. Cần test limiter/bulkhead và network request count riêng. Mã chuyển state `transitionToHalfOpenState()` chỉ dùng cho test kiểm soát, không phải policy thường ngày để vận hành qua mặt breaker.

### 30.1. Test quota HALF_OPEN khi các probe đang chạy

Để chắc chắn probe thứ ba bị từ chối khi chỉ có **hai permission**:

1. Tạo breaker HALF_OPEN với `permittedNumberOfCallsInHalfOpenState = 2`.
2. Dùng `CountDownLatch` giữ hai probe đang chạy, chưa trả result.
3. Khi cả hai đã bắt đầu, gọi probe thứ ba.
4. Assert `CallNotPermittedException` và counter supplier không tăng.
5. Nhả latch, cho hai probe thành công; kiểm tra CLOSED.

**Không dùng `Thread.sleep(...)` để đoán hai probe đã thực sự đi qua.** Latch/barrier làm test có thể lặp lại trên CI mà không phụ thuộc tốc độ CPU. Thứ ba chỉ bị chặn **khi hai slot thực sự đang được chiếm**, không phải sau khi hai probe đã hoàn tất và breaker CLOSED.

## 31. Kiểm thử ramp-up, rate limiting và queue draining

Một test kiểm soát ramp cần mô phỏng **nhiều nguồn request** và đo admission:

```text
Test fixture:
  20 caller/replica simulators
  1 fake Inventory với counter requestsReceived
  recovery stages: 5 -> 10 -> 20 RPS tổng
  concurrency caps: 2 -> 4 -> 8
  mỗi logical request có deadline 2s
  retries bị tắt hoặc quản lý rõ trong test

Step 1: PROBING
  Chỉ cho số HTTP probes đã định, không gửi backlog.

Step 2: RAMPING
  Gửi 1.000 logical requests trong một cửa sổ có đo.
  Assert:
    - RPS tổng tới backend không vượt quota + burst allowance.
    - Concurrency đang chạy không vượt cap.
    - Task đã quá deadline bị drop trước transport.

Step 3: overload
  Fake Inventory trả 503/chậm trong một khoảng.
  Assert:
    - Rate/concurrency giảm theo policy.
    - Không có vòng retry ngay không giới hạn.

Step 4: recovery
  Trả HTTP 200 + body hợp lệ, giữ p95 trong ngưỡng.
  Assert:
    - Rate chỉ tăng sau đủ cửa sổ healthy.
    - Không nhảy thẳng từ PROBING lên full rate.
```

**Quan trọng:** một limiter có thuật toán cấp permission theo chu kỳ có thể cho phép **burst hợp lệ** ở ranh giới thời gian; test không nên áp quy tắc “tối đa N request trong mọi cửa sổ trượt bất kỳ” nếu implementation không hứa như vậy. Định nghĩa trước **measurement window và burst allowance**, rồi assert theo semantics thực tế.

### 31.1. Kiểm thử deadline của queue

Dùng clock hoặc scheduler test kiểm soát:

- Request A đã hết deadline khi được lấy khỏi queue → backend counter không tăng.
- Request B còn đủ budget → được gửi nếu có permission.
- Request C có side effect và kết quả không rõ → đưa vào luồng đối soát, không âm thầm drop như GET đã hết hạn.
- Khi caller cancel trong lúc chờ quota, pending giảm và không gửi HTTP sau cancel.

### 31.2. Kiểm thử singleflight

Cho 100 callers cùng lấy `stock:SKU-42` bằng một `StockSingleflight`:

- Underlying `fetcher` chỉ chạy **một lần** khi các request đồng thời chồng lấn.
- 99 dependent futures vẫn nhận cùng kết quả hợp lệ mà không cần 99 HTTP requests.
- Nếu một waiter cancel dependent future, underlying shared fetch vẫn phục vụ các waiter khác.
- Sau khi shared fetch kết thúc, mapping `inFlight` được xóa để request sau có thể refetch.
- Nếu upstream fail/hết deadline, map cũng phải cleanup, không giữ entry vĩnh viễn.

Test nhiều SKU/tenant khác nhau để chắc chắn dữ liệu bảo mật không bị chia sẻ sai key.

## 32. Ma trận fault injection cho giai đoạn phục hồi

Kiểm thử phục hồi chỉ bằng “server trả 200 sau 503” còn thiếu nhiều kịch bản. Nên dùng test HTTP server có socket thật (MockWebServer, WireMock hoặc tương đương) và môi trường network có thể điều khiển lỗi.

| Tình huống | Cách mô phỏng | Điều phải xác minh |
| --- | --- | --- |
| Breaker OPEN | Gây đủ failures trên cùng instance | HTTP request mới bị chặn, backend counter không tăng |
| HALF_OPEN có ít probe | Hai probe bị giữ bằng latch | Probe vượt quota bị từ chối; không xả backlog |
| Probe 200 nhưng body sai | JSON sai schema/SKU | Không được tính “phục hồi hoàn toàn” nếu contract sai |
| Service mới restart | Trả 200 nhanh cho 3 request, sau đó chậm | Không lập tức tăng full traffic |
| Latency p95 tăng | Server trì hoãn ngẫu nhiên có kiểm soát | Controller dừng/tụt ramp theo cửa sổ |
| HTTP 503 | Server trả `503` kèm `Retry-After` | Retry có giới hạn; không đồng bộ thử lại |
| HTTP 429 | Giới hạn quota giả | RPS được giảm, tuân thủ retry hint |
| Gateway 504 | Proxy trả status 504 | Phân biệt HTTP response với local read timeout |
| DNS lookup lỗi | Resolver giả trả NXDOMAIN hoặc timeout | Không biến lỗi thành HTTP 500 giả, không retry vô hạn |
| TCP connect bị drop | Network harness drop SYN | Connect timeout và cleanup resource |
| TLS handshake treo | Server accept TCP nhưng không hoàn tất TLS | Không tắt TLS verification để test pass |
| Pool cạn connection | Giữ nhiều HTTP/1.1 bodies | Pending/acquire timeout, admission cap đúng |
| HTTP/2 nhiều streams | Multiplex trên một TLS connection | Không giả một stream = một connection |
| Cache stampede | 100 callers cùng key | Singleflight giảm fetch count |
| Cache miss nhiều key | 100 keys khác nhau | Rate limiter vẫn giới hạn tổng upstream |
| 20 replicas cùng probe | Đồng bộ thời điểm OPEN → HALF_OPEN | Cluster-level quota không bị vượt |
| Retry đồng pha | Backoff không jitter rồi bật jitter | Quan sát phân phối attempts theo thời gian |
| Queue chứa task hết hạn | Preload 2.000 entries deadline 2s | Không gửi các GET đã quá deadline |
| Caller cancel khi chờ quota | Hủy subscription/future | Không phát HTTP attempt muộn, pending được cleanup |
| POST commit rồi mất response | Server ghi rồi reset socket | Kết quả UNKNOWN, tra cứu; không tạo duplicate |
| Một zone lỗi | Router chia request theo zone | Không xả toàn bộ tải sang zone còn khỏe |
| Controller metrics mất | Không có dữ liệu p95/error trong một cửa sổ | Giữ quota an toàn, không tự xem HEALTHY |

**Đừng dựa duy nhất vào exception của Java caller.** Một bài test tốt cần biết backend thực sự nhận **bao nhiêu request**, điều gì xảy ra trong connection pool, số attempts sau retry và latency tổng khi admission đã cho qua.

### 32.1. Vì sao MockRestServiceServer chưa đủ?

Spring `MockRestServiceServer` rất hữu ích để test URI, header, body, HTTP status và decoder của RestClient. Nhưng nó **không kiểm chứng được TCP/TLS, DNS, pool acquisition hay giới hạn mạng thật**. Với các vấn đề thundering herd, cần server/socket thật hoặc test harness có khả năng đo connection/request count và phản ứng khi bị quá tải.

### 32.2. Kết quả kiểm thử phải phân tầng

Một pipeline test có thể gồm:

1. **Unit:** thuật toán ramp, backlog expiry, parse Retry-After và backoff giới hạn.
2. **Component:** breaker/limiter/bulkhead + adapter, state và permission.
3. **HTTP integration:** MockWebServer/WireMock, response codes, body, connection count.
4. **Load/staging:** 20 pod cùng recovery, quota toàn cụm và p95/p99 thực.
5. **Chaos/failure injection:** network cut, gateway retries, partial dependency recovery, pod rollout.

Chỉ khi các tầng phối hợp đạt tiêu chí mới có thể tự tin rằng “phục hồi có kiểm soát” có hiệu lực trong thực tế.

## 33. Runbook vận hành khi dịch vụ trở lại

Một runbook giảm rủi ro khi Inventory vừa phục hồi có thể theo trình tự:

<escape>1.</escape> **Xác nhận nguyên nhân gốc.** Kiểm tra upstream health, DB/cache availability, số connection và queue. Không lấy một endpoint health 200 làm tín hiệu duy nhất.

<escape>2.</escape> **Giữ giới hạn bảo vệ.** Circuit breaker HALF_OPEN probes hoặc traffic thấp, rate limiter/bulkhead tiếp tục hoạt động, connection pool không mở rộng vô hạn.

<escape>3.</escape> **Tính tổng tải từ mọi nguồn.** Đếm Order replicas, gateway retries, service mesh, cron jobs, batch workers và hệ thống khác cùng gọi Inventory.

<escape>4.</escape> **Loại bỏ tác vụ đã hết hạn.** Hủy GET/UI requests không còn giá trị; giữ các job có nghĩa vụ xử lý ở queue bền vững với idempotency, không quên đối soát POST chưa rõ trạng thái.

<escape>5.</escape> **Phục hồi ở mức tối thiểu.** Cho phép số request nhỏ đã định, có timeout/overall deadline, validate cả status lẫn body.

<escape>6.</escape> **Quan sát đủ cửa sổ.** So p95/p99, 429/503/504, timeout, DB saturation, pool pending và actual backend RPS với SLO.

<escape>7.</escape> **Tăng dần rate/concurrency.** Chỉ tăng sau nhiều cửa sổ khỏe; khi chỉ số xấu thì giảm nhanh hơn tăng, có cooldown.

<escape>8.</escape> **Khôi phục các tính năng phụ trợ.** Prefetch, suggestion, report/batch jobs được đưa lại sau luồng giao dịch quan trọng, trong quota riêng.

<escape>9.</escape> **Xác nhận không còn degradation ẩn.** Kiểm tra fallback count, stale cache age và backend traffic, không chỉ tỷ lệ HTTP 200 của Order.

<escape>10.</escape> **Kết thúc incident có bằng chứng.** Ghi lại thời điểm breaker CLOSE, quota ramp, số attempts, p95/p99, backlog, những quyết định manual override và các giao dịch cần reconciliation.

### 33.1. Khi nào nên rollback ramp?

Giảm quota hoặc quay lại chế độ hạn chế khi:

- Error/timeout tăng trên nhiều mẫu, đặc biệt `5xx` hoặc TLS/connect failure.
- p95/p99 latency tiếp tục tăng theo RPS mà không có headroom.
- DB connections, thread pool, queue hoặc memory của Inventory bão hòa.
- Upstream tiếp tục trả `429` cho cùng quota/rate.
- Gần như mọi request đều do retry tạo ra thay vì nhu cầu người dùng mới.
- Có dấu hiệu **sai dữ liệu**, không chỉ chậm: JSON contract mismatch, kết quả ghi không nhất quán.

Không cố giữ quota cao vì “breaker đang CLOSED”. Breaker có thể chưa đủ mẫu để OPEN, trong khi latency/saturation đã cảnh báo quá tải.

### 33.2. Không tắt breaker/limiter như biện pháp thử nhanh

Để “xem server đã khỏe chưa”, tắt toàn bộ limiter hoặc cưỡng bức `CLOSED` có thể gây herd nguy hiểm. Nếu cần manual override, phải có quyền hạn, thời hạn áp dụng, audit trail, hard cap và cơ chế hoàn nguyên. Khi `FORCED_OPEN` được dùng để bảo vệ upstream, cần runbook mở lại **có thăm dò và ramp**, không chuyển thẳng sang full traffic.

## 34. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Breaker HALF_OPEN thành công là có thể xả 100% traffic.” | Probe chỉ chứng minh năng lực phục vụ tải thấp; cần ramp-up ngoài breaker. |
| “CLOSED là dịch vụ khỏe ở mọi mức tải.” | CLOSED là state cho phép call, không cam kết capacity. |
| “Rate limiter 10 RPS mỗi pod bảo đảm 10 RPS toàn cụm.” | Với N pod độc lập, tổng có thể xấp xỉ N × local limit. |
| “Pool 20 connection là 20 RPS.” | Connection pool giới hạn socket/reuse, không trực tiếp giới hạn tốc độ. |
| “HTTP/2 một request chiếm một TCP connection.” | Nhiều stream có thể multiplex trên cùng connection. |
| “Chỉ rate limit là đủ, không cần concurrency cap.” | Latency tăng vẫn có thể làm in-flight bão hòa. |
| “Chỉ bulkhead là đủ, không cần rate limiter.” | Request trả rất nhanh vẫn có thể vượt quota RPS. |
| “Tăng max threads làm upstream phục hồi nhanh hơn.” | Có thể tăng tải và số connection mà backend không chịu nổi. |
| “Hàng đợi tồn đọng luôn cần xử lý hết trước request mới.” | Task hết deadline có thể nên hủy; job bền vững phải có policy riêng. |
| “Mọi GET đã xếp hàng vẫn có ích sau vài phút.” | Cần xét caller còn chờ, deadline và freshness. |
| “Jitter đồng nghĩa tự giảm tổng retry attempts.” | Jitter phân tán thời điểm; max attempts/budget vẫn phải đặt riêng. |
| “Full jitter luôn đợi ít nhất base delay.” | Full jitter có thể bằng 0; thêm minimum nếu policy yêu cầu. |
| “Retry-After: 3 nghĩa 3 ms.” | Giá trị delta-seconds là giây; cũng có dạng HTTP-date. |
| “Mọi Retry-After đều cần chờ đến hết rồi retry.” | Phải kiểm tra deadline/attempt budget, có thể kết thúc sớm. |
| “Singleflight thay thế cache trên tất cả pod.” | Singleflight ví dụ chỉ gộp fetch đang diễn ra trong một JVM. |
| “Một waiter cancel phải cancel shared fetch.” | Shared fetch có nhiều waiter; cần isolation cancellation và deadline riêng. |
| “Stale cache có thể dùng cho mọi API.” | Giá checkout, tồn kho commit, quyền và thanh toán thường không được giả dữ liệu. |
| “HTTP 429 từ upstream chứng minh upstream chết.” | Có thể chỉ là quota; cần throttling/retry policy. |
| “Breaker OPEN tự giảm mọi request từ gateway/mesh.” | Các caller/replica/hop khác có thể vẫn gửi traffic. |
| “200 từ health endpoint đủ xác nhận POST sẵn sàng.” | POST có thể phụ thuộc DB/transaction không được health endpoint kiểm tra. |
| “POST timeout là chưa ghi.” | Server có thể đã commit; cần idempotency và đối soát. |
| “Frontend nhận 200 nghĩa backend đã ổn.” | Fallback/cache có thể che sự cố; cần actual upstream metrics. |
| “Không có backend request nghĩa breaker đã OPEN.” | Có thể do limiter, bulkhead, DNS, pool hoặc chưa subscribe; phải kiểm chứng nguồn. |
| “Có thể làm metric per SKU để xem từng breaker.” | Tạo ID động có thể làm nổ cardinality và state. |

## 35. Checklist trước khi áp dụng trong production

1. **Dependency:** Đã biết công suất an toàn, quota và mô hình failover/zone của upstream?
2. **Breaker:** `CLOSED/OPEN/HALF_OPEN` được cấu hình đúng sliding window, minimum calls và error classification?
3. **Probe:** `HALF_OPEN` có giới hạn, timeout và response validation, không dùng POST tạo dữ liệu giả?
4. **Ramp:** Có state/operational policy riêng để tăng từng bước, không chỉ dựa vào breaker CLOSED?
5. **Rate:** RPS cap có đúng **toàn cụm** khi scale N replica, tính cả gateway/mesh và caller khác?
6. **Concurrency:** Bulkhead/active call cap có phù hợp p95 latency, thread/DB/pool capacity?
7. **Queue:** Có giới hạn depth/wait time, loại task đã hết deadline và ưu tiên rõ?
8. **Timeout:** DNS/connect/TLS/response timeout và overall deadline đã được kiểm chứng trên transport?
9. **Retry:** Có max attempts, exponential backoff+jitter, Retry-After, idempotency và phối hợp các hop?
10. **Load shedding:** Có lỗi/result rõ khi không đủ quota, không giả upstream status?
11. **Cache:** TTL/stale policy, singleflight, key theo tenant/quyền và không giữ future vĩnh viễn?
12. **Warm-up:** Có jitter, connection reuse, readiness và không tạo burst synthetic traffic?
13. **Security:** Không tắt TLS validation, không gửi credential tới host failover chưa tin cậy?
14. **Write operations:** Có idempotency key, status lookup/reconciliation và chống ghi trùng khi mất response?
15. **Observability:** Có breaker state, quota stage, rate/concurrency, queue, HTTP attempts, fallback, cache và p95/p99?
16. **Controller:** Có minimum sample count, hysteresis, cooldown, lower/upper bound, fallback khi metrics mất?
17. **Tests:** Unit ramp, HALF_OPEN quota, network fault, multi-pod load, queue expiry và backend request count đều có?
18. **Runbook:** Có người chịu trách nhiệm, quyền manual override, audit và tiêu chuẩn đóng incident?
19. **Resource cleanup:** Khi bị cancel/timeout/rejected, response body, buffer, connection và worker không bị giữ?
20. **Business correctness:** Không dùng `Unavailable` như `OutOfStock` và không trả receipt success giả?

## 36. Bài tập tình huống tự thực hành

**Đề bài:** Inventory API có giới hạn 240 RPS toàn cụm. Order API chạy 12 pod. Trong đợt outage, 800 request GET bị tồn đọng; mỗi request có deadline 3 giây. Khi breaker HALF_OPEN, mỗi pod cho phép 2 probe. Ban vận hành muốn đưa lại traffic theo bốn mức: 10%, 25%, 50% và 100% công suất.

**Yêu cầu:**

1. Tính quota **toàn cụm** ở từng mức.
2. Nếu chia đều, quota trung bình mỗi pod là bao nhiêu? Vì sao giới hạn cục bộ có thể không đủ?
3. Có tối đa bao nhiêu probe có thể đi tới upstream gần đồng thời nếu tất cả 12 pod cùng HALF_OPEN?
4. 800 GET đã chờ 10 giây có nên xả hết không, khi deadline 3 giây?
5. Nếu ở mức 50%, p95 tăng và 429 xuất hiện, tiếp tục tăng hay hạ quota?
6. Nếu một POST reservation đã commit trước timeout, có nên tạo idempotency key mới để retry không?

**Gợi ý đáp án:**

| Giai đoạn | Phần trăm quota | Quota toàn cụm | Trung bình/pod nếu phân đều |
| --- | ---: | ---: | ---: |
| RAMP 1 | 10% | 24 RPS | 2 RPS |
| RAMP 2 | 25% | 60 RPS | 5 RPS |
| RAMP 3 | 50% | 120 RPS | 10 RPS |
| NORMAL | 100% | 240 RPS | 20 RPS |

Với 12 pod và tối đa 2 probe/pod, có thể có **24 probe gần đồng thời**; cần quota/probe coordination nếu upstream vừa phục hồi không chịu được burst đó. 800 GET sau 10 giây **đã vượt deadline 3 giây**, nên loại bỏ thay vì gửi thành traffic mới nếu không còn consumer cần kết quả. Khi xuất hiện `429` hoặc p95 xấu đi, **giữ/giảm quota**, điều tra saturation và tôn trọng retry hint. POST có kết quả chưa rõ cần **tra cứu/đối soát và giữ idempotency key cùng operation**, không tạo key mới để retry mù.

## 37. Tổng kết

**Phục hồi có kiểm soát không kết thúc khi circuit breaker chuyển từ HALF_OPEN sang CLOSED.** Các probe chỉ xác minh rằng upstream có thể phục vụ một lượng nhỏ request có kiểm soát; chúng **không chứng minh** upstream đã chịu được traffic bình thường hay backlog tích tụ trong outage.

Để tránh **thundering herd**, hệ thống nên kết hợp:

- **Circuit breaker** để phát hiện suy giảm và thăm dò bằng số permission hạn chế.
- **Rate limiter và bulkhead** để giữ tổng RPS/concurrency dưới công suất an toàn.
- **Ramp-up theo giai đoạn** dựa trên latency, error, saturation và đủ cửa sổ quan sát.
- **Exponential backoff có jitter**, đọc `Retry-After` và giới hạn retry toàn operation.
- **Admission/queue draining theo deadline**, không gửi request đã hết hạn.
- **Cache có freshness policy và request coalescing**, giảm cache stampede đúng trường hợp.
- **Multi-replica quota coordination**, tính cả gateway, mesh, job và các caller khác.
- **Idempotency/reconciliation** cho ghi giao dịch có kết quả chưa rõ.
- **Observability và fault-injection tests** để chứng minh backend nhận đúng số HTTP attempts.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, một HTTP client đáng tin cậy phải biết **khi nào nên ngừng gọi** và cũng phải biết **khi nào, bao nhiêu và với ngân sách nào được phép gọi lại**. Phục hồi từng bước, có đo lường và giới hạn giúp dịch vụ ổn định lâu dài thay vì biến thời điểm vừa khỏe trở lại thành khởi đầu của một vòng sự cố mới.
