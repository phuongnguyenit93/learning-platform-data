# Patch thư viện sanitizer khi có bypass

HTML sanitizer là một lớp bảo vệ quan trọng khi sản phẩm cần hiển thị nội dung rich text do người dùng hoặc hệ thống bên ngoài cung cấp. Sanitizer phân tích HTML rồi loại bỏ hoặc biến đổi những cấu trúc không được phép theo policy. Tuy nhiên, sanitizer là phần mềm có parser, cấu hình và phụ thuộc riêng; lỗi trong thư viện, DOM implementation hoặc khác biệt giữa các trình duyệt có thể tạo bypass. Khi có bypass được công bố hoặc phát hiện trong sản phẩm, cần xử lý như một vấn đề bảo mật của chuỗi xử lý nội dung: xác định phiên bản bị ảnh hưởng, nâng cấp lên bản đã sửa, kiểm tra cấu hình và chứng minh bằng regression test.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **HTML sanitization** và tập trung vào cách phản ứng khi sanitizer có bypass. Mục tiêu là khôi phục ranh giới tin cậy của nội dung HTML, giảm thời gian phơi nhiễm, cập nhật dependency an toàn và ngăn lỗi quay lại. Không nên coi một bản vá chuỗi tạm thời hoặc một thay đổi regex là thay thế cho bản sửa của thư viện.

## 1. Bypass sanitizer có nghĩa là gì?

Sanitizer nhận nội dung có thể chứa markup không tin cậy, phân tích cấu trúc rồi tạo kết quả chỉ gồm các phần tử và thuộc tính được policy cho phép. Bypass xảy ra khi một input vượt qua quá trình này nhưng kết quả cuối vẫn chứa cấu trúc hoặc hành vi mà policy định loại bỏ.

Bypass có thể xuất phát từ nhiều lớp:

- Lỗi parser hoặc sanitizer khiến một cấu trúc HTML nguy hiểm không bị nhận diện.
- Mutation XSS (mXSS): browser parser hoặc thao tác DOM biến đổi markup sau sanitize, khiến cấu trúc cuối khác cấu trúc sanitizer đã kiểm tra.
- Khác biệt parsing giữa sanitizer, DOM implementation phía server và trình duyệt người dùng.
- Cấu hình allowlist quá rộng, cho phép tag, attribute, namespace hoặc URL scheme không cần thiết.
- Ứng dụng sửa chuỗi sau sanitize, ghép thêm markup hoặc đưa kết quả vào một context khác.
- Dependency bên dưới, chẳng hạn DOM parser hoặc HTML processing library, có lỗi ảnh hưởng đến cách sanitizer nhìn thấy cấu trúc.

Không phải mọi báo cáo bypass đều ảnh hưởng đến mọi cấu hình. Khả năng khai thác phụ thuộc phiên bản thư viện, cấu hình, loại input, môi trường browser/server, cách sử dụng kết quả và vị trí hiển thị. Cần xác minh phạm vi thực tế thay vì chỉ nhìn tên CVE hoặc tiêu đề advisory.

## 2. Phản ứng ban đầu khi nhận thông tin bypass

Khi nhận advisory, báo cáo nghiên cứu hoặc phát hiện nội bộ, cần ghi nhận và phân loại ngay:

1. Xác định thư viện sanitizer, phiên bản đang chạy và tất cả nơi sử dụng.
2. Xác định bypass ảnh hưởng đến loại nội dung hoặc cấu hình nào: HTML tag, attribute, URL, SVG, MathML, CSS, namespace hay parser behavior.
3. Xác định ứng dụng có dùng sanitizer ở client, server, worker, email rendering, preview, export hoặc tác vụ nền không.
4. Xác định dependency trực tiếp và dependency bắc cầu liên quan đến parser/DOM implementation.
5. Kiểm tra bản vá chính thức, phiên bản đã sửa, điều kiện nâng cấp và thay đổi hành vi.
6. Đánh giá nội dung đã lưu hoặc đã xuất trong thời gian bị ảnh hưởng; xác định có cần rà soát hoặc xử lý lại dữ liệu hay không.

Thông tin tối thiểu nên được ghi vào ticket bảo mật: advisory hoặc mã tham chiếu, package name, phiên bản hiện tại, phiên bản đã sửa, cấu hình đang dùng, đường đi dữ liệu bị ảnh hưởng, mức độ phơi nhiễm, biện pháp giảm thiểu, người chịu trách nhiệm và mốc hoàn tất.

Không đưa nội dung khai thác chưa được xác minh vào production để thử. Dùng test fixture cô lập, môi trường staging hoặc reproduction do nhóm bảo mật kiểm soát. Nếu báo cáo chứa dữ liệu độc hại, lưu trữ và chia sẻ theo quy trình xử lý security evidence, không dán tùy tiện vào issue công khai hoặc log.

## 3. Xác định phiên bản và phạm vi dependency

Ứng dụng có thể gọi sanitizer trực tiếp hoặc thông qua wrapper, component hay framework. Một package có thể xuất hiện ở nhiều phiên bản trong dependency tree; chỉ nâng dependency khai báo trực tiếp chưa chắc đã thay thế phiên bản thực sự được bundle hoặc chạy ở server.

### 3.1. Tìm tất cả nơi sanitizer được sử dụng

Kiểm tra:

- Package manifest và lockfile của từng workspace/package.
- Dependency tree ở runtime và build time.
- Bundle frontend thực tế được phát hành.
- Server-side rendering, worker, job, preview và email service.
- Wrapper nội bộ hoặc helper có tên chung như sanitizeHtml, cleanMarkup, safeRichText.
- Plugin, extension hoặc component có thể mang sanitizer riêng.

Ví dụ các lệnh kiểm tra trong dự án Node.js:

~~~bash
npm ls dompurify
npm explain dompurify
~~~

Tên package ở đây là ví dụ cho một ứng dụng dùng DOMPurify. Với package khác, thay bằng tên dependency thực tế. Dùng lệnh tương đương của package manager và kiểm tra cả workspace, lockfile lẫn bundle. Đừng kết luận đã cập nhật chỉ vì manifest có version range mới; cần xác minh version được cài và đóng gói.

### 3.2. Kiểm tra dependency bắc cầu

Sanitizer có thể phụ thuộc DOM implementation hoặc parser khác khi chạy server. Nếu bypass liên quan đến cách parser xây dựng DOM, cần kiểm tra cả dependency đó và phiên bản tương thích được sanitizer hỗ trợ. Không tự nâng một DOM implementation lên phiên bản mới nhất nếu sanitizer chưa hỗ trợ hoặc API thay đổi có thể làm sai behavior.

Sử dụng dependency tree, package manager audit, SBOM và công cụ quét dependency để xác định các bản sao đang được sử dụng. Nếu có nhiều phiên bản, xác định code path nào load phiên bản nào; package bị tồn tại trong lockfile nhưng không được gọi vẫn khác với package nằm trong bundle production.

### 3.3. Đối chiếu advisory với cấu hình thực tế

Đọc nguồn advisory và release notes chính thức để xác định:

- Phiên bản bị ảnh hưởng và phiên bản chứa bản sửa.
- Điều kiện khai thác và các cấu hình liên quan.
- Thay đổi allowlist hoặc behavior có thể ảnh hưởng nội dung hợp lệ.
- Có cần cập nhật đồng thời parser, DOM implementation hoặc framework không.
- Có migration note, breaking change hoặc yêu cầu thay đổi API không.

Ưu tiên nguồn từ dự án upstream, maintainer, cơ sở dữ liệu advisory đáng tin cậy và nhà cung cấp package. Không chọn một phiên bản chỉ dựa trên bài đăng mạng xã hội hoặc bản fork không rõ nguồn gốc.

## 4. Nâng cấp lên bản đã sửa

Khi đã xác định phiên bản khắc phục, cập nhật dependency theo package manager của dự án. Dùng phiên bản đã được maintainer xác nhận là fixed version và tương thích với ứng dụng. Không tự đoán số phiên bản nếu advisory chưa rõ.

Ví dụ minh họa:

~~~bash
npm install dompurify@<fixed-version>
npm ls dompurify
~~~

Thay placeholder bằng phiên bản đã xác minh từ advisory/release chính thức. Nếu dự án dùng pnpm hoặc Yarn, cập nhật theo công cụ và lockfile tương ứng. Commit cả manifest và lockfile; không sửa tay resolved version trong lockfile nếu package manager có thể tái tạo chính xác.

Sau cập nhật:

1. Cài dependency sạch theo quy trình CI, ví dụ npm ci khi dự án dùng npm và lockfile được quản lý.
2. Xác minh dependency tree chỉ ra bản đã sửa ở các code path liên quan.
3. Kiểm tra bundle frontend và artifact server để chắc chắn không còn bản cũ.
4. Kiểm tra package trùng phiên bản, cache build và artifact đã publish.
5. Xem release notes về breaking changes, default policy hoặc behavior mới.
6. Chạy unit, integration, browser và security regression tests.

Không dùng force override hoặc package resolution để ép một phiên bản không tương thích nếu chưa xác minh. Nếu cần override dependency bắc cầu, ghi rõ lý do, kiểm thử API tương thích và theo dõi để loại bỏ override khi upstream đã cập nhật.

## 5. Mitigation tạm thời trong khi chờ patch

Nếu chưa có bản sửa phù hợp hoặc chưa thể triển khai ngay, cần giảm exposure theo đường dữ liệu thực tế. Biện pháp tạm thời phải có owner, thời hạn và điều kiện gỡ bỏ:

- Tạm dừng tính năng nhận hoặc render rich HTML; hiển thị nội dung như văn bản bằng textContent hoặc cơ chế template auto-escape.
- Tạm thời chỉ cho phép một tập tag/attribute rất nhỏ đã được xác minh, nếu advisory cho phép mitigation bằng cấu hình.
- Loại bỏ đường dùng raw HTML, helper bypass escaping hoặc API cho phép chèn markup chưa kiểm soát.
- Chặn hoặc cách ly loại nội dung cụ thể bị ảnh hưởng, chẳng hạn namespace hoặc tính năng không cần thiết, nếu policy hỗ trợ rõ ràng.
- Giảm quyền người dùng có thể tạo hoặc chỉnh sửa rich content nếu đó là nguồn phơi nhiễm thực tế.
- Dùng CSP và Trusted Types để giảm tác động của một số đường thực thi trong browser, như defense-in-depth.

Không tự thêm regex để xóa chuỗi được nêu trong advisory rồi coi vấn đề đã đóng. HTML parsing phức tạp và một biến thể khác có thể vượt qua. Không thay sanitizer bằng một thư viện không được duy trì hoặc một parser tự viết. Nếu không có mitigation đáng tin cậy, tắt tính năng HTML thô cho đến khi bản vá được triển khai.

Mitigation không được làm mất tính toàn vẹn dữ liệu âm thầm. Nếu chuyển từ rich HTML sang plain text, thông báo cho các thành phần liên quan và giữ nội dung gốc theo quy trình lưu trữ an toàn nếu nghiệp vụ cần. Không ghi đè nội dung gốc bằng một phiên bản bị cắt hoặc biến đổi mà không có quyết định dữ liệu rõ ràng.

## 6. Rà soát cách gọi sanitizer và cấu hình

Nâng cấp package là cần thiết nhưng chưa đủ nếu ứng dụng gọi sai API hoặc cấu hình quá rộng. Review tất cả call site:

- Có một sanitizer chính thức và được dùng nhất quán không?
- Có nơi nào tắt escaping, trả raw HTML hoặc bypass sanitizer không?
- Allowlist có chỉ chứa tag và attribute cần thiết cho sản phẩm không?
- Có cho phép SVG, MathML, style, iframe, form, custom element hoặc namespace không cần thiết không?
- URL trong href/src có được kiểm tra scheme và policy đích không?
- Có hook hoặc callback tùy chỉnh làm thay đổi DOM sau khi sanitize không?
- Kết quả sanitizer có bị nối thêm chuỗi, sửa DOM hoặc serialize rồi parse lại theo cách khác không?
- Server và browser có dùng cấu hình khác nhau không?

Ví dụ cấu hình tối giản minh họa với DOMPurify:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});
~~~

Đây là ví dụ định hướng allowlist nhỏ, không phải cấu hình phù hợp cho mọi sản phẩm. Cần kiểm tra policy URL của thư viện, cấu hình scheme, behavior theo phiên bản và các yêu cầu rich text thực tế. Không thêm tag/attribute chỉ để làm một bài test hiển thị thành công nếu sản phẩm không cần chúng.

Không mutate chuỗi HTML đã sanitize bằng cách nối markup mới. Nếu cần thêm nội dung, tạo DOM node bằng createElement và gán text bằng textContent; nếu cần thêm rich HTML, đưa toàn bộ nguồn vào một pipeline sanitize có kiểm soát trước khi dùng sink.

## 7. Regression test sau khi nâng cấp

Một bản patch chỉ được coi là có hiệu quả khi test chứng minh bypass đã được chặn trong môi trường thật của ứng dụng và nội dung hợp lệ vẫn hoạt động. Tạo regression fixture tối thiểu từ báo cáo hoặc reproduction đã xác minh; giữ fixture trong kho test nội bộ với quyền phù hợp.

### 7.1. Test bypass đã báo cáo

Với mỗi bypass:

1. Xác định input tối thiểu tái hiện lỗi và điều kiện cấu hình cần thiết.
2. Chạy qua đúng phiên bản cũ trong môi trường cô lập nếu cần xác nhận ảnh hưởng.
3. Chạy cùng fixture qua bản đã sửa.
4. Kiểm tra output DOM sau khi browser parse, không chỉ chuỗi sanitizer trả về.
5. Xác minh không có node, attribute, URL hoặc hành vi ngoài allowlist.
6. Lưu test như regression case để chạy trong CI.

Không đưa payload thử nghiệm có thể thực thi vào trang người dùng hoặc production. Browser test nên chạy trong origin cô lập, không có token, cookie hay dữ liệu thật; chặn network egress và kiểm tra side effect.

### 7.2. Test chức năng hợp lệ

Sanitizer patch có thể thay đổi cách xử lý HTML hợp lệ. Kiểm thử nội dung sản phẩm cần hỗ trợ:

- Đoạn văn, xuống dòng, danh sách và định dạng văn bản được phép.
- Liên kết hợp lệ với scheme và thuộc tính được policy cho phép.
- Ký tự Unicode, entity, quote và nội dung đa ngôn ngữ.
- Nội dung thiếu thẻ đóng hoặc markup không chuẩn mà người dùng có thể gửi.
- Nội dung dài và cấu trúc lồng trong giới hạn.
- Nội dung được lưu trước đó và hiển thị sau khi nâng cấp.

Không nới allowlist chỉ để khôi phục markup cũ nếu markup đó không cần thiết hoặc không an toàn. Nếu behavior thay đổi là breaking change, cập nhật hướng dẫn sản phẩm và thông báo cho owner của tính năng.

### 7.3. Kiểm tra browser và môi trường server

Nếu sanitizer chạy trong browser, kiểm tra các browser được sản phẩm hỗ trợ và DOM cuối cùng. Nếu sanitizer chạy server-side, kiểm tra cả parser/DOM implementation phía server và browser parser khi người dùng nhận HTML. Nếu hai môi trường dùng implementation khác nhau, cần test round-trip: sanitize trên server, render trong browser và xác minh cấu trúc cuối vẫn nằm trong policy.

Đối với mutation XSS, test phải xem DOM sau các bước browser parse, serialize, mutate và render. Chỉ so sánh output string với expected string có thể bỏ qua thay đổi do browser parser.

## 8. Kiểm tra nội dung đã lưu và dữ liệu đã phát hành

Nếu bypass đã tồn tại trong thời gian dài, dữ liệu rich HTML đã lưu có thể đã được xử lý bởi phiên bản lỗi. Việc nâng cấp sanitizer không tự động sửa nội dung đã lưu hoặc các bản cache đã tạo trước đó.

Đánh giá:

- Nội dung nào đã đi qua phiên bản bị ảnh hưởng?
- Nội dung đó có được render lại qua sanitizer mới mỗi lần đọc không?
- Có bản cache HTML, search index, email, export hoặc static page chứa kết quả cũ không?
- Có nội dung đã được sao chép sang hệ thống khác hoặc gửi ra ngoài không?
- Có bằng chứng người dùng đã truy cập nội dung bị ảnh hưởng hoặc có side effect không?

Nếu cần xử lý lại dữ liệu, tạo kế hoạch migration có backup, batch limit, audit trail và khả năng rollback. Không chạy một script rewrite hàng loạt trực tiếp trên production mà chưa thử trên bản sao dữ liệu và xác minh kết quả. Nếu phát hiện dấu hiệu khai thác, phối hợp quy trình incident response để bảo toàn log và xác định phạm vi ảnh hưởng.

Cache phải được invalidated hoặc rebuild nếu chứa sanitized output được tạo bằng phiên bản lỗi. Kiểm tra CDN, application cache, search index và bản render tĩnh; nếu chỉ cập nhật package nhưng vẫn phục vụ HTML cache cũ, người dùng vẫn có thể nhận nội dung không an toàn.

## 9. Triển khai patch an toàn

Một rollout có kiểm soát nên gồm:

1. Merge manifest và lockfile đã cập nhật sau khi CI pass.
2. Build artifact mới từ môi trường sạch, xác minh dependency tree và version trong artifact.
3. Deploy lên staging và chạy regression suite với browser/runtime tương ứng.
4. Triển khai theo canary hoặc nhóm nhỏ nếu hạ tầng hỗ trợ; theo dõi lỗi render, crash, latency và cảnh báo XSS.
5. Mở rộng rollout sau khi xác nhận sanitizer không bị bypass và nội dung hợp lệ vẫn hoạt động.
6. Invalidate cache hoặc rebuild nội dung phát sinh từ phiên bản cũ nếu đánh giá yêu cầu.
7. Theo dõi sau deploy và giữ phương án rollback có kiểm soát.

Rollback cần được cân nhắc kỹ: quay lại phiên bản sanitizer bị ảnh hưởng có thể khôi phục lỗ hổng. Nếu cần rollback vì lỗi tương thích, ưu tiên tắt rich HTML hoặc áp dụng mitigation đã xác minh trong lúc sửa bản build mới; không tự động quay về package dễ bị khai thác.

## 10. Theo dõi sau patch và quản lý vòng đời dependency

Sau triển khai, theo dõi:

- Phiên bản sanitizer và parser đang chạy ở mọi service.
- Kết quả dependency scanning và advisory mới.
- Tỷ lệ lỗi sanitize, lỗi render hoặc nội dung bị loại bỏ tăng bất thường.
- Cảnh báo CSP/Trusted Types và báo cáo browser có liên quan.
- Các call site mới sử dụng raw HTML hoặc bypass escaping.
- Drift giữa manifest, lockfile, bundle và artifact production.

Thiết lập quy trình nhận security advisory, xác định owner package, SLA đánh giá theo mức độ ảnh hưởng và cách phát hành emergency patch. Với dependency quan trọng, dùng SBOM hoặc inventory để tìm nhanh service bị ảnh hưởng. Giữ version pin/lockfile có thể tái lập build và kiểm tra dependency trong CI.

Không nên tự động nâng mọi dependency production lên phiên bản mới nhất mà không test tương thích; nhưng cũng không trì hoãn bản vá bảo mật đã xác minh mà không có lý do và mitigation. Cần có quyết định rủi ro được ghi nhận, owner và thời hạn xử lý.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ nâng manifest, không kiểm tra lockfile/bundle | Production vẫn có thể chạy bản cũ. | Xác minh dependency tree và artifact thực tế. |
| Chỉ cập nhật sanitizer trực tiếp | Dependency parser/DOM bên dưới vẫn có thể chứa lỗi. | Đối chiếu advisory và cập nhật dependency liên quan tương thích. |
| Tự viết regex để loại payload bypass | Bỏ sót biến thể parser và tạo cảm giác an toàn giả. | Dùng bản patch upstream hoặc tắt rich HTML tạm thời. |
| Nới allowlist để nội dung cũ hiển thị lại | Mở thêm tag/attribute có rủi ro. | Chỉ cho phép cấu trúc có nhu cầu sản phẩm và test riêng. |
| Chỉ test chuỗi sanitizer trả về | Bỏ qua mutation của browser parser. | Kiểm tra DOM cuối trong browser. |
| Chỉ test bypass, không test nội dung hợp lệ | Patch có thể phá chức năng rich text. | Chạy cả security regression và compatibility suite. |
| Chỉ cập nhật code, giữ cache cũ | HTML tạo bởi phiên bản lỗi vẫn được phục vụ. | Đánh giá và invalidate/rebuild cache. |
| Rollback về bản dễ bị khai thác | Lỗ hổng được mở lại. | Tắt rich HTML hoặc dùng mitigation đã xác minh khi xử lý lỗi rollout. |
| Xem CSP là bản vá sanitizer | Sink và dữ liệu vẫn có thể không an toàn. | Sửa dependency, pipeline và safe sink; CSP chỉ bổ sung. |

## 12. Checklist xử lý bypass

1. Đã ghi nhận advisory, package, phiên bản bị ảnh hưởng và phiên bản fixed từ nguồn chính thức chưa?
2. Đã tìm tất cả nơi dùng sanitizer, gồm client, server, worker, email, preview và export chưa?
3. Đã kiểm tra dependency bắc cầu, DOM implementation, lockfile và bundle thực tế chưa?
4. Đã đánh giá cấu hình, allowlist, namespace, URL policy và các hook tùy chỉnh chưa?
5. Nếu chưa thể patch ngay, đã tắt hoặc giới hạn rich HTML bằng mitigation đáng tin cậy, có owner và thời hạn chưa?
6. Đã cập nhật manifest và lockfile bằng package manager, không sửa tay version resolved chưa?
7. CI có build sạch và xác minh phiên bản thực sự được đóng gói không?
8. Regression test có tái hiện bypass, kiểm tra DOM trong browser và xác minh side effect không?
9. Compatibility test có xác minh nội dung hợp lệ, Unicode, link và markup sản phẩm cần không?
10. Đã rà soát dữ liệu lưu, cache, export và artifact được tạo trong thời gian bị ảnh hưởng chưa?
11. Rollout có staging/canary, monitoring, cache invalidation và rollback plan không mở lại lỗ hổng không?
12. Có quy trình theo dõi advisory, SBOM/inventory, owner và SLA cho các patch tiếp theo không?

Khi sanitizer có bypass, cần xử lý từ dependency và toàn bộ data flow đến browser sink. Xác minh phiên bản bị ảnh hưởng, nâng cấp lên bản fixed chính thức, rà soát cấu hình và dependency parser, rồi chứng minh bằng regression test trên DOM thực tế. Trong thời gian chờ patch, giảm exposure bằng cách tạm dừng rich HTML hoặc dùng biện pháp đã xác minh; không thay bản vá bằng regex tự chế. Sau triển khai, kiểm tra dữ liệu và cache cũ, theo dõi dependency drift và duy trì quy trình nhận advisory để bản sửa tiếp tục được áp dụng ở mọi nơi.
