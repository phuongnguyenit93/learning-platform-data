# Đăng ký redirect URI và post-logout redirect URI

Trong OAuth 2.0 và OpenID Connect (OIDC), redirect URI xác định nơi authorization server được phép chuyển trình duyệt hoặc user agent của người dùng trở về sau một bước ủy quyền. Với OIDC, post-logout redirect URI xác định nơi OpenID Provider được phép đưa người dùng trở về sau khi xử lý yêu cầu đăng xuất. Hai địa chỉ này là một phần của cấu hình tin cậy dành cho từng client.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, việc đăng ký và kiểm tra đúng các URI giúp bảo vệ luồng Authorization Code, PKCE, phiên đăng nhập và đăng xuất trên ứng dụng web, mobile và dịch vụ. Các nguyên tắc dưới đây áp dụng độc lập với ngôn ngữ lập trình hoặc framework.

## 1. Redirect URI là gì?

`redirect_uri` là endpoint mà authorization server (AS) chuyển phản hồi ủy quyền về sau khi người dùng hoàn tất hoặc từ chối yêu cầu. Trong Authorization Code Flow, nếu người dùng chấp thuận, phản hồi thường chứa authorization code và `state`; nếu yêu cầu bị từ chối, phản hồi có thông tin lỗi. Client nhận code tại endpoint này rồi gửi code đến token endpoint để đổi lấy token.

Ví dụ một ứng dụng web đăng ký callback:

```text
https://shop.example.com/oauth/callback
```

Khi client gửi yêu cầu authorize, nó cung cấp `redirect_uri` đã đăng ký. AS kiểm tra địa chỉ này trước khi chuyển phản hồi về. Nếu người dùng chấp thuận, trình duyệt được chuyển đến callback cùng authorization code. Callback cần kiểm tra `state`, xử lý phản hồi đúng với phiên yêu cầu đã khởi tạo và hoàn tất bước đổi code theo quy tắc OAuth.

Redirect URI không phải là URL tùy ý để client đưa vào mỗi lần đăng nhập. AS cần biết trước những địa chỉ mà client được phép nhận phản hồi. Danh sách này thường được cấu hình trong trang quản trị của nhà cung cấp danh tính hoặc khai báo qua cơ chế Dynamic Client Registration.

## 2. Đăng ký redirect URI cho client

Khi đăng ký client, thuộc tính `redirect_uris` chứa danh sách endpoint nhận phản hồi ủy quyền. Ví dụ metadata đăng ký cho ứng dụng web:

```json
{
  "client_name": "Shop Web",
  "redirect_uris": [
    "https://shop.example.com/oauth/callback",
    "https://admin.example.com/oidc/callback"
  ]
}
```

Đây là ví dụ cấu hình minh họa. Nhà cung cấp có thể dùng giao diện quản trị hoặc API đăng ký với cách biểu diễn tương ứng. Mỗi URI cần trỏ đến endpoint do ứng dụng kiểm soát và được cấu hình riêng cho đúng client.

Khi xử lý yêu cầu authorize, AS phải đối chiếu URI được gửi với danh sách đã đăng ký. Hướng dẫn bảo mật OAuth hiện hành yêu cầu so khớp chính xác chuỗi redirect URI, ngoại trừ ngoại lệ cổng động dành cho loopback redirect URI của ứng dụng native. Không nên tự chuẩn hóa URI, bỏ qua dấu `/` cuối, chấp nhận wildcard hoặc coi các đường dẫn gần giống là tương đương.

Ví dụ, nếu client đã đăng ký:

```text
https://shop.example.com/oauth/callback
```

thì các địa chỉ sau không phải cùng một giá trị đã đăng ký:

```text
https://shop.example.com/oauth/callback/
https://shop.example.com/oauth/other-callback
http://shop.example.com/oauth/callback
https://shop.example.com:8443/oauth/callback
```

Khác biệt về scheme, host, port hoặc path có thể khiến AS từ chối yêu cầu. Vì vậy, client cần gửi đúng URI đã cấu hình. Nếu `redirect_uri` được gửi trong yêu cầu authorize, client cũng phải dùng cùng giá trị đó trong yêu cầu đổi authorization code tại token endpoint theo quy tắc OAuth 2.0.

### Chọn URI theo loại ứng dụng

| Loại client | Dạng URI thường dùng | Lưu ý bảo mật |
| --- | --- | --- |
| Web server-side | `https://app.example.com/oauth/callback` | Dùng HTTPS trong môi trường triển khai; endpoint phải do ứng dụng kiểm soát. |
| SPA chạy trong trình duyệt | Callback HTTPS của origin ứng dụng hoặc một endpoint chuyên dụng | Client chạy trong trình duyệt là public client; dùng Authorization Code + PKCE và không dựa vào client secret được nhúng trong mã frontend. |
| Mobile app | Claimed HTTPS URI (Universal Links/App Links) hoặc custom scheme riêng của ứng dụng | Ưu tiên liên kết HTTPS đã xác minh quyền sở hữu domain. Nếu dùng custom scheme, chọn scheme có tính duy nhất; dùng trình duyệt hệ thống và PKCE. |
| Desktop app | Loopback URI trên `localhost` hoặc địa chỉ loopback IP | Có thể dùng cổng động cho mỗi lần chạy; AS cần áp dụng ngoại lệ loopback dành cho native app thay vì yêu cầu cố định một cổng. |

Ứng dụng native là public client vì không thể giữ bí mật chung trong bản cài đặt trên thiết bị người dùng. RFC 8252 khuyến nghị dùng external user-agent, chẳng hạn trình duyệt hệ thống, và Authorization Code với PKCE. Với custom URI scheme, nên dùng scheme dựa trên tên miền ngược do tổ chức kiểm soát để giảm nguy cơ trùng hoặc bị ứng dụng khác chiếm dụng. Với loopback redirect, chỉ lắng nghe trên giao diện loopback và chỉ trong khoảng thời gian cần thiết để nhận phản hồi.

## 3. Vì sao phải đối sánh redirect URI chính xác?

Authorization code được gửi qua user agent. Nếu AS chuyển code đến một địa chỉ do kẻ tấn công kiểm soát, kẻ tấn công có thể tìm cách lấy code và đổi code lấy token. PKCE giúp ngăn một bên chỉ đánh cắp code sử dụng được code nếu không có `code_verifier`, nhưng PKCE không phải lý do để chấp nhận redirect URI tùy ý.

Đối sánh chính xác hạn chế các kiểu tấn công như:

- **Open redirect:** một endpoint được đăng ký nhận phản hồi lại chuyển tiếp người dùng đến URL bất kỳ do tham số đầu vào chỉ định. Kẻ tấn công có thể lợi dụng endpoint tin cậy này để đưa phản hồi hoặc code sang nơi khác.
- **Đăng ký wildcard quá rộng:** nếu chấp nhận `https://*.example.com/callback`, một subdomain bị chiếm quyền hoặc cấu hình yếu có thể trở thành điểm nhận phản hồi ngoài dự kiến.
- **URI gần giống hoặc bị biến đổi:** việc tự bỏ dấu `/`, bỏ port hay thay đổi encoding có thể khiến AS chấp nhận một endpoint khác với endpoint mà chủ client đã đăng ký.
- **Dùng chung callback giữa nhiều client mà thiếu kiểm tra:** một phản hồi có thể bị gửi nhầm ứng dụng hoặc nhầm môi trường nếu cấu hình và kiểm tra client không chặt chẽ.

Callback nên xử lý phản hồi OAuth/OIDC rồi chuyển người dùng đến một trang nội bộ đã xác định. Tránh xây dựng callback như một dịch vụ chuyển hướng tổng quát nhận `return_to`, `next` hoặc `url` từ dữ liệu không tin cậy. Nếu ứng dụng cần quay về trang ban đầu, hãy lưu đích đến trong trạng thái phiên phía client và chỉ cho phép các đường dẫn nội bộ đã kiểm soát.

`state` liên kết phản hồi authorize với yêu cầu đã khởi tạo và giúp chống CSRF. PKCE ràng buộc authorization code với client đã tạo `code_verifier`. Hai cơ chế bổ trợ cho nhau và không thay thế việc đăng ký redirect URI đúng.

## 4. Post-logout redirect URI trong OpenID Connect

Đăng xuất khỏi ứng dụng và đăng xuất khỏi phiên Single Sign-On tại OpenID Provider là hai thao tác có liên quan nhưng không đồng nhất. Ứng dụng có thể xóa phiên cục bộ của mình; nếu muốn kết thúc phiên tại OP, ứng dụng có thể khởi tạo RP-Initiated Logout theo OIDC.

Trong cơ chế này, client gửi yêu cầu đến endpoint đăng xuất của OP (thường được công bố qua metadata OIDC) và có thể cung cấp `post_logout_redirect_uri`. Sau khi xử lý yêu cầu đăng xuất, OP có thể chuyển người dùng trở về địa chỉ này. URI cần được đăng ký trước trong metadata `post_logout_redirect_uris` của client.

Ví dụ cấu hình:

```json
{
  "client_name": "Shop Web",
  "redirect_uris": [
    "https://shop.example.com/oauth/callback"
  ],
  "post_logout_redirect_uris": [
    "https://shop.example.com/logout/callback",
    "https://shop.example.com/goodbye"
  ]
}
```

Hai danh sách có mục đích riêng:

| Thuộc tính / tham số | Dùng khi nào | Ý nghĩa |
| --- | --- | --- |
| `redirect_uris` / `redirect_uri` | Trong luồng authorize | Nơi nhận authorization response, chẳng hạn authorization code. |
| `post_logout_redirect_uris` / `post_logout_redirect_uri` | Trong RP-Initiated Logout của OIDC | Danh sách địa chỉ được phép nhận người dùng sau khi OP xử lý đăng xuất. |

Tên thuộc tính số nhiều trong metadata đăng ký là `post_logout_redirect_uris`; tham số đơn trong yêu cầu đăng xuất là `post_logout_redirect_uri`. Đây là phần mở rộng của OIDC RP-Initiated Logout, không phải một tham số logout chuẩn hóa trong OAuth 2.0 core. Một hệ thống chỉ triển khai OAuth 2.0 mà không hỗ trợ OIDC có thể có cơ chế đăng xuất riêng.

OP phải kiểm tra `post_logout_redirect_uri` được yêu cầu có khớp chính xác một URI đã đăng ký cho client hay không trước khi chuyển hướng người dùng. Việc một địa chỉ đã nằm trong `redirect_uris` không tự động làm cho nó hợp lệ ở bước đăng xuất; cần đăng ký riêng trong danh sách post-logout nếu OP yêu cầu.

Ví dụ một yêu cầu đăng xuất OIDC được giản lược:

```http
GET /connect/logout?post_logout_redirect_uri=https%3A%2F%2Fshop.example.com%2Flogout%2Fcallback&state=logout-7f3a HTTP/1.1
Host: identity.example.com
```

Ứng dụng có thể gửi thêm `id_token_hint` để OP nhận diện phiên hoặc người dùng liên quan. Nếu gửi `state`, ứng dụng cần kiểm tra giá trị được trả lại để liên kết phản hồi với yêu cầu đăng xuất đã khởi tạo. Không dùng việc trình duyệt quay về callback làm bằng chứng duy nhất rằng mọi phiên ở mọi hệ thống đã được kết thúc: ứng dụng vẫn phải xóa phiên cục bộ, còn trạng thái đăng xuất ở các hệ thống khác phụ thuộc cơ chế phối hợp tương ứng.

## 5. Thiết kế endpoint đăng xuất an toàn

Post-logout callback thường hiển thị trang đã đăng xuất hoặc đưa người dùng về một trang cố định trong ứng dụng. Endpoint này nên:

1. Chỉ phục vụ client và các URI đã đăng ký; không nhận URL đích tùy ý từ người dùng.
2. Kiểm tra `state` nếu ứng dụng đã gửi state trong yêu cầu logout.
3. Xóa cookie phiên cục bộ theo đúng thuộc tính cookie và vô hiệu hóa phiên phía máy chủ nếu kiến trúc sử dụng server-side session.
4. Không hiển thị token, authorization code hoặc thông tin nhạy cảm trong URL, trang lỗi hay log.
5. Không giả định rằng callback được gọi đồng nghĩa với việc mọi phiên SSO, phiên ở ứng dụng khác hoặc token đã bị thu hồi.

Đăng xuất tại OP và thu hồi token là các cơ chế riêng. RP-Initiated Logout yêu cầu OP xử lý phiên đăng nhập của người dùng theo khả năng của OP; nếu cần vô hiệu hóa refresh token hoặc access token, client hoặc hệ thống quản lý phiên phải sử dụng cơ chế revocation phù hợp. Một access token JWT đã phát hành có thể vẫn được RS chấp nhận đến khi hết hạn nếu RS không có cơ chế kiểm tra trạng thái hoặc thu hồi bổ sung.

## 6. Quản lý redirect URI theo môi trường

Mỗi môi trường thường có hostname và callback riêng. Nên cấu hình danh sách rõ ràng cho development, staging và production, ví dụ:

| Môi trường | Authorization callback | Post-logout callback |
| --- | --- | --- |
| Development | `http://localhost:3000/oauth/callback` (chỉ dùng trong môi trường phát triển theo chính sách phù hợp) | `http://localhost:3000/logout/callback` |
| Staging | `https://staging.shop.example.com/oauth/callback` | `https://staging.shop.example.com/logout/callback` |
| Production | `https://shop.example.com/oauth/callback` | `https://shop.example.com/logout/callback` |

Không đưa địa chỉ development vào client production nếu không có nhu cầu rõ ràng. Quyền thay đổi cấu hình client cần được giới hạn cho người có trách nhiệm, có kiểm soát thay đổi và được rà soát khi domain, ứng dụng hoặc môi trường bị ngừng sử dụng. Khi đổi hostname hoặc đường dẫn callback, cập nhật đồng bộ cấu hình client và ứng dụng trước khi triển khai.

## 7. Các tình huống cấu hình sai thường gặp

- **Dùng wildcard để giảm công sức quản lý:** wildcard mở rộng phạm vi endpoint có thể nhận code hoặc logout response. Đăng ký từng URI cụ thể.
- **Dùng HTTP cho callback web production:** dữ liệu phản hồi có thể bị quan sát hoặc sửa đổi trên đường truyền. Dùng HTTPS cho callback web ngoài ngoại lệ native được tiêu chuẩn cho phép.
- **Nhầm callback authorize với callback logout:** hai tham số phục vụ hai giai đoạn và hai danh sách đăng ký khác nhau. Quản lý chúng độc lập.
- **Để callback chuyển hướng đến URL tùy ý:** endpoint trở thành open redirector. Chỉ chuyển đến đích nội bộ đã xác định và kiểm soát.
- **Chỉ kiểm tra URI ở client:** client có thể bị sửa đổi hoặc yêu cầu bị tạo thủ công. AS/OP phải thực hiện đối sánh với danh sách đã đăng ký.
- **Cho rằng PKCE cho phép bỏ qua kiểm tra redirect URI:** PKCE bảo vệ authorization code khỏi bị dùng bởi bên không có verifier, nhưng không sửa được lỗi chuyển hướng hoặc cấu hình tin cậy quá rộng.
- **Dùng custom scheme chung chung cho nhiều ứng dụng mobile:** ứng dụng khác có thể đăng ký cùng scheme và cạnh tranh nhận callback. Dùng scheme duy nhất theo tên miền ngược hoặc claimed HTTPS URI đã xác minh.
- **Không kiểm tra state sau logout:** phản hồi có thể bị ghép nhầm với một yêu cầu khác. Liên kết state với yêu cầu đăng xuất đang chờ và xác minh khi nhận lại.

## 8. Checklist trước khi đưa client vào sử dụng

- [ ] Mỗi client có danh sách redirect URI cụ thể, do tổ chức kiểm soát.
- [ ] Callback web production dùng HTTPS và không có wildcard.
- [ ] AS đối sánh chính xác URI; ngoại lệ loopback port chỉ áp dụng đúng cho native app.
- [ ] Authorization request và token request dùng cùng `redirect_uri` khi quy tắc OAuth yêu cầu.
- [ ] Callback xác minh `state`, dùng PKCE cho public client và không hoạt động như open redirector.
- [ ] Client OIDC đăng ký riêng `post_logout_redirect_uris` cho các đích logout được phép.
- [ ] Logout request chỉ dùng `post_logout_redirect_uri` đã đăng ký và kiểm tra `state` nếu có gửi.
- [ ] Phiên cục bộ, phiên OP và trạng thái token được xử lý theo đúng cơ chế riêng của từng lớp.
- [ ] URI theo môi trường được rà soát khi thay đổi domain, triển khai ứng dụng hoặc ngừng dịch vụ.

Đăng ký URI chính xác giúp AS và OP chỉ chuyển phản hồi đến các endpoint mà client đã khai báo. Khi kết hợp với `state`, PKCE, HTTPS, quản lý phiên và kiểm soát thay đổi cấu hình, ứng dụng giảm nguy cơ rò rỉ authorization code, chuyển hướng sai đích và xử lý đăng xuất không nhất quán.
