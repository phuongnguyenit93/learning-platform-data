# Kiểm thử editor, preview và export

## Mục tiêu và phạm vi

Editor rich text cho phép người dùng tạo nội dung có cấu trúc như đoạn văn, tiêu đề, danh sách, liên kết, hình ảnh và bảng. Nội dung thường đi qua nhiều bước: nhập bằng bàn phím, paste từ clipboard, kéo thả file, lưu lên server, xem preview, chia sẻ và export thành HTML hoặc PDF. Mỗi bước có thể dùng parser, component hoặc renderer khác nhau. Một nội dung được xử lý an toàn trong editor vẫn có thể trở thành XSS trong preview, tải tài nguyên ngoài ý muốn khi export hoặc làm lộ raw HTML qua API.

Kiểm thử bảo mật phải theo dõi toàn bộ vòng đời nội dung và xác minh từng bề mặt hiển thị. Không chỉ kiểm tra sanitizer một lần rồi kết luận editor an toàn. Cần kiểm tra cách editor nhận dữ liệu, cách server xác thực và sanitize, cách preview cô lập nội dung, cách export tạo file và cách client tải file về.

Bài học thuộc chương **HTML upload và rich content** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Với editor, preview và export, mục tiêu là giữ dữ liệu rich text trong đúng ranh giới tin cậy ở mọi lần nhập, lưu, render và chuyển đổi.

Nguyên tắc chính:

- Coi nội dung do người dùng nhập, paste, import hoặc upload là không tin cậy, kể cả khi editor đã lọc ở client.
- Server là nơi thực thi policy sanitizer có thẩm quyền; không tin kết quả sanitize chỉ chạy trên trình duyệt.
- Preview phải dùng nội dung đã xử lý và được cô lập khỏi origin, cookie, storage và ứng dụng chính.
- Mỗi export target cần kiểm soát riêng: HTML, PDF, email hoặc định dạng tài liệu có parser riêng.
- Kiểm thử cả nội dung, metadata, URL, tên file, header download, cache và tài nguyên được tải trong lúc render.
- Dùng test canary vô hại, browser automation và môi trường cô lập; không thử payload phá hoại trên production.

## 1. Lập bản đồ luồng editor → preview → export

Trước khi viết test, lập bản đồ các điểm mà nội dung có thể được parse hoặc render. Một luồng điển hình:

```text
Người dùng nhập / paste / kéo thả / import
                 │
                 ▼
        Editor UI và clipboard handlers
                 │
                 ▼
      Request validation + upload limits
                 │
                 ▼
       Server-side parser / sanitizer
                 │
                 ▼
      Lưu source revision + derivative
                 │
          ┌──────┴────────┐
          ▼               ▼
      Preview API      Export worker
          │               │
          ▼               ▼
  Isolated preview    HTML/PDF/document
          │               │
          ▼               ▼
    Browser render    Download response
```

Ở từng mũi tên, cần xác định:

- Dữ liệu đang ở dạng nào: raw HTML, editor document model, sanitized HTML, URL, file bytes hay export artifact?
- Parser hoặc renderer nào sẽ xử lý dữ liệu?
- Policy sanitizer/version nào được áp dụng?
- Dữ liệu có thể gọi network, đọc file, truy cập DOM, cookie hoặc storage không?
- Ai có quyền đọc nội dung nguồn, preview và file export?
- Có cache hoặc bản sao dẫn xuất nào còn giữ nội dung cũ không?

Không giả định nội dung đã sanitize ở một bước sẽ an toàn ở mọi bước tiếp theo. Nếu nội dung chuyển từ HTML sang PDF hoặc email, renderer đích có grammar và quyền truy cập tài nguyên riêng.

## 2. Kiểm thử đầu vào trong editor

Editor nhận nội dung qua nhiều đường khác nhau. Test chỉ nhập bằng cách gõ vào vùng soạn thảo sẽ bỏ sót paste, drag-and-drop, import, embed và thao tác qua API.

### 2.1. Nhập bằng bàn phím và chỉnh sửa

Kiểm tra:

- Văn bản có dấu `<`, `>`, `&`, dấu nháy và Unicode hiển thị đúng như text khi không yêu cầu markup.
- Nội dung có chuỗi giống cú pháp HTML hoặc template không bị tự diễn giải thành cấu trúc ngoài ý muốn.
- Toolbar chỉ tạo các node/mark được policy cho phép.
- Người dùng không thể tạo event handler, script, form, iframe hoặc thuộc tính tùy ý qua dialog/toolbar.
- Chỉnh sửa một đoạn đã sanitize không vô tình biến phần còn lại thành raw HTML hoặc bỏ qua sanitizer.
- Undo/redo và autosave không gửi hoặc phục hồi một phiên bản chưa được kiểm tra như nội dung đã publish.

Editor model nên dùng cấu trúc dữ liệu có kiểu (document tree/AST) nếu framework hỗ trợ. Nếu editor thao tác trực tiếp với HTML, mọi điểm nhận HTML phải được kiểm tra và xử lý bằng parser/sanitizer phù hợp; không dùng regex để lọc markup.

### 2.2. Paste từ clipboard

Clipboard có thể mang HTML từ website, email client, ứng dụng văn phòng hoặc tài liệu có định dạng. HTML được paste có thể chứa style, link, metadata, embedded object hoặc thuộc tính mà editor không tạo ra từ toolbar.

Test các tình huống:

- Paste plain text: giữ nội dung, không tạo markup ngoài ý muốn.
- Paste rich HTML: chỉ giữ element/attribute nằm trong allowlist của editor.
- Paste nội dung có event attribute, script-like element, iframe, form, SVG hoặc namespace lạ: loại bỏ hoặc chuyển thành text theo policy.
- Paste link có scheme không được phép: loại bỏ link hoặc giữ label như text.
- Paste bảng, danh sách, heading và inline formatting hợp lệ: không làm hỏng cấu trúc được hỗ trợ.
- Paste HTML malformed hoặc nesting sâu: parser xử lý ổn định, không treo UI hoặc tạo DOM khác với server.
- Paste nội dung lớn: giới hạn byte, node count, depth và thời gian xử lý.

Không chỉ kiểm tra HTML source mà editor hiển thị. Kiểm tra DOM cuối cùng và dữ liệu được gửi lên server; một số editor có thể giữ markup ẩn trong internal model hoặc metadata.

### 2.3. Kéo thả và upload hình ảnh

Drag-and-drop có thể gửi file, HTML fragment hoặc URL từ trình duyệt khác. Kiểm tra:

- Chỉ nhận loại file và kích thước được endpoint cho phép.
- Không tin filename, extension, MIME type hoặc dimensions do client cung cấp.
- Tên object và storage key do server sinh; filename chỉ là metadata đã validate.
- File được đưa vào quarantine trước khi scan/parse và publish.
- Hình ảnh được decode bằng thư viện an toàn với giới hạn pixel, frame và memory.
- URL ảnh ngoài không tự động được server fetch; nếu tính năng cần import URL, phải có SSRF policy riêng.
- Editor không chèn trực tiếp SVG hoặc HTML upload vào DOM như trusted markup.

Test cả paste image từ clipboard và kéo thả file từ filesystem. Hai đường đi có thể gọi handler khác nhau.

### 2.4. Import nội dung có sẵn

Nếu editor cho import HTML, Markdown, DOCX hoặc định dạng khác, mỗi importer là một parser boundary. Kiểm thử:

- File đúng định dạng, sai định dạng và file bị đổi extension.
- Document chứa embedded objects, macro, external links, images và metadata.
- Importer không thực thi macro, script hoặc external resource.
- Số trang, số node, số ảnh, kích thước archive và thời gian parse có giới hạn.
- Kết quả import được chuyển thành document model hoặc sanitized content theo policy; không giữ nguyên markup thô để render.

Không tái sử dụng kết quả import như nội dung tin cậy chỉ vì thư viện đã parse thành công.

## 3. Kiểm thử sanitizer phía server

Client-side filtering giúp trải nghiệm editor nhưng không phải ranh giới bảo mật. Người dùng có thể gọi API trực tiếp hoặc sửa request. Server cần sanitize và validate lại trước khi publish.

### 3.1. Kiểm tra allowlist

Xây dựng test matrix cho element, attribute và URL:

| Nhóm | Nội dung kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Element cơ bản | `p`, `strong`, `em`, `ul`, `li`, `blockquote` | Giữ nếu nằm trong policy. |
| Element nguy hiểm | `script`, `object`, `embed`, `iframe`, `form` | Loại bỏ hoặc xử lý theo policy rất hẹp. |
| Event attributes | `onclick`, `onerror`, `onload` | Không xuất hiện trong sanitized output. |
| URL scheme | `https`, `http`, `mailto`, `javascript`, `data` | Chỉ giữ scheme được policy cho phép theo từng attribute. |
| Style | `style`, CSS URL, property ngoài allowlist | Loại bỏ hoặc sanitize bằng CSS parser chuyên dụng. |
| Namespace/embedded | SVG, MathML, custom element | Từ chối hoặc xử lý bằng policy/parser tương ứng. |
| Attribute lạ | Attribute không được sản phẩm sử dụng | Loại bỏ. |

Policy thực tế phụ thuộc tính năng. Không sao chép một allowlist ví dụ mà chưa đánh giá các browser và renderer được hỗ trợ.

### 3.2. Kiểm tra nhất quán client và server

Editor có thể sanitize trước để tránh hiển thị nội dung nguy hiểm trong lúc soạn, nhưng server vẫn phải áp dụng policy authoritative. Test:

- Bỏ qua client sanitizer và gửi trực tiếp request tới API.
- Gửi cùng một document qua editor UI và qua API; server tạo kết quả theo cùng policy.
- Xác nhận client không thể đặt cờ `isSanitized`, `trustedHtml` hoặc policy version để bỏ qua xử lý server.
- Xác nhận server không tin HTML đã sanitize do browser gửi.
- Kiểm tra khác biệt giữa preview draft và published content; draft cũng là dữ liệu không tin cậy.

Không dùng output sanitizer client làm bằng chứng để skip server validation.

### 3.3. Kiểm tra parser differential và idempotence

Browser, editor, server sanitizer và export renderer có thể parse malformed HTML khác nhau. Test các cấu trúc nesting bất thường, entity, comment, duplicate attribute và namespace để xác nhận sanitized output khi browser parse lại vẫn giữ policy.

Không yêu cầu sanitizer phải idempotent một cách mù quáng. Một số sanitizer có thể thay đổi output khi chạy lần hai; điều cần kiểm tra là:

- Output được parse lại không tạo cấu trúc nguy hiểm ngoài policy.
- Không có bước post-processing bằng regex làm mất bảo đảm sanitizer.
- Nếu pipeline chạy sanitizer nhiều lần, kết quả ổn định theo contract đã kiểm thử.
- Raw source, sanitized derivative và policy/library version được phân biệt rõ.

## 4. Kiểm thử preview

Preview thường hiển thị nội dung chưa publish để người dùng kiểm tra. Đây là bề mặt nhạy cảm vì nội dung có thể chưa được kiểm duyệt cuối cùng và thường được mở trong phiên đăng nhập có quyền.

### 4.1. Preview phải dùng cùng policy server

Preview nên nhận một revision rõ ràng và lấy sanitized derivative được tạo bởi server. Không render raw draft trực tiếp chỉ vì người xem là người tạo nội dung.

Kiểm tra:

- Draft preview và published view áp dụng policy tương ứng và có version rõ.
- Khi sanitizer lỗi, timeout hoặc không hỗ trợ một cấu trúc, preview fail closed hoặc hiển thị plain text an toàn; không fallback sang raw HTML.
- Preview không nhận tham số client để tắt sanitizer hoặc bật raw mode.
- Người dùng chỉ preview được nội dung thuộc quyền truy cập.
- Preview hiển thị đúng revision đang chỉnh sửa; không trộn raw từ revision mới với derivative cũ.
- Cache preview được phân vùng theo user/tenant/revision và không chia sẻ draft riêng tư.

### 4.2. Cô lập preview khỏi ứng dụng chính

Nếu preview cần render HTML, ưu tiên phục vụ trên origin riêng không chứa cookie hoặc storage của ứng dụng chính. Có thể dùng iframe sandbox với quyền tối thiểu, không cấp script execution hoặc same-origin access nếu không cần. Cấu hình cụ thể phải được kiểm thử trên browser mục tiêu.

Biện pháp:

- Dùng origin preview riêng, không chia sẻ session cookie với ứng dụng chính.
- Đặt `sandbox` cho iframe; chỉ cấp từng capability thực sự cần.
- Không thêm `allow-scripts` hoặc `allow-same-origin` theo thói quen; đánh giá kết hợp quyền vì có thể làm suy yếu isolation.
- Áp dụng CSP nghiêm ngặt cho preview, ví dụ chặn script, object và kết nối ngoài theo nhu cầu.
- Không cho preview truy cập parent DOM, localStorage, IndexedDB hoặc API ứng dụng.
- Dùng `postMessage` với origin/source validation và schema dữ liệu rõ nếu cần giao tiếp.
- Không để preview URL có token hoặc dữ liệu bí mật trong query string.

Không coi iframe sandbox là thay thế sanitizer. Nội dung vẫn cần được làm sạch; sandbox là lớp cách ly bổ sung.

### 4.3. Tài nguyên ngoài và URL

Preview có thể tải ảnh, font, video hoặc iframe từ URL trong nội dung. Điều này có thể làm lộ IP người xem, cookie theo domain đích, referrer hoặc metadata truy cập. Nếu server fetch URL để tạo preview/thumbnail, có thể phát sinh SSRF.

Test:

- URL scheme và host được kiểm tra theo policy.
- Preview không tự tải tài nguyên ngoài nếu sản phẩm không cần.
- Nếu cho phép external image, áp dụng proxy/cache có kiểm soát và không gửi credential của người dùng.
- Server-side fetch chặn loopback, private, link-local và metadata destinations; xử lý DNS/rebinding, redirect và IP resolution theo policy SSRF.
- `referrerpolicy`, CSP `img-src` và các header phù hợp giảm rò rỉ khi browser tải resource.
- Không cho nội dung draft tạo request tới endpoint nội bộ qua renderer.

### 4.4. Cache và quyền preview

Preview của draft thường riêng tư. Kiểm tra:

- Response có `Cache-Control` phù hợp, thường `private` hoặc `no-store` cho draft nhạy cảm.
- Cache key bao gồm tenant, owner, revision và policy version nếu cache được dùng.
- CDN/proxy không phục vụ preview của một user cho user khác.
- URL preview khó đoán không được dùng thay authorization.
- Khi draft bị xóa hoặc quyền bị thu hồi, preview và cache liên quan bị vô hiệu hóa.

## 5. Kiểm thử export HTML

HTML export có thể được tải về, gửi email hoặc host lại ở một origin khác. Không giả định output an toàn chỉ vì trang preview đã render đúng.

Kiểm tra:

- Export lấy sanitized derivative hoặc chạy pipeline sanitizer authoritative trước khi tạo file.
- Title, heading, alt text, link label, filename và metadata được encode theo đúng HTML context.
- Không nối raw content vào HTML template.
- Link và image URL được parse/allowlist theo policy; không để scheme nguy hiểm hoặc URL nội bộ.
- Không export script, event handler, form, object hoặc embed ngoài policy.
- CSS được giới hạn; không đưa style source do người dùng điều khiển vào template export.
- External resource không được tự động fetch khi export nếu không cần.
- Export có charset UTF-8 và media type chính xác.
- File có CSP hoặc chính sách host/download phù hợp nếu được phục vụ trực tiếp trong browser.

Test export bằng cách mở file trong browser test profile sạch và kiểm tra DOM, network requests, console và navigation. Không chỉ tìm chuỗi `<script>` trong source vì XSS có thể xuất hiện qua nhiều cấu trúc hoặc URL context.

### 5.1. HTML export độc lập

Nếu file HTML được tải xuống và mở bằng người dùng, cân nhắc:

- Phục vụ dưới origin riêng hoặc tải xuống thay vì inline nếu không cần xem trong app.
- Dùng `Content-Disposition: attachment` khi mục đích là download.
- Dùng `X-Content-Type-Options: nosniff` và `Content-Type: text/html; charset=utf-8` nếu file được phục vụ như HTML.
- Không nhúng session token, API key, dữ liệu nội bộ hoặc thông tin không cần thiết.
- Không đưa raw source hoặc debug metadata vào comment/hidden field.

File HTML mở từ local disk có origin và browser behavior khác trang trong ứng dụng; vẫn cần kiểm tra nội dung, external resource và script.

## 6. Kiểm thử export PDF và document

PDF/document export thường dùng renderer phía server. Renderer có thể parse HTML/CSS, tải ảnh/font, đọc file hoặc chạy script tùy engine. Đây là một trust boundary riêng.

### 6.1. PDF renderer

Kiểm tra:

- Renderer nhận sanitized HTML hoặc document model đã kiểm tra, không nhận raw HTML tùy ý.
- Tắt JavaScript trong renderer nếu không cần.
- Tắt hoặc allowlist external URL/resource loading.
- Cấm `file://` và truy cập filesystem ngoài thư mục tài nguyên được cấp.
- Không cho renderer gọi mạng nội bộ hoặc metadata service.
- Giới hạn CPU, memory, wall-clock, page count, image pixels và output bytes.
- Chạy trong process/container cô lập với quyền hệ điều hành tối thiểu.
- Xóa file tạm và profile browser sau khi job hoàn tất hoặc thất bại.

PDF engine có thể dùng browser headless hoặc thư viện riêng. Kiểm thử cấu hình thật đang deploy; không suy ra an toàn chỉ từ việc JavaScript bị tắt.

### 6.2. DOCX và định dạng tài liệu khác

Importer/exporter của DOCX, ODT hoặc định dạng Office có thể xử lý ZIP container, XML, embedded object, external relationship, hyperlink và macro. Test:

- Không thực thi macro hoặc embedded object.
- External relationships không được fetch tùy ý.
- ZIP entry count, expanded bytes, XML depth và media size có giới hạn.
- Export không đưa raw HTML/script vào trường hoặc relationship không phù hợp.
- Tên file, metadata và document properties không lộ thông tin nội bộ.
- File tạo ra được kiểm tra cấu trúc và mở được bằng viewer mục tiêu.

### 6.3. Tên file và response headers

Filename export có thể bắt nguồn từ title do người dùng nhập. Không ghép trực tiếp vào `Content-Disposition` header.

- Loại CR/LF và ký tự điều khiển theo policy.
- Dùng framework/API tạo `Content-Disposition` và xử lý filename theo chuẩn, gồm encoding Unicode.
- Tạo tên file an toàn, giới hạn độ dài và có fallback ASCII nếu cần.
- Không đưa path filesystem hoặc object storage key vào header.
- Xác minh `Content-Type`, `Content-Length` hoặc streaming behavior và `X-Content-Type-Options` phù hợp.
- Kiểm tra quyền tải file tại thời điểm download; URL tạm thời cần expiry và scope phù hợp.

## 7. Kiểm thử consistency giữa editor, preview và export

Điều quan trọng là cùng một revision phải có hành vi nhất quán theo policy, dù từng output target có encoding riêng.

| Hạng mục | Editor | Preview | Export |
| --- | --- | --- | --- |
| Nguồn nội dung | Input/draft model không tin cậy | Revision đã được server sanitize | Sanitized derivative hoặc pipeline export đã kiểm tra |
| Sanitizer | Client filtering chỉ hỗ trợ UX; server authoritative | Dùng policy server đã ghi version | Dùng policy phù hợp export target |
| Render | DOM binding an toàn trong editor | Origin/iframe được cô lập | Renderer sandboxed hoặc file download |
| URL | Parse/validate khi tạo link | Không tải resource ngoài ngoài policy | Kiểm tra scheme/host và external resource |
| Quyền | Chỉ sửa nội dung được phép | Chỉ xem preview có quyền | Kiểm tra quyền export/download |
| Cache | Draft local có scope | Partition theo user/tenant/revision | Artifact gắn owner, revision và expiry |

Không bắt buộc HTML preview và PDF export có byte output giống nhau. Cần đảm bảo chúng thể hiện cùng nội dung được phép và không tạo thêm capability nguy hiểm.

### 7.1. Policy version và stale output

Sanitized derivative và export artifact nên ghi nhận:

- Content ID và source revision.
- Sanitizer policy version.
- Sanitizer library/version.
- Export renderer/version và cấu hình liên quan.
- Thời điểm tạo và trạng thái artifact.

Khi policy hoặc thư viện thay đổi, đánh dấu derivative/export cũ stale theo threat model. Không tiếp tục phục vụ artifact đã biết có rủi ro. Có thể tạo lại từ raw source còn được phép lưu hoặc yêu cầu người dùng xuất lại.

### 7.2. Không dùng một safe flag cho mọi output

Tránh metadata chung như `isSafe=true` hoặc `trustedContent=true` để cho phép mọi renderer bỏ qua kiểm tra. Nên dùng trạng thái có ngữ nghĩa cụ thể như `sanitizedHtmlPolicyV4`, `exportHtmlV2` hoặc kiểu dữ liệu/DTO riêng. HTML đã sanitize không tự an toàn cho script, CSS, URL, SQL hay log.

## 8. Kiểm thử authorization và quyền riêng tư

Editor, preview và export thường chứa dữ liệu chưa công khai. Kiểm tra quyền ở từng thao tác:

- User A không thể tải raw content, preview hoặc export của User B.
- Tenant A không thể dùng ID hoặc URL artifact của Tenant B.
- Quyền xem sanitized content không tự cấp quyền xem raw source hoặc chỉnh sửa.
- Quyền preview draft được kiểm tra ở server, không dựa vào URL khó đoán.
- Export job chạy dưới identity/tenant được xác minh; không lấy owner từ input tự do.
- Background worker kiểm tra artifact thuộc đúng content revision và owner trước khi publish.
- URL download tạm thời có expiry, scope và không thể đổi object key tùy ý.
- Khi user bị thu hồi quyền hoặc nội dung bị xóa, cache, preview và artifact theo policy được vô hiệu hóa.

Không chỉ kiểm tra endpoint tạo preview/export. Kiểm tra cả endpoint status, retry, download, thumbnail, attachment và API truy xuất artifact.

## 9. Bộ test canary cho editor, preview và export

Dùng chuỗi canary vô hại để xác nhận dữ liệu không bị diễn giải thành code. Không cần thực thi hành động thật.

| Canary | Editor | Preview | HTML/PDF export |
| --- | --- | --- | --- |
| `Plain text & < > " '` | Hiển thị đúng text | Không tạo element | Encode đúng trong target |
| `{{ 3 * 7 }}` | Hiển thị literal nếu plain text | Không đánh giá template | Không đánh giá template |
| `</script>` | Giữ như data | Không kết thúc script context | Không phá markup export |
| `<b>sample</b>` | Chỉ tạo bold nếu thao tác rich text có chủ đích | Theo policy; plain text không tự thành HTML | Theo policy export |
| Link với scheme không được phép | UI không tạo link hoạt động | Bị loại bỏ hoặc vô hiệu hóa | Không trở thành hyperlink hoạt động |
| URL có `&`, `%`, `#` và Unicode | Giữ đúng giá trị | Link/query round-trip đúng | URL được serialize theo component |
| Tên file có dấu nháy, CR/LF và Unicode | Hiển thị metadata như text | Không tạo header | Download filename hợp lệ, không chèn header |

Kiểm tra cả giá trị sau parse trong browser và artifact cuối. Chuỗi trong HTML source có thể được encode đúng nhưng renderer vẫn có thể tạo network request ngoài ý muốn.

## 10. Browser automation và kiểm thử tích hợp

Browser test nên chạy trong profile test sạch, dữ liệu giả và origin staging cô lập. Các bước gợi ý:

1. Mở editor và tạo document với text, heading, link, list và image hợp lệ.
2. Paste HTML từ fixture có element/attribute không được phép.
3. Lưu document; xác minh server trả revision và policy version.
4. Mở preview trong context cô lập; kiểm tra DOM, console, network và storage boundary.
5. Mở cùng revision ở published view; xác minh policy nhất quán.
6. Export HTML/PDF; kiểm tra headers, filename, output size và quyền tải.
7. Mở artifact trong viewer/browser sạch; kiểm tra external requests và hành vi nội dung.
8. Đổi policy version trong môi trường test; xác minh derivative/artifact stale được tạo lại hoặc không còn được phục vụ.
9. Thử truy cập cùng preview/export bằng user hoặc tenant khác; xác nhận 403/404 theo policy.

Test nên assert các điều kiện cụ thể: không có event handler trong DOM, không có script execution, không có external network request ngoài allowlist, không có truy cập storage/cookie ứng dụng chính và response không chứa raw source/secret.

### 10.1. Kiểm thử lỗi và giới hạn tài nguyên

- Nội dung vượt kích thước, node count hoặc nesting depth bị từ chối có kiểm soát.
- Sanitizer/parser timeout không để job chạy vô hạn.
- PDF render vượt page/time/output limit bị dừng và temp files được dọn.
- Worker crash không publish artifact dở dang.
- Retry cùng export job không tạo artifact/quota tính trùng ngoài ý muốn.
- Queue đầy trả trạng thái phù hợp và không làm editor request chờ vô hạn.
- Cache miss hoặc stale policy không dẫn tới fallback raw.

## 11. Test matrix theo loại lỗi

| Nhóm kiểm thử | Editor | Preview | Export |
| --- | --- | --- | --- |
| XSS/HTML injection | Paste, toolbar, DOM model | DOM parse và iframe isolation | HTML renderer/browser open |
| URL policy | Link dialog, paste URL | Navigation và resource load | Hyperlink/resource trong artifact |
| File upload | Type/size/signature/quarantine | Image preview decoder | Embedded media/PDF renderer |
| Access control | Edit ownership | Draft visibility | Export/download authorization |
| Data leakage | API payload/autosave | Cache, URL, console, storage | Metadata, filename, document properties |
| Resource exhaustion | Large paste/document | Parser/render limits | Page/pixel/expanded-size/CPU limits |
| Versioning | Draft revision | Sanitizer policy version | Renderer/policy artifact version |
| Error handling | Validation message | Sanitizer/preview failure | Export job failure/download retry |

## 12. Lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Chỉ sanitize ở client | API trực tiếp có thể gửi HTML chưa xử lý. | Server sanitize authoritative trước publish. |
| Preview render raw draft | XSS chạy trong phiên người dùng đang đăng nhập. | Preview dùng sanitized revision và isolation. |
| Preview cùng origin và cookie với app | Nội dung có thể tiếp cận tài nguyên phiên hoặc DOM ứng dụng. | Origin riêng, iframe sandbox và CSP. |
| Preview tự tải URL ngoài | Lộ IP/referrer hoặc gây SSRF nếu server fetch. | URL policy, chặn network và proxy resource có kiểm soát. |
| Export dùng raw HTML | Artifact tải về có thể chứa markup nguy hiểm. | Sanitize/validate theo export pipeline. |
| PDF renderer có network/filesystem rộng | Có thể đọc tài nguyên nội bộ hoặc file server. | Worker cô lập, resolver allowlist và egress restrictions. |
| Dùng cùng policy/flag cho mọi sink | HTML-safe bị coi nhầm là JS/URL/PDF-safe. | Policy và serializer riêng theo target. |
| Không kiểm tra filename/header | CR/LF hoặc metadata gây response header injection/leakage. | Filename builder chuẩn và header API. |
| Cache preview/export không phân vùng | Rò rỉ draft hoặc artifact giữa user/tenant. | Cache key theo owner/tenant/revision và policy. |
| Không kiểm tra policy version | Artifact cũ tiếp tục được phục vụ sau khi policy siết chặt. | Versioned derivative và stale detection. |
| Chỉ test toolbar, không test paste/import | Bỏ sót đường nhập HTML phong phú. | Test mọi input channel. |
| Chỉ scan chuỗi trong HTML source | Bỏ sót parser behavior và network side effect. | Browser integration test, DOM/network assertions. |

## 13. Checklist review

- [ ] Đã lập bản đồ input channel: typing, paste, drop, upload, import, API và autosave.
- [ ] Client filtering chỉ phục vụ UX; server là nơi sanitize và validate authoritative.
- [ ] Editor model và toolbar chỉ tạo cấu trúc được phép; paste/import có test riêng.
- [ ] Upload image/file có size/type/parser limits, quarantine và scan theo policy.
- [ ] Raw draft không được render trực tiếp; sanitizer failure không fallback sang raw.
- [ ] Preview dùng đúng revision/policy, được cô lập bằng origin/iframe sandbox và CSP phù hợp.
- [ ] Preview không truy cập cookie, storage hoặc DOM của ứng dụng chính.
- [ ] External resource và server-side fetch có allowlist/SSRF controls; không tự động tải URL tùy ý.
- [ ] Preview cache được partition theo user/tenant/revision và có invalidation.
- [ ] HTML export dùng sanitized content, serializer đúng context, UTF-8 và media type chính xác.
- [ ] PDF/document renderer chạy cô lập, không có filesystem/network rộng và có resource limits.
- [ ] Filename, Content-Disposition, metadata và download URL được tạo an toàn.
- [ ] Export/download authorization được kiểm tra lại; artifact không lộ raw source hoặc secret.
- [ ] Sanitizer policy/library và renderer version được gắn vào derivative/artifact.
- [ ] Có stale detection, re-sanitize/re-export và cache invalidation khi policy thay đổi.
- [ ] Có browser automation cho DOM, console, network, storage, navigation và artifact mở trong profile sạch.
- [ ] Có test quyền giữa user/tenant, lỗi sanitizer/renderer, resource limits, retry và cleanup.

## Kết luận

Kiểm thử editor, preview và export phải theo toàn bộ vòng đời rich content, từ typing/paste/upload/import đến lưu, render và tải artifact. Client-side filtering không thay thế sanitizer phía server; preview cần dùng revision đã xử lý và được cô lập khỏi ứng dụng chính; export cần pipeline riêng cho HTML, PDF hoặc định dạng tài liệu vì mỗi renderer có parser và quyền truy cập tài nguyên khác nhau. Hãy kiểm tra DOM, network, cache, authorization, filename/header, resource limits và policy version, không chỉ tìm chuỗi nguy hiểm trong HTML source. Một bộ test end-to-end trên staging với browser profile sạch và canary vô hại giúp phát hiện lỗi ở những điểm nối giữa editor, preview, worker và export.
