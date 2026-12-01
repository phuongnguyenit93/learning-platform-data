# Xác minh hạn mức, quota và hành vi khi bị giới hạn yêu cầu

Một dịch vụ production thường phụ thuộc vào API, SaaS, cloud service hoặc nền tảng dữ liệu của nhà cung cấp. Tích hợp có thể hoạt động tốt trong kiểm thử nhưng bắt đầu lỗi khi tải tăng, một batch chạy đồng thời, quota tháng gần cạn hoặc nhà cung cấp thay đổi chính sách giới hạn. Nếu client retry mọi lỗi ngay lập tức, một giới hạn tạm thời có thể biến thành retry storm, làm tăng chi phí và kéo dài sự cố.

Trước khi đưa tích hợp vào production, nhóm cần xác minh **rate limit, quota, concurrency limit, burst allowance, cửa sổ reset và hành vi khi bị từ chối**. Cần biết giới hạn áp dụng ở cấp nào, cách nhà cung cấp báo hiệu, request nào có thể retry, thời gian chờ bao lâu, dữ liệu nào được tính vào quota và cách vận hành khi giới hạn bị chạm. Các thông tin này phải được kiểm tra từ tài liệu hợp đồng/API, cấu hình tài khoản và thử nghiệm có kiểm soát.

Trong Operational Readiness Review (ORR), bằng chứng cần cho thấy hệ thống có thể hoạt động trong giới hạn đã biết, phát hiện sớm nguy cơ cạn quota, giảm tải khi nhận phản hồi throttling, bảo vệ request quan trọng và phục hồi có kiểm soát khi cửa sổ giới hạn được mở lại.

## 1. Phân biệt rate limit, quota và concurrency limit

Các nhà cung cấp thường dùng nhiều loại giới hạn khác nhau. Không nên gom tất cả thành một con số “requests per second”.

| Loại giới hạn | Ý nghĩa | Ví dụ |
|---|---|---|
| Rate limit | Số request được chấp nhận trong một khoảng thời gian | 100 request mỗi giây |
| Burst limit | Số request tăng đột biến được chấp nhận trong thời gian ngắn | Cho phép burst 200 request trước khi token bucket cạn |
| Quota | Tổng lượng tài nguyên hoặc hoạt động được phép dùng trong một kỳ | 2 triệu API calls mỗi tháng |
| Concurrency limit | Số request hoặc job đang chạy đồng thời | Tối đa 20 export job đang hoạt động |
| Throughput limit | Lượng dữ liệu hoặc đơn vị xử lý trong một khoảng thời gian | 50 MB mỗi giây hoặc 10.000 record mỗi phút |
| Payload/size limit | Kích thước tối đa của request, response hoặc object | 10 MB mỗi request |
| Daily/monthly spend cap | Mức chi phí tối đa hoặc ngưỡng cảnh báo chi tiêu | Ngân sách API theo tháng |

Rate limit thường kiểm soát tốc độ; quota kiểm soát tổng mức tiêu thụ trong kỳ; concurrency limit giới hạn công việc đang hoạt động. Một client có thể chưa chạm rate limit nhưng vẫn hết quota tháng. Ngược lại, tổng quota còn nhiều nhưng request đồng thời quá cao vẫn có thể bị từ chối.

Nhà cung cấp có thể áp dụng nhiều lớp giới hạn cùng lúc, ví dụ theo IP, API key, user, project, tenant, endpoint, region hoặc toàn bộ organization. Phải xác định rõ scope của từng giới hạn để dự đoán tác động khi nhiều service dùng chung credential.

## 2. Xác minh nguồn và phạm vi của giới hạn

Không nên dựa vào một ví dụ trong tài liệu công khai nếu hợp đồng hoặc gói dịch vụ thực tế có giới hạn khác. Thu thập thông tin từ:

- Tài liệu API và trang quota chính thức.
- Hợp đồng, support tier và điều khoản sử dụng.
- Console quản trị của tenant/project/account.
- Cấu hình API key, subscription hoặc plan.
- Thông tin xác nhận từ account representative hoặc support provider.
- Header và response thực tế trong môi trường test.
- Lịch sử usage, billing và incident của tích hợp.

Với mỗi giới hạn, ghi rõ:

- Tên giới hạn và đơn vị đo.
- Giá trị hiện tại và mức tối đa có thể yêu cầu.
- Scope: account, project, credential, endpoint, resource hay tenant.
- Cửa sổ: giây, phút, giờ, ngày, tháng hoặc rolling window.
- Cách reset hoặc refill.
- Có burst allowance hay không.
- Cách tính request thất bại, retry và request bị từ chối.
- Hành vi khi vượt giới hạn.
- Cách xem usage và thời gian dữ liệu được cập nhật.
- Quy trình yêu cầu tăng quota và thời gian xử lý.

Nếu nhà cung cấp không công bố giới hạn cụ thể, ghi nhận đây là assumption hoặc unknown, xin xác nhận qua support và thiết kế giới hạn nội bộ bảo thủ. Không suy ra rằng “không thấy quota” nghĩa là không có quota.

## 3. Hiểu scope của quota dùng chung

Quota có thể được chia sẻ giữa nhiều ứng dụng hoặc môi trường. Ví dụ, một API key dùng chung cho production, staging và batch reporting khiến một tác vụ kiểm thử có thể tiêu thụ hạn mức của luồng giao dịch thật.

Nhóm cần xác minh:

- Production và non-production có dùng chung project hoặc credential không?
- Các microservice có chia sẻ rate bucket không?
- Quota tính theo customer tenant hay toàn organization?
- Endpoint khác nhau có chung quota tổng không?
- Batch job và request tương tác có cạnh tranh tài nguyên không?
- Retry từ nhiều replica có cùng dùng một bucket không?
- Có quota riêng cho từng region hoặc model/resource không?

Ưu tiên tách credential, project hoặc quota pool theo môi trường và workload khi nhà cung cấp hỗ trợ. Nếu không thể tách, cần admission control nội bộ để phân bổ hạn mức và bảo vệ luồng quan trọng.

Không mặc định mỗi replica có một quota riêng. Nếu tất cả replica dùng cùng API key, nhà cung cấp có thể tính chung. Việc scale ngang client mà không có limiter phân tán có thể làm tổng request vượt giới hạn dù từng replica đều nằm dưới ngưỡng cục bộ.

## 4. Cửa sổ thời gian và cách reset

Rate limit có thể dùng fixed window, sliding window, token bucket hoặc leaky bucket. Cách tính ảnh hưởng tới thời điểm client được gửi lại request.

| Cơ chế | Cách hoạt động | Hệ quả vận hành |
|---|---|---|
| Fixed window | Đếm request trong các khoảng cố định rồi reset | Có thể xuất hiện burst ở ranh giới hai cửa sổ |
| Sliding window | Tính số request trong cửa sổ trượt | Phản ánh tải gần đây liên tục hơn |
| Token bucket | Token được bổ sung theo tốc độ; request tiêu thụ token | Cho phép burst trong giới hạn bucket |
| Leaky bucket | Request được xử lý/đẩy ra theo tốc độ ổn định | Làm phẳng burst nhưng có thể tăng queue delay |

Quota theo ngày hoặc tháng cũng có thể reset theo UTC, timezone của tài khoản, ngày đăng ký hoặc chu kỳ billing. Một số giới hạn là rolling 24 hours thay vì reset lúc nửa đêm.

Runbook cần ghi chính xác timezone và semantics reset. Không hướng dẫn “đợi sang ngày mới” nếu chưa biết thời điểm reset thực tế. Cũng không được giả định reset quota tháng đồng nghĩa mọi request bị throttling sẽ tự động chạy lại; queue và workflow cần có cơ chế tiếp tục riêng.

## 5. Phân biệt giới hạn mềm và giới hạn cứng

Một số nền tảng cảnh báo khi gần đạt quota nhưng vẫn cho tiếp tục; một số khác từ chối request ngay khi chạm ngưỡng.

- **Soft limit:** ngưỡng cảnh báo hoặc ngưỡng bắt đầu điều tiết, có thể tiếp tục trong một số điều kiện.
- **Hard limit:** mức tối đa mà request tiếp theo bị từ chối hoặc tài nguyên không được cấp thêm.
- **Budget alert:** cảnh báo chi tiêu, không nhất thiết chặn request.
- **Billing cap:** giới hạn chi tiêu có thể chặn hoặc giảm dịch vụ khi chạm ngưỡng.

Không nhầm cảnh báo ngân sách với quota kỹ thuật. Một tài khoản có thể còn API quota nhưng đã chạm billing cap; hoặc còn ngân sách nhưng đã chạm concurrency limit.

Với từng ngưỡng, xác định cảnh báo ở 50%, 70%, 85% hoặc mức phù hợp với tốc độ tiêu thụ và thời gian xử lý yêu cầu tăng quota. Các tỷ lệ chỉ là ví dụ. Một batch có thể tiêu thụ quota rất nhanh nên cần cảnh báo sớm hơn.

## 6. Đọc phản hồi throttling từ nhà cung cấp

HTTP 429 Too Many Requests thường biểu thị client đã gửi quá nhiều request trong một khoảng thời gian. Tuy nhiên, một số API có thể dùng mã lỗi hoặc response body riêng để phân biệt rate limit, quota exhaustion, concurrency limit và billing restriction.

Client cần đọc:

- HTTP status code.
- Error code hoặc error type trong response body.
- Retry-After nếu được cung cấp.
- Rate-limit headers như limit, remaining và reset nếu có.
- Request ID/correlation ID của provider.
- Thông tin scope hoặc tên quota bị chạm nếu API trả về.

Header cụ thể khác nhau giữa nhà cung cấp. Không hard-code tên header của một provider cho mọi tích hợp. Adapter cần chuẩn hóa dữ liệu về một model nội bộ nhưng vẫn lưu raw response cần thiết để điều tra.

Ví dụ phản hồi minh họa:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 8
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1796127600
Content-Type: application/json
~~~

~~~json
{
  "error": {
    "code": "rate_limit_exceeded",
    "message": "Request rate is above the allowed limit",
    "request_id": "req-8f31"
  }
}
~~~

Đây là ví dụ tổng quát, không phải cam kết header hoặc schema của một nhà cung cấp cụ thể. Retry-After có thể biểu diễn số giây hoặc HTTP date theo chuẩn được áp dụng; client phải parse đúng định dạng.

## 7. Phân biệt rate limiting với các lỗi khác

Không phải mọi HTTP 429 đều có cùng cách xử lý, và không phải mọi lỗi tạm thời đều là throttling.

| Phản hồi | Ý nghĩa có thể gặp | Hướng xử lý |
|---|---|---|
| 429 | Rate limit hoặc request quá dày | Tôn trọng Retry-After, giảm tốc độ và retry có kiểm soát |
| 403 với quota code | Hết quota, plan không cho phép hoặc thiếu entitlement | Kiểm tra quota/plan; không retry liên tục |
| 402 hoặc billing error | Thanh toán hoặc billing cap | Escalate billing/account owner |
| 409 hoặc concurrency error | Xung đột hoặc giới hạn job đang chạy | Kiểm tra trạng thái operation và giảm concurrency |
| 413 | Payload vượt kích thước cho phép | Chia nhỏ payload hoặc giảm kích thước |
| 5xx | Provider gặp lỗi server | Retry có giới hạn theo idempotency và backoff |
| 401 | Credential không hợp lệ/hết hạn | Kiểm tra auth và rotation; không retry như throttling |
| 400/422 | Request không hợp lệ hoặc dữ liệu không đáp ứng schema | Sửa request; không retry nguyên trạng |

Mã status chỉ là một phần thông tin. Cần dùng error code và tài liệu provider để phân loại chính xác. Nếu không xác định được loại quota bị chạm, ghi trạng thái unknown và escalation thay vì retry vô hạn.

## 8. Thiết kế retry có backoff và jitter

Khi nhận throttling, retry ngay lập tức thường làm tình trạng tệ hơn. Nhiều client cùng retry tại một thời điểm có thể tạo một đợt burst mới ngay khi quota được refill.

Một chiến lược phổ biến:

1. Ưu tiên thời gian chờ do provider trả về.
2. Nếu không có, dùng exponential backoff.
3. Thêm jitter để phân tán request giữa các client.
4. Giới hạn số lần retry và tổng thời gian chờ.
5. Tôn trọng deadline của nghiệp vụ.
6. Dừng retry khi lỗi cho thấy quota cứng hoặc request không hợp lệ.
7. Đưa công việc vào queue hoặc trạng thái deferred nếu không thể hoàn tất ngay.

Ví dụ công thức:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Jitter có thể được chọn ngẫu nhiên trong một khoảng phù hợp để các client không đồng bộ retry. Nếu provider trả Retry-After, không retry trước thời điểm đó; có thể cộng thêm jitter dương để tránh đồng loạt gửi lại.

Pseudocode minh họa:

~~~text
for attempt in 1..maxAttempts:
    response = call_provider(request)
    if response.success:
        return response

    if response.is_permanent_error:
        fail_without_retry()

    if response.is_rate_limited:
        delay = response.retry_after
                 or exponential_backoff_with_jitter(attempt)
        defer_until(delay)
        continue

    if response.is_retryable and request.is_idempotent:
        defer_until(exponential_backoff_with_jitter(attempt))
        continue

    fail_or_manual_review()
~~~

Đây là pseudocode, không phải implementation dùng trực tiếp. Cần áp dụng deadline, cancellation, retry budget và idempotency theo từng nghiệp vụ.

## 9. Không retry mù quáng request có side effect

Một request timeout hoặc nhận 429 không phải lúc nào cũng chứng minh thao tác chưa xảy ra. Proxy, gateway hoặc client library có thể che giấu trạng thái thực tế.

Với request tạo thanh toán, tạo đơn, gửi email hoặc ghi dữ liệu:

- Dùng idempotency key ổn định cho cùng một ý định nghiệp vụ.
- Lưu operation ID và provider request ID.
- Tra cứu trạng thái trước khi gửi lại nếu kết quả không rõ.
- Phân biệt retry cùng operation với tạo operation mới.
- Đối soát các request có trạng thái pending/unknown.

Nếu provider đảm bảo 429 được trả trước khi xử lý request, ghi nhận guarantee đó từ tài liệu chính thức và kiểm thử. Nếu không có guarantee, không suy đoán dựa trên status code.

## 10. Điều tiết tốc độ ở phía client

Không nên chỉ chờ provider từ chối rồi mới giảm tải. Client cần tự giới hạn request trước khi gửi:

- Token bucket hoặc leaky bucket ở adapter.
- Semaphore để giới hạn concurrency.
- Queue để làm phẳng burst.
- Admission control để từ chối hoặc trì hoãn công việc ít ưu tiên.
- Per-tenant fairness để một khách hàng không chiếm hết quota.
- Centralized/distributed limiter khi nhiều replica dùng chung quota.

Giới hạn nội bộ nên thấp hơn quota provider một khoảng an toàn để dành chỗ cho traffic khác, biến động và sai số đo. Mức headroom cần dựa trên tải thực tế, độ trễ phản hồi quota và mức độ chia sẻ credential.

Limiter cục bộ trên từng replica không đảm bảo tổng request toàn hệ thống nằm dưới quota. Nếu có 10 replica và mỗi replica cho phép 80 request/giây, tổng có thể đạt 800 request/giây dù quota chung chỉ là 100. Cần limiter phân tán, quota allocation hoặc một gateway chung.

## 11. Quản lý concurrency và tác vụ dài

Một API có thể giới hạn số job đồng thời thay vì request/giây. Ví dụ export job kéo dài 10 phút và chỉ cho phép 5 job đang chạy.

Đối với loại giới hạn này:

- Dùng semaphore hoặc worker pool để giới hạn số operation active.
- Theo dõi trạng thái job và poll theo interval được phép.
- Dùng callback/webhook nếu provider hỗ trợ.
- Không khởi tạo job mới khi operation trước chưa rõ trạng thái.
- Có timeout, cancellation và cleanup cho job bị treo.
- Phân bổ slot theo tenant hoặc priority.

Polling quá dày có thể tự tiêu thụ rate limit. Nếu job status endpoint có quota riêng, cần cấu hình polling cadence và exponential backoff khi trạng thái chưa đổi.

## 12. Quản lý quota tiêu thụ theo kỳ

Quota ngày/tháng thường cần dự báo và theo dõi usage trend, không chỉ phản ứng khi request bị từ chối.

Theo dõi:

- Usage hiện tại và quota tối đa.
- Tốc độ tiêu thụ theo giờ/ngày.
- Forecast thời điểm chạm ngưỡng.
- Usage theo service, tenant, endpoint và workload.
- Chi phí dự kiến và billing cap.
- Tỷ lệ request thành công, throttled và rejected.
- Tác vụ batch sắp chạy và nhu cầu dự kiến.

Nên cảnh báo theo cả phần trăm đã dùng và thời gian còn lại. Nếu 80% quota tháng đã dùng trong 5 ngày đầu, cảnh báo theo tỷ lệ sẽ hữu ích hơn việc chờ tới ngày cuối.

Nếu provider có usage API với độ trễ cập nhật, cần ghi rõ độ trễ. Không dùng số liệu gần thời gian thực giả định khi console chỉ cập nhật mỗi vài giờ.

## 13. Ưu tiên workload khi quota khan hiếm

Khi gần chạm quota, không phải request nào cũng có giá trị ngang nhau. Cần xác định trước cách phân bổ:

| Nhóm workload | Ví dụ | Chính sách có thể áp dụng |
|---|---|---|
| Critical transaction | Xác nhận thanh toán, cập nhật trạng thái đơn | Giữ capacity dự phòng và ưu tiên cao |
| Customer-facing read | Tra cứu trạng thái, dữ liệu hiển thị | Cache hoặc giới hạn theo tenant |
| Background processing | Đồng bộ định kỳ, enrichment | Throttle hoặc trì hoãn |
| Batch/reporting | Báo cáo lớn, backfill | Lên lịch ngoài giờ hoặc pause |
| Non-production | Kiểm thử | Dùng quota riêng hoặc giới hạn nghiêm ngặt |

Chính sách phải phù hợp nghĩa vụ với khách hàng và business owner. Không tự ý bỏ qua tenant nhỏ hoặc request có nghĩa vụ hợp đồng để ưu tiên tenant lớn nếu không có policy.

Fairness giúp một tenant hoặc batch không chiếm toàn bộ quota chung. Có thể dùng weighted fair queueing, per-tenant token bucket hoặc reservation cho workload quan trọng.

## 14. Hành vi khi quota cạn

Khi quota cứng đã cạn, retry liên tục thường không có ích và có thể làm tăng chi phí hoặc tải. Runbook cần phân biệt:

- Quota reset theo cửa sổ ngắn: trì hoãn tới thời điểm reset.
- Quota ngày/tháng: đánh giá nhu cầu, billing và khả năng tăng quota.
- Quota có thể mua thêm: gọi account/billing owner theo quy trình.
- Concurrency limit: chờ operation hoàn tất hoặc giảm job active.
- Billing cap: kiểm tra payment method, budget approval và policy.
- Quota không thể tăng ngay: kích hoạt degraded mode hoặc phương án provider/fallback đã duyệt.

Không tạo nhiều API key để né quota nếu điều khoản provider cấm hoặc quota được tính ở cấp organization. Việc chia credential không làm tăng năng lực thực tế và có thể vi phạm hợp đồng.

## 15. Fallback và degraded mode

Khi provider không thể tiếp nhận thêm request, ứng dụng có thể:

- Dùng cache nếu dữ liệu cho phép stale.
- Chuyển sang provider dự phòng đã được kiểm thử.
- Queue công việc để xử lý sau.
- Tạm tắt chức năng không thiết yếu.
- Trả response degraded rõ ràng.
- Dùng quy trình thủ công có kiểm soát.
- Từ chối sớm request mới thay vì để timeout kéo dài.

Fallback cần lưu ý tính nhất quán và tính tương đương. Hai provider có thể khác schema, semantics, giá, region, data residency hoặc idempotency behavior. Không chuyển traffic sang provider dự phòng chỉ vì endpoint còn phản hồi.

Nếu dùng queue, cần đặt giới hạn backlog, retention, retry schedule và cách xử lý khi quota chưa reset. Không nhận công việc vô hạn nếu không có capacity lưu trữ hoặc deadline nghiệp vụ.

## 16. Circuit breaker và bulkhead

Circuit breaker có thể ngăn client tiếp tục gọi provider đang từ chối hoặc lỗi kéo dài:

- Closed: request được phép đi qua.
- Open: request bị chặn hoặc chuyển fallback trong thời gian cooldown.
- Half-open: cho một số request thử để xác minh provider đã phục hồi.

Throttling 429 có thể cần điều tiết theo quota scope thay vì mở circuit breaker cho toàn bộ tích hợp. Nếu một endpoint bị limit nhưng endpoint khác vẫn hoạt động, breaker toàn provider sẽ gây gián đoạn không cần thiết.

Bulkhead tách tài nguyên theo provider, tenant hoặc loại workload để một tích hợp bị chậm không chiếm hết thread, connection hoặc worker của dịch vụ.

Ngưỡng breaker, cooldown và half-open probe phải được cấu hình theo latency, error type và retry policy. Không tính lỗi validation hoặc authentication vào cùng nhóm với provider overload nếu semantics khác nhau.

## 17. Kiểm soát polling, webhook và đồng bộ dữ liệu

Tích hợp có thể tạo nhiều request phụ ngoài request nghiệp vụ:

- Poll trạng thái operation.
- Đồng bộ danh sách hoặc metadata.
- Health check endpoint của provider.
- Webhook retry khi callback không được acknowledge.
- Reconciliation job.
- Token refresh hoặc credential validation.

Các request này cũng có thể tiêu thụ quota. Cần phân bổ ngân sách riêng hoặc tính vào tổng quota.

Với webhook, phải xác minh retry policy, timeout, signature, event ID và thứ tự giao. Consumer cần idempotency vì provider có thể gửi lại event. Nếu webhook endpoint bị throttling, provider có thể retry theo lịch riêng và tạo burst khi dịch vụ phục hồi.

## 18. Bảo vệ request quan trọng bằng quota reservation

Nếu provider hỗ trợ nhiều credential hoặc quota pool, có thể dành một phần quota cho luồng critical. Nếu chỉ có quota chung, gateway nội bộ có thể reservation capacity cho workload ưu tiên.

Một mô hình phân bổ tham khảo:

| Pool | Mục đích | Quy tắc |
|---|---|---|
| Critical reserve | Giao dịch cốt lõi | Chỉ dùng cho loại request được định nghĩa |
| Interactive | Request người dùng | Rate limit theo tenant và priority |
| Background | Đồng bộ và enrichment | Có thể trì hoãn khi tải cao |
| Batch | Backfill và báo cáo | Chạy theo lịch, pause khi quota thấp |
| Non-production | Kiểm thử | Quota riêng hoặc giới hạn chặt |

Reservation nội bộ không tạo thêm quota ở nhà cung cấp. Nó chỉ phân phối phần quota hiện có và cần tính tổng request từ mọi ứng dụng dùng chung account.

## 19. Kiểm thử giới hạn có kiểm soát

Không nên chờ production chạm quota lần đầu mới biết client xử lý ra sao. Kiểm thử cần bao gồm:

1. Gửi tải dưới rate limit để xác nhận baseline.
2. Tăng tải tới ngưỡng throttling trong sandbox hoặc môi trường được phép.
3. Xác minh status code, error code và header thực tế.
4. Kiểm tra client tôn trọng Retry-After.
5. Kiểm tra exponential backoff và jitter phân tán retry.
6. Xác minh không retry lỗi permanent như invalid request hoặc credential.
7. Kiểm tra idempotency khi response bị mất hoặc timeout.
8. Kiểm tra concurrency limit và job polling.
9. Mô phỏng quota cứng cạn bằng mock/sandbox phù hợp.
10. Xác minh alert usage, forecast và quota threshold.
11. Kiểm tra degraded mode, queue và resume sau reset.
12. Xác minh log không ghi token, secret hoặc payload nhạy cảm.

Không tạo tải vượt giới hạn trên tài khoản production nếu chưa được provider và tổ chức cho phép. Dùng sandbox, mock server hoặc quota test được cấp riêng. Load test phải có phạm vi, thời gian và điều kiện dừng.

## 20. Theo dõi quota và throttling trong production

Dashboard nên thể hiện:

- Request rate và concurrency theo provider/endpoint.
- Tỷ lệ 429 và lỗi quota theo error code.
- Remaining quota và reset time nếu provider cung cấp.
- Usage theo ngày/tháng và forecast.
- Retry count, retry delay và retry exhaustion.
- Queue depth, age và số job deferred.
- Circuit breaker state và fallback rate.
- Provider latency, timeout và 5xx.
- Chi phí thực tế và projected spend.

Các metric label nên có cardinality giới hạn. Không dùng API key, request ID hoặc customer ID thô làm label nếu có thể tạo số lượng series lớn. Có thể ghi ID trong log/trace với quyền truy cập phù hợp.

Alert hữu ích gồm:

- 429 rate vượt baseline.
- Remaining quota thấp hơn ngưỡng.
- Forecast chạm quota trước kỳ reset.
- Retry backlog hoặc queue age vượt mục tiêu.
- Concurrency saturation kéo dài.
- Provider latency tăng cùng lúc với throttling.
- Fallback đang được dùng lâu hơn thời gian cho phép.

Alert cần route tới owner của integration và on-call service, không chỉ tới nhóm quản lý cloud account.

## 21. Runbook khi nhận 429 hoặc quota error

Khi phát hiện throttling:

1. Xác định provider, endpoint, credential/project và workload.
2. Đọc status, error code, Retry-After và quota headers.
3. Xác định rate limit, concurrency limit, daily/monthly quota hay billing cap.
4. Kiểm tra request rate, retry rate và workload nào đang tiêu thụ quota.
5. Giảm concurrency hoặc rate ở phía client/gateway.
6. Tôn trọng Retry-After; áp dụng backoff và jitter.
7. Bảo vệ request critical và trì hoãn workload ít ưu tiên.
8. Nếu quota cứng cạn, xác định reset time hoặc mở yêu cầu tăng quota.
9. Kích hoạt degraded mode/fallback đã được phê duyệt nếu cần.
10. Theo dõi queue age, pending operation và idempotency để tránh xử lý trùng.
11. Khi quota phục hồi, tăng tải từ từ và quan sát 429 rate.
12. Ghi incident/change record, provider request ID và quyết định.

Không tăng retry concurrency để “thử xem có request nào lọt qua”. Nếu response không cung cấp reset time, kiểm tra tài liệu hoặc portal và liên hệ provider. Không dùng nhiều credential để vượt giới hạn khi chưa được phép.

## 22. Yêu cầu tăng quota với nhà cung cấp

Tăng quota thường cần thời gian xét duyệt và có thể yêu cầu nâng plan, thay đổi hợp đồng hoặc đánh giá capacity của provider.

Yêu cầu nên có:

- Account/project/tenant và quota cần tăng.
- Usage hiện tại, peak rate và forecast.
- Lý do nghiệp vụ và thời điểm cần.
- Traffic profile, burst và concurrency dự kiến.
- Region, endpoint và workload.
- Kế hoạch kiểm soát tải để tránh lãng phí.
- Yêu cầu về SLA/support tier và chi phí.
- Người phê duyệt ngân sách và owner tích hợp.

Không coi yêu cầu tăng quota đã gửi là quota đã được cấp. Chỉ cập nhật cấu hình client sau khi xác minh giá trị mới có hiệu lực trong console hoặc qua xác nhận chính thức.

## 23. Quản lý thay đổi khi provider thay đổi giới hạn

Nhà cung cấp có thể thay đổi plan, policy, endpoint hoặc cách tính usage. Cần có cơ chế theo dõi:

- Release note và thông báo thay đổi API.
- Contract renewal và thay đổi support tier.
- Quota/usage dashboard.
- Thông báo giảm giới hạn hoặc sunset.
- Thay đổi response header và error code.
- Thay đổi billing hoặc cách tính request.

Mỗi thay đổi cần đánh giá tác động tới rate limiter, retry policy, forecast, alert và RTO. Nếu provider giảm quota mà client vẫn giữ concurrency cũ, production có thể bị throttling ngay khi thay đổi có hiệu lực.

## 24. Bảo mật và quyền truy cập quota

Thông tin quota thường gắn với account, API key và billing. Cần bảo vệ:

- Không ghi API key hoặc bearer token vào log.
- Hạn chế ai có quyền xem billing và thay đổi plan.
- Tách quyền xem usage với quyền tăng quota hoặc thay billing method.
- Audit thay đổi limit, credential, project và quota allocation.
- Dùng secret manager cho credential.
- Rotate credential theo policy và xác minh client cũ đã ngừng dùng.
- Không chia sẻ credential qua ticket hoặc chat.

Một actor có quyền thay đổi quota hoặc billing cap có thể làm gián đoạn toàn bộ tích hợp. Quyền này cần có owner, approval và cảnh báo thay đổi.

## 25. Ví dụ: API gửi thông báo bị giới hạn tốc độ

Một notification provider cho phép 60 request mỗi giây trên một account và quota 500.000 message mỗi tháng. Batch marketing gửi đồng thời với email xác nhận đơn hàng. Khi batch tăng tốc, API trả 429 và request giao dịch cũng bị chậm.

Biện pháp:

1. Xác nhận quota scope là account dùng chung.
2. Dừng hoặc giảm tốc độ batch marketing.
3. Dành capacity nội bộ cho transactional notification.
4. Tôn trọng Retry-After và phân tán retry bằng jitter.
5. Queue các thông báo ít ưu tiên với deadline và retention.
6. Theo dõi 429 rate, queue age và monthly usage forecast.
7. Làm việc với provider để tách pool hoặc tăng rate limit nếu nhu cầu dài hạn yêu cầu.
8. Khi batch chạy lại, tăng tốc từ từ và kiểm tra không có duplicate notification.

Nếu provider tính message quota theo số người nhận thay vì số API request, forecast cần dựa trên recipient count. Phải xác minh đơn vị tính trong hợp đồng và usage console.

## 26. Ví dụ: quota tháng của dịch vụ dữ liệu

Một integration đọc dữ liệu từ SaaS có quota 2 triệu API calls mỗi tháng. Job đồng bộ full scan chạy mỗi giờ và retry khi timeout. Đầu tháng, quota đã tiêu thụ nhanh hơn dự báo.

Nhóm cần:

- Phân tích request theo endpoint và job.
- Xác định pagination, polling và retry có tạo request dư thừa không.
- Chuyển sang incremental sync hoặc webhook nếu provider hỗ trợ.
- Cache metadata ít thay đổi.
- Giảm tần suất full scan và pause backfill.
- Đặt cảnh báo forecast trước khi chạm hard quota.
- Yêu cầu tăng quota hoặc thay đổi plan theo quy trình.
- Kiểm tra tính đầy đủ dữ liệu sau khi giảm tần suất.

Giảm request có thể làm dữ liệu chậm hơn. Business owner cần xác nhận freshness objective và khoảng thời gian đồng bộ chấp nhận được.

## 27. Những lỗi thường gặp

- **Chỉ kiểm tra rate limit:** bỏ qua quota tháng, concurrency và billing cap.
- **Không biết quota scope:** staging hoặc batch làm cạn quota của production.
- **Retry ngay khi nhận 429:** tạo retry storm.
- **Bỏ qua Retry-After:** client gửi lại trước thời điểm provider cho phép.
- **Dùng backoff không có jitter:** nhiều replica retry cùng lúc.
- **Retry request không idempotent:** tạo giao dịch hoặc thông báo trùng.
- **Limiter chỉ chạy cục bộ:** tổng request của nhiều replica vượt quota chung.
- **Không theo dõi usage trend:** phát hiện quota cạn khi đã bị từ chối.
- **Coi quota alert là rate limit:** không phân biệt billing và giới hạn kỹ thuật.
- **Poll job quá dày:** request kiểm tra trạng thái tự tiêu thụ quota.
- **Queue không có giới hạn:** backlog vượt retention hoặc storage.
- **Dùng API key khác để né quota:** vi phạm policy hoặc không thay đổi quota thực.
- **Tin rằng quota sẽ tự reset đúng nửa đêm:** sai timezone hoặc rolling window.
- **Không kiểm thử sau khi provider đổi policy:** response và limit mới làm client xử lý sai.

## 28. Đưa quota và rate limiting vào Operational Readiness Review

ORR cần xác nhận nhóm hiểu giới hạn nhà cung cấp và hệ thống có thể hoạt động có kiểm soát khi bị throttling hoặc hết quota.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Limit inventory | Đã liệt kê rate, burst, quota, concurrency, size và spend cap chưa? | Provider limit register và contract |
| Scope | Giới hạn áp dụng ở account, project, credential hay endpoint? | Provider documentation/console và test |
| Window/reset | Reset theo timezone hoặc rolling window nào? | Tài liệu provider và observed reset |
| Response behavior | 429, Retry-After và quota error được phân loại thế nào? | Sample response, adapter mapping và test |
| Retry | Có backoff, jitter, retry budget và idempotency không? | Client policy và fault test |
| Client shaping | Có limiter, queue, concurrency control và fairness không? | Gateway/worker config và load test |
| Forecast | Có theo dõi usage, forecast và cảnh báo sớm không? | Usage dashboard và alert |
| Exhaustion | Khi hard quota cạn, workload nào dừng hoặc degraded? | Runbook, priority policy và business approval |
| Fallback | Provider dự phòng/cache/queue có semantics tương thích không? | Fallback test và reconciliation plan |
| Operations | Ai xử lý quota incident và yêu cầu tăng quota? | Integration owner, billing owner và escalation contact |
| Change management | Có theo dõi thay đổi policy và plan không? | Provider notification, review process và config history |
| Security | Credential, billing và quota changes có kiểm soát không? | RBAC, secret manager và audit trail |

Trước buổi review, Integration Owner nên chuẩn bị limit inventory, hợp đồng hoặc link tài liệu provider, ảnh chụp usage/console có kiểm soát, mẫu 429 response, retry policy, dashboard, runbook và kết quả test. Cần chứng minh request quan trọng được bảo vệ khi workload nền tiêu thụ quota.

Nếu provider không cung cấp giới hạn hoặc reset semantics rõ ràng, ghi nhận unknown, liên hệ support và áp dụng safety margin. Không tuyên bố tích hợp sẵn sàng chỉ dựa trên việc happy path hoạt động trong một lần gọi API.

## 29. Checklist trước production

1. Đã phân biệt rate limit, burst, quota, concurrency, throughput, payload và billing cap.
2. Đã xác minh giá trị, scope và đơn vị tính từ nguồn provider có thẩm quyền.
3. Đã xác định cửa sổ reset, timezone và semantics refill.
4. Đã biết status/error code và header khi bị throttling.
5. Client parse Retry-After và không retry trước thời điểm được phép.
6. Retry có backoff, jitter, giới hạn attempts, deadline và retry budget.
7. Request có side effect dùng idempotency và tra cứu trạng thái khi unknown.
8. Limiter tính tổng tải của mọi replica dùng chung quota.
9. Concurrency, polling, webhook và background job nằm trong ngân sách.
10. Có quota reservation hoặc priority policy cho workload quan trọng.
11. Có dashboard usage, forecast, 429, retry, queue và projected spend.
12. Có cảnh báo sớm và owner nhận cảnh báo.
13. Có runbook khi rate limit, hard quota hoặc billing cap bị chạm.
14. Có degraded mode, fallback hoặc queue policy được phê duyệt.
15. Có quy trình yêu cầu tăng quota và xác minh quota mới có hiệu lực.
16. Đã kiểm thử throttling trong sandbox/mock hoặc môi trường được phép.
17. Đã đánh giá tác động khi provider thay đổi policy.
18. Credential, billing permission và quota changes có RBAC/audit.
19. Có Integration Owner, Billing Owner và escalation contact.
20. ORR ghi rõ unknown, residual risk và người chấp nhận.

Xác minh hạn mức và hành vi khi bị giới hạn yêu cầu giúp tích hợp duy trì tải ổn định và bảo vệ luồng nghiệp vụ quan trọng. Khi biết rõ quota được tính ở đâu, theo cửa sổ nào, client xử lý throttling ra sao và workload nào được ưu tiên, nhóm có thể tránh retry storm, dự báo cạn quota và duy trì dịch vụ trong giới hạn nhà cung cấp.
