# Clickjacking, Content Security Policy và tiêu đề phòng vệ

## 1. Vì sao bảo mật trình duyệt cần cả cấu hình và kiểm thử hành vi?

Một ứng dụng web có thể xác thực đúng, sử dụng HTTPS và kiểm tra quyền ở máy chủ, nhưng vẫn gặp rủi ro khi trình duyệt **hiển thị trang nhạy cảm trong một khung trang khác**. Kẻ tấn công có thể lợi dụng cách sắp xếp giao diện để khiến người dùng nhấp vào một điều khiển thật mà họ không nhận ra. Kiểu tấn công **đánh lừa thao tác giao diện (UI redressing)** này thường được gọi là **clickjacking**.

Phòng vệ không chỉ là thêm một header rồi kết luận “đã an toàn”. Trình duyệt phải **nhận và thực thi chính sách**, ứng dụng phải **không bị nhúng ở nơi ngoài dự kiến**, và các thao tác nhạy cảm vẫn phải có **phân quyền, xác nhận hoặc kiểm soát CSRF** thích hợp. Những trang **được phép nhúng** (ví dụ dashboard trong cổng đối tác) còn cần chính sách khác với trang quản trị.

Bài học thuộc chương **Bảo mật trình duyệt** của module `DEVSECOPS_SAST_DAST`. Nội dung giúp lựa chọn và kết hợp **SAST** (Semgrep, CodeQL), **DAST** (OWASP ZAP), kiểm thử trình duyệt và kiểm tra cấu hình trong CI/CD. Trọng tâm là xác minh **Clickjacking, Content Security Policy (CSP)** và các **HTTP security response headers** mà không đánh đồng một cảnh báo cấu hình với lỗ hổng đã khai thác.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả điều kiện xảy ra clickjacking và phân biệt nó với XSS, CSRF và lỗi phân quyền.
2. Dùng đúng `Content-Security-Policy: frame-ancestors` và `X-Frame-Options` để kiểm soát trang được phép bị nhúng.
3. Phân biệt `frame-ancestors` (ai được nhúng trang hiện tại) với `frame-src` (trang hiện tại được nhúng nội dung từ đâu).
4. Thiết kế CSP theo nguyên tắc giảm quyền thực thi script, tài nguyên và điều hướng; hiểu cách triển khai, report-only và giới hạn của CSP.
5. Đánh giá các header phòng vệ như HSTS, `X-Content-Type-Options`, `Referrer-Policy` và `Permissions-Policy` đúng vai trò.
6. Cấu hình, kiểm thử trên Java/Spring Security và xác minh tại browser/proxy bằng ZAP, test HTTP và test tích hợp.
7. Triage false positive/false negative, ghi bằng chứng và tích hợp kiểm thử vào CI/CD.

## 2. Clickjacking hoạt động theo nguyên lý nào?

### 2.1. Một tình huống giả định

Giả sử hệ thống học tập có trang `/teacher/grades/publish`. Khi giảng viên đăng nhập, trang hiện nút **Công bố điểm**. Một trang khác có thể cố đưa chính trang đó vào `iframe` và bố trí lớp giao diện gây hiểu nhầm để người dùng nhấn lên nút của trang bị nhúng.

**Điểm cốt lõi:** người dùng vẫn có thể đang dùng **phiên đăng nhập hợp lệ** của ứng dụng đích. Vấn đề là **ngữ cảnh giao diện khiến thao tác của họ khác với ý định**. Kẻ tấn công không nhất thiết phải đọc DOM hoặc cookie của trang bị nhúng; Same-Origin Policy có thể ngăn việc đọc, nhưng riêng hạn chế đọc DOM **không tự ngăn một trang bị nhúng nhận cú nhấp chuột**.

```mermaid
flowchart LR
    U["Người dùng đã đăng nhập<br/>ứng dụng học tập"] --> P["Trang ngoài không đáng tin"]
    P --> F["Cố nhúng trang nhạy cảm<br/>bằng iframe"]
    F --> C{"Trình duyệt kiểm tra<br/>frame-ancestors / XFO"}
    C -->|"Không được phép"| B["Chặn hiển thị trong frame"]
    C -->|"Được phép"| V["Nội dung thật có thể hiển thị<br/>trong khung của trang ngoài"]
    V --> R["Nguy cơ nhầm thao tác<br/>nếu UI không được bảo vệ"]
```

**Điều kiện để trở thành một phát hiện clickjacking có ý nghĩa:** trang nhạy cảm thực sự được trình duyệt cho nhúng từ nguồn không đáng tin; người dùng có quyền tương ứng; điều khiển có thể được kích hoạt trong bối cảnh đó; và thao tác gây hậu quả mà chính sách không mong muốn. Một header bị thiếu chỉ là **tín hiệu cần điều tra**, không tự chứng minh toàn bộ chuỗi trên xảy ra.

### 2.2. Clickjacking khác gì các lỗi gần giống?

| Vấn đề | Cơ chế chính | Chống bằng gì? | Điều không nên suy luận |
| --- | --- | --- | --- |
| **Clickjacking** | Gây nhầm tương tác với trang bị nhúng | `frame-ancestors`, `X-Frame-Options`, kiểm soát thao tác nhạy cảm | Same-Origin Policy tự chặn mọi click qua iframe |
| **CSRF** | Trình duyệt gửi yêu cầu thay đổi trạng thái ngoài ý muốn với credential tự động | CSRF token/kiểm tra origin và thiết kế cookie theo kiến trúc | Chặn framing tự động giải quyết mọi CSRF |
| **XSS** | Mã/script không tin cậy chạy trong origin ứng dụng | Contextual output encoding, API DOM an toàn, CSP bổ trợ | CSP tự thay thế việc sửa code XSS |
| **BOLA/IDOR** | Người đã xác thực truy cập đối tượng ngoài quyền | Authorization trên đúng tài nguyên ở server | Header browser có thể sửa quyền dữ liệu |
| **Open redirect** | Điều hướng tới URL ngoài ý muốn | Kiểm soát redirect target, allowlist phù hợp | `frame-ancestors` kiểm soát mọi redirect |

Một trang có thể được bảo vệ khỏi clickjacking nhưng vẫn có XSS, CSRF hoặc lỗi phân quyền. Ngược lại, trang sử dụng CSRF token vẫn nên hạn chế framing nếu giao diện nhạy cảm không cần nhúng.

## 3. Kiểm kê bề mặt clickjacking theo chức năng

Không phải mọi response đều có mức rủi ro giống nhau. Bắt đầu từ **những trang HTML có thao tác hoặc dữ liệu nhạy cảm**, sau đó xác định trang nào thực sự cần được nhúng.

| Nhóm giao diện | Ví dụ | Có cần bên ngoài nhúng? | Ưu tiên |
| --- | --- | --- | --- |
| Quản trị tài khoản | Đổi email, thay mật khẩu, vô hiệu hóa phiên | Thường không | Rất cao |
| Hành động giảng viên | Công bố điểm, phê duyệt bài, xuất bảng điểm | Thường không | Rất cao |
| Trang thanh toán | Xác nhận khoản phí học tập | Chỉ khi được thiết kế có chủ đích | Rất cao |
| Dashboard đăng nhập | Hồ sơ, bài nộp, báo cáo riêng tư | Theo chính sách ứng dụng | Cao |
| Đăng nhập/MFA | Nhập thông tin xác thực, xác nhận nâng quyền | Thường không, trừ mô hình SSO/nhúng có kiểm soát | Cao |
| Widget công khai | Lịch học hoặc bảng thông tin công khai nhúng vào portal | Có thể cần nhúng | Theo dữ liệu và tác động |
| API JSON | `GET /api/me` trả JSON | Không phải trang giao diện thông thường | Đánh giá content type và mục đích |
| Tệp tải về | PDF/CSV, nội dung hiển thị bởi browser | Tùy trình xem và dữ liệu | Xem content type, disposition, nhúng và quyền |

**Không đánh giá rủi ro chỉ theo URL.** Một đường dẫn có thể trả trang HTML thật, redirect, JSON hoặc trang lỗi ở các trạng thái khác nhau. Hãy xác định **response cuối cùng được trình duyệt render**, role/session và có điều khiển nhạy cảm hay không.

### 3.1. Các câu hỏi của kiểm thử viên

- Trang có được iframe bởi **origin khác** không?
- Có chính sách cho phép **cùng origin** nhúng hay cũng phải cấm hoàn toàn?
- Có portal đối tác, LMS, dashboard hoặc hệ thống SSO yêu cầu embedding hợp pháp không?
- Trang có nút gây tác động: gửi form, duyệt yêu cầu, chuyển quyền, xóa dữ liệu hoặc xuất thông tin?
- Những response HTML từ luồng đăng nhập, lỗi, fallback SPA và phiên bản mobile có cùng header không?
- Chính sách được gắn ở Spring, reverse proxy, CDN hay nơi khác? Có khác giữa staging và production không?

Chỉ kiểm thử trang **thuộc sở hữu hoặc trong phạm vi được cấp phép**. Ví dụ trong bài dùng các hostname `example.test` giả định và môi trường staging do nhóm quản lý.

## 4. Hai cơ chế kiểm soát framing: CSP và X-Frame-Options

### 4.1. `Content-Security-Policy: frame-ancestors`

Đây là cơ chế hiện đại để chỉ định **những nguồn được phép là ancestor (cha/ông)** của tài liệu đang được hiển thị trong frame. Với trang nhạy cảm không cần nhúng:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: frame-ancestors 'none'
```

Giá trị thường dùng:

| Chính sách | Ý nghĩa | Khi áp dụng |
| --- | --- | --- |
| `frame-ancestors 'none'` | Không cho trang hiện tại được nhúng trong frame | Trang nhạy cảm không có yêu cầu embedding |
| `frame-ancestors 'self'` | Chỉ cho phép ancestor thuộc cùng **origin** | Các phần UI cùng origin được thiết kế nhúng nhau |
| `frame-ancestors 'self' https://portal.partner.example.test` | Cho phép cùng origin và origin đối tác cụ thể | Widget/ứng dụng có hợp đồng tích hợp rõ ràng |

Một **origin** được xác định bởi **scheme + host + port**. `https://app.example.test` khác `https://portal.app.example.test` và khác `http://app.example.test`; hai cổng khác nhau cũng là hai origin khác nhau. `'self'` không tự cho phép mọi subdomain.

**Lưu ý quan trọng về ancestor:** nếu có nhiều tầng frame lồng nhau, trình duyệt kiểm tra **chuỗi các ancestor**, không chỉ trang cha gần nhất. Chỉ cho phép một portal cụ thể nhưng portal lại được nhúng trong một trang ngoài khác có thể khiến tài liệu bị chặn. Cần kiểm thử đúng cấu trúc lồng frame trong tích hợp thực tế.

### 4.2. `X-Frame-Options`

Header cũ hơn vẫn hữu ích với các trình duyệt/đối tượng hỗ trợ:

```http
X-Frame-Options: DENY
```

Các giá trị phổ biến:

| Giá trị | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `DENY` | Không cho framing | Dễ dùng cho trang không được nhúng |
| `SAMEORIGIN` | Chỉ cho framing cùng origin theo cách trình duyệt hỗ trợ | Không biểu diễn danh sách đối tác |
| `ALLOW-FROM ...` | Cơ chế cũ từng được một số trình duyệt hỗ trợ | **Đã lỗi thời/không tương thích rộng; không dùng làm giải pháp hiện đại** |

**Không gắn `X-Frame-Options` bằng thẻ HTML `<meta>`** rồi kỳ vọng trình duyệt thực thi. Nó là **HTTP response header**. Chính sách `frame-ancestors` cũng phải được phân phối bằng **HTTP CSP header** để có hiệu lực bảo vệ framing; `frame-ancestors` trong CSP `<meta http-equiv>` không có tác dụng.

### 4.3. Khi gửi cả hai header

Một cấu hình rõ ràng cho trang không được nhúng:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

Ở trình duyệt hiện đại, `frame-ancestors` trong **CSP enforced** là cơ chế chính khi cả hai hiện diện; `X-Frame-Options` vẫn có giá trị tương thích với các trình duyệt cũ trong phạm vi hỗ trợ. **Không tạo hai chính sách mâu thuẫn** rồi hy vọng mọi trình duyệt xử lý như nhau.

Ví dụ, nếu cần cho đối tác cụ thể nhúng:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example.test
```

Nếu đồng thời trả `X-Frame-Options: DENY`, một số trình duyệt cũ/khác có thể chặn cả trường hợp đối tác hợp lệ. `X-Frame-Options: SAMEORIGIN` cũng không thể diễn đạt allowlist đối tác cross-origin. Phải **chủ động thiết kế tương thích, kiểm thử browser mục tiêu và tách chính sách theo route**, thay vì sao chép mặc định `DENY` vào mọi trang có nhu cầu nhúng.

### 4.4. Chỉ thị `frame-ancestors` không có fallback từ `default-src`

Một lỗi cấu hình phổ biến:

```http
Content-Security-Policy: default-src 'none'; frame-src 'none'
```

Đoạn này **chưa hạn chế ai được nhúng trang hiện tại**. `frame-src` điều khiển **nguồn frame mà tài liệu hiện tại có thể tải**; `frame-ancestors` điều khiển **những ancestor có thể nhúng tài liệu hiện tại**. `default-src` **không làm fallback cho `frame-ancestors`**.

```mermaid
flowchart LR
    P["Trang portal ngoài"] -- "Muốn nhúng" --> T["Trang tài khoản hiện tại"]
    A["frame-ancestors trên T"] --> P
    T -- "Muốn nhúng tài liệu khác" --> C["Trang/con trong iframe"]
    F["frame-src trên T"] --> C
```

Mỗi chiều có mục tiêu khác nhau. Bật `frame-src 'none'` không thay cho phòng clickjacking trên trang bị nhúng.

## 5. Content Security Policy là lớp phòng vệ rộng hơn

### 5.1. CSP làm những việc gì?

**Content Security Policy** là cơ chế trình duyệt để hạn chế những nguồn hoặc hành vi được phép với một tài liệu. Ngoài `frame-ancestors`, CSP có thể kiểm soát script, style, hình ảnh, kết nối mạng, object/plugin, form submission, base URL và một số hành vi khác tùy chỉ thị.

Một chính sách khởi đầu mang tính **minh họa** cho trang HTML đơn giản không cần nguồn ngoài:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

**Không sao chép nguyên xi vào production**: SPA sử dụng CDN, API khác origin, WebSocket, inline script do framework tạo hoặc iframe hợp pháp có thể bị hỏng. Từ inventory tài nguyên thực tế, chọn chính sách ít đặc quyền nhất đáp ứng chức năng, thử trên staging và triển khai có kiểm soát.

### 5.2. Bảng chỉ thị CSP thường gặp

| Chỉ thị | Quản lý điều gì? | Ghi chú |
| --- | --- | --- |
| `default-src` | Nguồn mặc định cho nhiều fetch directives khi directive cụ thể vắng mặt | Không thay `frame-ancestors`, `form-action` hay `base-uri` |
| `script-src` | Nguồn và cách thực thi script | Tránh `'unsafe-inline'` và `'unsafe-eval'` nếu không có lý do đặc biệt |
| `style-src` | Nguồn style | Inline style/framework có thể cần thiết kế riêng |
| `img-src` | Nguồn ảnh | `data:` cần xem xét theo ứng dụng, tránh mở rộng mặc định |
| `connect-src` | XHR/fetch, WebSocket và loại kết nối liên quan | API khác origin phải được khai báo đúng |
| `font-src` | Nguồn font | Phù hợp các tài nguyên font thực tế |
| `object-src` | Nguồn object/embed/plugin | Thường đặt `'none'` cho ứng dụng hiện đại |
| `base-uri` | Nguồn được phép dùng trong HTML `<base>` | Giảm nguy cơ thay đổi cách resolve URL |
| `form-action` | Đích gửi form | Cần ghi rõ, `default-src` không tự thay thế |
| `frame-src` | Nguồn tài liệu con được nhúng bởi trang hiện tại | **Khác `frame-ancestors`** |
| `frame-ancestors` | Nguồn được nhúng trang hiện tại | Bảo vệ clickjacking; không có fallback từ `default-src` |
| `upgrade-insecure-requests` | Yêu cầu trình duyệt nâng một số yêu cầu tài nguyên không an toàn sang HTTPS | Không thay HSTS/TLS và phải kiểm tra tài nguyên thực |
| `report-uri` / `report-to` | Báo vi phạm tùy cơ chế và khả năng hỗ trợ của browser | Cần kiểm soát dữ liệu, độ nhiễu và endpoint nhận |

### 5.3. CSP không phải bằng chứng tuyệt đối chống XSS

Nếu mã ứng dụng đưa dữ liệu không tin cậy vào `innerHTML` hoặc sử dụng mẫu DOM nguy hiểm, CSP có thể **giảm khả năng script chạy trong một số trường hợp** nhưng không thay thế:

- Contextual encoding đúng vị trí HTML/attribute/JavaScript/URL.
- API DOM an toàn như `textContent` khi xử lý văn bản.
- Kiểm soát template, sanitizer phù hợp với trường hợp thực sự cho phép HTML.
- Kiểm tra dữ liệu ở server, phân quyền và test XSS cụ thể.

Một chính sách CSP có `'unsafe-inline'`, `'unsafe-eval'` hoặc danh sách nguồn quá rộng có thể giảm đáng kể tác dụng chống XSS. Ngược lại, chính sách chặt nhưng làm hỏng ứng dụng sẽ có nguy cơ bị vô hiệu hóa tùy tiện nếu không thử kỹ trên staging.

### 5.4. Nonce và hash cho script

Khi cần inline script được kiểm soát, CSP có thể sử dụng **nonce ngẫu nhiên mạnh, mới cho mỗi response** hoặc hash của nội dung script. Ví dụ về **dạng cú pháp**, không phải giá trị thực:

```http
Content-Security-Policy: script-src 'self' 'nonce-<unique-random-value-per-response>'; object-src 'none'; base-uri 'self'
```

```html
<script nonce="<same-random-value-for-this-response>">
  window.appBootstrapped = true;
</script>
```

Giá trị trong ví dụ chỉ là placeholder. **Không hard-code một nonce cố định**, không dùng giá trị dự đoán được, không hiển thị nonce của request thật trong báo cáo công khai. Giá trị nonce trong CSP header và thuộc tính `nonce` của script hợp lệ **phải khớp cùng response**; script từ dữ liệu không tin cậy không được tự nhận nonce.

Với chính sách phức tạp có `'strict-dynamic'`, việc quyết định script nào được tin cậy thay đổi theo đặc tả và khả năng hỗ trợ trình duyệt; cần hiểu cơ chế trước khi bật. Đối với script tĩnh, hash là lựa chọn khác nếu phù hợp. **Chính sách cho phép inline script phải được kiểm tra độc lập với chính sách chống framing**; sửa nonce không thay `frame-ancestors`.

### 5.5. Report-Only: đo tác động nhưng không thực thi chặn

Ví dụ để thử nghiệm chính sách tài nguyên:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

**Report-Only không chặn** vi phạm; có thể dùng để thu thập báo cáo hỗ trợ tinh chỉnh, nhưng không được coi là CSP đã được **enforce**. Muốn chặn framing, cần `Content-Security-Policy` thực thi thật. Báo cáo vi phạm có thể không đến do browser/network/privacy settings, vì vậy **0 report** cũng không chứng minh chính sách chính xác.

Endpoint thu CSP violation reports có thể nhận URL, đường dẫn và chi tiết nguồn bị chặn. Phải kiểm soát dữ liệu nhạy cảm, quyền truy cập, thời gian lưu và lưu lượng chống spam; tránh đưa token vào URL.

### 5.6. Nhiều CSP headers và quy tắc kết hợp

Nếu CDN thêm một CSP và Spring lại thêm CSP khác, trình duyệt có thể thực thi **nhiều chính sách đồng thời**, khiến tài nguyên phải thỏa mọi chính sách áp dụng. Một chính sách cho phép CDN không chắc nới được chính sách trước đó đã chặn. Kiểm tra **header cuối thực sự đến browser** và chủ sở hữu từng lớp; không tự giả định header phía sau sẽ thay thế header phía trước.

## 6. Các HTTP security headers khác cần dùng đúng mục đích

| Header/cơ chế | Mục đích chính | Giới hạn hoặc lưu ý |
| --- | --- | --- |
| `Strict-Transport-Security` (HSTS) | Yêu cầu browser dùng HTTPS cho origin sau khi nhận chính sách hợp lệ | Chỉ có ý nghĩa qua HTTPS; `includeSubDomains`/`preload` cần kế hoạch vì ảnh hưởng rộng |
| `X-Content-Type-Options: nosniff` | Ngăn một số kiểu MIME sniffing nguy hiểm trong browser | Không thay việc đặt `Content-Type` đúng |
| `Referrer-Policy` | Giới hạn thông tin referrer gửi sang trang khác | Không xóa dữ liệu nhạy cảm đã nằm trong URL |
| `Permissions-Policy` | Giới hạn một số tính năng trình duyệt như camera, microphone, geolocation | Không thay quyền ở OS/browser và kiểm tra nghiệp vụ |
| `Cross-Origin-Opener-Policy` (COOP) | Điều khiển quan hệ browsing contexts cross-origin | Có thể ảnh hưởng popup, đăng nhập và luồng OAuth |
| `Cross-Origin-Embedder-Policy` (COEP) | Điều kiện đối với tài nguyên cross-origin được tải/nhúng để đáp ứng một số mục tiêu cô lập | Có thể phá widget/CDN; cần test tài nguyên |
| `Cross-Origin-Resource-Policy` (CORP) | Quy định việc một số tài nguyên có thể được tải cross-origin theo cơ chế no-cors | **Khác CORS**, không thay `frame-ancestors` |
| `Cache-Control: no-store` | Hạn chế cache phản hồi chứa dữ liệu nhạy cảm | Không cần áp cho mọi asset tĩnh được cache an toàn |
| Cookie `Secure`, `HttpOnly`, `SameSite` | Bảo vệ việc truyền/đọc/gửi cookie trong các ngữ cảnh nhất định | Không thay thu hồi session, CSRF token hay chống clickjacking |

### 6.1. Ví dụ cấu hình header nền tảng

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cache-Control: no-store
```

Header trên minh họa **trang HTML riêng tư** với tài nguyên cùng origin. `Cache-Control: no-store` có thể phù hợp với trang hồ sơ/điểm nhạy cảm nhưng không cần áp bừa cho JS/CSS tĩnh. `Strict-Transport-Security` nên được triển khai qua HTTPS sau khi kiểm tra hệ thống tên miền và chứng chỉ; ví dụ:

```http
Strict-Transport-Security: max-age=31536000
```

Không tự bật `includeSubDomains` hoặc thêm miền vào preload list khi chưa đảm bảo mọi subdomain liên quan hỗ trợ HTTPS và có quyết định của chủ hạ tầng. HSTS không ngăn framing; nó bảo vệ khía cạnh giao thức truyền.

### 6.2. Header lỗi thời và nhầm lẫn thường gặp

- **`X-XSS-Protection` không phải biện pháp chống XSS hiện đại.** Cơ chế XSS filter cũ không còn được browser hiện đại hỗ trợ như một lớp phòng vệ đáng tin; trong một số ngữ cảnh legacy, `X-XSS-Protection: 0` được dùng để tắt bộ lọc có thể gây tác dụng phụ. Ưu tiên sửa XSS và dùng CSP phù hợp.
- **`Access-Control-Allow-Origin` (CORS)** điều khiển việc JavaScript từ origin khác truy cập response theo CORS. Nó **không phải chính sách chống clickjacking**; CORS chặt vẫn không đồng nghĩa trang HTML không thể bị iframe.
- **`X-Frame-Options` không thay `frame-src`** và không cho phép khai báo danh sách nhiều origin đối tác một cách tương thích rộng.
- **`Referrer-Policy` không phải nguồn bảo vệ CSRF**. `Origin`/`Referer` có thể tham gia một số cơ chế xác minh CSRF, nhưng không thay CSRF token và các kiểm soát tùy kiến trúc.
- **CSP `sandbox` không phải `frame-ancestors`**; nó có ý nghĩa và tác dụng khác, không nên bật không kiểm tra vì có thể phá chức năng.

## 7. Cấu hình Spring Security cho trang không được nhúng

### 7.1. Ví dụ với `SecurityFilterChain`

Trong ứng dụng Spring Boot/Spring Security hiện đại sử dụng Servlet, ví dụ:

```java
@Configuration
@EnableWebSecurity
class BrowserHeadersConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; " +
                        "script-src 'self'; " +
                        "style-src 'self'; " +
                        "object-src 'none'; " +
                        "base-uri 'self'; " +
                        "form-action 'self'; " +
                        "frame-ancestors 'none'"
                    )
                )
            );
        return http.build();
    }
}
```

Các `import` phụ thuộc phiên bản Spring Boot/Spring Security; đoạn code là **ví dụ cấu hình**, không bảo đảm copy/paste chạy ngay trên mọi phiên bản. Spring Security có những **security headers mặc định**, trong đó thường bao gồm `X-Frame-Options: DENY` trong cấu hình servlet chuẩn, nhưng **không tự phát sinh một CSP ứng dụng đầy đủ**. Kiểm tra **header thực tế trên response** trước khi dựa vào mặc định.

Đoạn `authorizeHttpRequests` chỉ là mô hình xác thực sơ lược. Một ứng dụng thật còn cần authorization theo role, đối tượng, tenant và trạng thái. Nó cũng không tự giải quyết CSRF của form đăng nhập hoặc session security; **không tùy tiện tắt CSRF** chỉ để làm test header dễ hơn.

### 7.2. Vì sao phải thử khi thêm `script-src 'self'`?

Nếu trang hiện có:

```html
<button onclick="publishGrade()">Công bố</button>
```

thì event handler dạng inline có thể bị CSP `script-src 'self'` chặn. Cần đưa handler vào JS được cho phép, hoặc thiết kế CSP nonce/hash phù hợp. **Không giải quyết bằng cách thêm `'unsafe-inline'` một cách vô điều kiện** nếu mục tiêu là hạn chế script injection.

Tương tự, ứng dụng React/Vue/Angular, công cụ build hoặc template server-rendered có thể tải asset từ CDN, dùng inline bootstrap hoặc kết nối WebSocket. Hãy kiểm kê những nguồn thật, triển khai CSP theo từng nhóm trang và test chức năng trước khi enforce.

### 7.3. Trang được phép nhúng bởi portal

Ví dụ một **widget chỉ đọc**, chủ hệ thống phê duyệt cho `https://portal.partner.example.test` nhúng:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self' https://portal.partner.example.test
```

Chính sách này **không có nghĩa portal được truy cập mọi dữ liệu**. Widget phải có authentication/authorization riêng, chỉ hiển thị dữ liệu theo quyền và không tự nới CORS. Các trang đổi mật khẩu, phê duyệt hoặc công bố điểm vẫn có thể có `frame-ancestors 'none'`.

Nếu chính sách endpoint cho phép đối tác cross-origin nhúng, cần **đánh giá và tránh `X-Frame-Options: DENY`/`SAMEORIGIN` mâu thuẫn** trên response đó. Định nghĩa riêng header policy theo route và trình duyệt hỗ trợ; test trong trang portal thực tế. Không bỏ toàn bộ header phòng vệ khỏi ứng dụng chỉ vì một widget cần framing.

### 7.4. Header ở Spring, proxy và CDN

Có thể chọn Spring Security, reverse proxy hoặc CDN làm nơi áp header; điều quan trọng là **chỉ rõ chủ sở hữu và chính sách cuối cùng trên response đến browser**. Những lỗi thường gặp:

- Spring đặt header cho ứng dụng chính nhưng gateway trả trang lỗi `502` không có header.
- Proxy thay thế, thêm hoặc nhân đôi CSP khiến chính sách không như dự kiến.
- Chỉ một số đường `/admin/**` có header, trong khi route tương đương `/teacher/**` vẫn có thao tác nhạy cảm.
- Redirect đến ứng dụng ngoài hoặc origin khác: header trên response trung gian không tự bảo vệ tài liệu HTML cuối cùng.
- Ứng dụng có hai chain/filter hoặc các đường không qua Spring Security, khiến coverage header không đồng nhất.

Đo **từng route quan trọng qua đúng đường truy cập** trong staging/production-like setup; không chỉ kiểm tra unit test của một controller.

## 8. Cách xác minh header qua HTTP và trình duyệt

### 8.1. Đọc response cuối cùng

Trên môi trường staging được cấp phép, có thể xem response header:

```bash
curl -sS -D - -o /dev/null https://staging.learning.example.test/teacher/grades
```

Lệnh này yêu cầu URL và in response headers; cần có phiên test hợp lệ nếu route yêu cầu đăng nhập. Nếu chỉ nhận `302` về login, **header của trang login khác header của trang nhạy cảm**. Chưa đủ cơ sở kết luận đã bảo vệ `/teacher/grades`.

Có thể dùng `curl -I` để khảo sát nhanh bằng `HEAD`, nhưng server/middleware có thể xử lý `HEAD` khác `GET`. Để kiểm chứng framing của **tài liệu render**, ưu tiên response thực tế từ yêu cầu `GET` đã xác thực và kiểm tra thêm bằng browser.

### 8.2. Kiểm thử framing bằng trang harness được cấp phép

Tạo một trang kiểm thử **trong môi trường do nhóm kiểm soát**, khác origin với ứng dụng đích, chỉ chứa một iframe tới trang thử nghiệm:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Authorized frame test</title></head>
<body>
  <p>Chỉ kiểm thử ứng dụng staging thuộc phạm vi được phê duyệt.</p>
  <iframe
    src="https://staging.learning.example.test/teacher/grades"
    title="Test whether framing is blocked"
    width="800"
    height="400"></iframe>
</body>
</html>
```

Trang này **không phải mã khai thác**; nó chỉ kiểm tra browser có chặn việc nhúng hay không. Kết quả mong đợi với `frame-ancestors 'none'` hoặc `X-Frame-Options: DENY` là tài liệu đích **không được hiển thị trong frame**; DevTools có thể cho biết chính sách vi phạm. Thử cả khi người kiểm thử đã đăng nhập hợp lệ trên staging, nhưng **không chia sẻ cookie/token** và không dùng tài khoản của người khác.

Đối với widget hợp pháp, kiểm tra **cả trường hợp được phép và không được phép**: portal đối tác được nhúng đúng, origin ngoài allowlist bị chặn. Nếu hệ thống có iframe lồng nhau, kiểm tra chuỗi ancestor đầy đủ.

### 8.3. Những điều cần đọc trong DevTools

1. **Network → Response Headers:** có `Content-Security-Policy` hay chỉ `Content-Security-Policy-Report-Only`? Có `X-Frame-Options` không?
2. **Console:** trình duyệt báo chặn frame bởi `frame-ancestors` hoặc XFO hay không?
3. **Network/Document:** response cuối có phải HTML của đúng chức năng hay là trang login, lỗi WAF hoặc redirect?
4. **Application/Cookies:** xác thực test có hoạt động không, không lộ dữ liệu nhạy cảm trong ảnh chụp?
5. **Chức năng trang:** CSP có vô tình chặn JS/CSS, API call hay form submission hợp lệ không?
6. **Khác trình duyệt:** nếu tổ chức hỗ trợ browser cũ hoặc WebView, cần ma trận phiên bản và kiểm tra tương thích theo chính sách sản phẩm.

**Trình duyệt không hiển thị trang trong frame** cần được xác minh là do **chính sách framing**, không phải vì trang yêu cầu đăng nhập, lỗi CORS không liên quan, CSP chặn script hay route không tồn tại.

## 9. ZAP có thể kiểm tra được gì?

### 9.1. Passive scan và header findings

ZAP có thể quan sát response headers và tạo cảnh báo như thiếu header chống framing, CSP thiếu/chưa tốt hoặc cấu hình header khác. Đây là **tín hiệu tự động** hữu ích để tìm trang cần review.

| Quan sát từ ZAP | Cần xác minh thêm | Kết luận đúng bước đầu |
| --- | --- | --- |
| Thiếu `X-Frame-Options` | Response có **CSP enforced `frame-ancestors`** phù hợp không? Browser có chặn frame không? | Có thể đã được bảo vệ bằng CSP |
| Thiếu `Content-Security-Policy` | Có XFO? Chính sách tổ chức yêu cầu CSP theo mục đích nào? | Gap cấu hình/CSP; không suy ra clickjacking khai thác được |
| Chỉ có CSP Report-Only | Browser có enforcing policy khác không? | Report-only không chặn |
| `frame-src 'none'` xuất hiện | Có `frame-ancestors` hoặc XFO không? | Chưa đủ để chặn người khác nhúng trang |
| ZAP không có alert | Đã vào được route bằng đúng role/session chưa? Scanner có phân tích HTML response không? | Không có alert trong phạm vi đã thấy |
| Response trả `302` tới login | Header ở trang đích sau login thế nào? | Chưa chứng minh protection của trang nhạy cảm |
| Có `frame-ancestors 'self'` | Có parent cross-origin không tin cậy đang nhúng được không? | Cần browser test và policy review |

Đối với một JSON API thuần không được trình duyệt render như giao diện, cảnh báo thiếu XFO có thể có mức ưu tiên thấp hoặc không áp dụng theo chính sách. Không dùng sự ngoại lệ đó để bỏ qua **trang HTML xác thực** hoặc response có thể được browser render thành nội dung nhạy cảm.

### 9.2. DAST có giới hạn gì?

- Passive scan **chỉ đọc những response đã được tạo**; nếu crawler không vào được trang giảng viên thì không thể đánh giá header ở đó.
- Active scan **không thay** kiểm thử iframe trong trình duyệt thật, cũng không biết mọi widget hợp pháp và nhu cầu portal.
- Header đúng vẫn có thể không được browser nhận do proxy thay đổi, lỗi ở route khác hoặc chính sách chỉ ở meta tag.
- Một finding “CSP allows unsafe-inline” cần xét **ngữ cảnh script thực tế**; nó không tự chứng minh có XSS.
- DAST không xác định đầy đủ nguyên nhân của việc thiếu header trong Spring/proxy; cần đọc cấu hình và mã.

**Không bật active scan trên production chỉ để kiểm tra header.** Ưu tiên passive/baseline trên môi trường được phép, sau đó kiểm thử browser và API có mục tiêu.

## 10. SAST với Semgrep và CodeQL: từ tín hiệu code đến kiểm chứng

### 10.1. Dấu hiệu trong mã và cấu hình

| Vị trí | Điều cần xem | Rủi ro/giới hạn |
| --- | --- | --- |
| Spring Security `frameOptions(...)` | Có disable XFO hay nới framing không? | Có thể chủ đích cho widget; cần CSP thay thế và phân tách route |
| Spring Security `contentSecurityPolicy(...)` | Có `frame-ancestors` và giới hạn nguồn script không? | Có cấu hình trong app chưa chắc header tới browser |
| Gateway/nginx/CDN config | Header được thêm, thay thế hoặc bỏ theo path | Có thể mâu thuẫn với header từ Spring |
| Script HTML inline / `eval` | CSP `script-src` có chặn không, code có XSS sink không? | CSP không thay sửa code; cần rule/data flow phù hợp |
| Template hoặc SSR response | Có route không qua filter/security headers không? | Cần đối chiếu runtime và fallback |
| Widget/frame integration | Nguồn partner, cookie/session và quyền nhúng | Không được nới `frame-ancestors` cho mọi trang |
| Header suppression | Có comment/proxy rule tắt header để “fix UI” không? | Có thể tạo regression bảo mật |

### 10.2. Ví dụ Semgrep rule định vị nơi vô hiệu hóa XFO

Một rule **mang tính review** (chưa phải xác nhận lỗ hổng) cho kiểu cấu hình lambda:

```yaml
rules:
  - id: spring.frame-options-disabled-review
    languages: [java]
    severity: WARNING
    message: >-
      Review why frame options are disabled and verify that an
      enforced CSP frame-ancestors policy protects relevant pages.
    metadata:
      category: security
      technology: [java, spring-security]
    pattern: $HEADERS.frameOptions($FRAME -> $FRAME.disable())
```

Rule này chỉ tìm **một cách viết cụ thể**, có thể bỏ sót method reference/helper, nhiều SecurityFilterChain hoặc cấu hình header ở gateway. Nó có thể báo **false positive** khi route là widget có `frame-ancestors` allowlist chặt và XFO cố ý không dùng để hỗ trợ cross-origin embedding. Rule cần test `ruleid`/`ok` theo phiên bản Semgrep và kiểm tra context trước khi đưa vào gate.

Ví dụ lệnh chạy trên repository được phê duyệt sau khi lưu cấu hình rule:

```bash
semgrep scan --config rules/spring-frame-review.yml \
  --json --output semgrep-frame-review.json .
```

Đây là **lệnh tham khảo**; tên file rule phải được tạo trong repo thực tế nếu tổ chức chấp thuận. Không chạy công cụ hoặc tạo file ngoài hai tệp được giao trong nhiệm vụ viết bài này.

### 10.3. CodeQL hỗ trợ ở đâu?

CodeQL có thể phân tích Java và luồng dữ liệu tới các API rủi ro, phát hiện một số vấn đề liên quan XSS/DOM hoặc cấu hình thông qua query phù hợp. Tuy nhiên, **CodeQL không tự đo toàn bộ HTTP response headers đã được CDN/WAF sửa**, và không tự biết portal đối tác nào được phép nhúng.

Khi dùng CodeQL:

1. Xác nhận database/build bao gồm module Java/Spring và code liên quan.
2. Chọn query suite/query pack phù hợp với **mục tiêu**; không coi một query SQL injection là công cụ kiểm định CSP.
3. Dùng kết quả SAST để tìm nơi cấu hình header, render template hoặc tạo script rủi ro.
4. Đối chiếu với response HTTP từ staging và kết quả trình duyệt.
5. Ghi coverage gap khi thiếu cấu hình gateway/CDN hoặc code chạy ngoài database.

**SAST và DAST phải cùng đánh giá một phiên bản hoặc build tương ứng**; khác phiên bản sẽ dễ sinh kết luận sai do header đã đổi ở code nhưng chưa được deploy.

## 11. Kiểm thử tự động với Spring MockMvc và HTTP

### 11.1. Test header trên trang nhạy cảm

Ví dụ cấu hình Spring Boot + Spring Security Test, cần bổ sung import và test context của dự án:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BrowserSecurityHeadersTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacherG1", roles = "TEACHER")
    void gradePageIsProtectedAgainstFraming() throws Exception {
        mockMvc.perform(get("/teacher/grades"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")
            ));
    }
}
```

Test giả định route `/teacher/grades` trả `200` với user và fixture như cấu hình dự án. Nếu ứng dụng chỉ dùng CSP `frame-ancestors 'none'` mà không XFO vì chính sách tương thích, assertion XFO phải được điều chỉnh theo **hợp đồng thực tế đã phê duyệt**, không ép một cấu hình khác chỉ để pass test.

**Một header string test chỉ kiểm tra logic ứng dụng ở test context.** Nó chưa chứng minh header còn nguyên qua reverse proxy/CDN hoặc browser sẽ từ chối iframe. Cần thêm test HTTP end-to-end và test framing.

### 11.2. Test sự khác nhau theo route

Đối với widget cần embedding:

| Case | Route và origin nhúng | Kỳ vọng |
| --- | --- | --- |
| **FRAME-01** | `/teacher/grades` được nhúng từ origin ngoài | **Bị chặn** |
| **FRAME-02** | `/account/security` được nhúng cùng origin | **Bị chặn** nếu `'none'` |
| **FRAME-03** | `/public/widget` được nhúng từ portal partner đã duyệt | **Được phép** |
| **FRAME-04** | Cùng widget từ origin ngoài allowlist | **Bị chặn** |
| **FRAME-05** | Widget qua iframe lồng trong một origin thứ ba không được duyệt | **Bị chặn** nếu chain ancestor không hợp lệ |
| **FRAME-06** | Trang sau redirect/login | Header cuối đúng trang và browser enforcement | Không chỉ test response `302` |
| **FRAME-07** | Trang SPA fallback hoặc error page có nội dung nhạy cảm | Chính sách header được áp nhất quán | Không bỏ sót đường response đặc biệt |

Với ca **được phép nhúng**, còn cần kiểm tra chức năng, session và quyền dữ liệu. Việc iframe hiển thị **không đồng nghĩa portal được phép đọc tất cả thông tin**; browser origin isolation và authorization của ứng dụng vẫn phải hoạt động.

### 11.3. Kịch bản browser-level

Một phép kiểm thử tự động có thể dùng Playwright/Selenium hoặc harness browser được tổ chức hỗ trợ để:

1. Mở trang harness ở **origin được kiểm soát**.
2. Đưa iframe tới một trang HTML staging có hoặc không có phép nhúng theo policy.
3. Kiểm tra tín hiệu chặn framing của browser (response, console và hành vi hiển thị) thay vì chỉ kiểm tra CSS.
4. Chạy test allowed widget từ portal partner nếu cần, đồng thời kiểm tra trang nhạy cảm không cho nhúng.
5. Kiểm tra CSP chặn/thỏa những tài nguyên script/style cần thiết và không gây lỗi chức năng ngoài dự kiến.

Không cố đọc DOM iframe **khác origin** để chứng minh framing: Same-Origin Policy vốn cấm thao tác đó, nhưng iframe vẫn có thể được hiển thị. Cần quan sát **trạng thái tải/chặn** bằng cơ chế test browser phù hợp và có quyền kiểm thử.

## 12. Triaging cảnh báo: header thiếu chưa chắc clickjacking khai thác được

### 12.1. Ma trận kết quả

| Tình huống | Nhận định ban đầu | Cần xác minh |
| --- | --- | --- |
| Thiếu XFO, có `CSP enforced: frame-ancestors 'none'` | Có thể là **scanner finding không áp dụng** cho clickjacking ở browser hiện đại | Header cuối, browser support và policy legacy |
| Có `CSP-Report-Only: frame-ancestors 'none'`, không có XFO/enforced policy | **Chưa có phòng vệ framing enforce** | Browser thật có chặn không; đánh giá rủi ro route |
| Có `default-src 'none'; frame-src 'none'` nhưng thiếu `frame-ancestors`/XFO | **Nhầm chỉ thị**, có thể vẫn bị nhúng | Test framing, sửa đúng directive |
| Có XFO `DENY` và CSP `frame-ancestors 'none'` trên trang nhạy cảm | **Cấu hình phù hợp** trong phạm vi browser hỗ trợ | Response đúng HTML và không bị thay ở proxy |
| Widget được đối tác nhúng, nhưng có XFO `DENY` | **Xung đột chức năng/chính sách** | Đối tượng browser hỗ trợ, tách route, kiểm thử portal |
| CSP chặt nhưng app vẫn có `innerHTML` nhận dữ liệu không tin cậy | **Rủi ro XSS độc lập** | Theo source–sink và sửa code, đừng coi CSP là đủ |
| ZAP chỉ quét trang login và báo không có lỗi | **Coverage incomplete** | Authenticated scan, route/method/role inventory |
| Header có trong test MockMvc nhưng không có ở staging | **Khoảng trống triển khai/integration** | Proxy/CDN, security filters, khác build |

### 12.2. Khi nào gọi false positive hoặc false negative?

- **False positive:** một rule báo “trang cho phép cross-origin framing” nhưng bằng chứng trên đúng response cho thấy CSP enforced `frame-ancestors 'none'` và browser mục tiêu chặn framing; sau khi kiểm tra chính sách compatibility, có thể phân loại cảnh báo theo giả thuyết của rule.
- **False negative:** một quy tắc được thiết kế để phát hiện trang HTML thiếu phòng vệ framing, đã chạy đủ trên response mục tiêu nhưng **không báo** dù trình duyệt cho nhúng trái policy.
- **Coverage gap:** scanner chưa đăng nhập được, không thấy route quản trị, chỉ đọc redirect hay thiếu phiên bản build cần kiểm tra. Không tự gọi đó là FN của rule chưa được chạy trên đúng response.
- **Risk accepted:** chính sách cho phép một widget bị nhúng từ portal cụ thể; cần owner/phê duyệt, giới hạn origin, data access và retest. Không gọi “false positive” mọi framing có chủ đích nếu vẫn còn rủi ro chưa xử lý.

Một warning của ZAP có thể đúng là **thiếu một header theo baseline chuẩn** nhưng chưa chứng minh có clickjacking có thể khai thác trên một route cụ thể. Phải giữ phân biệt **policy compliance**, **misconfiguration** và **exploitability**.

### 12.3. Bằng chứng triage nên có

```yaml
finding_id: "BROWSER-SEC-EXAMPLE-009"
service: "learning-web-example"
environment: "staging"
build: "commit-under-test"
route: "/teacher/grades"
content_type: "text/html"
authentication: "teacher-test-session"
observation:
  x_frame_options: "DENY"
  csp_enforced: "frame-ancestors 'none'"
  csp_report_only: "not-configured"
  browser_framing_test: "blocked"
  response_headers_redacted: true
classification: "verified_protection"
coverage:
  route_reachable: true
  final_html_response_checked: true
  cross_origin_frame_attempted_in_test_scope: true
owner: "web-platform-team"
```

Đây chỉ là **mẫu thông tin minh họa**, không phải kết quả đã chạy trên một ứng dụng thật. Đừng đính cookie, Authorization header, query chứa token hoặc dữ liệu học viên vào ticket và CI artifact.

## 13. Case study: trang công bố điểm và widget trong portal

### 13.1. Bối cảnh giả định

Hệ thống quản lý học tập có hai chức năng:

- `GET /teacher/grades` và `POST /api/grades/{id}/publish` dùng để giảng viên công bố điểm; không được nhúng trong trang khác.
- `GET /public/course-widget` hiển thị lịch học công khai và cần được nhúng từ portal đối tác `https://portal.partner.example.test`.

Một lần thay đổi cấu hình đã xóa `X-Frame-Options: DENY` **trên toàn bộ website** để widget hoạt động. ZAP phát hiện nhiều trang HTML thiếu XFO, nhưng report chỉ có một thông điệp chung.

### 13.2. Phân tích vấn đề

| Câu hỏi | Trang giảng viên | Widget công khai |
| --- | --- | --- |
| Có được nhúng? | Không | Chỉ origin partner đã duyệt |
| CSP framing | `frame-ancestors 'none'` | `frame-ancestors 'self' https://portal.partner.example.test` |
| XFO | `DENY` phù hợp | Không đặt giá trị mâu thuẫn với partner framing |
| Dữ liệu/role | Session teacher, thông tin nhạy cảm | Dữ liệu công khai theo hợp đồng |
| CSRF/authz | Bắt buộc cho hành động publish theo kiến trúc | Không được nới quyền API private |
| Kiểm thử | Browser cross-origin phải chặn, API publish vẫn kiểm tra quyền | Portal allowed, origin khác denied, không lộ dữ liệu riêng |

**Nguyên nhân thiết kế:** dùng một chính sách header chung cho mọi route trong khi nhu cầu embedding khác nhau. Cần tách endpoint widget khỏi trang nhạy cảm, đặt policy **theo đối tượng HTML** và kiểm tra cả các response từ proxy.

### 13.3. Kịch bản kiểm thử kết hợp

1. **SAST/config review:** tìm chỗ vô hiệu hóa frame options trong Spring và chính sách CSP/XFO ở proxy/CDN.
2. **DAST/passive:** thu header của hai trang HTML với session test phù hợp.
3. **Manual browser test:** thử iframe trang giảng viên từ harness không đáng tin (phải chặn), rồi nhúng widget từ portal được duyệt (phải hoạt động).
4. **Authorization/API test:** thử student gọi API publish với tài khoản test (bị từ chối); teacher chỉ publish điểm lớp thuộc quyền, đúng trạng thái.
5. **CSP functional test:** JS/CSS và kết nối API của hai trang vẫn hoạt động khi enforce policy.
6. **Regression/CI:** đánh dấu protected route, allowed-widget route và tiêu chí chặn/cho phép rõ ràng.

**Điều cần ghi nhớ:** chống clickjacking ở trang giảng viên không làm mất yêu cầu phân quyền ở `POST /api/grades/{id}/publish`. Một cú click trên giao diện hợp lệ vẫn phải đi qua kiểm tra danh tính, role, quan hệ lớp học và trạng thái công bố ở server.

## 14. Tích hợp kiểm thử header và browser vào CI/CD

### 14.1. Phân tầng phép kiểm tra

| Giai đoạn | Phép kiểm tra | Vì sao |
| --- | --- | --- |
| **Pull request** | Unit/MockMvc header tests; Semgrep/CodeQL rà mã/cấu hình; test template với CSP | Phát hiện regression khi sửa filter, security chain hoặc asset |
| **Build/integration** | Test Spring + reverse proxy mẫu; xác minh header trên các route HTML | Bắt lỗi header bị thêm/bỏ theo đường đi |
| **Sau deploy staging** | ZAP baseline/passive; API import/Spider hợp lệ; kiểm tra auth/session | Quan sát đúng response thực tế của bản deploy |
| **Browser security regression** | Test iframe allowed/denied, CSP functionality trên trình duyệt được hỗ trợ | Xác minh browser enforce chứ không chỉ thấy header string |
| **Theo lịch hoặc khi đổi CDN** | Kiểm tra header ở edge/proxy, thay đổi policy và route mới | Phát hiện sự sai lệch hạ tầng so với mã |
| **Sau khắc phục** | Chạy lại case phát hiện, kiểm tra XFO/CSP và quyền nghiệp vụ | Chứng minh sửa nguyên nhân và không phá widget |

### 14.2. Tách scan health, coverage và findings

| Trạng thái | Ý nghĩa | CI nên làm |
| --- | --- | --- |
| **Scanner completed + coverage sufficient** | Các route/browser cases bắt buộc đã chạy đúng | Đánh giá findings theo policy |
| **Scanner completed + coverage incomplete** | Quét xong nhưng thiếu trang authenticated hoặc widget | Không dùng “0 alerts” làm pass toàn bộ |
| **Scanner failed/canceled** | Không đủ dữ liệu kiểm chứng | Hiển thị rõ incomplete, sửa/retry theo chính sách |
| **Confirmed misconfiguration** | Trang nhạy cảm nhúng được trái yêu cầu | Tạo issue, gate theo severity và chính sách |
| **Suspected header warning** | Có tín hiệu nhưng còn CSP/XFO/browser nuance | Triage, không mặc định là lỗi khai thác |
| **Functional regression** | CSP làm hỏng JS/login/portal hợp pháp | Không phát hành thay đổi gây lỗi sản phẩm mà chưa sửa |

### 14.3. Ma trận route × header × browser

Một bộ test có thể lưu kết quả:

| Case ID | Route | Origin nhúng | Expected | Test layer |
| --- | --- | --- | --- | --- |
| **BS-01** | `/teacher/grades` | Bất kỳ origin ngoài | Denied | HTTP header + browser |
| **BS-02** | `/account/security` | Cùng origin | Denied khi policy `'none'` | Browser |
| **BS-03** | `/public/course-widget` | Partner đã duyệt | Allowed | Browser + functionality |
| **BS-04** | `/public/course-widget` | Origin lạ | Denied | Browser |
| **BS-05** | `/login` | Origin ngoài | Denied theo chính sách đăng nhập | HTTP + browser |
| **BS-06** | SPA fallback `/teacher/**` | Origin ngoài | Denied | Proxy/integration |
| **BS-07** | Trang nhạy cảm | Không nhúng | JS/CSS hoạt động, không lỗi CSP | Browser functional |
| **BS-08** | Tài nguyên nhạy cảm | Session người khác | Denied bởi authorization | API/security test |

**BS-08 không phải test clickjacking**, nhưng là lớp phòng vệ độc lập của cùng tính năng. Mục tiêu là không lấy việc header đúng làm thay thế kiểm soát dữ liệu.

### 14.4. Chỉ số theo dõi có thể kiểm toán

- **Protected HTML coverage:** số trang nhạy cảm có response cuối được kiểm tra header / tổng trang nhạy cảm trong scope.
- **Framing enforcement coverage:** số case iframe expected-denied được browser xác minh / tổng case denied thuộc scope.
- **Allowed embedding compatibility:** widget được phép nhúng còn hoạt động với portal/role theo contract không.
- **CSP enforcement coverage:** route có chính sách enforce thay vì chỉ report-only; đánh dấu trang có exception.
- **Content functionality:** số test JS/CSS/API form quan trọng qua CSP enforce còn pass.
- **Scan health:** authenticated response, crawler coverage và số tool failures.
- **Triage quality:** cảnh báo có bằng chứng, false positives, thời gian xử lý và ngoại lệ được duyệt.

Khi báo tỷ lệ phải nêu **mẫu số, môi trường, build, browser và tập route**. “100% URL có CSP” không chứng minh CSP đúng hoặc mọi chức năng an toàn.

## 15. Bài tập: đọc response và chọn kết luận

Giả sử tất cả response sau đều từ **trang HTML nhạy cảm không được phép bị nhúng**, trừ trường hợp mô tả riêng. Các đoạn là **dữ liệu thực hành giả định**.

### Tình huống A

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
```

**Câu hỏi:** cơ chế chống framing đã hợp lý chưa?

**Đáp án định hướng:** Có, trên phương diện header chống framing. Vẫn phải kiểm tra response HTML đúng route, browser target thực thi và authorization/CSRF đối với thao tác nhạy cảm.

### Tình huống B

```http
Content-Security-Policy: default-src 'none'; frame-src 'none'
```

**Câu hỏi:** đã chặn clickjacking chưa?

**Đáp án định hướng:** Chưa đủ bằng chứng. `frame-src` giới hạn frame **con**, không xác định ai được nhúng trang. Thiếu `frame-ancestors`/XFO; cần thử browser và sửa chính sách.

### Tình huống C

```http
Content-Security-Policy-Report-Only: frame-ancestors 'none'
```

**Câu hỏi:** trình duyệt có enforce chặn không?

**Đáp án định hướng:** Không thể coi Report-Only là cơ chế chặn; cần CSP enforced hoặc XFO thích hợp. Việc log/report không ghi violation chưa xác nhận bảo vệ.

### Tình huống D

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example.test
X-Frame-Options: DENY
```

**Câu hỏi:** portal partner hợp lệ có chắc nhúng được không?

**Đáp án định hướng:** Không chắc. Chính sách mâu thuẫn ở các cơ chế/browser khác nhau; thiết kế allowlist nhất quán, kiểm thử browser được hỗ trợ và cân nhắc bỏ XFO mâu thuẫn trên **route widget**, không bỏ bảo vệ ở trang riêng tư.

### Tình huống E

```html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; frame-ancestors 'none'">
```

**Câu hỏi:** thẻ meta này có chặn trang bị nhúng không?

**Đáp án định hướng:** Không. `frame-ancestors` không có hiệu lực từ CSP meta; cần HTTP response header enforced.

### Tình huống F

ZAP báo “Missing X-Frame-Options” trên `/teacher/grades`, trong khi response HTML thực tế có `Content-Security-Policy: frame-ancestors 'none'` và trình duyệt mục tiêu chặn iframe cross-origin.

**Câu hỏi:** có phải một lỗ hổng clickjacking đã xác nhận?

**Đáp án định hướng:** Không. Kiểm tra phạm vi hỗ trợ browser và yêu cầu tổ chức; đây có thể là cảnh báo compliance/heuristic thiếu XFO, không phải khai thác được trong browser hiện đại đã kiểm chứng. Ghi rõ lý do triage, không tắt rule toàn cục nếu hệ thống còn các trang khác thiếu CSP.

## 16. Checklist bảo mật trình duyệt trước khi bàn giao

- [ ] Có danh sách các trang HTML nhạy cảm, widget hợp pháp và các origin có quyền nhúng.
- [ ] Trên trang không được nhúng, có `frame-ancestors 'none'` và/hoặc XFO phù hợp theo chính sách browser hỗ trợ.
- [ ] Không nhầm `frame-src` với `frame-ancestors`; không kỳ vọng `default-src` bảo vệ framing.
- [ ] CSP chống framing được gửi bằng **HTTP response header enforced**, không chỉ meta hoặc Report-Only.
- [ ] Chính sách XFO và CSP không xung đột với nhu cầu embedding được phê duyệt.
- [ ] Đã kiểm thử cả trang bị chặn và widget được phép, kể cả frame lồng nhau nếu có.
- [ ] Response được kiểm tra là **HTML cuối** sau login/redirect qua proxy, không chỉ status `302`/`401`.
- [ ] Các route SPA fallback, login, error và trang quản trị đều có chính sách đúng phạm vi.
- [ ] CSP `script-src`/`style-src`/`connect-src` không vô tình phá chức năng; nguồn được allowlist có lý do.
- [ ] Không thêm `'unsafe-inline'`/`'unsafe-eval'` chỉ để dập lỗi CSP; nonce phải ngẫu nhiên và mới theo response.
- [ ] `object-src 'none'`, `base-uri`, `form-action` và các directive liên quan được đánh giá theo ứng dụng.
- [ ] HSTS, nosniff, Referrer-Policy, Permissions-Policy và cache header được áp theo mục đích, không coi chúng thay clickjacking defense.
- [ ] CORS, SameSite, CSRF và authorization được phân biệt và kiểm thử như các lớp độc lập.
- [ ] Spring Security và proxy/CDN không sinh header trùng, thiếu hoặc mâu thuẫn; đã xác minh trên deployment.
- [ ] Semgrep/CodeQL đã quét đúng module và chỉ được dùng như tín hiệu code/config cần review, không tự tuyên bố khai thác.
- [ ] ZAP/passive scan có auth, route coverage phù hợp; cảnh báo thiếu header được đối chiếu với CSP thực tế.
- [ ] Đã chạy browser-level framing test trong scope được phép với cả origin allowed/denied.
- [ ] Phân loại false positive, false negative, coverage gap, risk acceptance với bằng chứng và owner.
- [ ] CI/CD phân biệt scan incomplete, header violation, browser enforcement failure và functional regression.
- [ ] Báo cáo có build/commit, environment, browser, route, header đã khử nhạy cảm và kết quả retest.

**Ghi nhớ:** Clickjacking là rủi ro **đánh lừa người dùng tương tác với một trang nhạy cảm khi bị nhúng**. `frame-ancestors` quyết định **ai được nhúng trang hiện tại**; `frame-src` quyết định **trang hiện tại được nhúng gì**; `X-Frame-Options` cung cấp một lớp tương thích cũ hơn. CSP và các header phòng vệ giúp giảm bề mặt tấn công trên browser, nhưng không thay việc sửa XSS, CSRF, quyền nghiệp vụ hoặc session. Kết hợp cấu hình Java/Spring, kiểm tra response thật, browser test, ZAP và Semgrep/CodeQL mới tạo được bằng chứng đáng tin cho quality gate CI/CD.
