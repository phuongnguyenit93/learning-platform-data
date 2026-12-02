# Dữ liệu trong log, metric và trace

## 1. Mục tiêu học tập và bối cảnh

Các hệ thống phần mềm thường phát sinh ba nhóm dữ liệu quan sát được (*observability data*): **log** ghi lại sự kiện, **metric** đo biến động của hệ thống, và **trace** biểu diễn đường đi của một tác vụ qua các thành phần. Chúng rất hữu ích cho vận hành, sửa lỗi, đo hiệu năng và phát hiện sự cố an toàn thông tin. Tuy nhiên, dữ liệu quan sát không tự động vô danh: địa chỉ IP, email, mã tài khoản, lịch sử truy cập, đường dẫn, token, dữ liệu trong thông báo lỗi hay thuộc tính truy vết có thể tiết lộ thông tin của người dùng.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bài **Dữ liệu trong log, metric và trace** nằm trong chương **Khám phá và lập bản đồ dữ liệu**. Nhiệm vụ là nhìn thấy dữ liệu cá nhân xuyên suốt chuỗi **ứng dụng → agent/SDK → collector → nơi lưu → dashboard/alert → bên nhận/bản sao**, sau đó quyết định nên thu gì, giảm gì, ai được xem, giữ bao lâu, xóa ra sao và cách đáp ứng quyền của chủ thể dữ liệu.

Sau bài học, người học có thể:

1. Phân biệt log, metric và trace theo cấu trúc, mục đích và cách chứa dữ liệu cá nhân.
2. Tìm được dữ liệu cá nhân **trực tiếp, gián tiếp, suy luận** và dữ liệu có nguy cơ nhạy cảm trong telemetry.
3. Lập bản đồ nguồn phát sinh, đường truyền, collector, exporter, nơi lưu và bên nhận.
4. Thiết kế **Privacy by Design**: không ghi thông tin không cần thiết, chuẩn hóa thuộc tính, giới hạn quyền, tối thiểu hóa và lưu giữ.
5. Giải thích những rủi ro riêng của **metric labels, trace attributes, baggage, exemplars, session replay và alert**.
6. Phân tích yêu cầu về minh bạch, cơ sở xử lý, quản lý nhà cung cấp, chuyển dữ liệu và thực hiện quyền.
7. Đề xuất kiểm thử, đánh giá tác động quyền riêng tư (PIA/DPIA) và biện pháp ứng phó khi telemetry chứa dữ liệu nhạy cảm.

**Câu hỏi trung tâm:** Một đội vận hành có thể chứng minh rằng telemetry chỉ chứa thông tin thực sự cần cho mục đích đã xác định và chỉ đến những hệ thống, con người, bên nhận được phép hay không?

> **Phạm vi pháp lý:** Tùy bối cảnh, địa chỉ IP, mã người dùng, cookie, định danh thiết bị và dữ liệu kết hợp có thể là dữ liệu cá nhân. Căn cứ xử lý, điều kiện dữ liệu nhạy cảm, thời hạn, quyền, chuyển dữ liệu qua biên giới và ngoại lệ lưu giữ phải đối chiếu pháp luật áp dụng. Các ví dụ trong bài là hướng dẫn kỹ thuật và quản trị, không tự ấn định nghĩa vụ giống nhau cho mọi quốc gia.

## 2. Log, metric và trace khác nhau ra sao?

| Dữ liệu | Mục đích vận hành | Cấu trúc thường gặp | Rủi ro quyền riêng tư |
| --- | --- | --- | --- |
| **Log** | Ghi nhận sự kiện cụ thể: lỗi, đăng nhập, truy cập, thay đổi trạng thái | Timestamp, severity, event, message, attributes | Message tự do, URL, header, body, email, IP, lỗi chứa giá trị nhập |
| **Metric** | Theo dõi tỷ lệ lỗi, độ trễ, lưu lượng và tài nguyên theo thời gian | Tên phép đo, giá trị, nhãn/thuộc tính, thời điểm | Nhãn định danh theo cá nhân, nhóm quá nhỏ, liên kết qua exemplar |
| **Trace** | Tìm điểm chậm/lỗi trong đường đi của một yêu cầu qua nhiều dịch vụ | Trace ID, span ID, duration, attributes, events | URL đầy đủ, thuộc tính người dùng, exception, baggage lan qua ranh giới |

**Log** trả lời “chuyện gì đã xảy ra?”. **Metric** trả lời “xu hướng và quy mô ra sao?”. **Trace** trả lời “tác vụ đã đi qua đâu và ở bước nào có vấn đề?”.

Một metric tổng hợp có thể ít chứa thông tin cá nhân hơn log thô, nhưng nếu gắn email hoặc ID phiên vào nhãn thì nó lại cho phép truy vết từng người. Trace ID được tạo ngẫu nhiên thường không chứa tên, song vẫn có thể liên kết với một tài khoản qua log hoặc hệ thống nghiệp vụ.

### 2.1. Log có cấu trúc

Ví dụ log phục vụ chẩn đoán lỗi:

~~~json
{
  "timestamp": "2026-11-30T02:12:00Z",
  "severity": "WARN",
  "service": "course-api",
  "event": "request_failed",
  "route_template": "/courses/{course_id}",
  "status_code": 503,
  "duration_ms": 932,
  "request_id": "req_example_0042"
}
~~~

Các trường này có thể đủ để khoanh vùng lỗi. **Request ID** cần được tạo không chứa dữ liệu cá nhân trong cấu trúc; khi có khả năng đối chiếu request ID với tài khoản thì vẫn phải quản trị sự liên kết đó.

Ngược lại, ví dụ sau cho thấy telemetry không nên ghi tràn lan:

~~~text
WARN failed URL=/reset-password?token=<reset-token>
DEBUG headers={"Authorization":"Bearer <secret>","Cookie":"session=<secret>"}
ERROR request_body={"email":"learner@example.invalid","health_note":"..."}
~~~

Thông tin giữa dấu góc và địa chỉ example.invalid chỉ là dữ liệu minh họa. Giá trị thật có thể gây lộ thông tin liên hệ, sức khỏe hoặc chiếm đoạt phiên đăng nhập.

### 2.2. Metric có nhãn

Một bộ đếm tổng hợp có thể mang nhãn kỹ thuật:

~~~text
http_requests_total{service="course-api",route="/courses/{id}",status="200"} 1284
~~~

Một bộ đếm cần tránh:

~~~text
http_requests_total{email="learner@example.invalid",session_id="session_example_123"} 1
~~~

Ở ví dụ thứ hai, mỗi email hoặc phiên trở thành một nhãn phân biệt chuỗi thời gian (*time series*). Điều này vừa tăng chi phí lưu trữ do số lượng nhãn biến thiên lớn (*high cardinality*), vừa có thể hình thành hồ sơ hoạt động theo người.

### 2.3. Trace có nhiều span

~~~mermaid
flowchart LR
    A[HTTP POST /enroll] --> B[Span: enrollment-api]
    B --> C[Span: enrollment-service]
    C --> D[Span: database]
    C --> E[Span: notification]
~~~

Trace biểu diễn một hành trình xử lý; mỗi span có thể ghi loại thao tác, thời lượng và mã trạng thái. Điều nguy hiểm là thêm URL chứa tham số riêng tư, giá trị SQL, email, nội dung queue hoặc thông điệp exception có đầu vào người dùng. Một span an toàn không đồng nghĩa cả trace an toàn: cần xem **toàn bộ đường đi và dữ liệu được lan truyền**.

## 3. Dữ liệu cá nhân có thể ẩn trong những trường nào?

Khi khám phá telemetry, không chỉ tìm cột có tên “personal_data”. Hãy kiểm tra các trường được sinh tự động, trường tùy chỉnh và nội dung tự do.

| Vị trí | Ví dụ dữ liệu cần xem xét | Rủi ro |
| --- | --- | --- |
| HTTP access log | IP, full URL, referrer, user agent | Liên kết hoạt động với cá nhân/thiết bị |
| Authentication log | Mã tài khoản, IP, thời gian và thiết bị | Tạo lịch sử đăng nhập, vị trí, thói quen |
| Application message | Email, tên, số điện thoại được ghép trong chuỗi | Lộ thông tin qua log và cảnh báo |
| Request/response capture | Header, cookie, token, form, tệp đính kèm | Lộ bí mật, thông tin nhạy cảm |
| Database diagnostic log | Giá trị truy vấn, tham số, khóa định danh | Sao chép dữ liệu nghiệp vụ vào kho giám sát |
| Exception/stack trace | Thông điệp lỗi, đối số hàm, đường dẫn, local variables | Dữ liệu người dùng xuất hiện trong thông điệp debug |
| Metric labels | User ID, session ID, email, IP, path chứa ID | Theo dõi hoạt động cá nhân và tăng cardinality |
| Trace attributes/events | URL, mã tài khoản, query, nội dung lỗi | Liên kết qua nhiều dịch vụ |
| Trace baggage | Các cặp khóa-giá trị truyền giữa dịch vụ | Lan dữ liệu tới bên nhận không dự kiến |
| Metric exemplar | Liên kết điểm đo tới trace ID | Cho phép mở trace từ metric tổng hợp |
| RUM/session replay | Hành vi nhấp chuột, DOM, ảnh màn hình, input | Ghi lại thao tác/ngữ cảnh cá nhân quá chi tiết |
| Alert, ticket, chat | Bản sao log, ảnh dashboard, liên kết truy vấn | Mở rộng nhóm người tiếp nhận |
| Export/backup | File CSV, snapshot, kho dự phòng | Dữ liệu tồn tại ngoài vòng đời ban đầu |

**Dữ liệu trực tiếp** có thể là email hoặc số điện thoại. **Dữ liệu gián tiếp** có thể là IP, định danh thiết bị, request ID liên kết được với tài khoản. **Dữ liệu suy luận** có thể hình thành từ thời gian, đường dẫn và hành vi truy cập.

Ví dụ, hệ thống không hỏi tình trạng sức khỏe nhưng lưu lại người học thường xem khóa học về bệnh lý. Lịch sử URL kết hợp ID tài khoản có thể tiết lộ hoặc tạo suy đoán về thông tin nhạy cảm, kể cả khi suy đoán đó không chính xác.

## 4. Rủi ro nổi bật của application log

### 4.1. Không ghi toàn bộ request và response theo mặc định

Chế độ debug toàn bộ payload thuận tiện khi tìm lỗi nhưng có thể ghi:

- Access token, refresh token, API key, session cookie và mã xác minh.
- Email, số điện thoại, địa chỉ, thông tin thanh toán.
- Nội dung phiếu hỗ trợ, tin nhắn, kết quả học tập.
- Thông tin sức khỏe hoặc tệp đính kèm.
- Query string chứa mã đặt lại mật khẩu hoặc mã tài khoản.
- HTTP headers tự động mang thông tin người dùng.

Nên ghi **mã sự kiện, route template, trạng thái, lớp lỗi, request ID và thời gian xử lý** ở mức cần thiết; tránh ghép nguyên body, URL hoặc đối số nhạy cảm vào thông báo.

**Ví dụ cần tránh:**

~~~python
# Minh họa cách ghi log có rủi ro:
logger.error(f"Enrollment failed for payload={request.json()} error={exc}")
~~~

**Ví dụ nên hướng tới:**

~~~python
# Pseudocode minh họa log có cấu trúc với trường được phê duyệt:
logger.error(
    "enrollment_failed",
    extra={
        "service": "enrollment-api",
        "route_template": "/courses/{course_id}/enroll",
        "status_code": 409,
        "error_code": "already_enrolled",
        "request_id": safe_request_id,
    },
)
~~~

Không tự ý coi exception an toàn; thông điệp lỗi có thể lặp lại nội dung đầu vào. Mã lỗi ổn định thường đáp ứng tốt hơn mục đích vận hành và ít rủi ro quyền riêng tư.

### 4.2. Log được tạo ở nhiều tầng

Log không chỉ do lập trình viên gọi logger trực tiếp. Framework, middleware, HTTP gateway, CDN, WAF, reverse proxy, database, service mesh, queue, container runtime và công cụ APM có thể **tự động thêm trường**. Khi lập danh sách, kiểm tra từng tầng có thể nhìn thấy body, URL đầy đủ, IP, headers, token hoặc định danh người dùng.

### 4.3. DEBUG kéo dài làm gia tăng rủi ro

Một số cấu hình debug tạm thời tăng mức ghi dữ liệu đáng kể. Cần giới hạn **dịch vụ, phạm vi lỗi, trường được phép, người kích hoạt, thời gian hiệu lực và cách tắt**, đồng thời kiểm tra bản sao đã phát sinh. Đổi log level về INFO không tự động xóa dữ liệu cũ trong backend, alert hay ticket.

## 5. Rủi ro riêng của metric: nhãn và cardinality

Metric nên phục vụ số liệu hệ thống ở mức phù hợp: tỷ lệ lỗi, độ trễ, lượng request theo tuyến kỹ thuật và tình trạng tài nguyên. Đưa định danh cá nhân vào label thường không cần cho các mục tiêu này.

| Nhãn | Đánh giá thực hành |
| --- | --- |
| service | Thường phù hợp để phân nhóm dịch vụ |
| environment | Thường phù hợp để phân nhóm môi trường |
| route template | Phù hợp hơn URL chứa định danh cụ thể |
| status class | Phân nhóm kỹ thuật có tập giá trị nhỏ |
| error code | Có thể phù hợp nếu không lộ dữ liệu cá nhân |
| email | Tránh vì chứa thông tin cá nhân |
| user ID | Tránh vì có thể theo dõi người học theo thời gian |
| session ID | Tránh vì gắn một chuỗi đo với phiên |
| IP address | Tránh làm nhãn metric khi không thật sự cần |
| full URL | Tránh nếu chứa path parameters hoặc query riêng tư |

**Giải pháp thay thế:** đếm request theo route đã chuẩn hóa, nhóm trạng thái hoặc lớp lỗi; đo latency qua histogram. Nếu có nhu cầu hợp lệ để điều tra một hành động theo cá nhân, hãy đánh giá việc dùng **hệ thống audit được quản trị riêng**, có mục đích, phân quyền và lịch lưu giữ thích hợp.

### 5.1. Exemplar cũng cần được kiểm soát

Một metric tổng hợp có thể gắn **exemplar** để dẫn đến trace của một request cụ thể. Dù metric không có email, việc người xem dashboard mở được trace mang dữ liệu cá nhân tạo một luồng liên kết đáng lưu ý. Phải xét quyền xem trace, thời hạn, thuộc tính và khả năng truy ngược cá nhân.

### 5.2. Nhóm quá nhỏ có thể bị suy ngược

Một số liệu tổng hợp theo khóa học chỉ có hai người có thể tiết lộ thông tin khi kết hợp với danh sách học viên đã biết. Việc không có tên hay email trong nhãn không đủ chứng minh dữ liệu đã ẩn danh.

## 6. Rủi ro riêng của distributed tracing

Trong tracing phân tán, một tác vụ có thể đi qua API gateway, service, database, queue và nhà cung cấp bên ngoài. **Trace ID** và **span ID** giúp liên kết các bước. Theo cách thiết kế thông thường, ID không phải nội dung của người dùng, nhưng có thể truy ngược tới một tài khoản qua log hoặc hệ thống nghiệp vụ.

### 6.1. Span attributes

Các thuộc tính cần rà soát gồm:

- Full HTTP URL và query parameters.
- Header, cookie, authorization.
- User ID, email, số điện thoại, mã hồ sơ.
- Câu truy vấn SQL có tham số chứa dữ liệu cá nhân.
- Nội dung queue hoặc payload từ bên thứ ba.
- Exception message, events và stack trace.
- Thuộc tính ứng dụng tùy chỉnh có suy luận nhạy cảm.

Ưu tiên **route template**, tên thao tác, mã trạng thái, thời lượng, lớp lỗi và các trường cần cho mục đích chẩn đoán.

### 6.2. Baggage là dữ liệu có thể lan truyền

**Baggage** mang các cặp khóa-giá trị qua ngữ cảnh truy vết. Nó có thể được chuyển qua nhiều dịch vụ, thậm chí ranh giới tổ chức. **Không đưa email, token, số điện thoại, dữ liệu sức khỏe hoặc thuộc tính nhạy cảm vào baggage.**

Ví dụ cần tránh:

~~~text
baggage: learner_email=learner@example.invalid,health_status=...
~~~

Ngay cả giá trị có vẻ vô hại như một nhãn nhóm cũng cần kiểm tra nếu nhóm đủ nhỏ để suy đoán về cá nhân.

### 6.3. Sampling không loại bỏ được PII

Sampling giúp giảm số trace/log được giữ, nhưng những bản ghi được chọn **vẫn có thể chứa dữ liệu cá nhân**. Với tail sampling, collector còn có thể giữ dữ liệu tạm thời trước khi quyết định chọn mẫu. Do đó cần quản lý **buffer, queue, đường truyền, bộ lọc và thời hạn lưu tạm**; không xem tỷ lệ lấy mẫu thấp là bằng chứng tuân thủ privacy.

## 7. Khám phá dữ liệu theo hai hướng: nguồn và nơi tiếp nhận

Một chương trình data discovery hiệu quả nên khảo sát đồng thời:

**Từ nguồn phát sinh:** ứng dụng web/mobile, SDK RUM, API, gateway, database, queue, agent và instrumentation phát ra những telemetry nào?

**Từ nơi tiếp nhận:** backend log/metric/trace, exporter, dashboard, alert, ticket, chat, báo cáo và backup đang giữ hoặc nhận những tập dữ liệu nào?

Nếu chỉ xem mã ứng dụng, có thể bỏ qua SDK tự động. Nếu chỉ xem backend, có thể bỏ qua luồng gửi thẳng từ trình duyệt đến nhà cung cấp.

| Nguồn | Cần kiểm tra |
| --- | --- |
| Browser/mobile | RUM, crash report, replay, SDK bên thứ ba, input form, URL |
| CDN/load balancer/WAF | IP, user agent, referrer, full URL, headers |
| API gateway/service mesh | Access log, tracing middleware, request/response capture |
| Backend | Logger, exception handler, application metrics, spans |
| Database/cache | Slow query log, diagnostic events, khóa có định danh |
| Queue/stream | Headers, payload, correlation ID, trace context |
| Container/host | Stdout, syslog, agent, audit events |
| Collector | Transform/filter, export, retry queue và buffer |
| Monitoring backend | Index, metric store, trace store, dashboard, quyền export |
| Alert/ticket | Nội dung thông báo, đính kèm, link truy vấn, bản sao log |

### 7.1. Những câu hỏi discovery cần trả lời

1. Ai sở hữu nguồn dữ liệu và mục đích xử lý?
2. Trường nào **thực sự** phát sinh, kể cả trường mặc định của SDK?
3. Dữ liệu liên quan đến cá nhân nào? Có liên kết với tài khoản qua hệ thống khác không?
4. Ghi mọi request hay chỉ lỗi? Có log level và sampling khác nhau theo môi trường?
5. Agent, collector, exporter và backend nào nhận dữ liệu?
6. Bên thứ ba và subprocessor nào có thể tiếp nhận hoặc truy cập?
7. Vùng lưu, nơi truy cập từ xa và quốc gia xử lý là ở đâu?
8. Ai được truy vấn, mở trace, export hoặc chia sẻ dashboard?
9. Có thời hạn và cách xóa bản chính, backup, queue, alert, ticket không?
10. Thay đổi nào sẽ khiến dữ liệu được thu thêm hoặc đi sang bên nhận mới?

## 8. Bản đồ luồng dữ liệu telemetry

~~~mermaid
flowchart TD
    A[Web/mobile SDK] -->|RUM nếu bật| B[APM bên ngoài]
    C[CDN/API gateway] -->|Access logs| G[Agent/collector]
    D[Backend services] -->|Log, metric, trace| G
    E[Database] -->|Diagnostic logs| G
    F[Queue/stream] -->|Events| G
    G --> H[Filter và chuẩn hóa]
    H --> I[(Log store)]
    H --> J[(Metric store)]
    H --> K[(Trace store)]
    I --> L[Dashboard/truy vấn]
    J --> L
    K --> L
    L --> M[Alert: email/chat/pager]
    L --> N[Ticket, file export]
    I --> O[Backup hoặc lưu trữ dài hạn]
~~~

Đây là sơ đồ minh họa; hệ thống thực tế có thể có nhiều collector, nhiều exporter và các luồng đi thẳng từ trình duyệt đến nhà cung cấp. Một sơ đồ tốt cần bổ sung **loại dữ liệu, mục đích, owner, bên nhận, vùng xử lý, thời hạn và mức bảo vệ** cho từng cạnh.

### 8.1. Data flow và data inventory khác nhau

**Data flow mapping** giải thích **dữ liệu đi từ đâu đến đâu**. **Data inventory** giải thích **những tập dữ liệu nào đang tồn tại, chứa gì, ai phụ trách và dùng để làm gì**. Hai công cụ hỗ trợ nhau: chỉ có sơ đồ không biết trường cụ thể, chỉ có inventory không thấy đường truyền và bản sao.

### 8.2. Một luồng đi tới nhiều đích phải được ghi đủ

Một collector có thể gửi log sang backend A, đồng thời chuyển bản sao cho công cụ tìm lỗi B hoặc nền tảng bảo mật C. Mỗi đích có quyền, vùng xử lý, retention và hợp đồng khác nhau. Không được coi “collector đã xử lý” là đủ để kết luận toàn bộ luồng đã được quản trị.

## 9. Mẫu data inventory cho một tập log

| Thuộc tính | Ví dụ câu trả lời |
| --- | --- |
| Tên tập dữ liệu | Application logs của course-api |
| Chủ hệ thống | Nhóm nền tảng học |
| Chủ thể dữ liệu | Người học có tài khoản |
| Mục đích | Điều tra lỗi API và duy trì chất lượng dịch vụ |
| Telemetry type | Structured logs |
| Trường dự kiến | Timestamp, severity, route template, mã trạng thái, mã lỗi, request ID |
| Trường cần đánh giá | Free text message, IP, user ID trong cấu hình cũ |
| Nguồn | Backend course-api production |
| Điểm trung chuyển | Agent và collector nội bộ |
| Kho nhận | Approved log backend |
| Bên thứ ba | Nhà cung cấp giám sát nếu thực sự có |
| Địa điểm xử lý | Theo khu vực lưu/truy cập được xác minh |
| Bảo vệ | Allowlist, phân quyền, mã hóa phù hợp, log truy cập |
| Retention | Theo lịch lưu giữ đã phê duyệt |
| Xóa/quyền | Quy trình tìm, hạn chế hoặc xóa theo nghĩa vụ áp dụng |
| Owner và thời điểm rà soát | Chủ dịch vụ và đầu mối observability |

### 9.1. Mẫu YAML tài liệu hóa

~~~yaml
# Mẫu minh họa, không phải schema bắt buộc của một sản phẩm.
dataset_id: course-api-application-logs
telemetry_type: logs
source_service: course-api
environment: production
data_subjects:
  - authenticated_learners
purpose: diagnose_api_errors
expected_fields:
  - timestamp
  - severity
  - route_template
  - status_code
  - error_code
  - request_id
personal_data_risks:
  - request_id_linkable_to_account
  - free_text_message_may_include_email
source_controls:
  - no_request_body_logging
  - no_auth_headers_or_cookies
  - allowlisted_structured_fields
pipeline:
  - component: internal_collector
    action: filter_and_route
destinations:
  - backend: approved_log_store
    retention: defined_by_approved_schedule
    access: on_call_least_privilege
    region: verify_actual_location
third_parties: verify_current_recipients
rights_process: approved_review_and_response
owner: course_platform_team
review_triggers:
  - new_field
  - debug_mode
  - new_sdk
  - new_exporter
  - retention_or_region_change
~~~

Giá trị như **verify_actual_location** chỉ là vị trí cần hoàn tất đánh giá, **không phải trạng thái đã đáp ứng**. Hồ sơ dùng trong sản phẩm cần liên kết bằng chứng thật về config, hợp đồng, quyền, thời hạn và kiểm thử.

## 10. Cách phát hiện PII: schema, cấu hình, thử nghiệm

Không nên chỉ quét kho log bằng một biểu thức tìm email. Dữ liệu cá nhân có thể ở trường tự do, ID nội bộ, URL, context tracing hoặc định danh đã mã hóa. Nên kết hợp:

- **Khảo sát code/instrumentation:** logger, middleware, SDK và định nghĩa attributes.
- **Khảo sát cấu hình:** agent, collector, exporter, log level, chế độ request capture.
- **Kiểm tra schema:** trường chuẩn và trường do nhóm sản phẩm tự thêm.
- **Thử bằng dữ liệu giả lập:** email, token, user ID, input sức khỏe để xem trường nào đi qua.
- **Quan sát payload đầu ra:** kiểm tra trước và sau filter, tại backend và alert.
- **Rà soát bên nhận:** nhà cung cấp và cách xử lý thứ cấp được mô tả trong dịch vụ.

### 10.1. Giới hạn của regex và DLP scanner

Mẫu nhận dạng email, số điện thoại, số giấy tờ có thể hỗ trợ khám phá nhưng có **false positive** và **false negative**. Mã người dùng nội bộ không nhất thiết khớp regex; dữ liệu suy luận về sức khỏe có thể không có dấu hiệu cú pháp cố định.

Việc quét kho production cũng có thể tạo **bản sao nhạy cảm mới** nếu xuất toàn bộ kết quả ra file không được kiểm soát. Nếu cần kiểm tra dữ liệu thực, phải có phạm vi và quyền phù hợp, giảm lượng thông tin trong kết quả, quản lý nơi lưu và thời hạn. Với kiểm thử chức năng lọc, ưu tiên mẫu giả lập.

### 10.2. Kiểm tra chuỗi dữ liệu thực

Một chính sách lọc ghi “không thu body” không chứng minh SDK khác không tự ghi body trong exception breadcrumbs. Cần kiểm chứng **đường đi thực tế**: source, SDK, collector, exporter, backend, dashboard, cảnh báo. Kiểm soát phải chịu được việc thêm endpoint và nâng cấp thư viện.

## 11. Privacy by Design từ nguồn phát sinh

Thứ tự giảm rủi ro nên là:

1. **Không tạo dữ liệu không cần**: không log token, cookie, body hoặc email nếu không phục vụ mục đích.
2. **Chuẩn hóa tại nguồn**: route template thay URL có định danh; mã lỗi thay thông điệp ghép dữ liệu.
3. **Allowlist các thuộc tính** trong logging, metrics và tracing.
4. **Lọc/che ở collector** như lớp phòng vệ bổ sung.
5. **Giới hạn các đích xuất và quyền truy cập**.
6. **Đặt TTL/lịch lưu và quản lý bản sao**.
7. **Kiểm thử lại khi SDK, exporter, log level hoặc schema đổi**.

Bộ lọc ở backend không giải quyết hết rủi ro: trước đó dữ liệu có thể đi qua agent, hàng đợi, bộ nhớ đệm hoặc một dịch vụ bên ngoài. Do đó, ưu tiên **giảm ngay nơi tạo**, kết hợp phòng vệ nhiều lớp.

### 11.1. Allowlists mạnh hơn blacklists trong nhiều tình huống

Một blacklist chỉ xóa **password** và **email** có thể bỏ sót trường mới như **auth_header**, **health_note** hoặc **contact_address**. Với telemetry có cấu trúc, việc chỉ cho phép các trường đã duyệt thường dễ kiểm soát hơn. Đối với message tự do phải cẩn trọng thêm, vì dữ liệu có thể được nội suy vào một chuỗi duy nhất.

### 11.2. Ví dụ pseudocode kiểm tra trước khi xuất

~~~text
function recordTelemetry(event):
    require event.purpose in approved_observability_purposes
    normalized = normalize_route_and_error_codes(event)
    payload = pick_only_allowed_fields(normalized, event.kind)
    payload = remove_secrets_and_sensitive_content(payload)
    require payload contains_no_disallowed_fields
    send_to_approved_collector(payload)
~~~

Đây là mô hình tư duy, **không phải đoạn code triển khai hoàn chỉnh**. Kiểm tra dữ liệu nhạy cảm cần kết hợp kiểm soát nguồn, schema, cấu hình dịch vụ và kiểm thử; không nên tin một hàm tìm regex là đủ.

## 12. Băm, che, bút danh hóa và ẩn danh hóa

| Biện pháp | Tác dụng | Giới hạn |
| --- | --- | --- |
| Redaction | Loại bỏ hẳn trường hoặc giá trị khỏi dữ liệu gửi/lưu | Cần chắc chắn mọi đường đi đã áp dụng |
| Masking | Che một phần ở màn hình hoặc tệp xuất | Dữ liệu gốc có thể vẫn ở backend |
| Tokenization | Thay định danh bằng token; giữ ánh xạ có kiểm soát | Có thể liên kết lại với cá nhân |
| Pseudonymization | Giảm liên kết trực tiếp bằng cách tách định danh | Thường vẫn là dữ liệu cá nhân |
| Hashing | Biến dữ liệu thành giá trị băm | Hash email có thể bị dò từ danh sách email đoán được |
| Aggregation | Tổng hợp số liệu nhóm | Nhóm quá nhỏ vẫn có thể bị nhận dạng gián tiếp |
| Anonymization | Loại khả năng nhận dạng theo chuẩn/điều kiện áp dụng | Phải đánh giá khả năng tái nhận dạng theo thực tế |

**Ví dụ:** Thay email bằng SHA-256(email) trong log không chứng minh dữ liệu vô danh: người biết các email có thể băm lại để dò, và cùng một hash có thể liên kết hành vi qua nhiều nguồn. Dùng HMAC với khóa bí mật có thể giảm một số nguy cơ dò từ bên ngoài nhưng kết quả vẫn có thể là định danh liên kết được và cần quản trị.

**Câu hỏi cần đặt:** Nếu chỉ cần liên kết các span trong một request để sửa lỗi, có thực sự cần giữ một mã người dùng ổn định nhiều tháng không?

## 13. Collector, exporter và buffer là điểm kiểm soát quan trọng

Một telemetry collector thường nhận dữ liệu từ nhiều ứng dụng, chuẩn hóa, lọc, lấy mẫu và định tuyến sang một hoặc nhiều đích. Collector là điểm thuận tiện để áp dụng quy tắc chung, đồng thời là **nơi dữ liệu từ nhiều hệ thống tập trung**.

### 13.1. Các biện pháp cần xem xét

| Vị trí | Kiểm soát |
| --- | --- |
| Instrumentation/SDK | Allowlist attributes, tắt request body và trường nhạy cảm |
| Agent | Giới hạn đầu vào, quyền đọc, truyền an toàn |
| Collector | Transform, filter, redaction, routing và cấu hình được review |
| Buffer/retry queue | Giới hạn thời hạn, mã hóa phù hợp, xử lý khi lỗi |
| Exporter | Danh sách đích được duyệt, xác thực, không tự tạo đích mới |
| Backend | Phân quyền, retention, mã hóa, truy vấn và export có kiểm soát |
| Dashboard/alert | Hạn chế trường cá nhân, quyền chia sẻ và bản sao |
| Backup | Vòng đời, quyền truy cập và phục hồi phù hợp chính sách |

### 13.2. Sơ đồ pipeline phòng vệ nhiều lớp

~~~mermaid
flowchart LR
    SOURCE[Ứng dụng và SDK] --> GATE[Giới hạn trường tại nguồn]
    GATE --> COL[Collector]
    COL --> FILTER[Lọc/chuẩn hóa/định tuyến]
    FILTER --> OPS[(Kho observability)]
    FILTER --> SEC[(Kho audit riêng khi cần)]
    OPS --> DASH[Dashboard giới hạn quyền]
    SEC --> AUDIT[Phân tích bảo mật theo thẩm quyền]
~~~

**Audit log** có thể có yêu cầu về tính toàn vẹn và lưu giữ khác application debug log. Tuy nhiên, nó vẫn phải đáp ứng các nguyên tắc bảo vệ dữ liệu tương ứng: mục đích, trường cần thiết, quyền, thời hạn và căn cứ/ngoại lệ áp dụng.

### 13.3. Khi filter lỗi

Một hệ thống có thể cần chính sách từ chối xuất dữ liệu chưa qua chuẩn hóa tới đích ngoài. Mặt khác, việc ngừng toàn bộ ghi nhận sự kiện bảo mật có thể cản trở phát hiện tấn công hoặc bảo toàn chứng cứ. Cần đưa ra quyết định **theo mục đích, mức độ dữ liệu và rủi ro**, có phương án giám sát lỗi filter mà không ghi lại chính payload bị chặn.

## 14. Nhà cung cấp observability và ranh giới chia sẻ

Các sản phẩm APM, log analytics, RUM, tracing, error tracking và session replay thường tham gia xử lý dữ liệu cá nhân, kể cả khi mục đích dịch vụ là giám sát kỹ thuật.

Trước khi tích hợp hoặc mở rộng, cần làm rõ:

1. **Bên nhận là ai** và họ xử lý thay mặt theo chỉ dẫn hay có mục đích riêng?
2. **Trường nào được gửi thực tế**, bao gồm IP, URL, device ID và giá trị mặc định của SDK?
3. **Dữ liệu đến từ client hay server?** Có đi thẳng tới dịch vụ ngoài không?
4. **Nơi lưu và truy cập** thuộc vùng/quốc gia nào? Có sao lưu hoặc support từ nơi khác không?
5. **Subprocessor** nào tiếp tục xử lý và cơ chế thay đổi ra sao?
6. **Dữ liệu có được tái sử dụng** để huấn luyện AI, quảng cáo hoặc phát triển dịch vụ riêng không?
7. **Thời hạn và cơ chế xóa/hoàn trả** có được mô tả và thực thi?
8. **Hợp đồng, DPA hoặc thỏa thuận phù hợp** có giới hạn mục đích, bảo mật, hỗ trợ quyền, sự cố và kiểm tra không?
9. **Bằng chứng** gồm cấu hình, sơ đồ luồng, log kiểm tra và danh sách bên nhận hiện hành ở đâu?

Một nhà cung cấp có thể là **processor** đối với việc lưu telemetry theo chỉ dẫn, nhưng có vai trò khác đối với hoạt động tự quyết định mục đích riêng. Danh xưng trong hợp đồng không tự quyết định vai trò nếu hoạt động thực tế khác.

### 14.1. SDK gửi thẳng từ trình duyệt

RUM, error reporting và session replay có thể truyền dữ liệu trực tiếp từ trình duyệt tới nhà cung cấp. Bộ lọc ở backend của tổ chức **không kiểm soát** được luồng này. Phải kiểm tra cấu hình và payload của SDK client, đích nhận, thông báo hoặc lựa chọn của cá nhân khi áp dụng.

### 14.2. Chuyển dữ liệu xuyên biên giới

Không chỉ xem nơi đặt kho lưu chính. Nhân viên hỗ trợ có thể truy cập từ nước khác; queue dự phòng, alert và subprocessor cũng có thể tạo luồng chuyển. Các điều kiện pháp lý về chuyển dữ liệu phải xác định theo luật áp dụng; không mặc định mọi việc chuyển ra nước ngoài đều bị cấm hoặc chỉ cần một hợp đồng thương mại là đủ.

## 15. Minh bạch, cơ sở xử lý và giới hạn mục đích

Việc xử lý telemetry có thể nhằm chẩn đoán lỗi, bảo mật hoặc đảm bảo hiệu năng. Những mục đích này cần được **xác định cụ thể**, có căn cứ xử lý phù hợp theo luật áp dụng và tương xứng với dữ liệu được thu.

Ví dụ:

- **Đo hiệu năng:** có thể chỉ cần tỷ lệ lỗi, thời gian đáp ứng theo endpoint chuẩn hóa.
- **Điều tra sự cố đăng nhập:** có thể cần sự kiện xác thực và request ID được kiểm soát.
- **Đề xuất bài học:** là mục đích sản phẩm khác, không mặc định được phép tận dụng raw access logs.
- **Theo dõi hành vi cá nhân liên tục:** có mức rủi ro khác, cần đánh giá riêng cơ sở, tính cần thiết, minh bạch và quyền.

**“Dữ liệu đã nằm trong log” không phải là lý do để dùng cho mục đích mới.** Khi nhóm khác muốn dùng lịch sử truy cập để xếp hạng người học hoặc phân tích đặc điểm nhạy cảm, phải xem xét việc sử dụng thứ cấp và đánh giá tác động, thay vì coi đó là tiện ích vận hành thông thường.

Thông báo cho người dùng phải phản ánh hoạt động xử lý thực tế theo yêu cầu của pháp luật. Không nhất thiết phải công khai từng cấu hình kỹ thuật, nhưng cần đủ rõ về mục đích, loại dữ liệu, các bên nhận, lưu giữ và cách thực hiện quyền khi có nghĩa vụ.

## 16. Phân quyền người xem, truy vấn và xuất telemetry

Nhu cầu xem dữ liệu khác nhau giữa nhóm SRE, developer, security, product analyst và hỗ trợ khách hàng. Không nên cấp quyền raw log và trace cho mọi người chỉ vì họ có thể xem dashboard tổng hợp.

| Vai trò | Nhu cầu phổ biến | Kiểm soát phù hợp |
| --- | --- | --- |
| SRE/on-call | Tỷ lệ lỗi, độ trễ, trạng thái dịch vụ | Dashboard tổng hợp, log/trace theo sự cố và quyền hạn |
| Developer | Chẩn đoán lỗi dịch vụ phụ trách | Phạm vi service/incident, lọc trường, quyền theo nhiệm vụ |
| Security | Điều tra truy cập bất thường | Kho audit phù hợp, bảo vệ chứng cứ, giới hạn người xem |
| Product analyst | Số liệu chất lượng và sử dụng tính năng | Dữ liệu tổng hợp hoặc tập phân tích được duyệt riêng |
| Support | Theo dõi vấn đề khách hàng báo | Truy cập theo case, hạn chế chi tiết không cần |
| Nhà cung cấp hỗ trợ | Điều tra sự cố cụ thể | Cấp quyền có thời hạn, ghi lý do, giám sát truy cập |

Kiểm soát nên bao gồm **least privilege**, tách quyền xem dashboard với quyền truy vấn raw data/export, xác thực mạnh, quyền theo môi trường, rà soát định kỳ, tài khoản dịch vụ có phạm vi hẹp và truy cập khẩn cấp được hậu kiểm.

Đặc biệt, cần xem **liên kết dashboard được chia sẻ**, API key, ảnh chụp, file export, nội dung cảnh báo và truy vấn đã lưu. Một dashboard không chứa PII có thể có liên kết mở sang trace chứa dữ liệu cá nhân.

## 17. Lưu giữ telemetry: theo mục đích và từng bản sao

Các loại telemetry có nhu cầu và mức rủi ro khác nhau. Metric tổng hợp có thể hữu ích cho xu hướng dài hạn; log chứa request chi tiết thường cần hạn lưu ngắn hơn, trừ trường hợp có nhu cầu và nghĩa vụ khác đã được đánh giá. **Không có một thời hạn chung tự động phù hợp cho mọi loại dữ liệu.**

| Loại dữ liệu | Câu hỏi lưu giữ |
| --- | --- |
| Debug log | Bao lâu sau khi lỗi được sửa thì còn cần dữ liệu chi tiết? |
| Error log | Cần thời gian nào để phát hiện lỗi tái diễn? |
| Access/security log | Có nhu cầu điều tra, nghĩa vụ bảo toàn chứng cứ nào? |
| Metric tổng hợp | Cần lịch sử dài bao lâu để xem xu hướng? |
| Trace chi tiết | Giữ trace theo request bao lâu là đủ? |
| Collector buffer | Có lưu tạm khi backend lỗi không, trong bao lâu? |
| Alert/chat/ticket | Có bản sao log hoặc screenshot được giữ riêng không? |
| Export/backup | Ai sở hữu bản sao, quyền truy cập và hạn xóa ra sao? |

### 17.1. Chính sách cần thực thi được

Một lịch lưu giữ tốt ghi rõ **owner, mục đích, tập dữ liệu, sự kiện bắt đầu tính hạn, thời hạn/tiêu chí, TTL hoặc lifecycle job, backup, ngoại lệ hợp lệ và cách chứng minh thực thi**.

Một số backend lưu dữ liệu dạng bất biến hoặc chỉ xóa theo phân vùng thời gian; khi đó phải quản lý **giảm trường từ nguồn, hạn chế truy cập, hết hạn đúng lịch và chống tái xuất hiện khi phục hồi**. Không hứa xóa mọi bản ghi ngay lập tức nếu công nghệ chưa chứng minh thực hiện được.

### 17.2. Định kỳ rà soát dữ liệu đã mất giá trị

Nhật ký debug của tính năng đã ngừng, trace từ SDK cũ hay dashboard không còn được dùng cần được rà soát để xóa hoặc giảm lưu giữ theo chính sách. Việc hệ thống có đủ dung lượng không phải lý do riêng tư để lưu dữ liệu vô thời hạn.

## 18. Quyền của chủ thể dữ liệu đối với log, metric và trace

Tùy pháp luật và hoạt động xử lý, cá nhân có thể có quyền được thông tin, truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối hoặc các quyền khác. **Không phải mọi quyền đều tuyệt đối**, và có thể tồn tại nghĩa vụ giữ một phần dữ liệu bảo mật/chứng cứ hợp lệ.

Telemetry thường khó tìm dữ liệu của một cá nhân vì:

- Không có ID người dùng nhất quán trong mọi log.
- Message tự do chứa email hoặc giá trị được ghép.
- Trace ID được liên kết với người dùng thông qua hệ thống khác.
- Metric đã tổng hợp có thể không cho phép suy ngược.
- Dữ liệu nằm ở nhiều backend, nhà cung cấp và vùng xử lý.
- Ticket, chat, ảnh dashboard, backup chứa bản sao.
- Kho bất biến hoặc phân vùng có hạn chế xóa từng sự kiện.

### 18.1. Quy trình xử lý minh họa

~~~mermaid
flowchart TD
    A[Tiếp nhận và xác minh yêu cầu] --> B[Xác định quyền, phạm vi và ngoại lệ]
    B --> C[Tra inventory và data flow]
    C --> D[Tìm nguồn, sink, export và bên nhận liên quan]
    D --> E{Có dữ liệu liên quan cần xử lý?}
    E -->|Có| F[Thực hiện truy cập, hạn chế hoặc xóa phù hợp]
    E -->|Cần đánh giá thêm| G[Phân tích giới hạn, căn cứ và ngoại lệ]
    F --> H[Thu xác nhận và bằng chứng tối thiểu]
    G --> H
    H --> I[Phản hồi theo nghĩa vụ áp dụng]
~~~

Nếu người học yêu cầu xóa tài khoản, hệ thống cần xét **log định danh, trace có email, bản sao trong ticket, lưu giữ phục vụ an toàn thông tin và nhà cung cấp bên ngoài**. Không mặc định gửi toàn bộ raw logs cho người yêu cầu, vì chúng có thể chứa dữ liệu của người khác hoặc thông tin bảo mật của hệ thống.

**Cách giảm gánh nặng dài hạn:** tránh ghi PII ngay từ đầu, có inventory tốt và dùng cấu trúc định danh có kiểm soát khi thực sự cần phục vụ mục đích hợp lệ.

## 19. Sự cố privacy xuất phát từ hệ thống giám sát

Một hệ thống được dùng để phát hiện lỗi cũng có thể là nguồn gây sự cố:

- Access log ghi token đặt lại mật khẩu trong URL.
- Metrics labels chứa email của tất cả người học.
- SDK mới thu cả thông tin sức khỏe nhập vào form.
- Trace baggage truyền user ID đến đối tác không dự kiến.
- Alert chứa body lỗi được gửi tới kênh chat nhiều người.
- Kỹ sư xuất raw logs về máy cá nhân để điều tra nhưng không quản lý xóa.
- Công cụ replay ghi màn hình của người dùng khi đang điền thông tin riêng tư.

### 19.1. Quy trình ứng phó

1. **Khoanh vùng:** nguồn, trường, collector, exporter, sink, dashboard, alert, ticket và bản sao.
2. **Ngừng phát sinh mới:** sửa code, filter, SDK, log level, quyền hoặc cấu hình truyền.
3. **Bảo toàn bằng chứng cần thiết:** tránh sao chép tràn lan chính dữ liệu bị lộ.
4. **Xác định cá nhân và bên nhận:** nội dung, khoảng thời gian, quyền truy cập, nhà cung cấp.
5. **Đánh giá tác động đối với người dùng:** nguy cơ gian lận, theo dõi, kỳ thị, tiết lộ thông tin nhạy cảm.
6. **Xem nghĩa vụ thông báo:** điều kiện, thời hạn và đối tượng theo luật/hợp đồng áp dụng.
7. **Xử lý dữ liệu đã lưu:** xóa, hạn chế hoặc quản lý theo phạm vi và ngoại lệ hợp lệ.
8. **Hậu kiểm:** kiểm thử lại luồng thu, quyền, retention và quy trình thay đổi.

Sửa một dòng logger rồi tuyên bố đã khắc phục hoàn toàn có thể bỏ sót các bản ghi cũ ở backend hoặc dịch vụ khác.

## 20. Khi nào cần đánh giá tác động quyền riêng tư?

Đánh giá tác động quyền riêng tư (**PIA**, hoặc **DPIA** khi khung pháp lý yêu cầu) là cách có cấu trúc để xác định tác động của hoạt động xử lý lên cá nhân và biện pháp giảm thiểu rủi ro.

Những tình huống đáng sàng lọc sớm:

- Session replay hoặc ghi lại hành vi người dùng chi tiết.
- Theo dõi liên tục lịch sử truy cập trong thời gian dài.
- Log/tracing chứa thông tin sức khỏe, sinh trắc hoặc dữ liệu nhạy cảm.
- Kết hợp telemetry nhiều ứng dụng để lập hồ sơ cá nhân.
- Xử lý dữ liệu của trẻ em hoặc người dễ bị tổn thương.
- Dùng telemetry để chấm điểm hoặc ra quyết định có ảnh hưởng đáng kể.
- Gửi telemetry sang dịch vụ AI, vùng xử lý hoặc nhà cung cấp mới.
- Mở rộng quyền raw log cho nhiều nhóm hoặc đối tác.

| Hoạt động | Tổn hại có thể xảy ra | Biện pháp giảm thiểu |
| --- | --- | --- |
| Log toàn bộ request | Lộ token, thông tin liên hệ, dữ liệu sức khỏe | Không log body/header nhạy cảm, kiểm thử dữ liệu giả lập |
| Metric labels theo user ID | Theo dõi hành vi cá nhân và tạo hồ sơ | Dùng nhãn tổng hợp theo route/status/service |
| Trace có email | Tìm được lịch sử request của một người | Bỏ thuộc tính, thay bằng ID theo request khi phù hợp |
| Baggage chứa dữ liệu người dùng | Phát tán dữ liệu qua dịch vụ và bên thứ ba | Chính sách giới hạn context, lọc tại nguồn |
| Session replay trên form riêng tư | Ghi lại input, nội dung riêng tư | Tắt nếu không cần; thử che/loại các trường nếu dùng |
| Export sang backend ngoài | Dữ liệu bị lưu/dùng ngoài mục đích | Rà soát DPA, quyền, vùng xử lý và cấu hình |
| Lưu raw log quá lâu | Tăng tác động khi mất dữ liệu | Retention/TTL theo mục đích và hạn chế quyền |

Một PIA/DPIA hữu ích phải mô tả **mục đích, dữ liệu, bên nhận, sự cần thiết, rủi ro đối với cá nhân, kiểm soát, bằng chứng, rủi ro còn lại và người phê duyệt**. Chỉ chấm “rủi ro thấp” không đủ khi chưa hiểu thông tin thực sự bị thu thập.

## 21. Tình huống xuyên suốt: bản đồ telemetry của nền tảng học

### 21.1. Bối cảnh

Nền tảng giả định **LearnFlow** có các thành phần:

- Web client để người học đăng nhập và xem bài.
- Identity service để xác thực.
- Course API để trả nội dung và trạng thái học.
- Notification service để gửi thông báo.
- Hệ thống log/metric/trace và dịch vụ APM bên ngoài.
- Kênh cảnh báo vận hành và hệ thống ticket hỗ trợ.

Khi rà soát, nhóm phát hiện:

1. Course API ghi full URL chứa mã học viên.
2. Identity service ghi header Authorization khi bật DEBUG.
3. Metric course_view_total có label learner_id.
4. Notification service thêm recipient_email vào trace.
5. APM client có thể thu IP, URL và thông tin tương tác.
6. Ảnh chụp dashboard được đưa vào ticket và kênh chat.

### 21.2. Sơ đồ tìm các luồng

~~~mermaid
flowchart TD
    USER[Người học] --> WEB[Web client]
    WEB --> ID[Identity service]
    WEB --> COURSE[Course API]
    COURSE --> MAIL[Notification service]
    WEB -->|RUM nếu bật| EXT[External APM]
    ID --> AGENT[Telemetry agent]
    COURSE --> AGENT
    MAIL --> AGENT
    AGENT --> COL[Collector và bộ lọc]
    COL --> LOG[(Log store)]
    COL --> MET[(Metric store)]
    COL --> TR[(Trace store)]
    LOG --> DASH[Dashboard]
    MET --> DASH
    TR --> DASH
    DASH --> ALERT[Alert/chat]
    DASH --> TICKET[Ticket/export]
~~~

### 21.3. Quyết định giảm dữ liệu

| Phát hiện | Điều chỉnh phù hợp |
| --- | --- |
| URL chứa learner ID | Ghi route template; bỏ path parameters không cần |
| Header xác thực trong DEBUG | Không ghi Authorization/Cookie ngay tại middleware |
| Metric label learner_id | Loại nhãn; đo theo route, service và trạng thái |
| Trace recipient_email | Dùng mã lỗi và request ID thay email nếu đủ |
| RUM gửi dữ liệu trực tiếp | Kiểm tra SDK client, mục đích, payload và nhà cung cấp |
| Screenshot/ticket chứa thông tin | Che trường, giới hạn quyền, quản lý hạn xóa và bản sao |

### 21.4. Kiểm thử trước khi hoàn tất

**Bài kiểm tra A – Payload giả lập:** Tạo request thử nghiệm chứa token, email và trường sức khỏe. Xác minh các giá trị này không xuất hiện ở log/trace/alert/sink không được phép.

**Bài kiểm tra B – Metric labels:** Gửi nhiều request có user ID khác nhau. Kiểm tra label schema không tự tạo chuỗi theo người dùng.

**Bài kiểm tra C – SDK client:** Quan sát các đích mạng thực tế, trường gửi và thiết lập thu thập theo phiên bản SDK.

**Bài kiểm tra D – Quyền:** Người chỉ có quyền dashboard tổng hợp có truy vấn raw log hoặc mở trace chi tiết qua exemplar/link hay không?

**Bài kiểm tra E – Lưu giữ:** Xác minh thời hạn tại log store, trace store, alert/ticket và nhà cung cấp; xem bản sao khi khôi phục.

**Bài kiểm tra F – Yêu cầu quyền:** Với ID học viên giả lập, diễn tập cách tìm những tập telemetry có liên quan, đánh giá ngoại lệ và phản hồi.

### 21.5. Hồ sơ hoàn tất cần chứng minh điều gì?

- Data inventory có owner, mục đích, loại dữ liệu và thời hạn cho từng nguồn.
- Sơ đồ luồng có đầy đủ nơi trung chuyển, đích và nhà cung cấp.
- Cấu hình filter và SDK đã được thử với các trường giả lập có rủi ro.
- Quyền dashboard, truy vấn, export và alert được phân biệt.
- DPA/thỏa thuận, vùng xử lý và subprocessor được xác minh khi cần.
- Các bản ghi cũ có PII được đánh giá, xử lý phù hợp và có bằng chứng.
- Đã xác định thời điểm rà soát lại khi bật DEBUG, thêm attributes hoặc đổi exporter.

## 22. Checklist đưa telemetry vào quản trị privacy

### A. Nguồn và nội dung

- [ ] Đã ghi mục đích cụ thể cho log, metric, trace và RUM.
- [ ] Đã kiểm tra client, API, gateway, database, queue, agent và collector.
- [ ] Đã rà soát message tự do, URL, headers, request body, exception và stack trace.
- [ ] Đã xem metric labels, trace attributes/events, baggage và exemplars.
- [ ] Đã xác định trường dữ liệu cá nhân trực tiếp, gián tiếp, suy luận và nhạy cảm.
- [ ] Đã bỏ token, password, cookie và nội dung không cần ở nguồn.
- [ ] Đã chuẩn hóa route và error code, hạn chế định danh ổn định theo người.

### B. Luồng và bên nhận

- [ ] Có sơ đồ source → SDK/agent → collector → exporter → sink → dashboard/alert/export.
- [ ] Có kiểm soát queue, retry buffer, tệp export và backup.
- [ ] Đã kiểm tra SDK gửi thẳng ra bên thứ ba.
- [ ] Đã xác định nhà cung cấp, vai trò, subprocessor và nơi xử lý.
- [ ] Đã đối chiếu hợp đồng, cơ sở/điều kiện xử lý và thông báo phù hợp.
- [ ] Đã có allowlist ở nguồn và filter/transform ở collector.
- [ ] Đã kiểm tra đầu ra bằng dữ liệu giả lập, không chỉ đọc cấu hình.

### C. Quyền và vòng đời

- [ ] Có phân quyền theo dịch vụ, môi trường và hành động truy vấn/export.
- [ ] Alert, ticket, chat và dashboard hạn chế sao chép nội dung riêng tư.
- [ ] Có retention/TTL theo loại telemetry và tại từng đích.
- [ ] Có quy trình phản hồi yêu cầu quyền, ngoại lệ và xử lý xóa phù hợp.
- [ ] Đã sàng lọc PIA/DPIA khi theo dõi chi tiết hoặc rủi ro cao.
- [ ] Có phương án ứng phó khi dữ liệu nhạy cảm xuất hiện trong telemetry.
- [ ] Đã chỉ định owner và sự kiện kích hoạt đánh giá lại: SDK, log level, trường, exporter, vùng, bên nhận, quyền hoặc retention.

## 23. Các hiểu lầm cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Log chỉ là dữ liệu kỹ thuật.” | Log có thể chứa email, IP, token, dữ liệu nhạy cảm và lịch sử cá nhân. |
| “Metric là số nên luôn vô danh.” | Labels, exemplars và nhóm nhỏ vẫn có thể liên kết người dùng. |
| “Trace ID ngẫu nhiên nên không cần kiểm soát.” | Có thể liên kết với tài khoản hoặc hành trình cụ thể qua hệ thống khác. |
| “Đã lọc ở kho log cuối cùng thì an toàn.” | Dữ liệu có thể đã qua SDK, agent, mạng, buffer hoặc nhà cung cấp. |
| “Lấy mẫu 1% là loại bỏ privacy risk.” | Một trace trong mẫu vẫn có thể chứa thông tin nhạy cảm. |
| “Hash email là đã ẩn danh.” | Có thể dò hoặc liên kết; cần đánh giá khả năng tái nhận dạng. |
| “Che trên dashboard nghĩa là đã xóa dữ liệu.” | Raw log, trace, ticket và backup vẫn có thể chứa bản gốc. |
| “Chỉ backend mới có telemetry.” | Browser SDK, CDN, gateway, DB, queue và monitoring plugin đều có thể phát sinh. |
| “APM có chứng chỉ thì có thể bật mọi tính năng.” | Cần kiểm tra payload, mục đích, luật, bên nhận và quyền. |
| “Tắt DEBUG là dữ liệu cũ biến mất.” | Phải xử lý tồn đọng theo phạm vi và nghĩa vụ áp dụng. |
| “Một retention áp dụng cho mọi telemetry.” | Mục đích, mức rủi ro và nghĩa vụ từng tập dữ liệu có thể khác. |
| “Không thấy email thì không thể nhận dạng.” | User ID, IP, request ID, URL và thời gian có thể kết hợp nhận dạng. |

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Metric đếm số request có label email và route. Rủi ro của thiết kế này là gì?

**Gợi ý:** Biến metric thành chuỗi theo người dùng, gây cardinality cao và có khả năng giám sát hành vi cá nhân. Dùng route chuẩn hóa và nhãn kỹ thuật ít biến thiên khi phù hợp.

**Câu 2.** Không ghi email trong span nhưng đưa email vào baggage để tiện liên kết các dịch vụ. Có an toàn hơn không?

**Gợi ý:** Không. Baggage có thể được truyền xa hơn dự kiến; không đưa thông tin cá nhân không cần thiết vào context.

**Câu 3.** Collector backend đã có bộ lọc PII. SDK RUM trong trình duyệt gửi trực tiếp dữ liệu cho APM ngoài. Bộ lọc đó có bao phủ SDK không?

**Gợi ý:** Không. Phải đánh giá riêng SDK, payload, đích truyền, tính năng thu tự động và lựa chọn của người dùng khi áp dụng.

**Câu 4.** Một hệ thống xóa dữ liệu tài khoản nhưng còn log chứa email trong kho giám sát. Có thể tuyên bố xóa toàn bộ không?

**Gợi ý:** Chưa. Phải kiểm tra phạm vi, ngoại lệ hợp lệ, thời hạn, bên nhận và kết quả xử lý các tập telemetry liên quan.

**Câu 5.** Nhóm bảo mật muốn giữ log còn đội sản phẩm muốn dùng chúng để chấm điểm học viên. Có thể dùng chung mục đích không?

**Gợi ý:** Không mặc nhiên. Chấm điểm học viên là một hoạt động xử lý khác, cần đánh giá riêng mục đích, cơ sở, tính cần thiết, minh bạch và rủi ro.

**Câu 6.** Tại sao một dashboard metric tổng hợp có thể dẫn tới dữ liệu cá nhân?

**Gợi ý:** Nhóm nhỏ có thể bị suy ngược; exemplar hoặc liên kết tới trace/log có thể mở dữ liệu chi tiết.

**Câu 7.** SHA-256(email) trong log có phải luôn là ẩn danh hóa không?

**Gợi ý:** Không. Dữ liệu có thể bị dò và liên kết, tùy nguồn đầu vào và khả năng đối chiếu.

**Câu 8.** Khi nâng phiên bản APM, cách xác minh tốt hơn chỉ đọc changelog là gì?

**Gợi ý:** Dùng dữ liệu giả lập có token/email/trường nhạy cảm, kiểm tra nguồn, luồng gửi, collector, backend, alert và quyền; cập nhật inventory khi phát sinh thay đổi.

## 25. Bài tập tình huống tổng hợp

**Đề bài:** Một nền tảng học trực tuyến vận hành microservice, Prometheus-style metrics và distributed tracing. Dữ liệu sản phẩm có email, IP, mã học viên, lịch sử học, request log và một số phiếu hỗ trợ sức khỏe. SDK APM gửi RUM trực tiếp từ trình duyệt. Hệ thống alert chuyển nội dung lỗi qua chat. Một kỹ sư đề xuất bật log toàn bộ request trong bảy ngày để điều tra lỗi hiếm gặp.

Hãy lập phương án:

1. **Inventory:** xác định mọi nguồn log/metric/trace/RUM, các trường dữ liệu cá nhân, dữ liệu suy luận và dữ liệu nhạy cảm.
2. **Data flow:** vẽ đường từ ứng dụng, gateway, microservice, collector tới sink, APM, alert, ticket, export và backup.
3. **Mục đích:** chứng minh nhu cầu chẩn đoán lỗi và phân biệt nó với việc phân tích hành vi học viên.
4. **Tối thiểu hóa:** đề xuất ít nhất năm trường cần bỏ/chuẩn hóa và cách vẫn thu đủ tín hiệu sửa lỗi.
5. **Metric:** sửa thiết kế label có user ID; giải thích tác động đến cardinality và privacy.
6. **Trace:** xác định rủi ro URL đầy đủ, thuộc tính span, message lỗi, baggage và exemplar.
7. **Nhà cung cấp:** ghi vai trò, payload, vùng xử lý, subprocessor, hợp đồng và retention.
8. **Quyền và lưu giữ:** nêu khả năng truy xuất/xóa, ngoại lệ, bản sao và đầu mối phê duyệt.
9. **Kiểm thử:** tạo request giả lập với token, email và nội dung sức khỏe, kiểm tra mọi đích nhận.
10. **Đánh giá tác động:** mô tả hai rủi ro lớn đối với người học, biện pháp giảm và rủi ro còn lại.

**Hướng triển khai đáng xem xét:** Thay vì bật ghi toàn bộ body và header theo mặc định, có thể dùng log có cấu trúc, mã lỗi, route template, request ID, metric tổng hợp, trace giới hạn thuộc tính và chế độ debug có phạm vi, thời hạn, phê duyệt. Nếu trường hợp đặc biệt thật sự cần dữ liệu chi tiết hơn, phải đánh giá lý do, phạm vi, điều kiện pháp lý, kiểm soát truy cập và việc xử lý dữ liệu đã ghi.

**Tiêu chí đạt:** Phương án nối được **nguồn → dữ liệu cá nhân → mục đích → kiểm soát giảm thu thập → bên nhận → lưu giữ/xóa → quyền → kiểm chứng**, và không bỏ quên metric labels, baggage, SDK client hoặc bản sao alert/ticket.

## 26. Ghi nhớ

**Log, metric và trace là các tập dữ liệu cần khám phá và quản trị như mọi hoạt động xử lý dữ liệu cá nhân khác.** Log có thể chứa thông tin người dùng trong message, metric có thể thành chuỗi theo cá nhân qua labels, còn trace có thể liên kết hành vi xuyên dịch vụ và phát tán thuộc tính qua context.

Một kiến trúc quan sát tôn trọng quyền riêng tư bắt đầu từ **không ghi dữ liệu không cần**, dùng sự kiện có cấu trúc, route template và nhãn tổng hợp; tiếp đó kiểm soát SDK, collector, bên nhận, quyền, thời hạn, bản sao và các yêu cầu của chủ thể dữ liệu. Bản đồ telemetry hoàn chỉnh phải trả lời được **dữ liệu nào phát sinh ở đâu, đi qua đâu, ai có thể nhận, được dùng để làm gì, giữ trong bao lâu và bảo vệ ra sao**, với bằng chứng kiểm tra được.
