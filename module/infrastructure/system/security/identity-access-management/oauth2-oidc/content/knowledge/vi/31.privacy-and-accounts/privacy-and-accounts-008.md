# Không ghi token hoặc dữ liệu nhạy cảm vào telemetry

Telemetry giúp nhóm vận hành hiểu hệ thống OAuth 2.0 và OpenID Connect (OIDC) đang hoạt động ra sao: đăng nhập có thành công không, token endpoint có chậm không, API nào trả lỗi và phiên có được kết thúc đúng cách không. Tuy nhiên, nếu log, metric, trace hoặc crash report thu thập nguyên request và response, chúng có thể vô tình lưu access token, refresh token, authorization code, cookie phiên, thông tin tài khoản hoặc dữ liệu cá nhân.

Telemetry thường được sao chép qua nhiều thành phần: ứng dụng, SDK, agent, collector, nền tảng quan sát, kho lưu trữ, dashboard, hệ thống cảnh báo và bản export. Một credential bị ghi ở một điểm có thể trở thành bản sao tồn tại lâu và được nhiều người truy cập. Vì vậy, bảo vệ telemetry phải bắt đầu từ thiết kế sự kiện và instrumentation, sau đó mới bổ sung redaction, phân quyền, retention và kiểm thử ở các tầng tiếp nhận.

## 1. Vì sao telemetry OAuth/OIDC cần được bảo vệ?

OAuth/OIDC xử lý các giá trị có thể dùng để xác thực, ủy quyền hoặc liên kết hoạt động của một tài khoản. Một số giá trị là credential trực tiếp; một số khác là dữ liệu cá nhân hoặc metadata có thể tiết lộ hành vi của người dùng.

| Dữ liệu | Mục đích trong giao thức | Rủi ro khi bị ghi vào telemetry |
|---|---|---|
| Access token | Truy cập resource server | Bearer token có thể bị dùng để gọi API trong phạm vi quyền và thời hạn của nó |
| Refresh token | Lấy access token mới | Có thể duy trì quyền truy cập trong thời gian dài; rotation hoặc sender constraint có thể giảm nhưng không xóa rủi ro |
| Authorization code | Đổi lấy token tại token endpoint | Có thể bị đánh cắp và đổi nếu các ràng buộc như PKCE không bảo vệ được giao dịch |
| ID Token | Assertion xác thực của OIDC | Có thể chứa subject, issuer, audience, thời điểm và thông tin định danh |
| `code_verifier` | Chứng minh client khởi tạo giao dịch PKCE | Nếu lộ cùng authorization code, lớp bảo vệ PKCE có thể mất tác dụng |
| Client secret/private key | Xác thực client hoặc ký thông điệp | Có thể cho phép giả mạo client hoặc thực hiện thao tác thay client |
| Cookie phiên | Duy trì phiên ứng dụng | Có thể cho phép chiếm phiên nếu bị sao chép và còn hiệu lực |
| Email, số điện thoại, tên, địa chỉ | Thuộc tính tài khoản hoặc hồ sơ | Tiết lộ dữ liệu cá nhân, cho phép liên kết hoạt động hoặc gây lộ thông tin ngoài mục đích vận hành |
| Subject, tenant, device ID, IP | Định danh và ngữ cảnh hoạt động | Có thể theo dõi một người hoặc tổ chức qua nhiều sự kiện, nhất là khi kết hợp nhiều trường |

Telemetry không phải nơi lưu credential dự phòng. Nếu đội vận hành cần biết token endpoint đã cấp token thành công, họ thường chỉ cần kết quả, client ID đã được kiểm soát, correlation ID, thời gian xử lý và mã lỗi. Họ không cần giá trị token hoặc toàn bộ payload chứa claim.

## 2. Nguyên tắc thiết kế telemetry an toàn

Một hệ thống telemetry tốt phải trả lời câu hỏi vận hành mà không thu thập quá nhiều dữ liệu. Các nguyên tắc chính:

1. **Tối thiểu hóa dữ liệu:** chỉ thu thập trường cần thiết cho một mục đích vận hành đã xác định.
2. **Allowlist trước khi ghi:** định nghĩa rõ event và thuộc tính được phép; không serialize toàn bộ request, response, session hoặc object người dùng.
3. **Không thu thập credential:** token, code, verifier, cookie, secret và private key phải bị loại bỏ ở nguồn phát sinh.
4. **Giảm định danh trực tiếp:** tránh email, tên, subject ID, số điện thoại hoặc IP nếu metric vận hành không cần chúng.
5. **Giữ ngữ cảnh có kiểm soát:** dùng correlation ID ngẫu nhiên để nối các bước trong một giao dịch thay vì ghi token hoặc định danh tài khoản vào mọi span.
6. **Giới hạn vòng đời và người truy cập:** telemetry phải có retention, phân quyền, mã hóa và quy trình xóa rõ ràng.
7. **Kiểm thử liên tục:** xác minh dữ liệu thực tế sau instrumentation, collector và export; không chỉ đọc cấu hình rồi giả định redaction hoạt động.

Hãy thiết kế event schema trước khi thêm log hoặc trace. Mỗi trường cần có tên, kiểu dữ liệu, mục đích, mức độ nhạy cảm, nguồn tạo, thời hạn lưu và nhóm được phép truy cập. Trường không có mục đích rõ ràng không nên được thu thập.

## 3. Phân loại dữ liệu trước khi ghi

Có thể dùng các nhóm phân loại đơn giản để đưa ra quyết định nhất quán:

| Nhóm | Ví dụ | Quy tắc telemetry |
|---|---|---|
| Credential bí mật | Access/refresh token, authorization code, client secret, private key, session cookie, verifier | Không ghi giá trị; redact hoặc loại bỏ ở nguồn và các tầng tiếp nhận |
| Dữ liệu cá nhân trực tiếp | Email, tên, số điện thoại, địa chỉ, tên đăng nhập | Chỉ thu thập khi có mục đích được chấp thuận; ưu tiên loại bỏ hoặc pseudonymize |
| Định danh có thể liên kết | `sub`, tenant ID, device ID, session ID, IP address | Giới hạn phạm vi, quyền truy cập và thời hạn; tránh làm metric label |
| Metadata vận hành | Event name, trạng thái, mã lỗi chuẩn hóa, thời gian xử lý, phiên bản ứng dụng | Thường có thể thu thập theo schema và mục đích đã định |
| Dữ liệu công khai/cấu hình | Loại grant, tên endpoint đã chuẩn hóa, response type | Vẫn cần kiểm tra để tránh vô tình kèm query hoặc thông tin nội bộ |

Phân loại phải xét cả dữ liệu dẫn xuất. Ví dụ, một hash của email hoặc token không tự động trở thành dữ liệu vô hại. Giá trị đó có thể cho phép liên kết hoạt động, so khớp với dữ liệu khác hoặc nhận diện một tài khoản nếu nguồn đầu vào có thể đoán được.

Không đưa dữ liệu nhạy cảm vào tên event, metric label, trace baggage hoặc exception message. Những vị trí này thường được index, hiển thị rộng hoặc sao chép qua nhiều hệ thống hơn trường dữ liệu thông thường.

## 4. Thiết kế event log OAuth/OIDC theo allowlist

Log có cấu trúc giúp truy vấn và cảnh báo tốt hơn log văn bản tự do. Tuy nhiên, cấu trúc JSON không tự làm dữ liệu an toàn. Một object có trường `access_token` vẫn là credential bị lưu lại.

Ví dụ event an toàn hơn cho một lần đổi authorization code:

```json
{
  "event.name": "oauth.authorization_code.exchange",
  "client.id": "web-storefront",
  "issuer.alias": "primary-idp",
  "correlation.id": "txn-7f31a2c9",
  "outcome": "success",
  "http.response.status_code": 200,
  "duration_ms": 84,
  "pkce.method": "S256"
}
```

Ví dụ này chỉ ghi metadata cần cho vận hành. `correlation.id` là mã ngẫu nhiên của giao dịch, không phải token, subject hoặc session cookie. `issuer.alias` là tên cấu hình nội bộ đã kiểm soát, tránh phải ghi URL có thể chứa thông tin nhạy cảm hoặc tham số ngoài dự kiến.

Không tạo event bằng cách ghi toàn bộ object request rồi cố xóa một vài trường. Cách an toàn hơn là tạo object mới chỉ từ các thuộc tính được phép:

```text
event = {
    name: "oauth.authorization_code.exchange",
    client_id: configuredClientAlias,
    outcome: normalizedOutcome,
    duration_ms: elapsedMilliseconds,
    correlation_id: generatedCorrelationId
}
logger.info(event)
```

Tránh các cách ghi log như:

```text
logger.debug("request={}", entireHttpRequest)
logger.debug("headers={}", request.headers)
logger.debug("token response={}", tokenResponse)
logger.error("OAuth failure: " + exceptionWithRequestDetails)
```

Các thao tác này có thể ghi `Authorization`, `Cookie`, request body, token response hoặc URL chứa code. Khi debug, hãy log mã lỗi chuẩn hóa, correlation ID và trạng thái xử lý; không cần in credential để hiểu lỗi.

## 5. Bảo vệ logs, metrics, traces và crash reports

Mỗi loại telemetry có cách phơi lộ khác nhau. Cần áp dụng quy tắc riêng cho từng loại.

### Logs

Logs thường chứa nội dung tự do, stack trace, URL và header. Hãy:

- Không log header `Authorization`, `Proxy-Authorization`, `Cookie` hoặc `Set-Cookie`.
- Không log request/response body của token endpoint, introspection endpoint, revocation endpoint hoặc userinfo endpoint.
- Không log authorization code, access token, refresh token, ID Token, `code_verifier`, client secret hay private key.
- Không log nguyên callback URL; chỉ ghi route template và kết quả xử lý.
- Chuẩn hóa exception message để loại query, body và header nhạy cảm.
- Tránh đưa dữ liệu người dùng vào message tự do hoặc stack trace context.

### Metrics

Metrics thường được giữ lâu và gắn nhãn để nhóm theo chiều dữ liệu. Không dùng email, `sub`, session ID, token ID, device ID hoặc IP làm label. Những giá trị có nhiều khả năng khác nhau tạo cardinality lớn, làm tăng chi phí lưu trữ và có thể biến metrics thành công cụ theo dõi cá nhân.

Nên dùng nhãn có tập giá trị giới hạn như `grant_type`, `client_class`, `endpoint`, `outcome`, `error_category` hoặc `region` theo danh mục đã kiểm soát. Không đặt URL đầy đủ hoặc query string làm label; dùng route template như `/oauth/token` thay vì URL có tham số.

### Distributed traces

Trace có thể ghi span attribute, event, baggage và header đã capture. Baggage có thể được truyền qua nhiều dịch vụ nên đặc biệt cần thận trọng. Không đưa token, subject, email, session ID hoặc dữ liệu nhạy cảm vào baggage. Chỉ truyền correlation ID ngẫu nhiên và metadata vận hành cần thiết.

Kiểm tra cấu hình instrumentation tự động. Một số HTTP instrumentation có thể ghi URL đầy đủ, query parameter, header hoặc exception. Chỉ capture header theo allowlist; tắt capture body và header nhạy cảm. Dùng route template thay cho URL đầy đủ nếu query có thể chứa code hoặc dữ liệu cá nhân.

### Crash reports và diagnostic bundles

Crash report có thể chứa memory snapshot, breadcrumb, URL hiện tại, console output, request context hoặc dữ liệu storage. Không đính kèm toàn bộ application state hoặc HTTP request theo mặc định. Trước khi gửi crash report, hãy lọc trường nhạy cảm và cung cấp lựa chọn phù hợp cho người dùng theo chính sách riêng tư của sản phẩm.

## 6. OpenTelemetry và các điểm cần kiểm soát

OpenTelemetry cung cấp API, SDK, instrumentation và collector để tạo, xử lý và xuất logs, metrics, traces. Nó không tự biết mọi trường dữ liệu nào nhạy cảm với ứng dụng OAuth/OIDC. Nhóm triển khai phải chủ động cấu hình instrumentation và pipeline.

Các điểm cần kiểm tra:

- **Instrumentation tại ứng dụng:** không tạo span attribute từ toàn bộ request object; không gắn token hoặc claim cá nhân vào span.
- **HTTP instrumentation:** kiểm soát capture URL, query, request/response header và body; dùng header allowlist.
- **Baggage:** chỉ truyền giá trị vận hành cần thiết; không đưa credential hoặc định danh cá nhân vào baggage.
- **Processor:** áp dụng filter/redaction trước exporter, nhưng vẫn ngăn dữ liệu nhạy cảm ngay từ nguồn.
- **Collector:** dùng processor và routing để lọc thuộc tính, hạn chế export sang đích không được phép; bảo vệ cấu hình và endpoint collector.
- **Exporter/backend:** kiểm soát đích nhận, encryption in transit/at rest, access policy, retention và bản export.
- **Debug mode:** tránh bật chế độ dump toàn bộ payload trong production; nếu cần điều tra, dùng dữ liệu giả hoặc môi trường được kiểm soát.

Ví dụ cấu hình khái niệm cho quy tắc thu thập:

```yaml
telemetry_policy:
  allowed_http_headers:
    - content-type
    - user-agent
  denied_fields:
    - authorization
    - cookie
    - set-cookie
    - access_token
    - refresh_token
    - id_token
    - code
    - code_verifier
    - client_secret
  capture_request_body: false
  capture_response_body: false
  url_attribute: route_template
```

Đây là ví dụ policy ở mức khái niệm, không phải cấu hình OpenTelemetry chuẩn có thể sao chép nguyên trạng vào mọi collector. Tên processor và cú pháp phụ thuộc SDK, collector và phiên bản đang sử dụng. Điều cần giữ là nguyên tắc allowlist header, tắt body capture, tránh URL đầy đủ và loại credential trước khi export.

Redaction ở collector là lớp phòng thủ bổ sung. Nếu SDK đã ghi token vào debug log trước khi gửi trace, hoặc exporter gửi bản sao đến một đích khác, collector không thể xóa các bản sao đó. Hãy ngăn capture ở nguồn và kiểm tra tất cả tuyến export.

## 7. Tránh dữ liệu nhạy cảm trong metric labels và trace context

Một lỗi thường gặp là dùng định danh tài khoản hoặc token làm nhãn để tìm lỗi theo người dùng. Cách này vừa tăng cardinality vừa tạo hồ sơ hoạt động có thể liên kết.

Thay vì:

```text
oauth_token_exchange_total{
  user_email="person@example.com",
  subject="user-82731",
  session_id="sess-9ab...",
  access_token="eyJ..."
}
```

Hãy dùng nhãn giới hạn:

```text
oauth_token_exchange_total{
  client_class="web",
  grant_type="authorization_code",
  outcome="success",
  error_category="none"
}
```

Nếu cần điều tra một giao dịch cụ thể, dùng correlation ID ngẫu nhiên trong log hoặc trace có phân quyền, không dùng nó làm metric label có cardinality cao. Correlation ID cũng cần được tạo mới theo giao dịch, giới hạn thời gian lưu và tránh mang thông tin tài khoản trong giá trị.

Trace context có thể vượt qua ranh giới dịch vụ. Nếu đưa subject hoặc tenant vào baggage, các dịch vụ downstream có thể tự động ghi nó vào span hoặc log. Hãy xác định schema context truyền giữa dịch vụ và chỉ cho phép trường cần thiết.

## 8. Redaction và data minimization ở nhiều tầng

Một hệ thống an toàn không dựa vào một regex duy nhất để che token. Credential có thể được encode, đổi tên, lồng trong JSON hoặc xuất hiện trong exception. Redaction nên thực hiện theo cấu trúc dữ liệu và schema đã biết.

Thứ tự ưu tiên:

1. **Không thu thập:** thiết kế event không có trường credential; tắt body/header capture không cần thiết.
2. **Allowlist:** chỉ ghi các trường đã duyệt; tránh dump toàn bộ request, response hoặc object.
3. **Redact tại nguồn:** lọc dữ liệu trước khi logger, tracer hoặc crash reporter nhận được.
4. **Redact ở collector:** áp dụng lớp bảo vệ bổ sung trước khi dữ liệu rời khỏi môi trường tin cậy.
5. **Kiểm soát backend:** hạn chế quyền, retention, export và truy cập bản raw.
6. **Kiểm thử:** scan dữ liệu thực tế để phát hiện trường bị lọt qua schema hoặc instrumentation.

Không nên thay token bằng giá trị hash cố định rồi coi như đã an toàn. Hash token có thể cho phép liên kết cùng một credential qua nhiều sự kiện; nếu token hoặc đầu vào có thể đoán, hash không khóa có thể bị dò. Khi cần tương quan, ưu tiên correlation ID ngẫu nhiên riêng cho giao dịch. Nếu có yêu cầu pseudonymous identifier, phải có đánh giá riêng về khóa, phạm vi liên kết, thời hạn và quyền truy cập.

## 9. Quyền truy cập, retention và quyền riêng tư tài khoản

Telemetry có thể chứa dữ liệu cá nhân ngay cả khi không chứa token. Ví dụ, `sub`, email, tenant ID, IP, thiết bị và thời điểm đăng nhập khi kết hợp có thể mô tả hành vi tài khoản. Cần quản lý telemetry theo mục đích và vòng đời dữ liệu.

- **Mục đích:** xác định dữ liệu phục vụ bảo mật, độ tin cậy, thanh toán hay hỗ trợ; không dùng dữ liệu thu cho vận hành sang mục đích khác nếu chưa được đánh giá và cho phép.
- **Tối thiểu hóa:** thu thập mức chi tiết cần thiết; tránh lưu toàn bộ hồ sơ người dùng trong event xác thực.
- **Phân quyền:** giới hạn ai có thể xem raw logs, traces, crash reports và export; dùng quyền theo vai trò và quy trình cấp quyền tạm thời.
- **Mã hóa:** bảo vệ dữ liệu khi truyền và khi lưu; quản lý khóa và secret cho nền tảng quan sát.
- **Retention:** đặt thời hạn theo mục đích, rủi ro và yêu cầu pháp lý; tự động xóa hoặc aggregate dữ liệu khi hết thời hạn.
- **Audit:** ghi nhận ai truy cập, tải hoặc thay đổi dữ liệu telemetry nhạy cảm.
- **Vị trí và nhà cung cấp:** biết telemetry được gửi đến đâu, nhà cung cấp phụ xử lý những gì và dữ liệu có được chuyển qua khu vực pháp lý khác không.
- **Yêu cầu tài khoản:** xác định cách xử lý yêu cầu truy cập, sửa hoặc xóa dữ liệu cá nhân trong hệ thống telemetry theo chính sách áp dụng.

Không phải mọi log bảo mật đều có thể xóa ngay theo yêu cầu tài khoản; có thể tồn tại nghĩa vụ lưu giữ hợp pháp hoặc yêu cầu điều tra. Quy trình phải xác định cơ sở, phạm vi, thời hạn và quyền truy cập, đồng thời tránh giữ dữ liệu vô thời hạn chỉ vì hệ thống có thể lưu.

## 10. Xử lý lỗi mà không làm lộ dữ liệu

Lỗi OAuth/OIDC thường chứa ngữ cảnh hữu ích cho debug, nhưng không nên đưa nguyên response body hoặc request vào exception. Hãy chuẩn hóa lỗi thành nhóm có ý nghĩa vận hành:

| Tình huống | Thông tin có thể ghi | Không ghi |
|---|---|---|
| Token endpoint trả `invalid_grant` | Client alias, grant type, outcome, error category, correlation ID | Authorization code, refresh token, verifier, token response đầy đủ |
| Introspection timeout | Endpoint alias, timeout, retry count, duration | Token được introspect, Authorization header |
| ID Token validation thất bại | Validation category như `issuer_mismatch` hoặc `signature_invalid` | Toàn bộ ID Token hoặc claim cá nhân |
| Refresh rotation phát hiện reuse | Client alias, family event ID, thời điểm, kết quả xử lý | Refresh token cũ/mới, raw session cookie |
| Logout thất bại | Logout event ID, loại lỗi, trạng thái phiên tổng quát | Logout token, session cookie, dữ liệu hồ sơ |

Nếu cần debug sâu, hãy tái hiện bằng client thử nghiệm, tài khoản giả và token không có quyền thật. Chỉ bật log chi tiết trong môi trường kiểm soát, có thời hạn, phân quyền và quy trình xóa dữ liệu sau điều tra. Không bật dump credential trong production như một biện pháp debug thông thường.

## 11. Phát hiện và ứng phó khi telemetry đã ghi lộ credential

Khi token, code, cookie hoặc secret xuất hiện trong log/trace/crash report, cần coi đó là sự cố dữ liệu nhạy cảm. Xóa dòng log không đảm bảo mọi bản sao đã biến mất vì dữ liệu có thể đã được index, replicate, export hoặc sao lưu.

Quy trình ứng phó:

1. **Xác định phạm vi:** loại credential, hệ thống ghi, thời gian phơi lộ, số bản sao và nhóm có quyền truy cập.
2. **Hạn chế truy cập:** tạm giới hạn dashboard, export, query và quyền đọc dữ liệu liên quan.
3. **Vô hiệu hóa credential:** revoke refresh token/grant, kết thúc phiên hoặc thu hồi access token nếu khả thi; rotate client secret/private key nếu bị lộ.
4. **Điều tra sử dụng:** tìm hoạt động bất thường bằng correlation ID, client, audience, thời gian và hành vi API; không copy token vào truy vấn hoặc ticket.
5. **Làm sạch bản sao:** redact/xóa theo quy trình ở log index, trace backend, crash service, export và backup khi chính sách cho phép.
6. **Đánh giá tác động dữ liệu cá nhân:** xác định loại dữ liệu, chủ thể bị ảnh hưởng, nhà cung cấp nhận dữ liệu và nghĩa vụ thông báo theo quy định áp dụng.
7. **Sửa nguồn phát sinh:** cập nhật schema, instrumentation, collector và test để dữ liệu không tiếp tục bị ghi.
8. **Xác minh khắc phục:** dùng canary credential giả để kiểm tra mọi pipeline sau thay đổi.

Không chỉ xóa bản ghi rồi đóng sự cố. Cần xác định vì sao dữ liệu đi qua instrumentation, tầng nào đã capture và vì sao kiểm soát hiện tại không phát hiện được.

## 12. Kiểm thử telemetry bằng canary data

Kiểm thử redaction nên dùng giá trị giả dễ nhận diện, không dùng token thật. Ví dụ, tạo các marker riêng cho từng loại dữ liệu:

```text
CANARY_ACCESS_TOKEN_DO_NOT_USE
CANARY_REFRESH_TOKEN_DO_NOT_USE
CANARY_AUTHORIZATION_CODE_DO_NOT_USE
CANARY_CLIENT_SECRET_DO_NOT_USE
CANARY_SESSION_COOKIE_DO_NOT_USE
```

Chạy các luồng đăng nhập, đổi code, refresh, introspection, revocation, userinfo, logout và các nhánh lỗi. Sau đó kiểm tra marker trong:

- application logs và web server logs;
- reverse proxy, gateway, CDN và WAF logs;
- traces, span attributes, baggage và exporter debug output;
- metrics labels và exemplar metadata nếu được sử dụng;
- crash reports, analytics, console logs và diagnostic bundles;
- collector queues, backend indexes, exports và các bản sao theo chính sách kiểm thử.

Kiểm thử cả dữ liệu URL đã encode, JSON lồng nhau, exception, header viết hoa/thường khác nhau và response lỗi. Chỉ kiểm tra một chuỗi literal ở một log file là chưa đủ để chứng minh pipeline không làm lộ dữ liệu.

## 13. Checklist triển khai

Trước khi bật hoặc thay đổi telemetry cho hệ thống OAuth/OIDC, nhóm phát triển và vận hành nên xác nhận:

- [ ] Có schema event và mục đích rõ cho từng trường telemetry.
- [ ] Event được tạo từ allowlist, không serialize toàn bộ request, response, user hoặc session object.
- [ ] Access token, refresh token, authorization code, ID Token, verifier, cookie, client secret và private key không được thu thập.
- [ ] Header `Authorization`, `Cookie`, `Set-Cookie` và request/response body nhạy cảm bị loại khỏi instrumentation.
- [ ] URL dùng route template; query string và fragment không bị capture vào log hoặc trace.
- [ ] Metrics labels chỉ dùng tập giá trị giới hạn, không chứa email, subject, session ID, token ID hoặc IP không cần thiết.
- [ ] Trace baggage không mang credential hoặc định danh cá nhân; correlation ID là giá trị ngẫu nhiên theo giao dịch.
- [ ] Crash report và diagnostic bundle không đính kèm memory/storage/request context nhạy cảm theo mặc định.
- [ ] Redaction được áp dụng ở nguồn và collector; exporter/backend chỉ gửi đến đích được phê duyệt.
- [ ] Log/trace backend có phân quyền, mã hóa, retention, audit và quy trình xóa/export rõ ràng.
- [ ] Lỗi OAuth/OIDC được chuẩn hóa thành category và correlation ID, không kèm token hoặc raw response.
- [ ] Có kiểm thử canary cho mọi pipeline và kiểm tra sau mỗi lần nâng cấp SDK/instrumentation.
- [ ] Có runbook ứng phó khi credential hoặc dữ liệu cá nhân bị ghi lộ.

Telemetry hữu ích khi giúp đội ngũ hiểu trạng thái hệ thống mà không tạo thêm kho credential hoặc hồ sơ cá nhân không cần thiết. Thiết kế allowlist, ngăn capture ở nguồn, kiểm soát logs/metrics/traces, giới hạn quyền và retention, rồi kiểm thử bằng canary data sẽ giúp vận hành OAuth/OIDC có quan sát mà vẫn bảo vệ token và tài khoản.
