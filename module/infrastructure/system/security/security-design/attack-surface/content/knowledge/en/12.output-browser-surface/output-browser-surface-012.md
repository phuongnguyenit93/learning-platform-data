# Clickjacking surface: kiểm kê và bảo vệ bề mặt bị nhúng trong frame

**Clickjacking** (còn gọi là UI redress attack) là kỹ thuật lừa người dùng tương tác với một giao diện web theo cách họ không nhận ra. Kẻ tấn công có thể nhúng trang mục tiêu vào `iframe`, đặt nó dưới hoặc trên các thành phần giao diện khác, làm trong suốt, che khuất hoặc căn chỉnh các nút để cú nhấp tưởng như dành cho nội dung của kẻ tấn công thực tế tác động lên trang mục tiêu. Tùy chức năng và trạng thái đăng nhập, một cú nhấp có thể thay đổi cài đặt, gửi giao dịch, cấp quyền, xác nhận thao tác hoặc tiết lộ thông tin.

Trong quản lý bề mặt tấn công trình duyệt, **clickjacking surface** là tập hợp các trang, route, trạng thái phiên và thao tác có thể bị nhúng hoặc bị điều khiển hiển thị trong một ngữ cảnh frame. Bề mặt này bao gồm trang đăng nhập, trang quản trị, cài đặt tài khoản, xác nhận giao dịch, thao tác cấp quyền, chức năng kéo-thả và các giao diện có nút hành động quan trọng. Kiểm kê cần xác định trang nào được phép nhúng, bởi origin nào, trong điều kiện nào và liệu việc nhúng có thể khiến người dùng thực hiện hành động ngoài ý muốn hay không.

Biện pháp bảo vệ chính ở phía máy chủ là kiểm soát ai được phép nhúng trang bằng HTTP response header `Content-Security-Policy` với chỉ thị `frame-ancestors`; `X-Frame-Options` có thể bổ sung khả năng tương thích với trình duyệt cũ. Các biện pháp phía ứng dụng như xác nhận giao dịch, xác thực lại và giới hạn quyền giúp giảm tác động nếu giao diện vẫn bị nhúng. Không nên dựa riêng vào JavaScript frame-busting hoặc việc ẩn một nút trong giao diện.

## 1. Clickjacking hoạt động như thế nào?

Trình duyệt cho phép một trang nhúng tài liệu khác bằng `iframe`. Đây là tính năng hợp lệ được dùng cho video, bản đồ, cổng thanh toán, widget và ứng dụng tích hợp. Clickjacking lợi dụng khả năng này bằng cách khiến người dùng nhìn thấy một giao diện nhưng tương tác thực tế với một giao diện khác.

Một tình huống điển hình:

1. Người dùng đã đăng nhập vào một ứng dụng hợp lệ và trình duyệt còn session cookie.
2. Người dùng mở một trang do kẻ tấn công kiểm soát.
3. Trang đó nhúng một trang nhạy cảm của ứng dụng vào `iframe`.
4. Giao diện bên ngoài đặt nút hoặc nội dung đánh lạc hướng trùng vị trí với nút thật trong frame.
5. Người dùng nhấp vào vị trí họ nghĩ là nút của trang bên ngoài, nhưng thao tác được gửi đến trang đã đăng nhập trong frame.

Ví dụ, người dùng tưởng đang nhấn “Xem phần thưởng” nhưng thực tế nhấn “Bật chia sẻ công khai” trong trang cài đặt tài khoản. Nếu thao tác nhạy cảm được thực hiện chỉ bằng một cú nhấp và session hiện tại có đủ quyền, ứng dụng có thể chấp nhận hành động.

Clickjacking không nhất thiết cần đọc nội dung của trang bị nhúng. Chính sách same-origin thường ngăn trang cha đọc DOM của iframe khác origin, nhưng không ngăn trang cha hiển thị iframe và cố gắng điều khiển vị trí tương tác. Vì vậy, bảo vệ đọc dữ liệu cross-origin và bảo vệ chống framing giải quyết hai vấn đề khác nhau.

## 2. Những dạng UI redress cần nhận diện

| Dạng | Cách thức | Tình huống cần xem xét |
|---|---|---|
| Iframe overlay | Trang mục tiêu được đặt dưới một lớp giao diện khác | Người dùng nhấp vào nút nhạy cảm mà không nhận biết |
| Iframe opacity | Frame bị làm trong suốt hoặc gần như vô hình | Giao diện thật không hiện rõ nhưng vẫn nhận thao tác |
| Cursor/visual deception | Con trỏ hoặc chỉ dẫn trên trang ngoài đánh lạc hướng | Người dùng tưởng đang tương tác với thành phần khác |
| Double-clickjacking | Hai bước giao diện hoặc cửa sổ được thay đổi đúng thời điểm để dẫn người dùng đến thao tác không mong muốn | Luồng xác nhận có nhiều bước và phụ thuộc thời điểm nhấp |
| Drag-and-drop redress | Vùng kéo-thả của trang mục tiêu bị căn chỉnh với thao tác người dùng thực hiện ở trang ngoài | Tải tệp, di chuyển dữ liệu hoặc thay đổi thiết lập bằng drag-and-drop |
| Nested framing | Trang mục tiêu nằm trong nhiều lớp frame | Một ancestor trung gian có thể làm thay đổi ngữ cảnh nhúng |
| Likejacking / actionjacking | Lợi dụng thao tác tương tác để tạo hành động hoặc nội dung không chủ ý | Like, follow, share, subscribe hoặc xác nhận một hành động |

Các tên gọi trên mô tả biến thể và kỹ thuật giao diện. Đánh giá cần tập trung vào khả năng nhúng, hành động có thể thực hiện, trạng thái xác thực và mức độ xác nhận cần thiết, thay vì chỉ dựa vào tên biến thể.

## 3. Phân biệt clickjacking với các rủi ro trình duyệt khác

| Rủi ro | Vấn đề chính | Kiểm soát trọng tâm |
|---|---|---|
| Clickjacking | Người dùng bị lừa tương tác với giao diện bị nhúng | CSP `frame-ancestors`, X-Frame-Options và xác nhận hành động nhạy cảm |
| Cross-site scripting (XSS) | Script không đáng tin cậy chạy trong origin của ứng dụng | Output encoding, sanitization, CSP và loại bỏ sink nguy hiểm |
| Cross-site request forgery (CSRF) | Trình duyệt gửi request có thông tin xác thực ngoài ý muốn | CSRF token, SameSite cookie, kiểm tra Origin và thiết kế request |
| Open redirect | Ứng dụng chuyển người dùng đến đích không được kiểm soát | Allowlist và xác minh URL đích |
| Phishing | Người dùng bị lừa cung cấp thông tin hoặc truy cập trang giả | Xác thực domain, bảo vệ đăng nhập và nâng cao nhận thức |

Clickjacking và CSRF có thể kết hợp nhưng không đồng nghĩa. CSRF token thường vẫn được gửi trong request hợp lệ phát sinh từ thao tác trên trang đã đăng nhập; nếu người dùng bị lừa nhấp đúng nút, cơ chế CSRF đơn thuần có thể không ngăn được hành động. Ngược lại, CSP `frame-ancestors` không thay thế CSRF protection cho các request có thể bị gửi từ nguồn khác.

## 4. Xác định bề mặt có thể bị nhúng

Không phải mọi trang công khai đều có cùng mức rủi ro. Một trang bài viết tĩnh có thể không thực hiện hành động nhạy cảm, trong khi trang cài đặt bảo mật hoặc trang quản trị có thể thay đổi quyền chỉ bằng một thao tác. Inventory cần phân loại theo chức năng và trạng thái, bao gồm cả các route chỉ xuất hiện sau khi đăng nhập.

### 4.1. Các nhóm trang cần kiểm kê

| Nhóm trang | Ví dụ | Mức độ cần chú ý |
|---|---|---|
| Tài khoản | Hồ sơ, email, mật khẩu, MFA, session, privacy settings | Có thể thay đổi bảo mật hoặc thông tin cá nhân |
| Quản trị | Quản lý người dùng, role, cấu hình, tenant | Có thể tạo quyền hoặc thay đổi cấu hình quan trọng |
| Tài chính/giao dịch | Thanh toán, hoàn tiền, chuyển tiền, đặt hàng | Có thể tạo tác động tài chính hoặc nghĩa vụ nghiệp vụ |
| Xác nhận | Xóa dữ liệu, thu hồi quyền, đồng ý điều khoản | Một cú nhấp có thể xác nhận hành động khó đảo ngược |
| Tải lên/kéo-thả | Upload tệp, di chuyển tài liệu, sắp xếp nội dung | Có thể thay đổi hoặc tiết lộ dữ liệu |
| Hỗ trợ và chia sẻ | Gửi ticket, chia sẻ tài liệu, cấp quyền truy cập | Có thể tiết lộ nội dung hoặc mở quyền cho người khác |
| Đăng nhập/liên kết | Login, consent, OAuth authorization, liên kết tài khoản | Có thể ảnh hưởng danh tính hoặc quyền ứng dụng |
| Trang công khai chỉ đọc | Tin tức, tài liệu, trang giới thiệu | Thường ít tác động hơn nhưng vẫn cần đánh giá nội dung và liên kết |

### 4.2. Nguồn phát hiện

Kết hợp các nguồn sau để lập danh sách:

- Route registry, router frontend/backend và API/service catalog.
- Sitemap, điều hướng website và danh sách trang sau đăng nhập.
- CMS, hệ thống quản trị và danh sách chức năng theo role.
- Thiết kế luồng nghiệp vụ, sơ đồ xác thực và giao dịch.
- Cấu hình reverse proxy, CDN, gateway và response header.
- Log truy cập, telemetry và báo cáo lỗi đã được phê duyệt.
- Cấu hình trang nhúng hợp lệ, partner portal và tích hợp iframe.

Không chỉ kiểm tra trang chủ hoặc route được liên kết từ menu. Một route quản trị có thể không xuất hiện trong điều hướng thông thường nhưng vẫn truy cập được khi người dùng có session hợp lệ.

### 4.3. Trạng thái và hành động cần ghi nhận

Với mỗi trang, xác định:

- Có thể truy cập ẩn danh hay cần xác thực?
- Có thể được nhúng trong frame hay không?
- Nếu được nhúng, origin nào được phép và lý do nghiệp vụ là gì?
- Trang có hành động thay đổi trạng thái, cấp quyền hoặc xử lý dữ liệu nhạy cảm không?
- Hành động có yêu cầu xác nhận bổ sung, re-authentication hoặc step-up authentication không?
- Trang có nhiều trạng thái như xem, chỉnh sửa, xác nhận, hoàn tất hoặc lỗi không?
- Có luồng kéo-thả, double-click, consent hoặc popup không?

Một trang có thể ít rủi ro ở trạng thái đọc nhưng rủi ro cao khi hiển thị form hoặc nút thay đổi trạng thái. Ghi nhận hành động và trạng thái riêng khi chính sách framing khác nhau hoặc khi cần kiểm soát theo luồng.

## 5. HTTP response header bảo vệ framing

### 5.1. Content-Security-Policy `frame-ancestors`

Chỉ thị CSP `frame-ancestors` xác định những origin nào được phép nhúng tài liệu hiện tại trong frame, iframe, object hoặc embed. Đây là kiểm soát chính được khuyến nghị cho trình duyệt hiện đại.

Ví dụ chặn mọi framing:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Ví dụ chỉ cho phép cùng origin:

```http
Content-Security-Policy: frame-ancestors 'self'
```

Ví dụ cho phép ứng dụng portal cụ thể nhúng:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

Các quy tắc quan trọng:

- `'none'` chặn mọi ancestor framing.
- `'self'` chỉ cho phép cùng origin với tài liệu được bảo vệ.
- Có thể khai báo origin cụ thể nếu nghiệp vụ cần nhúng từ website khác.
- Mọi ancestor trong chuỗi frame phải thỏa mãn chính sách; chỉ kiểm tra frame cha trực tiếp là chưa đủ.
- Không dùng wildcard rộng hoặc cho phép mọi subdomain nếu không có nhu cầu và kiểm soát domain tương ứng.
- `frame-ancestors` phải được gửi trong HTTP response header; không có hiệu lực khi đặt trong thẻ `<meta>`.
- Chỉ thị này không kế thừa từ `default-src`; cần khai báo tường minh.

Nếu chỉ cho phép một portal của đối tác, hãy dùng origin chính xác gồm scheme và hostname, thêm port nếu khác mặc định. Tránh cho phép domain mà bên thứ ba hoặc người dùng không đáng tin có thể tạo subdomain, vì quyền kiểm soát subdomain có thể trở thành đường vòng để nhúng trang.

### 5.2. X-Frame-Options

`X-Frame-Options` là header cũ nhưng vẫn hữu ích cho khả năng tương thích với một số trình duyệt cũ:

```http
X-Frame-Options: DENY
```

Hoặc:

```http
X-Frame-Options: SAMEORIGIN
```

- `DENY`: không cho phép trang được hiển thị trong frame.
- `SAMEORIGIN`: chỉ cho phép frame cùng origin theo cách diễn giải của trình duyệt.
- `ALLOW-FROM`: đã lỗi thời và không được hỗ trợ nhất quán; không dùng làm cơ chế allowlist hiện đại.

Với ứng dụng hiện đại, ưu tiên CSP `frame-ancestors`. Có thể gửi thêm `X-Frame-Options` để hỗ trợ trình duyệt cũ, nhưng phải kiểm thử để tránh xung đột với nhu cầu nhúng hợp lệ. Trong trình duyệt hiện đại, khi CSP `frame-ancestors` có mặt, nó được ưu tiên hơn X-Frame-Options theo hành vi chuẩn; không dựa vào điều này để bỏ qua kiểm thử tương thích.

### 5.3. Phân biệt `frame-ancestors` và `frame-src`

Hai chỉ thị có hướng kiểm soát khác nhau:

| Chỉ thị | Kiểm soát | Ví dụ câu hỏi |
|---|---|---|
| `frame-ancestors` | Ai được phép nhúng trang hiện tại? | Website nào có thể đặt ứng dụng này trong iframe? |
| `frame-src` | Trang hiện tại được phép tải frame từ đâu? | Ứng dụng này có thể nhúng iframe từ domain nào? |

`frame-src` không thay thế `frame-ancestors`. Một trang có thể bị chặn nhúng bởi chính sách `frame-ancestors` ngay cả khi trang cha cho phép tải nội dung từ domain đó trong `frame-src` của nó.

## 6. Chính sách nhúng có chủ đích

Một số sản phẩm cần được nhúng hợp lệ, ví dụ dashboard đối tác, widget hỗ trợ, trang thanh toán hoặc nội dung được chia sẻ. Không nên mở framing toàn cục chỉ để hỗ trợ một tích hợp.

Với mỗi origin được phép nhúng, ghi nhận:

- Tên tổ chức và owner của origin.
- Mục đích nghiệp vụ và route được phép nhúng.
- Scheme, hostname và port chính xác.
- Cách xác minh quyền kiểm soát domain và quy trình thay đổi DNS.
- Dữ liệu được hiển thị và loại hành động người dùng có thể thực hiện.
- Cách xác thực, session và cookie hoạt động trong iframe.
- Ngày hết hạn hoặc lịch rà soát tích hợp.

Nếu chỉ một số route cần nhúng, cấu hình header theo route hoặc response policy tương ứng. Tránh cho phép toàn bộ ứng dụng được nhúng chỉ vì một widget cần thiết. Nếu có thể, thiết kế một trang embed riêng với dữ liệu và quyền tối thiểu, không dùng trực tiếp trang quản trị hoặc trang cài đặt đầy đủ.

### 6.1. Rủi ro từ wildcard và subdomain

Cho phép `https://*.example.com` có thể mở rộng quyền nhúng sang mọi subdomain, kể cả subdomain thử nghiệm, subdomain cũ hoặc subdomain có nội dung do người dùng kiểm soát. Chỉ dùng wildcard khi có quy trình quản lý toàn bộ subdomain và đánh giá được mức tin cậy của chúng.

Nếu một subdomain được dùng cho nội dung không đáng tin cậy, không nên cho phép nó làm ancestor của trang nhạy cảm. Ưu tiên allowlist origin cụ thể và rà soát định kỳ danh sách này.

## 7. Cookie, session và xác nhận hành động

Clickjacking thường khai thác việc trình duyệt đã có session hợp lệ. Cookie có thuộc tính `SameSite` có thể ảnh hưởng đến việc cookie được gửi trong ngữ cảnh iframe cross-site, nhưng đây là lớp bảo vệ bổ sung và không thay thế frame policy.

### 7.1. SameSite cookie

- `SameSite=Strict` hạn chế gửi cookie trong các ngữ cảnh cross-site và có thể ảnh hưởng đến điều hướng hoặc tích hợp hợp lệ.
- `SameSite=Lax` thường không gửi cookie trong subresource request hoặc iframe cross-site, nhưng cho phép một số điều hướng top-level an toàn.
- `SameSite=None; Secure` cho phép cookie được gửi trong ngữ cảnh cross-site khi trình duyệt chấp nhận, thường cần cho một số tích hợp nhúng.

Hành vi thực tế phụ thuộc trình duyệt, chính sách quyền riêng tư và ngữ cảnh request. Không giả định SameSite luôn ngăn clickjacking; nếu ứng dụng cần cookie cross-site để hoạt động trong iframe, thao tác nhạy cảm vẫn phải được bảo vệ bằng CSP và xác nhận phía server.

Cookie session nên có `Secure` và `HttpOnly` phù hợp. Các thuộc tính này bảo vệ cookie khỏi một số kiểu truy cập hoặc truyền tải không an toàn, nhưng không tự ngăn người dùng bị lừa nhấp vào giao diện trong session hiện tại.

### 7.2. Xác nhận lại thao tác nhạy cảm

Đối với thao tác có tác động lớn, không nên dựa vào một nút duy nhất trong trang đã đăng nhập. Có thể yêu cầu:

- Xác nhận lại bằng một màn hình thể hiện rõ đối tượng và hậu quả.
- Nhập lại mật khẩu hoặc step-up authentication cho hành động nhạy cảm.
- Xác nhận bằng OTP, WebAuthn hoặc phương thức phù hợp với mức rủi ro.
- Transaction confirmation gắn với nội dung cụ thể, ví dụ số tiền và người nhận.
- Thông báo sau thao tác và cơ chế hủy/khôi phục khi nghiệp vụ cho phép.

Xác nhận bổ sung cần được kiểm tra ở server và gắn với hành động cụ thể. Một hộp thoại JavaScript đơn giản hoặc nút “Bạn chắc chắn?” không đủ nếu người dùng vẫn có thể bị lừa nhấp vào nút xác nhận.

### 7.3. Chống thao tác lặp và giới hạn quyền

Với thao tác tạo giao dịch, xóa dữ liệu hoặc cấp quyền, dùng idempotency, kiểm tra quyền theo đối tượng, giới hạn số lượng và audit. Một thao tác clickjacking thành công không nên có khả năng tự động lặp nhiều lần hoặc mở rộng sang nhiều tài khoản.

## 8. Các biện pháp phía ứng dụng và giới hạn của chúng

### 8.1. JavaScript frame-busting

Một số ứng dụng cũ dùng JavaScript để kiểm tra `window.top !== window.self` rồi cố gắng thoát khỏi frame. Đây không phải kiểm soát đáng tin cậy duy nhất: script có thể không chạy, bị sandbox hoặc bị can thiệp bởi ngữ cảnh nhúng, và có thể gây lỗi cho tích hợp hợp lệ.

Nếu còn duy trì frame-busting vì lý do tương thích, hãy xem nó là lớp phụ. Quyết định cho phép framing phải được thực thi bằng HTTP response header từ server hoặc gateway.

### 8.2. Iframe sandbox

Thuộc tính `sandbox` trên iframe do trang nhúng đặt có thể giới hạn một số khả năng của tài liệu con, chẳng hạn script, form submission, popup hoặc điều hướng top-level tùy token được cấp. Đây là kiểm soát của bên nhúng đối với iframe của họ; ứng dụng được nhúng không thể dựa vào việc mọi website khác sẽ đặt sandbox đúng cách.

Khi tổ chức chủ động nhúng nội dung bên thứ ba, cần dùng `sandbox` với quyền tối thiểu và chỉ mở các token thực sự cần. Không thêm `allow-scripts`, `allow-same-origin`, `allow-forms` hoặc quyền khác theo mặc định nếu chưa đánh giá. Với nội dung do chính tổ chức cung cấp, cấu hình sandbox cần được kiểm thử vì một số tổ hợp token có thể làm giảm hiệu lực cô lập.

### 8.3. Permissions Policy và các header khác

`Permissions-Policy` có thể giới hạn quyền sử dụng một số tính năng trình duyệt như camera, microphone hoặc geolocation trong tài liệu và frame. Nó không thay thế `frame-ancestors` và không phải cơ chế chống clickjacking tổng quát.

`Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` và các chính sách cross-origin khác giải quyết những ranh giới trình duyệt riêng. Không nên coi chúng là thay thế cho CSP `frame-ancestors` hoặc X-Frame-Options.

## 9. Kiểm kê header và cấu hình theo từng route

Một website có thể có nhiều lớp phát response: ứng dụng, reverse proxy, CDN, API gateway và nền tảng hosting. Header được cấu hình ở một lớp có thể bị lớp khác ghi đè hoặc loại bỏ. Vì vậy, cần kiểm tra response thực tế mà trình duyệt nhận được.

| Hạng mục | Nội dung cần ghi nhận | Bằng chứng |
|---|---|---|
| Route | URL pattern, method và trạng thái đăng nhập | Route registry và danh sách chức năng |
| Framing policy | `frame-ancestors`, `X-Frame-Options` | HTTP response header theo từng route |
| Allowed ancestors | Origin được phép, lý do và owner | Allowlist được phê duyệt |
| Header source | App, proxy, CDN hay gateway đặt header | Cấu hình triển khai và response thực tế |
| Cookie | SameSite, Secure, HttpOnly và Domain/Path | Set-Cookie đã được làm sạch |
| Action sensitivity | Hành động, dữ liệu và mức tác động | Luồng nghiệp vụ và phân loại dữ liệu |
| Authentication | Session, re-authentication và step-up | Cấu hình IdP và logic ứng dụng |
| Embed use case | Widget, partner portal hoặc payment frame | Tài liệu tích hợp và hợp đồng owner |
| Browser support | Trình duyệt/phiên bản được hỗ trợ | Ma trận tương thích và kết quả test |
| Monitoring | CSP report, log thay đổi header và frame errors | Telemetry, report endpoint và audit |
| Ownership | Owner route, security contact và approver | Service catalog hoặc hồ sơ vận hành |

### 9.1. Kiểm tra response thực tế

Có thể dùng công cụ HTTP trong phạm vi được phép để xem header của route:

```bash
curl -sSI https://app.example.com/account/security
```

Lệnh chỉ đọc response header cho URL cụ thể. Kết quả có thể khác theo CDN, cache, redirect, thiết bị hoặc trạng thái xác thực. Cần kiểm tra đúng route và môi trường; nếu cần session, dùng trình duyệt hoặc tài khoản thử nghiệm được phê duyệt.

Kiểm tra cả response sau redirect và trang cuối. Không chỉ xem header của trang chủ vì route quản trị, trang lỗi, trang xác nhận và route do framework tạo có thể có chính sách khác.

## 10. Kiểm thử clickjacking có phạm vi

Kiểm thử phải giới hạn theo domain, route, môi trường và chức năng được phê duyệt. Ưu tiên staging với tài khoản thử nghiệm và dữ liệu giả lập. Không dựng trang lừa người dùng thật hoặc thực hiện thao tác có tác động trên tài khoản production.

Các bước xác minh phù hợp:

1. Lập danh sách route có hành động nhạy cảm và route được phép nhúng.
2. Kiểm tra response header `Content-Security-Policy` và `X-Frame-Options` của từng route.
3. Xác nhận `frame-ancestors` đúng với chính sách và mọi ancestor trong chuỗi frame.
4. Dùng một trang kiểm thử do tổ chức kiểm soát để xác minh trình duyệt chặn hoặc cho phép framing theo đúng allowlist.
5. Kiểm tra các route sau đăng nhập bằng tài khoản thử nghiệm và session được cấp riêng.
6. Xác minh các thao tác nhạy cảm có bước xác nhận hoặc step-up phù hợp.
7. Kiểm tra luồng nhúng hợp lệ không bị phá vỡ bởi CSP/X-Frame-Options.
8. Kiểm tra header tại CDN, proxy, gateway và backend để phát hiện ghi đè hoặc thiếu nhất quán.
9. Ghi lại trình duyệt, phiên bản, route, response header và kết quả quan sát.

Không dùng overlay để lừa nhân viên hoặc khách hàng thực hiện thao tác. Nếu cần chứng minh hành vi UI, dùng trang thử nghiệm, nội dung vô hại và nút không có tác động nghiệp vụ. Không thu thập session cookie hoặc thông tin đăng nhập trong quá trình kiểm tra.

### 10.1. Kiểm thử CSP ở chế độ report

`Content-Security-Policy-Report-Only` không phải cơ chế chặn framing. Không dựa vào chế độ này để bảo vệ hoặc xác minh hiệu lực của `frame-ancestors`; hãy triển khai chỉ thị trong HTTP response header thực thi và kiểm tra bằng một trang iframe thử nghiệm do tổ chức kiểm soát. Có thể dùng Report-Only để quan sát tác động của các chỉ thị CSP khác, nhưng không suy ra rằng frame policy đang được thực thi chỉ vì đã nhận được CSP report.

Report endpoint cần bảo vệ khỏi dữ liệu không cần thiết và lượng báo cáo lớn. Báo cáo CSP có thể chứa URL hoặc thông tin ngữ cảnh; cần áp dụng chính sách privacy, rate limit và retention phù hợp.

## 11. Ưu tiên phát hiện và xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Trang quản trị không có frame protection | Có thể bị nhúng và lừa người dùng thao tác với quyền quản trị | Đặt `frame-ancestors 'none'` hoặc chính sách hẹp đã phê duyệt |
| Trang cài đặt tài khoản cho phép mọi origin nhúng | Có thể thay đổi email, MFA hoặc quyền chia sẻ ngoài ý muốn | Chặn framing hoặc allowlist origin cụ thể |
| CSP chỉ có `frame-src` mà thiếu `frame-ancestors` | Trang hiện tại vẫn có thể bị website khác nhúng | Bổ sung chỉ thị `frame-ancestors` trong response header |
| Dùng `X-Frame-Options: ALLOW-FROM` | Trình duyệt có thể bỏ qua chính sách dự kiến | Dùng CSP `frame-ancestors`; XFO chỉ bổ sung cho legacy |
| Allowlist wildcard bao phủ subdomain không được quản lý | Subdomain yếu có thể trở thành ancestor hợp lệ | Thu hẹp origin và rà soát quyền kiểm soát subdomain |
| Chỉ dựa vào JavaScript frame-busting | Có thể bị vô hiệu hóa hoặc hoạt động không nhất quán | Thực thi frame policy ở HTTP header |
| Hành động nhạy cảm chỉ cần một cú nhấp | Người dùng bị lừa có thể xác nhận thao tác | Thêm xác nhận gắn với giao dịch và step-up khi phù hợp |
| Header được đặt ở backend nhưng bị proxy ghi đè | Response thực tế không còn chính sách mong muốn | Kiểm tra end-to-end và chuẩn hóa cấu hình header |
| Route nhạy cảm hoặc trang lỗi thiếu header | Một phần bề mặt vẫn có thể bị nhúng | Áp dụng policy nhất quán theo route và trạng thái |
| SameSite được xem là biện pháp duy nhất | Một số ngữ cảnh hoặc tích hợp vẫn có thể cho phép thao tác | Dùng frame protection và authorization phía server |

Ưu tiên cao với trang quản trị, cài đặt bảo mật, consent, giao dịch và thao tác có tác động khó đảo ngược. Trang chỉ đọc có thể có mức ưu tiên thấp hơn, nhưng vẫn cần xác định chính sách framing và tránh lộ dữ liệu khi được nhúng.

## 12. Ví dụ cấu hình và bản ghi inventory

### 12.1. Ví dụ response policy

Với trang không có nhu cầu nhúng:

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
```

Với một trang embed chuyên biệt chỉ cho phép portal đã xác định:

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'self' https://portal.example.com
```

Đây là ví dụ rút gọn; CSP thực tế cần bao gồm các chỉ thị phù hợp với ứng dụng và được kiểm thử để không vô tình nới lỏng các chính sách khác. Không sao chép nguyên header mẫu vào production nếu chưa xác định các nguồn script, style, image, connect và yêu cầu nhúng thực tế.

### 12.2. Ví dụ bản ghi clickjacking surface

```yaml
clickjacking_surface:
  id: BROWSER-FRAME-ADMIN-001
  service: admin-portal
  route: /admin/security-settings
  environment: production
  page_classification:
    authentication: required
    actions:
      - change-mfa-policy
      - update-session-settings
    sensitivity: high
  framing:
    allowed: false
    csp_frame_ancestors: "'none'"
    x_frame_options: DENY
    header_owner: edge-security-policy
  session:
    cookie_secure: true
    cookie_httponly: true
    cookie_samesite: Lax
  action_controls:
    object_level_authorization: required
    step_up_for_sensitive_changes: enabled
    audit: enabled
  dependencies:
    - admin-frontend
    - identity-provider
    - edge-proxy
  ownership:
    owner_team: identity-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: route-registry-and-http-response-review
    validation_status: owner-confirmed
```

Các giá trị trên chỉ minh họa cấu trúc. Cần kiểm tra response header thực tế ở mọi lớp, trạng thái cookie trên trình duyệt được hỗ trợ và logic server-side của các thao tác. `step_up_for_sensitive_changes: enabled` cần có bằng chứng từ luồng xác thực, không chỉ là cấu hình được khai báo.

## 13. Vòng đời và giám sát thay đổi

Chính sách framing có thể thay đổi khi thêm partner portal, chuyển domain, đổi CDN, tạo route mới hoặc sửa cấu hình xác thực. Cần đưa kiểm soát clickjacking vào quy trình thiết kế và phát hành giao diện.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định route, chức năng, owner và nhu cầu nhúng.
2. **Phân loại:** đánh giá hành động, dữ liệu, session và mức tác động.
3. **Thiết kế:** chọn CSP `frame-ancestors`, X-Frame-Options và kiểm soát hành động.
4. **Phê duyệt:** xác nhận origin nhúng, owner và phạm vi route nếu có ngoại lệ.
5. **Triển khai:** cấu hình header ở lớp chịu trách nhiệm và kiểm tra response thực tế.
6. **Vận hành:** giám sát thay đổi header, origin, route và lỗi nhúng hợp lệ.
7. **Rà soát:** xác minh origin còn cần thiết, subdomain còn được quản lý và browser support.
8. **Ngừng tích hợp:** xóa origin khỏi allowlist và thu hồi quyền liên quan.

Các thay đổi cần theo dõi gồm route nhạy cảm mới, CSP bị nới lỏng, origin mới trong `frame-ancestors`, wildcard được thêm, X-Frame-Options bị loại bỏ, thay đổi SameSite cookie, proxy/CDN thay đổi header và chức năng nhúng mới.

Chỉ số có thể theo dõi:

- Tỷ lệ route nhạy cảm có frame policy được xác minh.
- Số route production không có `frame-ancestors` hoặc X-Frame-Options theo chính sách.
- Số origin bên ngoài được phép nhúng và số ngoại lệ quá hạn rà soát.
- Số thay đổi CSP/header không gắn với release hoặc approval.
- Tỷ lệ luồng nhúng hợp lệ được kiểm thử trên browser support matrix.
- Số phát hiện liên quan đến hành động nhạy cảm thiếu step-up hoặc transaction confirmation.

Chỉ số cần có phạm vi và mẫu số rõ ràng. Nếu inventory chưa bao phủ route sau đăng nhập, route do CMS tạo hoặc giao diện quản trị riêng, tỷ lệ bảo vệ không phản ánh toàn bộ bề mặt trình duyệt.

## 14. Checklist kiểm kê clickjacking surface

- [ ] Đã lập danh sách route công khai, route sau đăng nhập và trang quản trị.
- [ ] Đã phân loại thao tác nhạy cảm như đổi MFA, cấp quyền, thanh toán, xóa và chia sẻ.
- [ ] Đã xác định trang nào cần được nhúng hợp lệ và origin nào được phép.
- [ ] Route không cần nhúng có CSP `frame-ancestors 'none'` hoặc chính sách tương đương.
- [ ] Route chỉ cho phép cùng origin dùng `frame-ancestors 'self'` phù hợp.
- [ ] Origin bên ngoài được khai báo chính xác, có owner và lý do nghiệp vụ.
- [ ] Không dùng wildcard rộng hoặc `X-Frame-Options: ALLOW-FROM` làm kiểm soát chính.
- [ ] `frame-ancestors` được gửi trong HTTP response header, không đặt trong meta tag.
- [ ] Đã phân biệt `frame-ancestors` với `frame-src`.
- [ ] Đã kiểm tra toàn bộ ancestor chain và response thực tế qua CDN/proxy/gateway.
- [ ] Cookie session có thuộc tính phù hợp; SameSite không bị xem là biện pháp duy nhất.
- [ ] Hành động nhạy cảm có authorization phía server và xác nhận bổ sung phù hợp.
- [ ] Iframe do tổ chức nhúng dùng sandbox và quyền tối thiểu khi thích hợp.
- [ ] JavaScript frame-busting không phải lớp bảo vệ duy nhất.
- [ ] Kiểm thử dùng trang, tài khoản và dữ liệu thử nghiệm trong phạm vi được duyệt.
- [ ] CSP/header và allowlist origin được theo dõi, phê duyệt và rà soát định kỳ.

## Kết luận

Clickjacking khai thác khả năng nhúng giao diện để khiến người dùng tương tác với trang đã đăng nhập mà không nhận ra mục tiêu thực. Bề mặt cần kiểm kê gồm route, trạng thái session, thao tác nhạy cảm, origin được phép nhúng và các lớp hạ tầng tạo HTTP response. CSP `frame-ancestors` là kiểm soát chính để giới hạn ancestor; X-Frame-Options có thể hỗ trợ trình duyệt cũ. Cookie SameSite, xác nhận giao dịch, step-up authentication, authorization phía server và sandbox cho iframe do tổ chức nhúng là các lớp bổ sung theo ngữ cảnh. Khi chính sách được áp dụng nhất quán, kiểm tra trên response thực tế và gắn với owner cùng vòng đời thay đổi, tổ chức có thể giảm nguy cơ giao diện hợp lệ bị lợi dụng để tạo hành động ngoài ý muốn.
