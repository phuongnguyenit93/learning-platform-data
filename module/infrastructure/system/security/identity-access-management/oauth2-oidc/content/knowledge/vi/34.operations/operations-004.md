# Timeout, retry và tránh gửi lại thao tác không phù hợp

OAuth 2.0 và OpenID Connect gồm nhiều request đi qua các thành phần độc lập: trình duyệt, client, authorization server (AS), OpenID Provider (OP), resource server, proxy và kho phiên. Một request có thể timeout dù server đã xử lý xong; response có thể bị mất sau khi token đã được cấp hoặc thao tác đã được thực hiện. Nếu client gửi lại request một cách máy móc, nó có thể tạo token trùng, kích hoạt phát hiện refresh token reuse, lặp thao tác nghiệp vụ hoặc gây tải dây chuyền.

**Timeout chỉ cho biết client chưa nhận được kết quả trong thời hạn chờ; nó không chứng minh server chưa thực hiện thao tác.** Trước khi retry, cần hiểu request đang làm gì, kết quả có thể được xác định lại ra sao và endpoint có hỗ trợ xử lý lặp an toàn hay không. Chính sách retry phải dựa trên ngữ nghĩa giao thức và tác động nghiệp vụ, không chỉ dựa trên HTTP method hoặc mã lỗi.

## 1. Timeout và kết quả không xác định

Một request từ client đến server có thể đi qua nhiều giai đoạn:

1. Client phân giải DNS và thiết lập kết nối.
2. Client thực hiện TCP/TLS handshake.
3. Client gửi request.
4. Server xác thực client, kiểm tra token và thực thi xử lý.
5. Server commit thay đổi hoặc phát hành token.
6. Server gửi response.
7. Client nhận và xử lý response.

Timeout có thể xảy ra ở bất kỳ giai đoạn nào. Nếu kết nối thất bại trước khi gửi request, server có thể chưa nhận được gì. Nếu response bị mất sau khi server commit, client không biết thao tác đã thành công. Hai tình huống này có cùng biểu hiện ở phía ứng dụng là không nhận được response, nhưng cách xử lý khác nhau.

Ví dụ, client gửi refresh token đến token endpoint. Authorization server xoay vòng refresh token cũ, cấp token mới rồi gửi response. Kết nối bị ngắt trước khi client nhận được response. Client chỉ còn refresh token cũ; server đã có thể đánh dấu token đó không còn hoạt động. Gửi lại token cũ có thể bị xem là reuse và kích hoạt thu hồi token family.

Do đó, cần phân biệt:

- **Thất bại chắc chắn trước khi request được gửi:** có thể thử lại nếu kết nối được khôi phục và deadline còn đủ.
- **Thất bại khi đang gửi hoặc chờ response:** trạng thái xử lý có thể không xác định; cần xem ngữ nghĩa endpoint.
- **Response lỗi rõ ràng từ server:** xử lý theo mã lỗi và nội dung giao thức; không tự động retry mọi lỗi.
- **Response thành công đã nhận:** ghi nhận kết quả và không gửi lại thao tác chỉ vì một bước xử lý phía client sau đó bị lỗi.

## 2. Thiết kế timeout theo từng giai đoạn

Không nên dùng một timeout vô hạn hoặc một giá trị lớn giống nhau cho mọi endpoint. Một request cần có các giới hạn phù hợp:

| Loại timeout | Giới hạn điều gì | Khi hết hạn |
|---|---|---|
| DNS/connect timeout | Thời gian tìm địa chỉ và thiết lập kết nối | Chưa chắc request đã đến server |
| TLS handshake timeout | Thời gian thiết lập kênh bảo mật | Không tiếp tục gửi credential khi handshake chưa thành công |
| Response/header timeout | Thời gian chờ server bắt đầu trả response | Server có thể vẫn đang xử lý |
| Read timeout | Thời gian chờ dữ liệu response tiếp theo | Response có thể đã được tạo một phần |
| Total request deadline | Tổng thời gian cho toàn bộ thao tác, gồm retry nếu có | Dừng retry khi hết ngân sách thời gian |

Timeout cần phù hợp với đặc tính endpoint, độ trễ mạng, SLA của provider và thời gian xử lý dự kiến. Token endpoint thường cần thời hạn ngắn và ổn định; một thao tác quản trị có thể có ngân sách khác với request đọc dữ liệu thông thường.

### 2.1. Timeout phải nằm trong deadline tổng

Giả sử ứng dụng có deadline 5 giây cho một thao tác. Nếu mỗi lần gọi endpoint chờ 5 giây và sau đó retry thêm ba lần, tổng thời gian có thể vượt xa thời gian mà caller chấp nhận.

Nên phân bổ ngân sách:

- Thời gian kết nối và TLS.
- Thời gian xử lý một lần gọi.
- Khoảng backoff trước lần tiếp theo.
- Phần thời gian dự phòng để trả kết quả hoặc lỗi cho caller.

Không bắt đầu retry nếu thời gian còn lại không đủ cho một lần gọi hợp lý. Khi deadline hết, trả lỗi trạng thái rõ ràng để tầng trên quyết định có thể khôi phục bằng cách nào.

### 2.2. Không đặt timeout quá ngắn

Timeout quá ngắn làm tăng request bị hủy dù server có thể xử lý bình thường. Khi nhiều client cùng retry, tải tăng thêm và làm tình trạng quá tải nặng hơn. Timeout nên được hiệu chỉnh từ số liệu p95/p99, không chỉ dựa trên độ trễ trung bình.

Với provider bên ngoài, cần theo dõi độ trễ riêng theo endpoint và khu vực mạng. Không nên tăng timeout vô hạn để che một sự cố kéo dài; cần circuit breaker, cảnh báo và quy trình xử lý sự cố.

## 3. Quyết định retry dựa trên ngữ nghĩa thao tác

Trước khi retry, hãy trả lời bốn câu hỏi:

1. Server có thể đã nhận request chưa?
2. Nếu server đã thực hiện, gửi lại có tạo thêm tác động không?
3. Có khóa idempotency hoặc cơ chế nhận diện request trùng được endpoint hỗ trợ không?
4. Nếu không biết kết quả, có thể truy vấn trạng thái hoặc yêu cầu người dùng xác thực lại thay vì gửi lại không?

Có thể phân loại thao tác như sau:

| Loại thao tác | Ví dụ | Cách xử lý khi kết quả không xác định |
|---|---|---|
| Đọc trạng thái | Introspection, đọc UserInfo | Có thể retry có giới hạn; kiểm soát tải và cache |
| Phát hành credential | Authorization code exchange, refresh, token exchange | Không retry mù; xét one-time use, rotation và khả năng recovery |
| Thu hồi credential | Revocation endpoint | Có thể retry theo ngữ nghĩa RFC 7009 và giới hạn tải |
| Kết thúc phiên | Logout notification, session termination | Thiết kế idempotent và chống xử lý trùng |
| Thao tác nghiệp vụ | Tạo đơn hàng, thanh toán, gửi lệnh | Chỉ retry an toàn khi có idempotency key hoặc cơ chế đối soát |
| Polling theo giao thức | Device Authorization Grant | Tuân thủ interval và slow_down; không poll nhanh hơn |

HTTP method có thể gợi ý ngữ nghĩa nhưng không đủ để quyết định. Một endpoint dùng POST vẫn có thể là thao tác đọc như introspection; ngược lại, một request POST tạo giao dịch không thể được gửi lại tùy tiện. Cần xét hợp đồng của endpoint và tác động thực tế.

## 4. Chính sách retry có giới hạn

Retry phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn. Các tín hiệu có thể xem xét gồm:

- Lỗi kết nối tạm thời hoặc connection reset.
- HTTP 408 Request Timeout.
- HTTP 429 Too Many Requests.
- HTTP 502, 503 hoặc 504 khi endpoint có thể phục hồi.
- Một số lỗi 500 được xác định là tạm thời theo hợp đồng provider.

Không tự động retry:

- HTTP 400 với lỗi như invalid_request, invalid_grant hoặc invalid_scope.
- HTTP 401 do invalid_client hoặc credential không hợp lệ.
- HTTP 403 do thiếu quyền hoặc policy từ chối.
- Lỗi chữ ký, issuer, audience hoặc cấu hình TLS.
- Lỗi validation không thể thay đổi bằng cách chờ.

Mã 5xx không tự động chứng minh request chưa được thực hiện. Server có thể commit trước khi lỗi xảy ra ở bước trả response. Ngay cả khi status code là 503, cần xét ngữ nghĩa endpoint trước khi gửi lại thao tác phát hành token hoặc giao dịch.

### 4.1. Exponential backoff và jitter

Nếu endpoint cho phép retry, dùng khoảng chờ tăng dần và thêm jitter để nhiều client không đồng loạt gửi lại:

delay = random(0, min(cap, base × 2^attempt))

Ví dụ cấu hình minh họa với base 500 ms và cap 8 giây:

| Lần thử lại | Khoảng chờ tối đa trước jitter |
|---|---:|
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 trở đi | 8 giây |

Đây là ví dụ, không phải lịch retry bắt buộc. Cần giới hạn số lần thử, tổng thời gian và số request đồng thời. Nếu server trả Retry-After, client nên tuân theo thời điểm được chỉ định, đồng thời không vượt deadline của thao tác.

### 4.2. Tránh retry storm

Khi authorization server gặp sự cố, hàng nghìn client có thể cùng retry. Để giảm tải:

- Dùng circuit breaker để tạm ngừng gọi endpoint khi tỷ lệ lỗi vượt ngưỡng.
- Dùng bulkhead và giới hạn concurrency để một endpoint lỗi không chiếm hết tài nguyên.
- Coalesce các request làm mới cùng một phiên hoặc cùng credential.
- Dùng cache hợp lệ cho dữ liệu đọc khi chính sách cho phép.
- Thêm jitter vào thời gian retry và thời điểm refresh token.
- Tôn trọng rate limit và Retry-After.
- Có giới hạn retry tổng thể ở một tầng, tránh mỗi tầng tự retry nhiều lần.

Nếu HTTP client, SDK, service mesh và application đều retry độc lập, một request logic có thể tạo ra nhiều request thực tế. Cần thống nhất tầng chịu trách nhiệm retry và theo dõi số lần thử đầu cuối.

## 5. Authorization Code: không gửi lại code một cách mù quáng

Authorization code là credential ngắn hạn, gắn với client và redirect URI, thường được bảo vệ thêm bằng PKCE. Code thường chỉ được sử dụng một lần tại token endpoint.

Nếu client gửi code và token endpoint đã xử lý nhưng response bị mất, code có thể đã bị tiêu thụ. Gửi lại code thường dẫn đến invalid_grant hoặc bị từ chối vì code đã dùng. Client không nên gửi code sang token endpoint khác để thử, vì việc đó có thể làm lộ credential và vi phạm ranh giới issuer.

Cách xử lý:

1. Kiểm tra log an toàn và correlation ID để xác định request có đến token endpoint hay không, nếu có telemetry đáng tin cậy.
2. Nếu provider có cơ chế recovery hoặc idempotency được tài liệu hóa, tuân theo đúng cơ chế đó.
3. Nếu không thể xác định kết quả và code đã có thể được tiêu thụ, khởi tạo authorization flow mới với state, PKCE verifier và nonce mới.
4. Không tái sử dụng state hoặc code đã dùng.
5. Không tự động thử endpoint của issuer khác.

Khi callback nhận code nhưng client chưa gửi token request, có thể tiếp tục giao dịch nếu state và transaction còn hợp lệ. Khi token request đã được gửi và kết quả không rõ, phải coi code có thể đã bị tiêu thụ.

## 6. Refresh token: xử lý đặc biệt khi có rotation

Refresh token có thể được xoay vòng. Khi client gửi refresh token cũ, authorization server có thể vô hiệu hóa nó và trả refresh token mới. Nếu response bị mất, client không có token mới để tiếp tục.

Một lần retry bằng token cũ có thể bị server nhận diện là reuse. Với chính sách phát hiện reuse, server có thể thu hồi token family hoặc yêu cầu xác thực lại. Đây là hành vi bảo vệ, không phải lỗi nên khắc phục bằng cách tắt kiểm tra reuse.

Quy trình cần có:

- Chỉ một refresh operation đồng thời cho mỗi phiên hoặc token family.
- Lưu token mới một cách nguyên tử trước khi cho các request khác sử dụng.
- Không cho nhiều thread cùng dùng một refresh token.
- Nếu response bị mất, không tự động lặp lại token cũ trừ khi provider có cơ chế retry/recovery được hỗ trợ.
- Nếu không có cách khôi phục an toàn, yêu cầu authorization lại hoặc đăng nhập lại.
- Ghi nhận trạng thái refresh không xác định để tránh vòng lặp retry.

### 6.1. Coalescing refresh request

Khi nhiều request cùng phát hiện access token sắp hết hạn, chúng không nên đồng thời gửi cùng refresh token. Client có thể tạo một thao tác refresh dùng chung:

1. Request đầu tiên nhận khóa refresh cho phiên.
2. Các request khác chờ kết quả của thao tác đó.
3. Client thực hiện một lần refresh.
4. Token mới được lưu nguyên tử.
5. Các request đang chờ dùng token mới.
6. Khóa được giải phóng.

Nếu refresh thất bại với lỗi xác định như invalid_grant, client kết thúc trạng thái refresh và thực hiện recovery theo chính sách. Không để mỗi request chờ tự gửi lại token cũ.

### 6.2. Không dùng retry để che lỗi đồng bộ token

Token storage cần cập nhật access token và refresh token như một đơn vị nhất quán. Nếu access token mới được lưu nhưng refresh token mới không được lưu, lần refresh kế tiếp có thể dùng token cũ đã bị vô hiệu hóa. Nếu ứng dụng lưu hai giá trị ở hai kho riêng, cần transaction hoặc quy trình ghi có thể khôi phục.

Với mobile, cần bảo vệ token storage khỏi backup hoặc đồng bộ không phù hợp. Với backend, cần kiểm soát nhiều instance cùng refresh một session. Một distributed lock có lease và fencing token có thể hữu ích, nhưng vẫn cần xử lý trường hợp lock hết hạn trong khi request cũ chưa kết thúc.

## 7. Các endpoint OAuth/OIDC và hành vi retry

### 7.1. Introspection

Introspection hỏi trạng thái token. Nó không nên thay đổi trạng thái token, nên request có thể được thử lại có giới hạn khi gặp lỗi mạng hoặc lỗi tạm thời. Tuy nhiên, mỗi lần retry vẫn tiêu thụ tài nguyên authorization server.

Cần:

- Timeout ngắn và giới hạn concurrency.
- Cache kết quả theo TTL phù hợp với mục tiêu thu hồi.
- Không cache active lâu hơn thời hạn token.
- Coalesce nhiều request introspection cùng token.
- Tôn trọng rate limit và Retry-After.
- Khi không thể xác minh trạng thái, áp dụng fail-open/fail-closed đã định nghĩa; không tự coi timeout là active.

### 7.2. Revocation

RFC 7009 quy định authorization server trả HTTP 200 khi token được thu hồi hoặc token vốn đã không còn hợp lệ. Vì vậy, gửi lại cùng yêu cầu thu hồi thường có thể đạt cùng trạng thái cuối mà không tạo quyền mới.

Khi response bị mất:

- Có thể retry có giới hạn đến đúng revocation endpoint.
- Giữ nguyên token và client authentication theo cấu hình trong thời gian retry cần thiết, nhưng bảo vệ chúng khỏi log và queue không an toàn.
- Nếu server trả 503 hoặc lỗi tạm thời, giả định token có thể vẫn còn hiệu lực.
- Không báo thu hồi chắc chắn chỉ vì client đã gửi request.
- Sau khi nhận HTTP 200, đánh dấu thao tác đã xử lý theo ngữ nghĩa endpoint.

Việc token bị thu hồi tại authorization server không đảm bảo mọi API ngừng chấp nhận JWT ngay lập tức. Resource server có thể cần introspection, denylist hoặc cơ chế cập nhật trạng thái khác.

### 7.3. Token exchange và client credentials

Token exchange và client credentials có thể phát hành credential mới mỗi lần gọi. Nếu response bị mất, retry có thể tạo thêm token hoặc audit event. Không mặc định các request này có idempotency semantics.

Dùng cache và coalescing để tránh nhiều request giống nhau. Nếu provider hỗ trợ idempotency key hoặc cơ chế request correlation có ngữ nghĩa chống lặp, chỉ dùng theo tài liệu của provider. Nếu không, quyết định retry dựa trên mức độ chấp nhận token trùng, tải và khả năng thu hồi token không còn dùng.

### 7.4. UserInfo và resource API

UserInfo thường là request đọc, có thể retry có giới hạn khi gặp lỗi tạm thời. Cần gửi access token đúng audience và không log token. Nếu nhận 401 với invalid_token, client có thể thực hiện một lần refresh theo chính sách rồi thử lại request đọc. Nếu nhận 403 hoặc insufficient_scope, refresh token thường không giải quyết được quyền thiếu; cần xử lý authorization hoặc yêu cầu quyền phù hợp.

Với resource API, phải xét tác động nghiệp vụ. Một GET đọc dữ liệu thường có thể retry; một POST tạo giao dịch có thể tạo bản ghi trùng nếu server đã commit trước khi response mất. OAuth chỉ xác thực và ủy quyền request; nó không tự làm thao tác API trở thành idempotent.

## 8. Device Authorization Grant: polling theo nhịp giao thức

Trong Device Authorization Grant, thiết bị nhận device_code và user_code rồi polling token endpoint để kiểm tra người dùng đã hoàn tất authorization chưa. Đây là polling có quy tắc riêng, không áp dụng retry loop tùy ý.

Các phản hồi quan trọng:

- authorization_pending: người dùng chưa hoàn tất; tiếp tục polling theo interval được chỉ định.
- slow_down: client đang poll quá nhanh; tăng khoảng thời gian giữa các lần poll theo quy tắc giao thức.
- access_denied: người dùng từ chối; dừng polling.
- expired_token: device code hết hạn; dừng và bắt đầu flow mới nếu người dùng muốn.
- Lỗi mạng tạm thời: retry có giới hạn nhưng vẫn phải tôn trọng interval và deadline.

Client phải giữ khoảng poll tối thiểu do server quy định. Không tăng tốc polling vì người dùng đang chờ hoặc vì một response bị trễ. Khi nhận slow_down, phải giảm tần suất theo quy tắc của RFC 8628. Polling quá dày có thể khiến provider rate limit hoặc khóa client.

## 9. Logout và notification có thể bị gửi lặp

RP-Initiated Logout thường là điều hướng trình duyệt đến end-session endpoint. Nếu trình duyệt không quay lại, RP không thể kết luận OP chưa xử lý. Không tự động mở lại một URL logout cũ trong nền; nếu tạo giao dịch mới, cần state mới và redirect URI đã đăng ký.

Back-Channel Logout là HTTP POST từ OP đến RP. OP có thể gửi lại notification nếu không nhận được phản hồi phù hợp. RP cần xác minh logout token và xử lý idempotent:

- Dedup theo cặp issuer và jti.
- Kết thúc session theo sid hoặc sub đã xác minh.
- Nếu session đã bị hủy, coi thao tác là no-op thành công.
- Chỉ trả thành công sau khi thay đổi bảo mật cốt lõi được lưu bền vững hoặc công việc đã được ghi vào inbox/outbox.
- Retry xử lý nội bộ khi kho session hoặc cache gặp lỗi.
- Không log logout token nguyên văn.

Front-Channel Logout phụ thuộc trình duyệt và iframe, có thể bị cookie policy hoặc privacy controls chặn. Không dùng một lần tải iframe làm bằng chứng rằng tất cả RP đã nhận logout.

## 10. Retry thao tác nghiệp vụ được bảo vệ bằng OAuth

Một API có thể yêu cầu access token hợp lệ nhưng thao tác nghiệp vụ vẫn có thể không an toàn khi gửi lại. Ví dụ, client gọi endpoint thanh toán bằng POST. Server xử lý thanh toán thành công, nhưng response bị mất. Nếu client gửi lại POST, hệ thống có thể tạo giao dịch thanh toán thứ hai.

Cách giải quyết thường là idempotency key ở tầng nghiệp vụ, nếu API hỗ trợ:

1. Client tạo một key duy nhất cho một thao tác logic.
2. Client gửi cùng key trong các lần retry của chính thao tác đó.
3. Server lưu key, trạng thái xử lý và kết quả trong kho bền vững.
4. Nếu nhận lại cùng key và cùng payload, server trả kết quả đã lưu hoặc trạng thái đang xử lý.
5. Nếu cùng key đi kèm payload khác, server từ chối.
6. Một thao tác mới phải dùng key mới.

Idempotency key không phải tham số OAuth tiêu chuẩn. Nó là hợp đồng riêng của resource API. Không tự thêm header và giả định server sẽ chống trùng nếu API chưa hỗ trợ.

Với thao tác không có idempotency key, client có thể cần truy vấn trạng thái bằng transaction ID hoặc business reference trước khi quyết định gửi lại. Nếu không thể xác định kết quả, chuyển sang quy trình đối soát hoặc yêu cầu người dùng xác nhận; không lặp một thao tác có thể gây hậu quả kép.

## 11. Xử lý mã lỗi và WWW-Authenticate

OAuth token endpoint thường trả mã lỗi trong response body theo giao thức, ví dụ invalid_request, invalid_client, invalid_grant, unauthorized_client, unsupported_grant_type, invalid_scope, server_error hoặc temporarily_unavailable.

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| invalid_request | Thiếu hoặc sai tham số | Sửa request; không retry nguyên trạng |
| invalid_client | Client authentication thất bại | Kiểm tra cấu hình/credential; không retry liên tục |
| invalid_grant | Code, refresh token hoặc grant không hợp lệ | Recovery theo loại grant; không lặp mù |
| unauthorized_client | Client không được phép dùng grant | Sửa đăng ký hoặc policy |
| unsupported_grant_type | Server không hỗ trợ grant | Chọn flow được hỗ trợ |
| invalid_scope | Scope không hợp lệ hoặc vượt quyền | Điều chỉnh yêu cầu theo policy |
| temporarily_unavailable | Server tạm thời không sẵn sàng | Retry có giới hạn nếu thao tác an toàn |
| server_error | Server gặp lỗi xử lý | Cần xét endpoint và trạng thái commit trước khi retry |

Resource server thường dùng WWW-Authenticate để mô tả lỗi bearer token như invalid_token hoặc insufficient_scope. Client có thể refresh một lần khi access token hết hạn hoặc không hợp lệ, nhưng không nên refresh lặp vô hạn. insufficient_scope là vấn đề quyền; lấy token mới với cùng grant và cùng scope thường không giải quyết được nếu authorization server không cấp quyền đó.

Không dựa riêng vào HTTP 401/403 để quyết định. Hãy đọc error code theo profile, phân biệt lỗi xác thực, lỗi quyền, lỗi cấu hình và lỗi tạm thời.

## 12. Ví dụ: xử lý timeout khi refresh

Một backend dùng refresh token rotation cho session của người dùng. Access token gần hết hạn và hai request đồng thời phát hiện cần refresh.

Luồng an toàn:

1. Request đầu tiên lấy khóa refresh cho session.
2. Request thứ hai chờ cùng thao tác, không gửi refresh token riêng.
3. Backend gửi một refresh request đến token endpoint.
4. Nếu nhận thành công, backend lưu access token và refresh token mới nguyên tử rồi đánh thức request đang chờ.
5. Nếu nhận invalid_grant, backend đánh dấu session cần xác thực lại và không tiếp tục gửi token cũ.
6. Nếu timeout sau khi request có thể đã đến server, backend đánh dấu kết quả refresh là không xác định.
7. Backend chỉ dùng cơ chế recovery nếu provider đã công bố và kiểm thử; nếu không, yêu cầu người dùng đăng nhập lại theo chính sách.

Pseudocode minh họa:

    refreshSession(session):
        acquireSingleFlightLock(session.id)

        if session.accessTokenIsStillUsable():
            releaseLock()
            return session.accessToken

        result = callTokenEndpointOnce(
            grant_type = refresh_token,
            refresh_token = session.currentRefreshToken
        )

        if result.success:
            atomicStore(
                accessToken = result.access_token,
                refreshToken = result.refresh_token
            )
            releaseLock()
            return result.access_token

        if result.error == invalid_grant:
            markSessionReauthenticationRequired()
            releaseLock()
            return AUTHENTICATION_REQUIRED

        if result.outcomeIsUnknown:
            markRefreshOutcomeUnknown()
            releaseLock()
            return RECOVERY_REQUIRED

        releaseLock()
        return classifyFailure(result)

Đây là pseudocode. Cần bảo đảm khóa được giải phóng khi có exception, tiến trình dừng hoặc lease hết hạn. Trong hệ thống nhiều instance, lock cần có cơ chế fencing hoặc compare-and-set để một worker cũ không ghi đè token mới.

## 13. Quan sát, log và cảnh báo

Retry có thể che khuất sự cố nếu dashboard chỉ hiển thị request cuối cùng thành công. Cần đo cả lần thử đầu và các lần retry.

Chỉ số hữu ích:

- Tỷ lệ timeout theo endpoint và provider.
- Connect, TLS, response và total latency p50/p95/p99.
- Số lần retry trung bình và tỷ lệ request vượt retry budget.
- Số HTTP 429, 5xx và Retry-After.
- Circuit breaker open/half-open.
- Refresh success, invalid_grant, reuse detection và outcome unknown.
- Authorization code exchange thất bại sau timeout.
- Revocation pending và thời gian áp dụng thu hồi.
- Back-channel logout duplicate, failure và backlog.
- Số request API nghiệp vụ bị retry và số idempotency conflict.

Log cần có correlation ID, client ID, issuer đã cấu hình, endpoint, attempt number, error class và thời gian xử lý. Không ghi authorization code, access token, refresh token, ID token, client secret, DPoP private key hoặc toàn bộ proof nếu chứa dữ liệu nhạy cảm.

Khi sự cố xảy ra, cần xác định request nào đã đến server, thao tác nào có thể đã commit, token nào đang còn hiệu lực và có cần thu hồi hay không. Tránh xóa log hoặc retry hàng loạt trước khi hiểu phạm vi ảnh hưởng.

## 14. Checklist vận hành

Trước khi bật retry cho một endpoint, hãy xác nhận:

- Endpoint thực hiện thao tác đọc, phát hành credential, thu hồi hay thay đổi nghiệp vụ?
- Kết quả có thể không xác định sau timeout không?
- Endpoint có bảo đảm idempotency hoặc hỗ trợ idempotency key không?
- Credential có one-time use hoặc rotation không?
- Provider có tài liệu recovery/grace period hay không?
- Mã lỗi nào là tạm thời và mã nào cần sửa cấu hình?
- Có Retry-After hoặc polling interval bắt buộc không?
- Retry có giới hạn số lần, backoff, jitter và deadline không?
- Có coalescing, circuit breaker và concurrency limit không?
- Log có tránh lộ token và secret không?
- Có telemetry để phát hiện retry storm và thao tác bị lặp không?
- Có cách đối soát khi kết quả nghiệp vụ không xác định không?

Một policy có thể phân loại endpoint thành retry-safe, retry-with-idempotency, retry-only-with-provider-recovery hoặc no-blind-retry. Phân loại cần được ghi trong tài liệu tích hợp và kiểm thử khi provider thay đổi.

## 15. Nguyên tắc cần nhớ

- Timeout không chứng minh server chưa xử lý request; trạng thái có thể không xác định.
- Retry chỉ dành cho lỗi tạm thời và thao tác có ngữ nghĩa lặp an toàn.
- Dùng timeout theo giai đoạn, deadline tổng, backoff, jitter, Retry-After và retry budget.
- Authorization code thường dùng một lần; khi kết quả đổi code không rõ, không gửi code sang endpoint khác.
- Refresh token rotation khiến retry token cũ có thể bị xem là reuse; dùng single-flight và recovery được provider hỗ trợ.
- Introspection có thể retry có giới hạn; revocation theo RFC 7009 có ngữ nghĩa xử lý lặp phù hợp nhưng vẫn cần bảo vệ credential.
- Device Authorization Grant phải tuân thủ interval và slow_down.
- Back-channel logout cần dedup và thao tác kết thúc session idempotent.
- OAuth không làm thao tác nghiệp vụ trở nên idempotent; API tạo giao dịch cần hợp đồng idempotency riêng hoặc cơ chế đối soát.
- Quan sát toàn bộ lần thử, không log token và không để nhiều tầng retry tạo thành retry storm.

Một hệ thống vận hành tốt phải biết khi nào có thể gửi lại, khi nào phải dừng để đối soát và khi nào cần yêu cầu xác thực lại thay vì mạo hiểm lặp một thao tác không rõ kết quả.

