# RP-Initiated Logout và end-session endpoint

## Mục tiêu bài học

Sau bài học, người học có thể mô tả luồng RP-Initiated Logout trong OpenID Connect (OIDC); tìm `end_session_endpoint` từ metadata của OpenID Provider đáng tin cậy; xây dựng logout request với `id_token_hint`, `post_logout_redirect_uri` và `state`; xác minh phản hồi sau logout; đồng thời phân biệt đăng xuất phiên cục bộ, phiên SSO tại provider và thu hồi token.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## RP-Initiated Logout là gì?

Trong OIDC, Relying Party (RP) là ứng dụng dựa vào OpenID Provider (OP) để xác thực người dùng. Sau khi đăng nhập, RP thường duy trì một phiên cục bộ riêng. OP cũng có thể duy trì phiên SSO trong trình duyệt để người dùng đăng nhập một lần và truy cập nhiều ứng dụng.

**RP-Initiated Logout** là cơ chế để RP yêu cầu OP kết thúc phiên đăng nhập liên quan đến người dùng tại OP. RP điều hướng user agent đến endpoint đăng xuất của OP, thường được công bố trong metadata dưới tên `end_session_endpoint`. OP xử lý yêu cầu, có thể kết thúc phiên SSO và sau đó chuyển user agent về địa chỉ đã đăng ký nếu RP cung cấp `post_logout_redirect_uri` hợp lệ.

RP-Initiated Logout không tự động đồng nghĩa với tất cả hành động sau:

- Hủy phiên cục bộ của RP.
- Đăng xuất người dùng khỏi mọi ứng dụng đã đăng nhập qua OP.
- Thu hồi access token hoặc refresh token đã cấp.
- Xóa dữ liệu người dùng hoặc tài khoản tại OP.

Đây là các vòng đời khác nhau và cần được phối hợp theo chính sách của hệ thống. RP phải tự hủy phiên cục bộ của mình; OP quản lý phiên SSO của OP; việc thu hồi token cần dùng cơ chế revocation phù hợp.

## Các bên tham gia và luồng tổng quát

- **RP:** ứng dụng đã đăng nhập người dùng bằng OIDC và muốn khởi tạo logout.
- **OP:** nhà cung cấp danh tính đã phát hành ID token và duy trì phiên SSO nếu có.
- **User Agent:** trình duyệt hoặc user agent mà người dùng sử dụng để điều hướng giữa RP và OP.
- **End-session endpoint:** endpoint của OP nhận logout request.
- **Post-logout redirect URI:** callback đã đăng ký để OP chuyển người dùng về RP sau khi xử lý logout.

Luồng điển hình:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant S as Session Store của RP
    U->>RP: Chọn Đăng xuất
    RP->>S: Vô hiệu hóa phiên cục bộ
    RP-->>B: Điều hướng đến end_session_endpoint
    B->>OP: Logout request với id_token_hint, state và redirect URI
    OP->>OP: Xác định phiên và xử lý đăng xuất
    OP-->>B: Điều hướng về post_logout_redirect_uri kèm state
    B->>RP: Gọi callback logout
    RP->>RP: Kiểm tra state và hoàn tất giao dịch
    RP-->>B: Hiển thị trạng thái đã đăng xuất
```

Thứ tự quan trọng là RP phải vô hiệu hóa phiên cục bộ của mình. Nếu OP không truy cập được hoặc user agent đóng trang giữa chừng, người dùng vẫn phải được đăng xuất khỏi RP hiện tại.

## Tìm `end_session_endpoint` từ Discovery metadata

RP không nên tự đoán URL đăng xuất bằng cách ghép đường dẫn như `/logout` hoặc `/end-session`. OIDC Discovery có thể công bố endpoint trong metadata của OP qua trường `end_session_endpoint`.

Ví dụ metadata minh họa:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "jwks_uri": "https://identity.example.com/jwks",
  "end_session_endpoint": "https://identity.example.com/logout"
}
```

Trước khi sử dụng endpoint, RP cần:

1. Bắt đầu từ issuer đã được cấu hình hoặc đăng ký rõ ràng.
2. Lấy metadata từ Discovery endpoint tương ứng qua HTTPS.
3. Kiểm tra trường `issuer` trong metadata khớp chính xác issuer mà RP tin cậy.
4. Đọc `end_session_endpoint` từ metadata đã xác minh.
5. Kiểm tra endpoint dùng HTTPS và thuộc cấu hình của đúng OP.
6. Lưu cấu hình theo issuer/client; không nhận endpoint tùy ý từ query parameter hoặc dữ liệu do người dùng kiểm soát.

`end_session_endpoint` là metadata tùy chọn. Nếu OP không công bố endpoint này, RP không thể giả định rằng OP hỗ trợ RP-Initiated Logout theo cách chuẩn. Khi đó, RP vẫn hủy phiên cục bộ và có thể hiển thị hướng dẫn hoặc dùng cơ chế logout riêng đã được OP công bố.

## Các tham số trong logout request

RP điều hướng user agent đến `end_session_endpoint` với các tham số được hỗ trợ. Những tham số chính gồm:

| Tham số | Mục đích | Lưu ý |
|---|---|---|
| `id_token_hint` | ID token đã được OP phát hành, dùng làm gợi ý để OP nhận diện RP và phiên người dùng liên quan. | Được khuyến nghị gửi khi RP có ID token hợp lệ từ phiên hiện tại. Không dùng access token thay thế. |
| `post_logout_redirect_uri` | Địa chỉ RP muốn user agent quay về sau khi OP xử lý logout. | Phải được đăng ký trước với OP và khớp chính xác theo quy tắc đăng ký. |
| `state` | Giá trị RP dùng liên kết logout request với callback sau logout. | Nên ngẫu nhiên, khó đoán, dùng một lần và gắn với giao dịch logout cụ thể. |
| `client_id` | Định danh RP tại OP. | Có thể được dùng khi không gửi `id_token_hint`; nếu gửi cùng ID token hint thì phải nhất quán với client/audience liên quan. |
| `logout_hint` | Gợi ý để OP xác định phiên hoặc người dùng cần đăng xuất. | Là gợi ý, không phải bằng chứng xác thực độc lập. |
| `ui_locales` | Gợi ý ngôn ngữ giao diện logout của OP. | Dùng mã locale phù hợp; OP có thể bỏ qua nếu không hỗ trợ. |

Không phải mọi request đều cần tất cả tham số. RP nên gửi `id_token_hint` và `post_logout_redirect_uri` đã đăng ký, kèm `state` để bảo vệ callback. Nếu không có ID token hint, RP nên gửi `client_id` để OP biết client nào đang yêu cầu logout.

## `id_token_hint` dùng để làm gì?

`id_token_hint` là ID token đã được OP phát hành cho RP. RP gửi nó để OP có thêm thông tin xác định phiên đăng nhập liên quan đến client và chủ thể. OP có thể dùng các claim như issuer, subject, audience và session identifier nếu có để xác định ngữ cảnh logout.

Các nguyên tắc:

- Dùng ID token thuộc phiên RP hiện tại và đã được xác minh khi nhận.
- Không dùng access token, refresh token, authorization code hoặc session ID cục bộ thay cho `id_token_hint`.
- Không tự tạo hoặc chỉnh sửa claim trong ID token.
- Không dùng ID token của một issuer/client khác.
- Không coi việc gửi ID token hint là bằng chứng người dùng vừa xác thực lại.

OIDC RP-Initiated Logout khuyến nghị OP chấp nhận ID token hint đã phát hành trước đó ngay cả khi token đã hết hạn, miễn là OP có thể xác minh tính hợp lệ và xác định ngữ cảnh phù hợp. Điều này hữu ích vì người dùng có thể logout sau thời điểm ID token hết hạn. Tuy nhiên, hành vi cụ thể vẫn theo đặc tả và chính sách OP; RP không được dùng một ID token hết hạn để tạo phiên đăng nhập mới hoặc xác thực một request API.

ID token hint có thể chứa thông tin định danh và là dữ liệu nhạy cảm. Khi gửi qua user agent, RP cần hạn chế log URL/request, dùng POST nếu OP hỗ trợ phương thức đó và tránh đưa token vào telemetry hoặc lịch sử điều hướng có thể truy cập rộng.

## `post_logout_redirect_uri` phải được đăng ký trước

RP chỉ được yêu cầu OP chuyển user agent đến một địa chỉ đã đăng ký cho client. OP phải kiểm tra URI này theo danh sách `post_logout_redirect_uris` hoặc cơ chế đăng ký tương ứng. Không dùng redirect URI do người dùng tùy ý nhập.

Ví dụ URI đã đăng ký:

```text
https://portal.example.com/oidc/logout/callback
```

Ví dụ request không an toàn:

```text
post_logout_redirect_uri=https://attacker.example/collect
```

Nếu OP chấp nhận redirect tùy ý, kẻ tấn công có thể lợi dụng logout endpoint để chuyển người dùng đến trang phishing hoặc thu thập thông tin. RP phải đăng ký URI callback cố định, dùng HTTPS trong môi trường thực tế và không xây dựng redirect URI từ input không tin cậy.

Nếu URI không được đăng ký hoặc không khớp, OP có thể từ chối redirect hoặc hiển thị trang kết thúc do OP quản lý. RP không được cố gắng vượt qua kiểm tra bằng cách thay đổi host, scheme, port, path hoặc thêm URI tùy ý.

## `state` và kiểm tra callback sau logout

RP nên tạo `state` ngẫu nhiên cho mỗi logout transaction, lưu liên kết với giao dịch đang chờ và gửi trong logout request. Nếu OP chuyển người dùng về RP, giá trị `state` được trả lại để RP đối chiếu.

Quy trình kiểm tra:

1. Sinh state bằng nguồn ngẫu nhiên an toàn.
2. Lưu state cùng transaction reference, thời điểm tạo và redirect URI dự kiến.
3. Gửi state đến end-session endpoint.
4. Khi callback đến, kiểm tra state có tồn tại, đúng giao dịch, chưa hết hạn và chưa được sử dụng.
5. Đánh dấu state đã dùng rồi xóa transaction tạm.
6. Chỉ hiển thị trang hoàn tất logout sau khi callback hợp lệ.

Không chấp nhận callback chỉ vì URL có đường dẫn đúng. Không dùng `state` cố định hoặc tái sử dụng giữa nhiều lần logout. Nếu state không khớp, RP phải xử lý như callback không đáng tin cậy; không dùng dữ liệu trong callback để chuyển hướng hoặc thay đổi trạng thái phiên khác.

State giúp liên kết phản hồi với request đã khởi tạo và giảm nguy cơ callback giả mạo. Nó không thay thế bảo vệ CSRF cho endpoint logout cục bộ của RP.

## GET hay POST khi gửi logout request?

RP có thể sử dụng phương thức truyền tham số mà OP hỗ trợ. Với GET, các tham số được đặt trong query string của `end_session_endpoint`. Với POST, các tham số được gửi trong form body nếu OP hỗ trợ.

Ví dụ GET minh họa:

```http
GET /logout?id_token_hint=ID_TOKEN_VALUE&post_logout_redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Flogout%2Fcallback&state=RANDOM_STATE HTTP/1.1
Host: identity.example.com
```

Ví dụ POST minh họa:

```http
POST /logout HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

id_token_hint=ID_TOKEN_VALUE&post_logout_redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Flogout%2Fcallback&state=RANDOM_STATE
```

GET đơn giản cho điều hướng trình duyệt nhưng có thể làm tham số xuất hiện trong URL log, browser history hoặc hệ thống giám sát. POST có thể giảm một số rủi ro lộ dữ liệu qua URL, nhưng không tự động bảo vệ khỏi log body hoặc script trên trang. Chọn phương thức được OP hỗ trợ và cấu hình log redaction cho cả query lẫn body.

## Trình tự logout an toàn tại RP

Khi người dùng chủ động chọn logout, RP nên thực hiện các bước sau:

1. Xác định phiên cục bộ hiện tại và kiểm tra yêu cầu logout có được khởi tạo hợp lệ, có biện pháp chống CSRF phù hợp.
2. Lấy issuer và ID token hint gắn với phiên hiện tại từ kho lưu trữ server-side.
3. Tạo state mới và lưu logout transaction độc lập với phiên sắp bị hủy.
4. Vô hiệu hóa phiên cục bộ trong session store và xóa cookie phiên bằng đúng phạm vi cookie đã tạo.
5. Tạo URL/form điều hướng đến `end_session_endpoint` từ metadata đã xác minh.
6. Gửi `id_token_hint`, `post_logout_redirect_uri` đã đăng ký, `state` và các tham số cần thiết.
7. Khi OP redirect về, xác minh state và hoàn tất giao dịch.
8. Hiển thị kết quả logout. Nếu OP không truy cập được, RP vẫn giữ trạng thái local logout thành công và thông báo rằng phiên SSO của provider có thể chưa kết thúc.

Không chờ OP xác nhận mới hủy local session. Nếu trình duyệt đóng hoặc mạng bị ngắt giữa chừng, RP hiện tại vẫn phải không còn phiên đăng nhập.

## Local logout, OP logout và token revocation khác nhau

| Hoạt động | Phạm vi | Điều xảy ra |
|---|---|---|
| Local RP logout | Một ứng dụng/RP | RP vô hiệu hóa session ID và cookie cục bộ. |
| RP-Initiated Logout | Phiên liên quan tại OP | RP yêu cầu OP kết thúc phiên SSO theo ngữ cảnh của RP. |
| Logout notification giữa OP và RP khác | Các RP có hỗ trợ cơ chế tương ứng | OP có thể thông báo để RP khác kết thúc phiên, ví dụ qua Front-Channel Logout hoặc Back-Channel Logout. |
| Token revocation | Access token/refresh token hoặc grant theo hỗ trợ | Authorization server xử lý thu hồi credential/token; resource server phải có cơ chế nhận biết trạng thái thu hồi. |

RP-Initiated Logout không bảo đảm mọi RP khác lập tức đăng xuất. Muốn phối hợp logout giữa nhiều RP, OP và RP phải hỗ trợ các cơ chế logout tương ứng, đồng thời RP cần xử lý notification đúng cách.

Logout cũng không mặc nhiên thu hồi refresh token hoặc access token. Nếu chính sách yêu cầu chấm dứt quyền API, RP cần gọi revocation endpoint được công bố/đăng ký theo cơ chế OAuth phù hợp. Access token dạng JWT tự chứa có thể tiếp tục được resource server chấp nhận đến khi hết hạn nếu API không kiểm tra trạng thái thu hồi hoặc không có cơ chế chặn khác.

## Xử lý khi OP không hỗ trợ hoặc logout thất bại

RP cần chuẩn bị cho các tình huống:

- Không có `end_session_endpoint` trong metadata.
- OP từ chối `id_token_hint` hoặc `client_id` không khớp.
- `post_logout_redirect_uri` chưa đăng ký hoặc không hợp lệ.
- User agent không hoàn tất điều hướng.
- Mạng lỗi hoặc OP tạm thời không sẵn sàng.
- Người dùng đóng trình duyệt trước khi callback quay về.

Trong mọi trường hợp, RP không khôi phục local session đã hủy chỉ vì OP logout thất bại. Có thể hiển thị thông báo rằng ứng dụng hiện tại đã đăng xuất nhưng phiên SSO tại provider có thể vẫn còn. Nếu người dùng đăng nhập lại và OP vẫn còn SSO session, OP có thể xác thực mà không hỏi lại mật khẩu; đây là hành vi riêng của OP và chính sách xác thực.

Nếu request logout bị từ chối do tham số không hợp lệ, RP cần ghi nhận mã lỗi và correlation ID an toàn, không ghi ID token hint hoặc state nhạy cảm. Không tự chuyển hướng đến một endpoint khác do response không tin cậy chỉ định.

## Bảo vệ endpoint logout của RP khỏi CSRF và open redirect

Logout là một hành động thay đổi trạng thái phiên. Nếu endpoint local logout chỉ dùng GET mà không có biện pháp kiểm soát, trang bên ngoài có thể khiến trình duyệt người dùng gửi request logout ngoài ý muốn. Đây thường là logout CSRF: gây phiền hoặc gián đoạn phiên, đôi khi kết hợp với tấn công khác.

Biện pháp phù hợp:

- Khởi tạo logout từ thao tác người dùng rõ ràng.
- Dùng POST và CSRF token hoặc cơ chế bảo vệ tương đương cho endpoint thay đổi trạng thái.
- Cấu hình cookie `SameSite` phù hợp; không xem đây là lớp bảo vệ duy nhất.
- Không cho phép callback URI tùy ý hoặc redirect đến URL lấy từ request parameter không tin cậy.
- Chỉ redirect đến URI callback đã đăng ký và kiểm tra state trước khi hoàn tất.
- Không đưa token hoặc session ID vào URL.

OP cũng phải áp dụng quy tắc kiểm tra redirect URI đã đăng ký. RP không nên dựa vào việc OP kiểm tra redirect để bỏ qua bảo vệ tại chính ứng dụng của mình.

## Ví dụ: cổng nhân viên đăng xuất khỏi OP

Một cổng nhân viên dùng OIDC để đăng nhập. Khi người dùng chọn “Đăng xuất”, backend lấy ID token đã lưu cho phiên hiện tại, tạo `state` ngẫu nhiên và lưu transaction. Backend hủy local session trong session store, xóa cookie `__Host-...` và chuyển trình duyệt đến `end_session_endpoint` lấy từ metadata của OP.

Logout request chứa `id_token_hint`, `post_logout_redirect_uri` đã đăng ký và `state`. OP xác định phiên liên quan, xử lý logout và chuyển trình duyệt về callback của cổng nhân viên. Backend kiểm tra state với transaction đã lưu, đánh dấu transaction hoàn tất rồi hiển thị trang đã đăng xuất.

Nếu người dùng mở lại cổng nhân viên, RP không còn local session. RP có thể khởi động authorization flow mới. Nếu OP vẫn duy trì SSO session vì logout không hoàn tất hoặc chính sách không kết thúc phiên đó, OP có thể đăng nhập người dùng lại mà không yêu cầu nhập mật khẩu. Điều này không có nghĩa local logout trước đó thất bại.

## Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Chỉ xóa cookie mà không hủy session phía server | Bản sao cookie vẫn có thể truy cập phiên. | Vô hiệu hóa session store rồi xóa cookie. |
| Chờ OP logout thành công mới hủy local session | Mạng lỗi có thể khiến người dùng vẫn đăng nhập tại RP. | Hủy local session trước khi điều hướng đến OP. |
| Tự đoán URL logout | Có thể gọi nhầm endpoint hoặc endpoint không đáng tin cậy. | Dùng `end_session_endpoint` từ metadata của issuer đã xác minh. |
| Dùng access token thay `id_token_hint` | Sai loại credential và không cung cấp ngữ cảnh ID token theo OIDC. | Dùng ID token gắn với phiên hiện tại. |
| Redirect đến URL do người dùng nhập | Có thể tạo open redirect/phishing. | Chỉ dùng `post_logout_redirect_uri` đã đăng ký. |
| Không kiểm tra `state` callback | Có thể chấp nhận callback logout giả mạo hoặc nhầm giao dịch. | Tạo state ngẫu nhiên, dùng một lần và xác minh callback. |
| Ghi `id_token_hint` vào log | Lộ token và thông tin định danh. | Redact query/body và hạn chế log dữ liệu nhạy cảm. |
| Cho rằng OP logout sẽ đăng xuất mọi RP | Phiên ở ứng dụng khác có thể vẫn hoạt động. | Dùng Front-Channel/Back-Channel Logout nếu cần và được hỗ trợ. |
| Cho rằng logout tự thu hồi mọi token | API có thể vẫn chấp nhận access token còn hạn. | Thực hiện token revocation riêng khi cần và thiết kế kiểm tra trạng thái. |
| Dùng GET logout không có CSRF protection | Trang ngoài có thể ép người dùng đăng xuất. | Bảo vệ endpoint local logout bằng POST/CSRF hoặc cơ chế tương đương. |

## Checklist triển khai RP-Initiated Logout

- RP có lưu issuer và ID token hint gắn với phiên hiện tại một cách an toàn không?
- `end_session_endpoint` có được lấy từ metadata của issuer đáng tin cậy không?
- Metadata có được kiểm tra `issuer` và endpoint HTTPS không?
- RP có vô hiệu hóa local session trước khi điều hướng đến OP không?
- Logout request có dùng `id_token_hint` đúng phiên và đúng client không?
- `post_logout_redirect_uri` có được đăng ký trước và khớp chính xác không?
- `state` có ngẫu nhiên, gắn với transaction, hết hạn và chỉ dùng một lần không?
- Callback có kiểm tra state trước khi hiển thị trạng thái hoàn tất không?
- Request/logout callback có được bảo vệ khỏi CSRF và open redirect không?
- Query string, body, log và telemetry có được che token nhạy cảm không?
- Ứng dụng có phân biệt local logout, OP SSO logout và token revocation không?
- Khi OP không sẵn sàng, local session có vẫn bị hủy không?
- Nếu cần đăng xuất nhiều RP, hệ thống có cơ chế Front-Channel/Back-Channel Logout phù hợp không?
- Access/refresh token có được thu hồi riêng nếu chính sách yêu cầu không?

## Tự kiểm tra

1. RP-Initiated Logout giải quyết phần nào của vòng đời đăng xuất OIDC?
2. RP tìm `end_session_endpoint` từ đâu và cần xác minh những thông tin nào?
3. `id_token_hint` giúp OP điều gì? Vì sao không dùng access token thay thế?
4. Vì sao `post_logout_redirect_uri` phải được đăng ký trước với OP?
5. `state` trong logout request được dùng thế nào và RP phải kiểm tra gì khi callback quay về?
6. Vì sao RP nên hủy local session trước khi điều hướng đến OP?
7. Local logout, OP SSO logout và token revocation khác nhau ra sao?
8. Nếu OP logout thất bại hoặc user agent bị đóng, RP nên duy trì trạng thái nào?
9. Những biện pháp nào giúp bảo vệ endpoint logout khỏi CSRF và open redirect?
10. Vì sao RP-Initiated Logout không bảo đảm mọi ứng dụng đã đăng nhập qua OP đều lập tức đăng xuất?

RP-Initiated Logout là cách RP yêu cầu OP kết thúc phiên SSO liên quan thông qua `end_session_endpoint` đã được khám phá và xác minh. RP vẫn phải tự hủy phiên cục bộ, bảo vệ callback bằng `state`, chỉ dùng redirect URI đã đăng ký và xử lý token revocation như một nhiệm vụ riêng khi cần. Phân biệt rõ các vòng đời này giúp ứng dụng đăng xuất đáng tin cậy ngay cả khi OP hoặc mạng gặp sự cố.
