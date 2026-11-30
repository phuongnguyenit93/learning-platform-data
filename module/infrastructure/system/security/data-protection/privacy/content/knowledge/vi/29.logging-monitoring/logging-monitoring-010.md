# Kiểm tra log trong môi trường thật

## 1. Mục tiêu và bối cảnh

Trong production, nhật ký (log) và dữ liệu giám sát giúp phát hiện sự cố, kiểm toán, điều tra truy cập bất thường và theo dõi chất lượng hệ thống. Nhưng chính log có thể trở thành một **bản sao dữ liệu cá nhân** nằm ngoài quy trình quản lý dữ liệu chính: URL chứa email, số điện thoại trong thông điệp lỗi, nội dung request/response, token phiên, địa chỉ IP, dữ liệu truy vấn hoặc thông tin trong stack trace. Người được quyền xem dashboard có thể vô tình tiếp cận dữ liệu họ không được phép đọc trong ứng dụng.

Bài học thuộc chương **Nhật ký và giám sát** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trong bối cảnh bảo vệ quyền riêng tư suốt vòng đời dữ liệu cá nhân, kiểm tra log phải gắn với mục đích xử lý, giảm thiểu thu thập, thông báo minh bạch và quyền chủ thể dữ liệu, **Privacy by Design**, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư. Mục tiêu là giữ đủ tín hiệu vận hành và an ninh với **ít dữ liệu cá nhân cần thiết nhất**, không phải tắt mọi hoạt động ghi log.

Sau khi học, người đọc có thể:

1. Xác định các nơi phát sinh, trung chuyển, lưu trữ, hiển thị và xuất log trong môi trường thật.
2. Thực hiện kiểm tra log có kiểm soát, ưu tiên quyền chỉ đọc và dữ liệu thử được cho phép.
3. Nhận diện định danh, dữ liệu nhạy cảm, bí mật xác thực và nguy cơ liên kết trong log, trace, metric và cảnh báo.
4. Đánh giá quyền truy cập, chia sẻ, thời hạn lưu giữ/xóa và các bản sao log.
5. Ghi nhận phát hiện, lựa chọn hướng xử lý và xác minh lại mà không làm rò rỉ thêm dữ liệu.

## 2. Vì sao kiểm thử ở staging chưa đủ?

Cấu hình production có thể khác local hoặc staging: reverse proxy bật access log nguyên URL, API gateway ghi header khi lỗi, agent APM tự thu thập các thuộc tính HTTP, logger chuyển sang debug trong sự cố, middleware in toàn bộ đối tượng request, hoặc hệ thống cảnh báo đẩy thông tin sang ticket/chat bên thứ ba.

Một màn hình có thể mask email thành **m•••@example.test**, trong khi access log của gateway vẫn ghi đầy đủ email ở query string. Vì thế, kiểm tra **cách giao diện hiển thị** không thay thế kiểm tra **những giá trị thực sự được ghi và truyền đi**.

| Mục đích | Trường log thường hữu ích | Giá trị cần tránh ghi mặc định |
| --- | --- | --- |
| Theo dõi API | Timestamp, service, route dạng mẫu, HTTP status, latency, request ID ngẫu nhiên | Request body, full query string, toàn bộ headers |
| Điều tra đăng nhập | Event type, outcome, thời điểm, thông tin kiểm toán được bảo vệ nếu thật sự cần | Password, OTP, access/refresh token, cookie phiên |
| Theo dõi lỗi | Mã lỗi chuẩn hóa, operation, thời điểm, số lần xảy ra | Exception text và stack trace chứa payload người dùng |
| Kiểm toán phân quyền | Loại hành động, kết quả, actor ID được kiểm soát, loại tài nguyên | Nguyên nội dung hồ sơ người dùng |
| Giám sát hiệu năng | Latency, số request, trạng thái, tên service | Dữ liệu cá nhân dùng làm tag/metric label |

**Không phải mọi định danh trong audit log đều bị cấm tuyệt đối.** Hệ thống có thể cần biết ai thực hiện một hành động để điều tra hoặc đáp ứng nghĩa vụ áp dụng. Khi đó phải xác định cơ sở xử lý, giảm thiểu nội dung, tách quyền truy cập, bảo vệ và giới hạn thời hạn lưu giữ. Định danh đã băm hay giả danh hóa vẫn có thể là dữ liệu cá nhân nếu còn khả năng liên kết.

## 3. Lập bản đồ luồng log production

~~~mermaid
flowchart TD
    A[Ứng dụng và API] --> C[Stdout, file, agent]
    B[Gateway, LB, WAF, DB, queue] --> C
    C --> D[Collector và bộ xử lý]
    D --> E[Kho log và chỉ mục]
    D --> F[APM, SIEM, nhà cung cấp]
    E --> G[Dashboard và cảnh báo]
    F --> G
    E --> H[Export, snapshot, archive]
    G --> I[Ticket, chat, báo cáo]
    E --> J[Backup và cache]
~~~

Hãy xác định toàn bộ **nguồn → collector → storage → truy vấn/hiển thị → chia sẻ/xuất → backup/archive**. Không kết luận hệ thống an toàn chỉ vì một dashboard không hiển thị dữ liệu nhạy cảm.

| Điểm trong luồng | Câu hỏi cần xác minh |
| --- | --- |
| Application logger | Có ghi request/response body, dữ liệu đối tượng, exception message, ID ổn định hoặc thông tin người dùng? |
| API gateway, load balancer, reverse proxy | Có lưu đường dẫn đầy đủ, query string, header xác thực, IP ở mức quá chi tiết? |
| Database audit/query log | Có in giá trị tham số SQL, kết quả truy vấn, mẫu tìm kiếm của người dùng? |
| Trace/APM/error reporting | Span attributes, baggage, tags, breadcrumbs, stack trace có chứa PII/secret? |
| Collector/forwarder | Trường nào được loại ở nguồn, trường nào mới được mask sau khi đã truyền? Có queue/retry lưu bản thô? |
| Index/dashboard | Ai được xem trường gốc? Bộ lọc chỉ giới hạn UI hay cũng giới hạn quyền truy vấn dữ liệu? |
| Alert, ticket, chat/email | Có tự sao chép payload hoặc dữ liệu định danh vào thông báo? |
| Snapshot, backup, archive | Thời hạn, quyền đọc và cách xóa bản sao có tuân theo chính sách? |

## 4. Các loại dữ liệu phải rà soát

| Nhóm | Ví dụ | Nguyên tắc xử lý |
| --- | --- | --- |
| **Bí mật xác thực** | Mật khẩu, mã OTP, API key, bearer token, cookie phiên, private key | Không ghi; nếu phát hiện, đánh giá khả năng lộ và thu hồi/luân chuyển theo quy trình sự cố. |
| **Định danh trực tiếp** | Họ tên, email, số điện thoại, số giấy tờ, địa chỉ | Không ghi mặc định; chỉ giữ khi có nhu cầu hợp lệ rõ ràng và được bảo vệ. |
| **Thuộc tính nhạy cảm** | Hồ sơ sức khỏe, thông tin tài chính, dữ liệu trẻ em, nội dung cá nhân riêng tư | Tránh ghi; xem xét đánh giá tác động quyền riêng tư cho xử lý có rủi ro cao. |
| **Quasi-identifier** | IP, mốc thời gian chính xác, tọa độ, chức danh hiếm, user agent, device ID | Đánh giá khả năng kết hợp thành tổ hợp định danh; giảm độ chi tiết khi được. |
| **Mã giả danh** | Hash email, ID nội bộ, token ổn định, correlation ID gắn với người | Vẫn có thể nối hành vi và tái định danh; kiểm soát người nhận và mục đích. |
| **Dữ liệu vận hành** | Event type, route template, status code, latency, service | Ưu tiên trường chuẩn hóa không lấy trực tiếp input người dùng. |

Đừng mặc định một chuỗi hash của email là vô danh: miền giá trị có thể dễ đoán; hash ổn định vẫn cho phép liên kết các bảng. Tương tự, bốn chữ số điện thoại cuối kết hợp địa điểm và thời điểm có thể phân biệt một cá nhân.

## 5. Quy trình kiểm tra thực tế: từ chuẩn bị đến xác minh lại

### Bước 0 — Xác nhận phạm vi, quyền và an toàn thao tác

Trước khi truy cập production, phải xác nhận người phụ trách đã giao phạm vi kiểm tra: môi trường, service, khoảng thời gian, các nơi nhận dữ liệu và mục tiêu. Dùng **vai trò chỉ đọc** khi đánh giá. Ưu tiên xem cấu hình, schema và thống kê tổng hợp trước khi mở nội dung sự kiện cụ thể. Không tải toàn bộ log về thiết bị cá nhân.

Nếu cần tạo sự kiện kiểm thử, chỉ dùng tài khoản, endpoint và dữ liệu giả lập được phép trong production, tránh tạo lưu lượng đáng kể hoặc thay đổi hồ sơ người dùng thật. Không bao giờ cố tình ghi mật khẩu, token, hồ sơ y tế hay dữ liệu nhạy cảm **thật** vào log để kiểm tra có rò rỉ không. Nếu không có luồng kiểm thử an toàn, tiếp tục kiểm qua cấu hình và phạm vi đọc được, đồng thời ghi rõ phần chưa xác minh.

Chuẩn bị nơi lưu bằng chứng được bảo vệ, người được xem, thời hạn xóa bằng chứng và đầu mối ứng phó nếu phát hiện bí mật trong log.

### Bước 1 — Kiểm kê nguồn và đối tượng nhận

Với từng nguồn log, ghi: tên dịch vụ, chủ sở hữu, loại log, dữ liệu phát sinh, collector, đích lưu trữ, thời hạn lưu, vai trò xem được và nhà cung cấp ngoài nếu có.

| Nguồn | Dữ liệu chính | Đích nhận | Điều cần kiểm tra |
| --- | --- | --- | --- |
| API ứng dụng | Request summary/error event | Kho log nội bộ | Có in body hoặc exception text? |
| API gateway | Access log | Collector → index | Có full URL/query string/headers? |
| APM/tracing | Span attributes, error report | Nền tảng giám sát | Có tự thu thập user ID hoặc token? |
| Security audit | Authentication và access denial | SIEM | Actor ID, phân quyền và thời hạn lưu có phù hợp? |
| Cảnh báo | Alert/ticket | Công cụ hỗ trợ | Có sao chép dữ liệu cá nhân sang dịch vụ khác? |

### Bước 2 — Đọc cấu hình và schema trước khi mở giá trị

Đối chiếu danh sách trường cho phép với cấu hình thực tế. Structured logging tạo điều kiện kiểm soát nhưng trường tự do như **message**, **error_detail**, **path**, **custom_tag**, **trace_attribute** vẫn có thể chứa input nhạy cảm.

Ưu tiên rà soát:

1. Middleware tự động log nguyên request/response hoặc serialize nguyên object.
2. Log level debug/trace và quy trình bật debug khi khắc phục sự cố.
3. Error logger ghi exception message/stack trace có chứa dữ liệu người dùng.
4. Gateway ghi các header Authorization, Cookie, Set-Cookie và query string.
5. Database query log chứa giá trị ràng buộc của câu truy vấn.
6. Trace span attributes, baggage, event tags và breadcrumbs của APM.
7. Collector, queue đệm, retry, exporter, hệ thống ticket và công cụ bên thứ ba.

Nếu mask xảy ra **sau** khi gửi dữ liệu tới nơi không có nhu cầu xử lý, dữ liệu đã bị nhân bản và cần đánh giá rủi ro ở nơi nhận.

### Bước 3 — Lấy mẫu một cách hạn chế

Chọn khoảng thời gian ngắn, một service và một loại sự kiện trong phạm vi được phép. Chỉ lấy các trường phục vụ mục tiêu kiểm tra. Khi có luồng thử được phê duyệt, dùng **correlation ID do server tạo** để tìm đúng sự kiện; không dùng email, số điện thoại hoặc mã phiên làm mã tương quan.

Ví dụ sự kiện **giả lập** đủ phục vụ theo dõi latency:

~~~json
{
  "timestamp": "2026-11-30T03:00:00Z",
  "service": "profile-api",
  "environment": "prod",
  "event": "request_completed",
  "route_template": "/v1/profiles/{profile_id}",
  "method": "PATCH",
  "status_code": 200,
  "latency_ms": 47,
  "correlation_id": "generated-per-request"
}
~~~

Giá trị correlation ID ở đây chỉ là ký hiệu minh họa. Hệ thống thật nên tạo một giá trị ngẫu nhiên cho từng request, kiểm tra độ dài/định dạng nếu có đầu vào từ client và tránh gắn dữ liệu nhận diện vào mã này. **Route dạng mẫu** khác đường dẫn thật chứa ID hồ sơ.

### Bước 4 — Tìm dấu hiệu ghi ngoài mục đích

Kết hợp **kiểm code/config**, **rà soát schema và mẫu đã được cấp quyền**, **thử nghiệm end-to-end với dữ liệu giả lập**. Không có một công cụ quét PII hay regex nào phát hiện chắc chắn mọi trường hợp; quy tắc có thể bỏ sót hoặc báo nhầm.

Ví dụ log có vấn đề (chỉ là **dữ liệu giả lập đã biên tập cho bài học**):

~~~text
2026-11-30T03:00:00Z INFO profile-api
PATCH /v1/profiles/123?email=test.person@example.test
headers={Authorization: Bearer <VALUE_REMOVED_FROM_EXAMPLE>}
request_body={...}
~~~

Lỗi thiết kế là ghi query string, header xác thực và body không cần thiết. Ký hiệu che trong ví dụ **không chứng minh production thực tế đã redaction**. Không sao chép token hoặc thông tin cá nhân thật sang báo cáo.

Đầu ra thích hợp hơn cho nhu cầu theo dõi request:

~~~text
2026-11-30T03:00:00Z INFO
event=request_completed service=profile-api
route_template=/v1/profiles/{profile_id}
status_code=200 latency_ms=47 correlation_id=<random-request-id>
~~~

**Không dựa riêng vào lớp che ở dashboard.** Có thể dashboard chỉ hiển thị các dấu chấm nhưng API truy vấn thô, index, collector, cache hoặc archive vẫn chứa dữ liệu gốc.

### Bước 5 — Kiểm tra quyền truy cập và đường xuất dữ liệu

Xác minh với vai trò được cấp phép, tốt nhất dùng tài khoản kiểm thử có quyền tương ứng:

| Điểm kiểm tra | Câu hỏi |
| --- | --- |
| Truy cập index | Ai được đọc log thô, log đã lọc, audit log và trace? |
| Dashboard | Role viewer có nhìn được trường nhạy cảm, lịch sử truy vấn hoặc bảng cũ? |
| Tải và xuất | Ai có thể export CSV, tạo snapshot, chia sẻ dashboard hoặc gọi API truy vấn? |
| Hệ thống tích hợp | Exporter và nhà cung cấp có quyền nào, xử lý ở đâu, có gửi tiếp dữ liệu không? |
| Kiểm toán quản trị | Có log về thay đổi quyền, cấu hình lưu giữ, tạo API key hoặc thao tác xuất không? |

Log kiểm toán/an ninh đôi khi phải lưu danh tính người thực hiện. Khi đó nên bảo vệ trong vùng truy cập riêng, giữ tối thiểu các trường cần cho kiểm toán và giám sát các thao tác đọc/xuất.

### Bước 6 — Kiểm tra lưu giữ và xóa trên mọi bản sao

Thời hạn lưu phải dựa trên mục đích và nghĩa vụ áp dụng. Rà soát đồng thời application log, collector, index, cache, archive, snapshot, backup, export và dữ liệu tại vendor. Một index xóa sau 30 ngày không chứng minh toàn bộ dữ liệu biến mất sau 30 ngày nếu snapshot có thời hạn khác.

- Có chính sách tự hết hạn/xóa, chủ sở hữu và bằng chứng thực thi không?
- Có trường hợp lưu giữ hợp lệ để phục vụ điều tra sự cố, kiểm toán hoặc nghĩa vụ pháp lý không?
- Quyền của chủ thể dữ liệu và quy trình xử lý yêu cầu được xem xét đối với dữ liệu log liên quan như thế nào?
- Bản sao cũ, log đã export hoặc archive có chính sách xóa/bảo vệ riêng không?

**Không tự ý xóa hoặc sửa production log để che giấu phát hiện.** Log có thể là bằng chứng điều tra, và việc xóa phải theo quy trình có thẩm quyền.

### Bước 7 — Ghi nhận phát hiện và kiểm chứng sau sửa

Mỗi phát hiện cần có: nguồn/đích, phạm vi thời gian, tên trường hoặc loại dữ liệu, rủi ro, cách tái hiện an toàn, chủ sở hữu, hành động khắc phục, trạng thái và kết quả đọc lại. Bằng chứng ưu tiên là **cấu hình, schema, số đếm tổng hợp, event giả lập hoặc ảnh đã biên tập**; tuyệt đối không sao chép token hay hồ sơ người thật không cần thiết.

Trình tự khắc phục điển hình là **ngăn ghi tại nguồn → lọc bổ sung ở collector → giới hạn quyền đọc/xuất → rà soát dữ liệu lịch sử → kiểm lại toàn luồng**. Sửa code hôm nay không tự xóa dữ liệu nhạy cảm được ghi hôm qua.

## 6. Ví dụ tạo log theo danh sách trường cho phép

Ví dụ Python sau minh họa **chỉ ghi trường được chọn trước**. Tên operation và route được cố định trong code; không serialize nguyên request, exception hoặc hồ sơ người dùng:

~~~python
import json
import logging
import time
import uuid
from datetime import datetime, timezone

logger = logging.getLogger("privacy_safe")
logger.setLevel(logging.INFO)

ROUTES = {
    "update_profile": "/v1/profiles/{profile_id}",
    "create_session": "/v1/sessions",
}
OUTCOMES = {"success", "denied", "error"}


def new_correlation_id() -> str:
    # Mã do server tạo cho một request, không lấy từ email hoặc user ID.
    return str(uuid.uuid4())


def emit_operation_event(
    operation: str,
    outcome: str,
    http_status: int,
    latency_ms: int,
    correlation_id: str,
) -> None:
    if operation not in ROUTES or outcome not in OUTCOMES:
        raise ValueError("Loại sự kiện không được cho phép")
    if not isinstance(http_status, int) or not 100 <= http_status <= 599:
        raise ValueError("Mã trạng thái không hợp lệ")
    if not isinstance(latency_ms, int) or latency_ms < 0:
        raise ValueError("Độ trễ không hợp lệ")
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "operation_completed",
        "operation": operation,
        "route_template": ROUTES[operation],
        "outcome": outcome,
        "status_code": http_status,
        "latency_ms": latency_ms,
        "correlation_id": correlation_id,
    }
    logger.info(json.dumps(record, ensure_ascii=False))


request_id = new_correlation_id()
started = time.monotonic()
# ... Xử lý nghiệp vụ; không đưa request body cho logger ...
elapsed_ms = int((time.monotonic() - started) * 1000)
emit_operation_event("update_profile", "success", 200, elapsed_ms, request_id)
~~~

Đây là **mẫu thiết kế**, chưa phải cấu hình production hoàn chỉnh. Trên hệ thống thật, phải bảo vệ nơi lưu log, kiểm soát correlation ID tại biên tin cậy, thống nhất schema, xử lý lỗi sinh log và kiểm tra những thư viện khác có ghi dữ liệu thô ngoài hàm này không. Nếu phải ghi stack trace, cần tránh đưa input nhạy cảm vào exception message.

### 6.1. Truy vấn tổng hợp trước khi mở dòng log

Ví dụ SQL minh họa trên **bảng log đã chuẩn hóa và cấp quyền**:

~~~sql
SELECT service, event, status_code, COUNT(*) AS event_count
FROM approved_log_events
WHERE event_time >= :from_time
  AND event_time < :to_time
  AND environment = 'prod'
GROUP BY service, event, status_code
ORDER BY event_count DESC;
~~~

Truy vấn trả số lượng theo loại sự kiện mà không hiển thị nội dung hồ sơ. Nếu cần quét tìm PII/secret, nên dùng công cụ được phê duyệt và ưu tiên báo cáo **số lượng phát hiện theo rule, trường và dịch vụ**. Chỉ mở mẫu khi thật sự cần, theo quyền truy cập và quy trình xử lý bằng chứng; không chép giá trị nhạy cảm vào hệ thống giám sát của chính bộ quét.

### 6.2. Kiểm chứng end-to-end bằng sự kiện giả lập

1. Tạo yêu cầu giả lập trên endpoint và tài khoản thử đã được cho phép, với request ID do server tạo.
2. Xác minh application log chỉ có các trường trong allowlist.
3. Kiểm tra gateway, collector, APM và index có tự thêm query string, headers, payload hay không.
4. Kiểm tra đường đi tới dashboard, alert và exporter trong phạm vi được phép.
5. Đánh dấu **đạt/chưa đạt/chưa xác minh** cho từng điểm, ghi rõ thời điểm và giới hạn kết luận.

## 7. Phân biệt log vận hành và log kiểm toán

| Tiêu chí | Log vận hành | Log kiểm toán/an ninh |
| --- | --- | --- |
| Mục đích | Debug, hiệu năng, độ tin cậy | Truy vết hành động, phát hiện lạm dụng, kiểm tra quyền |
| Định danh | Thường hạn chế, ưu tiên request ID | Có thể cần actor/resource ID được bảo vệ |
| Quyền xem | Nhóm vận hành theo nhu cầu | Nhóm an ninh, kiểm toán hoặc vai trò đặc thù |
| Lưu giữ | Theo nhu cầu vận hành và chính sách | Theo nhu cầu an ninh, kiểm toán, nghĩa vụ áp dụng |
| Rủi ro | Input người dùng lẫn trong log lỗi | Theo dõi hành vi lâu dài hoặc truy cập sai mục đích |

Không xóa mọi định danh khỏi audit trail nếu điều đó phá vỡ khả năng xác minh truy cập trái phép. Cần xác định **dữ liệu tối thiểu thực sự cần cho kiểm toán**, tách quyền truy cập và bảo vệ riêng. Ngược lại, nhu cầu kiểm toán không hợp thức hóa việc giữ toàn bộ request body trong mọi log vận hành.

## 8. Phát hiện thường gặp và hướng xử lý

| Phát hiện giả định | Tác động | Hướng xử lý |
| --- | --- | --- |
| Access log ghi token trên URL hoặc header | Có thể dẫn tới lộ bí mật truy cập | Ngừng ghi tại nguồn, khoanh vùng bản đã tồn tại, đánh giá thu hồi/luân chuyển và xử lý sự cố. |
| Logger in nội dung hồ sơ sức khỏe | Nhân bản dữ liệu nhạy cảm sang kho log | Bỏ log body, rà soát phạm vi đã ghi, giới hạn quyền và thời hạn lưu. |
| Tracing tự ghi email trong span | Liên kết danh tính xuyên các service, chia sẻ sang vendor | Cấu hình thuộc tính trace, kiểm tra exporter và dữ liệu lịch sử. |
| Debug log bật rồi không tắt | Tăng khối lượng và mức nhạy cảm của log | Khôi phục log level phù hợp, đánh giá dữ liệu đã phát sinh. |
| Role viewer đọc được audit index thô | Truy cập ngoài mục đích | Sửa RBAC, kiểm tra lịch sử truy vấn và xuất. |
| Index xóa 30 ngày nhưng snapshot tồn tại lâu dài | Sai lệch mục tiêu lưu giữ/xóa | Đồng bộ chính sách lifecycle ở bản sao và bên nhận. |

Phân loại mức ưu tiên theo khối lượng dữ liệu, tính nhạy cảm, số người có thể tiếp cận, thời gian phơi lộ và khả năng khai thác. Nếu log chứa **bí mật xác thực còn hiệu lực** hoặc thông tin nhạy cảm đang được chia sẻ rộng, cần theo quy trình xử lý sự cố phù hợp, đồng thời giữ nguyên chứng cứ khi có nghĩa vụ lưu giữ.

## 9. Câu hỏi về vòng đời dữ liệu và quyền riêng tư

### 9.1. Thu thập và mục đích

- Mỗi nguồn log có mục đích, owner và danh sách trường được phép không?
- Có dữ liệu thu chỉ để “dễ debug” nhưng không cần cho nhiệm vụ vận hành không?
- Nâng cấp SDK, bật debug hoặc thay đổi middleware có làm tăng trường thu thập không?
- Dữ liệu cá nhân có thể bị đưa vào trường tự do như message hoặc error_detail không?

### 9.2. Minh bạch và quyền chủ thể dữ liệu

- Việc ghi log có được xem xét trong hoạt động xử lý dữ liệu và thông báo quyền riêng tư theo yêu cầu áp dụng chưa?
- Dữ liệu log liên quan có nằm trong phạm vi quy trình thực hiện quyền chủ thể dữ liệu không?
- Trường hợp giữ log vì an ninh, điều tra hoặc nghĩa vụ hợp lệ đã được ghi rõ lý do và quản lý đúng chưa?

Không được giả định “log được miễn mọi nghĩa vụ quyền riêng tư”. Tính chất dữ liệu, mục đích và quy định áp dụng quyết định nghĩa vụ thực tế.

### 9.3. Truy cập, chia sẻ và lưu giữ

- Ai xem được log thô, bản đã mask, trace và các bản export?
- Có bản sao tại nhà cung cấp ngoài hoặc khu vực xử lý khác không?
- Retention và deletion có hiệu lực tại index, object storage, backup và archive không?
- Khi có sự cố lộ log, có thể nhanh chóng xác định phạm vi, owner và hướng phản ứng không?

### 9.4. Bằng chứng kiểm tra

| Điểm | Bằng chứng tối thiểu | Kết quả minh họa |
| --- | --- | --- |
| Application logger | Schema, cấu hình và sự kiện thử | Đạt: chỉ ghi trường được cho phép |
| API gateway | Cấu hình access log, thử query giả lập | Chưa đạt: ghi full query string |
| APM/tracing | Danh sách attributes truyền đi | Đạt trong phạm vi kiểm: không có email/phone |
| Vai trò viewer | Ma trận RBAC và kiểm tra bằng role tương ứng | Chưa đạt: đọc được audit index thô |
| Retention | Cấu hình lifecycle và bằng chứng xóa | Chưa xác minh: snapshot chưa có owner |

**Phải ghi rõ giới hạn kiểm tra.** Kiểm tra có lấy mẫu tại một khoảng thời gian không thể chứng minh chắc chắn mọi log ở mọi thời điểm đều không chứa dữ liệu nhạy cảm.

## 10. Giám sát liên tục sau lần kiểm tra đầu tiên

Nên theo dõi những chỉ số và thay đổi sau:

- **Tỷ lệ log tuân thủ schema** và số sự kiện có trường ngoài danh sách cho phép.
- **Số nguồn mới/exporter mới** chưa qua rà soát quyền riêng tư.
- **Số phát hiện PII/secret** theo loại quy tắc và nguồn, ở dạng thống kê không chứa bản sao giá trị.
- **Số role/index/dashboard có quyền rộng quá mức**, bao gồm đường export.
- **Tỷ lệ nguồn có retention và xóa được xác minh**, kể cả snapshot/backup.
- **Thời gian khắc phục và kiểm tra lại** sau mỗi phát hiện.

Trong quy trình thay đổi, kiểm tra cấu hình logger và collector khi thêm trường, nâng cấp SDK hoặc mở exporter; thử trên dữ liệu giả lập ở môi trường phù hợp rồi xác minh mẫu ở production. Cảnh báo việc bật log debug, thêm pipeline mới, thay đổi quyền đọc và thay đổi thời hạn lưu giữ. Không thiết kế công cụ quét bằng cách gom toàn bộ giá trị nhạy cảm phát hiện được sang một hệ thống chưa được bảo vệ.

## 11. Tình huống thực hành

### Tình huống A — Nghi vấn token trong access log

Cấu hình gateway có thể ghi toàn bộ query string, trong khi API cũ từng nhận tham số access_token trong URL.

**Cách xử lý:** Không gửi thêm token thật để kiểm tra. Khoanh vùng nguồn, thời gian và đường truyền sang collector; chặn thu thập tại nguồn; đánh giá liệu token còn hiệu lực có bị ghi và xem bởi ai. Nếu được xác nhận, áp dụng quy trình ứng phó, hạn chế phơi lộ và đánh giá thu hồi/luân chuyển, đồng thời bảo vệ chứng cứ cần thiết.

### Tình huống B — Dashboard chỉ hiển thị email đã mask

Dashboard hiển thị **m•••@example.test**, nhưng role viewer có thể truy vấn API trả email đầy đủ từ index.

**Kết luận:** Chưa đạt mục tiêu hạn chế truy cập. Phải kiểm soát ở tầng truy vấn/index và giảm dữ liệu được thu, rà soát bản xuất, sau đó thử lại bằng vai trò thực tế.

### Tình huống C — Xóa index không đồng nghĩa xóa archive

Log debug hết hạn sau 14 ngày trong công cụ tìm kiếm, nhưng cùng dữ liệu được đẩy sang object storage mà chưa có vòng đời xóa rõ ràng.

**Kết luận:** Chưa có cơ sở tuyên bố log chỉ được giữ 14 ngày. Cần xác minh chính sách ở bản sao, chủ sở hữu, nghĩa vụ lưu giữ và quy trình xóa phù hợp.

### Tình huống D — Bật debug khi xử lý lỗi thanh toán

Trong đợt khắc phục lỗi, thư viện ghi toàn bộ đối tượng lỗi, chứa dữ liệu tài chính của người dùng.

**Cách xử lý:** Hạn chế nguồn ghi, xác định các trường và khoảng thời gian đã lưu, người được xem và nơi nhận khác; chuyển sang thông điệp lỗi chuẩn hóa, mã sự kiện và thống kê. Không tạo thêm bản sao payload nhạy cảm để chứng minh phát hiện.

## 12. Câu hỏi tự kiểm tra

1. Log không có email nhưng giữ đường dẫn hồ sơ chứa ID, thời gian chính xác và loại khám. Cần xem thêm điều gì?
2. Nếu phát hiện refresh token thật trong log dùng chung, nên làm gì đầu tiên?
3. Vì sao dashboard chỉ hiện thông tin đã che vẫn chưa đủ để kết luận dữ liệu không bị lộ?
4. Theo dõi độ trễ API có thể dùng những trường nào mà không cần request body?
5. Index xóa sau 30 ngày nhưng snapshot giữ một năm; có nên tuyên bố log chỉ được lưu 30 ngày không?

**Gợi ý đáp án:** (1) Khả năng liên kết ID, quyền truy cập, mức nhạy cảm, trace, các bản sao và nguồn phụ trợ. (2) Theo quy trình sự cố, khoanh vùng và bảo vệ chứng cứ, đánh giá thu hồi/luân chuyển; không tự ý sao chép hoặc xóa token. (3) Vì API, index thô, queue, archive và exporter có thể vẫn giữ giá trị gốc. (4) Timestamp, service, route template, status code, latency, event type và request ID ngẫu nhiên. (5) Không; phải xét toàn bộ bản sao và thời hạn áp dụng.

## 13. Ghi nhớ

**Kiểm tra log production là kiểm tra dòng chảy dữ liệu và quyền riêng tư**, không chỉ đọc vài dòng lỗi trên dashboard. Một hệ thống được quản trị tốt ghi đủ thông tin phục vụ mục đích hợp lệ, giảm dữ liệu cá nhân từ nguồn, bảo vệ các trường thực sự cần thiết, giới hạn quyền xem/xuất, kiểm soát chia sẻ và lưu giữ/xóa xuyên suốt các bản sao.

Hãy bắt đầu từ **mục đích và dữ liệu tối thiểu**, sau đó kiểm tra ứng dụng, gateway, collector, APM, index, dashboard và archive; dùng sự kiện thử được phép, ghi lại bằng chứng giảm thiểu dữ liệu và xác minh sau sửa. Đó là cách áp dụng **Privacy by Design** và trách nhiệm bảo vệ quyền của chủ thể dữ liệu vào hoạt động vận hành hàng ngày.
