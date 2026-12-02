# Giới hạn tốc độ thử lại và tránh khuếch đại lỗi do khởi động đồng loạt

Khi một Pod hoặc dịch vụ phụ thuộc gặp lỗi tạm thời, thử lại (*retry*) có thể giúp yêu cầu thành công mà không cần can thiệp thủ công. Tuy nhiên, nếu nhiều client, worker hoặc Pod cùng thử lại theo một lịch giống nhau, số yêu cầu gửi đến hệ thống đang lỗi có thể tăng đột biến. Một sự cố nhỏ khi đó biến thành quá tải dây chuyền: dependency chậm hơn, timeout nhiều hơn, client retry nhiều hơn và cuối cùng toàn bộ hệ thống khó phục hồi.

Tình trạng này thường xuất hiện khi cluster khởi động lại sau sự cố node, Deployment rollout nhiều replica, HPA tăng số Pod nhanh, cache hết hạn đồng loạt hoặc một dịch vụ bên ngoài trả về `429`/`503`. Để tự phục hồi an toàn, cần giới hạn số lần thử, giãn khoảng chờ theo backoff, thêm jitter, đặt deadline và ngân sách retry, giới hạn concurrency, đồng thời điều tiết tốc độ khởi động và đưa workload trở lại nhận lưu lượng theo từng đợt.

## Vì sao retry có thể làm sự cố nghiêm trọng hơn?

Một request thất bại không nhất thiết có nghĩa hệ thống cần nhận thêm request ngay lập tức. Nếu database đang quá tải, việc gửi lại cùng truy vấn nhiều lần làm tăng số kết nối và công việc cần xử lý. Nếu registry đang giới hạn tốc độ, hàng trăm node cùng pull image có thể làm tình hình tệ hơn. Nếu cache vừa mất dữ liệu, nhiều Pod cùng nạp lại một key phổ biến có thể tạo ra một đợt truy vấn lớn vào database.

Một vòng lặp khuếch đại lỗi thường diễn ra như sau:

1. Dependency chậm hoặc tạm thời không khả dụng.
2. Nhiều request vượt timeout hoặc nhận lỗi.
3. Client và worker thử lại gần như cùng lúc.
4. Lưu lượng retry chiếm thêm connection, CPU, I/O và worker slot.
5. Dependency càng chậm, tỷ lệ timeout càng tăng.
6. Retry tiếp tục tăng dù năng lực phục vụ đã giảm.

```mermaid
flowchart TD
    A[Dependency chậm hoặc lỗi] --> B[Request timeout / 429 / 503]
    B --> C[Nhiều client retry đồng thời]
    C --> D[Lưu lượng và số connection tăng]
    D --> E[Dependency quá tải hơn]
    E --> B
    F[Backoff + jitter + retry budget] --> G[Giới hạn tốc độ retry]
    H[Concurrency limit + load shedding] --> I[Bảo vệ năng lực còn lại]
    G --> J[Hệ thống có thời gian phục hồi]
    I --> J
```

Retry chỉ có ích khi lỗi có khả năng biến mất trong thời gian chờ và hệ thống còn năng lực xử lý lần thử tiếp theo. Nếu lỗi là cấu hình sai, credential hết hạn, dữ liệu không hợp lệ hoặc schema không tương thích, retry không sửa được nguyên nhân.

## Phân biệt lỗi tạm thời và lỗi không thể tự phục hồi

Trước khi thiết kế retry, cần phân loại lỗi:

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Tạm thời, có thể hồi phục | Connection reset, timeout ngắn, node vừa chuyển trạng thái, dịch vụ trả `503`. | Có thể retry với giới hạn, backoff và jitter. |
| Bị giới hạn tốc độ | HTTP `429`, quota tạm thời bị vượt. | Tôn trọng `Retry-After` nếu có, giảm concurrency và retry có jitter. |
| Có thể do xung đột trạng thái | HTTP `409`, optimistic concurrency conflict. | Đọc lại trạng thái mới nhất, tính lại thao tác; không lặp nguyên request cũ một cách mù quáng. |
| Lỗi đầu vào hoặc nghiệp vụ | HTTP `400`, dữ liệu không hợp lệ, vi phạm ràng buộc. | Không retry tự động; trả lỗi hoặc đưa vào quy trình xử lý dữ liệu. |
| Lỗi xác thực/phân quyền | HTTP `401` hoặc `403`, token hết hạn hoặc thiếu quyền. | Làm mới credential hoặc sửa quyền theo quy trình; tránh retry dồn dập cùng credential sai. |
| Lỗi phụ thuộc lâu dài | Hostname sai, endpoint không tồn tại, cấu hình sai, volume không tương thích. | Dừng retry nhanh, báo lỗi và xử lý nguyên nhân gốc. |

Mã HTTP chỉ là tín hiệu ban đầu. Ví dụ `500` có thể là lỗi tạm thời hoặc lỗi logic cố định; `404` có thể là đầu vào sai hoặc tài nguyên vừa được tạo chưa đồng bộ. Hãy kết hợp mã lỗi, loại thao tác và ngữ nghĩa dịch vụ để quyết định retry.

## Exponential backoff: tăng khoảng chờ sau mỗi lần thất bại

Exponential backoff tăng thời gian chờ theo cấp số nhân sau mỗi lần thử thất bại. Cách này tránh việc client gửi request liên tục với chu kỳ cố định khi dependency đang gặp sự cố.

Một công thức cơ bản:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Trong đó:

- `d_0` là thời gian chờ ban đầu.
- `n` là số thứ tự lần retry.
- `d_max` là giới hạn trên của thời gian chờ.
- `d_n` là thời gian chờ trước lần thử tiếp theo.

Ví dụ với `d_0 = 0.5` giây và `d_max = 8` giây:

| Lần thử lại | Khoảng chờ trước lần thử |
|---:|---:|
| 1 | 0,5 giây |
| 2 | 1 giây |
| 3 | 2 giây |
| 4 | 4 giây |
| 5 | 8 giây |
| 6 trở đi | 8 giây |

Backoff có giới hạn giúp một client không retry quá nhanh và cũng không chờ vô hạn. Giá trị base, cap và số lần thử cần dựa trên deadline của request, thời gian phục hồi dependency và mức độ quan trọng của thao tác.

## Jitter: tránh các client thức dậy cùng lúc

Nếu mọi client dùng cùng một exponential backoff, chúng vẫn có thể đồng bộ. Ví dụ một nghìn Pod cùng nhận `503`, chờ 1 giây, rồi cùng gửi lại. Khoảng chờ tăng dần nhưng các đợt request vẫn tạo thành những đỉnh tải lớn. Jitter thêm một độ lệch ngẫu nhiên vào thời gian chờ để phân tán các lần thử.

Một cách phổ biến là *full jitter*:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

Trong đó `U(a,b)` chọn một giá trị ngẫu nhiên trong khoảng từ `a` đến `b`. Có thể dùng các biến thể jitter khác, nhưng mục tiêu chung là không để nhiều client retry cùng một thời điểm.

Ví dụ giả mã:

```text
attempt = 0
while attempt < maxAttempts:
    result = callDependency(timeout=attemptTimeout)
    if result.success:
        return result
    if not isRetryable(result.error):
        fail(result.error)

    attempt = attempt + 1
    ceiling = min(maxDelay, baseDelay * 2^(attempt - 1))
    delay = random(0, ceiling)
    wait(delay)

fail(lastError)
```

Đây là mô hình minh họa. Trong ứng dụng thật, cần kiểm tra deadline còn lại trước khi chờ và trước khi bắt đầu lần gọi tiếp theo. Nếu dependency trả `Retry-After`, client nên tuân theo giới hạn đó theo chính sách dịch vụ, đồng thời thêm jitter khi phù hợp để tránh tất cả client cùng gửi lại ngay tại thời điểm header chỉ định.

Jitter cũng hữu ích khi nhiều Pod cùng khởi động, chạy cron theo mốc giờ cố định, refresh token, làm mới cache hoặc thực hiện health check định kỳ. Một khoảng chờ ngẫu nhiên nhỏ trước khi bắt đầu công việc nền có thể phân tán tải ban đầu, nhưng không thay thế giới hạn concurrency và rate limit.

## Giới hạn số lần thử và tổng thời gian request

Retry phải có điểm dừng. Hai giới hạn cơ bản là số lần thử tối đa và deadline tổng thể.

- **Max attempts:** giới hạn số lần gọi, thường tính cả lần đầu. Cần ghi rõ quy ước để tránh nhầm `3 attempts` với `3 retries`.
- **Per-attempt timeout:** giới hạn thời gian cho mỗi lần gọi dependency.
- **Overall deadline:** giới hạn tổng thời gian từ lúc nhận request đến khi trả kết quả, bao gồm thời gian chờ backoff.
- **Retry budget:** giới hạn tổng lượng retry mà một client hoặc hệ thống được phép tạo ra trong một khoảng thời gian.

Ví dụ request có deadline 5 giây, mỗi lần gọi tối đa 1 giây. Không thể dùng 5 lần thử cộng nhiều khoảng chờ dài vì sẽ vượt deadline. Trước mỗi lần retry, cần tính thời gian còn lại; nếu không đủ cho một lần gọi có ích, trả lỗi ngay thay vì tạo công việc chắc chắn hết hạn.

Khi gọi qua nhiều dịch vụ, nên truyền deadline hoặc timeout còn lại theo request context. Nếu mỗi tầng tự đặt timeout dài và tự retry độc lập, tổng thời gian có thể vượt thời gian mà client ban đầu chấp nhận.

### Retry budget ngăn retry chiếm phần lớn lưu lượng

Retry budget giới hạn tỷ lệ hoặc số lượng request retry so với lưu lượng gốc. Ví dụ, một client có thể đặt ngân sách tối đa 10 retry cho mỗi 100 request ban đầu trong một cửa sổ đo. Đây chỉ là ví dụ về chính sách, không phải ngưỡng mặc định cho mọi hệ thống.

Khi ngân sách cạn, client ngừng retry hoặc chuyển sang trả lỗi nhanh. Điều này giữ cho lưu lượng mới có cơ hội được phục vụ và ngăn các request cũ tiếp tục chiếm tài nguyên trong lúc dependency chưa phục hồi.

Có thể quản lý ngân sách theo:

- Từng process hoặc Pod để tránh một instance tạo quá nhiều retry.
- Từng dependency để bảo vệ một database hoặc API dùng chung.
- Toàn hệ thống qua gateway hoặc service mesh nếu cần giới hạn tổng tải.
- Từng tenant hoặc loại request để một khách hàng không tiêu hết ngân sách của khách hàng khác.

Không nên chỉ giới hạn số lần retry trong từng request. Nếu số request gốc tăng rất lớn, tổng retry vẫn có thể quá tải. Retry budget và rate limit cần nhìn vào lưu lượng tổng thể.

## Tránh nhân số lần retry qua nhiều tầng

Nếu nhiều tầng cùng retry, số lần gọi đến dependency cuối có thể tăng theo tích số lần thử của từng tầng. Ví dụ tầng API thử 3 lần, tầng service thử 3 lần và tầng database client thử 3 lần; trong trường hợp mỗi lần thử ở tầng trên kích hoạt đủ số lần ở tầng dưới, một request gốc có thể dẫn đến tối đa `3 × 3 × 3 = 27` lần gọi ở tầng cuối.

Để tránh retry amplification:

1. Chọn một tầng chịu trách nhiệm retry cho mỗi dependency hoặc thao tác.
2. Nếu nhiều tầng bắt buộc phải retry, chia sẻ deadline và ngân sách chung thay vì để mỗi tầng có ngân sách độc lập.
3. Giữ số lần thử nhỏ và có giới hạn tổng thời gian.
4. Không retry lại một thao tác mà tầng dưới đã retry đủ ngân sách.
5. Ghi metric số lần thử ở từng tầng để phát hiện nhân bản ngoài dự kiến.

Một quy tắc thực tế là đặt retry gần nơi hiểu rõ lỗi và ngữ nghĩa thao tác nhất. Ví dụ, client database biết một lỗi kết nối có thể retry thế nào; tầng API không nên bọc thêm một vòng retry không giới hạn cho cùng request.

## Retry an toàn với thao tác có tác dụng phụ

Một lần timeout không chứng minh thao tác chưa được thực hiện. Server có thể đã ghi dữ liệu thành công nhưng response bị mất trên đường về. Nếu client gửi lại thao tác tạo đơn hàng hoặc trừ tiền, hệ thống có thể thực hiện hai lần.

Với thao tác có tác dụng phụ, cần bảo đảm tính idempotent hoặc dùng cơ chế chống trùng:

- Dùng HTTP method có ngữ nghĩa idempotent khi phù hợp; tuy nhiên phải kiểm tra hành vi thực tế của API.
- Dùng idempotency key duy nhất cho một thao tác logic và lưu kết quả đã xử lý ở phía server.
- Dùng unique constraint hoặc transaction để ngăn ghi trùng.
- Dùng inbox/outbox hoặc deduplication key khi xử lý message bất đồng bộ.
- Chỉ retry khi có thể xác định kết quả trước đó hoặc server bảo đảm xử lý trùng an toàn.

Ví dụ client gửi `Idempotency-Key` cho yêu cầu tạo thanh toán. Server lưu key cùng kết quả; nếu nhận lại cùng key, server trả kết quả cũ thay vì tạo giao dịch mới. Khóa cần được lưu đủ lâu để bao phủ cửa sổ retry và có quy tắc xử lý khi cùng key được gửi với payload khác.

Không tự động retry mọi `POST` hoặc lệnh ghi. Nếu API không hỗ trợ idempotency và client không thể xác định thao tác đã hoàn tất hay chưa, cần trả trạng thái không xác định để ứng dụng hoặc người vận hành đối soát.

## Circuit breaker: tạm ngừng gọi dependency đang lỗi

Backoff giảm tốc độ retry của từng request. Circuit breaker bảo vệ hệ thống ở cấp dependency bằng cách tạm thời chặn các lời gọi mới khi tỷ lệ lỗi hoặc timeout vượt ngưỡng.

Circuit breaker thường có ba trạng thái:

| Trạng thái | Hành vi |
|---|---|
| Closed | Cho phép request đi qua và theo dõi kết quả. |
| Open | Từ chối nhanh hoặc dùng fallback trong một khoảng thời gian, không tiếp tục gây tải lên dependency. |
| Half-open | Cho phép một số ít request thăm dò; nếu thành công, chuyển về Closed; nếu thất bại, trở lại Open. |

Half-open cần giới hạn số probe đồng thời. Nếu tất cả client cùng chuyển sang half-open tại một thời điểm, circuit breaker có thể tự tạo một đợt tải mới. Nên thêm jitter vào thời gian reset hoặc phân tán lịch thăm dò giữa các instance.

Circuit breaker không thay thế retry. Có thể dùng retry ngắn với backoff cho một số lỗi tạm thời khi circuit đang Closed; khi lỗi kéo dài và breaker mở, trả lỗi nhanh hoặc fallback. Cần chọn ngưỡng dựa trên tỷ lệ lỗi, số mẫu tối thiểu và thời gian quan sát để tránh mở breaker vì một lỗi đơn lẻ.

Fallback cũng cần được thiết kế cẩn thận. Dữ liệu cache cũ có thể phù hợp với một số truy vấn đọc, nhưng không thể thay thế kết quả giao dịch ghi. Trả giá trị mặc định sai có thể gây lỗi nghiệp vụ khó phát hiện hơn việc trả lỗi rõ ràng.

## Bulkhead, concurrency limit và load shedding

Ngay cả khi retry có backoff, nhiều request ban đầu vẫn có thể vượt quá năng lực dependency. Các cơ chế sau giúp giới hạn lượng công việc đồng thời:

- **Bulkhead:** tách pool connection, thread, worker hoặc semaphore theo dependency/loại request để một hệ thống lỗi không chiếm hết tài nguyên của dịch vụ.
- **Concurrency limit:** giới hạn số lời gọi đồng thời đến dependency; request vượt giới hạn có thể chờ trong hàng đợi có kích thước hữu hạn hoặc bị từ chối.
- **Rate limit:** giới hạn số request trong một đơn vị thời gian, ví dụ token bucket hoặc leaky bucket.
- **Load shedding:** chủ động từ chối request ít ưu tiên hoặc không thể hoàn thành đúng deadline khi hệ thống quá tải.
- **Queue bound:** giới hạn độ dài hàng đợi; hàng đợi vô hạn chỉ trì hoãn quá tải và làm tăng latency.

Khi từ chối request do quá tải, có thể trả `429` hoặc `503` cùng thông tin retry phù hợp. Client cần tôn trọng phản hồi đó thay vì gửi lại ngay. Hãy ưu tiên giữ năng lực cho health/management path và request quan trọng nếu kiến trúc cho phép.

## Retry trong hệ thống hàng đợi

Message broker thường giao lại message khi consumer lỗi hoặc không xác nhận hoàn tất. Nếu message lỗi được đưa lại hàng đợi ngay lập tức, một message độc hại hoặc dữ liệu không hợp lệ có thể chiếm worker liên tục và làm chậm toàn bộ queue.

Một chính sách xử lý message nên có:

- Số lần xử lý tối đa hoặc retry budget theo message.
- Backoff và jitter giữa các lần giao lại.
- Phân biệt lỗi tạm thời với lỗi dữ liệu không thể xử lý.
- Dead-letter queue (DLQ) cho message vượt ngưỡng hoặc lỗi vĩnh viễn.
- Idempotency/deduplication vì message có thể được giao ít nhất một lần.
- Giám sát tuổi message, số lần delivery và độ dài queue.

Ví dụ chính sách minh họa:

```text
delivery 1: xử lý ngay
delivery 2: chờ backoff có jitter
delivery 3: chờ backoff dài hơn
delivery 4: chuyển DLQ và phát cảnh báo
```

Thời gian visibility timeout hoặc lease của message phải đủ cho thời gian xử lý hợp lý; nếu ngắn hơn thời gian xử lý, broker có thể giao cùng message cho consumer khác khi consumer đầu vẫn đang làm việc. Nếu xử lý có thể kéo dài, consumer cần gia hạn lease hoặc dùng cơ chế phù hợp của broker.

Không dùng DLQ như nơi bỏ quên lỗi. Cần quy trình xem xét, sửa dữ liệu hoặc phần mềm, phát lại có kiểm soát và ghi nhận kết quả xử lý.

## Khởi động đồng loạt và thundering herd trong Kubernetes

Một cluster có thể tạo nhiều request cùng lúc dù không có client bên ngoài. Các nguyên nhân thường gặp:

- Nhiều Pod của Deployment được tạo trong cùng một đợt rollout.
- Node khởi động lại và kubelet khôi phục nhiều workload cùng lúc.
- HPA tăng replica nhanh khi tải tăng.
- Nhiều CronJob có cùng lịch chạy ở đầu giờ hoặc đầu ngày.
- Các Pod cùng tải image, nạp cache hoặc mở connection pool khi vừa Ready.
- Nhiều worker đồng thời kết nối lại sau khi database hoặc broker phục hồi.

Khi đó, startup traffic có thể gây quá tải cho registry, DNS, database, secret manager, service discovery hoặc API bên ngoài. Tự phục hồi cần điều tiết cả tốc độ tạo Pod lẫn tốc độ mà Pod mới khởi tạo dependency.

### Điều tiết Deployment rollout

Deployment RollingUpdate cho phép kiểm soát số Pod được tạo thêm (`maxSurge`) và số Pod cũ có thể không khả dụng (`maxUnavailable`). Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 12
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog/api:v3.2.0
```

Với cấu hình này, Deployment giới hạn số Pod mới vượt quá replica count và số Pod không khả dụng trong quá trình rollout. `minReadySeconds` yêu cầu Pod duy trì trạng thái Ready trong một khoảng thời gian trước khi được tính là Available; `progressDeadlineSeconds` giúp phát hiện rollout không tiến triển. Các trường này không giới hạn trực tiếp tốc độ request do ứng dụng tự tạo khi startup; ứng dụng vẫn cần giới hạn connection pool và warmup.

Readiness probe phải phản ánh khả năng nhận traffic thực tế. Nếu Pod báo Ready trước khi cache, connection pool hoặc dữ liệu cần thiết đã sẵn sàng, rollout có thể đưa nhiều Pod mới vào Service cùng lúc và tạo tải đột biến. Nếu readiness quá khắt khe hoặc phụ thuộc vào mọi hệ thống phụ, rollout có thể bị kẹt dù ứng dụng vẫn có thể phục vụ một phần.

`PodDisruptionBudget` bảo vệ một số gián đoạn tự nguyện thông qua Eviction API. PDB không phải cơ chế giới hạn tốc độ RollingUpdate của Deployment; hãy dùng `maxSurge` và `maxUnavailable` để điều khiển rollout của Deployment.

### Điều tiết HPA scale-up

HPA có thể tăng replica khi metric vượt mục tiêu. Nếu scale-up quá nhanh, nhiều Pod mới cùng tải image, mở connection, warm cache và gọi dependency. Kubernetes HPA hỗ trợ `behavior` để giới hạn tốc độ scale và đặt stabilization window.

Ví dụ cấu hình minh họa:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 3
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
      selectPolicy: Min
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 25
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Max
      policies:
        - type: Percent
          value: 20
          periodSeconds: 60
```

Trong ví dụ, scale-up bị giới hạn theo các policy khai báo và `selectPolicy: Min` chọn mức tăng thận trọng hơn trong các policy đang áp dụng. Scale-down có cửa sổ ổn định dài hơn để tránh giảm replica ngay sau một đợt tải ngắn. Các con số chỉ là ví dụ; cần căn cứ vào tốc độ khởi động Pod, capacity cluster và khả năng chịu tải của dependency.

HPA không biết một Pod mới sẽ mở bao nhiêu database connection hoặc tạo bao nhiêu request warmup. Vì vậy, ngoài HPA cần đặt giới hạn connection pool, concurrency và tốc độ warmup ở tầng ứng dụng. Nếu CPU thấp nhưng dependency đã quá tải, metric CPU đơn lẻ có thể khiến HPA tiếp tục scale và làm sự cố nặng hơn.

### Startup probe và readiness cho Pod mới

Startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness probe restart quá sớm. Readiness probe ngăn Pod mới nhận traffic cho đến khi nó có thể phục vụ. Hai probe không tự điều tiết số lượng request mà ứng dụng tạo ra trong lúc khởi động.

Để tránh startup storm:

- Chỉ khởi tạo số connection cần thiết ban đầu; mở rộng pool dần khi tải tăng.
- Giới hạn số tác vụ warmup đồng thời trong mỗi Pod và trên toàn cluster nếu có thể.
- Dùng jitter cho công việc nền, refresh cache và kết nối lại.
- Dùng cache prewarm theo batch thay vì mọi Pod cùng tải toàn bộ dữ liệu.
- Không để readiness thành công trước khi Pod có thể phục vụ an toàn.
- Không dùng liveness để restart Pod chỉ vì một dependency chung đang chậm.

### CronJob và công việc định kỳ

Nhiều CronJob có cùng lịch có thể đồng loạt gọi một API hoặc database. Có thể phân tán lịch chạy, thêm jitter trong ứng dụng hoặc dùng queue để điều phối worker. `concurrencyPolicy: Forbid` ngăn một Job mới chạy đồng thời với Job trước của cùng CronJob; nó không giới hạn concurrency giữa các CronJob khác nhau.

Ví dụ:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-reconcile
spec:
  schedule: "15 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  jobTemplate:
    spec:
      backoffLimit: 3
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: registry.example.com/ops/reconcile:v1.2.0
```

`backoffLimit` giới hạn số lần Job thất bại trước khi Job được xem là thất bại; `activeDeadlineSeconds` giới hạn thời gian hoạt động của Job. `concurrencyPolicy: Forbid` chỉ áp dụng cho các Job do cùng CronJob tạo. Nếu Job cần xử lý theo batch lớn, nên chia nhỏ công việc và giới hạn số worker đồng thời.

## Điều tiết kết nối lại đến database và cache

Khi database phục hồi, hàng trăm Pod có thể đồng thời mở connection pool mới. Nếu mỗi Pod tạo pool tối đa 50 connection và cluster có 100 Pod, database có thể nhận tới 5.000 connection trong thời gian ngắn.

Các biện pháp bảo vệ:

- Đặt giới hạn pool theo Pod và tính tổng trên toàn cluster.
- Mở connection theo nhu cầu thay vì khởi tạo toàn bộ pool ngay khi startup.
- Dùng backoff+jitter cho connection retry.
- Giới hạn số lần reconnect đồng thời và số lần health check truy vấn database.
- Dùng proxy/pooler nếu kiến trúc hỗ trợ và hiểu rõ giới hạn của nó.
- Tách pool cho tác vụ quản trị/health khỏi pool nghiệp vụ để tránh cạn tài nguyên chung.
- Dùng circuit breaker hoặc fail-fast khi database không thể nhận thêm kết nối.

Với cache, TTL giống nhau trên nhiều key có thể làm dữ liệu hết hạn cùng lúc. Có thể thêm jitter vào TTL, dùng stale-while-revalidate, request coalescing hoặc singleflight để chỉ một request nạp lại một key trong khi các request khác dùng kết quả đang có hoặc chờ chung một công việc.

Ví dụ TTL jitter: thay vì mọi Pod đặt TTL đúng 300 giây, ứng dụng chọn TTL trong khoảng 270–330 giây. Việc phân tán thời điểm hết hạn giúp giảm cache stampede. Cần bảo đảm TTL ngẫu nhiên vẫn tuân theo giới hạn freshness của dữ liệu.

## Restart policy và backoff của Kubernetes

Kubernetes có cơ chế restart container khi container kết thúc theo `restartPolicy` của Pod. Các workload do Deployment và StatefulSet quản lý thường dùng `Always`; Job thường dùng `OnFailure` hoặc `Never` theo cách thiết kế. Khi container liên tục thất bại, kubelet áp dụng thời gian backoff giữa các lần restart và container có thể ở trạng thái chờ với lý do `CrashLoopBackOff`.

Backoff của kubelet bảo vệ node khỏi restart container liên tục, nhưng không thay thế retry policy của ứng dụng. Nó cũng không đảm bảo các Pod khác nhau có lịch restart phân tán. Nếu nhiều Pod cùng bị xóa hoặc node cùng khởi động lại, chúng vẫn có thể khởi động gần nhau. Ứng dụng cần jitter và giới hạn kết nối riêng.

Đừng cố dùng liveness probe như bộ retry cho dependency. Nếu database không khả dụng, restart API Pod liên tục có thể làm tất cả replica cùng kết nối lại theo một đợt. Hãy để tiến trình tiếp tục chạy nếu nó còn có thể tự phục hồi, đánh dấu readiness phù hợp và dùng backoff khi kết nối lại.

## Retry cho Job và message consumer

Job có thể dùng `backoffLimit` và `activeDeadlineSeconds` để giới hạn retry cùng tổng thời gian. Tuy nhiên, nếu nhiều Job cùng thất bại do một dependency, chúng có thể cùng retry theo lịch tương tự. Cần thêm jitter trong chương trình, giới hạn parallelism và phân tán lịch khởi chạy.

Với message consumer, nên kiểm soát concurrency, số lần redelivery, backoff và DLQ. Nếu tất cả consumer reconnect cùng lúc sau broker restart, có thể dùng randomized reconnect delay và giới hạn tốc độ tạo connection. Khi broker đã phục hồi, tăng consumer theo từng đợt để tránh tạo thêm tải đột biến.

## Ví dụ chính sách retry ở tầng ứng dụng

Một client gọi dependency có thể dùng cấu hình khái niệm như sau:

```yaml
dependencyClient:
  connectTimeout: 500ms
  requestTimeout: 1500ms
  overallDeadline: 5s
  retry:
    maxAttempts: 3
    baseDelay: 200ms
    maxDelay: 2s
    jitter: full
    retryableErrors:
      - connection-reset
      - timeout
      - http-429
      - http-503
    respectRetryAfter: true
  circuitBreaker:
    failureWindow: 20s
    minimumRequests: 10
    openDuration: 15s
    halfOpenMaxRequests: 2
  concurrency:
    maxInFlight: 40
    queueLimit: 100
```

Đây là cấu hình minh họa, không phải schema Kubernetes hay cấu hình chuẩn của một thư viện cụ thể. `maxAttempts` tính cả lần gọi đầu tiên trong ví dụ này. Tổng thời gian chờ và gọi phải nằm trong `overallDeadline`; nếu không còn đủ thời gian, client dừng retry. Các ngưỡng circuit breaker và concurrency cần được hiệu chỉnh theo năng lực dependency.

## Quan sát retry storm và khởi động đồng loạt

Nếu chỉ theo dõi tỷ lệ request thành công, retry storm có thể bị che khuất: client cuối cùng vẫn thành công nhưng hệ thống đang tạo nhiều request thừa. Cần quan sát cả request gốc và request retry.

Các tín hiệu hữu ích:

| Tín hiệu | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Retry attempts / original requests | Tỷ lệ retry trên lưu lượng gốc. | Tăng nhanh hoặc vượt retry budget. |
| Request rate theo dependency | Tổng tải đến database, registry, broker hoặc API. | Lưu lượng tăng trong khi tỷ lệ thành công giảm. |
| Timeout, 429, 503 và connection reset | Nguyên nhân retry phổ biến. | Tăng đồng thời trên nhiều Pod. |
| Backoff delay distribution | Khoảng chờ thực tế của retry. | Nhiều client có delay tập trung ở cùng thời điểm. |
| Circuit breaker state | Dependency đang được bảo vệ hay cho phép request. | Breaker liên tục mở/đóng hoặc half-open quá nhiều request. |
| Pod creation/startup rate | Tốc độ Pod mới được tạo và sẵn sàng. | Đợt tăng Pod trùng với tải dependency. |
| Database connection count | Số kết nối đang mở và tỷ lệ tạo mới. | Connection tăng vọt sau rollout hoặc node recovery. |
| Queue depth và oldest message age | Mức backlog và tốc độ xử lý. | Queue tăng dù số consumer tăng. |
| Cache miss và regeneration rate | Mức tải do cache hết hạn hoặc cold start. | Nhiều key phổ biến bị nạp lại cùng lúc. |

Log nên ghi request ID, dependency, attempt number, delay, error class và deadline còn lại. Không log token, password hoặc connection string. Metric label cần có cardinality hữu hạn; không đưa request ID hoặc user ID làm label.

## Runbook khi dependency bị quá tải do retry

Khi phát hiện retry storm, mục tiêu đầu tiên là giảm tải và giữ lại năng lực phục vụ thiết yếu:

1. Xác định dependency bị quá tải và nguồn tạo lưu lượng: client retry, Job, CronJob, HPA, rollout hay worker reconnect.
2. Kiểm tra retry ratio, request rate, concurrency, connection count, queue depth và tỷ lệ `429`/`503`.
3. Giảm hoặc tạm dừng nguồn tạo tải không thiết yếu: batch job, warmup, rollout hoặc scale-up quá nhanh.
4. Bật/điều chỉnh rate limit, concurrency limit, circuit breaker và load shedding theo runbook.
5. Bảo đảm client dùng backoff+jitter, deadline và retry budget; tắt retry cho lỗi vĩnh viễn.
6. Khôi phục dependency và tăng tải trở lại theo từng đợt, theo dõi saturation sau mỗi bước.
7. Kiểm tra backlog, xử lý message lỗi/DLQ và đối soát thao tác có tác dụng phụ.
8. Ghi lại nguyên nhân, khoảng thời gian ảnh hưởng và thay đổi cần thực hiện để ngăn lặp lại.

Không tăng replica một cách tự động khi dependency đã là nút thắt. Scale API có thể làm số connection và request đến database tăng thêm. Trước khi scale, cần xác định tầng nào đang thiếu capacity và liệu mở rộng tầng đó có thực sự tăng thông lượng.

## Những sai lầm thường gặp

- Retry ngay lập tức hoặc dùng khoảng chờ cố định cho mọi client.
- Không giới hạn số lần thử hoặc tổng thời gian request.
- Retry lỗi đầu vào, lỗi phân quyền hoặc credential sai.
- Retry ở nhiều tầng mà không chia sẻ deadline và ngân sách.
- Retry thao tác ghi không có idempotency hoặc deduplication.
- Dùng liveness để kiểm tra dependency chung, gây restart đồng loạt.
- Đặt mọi CronJob cùng một thời điểm và cho phép chạy chồng lấn không kiểm soát.
- Scale HPA nhanh hơn khả năng khởi động Pod và capacity của database.
- Dùng PDB như thể nó giới hạn Deployment RollingUpdate.
- Cho mọi Pod warm cache và mở connection pool tối đa ngay khi khởi động.
- Chỉ theo dõi request thành công mà không đo retry attempts và lưu lượng thừa.

## Ghi nhớ

Retry là cơ chế phục hồi cho lỗi tạm thời, nhưng retry không giới hạn có thể biến sự cố nhỏ thành quá tải dây chuyền. Hãy dùng exponential backoff có cap, jitter, max attempts, per-attempt timeout, overall deadline và retry budget. Chỉ retry lỗi có khả năng hồi phục; với thao tác ghi, cần idempotency hoặc cơ chế chống trùng.

Để tránh khởi động đồng loạt, điều tiết Deployment bằng `maxSurge`/`maxUnavailable`, giới hạn HPA scale-up, phân tán CronJob, kiểm soát connection pool và warmup, đồng thời dùng readiness đúng ngữ nghĩa. Circuit breaker, bulkhead, rate limit, bounded queue và load shedding giúp bảo vệ dependency khi tải vượt năng lực. Theo dõi retry ratio và startup rate để phát hiện khuếch đại lỗi sớm, rồi phục hồi lưu lượng theo từng đợt.
