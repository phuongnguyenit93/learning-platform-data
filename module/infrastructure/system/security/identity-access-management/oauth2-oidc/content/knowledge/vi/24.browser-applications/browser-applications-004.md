# XSS và giới hạn của mọi cơ chế lưu token phía trình duyệt

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, quản lý phiên, consent, refresh và thu hồi. Bài này tập trung vào rủi ro Cross-Site Scripting (XSS) đối với ứng dụng chạy trong trình duyệt và giới hạn của các cách lưu token ở phía client.

Các nguyên tắc áp dụng cho mọi ngôn ngữ, framework và nền tảng. Một quy tắc quan trọng là: khi mã JavaScript không đáng tin chạy được trong origin của ứng dụng, nó thường có thể thao tác với dữ liệu và quyền mà ứng dụng đang có. Không có vị trí lưu trữ JavaScript nào bảo vệ token tuyệt đối trước một origin đã bị chiếm quyền thực thi mã.

## XSS là gì và vì sao ảnh hưởng đến OAuth/OIDC?

XSS xảy ra khi ứng dụng đưa dữ liệu không đáng tin vào trang theo cách khiến trình duyệt diễn giải dữ liệu đó thành mã có thể thực thi. Kẻ tấn công có thể khiến mã JavaScript chạy trong origin hợp lệ của ứng dụng. Trình duyệt khi đó áp dụng cùng quyền origin cho đoạn mã độc và mã ứng dụng: đoạn mã có thể đọc dữ liệu mà JavaScript được phép đọc, thao tác giao diện và gửi request dưới ngữ cảnh người dùng.

Ba dạng XSS thường gặp:

- **Reflected XSS:** dữ liệu độc hại trong request được phản hồi ngay vào trang mà không được xử lý an toàn, ví dụ nội dung tìm kiếm hoặc thông báo lỗi.
- **Stored XSS:** dữ liệu độc hại được lưu trong hệ thống, sau đó hiển thị cho người dùng khác, ví dụ bình luận, tên hiển thị hoặc nội dung hỗ trợ.
- **DOM-based XSS:** JavaScript phía client lấy dữ liệu từ nguồn không đáng tin như URL fragment, query string hoặc `postMessage`, rồi đưa vào một DOM sink nguy hiểm.

Trong ứng dụng OAuth/OIDC, XSS có thể làm lộ access token, refresh token, thông tin phiên, dữ liệu người dùng hoặc mã giao dịch đăng nhập. Ngay cả khi token không thể đọc trực tiếp, mã độc có thể gọi các hàm của ứng dụng hoặc gửi request đến API trong phiên hiện tại. Vì vậy chỉ ngăn việc trích xuất token chưa chắc đã ngăn được hành vi trái phép.

Access token dạng bearer có thể được dùng bởi bất kỳ bên nào nắm giữ nó trong phạm vi quyền và thời hạn được cấp. Refresh token thường nhạy cảm hơn vì có thể dùng để xin access token mới. ID token chứa thông tin xác thực dành cho OIDC client; không dùng ID token để gọi API, nhưng việc lộ ID token vẫn có thể làm lộ claim và hỗ trợ các hành vi giả mạo nếu ứng dụng xử lý sai quy trình đăng nhập. Cookie phiên cũng có thể bị lạm dụng để thao tác dưới danh nghĩa người dùng.

## XSS có thể làm gì với token và phiên?

Khi script độc hại chạy trong origin của ứng dụng, các tác động có thể gồm:

1. Đọc token từ `localStorage`, `sessionStorage`, IndexedDB, biến JavaScript, state của ứng dụng hoặc dữ liệu trong DOM nếu ứng dụng đặt token ở đó.
2. Đọc access token trong bộ nhớ nếu token được giữ trong cùng JavaScript context hoặc được cung cấp qua API mà script có thể gọi.
3. Gửi request đến API bằng token lấy được, hoặc gọi các chức năng ứng dụng đang sử dụng token mà không cần trích xuất token ra ngoài.
4. Đọc dữ liệu cá nhân đang hiển thị hoặc được ứng dụng tải về, thay đổi nội dung trang và đánh lừa người dùng nhập thêm thông tin.
5. Nếu có refresh token hoặc cookie phiên có thể bị sử dụng, duy trì truy cập lâu hơn hoặc thực hiện hành động trong phiên hiện tại.

XSS có thể hoạt động trong thời gian ngắn nhưng đủ để lấy dữ liệu hoặc thực hiện hành động. Việc xóa script độc hại khỏi trang sau đó không thu hồi token đã bị sao chép. Cần xử lý XSS và đánh giá/thu hồi credential hoặc phiên có thể đã bị ảnh hưởng.

## So sánh các cách lưu token trong trình duyệt

Mỗi cách lưu trữ có đặc tính khác nhau về thời gian tồn tại, khả năng JavaScript đọc và mức độ thuận tiện. Bảng sau giả định ứng dụng và script cùng origin; tiện ích mở rộng độc hại, mã độc trên thiết bị, trình duyệt bị kiểm soát hoặc người dùng có quyền truy cập profile có thể tạo thêm rủi ro ngoài phạm vi XSS.

| Cách lưu | Ưu điểm | Giới hạn khi có XSS | Cách sử dụng thận trọng |
|---|---|---|---|
| Biến trong bộ nhớ JavaScript | Không tự tồn tại sau khi trang hoặc context bị hủy; giảm thời gian lưu bền vững. | Script cùng context có thể đọc biến hoặc gọi API sử dụng token. XSS vẫn có thể thực hiện request thay người dùng. | Chỉ giữ access token trong thời gian cần thiết; hạn chế nơi tham chiếu và xóa khi đăng xuất/hết phiên. |
| `sessionStorage` | Thường tồn tại trong vòng đời tab và được phân tách theo origin cùng browsing context. | JavaScript cùng origin trong tab có thể đọc; XSS xảy ra ở tab đó có thể lấy token. | Không xem đây là kho bí mật; tránh lưu refresh token dài hạn. |
| `localStorage` | Dễ dùng và tồn tại qua lần tải lại trang, phù hợp dữ liệu không nhạy cảm cần lưu lâu. | JavaScript cùng origin có thể đọc; XSS có thể trích xuất token và gửi ra ngoài. Dữ liệu còn tồn tại sau khi đóng tab. | Tránh lưu access token và refresh token; chỉ lưu dữ liệu không nhạy cảm. |
| IndexedDB | Lưu dữ liệu có cấu trúc và dung lượng lớn hơn Web Storage. | Cùng origin có thể truy cập cơ sở dữ liệu bằng JavaScript; XSS có thể đọc dữ liệu nhạy cảm nếu token được lưu tại đây. | Không coi IndexedDB là vùng an toàn cho token trước XSS. |
| Cookie `HttpOnly` | JavaScript thông thường không đọc được giá trị cookie; `Secure` giới hạn gửi qua HTTPS. | Trình duyệt tự gửi cookie phù hợp theo request; XSS vẫn có thể gọi endpoint bằng phiên cookie và thực hiện hành động. Cookie có thể chịu CSRF nếu thiết kế không đúng. | Dùng cookie phiên với `HttpOnly`, `Secure`, `SameSite` phù hợp, thời hạn hợp lý và kiểm soát CSRF. |
| Web Worker giữ token trong bộ nhớ | Có thể tách token khỏi biến của main thread và giới hạn API trao đổi. | Không phải ranh giới bảo mật mạnh. XSS có thể gọi các message/API mà worker công khai hoặc yêu cầu worker thực hiện hành động thay mình. | Chỉ xem là biện pháp giảm tiếp xúc; thiết kế API worker tối thiểu và không trả token thô nếu không cần. |
| Backend for Frontend (BFF) giữ token | Token OAuth được lưu ở backend; trình duyệt chỉ giữ cookie phiên. JavaScript không cần nhận access/refresh token. | XSS vẫn có thể gửi request qua BFF trong phiên của người dùng và thực hiện hành động được phép. Cookie tự động gửi có thể tạo rủi ro CSRF. | Kết hợp cookie an toàn, chống CSRF, kiểm tra quyền phía server, giới hạn phiên và xác thực lại cho hành động nhạy cảm. |

Không nên chọn nơi lưu chỉ dựa trên việc dữ liệu có tồn tại sau reload hay không. Hãy xét đồng thời khả năng đọc bởi JavaScript, khả năng trình duyệt tự gửi dữ liệu, thời gian tồn tại, tác động của XSS và yêu cầu trải nghiệm người dùng.

## Các mô hình quản lý token phổ biến

### Giữ access token trong bộ nhớ

Một SPA có thể giữ access token trong bộ nhớ ứng dụng và gửi token trong header `Authorization` khi gọi API. Cách này tránh lưu token vào kho bền vững như Web Storage và thường giảm thời gian token còn tồn tại trên thiết bị. Khi tải lại trang, ứng dụng có thể phải thực hiện lại quy trình cấp token hoặc khôi phục phiên qua một cơ chế khác.

Giữ token trong bộ nhớ không chống được XSS. Script độc hại có thể đọc state nếu có quyền truy cập, chặn luồng dữ liệu, gọi hàm API hoặc thực hiện request qua ứng dụng. Một thiết kế giảm số nơi tham chiếu token có thể làm khó việc trích xuất trực tiếp, nhưng không ngăn hành vi dưới phiên đang hoạt động.

Không gắn token vào thuộc tính HTML, DOM data attribute, URL, fragment, query string, lịch sử trình duyệt, thông báo lỗi hoặc log. Không phát token qua sự kiện toàn cục hay `postMessage` nếu không có nhu cầu rõ ràng và kiểm soát origin, nguồn gửi cùng dữ liệu nhận.

### Dùng cookie phiên `HttpOnly`

Cookie `HttpOnly` không cho JavaScript đọc giá trị bằng các API trình duyệt thông thường. Cookie `Secure` chỉ được gửi qua HTTPS. `SameSite` giúp hạn chế cookie được gửi trong một số ngữ cảnh cross-site. Các thuộc tính này làm giảm một số đường đánh cắp và gửi cookie, nhưng không ngăn XSS thực hiện request cùng origin: trình duyệt vẫn đính kèm cookie phù hợp khi script gọi endpoint.

Cookie được trình duyệt tự động gửi, nên ứng dụng phải đánh giá CSRF. Dùng `SameSite` phù hợp, token chống CSRF hoặc cơ chế kiểm tra `Origin`/`Referer` theo kiến trúc và loại request. Không dựa vào CORS để thay thế phòng chống CSRF; CORS chủ yếu kiểm soát việc JavaScript ở origin khác đọc phản hồi, không phải cơ chế xác thực request cho mọi endpoint.

Cookie phiên nên có phạm vi `Domain` và `Path` hẹp nhất có thể, thời hạn phù hợp, tên có tiền tố an toàn khi áp dụng được, và được xoay vòng sau các sự kiện như đăng nhập hoặc nâng quyền. Máy chủ phải có khả năng vô hiệu hóa phiên khi đăng xuất hoặc phát hiện sự cố.

### Dùng Backend for Frontend (BFF)

Với BFF, backend thực hiện Authorization Code Flow với authorization server và giữ access token/refresh token ở phía server. Trình duyệt chỉ nhận cookie phiên của ứng dụng. Khi SPA gọi BFF, backend xác định phiên, gọi API cần thiết bằng token được giữ phía server và trả dữ liệu phù hợp cho trình duyệt.

Mô hình này tránh đưa OAuth token vào JavaScript của trình duyệt, giảm nguy cơ token bị lấy trực tiếp qua XSS. Tuy nhiên XSS vẫn có thể thao tác giao diện và gửi request đến BFF bằng cookie phiên hiện có. Do đó BFF cần:

- Cookie phiên có `HttpOnly`, `Secure`, `SameSite` phù hợp và thời hạn hợp lý.
- Biện pháp chống CSRF cho request làm thay đổi trạng thái.
- Kiểm tra quyền và dữ liệu đầu vào ở backend cho từng hành động; không tin rằng request đến từ giao diện hợp lệ.
- Giới hạn scope và audience của token backend, đồng thời bảo vệ token trong bộ nhớ, cache và log phía server.
- Kết thúc phiên và thu hồi token liên quan khi đăng xuất, phát hiện chiếm quyền hoặc hết thời hạn.
- Yêu cầu xác thực lại hoặc bước xác nhận bổ sung cho thao tác có tác động lớn khi phù hợp.

BFF làm thay đổi vị trí của OAuth client: backend là client giao tiếp với authorization server và có thể là confidential client nếu bảo vệ được credential. SPA chỉ là giao diện gọi BFF.

## Phòng chống XSS theo nhiều lớp

Không có một header hay thư viện nào tự loại bỏ mọi XSS. Phòng vệ cần bắt đầu từ cách xử lý dữ liệu và tiếp tục ở cấu hình trình duyệt, chuỗi cung ứng frontend và quy trình vận hành.

### Xử lý dữ liệu theo ngữ cảnh

- Encode dữ liệu đầu ra theo đúng ngữ cảnh HTML, thuộc tính, URL, CSS hoặc JavaScript. Không dùng một hàm encode chung cho mọi vị trí.
- Ưu tiên API tạo node và gán văn bản như `textContent` khi chỉ cần hiển thị nội dung. Tránh đưa dữ liệu không tin cậy vào các DOM sink có thể diễn giải HTML hoặc mã, chẳng hạn `innerHTML`, `outerHTML`, `document.write`, `eval` hoặc hàm tạo mã từ chuỗi.
- Nếu cần hiển thị HTML do người dùng tạo, dùng bộ làm sạch HTML đã được duy trì và cấu hình allowlist tối thiểu. Encode và sanitize giải quyết các ngữ cảnh khác nhau; không thay thế lẫn nhau.
- Kiểm tra URL trước khi đặt vào thuộc tính điều hướng hoặc tải tài nguyên. Chỉ cho phép scheme và đích cần thiết; không ghép chuỗi URL từ dữ liệu chưa tin cậy.
- Tránh nối chuỗi để tạo inline script, event handler hoặc CSS. Dùng binding/template an toàn của framework và hiểu rõ những API nào bỏ qua cơ chế encode mặc định.

### Content Security Policy và các cơ chế trình duyệt

Content Security Policy (CSP) cho phép giới hạn nguồn script, kết nối, frame và tài nguyên. Một CSP nghiêm ngặt có thể dùng nonce hoặc hash cho script được phép, hạn chế `script-src`, đặt `object-src 'none'`, `base-uri 'self'` và giới hạn frame bằng `frame-ancestors`. Cấu hình thực tế cần dựa trên tài nguyên ứng dụng đang dùng; tránh mở rộng tùy tiện bằng wildcard hoặc các tùy chọn làm giảm hiệu lực như cho phép inline script không kiểm soát.

Triển khai CSP ở chế độ báo cáo trước để tìm các nguồn hợp lệ đang bị chặn, sau đó chuyển sang chế độ thực thi. Theo dõi report để phát hiện vi phạm và điều chỉnh chính sách có kiểm soát. CSP giảm khả năng khai thác một số lỗi nhưng không thay thế sửa lỗi XSS; script được phép hoặc endpoint cùng origin bị xâm nhập vẫn có thể bị lạm dụng.

Một số biện pháp bổ sung:

- Dùng Subresource Integrity (SRI) cho tài nguyên tĩnh tải từ nguồn bên ngoài khi phù hợp, để trình duyệt kiểm tra nội dung khớp hash mong đợi.
- Cân nhắc Trusted Types ở trình duyệt hỗ trợ để kiểm soát dữ liệu đi vào các DOM sink nhạy cảm.
- Giới hạn script bên thứ ba trên trang callback OAuth/OIDC và trang có quyền truy cập dữ liệu nhạy cảm.
- Cập nhật thư viện, kiểm tra dependency và kiểm soát quy trình build/phát hành để giảm nguy cơ mã độc đi vào bundle.
- Dùng `Referrer-Policy` phù hợp và không đặt token trong URL. Hạn chế nội dung bên thứ ba có thể nhận referrer hoặc tham số điều hướng.

### Bảo vệ giao dịch OAuth/OIDC

Authorization Code với PKCE bảo vệ code khỏi bị đổi bởi bên không có `code_verifier`, nhưng không ngăn XSS cùng origin lấy verifier hoặc dùng token sau khi đổi. Ứng dụng vẫn cần:

- Tạo `state`, `code_verifier` và OIDC `nonce` mới cho mỗi giao dịch; kiểm tra state trước khi đổi code và nonce trong ID token.
- Đăng ký redirect URI chính xác, tránh open redirect và không ghi authorization code vào log.
- Dùng `S256`, scope tối thiểu, audience phù hợp và thời hạn access token ngắn theo nhu cầu.
- Bảo vệ refresh token bằng rotation và phát hiện reuse nếu authorization server hỗ trợ; có quy trình thu hồi khi nghi ngờ lộ token.
- Xác minh access token ở resource server và ID token ở OIDC client theo đúng mục đích của từng loại token.

## Ứng phó khi nghi ngờ XSS đã làm lộ token

Khi phát hiện XSS hoặc nghi ngờ script trái phép đã chạy, xử lý cả nguyên nhân XSS và credential có thể bị ảnh hưởng:

1. Cô lập hoặc vô hiệu hóa điểm phát tán mã độc, gỡ nội dung độc hại và khắc phục lỗ hổng đầu vào/đầu ra. Nếu cần, tạm dừng chức năng bị ảnh hưởng để ngăn thêm người dùng tiếp xúc.
2. Xác định loại token, người dùng, client, scope, audience, thời điểm và các phiên có thể đã bị truy cập. Không ghi token thô vào ticket hoặc log điều tra.
3. Thu hồi refresh token hoặc grant liên quan; kết thúc phiên ứng dụng và yêu cầu xác thực lại khi có nguy cơ chiếm phiên.
4. Đánh giá access token đã phát hành. Với JWT tự xác minh, việc thu hồi ở authorization server không nhất thiết làm resource server từ chối ngay; cần denylist, introspection, sự kiện thu hồi hoặc chờ token hết hạn theo chính sách.
5. Rà soát hoạt động API và đăng nhập trong khoảng thời gian có thể bị ảnh hưởng; xác định dữ liệu bị đọc hoặc hành động bị thực hiện.
6. Kiểm tra các bản sao token trong log, telemetry, crash report và hệ thống hỗ trợ; loại bỏ hoặc hạn chế truy cập theo quy trình lưu giữ dữ liệu.
7. Triển khai bản sửa, kiểm thử hồi quy XSS và xác nhận các phiên/token cũ bị từ chối trước khi cấp lại quyền truy cập.

Đổi mật khẩu không tự động vô hiệu hóa mọi access token hoặc cookie phiên. Tương tự, xóa token khỏi `localStorage` trên một thiết bị không thu hồi bản sao đã bị gửi ra ngoài. Cần sử dụng cơ chế thu hồi và kết thúc phiên phù hợp với từng loại credential.

## Ví dụ chọn kiến trúc cho một ứng dụng quản lý đơn hàng

Một SPA hiển thị danh sách đơn hàng và cho phép người dùng cập nhật trạng thái. Nếu SPA giữ access token trong `localStorage`, một XSS trong trang có thể đọc token và gửi nó đến nơi khác. Chuyển token sang biến trong bộ nhớ giảm việc token tồn tại bền vững, nhưng XSS vẫn có thể gọi API từ trang và thao tác như người dùng.

Nếu chuyển sang BFF, backend giữ access token và trình duyệt chỉ có cookie phiên `HttpOnly`. Script độc hại không đọc được cookie qua JavaScript và cũng không thấy access token backend đang giữ. Tuy vậy, XSS vẫn có thể gửi request cập nhật đơn hàng đến BFF vì trình duyệt tự đính kèm cookie. BFF phải kiểm tra quyền, chống CSRF và có thể yêu cầu xác nhận lại cho thao tác nhạy cảm. Trong cả hai kiến trúc, sửa XSS vẫn là yêu cầu bắt buộc.

## Checklist thiết kế và kiểm thử

- Xác định dữ liệu nào là access token, refresh token, ID token, cookie phiên và thông tin giao dịch; không gom chúng thành một loại credential.
- Ghi rõ token được lưu ở đâu, ai có thể đọc, tồn tại bao lâu, khi nào bị xóa và cách thu hồi.
- Không lưu token trong `localStorage`, `sessionStorage`, IndexedDB, DOM hoặc URL với giả định rằng các vị trí này an toàn trước XSS.
- Nếu dùng cookie, bật `HttpOnly`, `Secure`, `SameSite` phù hợp và triển khai biện pháp chống CSRF.
- Nếu dùng BFF, giữ token OAuth phía server, kiểm tra quyền tại backend và giới hạn các endpoint mà phiên trình duyệt có thể gọi.
- Encode đầu ra theo ngữ cảnh, tránh DOM sink nguy hiểm, sanitize HTML do người dùng tạo và kiểm soát URL.
- Triển khai CSP nghiêm ngặt, SRI, Trusted Types hoặc các biện pháp bổ sung khi phù hợp; theo dõi vi phạm CSP.
- Kiểm thử reflected, stored và DOM-based XSS; thử cả khả năng đọc token lẫn khả năng gọi API trong phiên.
- Kiểm thử logout, thu hồi refresh token, vô hiệu hóa phiên và hành vi của resource server với access token đã bị thu hồi.
- Rà soát script bên thứ ba, dependency, log, telemetry, crash report và quy trình phát hành frontend.

Không có lựa chọn lưu token phía trình duyệt nào biến một ứng dụng có XSS thành an toàn. Hãy giảm dữ liệu nhạy cảm mà JavaScript có thể truy cập, cân nhắc BFF khi cần bảo vệ token OAuth khỏi frontend, và xây dựng nhiều lớp phòng vệ để ngăn script trái phép chạy trong origin cũng như giới hạn hành động mà script đó có thể thực hiện.
