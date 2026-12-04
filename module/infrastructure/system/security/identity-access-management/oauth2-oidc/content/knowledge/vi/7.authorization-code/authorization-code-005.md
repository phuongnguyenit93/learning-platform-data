# Nhận callback chứa code hoặc lỗi

Trong Authorization Code Flow, sau khi người dùng hoàn tất hoặc từ chối yêu cầu ủy quyền, authorization server chuyển trình duyệt hoặc user-agent về **redirect URI** đã đăng ký của client. Phản hồi thường chứa `code` nếu thành công hoặc `error` nếu yêu cầu thất bại. Đây là callback của luồng ủy quyền; client phải xác định phản hồi thuộc giao dịch nào, đến từ authorization server nào và có hợp lệ hay không trước khi sử dụng authorization code hoặc hiển thị kết quả.

Callback là ranh giới quan trọng vì các tham số được chuyển qua trình duyệt hoặc ứng dụng trên thiết bị người dùng. Authorization code có thể bị lộ nếu URL, log hoặc trang callback không được bảo vệ. Client cần liên kết phản hồi với yêu cầu ban đầu bằng `state`, kiểm tra issuer khi có hỗ trợ, xác minh cấu trúc phản hồi và chỉ đổi code một lần tại token endpoint. Với public client, PKCE ràng buộc code với `code_verifier` đã tạo trước khi chuyển hướng. Các nguyên tắc này áp dụng cho ứng dụng web, SPA, mobile và desktop; không phụ thuộc framework hay ngôn ngữ lập trình.

## 1. Callback nằm ở đâu trong Authorization Code Flow?

Trước khi chuyển người dùng đến authorization endpoint, client đăng ký hoặc cấu hình một redirect URI cụ thể. Authorization server chỉ được chuyển phản hồi đến URI hợp lệ đã được đăng ký cho client. Sau khi xác thực người dùng và xử lý consent, authorization server chuyển user-agent về URI đó.

Nếu người dùng và chính sách cho phép, phản hồi thành công thường chứa:

- `code`: authorization code ngắn hạn, dùng một lần để đổi lấy token.
- `state`: giá trị client gửi trước đó để liên kết phản hồi với giao dịch đang chờ.
- `iss`: định danh issuer của authorization server nếu server hỗ trợ OAuth Authorization Server Issuer Identification (RFC 9207).

Nếu yêu cầu bị từ chối hoặc có lỗi, phản hồi thường chứa `error` thay cho `code`, có thể kèm `state`, `iss`, `error_description` hoặc `error_uri`.

Ví dụ phản hồi thành công theo query response mode:

```http
GET /oauth/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj&iss=https%3A%2F%2Fid.example.com HTTP/1.1
Host: app.example.com
```

Ví dụ phản hồi lỗi:

```http
GET /oauth/callback?error=access_denied&state=af0ifjsldkj&iss=https%3A%2F%2Fid.example.com HTTP/1.1
Host: app.example.com
```

Đây là ví dụ minh họa. Tên host, đường dẫn callback, giá trị code và state phải đến từ cấu hình/giao dịch thực tế. Client không được suy đoán issuer hoặc tự chấp nhận redirect URI chỉ vì đường dẫn có vẻ quen thuộc.

Authorization code không phải access token và cũng không phải ID token. Nó là mã tạm thời để client đổi token tại token endpoint. Không gửi code đến resource server, không coi code là bằng chứng đăng nhập và không hiển thị code cho người dùng.

## 2. Chuẩn bị giao dịch trước khi chuyển hướng

Client phải tạo và lưu trạng thái giao dịch trước khi chuyển user-agent đến authorization server. Việc lưu trước giúp callback có thể được đối chiếu với yêu cầu đã khởi tạo, kể cả khi trình duyệt mở nhiều tab hoặc người dùng bắt đầu nhiều lần đăng nhập.

Một giao dịch thường lưu các dữ liệu sau:

| Dữ liệu | Mục đích | Cách quản lý |
|---|---|---|
| `state` | Liên kết callback với yêu cầu do client khởi tạo và chống giả mạo phản hồi. | Tạo ngẫu nhiên, đủ khó đoán, gắn với phiên/giao dịch và chỉ dùng một lần. |
| `code_verifier` | Chứng minh client đang đổi code nắm giữ bí mật đã tạo trước đó. | Tạo ngẫu nhiên theo PKCE, lưu an toàn, không gửi trong authorization request hoặc callback. |
| `code_challenge` | Giá trị dẫn xuất từ verifier, gửi đến authorization server. | Dùng `S256`; không tự chọn `plain` khi có thể dùng `S256`. |
| `nonce` | Liên kết ID token với yêu cầu xác thực OIDC. | Tạo và lưu khi dùng OIDC; kiểm tra claim trong ID token sau khi đổi code. |
| Issuer dự kiến | Xác định authorization server mà client đã chuyển người dùng đến. | Lấy từ cấu hình tin cậy, không lấy từ tham số callback chưa xác minh. |
| Redirect URI và client ID | Ràng buộc giao dịch với đăng ký client ban đầu. | Lưu đúng giá trị đã gửi và dùng lại khi đổi code. |
| Thời điểm tạo và trạng thái giao dịch | Phát hiện giao dịch quá hạn hoặc đã xử lý. | Áp dụng TTL ngắn, chuyển sang trạng thái đã tiêu thụ một cách nguyên tử. |

`state`, `code_verifier` và `nonce` có mục đích khác nhau. `state` liên kết callback; PKCE bảo vệ bước đổi authorization code; `nonce` liên kết ID token OIDC với yêu cầu xác thực. Không dùng một giá trị thay thế cho tất cả cơ chế.

Ví dụ tạo PKCE ở mức khái niệm:

```text
code_verifier  = RANDOM_HIGH_ENTROPY_STRING
code_challenge = BASE64URL(SHA256(code_verifier))
code_challenge_method = S256
```

Client gửi `code_challenge` và `code_challenge_method=S256` trong authorization request, nhưng giữ `code_verifier` ở nơi an toàn để dùng khi đổi code. Với web backend, transaction thường được lưu phía máy chủ và gắn với phiên trình duyệt. Với SPA hoặc ứng dụng native, dữ liệu giao dịch cần được lưu theo cách phù hợp với môi trường chạy và được ràng buộc với đúng lần khởi tạo.

Không lưu một `state` duy nhất toàn cục cho mọi tab. Mỗi giao dịch cần có state riêng để nhiều lần đăng nhập đồng thời không ghi đè lẫn nhau. Khi callback đến, client tìm đúng giao dịch, kiểm tra thời hạn và đánh dấu giao dịch đã được sử dụng để ngăn replay.

## 3. Phân tích phản hồi thành công có authorization code

Với response mode mặc định của Authorization Code Flow, authorization server thường chuyển user-agent về redirect URI bằng HTTP GET và đặt tham số trong query string. Client cũng có thể dùng response mode được hỗ trợ như `form_post`, khi phản hồi được gửi bằng HTTP POST với dữ liệu form. Callback phải xử lý đúng response mode đã yêu cầu và được authorization server hỗ trợ; không giả định mọi phản hồi luôn nằm trong query string.

Ví dụ yêu cầu authorization:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

Khi nhận callback thành công, client cần thực hiện theo trình tự:

1. Xác định đúng callback route và response mode đã đăng ký; kiểm tra HTTP method và định dạng dữ liệu.
2. Phân tích tham số một cách chặt chẽ; từ chối tham số bắt buộc bị thiếu, giá trị rỗng hoặc tham số trùng lặp gây mơ hồ.
3. Tìm giao dịch đang chờ bằng `state`; nếu client đã gửi state mà callback không có hoặc không khớp, từ chối phản hồi.
4. Kiểm tra giao dịch chưa hết hạn, chưa được sử dụng và gắn với đúng phiên/trình duyệt hoặc ứng dụng đã khởi tạo.
5. Kiểm tra issuer của phản hồi nếu authorization server hỗ trợ `iss`; giá trị phải khớp với issuer dự kiến đã lưu cho giao dịch.
6. Chỉ sau các kiểm tra trên mới chấp nhận `code` để đổi token. Không dùng code nếu phản hồi không thuộc giao dịch đang chờ.
7. Đổi code tại token endpoint với đúng redirect URI, `code_verifier` và phương thức xác thực client phù hợp.

Trong phản hồi thành công, `code` là dữ liệu không đáng tin cho đến khi được xác minh qua bước đổi code. Client không được đưa code vào URL khác, chuyển tiếp cho ứng dụng bên thứ ba hoặc lưu vào log. Authorization code thường có thời hạn ngắn và chỉ được sử dụng một lần; token endpoint phải từ chối code hết hạn, đã dùng, sai client, sai redirect URI hoặc không khớp PKCE.

### Kiểm tra issuer để chống authorization server mix-up

Nếu một client làm việc với nhiều authorization server, phản hồi từ server này có thể bị nhầm với phản hồi từ server khác. Đây là rủi ro authorization server mix-up. Client có thể dùng tham số phản hồi `iss` theo RFC 9207 và so sánh với issuer đã lưu trong giao dịch. Nếu nhà cung cấp không hỗ trợ cơ chế này, cần dùng biện pháp phù hợp như redirect URI riêng cho từng issuer và cấu hình định tuyến rõ ràng. Không chọn token endpoint chỉ dựa trên `iss` chưa được đối chiếu.

## 4. Phân tích phản hồi lỗi

Nếu authorization request thất bại, authorization server trả về tham số `error` thay cho `code`. Client không được cố đổi code khi phản hồi chỉ chứa lỗi. Nếu client đã gửi `state`, phản hồi lỗi cũng cần được liên kết với giao dịch đó trước khi xử lý hoặc hiển thị trạng thái.

Một số giá trị lỗi thường gặp:

| Mã lỗi | Ý nghĩa thường gặp | Cách xử lý phía client |
|---|---|---|
| `access_denied` | Người dùng hoặc chính sách từ chối yêu cầu. | Kết thúc giao dịch, thông báo ngắn gọn và không tự động lặp yêu cầu. |
| `login_required` | OP yêu cầu đăng nhập nhưng không có phiên phù hợp. | Có thể khởi tạo lại tương tác đăng nhập theo luồng ứng dụng. |
| `interaction_required` | Cần tương tác người dùng để hoàn tất yêu cầu. | Đưa người dùng vào luồng tương tác phù hợp, không lặp nền vô hạn. |
| `consent_required` | Cần consent bổ sung. | Yêu cầu consent theo chính sách và giải thích quyền cần thiết. |
| `invalid_request` | Yêu cầu thiếu, sai hoặc không hợp lệ. | Ghi nhận mã lỗi nội bộ, kiểm tra cấu hình và không thử đổi code. |
| `unauthorized_client` | Client không được phép dùng response type hoặc grant được yêu cầu. | Kiểm tra client registration và grant/response type đã bật. |
| `unsupported_response_type` | Authorization server không hỗ trợ response type. | Sửa cấu hình luồng theo khả năng được hỗ trợ. |
| `invalid_scope` | Scope yêu cầu không hợp lệ hoặc không được phép. | Điều chỉnh scope tối thiểu và chính sách cấp quyền. |
| `server_error` | Authorization server gặp lỗi xử lý. | Hiển thị thông báo chung; có thể cho thử lại có kiểm soát. |
| `temporarily_unavailable` | Dịch vụ tạm thời không sẵn sàng. | Áp dụng retry có giới hạn hoặc hướng dẫn thử lại sau. |

Các mã lỗi mở rộng của OIDC hoặc nhà cung cấp có thể xuất hiện. Client nên xử lý mã đã biết và có nhánh dự phòng cho lỗi không nhận diện. `error_description` và `error_uri` là dữ liệu do authorization server gửi qua callback; không coi nội dung mô tả là HTML an toàn, không hiển thị nguyên văn mà không lọc và không tự động mở URL tùy ý từ `error_uri`.

Ví dụ phản hồi lỗi:

```http
GET /oauth/callback?error=access_denied&error_description=User%20denied%20the%20request&state=RANDOM_STATE&iss=https%3A%2F%2Fid.example.com HTTP/1.1
Host: app.example.com
```

Client xác minh `state` và issuer như với phản hồi thành công, kết thúc giao dịch đang chờ, xóa verifier/nonce và hiển thị thông báo phù hợp. Không tạo phiên đăng nhập, không gọi token endpoint và không coi `error_description` là bằng chứng đáng tin về nguyên nhân nội bộ.

Nếu phản hồi chứa đồng thời `code` và `error`, có nhiều giá trị `state`, hoặc cấu trúc không đúng giao thức, client nên từ chối phản hồi và ghi nhận sự kiện bảo mật. Không tự chọn một trong các giá trị để tiếp tục.

## 5. Đổi authorization code tại token endpoint

Sau khi callback thành công và đã vượt qua các kiểm tra, client gửi yêu cầu đến token endpoint. Yêu cầu cần sử dụng cùng redirect URI đã dùng trong authorization request và gửi `code_verifier` tương ứng với `code_challenge` ban đầu.

Ví dụ yêu cầu đổi code:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
client_id=orders-web&
code_verifier=ORIGINAL_CODE_VERIFIER
```

Đây là ví dụ cho public client; confidential client còn phải xác thực tại token endpoint bằng phương thức đã đăng ký, chẳng hạn client secret được bảo vệ, `private_key_jwt` hoặc mutual TLS. Public client không được nhúng client secret vào mã trình duyệt hoặc gói cài đặt. Token request phải gửi qua TLS và không ghi body chứa code hoặc verifier vào log.

Authorization server kiểm tra code, client, redirect URI, thời hạn, trạng thái sử dụng và PKCE. Nếu mọi điều kiện hợp lệ, server phát hành token. Với OIDC, phản hồi có thể chứa `id_token`; client phải xác minh ID token theo OIDC trước khi tạo phiên. Việc nhận được HTTP 200 không thay thế bước xác minh token.

Không đổi code nhiều lần. Nếu client bị timeout sau khi gửi token request và không biết server đã tiêu thụ code hay chưa, không nên lặp vô hạn cùng một code. Tùy lỗi và khả năng xác định kết quả, client có thể kiểm tra trạng thái nội bộ hoặc khởi tạo lại Authorization Code Flow. Authorization code là mã dùng một lần; việc thử lại có thể nhận `invalid_grant` nếu server đã xử lý lần đầu.

## 6. Xử lý callback theo loại ứng dụng

### Website có backend

Backend thường là confidential client và nhận callback trên máy chủ. Backend tìm giao dịch theo `state` gắn với phiên trình duyệt, kiểm tra issuer, đổi code ở phía máy chủ và giữ access token/refresh token trong kho an toàn. Trình duyệt chỉ nhận cookie phiên của ứng dụng với thuộc tính bảo vệ phù hợp. Cách này giúp tránh đưa token OAuth vào JavaScript phía trình duyệt.

Callback route nên thực hiện công việc tối thiểu, không tải analytics hoặc tài nguyên bên thứ ba trước khi loại bỏ dữ liệu nhạy cảm khỏi URL. Sau khi đọc callback, ứng dụng có thể chuyển hướng nội bộ đến URL sạch đã được kiểm soát để code và state không tiếp tục xuất hiện trong thanh địa chỉ.

### SPA chạy trực tiếp trong trình duyệt

SPA là public client và dùng Authorization Code Flow với PKCE. Callback JavaScript phải xác minh state và issuer với giao dịch đang chờ trước khi gửi code đến token endpoint. Nếu SPA đổi code trực tiếp, token nhận được phải được bảo vệ khỏi XSS; không lưu token hoặc verifier ở nơi mã không tin cậy có thể đọc. Một kiến trúc BFF có thể giữ token phía máy chủ và để trình duyệt chỉ dùng phiên cookie.

Với callback sử dụng query string, code có thể xuất hiện trong lịch sử trình duyệt, log máy chủ, proxy hoặc hệ thống phân tích. SPA nên xử lý callback sớm, xóa tham số nhạy cảm khỏi history sau khi đã lưu dữ liệu giao dịch cần thiết, tránh nạp script bên thứ ba trên callback page và đặt chính sách `Referrer-Policy` phù hợp.

### Mobile và desktop

Ứng dụng native thường mở authorization request trong trình duyệt hệ thống hoặc external user-agent, sau đó nhận callback bằng redirect URI đã đăng ký. Nên ưu tiên claimed HTTPS redirect/app link được nền tảng xác nhận quyền sở hữu; private-use URI scheme cũng có thể được dùng theo hướng dẫn native app nhưng cần tính đến khả năng ứng dụng khác đăng ký trùng scheme. PKCE bảo vệ code nếu một ứng dụng khác chặn được redirect.

Ứng dụng phải kiểm tra state và issuer, ràng buộc callback với đúng giao dịch đang chờ và đổi code bằng verifier. Không dùng embedded webview do ứng dụng tự kiểm soát để thu thập thông tin đăng nhập của người dùng. Không nhúng client secret trong gói cài đặt. Nếu callback được nhận qua custom URI scheme, cần kiểm tra đúng scheme/host/path và không xử lý deep link không thuộc giao dịch OAuth đang chờ.

## 7. Rủi ro bảo mật trong callback và cách phòng vệ

- **CSRF hoặc login CSRF:** kẻ tấn công khiến trình duyệt xử lý phản hồi không thuộc yêu cầu đã khởi tạo. Tạo `state` ngẫu nhiên cho từng giao dịch, ràng buộc với phiên và kiểm tra chính xác; dùng PKCE theo khuyến nghị bảo mật OAuth.
- **Authorization code interception:** code bị chặn trên redirect hoặc bởi ứng dụng khác. Dùng PKCE `S256`, redirect URI chính xác và user-agent phù hợp cho native app.
- **Authorization server mix-up:** client nhầm issuer và gửi code đến token endpoint sai. Kiểm tra `iss` theo RFC 9207 khi hỗ trợ hoặc dùng redirect URI riêng cho từng issuer.
- **Open redirect:** callback hoặc ứng dụng chuyển tiếp người dùng đến URL do kẻ tấn công kiểm soát. Không dùng URL tùy ý từ query string; chỉ chuyển hướng đến đích nội bộ đã cho phép.
- **Redirect URI mismatch:** authorization code được gắn với URI khác hoặc bị gửi về endpoint không dự kiến. Đăng ký URI cụ thể, so khớp nghiêm ngặt và gửi đúng URI khi đổi code.
- **Replay callback:** cùng callback được gửi lại hoặc giao dịch bị xử lý nhiều lần. Dùng state một lần, TTL ngắn và cập nhật trạng thái giao dịch nguyên tử trước khi đổi code.
- **Rò rỉ code qua URL và log:** code xuất hiện trong lịch sử, referrer, proxy, analytics hoặc log. Không ghi code/state/verifier/token; xử lý callback sớm, làm sạch URL và tránh tài nguyên bên thứ ba.
- **Xử lý tham số mơ hồ:** tham số trùng lặp, mã hóa nhiều lần hoặc callback sai method có thể khiến các lớp proxy và ứng dụng hiểu khác nhau. Từ chối dữ liệu không hợp lệ, chỉ decode đúng một lần và áp dụng cùng quy tắc phân tích.
- **Tin error description:** nội dung lỗi có thể chứa dữ liệu không an toàn hoặc gây lộ thông tin. Dùng mã lỗi để quyết định luồng; hiển thị thông báo đã kiểm soát.

## 8. Ví dụ logic xử lý callback ở mức khái niệm

Đoạn giả mã sau mô tả thứ tự kiểm tra, không gắn với ngôn ngữ hoặc framework cụ thể:

```text
handle_callback(request):
    response = parse_expected_response_mode(request)
    reject_if_malformed_or_duplicate_parameters(response)

    transaction = find_pending_transaction(response.state)
    if transaction is missing or expired or already_used:
        reject_callback()

    if response.iss is present and response.iss != transaction.expected_issuer:
        reject_callback()

    if response.state != transaction.state:
        reject_callback()

    mark_transaction_used_atomically(transaction)

    if response.error is present:
        clear_verifier_and_nonce(transaction)
        handle_known_error_safely(response.error)
        return

    if response.code is missing or response.code is empty:
        reject_callback()

    tokens = exchange_code(
        code = response.code,
        redirect_uri = transaction.redirect_uri,
        code_verifier = transaction.code_verifier
    )

    if transaction.uses_oidc:
        verify_id_token(tokens.id_token, transaction)

    create_application_session()
    clear_transaction_secrets(transaction)
```

Thứ tự trên là khung xử lý để dễ hiểu; triển khai thực tế cần bảo đảm việc tìm và tiêu thụ transaction không có race condition. Nếu issuer là bắt buộc theo cấu hình của client, thiếu `iss` cũng phải bị từ chối. Nếu không dùng OIDC, bước xác minh ID token không áp dụng. Nếu phản hồi lỗi, client kết thúc giao dịch và không gọi token endpoint.

## 9. Checklist nhận callback an toàn

Trước khi đưa callback vào môi trường thật, hãy kiểm tra:

1. Redirect URI đã được đăng ký chính xác và callback chỉ nhận response mode được cấu hình.
2. Client tạo `state` riêng cho từng giao dịch và lưu cùng issuer dự kiến, redirect URI, client ID, verifier, nonce và thời điểm hết hạn.
3. Callback có kiểm tra state, issuer khi hỗ trợ, method, định dạng, tham số trùng lặp và trạng thái giao dịch đã dùng chưa.
4. Phản hồi có `error` được xử lý riêng, không đổi code; mô tả lỗi không được tin hoặc render trực tiếp.
5. Phản hồi thành công có code hợp lệ; code chỉ được đổi một lần tại token endpoint với đúng redirect URI và `code_verifier`.
6. Confidential client xác thực tại token endpoint theo phương thức đã đăng ký; public client không chứa client secret.
7. Ứng dụng web không để code xuất hiện trong log, referrer hoặc tài nguyên bên thứ ba; ứng dụng native dùng external user-agent và redirect URI an toàn.
8. Với OIDC, ID token được xác minh đầy đủ trước khi tạo phiên; `nonce` phải khớp với giao dịch đang chờ.
9. Giao dịch hoàn tất hoặc lỗi đều xóa dữ liệu nhạy cảm và không thể được phát lại.
10. Có kiểm thử cho state sai/thiếu, issuer sai, code hết hạn/đã dùng, PKCE mismatch, người dùng từ chối, server lỗi và callback bị gửi lặp.

Callback là nơi client nhận kết quả từ authorization server, không phải nơi client có thể tin mọi tham số được gửi về. Khi xác minh đúng giao dịch, issuer và phản hồi, sau đó đổi code bằng PKCE, ứng dụng mới có thể tiếp tục nhận token và thiết lập phiên theo đúng ranh giới bảo mật của OAuth 2.0/OIDC.
