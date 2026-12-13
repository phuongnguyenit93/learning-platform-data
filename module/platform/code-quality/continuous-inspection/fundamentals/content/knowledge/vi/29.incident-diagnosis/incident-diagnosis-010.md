# Timeout, lỗi xác thực, lỗi mạng và hàng đợi máy chủ

Continuous inspection phụ thuộc vào nhiều thành phần phối hợp: CI runner, scanner, dịch vụ phân tích, hệ thống xác thực, mạng, hàng đợi xử lý, database và nơi lưu report. Khi một thành phần gặp sự cố, pipeline có thể chậm, thất bại hoặc không nhận được kết quả. Nếu chẩn đoán sai, nhóm có thể nhầm lỗi hạ tầng thành lỗi chất lượng mã, retry vô hạn, nới quality gate không cần thiết hoặc bỏ qua một kiểm tra bắt buộc.

Cần phân biệt ít nhất bốn nhóm sự cố:

- **Timeout:** một bước không hoàn tất trong giới hạn thời gian, có thể do kết nối, xử lý, hàng đợi hoặc upload/download.
- **Lỗi xác thực và phân quyền:** danh tính hoặc credential không hợp lệ, hết hạn, thiếu scope hoặc không được phép truy cập tài nguyên.
- **Lỗi mạng:** DNS, route, proxy, firewall, TLS hoặc kết nối giữa runner và dịch vụ bị gián đoạn.
- **Hàng đợi máy chủ:** yêu cầu đã đến dịch vụ nhưng phải chờ worker, vượt quota hoặc bị trì hoãn do capacity/backpressure.

Một thông báo lỗi đơn lẻ thường chưa đủ xác định nguyên nhân. Cần lần theo request từ CI đến server, thu thập timestamp, request ID, analysis ID, commit SHA, trạng thái job và log ở từng tầng. Bài học này cung cấp quy trình chẩn đoán có thứ tự, cách đọc mã lỗi, cách xử lý timeout/retry và cách giữ quality gate đáng tin khi dịch vụ inspection gặp sự cố.

## 1. Hiểu luồng xử lý trước khi chẩn đoán

Một luồng inspection điển hình gồm:

~~~mermaid
flowchart LR
    A[Git event / PR] --> B[CI runner]
    B --> C[Checkout and build]
    C --> D[Scanner]
    D --> E[Network / proxy]
    E --> F[Authentication]
    F --> G[Analysis API]
    G --> H[Server queue]
    H --> I[Analysis workers]
    I --> J[Report storage]
    J --> K[Quality gate]
    K --> L[Commit / PR status]
~~~

Tùy sản phẩm, scanner có thể gửi source hoặc chỉ gửi report; analysis có thể chạy trên runner hoặc server. Tuy nhiên, việc chia luồng thành các chặng vẫn hữu ích.

### 1.1. Các tầng cần phân biệt

| Tầng | Công việc | Dấu hiệu lỗi |
|---|---|---|
| Git/CI trigger | Khởi tạo job và chọn commit | Job không chạy, sai SHA |
| Runner/workspace | Checkout, build, tạo report | Thiếu file, thiếu tool, runner hết tài nguyên |
| Scanner | Đọc source, tạo payload, gọi API | Scanner exception, lỗi cấu hình |
| Network | DNS, route, proxy, TLS | Không resolve, connection refused, handshake fail |
| Authentication | Xác minh token/identity | 401, invalid credential |
| Authorization | Kiểm tra quyền tài nguyên | 403, scope thiếu |
| API/ingestion | Nhận yêu cầu và report | 4xx/5xx, upload bị từ chối |
| Queue | Xếp lịch phân tích | Queue wait tăng, 429, pending kéo dài |
| Worker | Thực hiện analysis | Execution timeout, worker crash |
| Storage/database | Lưu report và trạng thái | Lỗi persist, query chậm |
| Gate/status publisher | Trả kết quả về PR | Status không cập nhật hoặc gắn sai SHA |

### 1.2. Xác định request đã đi đến đâu

Một nguyên tắc quan trọng là tìm điểm cuối cùng có bằng chứng thành công:
- Nếu DNS chưa resolve, request chưa đến API.
- Nếu TLS handshake thất bại, ứng dụng server có thể chưa nhận request.
- Nếu server trả 401/403, mạng và endpoint đã hoạt động đủ để nhận phản hồi.
- Nếu server trả analysis ID nhưng trạng thái vẫn pending, request có thể đã vào queue.
- Nếu worker hoàn tất nhưng PR status không đổi, lỗi có thể nằm ở callback/status publishing.

Điều này giúp tránh điều tra nhầm tầng.

## 2. Bắt đầu incident bằng dữ liệu có thể đối chiếu

Trước khi retry hoặc thay đổi cấu hình, ghi lại thông tin của lần chạy bị lỗi.

### 2.1. Evidence tối thiểu

- Repository/project key.
- Branch hoặc PR ID.
- Commit SHA hoặc merge SHA.
- CI provider, workflow và run ID.
- Job name và runner identity.
- Thời điểm bắt đầu/kết thúc theo UTC.
- Scanner và analyzer version.
- Endpoint/region được gọi, không ghi credential.
- Request ID, trace ID hoặc correlation ID.
- Analysis ID nếu đã được cấp.
- HTTP status và error code.
- Thời gian connect, upload, queue và execution nếu có.
- Số lần retry và kết quả từng lần.
- Trạng thái quality gate cuối cùng.

### 2.2. Giữ log an toàn

Log có thể chứa token, header Authorization, query parameter nhạy cảm, source snippet hoặc thông tin nội bộ. Trước khi chia sẻ:
- Che token, password, cookie và private key.
- Không paste toàn bộ environment variables.
- Không đưa secret vào ticket hoặc chat.
- Giữ nguyên request ID, timestamp và error code.
- Chỉ chia sẻ đoạn log cần thiết.
- Tuân thủ retention và access policy của tổ chức.

Không bật chế độ debug có thể in credential ra log nếu chưa xác minh cách che secret.

### 2.3. Ghi timeline

Một timeline ngắn giúp xác định độ trễ phát sinh ở đâu:

| Mốc | Timestamp | Bằng chứng |
|---|---|---|
| CI job bắt đầu | 09:00:00Z | Run ID |
| Scanner khởi chạy | 09:04:12Z | Scanner log |
| Request gửi đi | 09:04:15Z | Request ID |
| API nhận request | 09:04:16Z | Server access log |
| Analysis được xếp queue | 09:04:18Z | Analysis ID |
| Worker bắt đầu | 09:11:40Z | Queue/worker event |
| Analysis hoàn tất | 09:13:02Z | Analysis result |
| PR status cập nhật | 09:13:10Z | Status event |

Ví dụ này cho thấy phần lớn thời gian nằm ở queue wait, không phải scanner execution. Timeline thực tế phải lấy từ log của từng hệ thống.

## 3. Phân loại timeout

Timeout không phải một loại lỗi duy nhất. Nó chỉ cho biết một thao tác không hoàn thành trong thời gian được cấp.

### 3.1. Connect timeout

Client không thiết lập được kết nối TCP đến endpoint trong giới hạn:
- DNS trả IP chậm hoặc sai.
- Route không tới được.
- Firewall/security group chặn.
- Proxy không phản hồi.
- Server không lắng nghe hoặc quá tải ở tầng kết nối.

### 3.2. TLS handshake timeout

TCP có thể đã kết nối nhưng quá trình thương lượng TLS không hoàn tất:
- Proxy can thiệp TLS.
- Certificate chain không hợp lệ.
- Client/server không thống nhất protocol hoặc cipher.
- Inspection gateway quá tải.
- Đồng hồ hệ thống sai làm certificate bị coi là chưa có hiệu lực hoặc đã hết hạn.

### 3.3. Read/response timeout

Client gửi request nhưng không nhận response trong giới hạn:
- Server đang xử lý lâu.
- Request đang chờ queue.
- Worker bị nghẽn.
- Database hoặc storage chậm.
- Response bị mất trên đường truyền.
- Proxy đóng kết nối trước khi server trả kết quả.

### 3.4. Upload/download timeout

Payload lớn hoặc đường truyền chậm có thể khiến:
- Upload source/report không hoàn tất.
- Download artifact bị gián đoạn.
- Proxy giới hạn body size.
- Server nhận một phần payload rồi từ chối.
- Client timeout trước khi xác nhận kết quả.

### 3.5. Overall job timeout

CI job có giới hạn tổng thời gian. Job có thể bị kill dù từng request riêng lẻ chưa chạm timeout. Cần phân biệt:
- Timeout của scanner.
- Timeout của HTTP client.
- Timeout của reverse proxy.
- Timeout của server worker.
- Timeout tổng job trong CI.

Tăng job timeout sẽ không giải quyết được một connect timeout do firewall hoặc queue saturation.

## 4. Đọc lỗi xác thực: 401 và 403

HTTP status giúp định hướng nhưng cần kết hợp response body và log server.

### 4.1. HTTP 401 Unauthorized

Thường cho biết request không được xác thực hợp lệ:
- Token thiếu hoặc sai.
- Token hết hạn.
- Credential bị revoke.
- Sai issuer/audience với workload identity.
- Chữ ký hoặc token format không hợp lệ.
- Đồng hồ lệch làm token chưa có hiệu lực hoặc đã hết hạn.
- Scanner đang đọc nhầm secret variable.

Cần kiểm tra danh tính và nguồn cấp credential. Không nên retry cùng token vô hạn vì lỗi không tự hết.

### 4.2. HTTP 403 Forbidden

Thường cho biết danh tính đã được nhận diện nhưng không có quyền thực hiện hành động:
- Token thiếu scope.
- Service account không có quyền project/repository.
- App installation không được cấp cho repository.
- Branch/project bị policy chặn.
- Role không cho upload report hoặc publish status.
- Tenant/organization policy từ chối thao tác.

403 thường cần sửa permission hoặc scope, không phải đổi token ngẫu nhiên.

### 4.3. Phân biệt 401 và 403

| Mã | Hướng kiểm tra đầu tiên | Hành động thường gặp |
|---|---|---|
| 401 | Credential, expiry, issuer, audience, clock | Cấp credential hợp lệ hoặc sửa identity |
| 403 | Scope, role, project access, policy | Cấp đúng quyền tối thiểu hoặc sửa mapping |
| 404 | Endpoint/project key/resource ID | Xác minh URL, project và quyền che giấu tài nguyên |
| 407 | Proxy authentication | Xác minh credential proxy |
| 429 | Quota/rate limit/concurrency | Giảm tải, tôn trọng Retry-After |
| 5xx | Server/proxy upstream | Kiểm tra server health, retry có giới hạn |

Mã HTTP có thể được proxy hoặc gateway thay đổi. Luôn đọc response headers/body đã được làm sạch và đối chiếu server log nếu có.

## 5. Kiểm tra credential và identity an toàn

Khi gặp 401/403, xác minh theo thứ tự:
1. CI có cung cấp đúng secret variable cho job không?
2. Secret có bị đổi tên, rotate hoặc revoke gần đây không?
3. Token có còn hạn và đúng issuer/audience không?
4. Service account có được gán đúng project/repository không?
5. Scope có đủ cho đúng thao tác, ví dụ upload report hay publish status không?
6. Job có chạy từ fork hoặc branch không được cấp secret không?
7. Runner có đang dùng credential cũ từ cache hoặc workspace không?

### 5.1. Token theo chức năng

Nên phân tách:
- Token chạy scanner/upload report.
- Token cập nhật PR status.
- Token quản trị policy.
- Token đọc dashboard hoặc export.

Scanner thường không cần quyền quản trị quality profile hoặc user. Quyền tối thiểu làm giảm tác động nếu token bị lộ.

### 5.2. Rotation và thu hồi

Khi token bị lộ hoặc nghi ngờ:
- Thu hồi credential qua quy trình quản trị.
- Cấp token mới với scope tối thiểu.
- Cập nhật secret manager/CI secret.
- Kiểm tra job nào còn tham chiếu token cũ.
- Review audit log để xác định hành động bất thường.
- Không ghi token mới vào source hoặc log.
- Xác minh pipeline bằng một run kiểm soát.

### 5.3. Fork và untrusted pull request

Một số CI không cấp secret cho PR từ fork. Khi đó, scanner có thể thất bại vì thiếu credential dù pipeline của branch nội bộ hoạt động bình thường.

Không nên bật secret cho code không tin cậy chỉ để làm scan pass. Có thể:
- Chạy build/test không cần secret ở job untrusted.
- Chạy analysis bằng credential giới hạn trong trusted context.
- Yêu cầu maintainer trigger workflow có quyền sau review.
- Dùng token read-only hoặc scope hẹp nếu sản phẩm hỗ trợ.
- Giữ status rõ ràng rằng analysis chưa chạy được.

## 6. Chẩn đoán DNS và kết nối mạng

Lỗi mạng cần xác định hostname, port và đường đi giữa runner với endpoint.

### 6.1. DNS

Triệu chứng:
- Name resolution failed.
- Host not found.
- Kết nối lúc được lúc không khi resolver khác nhau.
- Runner resolve ra IP không đúng region.

Kiểm tra:
- Hostname trong scanner config.
- DNS resolver của runner.
- Split-horizon DNS nếu dùng mạng riêng.
- DNS cache.
- Thay đổi record hoặc endpoint gần đây.
- Khác biệt giữa runner local và hosted runner.

Lệnh tham khảo trên môi trường phù hợp:

~~~bash
nslookup inspection.example.internal
~~~

Không nên hard-code IP để né DNS nếu endpoint dùng load balancer hoặc IP có thể thay đổi. Sửa DNS hoặc routing theo kiến trúc được phê duyệt.

### 6.2. TCP và port

Nếu DNS resolve được nhưng không kết nối:
- Kiểm tra port/service.
- Kiểm tra firewall outbound.
- Kiểm tra route/VPN.
- Kiểm tra proxy requirement.
- Kiểm tra server listener và load balancer health.

Ví dụ PowerShell:

~~~powershell
Test-NetConnection inspection.example.internal -Port 443
~~~

Kết quả chỉ chứng minh khả năng kết nối TCP tại thời điểm kiểm tra; chưa chứng minh API, TLS hoặc quyền truy cập hoạt động.

### 6.3. Connection refused và connection reset

- **Connection refused:** đích hoặc thiết bị trung gian chủ động từ chối kết nối; kiểm tra listener, port, load balancer và firewall reject rule.
- **Connection reset:** kết nối bị đóng bất ngờ; kiểm tra proxy, gateway, server restart, idle timeout và network path.

Nếu chỉ một runner gặp lỗi, so sánh network configuration và egress path của runner đó với runner khỏe.

## 7. TLS, certificate và proxy

### 7.1. Certificate validation

Lỗi thường gặp:
- Certificate hết hạn.
- Hostname không khớp SAN.
- Thiếu intermediate certificate.
- Root CA nội bộ chưa được cài trên runner.
- Proxy TLS inspection dùng CA không được tin cậy.
- Certificate chain thay đổi sau rotation.

Không tắt certificate validation hoặc dùng tùy chọn bỏ qua TLS verification để làm pipeline pass. Điều đó làm mất khả năng xác minh endpoint và có thể để lộ source/token.

Cần cài đúng CA theo quy trình của tổ chức và xác minh hostname/chain.

### 7.2. Proxy

Kiểm tra:
- HTTP_PROXY/HTTPS_PROXY/NO_PROXY theo cấu hình được phép.
- Proxy có yêu cầu authentication không.
- Endpoint nội bộ có nằm trong NO_PROXY đúng không.
- Proxy có giới hạn request body hoặc upload duration không.
- Proxy có idle timeout thấp hơn scanner timeout không.
- Proxy có trả 407 hoặc 502/504 không.

Không in toàn bộ proxy environment ra log vì URL proxy có thể chứa credential. Chỉ ghi hostname/port đã được làm sạch và trạng thái có/không cấu hình.

### 7.3. Phân biệt lỗi proxy với lỗi server

Nếu server access log không thấy request nhưng runner ghi 502/504, gateway/proxy có thể là nơi phát sinh lỗi. Cần dùng request ID và timestamp để đối chiếu:
- Runner log.
- Proxy access/error log.
- Load balancer log.
- Server API log.

## 8. HTTP 429 và rate limiting

429 Too Many Requests thường cho biết client hoặc tenant đã vượt giới hạn request, concurrency hoặc quota.

Nguyên nhân:
- Nhiều PR cùng gửi analysis.
- Pipeline retry quá nhanh.
- Một job upload report nhiều lần.
- Quota theo phút/ngày bị vượt.
- Tenant chia sẻ capacity với workload khác.
- Một integration polling trạng thái quá thường xuyên.

### 8.1. Hành động xử lý

- Đọc Retry-After nếu server cung cấp.
- Giảm concurrency theo quota.
- Dùng exponential backoff có jitter.
- Tránh retry song song từ nhiều layer.
- Poll trạng thái với interval hợp lý.
- Kiểm tra quota và usage dashboard.
- Phân biệt giới hạn theo user, token, project hay tenant.

Không tăng retry count vô hạn. Retry storm có thể làm queue và server quá tải hơn.

## 9. HTTP 5xx và lỗi server

### 9.1. 500 Internal Server Error

Có thể do exception trong API, lỗi database, cấu hình hoặc dependency. Cần request ID và server log để tìm stack trace tương ứng.

### 9.2. 502 Bad Gateway

Gateway/proxy không nhận được response hợp lệ từ upstream. Kiểm tra health của upstream, load balancer, service discovery và network giữa gateway với server.

### 9.3. 503 Service Unavailable

Dịch vụ có thể đang bảo trì, quá tải hoặc tạm thời không nhận request. Kiểm tra service status, capacity và Retry-After.

### 9.4. 504 Gateway Timeout

Gateway chờ upstream quá lâu. Cần xác định upstream đang:
- Chờ queue.
- Chạy analysis lâu.
- Chờ database/storage.
- Bị deadlock hoặc worker thiếu capacity.

Tăng timeout gateway mà không hiểu thời gian xử lý có thể giữ connection lâu hơn và làm tăng tải.

### 9.5. Retry có điều kiện

Có thể retry một số lỗi tạm thời như 429, 502, 503 hoặc 504 theo chính sách. Với 400, 401, 403 hoặc lỗi cấu hình cố định, cần sửa nguyên nhân thay vì retry mù quáng.

## 10. Hàng đợi máy chủ và backpressure

Một yêu cầu có thể được server tiếp nhận thành công nhưng chưa được worker xử lý ngay. Đây là trường hợp khác với network timeout.

### 10.1. Các trạng thái thường gặp

- **Accepted/Submitted:** API đã nhận yêu cầu.
- **Queued/Pending:** đang chờ worker.
- **Running:** worker đang phân tích.
- **Completed:** analysis hoàn tất.
- **Failed:** analysis thất bại.
- **Canceled/Expired:** bị hủy hoặc hết hạn theo policy.

Tên trạng thái phụ thuộc sản phẩm. Cần dùng trạng thái thật của nền tảng.

### 10.2. Queue wait và execution duration

Tổng thời gian analysis có thể phân rã:

\[
T_{total} = T_{connect} + T_{upload} + T_{queue} + T_{execution} + T_{persist}
\]

Trong đó:
- T_connect: thiết lập kết nối và xác thực.
- T_upload: gửi payload.
- T_queue: chờ worker.
- T_execution: analyzer chạy.
- T_persist: lưu report và cập nhật trạng thái.

Nếu T_queue tăng mạnh còn T_execution ổn định, vấn đề nhiều khả năng nằm ở capacity hoặc scheduling.

### 10.3. Dấu hiệu queue saturation

- Nhiều analysis ở trạng thái pending.
- Queue depth tăng liên tục.
- Queue wait P95 tăng.
- Worker utilization gần mức tối đa.
- Request mới bị 429 hoặc 503.
- Analysis cũ hoàn tất nhưng analysis mới không được lấy.
- Nhiều tenant cùng bị ảnh hưởng.

### 10.4. Nguyên nhân có thể

- Worker thiếu CPU/memory.
- Số job đồng thời vượt capacity.
- Một số analysis lớn chiếm worker lâu.
- Database hoặc object storage chậm.
- Worker crash/restart.
- Queue broker có vấn đề.
- Scheduler không công bằng giữa tenant.
- Maintenance hoặc deployment đang diễn ra.

Người dùng CI thường không có quyền xem worker internals. Khi đó, cung cấp queue timestamp, analysis ID và request ID cho platform owner/vendor support.

## 11. Đọc metric server và client

Một dashboard vận hành hữu ích nên phân biệt:
- Request rate.
- Error rate theo status code.
- Queue depth.
- Queue wait P50/P95.
- Worker utilization.
- Analysis execution duration.
- Upload/download duration.
- API latency.
- Database latency.
- Storage error.
- Retry rate.
- Analysis completion rate.

### 11.1. Client-side metrics

Từ CI/scanner có thể thu thập:
- DNS lookup duration.
- Connect duration.
- TLS handshake duration.
- Upload duration.
- HTTP response duration.
- Retry count.
- Scanner local processing duration.
- Total job duration.

### 11.2. Correlation

Dùng request ID, trace ID hoặc analysis ID để nối client event với server event. Nếu không có correlation ID, ghi timestamp UTC, endpoint, project key và CI run ID để platform team tìm trong log.

Không nên chỉ gửi ảnh chụp dashboard không có thời gian và scope. Một biểu đồ queue depth toàn tenant không chứng minh request cụ thể đã chờ ở queue đó.

## 12. Thiết kế timeout hợp lý

Timeout cần được cấu hình theo loại thao tác và workload, không dùng một con số duy nhất cho mọi request.

### 12.1. Timeout budget

Có thể có:
- DNS/connect timeout.
- TLS handshake timeout.
- Upload timeout.
- API response timeout.
- Poll interval và polling deadline.
- Analysis completion deadline.
- Overall CI job timeout.

Tổng ngân sách cần đủ cho các bước bắt buộc nhưng vẫn giới hạn thời gian tài nguyên bị giữ.

### 12.2. Không tăng timeout trước khi đo

Trước khi tăng timeout, xác định:
- Thời gian bình thường P50/P95.
- Thời gian ở queue.
- Thời gian analyzer.
- Kích thước payload.
- Proxy/load balancer timeout.
- CI job timeout.
- Tần suất timeout và phạm vi ảnh hưởng.

Nếu server queue đang bão hòa, tăng client timeout có thể làm nhiều job chờ lâu hơn mà không tăng throughput.

### 12.3. Timeout theo workload

Repository lớn hoặc full scan có thể cần budget khác PR incremental scan. Nhưng khác biệt phải dựa trên workload và được ghi rõ. Không nên để một project có timeout vô hạn chỉ vì thường xuyên chạy chậm.

## 13. Retry, exponential backoff và idempotency

Retry hữu ích cho lỗi tạm thời, nhưng phải có giới hạn và không tạo request trùng.

### 13.1. Exponential backoff

Một chiến lược cơ bản tăng khoảng chờ sau mỗi lần retry:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + jitter
~~~

Jitter giúp nhiều job không retry cùng lúc. Nếu server trả Retry-After, client nên tôn trọng giá trị đó theo policy.

### 13.2. Retry budget

Quy định:
- Số lần retry tối đa.
- Tổng thời gian retry.
- Loại lỗi được retry.
- Backoff và jitter.
- Điều kiện dừng.
- Hành vi khi hết retry budget.

Không retry vô hạn các lỗi 401/403 hoặc lỗi cấu hình. Với 429/5xx, retry có giới hạn có thể phù hợp.

### 13.3. Idempotency và duplicate analysis

Nếu client timeout sau khi server đã nhận request, client có thể không biết analysis đã được tạo hay chưa. Gửi lại request có thể tạo analysis trùng nếu API không hỗ trợ idempotency.

Có thể dùng:
- Idempotency key nếu API hỗ trợ.
- Client request ID duy nhất.
- Kiểm tra analysis ID hoặc trạng thái request trước khi submit lại.
- Tránh upload report lặp không cần thiết.
- Dedupe theo commit/run theo cơ chế của sản phẩm.

Không tự giả định API idempotent. Cần kiểm tra tài liệu hoặc hành vi được xác nhận.

### 13.4. Retry ở một tầng

Nếu scanner, HTTP library và CI wrapper đều retry, tổng số lần request có thể nhân lên. Chọn một tầng chịu trách nhiệm retry hoặc phối hợp budget giữa các tầng.

## 14. Phân biệt lỗi hạ tầng với quality gate failure

Đây là một điểm quan trọng trong continuous inspection.

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Quality Gate Failed | Analysis hoàn tất và policy không đạt | Review finding/metric và sửa mã hoặc policy theo quy trình |
| Analysis Error | Analyzer hoặc server không hoàn tất | Điều tra lỗi công cụ/hạ tầng |
| Authentication Failed | Không xác thực được | Sửa credential/identity |
| Authorization Failed | Không đủ quyền | Sửa scope/role |
| Network Unavailable | Không kết nối được | Điều tra DNS/TLS/proxy/firewall |
| Queued/Delayed | Đã nhận nhưng chưa xử lý | Theo dõi queue và deadline |
| Report Missing/Stale | Không có bằng chứng mới, đúng revision | Chạy lại hoặc sửa pipeline |
| Canceled/Timed Out | Không có kết quả cuối đáng tin | Điều tra timeout và quyết định retry |

Không được biến Analysis Error thành Quality Gate Passed. Cũng không nên hiển thị Analysis Error như thể source code vi phạm quality gate.

### 14.1. Fail closed hay fail open?

Đối với required checks, tổ chức cần quyết định rõ khi inspection unavailable:
- **Fail closed:** không cho merge nếu không có kết quả bắt buộc.
- **Fail open có kiểm soát:** cho phép bypass trong tình huống được phê duyệt, có audit, phạm vi và thời hạn.

Fail open không nên xảy ra tự động chỉ vì timeout. Cần người có thẩm quyền phê duyệt và follow-up scan sau khi dịch vụ phục hồi.

### 14.2. Trạng thái trung gian phải rõ

Pending, unavailable, error và stale cần được thể hiện riêng. Trạng thái không xác định không nên được diễn giải thành pass.

## 15. Quy trình chẩn đoán theo thứ tự

Dùng một trình tự nhất quán giúp giảm thao tác ngẫu nhiên.

1. **Xác định phạm vi:** một job, một repository, một region hay nhiều tenant?
2. **Ghi nhận định danh:** CI run, commit SHA, request ID, analysis ID.
3. **Xác định tầng cuối cùng thành công:** runner, DNS, TCP, TLS, API, queue hay worker.
4. **Phân loại lỗi:** timeout, 401/403, network, 429/5xx, queue delay.
5. **So sánh với lần chạy khỏe:** runner, token, endpoint, payload và tool version.
6. **Kiểm tra thay đổi gần đây:** token rotation, firewall, proxy, deployment, quota, analyzer upgrade.
7. **Thu thập log có tương quan:** client, proxy, API, queue và worker nếu có.
8. **Áp dụng hành động ít rủi ro:** sửa cấu hình, giảm concurrency hoặc retry có giới hạn.
9. **Xác minh cùng commit:** chạy lại và đối chiếu report/status.
10. **Ghi root cause và prevention:** cập nhật runbook, alert hoặc capacity plan.

Không thay đổi nhiều thành phần cùng lúc nếu chưa cần. Việc đó làm mất khả năng xác định nguyên nhân gốc.

## 16. Bảng triệu chứng và hướng điều tra

| Triệu chứng | Tầng nghi ngờ | Bằng chứng cần lấy | Hướng xử lý |
|---|---|---|---|
| DNS lookup failed | DNS/runner | Resolver, hostname, timestamp | Sửa DNS hoặc runner network |
| Connection refused | Port/firewall/service | TCP test, listener, LB log | Kiểm tra port, route, service |
| TLS handshake failed | Certificate/proxy | Certificate chain, TLS log | Cập nhật CA/cấu hình proxy |
| HTTP 401 | Authentication | Token expiry, issuer/audience | Cấp credential hợp lệ |
| HTTP 403 | Authorization | Role, scope, project access | Cấp quyền tối thiểu phù hợp |
| HTTP 407 | Proxy auth | Proxy response, proxy identity | Sửa proxy credential |
| HTTP 429 | Rate limit | Retry-After, quota, concurrency | Giảm tải và backoff |
| HTTP 502/503/504 | Gateway/server | Request ID, upstream health | Kiểm tra server/gateway |
| Analysis pending lâu | Queue | Analysis ID, queue wait | Kiểm tra capacity/scheduler |
| Analysis running lâu | Worker/analyzer | Execution duration, worker log | Kiểm tra workload/resource |
| Report upload thành công nhưng status thiếu | Callback/status publisher | Analysis ID, SHA, status API log | Kiểm tra permission/callback |
| Gate pass trên commit cũ | Status mapping | Commit SHA và run ID | Sửa check association |

## 17. Ví dụ: 401 sau khi rotate token

Pipeline trước đây chạy thành công. Sau khi security team rotate token, scanner trả HTTP 401.

Điều tra:
1. Xác nhận thời điểm lỗi trùng với token rotation.
2. Kiểm tra CI secret đã được cập nhật ở đúng environment chưa.
3. Kiểm tra job có đọc secret mới hay còn dùng variable cũ.
4. Xác minh token chưa hết hạn và đúng audience.
5. Kiểm tra token không bị cắt do ký tự đặc biệt hoặc newline.
6. Chạy một job xác minh với output đã che secret.
7. Thu hồi token cũ sau khi xác nhận integration hoạt động.

Không in token ra log để so sánh. Có thể kiểm tra fingerprint hoặc metadata an toàn nếu hệ thống hỗ trợ.

## 18. Ví dụ: 403 chỉ xảy ra trên pull request từ fork

PR nội bộ chạy analysis thành công, nhưng PR từ fork trả 403 hoặc không có credential.

Khả năng:
- CI không cấp secret cho fork.
- Git App chưa được cài cho repository nguồn.
- Token không có quyền ghi status cho fork.
- Workflow chạy trong untrusted context.

Cách xử lý:
- Kiểm tra chính sách secret của CI.
- Giữ job fork ở chế độ không có quyền ghi.
- Chạy kiểm tra có credential trong trusted workflow sau approval.
- Không cấp token quản trị cho code từ fork.
- Hiển thị trạng thái chưa thể phân tích rõ ràng để maintainer xử lý.

## 19. Ví dụ: 504 do queue chậm

Nhiều PR đồng thời được gửi tới analyzer. Scanner upload hoàn tất, server cấp analysis ID, nhưng polling liên tục nhận 504 hoặc trạng thái pending kéo dài.

Điều tra:
- So sánh queue depth và queue wait P95.
- Kiểm tra worker utilization.
- Kiểm tra database/storage latency.
- Xem có một số analysis lớn chiếm worker không.
- Kiểm tra deployment hoặc maintenance.
- So sánh region/tenant bị ảnh hưởng.

Xử lý:
- Giảm concurrency của CI theo quota.
- Tôn trọng Retry-After và dùng backoff.
- Giảm polling frequency.
- Yêu cầu platform owner tăng capacity hoặc xử lý queue.
- Giữ analysis ID để kiểm tra kết quả đã submit, tránh tạo analysis trùng.

Không nên tăng polling liên tục hoặc submit lại cùng payload mỗi khi một lần poll timeout.

## 20. Runbook xử lý incident

Một runbook ngắn có thể dùng khi pipeline inspection gặp sự cố.

### 20.1. Triage ban đầu

- Xác định mức ảnh hưởng: một PR, một project hay toàn hệ thống.
- Ghi run ID, commit SHA, request ID và analysis ID.
- Ghi HTTP status/error code.
- Kiểm tra trạng thái dịch vụ và thông báo bảo trì.
- Xác định có thay đổi credential, network hoặc policy gần đây không.
- Phân loại lỗi và chỉ định owner.

### 20.2. Giảm tác động

- Dừng retry storm.
- Giới hạn concurrency nếu queue quá tải.
- Không tạo analysis trùng.
- Không tắt TLS validation.
- Không mở rộng token scope quá mức.
- Không tự động bypass required check.
- Dùng quy trình emergency waiver đã được phê duyệt nếu cần.

### 20.3. Khôi phục

- Xác minh DNS/TLS/API.
- Sửa credential hoặc permission nếu cần.
- Xác nhận queue đang xử lý.
- Kiểm tra analysis hoàn tất.
- Xác minh report thuộc đúng commit SHA.
- Xác nhận quality gate result.
- Cập nhật PR status.
- Chạy lại các analysis còn thiếu.

### 20.4. Sau incident

- Ghi root cause và contributing factors.
- Đo thời gian phát hiện và phục hồi.
- Xác định retry có tạo request trùng không.
- Review các PR đã dùng waiver.
- Chạy lại scan cho revision đã merge nếu cần.
- Cập nhật alert, capacity, timeout budget hoặc runbook.

## 21. Escalation và thông tin gửi platform team/vendor

Một yêu cầu hỗ trợ tốt cần đủ dữ liệu để người vận hành truy vấn log.

Gửi:
- Thời điểm UTC và khoảng thời gian.
- Project/repository key.
- CI provider, workflow, run ID.
- Commit SHA.
- Scanner/analyzer version.
- Endpoint/region.
- Request ID/trace ID/analysis ID.
- HTTP status và error code.
- Queue state và thời gian chờ nếu có.
- Số lần retry.
- Phạm vi ảnh hưởng.
- Các bước đã thử và kết quả.

Không gửi:
- Token hoặc password.
- Private key.
- Toàn bộ environment dump.
- Source code không cần thiết.
- Log chứa dữ liệu nhạy cảm chưa được làm sạch.

### 21.1. Xác định mức độ ưu tiên

Có thể phân loại:
- Một PR bị chậm, có workaround an toàn.
- Một repository không thể scan.
- Nhiều repository/region cùng bị ảnh hưởng.
- Required security inspection bị gián đoạn.
- Kết quả gate sai hoặc status gắn nhầm commit.

Mức độ ưu tiên cần theo impact và policy nội bộ, không chỉ theo mã HTTP.

## 22. Phòng ngừa timeout và lỗi lặp lại

Sau khi xử lý incident, cải thiện khả năng phát hiện sớm.

### 22.1. Health check

Theo dõi:
- API availability.
- Authentication service health.
- Queue depth và wait.
- Worker heartbeat.
- Analysis completion.
- Storage/database health.
- Status callback delivery.

Health check cần phản ánh các chức năng quan trọng. API trả 200 không đồng nghĩa worker queue hoặc report persistence đang hoạt động bình thường.

### 22.2. Alert

Alert hữu ích khi:
- Queue wait P95 vượt mục tiêu.
- 401/403 tăng đột ngột.
- 429 tăng theo tenant.
- 5xx rate vượt ngưỡng.
- Scan completion giảm.
- Report freshness giảm.
- Worker utilization kéo dài ở mức cao.
- Analysis pending vượt deadline.

Alert nên có owner, severity, runbook và điều kiện đóng.

### 22.3. Capacity planning

Dự báo:
- PR/commit mỗi giờ.
- Scan concurrency.
- Kích thước repository.
- Full scan so với incremental scan.
- Peak trước release.
- Số tenant/project.
- Worker throughput.
- Queue wait target.

Không chỉ capacity theo số worker. Database, storage, network và license quota cũng có thể là bottleneck.

## 23. Những lỗi vận hành thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Retry vô hạn khi 401/403 | Tốn thời gian và tạo log nhiễu | Sửa credential/permission |
| Tăng timeout cho mọi lỗi | Che nguyên nhân và giữ job lâu | Phân loại timeout theo tầng |
| Retry đồng thời ở nhiều layer | Retry storm | Một retry budget có phối hợp |
| Poll queue quá thường xuyên | Tăng tải API | Poll interval và backoff hợp lý |
| Tắt TLS verification | Mất xác thực endpoint | Cài CA và sửa certificate chain |
| Cấp token admin cho scanner | Blast radius lớn | Token scope tối thiểu |
| In token vào debug log | Rò rỉ credential | Redact secret |
| Coi 5xx là quality gate fail | Nhầm lỗi hạ tầng với lỗi mã | Trạng thái Analysis Error riêng |
| Coi timeout là pass | Merge không có evidence | Giữ pending/error hoặc waiver có kiểm soát |
| Tăng concurrency khi queue nghẽn | Làm saturation nặng hơn | Giảm tải và kiểm tra capacity |
| Submit lại khi chưa biết request cũ | Duplicate analysis | Dùng request/analysis ID |
| Chỉ xem client log | Không thấy queue/server root cause | Correlate client và server log |
| Không ghi commit SHA | Khó xác minh report | Gắn SHA, run ID và analysis ID |

## 24. Checklist chẩn đoán timeout, auth, network và queue

- [ ] Đã ghi CI run ID, commit SHA, request ID và analysis ID.
- [ ] Đã xác định tầng cuối cùng thành công trong luồng xử lý.
- [ ] Đã phân biệt connect, TLS, read, upload và job timeout.
- [ ] Đã ghi timestamp UTC và timeline.
- [ ] Đã phân loại 401, 403, 407, 429 và 5xx.
- [ ] Credential được kiểm tra mà không in secret ra log.
- [ ] Scope/role của service account được xác minh.
- [ ] Fork/untrusted PR không được cấp secret vượt quyền.
- [ ] DNS, TCP, TLS, proxy và firewall được kiểm tra theo thứ tự.
- [ ] Certificate validation vẫn được bật.
- [ ] Retry có giới hạn, backoff, jitter và tôn trọng Retry-After.
- [ ] Đã kiểm tra idempotency trước khi submit lại.
- [ ] Queue wait được phân biệt với execution duration.
- [ ] Có bằng chứng về queue depth/worker health nếu sự cố phía server.
- [ ] Quality Gate Failed được tách khỏi Analysis Error/Unavailable.
- [ ] Missing hoặc stale report không được coi là Passed.
- [ ] Bypass chỉ theo quy trình được phê duyệt và có audit.
- [ ] Report cuối khớp commit SHA và analysis ID.
- [ ] Incident có root cause, owner và follow-up prevention.
- [ ] Log chia sẻ đã được làm sạch secret và dữ liệu nhạy cảm.

Chẩn đoán sự cố continuous inspection cần đi từ bằng chứng đến đúng tầng, thay vì chỉ tăng timeout hoặc retry cho đến khi pipeline xanh. 401/403 thường cần kiểm tra identity và permission; lỗi DNS/TLS/proxy cần kiểm tra đường truyền; 429 và queue wait cao cần quản lý tải; 5xx cần đối chiếu gateway, API, worker và storage. Khi có request ID, analysis ID, commit SHA, timeline và metric theo từng chặng, nhóm có thể tìm nguyên nhân nhanh hơn. Quan trọng nhất, lỗi hạ tầng phải được thể hiện là trạng thái không có kết quả đáng tin, tách biệt với quality gate fail hoặc pass, để mọi quyết định merge vẫn dựa trên bằng chứng đúng của commit đang được kiểm tra.

