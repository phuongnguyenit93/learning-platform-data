# Tránh lộ bí mật qua log, màn hình chẩn đoán và tệp đóng gói

Một secret có thể được bảo vệ tốt trong secret manager nhưng vẫn bị lộ khi ứng dụng ghi request vào log, kỹ sư chụp màn hình trang cấu hình, pipeline in biến môi trường hoặc Docker image giữ lại một tệp credential trong layer cũ. Những bản sao này thường tồn tại lâu hơn sự cố ban đầu: log được chuyển đến nhiều hệ thống, ảnh chụp được đính kèm ticket, artifact được lưu trong registry và support bundle được gửi cho nhà cung cấp.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc quản lý cấu hình và secrets phải bao gồm toàn bộ vòng đời sử dụng và xử lý dữ liệu chẩn đoán. ORR cần xác minh rằng nhóm biết dữ liệu nào phải được giữ kín, những kênh nào có thể vô tình thu thập dữ liệu đó, cách ngăn việc ghi hoặc đóng gói, cách kiểm thử cơ chế che lọc và cách ứng phó nếu secret đã xuất hiện. Mục tiêu là bảo đảm log, màn hình chẩn đoán và tệp đóng gói vẫn hữu ích cho vận hành mà không trở thành nơi lưu trữ credential hoặc dữ liệu nhạy cảm.

## 1. Nhận diện secret và dữ liệu nhạy cảm

Secret là thông tin mà người hoặc hệ thống có thể dùng để xác thực, cấp quyền, giải mã, ký hoặc truy cập tài nguyên. Nếu bị lộ, secret có thể cho phép người khác giả danh workload, đọc dữ liệu, thay đổi hạ tầng hoặc thực hiện giao dịch.

Các loại thường gặp:

- Password, database credential và connection string có chứa username/password.
- API key, access token, refresh token, bearer token và session cookie.
- Private key, signing key, SSH key, certificate kèm private key và khóa mã hóa.
- Cloud credential, service account key, kubeconfig có token hoặc client certificate.
- Webhook secret, signing secret, OAuth client secret và thông tin xác thực của nhà cung cấp.
- Recovery code, bootstrap token, mật khẩu tạm và credential khẩn cấp.
- URL có chứa userinfo, token trong query string hoặc đường dẫn truy cập ký số.

Một số dữ liệu không phải secret theo nghĩa xác thực nhưng vẫn cần bảo vệ: dữ liệu cá nhân, thông tin thanh toán, payload nghiệp vụ, định danh khách hàng, địa chỉ nội bộ, cấu trúc mạng, thông tin lỗ hổng và dữ liệu hỗ trợ khách hàng. Log và gói chẩn đoán có thể chứa đồng thời secret lẫn dữ liệu nhạy cảm, vì vậy chính sách phân loại cần áp dụng cho cả hai.

### Phân loại theo hậu quả nếu bị lộ

| Nhóm | Ví dụ | Hậu quả có thể xảy ra |
|---|---|---|
| Secret có quyền cao | Cloud administrator key, signing key, database owner credential | Chiếm quyền diện rộng, đọc/sửa dữ liệu hoặc ký nội dung giả |
| Secret của workload | API token, service account credential, webhook secret | Giả danh dịch vụ, truy cập API hoặc gửi yêu cầu trái phép |
| Secret phiên | Session cookie, refresh token, temporary access token | Chiếm phiên người dùng hoặc workload trong thời hạn token |
| Dữ liệu nghiệp vụ nhạy cảm | Payload giao dịch, thông tin cá nhân, dữ liệu thanh toán | Vi phạm quyền riêng tư, hợp đồng hoặc nghĩa vụ pháp lý |
| Thông tin vận hành nội bộ | Hostname, topology, endpoint quản trị, stack trace | Hỗ trợ trinh sát, khai thác hoặc mở rộng phạm vi tấn công |

Không nên cho rằng một token hết hạn ngay lập tức là vô hại. Token có thể còn hiệu lực ở hệ thống khác, có thể được đổi lấy credential mới hoặc để lộ cách cấu hình và danh tính nội bộ. Khi nghi ngờ secret bị lộ, cần xử lý theo quy trình incident và rotation thay vì tự đánh giá rằng giá trị đó không còn quan trọng.

## 2. Những kênh dễ làm lộ secret

Secret có thể xuất hiện ở bất kỳ nơi nào ghi, hiển thị, sao chép hoặc lưu lại dữ liệu runtime. Cần lập danh sách kênh theo cách ứng dụng được phát triển, triển khai, hỗ trợ và đóng gói.

| Kênh | Ví dụ rò rỉ | Vì sao dễ bị bỏ sót |
|---|---|---|
| Application log | Authorization header, cookie, request body, SQL có tham số nhạy cảm | Log được tạo tự động ở nhiều lớp |
| Access log / gateway | Query string có token, URL ký số, header xác thực | Middleware hoặc proxy ghi request trước khi ứng dụng xử lý |
| Trace / APM | Span attribute, baggage, exception, captured request/response | Agent tự thu thập dữ liệu mà nhóm ứng dụng không nhìn thấy |
| Metric / label | Token hoặc email bị đưa vào label, giá trị định danh có cardinality cao | Label thường được giữ lâu và nhân bản trên nhiều backend |
| Exception / crash dump | Object chứa credential, environment, memory, request context | Dump có thể chứa dữ liệu trong bộ nhớ tại thời điểm lỗi |
| Màn hình chẩn đoán | Trang environment/config, debug endpoint, admin console | Có thể hiển thị giá trị đã resolve thay vì tên biến |
| Terminal / shell | printenv, set -x, command history, process arguments | Nội dung xuất hiện trên màn hình, transcript hoặc audit session |
| CI/CD output | Build log, test report, deployment output, masked variable | Masking không bảo vệ mọi dạng biến đổi của secret |
| Ảnh chụp / quay màn hình | Dashboard, console, DevTools, ticket hoặc cuộc họp | Ảnh dễ được tải xuống, chuyển tiếp và lưu ngoài hệ thống gốc |
| Support bundle | Config dump, log archive, heap dump, thread dump | Bundle thường gom dữ liệu từ nhiều thư mục và dịch vụ |
| Artifact / package | .env, kubeconfig, private key, rendered manifest, build cache | File bị xóa ở bước sau vẫn có thể còn trong layer hoặc archive |
| Registry / cache | Container layer, package cache, CI cache, artifact retention | Nhiều người hoặc pipeline khác có thể tải lại bản cũ |

Đánh giá phải bao gồm cả dữ liệu được tạo bởi ứng dụng và dữ liệu do nền tảng, agent, công cụ triển khai hoặc người vận hành thu thập. Việc ứng dụng không tự log token không đủ nếu reverse proxy, APM agent hoặc lệnh chẩn đoán vẫn ghi token đó.

## 3. Nguyên tắc thiết kế: không thu thập secret nếu không cần

Che lọc (redaction) có vai trò quan trọng, nhưng biện pháp mạnh hơn là không đưa secret vào dữ liệu chẩn đoán ngay từ đầu. Khi log hoặc ảnh chụp đã được tạo, việc xóa bản sao khỏi mọi nơi rất khó vì dữ liệu có thể đã được chuyển tiếp, sao lưu hoặc lập chỉ mục.

Áp dụng các nguyên tắc sau:

1. **Không ghi secret trực tiếp:** Không log password, token, private key, cookie, authorization header hoặc giá trị secret đã resolve.
2. **Ưu tiên allowlist:** Chỉ ghi các trường được xác định là an toàn; không ghi toàn bộ object rồi cố gắng xóa trường nhạy cảm.
3. **Giảm dữ liệu:** Chỉ thu thập nội dung cần cho chẩn đoán; tránh log toàn bộ request/response hoặc dump toàn bộ environment.
4. **Dùng định danh thay thế:** Dùng request ID, trace ID hoặc một mã tham chiếu không mang quyền truy cập thay cho token hoặc dữ liệu định danh nhạy cảm.
5. **Giới hạn quyền và thời gian lưu:** Log, trace, ảnh và artifact cần quyền đọc phù hợp, retention xác định và audit.
6. **Kiểm tra trước khi chia sẻ:** Redact và rà soát support bundle, ảnh chụp, báo cáo test và artifact trước khi gửi ra ngoài.
7. **Kiểm thử bằng dữ liệu giả:** Dùng canary/test secret có thể nhận diện, không dùng credential production để chứng minh redaction.

Redaction là lớp bảo vệ bổ sung. Nó không thay thế việc thiết kế logging an toàn, kiểm soát quyền truy cập và xử lý incident khi dữ liệu thực sự bị lộ.

## 4. Ghi log an toàn

Log nên tập trung vào sự kiện, trạng thái và dữ liệu đủ để điều tra. Một bản ghi tốt cho biết điều gì xảy ra, khi nào, với thành phần nào và có thể tra cứu request liên quan bằng mã tham chiếu. Nó không cần lưu lại credential hoặc toàn bộ nội dung trao đổi.

### Chọn trường log theo allowlist

Ví dụ, với một request thanh toán, các trường có thể hữu ích:

| Trường | Có nên ghi? | Cách ghi an toàn |
|---|---|---|
| Timestamp | Có | Thời gian theo chuẩn và timezone rõ |
| Request/trace ID | Có | ID ngẫu nhiên hoặc định danh truy vết không mang quyền truy cập |
| Service và operation | Có | Tên service, route template hoặc operation code |
| HTTP status / error class | Có | Mã trạng thái và loại lỗi đã chuẩn hóa |
| Duration | Có | Thời gian xử lý theo đơn vị thống nhất |
| Dependency name | Có | Tên logic, tránh ghi credential trong endpoint |
| User identifier | Tùy chính sách | Dùng ID giả danh hoặc giá trị đã giảm định danh |
| Request body | Thường không | Chỉ ghi các trường allowlist đã được phân loại |
| Authorization / Cookie | Không | Loại bỏ hoàn toàn |
| Password / API key / private key | Không | Không ghi ở bất kỳ mức log nào |
| Full connection string | Không | Ghi tên datasource hoặc connection pool ID |
| Query string | Không mặc định | Loại bỏ hoặc chỉ giữ tham số không nhạy cảm đã cho phép |

Không dùng quy tắc “log tất cả rồi thay một vài tên trường”. Schema request thay đổi có thể thêm trường nhạy cảm mới mà bộ lọc không biết. Allowlist giúp trường mới không tự động xuất hiện trong log.

### Structured logging và dữ liệu lỗi

Structured logging giúp xác định trường nào được phép ghi và dễ kiểm tra bằng máy. Ví dụ một log an toàn:

~~~json
{
  "timestamp": "2026-12-01T09:15:30Z",
  "level": "ERROR",
  "service": "order-api",
  "operation": "create-order",
  "request_id": "req-8f3c2a",
  "dependency": "payment-provider",
  "error_code": "DEPENDENCY_TIMEOUT",
  "duration_ms": 1800,
  "retry_count": 1
}
~~~

Không đưa access token, session cookie, raw payload hoặc connection string vào bản ghi. Khi cần điều tra một giao dịch, dùng request ID hoặc mã giao dịch đã được phân loại để truy xuất dữ liệu trong hệ thống chuyên dụng có kiểm soát.

Exception có thể chứa URL, query, header, SQL parameter hoặc nội dung object. Không mặc định rằng exception message, toString() hoặc stack trace luôn an toàn. Cần chuẩn hóa lỗi ra mã và thông điệp phù hợp; chỉ ghi stack trace ở nơi có quyền truy cập và retention phù hợp, sau khi kiểm tra framework không đính kèm secret vào message.

### Access log, proxy và query string

Web server, API gateway, ingress và reverse proxy có thể ghi URL đầy đủ. Nếu token hoặc chữ ký được đặt trong query string, nó có thể xuất hiện trong access log, browser history, analytics và referrer. Tránh đặt credential trong URL. Dùng header phù hợp và cấu hình access log chỉ ghi route template hoặc đường dẫn đã loại bỏ tham số nhạy cảm.

Với URL ký số hoặc link có token tạm thời, coi toàn bộ URL là secret trong thời gian hiệu lực. Không copy vào ticket hoặc chat; nếu cần tham chiếu, tạo một mã giao dịch không có khả năng truy cập.

### Log mức debug và SQL

Debug log thường tăng độ chi tiết và có thể ghi request/response, object, SQL bind parameter hoặc cấu hình đã resolve. Không bật debug toàn cục trong production chỉ để điều tra nhanh. Nếu cần tăng log:

- Giới hạn service, component, thời gian và phạm vi request.
- Dùng log schema an toàn giống production.
- Tắt capture body/header không cần thiết.
- Kiểm tra quyền truy cập và retention của log sink.
- Có thời điểm tự động tắt hoặc người chịu trách nhiệm tắt.
- Ghi nhận thay đổi theo quy trình production.

SQL log có thể chứa email, số tài khoản, token hoặc giá trị nghiệp vụ. Ưu tiên query fingerprint, operation name, duration và số hàng bị ảnh hưởng; tránh log bind value nếu không có nhu cầu đã được phê duyệt.

## 5. Trace, APM, metrics và telemetry

Observability agent có thể tự động thu thập dữ liệu vượt ngoài những gì nhóm viết trong application log. Distributed trace, error tracker và APM có thể capture header, URL, request body, SQL statement, exception local variable hoặc baggage. Cần kiểm tra cấu hình thực tế của agent, exporter và backend.

### Trace và span attributes

Chỉ đưa vào span những thuộc tính có giá trị chẩn đoán và không chứa bí mật. Các trường như http.route, http.request.method, http.response.status_code, server.address đã chuẩn hóa và service name thường hữu ích. Tránh lưu:

- Authorization, Cookie, Set-Cookie hoặc token header.
- Full URL có query string chứa token.
- Request/response body không được phân loại.
- Database connection string hoặc bind parameter nhạy cảm.
- Secret trong baggage hoặc custom span attribute.

Baggage có thể được truyền qua nhiều service. Một giá trị nhạy cảm được thêm ở service đầu có thể xuất hiện trong trace của toàn bộ chuỗi. Chỉ truyền correlation ID và thuộc tính không nhạy cảm; giới hạn kích thước và kiểm tra danh sách key được phép.

### Metrics và label

Metric label thường được lưu lâu và nhân bản trên nhiều hệ thống. Không đưa token, email, session ID, customer name hoặc raw URL vào label. Ngoài nguy cơ lộ dữ liệu, giá trị duy nhất trên mỗi request còn làm cardinality tăng mạnh, gây tốn bộ nhớ và chi phí.

Ưu tiên label có tập giá trị hữu hạn như service, environment, route template, status class và dependency name. Nếu cần phân tích một request riêng, dùng trace ID trong log/trace có kiểm soát, không biến ID đó thành metric label.

### Kiểm tra cấu hình agent

Trong ORR, reviewer nên xem:

- Cấu hình auto-instrumentation và request/response capture.
- Danh sách header được phép hoặc bị loại bỏ.
- Quy tắc scrub exception, SQL statement và span attribute.
- Sampling, retention, quyền truy cập và vị trí lưu dữ liệu.
- Cấu hình exporter, collector và kênh chuyển tiếp đến nhà cung cấp.
- Kết quả kiểm thử bằng canary secret giả.

Không chỉ kiểm tra file cấu hình ban đầu. Một số agent có thể được cấu hình từ biến môi trường, remote config hoặc dashboard quản trị; cần xác minh giá trị đang có hiệu lực.

## 6. Màn hình chẩn đoán, admin console và terminal

Màn hình chẩn đoán giúp vận hành nhanh nhưng thường có quyền truy cập rộng và hiển thị giá trị runtime đã được giải quyết. Một trang cấu hình có thể vô tình tiết lộ password, token, private endpoint hoặc biến môi trường. Những màn hình này cần được thiết kế theo nguyên tắc hiển thị tối thiểu.

### Endpoint và trang chẩn đoán

Các endpoint như environment/config dump, debug page, actuator endpoint, admin console hoặc trang hiển thị request context cần được rà soát:

- Chỉ bật endpoint thực sự cần cho vận hành.
- Yêu cầu xác thực mạnh và phân quyền theo vai trò.
- Không trả về giá trị secret đã resolve; chỉ hiển thị tên tham chiếu hoặc trạng thái có/không.
- Không hiển thị environment variable, system property, credential hay token.
- Giới hạn mạng truy cập, ghi audit và rate limit.
- Tắt debug route và diagnostic dump không cần thiết trong production.
- Có cơ chế tạm thời bật chức năng chẩn đoán, người phê duyệt và thời hạn tự tắt.

Ví dụ hiển thị an toàn:

| Không an toàn | Thay bằng |
|---|---|
| DB_PASSWORD = giá trị thật | DB_PASSWORD: configured (value hidden) |
| PAYMENT_TOKEN = giá trị thật | PAYMENT_TOKEN: present; source=secret-manager |
| Full connection string | datasource=orders-primary; connection=available |
| Private key nội dung PEM | signing-key: key-id=orders-signing-v3; status=available |

Không nên dùng mặt nạ cố định bằng dấu sao rồi cho phép nhấn “show value” trong mọi vai trò. Nếu một tác vụ vận hành thực sự cần truy cập secret, hãy dùng luồng truy cập secret manager có kiểm soát, audit và thời hạn thay vì mở secret trong dashboard chung.

### Terminal và lệnh chẩn đoán

Các lệnh sau có thể làm lộ secret khi chạy trong phiên terminal được ghi lại:

- printenv, env, set hoặc lệnh liệt kê toàn bộ biến môi trường.
- Shell tracing như set -x khiến giá trị mở rộng xuất hiện trong transcript.
- Lệnh truyền credential trực tiếp qua command argument, nơi có thể bị ghi vào shell history, process list hoặc audit log.
- curl -v hoặc công cụ debug HTTP hiển thị header xác thực.
- kubectl describe, manifest render hoặc lệnh dump cấu hình có thể hiển thị secret.
- Lệnh in toàn bộ file .env, kubeconfig, credential hoặc config đã resolve.

Khi chẩn đoán, chỉ truy vấn trường cần thiết và tránh xuất giá trị. Dùng secret reference, trạng thái tồn tại, version, key ID hoặc kết quả xác thực thay cho nội dung secret. Truyền credential qua cơ chế được công cụ hỗ trợ như secret store hoặc file descriptor an toàn; không đặt secret literal trong câu lệnh có thể được ghi lại.

### Ảnh chụp màn hình và chia sẻ màn hình

Trước khi chụp hoặc chia sẻ:

1. Đóng tab, cửa sổ và terminal không liên quan.
2. Kiểm tra URL, query string, header, cookie, console, notification và nội dung autocomplete.
3. Che thông tin nhạy cảm ngay trên bản sao dùng để chia sẻ; không dựa vào việc crop sơ sài nếu ảnh gốc vẫn được đính kèm.
4. Xác nhận người nhận, kênh lưu và quyền truy cập.
5. Chỉ giữ phần màn hình cần thiết để giải thích vấn đề.
6. Không đưa ảnh có secret vào ticket công khai, chat nhóm rộng hoặc tài liệu đào tạo.

Blur hoặc che bằng hình chữ nhật trong một công cụ chỉnh sửa có thể không xóa dữ liệu gốc nếu file giữ layer hoặc metadata. Hãy xuất một bản đã làm phẳng, kiểm tra lại ảnh cuối và xóa bản nháp không cần thiết theo chính sách lưu trữ. Nếu secret đã xuất hiện trong bản chia sẻ, coi đó là sự cố lộ lọt và thực hiện rotation.

## 7. Crash dump, heap dump và support bundle

Crash dump và heap dump có thể chứa một phần hoặc toàn bộ trạng thái bộ nhớ của tiến trình. Vì credential thường được nạp vào bộ nhớ để sử dụng, dump có thể chứa token, password, private key, request payload và dữ liệu phiên. Thread dump thường ít dữ liệu hơn nhưng stack, thread name, local context hoặc log kèm theo vẫn có thể để lộ thông tin.

Support bundle có thể thu thập:

- Log của ứng dụng và hệ điều hành.
- File cấu hình, biến môi trường hoặc manifest đã render.
- Heap/core dump, thread dump và process metadata.
- Kubernetes describe, event, secret reference hoặc config map.
- Network trace, packet capture, browser HAR và HTTP transcript.
- Package list, artifact manifest, cache và file tạm.

Trước khi tạo bundle, xác định chính xác file và trường sẽ được thu thập. Ưu tiên bundle có danh sách allowlist và bộ lọc được kiểm thử. Không thu thập heap/core dump mặc định; chỉ tạo khi có nhu cầu, quyền phê duyệt và nơi lưu được bảo vệ phù hợp.

### Quy trình tạo và chia sẻ support bundle

1. Ghi mục đích, người yêu cầu, hệ thống và khoảng thời gian cần điều tra.
2. Chọn tập dữ liệu tối thiểu; loại bỏ file chứa credential và payload không cần thiết.
3. Chạy bộ scrub/redaction trên bản sao, giữ nguồn gốc và log kiểm tra riêng theo chính sách.
4. Quét secret bằng công cụ phù hợp và kiểm tra thủ công các trường có rủi ro cao.
5. Xác nhận archive không chứa file ẩn, file tạm, metadata hoặc bản sao chưa được scrub.
6. Mã hóa bundle, giới hạn người nhận, dùng kênh chuyển file được phê duyệt và đặt thời hạn truy cập.
7. Ghi nhận người nhận, mục đích, thời gian chia sẻ và ngày xóa.

Không gửi bundle qua email hoặc dịch vụ chia sẻ công khai chỉ vì dung lượng lớn. Nếu nhà cung cấp cần dữ liệu, xác minh kênh hỗ trợ chính thức, điều khoản xử lý dữ liệu và quyền truy cập trước khi gửi.

## 8. Ngăn secret lọt vào container image và gói phát hành

Một secret được thêm vào image rồi xóa ở layer sau vẫn có thể được phục hồi từ layer trước. Tương tự, file bị loại khỏi thư mục làm việc cuối cùng vẫn có thể nằm trong build cache, artifact archive hoặc package intermediate.

### Các nguồn lộ lọt trong quá trình build

| Nguồn | Ví dụ | Rủi ro |
|---|---|---|
| Dockerfile ARG / ENV | Truyền token hoặc password qua build argument hay image environment | Có thể xuất hiện trong metadata, history hoặc cấu hình image |
| Layer build | COPY .env rồi RUN rm .env ở layer sau | Layer cũ vẫn chứa nội dung file |
| Build context | .env, .git, kubeconfig, private key nằm trong thư mục build | File có thể được gửi cho builder hoặc được copy vào image |
| Package archive | Credential, config production, dump hoặc file tạm được đóng gói | Người tải package có thể đọc dữ liệu |
| Rendered manifest | Secret literal được render vào YAML hoặc Helm output | Artifact CI và log có thể giữ giá trị |
| Build cache | Secret hoặc file tạm được dùng trong bước build | Cache có thể được chia sẻ giữa job hoặc runner |
| CI artifact | Test report, debug archive, .env, log verbose | Artifact retention mở rộng phạm vi người có thể truy cập |
| Source map / debug symbol | Source nội bộ, URL hoặc biến build chứa dữ liệu nhạy cảm | Gói phát hành có thể tiết lộ thông tin không cần thiết |

### Docker build và secret mount

Không truyền credential bằng Dockerfile ARG hoặc ENV. Với BuildKit, dùng secret mount dành cho build step cần truy cập secret; mount không được lưu như một layer của image nếu dùng đúng cách. Vẫn phải kiểm tra lệnh build không sao chép hoặc in nội dung secret ra file, stdout hay cache.

Ví dụ minh họa:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=package_token \
    fetch-private-dependency --token-file /run/secrets/package_token
~~~

Lệnh fetch-private-dependency ở đây là minh họa cho công cụ có khả năng đọc token từ file được mount. Nếu công cụ chỉ nhận token qua tham số hoặc ghi token vào log, cần chọn phương thức xác thực khác hoặc cấu hình công cụ để không lộ giá trị. Không in nội dung file secret để kiểm tra.

### Build context và .dockerignore

Chỉ đưa file cần thiết vào build context. Một .dockerignore có thể loại các file thường không cần:

~~~text
.git
.env
.env.*
*.pem
*.key
*.p12
*.pfx
kubeconfig*
secrets/
tmp/
support-bundle/
~~~

Danh sách phải được điều chỉnh theo repository; đừng thêm ngoại lệ rộng khiến file cần bảo vệ lại được đưa vào context. .dockerignore giảm nguy cơ gửi file cho builder nhưng không thay thế kiểm tra Dockerfile, build script và artifact cuối.

### Kiểm tra image và package sau build

Trước khi phát hành:

- Quét filesystem và các layer của container image bằng công cụ phát hiện secret.
- Kiểm tra image history, config metadata và environment variable.
- Liệt kê nội dung package/archive và tìm file cấu hình, key, dump, log hoặc .env.
- Kiểm tra build cache và CI artifact có thể truy cập bởi job khác.
- Xác nhận image không chứa credential runtime; lấy secret khi chạy bằng workload identity hoặc secret manager.
- Kiểm tra registry access, retention, tag immutability và quy trình xóa artifact bị lộ.

Đừng chỉ quét filesystem cuối cùng của container. Secret có thể còn trong layer trước, metadata, history, cache hoặc build log. Khi một image đã được push, việc tạo image mới không làm bản cũ biến mất khỏi registry, mirror hoặc máy đã pull; cần xử lý các bản sao theo quy trình incident.

## 9. Redaction và masking đúng cách

Redaction là loại bỏ hoặc thay thế dữ liệu nhạy cảm trước khi lưu hoặc chia sẻ. Masking là hiển thị một phần hoặc ký hiệu thay thế. Với secret xác thực, ưu tiên không lưu giá trị; che một phần chỉ phù hợp khi phần được hiển thị không đủ để khôi phục hoặc sử dụng secret.

### Redact tại nguồn và kiểm tra ở nhiều lớp

Thực hiện kiểm soát ở:

1. **Ứng dụng:** Không log trường nhạy cảm, chuẩn hóa exception và dùng schema allowlist.
2. **Middleware/proxy:** Loại header, cookie, query parameter và body capture không cần thiết.
3. **Telemetry agent/collector:** Scrub thuộc tính, span, event và exception trước khi export.
4. **Log/trace backend:** Áp dụng quyền, retention, detection và chính sách chia sẻ.
5. **Export/bundle:** Quét và kiểm tra lần cuối trước khi tải xuống hoặc gửi đi.

Redaction ở backend không xóa được bản sao đã xuất ra từ trước. Nếu có thể, xử lý trước khi dữ liệu rời khỏi tiến trình hoặc trust boundary. Lớp downstream là phòng thủ bổ sung cho trường hợp ứng dụng hoặc agent bỏ sót.

### Không dựa vào regex đơn giản

Secret có thể xuất hiện dưới dạng URL-encoded, Base64, JSON-escaped, viết hoa/thường khác nhau, bị chia qua nhiều dòng hoặc nằm trong thông điệp exception. Bộ lọc chỉ tìm một mẫu password= có thể bỏ sót token trong header, connection string hoặc private key.

Nên kết hợp:

- Tên trường và nguồn dữ liệu đã phân loại.
- Pattern detection cho token/credential phổ biến.
- Secret scanning có entropy hoặc fingerprint phù hợp.
- Allowlist cho trường an toàn.
- Kiểm tra thủ công với dữ liệu có mức nhạy cảm cao.
- Canary secret giả để chứng minh bộ lọc phát hiện và loại bỏ đúng.

Không tự tạo regex phức tạp rồi coi đó là kiểm soát duy nhất. Dùng thư viện hoặc công cụ được duy trì, kiểm thử với định dạng thực tế và theo dõi false negative.

Nếu scrubber hoặc redaction pipeline lỗi, không được tự động chuyển sang lưu payload nguyên bản. Cần loại bỏ hoặc cách ly bản ghi trong vùng có quyền hạn chế, phát cảnh báo và giữ metadata không nhạy cảm để điều tra; sau đó khắc phục bộ lọc trước khi bật lại luồng thu thập.

### Kiểm thử redaction

Trong môi trường test, tạo các giá trị canary giả với định dạng tương tự credential nhưng không có quyền truy cập. Đưa chúng qua log, trace, exception, diagnostic endpoint, support bundle và build pipeline. Sau đó kiểm tra:

- Giá trị canary có xuất hiện trong output thô hoặc bản lưu cuối không?
- Có bản sao nào trong stdout, stderr, CI transcript hoặc cache không?
- Bộ lọc có xử lý biến thể mã hóa/escape được yêu cầu không?
- Trường hợp redaction lỗi có làm dữ liệu nhạy cảm được lưu nguyên vẹn không?
- Ai nhận cảnh báo khi secret scanner phát hiện giá trị?

Test phải tránh in canary ra console hoặc log kiểm thử ngoài phạm vi; nếu mục tiêu là kiểm tra scanner thì lưu fixture trong môi trường cách ly và kiểm soát quyền.

## 10. Quyền truy cập, retention và chia sẻ

Ngay cả log đã loại secret vẫn có thể chứa dữ liệu nghiệp vụ hoặc thông tin nội bộ. Cần bảo vệ nơi lưu và đường chia sẻ.

### Quyền truy cập tối thiểu

- Phân quyền theo vai trò và nhu cầu công việc; không cho toàn bộ nhân viên đọc log production mặc định.
- Tách quyền xem log, tải dump, tạo support bundle và chia sẻ ra bên ngoài.
- Dùng SSO/MFA, audit truy cập và rà soát quyền định kỳ.
- Giới hạn quyền của nhà cung cấp và thời hạn support access.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Bảo vệ link tải bằng xác thực, thời hạn và giới hạn người nhận.

### Retention và xóa

Đặt retention theo mục đích vận hành, nghĩa vụ lưu trữ và phân loại dữ liệu. Không giữ debug log, dump hoặc support bundle vô thời hạn. Xác định cả bản sao trong backup, cache, export và hệ thống downstream. Khi cần xóa theo yêu cầu hoặc incident, thực hiện theo quy trình lưu trữ và pháp lý của tổ chức, không chỉ xóa file trong thư mục làm việc.

### Chia sẻ với nhà cung cấp

Trước khi gửi log hoặc bundle:

- Xác minh nhà cung cấp và kênh hỗ trợ.
- Xác định mục đích, phạm vi dữ liệu và thời gian cần thiết.
- Loại secret và dữ liệu không liên quan.
- Xác nhận thỏa thuận xử lý dữ liệu và khu vực lưu trữ nếu áp dụng.
- Mã hóa file, cấp quyền tạm thời và ghi nhận người nhận.
- Thu hồi quyền và xóa bản chia sẻ khi hết nhu cầu theo chính sách.

Không đưa credential production vào ticket chỉ để nhà cung cấp tái hiện lỗi. Nếu cần tái hiện, tạo môi trường và dữ liệu test riêng, dùng credential tạm thời với quyền tối thiểu.

## 11. Phát hiện secret đã bị lộ và ứng phó

Nếu secret xuất hiện trong log, screenshot, terminal transcript, dump hoặc package, hãy coi đó là một sự cố bảo mật tiềm tàng. Xóa bản hiển thị có thể giảm khả năng truy cập tiếp nhưng không làm secret trở nên an toàn trở lại.

### Quy trình ứng phó

1. **Ghi nhận phát hiện:** Xác định loại secret, hệ thống, thời gian, kênh và nơi lưu.
2. **Giới hạn truy cập:** Hạn chế quyền đọc log/artifact/bundle, gỡ link chia sẻ hoặc cô lập nơi lưu nếu phù hợp.
3. **Đánh giá phạm vi:** Xác định secret còn hiệu lực không, quyền gì, ai có thể truy cập bản sao và có dấu hiệu sử dụng trái phép không.
4. **Thu hồi hoặc rotate:** Revoke token, rotate password/key/certificate và cập nhật workload phụ thuộc theo quy trình.
5. **Vô hiệu hóa phiên:** Thu hồi session/refresh token hoặc credential tạm thời nếu có khả năng bị chiếm dụng.
6. **Tìm bản sao:** Kiểm tra log sink, trace backend, CI artifact, registry, cache, ticket, chat, email, backup và support portal theo phạm vi được phép.
7. **Khắc phục nguồn:** Sửa logging, diagnostic endpoint, build process hoặc scrubber đã gây lộ.
8. **Xác minh:** Kiểm tra secret cũ không còn hiệu lực, workload dùng secret mới, không phát sinh lỗi kết nối và không còn đường chia sẻ đang mở.
9. **Lưu bằng chứng và cải tiến:** Ghi timeline, phạm vi, quyết định, thông báo cần thiết và hành động phòng ngừa.

Không sao chép secret bị lộ vào báo cáo incident để chứng minh. Dùng loại secret, key ID, fingerprint hoặc vị trí phát hiện. Nếu cần giữ bằng chứng pháp chứng, lưu theo quy trình bảo toàn chứng cứ có kiểm soát và hạn chế quyền truy cập.

### Xác định phạm vi ảnh hưởng

Hãy trả lời:

- Secret thuộc môi trường nào và có quyền trên tài nguyên nào?
- Có được tái sử dụng giữa môi trường hoặc dịch vụ không?
- Giá trị có thể dùng trực tiếp hay cần thêm yếu tố xác thực?
- Log, artifact hoặc bundle được lưu ở đâu, retention bao lâu và ai có quyền đọc?
- Có bản sao trong registry mirror, CI cache, email hoặc ticket không?
- Có hoạt động bất thường sử dụng secret trong khoảng thời gian phơi nhiễm không?

Nếu không thể xác định đầy đủ người đã xem hoặc bản sao đã được tải, hãy giả định phạm vi có thể rộng hơn nơi phát hiện ban đầu và phối hợp security/incident owner.

## 12. Ví dụ: token bị lộ qua log và image build

Một pipeline build image cần tải package riêng tư. Nhóm truyền token bằng build argument rồi dùng lệnh verbose để điều tra lỗi tải package. Token xuất hiện trong build output; cùng lúc Dockerfile copy tệp .env vào image ở layer đầu rồi xóa tệp ở layer tiếp theo. Image cuối không hiển thị .env trong filesystem nhưng layer trước vẫn chứa nó.

**Điểm lộ lọt:**

- CI log giữ token do lệnh verbose in request hoặc command.
- Image history hoặc layer có thể giữ file .env.
- Build cache và artifact có thể được chia sẻ giữa runner.
- Registry giữ tag image đã push và các bản mirror.

**Ứng phó:** Hạn chế quyền truy cập pipeline log và image; revoke token, phát hành credential mới với quyền tối thiểu; xác định job, artifact, cache và registry liên quan; xóa hoặc cô lập các bản sao theo quy trình; kiểm tra hoạt động sử dụng token trong thời gian phơi nhiễm.

**Khắc phục:** Chuyển sang secret mount phù hợp hoặc workload identity; loại .env và file credential khỏi build context; bỏ verbose output chứa header; quét image cả layer và metadata; kiểm thử pipeline bằng canary secret giả. Chỉ phát hành lại image sau khi xác nhận quy trình build không còn đưa secret vào layer hoặc log.

**Bằng chứng ORR:** Lưu kết quả secret scan của image và artifact, cấu hình build đã review, kiểm thử canary, quyền truy cập registry/log, kết quả rotation và xác nhận token cũ bị vô hiệu hóa. Không lưu token cũ trong báo cáo.

## 13. Mẫu cấu hình logging và chẩn đoán an toàn

Ví dụ cấu trúc chính sách dưới đây dùng để thảo luận và điều chỉnh theo hệ thống thực tế:

~~~yaml
diagnostic_data_policy:
  logging:
    mode: "structured_allowlist"
    allowed_fields:
      - "timestamp"
      - "service"
      - "operation"
      - "request_id"
      - "status_code"
      - "duration_ms"
      - "error_code"
    excluded_fields:
      - "authorization"
      - "cookie"
      - "set-cookie"
      - "password"
      - "access_token"
      - "refresh_token"
      - "private_key"
      - "request_body"
  tracing:
    capture_headers: false
    capture_request_body: false
    allowed_attributes:
      - "http.route"
      - "http.request.method"
      - "http.response.status_code"
      - "service.name"
  diagnostics:
    expose_resolved_secrets: false
    require_authentication: true
    require_audit: true
    production_debug_default: "disabled"
  support_bundle:
    include_heap_dump_by_default: false
    require_secret_scan: true
    require_manual_review: true
    encrypt_before_export: true
  artifacts:
    scan_images_and_layers: true
    scan_archives: true
    exclude_local_secret_files_from_build_context: true
~~~

Đây là ví dụ về ý tưởng kiểm soát, không phải schema cấu hình dùng trực tiếp cho mọi nền tảng. Trường excluded_fields không thay thế allowlist; nếu schema log được phép ghi tùy ý thì trường mới vẫn có thể lọt. Reviewer cần kiểm tra hành vi thực tế của ứng dụng, agent và pipeline.

## 14. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh rằng secret không bị đưa vào kênh chẩn đoán hoặc artifact, và nếu có sự cố thì nhóm có thể thu hồi, rotation và giới hạn bản sao.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Phân loại dữ liệu | Danh mục secrets, dữ liệu nhạy cảm và owner | Nhóm biết dữ liệu nào không được ghi hoặc chia sẻ không? |
| Application log | Schema, allowlist, logger config và test output | Log có loại credential, payload và connection string không? |
| Proxy/access log | Cấu hình URL/header/query capture | Token có thể lọt qua URL hoặc access log không? |
| Trace/APM | Agent config, collector pipeline, span/baggage attributes | Auto-instrumentation có thu thập header hoặc body nhạy cảm không? |
| Metrics | Metric schema và label review | Label có chứa token, email hoặc ID duy nhất không? |
| Diagnostic UI | Endpoint inventory, RBAC, audit và response sample | Người dùng có thể xem secret đã resolved hoặc environment dump không? |
| Terminal/session | Runbook, command policy và session recording | Lệnh chẩn đoán có thể in credential vào transcript không? |
| Screenshot/sharing | Hướng dẫn hỗ trợ, kênh lưu và quyền truy cập | Ảnh có được rà soát trước khi chia sẻ không? |
| Dump/support bundle | Bundle manifest, scrubber và access policy | Bundle có thu thập heap/config thừa hoặc secret không? |
| Container/package | Secret scan layer, archive inventory, build context và history | Secret có tồn tại trong layer, cache hoặc artifact không? |
| CI/CD | Masking config, log retention, artifact permission | Masking có được kiểm thử và có giới hạn truy cập không? |
| Rotation/incident | Runbook revoke/rotate, owner và diễn tập | Có thể vô hiệu hóa secret và xác minh bản cũ không còn hiệu lực không? |
| Retention/export | Retention rule, encryption, vendor sharing process | Dữ liệu được lưu và chia sẻ trong thời hạn, phạm vi phù hợp không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao, cần chứng minh:

- Có danh mục secret và dữ liệu nhạy cảm cùng owner.
- Log dùng schema/allowlist và không ghi auth header, cookie, password hoặc private key.
- Proxy, APM, trace và metrics không tự động capture trường nhạy cảm.
- Diagnostic endpoint được giới hạn quyền và không hiển thị secret đã resolve.
- Quy trình terminal và screenshot giảm nguy cơ lộ trong transcript hoặc ticket.
- Crash dump và support bundle chỉ được tạo khi cần, được scrub, quét và bảo vệ.
- Build context, Docker layer, image, package, cache và CI artifact được kiểm tra.
- Redaction được thử bằng canary secret giả ở các kênh liên quan.
- Log, trace, bundle và artifact có quyền, retention, encryption và audit phù hợp.
- Có runbook revoke/rotate, tìm bản sao và xác minh sau khi lộ secret.

Nếu chưa có bằng chứng cho một kênh có thể thu thập secret, ghi nhận đó là khoảng trống cần xử lý. Không đánh dấu đạt chỉ vì nhóm tin rằng “log không chứa password” mà chưa kiểm tra proxy, APM, diagnostic UI và pipeline output.

## 15. Những sai lầm thường gặp

**Chỉ dựa vào CI masking.** Masking thường chỉ nhận diện giá trị đã đăng ký ở một số định dạng. Giá trị đã encode, cắt chuỗi, thêm prefix hoặc xuất hiện trong dump có thể không được che. Tránh in secret và kiểm thử masking bằng canary.

**Log toàn bộ request/response để dễ debug.** Payload có thể chứa password, token, dữ liệu cá nhân hoặc thông tin thanh toán. Dùng trường allowlist và request ID để truy vết.

**Cho rằng APM không thu thập dữ liệu nhạy cảm.** Auto-instrumentation có thể capture header, body, SQL hoặc exception. Kiểm tra agent và collector đang chạy, không chỉ cấu hình trong repository.

**Hiển thị secret trên diagnostic page nhưng yêu cầu đăng nhập.** Người có quyền xem trạng thái vận hành không nhất thiết cần biết credential. Hiển thị trạng thái, nguồn và key ID; để secret manager xử lý truy cập giá trị.

**Dùng set -x hoặc lệnh dump environment trong production.** Transcript có thể được lưu hoặc chia sẻ. Chẩn đoán theo trường cần thiết và tắt tracing trước khi dùng credential.

**Xóa secret ở layer cuối và cho rằng image sạch.** Layer cũ, history, cache và registry vẫn có thể giữ nội dung. Ngăn secret vào build context/layer ngay từ đầu và quét toàn bộ image.

**Gửi heap dump hoặc support bundle nguyên trạng.** Dump có thể chứa token và dữ liệu trong bộ nhớ. Giới hạn nội dung, scrub, scan, mã hóa và phê duyệt trước khi chia sẻ.

**Chỉ xóa log sau khi phát hiện.** Secret có thể đã được tải xuống, sao lưu hoặc chuyển tiếp. Revoke/rotate, xác định bản sao và xử lý theo quy trình incident.

**Dùng ảnh chụp đã blur nhưng giữ file gốc.** File gốc, layer chỉnh sửa hoặc metadata có thể vẫn chứa nội dung. Xuất bản đã làm phẳng, kiểm tra và quản lý bản gốc theo chính sách.

## 16. Checklist kết thúc đánh giá

Trước khi ORR xác nhận cấu hình và secrets sẵn sàng, hãy kiểm tra:

- Secret và dữ liệu nhạy cảm được phân loại, có owner và nguồn quản lý.
- Application log và access log không ghi token, cookie, password, private key hoặc URL chứa credential.
- Exception, SQL, trace, baggage, APM và metric label đã được rà soát.
- Diagnostic UI/API chỉ hiển thị thông tin cần thiết, có xác thực, phân quyền và audit.
- Terminal, shell history, command argument và session transcript không chứa secret.
- Ảnh chụp và màn hình chia sẻ được kiểm tra trước khi lưu hoặc gửi.
- Heap/core dump, thread dump và support bundle được giới hạn, scrub, quét và mã hóa.
- Build context loại file nhạy cảm; Dockerfile không lưu secret trong ARG/ENV hoặc layer.
- Image, archive, package, build cache, registry và CI artifact được quét.
- Redaction/masking được kiểm thử bằng canary secret giả trên các kênh thực tế.
- Log, trace, artifact và bundle có quyền truy cập, retention, encryption và audit phù hợp.
- Có quy trình revoke/rotate và xác định bản sao khi secret bị lộ.
- Các khoảng trống có owner, thời hạn và quyết định chấp nhận rủi ro đúng thẩm quyền.

Một hệ thống chẩn đoán tốt cung cấp đủ tín hiệu để tìm nguyên nhân mà không sao chép credential vào mọi nơi. Khi nhóm kiểm soát được log, trace, màn hình, terminal, dump, support bundle và artifact, họ vừa bảo vệ được secrets vừa duy trì khả năng điều tra và ứng phó sự cố cần thiết cho vận hành production.
