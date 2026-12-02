# Retry với exponential backoff và jitter trong Alibaba Cloud Java SDK/OpenAPI

## 1. Bối cảnh: gọi OpenAPI bị throttling giữa đợt mở rộng hạ tầng

Một nền tảng học tập chạy ứng dụng Spring Boot trên Alibaba Cloud cần định kỳ đọc trạng thái ECS, quản lý OSS, giám sát CloudMonitor và điều chỉnh một số tài nguyên qua OpenAPI. Trong một đợt mở rộng, 100 workers cùng gọi API trong thời gian ngắn. Một số requests trả `Throttling.User` hoặc HTTP 429; một số gặp timeout, HTTP 503 hoặc mất kết nối. Nếu mọi worker retry **ngay lập tức**, lượng truy cập vào API tăng tiếp và tạo **retry storm**. Nếu thay bằng sleep cố định 1 giây, tất cả workers lại thức dậy cùng thời điểm, gây một đợt xung tải mới.

**Exponential backoff** cho mỗi lần thử thất bại chờ lâu hơn lần trước; **jitter** làm ngẫu nhiên thời gian chờ để các client không đồng bộ nhịp retry. Nhưng câu hỏi quan trọng hơn là: *API có được retry an toàn hay không?* Nếu gọi `RunInstances` timeout sau khi cloud đã tạo máy, retry với request mới không có idempotency key có thể tạo **hai ECS instances và phát sinh phí**.

Trong chương **SDK và OpenAPI cho Java** của module **CLOUD_PROVIDERS_ALIBABA**, bài này phân tích retry theo từng **dòng Java SDK chính thức**, cách thiết kế deadline, idempotency, throttle-aware pacing, cấu hình Spring Boot, bảo mật RAM/VPC, observability và FinOps. Ví dụ tập trung vào API **read-only ECS DescribeInstances** để không vô tình tạo/xóa tài nguyên; các API có side effect được minh họa về mặt thiết kế và dùng mock trong lab.

### 1.1. Mục tiêu học tập

Sau bài, học viên có thể:

1. Phân biệt **retryable transport error**, **throttling**, **service unavailable**, **business/permission error** và **unknown outcome**.
2. Giải thích exponential backoff, cap, **full jitter**, **equal jitter** và **decorrelated jitter**, cũng như cách áp dụng vào lượng clients lớn.
3. Phân biệt Alibaba Cloud **Java SDK V2.0 (synchronous)**, **Java asynchronous SDK** và **Java SDK V1.0**: lớp cấu hình, mặc định và API khác nhau.
4. Thiết kế retry chỉ khi operation idempotent hoặc có **ClientToken/operation reconciliation**, không tạo tác dụng phụ trùng.
5. Đọc server-side throttling/quota hints, HTTP `Retry-After` nếu API cung cấp, và phân biệt với client-side rate limiting.
6. Giới hạn retry bằng **maxRetries, attempt timeout, total deadline, retry budget, concurrency cap** và backpressure.
7. Cài đặt Java retry utility **testable**, có clock/sleeper/random injectable, xử lý `InterruptedException` và overflow.
8. Tích hợp SDK V2.0 `RuntimeOptions`, Java async `RetryPolicy` hoặc SDK V1.0 throttling policy mà **không xếp chồng retry**.
9. Xây metrics/trace theo `product, action, region, errorCode, requestId, attempt` và vận hành tại ACK/ECS.
10. Diễn tập fault injection HTTP 429/503/timeout, retry storm, idempotency, total deadline và phân tích chi phí.

**Thông điệp:** Retry là biện pháp **phục hồi lỗi tạm thời**, không phải giải pháp tăng quota và cũng **không phải bằng chứng thao tác trước chưa thực hiện**. Jitter giảm đồng bộ các lần retry; idempotency và reconciliation bảo vệ tính đúng đắn.

## 2. Một OpenAPI call có những điểm thất bại nào?

```mermaid
sequenceDiagram
    participant A as Spring Boot / ACK worker
    participant C as Alibaba Cloud Java SDK
    participant P as OpenAPI gateway / product
    participant R as ECS/RDS/OSS resource
    A->>C: DescribeInstances(request)
    C->>P: Signed HTTPS request
    alt Throttled
        P-->>C: 429 / Throttling.User
        Note over C: Backoff + jitter if policy allows
        C->>P: Retry same logical operation
    else Temporary network loss
        C-xP: Connection/read timeout
        Note over C: Request may or may not have been applied
    else Successful
        P->>R: Query
        R-->>P: Result
        P-->>C: 200, RequestId
        C-->>A: Typed response
    end
```

Một request có thể thất bại ở các lớp khác nhau:

| Lớp | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| DNS/TLS/connect | `UnknownHostException`, handshake/connection timeout | Endpoint/Region, VPC, proxy, TLS, credentials/CA |
| HTTP gateway | `429 Too Many Requests`, `503 ServiceUnavailable`, `504` | Quota theo product/API/identity, `Retry-After` nếu có |
| SDK/OpenAPI error | `Throttling.Api`, `Throttling.User`, `InternalError`, `InvalidParameter` | Error `Code`, HTTP status, `RequestId` |
| Service state | `IncorrectInstanceStatus`, resource not found, async task pending | API-specific contract, current state, eventual consistency |
| Client budget | Read timeout, application deadline exceeded | Không retry sau deadline, tránh giữ thread |
| Business effect | ECS instance đã tạo nhưng response mất | ClientToken, query resource/operation status |

### 2.1. Retry không có nghĩa đổi request

Với read-only `DescribeInstances`, có thể lặp một truy vấn tương tự sau lỗi transient. Với `RunInstances`, mỗi attempt phải mang **cùng business request parameters và cùng ClientToken** để server nhận diện **một logical operation**. Không sinh ClientToken mới mỗi retry vì như vậy mỗi attempt trông như **một hành động mới**.

### 2.2. Bốn kết quả cần phân biệt

```text
SUCCESS        : server trả response thành công, response được parse
RETRYABLE      : lỗi tạm thời và operation đã được đánh giá an toàn để retry
NON_RETRYABLE  : input/permission/quota policy/business conflict cần sửa nguyên nhân
UNKNOWN        : timeout/lost response, không thể khẳng định side effect đã xảy ra chưa
```

Đối với thao tác đọc, `UNKNOWN` thường có thể thử đọc lại. Đối với thao tác tạo/xóa/sửa tài nguyên, phải biết **API có token idempotency hay không** và có thể **query trạng thái** để quyết định retry/compensation. Phân loại phải xét **product/action/version**, không dùng quy tắc HTTP chung cho mọi API.

## 3. Ba họ Java SDK cần phân biệt trước khi đọc hướng dẫn retry

| Dòng SDK | Cấu hình retry tiêu biểu | Mặc định theo tài liệu | Thuật toán trong tài liệu |
| --- | --- | --- | --- |
| **Alibaba Cloud Java SDK V2.0 synchronous** (Darabonba/Tea) | `com.aliyun.teautil.models.RuntimeOptions`: `autoretry`, `maxAttempts` | **Retry bị tắt**; nếu bật và không đặt số, tài liệu nêu tối đa 3 retries | Không mặc định hứa **full jitter** giống SDK async |
| **Java asynchronous SDK** (Darabonba Core AsyncClient) | `ClientOverrideConfiguration.setRetryPolicy(RetryPolicy)`, `numRetries`, `BackoffStrategy` | Default policy 3 retries, **full jitter** | Full jitter, base 100 ms, cap 20.000 ms theo tài liệu 06/2026 |
| **Java SDK V1.0 classic** (`aliyun-java-sdk-core`) | `RetryPolicy.builder()` gắn client/request, `maxNumberOfRetries`, throttling control | Tài liệu cơ chế mới mô tả retry **tắt mặc định** | **EqualJitter** exponential; advanced throttling là tính năng riêng |

**Quan trọng:** Không nhập nhằng `maxAttempts` (V2), `numRetries` (async) và `maxNumberOfRetries` (classic). Tên tham số và hành vi đếm có thể khác; trong lab phải **đếm số HTTP attempts quan sát được** để xác nhận. Với `numRetries(3)`/ `maxNumberOfRetries(3)`, thông thường là **tối đa ba retries sau initial call**, nhưng đừng tự suy đó là contract cho mọi SDK chỉ vì V2 có field `maxAttempts`.

Tài liệu chính thức để đối chiếu:

- V2.0 Java SDK retry (10/2025): <https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries>
- Java async SDK retry policy (06/2026): <https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy>
- Java SDK V1.0 retry (tài liệu classic): <https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1>
- Classic advanced throttling backoff (09/2026): <https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy>

### 3.1. Chọn một retry owner

Nếu SDK đã tự retry 3 lần, ứng dụng Spring Boot bọc quanh SDK thêm Resilience4j `maxAttempts=4`, một logical operation có thể có đến **4 × (1 + 3) = 16 HTTP attempts** trong kịch bản xấu. Nếu CloudFlow/queue worker bên ngoài retry lại nữa, amplification còn lớn hơn.

**Chính sách:** Mỗi API call boundary nên có **một retry owner được xác định**. Có thể để SDK quản lý những lỗi mà SDK nhận biết; hoặc tắt retry SDK để policy phía ứng dụng thực hiện full jitter/total deadline và phân loại business. Khi có nhiều tầng thật sự cần retry, phải đặt budget phối hợp và document vì sao.

## 4. Exponential backoff: công thức và ý nghĩa

Cho:

- `baseDelay` là thời gian cơ sở, ví dụ 100 ms.
- `retryIndex` bắt đầu bằng **0** cho lần retry thứ nhất, tăng 1 cho các lần sau.
- `cap` là thời gian chờ tối đa cho mỗi retry, ví dụ 20.000 ms.

Độ trễ exponential **chưa có jitter**:

\[
d_k = \min(\mathrm{cap}, \mathrm{baseDelay} \times 2^k)
\]

Ví dụ với base 100 ms và cap 1.600 ms:

| Retry index `k` | Delay chưa jitter |
| ---: | ---: |
| 0 | 100 ms |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 1.600 ms (đã cap) |

Nếu không có cap, lần retry thứ 20 có thể chờ hàng nghìn giây; nếu không có tổng deadline, một API call có thể mất lâu hơn cả vòng đời HTTP request, ACK visibility của queue worker hoặc deadline workflow.

### 4.1. Vì sao chỉ exponential vẫn gây đồng bộ?

Giả sử 1.000 Pods cùng gặp 429 lúc `12:00:00`. Không jitter, chúng retry lúc `12:00:00.1`, `12:00:00.3`, `12:00:00.7`... Nếu server vừa phục hồi, mọi Pod vẫn dồn vào cùng các mốc, có thể tiếp tục 429. **Jitter phá nhịp đồng bộ** bằng cách phân tán các lần thử trên một khoảng.

### 4.2. Cap không đồng nghĩa deadline

`cap=20s` nghĩa là mỗi lần sleep không quá khoảng 20 giây, **không** có nghĩa cả API call sẽ kết thúc trong 20 giây. Tổng thời gian bao gồm:

```text
attempt_1_network_duration
 + retry_sleep_1
 + attempt_2_network_duration
 + retry_sleep_2
 + ...
 + final_attempt_network_duration
```

Vì thế cần thêm **deadline cho toàn operation**, attempt timeout và max attempts.

## 5. Jitter: full, equal và decorrelated

Ký hiệu `d_k = min(cap, base × 2^k)`, còn `U(a,b)` là số ngẫu nhiên đều trong khoảng `[a,b)`.

| Biến thể | Công thức | Đặc điểm |
| --- | --- | --- |
| Không jitter | `sleep=d_k` | Đơn giản nhưng clients dễ lockstep |
| **Full jitter** | `sleep=U(0,d_k)` | Phân tán rộng, kỳ vọng chờ khoảng `d_k/2` |
| **Equal jitter** | `sleep=d_k/2+U(0,d_k/2)` | Có khoảng chờ tối thiểu `d_k/2`, kỳ vọng khoảng `0,75 d_k` |
| **Decorrelated jitter** | `sleep=min(cap,U(base,previousSleep×3))` | Phụ thuộc delay trước; ngẫu nhiên mạnh, không tăng đều từng bước |

**Full jitter** thường hợp lý khi nhiều clients đồng thời retry và server đang phục hồi, vì giảm xung cùng thời điểm. **Equal jitter** tránh retry quá sớm bằng mức chờ tối thiểu. **Decorrelated jitter** phù hợp một số adaptive schedulers nhưng cần giữ state, bound và test tốt hơn. Không chọn chỉ vì tên thuật toán; chọn theo **quota, tail latency, failure recovery và call budget**.

### 5.1. Ví dụ tính full jitter

Với `base=200ms`, `cap=3.200ms`, các lần retry có upper bound lần lượt **200, 400, 800, 1.600, 3.200 ms**. Nếu sampler trả các tỷ lệ `0.70, 0.20, 0.65, 0.40, 0.85` thì sleeps tương ứng:

```text
retry 1: [0..200ms)    × 0.70 = 140ms
retry 2: [0..400ms)    × 0.20 = 80ms
retry 3: [0..800ms)    × 0.65 = 520ms
retry 4: [0..1600ms)   × 0.40 = 640ms
retry 5: [0..3200ms)   × 0.85 = 2720ms
```

**Sleep không nhất thiết tăng từng lần** khi có jitter; điều tăng là **giới hạn trên** của khoảng rút ngẫu nhiên. Nếu hệ thống thực yêu cầu minimum spacing, full jitter có thể tạo delay gần 0; cân nhắc server hint/minimum floor hoặc equal jitter.

### 5.2. Sơ đồ phân tán và hiệu ứng herd

```mermaid
flowchart LR
    F["1000 requests fail at t0"] --> N["No jitter: same retry timestamps"]
    F --> J["Full jitter: distributed retry timestamps"]
    N --> B["Repeated burst -> 429 again"]
    J --> S["Smoother load, better chance of recovery"]
```

Jitter chỉ **giảm xác suất trùng thời điểm**, không làm quota lớn hơn. Nếu server cho phép 10 requests/s mà có 10.000 workers phải gọi API, phải có **queue, client-side token bucket, concurrency limiter** và điều chỉnh schedule chứ không chỉ ngẫu nhiên hóa sleep.

## 6. Khi nào retry? Ma trận lỗi theo Alibaba Cloud OpenAPI

**Không dùng quy tắc “mọi 5xx và 429 đều retry” mà bỏ qua ngữ nghĩa API.** Quyết định retry phải kết hợp **error class + operation semantics + idempotency + budget + server guidance**.

| Tình huống | Phản ứng mặc định | Vì sao |
| --- | --- | --- |
| `Throttling`, `Throttling.User`, `Throttling.Api` / HTTP 429 | Giảm tốc, jitter backoff, tôn trọng server quota hints | Server đang bảo vệ QPS, retry ngay làm quá tải |
| HTTP 408/request timeout | Retry read-only; mutation cần token/reconcile | Không biết server đã thấy request chưa |
| HTTP 500 `InternalError` | Có thể retry bounded theo product API | Có thể transient; mutation side effect có thể đã commit |
| HTTP 502/503/504 | Retry có điều kiện, có deadline | Proxy/service tạm unavailable nhưng outcome có thể mơ hồ |
| DNS glitch/connection reset | Retry bounded nếu network transient | Connect failure đôi khi trước server receive, read failure có thể sau commit |
| `InvalidParameter`, `MissingParameter` / 400 | **Không retry** | Request không tự hợp lệ sau sleep |
| `SignatureDoesNotMatch`, `InvalidAccessKeyId` / 401 | **Không retry cùng request vô hạn** | Kiểm credentials/signing/time skew |
| `Forbidden.RAM`, permission denied / 403 | **Không retry** | Cần RAM/role/ACL fix |
| `InvalidRegionId` hoặc endpoint mismatch | **Không retry** | Sửa Region/endpoint |
| Resource not found / 404 | Thường không; xem eventual consistency cụ thể | Có thể là sai ID, không cứ sleep là xuất hiện |
| `InsufficientBalance`, `QuotaExceeded` | Thường không retry ngay | Billing/quota/business policy, cần owner xử lý |
| `IncorrectInstanceStatus`, conflict/operation in progress | Chờ/query trạng thái hoặc sử dụng waiter được tài liệu cho phép | Không tạo operation mới khi một operation cũ đang chạy |
| `IdempotentParameterMismatch` | **Dừng và sửa logic**, không tạo token mới tự động | Cùng ClientToken nhưng payload khác là lỗi lập trình/contract |

**Lưu ý HTTP status:** Nhiều OpenAPI Alibaba Cloud trả **code riêng** trong error body (ví dụ `Throttling.User`), không phải mọi sản phẩm đều phản ánh cùng một HTTP status. Trên SDK V2.0 `TeaException.getCode()` cần được dùng để phân loại thay vì chỉ nhìn 429. Đặc biệt với 400/403 có lỗi quota/throttle specific, **product API reference** là nguồn quyết định.

### 6.1. Nguyên tắc không retry business errors

Một `DescribeInstances` trả lỗi `InvalidRegionId` dù retry 100 lần vẫn sai. Một `CreateDisk` bị `Forbidden.RAM` cần thay quyền hoặc role, không tạo hàng loạt retries gây spam audit. Một `RunInstances` thất bại vì không còn capacity tại zone có thể cần **xem các zone/instance types thay thế**, nhưng đó là **chiến lược lựa chọn lại tài nguyên có phê duyệt**, không chỉ retry y nguyên.

### 6.2. Cẩn thận exception classifier quá rộng

Java async SDK default retry condition trong tài liệu 06/2026 gồm **HTTP 408, 429, 500, 502, 503, 504** hoặc `AliyunException`/`IOException`. Đây là **policy cấp SDK**, không phải bằng chứng mọi API mutation idempotent. Nếu cần chặt hơn, tạo **custom RetryCondition** theo operation/case, hoặc tắt retry cho mutation không an toàn. Với `AliyunException` tổng quát, phải kiểm tra thư viện trả những subclass/status nào; không để một exception business bị retry chỉ vì thuộc base type.

## 7. Quota và `Retry-After`: server nói đợi bao lâu?

Alibaba Cloud OpenAPI áp dụng quota theo **product/API operation/identity/region** và thời gian, có thể biểu diễn như **5 requests/1 giây** hoặc **200 requests/60 giây**. OpenAPI Explorer có mục quota, Quota Center có thông tin **API Rate Limits**. Một API CloudMonitor cụ thể có hạn mức riêng, không dùng ngưỡng của ECS để gọi CloudMonitor.

Theo [Throttling and quota management](https://www.alibabacloud.com/help/en/openapi/throttling-and-quota-management) cập nhật 06/2026, hãy kiểm **quota cho từng API operation** và phân biệt hạn mức QPS với kích thước request, concurrent async operations hay resource quota.

### 7.1. `Retry-After` là HTTP hint, không chắc Alibaba Cloud API nào cũng trả

Khi server trả `Retry-After` hợp lệ, header có thể ở dạng:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

hoặc HTTP-date:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Sun, 29 Nov 2026 09:30:00 GMT
```

**Không mặc định** mọi OpenAPI trả header này hoặc Java V2 SDK tự áp dụng nó. Chỉ xử lý nếu response thực sự cung cấp và SDK/client expose header; nếu không có, dùng exponential backoff + jitter theo policy. Với date, dùng clock UTC/time parsing chuẩn và clamp negative to zero; tránh chờ vô hạn vì date sai/clock skew.

### 7.2. Kết hợp server hint với jitter sao cho không retry quá sớm

Một chính sách ứng dụng minh họa:

```text
jitterMs = fullJitter(retryIndex)
minServerDelayMs = parseRetryAfterSafely(response) or 0
delayMs = max(jitterMs, minServerDelayMs)

if delayMs > maxAllowedWait or remainingDeadline:
    stop and surface throttling/timeout
else:
    wait delayMs, then retry same logical operation
```

`max(jitter,Retry-After)` tránh thử trước thời điểm server yêu cầu, nhưng với nhiều clients có cùng `Retry-After`, chúng vẫn có thể cùng thức dậy ở thời điểm tối thiểu. Nếu muốn giảm herd mà **không vi phạm minimum**, thêm **small nonnegative dispersion** sau minimum, miễn vẫn trong deadline/budget, ví dụ `serverMin + U(0,100ms)`. **Không** giảm `Retry-After` bằng random nếu header là minimum wait.

### 7.3. V1 classic throttling-based backoff là tính năng riêng

Java SDK **V1.0 classic** core **4.6.0+** có tuỳ chọn `enableAliyunThrottlingControl(true)`, sử dụng thông tin server-side throttling để điều chỉnh thời gian backoff. Tài liệu Alibaba Cloud cập nhật **09/09/2026** nêu:

- Nếu **không throttled**, dùng EqualJitter exponential như policy thường.
- Nếu throttled, retry wait là **max(remaining throttling cycle, EqualJitter delay)**.
- Nếu wait cần thiết lớn hơn **max retry delay**, có thể bỏ retry/phát exception và lưu trạng thái throttle để tạm hạn chế requests.
- **Không phải API nào cũng hỗ trợ** cơ chế này; phải kiểm mục **Quotas Info** của action.

Vì thế không viết chung một rule cho tất cả SDK rằng “tự hiểu server quota và tự tạm ngắt client”. Đây là khả năng **classic advanced mode**, yêu cầu bật option và product/API hỗ trợ, có failure mode riêng.

### 7.4. Retry không phải rate limiting

Nếu một API chỉ cho **50 queries/s** và ứng dụng phát đều **300 queries/s**, exponential jitter sẽ giúp requests trượt thời điểm nhưng **không thể giải quyết tải nền cao hơn quota**. Cần:

1. Giảm producer/worker concurrency hoặc batch requests (nếu API hỗ trợ).
2. Cache kết quả read-only có TTL và invalidation thích hợp.
3. Dùng **distributed token bucket/central scheduler** khi nhiều ACK Pods cùng chia quota theo RAM identity.
4. Kiểm Quota Center, đề nghị tăng quota nếu phù hợp.
5. Dùng queue để buffer các công việc không cần đáp ứng ngay, có retention/expiry.

## 8. Java SDK V2.0 synchronous: `RuntimeOptions` và `maxAttempts`

Theo [Java SDK V2.0 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) (10/2025), retry **mặc định tắt**. Muốn bật cho một call:

```java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.autoretry = true;
runtime.maxAttempts = 3; // Theo hướng dẫn V2: tối đa 3 lần auto-retry

runtime.connectTimeout = 1500; // milliseconds, ví dụ cho lab
runtime.readTimeout = 3000;    // milliseconds, ví dụ cho lab
```

**Ưu tiên cấu hình:** per-request `RuntimeOptions` > client-level `Config` > defaults (đối với timeout). Tài liệu **Java SDK V2.0 configuration** ghi `readTimeout` mặc định 10.000 ms và `connectTimeout` mặc định 5.000 ms. Nhưng **3 × readTimeout** không phải tổng thời gian tối đa, vì còn network, backoff, retries, queuing, credential refresh. Đặt **end-to-end budget** tại service.

### 8.1. Mẫu ECS `DescribeInstances` — read-only, dùng default credential chain

```java
import com.aliyun.credentials.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsReadOnlyRetryExample {
    public static void main(String[] args) throws Exception {
        // Cấu hình phải là vùng mà tài khoản lab có quyền đọc.
        String region = System.getenv("LAB_REGION");
        if (region == null || region.isBlank()) {
            throw new IllegalArgumentException("Set LAB_REGION");
        }

        // Reuse credential provider & SDK client across calls; no raw AK in code.
        Client credentials = new Client(); // default credential chain
        Config config = new Config();
        config.setCredential(credentials);
        config.setRegionId(region);
        com.aliyun.ecs20140526.Client ecs =
            new com.aliyun.ecs20140526.Client(config);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.autoretry = true;
        runtime.maxAttempts = 3;
        runtime.connectTimeout = 1500;
        runtime.readTimeout = 3000;

        DescribeInstancesRequest request = new DescribeInstancesRequest()
                .setRegionId(region)
                .setPageSize(10);

        try {
            DescribeInstancesResponse response =
                ecs.describeInstancesWithOptions(request, runtime);
            System.out.println("DescribeInstances succeeded");
            // Chỉ log count/RequestId đã masking, không dump full instance data.
        } catch (TeaUnretryableException networkExhausted) {
            System.err.println("SDK transport retries exhausted");
            // Keep lastRequest details in restricted incident logging only.
            throw networkExhausted;
        } catch (TeaException apiError) {
            System.err.println("API error code=" + apiError.getCode());
            // Preserve RequestId for OpenAPI Diagnostics.
            throw apiError;
        }
    }
}
```

**Phạm vi:** Ví dụ có thể gọi **API read-only thật** nếu đủ credentials và Region; bài học **chưa thực thi**. Maven dependency tham khảo từ tài liệu ECS Java SDK V2.0 (04/2026) là `com.aliyun:ecs20140526:5.3.0`; chọn version được phê duyệt theo BOM/security policy khi làm lab. Credentials tool có thể cần `com.aliyun:credentials-java` nếu dependency graph chưa chứa, dùng version hiện hành tương thích. Chạy với **RAM role/STS hoặc RAM user read-only**, không dùng root AK. Trong Production, đưa client vào Spring singleton bean và đo attempts/timeouts.

### 8.2. Không suy từ V2 `RuntimeOptions` rằng có full jitter

Tài liệu V2 mô tả `autoretry/maxAttempts`, nhưng **không tuyên bố** đây là cùng `FullJitterBackoffStrategy` của Java async SDK. Nếu yêu cầu thuật toán full jitter chính xác và endpoint policy đặc biệt, chọn SDK hỗ trợ cấu hình policy tương ứng **hoặc** tự bọc logic ở tầng ứng dụng **sau khi tắt auto retry**, kiểm thử theo version. Không bọc full jitter ngoài một SDK đang auto retry mà không tính budget.

## 9. Java asynchronous SDK: `RetryPolicy` và FullJitter

Java asynchronous SDK có builder `AsyncClient` và `ClientOverrideConfiguration`. Tài liệu [Configure Retry Policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) cập nhật **04/06/2026** cung cấp policy mặc định:

| Thuộc tính | Giá trị/tính năng theo tài liệu async |
| --- | --- |
| `numRetries` | Mặc định tối đa **3 retries** |
| `BackoffStrategy.defaultStrategy()` | **Exponential backoff + full jitter** |
| Base delay | **100 ms** |
| Max backoff time | **20.000 ms** |
| Retry status | **408, 429, 500, 502, 503, 504** |
| Retry exceptions | `AliyunException`, `IOException` |

### 9.1. Client-level retry policy

```java
// Fragment từ API Java asynchronous SDK; giả sử AsyncClient và provider
// đã được import/khởi tạo đúng theo generated product SDK.
AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        darabonba.core.client.ClientOverrideConfiguration.create()
            .setRetryPolicy(
                darabonba.core.policy.retry.RetryPolicy.builder()
                    .backoffStrategy(
                        darabonba.core.policy.retry.backoff.BackoffStrategy.defaultStrategy()
                    )
                    .retryCondition(
                        darabonba.core.policy.retry.conditions.RetryCondition.defaultRetryCondition()
                    )
                    .numRetries(3)
                    .build()
            )
    )
    .build();
```

**Đây là fragment đúng vai trò API async**; `AsyncClient` và `provider` là type/instance từ generated service SDK và credential provider tương thích, phải đối chiếu theo sản phẩm/phiên bản. Không import `com.aliyun.teautil.models.RuntimeOptions` rồi kỳ vọng nó tự thay `ClientOverrideConfiguration` của AsyncClient.

### 9.2. Tuỳ chỉnh FullJitterBackoffStrategy

```java
darabonba.core.policy.retry.backoff.BackoffStrategy strategy =
    darabonba.core.policy.retry.backoff.FullJitterBackoffStrategy.builder()
        .baseDelay(java.time.Duration.ofMillis(200))
        .maxBackoffTime(java.time.Duration.ofMillis(10000))
        .build();
```

Đoạn snippet giả định `FullJitterBackoffStrategy` là subtype `BackoffStrategy` đúng với dependency đang dùng. Đặt `200ms/10s` theo SLO; không dùng default `100ms/20s` cho mọi operations. Với API quota theo phút, base 100ms có thể quá thấp; nếu server có `Retry-After` hoặc quota cycle còn 30 giây, phải cân nhắc delay dài hơn hoặc **không retry trong cùng synchronous request**.

### 9.3. Custom retry conditions có thể thay default

Java async SDK hỗ trợ `StatusCodeCondition`, `ExceptionsCondition`, và ghép `OrRetryCondition`/`AndRetryCondition`. Tài liệu nhấn mạnh: khi custom condition, **nó thay thế** tập default, không phải tự động bổ sung. Nếu bạn chỉ truyền `StatusCodeCondition(503)`, thì 429/IOException có thể không còn được retry theo default. Test unit với mock statuses, đồng thời **exclude unsafe business mutations** dù status technically retryable.

### 9.4. Async không có nghĩa tự giới hạn concurrency

Một `AsyncClient` trả `CompletableFuture`/async response theo SDK không làm 5.000 calls đồng thời trở nên an toàn với quota 50 QPS. Cần **in-flight semaphore, queue, rate limiter và cancellation**. Tránh block event-loop bằng `Thread.sleep` nếu tự code retry; dùng nonblocking scheduling theo framework được chấp thuận.

## 10. Java SDK V1.0 classic: EqualJitter và throttling policy

Dòng SDK legacy `com.aliyuncs.*` có **RetryPolicy** riêng, từ `aliyun-java-sdk-core` **4.6.0+** có cơ chế retry và advanced throttling. Theo tài liệu classic, default retry **disabled** và rule **per-request ưu tiên** so với client rule.

### 10.1. Cấu hình retry policy (legacy)

```java
// Fragment legacy SDK V1; giả sử request là com.aliyuncs.AcsRequest
// và RetryPolicy đúng package từ aliyun-java-sdk-core 4.6.0+.
RetryPolicy policy = RetryPolicy.builder()
    .maxNumberOfRetries(3)
    .maxDelayTimeMillis(20 * 1000)
    .enableAliyunThrottlingControl(true)
    .build();

request.setSysRetryPolicy(policy);
```

`enableAliyunThrottlingControl(true)` chỉ có hiệu lực theo **API-specific support** trong Quotas Info. Nếu API không hỗ trợ, cơ chế advanced hints có thể không áp dụng. Tài liệu cũng cảnh báo bật chế độ này cho API chưa hỗ trợ có thể tạo khác biệt khi **API bắt đầu hỗ trợ sau này**; cần changelog và regression test.

### 10.2. EqualJitter của classic và FullJitter của async là khác nhau

Classic RetryPolicy docs nêu **EqualJitter** exponential backoff, trong khi async Java SDK docs nêu **FullJitter**; đừng đổi tên nhưng giữ nguyên kỳ vọng delay distribution. Ví dụ cùng upper bound `d=2.000ms`:

```text
Classic EqualJitter: sleep ∈ [1000ms, 2000ms)
Async FullJitter:    sleep ∈ [0ms, 2000ms)
```

Các khoảng chỉ minh họa **thuật toán**; thực tế thêm cap, quota hints, clock granularity và SDK implementation. Một hệ thống migrate từ V1 sang async có thể phát hiện **retry requests sớm hơn** do full jitter; cần load test chứ không chỉ chuyển `maxRetries=3`.

### 10.3. Không trộn V1 và V2 client classes

| V1 classic | V2.0 sync | Async Java |
| --- | --- | --- |
| `com.aliyuncs.DefaultAcsClient` | `com.aliyun.ecs20140526.Client` | Generated `AsyncClient` |
| `RetryPolicy` classic | `RuntimeOptions` | `RetryPolicy` Darabonba Core |
| `maxNumberOfRetries` | `maxAttempts` | `numRetries` |
| EqualJitter + throttling controls | SDK-specific retry runtime | FullJitterBackoffStrategy |

Khi dự án có nhiều SDK dependencies, **fully-qualified class names** và dependency lock/BOM giúp tránh import nhầm `RetryPolicy`. Không copy code V1 vào V2 mà chỉ đổi tên client; lifecycle, errors, credentials và retry semantics khác.

## 11. Java tự cài đặt capped exponential backoff + full jitter

Trong nhiều dự án, **SDK built-in retry** là lựa chọn tốt nhất. Tuy nhiên cần hiểu thuật toán để test và để dùng trong một adapter có **policy riêng** (ví dụ retry read-only API với total budget và metrics). Nếu tự bọc retry, **tắt auto-retry của SDK** để tránh xếp chồng.

### 11.1. Thuật toán phải chịu được overflow

Đừng dùng `baseDelay * (1L << retryIndex)` với `retryIndex` lớn: bit shift trong Java dùng modulo width và multiplication có thể tràn `long`. Dùng **saturating multiplication** với cap:

```java
package example.retry;

public final class BackoffMath {
    private BackoffMath() {}

    // retryIndex = 0 cho lần retry đầu tiên.
    public static long cappedExponentialMs(
            long baseDelayMs, long maxDelayMs, int retryIndex) {
        if (baseDelayMs <= 0 || maxDelayMs <= 0 || retryIndex < 0) {
            throw new IllegalArgumentException("Invalid backoff policy");
        }
        long delay = Math.min(baseDelayMs, maxDelayMs);
        for (int i = 0; i < retryIndex && delay < maxDelayMs; i++) {
            delay = delay > maxDelayMs / 2 ? maxDelayMs : delay * 2;
        }
        return Math.min(delay, maxDelayMs);
    }
}
```

Đoạn này **chỉ làm toán** và không gọi cloud API. Với `baseDelayMs=100`, `maxDelayMs=10_000`, `retryIndex=0,1,2,3` lần lượt cho upper bound `100,200,400,800`. Khi delay vượt `maxDelayMs/2`, phép nhân bão hòa về cap mà không tràn.

### 11.2. Lấy jitter ngẫu nhiên

```java
package example.retry;

import java.util.random.RandomGenerator;

public final class Jitter {
    private Jitter() {}

    // Giới hạn maxDelayMs thực tế nên nhỏ (ví dụ 10_000/20_000).
    public static long fullJitterMs(long upperBoundMs, RandomGenerator random) {
        if (upperBoundMs < 0 || upperBoundMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid upper bound");
        }
        return random.nextLong(upperBoundMs + 1); // [0, upperBoundMs]
    }

    public static long equalJitterMs(long upperBoundMs, RandomGenerator random) {
        if (upperBoundMs < 0 || upperBoundMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid upper bound");
        }
        long floor = upperBoundMs / 2;
        return floor + random.nextLong(upperBoundMs - floor + 1);
    }
}
```

**RandomGenerator cho phân tán tải, không phải secret/cryptography.** Với production, seed ngẫu nhiên độc lập trên mỗi process; với unit tests dùng deterministic generator/fake sampler để assertions không flaky. Dòng code trên trả phân phối số nguyên **bao gồm upper bound**, trong khi công thức lý thuyết trước đó dùng `[0,d)`; khác biệt một millisecond không có ý nghĩa vận hành nhưng test phải nhất quán với implementation đã chọn.

### 11.3. Retry runner có max attempts và total wait budget

Đây là mẫu thuần Java 17, tách `Operation`, `RetryClassifier`, `Sleeper` để có thể kiểm thử. Nó **không tự đảm bảo operation bị cancel** khi blocking SDK call vượt deadline; caller phải đặt `RuntimeOptions` connect/read timeouts tương ứng.

```java
package example.retry;

import java.util.concurrent.TimeUnit;
import java.util.random.RandomGenerator;

public final class RetryRunner {
    @FunctionalInterface
    public interface Operation<T> {
        T execute() throws Exception;
    }

    @FunctionalInterface
    public interface RetryClassifier {
        boolean isRetryable(Exception failure);
    }

    @FunctionalInterface
    public interface Sleeper {
        void pause(long millis) throws InterruptedException;
    }

    public record Policy(
            int maxAttempts, // TOTAL attempts: includes the first call
            long baseDelayMs,
            long maxDelayMs,
            long totalBudgetMs) {
        public Policy {
            if (maxAttempts < 1 || baseDelayMs <= 0
                    || maxDelayMs < baseDelayMs
                    || totalBudgetMs <= 0) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    private final RandomGenerator random;
    private final Sleeper sleeper;

    public RetryRunner(RandomGenerator random, Sleeper sleeper) {
        this.random = java.util.Objects.requireNonNull(random);
        this.sleeper = java.util.Objects.requireNonNull(sleeper);
    }

    public <T> T call(Policy p, Operation<T> operation,
                      RetryClassifier classifier) throws Exception {
        long startedNanos = System.nanoTime();
        for (int attempt = 1; attempt <= p.maxAttempts(); attempt++) {
            if (elapsedMillis(startedNanos) >= p.totalBudgetMs()) {
                throw new java.util.concurrent.TimeoutException(
                        "Retry budget exhausted before next attempt");
            }
            try {
                return operation.execute();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception failure) {
                if (!classifier.isRetryable(failure)
                        || attempt == p.maxAttempts()) {
                    throw failure;
                }
                long remainMs =
                    p.totalBudgetMs() - elapsedMillis(startedNanos);
                long ceilingMs = BackoffMath.cappedExponentialMs(
                    p.baseDelayMs(), p.maxDelayMs(), attempt - 1);
                long jitterMs = Jitter.fullJitterMs(ceilingMs, random);

                if (remainMs <= 0 || jitterMs >= remainMs) {
                    throw failure; // No budget to safely wait and retry.
                }
                try {
                    sleeper.pause(jitterMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted; // Never swallow cancellation.
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static long elapsedMillis(long sinceNanos) {
        return TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - sinceNanos);
    }
}
```

Ví dụ dùng khi **SDK auto retry đã tắt** và operation chỉ là read-only:

```java
RetryRunner runner = new RetryRunner(
    java.util.random.RandomGenerator.getDefault(),
    millis -> Thread.sleep(millis));

RetryRunner.Policy policy = new RetryRunner.Policy(
    4,     // total attempts: initial + at most 3 retries
    200,   // base backoff milliseconds
    3000,  // cap each delay
    8000   // total budget, including calls and waits
);

RuntimeOptions runtime = new RuntimeOptions();
runtime.autoretry = false;       // Đừng để SDK retry thêm.
runtime.connectTimeout = 1000;
runtime.readTimeout = 1500;

DescribeInstancesResponse response = runner.call(
    policy,
    () -> ecs.describeInstancesWithOptions(request, runtime),
    failure -> isRetryableReadOnlyOpenApiFailure(failure)
);
```

`isRetryableReadOnlyOpenApiFailure` là **classifier ứng dụng phải triển khai**, không phải hàm có sẵn của Java SDK. Classifier cần hiểu `TeaException.getCode()` và network exceptions (định nghĩa cụ thể ở mục 12). Ví dụ giả định `ecs`/`request` là các biến đã tạo từ mục 8; không phải file Java compile độc lập nếu chỉ copy block này.

### 11.4. Hạn chế phải biết của runner minh họa

1. **TotalBudget** kiểm trước các attempts và sleeps, nhưng **không preempt** một SDK call đang blocking. Muốn **hard deadline** phải dùng timeout/cancellation ở HTTP transport/async API; không khởi một thread rồi tin `Future.cancel(true)` chắc chắn rollback một cloud mutation.
2. `jitterMs=0` là hợp lệ trong full jitter; có thể retry gần như lập tức. Nếu API trả server minimum wait, phải kết hợp **floor/hint** theo mục 7.
3. Chưa có **central retry budget**, metrics hoặc token bucket. Production nên thêm ở ngoài với hạn mức có ý nghĩa.
4. Test thực tế cần validate retry classification và chi tiết `RuntimeOptions` của generated SDK, không chỉ test toán.
5. Nếu `classifier` cũng ném lỗi, runner sẽ propagate; yêu cầu classifier **pure/total** và không gọi thêm cloud APIs.

## 12. Exception classifier cho Java SDK V2: đừng đoán kết quả từ message string

Theo [Java SDK V2.0 Exception Handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) cập nhật 06/2026:

- `TeaUnretryableException` thường xuất hiện sau network failures không còn retry được; có `getLastRequest()` phục vụ chẩn đoán.
- `TeaException` cho OpenAPI error, có `getCode()`, `getMessage()`, `getData()`; `RequestId` có thể nằm trong message/body.
- Không log toàn bộ `getLastRequest()` hay `getData()` khi chứa request parameters, credentials, payload nhạy cảm.

### 12.1. Pseudocode classifier có guard theo API operation

```java
// Đây là policy minh họa, KHÔNG phải classifier chuẩn của Alibaba Cloud.
boolean isRetryableReadOnlyOpenApiFailure(Exception failure) {
    if (failure instanceof com.aliyun.tea.TeaException tea) {
        String code = tea.getCode();
        if (code == null) return false;
        return java.util.Set.of(
            "Throttling", "Throttling.User", "Throttling.Api",
            "InternalError", "ServiceUnavailable"
        ).contains(code);
    }
    if (failure instanceof com.aliyun.tea.TeaUnretryableException) {
        // Cần xem root cause/operation deadline; mặc định KHÔNG
        // bọc retry thêm khi SDK trước đó đã cạn attempts.
        return false;
    }
    return failure instanceof java.io.IOException;
}
```

Tùy generated client, một `TeaException` có thể mang HTTP status trong data mà error code khác. Bộ mã trong snippet chỉ là **mẫu cho read-only API đã được duyệt**, không exhaustive; hãy xây `RetryDecision(product,action,code,status,transportCause,isIdempotent,remainingBudget)`. Với client tự wrap SDK, exception có thể được bọc trong `CompletionException/ExecutionException` (async); cần unwrap có giới hạn, giữ root cause và trace ID.

### 12.2. Quy tắc ưu tiên dừng

1. **Authorization/signature/input error:** STOP dù HTTP 5xx do proxy masking hoặc retry policy SDK generic.
2. **Deadline đã hết:** STOP; không sleep chỉ để làm đẹp retry count.
3. **Mutation không idempotent:** STOP hoặc reconcile, **không** tự động retry.
4. **Server yêu cầu chờ vượt budget:** STOP/schedule lại async.
5. **Throttling/temporary service issue của idempotent action:** RETRY với budget và delay.

### 12.3. Timeout là trạng thái bất định cho mutation

Một `ReadTimeoutException` nghĩa là client **không nhận phản hồi trong thời gian chờ**, không chứng minh server chưa xử lý. Với `CreateDisk`, `RunInstances`, `ModifyInstance` hay `CreateSnapshot`, lặp lại request không có token hoặc đã thay parameters có thể tạo action mới/phí mới. **Reconcile resource state** trước khi retry, và giữ cùng ClientToken nếu operation hỗ trợ.

## 13. Idempotency với ECS `ClientToken`: bảo vệ thao tác tạo/sửa tài nguyên

Theo tài liệu ECS **How to ensure idempotence** cập nhật **10/04/2026**, nhiều operation (chẳng hạn `RunInstances`, `CreateInstance`, `CreateDisk`, `CreateSnapshot`) hỗ trợ `ClientToken` để tránh tạo trùng khi client retry sau timeout/internal errors.

### 13.1. Quy tắc `ClientToken`

- `ClientToken` là **string case-sensitive**, tối đa **64 ASCII characters** theo tài liệu ECS.
- Cùng token + cùng logical request parameters → service tránh thực thi hai lần và trả kết quả tương ứng theo contract.
- Cùng token nhưng tham số khác → có thể nhận `IdempotentParameterMismatch`; đây là **lỗi cần sửa**, không phải lý do đổi token tự động.
- Sinh token **một lần cho một business operation**, lưu bền cùng request fingerprint, dùng lại trong mọi retries/restarts cho đến khi biết outcome.
- Thời hạn hiệu lực token/server dedup phải kiểm theo **API contract cụ thể**, không tuyên bố vĩnh viễn.
- `ClientToken` không thay `RequestId`: token là **business dedup key do caller cung cấp**, RequestId định danh **một API call** để chẩn đoán.

### 13.2. Không trộn `SignatureNonce` với `ClientToken`

Tài liệu ECS nhấn mạnh khi retry request được ký, `SignatureNonce`, `Timestamp`, `Signature` cần thay đổi cho từng attempt để tránh cơ chế chống replay của phần ký. Nhưng `ClientToken` **giữ nguyên** để cloud hiểu đây là cùng action. Thông thường dùng SDK để ký lại request, không tự reuse raw signed HTTP request/Authorization header ở lần retry.

```text
Logical operation: create-disk-job-1001
  ClientToken:       123e4567-e89b-12d3-a456-426655440000   [same]
  Parameters hash:   sha256(disk spec + region + zone + ...)  [same]
  API attempt #1:    RequestId A, SignatureNonce A
  API attempt #2:    RequestId B, SignatureNonce B
  Final resource:    same DiskId if supported + accepted
```

### 13.3. Khung ledger chống tạo tài nguyên trùng

```sql
-- MySQL example: tạo trên RDS lab, không chạy trên production.
CREATE TABLE cloud_operations (
  operation_id VARCHAR(80) PRIMARY KEY,
  service_name VARCHAR(40) NOT NULL,
  action_name VARCHAR(80) NOT NULL,
  region_id VARCHAR(40) NOT NULL,
  client_token VARCHAR(64) NOT NULL,
  request_sha256 CHAR(64) NOT NULL,
  status VARCHAR(24) NOT NULL,
  resource_id VARCHAR(80) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_service_action_token
    (service_name, action_name, client_token)
) ENGINE=InnoDB;
```

Trong một workflow/tác vụ, insert `PENDING` + stable token + hash **trước khi gọi OpenAPI**; nếu API timeout, chuyển `UNKNOWN`, query resource/operation theo metadata có sẵn, rồi retry **cùng token/cùng parameters** nếu API hỗ trợ và còn budget. Chỉ ghi `SUCCEEDED` khi nhận response hoặc xác minh authoritative resource, không chỉ vì SDK không ném exception từ một layer trung gian.

### 13.4. Không phải API nào cũng có ClientToken

Một `DeleteX` có thể idempotent theo nghĩa “resource đã không còn”, hoặc có API trả lỗi not-found sau lần xóa trước. Một `SendSms` hay `CreateOrder` tự xây lại có thể **không** hỗ trợ token cloud tương đương. Phải kiểm **API parameter list** trước khi cho auto retry; nếu không có server-side idempotency, dùng application ledger/outbox, query results hoặc manual review với side effect quan trọng.

### 13.5. Case study: tạo ECS sau timeout

1. Controller nhận yêu cầu tạo một ECS, tạo `operationId` và `ClientToken` stable, lưu spec hash trong DB.
2. Dispatcher gọi `RunInstances` với đúng token. Server có thể đã tạo instance nhưng response mất.
3. Dispatcher bị timeout, ghi `UNKNOWN`; **không cấp token mới**.
4. Query theo tài nguyên/operation metadata có quyền và reconciliation, hoặc gọi lại với cùng token/spec theo contract trong hiệu lực.
5. Chỉ cập nhật `SUCCEEDED` khi biết `InstanceId`; nếu không xác minh được, chuyển manual review.
6. Audit attempts, request IDs, cost của instance nếu có; đừng xóa bừa một ECS chưa biết nó thuộc request nào.

## 14. Total deadline, per-attempt timeouts và cancellation

Một retry policy an toàn không chỉ có `maxRetries=3`. Nếu một HTTP request tới Spring Boot chỉ có 2 giây trước khi API Gateway timeout, một SDK read timeout 10 giây cộng ba retries có thể tiếp tục làm việc **sau khi client đã bỏ đi**. Kết quả là app threads chờ lâu, tăng CPU/IO và khả năng tạo effect không ai theo dõi.

### 14.1. Hai kiểu thời gian khác nhau

| Thời gian | Bao phủ | Ví dụ |
| --- | --- | --- |
| **Connect timeout** | Thiết lập kết nối TCP/TLS theo client semantics | 1.000 ms |
| **Read/response timeout** | Chờ dữ liệu/response cho một attempt | 2.000 ms |
| **Backoff wait** | Sleep giữa các attempts | 0–800 ms, capped |
| **Total operation deadline** | Từ lúc bắt đầu cho đến thành công/thất bại của logical call | 5.000 ms |
| **Caller HTTP deadline** | Giới hạn từ Gateway/browser | 7.000 ms |
| **Async job TTL** | Job còn có giá trị kinh doanh hay không | 10 phút |
| **Idempotency retention** | Thời gian giữ token/ledger để suppress duplicates | Theo API/business policy |

Số liệu chỉ minh họa. **Không yêu cầu** caller deadline luôn lớn hơn tất cả các attempt timeout cộng lại; thay vào đó cấu hình để attempts mới **không vượt remaining budget**, và không bắt đầu action có rủi ro khi không đủ thời gian xử lý/reconcile.

### 14.2. Công thức ước lượng worst case

Nếu `maxRetries=3` (tức **1 initial + 3 retry attempts**), mỗi attempt có read timeout 2.000 ms và sleeps tối đa `200+400+800=1.400ms`:

```text
Upper estimate = 4 × 2.000 + 1.400 = 9.400ms
                + TCP/TLS/credential/proxy overhead
```

Đây là **upper-bound minh họa** trước cap/implementation; không thể nhét vào gateway deadline 5 giây. Với full jitter sleep kỳ vọng thấp hơn upper bound nhưng **không được** lập kế hoạch hard deadline dựa trên expected random delay.

### 14.3. Deadline propagation cho Spring Boot

```text
Request enters Orders at t0 with deadline t0+5s
 -> validate auth/parameters: 0.1s
 -> read DB: 0.2s
 -> remaining for OpenAPI: 4.7s
 -> attempt timeout <= remaining budget minus safety margin
 -> if insufficient: fail/accept async, not start a long retry chain
```

Trong ứng dụng có nhiều upstream/downstream hops, truyền **deadline absolute** hoặc `remainingMs` đã trừ margin. Nếu nhận HTTP `X-Deadline` từ client public, phải validate/clamp theo chính sách server; không cho caller tự cấp deadline hàng giờ.

### 14.4. Cancellation và `Thread.interrupt()`

Với synchronous Java, `Thread.sleep` ném `InterruptedException`. **Không nuốt exception**; restore interrupt flag và kết thúc task. Với `CompletableFuture.cancel(true)`, việc cancel future **không chứng minh HTTP socket call đã bị huỷ hoặc server-side resource chưa tạo**. Với mutation cloud, sau timeout/cancel cần **query/reconcile**, đặc biệt khi operation đã accepted.

### 14.5. Khi chuyển sang queue?

Nếu quota chỉ cho 10 requests/s, backlog đã có 100.000 jobs và caller deadline 1 giây, retry synchronous không phù hợp. Trả `202 Accepted` **sau khi lưu bền công việc** (RDS jobs/outbox hoặc broker acceptance theo contract), xếp hàng để worker gọi API theo rate limit, report operation state qua status endpoint. Dùng RocketMQ/SMQ/CloudFlow cho orchestration nếu cần, nhưng chúng có **retry/TTL/DLQ riêng** và phải không tạo double retry với SDK.

## 15. `Retry-After` parser Java với HTTP-date và delta-seconds

Đây là utility thuần Java 17 để ứng dụng đọc **HTTP Retry-After nếu có**. Không phải cấu hình SDK V2 `RuntimeOptions` và không có gì đảm bảo generated SDK expose raw response headers qua `TeaException`. Dùng khi client/HTTP adapter thực có header.

```java
package example.retry;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.ZonedDateTime;
import java.util.OptionalLong;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static OptionalLong parseMillis(
            String header, Instant now, long safeMaxMs) {
        if (header == null || header.isBlank() || safeMaxMs < 0) {
            return OptionalLong.empty();
        }
        String value = header.trim();
        long delayMs;
        try {
            // delta-seconds: only nonnegative ASCII digits.
            if (value.matches("[0-9]+")) {
                long seconds = Long.parseLong(value);
                delayMs = Math.multiplyExact(seconds, 1000L);
            } else {
                Instant when = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME
                ).toInstant();
                delayMs = Math.max(0L, Duration.between(now, when).toMillis());
            }
        } catch (NumberFormatException
                 | ArithmeticException
                 | DateTimeParseException invalid) {
            return OptionalLong.empty();
        }

        // Return empty if server asks to wait longer than this call permits.
        return delayMs > safeMaxMs
            ? OptionalLong.empty()
            : OptionalLong.of(delayMs);
    }
}
```

**Lưu ý API Java:** Trong Java, `NumberFormatException` là subclass của `IllegalArgumentException`, không phải subclass của `ArithmeticException`; các catch classes trong multi-catch trên **không kế thừa nhau**, hợp lệ. Nhưng nhiều client implementations có thể trả `Retry-After` dạng timestamp sai/không thể parse; khi đó dựa vào backoff policy hoặc **dừng vì server hint không hợp lệ** theo tiêu chuẩn an toàn của ứng dụng, không tự retry tức thì hàng loạt.

Đoạn code minh họa một biến `OptionalLong.empty()` cho cả **no header** và **header vượt safeMax**. Trong Production nên tách `Absent`, `Invalid`, `TooLong` để không nhầm “server yêu cầu đợi 2 phút nhưng budget 5s” với “server không yêu cầu gì” rồi retry quá sớm.

### 15.1. Khi header vượt budget: STOP

```text
429 Retry-After: 120 seconds
remaining logical deadline: 4 seconds

Correct: fail fast with retry scheduling / enqueue later.
Incorrect: sleep 4 seconds then retry dù server nói tối thiểu 120 seconds.
```

Với hệ thống automation, delay/schedule async để không giữ Java thread 120 giây; dùng Task Scheduler/queue với durable ledger có idempotency, không chỉ tạo `ScheduledExecutorService` trong một Pod dễ chết.

## 16. Spring Boot: quản lý retry policy tại service boundary

### 16.1. Cấu hình ứng dụng nên tách khỏi SDK internals

```yaml
# application.yml - ứng dụng tự định nghĩa, KHÔNG phải SDK property chuẩn.
app:
  aliyun-openapi:
    ecs-describe:
      max-total-attempts: 4       # initial + 3 retries
      base-backoff: 200ms
      max-backoff: 3s
      total-deadline: 8s
      connect-timeout: 1s
      read-timeout: 1500ms
      operation-type: READ_ONLY
    ecs-create:
      max-total-attempts: 1       # default: no blind retry
      requires-client-token: true
      requires-reconciliation: true
    shared-quota:
      max-qps: 20                 # example policy; from actual quota review
      max-inflight: 10
```

Đây là **schema ứng dụng tự xây**, không có `spring.aliyun-openapi.*` sẵn từ SDK. Dùng `@ConfigurationProperties` để bind, validate `max-total-attempts >= 1`, durations dương và per-action profile. **Không đặt một retry policy toàn app** cho cả `DescribeInstances` lẫn `RunInstances`.

### 16.2. Chọn SDK-owned hoặc application-owned retry

| Policy owner | Khi phù hợp | Phải làm |
| --- | --- | --- |
| **SDK V2 RuntimeOptions** | Read-only API, yêu cầu đơn giản, accept SDK retry defaults | `autoretry=true` + explicit max attempts/timeouts, đo actual attempts |
| **Async SDK RetryPolicy** | Java async client, cần full-jitter configurable, status/exception condition | `numRetries`, strategy, retryCondition, in-flight cap |
| **Classic V1 RetryPolicy** | Legacy application không thể migrate ngay | Bật policy rõ, kiểm EqualJitter/advanced throttle support |
| **Application wrapper** | Cần per-operation idempotency/deadline/classification/budget | **Tắt SDK retries**, logging, tests, cancellation và quota |
| **Resilience4j Retry/RateLimiter/CircuitBreaker** | Spring ecosystem đã chuẩn hóa resilience, metric integration | Không stack với SDK retry bừa, đặt thứ tự decorators chính xác |

Đừng dùng `@Retryable` trên controller **và** Resilience4j retry trên service **và** SDK retries cùng lúc mà không lập budget tổng. Một request có thể retry theo từng layer, nhân attempts theo tích các số lần.

### 16.3. Bean reuse, credential refresh và HTTP connection pool

SDK client/credential provider nên được tạo **một lần mỗi service** hoặc pool lifecycle phù hợp, không `new Client()` mỗi REST request. Credentials tool có **cache/automatic refresh** cho STS/RAM roles; tạo mới liên tục có thể tăng calls đến metadata/STS và thậm chí bị throttled. Nếu chạy trên ECS/ECI/ACK có RAM role/OIDC workload identity được hỗ trợ, dùng **temporary credentials** thay vì root AccessKey hardcoded.

Với HTTP connection pool, cần đo `maxIdleConns`, connect/read timeout và request concurrency. Tăng `maxRetries` khi pool đã exhausted có thể tăng số threads/calls chờ hơn; capacity guard nên đặt **trước khi vào SDK**.

### 16.4. Nếu có REST endpoint đồng bộ

Ví dụ `GET /admin/ecs-instances` trên Spring Boot:

1. Authenticated admin gửi request qua APIG/ALB.
2. Service dùng **read-only DescribeInstances**, có deadline và retry policy.
3. Nếu throttled và deadline gần hết, trả `429/503` theo application contract kèm `Retry-After` phù hợp (không giả `200 []`).
4. Nếu success, trả dữ liệu được lọc/masked theo RAM/user permissions.
5. Ghi `RequestId` và error code khi lỗi, **không** log raw instance metadata/credentials.

Nếu một thao tác tạo resource mất nhiều giây/phút, nên có **operation resource + 202**, durable ledger và reconcile thay vì giữ HTTP request cho đến khi SDK retry xong.

## 17. Client-side rate limit, concurrency và retry budget

### 17.1. Token bucket và semaphore giải quyết hai điều khác nhau

```text
Token bucket:      giới hạn số requests/s hoặc burst tokens theo quota.
Semaphore:         giới hạn số in-flight OpenAPI calls.
Retry budget:      giới hạn tỷ lệ/phần requests được phép là attempts do retry.
Exponential jitter: quyết định khi nào thử lại sau failure.
```

Chỉ có token bucket mà không semaphore có thể cho 10 RPS vào API mỗi request kéo dài 30 giây → khoảng 300 in-flight, cạn pool. Chỉ có semaphore mà không QPS limit có thể liên tục gửi hàng nghìn calls/s khi API trả 429 rất nhanh. **Phối hợp cả hai** nếu cần.

### 17.2. Local vs distributed rate limit trên ACK

Nếu quota API là **50 QPS cho RAM user** và có **5 ACK Pods**, mỗi Pod limiter 50 QPS cho tổng tiềm năng 250 QPS. Đây vẫn vượt quota. Chọn:

- **Central quota manager / Redis token bucket** với atomic updates/TTL/HA, hoặc shared queue dispatcher.
- **Static per-Pod split** có headroom nếu replicas cố định và traffic cân (không chính xác khi HPA thay).
- **Distributed coordination** hoặc single owner workload cho các API quản trị ít thông lượng.
- **Quota Center request increase** khi nhu cầu nền bền vượt limit.

**Không dùng mỗi jitter** để đảm bảo quota toàn cluster. Jitter làm giảm “đụng” tức thời; **average offered load** vẫn phải phù hợp server capacity.

### 17.3. Retry budget để tránh khuếch đại tải

Ví dụ policy ứng dụng cho phép tối đa **10 retry attempts trên 100 initial calls** trong một cửa sổ đo, có emergency reserve nhất định; đây là **gợi ý**, không phải SDK default. Khi dependency 503 hàng loạt, budget cạn → trả lỗi/queue lại, không tạo 100 × 3 calls làm service tiếp tục quá tải.

```text
Offered API requests = initial calls + retry calls

Initial rate: 40/s
Retry ratio: 10% of initial
Offered rate ≈ 44/s  < hypothetical quota 50/s
```

**Không đồng nghĩa 40 initial/s chắc chắn được nhận** nếu quota theo phút/burst hoặc có công việc khác cùng identity. Đo thực tế `Throttling.User`, in-flight và quota usage thay vì chỉ dựa một công thức.

### 17.4. Circuit breaker và retry nên phối hợp thế nào?

Một circuit breaker có thể ngăn calls khi upstream hoàn toàn lỗi; rate limiter bảo vệ quota; retry phục hồi lỗi transient. Với Spring Boot/Resilience4j, **thứ tự decorators** rất quan trọng: nếu rate limiter ngoài retry, một logical call có token nhưng ba retries bên trong có thể **không bị tính vào QPS budget**, khiến phát 3 lần số requests mong muốn. Nếu limiter nằm **quanh mỗi physical attempt**, mọi retry phải xin token mới. Hãy test thứ tự thực tế, không chỉ kiểm thấy annotations.

## 18. Observability: log `RequestId`, errorCode và từng attempt

### 18.1. Tại sao không chỉ đếm request success?

Một logical operation có thể thành công sau **4 HTTP attempts**, tốn latency và quota gấp nhiều lần. Dashboard chỉ ghi `businessSuccess=1` sẽ bỏ qua tình trạng API đã throttled ba lần. Cần tách **logical call** và **physical attempt**:

| Metric | Ý nghĩa |
| --- | --- |
| `openapi_logical_calls_total` | Số nghiệp vụ gọi API |
| `openapi_attempts_total` | Số lần HTTP/API request vật lý |
| `openapi_retries_total` | `attempts - initialCalls` |
| `openapi_retry_delay_ms` | Phân phối thời gian chờ |
| `openapi_throttled_total` | Số 429/`Throttling.*` |
| `openapi_retry_exhausted_total` | Hết budget/attempts |
| `openapi_attempt_latency_ms` | Latency mỗi attempt |
| `openapi_logical_latency_ms` | Tổng từ begin đến final result |
| `openapi_inflight` | Concurrent API attempts |
| `openapi_retry_budget_available` | Còn retry tokens không |
| `openapi_unknown_outcomes_total` | Mutation timeouts phải reconcile |
| `openapi_idempotency_conflict_total` | Token/spec mismatch |

Đây là **tên metric do ứng dụng minh họa**, không phải tên mặc định từ Alibaba Cloud SDK. Nếu dùng Micrometer/OpenTelemetry/ARMS, đặt labels có **cardinality thấp** như `product,action,region,result,errorClass,policyVersion`. Không đặt raw `RequestId`, `ClientToken`, instance ID hay user ID thành Prometheus label; chúng phù hợp **structured logs/traces** theo retention/policy.

### 18.2. Structured log mẫu (đã bỏ secrets)

```json
{
  "service": "cloud-inventory-admin",
  "operation": "DescribeInstances",
  "product": "ECS",
  "region": "cn-hangzhou",
  "logicalCallId": "call-lab-001",
  "attempt": 2,
  "maxTotalAttempts": 4,
  "errorCode": "Throttling.User",
  "httpStatus": 429,
  "requestId": "request-id-redacted-example",
  "retryable": true,
  "backoffMs": 410,
  "totalElapsedMs": 620,
  "policyVersion": "retry-v3"
}
```

Nếu SDK tự retry mà không expose per-attempt hooks, có thể chỉ đo logical duration/error cuối; **không tự bịa attempt count**. Dùng SDK diagnostics/interceptors/HTTP client instrumentation được hỗ trợ hoặc integration tests để đo. Giữ một `logicalCallId` riêng để liên kết nhiều `RequestId` (mỗi physical call có RequestId khác).

### 18.3. Dùng `RequestId` để chẩn đoán

Alibaba Cloud **OpenAPI Explorer/Troubleshoot** cho phép tra RequestId, error code, quota và permission diagnostics. Tài liệu cập nhật **28/08/2026** nêu RequestId thường xuất hiện trong response/error body; có thể dùng ActionTrail để tra các thao tác control plane khi phù hợp. **Không** paste raw API requests có AK/STS/token vào public ticket. Với 403, xem `AuthAction`/RAM policy thay vì tăng retries.

### 18.4. Alerts cần kết hợp tỷ lệ và tuyệt đối

- 429 ratio > mức baseline trong 5 phút → xem quota/pacing/traffic spikes.
- Retry amplification (attempts/logical calls) tăng dù success vẫn cao → hidden latency/cost.
- p95/p99 logical latency tăng, deadline exceeded → điều chỉnh budgets và reduce concurrency.
- Error `IdempotentParameterMismatch` xuất hiện → **cảnh báo tính đúng đắn**, không tự retry.
- Missing `RequestId` hoặc request lỗi nhiều Region đồng thời → network/client-signing issue.
- Unknown-outcome ledger tồn đọng quá SLA → operator reconciliation, không tạo resource mới bừa.

Các ngưỡng **minh họa**, phải hiệu chỉnh từ SLO, quotas và product-criticality; một 429 khi có hàng triệu reads có thể bình thường nếu được xử lý, nhưng một duplicate resource creation có thể là sự cố cần escalation ngay.

## 19. Bảo mật và độ tin cậy trong môi trường Alibaba Cloud ACK/ECS

### 19.1. Credentials, RAM và idempotency là ba lớp khác nhau

| Lớp | Bảo vệ gì? | Ví dụ |
| --- | --- | --- |
| **Authentication** | Caller là ai? | STS temporary credentials/role, signed HTTPS |
| **Authorization** | Được phép gọi action/resource nào? | RAM policy read-only ECS `DescribeInstances` |
| **Idempotency** | Gọi lại cùng action có tạo effect thêm không? | ECS `ClientToken` và stable request fingerprint |

Một role có quyền `ecs:RunInstances` nhưng thiếu ClientToken vẫn có thể tạo trùng khi retry. Một ClientToken đúng cũng **không cấp quyền** tạo ECS nếu RAM chặn. Một RequestId hợp lệ **không thay** business idempotency key.

### 19.2. Chọn cơ chế credentials an toàn

- **ECS/ECI:** ưu tiên instance RAM role/STS và credentials tool auto-refresh.
- **ACK:** dùng workload identity/RAM role mapping hoặc cơ chế STS được tài khoản, ACK edition và security policy hỗ trợ; tránh lưu root AK trong Kubernetes manifest.
- **Local developer:** default credential chain với RAM user least privilege hoặc STS, không commit secrets.
- **CI/CD:** secret manager/temporary role/oidc federation được phê duyệt, không in tokens vào logs.
- **V2 Java:** `com.aliyun.credentials.Client` default chain dùng với `com.aliyun.teaopenapi.models.Config.setCredential(credentialClient)`.

**Không** bật `ignoreSSL=true` để “sửa” retry TLS errors trong Production. Nếu TLS/certificate sai, cần xử lý endpoint, trust store, CA/proxy và DNS thực. Thử retry khi TLS handshake không thể hợp lệ chỉ làm mất thời gian và có nguy cơ lộ dữ liệu qua proxy cấu hình sai.

### 19.3. Endpoint và Region

OpenAPI endpoint phải đúng product/Region và network type. Khi chạy trong ACK/ECS cùng VPC, chọn **VPC/private endpoint khi được sản phẩm hỗ trợ** để giảm exposure và đôi khi egress latency. Đặt `Config.regionId` và `endpoint` rõ; đừng retry `InvalidRegionId` hoặc host resolution lỗi do cấu hình sai bằng cách đổi ngẫu nhiên endpoint qua các Regions.

### 19.4. Credential refresh cũng có thể bị throttled

Nếu mỗi request Spring Boot tạo một `credentials-java Client` mới, STS/metadata refresh có thể bị gọi thường xuyên, tăng latency và quota pressure. Theo tài liệu credentials Java 06/2026, nên **reuse singleton** để tận dụng cache/automatic refresh. Kiểm ECS/ECI metadata access (IMDSv2 khi hỗ trợ), network policies và role binding. Không cache một STS token tĩnh đến quá expiration rồi retry `ExpiredToken` vô hạn.

### 19.5. Log an toàn

Chỉ log `product,action,region,errorCode,RequestId,attempt,policyVersion`, cùng identifiers đã mask. Không log AccessKey Secret, SecurityToken, Signed Authorization header, `LastRequest` nguyên bản hoặc OSS signed URL chứa query signature. Khi cần support, cung cấp RequestId và thời điểm UTC thay vì dump toàn bộ request credentials.

## 20. Performance và FinOps: retry làm tăng cả latency lẫn hóa đơn

### 20.1. Retry amplification

Giả sử có `10.000` logical API calls mỗi phút, `10%` gặp lỗi transient, và mỗi call lỗi cần trung bình `2` retries để thành công:

```text
Initial calls:       10,000 / minute
Additional attempts: 10,000 × 10% × 2 = 2,000 / minute
Physical calls:      12,000 / minute
Amplification:       12,000 / 10,000 = 1.20x
```

Nếu có 3 retry layers độc lập, **worst-case amplification** có thể là tích các attempts của mỗi layer. Ngược lại full jitter **không thay số attempts** nếu vẫn cùng policy; nó chỉ làm phân phối thời gian đều hơn và có thể cải thiện success rate, giảm retry cycles.

### 20.2. Latency trade-off

| Policy | Success probability sau transient | Latency p95/p99 | Rủi ro |
| --- | --- | --- | --- |
| Không retry | Thấp hơn khi lỗi ngắn | Thấp và dễ dự đoán | User thấy lỗi tạm thời |
| Immediate retry | Có thể phục hồi chút ít | Có thể thấp lúc ít lỗi | Retry storm, synchronized herd |
| Fixed delay | Dễ hiểu | Predictable per attempt | Clients vẫn lockstep |
| Exponential no jitter | Chờ tăng dần | Có thể cao nhưng vẫn burst | Thundering herd |
| Full jitter capped | Phân tán tốt ở quy mô lớn | Random, cần SLO budget | Có delay rất ngắn |
| Equal jitter capped | Ít retry quá sớm | Có minimum wait | Có thể chậm hơn full jitter khi server đã khỏe |
| Throttle-aware/server hints | Tôn trọng quota cycle khi hỗ trợ | Có thể đợi lâu hơn | SDK/API support và staleness |

Không tuyên bố policy nào “luôn tốt nhất”. Với user-facing HTTP deadline 2 giây, có thể chỉ cho **1 retry nhỏ**; với background reconcile chạy 15 phút, có thể retry nhiều hơn và dùng durable scheduling.

### 20.3. Các hạng mục chi phí

| Tài nguyên | Tại sao retry ảnh hưởng? | Giảm chi phí thế nào |
| --- | --- | --- |
| OpenAPI control-plane calls | Một logical action tạo nhiều calls/throttled requests | Coalesce, cache, batch, token bucket |
| ECS/ACK Java compute | Threads/futures tồn tại lâu và CPU cho TLS/signing | Bounded concurrency, pooled HTTP clients |
| STS/credentials | Recreating credential clients tăng refresh requests | Singleton provider, auto refresh |
| RDS/PolarDB | Retries có thể nhân updates/queries, locks | Idempotent ledger, query optimization |
| OSS | Retries GET/PUT/LIST có thể tăng API requests/traffic | Checksum, conditional operations, backoff |
| SLS/ARMS/CloudMonitor | Per-attempt logs/metrics bắn nhiều | Labels low-cardinality, sampling và redaction |
| Network/egress | Dữ liệu tải nhiều lần, nhất là cross-Region | Correct Region/VPC endpoint, avoid replaying large bodies |
| Resource creation | Timeout+retry không token có thể tạo trùng ECS/disks | ClientToken và reconciliation |
| Operator incident | Debug retry storms, quota/lỗi permissions | Runbook + RequestId + budget alerts |

**Giá** OpenAPI/compute/storage khác nhau theo service, Region và billing; không dùng một mức USD chung. Dùng Billing/Cost Management + Pricing Calculator và **actual usage metrics** để ước lượng; failure retry có thể không bill ở cùng cách với successful action. Nhưng **ECS instance tạo trùng vẫn có thể phát sinh phí compute/storage** dù request thứ hai chỉ là “retry” theo quan điểm caller.

### 20.4. Gợi ý policy theo nhóm API

| Use case | Max retries khởi điểm (minh họa) | Base/cap | Deadline/guard |
| --- | --- | --- | --- |
| Read-only `DescribeInstances` từ dashboard | 1–2 | 100–200ms / 1s | UI deadline 2–5s, cache/limit |
| Cron inventory của cloud resources | 2–3 | 200ms / 5s | Job budget 30s, central QPS |
| Batch CloudMonitor metrics | 2–3 | 500ms / 10s | Queue/circuit, check 50 QPS example API quota |
| ECS `RunInstances` | **0 auto blind retries** đến khi token/reconcile design có | Theo API-specific policy | ClientToken stable, operation ledger |
| OSS multipart upload | Retry part có checksum/idempotency theo API | SDK OSS policy, kiểm multipart state | Avoid duplicate object versions/data loss |
| Admin mutation không có ClientToken | **0** mặc định | N/A | Manual review/reconciliation |

Giá trị ở bảng **không phải defaults SDK** và **không phải khuyến nghị áp ngay** vào production. Chốt thực tế từ endpoint quota, error rate, transaction semantics, failure cost và SLO.

## 21. Troubleshooting: API vẫn 429 sau khi bật jitter hoặc tạo trùng ECS

### 21.1. Cây chẩn đoán

```mermaid
flowchart TD
    S["OpenAPI call failed"] --> E{"Error Code / HTTP status?"}
    E -->|"Throttling / 429"| Q["Inspect Quota Center, per-action QPS, attempts"]
    E -->|"5xx/timeout"| I{"Read-only or mutation?"}
    E -->|"400/401/403"| C["Fix params/credential/RAM; no retry storm"]
    Q --> R{"Offered load > quota?"}
    R -->|Yes| L["Token bucket, reduce concurrency, batch, quota request"]
    R -->|No| H["Inspect client burst, Retry-After/server quota hints"]
    I -->|Read-only| B["Bounded retry + jitter + deadline"]
    I -->|Mutation| T{"ClientToken/reconcile supported?"}
    T -->|Yes| TOKEN["Retry same token/spec after state check"]
    T -->|No| MAN["Manual/business status reconciliation"]
    H --> B
    B --> OBS["RequestId, trace attempts and p99"]
    TOKEN --> OBS
```

### 21.2. Bảng sự cố

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| 429 liên tục dù full jitter | Offered QPS vượt quota kéo dài | Rate limiter/distributed token bucket, batch/cache, quota request |
| 429 vào đúng mỗi phút | Fixed-window quota rollover, đồng bộ cron | Spread schedules, jitter initial schedule, check API rate window |
| `Throttling.User` dù service dùng ít | Shared RAM principal bởi nhiều Pods/products | Tổng hợp calls theo identity/Region/API |
| V2 retry không có tác dụng | `RuntimeOptions.autoretry` mặc định false | Bật rõ và kiểm actual error category |
| Async SDK retry nhiều hơn dự kiến | `numRetries` + app wrapper + queue redelivery | Chỉ định retry owner và budget |
| Java V1 advanced mode không giảm throttle | API không hỗ trợ quota hints hoặc chưa enable | Kiểm Quotas Info và flag `enableAliyunThrottlingControl` |
| `maxAttempts=3` bị hiểu là 3 total attempts | Nhầm với `numRetries` | Đọc đúng SDK docs, đo HTTP attempt count |
| `TeaUnretryableException` sau 3 retries | Network lỗi hoặc SDK attempts exhausted | Kiểm getLastRequest với redaction, DNS/TLS/VPC |
| HTTP 503 nhưng app cứ retry 5 phút | Không có total deadline/operation TTL | Cap attempt/read time, deadline và retry count |
| `Forbidden.RAM` bị retry | Classifier quá rộng | Stop, bổ sung quyền hẹp theo diagnostic |
| DNS/TLS sai endpoint | Region/CA/proxy config lỗi | Fix Config/network, không tắt TLS |
| HTTP 200 nhưng tạo hai ECS | Mutation retry không ClientToken | Lưu stable token + same payload + reconcile |
| `IdempotentParameterMismatch` | Token reuse với params khác | Stop, xem request hash/operation ledger |
| Retry bị treo khi thread bị interrupt | Bắt `InterruptedException` nhưng nuốt | Restore interrupt, propagate/cancel |
| Tăng retries làm p99 tệ hơn | Sleep + repeated read timeouts | Giảm retries, điều chỉnh deadline/async pipeline |
| Metrics chỉ có logical success | SDK retries bị ẩn dưới client | Add attempt diagnostics where supported, ratio metrics |
| AK/STS leak trong logs | Log raw TeaException data/last request | Redact, revoke/rotate và audit |

### 21.3. Runbook: `Throttling.User` trong inventory job

1. Ghi **UTC timestamp, Region, Product, API action, account/RAM principal, error Code, RequestId**.
2. Tra **Quota Center → API Rate Limits**, xem cửa sổ quota và usage, đừng dùng hạn mức của API khác.
3. Đo **physical attempts per second**, gồm retries từ SDK/app/queue, so với **initial logical calls**.
4. Nếu tải vượt quota, giảm workers/cron concurrency và bật central token bucket; không tăng `maxRetries` để “cố vượt”.
5. Đối chiếu `Retry-After`/server-side hints nếu API có hỗ trợ, bảo đảm client chờ đủ và jitter.
6. Nếu nhu cầu bền vượt quota, review batch/caching và **request quota increase** theo product API.
7. Khi QPS đã dưới budget, canary policy mới, quan sát 429 ratio, p95/p99, total retries, operation completion.
8. Ghi incident root cause, chính sách mới, đánh giá cost/SLO và alerts.

### 21.4. Runbook: unknown outcome khi `RunInstances`

1. Tạm dừng retry không kiểm soát; giữ `operationId`, `ClientToken`, spec hash, Region, đã biết RequestIds và timestamps.
2. Xác nhận request cũ có tạo ECS/InstanceId không qua **API/resource state/operation ledger** theo quyền được duyệt.
3. Nếu cần retry, kiểm `RunInstances` hỗ trợ ClientToken, giữ **cùng token và parameters**, SDK sẽ ký request mới.
4. Nếu `IdempotentParameterMismatch`, dừng, tìm code path thay parameters. **Không đổi token** để cho request chạy bằng mọi giá.
5. Nếu kết quả vẫn mơ hồ, chuyển `MANUAL_REVIEW`; không cho worker khác tạo instance thứ hai.
6. Đối soát hóa đơn/ECS inventory, resource ownership/tags; cleanup chỉ theo approval và không xóa nhầm resource của người khác.

### 21.5. Runbook: Retry-After dài hơn deadline

1. Kiểm header có thật, parse đúng `delta-seconds` hoặc HTTP-date.
2. Nếu server yêu cầu 120s mà HTTP caller deadline còn 4s, dừng synchronous attempt.
3. Với công việc có thể làm sau, persist job status `THROTTLED_WAITING` và schedule lại **không sớm hơn server minimum**.
4. Giữ idempotency key, cap total re-drive window, alert khi job age gần TTL.
5. Không giữ Java thread ngủ 2 phút dưới một API gateway timeout 5s.

## 22. Kiểm thử đơn vị: chứng minh jitter/budget bằng deterministic tests

### 22.1. Unit tests không gọi Alibaba Cloud

Với **JUnit 5** và các classes `BackoffMath`, `Jitter`, `RetryRunner` ở mục 11, cần kiểm:

- Capped backoff tăng upper bound `100→200→400→cap`.
- Không overflow khi `retryIndex` rất lớn.
- Full jitter nằm trong `[0,upper]`; EqualJitter không nhỏ hơn `upper/2`.
- Lỗi retryable thất bại 2 lần, lần 3 thành công → exactly 3 calls, 2 waits.
- Nonretryable `InvalidParameter` → exactly 1 call, 0 waits.
- `maxAttempts=1` → không có retry.
- `InterruptedException` trong sleeper → propagate và giữ interrupt flag.
- Hết deadline → không bắt đầu attempt mới.

### 22.2. JUnit snippets

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.*;
import org.junit.jupiter.api.Test;

class RetryRunnerTest {
    @Test
    void cappedBackoffSaturatesWithoutOverflow() {
        assertEquals(100, BackoffMath.cappedExponentialMs(100, 800, 0));
        assertEquals(200, BackoffMath.cappedExponentialMs(100, 800, 1));
        assertEquals(400, BackoffMath.cappedExponentialMs(100, 800, 2));
        assertEquals(800, BackoffMath.cappedExponentialMs(100, 800, 3));
        assertEquals(800, BackoffMath.cappedExponentialMs(100, 800, 1000));
    }

    @Test
    void succeedsAfterTwoTransientFailures() throws Exception {
        AtomicInteger calls = new AtomicInteger();
        List<Long> sleeps = new ArrayList<>();
        RetryRunner runner = new RetryRunner(
            java.util.random.RandomGenerator.getDefault(),
            sleeps::add);

        String result = runner.call(
            new RetryRunner.Policy(4, 100, 1000, 10_000),
            () -> {
                if (calls.incrementAndGet() <= 2) {
                    throw new java.io.IOException("temporary failure");
                }
                return "OK";
            },
            e -> e instanceof java.io.IOException
        );

        assertEquals("OK", result);
        assertEquals(3, calls.get());
        assertEquals(2, sleeps.size());
        assertTrue(sleeps.get(0) >= 0 && sleeps.get(0) <= 100);
        assertTrue(sleeps.get(1) >= 0 && sleeps.get(1) <= 200);
    }

    @Test
    void nonRetryableStopsImmediately() {
        AtomicInteger calls = new AtomicInteger();
        RetryRunner runner = new RetryRunner(
            java.util.random.RandomGenerator.getDefault(),
            millis -> fail("should not sleep"));

        assertThrows(IllegalArgumentException.class, () -> runner.call(
            new RetryRunner.Policy(4, 100, 500, 10_000),
            () -> {
                calls.incrementAndGet();
                throw new IllegalArgumentException("InvalidParameter");
            },
            e -> e instanceof java.io.IOException
        ));
        assertEquals(1, calls.get());
    }
}
```

**Ghi chú Java/JUnit:** Các classes `BackoffMath`, `Jitter`, `RetryRunner` phải đặt cùng package hoặc import đúng; cần JUnit Jupiter dependency và Maven Surefire phù hợp. Test trên chưa kiểm thử SDK real HTTP status mapping; đó là mục tiêu **integration tests với mock server**. Với `AtomicInteger` trong lambda và `List<Long>` local, không có shared concurrent writes trong test tuần tự.

### 22.3. Test `Retry-After` parser

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    @Test
    void parsesDeltaSeconds() {
        assertEquals(3000L,
            RetryAfterParser.parseMillis("3", Instant.EPOCH, 10000)
                .orElseThrow());
    }

    @Test
    void refusesExcessiveServerWait() {
        assertTrue(RetryAfterParser.parseMillis("120", Instant.EPOCH, 5000)
            .isEmpty());
    }

    @Test
    void parsesHttpDateInUtc() {
        assertEquals(5000L, RetryAfterParser.parseMillis(
            "Thu, 01 Jan 1970 00:00:05 GMT", Instant.EPOCH, 10000
        ).orElseThrow());
    }
}
```

Đây là **unit tests pure**, không dùng System clock nên deterministic. Ở thời điểm production, không đưa Date/Retry-After trực tiếp làm user-facing timestamp nếu client clock skew; áp max wait, policy và audit.

## 23. Bài thực hành: SDK retry với mock 429, 503 và timeout

### 23.1. Mục tiêu và môi trường

Mục tiêu lab là **chứng minh** một logical OpenAPI call có thể retry thành công đúng lúc, không nhân attempts vô hạn, không tạo duplicate cloud resources và không vượt deadline. Ưu tiên **mock HTTP server** (WireMock/MockWebServer hoặc custom local handler) cho lỗi 429/503; chỉ dùng **ECS DescribeInstances read-only** để kiểm credential/endpoint thực nếu được cấp quyền.

```text
Language:             Java 17+ / Spring Boot (optional)
SDK main path:        Alibaba Cloud Java SDK V2.0
Additional comparison: Java asynchronous SDK, classic V1.0 (optional)
Mock API server:      localhost/private network; no public target
Testing:              JUnit 5 + mock server + metrics recorder
Live optional call:   ECS DescribeInstances, read-only, approved Region
Permissions:          ECS describe/read-only RAM policy (lab only)
Credentials:          default credential chain / STS / IAM RAM role
Resource creation:    NONE by default
Safety:               capped concurrency, <= few requests/sec in live test
Business mutation:    test only with in-memory fake resource service
```

**Không chạy `RunInstances`, `CreateDisk`, `DeleteInstance` thật** để mô phỏng unknown outcome nếu không có explicit approval/budget và resource cleanup plan; dùng fake server/state ledger để test idempotency. Lab này chỉ hướng dẫn, **chưa được thực thi** trong quy trình tạo bài viết.

### 23.2. Bước A — Đọc đúng Java SDK line và policy

1. Đọc Maven dependencies, xác định dự án là `com.aliyun.ecs20140526.Client` (V2 sync), `AsyncClient` hay `com.aliyuncs.DefaultAcsClient` (V1 classic).
2. Liệt kê parameter config retry của dòng đó: `RuntimeOptions.maxAttempts`, `numRetries` hoặc `maxNumberOfRetries`.
3. Ghi rõ **default retry enabled/disabled** từ tài liệu ứng với exact version.
4. Ghi **base delay/cap và jitter variant** nếu SDK expose. Không tuyên bố V2 full jitter khi tài liệu không nói.
5. Kiểm xem có app-level retries ở Spring Retry/Resilience4j, controller, queue handler hoặc workflow không.
6. Vẽ sơ đồ **retry owner**: physical attempt ở SDK hay app wrapper và total budget.

### 23.3. Bước B — FullJitter/EqualJitter bằng JUnit

Chạy JUnit tests ở mục 22 sau khi đã bố trí files/classes và dependency phù hợp. Thêm test distribution:

```java
// Pseudocode JUnit: 10_000 samples on a 1000ms upper bound.
long upper = 1000L;
long sum = 0L;
for (int i = 0; i < 10_000; i++) {
    long delay = Jitter.fullJitterMs(upper, random);
    assertTrue(delay >= 0 && delay <= upper);
    sum += delay;
}
double empiricalMean = sum / 10_000.0;
// Expect roughly 500ms, with reasonable statistical tolerance.
```

Đây là **statistical test** có random variance; tốt nhất dùng seeded random trong CI và assert tolerance rộng thay vì exact mean. Sử dụng `Jitter.equalJitterMs` để thấy mean gần **750ms** và không có delay dưới 500ms; so sánh distribution, không chỉ một sample.

### 23.4. Bước C — Mock 503 rồi thành công

Cấu hình mock HTTP endpoint lần lượt trả:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"Code":"ServiceUnavailable","Message":"temporary"}
```

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"Code":"ServiceUnavailable","Message":"temporary"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":true,"requestId":"lab-request-003"}
```

Với `maxTotalAttempts=4`, classifier coi 503 retryable và elapsed deadline còn đủ, **kỳ vọng 3 attempts**, 2 backoff waits, logical result `success=true`. Nếu app wrapper đang chạy với SDK auto retry tắt, mock nhận chính xác ba HTTP requests. Nếu bật cả hai policies, attempt count có thể tăng bất ngờ và test phải **FAIL** theo contract.

### 23.5. Bước D — Mock 429 có `Retry-After`

1. Mock trả `429`, `Code=Throttling.User`, `Retry-After: 2`, sau đó trả 200.
2. Application policy parse header, đảm bảo **không gửi attempt thứ hai trước 2 giây**, cộng thêm nonnegative jitter nếu nhiều clients.
3. Lặp với `Retry-After: 120` và **total deadline 5 giây**: dừng synchronous retry, chọn async/schedule nếu business cho phép.
4. Lặp khi header malformed: log warning, dùng backoff safety policy; không tự retry không giới hạn.
5. Lặp với HTTP-date GMT: date parsing đúng UTC, clamp negative; đo server/client clock skew.

**Không khẳng định Alibaba Cloud V2 SDK tự parse header**; mock này test **application wrapper** có raw HTTP response hoặc client interceptor, không phải tính năng sẵn của `RuntimeOptions`.

### 23.6. Bước E — 400/401/403 không retry

Mock lần lượt `InvalidParameter`, `InvalidAccessKeyId`, `Forbidden.RAM`. Kỳ vọng:

| Lỗi | HTTP attempts | Kết quả |
| --- | ---: | --- |
| `InvalidParameter` | 1 | Fail fast; yêu cầu sửa input |
| `InvalidAccessKeyId` | 1 | Stop; sửa/rotate credentials |
| `Forbidden.RAM` | 1 | Stop; xem policy/RequestId |
| `IdempotentParameterMismatch` | 1 | Stop; kiểm request hash/token |

**Không** thêm retry chỉ để giảm tỷ lệ failure trên dashboard; retry đúng 0 lần cho lỗi permanent là hành vi mong muốn.

### 23.7. Bước F — Lỗi timeout tạo trạng thái UNKNOWN

Mock service có state `instances`:

1. Nhận logical `CreateMockResource(ClientToken=A, specHash=X)`.
2. Lưu một resource ID duy nhất theo `(ClientToken,specHash)`, nhưng **cố tình delay/làm mất HTTP response**.
3. Caller timeout, ghi operation state `UNKNOWN`.
4. Retry với **cùng `ClientToken=A` và `specHash=X`** → mock trả lại **cùng resource ID**, count resource = 1.
5. Retry với `ClientToken=A` nhưng `specHash=Y` → `IdempotentParameterMismatch`, không tạo resource thứ hai.
6. Chạy phiên bản **không dùng ClientToken** trên mock và chứng minh nguy cơ duplicate; tuyệt đối không thử bằng `RunInstances` thật.

Đây là mô phỏng *contract* của ECS idempotency, không phải kiểm chứng API cloud thật từ code sản phẩm. Thời gian token retention/operation status thực phải tra API reference.

### 23.8. Bước G — Hết deadline hoặc bị interrupt

1. Cấu hình `totalBudgetMs=1000`, attempt timeout 800ms và mock luôn trả timeout; kiểm **không bắt đầu thêm attempt khi hết budget**.
2. Dùng fake `Sleeper` ném `InterruptedException`, assert runner propagate và thread interrupt flag được restore.
3. Với async path, cancel future/task, xác nhận application **không đánh dấu operation đã rollback** chỉ vì future canceled.
4. Với mutation fake, yêu cầu query resource state sau timeout trước khi retry/compensate.
5. Kiểm zero-delay full jitter có thể xuất hiện, không gây busy-loop vì **maxAttempts** vẫn giới hạn.

### 23.9. Bước H — Cơn bão 1.000 clients (simulation, không gọi cloud)

Tạo mô phỏng trong memory:

```text
clients:                  1000
all first attempts fail:  HTTP 429 at t=0
retry count:              3
base delay:               100ms
cap:                      1600ms
strategies compared:      none, fixed 100ms, exponential, full jitter, equal jitter
metrics:                  attempts/100ms time bucket, max burst, p50/p95 recovery
```

**Kỳ vọng:** no jitter/fixed delay có những buckets cực cao; full/equal jitter phân tán attempts, dù vẫn có random variance. Thử thêm token bucket **50 QPS total** để chứng minh chỉ jitter **không** ngăn average load vượt quota. Không gửi 1.000 calls đến OpenAPI endpoint thật.

### 23.10. Bước I — ECS read-only live call (tuỳ quyền)

Chỉ khi có lab credentials và Region:

1. Chọn tài khoản IAM/RAM read-only; không dùng root AK.
2. Build/run `EcsReadOnlyRetryExample` với `LAB_REGION` hợp lệ, HTTPS endpoint được SDK resolve.
3. Gọi `DescribeInstances` **1–3 lần** theo quota; không cố tình tạo 429 từ môi trường thật.
4. Ghi `RequestId` của success/failure, latency và region; bảo vệ instance metadata khỏi logs.
5. Thử sai `Region` trong **mock unit test** thay vì gây hàng loạt lỗi thật; xác nhận classifier nonretryable.
6. Dọn credential state/secrets khỏi môi trường tạm; **không có tài nguyên cloud cần xóa** nếu chỉ read-only.

### 23.11. Báo cáo lab cần nộp

```text
Alibaba Cloud SDK line / artifact version / Java version:
Operation name, Region, endpoint type, credential mode:
Retry owner: SDK / app wrapper / async / queue:
maxRetries vs maxTotalAttempts semantics:
baseDelay / cap / jitter variant / Retry-After handling:
connect/read timeout / total deadline / client SLA:
Mock scenarios (429, 503, 400, 403, timeout):
Observed logical calls / HTTP physical attempts / delays:
Throttling ratio / retry success rate / p95-p99 latency:
Idempotency token and request fingerprint (redacted):
Mock resource count after ambiguous outcome and retries:
Interrupted/scheduled-retry cancellation outcomes:
1000-client simulation bucket histogram / peak load:
Read-only ECS result if executed (RequestId masked):
RAM/VPC/TLS/security verification and cost/cleanup:
Unresolved failures / prevention actions:
```

**Kết quả phải là những gì đã chạy thật**. Nếu chưa có SDK dependencies hoặc tài khoản lab, trình bày **expected outcomes / not executed**, không báo PASS giả.

## 24. Ma trận nghiệm thu và lỗi kiến trúc cần tránh

### 24.1. Ma trận 45 tình huống

| Mã | Kiểm thử/thiết kế | Điều kiện PASS |
| --- | --- | --- |
| T01 | SDK line | Phân biệt V2 sync, async Java và classic V1 |
| T02 | V2 retry defaults | Biết `autoretry` mặc định tắt và cấu hình `RuntimeOptions` |
| T03 | V2 attempts | Không nhầm `maxAttempts` với `numRetries` |
| T04 | Async policy | Dùng `ClientOverrideConfiguration` và `RetryPolicy` đúng line |
| T05 | Async FullJitter | Base 100ms/cap 20s theo tài liệu; override được |
| T06 | Classic V1 EqualJitter | Không gọi EqualJitter là FullJitter |
| T07 | Classic throttling advanced | Chỉ dựa hint khi API/edition hỗ trợ, có bật flag |
| T08 | Retry owner | Có một chính sách xác định, không stack vô tình |
| T09 | No-jitter burst | Mô phỏng chứng minh đồng bộ timestamps |
| T10 | Exponential cap | Delay dừng tại max cap, không overflow |
| T11 | Full jitter bounds | Trong `[0,cap]` và phân phối rộng |
| T12 | Equal jitter bounds | Có floor gần nửa upper bound |
| T13 | Decorrelated jitter | Hiểu previous sleep và cap/state |
| T14 | HTTP 429 | Backoff có jitter, không retry ngay |
| T15 | `Throttling.User` | Kiểm quota theo API identity/Region |
| T16 | HTTP `Retry-After: 2` | Không retry trước 2s khi header hợp lệ |
| T17 | HTTP-date Retry-After | Parse UTC, xử lý clock skew/negative |
| T18 | Retry-After vượt deadline | Stop/schedule async, không retry sớm |
| T19 | HTTP 503 → 503 → 200 | Đúng 3 physical attempts và 2 waits |
| T20 | HTTP 400/InvalidParameter | 0 retry, sửa request |
| T21 | HTTP 401/403 | 0 retry, chẩn đoán credentials/RAM |
| T22 | Wrong endpoint/Region | Không tạo retry storm |
| T23 | Exception classifier | Dùng code/status/root cause theo product |
| T24 | `TeaException` | Trích code/RequestId đúng, log sanitized |
| T25 | `TeaUnretryableException` | Không bọc retry thêm mù quáng |
| T26 | RuntimeOptions precedence | Per-call timeout khác client Config default |
| T27 | Total deadline | Stop khi hết ngân sách, không chờ vô hạn |
| T28 | InterruptedException | Propagate và restore interrupt flag |
| T29 | Mutations vs reads | Không retry mutation non-idempotent mù quáng |
| T30 | ECS ClientToken reuse | Cùng token và payload cho mọi retries |
| T31 | SignatureNonce khác token | Mỗi attempt ký mới, logical token giữ nguyên |
| T32 | Idempotent mismatch | `IdempotentParameterMismatch` STOP |
| T33 | Ambiguous timeout | State `UNKNOWN`, reconcile resource |
| T34 | Operation ledger | ClientToken/requestHash/status lưu bền |
| T35 | Local vs global rate limit | Nhiều ACK Pods không vượt shared quota |
| T36 | Concurrency cap | In-flight bounded kể cả async futures |
| T37 | Retry budget | Không làm offered load tăng vô hạn |
| T38 | SDK client reuse | Credentials/provider pooled, không new per request |
| T39 | Credentials | STS/RAM least privilege, không hardcoded root AK |
| T40 | VPC/TLS/Region | Đúng endpoint, không tắt TLS validation |
| T41 | Metrics | Phân biệt logical calls và HTTP attempts |
| T42 | Observability | RequestId/Code/attempt/policyVersion có trace |
| T43 | Jitter simulation | Peak retry bucket giảm so no jitter |
| T44 | FinOps | Đánh giá duplicate resource/cost amplification |
| T45 | Cleanup | Lab chỉ gọi read-only hoặc đã dọn fake resources |

### 24.2. Anti-pattern đáng tránh

| Anti-pattern | Hậu quả | Lựa chọn tốt hơn |
| --- | --- | --- |
| Retry mọi exception với `catch(Exception)` | Lặp cả 400/403, lỗi business và bug | Classifier product/API-aware |
| `while(true)` + `Thread.sleep(1000)` | Loop vô hạn, giữ threads, cùng nhịp | Bounded attempts/deadline + jitter |
| 3 retries ở SDK, 3 tại Spring và 3 tại job worker | Attempts bị nhân | Một owner/budget, đo physical attempts |
| Dùng `maxAttempts` như `numRetries` không kiểm | Gọi nhiều/ít hơn dự kiến | Verify exact SDK/version semantics |
| Dùng V1 `RetryPolicy` với V2 `RuntimeOptions` | Import/config sai hoặc không tác dụng | Tách module/SDK compatibility |
| Gọi FullJitter bằng tên nhưng thực dùng fixed delay | Clients vẫn dồn burst | Kiểm distribution và algorithm |
| Quên cap nên shift overflow | Delay âm/nhỏ bất ngờ | Saturating multiplication và cap |
| Full jitter luôn sleep gần 0 trong lỗi 429 | Retry quá sớm dù server có min wait | Respect Retry-After/quota cycle |
| Bỏ qua server `Retry-After` | Retry trước khi quota mở lại | Parse/delay đủ hoặc queue lại |
| Dùng `Retry-After` mà không có deadline | HTTP workers ngủ hàng phút | Async scheduler/operation status |
| Quota là 50 QPS nhưng 10 Pods mỗi Pod cap 50 | Tổng có thể 500 QPS | Shared limiter/scheduler |
| Retry `RunInstances` với ClientToken mới | Tạo trùng ECS instances và phí | Stable token/spec/reconciliation |
| Retry `RunInstances` bằng raw signed request cũ | Timestamp/nonce chống replay, signing errors | SDK ký lại attempt, token giữ nguyên |
| Token reuse nhưng đổi `ImageId`/`ZoneId` | IdempotentParameterMismatch | Stable spec hash per operation |
| Catch TeaUnretryable rồi gửi lại ngay | Cạn attempts lại tiếp tục | Classify/network diagnose và total budget |
| HTTP 200 sau timeout được coi chắc chắn thành công | Ambiguous mutation outcome | Query authoritative resource state |
| `Future.cancel(true)` được coi server rollback | Side effect có thể đã xảy ra | Reconcile và compensation theo API |
| Tạo credential client mỗi call | STS/metadata rate limit, latency cao | Reuse singleton credentials provider |
| Dùng `ignoreSSL=true` khi TLS lỗi | Nguy cơ MitM và lộ secrets | Fix CA/endpoint/proxy |
| Log RequestId làm Prometheus label | Cardinality explosion | RequestId trong logs/traces, không ở metrics labels |
| Tăng `maxRetries` khi API quota đã bão hòa | Retry storm nặng hơn | Reduce offered load, request quota increase |
| Thử burst 1.000 calls tới API thật | Rủi ro quota/chi phí/abuse | Mock/simulate locally |

## 25. Checklist Production: retry có thể đo, giới hạn và khôi phục

### 25.1. SDK và policy

- [ ] Có inventory SDK clients và versions, phân biệt **V2 sync / Java async / classic V1**.
- [ ] Có tài liệu retry default, base delay/cap/jitter và API-specific retry conditions.
- [ ] `maxAttempts`, `numRetries`, `maxNumberOfRetries` được hiểu và có integration test attempt count.
- [ ] Một logical operation chỉ có **retry owner** rõ hoặc budget phối hợp đã được review.
- [ ] Có classifier cụ thể cho `Code`/HTTP status/transport error theo **product+action**.
- [ ] Không retry input/permission/signature errors và permanent business conflicts.
- [ ] Mutating actions chỉ retry tự động khi **idempotent và token/reconciliation hợp lệ**.
- [ ] Có full/equal jitter theo policy đã test; capped exponential tránh overflow.
- [ ] Nếu SDK supported `Retry-After`/quota hints, được ưu tiên theo minimum wait; không suy API nào cũng trả.
- [ ] Có `maxRetries/maxTotalAttempts`, total deadline, per-attempt timeout và cancellation semantics rõ.
- [ ] Retry delay không lớn hơn business/request deadline, nếu lớn thì queue/schedule async.
- [ ] Có retry budget để tránh amplification khi outage hàng loạt.

### 25.2. Idempotency và độ tin cậy

- [ ] Mỗi business mutation có `operationId`, stable `ClientToken` nếu API hỗ trợ và request hash.
- [ ] `ClientToken` được giữ nguyên giữa các retries, `SignatureNonce/Timestamp` được SDK ký mới.
- [ ] Có xử lý `IdempotentParameterMismatch` như lỗi correctness, không tự đổi token.
- [ ] Với timeout/connection lost, operation state có thể `UNKNOWN` và cần reconciliation.
- [ ] Có nguồn sự thật resource/operation state và manual review cho trường hợp không rõ.
- [ ] Queue/CloudFlow re-delivery không tự phát mutating request mới với token khác.
- [ ] Có cleanup/compensation và quy trình approval cho cloud resources phát sinh.
- [ ] Test duplicate creation trên **mock**, không dùng tài khoản Production.

### 25.3. Hạ tầng, bảo mật và quota

- [ ] Chọn đúng Alibaba Cloud Region/endpoint/public-vs-VPC theo sản phẩm.
- [ ] Dùng TLS verification, không bật `ignoreSSL` cho Production.
- [ ] Credentials từ default chain/STS/RAM role/OIDC/Secrets Manager theo policy, không root AK.
- [ ] SDK client/credentials provider được reuse và refresh an toàn, không tạo mới mỗi request.
- [ ] RAM least privilege theo action/resources (Describe vs Create vs Delete).
- [ ] Có token bucket/concurrency limiter theo shared RAM identity và OpenAPI rate quota.
- [ ] Nếu ACK HPA thay replicas, giới hạn local không bị nhầm thành global quota.
- [ ] Có lịch/coalescing/cache/batch cho read-only operations nhiều lượt.
- [ ] Không sử dụng backoff để che quota policy; có kế hoạch Quota Center escalation.

### 25.4. Quan sát, vận hành và FinOps

- [ ] Metrics tách **logical calls** và **physical attempts**, retry ratio, p95/p99, retry delay.
- [ ] Có `Throttling.*`, `InternalError`, `Forbidden.RAM`, timeout breakdown và alert.
- [ ] Có `RequestId` trong logs/traces và diagnostics link, nhưng không làm metric label.
- [ ] Có `unknown outcome` ledger alert, owner và reconciliation SLA.
- [ ] Logs đã redacted, không có AK/STS/Authorization header hoặc raw request snapshots nhạy cảm.
- [ ] Có load/chaos test mock 429, 503, timeout, bad credentials, server hints và interrupted sleeps.
- [ ] Có simulator đánh giá herd effect và số physical requests sau retries.
- [ ] Có runbook throttling, mutation unknown, quota increase, region/TLS issue.
- [ ] Có cost model attempts, compute, DB/OSS, logs và duplicate cloud resources.
- [ ] Có canary rollout policy/threshold và rollback plan cho client libraries.
- [ ] Có cleanup lab resources, chi phí phát sinh trong budgets và audit.

## 26. Tài liệu Alibaba Cloud chính thức và nguồn tham khảo

Các liên kết được kiểm tra theo tài liệu **2025–2026**. Trước khi áp vào hệ thống thật, phải đối chiếu **product API version, Region, SDK artifact/version và current quotas**; các tính năng throttling advanced có thể chỉ áp dụng cho một số operations.

### 26.1. Alibaba Cloud SDK V2.0 Java synchronous

- [Java SDK V2.0: Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — `RuntimeOptions.autoretry/maxAttempts`, default disabled (10/2025).
- [Java SDK V2.0: Common dependencies and Config/RuntimeOptions](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — endpoints, region, timeout defaults, connection pool (06/2026).
- [Java SDK V2.0: Timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — request-level timeout vs Config (2025).
- [Java SDK V2.0: Exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, diagnostic `RequestId` (06/2026).
- [Java SDK V2.0: ECS DescribeInstances example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — `ecs20140526` client, generated request/response, `WithOptions` (04/2026).
- [Java SDK V2.0: Credential management](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default chain, STS/RAM roles, credential reuse/cache (06/2026).

### 26.2. Java async SDK và classic Java SDK V1

- [Java asynchronous SDK: Configure Retry Policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — `AsyncClient`, `RetryPolicy`, FullJitter, HTTP status 408/429/5xx (06/2026).
- [Java async SDK: Timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration) — `RequestConfiguration`, client and HTTP transport timeouts (06/2026).
- [Java async SDK: Manage credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials) — provider/roles and secure auth (06/2026).
- [Java SDK V1.0: Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1) — classic `RetryPolicy`, EqualJitter, retry conditions.
- [Java SDK V1.0: Advanced throttling backoff](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy) — server quota cycle, `enableAliyunThrottlingControl`, limitations (09/2026).
- [Java SDK V1.0: Credential management](https://www.alibabacloud.com/help/en/sdk/developer-reference/credentials) — support từ `aliyun-java-sdk-core` 4.7.3+ cho credential methods cụ thể (09/2026).

### 26.3. OpenAPI quotas, errors, idempotency và diagnostics

- [OpenAPI: Throttling and quota management](https://www.alibabacloud.com/help/en/openapi/throttling-and-quota-management) — API rate limits và Quota Center (06/2026).
- [OpenAPI: Troubleshooting](https://www.alibabacloud.com/help/en/openapi/troubleshooting) — error Code, Recommend và diagnostics (06/2026).
- [OpenAPI: Get RequestId and diagnose errors](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — RequestId và ActionTrail (08/2026).
- [ECS: Ensure idempotence with ClientToken](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — token max 64 ASCII, same spec, mismatch và signing nonce (04/2026).
- [CloudMonitor: Handle query API throttling](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/support/how-do-i-handle-the-query-api-throttling-problem) — `Throttling.User`, API-specific QPS và quota usage (06/2026).
- [SMQ: Throttling policy](https://www.alibabacloud.com/help/en/mns/developer-reference/flow-limiting-policy) — 429 và backoff policy cho message APIs (2026).

### 26.4. Tài liệu thuật toán nền

- [AWS Architecture Blog — Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/) — so sánh full/equal/decorrelated jitter và herd effect; đây là nguồn kỹ thuật thuật toán chung, **không phải config mặc định Alibaba Cloud SDK**.
- [HTTP Semantics — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after) — ý nghĩa `Retry-After` theo HTTP protocol, áp dụng **khi server có trả header**.

**Kết luận:** Exponential backoff và jitter giúp clients tránh retry đồng loạt sau lỗi tạm thời, nhưng chỉ hữu ích khi đi cùng **error classification, idempotency, quota awareness, bounded attempts, total deadline, rate limiter, tracing và cost controls**. Với Alibaba Cloud Java, hãy **xác định SDK line trước**: V2 sync có `RuntimeOptions` và mặc định retry tắt; Java async có `RetryPolicy` và full jitter; classic V1 có EqualJitter và throttling backoff riêng. Với các API tạo/sửa tài nguyên, ưu tiên **ClientToken ổn định và reconciliation** hơn là cố gọi lại thật nhiều lần. Một retry strategy tốt không chỉ tăng tỷ lệ thành công; nó phải bảo vệ **tính đúng đắn của tài nguyên, độ trễ của người dùng và ngân sách vận hành**.






