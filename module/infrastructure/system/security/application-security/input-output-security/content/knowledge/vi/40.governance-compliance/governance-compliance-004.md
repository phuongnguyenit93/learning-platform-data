# Quy trình cập nhật khi browser hoặc framework thay đổi

Browser và framework thường xuyên thay đổi parser, DOM API, chính sách cookie, cơ chế bảo vệ, cách render template và hành vi tương thích. Một bản cập nhật có thể sửa lỗ hổng bảo mật, loại bỏ API cũ, thay đổi cách xử lý URL hoặc ảnh hưởng tới sanitizer và output encoder. Nếu ứng dụng chỉ nâng phiên bản rồi kiểm tra trang có mở được hay không, thay đổi bảo mật có thể bị bỏ sót. Ngược lại, trì hoãn cập nhật quá lâu khiến ứng dụng tiếp tục dùng thành phần có lỗ hổng đã công bố hoặc phụ thuộc vào hành vi sắp bị loại bỏ.

Quy trình cập nhật cần biến thay đổi bên ngoài thành một quyết định kỹ thuật có thể truy vết: biết thành phần nào bị ảnh hưởng, dữ liệu nào đi qua thành phần đó, kiểm soát nào có thể thay đổi, test nào phải chạy và ai chấp thuận phát hành. Browser và framework phải được quản lý như một phần của bề mặt bảo mật, không chỉ là công cụ hiển thị giao diện.

Bài học này thuộc phạm vi quản trị và tuân thủ của module bảo vệ dữ liệu đầu vào/đầu ra. Trọng tâm là thiết lập vòng đời theo dõi, đánh giá, thử nghiệm, triển khai và rà soát sau cập nhật browser hoặc framework; duy trì các kiểm soát validation, canonicalization, sanitization và output encoding khi nền tảng thay đổi.

## Kết quả cần đạt

Sau bài học, người phát triển và người quản trị có thể:

- Xây dựng inventory browser, framework, runtime và thư viện ảnh hưởng tới input/output security.
- Theo dõi release note, security advisory, deprecation và thay đổi tiêu chuẩn.
- Phân loại thay đổi theo mức độ bảo mật, tương thích và ảnh hưởng nghiệp vụ.
- Đánh giá tác động tới HTML, JavaScript, CSS, URL, JSON, XML, DOM và HTTP.
- Xác định owner, phạm vi test và tiêu chí chấp thuận cho từng thay đổi.
- Kiểm thử trên browser engine và phiên bản được hỗ trợ.
- Triển khai canary/staged rollout và theo dõi telemetry.
- Rollback hoặc áp dụng mitigation có kiểm soát khi phát sinh lỗi.
- Quản lý ngoại lệ, phiên bản hết hỗ trợ và bằng chứng kiểm toán.
- Cập nhật tài liệu, threat model và regression suite sau mỗi thay đổi đáng kể.

## 1. Vì sao phải có quy trình cập nhật?

Browser và framework nằm trực tiếp trên đường đi của dữ liệu. Chúng quyết định cách chuỗi được parse, cách DOM được tạo, cách cookie được gửi, cách URL được hiểu và cách response được hiển thị. Thay đổi nhỏ ở một API có thể ảnh hưởng tới kiểm soát bảo mật ở nhiều tầng.

Ví dụ:

- Browser thay đổi hành vi cookie SameSite có thể ảnh hưởng authentication và CSRF.
- Browser bổ sung hoặc thay đổi hỗ trợ Trusted Types có thể làm một DOM sink cũ bắt đầu bị chặn.
- Framework thay đổi auto-escaping hoặc hydration có thể làm template render khác trước.
- Sanitizer nâng phiên bản có thể thay đổi allowlist mặc định hoặc cách xử lý SVG/MathML.
- URL parser hoặc router thay đổi có thể ảnh hưởng redirect và kiểm tra scheme/host.
- JSON/XML serializer nâng phiên bản có thể thay đổi cách biểu diễn số, ngày giờ hoặc field optional.
- Browser loại bỏ API cũ có thể làm fallback bảo mật không còn hoạt động như dự kiến.
- Framework thay đổi cách xử lý raw HTML có thể mở ra hoặc đóng một đường XSS.

Không phải mọi thay đổi đều tạo ra lỗ hổng. Quy trình giúp xác định phần nào cần kiểm tra, mức rủi ro và bằng chứng cần thiết trước khi triển khai.

### 1.1 Ba loại thay đổi cần theo dõi

| Loại thay đổi | Ví dụ | Hành động quản trị |
|---|---|---|
| Security update | CVE, advisory, sandbox escape, XSS fix | Đánh giá khẩn cấp, ưu tiên cập nhật/mitigation |
| Compatibility/behavior change | API deprecated, parser behavior, cookie policy | Đánh giá ảnh hưởng và chạy regression |
| Feature/platform change | API mới, CSP/Trusted Types support, engine capability | Thử nghiệm có chọn lọc, cập nhật standards và test |

Một bản phát hành có thể thuộc nhiều loại cùng lúc. Ví dụ một phiên bản framework vừa sửa lỗ hổng XSS vừa thay đổi SSR behavior. Khi đó cần cả kiểm thử bảo mật và kiểm thử tương thích.

## 2. Duy trì inventory thành phần

Không thể đánh giá tác động nếu không biết ứng dụng đang dùng browser, framework và thư viện nào. Inventory cần phản ánh artifact đang chạy và môi trường người dùng thực tế.

### 2.1 Inventory browser và runtime

Ghi nhận tối thiểu:

- Browser engine và các browser được sản phẩm hỗ trợ.
- Phiên bản tối thiểu và phiên bản được kiểm thử.
- Mobile browser và WebView nếu sản phẩm hỗ trợ.
- Runtime JavaScript phía server và client.
- Server-side rendering/hydration engine.
- Framework UI và router.
- Template engine.
- DOM sanitizer.
- URL/parser library.
- JSON/XML serializer.
- CSS processor hoặc sanitizer.
- CSP/Trusted Types integration.
- HTTP server, reverse proxy và CDN có thể sửa response header.

Không suy ra browser support chỉ từ analytics ngắn hạn. Hợp đồng sản phẩm và dữ liệu người dùng thực tế cần được xem xét cùng nhau.

### 2.2 Inventory theo chức năng bảo mật

Với mỗi thành phần, ghi nhận vai trò và sink/source liên quan:

| Thành phần | Chức năng bảo mật liên quan | Dữ liệu/đường đi cần kiểm tra |
|---|---|---|
| Browser engine | HTML parser, DOM, cookie, CSP, CORS | DOM sink, navigation, storage, response |
| UI framework | Template escaping, hydration, raw HTML | Component, SSR output, client render |
| Router | Path/query parsing, redirect | URL, route parameter |
| Sanitizer | HTML allowlist và URL filtering | Rich text, CMS content |
| JSON serializer | API và state serialization | Response DTO, embedded state |
| XML library | Partner/message output | XML node, namespace, bytes |
| CSS tooling | Style generation | User theme, CSS value |
| HTTP gateway/CDN | Header, cache, compression | CSP, CORS, Content-Type, Vary |

Inventory nên có owner, phiên bản đang dùng, nguồn phát hành, thời điểm hết hỗ trợ, mức độ quan trọng và liên kết tới test suite. SBOM hoặc dependency manifest hỗ trợ theo dõi package, nhưng không thay thế inventory browser thực tế.

### 2.3 Phân biệt phiên bản build và phiên bản đang chạy

Lockfile hoặc package manifest cho biết dependency được khai báo. Nó không chứng minh artifact production đã dùng đúng phiên bản đó. Cần liên kết:

- Source commit.
- Lockfile và dependency resolution.
- Build artifact.
- Container/image hoặc release package.
- Deployment environment.
- Runtime/browser telemetry.
- SBOM hoặc inventory được tạo từ artifact.

Với browser do người dùng tự cập nhật, tổ chức có thể không kiểm soát chính xác phiên bản từng máy. Khi đó phải định nghĩa support range, browser matrix và chính sách loại bỏ phiên bản quá cũ.

## 3. Theo dõi nguồn thay đổi đáng tin cậy

Thiết lập nguồn thông tin có owner và cadence. Không chỉ dựa vào bài đăng mạng xã hội hoặc changelog không chính thức.

Nguồn nên theo dõi:

- Release notes và security advisories chính thức của browser vendor.
- Release notes, migration guide và advisory của framework.
- Security bulletin của sanitizer, serializer, router và parser.
- Runtime release schedule và end-of-life notice.
- Tiêu chuẩn web và tài liệu API chính thức khi behavior thay đổi.
- Dependency scanning, SBOM scanner và vulnerability management.
- Incident, bug report và telemetry nội bộ.
- Báo cáo từ penetration test, bug bounty hoặc security review.

### 3.1 Cấu hình theo dõi

Với mỗi nguồn, ghi:

- URL hoặc kênh thông báo chính thức.
- Thành phần/nhóm chịu trách nhiệm.
- Tần suất rà soát.
- Cách tạo ticket hoặc security incident.
- Người nhận thông báo khẩn.
- Cách lưu bằng chứng và quyết định.
- Thời hạn phản hồi theo mức độ rủi ro do tổ chức quy định.

Không cần mỗi developer tự đọc mọi release note. Có thể giao một owner tổng hợp thay đổi và phân phối tới nhóm chịu trách nhiệm theo inventory.

### 3.2 Không chỉ theo dõi CVE

Nhiều thay đổi quan trọng không được gắn CVE. Ví dụ deprecation, thay đổi parser, cookie policy hoặc behavior của template engine có thể làm hỏng security assumption mà không phải lỗ hổng trực tiếp.

Theo dõi cả:

- API deprecated hoặc removed.
- Thay đổi default configuration.
- Thay đổi auto-escaping.
- Thay đổi URL parsing hoặc normalization.
- Thay đổi CSP directive support.
- Thay đổi Trusted Types behavior.
- Thay đổi cookie/third-party storage.
- Thay đổi CORS/preflight behavior.
- Thay đổi serializer compatibility.
- Thay đổi sandbox, iframe hoặc permission model.

## 4. Tiếp nhận và phân loại thay đổi

Mỗi thay đổi cần một record có thể truy vết. Record có thể là ticket, change request hoặc security advisory case theo quy trình của tổ chức.

Thông tin tối thiểu:

- Thành phần và phiên bản hiện tại.
- Phiên bản hoặc thay đổi được đề xuất.
- Nguồn thông báo và ngày phát hành.
- Loại thay đổi: security, compatibility hoặc feature.
- CVE/advisory nếu có.
- Môi trường và sản phẩm bị ảnh hưởng.
- Owner đánh giá.
- Deadline hoặc target xử lý theo policy.
- Test cần chạy.
- Kết quả, quyết định và approver.

### 4.1 Phân loại mức độ ưu tiên

Một cách phân loại thực dụng:

| Mức | Tín hiệu | Hành động |
|---|---|---|
| Khẩn cấp | Lỗ hổng đang bị khai thác, ảnh hưởng trực tiếp tới hệ thống hoặc dữ liệu | Kích hoạt quy trình emergency change, mitigation ngay và cập nhật sớm |
| Cao | Advisory nghiêm trọng, component nằm trên đường dữ liệu nhạy cảm | Ưu tiên sprint/release gần nhất, test security-focused |
| Trung bình | Behavior/deprecation ảnh hưởng một số flow | Lập kế hoạch nâng cấp và regression |
| Thấp | Feature không ảnh hưởng security contract | Đưa vào maintenance backlog hoặc lịch nâng cấp |

Mức độ cụ thể cần theo chính sách risk management của tổ chức. Không chỉ dựa vào CVSS: exposure, exploitability, dữ liệu, quyền cần có và khả năng giảm thiểu đều quan trọng.

### 4.2 Security update và compatibility không loại trừ nhau

Một bản vá bảo mật có thể tạo breaking change. Không trì hoãn vô thời hạn chỉ vì test chưa hoàn chỉnh, nhưng cũng không triển khai mù quáng. Chọn cách xử lý theo rủi ro:

- Nâng cấp ngay nếu có thể xác minh.
- Áp dụng mitigation tạm thời nếu cần thời gian kiểm thử.
- Tắt feature dễ bị khai thác nếu có thể làm an toàn.
- Giới hạn exposure hoặc route.
- Ghi rõ thời hạn mitigation và owner.
- Không giữ phiên bản có lỗ hổng vô thời hạn mà không có risk acceptance.

## 5. Đánh giá tác động tới input/output security

Sau khi nhận thay đổi, map nó tới các data flow và security control đang dùng. Không chỉ đọc release note; cần xác định code nào gọi API hoặc dựa vào behavior bị thay đổi.

### 5.1 HTML và template engine

Kiểm tra:

- Auto-escaping mặc định có thay đổi không?
- Raw/safe HTML helper có thay semantics không?
- Sanitizer integration có thay đổi không?
- SSR và client hydration có tạo markup khác nhau không?
- Parser có xử lý malformed HTML khác trước không?
- SVG, MathML, namespace hoặc URL attribute có thay đổi không?
- Component mới có dùng innerHTML hoặc equivalent sink không?

Regression cần có fixture chứa text, attribute, rich HTML, malformed markup và payload từng gây lỗi.

### 5.2 JavaScript và DOM

Kiểm tra:

- DOM sink/API có bị deprecated hoặc thay behavior không?
- Trusted Types support và enforcement có thay đổi không?
- Framework có thay cách tạo script hoặc event handler không?
- Hydration có thực thi code hoặc cập nhật DOM khác trước không?
- Dynamic import và script loading có đổi semantics không?
- URL/query/postMessage data có đi vào sink mới không?
- Browser có thay behavior về inline script hoặc CSP không?

Test source-to-sink và browser execution, không chỉ static string scan.

### 5.3 CSS và URL

Kiểm tra:

- CSS parser và style sanitizer có thay đổi không?
- URL trong CSS có được xử lý khác không?
- URL API, percent-decoding và hostname normalization có đổi behavior không?
- Router có thay path normalization hoặc redirect handling không?
- Browser có thay scheme handling hoặc navigation policy không?
- CSS injection có thể dẫn tới request hoặc disclosure nào không?

Test scheme, host, port, encoded separator, malformed URL, redirect và CSS value boundary.

### 5.4 JSON, XML và message

Kiểm tra:

- Serializer có đổi cách xử lý undefined, null, số lớn, decimal hoặc date không?
- Unknown field và enum có được xử lý khác không?
- XML namespace, escaping hoặc encoding bytes có thay đổi không?
- Parser có thay behavior với duplicate key hoặc malformed input không?
- Consumer và producer có tương thích schema không?
- Ký/MAC có bị ảnh hưởng bởi thay đổi bytes hoặc canonicalization không?

Chạy round-trip và cross-version tests, không chỉ unit test producer.

### 5.5 HTTP, CORS, CSP và cookie

Kiểm tra:

- Header CSP có bị middleware/proxy thay đổi không?
- Nonce/hash có còn khớp response sau SSR/minification/CDN không?
- Browser có thay SameSite hoặc third-party cookie behavior không?
- CORS preflight, credentialed request và cache variation có thay đổi không?
- Content-Type và nosniff behavior có phù hợp không?
- Redirect và response error có giữ security headers không?

Test browser thật trên từng engine được hỗ trợ và kiểm tra response từ ingress public của môi trường triển khai.

## 6. Đánh giá dependency gián tiếp

Framework có thể phụ thuộc vào sanitizer, parser, router hoặc serializer khác. Nâng framework có thể đồng thời nâng transitive dependency hoặc đổi phiên bản mà ứng dụng không gọi trực tiếp.

Checklist:

- Xem dependency tree trước và sau.
- Kiểm tra lockfile diff.
- Xác định package bị thêm, bỏ hoặc thay major version.
- Đọc advisory của direct và transitive dependencies.
- Kiểm tra package bị archived hoặc không còn maintainer.
- Kiểm tra license và nguồn cung ứng theo policy.
- Tạo SBOM từ artifact mới.
- Kiểm tra dependency có native addon hoặc browser polyfill không.
- Xác minh package được tải từ registry và nguồn đã phê duyệt.

Không chỉ nhìn package version trực tiếp trong package.json. Một dependency gián tiếp có thể nằm ngay trong đường xử lý HTML, URL hoặc XML.

## 7. Xác định test matrix và tiêu chí chấp thuận

Test matrix cần được xác định theo thay đổi và support policy. Không nhất thiết mọi browser chạy toàn bộ suite, nhưng phải có đại diện cho từng engine và các môi trường có khác biệt quan trọng.

Ví dụ ma trận:

| Nền tảng | Vai trò test |
|---|---|
| Chromium desktop bản stable được hỗ trợ | Regression chính và CSP/Trusted Types |
| Firefox bản stable được hỗ trợ | Parser, DOM, CORS và CSP compatibility |
| Safari/WebKit được hỗ trợ | Cookie, storage, rendering và URL behavior |
| Mobile browser | Viewport, cookie và navigation |
| WebView trong sản phẩm | Runtime/API compatibility |
| Server-side runtime | SSR, serializer, template và dependency behavior |

### 7.1 Test theo mức thay đổi

- Security patch: test flow bị ảnh hưởng, regression security và smoke test toàn hệ thống.
- Major framework upgrade: chạy full regression, browser matrix và migration tests.
- Minor/patch upgrade: chạy suite theo impact analysis và các test nền tảng.
- Browser release: chạy compatibility suite trên browser version mới, theo dõi telemetry/canary.
- Sanitizer/serializer update: chạy corpus, boundary, round-trip và regression test chuyên biệt.
- CSP/CORS config change: chạy browser test từ allowed/untrusted origin và response header smoke test.

### 7.2 Tiêu chí pass

Một change không được coi là đạt chỉ vì build và unit test pass. Tối thiểu cần:

- Không có lỗ hổng mới hoặc regression đã biết.
- Các security invariant được giữ.
- Input validation và canonicalization nhất quán.
- Output encoding/sanitization đúng context.
- Response DTO không lộ field nội bộ.
- CSP/CORS/cookie behavior đúng policy.
- API và message contract tương thích.
- Không tăng lỗi runtime hoặc crash ngoài ngưỡng chấp nhận.
- Telemetry không cho thấy browser-specific failure nghiêm trọng.
- Rollback hoặc mitigation plan sẵn sàng.

## 8. Duy trì regression corpus

Giữ một tập test cố định cho những lỗi input/output đã phát hiện trước đây. Corpus nên gồm dữ liệu giả và sentinel, không chứa secret hoặc dữ liệu production.

Có thể chia theo context:

- HTML text và attribute.
- Rich HTML và sanitizer.
- JavaScript/DOM sink.
- CSS value.
- URL/path/canonicalization.
- JSON/XML parser và serializer.
- CORS/CSP/cookie.
- File upload và Content-Disposition.
- Logs, errors và response headers.
- Browser-specific behavior.

Mỗi bug đã sửa cần có test tái hiện trước khi fix và pass sau fix. Khi browser/framework thay đổi, chạy lại corpus để phát hiện regression.

### 8.1 Test behavior, không chỉ implementation detail

Ưu tiên assertion về invariant:

- Input hiển thị như text, không tạo node ngoài ý muốn.
- URL ngoài allowlist không được điều hướng.
- Script không được thực thi.
- Origin không tin cậy không đọc được response theo CORS policy.
- Field nhạy cảm không xuất hiện.
- Invalid input không tạo side effect.
- XML/JSON bytes phù hợp contract.
- Log không chứa token hoặc path nhạy cảm.

Không viết test chỉ khẳng định một hàm nội bộ được gọi; framework update có thể đổi implementation nhưng invariant bảo mật phải giữ.

## 9. Quy trình cập nhật theo từng giai đoạn

### Giai đoạn 1: Intake và triage

- Nhận release note/advisory.
- Tạo change record.
- Xác định component/version/environment.
- Phân loại security và compatibility.
- Chỉ định owner và target xử lý.
- Xác định có cần emergency process không.

### Giai đoạn 2: Impact assessment

- Tra inventory và dependency tree.
- Tìm callsite/API liên quan.
- Map tới data flow và sink.
- Đánh giá dữ liệu, quyền và exposure.
- Xác định migration/deprecation.
- Ghi risk và mitigation.

### Giai đoạn 3: Thử nghiệm trong môi trường kiểm soát

- Nâng phiên bản trong branch riêng.
- Cập nhật lockfile và build artifact.
- Chạy static analysis và dependency scan.
- Chạy unit/integration/browser matrix.
- So sánh headers, DOM, network và serializer output.
- Ghi lại failure và quyết định.

### Giai đoạn 4: Review và chấp thuận

- Developer owner xác nhận thay đổi code.
- Security reviewer đánh giá control bị ảnh hưởng.
- QA xác nhận regression và compatibility.
- Operations xác nhận deployment/monitoring/rollback.
- Risk owner chấp thuận ngoại lệ nếu có.

Vai trò có thể gộp ở nhóm nhỏ, nhưng trách nhiệm và quyết định phải được ghi lại. Người sửa không nên tự bỏ qua lỗi security test mà không có review phù hợp.

### Giai đoạn 5: Staged rollout

- Deploy vào môi trường test/staging.
- Chạy smoke test từ URL public qua ingress/CDN.
- Canary theo nhóm nhỏ hoặc tỷ lệ traffic.
- Theo dõi error rate, CSP reports, browser console telemetry và business metrics.
- Mở rộng rollout khi tiêu chí đạt.
- Dừng hoặc rollback khi có tín hiệu vượt ngưỡng.

### Giai đoạn 6: Post-release verification

- Xác nhận runtime version/artifact thực tế.
- Kiểm tra response headers và security config.
- Kiểm tra browser matrix ở production-like path.
- Theo dõi lỗi theo browser/framework version.
- Đóng change record với evidence.
- Cập nhật inventory, SBOM và support matrix.
- Tạo follow-up nếu còn deprecation hoặc migration debt.

## 10. Quy trình emergency security update

Khi có advisory nghiêm trọng hoặc dấu hiệu khai thác, quy trình cần ưu tiên giảm exposure nhanh nhưng vẫn giữ bằng chứng và kiểm soát.

Các bước:

1. Xác định thành phần và phiên bản bị ảnh hưởng trong artifact đang chạy.
2. Xác định endpoint, data flow và quyền có thể bị tác động.
3. Đánh giá exploitability và mức độ exposure.
4. Kiểm tra bản vá chính thức và migration notes.
5. Nếu chưa thể nâng cấp ngay, chọn mitigation tạm thời có thể kiểm chứng.
6. Chạy test tối thiểu bắt buộc cho flow liên quan và smoke test.
7. Deploy theo emergency approval path.
8. Xác minh phiên bản thực tế đã được triển khai.
9. Theo dõi lỗi và security telemetry.
10. Hoàn thiện regression test và review sau sự cố.

Không dùng việc ẩn version hoặc chặn một header như mitigation duy nhất nếu lỗ hổng nằm trong parser hoặc runtime. Mitigation phải cắt được đường khai thác theo threat model.

### 10.1 Khi chưa có bản vá

Nếu vendor chưa phát hành fix:

- Xác định feature/route có thể tắt.
- Giới hạn input hoặc nguồn dữ liệu có thể khai thác.
- Giảm exposure qua network/auth policy.
- Thêm monitoring và detection phù hợp.
- Ghi rõ risk owner và thời hạn xem xét.
- Theo dõi advisory chính thức.
- Chuẩn bị triển khai bản vá khi có.

Không tự sửa thư viện bên thứ ba trong production mà không có ownership, test và kế hoạch duy trì. Nếu phải fork/patch tạm thời, ghi lại source, diff, owner, expiry và cách quay về bản upstream.

## 11. Staged rollout và rollback

Browser/framework update có thể làm thay đổi rendering hoặc API behavior theo một nhóm người dùng trước nhóm khác. Canary giúp phát hiện lỗi trước khi rollout toàn bộ.

Theo dõi:

- HTTP 4xx/5xx và latency.
- Client-side exception theo browser/engine.
- CSP violation và Trusted Types violation.
- CORS failure và preflight error.
- Authentication/session failure.
- Rendering/hydration mismatch.
- File upload/download failure.
- JSON/XML parse/serialization error.
- Message retry/dead-letter.
- Support ticket và accessibility issue.

### 11.1 Tiêu chí rollback

Định nghĩa trước ngưỡng dừng rollout, ví dụ:

- Lỗi bảo mật hoặc bypass policy mới xuất hiện.
- Một flow quan trọng không hoạt động trên browser được hỗ trợ.
- Tỷ lệ lỗi vượt ngưỡng vận hành đã thống nhất.
- Response bắt đầu lộ field/path/token.
- CSP/CORS bị nới ngoài policy do workaround.
- Consumer không đọc được message contract.
- Browser-specific crash hoặc hydration failure nghiêm trọng.

Rollback cần an toàn với database/schema/message đã phát ra. Không thể luôn quay lại phiên bản cũ nếu migration hoặc event đã thay đổi. Kiểm tra backward compatibility và data migration trước khi release.

### 11.2 Không rollback mù quáng về phiên bản có lỗ hổng

Nếu update là security fix, rollback có thể khôi phục lỗ hổng. Cần chọn phương án:

- Rollback code nhưng giữ dependency đã vá nếu tương thích.
- Tắt feature gây lỗi.
- Áp dụng mitigation.
- Dùng bản hotfix đã sửa compatibility.
- Chấp nhận risk có thời hạn qua quy trình chính thức nếu không có lựa chọn.

Quyết định rollback phải ghi rõ ảnh hưởng bảo mật và thời hạn khắc phục.

## 12. Quản lý browser support và phiên bản hết hỗ trợ

Ứng dụng cần công bố browser support policy. Nếu không có chính sách, team không thể xác định khi nào một browser cũ được phép ngừng hỗ trợ hoặc khi nào cần fallback.

Policy nên xác định:

- Browser/engine được hỗ trợ.
- Phiên bản tối thiểu.
- Thời gian hỗ trợ sau khi vendor ngừng cập nhật.
- Cách xử lý WebView và browser enterprise managed.
- Thông báo tới khách hàng trước khi loại bỏ hỗ trợ.
- Fallback an toàn cho API chưa được hỗ trợ.
- Tiêu chí từ chối phiên bản quá cũ nếu có thể xác định.

Không dùng user-agent sniffing làm cơ chế bảo mật duy nhất. Feature detection phù hợp hơn cho API capability, nhưng vẫn cần test thực tế trên phiên bản mục tiêu.

### 12.1 Fallback không được làm yếu bảo mật

Nếu browser cũ không hỗ trợ Trusted Types, fallback vẫn phải dùng sanitizer và DOM API an toàn. Nếu không hỗ trợ một CSP directive, không tự động cho phép unsafe-inline hoặc nới policy trên toàn ứng dụng.

Nếu không thể duy trì bảo vệ tương đương, cần đánh giá ngừng hỗ trợ browser đó thay vì âm thầm giảm mức bảo mật.

## 13. Quản lý deprecation và migration

Khi browser/framework đánh dấu API deprecated, cần có kế hoạch loại bỏ trước khi API biến mất.

Record migration nên có:

- API hoặc behavior deprecated.
- Callsite và component bị ảnh hưởng.
- API thay thế.
- Security impact.
- Test cần bổ sung.
- Owner.
- Target release.
- Tiến độ.
- Tiêu chí hoàn tất.

Ưu tiên thay các API có sink nguy hiểm như raw HTML, dynamic code, legacy URL parser hoặc serializer không an toàn. Không đợi đến khi build production fail mới xử lý.

### 13.1 Theo dõi warning có kiểm soát

CI có thể thu thập deprecation warning, nhưng cần phân loại để tránh noise. Warning mới ở dependency security-sensitive cần được triage. Không tắt toàn bộ warning chỉ để log sạch.

Khi warning không thể sửa ngay, tạo exception có owner và expiry; ghi rõ vì sao API vẫn cần và biện pháp giảm thiểu.

## 14. Quản lý ngoại lệ và risk acceptance

Không phải thay đổi nào cũng có thể hoàn tất ngay. Ngoại lệ phải minh bạch, có phạm vi và thời hạn.

Một exception record cần có:

- Thành phần và phiên bản.
- Lý do chưa cập nhật hoặc chưa migrate.
- Data flow và control bị ảnh hưởng.
- Threat/risk assessment.
- Mitigation hiện có.
- Test hoặc monitoring bổ sung.
- Người chịu trách nhiệm.
- Người phê duyệt theo policy.
- Ngày hết hạn và điều kiện đóng.

Không chấp nhận ngoại lệ vô thời hạn. Không dùng một approval chung cho nhiều ứng dụng hoặc môi trường nếu exposure khác nhau. Khi hết hạn, phải review lại hoặc đóng exception.

## 15. Bằng chứng và audit trail

Để chứng minh quy trình hoạt động, lưu bằng chứng gắn với change record:

- Release note/advisory đã đánh giá.
- Inventory và version trước/sau.
- Dependency diff và SBOM.
- Impact assessment và threat model update.
- Test plan và kết quả.
- Browser matrix và phiên bản browser.
- CSP/CORS headers từ môi trường triển khai.
- Screenshot/DOM/network evidence dùng dữ liệu giả.
- Security review và approval.
- Canary metrics và rollback decision.
- Production version verification.
- Exception và risk acceptance nếu có.

Bằng chứng không nên chứa token, cookie, dữ liệu cá nhân hoặc payload production. Dùng sentinel data và redaction.

### 15.1 Traceability

Mỗi thay đổi nên liên kết:

- Change/ticket ID.
- Commit và pull request.
- Build artifact.
- Deployment.
- Test run.
- Security advisory.
- Approver.
- Incident nếu có.

Traceability giúp điều tra khi một browser release hoặc framework update tạo regression vài tuần sau.

## 16. Trách nhiệm và phối hợp

Một quy trình hiệu quả cần phân định trách nhiệm:

| Vai trò | Trách nhiệm chính |
|---|---|
| Product/service owner | Quyết định support policy và ưu tiên nghiệp vụ |
| Frontend/platform engineer | Inventory, migration và compatibility |
| Security engineer | Impact assessment, security test và risk review |
| QA/test engineer | Browser matrix, regression và evidence |
| Operations/SRE | Rollout, monitoring và rollback |
| Dependency owner | Theo dõi advisory, version và SBOM |
| Risk approver | Chấp thuận exception theo policy |

Nhóm nhỏ có thể kiêm nhiệm vai trò, nhưng mỗi quyết định cần có người chịu trách nhiệm rõ ràng. Không để change ticket đóng chỉ vì package manager đã cài xong phiên bản mới.

## 17. Ví dụ change record

~~~yaml
changeId: SEC-CHANGE-2026-014
component: ui-framework
fromVersion: "current-supported"
toVersion: "next-approved"
changeType:
  - security
  - compatibility
affectedFlows:
  - rich-text-rendering
  - server-side-rendering
  - client-hydration
securityControls:
  - html-sanitizer
  - trusted-types
  - content-security-policy
tests:
  - sanitizer-regression
  - dom-xss-browser-suite
  - ssr-hydration-suite
  - browser-engine-matrix
rollout:
  stages:
    - staging
    - canary
    - production
rollbackOwner: platform-oncall
status: pending-review
~~~

Đây là ví dụ cấu trúc, không phải metadata thực của một hệ thống. Version, test suite và owner phải lấy từ inventory và quy trình nội bộ. Không để placeholder hoặc giá trị giả trong change record production.

## 18. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Nhận release note hoặc advisory"] --> B["Tạo change record và phân loại"]
    B --> C["Tra inventory và dependency tree"]
    C --> D["Đánh giá data flow, sink và security control"]
    D --> E["Xác định migration, test matrix và owner"]
    E --> F["Nâng cấp trong môi trường kiểm soát"]
    F --> G["Security, compatibility và browser regression"]
    G --> H{"Đạt tiêu chí?"}
    H -- "Không" --> I["Sửa, mitigation hoặc giữ release"]
    I --> F
    H -- "Có" --> J["Review và phê duyệt"]
    J --> K["Canary và staged rollout"]
    K --> L{"Telemetry ổn định?"}
    L -- "Không" --> M["Dừng rollout, rollback/mitigation"]
    M --> N["Điều tra và tạo regression"]
    L -- "Có" --> O["Xác minh production và cập nhật inventory"]
    O --> P["Lưu evidence và đóng change record"]
~~~

Nếu thay đổi là emergency security update, có thể rút ngắn một số bước theo quy trình khẩn cấp nhưng không bỏ qua đánh giá rủi ro, xác minh phiên bản thực tế và lưu bằng chứng.

## 19. Các lỗi quản trị thường gặp

- **Chỉ nâng package khi có feature mới:** bỏ lỡ security advisory và deprecation.
- **Chỉ đọc changelog:** không map thay đổi vào data flow và sink thực tế.
- **Không có inventory browser/framework:** không biết môi trường nào bị ảnh hưởng.
- **Chỉ kiểm tra build pass:** bỏ sót browser rendering và security behavior.
- **Test trên một browser:** bỏ sót engine hoặc WebView khác.
- **Dùng browser version mới nhất làm support policy:** không xét người dùng và môi trường enterprise.
- **Nâng sanitizer mà không chạy corpus:** có thể thay đổi allowlist hoặc regression.
- **Nới CSP để sửa compatibility:** vô tình giảm defense-in-depth.
- **Tạo default policy pass-through khi framework đổi:** hợp thức hóa dữ liệu không tin cậy.
- **Bỏ qua transitive dependency:** lỗ hổng có thể nằm trong parser hoặc sanitizer gián tiếp.
- **Rollback về bản có lỗ hổng:** phục hồi exposure đã được vá.
- **Không có owner cho deprecation:** API cũ tồn tại đến khi bị loại bỏ.
- **Exception không có expiry:** nợ bảo mật trở thành trạng thái vĩnh viễn.
- **Không xác minh artifact production:** source và runtime có thể khác phiên bản.
- **Không lưu evidence:** không thể chứng minh thay đổi đã được đánh giá.

## 20. Checklist trước khi đóng một change

### Intake và inventory

- [ ] Nguồn release note/advisory chính thức đã được lưu.
- [ ] Component, phiên bản cũ/mới và môi trường được xác định.
- [ ] Inventory browser/framework/runtime/dependency được cập nhật.
- [ ] Direct và transitive dependency diff đã được review.
- [ ] Security advisory/CVE và end-of-life đã được đánh giá.
- [ ] Owner và target xử lý được chỉ định.

### Impact assessment

- [ ] HTML/template auto-escaping và raw HTML được kiểm tra.
- [ ] JavaScript/DOM sink và Trusted Types được kiểm tra.
- [ ] CSS parser/value và URL handling được kiểm tra.
- [ ] JSON/XML serializer và schema compatibility được kiểm tra.
- [ ] CORS, CSP, cookie, redirect và cache được kiểm tra.
- [ ] File, log, error response và message output được xem xét.
- [ ] Threat model và data flow được cập nhật nếu cần.

### Test và rollout

- [ ] Security regression suite pass.
- [ ] Browser matrix phù hợp với support policy đã chạy.
- [ ] Framework migration/deprecation tests pass.
- [ ] Browser rendering, network và console được quan sát.
- [ ] CSP/CORS headers được kiểm tra qua ingress/CDN.
- [ ] Canary metrics và rollback threshold được định nghĩa.
- [ ] Artifact và runtime version được xác minh.
- [ ] Không có security regression chưa được xử lý.

### Governance và evidence

- [ ] Security/QA/Operations review đã hoàn tất theo mức thay đổi.
- [ ] Exception có owner, mitigation và expiry.
- [ ] SBOM/inventory được cập nhật.
- [ ] Test result và approval liên kết với change record.
- [ ] Production verification đã hoàn tất.
- [ ] Follow-up và deprecation debt có owner.
- [ ] Evidence không chứa secret hoặc dữ liệu cá nhân.

## Kết luận

Quy trình cập nhật khi browser hoặc framework thay đổi cần kết nối việc theo dõi release/advisory với inventory, impact assessment, test, rollout và audit. Mỗi thay đổi phải được map tới data flow và security control cụ thể: HTML, JavaScript, CSS, URL, JSON, XML, DOM, CORS, CSP, cookie và serializer. Không coi build pass là đủ; cần regression trên browser được hỗ trợ, kiểm tra artifact và headers thực tế, canary cùng rollback có kiểm soát. Security update phải được ưu tiên theo exposure và mức độ rủi ro; ngoại lệ phải có owner, mitigation và expiry. Sau phát hành, cập nhật inventory, regression corpus và evidence để lần thay đổi tiếp theo có thể được đánh giá chính xác.
