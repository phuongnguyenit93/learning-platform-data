# CSP giảm tác động của một số XSS

Cross-Site Scripting (XSS) xảy ra khi nội dung không tin cậy được trình duyệt diễn giải thành code hoặc markup có thể thực hiện hành vi ngoài ý muốn. Biện pháp phòng ngừa chính vẫn là xử lý dữ liệu đúng ngữ cảnh: dùng text sink cho plain text, output encoding phù hợp, sanitizer theo allowlist cho rich HTML và tránh các API DOM nguy hiểm. Tuy nhiên, ứng dụng lớn có nhiều template, thư viện, luồng dữ liệu và điểm render; một lỗi XSS vẫn có thể lọt qua các lớp phòng thủ đó.

Content Security Policy (CSP) là một lớp phòng vệ bổ sung do browser thực thi. Server gửi policy trong response header, quy định nguồn và loại tài nguyên mà document được phép tải hoặc thực thi. Một policy chặt có thể chặn nhiều inline script, event handler, script từ host ngoài danh sách, plugin content và một số đường tải tài nguyên không mong muốn. Nếu một lỗi injection xuất hiện, CSP có thể làm payload khó thực thi hơn và giảm tác động của một số XSS.

CSP không làm dữ liệu đầu vào trở nên đáng tin, không tự sửa HTML nguy hiểm và không thay thế output encoding hay sanitization. Một policy rộng, có nhiều nguồn script đáng tin quá mức hoặc cho phép inline/eval có thể mất phần lớn giá trị bảo vệ. Cần thiết kế CSP theo nhu cầu tài nguyên thật, triển khai từ chế độ báo cáo tới enforcement, rồi kiểm thử trên browser và theo dõi vi phạm.

## 1. CSP hoạt động ở đâu?

CSP là chính sách bảo mật gắn với một document hoặc response. Server gửi policy qua HTTP response header, browser đọc policy và áp dụng khi document tải tài nguyên hoặc thực hiện một số hành vi.

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
~~~

Khi browser xử lý document, nó kiểm tra các hành vi thuộc phạm vi policy. Ví dụ:

- Script có được phép thực thi hay không.
- Script hoặc stylesheet có được tải từ nguồn đó hay không.
- Ảnh, font, media và kết nối mạng có được phép hay không.
- Document có được nhúng trong frame của trang khác hay không.
- Form có được submit tới đích đó hay không.
- Base URL của document có được thay đổi hay không.

Nếu hành vi vi phạm policy, browser chặn hành vi tương ứng và có thể phát sinh violation report nếu reporting được cấu hình và browser hỗ trợ.

CSP được thực thi ở browser. Nó không thay thế kiểm tra quyền ở server, không lọc request đầu vào và không ngăn một process phía server chạy lệnh nguy hiểm. Mục tiêu của bài học là giảm khả năng nội dung injection trở thành hành vi script trong browser.

## 2. CSP giảm tác động XSS như thế nào?

XSS có thể xuất hiện ở nhiều dạng:

| Dạng XSS | Ví dụ luồng dữ liệu | Vai trò CSP |
|---|---|---|
| Reflected XSS | Dữ liệu request được phản chiếu vào response | Có thể chặn script hoặc event handler không được cấp quyền |
| Stored XSS | Nội dung lưu trữ được render cho người dùng khác | Có thể chặn phần script bị inject khi browser hiển thị |
| DOM-based XSS | JavaScript phía client đưa dữ liệu vào sink nguy hiểm | Có thể hạn chế một số nguồn script và sink, tùy policy |
| Third-party script compromise | Script từ thư viện hoặc CDN bị thay đổi | Có thể giới hạn nguồn tải; không bảo vệ nếu nguồn đó đã được tin cậy quá rộng |

Ví dụ, nếu ứng dụng chỉ cho phép script có nonce hợp lệ, một đoạn script được chèn vào HTML mà không có nonce phù hợp sẽ bị browser chặn. Nếu policy không cho phép inline event handlers, các thuộc tính như onclick hoặc onerror do injection thêm vào cũng không được thực thi theo policy đó.

CSP hữu ích vì nó đặt một quy tắc độc lập ở phía browser. Một lỗi render có thể vẫn tạo ra markup không mong muốn, nhưng browser có thể từ chối thực thi một phần hành vi nguy hiểm.

### CSP là defense in depth

Các lớp phòng vệ có vai trò khác nhau:

1. Input validation xác nhận dữ liệu có đúng hợp đồng nghiệp vụ.
2. Canonicalization giúp các lớp kiểm tra và xử lý hiểu dữ liệu nhất quán.
3. Sanitization loại bỏ cấu trúc không được phép khi sản phẩm chấp nhận rich HTML.
4. Output encoding bảo vệ dữ liệu khi đưa vào HTML, attribute, JavaScript, URL hoặc JSON context.
5. CSP giới hạn những script và tài nguyên browser được phép thực thi hoặc tải.

Không dùng CSP để bỏ qua bốn lớp trước. Ví dụ, nếu dữ liệu người dùng được đưa vào HTML bằng innerHTML, CSP có thể chặn một số payload script nhưng vẫn để lại markup sai, link lừa đảo hoặc hành vi khác ngoài mong muốn.

## 3. Những gì CSP không bảo đảm

CSP không phải một bộ lọc XSS hoàn chỉnh và không đảm bảo ứng dụng miễn nhiễm XSS.

CSP không:

- Làm sạch hoặc validate input.
- Thay thế textContent, template auto-escaping hoặc output encoding.
- Thay thế HTML sanitizer khi cần render rich text.
- Ngăn mọi hành vi độc hại từ script hợp lệ đã được policy tin cậy.
- Bảo vệ khỏi script độc hại được tải từ một host nằm trong allowlist nhưng đã bị xâm phạm.
- Ngăn mọi cách rò rỉ dữ liệu qua API hoặc kênh mà policy vẫn cho phép.
- Thay thế authorization, CSRF defense hoặc kiểm soát session.
- Bảo vệ các client không hỗ trợ hoặc không thực thi CSP.
- Bảo vệ code chạy phía server khỏi command injection, SQL injection hoặc deserialization bug.

Nếu policy cho phép toàn bộ script từ một host dùng chung, host đó trở thành một phần của trusted computing base. Nếu host phục vụ JSONP, user uploads hoặc nội dung do nhiều tenant kiểm soát, allowlist host đó có thể mở đường thực thi không mong muốn.

Một ứng dụng có CSP vẫn phải sửa lỗi XSS gốc. CSP nên làm giảm xác suất payload được thực thi và giới hạn một số đường tấn công còn sót lại.

## 4. Bắt đầu với policy deny-by-default

Directive default-src đặt nguồn mặc định cho nhiều loại tài nguyên khi directive cụ thể tương ứng không được khai báo. Một policy nghiêm ngặt có thể bắt đầu bằng việc từ chối mọi nguồn, rồi chỉ mở những gì ứng dụng thực sự cần.

Ví dụ policy khởi đầu:

~~~http
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'nonce-{RANDOM_PER_RESPONSE}'; script-src-attr 'none'; style-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.test; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests
~~~

Đây là ví dụ để minh họa cấu trúc, không phải policy có thể sao chép nguyên trạng cho mọi website. Thay host và directive theo ứng dụng, tạo nonce mới cho từng response và xác minh mọi tài nguyên cần thiết đều được khai báo.

Ý nghĩa các phần chính:

- default-src 'none': từ chối các nhóm tài nguyên có cơ chế fallback nếu không có directive cụ thể.
- base-uri 'none': không cho document thay đổi base URL bằng element base.
- object-src 'none': chặn object/embed content.
- script-src: chỉ cho phép script được cấp nonce trong policy ví dụ.
- script-src-attr 'none': chặn event-handler attributes.
- style-src: chỉ cho phép stylesheet cùng origin và style element có nonce phù hợp.
- img-src: chỉ tải ảnh cùng origin.
- font-src: do default-src none chi phối nếu không khai báo riêng; có thể thêm khi ứng dụng cần font ngoài.
- connect-src: giới hạn fetch, XHR, WebSocket và các kết nối tương ứng.
- form-action 'self': giới hạn đích submit form về cùng origin.
- frame-ancestors 'none': không cho site khác nhúng document này.
- upgrade-insecure-requests: yêu cầu browser nâng một số request HTTP lên HTTPS; chỉ bật khi hạ tầng đã sẵn sàng HTTPS.

Policy thực tế có thể cần media-src, manifest-src, worker-src, frame-src, child-src hoặc các directive khác. Hãy khai báo theo loại tài nguyên được sử dụng. Đừng mở rộng default-src chỉ để làm hết lỗi console mà không xác định tài nguyên nào cần quyền.

### default-src không phải fallback cho mọi directive

default-src là fallback cho nhiều fetch directive, nhưng không thay thế tất cả directive. Ví dụ base-uri, form-action và frame-ancestors cần được khai báo riêng nếu ứng dụng cần kiểm soát chúng. Không giả định default-src 'none' tự động cấm mọi hành vi liên quan tới document.

## 5. Các directive quan trọng

| Directive | Kiểm soát | Câu hỏi khi cấu hình |
|---|---|---|
| default-src | Nguồn mặc định cho nhiều loại tài nguyên | Nếu chưa khai báo directive riêng, nguồn nào được phép? |
| script-src | Nguồn và cách cho phép script | Script nào được thực thi? |
| script-src-elem | Script element | Script tag được phép từ đâu hoặc bằng nonce/hash nào? |
| script-src-attr | Inline event handler attributes | Có cần cho phép handler inline không? Thông thường là không |
| style-src | Stylesheet và một số inline style | CSS được tải hoặc áp dụng từ đâu? |
| img-src | Ảnh | Có cần data URL hoặc image CDN không? |
| font-src | Font | Có font host bên ngoài không? |
| connect-src | Fetch, XHR, WebSocket, EventSource và một số kết nối | Frontend cần gọi API hoặc telemetry host nào? |
| object-src | Object/embed | Có lý do nghiệp vụ để bật plugin content không? |
| base-uri | Element base | Document có được thay đổi cách resolve URL tương đối không? |
| form-action | Đích submit form | Form được gửi tới đâu? |
| frame-ancestors | Ai được nhúng document này | Trang nào được phép frame ứng dụng? |
| frame-src | Frame mà document tải | Ứng dụng được nhúng trang nào? |
| worker-src | Worker, SharedWorker và ServiceWorker | Worker script được tải từ đâu? |
| media-src | Audio và video | Media được tải từ host nào? |
| manifest-src | Web app manifest | Manifest được lấy từ đâu? |
| require-trusted-types-for | Một số DOM injection sink | Có thể yêu cầu Trusted Types cho script sink không? |

Directive cần được chọn theo tính năng thực tế. Nếu không cần object/embed, object-src 'none' là một biện pháp đơn giản. Nếu ứng dụng không cần nhúng trong website khác, frame-ancestors 'none' có thể phù hợp; nếu cần được nhúng bởi một portal cụ thể, khai báo origin cụ thể thay vì wildcard.

frame-ancestors kiểm soát website khác được phép nhúng trang hiện tại. frame-src kiểm soát frame mà trang hiện tại được phép tải. Hai directive giải quyết hai hướng khác nhau.

## 6. Nonce-based CSP cho script

Nonce là một giá trị ngẫu nhiên dùng một lần hoặc trong phạm vi một response để cho phép một script element cụ thể. Server tạo nonce bằng cryptographically secure random generator, đưa giá trị vào CSP response header và gắn cùng nonce vào các script element hợp lệ trong HTML.

Header:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'nonce-r4Nd0mV4lu3'; object-src 'none'; base-uri 'none'
~~~

HTML response:

~~~html
<script nonce="r4Nd0mV4lu3" src="/assets/app.js"></script>
<script nonce="r4Nd0mV4lu3">
  initializeApplication();
</script>
~~~

Browser cho phép các script element có nonce khớp với policy. Một script tag bị injection nhưng không có nonce hợp lệ sẽ không được thực thi theo policy này.

Nonce cần tuân thủ các nguyên tắc:

- Sinh bằng CSPRNG, không dùng timestamp, counter hoặc giá trị đoán được.
- Tạo nonce mới cho mỗi response HTML.
- Dùng cùng nonce trong header và các script element hợp lệ của response đó.
- Không nhận nonce từ query, cookie hoặc request body.
- Không tái sử dụng nonce giữa người dùng hoặc response độc lập.
- Không ghi nonce vào log hoặc analytics nếu không cần.
- Không cho nội dung không tin cậy tự gắn nonce.
- Kiểm tra framework có cơ chế nonce chính thức cho SSR, hydration và script bootstrap.

Nonce không phải secret lâu dài; browser cần nhận được nó để áp dụng policy. Tính bảo vệ đến từ việc attacker không thể dự đoán hoặc đưa nonce hợp lệ vào markup tại thời điểm injection. Nếu attacker đã có khả năng thực thi script hợp lệ trong document, CSP nonce không còn là biện pháp khắc phục lỗi đó.

### Nonce và cache

HTML có nonce phải khớp chính xác với header CSP của response. Nếu CDN hoặc reverse proxy cache HTML và phát lại cùng nonce cho nhiều response độc lập, nonce có thể bị tái sử dụng ngoài ý muốn hoặc header và body bị lệch nhau.

Các lựa chọn triển khai:

- Tạo HTML động theo request.
- Dùng cơ chế edge/server thay nonce trong cả header và HTML một cách nhất quán.
- Không cache HTML nonce-bearing như một static object bất biến nếu không có cơ chế thay nonce an toàn.
- Kiểm tra cache hit, cache revalidation và compression không làm sai header/body pair.

Không tạo nonce ở client sau khi HTML đã được gửi; CSP header phải chứa nonce trước khi browser bắt đầu áp dụng policy cho response.

## 7. Hash-based CSP cho script tĩnh

Hash source cho phép một đoạn script inline cụ thể dựa trên hash của nội dung script. Hash phù hợp với inline script tĩnh ít thay đổi, đặc biệt khi ứng dụng không cần nonce riêng cho mỗi response.

Ví dụ minh họa:

~~~http
Content-Security-Policy: script-src 'sha256-{BASE64_HASH_OF_SCRIPT}'
~~~

HTML:

~~~html
<script>
  initializeStaticWidget();
</script>
~~~

Hash phải được tính từ nội dung script theo quy tắc CSP. Thay đổi ký tự hoặc whitespace có thể làm hash không còn khớp. Build pipeline nên tạo hash từ artifact cuối cùng, không sao chép thủ công giá trị đã cũ.

Hash có ưu điểm:

- Không cần tạo nonce cho từng response đối với script tĩnh.
- Phù hợp với inline bootstrap nhỏ, ổn định.
- Có thể review rõ script nào được phép chạy.

Hạn chế:

- Nội dung inline thay đổi phải cập nhật hash.
- Nhiều script inline làm policy khó quản lý.
- Hash chỉ cấp quyền cho nội dung đúng hash; script sinh động có thể cần cơ chế khác.
- Với external script, CSP hash source cần phối hợp Subresource Integrity và thuộc tính integrity phù hợp; không coi việc đưa hash vào policy là đủ cho mọi external resource.

Không dùng hash để hợp thức hóa các event handler inline hàng loạt. Chuyển handler sang addEventListener và giữ script trong file hoặc script element có nonce/hash.

## 8. Tránh unsafe-inline và unsafe-eval

Hai nguồn cho phép thường làm CSP yếu đi là unsafe-inline và unsafe-eval.

- unsafe-inline cho phép một số inline script/style hoặc event handler tùy directive và ngữ cảnh policy; nó làm giảm khả năng ngăn script được chèn trực tiếp.
- unsafe-eval cho phép các cơ chế đánh giá chuỗi thành code như eval hoặc Function trong các trường hợp được áp dụng; điều này làm tăng nguy cơ khi dữ liệu không tin cậy đi vào code evaluation.

Không thêm hai nguồn này chỉ để làm hết lỗi CSP trong console. Thay vào đó:

- Chuyển event handler inline sang addEventListener.
- Chuyển script inline tĩnh sang file ngoài hoặc dùng nonce/hash.
- Thay eval và Function bằng parser hoặc logic dữ liệu có cấu trúc.
- Dùng template engine không yêu cầu compile template không tin cậy thành JavaScript.
- Kiểm tra dependency nào yêu cầu eval/inline và nâng cấp hoặc cấu hình lại.

Một số framework cũ hoặc thư viện template có thể cần inline/eval trong development. Phân biệt dev server với production; không đưa policy nới lỏng của development vào response production.

## 9. Event handler và javascript URL

Event handler như onclick, onerror và onload là các điểm thường bị lợi dụng trong XSS. Một policy nghiêm ngặt nên chặn inline handler, thường bằng script-src-attr 'none' hoặc script-src không cấp quyền inline handler.

Thay vì:

~~~html
<button onclick="saveProfile()">Lưu</button>
~~~

Dùng:

~~~html
<button id="save-profile">Lưu</button>
<script nonce="RESPONSE_NONCE">
  document
    .getElementById("save-profile")
    .addEventListener("click", saveProfile);
</script>
~~~

Các URL dùng scheme javascript cũng là một dạng đưa code vào điều hướng. Không cho phép javascript URL trong nội dung rich text; kiểm tra scheme bằng URL parser và allowlist. CSP có thể chặn thực thi một số javascript URL, nhưng không dùng CSP làm lý do để cho phép URL nguy hiểm đi vào dữ liệu lưu trữ.

Nếu ứng dụng cần event behavior, đặt logic trong script được quản lý, không lưu code trong HTML do người dùng kiểm soát.

## 10. strict-dynamic và mô hình tin cậy script

CSP có directive source keyword strict-dynamic. Trong browser hỗ trợ, khi policy dùng nonce hoặc hash phù hợp, strict-dynamic có thể cho phép script đã được tin cậy tạo thêm script element, và thay đổi cách các host source được xử lý.

Điều này hữu ích cho ứng dụng có loader/bootstrap cần tải script động, nhưng cũng làm thay đổi mô hình tin cậy: một script có nonce được tin cậy có thể trở thành nguồn cấp quyền cho script mà nó tạo ra.

Chỉ dùng strict-dynamic khi:

- Có lý do rõ ràng cần script loader động.
- Script bootstrap đã được review và không đưa URL do người dùng kiểm soát vào script loader.
- Có kiểm tra allowlist cho module/chunk được tải.
- Đã kiểm thử hành vi ở các browser mục tiêu và fallback cho browser cũ.
- Hiểu rằng host allowlist có thể bị bỏ qua hoặc được diễn giải khác khi strict-dynamic được hỗ trợ.

Không thêm strict-dynamic chỉ vì một ví dụ CSP trên mạng có directive đó. Nếu ứng dụng tải các script tĩnh đã biết, nonce/hash và danh sách nguồn hẹp có thể dễ kiểm soát hơn.

## 11. Giới hạn nguồn script bên ngoài

Nếu ứng dụng cần tải script ngoài, chỉ cho phép các host thực sự cần. Tránh:

- Wildcard domain quá rộng.
- Scheme source https: cho mọi host nếu không có yêu cầu rõ.
- Domain chứa nội dung do người dùng upload.
- Host có JSONP hoặc endpoint trả JavaScript động.
- CDN hoặc subdomain có quyền ghi quá rộng.
- Redirect endpoint có thể chuyển tới host ngoài allowlist.
- Script host không có quy trình kiểm soát phiên bản và integrity.

'self' chỉ có nghĩa là cùng origin. Nếu ứng dụng phục vụ file HTML upload hoặc user-controlled JavaScript trên cùng origin, self có thể cho phép tải nội dung nguy hiểm. Tách nội dung upload sang origin riêng không mang cookie của ứng dụng là một kiểm soát quan trọng.

Khi dùng CDN, cân nhắc Subresource Integrity cho asset tĩnh để browser xác minh nội dung tải về khớp hash mong đợi. CSP giới hạn nguồn; SRI xác minh bytes của một tài nguyên cụ thể. Hai cơ chế bổ sung cho nhau.

## 12. Kiểm soát các sink tài nguyên khác

CSP không chỉ có script-src. Các directive khác giúp giảm một số đường tải nội dung ngoài hoặc điều hướng ngoài ý muốn.

- img-src giới hạn nguồn ảnh.
- style-src giới hạn stylesheet và một số inline style.
- font-src giới hạn nguồn font.
- connect-src giới hạn các kết nối từ script như fetch, XHR và WebSocket.
- media-src giới hạn audio/video.
- object-src 'none' loại plugin content.
- base-uri 'none' hoặc một nguồn hẹp ngăn base element thay đổi cách resolve URL tương đối.
- form-action giới hạn đích submit form.
- frame-src giới hạn frame mà trang tải.
- frame-ancestors giới hạn ai được nhúng trang.
- worker-src giới hạn nguồn worker.
- manifest-src giới hạn nguồn web app manifest.

Mỗi directive cần khớp với chức năng thật. Nếu thêm host API vào connect-src, kiểm tra hostname, port và scheme chính xác. Không dùng connect-src * chỉ để ứng dụng gọi được mọi endpoint.

CSP không thay URL validation. Nếu dữ liệu người dùng điều khiển URL của ảnh hoặc form, hãy kiểm tra URL theo policy nghiệp vụ trước khi render. CSP là giới hạn bổ sung ở browser, không phải parser URL của ứng dụng.

## 13. Trusted Types cho DOM XSS

Trusted Types là một cơ chế browser giúp kiểm soát việc đưa chuỗi vào một số DOM injection sink nguy hiểm, ví dụ innerHTML. Khi browser hỗ trợ và CSP yêu cầu Trusted Types, ứng dụng phải dùng policy được định nghĩa để tạo giá trị trusted cho các sink được bảo vệ.

Directive thường gặp:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Ví dụ khái niệm:

~~~javascript
const appHtmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return sanitizeWithApprovedLibrary(input);
  }
});

container.innerHTML = appHtmlPolicy.createHTML(untrustedRichText);
~~~

Đây là minh họa. Policy tạo TrustedHTML phải dùng sanitizer đã được review; không trả nguyên input. Không tạo default policy trả mọi chuỗi đầu vào như trusted vì điều đó làm mất ý nghĩa bảo vệ.

Trusted Types có thể giảm một số lỗi DOM XSS bằng cách buộc code đi qua policy được quản lý. Nó không thay sanitizer, output encoding, URL validation hoặc CSP script policy. Kiểm tra browser support và rollout theo ứng dụng trước khi bật enforcement.

## 14. Report-Only trước khi enforcement

Một policy nghiêm ngặt có thể chặn script hoặc tài nguyên hợp lệ mà đội phát triển chưa biết tới. Triển khai trực tiếp enforcement trên toàn bộ ứng dụng có thể làm hỏng đăng nhập, thanh toán, analytics hoặc chức năng giao diện.

CSP có chế độ báo cáo:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'
~~~

Report-Only cho browser đánh giá policy và phát báo cáo vi phạm mà không chặn hành vi. Nó hữu ích để tìm nguồn tài nguyên hợp lệ còn thiếu và các inline script chưa được chuyển đổi.

Quy trình:

1. Xây policy ban đầu từ inventory tài nguyên.
2. Gửi policy ở chế độ Report-Only.
3. Thu thập vi phạm trên các route và browser chính.
4. Phân loại vi phạm: tài nguyên hợp lệ, code legacy, cấu hình sai hoặc nội dung injection.
5. Sửa ứng dụng và thu hẹp policy; không thêm wildcard để che cảnh báo.
6. Kiểm thử chức năng và XSS regression.
7. Chuyển sang Content-Security-Policy enforcement.
8. Theo dõi vi phạm sau rollout và điều chỉnh có review.

Report-Only không phải chế độ bảo vệ; nó chỉ quan sát. Khi đã xác nhận policy đúng, cần gửi header Content-Security-Policy để browser thực thi.

### Reporting endpoint

Có thể cấu hình cơ chế report-to với Reporting-Endpoints, hoặc report-uri cho các môi trường/browser còn dùng cơ chế cũ. Hỗ trợ khác nhau theo browser và phiên bản; cần kiểm tra ma trận triển khai.

CSP violation report là dữ liệu đầu vào không tin cậy. Endpoint nhận report cần giới hạn kích thước, rate, schema và retention; không render report như HTML và không ghi nguyên report vào log không escape. Report có thể chứa URL, directive, blocked URI hoặc thông tin nhạy cảm; redact trước khi lưu hoặc chuyển tiếp khi cần.

Không coi mỗi report là bằng chứng chắc chắn có tấn công. Có thể có extension, browser feature, cấu hình ứng dụng hoặc nội dung hợp lệ bị policy chặn. Phân loại và tương quan với request/route trước khi kết luận.

## 15. Rollout policy cho ứng dụng nhiều route

Một ứng dụng có thể có nhiều loại trang: trang public, admin, upload preview, checkout, embedded widget và trang legacy. Một policy chung có thể quá rộng cho một số route hoặc quá chặt cho route khác.

Nên:

- Lập inventory script, style, image, font, API và frame theo route.
- Xác định route có nội dung người dùng hoặc HTML upload.
- Dùng policy riêng khi threat model hoặc tính năng khác nhau rõ rệt.
- Đảm bảo mỗi response có header CSP dự kiến.
- Tránh một middleware phía sau ghi đè policy của middleware phía trước.
- Kiểm tra reverse proxy/CDN không loại bỏ hoặc nhân đôi header ngoài ý muốn.
- Xem xét policy cho error page, login page và redirect response.
- Giữ policy nghiêm cho trang có session và dữ liệu nhạy cảm.

Nhiều CSP header enforced trên cùng response không tạo ra một policy nới lỏng bằng cách hợp nhất nguồn. Browser áp dụng từng policy; hành vi phải đáp ứng tất cả policy được gửi. Vì vậy header trùng lặp có thể làm trang bị chặn nhiều hơn dự kiến. Kiểm tra response cuối cùng trên wire thay vì chỉ xem cấu hình trong ứng dụng.

Nếu route có nội dung HTML upload, không dựa vào CSP của trang chính để bảo vệ file được phục vụ như document độc lập. Hãy phục vụ file gốc dưới dạng attachment hoặc trên origin riêng biệt; đặt policy riêng cho origin preview nếu cần.

## 16. Những sai lầm thường làm CSP yếu đi

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Thêm unsafe-inline để hết lỗi | Cho phép nhiều inline script/handler | Chuyển sang nonce/hash và addEventListener |
| Thêm unsafe-eval vì thư viện cũ | Cho phép string-to-code evaluation | Thay hoặc nâng cấp dependency |
| Dùng wildcard nguồn script | Tin cậy quá nhiều host | Allowlist host cụ thể hoặc nonce/hash |
| Chỉ dùng default-src self | Không kiểm soát rõ base-uri, form-action, frame-ancestors | Khai báo directive riêng |
| Cho phép toàn bộ CDN | CDN hoặc path có thể chứa script không tin cậy | Giới hạn host/path, SRI và quản lý asset |
| Cho phép self nhưng cùng origin phục vụ upload HTML | Nội dung upload có thể trở thành nguồn script cùng origin | Tách origin hoặc attachment |
| Tái sử dụng nonce | Tăng khả năng nonce bị lộ/dự đoán hoặc lệch response | Nonce mới cho từng response |
| Chỉ bật Report-Only | Không có hành vi chặn | Chuyển sang enforcement sau rollout |
| Bỏ qua report vì quá nhiều | Có thể bỏ sót lỗi policy hoặc XSS | Phân loại, rate limit và cải thiện policy |
| Tin CSP thay sanitizer | Markup nguy hiểm vẫn được lưu/render | Giữ validation, sanitization và encoding |
| Dùng report payload làm HTML | Có thể tạo XSS trong dashboard | Render text và encode theo sink |

## 17. Kiểm thử CSP trên browser

CSP cần được kiểm thử trên browser thật hoặc automation browser. Kiểm tra chuỗi header trong unit test là chưa đủ vì browser mới là nơi thực thi policy.

Các nhóm kiểm thử:

| Nhóm | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Header presence | Kiểm tra response header ở route chính | CSP đúng policy, không bị proxy ghi đè |
| Nonce | So sánh nonce header với script tag | Khớp trong cùng response, thay đổi ở response kế tiếp |
| Inline script | Trang có script inline không nonce/hash | Browser chặn và ghi violation |
| Approved script | Script có nonce/hash hợp lệ | Được phép chạy |
| Event handler | Element có inline handler | Không được thực thi |
| javascript URL | URL scheme không được phép | Không thực thi theo policy |
| External script | Host ngoài allowlist | Browser chặn |
| connect-src | Gọi API không được phép | Browser chặn kết nối |
| frame-ancestors | Thử nhúng trang từ origin không được phép | Browser từ chối frame |
| form-action | Form submit tới origin ngoài | Browser chặn |
| base-uri | Thêm base element không được phép | Browser không chấp nhận thay đổi base |
| Trusted Types | Gán string vào sink được bảo vệ | Browser báo lỗi khi enforcement hoạt động |
| Report-Only | Tạo vi phạm trong test | Report được gửi, hành vi vẫn tiếp tục |
| Enforce | Cùng vi phạm sau khi bật enforcement | Hành vi bị chặn |
| Cache | Kiểm tra response cache hit/miss | Nonce trong header và HTML luôn khớp |

### Kiểm tra nonce trong response

Test cần xác nhận nonce được tạo ở server cho từng response, header và script element cùng dùng giá trị đó. Gửi nhiều request độc lập để xác minh nonce không bị tái sử dụng ngoài ý muốn. Đồng thời kiểm tra HTML cache không trả body của response này cùng CSP header của response khác.

### Kiểm tra violation

Dùng test page riêng trong staging để tạo hành vi bị policy chặn. Xác nhận browser console và reporting endpoint ghi nhận directive, route và loại vi phạm phù hợp. Không chạy thử payload XSS trên production hoặc trang có dữ liệu người dùng thật.

### Kiểm tra browser compatibility

CSP directive mới có thể không được hỗ trợ đồng đều. Kiểm thử các browser/version mà sản phẩm cam kết hỗ trợ. Với browser cũ, xác định rõ fallback policy và rủi ro còn lại; không mở rộng policy toàn cục chỉ để hỗ trợ một client đã hết vòng đời.

## 18. Quan sát và vận hành

Theo dõi các chỉ số:

- Số CSP violation theo directive, route và browser family.
- Tỷ lệ request nhận CSP header.
- Tỷ lệ script được phép theo nonce/hash.
- Vi phạm từ host ngoài và dependency.
- Số lượng report bị loại do schema/size/rate limit.
- Thay đổi policy theo phiên bản deployment.
- Lỗi chức năng sau khi bật enforcement.

Không đưa full URL có query hoặc token vào dashboard nếu không cần. Không lưu nonce hoặc dữ liệu nhạy cảm trong report. Giới hạn cardinality theo route template và directive; không dùng raw URL hoặc user ID làm metric label không giới hạn.

Khi một vi phạm mới xuất hiện, xác định nó có phải tài nguyên hợp lệ không. Nếu hợp lệ, thêm đúng nguồn hoặc chuyển code sang nonce/hash; nếu không hợp lệ, giữ policy và điều tra. Không tự động thêm source host chỉ vì report cho thấy một URL bị chặn.

## 19. Checklist triển khai

- [ ] CSP được gửi bằng HTTP response header trên các trang cần bảo vệ.
- [ ] Policy bắt đầu từ default-src 'none' hoặc một baseline hẹp phù hợp.
- [ ] script-src dùng nonce/hash hoặc nguồn tĩnh được kiểm soát.
- [ ] Nonce được tạo bằng CSPRNG, mới cho từng response và khớp header/body.
- [ ] Hash được tạo từ script artifact chính xác và cập nhật trong build.
- [ ] Inline event handlers bị chặn; code dùng addEventListener.
- [ ] Không bật unsafe-inline hoặc unsafe-eval nếu không có ngoại lệ đã review.
- [ ] object-src, base-uri, form-action và frame-ancestors được khai báo rõ.
- [ ] img-src, style-src, font-src, connect-src và các fetch directive khớp nhu cầu.
- [ ] Không dùng wildcard hoặc host chứa nội dung người dùng làm trusted script source.
- [ ] HTML upload không được phục vụ cùng origin có session ứng dụng.
- [ ] strict-dynamic chỉ được bật khi hiểu mô hình trust propagation và đã kiểm thử.
- [ ] Trusted Types được cân nhắc cho DOM XSS nếu browser/framework hỗ trợ.
- [ ] Report-Only được dùng để kiểm kê và rollout, sau đó chuyển sang enforcement.
- [ ] Reporting endpoint giới hạn size/rate, validate schema và coi report là input không tin cậy.
- [ ] Cache/CDN giữ header và nonce trong HTML đồng bộ.
- [ ] Kiểm thử browser cho inline script, event handler, external source, frame, form và connect.
- [ ] Theo dõi violation sau deployment; không nới policy tự động.
- [ ] Output encoding, sanitization và input validation vẫn được áp dụng độc lập.

CSP giảm tác động của một số XSS bằng cách để browser chỉ thực thi script và tải tài nguyên theo policy do server xác định. Policy chặt thường dựa trên nonce hoặc hash, chặn inline handler, giới hạn nguồn script và khai báo rõ các directive quan trọng. Hãy triển khai Report-Only để tìm vi phạm hợp lệ, sửa ứng dụng rồi bật enforcement và theo dõi liên tục. CSP là lớp phòng vệ bổ sung; input validation, sanitization và output encoding theo đúng context vẫn là nền tảng để ngăn XSS từ gốc.
