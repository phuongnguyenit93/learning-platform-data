# Đào tạo đội ngũ về context-specific defense

Phòng chống injection và XSS phụ thuộc vào nơi dữ liệu sẽ được diễn giải. Một chuỗi có thể an toàn khi hiển thị như text trong HTML nhưng nguy hiểm khi được đưa vào JavaScript, URL, SQL, shell hoặc tên file. Vì vậy, đào tạo an toàn dữ liệu cần giúp đội ngũ nhận diện parser/sink cuối cùng, chọn đúng kiểm soát cho context đó và giữ ranh giới giữa code với data trong toàn bộ luồng xử lý.

Context-specific defense là cách thiết kế, review và kiểm thử theo ngữ cảnh sử dụng dữ liệu. Người phát triển cần phân biệt bốn thao tác thường bị nhầm: validation kiểm tra dữ liệu có phù hợp hợp đồng nghiệp vụ hay không; canonicalization đưa dữ liệu về biểu diễn chuẩn; sanitization loại bỏ hoặc biến đổi cấu trúc không được phép trong một định dạng cụ thể; output encoding biểu diễn dữ liệu để parser đích coi nó là data. Không có một hàm “sanitize mọi thứ” dùng được cho mọi nơi.

Bài học này đưa ra chương trình đào tạo thực hành cho developer, reviewer, tester và vận hành; giúp mọi người truy vết source-to-sink, dùng API an toàn, nhận biết sai lầm thường gặp và chứng minh kiểm soát bằng code review cùng test.

## 1. Mục tiêu học tập và nguyên tắc cốt lõi

Sau buổi đào tạo, thành viên cần có thể:

- Xác định dữ liệu không tin cậy đến từ request, file, message, database, cache hay dịch vụ bên ngoài.
- Truy vết dữ liệu đến sink cuối cùng: HTML, JavaScript, URL, JSON, SQL, shell, log hoặc filesystem.
- Phân biệt validation, canonicalization, sanitization và output encoding.
- Chọn API giữ dữ liệu ở dạng data thay vì ghép chuỗi thành code.
- Nhận ra khi một giá trị đổi context và cần xử lý lại tại sink mới.
- Viết test cho dữ liệu biên, malformed input, Unicode và context confusion.
- Review thay đổi dựa trên luồng dữ liệu và bằng chứng kiểm thử.

Bốn nguyên tắc cần được nhắc lại trong mọi buổi review:

1. **Biết parser đích:** HTML text, HTML attribute, URL, JavaScript, SQL và shell có grammar khác nhau.
2. **Giữ code tách khỏi data:** dùng text API, parameterized query, argument array và serializer thay cho nối chuỗi.
3. **Xử lý đúng thứ tự:** canonicalize theo hợp đồng, validate sau canonicalization, sanitize chỉ khi định dạng yêu cầu, encode tại output sink.
4. **Không tái sử dụng kết quả sai context:** HTML-encoded string không tự động an toàn cho JavaScript, URL, SQL hoặc shell.

## 2. Bốn khái niệm phải phân biệt

| Kiểm soát | Câu hỏi | Ví dụ | Không thay thế |
|---|---|---|---|
| Validation | Giá trị có đúng kiểu, phạm vi và quy tắc nghiệp vụ không? | `pageSize` là số nguyên trong khoảng cho phép; email đúng hợp đồng | Encoding hoặc authorization |
| Canonicalization | Có nhiều cách biểu diễn cùng một giá trị cần quy về dạng chuẩn không? | Parse URL một lần; chuẩn hóa Unicode NFC khi nghiệp vụ yêu cầu | Validation hoặc output encoding |
| Sanitization | Định dạng có cấu trúc nào được phép giữ lại? | Cho phép một tập tag/attribute HTML bằng parser-based sanitizer | Encoding cho mọi context |
| Output encoding | Làm sao biểu diễn data để parser đích không coi nó là syntax? | HTML text encoding hoặc attribute encoding | Validation, SQL parameterization hoặc sanitization |

Validation phải dựa trên ngữ nghĩa nghiệp vụ, không chỉ danh sách ký tự. Một tên hiển thị có thể hợp lệ khi chứa dấu nháy hoặc Unicode; một URL có thể hợp lệ về cú pháp nhưng không được phép trỏ đến scheme/host ngoài chính sách.

Canonicalization cần được xác định rõ. Parse/decode một lần theo định dạng đầu vào, tránh double-decode và kiểm tra sau khi đã quy về representation mà ứng dụng thực sự sử dụng. Không áp dụng lowercase, trim hoặc Unicode normalization nếu làm thay đổi ý nghĩa nghiệp vụ.

Sanitization phù hợp với nội dung có cấu trúc mà sản phẩm muốn cho phép một phần, như rich HTML. Dùng parser và allowlist theo policy; regex xóa vài chuỗi không phải sanitizer HTML đáng tin cậy.

Output encoding diễn ra tại sink và phụ thuộc context. Nếu cùng một dữ liệu được đưa ra HTML và CSV, mỗi nơi cần cách xử lý riêng. Tốt nhất giữ dữ liệu gốc theo ngữ nghĩa, rồi encode ở thời điểm xuất.

## 3. Bản đồ source-to-sink

Trước khi chọn kiểm soát, hãy vẽ đường đi của dữ liệu:

~~~text
Request / file / message / database / partner API
                    |
                    v
       Parse + canonicalize + validate
                    |
                    v
          Business logic / storage
                    |
          +---------+---------+
          |         |         |
          v         v         v
        HTML      SQL       Shell
          |         |         |
     HTML encoder  Bind     Arg array
     hoặc sanitizer parameters shell=false
          |         |         |
          +---------+---------+
                    |
                    v
       Log / JSON / URL / file output
       kiểm soát riêng theo từng sink
~~~

Mỗi source-to-sink review nên trả lời:

- Ai kiểm soát source và có thể sửa dữ liệu ở đâu?
- Dữ liệu được parse/decode ở tầng nào, bao nhiêu lần?
- Có schema, length limit, allowlist hoặc business rule nào?
- Giá trị đi qua storage, queue hoặc service khác trước khi xuất không?
- Parser nào sẽ diễn giải giá trị ở sink cuối cùng?
- API an toàn nào có thể giữ ranh giới code/data?
- Có log, error message, cache hoặc output phụ nào bị bỏ sót?

Dữ liệu trong database hoặc message queue vẫn có thể không tin cậy. Nó có thể đến từ phiên bản ứng dụng cũ, import, đối tác, tài khoản có quyền thấp hoặc một luồng chưa được bảo vệ. Không đánh dấu dữ liệu là an toàn chỉ vì nó đã được lưu.

## 4. Chọn cách bảo vệ theo output context

| Sink | Cách ưu tiên | Lỗi cần tránh |
|---|---|---|
| HTML text | `textContent`, text node hoặc template auto-escaping | Gán text thường vào `innerHTML` |
| HTML attribute | Attribute binding/encoding, attribute cố định và có dấu nháy | Ghép raw value vào markup hoặc tạo event attribute |
| URL trong `href`/`src` | Parse URL, allowlist scheme/host/port rồi encode attribute context | Chỉ URL-encode nhưng không kiểm tra đích |
| JavaScript | Tránh nhúng dữ liệu vào source; dùng JSON endpoint và DOM API | Nối chuỗi vào script hoặc inline handler |
| CSS | Dùng class/token cố định; không nhận CSS tùy ý | Nối input vào selector, property hoặc stylesheet |
| JSON | JSON serializer chuẩn và DTO có field allowlist | Tự dựng JSON bằng nối chuỗi |
| SQL | Prepared statement/bind parameter; identifier qua allowlist | HTML/URL encode rồi nối vào SQL |
| Shell/process | Executable cố định, argument array, `shell: false` | Ghép command string từ input |
| Log | Structured logging, field validation và redaction | Nối raw input vào log line |
| Filesystem | Tên file do server tạo, path containment và quyền OS | Dùng filename/path client cung cấp trực tiếp |

Một giá trị có thể đi qua nhiều sink. Ví dụ tên file upload xuất hiện trong HTML dashboard, log và header `Content-Disposition`; mỗi sink cần xử lý riêng dù source chỉ có một.

## 5. HTML text và HTML attribute

Với text thường, hãy dùng API tạo text node. Trình duyệt sẽ hiển thị các ký tự như `<` và `>` thay vì parse chúng thành element:

~~~js
const label = document.createElement('span');
label.textContent = untrustedDisplayName;
container.append(label);
~~~

Trong template server-side, giữ auto-escaping bật và xác nhận engine escape theo HTML text context. Không dùng helper `raw`, `safe`, triple braces hoặc `innerHTML` cho text thường.

Với attribute, ưu tiên DOM property hoặc framework binding. Tên attribute phải cố định trong code; không cho input chọn tên attribute. Không đưa dữ liệu vào event handler như `onclick`, `onerror` hoặc các attribute có thể thực thi code.

~~~js
const image = document.createElement('img');
image.alt = untrustedAltText;
image.src = validatedImageUrl;
container.append(image);
~~~

Nếu attribute chứa URL, kiểm tra URL trước rồi mới gán. Attribute encoding chỉ bảo vệ ranh giới HTML; nó không chứng minh URL là an toàn.

## 6. URL context: parse và allowlist trước khi render

URL có scheme, host, port, path, query và fragment. Percent-encoding một chuỗi chỉ biểu diễn byte/ký tự trong một component; nó không quyết định URL có được phép hay không.

Quy trình phù hợp:

1. Parse URL bằng thư viện chuẩn với base đáng tin cậy nếu chấp nhận relative URL.
2. Xác định scheme được phép, thường chỉ `https:` hoặc `http:` theo yêu cầu.
3. Nếu nghiệp vụ yêu cầu đích nội bộ, allowlist hostname và port chính xác.
4. Từ chối scheme thực thi hoặc không cần thiết như `javascript:` và `data:`.
5. Gán URL qua property/API phù hợp; khi render trong HTML attribute, vẫn dùng attribute context đúng.

~~~js
function validateExternalLink(raw) {
  const url = new URL(raw);
  const allowedHosts = new Set(['docs.example.com', 'support.example.com']);

  if (url.protocol !== 'https:' || !allowedHosts.has(url.hostname) ||
      url.port !== '') {
    throw new Error('URL destination is not allowed');
  }
  return url.href;
}
~~~

Nếu relative URL được phép, parse với application origin cố định và xác nhận `url.origin` đúng. Không lấy base URL từ `Host` header không tin cậy. Không kiểm tra bằng `startsWith('https://trusted.example')` vì hostname lookalike có thể vượt qua.

## 7. JavaScript context: tránh tạo source động

Cách an toàn nhất là không đưa input vào JavaScript source. Lấy dữ liệu từ JSON endpoint hoặc gắn vào DOM qua property an toàn:

~~~js
const response = await fetch('/api/profile');
const profile = await response.json();
nameNode.textContent = profile.displayName;
~~~

Không tạo script bằng template literal có dữ liệu người dùng, không đặt input trong inline event handler và không dùng `eval`, `Function` hoặc `setTimeout` với chuỗi.

Nếu legacy system bắt buộc serialize dữ liệu vào script element, dùng serializer được thiết kế cho HTML script context, xử lý ký tự có thể kết thúc `script` element và các ký tự Unicode đặc biệt theo đặc tả. JSON stringify đơn thuần không phải lúc nào cũng đủ khi JSON được nhúng trực tiếp vào HTML parser. Ưu tiên tách JSON thành response riêng.

## 8. JSON output: serializer và DTO

JSON serializer đảm bảo dấu nháy, dấu gạch chéo và ký tự điều khiển được biểu diễn đúng theo JSON grammar. Không tự ghép response như `'{"name":"' + value + '"}'`.

~~~js
res.json({
  id: record.id,
  displayName: record.displayName,
  status: record.publicStatus
});
~~~

Chọn field qua DTO/response schema để không vô tình trả password hash, internal flags, access token hoặc thuộc tính chỉ dành cho service khác. JSON hợp lệ không có nghĩa nội dung phù hợp để nhúng trực tiếp vào HTML hay JavaScript.

## 9. SQL context: bind value, allowlist identifier

SQL parameterization giữ value tách khỏi cú pháp query. Encoding cho HTML, URL hoặc JSON không bảo vệ câu SQL. Mọi giá trị filter, ID, timestamp, text và number phải được bind qua API driver.

~~~js
const result = await pool.query(
  'SELECT id, display_name FROM users WHERE email = $1',
  [email]
);
~~~

Tên bảng, tên cột và hướng sort thường không thể bind như value. Map lựa chọn của client sang fragment cố định từ allowlist; không ghép identifier tùy ý.

## 10. Shell và process output

Khi gọi chương trình hệ thống, ưu tiên executable cố định và argument array; tắt shell parsing. Validate option và giá trị theo hợp đồng của chương trình đích. Một argument array ngăn shell metacharacter được diễn giải như cú pháp shell, nhưng chương trình con vẫn có thể có option semantics riêng.

~~~js
spawn('/usr/local/bin/report-tool', ['--format', 'pdf', '--', inputPath], {
  shell: false,
  cwd: jobDirectory,
  env: { PATH: '/usr/bin:/bin' }
});
~~~

Không nối command string từ request, không nhận executable path tùy ý và không truyền environment không tin cậy. Stdout/stderr của process con cũng là dữ liệu không tin cậy: giới hạn kích thước, structured-log hoặc lưu dưới dạng text, redaction secret và encode khi hiển thị trên dashboard.

## 11. Rich HTML và sanitization

Nếu sản phẩm cho phép người dùng soạn rich HTML, text encoding sẽ làm mất định dạng; raw HTML lại có thể tạo XSS. Dùng parser-based sanitizer với allowlist tag, attribute và URL scheme phù hợp tính năng.

Ví dụ với DOMPurify:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});
richContent.innerHTML = clean;
~~~

Đây là policy mẫu tối giản, cần xác thực URL trong `href`, cập nhật thư viện và kiểm thử. Không tự viết sanitizer bằng regex. Kết quả chỉ phù hợp với HTML fragment sink; không dùng lại làm JavaScript, CSS, SQL hoặc shell.

## 12. Log, audit và telemetry

Log là một output context có grammar và người tiêu thụ riêng. Dữ liệu không tin cậy có thể chứa newline, control character hoặc chuỗi làm dashboard hiểu nhầm. Dùng structured logging với field riêng, giới hạn độ dài, redact token/cookie/PII và encode khi xuất sang text/CSV/HTML.

~~~js
logger.info({
  event: 'profile.updated',
  requestId: validatedRequestId,
  outcome: 'success'
});
~~~

Không ghi raw request body hoặc secret chỉ để tiện debug. Khi export log sang spreadsheet, đánh giá formula injection; khi hiển thị log trong dashboard, render field như text.

## 13. File upload và filename

Filename do client gửi chỉ nên được giữ như metadata hiển thị sau khi giới hạn độ dài và loại control character. Tên lưu trữ nên do server sinh; không dùng filename làm path trực tiếp.

Kiểm soát cần có:

- Giới hạn byte, file count và kích thước từng file.
- Kiểm tra loại file bằng nội dung thực và parser phù hợp; không chỉ tin extension hoặc MIME type client gửi.
- Lưu file trong vùng quarantine ngoài web root.
- Chống path traversal và symlink/reparse point theo nền tảng.
- Scan/parse trong worker có quyền tối thiểu và resource limit.
- Khi trả file, tạo `Content-Disposition` bằng API chuẩn và xử lý filename theo quy tắc header.

## 14. Quy trình xử lý dữ liệu theo đúng thứ tự

Một pipeline tổng quát:

1. **Receive:** giới hạn request/header/body/file và xác định media type được hỗ trợ.
2. **Parse:** dùng parser chuẩn đúng định dạng, không fallback tùy tiện.
3. **Canonicalize:** decode một lần và chuẩn hóa theo hợp đồng nghiệp vụ.
4. **Validate:** kiểm tra kiểu, enum, length, range, format và authorization.
5. **Sanitize khi cần:** chỉ áp dụng cho định dạng có cấu trúc như rich HTML hoặc nội dung cho phép có chọn lọc.
6. **Store:** giữ dữ liệu theo ngữ nghĩa, tránh lưu sẵn HTML-escaped string như dữ liệu nghiệp vụ.
7. **Use:** giữ data/code tách biệt trong SQL, shell, path và message.
8. **Output:** encode/serialize theo đúng sink cụ thể.
9. **Observe:** log metadata tối thiểu, redaction và correlation ID đã kiểm tra.

Không phải mọi dữ liệu đều cần đủ cả bốn thao tác. Ví dụ một enum có thể chỉ cần parse và validate; rich HTML cần sanitizer; text hiển thị trong HTML cần text encoding; SQL value cần bind parameter.

## 15. Chương trình đào tạo theo vai trò

Đào tạo hiệu quả cần phân vai nhưng dùng chung ngôn ngữ source-to-sink:

| Vai trò | Trách nhiệm cần thực hành | Bằng chứng hoàn thành |
|---|---|---|
| Developer | Chọn API an toàn, validate theo schema, encode/sanitize đúng sink | Pull request có source-to-sink note và test |
| Reviewer | Xác định parser/sink, tìm string concatenation và kiểm tra context | Review checklist được điền cho luồng dữ liệu mới |
| QA/security tester | Test payload boundary, malformed input và sink context | Regression test và test evidence |
| Platform/SRE | Cấu hình parser limit, CSP, logging, service identity và alert | Configuration review và telemetry |
| Product/analyst | Xác định format được phép, nhu cầu rich content và trust boundary | Acceptance criteria có content contract |

Mỗi nhóm cần biết khi nào chuyển câu hỏi cho security champion hoặc chủ sở hữu nền tảng, ví dụ khi thêm raw HTML, template engine mới, upload type mới, shell integration hoặc parser mới.

## 16. Lộ trình workshop thực hành

Có thể tổ chức buổi 2–3 giờ và bổ sung lab ngắn trong sprint:

| Phần | Thời lượng gợi ý | Hoạt động |
|---|---:|---|
| Khởi động | 15 phút | Phân biệt source, transform và sink qua một request thực tế |
| Khái niệm | 25 phút | Validation, canonicalization, sanitization, encoding và parameterization |
| Context lab | 40 phút | Sửa ví dụ HTML, URL, JavaScript, JSON và SQL |
| Downstream lab | 25 phút | Shell, file upload, log và message output |
| Review exercise | 25 phút | Review một diff có nhiều sink và xác định thiếu kiểm soát |
| Đánh giá | 15 phút | Quiz ngắn, giải thích lựa chọn và ghi nhận điểm cần cải thiện |

Dùng code của chính sản phẩm đã được làm sạch dữ liệu nhạy cảm. Mỗi lab cần có phiên bản lỗi, phiên bản đã sửa và test chứng minh hành vi. Không yêu cầu người học chạy payload trên production hoặc hệ thống của bên thứ ba.

## 17. Bài tập: cùng một chuỗi, nhiều context

Cho một input giả định:

~~~text
displayName = <b>Lan & Minh</b>
~~~

Yêu cầu học viên quyết định cách xử lý ở từng vị trí:

1. Trang profile muốn hiển thị nguyên văn: dùng text node/`textContent`; chuỗi tag được hiển thị như text.
2. Trình soạn thảo bài viết cho phép bold: đưa qua sanitizer allowlist; chỉ fragment đã sanitize được render như HTML.
3. Query tìm người dùng: bind value vào SQL; không HTML-encode trước khi query.
4. JSON API trả tên: dùng serializer; không tự nối chuỗi JSON.
5. Log cập nhật profile: structured field, giới hạn và redaction; không nối raw input vào log line.

Câu hỏi đánh giá: tại sao không thể sanitize một lần rồi dùng cùng kết quả ở cả năm vị trí? Học viên cần nêu parser đích và ranh giới data/code của từng sink.

## 18. Bài tập review source-to-sink

Chia nhóm và đưa một diff có các tình huống:

- Một field text được gán vào `innerHTML`.
- Một URL được percent-encode nhưng không kiểm tra scheme/host.
- Một sort column được nối trực tiếp vào SQL.
- Một command được tạo bằng template string.
- Một filename client gửi được ghép vào đường dẫn lưu file.
- Một correlation ID raw được ghi vào log.

Với mỗi tình huống, nhóm phải:

1. Đánh dấu source, các transform và sink.
2. Xác định parser cuối cùng.
3. Nêu tác động nếu input do attacker kiểm soát.
4. Chọn API hoặc kiểm soát đúng context.
5. Viết test regression cho giá trị hợp lệ, biên và malformed.

Không chấp nhận câu trả lời chung chung như “sanitize input”. Người review phải chỉ ra hàm/API cụ thể, vị trí thực thi và lý do nó phù hợp với sink.

## 19. Checklist cho code review

- [ ] Source của dữ liệu không tin cậy đã được xác định, kể cả database, queue và file import.
- [ ] Parser và media type được chọn tường minh; không có fallback mơ hồ.
- [ ] Canonicalization/decode thực hiện đúng số lần theo hợp đồng.
- [ ] Validation kiểm tra kiểu, range, enum, length, byte limit và quan hệ field.
- [ ] Authorization được kiểm tra độc lập với validation.
- [ ] Text được render bằng text API hoặc template auto-escaping.
- [ ] Rich HTML dùng parser-based sanitizer và allowlist được review.
- [ ] URL được parse và kiểm tra scheme/host/port trước khi đặt vào link.
- [ ] JavaScript không được tạo bằng cách nối input vào source.
- [ ] JSON dùng serializer và response DTO có field allowlist.
- [ ] SQL dùng bind parameter; identifier động đi qua allowlist.
- [ ] Shell dùng executable cố định, argument array và không qua shell khi phù hợp.
- [ ] Log dùng structured fields, giới hạn và redaction.
- [ ] File upload dùng tên lưu trữ do server tạo, quarantine và quyền tối thiểu.
- [ ] Output phụ như error, export, notification và dashboard đã được xem xét.
- [ ] Có test cho context confusion, malformed input và regression.

## 20. Đo lường hiệu quả đào tạo

Không đánh giá chỉ bằng số người đã tham dự. Kết hợp:

- **Knowledge check:** người học phân biệt đúng bốn khái niệm và nhận diện sink.
- **Lab completion:** tỷ lệ bài tập có test chứng minh đã sửa đúng context.
- **Review quality:** số PR có source-to-sink analysis và checklist đầy đủ.
- **Defect trend:** số lỗi XSS/injection/context confusion được phát hiện trước release và sau release.
- **Remediation time:** thời gian từ lúc phát hiện đến khi sửa và có regression test.
- **Coverage:** tỷ lệ team/service có security champion và hoàn thành lab theo chu kỳ.

Dùng kết quả để chọn chủ đề đào tạo tiếp theo. Nếu nhiều người nhầm URL encoding với URL validation, tăng lab URL. Nếu lỗi thường nằm ở `innerHTML`, tập trung vào template và DOM APIs. Nếu shell/SQL lỗi lặp lại, chuẩn hóa wrapper hoặc thư viện dùng chung và cập nhật code review rule.

Không đặt mục tiêu bằng số lượng warning hoặc số lần scan đơn thuần. Đo cả chất lượng xử lý và mức giảm lỗi thực tế; tránh tạo động lực khiến nhóm tắt cảnh báo hoặc thêm allowlist rộng chỉ để đạt KPI.

## 21. Duy trì kiến thức trong quy trình phát triển

Đào tạo một lần không đủ khi codebase, framework và dependency thay đổi. Đưa context-specific defense vào hoạt động thường ngày:

- Onboarding có module source-to-sink và bài lab ngắn.
- Secure coding guideline liên kết đến API chuẩn của framework đang dùng.
- Pull request template hỏi về source, sink, parser và test.
- Security champion hỗ trợ review các luồng raw HTML, file, SQL, shell và parser mới.
- Regression test chạy trong CI cho các lỗi đã từng xuất hiện.
- Dependency update có kiểm tra thay đổi behavior của sanitizer, parser và template engine.
- Incident review cập nhật lab và guideline mà không đưa dữ liệu production nhạy cảm vào tài liệu.

Các helper dùng chung cần có API rõ theo context, ví dụ `renderPlainText`, `sanitizeRichHtml`, `validateRedirectUrl`, `queryWithParameters` hoặc `spawnTrustedTool`. Tránh tạo helper tên chung như `sanitize(value)` vì caller không biết nó bảo vệ context nào.

## 22. Lỗi đào tạo và triển khai thường gặp

| Cách làm sai | Hệ quả | Cách cải thiện |
|---|---|---|
| Dạy một hàm sanitize cho mọi input | Kết quả không phù hợp parser đích | Dạy theo source-to-sink và context |
| Chỉ dạy blacklist ký tự | Bỏ sót encoding/grammar và chặn dữ liệu hợp lệ | Schema validation, allowlist và API an toàn |
| Encode ngay khi lưu | Double-encoding và dữ liệu gắn với một output format | Lưu theo ngữ nghĩa, encode tại sink |
| Coi dữ liệu database là trusted | Stored XSS hoặc injection ở job/report | Giữ trust boundary qua storage và queue |
| Chỉ test happy path | Không phát hiện malformed, boundary và context confusion | Test biên, negative case và regression |
| Review chỉ nhìn controller | Bỏ sót template, worker, export, log và service downstream | Truy vết toàn bộ source-to-sink |
| Dùng helper tên `sanitize` mơ hồ | Caller dùng nhầm context | API nêu rõ định dạng và sink |
| Đo thành công bằng attendance | Không chứng minh hành vi code thay đổi | Đo lab, review quality và defect trend |

## 23. Kế hoạch hành động sau đào tạo

Trong sprint kế tiếp, mỗi team nên chọn một luồng dữ liệu có rủi ro thực tế và hoàn thành:

1. Vẽ source-to-sink cho request hoặc message đến output.
2. Liệt kê context và parser cuối cùng.
3. Ghi rõ validation, canonicalization, sanitization và encoding đang dùng.
4. Thay string concatenation bằng API an toàn ở các sink phù hợp.
5. Bổ sung test regression cho input hợp lệ, boundary và malformed.
6. Đưa checklist vào pull request và chỉ định owner cho helper/policy liên quan.

Kết quả review cần lưu link đến code/test và owner khắc phục; không sao chép payload nhạy cảm hoặc secret vào báo cáo đào tạo.

Context-specific defense là kỹ năng nhận diện cách parser sẽ diễn giải dữ liệu và giữ data tách khỏi code. Đào tạo cần kết hợp khái niệm, lab theo từng sink, review source-to-sink và đo lường thay đổi trong codebase. Khi developer, reviewer, tester và vận hành cùng dùng một ngôn ngữ về validation, canonicalization, sanitization và output encoding, đội ngũ có thể phát hiện lỗi sớm và chọn biện pháp đúng cho HTML, JavaScript, URL, JSON, SQL, shell, log và filesystem.
