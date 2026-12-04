# Id_token_hint, state và post-logout redirect URI

Trong OpenID Connect (OIDC), RP-Initiated Logout cho phép ứng dụng (Relying Party, RP) yêu cầu OpenID Provider (OP) kết thúc phiên đăng nhập SSO của người dùng. RP thường điều hướng trình duyệt đến `end_session_endpoint` mà OP công bố. Ba tham số quan trọng giúp OP nhận diện phiên và giúp RP xử lý kết quả là `id_token_hint`, `state` và `post_logout_redirect_uri`.

Ba tham số này có vai trò riêng: `id_token_hint` giúp OP nhận diện phiên/chủ thể liên quan đến RP; `post_logout_redirect_uri` chỉ định nơi OP được phép đưa trình duyệt trở lại sau logout; `state` liên kết phản hồi logout với yêu cầu mà RP đã khởi tạo. Chúng không thay thế việc kết thúc phiên cục bộ, thu hồi token hoặc kiểm tra quyền truy cập API. Một quy trình logout an toàn cần xử lý cả phiên RP và phiên OP theo đúng trách nhiệm của từng bên.

## 1. RP-Initiated Logout và các phiên cần kết thúc

Trong OIDC, OP xác thực người dùng và có thể duy trì phiên SSO qua cookie phía OP. RP cũng thường tạo phiên cục bộ riêng sau khi xác minh ID token. Một người dùng có thể đăng nhập vào nhiều RP thông qua cùng OP; đăng xuất khỏi một RP không tự động có nghĩa mọi phiên ở các RP khác đã kết thúc.

Phân biệt các thành phần:

| Thành phần | Do ai quản lý? | Logout có ý nghĩa gì? |
|---|---|---|
| Phiên ứng dụng/RP | Ứng dụng hoặc backend của RP | Vô hiệu hóa session ID/cookie và trạng thái đăng nhập cục bộ. |
| Phiên SSO/OP | OpenID Provider | Yêu cầu OP kết thúc phiên đăng nhập SSO tương ứng. |
| Access token | Authorization server và resource server theo chính sách | Token có thể còn hiệu lực đến `exp` hoặc đến khi resource server nhận biết thu hồi. |
| Refresh token/grant | Authorization server | Có thể cần thu hồi riêng để ngăn cấp access token mới. |
| Phiên tại RP khác | Mỗi RP liên quan | Cần cơ chế logout liên kênh như Front-Channel Logout hoặc Back-Channel Logout nếu hệ thống hỗ trợ. |

RP-Initiated Logout là yêu cầu trình duyệt điều hướng đến OP để kết thúc phiên OP. Nó không tự đảm bảo mọi access token đã phát hành lập tức mất hiệu lực và cũng không tự xóa phiên cục bộ của RP. RP phải kết thúc phiên của chính mình, còn việc thu hồi token/grant và thông báo cho RP khác là các thao tác riêng.

## 2. Tìm đúng `end_session_endpoint`

RP cần sử dụng logout endpoint do OP công bố, thường thông qua OpenID Provider Configuration (Discovery metadata) tại thuộc tính `end_session_endpoint`. Thuộc tính này có thể không xuất hiện nếu OP không hỗ trợ RP-Initiated Logout.

Ví dụ metadata rút gọn:

```json
{
  "issuer": "https://id.example.com",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "jwks_uri": "https://id.example.com/jwks",
  "end_session_endpoint": "https://id.example.com/logout"
}
```

Các URL chỉ là ví dụ. RP phải lấy metadata từ issuer đã cấu hình và tin cậy, xác minh issuer khớp chính xác với cấu hình, sử dụng HTTPS và không suy đoán endpoint bằng cách nối chuỗi URL. Không nhận `end_session_endpoint` từ query parameter, trang web hoặc token chưa xác minh.

Nếu OP không công bố endpoint này, RP vẫn phải thực hiện logout cục bộ. Ứng dụng có thể thông báo rằng phiên tại ứng dụng đã kết thúc nhưng không thể yêu cầu OP logout theo cơ chế RP-Initiated Logout đã chuẩn hóa.

## 3. `id_token_hint`: gợi ý phiên và chủ thể tại OP

`id_token_hint` là ID token đã được OP phát hành trước đó cho RP. RP gửi token này trong logout request để OP có thêm thông tin nhận diện client, chủ thể và phiên đăng nhập cần kết thúc. Theo OIDC RP-Initiated Logout, việc gửi `id_token_hint` được khuyến nghị.

Ví dụ ID token rút gọn:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": "orders-web-client",
  "iat": 1796396400,
  "exp": 1796400000
}
```

OP có thể dùng các thông tin đã xác minh trong ID token để xác định RP và phiên OP liên quan. RP phải gửi ID token do đúng OP phát hành cho chính client của mình; không gửi access token, ID token của issuer khác hoặc một JWT bất kỳ thay thế.

### ID token hint có thể đã hết hạn

Một trường hợp thường gặp là ID token đã hết hạn khi người dùng bấm logout. OIDC RP-Initiated Logout khuyến nghị OP chấp nhận ID token hết hạn làm `id_token_hint` nếu token vẫn hợp lệ theo các quy tắc xác minh còn lại. Lý do là token được dùng làm gợi ý nhận diện phiên đã tồn tại, không phải để cấp quyền truy cập API hoặc chứng minh người dùng vừa xác thực.

Điều đó không có nghĩa OP được bỏ qua mọi kiểm tra. OP vẫn cần xác minh token thuộc issuer của mình, audience liên quan đến RP và các điều kiện cần thiết khác. Nếu hint thiếu, sai issuer, không nhận diện được client hoặc không phù hợp phiên, OP có thể yêu cầu xác nhận bổ sung hoặc xử lý theo chính sách logout của mình.

### Không dùng `id_token_hint` làm access token

ID token dành cho RP xác minh kết quả xác thực. Access token dành cho resource server truy cập API. Gửi ID token đến API hoặc dùng nó làm bearer credential là sai mục đích. `id_token_hint` chỉ được gửi đến logout endpoint của OP theo giao thức; không dùng nó để gọi UserInfo hoặc API nghiệp vụ.

### Bảo vệ ID token hint

Logout request thường điều hướng trình duyệt đến OP và có thể mang `id_token_hint` trong URL query. Vì vậy:

- Chỉ gửi qua HTTPS đến đúng `end_session_endpoint` của OP.
- Không ghi URL logout đầy đủ hoặc ID token vào log, analytics, crash report hay telemetry.
- Không chuyển URL chứa hint qua trang trung gian hoặc domain bên thứ ba.
- Hạn chế thời gian và nơi lưu ID token ở RP; xóa khỏi bộ nhớ/kho lưu khi không còn cần.
- Nếu OP hỗ trợ phương thức truyền khác, chỉ sử dụng theo tài liệu và metadata của OP; không tự giả định endpoint chấp nhận POST.

## 4. `post_logout_redirect_uri`: nơi quay về sau logout

`post_logout_redirect_uri` là URI mà OP có thể điều hướng trình duyệt trở lại sau khi hoàn tất logout. URI này phải được đăng ký trước với OP trong cấu hình client, thường dưới danh sách `post_logout_redirect_uris`.

Ví dụ URI đã đăng ký:

```text
https://app.example.com/oidc/logged-out
```

Logout request có thể chứa URI này để OP biết nơi chuyển trình duyệt sau khi kết thúc phiên. OP phải kiểm tra URI được đăng ký cho client tương ứng; RP cũng nên yêu cầu so khớp chính xác theo cấu hình đã đăng ký. Không cho phép URI tùy ý do người dùng gửi vào query parameter.

### Ngăn open redirect

Nếu RP cho phép người dùng chỉ định `post_logout_redirect_uri` hoặc một tham số `next` tùy ý, kẻ tấn công có thể lợi dụng luồng logout để chuyển người dùng đến trang phishing sau khi đăng xuất.

Các nguyên tắc bảo vệ:

- Chỉ dùng URI đã đăng ký trong client registration.
- Không dùng wildcard rộng hoặc cho phép mọi subdomain nếu không có yêu cầu rõ ràng.
- Không nối thêm host/path từ dữ liệu người dùng.
- Kiểm tra scheme, host, port và path theo chính sách đăng ký.
- Không chuyển tiếp `returnUrl` tùy ý qua callback logout.
- Với ứng dụng native, đăng ký redirect URI chính xác; ưu tiên Universal Links/App Links đã xác minh domain khi nền tảng hỗ trợ, và đánh giá nguy cơ custom scheme bị ứng dụng khác chiếm dụng.

Nếu RP không gửi `post_logout_redirect_uri`, OP có thể hiển thị trang logout mặc định hoặc xử lý theo trải nghiệm riêng. RP không nên giả định luôn có callback về ứng dụng.

## 5. `state`: liên kết phản hồi với logout request

`state` là giá trị opaque do RP tạo khi bắt đầu logout. OP không cần hiểu nội dung của nó; khi OP điều hướng về `post_logout_redirect_uri`, OP phải trả lại giá trị `state` nếu RP đã gửi.

RP nên tạo một giá trị ngẫu nhiên, khó đoán cho mỗi giao dịch logout và lưu bản ghi tương quan ở phía server hoặc trong cơ chế an toàn tương đương:

```text
logout_transaction
------------------
state_hash
rp_session_reference
created_at
expires_at
used_at
```

Khi callback về, RP cần:

1. Đọc `state` nhận được từ callback.
2. Tìm giao dịch logout đang chờ tương ứng.
3. So khớp chính xác với giá trị đã tạo và kiểm tra thời hạn.
4. Đánh dấu giao dịch đã sử dụng để chống replay.
5. Chỉ hiển thị kết quả/cập nhật giao diện sau khi kiểm tra hợp lệ.

Không dùng `state` làm nơi chứa thông tin cá nhân, access token, refresh token hoặc dữ liệu điều hướng tùy ý. Có thể dùng một định danh ngẫu nhiên để tra cứu trạng thái lưu phía server. `state` không phải ID token, không xác thực danh tính người dùng và không thay thế việc xóa phiên cục bộ.

### `state` và phòng vệ CSRF

Một callback logout không được coi là đáng tin chỉ vì trình duyệt đã quay lại từ OP. Nếu RP không kiểm tra state, kẻ tấn công có thể tạo hoặc phát lại callback không gắn với giao dịch logout do RP khởi tạo, dẫn đến trạng thái giao diện sai hoặc hành vi ngoài ý muốn.

Giá trị state cần có entropy cao, gắn với browser/session hoặc giao dịch cụ thể, có thời hạn ngắn và chỉ dùng một lần. Không chấp nhận state thiếu, sai hoặc đã dùng khi luồng yêu cầu có state. Nếu callback không hợp lệ, RP vẫn giữ trạng thái logout cục bộ đã thực hiện và hiển thị thông báo phù hợp; không khôi phục phiên chỉ vì callback thất bại.

`state` bảo vệ việc tương quan callback, nhưng không tự ngăn kẻ tấn công ép trình duyệt bắt đầu logout. Endpoint logout ở RP vẫn cần biện pháp chống CSRF phù hợp: chỉ khởi tạo từ thao tác người dùng có chủ đích, dùng POST cùng CSRF token hoặc cơ chế tương đương, cấu hình cookie `SameSite` phù hợp và tránh tự động logout chỉ vì một request GET từ trang ngoài.

## 6. Tạo RP-Initiated Logout request

Luồng thường bắt đầu khi người dùng chọn đăng xuất trong ứng dụng:

1. RP xác định phiên cục bộ hiện tại và ID token được gắn với phiên đó.
2. RP tạo `state` ngẫu nhiên, lưu giao dịch logout có thời hạn.
3. RP kết thúc phiên cục bộ: vô hiệu hóa session ID phía server, xóa cookie và xóa token khỏi nơi lưu theo chính sách.
4. Nếu OP có `end_session_endpoint`, RP điều hướng user-agent đến endpoint đó với `id_token_hint`, `post_logout_redirect_uri` đã đăng ký và `state`.
5. OP xác minh request, xác định phiên OP và kết thúc phiên theo chính sách.
6. Nếu có redirect URI hợp lệ, OP điều hướng trình duyệt về RP và trả lại `state`.
7. RP kiểm tra state, đánh dấu giao dịch hoàn tất và hiển thị trạng thái đã đăng xuất.

Ví dụ URL minh họa:

```text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN_PREVIOUSLY_ISSUED&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Flogged-out&
  state=RANDOM_ONE_TIME_STATE
```

Trong triển khai thực tế, tham số phải được URL-encode đúng cách và endpoint phải lấy từ metadata tin cậy. Không tự xây dựng URL từ host do người dùng cung cấp. Ví dụ trên chỉ minh họa cấu trúc, không phải endpoint có thật.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant U as User Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    U->>RP: Chọn Logout
    RP->>RP: Tạo state và lưu logout transaction
    RP->>RP: Vô hiệu hóa local session/cookie
    RP-->>U: Redirect đến end_session_endpoint
    U->>OP: Logout request (id_token_hint, post_logout_redirect_uri, state)
    OP->>OP: Xác minh hint và kết thúc OP session theo policy
    OP-->>U: Redirect về URI đã đăng ký, trả state
    U->>RP: Callback với state
    RP->>RP: Kiểm tra state và đánh dấu transaction đã dùng
    RP-->>U: Hiển thị đã đăng xuất
```

RP nên kết thúc phiên cục bộ trước khi điều hướng sang OP. Nếu OP không sẵn sàng, trình duyệt đóng giữa chừng hoặc callback không quay lại, người dùng vẫn phải được đăng xuất khỏi RP hiện tại.

## 7. OP xử lý hint, redirect và phản hồi như thế nào?

OP cần xác định RP và phiên liên quan bằng `id_token_hint` và/hoặc thông tin client được cung cấp theo hỗ trợ của OP. OP xác minh hint theo quy tắc của mình, kiểm tra `post_logout_redirect_uri` thuộc client tương ứng và áp dụng chính sách kết thúc phiên.

Các kết quả có thể xảy ra:

- **Hint và redirect hợp lệ:** OP kết thúc phiên SSO và chuyển trình duyệt đến URI đã đăng ký, kèm `state` nếu được gửi.
- **Không có hint hoặc không xác định được phiên:** OP có thể yêu cầu người dùng xác nhận, yêu cầu thông tin client theo chính sách hoặc hiển thị trang logout.
- **Redirect URI không được đăng ký:** OP phải từ chối redirect không hợp lệ; không chuyển người dùng đến URI tùy ý.
- **Không có `post_logout_redirect_uri`:** OP có thể hiển thị trang kết quả mặc định; RP không nên chờ callback.
- **OP không thể hoàn tất logout:** trải nghiệm lỗi phụ thuộc OP; RP vẫn giữ trạng thái đã logout cục bộ và không tự khôi phục session.

Một số OP hỗ trợ thêm `client_id` khi cần nhận diện client, đặc biệt khi không gửi `id_token_hint`. RP cần tuân theo tài liệu và yêu cầu của OP thay vì giả định mọi nhà cung cấp xử lý tham số giống nhau.

OP có thể kết thúc phiên SSO của chính mình nhưng không nhất thiết thu hồi mọi access token hoặc refresh token đã cấp. Nếu ứng dụng cần thu hồi token, RP phải dùng token revocation endpoint theo RFC 7009 hoặc cơ chế riêng được AS hỗ trợ.

## 8. Callback logout và xử lý trạng thái phía RP

Callback tại `post_logout_redirect_uri` không phải authorization callback và không mang một authorization code. Nó chỉ là điểm quay lại sau yêu cầu logout. RP không được tạo phiên đăng nhập mới dựa trên callback này.

Khi callback được nhận:

- Kiểm tra `state` nếu RP đã gửi state.
- Xác nhận giao dịch logout chưa hết hạn và chưa được sử dụng.
- Không chấp nhận callback để thay đổi tài khoản hiện tại nếu không có giao dịch logout tương ứng.
- Hiển thị trạng thái logout rõ ràng, không tiết lộ liệu OP còn giữ phiên ở RP khác.
- Giữ phiên cục bộ đã bị vô hiệu hóa; không tái tạo cookie từ ID token cũ.
- Xóa bản ghi giao dịch sau khi hoàn tất hoặc hết hạn.

Nếu callback bị thiếu hoặc state không hợp lệ, RP có thể hiển thị trang logout chung mà không coi callback là thành công đã được xác minh. Quan trọng là phiên cục bộ đã kết thúc từ trước; callback chỉ hoàn thiện trải nghiệm và tương quan giao dịch.

## 9. Logout không đồng nghĩa thu hồi token hoặc logout mọi RP

Ba hành động sau thường bị nhầm lẫn:

| Hành động | Tác động | Cơ chế liên quan |
|---|---|---|
| RP local logout | Kết thúc phiên ở ứng dụng hiện tại. | Vô hiệu hóa session/cookie tại RP. |
| OP SSO logout | Yêu cầu OP kết thúc phiên đăng nhập SSO. | RP-Initiated Logout và `end_session_endpoint`. |
| Token/grant revocation | Ngăn sử dụng token hoặc cấp token mới theo chính sách. | OAuth Token Revocation endpoint, ví dụ RFC 7009. |
| Logout tại nhiều RP | Thông báo các RP khác kết thúc phiên liên quan. | Front-Channel Logout hoặc Back-Channel Logout nếu OP/RP hỗ trợ. |

Ví dụ, RP có thể xóa cookie cục bộ nhưng refresh token vẫn còn hợp lệ tại AS. Một tiến trình nền có token đó có thể tiếp tục xin access token nếu grant chưa bị thu hồi. Ngược lại, thu hồi refresh token không nhất thiết khiến access token JWT đã phát hành lập tức bị mọi RS từ chối nếu RS chỉ xác minh chữ ký và `exp`.

Nếu yêu cầu logout phải chấm dứt cả khả năng truy cập API, cần thiết kế token lifetime ngắn, revocation/introspection, trạng thái grant hoặc sự kiện thu hồi. Nếu yêu cầu logout mọi ứng dụng đã đăng nhập qua OP, cần hỗ trợ logout liên kênh và xử lý logout token/sự kiện ở từng RP. Không giả định RP-Initiated Logout tự thực hiện tất cả các việc này.

## 10. Lỗi thường gặp và checklist triển khai

Các lỗi cần tránh:

- Không gửi `id_token_hint` trong khi OP cần nó để nhận diện phiên, dẫn đến logout không đúng phiên hoặc yêu cầu xác nhận bổ sung.
- Gửi access token thay cho ID token hint.
- Dùng ID token từ issuer/client khác hoặc lấy hint từ nguồn chưa xác minh.
- Coi ID token hint hết hạn là luôn vô hiệu, dù OIDC cho phép OP chấp nhận hint hết hạn nếu các kiểm tra khác hợp lệ.
- Dùng `post_logout_redirect_uri` do người dùng nhập hoặc cho phép wildcard gây open redirect.
- Không đăng ký URI trước với OP hoặc so khớp redirect quá lỏng.
- Bỏ qua `state`, chấp nhận callback không gắn với giao dịch logout hoặc cho phép replay.
- Chỉ logout OP mà không xóa phiên cục bộ; hoặc chỉ xóa phiên cục bộ nhưng tuyên bố mọi token đã bị thu hồi.
- Dùng `state` để chứa token hoặc dữ liệu nhạy cảm.
- Khôi phục phiên cục bộ khi callback logout thất bại.

Trước khi triển khai, hãy xác nhận:

1. RP lấy `end_session_endpoint` từ metadata của issuer đã tin cậy và xử lý trường hợp endpoint không được công bố.
2. `id_token_hint` là ID token do đúng OP phát hành cho đúng RP; không dùng access token hoặc JWT bất kỳ.
3. OP được phép xử lý hint hết hạn theo OIDC nếu các điều kiện xác minh còn lại hợp lệ.
4. `post_logout_redirect_uri` đã đăng ký với OP, được kiểm tra chính xác và không thể bị thay bằng URI do người dùng kiểm soát.
5. `state` ngẫu nhiên, có thời hạn, gắn với giao dịch logout và được kiểm tra một lần khi callback.
6. Phiên cục bộ được vô hiệu hóa trước khi điều hướng sang OP.
7. Nếu không có redirect URI hoặc callback không quay lại, RP vẫn ở trạng thái logout.
8. Logout OP, local logout, token revocation và logout liên kênh được mô hình hóa thành các hành động riêng.
9. ID token hint và URL logout không xuất hiện trong log, analytics, URL trung gian hoặc telemetry không cần thiết.
10. Có kiểm thử state sai/replay, redirect URI không đăng ký, hint sai issuer/audience, OP không sẵn sàng và token còn hiệu lực sau logout.

`id_token_hint` giúp OP nhận diện phiên/chủ thể liên quan, `post_logout_redirect_uri` giới hạn nơi trình duyệt được quay về, còn `state` giúp RP xác minh callback thuộc giao dịch do mình khởi tạo. Khi ba tham số được dùng đúng và phiên cục bộ được kết thúc độc lập, RP có thể phối hợp logout với OP mà không tạo open redirect, callback giả hoặc hiểu nhầm rằng logout đã tự thu hồi mọi token và phiên ở các hệ thống khác.
