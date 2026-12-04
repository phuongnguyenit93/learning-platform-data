# Loopback redirect và ngoại lệ dành cho native app

Ứng dụng native như desktop app đôi khi cần nhận authorization response trực tiếp trên thiết bị sau khi người dùng đăng nhập bằng trình duyệt hệ thống. Một cách thực hiện là mở một HTTP listener chỉ lắng nghe trên giao diện loopback của thiết bị, rồi dùng địa chỉ như `http://127.0.0.1:49152/oauth/callback` làm `redirect_uri`. Trình duyệt chuyển authorization response về listener cục bộ này; ứng dụng đọc code, xác minh giao dịch và đổi code tại token endpoint.

OAuth 2.0 thường yêu cầu đối sánh chính xác redirect URI đã đăng ký. Với loopback redirect của native app, RFC 8252 đưa ra một ngoại lệ hẹp: **port có thể thay đổi theo lần chạy**, trong khi scheme, địa chỉ IP loopback và phần path vẫn phải được kiểm soát. Ngoại lệ này giúp ứng dụng dùng cổng tạm do hệ điều hành cấp mà không phải đăng ký trước một cổng cố định.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, cần hiểu cách chọn loopback URI, cách AS áp dụng ngoại lệ cổng động và cách client mở/đóng listener an toàn. Nội dung áp dụng cho OAuth 2.0/OIDC nói chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Loopback redirect là gì?

Loopback là giao diện mạng đặc biệt cho phép một tiến trình giao tiếp với dịch vụ đang chạy trên chính thiết bị đó. Các địa chỉ IP loopback tiêu chuẩn thường dùng là:

| Giao thức IP | Địa chỉ loopback | Ví dụ redirect URI |
| --- | --- | --- |
| IPv4 | `127.0.0.1` | `http://127.0.0.1:49152/oauth/callback` |
| IPv6 | `[::1]` | `http://[::1]:49152/oauth/callback` |

Native app có thể tạm thời mở listener tại một port trên loopback, sau đó khởi chạy trình duyệt hệ thống đến authorization endpoint. Sau khi người dùng xác thực và chấp thuận, authorization server (AS) chuyển trình duyệt về redirect URI. Listener nhận HTTP request và chuyển code/state về cho ứng dụng đang chờ.

Loopback redirect phù hợp nhất với ứng dụng desktop có thể mở cổng HTTP cục bộ. Với ứng dụng mobile, nền tảng thường cung cấp cơ chế liên kết ứng dụng qua HTTPS như Universal Links hoặc Android App Links; đây thường là lựa chọn phù hợp hơn khi có thể xác minh quyền sở hữu domain. Private-use URI scheme cũng là một lựa chọn native app, nhưng có rủi ro ứng dụng khác đăng ký cùng scheme. Loopback không phải lựa chọn bắt buộc cho mọi loại native app.

## 2. Ngoại lệ cổng động trong RFC 8252

Trong môi trường desktop, client thường không thể biết trước một port trống ổn định. Nếu mọi lần chạy đều phải dùng một port cố định, ứng dụng có thể gặp xung đột khi port đã bị chương trình khác chiếm hoặc khi nhiều instance chạy đồng thời.

RFC 8252 cho phép native app dùng port được hệ điều hành cấp động trên loopback interface. Authorization server phải cho phép port thay đổi đối với loopback IP redirect URI. Ví dụ một client có thể đăng ký URI theo cấu hình loopback và khi chạy thực tế gửi:

```text
http://127.0.0.1:49152/oauth/callback
```

Ở lần chạy khác, hệ điều hành có thể cấp port `53281`:

```text
http://127.0.0.1:53281/oauth/callback
```

AS có thể chấp nhận khác biệt về port theo ngoại lệ loopback. Phạm vi ngoại lệ chỉ nằm ở port; nó **không cho phép** client tùy ý đổi host, scheme hoặc path. Ví dụ nếu callback đã được cấu hình cho IPv4 loopback và path `/oauth/callback`, các URI sau không được coi là tương đương chỉ vì chúng cũng trỏ về máy cục bộ:

```text
http://localhost:49152/oauth/callback
http://192.168.1.20:49152/oauth/callback
https://127.0.0.1:49152/oauth/callback
http://127.0.0.1:49152/other-path
```

Client nên dùng địa chỉ IP literal `127.0.0.1` hoặc `[::1]`, không dùng hostname `localhost`. Việc phân giải hostname có thể khác nhau giữa môi trường và cấu hình máy; IP literal thể hiện rõ listener chỉ ở loopback và phù hợp với ngoại lệ được tiêu chuẩn mô tả.

### Quy tắc đối sánh cần giữ

| Thành phần URI | Quy tắc với loopback redirect |
| --- | --- |
| Scheme | Dùng `http` cho loopback listener theo mô hình RFC 8252. |
| Host | Phải là IP literal loopback `127.0.0.1` hoặc `[::1]`. |
| Port | Có thể thay đổi theo lần chạy; AS phải hỗ trợ ngoại lệ port cho loopback IP redirect URI. |
| Path | Phải khớp URI đã đăng ký/cấu hình cho client. |
| Query và thành phần khác | Không dùng để mở rộng thành URL tùy ý; xử lý theo quy tắc redirect URI và giao thức đã thống nhất. |

Không được mở rộng ngoại lệ này thành wildcard cho mọi host hoặc mọi path. Redirect URI của web app vẫn cần đối sánh chính xác theo quy tắc chung; ngoại lệ cổng động dành riêng cho loopback IP redirect của native app.

## 3. Vì sao HTTP được chấp nhận trên loopback?

Redirect URI web production thông thường phải dùng HTTPS để bảo vệ dữ liệu trên đường truyền. Loopback redirect là trường hợp đặc biệt: kết nối HTTP đi qua giao diện loopback và kết thúc trên cùng thiết bị, không đi qua mạng LAN hoặc Internet. RFC 8252 cho phép dùng HTTP với loopback IP literal cho native app.

Điều này không có nghĩa ứng dụng có thể mở listener trên mọi giao diện mạng. Client phải:

- Bind listener chỉ vào `127.0.0.1` hoặc `[::1]`, tùy URI đã chọn.
- Không bind vào `0.0.0.0`, `::` hoặc địa chỉ mạng LAN công khai.
- Chỉ mở listener trong thời gian cần nhận authorization response.
- Kiểm tra path và state của callback trước khi xử lý code.
- Đóng listener ngay sau khi nhận callback hợp lệ hoặc khi giao dịch hết hạn.

Nếu listener bind trên mọi giao diện, thiết bị khác trong cùng mạng có thể truy cập endpoint cục bộ. Khi đó giả định “chỉ thiết bị này truy cập được” không còn đúng.

## 4. Vòng đời listener và authorization request

Ứng dụng cần mở listener trước khi chuyển người dùng sang trình duyệt, để bảo đảm port đã được chiếm giữ bởi chính ứng dụng và sẵn sàng nhận callback. Một trình tự điển hình:

```mermaid
sequenceDiagram
    autonumber
    participant App as Native app
    participant OS as Hệ điều hành
    participant Browser as Trình duyệt hệ thống
    participant AS as Authorization server
    App->>OS: Bind listener vào 127.0.0.1 với port 0
    OS-->>App: Cấp port trống, ví dụ 49152
    App->>App: Tạo state và PKCE verifier/challenge
    App->>Browser: Mở authorize URL với loopback redirect URI
    Browser->>AS: Authorization request
    AS-->>Browser: Redirect về http://127.0.0.1:49152/oauth/callback
    Browser->>OS: HTTP callback trên loopback
    OS->>App: Chuyển request đến listener
    App->>App: Kiểm tra path, state và giao dịch đang chờ
    App->>AS: Đổi code tại token endpoint với code_verifier
    AS-->>App: Token response
    App->>OS: Đóng listener và xóa dữ liệu giao dịch
```

### Chọn port

Client có thể yêu cầu hệ điều hành cấp port tạm bằng cách bind port `0` trên loopback interface. Hệ điều hành chọn port khả dụng và trả lại port thực tế. Client dùng chính port này để tạo `redirect_uri` gửi trong authorization request.

Thứ tự rất quan trọng: **bind listener trước, lấy port thực tế, rồi mới mở trình duyệt**. Nếu chỉ hỏi một port còn trống mà chưa bind, một tiến trình khác có thể chiếm port giữa lúc kiểm tra và lúc listener bắt đầu lắng nghe. Việc bind trước giúp giữ port cho đúng ứng dụng trong suốt giao dịch.

Nếu nền tảng không hỗ trợ port `0` hoặc có giới hạn riêng, client phải dùng cơ chế cấp port an toàn tương ứng của hệ điều hành. Không chọn ngẫu nhiên một số port rồi giả định nó chắc chắn còn trống.

### Chọn địa chỉ và họ IP

Listener và redirect URI phải dùng cùng họ địa chỉ. Nếu ứng dụng bind `127.0.0.1`, URI phải dùng `127.0.0.1`; nếu bind `[::1]`, URI phải dùng `[::1]`. Không giả định `localhost` luôn phân giải theo cùng một thứ tự IPv4/IPv6 trên mọi thiết bị.

## 5. Xử lý callback an toàn

Loopback listener là endpoint nhận dữ liệu từ trình duyệt và có thể bị các tiến trình cục bộ khác gửi request đến. Client không nên coi mọi HTTP request đến listener là authorization response hợp lệ.

Khi nhận request, ứng dụng cần:

1. Kiểm tra method và path đúng callback đã định nghĩa; từ chối request không phù hợp.
2. Đọc các tham số response theo giao thức, gồm `state` và `code` hoặc thông tin lỗi.
3. Tìm giao dịch authorize đang chờ và so sánh state trả về với state đã tạo; state phải ngẫu nhiên, gắn với đúng giao dịch và chưa được tiêu thụ.
4. Kiểm tra giao dịch chưa hết hạn và chưa xử lý callback trước đó.
5. Nếu AS trả lỗi như `access_denied`, kết thúc giao dịch và hiển thị thông báo an toàn.
6. Nếu có code, gửi code đến token endpoint cùng `code_verifier` và các tham số cần thiết.
7. Sau khi xử lý callback hợp lệ, đóng listener và xóa state/verifier/nonce tạm thời.

Không tạo phiên đăng nhập chỉ dựa vào việc callback có tham số `code`. Client phải xác minh state và hoàn tất token exchange. Nếu dùng OIDC, client tiếp tục xác minh ID Token, bao gồm issuer, audience, chữ ký, thời hạn và nonce khi đã gửi nonce.

### Phản hồi cho trình duyệt

Sau khi nhận callback, listener có thể trả một trang HTML đơn giản thông báo người dùng có thể quay lại ứng dụng. Trang này nên:

- Không hiển thị authorization code, access token, refresh token hoặc ID Token.
- Không tải script, ảnh, font hay nội dung bên thứ ba không cần thiết.
- Không chuyển hướng tiếp đến URL tùy ý lấy từ query string.
- Dùng nội dung tĩnh tối giản và các header bảo vệ phù hợp.

Callback URL có thể còn trong lịch sử trình duyệt hoặc log của hệ điều hành. Vì vậy, ứng dụng không nên đưa token vào URL và nên hạn chế việc ghi lại query string chứa code.

## 6. PKCE bảo vệ code trong môi trường native

Ứng dụng native là public client: người dùng có thể phân tích gói cài đặt và trích xuất dữ liệu nhúng trong ứng dụng. Vì vậy, không thể dựa vào một `client_secret` cố định được đóng gói cùng ứng dụng.

Authorization Code Flow cho native app cần kết hợp PKCE:

- Ứng dụng tạo `code_verifier` ngẫu nhiên cho mỗi lần authorize.
- Tính `code_challenge` bằng `S256` và gửi trong authorization request.
- AS gắn challenge với authorization code.
- Khi đổi code tại token endpoint, ứng dụng gửi verifier gốc.
- AS chỉ cấp token nếu verifier khớp challenge đã lưu.

PKCE đặc biệt quan trọng với loopback redirect vì một tiến trình cục bộ khác có thể cố gắng quan sát hoặc chiếm callback. Nếu kẻ tấn công lấy được authorization code nhưng không có verifier, AS sẽ từ chối đổi code. PKCE không thay thế state: state giúp client xác minh callback thuộc giao dịch đã khởi tạo, còn PKCE bảo vệ bước đổi code.

Mỗi giao dịch cần state và verifier riêng. Không lưu verifier trong URL, không ghi vào log và không tái sử dụng giữa các lần đăng nhập. Client nên dùng `S256`, tránh `plain` khi có thể.

## 7. So sánh loopback redirect với các lựa chọn native khác

| Cơ chế | Cách nhận callback | Ưu điểm | Rủi ro/lưu ý |
| --- | --- | --- | --- |
| Loopback IP redirect | HTTP listener trên `127.0.0.1` hoặc `[::1]` | Hệ điều hành cấp port động; phù hợp desktop app có thể mở listener. | Phải bind đúng loopback, quản lý listener và xử lý tiến trình cục bộ; cần PKCE. |
| Claimed HTTPS URI | Hệ điều hành chuyển URL thuộc domain đã xác minh đến ứng dụng | Gắn callback với quyền sở hữu domain/app; phù hợp mobile. | Cần cấu hình và xác minh domain với nền tảng; xử lý fallback web an toàn. |
| Private-use URI scheme | Hệ điều hành chuyển URI theo scheme riêng đến ứng dụng | Dễ tích hợp với ứng dụng native khi nền tảng hỗ trợ. | Ứng dụng khác có thể đăng ký cùng scheme; dùng scheme có tính duy nhất và luôn kết hợp PKCE. |

RFC 8252 khuyến nghị native app sử dụng external user-agent, thường là trình duyệt hệ thống. Embedded web view do ứng dụng kiểm soát có thể làm lộ thông tin đăng nhập hoặc cho phép ứng dụng quan sát nội dung xác thực; không nên dùng nó để thay thế trình duyệt hệ thống trong luồng OAuth.

Loopback port exception không áp dụng cho custom URI scheme hoặc claimed HTTPS URI. Mỗi loại redirect có quy tắc đăng ký và đối sánh riêng.

## 8. Những cấu hình sai thường gặp

- **Bind `0.0.0.0` hoặc `::`:** listener có thể truy cập từ mạng bên ngoài thiết bị. Chỉ bind địa chỉ loopback cụ thể.
- **Dùng `localhost` thay IP literal:** cách phân giải tên có thể khác giữa IPv4 và IPv6 hoặc môi trường; dùng `127.0.0.1` hay `[::1]`.
- **Dùng port cố định khi không cần thiết:** dễ xung đột với tiến trình khác và không tận dụng ngoại lệ port động. Cho hệ điều hành cấp port tạm nếu nền tảng hỗ trợ.
- **Chỉ kiểm tra port mà bỏ qua host/path:** ngoại lệ chỉ cho phép port thay đổi. AS vẫn phải kiểm soát IP loopback và phần còn lại của URI.
- **Mở listener sau khi mở trình duyệt:** callback có thể đến trước khi listener sẵn sàng. Bind trước rồi mới chuyển người dùng.
- **Để listener chạy vô thời hạn:** tăng nguy cơ nhận request ngoài giao dịch. Đặt timeout và đóng sau callback hợp lệ.
- **Chấp nhận request chỉ vì có code:** callback giả có thể tạo phiên hoặc gây đổi code sai. Luôn kiểm tra state, giao dịch và PKCE.
- **Bỏ PKCE vì callback chỉ ở máy cục bộ:** tiến trình khác trên cùng thiết bị vẫn có thể cạnh tranh hoặc quan sát callback. Public client cần PKCE.
- **Hiển thị code/token trong trang callback hoặc log:** dữ liệu có thể lọt vào lịch sử, log hoặc công cụ giám sát. Chỉ trả thông báo tối giản và che bí mật.
- **Dùng embedded web view:** ứng dụng có thể quan sát thông tin đăng nhập. Dùng external user-agent theo hướng dẫn cho native app.

## 9. Ví dụ: desktop app đăng nhập bằng loopback

Một ứng dụng desktop quản lý tài liệu cần đăng nhập người dùng qua OIDC và gọi API tài liệu.

1. Ứng dụng bind listener trên `127.0.0.1` với port `0`; hệ điều hành cấp port `49152`.
2. Ứng dụng tạo state, nonce và PKCE verifier; tính challenge bằng `S256`.
3. Ứng dụng tạo redirect URI `http://127.0.0.1:49152/oauth/callback` và gửi authorization request với `response_type=code`, scope `openid documents.read`, state, nonce và PKCE challenge.
4. Ứng dụng mở trình duyệt hệ thống. Người dùng xác thực tại OP và chấp thuận quyền.
5. OP chuyển trình duyệt đến loopback URI. Listener nhận callback, kiểm tra path, state và deadline.
6. Ứng dụng gửi authorization code cùng redirect URI và verifier đến token endpoint. AS xác minh client, code, redirect URI và PKCE rồi trả token response.
7. Ứng dụng xác minh ID Token, tạo phiên ứng dụng và dùng access token để gọi API tài liệu.
8. Listener đóng ngay sau callback hợp lệ; state, nonce và verifier tạm thời được xóa.

Nếu ứng dụng không nhận callback trước timeout, nó đóng listener, xóa dữ liệu giao dịch và thông báo người dùng có thể thử đăng nhập lại. Nếu callback có state sai hoặc path không đúng, ứng dụng từ chối request và không đổi code.

## 10. Checklist triển khai loopback redirect

- [ ] Chỉ dùng loopback redirect cho native app có khả năng nhận HTTP callback cục bộ.
- [ ] Dùng IP literal `127.0.0.1` hoặc `[::1]`; tránh hostname `localhost`.
- [ ] Dùng `http` cho loopback listener và bind đúng địa chỉ loopback, không bind mọi giao diện.
- [ ] Hệ điều hành cấp port động; listener được bind trước khi mở trình duyệt.
- [ ] AS chỉ áp dụng ngoại lệ port cho loopback IP redirect URI; scheme, host và path vẫn được kiểm soát.
- [ ] Không dùng wildcard để cho phép host hoặc path tùy ý.
- [ ] Dùng external user-agent, không dùng embedded web view cho đăng nhập OAuth.
- [ ] Tạo state và PKCE verifier riêng cho mỗi giao dịch; dùng PKCE `S256`.
- [ ] Callback kiểm tra method, path, state, deadline và trạng thái giao dịch trước khi đổi code.
- [ ] Listener chỉ chấp nhận callback hợp lệ một lần và đóng sau khi xử lý hoặc timeout.
- [ ] Trang phản hồi không hiển thị code/token và không tải tài nguyên bên thứ ba.
- [ ] Không ghi code, verifier, access token, refresh token hoặc ID Token vào log.
- [ ] Với mobile app, cân nhắc claimed HTTPS URI; dùng loopback khi phù hợp với khả năng nền tảng.

Loopback redirect cung cấp một callback cục bộ hữu ích cho native app, đặc biệt là desktop. Ngoại lệ cổng động giúp ứng dụng tránh xung đột port, nhưng chỉ áp dụng cho port của loopback IP URI. Khi client bind đúng giao diện, dùng trình duyệt hệ thống, kiểm tra state và PKCE, giới hạn thời gian listener và dọn giao dịch sau khi hoàn tất, callback cục bộ có thể được xử lý an toàn trong Authorization Code Flow.
