# Xử lý callback lỗi mà không làm lộ dữ liệu

## Mục tiêu bài học

Sau bài học, người học có thể nhận diện phản hồi lỗi tại callback OAuth 2.0/OpenID Connect (OIDC), kiểm tra `state` và issuer trước khi xử lý, phân biệt lỗi từ authorization endpoint với lỗi khi đổi code tại token endpoint, hiển thị thông báo an toàn cho người dùng và ghi log đủ để điều tra mà không làm lộ authorization code, token, thông tin xác thực hoặc dữ liệu cá nhân.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công và áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay một framework cụ thể.

## Callback lỗi xuất hiện khi nào?

Trong Authorization Code Flow, client chuyển user agent đến authorization endpoint để người dùng đăng nhập và cấp quyền. Sau khi xử lý yêu cầu, authorization server chuyển trình duyệt về `redirect_uri` đã đăng ký. Phản hồi có thể là thành công với authorization code hoặc là lỗi nếu yêu cầu không thể hoàn tất.

Ví dụ người dùng từ chối consent, client không được phép dùng grant đã yêu cầu, tham số authorization request không hợp lệ hoặc provider tạm thời không sẵn sàng. Trong các trường hợp đó, authorization server có thể trả các tham số lỗi về callback thay vì trả `code`.

Phản hồi lỗi không phải một giao dịch thành công. Client không được cố đổi một authorization code không tồn tại, không được tạo phiên đăng nhập từ phản hồi lỗi và không được bỏ qua các bước kiểm tra callback chỉ vì người dùng nhìn thấy một thông báo từ provider.

## Hình dạng của phản hồi lỗi

Với authorization response dạng query, callback có thể nhận được URL tương tự:

```http
GET /oauth/callback?error=access_denied&state=STATE_VALUE HTTP/1.1
Host: app.example.com
```

Các tham số lỗi thường gặp:

| Tham số | Ý nghĩa | Cách xử lý an toàn |
|---|---|---|
| `error` | Mã lỗi máy đọc được, ví dụ `access_denied` hoặc `invalid_request`. | Đối chiếu với danh sách mã lỗi đã biết; không dùng trực tiếp làm nội dung HTML hoặc tên trang. |
| `error_description` | Mô tả lỗi dạng văn bản dành cho nhà phát triển hoặc người đọc. | Xem là dữ liệu đến từ bên ngoài; không phản chiếu nguyên văn ra giao diện hoặc log. |
| `error_uri` | URI tham khảo thông tin về lỗi. | Không tự động chuyển hướng người dùng đến URI này; chỉ dùng theo chính sách tin cậy và kiểm tra nguồn. |
| `state` | Giá trị liên kết phản hồi với authorization request ban đầu nếu client đã gửi state. | So khớp với giao dịch đang chờ trước khi tin hoặc xử lý lỗi. |
| `iss` | Có thể xuất hiện trong authorization response theo cơ chế nhận diện issuer, nếu provider hỗ trợ. | So khớp với issuer được gắn với giao dịch ban đầu để tránh nhầm lẫn authorization server. |

Phản hồi thành công thường chứa `code` và `state`; phản hồi lỗi thường chứa `error` cùng các trường tùy chọn. Client phải xử lý hai dạng này như hai nhánh riêng. Tùy response mode, phản hồi có thể được chuyển qua query string, fragment hoặc một POST đến callback, vì vậy endpoint phải xử lý đúng phương thức và định dạng đã đăng ký.

Ví dụ sau chỉ minh họa một phản hồi lỗi; nội dung thực tế phụ thuộc provider:

```text
https://app.example.com/oauth/callback
  ?error=access_denied
  &error_description=The%20user%20denied%20the%20request
  &state=STATE_VALUE
```

Không giả định `error_description` luôn có mặt, có ngôn ngữ cố định hoặc phù hợp để hiển thị trực tiếp cho người dùng.

## Thứ tự xử lý callback lỗi

Callback là một ranh giới bảo mật. Trước khi hiển thị thông báo hoặc thay đổi phiên, client cần xác minh phản hồi thuộc đúng giao dịch đã khởi tạo.

```mermaid
flowchart TD
    A[Nhận callback] --> B[Kiểm tra phương thức và định dạng phản hồi]
    B --> C[Tra giao dịch authorization đang chờ]
    C --> D{State hợp lệ và khớp?}
    D -- Không --> X[Từ chối phản hồi, ghi sự kiện an toàn]
    D -- Có --> E{Issuer có được gửi và có khớp?}
    E -- Không khớp --> X
    E -- Khớp hoặc không áp dụng --> F{Có tham số error?}
    F -- Có --> G[Ánh xạ mã lỗi sang thông báo an toàn]
    G --> H[Kết thúc giao dịch, xóa dữ liệu tạm]
    H --> I[Chuyển đến trang kết quả sạch]
    F -- Không --> J[Kiểm tra code và tiếp tục đổi code]
```

Một trình tự thực tế:

1. **Nhận callback đúng endpoint.** Chỉ xử lý callback tại URI đã đăng ký và theo response mode đã cấu hình. Không chấp nhận một URL callback do tham số không tin cậy chỉ định.
2. **Tìm giao dịch đang chờ.** Lấy transaction/session tương ứng với trình duyệt hoặc client đã bắt đầu authorization. Giao dịch cần có thời hạn và được tạo trước khi chuyển hướng người dùng.
3. **Kiểm tra `state`.** Nếu client đã gửi state, phản hồi phải trả về state tương ứng và giá trị phải khớp chính xác với giao dịch chưa hoàn tất. Thiếu state, state không khớp, hết hạn hoặc đã dùng đều là lý do từ chối toàn bộ phản hồi.
4. **Kiểm tra issuer khi áp dụng.** Với ứng dụng hỗ trợ nhiều authorization server, xác nhận phản hồi đến từ issuer được gắn với giao dịch. Nếu provider hỗ trợ tham số `iss` trong authorization response, kiểm tra nó theo cơ chế đã triển khai.
5. **Phân nhánh thành công hoặc lỗi.** Nếu có `error`, xử lý nhánh lỗi; không gọi token endpoint. Nếu không có lỗi, xác minh các tham số thành công cần thiết như authorization code rồi mới tiếp tục PKCE và token exchange.
6. **Kết thúc giao dịch.** Đánh dấu giao dịch đã xử lý một lần, xóa state, nonce và PKCE verifier tạm thời theo chính sách, kể cả khi người dùng từ chối hoặc provider trả lỗi.
7. **Trả kết quả an toàn.** Chuyển người dùng đến một trang kết quả không chứa tham số nhạy cảm trong URL. Không phản chiếu nội dung do provider gửi vào HTML.

Việc kiểm tra state vẫn quan trọng khi callback chứa lỗi. Nếu client bỏ qua state ở nhánh lỗi, kẻ tấn công có thể tạo phản hồi giả, làm gián đoạn giao dịch của người dùng hoặc khiến ứng dụng hiển thị trạng thái sai.

## Các lỗi thường gặp tại authorization endpoint

`error` là mã máy đọc được. Một số mã thường gặp trong OAuth 2.0/OIDC:

| Mã lỗi | Nguyên nhân có thể | Phản hồi phù hợp |
|---|---|---|
| `access_denied` | Người dùng từ chối consent hoặc authorization server từ chối cấp quyền theo chính sách. | Thông báo người dùng chưa cấp quyền và cho phép họ quay lại ứng dụng; không tự lặp yêu cầu để ép chấp thuận. |
| `invalid_request` | Thiếu tham số bắt buộc, tham số lặp hoặc giá trị không hợp lệ. | Ghi mã giao dịch và mã lỗi; kiểm tra cấu hình request ở phía phát triển. Người dùng chỉ cần thông báo chung. |
| `unauthorized_client` | Client không được phép dùng grant, response type hoặc thao tác đang yêu cầu. | Báo tính năng đăng nhập/kết nối hiện không khả dụng; điều tra cấu hình client. |
| `unsupported_response_type` | Authorization server không hỗ trợ response type được yêu cầu hoặc client chưa được cấp quyền dùng nó. | Dừng giao dịch và kiểm tra cấu hình giao thức. |
| `invalid_scope` | Scope không hợp lệ, không được phép hoặc không được hỗ trợ. | Không tự động bỏ scope bảo mật cần thiết; rà soát scope và chỉ yêu cầu quyền phù hợp. |
| `server_error` | Authorization server gặp lỗi không dự kiến khi xử lý yêu cầu. | Hiển thị lỗi tạm thời với mã tham chiếu; tránh tiết lộ chi tiết nội bộ. |
| `temporarily_unavailable` | Provider tạm thời không thể xử lý yêu cầu. | Cho phép thử lại có giới hạn sau; tránh vòng lặp redirect liên tục. |

OIDC có thể sử dụng thêm các lỗi như `login_required`, `interaction_required`, `consent_required` hoặc `account_selection_required` tùy luồng và ngữ cảnh. Client chỉ nên xử lý các mã được giao thức/provider hỗ trợ; mã lạ phải được coi là lỗi không xác định và xử lý theo nhánh an toàn.

Không suy luận nguyên nhân chi tiết từ một mã lỗi đơn lẻ nếu provider không cam kết ý nghĩa đó. Ví dụ `access_denied` có thể do người dùng từ chối hoặc do chính sách server, nên thông báo trung lập như “Không thể hoàn tất yêu cầu cấp quyền” thường phù hợp hơn khẳng định một nguyên nhân chưa được xác nhận.

## Phân biệt lỗi callback với lỗi token endpoint

Callback lỗi xảy ra trong phản hồi authorization qua user agent. Lỗi token endpoint xảy ra sau khi client nhận authorization code hợp lệ và gửi yêu cầu đổi code qua back-channel. Hai loại lỗi có nơi xuất hiện, dữ liệu và cách xử lý khác nhau.

| Điểm phân biệt | Authorization callback | Token endpoint |
|---|---|---|
| Kênh giao tiếp | Thường qua trình duyệt hoặc response mode đã đăng ký. | Client gọi trực tiếp authorization server qua HTTPS. |
| Dữ liệu chính | `error`, `state`, có thể có `error_description`, `error_uri`, `iss`. | Mã lỗi trong phản hồi token endpoint; không phải callback trình duyệt. |
| Ví dụ | `access_denied`, `invalid_request`, `temporarily_unavailable`. | `invalid_grant`, `invalid_client`, `invalid_scope`, `unauthorized_client`. |
| Xác minh chính | Kiểm tra state, issuer và giao dịch đang chờ. | Kiểm tra mã lỗi, trạng thái code, PKCE, redirect URI và xác thực client theo ngữ cảnh. |
| Hành động | Không đổi code; kết thúc giao dịch và hiển thị kết quả an toàn. | Không dùng token; xử lý lỗi theo loại, không retry vô hạn và không làm lộ credential. |

Ví dụ: nếu callback trả `error=access_denied`, client không có authorization code để đổi. Nếu callback trả code nhưng token endpoint trả `invalid_grant`, client đã qua bước authorization nhưng việc đổi code thất bại, có thể do code hết hạn, đã dùng, sai redirect URI hoặc PKCE verifier không khớp. Không nên gộp hai tình huống thành một thông báo kỹ thuật duy nhất trong log.

## Không làm lộ dữ liệu qua URL và log

Callback có thể chứa dữ liệu cần bảo vệ. Trong Authorization Code Flow, authorization code xuất hiện trong URL callback theo response mode query phổ biến. Callback lỗi có thể chứa `error_description`, state và các tham số khác. Dù state thường không phải bí mật như verifier, toàn bộ URL vẫn có thể tiết lộ thông tin về giao dịch hoặc người dùng.

### Những nơi có thể lưu URL callback

- Access log của web server, reverse proxy, load balancer, CDN hoặc WAF.
- APM, distributed tracing, error tracker và hệ thống analytics.
- Lịch sử trình duyệt, ảnh chụp màn hình hoặc bản ghi hỗ trợ.
- Header `Referer` khi trang callback tải tài nguyên hoặc điều hướng sang domain khác.
- Log debug, exception message và báo cáo lỗi phía client.

### Biện pháp giảm rò rỉ

1. **Không ghi query string callback đầy đủ.** Cấu hình web server, proxy, CDN, APM và ứng dụng để loại bỏ hoặc che các tham số như `code`, `state`, `error_description`, `access_token`, `id_token` và `refresh_token` khỏi log. Không ghi header Authorization hoặc cookie phiên.
2. **Không đưa token vào URL.** Authorization Code Flow chỉ trả code qua callback; không dùng implicit flow hoặc tự đặt access/refresh token vào query string hay fragment. Không đưa verifier hoặc client secret vào URL.
3. **Chuyển đến URL sạch sau khi xử lý.** Sau khi callback đã được xác minh và xử lý, backend có thể trả redirect `303` đến trang kết quả sạch. Với ứng dụng chạy trong trình duyệt, có thể thay URL hiện tại bằng URL sạch sau khi đã lưu trạng thái cần thiết. Không giữ code hoặc mô tả lỗi trong URL của trang tiếp theo.
4. **Hạn chế tài nguyên bên thứ ba.** Trang callback nên tối giản, không tải analytics, quảng cáo, ảnh hoặc script từ bên thứ ba trước khi loại dữ liệu giao dịch khỏi URL.
5. **Thiết lập header bảo vệ.** Cân nhắc `Cache-Control: no-store` và `Pragma: no-cache` cho phản hồi callback; dùng `Referrer-Policy: no-referrer` để hạn chế URL callback bị gửi trong Referer. Áp dụng CSP phù hợp nếu trang có nội dung HTML.
6. **Không lưu lỗi thô vào telemetry.** Chỉ ghi mã lỗi đã chuẩn hóa, mã giao dịch, issuer đã xác định và thời điểm cần thiết. Loại bỏ dữ liệu có thể nhận diện cá nhân và nội dung mô tả không được kiểm soát.

Ví dụ chuyển hướng sau khi callback được xử lý:

```http
HTTP/1.1 303 See Other
Location: https://app.example.com/sign-in/result
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
```

Trang kết quả sạch chỉ nên nhận một mã tham chiếu ngẫu nhiên hoặc mã trạng thái nội bộ có thời hạn, không nhận lại toàn bộ `error_description` hoặc token trong query string.

## Hiển thị thông báo an toàn cho người dùng

Thông báo người dùng cần đủ rõ để họ biết thao tác có hoàn tất hay không và bước tiếp theo là gì, nhưng không cần tiết lộ cấu hình client, endpoint nội bộ, stack trace, tên bảng dữ liệu, secret hoặc nội dung phản hồi thô của provider.

Một cách ánh xạ an toàn:

| Nhóm tình huống | Thông báo có thể hiển thị |
|---|---|
| Người dùng từ chối cấp quyền | “Bạn chưa cấp quyền kết nối. Bạn có thể quay lại và thử lại khi sẵn sàng.” |
| Provider yêu cầu tương tác/đăng nhập lại | “Phiên đăng nhập đã hết hiệu lực. Vui lòng bắt đầu đăng nhập lại.” |
| Provider tạm thời không sẵn sàng | “Dịch vụ đăng nhập hiện chưa khả dụng. Vui lòng thử lại sau.” |
| Yêu cầu hoặc cấu hình client có lỗi | “Không thể hoàn tất đăng nhập. Nếu sự cố tiếp diễn, hãy liên hệ bộ phận hỗ trợ và cung cấp mã tham chiếu.” |
| Lỗi không xác định | “Đã xảy ra lỗi khi kết nối tài khoản. Vui lòng thử lại hoặc liên hệ hỗ trợ.” |

Các nguyên tắc khi hiển thị:

- Dùng danh sách mã lỗi đã biết để chọn thông báo đã soạn sẵn.
- Không chèn `error_description` trực tiếp vào HTML, template, JavaScript hoặc thông báo hỗ trợ.
- Nếu cần hiển thị một giá trị do provider gửi, phải encode theo ngữ cảnh và giới hạn độ dài; tuy nhiên, thông thường nên dùng thông báo đã chuẩn hóa.
- Không hiển thị access token, authorization code, refresh token, client secret, state, nonce, verifier hoặc ID token.
- Không tiết lộ người dùng có tồn tại hay không trong hệ thống nếu điều đó có thể hỗ trợ dò tài khoản.
- Cung cấp mã tham chiếu để hỗ trợ có thể tìm sự kiện nội bộ mà không cần người dùng gửi URL chứa dữ liệu giao dịch.

## Ghi log và giám sát mà không ghi bí mật

Log hữu ích cho việc điều tra lỗi và phát hiện tấn công, nhưng không cần chứa credential hoặc dữ liệu thô từ callback. Một sự kiện có cấu trúc có thể ghi:

```json
{
  "event": "oauth_callback_error",
  "correlation_id": "corr-7f31a9",
  "issuer_id": "provider-main",
  "client_id": "calendar-web",
  "error_code": "access_denied",
  "state_validation": "passed",
  "transaction_result": "denied",
  "timestamp": "2026-12-04T10:30:00Z"
}
```

Đây là ví dụ minh họa. `correlation_id` nên là mã tham chiếu nội bộ không mang thông tin cá nhân. Có thể ghi nhận client/issuer theo ID cấu hình, mã lỗi chuẩn hóa, trạng thái xác minh state, kết quả giao dịch và thời điểm. Không ghi URL đầy đủ, query string, body chứa credential, token, cookie hoặc thông tin đăng nhập.

Các biện pháp vận hành:

- Phân quyền truy cập log và giới hạn thời gian lưu theo nhu cầu.
- Che dữ liệu nhạy cảm ở mọi tầng, kể cả proxy, APM và công cụ hỗ trợ.
- Phát hiện số lượng lớn callback lỗi, state không khớp, issuer sai hoặc lỗi lặp lại bất thường.
- Không ghi state thô chỉ để tìm kiếm; dùng correlation ID nội bộ gắn với transaction.
- Khi cần điều tra sâu, truy xuất thông tin bổ sung từ kho giao dịch được kiểm soát và có audit, không yêu cầu người dùng gửi token hoặc URL callback.

## Xử lý lỗi mà không tạo open redirect hoặc XSS

Callback lỗi thường khiến ứng dụng muốn đưa người dùng đến một trang kết quả hoặc quay lại trang trước. Đây là nơi dễ tạo open redirect nếu ứng dụng nhận URL đích từ query string, `error_uri`, `state` hoặc `return_to` rồi chuyển hướng mà không kiểm tra.

- Chỉ chuyển hướng đến các đường dẫn nội bộ hoặc redirect URI đã được cho phép.
- Nếu cần giữ trang người dùng muốn quay lại, lưu đường dẫn tương đối đã kiểm tra trong giao dịch phía server; không tin URL tùy ý từ phản hồi provider.
- Không dùng `error_uri` làm đích điều hướng tự động.
- Không render dữ liệu lỗi thô vào trang; encode dữ liệu theo ngữ cảnh nếu thật sự cần hiển thị.
- Không tạo HTML từ chuỗi lỗi, tên provider hoặc tham số callback mà không xử lý an toàn.
- Đặt CSP phù hợp và tránh script inline không cần thiết trên callback page.

Kẻ tấn công có thể gửi trực tiếp một request giả đến callback với `error_description` chứa HTML hoặc JavaScript. Nếu ứng dụng phản chiếu nội dung này, callback có thể trở thành điểm XSS. Việc kiểm tra state giúp xác định giao dịch, nhưng không thay thế việc encode đầu ra và kiểm soát redirect.

## Xử lý retry và trạng thái giao dịch

Không phải lỗi nào cũng nên tự động thử lại. Người dùng từ chối consent là quyết định cần tôn trọng; yêu cầu sai cấu hình cần được sửa ở phía ứng dụng; lỗi tạm thời có thể thử lại sau với giới hạn; state không hợp lệ cần từ chối ngay.

| Tình huống | Có nên tự động retry? | Hướng xử lý |
|---|---|---|
| `access_denied` | Không. | Kết thúc giao dịch và chờ người dùng chủ động bắt đầu lại. |
| `invalid_request`, `unauthorized_client`, `unsupported_response_type` | Không lặp lại cùng request. | Ghi nhận lỗi cấu hình và sửa nguyên nhân. |
| `temporarily_unavailable`, `server_error` | Có thể, nhưng chỉ sau khi người dùng hoặc chính sách cho phép. | Dùng backoff, giới hạn số lần và tránh vòng lặp redirect. |
| State thiếu/không khớp hoặc issuer sai | Không. | Từ chối callback, không đổi code và không tạo phiên. Ghi sự kiện bảo mật an toàn. |
| `invalid_grant` tại token endpoint | Không retry code cũ vô hạn. | Hủy giao dịch code hiện tại và khởi tạo authorization mới nếu cần. |

Mỗi giao dịch authorization nên chỉ được xử lý một lần. Khi callback lỗi đã được xác minh, client đánh dấu giao dịch hoàn tất và xóa verifier, nonce, state cùng dữ liệu tạm liên quan. Điều này ngăn một phản hồi cũ được gửi lại để thay đổi trạng thái ứng dụng.

Nếu ứng dụng không tìm thấy giao dịch tương ứng, không được tự tạo giao dịch mới dựa trên tham số callback. Hãy từ chối phản hồi và đưa người dùng về điểm bắt đầu an toàn.

## Ví dụ: người dùng từ chối kết nối lịch

Một ứng dụng lịch yêu cầu scope `calendar.read`. Người dùng đăng nhập tại provider nhưng chọn từ chối consent. Provider chuyển trình duyệt về callback với `error=access_denied` và state ban đầu.

Backend tìm giao dịch đang chờ, xác minh state khớp và xác nhận issuer là provider đã chọn. Vì phản hồi có `error`, backend không gọi token endpoint. Ứng dụng đánh dấu giao dịch là bị từ chối, xóa PKCE verifier và nonce tạm thời, ghi sự kiện `oauth_callback_error` với mã tham chiếu và mã lỗi đã chuẩn hóa. Backend trả redirect đến trang kết quả sạch.

Người dùng nhìn thấy thông báo “Bạn chưa cấp quyền kết nối lịch. Bạn có thể thử lại khi sẵn sàng.” Trang không hiển thị `error_description`, URL callback hoặc state. Log không chứa query string hay credential. Người dùng có thể chủ động bắt đầu một giao dịch mới nếu muốn.

## Checklist xử lý callback lỗi

- Callback có đến đúng URI và response mode đã đăng ký không?
- Giao dịch authorization có tồn tại, còn hiệu lực và chưa được xử lý không?
- `state` có được kiểm tra cả khi callback thành công lẫn callback lỗi không?
- Issuer có được ràng buộc với giao dịch và xác minh khi cơ chế hỗ trợ không?
- Khi có `error`, ứng dụng có dừng trước bước đổi authorization code không?
- `error_description` và `error_uri` có được xem là dữ liệu bên ngoài, không phản chiếu hoặc tự động điều hướng không?
- Log ở ứng dụng, proxy, CDN và APM có loại bỏ query string cùng credential không?
- Trang callback có tránh tài nguyên bên thứ ba và dùng header chống cache/referrer phù hợp không?
- Người dùng có nhận thông báo chuẩn hóa cùng mã tham chiếu thay vì lỗi nội bộ không?
- Giao dịch có được kết thúc một lần và xóa state, nonce, verifier tạm thời không?
- Luồng retry có tôn trọng việc người dùng từ chối và tránh redirect loop không?

## Tự kiểm tra

1. Authorization callback lỗi khác lỗi tại token endpoint ở điểm nào?
2. Vì sao phải xác minh `state` ngay cả khi phản hồi callback chứa `error`?
3. `error_description` và `error_uri` có thể gây ra những rủi ro gì nếu được hiển thị hoặc sử dụng trực tiếp?
4. Những thành phần hạ tầng nào có thể vô tình ghi lại URL callback?
5. Vì sao nên chuyển hướng đến URL sạch sau khi xử lý callback?
6. Cần ghi những trường nào để điều tra lỗi mà không lưu authorization code hoặc token?
7. Khi người dùng từ chối consent, vì sao ứng dụng không nên tự động lặp lại authorization request?

Khi xử lý callback lỗi, hãy xác minh giao dịch và issuer trước, phân loại mã lỗi, kết thúc giao dịch đúng một lần và chỉ hiển thị thông báo đã chuẩn hóa. Bảo vệ URL, log, trang callback và đường dẫn chuyển hướng giúp ứng dụng xử lý sự cố rõ ràng mà không biến phản hồi lỗi thành nguồn rò rỉ dữ liệu hoặc điểm tấn công.
