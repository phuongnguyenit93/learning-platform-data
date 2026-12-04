# Front-Channel Logout và giới hạn trình duyệt

OpenID Connect (OIDC) có thể đăng xuất người dùng khỏi nhiều ứng dụng đã dùng chung một OpenID Provider (OP). Với **Front-Channel Logout**, OP thông báo cho từng Relying Party (RP) thông qua trình duyệt của người dùng, thường bằng cách tải một URL logout của RP trong iframe trên trang logout của OP. RP nhận thông báo và kết thúc phiên ứng dụng tương ứng.

Cơ chế này hữu ích khi một người dùng đăng xuất tại OP và các ứng dụng cần được thông báo trong cùng luồng trình duyệt. Tuy nhiên, thông báo đi qua browser context nên chịu ảnh hưởng của cookie policy, third-party storage restrictions, iframe policy, extension và hành vi riêng của từng trình duyệt. Vì vậy, Front-Channel Logout là cơ chế phối hợp đăng xuất có giới hạn; không nên xem nó là bằng chứng chắc chắn rằng mọi phiên và mọi token đã bị thu hồi.

## 1. Front-Channel Logout giải quyết vấn đề gì?

Một người dùng có thể đăng nhập một lần tại OP rồi mở nhiều RP, chẳng hạn cổng nhân sự, ứng dụng báo cáo và hệ thống quản lý tài liệu. Mỗi RP thường tạo phiên cục bộ riêng. Khi người dùng đăng xuất khỏi OP, các phiên RP không tự biến mất nếu RP không nhận được thông báo hoặc không kiểm tra trạng thái phiên với OP.

Front-Channel Logout cho phép OP gửi thông báo đến các RP qua trình duyệt. OP có thể hiển thị trang logout và tải logout URI của các RP trong iframe. Khi request đến RP, RP tìm phiên OIDC liên quan và vô hiệu hóa phiên ứng dụng tương ứng.

Ví dụ:

1. Alice đăng nhập tại OP và mở RP-A, RP-B.
2. Mỗi RP tạo session cục bộ và lưu liên kết với phiên OP.
3. Alice chọn đăng xuất tại OP.
4. OP kết thúc phiên OP theo chính sách của mình.
5. Trang logout của OP tải front-channel logout URI của RP-A và RP-B trong iframe.
6. Mỗi RP nhận request, xác định phiên liên quan và vô hiệu hóa session cục bộ.

~~~text
                 Trình duyệt của Alice
                         |
                         v
                   OP logout page
                    /          \
             iframe RP-A     iframe RP-B
                 |               |
                 v               v
          RP-A logout URI   RP-B logout URI
                 |               |
          Xóa session A    Xóa session B
~~~

Thông báo được thực hiện trong browser context, không phải một lời gọi server-to-server trực tiếp từ OP đến RP. Đây là điểm quyết định cả ưu điểm lẫn giới hạn của cơ chế.

## 2. Front-Channel Logout trong OIDC

OIDC Front-Channel Logout 1.0 sử dụng metadata để OP và RP khai báo khả năng hỗ trợ. Các trường thường gặp:

| Metadata | Bên khai báo | Ý nghĩa |
|---|---|---|
| frontchannel_logout_uri | RP | URL tại RP mà OP tải trong browser context để thông báo logout. |
| frontchannel_logout_session_required | RP | Cho biết RP yêu cầu OP gửi iss và sid trong request logout. Mặc định là false. |
| frontchannel_logout_supported | OP | Cho biết OP hỗ trợ Front-Channel Logout. |
| frontchannel_logout_session_supported | OP | Cho biết OP hỗ trợ gửi thông tin session (iss và sid) trong Front-Channel Logout. |

Nếu RP đặt frontchannel_logout_session_required thành true, OP phải gửi các tham số iss và sid trong request đến frontchannel_logout_uri. Nếu RP không yêu cầu thông tin session, OP có thể gửi hoặc không gửi các tham số đó theo khả năng triển khai.

Ví dụ request mà browser có thể gửi đến RP:

~~~http
GET /oidc/frontchannel-logout?iss=https%3A%2F%2Fid.example.net&sid=sid-7f2a HTTP/1.1
Host: app.example.com
~~~

iss là issuer identifier của OP; sid là định danh phiên OP. Hai giá trị này giúp RP tìm đúng phiên liên quan. Chúng không phải access token, ID token hay bằng chứng mật mã rằng request chắc chắn do OP gửi.

RP cần đăng ký chính xác logout URI và ràng buộc issuer với OP đã cấu hình. Không tạo logout URI từ dữ liệu tùy ý của request, không cho phép redirect tùy ý và không xem query parameter là credential xác thực.

## 3. Phân biệt OP session, RP session, sid và sub

Để xử lý logout đúng phạm vi, RP cần phân biệt các định danh:

| Thành phần | Ý nghĩa | Dùng khi logout |
|---|---|---|
| OP session | Phiên đăng nhập do OP quản lý. | OP kết thúc phiên đăng nhập tập trung. |
| RP session | Phiên cục bộ của một ứng dụng. | RP vô hiệu hóa cookie/session và dữ liệu server-side tương ứng. |
| sid | Định danh phiên OP trong OIDC Session Management/Logout. | Liên kết một phiên OP với các phiên RP được tạo từ phiên đó. |
| sub | Định danh subject trong issuer. | Xác định người dùng; không tự phân biệt các phiên đăng nhập khác nhau. |
| RP session ID | Định danh phiên nội bộ của RP. | Không được nhầm với sid; hai giá trị có phạm vi và vòng đời khác nhau. |

RP nên lưu quan hệ giữa issuer, sid, subject và session ID nội bộ. Một khóa tra cứu thường có dạng:

~~~text
(issuer, sid) -> danh sách RP session IDs
~~~

Khi nhận logout request có iss và sid, RP tìm các phiên gắn với đúng cặp đó và vô hiệu hóa chúng. Không dùng sid làm RP cookie hoặc bearer credential. Không giả định sid là duy nhất giữa mọi issuer.

sub thường ổn định trong phạm vi issuer nhưng một người dùng có thể có nhiều phiên OP. Nếu RP chỉ dựa vào sub để xóa mọi phiên, thao tác logout của một phiên có thể làm đăng xuất cả các phiên khác mà người dùng muốn giữ. Chính sách có thể chủ động chọn logout toàn bộ phiên của subject, nhưng cần phân biệt đây là lựa chọn rộng hơn so với logout theo sid.

## 4. Front-channel logout được thực hiện qua iframe

Trong mô hình phổ biến, OP tạo iframe cho từng RP có đăng ký frontchannel_logout_uri. Trình duyệt tải URL của RP trong khi trang OP logout vẫn đang mở. Request thường là top-level resource load bên trong iframe và được gửi đến origin của RP.

RP phải có endpoint phù hợp với cách gọi này:

- Có thể nhận request trong iframe mà không yêu cầu người dùng tương tác.
- Xác định issuer/session theo metadata và tham số đã thỏa thuận.
- Vô hiệu hóa session server-side tương ứng.
- Làm cookie/session cũ không còn được dùng để truy cập tài nguyên.
- Trả response nhỏ, không chứa dữ liệu nhạy cảm và không chuyển hướng sang trang yêu cầu đăng nhập.
- Không yêu cầu thao tác JavaScript cross-origin để OP đọc nội dung iframe; OP chỉ cần tải URL.

Front-channel logout không phải CORS request. Việc iframe điều hướng đến URL của RP không đòi hỏi RP mở CORS cho OP. Các chính sách frame, cookie và storage mới là những điều cần cấu hình đúng.

## 5. Giới hạn do third-party cookies

Khi OP nhúng RP trong iframe, RP thường được tải trong ngữ cảnh bên thứ ba (third-party context). Browser có thể hạn chế hoặc chặn cookie và storage của RP trong ngữ cảnh này để bảo vệ quyền riêng tư.

Điều đó ảnh hưởng trực tiếp đến logout:

- Cookie session của RP có thể không được gửi kèm request iframe.
- Browser có thể hạn chế việc đặt hoặc xóa cookie trong third-party context.
- Local storage, IndexedDB hoặc các storage API có thể bị phân vùng hoặc không truy cập được như khi RP là top-level site.
- Tracking prevention, private browsing mode, extension hoặc chính sách doanh nghiệp có thể chặn một số request hoặc storage access.

Thuộc tính SameSite cũng ảnh hưởng:

| Cấu hình cookie | Hành vi liên quan |
|---|---|
| SameSite=Strict | Cookie thường không được gửi trong cross-site iframe. |
| SameSite=Lax | Cookie thường không được gửi trong iframe cross-site; Lax chủ yếu hỗ trợ một số top-level safe navigation. |
| SameSite=None; Secure | Cho phép cookie được gửi trong cross-site context theo quy tắc cookie, nhưng browser vẫn có thể chặn third-party cookies bằng chính sách riêng. |

Vì vậy, đổi cookie thành SameSite=None; Secure không bảo đảm Front-Channel Logout hoạt động trên mọi browser. Cookie partitioning cũng có thể khiến cookie trong iframe dưới top-level OP khác với cookie first-party mà RP dùng khi người dùng mở trực tiếp ứng dụng.

Không nên nới lỏng cookie policy trên toàn ứng dụng chỉ để làm front-channel logout chạy được. Nếu cần hỗ trợ nhiều trình duyệt, RP nên có cơ chế xác định session không phụ thuộc hoàn toàn vào cookie được gửi trong iframe.

## 6. Dùng sid để kết thúc phiên khi cookie không có mặt

Một lợi ích của sid là RP có thể tìm session server-side ngay cả khi browser không gửi RP session cookie trong iframe. Khi tạo phiên đăng nhập, RP lưu quan hệ (iss, sid) với session ID nội bộ. Khi logout request đến với đúng issuer và sid, RP tìm các phiên tương ứng và vô hiệu hóa chúng.

Quy trình:

1. Trong OIDC login, RP xác minh ID token theo đúng quy trình.
2. RP đọc iss, sub và sid nếu issuer cung cấp sid.
3. RP tạo session nội bộ mới và lưu mapping tới (iss, sid).
4. Khi front-channel logout request đến, RP kiểm tra issuer thuộc OP đã cấu hình.
5. RP tìm mapping theo (iss, sid) và vô hiệu hóa session server-side tương ứng.
6. RP đánh dấu session ID nội bộ không còn hợp lệ, kể cả khi browser vẫn giữ cookie cũ.

Ví dụ mapping:

~~~text
issuer = https://id.example.net
sid    = op-session-7f2a
sub    = user-42

RP session:
  rp-session-A -> (issuer, sid)
  rp-session-B -> (issuer, sid)
~~~

Khi logout theo sid, RP có thể vô hiệu hóa cả hai phiên RP nếu chúng cùng gắn với một OP session. Nếu không có sid, RP cần một chính sách khác đã được xác định trước, ví dụ vô hiệu hóa các phiên của subject tại RP theo issuer; không tự suy diễn từ query parameter thiếu hoặc sai.

Mapping phải được xóa hoặc cập nhật khi session hết hạn, đăng xuất cục bộ hoặc được rotate. Cần xử lý mapping trong kho dữ liệu server-side có tính nhất quán; chỉ xóa cookie ở browser không đủ nếu session ID cũ vẫn hợp lệ tại backend.

## 7. Giới hạn của việc xóa cookie trong iframe

Ngay cả khi RP nhận được request iframe, browser có thể không cho endpoint xóa cookie first-party theo cách RP mong đợi. Kết quả là browser vẫn giữ cookie cũ nhưng session server-side đã bị vô hiệu hóa.

Đây không nhất thiết là vấn đề bảo mật nếu RP kiểm tra trạng thái session ở server: cookie cũ chỉ còn là một định danh không còn hợp lệ. Tuy nhiên, nó có thể gây trải nghiệm khó hiểu nếu người dùng mở lại RP và browser tiếp tục gửi cookie cũ.

RP nên:

- Vô hiệu hóa session server-side trước hoặc đồng thời với việc gửi Set-Cookie hết hạn.
- Khi cookie cũ quay lại, từ chối session và cấp một session mới chỉ sau khi người dùng xác thực lại.
- Không tái sử dụng session ID cũ.
- Không dựa vào local storage hoặc JavaScript trong iframe để đảm bảo logout.
- Có luồng dọn cookie khi người dùng mở RP ở top-level context tiếp theo.

Không thể xóa cookie của RP khác origin bằng JavaScript chạy trên OP. Mỗi RP chỉ có thể xử lý cookie và session thuộc origin của chính nó trong giới hạn browser cho phép.

## 8. CSP, X-Frame-Options và quyền nhúng iframe

Front-channel logout cần browser tải logout URI của RP trong iframe. Nếu RP trả X-Frame-Options: DENY hoặc CSP frame-ancestors không cho phép OP, browser sẽ chặn việc nhúng và endpoint không được thực thi trong iframe.

RP có thể cấu hình Content-Security-Policy frame-ancestors để chỉ cho phép OP đáng tin cậy nhúng logout endpoint. OP cũng cần cấu hình frame-src phù hợp để trang logout có thể tải các RP logout URI đã đăng ký.

Nguyên tắc cấu hình:

- Chỉ cho phép origin OP đã cấu hình trong frame-ancestors.
- Không mở iframe cho mọi origin bằng wildcard nếu không có lý do rõ ràng.
- Giữ bảo vệ clickjacking trên các trang ứng dụng thông thường; chỉ nới policy ở endpoint logout cần được nhúng.
- Kiểm tra header X-Frame-Options tương thích với CSP và browser mục tiêu.
- Không dùng frame-ancestors để thay thế xác minh issuer/session ở backend.

Ví dụ policy minh họa cho endpoint logout:

~~~http
Content-Security-Policy: frame-ancestors https://id.example.net
Cache-Control: no-store
Pragma: no-cache
~~~

Đây là ví dụ cấu hình, cần thay origin bằng OP thực tế và kiểm tra policy tổng thể. Không nên vô hiệu hóa toàn bộ CSP hoặc X-Frame-Options của ứng dụng chỉ để hỗ trợ một endpoint.

## 9. Front-channel logout không phải token revocation

Logout phiên browser và thu hồi OAuth token là hai hành động khác nhau.

| Hành động | Tác động chính | Không tự bảo đảm |
|---|---|---|
| Kết thúc OP session | Người dùng không còn phiên đăng nhập tại OP theo trạng thái của OP. | Mọi phiên RP hoặc token đã phát hành đều bị vô hiệu hóa. |
| Front-Channel Logout | Thông báo qua browser để RP kết thúc session cục bộ liên quan. | Request iframe luôn đến được RP hoặc mọi token API bị thu hồi. |
| RP local logout | Xóa session của một ứng dụng. | OP session hoặc phiên ở RP khác đã kết thúc. |
| Token revocation | Yêu cầu AS thu hồi token/grant theo cơ chế hỗ trợ. | JWT offline lập tức bị mọi RS từ chối nếu RS không kiểm tra trạng thái. |
| Back-Channel Logout | OP gửi logout token trực tiếp đến RP backend. | Tự động thu hồi mọi access token hoặc dữ liệu đã tải xuống. |

Front-channel logout thường nhằm kết thúc phiên RP. Nếu ứng dụng cần ngăn API tiếp tục chấp nhận access token, cần kết hợp token revocation, introspection, denylist, event invalidation hoặc access token lifetime ngắn theo thiết kế.

Không xóa refresh token ở browser rồi giả định token đã bị thu hồi tại AS. Khi cần thu hồi refresh token, client hoặc hệ thống quản trị phải dùng cơ chế revocation tương ứng.

## 10. So sánh Front-Channel và Back-Channel Logout

Back-Channel Logout sử dụng kênh server-to-server. OP gửi Logout Token tới back-channel logout URI của RP; RP xác minh token và kết thúc session tương ứng mà không cần browser tham gia.

| Tiêu chí | Front-Channel Logout | Back-Channel Logout |
|---|---|---|
| Kênh truyền | Browser, thường qua iframe. | Server-to-server HTTP request. |
| Phụ thuộc browser | Có. | Không phụ thuộc browser đang mở. |
| Cookie RP | Có thể bị third-party cookie policy hạn chế. | Không cần cookie browser để định vị session nếu RP lưu mapping. |
| Bằng chứng thông điệp | Browser request với thông tin iss/sid theo front-channel profile. | Logout Token được ký, RP xác minh theo OIDC Back-Channel Logout. |
| Độ tin cậy khi browser chặn iframe | Có thể thất bại hoặc không hoàn tất. | Ít bị ảnh hưởng bởi cookie và iframe restrictions. |
| Trường hợp phù hợp | Đồng bộ logout qua browser, hỗ trợ các RP cần front-channel behavior. | Hệ thống cần thông báo logout đáng tin cậy hơn ở backend. |

Nếu cần bảo đảm logout giữa các hệ thống server-side, Back-Channel Logout thường phù hợp hơn vì không phụ thuộc cookie bên thứ ba. Hai cơ chế có thể được hỗ trợ đồng thời để cải thiện khả năng tương thích.

## 11. Bảo vệ endpoint Front-Channel Logout

Front-channel logout request không mang một Logout Token có chữ ký như back-channel. Vì vậy, RP không nên xem một request GET bất kỳ có iss và sid là bằng chứng mật mã đủ mạnh để thực hiện hành động nhạy cảm khác.

Các nguyên tắc:

- Chỉ chấp nhận issuer đã được cấu hình và so khớp chính xác.
- Chỉ tìm session trong namespace của issuer đó.
- Không dùng iss để tải metadata hoặc gọi endpoint tùy ý theo request.
- Không cho phép sid hoặc sub điều khiển câu truy vấn động không an toàn.
- Không thực hiện thao tác thay đổi tài khoản, xóa dữ liệu hoặc thu hồi credential ngoài phạm vi logout session.
- Chấp nhận rằng logout notification có thể bị giả mạo để gây đăng xuất ngoài ý muốn; giới hạn hậu quả ở việc kết thúc session.
- Không tiết lộ qua response liệu một sid cụ thể có đang tồn tại hay thuộc người dùng nào.
- Dùng Cache-Control: no-store để tránh cache response logout.

Một request giả có thể gây forced logout nếu RP không có cách xác thực nguồn thông báo. Đây thường là rủi ro availability/trải nghiệm hơn là cấp quyền truy cập; tuy nhiên, không được để endpoint logout trở thành API quản trị tùy ý. Với yêu cầu xác minh mạnh và độ tin cậy cao, dùng Back-Channel Logout và xác minh Logout Token.

### Không biến logout thành open redirect

Endpoint front-channel logout không nên nhận return_url tùy ý rồi redirect browser đến đích đó. Nếu cần điều hướng, chỉ dùng URL nội bộ hoặc danh sách đích đã đăng ký và kiểm tra. Response trong iframe nên tối giản, không cần điều hướng người dùng ra ngoài.

## 12. Nhiều OP và nhiều phiên

Một RP có thể tin cậy nhiều OP hoặc cho phép người dùng đăng nhập nhiều tài khoản. Khi đó, sid chỉ có ý nghĩa trong phạm vi issuer tạo ra nó. RP cần dùng cặp (iss, sid) làm khóa liên kết, không dùng sid riêng lẻ.

Ví dụ:

| Issuer | sid | Subject | RP session |
|---|---|---|---|
| https://id-a.example.net | s-123 | alice-a | rp-1 |
| https://id-b.example.net | s-123 | alice-b | rp-2 |

Hai OP có thể phát ra cùng chuỗi sid nhưng đó là hai session khác nhau. Logout từ issuer A không được làm mất phiên của issuer B chỉ vì sid trùng nhau.

Nếu một subject có nhiều RP session từ cùng OP session, policy cần xác định có kết thúc tất cả phiên được liên kết với sid hay chỉ một phiên local. Thông thường front-channel logout nhằm kết thúc các RP session liên quan đến OP session được thông báo. Các phiên độc lập khác cần được giữ theo policy.

## 13. Xử lý khi front-channel request không đến được RP

OP có thể tải nhiều iframe, nhưng browser, mạng, extension hoặc policy có thể chặn một số request. OP cũng không thể luôn xác định RP đã xử lý logout thành công chỉ dựa trên việc iframe được tạo.

RP và OP nên thiết kế theo hướng chịu được thông báo bị bỏ lỡ:

- RP có session lifetime hữu hạn và có thể yêu cầu xác thực lại khi hết hạn.
- RP không giữ session vô thời hạn chỉ vì chưa nhận logout notification.
- Thao tác nhạy cảm có thể kiểm tra trạng thái tài khoản/session ở nguồn có thẩm quyền.
- Khi có Back-Channel Logout, dùng nó làm kênh server-side chính cho session invalidation.
- Có cơ chế kết thúc session cục bộ và thu hồi token riêng.
- Không hiển thị cho người dùng thông báo “đã đăng xuất mọi nơi” nếu hệ thống không có bằng chứng xác nhận từ các RP cần thiết.

Front-channel logout có thể cải thiện trải nghiệm đăng xuất nhưng không thay thế session expiration, token revocation hoặc policy kiểm tra trạng thái.

## 14. Kiểm thử trên browser thực tế

Không chỉ kiểm thử bằng một browser desktop với third-party cookies đang bật. Cần thử các môi trường và trường hợp:

- Third-party cookies được bật, bị chặn và bị partition.
- Cookie RP có SameSite=Lax, Strict và None; Secure.
- Browser ở chế độ private/incognito.
- Tracking prevention hoặc content blocker đang hoạt động.
- OP logout page được phép và không được phép nhúng RP theo CSP.
- RP trả X-Frame-Options và frame-ancestors khác nhau.
- Browser gửi request iframe nhưng không gửi RP cookie.
- RP nhận iss và sid hợp lệ, thiếu sid, sai issuer hoặc sid không tồn tại.
- Một người dùng có nhiều phiên OP và nhiều RP session.
- Hai OP có cùng chuỗi sid nhưng issuer khác nhau.
- RP session đã hết hạn hoặc đã logout cục bộ trước khi nhận thông báo.
- Front-channel logout bị lặp hoặc được gửi đồng thời.
- Endpoint không làm lộ session tồn tại qua response hoặc log.
- Access token còn hạn sau front-channel logout và RS vẫn áp dụng đúng chính sách token.

Nên kiểm tra cả server-side session store và browser cookie. Một trang iframe hiển thị trống không chứng minh session đã bị vô hiệu hóa; cần xác minh request đã đến RP, mapping đã được xử lý và session ID cũ không còn truy cập được.

## 15. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi front-channel logout là bảo đảm logout toàn hệ thống | Một số iframe có thể bị browser chặn hoặc không gửi cookie. | Xem đây là thông báo best-effort; bổ sung back-channel/session checks. |
| Chỉ dựa vào RP cookie trong iframe | Cookie có thể không được gửi trong third-party context. | Lưu mapping (iss, sid) tới session server-side. |
| Dùng sid mà không gắn issuer | Có thể kết thúc nhầm phiên từ OP khác. | Dùng cặp (iss, sid) và allowlist issuer. |
| Dùng sub để xóa mọi session ngoài ý muốn | Logout một OP session có thể kết thúc các phiên độc lập. | Ưu tiên mapping theo sid; chỉ logout theo subject khi policy chủ động yêu cầu. |
| Mở frame-ancestors * | Tăng nguy cơ clickjacking trên endpoint hoặc trang ứng dụng. | Chỉ cho phép OP tin cậy nhúng endpoint logout. |
| X-Frame-Options: DENY chặn logout iframe | Browser không tải endpoint trong iframe. | Cấu hình frame policy riêng cho endpoint, vẫn giới hạn origin. |
| Cho rằng SameSite=None luôn giải quyết cookie | Browser vẫn có thể chặn third-party cookie. | Kiểm thử privacy controls; không phụ thuộc cookie duy nhất. |
| Tin query iss/sid là thông điệp đã ký | Request giả có thể gây forced logout hoặc nhầm mapping. | Validate issuer, giới hạn tác động và dùng back-channel cho xác minh mạnh. |
| Nhầm front-channel logout với token revocation | Access/refresh token có thể tiếp tục hoạt động. | Tách logout session và thu hồi token. |
| Không vô hiệu hóa session server-side | Cookie cũ có thể tiếp tục truy cập. | Revoke session trong store và từ chối session ID cũ. |
| Báo logout toàn cục dù không có xác nhận | Gây hiểu nhầm về trạng thái bảo mật. | Nêu rõ phạm vi và giới hạn xác nhận. |

## 16. Checklist triển khai

Trước khi bật Front-Channel Logout, xác nhận:

- RP đăng ký frontchannel_logout_uri chính xác và dùng HTTPS.
- Metadata frontchannel_logout_session_required phản ánh đúng nhu cầu iss/sid.
- OP hỗ trợ Front-Channel Logout và công bố metadata tương ứng.
- RP lưu mapping (issuer, sid) tới session nội bộ khi xác thực thành công.
- RP không nhầm OP sid với RP session ID.
- Request từ issuer không được cấu hình bị từ chối hoặc bỏ qua an toàn.
- Endpoint chỉ kết thúc session, không thực hiện hành động quản trị khác.
- RP có thể xử lý logout request khi browser không gửi cookie.
- CSP frame-ancestors chỉ cho phép OP tin cậy; OP frame-src cho phép RP đã đăng ký.
- Cookie policy được kiểm thử với third-party cookies bị chặn và partitioned.
- Session server-side bị vô hiệu hóa; cookie cũ không thể khôi phục quyền truy cập.
- Token revocation được xử lý riêng nếu yêu cầu bao gồm access/refresh token.
- Có Back-Channel Logout hoặc cơ chế khác khi cần độ tin cậy cao.
- Có log/audit không chứa token, cookie hoặc session identifier đầy đủ.
- Có kiểm thử trên browser và privacy setting thực tế.

## 17. Nguyên tắc cần ghi nhớ

1. Front-Channel Logout là thông báo từ OP đến RP qua browser, thường bằng iframe.
2. Browser có thể chặn iframe, third-party cookie hoặc storage; không bảo đảm mọi RP nhận được thông báo.
3. sid nhận diện OP session; sub nhận diện subject. Dùng (iss, sid) để phân biệt session giữa các issuer.
4. RP session ID là định danh nội bộ và phải được vô hiệu hóa ở server-side store.
5. SameSite=None; Secure không bảo đảm third-party cookies luôn được browser chấp nhận.
6. CSP và X-Frame-Options phải cho phép đúng OP nhúng logout endpoint, đồng thời giữ giới hạn chống clickjacking.
7. Query iss/sid không phải Logout Token có chữ ký; không dùng nó để thực hiện hành động nhạy cảm ngoài logout.
8. Front-channel logout kết thúc session RP; nó không tự động thu hồi access token hoặc refresh token.
9. Back-Channel Logout đáng tin cậy hơn cho thông báo server-to-server khi browser không khả dụng.
10. Kiểm thử trên browser với cookie/storage restrictions và xác minh session cũ thực sự không còn truy cập được.

Front-Channel Logout hữu ích để phối hợp đăng xuất qua browser, nhưng hiệu quả phụ thuộc môi trường trình duyệt và cách RP liên kết phiên. Một triển khai vững chắc phải định vị session bằng issuer cùng sid, vô hiệu hóa session ở server, cấu hình iframe có giới hạn và có phương án khác khi browser không chuyển được thông báo.
