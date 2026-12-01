# Loại bỏ bí mật, thông tin định danh cá nhân và nội dung nhạy cảm

Thông báo cảnh báo thường được gửi qua nhiều hệ thống: Prometheus, Alertmanager, nền tảng paging, email, chat, webhook và hệ thống quản lý incident. Mỗi lần chuyển tiếp có thể tạo thêm bản sao trong lịch sử thông báo, log tích hợp, hàng đợi retry hoặc thiết bị của người nhận. Nếu alert chứa API key, session token, email khách hàng, nội dung giao dịch hay dữ liệu nội bộ nhạy cảm, một cảnh báo vận hành có thể trở thành đường rò rỉ dữ liệu.

Thiết kế notification an toàn bắt đầu từ việc chỉ thu thập và truyền thông tin tối thiểu cần thiết để người trực hiểu tác động và bắt đầu xử lý. Hãy ngăn dữ liệu nhạy cảm đi vào metric labels, alert labels và annotations ngay từ nguồn; áp dụng lọc và biên tập có cấu trúc trước khi gửi; kiểm tra template và liên kết; sau đó xác minh mọi kênh nhận. Chỉ ẩn nội dung trong template cuối cùng là chưa đủ nếu dữ liệu đã được lưu trong time series, alert API hoặc log trung gian.

Sau bài học này, bạn có thể:

- Nhận diện bí mật, dữ liệu cá nhân và thông tin nội bộ nhạy cảm có nguy cơ xuất hiện trong notification.
- Xác định các điểm dữ liệu có thể rò rỉ từ instrumentation đến hệ thống nhận cảnh báo.
- Thiết kế nguyên tắc data minimization, allowlist và redaction theo trường dữ liệu.
- Phân biệt redaction, masking và pseudonymization khi cần giữ khả năng đối chiếu.
- Viết labels, annotations và template chỉ chứa ngữ cảnh vận hành an toàn.
- Kiểm tra URL, nội dung động, định dạng Markdown/HTML và webhook payload.
- Kiểm thử rò rỉ bằng dữ liệu giả lập và xử lý đúng khi một notification đã làm lộ dữ liệu.

## 1. Vì sao notification là một bề mặt rò rỉ dữ liệu?

Một alert có thể đi qua nhiều thành phần trước khi đến người trực:

~~~mermaid
flowchart LR
    A["Ứng dụng và exporter"] --> B["Metrics, logs, traces"]
    B --> C["Prometheus alert rule"]
    C --> D["Alertmanager"]
    D --> E["Template và receiver"]
    E --> F["Pager, email, chat, webhook"]
    F --> G["Lịch sử, ticket và bản sao"]
~~~

Ở mỗi chặng, dữ liệu có thể được ghi lại, hiển thị hoặc chuyển tiếp. Ví dụ, một exception message có thể chứa URL đầy đủ với access token; exporter đưa message vào label; Prometheus lưu chuỗi đó; Alertmanager đưa label vào notification; tích hợp chat lưu nội dung trong lịch sử kênh. Việc xóa token khỏi template không xóa bản sao đã được lưu ở các bước trước.

Các vị trí cần rà soát gồm:

- Metric labels và giá trị metric.
- Alert labels, annotations và external labels.
- Log, trace attributes, exemplars và thông tin debug được liên kết.
- Template của Alertmanager hoặc nền tảng paging.
- Dashboard URL, query parameters và deep link.
- Subject email, nội dung chat, webhook body và attachment.
- Log của webhook receiver, retry queue, dead-letter queue và lịch sử delivery.
- Incident ticket, bản export, screenshot hoặc bản sao được chuyển tiếp.

Mức độ lộ dữ liệu phụ thuộc cấu hình và quyền truy cập của từng hệ thống. Hãy xem mọi trường có khả năng xuất hiện trong notification là dữ liệu có thể được sao chép ra ngoài ranh giới của hệ thống giám sát.

## 2. Phân loại dữ liệu trước khi viết alert

Không phải mọi thông tin nội bộ đều có cùng mức rủi ro. Tổ chức nên có chính sách phân loại dữ liệu và danh sách trường được phép xuất hiện trong từng kênh. Bảng dưới đây là hướng dẫn kỹ thuật khởi đầu; quy định cụ thể cần theo chính sách bảo mật và quyền riêng tư của tổ chức.

| Nhóm dữ liệu | Ví dụ | Cách xử lý trong notification |
|---|---|---|
| Bí mật xác thực | Password, API key, access token, refresh token, session cookie, private key, client secret. | Không đưa vào metric, alert, annotation hoặc notification. Thu hồi/rotate nếu bị lộ. |
| Thông tin kết nối có thông tin xác thực | Database DSN chứa user/password, connection string, signed URL, header Authorization. | Loại bỏ credential và query token; chỉ dùng tên dependency hoặc mã lỗi đã chuẩn hóa. |
| Thông tin định danh cá nhân | Họ tên, email, số điện thoại, địa chỉ, account ID, customer ID, device ID. | Không phát tán trong alert chung; dùng số lượng tổng hợp hoặc mã tham chiếu được kiểm soát nếu thực sự cần. |
| Dữ liệu giao dịch | Số thẻ, mã thanh toán, đơn hàng, nội dung hóa đơn, chi tiết tài khoản. | Không đưa payload hoặc giá trị giao dịch vào notification; chỉ đưa trạng thái và số lượng tổng hợp. |
| Dữ liệu nhạy cảm theo lĩnh vực | Thông tin sức khỏe, sinh trắc học, dữ liệu tài chính hoặc dữ liệu khác được chính sách bảo vệ đặc biệt. | Không gửi qua kênh trực thông thường; dùng quy trình và hệ thống được phê duyệt riêng nếu cần. |
| Nội dung do người dùng cung cấp | Search query, comment, tên file, nội dung form, chuỗi lỗi có chứa input. | Không đưa nguyên văn vào alert; chuẩn hóa thành loại lỗi hoặc nhóm sự kiện. |
| Thông tin hạ tầng nội bộ | Địa chỉ quản trị, sơ đồ mạng, tên host nhạy cảm, topology, chi tiết lỗ hổng. | Chỉ hiển thị mức cần thiết cho nhóm có quyền; dùng liên kết tới hệ thống nội bộ được kiểm soát. |

Địa chỉ IP, device identifier hoặc account identifier có thể được xem là dữ liệu cá nhân tùy ngữ cảnh và chính sách áp dụng. Không nên giả định một trường là vô hại chỉ vì nó không chứa tên người.

### Bí mật và dữ liệu cá nhân cần cách xử lý khác nhau

Bí mật xác thực cấp quyền truy cập. Nếu bị lộ, ưu tiên thu hồi hoặc rotate credential, kiểm tra việc sử dụng trái phép và vô hiệu hóa session liên quan.

Dữ liệu cá nhân có thể không cấp quyền truy cập trực tiếp nhưng vẫn gây rủi ro riêng tư, lạm dụng hoặc vi phạm chính sách. Hãy giảm phạm vi người nhận, hạn chế retention và chỉ dùng dữ liệu tổng hợp hoặc tham chiếu được phê duyệt.

Không coi việc chuyển dữ liệu sang một kênh chat riêng tư là biện pháp thay thế cho data minimization. Kênh riêng vẫn có thành viên, bản sao, lịch sử và chính sách lưu trữ cần được kiểm soát.

## 3. Nguyên tắc data minimization

Một notification tốt trả lời được các câu hỏi vận hành mà không cần tiết lộ toàn bộ dữ liệu thô:

1. Dịch vụ hoặc dependency nào đang gặp vấn đề?
2. Môi trường và phạm vi ảnh hưởng là gì?
3. Triệu chứng, mức độ và thời gian quan sát ra sao?
4. Người trực cần mở dashboard hoặc runbook nào?
5. Có mã tham chiếu an toàn nào để tra cứu chi tiết trong hệ thống được phân quyền?

Hãy ưu tiên:

- Tên service, component, environment và severity đã chuẩn hóa.
- Region hoặc cluster khi cần xác định phạm vi xử lý.
- Error code hoặc failure category hữu hạn, không chứa message tự do.
- Số lượng, tỷ lệ, phân vị hoặc xu hướng đã tổng hợp.
- Timestamp theo định dạng chuẩn và không kèm dữ liệu cá nhân.
- Liên kết dashboard/runbook tĩnh hoặc đã được kiểm tra, không chứa token.
- Correlation ID ngẫu nhiên hoặc mã incident nội bộ nếu chính sách cho phép.

Không đưa toàn bộ request, response, header, query string, stack trace, câu SQL, payload hoặc bản ghi khách hàng vào notification. Nếu người trực cần chi tiết, notification nên dẫn tới hệ thống điều tra có kiểm soát truy cập và audit.

### Quy tắc cần thiết tối thiểu

Với mỗi trường dự định đưa vào alert, hãy hỏi:

- Trường này có giúp người nhận quyết định hoặc hành động không?
- Có thể thay bằng loại lỗi, số lượng tổng hợp hoặc mã tham chiếu không?
- Kênh nhận có được phép xem trường này không?
- Trường có thể chứa giá trị do người dùng kiểm soát không?
- Giá trị có thay đổi liên tục và làm tăng cardinality hoặc alert churn không?

Nếu không có câu trả lời rõ ràng về nhu cầu và quyền truy cập, hãy bỏ trường đó khỏi notification.

## 4. Ngăn dữ liệu nhạy cảm từ nguồn

Biện pháp hiệu quả nhất là không đưa dữ liệu nhạy cảm vào telemetry ngay từ đầu.

### Thiết kế metric labels an toàn

Labels nên là các giá trị hữu hạn, ổn định và phục vụ phân tích:

- service: checkout, payment, identity.
- env: production, staging.
- region: mã vùng đã chuẩn hóa.
- status_class: 2xx, 4xx, 5xx.
- error_type: timeout, dependency_unavailable, validation_failed.
- team: đội sở hữu.

Không dùng labels cho:

- email, tên, số điện thoại hoặc customer ID.
- request body, query string hoặc nội dung exception.
- Authorization header, cookie, API key hoặc URL có token.
- order ID, session ID hoặc UUID riêng của từng request.

Metric labels được lưu theo time series và có thể xuất hiện trong query API, dashboard hoặc alert. Ngoài nguy cơ lộ dữ liệu, nhãn động còn làm cardinality tăng mạnh.

### Chuẩn hóa lỗi trước khi ghi telemetry

Thay vì ghi nguyên văn exception:

~~~text
Payment failed for customer@example.com using token=eyJ...
~~~

hãy phát ra loại lỗi đã chuẩn hóa:

~~~text
error_type="payment_provider_timeout"
service="checkout"
dependency="payment-provider"
~~~

Thông tin chi tiết cần thiết cho điều tra có thể được lưu trong log bảo vệ riêng, sau khi loại bỏ credential và trường không cần thiết. Alert chỉ nên chứa loại lỗi, số lần xảy ra và liên kết tới truy vấn đã giới hạn quyền.

### Redaction tại instrumentation và collector

Áp dụng bộ lọc theo schema ở nơi dữ liệu được tạo hoặc thu nhận:

- Không thu thập các header xác thực, cookie và trường payload không cần cho observability.
- Xóa query parameters có thể chứa token, code đăng nhập hoặc dữ liệu cá nhân khỏi URL trước khi ghi log.
- Chuẩn hóa exception và error message thành mã lỗi có danh mục.
- Áp dụng processor/redaction rule cho log và trace trước khi export sang hệ thống bên ngoài.
- Kiểm tra exporter và library không tự động gắn user attributes hoặc request context vào metric labels.

Regex có thể hữu ích cho một số định dạng đã biết, nhưng không phải giải pháp đầy đủ. Credential có thể xuất hiện dưới nhiều tên trường, cách mã hóa hoặc cấu trúc lồng nhau. Ưu tiên schema allowlist và bộ lọc có hiểu cấu trúc dữ liệu; kiểm thử với dữ liệu đại diện và cập nhật khi schema thay đổi.

## 5. Redaction, masking và pseudonymization

Ba kỹ thuật này không tương đương:

| Kỹ thuật | Cách hoạt động | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Redaction | Loại bỏ hoàn toàn giá trị hoặc thay bằng dấu chỉ đã xóa. | Credential, nội dung tự do, trường không cần thiết. | Không thể khôi phục giá trị từ notification; cần giữ bằng chứng riêng nếu quy trình điều tra yêu cầu. |
| Masking | Ẩn một phần giá trị, ví dụ chỉ hiển thị vài ký tự cuối. | Trường hợp chính sách cho phép một phần thông tin để phân biệt. | Phần còn lại vẫn có thể nhận diện cá nhân hoặc tiết lộ dữ liệu; không dùng cho secret xác thực. |
| Pseudonymization | Thay định danh bằng mã giả ổn định, có thể đối chiếu qua một cơ chế riêng. | Cần liên kết nhiều sự kiện mà không hiển thị định danh gốc. | Mã giả vẫn có thể được liên kết lại; cần bảo vệ khóa hoặc bảng ánh xạ và hạn chế quyền truy cập. |

Ví dụ masking email có thể biến một địa chỉ thành dạng a***@example.com. Cách này vẫn có thể tiết lộ thông tin và không phù hợp với mọi kênh. Với alert chung, tốt hơn là chỉ gửi tổng số tài khoản bị ảnh hưởng.

Nếu cần correlation ổn định, có thể dùng mã tham chiếu ngẫu nhiên hoặc token được tạo bằng cơ chế keyed HMAC với khóa được bảo vệ. Không dùng hash không khóa của email, số điện thoại hoặc ID có không gian giá trị nhỏ để giả định dữ liệu đã ẩn danh; người khác có thể thử từ điển và đối chiếu. Mã giả vẫn phải được xem là dữ liệu có thể liên kết theo chính sách bảo mật.

Không bao giờ mask một phần API key, password, bearer token hoặc session cookie rồi gửi vào notification. Với secret, lựa chọn an toàn là không đưa nó vào thông báo.

## 6. Thiết kế labels và annotations an toàn

Labels được dùng cho identity, grouping, routing và inhibition. Chúng thường xuất hiện trong giao diện, API và template. Vì vậy, hãy dùng danh sách cho phép (allowlist) cho các label có thể truyền ra notification.

Ví dụ labels an toàn:

~~~yaml
labels:
  service: checkout
  team: checkout
  env: production
  region: ap-southeast-1
  severity: page
  error_type: payment_provider_timeout
~~~

Ví dụ annotations chỉ chứa thông tin vận hành:

~~~yaml
annotations:
  summary: "Checkout không hoàn tất thanh toán đúng hạn"
  description: "Tỷ lệ timeout của payment provider vượt ngưỡng trong 5 phút tại production."
  dashboard_url: "https://grafana.example.internal/d/checkout-health"
  runbook_url: "https://runbooks.example.internal/checkout/payment-timeout"
~~~

Địa chỉ trong ví dụ là URL nội bộ minh họa. Khi triển khai, dùng link thực đã được phê duyệt và xác minh quyền truy cập. URL không được chứa access token, signed query parameter hoặc dữ liệu khách hàng.

Tránh các labels như:

~~~yaml
labels:
  customer_email: "customer@example.com"
  authorization: "Bearer example-secret"
  request_body: "..."
  exception_message: "..."
~~~

Ngay cả khi template không hiển thị các trường này, chúng vẫn tồn tại trong alert data và có thể được truy xuất qua API hoặc receiver khác. Không đưa chúng vào alert labels.

### Annotation cũng cần được lọc

Annotations không quyết định fingerprint như labels, nhưng thường được hiển thị nguyên văn trong notification. Do đó, không đưa stack trace, request URL đầy đủ, user input hoặc payload vào annotations.

Nếu dùng template variable như $labels hoặc $value, hãy xác định chính xác các labels nào được giữ lại và chúng có thể chứa dữ liệu gì. Một nhãn được xem là an toàn ở metric này chưa chắc an toàn ở metric khác. Áp dụng allowlist theo alert class thay vì in toàn bộ labels.

## 7. Template và nội dung động

Template có thể kết hợp alert labels, annotations và dữ liệu từ receiver. Nội dung động cần được xem như dữ liệu đầu vào không đáng tin cậy, đặc biệt khi có nguồn từ ứng dụng hoặc người dùng.

Các rủi ro thường gặp:

- Chuỗi do người dùng cung cấp chèn Markdown hoặc HTML làm sai định dạng thông báo.
- Tên file hoặc URL chứa newline làm giả mạo thêm một dòng log.
- Chuỗi có @channel, @here hoặc cú pháp mention làm đánh thức nhiều người không cần thiết.
- URL chứa query token bị ghi vào lịch sử chat hoặc email.
- Template in toàn bộ labels, annotations hoặc stack trace không qua allowlist.

Hãy:

- Dùng trường đã chuẩn hóa thay vì nội dung tự do.
- Escape dữ liệu theo ngữ cảnh HTML, Markdown, JSON hoặc log format.
- Không nối chuỗi người dùng vào URL hoặc biểu thức template mà không kiểm tra.
- Hạn chế mention theo danh sách receiver được phê duyệt.
- Giữ template có cấu trúc, giới hạn độ dài và có fallback khi trường thiếu.
- Không hiển thị toàn bộ label set hoặc toàn bộ payload chỉ để tiện debug.

Escape giúp ngăn một số lỗi định dạng và injection, nhưng không thay thế redaction. Một token đã được HTML-escape vẫn là token bị lộ.

## 8. Liên kết điều tra an toàn

Notification nên dẫn tới dashboard, runbook hoặc truy vấn có thể giúp người trực xác định nguyên nhân. Link cần được thiết kế để không mang theo bí mật.

Không đưa vào URL:

- Access token, API key hoặc session identifier.
- Signed URL có thời hạn hoặc chữ ký truy cập.
- Email, customer ID hoặc order ID nếu không được phê duyệt.
- Query string chứa nội dung tìm kiếm hoặc dữ liệu người dùng.
- Nội dung exception hoặc request body.

Ưu tiên URL dashboard tĩnh với biến lọc được giới hạn bằng labels đã chuẩn hóa. Nếu cần mở một incident hoặc trace cụ thể, dùng mã tham chiếu ngẫu nhiên và để hệ thống đích kiểm tra quyền truy cập trước khi hiển thị chi tiết.

Không nhúng credential vào URL với giả định link chỉ được gửi trong kênh riêng. URL có thể xuất hiện trong browser history, proxy log, analytics, referrer header và notification archive.

## 9. Kiểm soát kênh nhận và quyền truy cập

Sau khi nội dung được làm sạch, cần bảo vệ đường truyền và nơi lưu:

- Dùng receiver và integration đã được tổ chức phê duyệt.
- Hạn chế thành viên kênh theo vai trò và nhu cầu công việc.
- Dùng webhook secret riêng, scope tối thiểu và cơ chế rotate.
- Truyền dữ liệu qua TLS và bảo vệ secret của integration trong secret manager.
- Không ghi request header hoặc webhook credential vào log ứng dụng.
- Đặt retention cho notification history, ticket và log delivery theo chính sách.
- Kiểm tra quyền export, forward, download và truy cập trên thiết bị.
- Rà soát thành viên và receiver khi đội thay đổi hoặc tích hợp ngừng sử dụng.

Không dùng chung một webhook secret cho nhiều dịch vụ nếu có thể tách quyền. Nếu một integration bị lộ, phạm vi thu hồi sẽ nhỏ hơn khi credential được phân tách.

## 10. Kiểm thử rò rỉ trước khi triển khai

Kiểm thử cần xác minh nội dung thực sự đến các kênh nhận, không chỉ xem cấu hình template. Dùng dữ liệu giả lập, không dùng credential hoặc dữ liệu khách hàng thật để thử.

### Tạo bộ dữ liệu canary giả

Chuẩn bị các giá trị kiểm thử không có quyền truy cập thực, ví dụ:

~~~text
CANARY_API_TOKEN_DO_NOT_USE_7F3A
fake.user@example.invalid
FAKE_SESSION_COOKIE_12345
FAKE_PAYMENT_REFERENCE_98765
~~~

Đưa các giá trị giả vào input thử nghiệm ở staging hoặc receiver test, sau đó xác minh chúng không xuất hiện trong:

- Alert labels và annotations.
- Prometheus/Alertmanager alert API hoặc giao diện.
- Nội dung email, chat và pager.
- Webhook payload, receiver log và retry queue.
- Dashboard link, query parameter và incident ticket.

Nếu dùng công cụ secret scanning hoặc DLP, cấu hình để tìm các canary và pattern nhạy cảm trong payload thử nghiệm. Không coi việc không khớp regex là bằng chứng tuyệt đối rằng không có dữ liệu nhạy cảm.

### Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Exception chứa chuỗi giống token | Alert chỉ hiển thị error_type đã chuẩn hóa. |
| Request có email hoặc số điện thoại | Notification không chứa giá trị định danh. |
| URL đầu vào có query token | Link được loại bỏ hoặc chuẩn hóa; không có token trong query. |
| User input chứa Markdown/HTML/mention | Nội dung được escape hoặc loại bỏ; không tạo mention ngoài ý muốn. |
| Annotation có trường không nằm trong allowlist | Template không hiển thị trường đó. |
| Một alert có nhiều labels | Chỉ labels được phép xuất hiện trong notification. |
| Webhook thất bại và retry | Payload và log retry vẫn không chứa secret hoặc PII. |
| Người không thuộc đội mở notification | Hệ thống từ chối truy cập chi tiết bị giới hạn. |
| Canary xuất hiện trong nguồn log thử | Pipeline redaction ngăn canary đi tới kênh notification. |

### Kiểm thử sau thay đổi

Mỗi lần thêm label, annotation, receiver, template hoặc dashboard link cần chạy lại bộ kiểm thử. Thay đổi instrumentation cũng có thể vô tình đưa trường mới vào labels hoặc trace attributes. Đặt kiểm tra schema và secret scanning vào CI nếu pipeline hỗ trợ.

## 11. Xử lý khi notification đã làm lộ dữ liệu

Nếu phát hiện credential hoặc dữ liệu nhạy cảm đã được gửi:

1. **Xác định loại dữ liệu và phạm vi:** trường nào bị lộ, alert nào, thời gian nào và những kênh nào đã nhận.
2. **Hạn chế lan truyền:** dừng rule hoặc integration gây phát tán nếu cần; hạn chế quyền truy cập vào notification và bản sao.
3. **Thu hồi bí mật:** rotate API key, password, webhook secret hoặc vô hiệu hóa session/token bị lộ theo quy trình.
4. **Kiểm tra sử dụng trái phép:** xem audit log và hoạt động liên quan trong khoảng thời gian có nguy cơ.
5. **Xử lý bản sao:** xóa hoặc hạn chế notification, ticket, log và export theo khả năng của từng hệ thống và chính sách lưu trữ.
6. **Đánh giá tác động riêng tư:** chuyển tới đầu mối bảo mật hoặc quyền riêng tư theo quy trình nội bộ nếu có dữ liệu cá nhân.
7. **Sửa nguồn:** loại bỏ trường khỏi instrumentation, labels, annotations, template hoặc URL.
8. **Kiểm thử lại:** phát canary giả và xác nhận không còn rò rỉ qua toàn bộ đường truyền.

Không sao chép secret bị lộ vào ticket hoặc báo cáo để “ghi bằng chứng”. Ghi tên trường, loại credential, phạm vi và thời gian; lưu bằng chứng nhạy cảm trong hệ thống được phê duyệt và phân quyền.

## 12. Lỗi thường gặp

- Chỉ ẩn dữ liệu trong template trong khi secret vẫn tồn tại ở metric labels hoặc alert API.
- Đưa toàn bộ exception message, stack trace hoặc request payload vào annotation.
- Cho rằng dữ liệu đã an toàn vì kênh chat là private.
- Mask một phần API key hoặc token rồi gửi cho người trực.
- Hash email hoặc số điện thoại không có khóa rồi coi là dữ liệu ẩn danh.
- Đưa token vào query string của dashboard URL.
- In toàn bộ labels mà không có allowlist.
- Dùng regex đơn giản làm lớp bảo vệ duy nhất cho mọi định dạng dữ liệu.
- Không escape nội dung do người dùng kiểm soát trước khi đưa vào Markdown, HTML hoặc log.
- Kiểm thử template nhưng không kiểm thử webhook retry, ticket và notification history.
- Không rotate credential sau khi xác nhận secret đã được gửi ra kênh không phù hợp.

## 13. Checklist trước khi bật notification

- [ ] Có phân loại dữ liệu và allowlist cho labels, annotations và template.
- [ ] Không có password, API key, token, cookie, private key hoặc connection string trong telemetry và alert.
- [ ] Không có email, số điện thoại, tên, account ID hoặc payload cá nhân không cần thiết.
- [ ] Nội dung lỗi được chuẩn hóa thành error code hoặc failure category.
- [ ] Dữ liệu động và không đáng tin cậy không được in trực tiếp vào notification.
- [ ] Giá trị cần thay đổi hoặc chẩn đoán nằm trong annotations đã được lọc.
- [ ] Dashboard và runbook URL không chứa credential, signed query hoặc dữ liệu cá nhân.
- [ ] Template escape nội dung theo đúng định dạng đầu ra và giới hạn mention.
- [ ] Receiver, webhook secret, TLS, thành viên kênh và retention được kiểm soát.
- [ ] Đã thử canary giả qua alert API, email, chat, pager, webhook và ticket.
- [ ] Đã kiểm tra retry queue, delivery logs và bản sao notification.
- [ ] Có quy trình thu hồi secret và xử lý khi dữ liệu đã bị phát tán.
- [ ] Mọi thay đổi schema, rule, template hoặc receiver đều kích hoạt kiểm thử lại.

## Kết luận

Notification chỉ nên mang dữ liệu tối thiểu cần thiết để người trực xác định tác động và bắt đầu xử lý. Hãy ngăn bí mật và dữ liệu cá nhân từ instrumentation, dùng labels ổn định có allowlist, giữ nội dung động trong annotations đã lọc, escape theo ngữ cảnh và dẫn tới hệ thống điều tra có kiểm soát quyền truy cập. Kiểm thử toàn bộ đường truyền bằng canary giả giúp phát hiện rò rỉ ở alert API, template, webhook, retry và lịch sử nhận. Nếu secret đã bị lộ, cần thu hồi hoặc rotate và kiểm tra các bản sao theo quy trình bảo mật.
