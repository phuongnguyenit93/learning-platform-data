# Rà soát third-party script và source

Third-party script là mã JavaScript được tải từ nhà cung cấp, CDN, tag manager, analytics, chat widget, A/B testing hoặc một dịch vụ bên ngoài khác. Khi được nhúng trực tiếp vào trang, script thường chạy trong JavaScript context của trang ứng dụng. Nó có thể đọc DOM mà người dùng hiện tại được phép nhìn thấy, quan sát dữ liệu trong form, thay đổi giao diện và gửi request từ browser. Vì vậy, thêm một script bên ngoài cũng đồng nghĩa trao một phần quyền thực thi cho bên cung cấp mã đó.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Content Security Policy** và tập trung vào việc rà soát nguồn script bên thứ ba cùng các nguồn tài nguyên mà trang tin cậy. Mục tiêu là biết chính xác mã nào được tải, ai chịu trách nhiệm, nó cần quyền gì, cách xác minh nội dung và cách giới hạn tác động nếu nguồn bị thay đổi hoặc bị chiếm quyền. CSP giúp kiểm soát nguồn script và một số kết nối/tài nguyên; nó không biến script bên thứ ba thành mã bị cô lập. Cần kết hợp inventory, review supply chain, integrity pinning, policy hẹp, kiểm thử và quy trình thu hồi.

## 1. Vì sao third-party script cần được rà soát?

Một script bên ngoài có thể được thêm vào ứng dụng chỉ bằng một thẻ script hoặc một đoạn loader ngắn. Nhưng khi browser tải và thực thi script đó, mã có thể chạy với quyền của trang đang nhúng:

- Đọc và thay đổi nội dung DOM mà JavaScript truy cập được.
- Đọc giá trị form, nội dung trang và dữ liệu được giữ trong bộ nhớ JavaScript.
- Gắn event listener để quan sát thao tác người dùng.
- Gửi request tới các origin mà browser và CSP cho phép.
- Gọi API của ứng dụng bằng session hiện tại theo các quy tắc cookie/credential của browser.
- Nạp thêm script hoặc module khác nếu logic loader cho phép.
- Thay đổi link, form, nội dung hiển thị hoặc luồng điều hướng.

HttpOnly cookie không thể được đọc trực tiếp bằng JavaScript, nhưng script chạy trong trang vẫn có thể thực hiện một số request cùng origin mà browser tự đính kèm cookie theo chính sách credential. Vì thế, không đưa bí mật dài hạn vào frontend và không coi HttpOnly là cách cô lập third-party script.

Rủi ro không chỉ đến từ nhà cung cấp cố ý làm điều xấu. Một nguồn script có thể bị chiếm tài khoản quản trị, bị xâm nhập qua chuỗi build, thay đổi nội dung CDN, bị đầu độc dependency, hoặc vô tình phát hành mã có lỗi. Nếu ứng dụng tự động tải phiên bản mới nhất từ một URL ổn định, nội dung có thể thay đổi mà không cần sửa source code của ứng dụng.

## 2. Lập inventory đầy đủ các nguồn script

Không thể review những nguồn mà nhóm phát triển không biết đang tồn tại. Bắt đầu bằng inventory từ nhiều lớp:

- HTML template và layout dùng chung.
- JavaScript entry point, module import và dynamic import.
- Tag manager và container có thể thêm script sau khi trang tải.
- Analytics, marketing pixel, chat, support widget, consent manager và A/B testing.
- CDN, script host, font/widget provider và các SDK nhúng.
- Package được bundle từ npm hoặc package manager khác.
- Script được thêm bởi plugin, CMS, extension hoặc cấu hình tenant.
- Inline script, event handler và script được tạo bằng DOM API.
- Web worker, service worker và script trong iframe nếu có liên quan đến luồng nội dung.

Kết hợp kiểm tra source repository, dependency manifest/lockfile, build artifact, HTML response và browser network activity. Browser DevTools giúp phát hiện script được tải động mà grep source code không thấy. Kiểm tra cả các luồng đăng nhập, thanh toán, upload, admin, preview và trang lỗi; các trang khác nhau có thể tải nguồn khác nhau.

### 2.1. Mẫu inventory

| Trường | Nội dung cần ghi |
|---|---|
| Script/source | Tên nhà cung cấp, package hoặc chức năng. |
| URL/host | Origin, path và version cụ thể được tải. |
| Owner nội bộ | Team chịu trách nhiệm nghiệp vụ và kỹ thuật. |
| Business purpose | Lý do cần script và trang nào sử dụng. |
| Data access | DOM/form/data nào script có thể nhìn thấy. |
| Network access | API, endpoint và origin mà script cần kết nối. |
| Loading method | Static script, tag manager, dynamic import, bundle hoặc iframe. |
| Version/integrity | Version pin, SRI hash, package lock hoặc provenance. |
| CSP directives | script-src, connect-src, img-src, frame-src và các directive liên quan. |
| Update process | Ai phê duyệt update, tần suất và cách rollback. |
| Review date | Ngày đánh giá gần nhất và ngày cần review lại. |
| Risk/decision | Rủi ro còn lại, mitigation và người chấp nhận rủi ro. |

Không chỉ lưu tên miền. Một host có thể phục vụ nhiều sản phẩm, tenant hoặc nội dung khác nhau; cần xác định URL cụ thể, package/version và cơ chế cập nhật. Một nguồn không có owner hoặc không còn business purpose nên được xem xét loại bỏ.

## 3. Đánh giá quyền mà script thực sự nhận được

Third-party script được nhúng trực tiếp bằng thẻ script không chạy trong sandbox riêng. Nó thực thi trong realm của document và thường có thể truy cập DOM, storage không được bảo vệ, JavaScript object toàn cục và các API mà trang cung cấp. CSP host allowlist chỉ quyết định nguồn nào được phép tải script; nó không giới hạn script từ nguồn được phép chỉ đọc một phần DOM.

Trước khi chấp thuận, trả lời:

1. Script có được tải trên mọi trang hay chỉ một route cần tính năng?
2. Nó có chạy trên trang chứa dữ liệu cá nhân, thanh toán, hồ sơ hoặc admin không?
3. Nó đọc những field, form hoặc DOM node nào?
4. Nó gửi dữ liệu đến origin nào và vì mục đích gì?
5. Nó có tải thêm script, worker hoặc iframe động không?
6. Nó có ghi vào cookie, localStorage, sessionStorage hoặc IndexedDB không?
7. Nó có thể thay đổi form action, link, navigation hoặc nội dung bảo mật quan trọng không?
8. Có thể thay bằng API server-to-server, thư viện nội bộ hoặc iframe sandbox không?

Một analytics script đặt trên trang đăng nhập có thể quan sát username hoặc trạng thái đăng nhập nếu triển khai không cẩn thận. Một chat widget trên trang quản trị có thể nhìn thấy dữ liệu mà operator đang xem. Giới hạn script vào đúng route và đúng thời điểm giúp giảm dữ liệu có thể bị lộ.

## 4. Xác minh nhà cung cấp và chuỗi cung ứng

Review không dừng ở việc nhận diện domain. Đánh giá nhà cung cấp và cách mã được phát hành:

- Nhà cung cấp có danh tính pháp lý, kênh hỗ trợ và quy trình security disclosure rõ không?
- Có tài liệu về dữ liệu thu thập, mục đích, retention và subprocessors không?
- Có cam kết thông báo khi xảy ra sự cố hoặc thay đổi script không?
- Tài khoản quản trị tag manager/CDN có MFA, RBAC và audit không?
- Ai có quyền publish script và ai có quyền thay đổi production container?
- Có version release, changelog, checksum, signature hoặc provenance không?
- Package có được duy trì, có advisory bảo mật và chính sách hỗ trợ không?
- Có thể khóa version và rollback nhanh không?
- Có quy trình xử lý khi vendor domain hoặc account bị compromise không?

Với package được bundle, kiểm tra cả dependency bắc cầu, package lifecycle scripts, lockfile, registry nguồn và build pipeline. Dùng lockfile có thể tái lập build; SBOM và provenance giúp xác định package nào đi vào artifact. Chúng không tự chứng minh mã an toàn, nhưng giúp truy vết và phản ứng nhanh khi có advisory hoặc package bị xâm nhập.

Không cài package chỉ vì tên gần giống package phổ biến. Xác minh package name, maintainer, repository, release history và nguồn registry; chú ý typosquatting, dependency confusion và package bị takeover.

## 5. Pin version và Subresource Integrity

Nếu tải script tĩnh từ CDN, tránh tham chiếu một URL có nội dung thay đổi không kiểm soát như latest hoặc unversioned path. Pin version cụ thể giúp update trở thành thay đổi có thể review. Với resource tĩnh hỗ trợ, Subresource Integrity (SRI) cho browser kiểm tra nội dung tải về có khớp hash đã khai báo hay không.

Ví dụ:

~~~html
<script
  src="https://cdn.vendor.example/widget/4.2.1/widget.min.js"
  integrity="sha384-REPLACE_WITH_VERIFIED_BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

Digest trong ví dụ là placeholder. Khi triển khai, tạo hash từ đúng artifact đã lấy qua kênh phát hành tin cậy, xác minh version và lưu hash trong source control. Không tự tính hash từ một file vừa tải về từ URL đang nghi ngờ rồi coi đó là xác minh độc lập.

Với tài nguyên cross-origin, server cung cấp script cần trả CORS header phù hợp để browser thực hiện kiểm tra SRI; thuộc tính crossorigin="anonymous" thường được dùng cho trường hợp này. Nếu cấu hình CORS hoặc digest không khớp, browser sẽ chặn tài nguyên. Kiểm thử điều này trong staging trước khi phát hành.

### 5.1. SRI bảo vệ điều gì và không bảo vệ điều gì?

SRI phù hợp với file tĩnh có version và nội dung ổn định. Nó giúp phát hiện CDN hoặc đường truyền trả về byte khác với digest đã pin. Nhưng SRI không:

- Review logic của script đã được pin; mã độc vẫn có thể được hash và phê duyệt nhầm.
- Tự bảo vệ script được tải động bởi script khác nếu các resource đó không có integrity policy phù hợp.
- Bảo vệ API hoặc dữ liệu mà script hợp lệ được phép truy cập.
- Thay thế CSP, authorization hoặc kiểm soát supply chain.
- Giải quyết cập nhật thường xuyên nếu team không có quy trình cập nhật digest.

Khi vendor phát hành bản vá, version và hash cần được cập nhật qua pull request/review, chạy test và phát hành có kiểm soát. Không bỏ integrity attribute chỉ để khắc phục lỗi tải script; điều đó làm mất một lớp xác minh mà không giải quyết nguyên nhân.

### 5.2. Self-hosting có phải lúc nào cũng an toàn hơn?

Self-hosting một bản script đã review và pin có thể giảm phụ thuộc runtime vào CDN của vendor, giúp kiểm soát cache và integrity. Nhưng nó chuyển trách nhiệm cập nhật bảo mật, provenance và patch sang đội vận hành ứng dụng. Nếu copy một file rồi không cập nhật, self-hosting có thể giữ lại phiên bản dễ bị khai thác lâu hơn.

Quyết định self-host hay tải từ vendor cần cân nhắc:

- Khả năng xác minh artifact và cập nhật kịp thời.
- Yêu cầu privacy, network egress và data residency.
- Tần suất release và quy trình kiểm thử.
- Cache invalidation và rollback.
- Rủi ro vendor có thể thay đổi nội dung ở runtime.

Dù chọn cách nào, version, nguồn gốc và owner phải rõ ràng.

## 6. Dùng CSP để giới hạn nguồn script

CSP được gửi qua HTTP response header và browser thực thi. Directive script-src kiểm soát nguồn script; script-src-elem áp dụng cho script element; script-src-attr kiểm soát inline event handler trong browser hỗ trợ directive này. Nếu không có directive chuyên biệt, script-src hoặc default-src có thể làm fallback theo quy tắc CSP.

Ví dụ policy minh họa:

~~~http
Content-Security-Policy:
  default-src 'self';
  base-uri 'self';
  object-src 'none';
  script-src 'self' https://static.vendor.example;
  script-src-attr 'none';
  connect-src 'self' https://api.example;
  img-src 'self' data: https://images.vendor.example;
  frame-src https://player.vendor.example;
  frame-ancestors 'self';
  form-action 'self'
~~~

Đây là ví dụ cần điều chỉnh theo ứng dụng. Chỉ thêm host thật sự cần cho từng loại resource; không thêm một domain vào script-src chỉ vì ứng dụng dùng hình ảnh hoặc API của domain đó. connect-src, img-src và frame-src có mục đích khác nhau. Không dùng wildcard rộng như https: hoặc *.example để tránh phải inventory nguồn.

### 6.1. Host allowlist không phải sandbox

Khi một host được cho phép trong script-src, browser có thể tải script từ host đó theo policy. Nếu host phục vụ nhiều nội dung hoặc cho phép user-controlled uploads, việc tin cậy toàn host có thể mở rộng phạm vi đáng kể. Một path cụ thể có thể giúp thu hẹp policy, nhưng cần hiểu cách browser áp dụng host-source path matching, redirect và các khác biệt triển khai.

Ưu tiên nguồn có host/path ổn định và chỉ phục vụ artifact đã kiểm soát. Tránh cho phép domain chia sẻ nơi nhiều tenant có thể publish script tùy ý. Không giả định CORS chặn script được nhúng: CORS và CSP là cơ chế khác nhau; CORS chủ yếu kiểm soát việc đọc response trong một số context, còn script element có thể tải tài nguyên cross-origin theo quy tắc riêng.

## 7. Nonce, hash và strict-dynamic

Nonce và hash có thể giới hạn inline script được phép chạy:

- Nonce là giá trị ngẫu nhiên mật mã được tạo cho từng response; giá trị tương ứng xuất hiện trong CSP header và script element do ứng dụng kiểm soát.
- Hash cho phép một nội dung inline cụ thể có digest khớp policy.
- strict-dynamic trong CSP3 cho phép trust từ script được nonce/hash tin cậy lan tới script mà nó tạo hoặc nạp theo quy tắc của directive.

Ví dụ policy có nonce:

~~~http
Content-Security-Policy:
  script-src 'nonce-{RANDOM_PER_RESPONSE}' 'strict-dynamic' 'self' https://static.vendor.example;
  object-src 'none';
  base-uri 'self';
  script-src-attr 'none'
~~~

Placeholder phải được thay bằng nonce mới, khó đoán cho từng response. Không dùng nonce cố định trong source code hoặc một giá trị chung cho mọi người dùng. Chỉ gắn nonce vào script do ứng dụng kiểm soát; không cấp nonce cho markup hoặc script do người dùng gửi.

Khi browser hỗ trợ CSP3 strict-dynamic, host/source expression như 'self' và host allowlist có thể bị bỏ qua cho việc tải script được trust propagation điều khiển; chúng thường đóng vai trò fallback cho browser cũ hơn. Vì vậy cần hiểu compatibility behavior và kiểm thử trên browser mục tiêu. Một loader được nonce tin cậy có thể nạp script tiếp theo; nếu loader nhận URL từ input không tin cậy, trust propagation có thể mở rộng thành đường tải mã nguy hiểm.

Không thêm strict-dynamic chỉ để policy ngắn hơn. Review loader, URL selection và mọi dynamic script creation; ưu tiên mapping từ logical key sang URL cố định. Nếu không cần dynamic loader, giữ policy đơn giản hơn.

## 8. Rà soát tag manager và dynamic loader

Tag manager có thể thêm hoặc sửa script mà không cần deploy ứng dụng. Đây là một kênh thay đổi production code và cần quy trình quản trị tương đương release phần mềm:

- Chỉ một nhóm nhỏ được quyền publish container.
- Bật MFA, phân quyền theo môi trường và thu hồi tài khoản không còn sử dụng.
- Bật audit/version history và yêu cầu review trước publish.
- Tách container staging và production.
- Hạn chế custom HTML tag và script tùy ý.
- Lưu danh sách tag, trigger, variable và vendor destination.
- Kiểm tra ai có thể thay đổi trigger để script chạy trên trang nhạy cảm.
- Có quy trình rollback container và xử lý khi account bị compromise.

Với dynamic loader tự viết, kiểm tra mọi nguồn tạo URL script: API response, configuration endpoint, query parameter, data attribute, localStorage hoặc remote manifest. Không cho phép server trả về một URL tùy ý rồi loader đưa thẳng vào document.createElement("script"). Dùng allowlist logical key và mapping URL cố định; validate schema và chữ ký/version của manifest nếu kiến trúc cần cập nhật từ xa.

## 9. Giới hạn phạm vi tải script theo route

Không tải mọi third-party script trên mọi trang. Một script chỉ cần ở trang hỗ trợ khách hàng không nên được tải trên trang đăng nhập, thanh toán hoặc quản trị nếu không có lý do rõ ràng.

Biện pháp:

- Chỉ import SDK tại component hoặc route cần dùng.
- Không đặt mọi script trong global layout nếu chỉ một tính năng sử dụng.
- Tắt script trước khi người dùng đồng ý nếu consent policy yêu cầu.
- Không tải marketing/analytics script trên form hoặc trang có dữ liệu nhạy cảm nếu không có mục đích được duyệt.
- Dùng server-side integration khi không cần code chạy trong browser.
- Tách ứng dụng admin hoặc khu vực nhạy cảm khỏi các tag manager không cần thiết.

Lazy loading giảm thời gian tải và phạm vi trang, nhưng không tự tạo sandbox. Khi script được tải, nó vẫn có quyền của document. Cần kiểm tra thời điểm tải, điều kiện consent và khả năng script được tải trước khi policy hoặc consent state sẵn sàng.

## 10. Phân biệt script nhúng trực tiếp với iframe

Nếu một widget cần chạy mã do vendor kiểm soát, iframe trên origin riêng có thể tạo ranh giới cô lập tốt hơn script nhúng trực tiếp. Iframe sandbox cho phép cấp một số capability có chọn lọc; frame-src kiểm soát nguồn frame và frame-ancestors kiểm soát site nào được nhúng trang hiện tại.

Khi dùng iframe:

- Dùng origin riêng không chia sẻ cookie hoặc credential với ứng dụng chính.
- Bật sandbox với quyền tối thiểu; chỉ thêm allow-scripts, allow-forms hoặc capability khác khi cần.
- Không kết hợp allow-scripts và allow-same-origin một cách tùy tiện; kết hợp này có thể làm giảm đáng kể isolation khi frame cùng origin với parent.
- Dùng postMessage với kiểm tra event.origin, event.source và schema message.
- Không gửi token, dữ liệu hồ sơ hoặc quyền truy cập rộng vào frame nếu không cần.
- Đặt CSP riêng cho nội dung frame.

Iframe không phải giải pháp tuyệt đối. Nếu cấp quá nhiều sandbox flags hoặc truyền dữ liệu nhạy cảm qua postMessage, ranh giới có thể mất tác dụng. Nhưng với widget bên thứ ba có giao diện độc lập, iframe origin riêng thường dễ kiểm soát hơn việc trao quyền DOM của trang chính cho script trực tiếp.

## 11. Kiểm soát các nguồn tài nguyên liên quan

Third-party script có thể tải hoặc giao tiếp với nhiều loại resource. Review riêng từng directive thay vì chỉ tập trung vào script-src:

| Resource/hoạt động | CSP directive thường liên quan | Câu hỏi review |
|---|---|---|
| Script element và module | script-src, script-src-elem | Có đúng source/version và integrity không? |
| Inline event handler | script-src, script-src-attr | Có thể loại bỏ và đặt script-src-attr 'none' không? |
| Fetch/XHR/WebSocket | connect-src | Script có gửi dữ liệu đến endpoint nào? |
| Image/pixel | img-src | Có tracking pixel hoặc endpoint nhận dữ liệu không? |
| Iframe | frame-src | Nội dung frame có origin riêng và sandbox không? |
| Form submission | form-action | Script có thể thay đổi form action đến đích nào? |
| Worker | worker-src | Có worker/blob URL hoặc worker từ nguồn ngoài không? |
| Font/style | font-src, style-src | Có cần nguồn ngoài và có thể thu hẹp không? |
| Object/embed | object-src | Có thể đặt 'none' không? |

CSP không phải data-loss prevention hoàn chỉnh. Một script được phép có thể truyền dữ liệu qua các kênh được policy cho phép; một số navigation hoặc resource request cũng có thể tạo side channel. Vì vậy cần giảm dữ liệu mà script nhìn thấy, kiểm soát origin và API, review privacy, đồng thời dùng CSP như một phần của defense-in-depth.

## 12. Dependency và script đã bundle vào ứng dụng

Không phải third-party code nào cũng được tải từ CDN lúc runtime. Package có thể được bundle trực tiếp vào JavaScript artifact. CSP thường chỉ thấy bundle được tải từ origin ứng dụng, không phân biệt đoạn code nội bộ với package bên thứ ba nằm bên trong.

Vì vậy, review supply chain build:

1. Kiểm tra package manifest và lockfile.
2. Xác minh package name, registry, maintainer và repository.
3. Kiểm tra direct/transitive dependencies và advisory.
4. Tạo SBOM cho artifact phát hành.
5. Review package install scripts và build-time plugin.
6. Pin version và tái lập build từ lockfile.
7. Xác minh provenance/signature nếu hệ sinh thái cung cấp.
8. Scan artifact và kiểm tra diff khi dependency được nâng cấp.
9. Loại bỏ package không còn dùng và dependency trùng lặp không cần thiết.

Nếu package cung cấp script runtime từ URL riêng, quản lý URL đó như third-party source. Nếu package đã được bundle, quản lý nó qua dependency inventory, lockfile, SBOM và release process; không kỳ vọng CSP host allowlist sẽ phân biệt được mã package bên trong bundle.

## 13. Source map, debug artifact và thông tin phát hành

Source map giúp debugging nhưng có thể tiết lộ source code, đường dẫn build, tên module và cấu trúc nội bộ nếu được public không chủ đích. Kiểm tra:

- Production bundle có phát hành source map công khai không?
- Source map có chứa sourcesContent hoặc source file nội bộ không?
- Có cần upload source map riêng tới error monitoring với quyền truy cập hạn chế không?
- Có lộ token, URL nội bộ hoặc build path trong source map không?
- CDN có phục vụ debug build hoặc file chưa được duyệt không?

Source map không tự tạo XSS và không phải secret nếu source code vốn public; rủi ro là lộ thông tin nội bộ hoặc logic không nên công khai. Không xóa source map một cách máy móc nếu hệ thống cần debugging; quản lý quyền, vị trí lưu và retention phù hợp.

## 14. CSP Report-Only và theo dõi thay đổi nguồn

Trước khi enforce policy mới, có thể triển khai Content-Security-Policy-Report-Only để quan sát resource nào sẽ bị chặn. Report-Only không chặn script; nó chỉ giúp đánh giá tác động và phát hiện nguồn ngoài inventory.

Quy trình:

1. Bật report-only policy có nguồn hẹp dự kiến.
2. Thu thập violation report trong thời gian đủ bao phủ các luồng sử dụng.
3. Phân loại nguồn hợp lệ, nguồn không còn dùng, nguồn lạ và nguồn do dynamic loader thêm.
4. Xác minh owner và business purpose của từng nguồn.
5. Loại bỏ nguồn thừa hoặc thu hẹp policy.
6. Kiểm thử staging và chuyển sang enforcing.
7. Theo dõi report sau deploy và cập nhật inventory khi có thay đổi đã phê duyệt.

Report endpoint cần rate limit, giới hạn kích thước và bảo vệ quyền truy cập. Report có thể chứa URL, path hoặc thông tin liên quan đến người dùng; không lưu vô hạn và không hiển thị report thô cho người không có quyền. Không thêm host vào allowlist chỉ để làm report biến mất; điều tra lý do script được yêu cầu trước.

## 15. Quy trình review trước khi thêm hoặc cập nhật script

Một thay đổi third-party script nên đi qua quy trình giống thay đổi dependency production:

1. **Yêu cầu:** nêu tính năng, owner, trang cần chạy và lý do không dùng giải pháp nội bộ.
2. **Inventory:** ghi vendor, URL, version, package, loading method và mọi source phụ.
3. **Data review:** xác định DOM/form/API/data mà script có thể quan sát và truyền đi.
4. **Vendor review:** kiểm tra bảo mật, privacy, quyền publish, lịch sử release và thông báo incident.
5. **Technical review:** xem code/SDK, dependency, dynamic loader, redirect, worker và iframe.
6. **CSP/SRI:** xác định directive cần thêm, version pin và integrity strategy.
7. **Isolation:** cân nhắc route scope, origin riêng, iframe sandbox hoặc server-side integration.
8. **Testing:** kiểm tra CSP, SRI, network calls, browser behavior, consent và chức năng khi script bị chặn.
9. **Approval:** ghi người review, người owner, rủi ro còn lại và thời hạn review tiếp.
10. **Deployment:** rollout có thể rollback, theo dõi lỗi và CSP violation.

Không chấp thuận một script chỉ vì nhà cung cấp nổi tiếng hoặc đã được một team khác dùng. Context của trang, dữ liệu hiển thị và quyền mà script nhận có thể khác nhau.

## 16. Xử lý khi third-party source bị compromise

Nếu vendor account, CDN, package hoặc tag manager bị nghi ngờ compromise:

- Tạm dừng hoặc gỡ source bị ảnh hưởng khỏi trang qua release/configuration đã được kiểm soát.
- Thu hẹp CSP để chặn host hoặc đường tải không còn tin cậy; nhớ kiểm tra cả dynamic loader và cache.
- Rollback về artifact/version đã xác minh, không quay lại một bản chưa rõ provenance.
- Xóa cache CDN/service worker nếu chúng có thể giữ script bị thay đổi.
- Xác định route, thời gian và nhóm người dùng đã tải script.
- Kiểm tra network telemetry, CSP reports, application logs và các API call bất thường.
- Đánh giá dữ liệu mà script có thể truy cập; xem xét credential/session exposure theo threat model.
- Thu hồi hoặc xoay vòng secret nếu có bằng chứng chúng bị lộ; không đưa secret mới vào frontend.
- Phối hợp vendor, incident response, privacy/legal và thông báo theo nghĩa vụ áp dụng.
- Lưu evidence và timeline trong hệ thống incident có quyền hạn chế.

Chỉ xóa thẻ script khỏi template có thể chưa đủ nếu tag manager, service worker, cache hoặc một loader khác vẫn nạp nó. Cần xác minh network request thực tế sau khi containment.

## 17. Kiểm thử third-party script và CSP

Kiểm thử nên xác minh cả policy lẫn hành vi runtime:

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Inventory | Mở các route và luồng quan trọng, quan sát network script requests | Mọi nguồn đều có owner và purpose; nguồn lạ được điều tra. |
| CSP allowlist | Script từ host không được phép | Browser chặn theo enforcing policy. |
| CSP directive | Script, image, frame và connect từ các nguồn khác nhau | Chỉ directive tương ứng cho phép đúng nguồn cần thiết. |
| SRI | Artifact khớp digest và artifact bị thay đổi | Bản khớp được tải; bản sai integrity bị chặn. |
| CORS/SRI | Cross-origin script thiếu CORS response phù hợp | Browser không chấp nhận SRI resource theo yêu cầu. |
| Nonce | Nonce hợp lệ, thiếu nonce, nonce cũ hoặc nonce cố định | Chỉ script được cấp nonce hợp lệ theo response được cho phép. |
| Dynamic loader | Loader nhận key lạ hoặc URL ngoài allowlist | Không tạo script element cho nguồn không được phép. |
| Tag manager | User không có quyền publish thử thay đổi container | Bị từ chối; thay đổi được audit. |
| Route scope | Script chỉ cần ở một trang | Không tải trên login, payment hoặc admin nếu không được duyệt. |
| Iframe isolation | Widget thử truy cập parent DOM/cookie hoặc gửi message sai origin | Sandbox/origin boundary ngăn hành vi; parent từ chối message không hợp lệ. |
| Consent | Script tracking trước và sau consent state | Chỉ tải theo policy và trạng thái consent. |
| Network egress | Script gửi request tới origin không được phép | CSP chặn khi thuộc directive được kiểm soát; telemetry ghi nhận. |
| Dependency update | Nâng version/package và thay lockfile | SBOM, scan, test và review được cập nhật. |
| Report-Only | Nguồn mới xuất hiện trong violation report | Có owner điều tra; report được giới hạn và bảo vệ. |
| Incident drill | Chặn source bị compromise và purge cache | Không còn request tải source đó trong các route được kiểm tra. |

Kiểm thử trên browser mục tiêu và môi trường có proxy/CDN giống production. CSP report-only không chứng minh resource đã bị chặn; phải kiểm tra enforcing policy. Network tab cũng không thay thế inventory từ build artifact vì package có thể đã được bundle.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ review domain, không review script/version | Không biết artifact hoặc nội dung thực tế đã thay đổi ra sao. | Pin version, inventory URL và xác minh artifact. |
| Cho phép wildcard CDN hoặc shared host | Tin cậy quá nhiều nội dung trên cùng origin. | Dùng nguồn hẹp, host/path ổn định và SRI khi phù hợp. |
| Nghĩ CSP host allowlist sandbox script | Script vẫn chạy với quyền của document. | Giảm data exposure, dùng iframe origin riêng khi cần isolation. |
| Dùng latest/unversioned URL | Nội dung có thể đổi ngoài release của ứng dụng. | Pin version và có quy trình update. |
| Tin SRI thay thế review | Mã độc vẫn có thể được pin nhầm; dynamic loader có thể tải mã khác. | Kết hợp provenance, review, CSP và SRI. |
| Bỏ SRI khi digest lỗi | Mất integrity protection mà không tìm nguyên nhân. | Xác minh artifact/version và cập nhật digest qua review. |
| Cho tag manager quyền publish rộng | Một tài khoản có thể thêm mã production trên nhiều trang. | MFA, RBAC, audit, approval và rollback. |
| Nạp script vendor trên mọi route | Tăng phạm vi dữ liệu và quyền bị lộ. | Chỉ tải tại route cần thiết. |
| Dùng nonce cố định | Attacker có thể tái sử dụng nonce đã biết. | Sinh nonce ngẫu nhiên theo từng response. |
| Dùng strict-dynamic mà không review loader | Script được trust có thể nạp thêm nguồn tùy ý. | Kiểm soát URL loader bằng allowlist và test. |
| Chỉ dựa vào CSP Report-Only | Report-Only không chặn resource. | Chuyển sang enforcing sau khi phân loại và kiểm thử. |
| Quên script đã bundle | CSP không cho biết package nào nằm trong bundle. | Review lockfile, SBOM và build pipeline. |

## 19. Checklist thiết kế và review

1. Có inventory tất cả script tĩnh, dynamic, inline, tag manager và package đã bundle không?
2. Mỗi source có business purpose, owner, version, URL và review date không?
3. Script có thật sự cần chạy trong document chính hay có thể dùng server-side integration/iframe sandbox không?
4. DOM, form, storage và dữ liệu nhạy cảm mà script có thể truy cập đã được xác định chưa?
5. Vendor, tài khoản publish, registry, CDN và build pipeline có quy trình bảo mật và audit không?
6. Version có được pin; artifact có provenance và SRI khi phù hợp không?
7. CSP script-src/script-src-elem có nguồn hẹp; script-src-attr có được hạn chế không?
8. connect-src, img-src, frame-src, worker-src và form-action có được review riêng không?
9. Nonce có ngẫu nhiên theo response; strict-dynamic có loader an toàn và đã test compatibility không?
10. Tag manager có MFA, RBAC, staging, approval, audit và rollback không?
11. Script chỉ được tải ở route cần thiết và theo consent policy không?
12. Dependency inventory, lockfile, SBOM và source map có được quản lý không?
13. CSP Report-Only và enforcing test có bao phủ browser/route quan trọng không?
14. Có quy trình gỡ nguồn, purge cache, điều tra và xoay vòng credential khi source bị compromise không?
15. Có owner và lịch rà soát định kỳ cho từng third-party script không?

Rà soát third-party script là kiểm soát chuỗi cung ứng và quyền thực thi trong browser. Hãy biết chính xác script nào được tải, ai sở hữu, dữ liệu nào nó nhìn thấy và nó có thể gửi dữ liệu đi đâu. Pin version, xác minh artifact bằng SRI khi phù hợp, giới hạn nguồn bằng CSP, giảm phạm vi route và dùng iframe origin riêng cho widget cần cô lập. CSP không sandbox script được phép; vì vậy inventory, review vendor, kiểm soát update, kiểm thử runtime và quy trình thu hồi phải được duy trì trong suốt vòng đời tích hợp.
