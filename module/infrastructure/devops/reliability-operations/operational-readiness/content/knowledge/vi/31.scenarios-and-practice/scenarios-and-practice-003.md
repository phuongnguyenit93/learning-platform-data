# Đánh giá API đồng bộ cùng giới hạn phụ thuộc và mục tiêu độ trễ

Một API đồng bộ có thể hoạt động tốt khi chạy riêng lẻ nhưng chậm hoặc mất ổn định khi phụ thuộc vào nhiều service khác. Một request đi qua API gateway, xác thực, profile, pricing, inventory và payment; chỉ một dependency chậm cũng có thể kéo dài toàn bộ response. Nếu mỗi tầng tự đặt timeout dài, retry không giới hạn hoặc mở quá nhiều request đồng thời, một sự cố nhỏ ở dependency có thể lan thành thread pool cạn, connection pool bão hòa và lỗi dây chuyền.

**Đánh giá API đồng bộ cùng giới hạn phụ thuộc và mục tiêu độ trễ** là bài thực hành xác định ngân sách thời gian end-to-end, phân bổ giới hạn cho từng dependency, kiểm soát concurrency/retry và chứng minh API vẫn đáp ứng SLI/SLO khi một thành phần chậm, lỗi hoặc quá tải. Bài đánh giá phải xem xét toàn bộ đường đi của request, kể cả thời gian chờ connection, DNS/TLS, queue nội bộ, xử lý ứng dụng, downstream call và serialize response.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, bài thực hành kết nối kiến trúc phụ thuộc với capacity, SLI/SLO, alert, runbook và quyết định readiness. Module hướng dẫn đánh giá quyền sở hữu, mục tiêu dịch vụ, năng lực hệ thống và ứng phó sự cố trước production; vì vậy kết quả cần cho thấy service owner biết dependency nào nằm trong critical path, giới hạn nào bảo vệ service, tín hiệu nào phát hiện latency regression và người trực có thể xử lý khi dependency vượt budget.

## 1. Tình huống thực hành

Giả sử `checkout-api` cung cấp API đồng bộ tạo đơn hàng. Một request cần xác thực người dùng, đọc profile, tính giá, kiểm tra tồn kho và tạo payment intent. Một số dependency chạy tuần tự vì bước sau cần kết quả bước trước; một số bước có thể chạy song song nếu không phụ thuộc dữ liệu của nhau.

```mermaid
flowchart TD
    C[Client] --> G[API Gateway]
    G --> A[Checkout API]
    A --> I[Identity]
    A --> P[Profile]
    A --> R[Pricing]
    A --> S[Inventory]
    A --> M[Payment Provider]
    A --> D[(Order Database)]
    A --> C
```

Trong giờ cao điểm, payment provider tăng p99 latency; checkout request giữ thread và connection lâu hơn. Client timeout rồi retry, trong khi request đầu vẫn đang xử lý. Số request đồng thời tăng, connection pool cạn và các API khác cùng dùng database bắt đầu chậm. Một vài dashboard chỉ hiển thị CPU trung bình nên đội vận hành phát hiện muộn.

Bài thực hành cần trả lời:

1. API có latency objective nào và đo tại đâu?
2. Ngân sách thời gian được chia cho gateway, ứng dụng và từng dependency ra sao?
3. Timeout có bao gồm connection pool wait, DNS, TLS và queue wait không?
4. Dependency nào có thể chạy song song, dependency nào nằm trên critical path?
5. Retry có giới hạn, jitter và idempotency không?
6. Circuit breaker, bulkhead, rate limit và load shedding bảo vệ service thế nào?
7. Nếu dependency chậm hoặc không khả dụng, API trả kết quả nào an toàn?
8. SLI, dashboard, alert và runbook giúp on-call phát hiện và xử lý ra sao?

## 2. Phân loại dependency và critical path

Không phải dependency nào cũng có cùng vai trò. Phân loại trước khi đặt timeout hoặc fallback.

| Loại dependency | Vai trò | Câu hỏi vận hành |
|---|---|---|
| Critical synchronous | Kết quả bắt buộc để hoàn thành request | Nếu chậm/lỗi thì request có thể thất bại an toàn không? |
| Optional synchronous | Cải thiện response nhưng không quyết định nghiệp vụ cốt lõi | Có thể bỏ qua, dùng cache hoặc trả partial response không? |
| Asynchronous side effect | Thực hiện sau response qua event/outbox/queue | Có thể chuyển ra khỏi critical path không? |
| Shared platform | Database, identity, DNS, service mesh hoặc secrets | Sự cố có ảnh hưởng nhiều service cùng lúc không? |
| External/vendor | Payment, fraud, address validation hoặc SaaS API | Có quota, rate limit, support path và contract objective nào? |
| Derived/read model | Search index, recommendation hoặc reporting projection | Dữ liệu stale đến mức nào còn chấp nhận được? |

### 2.1. Vẽ critical path

Critical path là đường phụ thuộc quyết định thời gian sớm nhất để hoàn thành request. Nếu ba dependency độc lập chạy song song, thời gian chờ của nhóm đó thường gần bằng dependency chậm nhất cộng orchestration overhead, không phải tổng tất cả latency. Nếu chạy tuần tự, thời gian gần bằng tổng latency của từng bước.

Ví dụ:

- Tuần tự: xác thực 40 ms → pricing 120 ms → inventory 180 ms → payment 250 ms. Tổng dependency time khoảng 590 ms, chưa tính ứng dụng và network overhead.
- Song song: profile 100 ms và recommendation 220 ms chạy đồng thời. Nhánh song song chiếm khoảng 220 ms cộng overhead, nếu không có dependency giữa hai nhánh.

Không giả định có thể chuyển một call sang parallel chỉ để giảm latency. Kiểm tra data dependency, ordering, transaction boundary và side effect trước.

### 2.2. Phân loại theo khả năng suy giảm

Với từng dependency, xác định:

- **Required:** không có kết quả thì không thể thực hiện operation an toàn.
- **Degradable:** có thể trả response giới hạn hoặc dùng dữ liệu cache trong freshness bound.
- **Deferrable:** có thể ghi nhận intent và xử lý bất đồng bộ sau response.
- **Replaceable:** có fallback/provider dự phòng đã được kiểm chứng.
- **Non-retryable:** thao tác có side effect hoặc trạng thái kết quả có thể không xác định.

Ghi rõ điều kiện nghiệp vụ. Ví dụ, recommendation có thể degradable; kiểm tra quyền truy cập hoặc xác nhận giá cuối cùng có thể required; gửi email xác nhận có thể deferrable.

## 3. Xác định latency objective và SLI

Latency objective cần mô tả trải nghiệm người dùng, không chỉ tốc độ của một downstream call.

### 3.1. Định nghĩa latency SLI

Một SLI latency có thể được định nghĩa:

> Tỷ lệ request hợp lệ của operation X hoàn tất trong thời gian không vượt quá T, trong cửa sổ đo W.

Ví dụ minh họa: 99% request `POST /checkout` hoàn tất trong 800 ms trong rolling window đã định. Con số 800 ms và 99% chỉ là ví dụ; service owner phải lấy mục tiêu từ yêu cầu sản phẩm, service tier, business expectation và dữ liệu thực tế.

Định nghĩa cần nêu:

- Operation/endpoint và loại request được đo.
- Điểm bắt đầu/kết thúc đo, thường tại ranh giới phục vụ request của service hoặc gateway.
- Request nào được tính vào denominator.
- Thành công được xác định thế nào.
- Ngưỡng latency và percentile hoặc good-event ratio.
- Cửa sổ thời gian, cohort, region và environment.
- Cách xử lý cancellation, client disconnect và request bị loại hợp lệ.

### 3.2. Đo tại ranh giới phù hợp

Nên đo ít nhất:

- Client-observed latency nếu có telemetry đáng tin và privacy phù hợp.
- Gateway end-to-end latency.
- Server-side request latency.
- Per-dependency latency và time spent waiting.
- Queue/pool acquisition time.
- Database query/transaction time.
- Serialization và response write time.

Server-side latency thấp không chứng minh người dùng nhận response nhanh nếu DNS, network, gateway hoặc client path có vấn đề. Ngược lại, đo tại client cần phân biệt lỗi client/network ngoài quyền kiểm soát của service.

### 3.3. Percentile và distribution

Average latency có thể che giấu tail latency. Theo dõi p50, p90, p95, p99 hoặc histogram phù hợp với volume. Percentile ở từng instance không thể luôn cộng hoặc lấy trung bình để suy ra percentile toàn service; cần aggregate histogram hoặc dữ liệu phù hợp.

Không đặt SLO chỉ dựa trên p99 của traffic quá thấp vì sample nhỏ làm số đo biến động. Có thể dùng good-event ratio theo latency threshold và báo cáo sample size.

### 3.4. Availability và correctness đi cùng latency

Một API trả `200 OK` rất nhanh nhưng tạo đơn sai hoặc trả dữ liệu cũ ngoài giới hạn vẫn không đạt chất lượng. Kết hợp:

- Availability/success rate.
- Latency good-event ratio.
- Business completion/correctness.
- Freshness hoặc consistency khi response phụ thuộc read model.

Không tính response fallback thành success nếu nó không đáp ứng contract nghiệp vụ. Định nghĩa good event dựa trên kết quả người dùng thực sự cần.

## 4. Phân bổ end-to-end latency budget

Tổng request budget phải bao gồm thời gian ở mọi tầng và có phần dự phòng cho overhead, serialization, network và biến động.

### 4.1. Công thức cơ bản

Với các dependency chạy tuần tự:

\[
T_{e2e} = T_{gateway} + T_{app} + \sum_i T_{dep_i} + T_{response\ overhead}
\]

Với các nhánh độc lập chạy song song:

\[
T_{parallel} \approx \max(T_1, T_2, \ldots, T_n) + T_{join\ overhead}
\]

Trong thực tế, các thành phần còn có connection acquisition, DNS/TLS, queueing, retries và scheduling delay. Không dùng công thức đơn giản để bỏ qua các khoản này.

### 4.2. Ví dụ ngân sách 800 ms

Bảng sau chỉ minh họa cách phân bổ một request objective 800 ms.

| Thành phần | Budget minh họa | Ghi chú |
|---|---:|---|
| Gateway/network ingress | 60 ms | Bao gồm routing overhead theo cách đo đã chọn |
| Application orchestration | 90 ms | Validation, mapping và coordination |
| Identity dependency | 90 ms | Critical call |
| Pricing dependency | 130 ms | Critical call |
| Inventory dependency | 150 ms | Critical call |
| Payment dependency | 190 ms | Critical call, cần idempotency |
| Response/serialization reserve | 40 ms | Serialize và gửi response |
| Safety margin | 50 ms | Dự phòng jitter/scheduling |
| **Tổng** | **800 ms** | Ngân sách ví dụ, cần đo và hiệu chỉnh |

Không chia budget đều cho mọi dependency. Phân bổ theo latency distribution, business priority, network topology và khả năng kiểm soát của từng provider.

### 4.3. Budget của service và budget của dependency

Service owner có thể đặt timeout cho dependency ngắn hơn request deadline để còn thời gian xử lý lỗi và trả response. Ví dụ, nếu request còn 300 ms, không nên bắt đầu một call có timeout 500 ms. Call phải dùng deadline còn lại và giới hạn riêng nhỏ hơn hoặc bằng phần budget đã phân bổ.

### 4.4. Không cộng các p99 độc lập một cách ngây thơ

Tổng p99 end-to-end không nhất thiết bằng tổng p99 của từng dependency. Correlation giữa latency, queueing và tải có thể làm tail behavior khác xa ước tính. Hãy dùng distributed traces/histograms và load test end-to-end để kiểm chứng budget, sau đó dùng per-dependency budget như guardrail vận hành.

## 5. Timeout, deadline và cancellation

Timeout là cơ chế bảo vệ tài nguyên và giới hạn thời gian chờ. Deadline là thời điểm cuối cùng mà request còn giá trị. Trong một call chain, deadline nên được truyền xuống để downstream biết còn bao nhiêu thời gian.

### 5.1. Timeout theo tầng

Một request có thể đi qua:

1. Client timeout.
2. API gateway timeout.
3. Application request deadline.
4. Connection pool acquisition timeout.
5. DNS/connect/TLS timeout.
6. Downstream response timeout.
7. Database statement/transaction timeout.

Các timeout cần nhất quán. Gateway không nên cắt request trước khi application có thể xử lý timeout một cách có kiểm soát, trừ khi đó là policy được thiết kế. Downstream timeout phải ngắn hơn deadline còn lại của parent request.

### 5.2. Propagate deadline

Khi service nhận request, tạo hoặc nhận deadline có giới hạn. Trước mỗi downstream call, tính thời gian còn lại và áp dụng mức nhỏ hơn giữa dependency cap và remaining deadline.

Pseudocode:

```text
request_deadline = min(client_deadline, service_max_deadline)

for dependency in critical_path:
    remaining = request_deadline - now()
    if remaining <= response_reserve:
        stop_calling_dependencies()
        return controlled_timeout_response()

    dependency_timeout = min(dependency.max_timeout,
                             remaining - response_reserve)
    call_dependency(timeout=dependency_timeout,
                    deadline=request_deadline)
```

Không tin một deadline do client gửi nếu client có thể đặt giá trị quá lớn hoặc không hợp lệ. Service cần enforce maximum deadline và xử lý clock/monotonic time theo framework.

### 5.3. Timeout phải bao gồm thời gian chờ

Một call có thể chờ connection pool 400 ms rồi mới bắt đầu network timeout 300 ms. Nếu chỉ cấu hình socket read timeout, tổng thời gian thực tế có thể vượt budget. Đo và giới hạn riêng:

- Pool acquisition.
- DNS resolution.
- TCP connect.
- TLS handshake.
- Request write.
- Response headers/body.
- Retry/backoff.

### 5.4. Cancellation phải truyền xuống

Khi client disconnect hoặc deadline hết, service nên hủy công việc downstream có thể hủy an toàn, giải phóng permit/connection và tránh tiếp tục tính toán vô ích. Cancellation không bảo đảm side effect đã bị hủy ở provider; cần kiểm tra trạng thái operation trước khi retry hoặc báo thất bại.

### 5.5. Timeout không đồng nghĩa operation thất bại

Nếu payment provider nhận request nhưng response bị timeout, trạng thái có thể là `UNKNOWN`: provider có thể đã tạo payment intent. Không retry bằng request mới nếu chưa có idempotency key hoặc cơ chế truy vấn trạng thái. Contract API cần biểu diễn trạng thái pending/unknown và quy trình reconciliation.

## 6. Kiểm soát retry và retry budget

Retry có thể khôi phục lỗi tạm thời, nhưng cũng khuếch đại tải và kéo dài request. Mọi retry policy cần bounded và gắn với semantics của operation.

### 6.1. Khi nào retry có thể phù hợp?

- Lỗi được xác định là transient.
- Operation idempotent hoặc có idempotency key được bảo đảm.
- Còn đủ deadline và budget.
- Provider/service contract cho phép retry.
- Retry không vượt rate limit hoặc quota.
- Có giới hạn số attempt và backoff.

### 6.2. Khi nào không retry?

- Validation/business rejection.
- Authentication/authorization failure.
- Request malformed hoặc version không hỗ trợ.
- Operation không idempotent và trạng thái commit chưa rõ.
- Deadline đã hết hoặc caller đã hủy.
- Dependency trả rate-limit/quota signal và yêu cầu chờ theo policy.
- Retry có thể làm duplicate side effect hoặc tăng tải trong overload.

### 6.3. Exponential backoff và jitter

Một policy tham khảo:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

Jitter giúp tránh nhiều client retry đồng bộ. Cần giới hạn attempts, tổng retry time và tổng request budget. Không dùng backoff dài hơn deadline còn lại.

### 6.4. Tránh retry amplification

Nếu client, gateway, service A và service B đều retry ba lần, một logical request có thể tạo ra rất nhiều downstream attempts. Chỉ một tầng nên sở hữu retry cho một dependency path nếu có thể; ghi rõ retry owner và attempt budget. Truyền correlation/idempotency key xuyên suốt để nhận diện cùng một logical operation.

### 6.5. Retry budget

Retry budget giới hạn tỷ lệ hoặc số lượng retry so với request gốc trong một cửa sổ. Khi budget cạn, fail fast hoặc trả trạng thái phù hợp thay vì tiếp tục khuếch đại tải. Theo dõi retry rate, attempt count, retry success và latency do retry.

## 7. Circuit breaker và bulkhead

Hai pattern này bảo vệ service khỏi dependency lỗi hoặc chậm, nhưng giải quyết hai vấn đề khác nhau.

### 7.1. Circuit breaker

Circuit breaker thường có các trạng thái:

- **Closed:** cho phép request đi qua và theo dõi lỗi/latency.
- **Open:** từ chối nhanh hoặc dùng fallback trong thời gian cooldown.
- **Half-open:** cho phép một số probe giới hạn để kiểm tra dependency đã phục hồi chưa.

Circuit breaker không thay thế timeout. Nếu call không có timeout, breaker có thể không thu thập kết quả kịp để mở. Cấu hình threshold theo failure/slow-call rate, minimum sample, window và cooldown; tránh mở vì một lỗi đơn lẻ khi sample quá nhỏ.

### 7.2. Bulkhead

Bulkhead giới hạn tài nguyên dành cho từng dependency hoặc loại request: connection pool riêng, semaphore, thread pool, concurrency limit hoặc queue bounded. Khi payment chậm, payment calls không được chiếm hết tài nguyên cần cho health endpoint hoặc operation ít phụ thuộc payment.

### 7.3. Kết hợp timeout, breaker và bulkhead

- Timeout giới hạn thời gian một call.
- Bulkhead giới hạn số call đang chạy/chờ.
- Circuit breaker ngăn tiếp tục gọi dependency đang lỗi.
- Retry chỉ xử lý lỗi transient trong budget.
- Load shedding từ chối tải vượt năng lực trước khi toàn service sụp.

Các cơ chế phải được quan sát cùng nhau. Breaker mở liên tục có thể chỉ ra dependency lỗi, timeout quá thấp hoặc capacity không đủ; không nên chỉ tăng threshold để làm dashboard bớt đỏ.

## 8. Concurrency, connection pool và capacity

Latency tăng thường làm số request đang in-flight tăng theo. Với cùng arrival rate, thời gian xử lý dài hơn đồng nghĩa cần nhiều request/connection đồng thời hơn.

### 8.1. Little’s Law

Trong điều kiện ổn định, một quan hệ hữu ích là:

\[
L = \lambda W
\]

Trong đó `L` là số request trung bình đang ở hệ thống, `λ` là arrival rate và `W` là thời gian trung bình trong hệ thống. Ví dụ, 200 request/giây với thời gian trung bình 0,4 giây tương ứng khoảng 80 request in-flight trung bình. Đây là ước lượng vận hành, không phải concurrency limit an toàn; burst, tail latency và pool wait cần được tính thêm.

### 8.2. Giới hạn concurrency

Đặt giới hạn cho:

- Tổng request in-flight của service.
- Mỗi dependency.
- Mỗi tenant hoặc customer tier nếu cần fairness.
- Background work và synchronous work.
- Connection pool, thread pool và queue.

Khi đạt giới hạn, từ chối nhanh hoặc trả overload response có contract rõ, thay vì xếp hàng vô hạn. Queue dài làm latency tăng và giữ memory/request context.

### 8.3. Capacity headroom

Đánh giá ở peak traffic, burst, retry storm và dependency degradation. Không chỉ tính capacity khi tất cả dependency healthy. Khi một provider chậm, request in-flight có thể tăng dù request rate không đổi.

### 8.4. Fairness và noisy neighbor

Một tenant lớn hoặc client retry lỗi có thể chiếm toàn bộ pool. Dùng quota, per-tenant concurrency hoặc admission control phù hợp. Theo dõi saturation theo tenant/operation nhưng tránh đưa high-cardinality identifier vào metric label.

## 9. Load shedding và graceful degradation

Khi hệ thống quá tải, từ chối một phần tải có kiểm soát có thể giữ cho phần còn lại hoạt động.

### 9.1. Load shedding

Có thể:

- Từ chối request không critical trước.
- Giới hạn concurrency hoặc rate theo tenant.
- Tạm dừng background recomputation.
- Trả `429` hoặc `503` kèm retry guidance phù hợp.
- Bảo vệ health/diagnostic endpoint và critical operations.
- Dừng retry khi dependency đang overload.

HTTP status và retry guidance phải tuân theo API contract. Không gửi `Retry-After` nếu service không có cơ sở để đưa ra thời điểm retry an toàn.

### 9.2. Graceful degradation

Fallback cần được định nghĩa theo business semantics:

- Recommendation có thể bị bỏ qua hoặc trả cache cũ trong freshness bound.
- Profile phụ có thể dùng cached view nếu privacy/authorization vẫn đúng.
- Pricing cuối cùng có thể không được thay bằng giá cũ nếu điều đó gây sai giao dịch.
- Inventory có thể trả unavailable thay vì giả định còn hàng.
- Payment không được giả vờ thành công khi provider timeout.

Fallback phải ghi rõ data freshness, confidence, side effect và cách phục hồi. Một response nhanh nhưng sai nghiệp vụ là degradation không an toàn.

### 9.3. Optional dependency

Đưa dependency không thiết yếu ra khỏi critical path nếu có thể. Ví dụ, ghi analytics qua outbox/queue sau khi transaction chính hoàn tất. Tuy nhiên, chuyển async cần thiết kế delivery, retry, idempotency, ordering và observability; không chỉ fire-and-forget rồi bỏ qua.

## 10. API contract khi dependency chậm hoặc lỗi

Client cần biết request đã hoàn tất, thất bại chắc chắn hay đang ở trạng thái không xác định.

### 10.1. Error taxonomy

| Tình huống | Response behavior tham khảo | Lưu ý |
|---|---|---|
| Client input invalid | 4xx theo contract | Không retry tự động |
| Authentication/authorization fail | 401/403 theo contract | Không retry bằng cùng credential |
| Rate limit/quota | 429 hoặc provider-specific mapping | Tôn trọng retry policy |
| Dependency unavailable | 503 hoặc domain-specific error | Chỉ retry nếu safe và còn budget |
| Request deadline exceeded | Timeout/gateway response theo contract | Ghi correlation ID và trạng thái side effect |
| Operation outcome unknown | Pending/accepted/unknown resource state | Client truy vấn trạng thái bằng operation ID |
| Optional feature unavailable | Partial/degraded response có field semantics rõ | Không làm sai contract cốt lõi |

### 10.2. Idempotency

Với POST tạo đơn/payment hoặc operation có side effect, hỗ trợ idempotency key theo contract. Xác định:

- Scope và thời hạn lưu key.
- Cách xử lý cùng key với payload khác.
- Kết quả trả lại khi request lặp.
- Trạng thái khi operation đang chạy hoặc chưa rõ kết quả.
- Cách reconciliation khi provider và service không đồng thuận.

### 10.3. Request ID và operation status

Trả correlation/request ID để support tra cứu. Với operation kéo dài hoặc trạng thái không xác định, có thể trả resource/status URL hoặc operation ID. Không đưa stack trace, hostname nội bộ, credential hay thông tin nhạy cảm vào error response.

### 10.4. Partial response

Chỉ dùng khi API contract định nghĩa rõ phần nào optional, phần nào required và client xử lý được. Không biến lỗi dependency thành `200` với field rỗng nếu client hiểu đó là dữ liệu hợp lệ.

## 11. Observability cho dependency và latency budget

Để vận hành được, mỗi dependency call phải có telemetry đủ để phân biệt service chậm do chính nó hay do downstream.

### 11.1. Metrics

Theo dõi tối thiểu:

- Request rate, success/error rate và latency histogram theo operation.
- Per-dependency call rate, timeout, error và latency.
- Pool acquisition wait, active/idle connection và pending request.
- In-flight concurrency, rejected/limited request và queue wait.
- Retry attempts, retry budget exhaustion và retry success.
- Circuit breaker state/transitions và half-open probe result.
- Bulkhead saturation và permit rejection.
- Deadline exceeded/cancelled request.
- Fallback/degraded response rate.
- Vendor quota/rate-limit và provider status.

### 11.2. Distributed tracing

Trace cần thể hiện span cho gateway, application, pool wait, DNS/connect/TLS, dependency call, database và serialization. Propagate trace context theo chuẩn được hỗ trợ. Không đưa token, raw personal data hoặc payload nhạy cảm vào span attribute.

### 11.3. Cardinality và dimensions

Metric label nên dùng dimension có cardinality kiểm soát như service, operation, dependency, region, status class và version. Request ID, user ID hoặc order ID phù hợp hơn với trace/log có kiểm soát truy cập, không phải label metric.

### 11.4. Alert có thể hành động

Alert nên gắn với user impact hoặc saturation có ý nghĩa:

- Latency SLI burn hoặc p99 vượt guardrail kéo dài.
- Dependency timeout/error rate tăng.
- Pool wait hoặc in-flight concurrency gần giới hạn.
- Retry rate tăng bất thường.
- Circuit breaker mở kéo dài hoặc flap.
- Fallback/degraded response vượt ngưỡng.
- Monitoring telemetry bị stale hoặc mất.

Mỗi alert cần owner, severity, runbook, dashboard và escalation path. Alert theo một spike ngắn cần được cân nhắc để tránh paging noise.

## 12. Dependency budget và hợp đồng giữa các team

Service owner cần thống nhất với dependency owner về timeout, capacity và failure semantics.

### 12.1. Dependency contract

Ghi:

- Operation/API được gọi và criticality.
- Expected latency distribution và objective nếu có.
- Timeout/deadline cap.
- Rate/concurrency/quota limit.
- Retryability và idempotency semantics.
- Error/status mapping.
- Data freshness/consistency requirement.
- Support contact, incident notification và escalation.
- Version/compatibility và change notice.

### 12.2. Shared responsibility

Service owner chịu trách nhiệm cách service sử dụng dependency và bảo vệ request budget. Dependency owner chịu trách nhiệm vận hành interface và cung cấp thông tin về capacity/incident theo thỏa thuận. Vendor SLA không thay thế SLO end-to-end của API.

### 12.3. Dependency failure domain

Xác định nhiều dependency có dùng chung DNS, region, identity provider, database cluster hoặc network path không. Một sơ đồ có sáu service riêng không đồng nghĩa có sáu failure domain độc lập.

## 13. Kiểm thử tải và fault injection

Đánh giá API đồng bộ cần kiểm tra cả latency bình thường lẫn khi dependency suy giảm.

### 13.1. Load profile

Thiết kế workload đại diện:

- Baseline, average, peak và burst traffic.
- Request mix theo operation.
- Payload size và data distribution.
- Tenant/customer skew.
- Cache warm/cold.
- Connection reuse và connection churn.
- Dependency latency/error distribution.
- Retry/client timeout behavior.
- Mixed version hoặc deployment event nếu liên quan.

### 13.2. Test matrix

| Kịch bản | Điều cần quan sát | Kết quả mong đợi |
|---|---|---|
| Dependency healthy, baseline load | End-to-end latency và SLI | Đạt latency objective |
| Dependency latency tăng dần | Deadline, timeout và in-flight | Không giữ request vô hạn; budget được bảo toàn |
| Dependency trả 5xx | Retry, breaker và error mapping | Retry bounded; breaker mở khi điều kiện đạt |
| Dependency rate-limit | 429/quota behavior | Không retry storm; load giảm theo policy |
| Connection pool cạn | Pool wait và bulkhead | Request bị giới hạn, service không sụp dây chuyền |
| Dependency mất kết nối | Connect timeout và recovery | Fail fast trong budget; phục hồi không tạo burst |
| Client retry sau timeout | Idempotency và operation state | Không tạo side effect trùng |
| Một tenant tạo burst | Fairness và per-tenant limit | Tenant khác vẫn có tài nguyên hợp lý |
| Optional dependency lỗi | Fallback/degradation | Critical workflow vẫn đúng contract |
| Telemetry pipeline lỗi | Freshness/heartbeat alert | Không hiểu missing data là healthy |

### 13.3. Fault injection an toàn

Thực hiện trong staging hoặc môi trường cô lập trước. Nếu cần kiểm tra production canary, phải có change approval, blast radius giới hạn, owner có quyền dừng, guardrail và rollback/containment. Không làm chậm một vendor production thật bằng cách gửi tải gây hại.

### 13.4. Test phục hồi

Sau khi dependency phục hồi, kiểm tra:

- Circuit breaker chuyển half-open/closed đúng.
- Retry không tạo burst đồng loạt.
- Pool/concurrency trở lại bình thường.
- Queue hoặc pending work không tăng vô hạn.
- Operation unknown được reconcile.
- SLI và business completion phục hồi.

## 14. Bài thực hành: checkout API có payment dependency chậm

### 14.1. Bối cảnh

`checkout-api` có latency objective minh họa 800 ms ở server boundary. Payment provider thường phản hồi trong khoảng budget dự kiến nhưng có lúc tăng tail latency. Client timeout ở 900 ms và có thể retry request. Payment create là operation có side effect.

### 14.2. Phân tích trước khi thay đổi

1. Dùng trace để xác định payment span chiếm bao nhiêu thời gian.
2. Tách pool wait, connect/TLS, provider processing và response read.
3. Xác định request deadline còn lại khi bắt đầu payment call.
4. Kiểm tra payment idempotency key và trạng thái operation unknown.
5. Đo in-flight request, connection pool và retry attempts trong giờ cao điểm.
6. Kiểm tra circuit breaker, fallback và alert routing.

### 14.3. Thiết kế bảo vệ

- Enforce maximum request deadline tại gateway/application.
- Payment call dùng timeout ngắn hơn remaining deadline và budget đã cấp.
- Dùng bounded concurrency/bulkhead riêng cho payment.
- Chỉ retry lỗi transient, có idempotency key, backoff+jitter và retry budget.
- Mở circuit breaker khi slow-call/failure threshold đạt.
- Với timeout không rõ kết quả, trả trạng thái pending/unknown và cung cấp operation ID để tra cứu.
- Không đánh dấu checkout thành công hoặc thất bại cuối cùng khi payment state chưa được xác minh.
- Alert theo payment latency, timeout, breaker state, pool wait và unknown transaction rate.

### 14.4. Kiểm chứng

Chạy load test với payment latency tăng dần, 5xx, rate limit và timeout. Xác minh API không vượt deadline, in-flight không tăng vô hạn, retry không khuếch đại tải và không tạo payment duplicate. Khi provider phục hồi, kiểm tra pending operation được reconcile và SLI trở lại baseline.

## 15. Ví dụ cấu hình policy theo dependency

Mẫu dưới đây minh họa cách biểu diễn policy; không phải cấu hình production sẵn dùng.

```yaml
api_policy:
  operation: checkout.create
  max_request_deadline_ms: 800
  response_reserve_ms: 60
  dependencies:
    identity:
      criticality: required
      timeout_cap_ms: 90
      max_in_flight: 80
      retry:
        enabled: false
    pricing:
      criticality: required
      timeout_cap_ms: 130
      max_in_flight: 60
      retry:
        max_attempts: 2
        transient_only: true
        idempotent: true
        jitter: true
    inventory:
      criticality: required
      timeout_cap_ms: 150
      max_in_flight: 50
      retry:
        max_attempts: 1
        transient_only: true
        idempotent: true
    payment:
      criticality: required
      timeout_cap_ms: 190
      max_in_flight: 30
      retry:
        max_attempts: 1
        idempotency_key_required: true
        retry_budget: "[approved budget]"
      circuit_breaker:
        enabled: true
        slow_call_threshold: "[measured threshold]"
        failure_threshold: "[measured threshold]"
      timeout_outcome: unknown_requires_reconciliation
```

Trước khi áp dụng, xác minh tổng dependency budget và response reserve phù hợp với execution graph thực tế. Các giới hạn concurrency phải được tính theo capacity, pool size và quota provider; không sao chép con số minh họa.

## 16. Mẫu dependency register cho API

| Trường | Nội dung |
|---|---|
| Dependency ID/owner | Tên service/provider và owner liên hệ |
| Operation | API/operation được gọi |
| Criticality | Required/degradable/deferrable/replaceable |
| Execution path | Sequential/parallel/background |
| Latency budget | Timeout cap và phần budget được cấp |
| Capacity limit | Rate, concurrency, connection hoặc quota |
| Failure semantics | Error, timeout, unknown outcome và fallback |
| Retry contract | Transient errors, idempotency, attempts, budget |
| Resilience controls | Bulkhead, breaker, load shed, cache |
| SLI/telemetry | Latency, error, saturation và freshness |
| Escalation | Support contact, incident route và vendor contract |
| Evidence | Trace, load test, fault test và approval reference |

## 17. Runbook khi dependency vượt latency budget

Runbook cần giúp on-call phân biệt service overload với dependency degradation.

1. Xác nhận operation, region, version và cohort bị ảnh hưởng.
2. Kiểm tra user-facing latency SLI và error budget burn.
3. Mở distributed trace để xác định span/dependency chiếm critical path.
4. Kiểm tra pool wait, in-flight concurrency, timeout, retry và breaker state.
5. Kiểm tra provider status, quota/rate limit và shared failure domain.
6. Xác định fallback/degradation có được phép theo business contract không.
7. Nếu overload, giảm concurrency/traffic theo policy và dừng retry amplification.
8. Escalate dependency owner/vendor theo contact đã xác minh.
9. Với operation có outcome unknown, reconcile trước khi retry hoặc sửa dữ liệu.
10. Sau mitigation, xác minh latency SLI, business completion và pool/backlog phục hồi.
11. Ghi timeline, action, decision và evidence vào incident record.

Không tăng timeout hoặc retry attempts chỉ để giảm số lỗi hiển thị. Thay đổi đó có thể giữ request lâu hơn, tăng in-flight và làm outage nghiêm trọng hơn.

## 18. ORR checklist cho API đồng bộ

Reviewer cần xác nhận:

1. Critical API operation và user-facing latency SLI được định nghĩa rõ.
2. Latency measurement boundary, denominator, percentile/window và good-event semantics được ghi.
3. Critical path và dependency execution order được lập bản đồ.
4. Dependency được phân loại required/degradable/deferrable và có owner.
5. End-to-end latency budget bao gồm gateway, app, pool, network, dependency và response overhead.
6. Per-dependency timeout cap không vượt remaining request deadline.
7. Deadline propagation và cancellation được kiểm chứng.
8. Connection/pool acquisition, DNS, connect, TLS và response timeout được quan sát.
9. Retry bounded, transient-only, có backoff/jitter, retry budget và idempotency semantics.
10. Circuit breaker và bulkhead có threshold/limit dựa trên test evidence.
11. Concurrency, rate limit, tenant fairness và load shedding được đánh giá.
12. Fallback/degraded response không vi phạm business/API contract.
13. Timeout của side-effect operation có trạng thái unknown và reconciliation path.
14. Dashboard/alert bao phủ per-dependency latency, timeout, pool wait, retry, breaker và telemetry freshness.
15. Load/fault test bao phủ dependency slow, error, rate limit, pool exhaustion và recovery.
16. Runbook, dependency owner, vendor escalation và on-call routing đã được xác minh.
17. Có evidence cho capacity headroom và latency objective dưới workload đại diện.

Các thiếu sót có thể chặn readiness gồm: request không có deadline hữu hạn; retry không giới hạn hoặc không idempotent cho side effect; dependency chậm có thể làm cạn tài nguyên toàn service; không có telemetry để xác định critical path; hoặc không có cách reconcile operation outcome unknown. Ngoại lệ cần risk owner đúng thẩm quyền, scope, guardrail và thời hạn theo quy trình chấp nhận rủi ro.

## 19. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đặt timeout ở client | Server tiếp tục xử lý sau khi caller bỏ cuộc | Enforce deadline và cancellation xuyên call chain |
| Timeout mỗi tầng dài hơn parent | Request giữ tài nguyên sau deadline | Propagate remaining deadline và reserve |
| Chỉ đo average latency | Tail latency và user impact bị che | Histogram/percentile và latency SLI |
| Retry ở mọi tầng | Retry amplification và overload | Chọn retry owner, bounded attempts và retry budget |
| Retry POST không idempotent | Duplicate side effect | Idempotency key và operation reconciliation |
| Circuit breaker không có timeout | Call treo lâu, breaker phản ứng muộn | Timeout trước, breaker theo slow/failure signal |
| Không có bulkhead | Một dependency chiếm hết pool/thread | Giới hạn concurrency/pool theo dependency |
| Queue không giới hạn | Memory và latency tăng vô hạn | Bounded queue, admission control và load shedding |
| Fallback trả dữ liệu sai | Response nhanh nhưng vi phạm nghiệp vụ | Định nghĩa freshness/correctness và fail closed khi cần |
| Dùng 200 cho mọi fallback | Client hiểu response degraded là success đầy đủ | API contract rõ về partial/unknown/error |
| Không đo pool wait | Chỉ thấy downstream chậm, bỏ qua bottleneck nội bộ | Instrument acquisition và pending queue |
| Chỉ test dependency healthy | Không biết hành vi khi provider lỗi | Fault injection và recovery test an toàn |

## 20. Tiêu chí hoàn thành bài thực hành

Bài đánh giá API đồng bộ đạt yêu cầu khi nhóm có thể chứng minh:

- Latency objective phản ánh operation và trải nghiệm người dùng.
- Critical path, dependency owner và execution order được xác định.
- End-to-end budget được phân bổ có reserve và kiểm chứng bằng trace/load test.
- Timeout/deadline bao gồm thời gian chờ và được truyền xuống đúng cách.
- Retry, idempotency, breaker, bulkhead và concurrency limits có semantics/threshold rõ.
- Fallback và error response không làm sai business contract.
- Service giữ được tài nguyên và giới hạn blast radius khi dependency chậm/lỗi.
- SLI, dashboard, alert và runbook giúp on-call phát hiện, định vị và xử lý.
- Load/fault/recovery test có evidence, owner và kết quả pass/fail.
- Residual risk và action còn lại có người chịu trách nhiệm và deadline.

Đánh giá API đồng bộ không dừng ở việc đo một endpoint nhanh bao nhiêu mili giây. Khi service có latency objective rõ, budget cho từng dependency, deadline hữu hạn, retry/concurrency được giới hạn và hành vi degradation đúng nghiệp vụ, nhóm có thể chứng minh API giữ được chất lượng dưới tải và khi dependency gặp sự cố. Đó là bằng chứng quan trọng để xác nhận mức sẵn sàng vận hành trước khi đưa dịch vụ vào production.
