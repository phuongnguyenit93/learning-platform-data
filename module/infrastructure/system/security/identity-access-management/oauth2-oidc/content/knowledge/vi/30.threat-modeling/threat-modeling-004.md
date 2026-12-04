# Redirect URI lỏng lẻo và open redirect

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi cho ứng dụng web, mobile và dịch vụ. Bài này mô hình hóa rủi ro khi authorization server kiểm tra `redirect_uri` quá lỏng hoặc ứng dụng client có open redirect, khiến authorization response có thể bị chuyển đến nơi ngoài dự kiến.

Các nguyên tắc áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. OAuth redirect là một ranh giới tin cậy: authorization server chỉ được gửi code hoặc response đến callback đã đăng ký cho đúng client; ứng dụng callback phải xử lý dữ liệu giao dịch an toàn và không chuyển tiếp chúng đến đích do người dùng tùy ý chọn.

## Vai trò của redirect URI trong OAuth/OIDC

Trong Authorization Code Flow, client chuyển browser đến authorization endpoint. Sau khi xác thực người dùng và xử lý consent, authorization server chuyển browser về `redirect_uri` của client, thường kèm `code` và `state`. Client kiểm tra phản hồi, sau đó đổi code tại token endpoint bằng `code_verifier` nếu sử dụng PKCE.

`redirect_uri` xác định nơi authorization server gửi kết quả. Nếu URI được kiểm tra không chính xác, kẻ tấn công có thể khiến code hoặc dữ liệu xác thực được gửi đến endpoint do mình kiểm soát. Nếu callback hợp lệ của client lại chuyển hướng mở, kẻ tấn công có thể lợi dụng callback như một cầu nối từ domain đáng tin sang domain bên ngoài.

Hai lỗi thường gặp cần phân biệt:

- **Redirect URI validation lỏng lẻo tại authorization server:** server chấp nhận URI không nằm chính xác trong danh sách đã đăng ký, ví dụ chỉ so khớp tiền tố, hostname một phần hoặc wildcard quá rộng.
- **Open redirect tại ứng dụng client:** endpoint của ứng dụng nhận một tham số như `next`, `return`, `continue` hoặc `url`, rồi chuyển browser đến đích do request cung cấp mà không kiểm tra chặt chẽ.

Hai lỗi có thể xuất hiện riêng lẻ hoặc kết hợp. PKCE giúp bảo vệ việc đổi authorization code, nhưng không làm cho redirect URI lỏng lẻo trở thành an toàn.

## Mô hình đe dọa

### Tài sản cần bảo vệ

- Authorization code và token được phát hành sau khi người dùng xác thực.
- `state`, OIDC `nonce` và dữ liệu liên kết giao dịch đăng nhập với phiên client.
- Phiên đăng nhập của người dùng, consent và quyền truy cập vào API.
- Danh tính client, issuer, resource/audience và scope được cấp.
- Dữ liệu nhạy cảm có thể xuất hiện trong query string, fragment, log, telemetry hoặc referrer.

### Thành phần và ranh giới tin cậy

| Thành phần | Trách nhiệm | Ranh giới cần kiểm soát |
|---|---|---|
| Browser/người dùng | Khởi tạo đăng nhập và nhận redirect response. | URL, query, fragment và nội dung điều hướng có thể bị thao túng. |
| Authorization server | Xác thực người dùng, consent, kiểm tra client/redirect và phát code/token. | Chỉ chuyển response đến URI đã đăng ký chính xác cho client. |
| Ứng dụng client/callback | Nhận code, xác minh state, đổi code và tạo phiên ứng dụng. | Không chuyển tiếp code hoặc query đến domain không tin cậy. |
| Open redirect endpoint | Có thể nhận URL đích rồi trả HTTP redirect. | Không được cho phép đích tùy ý hoặc chuyển tiếp tham số OAuth nhạy cảm. |
| Resource server | Xác minh access token và quyền. | Chỉ chấp nhận token đúng issuer, audience, thời hạn và scope. |

### Đối tượng tấn công và giả định

Kẻ tấn công có thể tạo link đăng nhập trông hợp lệ, dụ người dùng mở link, đăng ký một client riêng, kiểm soát một domain ngoài ứng dụng hoặc khai thác endpoint chuyển hướng mở đã tồn tại. Trong một số tình huống, kẻ tấn công có thể kiểm soát subdomain bị bỏ quên hoặc nội dung trên một host nằm trong wildcard domain được đăng ký.

Mục tiêu có thể là lấy authorization code, làm rò rỉ token hoặc dữ liệu giao dịch, gắn phiên đăng nhập với tài khoản sai, hoặc khiến người dùng đi đến trang phishing. Mức độ thành công phụ thuộc vào cách authorization server xác minh redirect, cách client xử lý callback, việc sử dụng PKCE và các biện pháp xác minh khác.

## Các kiểu kiểm tra redirect URI không an toàn

Authorization server phải so sánh `redirect_uri` với URI đã đăng ký cho đúng client theo quy tắc khớp chính xác. Những cách kiểm tra sau tạo ra khoảng trống:

| Cách kiểm tra yếu | Ví dụ rủi ro | Vấn đề |
|---|---|---|
| Chỉ kiểm tra tiền tố | Cho phép mọi URI bắt đầu bằng `https://app.example.test/callback`. | Một chuỗi tiếp nối hoặc cấu trúc URL khác có thể đưa browser sang host/path ngoài dự kiến. |
| Chỉ kiểm tra hostname một phần | Chấp nhận hostname có chứa `example.test`. | Tên như `example.test.attacker.invalid` có thể vượt qua kiểm tra chuỗi. |
| Wildcard domain rộng | Chấp nhận `https://*.example.test/*`. | Subdomain bị bỏ quên, DNS cũ hoặc dịch vụ bên thứ ba có thể bị chiếm và nhận callback. |
| Bỏ qua path | Chỉ xác minh scheme và host. | Một endpoint không dành cho OAuth có thể nhận code hoặc chuyển tiếp query. |
| Cho phép scheme không phù hợp | Chấp nhận `http` hoặc scheme tùy ý cho web client. | Response có thể đi qua kết nối không an toàn hoặc ứng dụng không đáng tin. |
| Tự chuẩn hóa URL theo cách khác nhau | Server so sánh URL đã decode/canonicalize nhưng thành phần khác dùng dạng nguyên bản. | Có thể tạo khác biệt diễn giải giữa proxy, router, framework và ứng dụng. |

Không dùng regex hoặc phép so chuỗi đơn giản để tự xây một bộ xác minh URL tổng quát. Dùng parser URI chuẩn để kiểm tra cấu trúc, nhưng quyết định chấp nhận cuối cùng phải tuân thủ chính sách khớp URI đã đăng ký. Với OAuth hiện đại, thực hành an toàn là exact string matching cho redirect URI đã đăng ký, không phải so khớp tiền tố, hậu tố hoặc wildcard tùy tiện.

### Ngoại lệ loopback cho native app

RFC 8252 cho phép một ngoại lệ có giới hạn đối với native app sử dụng loopback IP redirect: cổng có thể thay đổi theo listener được hệ điều hành cấp. Ngoại lệ này chỉ dành cho loopback redirect theo quy tắc của native app, với địa chỉ IP loopback literal như `127.0.0.1` hoặc `::1` và các thành phần URI còn lại được kiểm tra theo chính sách. Không mở rộng ngoại lệ port động này cho web client hoặc cho hostname tùy ý.

Với app-claimed HTTPS link và custom URI scheme, vẫn cần đăng ký URI cụ thể theo hướng dẫn của authorization server và nền tảng. Dùng PKCE `S256` cho public native client.

## Open redirect trong ứng dụng client

Một open redirect thường xuất hiện khi ứng dụng chuyển browser đến URL lấy trực tiếp từ tham số request:

```text
https://app.example.test/continue?next=https://outside.example/
```

Nếu endpoint `/continue` trả `Location` theo giá trị `next` mà không giới hạn đích, endpoint có thể bị dùng để chuyển người dùng từ domain đáng tin đến trang phishing hoặc endpoint do kẻ tấn công kiểm soát.

Trong OAuth, rủi ro tăng lên nếu callback hợp lệ cũng chuyển tiếp query string chứa authorization code:

```text
https://app.example.test/oauth/callback?next=https://outside.example/
```

Nếu callback kiểm tra code rồi chuyển hướng đến `next` và mang nguyên query string sang đích mới, code có thể bị lộ. Kẻ tấn công có thể tìm cách khiến người dùng hoàn tất đăng nhập qua một redirect URI hợp lệ nhưng có tham số điều khiển redirect tiếp theo. Khi authorization server chấp nhận URI này, open redirect tại client trở thành điểm rò rỉ response.

Không phải mọi open redirect đều tự động làm lộ token. Tác động phụ thuộc response mode, cách ứng dụng chuyển tiếp query/fragment, vị trí xử lý callback và việc có kiểm soát PKCE hay không. Tuy nhiên, open redirect vẫn tạo rủi ro phishing, rò rỉ dữ liệu điều hướng và kết hợp với lỗi OAuth khác.

## Chuỗi tấn công minh họa

### Trường hợp 1: authorization server so khớp tiền tố

Giả sử authorization server đăng ký callback:

```text
https://app.example.test/oauth/callback
```

Nhưng kiểm tra chỉ yêu cầu URI bắt đầu bằng chuỗi đã đăng ký. Kẻ tấn công tạo URI có phần tiếp nối hoặc cấu trúc khác để response đi đến endpoint không thuộc callback dự kiến. Nếu authorization server chấp nhận, browser có thể chuyển authorization code đến endpoint do kẻ tấn công kiểm soát.

Điểm thất bại nằm ở authorization server: server đã không giới hạn response vào URI chính xác đã đăng ký. PKCE có thể ngăn kẻ chỉ lấy được code đổi code thành token nếu không có verifier, nhưng người dùng vẫn có thể bị chuyển sai đích và code/metadata có thể bị lộ.

### Trường hợp 2: callback hợp lệ có open redirect

```mermaid
sequenceDiagram
    participant A as Attacker
    participant U as User browser
    participant AS as Authorization server
    participant C as Client callback
    participant E as External site
    A->>U: Gửi link đăng nhập có tham số next ngoài domain
    U->>AS: Authorization request với redirect_uri hợp lệ
    AS->>U: Redirect về callback với code và state
    U->>C: Gọi callback kèm code/state/next
    C->>E: Open redirect chuyển tiếp dữ liệu nhạy cảm
    E-->>A: Kẻ tấn công có thể nhận dữ liệu bị chuyển tiếp
```

Điểm thất bại nằm ở ứng dụng client: callback hoặc endpoint tiếp theo cho phép URL ngoài domain và chuyển tiếp tham số OAuth. Nếu code bị lộ, PKCE vẫn là lớp bảo vệ quan trọng vì kẻ tấn công không có verifier. Nhưng hệ thống không nên dựa vào PKCE để bỏ qua việc sửa open redirect.

### Trường hợp 3: wildcard và subdomain bị chiếm

Một tổ chức đăng ký redirect URI bằng wildcard cho nhiều subdomain. Một subdomain cũ trỏ đến dịch vụ bên thứ ba đã bị gỡ hoặc không còn được quản lý. Kẻ tấn công chiếm được dịch vụ hoặc subdomain đó, sau đó lợi dụng việc host nằm trong wildcard để nhận authorization response.

Rủi ro bắt nguồn từ việc mở rộng ranh giới tin cậy đến mọi subdomain, kể cả subdomain không còn được kiểm soát. Bảo vệ DNS và quy trình quản lý domain là cần thiết, nhưng không thay thế việc thu hẹp redirect URI đã đăng ký.

## Biện pháp phòng vệ tại authorization server

Authorization server là nơi đầu tiên phải chặn redirect không hợp lệ:

1. **Đăng ký theo từng client:** mỗi `client_id` có danh sách redirect URI riêng, được quản trị và rà soát định kỳ.
2. **So khớp chính xác:** so sánh đầy đủ URI đã đăng ký theo chính sách exact string matching; không chỉ kiểm tra host, tiền tố, hậu tố hoặc regex rộng.
3. **Không chấp nhận URI do request tự khai:** tham số `redirect_uri` trong authorization request phải khớp một URI đã đăng ký cho client đó.
4. **Ràng buộc code:** authorization code phải gắn với client, redirect URI và PKCE challenge của giao dịch; token request phải đáp ứng các ràng buộc này.
5. **Kiểm tra scheme và môi trường:** dùng HTTPS cho web callback production. Chỉ áp dụng ngoại lệ loopback phù hợp cho native app; không cho web client dùng HTTP tùy ý.
6. **Không redirect khi client không hợp lệ:** nếu redirect URI không hợp lệ, không chuyển response lỗi đến URI do request cung cấp. Hiển thị lỗi an toàn tại authorization server theo quy tắc giao thức.
7. **Quản lý thay đổi:** yêu cầu quy trình có kiểm soát khi thêm/sửa redirect URI; xóa URI cũ không còn sử dụng và tránh wildcard không cần thiết.
8. **Kiểm soát client động:** nếu hỗ trợ dynamic client registration, xác minh quyền sở hữu và chính sách redirect URI trước khi cho client sử dụng.

Authorization server không được lấy URI từ `Referer`, `Origin`, header tùy ý hoặc tham số `next` để quyết định callback. Client ID và redirect URI phải được liên kết trong cấu hình tin cậy.

## Biện pháp phòng vệ tại ứng dụng client

### Không tạo open redirect

- Tránh endpoint chuyển hướng nhận URL tùy ý từ query, body hoặc fragment.
- Nếu cần đưa người dùng trở lại trang sau đăng nhập, dùng mã đích nội bộ hoặc danh sách allowlist được cấu hình phía server.
- Ưu tiên đường dẫn tương đối đã được kiểm tra trong cùng origin thay vì URL tuyệt đối do người dùng cung cấp.
- Dùng parser URL chuẩn và kiểm tra origin sau khi parse; từ chối scheme, hostname, port hoặc userinfo ngoài dự kiến.
- Xử lý cẩn thận các dạng `//outside.example`, backslash, percent-encoding, dấu chấm đường dẫn, URL lồng nhau và khác biệt chuẩn hóa.
- Không nối chuỗi `Location` trực tiếp từ input. Không lấy query string của callback rồi gắn nguyên vào URL đích.

Ví dụ logic an toàn ở mức khái niệm:

```text
destination = lookupInternalDestination(requestedDestinationId)

if destination is not in configuredInternalAllowlist:
    destination = defaultLandingPage

redirectTo(destination)
```

Mã đích nội bộ được ánh xạ sang route do ứng dụng kiểm soát. Nếu nghiệp vụ bắt buộc chấp nhận đường dẫn do người dùng chọn, phải canonicalize và xác minh cùng origin sau khi parse; kiểm thử các biến thể encoding và path traversal. Không coi một kiểm tra chuỗi đơn giản như `startsWith("/")` là đủ, vì URL dạng `//host` cũng có thể bắt đầu bằng dấu gạch chéo.

### Bảo vệ callback OAuth/OIDC

- Dùng một endpoint callback chuyên biệt, có nhiệm vụ nhận response và hoàn tất giao dịch.
- Kiểm tra `state` với giao dịch đã khởi tạo trước khi đổi code; từ chối state thiếu, sai, hết hạn hoặc đã sử dụng.
- Dùng PKCE `S256` cho public client; confidential client cũng nên cân nhắc PKCE theo thực hành bảo mật hiện đại.
- Với OIDC, xác minh ID token, bao gồm issuer, audience, thời hạn, chữ ký và `nonce` nếu đã gửi.
- Không chuyển code, state, token hoặc thông tin lỗi sang URL ngoài domain.
- Không tải script, pixel, analytics hoặc tài nguyên bên thứ ba trên callback trước khi xử lý response.
- Sau khi xử lý code, loại bỏ query nhạy cảm khỏi thanh địa chỉ bằng cách thay thế entry lịch sử phù hợp; không để URL callback trở thành liên kết có thể chia sẻ.
- Dùng `Referrer-Policy: no-referrer` hoặc chính sách hạn chế tương đương cho callback và trang nhạy cảm.

`state`, PKCE và `nonce` giải quyết các vấn đề khác nhau. `state` liên kết callback với giao dịch client; PKCE ràng buộc việc đổi code; `nonce` liên kết ID token với yêu cầu xác thực OIDC. Không dùng một giá trị để thay thế mọi kiểm tra còn lại.

## Phòng vệ ở các thành phần vận hành

Redirect response thường mang dữ liệu trong query string hoặc fragment. Các thành phần hạ tầng có thể vô tình lưu dữ liệu này:

- Reverse proxy, CDN và web server có thể ghi toàn bộ request target vào access log.
- APM, analytics và công cụ giám sát lỗi có thể thu thập URL hiện tại hoặc breadcrumb điều hướng.
- Browser history, ảnh chụp màn hình, ticket hỗ trợ và bản ghi phiên có thể lưu URL callback.
- Header `Referer` có thể làm lộ URL nguồn cho tài nguyên bên ngoài nếu chính sách không phù hợp.

Hãy redaction `code`, token, `state` và các tham số nhạy cảm khỏi log; giới hạn dữ liệu URL được thu thập; không gửi callback URL đến analytics; áp dụng chính sách referrer phù hợp; và hạn chế script bên thứ ba trên trang callback. Không ghi access token, refresh token hoặc authorization code vào log để phục vụ debug.

Nếu nghi ngờ code đã bị lộ, xác định client, issuer, redirect URI, thời điểm và giao dịch liên quan. Với Authorization Code Flow, PKCE và việc code chỉ dùng một lần giúp giảm khả năng đổi code trái phép. Nếu có dấu hiệu token đã được phát hành, áp dụng quy trình thu hồi token/grant và kết thúc phiên theo chính sách. Sửa nguồn open redirect và rà soát log trước khi cho phép luồng hoạt động lại.

## Kiểm thử bảo mật redirect URI

Kiểm thử phải bao gồm cả kiểm tra cấu hình tại authorization server và hành vi thật của callback client.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Redirect URI khớp chính xác một URI đã đăng ký | Được chấp nhận cho đúng client. |
| Sai scheme, host, port hoặc path | Bị từ chối; không redirect lỗi đến URI không hợp lệ. |
| URI chỉ có tiền tố hoặc hậu tố giống URI đã đăng ký | Bị từ chối. |
| Host có chuỗi domain hợp lệ ở phần đầu nhưng thực tế thuộc domain khác | Bị từ chối. |
| Redirect URI dùng wildcard không được chính sách cho phép | Bị từ chối. |
| Thay đổi encoding, dấu chấm, backslash hoặc dấu phân cách | Không tạo ra URI khác nhưng vượt qua kiểm tra. |
| Callback nhận `next=https://outside.example` | Không chuyển browser đến domain ngoài allowlist. |
| Callback nhận `next=//outside.example` hoặc URL lồng nhau | Bị từ chối hoặc chuyển về trang mặc định. |
| Callback có query `code` và `state` rồi yêu cầu chuyển tiếp | Không gửi các tham số OAuth đến đích ngoài. |
| `state` sai, thiếu, hết hạn hoặc đã dùng | Callback bị từ chối và không đổi code. |
| Code được gửi từ client khác hoặc với redirect URI khác | Token endpoint từ chối đổi code. |
| Code bị chặn nhưng verifier không có | Token endpoint từ chối theo PKCE. |
| Loopback redirect native dùng port động hợp lệ | Chỉ được chấp nhận theo ngoại lệ loopback đã cấu hình. |

Kiểm thử tích hợp cần xác nhận cả kết quả browser, HTTP `Location`, request tới token endpoint và log ở proxy/APM. Chỉ kiểm tra trang cuối cùng hiển thị đúng chưa đủ để chứng minh code hoặc state không bị chuyển tiếp.

## Checklist thiết kế và vận hành

- [ ] Mỗi client có danh sách redirect URI cụ thể và được quản lý riêng.
- [ ] Authorization server dùng exact string matching; không dùng wildcard, prefix hoặc suffix rộng.
- [ ] Ngoại lệ port động chỉ áp dụng cho loopback IP native app theo quy tắc RFC 8252.
- [ ] Không dùng HTTP callback cho web client production.
- [ ] Callback client không có open redirect và không chuyển tiếp query/fragment OAuth.
- [ ] Destination sau đăng nhập được ánh xạ từ mã nội bộ hoặc allowlist cùng origin.
- [ ] Authorization code gắn với client, redirect URI và PKCE challenge.
- [ ] Client kiểm tra state; OIDC client xác minh nonce khi đã gửi.
- [ ] Không tải script bên thứ ba trên callback trước khi xử lý response.
- [ ] URL callback, code, token và state được che khỏi log, telemetry và analytics.
- [ ] Kiểm thử domain giả gần giống, wildcard, subdomain bị bỏ quên, encoding và open redirect.
- [ ] Rà soát redirect URI theo chu kỳ, xóa endpoint cũ và theo dõi thay đổi DNS/domain.
- [ ] Có quy trình thu hồi token và kết thúc phiên nếu authorization response hoặc token bị lộ.

Redirect URI là một phần của ranh giới bảo mật OAuth/OIDC. Authorization server phải chỉ gửi response đến callback đã đăng ký chính xác; client phải xử lý callback như một endpoint nhạy cảm và không chuyển hướng tùy ý. Kết hợp exact matching, PKCE, state, kiểm tra nonce OIDC, allowlist đích nội bộ và bảo vệ log sẽ giảm nguy cơ code/token bị chuyển đến nơi ngoài dự kiến.
