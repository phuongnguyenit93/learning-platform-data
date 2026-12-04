# Truy vết bằng correlation ID thay cho token

OAuth 2.0 và OpenID Connect (OIDC) tạo ra nhiều request đi qua browser, client, authorization server (AS), resource server (RS), gateway và dịch vụ nội bộ. Khi một giao dịch thất bại, nhóm vận hành cần nối được các sự kiện liên quan để biết request bắt đầu ở đâu, đi qua thành phần nào và lỗi xuất hiện tại bước nào. Dùng token làm khóa tìm kiếm log có vẻ tiện nhưng rất nguy hiểm: token là credential có thể cấp quyền truy cập, còn log thường được sao chép, tập trung và cấp cho nhiều nhóm vận hành.

Correlation ID là mã tham chiếu không mang quyền truy cập, dùng để liên kết các log/event của một giao dịch. Trace ID và span ID theo W3C Trace Context bổ sung khả năng quan sát quan hệ cha-con và thời gian của từng bước. Chúng giúp điều tra mà không cần ghi access token, refresh token, ID token, authorization code, client secret hoặc cookie vào log.

## 1. Vì sao không dùng token để truy vết?

Token được tạo để chứng minh quyền hoặc thông tin xác thực trong một ranh giới tin cậy. Token không phải mã giao dịch. Dùng token làm correlation key tạo ra nhiều rủi ro:

- Log có thể chứa bearer token mà người đọc log có thể dùng để gọi API.
- JWT có thể chứa claim nhạy cảm như subject, audience, scope, tenant hoặc thông tin xác thực.
- Opaque token có thể được introspection hoặc tra cứu ở hệ thống khác; lưu nguyên giá trị vẫn làm lộ credential.
- Refresh token có vòng đời dài và có thể cấp access token mới.
- Token rotation làm giá trị token thay đổi giữa các bước, khiến truy vết theo token thiếu ổn định.
- Nhiều request có thể dùng chung token; tìm theo token không xác định chính xác một giao dịch.
- Token có thể xuất hiện trong URL, header, proxy log, trace exporter, exception hoặc crash report ngoài ý muốn.

Nguyên tắc vận hành: log mã tham chiếu và metadata cần thiết; không log credential. Nếu cần liên hệ một sự kiện với chủ thể, dùng định danh nội bộ hoặc giá trị giả danh hóa theo chính sách, không dùng token làm khóa.

## 2. Phân biệt correlation ID, trace ID và các mã OAuth/OIDC

Các mã sau có mục đích khác nhau và không được dùng thay thế lẫn nhau:

| Mã | Mục đích | Có phải credential không? | Cách xử lý |
|---|---|---|---|
| Correlation ID | Liên kết log/event của một giao dịch nghiệp vụ hoặc request. | Không, nếu được tạo ngẫu nhiên và không gắn quyền. | Có thể ghi log và trả cho người dùng hỗ trợ nếu không tiết lộ nội bộ. |
| Trace ID | Định danh một distributed trace gồm nhiều span. | Không. | Propagate theo W3C Trace Context trong các ranh giới được phép. |
| Span ID | Định danh một operation trong trace. | Không. | Ghi trong trace/log để nối operation cha-con. |
| Request ID | Định danh một request tại một service hoặc gateway. | Không. | Có thể khác nhau ở từng hop; liên kết với trace/correlation ID. |
| OAuth state | Liên kết authorization response với giao dịch client đã khởi tạo, đồng thời chống CSRF/login confusion. | Có giá trị bảo mật; không phải access credential nhưng phải giữ bí mật và chống replay. | Không log giá trị thô; lưu server-side hoặc log dấu vết đã giả danh hóa. |
| OIDC nonce | Liên kết ID token với Authentication Request. | Có giá trị bảo mật trong flow; không phải access token. | Không log giá trị thô; xác minh trong ID token. |
| Authorization code | Credential dùng một lần để đổi token. | Có. | Không log, không đưa vào correlation field. |
| Access/refresh/ID token | Token cho API, cấp token mới hoặc mang claim xác thực. | Có hoặc chứa dữ liệu nhạy cảm. | Không log giá trị; chỉ log metadata đã cho phép. |
| JWT jti | Định danh một JWT/token hoặc sự kiện theo profile. | Không tự nó cấp quyền, nhưng thuộc metadata token. | Chỉ log nếu cần và policy cho phép; không thay correlation ID chung. |
| Client ID | Định danh client đã đăng ký. | Không phải secret. | Có thể log nếu không bị hạn chế bởi chính sách riêng tư. |

Correlation ID không thay thế state, nonce hoặc PKCE. State liên kết callback và chống một số tấn công giả mạo request; nonce liên kết ID token; PKCE ràng buộc authorization code với verifier. Correlation ID chỉ phục vụ quan sát và điều tra.

## 3. Tạo và quản lý correlation ID

Correlation ID nên được tạo tại ranh giới đầu tiên do hệ thống kiểm soát, thường là API gateway, BFF hoặc backend nhận request. Giá trị cần khó đoán, có độ dài giới hạn, không chứa email, username, tenant name, session ID hoặc thông tin có ý nghĩa bảo mật.

Quy tắc đề xuất:

- Nếu request không có correlation ID hợp lệ, tạo ID mới bằng bộ sinh số ngẫu nhiên an toàn hoặc UUID phù hợp.
- Nếu client gửi ID, xem đó là dữ liệu không tin cậy: kiểm tra định dạng, độ dài và ký tự; không cho phép chuỗi tùy ý chứa log injection.
- Có thể lưu inbound ID đã được kiểm tra như client-request reference, nhưng tạo internal correlation ID riêng nếu cần kiểm soát namespace và tránh va chạm.
- Gắn correlation ID vào logging context của request để các log phát sinh trong cùng operation tự động có trường đó.
- Propagate qua các service nội bộ bằng header hoặc metadata đã thống nhất.
- Không dùng correlation ID làm session ID, authorization credential, idempotency key hoặc CSRF token.
- Với request bất đồng bộ, đưa correlation ID vào message metadata để nối producer với consumer.
- Đặt giới hạn retention và quyền truy cập log theo chính sách vận hành.

Ví dụ header nội bộ:

    X-Correlation-ID: 8f3d1a2c7e6b4d90a1f5c2b8d7e4a603

Tên header có thể khác theo quy ước tổ chức. Không có một header correlation ID bắt buộc chung trong OAuth 2.0; điều quan trọng là các service thống nhất tên, định dạng và cách tin cậy giá trị.

Không phản chiếu nguyên header do người dùng gửi vào response hoặc log mà không kiểm tra. Kẻ tấn công có thể gửi chuỗi quá dài, ký tự điều khiển hoặc giá trị gây nhầm lẫn giữa nhiều request.

## 4. Trace ID và W3C Trace Context

Distributed tracing theo W3C Trace Context dùng header traceparent để truyền ngữ cảnh trace giữa các thành phần tương thích. Một trace có trace ID chung; mỗi operation có span ID riêng.

Ví dụ header:

    traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

Trong định dạng phiên bản 00:

- 00 là version.
- 4bf92f3577b34da6a3ce929d0e0e4736 là trace ID dạng 16 byte biểu diễn bằng 32 ký tự hex.
- 00f067aa0ba902b7 là parent span ID dạng 8 byte biểu diễn bằng 16 ký tự hex.
- 01 là trace flags; bit sampled có thể cho biết trace được chọn để ghi nhận.

Mỗi service nhận trace context hợp lệ sẽ tạo span mới và liên kết với span cha. Log nên ghi trace_id và span_id để người vận hành mở trace tương ứng. Nếu header không hợp lệ, service tạo trace context mới theo thư viện tracing.

tracestate có thể mang thông tin vendor-specific. Không đưa token, secret, PII hoặc dữ liệu nhạy cảm vào tracestate. Không tin trace context do bên ngoài cung cấp như bằng chứng danh tính; nó chỉ là metadata quan sát và có thể bị giả mạo để gây nhiễu hoặc liên kết trace.

## 5. Truy vết luồng OAuth/OIDC end-to-end

Một lần đăng nhập Authorization Code Flow có nhiều đoạn front-channel và back-channel:

1. Browser yêu cầu ứng dụng bắt đầu đăng nhập.
2. Client tạo state, nonce và PKCE verifier/challenge; lưu dữ liệu giao dịch ở nơi an toàn.
3. Browser được redirect đến authorization endpoint của OP/AS.
4. Người dùng xác thực và consent tại provider.
5. Provider redirect browser về callback với authorization code và state.
6. Client xác minh state, sau đó backend đổi code tại token endpoint bằng PKCE verifier.
7. Client xác minh ID token và có thể gọi UserInfo.
8. Ứng dụng tạo local session theo policy.
9. Client hoặc BFF gọi resource server bằng access token.

Correlation ID nội bộ có thể gắn với transaction record từ bước khởi tạo đến callback. Tuy nhiên browser redirect qua domain provider không đảm bảo truyền traceparent hoặc header tùy chỉnh. Không nhét correlation ID nội bộ vào state nếu không có thiết kế rõ; không dùng state thay correlation ID. Khi callback quay về, ứng dụng tìm transaction bằng state đã xác minh rồi ghi internal correlation ID của transaction vào log.

Ví dụ timeline quan sát:

| Thời điểm | Thành phần | Sự kiện | Trường truy vết |
|---|---|---|---|
| T0 | BFF | login_started | correlation_id, trace_id, client_id |
| T1 | BFF | authorization_redirect_created | correlation_id, issuer_alias, request_id |
| T2 | OP/AS | provider_authentication_completed | provider_request_id nếu provider cung cấp |
| T3 | BFF callback | authorization_callback_received | correlation_id tra từ transaction đã xác minh, callback_result |
| T4 | BFF | token_exchange_succeeded/failed | correlation_id, endpoint_name, error_code, latency_ms |
| T5 | BFF | id_token_validation_completed | correlation_id, validation_result, issuer_alias |
| T6 | RS | api_authorization_decision | correlation_id/trace_id, resource, decision, policy_id |

Provider có thể cấp request ID riêng. Ghi nó như provider_request_id để hỗ trợ trao đổi với nhà cung cấp, nhưng không thay internal correlation ID.

## 6. Truy vết mà không log token hoặc dữ liệu nhạy cảm

Structured logging giúp tìm kiếm và tổng hợp mà không phải lưu toàn bộ request/response. Một event có thể chứa:

    {
      "timestamp": "2026-12-04T10:15:30.123Z",
      "level": "INFO",
      "service": "identity-bff",
      "event": "oauth_token_exchange_completed",
      "correlation_id": "8f3d1a2c7e6b4d90a1f5c2b8d7e4a603",
      "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
      "span_id": "00f067aa0ba902b7",
      "issuer_alias": "corporate-idp",
      "client_id": "orders-web",
      "grant_type": "authorization_code",
      "endpoint": "token",
      "http_status": 200,
      "duration_ms": 142,
      "result": "success"
    }

Ví dụ chỉ gồm metadata đã được chọn. Không thêm access_token, refresh_token, id_token, authorization_code, client_secret, code_verifier, cookie hoặc Authorization header.

### Danh sách cần redaction

| Dữ liệu | Cách xử lý log |
|---|---|
| Authorization header/Bearer token | Loại bỏ hoàn toàn; không mask một phần rồi giữ lại chuỗi có thể khôi phục. |
| Access token, refresh token, ID token | Không ghi giá trị; nếu cần thống kê, ghi loại token và kết quả xử lý. |
| Authorization code, device code | Không ghi giá trị; chỉ ghi flow, endpoint, outcome và transaction reference. |
| Client secret, private key, client assertion | Không ghi; cảnh báo nếu phát hiện trong log pipeline. |
| PKCE verifier, state, nonce | Không ghi giá trị thô; dùng correlation ID độc lập. |
| Cookie/session ID/CSRF token | Không ghi giá trị; chỉ ghi cookie policy hoặc session event ID nội bộ nếu được phép. |
| Email, phone, tên, địa chỉ | Tránh ghi; nếu cần liên kết chủ thể, dùng internal account ID hoặc HMAC/pseudonymous identifier theo policy. |
| Query string callback | Loại bỏ code, state, error details nhạy cảm; log route name và outcome. |

Redaction cần diễn ra ở nguồn hoặc trước khi event rời process, không chỉ dựa vào dashboard. Proxy, APM agent, exception tracker và reverse proxy cũng cần tắt ghi header/body nhạy cảm.

## 7. Giả danh hóa subject và liên kết audit

Đôi khi vận hành cần biết nhiều sự kiện thuộc cùng một tài khoản mà không muốn lưu subject hoặc email dạng rõ. Có thể dùng internal account ID hoặc pseudonymous identifier được tạo bằng HMAC với khóa quản lý riêng.

Ví dụ khái niệm:

    pseudonymous_subject = HMAC-SHA-256(audit_key, issuer || "|" || subject)

HMAC khác hash thông thường: khóa bí mật làm giảm khả năng dò ngược bằng cách thử danh sách email/subject phổ biến. Khóa phải được bảo vệ, có version và quy trình rotation. Không dùng access token làm đầu vào; dùng cặp issuer/subject đã xác minh hoặc internal account ID.

Không phải mọi log đều cần subject pseudonym. Ưu tiên correlation ID cho từng giao dịch; chỉ thêm pseudonymous subject khi có mục đích vận hành/audit rõ ràng, giới hạn quyền truy cập và retention. Audit log cho hành động quan trọng nên ghi actor, subject, action, resource reference, decision, policy version và timestamp, nhưng không ghi credential.

Correlation ID không phải mã ẩn danh tuyệt đối: nếu liên kết được với bảng transaction hoặc account, nó vẫn có thể trở thành dữ liệu cá nhân theo ngữ cảnh. Áp dụng quyền truy cập và retention tương ứng.

## 8. Truy vết qua service, queue và provider bên ngoài

### Giữa các service nội bộ

Propagate traceparent và correlation ID qua HTTP/gRPC hoặc metadata message theo quy ước. Mỗi service tạo span riêng; không ghi đè trace ID hợp lệ nếu đang tiếp tục cùng trace. Nếu request đi qua trust boundary, có thể bắt đầu trace mới hoặc dùng span link thay vì tin trace context bên ngoài.

### Qua queue hoặc job bất đồng bộ

Producer đưa trace context và correlation ID vào message headers/metadata. Consumer khôi phục context, tạo consumer span và giữ correlation ID để nối với giao dịch ban đầu. Không đưa token vào message chỉ để truy vết. Nếu message chứa token vì nghiệp vụ thực sự cần, bảo vệ payload như credential và không copy nó vào log.

### Với OP/AS hoặc nhà cung cấp bên ngoài

Không phải provider nào cũng nhận correlation ID hoặc W3C trace context. Chỉ gửi metadata truy vết khi hợp đồng/API cho phép và không tiết lộ thông tin nội bộ. Lưu provider request ID trả về trong response/header nếu có. Khi liên hệ support, cung cấp provider request ID, thời gian, issuer/client alias và error code; không gửi token, code hoặc cookie.

### Callback qua browser

Browser navigation có thể làm đứt distributed trace. Có thể liên kết hai phía bằng transaction record server-side: correlation ID được lưu cùng bản ghi login transaction; callback xác minh state rồi lấy lại correlation ID. Không dựa vào một header tùy ý do browser gửi về để nối giao dịch.

## 9. Metrics, tracing và audit có mục đích khác nhau

| Công cụ | Trả lời câu hỏi | Trường nên dùng | Trường không nên dùng làm label |
|---|---|---|---|
| Logs | Sự kiện cụ thể đã xảy ra là gì? | correlation ID, trace ID, event, endpoint, error code, client ID. | Token, code, secret, email, raw subject. |
| Traces | Request đi qua service nào và chậm ở đâu? | trace ID, span ID, service, operation, duration, status. | Token hoặc claim nhạy cảm. |
| Metrics | Tần suất/lỗi/độ trễ thay đổi thế nào? | grant type, issuer alias, endpoint, result, status class. | Correlation ID, trace ID, user ID, token; các giá trị này tạo cardinality cao và có thể lộ dữ liệu. |
| Audit events | Ai thực hiện hành động quan trọng và quyết định nào được đưa ra? | actor/subject reference đã kiểm soát, action, resource, decision, timestamp, policy version. | Credential hoặc toàn bộ token/request body. |

Metric label phải có tập giá trị giới hạn. Không gắn correlation ID vào metric label vì mỗi request có ID mới, làm tăng cardinality và chi phí lưu trữ. Dùng log/trace để tra giao dịch cụ thể; dùng metric để theo dõi xu hướng.

Sampling trace cần giữ đủ dữ liệu cho điều tra. Có thể tăng sampling cho lỗi hoặc giao dịch rủi ro, nhưng không nên để trace chứa request body/header nhạy cảm. Audit sự kiện bảo mật quan trọng không nên phụ thuộc hoàn toàn vào sampling trace.

## 10. Quy trình điều tra một lỗi OAuth/OIDC

Khi người dùng báo đăng nhập hoặc gọi API thất bại, quy trình vận hành có thể thực hiện:

1. Nhận correlation ID từ trang lỗi/support response hoặc tạo incident reference nội bộ.
2. Tìm log theo correlation ID và khoảng thời gian; kiểm tra service, event và request ID.
3. Mở trace tương ứng bằng trace ID để xem thứ tự span, latency và service phát sinh lỗi.
4. Xác định giai đoạn: authorization redirect, callback, token endpoint, ID token validation, session creation, introspection/revocation hay resource API.
5. Đọc error code, HTTP status, issuer alias, client ID, grant type và endpoint name.
6. Nếu provider có request ID, liên kết với log phía provider qua kênh hỗ trợ đã xác minh.
7. Kiểm tra audit event cho quyết định authorization hoặc thay đổi account/session liên quan.
8. Chỉ truy cập dữ liệu subject giả danh hóa hoặc hồ sơ chi tiết khi có lý do, quyền và quy trình được phê duyệt.
9. Ghi kết luận và biện pháp khắc phục theo correlation ID/incident ID, không đính kèm token.

Ví dụ lỗi: token endpoint trả invalid_client. Log cần cho biết issuer alias, client ID, endpoint token, HTTP status, error code, thời điểm và correlation ID. Không cần ghi Authorization header hoặc secret để chẩn đoán. Nếu provider có request ID, dùng ID đó để tra phía provider.

## 11. Vận hành an toàn log và trace

- Phân quyền truy cập log, trace và audit theo vai trò; hỗ trợ truy cập khẩn cấp phải được ghi audit.
- Mã hóa dữ liệu khi truyền và lưu trữ; giới hạn retention theo mục đích.
- Tắt capture body/header nhạy cảm ở reverse proxy, APM, error tracker và analytics.
- Áp dụng allowlist field cho structured log thay vì ghi toàn bộ request object.
- Kiểm thử redaction bằng chuỗi giả lập token/code/secret trong môi trường test.
- Cảnh báo nếu log pipeline phát hiện định dạng bearer token, private key hoặc client secret.
- Giữ clock đồng bộ giữa service để timeline có thể sắp xếp; ghi timestamp UTC và dùng monotonic duration cho latency.
- Giới hạn kích thước correlation ID và từ chối ký tự điều khiển để chống log injection.
- Không cho người dùng chọn trace ID tùy ý rồi dùng nó để ghi đè context nội bộ.
- Xác định cách xử lý trace context qua trust boundary và provider bên ngoài.
- Bảo vệ audit log khỏi sửa/xóa trái phép và tách audit khỏi log debug có vòng đời ngắn.

## 12. Checklist triển khai

1. Correlation ID được tạo hoặc chuẩn hóa tại ranh giới tin cậy đầu tiên.
2. Correlation ID không chứa PII, token, session ID hoặc dữ liệu có quyền truy cập.
3. Các service nội bộ propagate correlation ID và trace context theo quy ước thống nhất.
4. Trace ID/span ID được phân biệt với request ID và correlation ID.
5. OAuth state, OIDC nonce, authorization code, access token và refresh token không được dùng làm correlation key.
6. Callback browser nối với giao dịch bằng transaction record server-side sau khi xác minh state.
7. Structured log chỉ chứa field allowlist; header, cookie, body và query string nhạy cảm đã được redaction.
8. Subject được bỏ khỏi log hoặc giả danh hóa bằng cơ chế có khóa khi có nhu cầu rõ ràng.
9. Metrics dùng label có cardinality giới hạn; không dùng correlation ID hoặc user/token ID.
10. Audit event ghi actor, subject reference, action, resource và decision nhưng không ghi credential.
11. Provider request ID được lưu riêng và dùng để trao đổi hỗ trợ khi provider hỗ trợ.
12. Queue/job truyền trace context qua metadata, không dùng token làm phương tiện truy vết.
13. Log/trace/audit có quyền truy cập, retention, encryption và quy trình điều tra rõ ràng.
14. Có kiểm thử xác nhận token, code, secret, verifier, cookie và PII không xuất hiện trong log/trace.

Correlation ID cho phép nối các sự kiện mà không biến log thành kho credential. Trace ID/span ID cho thấy quan hệ giữa các operation; request ID xác định từng hop; còn state, nonce và token vẫn giữ đúng chức năng giao thức và phải được bảo vệ riêng. Khi thiết kế các mã này tách biệt, đội vận hành có thể điều tra OAuth/OIDC từ browser đến provider và resource server, đồng thời giảm nguy cơ lộ token qua hệ thống quan sát.
