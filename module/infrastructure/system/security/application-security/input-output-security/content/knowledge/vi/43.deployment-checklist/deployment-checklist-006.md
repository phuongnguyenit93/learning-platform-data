# Checklist test fuzzing, XSS và regression

Kiểm soát input và output chỉ có hiệu lực khi được kiểm thử trên đường đi thực tế của dữ liệu. Một validator có thể chấp nhận đúng schema nhưng lớp model binding vẫn ép kiểu khác; backend có thể serialize JSON an toàn nhưng frontend lại chèn thông báo lỗi vào HTML; tên file đã được kiểm tra phần mở rộng nhưng đường dẫn lưu trữ vẫn bị điều khiển; hoặc log đã che token ở API nhưng APM vẫn thu toàn bộ request body.

Bài này cung cấp checklist triển khai để kết hợp fuzzing, kiểm thử XSS và regression trong quy trình phát hành. Phạm vi bao gồm dữ liệu từ HTTP request, message, file upload, header và metadata; cùng các đầu ra HTML, JavaScript, URL, JSON, log, API response và shell/process. Mục tiêu là chứng minh dữ liệu không tin cậy được xác thực, chuẩn hóa và xử lý đúng ngữ cảnh ở mọi ranh giới.

Fuzzing giúp tìm tổ hợp input mà test viết tay chưa dự đoán được. Kiểm thử XSS xác minh dữ liệu không thể biến thành markup hoặc script ngoài ý muốn trong các ngữ cảnh trình duyệt. Regression test giữ lại những trường hợp đã từng gây lỗi để bảo đảm thay đổi code, dependency, template, schema hoặc cấu hình không làm lỗ hổng quay lại.

## 1. Xác định phạm vi trước khi kiểm thử

Bắt đầu bằng inventory các điểm nhận và điểm xuất dữ liệu của ứng dụng. Không chỉ liệt kê endpoint chính; hãy ghi cả đường đi phụ như webhook, consumer, trang quản trị, dashboard log, email template, file preview và tác vụ nền.

| Ranh giới | Nguồn dữ liệu | Điểm cần kiểm tra |
|---|---|---|
| HTTP request | Path, query, header, cookie, JSON, form | Parser, validation, canonicalization, giới hạn kích thước |
| Message consumer | Payload, producer header, metadata | Schema, type, duplicate field, nguồn gốc metadata |
| File upload | Tên file, MIME, nội dung, archive metadata | Tên lưu trữ, định dạng thực, parser, scanner, giới hạn tài nguyên |
| Database read/write | Giá trị người dùng, dữ liệu legacy | Parameter binding, encoding khi hiển thị, migration |
| HTML template | Tên, mô tả, nội dung do người dùng tạo | HTML text, attribute, URL attribute, rich text |
| JavaScript/DOM | API response, state, message, error | DOM sink, script context, JSON serialization |
| URL/navigation | Redirect, link, callback, image source | Parse URL, scheme/host allowlist, component encoding |
| Log/APM | Input, exception, header, trace context | Redaction, structured logging, log injection |
| Process/shell | Tên file, tham số, metadata | API truyền đối số, không ghép lệnh, quyền chạy |
| API response | Validation error, exception, dữ liệu nghiệp vụ | Schema công khai, không phản chiếu input, không lộ diagnostic |

Với mỗi luồng, xác định chủ sở hữu, loại dữ liệu, schema, nơi canonicalize, nơi validate, nơi serialize và nơi render cuối cùng. Ghi rõ trust boundary: dữ liệu đến từ client, producer, trình duyệt, dịch vụ bên thứ ba hay kho dữ liệu cũ đều cần được đánh giá nguồn gốc.

Đừng coi việc một giá trị đã được kiểm tra ở một service là bằng chứng mọi service phía sau có thể tin nó. Nếu dữ liệu được chuyển qua queue, cache, database hoặc API nội bộ, consumer vẫn cần xác minh hợp đồng và nguồn tin cậy của nó.

## 2. Quy tắc chung cho test input và output

Trước khi tạo test case, thống nhất bốn thao tác:

| Kỹ thuật | Điều cần xác minh |
|---|---|
| Input validation | Kiểu, định dạng, miền giá trị, độ dài, số lượng và quy tắc nghiệp vụ được kiểm tra theo schema |
| Canonicalization | Các biểu diễn tương đương được chuẩn hóa theo protocol trước khi so sánh; không giải mã hoặc normalize nhiều lần |
| Sanitization | Chỉ biến đổi dữ liệu cho một mục đích được xác định, ví dụ rich text theo allowlist |
| Output encoding | Dữ liệu được encode tại điểm xuất theo ngữ cảnh HTML, attribute, JavaScript, URL, JSON hoặc log |

Một test tốt phải xác minh cả kết quả và side effect. Nếu request bị từ chối, không được ghi dữ liệu một phần, phát message sai hoặc cập nhật trạng thái nhạy cảm. Nếu request được chấp nhận, giá trị được xử lý phải đúng với hợp đồng, không thay đổi ý nghĩa do ép kiểu hoặc chuẩn hóa không nhất quán.

Không dùng một regex chung để chứng minh chuỗi an toàn trong mọi ngữ cảnh. HTML encoding không bảo vệ URL scheme; JSON serialization không làm chuỗi an toàn khi frontend đưa nó vào innerHTML; URL encoding không bảo vệ SQL; và sanitization rich text không thay thế encode ở attribute hoặc JavaScript.

## 3. Checklist fuzzing cho parser và validation

Fuzzing nên bắt đầu ở parser và validator vì đây là nơi dữ liệu thô được chuyển thành cấu trúc ứng dụng sử dụng. Có thể dùng property-based testing để sinh dữ liệu có cấu trúc theo schema, và coverage-guided fuzzing cho parser hoặc thư viện xử lý file.

### Nhóm input cần sinh

- Kiểu dữ liệu: string, number, integer, float, boolean, null, object, array, enum và subtype.
- Biên độ dài: rỗng, một ký tự, đúng giới hạn, vượt giới hạn một đơn vị và chuỗi rất dài.
- Cấu trúc: object lồng sâu, array lớn, nhiều trường, trường lặp và key trùng.
- Encoding: UTF-8 hợp lệ/không hợp lệ, BOM, Unicode normalization, ký tự kết hợp, ký tự vô hình và ký tự tương tự.
- Ký tự điều khiển: CR, LF, tab, NUL và các control character được protocol cho phép hoặc cấm.
- Số: âm, zero, số thập phân, số rất lớn, exponent, overflow và giá trị mất chính xác khi chuyển giữa runtime.
- URL: scheme lạ, userinfo, port, host Unicode, percent-encoding, fragment, query và chuỗi escape lặp.
- Header: tên dài, giá trị dài, casing khác nhau, header trùng và giá trị nhiều dòng nếu parser có thể nhận.
- File: phần mở rộng giả, MIME không khớp, magic bytes khác khai báo, archive lồng, tên file traversal và file bị cắt cụt.
- Message: schema version không hỗ trợ, metadata không biết, duplicate key và producer claim mâu thuẫn.

### Các property cần giữ

1. Input sai schema bị từ chối theo hợp đồng; không phát sinh exception chưa xử lý.
2. Input hợp lệ sau parse giữ nguyên ý nghĩa và kiểu đã định nghĩa.
3. Unknown field được reject, ignore hoặc preserve đúng chính sách của endpoint.
4. Trường do server quản lý như role, tenant, owner, balance hoặc status không thể bị thay đổi bằng input bổ sung.
5. Parser có giới hạn độ sâu, kích thước, số phần tử và thời gian xử lý.
6. Canonicalization chỉ diễn ra theo quy tắc xác định và không tạo hai cách diễn giải giữa gateway với backend.
7. Request bị từ chối không tạo side effect một phần.
8. Error response và log không phản chiếu marker hoặc bí mật được gieo vào input.

Fuzzing phải có timeout, giới hạn bộ nhớ, giới hạn số lần sinh và seed có thể tái lập. Chạy trong test environment hoặc môi trường cô lập. Không đưa payload fuzz trực tiếp vào production endpoint, hệ thống thật hoặc dịch vụ của bên thứ ba khi chưa có phê duyệt và phạm vi kiểm thử rõ ràng.

## 4. Checklist XSS theo từng ngữ cảnh

XSS xảy ra khi dữ liệu bị diễn giải thành markup hoặc mã thực thi trong trình duyệt. Test cần xác định nơi dữ liệu đi vào DOM, cách template serialize nó và loại sink cuối cùng.

### HTML text

Kiểm tra tên, mô tả, comment, thông báo lỗi và nội dung tìm kiếm được render như text. Dùng chuỗi thử nghiệm có dấu ngoặc nhọn, dấu nháy và một thẻ vô hại có marker để xác nhận nó hiển thị dưới dạng ký tự, không tạo element.

- Template phải bật auto-escaping cho HTML text.
- Không ghép input vào raw HTML.
- Không dùng cơ chế đánh dấu nội dung là safe/trusted nếu dữ liệu chưa qua sanitizer chuyên dụng.
- Kiểm tra cả trang danh sách, chi tiết, kết quả tìm kiếm và trang quản trị.

### HTML attribute

Test các thuộc tính như title, value, alt và data-*; đặc biệt là attribute có thể nhận URL hoặc tên sự kiện.

- Dữ liệu phải được quote attribute và encode theo đúng ngữ cảnh.
- Không ghép dữ liệu vào tên attribute hoặc event handler.
- Không cho input tạo thuộc tính như onerror, onclick hoặc style ngoài hợp đồng.
- Kiểm tra trường hợp dấu nháy đơn, dấu nháy kép, dấu backtick và ký tự whitespace.

### URL trong HTML

Các thuộc tính href, src, action, formaction và poster cần được kiểm tra cả cú pháp lẫn đích.

- Parse URL bằng thư viện chuẩn.
- Chỉ cho phép scheme cần thiết như https và, nếu có lý do, http.
- Allowlist host hoặc origin khi chức năng chỉ cần đích cố định.
- Từ chối scheme thực thi như javascript và các dạng URL không được nghiệp vụ hỗ trợ.
- Encode component URL ở đúng vị trí; không coi percent-encoding là kiểm tra an toàn đích.
- Kiểm thử redirect, link, avatar, image proxy và callback URL.

### JavaScript và DOM

Tránh nhúng input trực tiếp vào script hoặc event handler. Test tìm các sink như innerHTML, outerHTML, insertAdjacentHTML, document.write, eval, Function và setTimeout/setInterval dạng chuỗi.

- Ưu tiên textContent, createTextNode và API DOM có kiểu.
- Khi truyền dữ liệu vào script, dùng serializer an toàn và một cơ chế nhúng dữ liệu đã được framework hỗ trợ.
- Không tạo JavaScript bằng nối chuỗi từ input.
- Không đặt dữ liệu không tin cậy vào tên hàm, biểu thức, selector hoặc mã event.
- Kiểm tra cả dữ liệu lấy từ API và dữ liệu lưu trước đó rồi render sau.

### CSS, SVG và rich text

- Không nối input vào CSS selector, style string hoặc giá trị CSS có thể điều khiển tải tài nguyên.
- Nếu cho phép rich text, dùng sanitizer được duy trì, cấu hình allowlist element/attribute/protocol và kiểm thử output sau sanitize.
- Không cho phép script, event handler, foreign content hoặc URL scheme không được chấp nhận trong SVG.
- Kiểm tra sanitizer sau nâng cấp thư viện và khi thay đổi allowlist.
- Sanitized HTML vẫn cần được dùng đúng vị trí; không tái sử dụng nó như JavaScript hoặc attribute.

## 5. Bộ payload kiểm thử XSS an toàn

Dùng marker giả lập, không dùng tài khoản hoặc dữ liệu thật. Các chuỗi dưới đây chỉ nhằm kiểm tra cách render; trong môi trường test, có thể dùng một marker hiển thị rõ thay cho hành vi thực thi.

~~~text
XSS_MARKER_41a7
<img src=x data-test="XSS_MARKER_41a7">
"><span data-test="XSS_MARKER_41a7">marker</span>
'"><XSS_MARKER_41a7>
javascript:alert(1)
data:text/html,<title>XSS_MARKER_41a7</title>
%3Cimg%20src%3Dx%20data-test%3DXSS_MARKER_41a7%3E
~~~

Các payload cần được đặt vào nhiều nguồn:

- Query parameter và path parameter.
- JSON body, form field và multipart metadata.
- Header được ứng dụng hiển thị hoặc ghi log.
- Tên file, metadata trong file và nội dung rich text.
- Message từ producer hoặc nội dung được consumer chuyển tiếp.
- Error response, search result, audit log và trang quản trị.

Không chỉ tìm chuỗi trong HTML response thô. Kiểm tra DOM sau khi browser parse, số element được tạo, attribute thực tế, URL đã resolve và việc có handler hoặc script ngoài ý muốn hay không. Chuỗi có thể được encode trong source nhưng bị giải mã khi gán vào DOM ở bước tiếp theo.

Với test tự động, dùng browser automation trong môi trường kiểm thử để xác minh marker hiển thị như text, không tạo element ngoài dự kiến và không phát sinh request ngoài allowlist. Không cần thực thi mã nguy hiểm hoặc lấy cookie thật để chứng minh lỗi.

## 6. Test output encoding cho API và dữ liệu có cấu trúc

JSON response cần được tạo bằng serializer của framework. Test phải xác minh JSON parse được, schema đúng và chuỗi dữ liệu không bị nối thành cú pháp mới.

- Thử dấu ngoặc kép, backslash, newline, Unicode và ký tự điều khiển trong giá trị.
- Kiểm tra JSON lồng nhau, array, null và số lớn.
- Xác minh API không trả exception, stack trace hoặc raw request trong error field.
- Nếu JSON được frontend dùng, kiểm tra cách render cuối cùng; JSON encoding không phải HTML encoding.
- Kiểm tra content type và charset của response.
- Xác minh response không chứa trường nội bộ hoặc thuộc tính server-managed ngoài hợp đồng.

Với XML, CSV hoặc định dạng khác, kiểm tra encoding và escaping theo đặc tả của định dạng. CSV cần test công thức bắt đầu bằng các ký tự có thể bị spreadsheet diễn giải; khi xuất dữ liệu, dùng quy tắc bảo vệ phù hợp với ứng dụng đích và không làm sai dữ liệu nghiệp vụ.

## 7. Test file upload và file output

File upload là nguồn dữ liệu phức tạp vì metadata và nội dung có thể không nhất quán. Checklist nên bao gồm:

- Tên file chứa ../, ..\, dấu phân cách, tên thiết bị/reserved name và Unicode tương tự.
- Phần mở rộng không khớp MIME type hoặc magic bytes.
- File rỗng, file bị cắt, file rất lớn và file có cấu trúc lồng sâu.
- Archive có nhiều entry, đường dẫn traversal, symlink hoặc tỉ lệ giải nén bất thường.
- Metadata tài liệu chứa URL, script, tên tác giả hoặc dữ liệu cá nhân.
- File có cùng tên, tên trùng sau normalization hoặc khác chữ hoa/thường.
- Parser/scanner timeout, lỗi và trả exception chứa đường dẫn nội bộ.

Kết quả mong đợi:

1. Server sinh tên lưu trữ và đường dẫn riêng; tên client không quyết định path.
2. Loại file được kiểm tra bằng nội dung thực tế và allowlist chức năng.
3. Kích thước, số entry, độ sâu, thời gian và bộ nhớ có giới hạn.
4. File bị từ chối không để lại file tạm hoặc bản ghi nghiệp vụ một phần.
5. Error response không trả path, parser diagnostic hoặc nội dung file.
6. File được phục vụ lại có content type và disposition phù hợp; nội dung không tin cậy không được render inline như HTML nếu không có yêu cầu và bảo vệ riêng.

## 8. Test injection qua SQL, shell, URL và log

XSS là một phần của output security. Cùng dữ liệu không tin cậy có thể đi vào các interpreter khác.

| Đích | Cách test | Kết quả cần có |
|---|---|---|
| SQL | Giá trị có dấu nháy, toán tử, comment và kiểu sai | Query parameterized; dữ liệu không thay đổi cấu trúc câu lệnh |
| Shell/process | Tên file hoặc tham số chứa khoảng trắng, dấu nháy, ký tự điều khiển | Đối số được truyền riêng; không phát sinh lệnh ngoài ý muốn |
| URL/redirect | Scheme lạ, host ngoài allowlist, userinfo, port và encoded separator | URL được parse, kiểm tra đích; redirect chỉ tới nơi được phép |
| Log | CR/LF, tab, terminal escape và chuỗi dài | Structured log không bị giả dòng; dữ liệu được giới hạn và che |
| JSON/HTML | Dấu nháy, thẻ, backslash và Unicode | Serializer/encoder đúng ngữ cảnh; không tạo markup hay script |
| Message routing | reply-to, destination, tenant và routing key không hợp lệ | Consumer đối chiếu policy; không định tuyến tùy ý |

Không kiểm thử bằng cách chạy payload shell tùy ý trên máy production. Dùng mock process hoặc sandbox và xác minh argv, exit status cùng side effect. Với SQL, dùng test database có fixture giả; kiểm tra dữ liệu và cấu trúc truy vấn thay vì thử trên dữ liệu thật.

## 9. Kiểm tra response lỗi và logging

Mọi nhánh lỗi cần trả public error code và thông điệp đã duyệt. Dùng marker trong input và exception giả lập để tìm rò rỉ.

~~~json
{
  "code": "INVALID_REQUEST",
  "errors": [
    {"field": "email", "code": "INVALID_FORMAT"}
  ],
  "requestId": "req_test_41a7"
}
~~~

Test các nguồn lỗi: parser, validator, authentication, authorization, database, file scanner, external service, queue, filesystem và unexpected exception. Kiểm tra:

- Body không chứa input marker, token, cookie, raw exception, SQL hoặc stack trace.
- Header không chứa debug data, internal host, credential hoặc input đã ghép.
- Redirect không phản chiếu URL tùy ý.
- Log không ghi raw body, Authorization, Cookie, password hoặc secret marker.
- APM/tracing không tự thu payload nhạy cảm.
- Dashboard và trang hỗ trợ render log bằng output encoding; không dùng raw HTML.
- Request ID được sinh ở server và liên kết được response với log đã bảo vệ.

Không chỉ tìm các từ chung như "database" hoặc "error"; điều đó dễ tạo false positive. Ưu tiên marker giả được gieo vào input/exception, pattern của secret và đường dẫn nội bộ riêng của test. CI failure report cũng phải che dữ liệu; không in toàn bộ response hoặc log nếu assertion thất bại.

## 10. Test regression và quản lý corpus

Mỗi lỗi đã phát hiện nên tạo một regression case có thể tái lập. Lưu input tối thiểu, điều kiện tái hiện, expected behavior, component bị ảnh hưởng và phiên bản đã sửa. Không lưu credential hoặc dữ liệu cá nhân thật trong corpus.

Phân loại corpus:

- Parser/schema: kiểu sai, duplicate key, unknown field, Unicode, nesting và size boundary.
- XSS/DOM: payload theo HTML text, attribute, URL, JavaScript, SVG và rich text.
- Output/API: error marker, exception marker, secret marker và response schema.
- File: tên traversal, MIME mismatch, archive boundary và parser error.
- Injection: SQL, shell argument, URL redirect và log control character.
- Cross-service: schema version, metadata producer, gateway/backend normalization.

Một test regression nên xác minh cả hành vi kỳ vọng và điều kiện không tái diễn. Ví dụ, khi sửa reflected XSS, test cần chứng minh marker không tạo element hoặc event handler ở DOM, chứ không chỉ tìm thấy ký tự đã được encode trong HTML source. Khi sửa mass assignment, test cần đọc lại database và chứng minh trường quyền không thay đổi.

Định danh test bằng mã lỗi hoặc ticket nội bộ nếu có. Giữ corpus nhỏ, có chủ sở hữu và rà soát định kỳ; loại bỏ case trùng chỉ khi đã chứng minh coverage tương đương. Không bỏ test thất bại bằng cách nới assertion hoặc thêm host vào CSP allowlist mà chưa xác định nguyên nhân.

## 11. Pipeline CI/CD đề xuất

Chia kiểm thử theo chi phí và khả năng tái lập. Test nhanh chạy trên mỗi commit; test nặng hơn chạy theo lịch hoặc trước release.

~~~mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Unit test validation và encoder]
    B --> C[Property-based và seed corpus]
    C --> D[Integration test API, file, log]
    D --> E[Browser test XSS và DOM]
    E --> F[Dependency / static analysis]
    F --> G[Staging smoke và DAST có phạm vi]
    G --> H{Security gates pass?}
    H -->|Yes| I[Release có theo dõi]
    H -->|No| J[Block release và tạo regression case]
    I --> K[Monitor error, CSP và telemetry]
    K --> L[Phân tích regression mới]
    L --> C
~~~

Gợi ý phân tầng:

| Giai đoạn | Kiểm thử | Điều kiện chặn release |
|---|---|---|
| Mỗi commit | Unit validation/encoding, regression corpus nhỏ | Test bảo mật trọng yếu thất bại |
| Pull request | Property-based test giới hạn, integration test, secret scan | Có lỗi parser, XSS, mass assignment hoặc rò rỉ |
| Pre-release | Browser test, fuzz corpus đầy đủ, file tests, API contract | Có regression chưa được chấp nhận |
| Staging | DAST trong phạm vi cho phép, gateway/proxy test, config test | Debug leak, unsafe redirect hoặc lỗi CSP enforce |
| Sau release | Error rate, CSP violation, collector health, telemetry | Có tín hiệu ảnh hưởng người dùng hoặc policy bị nới ngoài dự kiến |

Mỗi pipeline phải lưu seed và thông tin tái lập khi fuzz test thất bại. Giới hạn thời gian và tài nguyên để fuzzing không làm CI treo. Nếu một test flaky, xác định nguyên nhân và sửa điều kiện test; không mặc định bỏ qua vì test chạy lâu.

## 12. Kiểm thử CSP và browser security như lớp bổ sung

Content Security Policy có thể giảm tác động của một số XSS, nhưng không thay thế validation, sanitization hoặc output encoding. Test CSP cùng với test render:

- Header CSP có mặt trên mọi response HTML cần bảo vệ.
- Nonce được sinh mới theo response và khớp giữa header với script/style được phép.
- Không có unsafe-inline hoặc unsafe-eval ngoài ngoại lệ được phê duyệt.
- Nguồn script, style, frame, connect và image theo allowlist có chủ sở hữu.
- Report-Only và enforce được phân biệt; violation mới được điều tra theo route/release.
- Browser test xác minh script không được phép bị chặn, script hợp lệ hoạt động và không phát sinh nguồn tải ngoài dự kiến.
- CSP report collector có giới hạn, schema validation và redaction; raw report không được render trực tiếp trong dashboard.

Không làm test pass bằng cách nới CSP cho mọi nguồn. Nếu một test phát hiện nguồn mới, xác định thư viện, bundle hoặc tích hợp nào tạo request và liệu nguồn đó có thực sự cần thiết.

## 13. Kiểm thử giới hạn tài nguyên và khả năng phục hồi

Fuzzing có thể tìm lỗi bảo mật nhưng cũng có thể tạo tải lớn. Cần xác minh ứng dụng từ chối input vượt giới hạn một cách có kiểm soát.

- Request body, header, query và cookie có giới hạn kích thước.
- JSON/XML nesting và số phần tử có giới hạn.
- Regex hoặc parser không bị catastrophic backtracking.
- File/archive có giới hạn size, entry count, compression ratio và thời gian giải nén.
- Image/document parser chạy với quota bộ nhớ và timeout.
- Validation error không trả hàng nghìn lỗi hoặc tạo response quá lớn.
- Rate limit áp dụng cho endpoint công khai, bao gồm report/telemetry endpoint.
- Queue và dead-letter handling không retry vô hạn message không hợp lệ.
- Timeout hoặc cancel không để lại lock, file tạm hay transaction dở dang.

Test phải kiểm tra tài nguyên được giải phóng sau lỗi và hệ thống tiếp tục phục vụ request hợp lệ. Theo dõi latency, memory, CPU, queue backlog và tỷ lệ từ chối trong môi trường kiểm thử.

## 14. Checklist release theo thứ tự thực hiện

### Trước khi đóng code

- [ ] Inventory tất cả input source và output sink đã được cập nhật.
- [ ] Schema xác định kiểu, miền giá trị, null/missing, unknown field và coercion.
- [ ] Canonicalization có quy tắc duy nhất theo protocol; không decode nhiều lần.
- [ ] Encoder/template/serializer được chọn đúng ngữ cảnh.
- [ ] Không có raw input được ghép vào SQL, shell, HTML, JavaScript hoặc log.
- [ ] File upload dùng tên lưu trữ do server sinh và kiểm tra nội dung thực.
- [ ] Error response dùng public code, không lộ exception hoặc input.

### Trước khi merge

- [ ] Unit test validation và output encoding pass.
- [ ] Fuzz/property-based test có timeout, quota và seed tái lập.
- [ ] Test XSS chạy trên HTML text, attribute, URL, DOM, rich text và trang quản trị.
- [ ] Test unknown field, duplicate key, type confusion và mass assignment pass.
- [ ] Integration test xác minh database, queue và file không có side effect ngoài ý muốn.
- [ ] Response body/header, log và APM không chứa marker hoặc secret test.
- [ ] Regression corpus hiện có pass; test mới được thêm cho lỗi vừa sửa.

### Trước khi phát hành

- [ ] Browser end-to-end test chạy trên các route và browser được hỗ trợ.
- [ ] Gateway, reverse proxy, debug mode và error page được kiểm tra.
- [ ] CSP enforce/Report-Only, nonce và report endpoint đúng cấu hình.
- [ ] DAST/fuzz test chạy trong phạm vi staging được phê duyệt.
- [ ] Dependency và sanitizer được rà soát phiên bản, cấu hình.
- [ ] CI không xuất payload nhạy cảm trong log hoặc artifact.
- [ ] Có release ID, chủ sở hữu và cách rollback cho thay đổi policy/schema.

### Sau khi phát hành

- [ ] Theo dõi error rate, validation rejection và các lỗi parser mới.
- [ ] Theo dõi CSP violation theo directive, route, browser và release.
- [ ] Theo dõi collector, queue, dropped event và log redaction.
- [ ] Điều tra fingerprint mới hoặc spike bất thường; không tự động nới allowlist.
- [ ] Chuyển lỗi tái hiện được thành regression case.
- [ ] Đánh giá lại test sau thay đổi framework, dependency, template, schema hoặc gateway.

## 15. Tiêu chí hoàn tất và xử lý khi test thất bại

Một release chỉ đạt khi các test trọng yếu chứng minh được ba điều:

1. Input hợp lệ được hiểu đúng theo hợp đồng; input mơ hồ, sai kiểu hoặc vượt giới hạn được xử lý có kiểm soát.
2. Dữ liệu không tin cậy không trở thành HTML, JavaScript, URL đích, SQL, shell command hoặc log record ngoài ý muốn.
3. Response, header, file output, log và telemetry không làm lộ dữ liệu nhạy cảm; lỗi đã biết có regression test tái lập được.

Khi phát hiện lỗi:

- Dừng gate tương ứng và xác định phiên bản, route, request ID hoặc seed tái lập.
- Thu thập bằng chứng tối thiểu trong môi trường kiểm thử; che payload và dữ liệu nhạy cảm.
- Xác định nguồn, điểm biến đổi, sink và lớp kiểm soát bị thiếu.
- Sửa nguyên nhân ở parser, schema, model binding, serializer, template hoặc policy.
- Thêm regression test kiểm tra cả kết quả, DOM/side effect và dữ liệu được xuất.
- Chạy lại test liên quan và xác minh không phá vỡ tương thích hợp đồng.
- Chỉ mở lại release gate khi có bằng chứng pass và chủ sở hữu chấp nhận thay đổi.

Checklist này cần được gắn với từng ứng dụng và từng release, không dùng như một biểu mẫu ký tên chung chung. Khi inventory input/output, fuzz corpus, browser test và regression history được duy trì cùng nhau, nhóm có thể phát hiện lỗi sớm và chứng minh rằng các lớp bảo vệ vẫn hoạt động sau mỗi thay đổi.
