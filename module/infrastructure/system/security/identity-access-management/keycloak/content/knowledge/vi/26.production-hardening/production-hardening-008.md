# CSRF, clickjacking, XSS và chính sách nội dung

Trang đăng nhập và trang quản lý danh tính là những bề mặt mà người dùng thường nhập mật khẩu, đăng ký MFA hoặc xác nhận thay đổi nhạy cảm. Một trình duyệt đã có session cũng có thể tự gửi cookie khi đi tới các endpoint liên quan. Vì vậy, bảo vệ Keycloak trên trình duyệt cần xem xét đồng thời CSRF, clickjacking, XSS và cách trình duyệt thực thi các security header.

Bài học thuộc chương **Bảo vệ sản xuất**, tập trung vào các luồng của Keycloak, theme tùy chỉnh và ứng dụng tích hợp OIDC/SAML. Các nguyên tắc áp dụng cho mọi nền tảng ứng dụng, không phụ thuộc ngôn ngữ hoặc framework.

Sau bài học, người học có thể:

- Phân biệt hành vi mà CSRF, clickjacking và XSS khai thác.
- Xác định vai trò của state, nonce, PKCE, cookie và các cơ chế chống giả mạo request.
- Đọc CSP mà không nhầm `frame-src` với `frame-ancestors`.
- Bảo vệ theme, nội dung tùy biến và trang quản trị khỏi XSS.
- Thay đổi security header có kiểm thử để không làm hỏng OIDC, SAML hoặc chức năng iframe hợp lệ.

## 1. Ba loại tấn công, ba điều kiện khác nhau

| Loại | Điều kiện thường bị khai thác | Hậu quả điển hình | Lớp phòng vệ chính |
|---|---|---|---|
| CSRF | Trình duyệt gửi một request mang trạng thái xác thực mà người dùng không có chủ đích thực hiện | Thao tác tài khoản hoặc hành động trái ý người dùng | Ràng buộc request với phiên/flow, token chống CSRF, kiểm tra ngữ cảnh, SameSite phù hợp |
| Clickjacking | Trang nhạy cảm được nhúng và che phủ trong giao diện do bên khác điều khiển | Người dùng nhấp hoặc nhập vào mục tiêu mà họ không nhận biết đúng | CSP `frame-ancestors`, X-Frame-Options khi phù hợp, thiết kế không nhúng trang nhạy cảm |
| XSS | Dữ liệu không đáng tin trở thành mã chạy trong origin đáng tin | Đọc dữ liệu, thao tác dưới phiên hiện tại, chiếm luồng đăng nhập | Encoding theo ngữ cảnh, API DOM an toàn, kiểm soát theme/dependency và CSP |

Một lớp không thay thế toàn bộ lớp khác. Chặn iframe không tự ngăn CSRF. Một anti-CSRF token có thể không bảo vệ được trang đã bị XSS vì mã độc chạy cùng origin có thể đọc hoặc sử dụng những dữ liệu mà trang hợp lệ được dùng.

## 2. Xác định origin và bề mặt nhạy cảm

Origin trình duyệt gồm scheme, hostname và port. Hai trang khác path nhưng cùng ba thành phần này thường có cùng origin; hai subdomain khác nhau là hai origin khác nhau.

Cần phân biệt origin với site trong chính sách cookie. Hai subdomain có thể khác origin nhưng vẫn được coi là cùng site theo quy tắc trình duyệt. Vì vậy, một subdomain ít được bảo vệ không được xem là vô hại chỉ vì không phải hostname đăng nhập.

Bề mặt cần xem xét trong hệ thống Keycloak gồm:

- Trang đăng nhập, đăng ký, reset mật khẩu và xác minh email.
- Các bước required action, đăng ký/xóa yếu tố xác thực và thao tác tài khoản.
- Account Console và Admin Console.
- Luồng identity brokering, liên kết tài khoản và đăng nhập liên kết.
- Theme tùy chỉnh, thông điệp bản địa hóa, trường hồ sơ và nội dung từ provider.
- Callback OIDC, SAML và trang ứng dụng xử lý phiên sau đăng nhập.

Không chỉ kiểm tra trang login đầu tiên. Một trường hồ sơ hiển thị an toàn ở Account Console nhưng bị đưa vào HTML thô trong theme email hoặc trang quản trị tùy chỉnh vẫn cần được xử lý.

## 3. CSRF: trình duyệt mang trạng thái xác thực tới một request

Một website khác có thể khiến trình duyệt gửi request tới hệ thống danh tính. Tùy loại request, cookie và chính sách trình duyệt, request có thể mang trạng thái mà nạn nhân đang có.

```mermaid
sequenceDiagram
    participant U as Trình duyệt đã có phiên
    participant BAD as Trang do bên khác điều khiển
    participant KC as Endpoint nhạy cảm
    U->>BAD: Mở trang
    BAD-->>U: Nội dung kích hoạt request
    U->>KC: Request có thể mang cookie theo chính sách trình duyệt
    Note over KC: Phải xác minh request thuộc đúng phiên và đúng flow
    Note over KC: Cookie tồn tại chưa chứng minh ý chí thực hiện thao tác
```

Keycloak có các cơ chế bảo vệ trong những flow được sản phẩm triển khai. Khi mở rộng theme, provider hoặc luồng xác thực, phải giữ nguyên các ràng buộc mà flow cần, thay vì chỉ sao chép phần giao diện nhìn thấy.

### Những nguyên tắc cần giữ

- Không thực hiện thay đổi nhạy cảm chỉ vì một request đọc thông thường đã tới endpoint.
- Không loại bỏ trường ẩn, tham số flow hoặc cơ chế ràng buộc phiên mà form gốc cần.
- Không tạo endpoint mở rộng nhận lệnh thay đổi rồi chỉ kiểm tra “đã có cookie”.
- Không bỏ qua kiểm tra request/flow khi sửa lỗi tương thích.
- Yêu cầu xác thực lại hoặc xác nhận phù hợp cho những thao tác đặc biệt nhạy cảm theo thiết kế.

Tên cookie, tham số và chi tiết kiểm tra phụ thuộc phiên bản/flow. Không hardcode cơ chế nội bộ dựa trên một mẫu quan sát ở phiên bản cũ rồi dùng nó thay cho API hoặc flow được hỗ trợ.

## 4. State, nonce và PKCE không phải cùng một công cụ

Ứng dụng OIDC cũng phải bảo vệ phần flow thuộc trách nhiệm của mình.

| Thành phần | Vai trò chính | Giới hạn cần nhớ |
|---|---|---|
| `state` | Liên kết authorization response với giao dịch đăng nhập của ứng dụng và hỗ trợ chống giả mạo flow | Cần sinh, lưu, kiểm tra và ràng buộc đúng; một giá trị hằng không tạo bảo vệ hữu ích |
| `nonce` | Liên kết ID token với yêu cầu/ngữ cảnh đăng nhập theo flow và kiểm tra việc phát lại liên quan | Không phải cơ chế chống CSRF tổng quát cho mọi API hoặc form |
| PKCE | Ràng buộc việc đổi authorization code với bên giữ code verifier | Không làm redirect URI tùy ý hoặc callback có open redirect trở nên an toàn |
| Anti-CSRF token của ứng dụng | Ràng buộc request thay đổi trạng thái với phiên/ngữ cảnh của ứng dụng | Không tự bảo vệ endpoint nằm ngoài phạm vi áp dụng hoặc trang đã bị XSS |

Tùy flow và thư viện, những cơ chế này được phối hợp theo yêu cầu giao thức. Nên dùng thư viện/giao thức được hỗ trợ và kiểm thử cả trường hợp response không thuộc một giao dịch đang chờ.

### Login CSRF và liên kết tài khoản

Không chỉ các thao tác “đổi mật khẩu” mới liên quan đến CSRF. Một luồng đăng nhập hoặc liên kết identity provider sai có thể làm người dùng kết thúc trong một tài khoản không đúng dự định hoặc gắn sai danh tính.

Với identity brokering và account linking, cần giữ các kiểm tra phiên, state và xác nhận danh tính mà flow yêu cầu. Không dùng một URL liên kết có thể gọi tự do từ bất kỳ ngữ cảnh nào để thực hiện thay đổi tài khoản.

Ứng dụng tạo phiên sau callback cũng cần kiểm tra đúng issuer, chữ ký, audience, thời gian và các điều kiện của flow; state không thay thế xác thực token.

## 5. Cookie, SameSite và CORS hỗ trợ đến đâu?

### Cookie

`Secure`, `HttpOnly`, `SameSite`, domain và path có vai trò khác nhau:

- `Secure` giới hạn việc gửi cookie theo kết nối bảo mật mà trình duyệt áp dụng.
- `HttpOnly` ngăn JavaScript đọc trực tiếp cookie đó qua API thông thường.
- `SameSite` ảnh hưởng việc gửi cookie trong các ngữ cảnh cross-site.
- Domain/path ảnh hưởng phạm vi gửi cookie, nhưng không nên được xem như một ranh giới phân quyền hoàn chỉnh giữa các ứng dụng.

Nếu XSS chạy trong origin nhạy cảm, `HttpOnly` vẫn không ngăn mã độc gửi thao tác mà trình duyệt tự mang cookie theo. Nó giảm một khả năng đánh cắp trực tiếp, không làm XSS mất tác động.

Không sửa tùy tiện cookie của Keycloak tại proxy. Flow đăng nhập liên kết, callback và chức năng trình duyệt có thể phụ thuộc thuộc tính cookie phù hợp. Khi cần thay đổi, xác minh khả năng được hỗ trợ và kiểm thử các trình duyệt/flow trong phạm vi.

### SameSite

SameSite là một lớp hữu ích nhưng không thay thế ràng buộc giao dịch. Các trình duyệt, phương thức request và flow có hành vi khác nhau. Những subdomain cùng site cũng có thể làm giả định “khác origin là cookie không được gửi” trở nên sai.

### CORS

CORS chủ yếu điều khiển việc JavaScript ở origin khác được phép đọc response và các bước liên quan do trình duyệt thực thi. Nó không bảo đảm rằng mọi request gây tác động đều bị ngăn gửi đi.

Web Origins của Keycloak không phải chính sách chống CSRF tổng quát, không tự cấu hình CORS cho API nghiệp vụ và không ràng buộc một chương trình gọi HTTP ngoài trình duyệt.

## 6. Clickjacking: hạn chế ai được nhúng trang nhạy cảm

Trong clickjacking, người dùng có thể nhìn thấy nội dung do kẻ tấn công dựng lên nhưng thao tác thực tế lại rơi vào một trang nhạy cảm được nhúng bên dưới hoặc che phủ.

Lớp phòng vệ quan trọng là chính sách được gửi trong HTTP response của trang bị nhúng:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Chính sách trên biểu thị không cho trang được nhúng bởi ancestor nào. Một lựa chọn khác là chỉ cho những ancestor cụ thể theo nhu cầu đã đánh giá.

Ví dụ này minh họa một directive, không phải CSP hoàn chỉnh cho mọi trang Keycloak. Không áp dụng nó toàn cục trước khi kiểm tra những endpoint/chức năng thật sự cần iframe.

### `frame-ancestors` khác `frame-src`

| Directive | Câu hỏi được trả lời |
|---|---|
| `frame-ancestors` | Những trang/origin nào được phép nhúng trang hiện tại? |
| `frame-src` | Trang hiện tại được phép tải frame từ nguồn nào? |

Đặt `frame-src 'none'` không đồng nghĩa với ngăn website khác nhúng trang hiện tại. Tương tự, cấu hình `frame-ancestors` không tự giới hạn mọi tài nguyên mà trang được tải.

`frame-ancestors` cần được cung cấp theo cơ chế HTTP header thích hợp; không dựa vào một thẻ meta trong theme để thay thế hoàn toàn bảo vệ này.

### X-Frame-Options

`X-Frame-Options` có thể hỗ trợ tương thích theo trình duyệt với các giá trị như `DENY` hoặc `SAMEORIGIN`. Cần giữ ý định nhất quán với CSP và kiểm tra đối tượng trình duyệt được hỗ trợ.

Không dựa vào một giá trị tùy ý để biểu diễn allowlist nhiều origin nếu trình duyệt không hỗ trợ nó. CSP `frame-ancestors` cung cấp mô hình chính sách phù hợp hơn cho các trường hợp cần danh sách nguồn được kiểm soát.

### Những chức năng có thể bị ảnh hưởng

Một số cơ chế kiểm tra phiên, silent SSO hoặc logout frontchannel có thể dùng iframe tùy thư viện và cấu hình. Chính sách chặn frame tuyệt đối có thể làm hỏng chúng.

Không giải quyết bằng cách mở mọi trang đăng nhập/quản trị cho mọi ancestor. Hãy xác định endpoint cần nhúng, origin cần thiết và cách triển khai được phiên bản hỗ trợ. Nếu không đáp ứng được ranh giới an toàn, cân nhắc flow chuyển hướng cấp cao thay cho nhúng trang nhạy cảm.

## 7. XSS: dữ liệu không đáng tin trở thành mã

XSS có thể phát sinh từ dữ liệu lưu bền, dữ liệu phản chiếu trong request hoặc thao tác DOM phía trình duyệt. Trong hệ thống danh tính, hậu quả có thể vượt xa việc thay một đoạn chữ trên màn hình.

Mã chạy ở origin nhạy cảm có thể đọc dữ liệu mà trang được phép đọc, điều khiển giao diện, gửi thao tác hoặc can thiệp luồng nhập credential. Vì thế, bảo vệ mật khẩu bằng HTTPS vẫn chưa đủ nếu nội dung tại trang bị chèn mã.

### Các nguồn cần kiểm soát

- Tên hiển thị, thuộc tính hồ sơ và giá trị từ user federation.
- Thông điệp lỗi, tham số chuyển hướng và dữ liệu query/hash.
- Nội dung bản địa hóa hoặc thông điệp tùy chỉnh có khả năng chứa markup.
- Logo, đường dẫn tài nguyên và cấu hình theme.
- Dữ liệu do provider hoặc endpoint mở rộng trả về.
- Dependency JavaScript/CSS và artifact theme được triển khai.

Dữ liệu đến từ LDAP, một identity provider hoặc một hệ thống nội bộ vẫn cần được xử lý theo ngữ cảnh. “Nguồn nội bộ” không đồng nghĩa nội dung an toàn để chèn thẳng vào HTML.

## 8. Bảo vệ theme và mã mở rộng

### Encoding đúng ngữ cảnh

Một chuỗi an toàn khi đặt trong text HTML chưa chắc an toàn khi đặt trong thuộc tính, JavaScript, CSS hoặc URL. Dùng cơ chế escaping và template API phù hợp với ngữ cảnh.

Không vô hiệu escaping chỉ để cho phép một thông điệp hiển thị đẹp. Nếu thực sự cần một tập HTML giới hạn, dùng quy trình sanitization phù hợp với tập thẻ/thuộc tính cho phép và hiểu rõ nơi sử dụng.

Đối với URL, ngoài encoding còn cần giới hạn scheme và đích phù hợp. Chuyển một URL không đáng tin vào thuộc tính bằng encoding không tự loại bỏ mọi scheme nguy hiểm hoặc đích ngoài ý muốn.

### DOM an toàn

Ví dụ minh họa:

```javascript
// Dữ liệu này có thể đến từ hồ sơ hoặc nguồn ngoài.
const displayName = profile.displayName;
const target = document.querySelector('#display-name');

// Khi mục tiêu chỉ là hiển thị văn bản, dùng API tạo text.
target.textContent = displayName;
```

Không đổi sang `innerHTML` chỉ để xử lý cùng một chuỗi văn bản. Nếu cần dựng cấu trúc giao diện, tạo phần tử và gán dữ liệu theo API an toàn hoặc dùng framework/template với cơ chế escaping đúng, thay vì ghép HTML từ dữ liệu không đáng tin.

### Kiểm soát chuỗi cung ứng theme

Một theme hoặc provider được phép triển khai có thể thay đổi nội dung trang nhạy cảm. Cần review, kiểm soát artifact, quyền triển khai và dependency tương ứng.

Hạn chế script bên thứ ba trên trang đăng nhập, tài khoản hoặc quản trị. Một script phân tích hành vi được nhúng vào trang đăng nhập có thể được thực thi trong ngữ cảnh đó; việc nó được gọi là “analytics” không làm giảm quyền của JavaScript.

Khi cập nhật Keycloak, kiểm tra lại theme tùy chỉnh để tránh giữ mã cũ không tương thích hoặc bỏ qua các thay đổi bảo vệ của sản phẩm.

## 9. CSP là lớp giảm tác động và giới hạn tài nguyên

Content Security Policy cho trình duyệt biết loại tài nguyên nào được tải hoặc thực thi, từ nguồn nào và trong những điều kiện nào. Nó hỗ trợ giảm tác động của một số lỗi chèn nội dung, nhưng không thay thế việc sửa XSS.

| Directive | Vai trò | Điểm cần đánh giá |
|---|---|---|
| `default-src` | Nguồn mặc định cho các loại tài nguyên có cơ chế fallback tương ứng | Không phải mọi directive đều được thay bằng fallback này |
| `script-src` | Nguồn và điều kiện chạy script | Tránh mở rộng bằng inline/eval ngoài nhu cầu; nonce/hash phải được triển khai đúng |
| `style-src` | Nguồn/điều kiện áp dụng style | Theme có thể có nhu cầu khác nhau; không mở rộng vô hạn để sửa lỗi giao diện |
| `img-src`, `font-src` | Nguồn ảnh và font | Đánh giá CDN, dữ liệu động và nguồn bên thứ ba |
| `connect-src` | Đích kết nối do API trình duyệt liên quan sử dụng | OIDC client, API và chức năng phiên có thể cần nguồn cụ thể |
| `object-src` | Nội dung object/plugin theo phạm vi trình duyệt | Thường có thể giới hạn rất chặt khi không có nhu cầu |
| `base-uri` | Nguồn được phép dùng cho URL cơ sở trong tài liệu | Giảm ảnh hưởng của việc chèn thẻ base |
| `frame-src` | Nguồn frame mà trang tải | Cần khớp chức năng iframe thật sự sử dụng |
| `frame-ancestors` | Nguồn được nhúng trang hiện tại | Lớp chống clickjacking quan trọng |
| `form-action` | Đích được phép nhận form submission | Có thể liên quan tới OIDC form_post hoặc SAML POST sang ứng dụng |

Không lấy một CSP ngắn của website tĩnh rồi áp dụng toàn bộ vào Keycloak. Hệ thống danh tính có flow đa origin và nhiều loại trang.

### Nonce và hash

Nonce cho script cần được tạo và gắn đúng theo response và cách triển khai. Một giá trị nonce cố định được chép vào cấu hình không tạo cùng bảo vệ như nonce ngẫu nhiên theo response.

Hash yêu cầu khớp chính xác nội dung được phép. Theme thay đổi có thể làm hash không còn đúng. Chỉ áp dụng những cơ chế mà template/runtime và quy trình build thực sự hỗ trợ, không tự thêm một chuỗi mẫu vào header rồi giả định đã hoàn tất.

### Cẩn thận với `form-action 'self'`

Một chính sách chỉ cho gửi form về cùng origin có thể phù hợp với một số trang, nhưng có thể chặn form POST hợp lệ của một flow SAML hoặc OIDC dùng response mode tương ứng sang ứng dụng khác.

Cần xác định trang nào tạo form, đích nào được phép và header thực tế trên response đó. Không bỏ toàn bộ CSP khi thấy flow bị chặn; cũng không thêm mọi domain vào chính sách chỉ để một tích hợp chạy lại.

## 10. Cấu hình header tại Keycloak và proxy phải nhất quán

Keycloak có cấu hình security header ở phạm vi realm trong các phiên bản hỗ trợ tương ứng. Reverse proxy cũng có thể thêm hoặc sửa header. Cần quyết định rõ tầng nào chịu trách nhiệm và kiểm tra response cuối cùng mà trình duyệt nhận được.

Những lỗi thường gặp:

- Header tồn tại ở backend nhưng bị proxy bỏ hoặc thay.
- Proxy thêm một CSP khác mà người vận hành không biết.
- Chỉ response `200` có header, trong khi một số trang lỗi hoặc redirect liên quan không có chính sách dự kiến.
- Một realm đã được hardening nhưng realm quản trị hoặc realm khác vẫn giữ cấu hình ngoài yêu cầu.
- Theme mới cần nguồn tài nguyên khác nhưng không được đưa qua quy trình đánh giá.

Nếu có nhiều CSP enforce cùng lúc, trình duyệt áp dụng các chính sách theo cơ chế của CSP; không nên giả định một header mới đơn giản ghi đè và nới header cũ. Chính sách kết hợp có thể chặn tài nguyên ngoài dự tính.

Một số header bổ sung như `X-Content-Type-Options`, Referrer-Policy và HSTS có ích theo mục đích riêng. Chúng không thay thế anti-CSRF, escaping hoặc `frame-ancestors`. HSTS còn phụ thuộc thiết kế HTTPS/domain; cần triển khai với kế hoạch phù hợp, đặc biệt khi dùng tùy chọn áp dụng cho subdomain.

## 11. Dùng Report-Only để quan sát trước khi cưỡng chế

Có thể dùng `Content-Security-Policy-Report-Only` để quan sát vi phạm dự kiến trước khi bật chính sách enforce, nếu công cụ và môi trường hỗ trợ.

Trình tự hợp lý:

1. Kiểm kê trang, flow và nguồn tài nguyên cần thiết.
2. Xây chính sách mục tiêu hẹp theo từng phạm vi có thể triển khai.
3. Quan sát trong môi trường thử và các phiên kiểm thử đại diện.
4. Phân loại vi phạm do nhu cầu hợp lệ, lỗi triển khai hoặc nội dung không mong muốn.
5. Sửa nguồn phát sinh và chuyển sang enforce theo kế hoạch.
6. Tiếp tục theo dõi sau cập nhật theme, thư viện hoặc cấu hình tích hợp.

Report-Only không chặn hành vi bị báo cáo. Không xem việc đã có header Report-Only là đã hoàn tất phòng vệ.

### Bảo vệ dữ liệu báo cáo

Báo cáo có thể chứa URL, nguồn tài nguyên và thông tin ngữ cảnh. URL của một flow đăng nhập có thể mang tham số nhạy cảm hoặc định danh người dùng.

Giới hạn dữ liệu gửi ra hệ thống nhận report, áp dụng quyền truy cập/retention và tránh chuyển báo cáo tới một dịch vụ ngoài mà chưa đánh giá phạm vi thông tin. Không bật logging toàn bộ request/response chỉ để tìm một lỗi CSP.

## 12. Ma trận kiểm thử thực tế

| Nhóm | Kiểm thử | Điều cần xác nhận |
|---|---|---|
| CSRF | Response đăng nhập không thuộc giao dịch đang chờ | Ứng dụng không tạo phiên nhầm |
| CSRF | Thao tác nhạy cảm thiếu hoặc sai ràng buộc request | Bị từ chối, không chỉ hiển thị lỗi sau khi đã đổi trạng thái |
| Account linking | Thử flow không có đúng phiên/xác nhận cần thiết | Không liên kết sai danh tính |
| Clickjacking | Nhúng trang login/admin từ origin kiểm thử không được phép | Trình duyệt chặn theo chính sách đã chọn |
| Iframe hợp lệ | Chức năng kiểm tra phiên/silent flow đang bật | Hoạt động đúng hoặc có phương án thay thế đã chọn |
| XSS | Giá trị hồ sơ có ký tự/markup kiểm thử vô hại | Hiển thị như dữ liệu hoặc được sanitization theo chính sách |
| DOM | Dữ liệu URL đi vào giao diện tùy chỉnh | Không biến thành HTML/script ngoài ý muốn |
| CSP | Theme tiêu chuẩn và theme tùy chỉnh | Không cần mở nguồn quá rộng để hoạt động |
| OIDC | Login, callback, logout và response mode đang dùng | Không bị header mới làm hỏng |
| SAML | Response POST và logout theo tích hợp | Form/đích hợp lệ không bị chặn ngoài kế hoạch |
| Header | Qua proxy, từng realm, response lỗi liên quan | Trình duyệt nhận đúng header cuối cùng |
| Phiên | Hết phiên, xác thực lại và MFA | Không tạo đường bỏ qua bảo vệ khi xử lý lỗi |

Thực hiện bằng tài khoản và môi trường được phép. Với dữ liệu XSS thử nghiệm, ưu tiên marker vô hại và xác minh cấu trúc DOM/console; không lấy credential hoặc session thật để làm minh chứng.

### Kiểm tra “không xảy ra thay đổi”

Một response `403` không đủ nếu thay đổi trạng thái đã được ghi trước đó. Với kiểm thử CSRF hoặc quyền, hãy kiểm tra kết quả thực tế của tài khoản/tài nguyên trước và sau request.

Tương tự, iframe trống không chắc do `frame-ancestors`; có thể là lỗi đăng nhập hoặc mạng. Cần quan sát console trình duyệt và header để xác định cơ chế thực sự chặn.

## 13. Chẩn đoán mà không làm yếu chính sách

### Theme mất giao diện sau khi thêm CSP

Xác định tài nguyên hoặc style cụ thể bị chặn, nguồn phát sinh và lý do cần thiết. Có thể cần chỉnh theme để bỏ inline style/script hoặc đưa tài nguyên về nguồn được kiểm soát. Tránh thêm hàng loạt wildcard chỉ để hết thông báo.

### SSO hoạt động ở một trình duyệt nhưng lỗi ở trình duyệt khác

Kiểm tra cookie, chính sách theo dõi/third-party cookie, iframe và CSP. Không tự kết luận mọi lỗi là CORS hoặc giải quyết bằng cách cho phép mọi origin.

### SAML login bị dừng ở trang chuyển tiếp

Kiểm tra console trình duyệt, `form-action`, script/style cần cho trang và endpoint nhận hợp lệ. Đối chiếu với flow SAML thực tế, không tắt chữ ký hoặc kiểm tra recipient để xử lý một lỗi trình duyệt.

### Trang có HttpOnly mà vẫn bị thao tác trái phép

HttpOnly ngăn đọc trực tiếp cookie, không ngăn JavaScript chạy cùng origin gửi request có cookie. Điều tra XSS và những request đã phát sinh; đừng coi thuộc tính cookie là bằng chứng loại trừ XSS.

### Web Origins hẹp nhưng vẫn có request ngoài ý muốn

CORS không phải lớp chặn mọi request. Kiểm tra anti-CSRF, phương thức, ràng buộc phiên, SameSite và điều kiện endpoint.

### Đã có CSP nhưng XSS vẫn có tác động

Xem lại mức độ rộng của policy, script được tin, inline/eval, DOM sink và nội dung được phép. CSP là lớp giảm rủi ro; lỗ hổng chèn nội dung vẫn cần được sửa tại nguồn.

## 14. Ví dụ: theme đăng nhập tùy chỉnh cho nền tảng học tập

Một nền tảng muốn hiển thị tên tổ chức lấy từ nguồn cấu hình và cho phép đổi logo theo tenant. Theme ban đầu ghép tên tổ chức vào HTML, nhận URL logo tùy ý và thêm script từ nhiều CDN.

Thiết kế cải thiện:

- Tên tổ chức được đưa vào đúng ngữ cảnh text với escaping phù hợp.
- Logo có nguồn và loại được giới hạn theo quy trình cấu hình, không nhận URL tùy ý từ request.
- Script cần thiết được kiểm kê, giảm dependency và đưa qua quy trình build/review.
- CSP được kiểm chứng với login, MFA, reset mật khẩu, identity brokering và lỗi xác thực.
- Trang nhạy cảm không được nhúng từ origin không được phép.
- Flow callback ở ứng dụng tiếp tục kiểm tra state/nonce/PKCE theo cấu hình thư viện và giao thức.

Khi thêm một client SAML, đội phát hiện chính sách `form-action` thử nghiệm chặn POST hợp lệ về service provider. Nhóm sửa chính sách theo phạm vi và đích thật sự cần, đồng thời giữ giới hạn những đích khác. Việc tích hợp mới không trở thành lý do bỏ toàn bộ CSP.

## 15. Tiêu chí hoàn thành

Một cấu hình bảo vệ trình duyệt có thể được đánh giá qua những bằng chứng sau:

- Các flow nhạy cảm giữ được ràng buộc request, phiên và giao dịch cần thiết.
- Ứng dụng OIDC thực hiện đầy đủ kiểm tra thuộc trách nhiệm của mình.
- Trang nhạy cảm có chính sách nhúng phù hợp, được kiểm thử trên response cuối cùng.
- Theme và mã mở rộng không đưa dữ liệu không đáng tin vào ngữ cảnh thực thi ngoài ý muốn.
- CSP phản ánh nguồn tài nguyên và flow thật, không dựa vào wildcard để bỏ qua lỗi.
- Report-Only và logging không làm lộ dữ liệu của phiên đăng nhập.
- OIDC, SAML, MFA, account linking và chức năng iframe trong phạm vi vẫn hoạt động đúng.
- Cập nhật Keycloak/theme/dependency có bước kiểm tra lại các lớp bảo vệ.

Bảo vệ hiệu quả xuất phát từ việc hiểu request nào được tin, nội dung nào được thực thi và trang nào được phép nhúng. CSRF protection, chống clickjacking, xử lý XSS và CSP cần phối hợp trong cùng một thiết kế, với kiểm chứng cả hành vi bị chặn lẫn flow hợp lệ.