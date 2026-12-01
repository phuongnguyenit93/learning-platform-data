# Phân biệt quá tải, giới hạn tốc độ và từ chối có chủ đích

Trong chương **Dịch vụ và API** của `DEVOPS_ALERTING_STRATEGY`, bài học này giúp xác định vì sao một API không tiếp nhận hoặc không hoàn tất yêu cầu, rồi chuyển nguyên nhân đó thành tín hiệu vận hành có thể hành động. Mục tiêu của module là thiết kế cảnh báo dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, một phản hồi HTTP thất bại cần được phân loại trước khi tạo cảnh báo: hệ thống có thể đang thiếu năng lực xử lý, khách hàng có thể đã dùng hết hạn mức, hoặc dịch vụ có thể đang chủ động từ chối một yêu cầu theo quy tắc.

Ba tình huống này có thể tạo ra mã trạng thái giống nhau, nhưng cần cách xử lý và người nhận cảnh báo khác nhau. Nếu gộp tất cả thành “API lỗi”, đội trực sẽ nhận nhiều cảnh báo nhiễu, có thể tăng hạn mức sai lúc, hoặc bỏ qua một lỗi chính sách đang chặn nhầm người dùng.

## Mục tiêu học tập

Sau bài học, người vận hành có thể:

- Phân biệt quá tải ở cấp dịch vụ, giới hạn tốc độ theo hạn mức và từ chối theo quy tắc nghiệp vụ hoặc bảo vệ.
- Dùng reason code, phạm vi ảnh hưởng, độ trễ, hàng đợi và mức bão hòa để xác định nguyên nhân thay vì suy luận chỉ từ HTTP status.
- Quyết định trường hợp nào ảnh hưởng SLI/SLO, trường hợp nào cần page, ticket hoặc chỉ theo dõi.
- Thiết kế metric có nhãn nguyên nhân ổn định, giảm nhiễu bằng grouping và inhibition, rồi định tuyến đến đúng đội phụ trách.
- Dùng runbook và kiểm thử staging để xác nhận toàn bộ đường truyền từ phản hồi API đến người trực.

## 1. Ba loại kết quả cần phân biệt

### Quá tải (overload)

Quá tải xảy ra khi năng lực xử lý hiện có không đáp ứng được lượng công việc hoặc độ phức tạp của công việc đến. Nguyên nhân có thể là lưu lượng tăng đột biến, một truy vấn chậm, pool kết nối cạn, CPU hoặc bộ nhớ bão hòa, hàng đợi tăng liên tục, hay một dịch vụ phụ thuộc bị chậm. Quá tải không nhất thiết có nghĩa toàn bộ máy chủ đều dùng hết CPU: một pool thread, connection pool hoặc giới hạn đồng thời có thể cạn trong khi CPU vẫn thấp.

Các dấu hiệu thường đi cùng nhau:

- Độ trễ p95/p99 tăng, timeout hoặc lỗi 5xx tăng trên nhiều khách hàng hay nhiều route.
- Queue depth, queue wait time, số request đang xử lý hoặc số kết nối đang dùng tăng và không trở về mức bình thường.
- Một hay nhiều tài nguyên tiến gần giới hạn: CPU, memory, worker, thread, connection pool, file descriptor hoặc năng lực của dependency.
- Retry từ client làm lưu lượng hiệu dụng tăng thêm, khiến hệ thống càng khó phục hồi.

Quá tải thường biểu hiện bằng `503 Service Unavailable`, `504 Gateway Timeout` hoặc timeout ở tầng mạng. Một số hệ thống dùng `429` cho admission control hoặc load shedding. Do đó, mã phản hồi không đủ để kết luận đây là rate limiting; cần xem lý do từ chối và tín hiệu sức khỏe tại thời điểm đó.

### Giới hạn tốc độ (rate limiting)

Rate limiting là cơ chế kiểm soát số yêu cầu hoặc mức tiêu thụ tài nguyên của một chủ thể trong một khoảng thời gian. Chủ thể có thể là API key, tenant, tài khoản, địa chỉ IP, route hoặc nhóm gói dịch vụ. Mục đích là thực thi quota đã công bố, bảo vệ công bằng giữa khách hàng hoặc ngăn một client chiếm hết năng lực chung.

Ví dụ, tenant A được phép gửi 100 yêu cầu mỗi phút. Khi tenant A vượt hạn mức, gateway từ chối phần yêu cầu vượt mức trong khi các tenant khác vẫn được phục vụ bình thường. Đây là kết quả đúng theo chính sách nếu hạn mức và cách tính quota được cấu hình chính xác.

Rate limiter có thể dùng token bucket, fixed window, sliding window hoặc giới hạn số yêu cầu đồng thời. Token bucket cho phép một burst có giới hạn; fixed window dễ có hiện tượng dồn yêu cầu ở ranh giới hai cửa sổ; sliding window làm mượt cách tính theo thời gian. Khi điều tra, cần biết thuật toán, phạm vi quota, nơi thực thi và thời điểm reset.

Phản hồi phổ biến là `429 Too Many Requests`, thường kèm `Retry-After` hoặc header quota còn lại/reset. Client nên tôn trọng thời gian chờ, dùng exponential backoff có jitter và giới hạn số lần retry. Retry ngay lập tức hoặc retry đồng loạt có thể tạo thêm tải và biến một tình huống quota bình thường thành sự cố.

Rate limiting là một dạng từ chối có chủ đích ở tầng kỹ thuật, nhưng cần được theo dõi riêng vì nguyên nhân, hợp đồng API và đội xử lý của nó khác với từ chối nghiệp vụ hay bảo mật.

### Từ chối có chủ đích (intentional rejection)

Đây là trường hợp dịch vụ đã đánh giá yêu cầu và quyết định không thực hiện vì một quy tắc hoặc trạng thái cụ thể. Quyết định có thể hoàn toàn đúng và không cho thấy dịch vụ thiếu năng lực xử lý.

Ví dụ:

- `400` hoặc `422`: dữ liệu đầu vào không hợp lệ hoặc không thỏa điều kiện nghiệp vụ.
- `401` hoặc `403`: thiếu xác thực, không đủ quyền, tài khoản bị khóa hoặc chính sách bảo mật từ chối.
- `409`: xung đột trạng thái, chẳng hạn đơn hàng đã được xử lý.
- Từ chối do tính năng đang tắt, cửa sổ bảo trì hoặc một quy tắc kinh doanh không cho phép thao tác.
- Circuit breaker đang mở và chủ động từ chối gọi dependency để tránh làm tình trạng xấu thêm.

Nhóm cuối cần được chú ý: circuit breaker hoặc admission guard có thể trả `503`, nhưng quyết định từ chối là có chủ đích. Nguyên nhân gốc có thể là dependency đang quá tải hoặc mất kết nối. Hãy ghi nhận `rejection_reason=circuit_open` và dependency liên quan; đừng phân loại mọi phản hồi `503` thành lỗi xử lý tại chính API nhận request.

Từ chối nghiệp vụ, xác thực hoặc kiểm tra dữ liệu thường là hành vi bình thường. Nó chỉ trở thành vấn đề vận hành khi tỷ lệ tăng bất thường, chính sách bị cấu hình sai, một dependency xác thực gặp lỗi, hoặc người dùng hợp lệ bị chặn trên diện rộng.

## 2. Bảng so sánh nhanh

| Tiêu chí | Quá tải | Rate limiting | Từ chối theo quy tắc |
|---|---|---|---|
| Điều kiện kích hoạt | Năng lực xử lý hoặc dependency không đáp ứng tải | Chủ thể vượt quota hoặc giới hạn đã cấu hình | Yêu cầu không thỏa quy tắc, quyền hoặc trạng thái |
| Phạm vi thường gặp | Nhiều client, route, instance hoặc một dependency dùng chung | Một client, tenant, key, IP hoặc nhóm quota | Một nhóm yêu cầu theo trạng thái hoặc chính sách |
| Dấu hiệu sức khỏe | Latency, timeout, queue hoặc saturation xấu đi | Tài nguyên dịch vụ thường vẫn khỏe; một quota bị chạm | Thường không có dấu hiệu saturation |
| Mã HTTP thường gặp | 503, 504, timeout; đôi khi 429 khi load shedding | 429 | 400, 401, 403, 409, 422; có thể 503 với guardrail |
| Hành động đầu tiên | Giảm tải an toàn, tìm bottleneck hoặc dependency | Kiểm tra quota, client và chính sách retry | Kiểm tra reason code, quyền, trạng thái và quy tắc |
| Đội thường nhận | Đội sở hữu dịch vụ hoặc dependency | Đội API gateway/platform hoặc đội quản lý quota | Đội sở hữu nghiệp vụ, identity hoặc security tùy nguyên nhân |

Các cột “thường gặp” chỉ là gợi ý. Một API có thể dùng mã HTTP khác nhau theo hợp đồng, và cùng một mã có thể đại diện cho nhiều nguyên nhân. Hệ thống cần phát ra lý do từ chối có cấu trúc để người trực xác minh được quyết định đã xảy ra ở đâu và vì sao.

## 3. Quy trình phân loại khi điều tra

Thực hiện theo thứ tự sau để tránh kết luận vội từ một dashboard hoặc một mã trạng thái.

1. **Đọc reason code tại điểm từ chối.** Kiểm tra response body có mã lỗi ổn định không, gateway hay ứng dụng đã từ chối, và trace/span ghi nhận thành phần quyết định. Các giá trị có thể gồm `overload`, `rate_limit`, `business_rule`, `authentication`, `authorization`, `validation`, `circuit_open` hoặc `maintenance`.
2. **Xác định phạm vi.** Lỗi chỉ xảy ra với một API key/tenant, một route, một vùng, một phiên bản hay đồng thời trên nhiều khách hàng? Tập trung vào một tenant thường gợi ý quota hoặc chính sách; nhiều tenant cùng bị ảnh hưởng gợi ý dịch vụ hoặc dependency dùng chung.
3. **Đối chiếu sức khỏe dịch vụ.** Xem latency p95/p99, tỷ lệ timeout/5xx, queue depth, queue wait, in-flight requests, CPU, memory, worker và connection pool. Một metric đơn lẻ không đủ; tìm các tín hiệu cùng thay đổi theo thời gian.
4. **Kiểm tra chính sách có hiệu lực.** Xác nhận quota áp dụng, gói dịch vụ, cửa sổ reset, trạng thái tài khoản, quyền, feature flag và phiên bản cấu hình. So sánh với hợp đồng API và thay đổi triển khai gần nhất.
5. **Theo một request mẫu qua log và trace.** Dùng correlation ID hoặc trace ID để biết request đi qua gateway, limiter, ứng dụng và dependency nào. Không đưa token, thông tin xác thực hay dữ liệu cá nhân vào nhãn metric hoặc log không được bảo vệ.
6. **Phân loại nguyên nhân gốc và tác động riêng.** Một circuit breaker có thể chủ động từ chối vì payment service đang quá tải. Ghi nhận guardrail là cơ chế trực tiếp, dependency quá tải là nguyên nhân gốc, và số yêu cầu người dùng bị ảnh hưởng là tác động.

### Cây quyết định

```mermaid
flowchart TD
    A[API từ chối hoặc không hoàn tất request] --> B{Có reason code đáng tin cậy?}
    B -->|Có| C{Reason là quota?}
    C -->|Có| D[Rate limiting]
    C -->|Không| E{Reason là rule, quyền hoặc trạng thái?}
    E -->|Có| F[Từ chối có chủ đích]
    E -->|Không| G{Guardrail hoặc circuit breaker?}
    G -->|Có| H[Kiểm tra dependency và điều kiện mở guardrail]
    G -->|Không| I[Đối chiếu sức khỏe và trace]
    B -->|Không| I
    I --> J{Latency, queue, timeout hoặc saturation xấu đi?}
    J -->|Có| K[Điều tra quá tải hoặc dependency]
    J -->|Không| L[Kiểm tra quota, rule và cấu hình tại điểm từ chối]
    D --> M[Đánh giá cohort bị ảnh hưởng và quota]
    F --> N[Đánh giá tỷ lệ từ chối sai hoặc thay đổi chính sách]
    H --> O[Phân biệt guardrail với nguyên nhân gốc]
```

Nếu thiếu reason code, hãy xem kết luận là tạm thời và bổ sung telemetry. Không dùng một ngưỡng CPU hay một status code để tự động phân loại mọi request.

## 4. Thiết kế telemetry để giải thích được quyết định

### Chuẩn hóa lý do từ chối

Mỗi request nên có kết quả cuối cùng và lý do từ chối có thể truy vấn. Một bộ taxonomy tối thiểu:

| Trường | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `outcome` | `accepted`, `rejected`, `failed` | Kết quả xử lý ở góc nhìn API |
| `rejection_reason` | `overload`, `rate_limit`, `business_rule`, `authorization`, `circuit_open` | Lý do trực tiếp tại điểm quyết định |
| `enforcement_point` | `gateway`, `application`, `dependency_guard` | Thành phần thực thi quyết định |
| `slo_outcome` | `good`, `bad`, `excluded` | Cách request được tính theo định nghĩa SLI |
| `route` | `/v1/orders/{orderId}` | Route template, không phải URL chứa ID thực |

Hãy dùng cùng một taxonomy giữa gateway, ứng dụng, dashboard và cảnh báo. Ví dụ, đừng để gateway ghi `quota_exceeded`, ứng dụng ghi `too_many` và dashboard lại gom cả hai thành `server_error`; sự không nhất quán làm sai tỷ lệ và gây khó cho runbook.

### Metric, log và trace

Một counter tổng hợp có thể có dạng:

```text
api_requests_total{
  service="orders-api",
  route="/v1/orders",
  outcome="rejected",
  rejection_reason="rate_limit",
  enforcement_point="gateway",
  region="ap-southeast-1"
}
```

Đây là ví dụ về schema; tên metric và label cần khớp với hệ thống thực tế. Nên thu thập thêm request rate, latency histogram, timeout, số request đang xử lý, queue depth/wait, tài nguyên bão hòa, số lần circuit breaker chuyển trạng thái và tỷ lệ thành công của dependency.

Trong log có cấu trúc và trace, lưu các thuộc tính đủ để điều tra như `rejection.reason`, `limit.name`, `limit.scope`, `retry_after`, `dependency.name`, `policy.version` và correlation ID. Chỉ ghi thông tin định danh khách hàng ở nơi có kiểm soát truy cập và chính sách lưu trữ phù hợp.

Không dùng `user_id`, API key, request ID, địa chỉ IP hoặc tenant ID làm label metric có cardinality cao. Những giá trị đó có thể tạo hàng triệu chuỗi thời gian và làm chính hệ thống giám sát quá tải. Dùng label có tập giá trị giới hạn như service, environment, region, route template, status class, rejection reason và plan tier; khi cần tìm tenant cụ thể, truy vấn log hoặc hệ thống phân tích có kiểm soát.

### Ví dụ truy vấn PromQL

Các truy vấn dưới đây minh họa cách đọc metric; tên metric và label cần được thay bằng schema đã triển khai.

Đếm tốc độ từ chối do quá tải theo dịch vụ và vùng:

```promql
sum by (service, region) (
  rate(api_requests_total{rejection_reason="overload"}[5m])
)
```

Tính tỷ lệ request bị rate limit theo route:

```promql
sum by (service, route) (
  rate(api_requests_total{rejection_reason="rate_limit"}[5m])
)
/
clamp_min(
  sum by (service, route) (rate(api_requests_total[5m])),
  1e-9
)
```

Đo tỷ lệ sự kiện xấu theo định nghĩa SLI:

```promql
sum by (service, region) (
  rate(api_requests_total{slo_outcome="bad"}[5m])
)
/
clamp_min(
  sum by (service, region) (rate(api_requests_total[5m])),
  1e-9
)
```

Truy vấn tỷ lệ chỉ có ý nghĩa khi mọi request thuộc mẫu số được instrument nhất quán. Nếu request bị gateway từ chối trước khi vào ứng dụng, hãy bảo đảm metric ở gateway vẫn được đưa vào nguồn dữ liệu tổng hợp; nếu không, dashboard có thể bỏ sót chính những request bị từ chối.

## 5. Gắn phân loại với SLI, SLO và mức độ ảnh hưởng

Định nghĩa SLI trước khi đặt ngưỡng cảnh báo. Với một API, SLI có thể đo tỷ lệ request hợp lệ được xử lý thành công trong giới hạn latency đã cam kết. Cần mô tả rõ “request hợp lệ”, “được chấp nhận xử lý” và những loại từ chối nào được loại khỏi mẫu số.

- **Quá tải:** thường là sự kiện xấu nếu request thuộc phạm vi dịch vụ cam kết nhưng bị timeout, lỗi hoặc từ chối do thiếu năng lực. Khi load shedding được bật, cần tính phần yêu cầu người dùng bị từ chối vào SLI theo đúng hợp đồng dịch vụ; việc bảo vệ hệ thống không làm mất đi tác động tới người dùng.
- **Rate limiting:** nếu khách hàng đã vượt quota được công bố, phản hồi 429 có thể được phân loại `excluded` khỏi SLO availability của dịch vụ. Tuy vậy, phải theo dõi riêng tỷ lệ 429 theo nhóm khách hàng và route. Nếu quota áp dụng sai, giới hạn thay đổi ngoài dự kiến hoặc khách hàng hợp lệ bị chặn, đó có thể là sự kiện xấu.
- **Từ chối theo quy tắc:** lỗi đầu vào, thiếu quyền hoặc xung đột nghiệp vụ thường không phải lỗi availability của API. Nhưng nếu một bản phát hành khiến mọi người dùng hợp lệ nhận 403, hoặc identity provider không xác minh được token, tác động cần được tính và cảnh báo theo SLO phù hợp.
- **Circuit breaker/maintenance:** xác định liệu request bị từ chối có thuộc cam kết của dịch vụ hay không, đồng thời theo dõi sức khỏe dependency và tỷ lệ fallback. Không loại toàn bộ các phản hồi 503 khỏi SLI chỉ vì chúng do một guardrail phát ra.

Tránh quy tắc đơn giản như “mọi 4xx đều không tính SLO” hoặc “mọi 5xx đều tính SLO”. Hãy ghi rõ điều kiện phân loại trong tài liệu SLI, triển khai cùng một logic ở telemetry và kiểm tra bằng request mẫu. Nếu API phục vụ một hành trình người dùng có quota, có thể cần hai chỉ số: availability của dịch vụ trong phạm vi cam kết và tỷ lệ yêu cầu khách hàng thực sự hoàn tất, bao gồm cả các lần bị quota chặn.

## 6. Thiết kế cảnh báo có thể hành động

### Cảnh báo quá tải

Ưu tiên cảnh báo khi có tác động người dùng hoặc SLO đang tiêu thụ error budget nhanh. Kết hợp các tín hiệu:

- Burn rate của SLO tăng trong các cửa sổ ngắn và dài phù hợp với chính sách paging.
- Tỷ lệ timeout, lỗi hoặc từ chối do overload tăng và kéo dài.
- Latency p95/p99 cùng queue depth, queue wait hoặc saturation tăng.
- Nhiều route/tenant bị ảnh hưởng hoặc dependency dùng chung có dấu hiệu suy giảm.

Saturation đơn lẻ có thể là cảnh báo sớm mức thấp nếu chưa có tác động. Khi latency và lỗi tăng cùng saturation, mức độ ưu tiên cao hơn. Tránh page chỉ vì CPU chạm một con số trong vài giây nếu dịch vụ vẫn đáp ứng SLO và không có dấu hiệu hàng đợi tăng.

### Cảnh báo rate limiting

Không page cho từng tenant vượt quota đúng hợp đồng. Có thể ghi nhận trong dashboard, gửi thông tin sử dụng quota hoặc tạo ticket chăm sóc khách hàng theo chính sách sản phẩm.

Tạo cảnh báo khi có dấu hiệu lỗi vận hành, chẳng hạn:

- 429 tăng đột ngột trên nhiều tenant hoặc nhiều plan tier cùng lúc.
- Một thay đổi cấu hình khiến quota của nhóm khách hàng hợp lệ giảm bất thường.
- Gateway áp dụng sai key, scope, cửa sổ reset hoặc giới hạn burst.
- 429 tăng trong khi lưu lượng nằm trong quota đã công bố, hoặc header quota/reset không khớp chính sách.

Đính kèm cohort bị ảnh hưởng, route, phiên bản policy, enforcement point và tỷ lệ 429 so với baseline. Nếu chỉ một tenant vượt hạn mức trong khi các tenant khác bình thường, định tuyến theo quy trình quota/customer support thay vì đánh thức toàn bộ đội trực dịch vụ.

### Cảnh báo từ chối có chủ đích

Tách theo reason code. Validation hoặc business rejection ở mức nền thường chỉ cần dashboard. Tỷ lệ 401 tăng có thể là client gửi token sai; nhưng nếu nhiều client hợp lệ đồng loạt thất bại, hãy kiểm tra identity provider, chứng thư, key rotation hoặc thay đổi xác thực. Tỷ lệ 403 tăng sau một lần thay policy có thể cho thấy quyền bị cấu hình sai. Tỷ lệ `circuit_open` tăng cần xem trạng thái dependency và tác động của fallback.

Cảnh báo nên nêu rõ điều kiện khiến người trực cần hành động, ví dụ “tỷ lệ request hợp lệ bị 403 tăng trên nhiều tenant sau phiên bản policy mới”, thay vì “403 tăng”. Nếu sự kiện liên quan bảo mật, chuyển đến đội security theo quy trình incident tương ứng; không làm mất tín hiệu bảo mật bằng cách gom tất cả vào cảnh báo availability.

### Chọn ngưỡng và thời gian duy trì

Không có một ngưỡng 429, CPU hay queue depth đúng cho mọi API. Chọn ngưỡng từ SLO, lưu lượng nền, độ biến thiên theo giờ, khả năng chịu tải, quota đã công bố và thời gian phục hồi. Dùng cửa sổ đủ dài để bỏ qua dao động ngắn nhưng đủ nhanh để còn thời gian xử lý. Với sự cố SLO, cân nhắc multi-window/multi-burn-rate alert để vừa phát hiện sự cố nghiêm trọng nhanh vừa tránh page vì một spike nhỏ.

Mỗi rule nên có:

- `service`, `environment`, `region`, `severity` và `cause` có giá trị ổn định.
- Điều kiện và thời gian `for` đã được kiểm tra với dữ liệu lịch sử hoặc staging.
- Mô tả phạm vi ảnh hưởng, dashboard liên quan và runbook cụ thể.
- Owner hoặc route nhận cảnh báo; ngưỡng ticket và page được phân biệt rõ.

## 7. Grouping, inhibition và định tuyến

### Grouping để giảm thông báo trùng

Group các cảnh báo cùng nguyên nhân ở mức hợp lý, ví dụ theo `alertname`, `service`, `environment` và `region`. Với một đợt quá tải, hàng loạt route có thể cùng phát cảnh báo latency, timeout và queue. Group giúp người trực nhận một thông báo tổng hợp có danh sách route bị ảnh hưởng thay vì một thông báo riêng cho từng request hoặc tenant.

Không group theo request ID, user ID hoặc API key. Chỉ đưa `route` vào khóa group khi các route có owner hoặc cách xử lý thực sự khác nhau; nếu không, một sự cố trên nhiều route sẽ bị chia thành quá nhiều nhóm.

### Inhibition để ẩn triệu chứng trùng lặp

Inhibition có thể tạm ngăn cảnh báo triệu chứng cấp thấp khi một cảnh báo nguyên nhân gốc đã firing. Ví dụ, khi dependency payment được xác nhận mất kết nối, các cảnh báo timeout của từng route gọi payment có thể bị inhibit để tránh thông báo lặp.

Giữ lại cảnh báo tác động người dùng hoặc SLO burn nếu nó cung cấp thông tin độc lập cần thiết cho quyết định. Inhibition không được che mất mức độ ảnh hưởng, và phải có điều kiện khớp chặt như cùng service, environment, region hoặc dependency. Sau khi cấu hình, kiểm tra cả trường hợp root-cause alert không firing để bảo đảm cảnh báo triệu chứng vẫn hoạt động.

### Ma trận định tuyến tham khảo

| Loại tín hiệu | Người nhận chính | Mức xử lý gợi ý |
|---|---|---|
| Overload kèm SLO burn hoặc ảnh hưởng rộng | On-call của service; thêm đội platform/dependency khi có bằng chứng | Page |
| Saturation tăng nhưng chưa ảnh hưởng người dùng | Đội sở hữu service hoặc capacity | Ticket/cảnh báo mức thấp |
| 429 đúng quota của một tenant | Dashboard/quy trình quản lý quota hoặc customer support | Theo dõi, không page |
| 429 tăng bất thường do policy/gateway | Đội API gateway/platform và owner của policy | Page hoặc ticket theo phạm vi ảnh hưởng |
| Business rejection tăng bất thường | Đội sở hữu nghiệp vụ | Ticket hoặc incident theo tác động |
| Lỗi xác thực/phân quyền diện rộng | Đội identity; security tham gia khi có tín hiệu rủi ro | Page theo SLO hoặc quy trình security |
| Circuit breaker mở do dependency | Owner của dependency và service bị ảnh hưởng | Page nếu ảnh hưởng người dùng/SLO |

Tên đội và mức severity cần ánh xạ theo sơ đồ trực thực tế. Cảnh báo phải đến đúng người có quyền kiểm tra quota, thay đổi policy, phục hồi dependency hoặc điều chỉnh năng lực.

## 8. Runbook điều tra và xử lý

Khi nhận cảnh báo, người trực có thể dùng trình tự sau:

1. **Xác nhận tác động:** kiểm tra SLO burn, số request lỗi, latency, route, region, tenant tier và thời điểm bắt đầu. Xác định khách hàng nào bị ảnh hưởng trên dashboard/log có quyền truy cập phù hợp.
2. **Phân loại nguyên nhân trực tiếp:** xem `rejection_reason`, `enforcement_point`, HTTP status, response header và trace mẫu. Nếu thiếu reason code, ghi nhận độ không chắc chắn và truy vấn thêm log/trace.
3. **Nếu là overload:** kiểm tra queue, worker, connection pool, CPU/memory, dependency latency và retry rate. Xác định bottleneck trước khi tăng replica hoặc tài nguyên. Giảm tải bằng biện pháp đã được phê duyệt như giới hạn concurrency, tạm dừng job nền, shed tải ưu tiên thấp hoặc rollback thay đổi gây tải. Bảo đảm retry có backoff và jitter.
4. **Nếu là rate limiting:** xác nhận quota, scope, cửa sổ thời gian, burst, key mapping và phiên bản policy. So sánh số request với quota công bố. Chỉ điều chỉnh quota sau khi xác minh quyền hạn và tác động tới năng lực dùng chung; thông báo rõ `Retry-After` và hướng dẫn client sửa retry nếu cần.
5. **Nếu là từ chối theo quy tắc:** kiểm tra policy/feature flag, trạng thái tài khoản, quyền, dữ liệu đầu vào và thay đổi gần nhất. Với lỗi xác thực diện rộng, kiểm tra identity provider, JWKS/key rotation và đồng bộ thời gian. Với circuit breaker, kiểm tra dependency, ngưỡng mở, số lần probe và điều kiện đóng lại.
6. **Giảm thiểu và xác nhận:** áp dụng thay đổi nhỏ nhất có thể đảo ngược, theo dõi tỷ lệ request hợp lệ thành công, latency và tỷ lệ từ chối theo từng reason. Xác nhận SLO phục hồi và không tạo thêm rủi ro cho tenant khác.
7. **Ghi nhận bài học:** lưu thời điểm, phạm vi, nguyên nhân gốc, cơ chế từ chối, thay đổi đã thực hiện và khoảng thời gian người dùng bị ảnh hưởng. Cập nhật runbook hoặc taxonomy nếu đội trực không thể phân loại nhanh.

Không tăng quota trên diện rộng chỉ để làm giảm 429; việc đó có thể đưa hệ thống vào quá tải. Không tắt xác thực, authorization hoặc circuit breaker để “làm hết lỗi” khi chưa hiểu tác động. Không retry vô hạn một request đã bị từ chối theo quota hoặc business rule.

## 9. Ví dụ thực tế: API tạo đơn hàng

Giả sử `orders-api` nhận `POST /v1/orders` qua API gateway và gọi inventory cùng payment.

**Tình huống A — một tenant vượt quota:** tenant A gửi 150 request/phút trong khi quota là 100. Gateway trả 429 cho phần vượt mức, có `Retry-After`; CPU, queue và latency của orders-api vẫn bình thường, tenant B/C không bị ảnh hưởng. Phân loại `rate_limit`, kiểm tra quota và hướng dẫn client giảm tốc độ. Không page on-call nếu đây là hành vi đúng hợp đồng.

**Tình huống B — hệ thống quá tải:** chiến dịch bán hàng làm lưu lượng hợp lệ tăng mạnh. Queue của orders-api tăng liên tục, p99 tăng từ 300 ms lên 4 giây, connection pool tới inventory cạn và nhiều tenant nhận timeout/503. Phân loại overload ở service/dependency; nếu SLO burn vượt ngưỡng thì page service owner và đội inventory/platform. Có thể cần shed tải có kiểm soát, giới hạn concurrency hoặc khôi phục dependency.

**Tình huống C — từ chối theo nghiệp vụ:** đơn hàng đã được tạo trước đó nên API trả 409 để tránh tạo trùng. Đây là kết quả đúng; không cần page. Nếu sau một lần triển khai, 409 tăng mạnh do idempotency key bị tính sai và người dùng không thể hoàn tất đơn hàng, hãy mở ticket/incident cho đội orders với ví dụ trace và phiên bản triển khai.

**Tình huống D — guardrail do dependency:** payment chậm khiến circuit breaker mở; orders-api trả 503 nhanh cho các yêu cầu cần thanh toán. Phân loại cơ chế trực tiếp là `circuit_open`, kiểm tra payment là nguyên nhân gốc và đo số đơn hàng bị ảnh hưởng. Cảnh báo cần đến owner payment cùng owner orders; giữ cảnh báo SLO nếu hành trình mua hàng bị gián đoạn.

Các ví dụ cho thấy cùng một API có thể trả 409, 429 hoặc 503 mà mức độ nghiêm trọng khác nhau. Reason code, phạm vi, sức khỏe hệ thống và hợp đồng dịch vụ mới quyết định hành động.

## 10. Kiểm thử đường truyền cảnh báo

Kiểm thử không chỉ xác nhận biểu thức metric đúng. Cần chứng minh một tình huống tạo đúng telemetry, đúng phân loại SLI, đúng alert, đúng nhóm, đúng người nhận và đúng runbook.

Trong môi trường staging hoặc môi trường thử nghiệm có giới hạn:

1. Gửi request hợp lệ trong quota và xác nhận `outcome=accepted`, SLI được tính đúng.
2. Vượt quota bằng test key/tenant được cấp riêng; xác nhận 429, reason `rate_limit`, header retry/quota chính xác và không phát page khi policy hoạt động bình thường.
3. Tạo tải có kiểm soát hoặc mô phỏng saturation trong staging; xác nhận queue/latency/overload metric tăng và cảnh báo overload được kích hoạt theo thời gian dự kiến.
4. Gửi request sai dữ liệu, thiếu quyền hoặc xung đột nghiệp vụ; xác nhận từng reason code được ghi đúng và không bị gom thành overload.
5. Mô phỏng circuit breaker mở; xác nhận trace chỉ ra dependency, cảnh báo được route đến owner phù hợp và inhibition chỉ ẩn các triệu chứng trùng lặp.
6. Kiểm tra thông báo đến đúng kênh/đội trực, có dashboard và runbook, có thể acknowledge và tự resolve khi điều kiện hồi phục.
7. Kiểm tra negative case: một tenant vượt quota đơn lẻ không page; một request validation lỗi không tạo incident; cảnh báo triệu chứng vẫn xuất hiện khi root-cause alert không hoạt động.

Không tạo tải gây quá tải trên production chỉ để thử cảnh báo. Nếu cần kiểm thử production, dùng synthetic canary hoặc cơ chế fault injection đã được phê duyệt, giới hạn phạm vi và có điều kiện dừng tự động. Sau mỗi thay đổi threshold, label, grouping hoặc inhibition, chạy lại các ca liên quan để tránh vô tình làm mất cảnh báo.

## 11. Lỗi thiết kế thường gặp

- **Dựa vào status code để phân loại:** 429 có thể là quota hoặc load shedding; 503 có thể do quá tải, bảo trì hoặc circuit breaker. Bổ sung reason code và enforcement point.
- **Page mọi 4xx/429:** tạo nhiễu từ lỗi client hoặc quota bình thường. Theo dõi tỷ lệ theo cohort và cảnh báo khi có dấu hiệu chính sách sai hoặc ảnh hưởng rộng.
- **Bỏ mọi 4xx khỏi SLI:** có thể che lỗi xác thực/phân quyền diện rộng hoặc thay đổi nghiệp vụ làm người dùng hợp lệ không thể hoàn tất thao tác. Phân loại theo hợp đồng và hành trình người dùng.
- **Chỉ nhìn CPU:** pool kết nối, queue, worker hoặc dependency có thể bão hòa trước CPU. Theo dõi các giới hạn thực sự của đường xử lý.
- **Dùng tenant ID làm label:** cardinality tăng nhanh và có thể làm hỏng hệ thống metrics. Dùng plan tier hoặc nhóm bounded; điều tra tenant bằng log có kiểm soát.
- **Tắt limiter khi có nhiều 429:** có thể biến một vấn đề quota thành quá tải diện rộng. Xác minh cấu hình, năng lực và phạm vi trước khi điều chỉnh.
- **Inhibit cả cảnh báo SLO:** làm mất tín hiệu tác động người dùng khi root cause đã được phát hiện. Chỉ inhibit cảnh báo triệu chứng trùng lặp; giữ thông tin tác động cần thiết.
- **Không thử negative case:** rule có thể page vì hành vi bình thường hoặc bị inhibition che mất khi cần. Kiểm tra cả tình huống phải cảnh báo và không phải cảnh báo.

## 12. Checklist trước khi đưa cảnh báo vào vận hành

- [ ] API phát ra reason code ổn định cho overload, rate limit, business/policy rejection và guardrail.
- [ ] Metric bao gồm cả request bị gateway từ chối trước khi vào ứng dụng.
- [ ] Label dùng route template và tập giá trị giới hạn; không có ID hoặc secret cardinality cao.
- [ ] Định nghĩa SLI/SLO ghi rõ loại request được tính, loại được loại trừ và lý do.
- [ ] Cảnh báo overload gắn với SLO/user impact và có tín hiệu queue, latency hoặc saturation hỗ trợ.
- [ ] Rate limit bình thường không page; thay đổi quota sai hoặc 429 diện rộng có đường cảnh báo rõ.
- [ ] Từ chối nghiệp vụ, identity, security và circuit breaker có owner/route phù hợp.
- [ ] Grouping gom đúng sự cố; inhibition không che cảnh báo tác động người dùng.
- [ ] Mỗi alert có severity, owner, dashboard, runbook và điều kiện phục hồi.
- [ ] Các ca staging đã xác nhận trigger, route, acknowledge, resolve và negative case.

Khi ba loại kết quả được phân loại nhất quán, đội vận hành có thể nhìn thấy sự khác biệt giữa “dịch vụ không đủ sức xử lý”, “client đã chạm hạn mức” và “dịch vụ từ chối theo quy tắc”. Sự khác biệt đó giúp cảnh báo phản ánh đúng tác động, giảm thông báo không cần thiết và đưa sự cố đến người có thể xử lý nguyên nhân.
